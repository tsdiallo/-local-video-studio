# Local Video Studio

Application Python locale pour créer des vidéos MP4 à partir d’images, de clips, de textes, d’une voix off et d’une musique.

La version `0.2.0` ajoute un assistant IA multi-provider pour générer automatiquement le script et le storyboard :

- **MiniMax**
- **OpenAI / ChatGPT API**
- **Anthropic / Claude API**
- **Ollama en local**, notamment avec Llama 3
- mode manuel sans IA

> Important : l’IA génère les textes du storyboard, et peut aussi générer les
> images (OpenAI) ou des clips vidéo (MiniMax/Hailuo, expérimental) par scène. Le
> rendu final reste assemblé par FFmpeg.

## Fonctionnalités

- Interface web locale avec Gradio.
- Import de plusieurs images et clips vidéo.
- Génération IA d’une légende par scène.
- Modification manuelle du storyboard avant le rendu.
- Formats TikTok/Reels, YouTube et carré.
- Durée configurable par scène.
- Musique de fond facultative.
- Voix off facultative, ou **voix off IA automatique (TTS edge-tts)**.
- **Durée par scène calée automatiquement sur la narration** quand le TTS est actif.
- **Mode « Tout générer »** : storyboard, voix off et rendu en une seule action.
- **Sauvegarde/chargement de projet en JSON** pour rejouer un rendu.
- **Sous-titres `.srt`** générés automatiquement à partir du storyboard.
- Chargement automatique du fichier `.env`.
- Nouvelles tentatives automatiques (backoff) sur les erreurs réseau des fournisseurs.
- **Zoom Ken Burns**, **ducking musique/voix** et **fondus au noir** par scène (optionnels).
- **Génération d'images par scène** (texte → vidéo sans média, via OpenAI).
- **Génération de clips vidéo par scène** (MiniMax/Hailuo, expérimental).
- **Cache des résultats IA** (storyboard, images, clips) pour des reruns rapides.
- **File de rendu locale** (batch) avec reprise des tâches échouées.
- Export MP4 H.264/AAC avec FFmpeg.
- CLI pour automatiser les rendus.
- Clés API facultatives et jamais écrites dans le dépôt.

## Fournisseurs IA

| Fournisseur | Clé requise | Modèle proposé par défaut | Usage |
|---|---|---|---|
| MiniMax | `MINIMAX_API_KEY` | `MiniMax-M3` | Script et storyboard cloud |
| OpenAI | `OPENAI_API_KEY` | `gpt-4.1-mini` | Script et storyboard cloud |
| Anthropic | `ANTHROPIC_API_KEY` | `claude-sonnet-4-5` | Script et storyboard cloud |
| Ollama | Non | `llama3.2` | Script local, hors ligne après téléchargement |
| Sans IA | Non | — | Saisie manuelle |

Les modèles sont configurables dans l’interface. Les noms disponibles dépendent de ton compte fournisseur et peuvent évoluer.

### Abonnement ChatGPT et API OpenAI

Un abonnement ChatGPT mensuel ne donne pas automatiquement des crédits API OpenAI. L’application utilise une clé issue de la plateforme API OpenAI et la consommation API est facturée séparément.

## Prérequis

- Python 3.11 ou supérieur
- FFmpeg disponible dans le `PATH`
- Git pour cloner le dépôt
- Ollama uniquement pour le mode local

## Installation

```bash
git clone https://github.com/tsdiallo/-local-video-studio.git
cd -- -local-video-studio
python -m venv .venv
```

Le `--` dans la commande `cd` évite que le nom du dossier commençant par `-` soit interprété comme une option. Renommer le dépôt sans tiret initial simplifierait les commandes.

### macOS ou Linux

```bash
source .venv/bin/activate
pip install -e ".[dev]"
```

Installation FFmpeg sur macOS :

```bash
brew install ffmpeg
```

Sur Ubuntu/Debian :

```bash
sudo apt update
sudo apt install ffmpeg
```

### Windows PowerShell

```powershell
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
winget install Gyan.FFmpeg
```

## Lancer l’application

```bash
local-video-studio ui
```

Puis ouvrir :

```text
http://127.0.0.1:7860
```

Paramètres facultatifs :

```bash
local-video-studio ui --host 0.0.0.0 --port 7860
```

N’utilise `--share` que si tu acceptes d’exposer temporairement l’interface via Gradio.

## Utiliser Ollama et Llama 3 en local

Installer Ollama depuis le site officiel, puis télécharger un modèle :

```bash
ollama pull llama3.2
```

