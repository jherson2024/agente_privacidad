import os
import time
import logging
import requests
from threading import Lock
from dotenv import load_dotenv
from app.services.rag_service import RAGService

logger = logging.getLogger(__name__)
load_dotenv()
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
MODEL = os.getenv("OLLAMA_MODEL", "qwen3:1.7b")
_rag_service = None
_rag_lock = Lock()

def obtener_rag_service():
    global _rag_service
    if _rag_service is None:
        with _rag_lock:
            if _rag_service is None:
                _rag_service = RAGService()
    return _rag_service

SYSTEM_PROMPT = """Eres el agente de GESTITEL. Responde rápido, sin pensar demasiado, en español y de forma breve. No inventes información."""

def obtener_contexto(mensaje):
    try:
        rag_service = obtener_rag_service()
        fuentes = rag_service.buscar_conocimiento(descripcion=mensaje, top_k=3)
        bloques = []
        for numero, fuente in enumerate(fuentes, start=1):
            bloques.append(
                f"[Fuente {numero}]\\n"
                f"Documento: {fuente.get('source', 'No especificado')}\\n"
                f"Página: {fuente.get('page', 'No disponible')}\\n"
                f"Contenido:\\n{fuente.get('text', '')}"
            )
        return "\\n\\n".join(bloques)
    except Exception:
        logger.exception("[CHAT] Error al recuperar documentación")
        return ""

def conversar(mensaje, historial=None):
    inicio = time.perf_counter()
    mensaje = str(mensaje or "").strip()
    if not mensaje:
        raise ValueError("El mensaje no puede estar vacío.")
    if len(mensaje) > 2000:
        raise ValueError("El mensaje no debe superar los 2000 caracteres.")

    mensajes = [{"role": "system", "content": SYSTEM_PROMPT}]
    historial = historial if isinstance(historial, list) else []
    for item in historial[-10:]:
        if not isinstance(item, dict):
            continue
        rol = item.get("role")
        contenido = item.get("content")
        if rol in ("user", "assistant") and isinstance(contenido, str) and contenido.strip():
            mensajes.append({"role": rol, "content": contenido.strip()[:2000]})

    contexto = obtener_contexto(mensaje)
    if contexto:
        mensajes.append({
            "role": "system",
            "content": "DOCUMENTACIÓN RECUPERADA PARA ESTA CONSULTA:\\n"
                       + contexto[:4000]
                       + "\\nUtiliza esta información solo cuando sea pertinente. No inventes referencias."
        })

    mensajes.append({"role": "user", "content": mensaje})
    logger.info("[CHAT] Enviando mensaje a Ollama. Modelo: %s", MODEL)

    try:
        respuesta = requests.post(
            f"{OLLAMA_URL}/api/chat",
            json={
                "model": MODEL,
                "messages": mensajes,
                "stream": False,
                "think": False,
                "options": {
                    "temperature": 0.3,
                    "num_predict": 300,
                    "num_ctx": 4096,
                    "num_thread": 4
                }
            },
            timeout=(3, 10)
        )
        respuesta.raise_for_status()
        datos = respuesta.json()
        contenido = datos.get("message", {}).get("content", "").strip()
        if not contenido:
            raise ValueError("Ollama no devolvió una respuesta.")

        logger.info(
            "[CHAT] Respuesta generada en %.3fs",
            time.perf_counter() - inicio
        )
        return {
            "respuesta": contenido,
            "modelo": MODEL,
            "modo": "ollama_chat_rag"
        }
    except requests.exceptions.Timeout:
        logger.error("[CHAT] Tiempo de espera agotado.")
        raise
    except requests.exceptions.RequestException:
        logger.exception("[CHAT] Error de comunicación con Ollama.")
        raise
