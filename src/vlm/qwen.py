from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Protocol

from PIL import Image

from src.vlm._images import resolve_image_path

_MODEL_NAME = "Qwen/Qwen2.5-VL-3B-Instruct"
_MAX_NEW_TOKENS = 2048


class _QwenModel(Protocol):
    def generate(self, **inputs: Any) -> Any: ...


class _QwenProcessor(Protocol):
    def apply_chat_template(
        self, messages: list[dict[str, Any]], **kwargs: Any
    ) -> str: ...

    def __call__(self, **inputs: Any) -> Mapping[str, Any]: ...

    def batch_decode(self, sequences: Any, **kwargs: Any) -> list[str]: ...


def _load_model() -> tuple[_QwenModel, _QwenProcessor]:
    try:
        import torch
        from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration
    except ImportError as exc:
        raise RuntimeError(
            "Qwen2.5-VL nécessite le paquet transformers pour charger le modèle local."
        ) from exc
    use_cuda = torch.cuda.is_available()
    return (
        Qwen2_5_VLForConditionalGeneration.from_pretrained(
            _MODEL_NAME,
            **({"torch_dtype": torch.float16} if use_cuda else {}),
        ).to("cuda" if use_cuda else "cpu"),
        AutoProcessor.from_pretrained(_MODEL_NAME),
    )


_loaded_model: tuple[_QwenModel, _QwenProcessor] | None = None


def _get_model() -> tuple[_QwenModel, _QwenProcessor]:
    global _loaded_model
    if _loaded_model is None:
        _loaded_model = _load_model()
    return _loaded_model


def _sequence_length(value: Any) -> int:
    shape = getattr(value, "shape", None)
    if shape is not None:
        if len(shape) != 2 or shape[0] != 1:
            raise ValueError("Qwen doit recevoir une seule séquence d'entrée.")
        return int(shape[-1])
    if isinstance(value, Sequence) and value and isinstance(value[0], Sequence):
        if len(value) != 1:
            raise ValueError("Qwen doit recevoir une seule séquence d'entrée.")
        return len(value[0])
    raise ValueError("Le processeur Qwen doit retourner des identifiants de tokens.")


def _slice_generated(generated: Any, input_length: int) -> Any:
    if hasattr(generated, "shape"):
        if len(generated.shape) != 2 or generated.shape[0] != 1:
            raise ValueError("Qwen doit retourner une seule séquence générée.")
        if generated.shape[-1] <= input_length:
            raise ValueError("Qwen n'a généré aucun token de réponse.")
        return generated[:, input_length:]
    if isinstance(generated, Sequence) and generated and isinstance(
        generated[0], Sequence
    ):
        if len(generated) != 1:
            raise ValueError("Qwen doit retourner une seule séquence générée.")
        if len(generated[0]) <= input_length:
            raise ValueError("Qwen n'a généré aucun token de réponse.")
        return [generated[0][input_length:]]
    raise ValueError("Qwen a retourné des tokens dans un format invalide.")


class Qwen2_5VLAdapter:
    """Interface locale et injectable pour la génération Qwen2.5-VL."""

    def __init__(
        self,
        model: _QwenModel | None = None,
        processor: _QwenProcessor | None = None,
    ) -> None:
        if (model is None) != (processor is None):
            raise ValueError(
                "Le modèle et le processeur doivent être fournis ensemble."
            )
        self._model = model
        self._processor = processor

    def generate(
        self,
        image_path: str | Path,
        prompt: str,
        max_new_tokens: int = 256,
    ) -> str:
        """Génère une réponse à partir d'une image locale et d'une consigne."""
        if not prompt.strip():
            raise ValueError("La consigne ne peut pas être vide.")
        if not 1 <= max_new_tokens <= _MAX_NEW_TOKENS:
            raise ValueError(
                f"max_new_tokens doit être entre 1 et {_MAX_NEW_TOKENS}."
            )

        path = resolve_image_path(image_path)
        if self._model is None or self._processor is None:
            self._model, self._processor = _get_model()
        model, processor = self._model, self._processor

        with Image.open(path) as source:
            image = source.convert("RGB")
            messages = [
                {
                    "role": "user",
                    "content": [
                        {"type": "image", "image": image},
                        {"type": "text", "text": prompt},
                    ],
                }
            ]
            text = processor.apply_chat_template(
                messages, tokenize=False, add_generation_prompt=True
            )
            inputs = processor(
                text=[text], images=[image], padding=True, return_tensors="pt"
            )

        input_ids = inputs.get("input_ids")
        if input_ids is None:
            raise ValueError("Le processeur Qwen n'a pas retourné input_ids.")
        device = getattr(model, "device", None)
        get_input_embeddings = getattr(model, "get_input_embeddings", None)
        if callable(get_input_embeddings):
            embeddings = get_input_embeddings()
            embedding_device = getattr(
                getattr(embeddings, "weight", None), "device", None
            )
            if embedding_device is not None:
                device = embedding_device
        if device is not None:
            inputs = {
                key: value.to(device) if callable(getattr(value, "to", None)) else value
                for key, value in inputs.items()
            }
        generated = model.generate(**inputs, max_new_tokens=max_new_tokens)
        new_tokens = _slice_generated(generated, _sequence_length(input_ids))
        decoded = processor.batch_decode(new_tokens, skip_special_tokens=True)
        if (
            len(decoded) != 1
            or not isinstance(decoded[0], str)
            or not decoded[0].strip()
        ):
            raise ValueError("Qwen doit retourner une réponse textuelle non vide.")
        return decoded[0].strip()
