from __future__ import annotations

from functools import lru_cache

from redis.asyncio import Redis

from packages.core.config import get_settings


@lru_cache
def get_redis() -> Redis:
    settings = get_settings()
    return Redis.from_url(settings.redis_url, encoding="utf-8", decode_responses=True)


async def close_redis() -> None:
    await get_redis().aclose()

