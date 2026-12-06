import os
from dataclasses import dataclass, field
from pathlib import Path


def _autodoc_home() -> Path:
    return Path(os.getenv("AUTODOC_HOME", str(Path.home() / "autodoc"))).expanduser()


def _index_dir() -> Path:
    return Path(os.getenv("INDEX_DIR", str(_autodoc_home() / "index"))).expanduser()


def _figures_dir() -> Path:
    return Path(os.getenv("FIGURES_DIR", "data/figures")).expanduser()


def _db_path() -> Path:
    return Path(
        os.getenv("DB_PATH", str(_autodoc_home() / "db" / "autodoc.sqlite3"))
    ).expanduser()


def _experimental_part_suggestions() -> bool:
    value = os.getenv("EXPERIMENTAL_PART_SUGGESTIONS", "false").strip().lower()
    if value in {"1", "true", "yes", "on"}:
        return True
    if value in {"0", "false", "no", "off"}:
        return False
    raise ValueError(
        "EXPERIMENTAL_PART_SUGGESTIONS must be a boolean value "
        "(true/false, yes/no, on/off, or 1/0)"
    )


@dataclass(frozen=True)
class Settings:
    AUTODOC_HOME: Path = field(default_factory=_autodoc_home)
    INDEX_DIR: Path = field(default_factory=_index_dir)
    FIGURES_DIR: Path = field(default_factory=_figures_dir)
    DB_PATH: Path = field(default_factory=_db_path)
    EXPERIMENTAL_PART_SUGGESTIONS: bool = field(
        default_factory=_experimental_part_suggestions
    )
    VLM_MODEL: str = field(
        default_factory=lambda: os.getenv("VLM_MODEL", "").strip()
    )
