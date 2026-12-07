import os
from typing import Any, Protocol

from src.vlm.api import DEFAULT_GEMINI_MODEL

_MAX_OUTPUT_TOKENS = 2048


class _GeminiModels(Protocol):
    def generate_content(self, *, model: str, contents: str, config: Any) -> Any: ...


class _GeminiClient(Protocol):
    models: _GeminiModels


class GeminiLLMClient:
    """Génère les réponses RAG structurées avec Gemini."""

    def __init__(
        self,
        *,
        model: str = DEFAULT_GEMINI_MODEL,
        api_key: str | None = None,
        client: _GeminiClient | None = None,
    ) -> None:
        self._model = model.strip()
        self._api_key = api_key.strip() if api_key else None
        self._client = client

    def generate(self, prompt: str) -> str:
        """Retourne une carte JSON pour les passages documentaires fournis."""
        if not self._api_key and not os.getenv("GEMINI_API_KEY", "").strip():
            raise RuntimeError("Set GEMINI_API_KEY before generating RAG answers.")
        if not self._model:
            raise ValueError("A Gemini model must be configured.")
        if not prompt.strip():
            raise ValueError("The prompt cannot be empty.")
        if self._client is None:
            try:
                from google import genai
            except ImportError as exc:
                raise RuntimeError(
                    "Gemini RAG answers require the google-genai package."
                ) from exc
            self._client = (
                genai.Client(api_key=self._api_key) if self._api_key else genai.Client()
            )

        try:
            from google.genai import types
            from google.genai.errors import APIError
        except ImportError as exc:
            raise RuntimeError(
                "Gemini RAG answers require the google-genai package."
            ) from exc

        try:
            response = self._client.models.generate_content(
                model=self._model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    max_output_tokens=_MAX_OUTPUT_TOKENS,
                ),
            )
        except APIError as exc:
            code = getattr(exc, "code", None)
            detail = f" (HTTP {code})" if code else ""
            raise RuntimeError(
                f"Gemini RAG request failed for model '{self._model}'{detail}."
            ) from exc

        try:
            content = response.text
        except ValueError:
            content = None
        if not isinstance(content, str) or not content.strip():
            raise RuntimeError(
                f"Gemini returned no structured RAG answer for model '{self._model}'."
            )
        return content.strip()
