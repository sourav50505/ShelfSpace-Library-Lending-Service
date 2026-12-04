
# ==================================================
# WEEK 3 AUTHENTICATION UTILITIES
# ==================================================

import os as _os
from datetime import datetime as _datetime
from datetime import timedelta as _timedelta
from datetime import timezone as _timezone

import jwt as _jwt
from jwt import InvalidTokenError as _InvalidTokenError
from pwdlib import PasswordHash as _PasswordHash


_password_hasher = _PasswordHash.recommended()

_JWT_SECRET = _os.getenv(
    "JWT_SECRET_KEY",
    "shelfspace-development-secret-change-before-deployment"
)

_JWT_ALGORITHM = "HS256"

_ACCESS_TOKEN_MINUTES = int(
    _os.getenv("ACCESS_TOKEN_MINUTES", "60")
)


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    try:
        return _password_hasher.verify(password, hashed_password)
    except Exception:
        return False


def create_access_token(user_id) -> str:
    now = _datetime.now(_timezone.utc)

    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + _timedelta(
            minutes=_ACCESS_TOKEN_MINUTES
        )
    }

    return _jwt.encode(
        payload,
        _JWT_SECRET,
        algorithm=_JWT_ALGORITHM
    )


def decode_access_token(token: str):
    try:
        payload = _jwt.decode(
            token,
            _JWT_SECRET,
            algorithms=[_JWT_ALGORITHM]
        )

        return payload.get("sub")

    except _InvalidTokenError:
        return None

