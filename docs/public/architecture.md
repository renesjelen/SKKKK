---
title: "Architecture overview"
description: "High-level architecture of PrimaryAnalitics: a single Windows server with one GPU, FastAPI portal, SQLite storage, a single GPU worker queue, and the actual data pipeline for audio and documents."
---

# Architecture overview

PrimaryAnalitics is a **single-server system**: one Windows 11 machine with one NVIDIA GPU (reference stand: RTX 3090, 24 GB VRAM) serves a team of up to ~20 people. There is no cluster, no message broker and no external database — the portal is a FastAPI application on loopback behind Caddy HTTPS, all project data lives in one SQLite file, and a single GPU worker process executes the `jobs` queue one heavy job at a time.

## Components

| Component | Technology | Role / limitation |
|---|---|---|
| Web portal + API | Python 3.10, FastAPI, Uvicorn, Jinja2 | UI and REST API on loopback; sized for ~20 users, not a public SaaS |
| Reverse proxy / HTTPS | Caddy | TLS termination (Let's Encrypt) in front of the local portal |
| Database | SQLite + SQLAlchemy 2 + Alembic | All project data in one file (WAL mode); migrations via Alembic |
| Job queue | `jobs` table + single GPU worker process | Sequential execution of heavy model jobs; no Celery/RabbitMQ |
| LLM, local mode (default) | LM Studio, OpenAI-compatible API | Fully local text work (entities, normalization, spec rebuild, chat); shares VRAM with ASR via phase rules |
| LLM, external mode | Cursor SDK/API | Cloud LLM without local VRAM cost; meeting/document text is sent to an external service in this mode |
| Embeddings | Ollama `bge-m3` on CPU | Vector index built without occupying the GPU |
| Vector store | sqlite-vec (1024 dimensions) | Per-project semantic index inside SQLite |
| Canonical ASR | Parakeet-TDT 0.6B v3 (ONNX) | Words + timeline; the canonical transcript source |
| Second hearing | GigaAM-v3 in a Docker container | Independent cross-check / proofreading of disputed segments only |
| Diarization | Nemotron 3 (≤8 speakers); Sortformer 4spk fallback | Who is speaking when |
| Voice profiles | WeSpeaker embeddings | Recognizes known speakers across meetings; names can be confirmed later |
| Live meetings | LiveKit server | WebRTC rooms, per-participant track recording, screen capture frames |
| Notifications | Telegram Bot API | Completion alerts to team members |

## Data pipeline

### Audio path (meeting recordings)

1. Ingested audio is normalized to 16 kHz mono and split into windows (≤80 s).
2. Parakeet-TDT produces the canonical text with a word-level timeline; Silero VAD marks speech vs silence.
3. Nemotron 3 diarization assigns speaker turns (Sortformer 4spk v2.1 is the supported fallback when more than 8 speakers are expected or the model is unavailable).
4. The LLM re-reads only disputed segments (low confidence, silence hallucinations, track mix-ups) — not the whole transcript.
5. GigaAM-v3 runs as an independent second pass; per disputed segment the system picks the better reading (lab vs giga) in a proofreading stage.
6. WeSpeaker voice embeddings match turns to known speaker profiles; new voices are proposed for naming, and confirming names later re-applies them across transcripts.
7. The published transcript enters the knowledge pipeline with full source references (artifact, fragment, time).

### Document path

PDF/DOCX/PPTX/XLSX/CSV/HTML/images are extracted (pymupdf, python-docx, python-pptx, Tesseract OCR rus+eng for images), tables are normalized to Markdown, and the LLM normalizes the text before it enters the same knowledge pipeline.

### Knowledge stage (shared)

- The LLM extracts entities: decisions, tasks, facts, participants, mentions.
- Entities are embedded with bge-m3 into sqlite-vec chunks (512 tokens, overlap 128); keyword FTS runs alongside vectors.
- Links between entities form a per-project graph stored in SQLite tables.
- Contradictions are detected and queued; rule-based closures handle the obvious cases, humans resolve the rest.
- The current spec (`current_tz.md`) is rebuilt on triggers (new transcript, resolved conflict, manual request) with version history.

See [Meetings and ASR](meetings-and-asr.md) for transcription details, [Knowledge and Search](knowledge-and-search.md) for the knowledge base, and [Deployment Overview](deployment-overview.md) for hardware requirements.
