# Promotion drafts — PrimaryAnalitics (DRAFTS ONLY)

Черновики строк и анонсов для **ручного** ревью владельцем. Ничего не отправлялось: ни PR в каталоги, ни посты в Reddit/Hacker News. Все утверждения соответствуют текущему коду; режим Cursor упоминается честно (не «полностью офлайн»).

Общие правила перед отправкой любого черновика:
- Лицензия: MIT (файл `LICENSE`) — формулировки «open source» можно использовать.
- Версия первого релиза: **v1.0.0** — можно указывать в анонсах.
- Ссылка на сайт — только после одобренного деплоя GitHub Pages (https://renesjelen.github.io/SKKKK/).

## 1. Awesome-каталоги (строки для PR)

### awesome-mcp-servers

> **PrimaryAnalitics Project MCP** (`primaryanalitics-project`) — self-hosted project knowledge base for small teams: an external AI agent reads a project's transcripts, entities, contract requirements and current spec through 28 MCP tools over Streamable HTTP with scoped Bearer tokens, submits questions and verdicts (human-confirmed), and exchanges file bundles. Runs on one Windows machine with a single GPU; dual-hearing ASR (Parakeet-TDT + GigaAM) feeds the knowledge base. Repo: renesjelen/SKKKK.

### awesome-selfhosted

> **PrimaryAnalitics** — self-hosted project memory for teams up to ~20 people on one Windows machine with a single GPU: meeting transcription with dual ASR hearing, per-project knowledge base (entities, graph, semantic search), current spec rebuild, chat with source citations, and MCP servers for external AI agents. Local LLM via LM Studio by default; optional Cursor API mode. Repo: renesjelen/SKKKK.

### Awesome-LLM

> **PrimaryAnalitics** — local-first project memory pipeline: Parakeet-TDT + GigaAM dual-hearing transcription, Nemotron 3 diarization with Sortformer fallback, WeSpeaker voice profiles, bge-m3 embeddings (Ollama on CPU) in sqlite-vec, and LLM-driven entity extraction / spec rebuild served by LM Studio (default) or the Cursor API. Single GPU (24 GB VRAM reference), SQLite storage, MCP access for agents. Repo: renesjelen/SKKKK.

## 2. Reddit

### r/LocalLLaMA — черновик поста

**Title:** Self-hosted project memory on one RTX 3090: dual-ASR transcription (Parakeet-TDT + GigaAM), local LLM knowledge base, MCP for agents

**Body (draft):**
We built PrimaryAnalitics to stop losing agreements in meeting-heavy projects. It runs on a single Windows box with one GPU (24 GB VRAM reference) and serves ~20 people:

- Transcription is "dual hearing": Parakeet-TDT 0.6B v3 produces the canonical text/timeline, GigaAM-v3 (Docker) independently re-reads disputed segments; Nemotron 3 does diarization (≤8 speakers) with a Sortformer fallback; WeSpeaker embeddings recognize voices across meetings.
- The LLM extracts decisions/tasks/facts into a per-project knowledge base: SQLite graph + bge-m3 embeddings in sqlite-vec (Ollama on CPU, so the GPU stays free), contradiction queue, and an auto-rebuilt current spec with version history. Chat answers cite sources (artifact, fragment, time).
- LLM mode is configurable: LM Studio locally by default (fully local inference) or Cursor API if you don't want to pay VRAM for a 27B-class model — in that mode text goes to an external service, so it's not fully offline.
- External AI agents connect through a project MCP server (28 tools, Streamable HTTP, scoped tokens); there's also a separate codebase-index MCP for dev agents.

Repo: https://github.com/renesjelen/SKKKK — MIT licensed, feedback on architecture welcome.

### r/selfhosted — черновик поста

**Title:** PrimaryAnalitics — self-hosted project memory (meetings → transcripts → knowledge base) on one Windows machine + 1 GPU

**Body (draft):**
For teams that live on meetings and documents: upload recordings/docs, get named-speaker transcripts, decisions/tasks, contradictions, a current spec, and chat with source citations. Single server, SQLite storage, no SaaS in the reference setup. Live meetings run on LiveKit with per-participant track recording. Jira import by personal token, Telegram notifications. Docs site: https://renesjelen.github.io/SKKKK/ (after deploy). Repo: https://github.com/renesjelen/SKKKK.

### r/mcp — черновик поста

**Title:** Project knowledge MCP server: 28 tools so an external agent can read a project's contract, ask questions and submit human-confirmed verdicts

**Body (draft):**
PrimaryAnalitics exposes its per-project knowledge base over MCP (`primaryanalitics-project`): Streamable HTTP endpoint per project, Bearer tokens with scopes (read / questions / verdicts / files), paged JSON responses. The agent can read requirements with quotes and code anchors, search chunks semantically, walk the entity graph, submit questions and verdicts — everything it sends is data, gateway decisions are deterministic, and a human has the final word. There's also a separate codebase-index MCP for dev agents. Repo: https://github.com/renesjelen/SKKKK.

## 3. Hacker News — черновик Show HN

**Title:** Show HN: PrimaryAnalitics – self-hosted project memory (dual-ASR meetings → knowledge base, MCP for agents)

**Body (draft):**
PrimaryAnalitics turns meeting recordings and documents into a verifiable per-project knowledge base on one Windows machine with a single GPU. Dual-hearing transcription (Parakeet-TDT canonical + GigaAM cross-check), Nemotron 3 diarization, WeSpeaker voice profiles; LLM-extracted entities in a SQLite graph with bge-m3/sqlite-vec search; chat answers cite sources; the current spec auto-rebuilds with version history. External AI agents work with a project through an MCP server (28 tools, scoped tokens). Default LLM mode is fully local (LM Studio); an optional Cursor API mode trades privacy for VRAM. Repo: https://github.com/renesjelen/SKKKK
