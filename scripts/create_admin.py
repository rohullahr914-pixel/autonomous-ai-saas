from __future__ import annotations

import asyncio

from sqlalchemy import select

from packages.core.config import get_settings
from packages.core.db import AsyncSessionLocal
from packages.core.models import User, UserRole
from packages.core.security import hash_password


async def main() -> None:
    settings = get_settings()
    async with AsyncSessionLocal() as session:
        existing = (
            await session.execute(select(User).where(User.email == settings.default_admin_email.lower()))
        ).scalar_one_or_none()
        if existing:
            return
        user = User(
            email=settings.default_admin_email.lower(),
            full_name="Platform Admin",
            hashed_password=hash_password(settings.default_admin_password.get_secret_value()),
            role=UserRole.ADMIN,
            is_active=True,
        )
        session.add(user)
        await session.commit()


if __name__ == "__main__":
    asyncio.run(main())

