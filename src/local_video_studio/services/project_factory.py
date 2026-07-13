from __future__ import annotations

from pathlib import Path

from local_video_studio.domain.models import Project, Scene
from local_video_studio.services.presets import DEFAULT_PRESETS


def create_project(
    files: list[str],
    captions: str,
    duration: float,
    preset_name: str,
    soundtrack: str | None,
    voiceover: str | None,
    output: str,
    durations: list[float] | None = None,
    motion: bool = False,
    duck_music: bool = False,
    transition_seconds: float = 0.0,
) -> Project:
    if not files:
        raise ValueError("Ajoute au moins une image ou une vidéo.")

    caption_lines = [line.strip() for line in captions.splitlines()]
    scenes = [
        Scene(
            source=Path(file),
            duration=durations[index] if durations and index < len(durations) else duration,
            caption=caption_lines[index] if index < len(caption_lines) else "",
        )
        for index, file in enumerate(files)
    ]

    return Project(
        preset=DEFAULT_PRESETS[preset_name],
        scenes=scenes,
        soundtrack=Path(soundtrack) if soundtrack else None,
        voiceover=Path(voiceover) if voiceover else None,
        output=Path(output),
        motion=motion,
        duck_music=duck_music,
        transition_seconds=transition_seconds,
    )
