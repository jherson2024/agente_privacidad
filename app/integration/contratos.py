"""Validación de entradas y salidas de la API de servicio (sin dependencias externas).

El contrato completo está documentado en docs/CONTRATO_API.md.
"""

MAX_TEXTO = 2000
MAX_HISTORIAL = 20
OPCIONES = ("registrar_incidente", "ver_registros_similares", "descargar_plantilla_medidas",
            "ver_procedimiento_medidas", "descartar_analisis")


class ErrorValidacion(ValueError):
    def __init__(self, mensaje, campo=None):
        super().__init__(mensaje)
        self.campo = campo


def _objeto(datos):
    if not isinstance(datos, dict):
        raise ErrorValidacion("El cuerpo debe ser un objeto JSON.")
    return datos


def _texto(datos, campo, maximo=MAX_TEXTO, obligatorio=True):
    valor = datos.get(campo)
    if valor is None and not obligatorio:
        return None
    if not isinstance(valor, str) or not valor.strip():
        raise ErrorValidacion(f"'{campo}' es obligatorio y debe ser texto.", campo)
    if len(valor) > maximo:
        raise ErrorValidacion(f"'{campo}' no debe superar {maximo} caracteres.", campo)
    return valor.strip()


def _permitidos(datos, campos):
    extra = set(datos) - set(campos)
    if extra:
        raise ErrorValidacion(f"Campos no admitidos: {', '.join(sorted(extra))}.")


def _historial(datos, clave_rol, clave_contenido, roles):
    historial = datos.get("historial", [])
    if historial is None:
        return []
    if not isinstance(historial, list) or len(historial) > MAX_HISTORIAL:
        raise ErrorValidacion(f"'historial' debe ser una lista de máximo {MAX_HISTORIAL} mensajes.", "historial")
    limpio = []
    for item in historial:
        if (not isinstance(item, dict) or item.get(clave_rol) not in roles
                or not isinstance(item.get(clave_contenido), str)):
            raise ErrorValidacion(f"Cada mensaje del historial debe tener '{clave_rol}' ({'/'.join(roles)}) y '{clave_contenido}'.", "historial")
        limpio.append({clave_rol: item[clave_rol], clave_contenido: item[clave_contenido][:MAX_TEXTO]})
    return limpio


def entrada_analizar(datos):
    datos = _objeto(datos)
    _permitidos(datos, ("descripcion",))
    return {"descripcion": _texto(datos, "descripcion")}


def entrada_conversar_analisis(datos):
    datos = _objeto(datos)
    _permitidos(datos, ("mensaje", "historial"))
    return {"mensaje": _texto(datos, "mensaje"),
            "historial": _historial(datos, "rol", "contenido", ("usuario", "asistente"))}


def entrada_chat(datos):
    datos = _objeto(datos)
    _permitidos(datos, ("mensaje", "historial"))
    return {"mensaje": _texto(datos, "mensaje"),
            "historial": _historial(datos, "role", "content", ("user", "assistant"))}


def entrada_similares(datos):
    datos = _objeto(datos)
    _permitidos(datos, ("descripcion", "excluir_id", "top_k"))
    top_k = datos.get("top_k", 10)
    if isinstance(top_k, bool) or not isinstance(top_k, int) or not 1 <= top_k <= 50:
        raise ErrorValidacion("'top_k' debe ser un entero entre 1 y 50.", "top_k")
    excluir = datos.get("excluir_id")
    if excluir is not None and (isinstance(excluir, bool) or not isinstance(excluir, int)):
        raise ErrorValidacion("'excluir_id' debe ser un entero.", "excluir_id")
    return {"descripcion": _texto(datos, "descripcion", maximo=5000), "excluir_id": excluir, "top_k": top_k}


def salida_analisis(resultado):
    """Comprueba la salida del modelo antes de devolverla; lanza ValueError si no cumple."""
    if not isinstance(resultado, dict) or not resultado.get("success"):
        raise ValueError("El análisis no se completó.")
    respuesta = resultado.get("respuesta")
    if not isinstance(respuesta, str) or not respuesta.strip():
        raise ValueError("El modelo no devolvió una respuesta.")
    opciones = resultado.get("opciones") if isinstance(resultado.get("opciones"), dict) else {}
    fragmentos = resultado.get("fragmentos_recuperados") if isinstance(resultado.get("fragmentos_recuperados"), list) else []
    return {
        "respuesta": respuesta.strip(),
        "opciones": {k: opciones.get(k) is True for k in OPCIONES},
        "fragmentos_recuperados": [
            {k: f.get(k) for k in ("id", "documento", "seccion", "titulo", "tipo", "contenido", "relevancia")}
            for f in fragmentos if isinstance(f, dict)
        ],
        "modo": resultado.get("modo", "ollama_con_rag"),
        "requiere_validacion_humana": True,
    }


def salida_chat(resultado):
    if not isinstance(resultado, dict):
        raise ValueError("El chat devolvió un formato incorrecto.")
    respuesta = resultado.get("respuesta")
    if not isinstance(respuesta, str) or not respuesta.strip():
        raise ValueError("El modelo no devolvió una respuesta.")
    return {"respuesta": respuesta.strip(), "modelo": resultado.get("modelo"),
            "modo": resultado.get("modo", "ollama_chat_rag"), "requiere_validacion_humana": True}
