"""Deterministic ranks and reciprocal rank fusion for full or partial rankings."""

from collections.abc import Iterable, Sequence

import numpy as np


def order_scores(scores: np.ndarray) -> np.ndarray:
    # All indices are constructed in ascending resume ID order.
    return np.argsort(-scores, kind="stable", axis=-1)


def rank_values(order: np.ndarray) -> np.ndarray:
    positions = np.empty_like(order)
    np.put_along_axis(positions, order, np.arange(1, order.shape[-1] + 1), axis=-1)
    return positions


def fusion_scores(skill: np.ndarray, tfidf: np.ndarray, k: int) -> tuple[np.ndarray, ...]:
    skill_rank = rank_values(order_scores(skill))
    text_rank = rank_values(order_scores(tfidf))
    has_skill = np.isfinite(skill)
    has_text = np.isfinite(tfidf)
    scores = np.where(has_skill, 1.0 / (k + skill_rank), 0.0)
    scores += np.where(has_text, 1.0 / (k + text_rank), 0.0)
    skill_rank[~has_skill] = 0
    text_rank[~has_text] = 0
    return scores, skill_rank, text_rank


def reciprocal_rank_fusion(
    rankings: Iterable[Sequence[str]],
    k: int = 60,
) -> list[tuple[str, float]]:
    """Fuse partial ID lists, counting each candidate once per list."""
    if k < 1:
        raise ValueError("RRF k must be positive.")
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, candidate in enumerate(dict.fromkeys(ranking), 1):
            scores[candidate] = scores.get(candidate, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda pair: (-pair[1], pair[0]))
