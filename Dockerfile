# Agente de Gestión de Incidentes y Brechas de Privacidad (Grupo 4) – imagen de servicio PIMS
# No incluye secretos ni el modelo de IA: Ollama y PostgreSQL son servicios externos al contenedor.
# Compatible con el broker PIMS: USER 10001:10001, --read-only, /data persistente, sin VOLUME.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8000 \
    PIMS_DATA_DIR=/data \
    INCIDENT_UPLOAD_FOLDER=/data/uploads/incidentes \
    GUNICORN_WORKERS=1 \
    GUNICORN_THREADS=4 \
    GUNICORN_TIMEOUT=120

WORKDIR /app

# Cliente PostgreSQL (psql, pg_dump, pg_restore) para los jobs pims-db-check, pims-backup y pims-restore
RUN apt-get update \
    && apt-get install -y --no-install-recommends postgresql-client \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --no-compile -r requirements.txt

# Usuario sin privilegios (UID/GID 10001, el que usa el broker)
RUN groupadd --system --gid 10001 agente \
    && useradd --system --uid 10001 --gid agente --home-dir /app --shell /usr/sbin/nologin agente

COPY app ./app
COPY frontend ./frontend
COPY fragmentos ./fragmentos
COPY db ./db
COPY datos_prueba.sql wsgi.py app.py ./
# Jobs restringidos del broker PIMS (finales LF garantizados por .gitattributes)
COPY pims/pims_postgres.py pims/pims-migrate pims/pims-import pims/pims-db-check pims/pims-backup pims/pims-restore ./

# Código de solo lectura; /data solo existe para ejecución local (en PIMS se monta el volumen)
RUN chmod 0555 /app/pims-migrate /app/pims-import /app/pims-db-check /app/pims-backup /app/pims-restore \
    && chmod 0444 /app/pims_postgres.py \
    && mkdir -p /data/uploads/incidentes /data/uploads/documentos_grupos \
    && chown -R 10001:10001 /data

USER 10001:10001
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import os,urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:%s/health' % os.environ.get('PORT','8000'), timeout=4).status == 200 else 1)"

# --worker-tmp-dir /tmp: con --read-only el único directorio escribible es el tmpfs /tmp
CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT} --workers ${GUNICORN_WORKERS} --threads ${GUNICORN_THREADS} --timeout ${GUNICORN_TIMEOUT} --worker-tmp-dir /tmp --access-logfile - wsgi:app"]
