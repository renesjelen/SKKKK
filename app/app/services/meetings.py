"""Встречи проекта: создание, старт и завершение, идентичность гостей и сотрудников, участники и их присутствие, идущие сейчас встречи, токены комнаты LiveKit, закрытие комнаты."""

from __future__ import annotations

import hashlib
import re
import secrets
import logging
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.app.config import Settings
from app.app.models.meeting import (
    PARTICIPANT_GUEST,
    PARTICIPANT_MEMBER,
    STATUS_CREATED,
    STATUS_ENDED,
    STATUS_LIVE,
    Meeting,
    MeetingParticipant,
)
from app.app.models.project import Project
from app.app.models.user import User
from app.app.services.meeting_tokens import hash_public_token, new_public_token, public_meeting_url
from app.app.services.project_access import require_project, staff_ui_role
from app.app.services.rate_limit import FailureLimiter

GUEST_PREFIX = "guest:"
# Токен комнаты нужен только в момент подключения: дальше сервер LiveKit сам продлевает его подключённому клиенту, а при
# повторном входе клиент берёт новый у портала. Короткий срок (был 4 ч) — чтобы старым токеном нельзя было вернуться в
# комнату спустя время после отзыва ссылки. Комнату завершённой встречи по токену не открыть вовсе: её создаёт только портал.
LIVEKIT_TOKEN_TTL_MINUTES = 30
# Сколько держим встречу «идёт» после того, как из комнаты вышли все (решение владельца 2026-11-12).
AUTO_END_AFTER_EMPTY_SEC = 60
# Участник без отметок присутствия дольше этого считается ушедшим (отметка раз в 20 с).
PRESENCE_FRESH_SEC = 90
# Гостевая ссылка: не больше стольких входов в минуту и стольких гостей на встречу (защита от заполнения комнаты и базы).
GUEST_JOINS_PER_MINUTE = 30
GUESTS_PER_MEETING = 30  # решение владельца 2026-11-13
GUEST_JOIN_LIMITER = FailureLimiter(limit=GUEST_JOINS_PER_MINUTE, window_sec=60)
logger = logging.getLogger("primaryanalitics.meetings")
GUEST_ID_MAX_LEN = 64
GUEST_ID_RE = re.compile(r"[A-Za-z0-9-]+")
GUEST_IDENTITY_HASH_LEN = 32
GUEST_ID_INVALID = "guest_id invalid"
DISPLAY_NAME_MAX = 128
# Участник «на связи», если не вышел и подал признаки жизни за три пропущенных пульса (пульс каждые 20 с).
ONGOING_SEEN_MINUTES = 1


