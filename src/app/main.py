from pathlib import Path
from typing import Any, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, status
from pydantic import BaseModel, Field, StrictBool, model_validator

from src.agent.graph import Agent, build_agent
from src.app.auth import AuthStore, AuthenticatedUser, SessionTokens
from src.config import Settings
from src.mcp_server.tools import ApprovalService, SimulatedMCPServer


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=1, max_length=1024)


class LoginResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class WorkOrderPreview(BaseModel):
    model_config = {"extra": "forbid"}

    garage_id: str = Field(min_length=1, max_length=128)
    vehicle_id: str = Field(min_length=1, max_length=128)
    title: str = Field(min_length=1, max_length=256)
    description: str = Field(min_length=1, max_length=2000)


class WorkOrderApprovalRequest(BaseModel):
    model_config = {"extra": "forbid"}

    requester_user_id: str = Field(min_length=1, max_length=128)
    content: WorkOrderPreview
    idempotency_key: str = Field(min_length=1, max_length=128)
    approved: StrictBool

    @model_validator(mode="after")
    def require_normalized_values(self) -> "WorkOrderApprovalRequest":
        if (
            not self.idempotency_key.strip()
            or self.idempotency_key != self.idempotency_key.strip()
        ):
            raise ValueError("idempotency_key must be non-empty and normalized.")
        if any(
            not value.strip() or value != value.strip()
            for value in self.content.model_dump().values()
        ):
            raise ValueError("Preview fields must be non-empty and normalized.")
        return self


class ChatRequest(BaseModel):
    intent: Literal[
        "question",
        "list_partner_garages",
        "get_vehicle_history",
        "get_open_work_orders",
        "create_work_order",
    ] = "question"
    query: str | None = Field(default=None, max_length=4000)
    city: str | None = Field(default=None, max_length=100)
    garage_id: str | None = Field(default=None, max_length=128)
    vehicle_id: str | None = Field(default=None, max_length=128)
    title: str | None = Field(default=None, max_length=256)
    description: str | None = Field(default=None, max_length=2000)
    approval_token: str | None = Field(default=None, max_length=2048)
    idempotency_key: str | None = Field(default=None, max_length=128)

    @model_validator(mode="after")
    def validate_intent_fields(self) -> "ChatRequest":
        if self.intent == "question" and not (self.query and self.query.strip()):
            raise ValueError("A non-empty query is required.")
        if self.intent in {"get_vehicle_history", "get_open_work_orders"} and not (
            self.vehicle_id and self.vehicle_id.strip()
        ):
            raise ValueError("A non-empty vehicle_id is required.")
        if self.intent == "create_work_order":
            required = (self.garage_id, self.vehicle_id, self.description, self.idempotency_key)
            if any(not value or not value.strip() for value in required):
                raise ValueError(
                    "garage_id, vehicle_id, description, and idempotency_key are required."
                )
        return self

    def agent_input(self) -> dict[str, Any]:
        return self.model_dump(exclude_none=True)


def create_app(
    *,
    db_path: str | Path | None = None,
    auth_store: AuthStore | None = None,
    agent: Any | None = None,
    secret_key: str | bytes | None = None,
    approval_service: ApprovalService | None = None,
    include_ui: bool = False,
) -> FastAPI:
    """Create the local API; credentials and approval secret are always injected/env-only."""
    settings = Settings()
    database = db_path or settings.DB_PATH
    store = auth_store or AuthStore(database)
    tokens = SessionTokens(secret_key) if secret_key is not None else SessionTokens.from_env()
    approvals = approval_service or ApprovalService.from_env()
    mcp_server = SimulatedMCPServer(
        database,
        approvals=approvals,
    )
    agent_instance = agent or Agent(build_agent(mcp_server))

    app = FastAPI(title="AutoSense", version="0.1.0")
    app.state.auth_store = store
    app.state.session_tokens = tokens
    app.state.agent = agent_instance
    app.state.mcp_server = mcp_server
    app.state.approval_service = approvals

    def current_user(authorization: str | None = Header(default=None)) -> AuthenticatedUser:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        user_id = tokens.user_id_from_token(authorization[7:])
        user = store.get_user(user_id) if user_id else None
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired credentials.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return user

    @app.post("/auth/login", response_model=LoginResponse)
    def login(payload: LoginRequest) -> LoginResponse:
        user = store.authenticate(payload.username, payload.password)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid username or password.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return LoginResponse(access_token=tokens.issue(user.user_id))

    @app.get("/auth/me")
    def me(user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
        return {"user_id": user.user_id, "username": user.username, "groups": user.groups}

    @app.post("/chat")
    def chat(
        payload: ChatRequest,
        user: AuthenticatedUser = Depends(current_user),
    ) -> dict[str, Any]:
        return agent_instance.invoke(payload.agent_input(), user)

    @app.post("/approvals/work-orders")
    def approve_work_order(
        payload: WorkOrderApprovalRequest,
        reviewer: AuthenticatedUser = Depends(current_user),
    ) -> dict[str, str]:
        if "gestionnaire" not in reviewer.groups:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only fleet managers may approve work orders.",
            )
        if payload.approved is not True:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Explicit approval is required.",
            )
        if store.get_user(payload.requester_user_id) is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Requester not found.",
            )
        content = payload.content.model_dump()
        if payload.content.garage_id not in {
            garage["garage_id"] for garage in mcp_server.get_partner_garages()
        }:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Work orders may only be assigned to partner garages.",
            )
        token = approvals.approve(
            action="create_work_order",
            content=content,
            user_id=payload.requester_user_id,
            idempotency_key=payload.idempotency_key,
            reviewer_id=reviewer.user_id,
        )
        return {"approval_token": token}

    if include_ui:
        mount_gradio_ui(app)
    return app


def mount_gradio_ui(app: FastAPI) -> None:
    """Mount a small authenticated Gradio client for documentary questions."""
    import gradio as gr
    from gradio.routes import mount_gradio_app

    auth_store: AuthStore = app.state.auth_store
    tokens: SessionTokens = app.state.session_tokens
    agent: Agent = app.state.agent

    with gr.Blocks(title="AutoSense") as interface:
        session_token = gr.State("")
        gr.Markdown("# AutoSense — assistant documentaire")
        username = gr.Textbox(label="Identifiant")
        password = gr.Textbox(label="Mot de passe", type="password")
        login_button = gr.Button("Se connecter")
        login_status = gr.Textbox(label="État", interactive=False)
        question = gr.Textbox(label="Question")
        ask_button = gr.Button("Poser la question")
        response = gr.JSON(label="Réponse")

        def sign_in(name: str, secret: str) -> tuple[str, str]:
            user = auth_store.authenticate(name, secret)
            if user is None:
                return "", "Identifiant ou mot de passe invalide."
            return tokens.issue(user.user_id), "Connecté."

        def ask(token: str, query: str) -> dict[str, Any]:
            user_id = tokens.user_id_from_token(token)
            user = auth_store.get_user(user_id) if user_id else None
            if user is None:
                return {"status": "unauthorized", "message": "Connectez-vous à nouveau."}
            return agent.invoke({"intent": "question", "query": query}, user)

        login_button.click(sign_in, [username, password], [session_token, login_status])
        ask_button.click(ask, [session_token, question], response)

    mount_gradio_app(app, interface, path="/ui")
