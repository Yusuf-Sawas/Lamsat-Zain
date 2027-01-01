import os
import time
from collections import defaultdict, deque
from typing import Annotated

from dotenv import load_dotenv
from fastapi import Depends, HTTPException, Request, status
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

load_dotenv()
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
SECRET_KEY = os.getenv("SECRET_KEY", "")
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").strip().lower() == "true"
COOKIE_NAME = "lamsat_admin"
SESSION_MAX_AGE = 12 * 60 * 60
_serializer = URLSafeTimedSerializer(SECRET_KEY or "development-key-not-for-production")
_failed: dict[str, deque[float]] = defaultdict(deque)
_blocked_until: dict[str, float] = {}


def configuration_error() -> str | None:
    if not ADMIN_PASSWORD or len(ADMIN_PASSWORD) < 8:
        return "Set ADMIN_PASSWORD to a unique password of at least 8 characters."
    if not SECRET_KEY or len(SECRET_KEY) < 32 or SECRET_KEY == "development-key-not-for-production":
        return "Set SECRET_KEY to a unique random value of at least 32 characters."
    return None


def check_password_attempt(ip: str, password: str) -> bool:
    now = time.time()
    if _blocked_until.get(ip, 0) > now:
        return False
    attempts = _failed[ip]
    while attempts and now - attempts[0] > 10 * 60:
        attempts.popleft()
    if password and ADMIN_PASSWORD and password == ADMIN_PASSWORD:
        _failed.pop(ip, None)
        _blocked_until.pop(ip, None)
        return True
    attempts.append(now)
    if len(attempts) >= 5:
        _blocked_until[ip] = now + 10 * 60
        _failed.pop(ip, None)
    return False


def create_session_token() -> str:
    return _serializer.dumps({"role": "admin"})


def is_authenticated(request: Request) -> bool:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return False
    try:
        return _serializer.loads(token, max_age=SESSION_MAX_AGE).get("role") == "admin"
    except (BadSignature, SignatureExpired):
        return False


async def require_admin(request: Request) -> None:
    if not is_authenticated(request):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="يلزم تسجيل الدخول")


AdminRequired = Annotated[None, Depends(require_admin)]
