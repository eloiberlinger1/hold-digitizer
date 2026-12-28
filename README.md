# hold-digitizer

Turn photos of a climbing hold into a 3D model ready for the
[SetRsoft climbing-holds dataset](https://huggingface.co/datasets/setrsoft/climbing-holds).

```text
photos ──► generate ──► clean up in Blender ──► finalize ──► dataset folder
           automatic    by hand, for now        automatic
```

## Requirements

- A Mac with macOS 14 or newer that supports Apple Object Capture (any Apple silicon Mac).
  Other systems are not supported yet, see the [roadmap](docs/roadmap.md).
- Xcode or its command line tools: `xcode-select --install`
- [Blender](https://www.blender.org/download/) 4.2 or newer (tested with 4.5)
- pngquant: `brew install pngquant`
- Python 3.10 or newer. Check with `python3 --version`: the one that comes with macOS is older.
  `brew install python` installs a current one

## Install

```bash
git clone https://github.com/eloiberlinger1/hold-digitizer.git
cd hold-digitizer
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
hold-digitizer doctor
```

`doctor` tells you what is missing. No account, API key or database is needed. Optional settings,
such as the copyright text written into each model, are listed in [.env.example](.env.example):

```bash
cp .env.example .env
```

## Digitize a hold

1. **Take the photos** and measure the hold: [photo guide](docs/photo-guide.md).
   Put the photos of one hold in one folder, for example `~/scans/blue-jug`.

2. **Generate the raw model.** Use a free ID from the dataset.

   ```bash
   hold-digitizer generate ~/scans/blue-jug --hold-id 31 --type jug --manufacturer Volx
   ```

   If the default settings fail, it retries with settings for plain, smooth holds.

3. **Clean up `holds/0000000031/hold.blend` in Blender** and save it:
   [clean-up checklist](docs/blender-cleanup.md).

4. **Finalize.** This rebuilds the GLB, texture, colour and 360° sheet from your cleaned file,
   and warns about clean-up steps that look forgotten. Run it as often as you like.

   ```bash
   hold-digitizer finalize 31
   ```

The result in `holds/0000000031/` has the [dataset's layout](docs/output-format.md).

### Other commands

| Command | What it does |
|---|---|
| `hold-digitizer validate 31` | Checks a hold folder against the dataset layout |
| `hold-digitizer add-color 31 FF8800` | Adds a 360° sheet in another colour the hold is sold in |
| `hold-digitizer generate … --overwrite` | Redoes the model of a hold. Its metadata and votes are kept, and the previous version moves to `work/` |

## Where files go

| Folder | Content |
|---|---|
| `holds/` | Finished holds, one folder per ID |
| `work/` | Every raw scan, the logs and replaced versions. Nothing here is deleted automatically |

Git ignores both, along with all photos and 3D files. **iPhone photos contain the GPS position
where they were taken**, so never commit or publish the originals as they are.

## Development

```bash
pip install -e ".[dev]"
pytest
ruff check . && ruff format --check .
```

| Path | Content |
|---|---|
| `src/hold_digitizer/` | The command-line tool |
| `src/hold_digitizer/engines/` | 3D generation engines ([adding one](docs/roadmap.md#adding-an-engine)) |
| `src/hold_digitizer/blender/` | Scripts that run inside Blender |
| `swift/HoldPhotogrammetry/` | Small Swift tool around Apple Object Capture |
