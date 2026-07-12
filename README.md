# Local Video Studio

Application Python **locale-first** pour transformer des images, des clips, du texte, une voix off et une musique en vidéos MP4 prêtes pour TikTok, Instagram Reels, YouTube et les formats carrés.

Le rendu repose sur **FFmpeg**. L’interface tourne localement avec **Gradio** : les médias restent sur la machine, sauf si l’option de partage Gradio est explicitement activée.

> Statut : **MVP fonctionnel — v0.1.0**

## Fonctionnalités

- Interface web locale accessible depuis le navigateur.
- Utilisation en ligne de commande pour automatiser les rendus.
- Import de plusieurs images et clips vidéo.
- Création automatique d’une scène par média.
- Durée configurable pour chaque scène créée.
- Ajout de textes ou légendes depuis un fichier UTF-8.
- Ajout d’une voix off existante.
- Ajout d’une musique de fond.
- Export MP4 en H.264/AAC avec FFmpeg.
- Recadrage automatique vers plusieurs formats sociaux.
- Validation des paramètres avec Pydantic.
- Architecture Python modulaire et testable.

## Formats disponibles

| Preset | Résolution | Usage |
|---|---:|---|
| `Reels / TikTok 9:16` | 1080 × 1920 | TikTok, Instagram Reels, YouTube Shorts |
| `YouTube 16:9` | 1920 × 1080 | YouTube, présentations, écrans classiques |
| `Carré 1:1` | 1080 × 1080 | Publications Instagram, LinkedIn et publicités carrées |

## Prérequis

- Python **3.11 ou supérieur**
- FFmpeg disponible dans le `PATH`
- Git, uniquement pour cloner le projet

### Vérifier les prérequis

```bash
python --version
ffmpeg -version
```

## Installation rapide

### 1. Cloner le dépôt

> Le dépôt porte actuellement un tiret au début de son nom.

```bash
git clone https://github.com/tsdiallo/-local-video-studio.git
cd -- -local-video-studio
```

Sous PowerShell :

```powershell
git clone https://github.com/tsdiallo/-local-video-studio.git
Set-Location ./-local-video-studio
```

### 2. Créer l’environnement virtuel

#### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
```

#### Windows PowerShell

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Installer FFmpeg

#### macOS avec Homebrew

```bash
brew install ffmpeg
```

#### Windows avec WinGet

```powershell
winget install --id Gyan.FFmpeg -e
```

Fermer puis rouvrir le terminal si `ffmpeg -version` n’est pas reconnu immédiatement.

#### Ubuntu / Debian

```bash
sudo apt update
sudo apt install ffmpeg
```

### 4. Installer l’application

```bash
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

Installation minimale, sans les outils de développement :

```bash
pip install -e .
```

## Lancer l’interface graphique

```bash
local-video-studio ui
```

Ouvrir ensuite :

```text
http://127.0.0.1:7860
```

### Options réseau

Changer le port :

```bash
local-video-studio ui --port 8080
```

Rendre l’interface accessible sur le réseau local :

```bash
local-video-studio ui --host 0.0.0.0
```

Créer un lien public temporaire Gradio :

```bash
local-video-studio ui --share
```

> `--share` expose temporairement l’interface via un service tiers. Ne l’utilisez pas avec des médias sensibles.

## Générer une vidéo depuis le terminal

La commande `make` accepte une ou plusieurs images ou vidéos comme arguments.

```bash
local-video-studio make \
  assets/intro.jpg \
  assets/demo.mp4 \
  assets/outro.png \
  --preset "Reels / TikTok 9:16" \
  --duration 4 \
  --output outputs/demo.mp4
```

### Avec légendes, musique et voix off

```bash
local-video-studio make \
  assets/scene-01.jpg \
  assets/scene-02.jpg \
  assets/scene-03.mp4 \
  --captions assets/captions.txt \
  --soundtrack assets/music.mp3 \
  --voiceover assets/voice.wav \
  --preset "YouTube 16:9" \
  --duration 5 \
  --output outputs/presentation.mp4
```

### Paramètres de la commande `make`

| Paramètre | Description | Valeur par défaut |
|---|---|---|
| `media` | Liste obligatoire d’images ou vidéos | — |
| `--output`, `-o` | Chemin du MP4 généré | `outputs/video.mp4` |
| `--preset` | Format de sortie | `Reels / TikTok 9:16` |
| `--duration` | Durée d’une scène en secondes | `4.0` |
| `--captions` | Fichier texte UTF-8 contenant les légendes | aucune |
| `--soundtrack` | Musique de fond | aucune |
| `--voiceover` | Fichier audio de voix off | aucune |

Afficher l’aide complète :

```bash
local-video-studio --help
local-video-studio make --help
local-video-studio ui --help
```

## Fichier de légendes

Créer un fichier texte UTF-8, par exemple `assets/captions.txt` :

```text
Présentez votre idée en quelques secondes.
Montrez le produit ou le résultat principal.
Terminez avec un appel à l’action clair.
```

Chaque ligne non vide est associée à une scène dans l’ordre des médias fournis.

## Médias recommandés

### Images

Formats courants acceptés par FFmpeg et Pillow :

```text
.jpg  .jpeg  .png  .webp
```

### Vidéos

```text
.mp4  .mov  .mkv  .webm
```

### Audio

```text
.wav  .mp3  .m4a  .aac  .flac
```

Pour un résultat prévisible :

- utilisez des images suffisamment grandes ;
- préférez une voix off WAV ou MP3 propre ;
- évitez une musique déjà fortement compressée ;
- vérifiez les licences des médias utilisés ;
- conservez les chemins sans caractères exotiques si votre version de FFmpeg est ancienne.

