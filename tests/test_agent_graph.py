from types import SimpleNamespace

from src.agent.graph import Agent, build_agent
from src.mcp_server.tools import ApprovalService, SimulatedMCPServer


def test_graph_routes_rag_and_partner_search(tmp_path):
    calls = []

    def answer_fn(question, user):
        calls.append((question, user.user_id, user.groupes_acces))
        return SimpleNamespace(model_dump=lambda **kwargs: {"status": "answered"})

    server = SimulatedMCPServer(tmp_path / "agent.sqlite3", ApprovalService("x" * 32))
    agent = Agent(build_agent(server, answer_fn=answer_fn))
    user = SimpleNamespace(user_id="user-1", groupes_acces=("fleet-a",))

    assert agent.invoke({"intent": "question", "query": "Question"}, user) == {
        "status": "answered"
    }
    assert calls == [("Question", "user-1", ("fleet-a",))]
    result = agent.invoke({"intent": "list_partner_garages"}, user)
    assert result["status"] == "ok"
    assert all(item["garage_id"].startswith("partner-") for item in result["garages"])
    history = agent.invoke(
        {"intent": "get_vehicle_history", "vehicle_id": "fleet-42"}, user
    )
    assert history["history"][0]["history_id"] == "history-demo-001"
    orders = agent.invoke(
        {"intent": "get_open_work_orders", "vehicle_id": "fleet-42"}, user
    )
    assert orders["work_orders"][0]["work_order_id"] == "open-demo-001"


def test_work_order_graph_requests_approval_before_side_effect(tmp_path):
    server = SimulatedMCPServer(tmp_path / "agent.sqlite3", ApprovalService("x" * 32))
    agent = Agent(build_agent(server))
    user = SimpleNamespace(user_id="user-1", groupes_acces=("fleet-a",))
    request = {
        "intent": "create_work_order",
        "garage_id": "partner-lyon-01",
        "vehicle_id": "fleet-42",
        "description": "Inspect brakes",
        "idempotency_key": "req-1",
    }

    preview = agent.invoke(request, user)
    assert preview["status"] == "approval_required"
    approval = server.approvals.approve(
        action="create_work_order",
        content=preview["content"],
        user_id=user.user_id,
        idempotency_key=request["idempotency_key"],
        reviewer_id="reviewer-1",
    )
    result = agent.invoke({**request, "approval_token": approval}, user)
    assert result["status"] == "created"
