# Integración del Agente de Incidentes y Brechas (Grupo 4) con PIMS

Estado: **preparado técnicamente para validación. NO desplegado ni conectado a PIMS.**

## 1. Arquitectura

```mermaid
flowchart LR
  subgraph Cliente
    UI[Interfaz web humana<br/>/ , /incidentes/*, /api/*]
    ORQ[Orquestador PIMS<br/>contrato pendiente]
  end
  subgraph Contenedor agente :8000
    F[Flask + gunicorn]
    AD[Adaptador /servicio/v1<br/>token · validación · X-Request-ID]
    SV[Servicios<br/>analysis · chat · incident_*]
    RAG[RAG TF-IDF<br/>23 fragmentos]
    H[/health · /ready/]
  end
  PG[(PostgreSQL 17<br/>esquema DB_SCHEMA)]
  OL[Ollama<br/>qwen3:1.7b]
  UI --> F
  ORQ -- Bearer --> AD --> SV
  F --> SV
  SV --> RAG
  SV -- psycopg2 / search_path --> PG
  SV -- HTTP /api/generate, /api/chat --> OL
  H -.-> PG & OL & RAG
```

| Módulo | Archivo | Función |
|---|---|---|
| Configuración | `app/config.py` | Lee todas las variables de entorno y valida `DB_SCHEMA`. |
| Conexión a BD | `app/database.py` | Abre la conexión con `search_path` fijado al esquema del agente. |
| Adaptador PIMS | `app/integration/` | Expone la API de servicio con token, contratos y errores uniformes. |
| Salud | `app/routes/health.py` | Comprobaciones reales `/health` y `/ready`. |
| Lógica original | `app/services/`, `app/rag/`, `app/routes/` | Conservada. Solo cambiaron la configuración y el esquema, y se añadió `Json` al guardar listas. |
| Migraciones | `db/` | Esquema versionado, carga de ensayo, reversión y permisos mínimos. |

## 2. Variables de entorno (sin valores secretos)

| Variable | Defecto | Uso |
|---|---|---|
| `DB_HOST` / `DB_PORT` / `DB_NAME` / `DB_USER` | localhost / 5432 / gestitel / postgres | Conexión a PostgreSQL |
| `DB_PASSWORD` | – (secreto) | Credencial técnica |
| `DB_SCHEMA` | `demo` | Esquema del agente; en PIMS, el que asigne el administrador |
| `DB_SSLMODE` / `DB_CONNECT_TIMEOUT` | prefer / 5 | |
| `OLLAMA_BASE_URL` / `OLLAMA_MODEL` | http://127.0.0.1:11434 / qwen3:1.7b | |
| `OLLAMA_CONNECT_TIMEOUT` / `OLLAMA_READ_TIMEOUT` / `OLLAMA_CHAT_READ_TIMEOUT` | 3 / 30 / 10 | Segundos |
| `SERVICE_API_TOKEN` | – (secreto) | Token Bearer de `/servicio/v1`; sin él, la API queda cerrada |
| `FLASK_SECRET_KEY` | – (secreto) | Sesiones de la interfaz web |
| `PIMS_AGENT_ID` | – | ID asignado por el administrador |
| `APP_DEFAULT_USER_ID` | – | Solo pruebas locales (no hay inicio de sesión) |
| `PORT`, `GUNICORN_WORKERS`, `GUNICORN_THREADS`, `GUNICORN_TIMEOUT` | 8000, 1, 4, 120 | Contenedor |
| `INCIDENT_UPLOAD_FOLDER` / `PIMS_DATA_DIR` | /data/uploads/incidentes · /data | Adjuntos y documentos (volumen persistente `/data`) |
| `DATABASE_URL` | – (secreto) | Conexión completa en PIMS; tiene prioridad sobre `DB_*` |

Plantillas: `.env.example` (local) y `.env.docker.example` (compose).

## 3. Ejecución local

