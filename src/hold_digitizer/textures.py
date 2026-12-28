"""Texture size, compression and colour."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageStat

from .errors import DigitizerError

MAX_TEXTURE_SIDE = 2048
MAX_TEXTURE_BYTES = 1_000_000
# Best quality first; the next step is only used if the file is still too big.
QUALITY_STEPS = ("50-70", "40-60", "20-40", "0-20")


def prepare_texture(source: Path, destination: Path) -> None:
    """Write a web-sized copy of the texture. The source is never modified."""
    with Image.open(source) as image:
        rgb = image.convert("RGB")
    rgb.thumbnail((MAX_TEXTURE_SIDE, MAX_TEXTURE_SIDE), Image.Resampling.LANCZOS)
    rgb.save(destination, optimize=True)
    compress_png(destination, max_bytes=MAX_TEXTURE_BYTES)


def compress_png(path: Path, *, max_bytes: int) -> None:
    """Shrink a PNG in place, lowering quality only until it fits max_bytes."""
    if not shutil.which("pngquant"):
        raise DigitizerError("pngquant not found. Install it with: brew install pngquant")
    original = path.read_bytes()
    best = original
    for quality in QUALITY_STEPS:
        if len(best) <= max_bytes:
            break
        result = subprocess.run(
            ["pngquant", f"--quality={quality}", "-"], input=original, capture_output=True
        )
        # 99: this quality cannot be reached with 256 colours. Try the next step.
        if result.returncode == 99:
            continue
        if result.returncode != 0:
            message = result.stderr.decode(errors="replace").strip()
            raise DigitizerError(f"pngquant failed on {path}: {message}")
        if len(result.stdout) < len(best):
            best = result.stdout
    if len(best) > max_bytes:
        print(f"WARNING {path.name} is still {len(best) / 1e6:.1f} MB after compression")
    path.write_bytes(best)


def average_color(image: Image.Image, mask: Image.Image | None = None) -> str:
    """Average colour as '#RRGGBB', over the white part of the mask if there is one."""
    if mask is not None and mask.getbbox() is None:
        mask = None
    mean = ImageStat.Stat(image.convert("RGB"), mask).mean
    return "#" + "".join(f"{round(channel):02X}" for channel in mean)


def parse_color(value: str) -> str:
    """Accept 'ff8800', '#FF8800' or '#f80' and return '#FF8800'."""
    if not isinstance(value, str):
        raise DigitizerError(f"Not a hex colour: {value!r}")
    digits = value.strip().lstrip("#")
    if len(digits) == 3:
        digits = "".join(digit * 2 for digit in digits)
    if not re.fullmatch(r"[0-9a-fA-F]{6}", digits):
        raise DigitizerError(f"Not a hex colour: {value!r}")
    return f"#{digits.upper()}"
