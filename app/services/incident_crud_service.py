
from datetime import datetime, timezone
from psycopg2.extras import Json
from app.database import get_db_connection
CAMPOS_PERMITIDOS = {
    "incident_code", "rep_document_number", "rep_document_expiry",
    "rep_first_name", "rep_last_name_p", "rep_last_name_m",
    "rep_position", "rep_phone", "rep_email", "entity_type",
    "entity_ruc", "entity_name", "entity_phone", "entity_extension",
    "entity_department", "entity_province", "entity_district",
    "involves_personal_data", "incident_date", "incident_time",
    "detection_date", "detection_time", "incident_type", "status",
    "severity", "impact", "title", "description", "reported_by",
    "assigned_to", "affected_treatment", "dpo_contact_name",
    "dpo_contact_email", "dpo_contact_phone", "affected_data_types",
    "num_affected_subjects", "compromised_system", "affected_url",
    "evidence_refs", "measure_updated_registry", "measure_new_security",
    "measure_improved_policies", "measure_considered_resolved",
    "measure_reported_authorities", "security_measures_adopted",
    "resolved_date", "affected_cid"
}
CAMPOS_OBLIGATORIOS = {
    "incident_code", "incident_date", "incident_type", "status",
    "title", "involves_personal_data", "affected_data_types",
    "security_measures_adopted", "affected_cid"
}
def _obtener_usuario(cursor, user_id):
    if not user_id:
        raise ValueError("El usuario autenticado es obligatorio.")
    cursor.execute("SELECT username FROM auth_user WHERE id = %s", (user_id,))
    usuario = cursor.fetchone()
    if not usuario:
        raise ValueError("El usuario indicado no existe.")
    return usuario["username"]
def _registrar_historial(cursor, incident_id, event_type, actor, user_id, description):
    cursor.execute("""
        INSERT INTO core_incidenthistory
        (event_type, changed_at, actor, description, changed_by_id, incident_id)
        VALUES (%s, %s, %s, %s, %s, %s);
    """, (event_type, datetime.now(timezone.utc), actor, description, user_id, incident_id))
def _adaptar_valor(valor):
    """Las listas y diccionarios se guardan como JSON (columnas jsonb), no como arreglos."""
    return Json(valor) if isinstance(valor, (list, dict)) else valor
def _validar_datos(datos, crear=False):
    if not isinstance(datos, dict) or not datos:
        raise ValueError("Debe proporcionar los datos del incidente.")
    invalidos = set(datos) - CAMPOS_PERMITIDOS
    if invalidos:
        raise ValueError(f"Campos no permitidos: {', '.join(sorted(invalidos))}")
    if crear:
        faltantes = CAMPOS_OBLIGATORIOS - set(datos)
        if faltantes:
            raise ValueError(f"Faltan campos obligatorios: {', '.join(sorted(faltantes))}")
def listar_incidentes():
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT * FROM core_incident
                WHERE is_deleted = FALSE
                ORDER BY incident_date DESC, incident_time DESC;
            """)
            return cursor.fetchall()
    finally:
        connection.close()
def obtener_incidente(incident_id):
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT * FROM core_incident
                WHERE id = %s AND is_deleted = FALSE;
            """, (incident_id,))
            return cursor.fetchone()
    finally:
        connection.close()
PREFIJO_CODIGO = "UNSA-INC-"
ESTADO_INICIAL = "A"  # Registrado


def _siguiente_codigo(cursor):
    """Genera el siguiente código UNSA-INC-NNN; el bloqueo evita códigos duplicados entre registros simultáneos."""
    cursor.execute("SELECT pg_advisory_xact_lock(27704, 3);")
    cursor.execute("""
        SELECT COALESCE(MAX(CAST(SUBSTRING(incident_code FROM '[0-9]+$') AS INTEGER)), 0) AS ultimo
        FROM core_incident
        WHERE incident_code ~ %s;
    """, ("^" + PREFIJO_CODIGO + "[0-9]+$",))
    return f"{PREFIJO_CODIGO}{cursor.fetchone()['ultimo'] + 1:03d}"


