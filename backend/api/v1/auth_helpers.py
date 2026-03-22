"""Pure helper functions for auth.

Stateless (no I/O, no DB, no cache).
"""

import uuid
from datetime import UTC, datetime

from backend.core.exceptions import AuthenticationError
from backend.core.models import User


def build_dummy_user(email: str, newsletter_opt_in: bool) -> User:
    """Build a dummy User indistinguishable from a real registration (anti-enumeration).

    Stateless (no I/O, no DB, no cache).
    """
    now = datetime.now(UTC)
    return User(
        id=uuid.uuid4(),
        email=email,
        hashed_password="",
        role="user",
        is_active=True,
        created_at=now,
        consented_at=now,
        newsletter_opt_in=newsletter_opt_in,
    )


def validate_refresh_payload(payload: dict[str, object]) -> str:
    """Validate refresh token payload and extract email subject.

    Stateless (no I/O, no DB, no cache).
    Returns the email (sub claim).
    Raises AuthenticationError if payload is invalid.
    """
    if payload.get("type") != "refresh":
        raise AuthenticationError("Invalid token type")
    email = payload.get("sub")
    if not email or not isinstance(email, str):
        raise AuthenticationError("Invalid refresh token")
    return email
