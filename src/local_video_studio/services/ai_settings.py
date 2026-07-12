from __future__ import annotations

import os
import platform
import shutil
import subprocess
from dataclasses import dataclass

import httpx

from local_video_studio.services.ai_providers import (
    AIConfig,
    AIProvider,
    AIProviderError,
    DEFAULT_MODELS,
    ENV_KEYS,
    generate_text,
)


FALLBACK_MODELS: dict[AIProvider, list[str]] = {
    AIProvider.NONE: [],
    AIProvider.MINIMAX: ["MiniMax-M3", "MiniMax-M2.1"],
    AIProvider.OPENAI: ["gpt-4.1-mini", "gpt-4.1", "gpt-4o-mini"],
    AIProvider.ANTHROPIC: ["claude-sonnet-4-5", "claude-haiku-4-5"],
    AIProvider.OLLAMA: ["llama3.2", "llama3.1", "qwen3"],
}


@dataclass(frozen=True)
class ConnectionResult:
    ok: bool
    message: str
    models: list[str]


def _get_json(url: str, headers: dict[str, str] | None = None, timeout: float = 15.0) -> dict:
    try:
        with httpx.Client(timeout=timeout) as client:
            response = client.get(url, headers=headers or {})
            response.raise_for_status()
            return response.json()
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text[:400]
        raise AIProviderError(f"Erreur HTTP {exc.response.status_code}: {detail}") from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise AIProviderError(f"Connexion impossible: {exc}") from exc


def list_models(config: AIConfig) -> list[str]:
    """Retourne les modèles visibles par la clé, ou une liste de secours documentée."""
    provider = config.provider
    if provider is AIProvider.NONE:
        return []

    if provider is AIProvider.OLLAMA:
        base = (config.base_url or os.getenv("OLLAMA_BASE_URL") or "http://localhost:11434").rstrip("/")
        data = _get_json(f"{base}/api/tags")
        names = [str(item.get("name", "")).strip() for item in data.get("models", [])]
        return sorted({name for name in names if name})

    key = config.resolved_api_key
    if not key:
        env_name = ENV_KEYS.get(provider, "API_KEY")
        raise AIProviderError(f"Clé absente. Renseigne-la ou définis {env_name}.")

    if provider is AIProvider.OPENAI:
        base = (config.base_url or "https://api.openai.com").rstrip("/")
        data = _get_json(f"{base}/v1/models", {"Authorization": f"Bearer {key}"})
        names = [str(item.get("id", "")).strip() for item in data.get("data", [])]
        return sorted({name for name in names if name})

    if provider is AIProvider.ANTHROPIC:
        base = (config.base_url or "https://api.anthropic.com").rstrip("/")
        try:
            data = _get_json(
                f"{base}/v1/models",
                {"x-api-key": key, "anthropic-version": "2023-06-01"},
            )
            names = [str(item.get("id", "")).strip() for item in data.get("data", [])]
            if names:
                return sorted(set(names))
        except AIProviderError:
            pass
        return FALLBACK_MODELS[provider]

    # MiniMax ne fournit pas une liste de modèles uniforme pour toutes les offres.
    # Le test de connexion ci-dessous valide réellement la clé et le modèle choisi.
    return FALLBACK_MODELS[provider]


def test_connection(config: AIConfig) -> ConnectionResult:
    try:
        models = list_models(config)
        if config.provider is AIProvider.OLLAMA:
            if not models:
                return ConnectionResult(
                    False,
                    "Ollama répond, mais aucun modèle n’est installé. Exécute `ollama pull llama3.2`.",
                    [],
                )
            return ConnectionResult(True, f"Ollama connecté — {len(models)} modèle(s) installé(s).", models)

        # Une requête minimale valide la clé, le modèle sélectionné et les droits réels.
        result = generate_text(config, "Réponds uniquement par OK.", "Test de connexion API.")
        if not result.strip():
            raise AIProviderError("Le fournisseur a retourné une réponse vide.")
        return ConnectionResult(
            True,
            f"Connexion réussie à {config.provider.value} avec {config.resolved_model}.",
            models or FALLBACK_MODELS[config.provider],
        )
    except AIProviderError as exc:
        return ConnectionResult(False, str(exc), FALLBACK_MODELS.get(config.provider, []))


def ollama_status(base_url: str | None = None) -> ConnectionResult:
    executable = shutil.which("ollama")
    config = AIConfig(
        provider=AIProvider.OLLAMA,
        model=DEFAULT_MODELS[AIProvider.OLLAMA],
        base_url=base_url or None,
        timeout_seconds=10,
    )
    try:
        models = list_models(config)
        cli = f"CLI détectée: `{executable}`. " if executable else "CLI non trouvée dans le PATH. "
        if models:
            return ConnectionResult(True, f"{cli}Serveur accessible, {len(models)} modèle(s) installé(s).", models)
        return ConnectionResult(False, f"{cli}Serveur accessible, mais aucun modèle n’est installé.", [])
    except AIProviderError as exc:
        detail = f"CLI détectée: `{executable}`, mais serveur inaccessible." if executable else "Ollama non détecté."
        return ConnectionResult(False, f"{detail} Détail: {exc}", [])


def ollama_install_guide() -> str:
    system = platform.system().lower()
    if system == "darwin":
        command = "brew install --cask ollama"
        alternative = "Télécharge aussi l’application depuis le site officiel Ollama si Homebrew n’est pas installé."
    elif system == "windows":
        command = "winget install Ollama.Ollama"
        alternative = "Sinon, utilise l’installateur Windows officiel Ollama."
    else:
        command = "curl -fsSL https://ollama.com/install.sh | sh"
        alternative = "Sur une distribution verrouillée, utilise le paquet adapté à ta distribution."

    return f"""### Installer Ollama sur {platform.system() or 'ton système'}

```bash
{command}
```

{alternative}

Ensuite :

```bash
ollama serve
ollama pull llama3.2
ollama run llama3.2
```

Puis reviens dans cet onglet et clique sur **Vérifier Ollama**.
"""
