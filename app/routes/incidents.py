#app/routes/incidents.py
import time
import logging
import importlib
import requests
import json
from flask import Blueprint, request, jsonify
from app.services.incident_service import get_all_incidents
log = logging.getLogger("startup.incidents")
incidents_bp = Blueprint("incidents", __name__)
_analysis_function = None

def obtener_analizador():
    global _analysis_function
    if _analysis_function is None:
        inicio = time.perf_counter()
        log.info("[INCIDENTS] Cargando analysis_service bajo demanda")
        modulo = importlib.import_module("app.services.analysis_service")
        _analysis_function = modulo.analizar_incidente
        log.info(
            "[INCIDENTS] analysis_service cargado en %.3fs",
            time.perf_counter() - inicio
        )
    return _analysis_function

@incidents_bp.route("/api/analizar", methods=["POST"])
def analizar():
    inicio_peticion = time.perf_counter()
    log.info("[TIEMPOS] Petición recibida en /api/analizar")
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        return jsonify({"error": "Se esperaba un objeto JSON válido."}), 400
    descripcion = datos.get("descripcion_evento", "")
    if not isinstance(descripcion, str) or not descripcion.strip():
        return jsonify({"error": "Debes describir el incidente."}), 400
    if len(descripcion) > 2000:
        return jsonify({"error": "La descripción no debe superar los 2000 caracteres."}), 400
    try:
        inicio_carga = time.perf_counter()
        log.info("[TIEMPOS] Antes de obtener_analizador()")
        analizar_incidente = obtener_analizador()
        log.info(
            "[TIEMPOS] obtener_analizador() tardó %.3fs",
            time.perf_counter() - inicio_carga
        )
        inicio_ejecucion = time.perf_counter()
        log.info("[TIEMPOS] Antes de analizar_incidente()")
        resultado = analizar_incidente(datos)
        log.info(
            "[TIEMPOS] analizar_incidente() tardó %.3fs",
            time.perf_counter() - inicio_ejecucion
        )
        log.info(
            "[TIEMPOS] Petición completa en %.3fs",
            time.perf_counter() - inicio_peticion
        )
        return jsonify(resultado), 200
    except requests.exceptions.ConnectionError:
        return jsonify({
            "error": "No se pudo conectar con Ollama. Comprueba que esté ejecutándose."
        }), 503
    except requests.exceptions.Timeout:
        return jsonify({
            "error": "El análisis tardó demasiado. Inténtalo nuevamente."
        }), 504
    except (json.JSONDecodeError, ValueError, KeyError):
        return jsonify({
            "error": "El modelo devolvió una respuesta que no se pudo procesar."
        }), 502
    except requests.exceptions.RequestException:
        return jsonify({
            "error": "Ocurrió un error al comunicarse con Ollama."
        }), 502

@incidents_bp.route("/api/chat", methods=["POST"])
def chat():
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        return jsonify({"error": "Se esperaba un objeto JSON válido."}), 400
    mensaje = datos.get("mensaje", "")
    historial = datos.get("historial", [])
    if not isinstance(mensaje, str) or not mensaje.strip():
        return jsonify({"error": "Escribe un mensaje para el agente."}), 400
    if len(mensaje) > 2000:
        return jsonify({"error": "El mensaje no debe superar los 2000 caracteres."}), 400
    if not isinstance(historial, list):
        return jsonify({"error": "El historial debe ser una lista válida."}), 400
    try:
        from app.services.chat_service import conversar
        resultado = conversar(mensaje, historial)
        return jsonify(resultado), 200
    except requests.exceptions.ConnectionError:
        return jsonify({"error": "No se pudo conectar con Ollama. Comprueba que esté ejecutándose."}), 503
    except requests.exceptions.Timeout:
        return jsonify({"error": "El agente tardó demasiado en responder. Inténtalo nuevamente."}), 504
    except ValueError as error:
        return jsonify({"error": str(error)}), 400
    except requests.exceptions.RequestException:
        log.exception("[CHAT] Error al comunicarse con Ollama")
        return jsonify({"error": "Ocurrió un error al comunicarse con Ollama."}), 502
    except Exception:
        log.exception("[CHAT] Error inesperado")
        return jsonify({"error": "Ocurrió un error interno al procesar el mensaje."}), 500

@incidents_bp.route("/api/incidentes", methods=["GET"])
def listar_incidentes():
    try:
        incidentes = get_all_incidents()
        return jsonify({
            "total": len(incidentes),
            "incidentes": incidentes
        }), 200
    except Exception:
        log.exception("[INCIDENTS] Error al obtener la lista de incidentes")
        return jsonify({
            "error": "Ocurrió un error al obtener los incidentes."
        }), 500