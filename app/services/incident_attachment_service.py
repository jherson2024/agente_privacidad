
import os
import uuid
from pathlib import Path
from datetime import datetime, timezone
from werkzeug.utils import secure_filename
from app.database import get_db_connection
UPLOAD_FOLDER = Path(os.getenv("INCIDENT_UPLOAD_FOLDER", os.path.join(os.path.dirname(__file__), "..", "uploads", "incidentes"))).resolve()
def _obtener_ruta_segura(ruta_relativa):
    ruta = (UPLOAD_FOLDER / ruta_relativa).resolve()
    if not ruta.is_relative_to(UPLOAD_FOLDER):
        raise ValueError("Ruta de archivo no permitida.")
    return ruta
def _obtener_usuario(cursor, user_id):
    if not user_id:
        raise ValueError("El usuario autenticado es obligatorio.")
    cursor.execute("SELECT username FROM demo.auth_user WHERE id = %s", (user_id,))
    usuario = cursor.fetchone()
    if not usuario:
        raise ValueError("El usuario indicado no existe.")
    return usuario["username"]
def _registrar_historial(cursor, incident_id, event_type, actor, user_id, description):
    cursor.execute("""
        INSERT INTO demo.core_incidenthistory
        (event_type, changed_at, actor, description, changed_by_id, incident_id)
        VALUES (%s, %s, %s, %s, %s, %s);
    """, (event_type, datetime.now(timezone.utc), actor, description, user_id, incident_id))
def registrar_adjunto(incident_id, archivo, uploaded_by_id):
    if not archivo or not archivo.filename:
        raise ValueError("Debe seleccionar un archivo.")
    nombre_original = os.path.basename(archivo.filename)
    nombre_seguro = secure_filename(nombre_original)
    if not nombre_seguro:
        raise ValueError("Nombre de archivo no válido.")
    nombre_unico = f"{uuid.uuid4().hex}{Path(nombre_seguro).suffix.lower()}"
    carpeta_incidente = f"incidente_{incident_id}"
    ruta_relativa = f"{carpeta_incidente}/{nombre_unico}"
    if len(ruta_relativa) > 100:
        raise ValueError("La ruta supera los 100 caracteres permitidos.")
    carpeta = _obtener_ruta_segura(carpeta_incidente)
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta_archivo = _obtener_ruta_segura(ruta_relativa)
    archivo.save(str(ruta_archivo))
    connection = None
    try:
        connection = get_db_connection()
        with connection.cursor() as cursor:
            actor = _obtener_usuario(cursor, uploaded_by_id)
            cursor.execute("""
                SELECT id FROM demo.core_incident
                WHERE id = %s AND is_deleted = FALSE;
            """, (incident_id,))
            if not cursor.fetchone():
                raise ValueError("El incidente no existe o está eliminado.")
            cursor.execute("""
                INSERT INTO demo.core_incidentattachment
                (file, file_name, uploaded_at, incident_id, uploaded_by_id)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id, file, file_name, uploaded_at, incident_id, uploaded_by_id;
            """, (ruta_relativa, nombre_original[:255], datetime.now(timezone.utc), incident_id, uploaded_by_id))
            adjunto = cursor.fetchone()
            detalle = f"Se adjuntó el documento '{adjunto['file_name']}' al incidente {incident_id}."
            _registrar_historial(cursor, incident_id, "CREATE", actor, uploaded_by_id, detalle)
        connection.commit()
        return adjunto
    except Exception:
        if connection:
            connection.rollback()
        if ruta_archivo.exists():
            ruta_archivo.unlink()
        raise
    finally:
        if connection:
            connection.close()
def listar_adjuntos(incident_id):
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT a.id, a.file, a.file_name, a.uploaded_at, a.incident_id, a.uploaded_by_id,
                       u.username AS uploaded_by
                FROM demo.core_incidentattachment a
                LEFT JOIN demo.auth_user u ON u.id = a.uploaded_by_id
                WHERE a.incident_id = %s
                ORDER BY a.uploaded_at DESC, a.id DESC;
            """, (incident_id,))
            return cursor.fetchall()
    finally:
        connection.close()
def obtener_adjunto(attachment_id):
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT a.id, a.file, a.file_name, a.uploaded_at, a.incident_id, a.uploaded_by_id,
                       u.username AS uploaded_by
                FROM demo.core_incidentattachment a
                LEFT JOIN demo.auth_user u ON u.id = a.uploaded_by_id
                WHERE a.id = %s;
            """, (attachment_id,))
            return cursor.fetchone()
    finally:
        connection.close()