def require_meeting_staff(db: Session, user: User, project_id: int) -> Project:
    project = require_project(db, user, project_id)
    if staff_ui_role(db, user, project) not in ("admin", "manager"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")
    return project


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _room_name() -> str:
    return "primaryanalitics-" + secrets.token_hex(8)


def create_meeting(db: Session, settings: Settings, *, project: Project, actor: User) -> tuple[Meeting, str]:
    token = new_public_token()
    row = Meeting(
        project_id=project.id,
        created_by=actor.id,
        room_name=_room_name(),
        status=STATUS_CREATED,
        public_token_hash=hash_public_token(token),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row, token


def list_meetings(db: Session, project_id: int) -> list[Meeting]:
    return list(
        db.scalars(
            select(Meeting).where(Meeting.project_id == project_id).order_by(Meeting.id.desc())
        )
    )


def ongoing_meetings(db: Session, project_id: int | None = None) -> list[tuple[Meeting, list[MeetingParticipant]]]:
    """Идущие встречи и кто в них на связи: статус live и есть участник на связи.

    Забытая «live» без людей (её не завершили кнопкой) не считается. Этим правилом пользуются
    полоска «Идёт созвон» на странице проекта и restart.ps1 (scripts/live_meetings.py)."""
    cutoff = _now() - timedelta(minutes=ONGOING_SEEN_MINUTES)
    query = select(Meeting).where(Meeting.status == STATUS_LIVE)
    if project_id is not None:
        query = query.where(Meeting.project_id == project_id)
    result = []
    for meeting in db.scalars(query.order_by(Meeting.id)).all():
        people = list(db.scalars(
            select(MeetingParticipant).where(
                MeetingParticipant.meeting_id == meeting.id,
                MeetingParticipant.left_at.is_(None),
                func.coalesce(MeetingParticipant.last_seen_at, MeetingParticipant.joined_at) >= cutoff,
            ).order_by(MeetingParticipant.joined_at, MeetingParticipant.id)
        ).all())
        if people:
            result.append((meeting, people))
    return result


def ongoing_payload(meeting: Meeting, people: list[MeetingParticipant]) -> dict:
    return {
        "id": meeting.id,
        "started_at": meeting.started_at.isoformat() if meeting.started_at else None,
        "people": [p.display_name for p in people],
        "room_url": f"/projects/{meeting.project_id}/meetings/{meeting.id}/room",
    }


def get_meeting(db: Session, project_id: int, meeting_id: int) -> Meeting:
    row = db.get(Meeting, meeting_id)
    if not row or row.project_id != project_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meeting not found")
    return row


def start_meeting(db: Session, meeting: Meeting) -> Meeting:
    if meeting.status == STATUS_ENDED:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Meeting ended")
    if meeting.status == STATUS_LIVE:
        return meeting
    meeting.status = STATUS_LIVE
    meeting.started_at = meeting.started_at or _now()
    db.commit()
    db.refresh(meeting)
    _ensure_room(meeting)
    return meeting


def _ensure_room(meeting: Meeting) -> None:
    """Комната LiveKit идущей встречи: создаёт её только портал (auto_create выключен), при старте и при каждом входе."""
    from app.app.config import get_settings
    from app.app.services import livekit_admin

    try:
        livekit_admin.ensure_room(get_settings(), meeting.room_name)
    except Exception:  # noqa: BLE001 — недоступный LiveKit не должен ронять действие портала
        logger.warning("комната %s не создана", meeting.room_name, exc_info=True)


def end_abandoned_meetings(db: Session) -> list[int]:
    """Завершить live-встречи, из которых все уже ушли.

    Триггер: в комнату хотя бы раз входили. Пока участников не было — встречу не закрываем
    (её только открыли и ждут людей). Свежую (моложе окна «на связи») тоже не трогаем.
    Если кто-то входил и давно никто не на связи, статус live держал рекордер в LiveKit
    и WAV оставались открытыми.
    """
    cutoff = _now() - timedelta(minutes=ONGOING_SEEN_MINUTES)
    ended: list[int] = []
    for meeting in db.scalars(select(Meeting).where(Meeting.status == STATUS_LIVE)).all():
        started = meeting.started_at or meeting.created_at
        if started is not None and started.tzinfo is None:
            started = started.replace(tzinfo=timezone.utc)
        if started is not None and started > cutoff:
            continue
        ever_joined = db.scalar(
            select(MeetingParticipant.id).where(MeetingParticipant.meeting_id == meeting.id).limit(1)
        )
        if ever_joined is None:
            continue
        people = list(
            db.scalars(
                select(MeetingParticipant).where(
                    MeetingParticipant.meeting_id == meeting.id,
                    MeetingParticipant.left_at.is_(None),
                    func.coalesce(MeetingParticipant.last_seen_at, MeetingParticipant.joined_at) >= cutoff,
                )
            ).all()
        )
        if people:
            continue
        end_meeting(db, meeting)
        ended.append(meeting.id)
    return ended


def end_meeting(db: Session, meeting: Meeting, *, actor: User | None = None) -> Meeting:
    if meeting.status == STATUS_CREATED:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Meeting has not started")
    if actor is not None and actor.id != meeting.created_by:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only meeting creator can end for all",
        )
    if meeting.status == STATUS_ENDED:
        return meeting
    meeting.status = STATUS_ENDED
    meeting.ended_at = meeting.ended_at or _now()
    db.commit()
    db.refresh(meeting)
    link_registry(db, meeting)
    close_livekit_room(meeting.room_name)
    from app.app.services import livekit_admin

    livekit_admin.forget(meeting.room_name)
    return meeting


def link_registry(db: Session, meeting: Meeting) -> None:
    """Платформа памяти включена для проекта: участники комнаты -> люди проекта или «Кто это?» (ПФ7). Ошибка не мешает встрече."""
    try:
        from app.app.config import get_settings
        from app.app.models.project import Project
        from app.app.services import memory_platform, people

        if not memory_platform.enabled(get_settings(), db.get(Project, meeting.project_id)):
            return
        people.link_meeting_participants(db, meeting)
        db.commit()
    except Exception:  # noqa: BLE001 - реестр не должен ломать завершение встречи
        db.rollback()
        logging.getLogger("primaryanalitics.meetings").warning("реестр людей по встрече %s не обновлён", meeting.id, exc_info=True)


def close_livekit_room(room_name: str) -> bool:
    """Best-effort server-side room cleanup after a meeting ends."""
    from app.app.config import get_settings

    settings = get_settings()
    if not settings.livekit_url or not settings.livekit_api_key or not settings.livekit_api_secret:
        return False
    # API — напрямую в LiveKit на этой машине. Клиент livekit-api отбрасывает путь адреса (…:777/livekit → …:777/twirp),
    # и публичный адрес через Caddy попадал в портал: пустой 404, комната не закрывалась, боты записи держали дорожки
    # до перезапуска сервера, а запись удалённой встречи возвращалась на диск после очистки.
    api_url = settings.livekit_rtc_internal or settings.livekit_url
    try:
        from livekit import api
        import asyncio

        async def _delete() -> None:
            client = api.LiveKitAPI(
                api_url,
                settings.livekit_api_key,
                settings.livekit_api_secret,
            )
            try:
                await client.room.delete_room(api.DeleteRoomRequest(room=room_name))
            finally:
                close = getattr(client, "aclose", None) or getattr(client, "close", None)
                if close:
                    result = close()
                    if hasattr(result, "__await__"):
                        await result

        # Свой поток со своим циклом событий: asyncio.run() в потоке, где цикл уже идёт (асинхронный обработчик, Playwright
        # в сценариях проверки), падает — и комната молча оставалась открытой.
        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor(max_workers=1) as pool:
            pool.submit(asyncio.run, _delete()).result(timeout=30)
        return True
    except Exception as exc:
        # Комнаты уже нет (все вышли раньше) — цель достигнута. Только ответ LiveKit code=not_found: голый 404
        # (code=unknown) — запрос ушёл не туда, это ошибка.
        if "not_found" in str(exc).lower():
            return True
        logger.warning("livekit room cleanup failed room=%s: %s", room_name, exc)
        return False


def revoke_link(db: Session, meeting: Meeting) -> Meeting:
    if meeting.status == STATUS_ENDED:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Meeting ended")
    if meeting.public_revoked_at is not None:
        return meeting
    meeting.public_revoked_at = _now()
    db.commit()
    db.refresh(meeting)
    remove_guests(db, meeting)
    return meeting


def remove_guests(db: Session, meeting: Meeting) -> int:
    """Ссылку отозвали: гости, вошедшие по ней, удаляются из комнаты (раньше они оставались до конца встречи)."""
    from app.app.config import get_settings
    from app.app.services import livekit_admin

    settings = get_settings()
    removed = 0
    try:
        for identity in livekit_admin.humans(livekit_admin.participants(settings, meeting.room_name, fresh=True)) or []:
            if identity.startswith(GUEST_PREFIX) and livekit_admin.remove_participant(settings, meeting.room_name, identity):
                removed += 1
    except Exception:  # noqa: BLE001
        logger.warning("гости встречи %s не удалены из комнаты", meeting.id, exc_info=True)
    rows = db.scalars(select(MeetingParticipant).where(
        MeetingParticipant.meeting_id == meeting.id, MeetingParticipant.participant_type == PARTICIPANT_GUEST,
        MeetingParticipant.removed_at.is_(None))).all()
    for row in rows:
        row.left_at = row.left_at or _now()
        row.removed_at = _now()  # вернётся по старому токену комнаты — сторож (enforce_room_members) выведет снова
    if rows:
        db.commit()
    return removed


def enforce_room_members(db: Session, settings: Settings) -> list[tuple[int, str]]:
    """Сторож идущих комнат: выводит тех, кого там быть не должно, — удалённых гостей (отозвана или заменена ссылка) и
    участников, которых портал не впускал. Токен комнаты отозвать нельзя, а сервер LiveKit сам продлевает его тем, кто
    подключён: без сторожа удалённый гость возвращался по старому токену. Сервер комнаты не ответил — ничего не делаем."""
    from app.app.services import livekit_admin

    if not livekit_admin.configured(settings):
        return []
    removed: list[tuple[int, str]] = []
    for meeting in db.scalars(select(Meeting).where(Meeting.status == STATUS_LIVE)).all():
        people = livekit_admin.humans(livekit_admin.participants(settings, meeting.room_name))
        if not people:
            continue
        allowed = set(db.scalars(select(MeetingParticipant.identity).where(
            MeetingParticipant.meeting_id == meeting.id, MeetingParticipant.removed_at.is_(None))).all())
        for identity in people:
            if identity in allowed:
                continue
            if livekit_admin.remove_participant(settings, meeting.room_name, identity):
                removed.append((meeting.id, identity))
                logger.warning("meeting.member_removed meeting_id=%s identity=%s", meeting.id, identity)
    return removed


def _name_key(name: str) -> str:
    return " ".join((name or "").replace("ё", "е").replace("Ё", "Е").split()).casefold()


def staff_name_taken(db: Session, name: str) -> bool:
    """Гость входит по ссылке под любым именем; имя сотрудника портала (имя и фамилия из карточки или логин) ему не даём —
    иначе гость выглядел бы в комнате и в расшифровке как сотрудник."""
    from app.app.models.user_profile import UserProfile

    key = _name_key(name)
    if not key:
        return False
    for first, last in db.execute(select(UserProfile.first_name, UserProfile.last_name)).all():
        full = _name_key(f"{first or ''} {last or ''}")
        if full and key in (full, _name_key(f"{last or ''} {first or ''}")):  # «Имя Фамилия» и «Фамилия Имя»
            return True
    return any(_name_key(login) == key for login in db.scalars(select(User.name)).all())


def regenerate_link(db: Session, meeting: Meeting) -> tuple[Meeting, str]:
    if meeting.status == STATUS_ENDED:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Meeting ended")
    token = new_public_token()
    meeting.public_token_hash = hash_public_token(token)
    meeting.public_revoked_at = None
    db.commit()
    db.refresh(meeting)
    remove_guests(db, meeting)  # прежняя ссылка больше не действует — вошедшие по ней выходят
    return meeting, token


def meeting_by_token(db: Session, token: str) -> Meeting:
    if not token:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meeting not found")
    row = db.scalar(select(Meeting).where(Meeting.public_token_hash == hash_public_token(token)))
    if not row or row.public_revoked_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meeting not found")
    return row


def public_payload(meeting: Meeting) -> dict:
    return {
        "status": meeting.status,
        "started": meeting.status == STATUS_LIVE,
        "ended": meeting.status == STATUS_ENDED,
        "project_id": None,
        "recording": recording_state(meeting),
    }


def state_payload(meeting: Meeting) -> dict:
    """Лёгкое состояние встречи для комнаты (опрос раз в несколько секунд): без чтения дорожек и состояния разбора."""
    return {"status": meeting.status, "ended": meeting.status == STATUS_ENDED, "recording": recording_state(meeting)}


def recording_state(meeting: Meeting) -> bool | None:
    """Идёт ли запись голоса прямо сейчас: рекордер числится в комнате. None — запись выключена, встреча не идёт или
    сервер комнаты не ответил (тогда комната ничего не показывает, а не пугает ложной тревогой)."""
    if meeting.status != STATUS_LIVE:
        return None
    from app.app.config import get_settings
    from app.app.services import livekit_admin
    from app.app.services.meeting_recordings import CLEANER_ID, recording_enabled

    settings = get_settings()
    if not recording_enabled() or not settings.meeting_voice_server or not livekit_admin.configured(settings):
        return None
    rows = livekit_admin.participants(settings, meeting.room_name)
    if rows is None:
        return None
    if not livekit_admin.humans(rows):
        return None  # людей в комнате нет — записывать некого
    return any(str(r.get("identity") or "") == CLEANER_ID for r in rows)


def presence_key(meeting: Meeting, identity: str) -> str:
    """Ключ отметок присутствия гостя: без него чужой гость мог отметить «ушёл» за другого, зная его идентификатор."""
    import hmac

    from app.app.config import get_settings

    secret = (get_settings().secret_key or "").encode("utf-8")
    return hmac.new(secret, f"presence:{meeting.id}:{identity}".encode("utf-8"), hashlib.sha256).hexdigest()[:32]


def check_presence_key(meeting: Meeting, identity: str, key: str | None) -> None:
    import hmac

    if not key or not hmac.compare_digest(presence_key(meeting, identity), str(key)):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")


def member_payload(
    settings: Settings,
    meeting: Meeting,
    *,
    public_token: str | None,
    db: Session | None = None,
    actor: User | None = None,
    people: list[str] | None = None,
) -> dict:
    from app.app.services.meeting_analyze import analyze_state

    payload = {
        "id": meeting.id,
        "project_id": meeting.project_id,
        "status": meeting.status,
        "room_name": meeting.room_name,
        "created_by": meeting.created_by,
        "can_end": bool(actor is not None and actor.id == meeting.created_by),
        "created_at": meeting.created_at.isoformat() if meeting.created_at else None,
        "started_at": meeting.started_at.isoformat() if meeting.started_at else None,
        "ended_at": meeting.ended_at.isoformat() if meeting.ended_at else None,
        "public_token": public_token,
        "public_revoked": meeting.public_revoked_at is not None,
    }
    if public_token:
        payload["public_url"] = public_meeting_url(settings, public_token)
    payload.update(analyze_state(settings, meeting, db))
    if people is None and db is not None:
        people = meeting_people(db, [meeting.id]).get(meeting.id, [])
    payload["people"] = people or []  # кто был на встрече — чтобы отличать встречи в списке
    return payload


def meeting_people(db: Session, meeting_ids: list[int]) -> dict[int, list[str]]:
    """Имена участников встреч одним запросом (список встреч проекта опрашивается каждые 3 с, по запросу на встречу было
    бы десятки лишних запросов к базе на каждый опрос)."""
    out: dict[int, list[str]] = {mid: [] for mid in meeting_ids}
    if not meeting_ids:
        return out
    rows = db.execute(select(MeetingParticipant.meeting_id, MeetingParticipant.display_name)
                      .where(MeetingParticipant.meeting_id.in_(meeting_ids))
                      .order_by(MeetingParticipant.joined_at, MeetingParticipant.id)).all()
    for mid, name in rows:
        if name and name not in out[mid]:
            out[mid].append(name)
    return out


def _join_payload(
    settings: Settings,
    meeting: Meeting,
    identity: str,
    display_name: str,
    *,
    can_end: bool = False,
) -> dict:
    _ensure_room(meeting)
    return {
        "identity": identity,
        "display_name": display_name,
        "presence_key": presence_key(meeting, identity),
        "room_name": meeting.room_name,
        "can_end": bool(can_end),
        "created_by": meeting.created_by,
        "livekit": livekit_join(settings, meeting.room_name, identity, display_name, can_publish=True),
    }


def join_member(db: Session, settings: Settings, meeting: Meeting, user: User) -> dict:
    if meeting.status != STATUS_LIVE:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Meeting is not live")
    # Имя из карточки («Имя Фамилия»): его видят в плитке и в расшифровке; без карточки — логин.
    from app.app.services.user_profile import full_name, get_profile

    name = (full_name(get_profile(db, user.id)) or user.name or f"user-{user.id}")[:128]
    identity = f"member:{user.id}"
    meeting_id = meeting.id

    def upsert() -> None:
        row = db.scalar(
            select(MeetingParticipant).where(
                MeetingParticipant.meeting_id == meeting_id,
                MeetingParticipant.identity == identity,
            )
        )
        if row:
            row.display_name = name
            row.joined_at = _now()
            row.last_seen_at = _now()
            row.left_at = None
            row.removed_at = None
        else:
            db.add(MeetingParticipant(
                meeting_id=meeting_id,
                user_id=user.id,
                identity=identity,
                display_name=name,
                participant_type=PARTICIPANT_MEMBER,
                last_seen_at=_now(),
            ))

    _commit_participant(db, upsert)
    # «Завершить для всех» — только создатель комнаты (не любой manager в пульте).
    return _join_payload(
        settings,
        db.get(Meeting, meeting_id),
        identity,
        name,
        can_end=(user.id == meeting.created_by),
    )


def _commit_participant(db: Session, upsert) -> None:
    """Запись участника с защитой от одновременного входа (двойной щелчок, две вкладки): второй запрос упирался в
    уникальность (meeting_id, identity) и получал ошибку 500. Теперь он повторяет запись уже как обновление."""
    from sqlalchemy.exc import IntegrityError

    upsert()
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        upsert()
        db.commit()


def parse_guest_id(raw: str | None) -> str | None:
    if raw is None:
        return None
    value = raw.strip()
    if not value:
        return None
    if len(value) > GUEST_ID_MAX_LEN or not GUEST_ID_RE.fullmatch(value):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=GUEST_ID_INVALID)
    return value


