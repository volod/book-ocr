"""The Ollama daemon the optional correction stage and the survey talk to.

The host comes from `OLLAMA_HOST`, else the daemon's default port. Listing is best-effort: no
daemon answers as an empty list, which the caller reports by name.
"""

import json
import os
import urllib.error
import urllib.request

OLLAMA_HOST_ENV = "OLLAMA_HOST"
DEFAULT_OLLAMA_HOST = "http://localhost:11434"
_LIST_TIMEOUT_S = 5


def ollama_host() -> str:
    """The configured daemon URL."""
    return os.environ.get(OLLAMA_HOST_ENV) or DEFAULT_OLLAMA_HOST


def list_models(host: str = DEFAULT_OLLAMA_HOST) -> list[str]:
    """Names of models the daemon at ``host`` serves (best-effort)."""
    try:
        with urllib.request.urlopen(
            f"{host.rstrip('/')}/api/tags", timeout=_LIST_TIMEOUT_S
        ) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError):
        return []
    models = data.get("models", []) if isinstance(data, dict) else []
    return [m.get("name", "") for m in models if isinstance(m, dict)]
