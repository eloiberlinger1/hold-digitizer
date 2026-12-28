"""Settings, read from the environment and an optional .env file."""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path

from dotenv import find_dotenv, load_dotenv

from .errors import DigitizerError

MAC_BLENDER = Path("/Applications/Blender.app/Contents/MacOS/Blender")


@dataclass(frozen=True)
class Settings:
    holds_dir: Path
    work_dir: Path
    copyright: str
    blender_path: str


def load_settings() -> Settings:
    load_dotenv(find_dotenv(usecwd=True))
    return Settings(
        holds_dir=Path(os.getenv("HOLDS_DIR") or "holds").expanduser(),
        work_dir=Path(os.getenv("WORK_DIR") or "work").expanduser(),
        copyright=os.getenv("HOLD_COPYRIGHT", "").strip(),
        blender_path=os.path.expanduser(os.getenv("BLENDER_PATH", "").strip()),
    )


def find_blender(settings: Settings) -> str:
    if settings.blender_path:
        if not Path(settings.blender_path).is_file():
            raise DigitizerError(f"BLENDER_PATH does not exist: {settings.blender_path}")
        return settings.blender_path
    if found := shutil.which("blender"):
        return found
    if MAC_BLENDER.is_file():
        return str(MAC_BLENDER)
    raise DigitizerError("Blender not found. Install it from blender.org or set BLENDER_PATH.")
