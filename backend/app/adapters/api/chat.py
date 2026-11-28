from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.adapters.api.schemas import ChatRequest, ChatResponse
from app.application.safety import GuardedChat

router = APIRouter()


def get_chat_service(request: Request) -> GuardedChat:
    service = request.app.state.chat_service
    if not isinstance(service, GuardedChat):
        raise RuntimeError("chat service is not configured")
    return service


ChatServiceDep = Annotated[GuardedChat, Depends(get_chat_service)]


@router.post("/chat")
async def chat(body: ChatRequest, service: ChatServiceDep) -> ChatResponse:
    result = await service.reply(
        body.user_id, str(body.request_id), body.conversation_id, body.message, body.serious
    )
    return ChatResponse(
        reply=result.reply,
        conversation_id=result.conversation_id,
        request_id=body.request_id,
    )
