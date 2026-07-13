from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from local_video_studio.domain.models import FitMode, Project, Scene

# Polices couramment installées, testées dans l'ordre par plateforme.
_FONT_CANDIDATES: tuple[str, ...] = (
    # Linux
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
    # macOS
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    "/Library/Fonts/Arial.ttf",
    # Windows
    "C:/Windows/Fonts/arial.ttf",
    "C:/Windows/Fonts/segoeui.ttf",
)


class FFmpegNotFoundError(RuntimeError):
    pass


class RenderError(RuntimeError):
    pass


@dataclass(frozen=True)
class RenderResult:
    output: Path
    command: list[str]


def require_ffmpeg() -> str:
    executable = shutil.which("ffmpeg")
    if not executable:
        raise FFmpegNotFoundError(
            "FFmpeg est introuvable. macOS: brew install ffmpeg. "
            "Windows: winget install Gyan.FFmpeg"
        )
    return executable


def require_ffprobe() -> str:
    executable = shutil.which("ffprobe")
    if not executable:
        raise FFmpegNotFoundError(
            "ffprobe est introuvable. Il est fourni avec FFmpeg — installe FFmpeg."
        )
    return executable


def probe_duration(path: Path) -> float:
    """Retourne la durée d'un média audio ou vidéo en secondes."""
    ffprobe = require_ffprobe()
    completed = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        raise RenderError(completed.stderr[-2000:] or "ffprobe a échoué")
    try:
        return float(completed.stdout.strip())
    except ValueError as exc:
        raise RenderError(f"Durée illisible pour {path}") from exc


def pad_audio_to(source: Path, output: Path, duration: float) -> None:
    """Rééchantillonne un audio en PCM stéréo et le complète en silence jusqu'à `duration`."""
    ffmpeg = require_ffmpeg()
    _run(
        [
            ffmpeg,
            "-y",
            "-i",
            str(source),
            "-af",
            "apad",
            "-t",
            f"{duration:.3f}",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-c:a",
            "pcm_s16le",
            str(output),
        ]
    )


def silent_audio(output: Path, duration: float) -> None:
    """Génère un segment de silence PCM stéréo de `duration` secondes."""
    ffmpeg = require_ffmpeg()
    _run(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=48000:cl=stereo",
            "-t",
            f"{duration:.3f}",
            "-c:a",
            "pcm_s16le",
            str(output),
        ]
    )


def concat_audio(sources: list[Path], output: Path) -> None:
    """Concatène des segments audio homogènes (même codec/format) sans réencodage."""
    if not sources:
        raise RenderError("Aucun segment audio à concaténer.")
    ffmpeg = require_ffmpeg()
    with tempfile.TemporaryDirectory(prefix="lvs-audio-") as temp_dir:
        listing = Path(temp_dir) / "concat.txt"
        listing.write_text(
            "".join(f"file '{path.as_posix()}'\n" for path in sources), encoding="utf-8"
        )
        _run(
            [
                ffmpeg,
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(listing),
                "-c",
                "copy",
                str(output),
            ]
        )


def default_fontfile() -> Path | None:
    """Retourne une police lisible par FFmpeg, ou None si aucune n'est trouvée.

    L'utilisateur peut forcer une police via la variable LOCAL_VIDEO_STUDIO_FONT.
    """
    override = os.getenv("LOCAL_VIDEO_STUDIO_FONT")
    if override:
        candidate = Path(override).expanduser()
        if candidate.exists():
            return candidate
    for path in _FONT_CANDIDATES:
        candidate = Path(path)
        if candidate.exists():
            return candidate
    return None


def _escape_drawtext(text: str) -> str:
    # Le texte est encadré par des guillemets simples dans le filtre. À l'intérieur
    # de ces guillemets, FFmpeg laisse ":", ",", "%" et "\\" littéraux : seule
    # l'apostrophe doit être échappée en fermant la chaîne, en insérant une
    # apostrophe protégée, puis en la rouvrant ('\'' -> ' \' ').
    return text.replace("'", "'\\''")


def _escape_filter_arg(text: str) -> str:
    return text.replace("'", "'\\''")


def _is_image(path: Path) -> bool:
    try:
        with Image.open(path) as image:
            image.verify()
        return True
    except Exception:
        return False


def _ken_burns(zoom: float, duration: float, fps: int, width: int, height: int) -> str:
    """Zoom progressif (Ken Burns) réparti sur toute la durée de la scène."""
    frames = max(1, round(duration * fps))
    increment = round((zoom - 1.0) / frames, 6)
    return (
        f"zoompan=z='min(zoom+{increment},{zoom})':d={frames}"
        ":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
        f":s={width}x{height}:fps={fps}"
    )


