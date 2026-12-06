"""JWT + password hashing helpers.

passlib[bcrypt] and PyJWT are soft dependencies — the backend starts and
returns a clear error at registration/login time if they are missing, rather
than failing to import at startup.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Password hashing
# ---------------------------------------------------------------------------

try:
    from passlib.context import CryptContext  # type: ignore

    _pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

    def hash_password(plain: str) -> str:
        return _pwd_context.hash(plain)

    def verify_password(plain: str, hashed: str) -> bool:
        return _pwd_context.verify(plain, hashed)

except ImportError:  # pragma: no cover
    logger.warning(
        "passlib[bcrypt] not installed — falling back to PBKDF2-SHA256 "
        "password hashing. Run `pip install passlib[bcrypt]` for production."
    )

    _ITERATIONS = 600_000

    def hash_password(plain: str) -> str:  # type: ignore[misc]
        salt = secrets.token_hex(16)
        digest = hashlib.pbkdf2_hmac("sha256", plain.encode(), salt.encode(), _ITERATIONS)
        return f"pbkdf2:{salt}:{digest.hex()}"

    def verify_password(plain: str, hashed: str) -> bool:  # type: ignore[misc]
        try:
            _, salt, stored = hashed.split(":", 2)
        except ValueError:
            return False
        digest = hashlib.pbkdf2_hmac("sha256", plain.encode(), salt.encode(), _ITERATIONS)
        return hmac.compare_digest(digest.hex(), stored)


# ---------------------------------------------------------------------------
# JWT tokens
# ---------------------------------------------------------------------------

try:
    import jwt as _jwt  # PyJWT

    def create_access_token(user_id: int, expires_delta: Optional[timedelta] = None) -> str:
        from app.core.config import settings

        expire = datetime.now(timezone.utc) + (
            expires_delta or timedelta(hours=settings.JWT_ACCESS_TOKEN_EXPIRE_HOURS)
        )
        payload = {"sub": str(user_id), "exp": expire}
        return _jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")

    def decode_access_token(token: str) -> Optional[int]:
        from app.core.config import settings

        try:
            payload = _jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
            return int(payload["sub"])
        except (_jwt.PyJWTError, KeyError, ValueError):
            return None

except ImportError:  # pragma: no cover
    import base64
    import json
    import struct

    logger.warning(
        "PyJWT not installed — using minimal pure-Python HMAC-SHA256 JWT fallback. "
        "Run `pip install PyJWT` for production."
    )

    def _b64url(data: bytes) -> str:
        return base64.urlsafe_b64encode(data).rstrip(b"=").decode()

    def _b64url_decode(s: str) -> bytes:
        pad = 4 - len(s) % 4
        return base64.urlsafe_b64decode(s + "=" * (pad % 4))

    def create_access_token(user_id: int, expires_delta: Optional[timedelta] = None) -> str:  # type: ignore[misc]
        from app.core.config import settings

        expire = datetime.now(timezone.utc) + (
            expires_delta or timedelta(hours=settings.JWT_ACCESS_TOKEN_EXPIRE_HOURS)
        )
        header = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
        payload_data = {"sub": str(user_id), "exp": int(expire.timestamp())}
        payload = _b64url(json.dumps(payload_data).encode())
        signing_input = f"{header}.{payload}".encode()
        sig = hmac.new(settings.SECRET_KEY.encode(), signing_input, hashlib.sha256).digest()
        return f"{header}.{payload}.{_b64url(sig)}"

    def decode_access_token(token: str) -> Optional[int]:  # type: ignore[misc]
        from app.core.config import settings

        try:
            parts = token.split(".")
            if len(parts) != 3:
                return None
            header, payload_b64, sig_b64 = parts
            signing_input = f"{header}.{payload_b64}".encode()
            expected_sig = hmac.new(
                settings.SECRET_KEY.encode(), signing_input, hashlib.sha256
            ).digest()
            if not hmac.compare_digest(_b64url_decode(sig_b64), expected_sig):
                return None
            payload_data = json.loads(_b64url_decode(payload_b64))
            if payload_data.get("exp", 0) < datetime.now(timezone.utc).timestamp():
                return None
            return int(payload_data["sub"])
        except Exception:
            return None
