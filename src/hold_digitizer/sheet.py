"""The 360 sheet: 36 views in one 3072x3072 PNG, 6 per row, read left to right."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from PIL import Image

from .blender import run_script
from .textures import compress_png

GRID = 6
TILE = 512
MAX_SHEET_BYTES = 1_000_000


def render_sheet(glb: Path, destination: Path, blender: str, texture: Path | None = None) -> None:
    views = GRID * GRID
    with tempfile.TemporaryDirectory() as temporary:
        frames = Path(temporary)
        args = [str(glb.resolve()), str(frames), str(views), str(TILE)]
        if texture:
            args.append(str(texture.resolve()))
        run_script(blender, "render_360.py", args, produces=frames / f"view_{views - 1:03d}.png")
        sheet = Image.new("RGBA", (GRID * TILE, GRID * TILE))
        for index in range(views):
            with Image.open(frames / f"view_{index:03d}.png") as view:
                sheet.paste(view, (index % GRID * TILE, index // GRID * TILE))
        finished = frames / "sheet.png"
        sheet.save(finished)
        compress_png(finished, max_bytes=MAX_SHEET_BYTES)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(finished, destination)
