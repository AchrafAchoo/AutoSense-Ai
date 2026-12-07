from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from PIL import Image

import src.vlm.api as vlm_api


def _make_image(path: Path) -> None:
    Image.new("RGB", (2, 2), "blue").save(path)


def test_gemini_sdk_adapter_sends_prompt_and_image(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    figures = tmp_path / "figures"
    figures.mkdir()
    image_path = figures / "warning.png"
    _make_image(image_path)
    monkeypatch.setenv("FIGURES_DIR", str(figures))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    calls: dict[str, Any] = {}

    class FakeModels:
        def generate_content(
            self, *, model: str, contents: list[Any], config: Any
        ) -> Any:
            calls["model"] = model
            calls["contents"] = contents
            calls["config"] = config
            return SimpleNamespace(text="  Warning light visible.  ")

    client = SimpleNamespace(models=FakeModels())
    adapter = vlm_api.GeminiVLMAdapter(
        model="gemini-3.5-flash-lite",
        api_key="local-test-key",
        client=client,
    )

    assert adapter.generate(image_path, "Describe the warning.") == (
        "Warning light visible."
    )
    assert calls["model"] == "gemini-3.5-flash-lite"
    assert calls["contents"][0] == "Describe the warning."
    assert isinstance(calls["contents"][1], Image.Image)
    assert calls["config"].max_output_tokens == 512


def test_gemini_sdk_adapter_requires_environment_key(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    figures = tmp_path / "figures"
    figures.mkdir()
    image_path = figures / "warning.png"
    _make_image(image_path)
    monkeypatch.setenv("FIGURES_DIR", str(figures))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    adapter = vlm_api.GeminiVLMAdapter(client=SimpleNamespace())

    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        adapter.generate(image_path, "Describe this.")


@pytest.mark.parametrize(
    ("response", "diagnostic"),
    [
        (
            SimpleNamespace(
                text=None,
                candidates=[
                    SimpleNamespace(finish_reason="SAFETY", content=None)
                ],
                prompt_feedback=SimpleNamespace(block_reason=None),
            ),
            "candidate_1_finish_reason=SAFETY",
        ),
        (
            SimpleNamespace(
                text=None,
                candidates=[],
                prompt_feedback=SimpleNamespace(block_reason="SAFETY"),
            ),
            "prompt_block_reason=SAFETY",
        ),
    ],
)
def test_gemini_adapter_reports_empty_response_reason(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    response: Any,
    diagnostic: str,
) -> None:
    figures = tmp_path / "figures"
    figures.mkdir()
    image_path = figures / "warning.png"
    _make_image(image_path)
    monkeypatch.setenv("FIGURES_DIR", str(figures))
    monkeypatch.setenv("GEMINI_API_KEY", "local-test-key")

    class FakeModels:
        def generate_content(self, **kwargs: Any) -> Any:
            return response

    adapter = vlm_api.GeminiVLMAdapter(
        client=SimpleNamespace(models=FakeModels())
    )

    with pytest.raises(RuntimeError) as error:
        adapter.generate(image_path, "Describe this.")

    assert diagnostic in str(error.value)
    assert "local-test-key" not in str(error.value)
