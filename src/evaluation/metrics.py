"""Métriques synthétiques de recherche."""

from collections.abc import Hashable, Sequence
from dataclasses import dataclass
from math import log2

T = Hashable


@dataclass(frozen=True)
class EvaluationCase:
    """Un classement et ses résultats pertinents."""

    ranked: Sequence[T]
    relevant: frozenset[T]


@dataclass(frozen=True)
class EvaluationMetrics:
    """Moyennes des métriques de recherche."""

    recall_at_k: float
    mrr: float
    ndcg_at_k: float


def _validate_k(k: int) -> None:
    if k <= 0:
        raise ValueError("k doit être un entier positif.")


def recall_at_k(ranked: Sequence[T], relevant: frozenset[T], k: int) -> float:
    """Calcule le rappel à k."""
    _validate_k(k)
    if not relevant:
        raise ValueError("L'ensemble pertinent ne peut pas être vide.")
    return len(set(ranked[:k]) & relevant) / len(relevant)


def mean_reciprocal_rank(
    ranked: Sequence[T], relevant: frozenset[T]
) -> float:
    """Calcule le rang réciproque."""
    if not relevant:
        raise ValueError("L'ensemble pertinent ne peut pas être vide.")
    return next(
        (1 / rank for rank, item in enumerate(ranked, start=1) if item in relevant),
        0.0,
    )


def ndcg_at_k(ranked: Sequence[T], relevant: frozenset[T], k: int) -> float:
    """Calcule le nDCG binaire à k."""
    _validate_k(k)
    if not relevant:
        raise ValueError("L'ensemble pertinent ne peut pas être vide.")
    dcg = sum(
        1 / log2(rank + 1)
        for rank, item in enumerate(ranked[:k], start=1)
        if item in relevant
    )
    ideal_dcg = sum(1 / log2(rank + 1) for rank in range(1, min(k, len(relevant)) + 1))
    return dcg / ideal_dcg


def evaluate_retrieval(
    cases: Sequence[EvaluationCase], k: int
) -> EvaluationMetrics:
    """Moyenne les métriques sur les cas synthétiques."""
    _validate_k(k)
    if not cases:
        raise ValueError("Au moins un cas d'évaluation est requis.")
    return EvaluationMetrics(
        recall_at_k=sum(recall_at_k(c.ranked, c.relevant, k) for c in cases)
        / len(cases),
        mrr=sum(mean_reciprocal_rank(c.ranked, c.relevant) for c in cases)
        / len(cases),
        ndcg_at_k=sum(ndcg_at_k(c.ranked, c.relevant, k) for c in cases) / len(cases),
    )
