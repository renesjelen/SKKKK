# SKKKK (PrimaryAnalitics) — self-hosted project memory

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE) [![GitHub tag](https://img.shields.io/github/v/tag/renesjelen/SKKKK)](https://github.com/renesjelen/SKKKK/tags)

**Languages / Языки:** [Русский](README.md) · [English](README.en.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [简体中文](README.zh-CN.md)

PrimaryAnalitics is a self-hosted web portal for teams that turns the stream of project materials — meeting recordings, live meetings, documents, tables, screenshots, notes — into a **verifiable per-project knowledge base**: transcripts with named speakers, decisions and tasks, contradictions, the current spec, and chat answers that cite their sources.

It is not "just a transcriber". The file portal is the front door; the point of the system is **not losing agreements** and answering "where and who said this" in seconds.

- Runs **entirely on your own machine**: Windows 11, one GPU with 24 GB VRAM (RTX 3090 reference), team up to ~20 people.
- Data does not leave for third-party services (except the optional Cursor API as an LLM provider — in that mode LLM steps send text to an external service).
- Summaries, specifications and chat use links to source files, fragments and recording timestamps so disputed conclusions can be checked against the original materials.

The Russian README ([README.md](README.md)) is the primary document. This English version covers the capabilities, architecture, access, installation, and documentation.

[Public documentation site](https://renesjelen.github.io/SKKKK/) · [Documentation source](docs/public/index.md) · [Installation (Russian)](INSTALL.md) · [MCP tools](docs/public/mcp.md) · [Patola project-memory overview](https://patola.ru/ai-projects) · [Engineering case study (Russian)](https://patola.ru/journal/skkkk-local-project-memory)

[Contributing](CONTRIBUTING.md) · [Security policy](SECURITY.md)

## SKKKK and Patola

PrimaryAnalitics (SKKKK) is an MIT-licensed project-memory system. [Patola](https://patola.ru/) is a separate self-hosted workplace platform for remote desktop access, file exchange and team communication. The [project-memory overview](https://patola.ru/ai-projects) explains the relationship. This repository's MIT license covers SKKKK.

## How the portal works — 60 seconds

A procedural infographic explains the pipeline from recordings and documents to a traceable knowledge base, including dual ASR, named speakers, decisions, tasks, contradictions and source-linked chat. It is an illustration, not a live product screenshot. In the illustrated local LM Studio mode, the heavy models share a single 24 GB GPU; embeddings are generated on the CPU.

[![How the portal works — procedural infographic](experiments/procedural-film/primary-infographic/exports/primary-infographic-poster.jpg)](https://github.com/user-attachments/assets/ad01b12f-6eac-4583-a50c-509680d5abf5)

## What it does

| Feature | How it works |
|---|---|
| **Material ingest** | Resumable upload into a project. Originals are stored unchanged. Audio/video, PDF/DOCX/DOC/ODT/RTF, XLSX/XLS/CSV, PPTX, HTML (incl. Google Sheets exports), images. |
| **Meeting transcription ("dual hearing")** | Parakeet-TDT 0.6B v3 produces words and timeline (canonical text); GigaAM-v3 is an independent second hearing for cross-checking; Nemotron diarization (up to 8 speakers, Sortformer fallback); Silero VAD. The LLM re-reads only disputed segments. Protection against silence hallucinations and mixed-up tracks. |
| **Speakers by voice** | Voice registry (WeSpeaker): the system recognizes known people and proposes names for new ones. "Soft barrier": knowledge is built immediately, names can be assigned later — everything is re-applied automatically. |
| **Live meetings in the portal** | LiveKit video room with guest entry by token. Server-side live-audio cleaning, recording of **separate tracks** per participant and of the screen (1 fps) → per-track transcription, screen-frame description via a vision LLM. |
| **Documents and tables** | Text extraction, OCR (Tesseract) or vision-LLM for images. Tables in supported formats are normalized to unified Markdown and enter the knowledge base verbatim. |
| **Entities and knowledge graph** | The LLM extracts decisions, tasks, facts and participants; links between them form the project graph. |
| **Contradictions** | The system identifies candidate conflicting statements and resolves them by rules (newer / explicit cancellation / graph noise); humans resolve what remains disputed. |
| **Auto-review** | A local model confirms/rejects extracted requirements and conflicts (`off` / `shadow` / `live` modes); every N-th decision goes to a human for control. |
| **Final project spec (ТЗ)** | Map → merge → reduce over ready transcripts, chunks, decisions/tasks, notes and conflicts. Versions and changelog are kept. |
| **Project chat** | Hybrid search (vector + FTS) over chunks and entities plus the current spec; answers with source links. |
| **Deadlines, notes, access** | Project deadlines, manual notes and links, per-login project access grants. |
| **Jira tracker** | Read-only import: a user pulls their own Jira projects with their personal token — tasks, comments and attachments go through the same pipeline as uploads. The server address is set once via `JIRA_BASE_URL`; each token is entered by its owner and stored encrypted. |
| **MCP for external agents** | Project MCP server by key (Streamable HTTP): an external AI agent reads the project contract, asks questions, submits verdicts. Everything submitted is data; gateway decisions are deterministic; the final word belongs to a human. |
| **Code index for AI** | A separate search index over the repository itself (code, templates, routes, tables, decisions, history) for developer agents and the `/admin/map` page. |

## How information flows

```mermaid
flowchart LR
    U[Upload / meeting] --> Q[(jobs queue)]
    Q --> W[GPU worker]
    W -->|audio| ASR[Dual hearing:<br/>Parakeet + GigaAM<br/>+ diarization]
    W -->|document| DOC[Extraction / OCR /<br/>tables → MD]
    ASR --> SP[Speakers by voice]
    SP --> K[Knowledge pipeline]
    DOC --> K
    K --> E[LLM entities]
    E --> I[Index bge-m3<br/>sqlite-vec + FTS]
    I --> G[Graph and conflicts]
    G --> R[Auto-review]
    R --> TZ[Final spec]
    I --> CH[Chat with sources]
    G --> MCP[MCP for agents]
```

**Artifact statuses:** `uploaded → preprocessing → asr_running → speakers_pending → speakers_confirmed → transcript_ready → entities_extracted → indexed → graph_seeded → done` (for documents the ASR statuses are replaced by `text_extracted`).

## Architecture and processes

| Process | Role |
|---|---|
| **API + UI** (`python -m app.app.main`) | FastAPI + Jinja2. Preflight, then starts edge services (Caddy, LiveKit, voice recording, screen recording), the GPU worker and the portal on `127.0.0.1:1777`. |
| **GPU worker** (`main worker`) | The sole executor of the `jobs` queue: one heavy job at a time, protection against a second instance. |
| **Caddy** | External HTTPS (Let's Encrypt, incl. on IP) → portal on loopback. |
| **LiveKit** | Meeting media server (native install, not Docker). |
| **voice_cleaner / screen_recorder** | Hidden room bots: write raw voice tracks and the screen. Voice noise gate — DFN3 in the speaker's browser. |
| **Docker `primaryanalitics-gigaam`** | Second hearing GigaAM + voice embeddings (`:18102`). |
| **Ollama** | `bge-m3` embeddings on CPU (`:11434`). |
| **LLM** | Single adapter: LM Studio (local, Qwen/Gemma) **or** Cursor API — switched at startup. |
| **Storage** | SQLite `data/app.db` (WAL, FK), vectors in sqlite-vec, project files in `data/projects/{id}/`. |

## Repository structure

```text
app/app/                 FastAPI web application
  main.py                Entry point: all | api | worker | check
  config.py, db.py       .env configuration and SQLite connection
  routers/               HTTP routes for auth, projects, uploads, chat,
                         meetings, speakers, MCP, requirement review and map
  services/              Business logic; major groups below
  models/                SQLAlchemy project, artifact, job, knowledge,
                         meeting, voice-profile, contract and exchange models
  workers/               GPU worker, pipelines and background auto-review
  mcp/                   Project MCP protocol
  templates/, static/    Jinja2, Bootstrap and design.css
  tests/                 Portal pytest tests
asr/                     Speech recognition
  lab/                   Canonical transcription pipeline (isolated runs/)
  lab_*.py               Pipeline stages: sense, giga, reconcile, proof, voice
  docker/                GigaAM image; Whisper/T-one for rollback only
  summarize_call.py      Single-meeting summary
  tests/                 ASR unit tests
tools/
  livekit/               Meeting audio and screen recording bots
  caddy/                 HTTPS configuration
  lightrag/              Documentation graph (Docker)
  projindex_mcp.py       Code index MCP server for developer agents
  tesseract/tessdata/    OCR language data
scripts/                 Start/stop, environment setup, service setup, backup,
                         project indexing, QA and quality evaluation
docs/                    Plans, map, decisions, stages and prompts
experiments/             Research outside the production path
```

### Main service groups (`app/app/services/`)

| Group | Example modules | Responsibility |
|---|---|---|
| Pipelines | `pipeline_lab`, `pipeline_knowledge`, `pipeline_documents`, `pipeline_meeting` | Orchestrate artifact processing from upload to `done` |
| Meetings | `meetings`, `meeting_recordings`, `meeting_merge`, `meeting_frames`, `meeting_checks`, `meeting_track_repair` | Rooms, tokens, track recording, assembly, screen frames, integrity checks |
| Speakers | `speaker_profiles`, `artifact_audio`, `user_identity` | Voice registry, confirmation and transcript labels |
| Documents | `docx_extract`, `xlsx_extract`, `pptx_extract`, `html_extract`, `image_extract`, `office_convert` | Text and table extraction |
| Knowledge | `entities`, `chunking`, `indexing`, `chunk_fts`, `graph`, `conflict_rules`, `auto_review` | Entities, search index, graph, conflicts, review |
| Outputs | `tz`, `chat`, `summarize_document`, `artifact_reports` | Current spec, chat, summaries and HTML reports |
| External agent | `agent_gateway`, `agent_inbox`, `agent_verdicts`, `contract`, `project_mcp_*` | Gateway, questions, verdicts and contract |
| Infrastructure | `llm`, `gpu_phase`, `docker_runtime`, `edge_runtime`, `single_instance`, `rate_limit`, `auth` | LLM adapter, GPU scheduling, services, security |
| Code index | `project_index/` | Chunking, analysis and hybrid repository search |

## Roles and access

Login from the allowlist file `Login_up.txt`; the password determines the role. Session — JWT in a cookie.

| Role | Can |
|---|---|
| **admin** | Everything: any projects, transcription lab, spec rebuild, decisions on conflicts, requirements and agent verdicts |
| **manager** | Create projects, work in their own: uploads, speaker confirmation, summary recalculation, access grants, MCP keys |
| **user** | Upload and view in their own projects, notes, chat |

Someone else's project returns **404**; insufficient role on your own — **403**. The check is always server-side first, then the button.

## Getting started

Required: Python 3.10, Docker Desktop, FFmpeg, Ollama (`bge-m3`), LM Studio or a Cursor API key, NVIDIA GPU with CUDA 12.8.

**`git clone` alone does not start a stand** — the repository contains no model weights, `venv` or secrets. Full installation: [INSTALL.md](INSTALL.md).

With a local LLM you need an **LM Studio server** in front of the portal (`run_server.ps1` or autostart via `scripts\install_lmstudio_autostart.ps1`). The `main` server does not start LM Studio itself (it only checks port 1234 and then loads the model). Ollama and Docker are expected to be ready in advance; the GigaAM container can be started by the portal when processing audio.

```powershell
INSTALL.bat                                   # initial installation (see INSTALL.md)
# after moving the folder / a broken venv:
# powershell -ExecutionPolicy Bypass -File scripts\setup_env.ps1 -Force
copy .env.example .env                        # settings and secrets
copy Login_up.example.txt Login_up.txt        # allowed logins
.\run_server.ps1 -SkipLoad                    # only if LLM_PROVIDER=lmstudio
scripts\PrimaryAnalitics-3-Запуск-LM-Studio.bat   # or …-2-Запуск-Cursor.bat
# or:
.\venv\Scripts\python.exe -m app.app.main check   # check the stand without starting it
.\venv\Scripts\python.exe -m app.app.main         # portal + worker + edge
```

Point your IDE at `venv\Scripts\python.exe`; launching via the bat files / `scripts\restart.ps1` is more convenient than a bare `main.py`.

Tests: `.\venv\Scripts\python.exe -m pytest` (details in [docs/TESTING.md](docs/TESTING.md)).

## Jira — pull projects with your own key

Enabled in two steps: the server address is set **once** by the deployer, then each user pulls their own projects **with their personal token**.

1. In `.env`: `JIRA_BASE_URL=https://company.atlassian.net` (cloud) or your own Jira server address. Until it is set, there is no Jira card on the main page at all — the feature is simply off.
2. Portal main page → paste a **personal access token** in the **Jira** block (created in Jira: profile → "Personal access tokens") → **Connect Jira**. The token is encrypted, visible only to its owner, and never returned from the server.
3. Button **Projects from Jira** — select the needed projects (task count shown for each) → **Load selected**. Tasks, comments and attachments go through the same pipeline as uploaded files: media goes to transcription, everything enters project memory and chat. Updates are pulled on a schedule (`JIRA_SYNC_MINUTES`, default 30 minutes) or by button on the project page.

Permissions: connect and load — **admin** and **manager**; linking Jira to an existing portal project — **admin** only. Optional check without the portal: `venv\Scripts\python.exe scripts\jira_pull.py` (uses the shared account from `.env`: `JIRA_API_TOKEN`, plus `JIRA_EMAIL` for cloud). Details and history — [docs/JIRA-INTEGRATION-WORK-REPORT.md](docs/JIRA-INTEGRATION-WORK-REPORT.md).

## Documentation

| File | About |
|---|---|
| [docs/PLAN.md](docs/PLAN.md) | Single step-by-step plan and stages |
| [docs/PROJECT-MAP.md](docs/PROJECT-MAP.md) | Detailed map: catalogs, pipelines, button → API → function → table |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Fixed decisions that must not change silently |
| [docs/stages/](docs/stages/) | Stages 0–10 with readiness criteria |
| [docs/OPERATIONS.md](docs/OPERATIONS.md) | Operations: start, stop, typical problems |
| [docs/TESTING.md](docs/TESTING.md) | How and what we test |
| [docs/HOWTO-MANAGER.md](docs/HOWTO-MANAGER.md) | Short manager guide |
| [docs/prompts/](docs/prompts/) | All LLM prompts |
| [docs/plans/](docs/plans/) | Plans of individual directions (meetings, auto-review, index, diarization…) |
| [AGENTS.md](AGENTS.md) | Instructions for AI agents working with the repository |

## What is not stored in git

Secrets (`.env`, `Login_up.txt`), virtual environments, model weights, binaries (Caddy, LiveKit, FFmpeg, LibreOffice), working project data, **meeting recordings**, DB backups and evaluation results. All of this is created by installation or lives only on the working machine.

## License

Open source under the [MIT](LICENSE) license.
