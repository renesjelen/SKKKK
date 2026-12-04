---
title: "Knowledge and Search"
description: "How PrimaryAnalitics builds a per-project knowledge base: LLM-extracted entities, a SQLite link graph, sqlite-vec semantic index with bge-m3 embeddings, contradiction detection, and chat answers that cite their sources."
---

# Knowledge and Search

Each project gets its own **knowledge base**: the LLM extracts decisions, tasks, facts, participants and mentions from transcripts and documents; links between them form a per-project graph stored in SQLite tables; text is embedded with bge-m3 (Ollama on CPU) into sqlite-vec chunks for semantic search. Search is scoped to one project only, and chat answers cite their sources — artifact, fragment, moment of recording.

## What the knowledge base contains

| Element | Storage | Role / limitation |
|---|---|---|
| Entities (decision, task, fact, participant, mention) | SQLite tables | LLM-extracted; each points to its source artifact and time |
| Link graph | SQLite tables | Per-project relations between entities; not a global cross-project graph |
| Semantic index | sqlite-vec, 1024 dimensions | bge-m3 embeddings via Ollama on CPU; chunks of 512 tokens with overlap 128 |
| Keyword index | FTS in SQLite | Runs alongside vectors for hybrid search |
| Contradictions | SQLite tables | Detected conflicts; rule-based closures plus a manual queue |

## Search and chat

Search is **per-project only** — one project's knowledge never leaks into another. The chat combines vector + keyword (FTS) retrieval over chunks and entities with the current spec, then answers with links to sources so every claim can be checked against the original fragment.

## Contradictions

The system finds conflicting statements and closes the obvious ones by rules (newer statement wins, explicit cancellation, graph noise). What remains ambiguous is queued for a human decision. This keeps the knowledge base honest instead of silently picking one side.

## Current spec rebuild

The project's current specification (`current_tz.md`) is rebuilt on triggers — a new transcript, a resolved conflict, or a manual request — using a map → merge → reduce pass over ready transcripts, chunks, decisions/tasks, notes and conflicts. Versions and a changelog are kept, so the spec history is auditable.

See [Architecture](architecture.md) for where this stage sits in the pipeline and [MCP for Agents](mcp.md) for how external agents read this knowledge base.
