from collections.abc import Iterable, Mapping
from contextlib import nullcontext
from pathlib import Path

import pytest
from PIL import Image

import src.vlm.clip as clip


class _FakeModel:
    def __init__(self, features: object) -> None:
        self.features = features

    def get_image_features(self, **inputs: object) -> object:
        return self.features


class _FakeProcessor:
    def __init__(self) -> None:
        self.images: list[Image.Image] = []

    def __call__(self, **inputs: object) -> Mapping[str, Iterable[Iterable[float]]]:
        self.images = inputs["images"]  # type: ignore[assignment]
        return {"pixel_values": []}


def _make_image(path: Path) -> None:
    Image.new("RGB", (2, 2), "red").save(path)


def test_embed_images_validates_output_and_uses_injected_model(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    figures = tmp_path / "figures"
    figures.mkdir()
    paths = [figures / "one.png", figures / "two.png"]
    for path in paths:
        _make_image(path)
    processor = _FakeProcessor()
    monkeypatch.setenv("FIGURES_DIR", str(figures))
    monkeypatch.setattr(
        clip, "_get_model", lambda: (_FakeModel([[1, 2], [3, 4]]), processor)
    )
    monkeypatch.setattr(clip, "_inference_context", nullcontext)

    assert clip.embed_images(paths) == [[1.0, 2.0], [3.0, 4.0]]
    assert len(processor.images) == 2
    assert all(image.mode == "RGB" for image in processor.images)


@pytest.mark.parametrize(
    "features",
    [
        [[1.0], [1.0, 2.0]],
        [[float("nan")]],
        [],
    ],
)
def test_embed_images_rejects_malformed_embeddings(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, features: object
) -> None:
    figures = tmp_path / "figures"
    figures.mkdir()
    image_path = figures / "image.png"
    _make_image(image_path)
    monkeypatch.setenv("FIGURES_DIR", str(figures))
    monkeypatch.setattr(
        clip, "_get_model", lambda: (_FakeModel(features), _FakeProcessor())
    )
    monkeypatch.setattr(clip, "_inference_context", nullcontext)

    with pytest.raises(ValueError, match="CLIP"):
        clip.embed_image(image_path)


def test_embed_image_rejects_paths_outside_figures_directory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    figures = tmp_path / "figures"
    figures.mkdir()
    outside = tmp_path / "outside.png"
    _make_image(outside)
    monkeypatch.setenv("FIGURES_DIR", str(figures))
    monkeypatch.setattr(
        clip, "_get_model", lambda: pytest.fail("model must stay unloaded")
    )

    with pytest.raises(ValueError, match="répertoire"):
        clip.embed_image(outside)
