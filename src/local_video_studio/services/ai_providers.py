from __future__ import annotations

import os
import time
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

import httpx

# Codes HTTP transitoires pour lesquels une nouvelle tentative a du sens.
RETRYABLE_STATUS = {429, 500, 502, 503, 504}
MAX_RETRIES = 3
BACKOFF_BASE_SECONDS = 2.0


class AIProvider(StrEnum):
    NONE = "Sans IA"
    MINIMAX = "MiniMax"
    OPENAI = "OpenAI / ChatGPT"
    ANTHROPIC = "Anthropic / Claude"
    OLLAMA = "Ollama local"


DEFAULT_MODELS: dict[AIProvider, str] = {
    AIProvider.NONE: "",
    AIProvider.MINIMAX: "MiniMax-M3",
    AIProvider.OPENAI: "gpt-4.1-mini",
    AIProvider.ANTHROPIC: "claude-sonnet-4-5",
    AIProvider.OLLAMA: "llama3.2",
}

ENV_KEYS: dict[AIProvider, str] = {
    AIProvider.MINIMAX: "MINIMAX_API_KEY",
    AIProvider.OPENAI: "OPENAI_API_KEY",
    AIProvider.ANTHROPIC: "ANTHROPIC_API_KEY",
}


class AIProviderError(RuntimeError):
    pass


@dataclass(frozen=True)
class AIConfig:
    provider: AIProvider
    model: str = ""
    api_key: str | None = None
    base_url: str | None = None
    timeout_seconds: float = 120.0

    @property
    def resolved_model(self) -> str:
        return self.model.strip() or DEFAULT_MODELS[self.provider]

    @property
    def resolved_api_key(self) -> str | None:
        if self.api_key and self.api_key.strip():
            return self.api_key.strip()
        env_name = ENV_KEYS.get(self.provider)
        return os.getenv(env_name) if env_name else None


def _post(
    url: str,
    *,
    headers: dict[str, str],
    payload: dict[str, Any],
    timeout: float,
    max_retries: int = MAX_RETRIES,
) -> dict[str, Any]:
    for attempt in range(max_retries + 1):
        try:
            with httpx.Client(timeout=timeout) as client:
                response = client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                return response.json()
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            if status in RETRYABLE_STATUS and attempt < max_retries:
                time.sleep(BACKOFF_BASE_SECONDS**attempt)
                continue
            detail = exc.response.text[:500]
            raise AIProviderError(f"Erreur API {status}: {detail}") from exc
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            if attempt < max_retries:
                time.sleep(BACKOFF_BASE_SECONDS**attempt)
                continue
            raise AIProviderError(f"Connexion au fournisseur impossible: {exc}") from exc
        except (httpx.HTTPError, ValueError) as exc:
            raise AIProviderError(f"Connexion au fournisseur impossible: {exc}") from exc
    # Boucle épuisée sans succès ni exception terminale (ne devrait pas arriver).
    raise AIProviderError(f"Échec après {max_retries + 1} tentatives.")


def generate_text(config: AIConfig, prompt: str, system_prompt: str) -> str:
    if config.provider is AIProvider.NONE:
        raise AIProviderError("Sélectionne un fournisseur IA.")
    if not prompt.strip():
        raise AIProviderError("Le prompt est vide.")

    if config.provider is AIProvider.OPENAI:
        return _openai(config, prompt, system_prompt)
    if config.provider is AIProvider.ANTHROPIC:
        return _anthropic(config, prompt, system_prompt)
    if config.provider is AIProvider.MINIMAX:
        return _minimax(config, prompt, system_prompt)
    if config.provider is AIProvider.OLLAMA:
        return _ollama(config, prompt, system_prompt)
    raise AIProviderError(f"Fournisseur non pris en charge: {config.provider}")


def _require_key(config: AIConfig) -> str:
    key = config.resolved_api_key
    if not key:
        env_name = ENV_KEYS.get(config.provider, "API_KEY")
        raise AIProviderError(f"Clé absente. Renseigne-la dans l’interface ou via {env_name}.")
    return key


def _openai(config: AIConfig, prompt: str, system_prompt: str) -> str:
    base = (config.base_url or "https://api.openai.com").rstrip("/")
    data = _post(
        f"{base}/v1/responses",
        headers={"Authorization": f"Bearer {_require_key(config)}", "Content-Type": "application/json"},
        payload={"model": config.resolved_model, "instructions": system_prompt, "input": prompt},
        timeout=config.timeout_seconds,
    )
    if isinstance(data.get("output_text"), str):
        return data["output_text"].strip()
    for item in data.get("output", []):
        for content in item.get("content", []):
            if content.get("type") == "output_text" and content.get("text"):
                return str(content["text"]).strip()
    raise AIProviderError("Réponse OpenAI vide ou inattendue.")


def _anthropic(config: AIConfig, prompt: str, system_prompt: str) -> str:
    base = (config.base_url or "https://api.anthropic.com").rstrip("/")
    data = _post(
        f"{base}/v1/messages",
        headers={
            "x-api-key": _require_key(config),
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        },
        payload={
            "model": config.resolved_model,
            "max_tokens": 1200,
            "system": system_prompt,
            "messages": [{"role": "user", "content": prompt}],
        },
        timeout=config.timeout_seconds,
    )
    texts = [block.get("text", "") for block in data.get("content", []) if block.get("type") == "text"]
    result = "\n".join(texts).strip()
    if not result:
        raise AIProviderError("Réponse Claude vide ou inattendue.")
    return result


def _minimax(config: AIConfig, prompt: str, system_prompt: str) -> str:
    base = (config.base_url or "https://api.minimax.io").rstrip("/")
    data = _post(
        f"{base}/v1/text/chatcompletion_v2",
        headers={"Authorization": f"Bearer {_require_key(config)}", "Content-Type": "application/json"},
        payload={
            "model": config.resolved_model,
            "messages": [
                {"role": "system", "name": "Local Video Studio", "content": system_prompt},
                {"role": "user", "name": "user", "content": prompt},
            ],
            "stream": False,
            "max_completion_tokens": 1200,
        },
        timeout=config.timeout_seconds,
    )
    try:
        return str(data["choices"][0]["message"]["content"]).strip()
    except (KeyError, IndexError, TypeError) as exc:
        raise AIProviderError("Réponse MiniMax vide ou inattendue.") from exc


def _ollama(config: AIConfig, prompt: str, system_prompt: str) -> str:
    base = (config.base_url or os.getenv("OLLAMA_BASE_URL") or "http://localhost:11434").rstrip("/")
    data = _post(
        f"{base}/api/chat",
        headers={"Content-Type": "application/json"},
        payload={
            "model": config.resolved_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
            "stream": False,
        },
        timeout=config.timeout_seconds,
    )
    try:
        return str(data["message"]["content"]).strip()
    except (KeyError, TypeError) as exc:
        raise AIProviderError("Réponse Ollama vide ou inattendue.") from exc
