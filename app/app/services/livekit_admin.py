"""Служебные вызовы сервера LiveKit для комнаты встреч: создать комнату, список участников, удалить участника.

Комнаты создаёт только портал (в livekit.yaml ``auto_create: false``): по старому токену завершённой встречи комнату
заново не открыть. Вызовы идут напрямую в LiveKit на этой машине (тот же адрес, что у рекордеров), коротким HTTP-запросом;
ошибка связи не роняет действие портала — функции возвращают None/False.
"""

from __future__ import annotations

import json
import logging
import threading
import time
import urllib.error
import urllib.request
from typing import Any

from app.app.config import Settings

logger = logging.getLogger("primaryanalitics.livekit")

ADMIN_TOKEN_SEC = 120
ROOM_EMPTY_TIMEOUT_SEC = 600  # комната без людей живёт 10 минут: человек успевает вернуться после обрыва связи
ROOM_DEPARTURE_TIMEOUT_SEC = 120
HIDDEN_PREFIX = "primaryanalitics-"  # боты записи: не люди
PEOPLE_CACHE_SEC = 8.0

_cache: dict[str, tuple[float, list[dict] | None]] = {}
_cache_lock = threading.Lock()


def configured(settings: Settings) -> bool:
    return bool((settings.livekit_url or "").strip() and settings.livekit_api_key and settings.livekit_api_secret)


def http_url(settings: Settings) -> str:
    raw = (settings.livekit_rtc_internal or "ws://127.0.0.1:7880").strip().rstrip("/")
    if raw.startswith("wss://"):
        return "https://" + raw[6:]
    if raw.startswith("ws://"):
        return "http://" + raw[5:]
    return raw


def _admin_jwt(settings: Settings, video: dict[str, Any]) -> str:
    from jose import jwt

    now = int(time.time())
    token = jwt.encode({"iss": settings.livekit_api_key, "nbf": now - 5, "exp": now + ADMIN_TOKEN_SEC, "video": video},
                       settings.livekit_api_secret, algorithm="HS256", headers={"kid": settings.livekit_api_key})
    return token if isinstance(token, str) else token.decode("utf-8")


def call(settings: Settings, method: str, payload: dict[str, Any], video: dict[str, Any], *, timeout: float = 4.0) -> dict | None:
    """Вызов RoomService. Ответ сервера — dict; комнаты/участника нет — {"_missing": True}; сервер недоступен — None."""
    if not configured(settings):
        return None
    req = urllib.request.Request(
        http_url(settings) + "/twirp/livekit.RoomService/" + method,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": "Bearer " + _admin_jwt(settings, video), "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return {"_missing": True}
        logger.warning("livekit %s: HTTP %s", method, exc.code)
        return None
    except (OSError, ValueError) as exc:
        logger.warning("livekit %s: %s", method, exc)
        return None


def ensure_room(settings: Settings, room_name: str) -> bool:
    """Комната идущей встречи существует (создать, если её нет; повторный вызов безвреден)."""
    out = call(settings, "CreateRoom", {"name": room_name, "empty_timeout": ROOM_EMPTY_TIMEOUT_SEC,
                                        "departure_timeout": ROOM_DEPARTURE_TIMEOUT_SEC}, {"roomCreate": True})
    return bool(out) and not out.get("_missing")


def participants(settings: Settings, room_name: str, *, fresh: bool = False) -> list[dict] | None:
    """Кто сейчас в комнате по данным LiveKit (вместе со скрытыми ботами записи). [] — комнаты нет; None — сервер не ответил."""
    now = time.monotonic()
    if not fresh:
        with _cache_lock:
            hit = _cache.get(room_name)
            if hit and now - hit[0] < PEOPLE_CACHE_SEC:
                return hit[1]
    out = call(settings, "ListParticipants", {"room": room_name}, {"roomAdmin": True, "room": room_name})
    rows: list[dict] | None
    if out is None:
        rows = None
    elif out.get("_missing"):
        rows = []
    else:
        rows = [r for r in out.get("participants") or [] if isinstance(r, dict)]
    with _cache_lock:
        _cache[room_name] = (now, rows)
        for key in [k for k, v in _cache.items() if now - v[0] > 300]:
            _cache.pop(key, None)
    return rows


def humans(rows: list[dict] | None) -> list[str] | None:
    """Идентичности людей в комнате (без ботов записи)."""
    if rows is None:
        return None
    return [str(r.get("identity") or "") for r in rows if not str(r.get("identity") or "").startswith(HIDDEN_PREFIX)]


def remove_participant(settings: Settings, room_name: str, identity: str) -> bool:
    out = call(settings, "RemoveParticipant", {"room": room_name, "identity": identity}, {"roomAdmin": True, "room": room_name})
    with _cache_lock:
        _cache.pop(room_name, None)
    return out is not None


def forget(room_name: str) -> None:
    with _cache_lock:
        _cache.pop(room_name, None)
