
import os
from pathlib import Path
from uuid import uuid4
from werkzeug.utils import secure_filename

MAX_PDF_SIZE = 20 * 1024 * 1024


def carpeta_documentos_por_defecto():
    """En PIMS el contenedor es de solo lectura: los PDF se guardan en el volumen /data."""
    datos = os.getenv("PIMS_DATA_DIR")
    if datos or Path("/data").is_dir():
        return Path(datos or "/data") / "uploads" / "documentos_grupos"
    return Path("uploads/documentos_grupos")

def guardar_pdf_grupo(archivo, grupo_id, carpeta_base=None):
    if not archivo or not archivo.filename:
        raise ValueError("No se ha seleccionado ningún archivo.")
    if not grupo_id:
        raise ValueError("Debe indicarse el grupo al que pertenece el documento.")
    nombre = secure_filename(archivo.filename)
    if not nombre.lower().endswith(".pdf"):
        raise ValueError("Solo se permiten archivos PDF.")
    contenido = archivo.read(MAX_PDF_SIZE + 1)
    if not contenido:
        raise ValueError("El archivo está vacío.")
    if len(contenido) > MAX_PDF_SIZE:
        raise ValueError("El PDF supera el límite de 20 MB.")
    if not contenido.startswith(b"%PDF-"):
        raise ValueError("El archivo seleccionado no es un PDF válido.")
    archivo.stream.seek(0)
    grupo = secure_filename(str(grupo_id))
    if not grupo:
        raise ValueError("Identificador de grupo no válido.")
    carpeta = Path(carpeta_base or carpeta_documentos_por_defecto()) / grupo
    carpeta.mkdir(parents=True, exist_ok=True)
    nombre_guardado = f"{uuid4().hex}.pdf"
    destino = carpeta / nombre_guardado
    destino.write_bytes(contenido)
    return {
        "success": True,
        "grupo_id": str(grupo_id),
        "nombre_original": nombre,
        "nombre_guardado": nombre_guardado,
        "ruta": str(destino),
        "tamano": len(contenido),
        "tipo": "application/pdf"
    }
