from collections.abc import Mapping, Sequence
from contextlib import nullcontext
from math import isfinite
from pathlib import Path
from typing import Any, Protocol

from PIL import Image

from src.vlm._images import resolve_image_path

_MODEL_NAME = "openai/clip-vit-base-patch32"


class _ClipModel(Protocol):
    def get_image_features(self, **inputs: Any) -> Any: ...


class _ClipProcessor(Protocol):
    def __call__(self, **inputs: Any) -> Mapping[str, Any]: ...


def _load_model() -> tuple[_ClipModel, _ClipProcessor]:
    try:
        from transformers import CLIPModel, CLIPProcessor
    except ImportError as exc:
        raise RuntimeError(
            "CLIP nécessite le paquet transformers pour charger le modèle local."
        ) from exc
    return (
        CLIPModel.from_pretrained(_MODEL_NAME),
        CLIPProcessor.from_pretrained(_MODEL_NAME),
    )


_loaded_model: tuple[_ClipModel, _ClipProcessor] | None = None


def _get_model() -> tuple[_ClipModel, _ClipProcessor]:
    global _loaded_model
    if _loaded_model is None:
        _loaded_model = _load_model()
    return _loaded_model


def _inference_context() -> Any:
    try:
        import torch
    except ImportError:
        return nullcontext()
    return torch.inference_mode()


def _to_vectors(features: Any) -> list[list[float]]:
    if hasattr(features, "detach"):
        features = features.detach().cpu().tolist()
    elif hasattr(features, "tolist"):
        features = features.tolist()
    if not isinstance(features, Sequence) or isinstance(features, (str, bytes)):
        raise ValueError("CLIP doit retourner une séquence de vecteurs.")

    vectors: list[list[float]] = []
    dimension: int | None = None
    for vector in features:
        if not isinstance(vector, Sequence) or isinstance(vector, (str, bytes)):
            raise ValueError("CLIP a retourné un vecteur de format invalide.")
        values = [float(value) for value in vector]
        if not values or any(not isfinite(value) for value in values):
            raise ValueError("CLIP doit retourner des vecteurs numériques finis.")
        if dimension is None:
            dimension = len(values)
        elif len(values) != dimension:
            raise ValueError("CLIP a retourné des vecteurs de dimensions différentes.")
        vectors.append(values)
    return vectors


def embed_images(image_paths: Sequence[str | Path]) -> list[list[float]]:
    """Calcule les embeddings CLIP des images locales autorisées."""
    paths = [resolve_image_path(path) for path in image_paths]
    if not paths:
        return []

    model, processor = _get_model()
    with Image.open(paths[0]) as image:
        images = [image.convert("RGB")]
        for path in paths[1:]:
            with Image.open(path) as other_image:
                images.append(other_image.convert("RGB"))
    inputs = processor(images=images, return_tensors="pt")
    with _inference_context():
        features = model.get_image_features(**inputs)
    vectors = _to_vectors(features)
    if len(vectors) != len(paths):
        raise ValueError("CLIP doit retourner un embedding par image.")
    return vectors


def embed_image(image_path: str | Path) -> list[float]:
    """Calcule l'embedding CLIP d'une image locale autorisée."""
    return embed_images([image_path])[0]
