# SKKKK（PrimaryAnalitics）— 自托管项目知识记忆系统

> [!NOTE]
> **工程实践文章（俄文）：** [SKKKK：本地项目记忆、会议转录与 MCP](https://patola.ru/journal/skkkk-local-project-memory)。架构、RTX 3090 上的 ASR、混合 RAG 和部署经验。

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE) [![GitHub tag](https://img.shields.io/github/v/tag/renesjelen/SKKKK)](https://github.com/renesjelen/SKKKK/tags)

**Languages / Языки:** [Русский](README.md) · [English](README.en.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [简体中文](README.zh-CN.md)

[在线技术文档（英文）](https://renesjelen.github.io/SKKKK/) · [Windows 快速入门（英文）](README.en.md#getting-started) · [常见问题（英文）](README.en.md#frequently-asked-questions)

本文为简体中文概览。完整的技术说明见[英文 README](README.en.md)和[俄文原版](README.md)。

SKKKK 是面向小型团队的本地部署 Web 门户。它将会议、音视频录制、文档、电子表格、屏幕截图和笔记整理成独立的项目知识库，使团队能够追溯历史决策、任务、需求变更及其原始来源。即使会议结束很久以后，也可以查找当时是谁提出了某个要求、在哪里达成了共识。

参考部署采用一台 Windows 11 计算机和一块 NVIDIA RTX 3090（24 GB 显存），面向约 20 人以内的团队。本地部署是一种架构选择，并不等于模型回答绝不会出错，也不保证所有可选集成都完全离线。

## 核心功能

| 功能 | 实现方式 |
|---|---|
| 材料导入 | 支持断点续传，保留未经修改的原始文件。支持音视频、PDF、DOCX、PPTX、XLSX、CSV、HTML 等格式。 |
| 双路语音识别 | Parakeet-TDT 0.6B v3 生成规范文本与时间轴；GigaAM-v3 提供独立的第二路识别结果，用于核对存疑片段。 |
| 说话人识别与分离 | Nemotron 3 支持最多八名说话人的分离，Sortformer 作为回退方案；WeSpeaker 声纹向量辅助识别已知人员。 |
| 在线会议 | 基于 LiveKit 的视频会议室，分别录制每位参与者的音轨与屏幕画面，随后进行转写。 |
| 文档与表格 | 提取文本，使用 Tesseract OCR 或视觉语言模型识别图像；表格转换为 Markdown。 |
| 项目知识库 | SQLite 存储实体与关系；bge-m3 和 sqlite-vec 提供语义检索，并结合全文检索（FTS）。 |
| 矛盾检测与项目规格 | 发现可能冲突的陈述，结合自动复核和人工决策；维护当前项目规格及版本历史。 |
| 项目问答 | 基于文本和实体的混合 RAG，回答可引用源文件、片段和录音时间点。 |
| 可选集成 | 通过个人令牌只读导入 Jira，支持可选 Telegram 通知，以及面向 AI 智能体的 MCP 接口。 |

## 架构与技术栈

```mermaid
flowchart LR
    A[会议 / 文档] --> B[任务队列]
    B --> C[GPU 工作进程: ASR / OCR / LLM]
    C --> D[SQLite: 实体, 图谱, FTS, sqlite-vec]
    D --> E[引用式问答, 项目规格, MCP]
```

门户使用 Python 3.10、FastAPI 和 Jinja2。Caddy 负责 HTTPS，LiveKit 提供实时会议能力。单个 GPU 工作进程依次处理重型模型任务。GigaAM 在 Docker 容器内运行，Ollama 在 CPU 上生成 bge-m3 向量。LLM 可通过 LM Studio 本地调用，也可以选择 Cursor API。

## 面向外部 AI 智能体的 MCP

项目 MCP 服务 `primaryanalitics-project` 通过 Streamable HTTP 提供 28 个工具，使用具有明确权限范围的 Bearer 令牌。智能体可以查询项目材料、需求、决策与原始来源；具有相应权限时，还可以提交问题和判断，但提交的判断不会自动成为已确认事实。独立的 `primaryanalitics-index` MCP 服务用于搜索代码仓库，而非读取项目知识。详见[英文 MCP 文档](docs/public/mcp.md)。

## 安装与数据隐私

仅执行 `git clone` 无法直接启动完整系统。需要 Python 3.10、支持 CUDA 的 NVIDIA GPU、FFmpeg、Docker Desktop、带有 `bge-m3` 模型的 Ollama，以及 LM Studio 或 Cursor API 密钥。模型权重、本地访问凭证和项目工作数据不包含在 Git 仓库中。

```powershell
git clone https://github.com/renesjelen/SKKKK.git
cd SKKKK
.\INSTALL.bat
```

请按照[俄文安装指南 INSTALL.md](INSTALL.md)完成剩余步骤，配置自己的访问凭证并检查环境，然后启动门户。请勿将真实项目资料上传到代码仓库。

默认 `lmstudio` 模式下，模型推理与项目存储均在本地进行；`cursor` 模式会在 LLM 阶段将相关文本发送给外部服务。可选的 Jira、Telegram 集成同样使用各自的网络连接。详见[隐私说明](docs/public/privacy.md)和[部署概览](docs/public/deployment-overview.md)（英文）。

## 文档与项目状态

- [系统架构](docs/public/architecture.md)、[会议与语音识别](docs/public/meetings-and-asr.md)、[知识库与搜索](docs/public/knowledge-and-search.md)（英文）。
- [Patola 项目介绍](https://patola.ru/ai-projects)及[技术实践文章（俄文）](https://patola.ru/journal/skkkk-local-project-memory)。
- [变更日志](CHANGELOG.md)、[贡献指南](CONTRIBUTING.md)、[安全报告](SECURITY.md)。

SKKKK 是一个采用 [MIT 许可证](LICENSE)的独立开源项目。Patola 是另一个自托管远程访问、文件交换及团队沟通平台。第三方软件与模型权重受各自的许可条款约束。
