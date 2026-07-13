from __future__ import annotations

from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, Field, field_validator, model_validator


class FitMode(StrEnum):
    COVER = "cover"
    CONTAIN = "contain"


class VideoPreset(BaseModel):
    name: str
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    fps: int = Field(default=30, ge=1, le=120)
    video_bitrate: str = "8M"
    audio_bitrate: str = "192k"


class Scene(BaseModel):
    source: Path
    duration: float = Field(default=4.0, gt=0, le=120)
    caption: str = ""
    fit: FitMode = FitMode.COVER
    zoom: float = Field(default=1.08, ge=1.0, le=2.0)

    @field_validator("source")
    @classmethod
    def source_must_exist(cls, value: Path) -> Path:
        value = value.expanduser().resolve()
        if not value.exists():
            raise ValueError(f"Source introuvable: {value}")
        return value


class Project(BaseModel):
    title: str = "Nouvelle vidéo"
    preset: VideoPreset
    scenes: list[Scene] = Field(min_length=1)
    soundtrack: Path | None = None
    voiceover: Path | None = None
    output: Path = Path("outputs/video.mp4")
    # Mouvement Ken Burns (zoom progressif) par scène — voir Scene.zoom.
    motion: bool = False
    # Abaisse la musique sous la voix (side-chain) quand les deux sont présentes.
    duck_music: bool = False
    # Durée du fondu d'entrée/sortie au noir par scène (0 = désactivé).
    transition_seconds: float = Field(default=0.0, ge=0.0, le=5.0)

    @field_validator("soundtrack", "voiceover")
    @classmethod
    def optional_file_must_exist(cls, value: Path | None) -> Path | None:
        if value is None:
            return None
        value = value.expanduser().resolve()
        if not value.exists():
            raise ValueError(f"Fichier audio introuvable: {value}")
        return value

    @model_validator(mode="after")
    def output_must_be_mp4(self) -> Project:
        if self.output.suffix.lower() != ".mp4":
            raise ValueError("La sortie doit être un fichier .mp4")
        self.output = self.output.expanduser().resolve()
        return self
