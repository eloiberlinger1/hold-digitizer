"""Texture size, compression and colour."""

from __future__ import annotations

import json
import shutil
import struct
import subprocess
from pathlib import Path

from PIL import Image, ImageChops, ImageStat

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


def average_color(path: Path) -> str:
    """Average colour as '#RRGGBB', ignoring the near-black unused areas of the texture."""
    with Image.open(path) as image:
        rgb = image.convert("RGB")
    red, green, blue = rgb.split()
    brightest = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    mask = brightest.point(lambda value: 255 if value > 10 else 0)
    if mask.getbbox() is None:
        mask = None
    mean = ImageStat.Stat(rgb, mask).mean
    return "#" + "".join(f"{round(channel):02X}" for channel in mean)


def read_glb_header(path: Path) -> tuple[dict, int]:
    """Return the JSON part of a GLB and the offset where its binary data starts."""
    data = path.read_bytes()
    if len(data) < 20 or data[:4] != b"glTF":
        raise DigitizerError(f"{path} is not a GLB file")
    length = struct.unpack("<I", data[12:16])[0]
    return json.loads(data[20 : 20 + length]), 20 + length + 8


def extract_glb_texture(glb: Path, destination: Path) -> None:
    """Save the colour texture embedded in a GLB as a PNG."""
    gltf, start = read_glb_header(glb)
    try:
        material = gltf["materials"][0]["pbrMetallicRoughness"]
        texture = gltf["textures"][material["baseColorTexture"]["index"]]
        image = gltf["images"][texture["source"]]
        view = gltf["bufferViews"][image["bufferView"]]
    except (KeyError, IndexError):
        raise DigitizerError(f"{glb} has no colour texture on its first material") from None
    if image.get("mimeType") != "image/png":
        raise DigitizerError(f"{glb} has a {image.get('mimeType')} texture, expected PNG")
    offset = start + view.get("byteOffset", 0)
    destination.write_bytes(glb.read_bytes()[offset : offset + view["byteLength"]])
