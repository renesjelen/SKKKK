# Contributing to SKKKK / PrimaryAnalitics

[Русский](#по-русски)

Before opening a change, read the [architecture overview](docs/public/architecture.md), the [installation guide](INSTALL.md) and [testing notes](docs/TESTING.md). The reference deployment is Windows 11 with NVIDIA CUDA; do not assume that a CPU-only or Linux installation is supported.

- For bugs, use the [issue tracker](https://github.com/renesjelen/SKKKK/issues); include the Git revision, OS, relevant model/provider and minimal synthetic reproduction. Redact project data, user names, logs, access tokens and absolute personal paths.
- For a feature, describe the specific workflow and expected behavior before starting a large change.
- Keep pull requests focused and link an issue if available. Explain why the change is needed, how it was tested and what remains unverified. Run the tests relevant to the change; document required hardware and external services rather than silently skipping those tests.
- Documentation-only changes can be checked without the application: install `requirements-docs.txt` in a dedicated environment, then run `python scripts/build_public_docs.py`.
- Do not upload `.env`, model weights, work databases, real recordings or private logs. New examples must use synthetic data. Report security issues through [SECURITY.md](SECURITY.md), not a public issue.

The repository is MIT-licensed. By submitting a contribution, you agree to its inclusion under the repository's [MIT license](LICENSE); confirm you have the right to contribute the material.

## По-русски

Перед изменениями ознакомьтесь с [архитектурой](docs/public/architecture.md), [установкой](INSTALL.md) и [тестированием](docs/TESTING.md). Эталонное окружение — Windows 11 с NVIDIA CUDA.

Для ошибки укажите ревизию, окружение, ожидаемый и наблюдаемый результат и минимальный пример на вымышленных данных. Для функции опишите конкретный сценарий. Делайте небольшие целевые pull request, указывайте выполненные проверки и известные ограничения. Не публикуйте секреты, рабочие БД, записи встреч и логи с реальными данными; уязвимости сообщайте приватно по [SECURITY.md](SECURITY.md). Права на внесённый материал должны позволять его распространение под [MIT](LICENSE).
