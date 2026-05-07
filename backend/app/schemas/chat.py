import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ChatRequest(BaseModel):
    prompt: str = Field(..., min_length=1)


class ChatThreadCreateRequest(BaseModel):
    initial_prompt: str | None = Field(default=None, min_length=1)


class ChatMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: str
    content: str
    created_at: datetime


class ChatThreadResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    summary: str | None = None
    created_at: datetime
    updated_at: datetime


class ChatThreadDetailResponse(ChatThreadResponse):
    messages: list[ChatMessageResponse]


class ChatThreadUpdateTitleRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=80)
