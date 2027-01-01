# SKKKK (PrimaryAnalitics) – selbst gehostetes Projektgedächtnis

> [!NOTE]
> **Technischer Erfahrungsbericht (Russisch):** [SKKKK: lokales Projektgedächtnis, Transkription und MCP](https://patola.ru/journal/skkkk-local-project-memory). Architektur, ASR auf RTX 3090, hybrides RAG und Erfahrungen bei der Einführung.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE) [![GitHub tag](https://img.shields.io/github/v/tag/renesjelen/SKKKK)](https://github.com/renesjelen/SKKKK/tags)

**Languages / Языки:** [Русский](README.md) · [English](README.en.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [简体中文](README.zh-CN.md)

[Dokumentationswebsite (Englisch)](https://renesjelen.github.io/SKKKK/) · [Windows-Schnellstart (Englisch)](README.en.md#getting-started) · [FAQ (Englisch)](README.en.md#frequently-asked-questions)

Dies ist eine deutschsprachige Einführung. Die vollständige technische Dokumentation ist im [englischen README](README.en.md) und im [russischen Original](README.md) verfügbar.

SKKKK ist ein lokal betriebenes Webportal für kleinere Teams. Besprechungen, Audio- und Videoaufnahmen, Dokumente, Tabellen, Bildschirmaufnahmen und Notizen werden in einer projektspezifischen Wissensbasis zusammengeführt. So lassen sich Entscheidungen, Aufgaben, geänderte Anforderungen und ihre Quellen auch nach mehreren Monaten nachvollziehen.

Das Referenzsystem läuft auf einem Windows-11-Rechner mit einer NVIDIA RTX 3090 (24 GB VRAM) und ist für Teams mit bis zu etwa 20 Personen ausgelegt. Der lokale Betrieb ist ein Architekturmerkmal, keine pauschale Garantie für fehlerfreie Modellantworten oder eine vollständig isolierte Installation.

## Funktionen

| Funktion | Umsetzung |
|---|---|
| Materialimport | Fortsetzbare Uploads; Originaldateien bleiben unverändert. Formate: Audio/Video, PDF, DOCX, PPTX, XLSX, CSV, HTML und weitere unterstützte Formate. |
| Besprechungsprotokolle | Parakeet-TDT 0.6B v3 bildet die maßgebliche Transkription mit Zeitmarken; GigaAM-v3 liefert eine unabhängige zweite Erkennung zur Prüfung strittiger Abschnitte. |
| Sprecherzuordnung | Nemotron 3 für bis zu acht Sprecher, Sortformer als Rückfalloption; WeSpeaker-Stimmprofile helfen, bekannte Sprecher zuzuordnen. |
| Live-Besprechungen | LiveKit-Videoräume, getrennte Aufzeichnung der Teilnehmenden und Bildschirmbilder; nachträgliche Transkription. |
| Dokumente | Textextraktion, OCR mit Tesseract oder Vision-LLM; Tabellen werden in Markdown überführt. |
| Projektwissen | Entitäten und Beziehungen in SQLite, semantische Suche mit bge-m3 und sqlite-vec sowie Volltextsuche (FTS). |
| Widersprüche und Spezifikation | Kandidaten für widersprüchliche Aussagen, automatische Prüfungen und menschliche Entscheidungen; aktueller Anforderungskatalog mit Versionshistorie. |
| Projektchat | Hybrid-RAG über Texte und Entitäten mit Quellenverweisen zu Datei, Fragment und Zeitmarke. |
| Integrationen | Schreibgeschützter Jira-Import mit persönlichem Token, optionale Telegram-Benachrichtigungen und MCP-Zugriff für KI-Agenten. |

## Architektur und Technologien

```mermaid
flowchart LR
    A[Besprechung / Dokument] --> B[Job-Warteschlange]
    B --> C[GPU-Worker: ASR / OCR / LLM]
    C --> D[SQLite: Entitäten, Graph, FTS, sqlite-vec]
    D --> E[Chat mit Quellen, Spezifikation, MCP]
```

Das Portal verwendet Python 3.10, FastAPI und Jinja2. Caddy stellt HTTPS bereit; LiveKit ist für Echtzeitgespräche zuständig. Ein GPU-Worker verarbeitet aufwendige Modellaufgaben nacheinander. GigaAM läuft im Docker-Container, Ollama erzeugt bge-m3-Embeddings auf der CPU. Modelle können über LM Studio oder alternativ über die Cursor API angesprochen werden.

## MCP für externe KI-Agenten

Der projektbezogene MCP-Server `primaryanalitics-project` stellt 28 Werkzeuge über Streamable HTTP bereit. Berechtigungen werden mit Bearer-Tokens und definierten Scopes begrenzt. Ein Agent kann Material, Anforderungen, Entscheidungen und Quellen abfragen sowie – mit entsprechender Berechtigung – Fragen und Bewertungen einreichen. Bewertungen gelten nicht automatisch als bestätigt. Der getrennte `primaryanalitics-index` dient der Suche im Quellcode, nicht in den Projektinhalten. [MCP-Dokumentation (Englisch)](docs/public/mcp.md).

## Installation und Datenschutz

Ein `git clone` allein ergibt noch keine lauffähige Installation. Benötigt werden Python 3.10, eine CUDA-fähige NVIDIA-GPU, FFmpeg, Docker Desktop, Ollama mit `bge-m3` und LM Studio oder ein Cursor-API-Schlüssel. Die erforderlichen Modellgewichte und lokalen Zugangsdaten sind nicht Teil des Git-Repositories.

```powershell
git clone https://github.com/renesjelen/SKKKK.git
cd SKKKK
.\INSTALL.bat
```

Vor Start des Portals die restlichen Schritte aus [INSTALL.md (Russisch)](INSTALL.md) durchführen. Eigene Zugangsdaten anlegen und die Referenzkonfiguration prüfen; keine echten Projektdaten in das Repository übernehmen.

Im Standardmodus `lmstudio` bleiben Modellinferenz und Projektspeicher lokal; `cursor` sendet Text für LLM-Schritte an einen externen Dienst. Optionale Jira- und Telegram-Integrationen benötigen eigene Netzwerkverbindungen. [Datenschutz](docs/public/privacy.md) und [Bereitstellung](docs/public/deployment-overview.md) (Englisch) erklären die Grenzen.

## Dokumentation und Projektstatus

- [Architektur](docs/public/architecture.md), [Spracherkennung](docs/public/meetings-and-asr.md), [Wissensbasis und Suche](docs/public/knowledge-and-search.md) (Englisch).
- [Projektseite bei Patola](https://patola.ru/ai-projects) und [technischer Erfahrungsbericht (Russisch)](https://patola.ru/journal/skkkk-local-project-memory).
- [Versionshistorie](CHANGELOG.md), [Beiträge und Fehlerberichte](CONTRIBUTING.md), [Sicherheitsmeldungen](SECURITY.md).

SKKKK ist ein eigenständiges Projekt unter der [MIT-Lizenz](LICENSE). Patola ist eine separate selbst gehostete Plattform für Fernzugriff, Dateiaustausch und Zusammenarbeit. Softwarebibliotheken und Modellgewichte haben ihre eigenen Lizenzbedingungen.
