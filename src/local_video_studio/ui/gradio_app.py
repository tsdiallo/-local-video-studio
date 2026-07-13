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
from local_video_studio.services.ai_settings import (
    FALLBACK_MODELS,
    list_models,
    ollama_install_guide,
    ollama_status,
    test_connection,
)
from local_video_studio.services.pipeline import autopilot
from local_video_studio.services.presets import DEFAULT_PRESETS
from local_video_studio.services.project_factory import create_project
from local_video_studio.services.project_store import save_project
from local_video_studio.services.script_generator import generate_storyboard
from local_video_studio.services.tts import DEFAULT_VOICE, TTSError, TTSNotAvailableError
from local_video_studio.services.video_gen import VideoGenError


def _config(provider_name: str, model: str, api_key: str, base_url: str) -> AIConfig:
    return AIConfig(
        provider=AIProvider(provider_name),
        model=model or "",
        api_key=api_key or None,
        base_url=base_url or None,
    )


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
        config = _config(provider_name, model, api_key, base_url)
        scene_count = max(1, len(files or []))
        captions = generate_storyboard(config, subject, scene_count, duration, preset_name)
        return captions, f"✅ Storyboard généré avec {config.provider.value} / {config.resolved_model}"
    except (ValueError, AIProviderError) as exc:
        return "", f"❌ {exc}"


def provider_defaults(provider_name: str) -> tuple[dict, dict, dict, str]:
    provider = AIProvider(provider_name)
    models = FALLBACK_MODELS[provider]
    default = DEFAULT_MODELS[provider]
    requires_key = provider not in {AIProvider.NONE, AIProvider.OLLAMA}
    base_urls = {
        AIProvider.NONE: "",
        AIProvider.MINIMAX: "",
        AIProvider.OPENAI: "",
        AIProvider.ANTHROPIC: "",
        AIProvider.OLLAMA: "http://localhost:11434",
    }
    hints = {
        AIProvider.NONE: "Mode manuel : aucune requête IA.",
        AIProvider.MINIMAX: "Colle ta clé MiniMax. La clé reste en mémoire pendant la session et n’est pas écrite sur disque.",
        AIProvider.OPENAI: "Utilise une clé API OpenAI. L’abonnement ChatGPT seul ne constitue pas une clé API.",
        AIProvider.ANTHROPIC: "Colle une clé API Anthropic pour utiliser Claude.",
        AIProvider.OLLAMA: "Aucune clé nécessaire. Ollama doit être installé et son serveur local actif.",
    }
    return (
        gr.update(choices=models, value=default, interactive=provider is not AIProvider.NONE),
        gr.update(
            label=f"Clé API {provider.value}",
            visible=requires_key,
            value="",
            placeholder="La clé n’est jamais enregistrée par l’application",
        ),
        gr.update(value=base_urls[provider]),
        hints[provider],
    )


def refresh_models(
    provider_name: str,
    model: str,
    api_key: str,
    base_url: str,
) -> tuple[dict, str]:
    try:
        config = _config(provider_name, model, api_key, base_url)
        models = list_models(config)
        selected = model if model in models else (models[0] if models else config.resolved_model)
        return gr.update(choices=models or FALLBACK_MODELS[config.provider], value=selected), (
            f"✅ {len(models)} modèle(s) détecté(s)." if models else "ℹ️ Liste de secours affichée."
        )
    except (ValueError, AIProviderError) as exc:
        provider = AIProvider(provider_name)
        return gr.update(choices=FALLBACK_MODELS[provider], value=DEFAULT_MODELS[provider]), f"❌ {exc}"


def check_provider_connection(
    provider_name: str,
    model: str,
    api_key: str,
    base_url: str,
) -> tuple[str, dict]:
    try:
        config = _config(provider_name, model, api_key, base_url)
        if config.provider is AIProvider.NONE:
            return "ℹ️ Mode sans IA : aucune connexion à tester.", gr.update()
        result = test_connection(config)
        icon = "✅" if result.ok else "❌"
        choices = result.models or FALLBACK_MODELS[config.provider]
        selected = model if model in choices else (choices[0] if choices else config.resolved_model)
        return f"{icon} {result.message}", gr.update(choices=choices, value=selected)
    except (ValueError, AIProviderError) as exc:
        return f"❌ {exc}", gr.update()


