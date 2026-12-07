import os
from pathlib import Path

from PIL import Image

import scripts.simple_ui as simple_ui
from src.rag.chain import AnswerCard


def test_simple_ui_runs_vision_and_rag_without_setting_process_api_key(
    monkeypatch, tmp_path: Path
) -> None:
    upload = tmp_path / "dashboard.jpg"
    Image.new("RGB", (4, 4), "orange").save(upload)
    figures = tmp_path / "figures"
    monkeypatch.setenv("FIGURES_DIR", str(figures))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    calls = []

    class FakeVisionAdapter:
        def __init__(self, *, model: str, api_key: str) -> None:
            calls.append(("vision-client", model, api_key))

        def generate(self, image_path: Path, prompt: str) -> str:
            calls.append(("vision", image_path, prompt))
            return "Un voyant orange est visible."

    class FakeAnswerClient:
        def __init__(self, *, model: str, api_key: str) -> None:
            calls.append(("answer-client", model, api_key))

    answer_card = AnswerCard(
        status="needs_clarification",
        answer="Quel voyant souhaitez-vous identifier ?",
        citations=[],
        uncertainties=["Plusieurs voyants sont visibles."],
        clarification_question="De quel voyant s'agit-il ?",
    )

    def fake_answer(question, user, *, llm_client):
        calls.append(("rag", question, user, llm_client))
        return answer_card

    monkeypatch.setattr(simple_ui, "GeminiVLMAdapter", FakeVisionAdapter)
    monkeypatch.setattr(simple_ui, "GeminiLLMClient", FakeAnswerClient)
    monkeypatch.setattr(simple_ui, "answer", fake_answer)

    description, result = simple_ui._analyze(
        "session-key",
        str(upload),
        "Que signifie ce voyant ?",
    )

    assert description == "Un voyant orange est visible."
    assert result["status"] == "needs_clarification"
    assert calls[0] == ("vision-client", "gemini-3.5-flash-lite", "session-key")
    assert calls[1][0] == "vision"
    assert calls[1][1].parent == figures
    assert calls[2] == ("answer-client", "gemini-3.5-flash-lite", "session-key")
    assert "Que signifie ce voyant ?" in calls[3][1]
    assert calls[3][2] == {"groupes_acces": ["tous"]}
    assert not list(figures.iterdir())
    assert "GEMINI_API_KEY" not in os.environ
