import os
from pathlib import Path

from PIL import Image

import scripts.check_pipeline as check_pipeline
from src.rag.chain import AnswerCard


def test_pipeline_cli_runs_vision_then_rag_and_removes_prompted_key(
    monkeypatch, tmp_path: Path, capsys
) -> None:
    image_path = tmp_path / "dashboard.png"
    Image.new("RGB", (2, 2), "blue").save(image_path)
    monkeypatch.setenv("FIGURES_DIR", str(tmp_path))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr("builtins.input", lambda _: "y")
    monkeypatch.setattr(check_pipeline.getpass, "getpass", lambda _: "temporary-key")
    calls = []

    class FakeVisionAdapter:
        def generate(self, path: Path, prompt: str) -> str:
            calls.append(("vision", path, prompt))
            return "Un voyant orange est visible."

    class FakeAnswerClient:
        def __init__(self, *, model: str) -> None:
            calls.append(("answer-client", model))

    answer_card = AnswerCard(
        status="answered",
        answer="La fiche décrit un voyant moteur ambre.",
        citations=[],
        uncertainties=[],
    )

    def fake_answer(question, user, *, llm_client):
        calls.append(("rag", question, user, llm_client))
        return answer_card

    monkeypatch.setattr(
        check_pipeline, "create_vlm_adapter", lambda _: FakeVisionAdapter()
    )
    monkeypatch.setattr(check_pipeline, "GeminiLLMClient", FakeAnswerClient)
    monkeypatch.setattr(check_pipeline, "answer", fake_answer)

    result = check_pipeline.main(
        [
            str(image_path),
            "--question",
            "Que signifie ce voyant ?",
            "--groups",
            "tous",
        ]
    )

    output = capsys.readouterr().out
    assert result == 0
    assert calls[0][0:2] == ("vision", image_path)
    assert "French" in calls[0][2]
    assert calls[1] == ("answer-client", "gemini-3.5-flash-lite")
    assert calls[2][0] == "rag"
    assert "Que signifie ce voyant ?" in calls[2][1]
    assert "Un voyant orange est visible." in calls[2][1]
    assert calls[2][2] == {"groupes_acces": ["tous"]}
    assert "La fiche décrit un voyant moteur ambre." in output
    assert "temporary-key" not in output
    assert "GEMINI_API_KEY" not in os.environ


def test_pipeline_cli_cancellation_does_not_prompt_for_key_or_call_models(
    monkeypatch, tmp_path: Path
) -> None:
    image_path = tmp_path / "dashboard.png"
    Image.new("RGB", (2, 2), "blue").save(image_path)
    monkeypatch.setenv("FIGURES_DIR", str(tmp_path))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr("builtins.input", lambda _: "n")

    def fail_if_called(*args, **kwargs):
        raise AssertionError("Cancelled test must not make provider calls.")

    monkeypatch.setattr(check_pipeline.getpass, "getpass", fail_if_called)
    monkeypatch.setattr(check_pipeline, "create_vlm_adapter", fail_if_called)
    monkeypatch.setattr(check_pipeline, "answer", fail_if_called)

    assert (
        check_pipeline.main(
            [str(image_path), "--question", "Que signifie ce voyant ?"]
        )
        == 0
    )
