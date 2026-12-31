---
title: "Deployment Overview"
description: "General deployment requirements for PrimaryAnalitics: a single Windows 11 machine with one NVIDIA GPU, the software prerequisites, and the two LLM modes (local LM Studio vs external Cursor API)."
---

# Deployment Overview

PrimaryAnalitics deploys to **one Windows 11 machine with a single NVIDIA GPU** — no cluster, no separate database server. The reference stand uses an RTX 3090 with 24 GB VRAM and serves a team of up to ~20 people. Services run as OS services on the same box; the portal listens on loopback behind Caddy HTTPS.

This page is a general overview only. It intentionally contains no private addresses, local paths or working secrets; the full installation guide is available in the repository as [INSTALL.md (Russian)](https://github.com/renesjelen/SKKKK/blob/main/INSTALL.md).

## Hardware requirements

| Requirement | Reference value | Notes |
|---|---|---|
| OS | Windows 11 | Single machine |
| GPU | NVIDIA, 24 GB VRAM (RTX 3090 reference) | CUDA 12.8; ASR and LLM share the GPU via phase rules |
| CPU / RAM | Modern desktop/server class | Embeddings run on CPU by design |

## Software prerequisites

| Component | Role / limitation |
|---|---|
| Python 3.10 (venv) | Portal, worker, ASR pipelines |
| FFmpeg | Audio/video processing |
| Tesseract (rus + eng data) | OCR for images and scanned documents |
| Ollama with `bge-m3` | Embeddings on CPU; does not occupy the GPU |
| Docker Desktop | GigaAM second-hearing container |
| Caddy | HTTPS termination in front of the local portal |
| LiveKit server | WebRTC meeting rooms (native install) |
| LM Studio **or** Cursor API key | LLM provider — see modes below |

## LLM modes

| Mode | Provider | Privacy profile | VRAM impact |
|---|---|---|---|
| `lmstudio` (default) | Local model via LM Studio's OpenAI-compatible API (reference: a Qwen-class 27B model) | All model inference stays on the machine | LLM shares GPU with ASR; phase rules schedule them |
| `cursor` | Cursor SDK/API | LLM steps send text to an external service — **not fully offline** in this mode | No local LLM VRAM cost |

The provider is selected at startup via configuration (`LLM_PROVIDER`). Choosing the Cursor mode trades some privacy for lower local hardware load; it does not change any other part of the pipeline.

## What a fresh clone gives you

`git clone` alone does **not** start a working stand: model weights, virtual environments and secrets are not in the repository. Installation is described in [INSTALL.md (Russian)](https://github.com/renesjelen/SKKKK/blob/main/INSTALL.md); this public site covers architecture and behavior, not operational runbooks.

See [Architecture](architecture.md) for what each component does and [Privacy](privacy.md) for data-handling constraints per mode.
