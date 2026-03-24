"""Security utilities: password hashing, JWT tokens, API keys."""

import hashlib
import hmac
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt
from jwt.exceptions import PyJWTError

ALGORITHM = "HS256"
DEFAULT_ACCESS_EXPIRE = timedelta(minutes=15)
DEFAULT_REFRESH_EXPIRE = timedelta(days=7)


def hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a bcrypt hash."""
    try:
        return bcrypt.checkpw(plain_password.encode(), hashed_password.encode())
    except (ValueError, TypeError):
        return False


def create_access_token(
    subject: str,
    secret_key: str,
    *,
    expires_delta: timedelta | None = None,
    role: str | None = None,
    user_id: str | None = None,
) -> str:
    """Create a JWT access token with unique JTI for revocation."""
    expire = datetime.now(UTC) + (expires_delta or DEFAULT_ACCESS_EXPIRE)
    payload: dict[str, object] = {
        "sub": subject,
        "exp": expire,
        "type": "access",
        "jti": str(uuid.uuid4()),
    }
    if role is not None:
        payload["role"] = role
    if user_id is not None:
        payload["user_id"] = user_id
    return jwt.encode(payload, secret_key, algorithm=ALGORITHM)


def create_refresh_token(
    subject: str,
    secret_key: str,
    *,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a JWT refresh token with unique JTI for revocation."""
    expire = datetime.now(UTC) + (expires_delta or DEFAULT_REFRESH_EXPIRE)
    payload = {"sub": subject, "exp": expire, "type": "refresh", "jti": str(uuid.uuid4())}
    return jwt.encode(payload, secret_key, algorithm=ALGORITHM)


def decode_token(token: str, secret_key: str) -> dict:
    """Decode and validate a JWT token. Raises PyJWTError on failure."""
    try:
        return jwt.decode(token, secret_key, algorithms=[ALGORITHM])
    except PyJWTError:
        raise


def generate_api_key() -> str:
    """Generate an API key with 'ak_' prefix + 32 hex characters."""
    return f"ak_{secrets.token_hex(16)}"


def hash_api_key(key: str) -> str:
    """Hash an API key using SHA-256 (deterministic)."""
    return hashlib.sha256(key.encode()).hexdigest()


def verify_api_key(key: str, key_hash: str) -> bool:
    """Verify an API key against its SHA-256 hash (timing-safe)."""
    return hmac.compare_digest(hash_api_key(key), key_hash)
