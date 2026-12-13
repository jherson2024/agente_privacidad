import os

import time
import logging
import requests

log = logging.getLogger("startup.report_service")

def procesar_reporte(formulario):
    inicio = time.perf_counter()
    log.info("[REPORT] Iniciando procesamiento del reporte")
    datos = formulario.to_dict()
    datos["affected_cid"] = formulario.getlist("affected_cid")
    datos["descripcion_evento"] = datos.get("texto_libre", "").strip()
    if not datos["descripcion_evento"]:
        log.warning("[REPORT] Descripción del incidente vacía")
        return None, "Escribe una descripción del incidente."
    log.info(
        "[REPORT] Formulario validado en %.3fs; descripción: %s caracteres",
        time.perf_counter() - inicio,
        len(datos["descripcion_evento"])
    )
    try:
        log.info("[REPORT] Enviando POST a /api/analizar; timeout=60s")
        inicio_peticion = time.perf_counter()
        respuesta = requests.post(
            f"http://127.0.0.1:{os.getenv('PORT', '8000')}/api/analizar",
            json=datos,
            timeout=60
        )
        log.info(
            "[REPORT] /api/analizar respondió HTTP %s en %.2fs",
            respuesta.status_code,
            time.perf_counter() - inicio_peticion
        )
        try:
            resultado = respuesta.json()
        except ValueError:
            log.warning("[REPORT] Respuesta no JSON: %s", respuesta.text[:500])
            return None, "El agente devolvió una respuesta no válida."
        if respuesta.status_code != 200:
            log.error("[REPORT] Error del agente: %s", resultado)
            return None, resultado.get(
                "error",
                "No se pudo analizar el incidente."
            )
        if not isinstance(resultado, dict):
            log.warning("[REPORT] La respuesta no es un objeto JSON")
            return None, "El agente devolvió una respuesta no válida."
        resultado = {
            "recomendacion_acciones": resultado.get("recomendacion_acciones", []),
            "fundamento_documental": resultado.get("fundamento_documental", [])
        }
        log.info(
            "[REPORT] Procesamiento completado en %.2fs",
            time.perf_counter() - inicio
        )
        return resultado, None
    except requests.exceptions.Timeout:
        log.error("[REPORT] TIMEOUT: /api/analizar superó los 60 segundos")
        return None, "El análisis superó el tiempo de espera."
    except requests.RequestException as e:
        log.error(
            "[REPORT] Error de conexión con el agente: %s: %s",
            type(e).__name__,
            e
        )
        return None, "No se pudo conectar con el servicio de análisis."
