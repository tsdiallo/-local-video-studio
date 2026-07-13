from pathlib import Path

import pytest

from local_video_studio.services import video_gen
from local_video_studio.services.ai_providers import AIConfig, AIProvider
from local_video_studio.services.video_gen import VideoGenError, generate_clip


def _config() -> AIConfig:
    return AIConfig(provider=AIProvider.MINIMAX, api_key="test-key")


def test_generate_clip_requires_prompt(tmp_path: Path) -> None:
    with pytest.raises(VideoGenError):
        generate_clip(_config(), "   ", tmp_path / "clip.mp4")


def test_generate_clip_polls_until_success(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    statuses = iter([("Processing", ""), ("Processing", ""), ("Success", "file-42")])
    sleeps: list[float] = []

    monkeypatch.setattr(video_gen, "submit_task", lambda *a, **k: "task-1")
    monkeypatch.setattr(video_gen, "poll_task", lambda *a, **k: next(statuses))

    def fake_download(config, file_id, output):
        assert file_id == "file-42"
        Path(output).write_bytes(b"MP4")
        return output

    monkeypatch.setattr(video_gen, "download_file", fake_download)
    output = generate_clip(
        _config(), "un renard", tmp_path / "clip.mp4", sleep=sleeps.append
    )
    assert output.read_bytes() == b"MP4"
    assert len(sleeps) == 2  # deux attentes avant le succès


def test_generate_clip_raises_on_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(video_gen, "submit_task", lambda *a, **k: "task-1")
    monkeypatch.setattr(video_gen, "poll_task", lambda *a, **k: ("Fail", ""))
    with pytest.raises(VideoGenError, match="échouée"):
        generate_clip(_config(), "chat", tmp_path / "clip.mp4", sleep=lambda _s: None)


def test_generate_clip_times_out(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    clock = iter([0.0, 0.0, 100.0])  # début, 1er tour, puis au-delà du deadline
    monkeypatch.setattr(video_gen, "submit_task", lambda *a, **k: "task-1")
    monkeypatch.setattr(video_gen, "poll_task", lambda *a, **k: ("Processing", ""))
    with pytest.raises(VideoGenError, match="Délai"):
        generate_clip(
            _config(),
            "chat",
            tmp_path / "clip.mp4",
            timeout=10.0,
            sleep=lambda _s: None,
            monotonic=lambda: next(clock),
        )


def test_generate_clip_success_without_file_id_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(video_gen, "submit_task", lambda *a, **k: "task-1")
    monkeypatch.setattr(video_gen, "poll_task", lambda *a, **k: ("Success", ""))
    with pytest.raises(VideoGenError, match="file_id"):
        generate_clip(_config(), "chat", tmp_path / "clip.mp4", sleep=lambda _s: None)
