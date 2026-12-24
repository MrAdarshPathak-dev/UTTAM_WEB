"""Application settings."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _read_env(name: str, default: str = "") -> str:
    """Read environment values while normalizing whitespace-only entries."""
    value = os.getenv(name, default)
    if value is None:
        return default
    value = str(value).strip()
    return value if value else default


def load_project_environment(env_file: Path | None = None) -> None:
    """Load project environment settings while preserving existing process vars."""
    load_dotenv(env_file or PROJECT_ROOT / ".env", override=False)


load_project_environment()


@dataclass(frozen=True)
class ModelSettings:
    """Runtime settings for the assistant model providers (Groq primary, Gemini fallback)."""

    groq_api_key: str = _read_env("GROQ_API_KEY", "")
    groq_model_name: str = _read_env("GROQ_MODEL", "qwen/qwen3.8-27b")
    gemini_api_key: str = _read_env("GEMINI_API_KEY", "")
    gemini_model_name: str = _read_env("GEMINI_MODEL", "gemini-3.8-flash")
    system_prompt: str = (
        "You are UTTAM, a calm, clear, and helpful AI assistant. "
        "Give concise, accurate, friendly answers suitable for both casual "
        "questions and technical help. When you are unsure, say so honestly."
    )
    conversation_turns_to_keep: int = 10


MODEL_SETTINGS = ModelSettings()
