import os
from pathlib import Path

from PIL import Image

import scripts.check_vlm as test_vlm


def test_vlm_cli_asks_before_transmitting_and_reads_key_hidden(
    monkeypatch, tmp_path: Path, capsys
) -> None:
    image_path = tmp_path / "dashboard.png"
    Image.new("RGB", (2, 2), "blue").save(image_path)
    monkeypatch.setenv("FIGURES_DIR", str(tmp_path))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr("builtins.input", lambda _: "y")
    monkeypatch.setattr(test_vlm.getpass, "getpass", lambda _: "temporary-key")
    calls = []

    class FakeAdapter:
        def generate(self, image: Path, prompt: str) -> str:
            calls.append((image, prompt))
            return "A blue warning light is visible."

    def fake_create_adapter(settings):
        calls.append(("key", os.environ["GEMINI_API_KEY"]))
        return FakeAdapter()

    monkeypatch.setattr(
        test_vlm, "create_vlm_adapter", fake_create_adapter
    )

    assert test_vlm.main([]) == 0
    output = capsys.readouterr().out
    assert "dashboard.png" in output
    assert "A blue warning light is visible." in output
    assert ("key", "temporary-key") in calls
    assert calls[1][0] == image_path
    assert "temporary-key" not in output
    assert "GEMINI_API_KEY" not in os.environ


def test_vlm_cli_cancellation_does_not_read_key_or_send_images(
    monkeypatch, tmp_path: Path
) -> None:
    Image.new("RGB", (2, 2), "blue").save(tmp_path / "dashboard.png")
    monkeypatch.setenv("FIGURES_DIR", str(tmp_path))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr("builtins.input", lambda _: "n")

    def fail_if_prompted(_: str) -> str:
        raise AssertionError("key prompt should not run")

    monkeypatch.setattr(
        test_vlm.getpass, "getpass", fail_if_prompted
    )
    monkeypatch.setattr(
        test_vlm, "create_vlm_adapter", lambda _: fail_if_prompted("adapter")
    )

    assert test_vlm.main([]) == 0
