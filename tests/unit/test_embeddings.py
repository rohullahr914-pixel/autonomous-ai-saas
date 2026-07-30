from __future__ import annotations

import math

from packages.core.agents.embeddings import embed_text


def test_embed_text_is_deterministic_and_normalized() -> None:
    first = embed_text("Autonomous workflow memory", dimensions=32)
    second = embed_text("Autonomous workflow memory", dimensions=32)

    assert first == second
    assert len(first) == 32
    assert math.isclose(math.sqrt(sum(value * value for value in first)), 1.0, rel_tol=1e-4)


def test_empty_embedding_returns_zero_vector() -> None:
    assert embed_text("", dimensions=8) == [0.0] * 8

