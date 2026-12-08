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
