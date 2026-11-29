import pytest

from src.ingestion.schemas import Chunk
from src.rag.fusion import reciprocal_rank_fusion


def test_reciprocal_rank_fusion_combines_rankings_and_removes_duplicates() -> None:
    fused = reciprocal_rank_fusion(
        [["a", "b", "c"], ["b", "c", "d"]]
    )

    assert fused == ["b", "c", "a", "d"]


def test_reciprocal_rank_fusion_deduplicates_chunks_by_source_identity() -> None:
    first = Chunk(
        document_id="manual-001",
        page=2,
        element_id="text-1",
        type_element="text",
        text="First retrieval",
        groupes_acces=["tous"],
    )
    duplicate = first.model_copy(update={"text": "Other representation"})

    fused = reciprocal_rank_fusion([[first], [duplicate]])

    assert fused == [first]


def test_reciprocal_rank_fusion_requires_positive_k() -> None:
    with pytest.raises(ValueError, match="positive"):
        reciprocal_rank_fusion([["a"]], k=0)
