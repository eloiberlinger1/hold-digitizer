"""Runs inside Blender: check a hold.blend and export its visible mesh as GLB.

blender --background <hold.blend> --python export_glb.py -- <out.glb> <report.json> <copyright>
"""

import json
import sys

import bpy
from mathutils import Vector

glb_path, report_path, copyright_text = sys.argv[sys.argv.index("--") + 1 :]


def finish(report):
    with open(report_path, "w", encoding="utf-8") as handle:
        json.dump(report, handle)


meshes = [o for o in bpy.context.scene.objects if o.type == "MESH" and o.visible_get()]
if len(meshes) != 1:
    names = ", ".join(o.name for o in meshes) or "none"
    finish({"error": f"hold.blend must have exactly one visible mesh, found: {names}"})
    sys.exit(0)

hold = meshes[0]
evaluated = hold.evaluated_get(bpy.context.evaluated_depsgraph_get())
mesh = evaluated.to_mesh()
mesh.calc_loop_triangles()
points = [hold.matrix_world @ v.co for v in mesh.vertices]
if not points:
    finish({"error": "the hold mesh is empty"})
    sys.exit(0)
low = Vector(min(p[i] for p in points) for i in range(3))
high = Vector(max(p[i] for p in points) for i in range(3))
report = {
    "triangles": len(mesh.loop_triangles),
    "size": list(high - low),
    "min_z": low.z,
    "origin": list(hold.matrix_world.translation),
    "has_parent": hold.parent is not None,
}
evaluated.to_mesh_clear()

options = {"export_copyright": copyright_text} if copyright_text else {}
bpy.ops.export_scene.gltf(
    filepath=glb_path,
    export_format="GLB",
    use_visible=True,
    export_apply=True,
    export_animations=False,
    export_cameras=False,
    export_lights=False,
    **options,
)
finish(report)
