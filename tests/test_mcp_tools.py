import pytest

from src.mcp_server.tools import (
    ApprovalError,
    ApprovalService,
    IdempotencyConflict,
    SimulatedMCPServer,
)


def _server(tmp_path):
    return SimulatedMCPServer(
        tmp_path / "tools.sqlite3",
        ApprovalService("x" * 32),
    )


def _approval(
    server,
    *,
    user_id="user-1",
    garage_id="partner-lyon-01",
    description="Inspect brakes",
    idempotency_key="request-1",
):
    content = {
        "garage_id": garage_id,
        "vehicle_id": "fleet-42",
        "title": description,
        "description": description,
    }
    return server.approvals.approve(
        action="create_work_order",
        content=content,
        user_id=user_id,
        idempotency_key=idempotency_key,
        reviewer_id="human-reviewer",
    )


def test_work_order_requires_user_content_bound_human_approval(tmp_path):
    server = _server(tmp_path)
    with pytest.raises(ApprovalError, match="approval"):
        server.create_work_order(
            user_id="user-1",
            garage_id="partner-lyon-01",
            vehicle_id="fleet-42",
            description="Inspect brakes",
            approval_token=None,
            idempotency_key="request-1",
        )

    token = _approval(server)
    with pytest.raises(ApprovalError, match="does not match"):
        server.create_work_order(
            user_id="different-user",
            garage_id="partner-lyon-01",
            vehicle_id="fleet-42",
            description="Inspect brakes",
            approval_token=token,
            idempotency_key="request-1",
        )
    with pytest.raises(ApprovalError, match="does not match"):
        server.create_work_order(
            user_id="user-1",
            garage_id="partner-lyon-01",
            vehicle_id="fleet-42",
            description="Replace brakes",
            approval_token=token,
            idempotency_key="request-1",
        )
    with pytest.raises(ApprovalError, match="does not match"):
        server.create_work_order(
            user_id="user-1",
            garage_id="partner-lyon-01",
            vehicle_id="fleet-42",
            description="Inspect brakes",
            approval_token=token,
            idempotency_key="request-2",
        )


def test_work_order_requires_partner_and_is_idempotent(tmp_path):
    server = _server(tmp_path)
    token = _approval(server)
    with pytest.raises(ValueError, match="partner"):
        server.create_work_order(
            user_id="user-1",
            garage_id="unknown-garage",
            vehicle_id="fleet-42",
            description="Inspect brakes",
            approval_token=token,
            idempotency_key="request-1",
        )

    first = server.create_work_order(
        user_id="user-1",
        garage_id="partner-lyon-01",
        vehicle_id="fleet-42",
        description="Inspect brakes",
        approval_token=token,
        idempotency_key="request-1",
    )
    replay = server.create_work_order(
        user_id="user-1",
        garage_id="partner-lyon-01",
        vehicle_id="fleet-42",
        description="Inspect brakes",
        approval_token=None,
        idempotency_key="request-1",
    )
    assert first == replay
    with pytest.raises(IdempotencyConflict):
        server.create_work_order(
            user_id="user-1",
            garage_id="partner-lyon-01",
            vehicle_id="fleet-42",
            description="Different work",
            approval_token=_approval(server, description="Different work"),
            idempotency_key="request-1",
        )


def test_garage_search_only_returns_partner_records(tmp_path):
    server = _server(tmp_path)

    assert server.list_partner_garages("lyon") == [
        {"garage_id": "partner-lyon-01", "name": "Garage Rhône Auto", "city": "Lyon"}
    ]
