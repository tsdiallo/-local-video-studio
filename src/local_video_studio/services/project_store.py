from __future__ import annotations

from pathlib import Path

from local_video_studio.domain.models import Project


def save_project(project: Project, path: str | Path) -> Path:
    """Sérialise un projet en JSON réutilisable (médias référencés par chemin)."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(project.model_dump_json(indent=2), encoding="utf-8")
    return target


def load_project(path: str | Path) -> Project:
    """Recharge un projet depuis un JSON. Les médias référencés doivent exister."""
    return Project.model_validate_json(Path(path).read_text(encoding="utf-8"))
