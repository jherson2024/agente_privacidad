"""Compatibilidad: las rutas originales (/api/*, páginas) siguen funcionando igual."""
import app.services.chat_service as chat_service


def test_api_analizar_valida_como_antes(client):
    assert client.post("/api/analizar", json={}).status_code == 400
    assert client.post("/api/analizar", json={"descripcion_evento": "x" * 2001}).status_code == 400


def test_api_chat_valida_como_antes(client):
    assert client.post("/api/chat", json={"mensaje": ""}).status_code == 400
    assert client.post("/api/chat", json={"mensaje": "hola", "historial": "no-lista"}).status_code == 400


def test_api_chat_mantiene_formato(client, monkeypatch):
    monkeypatch.setattr(chat_service, "conversar", lambda m, h: {"respuesta": "ok", "modelo": "qwen3:1.7b", "modo": "ollama_chat_rag"})
    r = client.post("/api/chat", json={"mensaje": "hola"})
    assert r.status_code == 200
    assert r.get_json() == {"respuesta": "ok", "modelo": "qwen3:1.7b", "modo": "ollama_chat_rag"}


def test_api_chat_ollama_caido_503(client):
    assert client.post("/api/chat", json={"mensaje": "hola"}).status_code == 503


def test_pagina_analisis_renderiza(client):
    r = client.get("/incidentes/analisis?descripcion=prueba")
    assert r.status_code == 200
    assert "analysis-container" in r.get_data(as_text=True)


def test_rutas_originales_no_piden_token(client):
    # La interfaz web no usa el token de servicio
    assert client.post("/api/chat", json={}).status_code == 400


def test_lista_incidentes_redirige_al_panel_con_filtros(client):
    r = client.get("/incidentes?estado=A&q=laptop&tipo=")
    assert r.status_code == 302
    destino = r.headers["Location"]
    assert destino.startswith("/panel")
    assert "estado=A" in destino and "q=laptop" in destino and "tipo=" not in destino
    assert client.get("/incidentes/lista").status_code == 302


def test_formulario_nuevo_incidente_renderiza(client):
    r = client.get("/incidentes/nuevo")
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    assert "Registro de incidente" in html
    assert "Volver al panel" in html
    assert 'name="incident_id"' not in html


def test_formulario_edicion_conserva_id(client, monkeypatch):
    import app.routes.pages as pages
    monkeypatch.setattr(pages, "get_incident_by_id", lambda i: {"id": i, "title": "Prueba", "affected_data_types": [], "security_measures_adopted": [], "affected_cid": []})
    html = client.get("/incidentes/editar/7").get_data(as_text=True)
    assert "Editar incidente" in html
    assert 'name="incident_id" value="7"' in html
    assert "/incidentes/historial/7" in html


def test_texto_libre_se_convierte_en_lista():
    from app.routes.pages import _texto_a_lista
    assert _texto_a_lista('["Nombres", "DNI"]') == ["Nombres", "DNI"]
    assert _texto_a_lista("Nombres, DNI\nNotas") == ["Nombres", "DNI", "Notas"]
    assert _texto_a_lista("  ") == []


def test_registro_asigna_codigo_y_estado(monkeypatch):
    import app.services.incident_crud_service as crud

    class Cursor:
        def __init__(self):
            self.sql = []
            self.fila = None
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False
        def execute(self, sql, params=None):
            self.sql.append(sql)
            if "username" in sql:
                self.fila = {"username": "prueba"}
            elif "MAX(" in sql:
                self.fila = {"ultimo": 20}
            elif "INSERT INTO core_incident " in sql or "INSERT INTO core_incident\n" in sql or "INSERT INTO core_incident (" in sql:
                columnas = sql.split("(", 1)[1].split(")", 1)[0].split(", ")
                self.fila = dict(zip(columnas, params), id=21)
        def fetchone(self):
            return self.fila

    class Conexion:
        def __init__(self):
            self.c = Cursor()
        def cursor(self):
            return self.c
        def commit(self):
            pass
        def rollback(self):
            pass
        def close(self):
            pass

    conexion = Conexion()
    monkeypatch.setattr(crud, "get_db_connection", lambda: conexion)
    inc = crud.registrar_incidente({"title": "T", "incident_type": "PE", "incident_date": "2026-12-14", "involves_personal_data": True}, 1)
    assert inc["incident_code"] == "UNSA-INC-021"
    assert inc["status"] == "A"
    assert any("pg_advisory_xact_lock(27704, 3)" in s for s in conexion.c.sql)
