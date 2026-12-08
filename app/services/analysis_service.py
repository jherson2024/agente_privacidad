
import json
import time
import logging
import requests
from threading import Lock
from app.services.rag_service import RAGService
logger = logging.getLogger(__name__)
from app import config
OLLAMA_URL = config.ollama_base_url() + "/api/generate"
MODEL = config.ollama_modelo()
_rag_service = None
_rag_lock = Lock()
def obtener_rag_service():
    global _rag_service
    if _rag_service is None:
        with _rag_lock:
            if _rag_service is None:
                _rag_service = RAGService()
    return _rag_service
PROMPT = """Evalúa el incidente de privacidad utilizando la descripción y el contexto documental recuperado.
Devuelve exclusivamente JSON válido, sin Markdown:
{
  "respuesta": "aqui colocas que debe hacer, o ayudarle a encaminar lo que podria seguir",
  "opciones": {
    "registrar_incidente": true,
    "ver_registros_similares": false,
    "descargar_plantilla_medidas": true,
    "ver_procedimiento_medidas": true,
    "descartar_analisis": false
  }
}
REGLAS:
- Responde en un solo párrafo, claro y breve.
- Evalúa el incidente, sus posibles consecuencias y qué conviene hacer.
- Usa solo documentos recuperados para justificar recomendaciones.
DESCRIPCIÓN:
"""
def analizar_incidente(datos):
    inicio = time.perf_counter()
    descripcion = str(datos.get("descripcion_evento") or datos.get("descripcion") or "").strip()
    logger.info("[ANALISIS] Inicio. Modelo: %s. Descripción: %s caracteres", MODEL, len(descripcion))
    if not descripcion:
        raise ValueError("La descripción del incidente está vacía.")
    fuentes = []
    t_rag = time.perf_counter()
    try:
        logger.info("[RAG] Iniciando búsqueda documental.")
        rag_service = obtener_rag_service()
        fuentes = rag_service.buscar_conocimiento(descripcion=descripcion, top_k=5)
        bloques = []
        for numero, fuente in enumerate(fuentes, start=1):
            bloques.append(
                f"[Fragmento {numero}]\n"
                f"ID: {fuente.get('id', 'No disponible')}\n"
                f"Documento: {fuente.get('source', 'Fuente no especificada')}\n"
                f"Sección: {fuente.get('section', 'No disponible')}\n"
                f"Título: {fuente.get('title', 'No disponible')}\n"
                f"Tipo: {fuente.get('type', 'No disponible')}\n"
                f"Relevancia: {float(fuente.get('score', 0.0)):.3f}\n"
                f"Contenido:\n{fuente.get('text', '')}"
            )
        contexto = "\n\n".join(bloques)
        if not contexto:
            contexto = "No se encontraron documentos pertinentes. No inventes referencias."
        logger.info("[RAG] %s fuentes recuperadas en %.3fs", len(fuentes), time.perf_counter() - t_rag)
    except Exception:
        logger.exception("[RAG] Error al recuperar documentación.")
        fuentes = []
        contexto = "No se pudo recuperar documentación. No inventes referencias documentales."
    prompt = PROMPT + descripcion[:2000] + "\n\nCONTEXTO DOCUMENTAL RECUPERADO:\n" + contexto[:5000] + "\n\nDevuelve únicamente el JSON solicitado."
    t_ollama = time.perf_counter()
    try:
        respuesta_http = requests.post(
            OLLAMA_URL,
            json={
                "model": MODEL,
                "prompt": prompt,
                "stream": False,
                "think": False,
                "format": "json",
                "options": {
                    "temperature": 0,
                    "num_predict": 400,
                    "num_ctx": 4096,
                    "num_thread": 4
                }
            },
            timeout=(config.ollama_timeout_conexion(), config.ollama_timeout_analisis())
        )
        respuesta_http.raise_for_status()
        cuerpo = respuesta_http.json()
        contenido = str(cuerpo.get("response", "")).strip()
        logger.info("[OLLAMA] Tiempo: %.3fs. Tokens: %s", time.perf_counter() - t_ollama, cuerpo.get("eval_count"))
        try:
            resultado = json.loads(contenido)
        except json.JSONDecodeError:
            logger.warning("[ANALISIS] La IA devolvió contenido que no es JSON.")
            resultado = {"respuesta": contenido, "opciones": {}}
        if not isinstance(resultado, dict):
            raise ValueError("La IA devolvió una estructura JSON incorrecta.")
        respuesta = resultado.get("respuesta") or resultado.get("resumen")
        if not isinstance(respuesta, str) or not respuesta.strip():
            raise ValueError("La IA no proporcionó una respuesta de evaluación.")
        opciones_recibidas = resultado.get("opciones", {})
        if not isinstance(opciones_recibidas, dict):
            opciones_recibidas = {}
        nombres_opciones = [
            "registrar_incidente",
            "ver_registros_similares",
            "descargar_plantilla_medidas",
            "ver_procedimiento_medidas",
            "descartar_analisis"
        ]
        opciones = {nombre: opciones_recibidas.get(nombre) is True for nombre in nombres_opciones}
        fragmentos_recuperados = [
            {
                "id": fuente.get("id", ""),
                "documento": fuente.get("source", "Fuente no especificada"),
                "seccion": fuente.get("section", ""),
                "titulo": fuente.get("title", ""),
                "tipo": fuente.get("type", ""),
                "contenido": fuente.get("text", ""),
                "relevancia": round(float(fuente.get("score", 0.0)), 4)
            }
            for fuente in fuentes
        ]
        logger.info("[ANALISIS] Evaluación completada en %.3fs", time.perf_counter() - inicio)
        return {
            "success": True,
            "respuesta": respuesta.strip(),
            "opciones": opciones,
            "fragmentos_recuperados": fragmentos_recuperados,
            "modo": "ollama_con_rag"
        }
    except requests.exceptions.Timeout:
        logger.exception("[OLLAMA] Tiempo de espera agotado.")
        raise
    except requests.exceptions.RequestException:
        logger.exception("[OLLAMA] Error de comunicación.")
        raise


