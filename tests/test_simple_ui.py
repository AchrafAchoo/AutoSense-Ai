from fastapi.testclient import TestClient

from src.app.auth import AuthStore
from src.app.main import create_app
from src.mcp_server.tools import ApprovalService


class StubAgent:
    def invoke(self, request, user):
        return {"status": "ok"}


def test_native_web_ui_and_assets_are_served_by_default(tmp_path):
    database = tmp_path / "app.sqlite3"
    users = AuthStore(database)
    users.add_user("dispatcher", "a sufficiently long password", ["fleet-a"])
    app = create_app(
        db_path=database,
        auth_store=users,
        agent=StubAgent(),
        secret_key="s" * 32,
        approval_service=ApprovalService("a" * 32),
        vlm_adapter=object(),
    )
    client = TestClient(app)

    page = client.get("/")
    assert page.status_code == 200
    assert "Fleet intelligence" in page.text
    assert "Diagnostic photo" in page.text

    script = client.get("/assets/app.js")
    stylesheet = client.get("/assets/styles.css")
    assert script.status_code == 200
    assert "approval_required" in script.text
    assert "Créer un compte" in page.text
    assert "/auth/register" in script.text
    assert stylesheet.status_code == 200
    assert "--lime: #c6ff8c" in stylesheet.text


def test_web_ui_can_be_disabled(tmp_path):
    database = tmp_path / "api-only.sqlite3"
    app = create_app(
        db_path=database,
        agent=StubAgent(),
        secret_key="s" * 32,
        approval_service=ApprovalService("a" * 32),
        vlm_adapter=object(),
        include_ui=False,
    )

    assert TestClient(app).get("/").status_code == 404


def test_run_script_generates_ephemeral_signing_secrets(monkeypatch):
    import os

    import scripts.simple_ui as simple_ui

    monkeypatch.setenv("APP_SECRET_KEY", "")
    monkeypatch.setenv("APPROVAL_HMAC_SECRET", "")
    monkeypatch.setattr(simple_ui, "getpass", lambda prompt: "test-gemini-key")
    monkeypatch.setattr(simple_ui.uvicorn, "run", lambda *args, **kwargs: None)

    simple_ui.main()

    assert os.environ["GEMINI_API_KEY"] == "test-gemini-key"
    assert len(os.environ["APP_SECRET_KEY"]) >= 32
    assert len(os.environ["APPROVAL_HMAC_SECRET"]) >= 32


def test_run_script_requires_gemini_key(monkeypatch):
    import scripts.simple_ui as simple_ui

    monkeypatch.setattr(simple_ui, "getpass", lambda prompt: " ")
    monkeypatch.setattr(simple_ui.uvicorn, "run", lambda *args, **kwargs: None)

    try:
        simple_ui.main()
    except SystemExit as exc:
        assert "Gemini API key is required" in str(exc)
    else:
        raise AssertionError("The app should not start without a Gemini API key.")


def test_run_script_can_import_project_when_executed_by_path(tmp_path):
    import os
    import subprocess
    import sys
    from pathlib import Path

    script = Path(__file__).resolve().parents[1] / "scripts" / "simple_ui.py"
    code = """
import importlib
import runpy
import sys
import types

getpass_module = types.ModuleType("getpass")
getpass_module.getpass = lambda prompt: "test-key"
sys.modules["getpass"] = getpass_module

uvicorn_module = types.ModuleType("uvicorn")
uvicorn_module.run = lambda app, **kwargs: importlib.import_module("src.config")
sys.modules["uvicorn"] = uvicorn_module
runpy.run_path(sys.argv[1], run_name="__main__")
"""
    environment = os.environ.copy()
    environment.pop("PYTHONPATH", None)
    result = subprocess.run(
        [sys.executable, "-c", code, str(script)],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
