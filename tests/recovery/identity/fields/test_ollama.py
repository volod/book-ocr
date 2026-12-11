"""The Ollama field model: its digest, its request, and its failures, without a server."""

import json
import urllib.error
import urllib.request
from io import BytesIO

import pytest

from book_ocr.recovery.identity.fields.ollama import FieldModelError, OllamaFieldModel

HOST = "http://localhost:11434"
TAGS = {"models": [{"name": "planted:latest", "digest": "sha256:abc"}, "junk"]}


def _serve(
    monkeypatch: pytest.MonkeyPatch, replies: dict[str, object], seen: list[dict[str, object]]
) -> None:
    def urlopen(request: urllib.request.Request, *, timeout: float) -> BytesIO:
        assert timeout
        path = request.full_url.removeprefix(HOST)
        data = request.data if isinstance(request.data, bytes) else b""
        seen.append({"path": path, "body": json.loads(data) if data else None})
        return BytesIO(json.dumps(replies[path]).encode())

    monkeypatch.setattr("urllib.request.urlopen", urlopen)


def test_the_digest_names_the_served_model_and_the_answer_is_deterministic_json(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[dict[str, object]] = []
    _serve(monkeypatch, {"/api/tags": TAGS, "/api/chat": {"message": {"content": "{}"}}}, seen)
    model = OllamaFieldModel("planted", HOST + "/")

    assert model.digest() == "sha256:abc"
    assert model.answer("Which book?") == "{}"
    body = seen[-1]["body"]
    assert isinstance(body, dict)
    assert (body["format"], body["think"], body["stream"]) == ("json", False, False)
    assert body["options"]["temperature"] == 0 and body["options"]["seed"] == 1
    assert body["messages"] == [{"role": "user", "content": "Which book?"}]


def test_an_unserved_model_an_empty_answer_and_a_dead_server_are_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _serve(monkeypatch, {"/api/tags": TAGS, "/api/chat": {"message": None}}, [])
    with pytest.raises(FieldModelError, match="not served"):
        OllamaFieldModel("other", HOST).digest()
    with pytest.raises(FieldModelError, match="no message"):
        OllamaFieldModel("planted", HOST).answer("Which book?")

    def refused(*_args: object, **_kwargs: object) -> BytesIO:
        raise urllib.error.URLError("refused")

    monkeypatch.setattr("urllib.request.urlopen", refused)
    with pytest.raises(FieldModelError, match="URLError"):
        OllamaFieldModel("planted", HOST).digest()
