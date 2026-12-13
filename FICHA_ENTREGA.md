# Ficha de integración — Grupo 4

**Grupo:** Grupo 4 – Agente de Gestión de Incidentes y Brechas de Privacidad (Auditoría de Sistemas, UNSA)
**Responsable técnico:** _(completar por el grupo)_
**Contacto privado:** _(completar por canal privado; no publicar aquí)_
**ID exacto en el orquestador:** `incidentes` (operación `agent:incidentes`, URL interna `http://incidentes:8000`; se configura con `PIMS_AGENT_ID`)
**Repositorio:** https://github.com/jherson2024/agente_privacidad
**Rama:** `integracion-pims`
**SHA de commit probado (40 caracteres):** `2c67b4580bb4a2f011dbf6d739c66e78c10a527a`
**Imagen OCI y digest, si existe:** `pims/incidentes:publish` (linux/amd64, 297 MB descomprimida; `docker save` 66 MiB, límite 512 MiB). El digest lo devuelve el broker PIMS al publicarla.

## API/contrato

- **Protocolo:** HTTP/1.1 + JSON. API de servicio `/servicio/v1` (contrato nativo del agente; contrato completo en `docs/CONTRATO_API.md`). El contrato del orquestador PIMS no figura en el kit: queda pendiente adaptarlo en `app/integration/`.
- **Operación real (método y ruta):**
  - `POST /servicio/v1/analizar`: análisis de incidente con RAG y Ollama (operación principal)
  - `POST /servicio/v1/analisis/conversar` · `POST /servicio/v1/chat`
  - `POST /servicio/v1/incidentes/similares` · `GET /servicio/v1/incidentes` · `GET /servicio/v1/incidentes/<id>`
  - `GET /servicio/v1/info` · `GET /health` · `GET /ready`
  - La interfaz web y sus rutas originales `/api/*` se conservan sin cambios.
- **Puerto interno del contenedor:** 8000
- **Ejemplo de entrada ficticia:** `{"descripcion": "Se publicó por error en el portal un PDF ficticio con nombres y DNI de 40 postulantes."}`
- **Ejemplo de salida ficticia (resumida, obtenida en la prueba con Docker):**
  ```json
  {"ok": true, "data": {"respuesta": "El incidente involucra datos personales de 40 postulantes, lo cual requiere una respuesta según los procedimientos documentados en ISO/IEC 27701:2025...",
   "opciones": {"registrar_incidente": true, "ver_registros_similares": false, "descargar_plantilla_medidas": true, "ver_procedimiento_medidas": true, "descartar_analisis": false},
   "fragmentos_recuperados": [{"id": "ISO27701_B.3.12", "...": "..."}], "modo": "ollama_con_rag", "requiere_validacion_humana": true},
   "meta": {"request_id": "prueba-docker-001", "agent_id": null, "version": "1.1.0", "duracion_ms": 2842}}
  ```
- **Autenticación del servicio:** `Authorization: Bearer <token>`. El token llega por la variable `SERVICE_API_TOKEN` y se compara en tiempo constante. Sin token configurado, la API queda cerrada (503).
- **Timeout máximo y comportamiento ante errores:** conexión a Ollama 3 s, análisis 30 s, chat 10 s, conexión a PostgreSQL 5 s (todos configurables) y gunicorn 120 s. Los errores tienen códigos uniformes: 400, 401, 403, 404, 405, 502, 503 y 504 (tabla en `docs/CONTRATO_API.md`). No hay reintentos automáticos.
- **¿La operación guarda datos / tiene efectos externos?:** No. Toda la API `/servicio/v1` es de lectura o análisis. El registro, edición y eliminación de incidentes solo existe en la interfaz web humana.
- **¿Soporta idempotencia o correlación de peticiones?:** Correlación sí, con `X-Request-ID`. Las operaciones no tienen efectos laterales; las respuestas del modelo pueden variar.
- **¿Requiere aprobación humana?:** Sí. Las salidas de IA son recomendaciones (`requiere_validacion_humana: true`) y las decisiones, como comunicar a la autoridad o a los titulares, corresponden al Oficial de Datos Personales.

## Despliegue

- **Dockerfile listo:** sí (`python:3.11-slim`, usuario no root uid 10001, `HEALTHCHECK` sobre `/health`, gunicorn, sin secretos embebidos).
- **Cómo arrancar localmente:** `docker compose --env-file .env.docker up -d --build` y luego `docker compose --env-file .env.docker run --rm migraciones`. Sin Docker: `python app.py` o `iniciar.bat`. Detalle en `docs/INTEGRACION_PIMS.md`.
- **Dependencias externas y versiones:** Python 3.11, Flask 3.1.3, gunicorn 23.0.0, psycopg2-binary 2.9.13, requests 2.34.2, postgresql-client 17, PostgreSQL 17 y Ollama 0.40.x. Sin scikit-learn ni numpy: el TF-IDF es propio en Python.
- **CPU/RAM/almacenamiento estimados:**
  - Contenedor del agente: unos 50 MiB de RAM medidos en reposo (límite PIMS: 768 MiB y 1 CPU, 1 worker de gunicorn) e imagen de 297 MB.
  - Ollama con qwen3:1.7b: unos 1,7 GB de RAM con el modelo cargado y 1,4 GB de disco.
  - PostgreSQL: unos 40 MiB de RAM.
