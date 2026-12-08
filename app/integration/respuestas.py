"""Sobre de respuesta uniforme de la API de servicio."""
import re
import time
import uuid
from flask import g, jsonify, request
from app import config

_REQUEST_ID = re.compile(r"^[A-Za-z0-9._:-]{1,64}$")


def iniciar_peticion():
    recibido = request.headers.get("X-Request-ID", "")
    g.request_id = recibido if _REQUEST_ID.match(recibido) else str(uuid.uuid4())
    g.inicio = time.perf_counter()


def _meta():
    inicio = getattr(g, "inicio", None)
    return {
        "request_id": getattr(g, "request_id", None),
        "agent_id": config.id_agente(),
        "version": config.VERSION,
        "duracion_ms": round((time.perf_counter() - inicio) * 1000) if inicio else None,
    }


def ok(datos, estado=200):
    respuesta = jsonify({"ok": True, "data": datos, "meta": _meta()})
    respuesta.headers["X-Request-ID"] = _meta()["request_id"] or ""
    return respuesta, estado


def error(codigo, mensaje, estado, detalle=None):
    cuerpo = {"ok": False, "error": {"code": codigo, "message": mensaje}, "meta": _meta()}
    if detalle:
        cuerpo["error"]["details"] = detalle
    respuesta = jsonify(cuerpo)
    respuesta.headers["X-Request-ID"] = _meta()["request_id"] or ""
    return respuesta, estado
