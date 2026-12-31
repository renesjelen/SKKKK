---
title: "SKKKK (PrimaryAnalitics) — self-hosted project memory"
description: "What PrimaryAnalitics is, who it is for, and which problem it solves: dual-hearing meeting transcription, a verifiable per-project knowledge base, and MCP access for external AI agents."
---

# SKKKK (PrimaryAnalitics) — self-hosted project memory

PrimaryAnalitics is a self-hosted web portal that turns the stream of project materials — meeting recordings, live meetings, documents, tables, screenshots, notes — into a **verifiable per-project knowledge base**: transcripts with named speakers, decisions and tasks, contradictions, the current spec, and chat answers that cite their sources. It runs on one Windows machine with a single GPU for teams of up to ~20 people.

It is not "just a transcriber". The file portal is the front door; the point of the system is **not losing agreements** and answering "where and who said this" in seconds, with source references to files, fragments and recording timestamps so a reader can check conclusions.

[Source repository](https://github.com/renesjelen/SKKKK) · [Russian README](https://github.com/renesjelen/SKKKK/blob/main/README.md) · [English README](https://github.com/renesjelen/SKKKK/blob/main/README.en.md) · [Deutsch](https://github.com/renesjelen/SKKKK/blob/main/README.de.md) · [Español](https://github.com/renesjelen/SKKKK/blob/main/README.es.md) · [简体中文](https://github.com/renesjelen/SKKKK/blob/main/README.zh-CN.md) · [Patola project-memory overview](https://patola.ru/ai-projects) · [Engineering case study (Russian)](https://patola.ru/journal/skkkk-local-project-memory)

## Who it is for

- Internal teams that live on meetings and documents and need persistent project memory.
- Project managers and analysts who must find decisions, tasks and their owners quickly.
- External AI agents that work with a project through the [MCP server](mcp.md) instead of reading files manually.

## How it works (short version)

1. **Ingest** — resumable upload into a project; originals are stored unchanged. Audio/video, PDF/DOCX/PPTX/XLSX/CSV/HTML, images.
2. **Transcription ("dual hearing")** — Parakeet-TDT 0.6B v3 produces the canonical text and timeline; GigaAM-v3 runs as an independent second pass for cross-checking disputed segments. Diarization: Nemotron 3 (up to 8 speakers) with a Sortformer fallback. Details: [Meetings and ASR](meetings-and-asr.md).
3. **Knowledge** — the LLM extracts decisions, tasks, facts and participants; links form a per-project graph in SQLite; semantic search uses bge-m3 embeddings (Ollama on CPU) stored in sqlite-vec. Details: [Knowledge and Search](knowledge-and-search.md).
4. **Outputs** — chat with source citations, automatic rebuild of the current spec, contradiction queue for humans, and a project MCP server for external agents.

## FAQ

### Is PrimaryAnalitics open source?

Yes. The [SKKKK repository](https://github.com/renesjelen/SKKKK) includes the [MIT license](https://github.com/renesjelen/SKKKK/blob/main/LICENSE) for its own code. Third-party software, dependencies and model weights have their own licenses.

### Does it run fully offline?

In the default **LM Studio mode** all model inference (ASR, diarization, embeddings, LLM) runs on the local machine. In the optional **Cursor mode**, LLM steps send text to an external API, so the system is not fully offline in that mode. See [Deployment Overview](deployment-overview.md).

### Which models does it use?

Parakeet-TDT 0.6B v3 (canonical ASR), GigaAM-v3 (second hearing), Nemotron 3 diarization with Sortformer 4spk fallback, WeSpeaker voice embeddings, bge-m3 via Ollama on CPU for vectors, and a local LLM served by LM Studio (the reference configuration uses a Qwen-class 27B model) or the Cursor API. See [Meetings and ASR](meetings-and-asr.md).

### Can I connect my own AI agent?

Yes. The project MCP server (`primaryanalitics-project`) exposes 28 tools over Streamable HTTP with scoped Bearer tokens; a separate codebase index MCP serves developer agents. See [MCP for Agents](mcp.md).

### Where is the data stored?

In a SQLite database and in project files on the same machine that runs the portal. The reference configuration does not use third-party SaaS storage for project data. See [Privacy](privacy.md).
