from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.csrf import (
    CSRF_COOKIE_NAME,
    create_csrf_token,
    is_valid_csrf_token,
    require_csrf_token,
)
from app.core.deps import get_current_user_id
from app.core.login_rate_limit import login_attempt_limiter
from app.core.security import (
    ACCESS_TOKEN_COOKIE_NAME,
    ACCESS_TOKEN_TTL_MINUTES,
    create_access_token,
)
from app.db.base import get_db
from app.models.user import UserModel
from app.schemas.user import UserCreate, UserRead
from app.services import users
from app.utils.logger import logger

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/csrf")
def issue_csrf_token(request: Request, response: Response) -> dict[str, str]:
    csrf_token = request.cookies.get(CSRF_COOKIE_NAME, "")
    if not csrf_token or not is_valid_csrf_token(csrf_token):
        csrf_token = create_csrf_token()
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=True,
        secure=True,
        samesite="lax",
        path="/",
    )
    return {"csrf_token": csrf_token}


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf_token)],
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


@router.post("/login", response_model=UserRead)
def login_user(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    csrf_token: Annotated[str, Depends(require_csrf_token)],
) -> UserModel:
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
            )

        succeeded = True
        logger.info(
            "Login succeeded",
            extra={"event": "auth.login.success", "user_id": user.id},
        )
        access_token = create_access_token({"sub": str(user.id), "csrf": csrf_token})
        response.set_cookie(
            key=ACCESS_TOKEN_COOKIE_NAME,
            value=access_token,
            max_age=ACCESS_TOKEN_TTL_MINUTES * 60,
            httponly=True,
            secure=True,
            samesite="lax",
            path="/",
        )
        return user
    finally:
        login_attempt_limiter.finish_attempt(form.username, succeeded)


@router.get("/me", response_model=UserRead)
def get_current_user(
    user_id: Annotated[int, Depends(get_current_user_id)],
    db: Annotated[Session, Depends(get_db)],
) -> UserModel:
    user = db.get(UserModel, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
        )
    return user


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_csrf_token)],
)
def logout_user(response: Response) -> Response:
    response.status_code = status.HTTP_204_NO_CONTENT
    response.delete_cookie(
        key=ACCESS_TOKEN_COOKIE_NAME,
        path="/",
        secure=True,
        httponly=True,
        samesite="lax",
    )
    response.delete_cookie(
        key=CSRF_COOKIE_NAME,
        path="/",
        secure=True,
        httponly=True,
        samesite="lax",
    )
    return response
