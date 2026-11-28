from uuid import uuid4

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from mangum import Mangum

from app import modules as tool_modules
from app.adapters.api import chat, health, summary
from app.adapters.api.errors import install_error_handling
from app.adapters.bedrock.converse import BedrockConverseModel, make_client
from app.adapters.clock import VietnamClock
from app.adapters.dynamodb.conversations import DynamoConversationStore
from app.adapters.dynamodb.finance import DynamoFinanceReader
from app.adapters.dynamodb.table import open_table
from app.adapters.prompts import read_system_prompt
from app.application.chat import ChatService, UserScope
from app.application.orchestrator import Orchestrator
from app.application.registry import discover
from app.application.summary import SummaryService
from app.config import BedrockSettings, Settings, get_settings


def new_conversation_id() -> str:
    return f"conv-{uuid4().hex[:12]}"


def build_services(
    settings: Settings, bedrock: BedrockSettings
) -> tuple[ChatService, SummaryService]:
    """Composition root: the only place that picks concrete adapters. No network calls."""
    table = open_table(settings.table_name)
    clock = VietnamClock(settings.demo_today)
    model = BedrockConverseModel(make_client(bedrock.region), bedrock.model_id, bedrock.max_tokens)

    def scope_for(user_id: str) -> UserScope:
        return UserScope(
            DynamoFinanceReader(table, user_id), DynamoConversationStore(table, user_id)
        )

    chat_service = ChatService(
        Orchestrator(model, discover(tool_modules, settings.enabled_tools)),
        read_system_prompt(settings.prompt_version),
        scope_for,
        clock,
        new_conversation_id,
    )
    summary_service = SummaryService(lambda uid: DynamoFinanceReader(table, uid), clock)
    return chat_service, summary_service


def create_app(
    settings: Settings | None = None,
    chat_service: ChatService | None = None,
    summary_service: SummaryService | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="Ví Bạn API")
    if chat_service is None or summary_service is None:
        default_chat, default_summary = build_services(settings, BedrockSettings())
        chat_service = chat_service or default_chat
        summary_service = summary_service or default_summary
    app.state.chat_service = chat_service
    app.state.summary_service = summary_service
    # Order matters: the last middleware added is the outermost, and CORS must wrap
    # every response, including 500s.
    install_error_handling(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type"],
    )
    app.include_router(health.router)
    app.include_router(chat.router)
    app.include_router(summary.router)
    return app


app = create_app()
handler = Mangum(app)
