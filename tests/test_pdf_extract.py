from pathlib import Path

import pytest

from src.ingestion.pdf_extract import extract_pdf
from src.ingestion.schemas import DocumentMeta
from tests.fixtures.pdf_factory import create_sample_pdf


@pytest.fixture
def sample_pdf(tmp_path: Path) -> Path:
    return create_sample_pdf(tmp_path / "sample.pdf")


@pytest.fixture
def document_meta() -> DocumentMeta:
    return DocumentMeta(
        document_id="manual-001",
        titre="Manuel de test",
        type_doc="manuel",
        famille="flotte-A",
        modele="modèle-A",
        version="1",
        langue="fr",
        source="test",
        licence="interne",
        groupes_acces=["tous"],
    )


def test_extract_pdf_splits_text_and_preserves_page_and_element_ids(
    sample_pdf: Path, document_meta: DocumentMeta, monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("FIGURES_DIR", str(tmp_path / "figures"))

    chunks = extract_pdf(sample_pdf, document_meta)
    text_chunks = [chunk for chunk in chunks if chunk.type_element == "text"]

    assert len(text_chunks) >= 3
    assert {chunk.page for chunk in text_chunks} == {1}
    assert len({chunk.element_id for chunk in text_chunks}) == len(text_chunks)
    assert "ENGINE OVERVIEW" in text_chunks[0].text
    assert any("SERVICE NOTES" in chunk.text for chunk in text_chunks)
    assert set(document_meta.groupes_acces) == set(text_chunks[0].groupes_acces)
    assert any(
        set(chunk.text.split()) & set(text_chunks[index + 1].text.split())
        for index, chunk in enumerate(text_chunks[:-1])
    )


def test_extract_pdf_logs_low_text_pages_for_ocr(
    sample_pdf: Path,
    document_meta: DocumentMeta,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("FIGURES_DIR", str(tmp_path / "figures"))
    extract_pdf(sample_pdf, document_meta)

    assert "Page 2 « à OCR »" in caplog.text


def test_extract_pdf_saves_only_figures_at_least_40_pixels(
    sample_pdf: Path, document_meta: DocumentMeta, monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    figures_dir = tmp_path / "figures"
    monkeypatch.setenv("FIGURES_DIR", str(figures_dir))

    chunks = extract_pdf(sample_pdf, document_meta)
    figures = [chunk for chunk in chunks if chunk.type_element == "figure"]

    assert len(figures) == 1
    assert figures[0].page == 3
    assert figures[0].image_path is not None
    assert Path(figures[0].image_path).is_file()
    assert Path(figures[0].image_path).parent == figures_dir
