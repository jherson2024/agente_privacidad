import requests
import pytest

import app.services.analysis_service as analysis_service
import app.services.chat_service as chat_service
import app.services.incident_service as incident_service

ANALISIS_OK = {
    "success": True,
    "respuesta": "Registrar el incidente y evaluar la notificación.",
    "opciones": {"registrar_incidente": True, "inventada": True},
    "fragmentos_recuperados": [{"id": "ISO27701_A.3.12", "documento": "ISO/IEC 27701:2025", "seccion": "A.3.12",
                                "titulo": "Respuesta", "tipo": "Control", "contenido": "...", "relevancia": 0.4}],
    "modo": "ollama_con_rag",
}


# ---------------- Autenticación
def test_sin_cabecera_401(client):
    r = client.get("/servicio/v1/info")
    assert r.status_code == 401
    assert r.get_json()["error"]["code"] == "NO_AUTENTICADO"


def test_token_incorrecto_403(client):
    r = client.get("/servicio/v1/info", headers={"Authorization": "Bearer otro"})
    assert r.status_code == 403


def test_sin_token_configurado_503(client, monkeypatch):
    monkeypatch.delenv("SERVICE_API_TOKEN")
    r = client.get("/servicio/v1/info", headers={"Authorization": "Bearer token-de-prueba"})
    assert r.status_code == 503
    assert r.get_json()["error"]["code"] == "SERVICIO_NO_CONFIGURADO"


def test_info_declara_id_pendiente(client, auth):
    r = client.get("/servicio/v1/info", headers=auth)
    datos = r.get_json()
    assert r.status_code == 200 and datos["ok"] is True
    assert datos["data"]["agent_id"] is None
    assert "pendiente" in datos["data"]["agent_id_estado"]
    assert all(op["escribe_datos"] is False for op in datos["data"]["operaciones"])


# ---------------- Analizar: contrato de entrada
@pytest.mark.parametrize("cuerpo, campo", [
    ({}, "descripcion"),
    ({"descripcion": "   "}, "descripcion"),
    ({"descripcion": 123}, "descripcion"),
    ({"descripcion": "x" * 2001}, "descripcion"),
])
def test_analizar_valida_entrada(client, auth, cuerpo, campo):
    r = client.post("/servicio/v1/analizar", json=cuerpo, headers=auth)
    assert r.status_code == 400
    assert r.get_json()["error"]["details"]["campo"] == campo


def test_analizar_rechaza_campos_extra_y_no_json(client, auth):
    r = client.post("/servicio/v1/analizar", json={"descripcion": "a", "otro": 1}, headers=auth)
    assert r.status_code == 400
    r = client.post("/servicio/v1/analizar", data="texto", headers=auth)
    assert r.status_code == 400


# ---------------- Analizar: contrato de salida y errores
def test_analizar_ok_normaliza_salida(client, auth, monkeypatch):
    monkeypatch.setattr(analysis_service, "analizar_incidente", lambda datos: ANALISIS_OK)
    r = client.post("/servicio/v1/analizar", json={"descripcion": "Correo con DNI enviado a externos"},
                    headers={**auth, "X-Request-ID": "corr-123"})
    cuerpo = r.get_json()
    assert r.status_code == 200
    assert r.headers["X-Request-ID"] == "corr-123" and cuerpo["meta"]["request_id"] == "corr-123"
    datos = cuerpo["data"]
    assert datos["requiere_validacion_humana"] is True
    assert "inventada" not in datos["opciones"]
    assert datos["opciones"]["registrar_incidente"] is True and datos["opciones"]["descartar_analisis"] is False
    assert datos["fragmentos_recuperados"][0]["id"] == "ISO27701_A.3.12"


@pytest.mark.parametrize("excepcion, estado, codigo", [
    (requests.exceptions.ConnectionError(), 503, "IA_NO_DISPONIBLE"),
    (requests.exceptions.ReadTimeout(), 504, "IA_TIEMPO_AGOTADO"),
    (requests.exceptions.ConnectTimeout(), 503, "IA_NO_DISPONIBLE"),
    (requests.exceptions.HTTPError(), 502, "IA_ERROR"),
    (ValueError("La IA devolvió una estructura JSON incorrecta."), 502, "SALIDA_IA_INVALIDA"),
    (RuntimeError("fallo"), 500, "ERROR_INTERNO"),
])
def test_analizar_traduce_fallos(client, auth, monkeypatch, excepcion, estado, codigo):
    def falla(datos):
        raise excepcion
    monkeypatch.setattr(analysis_service, "analizar_incidente", falla)
    r = client.post("/servicio/v1/analizar", json={"descripcion": "incidente"}, headers=auth)
    assert r.status_code == estado
    assert r.get_json()["error"]["code"] == codigo


