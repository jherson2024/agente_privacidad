
from datetime import date, datetime, timezone
from app.database import get_db_connection
def _obtener_usuario(cursor, user_id):
    if not user_id:
        raise ValueError("El usuario autenticado es obligatorio.")
    cursor.execute("SELECT username FROM demo.auth_user WHERE id = %s", (user_id,))
    usuario = cursor.fetchone()
    if not usuario:
        raise ValueError("El usuario indicado no existe.")
    return usuario["username"]
def _registrar_historial(cursor, incident_id, event_type, actor, user_id, description, recipients_snapshot=None):
    cursor.execute("""
        INSERT INTO demo.core_incidenthistory
            (event_type, changed_at, actor, description, recipients_snapshot, changed_by_id, incident_id)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        RETURNING id;
    """, (event_type, datetime.now(timezone.utc), actor, description, recipients_snapshot, user_id, incident_id))
    return cursor.fetchone()
def registrar_accion(incident_id, action_type, description, responsible=None, action_date=None, evidence=None, position=0, user_id=None):
    if not incident_id:
        raise ValueError("El incidente es obligatorio.")
    if not action_type or len(action_type) != 1:
        raise ValueError("El tipo de acción debe tener un carácter.")
    if not description or not description.strip():
        raise ValueError("La descripción es obligatoria.")
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            actor = _obtener_usuario(cursor, user_id)
            cursor.execute("SELECT id FROM demo.core_incident WHERE id = %s AND is_deleted = FALSE", (incident_id,))
            if not cursor.fetchone():
                raise ValueError("El incidente no existe o está eliminado.")
            fecha = action_date or date.today()
            cursor.execute("""
                INSERT INTO demo.core_incidentaction
                    (incident_id, action_type, responsible, action_date, description, evidence, position)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING id, incident_id, action_type, responsible, action_date, description, evidence, position;
            """, (incident_id, action_type, responsible, fecha, description.strip(), evidence, position))
            accion = cursor.fetchone()
            detalle = f"Se registró la acción ID {accion['id']}. Tipo: {action_type}; Responsable: {responsible or 'No especificado'}; Descripción: {description.strip()}."
            _registrar_historial(cursor, incident_id, "CREATE", actor, user_id, detalle)
        connection.commit()
        return accion
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
def listar_acciones(incident_id):
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id, incident_id, action_type, responsible, action_date, description, evidence, position
                FROM demo.core_incidentaction
                WHERE incident_id = %s
                ORDER BY position ASC, action_date ASC, id ASC;
            """, (incident_id,))
            return cursor.fetchall()
    finally:
        connection.close()
def obtener_accion(action_id):
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id, incident_id, action_type, responsible, action_date, description, evidence, position
                FROM demo.core_incidentaction
                WHERE id = %s;
            """, (action_id,))
            return cursor.fetchone()
    finally:
        connection.close()
def modificar_accion(action_id, datos, user_id):
    campos_permitidos = {"action_type", "responsible", "action_date", "description", "evidence", "position"}
    if not isinstance(datos, dict) or not datos:
        raise ValueError("Debe proporcionar los datos de la acción.")
    invalidos = set(datos) - campos_permitidos
    if invalidos:
        raise ValueError(f"Campos no permitidos: {', '.join(sorted(invalidos))}")
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            actor = _obtener_usuario(cursor, user_id)
            cursor.execute("""
                SELECT id, incident_id, action_type, responsible, action_date, description, evidence, position
                FROM demo.core_incidentaction
                WHERE id = %s
                FOR UPDATE;
            """, (action_id,))
            anterior = cursor.fetchone()
            if not anterior:
                raise ValueError("La acción no existe.")
            nuevos = dict(anterior)
            nuevos.update(datos)
            nuevos["description"] = (nuevos["description"] or "").strip()
            if not nuevos["action_type"] or len(nuevos["action_type"]) != 1:
                raise ValueError("El tipo de acción debe tener un carácter.")
            if not nuevos["description"]:
                raise ValueError("La descripción es obligatoria.")
            if nuevos["position"] is None or int(nuevos["position"]) < 0:
                raise ValueError("La posición debe ser un número entero igual o mayor que cero.")
            nuevos["position"] = int(nuevos["position"])
            campos = ["action_type", "responsible", "action_date", "description", "evidence", "position"]
            cambios = [campo for campo in campos if anterior[campo] != nuevos[campo]]
            if not cambios:
                connection.commit()
                return anterior
            cursor.execute("""
                UPDATE demo.core_incidentaction
                SET action_type = %s, responsible = %s, action_date = %s,
                    description = %s, evidence = %s, position = %s
                WHERE id = %s
                RETURNING id, incident_id, action_type, responsible, action_date, description, evidence, position;
            """, tuple(nuevos[campo] for campo in campos) + (action_id,))
            actualizado = cursor.fetchone()
            etiquetas = {
                "action_type": "Tipo", "responsible": "Responsable",
                "action_date": "Fecha", "description": "Descripción",
                "evidence": "Evidencia", "position": "Posición"
            }
            detalle_cambios = "; ".join(
                f"{etiquetas[campo]}: '{anterior[campo]}' -> '{nuevos[campo]}'"
                for campo in cambios
            )
            detalle = f"Se modificó la acción ID {action_id}. Cambios: {detalle_cambios}."
            _registrar_historial(cursor, anterior["incident_id"], "UPDATE", actor, user_id, detalle)
        connection.commit()
        return actualizado
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
def eliminar_accion(action_id, user_id):
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            actor = _obtener_usuario(cursor, user_id)
            cursor.execute("""
                SELECT id, incident_id, action_type, responsible, action_date, description, evidence, position
                FROM demo.core_incidentaction
                WHERE id = %s
                FOR UPDATE;
            """, (action_id,))
            accion = cursor.fetchone()
            if not accion:
                raise ValueError("La acción no existe.")
            detalle = f"Se eliminó la acción ID {accion['id']}. Tipo: {accion['action_type']}; Responsable: {accion['responsible'] or 'No especificado'}; Descripción: {accion['description']}."
            _registrar_historial(cursor, accion["incident_id"], "DELETE", actor, user_id, detalle)
            cursor.execute("DELETE FROM demo.core_incidentaction WHERE id = %s", (action_id,))
        connection.commit()
        return accion
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
