from datetime import UTC, datetime, timedelta

import jwt
from fastapi.security import OAuth2PasswordBearer
from pwdlib import PasswordHash

from app.core.config import settings

SECRET_KEY = settings.secret_key
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)
password_hasher = PasswordHash.recommended()


def hash_password(plain):
    return password_hasher.hash(plain)


def verify_password(plain, hashed):
    return password_hasher.verify(plain, hashed)


def create_access_token(user_id, expires_delta=None):
    to_encode = user_id.copy()
    if expires_delta:
        expire = datetime.now(UTC) + expires_delta
    else:
        expire = datetime.now(UTC) + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=settings.algorithm)
    return encoded_jwt


def decode_access_token(token):
    return jwt.decode(token, SECRET_KEY, algorithms=[settings.algorithm])
