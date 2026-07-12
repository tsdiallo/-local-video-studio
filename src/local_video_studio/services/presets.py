from __future__ import annotations

import json
from pathlib import Path

from local_video_studio.domain.models import VideoPreset


DEFAULT_PRESETS = {
    "Reels / TikTok 9:16": VideoPreset(name="vertical", width=1080, height=1920),
    "YouTube 16:9": VideoPreset(name="youtube", width=1920, height=1080),
    "Carré 1:1": VideoPreset(name="square", width=1080, height=1080),
}


def load_preset(path: Path) -> VideoPreset:
    return VideoPreset.model_validate(json.loads(path.read_text(encoding="utf-8")))
