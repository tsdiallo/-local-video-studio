from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from pathlib import Path


class Cache:
    """Cache adressé par contenu pour éviter de recalculer les appels IA coûteux.

    Une clé est dérivée des entrées ; le résultat (texte ou fichier) est stocké dans
    `root`. Quand le cache est désactivé, chaque appel recalcule et rien n'est écrit.
    """

    def __init__(self, root: str | Path, *, enabled: bool = True) -> None:
        self.root = Path(root)
        self.enabled = enabled

    def key(self, *parts: object) -> str:
        payload = json.dumps(parts, ensure_ascii=False, sort_keys=True, default=str)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:32]

    def text(self, key: str, producer: Callable[[], str]) -> str:
        path = self.root / f"{key}.txt"
        if self.enabled and path.exists():
            return path.read_text(encoding="utf-8")
        value = producer()
        if self.enabled:
            self.root.mkdir(parents=True, exist_ok=True)
            path.write_text(value, encoding="utf-8")
        return value

    def file(self, key: str, suffix: str, producer: Callable[[Path], None]) -> Path:
        path = self.root / f"{key}{suffix}"
        if self.enabled and path.exists() and path.stat().st_size > 0:
            return path
        self.root.mkdir(parents=True, exist_ok=True)
        producer(path)
        return path
