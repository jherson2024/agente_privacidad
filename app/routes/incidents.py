
import time
import logging
import importlib
import requests
from flask import Blueprint, request, jsonify
from app.services.incident_service import get_all_incidents, buscar_incidentes_similares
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
        log.info("[INCIDENTS] analysis_service cargado en %.3fs", time.perf_counter() - inicio)
    return _analysis_function
# 1. Analizar incidente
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
        analizar_incidente = obtener_analizador()
        log.info("[TIEMPOS] obtener_analizador() tardó %.3fs", time.perf_counter() - inicio_carga)
        inicio_ejecucion = time.perf_counter()
        resultado = analizar_incidente(datos)
        log.info("[TIEMPOS] analizar_incidente() tardó %.3fs", time.perf_counter() - inicio_ejecucion)
        if not isinstance(resultado, dict):
            raise ValueError("La IA devolvió una respuesta con formato incorrecto.")
        if not resultado.get("success"):
            raise ValueError("No se pudo completar el análisis del incidente.")
        respuesta = resultado.get("respuesta")
        if not isinstance(respuesta, str) or not respuesta.strip():
            raise ValueError("La IA no proporcionó una respuesta de evaluación.")
        opciones = resultado.get("opciones", {})
        if not isinstance(opciones, dict):
            raise ValueError("Las opciones del análisis tienen un formato incorrecto.")
        log.info("[TIEMPOS] Petición completa en %.3fs", time.perf_counter() - inicio_peticion)
        return jsonify({
            "success": True,
            "respuesta": respuesta,
            "opciones": opciones,
            "fragmentos_recuperados": resultado.get("fragmentos_recuperados", []),
            "modo": resultado.get("modo", "ollama_con_rag")
        }), 200
    except requests.exceptions.ConnectionError:
        return jsonify({"error": "No se pudo conectar con Ollama. Comprueba que esté ejecutándose."}), 503
    except requests.exceptions.Timeout:
        return jsonify({"error": "El análisis tardó demasiado. Inténtalo nuevamente."}), 504
    except (ValueError, KeyError) as error:
        log.exception("[INCIDENTS] No se pudo procesar la respuesta de la IA")
        return jsonify({"error": str(error) or "El modelo devolvió una respuesta que no se pudo procesar."}), 502
    except requests.exceptions.RequestException:
        log.exception("[INCIDENTS] Error al comunicarse con Ollama")
        return jsonify({"error": "Ocurrió un error al comunicarse con Ollama."}), 502
    except Exception:
        log.exception("[INCIDENTS] Error inesperado durante el análisis")
        return jsonify({"error": "Ocurrió un error interno al analizar el incidente."}), 500
# 2. Chat independiente del análisis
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
# 3. Listar incidentes
@incidents_bp.route("/api/incidentes", methods=["GET"])
def listar_incidentes():
    try:
        incidentes = get_all_incidents()
        print("DESCRIPCIÓN EN ENDPOINT:", repr(incidentes[0]["description"]) if incidentes else "Sin registros")
        return jsonify({"total": len(incidentes), "incidentes": incidentes}), 200
    except Exception:
        log.exception("[INCIDENTS] Error al obtener la lista de incidentes")
        return jsonify({"error": "Ocurrió un error al obtener los incidentes."}), 500

# 3. Chat del análisis de incidentes con RAG dinámico
@incidents_bp.route("/api/analisis/conversar", methods=["POST"])
def conversar_analisis():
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
        inicio = time.perf_counter()
        modulo = importlib.import_module("app.services.analysis_service")
        conversar_incidente = modulo.conversar_incidente
        resultado = conversar_incidente({
            "mensaje": mensaje.strip(),
            "historial": historial
        })
        if not isinstance(resultado, dict) or not resultado.get("success"):
            raise ValueError("No se pudo completar la respuesta del agente.")
        respuesta = resultado.get("respuesta")
        if not isinstance(respuesta, str) or not respuesta.strip():
            raise ValueError("La IA no proporcionó una respuesta válida.")
        opciones = resultado.get("opciones", {})
        fragmentos = resultado.get("fragmentos_recuperados", [])
        if not isinstance(opciones, dict):
            opciones = {}
        if not isinstance(fragmentos, list):
            fragmentos = []
        log.info("[ANALISIS CHAT] Procesado en %.3fs. Fragmentos: %s", time.perf_counter() - inicio, len(fragmentos))
        return jsonify({
            "success": True,
            "respuesta": respuesta,
            "opciones": opciones,
            "fragmentos_recuperados": fragmentos,
            "modo": resultado.get("modo", "ollama_con_rag")
        }), 200
    except requests.exceptions.ConnectionError:
        return jsonify({"error": "No se pudo conectar con Ollama. Comprueba que esté ejecutándose."}), 503
    except requests.exceptions.Timeout:
        return jsonify({"error": "El agente tardó demasiado en responder. Inténtalo nuevamente."}), 504
    except ValueError as error:
        log.exception("[ANALISIS CHAT] Error en la respuesta.")
        return jsonify({"error": str(error)}), 422
    except requests.exceptions.RequestException:    
        log.exception("[ANALISIS CHAT] Error de comunicación con Ollama.")
        return jsonify({"error": "Ocurrió un error al comunicarse con Ollama."}), 502
    except Exception:
        log.exception("[ANALISIS CHAT] Error inesperado.")
        return jsonify({"error": "Ocurrió un error interno al procesar el mensaje."}), 500


# Buscar incidentes similares
@incidents_bp.route("/api/incidentes/similares", methods=["POST"])
def api_incidentes_similares():
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        return jsonify({"success": False, "error": "Se esperaba un objeto JSON válido."}), 400
    descripcion = datos.get("descripcion", "")
    exclude_id = datos.get("exclude_id")
    if not isinstance(descripcion, str) or not descripcion.strip():
        return jsonify({"success": False, "error": "Se necesita la descripción del incidente para buscar similitudes."}), 400
    if len(descripcion) > 5000:
        return jsonify({"success": False, "error": "La descripción supera el límite permitido."}), 400
    try:
        resultados = buscar_incidentes_similares(
            descripcion=descripcion,
            exclude_id=exclude_id,
            top_k=50
        )
        return jsonify({
            "success": True,
            "total": len(resultados),
            "incidentes": resultados
        }), 200
    except Exception:
        log.exception("[INCIDENTS] Error al buscar incidentes similares.")
        return jsonify({
            "success": False,
            "error": "No se pudieron buscar incidentes similares."
        }), 500
