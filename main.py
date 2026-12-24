"""FastAPI backend for UTTAM Web."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from ai.provider import AIProviderError, generate_reply
from config.settings import MODEL_SETTINGS

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

MAX_MESSAGE_LENGTH = 4000
MAX_HISTORY_ITEMS = MODEL_SETTINGS.conversation_turns_to_keep * 2
MAX_HISTORY_CONTENT_LENGTH = 4000

app = FastAPI(title="UTTAM Web", version="0.1.0")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def _validate_text(value: str, field_name: str, max_length: int) -> str:
    """Trim whitespace and enforce non-empty, bounded text."""
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} cannot be empty.")
    if len(cleaned) > max_length:
        raise ValueError(
            f"{field_name} must be {max_length} characters or fewer."
        )
    return cleaned


class ChatMessage(BaseModel):
    """One past message sent by the visitor's browser."""

    role: Literal["user", "assistant"]
    content: str

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        return _validate_text(value, "History message", MAX_HISTORY_CONTENT_LENGTH)


class ChatRequest(BaseModel):
    """Incoming payload for POST /chat."""

    message: str
    history: list[ChatMessage] = Field(
        default_factory=list,
        max_length=MAX_HISTORY_ITEMS,
    )

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str) -> str:
        return _validate_text(value, "Message", MAX_MESSAGE_LENGTH)


class ChatResponse(BaseModel):
    """Outgoing reply returned to the browser."""

    reply: str
    provider: str


def build_messages(message: str, history: list[ChatMessage]) -> list[dict[str, str]]:
    """Combine the system prompt, recent visitor history, and the new message."""
    recent_history = history[-MAX_HISTORY_ITEMS:] if MAX_HISTORY_ITEMS > 0 else []

    messages: list[dict[str, str]] = [
        {"role": "system", "content": MODEL_SETTINGS.system_prompt}
    ]
    for item in recent_history:
        messages.append({"role": item.role, "content": item.content})
    messages.append({"role": "user", "content": message})
    return messages


@app.get("/")
def index() -> FileResponse:
    """Serve the chat UI homepage."""
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
def health() -> dict[str, str]:
    """Simple liveness endpoint used by cloud hosts like Render."""
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    """Answer one chat message using Groq with Gemini fallback."""
    messages = build_messages(request.message, request.history)
    try:
        reply, provider = generate_reply(messages)
    except AIProviderError as exc:
        logger.error("AI providers failed to respond: %s", exc)
        raise HTTPException(
            status_code=503,
            detail="The AI service is temporarily unavailable. Please try again in a moment.",
        ) from exc
    except Exception:
        logger.exception("Unexpected error while handling /chat")
        raise HTTPException(
            status_code=500,
            detail="An unexpected server error occurred. Please try again.",
        ) from None

    return ChatResponse(reply=reply, provider=provider)
