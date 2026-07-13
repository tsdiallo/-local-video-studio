from __future__ import annotations

from pathlib import Path

import typer

from local_video_studio.render.ffmpeg import render
from local_video_studio.services.ai_providers import AIConfig, AIProvider
from local_video_studio.services.env import load_env
from local_video_studio.services.image_gen import DEFAULT_IMAGE_MODEL
from local_video_studio.services.jobs import JobQueue, JobStatus
from local_video_studio.services.pipeline import autopilot
from local_video_studio.services.presets import DEFAULT_PRESETS
from local_video_studio.services.project_factory import create_project
from local_video_studio.services.project_store import load_project
from local_video_studio.services.project_store import save_project as store_save_project
from local_video_studio.services.subtitles import write_srt
from local_video_studio.services.tts import DEFAULT_VOICE
from local_video_studio.services.video_gen import DEFAULT_VIDEO_MODEL

app = typer.Typer(no_args_is_help=True)
queue_app = typer.Typer(no_args_is_help=True, help="File de rendu locale (batch).")
app.add_typer(queue_app, name="queue")

DEFAULT_QUEUE = Path("outputs/queue.json")


@app.callback()
def _main() -> None:
    """Charge les variables du fichier .env avant toute commande."""
    load_env()


@app.command()
def ui(host: str = "127.0.0.1", port: int = 7860, share: bool = False) -> None:
    """Lance l'interface web locale."""
    from local_video_studio.ui.gradio_app import build_app

    build_app().launch(server_name=host, server_port=port, share=share)


@app.command()
def make(
    media: list[Path] = typer.Argument(..., exists=True),
    output: Path = typer.Option(Path("outputs/video.mp4"), "--output", "-o"),
    preset: str = typer.Option("Reels / TikTok 9:16"),
    duration: float = typer.Option(4.0, min=0.1, max=120),
    captions: Path | None = typer.Option(None, exists=True),
    soundtrack: Path | None = typer.Option(None, exists=True),
    voiceover: Path | None = typer.Option(None, exists=True),
    srt: bool = typer.Option(False, "--srt", help="Écrit aussi un fichier .srt."),
    motion: bool = typer.Option(False, "--motion", help="Zoom Ken Burns par scène."),
    duck: bool = typer.Option(False, "--duck", help="Baisse la musique sous la voix."),
    transition: float = typer.Option(0.0, min=0.0, max=5.0, help="Fondu au noir (s) par scène."),
    save_project: Path | None = typer.Option(None, help="Enregistre le projet en JSON."),
) -> None:
    """Génère une vidéo depuis le terminal."""
    if preset not in DEFAULT_PRESETS:
        raise typer.BadParameter(f"Preset inconnu. Valeurs: {', '.join(DEFAULT_PRESETS)}")
    caption_text = captions.read_text(encoding="utf-8") if captions else ""
    project = create_project(
        files=[str(path) for path in media],
        captions=caption_text,
        duration=duration,
        preset_name=preset,
        soundtrack=str(soundtrack) if soundtrack else None,
        voiceover=str(voiceover) if voiceover else None,
        output=str(output),
        motion=motion,
        duck_music=duck,
        transition_seconds=transition,
    )
    if save_project:
        typer.echo(f"Projet enregistré: {store_save_project(project, save_project)}")
    if srt:
        subtitle_path = write_srt(
            [scene.caption for scene in project.scenes],
            [scene.duration for scene in project.scenes],
            project.output.with_suffix(".srt"),
        )
        typer.echo(f"Sous-titres écrits: {subtitle_path}")
    result = render(project)
    typer.echo(f"Vidéo générée: {result.output}")


