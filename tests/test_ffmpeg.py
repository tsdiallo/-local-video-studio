from pathlib import Path

from local_video_studio.domain.models import FitMode, Scene
from local_video_studio.render.ffmpeg import scene_filter


def test_scene_filter_contains_caption(tmp_path: Path) -> None:
    source = tmp_path / "source.jpg"
    source.write_bytes(b"fake")
    scene = Scene(source=source, caption="Bonjour: monde", fit=FitMode.COVER)
    value = scene_filter(scene, 1080, 1920, 30)
    assert "crop=1080:1920" in value
    assert "Bonjour\\: monde" in value
    assert "drawtext=" in value
