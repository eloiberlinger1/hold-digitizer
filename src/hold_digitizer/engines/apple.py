"""Apple Object Capture (RealityKit PhotogrammetrySession), through our Swift tool."""

from __future__ import annotations

import platform
import shutil
import subprocess
from pathlib import Path

from ..errors import DigitizerError
from .base import Engine, RawModel

PACKAGE_DIR = Path(__file__).resolve().parents[3] / "swift" / "HoldPhotogrammetry"

# Tried in order until one produces a model.
ATTEMPTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("default settings", ()),
    ("high feature sensitivity, for plain holds", ("--sensitivity", "high")),
    (
        "high sensitivity without object masking",
        ("--sensitivity", "high", "--no-masking"),
    ),
)


class AppleEngine(Engine):
    name = "apple"

    def check(self) -> None:
        if platform.system() != "Darwin":
            raise DigitizerError(
                "3D generation currently needs a Mac: the only engine uses Apple Object Capture. "
                "Other engines are planned, see docs/roadmap.md."
            )
        if int(platform.mac_ver()[0].split(".")[0]) < 14:
            raise DigitizerError("The Apple engine needs macOS 14 or newer.")
        # macOS always has /usr/bin/swift, but it only works with the developer tools installed.
        swift = shutil.which("swift")
        if not swift or subprocess.run([swift, "--version"], capture_output=True).returncode:
            raise DigitizerError("Swift not found. Install it with: xcode-select --install")
        if not (PACKAGE_DIR / "Package.swift").is_file():
            raise DigitizerError(
                f"Swift tool not found at {PACKAGE_DIR}. "
                "Install from a clone of the repo with: pip install -e ."
            )

    def build(self) -> Path:
        base = ["swift", "build", "-c", "release", "--package-path", str(PACKAGE_DIR)]
        result = subprocess.run(base, capture_output=True, text=True)
        if result.returncode != 0:
            raise DigitizerError(f"Building the Swift tool failed:\n{result.stdout}{result.stderr}")
        shown = subprocess.run([*base, "--show-bin-path"], capture_output=True, text=True)
        if shown.returncode != 0:
            raise DigitizerError(f"Could not locate the built Swift tool:\n{shown.stderr}")
        return Path(shown.stdout.strip()) / "HoldPhotogrammetry"

    def generate(self, photos_dir: Path, output_dir: Path, *, detail: str) -> RawModel:
        self.check()
        binary = self.build()
        failures = []
        for number, (label, options) in enumerate(ATTEMPTS, start=1):
            print(f"Attempt {number}/{len(ATTEMPTS)}: {label}")
            attempt_dir = output_dir / f"attempt-{number}"
            attempt_dir.mkdir(parents=True)
            command = [str(binary), str(photos_dir), str(attempt_dir), "--detail", detail, *options]
            # The log lives next to the folder: Object Capture refuses a non-empty output folder.
            reason = _run_logged(command, output_dir / f"attempt-{number}.log")
            model = find_model(attempt_dir)
            if reason is None and model:
                return model
            failures.append(f"  {number}. {label}: {reason or 'no textured model was written'}")
        raise DigitizerError(
            "Apple Object Capture could not build a model:\n"
            + "\n".join(failures)
            + f"\nLogs: {output_dir}\nRetake the photos following docs/photo-guide.md."
        )


def _run_logged(command: list[str], log_path: Path) -> str | None:
    """Stream output to the terminal and a log. Return the failure reason, or None."""
    last_error = None
    with (
        log_path.open("w", encoding="utf-8") as log,
        subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace"
        ) as process,
    ):
        for line in process.stdout:
            log.write(line)
            if line.startswith(("PROGRESS", "WARNING", "ERROR")):
                print("  " + line.rstrip())
            if line.startswith("ERROR"):
                last_error = line.removeprefix("ERROR").strip()
    if process.returncode == 0:
        return None
    return last_error or f"the tool stopped with exit code {process.returncode}"


def find_model(directory: Path) -> RawModel | None:
    objs = sorted(directory.glob("*.obj"))
    textures = sorted(directory.glob("*tex[0-9]*.png"))
    if len(textures) > 1:
        raise DigitizerError(
            f"The model in {directory} is split over {len(textures)} textures, which is not "
            "supported. Use a lower --detail."
        )
    return RawModel(obj=objs[0], texture=textures[0]) if objs and textures else None
