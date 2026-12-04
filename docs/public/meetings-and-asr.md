---
title: "Meetings and ASR"
description: "How PrimaryAnalitics transcribes meetings: dual hearing with Parakeet-TDT as canonical text and GigaAM-v3 as an independent cross-check, Nemotron 3 diarization with a Sortformer fallback, and WeSpeaker voice profiles."
---

# Meetings and ASR

PrimaryAnalitics uses a **dual-hearing** transcription scheme. Parakeet-TDT 0.6B v3 produces the canonical text and word-level timeline; GigaAM-v3 runs as an independent second pass used only to cross-check and proofread disputed segments. Diarization is done by Nemotron 3 (up to 8 speakers) with a supported Sortformer fallback, and WeSpeaker voice embeddings let the system recognize known speakers across meetings.

This is the working scheme. An older triple ASR ensemble (Whisper + T-one) exists on disk only as a rollback option and is **not** part of the current pipeline — do not describe it as an active stage.

## The two hearings

| Hearing | Model | Role / limitation |
|---|---|---|
| Canonical | Parakeet-TDT 0.6B v3 (ONNX) | Words + timeline; the transcript source of truth |
| Cross-check | GigaAM-v3 (Docker container) | Independent second reading; used to resolve disputed segments, not to replace the canonical text |

The LLM re-reads only low-confidence or suspicious segments — silence hallucinations and mixed-up tracks are the main failure modes it guards against. It does not rewrite the whole transcript.

## Diarization (who is speaking)

| Stage | Model | Role / limitation |
|---|---|---|
| Primary | Nemotron 3 | Up to 8 speakers per recording |
| Fallback | Sortformer 4spk v2.1 | Used when more than 8 speakers are expected or the primary model is unavailable |

## Voice profiles (speakers by voice)

WeSpeaker embeddings build a registry of known voices. The system recognizes familiar people and proposes names for new ones. A "soft barrier" applies: knowledge is built immediately, but speaker names can be assigned later — when a name is confirmed it is re-applied across all affected transcripts automatically.

## Live meetings in the portal

Meetings run on a LiveKit WebRTC room with guest entry by token (4-hour TTL). The server records **separate tracks** for each participant plus screen capture frames, and a hidden voice-cleaner bot writes raw audio. Per-track recording is what makes per-speaker transcription possible; screen frames can be described by a vision LLM.

See [Architecture](architecture.md) for the full pipeline and [Knowledge and Search](knowledge-and-search.md) for how transcripts become knowledge.
