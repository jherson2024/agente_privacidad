# Agente de Gestión de Incidentes y Brechas de Privacidad – UNSA

Aplicación desarrollada como parte de la implementación simulada del Sistema de Gestión de Información de Privacidad (PIMS) de la Universidad Nacional de San Agustín de Arequipa (UNSA), alineada con ISO/IEC 27701:2025. Su propósito es asistir en la consulta de documentación institucional, análisis y gestión de incidentes de privacidad, identificación de posibles brechas, seguimiento de acciones y generación de información para apoyar la toma de decisiones.

El proyecto utiliza una arquitectura basada en Python, con una aplicación backend, una interfaz web y una base de conocimiento documental mediante recuperación aumentada por generación (RAG). El agente utiliza modelos de lenguaje locales a través de Ollama para interpretar consultas y generar respuestas fundamentadas en los documentos disponibles.

## Modelo de datos

La aplicación utiliza un modelo relacional para gestionar los incidentes, sus acciones, evidencias, historial y destinatarios de notificaciones. El siguiente diagrama representa las cinco tablas principales del módulo de gestión de incidentes y sus relaciones.

![Diagrama entidad-relación de las tablas de gestión de incidentes](imagenes/er.png)

## Estructura del proyecto

La carpeta `app` contiene los componentes principales de la aplicación; `frontend` contiene la interfaz de usuario; `documentos` almacena la documentación de referencia; `fragmentos` contiene los fragmentos preparados para la recuperación RAG; `knowledge` reúne los recursos de conocimiento; `plantillas` contiene los formatos documentales del PIMS; y `scripts` incluye herramientas auxiliares. El archivo `app.py` sirve como punto de entrada del proyecto y `datos_prueba.sql` contiene datos para pruebas de la aplicación.

## Base de conocimiento

La base documental considera ISO/IEC 27701:2025, la Política de Privacidad de la UNSA y documentos adaptados para la implementación simulada del PIMS. La información recuperada permite al agente fundamentar sus respuestas y orientar al usuario durante las actividades de gestión de incidentes y privacidad.

## Consideraciones

Este proyecto tiene fines académicos y de simulación. Los procedimientos, responsabilidades y registros propuestos requieren validación institucional antes de su aplicación oficial.