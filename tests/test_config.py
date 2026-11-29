from pathlib import Path

import pytest

from src.config import Settings


def test_settings_paths_use_environment_and_home_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AUTODOC_HOME", "~/autodoc-test")
    monkeypatch.delenv("INDEX_DIR", raising=False)
    monkeypatch.setenv("FIGURES_DIR", "/tmp/autodoc-figures")
    monkeypatch.delenv("DB_PATH", raising=False)

    settings = Settings()

    home = Path("~/autodoc-test").expanduser()
    assert settings.AUTODOC_HOME == home
    assert settings.INDEX_DIR == home / "index"
    assert settings.FIGURES_DIR == Path("/tmp/autodoc-figures")
    assert settings.DB_PATH == home / "db" / "autodoc.sqlite3"


def test_figures_dir_defaults_to_data_directory(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FIGURES_DIR", raising=False)

    assert Settings().FIGURES_DIR == Path("data/figures")


@pytest.mark.parametrize("value", ["true", "YES", "1", "on"])
def test_experimental_suggestions_accepts_true_values(
    monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    monkeypatch.setenv("EXPERIMENTAL_PART_SUGGESTIONS", value)

    assert Settings().EXPERIMENTAL_PART_SUGGESTIONS is True


@pytest.mark.parametrize("value", ["false", "NO", "0", "off"])
def test_experimental_suggestions_accepts_false_values(
    monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    monkeypatch.setenv("EXPERIMENTAL_PART_SUGGESTIONS", value)

    assert Settings().EXPERIMENTAL_PART_SUGGESTIONS is False


def test_experimental_suggestions_rejects_invalid_value(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("EXPERIMENTAL_PART_SUGGESTIONS", "sometimes")

    with pytest.raises(ValueError, match="EXPERIMENTAL_PART_SUGGESTIONS"):
        Settings()
