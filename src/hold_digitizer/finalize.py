"""Stage 2: a hold.blend cleaned in Blender -> finished dataset folder."""

from __future__ import annotations

import shutil
import tempfile
from datetime import datetime
from pathlib import Path

from .blender import clean_blend
from .config import Settings, find_blender
from .dataset import HoldFolder, read_metadata, update_metadata, validate_folder
from .errors import DigitizerError
from .export import export_glb
from .glb import Glb, export_texture, recolor_texture
from .sheet import render_sheet
from .textures import parse_color

MAX_TRIANGLES = 25_000
FLOOR_TOLERANCE = 0.005  # metres


def cleanup_warnings(report: dict) -> list[str]:
    """Clean-up steps that look forgotten. Only a person can judge, so these never block."""
    warnings = []
    if report["triangles"] > MAX_TRIANGLES:
        warnings.append(f"{report['triangles']} triangles: use the Decimate modifier")
    if abs(report["min_z"]) > FLOOR_TOLERANCE:
        warnings.append(f"the back of the hold is at Z = {report['min_z']:.3f} m, expected 0")
    if any(abs(value) > FLOOR_TOLERANCE for value in report["origin"][:2]):
        warnings.append("the hold is not placed at X = 0, Y = 0")
    if report["has_parent"]:
        warnings.append("the hold still has a parent: clear it with Alt+P")
    if not 0.01 <= max(report["size"]) <= 2.5:
        warnings.append("the size looks wrong: scale the hold to its measured dimensions")
    return warnings


def finalize_hold(hold_id: str, settings: Settings) -> list[str]:
    """Rebuild every generated file from hold.blend. Return warnings for the user."""
    folder = HoldFolder(settings.holds_dir / hold_id)
    if not folder.blend.is_file():
        raise DigitizerError(f"{folder.blend} not found. Run 'hold-digitizer generate' first.")
    metadata = read_metadata(folder)
    extra_colors = [parse_color(value) for value in metadata.get("available_colors") or []]
    blender = find_blender(settings)

    # Build everything next to the hold first, so a failure leaves the folder as it was.
    with tempfile.TemporaryDirectory(dir=settings.holds_dir, prefix=".finalize-") as temporary:
        draft = HoldFolder(Path(temporary) / hold_id)
        draft.root.mkdir()
        report = export_glb(folder.blend, draft.glb, blender, settings.copyright)
        size = " x ".join(f"{value * 100:.1f}" for value in report["size"])
        print(f"Size: {size} cm (X x Y x Z), {report['triangles']} triangles")
        export_texture(draft.glb, draft.texture)
        color = Glb(draft.glb).surface_color()
        print(f"Colour: {color}\nRendering 360 sheets...")
        render_sheet(draft.glb, draft.sheet(color), blender)
        # The model may have changed, so the sheets in other colours are out of date too.
        for extra in extra_colors:
            if extra != color:
                recolored = Path(temporary) / "recolored.png"
                recolor_texture(draft.texture, recolored, extra, draft.glb)
                render_sheet(draft.glb, draft.sheet(extra), blender, recolored)
        # Saving in Blender stores local paths in the file again.
        clean_blend(blender, folder.blend, draft.blend)

        backup = settings.work_dir / hold_id / datetime.now().strftime("%Y%m%d-%H%M%S-%f-finalize")
        backup.mkdir(parents=True)
        shutil.copy2(folder.blend, backup / "hold.blend")
        for automatic in folder.root.glob("hold.blend[0-9]*"):  # Blender's own backups
            shutil.move(automatic, backup / automatic.name)
        sheets = list(draft.sheet(color).parent.iterdir())
        folder.sheet(color).parent.mkdir(exist_ok=True)
        draft.glb.replace(folder.glb)
        draft.texture.replace(folder.texture)
        draft.blend.replace(folder.blend)
        for path in list(folder.sheet(color).parent.iterdir()):  # outdated sheets
            shutil.move(path, backup / f"360-{path.name}")
        for path in sheets:
            path.replace(folder.root / "360" / path.name)

    unidentified = "unknown" in (metadata.get("manufacturer"), metadata.get("model"))
    update_metadata(folder, color_of_scan=color, status="to_identify" if unidentified else "")
    return cleanup_warnings(report) + validate_folder(folder)


def add_color(hold_id: str, color: str, settings: Settings) -> Path:
    """Render an extra 360 sheet for another colour the hold is sold in."""
    folder = HoldFolder(settings.holds_dir / hold_id)
    metadata = read_metadata(folder)
    if not (folder.glb.is_file() and folder.texture.is_file()):
        raise DigitizerError(f"{folder.root} is not finished. Run 'hold-digitizer finalize' first.")
    colors = [parse_color(value) for value in metadata.get("available_colors") or []]
    scanned = metadata.get("color_of_scan")
    if scanned and color == parse_color(scanned):
        raise DigitizerError(f"{color} is already the scanned colour of this hold")
    with tempfile.TemporaryDirectory() as temporary:
        texture = Path(temporary) / "texture.png"
        recolor_texture(folder.texture, texture, color, folder.glb)
        render_sheet(folder.glb, folder.sheet(color), find_blender(settings), texture)
    if color not in colors:
        update_metadata(folder, available_colors=[*colors, color])
    return folder.sheet(color)
