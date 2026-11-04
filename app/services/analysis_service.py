
import json
import time
import logging
import requests
from threading import Lock
from app.services.rag_service import RAGService

logger = logging.getLogger(__name__)
OLLAMA_URL = "http://127.0.0.1:11434/api/generate"
MODEL = "qwen3:1.7b"
_rag_service = None
_rag_lock = Lock()
def obtener_rag_service():
    global _rag_service
    if _rag_service is None:
        with _rag_lock:
            if _rag_service is None:
                _rag_service = RAGService()
    return _rag_service
PROMPT = """Analiza el incidente de privacidad utilizando la descripción proporcionada y el contexto documental recuperado.
Devuelve EXCLUSIVAMENTE un objeto JSON válido, sin Markdown ni texto adicional, con esta estructura:
{
  "incidente": {
    "rep_document_number": null,
    "rep_document_expiry": null,
    "rep_first_name": null,
    "rep_last_name_p": null,
    "rep_last_name_m": null,
    "rep_position": null,
    "rep_phone": null,
    "rep_email": null,
    "entity_type": null,
    "entity_ruc": null,
    "entity_name": null,
    "entity_phone": null,
    "entity_extension": null,
    "entity_department": null,
    "entity_province": null,
    "entity_district": null,
    "title": null,
    "incident_type": null,
    "incident_date": null,
    "incident_time": null,
    "detection_date": null,
    "detection_time": null,
    "severity": null,
    "impact": null,
    "involves_personal_data": null,
    "compromised_system": null,
    "affected_url": null,
    "description": null,
    "reported_by": null,
    "assigned_to": null,
    "affected_treatment": null,
    "num_affected_subjects": null,
    "affected_data_types": [],
    "dpo_contact_name": null,
    "dpo_contact_email": null,
    "dpo_contact_phone": null,
    "measure_updated_registry": null,
    "measure_new_security": null,
    "measure_improved_policies": null,
    "measure_considered_resolved": null,
    "measure_reported_authorities": null,
    "resolved_date": null,
    "security_measures_adopted": null,
    "affected_cid": [],
    "evidence_refs": null
  },
  "analisis": {
    "resumen": "",
    "clasificacion": "",
    "recomendacion_acciones": [],
    "informacion_faltante": [],
    "validacion_humana": true
  },
  "fundamento_documental": [
    {
      "accion": "",
      "documento": "",
      "apartado": "",
      "pagina": null,
      "justificacion": ""
    }
  ]
}
REGLAS PARA COMPLETAR EL INCIDENTE:
- Completa todos los campos que puedan obtenerse explícitamente de la descripción.
- No inventes datos personales, nombres, teléfonos, correos, RUC ni información de la entidad.
- Si un dato no aparece en la descripción, utiliza null.
- El campo title debe ser un título breve que describa el incidente.
- El campo description debe contener una descripción clara y organizada de los hechos proporcionados.
- Las fechas deben usar el formato YYYY-MM-DD.
- Las horas deben usar el formato HH:MM:SS.
- incident_type debe utilizar exclusivamente uno de estos códigos:
  UA: Acceso no autorizado.
  DL: Fuga o pérdida de datos.
  MW: Malware o ransomware.
  PH: Phishing o ingeniería social.
  DS: Denegación de servicio.
  HE: Error humano.
  DV: Robo o pérdida de dispositivo.
  OT: Otro.
- severity debe utilizar exclusivamente:
  L: Baja, M: Media, H: Alta, C: Crítica.
- impact debe utilizar exclusivamente:
  L: Bajo, M: Medio, H: Alto, V: Muy alto.
- entity_type debe utilizar R para privada y U para pública, únicamente si se conoce.
- involves_personal_data debe ser true o false únicamente cuando exista evidencia suficiente; de lo contrario null.
- affected_data_types debe ser una lista de tipos de datos personales identificados.
- num_affected_subjects debe ser un número entero o null.
- affected_cid debe utilizar únicamente C (Confidencialidad), I (Integridad) y D (Disponibilidad), cuando exista evidencia.
- Los campos measure_* deben utilizar Y (Sí), N (No), U (Desconocido) o null. No supongas que se adoptaron medidas.
- security_measures_adopted debe describir únicamente las medidas que realmente se mencionen.
- No inventes fechas de detección o resolución.
- No inventes responsables asignados ni datos del contacto de protección de datos.
- Los datos administrativos y de control del registro serán gestionados por Flask, no por el agente.
REGLAS DEL ANÁLISIS:
- El resumen debe explicar brevemente qué ocurrió y cuáles podrían ser sus consecuencias.
- Las recomendaciones deben ser acciones concretas y relacionadas con el incidente.
- informacion_faltante debe señalar los datos que se necesitan para completar o validar el reporte.
- Utiliza exclusivamente los documentos recuperados para fundamentar las recomendaciones.
- No inventes nombres de documentos, apartados ni páginas.
- No confundas los documentos normativos recuperados por RAG con los archivos adjuntos del incidente.
- Los archivos adjuntos serán gestionados por Flask y no deben ser inventados por el agente.
- La evaluación es preliminar y requiere validación humana.
- Responde de forma breve, sin razonamiento ni explicaciones fuera del JSON.
Descripción del incidente:
"""
def analizar_incidente(datos):
    inicio = time.perf_counter()
    descripcion = str(datos.get("descripcion_evento") or datos.get("descripcion") or "").strip()
    print("\n[ANALISIS] Inicio", flush=True)
    print(f"[ANALISIS] Modelo: {MODEL}", flush=True)
    print(f"[ANALISIS] Descripción: {len(descripcion)} caracteres", flush=True)
    if not descripcion:
        raise ValueError("La descripción del incidente está vacía.")
    fuentes = []
    t_rag = time.perf_counter()
    try:
        print("[RAG] Iniciando búsqueda de conocimiento...", flush=True)
        rag_service = obtener_rag_service()
        fuentes = rag_service.buscar_conocimiento(descripcion=descripcion, top_k=5)
        print(f"[RAG] Búsqueda completada en {time.perf_counter()-t_rag:.3f}s", flush=True)
        bloques = []
        for numero, fuente in enumerate(fuentes, start=1):
            documento = fuente.get("source", "Fuente no especificada")
            pagina = fuente.get("page")
            texto = fuente.get("text", "")
            puntuacion = float(fuente.get("score", 0.0))
            bloques.append(f"[Fuente {numero}]\nDocumento: {documento}\nPágina: {pagina if pagina is not None else 'No disponible'}\nPuntuación de similitud: {puntuacion:.3f}\nContenido:\n{texto}")
        contexto = "\n\n".join(bloques)
        if not contexto:
            contexto = "No se encontraron fuentes documentales. No inventes referencias normativas."
        print(f"[RAG] Fuentes recuperadas: {len(fuentes)}", flush=True)
        print(f"[RAG] Caracteres de contexto: {len(contexto)}", flush=True)
    except Exception as error:
        print(f"[RAG] Error después de {time.perf_counter()-t_rag:.3f}s: {error}", flush=True)
        fuentes = []
        contexto = "No se pudo recuperar documentación. No inventes referencias normativas ni afirmes que una norma respalda una recomendación."
    prompt = PROMPT + descripcion[:1000] + "\n\nContexto documental recuperado:\n" + contexto[:5000] + "\n\nResponde brevemente en el JSON solicitado."
    print(f"[ANALISIS] Prompt preparado: {len(prompt)} caracteres", flush=True)
    t_ollama = time.perf_counter()
    try:
        print("[ANALISIS] Enviando solicitud a Ollama...", flush=True)
        respuesta = requests.post(OLLAMA_URL, json={"model": MODEL, "prompt": prompt, "stream": False, "think": False, "format": "json","options": {"temperature": 0, "num_predict": 400, "num_ctx": 4096, "num_thread": 4}}, timeout=(3, 20))
        respuesta.raise_for_status()
        cuerpo = respuesta.json()
        contenido = str(cuerpo.get("response", "")).strip()
        print(f"[OLLAMA] Tiempo: {time.perf_counter()-t_ollama:.3f}s; tokens: {cuerpo.get('eval_count')}; fin: {cuerpo.get('done_reason')}", flush=True)
        try:
            resultado = json.loads(contenido)
        except json.JSONDecodeError:
            print("[ANALISIS] Respuesta JSON inválida.", flush=True)
            resultado = {"resumen": contenido or "Ollama no devolvió contenido válido.", "clasificacion": "Evaluación preliminar; requiere revisión humana.", "pii": [], "informacion_faltante": ["Validar los hechos y el alcance del incidente."], "acciones": ["Revisar el incidente y confirmar las medidas necesarias."], "validacion_humana": True}
        if not isinstance(resultado, dict):
            resultado = {"resumen": str(resultado), "clasificacion": "Evaluación preliminar; requiere revisión humana.", "pii": [], "informacion_faltante": ["Validar los hechos y el alcance del incidente."], "acciones": ["Revisar el resultado manualmente."], "validacion_humana": True}
        resultado.setdefault("resumen", "Sin resumen disponible.")
        resultado.setdefault("clasificacion", "Evaluación preliminar; requiere revisión humana.")
        resultado.setdefault("pii", [])
        resultado.setdefault("informacion_faltante", [])
        resultado.setdefault("acciones", [])
        resultado["validacion_humana"] = True
        resultado["modo"] = "ollama_con_rag"
        resultado["fuentes"] = [{"documento": fuente.get("source", "Fuente no especificada"), "pagina": fuente.get("page"), "relevancia": round(float(fuente.get("score", 0.0)), 4), "evidencia": fuente.get("text", "")} for fuente in fuentes]
        print(f"[ANALISIS] Resultado listo. Fuentes: {len(resultado['fuentes'])}", flush=True)
        print(f"[ANALISIS] Tiempo total: {time.perf_counter()-inicio:.3f}s", flush=True)
        return resultado
    except requests.exceptions.Timeout:
        print(f"[OLLAMA] Timeout después de {time.perf_counter()-t_ollama:.3f}s", flush=True)
        print(f"[ANALISIS] Tiempo total hasta el error: {time.perf_counter()-inicio:.3f}s", flush=True)
        raise
    except requests.exceptions.RequestException as error:
        print(f"[OLLAMA] Error de conexión: {error}", flush=True)
        print(f"[ANALISIS] Tiempo total hasta el error: {time.perf_counter()-inicio:.3f}s", flush=True)
        raise