def check_ollama(base_url: str) -> tuple[str, dict, str]:
    result = ollama_status(base_url or None)
    icon = "✅" if result.ok else "❌"
    models = result.models or FALLBACK_MODELS[AIProvider.OLLAMA]
    selected = models[0] if models else DEFAULT_MODELS[AIProvider.OLLAMA]
    guide = "" if result.ok else ollama_install_guide()
    return f"{icon} {result.message}", gr.update(choices=models, value=selected), guide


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


def run_autopilot(
    files: list[str] | None,
    subject: str,
    captions: str,
    provider_name: str,
    model: str,
    api_key: str,
    base_url: str,
    duration: float,
    preset_name: str,
    soundtrack: str | None,
    voiceover: str | None,
    enable_tts: bool,
    voice: str,
    enable_srt: bool,
    enable_motion: bool,
    enable_duck: bool,
    enable_images: bool,
    enable_clips: bool,
    scene_count: float,
    use_cache: bool,
    transition: float,
) -> tuple[str | None, str, str]:
    try:
        config = _config(provider_name, model, api_key, base_url)
        output = Path("outputs") / "local-video.mp4"
        result = autopilot(
            files=files or [],
            subject=subject,
            captions=captions or "",
            ai_config=config,
            duration=duration,
            preset_name=preset_name,
            soundtrack=soundtrack,
            voiceover=voiceover,
            output=str(output),
            enable_tts=enable_tts,
            voice=voice or DEFAULT_VOICE,
            write_subtitles=enable_srt,
            motion=enable_motion,
            duck_music=enable_duck,
            generate_images=enable_images,
            generate_clips=enable_clips,
            scene_count=int(scene_count),
            use_cache=use_cache,
            transition_seconds=float(transition),
        )
        updated_captions = result.captions or captions or ""
        return (
            str(result.render.output),
            updated_captions,
            f"✅ Vidéo générée : {result.render.output}",
        )
    except (
        ValueError,
        AIProviderError,
        FFmpegNotFoundError,
        RenderError,
        TTSError,
        TTSNotAvailableError,
        VideoGenError,
    ) as exc:
        return None, captions or "", f"❌ {exc}"


