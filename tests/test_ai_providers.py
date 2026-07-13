from typing import Any

import httpx
import pytest

from local_video_studio.services import ai_providers
from local_video_studio.services.ai_providers import (
    AIConfig,
    AIProvider,
    AIProviderError,
    generate_text,
)


def _config(provider: AIProvider, **kwargs: Any) -> AIConfig:
    return AIConfig(provider=provider, api_key="test-key", **kwargs)


def _stub_post(monkeypatch: pytest.MonkeyPatch, payload: dict[str, Any]) -> None:
    monkeypatch.setattr(ai_providers, "_post", lambda *a, **k: payload)


def test_generate_text_requires_provider() -> None:
    with pytest.raises(AIProviderError):
        generate_text(AIConfig(provider=AIProvider.NONE), "sujet", "system")


def test_generate_text_rejects_empty_prompt() -> None:
    with pytest.raises(AIProviderError):
        generate_text(_config(AIProvider.OPENAI), "   ", "system")


def test_openai_requires_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(AIProviderError):
        generate_text(AIConfig(provider=AIProvider.OPENAI), "sujet", "system")


def test_openai_reads_output_text(monkeypatch: pytest.MonkeyPatch) -> None:
    _stub_post(monkeypatch, {"output_text": "  Bonjour  "})
    assert generate_text(_config(AIProvider.OPENAI), "sujet", "system") == "Bonjour"


def test_openai_reads_structured_output(monkeypatch: pytest.MonkeyPatch) -> None:
    payload = {"output": [{"content": [{"type": "output_text", "text": "Ligne"}]}]}
    _stub_post(monkeypatch, payload)
    assert generate_text(_config(AIProvider.OPENAI), "sujet", "system") == "Ligne"


def test_openai_unexpected_payload_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    _stub_post(monkeypatch, {"output": []})
    with pytest.raises(AIProviderError):
        generate_text(_config(AIProvider.OPENAI), "sujet", "system")


def test_anthropic_joins_text_blocks(monkeypatch: pytest.MonkeyPatch) -> None:
    payload = {
        "content": [
            {"type": "text", "text": "Accroche"},
            {"type": "tool_use", "id": "x"},
            {"type": "text", "text": "Conclusion"},
        ]
    }
    _stub_post(monkeypatch, payload)
    assert generate_text(_config(AIProvider.ANTHROPIC), "sujet", "system") == "Accroche\nConclusion"


def test_anthropic_empty_content_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    _stub_post(monkeypatch, {"content": []})
    with pytest.raises(AIProviderError):
        generate_text(_config(AIProvider.ANTHROPIC), "sujet", "system")


def test_minimax_reads_choice(monkeypatch: pytest.MonkeyPatch) -> None:
    payload = {"choices": [{"message": {"content": "  Texte  "}}]}
    _stub_post(monkeypatch, payload)
    assert generate_text(_config(AIProvider.MINIMAX), "sujet", "system") == "Texte"


def test_minimax_malformed_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    _stub_post(monkeypatch, {"choices": []})
    with pytest.raises(AIProviderError):
        generate_text(_config(AIProvider.MINIMAX), "sujet", "system")


def test_ollama_reads_message(monkeypatch: pytest.MonkeyPatch) -> None:
    _stub_post(monkeypatch, {"message": {"content": "Local"}})
    assert generate_text(_config(AIProvider.OLLAMA), "sujet", "system") == "Local"


def test_ollama_malformed_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    _stub_post(monkeypatch, {})
    with pytest.raises(AIProviderError):
        generate_text(_config(AIProvider.OLLAMA), "sujet", "system")


def _use_transport(monkeypatch: pytest.MonkeyPatch, handler) -> None:
    transport = httpx.MockTransport(handler)
    real_client = httpx.Client
    monkeypatch.setattr(
        httpx, "Client", lambda **kwargs: real_client(transport=transport, **kwargs)
    )
    # Neutralise l'attente entre les tentatives pour garder les tests rapides.
    monkeypatch.setattr(ai_providers.time, "sleep", lambda _seconds: None)


def test_post_retries_then_maps_http_status_error(monkeypatch: pytest.MonkeyPatch) -> None:
    attempts = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        return httpx.Response(429, text="rate limited")

    _use_transport(monkeypatch, handler)
    with pytest.raises(AIProviderError, match="429"):
        ai_providers._post("https://example.test/v1", headers={}, payload={}, timeout=5.0)
    # 1 tentative initiale + MAX_RETRIES nouvelles tentatives.
    assert attempts["count"] == ai_providers.MAX_RETRIES + 1


def test_post_retries_then_succeeds(monkeypatch: pytest.MonkeyPatch) -> None:
    attempts = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        if attempts["count"] < 3:
            return httpx.Response(503, text="unavailable")
        return httpx.Response(200, json={"ok": True})

    _use_transport(monkeypatch, handler)
    result = ai_providers._post("https://example.test/v1", headers={}, payload={}, timeout=5.0)
    assert result == {"ok": True}
    assert attempts["count"] == 3


def test_post_does_not_retry_client_error(monkeypatch: pytest.MonkeyPatch) -> None:
    attempts = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        return httpx.Response(400, text="bad request")

    _use_transport(monkeypatch, handler)
    with pytest.raises(AIProviderError, match="400"):
        ai_providers._post("https://example.test/v1", headers={}, payload={}, timeout=5.0)
    assert attempts["count"] == 1


def test_post_retries_then_maps_connection_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom")

    _use_transport(monkeypatch, handler)
    with pytest.raises(AIProviderError):
        ai_providers._post("https://example.test/v1", headers={}, payload={}, timeout=5.0)
