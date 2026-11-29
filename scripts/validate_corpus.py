import argparse
import csv
import sys
from pathlib import Path
from typing import Sequence

DOCUMENT_META_COLUMNS = (
    "document_id",
    "titre",
    "type_doc",
    "famille",
    "modele",
    "version",
    "langue",
    "source",
    "licence",
    "groupes_acces",
)
_REQUIRED_VALUE_COLUMNS = ("source", "licence", "groupes_acces")
_DEFAULT_CORPUS_PATH = Path(__file__).resolve().parents[1] / "docs" / "corpus.csv"


def validate_corpus(path: Path) -> list[str]:
    errors: list[str] = []
    try:
        with path.open(encoding="utf-8-sig", newline="") as corpus_file:
            reader = csv.DictReader(corpus_file)
            if reader.fieldnames is None:
                return [f"{path}: en-tête CSV absent."]

            missing_columns = [
                column for column in DOCUMENT_META_COLUMNS
                if column not in reader.fieldnames
            ]
            if missing_columns:
                return [
                    f"{path}: colonnes DocumentMeta manquantes : "
                    f"{', '.join(missing_columns)}."
                ]

            for line_number, row in enumerate(reader, start=2):
                if None in row:
                    errors.append(
                        f"Ligne {line_number}: trop de valeurs pour les colonnes."
                    )
                for column in _REQUIRED_VALUE_COLUMNS:
                    value = row.get(column)
                    if not isinstance(value, str) or not value.strip():
                        errors.append(
                            f"Ligne {line_number}: champ '{column}' obligatoire et non vide."
                        )
                groups = row.get("groupes_acces")
                if isinstance(groups, str) and groups.strip():
                    if any(not group.strip() for group in groups.split(";")):
                        errors.append(
                            f"Ligne {line_number}: 'groupes_acces' contient un groupe vide."
                        )
    except (OSError, csv.Error) as exc:
        return [f"Impossible de lire {path}: {exc}"]
    return errors


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Vérifie les champs obligatoires du registre de corpus."
    )
    parser.add_argument(
        "csv_path",
        nargs="?",
        type=Path,
        default=_DEFAULT_CORPUS_PATH,
        help="CSV à vérifier (par défaut : docs/corpus.csv).",
    )
    args = parser.parse_args(argv)

    errors = validate_corpus(args.csv_path)
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1

    print(f"Corpus valide : {args.csv_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