def scene_filter(
    scene: Scene,
    width: int,
    height: int,
    fps: int,
    *,
    motion: bool = False,
    transition: float = 0.0,
) -> str:
    if scene.fit == FitMode.CONTAIN:
        scale = f"scale={width}:{height}:force_original_aspect_ratio=decrease"
        canvas = f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:black"
    else:
        scale = f"scale={width}:{height}:force_original_aspect_ratio=increase"
        canvas = f"crop={width}:{height}"

    # zoompan fixe déjà le fps ; sinon on force fps explicitement.
    if motion and scene.zoom > 1.0:
        motion_stage = _ken_burns(scene.zoom, scene.duration, fps, width, height)
    else:
        motion_stage = f"fps={fps}"
    filters = [scale, canvas, "setsar=1", motion_stage, "format=yuv420p"]
    if scene.caption.strip():
        caption = _escape_drawtext(scene.caption.strip())
        options = [
            f"text='{caption}'",
            "fontcolor=white",
            "fontsize=h/18",
            "box=1",
            "boxcolor=black@0.55",
            "boxborderw=24",
            "x=(w-text_w)/2",
            "y=h-text_h-h/12",
            # Texte affiché tel quel : pas d'interprétation de "%" ni de "\\".
            "expansion=none",
        ]
        fontfile = default_fontfile()
        if fontfile is not None:
            options.insert(1, f"fontfile='{_escape_filter_arg(fontfile.as_posix())}'")
        filters.append("drawtext=" + ":".join(options))

    # Fondu au noir en entrée/sortie, appliqué en dernier (sur l'image et le texte).
    if transition > 0.0:
        fade = min(transition, scene.duration / 2)
        fade_out_start = max(0.0, scene.duration - fade)
        filters.append(f"fade=t=in:st=0:d={fade:g}")
        filters.append(f"fade=t=out:st={fade_out_start:g}:d={fade:g}")
    return ",".join(filters)


def build_scene_command(ffmpeg: str, scene: Scene, output: Path, project: Project) -> list[str]:
    preset = project.preset
    command = [ffmpeg, "-y"]
    if _is_image(scene.source):
        command += ["-loop", "1", "-t", str(scene.duration), "-i", str(scene.source)]
    else:
        command += ["-t", str(scene.duration), "-i", str(scene.source)]

    command += [
        "-vf",
        scene_filter(
            scene,
            preset.width,
            preset.height,
            preset.fps,
            motion=project.motion,
            transition=project.transition_seconds,
        ),
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(output),
    ]
    return command


def mix_filter(duck: bool) -> str:
    """Filtre de mixage voix (entrée 1) + musique (entrée 2).

    Sans ducking, la musique est simplement atténuée à volume fixe. Avec ducking,
    elle est compressée en side-chain par la voix : elle baisse automatiquement
    quand on parle, puis remonte.
    """
    if duck:
        return (
            "[1:a]volume=1.0,asplit=2[voice1][voice2];"
            "[2:a][voice2]sidechaincompress="
            "threshold=0.03:ratio=8:attack=5:release=300[ducked];"
            "[voice1][ducked]amix=inputs=2:duration=longest:dropout_transition=2[aout]"
        )
    return (
        "[1:a]volume=1.0[voice];[2:a]volume=0.20[music];"
        "[voice][music]amix=inputs=2:duration=longest:dropout_transition=2[aout]"
    )


def _run(command: list[str]) -> None:
    completed = subprocess.run(command, capture_output=True, text=True, check=False)
    if completed.returncode != 0:
        raise RenderError(completed.stderr[-4000:] or "Échec FFmpeg sans message exploitable")


def render(project: Project) -> RenderResult:
    ffmpeg = require_ffmpeg()
    project.output.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="local-video-studio-") as temp_dir:
        temp = Path(temp_dir)
        scene_files: list[Path] = []
        for index, scene in enumerate(project.scenes):
            scene_output = temp / f"scene-{index:04d}.mp4"
            _run(build_scene_command(ffmpeg, scene, scene_output, project))
            scene_files.append(scene_output)

        concat_file = temp / "concat.txt"
        concat_file.write_text(
            "".join(f"file '{path.as_posix()}'\n" for path in scene_files), encoding="utf-8"
        )
        base_video = temp / "base.mp4"
        concat_command = [
            ffmpeg,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_file),
            "-c",
            "copy",
            str(base_video),
        ]
        _run(concat_command)

        audio_inputs: list[Path] = [p for p in (project.voiceover, project.soundtrack) if p]
        if not audio_inputs:
            shutil.copy2(base_video, project.output)
            return RenderResult(project.output, concat_command)

        command = [ffmpeg, "-y", "-i", str(base_video)]
        for audio in audio_inputs:
            command += ["-i", str(audio)]

        if len(audio_inputs) == 1:
            command += [
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                project.preset.audio_bitrate,
                "-shortest",
                str(project.output),
            ]
        else:
            command += [
                "-filter_complex",
                mix_filter(project.duck_music),
                "-map",
                "0:v:0",
                "-map",
                "[aout]",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                project.preset.audio_bitrate,
                "-shortest",
                str(project.output),
            ]
        _run(command)
        return RenderResult(project.output, command)
