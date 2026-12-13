"""Configuración del agente leída de variables de entorno.

Ningún secreto tiene valor por defecto en el código. Los valores por defecto
reproducen el funcionamiento local original (PostgreSQL local, esquema demo,
Ollama en 127.0.0.1:11434 con qwen3:1.7b).
"""
import os
import re
from urllib.parse import parse_qs, unquote, urlsplit
from dotenv import load_dotenv

load_dotenv()

VERSION = "1.1.0"
_IDENTIFICADOR = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


def _entero(nombre, defecto):
    valor = os.getenv(nombre)
    if valor is None or not str(valor).strip():
        return defecto
    try:
        return int(valor)
    except ValueError as error:
        raise ValueError(f"La variable {nombre} debe ser un número entero.") from error


def _decimal(nombre, defecto):
    valor = os.getenv(nombre)
    if valor is None or not str(valor).strip():
        return defecto
    try:
        return float(valor)
    except ValueError as error:
        raise ValueError(f"La variable {nombre} debe ser numérica.") from error


def esquema_bd():
    """Esquema PostgreSQL de trabajo, validado para usarlo como identificador SQL."""
    esquema = os.getenv("DB_SCHEMA", "demo").strip()
    if not _IDENTIFICADOR.match(esquema):
        raise ValueError("DB_SCHEMA solo admite minúsculas, dígitos y guion bajo (máx. 63 caracteres).")
    if esquema in ("public", "core", "pg_catalog", "information_schema"):
        raise ValueError(f"El agente no puede trabajar en el esquema reservado '{esquema}'.")
    return esquema


def _desde_database_url(url):
    """Datos de conexión desde DATABASE_URL (postgresql:// o postgresql+psycopg2://)."""
    partes = urlsplit(url.strip())
    if partes.scheme not in ("postgresql", "postgres", "postgresql+psycopg2"):
        raise ValueError("DATABASE_URL debe usar el esquema postgresql://.")
    if not partes.hostname or not partes.username or not partes.path.strip("/"):
        raise ValueError("DATABASE_URL incompleta: requiere usuario, host y base de datos.")
    datos = {
        "host": partes.hostname,
        "port": str(partes.port or 5432),
        "dbname": unquote(partes.path.lstrip("/")),
        "user": unquote(partes.username),
        "password": unquote(partes.password) if partes.password is not None else None,
    }
    sslmode = parse_qs(partes.query).get("sslmode")
    if sslmode:
        datos["sslmode"] = sslmode[0]
    return datos


def bd():
    """Parámetros de conexión. DATABASE_URL (PIMS) tiene prioridad; DB_* queda para uso local."""
    datos = {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": os.getenv("DB_PORT", "5432"),
        "dbname": os.getenv("DB_NAME", "gestitel"),
        "user": os.getenv("DB_USER", "postgres"),
        "password": os.getenv("DB_PASSWORD"),
        "sslmode": os.getenv("DB_SSLMODE", "prefer"),
    }
    url = os.getenv("DATABASE_URL", "").strip()
    if url:
        datos.update(_desde_database_url(url))
    datos["connect_timeout"] = _entero("DB_CONNECT_TIMEOUT", 5)
    datos["schema"] = esquema_bd()
    return datos


def ollama_base_url():
    return os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")


def ollama_modelo():
    return os.getenv("OLLAMA_MODEL", "qwen3:1.7b")


def ollama_timeout_conexion():
    return _decimal("OLLAMA_CONNECT_TIMEOUT", 3.0)


def ollama_timeout_analisis():
    return _decimal("OLLAMA_READ_TIMEOUT", 30.0)


def ollama_timeout_chat():
    return _decimal("OLLAMA_CHAT_READ_TIMEOUT", 10.0)


def token_servicio():
    """Token de la API de servicio. Sin valor, la API de servicio queda cerrada."""
    valor = os.getenv("SERVICE_API_TOKEN", "").strip()
    return valor or None


def id_agente():
    """ID del agente en el orquestador PIMS: lo asigna el administrador."""
    valor = os.getenv("PIMS_AGENT_ID", "").strip()
    return valor or None


def usuario_por_defecto():
    """Solo para pruebas locales: usuario que se usa si no hay sesión iniciada."""
    valor = os.getenv("APP_DEFAULT_USER_ID", "").strip()
    return int(valor) if valor.isdigit() else None
