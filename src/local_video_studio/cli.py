from __future__ import annotations

from pathlib import Path

import typer

from local_video_studio.render.ffmpeg import render
from local_video_studio.services.project_factory import create_project
from local_video_studio.services.presets import DEFAULT_PRESETS

app = typer.Typer(no_args_is_help=True)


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
    )
    result = render(project)
    typer.echo(f"Vidéo générée: {result.output}")
