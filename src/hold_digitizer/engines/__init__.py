"""3D generation engines. To add one, implement Engine and register it in ENGINES."""

from __future__ import annotations

from ..errors import DigitizerError
from .apple import AppleEngine
from .base import Engine, RawModel

ENGINES: dict[str, type[Engine]] = {AppleEngine.name: AppleEngine}

__all__ = ["ENGINES", "Engine", "RawModel", "get_engine"]


def get_engine(name: str) -> Engine:
    try:
        return ENGINES[name]()
    except KeyError:
        raise DigitizerError(f"Unknown engine {name!r}. Available: {', '.join(ENGINES)}") from None
