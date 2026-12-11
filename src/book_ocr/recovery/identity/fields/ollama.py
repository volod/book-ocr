"""The local model behind the field proposal: an Ollama tag served on this host."""

import json
import urllib.error
import urllib.request
from typing import Any

from book_ocr.support.ollama import ollama_host

TIMEOUT_S = 300.0
NUM_CTX = 8192
NUM_PREDICT = 1024
SEED = 1


class FieldModelError(RuntimeError):
    """The named model is not served, or did not answer."""


class OllamaFieldModel:
    """A text model served by Ollama, asked at temperature zero with a fixed seed."""

    def __init__(self, model: str, host: str | None = None) -> None:
        self._model = model
        self._host = (host or ollama_host()).rstrip("/")

    def digest(self) -> str:
        """The served model's digest, so a changed model is a new cache key."""
        data = self._request("GET", "/api/tags", None)
        models = data.get("models", []) if isinstance(data, dict) else []
        for item in models:
            if isinstance(item, dict) and item.get("name") in (
                self._model,
                f"{self._model}:latest",
            ):
                return str(item.get("digest") or item.get("name"))
        raise FieldModelError(f"model {self._model} is not served by {self._host}")

    def answer(self, prompt: str) -> str:
        payload: dict[str, Any] = {
            "model": self._model,
            "stream": False,
            "think": False,
            "format": "json",
            "messages": [{"role": "user", "content": prompt}],
            "options": {
                "temperature": 0,
                "seed": SEED,
                "num_ctx": NUM_CTX,
                "num_predict": NUM_PREDICT,
            },
        }
        data = self._request("POST", "/api/chat", payload)
        message = data.get("message") if isinstance(data, dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str):
            raise FieldModelError(f"model {self._model} returned no message")
        return content

    def _request(self, method: str, path: str, payload: dict[str, Any] | None) -> object:
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = urllib.request.Request(
            f"{self._host}{path}",
            data=body,
            headers={"Content-Type": "application/json"},
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
                return json.loads(response.read().decode("utf-8", "replace"))
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            raise FieldModelError(f"ollama request failed: {type(exc).__name__}") from exc
