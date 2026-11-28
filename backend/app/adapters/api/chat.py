from fastapi import APIRouter

from app.adapters.api.schemas import ChatRequest, ChatResponse

router = APIRouter()

# Placeholder until the orchestrator in application/ is wired in.
MOCK_REPLY = (
    "Mình đã nhận được tin nhắn của bạn. "
    "Trợ lý AI đang được kết nối, bạn quay lại thử sau ít phút nhé."
)


@router.post("/chat")
async def chat(request: ChatRequest) -> ChatResponse:
    return ChatResponse(reply=MOCK_REPLY)
