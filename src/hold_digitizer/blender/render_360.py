"""Runs inside Blender: render views all around a GLB, looking slightly down on it.

blender --background --python render_360.py -- <hold.glb> <out-dir> <views> <size> [texture.png]

With a texture given, it replaces the colour texture of the hold.
"""

import math
import os
import sys

import bpy
from mathutils import Vector

glb_path, output_dir, views, size, *texture = sys.argv[sys.argv.index("--") + 1 :]
views, size = int(views), int(size)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb_path)
scene = bpy.context.scene
bpy.context.view_layer.update()

if texture:
    replacement = bpy.data.images.load(texture[0])
    for material in bpy.data.materials:
        for node in material.node_tree.nodes if material.use_nodes else ():
            if node.type != "BSDF_PRINCIPLED":
                continue
            for link in node.inputs["Base Color"].links:
                if link.from_node.type == "TEX_IMAGE":
                    link.from_node.image = replacement

corners = [
    o.matrix_world @ Vector(c) for o in scene.objects if o.type == "MESH" for c in o.bound_box
]
low = Vector(min(c[i] for c in corners) for i in range(3))
high = Vector(max(c[i] for c in corners) for i in range(3))
center = (low + high) / 2
radius = max(high - low) * 1.5

camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
camera.data.clip_start = radius / 1000
scene.collection.objects.link(camera)
scene.camera = camera

# Even white light all around, and no colour grading, so colours match the texture.
world = bpy.data.worlds.new("World")
world.use_nodes = True
background = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
background.inputs["Color"].default_value = (1, 1, 1, 1)
scene.world = world
scene.view_settings.view_transform = "Standard"

try:
    scene.render.engine = "BLENDER_EEVEE_NEXT"  # Blender 4.2 to 4.5
except TypeError:
    scene.render.engine = "BLENDER_EEVEE"  # Blender 5
scene.render.film_transparent = True
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.resolution_x = scene.render.resolution_y = size
scene.render.resolution_percentage = 100

elevation = math.radians(30)
for index in range(views):
    angle = 2 * math.pi * index / views
    offset = Vector((math.cos(angle), math.sin(angle), math.tan(elevation))) * radius
    camera.location = center + offset
    camera.rotation_euler = (-offset).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = os.path.join(output_dir, f"view_{index:03d}.png")
    bpy.ops.render.render(write_still=True)
