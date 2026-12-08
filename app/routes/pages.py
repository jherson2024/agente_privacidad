
import json
import requests
from flask import Blueprint, render_template, request, current_app, jsonify, url_for, session, redirect
from app.services.incident_service import get_all_incidents, get_incident_by_id, convertir_valores_json
from app.services.incident_crud_service import listar_incidentes, registrar_incidente, modificar_incidente, eliminar_incidente
from app.services.incident_attachment_service import listar_adjuntos, registrar_adjunto, modificar_adjunto, eliminar_adjunto
from app.services.analysis_service import analizar_incidente
from app.services.documentos_service import guardar_pdf_grupo
from app.services.analisis_respuesta_service import procesar_respuesta_ia
from app.services.incident_action_service import registrar_accion
from flask import send_file
from app.services.incident_attachment_service import obtener_adjunto, obtener_ruta_documento
from app.services.incident_action_service import modificar_accion, eliminar_accion
from app.services.documentos_service import guardar_pdf_grupo, listar_pdf_grupos, obtener_pdf_grupo
from flask import current_app, send_from_directory, jsonify, request
from pathlib import Path
from uuid import uuid4

pages_bp = Blueprint("pages", __name__)
@pages_bp.after_request
def configurar_codificacion(response):
    if response.mimetype == "text/html":
        response.headers["Content-Type"] = "text/html; charset=utf-8"
    elif response.mimetype == "application/json":
        response.headers["Content-Type"] = "application/json; charset=utf-8"
    return response
def _obtener_user_id():
    user_id = session.get("user_id")
    if not user_id:
        raise ValueError("No se encontró el usuario autenticado en la sesión.")
    return user_id
def _obtener_datos_formulario():
    datos = request.form.to_dict()
    datos.pop("incident_id", None)
    campos_booleanos = {"involves_personal_data"}
    campos_enteros = {"num_affected_subjects"}
    campos_json = {"affected_data_types", "security_measures_adopted", "affected_cid"}
    for campo in campos_booleanos:
        if campo in datos:
            datos[campo] = datos[campo].strip().lower() in ("true", "1", "on", "si", "sí")
    for campo in campos_enteros:
        if campo in datos:
            valor = datos[campo].strip()
            datos[campo] = int(valor) if valor else None
    for campo in campos_json:
        if campo in datos:
            valor = datos[campo].strip()
            datos[campo] = json.loads(valor) if valor else []
    for campo, valor in datos.items():
        if valor == "":
            datos[campo] = None
    return datos
# 1. Panel principal
@pages_bp.route("/")
@pages_bp.route("/panel")
def panel_principal():
    filtros = {
        "q": request.args.get("q", ""),
        "estado": request.args.get("estado", ""),
        "severidad": request.args.get("severidad", ""),
        "tipo": request.args.get("tipo", ""),
        "fecha": request.args.get("fecha", "")
    }
    try:
        incidentes = listar_incidentes()
        resumen = {
            "abiertos": sum(1 for i in incidentes if i.get("status") == "ABIERTO"),
            "criticos": sum(1 for i in incidentes if i.get("severity") == "CRÍTICA"),
            "en_proceso": sum(1 for i in incidentes if i.get("status") == "EN PROCESO"),
            "cerrados": sum(1 for i in incidentes if i.get("status") == "CERRADO")
        }
        return render_template("panel_principal.html", resumen=resumen, prioritarios=[], incidentes=incidentes, filtros=filtros)
    except Exception:
        current_app.logger.exception("Error al cargar el panel principal.")
        return render_template("panel_principal.html", resumen={}, prioritarios=[], incidentes=[], filtros=filtros), 500
# 2. Gestión y lista de incidentes
@pages_bp.route("/incidentes")
@pages_bp.route("/incidentes/lista")
def lista_incidentes():
    filtros = {
        "q": request.args.get("q", ""),
        "estado": request.args.get("estado", ""),
        "severidad": request.args.get("severidad", ""),
        "tipo": request.args.get("tipo", ""),
        "fecha": request.args.get("fecha", "")
    }
    try:
        incidentes = listar_incidentes()
        return render_template("lista_incidentes.html", incidentes=incidentes, filtros=filtros)
    except Exception:
        current_app.logger.exception("Error al listar los incidentes.")
        return render_template("lista_incidentes.html", incidentes=[], filtros=filtros), 500
