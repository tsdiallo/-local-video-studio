from local_video_studio.services.ai_providers import AIConfig, AIProvider
from local_video_studio.services.ai_settings import FALLBACK_MODELS, ollama_install_guide


def test_fallback_models_exist_for_supported_providers() -> None:
    for provider in (AIProvider.MINIMAX, AIProvider.OPENAI, AIProvider.ANTHROPIC, AIProvider.OLLAMA):
        assert FALLBACK_MODELS[provider]


def test_default_config_resolves_model() -> None:
    config = AIConfig(provider=AIProvider.OLLAMA)
    assert config.resolved_model


def test_ollama_install_guide_contains_commands() -> None:
    guide = ollama_install_guide()
    assert "ollama pull llama3.2" in guide
    assert "ollama run llama3.2" in guide
