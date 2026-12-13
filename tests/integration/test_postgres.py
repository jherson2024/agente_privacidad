"""Pruebas contra un PostgreSQL 17 de ENSAYO (nunca producción).

Se activan con PIMS_TEST_DB=1 y las variables DB_* del entorno de ensayo. Usan un esquema
temporal propio (g4_pytest_<aleatorio>) que se elimina al terminar.
"""
import os
import uuid
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(os.getenv("PIMS_TEST_DB") != "1", reason="Requiere PIMS_TEST_DB=1 y un PostgreSQL de ensayo")
RAIZ = Path(__file__).resolve().parents[2]
ESQUEMA = f"g4_pytest_{uuid.uuid4().hex[:8]}"


def _gestionar(*args):
    env = {**os.environ, "DB_SCHEMA": ESQUEMA, "PYTHONIOENCODING": "utf-8"}
    return subprocess.run([sys.executable, str(RAIZ / "db" / "gestionar_bd.py"), *args],
                          capture_output=True, text=True, env=env, cwd=RAIZ, encoding="utf-8")


@pytest.fixture(scope="module", autouse=True)
def esquema_ensayo():
    os.environ["DB_SCHEMA"] = ESQUEMA
    r = _gestionar("migrar")
    assert r.returncode == 0, r.stdout + r.stderr
    r = _gestionar("cargar-ensayo")
    assert r.returncode == 0, r.stdout + r.stderr
    yield
    from app.database import get_db_connection
    con = get_db_connection()
    with con.cursor() as cur:
        cur.execute(f"DROP SCHEMA IF EXISTS {ESQUEMA} CASCADE")  # solo el esquema temporal de la prueba
    con.commit()
    con.close()


def test_migracion_es_idempotente():
    r = _gestionar("migrar")
    assert r.returncode == 0 and "ya estaba al día" in r.stdout


def test_carga_de_ensayo_no_duplica():
    r = _gestionar("cargar-ensayo")
    assert "no se duplican" in r.stdout


def test_ready_ve_las_tablas(client):
    cuerpo = client.get("/ready").get_json()
    assert cuerpo["componentes"]["postgresql"]["ok"] is True
    assert cuerpo["componentes"]["postgresql"]["esquema"] == ESQUEMA


def test_lista_y_detalle_via_servicio(client, auth):
    r = client.get("/servicio/v1/incidentes", headers=auth)
    datos = r.get_json()["data"]
    assert r.status_code == 200 and datos["total"] == 20
    primero = datos["incidentes"][0]["id"]
    r = client.get(f"/servicio/v1/incidentes/{primero}", headers=auth)
    assert r.status_code == 200 and r.get_json()["data"]["incident_code"].startswith("UNSA-INC-")


def test_similares_contra_bd(client, auth):
    r = client.post("/servicio/v1/incidentes/similares",
                    json={"descripcion": "acceso no autorizado a cuenta administrativa del sistema de matrículas", "top_k": 3}, headers=auth)
    datos = r.get_json()["data"]
    assert r.status_code == 200 and datos["total"] == 3
    assert datos["incidentes"][0]["incident_code"] == "UNSA-INC-001"


def test_persistencia_crud_con_historial():
    from app.services import incident_crud_service as crud
    from app.services.incident_action_service import registrar_accion
    from app.services.incident_service import get_incident_history
    from app.database import get_db_connection
    con = get_db_connection()
    with con.cursor() as cur:
        cur.execute("SELECT id FROM auth_user ORDER BY id LIMIT 1")
        usuario = cur.fetchone()["id"]
    con.close()
    creado = crud.registrar_incidente({
        "incident_code": "PRUEBA-001", "incident_date": "2026-12-01", "incident_type": "DI", "status": "A",
        "title": "Incidente ficticio de prueba", "involves_personal_data": True,
        "affected_data_types": ["Datos identificativos"], "security_measures_adopted": ["Restricción de acceso"],
        "affected_cid": ["C"],
    }, usuario)
    assert creado["affected_data_types"] == ["Datos identificativos"]
    modificado = crud.modificar_incidente(creado["id"], {"status": "C", "affected_cid": ["C", "I"]}, usuario)
    assert modificado["status"] == "C" and modificado["affected_cid"] == ["C", "I"]
    accion = registrar_accion(creado["id"], "C", "Revisión de permisos", user_id=usuario)
    assert accion["incident_id"] == creado["id"]
    crud.eliminar_incidente(creado["id"], usuario)
    assert crud.obtener_incidente(creado["id"]) is None, "la eliminación es lógica: deja de listarse"
    eventos = [e["event_type"] for e in get_incident_history(creado["id"])]
    assert {"CREATE", "UPDATE", "DELETE"} <= set(eventos)


def test_reversion_exige_confirmacion_y_funciona():
    assert _gestionar("revertir").returncode != 0
    r = _gestionar("revertir", "--confirmar")
    assert r.returncode == 0, r.stdout + r.stderr
    from app.database import get_db_connection
    con = get_db_connection()
    with con.cursor() as cur:
        cur.execute("SELECT to_regclass(%s) AS r", (f"{ESQUEMA}.core_incident",))
        assert cur.fetchone()["r"] is None
    con.close()


def test_migracion_con_rol_limitado_como_pims():
    """Como en PIMS: el rol solo tiene USAGE/CREATE en su esquema y NO CREATE en la base."""
    from app.database import get_db_connection
    sufijo = uuid.uuid4().hex[:8]
    esquema, rol, clave = f"g4_rol_{sufijo}", f"g4_rol_{sufijo}", uuid.uuid4().hex
    con = get_db_connection()
    con.autocommit = True
    with con.cursor() as cur:
        cur.execute(f"CREATE SCHEMA {esquema}")
        cur.execute(f"CREATE ROLE {rol} LOGIN PASSWORD %s NOSUPERUSER NOCREATEDB NOCREATEROLE", (clave,))
        cur.execute(f"GRANT USAGE, CREATE ON SCHEMA {esquema} TO {rol}")
        cur.execute("SELECT has_database_privilege(%s, current_database(), 'CREATE') AS p", (rol,))
        assert cur.fetchone()["p"] is False
    try:
        env = {**os.environ, "DB_SCHEMA": esquema, "DB_USER": rol, "DB_PASSWORD": clave, "PYTHONIOENCODING": "utf-8"}
        env.pop("DATABASE_URL", None)
        for accion, esperado in (("migrar", "V001"), ("migrar", "ya estaba al día"), ("cargar-ensayo", ": 20")):
            r = subprocess.run([sys.executable, str(RAIZ / "db" / "gestionar_bd.py"), accion], capture_output=True,
                               text=True, env=env, cwd=RAIZ, encoding="utf-8")
            assert r.returncode == 0 and esperado in r.stdout, r.stdout + r.stderr
    finally:
        with con.cursor() as cur:
            cur.execute(f"DROP SCHEMA IF EXISTS {esquema} CASCADE")
            cur.execute(f"DROP ROLE IF EXISTS {rol}")
        con.close()
