from typing import Literal

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    # collection: nome opcional; se vier, valida formato (mesma regra da criação)
    collection: str | None = Field(
        default=None, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$"
    )
    history: list[ChatMessage] = Field(default_factory=list, max_length=20)


class ChatResponse(BaseModel):
    response: str
