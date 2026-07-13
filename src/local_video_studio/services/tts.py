from __future__ import annotations

import asyncio
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from local_video_studio.render.ffmpeg import (
    concat_audio,
    pad_audio_to,
    probe_duration,
    silent_audio,
)

# Voix par défaut (français). D'autres voix sont listées par `edge-tts --list-voices`.
DEFAULT_VOICE = "fr-FR-DeniseNeural"
TAIL_PADDING = 0.4
MIN_SCENE_DURATION = 1.5


class TTSNotAvailableError(RuntimeError):
    pass


class TTSError(RuntimeError):
    pass


# Un synthétiseur transforme (texte, sortie, voix) en fichier audio.
Synthesizer = Callable[[str, Path, str], Path]


def synthesize_line(text: str, output: Path, voice: str = DEFAULT_VOICE) -> Path:
    """Synthétise une ligne de texte en MP3 via edge-tts (nécessite un accès réseau)."""
    try:
        import edge_tts
    except ModuleNotFoundError as exc:
        raise TTSNotAvailableError(
            "La synthèse vocale nécessite edge-tts. Installe l'extra : "
            'pip install -e ".[tts]"'
        ) from exc

    async def _run() -> None:
        communicate = edge_tts.Communicate(text, voice)
        await communicate.save(str(output))

    try:
        asyncio.run(_run())
    except Exception as exc:  # edge-tts lève diverses erreurs réseau/format
        raise TTSError(f"Échec de la synthèse vocale : {exc}") from exc

    if not output.exists() or output.stat().st_size == 0:
        raise TTSError("La synthèse vocale n'a produit aucun audio.")
    return output


def scene_duration(
    raw_seconds: float,
    *,
    tail_padding: float = TAIL_PADDING,
    minimum: float = MIN_SCENE_DURATION,
) -> float:
    """Déduit la durée d'une scène à partir de la durée de sa narration."""
    return round(max(minimum, raw_seconds + tail_padding), 2)


@dataclass(frozen=True)
class VoiceoverResult:
    path: Path
    durations: list[float]


def build_voiceover(
    captions: Sequence[str],
    work_dir: Path,
    *,
    voice: str = DEFAULT_VOICE,
    synthesizer: Synthesizer = synthesize_line,
    tail_padding: float = TAIL_PADDING,
    minimum: float = MIN_SCENE_DURATION,
    fallback_duration: float | None = None,
) -> VoiceoverResult:
    """Synthétise une narration par scène et l'assemble en une piste voix off alignée.

    Retourne la piste concaténée et la durée retenue pour chaque scène (dans l'ordre).
    Les scènes sans texte reçoivent un segment de silence, ce qui garde l'audio aligné
    sur la vidéo lorsqu'elles sont concaténées.
    """
    if not any(caption.strip() for caption in captions):
        raise TTSError("Aucun texte à synthétiser.")

    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    fallback = fallback_duration if fallback_duration is not None else minimum

    segments: list[Path] = []
    durations: list[float] = []
    for index, raw_caption in enumerate(captions):
        line = raw_caption.strip()
        segment = work_dir / f"segment-{index:04d}.wav"
        if line:
            raw_audio = work_dir / f"line-{index:04d}.mp3"
            synthesizer(line, raw_audio, voice)
            duration = scene_duration(
                probe_duration(raw_audio), tail_padding=tail_padding, minimum=minimum
            )
            pad_audio_to(raw_audio, segment, duration)
        else:
            duration = round(fallback, 2)
            silent_audio(segment, duration)
        segments.append(segment)
        durations.append(duration)

    voiceover = work_dir / "voiceover.wav"
    concat_audio(segments, voiceover)
    return VoiceoverResult(voiceover, durations)
