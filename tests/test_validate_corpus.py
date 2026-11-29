import csv
from pathlib import Path

from scripts.validate_corpus import (
    DOCUMENT_META_COLUMNS,
    validate_corpus,
)


def _write_corpus(path: Path, rows: list[list[str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as corpus_file:
        writer = csv.writer(corpus_file)
        writer.writerow(DOCUMENT_META_COLUMNS)
        writer.writerows(rows)


def test_validate_corpus_accepts_required_metadata(tmp_path: Path) -> None:
    path = tmp_path / "corpus.csv"
    _write_corpus(
        path,
        [
            [
                "manual-001",
                "Manuel",
                "manuel",
                "flotte-A",
                "",
                "",
                "fr",
                "constructeur",
                "usage interne",
                "tous;gestionnaire",
            ]
        ],
    )

    assert validate_corpus(path) == []


def test_validate_corpus_reports_empty_source_license_and_access_group(
    tmp_path: Path,
) -> None:
    path = tmp_path / "corpus.csv"
    _write_corpus(
        path,
        [
            [
                "manual-001",
                "Manuel",
                "manuel",
                "flotte-A",
                "",
                "",
                "fr",
                " ",
                "",
                "; ",
            ]
        ],
    )

    errors = validate_corpus(path)

    assert len(errors) == 3
    assert all("Ligne 2" in error for error in errors)
    assert any("'source'" in error for error in errors)
    assert any("'licence'" in error for error in errors)
    assert sum("'groupes_acces'" in error for error in errors) == 1


def test_validate_corpus_requires_document_meta_columns(tmp_path: Path) -> None:
    path = tmp_path / "corpus.csv"
    path.write_text("document_id,source,licence,groupes_acces\n", encoding="utf-8")

    errors = validate_corpus(path)

    assert len(errors) == 1
    assert "colonnes DocumentMeta manquantes" in errors[0]
