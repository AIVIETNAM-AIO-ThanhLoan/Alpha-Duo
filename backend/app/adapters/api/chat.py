from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.adapters.api.schemas import (
    ChatRequest,
    ChatResponse,
    SuggestedChallengeOut,
    SuggestedReminderOut,
)
from app.adapters.api.session import SessionUser
from app.application.safety import GuardedChat
from app.application.sessions import ForbiddenUserError

router = APIRouter()


def get_chat_service(request: Request) -> GuardedChat:
    service = request.app.state.chat_service
    if not isinstance(service, GuardedChat):
        raise RuntimeError("chat service is not configured")
    return service


ChatServiceDep = Annotated[GuardedChat, Depends(get_chat_service)]


# suggestedReminder is left out when there is none, so plain replies keep their shape.
@router.post("/chat", response_model_exclude_none=True)
async def chat(body: ChatRequest, service: ChatServiceDep, caller: SessionUser) -> ChatResponse:
    if body.user_id != caller:
        raise ForbiddenUserError(body.user_id)
    result = await service.reply(
        body.user_id, str(body.request_id), body.conversation_id, body.message, body.serious
    )
    return ChatResponse(
        reply=result.reply,
        conversation_id=result.conversation_id,
        request_id=body.request_id,
        suggested_reminder=SuggestedReminderOut.of(result.suggestion),
        suggested_challenge=SuggestedChallengeOut.of(result.suggestion),
    )