def obtener_ruta_documento(attachment_id):
    adjunto = obtener_adjunto(attachment_id)
    if not adjunto:
        return None
    ruta = _obtener_ruta_segura(adjunto["file"])
    return ruta if ruta.is_file() else None
def modificar_adjunto(attachment_id, archivo=None, file_name=None, user_id=None):
    connection = None
    nueva_ruta = None
    adjunto = None
    try:
        connection = get_db_connection()
        with connection.cursor() as cursor:
            actor = _obtener_usuario(cursor, user_id)
            cursor.execute("""
                SELECT * FROM demo.core_incidentattachment
                WHERE id = %s
                FOR UPDATE;
            """, (attachment_id,))
            adjunto = cursor.fetchone()
            if not adjunto:
                raise ValueError("El documento no existe.")
            ruta_anterior = _obtener_ruta_segura(adjunto["file"])
            if archivo and archivo.filename:
                nombre_original = os.path.basename(archivo.filename)
                nombre_seguro = secure_filename(nombre_original)
                if not nombre_seguro:
                    raise ValueError("Nombre de archivo no válido.")
                nombre_unico = f"{uuid.uuid4().hex}{Path(nombre_seguro).suffix.lower()}"
                carpeta_incidente = f"incidente_{adjunto['incident_id']}"
                ruta_relativa = f"{carpeta_incidente}/{nombre_unico}"
                if len(ruta_relativa) > 100:
                    raise ValueError("La ruta supera los 100 caracteres permitidos.")
                carpeta = _obtener_ruta_segura(carpeta_incidente)
                carpeta.mkdir(parents=True, exist_ok=True)
                nueva_ruta = _obtener_ruta_segura(ruta_relativa)
                archivo.save(str(nueva_ruta))
                nuevo_file = ruta_relativa
                nuevo_nombre = nombre_original[:255]
            else:
                nuevo_file = adjunto["file"]
                nuevo_nombre = (file_name or adjunto["file_name"])[:255]
            cursor.execute("""
                UPDATE demo.core_incidentattachment
                SET file = %s, file_name = %s, uploaded_at = %s
                WHERE id = %s
                RETURNING id, file, file_name, uploaded_at, incident_id, uploaded_by_id;
            """, (nuevo_file, nuevo_nombre, datetime.now(timezone.utc), attachment_id))
            actualizado = cursor.fetchone()
            detalle = f"Se modificó el documento '{adjunto['file_name']}' por '{nuevo_nombre}' en el incidente {adjunto['incident_id']}."
            _registrar_historial(cursor, adjunto["incident_id"], "UPDATE", actor, user_id, detalle)
        connection.commit()
        if nueva_ruta and ruta_anterior.is_file():
            ruta_anterior.unlink()
        return actualizado
    except Exception:
        if connection:
            connection.rollback()
        if nueva_ruta and nueva_ruta.exists():
            nueva_ruta.unlink()
        raise
    finally:
        if connection:
            connection.close()
def eliminar_adjunto(attachment_id, user_id):
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            actor = _obtener_usuario(cursor, user_id)
            cursor.execute("""
                SELECT * FROM demo.core_incidentattachment
                WHERE id = %s
                FOR UPDATE;
            """, (attachment_id,))
            adjunto = cursor.fetchone()
            if not adjunto:
                raise ValueError("El documento no existe.")
            cursor.execute("""
                DELETE FROM demo.core_incidentattachment
                WHERE id = %s
                RETURNING id;
            """, (attachment_id,))
            eliminado = cursor.fetchone()
            detalle = f"Se eliminó el documento '{adjunto['file_name']}' del incidente {adjunto['incident_id']}."
            _registrar_historial(cursor, adjunto["incident_id"], "DELETE", actor, user_id, detalle)
        connection.commit()
        ruta_archivo = _obtener_ruta_segura(adjunto["file"])
        if ruta_archivo.is_file():
            ruta_archivo.unlink()
        return eliminado
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
