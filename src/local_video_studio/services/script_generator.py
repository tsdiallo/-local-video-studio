from __future__ import annotations

import re

from local_video_studio.services.ai_providers import AIConfig, generate_text

SYSTEM_PROMPT = """Tu es réalisateur et copywriter vidéo.
Génère un storyboard court, concret et filmable à partir de médias fournis par l'utilisateur.
Réponds uniquement avec une légende par ligne, sans numérotation, sans markdown et sans explication.
Chaque ligne correspond à une scène. Les phrases doivent être brèves, naturelles et adaptées à une incrustation vidéo.
"""


def build_storyboard_prompt(subject: str, scene_count: int, duration: float, format_name: str) -> str:
    count = max(1, scene_count)
    return (
        f"Sujet ou objectif : {subject.strip()}\n"
        f"Nombre exact de scènes : {count}\n"
        f"Durée approximative par scène : {duration:g} secondes\n"
        f"Format de diffusion : {format_name}\n"
        "Crée une progression avec accroche, développement et conclusion/appel à l'action."
    )


def clean_storyboard(text: str, expected_count: int) -> str:
    lines: list[str] = []
    for raw in text.splitlines():
        line = re.sub(r"^\s*(?:[-*•]|\d+[.)-])\s*", "", raw).strip()
        line = line.strip('"“”')
        if line:
            lines.append(line)
    if not lines:
        raise ValueError("L'IA n'a produit aucune scène exploitable.")
    if expected_count > 0:
        lines = lines[:expected_count]
    return "\n".join(lines)


def generate_storyboard(
    config: AIConfig,
    subject: str,
    scene_count: int,
    duration: float,
    format_name: str,
) -> str:
    prompt = build_storyboard_prompt(subject, scene_count, duration, format_name)
    result = generate_text(config, prompt, SYSTEM_PROMPT)
    return clean_storyboard(result, scene_count)
