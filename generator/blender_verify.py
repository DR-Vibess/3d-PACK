"""Headless Blender 4.x verification & preview renderer for DR-Vibess 3D-PACK.

Usage:
    blender --background --python generator/blender_verify.py -- \
        --models models/monsters/flying/mon_0201_*.glb models/animals/... \
        --render-out /tmp/preview.png
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def _parse_args() -> dict:
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    out = {"models": [], "render_out": "", "report_out": ""}
    mode = None
    for a in argv:
        if a == "--models":
            mode = "models"
        elif a == "--render-out":
            mode = "render_out"
        elif a == "--report-out":
            mode = "report_out"
        elif mode == "models":
            out["models"].append(a)
        elif mode == "render_out":
            out["render_out"] = a
            mode = None
        elif mode == "report_out":
            out["report_out"] = a
            mode = None
    return out


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def inspect_glb(glb_path: str) -> dict:
    clear_scene()
    bpy.ops.import_scene.gltf(filepath=glb_path)
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    total_verts = sum(len(o.data.vertices) for o in meshes)
    total_tris = sum(sum(max(0, len(p.vertices) - 2) for p in o.data.polygons) for o in meshes)
    mats = {m.name for o in meshes for m in o.data.materials if m}
    anims = len(bpy.data.actions)

    # World bbox
    min_z = float("inf")
    max_z = float("-inf")
    min_x = float("inf")
    max_x = float("-inf")
    for o in meshes:
        for corner in o.bound_box:
            wc = o.matrix_world @ Vector(corner)
            min_z = min(min_z, wc.z)
            max_z = max(max_z, wc.z)
            min_x = min(min_x, wc.x)
            max_x = max(max_x, wc.x)

    return {
        "file": Path(glb_path).name,
        "mesh_objects": len(meshes),
        "vertices": total_verts,
        "triangles": total_tris,
        "materials": sorted(mats),
        "actions": anims,
        "blender_height_m": round(max_z - min_z, 4) if meshes else 0.0,
        "blender_min_z": round(min_z, 4) if meshes else 0.0,
        "ok": len(meshes) > 0 and total_tris > 0 and abs(min_z) < 0.15,
    }


def render_showcase(glb_paths: list[str], out_png: str) -> None:
    """Import multiple models side-by-side and render a studio showcase PNG via Cycles CPU."""
    clear_scene()
    spacing = 5.2
    offset_x = -spacing * (len(glb_paths) - 1) * 0.5
    max_h = 1.0

    for idx, p in enumerate(glb_paths):
        before = set(bpy.context.scene.objects)
        bpy.ops.import_scene.gltf(filepath=p)
        added = [o for o in bpy.context.scene.objects if o not in before]
        roots = [o for o in added if o.parent is None]
        for r in roots:
            r.location.x += offset_x + idx * spacing
        for o in added:
            if o.type == "MESH":
                for c in o.bound_box:
                    wc = o.matrix_world @ Vector(c)
                    max_h = max(max_h, wc.z)

    # Studio ground plane
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, 0))
    ground = bpy.context.active_object
    gm = bpy.data.materials.new("Ground")
    gm.use_nodes = True
    bsdf = gm.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.08, 0.10, 0.13, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.85
    ground.data.materials.append(gm)

    # World background
    world = bpy.data.worlds.new("StudioWorld")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.05, 0.065, 0.09, 1.0)
        bg.inputs["Strength"].default_value = 0.9

    # 3-point lighting
    for name, loc, energy, color in [
        ("Key", (10.0, -14.0, 14.0), 1400.0, (1.0, 0.96, 0.88)),
        ("Fill", (-12.0, -10.0, 8.5), 650.0, (0.72, 0.86, 1.0)),
        ("Rim", (0.0, 12.0, 10.0), 900.0, (0.85, 0.95, 1.0)),
    ]:
        ldata = bpy.data.lights.new(name, type="AREA")
        ldata.energy = energy
        ldata.size = 7.0
        ldata.color = color
        lobj = bpy.data.objects.new(name, ldata)
        bpy.context.collection.objects.link(lobj)
        lobj.location = loc
        direction = Vector((0, 0, max_h * 0.45)) - lobj.location
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    # Camera
    dist = max(18.0, len(glb_paths) * 4.55)
    cdata = bpy.data.cameras.new("Cam")
    cdata.lens = 38
    cobj = bpy.data.objects.new("Cam", cdata)
    bpy.context.collection.objects.link(cobj)
    cobj.location = (0.0, -dist, max_h * 0.72 + 2.2)
    direction = Vector((0, 0, max_h * 0.34)) - cobj.location
    cobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cobj

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = False
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 640
    scene.render.filepath = out_png
    bpy.ops.render.render(write_still=True)


def main() -> None:
    args = _parse_args()
    reports = []
    for p in args["models"]:
        try:
            reports.append(inspect_glb(p))
        except Exception as exc:
            reports.append({"file": Path(p).name, "ok": False, "error": str(exc)})
    if args["report_out"]:
        Path(args["report_out"]).write_text(json.dumps(reports, indent=2), encoding="utf-8")
    else:
        print(json.dumps(reports, indent=2))
    if args["render_out"] and args["models"]:
        render_showcase(args["models"][:6], args["render_out"])


if __name__ == "__main__":
    main()
