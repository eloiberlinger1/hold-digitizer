# Output format

Each hold is a folder with the layout of
[setrsoft/climbing-holds](https://huggingface.co/datasets/setrsoft/climbing-holds).
Other programs read these files, including the SetRsoft app and the dataset hub, so treat any
change to this format as a breaking change.

```text
holds/0000000031/        10-digit hold ID
├── hold.glb             web-ready model, texture included
├── hold.blend           editable source, texture included
├── texture.png          colour texture, at most 2048 x 2048
├── metadata.json
├── votes.json           [] for a new hold; filled in by the dataset hub
└── 360/
    └── 24537e.png       one sheet per colour
```

The dataset also allows an `images/` folder. This tool never creates it, because photos can contain
GPS positions.

`finalize` removes the local folder paths that Blender stores in `hold.blend`, because finished holds
are public. Opening and saving the file in Blender puts them back, so always run `finalize` last.

## 360° sheet

- The name is the colour in lowercase hex, without `#`. One sheet matches `color_of_scan`; the others
  match `available_colors`.
- One 3072 x 3072 PNG with a transparent background: 36 views of 512 x 512, in 6 rows of 6.
- Views read left to right, then top to bottom, 10° apart.

## metadata.json

| Key | Set by the tool | Edit by hand |
|---|---|---|
| `id`, `hold_id` | from `--hold-id` | no |
| `created_at`, `last_update` | Unix time in seconds | no |
| `timezone_offset` | from your Mac, e.g. `+01:00` | no |
| `type`, `manufacturer`, `model`, `size` | from options, else `unknown` | yes |
| `color_of_scan` | average colour of the model's surface, e.g. `#24537E` | no |
| `available_colors` | by `add-color`; `finalize` renders a sheet for each | yes |
| `status` | see below | if needed |
| `labels`, `note`, `text` | empty | yes |

`type` is one of `jug`, `crimp`, `sloper`, `pinch`, `volume`, `unknown`.

`status` is `to_clean` after `generate`. After `finalize` it is `to_identify` if the manufacturer or
model is unknown, otherwise empty.

## Coming from the old pipeline

The old scripts used other names. Programs that read the old folders need these changes:

| Old | Now |
|---|---|
| `<id>.glb`, `<id>.blend` | `hold.glb`, `hold.blend` |
| `<id>tex0.png` | `texture.png` |
| `360/<hex>.zip` with 36 images | `360/<hex>.png`, one sheet |
| `<id>.obj`, `.mtl`, normal and AO textures | only in `work/` |
| `original_pictures/` | not copied; your photo folder is left as it is |
| PostgreSQL table `holds_types` | `metadata.json` |
