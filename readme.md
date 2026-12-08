# Agente de Gestión de Incidentes y Brechas de Privacidad – UNSA
Aplicación desarrollada como parte de la implementación simulada del Sistema de Gestión de Información de Privacidad (PIMS) de la Universidad Nacional de San Agustín de Arequipa (UNSA), alineada con ISO/IEC 27701:2025. Su propósito es asistir en la consulta de documentación institucional, el análisis y gestión de incidentes de privacidad, la identificación de posibles brechas, el seguimiento de acciones y la generación de información para apoyar la toma de decisiones.

## Arquitectura del sistema
La aplicación está organizada mediante una arquitectura que integra el backend desarrollado en Python, la interfaz web, el sistema de recuperación documental RAG y los modelos de lenguaje locales gestionados mediante Ollama.

![Diagrama de arquitectura del sistema](imagenes/diagrama.png)

## Interfaz de usuario
La aplicación cuenta con una interfaz web que permite interactuar con el agente, consultar documentación institucional y gestionar información relacionada con incidentes y brechas de privacidad.

![Interfaz de usuario de la aplicación](imagenes/interfaz.png)

## Modelo de datos
La aplicación utiliza un modelo relacional para gestionar los incidentes, sus acciones, evidencias, historial y destinatarios de notificaciones. El siguiente diagrama entidad-relación representa las cinco tablas principales del módulo de gestión de incidentes y sus relaciones.

![Diagrama entidad-relación de las tablas de gestión de incidentes](imagenes/er.png)

## Ejecución de la aplicación
Para iniciar la aplicación, ejecutar el siguiente comando desde el directorio raíz del proyecto:
```bash
python app.py
```
## Integración con PIMS
El agente está preparado para su validación como servicio independiente dentro de la plataforma PIMS. Aún no está desplegado ni conectado.
- API de servicio `/servicio/v1` con token, y salud en `/health` y `/ready`: [docs/CONTRATO_API.md](docs/CONTRATO_API.md)
- Docker, migraciones PostgreSQL, pruebas y CI: [docs/INTEGRACION_PIMS.md](docs/INTEGRACION_PIMS.md)
- Ficha de entrega: [FICHA_ENTREGA.md](FICHA_ENTREGA.md)

## Base de conocimiento
La base documental considera ISO/IEC 27701:2025, la Política de Privacidad de la UNSA y documentos adaptados para la implementación simulada del PIMS. La información recuperada permite al agente fundamentar sus respuestas y orientar al usuario durante las actividades de gestión de incidentes y privacidad.

## Consideraciones
Este proyecto tiene fines académicos y de simulación. Los procedimientos, responsabilidades y registros propuestos requieren validación institucional antes de su aplicación oficial.