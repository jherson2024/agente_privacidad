
from flask import Blueprint, render_template, request, current_app, jsonify, url_for
import requests
from app.services.incident_service import get_all_incidents, get_incident_by_id, convertir_valores_json
from app.services.analysis_service import analizar_incidente
from app.services.documentos_service import guardar_pdf_grupo
from app.services.analisis_respuesta_service import procesar_respuesta_ia

pages_bp = Blueprint("pages", __name__)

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
    return render_template(
        "panel_principal.html",
        resumen={"abiertos": 0, "criticos": 0, "en_proceso": 0, "cerrados": 0},
        prioritarios=[],
        incidentes=[],
        filtros=filtros
    )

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
    return render_template("lista_incidentes.html", incidentes=[], filtros=filtros)

# 3. Mostrar página de análisis
@pages_bp.route("/incidentes/analisis", methods=["GET", "POST"])
@pages_bp.route("/incidentes/analisis/<int:incident_id>", methods=["GET", "POST"])
def analisis_incidente(incident_id=None):
    descripcion = (
        request.form.get("descripcion", "").strip()
        if request.method == "POST"
        else request.args.get("descripcion", "").strip()
    )
    error = None
    if request.method == "POST" and not descripcion:
        error = "Debes ingresar una descripción del incidente."
    return render_template(
        "analisis_incidente.html",
        analisis={},
        incidente={},
        fundamento_documental=[],
        incident_id=incident_id,
        descripcion=descripcion,
        error=error,
        procesando=bool(descripcion)
    )

# 4. Vista de incidentes similares
@pages_bp.route("/incidentes/similares", methods=["GET"])
def vista_incidentes_similares():
    descripcion = request.args.get("descripcion", "").strip()
    incident_id = request.args.get("incident_id", type=int)
    if incident_id:
        url_regreso = url_for("pages.analisis_incidente", incident_id=incident_id)
    else:
        url_regreso = url_for("pages.analisis_incidente", descripcion=descripcion)
    return render_template(
        "incidentes_similares.html",
        descripcion=descripcion,
        incident_id=incident_id,
        url_regreso=url_regreso,
        api_url=url_for("incidents.api_incidentes_similares")
    )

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
        return jsonify({
            "timeout": True,
            "error": "EL TIEMPO DE ESPERA DE LA IA HA EXPIRADO. Ollama no respondió dentro del tiempo permitido."
        }), 504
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
        return jsonify({
            "success": False,
            "error": "No se pudo guardar el documento PDF."
        }), 500

# 7. Chat con agente IA
@pages_bp.route("/agente/chat")
def chat_agente():
    return render_template("chat_agente.html")

# 8. Formulario de registro
@pages_bp.route("/incidentes/nuevo")
def formulario_incidente():
    return render_template(
        "formulario_incidente.html",
        incidente=None,
        error=None,
        resultado=None
    )

# 9. Formulario de edición
@pages_bp.route("/incidentes/editar/<int:incident_id>")
def editar_incidente(incident_id):
    try:
        incidente = get_incident_by_id(incident_id)
        if not incidente:
            return render_template(
                "formulario_incidente.html",
                incidente=None,
                incident_id=None,
                error="No se encontró el incidente solicitado.",
                resultado=None
            ), 404
        return render_template(
            "formulario_incidente.html",
            incidente=incidente,
            incident_id=incident_id,
            error=None,
            resultado=None
        )
    except Exception:
        current_app.logger.exception("Error al cargar el incidente para editar.")
        return render_template(
            "formulario_incidente.html",
            incidente=None,
            incident_id=incident_id,
            error="No se pudo cargar la información del incidente.",
            resultado=None
        ), 500

# 10. Guardado de incidentes
@pages_bp.route("/incidentes/guardar", methods=["POST"])
def guardar_incidente():
    return render_template(
        "formulario_incidente.html",
        incidente=request.form,
        error="El guardado en la base de datos todavía no está implementado.",
        resultado=None
    )

# 11. Historial del incidente
@pages_bp.route("/incidentes/historial/<int:incident_id>")
def historial_incidente(incident_id):
    connection = None
    try:
        incidente = get_incident_by_id(incident_id)
        if not incidente:
            return render_template(
                "historial_incidente.html",
                incidente=None,
                historial=[],
                acciones=[]
            ), 404
        from app.database import get_db_connection
        connection = get_db_connection()
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id, event_type, changed_at, actor,
                       description, recipients_snapshot, changed_by_id
                FROM demo.core_incidenthistory
                WHERE incident_id = %s
                ORDER BY changed_at DESC, id DESC;
            """, (incident_id,))
            historial = [
                convertir_valores_json(dict(evento))
                for evento in cursor.fetchall()
            ]
            cursor.execute("""
                SELECT id, incident_id, action_type, responsible,
                       action_date, description, evidence, position
                FROM demo.core_incidentaction
                WHERE incident_id = %s
                ORDER BY position ASC, action_date ASC, id ASC;
            """, (incident_id,))
            acciones = [
                convertir_valores_json(dict(accion))
                for accion in cursor.fetchall()
            ]
        return render_template(
            "historial_incidente.html",
            incidente=incidente,
            historial=historial,
            acciones=acciones
        )
    except Exception:
        current_app.logger.exception("Error al cargar el expediente del incidente.")
        return render_template(
            "historial_incidente.html",
            incidente=None,
            historial=[],
            acciones=[]
        ), 500
    finally:
        if connection:
            connection.close()
