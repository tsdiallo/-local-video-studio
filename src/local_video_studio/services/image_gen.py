from __future__ import annotations

import base64
from collections.abc import Callable, Sequence
from pathlib import Path

from local_video_studio.services.ai_providers import AIConfig, AIProviderError, _post

DEFAULT_IMAGE_MODEL = "gpt-image-1"
DEFAULT_IMAGE_SIZE = "1024x1024"

# Un générateur transforme (prompt, chemin de sortie) en fichier image.
ImageGenerator = Callable[[str, Path], Path]


def preset_image_size(width: int, height: int) -> str:
    """Choisit une taille d'image compatible OpenAI selon l'orientation du format."""
    if width > height:
        return "1536x1024"
    if height > width:
        return "1024x1536"
    return "1024x1024"


def generate_image(
    config: AIConfig,
    prompt: str,
    output: Path,
    *,
    model: str = DEFAULT_IMAGE_MODEL,
    size: str = DEFAULT_IMAGE_SIZE,
) -> Path:
    """Génère une image via l'API OpenAI Images et l'écrit sur disque (PNG b64)."""
    if not prompt.strip():
        raise AIProviderError("Le prompt d'image est vide.")
    key = config.resolved_api_key
    if not key:
        raise AIProviderError("Clé absente pour la génération d'images.")

    base = (config.base_url or "https://api.openai.com").rstrip("/")
    data = _post(
        f"{base}/v1/images/generations",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        payload={
            "model": model or DEFAULT_IMAGE_MODEL,
            "prompt": prompt,
            "size": size,
            "n": 1,
        },
        timeout=config.timeout_seconds,
    )
    try:
        item = data["data"][0]
    except (KeyError, IndexError, TypeError) as exc:
        raise AIProviderError("Réponse image vide ou inattendue.") from exc

    encoded = item.get("b64_json")
    if not encoded:
        raise AIProviderError("La réponse image ne contient pas de contenu b64_json.")

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(base64.b64decode(encoded))
    return output


def build_images(
    prompts: Sequence[str],
    work_dir: Path,
    config: AIConfig,
    *,
    model: str = DEFAULT_IMAGE_MODEL,
    size: str = DEFAULT_IMAGE_SIZE,
    generator: ImageGenerator | None = None,
) -> list[Path]:
    """Génère une image par prompt et retourne les chemins, dans l'ordre."""
    prompts = [prompt.strip() for prompt in prompts if prompt.strip()]
    if not prompts:
        raise AIProviderError("Aucun prompt d'image à générer.")

    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for index, prompt in enumerate(prompts):
        output = work_dir / f"image-{index:04d}.png"
        if generator is not None:
            generator(prompt, output)
        else:
            generate_image(config, prompt, output, model=model, size=size)
        paths.append(output)
    return paths
