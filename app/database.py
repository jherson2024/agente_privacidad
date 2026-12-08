import os
import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv
load_dotenv()
DB_CONFIG = {
    "host": os.getenv("DB_HOST"),
    "port": os.getenv("DB_PORT", "5432"),
    "dbname": os.getenv("DB_NAME"),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
    "cursor_factory": RealDictCursor,
    "client_encoding": "UTF8",
    "connect_timeout": 10
}
def get_db_connection():
    if not all(DB_CONFIG[key] for key in ("host", "dbname", "user", "password")):
        raise RuntimeError("Faltan datos de configuración de PostgreSQL.")
    try:
        return psycopg2.connect(**DB_CONFIG)
    except psycopg2.Error as error:
        print(f"Error al conectar con PostgreSQL: {error}")
        raise