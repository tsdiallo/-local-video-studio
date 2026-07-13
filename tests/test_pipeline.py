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

    def fake_generate_image(config, prompt, output, **kwargs):
        assert prompt.strip()  # prompt dérivé du storyboard
        Path(output).write_bytes(b"PNG")
        return output

    monkeypatch.setattr(pipeline, "generate_image", fake_generate_image)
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
        work_dir=tmp_path,
    )
    project = captured["project"]
    assert len(project.scenes) == 2
    assert result.captions == "Plan large\nGros plan"


def test_autopilot_caches_storyboard_and_images(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _capture_render(monkeypatch)
    storyboard_calls = {"count": 0}
    image_calls = {"count": 0}

    def fake_storyboard(*a, **k):
        storyboard_calls["count"] += 1
        return "Plan large\nGros plan"

    def fake_generate_image(config, prompt, output, **kwargs):
        image_calls["count"] += 1
        Path(output).write_bytes(b"PNG")
        return output

    monkeypatch.setattr(pipeline, "generate_storyboard", fake_storyboard)
    monkeypatch.setattr(pipeline, "generate_image", fake_generate_image)

    kwargs = dict(
        subject="un renard",
        captions="",
        ai_config=AIConfig(provider=AIProvider.OPENAI, api_key="k"),
        duration=4.0,
        preset_name="Carré 1:1",
        soundtrack=None,
        voiceover=None,
        output=str(tmp_path / "out.mp4"),
        generate_images=True,
        scene_count=2,
        work_dir=tmp_path,
    )
    pipeline.autopilot([], **kwargs)
    pipeline.autopilot([], **kwargs)
    # Deuxième run : tout est servi depuis le cache.
    assert storyboard_calls["count"] == 1
    assert image_calls["count"] == 2  # 2 scènes, générées une seule fois


def test_autopilot_no_cache_recomputes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _capture_render(monkeypatch)
    storyboard_calls = {"count": 0}
    monkeypatch.setattr(
        pipeline,
        "generate_storyboard",
        lambda *a, **k: storyboard_calls.__setitem__("count", storyboard_calls["count"] + 1)
        or "Une\nDeux",
    )

    def fake_generate_image(config, prompt, output, **kwargs):
        Path(output).write_bytes(b"PNG")
        return output

    monkeypatch.setattr(pipeline, "generate_image", fake_generate_image)
    kwargs = dict(
        subject="renard",
        captions="",
        ai_config=AIConfig(provider=AIProvider.OPENAI, api_key="k"),
        duration=4.0,
        preset_name="Carré 1:1",
        soundtrack=None,
        voiceover=None,
        output=str(tmp_path / "out.mp4"),
        generate_images=True,
        scene_count=2,
        use_cache=False,
        work_dir=tmp_path,
    )
    pipeline.autopilot([], **kwargs)
    pipeline.autopilot([], **kwargs)
    assert storyboard_calls["count"] == 2


def test_autopilot_generates_clips_when_no_media(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured = _capture_render(monkeypatch)
    monkeypatch.setattr(pipeline, "generate_storyboard", lambda *a, **k: "Plan\nContre-plan")

    def fake_generate_clip(config, prompt, output, **kwargs):
        Path(output).write_bytes(b"MP4")
        return output

    monkeypatch.setattr(pipeline, "generate_clip", fake_generate_clip)
    pipeline.autopilot(
        [],
        "un renard",
        "",
        AIConfig(provider=AIProvider.MINIMAX, api_key="k"),
        4.0,
        "Carré 1:1",
        None,
        None,
        str(tmp_path / "out.mp4"),
        generate_clips=True,
        scene_count=2,
        work_dir=tmp_path,
    )
    project = captured["project"]
    assert len(project.scenes) == 2
    assert all(str(scene.source).endswith(".mp4") for scene in project.scenes)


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
