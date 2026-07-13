import os
from pathlib import Path

import pytest

from local_video_studio.services.env import load_env


def test_load_env_reads_dotenv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("dotenv")
    env_file = tmp_path / ".env"
    env_file.write_text("LVS_TEST_TOKEN=abc123\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("LVS_TEST_TOKEN", raising=False)

    assert load_env() is True
    assert os.getenv("LVS_TEST_TOKEN") == "abc123"


def test_load_env_is_safe_without_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    # Ne doit pas lever, qu'il y ait ou non un .env ou python-dotenv.
    load_env()
