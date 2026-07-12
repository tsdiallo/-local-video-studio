from __future__ import annotations

import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from local_video_studio.domain.models import FitMode, Project, Scene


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


def _escape_drawtext(text: str) -> str:
    return (
        text.replace("\\", r"\\")
        .replace(":", r"\:")
        .replace("'", r"\'")
        .replace("%", r"\%")
    )


def _is_image(path: Path) -> bool:
    try:
        with Image.open(path) as image:
            image.verify()
        return True
    except Exception:
        return False


def scene_filter(scene: Scene, width: int, height: int, fps: int) -> str:
    if scene.fit == FitMode.CONTAIN:
        scale = f"scale={width}:{height}:force_original_aspect_ratio=decrease"
        canvas = f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:black"
    else:
        scale = f"scale={width}:{height}:force_original_aspect_ratio=increase"
        canvas = f"crop={width}:{height}"

    filters = [scale, canvas, "setsar=1", f"fps={fps}", "format=yuv420p"]
    if scene.caption.strip():
        caption = _escape_drawtext(scene.caption.strip())
        filters.append(
            "drawtext="
            f"text='{caption}':fontcolor=white:fontsize=h/18:"
            "box=1:boxcolor=black@0.55:boxborderw=24:"
            "x=(w-text_w)/2:y=h-text_h-h/12"
        )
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
        scene_filter(scene, preset.width, preset.height, preset.fps),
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
                "[1:a]volume=1.0[voice];[2:a]volume=0.20[music];"
                "[voice][music]amix=inputs=2:duration=longest:dropout_transition=2[aout]",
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
