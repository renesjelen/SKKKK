# GitHub SEO checklist — PrimaryAnalitics (renesjelen/SKKKK)

Черновики для ручного применения владельцем репозитория. **Ничего из этого не отправлялось**: About, Topics и Releases меняются только после отдельного одобрения. Все тексты соответствуют текущему коду и решениям; неподтверждённые характеристики не добавлялись.

## 1. Description (About) — черновик, ≤350 символов

> PrimaryAnalitics — self-hosted project memory for small teams on one Windows machine with a single GPU: dual-ASR meeting transcription, per-project knowledge base with semantic search and source citations, current spec rebuild, RAG chat, and MCP servers for external AI agents.

Проверка длины выполняется перед применением (лимит GitHub — 350 символов).

## 2. Topics — черновик (15)

`self-hosted`, `ai-agents`, `mcp`, `speech-recognition`, `asr`, `transcription`, `knowledge-base`, `rag`, `fastapi`, `sqlite`, `gpu-computing`, `meeting-notes`, `project-management`, `llm`, `local-first`

## 3. Release notes — v1.0.0

Текст готов к применению для тега `v1.0.0` (создаётся локально; GitHub Release — после push).

### English draft

> **PrimaryAnalitics — first public release (v1.0.0)**
>
> Self-hosted project memory for small teams on one Windows machine with a single GPU.
>
> - Dual-hearing meeting transcription: Parakeet-TDT 0.6B v3 (canonical) + GigaAM-v3 (independent cross-check), Nemotron 3 diarization (≤8 speakers) with Sortformer fallback, WeSpeaker voice profiles.
> - Live meetings on LiveKit with per-participant track recording and screen capture frames.
> - Per-project knowledge base: LLM-extracted entities, SQLite link graph, bge-m3 embeddings in sqlite-vec, contradiction queue, automatic current-spec rebuild with version history.
> - Chat with source citations (artifact, fragment, time).
> - Project MCP server (`primaryanalitics-project`, 28 tools, Streamable HTTP, scoped Bearer tokens) and a codebase index MCP for developer agents.
> - Jira import by personal access token; Telegram notifications.
> - Two LLM modes: local LM Studio (default, fully local inference) or Cursor API (external service — not fully offline in this mode).
>
> License: MIT (see `LICENSE`) — the project is open source.

### Русский черновик

> **PrimaryAnalitics — первый публичный релиз (v1.0.0)**
>
> Живая память проекта для небольшой команды: один Windows-сервер с одной GPU.
>
> - «Двойной слух» расшифровки: Parakeet-TDT 0.6B v3 (канон) + GigaAM-v3 (независимая сверка), диаризация Nemotron 3 (до 8 спикеров) с откатом на Sortformer, голосовые профили WeSpeaker.
> - Живые встречи на LiveKit: раздельная запись дорожек участников и кадров экрана.
> - База знаний по проекту: сущности LLM, граф связей в SQLite, эмбеддинги bge-m3 в sqlite-vec, очередь противоречий, автоматическая пересборка актуального ТЗ с историей версий.
> - Чат со ссылками на источники (артефакт, фрагмент, момент записи).
> - Проектный MCP-сервер (`primaryanalitics-project`, 28 инструментов, Streamable HTTP, Bearer-токены с правами) и отдельный MCP-индекс кода для агентов-разработчиков.
> - Импорт Jira по личному токену; уведомления в Telegram.
> - Два режима LLM: локальный LM Studio (по умолчанию, весь инференс на машине) или Cursor API (внешний сервис — в этом режиме система не полностью офлайн).
>
> Лицензия: MIT (файл `LICENSE`); проект — open source.

## 4. Блокеры перед применением

| Пункт | Статус | Действие владельца |
|---|---|---|
| Лицензия | **MIT** — файл `LICENSE` добавлен | License badge в README можно ставить; проект называется open source |
| Версия первого релиза | **v1.0.0** — выбрано владельцем, локальный тег создаётся | После push: создать GitHub Release с текстом из §3 |
| Имя репозитория | Оставлено `SKKKK` (решение задания: не переименовывать) | Если владелец решит переименовать — сначала обновить site_url, sitemap, robots, README и ссылки, показать diff |
