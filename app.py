
import time
import logging
_t0 = time.perf_counter()
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S"
)
log = logging.getLogger("startup")
def marca(mensaje):
    log.info("[ARRANQUE +%.3fs] %s", time.perf_counter() - _t0, mensaje)
marca("Iniciando servidor")
from app import create_app
marca("Importando y configurando aplicación Flask")
app = create_app()
marca("Aplicación Flask creada correctamente")
if __name__ == "__main__":
    marca("Iniciando servidor Flask con auto-reload")
    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True,
        use_reloader=True,
        threaded=True
    )
