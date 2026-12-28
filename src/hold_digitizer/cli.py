from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from .config import find_blender, load_settings
from .dataset import HOLD_TYPES, HoldFolder, normalize_hold_id, validate_folder
from .engines import ENGINES, get_engine
from .errors import DigitizerError
from .finalize import add_color, finalize_hold
from .generate import generate_hold
from .textures import parse_color


def cmd_doctor(args: argparse.Namespace) -> int:
    settings = load_settings()

    def pngquant() -> None:
        if not shutil.which("pngquant"):
            raise DigitizerError("pngquant not found. Install it with: brew install pngquant")

    checks = {f"{name} engine": get_engine(name).check for name in ENGINES}
    checks |= {"Blender": lambda: find_blender(settings), "pngquant": pngquant}
    failed = False
    for name, check in checks.items():
        try:
            check()
            print(f"ok       {name}")
        except DigitizerError as exc:
            failed = True
            print(f"MISSING  {name}: {exc}")
    return 1 if failed else 0


def cmd_generate(args: argparse.Namespace) -> int:
    folder = generate_hold(
        args.photos,
        normalize_hold_id(args.hold_id),
        load_settings(),
        engine_name=args.engine,
        detail=args.detail,
        overwrite=args.overwrite,
        info={
            "type": args.type,
            "manufacturer": args.manufacturer,
            "model": args.model,
            "size": args.size,
        },
    )
    print(f"\nRaw hold ready: {folder.root}")
    print(f"Next: clean {folder.blend} in Blender (docs/blender-cleanup.md)")
    return 0


def cmd_finalize(args: argparse.Namespace) -> int:
    settings = load_settings()
    hold_id = normalize_hold_id(args.hold_id)
    warnings = finalize_hold(hold_id, settings)
    for warning in warnings:
        print(f"WARNING {warning}")
    print(f"\nFinished: {settings.holds_dir / hold_id}")
    if warnings:
        print("Fix the warnings in Blender if needed, save, and run finalize again.")
    return 0


def cmd_add_color(args: argparse.Namespace) -> int:
    path = add_color(normalize_hold_id(args.hold_id), parse_color(args.color), load_settings())
    print(f"Wrote {path}")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    folder = HoldFolder(load_settings().holds_dir / normalize_hold_id(args.hold_id))
    problems = validate_folder(folder)
    for problem in problems:
        print(f"PROBLEM  {problem}")
    if not problems:
        print(f"ok       {folder.root} matches the dataset layout")
    return 1 if problems else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hold-digitizer", description="Photos of a climbing hold -> dataset-ready 3D model"
    )
    commands = parser.add_subparsers(dest="command", required=True)

    doctor = commands.add_parser("doctor", help="check that everything needed is installed")
    doctor.set_defaults(run=cmd_doctor)

    generate = commands.add_parser("generate", help="photos -> raw 3D hold")
    generate.add_argument("photos", type=Path, help="folder with the photos of one hold")
    generate.add_argument("--hold-id", required=True, help="dataset ID, for example 31")
    generate.add_argument("--engine", choices=sorted(ENGINES), default="apple")
    generate.add_argument(
        "--detail", choices=("preview", "reduced", "medium", "full", "raw"), default="medium"
    )
    generate.add_argument("--type", choices=HOLD_TYPES)
    generate.add_argument("--manufacturer")
    generate.add_argument("--model")
    generate.add_argument("--size")
    generate.add_argument(
        "--overwrite", action="store_true", help="replace the hold, keeping the old one in work/"
    )
    generate.set_defaults(run=cmd_generate)

    finalize = commands.add_parser("finalize", help="cleaned hold.blend -> finished hold")
    finalize.add_argument("hold_id")
    finalize.set_defaults(run=cmd_finalize)

    color = commands.add_parser("add-color", help="add a 360 sheet in another colour")
    color.add_argument("hold_id")
    color.add_argument("color", help="hex colour, for example FF8800")
    color.set_defaults(run=cmd_add_color)

    validate = commands.add_parser("validate", help="check a hold against the dataset layout")
    validate.add_argument("hold_id")
    validate.set_defaults(run=cmd_validate)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.run(args)
    except (DigitizerError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