def conversar_incidente(datos):
    inicio = time.perf_counter()
    mensaje = str(datos.get("mensaje") or datos.get("mensaje_usuario") or "").strip()
    historial = datos.get("historial", [])
    if not mensaje:
        raise ValueError("El mensaje está vacío.")
    if not isinstance(historial, list):
        historial = []
    historial = historial[-10:]
    # Construir contexto conversacional para orientar la búsqueda RAG
    mensajes_contexto = []
    for item in historial:
        if isinstance(item, dict):
            rol = str(item.get("rol") or item.get("role") or "").strip().lower()
            contenido = str(item.get("contenido") or item.get("content") or "").strip()
            if rol in ("user", "usuario", "assistant", "asistente") and contenido:
                mensajes_contexto.append(f"{rol}: {contenido[:1000]}")
    consulta_rag = "\n".join(mensajes_contexto[-6:] + [f"usuario: {mensaje}"])
    fuentes = []
    try:
        rag_service = obtener_rag_service()
        fuentes = rag_service.buscar_conocimiento(descripcion=consulta_rag, top_k=5)
        bloques = []
        for numero, fuente in enumerate(fuentes, start=1):
            bloques.append(
                f"[Fragmento {numero}]\n"
                f"ID: {fuente.get('id', 'No disponible')}\n"
                f"Documento: {fuente.get('source', 'Fuente no especificada')}\n"
                f"Sección: {fuente.get('section', 'No disponible')}\n"
                f"Título: {fuente.get('title', 'No disponible')}\n"
                f"Tipo: {fuente.get('type', 'No disponible')}\n"
                f"Relevancia: {float(fuente.get('score', 0.0)):.3f}\n"
                f"Contenido:\n{fuente.get('text', '')}"
            )
        contexto = "\n\n".join(bloques) or "No se encontraron documentos pertinentes. No inventes referencias."
    except Exception:
        logger.exception("[RAG] Error al recuperar documentación para el chat.")
        fuentes = []
        contexto = "No se pudo recuperar documentación. No inventes referencias documentales."
    historial_texto = "\n".join(mensajes_contexto)
    instrucciones = """Continúa una conversación sobre gestión de incidentes de privacidad.
Responde exclusivamente JSON válido, sin Markdown, con esta estructura:
{
  "respuesta": "Respuesta clara y útil para el mensaje actual",
  "opciones": {
    "registrar_incidente": false,
    "ver_registros_similares": false,
    "descargar_plantilla_medidas": false,
    "ver_procedimiento_medidas": false,
    "descartar_analisis": false
  }
}
REGLAS:
- Responde al mensaje actual considerando el historial de la conversación.
- La conversación puede cambiar de tema; adapta la búsqueda documental a cada nueva consulta.
- Utiliza los fragmentos recuperados para fundamentar las respuestas sobre privacidad.
- La respuesta debe ser breve, clara y en un solo párrafo.
HISTORIAL:
"""
    prompt = (
        instrucciones + historial_texto[:5000] +
        "\n\nMENSAJE ACTUAL:\n" + mensaje[:2000] +
        "\n\nCONTEXTO DOCUMENTAL RECUPERADO:\n" + contexto[:5000] +
        "\n\nDevuelve únicamente el JSON solicitado."
    )
    respuesta_http = requests.post(
        OLLAMA_URL,
        json={
            "model": MODEL,
            "prompt": prompt,
            "stream": False,
            "think": False,
            "format": "json",
            "options": {
                "temperature": 0,
                "num_predict": 400,
                "num_ctx": 4096,
                "num_thread": 4
            }
        },
        timeout=(config.ollama_timeout_conexion(), config.ollama_timeout_analisis())
    )
    respuesta_http.raise_for_status()
    cuerpo = respuesta_http.json()
    contenido = str(cuerpo.get("response", "")).strip()
    try:
        resultado = json.loads(contenido)
    except json.JSONDecodeError:
        raise ValueError("La IA devolvió una respuesta que no es JSON válido.")
    if not isinstance(resultado, dict):
        raise ValueError("La IA devolvió una estructura JSON incorrecta.")
    respuesta = resultado.get("respuesta")
    if not isinstance(respuesta, str) or not respuesta.strip():
        raise ValueError("La IA no proporcionó una respuesta.")
    opciones_recibidas = resultado.get("opciones", {})
    if not isinstance(opciones_recibidas, dict):
        opciones_recibidas = {}
    nombres_opciones = [
        "registrar_incidente",
        "ver_registros_similares",
        "descargar_plantilla_medidas",
        "ver_procedimiento_medidas",
        "descartar_analisis"
    ]
    opciones = {nombre: opciones_recibidas.get(nombre) is True for nombre in nombres_opciones}
    fragmentos_recuperados = [
        {
            "id": fuente.get("id", ""),
            "documento": fuente.get("source", "Fuente no especificada"),
            "seccion": fuente.get("section", ""),
            "titulo": fuente.get("title", ""),
            "tipo": fuente.get("type", ""),
            "contenido": fuente.get("text", ""),
            "relevancia": round(float(fuente.get("score", 0.0)), 4)
        }
        for fuente in fuentes
    ]
    logger.info("[CHAT] Respuesta generada en %.3fs con %s fragmentos RAG.", time.perf_counter() - inicio, len(fuentes))
    return {
        "success": True,
        "respuesta": respuesta.strip(),
        "opciones": opciones,
        "fragmentos_recuperados": fragmentos_recuperados,
        "modo": "ollama_con_rag"
    }