def guest_identity(token_hash: str, guest_id: str) -> str:
    digest = hashlib.sha256(f"{token_hash}:{guest_id}".encode()).hexdigest()
    return GUEST_PREFIX + digest[:GUEST_IDENTITY_HASH_LEN]


def _upsert_guest(db: Session, meeting: Meeting, identity: str, name: str, company: str | None = None) -> None:
    row = db.scalar(
        select(MeetingParticipant).where(
            MeetingParticipant.meeting_id == meeting.id,
            MeetingParticipant.identity == identity,
        )
    )
    if row:
        row.display_name = name
        row.company_name = company or row.company_name
        row.joined_at = _now()
        row.last_seen_at = _now()
        row.left_at = None
        row.removed_at = None  # вход по действующей ссылке
        return
    db.add(
        MeetingParticipant(
            meeting_id=meeting.id,
            identity=identity,
            display_name=name,
            participant_type=PARTICIPANT_GUEST,
            company_name=company,
            last_seen_at=_now(),
        )
    )


def join_guest(
    db: Session,
    settings: Settings,
    meeting: Meeting,
    display_name: str,
    guest_id: str | None = None,
    company_name: str | None = None,
) -> dict:
    name = (display_name or "").strip()
    if not name:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="display_name required")
    if meeting.status != STATUS_LIVE:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Meeting is not live")
    short_name = name[:DISPLAY_NAME_MAX]
    if staff_name_taken(db, short_name):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Name is taken by a staff member")
    meeting_id, token_hash = meeting.id, meeting.public_token_hash
    if guest_id:
        identity = guest_identity(token_hash, guest_id)
    else:
        identity = GUEST_PREFIX + secrets.token_hex(16)
    known = db.scalar(select(MeetingParticipant.id).where(MeetingParticipant.meeting_id == meeting_id,
                                                          MeetingParticipant.identity == identity))
    if known is None:  # новый гость: ограничения на частоту входов и на число гостей встречи
        limiter_key = f"meeting:{meeting_id}"
        if GUEST_JOIN_LIMITER.retry_after(limiter_key):
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many join attempts")
        GUEST_JOIN_LIMITER.fail(limiter_key)
        guests = db.scalar(select(func.count(MeetingParticipant.id)).where(
            MeetingParticipant.meeting_id == meeting_id, MeetingParticipant.participant_type == PARTICIPANT_GUEST)) or 0
        if guests >= GUESTS_PER_MEETING:
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many guests")
    company = " ".join((company_name or "").split())[:200] or None
    _commit_participant(db, lambda: _upsert_guest(db, db.get(Meeting, meeting_id), identity, short_name, company))
    return _join_payload(settings, db.get(Meeting, meeting_id), identity, short_name)


