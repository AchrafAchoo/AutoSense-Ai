import pytest

from src.ingestion.schemas import Chunk
from src.rag.reranker import BGEReranker


def _chunk(text: str) -> Chunk:
    return Chunk(
        document_id=text,
        page=1,
        element_id="1",
        type_element="text",
        text=text,
        groupes_acces=["tous"],
    )


class FakeReranker:
    def __init__(self, scores: list[float]) -> None:
        self.scores = scores
        self.pairs: list[list[str]] = []

    def compute_score(
        self, sentence_pairs: list[list[str]], normalize: bool = True
    ) -> list[float]:
        self.pairs = sentence_pairs
        return self.scores


def test_rerank_orders_chunks_by_score_and_uses_injected_model() -> None:
    model = FakeReranker([0.2, 0.9, 0.5])
    chunks = [_chunk("one"), _chunk("two"), _chunk("three")]

    ranked = BGEReranker(model).rerank("query", chunks)

    assert ranked == [chunks[1], chunks[2], chunks[0]]
    assert model.pairs == [["query", "one"], ["query", "two"], ["query", "three"]]


def test_rerank_preserves_input_order_for_equal_scores() -> None:
    chunks = [_chunk("first"), _chunk("second")]

    assert BGEReranker(FakeReranker([0.5, 0.5])).rerank("q", chunks) == chunks


def test_rerank_rejects_mismatched_or_non_finite_scores() -> None:
    chunks = [_chunk("first"), _chunk("second")]

    with pytest.raises(ValueError, match="un score"):
        BGEReranker(FakeReranker([0.5])).rerank("q", chunks)
    with pytest.raises(ValueError, match="finis"):
        BGEReranker(FakeReranker([0.5, float("nan")])).rerank("q", chunks)


def test_rerank_empty_input_does_not_load_or_call_model() -> None:
    assert BGEReranker().rerank("q", []) == []
