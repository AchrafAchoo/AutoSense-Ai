from collections.abc import Hashable, Iterable
from typing import TypeVar

from src.ingestion.schemas import Chunk

T = TypeVar("T")


def _item_key(item: T) -> Hashable:
    if isinstance(item, Chunk):
        return (item.document_id, item.page, item.element_id)
    if isinstance(item, Hashable):
        return item
    raise TypeError("Ranking items must be hashable or Chunk instances.")


def reciprocal_rank_fusion(
    rankings: Iterable[Iterable[T]], k: int = 60
) -> list[T]:
    """Fusionne des classements avec la formule RRF et supprime les doublons."""
    if k <= 0:
        raise ValueError("k must be a positive integer.")

    scores: dict[Hashable, float] = {}
    items: dict[Hashable, T] = {}
    for ranking in rankings:
        seen: set[Hashable] = set()
        for rank, item in enumerate(ranking, start=1):
            key = _item_key(item)
            if key in seen:
                continue
            seen.add(key)
            scores[key] = scores.get(key, 0.0) + 1 / (k + rank)
            items.setdefault(key, item)

    return [items[key] for key in sorted(scores, key=scores.__getitem__, reverse=True)]
