# Contrato de la API de servicio – Agente de Incidentes y Brechas (Grupo 4)

> **Alcance.** Este es el contrato **nativo del agente**, implementado y probado en `app/integration/`.
> El kit PIMS del 06/12/2026 **no publica el contrato del orquestador**; cuando el administrador lo
> entregue, la traducción se hará en el adaptador sin cambiar la lógica ni las rutas originales `/api/*`.

- **Protocolo:** HTTP/1.1 + JSON (UTF-8). Prefijo: `/servicio/v1`.
- **Puerto interno del contenedor:** `8000`.
- **Autenticación:** `Authorization: Bearer <token>`. El token se inyecta con `SERVICE_API_TOKEN`.
  Sin token configurado la API responde `503 SERVICIO_NO_CONFIGURADO`.
- **Correlación:** cabecera opcional `X-Request-ID` (`[A-Za-z0-9._:-]{1,64}`); se devuelve en la
  respuesta y en `meta.request_id`. Si no llega, se genera un UUID.
- **Efectos:** ninguna operación de `/servicio/v1` escribe en la base de datos ni tiene efectos externos.
  Las respuestas de IA llevan `requiere_validacion_humana: true`.
- **Idempotencia:** todas las operaciones son de lectura o análisis, sin efectos laterales. Las respuestas
  del modelo pueden variar entre llamadas.

## Sobre de respuesta

```json
{ "ok": true,  "data": { ... }, "meta": { "request_id": "...", "agent_id": null, "version": "1.1.0", "duracion_ms": 2842 } }
{ "ok": false, "error": { "code": "ENTRADA_INVALIDA", "message": "...", "details": { "campo": "descripcion" } }, "meta": { ... } }
```

`agent_id` es `null` hasta que el administrador asigne el ID (`PIMS_AGENT_ID`).

## Operaciones

| Método | Ruta | Entrada | Salida (`data`) |
|---|---|---|---|
| GET | `/servicio/v1/info` | – | nombre, versión, modelo, controles, operaciones |
| POST | `/servicio/v1/analizar` | `{"descripcion": str ≤2000}` | análisis |
| POST | `/servicio/v1/analisis/conversar` | `{"mensaje": str ≤2000, "historial": [{"rol": "usuario"\|"asistente", "contenido": str}] ≤20}` | análisis |
| POST | `/servicio/v1/chat` | `{"mensaje": str ≤2000, "historial": [{"role": "user"\|"assistant", "content": str}] ≤20}` | `{respuesta, modelo, modo, requiere_validacion_humana}` |
| POST | `/servicio/v1/incidentes/similares` | `{"descripcion": str ≤5000, "top_k": 1..50 (10), "excluir_id": int?}` | `{total, incidentes: [resumen + similitud]}` |
| GET | `/servicio/v1/incidentes` | – | `{total, incidentes: [resumen]}` |
| GET | `/servicio/v1/incidentes/<id>` | – | incidente completo |

Se rechazan campos no declarados (`400`).

**Análisis** (`analizar` y `analisis/conversar`):

```json
{
  "respuesta": "texto del agente",
  "opciones": { "registrar_incidente": true, "ver_registros_similares": false,
                "descargar_plantilla_medidas": true, "ver_procedimiento_medidas": true, "descartar_analisis": false },
  "fragmentos_recuperados": [ { "id": "ISO27701_B.3.12", "documento": "ISO/IEC 27701:2025", "seccion": "B.3.12",
                                "titulo": "...", "tipo": "...", "contenido": "...", "relevancia": 0.132 } ],
  "modo": "ollama_con_rag",
  "requiere_validacion_humana": true
}
```

**Resumen de incidente:** `id, incident_code, title, incident_type, status, severity, impact, incident_date,
detection_date, involves_personal_data, num_affected_subjects, compromised_system, resolved_date`.
El resumen **no** incluye datos personales del reportante.

## Ejemplo ficticio

```bash
curl -X POST http://127.0.0.1:8000/servicio/v1/analizar \
  -H "Authorization: Bearer $SERVICE_API_TOKEN" -H "Content-Type: application/json" \
  -H "X-Request-ID: demo-001" \
  -d '{"descripcion":"Se publicó por error en el portal un PDF ficticio con nombres y DNI de 40 postulantes."}'
```

## Errores y tiempos de espera

| HTTP | `code` | Causa |
|---|---|---|
| 400 | `ENTRADA_INVALIDA` | JSON ausente o mal formado, campo faltante, tipo o límite incorrecto, campo extra |
| 401 | `NO_AUTENTICADO` | Falta la cabecera Bearer |
| 403 | `TOKEN_INVALIDO` | Token incorrecto |
| 404 | `NO_ENCONTRADO` | Incidente inexistente o eliminado |
| 405 | `METODO_NO_PERMITIDO` | Método HTTP incorrecto |
| 502 | `IA_ERROR` / `SALIDA_IA_INVALIDA` | Ollama devolvió error o una salida vacía o inválida |
| 503 | `IA_NO_DISPONIBLE` | Ollama inaccesible (conexión rechazada o tiempo de conexión agotado) |
| 503 | `BD_NO_DISPONIBLE` | PostgreSQL inaccesible |
| 503 | `SERVICIO_NO_CONFIGURADO` | Falta `SERVICE_API_TOKEN` |
| 504 | `IA_TIEMPO_AGOTADO` | El modelo no terminó dentro de `OLLAMA_READ_TIMEOUT` / `OLLAMA_CHAT_READ_TIMEOUT` |
| 500 | `ERROR_INTERNO` / `BD_ERROR` | Error no previsto |

Tiempos de espera: conexión a Ollama `OLLAMA_CONNECT_TIMEOUT` (3 s); análisis `OLLAMA_READ_TIMEOUT` (30 s);
chat `OLLAMA_CHAT_READ_TIMEOUT` (10 s); conexión a PostgreSQL `DB_CONNECT_TIMEOUT` (5 s); gunicorn `GUNICORN_TIMEOUT` (120 s).
El agente no reintenta automáticamente las llamadas a la IA; el reintento queda a cargo del orquestador.

## Salud

- `GET /health` → `200` si el proceso responde (no consulta dependencias).
- `GET /ready` → `200` solo si PostgreSQL (tablas del esquema), Ollama (modelo descargado) y el índice RAG están
  disponibles; si no, `503` con el detalle por componente.

**Un 200 en `/health` no significa que el agente esté integrado en PIMS.**
