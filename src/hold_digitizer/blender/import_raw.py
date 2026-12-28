"""Runs inside Blender: raw OBJ + texture -> .blend file. Run clean_blend.py on the result.

blender --background --factory-startup --python import_raw.py -- <raw.obj> <texture.png> <out.blend>
"""

import sys

import bpy

obj_path, texture_path, blend_path = sys.argv[sys.argv.index("--") + 1 :]

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=obj_path)
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
if not meshes:
    raise SystemExit("The raw model contains no mesh")

image = bpy.data.images.load(texture_path)
image.name = "texture"
image.pack()

# One plain material using only the colour texture, like the holds in the dataset.
material = bpy.data.materials.new("hold")
material.use_nodes = True
nodes = material.node_tree.nodes
shader = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
shader.inputs["Metallic"].default_value = 0.0
texture_node = nodes.new("ShaderNodeTexImage")
texture_node.image = image
texture_node.location = (shader.location.x - 300, shader.location.y)
material.node_tree.links.new(texture_node.outputs["Color"], shader.inputs["Base Color"])

for index, mesh in enumerate(meshes):
    mesh.name = "hold" if index == 0 else f"hold.{index:03d}"
    mesh.data.materials.clear()
    mesh.data.materials.append(material)

# Drop the materials and images that came with the OBJ.
bpy.ops.outliner.orphans_purge(do_recursive=True)
bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=True)
