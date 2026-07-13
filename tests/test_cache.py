from pathlib import Path

from local_video_studio.services.cache import Cache


def test_key_is_deterministic_and_sensitive(tmp_path: Path) -> None:
    cache = Cache(tmp_path)
    assert cache.key("a", 1) == cache.key("a", 1)
    assert cache.key("a", 1) != cache.key("a", 2)


def test_text_caches_producer(tmp_path: Path) -> None:
    cache = Cache(tmp_path)
    calls = {"count": 0}

    def producer() -> str:
        calls["count"] += 1
        return "storyboard"

    key = cache.key("k")
    assert cache.text(key, producer) == "storyboard"
    assert cache.text(key, producer) == "storyboard"
    assert calls["count"] == 1


def test_text_disabled_always_recomputes(tmp_path: Path) -> None:
    cache = Cache(tmp_path, enabled=False)
    calls = {"count": 0}

    def producer() -> str:
        calls["count"] += 1
        return "x"

    key = cache.key("k")
    cache.text(key, producer)
    cache.text(key, producer)
    assert calls["count"] == 2
    assert not (tmp_path / f"{key}.txt").exists()


def test_file_caches_producer(tmp_path: Path) -> None:
    cache = Cache(tmp_path)
    calls = {"count": 0}

    def producer(path: Path) -> None:
        calls["count"] += 1
        path.write_bytes(b"PNG")

    key = cache.key("img")
    first = cache.file(key, ".png", producer)
    second = cache.file(key, ".png", producer)
    assert first == second
    assert first.read_bytes() == b"PNG"
    assert calls["count"] == 1
