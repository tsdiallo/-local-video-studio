from __future__ import annotations

import json
import uuid
from collections.abc import Callable
from dataclasses import asdict, dataclass
from enum import StrEnum
from pathlib import Path

from local_video_studio.render.ffmpeg import render
from local_video_studio.services.project_store import load_project


class JobStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


@dataclass
class Job:
    id: str
    project_path: str
    status: str = JobStatus.PENDING
    output: str | None = None
    error: str | None = None


# Un runner transforme un chemin de projet JSON en chemin de vidéo produite.
JobRunner = Callable[[str], str]


def render_project_file(project_path: str) -> str:
    project = load_project(project_path)
    return str(render(project).output)


class JobQueue:
    """File de rendu persistée en JSON, reprenant les tâches en attente ou échouées."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.jobs: list[Job] = []
        if self.path.exists():
            self._load()

    def _load(self) -> None:
        data = json.loads(self.path.read_text(encoding="utf-8"))
        jobs = [Job(**item) for item in data]
        # Une tâche laissée « running » a été interrompue : on la remet en attente.
        for job in jobs:
            if job.status == JobStatus.RUNNING:
                job.status = JobStatus.PENDING
        self.jobs = jobs

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps([asdict(job) for job in self.jobs], indent=2, ensure_ascii=False)
        self.path.write_text(payload, encoding="utf-8")

    def add(self, project_path: str | Path) -> Job:
        job = Job(id=uuid.uuid4().hex[:12], project_path=str(project_path))
        self.jobs.append(job)
        self.save()
        return job

    def pending(self) -> list[Job]:
        return [job for job in self.jobs if job.status in (JobStatus.PENDING, JobStatus.FAILED)]

    def run(self, runner: JobRunner = render_project_file) -> list[Job]:
        """Traite les tâches en attente/échouées, en persistant après chacune (reprise)."""
        processed: list[Job] = []
        for job in self.pending():
            job.status = JobStatus.RUNNING
            job.error = None
            self.save()
            try:
                job.output = runner(job.project_path)
                job.status = JobStatus.DONE
            except Exception as exc:  # une tâche échouée ne doit pas bloquer la file
                job.status = JobStatus.FAILED
                job.error = str(exc)
            self.save()
            processed.append(job)
        return processed
