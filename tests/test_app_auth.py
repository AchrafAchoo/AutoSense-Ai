from fastapi.testclient import TestClient

from src.app.auth import AuthStore
from src.app.main import create_app
from src.mcp_server.tools import ApprovalService


class StubAgent:
    def __init__(self):
        self.calls = []

    def invoke(self, request, user):
        self.calls.append((request, user))
        return {"status": "ok"}


def test_registration_creates_standard_user_and_rejects_duplicate(tmp_path):
    database = tmp_path / "registration.sqlite3"
    users = AuthStore(database)
    app = create_app(
        db_path=database,
        auth_store=users,
        agent=StubAgent(),
        secret_key="s" * 32,
        approval_service=ApprovalService("a" * 32),
    )
    client = TestClient(app)

    registration = client.post(
        "/auth/register",
        json={"username": " NewDriver ", "password": "a sufficiently long password"},
    )
    assert registration.status_code == 201
    token = registration.json()["access_token"]
    user = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert user.json()["username"] == "newdriver"
    assert user.json()["groups"] == ["tous"]

    duplicate = client.post(
        "/auth/register",
        json={"username": "NEWDRIVER", "password": "another sufficiently long password"},
    )
    assert duplicate.status_code == 409
    assert client.post(
        "/auth/register",
        json={"username": "short-password", "password": "short"},
    ).status_code == 422


