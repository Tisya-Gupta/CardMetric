"""Optional language-model adapter for any endpoint that speaks the common chat-completions format."""

import json
import logging
from typing import Any, Protocol

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class LanguageModel(Protocol):
    name: str

    def complete_json(self, system: str, user: str) -> Any | None: ...


class ChatCompletionsModel:
    def __init__(self, base_url: str, api_key: str, model: str, timeout: int) -> None:
        self.name = model
        self._url = base_url.rstrip("/") + "/chat/completions"
        self._headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._timeout = timeout

    def complete_json(self, system: str, user: str) -> Any | None:
        """Returns parsed JSON, or None on any failure. Callers always have a deterministic fallback."""
        body = {
            "model": self.name,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        try:
            response = httpx.post(self._url, json=body, headers=self._headers, timeout=self._timeout)
            response.raise_for_status()
            return json.loads(response.json()["choices"][0]["message"]["content"])
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
            logger.warning("language model unavailable: %s", type(exc).__name__)
            return None


def get_language_model() -> LanguageModel | None:
    settings = get_settings()
    if not settings.llm_configured:
        return None
    key = settings.llm_api_key.get_secret_value()
    return ChatCompletionsModel(settings.llm_base_url, key, settings.llm_model, settings.llm_timeout_seconds)