# 3. Mostrar página de análisis
@pages_bp.route("/incidentes/analisis", methods=["GET", "POST"])
@pages_bp.route("/incidentes/analisis/<int:incident_id>", methods=["GET", "POST"])
def analisis_incidente(incident_id=None):
    descripcion = request.form.get("descripcion", "").strip() if request.method == "POST" else request.args.get("descripcion", "").strip()
    error = None
    if request.method == "POST" and not descripcion:
        error = "Debes ingresar una descripción del incidente."
    return render_template("analisis_incidente.html", analisis={}, incidente={}, fundamento_documental=[], incident_id=incident_id, descripcion=descripcion, error=error, procesando=bool(descripcion))
# 4. Vista de incidentes similares
@pages_bp.route("/incidentes/similares", methods=["GET"])
def vista_incidentes_similares():
    descripcion = request.args.get("descripcion", "").strip()
    incident_id = request.args.get("incident_id", type=int)
    if incident_id:
        url_regreso = url_for("pages.analisis_incidente", incident_id=incident_id)
    else:
        url_regreso = url_for("pages.analisis_incidente", descripcion=descripcion)
    return render_template("incidentes_similares.html", descripcion=descripcion, incident_id=incident_id, url_regreso=url_regreso, api_url=url_for("incidents.api_incidentes_similares"))
# 5. Procesar análisis con IA
@pages_bp.route("/incidentes/analisis/procesar", methods=["POST"])
def procesar_analisis_incidente():
    datos = request.get_json(silent=True) or {}
    descripcion = datos.get("descripcion", "").strip()
    if not descripcion:
        return jsonify({"error": "Debes ingresar una descripción del incidente."}), 400
    if len(descripcion) > 2000:
        return jsonify({"error": "La descripción no debe superar los 2000 caracteres."}), 400
    try:
        resultado = analizar_incidente({"descripcion": descripcion})
        if not isinstance(resultado, dict) or not resultado.get("success"):
            raise ValueError("No se pudo completar el análisis del incidente.")
        respuesta = resultado.get("respuesta", "")
        if not isinstance(respuesta, str) or not respuesta.strip():
            raise ValueError("La IA no proporcionó una respuesta de evaluación.")
        opciones = resultado.get("opciones", {})
        if not isinstance(opciones, dict):
            opciones = {}
        return jsonify({
            "success": True,
            "respuesta": respuesta,
            "opciones": opciones,
            "fragmentos_recuperados": resultado.get("fragmentos_recuperados", []),
            "modo": resultado.get("modo", "ollama_con_rag")
        }), 200
    except requests.exceptions.Timeout:
        current_app.logger.warning("Se agotó el tiempo de espera al consultar Ollama.")
        return jsonify({"timeout": True, "error": "EL TIEMPO DE ESPERA DE LA IA HA EXPIRADO. Ollama no respondió dentro del tiempo permitido."}), 504
    except requests.exceptions.RequestException:
        current_app.logger.exception("Error al comunicarse con Ollama.")
        return jsonify({"error": "No se pudo conectar con Ollama. Verifica que esté ejecutándose."}), 503
    except ValueError as error:
        current_app.logger.warning("Respuesta de análisis no válida: %s", error)
        return jsonify({"error": str(error)}), 422
    except Exception:
        current_app.logger.exception("Error al analizar el incidente con IA.")
        return jsonify({"error": "No se pudo completar el análisis. Inténtalo nuevamente."}), 500
# 6. Subir y guardar PDF institucional por grupo
@pages_bp.route("/documentos/grupo/subir", methods=["POST"])
def subir_documento_grupo():
    archivo = request.files.get("archivo")
    grupo_id = request.form.get("grupo_id", "").strip()
    try:
        documento = guardar_pdf_grupo(archivo, grupo_id)
        return jsonify({
            "success": True,
            "mensaje": "El documento PDF se guardó correctamente.",
            "documento": {
                "grupo_id": documento["grupo_id"],
                "nombre_original": documento["nombre_original"],
                "nombre_guardado": documento["nombre_guardado"],
                "tamano": documento["tamano"],
                "tipo": documento["tipo"]
            }
        }), 201
    except ValueError as error:
        return jsonify({"success": False, "error": str(error)}), 400
    except Exception:
        current_app.logger.exception("Error al guardar el PDF del grupo.")
        return jsonify({"success": False, "error": "No se pudo guardar el documento PDF."}), 500