def test_authentication_protects_chat_and_preserves_groups(tmp_path):
    database = tmp_path / "app.sqlite3"
    users = AuthStore(database)
    users.add_user("dispatcher", "a sufficiently long password", ["fleet-a"])
    agent = StubAgent()
    app = create_app(
        db_path=database,
        auth_store=users,
        agent=agent,
        secret_key="s" * 32,
        approval_service=ApprovalService("a" * 32),
    )
    client = TestClient(app)

    assert client.post("/chat", json={"query": "hello"}).status_code == 401
    assert client.post(
        "/auth/login", json={"username": "dispatcher", "password": "wrong password"}
    ).status_code == 401
    login = client.post(
        "/auth/login",
        json={"username": "DISPATCHER", "password": "a sufficiently long password"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    response = client.post(
        "/chat",
        json={"intent": "question", "query": "Where is the fuse?"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.json() == {"status": "ok"}
    assert agent.calls[0][1].groupes_acces == ("fleet-a",)
    assert client.get(
        "/auth/me", headers={"Authorization": "Bearer invalid"}
    ).status_code == 401


def test_work_order_chat_requires_idempotency_and_no_approval_mint_route(tmp_path):
    database = tmp_path / "app.sqlite3"
    users = AuthStore(database)
    users.add_user("dispatcher", "a sufficiently long password", ["fleet-a"])
    app = create_app(
        db_path=database,
        auth_store=users,
        agent=StubAgent(),
        secret_key="s" * 32,
        approval_service=ApprovalService("a" * 32),
    )
    client = TestClient(app)
    token = client.post(
        "/auth/login",
        json={"username": "dispatcher", "password": "a sufficiently long password"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    response = client.post(
        "/chat",
        headers=headers,
        json={
            "intent": "create_work_order",
            "garage_id": "partner-lyon-01",
            "vehicle_id": "fleet-42",
            "description": "Inspect brakes",
        },
    )

    assert response.status_code == 422
    assert any(route.path == "/approvals/work-orders" for route in app.routes)


def test_manager_approval_is_authenticated_and_bound_to_preview(tmp_path):
    database = tmp_path / "app.sqlite3"
    users = AuthStore(database)
    users.add_user("dispatcher", "a sufficiently long password", ["conducteur"])
    users.add_user("manager", "another sufficiently long password", ["gestionnaire"])
    app = create_app(
        db_path=database,
        auth_store=users,
        secret_key="s" * 32,
        approval_service=ApprovalService("a" * 32),
    )
    client = TestClient(app)
    requester_token = client.post(
        "/auth/login",
        json={"username": "dispatcher", "password": "a sufficiently long password"},
    ).json()["access_token"]
    manager_token = client.post(
        "/auth/login",
        json={"username": "manager", "password": "another sufficiently long password"},
    ).json()["access_token"]
    requester_headers = {"Authorization": f"Bearer {requester_token}"}
    manager_headers = {"Authorization": f"Bearer {manager_token}"}
    requester_id = client.get("/auth/me", headers=requester_headers).json()["user_id"]
    history = client.post(
        "/chat",
        headers=requester_headers,
        json={"intent": "get_vehicle_history", "vehicle_id": "fleet-42"},
    ).json()
    open_orders = client.post(
        "/chat",
        headers=requester_headers,
        json={"intent": "get_open_work_orders", "vehicle_id": "fleet-42"},
    ).json()
    assert history["history"][0]["history_id"] == "history-demo-001"
    assert open_orders["work_orders"][0]["work_order_id"] == "open-demo-001"
    order = {
        "intent": "create_work_order",
        "garage_id": "partner-lyon-01",
        "vehicle_id": "fleet-42",
        "title": "Brake inspection",
        "description": "Inspect the front brakes.",
        "idempotency_key": "approved-order-1",
    }

    preview = client.post("/chat", json=order, headers=requester_headers).json()
    assert preview["status"] == "approval_required"
    approval_request = {
        "requester_user_id": requester_id,
        "content": preview["content"],
        "idempotency_key": preview["idempotency_key"],
        "approved": True,
    }
    assert client.post(
        "/approvals/work-orders",
        json=approval_request,
        headers=requester_headers,
    ).status_code == 403
    assert client.post(
        "/approvals/work-orders",
        json=approval_request,
    ).status_code == 401

    approved = client.post(
        "/approvals/work-orders",
        json=approval_request,
        headers=manager_headers,
    )
    assert approved.status_code == 200
    token = approved.json()["approval_token"]

    changed = client.post(
        "/chat",
        json={**order, "description": "Replace the brakes.", "approval_token": token},
        headers=requester_headers,
    )
    assert changed.status_code == 200
    assert changed.json()["status"] == "rejected"

    created = client.post(
        "/chat",
        json={**order, "approval_token": token},
        headers=requester_headers,
    )
    assert created.status_code == 200
    assert created.json()["status"] == "created"


def test_approval_rejects_unregistered_garage_and_unknown_requester(tmp_path):
    database = tmp_path / "app.sqlite3"
    users = AuthStore(database)
    users.add_user("manager", "another sufficiently long password", ["gestionnaire"])
    app = create_app(
        db_path=database,
        auth_store=users,
        secret_key="s" * 32,
        approval_service=ApprovalService("a" * 32),
    )
    client = TestClient(app)
    manager_token = client.post(
        "/auth/login",
        json={"username": "manager", "password": "another sufficiently long password"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {manager_token}"}
    content = {
        "garage_id": "unregistered-garage",
        "vehicle_id": "fleet-42",
        "title": "Inspection",
        "description": "Inspect the vehicle.",
    }

    response = client.post(
        "/approvals/work-orders",
        headers=headers,
        json={
            "requester_user_id": "missing-user",
            "content": content,
            "idempotency_key": "request-1",
            "approved": True,
        },
    )
    assert response.status_code == 404

    requester = AuthStore(database).authenticate(
        "manager", "another sufficiently long password"
    )
    response = client.post(
        "/approvals/work-orders",
        headers=headers,
        json={
            "requester_user_id": requester.user_id,
            "content": content,
            "idempotency_key": "request-1",
            "approved": True,
        },
    )
    assert response.status_code == 400


def test_vision_endpoint_requires_auth_and_cleans_uploaded_image(
    monkeypatch, tmp_path
):
    from io import BytesIO

    from PIL import Image

    from src.rag.chain import AnswerCard

    figures = tmp_path / "figures"
    monkeypatch.setenv("FIGURES_DIR", str(figures))
    database = tmp_path / "vision.sqlite3"
    users = AuthStore(database)
    users.add_user("dispatcher", "a sufficiently long password", ["fleet-a"])

    class VisionAdapter:
        def __init__(self):
            self.calls = []

        def generate(self, image_path, prompt):
            self.calls.append((image_path, prompt))
            assert image_path.exists()
            return "A warning symbol is visible."

    vision = VisionAdapter()
    answer_calls = []

    def rag_answer(query, user):
        answer_calls.append((query, user))
        return AnswerCard(
            status="answered",
            answer="Le document associe ce voyant à une vérification.",
            citations=[],
            uncertainties=["À confirmer avec le manuel du véhicule."],
        )

    app = create_app(
        db_path=database,
        auth_store=users,
        agent=StubAgent(),
        secret_key="s" * 32,
        approval_service=ApprovalService("a" * 32),
        vlm_adapter=vision,
        rag_answer_fn=rag_answer,
    )
    client = TestClient(app)
    image_bytes = BytesIO()
    Image.new("RGB", (2, 2), "red").save(image_bytes, format="PNG")

    unauthenticated = client.post(
        "/vision/analyze?prompt=Describe%20the%20light",
        content=image_bytes.getvalue(),
        headers={"Content-Type": "image/png"},
    )
    assert unauthenticated.status_code == 401

    token = client.post(
        "/auth/login",
        json={"username": "dispatcher", "password": "a sufficiently long password"},
    ).json()["access_token"]
    response = client.post(
        "/vision/analyze?prompt=Describe%20the%20light",
        content=image_bytes.getvalue(),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "image/png",
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "description": "A warning symbol is visible.",
        "answer": {
            "status": "answered",
            "answer": "Le document associe ce voyant à une vérification.",
            "citations": [],
            "uncertainties": ["À confirmer avec le manuel du véhicule."],
            "clarification_question": None,
        },
    }
    assert len(vision.calls) == 1
    assert "User question: Describe the light" in vision.calls[0][1]
    assert len(answer_calls) == 1
    assert "Description visuelle : A warning symbol is visible." in answer_calls[0][0]
    assert "Question : Describe the light" in answer_calls[0][0]
    assert answer_calls[0][1].groupes_acces == ("fleet-a",)
    assert not list(figures.iterdir())


def test_vision_endpoint_rejects_invalid_image_payload(tmp_path):
    database = tmp_path / "vision-invalid.sqlite3"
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
    token = client.post(
        "/auth/login",
        json={"username": "dispatcher", "password": "a sufficiently long password"},
    ).json()["access_token"]

    response = client.post(
        "/vision/analyze?prompt=Describe",
        content=b"not an image",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "image/png",
        },
    )

    assert response.status_code == 400
