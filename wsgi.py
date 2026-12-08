"""Punto de entrada WSGI para producción (gunicorn wsgi:app).

app.py se mantiene para el arranque local de desarrollo (python app.py).
"""
import logging
from app import create_app

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
app = create_app()
