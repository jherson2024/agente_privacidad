"""Comprobaciones de salud reales del agente.

/health  -> el proceso responde (liveness). No consulta dependencias.
/ready   -> comprueba PostgreSQL (tablas del esquema), Ollama (modelo disponible)
            y el índice RAG. Devuelve 503 si alguna dependencia falla.

Un 200 en /health NO significa que el agente esté integrado en PIMS.
"""
import time
import logging
import requests
from flask import Blueprint, jsonify
from app import config

log = logging.getLogger(__name__)
health_bp = Blueprint("health", __name__)

TABLAS_REQUERIDAS = ("auth_user", "core_incident", "core_incidentaction",
                     "core_incidentattachment", "core_incidenthistory")


def comprobar_bd():
    from app.database import get_db_connection
    inicio = time.perf_counter()
    conexion = get_db_connection()
    try:
        with conexion.cursor() as cursor:
            cursor.execute("SELECT current_schema() AS esquema")
            esquema = cursor.fetchone()["esquema"]
            faltantes = []
            for tabla in TABLAS_REQUERIDAS:
                cursor.execute("SELECT to_regclass(%s) AS r", (f"{config.esquema_bd()}.{tabla}",))
                if cursor.fetchone()["r"] is None:
                    faltantes.append(tabla)
        ok = not faltantes and esquema == config.esquema_bd()
        return {"ok": ok, "esquema": esquema, "tablas_faltantes": faltantes,
                "ms": round((time.perf_counter() - inicio) * 1000)}
    finally:
        conexion.close()


def comprobar_ollama():
    inicio = time.perf_counter()
    respuesta = requests.get(config.ollama_base_url() + "/api/tags", timeout=(config.ollama_timeout_conexion(), 5))
    respuesta.raise_for_status()
    modelos = [m.get("name") for m in respuesta.json().get("models", [])]
    modelo = config.ollama_modelo()
    return {"ok": modelo in modelos, "modelo": modelo, "modelo_disponible": modelo in modelos,
            "ms": round((time.perf_counter() - inicio) * 1000)}


def comprobar_rag():
    from app.rag.indexer import obtener_document_indexer
    indexer = obtener_document_indexer()
    if indexer.matrix is None:
        indexer.load_index()
    total = len(indexer.chunks)
    return {"ok": total > 0, "fragmentos": total}


def _ejecutar(nombre, funcion):
    try:
        return funcion()
    except Exception as error:
        log.warning("[READY] %s no disponible: %s", nombre, error)
        return {"ok": False, "error": type(error).__name__}


@health_bp.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "servicio": "agente-incidentes-privacidad",
                    "version": config.VERSION}), 200


@health_bp.route("/ready", methods=["GET"])
def ready():
    componentes = {
        "postgresql": _ejecutar("postgresql", comprobar_bd),
        "ollama": _ejecutar("ollama", comprobar_ollama),
        "rag": _ejecutar("rag", comprobar_rag),
    }
    listo = all(c.get("ok") for c in componentes.values())
    return jsonify({"status": "ready" if listo else "not_ready", "version": config.VERSION,
                    "componentes": componentes}), 200 if listo else 503
