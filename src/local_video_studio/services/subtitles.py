from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path


def _timestamp(seconds: float) -> str:
    millis = max(0, int(round(seconds * 1000)))
    hours, rem = divmod(millis, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def build_srt(captions: Sequence[str], durations: Sequence[float]) -> str:
    """Construit un contenu SRT à partir des légendes et des durées par scène.

    Les scènes vides consomment leur durée (l'horloge avance) mais ne produisent
    pas de bloc de sous-titre.
    """
    if len(captions) != len(durations):
        raise ValueError("captions et durations doivent avoir la même longueur.")

    blocks: list[str] = []
    start = 0.0
    index = 1
    for caption, duration in zip(captions, durations):
        end = start + duration
        text = caption.strip()
        if text:
            blocks.append(f"{index}\n{_timestamp(start)} --> {_timestamp(end)}\n{text}\n")
            index += 1
        start = end
    return "\n".join(blocks)


def write_srt(captions: Sequence[str], durations: Sequence[float], path: str | Path) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(build_srt(captions, durations), encoding="utf-8")
    return target
