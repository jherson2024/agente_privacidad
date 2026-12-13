"""Gestión controlada del esquema PostgreSQL del agente.

Uso (desde la raíz del proyecto; toma la conexión de las variables DB_* / .env):

    python db/gestionar_bd.py estado            # migraciones aplicadas y tablas presentes
    python db/gestionar_bd.py migrar            # aplica migraciones pendientes (no destructivas)
    python db/gestionar_bd.py cargar-ensayo     # carga datos_prueba.sql (20 incidentes sintéticos)
    python db/gestionar_bd.py revertir --confirmar   # SOLO ensayo: revierte la última migración

Cada operación corre en una transacción: si algo falla, se hace ROLLBACK completo.
"""
import argparse
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from app import config  # noqa: E402
from app.database import get_db_connection  # noqa: E402

MIGRACIONES = RAIZ / "db" / "migrations"
DATOS_ENSAYO = RAIZ / "datos_prueba.sql"
TABLA_CONTROL = "pims_schema_migraciones"
# Espacio de advisory locks reservado por PIMS para el agente «incidentes».
LOCK_CLASSID = 27704
LOCK_MIGRACION = 1
LOCK_CARGA = 2
TABLAS_REQUERIDAS = ("auth_user", "core_incident", "core_incidentaction",
                     "core_incidentattachment", "core_incidenthistory")


def _sql(ruta, esquema):
    return ruta.read_text(encoding="utf-8").replace("{{ESQUEMA}}", esquema)


def _migraciones():
    return sorted(p for p in MIGRACIONES.glob("V*.sql") if not p.name.endswith(".down.sql"))


def _bloquear(cursor, objid):
    """Serializa migraciones/cargas concurrentes con el lock reservado (se libera al terminar la transacción)."""
    cursor.execute("SET LOCAL lock_timeout = '15s'")
    cursor.execute("SELECT pg_advisory_xact_lock(%s, %s)", (LOCK_CLASSID, objid))


def _asegurar_esquema(cursor, esquema):
    """No ejecuta CREATE SCHEMA si el esquema ya existe (rol limitado de PIMS).

    Solo en un PostgreSQL local de desarrollo, si el esquema falta y el rol tiene CREATE
    sobre la base, lo crea. Después exige que search_path apunte a ese esquema.
    """
    cursor.execute("SELECT 1 FROM information_schema.schemata WHERE schema_name = %s", (esquema,))
    if not cursor.fetchone():
        cursor.execute("SELECT has_database_privilege(current_user, current_database(), 'CREATE') AS puede")
        if not cursor.fetchone()["puede"]:
            raise RuntimeError(f"El esquema '{esquema}' no existe y el rol no puede crearlo; debe crearlo el administrador.")
        cursor.execute(f"CREATE SCHEMA {esquema}")
    cursor.execute("SELECT current_schema() AS s")
    actual = cursor.fetchone()["s"]
    if actual != esquema:
        raise RuntimeError(f"search_path apunta a '{actual}' y no al esquema del agente '{esquema}'.")


def _asegurar_control(cursor, esquema):
    _asegurar_esquema(cursor, esquema)
    cursor.execute(f"""CREATE TABLE IF NOT EXISTS {esquema}.{TABLA_CONTROL} (
        version VARCHAR(100) PRIMARY KEY, aplicada_en TIMESTAMPTZ NOT NULL DEFAULT NOW())""")


def tablas_faltantes(cursor, esquema):
    cursor.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = %s", (esquema,))
    presentes = {f["table_name"] for f in cursor.fetchall()}
    return [t for t in TABLAS_REQUERIDAS if t not in presentes]


def _aplicadas(cursor, esquema):
    cursor.execute(f"SELECT version FROM {esquema}.{TABLA_CONTROL} ORDER BY version")
    return [f["version"] for f in cursor.fetchall()]


