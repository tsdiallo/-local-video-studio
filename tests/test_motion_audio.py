from pathlib import Path

from local_video_studio.domain.models import FitMode, Scene
from local_video_studio.render.ffmpeg import mix_filter, scene_filter


def _scene(tmp_path: Path, **kwargs) -> Scene:
    source = tmp_path / "source.jpg"
    source.write_bytes(b"fake")
    return Scene(source=source, **kwargs)


def test_scene_filter_without_motion_uses_plain_fps(tmp_path: Path) -> None:
    scene = _scene(tmp_path, fit=FitMode.COVER, zoom=1.08)
    value = scene_filter(scene, 1080, 1920, 30, motion=False)
    assert "zoompan" not in value
    assert "fps=30" in value


def test_scene_filter_with_motion_adds_zoompan(tmp_path: Path) -> None:
    scene = _scene(tmp_path, fit=FitMode.COVER, zoom=1.2, duration=4.0)
    value = scene_filter(scene, 1080, 1920, 30, motion=True)
    assert "zoompan=" in value
    assert "s=1080x1920" in value
    assert ":fps=30" in value
    # Le fps simple est remplacé par le stage zoompan.
    assert ",fps=30," not in value


def test_scene_filter_motion_ignored_when_zoom_is_one(tmp_path: Path) -> None:
    scene = _scene(tmp_path, zoom=1.0)
    value = scene_filter(scene, 100, 100, 30, motion=True)
    assert "zoompan" not in value
    assert "fps=30" in value


def test_create_project_passes_motion_and_duck(tmp_path: Path) -> None:
    from local_video_studio.services.project_factory import create_project

    image = tmp_path / "a.jpg"
    image.write_bytes(b"x")
    project = create_project(
        files=[str(image)],
        captions="",
        duration=4.0,
        preset_name="Carré 1:1",
        soundtrack=None,
        voiceover=None,
        output=str(tmp_path / "out.mp4"),
        motion=True,
        duck_music=True,
    )
    assert project.motion is True
    assert project.duck_music is True


def test_scene_filter_without_transition_has_no_fade(tmp_path: Path) -> None:
    scene = _scene(tmp_path, duration=4.0)
    assert "fade=" not in scene_filter(scene, 100, 100, 30, transition=0.0)


def test_scene_filter_with_transition_adds_fades(tmp_path: Path) -> None:
    scene = _scene(tmp_path, duration=4.0)
    value = scene_filter(scene, 100, 100, 30, transition=0.5)
    assert "fade=t=in:st=0:d=0.5" in value
    assert "fade=t=out:st=3.5:d=0.5" in value


def test_scene_filter_transition_clamped_to_half_duration(tmp_path: Path) -> None:
    scene = _scene(tmp_path, duration=1.0)
    value = scene_filter(scene, 100, 100, 30, transition=5.0)
    # Le fondu est borné à la moitié de la durée (0.5), la sortie démarre à 0.5.
    assert "fade=t=in:st=0:d=0.5" in value
    assert "fade=t=out:st=0.5:d=0.5" in value


def test_create_project_passes_transition(tmp_path: Path) -> None:
    from local_video_studio.services.project_factory import create_project

    image = tmp_path / "a.jpg"
    image.write_bytes(b"x")
    project = create_project(
        files=[str(image)],
        captions="",
        duration=4.0,
        preset_name="Carré 1:1",
        soundtrack=None,
        voiceover=None,
        output=str(tmp_path / "out.mp4"),
        transition_seconds=0.7,
    )
    assert project.transition_seconds == 0.7


def test_mix_filter_default_uses_fixed_volume() -> None:
    value = mix_filter(duck=False)
    assert "volume=0.20" in value
    assert "sidechaincompress" not in value
    assert value.endswith("[aout]")


def test_mix_filter_duck_uses_sidechain() -> None:
    value = mix_filter(duck=True)
    assert "sidechaincompress" in value
    assert "asplit=2" in value  # la voix alimente à la fois le mix et le side-chain
    assert value.endswith("[aout]")
