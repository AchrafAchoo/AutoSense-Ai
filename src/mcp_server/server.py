import os
from collections.abc import Callable
from typing import Any

from mcp.server.fastmcp import FastMCP

from src.config import Settings
from src.mcp_server.tools import ApprovalService, SimulatedMCPServer


def _configured_user_id() -> str:
    user_id = os.environ.get("AUTODOC_MCP_USER_ID", "").strip()
    if not user_id:
        raise RuntimeError(
            "Set AUTODOC_MCP_USER_ID to the authenticated local operator before "
            "calling MCP work-order tools."
        )
    return user_id


def create_mcp_server(
    tools: SimulatedMCPServer,
    *,
    user_id_provider: Callable[[], str] = _configured_user_id,
) -> FastMCP:
    """Register the simulated fleet tools on the MCP protocol server."""
    mcp = FastMCP("AutoSense Fleet Tools")

    @mcp.tool()
    def get_vehicle_history(vehicle_id: str) -> list[dict[str, str]]:
        """Return synthetic past interventions for a vehicle."""
        return tools.get_vehicle_history(vehicle_id)

    @mcp.tool()
    def get_open_work_orders(vehicle_id: str) -> list[dict[str, str]]:
        """Return synthetic and locally-created open work orders for a vehicle."""
        return tools.get_open_work_orders(vehicle_id, user_id=user_id_provider())

    @mcp.tool()
    def get_partner_garages(city: str | None = None) -> list[dict[str, str]]:
        """Return only the configured partner garages, optionally filtered by city."""
        return tools.get_partner_garages(city)

    @mcp.tool()
    def create_work_order(
        vehicle_id: str,
        garage_id: str,
        title: str,
        description: str,
        approval_token: str,
        idempotency_key: str,
    ) -> dict[str, Any]:
        """Create an open work order after exact-content human approval."""
        return tools.create_work_order(
            user_id=user_id_provider(),
            vehicle_id=vehicle_id,
            garage_id=garage_id,
            title=title,
            description=description,
            approval_token=approval_token,
            idempotency_key=idempotency_key,
        )

    return mcp


def main() -> None:
    tools = SimulatedMCPServer(
        Settings().DB_PATH,
        approvals=ApprovalService.from_env(),
    )
    user_id = _configured_user_id()
    create_mcp_server(
        tools,
        user_id_provider=lambda: user_id,
    ).run(transport="stdio")


if __name__ == "__main__":
    main()
