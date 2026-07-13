from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from local_video_studio.domain.models import Project
from local_video_studio.render.ffmpeg import RenderResult, render
from local_video_studio.services.ai_providers import AIConfig, AIProvider
from local_video_studio.services.project_factory import create_project
from local_video_studio.services.script_generator import generate_storyboard
from local_video_studio.services.subtitles import write_srt
from local_video_studio.services.tts import DEFAULT_VOICE, build_voiceover


@dataclass(frozen=True)
class AutopilotResult:
    project: Project
    render: RenderResult
    captions: str
    subtitles: Path | None = None


def _resolve_captions(
    captions: str,
    ai_config: AIConfig | None,
    subject: str,
    scene_count: int,
    duration: float,
    preset_name: str,
) -> str:
    text = captions.strip()
    if text:
        return text
    if ai_config is not None and ai_config.provider is not AIProvider.NONE:
        return generate_storyboard(ai_config, subject, scene_count, duration, preset_name)
    return ""


def autopilot(
    files: list[str],
    subject: str,
    captions: str,
    ai_config: AIConfig | None,
    duration: float,
    preset_name: str,
    soundtrack: str | None,
    voiceover: str | None,
    output: str,
    *,
    enable_tts: bool = False,
    voice: str = DEFAULT_VOICE,
    write_subtitles: bool = False,
    motion: bool = False,
    duck_music: bool = False,
    work_dir: Path | None = None,
) -> AutopilotResult:
    """Pipeline complet : storyboard (IA) → voix off (TTS) → durées → rendu FFmpeg.

    Si `captions` est vide et qu'un fournisseur IA est actif, le storyboard est généré.
    Si `enable_tts` est vrai, une voix off est synthétisée et la durée de chaque scène
    est calée sur sa narration.
    """
    if not files:
        raise ValueError("Ajoute au moins une image ou une vidéo.")

    scene_count = len(files)
    text = _resolve_captions(captions, ai_config, subject, scene_count, duration, preset_name)
    caption_lines = [line.strip() for line in text.splitlines() if line.strip()]

    durations: list[float] | None = None
    resolved_voiceover = voiceover
    if enable_tts:
        if not caption_lines:
            raise ValueError("Active l'IA ou saisis des textes pour générer la voix off.")
        # Une narration par scène, alignée sur le nombre de médias.
        scene_captions = (caption_lines + [""] * scene_count)[:scene_count]
        work = Path(work_dir) if work_dir is not None else Path(output).parent / ".tts"
        result = build_voiceover(
            scene_captions, work, voice=voice, fallback_duration=duration
        )
        durations = result.durations
        resolved_voiceover = str(result.path)

    project = create_project(
        files=files,
        captions=text,
        duration=duration,
        preset_name=preset_name,
        soundtrack=soundtrack,
        voiceover=resolved_voiceover,
        output=output,
        durations=durations,
        motion=motion,
        duck_music=duck_music,
    )

    subtitles: Path | None = None
    if write_subtitles:
        subtitles = write_srt(
            [scene.caption for scene in project.scenes],
            [scene.duration for scene in project.scenes],
            project.output.with_suffix(".srt"),
        )

    render_result = render(project)
    return AutopilotResult(
        project=project,
        render=render_result,
        captions="\n".join(caption_lines),
        subtitles=subtitles,
    )
