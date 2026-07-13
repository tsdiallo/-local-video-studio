from pathlib import Path

import pytest

from local_video_studio.services.subtitles import build_srt, write_srt


def test_build_srt_sequences_timestamps() -> None:
    srt = build_srt(["Accroche", "Action"], [2.0, 3.5])
    assert "00:00:00,000 --> 00:00:02,000" in srt
    assert "00:00:02,000 --> 00:00:05,500" in srt
    assert srt.startswith("1\n")
    assert "\n2\n" in srt


def test_build_srt_skips_empty_but_advances_clock() -> None:
    srt = build_srt(["", "Deuxième"], [2.0, 3.0])
    # La scène vide ne crée pas de bloc mais décale le temps de départ du suivant.
    assert srt.count(" --> ") == 1
    assert "00:00:02,000 --> 00:00:05,000" in srt
    assert srt.startswith("1\n")


def test_build_srt_length_mismatch_raises() -> None:
    with pytest.raises(ValueError):
        build_srt(["A"], [1.0, 2.0])


def test_write_srt_creates_file(tmp_path: Path) -> None:
    path = write_srt(["Salut"], [1.0], tmp_path / "subs" / "out.srt")
    assert path.exists()
    assert "Salut" in path.read_text(encoding="utf-8")
