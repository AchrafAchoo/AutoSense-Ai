import pytest
from pydantic import ValidationError

from src.ingestion.schemas import Chunk, DocumentMeta


def test_document_meta_accepts_metadata_with_optional_model_fields() -> None:
    document = DocumentMeta(
        document_id="manual-001",
        titre="Manuel du conducteur",
        type_doc="manuel",
        famille="flotte-A",
        langue="fr",
        source="constructeur",
        licence="usage interne",
        groupes_acces=["tous"],
    )

    assert document.modele is None
    assert document.version is None


def test_document_meta_requires_access_groups() -> None:
    with pytest.raises(ValidationError):
        DocumentMeta(
            document_id="manual-001",
            titre="Manuel du conducteur",
            type_doc="manuel",
            famille="flotte-A",
            langue="fr",
            source="constructeur",
            licence="usage interne",
        )


def test_chunk_supports_text_and_optional_image_path() -> None:
    chunk = Chunk(
        document_id="manual-001",
        page=4,
        element_id="figure-2",
        type_element="figure",
        text="Voyant de température moteur",
        groupes_acces=["tous"],
    )

    assert chunk.image_path is None
