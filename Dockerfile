# Agente de Gestión de Incidentes y Brechas de Privacidad (Grupo 4) – imagen de servicio
# No incluye secretos ni el modelo de IA: Ollama y PostgreSQL son servicios externos al contenedor.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8000 \
    INCIDENT_UPLOAD_FOLDER=/app/data/uploads/incidentes

WORKDIR /app

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

# Usuario sin privilegios
RUN groupadd --system --gid 10001 agente \
    && useradd --system --uid 10001 --gid agente --home-dir /app --shell /usr/sbin/nologin agente

COPY --chown=agente:agente app ./app
COPY --chown=agente:agente frontend ./frontend
COPY --chown=agente:agente fragmentos ./fragmentos
COPY --chown=agente:agente db ./db
COPY --chown=agente:agente datos_prueba.sql wsgi.py app.py ./

RUN mkdir -p /app/data/uploads/incidentes /app/uploads && chown -R agente:agente /app/data /app/uploads

USER agente
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import os,urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:%s/health' % os.environ.get('PORT','8000'), timeout=4).status == 200 else 1)"

# Tiempo de espera de gunicorn mayor que OLLAMA_READ_TIMEOUT para no cortar análisis largos
CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT} --workers ${GUNICORN_WORKERS:-2} --threads ${GUNICORN_THREADS:-4} --timeout ${GUNICORN_TIMEOUT:-120} --access-logfile - wsgi:app"]