def leave_participant(db: Session, meeting: Meeting, identity: str) -> None:
    row = db.scalar(
        select(MeetingParticipant).where(
            MeetingParticipant.meeting_id == meeting.id,
            MeetingParticipant.identity == identity,
        )
    )
    if row and row.left_at is None:
        row.left_at = _now()
        db.commit()


def heartbeat_participant(db: Session, meeting: Meeting, identity: str) -> bool:
    if meeting.status != STATUS_LIVE:
        return False  # встреча завершена: отметка не «оживляет» участника
    row = db.scalar(select(MeetingParticipant).where(
        MeetingParticipant.meeting_id == meeting.id,
        MeetingParticipant.identity == identity,
    ))
    if row is None or row.removed_at is not None:
        return False  # удалённый из комнаты (отозвана ссылка) отметкой не возвращается
    row.last_seen_at = _now()
    row.left_at = None
    db.commit()
    return True


def mark_stale_participants(db: Session, meeting: Meeting, *, ttl_seconds: int = 60) -> int:
    cutoff = _now() - timedelta(seconds=max(1, ttl_seconds))
    rows = list(db.scalars(select(MeetingParticipant).where(
        MeetingParticipant.meeting_id == meeting.id,
        MeetingParticipant.left_at.is_(None),
        MeetingParticipant.last_seen_at.is_not(None),
        MeetingParticipant.last_seen_at < cutoff,
    )).all())
    for row in rows:
        row.left_at = _now()
    if rows:
        db.commit()
    return len(rows)


