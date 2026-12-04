"""Chatbot request and response schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..services.chat import normalize_language


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=1000)

    @field_validator("content")
    @classmethod
    def clean_content(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message cannot be empty")
        return cleaned


class ChatMessageRequest(BaseModel):
    """Either `messages` (up to 50, last from the user) or a single `message`.

    With `session_id` the earlier turns of that saved conversation are loaded from the
    database and used as context; without it a new conversation is started and its id
    is returned. A client-supplied `messages` history is used only when no session is given.
    """

    message: str | None = Field(default=None, max_length=1000)
    messages: list[ChatTurn] | None = Field(default=None, max_length=50)
    language: str | None = Field(default=None, max_length=32)
    session_id: int | None = Field(default=None, ge=1)

    @field_validator("message")
    @classmethod
    def clean_message(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message cannot be empty")
        return cleaned

    @field_validator("language")
    @classmethod
    def clean_language(cls, value: str | None) -> str | None:
        return normalize_language(value)

    @model_validator(mode="after")
    def check_shape(self) -> "ChatMessageRequest":
        if (self.message is None) == (self.messages is None):
            raise ValueError("Provide either message or messages")
        if self.messages is not None:
            if not self.messages:
                raise ValueError("messages cannot be empty")
            if self.messages[-1].role != "user":
                raise ValueError("The last message must be from the user")
        return self

    @property
    def question(self) -> str:
        return self.message if self.message is not None else self.messages[-1].content  # type: ignore[index]


class ChatSource(BaseModel):
    section_id: int
    citation: str
    title: str
    excerpt: str


class ChatMessageResponse(BaseModel):
    covered: bool
    refused: bool = False
    language: str
    answer: str
    disclaimer: str
    sources: list[ChatSource]
    follow_ups: list[str] = Field(default_factory=list)
    session_id: int | None = None
    message_id: int | None = None
    used_context: bool = False


class ChatMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    role: str
    content: str
    language: str | None
    covered: bool
    refused: bool
    cited_section_ids: list[int]
    created_at: datetime


class ChatSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    created_at: datetime
    updated_at: datetime


class ChatSessionDetail(ChatSessionOut):
    messages: list[ChatMessageOut]
