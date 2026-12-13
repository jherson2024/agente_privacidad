import logging
import psycopg2
from psycopg2.extras import RealDictCursor
from app import config

log = logging.getLogger(__name__)


def get_db_connection():
    """Abre una conexión a PostgreSQL con search_path fijado al esquema del agente.

    El esquema se toma de DB_SCHEMA (por defecto 'demo', como el proyecto original),
    de modo que las consultas no dependen de un nombre de esquema fijo.
    """
    parametros = config.bd()
    esquema = parametros.pop("schema")
    try:
        return psycopg2.connect(
            cursor_factory=RealDictCursor,
            options=f"-c search_path={esquema}",
            **parametros,
        )
    except psycopg2.Error as error:
        # Nunca se registran la contraseña ni DATABASE_URL; solo el tipo de error y el destino.
        log.error("No se pudo conectar con PostgreSQL (%s) en %s:%s/%s.", type(error).__name__,
                  parametros.get("host"), parametros.get("port"), parametros.get("dbname"))
        raise
