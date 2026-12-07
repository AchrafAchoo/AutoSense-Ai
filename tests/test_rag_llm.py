from types import SimpleNamespace
from typing import Any

import pytest

from src.rag.llm import GeminiLLMClient


def test_gemini_rag_client_requests_structured_json(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    calls: dict[str, Any] = {}

    class FakeModels:
        def generate_content(
            self, *, model: str, contents: str, config: Any
        ) -> SimpleNamespace:
            calls["model"] = model
            calls["contents"] = contents
            calls["config"] = config
            return SimpleNamespace(text='{"status":"abstained"}')

    client = GeminiLLMClient(
        model="gemini-test",
        api_key="local-test-key",
        client=SimpleNamespace(models=FakeModels()),
    )

    assert client.generate("Prompt avec passages récupérés.") == (
        '{"status":"abstained"}'
    )
    assert calls["model"] == "gemini-test"
    assert calls["contents"] == "Prompt avec passages récupérés."
    assert calls["config"].response_mime_type == "application/json"
    assert calls["config"].max_output_tokens == 2048


def test_gemini_rag_client_requires_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    client = GeminiLLMClient(client=SimpleNamespace())

    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        client.generate("Prompt")