# 7. Chat con agente IA
@pages_bp.route("/agente/chat")
def chat_agente():
    return render_template("chat_agente.html")
# 8. Formulario de registro
@pages_bp.route("/incidentes/nuevo")
def formulario_incidente():
    return render_template("formulario_incidente.html", incidente=None, error=None, resultado=None)
# 9. Formulario de edición
@pages_bp.route("/incidentes/editar/<int:incident_id>")
def editar_incidente(incident_id):
    try:
        incidente = get_incident_by_id(incident_id)
        if not incidente:
            return render_template("formulario_incidente.html", incidente=None, incident_id=None, error="No se encontró el incidente solicitado.", resultado=None), 404
        return render_template("formulario_incidente.html", incidente=incidente, incident_id=incident_id, error=None, resultado=None)
    except Exception:
        current_app.logger.exception("Error al cargar el incidente para editar.")
        return render_template("formulario_incidente.html", incidente=None, incident_id=incident_id, error="No se pudo cargar la información del incidente.", resultado=None), 500
# 10. Guardar o actualizar incidente
@pages_bp.route("/incidentes/guardar", methods=["POST"])
def guardar_incidente():
    try:
        user_id = _obtener_user_id()
        datos = _obtener_datos_formulario()
        incident_id = request.form.get("incident_id", type=int)
        if incident_id:
            modificar_incidente(incident_id, datos, user_id)
        else:
            incidente = registrar_incidente(datos, user_id)
            incident_id = incidente["id"]
        return redirect(url_for("pages.historial_incidente", incident_id=incident_id))
    except (ValueError, json.JSONDecodeError) as error:
        current_app.logger.warning("Datos de incidente no válidos: %s", error)
        incidente = request.form.to_dict()
        return render_template("formulario_incidente.html", incidente=incidente, incident_id=request.form.get("incident_id", type=int), error=str(error), resultado=None), 400
    except Exception:
        current_app.logger.exception("Error al guardar el incidente.")
        return render_template("formulario_incidente.html", incidente=request.form, incident_id=request.form.get("incident_id", type=int), error="No se pudo guardar el incidente.", resultado=None), 500
# 11. Eliminar incidente (eliminación lógica)
@pages_bp.route("/incidentes/eliminar/<int:incident_id>", methods=["POST"])
def ruta_eliminar_incidente(incident_id):
    try:
        eliminar_incidente(incident_id, _obtener_user_id())
        return jsonify({"success": True, "mensaje": "Incidente eliminado correctamente."}), 200
    except ValueError as error:
        return jsonify({"success": False, "error": str(error)}), 400
    except Exception:
        current_app.logger.exception("Error al eliminar el incidente.")
        return jsonify({"success": False, "error": "No se pudo eliminar el incidente."}), 500
