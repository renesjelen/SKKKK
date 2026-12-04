"""Комната созвонов после аудита 2026-11-12: запись по одной настройке, автозавершение, закрытая комната, продление входа
в созвоне, одновременный вход, ограничения гостевой ссылки, имена гостей, чужой уход, лёгкий опрос состояния."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from jose import jwt


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _live(client, token, name="Комната"):
    h = _auth(token)
    pid = client.post("/projects", json={"name": name}, headers=h).json()["id"]
    created = client.post(f"/projects/{pid}/meetings", headers=h).json()
    client.post(f"/projects/{pid}/meetings/{created['id']}/start", headers=h)
    return h, pid, created["id"], created["public_token"]


@pytest.fixture(autouse=True)
def _no_livekit():
    """LiveKit в тестах не поднят: комнату «создаём» и «закрываем» без сети, ограничитель входов — с нуля."""
    from app.app.services import meetings

    meetings.GUEST_JOIN_LIMITER.reset()
    with patch("app.app.services.livekit_admin.ensure_room", return_value=True), \
            patch("app.app.services.meetings.close_livekit_room", return_value=True):
        yield
    meetings.GUEST_JOIN_LIMITER.reset()


# --- 1. запись включается и выключается одной настройкой ---------------------------------------------------------------

def test_recording_switches_come_from_env_file_for_everyone(tmp_path, monkeypatch, client, manager_token):
    from app.app.services import meeting_recordings as rec

    env = tmp_path / ".env"
    monkeypatch.setattr(rec, "_ENV_FILE", env)
    monkeypatch.setattr(rec, "_env_cache", None)
    monkeypatch.delenv("MEETING_RECORD", raising=False)
    monkeypatch.delenv("MEETING_SCREEN_RECORD", raising=False)

    env.write_text("MEETING_SCREEN_RECORD=0\n", encoding="utf-8")
    assert rec.recording_enabled() is True and rec.screen_recording_enabled() is False  # экран выключается строкой в .env

    env.write_text("MEETING_RECORD=0  # всё выключено\nMEETING_SCREEN_RECORD=1\n", encoding="utf-8")
    monkeypatch.setattr(rec, "_env_cache", None)
    assert rec.recording_enabled() is False and rec.screen_recording_enabled() is False  # без голоса нет и экрана
    _h, _pid, _mid, token = _live(client, manager_token)
    page = client.get(f"/m/{token}").text
    assert "Запись этой встречи выключена" in page and "Что записывается во встрече" not in page  # гостю — правда

    env.write_text("# пусто\n", encoding="utf-8")
    monkeypatch.setattr(rec, "_env_cache", None)
    monkeypatch.setenv("MEETING_RECORD", "0")
    assert rec.recording_enabled() is False  # строки в .env нет — берётся окружение процесса


def test_screen_recorder_reads_the_same_switch(tmp_path, monkeypatch):
    import importlib.util
    from pathlib import Path

    from app.app.services import meeting_recordings as rec

    env = tmp_path / ".env"
    env.write_text("MEETING_SCREEN_RECORD=off\n", encoding="utf-8")
    monkeypatch.setattr(rec, "_ENV_FILE", env)
    monkeypatch.setattr(rec, "_env_cache", None)
    monkeypatch.delenv("MEETING_SCREEN_RECORD", raising=False)
    path = Path(__file__).resolve().parents[3] / "tools" / "livekit" / "screen_recorder.py"
    spec = importlib.util.spec_from_file_location("screen_recorder_under_test", path)
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except ImportError:
        pytest.skip("нет библиотеки livekit-rtc рекордера")
    monkeypatch.setattr(module, "_recordings", lambda: rec)
    assert module.main_disabled() is True


def test_livekit_config_forbids_rooms_without_portal():
    from app.app.services.livekit_env import build_livekit_yaml

    text = build_livekit_yaml(node_ip="192.168.0.2", turn_domain="example.org", api_key="k", api_secret="s")
    assert "room:\n  auto_create: false" in text


# --- 2. брошенная встреча завершается сама ------------------------------------------------------------------------------

def _set_seen(mid, *, left_ago=None, seen_ago=None):
    from app.app.db import SessionLocal
    from app.app.models.meeting import MeetingParticipant

    now = datetime.now(timezone.utc)
    db = SessionLocal()
    try:
        for row in db.query(MeetingParticipant).filter_by(meeting_id=mid).all():
            row.left_at = now - timedelta(seconds=left_ago) if left_ago is not None else None
            if seen_ago is not None:
                row.last_seen_at = now - timedelta(seconds=seen_ago)
                row.joined_at = now - timedelta(seconds=seen_ago)
        db.commit()
    finally:
        db.close()


def _auto_end(people=None, configured=True):
    from app.app.config import get_settings
    from app.app.db import SessionLocal
    from app.app.services import meetings

    db = SessionLocal()
    try:
        with patch("app.app.services.livekit_admin.configured", return_value=configured), \
                patch("app.app.services.livekit_admin.participants", return_value=people):
            return meetings.auto_end_abandoned(db, get_settings())
    finally:
        db.close()


def test_meeting_ends_one_minute_after_everyone_left(client, manager_token):
    h, pid, mid, token = _live(client, manager_token)
    assert _auto_end(people=[]) == []  # в комнату никто не входил — не трогаем
    client.post(f"/api/meetings/public/{token}/join", json={"display_name": "Гость", "guest_id": "g1"})
    client.post(f"/projects/{pid}/meetings/{mid}/join", headers=h)
    assert _auto_end(people=[]) == []  # люди на связи
    _set_seen(mid, left_ago=30)
    assert _auto_end(people=[]) == []  # вышли, но минута не прошла
    _set_seen(mid, left_ago=70)
    assert _auto_end(people=[{"identity": "guest:x"}]) == []  # LiveKit видит человека — отметки портала могли не дойти
    assert _auto_end(people=None) == []  # LiveKit не ответил — ничего не решаем
    assert _auto_end(people=[{"identity": "primaryanalitics-dfn"}]) == [mid]  # в комнате только рекордер
    state = client.get(f"/projects/{pid}/meetings/{mid}", headers=h).json()
    assert state["status"] == "ended" and state["ended_at"]


def test_silent_participant_counts_as_gone_after_heartbeats_stop(client, manager_token):
    h, pid, mid, token = _live(client, manager_token)
    client.post(f"/api/meetings/public/{token}/join", json={"display_name": "Гость", "guest_id": "g1"})
    _set_seen(mid, seen_ago=200)  # вкладку закрыли без «Выйти»: отметок нет 200 с
    assert _auto_end(people=[]) == [mid]


# --- 3. в закрытую комнату не вернуться ----------------------------------------------------------------------------------

def test_revoked_link_removes_guests_and_keeps_them_out(client, manager_token):
    h, pid, mid, token = _live(client, manager_token)
    guest = client.post(f"/api/meetings/public/{token}/join", json={"display_name": "Гость", "guest_id": "g1"}).json()
    staff = client.post(f"/projects/{pid}/meetings/{mid}/join", headers=h).json()
    in_room = [{"identity": guest["identity"]}, {"identity": staff["identity"]}, {"identity": "primaryanalitics-rec"}]
    removed: list[str] = []

    def remove(_s, _room, identity):
        removed.append(identity)
        return True

    with patch("app.app.services.livekit_admin.configured", return_value=True), \
            patch("app.app.services.livekit_admin.participants", return_value=in_room), \
            patch("app.app.services.livekit_admin.remove_participant", side_effect=remove):
        assert client.post(f"/projects/{pid}/meetings/{mid}/revoke-link", headers=h).status_code == 200
        assert removed == [guest["identity"]]  # гость выведен, сотрудник и рекордер остались
        beat = client.post(f"/api/meetings/public/{token}/heartbeat", json={"identity": guest["identity"], "key": guest["presence_key"]})
        assert beat.status_code == 404  # ссылка отозвана
        removed.clear()
        from app.app.config import get_settings
        from app.app.db import SessionLocal
        from app.app.services import meetings

        db = SessionLocal()
        try:
            # гость вернулся по старому токену комнаты, ещё и чужак с подделанным именем — сторож выводит обоих
            in_room.append({"identity": "guest:stranger"})
            meetings.enforce_room_members(db, get_settings())
        finally:
            db.close()
        assert sorted(removed) == sorted([guest["identity"], "guest:stranger"])
    live = client.get(f"/projects/{pid}/meetings/live", headers=h).json()
    assert live and "Гость" not in live[0]["people"]


def test_regenerated_link_removes_guests_of_old_link(client, manager_token):
    h, pid, mid, token = _live(client, manager_token)
    guest = client.post(f"/api/meetings/public/{token}/join", json={"display_name": "Гость", "guest_id": "g1"}).json()
    with patch("app.app.services.livekit_admin.configured", return_value=True), \
            patch("app.app.services.livekit_admin.participants", return_value=[{"identity": guest["identity"]}]), \
            patch("app.app.services.livekit_admin.remove_participant", return_value=True) as remove:
        new = client.post(f"/projects/{pid}/meetings/{mid}/regenerate-link", headers=h).json()
    remove.assert_called_once()
    assert client.post(f"/api/meetings/public/{token}/join", json={"display_name": "Гость", "guest_id": "g1"}).status_code == 404
    again = client.post(f"/api/meetings/public/{new['public_token']}/join", json={"display_name": "Гость", "guest_id": "g1"})
    assert again.status_code == 200 and again.json()["identity"] != guest["identity"]


def test_room_token_is_short_and_room_is_created_by_portal(client, manager_token):
    from app.app.config import get_settings
    from app.app.services import meetings

    settings = get_settings().model_copy(update={"livekit_url": "wss://x/livekit", "livekit_api_key": "k", "livekit_api_secret": "s" * 32})
    token = meetings._livekit_jwt(settings, "primaryanalitics-x", "guest:1", "Гость", can_publish=True)
    claims = jwt.get_unverified_claims(token)
    assert claims["exp"] - claims["nbf"] == meetings.LIVEKIT_TOKEN_TTL_MINUTES * 60 == 1800
    with patch("app.app.services.livekit_admin.ensure_room", return_value=True) as ensure:
        h, pid, mid, _token = _live(client, manager_token)
        client.post(f"/projects/{pid}/meetings/{mid}/join", headers=h)
    assert ensure.call_count == 2  # при старте и при входе: комнату создаёт только портал


def test_heartbeat_does_not_revive_after_end(client, manager_token):
    h, pid, mid, token = _live(client, manager_token)
    guest = client.post(f"/api/meetings/public/{token}/join", json={"display_name": "Гость", "guest_id": "g1"}).json()
    client.post(f"/projects/{pid}/meetings/{mid}/end", headers=h)
    beat = client.post(f"/api/meetings/public/{token}/heartbeat", json={"identity": guest["identity"], "key": guest["presence_key"]})
    assert beat.status_code == 404


# --- 4. вход в портал продлевается, пока сотрудник в созвоне ------------------------------------------------------------

def _token_with(manager_token, **changes):
    from app.app.config import get_settings

    secret = get_settings().secret_key
    claims = jwt.decode(manager_token, secret, algorithms=["HS256"])
    claims.update(changes)
    return jwt.encode(claims, secret, algorithm="HS256")


def _beat(client, pid, mid, token, identity, cookie=False):
    if cookie:
        client.cookies.set("primary_analitics_session", token)
    else:
        client.cookies.clear()
    return client.post(f"/projects/{pid}/meetings/{mid}/heartbeat", json={"identity": identity}, headers=_auth(token))


def test_session_is_renewed_during_call_up_to_one_day(client, manager_token):
    from app.app.config import get_settings

    h, pid, mid, _ = _live(client, manager_token)
    staff = client.post(f"/projects/{pid}/meetings/{mid}/join", headers=h).json()
    now = int(datetime.now(timezone.utc).timestamp())
    assert _beat(client, pid, mid, manager_token, staff["identity"]).status_code == 204  # до конца входа далеко

    soon = _token_with(manager_token, exp=now + 20 * 60, li=now - 7 * 3600)
    r = _beat(client, pid, mid, soon, staff["identity"], cookie=True)
    assert r.status_code == 200
    fresh = jwt.decode(r.json()["access_token"], get_settings().secret_key, algorithms=["HS256"])
    old = jwt.decode(soon, get_settings().secret_key, algorithms=["HS256"])
    assert fresh["li"] == now - 7 * 3600 and fresh["exp"] > now + 7 * 3600  # продлён на полную сессию, момент входа тот же
    assert {k: fresh.get(k) for k in ("sub", "role", "sv", "pv", "pp", "pf")} == {k: old.get(k) for k in ("sub", "role", "sv", "pv", "pp", "pf")}
    assert "primary_analitics_session" in r.headers.get("set-cookie", "")

    near_cap = _token_with(manager_token, exp=now + 20 * 60, li=now - 23 * 3600 - 30 * 60)
    capped = _beat(client, pid, mid, near_cap, staff["identity"])
    assert capped.status_code == 200 and "set-cookie" not in capped.headers  # без cookie в запросе — cookie не ставим
    capped_exp = jwt.decode(capped.json()["access_token"], get_settings().secret_key, algorithms=["HS256"])["exp"]
    assert capped_exp <= now - 23 * 3600 - 30 * 60 + 24 * 3600 + 1  # не дальше суток от входа

    over = _token_with(manager_token, exp=now + 20 * 60, li=now - 24 * 3600 - 60)
    assert _beat(client, pid, mid, over, staff["identity"]).status_code == 204  # сутки прошли — больше не продлеваем


def test_renewal_only_inside_a_live_meeting(client, manager_token):
    h, pid, mid, _ = _live(client, manager_token)
    staff = client.post(f"/projects/{pid}/meetings/{mid}/join", headers=h).json()
    client.post(f"/projects/{pid}/meetings/{mid}/end", headers=h)
    now = int(datetime.now(timezone.utc).timestamp())
    soon = _token_with(manager_token, exp=now + 20 * 60)
    assert _beat(client, pid, mid, soon, staff["identity"]).status_code == 404  # встреча завершена — продления нет


# --- 5–8. одновременный вход, ограничения ссылки, имена, чужой уход ------------------------------------------------------

def test_simultaneous_join_of_one_participant_is_not_an_error(client, manager_token):
    from app.app.db import SessionLocal
    from app.app.models.meeting import Meeting
    from app.app.services import meetings

    _h, _pid, mid, _token = _live(client, manager_token)
    a, b = SessionLocal(), SessionLocal()
    try:
        identity = meetings.guest_identity(a.get(Meeting, mid).public_token_hash, "same")
        meetings._commit_participant(a, lambda: meetings._upsert_guest(a, a.get(Meeting, mid), identity, "Гость"))
        # вторая вкладка не видела строку на момент проверки: её вставка упирается в уникальность и повторяется как обновление
        meetings._commit_participant(b, lambda: b.add(meetings.MeetingParticipant(
            meeting_id=mid, identity=identity, display_name="Гость", participant_type="guest"))
            if not getattr(b, "_tried", False) and not setattr(b, "_tried", True)
            else meetings._upsert_guest(b, b.get(Meeting, mid), identity, "Гость 2"))
        rows = a.query(meetings.MeetingParticipant).filter_by(meeting_id=mid, identity=identity).all()
        a.expire_all()
        assert len(rows) == 1
    finally:
        a.close()
        b.close()


def test_guest_link_has_join_and_size_limits(client, manager_token, monkeypatch):
    from app.app.services import meetings

    _h, _pid, _mid, token = _live(client, manager_token)
    monkeypatch.setattr(meetings, "GUESTS_PER_MEETING", 5)
    codes = [client.post(f"/api/meetings/public/{token}/join", json={"display_name": f"Гость {i}", "guest_id": f"g{i}"}).status_code
             for i in range(7)]
    assert codes == [200] * 5 + [429, 429]
    again = client.post(f"/api/meetings/public/{token}/join", json={"display_name": "Гость 1", "guest_id": "g1"})
    assert again.status_code == 200  # вернувшийся гость (обрыв связи) в лимиты не упирается

    meetings.GUEST_JOIN_LIMITER.reset()
    monkeypatch.setattr(meetings, "GUESTS_PER_MEETING", 1000)
    _h2, _pid2, _mid2, token2 = _live(client, manager_token, name="Частота")
    burst = [client.post(f"/api/meetings/public/{token2}/join", json={"display_name": f"Бот {i}", "guest_id": f"b{i}"}).status_code
             for i in range(meetings.GUEST_JOINS_PER_MINUTE + 2)]
    assert burst.count(200) == meetings.GUEST_JOINS_PER_MINUTE and burst[-1] == 429
    assert meetings.GUESTS_PER_MEETING == 1000 and meetings.GUEST_JOINS_PER_MINUTE == 30


def test_guest_cannot_take_staff_name(client, manager_token):
    from app.app.db import SessionLocal
    from app.app.models.user import User
    from app.app.models.user_profile import UserProfile

    db = SessionLocal()
    try:
        user = db.query(User).filter_by(name="Manager").one()
        profile = db.get(UserProfile, user.id) or UserProfile(user_id=user.id)
        profile.first_name, profile.last_name = "Анна", "Ёлкина"
        db.merge(profile)
        db.commit()
    finally:
        db.close()
    _h, _pid, _mid, token = _live(client, manager_token)
    for name in ("Анна Ёлкина", "  анна   елкина ", "Ёлкина Анна", "manager"):
        r = client.post(f"/api/meetings/public/{token}/join", json={"display_name": name, "guest_id": "g"})
        assert r.status_code == 409 and r.json()["detail"] == "Name is taken by a staff member", name
    assert client.post(f"/api/meetings/public/{token}/join", json={"display_name": "Анна Ёлкина-Петрова", "guest_id": "g"}).status_code == 200


def test_guest_cannot_mark_another_guest_gone(client, manager_token):
    h, pid, _mid, token = _live(client, manager_token)
    one = client.post(f"/api/meetings/public/{token}/join", json={"display_name": "Первый", "guest_id": "a"}).json()
    two = client.post(f"/api/meetings/public/{token}/join", json={"display_name": "Второй", "guest_id": "b"}).json()
    for key in (None, one["presence_key"], "0" * 32):
        r = client.post(f"/api/meetings/public/{token}/leave", json={"identity": two["identity"], "key": key})
        assert r.status_code == 403
    assert "Второй" in client.get(f"/projects/{pid}/meetings/live", headers=h).json()[0]["people"]
    own = client.post(f"/api/meetings/public/{token}/leave", json={"identity": two["identity"], "key": two["presence_key"]})
    assert own.status_code == 204


# --- 9–11. признак записи, лёгкий опрос, список встреч -------------------------------------------------------------------

def test_room_poll_is_light_and_reports_recording(client, manager_token):
    h, pid, mid, token = _live(client, manager_token)
    client.post(f"/projects/{pid}/meetings/{mid}/join", headers=h)
    with patch("app.app.services.meeting_analyze.analyzable_tracks", side_effect=AssertionError("диск не читаем")), \
            patch("app.app.services.meeting_analyze.read_analyze", side_effect=AssertionError("диск не читаем")), \
            patch("app.app.services.livekit_admin.configured", return_value=True), \
            patch("app.app.services.livekit_admin.participants",
                  return_value=[{"identity": "member:1"}, {"identity": "primaryanalitics-dfn"}]):
        state = client.get(f"/projects/{pid}/meetings/{mid}/state", headers=h).json()
        assert state == {"status": "live", "ended": False, "recording": True}
        assert client.get(f"/api/meetings/public/{token}").json()["recording"] is True
        listed = client.get(f"/projects/{pid}/meetings", headers=h).json()  # идущая встреча: диск тоже не читается
        assert listed[0]["analyze_status"] == "none"
    with patch("app.app.services.livekit_admin.configured", return_value=True), \
            patch("app.app.services.livekit_admin.participants", return_value=[{"identity": "member:1"}]):
        assert client.get(f"/projects/{pid}/meetings/{mid}/state", headers=h).json()["recording"] is False  # рекордера нет


def test_voice_recorder_writes_heartbeat(tmp_path, monkeypatch):
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parents[3] / "tools" / "livekit" / "voice_cleaner.py"
    spec = importlib.util.spec_from_file_location("voice_cleaner_under_test", path)
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except ImportError:
        pytest.skip("нет библиотеки livekit-rtc рекордера")
    monkeypatch.setattr(module, "_data_dir", lambda: tmp_path)
    module._touch_heartbeat()
    stamp = float((tmp_path / "locks" / "voice_cleaner.heartbeat").read_text(encoding="utf-8"))
    assert abs(stamp - datetime.now(timezone.utc).timestamp()) < 5


def test_stale_voice_recorder_is_restarted(tmp_path, monkeypatch):
    from app.app.services import edge_runtime

    settings = edge_runtime.get_settings()
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    monkeypatch.setattr(settings, "meeting_voice_server", True)
    (tmp_path / "locks").mkdir()
    (tmp_path / "locks" / "voice_cleaner.pid").write_text("4242", encoding="utf-8")
    (tmp_path / "locks" / "voice_cleaner.heartbeat").write_text(str(int(datetime.now(timezone.utc).timestamp()) - 600), encoding="utf-8")
    killed: list[int] = []
    monkeypatch.setattr(edge_runtime, "edge_disabled", lambda: False)
    monkeypatch.setattr(edge_runtime, "VOICE_PY", tmp_path / "py.exe")
    monkeypatch.setattr(edge_runtime, "VOICE_CLEANER", tmp_path / "vc.py")
    (tmp_path / "py.exe").write_text("", encoding="utf-8")
    (tmp_path / "vc.py").write_text("", encoding="utf-8")
    monkeypatch.setattr(edge_runtime, "_pid_running", lambda pid: True)
    monkeypatch.setattr(edge_runtime, "_wait_port", lambda *a, **k: True)
    monkeypatch.setattr(edge_runtime, "_kill_pid_tree", lambda pid: killed.append(pid))

    class _Proc:
        pid = 5151

        def poll(self):
            return None

    monkeypatch.setattr(edge_runtime.subprocess, "Popen", lambda *a, **k: _Proc())
    monkeypatch.setattr(edge_runtime.time, "sleep", lambda *_: None)
    assert edge_runtime.ensure_voice_cleaner() == "started" and killed == [4242]
    (tmp_path / "locks" / "voice_cleaner.heartbeat").write_text(str(int(datetime.now(timezone.utc).timestamp())), encoding="utf-8")
    assert edge_runtime.ensure_voice_cleaner() == "already"


def test_meetings_list_shows_when_and_who(client, manager_token):
    h, pid, mid, token = _live(client, manager_token)
    client.post(f"/api/meetings/public/{token}/join", json={"display_name": "Гость Иван", "guest_id": "g"})
    client.post(f"/projects/{pid}/meetings/{mid}/join", headers=h)
    row = client.get(f"/projects/{pid}/meetings", headers=h).json()[0]
    assert row["started_at"] and row["people"][0] == "Гость Иван" and len(row["people"]) == 2
