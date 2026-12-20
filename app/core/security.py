from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

SECRET_KEY = settings.secret_key
ACCESS_TOKEN_COOKIE_NAME = "access_token"
ACCESS_TOKEN_TTL_MINUTES = 15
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
        expire = datetime.now(UTC) + timedelta(minutes=ACCESS_TOKEN_TTL_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=settings.algorithm)
    return encoded_jwt


def decode_access_token(token):
    return jwt.decode(token, SECRET_KEY, algorithms=[settings.algorithm])