def _utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def empty_since(db: Session, meeting: Meeting) -> datetime | None:
    """С какого момента в комнате никого нет по отметкам портала. None — кто-то на связи или в комнату ещё никто не входил."""
    rows = db.scalars(select(MeetingParticipant).where(MeetingParticipant.meeting_id == meeting.id)).all()
    if not rows:
        return None
    fresh = _now() - timedelta(seconds=PRESENCE_FRESH_SEC)
    gone: list[datetime] = []
    for row in rows:
        seen = _utc(row.last_seen_at) or _utc(row.joined_at)
        if row.left_at is None:
            if seen is None or seen >= fresh:
                return None
            gone.append(seen)
        else:
            gone.append(_utc(row.left_at))
    return max(gone) if gone else None


def auto_end_abandoned(db: Session, settings: Settings) -> list[int]:
    """Завершить идущие встречи, из которых все вышли больше минуты назад (решение владельца 2026-11-12).

    Раньше встреча, где все нажали «Выйти» или закрыли вкладку, оставалась «идёт» навсегда: запись не разбиралась, а по
    гостевой ссылке можно было зайти через неделю. Перед завершением спрашиваем сам LiveKit: если в комнате есть люди
    (отметки портала могли не дойти) или сервер не ответил — встречу не трогаем."""
    from app.app.services import livekit_admin

    ended: list[int] = []
    for meeting in db.scalars(select(Meeting).where(Meeting.status == STATUS_LIVE)).all():
        since = empty_since(db, meeting)
        if since is None or (_now() - since).total_seconds() < AUTO_END_AFTER_EMPTY_SEC:
            continue
        if livekit_admin.configured(settings):
            people = livekit_admin.humans(livekit_admin.participants(settings, meeting.room_name, fresh=True))
            if people is None or people:
                continue
        meeting_id = meeting.id
        end_meeting(db, meeting)
        ended.append(meeting_id)
        logger.info("meeting.auto_ended meeting_id=%s empty_since=%s", meeting_id, since.isoformat())
    return ended


