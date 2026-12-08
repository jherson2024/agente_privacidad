"""Autenticación servicio-a-servicio por token Bearer.

- El token se inyecta por la variable SERVICE_API_TOKEN (nunca en el código).
- Si no está configurado, la API de servicio responde 503 (cerrada por defecto).
- La comparación se hace en tiempo constante.
"""
import hmac
from functools import wraps
from app import config
from app.integration.respuestas import error


def requiere_token(vista):
    @wraps(vista)
    def envoltura(*args, **kwargs):
        from flask import request
        esperado = config.token_servicio()
        if not esperado:
            return error("SERVICIO_NO_CONFIGURADO", "La API de servicio no tiene token configurado.", 503)
        cabecera = request.headers.get("Authorization", "")
        tipo, _, recibido = cabecera.partition(" ")
        if tipo.lower() != "bearer" or not recibido:
            return error("NO_AUTENTICADO", "Falta la cabecera Authorization: Bearer <token>.", 401)
        if not hmac.compare_digest(recibido.strip().encode(), esperado.encode()):
            return error("TOKEN_INVALIDO", "El token de servicio no es válido.", 403)
        return vista(*args, **kwargs)
    return envoltura
