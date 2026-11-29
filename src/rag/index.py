from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Protocol
from uuid import NAMESPACE_URL, uuid5

from qdrant_client import QdrantClient, models

from src.config import Settings
from src.ingestion.schemas import Chunk

_COLLECTION_NAME = "autodoc_chunks"
_BGE_M3_VECTOR_SIZE = 1024
_BATCH_SIZE = 12
_MAX_LENGTH = 512
_MODEL_NAME = "BAAI/bge-m3"


class _DenseEncoder(Protocol):
    def encode(
        self,
        sentences: list[str],
        batch_size: int,
        max_length: int,
    ) -> Mapping[str, Iterable[Iterable[float]]]: ...


_embedding_model: _DenseEncoder | None = None


def _get_model() -> _DenseEncoder:
    global _embedding_model
    if _embedding_model is None:
        try:
            from FlagEmbedding import BGEM3FlagModel
        except ImportError as exc:
            raise RuntimeError(
                "BGE-M3 requires the FlagEmbedding package; install project "
                "requirements before building or searching the index."
            ) from exc
        _embedding_model = BGEM3FlagModel(_MODEL_NAME, use_fp16=False)
    return _embedding_model


def _embed_texts(texts: Sequence[str]) -> list[list[float]]:
    model = _get_model()
    vectors: list[list[float]] = []
    for start in range(0, len(texts), _BATCH_SIZE):
        batch = list(texts[start : start + _BATCH_SIZE])
        encoded = model.encode(
            batch, batch_size=_BATCH_SIZE, max_length=_MAX_LENGTH
        )
        vectors.extend(
            [[float(value) for value in vector] for vector in encoded["dense_vecs"]]
        )
    return vectors


def _point_id(chunk: Chunk) -> str:
    identity = f"{chunk.document_id}:{chunk.page}:{chunk.element_id}"
    return str(uuid5(NAMESPACE_URL, identity))


def _access_filter(user_groups: Sequence[str]) -> models.Filter:
    return models.Filter(
        must=[
            models.FieldCondition(
                key="groupes_acces",
                match=models.MatchAny(any=list(user_groups)),
            )
        ]
    )


def _open_client(index_dir: Path) -> QdrantClient:
    index_dir.mkdir(parents=True, exist_ok=True)
    return QdrantClient(path=str(index_dir))


def build_index(chunks: Sequence[Chunk]) -> None:
    """Construit l'index local BGE-M3 à partir des chunks fournis."""
    chunks = list(chunks)
    vectors = _embed_texts([chunk.text for chunk in chunks]) if chunks else []
    if len(vectors) != len(chunks):
        raise ValueError("BGE-M3 must return one dense vector per chunk.")

    vector_size = len(vectors[0]) if vectors else _BGE_M3_VECTOR_SIZE
    if any(len(vector) != vector_size for vector in vectors):
        raise ValueError("BGE-M3 returned vectors with inconsistent dimensions.")

    points = [
        models.PointStruct(
            id=_point_id(chunk),
            vector=vector,
            payload=chunk.model_dump(mode="json"),
        )
        for chunk, vector in zip(chunks, vectors, strict=True)
    ]

    client = _open_client(Settings().INDEX_DIR)
    try:
        collection_names = {
            collection.name for collection in client.get_collections().collections
        }
        if _COLLECTION_NAME in collection_names:
            client.delete_collection(collection_name=_COLLECTION_NAME)
        client.create_collection(
            collection_name=_COLLECTION_NAME,
            vectors_config=models.VectorParams(
                size=vector_size,
                distance=models.Distance.COSINE,
            ),
        )
        if points:
            client.upsert(
                collection_name=_COLLECTION_NAME,
                points=points,
                wait=True,
            )
    finally:
        client.close()


def search(query: str, user_groups: Sequence[str], k: int) -> list[Chunk]:
    """Recherche les chunks autorisés en filtrant par groupe dans Qdrant."""
    if k <= 0:
        raise ValueError("k must be a positive integer.")

    groups = list(dict.fromkeys(user_groups))
    if not groups:
        return []

    query_vector = _embed_texts([query])[0]
    client = _open_client(Settings().INDEX_DIR)
    try:
        response = client.query_points(
            collection_name=_COLLECTION_NAME,
            query=query_vector,
            query_filter=_access_filter(groups),
            limit=k,
            with_payload=True,
        )
        results: list[Chunk] = []
        for point in response.points:
            if point.payload is None:
                raise ValueError(f"Qdrant point {point.id} has no payload.")
            results.append(Chunk.model_validate(point.payload))
        return results
    finally:
        client.close()
