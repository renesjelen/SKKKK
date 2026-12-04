from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Annotated
from urllib.parse import quote

from fastapi import Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy import event
from sqlalchemy.orm import Session, object_session
from sqlalchemy.orm.attributes import set_committed_value

from app.app.config import Settings, get_settings
from app.app.db import get_db
from app.app.models.user import User
security = HTTPBearer(auto_error=False)

SESSION_COOKIE_NAME = "primary_analitics_session"


VALID_ROLES = frozenset({"admin", "manager", "user"})


def create_access_token(
    settings: Settings,
    user: User,
    role: str | None = None,
    *,
    pv: int | None = None,
    pp: bool | None = None,
    pf: bool | None = None,
    sv: int | None = None,
    li: int | None = None,
    expires_at: datetime | None = None,
) -> str:
    """Роль сессии — выбранная при входе (Login_roles); в БД общей учётки не перезаписывается.

    `pv` — версия личного пароля логина на момент входа, `pp` — личный пароль / шаг N/A пройден,
    `pf` — карточка заполнена, `sv` — глобальная версия сессий (см. `_check_session_gates`).
    `li` — момент входа по паролю (секунды): продление во время созвона его переносит, новый вход ставит заново.
    """
    from app.app.services.session_version import current as current_session_version

    now = datetime.now(timezone.utc)
    expire = expires_at or (now + timedelta(minutes=settings.jwt_expire_minutes))
    payload = {
        "sub": str(user.id),
        "role": role or user.role,
        "exp": expire,
        "li": int(li) if li is not None else int(now.timestamp()),
        "sv": int(sv) if sv is not None else current_session_version(),
    }
    if pv is not None:
        payload["pv"] = int(pv)
    if pp is not None:
        payload["pp"] = bool(pp)
    if pf is not None:
        payload["pf"] = bool(pf)
    token = jwt.encode(payload, settings.secret_key, algorithm="HS256")
    return token if isinstance(token, str) else token.decode("utf-8")


def decode_token(settings: Settings, token: str) -> dict:
    return jwt.decode(token, settings.secret_key, algorithms=["HS256"])


SESSION_RENEW_BEFORE_MIN = 60  # продлеваем вход, когда до конца сессии осталось меньше часа
SESSION_RENEW_MAX_HOURS = 24  # дольше суток от входа по паролю не продлеваем даже в созвоне (решение владельца 2026-11-13)


def renew_session_if_due(request: Request, settings: Settings, user: User) -> str | None:
    """Новый токен сессии с теми же признаками (роль, версии пароля и сессий), если текущий скоро истечёт; иначе None.

    Вызывается только из отметки присутствия в идущей встрече. Версии (`pv`, `sv`) переносятся как есть, поэтому смена
    личного пароля и общий сброс сессий по-прежнему завершают вход: продление не обходит эти проверки."""
    auth = request.headers.get("authorization") or ""
    raw = auth[7:].strip() if auth.lower().startswith("bearer ") else request.cookies.get(SESSION_COOKIE_NAME)
    if not raw:
        return None
    try:
        claims = decode_token(settings, raw)
    except Exception:  # noqa: BLE001
        return None
    now = datetime.now(timezone.utc).timestamp()
    exp = float(claims.get("exp") or 0)
    if (exp - now) / 60 > SESSION_RENEW_BEFORE_MIN:
        return None
    # Момент входа: в токенах до этой правки его нет — считаем от срока (вход = срок − длина сессии)
    login_at = int(claims.get("li") or (exp - int(settings.jwt_expire_minutes) * 60))
    cap = login_at + SESSION_RENEW_MAX_HOURS * 3600
    new_exp = min(now + int(settings.jwt_expire_minutes) * 60, cap)
    if new_exp <= exp + 60:
        return None  # предел суток достигнут: дальше вход истечёт, человек войдёт заново после созвона
    return create_access_token(settings, user, role=claims.get("role"), pv=claims.get("pv"), pp=claims.get("pp"),
                               pf=claims.get("pf"), sv=claims.get("sv"), li=login_at,
                               expires_at=datetime.fromtimestamp(new_exp, timezone.utc))


def _cookie_secure(request: Request) -> bool:
    if request.url.scheme == "https":
        return True
    proto = request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
    return proto == "https"