**Sin Docker** (como antes):
```powershell
copy .env.example .env      # completar DB_PASSWORD
.\iniciar.bat               # arranca Ollama y Flask en http://127.0.0.1:5000
```

**Con Docker** (entorno de ensayo completo):
```powershell
copy .env.docker.example .env.docker      # completar claves
docker compose --env-file .env.docker up -d --build
docker compose --env-file .env.docker run --rm migraciones
curl http://127.0.0.1:8000/ready
```
Por defecto usa el Ollama instalado en el equipo (`host.docker.internal`). Para usar Ollama en un contenedor:
`docker compose --profile ollama up -d`, `docker compose exec ollama ollama pull qwen3:1.7b` y `OLLAMA_BASE_URL=http://ollama:11434`.

**Base de datos:**
```powershell
python db/gestionar_bd.py estado
python db/gestionar_bd.py migrar
python db/gestionar_bd.py cargar-ensayo
python db/gestionar_bd.py revertir --confirmar   # solo ensayo
```

**Pruebas:**
```powershell
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q                                                       # unitarias
$env:PIMS_TEST_DB="1"; python -m pytest tests/integration/test_postgres.py    # requiere PostgreSQL de ensayo (DB_*)
$env:RUN_OLLAMA_TESTS="1"; python -m pytest tests/integration/test_ollama_real.py
```

## 4. Resultados de pruebas (07/12/2026, entorno local)

| Prueba | Resultado |
|---|---|
| Unitarias (autenticación, contratos, validación, errores, timeouts, rutas originales, RAG, configuración, DATABASE_URL, migración con rol limitado, TF-IDF, jobs pims-*, Dockerfile) | 67 passed |
| Integración con PostgreSQL 17 de ensayo, incluida migración con rol limitado | 8 passed |
| Simulación del broker PIMS (`--read-only`, UID 10001, `pims-db-check`, `pims-migrate`, `pims-import`, `pims-backup`, `/health` 200, `/servicio/v1/incidentes` 200) | OK |
| Integración con Ollama real (qwen3:1.7b) | 2 passed |
| Docker: build, usuario no root, healthcheck `healthy`, `/ready` 200 con dependencias reales | OK |
| docker compose completo + migraciones; PostgreSQL sin puertos publicados | OK |
| Prueba de humo del CI simulada (`/health` 200, `/ready` 503 sin dependencias, uid ≠ 0) | OK |
| CI en GitHub Actions | **No ejecutado** (sin push) |

## 5. Cambios respecto al proyecto original

- Conexión, esquema, URL y modelo de Ollama y tiempos de espera pasan a variables de entorno, con los mismos valores por defecto.
- Las consultas ya no llevan el prefijo fijo `demo.`: el esquema llega por `search_path`.
- Se corrigió el guardado de campos JSON (`affected_data_types`, `security_measures_adopted`, `affected_cid`), que psycopg2 enviaba como arreglos.
- Se añadió `FLASK_SECRET_KEY` (antes no había clave de sesión) y `APP_DEFAULT_USER_ID` opcional para pruebas.
- Se añadieron la API de servicio, la salud, las migraciones, Docker, CI, pruebas y documentación. **No se eliminó ningún módulo ni ruta.**

## 6. Pendientes y bloqueos

| Pendiente | Responsable |
|---|---|
| Contrato del orquestador PIMS (formato de mensajes, ruta o herramienta esperada) | Administrador / Guía Maestra |
| ID del agente en el orquestador | Administrador |
| Esquema asignado y credencial técnica PostgreSQL (canal privado) | Administrador |
| Registro OCI acordado y credenciales de publicación | Administrador |
| Dónde corre Ollama en PIMS y recursos asignados (CPU/RAM) | Administrador |
| Ejecutar el CI en GitHub (push de la rama) | Grupo, con autorización |
| Inicio de sesión en la interfaz web | Grupo |
| Plantilla `lista_incidentes.html` ausente (`/incidentes` falla desde antes) | Grupo |
