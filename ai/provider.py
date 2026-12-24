"""AI provider integration."""

from __future__ import annotations

import json
import logging
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from google import genai

from config.settings import MODEL_SETTINGS

logger = logging.getLogger(__name__)


class AIProviderError(RuntimeError):
    """Raised when the configured AI provider cannot answer the prompt."""


class ResponseProvider(Protocol):
    """Common interface implemented by each AI provider."""

    def generate_response(self, messages: list[dict[str, str]]) -> str: ...


class AIProvider:
    """Thin Gemini Interactions API wrapper used as the free-tier fallback."""

    def __init__(self, api_key: str | None = None, model_name: str | None = None) -> None:
        self.api_key = (
            api_key if api_key is not None else MODEL_SETTINGS.gemini_api_key
        )
        self.model_name = model_name or MODEL_SETTINGS.gemini_model_name

        if not self.api_key:
            raise AIProviderError(
                "GEMINI_API_KEY is not set. Add your Gemini API key to the environment."
            )

        self._client = genai.Client(api_key=self.api_key)

    def generate_response(self, messages: list[dict[str, str]]) -> str:
        """Call the configured model and return the assistant's text."""
        try:
            interaction = self._client.interactions.create(
                model=self.model_name,
                input=self._format_prompt(messages),
                system_instruction=self._system_instruction(messages),
                store=False,
            )
        except Exception as exc:  # pragma: no cover - normalize SDK/network errors
            raise AIProviderError(f"AI request failed: {exc}") from exc

        content = interaction.output_text
        if not content:
            raise AIProviderError("The model returned an empty response.")
        return content.strip()

    @staticmethod
    def _system_instruction(messages: list[dict[str, str]]) -> str:
        """Return the system persona separately from user-provided prompt text."""
        return next(
            (message["content"] for message in messages if message["role"] == "system"),
            "",
        )

    @staticmethod
    def _format_prompt(messages: list[dict[str, str]]) -> str:
        """Format the bounded chat history as the Interactions API text input."""
        conversation = [
            f"{message['role'].capitalize()}: {message['content']}"
            for message in messages
            if message["role"] in {"user", "assistant"}
        ]
        return "Recent conversation:\n" + "\n".join(conversation)


class GroqAIProvider:
    """Groq chat-completions provider using its OpenAI-compatible API."""

    endpoint = "https://api.groq.com/openai/v1/chat/completions"

    def __init__(self, api_key: str | None = None, model_name: str | None = None) -> None:
        self.api_key = (
            api_key if api_key is not None else MODEL_SETTINGS.groq_api_key
        )
        self.model_name = model_name or MODEL_SETTINGS.groq_model_name

        if not self.api_key:
            raise AIProviderError(
                "GROQ_API_KEY is not set. Add your Groq API key to the environment."
            )

    def generate_response(self, messages: list[dict[str, str]]) -> str:
        """Send the conversation to Groq and return the assistant's text."""
        request = Request(
            self.endpoint,
            data=json.dumps(
                {"model": self.model_name, "messages": messages}
            ).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "User-Agent": "UTTAM-Web/1.0",
            },
            method="POST",
        )

        try:
            with urlopen(request, timeout=60) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            details = exc.read().decode("utf-8", errors="replace")
            raise AIProviderError(
                f"Groq API request failed ({exc.code}): {details}"
            ) from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise AIProviderError(f"Groq API request failed: {exc}") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise AIProviderError("Groq returned an invalid response.") from exc

        try:
            content = payload["choices"][0]["message"]["content"]
        except (IndexError, KeyError, TypeError) as exc:
            raise AIProviderError("Groq returned an invalid response.") from exc

        if not isinstance(content, str) or not content.strip():
            raise AIProviderError("The model returned an empty response.")
        return content.strip()


def build_providers() -> list[tuple[str, ResponseProvider]]:
    """Build configured free-tier providers in priority order: Groq, then Gemini."""
    providers: list[tuple[str, ResponseProvider]] = []
    if MODEL_SETTINGS.groq_api_key:
        providers.append(("groq", GroqAIProvider()))
    if MODEL_SETTINGS.gemini_api_key:
        providers.append(("gemini", AIProvider()))
    return providers


def generate_reply(
    messages: list[dict[str, str]],
    providers: list[tuple[str, ResponseProvider]] | None = None,
) -> tuple[str, str]:
    """Try each configured provider in order and return (reply_text, provider_name)."""
    active_providers = providers if providers is not None else build_providers()
    if not active_providers:
        raise AIProviderError(
            "No AI API key is configured. Set GROQ_API_KEY and/or GEMINI_API_KEY."
        )

    errors: list[str] = []
    for name, provider in active_providers:
        try:
            return provider.generate_response(messages), name
        except AIProviderError as exc:
            logger.warning("AI provider '%s' failed; trying next fallback: %s", name, exc)
            errors.append(f"{name}: {exc}")

    raise AIProviderError("All AI providers failed. " + " | ".join(errors))
