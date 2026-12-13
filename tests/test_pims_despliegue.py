"""Ajustes para el despliegue en PIMS (Contabo): DATABASE_URL, migración con rol limitado,
TF-IDF sin scikit-learn, jobs pims-* y Dockerfile compatible con el broker."""
import re
from pathlib import Path

import pytest

from app import config

RAIZ = Path(__file__).resolve().parents[1]


# --- DATABASE_URL -----------------------------------------------------------------------

def test_database_url_tiene_prioridad_sobre_db(monkeypatch):
    monkeypatch.setenv("DB_HOST", "local")
    monkeypatch.setenv("DB_USER", "postgres")
    monkeypatch.setenv("DATABASE_URL", "postgresql://pims_privacidad:cl%40ve%2F1@pims-postgres:5432/pims?sslmode=disable")
    datos = config.bd()
    assert datos["host"] == "pims-postgres" and datos["port"] == "5432" and datos["dbname"] == "pims"
    assert datos["user"] == "pims_privacidad" and datos["password"] == "cl@ve/1"
    assert datos["sslmode"] == "disable"


def test_database_url_con_driver_y_puerto_por_defecto(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg2://u:p@h/b")
    datos = config.bd()
    assert (datos["host"], datos["port"], datos["dbname"]) == ("h", "5432", "b")


def test_sin_database_url_usa_db(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("DB_HOST", "otro-host")
    assert config.bd()["host"] == "otro-host"


@pytest.mark.parametrize("url", ["mysql://u:p@h/b", "postgresql://h/b", "postgresql://u:p@h/"])
def test_database_url_invalida(monkeypatch, url):
    monkeypatch.setenv("DATABASE_URL", url)
    with pytest.raises(ValueError):
        config.bd()


def test_error_de_conexion_no_expone_la_contrasena(monkeypatch, caplog):
    import psycopg2
    from app import database
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:SECRETO123@127.0.0.1:9/pims")
    with pytest.raises(psycopg2.Error):
        database.get_db_connection()
    assert "SECRETO123" not in caplog.text


# --- TF-IDF en Python puro ----------------------------------------------------------------

def test_tfidf_sin_scikit_learn_en_dependencias():
    requisitos = (RAIZ / "requirements.txt").read_text(encoding="utf-8").lower()
    assert "scikit-learn" not in requisitos and "numpy" not in requisitos
    for ruta in (RAIZ / "app").rglob("*.py"):
        texto = ruta.read_text(encoding="utf-8")
        assert "sklearn" not in texto and "import numpy" not in texto, ruta


def test_tfidf_normaliza_acentos_y_usa_bigramas():
    from app.rag.tfidf import VectorizadorTfidf, similitud_coseno
    v = VectorizadorTfidf()
    docs = v.ajustar_transformar(["Notificación de brecha de datos", "Pérdida de equipo portátil"])
    assert "notificacion" in v.idf and "brecha de" in v.idf
    consulta = v.transformar(["NOTIFICACION brecha"])[0]
    assert similitud_coseno(consulta, docs[0]) > 0 and similitud_coseno(consulta, docs[1]) == 0
    assert abs(sum(x * x for x in docs[0].values()) - 1) < 1e-9


def test_tfidf_igual_a_scikit_learn_si_esta_instalado():
    sk = pytest.importorskip("sklearn.feature_extraction.text")
    from sklearn.metrics.pairwise import cosine_similarity
    from app.rag.indexer import DocumentIndexer
    from app.rag.tfidf import PATRON_PALABRAS, VectorizadorTfidf, similitud_coseno
    textos = [c["_search_text"] for c in DocumentIndexer().cargar_fragmentos()]
    ref = sk.TfidfVectorizer(lowercase=True, strip_accents="unicode", ngram_range=(1, 2),
                             sublinear_tf=True, token_pattern=r"(?u)\b\w+\b")
    matriz = ref.fit_transform(textos)
    propio = VectorizadorTfidf(patron=PATRON_PALABRAS)
    docs = propio.ajustar_transformar(textos)
    consulta = "pérdida de laptop con datos personales sin cifrar"
    esperado = cosine_similarity(ref.transform([consulta]), matriz).flatten()
    q = propio.transformar([consulta])[0]
    assert max(abs(e - similitud_coseno(q, d)) for e, d in zip(esperado, docs)) < 1e-9


def test_incidentes_similares_ordena_por_relevancia(monkeypatch):
    from app.services import incident_service
    incidentes = [
        {"id": 1, "title": "Pérdida de laptop", "description": "Laptop sin cifrar con fichas de estudiantes"},
        {"id": 2, "title": "Correo equivocado", "description": "Envío de notas a destinatarios externos"},
        {"id": 3, "title": "Phishing", "description": "Credenciales robadas de un docente"},
    ]
    monkeypatch.setattr(incident_service, "get_all_incidents", lambda: incidentes)
    resultado = incident_service.buscar_incidentes_similares("se perdió una laptop sin cifrar", top_k=5)
    assert resultado[0]["id"] == 1 and 0 < resultado[0]["similitud"] <= 100


# --- Migraciones con rol limitado ----------------------------------------------------------

class _CursorFalso:
    def __init__(self, esquema_existe=True, puede_crear=False, esquema="privacidad"):
        self.sql, self._fila = [], None
        self.esquema_existe, self.puede_crear, self.esquema = esquema_existe, puede_crear, esquema

    def execute(self, sql, params=None):
        self.sql.append(sql)
        if "information_schema.schemata" in sql:
            self._fila = {"?": 1} if self.esquema_existe else None
        elif "has_database_privilege" in sql:
            self._fila = {"puede": self.puede_crear}
        elif "current_schema()" in sql:
            self._fila = {"s": self.esquema}
        elif "information_schema.tables" in sql:
            self._filas = [{"table_name": t} for t in ("auth_user", "core_incident", "core_incidentaction",
                                                         "core_incidentattachment", "core_incidenthistory")]
        elif "SELECT version" in sql:
            self._filas = []

    def fetchone(self):
        return self._fila

    def fetchall(self):
        return self._filas

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class _ConexionFalsa:
    def __init__(self, cursor):
        self._cursor, self.commits = cursor, 0

    def cursor(self):
        return self._cursor

    def commit(self):
        self.commits += 1

    def rollback(self):
        pass

    def close(self):
        pass


def _gestionar(monkeypatch, cursor):
    from db import gestionar_bd
    monkeypatch.setenv("DB_SCHEMA", "privacidad")
    con = _ConexionFalsa(cursor)
    monkeypatch.setattr(gestionar_bd, "get_db_connection", lambda: con)
    return gestionar_bd, con


def test_v001_no_crea_esquema():
    sql = (RAIZ / "db" / "migrations" / "V001__esquema_agente_incidentes.sql").read_text(encoding="utf-8")
    assert not re.search(r"^\s*CREATE\s+SCHEMA", sql, re.I | re.M)


def test_migrar_bloquea_y_no_crea_esquema_existente(monkeypatch):
    cursor = _CursorFalso(esquema_existe=True)
    gestionar_bd, con = _gestionar(monkeypatch, cursor)
    gestionar_bd.migrar(silencioso=True)
    assert cursor.sql[0] == "SET LOCAL lock_timeout = '15s'"
    assert "pg_advisory_xact_lock" in cursor.sql[1]
    assert not any(s.strip().upper().startswith("CREATE SCHEMA") for s in cursor.sql)
    assert con.commits == 1


def test_migrar_sin_esquema_ni_permiso_falla_claro(monkeypatch):
    gestionar_bd, _ = _gestionar(monkeypatch, _CursorFalso(esquema_existe=False, puede_crear=False))
    with pytest.raises(RuntimeError, match="debe crearlo el administrador"):
        gestionar_bd.migrar(silencioso=True)


def test_migrar_exige_search_path_del_agente(monkeypatch):
    gestionar_bd, _ = _gestionar(monkeypatch, _CursorFalso(esquema="public"))
    with pytest.raises(RuntimeError, match="search_path"):
        gestionar_bd.migrar(silencioso=True)


# --- Jobs pims-* y Dockerfile ---------------------------------------------------------------

@pytest.mark.parametrize("nombre", ["pims-migrate", "pims-import", "pims-db-check", "pims-backup", "pims-restore", "pims_postgres.py"])
def test_jobs_pims_con_finales_lf(nombre):
    contenido = (RAIZ / "pims" / nombre).read_bytes()
    assert b"\r" not in contenido
    if nombre.startswith("pims-"):
        assert contenido.startswith(b"#!/usr/bin/env python3\n")


def test_dockerfile_compatible_con_el_broker():
    texto = (RAIZ / "Dockerfile").read_text(encoding="utf-8")
    assert not re.search(r"^\s*VOLUME", texto, re.M)
    assert re.search(r"^USER 10001:10001$", texto, re.M)
    assert "postgresql-client" in texto and "--no-compile" in texto
    assert "INCIDENT_UPLOAD_FOLDER=/data/uploads/incidentes" in texto and "GUNICORN_WORKERS=1" in texto
    for job in ("pims-migrate", "pims-db-check", "pims-backup", "pims-restore", "pims-import"):
        assert job in texto


def test_meta_informa_el_id_del_agente(client, auth, monkeypatch):
    monkeypatch.setenv("PIMS_AGENT_ID", "incidentes")
    r = client.get("/servicio/v1/info", headers=auth)
    assert r.status_code == 200 and r.get_json()["meta"]["agent_id"] == "incidentes"


def test_documentos_van_al_volumen_data(monkeypatch):
    from app.services import documentos_service
    monkeypatch.setenv("PIMS_DATA_DIR", "/data")
    assert documentos_service.carpeta_documentos_por_defecto().as_posix() == "/data/uploads/documentos_grupos"
