import os
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

# Entorno aislado para pruebas unitarias: dependencias externas apuntan a puertos cerrados,
# así ninguna prueba unitaria toca la base real ni el Ollama real.
_BASE = {
    "SERVICE_API_TOKEN": "token-de-prueba",
    "FLASK_SECRET_KEY": "clave-de-prueba",
    "PIMS_AGENT_ID": "",
    "OLLAMA_BASE_URL": "http://127.0.0.1:9",
    "OLLAMA_CONNECT_TIMEOUT": "0.5",
}
_BD_UNITARIA = {"DB_HOST": "127.0.0.1", "DB_PORT": "9", "DB_NAME": "inexistente",
                "DB_USER": "nadie", "DB_PASSWORD": "x", "DB_SCHEMA": "demo", "DB_CONNECT_TIMEOUT": "1"}
_INTEGRACION = os.getenv("PIMS_TEST_DB") == "1"
for clave, valor in {**_BASE, **({} if _INTEGRACION else _BD_UNITARIA)}.items():
    os.environ[clave] = valor
if not _INTEGRACION:
    os.environ.pop("DATABASE_URL", None)  # las unitarias nunca usan una conexión real


@pytest.fixture(scope="session")
def app():
    from app import create_app
    aplicacion = create_app()
    aplicacion.config["TESTING"] = True
    return aplicacion


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def auth():
    return {"Authorization": "Bearer token-de-prueba"}
