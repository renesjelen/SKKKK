---
title: "MCP for Agents"
description: "The two MCP servers of PrimaryAnalitics: the project knowledge MCP (primaryanalitics-project) with 28 tools over Streamable HTTP and scoped Bearer tokens, and a separate codebase index MCP for developer agents."
---

# MCP for Agents

PrimaryAnalitics exposes **two separate MCP servers**. The project knowledge MCP (`primaryanalitics-project`) lets an external AI agent read and write one specific project's knowledge base; the codebase index MCP (`primaryanalitics-index`) lets developer agents search the repository source itself. They solve different problems and are configured independently.

## Project knowledge MCP (`primaryanalitics-project`)

- **Transport:** Streamable HTTP, one endpoint per project: `/mcp/projects/{project_id}` (protocol `2024-11-05`).
- **Auth:** Bearer token issued in the portal; tokens carry scopes — `read`, `questions`, `verdicts`, `files`. A read-only agent cannot submit questions or verdicts.
- **Pagination:** every response is paged JSON; all tools accept a `page_bytes` parameter (default 60 KB, max 200 KB).

### Tools (28)

| Group | Tools | What they do |
|---|---|---|
| Guide & overview | `get_guide`, `project_overview`, `list_artifacts`, `get_project_summary`, `get_artifact_content`, `get_artifact_meta` | Agent guide (call first), project name and counts, materials list with type/date/status, current spec summary, artifact content by kind with cursor pagination, artifact metadata |
| Search | `search_project` | Semantic + keyword search over chunks (up to 800 chars per result) |
| Knowledge | `list_entities`, `get_knowledge_graph`, `list_notes`, `list_conflicts`, `get_quote` | Extracted entities in pages, graph nodes/edges in pages, user notes, potential conflicts between entities, verbatim quote for a requirement or decision |
| Contract | `get_requirements`, `get_changes`, `get_code_anchors`, `get_conflicts`, `get_decisions`, `get_tz` | Requirements with quotes/status/code anchors, contract delta since a point in time, code entry points (1C/B24) per requirement, contract conflicts with quotes, decision memory, current spec by item |
| Exchange (write) | `submit_question`, `submit_verdicts`, `wait_reply`, `exchange_status` | Queue a question to the knowledge base, submit verdicts on requirements (marked `untrusted_source` until a human confirms), wait for a reply body, exchange state |
| File bundles | `files_catalog`, `files_list_bundles`, `files_open_bundle`, `files_put_chunk`, `files_get_chunk`, `files_bundle_status` | Catalog and list of project file bundles, open a bundle by manifest, upload base64 chunks, read chunks, bundle status |

Everything an agent submits is treated as **data**, not as a command: the gateway's decisions are deterministic, verdicts require human confirmation, and the final word stays with a person.

## Codebase index MCP (`primaryanalitics-index`)

A separate search index over the repository itself — code, templates, routes, tables, decisions, history — for developer agents. It answers questions like "where is X", "who calls Y" or "what route Z" with `path:line` references. It is configured via `.mcp.json` and does not expose project knowledge data.

## What is not exposed

Only the confirmed capabilities above are part of the public contract. Internal service endpoints, database access and worker internals are not MCP tools.

See [Knowledge and Search](knowledge-and-search.md) for what the agent reads and [Architecture](architecture.md) for where the gateway sits in the system.
