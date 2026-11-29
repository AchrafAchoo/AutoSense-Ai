from typing import Any, Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from src.mcp_server.tools import ApprovalError, SimulatedMCPServer
from src.rag.chain import answer


Intent = Literal[
    "question",
    "list_partner_garages",
    "get_vehicle_history",
    "get_open_work_orders",
    "create_work_order",
]


class AgentState(TypedDict, total=False):
    request: dict[str, Any]
    user: Any
    intent: Intent
    result: dict[str, Any]


def build_agent(
    mcp_server: SimulatedMCPServer,
    *,
    answer_fn: Any = answer,
) -> Any:
    """Create a deterministic LangGraph workflow over RAG and local MCP tools."""

    def route(state: AgentState) -> dict[str, Any]:
        intent = state["request"].get("intent", "question")
        return {"intent": intent}

    def next_step(state: AgentState) -> str:
        return state["intent"]

    def answer_question(state: AgentState) -> dict[str, Any]:
        response = answer_fn(state["request"]["query"], state["user"])
        return {"result": response.model_dump(mode="json")}

    def list_garages(state: AgentState) -> dict[str, Any]:
        garages = mcp_server.list_partner_garages(state["request"].get("city"))
        return {"result": {"status": "ok", "garages": garages}}

    def get_vehicle_history(state: AgentState) -> dict[str, Any]:
        history = mcp_server.get_vehicle_history(state["request"]["vehicle_id"])
        return {"result": {"status": "ok", "history": history}}

    def get_open_work_orders(state: AgentState) -> dict[str, Any]:
        orders = mcp_server.get_open_work_orders(
            state["request"]["vehicle_id"],
            user_id=state["user"].user_id,
        )
        return {"result": {"status": "ok", "work_orders": orders}}

    def create_work_order(state: AgentState) -> dict[str, Any]:
        request = state["request"]
        user = state["user"]
        content = {
            "garage_id": request["garage_id"],
            "vehicle_id": request["vehicle_id"].strip(),
            "title": (request.get("title") or request["description"]).strip(),
            "description": request["description"].strip(),
        }
        idempotency_key = request["idempotency_key"].strip()
        try:
            result = mcp_server.create_work_order(
                user_id=user.user_id,
                **content,
                approval_token=request.get("approval_token"),
                idempotency_key=idempotency_key,
            )
        except ApprovalError:
            if request.get("approval_token"):
                return {
                    "result": {
                        "status": "rejected",
                        "message": "Approval does not match this user and exact work order.",
                    }
                }
            return {
                "result": {
                    "status": "approval_required",
                    "action": "create_work_order",
                    "content": content,
                    "idempotency_key": idempotency_key,
                    "message": "A human reviewer must approve this exact work order.",
                }
            }
        except ValueError as exc:
            return {"result": {"status": "rejected", "message": str(exc)}}
        return {"result": result}

    graph = StateGraph(AgentState)
    graph.add_node("route", route)
    graph.add_node("question", answer_question)
    graph.add_node("list_partner_garages", list_garages)
    graph.add_node("get_vehicle_history", get_vehicle_history)
    graph.add_node("get_open_work_orders", get_open_work_orders)
    graph.add_node("create_work_order", create_work_order)
    graph.add_edge(START, "route")
    graph.add_conditional_edges(
        "route",
        next_step,
        {
            "question": "question",
            "list_partner_garages": "list_partner_garages",
            "get_vehicle_history": "get_vehicle_history",
            "get_open_work_orders": "get_open_work_orders",
            "create_work_order": "create_work_order",
        },
    )
    graph.add_edge("question", END)
    graph.add_edge("list_partner_garages", END)
    graph.add_edge("get_vehicle_history", END)
    graph.add_edge("get_open_work_orders", END)
    graph.add_edge("create_work_order", END)
    return graph.compile()


class Agent:
    """Small wrapper that keeps LangGraph request construction mockable."""

    def __init__(self, graph: Any) -> None:
        self.graph = graph

    def invoke(self, request: dict[str, Any], user: Any) -> dict[str, Any]:
        return self.graph.invoke({"request": request, "user": user})["result"]
