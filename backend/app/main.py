from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import uuid4

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from mangum import Mangum

from app import modules as tool_modules
from app.adapters.api import challenge, chat, health, reminder_writes, reminders, session, summary
from app.adapters.api.errors import install_error_handling
from app.adapters.clock import VietnamClock
from app.adapters.dynamodb.challenges import DynamoChallengeWriter
from app.adapters.dynamodb.conversations import DynamoConversationStore
from app.adapters.dynamodb.finance import DynamoFinanceReader
from app.adapters.dynamodb.rate import DynamoRateCounter
from app.adapters.dynamodb.recurring import DynamoRecurringWriter
from app.adapters.dynamodb.requests import DynamoRequestLedger
from app.adapters.dynamodb.sessions import DynamoSessionStore
from app.adapters.dynamodb.table import open_table
from app.adapters.model_factory import build_model
from app.adapters.prompts import read_system_prompt
from app.application.challenges import ChallengeScope, ChallengeService
from app.application.chat import ChatService, Clock, UserScope
from app.application.limits import RateLimiter
from app.application.llm import LanguageModel
from app.application.orchestrator import Orchestrator
from app.application.registry import discover
from app.application.reminder_writes import ReminderWriteService, WriteScope
from app.application.reminders import ReminderService
from app.application.safety import GuardedChat
from app.application.sessions import SessionService
from app.application.summary import SummaryService
from app.config import BedrockSettings, DeepSeekSettings, Settings, get_settings

if TYPE_CHECKING:
    from mypy_boto3_dynamodb.service_resource import Table


def new_conversation_id() -> str:
    return f"conv-{uuid4().hex[:12]}"


@dataclass(frozen=True, slots=True)
class Services:
    chat: GuardedChat
    summary: SummaryService
    reminders: ReminderService
    reminder_writes: ReminderWriteService
    challenges: ChallengeService
    sessions: SessionService


def build_services(
    settings: Settings,
    table: Table,
    model: LanguageModel,
    clock: Clock,
    new_id: Callable[[], str] = new_conversation_id,
) -> Services:
    """Composition root: the only place that picks concrete adapters. No network calls."""

    def scope_for(user_id: str) -> UserScope:
        return UserScope(
            DynamoFinanceReader(table, user_id), DynamoConversationStore(table, user_id)
        )

    chat_service = ChatService(
        Orchestrator(model, discover(tool_modules, settings.enabled_tools)),
        read_system_prompt(settings.prompt_version),
        scope_for,
        clock,
        new_id,
    )

    def write_scope_for(user_id: str) -> WriteScope:
        return WriteScope(
            DynamoFinanceReader(table, user_id),
            DynamoRecurringWriter(table, user_id),
            DynamoRequestLedger(table, user_id),
        )

    def challenge_scope_for(user_id: str) -> ChallengeScope:
        return ChallengeScope(
            DynamoFinanceReader(table, user_id),
            DynamoChallengeWriter(table, user_id),
            DynamoRequestLedger(table, user_id),
        )

    write_limiter = RateLimiter(lambda uid: DynamoRateCounter(table, uid), clock, scope="reminders")
    limiter = RateLimiter(lambda uid: DynamoRateCounter(table, uid), clock)
    return Services(
        chat=GuardedChat(chat_service, lambda uid: DynamoRequestLedger(table, uid), clock, limiter),
        summary=SummaryService(lambda uid: DynamoFinanceReader(table, uid), clock),
        reminders=ReminderService(lambda uid: DynamoFinanceReader(table, uid), clock),
        reminder_writes=ReminderWriteService(write_scope_for, clock, write_limiter),
        # Shares the write limiter with reminders: one budget for every write the app makes.
        challenges=ChallengeService(challenge_scope_for, clock, write_limiter),
        sessions=SessionService(
            DynamoSessionStore(table),
            lambda uid: DynamoFinanceReader(table, uid),
            clock,
            RateLimiter(lambda uid: DynamoRateCounter(table, uid), clock, scope="sessions"),
        ),
    )


def default_services(settings: Settings) -> Services:
    model = build_model(settings.llm_provider, BedrockSettings(), DeepSeekSettings())
    return build_services(
        settings, open_table(settings.table_name), model, VietnamClock(settings.demo_today)
    )


def create_app(settings: Settings | None = None, services: Services | None = None) -> FastAPI:
    settings = settings or get_settings()
    services = services or default_services(settings)
    app = FastAPI(title="Ví Bạn API")
    app.state.chat_service = services.chat
    app.state.summary_service = services.summary
    app.state.reminder_service = services.reminders
    app.state.reminder_write_service = services.reminder_writes
    app.state.challenge_service = services.challenges
    app.state.session_service = services.sessions
    # Order matters: the last middleware added is the outermost, and CORS must wrap
    # every response, including 500s.
    install_error_handling(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )
    app.include_router(health.router)
    app.include_router(session.router)
    app.include_router(chat.router)
    # Every /users/{user_id}/... route: the user comes from the session token.
    signed_in = [Depends(session.session_user)]
    app.include_router(summary.router, dependencies=signed_in)
    app.include_router(reminders.router, dependencies=signed_in)
    app.include_router(reminder_writes.router, dependencies=signed_in)
    app.include_router(challenge.router, dependencies=signed_in)
    return app


app = create_app()
handler = Mangum(app)
