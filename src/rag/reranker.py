"""Reclassement local des chunks avec BGE."""

from collections.abc import Sequence
from math import isfinite
from typing import Protocol

from src.ingestion.schemas import Chunk

_MODEL_NAME = "BAAI/bge-reranker-v2-m3"


class RerankerModel(Protocol):
    """Interface du modèle de reclassement."""

    def compute_score(
        self, sentence_pairs: list[list[str]], normalize: bool = True
    ) -> float | list[float]: ...


class BGEReranker:
    """Reclasse les chunks avec le modèle BGE local."""

    def __init__(self, model: RerankerModel | None = None) -> None:
        self._model = model

    def _get_model(self) -> RerankerModel:
        if self._model is None:
            try:
                from FlagEmbedding import FlagReranker
            except ImportError as exc:
                raise RuntimeError(
                    "Le reclasseur BGE nécessite le paquet FlagEmbedding."
                ) from exc
            self._model = FlagReranker(_MODEL_NAME, use_fp16=False)
        return self._model

    def rerank(self, query: str, chunks: Sequence[Chunk]) -> list[Chunk]:
        """Retourne les chunks classés par pertinence."""
        if not chunks:
            return []

        pairs = [[query, chunk.text] for chunk in chunks]
        raw_scores = self._get_model().compute_score(pairs, normalize=True)
        scores = [raw_scores] if isinstance(raw_scores, (int, float)) else raw_scores
        if len(scores) != len(chunks):
            raise ValueError("Le reclasseur doit fournir un score par chunk.")
        if any(not isfinite(float(score)) for score in scores):
            raise ValueError("Les scores du reclasseur doivent être finis.")

        return [
            chunk
            for _, chunk in sorted(
                zip((float(score) for score in scores), chunks, strict=True),
                key=lambda scored_chunk: scored_chunk[0],
                reverse=True,
            )
        ]


def rerank(query: str, chunks: Sequence[Chunk]) -> list[Chunk]:
    """Reclasse les chunks avec BGE."""
    return BGEReranker().rerank(query, chunks)
