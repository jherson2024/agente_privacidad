"""Adaptador de servicio del agente para su integración en PIMS.

Expone las operaciones REALES del agente (análisis, chat, búsqueda de similares y
consulta de incidentes) bajo /servicio/v1 con autenticación por token, validación
de entrada/salida, identificador de petición y errores uniformes.

El contrato definitivo del orquestador PIMS no está publicado en el kit del
06/12/2026; cuando el administrador lo entregue, la traducción se hace aquí sin
tocar la lógica de negocio ni las rutas originales (/api/*).
"""
