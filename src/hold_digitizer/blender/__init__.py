"""Starting Blender scripts. The other files in this folder run inside Blender itself."""

from __future__ import annotations

import subprocess
from pathlib import Path

from ..errors import DigitizerError

SCRIPTS_DIR = Path(__file__).resolve().parent


def run_script(
    blender: str, script: str, args: list[str], *, produces: Path, blend: Path | None = None
) -> None:
    """Run a script in background Blender and make sure it wrote `produces`.

    Blender can exit with 0 after a Python error, hence --python-exit-code and the file check.
    """
    produces.unlink(missing_ok=True)
    opened = [str(blend)] if blend else []
    command = [blender, "--background", "--factory-startup", *opened, "--python-exit-code", "1"]
    command += ["--python", str(SCRIPTS_DIR / script), "--", *args]
    result = subprocess.run(command, capture_output=True, text=True, errors="replace")
    if result.returncode != 0 or not produces.is_file():
        tail = "\n".join((result.stdout + result.stderr).strip().splitlines()[-15:])
        raise DigitizerError(f"Blender script {script} failed:\n{tail}")


def clean_blend(blender: str, source: Path, destination: Path) -> None:
    """Copy a .blend file without the local paths Blender stores in it."""
    args = [str(destination.resolve())]
    run_script(blender, "clean_blend.py", args, produces=destination, blend=source.resolve())