Vérifier qu’Ollama fonctionne :

```bash
ollama run llama3.2
```

L’application utilise par défaut :

```text
http://localhost:11434/api/chat
```

Dans l’interface :

1. choisir `Ollama local` ;
2. conserver `llama3.2` ou saisir un autre modèle installé ;
3. ne pas renseigner de clé API ;
4. saisir le sujet de la vidéo ;
5. cliquer sur **Générer le storyboard avec l’IA**.

## Configurer les clés API

Deux méthodes sont disponibles.

### Saisie temporaire dans l’interface

La clé est utilisée uniquement pour la requête courante et n’est pas enregistrée par l’application.

### Variables d’environnement

Copier le modèle :

```bash
cp .env.example .env
```

Variables supportées :

```dotenv
MINIMAX_API_KEY=
OPENAI_API_KEY=
ANTHROPIC_API_KEY=
OLLAMA_BASE_URL=http://localhost:11434
```

### Police des légendes

Les légendes sont incrustées avec `drawtext`. L'application détecte automatiquement
une police système courante (DejaVu, Liberation, Arial, Helvetica…). Si aucune n'est
trouvée, ou pour imposer une police précise, définis :

```bash
export LOCAL_VIDEO_STUDIO_FONT="/chemin/vers/police.ttf"
```

Le fichier `.env` ne doit jamais être committé. L’application charge automatiquement le fichier `.env` du répertoire courant au démarrage (CLI et `app.py`) via `python-dotenv` : les variables déjà présentes dans l’environnement ont la priorité et ne sont pas écrasées.

macOS/Linux :

```bash
export MINIMAX_API_KEY="ta-cle"
local-video-studio ui
```

Windows PowerShell :

```powershell
$env:MINIMAX_API_KEY="ta-cle"
local-video-studio ui
```

## Workflow dans l’interface

1. importer les images ou clips dans l’ordre des scènes ;
2. saisir le sujet, le produit ou l’objectif ;
3. choisir MiniMax, OpenAI, Claude ou Ollama ;
4. choisir le modèle et renseigner la clé si nécessaire ;
5. générer le storyboard ;
6. relire et modifier les textes ;
7. choisir le format et la durée par scène ;
8. ajouter éventuellement musique et voix off ;
9. générer le MP4 final.

Le nombre de lignes générées correspond au nombre de médias importés. Sans média, l’assistant génère une scène, mais le rendu vidéo nécessitera au moins un média.

## Voix off automatique et pilote « Tout générer »

