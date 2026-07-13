import json
from pathlib import Path

from local_video_studio.services.jobs import Job, JobQueue, JobStatus


def test_add_persists_and_reloads(tmp_path: Path) -> None:
    queue_path = tmp_path / "queue.json"
    queue = JobQueue(queue_path)
    job = queue.add(tmp_path / "project.json")
    assert job.status == JobStatus.PENDING
    assert queue_path.exists()

    reloaded = JobQueue(queue_path)
    assert len(reloaded.jobs) == 1
    assert reloaded.jobs[0].id == job.id


def test_run_marks_done_and_records_output(tmp_path: Path) -> None:
    queue = JobQueue(tmp_path / "queue.json")
    queue.add("p1.json")
    queue.add("p2.json")

    processed = queue.run(runner=lambda path: path.replace(".json", ".mp4"))
    assert [job.status for job in processed] == [JobStatus.DONE, JobStatus.DONE]
    assert queue.jobs[0].output == "p1.mp4"


def test_run_isolates_failures_and_continues(tmp_path: Path) -> None:
    queue = JobQueue(tmp_path / "queue.json")
    queue.add("bad.json")
    queue.add("good.json")

    def runner(path: str) -> str:
        if "bad" in path:
            raise RuntimeError("rendu impossible")
        return path.replace(".json", ".mp4")

    processed = queue.run(runner=runner)
    assert processed[0].status == JobStatus.FAILED
    assert processed[0].error == "rendu impossible"
    assert processed[1].status == JobStatus.DONE


def test_failed_jobs_are_retried_on_next_run(tmp_path: Path) -> None:
    queue = JobQueue(tmp_path / "queue.json")
    queue.add("p.json")
    queue.run(runner=lambda path: (_ for _ in ()).throw(RuntimeError("boom")))
    assert queue.jobs[0].status == JobStatus.FAILED

    # Une seconde exécution reprend les tâches échouées.
    processed = queue.run(runner=lambda path: "ok.mp4")
    assert len(processed) == 1
    assert queue.jobs[0].status == JobStatus.DONE


def test_interrupted_running_job_resumes_on_load(tmp_path: Path) -> None:
    queue_path = tmp_path / "queue.json"
    queue_path.write_text(
        json.dumps([{"id": "abc", "project_path": "p.json", "status": "running"}]),
        encoding="utf-8",
    )
    queue = JobQueue(queue_path)
    # Une tâche « running » interrompue redevient traitable.
    assert queue.jobs[0].status == JobStatus.PENDING
    assert queue.pending() == [queue.jobs[0]]


def test_done_jobs_are_not_reprocessed(tmp_path: Path) -> None:
    queue = JobQueue(tmp_path / "queue.json")
    queue.jobs.append(Job(id="x", project_path="p.json", status=JobStatus.DONE))
    processed = queue.run(runner=lambda path: "should-not-run.mp4")
    assert processed == []
