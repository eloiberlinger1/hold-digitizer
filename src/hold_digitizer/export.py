"""hold.blend -> hold.glb, with checks for the manual clean-up steps."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from .blender import run_script
from .errors import DigitizerError


def export_glb(blend: Path, glb: Path, blender: str, copyright_text: str) -> dict:
    """Export the hold and return measurements of it (see blender/export_glb.py)."""
    with tempfile.TemporaryDirectory() as temporary:
        report_path = Path(temporary) / "report.json"
        run_script(
            blender,
            "export_glb.py",
            [str(glb.resolve()), str(report_path), copyright_text],
            produces=report_path,
            blend=blend.resolve(),
        )
        report = json.loads(report_path.read_text(encoding="utf-8"))
    if "error" in report:
        raise DigitizerError(report["error"])
    if not glb.is_file():
        raise DigitizerError(f"Blender did not write {glb}")
    return report
