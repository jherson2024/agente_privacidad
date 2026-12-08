
from datetime import date, time, datetime
from app.database import get_db_connection
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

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
            # COMPROBAR CODIFICACIÓN
            cursor.execute("SHOW server_encoding;")
            print("SERVER ENCODING:", cursor.fetchone())
            cursor.execute("SHOW client_encoding;")
            print("CLIENT ENCODING:", cursor.fetchone())
            # COMPROBAR TEXTO Y BYTES DIRECTAMENTE EN POSTGRESQL
            cursor.execute("""
                SELECT
                    description,
                    encode(convert_to(description, 'UTF8'), 'hex') AS bytes_hex
                FROM demo.core_incident
                WHERE id = 2;
            """)
            fila = cursor.fetchone()
            print("TEXTO PYTHON:", repr(fila["description"]) if fila else "Sin registro")
            print("BYTES POSTGRES:", fila["bytes_hex"] if fila else "Sin registro")
            # CONSULTA HABITUAL DE INCIDENTES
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
            print(
                "DESCRIPCIÓN EN SERVICE:",
                repr(incidentes[0]["description"]) if incidentes else "Sin registros"
            )
            print("ENCODING:", connection.encoding)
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
            historial = [dict(evento) for evento in cursor.fetchall()]
            return convertir_valores_json(historial)
    except Exception as error:
        print(f"Error al obtener el historial del incidente: {error}")
        raise
    finally:
        if connection:
            connection.close()


def buscar_incidentes_similares(descripcion, exclude_id=None, top_k=50):
    """Busca incidentes similares mediante TF-IDF y, si no encuentra coincidencias, devuelve todos los incidentes."""
    if not isinstance(descripcion, str) or not descripcion.strip():
        raise ValueError("La descripción del incidente es obligatoria.")
    incidentes = get_all_incidents()
    if exclude_id is not None:
        incidentes = [i for i in incidentes if str(i.get("id")) != str(exclude_id)]
    if not incidentes:
        return []
    campos = [
        "title",
        "description",
        "incident_type",
        "severity",
        "impact",
        "affected_data_types",
        "compromised_system",
        "security_measures_adopted"
    ]
    def construir_texto(incidente):
        partes = []
        for campo in campos:
            valor = incidente.get(campo)
            if valor is not None:
                partes.append(str(valor))
        return " ".join(partes)
    documentos = [construir_texto(i) for i in incidentes]
    vectorizer = TfidfVectorizer(
        lowercase=True,
        strip_accents="unicode",
        ngram_range=(1, 2),
        sublinear_tf=True
    )
    try:
        matriz = vectorizer.fit_transform(documentos + [descripcion.strip()])
        similitudes = cosine_similarity(matriz[-1], matriz[:-1]).flatten()
    except ValueError:
        similitudes = [0.0] * len(incidentes)
    resultados = []
    for incidente, similitud in zip(incidentes, similitudes):
        if similitud <= 0:
            continue
        item = dict(incidente)
        item["similitud"] = round(float(similitud) * 100, 2)
        resultados.append(item)
    if not resultados:
        resultados = []
        for incidente in incidentes:
            item = dict(incidente)
            item["similitud"] = 0.0
            resultados.append(item)
    resultados.sort(key=lambda item: item["similitud"], reverse=True)
    return resultados[:max(1, min(int(top_k), 100))]
