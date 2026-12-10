from pydantic import EmailStr
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.models.user import UserModel
from app.schemas.user import UserCreate

DUMMY_PASSWORD_HASH = hash_password("dummy-password")


def create(
    db: Session,
    email: EmailStr,
    password: str,
) -> UserModel:
    new_user = UserCreate(email=email, password=password)
    user = UserModel(
        email=new_user.email,
        password_hashed=hash_password(new_user.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate(db: Session, email: EmailStr, password: str) -> UserModel | None:
    user = db.query(UserModel).filter(UserModel.email == email).first()
    if user is None:
        verify_password(password, DUMMY_PASSWORD_HASH)
        return None
    if not verify_password(password, user.password_hashed):
        return None
    return user

