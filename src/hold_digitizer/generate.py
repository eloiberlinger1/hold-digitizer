"""Stage 1: photos -> raw model -> <hold_id>/ folder with status 'to_clean'."""

from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path

from .blender import clean_blend, run_script
from .config import Settings, find_blender
from .dataset import HoldFolder, new_metadata, read_metadata, write_json
from .engines import get_engine
from .errors import DigitizerError
from .export import export_glb
from .glb import Glb
from .textures import prepare_texture

PHOTO_SUFFIXES = {".heic", ".heif", ".jpg", ".jpeg", ".png", ".dng"}
RECOMMENDED_PHOTOS = 30


def find_photos(directory: Path) -> list[Path]:
    if not directory.is_dir():
        raise DigitizerError(f"Photo folder not found: {directory}")
    photos = sorted(
        p
        for p in directory.iterdir()
        if p.is_file() and not p.name.startswith(".") and p.suffix.lower() in PHOTO_SUFFIXES
    )
    if not photos:
        raise DigitizerError(f"No photos in {directory} (expected HEIC, JPG, PNG or DNG)")
    return photos


def generate_hold(
    photos_dir: Path,
    hold_id: str,
    settings: Settings,
    *,
    engine_name: str = "apple",
    detail: str = "medium",
    overwrite: bool = False,
    info: dict[str, str] | None = None,
) -> HoldFolder:
    info = {key: value for key, value in (info or {}).items() if value is not None}
    # Check everything first, so nothing is touched if the run cannot succeed.
    photos = find_photos(photos_dir)
    folder = HoldFolder(settings.holds_dir / hold_id)
    if folder.root.exists() and not overwrite:
        raise DigitizerError(f"{folder.root} already exists. Use --overwrite to replace it.")
    previous = read_metadata(folder) if folder.metadata.is_file() else {}
    engine = get_engine(engine_name)
    engine.check()
    blender = find_blender(settings)
    if not shutil.which("pngquant"):
        raise DigitizerError("pngquant not found. Install it with: brew install pngquant")

    print(f"{len(photos)} photos found for hold {hold_id}")
    if len(photos) < RECOMMENDED_PHOTOS:
        print(f"WARNING fewer than {RECOMMENDED_PHOTOS} photos: the result may be incomplete")

    # Every run gets its own folder: raw scans are kept, and never overwritten.
    run_dir = settings.work_dir / hold_id / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    raw_dir = run_dir / "raw"
    raw_dir.mkdir(parents=True)
    raw = engine.generate(photos_dir.resolve(), raw_dir.resolve(), detail=detail)

    draft = HoldFolder(run_dir / "draft" / hold_id)
    draft.root.mkdir(parents=True)
    prepare_texture(raw.texture, draft.texture)
    imported = run_dir / "imported.blend"
    run_script(
        blender,
        "import_raw.py",
        [str(raw.obj.resolve()), str(draft.texture.resolve()), str(imported.resolve())],
        produces=imported,
    )
    clean_blend(blender, imported, draft.blend)
    imported.unlink()
    export_glb(draft.blend, draft.glb, blender, settings.copyright)
    color = Glb(draft.glb).surface_color()
    metadata = new_metadata(hold_id, color=color, **info)
    # A new scan replaces the model, not what people already found out about the hold.
    kept = set(previous) - {"id", "hold_id", "last_update", "color_of_scan", "status", *info}
    metadata.update({key: previous[key] for key in kept})
    write_json(draft.metadata, metadata)
    if folder.votes.is_file():
        shutil.copy2(folder.votes, draft.votes)
    else:
        write_json(draft.votes, [])

    # Only now replace the previous version, keeping it in the work folder.
    folder.root.parent.mkdir(parents=True, exist_ok=True)
    replaced = run_dir / "replaced"
    if folder.root.exists():
        shutil.move(folder.root, replaced)
        print(f"Previous version kept in {replaced}")
    try:
        shutil.move(draft.root, folder.root)
    except OSError:
        if replaced.exists() and not folder.root.exists():
            shutil.move(replaced, folder.root)
        raise
    return folder
