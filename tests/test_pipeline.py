from pathlib import Path

import pytest

from local_video_studio.render.ffmpeg import RenderResult
from local_video_studio.services import pipeline
from local_video_studio.services.ai_providers import AIConfig, AIProvider
from local_video_studio.services.tts import VoiceoverResult


def _media(tmp_path: Path, count: int) -> list[str]:
    files = []
    for index in range(count):
        path = tmp_path / f"media-{index}.jpg"
        path.write_bytes(b"fake")
        files.append(str(path))
    return files


def _capture_render(monkeypatch: pytest.MonkeyPatch) -> dict:
    captured: dict = {}

    def fake_render(project):
        captured["project"] = project
        return RenderResult(project.output, [])

    monkeypatch.setattr(pipeline, "render", fake_render)
    return captured


def test_autopilot_requires_media() -> None:
    with pytest.raises(ValueError):
        pipeline.autopilot([], "sujet", "", None, 4.0, "Carré 1:1", None, None, "out.mp4")


def test_autopilot_uniform_duration_without_tts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured = _capture_render(monkeypatch)
    files = _media(tmp_path, 2)
    result = pipeline.autopilot(
        files,
        "",
        "Une\nDeux",
        AIConfig(provider=AIProvider.NONE),
        3.0,
        "Carré 1:1",
        None,
        None,
        str(tmp_path / "out.mp4"),
    )
    project = captured["project"]
    assert [scene.duration for scene in project.scenes] == [3.0, 3.0]
    assert [scene.caption for scene in project.scenes] == ["Une", "Deux"]
    assert result.render.output == project.output


def test_autopilot_generates_captions_when_empty(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _capture_render(monkeypatch)
    monkeypatch.setattr(pipeline, "generate_storyboard", lambda *a, **k: "Accroche\nAction")
    files = _media(tmp_path, 2)
    result = pipeline.autopilot(
        files,
        "sujet",
        "",
        AIConfig(provider=AIProvider.OPENAI, api_key="k"),
        3.0,
        "Carré 1:1",
        None,
        None,
        str(tmp_path / "out.mp4"),
    )
    assert result.captions == "Accroche\nAction"


def test_autopilot_tts_sets_per_scene_durations(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured = _capture_render(monkeypatch)
    voice_path = tmp_path / "voiceover.wav"
    voice_path.write_bytes(b"RIFFfake")

    def fake_build(captions, work_dir, **kwargs):
        assert list(captions) == ["Une", "Deux"]
        return VoiceoverResult(voice_path, [2.5, 3.5])

    monkeypatch.setattr(pipeline, "build_voiceover", fake_build)
    files = _media(tmp_path, 2)
    pipeline.autopilot(
        files,
        "",
        "Une\nDeux",
        AIConfig(provider=AIProvider.NONE),
        4.0,
        "Carré 1:1",
        None,
        None,
        str(tmp_path / "out.mp4"),
        enable_tts=True,
    )
    project = captured["project"]
    assert [scene.duration for scene in project.scenes] == [2.5, 3.5]
    assert str(project.voiceover) == str(voice_path.resolve())


def test_autopilot_without_media_requires_images() -> None:
    with pytest.raises(ValueError):
        pipeline.autopilot(
            [], "sujet", "", AIConfig(provider=AIProvider.NONE), 4.0, "Carré 1:1", None, None,
            "out.mp4",
        )


def test_autopilot_generates_images_when_no_media(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured = _capture_render(monkeypatch)
    monkeypatch.setattr(pipeline, "generate_storyboard", lambda *a, **k: "Plan large\nGros plan")

    def fake_build_images(prompts, work_dir, config, **kwargs):
        assert list(prompts)  # au moins un prompt dérivé du storyboard
        paths = []
        for index in range(len(list(prompts))):
            path = Path(work_dir) / f"img-{index}.png"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"PNG")
            paths.append(path)
        return paths

    monkeypatch.setattr(pipeline, "build_images", fake_build_images)
    result = pipeline.autopilot(
        [],
        "un renard",
        "",
        AIConfig(provider=AIProvider.OPENAI, api_key="k"),
        4.0,
        "Carré 1:1",
        None,
        None,
        str(tmp_path / "out.mp4"),
        generate_images=True,
        scene_count=2,
    )
    project = captured["project"]
    assert len(project.scenes) == 2
    assert result.captions == "Plan large\nGros plan"


def test_autopilot_tts_requires_text(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _capture_render(monkeypatch)
    files = _media(tmp_path, 1)
    with pytest.raises(ValueError):
        pipeline.autopilot(
            files,
            "",
            "",
            AIConfig(provider=AIProvider.NONE),
            4.0,
            "Carré 1:1",
            None,
            None,
            str(tmp_path / "out.mp4"),
            enable_tts=True,
        )