def save_project_file(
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
        path = save_project(project, Path("outputs") / "project.json")
        return str(path), f"✅ Projet enregistré : {path}"
    except (ValueError, FFmpegNotFoundError, RenderError) as exc:
        return None, f"❌ {exc}"


def build_app() -> gr.Blocks:
    with gr.Blocks(title="Local Video Studio") as demo:
        gr.Markdown(
            "# Local Video Studio\n"
            "Génère un storyboard avec MiniMax, OpenAI, Claude ou Ollama, puis assemble "
            "tes médias localement avec FFmpeg. Les clés saisies ne sont pas enregistrées."
        )

        with gr.Tabs():
            with gr.Tab("🎬 Création vidéo"):
                with gr.Row():
                    with gr.Column(scale=2):
                        media = gr.File(
                            label="Images et vidéos, dans l’ordre des scènes",
                            file_count="multiple",
                            type="filepath",
                        )
                        subject = gr.Textbox(
                            label="Sujet, produit ou objectif de la vidéo",
                            lines=3,
                            placeholder="Ex. Pub dynamique pour une application de gestion de tâches",
                        )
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
                        with gr.Row():
                            enable_tts = gr.Checkbox(
                                value=False,
                                label="Voix off IA (TTS)",
                                info="Cale la durée de chaque scène sur sa narration.",
                            )
                            voice = gr.Textbox(
                                value=DEFAULT_VOICE,
                                label="Voix edge-tts",
                                placeholder="Ex. fr-FR-DeniseNeural, fr-FR-HenriNeural",
                            )
                        enable_srt = gr.Checkbox(
                            value=False,
                            label="Sous-titres .srt",
                            info="Écrit un fichier de sous-titres à côté de la vidéo.",
                        )
                        with gr.Row():
                            enable_motion = gr.Checkbox(
                                value=False,
                                label="Zoom Ken Burns",
                                info="Zoom progressif automatique par scène (expérimental).",
                            )
                            enable_duck = gr.Checkbox(
                                value=False,
                                label="Ducking musique",
                                info="Baisse la musique quand la voix parle (expérimental).",
                            )
                        with gr.Row():
                            enable_images = gr.Checkbox(
                                value=False,
                                label="Générer les images (IA)",
                                info="Sans média : crée une image par scène (OpenAI).",
                            )
                            enable_clips = gr.Checkbox(
                                value=False,
                                label="Générer des clips vidéo (IA)",
                                info="Sans média : un clip par scène (MiniMax, expérimental).",
                            )
                            scene_count = gr.Slider(
                                1, 12, value=3, step=1, label="Scènes si génération IA"
                            )
                        use_cache = gr.Checkbox(
                            value=True,
                            label="Réutiliser le cache IA",
                            info="Évite de régénérer storyboard et images identiques.",
                        )
                        transition = gr.Slider(
                            0.0, 2.0, value=0.0, step=0.1,
                            label="Fondu au noir par scène (s) — 0 = désactivé",
                        )
                        with gr.Row():
                            autopilot_button = gr.Button(
                                "🚀 Tout générer (storyboard + voix + vidéo)", variant="primary"
                            )
                            generate = gr.Button("Générer la vidéo")
                        with gr.Row():
                            save_button = gr.Button("💾 Enregistrer le projet (JSON)")
                    with gr.Column(scale=1):
                        preview = gr.Video(label="Résultat")
                        status = gr.Markdown()
                        project_file = gr.File(label="Projet enregistré", visible=True)

            with gr.Tab("⚙️ Configuration IA"):
                gr.Markdown(
                    "## Fournisseur et clé API\n"
                    "La clé reste uniquement dans la session Gradio. Elle n’est ni sauvegardée dans Git, "
                    "ni écrite dans un fichier par l’application."
                )
                with gr.Row():
                    provider = gr.Dropdown(
                        choices=[item.value for item in AIProvider],
                        value=AIProvider.OLLAMA.value,
                        label="Fournisseur IA",
                    )
                    model = gr.Dropdown(
                        choices=FALLBACK_MODELS[AIProvider.OLLAMA],
                        value=DEFAULT_MODELS[AIProvider.OLLAMA],
                        allow_custom_value=True,
                        label="Modèle",
                    )
                api_key = gr.Textbox(
                    label="Clé API",
                    type="password",
                    visible=False,
                    placeholder="La clé n’est jamais enregistrée",
                )
                base_url = gr.Textbox(
                    label="URL API personnalisée — facultatif",
                    value="http://localhost:11434",
                    placeholder="Ex. http://localhost:11434 pour Ollama",
                )
                provider_hint = gr.Markdown(
                    "Aucune clé nécessaire. Ollama doit être installé et son serveur local actif."
                )
                with gr.Row():
                    load_models = gr.Button("Charger les modèles disponibles")
                    test_api = gr.Button("Tester la connexion", variant="primary")
                connection_status = gr.Markdown()

                gr.Markdown("---\n## Ollama local")
                with gr.Row():
                    check_ollama_button = gr.Button("Vérifier Ollama")
                    ollama_status_box = gr.Markdown()
                ollama_guide = gr.Markdown()

        provider.change(
            provider_defaults,
            inputs=[provider],
            outputs=[model, api_key, base_url, provider_hint],
        )
        load_models.click(
            refresh_models,
            inputs=[provider, model, api_key, base_url],
            outputs=[model, connection_status],
        )
        test_api.click(
            check_provider_connection,
            inputs=[provider, model, api_key, base_url],
            outputs=[connection_status, model],
        )
        check_ollama_button.click(
            check_ollama,
            inputs=[base_url],
            outputs=[ollama_status_box, model, ollama_guide],
        )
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
        autopilot_button.click(
            run_autopilot,
            inputs=[
                media,
                subject,
                captions,
                provider,
                model,
                api_key,
                base_url,
                duration,
                preset,
                soundtrack,
                voiceover,
                enable_tts,
                voice,
                enable_srt,
                enable_motion,
                enable_duck,
                enable_images,
                enable_clips,
                scene_count,
                use_cache,
                transition,
            ],
            outputs=[preview, captions, status],
        )
        save_button.click(
            save_project_file,
            inputs=[media, captions, duration, preset, soundtrack, voiceover],
            outputs=[project_file, status],
        )
    return demo
