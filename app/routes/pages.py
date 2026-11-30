from flask import Blueprint, render_template, request, current_app, jsonify
import requests
from app.services.incident_service import get_all_incidents
from app.services.analysis_service import analizar_incidente
from app.services.incident_service import get_all_incidents, get_incident_by_id
pages_bp = Blueprint("pages", __name__)
from app.services.incident_service import get_all_incidents, get_incident_by_id
from app.services.incident_service import get_all_incidents, get_incident_by_id, convertir_valores_json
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
        resumen={
            "abiertos": 0,
            "criticos": 0,
            "en_proceso": 0,
            "cerrados": 0
        },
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
    return render_template(
        "lista_incidentes.html",
        incidentes=[],
        filtros=filtros
    )

# 3. Mostrar inmediatamente la página de análisis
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

# 4. Procesar el análisis con IA
@pages_bp.route("/incidentes/analisis/procesar", methods=["POST"])
def procesar_analisis_incidente():
    datos = request.get_json(silent=True) or {}
    descripcion = datos.get("descripcion", "").strip()
    if not descripcion:
        return jsonify({
            "error": "Debes ingresar una descripción del incidente."
        }), 400
    try:
        resultado = analizar_incidente({"descripcion": descripcion})
        incidente = resultado.get("incidente", {})
        datos_analisis = resultado.get("analisis", {})
        analisis = {**incidente, **datos_analisis}
        analisis["description"] = incidente.get("description") or descripcion
        analisis["recomendaciones"] = datos_analisis.get(
            "recomendacion_acciones", []
        )
        analisis["pendientes"] = datos_analisis.get(
            "informacion_faltante", []
        )
        analisis["personal_data"] = (
            "Sí" if incidente.get("involves_personal_data") is True
            else "No" if incidente.get("involves_personal_data") is False
            else "Por determinar"
        )
        return jsonify({
            "success": True,
            "analisis": analisis,
            "fundamento_documental": resultado.get(
                "fundamento_documental", []
            )
        })
    except requests.exceptions.Timeout:
        current_app.logger.warning(
            "Se agotó el tiempo de espera al consultar Ollama."
        )
        return jsonify({
            "timeout": True,
            "error": "EL TIEMPO DE ESPERA DE LA IA HA EXPIRADO. Ollama no respondió dentro del tiempo permitido."
        }), 504
    except Exception:
        current_app.logger.exception(
            "Error al analizar el incidente con IA."
        )
        return jsonify({
            "error": "No se pudo completar el análisis. Verifica que Ollama esté disponible e inténtalo nuevamente."
        }), 500

# 5. Chat con agente IA
@pages_bp.route("/agente/chat")
def chat_agente():
    return render_template("chat_agente.html")

# 6. Formulario de registro
@pages_bp.route("/incidentes/nuevo")
def formulario_incidente():
    return render_template(
        "formulario_incidente.html",
        incidente=None,
        error=None,
        resultado=None
    )

# 7. Formulario de edición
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

# 8. Guardado de incidentes
@pages_bp.route("/incidentes/guardar", methods=["POST"])
def guardar_incidente():
    return render_template(
        "formulario_incidente.html",
        incidente=request.form,
        error="El guardado en la base de datos todavía no está implementado.",
        resultado=None
    )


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
            # CONSULTAR HISTORIAL DEL INCIDENTE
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
            # CONSULTAR ACCIONES DEL INCIDENTE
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
        current_app.logger.exception(
            "Error al cargar el expediente del incidente."
        )
        return render_template(
            "historial_incidente.html",
            incidente=None,
            historial=[],
            acciones=[]
        ), 500
    finally:
        if connection:
            connection.close()