def estado():
    esquema = config.esquema_bd()
    con = get_db_connection()
    try:
        with con.cursor() as cur:
            cur.execute("SELECT to_regclass(%s) AS r", (f"{esquema}.{TABLA_CONTROL}",))
            aplicadas = _aplicadas(cur, esquema) if cur.fetchone()["r"] else []
            cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = %s ORDER BY 1", (esquema,))
            tablas = [f["table_name"] for f in cur.fetchall()]
        print(f"Esquema: {esquema}")
        print("Migraciones aplicadas:", aplicadas or "ninguna")
        print("Pendientes:", [m.stem for m in _migraciones() if m.stem not in aplicadas] or "ninguna")
        print("Tablas:", tablas or "ninguna")
    finally:
        con.close()


def migrar(silencioso=False):
    """Aplica migraciones pendientes en una transacción. Devuelve la lista de versiones nuevas."""
    esquema = config.esquema_bd()
    con = get_db_connection()
    try:
        with con.cursor() as cur:
            _bloquear(cur, LOCK_MIGRACION)
            _asegurar_control(cur, esquema)
            aplicadas = set(_aplicadas(cur, esquema))
            nuevas = []
            for ruta in _migraciones():
                if ruta.stem in aplicadas:
                    continue
                cur.execute(_sql(ruta, esquema))
                cur.execute(f"INSERT INTO {esquema}.{TABLA_CONTROL} (version) VALUES (%s)", (ruta.stem,))
                nuevas.append(ruta.stem)
            faltan = tablas_faltantes(cur, esquema)
            if faltan:
                raise RuntimeError(f"Faltan tablas tras migrar: {faltan}")
        con.commit()
        if not silencioso:
            print("Migraciones aplicadas:", nuevas or "ninguna (ya estaba al día)")
        return nuevas
    except Exception:
        con.rollback()
        if not silencioso:
            print("ERROR: se revirtió la transacción completa.")
        raise
    finally:
        con.close()


def cargar_ensayo(ruta=None):
    """Carga datos_prueba.sql (u otro SQL del mismo formato) cambiando 'demo.' por DB_SCHEMA. No borra nada."""
    esquema = config.esquema_bd()
    origen = Path(ruta) if ruta else DATOS_ENSAYO
    sql = re.sub(r"\bdemo\.", f"{esquema}.", origen.read_text(encoding="utf-8"))
    con = get_db_connection()
    try:
        with con.cursor() as cur:
            _bloquear(cur, LOCK_CARGA)
            cur.execute("SELECT COUNT(*) AS n FROM core_incident WHERE incident_code LIKE 'UNSA-INC-%%'")
            if cur.fetchone()["n"]:
                print("Los datos de ensayo ya están cargados; no se duplican.")
                return
            cur.execute(sql)
            cur.execute("SELECT COUNT(*) AS n FROM core_incident")
            total = cur.fetchone()["n"]
        con.commit()
        print(f"Datos de ensayo cargados. Incidentes en {esquema}: {total}")
    except Exception:
        con.rollback()
        print("ERROR: se revirtió la carga.")
        raise
    finally:
        con.close()


def revertir(confirmar):
    if not confirmar:
        sys.exit("Operación destructiva: añade --confirmar (solo en entornos de ensayo).")
    esquema = config.esquema_bd()
    con = get_db_connection()
    try:
        with con.cursor() as cur:
            aplicadas = _aplicadas(cur, esquema)
            if not aplicadas:
                print("No hay migraciones que revertir.")
                return
            ultima = aplicadas[-1]
            cur.execute(_sql(MIGRACIONES / f"{ultima}.down.sql", esquema))
            cur.execute(f"DELETE FROM {esquema}.{TABLA_CONTROL} WHERE version = %s", (ultima,))
        con.commit()
        print("Revertida:", ultima)
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("accion", choices=["estado", "migrar", "cargar-ensayo", "revertir"])
    parser.add_argument("--confirmar", action="store_true")
    args = parser.parse_args()
    {"estado": estado, "migrar": migrar, "cargar-ensayo": cargar_ensayo}.get(args.accion, lambda: revertir(args.confirmar))()
