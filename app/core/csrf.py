import hmac
import secrets
from hashlib import sha256

from fastapi import HTTPException, Request, status

from app.core.security import SECRET_KEY

CSRF_COOKIE_NAME = "csrf_token"
CSRF_HEADER_NAME = "X-CSRF-Token"


def create_csrf_token() -> str:
    nonce = secrets.token_urlsafe(32)
    signature = hmac.new(
        SECRET_KEY.encode(),
        f"csrf:{nonce}".encode(),
        sha256,
    ).hexdigest()
    return f"{nonce}.{signature}"


def is_valid_csrf_token(token: str) -> bool:
    try:
        nonce, signature = token.rsplit(".", maxsplit=1)
    except ValueError:
        return False

    expected = hmac.new(
        SECRET_KEY.encode(),
        f"csrf:{nonce}".encode(),
        sha256,
    ).hexdigest()
    return hmac.compare_digest(signature, expected)


def require_csrf_token(request: Request) -> str:
    cookie_token = request.cookies.get(CSRF_COOKIE_NAME, "")
    header_token = request.headers.get(CSRF_HEADER_NAME, "")
    if (
        not cookie_token
        or not header_token
        or not hmac.compare_digest(cookie_token, header_token)
        or not is_valid_csrf_token(cookie_token)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF validation failed",
        )
    return cookie_token
