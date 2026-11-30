# Agente de Gestión de Incidentes y Brechas de Privacidad – UNSA

Aplicación desarrollada como parte de la implementación simulada del Sistema de Gestión de Información de Privacidad (PIMS) de la Universidad Nacional de San Agustín de Arequipa (UNSA), alineada con **ISO/IEC 27701:2025**.

El proyecto integra inteligencia artificial local y recuperación aumentada por generación (RAG) para apoyar la consulta de documentación institucional, el análisis y la gestión de incidentes de privacidad, la identificación de posibles brechas y el seguimiento de acciones.

El agente utiliza **Python, Ollama y Qwen3**, permitiendo procesar consultas mediante un modelo de lenguaje ejecutado localmente. La aplicación se encuentra disponible en el entorno local a través de `http://localhost:5000`.

---

## Arquitectura del sistema

\<table>
\<tr>
\<td width="55%" valign="middle">

La solución presenta una arquitectura integrada por una interfaz web, un backend desarrollado en Python, un modelo de lenguaje local y un mecanismo de recuperación documental RAG.

El backend coordina las solicitudes del usuario, consulta la base de conocimiento y utiliza Ollama para generar respuestas contextualizadas a partir de la documentación disponible.

\</td>
\<td width="45%" align="center" valign="middle">
\<img src="imagenes/arquitectura_sistema.png" alt="Arquitectura del sistema" width="100%">
\</td>
\</tr>
\</table>

---

## Interfaz del agente

\<table>
\<tr>
\<td width="45%" align="center" valign="middle">
\<img src="imagenes/interfaz.png" alt="Interfaz del agente" width="100%">
\</td>
\<td width="55%" valign="middle">

La interfaz web constituye el punto de interacción entre el usuario y el agente inteligente.

Permite registrar incidentes, realizar consultas en lenguaje natural, analizar situaciones relacionadas con la privacidad y visualizar información para facilitar el seguimiento de los incidentes registrados.

Su diseño reúne las funcionalidades principales de gestión en un entorno centralizado.

\</td> \</tr> \</table>

---

## Modelo de datos

\<table>
\<tr>
\<td width="55%" valign="middle">

El sistema utiliza un modelo de datos relacional compuesto por cinco tablas principales para la gestión de incidentes.

Estas estructuras permiten organizar la información de los incidentes, las acciones realizadas, los archivos adjuntos, el historial de eventos y los destinatarios de notificaciones.

El modelo establece las relaciones necesarias para mantener la trazabilidad de la información registrada.

\</td>
\<td width="45%" align="center" valign="middle">
\<img src="imagenes/er.png" alt="Diagrama entidad-relación" width="100%">
\</td>
\</tr>
\</table>

---

## Tecnologías utilizadas

- **Python:** desarrollo de la aplicación.
- **Ollama:** ejecución local del modelo de lenguaje.
- **Qwen3:** modelo de lenguaje utilizado por el agente.
- **RAG:** recuperación de información documental.
- **HTML, CSS y JavaScript:** interfaz web.
- **SQL:** gestión de datos relacionales.

## Base de conocimiento

La base documental considera las siguientes fuentes:

- ISO/IEC 27701:2025.
- Política de Privacidad de la UNSA.
- Documentos y plantillas adaptados para la implementación simulada del PIMS.

La información documental se organiza en fragmentos para facilitar su recuperación mediante RAG y proporcionar contexto al modelo de lenguaje durante la generación de respuestas.

## Ejecución

La aplicación se ejecuta en un entorno local mediante el servidor de Python.

**Dirección de acceso:**

`http://localhost:5000`

## Consideraciones

Este proyecto tiene fines académicos y de simulación. Los procedimientos, responsabilidades y registros propuestos requieren validación institucional antes de su aplicación oficial.
