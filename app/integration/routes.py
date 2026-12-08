"""API de servicio /servicio/v1 (máquina a máquina).

Operaciones reales expuestas (todas de solo lectura o de análisis; ninguna escribe
en la base de datos ni tiene efectos externos):

  GET  /servicio/v1/info                    descripción del agente y sus operaciones
  POST /servicio/v1/analizar                análisis de un incidente con RAG + Ollama
  POST /servicio/v1/analisis/conversar      seguimiento conversacional del análisis
  POST /servicio/v1/chat                    consulta general sobre normativa
  POST /servicio/v1/incidentes/similares    búsqueda TF-IDF de incidentes registrados
  GET  /servicio/v1/incidentes              lista de incidentes (no eliminados)
  GET  /servicio/v1/incidentes/<id>         detalle de un incidente
"""
import logging
import psycopg2
import requests
from flask import Blueprint, request
from app import config
from app.integration import contratos
from app.integration.auth import requiere_token
from app.integration.respuestas import ok, error, iniciar_peticion

log = logging.getLogger(__name__)
servicio_bp = Blueprint("servicio", __name__, url_prefix="/servicio/v1")

CAMPOS_RESUMEN = ("id", "incident_code", "title", "incident_type", "status", "severity", "impact",
                  "incident_date", "detection_date", "involves_personal_data", "num_affected_subjects",
                  "compromised_system", "resolved_date")


@servicio_bp.before_request
def _antes():
    iniciar_peticion()


def _json():
    if not request.is_json:
        raise contratos.ErrorValidacion("Content-Type debe ser application/json.")
    return request.get_json(silent=True)


def _manejar(operacion):
    """Ejecuta la operación y traduce las excepciones a errores uniformes."""
    try:
        return operacion()
    except contratos.ErrorValidacion as e:
        return error("ENTRADA_INVALIDA", str(e), 400, {"campo": e.campo} if e.campo else None)
    except requests.exceptions.ConnectTimeout:
        # No se pudo ni abrir la conexión: el servicio no está disponible (no es un análisis lento).
        return error("IA_NO_DISPONIBLE", "No se pudo conectar con Ollama.", 503)
    except requests.exceptions.Timeout:
        return error("IA_TIEMPO_AGOTADO", "El modelo de IA no respondió dentro del tiempo permitido.", 504)
    except requests.exceptions.ConnectionError:
        return error("IA_NO_DISPONIBLE", "No se pudo conectar con Ollama.", 503)
    except requests.exceptions.RequestException:
        log.exception("[SERVICIO] Error HTTP con Ollama")
        return error("IA_ERROR", "Error al comunicarse con el modelo de IA.", 502)
    except psycopg2.OperationalError:
        log.exception("[SERVICIO] PostgreSQL no disponible")
        return error("BD_NO_DISPONIBLE", "No se pudo conectar con PostgreSQL.", 503)
    except psycopg2.Error:
        log.exception("[SERVICIO] Error de PostgreSQL")
        return error("BD_ERROR", "Error al consultar PostgreSQL.", 500)
    except ValueError as e:
        log.warning("[SERVICIO] Salida no válida: %s", e)
        return error("SALIDA_IA_INVALIDA", str(e), 502)
    except Exception:
        log.exception("[SERVICIO] Error interno")
        return error("ERROR_INTERNO", "Error interno del agente.", 500)


@servicio_bp.route("/info", methods=["GET"])
@requiere_token
def info():
    return ok({
        "nombre": "Agente de Gestión de Incidentes y Brechas de Privacidad",
        "grupo": "Grupo 4",
        "agent_id": config.id_agente(),
        "agent_id_estado": "asignado" if config.id_agente() else "pendiente de asignación por el administrador",
        "version": config.VERSION,
        "modelo_ia": config.ollama_modelo(),
        "controles_iso27701": ["A.3.11", "A.3.12"],
        "operaciones": [
            {"metodo": "POST", "ruta": "/servicio/v1/analizar", "escribe_datos": False},
            {"metodo": "POST", "ruta": "/servicio/v1/analisis/conversar", "escribe_datos": False},
            {"metodo": "POST", "ruta": "/servicio/v1/chat", "escribe_datos": False},
            {"metodo": "POST", "ruta": "/servicio/v1/incidentes/similares", "escribe_datos": False},
            {"metodo": "GET", "ruta": "/servicio/v1/incidentes", "escribe_datos": False},
            {"metodo": "GET", "ruta": "/servicio/v1/incidentes/<id>", "escribe_datos": False},
        ],
    })


@servicio_bp.route("/analizar", methods=["POST"])
@requiere_token
def analizar():
    def operacion():
        entrada = contratos.entrada_analizar(_json())
        from app.services.analysis_service import analizar_incidente
        return ok(contratos.salida_analisis(analizar_incidente(entrada)))
    return _manejar(operacion)


@servicio_bp.route("/analisis/conversar", methods=["POST"])
@requiere_token
def conversar_analisis():
    def operacion():
        entrada = contratos.entrada_conversar_analisis(_json())
        from app.services.analysis_service import conversar_incidente
        return ok(contratos.salida_analisis(conversar_incidente(entrada)))
    return _manejar(operacion)


@servicio_bp.route("/chat", methods=["POST"])
@requiere_token
def chat():
    def operacion():
        entrada = contratos.entrada_chat(_json())
        from app.services.chat_service import conversar
        return ok(contratos.salida_chat(conversar(entrada["mensaje"], entrada["historial"])))
    return _manejar(operacion)


@servicio_bp.route("/incidentes/similares", methods=["POST"])
@requiere_token
def similares():
    def operacion():
        entrada = contratos.entrada_similares(_json())
        from app.services.incident_service import buscar_incidentes_similares
        resultados = buscar_incidentes_similares(entrada["descripcion"], entrada["excluir_id"], entrada["top_k"])
        items = [{**{k: r.get(k) for k in CAMPOS_RESUMEN}, "similitud": r.get("similitud")} for r in resultados]
        return ok({"total": len(items), "incidentes": items})
    return _manejar(operacion)


@servicio_bp.route("/incidentes", methods=["GET"])
@requiere_token
def incidentes():
    def operacion():
        from app.services.incident_service import get_all_incidents
        items = [{k: r.get(k) for k in CAMPOS_RESUMEN} for r in get_all_incidents()]
        return ok({"total": len(items), "incidentes": items})
    return _manejar(operacion)


@servicio_bp.route("/incidentes/<int:incident_id>", methods=["GET"])
@requiere_token
def incidente(incident_id):
    def operacion():
        from app.services.incident_service import get_incident_by_id
        datos = get_incident_by_id(incident_id)
        if not datos:
            return error("NO_ENCONTRADO", "El incidente no existe o fue eliminado.", 404)
        return ok(datos)
    return _manejar(operacion)


@servicio_bp.errorhandler(405)
def _metodo_no_permitido(_e):
    return error("METODO_NO_PERMITIDO", "Método HTTP no permitido para esta operación.", 405)
