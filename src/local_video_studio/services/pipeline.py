from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from local_video_studio.domain.models import Project
from local_video_studio.render.ffmpeg import RenderResult, render
from local_video_studio.services.ai_providers import AIConfig, AIProvider
from local_video_studio.services.cache import Cache
from local_video_studio.services.image_gen import (
    DEFAULT_IMAGE_MODEL,
    generate_image,
    preset_image_size,
)
from local_video_studio.services.presets import DEFAULT_PRESETS
from local_video_studio.services.project_factory import create_project
from local_video_studio.services.script_generator import generate_storyboard
from local_video_studio.services.subtitles import write_srt
from local_video_studio.services.tts import DEFAULT_VOICE, build_voiceover
from local_video_studio.services.video_gen import DEFAULT_VIDEO_MODEL, generate_clip


@dataclass(frozen=True)
class AutopilotResult:
    project: Project
    render: RenderResult
    captions: str
    subtitles: Path | None = None


def _has_ai(ai_config: AIConfig | None) -> bool:
    return ai_config is not None and ai_config.provider is not AIProvider.NONE


def _resolve_captions(
    captions: str,
    ai_config: AIConfig | None,
    subject: str,
    scene_count: int,
    duration: float,
    preset_name: str,
    cache: Cache | None = None,
) -> str:
    text = captions.strip()
    if text:
        return text
    if not _has_ai(ai_config):
        return ""
    assert ai_config is not None  # garanti par _has_ai

    def produce() -> str:
        return generate_storyboard(ai_config, subject, scene_count, duration, preset_name)

    if cache is None:
        return produce()
    key = cache.key(
        "storyboard",
        ai_config.provider.value,
        ai_config.resolved_model,
        subject,
        scene_count,
        duration,
        preset_name,
    )
    return cache.text(key, produce)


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
    transition_seconds: float = 0.0,
    generate_images: bool = False,
    generate_clips: bool = False,
    scene_count: int = 3,
    image_model: str = DEFAULT_IMAGE_MODEL,
    video_model: str = DEFAULT_VIDEO_MODEL,
    use_cache: bool = True,
    work_dir: Path | None = None,
) -> AutopilotResult:
    """Pipeline complet : (clips/images IA) → storyboard → voix off → durées → rendu.

    Si `captions` est vide et qu'un fournisseur IA est actif, le storyboard est généré.
    Sans média, `generate_clips` génère un clip vidéo par scène (prioritaire) ou
    `generate_images` génère une image par scène, à partir du storyboard.
    Si `enable_tts` est vrai, une voix off est synthétisée et la durée de chaque scène
    est calée sur sa narration.
    """
    work_root = Path(work_dir) if work_dir is not None else Path(output).parent
    cache = Cache(work_root / ".cache", enabled=use_cache)

    if not files:
        if not ((generate_clips or generate_images) and _has_ai(ai_config)):
            raise ValueError(
                "Ajoute au moins un média, ou active la génération d'images/clips IA."
            )
        count = max(1, scene_count)
        text = _resolve_captions(captions, ai_config, subject, count, duration, preset_name, cache)
        caption_lines = [line.strip() for line in text.splitlines() if line.strip()] or [subject]
        preset = DEFAULT_PRESETS[preset_name]
        size = preset_image_size(preset.width, preset.height)
        prompts = [f"{subject}. Scène : {line}".strip(" .") for line in caption_lines]
        assert ai_config is not None  # garanti par _has_ai ci-dessus
        if generate_clips:
            files = [
                str(
                    cache.file(
                        cache.key("clip", video_model, prompt),
                        ".mp4",
                        lambda out, prompt=prompt: generate_clip(
                            ai_config, prompt, out, model=video_model
                        ),
                    )
                )
                for prompt in prompts
            ]
        else:
            files = [
                str(
                    cache.file(
                        cache.key("image", image_model, size, prompt),
                        ".png",
                        lambda out, prompt=prompt: generate_image(
                            ai_config, prompt, out, model=image_model, size=size
                        ),
                    )
                )
                for prompt in prompts
            ]
    else:
        text = _resolve_captions(
            captions, ai_config, subject, len(files), duration, preset_name, cache
        )
        caption_lines = [line.strip() for line in text.splitlines() if line.strip()]

    scene_count = len(files)

    durations: list[float] | None = None
    resolved_voiceover = voiceover
    if enable_tts:
        if not caption_lines:
            raise ValueError("Active l'IA ou saisis des textes pour générer la voix off.")
        # Une narration par scène, alignée sur le nombre de médias.
        scene_captions = (caption_lines + [""] * scene_count)[:scene_count]
        result = build_voiceover(
            scene_captions, work_root / ".tts", voice=voice, fallback_duration=duration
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
        transition_seconds=transition_seconds,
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
