import anyio
import json

from mcp.shared.memory import create_connected_server_and_client_session

from src.mcp_server.server import create_mcp_server
from src.mcp_server.tools import ApprovalService, SimulatedMCPServer


def _json_result(result):
    assert not result.isError
    content = [item for item in result.content if getattr(item, "text", None)]
    parsed = [json.loads(item.text) for item in content]
    return [item.get("result", item) for item in parsed]


def test_server_registers_and_runs_the_four_protocol_tools(tmp_path):
    tools = SimulatedMCPServer(
        tmp_path / "fleet.sqlite3",
        ApprovalService("x" * 32),
    )
    server = create_mcp_server(tools, user_id_provider=lambda: "user-1")

    async def exercise_protocol():
        async with create_connected_server_and_client_session(server) as session:
            registered = await session.list_tools()
            names = {tool.name for tool in registered.tools}
            assert names == {
                "get_vehicle_history",
                "get_open_work_orders",
                "get_partner_garages",
                "create_work_order",
            }

            history = _json_result(
                await session.call_tool(
                    "get_vehicle_history", {"vehicle_id": "fleet-42"}
                )
            )
            assert history[0]["history_id"] == "history-demo-001"

            open_orders = _json_result(
                await session.call_tool(
                    "get_open_work_orders", {"vehicle_id": "fleet-42"}
                )
            )
            assert open_orders[0]["work_order_id"] == "open-demo-001"

            garages = _json_result(
                await session.call_tool(
                    "get_partner_garages", {"city": "Lyon"}
                )
            )
            assert [garage["garage_id"] for garage in garages] == ["partner-lyon-01"]

            unapproved = await session.call_tool(
                "create_work_order",
                {
                    "vehicle_id": "fleet-42",
                    "garage_id": "partner-lyon-01",
                    "title": "Brake inspection",
                    "description": "Inspect the front brakes.",
                    "approval_token": "",
                    "idempotency_key": "mcp-request-1",
                },
            )
            assert unapproved.isError

            content = {
                "garage_id": "partner-lyon-01",
                "vehicle_id": "fleet-42",
                "title": "Brake inspection",
                "description": "Inspect the front brakes.",
            }
            token = tools.approvals.approve(
                action="create_work_order",
                content=content,
                user_id="user-1",
                idempotency_key="mcp-request-1",
                reviewer_id="fleet-reviewer",
            )
            created = _json_result(
                await session.call_tool(
                    "create_work_order",
                    {
                        **content,
                        "approval_token": token,
                        "idempotency_key": "mcp-request-1",
                    },
                )
            )
            assert created[0]["status"] == "created"
            orders_after_create = _json_result(
                await session.call_tool(
                    "get_open_work_orders", {"vehicle_id": "fleet-42"}
                )
            )
            assert any(
                order["title"] == "Brake inspection" for order in orders_after_create
            )

    anyio.run(exercise_protocol, backend="asyncio")


def test_read_tools_use_synthetic_sqlite_records(tmp_path):
    server = SimulatedMCPServer(
        tmp_path / "fleet.sqlite3",
        ApprovalService("x" * 32),
    )

    assert server.get_vehicle_history("fleet-42")
    assert server.get_vehicle_history("unknown-vehicle") == []
    assert server.get_open_work_orders("fleet-42", user_id="user-1")
    assert server.get_open_work_orders("unknown-vehicle", user_id="user-1") == []
