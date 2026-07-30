from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from packages.core.agents.embeddings import embed_text
from packages.core.config import get_settings
from packages.core.models import MemoryEntry


@dataclass(frozen=True)
class MemorySearchResult:
    entry: MemoryEntry
    score: float


class MemoryStore:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(
        self,
        *,
        owner_user_id: uuid.UUID | None,
        namespace: str,
        content: str,
        metadata: dict[str, Any] | None = None,
    ) -> MemoryEntry:
        entry = MemoryEntry(
            owner_user_id=owner_user_id,
            namespace=namespace,
            content=content,
            extra=metadata or {},
            embedding=embed_text(content, get_settings().vector_dimensions),
        )
        self.session.add(entry)
        await self.session.flush()
        return entry

    async def search(
        self,
        *,
        owner_user_id: uuid.UUID | None,
        namespace: str,
        query: str,
        limit: int = 5,
    ) -> list[MemorySearchResult]:
        embedding = embed_text(query, get_settings().vector_dimensions)
        distance = MemoryEntry.embedding.cosine_distance(embedding).label("distance")
        stmt = (
            select(MemoryEntry, distance)
            .where(MemoryEntry.namespace == namespace)
            .where((MemoryEntry.owner_user_id == owner_user_id) | (MemoryEntry.owner_user_id.is_(None)))
            .order_by(distance)
            .limit(limit)
        )
        rows = (await self.session.execute(stmt)).all()
        return [MemorySearchResult(entry=row[0], score=max(0.0, 1.0 - float(row[1]))) for row in rows]