@app.command()
def auto(
    media: list[Path] | None = typer.Argument(None, help="Médias (facultatif si --images)."),
    subject: str = typer.Option("", "--subject", "-s", help="Sujet passé à l'IA."),
    provider: str = typer.Option(AIProvider.NONE.value, help="Fournisseur IA."),
    model: str = typer.Option("", help="Modèle IA (défaut du fournisseur si vide)."),
    output: Path = typer.Option(Path("outputs/video.mp4"), "--output", "-o"),
    preset: str = typer.Option("Reels / TikTok 9:16"),
    duration: float = typer.Option(4.0, min=0.1, max=120),
    captions: Path | None = typer.Option(None, exists=True, help="Textes déjà rédigés."),
    tts: bool = typer.Option(False, "--tts/--no-tts", help="Génère la voix off (edge-tts)."),
    voice: str = typer.Option(DEFAULT_VOICE, help="Voix edge-tts."),
    srt: bool = typer.Option(False, "--srt", help="Écrit aussi un fichier .srt."),
    motion: bool = typer.Option(False, "--motion", help="Zoom Ken Burns par scène."),
    duck: bool = typer.Option(False, "--duck", help="Baisse la musique sous la voix."),
    transition: float = typer.Option(0.0, min=0.0, max=5.0, help="Fondu au noir (s) par scène."),
    images: bool = typer.Option(False, "--images", help="Génère les images (sans média)."),
    clips: bool = typer.Option(False, "--clips", help="Génère des clips vidéo (sans média)."),
    scenes: int = typer.Option(3, min=1, max=20, help="Nombre de scènes si --images/--clips."),
    image_model: str = typer.Option(DEFAULT_IMAGE_MODEL, help="Modèle de génération d'images."),
    video_model: str = typer.Option(DEFAULT_VIDEO_MODEL, help="Modèle de génération de clips."),
    cache: bool = typer.Option(True, "--cache/--no-cache", help="Réutilise les résultats IA."),
    soundtrack: Path | None = typer.Option(None, exists=True),
    save_project: Path | None = typer.Option(None, help="Enregistre le projet en JSON."),
) -> None:
    """Pipeline complet : storyboard IA, images, voix off et rendu en une commande."""
    if preset not in DEFAULT_PRESETS:
        raise typer.BadParameter(f"Preset inconnu. Valeurs: {', '.join(DEFAULT_PRESETS)}")
    try:
        provider_enum = AIProvider(provider)
    except ValueError as exc:
        valid = ", ".join(item.value for item in AIProvider)
        raise typer.BadParameter(f"Fournisseur inconnu. Valeurs: {valid}") from exc

    media = media or []
    for path in media:
        if not path.exists():
            raise typer.BadParameter(f"Média introuvable: {path}")

    ai_config = AIConfig(provider=provider_enum, model=model)
    caption_text = captions.read_text(encoding="utf-8") if captions else ""
    result = autopilot(
        files=[str(path) for path in media],
        subject=subject,
        captions=caption_text,
        ai_config=ai_config,
        duration=duration,
        preset_name=preset,
        soundtrack=str(soundtrack) if soundtrack else None,
        voiceover=None,
        output=str(output),
        enable_tts=tts,
        voice=voice,
        write_subtitles=srt,
        generate_images=images,
        generate_clips=clips,
        scene_count=scenes,
        image_model=image_model,
        video_model=video_model,
        use_cache=cache,
        motion=motion,
        duck_music=duck,
        transition_seconds=transition,
    )
    if save_project:
        typer.echo(f"Projet enregistré: {store_save_project(result.project, save_project)}")
    if result.subtitles:
        typer.echo(f"Sous-titres écrits: {result.subtitles}")
    typer.echo(f"Vidéo générée: {result.render.output}")


@app.command(name="render-project")
def render_project(project_file: Path = typer.Argument(..., exists=True)) -> None:
    """Recharge un projet JSON et le rend à nouveau."""
    project = load_project(project_file)
    result = render(project)
    typer.echo(f"Vidéo générée: {result.output}")


@queue_app.command("add")
def queue_add(
    project_file: Path = typer.Argument(..., exists=True),
    queue: Path = typer.Option(DEFAULT_QUEUE, "--queue", help="Fichier de file JSON."),
) -> None:
    """Ajoute un projet JSON à la file de rendu."""
    job = JobQueue(queue).add(project_file)
    typer.echo(f"Ajouté à la file: {job.id} ({project_file})")


@queue_app.command("run")
def queue_run(
    queue: Path = typer.Option(DEFAULT_QUEUE, "--queue", help="Fichier de file JSON."),
) -> None:
    """Rend toutes les tâches en attente ou échouées."""
    processed = JobQueue(queue).run()
    if not processed:
        typer.echo("Aucune tâche à traiter.")
        return
    for job in processed:
        if job.status == JobStatus.DONE:
            typer.echo(f"✅ {job.id} → {job.output}")
        else:
            typer.echo(f"❌ {job.id} : {job.error}")


@queue_app.command("list")
def queue_list(
    queue: Path = typer.Option(DEFAULT_QUEUE, "--queue", help="Fichier de file JSON."),
) -> None:
    """Affiche l'état des tâches de la file."""
    jobs = JobQueue(queue).jobs
    if not jobs:
        typer.echo("File vide.")
        return
    for job in jobs:
        typer.echo(f"{job.id}  {job.status:<8}  {job.project_path}")
