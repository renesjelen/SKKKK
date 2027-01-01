# SKKKK (PrimaryAnalitics) — self-hosted project knowledge base and team memory

> [!NOTE]
> **Engineering case study (Russian):** [SKKKK: local project memory, meeting transcription and MCP](https://patola.ru/journal/skkkk-local-project-memory). Architecture, ASR on RTX 3090, hybrid RAG and deployment experience.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE) [![GitHub tag](https://img.shields.io/github/v/tag/renesjelen/SKKKK)](https://github.com/renesjelen/SKKKK/tags)

**Languages / Языки:** [Русский](README.md) · [English](README.en.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [简体中文](README.zh-CN.md)

SKKKK (PrimaryAnalitics) is a self-hosted project knowledge base for small internal teams. It combines private, project-scoped RAG, local meeting transcription and access for external AI agents. It turns recordings, live meetings and documents into speaker-labelled transcripts, decisions, tasks, contradictions, versioned specifications and chat answers with links to source material. Project storage and model inference stay on the owner’s machine in LM Studio mode.

- **Meeting transcription and speaker diarization:** Parakeet-TDT + GigaAM cross-checks, Nemotron 3 diarization and WeSpeaker voice profiles.
- **Hybrid RAG:** bge-m3 semantic embeddings, sqlite-vec, SQLite FTS and a project knowledge graph.
- **Model Context Protocol (MCP):** scoped access to project knowledge through 28 tools, plus a separate developer code index.
- **Reference deployment:** Windows 11, one NVIDIA RTX 3090 (24 GB VRAM), designed for a small team of about 20 people. This is a reference setup, not a measured capacity limit.

[Windows quickstart](#getting-started) · [Capabilities](#what-it-does) · [Hybrid RAG](#how-information-flows) · [MCP quick example](#connecting-external-ai-agents-over-mcp) · [FAQ](#frequently-asked-questions)

The Russian README ([README.md](README.md)) is the primary document. This English version covers the capabilities, architecture, access, installation, and documentation.

[Public documentation site](https://renesjelen.github.io/SKKKK/) · [Documentation source](docs/public/index.md) · [Installation (Russian)](INSTALL.md) · [MCP tools](docs/public/mcp.md) · [Patola project-memory overview](https://patola.ru/ai-projects) · [Engineering case study (Russian)](https://patola.ru/journal/skkkk-local-project-memory)

[Contributing](CONTRIBUTING.md) · [Security policy](SECURITY.md) · [LLM-oriented documentation index (`llms.txt`)](llms.txt)

## SKKKK and Patola

PrimaryAnalitics (SKKKK) is an MIT-licensed project-memory system. [Patola](https://patola.ru/) is a separate self-hosted workplace platform for remote desktop access, file exchange and team communication. The [project-memory overview](https://patola.ru/ai-projects) explains the relationship. This repository's MIT license covers SKKKK.

## When to use a self-hosted project knowledge base

| Scenario | How SKKKK can help |
|---|---|
| Recover a meeting decision | Find a transcript fragment, its timestamp and a confirmed speaker name; open the source recording for verification. |
| Explain a changed requirement | Review decisions, versions of the current specification and contradictory statements queued for human review. |
| Ask a question across project documents | Use lexical and semantic search within the selected project, then inspect the linked source material. |
| Connect an AI agent to project memory | Issue a scoped MCP token instead of unrestricted database access. |

The project has an engineering and deployment history described in the [case study (Russian)](https://patola.ru/journal/skkkk-local-project-memory). This public repository is a source distribution with deployment instructions; it is not a ready-made installation with model weights, an independently certified enterprise service or an SLA commitment.

## How the portal works — 60 seconds

A procedural infographic explains the pipeline from recordings and documents to a traceable knowledge base, including dual ASR, named speakers, decisions, tasks, contradictions and source-linked chat. It is an illustration, not a live product screenshot. In the illustrated local LM Studio mode, the heavy models share a single 24 GB GPU; embeddings are generated on the CPU.

[![How the portal works — procedural infographic](experiments/procedural-film/primary-infographic/exports/primary-infographic-poster.jpg)](https://github.com/user-attachments/assets/ad01b12f-6eac-4583-a50c-509680d5abf5)

<a name="what-it-does"></a>

## Local meeting transcription, document processing and RAG capabilities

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

<a name="how-information-flows"></a>

## How hybrid RAG and the SQLite knowledge graph work

Semantic embeddings from `bge-m3` via Ollama on CPU are stored in SQLite with `sqlite-vec`. SQLite FTS adds lexical matches. Retrieval uses chunks, entities and the current specification within the selected project. Chat links to source material so findings can be checked; source-linked retrieval does not guarantee that the LLM's conclusions are correct. See [Knowledge and Search](docs/public/knowledge-and-search.md).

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

### Project map: where to look and when

| Task | Path | When to consult |
|---|---|---|
| Deployment | [INSTALL.md](INSTALL.md), [docs/public/deployment-overview.md](docs/public/deployment-overview.md) | Initial setup or a change of hardware/model provider |
| Architecture | [docs/public/architecture.md](docs/public/architecture.md), [app/app/](app/app/) | Understanding the pipeline and server components |
| Transcription | [asr/](asr/), [docs/public/meetings-and-asr.md](docs/public/meetings-and-asr.md) | Investigating audio, timelines and speaker assignment |
| Retrieval and knowledge | [app/app/services/](app/app/services/), [docs/public/knowledge-and-search.md](docs/public/knowledge-and-search.md) | Changes to retrieval, entities, graph, conflicts or specifications |
| AI agent integration | [app/app/mcp/](app/app/mcp/), [docs/public/mcp.md](docs/public/mcp.md) | Before MCP calls, scope selection or contract changes |
| Tests and decisions | [docs/TESTING.md](docs/TESTING.md), [docs/DECISIONS.md](docs/DECISIONS.md), [AGENTS.md](AGENTS.md) | Before changing behavior or closing a task |

### Architecture decisions and caveats

- A single server and GPU worker simplify VRAM scheduling; they do not establish large-team scalability.
- Retrieval is scoped to the selected project, with server-side access checks. An architectural description is not an independent security audit.
- Local LM Studio and external Cursor API have different data flows. Select the appropriate provider and optional integrations ([Privacy](docs/public/privacy.md)).
- Parakeet is the canonical transcript and GigaAM checks disputed segments. Speaker identity, extracted requirements and verdicts may need human confirmation.
- Architecture decisions are recorded in [docs/DECISIONS.md](docs/DECISIONS.md); do not change them silently. The [code project map](docs/PROJECT-MAP.md) is navigation for developers, not the contents of a working project's knowledge base.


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

## Connecting external AI agents over MCP

The project MCP server `primaryanalitics-project` offers 28 tools over Streamable HTTP with scoped Bearer tokens. A read-only agent can start with `get_guide`, then use `project_overview`, `search_project` and `get_artifact_content` to inspect the retrieved evidence. This illustrates the tool sequence rather than a claimed result of actual inference. Submitting questions or verdicts and using file bundles requires additional scopes; submitted verdicts are not automatically accepted as confirmed requirements.

The separate `primaryanalitics-index` server is for navigating the application source repository, not a second route into project records. See the [MCP reference, scopes and tools](docs/public/mcp.md).

## Roles and access

Login from the allowlist file `Login_up.txt`; the password determines the role. Session — JWT in a cookie.

| Role | Can |
|---|---|
| **admin** | Everything: any projects, transcription lab, spec rebuild, decisions on conflicts, requirements and agent verdicts |
| **manager** | Create projects, work in their own: uploads, speaker confirmation, summary recalculation, access grants, MCP keys |
| **user** | Upload and view in their own projects, notes, chat |

Someone else's project returns **404**; insufficient role on your own — **403**. The check is always server-side first, then the button.

<a name="getting-started"></a>

## Getting started: deploying a local RAG portal on Windows

Reference setup: Windows 11, Python 3.10, NVIDIA GPU with CUDA 12.8 (RTX 3090, 24 GB VRAM), Docker Desktop, FFmpeg, Tesseract, Ollama (`bge-m3`) and LM Studio. Cursor API is an optional alternative for LLM steps. See [deployment requirements](docs/public/deployment-overview.md).

**Cloning alone does not provide a working installation.** Model weights, virtual environments and credentials must be obtained and configured separately. Read [INSTALL.md (Russian)](INSTALL.md) before running the installer, which can install system components and change the local environment. The following sequence is for a new, dedicated Windows machine without another active instance.

```powershell
git clone https://github.com/renesjelen/SKKKK.git
cd SKKKK
.\INSTALL.bat
# Copy example files only when no existing configuration is present
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
if (-not (Test-Path Login_up.txt)) { Copy-Item Login_up.example.txt Login_up.txt }
```

Complete the manual installation steps in INSTALL.md: obtain compatible models, configure your own `.env` and access allowlist, and start Ollama and Docker Desktop. For local inference configure `LLM_PROVIDER=lmstudio` and install the LM Studio server and `lms` CLI. Then run the preflight:

```powershell
.\run_server.ps1 -SkipLoad
.\venv\Scripts\python.exe -m app.app.main check
# After a successful preflight: portal + worker + edge
.\venv\Scripts\python.exe -m app.app.main
```

In the reference configuration the API binds to `127.0.0.1:1777`. External HTTPS and network access require the configuration in [operations documentation](docs/OPERATIONS.md); do not expose a fresh deployment without setting access controls. The supplied bat launchers are designed to stop previous application instances, so do not use them on a machine that has unrelated active runs.

### First scenario: upload a document and inspect its source

On your dedicated test setup, sign in with an account allowed to create projects. Create a fictional project such as “Sample Project”. For the first run, save a supported HTML document with one line: “Decision: approve the mockup in the next meeting.” No real project content is required.

1. Upload this HTML document to the sample project and wait for processing to reach `done`.
2. Open project chat and ask: “What decision is recorded in the document?”
3. Check that the retrieved answer can be traced to the original document. If no source is available or processing has not reached `done`, inspect the queue and model configuration rather than accepting the answer as evidence.

This describes a reproducible expected path for a user's own test, not a claimed result of a specific run. See the [manager guide (Russian)](docs/HOWTO-MANAGER.md).

Point your IDE at `venv\Scripts\python.exe`; launching via the bat files / `scripts\restart.ps1` is more convenient than a bare `main.py`.

Tests: `.\venv\Scripts\python.exe -m pytest` (details in [docs/TESTING.md](docs/TESTING.md)).

## Jira — pull projects with your own key

Enabled in two steps: the server address is set **once** by the deployer, then each user pulls their own projects **with their personal token**.

1. In `.env`: `JIRA_BASE_URL=https://company.atlassian.net` (cloud) or your own Jira server address. Until it is set, there is no Jira card on the main page at all — the feature is simply off.
2. Portal main page → paste a **personal access token** in the **Jira** block (created in Jira: profile → "Personal access tokens") → **Connect Jira**. The token is encrypted, visible only to its owner, and never returned from the server.
3. Button **Projects from Jira** — select the needed projects (task count shown for each) → **Load selected**. Tasks, comments and attachments go through the same pipeline as uploaded files: media goes to transcription, everything enters project memory and chat. Updates are pulled on a schedule (`JIRA_SYNC_MINUTES`, default 30 minutes) or by button on the project page.

Permissions: connect and load — **admin** and **manager**; linking Jira to an existing portal project — **admin** only. Optional check without the portal: `venv\Scripts\python.exe scripts\jira_pull.py` (uses the shared account from `.env`: `JIRA_API_TOKEN`, plus `JIRA_EMAIL` for cloud). Details and history — [docs/JIRA-INTEGRATION-WORK-REPORT.md](docs/JIRA-INTEGRATION-WORK-REPORT.md).

## Frequently asked questions

### Can I run a private RAG system without a cloud LLM?

In `lmstudio` mode ASR, speaker diarization, embeddings, LLM inference and project storage run on the owner’s server. Installation and optional integrations can require external connections. Cursor API receives text in LLM steps; Jira and Telegram use their own network connections. Self-hosting is not the same as a fully air-gapped deployment. See [Privacy](docs/public/privacy.md).

### How does local meeting transcription identify speakers?

Parakeet-TDT 0.6B v3 produces the canonical text and timeline, while GigaAM-v3 independently checks disputed segments. Nemotron 3 handles diarization up to eight speakers in the primary model, with Sortformer as fallback. WeSpeaker helps match known voices; users can confirm names. Errors remain possible. See [Meetings and ASR](docs/public/meetings-and-asr.md).

### How is hybrid RAG different from ordinary file search?

The project-scoped retrieval combines bge-m3 semantic vectors with the SQLite FTS keyword index and related entities. A chat answer can link to a document fragment, a decision or a recording timestamp; the current specification also provides context. References support verification rather than guarantee factual accuracy. See [Knowledge and Search](docs/public/knowledge-and-search.md).

### What hardware and operating system does SKKKK require?

The reference configuration is Windows 11 with an RTX 3090 and 24 GB VRAM. A single GPU worker schedules heavy ASR and LLM work; embeddings run on CPU. There is no independent qualification of platform portability, maximum user count or enterprise throughput. See [Deployment Overview](docs/public/deployment-overview.md).

### Can my own AI agent connect over MCP?

Yes, through a project-scoped token with the required permissions. Read-only access cannot submit verdicts. Agent submissions are treated as data subject to verification, not automatic changes to confirmed requirements. See [MCP for Agents](docs/public/mcp.md).

### What is available from the GitHub repository?

MIT-licensed SKKKK source and deployment documentation; model weights, working project data, credentials and installed system components are not part of the repository. Each deployment requires its own setup and verification. See [Installation](INSTALL.md) and [License](LICENSE).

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

SKKKK’s own code is distributed under the [MIT](LICENSE) license. Third-party components and model weights have their own license terms.