## Architecture

```text
-local-video-studio/
├── pyproject.toml
├── README.md
├── LICENSE
├── presets/
│   ├── youtube.json
│   ├── reels.json
│   └── square.json
├── src/
│   └── local_video_studio/
│       ├── cli.py
│       ├── domain/
│       │   └── models.py
│       ├── render/
│       │   └── ffmpeg.py
│       ├── services/
│       │   ├── presets.py
│       │   └── project_factory.py
│       └── ui/
│           └── gradio_app.py
├── tests/
├── assets/
└── outputs/
```

### Responsabilités principales

- `domain/models.py` : modèles Pydantic du projet, des scènes et des presets.
- `services/project_factory.py` : transformation des entrées utilisateur en projet vidéo validé.
- `services/presets.py` : formats de sortie disponibles.
- `render/ffmpeg.py` : génération des scènes, concaténation, audio et export final.
- `ui/gradio_app.py` : interface web locale.
- `cli.py` : commandes `ui` et `make`.

## Fonctionnement du pipeline

```text
Médias utilisateur
       │
       ▼
Validation Pydantic
       │
       ▼
Création des scènes
       │
       ▼
Normalisation résolution / ratio
       │
       ▼
Ajout des textes
       │
       ▼
Concaténation des scènes
       │
       ▼
Mixage voix off / musique
       │
       ▼
Export H.264 + AAC
```

## Développement

Installer les dépendances de développement :

```bash
pip install -e ".[dev]"
```

### Tests

```bash
pytest
```

### Lint

```bash
ruff check .
```

### Formatage

```bash
ruff format .
```

### Vérification manuelle rapide

```bash
local-video-studio --help
local-video-studio ui --help
local-video-studio make --help
```

## Dépannage

### `FFmpeg introuvable`

Vérifier :

```bash
ffmpeg -version
```

Si la commande échoue, installer FFmpeg puis redémarrer le terminal.

### La commande `local-video-studio` n’existe pas

Réactiver l’environnement virtuel puis réinstaller le projet :

```bash
pip install -e .
```

Alternative directe :

```bash
python -m local_video_studio.cli --help
```

### Port Gradio déjà utilisé

```bash
local-video-studio ui --port 7861
```

### Rendu lent

Le MVP privilégie la compatibilité CPU. Les vidéos longues, les médias 4K et les nombreux clips sont coûteux.

Pour accélérer :

- réduire la résolution des sources ;
- utiliser des clips courts ;
- éviter les médias 4K pour une sortie 1080p ;
- stocker le projet sur un SSD ;
- fermer les applications gourmandes pendant le rendu.

### Texte mal affiché

Le rendu dépend des polices disponibles sur le système. Installer une police Unicode compatible et relancer l’application.

## Limites actuelles

Cette version est un **assembleur et moteur de rendu automatisé**, pas encore un générateur text-to-video complet.

Le MVP ne fournit pas encore :

- génération automatique du script par LLM ;
- génération locale d’images ;
- génération text-to-video ;
- transcription Whisper ;
- génération automatique de sous-titres synchronisés ;
- synthèse vocale directement depuis l’interface ;
- timeline visuelle avancée ;
- accélération matérielle sélectionnable depuis l’interface ;
- système de projets persistants.

## Roadmap

### v0.2 — Audio et sous-titres

- intégration d’Edge TTS ou Piper ;
- transcription avec Whisper ;
- génération de fichiers SRT ;
- contrôle du volume musique/voix ;
- fondu audio d’entrée et de sortie.

### v0.3 — Assistant de création local

- intégration Ollama ;
- génération de script et découpage en scènes ;
- suggestions de titres et appels à l’action ;
- modèles de vidéos produit, tutoriel et présentation.

### v0.4 — Images et animation

- connecteur ComfyUI ;
- génération d’images locale ;
- effets Ken Burns ;
- transitions configurables ;
- overlays, logos et couleurs de marque.

### v0.5 — Production

- file de rendu ;
- sauvegarde et reprise des projets ;
- profils d’encodage CPU, NVIDIA, Apple VideoToolbox et Intel Quick Sync ;
- packaging Windows et macOS ;
- tests d’intégration FFmpeg en CI.

## Confidentialité

- Les fichiers sont traités localement par défaut.
- Aucun média n’est envoyé à une API externe par le moteur de rendu.
- Ne versionnez pas vos médias privés, voix ou rendus sensibles.
- Le dossier `outputs/` doit rester ignoré par Git.
- N’ajoutez jamais de clé API directement dans le code ou dans le dépôt.

## Origine du projet

Le projet reprend l’idée générale d’un pipeline de création vidéo automatisé inspiré de `Jane-xiaoer/paper-collage-ad-codex`, mais adopte une architecture Python autonome orientée application locale Windows/macOS.

Le code de ce dépôt doit rester indépendant des modèles, médias, voix, polices et services tiers utilisés par l’utilisateur. Chaque ressource tierce conserve sa propre licence.

## Contribution

Les contributions sont bienvenues :

1. créer une branche depuis `main` ;
2. ajouter ou modifier les tests ;
3. exécuter `pytest` et `ruff check .` ;
4. ouvrir une pull request avec une description claire du changement.

Exemple :

```bash
git checkout -b feature/whisper-subtitles
pytest
ruff check .
git add .
git commit -m "Ajoute la génération de sous-titres Whisper"
git push -u origin feature/whisper-subtitles
```

## Licence

Distribué sous licence **MIT**. Voir le fichier [`LICENSE`](LICENSE).

---

Développé par **Thierno Sadou Diallo**.