- **Modelo IA, embeddings, tamaño y proveedor:** `qwen3:1.7b` (1,4 GB) servido por Ollama local. No usa embeddings neuronales: el RAG es TF-IDF (implementación propia en Python, equivalente a la de scikit-learn) sobre 23 fragmentos de `fragmentos/`.
- **¿Requiere GPU?:** No. Funciona en CPU; en las pruebas locales se usó la GPU integrada. En un VPS sin GPU las respuestas serán más lentas, por lo que puede hacer falta subir `OLLAMA_READ_TIMEOUT`.
- **¿Funciona sin IA externa?:** No usa servicios de IA de terceros, solo Ollama dentro de la red. Sin Ollama, el análisis y el chat devuelven 503 `IA_NO_DISPONIBLE`, mientras que la consulta de incidentes y la búsqueda de similares siguen funcionando.
- **Healthcheck real:** `GET /health` (proceso vivo) y `GET /ready` (PostgreSQL con tablas del esquema, Ollama con el modelo descargado e índice RAG cargado; 503 si falta alguno).

## PostgreSQL

- **Motor y estructura actual de la aplicación:** PostgreSQL. Originalmente en la base `gestitel`, esquema `demo` (modelo Django de GESTITEL). Tablas: `auth_user`, `core_incident`, `core_incidentaction`, `core_incidentattachment`, `core_incidenthistory` y `core_incidentrecipient` (esta última, sin uso en el código). Ahora el esquema se configura con `DB_SCHEMA` (vía `search_path`) y se rechazan `public`, `core` y otros esquemas reservados.
- **Esquema objetivo asignado:** `privacidad` en la base `pims` (rol limitado `pims_privacidad`). La migración no crea el esquema y usa `lock_timeout = 15s` y `pg_advisory_xact_lock(27704, 1)`.
- **Migraciones previstas:** `db/migrations/V001__esquema_agente_incidentes.sql`, no destructiva (`CREATE ... IF NOT EXISTS`). Se aplica con `python db/gestionar_bd.py migrar`, en una transacción y con registro en `pims_schema_migraciones`.
- **Script de carga de datos de prueba:** `python db/gestionar_bd.py cargar-ensayo` carga `datos_prueba.sql` (20 incidentes sintéticos UNSA-INC-001…020) sin duplicar.
- **Datos personales o regulados tratados:** sí, por diseño: datos de reportantes (nombre, DNI, correo, teléfono) y descripción de incidentes que afectan datos personales. Las pruebas usan solo datos sintéticos, y la API de servicio no expone los datos del reportante en los listados.
- **Respaldo y reversión de migraciones:** reversión con `python db/gestionar_bd.py revertir --confirmar`, solo en ensayo (borra las tablas del agente en su esquema). Antes de migrar en PIMS se requiere un respaldo del esquema por parte del administrador. Los permisos mínimos propuestos están en `db/permisos_minimos.sql`.
- **¿Se verificó conexión mediante credencial técnica propia?:** no. Aún no se ha recibido la credencial de PIMS; la conexión se probó solo con un PostgreSQL 17 local de ensayo.

## Evidencias

- **Pruebas unitarias:** `python -m pytest -q` → `67 passed, 10 skipped`. Las 10 omitidas son de integración y requieren variables de entorno.
- **Pruebas de API:** incluidas en las unitarias (autenticación, contrato de entrada y salida, errores, 404/405). Prueba manual con `curl` contra el contenedor: `POST /servicio/v1/analizar` → 200, 2842 ms, 5 fragmentos RAG y `X-Request-ID` propagado; sin token → 401.
- **Pruebas de errores y timeouts:** Ollama caído real → 503; tiempo de conexión agotado → 503; tiempo de lectura agotado → 504; salida del modelo vacía o inválida → 502; PostgreSQL caído real → 503; JSON inválido o campos extra → 400.
- **Integración PostgreSQL 17 (ensayo):** `PIMS_TEST_DB=1 python -m pytest tests/integration/test_postgres.py` → `8 passed`. Cubre migración con rol limitado (sin CREATE sobre la base), migración idempotente, carga sin duplicados, `/ready`, lista y detalle, similares, persistencia CRUD con historial y JSON, y reversión con confirmación.
- **Integración con el modelo real:** `RUN_OLLAMA_TESTS=1 python -m pytest tests/integration/test_ollama_real.py` → `2 passed`.
- **CI:** `.github/workflows/ci-pims.yml` (pruebas, PostgreSQL 17 de servicio, build por SHA, prueba de humo y publicación OCI manual). **Aún no se ha ejecutado en GitHub** porque falta autorización para hacer push. El paso de humo se simuló en local: `/health` 200, `/ready` 503 sin dependencias y uid 10001.
- **Prueba de Docker local:** imagen construida, contenedor `healthy`, `/ready` 200 con PostgreSQL de ensayo y Ollama del anfitrión, y `docker compose` completo levantado con migraciones aplicadas. PostgreSQL no publica puertos.
- **Pendientes declarados:**
  1. Contrato del orquestador PIMS e ID del agente.
  2. Esquema asignado y credencial técnica.
  3. Registro OCI acordado.
  4. Ejecución del CI en GitHub.
  5. Inicio de sesión de usuarios en la interfaz web (hoy no existe; `APP_DEFAULT_USER_ID` es solo para pruebas locales).
  6. Plantilla `lista_incidentes.html` ausente (la ruta `/incidentes` falla desde antes de esta adaptación).
  7. Ubicación de Ollama en PIMS (contenedor propio o compartido) y recursos asignados.

**Confirmación:** no se incluyen contraseñas, tokens, .env, datos personales ni dumps reales.
