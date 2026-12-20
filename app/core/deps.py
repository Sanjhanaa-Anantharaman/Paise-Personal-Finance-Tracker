import hmac
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from jwt.exceptions import InvalidTokenError
from sqlalchemy.orm import Session

from app.core.csrf import require_csrf_token
from app.core.security import ACCESS_TOKEN_COOKIE_NAME, decode_access_token
from app.db.base import get_db
from app.models.user import UserModel


def get_current_user_id(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> int:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
    )

    token = request.cookies.get(ACCESS_TOKEN_COOKIE_NAME)
    if token is None:
        raise credentials_exception

    try:
        payload = decode_access_token(token)
        user_id = int(payload["sub"])
    except (InvalidTokenError, KeyError, TypeError, ValueError) as exc:
        raise credentials_exception from exc

    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        csrf_token = require_csrf_token(request)
        if not hmac.compare_digest(csrf_token, str(payload.get("csrf", ""))):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="CSRF validation failed",
            )

    if db.get(UserModel, user_id) is None:
        raise credentials_exception
    return user_id
