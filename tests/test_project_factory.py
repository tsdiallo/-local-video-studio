from pathlib import Path

from local_video_studio.services.project_factory import create_project


def test_captions_are_mapped_to_scenes(tmp_path: Path) -> None:
    first = tmp_path / "1.jpg"
    second = tmp_path / "2.jpg"
    first.write_bytes(b"x")
    second.write_bytes(b"x")
    project = create_project(
        files=[str(first), str(second)],
        captions="Première\nDeuxième",
        duration=3.0,
        preset_name="Carré 1:1",
        soundtrack=None,
        voiceover=None,
        output=str(tmp_path / "out.mp4"),
    )
    assert [scene.caption for scene in project.scenes] == ["Première", "Deuxième"]
    assert project.preset.width == project.preset.height == 1080


def test_per_scene_durations_are_applied(tmp_path: Path) -> None:
    first = tmp_path / "1.jpg"
    second = tmp_path / "2.jpg"
    first.write_bytes(b"x")
    second.write_bytes(b"x")
    project = create_project(
        files=[str(first), str(second)],
        captions="",
        duration=4.0,
        preset_name="Carré 1:1",
        soundtrack=None,
        voiceover=None,
        output=str(tmp_path / "out.mp4"),
        durations=[2.0, 6.0],
    )
    assert [scene.duration for scene in project.scenes] == [2.0, 6.0]


def test_missing_durations_fall_back_to_uniform(tmp_path: Path) -> None:
    first = tmp_path / "1.jpg"
    second = tmp_path / "2.jpg"
    first.write_bytes(b"x")
    second.write_bytes(b"x")
    project = create_project(
        files=[str(first), str(second)],
        captions="",
        duration=4.0,
        preset_name="Carré 1:1",
        soundtrack=None,
        voiceover=None,
        output=str(tmp_path / "out.mp4"),
        durations=[2.0],
    )
    assert [scene.duration for scene in project.scenes] == [2.0, 4.0]
