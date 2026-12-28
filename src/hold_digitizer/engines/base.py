from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class RawModel:
    """What every engine must produce, whatever it does internally."""

    obj: Path
    texture: Path


class Engine(ABC):
    name: str

    @abstractmethod
    def check(self) -> None:
        """Raise DigitizerError if this engine cannot run on this machine."""

    @abstractmethod
    def generate(self, photos_dir: Path, output_dir: Path, *, detail: str) -> RawModel:
        """Build a textured mesh from a folder of photos, writing only inside output_dir."""
