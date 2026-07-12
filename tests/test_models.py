from pathlib import Path

import pytest

from local_video_studio.domain.models import Project, Scene, VideoPreset


def test_project_requires_mp4(tmp_path: Path) -> None:
    image = tmp_path / "image.png"
    image.write_bytes(b"fake")
    with pytest.raises(ValueError, match=".mp4"):
        Project(
            preset=VideoPreset(name="test", width=100, height=100),
            scenes=[Scene(source=image)],
            output=tmp_path / "video.avi",
        )
