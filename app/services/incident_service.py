from datetime import date, time, datetime
from app.database import get_db_connection

def convertir_valores_json(datos):
    """Convierte fechas y horas a formatos compatibles con JSON."""
    if isinstance(datos, dict):
        return {clave: convertir_valores_json(valor) for clave, valor in datos.items()}
    if isinstance(datos, list):
        return [convertir_valores_json(valor) for valor in datos]
    if isinstance(datos, (date, time, datetime)):
        return datos.isoformat()
    return datos

def get_all_incidents():
    """Obtiene todos los incidentes no eliminados."""
    connection = None
    try:
        connection = get_db_connection()
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id, incident_code, incident_date, incident_time,
                       detection_date, detection_time, incident_type, status,
                       severity, impact, title, description, entity_name,
                       entity_ruc, entity_department, entity_province,
                       entity_district, involves_personal_data,
                       affected_data_types, num_affected_subjects,
                       compromised_system, affected_url,
                       security_measures_adopted, resolved_date, created_at
                FROM demo.core_incident
                WHERE is_deleted = FALSE
                ORDER BY incident_date DESC, incident_time DESC;
            """)
            incidentes = [dict(incident) for incident in cursor.fetchall()]
            return convertir_valores_json(incidentes)
    except Exception as error:
        print(f"Error al obtener incidentes: {error}")
        raise
    finally:
        if connection:
            connection.close()

def get_incident_by_code(incident_code):
    """Obtiene un incidente por su código."""
    connection = None
    try:
        connection = get_db_connection()
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT *
                FROM demo.core_incident
                WHERE incident_code = %s AND is_deleted = FALSE;
            """, (incident_code,))
            incident = cursor.fetchone()
            return convertir_valores_json(dict(incident)) if incident else None
    except Exception as error:
        print(f"Error al obtener el incidente: {error}")
        raise
    finally:
        if connection:
            connection.close()

def get_incident_by_id(incident_id):
    """Obtiene un incidente por su ID, incluyendo todos sus campos."""
    connection = None
    try:
        connection = get_db_connection()
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT *
                FROM demo.core_incident
                WHERE id = %s AND is_deleted = FALSE;
            """, (incident_id,))
            incident = cursor.fetchone()
            return convertir_valores_json(dict(incident)) if incident else None
    except Exception as error:
        print(f"Error al obtener el incidente por ID: {error}")
        raise
    finally:
        if connection:
            connection.close()

def get_incident_history(incident_id):
    """Obtiene el historial de eventos de un incidente."""
    connection = None
    try:
        connection = get_db_connection()
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id, event_type, changed_at, actor,
                       description, recipients_snapshot, changed_by_id
                FROM demo.core_incidenthistory
                WHERE incident_id = %s
                ORDER BY changed_at DESC, id DESC;
            """, (incident_id,))
            historial = [
                dict(evento) for evento in cursor.fetchall()
            ]
            return convertir_valores_json(historial)
    except Exception as error:
        print(f"Error al obtener el historial del incidente: {error}")
        raise
    finally:
        if connection:
            connection.close()