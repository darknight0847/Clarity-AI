from datetime import datetime, timedelta, timezone
from typing import Optional
import os
import bcrypt
from jose import JWTError, jwt

# ── Configuration ────────────────────────────────────────────────────────────
# Read from .env — never hardcode secrets in source code
SECRET_KEY = os.getenv("JWT_SECRET_KEY", "826cea8d951e69bf9f833a2279e404977166cb09693e9c7ce344f8bcc476af89")
ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_HOURS = 8


# ── Password Hashing ─────────────────────────────────────────────────────────

def _hash_password(plain: str) -> bytes:
    """Returns a bcrypt hash of the plain-text password."""
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt())


def _verify_password(plain: str, hashed: bytes) -> bool:
    """Verifies a plain-text password against a stored bcrypt hash."""
    return bcrypt.checkpw(plain.encode("utf-8"), hashed)


# ── User Store ───────────────────────────────────────────────────────────────
# In production: replace this dict with a DB query.
USERS_DB = {
    "admin": {
        "username": "admin",
        "hashed_password": _hash_password("clarity2026"),
        "role": "sre_admin",
        "full_name": "SRE Admin"
    },
    "viewer": {
        "username": "viewer",
        "hashed_password": _hash_password("viewer123"),
        "role": "viewer",
        "full_name": "Read-Only Viewer"
    }
}


def authenticate_user(username: str, password: str) -> Optional[dict]:
    """
    Looks up the user and verifies their password.
    Returns the user dict on success, None on failure.
    """
    user = USERS_DB.get(username)
    if not user:
        return None
    if not _verify_password(password, user["hashed_password"]):
        return None
    return user


def create_access_token(data: dict) -> str:
    """
    Creates a signed JWT token encoding the provided payload.
    Adds an `exp` (expiry) claim automatically.
    """
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(hours=ACCESS_TOKEN_EXPIRE_HOURS)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str) -> dict:
    """
    Decodes and validates a JWT token.
    Raises JWTError if the signature is invalid or the token has expired.
    """
    return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