def set_session_cookie(response: Response, request: Request, settings: Settings, token: str) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=int(settings.jwt_expire_minutes) * 60,
        httponly=True,
        samesite="lax",
        secure=_cookie_secure(request),
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE_NAME, path="/")


def _check_session_gates(settings: Settings, user: User, payload: dict) -> None:
    """Сессия действительна, пока совпадают `sv` (глобальная) и при необходимости `pv`.

    Роль ``user`` (заказчик) без личного пароля: проверяем только ``sv``, ``pp``/``pf`` и карточку.
    Смена/сброс личного пароля сотрудника или bump ``session_version`` → 401.
    """
    from app.app.services.session_version import current as current_session_version

    if int(payload.get("sv") or 0) != current_session_version():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")

    session_role = payload.get("role") or user.role
    customer = session_role == "user"

    if settings.personal_password == "off":
        return

    required = settings.personal_password == "required"
    if required and not (payload.get("pp") and payload.get("pf")):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")

    if not customer:
        from app.app.services.personal_password import current_version

        if int(payload.get("pv") or 0) != current_version(user.name):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")

    if required:
        from app.app.services.user_profile import get_profile, is_complete

        db = object_session(user)
        if db is not None and not is_complete(get_profile(db, user.id)):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")


def _user_from_access_token(db: Session, settings: Settings, token: str) -> User:
    try:
        payload = decode_token(settings, token)
        user_id = int(payload["sub"])
    except (JWTError, KeyError, ValueError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token") from None
    if payload.get("purpose"):
        # Пропуск на шаг 2 входа подписан тем же ключом, но сессией не является.
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    _check_session_gates(settings, user, payload)
    session_role = payload.get("role")
    if session_role in VALID_ROLES and session_role != user.role:
        # Только на время запроса: committed_value не помечает поле изменённым.
        set_committed_value(user, "role", session_role)
        db.info.setdefault("session_roles", {})[user.id] = session_role
    return user


@event.listens_for(User, "refresh")
@event.listens_for(User, "load")
def _reapply_session_role(target, *_args):
    """commit() в середине запроса перечитывает User из БД — вернуть роль сессии."""
    session = object_session(target)
    role = session.info.get("session_roles", {}).get(target.id) if session is not None else None
    if role and target.role != role:
        set_committed_value(target, "role", role)


def get_current_user(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(security)],
) -> User:
    # Bearer, if sent, wins and must be valid — do not fall back to cookie
    # (tampered Authorization must stay 401 even when a good cookie exists).
    if creds is not None:
        return _user_from_access_token(db, settings, creds.credentials)
    cookie = request.cookies.get(SESSION_COOKIE_NAME)
    if cookie:
        return _user_from_access_token(db, settings, cookie)
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")


def safe_return_path(raw: str | None) -> str | None:
    """Адрес этой вкладки портала. Чужой сайт и сама страница входа не подходят."""
    if raw is None:
        return None
    text = raw.strip()
    if len(text) > 2000 or not text.startswith("/") or text.startswith("//") or text.startswith("/\\"):
        return None
    if any(ch in text for ch in ("\\", "\n", "\r", "\t", " ")):
        return None
    lowered = text.lower()
    if "://" in text or "%5c" in lowered or "%2f%2f" in lowered or "%0a" in lowered or "%0d" in lowered:
        return None
    path = text.split("?", 1)[0].split("#", 1)[0]
    if path == "/login" or path.startswith("/login/"):
        return None
    return text


def login_location(request: Request) -> str:
    """Куда увести вкладку без сессии, сохранив её текущую страницу в next."""
    target = request.url.path or "/"
    if request.url.query:
        target = f"{target}?{request.url.query}"
    safe = safe_return_path(target)
    if not safe:
        return "/login"
    return "/login?next=" + quote(safe, safe="")


def require_html_user(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(security)],
) -> User:
    """HTML shells: no session → 302 /login?next=<эта страница> (not a JSON 401)."""
    try:
        return get_current_user(request, db, settings, creds)
    except HTTPException as exc:
        if exc.status_code == status.HTTP_401_UNAUTHORIZED:
            raise HTTPException(
                status_code=status.HTTP_302_FOUND,
                detail="Not authenticated",
                headers={"Location": login_location(request)},
            ) from exc
        raise


def require_role(*roles: str):
    def _dep(user: Annotated[User, Depends(get_current_user)]) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")
        return user

    return _dep
