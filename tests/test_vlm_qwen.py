from pathlib import Path
import sys
from types import SimpleNamespace
from typing import Any

import pytest
from PIL import Image

import src.vlm.qwen as qwen


class _FakeModel:
    def __init__(self, output: object) -> None:
        self.output = output
        self.max_new_tokens: int | None = None

    def generate(self, **inputs: Any) -> object:
        self.max_new_tokens = inputs["max_new_tokens"]
        return self.output


class _FakeDeviceTensor(list[list[int]]):
    def __init__(self, values: list[list[int]]) -> None:
        super().__init__(values)
        self.moved_to: str | None = None

    def to(self, device: str) -> _FakeDeviceTensor:
        self.moved_to = device
        return self


class _FakeProcessor:
    def __init__(self, response: str = "  Description de l'image.  ") -> None:
        self.response = response
        self.messages: list[dict[str, Any]] = []

    def apply_chat_template(
        self, messages: list[dict[str, Any]], **kwargs: Any
    ) -> str:
        self.messages = messages
        return "prompt avec image"

    def __call__(self, **inputs: Any) -> dict[str, list[list[int]]]:
        return {"input_ids": [[1, 2, 3]], "pixel_values": []}

    def batch_decode(self, sequences: Any, **kwargs: Any) -> list[str]:
        return [self.response]


def _make_image(path: Path) -> None:
    Image.new("RGB", (2, 2), "blue").save(path)


