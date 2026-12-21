import argparse
import csv
import sys
from pathlib import Path
from typing import Sequence

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from qdrant_client.http.exceptions import UnexpectedResponse

from src.ingestion.pdf_extract import extract_pdf
from src.ingestion.schemas import Chunk, DocumentMeta
from src.rag.index import build_index

_DEFAULT_CORPUS = _ROOT / "docs" / "corpus.csv"


def index_corpus(corpus_path: Path = _DEFAULT_CORPUS) -> int:
    """Extrait et indexe les passages textuels du registre CSV."""
    chunks: list[Chunk] = []
    with corpus_path.open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            row["groupes_acces"] = [
                group.strip()
                for group in row["groupes_acces"].split(";")
                if group.strip()
            ]
            meta = DocumentMeta.model_validate(row)
            source = Path(meta.source)
            if not source.is_absolute():
                source = _ROOT / source
            chunks.extend(
                chunk
                for chunk in extract_pdf(source, meta)
                if chunk.type_element == "text" and chunk.text.strip()
            )
    if not chunks:
        raise ValueError(f"No non-empty text passages found in {corpus_path}.")
    build_index(chunks)
    return len(chunks)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build the local Qdrant text index from docs/corpus.csv."
    )
    parser.add_argument(
        "corpus",
        nargs="?",
        type=Path,
        default=_DEFAULT_CORPUS,
        help="Corpus CSV path (default: docs/corpus.csv).",
    )
    args = parser.parse_args(argv)
    print("This rebuild replaces the existing local Qdrant collection.")
    try:
        confirmation = input("Continue? [y/N] ").strip().lower()
    except EOFError:
        confirmation = ""
    if confirmation not in {"y", "yes"}:
        print("Cancelled; the index was not changed.")
        return 0
    try:
        count = index_corpus(args.corpus)
    except (OSError, ValueError, UnexpectedResponse) as exc:
        print(f"Index build failed: {exc}", file=sys.stderr)
        return 1
    print(f"Indexed {count} text passages.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
