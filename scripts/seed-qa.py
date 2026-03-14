#!/usr/bin/env python3
"""Seed QA test accounts into the database.

Idempotent: skips accounts that already exist.
Run from project root: python3 scripts/seed-qa.py
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from backend.core.config import get_settings
from backend.core.models import User
from backend.core.security import hash_password

QA_ACCOUNTS = [
    {"email": "qa-user@aetharis.test", "password": "QaTest2026!", "role": "user"},
    {"email": "qa-premium@aetharis.test", "password": "QaTest2026!", "role": "premium"},
    {"email": "qa-admin@aetharis.test", "password": "QaTest2026!", "role": "admin"},
    {
        "email": "qa-inactive@aetharis.test",
        "password": "QaTest2026!",
        "role": "user",
        "is_active": False,
    },
    {
        "email": "qa-pending@aetharis.test",
        "password": "QaTest2026!",
        "role": "user",
        "deletion_requested_at": datetime.now(UTC),
    },
]


async def seed() -> None:
    settings = get_settings()
    engine = create_async_engine(settings.database_url)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with session_factory() as session:
        for account in QA_ACCOUNTS:
            email = account["email"]
            result = await session.execute(select(User).where(User.email == email))
            existing = result.scalar_one_or_none()

            if existing:
                print(f"[SKIP] {email} (already exists)")
                continue

            user = User(
                email=email,
                hashed_password=hash_password(account["password"]),
                role=account["role"],
                is_active=account.get("is_active", True),
                consented_at=datetime.now(UTC),
            )
            if "deletion_requested_at" in account:
                user.deletion_requested_at = account["deletion_requested_at"]

            session.add(user)
            await session.commit()
            state = "active"
            if not account.get("is_active", True):
                state = "inactive"
            elif "deletion_requested_at" in account:
                state = "pending-deletion"
            print(f"[OK] {email} ({account['role']}, {state})")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
