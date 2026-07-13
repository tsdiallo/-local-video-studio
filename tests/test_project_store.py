from pathlib import Path

from local_video_studio.domain.models import Project, Scene, VideoPreset
from local_video_studio.services.project_store import load_project, save_project


def test_save_and_load_round_trip(tmp_path: Path) -> None:
    image = tmp_path / "a.jpg"
    image.write_bytes(b"fake")
    project = Project(
        preset=VideoPreset(name="test", width=100, height=100),
        scenes=[Scene(source=image, duration=2.5, caption="Salut")],
        output=tmp_path / "video.mp4",
    )
    path = save_project(project, tmp_path / "project.json")
    assert path.exists()

    loaded = load_project(path)
    assert loaded.scenes[0].caption == "Salut"
    assert loaded.scenes[0].duration == 2.5
    assert loaded.preset.width == 100
