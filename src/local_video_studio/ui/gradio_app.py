from __future__ import annotations

from pathlib import Path

import gradio as gr

from local_video_studio.render.ffmpeg import FFmpegNotFoundError, RenderError, render
from local_video_studio.services.ai_providers import (
    AIConfig,
    AIProvider,
    AIProviderError,
    DEFAULT_MODELS,
)
from local_video_studio.services.presets import DEFAULT_PRESETS
from local_video_studio.services.project_factory import create_project
from local_video_studio.services.script_generator import generate_storyboard


def generate_ai_script(
    files: list[str] | None,
    subject: str,
    provider_name: str,
    model: str,
    api_key: str,
    base_url: str,
    duration: float,
    preset_name: str,
) -> tuple[str, str]:
    try:
        provider = AIProvider(provider_name)
        config = AIConfig(
            provider=provider,
            model=model,
            api_key=api_key or None,
            base_url=base_url or None,
        )
        scene_count = max(1, len(files or []))
        captions = generate_storyboard(config, subject, scene_count, duration, preset_name)
        return captions, f"✅ Storyboard généré avec {provider.value} / {config.resolved_model}"
    except (ValueError, AIProviderError) as exc:
        return "", f"❌ {exc}"


def model_for_provider(provider_name: str) -> tuple[str, str]:
    provider = AIProvider(provider_name)
    model = DEFAULT_MODELS[provider]
    hint = {
        AIProvider.NONE: "Mode manuel : aucune requête IA.",
        AIProvider.MINIMAX: "Clé MINIMAX_API_KEY ou saisie temporaire ci-dessous.",
        AIProvider.OPENAI: "Clé OPENAI_API_KEY. L’abonnement ChatGPT n’inclut pas automatiquement l’API.",
        AIProvider.ANTHROPIC: "Clé ANTHROPIC_API_KEY.",
        AIProvider.OLLAMA: "Aucune clé. Lance Ollama localement et télécharge le modèle choisi.",
    }[provider]
    return model, hint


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
            "Génère un storyboard avec MiniMax, OpenAI, Claude ou Ollama, puis assemble "
            "tes images et clips localement avec FFmpeg. Les clés saisies ne sont pas enregistrées."
        )

        with gr.Row():
            with gr.Column(scale=2):
                media = gr.File(
                    label="Images et vidéos, dans l’ordre des scènes",
                    file_count="multiple",
                    type="filepath",
                )

                with gr.Accordion("Assistant IA pour le storyboard", open=True):
                    subject = gr.Textbox(
                        label="Sujet, produit ou objectif de la vidéo",
                        lines=3,
                        placeholder="Ex. Pub dynamique de 20 secondes pour une application de gestion de tâches",
                    )
                    with gr.Row():
                        provider = gr.Dropdown(
                            choices=[item.value for item in AIProvider],
                            value=AIProvider.OLLAMA.value,
                            label="Fournisseur IA",
                        )
                        model = gr.Textbox(value=DEFAULT_MODELS[AIProvider.OLLAMA], label="Modèle")
                    api_key = gr.Textbox(
                        label="Clé API facultative pour Ollama",
                        type="password",
                        placeholder="MiniMax, OpenAI ou Anthropic — jamais enregistrée",
                    )
                    base_url = gr.Textbox(
                        label="URL API personnalisée — facultatif",
                        placeholder="Ollama : http://localhost:11434",
                    )
                    provider_hint = gr.Markdown("Aucune clé. Lance Ollama localement et télécharge le modèle choisi.")
                    ai_generate = gr.Button("Générer le storyboard avec l’IA")

                captions = gr.Textbox(
                    label="Textes — une ligne par scène",
                    lines=8,
                    placeholder="Découvre le produit\nSimple, rapide et local\nPasse à l'action",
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

        provider.change(model_for_provider, inputs=[provider], outputs=[model, provider_hint])
        ai_generate.click(
            generate_ai_script,
            inputs=[media, subject, provider, model, api_key, base_url, duration, preset],
            outputs=[captions, status],
        )
        generate.click(
            generate_video,
            inputs=[media, captions, duration, preset, soundtrack, voiceover],
            outputs=[preview, status],
        )
    return demo
