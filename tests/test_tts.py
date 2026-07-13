import shutil
import subprocess
from pathlib import Path

import pytest

from local_video_studio.services.tts import TTSError, build_voiceover, scene_duration

ffmpeg_missing = shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None


def test_scene_duration_applies_padding_and_minimum() -> None:
    assert scene_duration(3.0, tail_padding=0.4, minimum=1.5) == 3.4
    assert scene_duration(0.5, tail_padding=0.4, minimum=1.5) == 1.5
    assert scene_duration(2.344, tail_padding=0.0, minimum=0.0) == 2.34


def test_build_voiceover_rejects_empty_captions(tmp_path: Path) -> None:
    with pytest.raises(TTSError):
        build_voiceover(["", "   "], tmp_path)


@pytest.mark.skipif(ffmpeg_missing, reason="FFmpeg/ffprobe requis pour la synthèse audio")
def test_build_voiceover_aligns_and_silences(tmp_path: Path) -> None:
    def fake_synth(text: str, output: Path, voice: str) -> Path:
        # Remplace edge-tts par un ton local d'une seconde (aucun réseau requis).
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=440:duration=1.0",
                "-f",
                "wav",
                "-c:a",
                "pcm_s16le",
                str(output),
            ],
            check=True,
            capture_output=True,
        )
        return output

    result = build_voiceover(
        ["Bonjour", "", "Salut"],
        tmp_path,
        synthesizer=fake_synth,
        fallback_duration=2.0,
    )
    assert result.path.exists()
    assert len(result.durations) == 3
    # Scène 1 : ~1.0 s + padding, plancher 1.5 s -> 1.5 ; scène vide -> silence de 2.0 s.
    assert result.durations[0] == 1.5
    assert result.durations[1] == 2.0
