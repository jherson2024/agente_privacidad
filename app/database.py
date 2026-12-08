import psycopg2
from psycopg2.extras import RealDictCursor
from app import config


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
        print(f"Error al conectar con PostgreSQL: {error}")
        raise
