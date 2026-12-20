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
