from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.login_rate_limit import login_attempt_limiter
from app.core.security import create_access_token
from app.db.base import get_db
from app.models.user import UserModel
from app.schemas.user import Token, UserCreate, UserRead
from app.services import users
from app.utils.logger import logger

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
)
def register_user(
    data: UserCreate,
    db: Annotated[Session, Depends(get_db)],
) -> UserModel:
    try:
        return users.create(db, data.email, data.password)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered",
        ) from exc


@router.post("/login", response_model=Token)
def login_user(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: Annotated[Session, Depends(get_db)],
) -> Token:
    if not login_attempt_limiter.begin_attempt(form.username):
        logger.warning(
            "Login attempt rate limited",
            extra={"event": "auth.login.rate_limited"},
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts",
        )

    succeeded = None
    try:
        user = users.authenticate(db, form.username, form.password)
        if user is None:
            succeeded = False
            logger.warning(
                "Login failed",
                extra={"event": "auth.login.failed"},
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password",
                headers={"WWW-Authenticate": "Bearer"},
            )

        succeeded = True
        logger.info(
            "Login succeeded",
            extra={"event": "auth.login.success", "user_id": user.id},
        )
        return Token(
            access_token=create_access_token({"sub": str(user.id)}),
            token_type="bearer",
        )
    finally:
        login_attempt_limiter.finish_attempt(form.username, succeeded)