def registrar_incidente(datos, user_id):
    datos = dict(datos or {})
    # El formulario web no envía código ni estado: se asignan automáticamente.
    generar_codigo = not datos.get("incident_code")
    if generar_codigo:
        datos["incident_code"] = ""
    if not datos.get("status"):
        datos["status"] = ESTADO_INICIAL
    for campo in ("affected_data_types", "security_measures_adopted", "affected_cid"):
        if datos.get(campo) is None:
            datos[campo] = []
    _validar_datos(datos, crear=True)
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            actor = _obtener_usuario(cursor, user_id)
            if generar_codigo:
                datos["incident_code"] = _siguiente_codigo(cursor)
            ahora = datetime.now(timezone.utc)
            campos = list(datos.keys()) + [
                "created_at", "updated_at", "is_deleted", "created_by_id"
            ]
            valores = [_adaptar_valor(datos[campo]) for campo in datos] + [
                ahora, ahora, False, user_id
            ]
            columnas = ", ".join(campos)
            placeholders = ", ".join(["%s"] * len(campos))
            cursor.execute(f"""
                INSERT INTO core_incident ({columnas})
                VALUES ({placeholders})
                RETURNING *;
            """, valores)
            incidente = cursor.fetchone()
            detalle = f"Se creó el incidente {incidente['incident_code']}: {incidente['title']}."
            _registrar_historial(cursor, incidente["id"], "CREATE", actor, user_id, detalle)
        connection.commit()
        return incidente
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
def modificar_incidente(incident_id, datos, user_id):
    _validar_datos(datos)
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            actor = _obtener_usuario(cursor, user_id)
            cursor.execute("""
                SELECT * FROM core_incident
                WHERE id = %s AND is_deleted = FALSE
                FOR UPDATE;
            """, (incident_id,))
            anterior = cursor.fetchone()
            if not anterior:
                raise ValueError("El incidente no existe o está eliminado.")
            cambios = [
                (campo, anterior.get(campo), valor)
                for campo, valor in datos.items()
                if anterior.get(campo) != valor
            ]
            if not cambios:
                connection.commit()
                return anterior
            ahora = datetime.now(timezone.utc)
            asignaciones = [f"{campo} = %s" for campo, _, _ in cambios]
            asignaciones.extend(["updated_at = %s", "updated_by_id = %s"])
            valores = [_adaptar_valor(nuevo) for _, _, nuevo in cambios] + [ahora, user_id, incident_id]
            cursor.execute(f"""
                UPDATE core_incident
                SET {', '.join(asignaciones)}
                WHERE id = %s
                RETURNING *;
            """, valores)
            actualizado = cursor.fetchone()
            detalle_cambios = "; ".join(
                f"{campo}: '{anterior_valor}' -> '{nuevo_valor}'"
                for campo, anterior_valor, nuevo_valor in cambios
            )
            detalle = f"Se modificó el incidente {incident_id}. Cambios: {detalle_cambios}."
            _registrar_historial(cursor, incident_id, "UPDATE", actor, user_id, detalle)
        connection.commit()
        return actualizado
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
def eliminar_incidente(incident_id, user_id):
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            actor = _obtener_usuario(cursor, user_id)
            cursor.execute("""
                SELECT * FROM core_incident
                WHERE id = %s AND is_deleted = FALSE
                FOR UPDATE;
            """, (incident_id,))
            incidente = cursor.fetchone()
            if not incidente:
                raise ValueError("El incidente no existe o ya está eliminado.")
            ahora = datetime.now(timezone.utc)
            cursor.execute("""
                UPDATE core_incident
                SET is_deleted = TRUE,
                    deleted_at = %s,
                    deleted_by_id = %s,
                    updated_at = %s,
                    updated_by_id = %s
                WHERE id = %s;
            """, (ahora, user_id, ahora, user_id, incident_id))
            detalle = (
                f"Se eliminó lógicamente el incidente {incident_id}. "
                f"Código: {incidente['incident_code']}. "
                f"Título: {incidente['title']}."
            )
            _registrar_historial(cursor, incident_id, "DELETE", actor, user_id, detalle)
        connection.commit()
        return incidente
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
