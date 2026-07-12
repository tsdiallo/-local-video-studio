from __future__ import annotations

from pathlib import Path

import gradio as gr

from local_video_studio.render.ffmpeg import FFmpegNotFoundError, RenderError, render
from local_video_studio.services.presets import DEFAULT_PRESETS
from local_video_studio.services.project_factory import create_project


def generate_video(
    files: list[str] | None,
    captions: str,
    duration: float,
    preset_name: str,
    soundtrack: str | None,
    voiceover: str | None,
) -> tuple[str | None, str]:
    try:
        output = Path("outputs") / "local-video.mp4"
        project = create_project(
            files=files or [],
            captions=captions,
            duration=duration,
            preset_name=preset_name,
            soundtrack=soundtrack,
            voiceover=voiceover,
            output=str(output),
        )
        result = render(project)
        return str(result.output), f"✅ Vidéo générée : {result.output}"
    except (ValueError, FFmpegNotFoundError, RenderError) as exc:
        return None, f"❌ {exc}"


def build_app() -> gr.Blocks:
    with gr.Blocks(title="Local Video Studio") as demo:
        gr.Markdown(
            "# Local Video Studio\n"
            "Génère localement une vidéo MP4 à partir d’images ou de clips. "
            "Aucune API n’est nécessaire."
        )
        with gr.Row():
            with gr.Column(scale=2):
                media = gr.File(
                    label="Images et vidéos, dans l’ordre des scènes",
                    file_count="multiple",
                    type="filepath",
                )
                captions = gr.Textbox(
                    label="Sous-titres — une ligne par scène",
                    lines=6,
                    placeholder="Découvre le produit\nSimple, rapide et local\nExporte en MP4",
                )
                with gr.Row():
                    duration = gr.Slider(1, 15, value=4, step=0.5, label="Durée par scène")
                    preset = gr.Dropdown(
                        choices=list(DEFAULT_PRESETS),
                        value="Reels / TikTok 9:16",
                        label="Format",
                    )
                soundtrack = gr.Audio(label="Musique facultative", type="filepath")
                voiceover = gr.Audio(label="Voix off facultative", type="filepath")
                generate = gr.Button("Générer la vidéo", variant="primary")
            with gr.Column(scale=1):
                preview = gr.Video(label="Résultat")
                status = gr.Markdown()

        generate.click(
            generate_video,
            inputs=[media, captions, duration, preset, soundtrack, voiceover],
            outputs=[preview, status],
        )
    return demo
