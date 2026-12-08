import pytest
from app import config


def test_esquema_valido_por_defecto(monkeypatch):
    monkeypatch.setenv("DB_SCHEMA", "g4_incidentes")
    assert config.esquema_bd() == "g4_incidentes"


@pytest.mark.parametrize("valor", ["public", "core", "Mayus", "x;DROP TABLE y", "1abc", ""])
def test_esquema_invalido_o_reservado(monkeypatch, valor):
    monkeypatch.setenv("DB_SCHEMA", valor)
    with pytest.raises(ValueError):
        config.esquema_bd()


def test_sin_token_la_api_de_servicio_queda_cerrada(monkeypatch):
    monkeypatch.setenv("SERVICE_API_TOKEN", "  ")
    assert config.token_servicio() is None


def test_health_responde_sin_dependencias(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.get_json()["status"] == "ok"


def test_ready_falla_si_bd_y_ollama_no_estan(client):
    r = client.get("/ready")
    cuerpo = r.get_json()
    assert r.status_code == 503
    assert cuerpo["status"] == "not_ready"
    assert cuerpo["componentes"]["postgresql"]["ok"] is False
    assert cuerpo["componentes"]["ollama"]["ok"] is False
    # El índice RAG es local y sí debe cargar
    assert cuerpo["componentes"]["rag"] == {"ok": True, "fragmentos": 23}


def test_rag_recupera_controles_de_incidentes():
    from app.rag.indexer import DocumentIndexer
    indexer = DocumentIndexer()
    resultados = indexer.search("respuesta a incidentes de seguridad de datos personales notificación", top_k=5)
    assert len(resultados) == 5
    assert resultados == sorted(resultados, key=lambda r: r["score"], reverse=True)
    assert any(r["id"].startswith("ISO27701_A.3.1") or r["id"].startswith("ISO27701_B.3.1") for r in resultados)
