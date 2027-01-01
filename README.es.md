# SKKKK (PrimaryAnalitics): memoria de proyectos autoalojada

> [!NOTE]
> **Caso de estudio técnico (en ruso):** [SKKKK: memoria local de proyectos, transcripción y MCP](https://patola.ru/journal/skkkk-local-project-memory). Arquitectura, ASR en RTX 3090, RAG híbrido y experiencia de implementación.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE) [![GitHub tag](https://img.shields.io/github/v/tag/renesjelen/SKKKK)](https://github.com/renesjelen/SKKKK/tags)

**Languages / Языки:** [Русский](README.md) · [English](README.en.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [简体中文](README.zh-CN.md)

[Sitio de documentación (inglés)](https://renesjelen.github.io/SKKKK/) · [Inicio rápido en Windows (inglés)](README.en.md#getting-started) · [Preguntas frecuentes (inglés)](README.en.md#frequently-asked-questions)

Esta página ofrece una introducción en español. La documentación técnica completa está disponible en el [README en inglés](README.en.md) y el [original en ruso](README.md).

SKKKK es un portal web local para equipos pequeños. Convierte reuniones, grabaciones de audio y vídeo, documentos, hojas de cálculo, capturas de pantalla y notas en una base de conocimiento específica de cada proyecto. Permite recuperar decisiones, tareas, requisitos modificados y sus fuentes, incluso cuando ha pasado mucho tiempo desde la conversación original.

La configuración de referencia utiliza un equipo con Windows 11 y una NVIDIA RTX 3090 (24 GB de VRAM), para grupos de hasta unas 20 personas. El procesamiento local no garantiza por sí solo ni la exactitud de cada respuesta de los modelos ni el aislamiento total de la instalación.

## Funciones principales

| Función | Implementación |
|---|---|
| Importación de materiales | Cargas reanudables y conservación sin cambios de los archivos originales. Admite audio/vídeo, PDF, DOCX, PPTX, XLSX, CSV, HTML y otros formatos compatibles. |
| Transcripción de reuniones | Parakeet-TDT 0.6B v3 genera el texto canónico y las marcas de tiempo; GigaAM-v3 ofrece una segunda transcripción independiente para contrastar segmentos dudosos. |
| Identificación de hablantes | Diarización Nemotron 3 para hasta ocho hablantes, con Sortformer como alternativa; los perfiles de voz WeSpeaker ayudan a identificar personas conocidas. |
| Reuniones en directo | Salas LiveKit, grabaciones independientes por participante y fotogramas de la pantalla; transcripción posterior por pistas. |
| Documentos | Extracción de texto, OCR mediante Tesseract o LLM visual; tablas en Markdown. |
| Conocimiento del proyecto | Entidades y relaciones en SQLite; búsqueda semántica con bge-m3 y sqlite-vec, combinada con búsqueda de texto completo (FTS). |
| Contradicciones y especificación | Detección de posibles afirmaciones contradictorias, revisión automática y decisión humana; especificación actual con historial de versiones. |
| Chat de proyecto | RAG híbrido sobre textos y entidades, con referencias a archivos, fragmentos o marcas de tiempo. |
| Integraciones | Importación de Jira de solo lectura con token personal, notificaciones opcionales por Telegram y acceso MCP para agentes de IA. |

## Arquitectura y tecnologías

```mermaid
flowchart LR
    A[Reunion / documento] --> B[Cola de tareas]
    B --> C[Worker GPU: ASR / OCR / LLM]
    C --> D[SQLite: entidades, grafo, FTS, sqlite-vec]
    D --> E[Chat con fuentes, especificacion, MCP]
```

El portal emplea Python 3.10, FastAPI y Jinja2; Caddy proporciona HTTPS y LiveKit las salas de reuniones. Un único proceso GPU ejecuta las tareas pesadas de manera secuencial. GigaAM se ejecuta en Docker y Ollama produce los embeddings bge-m3 en CPU. LM Studio permite utilizar un LLM local, con la API de Cursor como alternativa.

## MCP para agentes externos de IA

El servidor MCP de proyecto `primaryanalitics-project` ofrece 28 herramientas mediante Streamable HTTP, con permisos delimitados por tokens Bearer y sus ámbitos. Un agente puede consultar materiales, requisitos, decisiones y fuentes; si dispone de permisos, puede enviar preguntas y valoraciones que no se consideran automáticamente confirmadas. El MCP independiente `primaryanalitics-index` sirve para buscar en el código fuente, no para acceder al contenido de los proyectos. [Documentación MCP (inglés)](docs/public/mcp.md).

## Instalación y privacidad

Clonar el repositorio no basta para tener el sistema en funcionamiento. Se requiere Python 3.10, una GPU NVIDIA con CUDA, FFmpeg, Docker Desktop, Ollama con `bge-m3` y LM Studio o una clave de la API de Cursor. Los pesos de los modelos y los datos de acceso locales no se incluyen en Git.

```powershell
git clone https://github.com/renesjelen/SKKKK.git
cd SKKKK
.\INSTALL.bat
```

Complete los pasos pendientes de [INSTALL.md (ruso)](INSTALL.md), configure sus propios datos de acceso y verifique el entorno antes de iniciar el portal. No incluya datos de proyectos reales en el repositorio.

En el modo predeterminado `lmstudio`, la inferencia de los modelos y el almacenamiento de proyectos son locales. El modo `cursor` envía texto a un servicio externo en las etapas LLM. Las integraciones opcionales de Jira y Telegram utilizan sus propias conexiones de red. Consulte [Privacidad](docs/public/privacy.md) y [Despliegue](docs/public/deployment-overview.md) (inglés).

## Documentación y estado del proyecto

- [Arquitectura](docs/public/architecture.md), [reuniones y ASR](docs/public/meetings-and-asr.md), [conocimiento y búsqueda](docs/public/knowledge-and-search.md) (inglés).
- [Página del proyecto en Patola](https://patola.ru/ai-projects) y [artículo técnico de experiencia (ruso)](https://patola.ru/journal/skkkk-local-project-memory).
- [Historial de cambios](CHANGELOG.md), [contribuciones](CONTRIBUTING.md), [política de seguridad](SECURITY.md).

SKKKK es un proyecto independiente bajo la [licencia MIT](LICENSE). Patola es otra plataforma autoalojada para acceso remoto, intercambio de archivos y comunicación de equipos. Las bibliotecas de terceros y los pesos de modelos tienen sus propias condiciones de licencia.
