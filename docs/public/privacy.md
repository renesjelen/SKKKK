---
title: "Privacy"
description: "What data PrimaryAnalitics processes, how the two LLM modes differ in privacy profile, and the publication constraints applied to this public documentation site."
---

# Privacy

In the reference configuration, **project data stays on your own machine**: a SQLite database plus project files on the same server that runs the portal. There is no third-party SaaS storage for project content. The LLM mode is important: in `cursor` mode, LLM steps send text to an external API, so "fully local" applies only to the default `lmstudio` mode.

This page states what is verified by design and code; it does not promise absolute privacy beyond that.

## What data is processed

| Data | Where it lives | Notes |
|---|---|---|
| Meeting audio/video recordings | Project files on the server | Originals stored unchanged; per-track recordings for live meetings |
| Documents (PDF/DOCX/PPTX/XLSX/CSV/HTML/images) | Project files on the server | Extracted text enters the knowledge base |
| Transcripts, entities, graph, chunks | SQLite database | Per-project scope; search never crosses projects |
| Voice profiles (WeSpeaker embeddings) | SQLite database | Used to recognize speakers across meetings |
| User accounts and roles | SQLite + login allowlist | Three roles: admin, manager, user; JWT session cookie |
| Jira personal tokens | SQLite, encrypted | Each user supplies their own token; it is never returned from the server |

## LLM modes and data flow

- **`lmstudio` (default):** ASR, diarization, embeddings and all LLM text work run locally. No project text leaves the machine for model inference.
- **`cursor`:** LLM steps (entity extraction, normalization, spec rebuild, chat) send text to the Cursor API. Choose this mode only if that data flow is acceptable for your team.

## Optional integrations

The local-inference architecture does not make the entire installation air-gapped: connecting to Jira imports data from the configured Jira server, Telegram notifications use the configured bot, and client connections and installation may require network access. Enable only integrations acceptable under your data-handling policy. Protect access to voice profiles and recordings and obtain the necessary permissions before collecting them.

## Publication constraints for this site

This public documentation site is built from an explicit allowlist of pages in `docs/public/` — nothing else from the repository is copied into the documentation site. The content rules are:

- Text and examples are written manually from verified architecture facts; **the project database is not a source** of any text, name, company, identifier or statistic on this site.
- Examples use fictional values only (Sample Project, Alice Example, example.org).
- No internal IPs/domains, local user paths, keys, tokens, passwords, hashes, e-mail addresses or meeting content appear in public pages.
- Screenshots are published only after being checked for real users and data; until then a manual checklist stands in their place (see [Screenshots](screenshots.md)).

These checks cover the new public materials and the built site. They do not certify the full Git history of the repository, which is a separate audit step.

See [Deployment Overview](deployment-overview.md) for how each mode is configured.