def test_analizar_respuesta_vacia_del_modelo_502(client, auth, monkeypatch):
    monkeypatch.setattr(analysis_service, "analizar_incidente", lambda d: {**ANALISIS_OK, "respuesta": ""})
    r = client.post("/servicio/v1/analizar", json={"descripcion": "incidente"}, headers=auth)
    assert r.status_code == 502


def test_ollama_apagado_real_da_503(client, auth):
    """Sin mocks: Ollama apunta a un puerto cerrado y el error se propaga como 503."""
    r = client.post("/servicio/v1/chat", json={"mensaje": "hola"}, headers=auth)
    assert r.status_code == 503
    assert r.get_json()["error"]["code"] == "IA_NO_DISPONIBLE"


# ---------------- Conversación y chat
def test_conversar_valida_historial(client, auth):
    r = client.post("/servicio/v1/analisis/conversar", json={"mensaje": "¿y ahora?", "historial": [{"rol": "x"}]}, headers=auth)
    assert r.status_code == 400


def test_conversar_ok(client, auth, monkeypatch):
    recibido = {}
    def conversar_incidente(datos):
        recibido.update(datos)
        return ANALISIS_OK
    monkeypatch.setattr(analysis_service, "conversar_incidente", conversar_incidente)
    historial = [{"rol": "usuario", "contenido": "Se filtró un Excel"}, {"rol": "asistente", "contenido": "Registrar"}]
    r = client.post("/servicio/v1/analisis/conversar", json={"mensaje": "¿Notificamos?", "historial": historial}, headers=auth)
    assert r.status_code == 200
    assert recibido["historial"] == historial


def test_chat_ok(client, auth, monkeypatch):
    monkeypatch.setattr(chat_service, "conversar", lambda m, h: {"respuesta": "Controles A.3.11 y A.3.12", "modelo": "qwen3:1.7b", "modo": "ollama_chat_rag"})
    r = client.post("/servicio/v1/chat", json={"mensaje": "¿Qué controles aplican?", "historial": [{"role": "user", "content": "hola"}]}, headers=auth)
    assert r.status_code == 200
    assert r.get_json()["data"]["respuesta"] == "Controles A.3.11 y A.3.12"


# ---------------- Incidentes (lectura)
def test_similares_valida_top_k(client, auth):
    r = client.post("/servicio/v1/incidentes/similares", json={"descripcion": "x", "top_k": 500}, headers=auth)
    assert r.status_code == 400


def test_similares_ok(client, auth, monkeypatch):
    monkeypatch.setattr(incident_service, "buscar_incidentes_similares",
                        lambda d, e, k: [{"id": 1, "incident_code": "UNSA-INC-001", "title": "t", "similitud": 42.0, "rep_email": "no@expone.pe"}])
    r = client.post("/servicio/v1/incidentes/similares", json={"descripcion": "acceso no autorizado", "top_k": 5}, headers=auth)
    datos = r.get_json()["data"]
    assert r.status_code == 200 and datos["total"] == 1
    assert "rep_email" not in datos["incidentes"][0], "el resumen no debe exponer datos personales del reportante"


def test_incidentes_bd_caida_503(client, auth):
    r = client.get("/servicio/v1/incidentes", headers=auth)
    assert r.status_code == 503
    assert r.get_json()["error"]["code"] == "BD_NO_DISPONIBLE"


def test_incidente_no_encontrado_404(client, auth, monkeypatch):
    monkeypatch.setattr(incident_service, "get_incident_by_id", lambda i: None)
    r = client.get("/servicio/v1/incidentes/999", headers=auth)
    assert r.status_code == 404


def test_metodo_no_permitido_405(client, auth):
    r = client.get("/servicio/v1/analizar", headers=auth)
    assert r.status_code == 405
