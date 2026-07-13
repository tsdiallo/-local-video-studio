from pathlib import Path

import pytest

from local_video_studio.domain.models import FitMode, Scene
from local_video_studio.render.ffmpeg import default_fontfile, scene_filter


def test_scene_filter_contains_caption(tmp_path: Path) -> None:
    source = tmp_path / "source.jpg"
    source.write_bytes(b"fake")
    scene = Scene(source=source, caption="Bonjour monde", fit=FitMode.COVER)
    value = scene_filter(scene, 1080, 1920, 30)
    assert "crop=1080:1920" in value
    assert "text='Bonjour monde'" in value
    assert "drawtext=" in value
    assert "expansion=none" in value


def test_scene_filter_quotes_special_characters(tmp_path: Path) -> None:
    source = tmp_path / "source.jpg"
    source.write_bytes(b"fake")
    scene = Scene(source=source, caption="Passe à l'action : maintenant, vite", fit=FitMode.COVER)
    value = scene_filter(scene, 1080, 1920, 30)
    # Deux-points et virgule restent littéraux à l'intérieur des guillemets simples ;
    # seule l'apostrophe est protégée par la séquence '\''.
    assert "text='Passe à l'\\''action : maintenant, vite'" in value


def test_scene_filter_without_caption_has_no_drawtext(tmp_path: Path) -> None:
    source = tmp_path / "source.jpg"
    source.write_bytes(b"fake")
    scene = Scene(source=source, caption="")
    assert "drawtext" not in scene_filter(scene, 100, 100, 30)


def test_scene_filter_uses_override_font(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    font = tmp_path / "Ma Police.ttf"
    font.write_bytes(b"fake")
    monkeypatch.setenv("LOCAL_VIDEO_STUDIO_FONT", str(font))
    source = tmp_path / "source.jpg"
    source.write_bytes(b"fake")
    scene = Scene(source=source, caption="Salut")
    value = scene_filter(scene, 100, 100, 30)
    assert f"fontfile='{font.as_posix()}'" in value


def test_default_fontfile_prefers_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    font = tmp_path / "font.ttf"
    font.write_bytes(b"fake")
    monkeypatch.setenv("LOCAL_VIDEO_STUDIO_FONT", str(font))
    assert default_fontfile() == font


def test_default_fontfile_ignores_missing_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOCAL_VIDEO_STUDIO_FONT", "/does/not/exist.ttf")
    # Retombe sur les polices système (ou None) sans lever d'erreur.
    result = default_fontfile()
    assert result is None or result.exists()
