from fastapi import APIRouter, Depends, Request

from src.dependencies import get_chat_service
from src.middleware.rate_limit import CHAT_LIMIT, limiter
from src.models.chat import ChatRequest, ChatResponse
from src.services.chat_service import ChatService

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("", response_model=ChatResponse)
@limiter.limit(CHAT_LIMIT)
def chat(
    request: Request,  # exigido pelo slowapi para identificar o cliente
    payload: ChatRequest,
    service: ChatService = Depends(get_chat_service),
) -> ChatResponse:
    history = [m.model_dump() for m in payload.history]
    response_text = service.generate_response(
        payload.message,
        collection=payload.collection,
        history=history,
    )
    return ChatResponse(response=response_text)