def livekit_join(
    settings: Settings,
    room_name: str,
    identity: str,
    display_name: str,
    *,
    can_publish: bool,
) -> dict:
    url = (settings.livekit_url or "").strip()
    if not url or not settings.livekit_api_key or not settings.livekit_api_secret:
        return {"configured": False}
    return {
        "configured": True,
        "url": url,
        "token": _livekit_jwt(settings, room_name, identity, display_name, can_publish=can_publish),
    }


def _livekit_jwt(
    settings: Settings,
    room_name: str,
    identity: str,
    display_name: str,
    *,
    can_publish: bool,
) -> str:
    from datetime import timedelta

    from jose import jwt

    now = datetime.now(timezone.utc)
    video = {
        "roomJoin": True,
        "room": room_name,
        "canSubscribe": True,
        "canPublish": can_publish,
        "canPublishData": True,
        "canUpdateOwnMetadata": True,
    }
    payload = {
        "iss": settings.livekit_api_key,
        "sub": identity,
        "nbf": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=LIVEKIT_TOKEN_TTL_MINUTES)).timestamp()),
        "name": display_name,
        "video": video,
    }
    token = jwt.encode(
        payload,
        settings.livekit_api_secret,
        algorithm="HS256",
        headers={"kid": settings.livekit_api_key},
    )
    return token if isinstance(token, str) else token.decode("utf-8")