# 12. Historial del incidente
@pages_bp.route("/incidentes/historial/<int:incident_id>")
def historial_incidente(incident_id):
    connection = None
    try:
        incidente = get_incident_by_id(incident_id)
        if not incidente:
            return render_template("historial_incidente.html", incidente=None, historial=[], acciones=[], adjuntos=[]), 404
        from app.database import get_db_connection
        connection = get_db_connection()
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id, event_type, changed_at, actor, description,
                       recipients_snapshot, changed_by_id
                FROM demo.core_incidenthistory
                WHERE incident_id = %s
                ORDER BY changed_at DESC, id DESC;
            """, (incident_id,))
            historial = [convertir_valores_json(dict(evento)) for evento in cursor.fetchall()]
            cursor.execute("""
                SELECT id, incident_id, action_type, responsible,
                       action_date, description, evidence, position
                FROM demo.core_incidentaction
                WHERE incident_id = %s
                ORDER BY position ASC, action_date ASC, id ASC;
            """, (incident_id,))
            acciones = [convertir_valores_json(dict(accion)) for accion in cursor.fetchall()]
        adjuntos = listar_adjuntos(incident_id)
        adjuntos = [convertir_valores_json(dict(adjunto)) for adjunto in adjuntos]
        return render_template("historial_incidente.html", incidente=incidente, historial=historial, acciones=acciones, adjuntos=adjuntos)
    except Exception:
        current_app.logger.exception("Error al cargar el expediente del incidente.")
        return render_template("historial_incidente.html", incidente=None, historial=[], acciones=[], adjuntos=[]), 500
    finally:
        if connection:
            connection.close()
# 13. Subir adjunto al incidente
@pages_bp.route("/incidentes/<int:incident_id>/adjuntos/subir", methods=["POST"])
def ruta_subir_adjunto(incident_id):
    try:
        adjunto = registrar_adjunto(incident_id, request.files.get("archivo"), _obtener_user_id())
        return jsonify({"success": True, "mensaje": "Documento adjuntado correctamente.", "adjunto": convertir_valores_json(dict(adjunto))}), 201
    except ValueError as error:
        return jsonify({"success": False, "error": str(error)}), 400
    except Exception:
        current_app.logger.exception("Error al subir el adjunto.")
        return jsonify({"success": False, "error": "No se pudo subir el documento."}), 500
# 14. Modificar adjunto
@pages_bp.route("/incidentes/adjuntos/<int:attachment_id>/modificar", methods=["POST"])
def ruta_modificar_adjunto(attachment_id):
    try:
        adjunto = modificar_adjunto(attachment_id, request.files.get("archivo"), request.form.get("file_name"), _obtener_user_id())
        return jsonify({"success": True, "adjunto": convertir_valores_json(dict(adjunto))}), 200
    except ValueError as error:
        return jsonify({"success": False, "error": str(error)}), 400
    except Exception:
        current_app.logger.exception("Error al modificar el adjunto.")
        return jsonify({"success": False, "error": "No se pudo modificar el documento."}), 500
# 15. Eliminar adjunto
@pages_bp.route("/incidentes/adjuntos/<int:attachment_id>/eliminar", methods=["POST"])
def ruta_eliminar_adjunto(attachment_id):
    try:
        eliminar_adjunto(attachment_id, _obtener_user_id())
        return jsonify({"success": True, "mensaje": "Documento eliminado correctamente."}), 200
    except ValueError as error:
        return jsonify({"success": False, "error": str(error)}), 400
    except Exception:
        current_app.logger.exception("Error al eliminar el adjunto.")
        return jsonify({"success": False, "error": "No se pudo eliminar el documento."}), 500

# 16. Descargar o abrir documento adjunto
@pages_bp.route("/incidentes/adjuntos/<int:attachment_id>/descargar")
def descargar_adjunto(attachment_id):
    try:
        adjunto = obtener_adjunto(attachment_id)
        if not adjunto:
            return jsonify({"success": False, "error": "Documento no encontrado."}), 404
        ruta = obtener_ruta_documento(attachment_id)
        if not ruta:
            return jsonify({"success": False, "error": "El archivo no existe en el servidor."}), 404
        return send_file(ruta, as_attachment=False, download_name=adjunto["file_name"])
    except Exception:
        current_app.logger.exception("Error al abrir el documento.")
        return jsonify({"success": False, "error": "No se pudo abrir el documento."}), 500
# 17. Modificar acción
@pages_bp.route("/incidentes/acciones/<int:action_id>/modificar", methods=["POST"])
def ruta_modificar_accion(action_id):
    try:
        datos = request.get_json(silent=True)
        if not isinstance(datos, dict) or not datos:
            return jsonify({"success": False, "error": "No se recibieron datos válidos."}), 400
        user_id = _obtener_user_id()
        accion = modificar_accion(action_id, datos, user_id)
        return jsonify({
            "success": True,
            "mensaje": "Acción modificada correctamente.",
            "accion": convertir_valores_json(dict(accion))
        }), 200
    except ValueError as error:
        return jsonify({"success": False, "error": str(error)}), 400
    except Exception:
        current_app.logger.exception("Error al modificar la acción.")
        return jsonify({"success": False, "error": "No se pudo modificar la acción."}), 500
# 18. Eliminar acción
@pages_bp.route("/incidentes/acciones/<int:action_id>/eliminar", methods=["POST"])
def ruta_eliminar_accion(action_id):
    try:
        user_id = _obtener_user_id()
        eliminar_accion(action_id, user_id)
        return jsonify({
            "success": True,
            "mensaje": "Acción eliminada correctamente."
        }), 200
    except ValueError as error:
        return jsonify({"success": False, "error": str(error)}), 400
    except Exception:
        current_app.logger.exception("Error al eliminar la acción.")
        return jsonify({"success": False, "error": "No se pudo eliminar la acción."}), 500

# Registrar una acción en el incidente
@pages_bp.route("/incidentes/<int:incident_id>/acciones/agregar", methods=["POST"])
def ruta_registrar_accion(incident_id):
    try:
        datos = request.get_json(silent=True) or request.form.to_dict()
        accion = registrar_accion(
            incident_id=incident_id,
            action_type=datos.get("action_type"),
            description=datos.get("description"),
            responsible=datos.get("responsible"),
            action_date=datos.get("action_date") or None,
            evidence=datos.get("evidence"),
            position=int(datos.get("position") or 0),
            user_id=_obtener_user_id()
        )
        return jsonify({
            "success": True,
            "mensaje": "Acción registrada correctamente.",
            "accion": convertir_valores_json(dict(accion))
        }), 201
    except ValueError as error:
        return jsonify({"success": False, "error": str(error)}), 400
    except Exception:
        current_app.logger.exception("Error al registrar la acción.")
        return jsonify({"success": False, "error": "No se pudo registrar la acción."}), 500

@pages_bp.route("/documentos/institucionales", methods=["GET"])
def pagina_documentos_institucionales():
    documentos = listar_pdf_grupos()
    return render_template("documentos_institucionales.html", documentos=documentos)

@pages_bp.route("/documentos/institucionales/<nombre>/ver", methods=["GET"])
def ver_documento_institucional(nombre):
    permitidos = ["plantilla_medida_correctiva.pdf", "Procedimiento_para_medidas_correctivas.pdf"]
    if nombre not in permitidos:
        return jsonify({"success": False, "error": "Documento no permitido."}), 404
    raiz = Path(current_app.root_path)
    carpeta = raiz / "documentos"
    if not carpeta.is_dir():
        carpeta = raiz.parent / "documentos"
    if not (carpeta / nombre).is_file():
        return jsonify({"success": False, "error": "No se encontró el documento."}), 404
    return send_from_directory(carpeta, nombre, mimetype="application/pdf", as_attachment=False)
@pages_bp.route("/documentos/institucionales/<nombre>/descargar", methods=["GET"])
def descargar_documento_institucional(nombre):
    permitidos = ["plantilla_medida_correctiva.pdf", "Procedimiento_para_medidas_correctivas.pdf"]
    if nombre not in permitidos:
        return jsonify({"success": False, "error": "Documento no permitido."}), 404
    raiz = Path(current_app.root_path)
    carpeta = raiz / "documentos"
    if not carpeta.is_dir():
        carpeta = raiz.parent / "documentos"
    if not (carpeta / nombre).is_file():
        return jsonify({"success": False, "error": "No se encontró el documento."}), 404
    return send_from_directory(carpeta, nombre, mimetype="application/pdf", as_attachment=True, download_name=nombre)
@pages_bp.route("/documentos/institucionales/plantilla/subir", methods=["POST"])
def subir_plantilla_medida_correctiva():
    archivo = request.files.get("archivo")
    if not archivo or not archivo.filename:
        return jsonify({"success": False, "error": "Selecciona la plantilla completada."}), 400
    if not archivo.filename.lower().endswith(".pdf"):
        return jsonify({"success": False, "error": "Solo se permiten archivos PDF."}), 400
    contenido = archivo.read(20 * 1024 * 1024 + 1)
    if not contenido or len(contenido) > 20 * 1024 * 1024 or not contenido.startswith(b"%PDF-"):
        return jsonify({"success": False, "error": "El archivo no es un PDF válido o supera los 20 MB."}), 400
    carpeta_configurada = current_app.config.get("UPLOAD_FOLDER")
    if not carpeta_configurada:
        return jsonify({"success": False, "error": "La aplicación no tiene configurada la carpeta de carga UPLOAD_FOLDER."}), 500
    carpeta_destino = Path(carpeta_configurada)
    carpeta_destino.mkdir(parents=True, exist_ok=True)
    nombre_guardado = f"plantilla_medida_correctiva_completada_{uuid4().hex}.pdf"
    (carpeta_destino / nombre_guardado).write_bytes(contenido)
    return jsonify({"success": True, "nombre_guardado": nombre_guardado})