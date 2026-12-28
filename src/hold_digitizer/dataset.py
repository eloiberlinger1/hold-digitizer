"""The folder layout of https://huggingface.co/datasets/setrsoft/climbing-holds

Other programs (the SetRsoft app, the dataset hub) read these names, so any change
here is a breaking change for them. See docs/output-format.md.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .errors import DigitizerError

HOLD_TYPES = ("jug", "crimp", "sloper", "pinch", "volume", "unknown")
STATUSES = ("", "to_render", "to_clean", "to_identify")
METADATA_KEYS = (
    "id",
    "hold_id",
    "created_at",
    "last_update",
    "timezone_offset",
    "type",
    "labels",
    "color_of_scan",
    "available_colors",
    "manufacturer",
    "model",
    "size",
    "note",
    "status",
    "text",
)


def normalize_hold_id(value: str) -> str:
    if not re.fullmatch(r"[0-9]{1,10}", value) or int(value) == 0:
        raise DigitizerError(f"Hold ID must be a number between 1 and 9999999999, got {value!r}")
    return value.zfill(10)


@dataclass(frozen=True)
class HoldFolder:
    """Paths inside one <hold_id>/ folder."""

    root: Path

    @property
    def hold_id(self) -> str:
        return self.root.name

    @property
    def glb(self) -> Path:
        return self.root / "hold.glb"

    @property
    def blend(self) -> Path:
        return self.root / "hold.blend"

    @property
    def texture(self) -> Path:
        return self.root / "texture.png"

    @property
    def metadata(self) -> Path:
        return self.root / "metadata.json"

    @property
    def votes(self) -> Path:
        return self.root / "votes.json"

    def sheet(self, hex_color: str) -> Path:
        """The 360 sheet: lowercase hex without '#', as the hub builds the URL."""
        return self.root / "360" / f"{hex_color.lstrip('#').lower()}.png"


def _now() -> tuple[int, str]:
    now = datetime.now().astimezone()
    offset = now.strftime("%z")
    return int(now.timestamp()), f"{offset[:3]}:{offset[3:]}"


def new_metadata(
    hold_id: str,
    *,
    type: str = "unknown",
    manufacturer: str = "unknown",
    model: str = "unknown",
    size: str = "unknown",
    color: str = "",
) -> dict:
    timestamp, offset = _now()
    return {
        "id": int(hold_id),
        "hold_id": hold_id,
        "created_at": timestamp,
        "last_update": timestamp,
        "timezone_offset": offset,
        "type": type,
        "labels": [],
        "color_of_scan": color.upper(),
        "available_colors": [],
        "manufacturer": manufacturer,
        "model": model,
        "size": size,
        "note": "",
        "status": "to_clean",
        "text": "",
    }


def read_metadata(folder: HoldFolder) -> dict:
    try:
        data = json.loads(folder.metadata.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise DigitizerError(f"No metadata.json in {folder.root}") from None
    except json.JSONDecodeError as exc:
        raise DigitizerError(f"{folder.metadata} is not valid JSON: {exc}") from None
    if not isinstance(data, dict):
        raise DigitizerError(f"{folder.metadata} must contain a JSON object")
    return data


def write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def update_metadata(folder: HoldFolder, **changes: object) -> dict:
    data = read_metadata(folder)
    data.update(changes)
    data["last_update"] = _now()[0]
    write_json(folder.metadata, data)
    return data


def validate_folder(folder: HoldFolder) -> list[str]:
    """List everything that differs from the dataset layout."""
    if not folder.root.is_dir():
        raise DigitizerError(f"{folder.root} not found")
    problems = [
        f"missing {path.name}"
        for path in (folder.glb, folder.blend, folder.texture, folder.votes)
        if not path.is_file()
    ]
    metadata = read_metadata(folder)
    problems += [f"metadata.json: missing '{key}'" for key in METADATA_KEYS if key not in metadata]
    if metadata.get("hold_id") != folder.hold_id:
        problems.append("metadata.json: hold_id does not match the folder name")
    elif metadata.get("id") != int(folder.hold_id):
        problems.append("metadata.json: id does not match hold_id")
    if metadata.get("type") not in HOLD_TYPES:
        problems.append(f"metadata.json: type must be one of {', '.join(HOLD_TYPES)}")
    if metadata.get("status") not in STATUSES:
        problems.append("metadata.json: status must be empty, to_render, to_clean or to_identify")

    color = metadata.get("color_of_scan")
    if not isinstance(color, str) or not re.fullmatch(r"#[0-9A-F]{6}", color):
        problems.append("metadata.json: color_of_scan must look like #FF3200")
    elif not folder.sheet(color).is_file():
        problems.append(f"missing 360/{folder.sheet(color).name}")

    extra = metadata.get("available_colors")
    if not isinstance(extra, list):
        problems.append("metadata.json: available_colors must be a list")
        extra = []
    for value in extra:
        if not isinstance(value, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
            problems.append(f"metadata.json: {value!r} in available_colors must look like #FF3200")
        elif not folder.sheet(value).is_file():
            problems.append(f"missing 360/{folder.sheet(value).name}")

    allowed = {"hold.glb", "hold.blend", "texture.png", "metadata.json", "votes.json"}
    allowed |= {"360", "images"}
    for path in sorted(folder.root.iterdir()):
        if path.name not in allowed and path.name != ".DS_Store":
            problems.append(f"unexpected file {path.name}: not part of the dataset layout")
    return problems
