# Local Video Studio

Application Python locale pour assembler des vidéos courtes à partir d’images et de clips, ajouter des textes, une voix off et une musique, puis exporter un MP4 H.264 avec FFmpeg.

## Objectif

Ce projet reprend l’idée générale d’un pipeline publicitaire automatisé, mais la transforme en application Python autonome et multiplateforme. Il ne dépend pas de Codex et n’exige aucune API cloud pour le MVP.

## Fonctionnalités MVP

- Interface locale Gradio.
- Import de plusieurs images ou clips.
- Formats TikTok/Reels 9:16, YouTube 16:9 et carré 1:1.
- Durée configurable par scène.
- Une légende par scène.
- Voix off et musique facultatives.
- Mixage audio automatique.
- Export MP4 H.264/AAC compatible réseaux sociaux.
- CLI pour automatiser les rendus.

## Prérequis

- Python 3.11 ou supérieur.
- FFmpeg accessible dans le `PATH`.

### macOS

```bash
brew install python ffmpeg
```

### Windows

```powershell
winget install Python.Python.3.12
winget install Gyan.FFmpeg
```

## Installation

```bash
git clone https://github.com/tsdiallo/-local-video-studio.git
cd -local-video-studio
python -m venv .venv
```

macOS/Linux :

```bash
source .venv/bin/activate
```

Windows PowerShell :

```powershell
.venv\Scripts\Activate.ps1
```

Puis :

```bash
pip install -e ".[dev]"
local-video-studio ui
```

Ouvre ensuite `http://127.0.0.1:7860`.

## Utilisation CLI

```bash
local-video-studio make image1.jpg image2.jpg \
  --preset "Reels / TikTok 9:16" \
  --duration 4 \
  --captions captions.txt \
  --soundtrack musique.mp3 \
  --output outputs/demo.mp4
```

## Tests

```bash
pytest
ruff check .
```

## Roadmap

- Transitions configurables et animations Ken Burns.
- Génération automatique de voix avec Piper ou Edge TTS.
- Transcription et sous-titrage avec Whisper.
- Génération de scripts avec Ollama.
- Connecteur ComfyUI pour générer des visuels.
- File de rendu, historique des projets et reprise après erreur.
- Packaging Windows `.exe` et macOS `.app`.

## Licence

MIT. Les médias, polices, modèles et musiques utilisés dans les projets restent soumis à leurs licences respectives.
