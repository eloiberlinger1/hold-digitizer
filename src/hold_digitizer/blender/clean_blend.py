"""Runs inside Blender: save a copy of the open file without any local folder paths.

blender --background <in.blend> --python clean_blend.py -- <out.blend>

Blender stores the home folder, the file's own path and the path of every packed image. Finished
holds are public, so none of that may stay in them.
"""

import os
import sys
import tempfile

import bpy

output = sys.argv[sys.argv.index("--") + 1]

# Clearing a packed image's path leaves part of the old one in the file, so reload each image
# from a neutral folder instead.
with tempfile.TemporaryDirectory(dir="/tmp") as neutral:
    for index, old in enumerate(list(bpy.data.images)):
        if old.source != "FILE":
            continue
        if old.packed_file:
            data = old.packed_file.data
        else:
            source = bpy.path.abspath(old.filepath)
            if not os.path.isfile(source):
                bpy.data.images.remove(old)  # nothing to show: the picture itself is gone
                continue
            with open(source, "rb") as handle:
                data = handle.read()
        path = os.path.join(neutral, f"texture{index or ''}.png")
        with open(path, "wb") as handle:
            handle.write(data)
        name, color_space = old.name, old.colorspace_settings.name
        new = bpy.data.images.load(path)
        new.colorspace_settings.name = color_space
        new.pack()
        old.user_remap(new)
        bpy.data.images.remove(old)
        new.name = name

for scene in bpy.data.scenes:
    scene.render.filepath = "//"
    scene.render.bake.filepath = "//"

# Unlike a normal save, this leaves out the window layout, which also contains paths.
scenes = set(bpy.data.scenes)
bpy.data.libraries.write(output, scenes, compress=False)
with open(output, "rb") as handle:
    if os.path.expanduser("~").encode() in handle.read():
        os.remove(output)
        raise SystemExit(
            "hold.blend still contains the path of your home folder. Look for it in custom "
            "properties, brushes and file paths, remove it, save, and try again."
        )
bpy.data.libraries.write(output, scenes, compress=True)
