import os
import secrets
import logging
from flask import Flask

log = logging.getLogger("startup")

def create_app():
    log.info("[APP] Creando aplicación Flask")
    app = Flask(
        __name__,
        template_folder="../frontend/templates",
        static_folder="../frontend/static"
    )
    clave = os.getenv("FLASK_SECRET_KEY", "").strip()
    if not clave:
        clave = secrets.token_hex(32)
        log.warning("[APP] FLASK_SECRET_KEY no definida: se usa una clave temporal (las sesiones se pierden al reiniciar).")
    app.config["SECRET_KEY"] = clave
    app.config["MAX_CONTENT_LENGTH"] = int(os.getenv("MAX_CONTENT_LENGTH_MB", "25")) * 1024 * 1024
    log.info("[APP] Registrando rutas")
    from app.routes.pages import pages_bp
    from app.routes.incidents import incidents_bp
    from app.routes.health import health_bp
    from app.integration.routes import servicio_bp
    app.register_blueprint(pages_bp)
    app.register_blueprint(incidents_bp)
    app.register_blueprint(health_bp)
    app.register_blueprint(servicio_bp)
    log.info("[APP] Rutas registradas correctamente")
    return app