Quand la voix off IA (TTS) est activée, l'application synthétise une narration
par scène avec [edge-tts](https://github.com/rany2/edge-tts), assemble la piste
voix off et **cale la durée de chaque scène sur sa narration**. La durée manuelle
sert alors de repli pour les scènes sans texte.

Installer l'extra TTS :

```bash
pip install -e ".[tts]"
```

Dans l'interface, onglet **Création vidéo** :

1. importer les médias et saisir le sujet ;
2. cocher **Voix off IA (TTS)** et choisir une voix (ex. `fr-FR-DeniseNeural`) ;
3. cliquer sur **🚀 Tout générer** — le storyboard, la voix off et la vidéo sont
   produits en une seule action.

> edge-tts utilise le service de synthèse en ligne de Microsoft Edge : une
> connexion réseau est nécessaire, mais aucune clé API.

En CLI, la commande `auto` enchaîne tout le pipeline :

```bash
local-video-studio auto image1.jpg image2.jpg image3.jpg \
  --subject "Pub pour une app de tâches" \
  --provider "Ollama local" \
  --tts --voice fr-FR-DeniseNeural \
  --srt \
  --output outputs/demo.mp4
```

L'option `--srt` (aussi disponible sur `make`) écrit un fichier de sous-titres
`.srt` à côté de la vidéo, calé sur la durée de chaque scène.

## Générer les images (texte → vidéo)

Sans média fourni, l'application peut **générer une image par scène** à partir du
storyboard, via l'API OpenAI Images (une clé `OPENAI_API_KEY` est requise). La
taille des images s'adapte à l'orientation du format choisi.

```bash
local-video-studio auto \
  --subject "Voyage minimaliste au Japon" \
  --provider "OpenAI / ChatGPT" \
  --images --scenes 4 \
  --tts --srt \
  --output outputs/japon.mp4
```

Dans l'interface, coche **Générer les images (IA)** et règle le nombre de scènes,
sans importer de média, puis clique sur **🚀 Tout générer**.

> La génération d'images utilise un fournisseur cloud (OpenAI) et consomme des
> crédits API. Le modèle par défaut est `gpt-image-1` (`--image-model` pour en
> changer).

### Clips vidéo générés (expérimental)

À la place des images, l'app peut générer un **clip vidéo par scène** via
MiniMax/Hailuo (option `--clips`, ou case **Générer des clips vidéo (IA)**) :

```bash
local-video-studio auto \
  --subject "Vagues au coucher du soleil" \
  --provider "MiniMax" \
  --clips --scenes 3 \
  --output outputs/vagues.mp4
```

> ⚠️ **Expérimental et non vérifié.** Le contrat d'API vidéo MiniMax/Hailuo
> (endpoints, statuts, récupération du fichier) est implémenté « best-effort » et
> doit être validé avec une vraie clé. La génération est asynchrone (soumission,
> attente, téléchargement) et peut prendre plusieurs minutes par scène. Le modèle
> par défaut est `MiniMax-Hailuo-02` (`--video-model` pour en changer).

## File de rendu locale (batch)

Pour produire plusieurs vidéos sans surveillance, enregistre chaque projet en
JSON (`--save-project`), ajoute-les à une file, puis lance le traitement :

```bash
local-video-studio queue add outputs/projet-1.json
local-video-studio queue add outputs/projet-2.json
local-video-studio queue run
local-video-studio queue list
```

La file est persistée (`outputs/queue.json`). `queue run` traite les tâches en
attente **et reprend les tâches échouées** ; une tâche interrompue en cours est
automatiquement remise en attente au prochain lancement. Un échec de rendu
n'interrompt pas la file : les tâches suivantes sont quand même traitées.

## Cache des résultats IA

Les appels coûteux (storyboard, images) sont mis en cache dans `outputs/.cache`,
avec une clé dérivée des entrées (fournisseur, modèle, sujet, taille…). Relancer
un rendu après avoir seulement changé la musique ou le format ne régénère pas le
storyboard ni les images identiques, et évite de reconsommer des crédits API.

Désactiver le cache avec `--no-cache` (CLI) ou en décochant **Réutiliser le cache
IA** dans l'interface.

## Effets automatiques (expérimental)

Trois effets automatisent la mise en valeur sans montage manuel. Ils sont
**désactivés par défaut** :

- `--motion` : **zoom Ken Burns** progressif par scène (utilise le champ
  `Scene.zoom`, `1.08` par défaut) ;
- `--duck` : **ducking** de la musique, qui baisse automatiquement sous la voix
  (compression side-chain) au lieu d'un volume fixe ;
- `--transition 0.5` : **fondu au noir** en entrée/sortie de chaque scène (durée
  en secondes, bornée à la moitié de la scène). Ce fondu par scène ne décale pas
  l'audio, contrairement à un vrai fondu enchaîné entre scènes (non implémenté).

```bash
local-video-studio auto media/*.jpg --subject "Démo" --tts --motion --duck \
  --transition 0.5 --soundtrack musique.mp3 --output outputs/demo.mp4
```

Dans l'interface, coche **Zoom Ken Burns** et/ou **Ducking musique** avant
« Tout générer ». Ces effets étant récents, valide-les sur un premier rendu.

## Sauvegarder et rejouer un projet

L'application peut sérialiser un projet en JSON (médias référencés par chemin) :

- dans l'interface, bouton **💾 Enregistrer le projet (JSON)** ;
- en CLI, l'option `--save-project chemin.json` sur `make` et `auto`.

Pour rendre à nouveau un projet enregistré :

```bash
local-video-studio render-project outputs/project.json
```

## Utilisation en CLI

La CLI de rendu reste utilisable sans IA :

```bash
local-video-studio make image1.jpg image2.png \
  --output outputs/demo.mp4 \
  --preset "Reels / TikTok 9:16" \
  --duration 4
```

Avec un fichier de légendes :

```bash
local-video-studio make image1.jpg image2.jpg \
  --captions captions.txt \
  --soundtrack musique.mp3 \
  --voiceover narration.wav \
  --output outputs/video.mp4
```

`captions.txt` contient une ligne par scène :

```text
Une accroche courte
Le bénéfice principal
Un appel à l’action
```

## Formats disponibles

| Preset | Résolution | Usage |
|---|---:|---|
| Reels / TikTok 9:16 | 1080 × 1920 | TikTok, Reels, Shorts |
| YouTube 16:9 | 1920 × 1080 | YouTube et écrans classiques |
| Carré 1:1 | 1080 × 1080 | Instagram, LinkedIn, publicités |

## Architecture

```text
src/local_video_studio/
├── cli.py
├── domain/
│   └── models.py
├── render/
│   └── ffmpeg.py
├── services/
│   ├── ai_providers.py
│   ├── ai_settings.py
│   ├── cache.py
│   ├── env.py
│   ├── image_gen.py
│   ├── jobs.py
│   ├── pipeline.py
│   ├── presets.py
│   ├── project_factory.py
│   ├── project_store.py
│   ├── script_generator.py
│   ├── subtitles.py
│   ├── tts.py
│   └── video_gen.py
└── ui/
    └── gradio_app.py
```

### Rôle des composants

- `ai_providers.py` : clients MiniMax, OpenAI, Anthropic et Ollama (avec backoff).
- `script_generator.py` : prompt réalisateur, nettoyage et normalisation du storyboard.
- `tts.py` : synthèse vocale edge-tts, durée par scène et assemblage de la voix off.
- `subtitles.py` : génération d'un fichier `.srt` à partir des scènes.
- `image_gen.py` : génération d'une image par scène via l'API OpenAI Images.
- `video_gen.py` : génération d'un clip vidéo par scène (MiniMax/Hailuo, async).
- `cache.py` : cache adressé par contenu des résultats IA (storyboard, images, clips).
- `jobs.py` : file de rendu locale persistée, avec reprise des tâches.
- `pipeline.py` : orchestration « Tout générer » (images → storyboard → voix off → durées → rendu).
- `project_store.py` : sauvegarde et chargement d'un projet en JSON.
- `env.py` : chargement automatique du fichier `.env`.
- `gradio_app.py` : interface et sélection du fournisseur.
- `ffmpeg.py` : assemblage et export vidéo.
- `project_factory.py` : conversion des entrées en projet validé.

## API utilisées

- OpenAI : `POST /v1/responses`
- Anthropic : `POST /v1/messages`
- MiniMax : `POST /v1/text/chatcompletion_v2`
- Ollama : `POST /api/chat`

Une URL personnalisée peut être fournie dans l’interface pour un proxy compatible, une instance locale ou un endpoint d’entreprise.

## Sécurité

- Ne mets jamais une clé réelle dans Git.
- Ne modifie pas `.env.example` avec tes secrets.
- Révoque immédiatement une clé exposée.
- Les prompts envoyés aux fournisseurs cloud quittent la machine.
- Avec Ollama, le prompt reste local tant que l’URL pointe vers l’instance locale.
- Les médias ne sont actuellement pas envoyés au LLM : seuls le sujet et les paramètres du storyboard sont transmis.

## Limites actuelles

- La génération de clips MiniMax/Hailuo est expérimentale et son contrat d’API n’a pas été vérifié.
- La génération d’images passe par OpenAI et consomme des crédits API.
- La voix off TTS nécessite une connexion réseau (service Edge en ligne).
- Pas encore de transcription Whisper.
- Pas de timeline graphique avancée.
- Les clés saisies via l’UI vivent en mémoire pendant l’appel ; elles ne sont pas persistées.

## Roadmap

### 0.3

- ✅ génération de voix via Edge-TTS et durée par scène automatique ;
- ✅ sauvegarde et chargement des projets JSON ;
- ✅ test de connexion pour chaque fournisseur ;
- sous-titres automatiques avec Whisper ;
- génération de voix via MiniMax Speech.

### 0.4

- ✅ génération d’images par scène (OpenAI Images) ;
- intégration ComfyUI locale ;
- choix automatique du nombre de scènes.

### 0.5

- ✅ génération de clips via MiniMax/Hailuo (expérimental, à valider) ;
- suivi asynchrone des tâches vidéo ;
- ✅ cache des assets et reprise après erreur ;
- ✅ file de rendu locale.

## Développement et tests

```bash
pip install -e ".[dev]"
pytest
ruff check .
```

## Dépannage

### FFmpeg introuvable

```bash
ffmpeg -version
```

Redémarre le terminal après l’installation si la commande n’est pas trouvée.

### Ollama inaccessible

```bash
curl http://localhost:11434/api/chat \
  -d '{"model":"llama3.2","messages":[{"role":"user","content":"Bonjour"}],"stream":false}'
```

Vérifie également que le modèle est installé :

```bash
ollama list
```

### Erreur 401 ou 403

La clé est absente, invalide, expirée ou ton plan n’autorise pas le modèle choisi.

### Modèle inconnu

Change le nom du modèle dans l’interface. Les modèles accessibles dépendent du fournisseur et du compte.

## Licence

MIT. Consulte `LICENSE`.
