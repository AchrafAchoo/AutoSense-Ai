import csv
from pathlib import Path

from src.ingestion.schemas import Chunk, DocumentMeta

import scripts.index_corpus as index_corpus_cli


def test_index_corpus_converts_groups_and_indexes_only_text_chunks(
    monkeypatch, tmp_path: Path
) -> None:
    pdf_path = tmp_path / "demo.pdf"
    pdf_path.touch()
    corpus_path = tmp_path / "corpus.csv"
    row = {
        "document_id": "DEMO-1",
        "titre": "Demo",
        "type_doc": "fiche_voyant",
        "famille": "synthetic",
        "modele": "",
        "version": "1",
        "langue": "fr",
        "source": str(pdf_path),
        "licence": "CC0",
        "groupes_acces": "tous;gestionnaire",
    }
    with corpus_path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=row)
        writer.writeheader()
        writer.writerow(row)

    extracted_meta: list[DocumentMeta] = []
    indexed_chunks: list[Chunk] = []

    def fake_extract_pdf(path: Path, meta: DocumentMeta) -> list[Chunk]:
        extracted_meta.append(meta)
        return [
            Chunk(
                document_id=meta.document_id,
                page=1,
                element_id="text-1",
                type_element="text",
                text="Passage documentaire.",
                groupes_acces=meta.groupes_acces,
            ),
            Chunk(
                document_id=meta.document_id,
                page=1,
                element_id="figure-1",
                type_element="figure",
                text="",
                image_path="figure.png",
                groupes_acces=meta.groupes_acces,
            ),
        ]

    monkeypatch.setattr(index_corpus_cli, "extract_pdf", fake_extract_pdf)
    monkeypatch.setattr(
        index_corpus_cli, "build_index", lambda chunks: indexed_chunks.extend(chunks)
    )

    assert index_corpus_cli.index_corpus(corpus_path) == 1
    assert extracted_meta[0].groupes_acces == ["tous", "gestionnaire"]
    assert [chunk.text for chunk in indexed_chunks] == ["Passage documentaire."]
