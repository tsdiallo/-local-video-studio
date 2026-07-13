from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx

from local_video_studio.services.ai_providers import AIConfig

# ATTENTION : le contrat d'API MiniMax/Hailuo (endpoints, noms de champs) est
# implémenté « best-effort » et doit être vérifié avec une vraie clé. Une URL
# personnalisée peut être fournie via AIConfig.base_url.
DEFAULT_VIDEO_MODEL = "MiniMax-Hailuo-02"
POLL_INTERVAL_SECONDS = 5.0
POLL_TIMEOUT_SECONDS = 600.0

_SUCCESS = {"success"}
_FAILURE = {"fail", "failed", "error"}


class VideoGenError(RuntimeError):
    pass


def _require_key(config: AIConfig) -> str:
    key = config.resolved_api_key
    if not key:
        raise VideoGenError("Clé absente pour la génération de clips vidéo.")
    return key


def _base(config: AIConfig) -> str:
    return (config.base_url or "https://api.minimax.io").rstrip("/")


def _request(
    method: str,
    url: str,
    *,
    headers: dict[str, str],
    timeout: float,
    payload: dict[str, Any] | None = None,
    params: dict[str, str] | None = None,
) -> dict[str, Any]:
    try:
        with httpx.Client(timeout=timeout) as client:
            response = client.request(method, url, headers=headers, json=payload, params=params)
            response.raise_for_status()
            return response.json()
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text[:400]
        raise VideoGenError(f"Erreur API {exc.response.status_code}: {detail}") from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise VideoGenError(f"Connexion au fournisseur vidéo impossible: {exc}") from exc


def submit_task(config: AIConfig, prompt: str, model: str) -> str:
    key = _require_key(config)
    data = _request(
        "POST",
        f"{_base(config)}/v1/video_generation",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        payload={"model": model or DEFAULT_VIDEO_MODEL, "prompt": prompt},
        timeout=config.timeout_seconds,
    )
    task_id = data.get("task_id")
    if not task_id:
        raise VideoGenError("Réponse de soumission sans task_id.")
    return str(task_id)


def poll_task(config: AIConfig, task_id: str) -> tuple[str, str]:
    """Retourne (statut, file_id). file_id peut être vide tant que non terminé."""
    key = _require_key(config)
    data = _request(
        "GET",
        f"{_base(config)}/v1/query/video_generation",
        headers={"Authorization": f"Bearer {key}"},
        params={"task_id": task_id},
        timeout=config.timeout_seconds,
    )
    status = str(data.get("status", "")).strip()
    file_id = str(data.get("file_id", "")).strip()
    return status, file_id


def download_file(config: AIConfig, file_id: str, output: Path) -> Path:
    key = _require_key(config)
    data = _request(
        "GET",
        f"{_base(config)}/v1/files/retrieve",
        headers={"Authorization": f"Bearer {key}"},
        params={"file_id": file_id},
        timeout=config.timeout_seconds,
    )
    download_url = (data.get("file") or {}).get("download_url")
    if not download_url:
        raise VideoGenError("Réponse de récupération sans download_url.")
    try:
        with httpx.Client(timeout=config.timeout_seconds) as client:
            response = client.get(download_url)
            response.raise_for_status()
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(response.content)
    except httpx.HTTPError as exc:
        raise VideoGenError(f"Téléchargement du clip impossible: {exc}") from exc
    return output


def generate_clip(
    config: AIConfig,
    prompt: str,
    output: Path,
    *,
    model: str = DEFAULT_VIDEO_MODEL,
    poll_interval: float = POLL_INTERVAL_SECONDS,
    timeout: float = POLL_TIMEOUT_SECONDS,
    sleep: Callable[[float], None] = time.sleep,
    monotonic: Callable[[], float] = time.monotonic,
) -> Path:
    """Génère un clip vidéo : soumission → attente active → téléchargement."""
    if not prompt.strip():
        raise VideoGenError("Le prompt de clip vidéo est vide.")

    task_id = submit_task(config, prompt, model)
    deadline = monotonic() + timeout
    while True:
        status, file_id = poll_task(config, task_id)
        lowered = status.lower()
        if lowered in _SUCCESS:
            if not file_id:
                raise VideoGenError("Génération réussie mais file_id manquant.")
            return download_file(config, file_id, output)
        if lowered in _FAILURE:
            raise VideoGenError(f"Génération vidéo échouée (statut : {status or 'inconnu'}).")
        if monotonic() >= deadline:
            raise VideoGenError("Délai dépassé pour la génération du clip vidéo.")
        sleep(poll_interval)
