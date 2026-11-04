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
    log.info("[APP] Registrando rutas")
    from app.routes.pages import pages_bp
    from app.routes.incidents import incidents_bp
    app.register_blueprint(pages_bp)
    app.register_blueprint(incidents_bp)
    log.info("[APP] Rutas registradas correctamente")
    return app