import base64
from pathlib import Path

import pytest

from local_video_studio.services import image_gen
from local_video_studio.services.ai_providers import AIConfig, AIProvider, AIProviderError
from local_video_studio.services.image_gen import (
    build_images,
    generate_image,
    preset_image_size,
)


def _config() -> AIConfig:
    return AIConfig(provider=AIProvider.OPENAI, api_key="test-key")


def test_preset_image_size_by_orientation() -> None:
    assert preset_image_size(1920, 1080) == "1536x1024"
    assert preset_image_size(1080, 1920) == "1024x1536"
    assert preset_image_size(1080, 1080) == "1024x1024"


def test_generate_image_decodes_b64(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    payload = {"data": [{"b64_json": base64.b64encode(b"PNGDATA").decode()}]}
    monkeypatch.setattr(image_gen, "_post", lambda *a, **k: payload)
    output = tmp_path / "img.png"
    generate_image(_config(), "un chat", output)
    assert output.read_bytes() == b"PNGDATA"


def test_generate_image_requires_prompt(tmp_path: Path) -> None:
    with pytest.raises(AIProviderError):
        generate_image(_config(), "   ", tmp_path / "img.png")


def test_generate_image_requires_key(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(AIProviderError):
        generate_image(AIConfig(provider=AIProvider.OPENAI), "chat", tmp_path / "img.png")


def test_generate_image_rejects_missing_b64(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(image_gen, "_post", lambda *a, **k: {"data": [{}]})
    with pytest.raises(AIProviderError):
        generate_image(_config(), "chat", tmp_path / "img.png")


def test_build_images_uses_injected_generator(tmp_path: Path) -> None:
    def fake_generator(prompt: str, output: Path) -> Path:
        output.write_bytes(b"fake-" + prompt.encode())
        return output

    paths = build_images(
        ["scène une", "", "scène deux"], tmp_path, _config(), generator=fake_generator
    )
    assert len(paths) == 2  # les prompts vides sont ignorés
    assert all(path.exists() for path in paths)


def test_build_images_rejects_empty(tmp_path: Path) -> None:
    with pytest.raises(AIProviderError):
        build_images(["", "  "], tmp_path, _config())
