# Changelog — PrimaryAnalitics

Все значимые изменения фиксируются в этом файле. Формат — по мотивам [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Даты намеренно не указываются.

## [Unreleased]

### Documentation
- Переключатель языков, дополненный английский README и обзорные версии на немецком, испанском и упрощённом китайском языках.
- Уточнение лицензии MIT и границ локальной обработки, ссылки на эксплуатационные документы и инженерную статью.
- Правила участия, приватных сообщений об уязвимостях, шаблоны Issues / Pull Requests и метаданные цитирования `CITATION.cff`.
- Строгая сборка только публичной документации при изменении её исходников в `main`; деплой GitHub Pages остаётся ручным.

## [1.0.0]

### Added
- Живая память проекта: загрузка материалов (аудио/видео, PDF/DOCX/PPTX/XLSX/CSV/HTML, картинки) с неизменным хранением оригиналов.
- «Двойной слух» расшифровки: Parakeet-TDT 0.6B v3 (канонический текст и таймлайн) + GigaAM-v3 (независимая сверка спорных фрагментов); диаризация Nemotron 3 (до 8 спикеров) с откатом на Sortformer 4spk; голосовые профили WeSpeaker.
- Живые встречи на LiveKit: гостевые токены, раздельная запись дорожек участников и кадров экрана.
- База знаний по проекту: сущности (решения/задачи/факты/участники), граф связей в SQLite, эмбеддинги bge-m3 (Ollama CPU) в sqlite-vec, гибридный поиск (вектор + FTS), очередь противоречий.
- Автоматическая пересборка актуального ТЗ с историей версий; чат по проекту со ссылками на источники.
- Проектный MCP-сервер `primaryanalitics-project` (28 инструментов, Streamable HTTP, Bearer-токены с правами) и отдельный MCP-индекс кода `primaryanalitics-index`.
- Импорт проектов Jira по личному токену; уведомления в Telegram.
- Два режима LLM: локальный LM Studio (по умолчанию) или Cursor API.

### Added (public documentation showcase — prepared, not deployed)
- Публичный сайт документации из allowlist-папки `docs/public/` (MkDocs + mkdocs-material), `mkdocs.yml`, `robots.txt`.
- Корневые `llms.txt` и `llms-full.txt` с автоматической проверкой совпадения копий в сборке (`scripts/build_public_docs.py`).
- Английский блок Overview в README.md и самостоятельный `README.en.md`.
- `.github/GITHUB_SEO_CHECKLIST.md` (черновики Description/Topics/release notes) и `docs/PROMOTION_DRAFTS.md` (черновики анонсов).
- Workflow `.github/workflows/docs.yml`: строгая сборка на PR + ручной деплой GitHub Pages с environment approval.
- Открытая лицензия MIT (файл `LICENSE`); разделы «Лицензия»/«License» в README.md и README.en.md.