def test_qwen_adapter_generates_from_safe_local_image(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    figures = tmp_path / "figures"
    figures.mkdir()
    image_path = figures / "image.png"
    _make_image(image_path)
    monkeypatch.setenv("FIGURES_DIR", str(figures))
    model = _FakeModel([[1, 2, 3, 4, 5]])
    processor = _FakeProcessor()
    adapter = qwen.Qwen2_5VLAdapter(model=model, processor=processor)

    assert adapter.generate(image_path, "Décris l'image.", max_new_tokens=32) == (
        "Description de l'image."
    )
    assert model.max_new_tokens == 32
    assert processor.messages[0]["content"][1]["text"] == "Décris l'image."


@pytest.mark.parametrize(
    ("prompt", "token_limit"),
    [("", 10), ("Question", 0), ("Question", 2049)],
)
def test_qwen_adapter_rejects_invalid_generation_arguments(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    prompt: str,
    token_limit: int,
) -> None:
    figures = tmp_path / "figures"
    figures.mkdir()
    image_path = figures / "image.png"
    _make_image(image_path)
    monkeypatch.setenv("FIGURES_DIR", str(figures))
    adapter = qwen.Qwen2_5VLAdapter(_FakeModel([]), _FakeProcessor())

    with pytest.raises(ValueError):
        adapter.generate(image_path, prompt, max_new_tokens=token_limit)


def test_qwen_adapter_rejects_untrusted_image_paths(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    figures = tmp_path / "figures"
    figures.mkdir()
    outside = tmp_path / "outside.png"
    _make_image(outside)
    monkeypatch.setenv("FIGURES_DIR", str(figures))
    adapter = qwen.Qwen2_5VLAdapter(_FakeModel([]), _FakeProcessor())

    with pytest.raises(ValueError, match="répertoire"):
        adapter.generate(outside, "Décris l'image.")


@pytest.mark.parametrize(
    ("output", "response"),
    [([[1, 2, 3]], ""), ([[1, 2, 3]], "   "), ([[1, 2, 3], [4]], "Réponse.")],
)
def test_qwen_adapter_rejects_invalid_model_output(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    output: object,
    response: str,
) -> None:
    figures = tmp_path / "figures"
    figures.mkdir()
    image_path = figures / "image.png"
    _make_image(image_path)
    monkeypatch.setenv("FIGURES_DIR", str(figures))
    adapter = qwen.Qwen2_5VLAdapter(_FakeModel(output), _FakeProcessor(response))

    with pytest.raises(ValueError):
        adapter.generate(image_path, "Question")


def test_qwen_model_is_loaded_lazily_and_cached(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    figures = tmp_path / "figures"
    figures.mkdir()
    image_path = figures / "image.png"
    _make_image(image_path)
    monkeypatch.setenv("FIGURES_DIR", str(figures))
    model = _FakeModel([[1, 2, 3, 4]])
    processor = _FakeProcessor()
    loads: list[int] = []

    def load_model() -> tuple[_FakeModel, _FakeProcessor]:
        loads.append(1)
        return model, processor

    monkeypatch.setattr(qwen, "_loaded_model", None)
    monkeypatch.setattr(qwen, "_load_model", load_model)
    adapter = qwen.Qwen2_5VLAdapter()
    assert loads == []
    adapter.generate(image_path, "Question")
    adapter.generate(image_path, "Question")
    assert len(loads) == 1


def test_qwen_adapter_moves_inputs_to_model_device(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    figures = tmp_path / "figures"
    figures.mkdir()
    image_path = figures / "image.png"
    _make_image(image_path)
    monkeypatch.setenv("FIGURES_DIR", str(figures))
    input_ids = _FakeDeviceTensor([[1, 2, 3]])

    class DeviceProcessor(_FakeProcessor):
        def __call__(self, **inputs: Any) -> dict[str, _FakeDeviceTensor]:
            return {"input_ids": input_ids}

    class DeviceModel(_FakeModel):
        device = "cuda:0"

        def generate(self, **inputs: Any) -> object:
            assert inputs["input_ids"] is input_ids
            assert input_ids.moved_to == "cuda:0"
            return self.output

    adapter = qwen.Qwen2_5VLAdapter(
        DeviceModel([[1, 2, 3, 4]]), DeviceProcessor()
    )

    assert adapter.generate(image_path, "Question") == "Description de l'image."


def test_qwen_adapter_uses_input_embedding_device_when_model_device_is_missing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    figures = tmp_path / "figures"
    figures.mkdir()
    image_path = figures / "image.png"
    _make_image(image_path)
    monkeypatch.setenv("FIGURES_DIR", str(figures))
    input_ids = _FakeDeviceTensor([[1, 2, 3]])

    class DeviceProcessor(_FakeProcessor):
        def __call__(self, **inputs: Any) -> dict[str, _FakeDeviceTensor]:
            return {"input_ids": input_ids}

    class DispatchedModel(_FakeModel):
        def get_input_embeddings(self) -> SimpleNamespace:
            return SimpleNamespace(
                weight=SimpleNamespace(device="cuda:0")
            )

        def generate(self, **inputs: Any) -> object:
            assert input_ids.moved_to == "cuda:0"
            return self.output

    adapter = qwen.Qwen2_5VLAdapter(
        DispatchedModel([[1, 2, 3, 4]]), DeviceProcessor()
    )

    assert adapter.generate(image_path, "Question") == "Description de l'image."


def test_qwen_model_loader_uses_cuda_when_available(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: dict[str, Any] = {}

    class Model:
        device: str | None = None

        def to(self, device: str) -> Model:
            self.device = device
            return self

    model = Model()

    class ModelLoader:
        @staticmethod
        def from_pretrained(name: str, **kwargs: Any) -> Model:
            calls["model"] = (name, kwargs)
            return model

    class ProcessorLoader:
        @staticmethod
        def from_pretrained(name: str) -> _FakeProcessor:
            calls["processor"] = name
            return _FakeProcessor()

    import torch

    monkeypatch.setattr(torch.cuda, "is_available", lambda: True)
    monkeypatch.setitem(
        sys.modules,
        "transformers",
        SimpleNamespace(
            AutoProcessor=ProcessorLoader,
            Qwen2_5_VLForConditionalGeneration=ModelLoader,
        ),
    )

    loaded_model, _ = qwen._load_model()

    assert loaded_model is model
    assert model.device == "cuda"
    assert calls["model"] == (
        qwen._MODEL_NAME,
        {"torch_dtype": torch.float16},
    )
