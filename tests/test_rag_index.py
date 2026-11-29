from pathlib import Path
from typing import Iterable, Mapping

import pytest
from qdrant_client import QdrantClient

import src.rag.index as rag_index
from src.ingestion.schemas import Chunk


class _FakeEncoder:
    def encode(
        self,
        sentences: list[str],
        batch_size: int,
        max_length: int,
    ) -> Mapping[str, Iterable[Iterable[float]]]:
        return {"dense_vecs": [[1.0, 0.0] for _ in sentences]}


def _chunk(element_id: str, text: str, groups: list[str]) -> Chunk:
    return Chunk(
        document_id="manual-001",
        page=1,
        element_id=element_id,
        type_element="text",
        text=text,
        groupes_acces=groups,
    )


def test_search_filters_access_groups_inside_qdrant_query(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("INDEX_DIR", str(tmp_path / "qdrant"))
    monkeypatch.setattr(rag_index, "_get_model", lambda: _FakeEncoder())

    rag_index.build_index(
        [
            _chunk("public", "public maintenance instructions", ["tous"]),
            _chunk("manager", "restricted fleet report", ["gestionnaire"]),
        ]
    )

    captured_filters = []
    original_query_points = QdrantClient.query_points

    def capture_query_points(
        client: QdrantClient, *args: object, **kwargs: object
    ) -> object:
        captured_filters.append(kwargs.get("query_filter"))
        return original_query_points(client, *args, **kwargs)

    monkeypatch.setattr(QdrantClient, "query_points", capture_query_points)
    results = rag_index.search("maintenance", ["tous"], k=10)

    assert [chunk.element_id for chunk in results] == ["public"]
    assert captured_filters[0].must[0].key == "groupes_acces"
    assert captured_filters[0].must[0].match.any == ["tous"]
