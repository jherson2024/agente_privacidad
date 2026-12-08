import os
import logging
from dotenv import load_dotenv
from flask import Flask
load_dotenv()
log = logging.getLogger("startup")
def create_app():
    log.info("[APP] Creando aplicación Flask")
    app = Flask(
        __name__,
        template_folder="../frontend/templates",
        static_folder="../frontend/static"
    )
    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY")
    if not app.config["SECRET_KEY"]:
        raise RuntimeError("Falta configurar SECRET_KEY en el archivo .env")
    log.info("[APP] Registrando rutas")
    from app.routes.pages import pages_bp
    from app.routes.incidents import incidents_bp
    app.register_blueprint(pages_bp)
    app.register_blueprint(incidents_bp)
    log.info("[APP] Rutas registradas correctamente")
    return app  