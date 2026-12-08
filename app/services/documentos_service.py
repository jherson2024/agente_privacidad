import os
import json
from pathlib import Path
from uuid import uuid4
from werkzeug.utils import secure_filename
MAX_PDF_SIZE = 20 * 1024 * 1024
GRUPOS_DOCUMENTOS = ("documento_1", "documento_2")
CARPETA_DOCUMENTOS = Path(os.getenv("GRUPOS_DOCUMENTOS_FOLDER", "uploads/documentos_grupos")).resolve()
def _obtener_carpeta(grupo_id, carpeta_base=CARPETA_DOCUMENTOS):
    grupo = str(grupo_id).strip()
    if grupo not in GRUPOS_DOCUMENTOS:
        raise ValueError("Grupo de documento no válido.")
    return Path(carpeta_base) / grupo
def _leer_metadatos(carpeta):
    archivo_json = carpeta / "documento.json"
    if not archivo_json.is_file():
        return None
    try:
        datos = json.loads(archivo_json.read_text(encoding="utf-8"))
        if not isinstance(datos, dict):
            return None
        return datos
    except (OSError, json.JSONDecodeError):
        return None
def guardar_pdf_grupo(archivo, grupo_id, carpeta_base=CARPETA_DOCUMENTOS):
    if not archivo or not archivo.filename:
        raise ValueError("No se ha seleccionado ningún archivo.")
    nombre = secure_filename(archivo.filename)
    if not nombre or not nombre.lower().endswith(".pdf"):
        raise ValueError("Solo se permiten archivos PDF.")
    contenido = archivo.read(MAX_PDF_SIZE + 1)
    if not contenido:
        raise ValueError("El archivo está vacío.")
    if len(contenido) > MAX_PDF_SIZE:
        raise ValueError("El PDF supera el límite de 20 MB.")
    if not contenido.startswith(b"%PDF-"):
        raise ValueError("El archivo seleccionado no es un PDF válido.")
    carpeta = _obtener_carpeta(grupo_id, carpeta_base)
    carpeta.mkdir(parents=True, exist_ok=True)
    metadatos_anteriores = _leer_metadatos(carpeta)
    nombre_guardado = f"{uuid4().hex}.pdf"
    destino = carpeta / nombre_guardado
    archivo_metadata = carpeta / "documento.json"
    temporal_metadata = carpeta / f".documento-{uuid4().hex}.tmp"
    metadatos = {
        "grupo_id": str(grupo_id),
        "nombre_original": nombre,
        "nombre_guardado": nombre_guardado,
        "tamano": len(contenido),
        "tipo": "application/pdf"
    }
    try:
        destino.write_bytes(contenido)
        temporal_metadata.write_text(json.dumps(metadatos, ensure_ascii=False), encoding="utf-8")
        temporal_metadata.replace(archivo_metadata)
    except Exception:
        destino.unlink(missing_ok=True)
        temporal_metadata.unlink(missing_ok=True)
        raise
    if metadatos_anteriores:
        nombre_anterior = metadatos_anteriores.get("nombre_guardado", "")
        if nombre_anterior and Path(nombre_anterior).name == nombre_anterior:
            archivo_anterior = carpeta / nombre_anterior
            if archivo_anterior != destino:
                archivo_anterior.unlink(missing_ok=True)
    return {"success": True, **metadatos, "ruta": str(destino)}
def obtener_pdf_grupo(grupo_id, carpeta_base=CARPETA_DOCUMENTOS):
    carpeta = _obtener_carpeta(grupo_id, carpeta_base)
    metadatos = _leer_metadatos(carpeta)
    if not metadatos:
        return None
    nombre_guardado = metadatos.get("nombre_guardado", "")
    if not nombre_guardado or Path(nombre_guardado).name != nombre_guardado:
        return None
    ruta = carpeta / nombre_guardado
    if not ruta.is_file():
        return None
    return {**metadatos, "ruta": ruta}
def listar_pdf_grupos(carpeta_base=CARPETA_DOCUMENTOS):
    documentos = {}
    for grupo_id in GRUPOS_DOCUMENTOS:
        documento = obtener_pdf_grupo(grupo_id, carpeta_base)
        if documento:
            documentos[grupo_id] = {
                "grupo_id": grupo_id,
                "nombre_original": documento["nombre_original"],
                "nombre_guardado": documento["nombre_guardado"],
                "tamano": documento["tamano"],
                "tipo": documento["tipo"]
            }
    return documentos