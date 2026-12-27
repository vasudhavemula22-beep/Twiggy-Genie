"""Pydantic schemas for Genie AI chat API."""

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: str | None = None
    language: str = Field(default="en", max_length=20)
