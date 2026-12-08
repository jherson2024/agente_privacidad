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


def _sql(ruta, esquema):
    return ruta.read_text(encoding="utf-8").replace("{{ESQUEMA}}", esquema)


def _migraciones():
    return sorted(p for p in MIGRACIONES.glob("V*.sql") if not p.name.endswith(".down.sql"))


def _asegurar_control(cursor, esquema):
    cursor.execute(f"CREATE SCHEMA IF NOT EXISTS {esquema}")
    cursor.execute(f"""CREATE TABLE IF NOT EXISTS {esquema}.{TABLA_CONTROL} (
        version VARCHAR(100) PRIMARY KEY, aplicada_en TIMESTAMPTZ NOT NULL DEFAULT NOW())""")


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


def migrar():
    esquema = config.esquema_bd()
    con = get_db_connection()
    try:
        with con.cursor() as cur:
            _asegurar_control(cur, esquema)
            aplicadas = set(_aplicadas(cur, esquema))
            nuevas = []
            for ruta in _migraciones():
                if ruta.stem in aplicadas:
                    continue
                cur.execute(_sql(ruta, esquema))
                cur.execute(f"INSERT INTO {esquema}.{TABLA_CONTROL} (version) VALUES (%s)", (ruta.stem,))
                nuevas.append(ruta.stem)
        con.commit()
        print("Migraciones aplicadas:", nuevas or "ninguna (ya estaba al día)")
    except Exception:
        con.rollback()
        print("ERROR: se revirtió la transacción completa.")
        raise
    finally:
        con.close()


def cargar_ensayo():
    """Carga datos_prueba.sql reemplazando el esquema 'demo' por DB_SCHEMA. No borra nada."""
    esquema = config.esquema_bd()
    sql = re.sub(r"\bdemo\.", f"{esquema}.", DATOS_ENSAYO.read_text(encoding="utf-8"))
    con = get_db_connection()
    try:
        with con.cursor() as cur:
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
