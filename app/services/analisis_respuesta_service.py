
import json

OPCIONES_DISPONIBLES = (
    "subir_pdf_medidas_correctivas",
    "revisar_formulario",
    "ver_registros_similares",
    "descartar_analisis"
)

def procesar_respuesta_ia(datos):
    if isinstance(datos, str):
        try:
            datos = json.loads(datos)
        except json.JSONDecodeError as exc:
            raise ValueError("La respuesta de la IA no contiene un JSON válido.") from exc
    if not isinstance(datos, dict):
        raise ValueError("La respuesta de la IA debe ser un objeto JSON.")
    respuesta = datos.get("respuesta")
    if not isinstance(respuesta, str) or not respuesta.strip():
        raise ValueError("La IA no proporcionó una respuesta válida.")
    opciones_recibidas = datos.get("opciones", {})
    if not isinstance(opciones_recibidas, dict):
        opciones_recibidas = {}
    opciones = {
        nombre: opciones_recibidas.get(nombre) is True
        for nombre in OPCIONES_DISPONIBLES
    }
    return {
        "success": True,
        "respuesta": respuesta.strip(),
        "opciones": opciones
    }
