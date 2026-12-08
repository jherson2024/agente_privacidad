"""Prueba con el modelo real (Ollama + qwen3:1.7b). Se activa con RUN_OLLAMA_TESTS=1
y OLLAMA_REAL_URL (por ejemplo http://127.0.0.1:11434). Los textos son ficticios."""
import os
import pytest

pytestmark = pytest.mark.skipif(os.getenv("RUN_OLLAMA_TESTS") != "1", reason="Requiere RUN_OLLAMA_TESTS=1 y Ollama en marcha")


@pytest.fixture(autouse=True)
def ollama_real(monkeypatch):
    url = os.getenv("OLLAMA_REAL_URL", "http://127.0.0.1:11434")
    import app.services.analysis_service as a
    import app.services.chat_service as c
    monkeypatch.setattr(a, "OLLAMA_URL", url + "/api/generate")
    monkeypatch.setattr(c, "OLLAMA_URL", url + "/api/chat")
    monkeypatch.setenv("OLLAMA_READ_TIMEOUT", "120")
    monkeypatch.setenv("OLLAMA_CHAT_READ_TIMEOUT", "120")


def test_analisis_real_con_rag(client, auth):
    r = client.post("/servicio/v1/analizar", headers=auth, json={
        "descripcion": "Un trabajador envió por error a un correo externo un Excel ficticio con DNI de 30 estudiantes."})
    cuerpo = r.get_json()
    assert r.status_code == 200, cuerpo
    assert len(cuerpo["data"]["respuesta"]) > 20
    assert len(cuerpo["data"]["fragmentos_recuperados"]) == 5


def test_chat_real(client, auth):
    r = client.post("/servicio/v1/chat", headers=auth, json={"mensaje": "¿Qué etapas tiene el procedimiento de medidas correctivas?"})
    assert r.status_code == 200, r.get_json()
    assert r.get_json()["data"]["respuesta"]
