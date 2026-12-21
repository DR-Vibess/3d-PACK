"""Articulated procedural 3D character & creature rig builders.

Builds distinct, stylized low-poly game assets with named glTF scene-graph
nodes, PBR materials, silhouettes tailored to every species/archetype, and
lightweight embedded Idle animation clips.
"""

from __future__ import annotations

import math
import random
from typing import Dict, List, Tuple

from catalog_data import hex_to_rgb, hex_to_rgba
from gltf_writer import AnimationClip, AnimTrack, MaterialDef, NodeDef, euler_to_quat
from mesh_builder import MeshBucket, make_node


def _make_materials(entry: dict) -> List[MaterialDef]:
    """Create 6 cohesive PBR materials indexed 0..5 for any character."""
    c = entry["colors"]
    bp = entry["body_plan"]
    var = entry["variant"]

    is_metal_primary = var in ("robot", "mech_golem", "armored")
    is_sleek = var in ("android",)
    is_shiny_bug = bp == "insect"
    is_wet = bp == "aquatic"

    em = hex_to_rgb(c["emissive"]) if c["emissive"] != "#000000" else (0.0, 0.0, 0.0)
    em_strength = 0.85 if any(v > 0 for v in em) else 0.0

    m0 = MaterialDef(
        name="Primary",
        base_color=hex_to_rgba(c["primary"]),
        metallic=0.72 if is_metal_primary else (0.45 if is_sleek else (0.28 if is_shiny_bug else 0.04)),
        roughness=0.28 if is_metal_primary else (0.30 if (is_sleek or is_wet) else (0.38 if is_shiny_bug else 0.72)),
    )
    m1 = MaterialDef(
        name="Secondary",
        base_color=hex_to_rgba(c["secondary"]),
        metallic=0.45 if var in ("robot", "android", "medieval") else 0.05,
        roughness=0.38 if var in ("robot", "android", "medieval") else 0.78,
    )
    m2 = MaterialDef(
        name="Accent",
        base_color=hex_to_rgba(c["accent"]),
        metallic=0.58 if var in ("medieval", "robot", "android") else 0.12,
        roughness=0.32 if var in ("medieval", "robot", "android") else 0.55,
        double_sided=True,
    )
    m3 = MaterialDef(
        name="Detail",
        base_color=hex_to_rgba(c["detail"]),
        metallic=0.25 if var in ("robot", "modern") else 0.02,
        roughness=0.55 if var in ("robot", "modern") else 0.80,
    )
    m4 = MaterialDef(
        name="Emissive",
        base_color=hex_to_rgba(c["emissive"] if em_strength > 0 else c["accent"]),
        metallic=0.1,
        roughness=0.2,
        emissive=(em[0] * em_strength, em[1] * em_strength, em[2] * em_strength),
        double_sided=True,
    )
    m5 = MaterialDef(
        name="DarkEye",
        base_color=(0.06, 0.07, 0.09, 1.0),
        metallic=0.2,
        roughness=0.14,
    )
    return [m0, m1, m2, m3, m4, m5]


def _scale_node_uniform(root: NodeDef, target_height: float) -> None:
    """Scale root uniformly so total Y height matches target_height."""
    from gltf_writer import compute_bounds

    bmin, bmax = compute_bounds(root)
    h = float(bmax[1] - bmin[1])
    if h > 1e-4:
        s = target_height / h
        root.scale = (s, s, s)


def _sin_bob_track(node_name: str, base_pos: Tuple[float, float, float], amp: float, dur: float = 2.4) -> AnimTrack:
    steps = 8
    times = [round(dur * i / steps, 4) for i in range(steps + 1)]
    vals = [
        (base_pos[0], round(base_pos[1] + math.sin(2.0 * math.pi * i / steps) * amp, 5), base_pos[2])
        for i in range(steps + 1)
    ]
    return AnimTrack(node_name=node_name, path="translation", times=times, values=vals)


def _sin_rot_track(
    node_name: str,
    axis: str,
    amp: float,
    base_euler: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    phase: float = 0.0,
    dur: float = 2.4,
) -> AnimTrack:
    steps = 8
    times = [round(dur * i / steps, 4) for i in range(steps + 1)]
    vals = []
    for i in range(steps + 1):
        a = math.sin(2.0 * math.pi * i / steps + phase) * amp
        rx, ry, rz = base_euler
        if axis == "x":
            rx += a
        elif axis == "y":
            ry += a
        else:
            rz += a
        vals.append(euler_to_quat(rx, ry, rz))
    return AnimTrack(node_name=node_name, path="rotation", times=times, values=vals)


# ==============================================================================
# 1) HUMANOID BUILDER (Caveman, Medieval, Robot, Android, Kemonomimi, Modern/Camera)
# ==============================================================================

def _build_weapon(arm_b: MeshBucket, weapon: str, y_hand: float) -> None:
    if weapon == "none":
        return
    if weapon == "club":
        arm_b.add_cylinder(0.032, 0.068, 0.62, 1, pos=(0, y_hand - 0.02, 0.24), rot=(math.pi * 0.42, 0, 0), seg=7)
        arm_b.add_sphere((0.08, 0.09, 0.08), 1, pos=(0, y_hand + 0.06, 0.48), seg=7, rings=5, flat=True)
    elif weapon == "spear":
        arm_b.add_cylinder(0.022, 0.022, 1.45, 1, pos=(0, y_hand + 0.12, 0.18), rot=(math.pi * 0.12, 0, 0), seg=6)
        arm_b.add_cone(0.055, 0.24, 2, pos=(0, y_hand + 0.86, 0.46), rot=(math.pi * 0.12, 0, 0), seg=4)
    elif weapon in ("stone_axe", "axe"):
        arm_b.add_cylinder(0.025, 0.028, 0.92, 1, pos=(0, y_hand + 0.08, 0.22), rot=(math.pi * 0.28, 0, 0), seg=6)
        arm_b.add_extruded_poly(
            [(0.0, 0.0), (0.20, 0.14), (0.22, -0.06), (0.14, -0.16), (0.0, -0.08)],
            0.05,
            2,
            pos=(0.0, y_hand + 0.26, 0.50),
            rot=(0.0, math.pi * 0.5, 0.0),
        )
    elif weapon in ("sword", "shield_sword", "katana", "katana_neon", "energy_blade"):
        blade_mat = 4 if weapon in ("katana_neon", "energy_blade") else 0
        blen = 0.86 if "katana" in weapon else 0.72
        bwid = 0.032 if "katana" in weapon else 0.052
        arm_b.add_cylinder(0.022, 0.024, 0.22, 3, pos=(0, y_hand, 0.06), rot=(math.pi * 0.35, 0, 0), seg=6)
        arm_b.add_box((0.18, 0.04, 0.05), 2, pos=(0, y_hand + 0.05, 0.14), rot=(math.pi * 0.35, 0, 0))
        arm_b.add_box((bwid, blen, 0.022), blade_mat, pos=(0, y_hand + 0.22, 0.44), rot=(math.pi * 0.35, 0, 0), taper_top=(0.25, 0.5))
    elif weapon == "halberd":
        arm_b.add_cylinder(0.024, 0.024, 1.65, 1, pos=(0, y_hand + 0.18, 0.12), rot=(math.pi * 0.08, 0, 0), seg=6)
        arm_b.add_cone(0.045, 0.28, 2, pos=(0, y_hand + 1.05, 0.34), rot=(math.pi * 0.08, 0, 0), seg=4)
        arm_b.add_extruded_poly([(0, 0), (0.20, 0.10), (0.16, -0.14), (0, -0.08)], 0.04, 0, pos=(0, y_hand + 0.86, 0.28), rot=(0, math.pi * 0.5, 0))
    elif weapon == "staff":
        arm_b.add_cylinder(0.022, 0.026, 1.48, 1, pos=(0, y_hand + 0.12, 0.15), rot=(math.pi * 0.1, 0, 0), seg=7)
        arm_b.add_torus(0.09, 0.022, 2, pos=(0, y_hand + 0.88, 0.38), rot=(math.pi * 0.1, 0, 0), major_seg=10, minor_seg=5)
        arm_b.add_sphere(0.055, 4, pos=(0, y_hand + 0.88, 0.38), seg=8, rings=6)
    elif weapon == "plasma_rifle":
        arm_b.add_box((0.08, 0.12, 0.58), 1, pos=(0, y_hand + 0.02, 0.26))
        arm_b.add_box((0.05, 0.05, 0.30), 4, pos=(0, y_hand + 0.04, 0.56))
    elif weapon == "spear_tech":
        arm_b.add_cylinder(0.022, 0.022, 1.5, 1, pos=(0, y_hand + 0.15, 0.14), rot=(math.pi * 0.12, 0, 0), seg=6)
        arm_b.add_cone(0.05, 0.32, 4, pos=(0, y_hand + 0.92, 0.42), rot=(math.pi * 0.12, 0, 0), seg=4)
    elif weapon == "data_tablet":
        arm_b.add_box((0.20, 0.15, 0.02), 1, pos=(0, y_hand + 0.05, 0.18), rot=(-0.4, 0, 0))
        arm_b.add_box((0.16, 0.11, 0.024), 4, pos=(0, y_hand + 0.05, 0.18), rot=(-0.4, 0, 0))
    elif weapon == "lantern":
        arm_b.add_cylinder(0.015, 0.015, 0.18, 3, pos=(0, y_hand - 0.05, 0.14), seg=5)
        arm_b.add_box((0.11, 0.14, 0.11), 4, pos=(0, y_hand - 0.16, 0.14))
    elif weapon == "camera_rig":
        arm_b.add_box((0.14, 0.12, 0.20), 1, pos=(0, y_hand + 0.02, 0.22))
        arm_b.add_cylinder(0.045, 0.055, 0.14, 0, pos=(0, y_hand + 0.02, 0.36), rot=(math.pi * 0.5, 0, 0), seg=10)
    elif weapon in ("wrench_arm", "backpack_tool"):
        arm_b.add_cylinder(0.025, 0.025, 0.48, 2, pos=(0, y_hand + 0.06, 0.20), rot=(math.pi * 0.35, 0, 0), seg=6)
        arm_b.add_torus(0.06, 0.02, 0, pos=(0, y_hand + 0.20, 0.38), rot=(math.pi * 0.35, math.pi * 0.5, 0), major_seg=8, minor_seg=5)


def _build_headgear(head_b: MeshBucket, headgear: str, variant: str, r_head: float, rng: random.Random) -> None:
    if headgear == "camera_head":
        # Iconic cinema/DSLR camera head with lens barrel, flash, and REC tally light
        head_b.add_box((0.36, 0.27, 0.28), 0, pos=(0, r_head + 0.02, 0.0))
        head_b.add_box((0.30, 0.18, 0.04), 4, pos=(0, r_head + 0.02, -0.135))  # viewfinder LCD screen on back
        # Telescoping lens barrel facing +Z
        head_b.add_cylinder(0.115, 0.105, 0.16, 1, pos=(0, r_head + 0.01, 0.20), rot=(math.pi * 0.5, 0, 0), seg=14, flat=False)
        head_b.add_cylinder(0.095, 0.095, 0.08, 2, pos=(0, r_head + 0.01, 0.28), rot=(math.pi * 0.5, 0, 0), seg=14, flat=False)
        head_b.add_sphere((0.08, 0.08, 0.04), 5, pos=(0, r_head + 0.01, 0.31), seg=12, rings=6)  # glossy lens glass
        # Flash / hotshoe dome + red REC light
        head_b.add_box((0.14, 0.075, 0.10), 2, pos=(0, r_head + 0.18, 0.04))
        head_b.add_sphere(0.028, 4, pos=(0.13, r_head + 0.12, 0.13), seg=7, rings=5)
        # Side focus knob & shutter button
        head_b.add_cylinder(0.04, 0.04, 0.05, 2, pos=(-0.20, r_head + 0.02, 0.02), rot=(0, 0, math.pi * 0.5), seg=8)
        return
    if headgear == "cinema_cam":
        head_b.add_box((0.28, 0.26, 0.44), 0, pos=(0, r_head + 0.04, -0.02))
        head_b.add_cylinder(0.11, 0.11, 0.08, 1, pos=(0, r_head + 0.22, -0.10), rot=(0, 0, math.pi * 0.5), seg=12)  # film reel 1
        head_b.add_cylinder(0.11, 0.11, 0.08, 1, pos=(0, r_head + 0.22, 0.08), rot=(0, 0, math.pi * 0.5), seg=12)  # film reel 2
        head_b.add_box((0.20, 0.16, 0.14), 1, pos=(0, r_head + 0.04, 0.25), taper_bot=(0.8, 0.8))  # matte box
        head_b.add_sphere((0.075, 0.075, 0.04), 5, pos=(0, r_head + 0.04, 0.28), seg=10, rings=5)
        head_b.add_sphere(0.03, 4, pos=(0.11, r_head + 0.14, 0.18), seg=7, rings=5)
        return
    if headgear == "tv_head":
        head_b.add_box((0.38, 0.31, 0.28), 0, pos=(0, r_head + 0.04, 0.0))
        head_b.add_box((0.28, 0.20, 0.04), 4, pos=(-0.02, r_head + 0.04, 0.135))
        head_b.add_cylinder(0.02, 0.02, 0.04, 2, pos=(0.15, r_head + 0.10, 0.14), rot=(math.pi * 0.5, 0, 0), seg=6)
        head_b.add_cylinder(0.02, 0.02, 0.04, 2, pos=(0.15, r_head + 0.02, 0.14), rot=(math.pi * 0.5, 0, 0), seg=6)
        # Bunny-ear antennas
        head_b.add_cylinder(0.008, 0.005, 0.26, 2, pos=(-0.08, r_head + 0.29, 0.0), rot=(0, 0, 0.35), seg=5)
        head_b.add_cylinder(0.008, 0.005, 0.26, 2, pos=(0.08, r_head + 0.29, 0.0), rot=(0, 0, -0.35), seg=5)
        return

    # Base rounded head
    head_shape = (r_head * 0.94, r_head * 1.04, r_head * 0.96)
    if headgear == "box_head":
        head_b.add_box((r_head * 1.85, r_head * 1.75, r_head * 1.65), 0, pos=(0, r_head, 0))
        head_b.add_box((r_head * 1.4, r_head * 0.42, 0.05), 4, pos=(0, r_head * 1.05, r_head * 0.82))
        head_b.add_cylinder(0.014, 0.008, 0.24, 2, pos=(0, r_head * 2.1, 0), seg=5)
        head_b.add_sphere(0.032, 4, pos=(0, r_head * 2.25, 0), seg=6, rings=4)
        return
    if headgear == "dome_head":
        head_b.add_sphere((r_head * 1.08, r_head * 1.08, r_head * 1.08), 0, pos=(0, r_head, 0), seg=12, rings=8)
        head_b.add_box((r_head * 1.4, r_head * 0.34, 0.08), 4, pos=(0, r_head * 1.08, r_head * 0.94))
        return
    if headgear == "twin_optic":
        head_b.add_box((r_head * 1.7, r_head * 1.35, r_head * 1.5), 0, pos=(0, r_head, 0))
        head_b.add_cylinder(0.068, 0.068, 0.14, 4, pos=(-0.08, r_head * 1.05, r_head * 0.78), rot=(math.pi * 0.5, 0, 0), seg=10)
        head_b.add_cylinder(0.05, 0.05, 0.14, 4, pos=(0.085, r_head * 1.05, r_head * 0.78), rot=(math.pi * 0.5, 0, 0), seg=10)
        head_b.add_cylinder(0.015, 0.008, 0.28, 2, pos=(-0.12, r_head * 2.0, -0.02), seg=5)
        return

    # Standard face/head skin
    skin_mat = 3 if variant in ("caveman", "medieval", "android", "kemonomimi", "modern") else 0
    head_b.add_sphere(head_shape, skin_mat, pos=(0, r_head, 0), seg=12, rings=8)
    # Eyes (either glowing visor or cute stylized eyes)
    if headgear in ("cyber_visor", "visor_helm", "oni_mech", "antenna_head"):
        head_b.add_box((r_head * 1.58, 0.07, 0.10), 4, pos=(0, r_head * 1.08, r_head * 0.76))
    elif headgear == "knight_helm":
        head_b.add_sphere((r_head * 1.12, r_head * 1.16, r_head * 1.12), 0, pos=(0, r_head + 0.01, 0), seg=10, rings=7, flat=True)
        head_b.add_box((r_head * 1.25, 0.045, 0.06), 5, pos=(0, r_head * 1.06, r_head * 1.05))
        head_b.add_box((0.05, 0.12, 0.28), 2, pos=(0, r_head * 2.15, -0.02))  # plume crest
        return
    else:
        head_b.add_sphere(0.028, 5, pos=(-0.062, r_head * 1.04, r_head * 0.86), seg=7, rings=5)
        head_b.add_sphere(0.028, 5, pos=(0.062, r_head * 1.04, r_head * 0.86), seg=7, rings=5)

    # Hair / Helm / Ears / Horns
    if headgear in ("messy_hair", "hair_modern", "sleek_hair"):
        head_b.add_sphere((r_head * 1.06, r_head * 0.78, r_head * 1.06), 1, pos=(0, r_head * 1.38, -0.02), seg=10, rings=6, flat=True)
        if headgear == "messy_hair":
            for ox, oy, oz, rz in [(-0.12, 1.55, -0.04, 0.6), (0.12, 1.55, -0.02, -0.6), (0, 1.72, -0.08, 0.1)]:
                head_b.add_cone(0.075, 0.16, 1, pos=(ox, r_head * oy, oz), rot=(-0.25, 0, rz), seg=5)
    elif headgear == "bone_crown":
        head_b.add_torus(r_head * 0.96, 0.025, 2, pos=(0, r_head * 1.62, 0), major_seg=12, minor_seg=5)
        for s in (-1, 1):
            head_b.add_cone(0.036, 0.20, 2, pos=(s * r_head * 0.88, r_head * 1.85, 0.04), rot=(0.2, 0, -s * 0.5), seg=6)
    elif headgear == "fur_hood":
        head_b.add_sphere((r_head * 1.18, r_head * 1.12, r_head * 1.14), 1, pos=(0, r_head * 1.18, -0.06), seg=10, rings=7, flat=True)
    elif headgear == "skull_mask":
        head_b.add_box((r_head * 1.35, r_head * 0.95, 0.10), 2, pos=(0, r_head * 1.22, r_head * 0.76))
        for s in (-1, 1):
            head_b.add_cone(0.04, 0.24, 2, pos=(s * 0.12, r_head * 1.9, 0.08), rot=(0.3, 0, -s * 0.45), seg=6)
    elif headgear == "feather_band":
        head_b.add_torus(r_head * 0.98, 0.022, 2, pos=(0, r_head * 1.56, 0), major_seg=12, minor_seg=5)
        head_b.add_extruded_poly([(0, 0), (0.045, 0.16), (0, 0.30), (-0.04, 0.16)], 0.02, 2, pos=(0.14, r_head * 1.85, -0.04), rot=(0, 0.2, -0.25))
    elif headgear == "crown":
        head_b.add_cylinder(r_head * 0.88, r_head * 0.96, 0.11, 2, pos=(0, r_head * 1.78, 0), seg=8)
        for i in range(6):
            ang = 2 * math.pi * i / 6
            head_b.add_cone(0.032, 0.10, 2, pos=(math.cos(ang) * r_head * 0.9, r_head * 2.15, math.sin(ang) * r_head * 0.9), seg=4)
    elif headgear == "wizard_hat":
        head_b.add_cylinder(r_head * 1.85, r_head * 1.75, 0.035, 1, pos=(0, r_head * 1.56, 0), seg=10)
        head_b.add_cone(r_head * 1.02, 0.46, 1, pos=(0, r_head * 2.85, -0.04), rot=(-0.22, 0, 0.08), seg=8)
        head_b.add_torus(r_head * 0.96, 0.024, 2, pos=(0, r_head * 1.66, 0), major_seg=10, minor_seg=5)
    elif headgear == "hood":
        head_b.add_sphere((r_head * 1.22, r_head * 1.22, r_head * 1.28), 1, pos=(0, r_head * 1.15, -0.06), seg=9, rings=6, flat=True)
    elif headgear == "plague_mask":
        head_b.add_cylinder(r_head * 1.65, r_head * 1.6, 0.035, 1, pos=(0, r_head * 1.58, 0), seg=10)
        head_b.add_cone(0.065, 0.28, 2, pos=(0, r_head * 0.92, r_head * 1.48), rot=(math.pi * 0.56, 0, 0), seg=6)
    elif headgear == "circlet":
        head_b.add_torus(r_head * 0.98, 0.018, 2, pos=(0, r_head * 1.46, 0), major_seg=12, minor_seg=5)
        head_b.add_sphere(0.036, 4, pos=(0, r_head * 1.52, r_head * 0.98), seg=6, rings=4)
    elif headgear == "halo_ring":
        head_b.add_torus(r_head * 1.28, 0.018, 4, pos=(0, r_head * 2.22, -0.02), rot=(0.15, 0, 0), major_seg=14, minor_seg=5)
    elif headgear == "antenna_head":
        head_b.add_cylinder(0.014, 0.008, 0.28, 2, pos=(0.14, r_head * 2.0, -0.02), rot=(0, 0, -0.18), seg=5)
        head_b.add_sphere(0.03, 4, pos=(0.17, r_head * 2.75, -0.02), seg=6, rings=4)
    elif headgear == "com_earset":
        for s in (-1, 1):
            head_b.add_cylinder(0.055, 0.055, 0.06, 2, pos=(s * (r_head + 0.02), r_head * 1.05, 0), rot=(0, 0, math.pi * 0.5), seg=8)
    elif headgear == "cap":
        head_b.add_sphere((r_head * 1.06, r_head * 0.72, r_head * 1.06), 0, pos=(0, r_head * 1.45, 0), seg=10, rings=6)
        head_b.add_box((r_head * 1.45, 0.028, 0.20), 0, pos=(0, r_head * 1.38, r_head * 1.05))
    elif headgear == "helmet_modern":
        head_b.add_sphere((r_head * 1.14, r_head * 0.85, r_head * 1.16), 2, pos=(0, r_head * 1.40, -0.02), seg=10, rings=6)
    elif headgear == "oni_mech":
        for s in (-1, 1):
            head_b.add_cone(0.038, 0.22, 4, pos=(s * 0.11, r_head * 1.98, 0.04), rot=(0.25, 0, -s * 0.3), seg=6)
    # --- Kemonomimi / Animal-Eared & Horned People ---
    elif headgear in ("cat_ears", "fox_ears", "wolf_ears"):
        eh = 0.22 if headgear == "fox_ears" else (0.19 if headgear == "wolf_ears" else 0.15)
        ew = 0.075 if headgear == "fox_ears" else 0.068
        # Hair cap
        head_b.add_sphere((r_head * 1.06, r_head * 0.80, r_head * 1.06), 1, pos=(0, r_head * 1.38, -0.02), seg=10, rings=6)
        for s in (-1, 1):
            head_b.add_cone(ew, eh, 1, pos=(s * 0.115, r_head * 2.02 + eh * 0.18, 0.0), rot=(0.12, 0, -s * 0.28), seg=4)
            head_b.add_cone(ew * 0.56, eh * 0.68, 2, pos=(s * 0.115, r_head * 2.0 + eh * 0.14, 0.032), rot=(0.12, 0, -s * 0.28), seg=4)
    elif headgear == "bunny_ears":
        head_b.add_sphere((r_head * 1.06, r_head * 0.80, r_head * 1.06), 1, pos=(0, r_head * 1.38, -0.02), seg=10, rings=6)
        for s in (-1, 1):
            head_b.add_capsule(0.046, 0.038, 0.36, 1, pos=(s * 0.088, r_head * 2.7, -0.02), rot=(-0.1, 0, -s * 0.12), seg=8)
            head_b.add_capsule(0.025, 0.02, 0.26, 2, pos=(s * 0.088, r_head * 2.66, 0.028), rot=(-0.1, 0, -s * 0.12), seg=6)
    elif headgear in ("oni_horns", "dragon_horns"):
        head_b.add_sphere((r_head * 1.06, r_head * 0.80, r_head * 1.06), 1, pos=(0, r_head * 1.38, -0.02), seg=10, rings=6)
        for s in (-1, 1):
            if headgear == "oni_horns":
                head_b.add_cone(0.042, 0.24, 2, pos=(s * 0.10, r_head * 2.08, 0.08), rot=(0.35, 0, -s * 0.22), seg=7)
            else:
                pts = [
                    [s * 0.10, r_head * 1.65, 0.02],
                    [s * 0.18, r_head * 2.15, -0.10],
                    [s * 0.22, r_head * 2.65, -0.24],
                ]
                head_b.add_tube(pts, [0.042, 0.030, 0.012], 2, seg=6)
    elif headgear == "antlers":
        head_b.add_sphere((r_head * 1.06, r_head * 0.80, r_head * 1.06), 1, pos=(0, r_head * 1.38, -0.02), seg=10, rings=6)
        for s in (-1, 1):
            head_b.add_tube([[s * 0.09, r_head * 1.68, 0], [s * 0.22, r_head * 2.45, -0.02], [s * 0.30, r_head * 3.1, -0.06]], [0.026, 0.020, 0.010], 2, seg=5)
            head_b.add_tube([[s * 0.20, r_head * 2.38, -0.02], [s * 0.30, r_head * 2.68, 0.12]], [0.018, 0.008], 2, seg=5)
            head_b.add_tube([[s * 0.15, r_head * 2.05, 0.0], [s * 0.28, r_head * 2.25, 0.10]], [0.018, 0.008], 2, seg=5)
    elif headgear == "elf_ears":
        head_b.add_sphere((r_head * 1.06, r_head * 0.80, r_head * 1.06), 1, pos=(0, r_head * 1.38, -0.02), seg=10, rings=6)
        for s in (-1, 1):
            head_b.add_cone(0.036, 0.18, skin_mat, pos=(s * (r_head + 0.06), r_head * 1.08, -0.03), rot=(-0.2, 0, -s * 1.25), seg=5)


def build_humanoid(entry: dict) -> Tuple[NodeDef, List[MaterialDef], AnimationClip]:
    rng = random.Random(entry["seed"])
    mats = _make_materials(entry)
    var = entry["variant"]
    headgear = entry.get("headgear", "hair_modern")
    weapon = entry.get("weapon", "none")
    build = entry.get("build", "standard")

    w_mul = {"slender": 0.86, "standard": 1.0, "athletic": 1.12, "sturdy": 1.25}.get(build, 1.0)
    if var == "robot":
        w_mul *= 1.15

    # Proportions
    leg_h = 0.78
    torso_h = 0.56
    hip_y = leg_h
    chest_w = 0.36 * w_mul
    waist_w = 0.28 * w_mul
    depth = 0.22 * w_mul
    r_head = 0.165

    # Hips & Pelvis
    hips_b = MeshBucket()
    hips_b.add_box((waist_w * 1.06, 0.18, depth * 0.96), 1, pos=(0, 0.04, 0), flat=(var in ("robot", "medieval")))
    hips_b.add_box((waist_w * 1.12, 0.07, depth * 1.04), 2, pos=(0, 0.08, 0))  # belt
    if var == "caveman":
        # Fur loincloth skirt flaps
        hips_b.add_box((waist_w * 1.18, 0.28, depth * 1.08), 0, pos=(0, -0.08, 0), taper_bot=(1.2, 1.15), flat=True)
    elif var in ("medieval", "kemonomimi") and rng.random() > 0.35:
        hips_b.add_cylinder(waist_w * 0.58, waist_w * 0.86, 0.34, 1, pos=(0, -0.14, 0), seg=8, flat=True)

    # Torso
    torso_b = MeshBucket()
    if var == "robot":
        torso_b.add_box((chest_w * 1.16, torso_h, depth * 1.28), 0, pos=(0, torso_h * 0.5, 0), taper_bot=(0.76, 0.82), flat=True)
        torso_b.add_cylinder(0.08, 0.08, 0.08, 4, pos=(0, torso_h * 0.62, depth * 0.66), rot=(math.pi * 0.5, 0, 0), seg=10)  # reactor core
        torso_b.add_box((chest_w * 0.72, torso_h * 0.72, 0.14), 1, pos=(0, torso_h * 0.52, -depth * 0.74))  # booster pack
    else:
        torso_b.add_box((chest_w, torso_h, depth), 0, pos=(0, torso_h * 0.5, 0), taper_bot=(0.76, 0.84), flat=(var == "medieval"))
        if var == "medieval":
            # Armor chest trim + cape
            torso_b.add_box((chest_w * 1.05, torso_h * 0.55, depth * 1.08), 2, pos=(0, torso_h * 0.62, 0.01), taper_bot=(0.82, 0.9), flat=True)
            if rng.random() > 0.3:
                torso_b.add_extruded_poly(
                    [(-chest_w * 0.45, 0.0), (chest_w * 0.45, 0.0), (chest_w * 0.68, -0.92), (-chest_w * 0.68, -0.92)],
                    0.035,
                    1,
                    pos=(0, torso_h * 0.94, -depth * 0.64),
                    rot=(0.14, 0, 0),
                )
        elif var == "caveman":
            # Diagonal fur sash & bone necklace
            torso_b.add_box((chest_w * 0.96, torso_h * 0.78, depth * 1.04), 3, pos=(0, torso_h * 0.46, 0), taper_bot=(0.8, 0.86), flat=False)
            torso_b.add_box((0.14, torso_h * 0.98, depth * 1.16), 0, pos=(-0.06, torso_h * 0.54, 0), rot=(0, 0, -0.42))
            torso_b.add_torus(0.14, 0.025, 2, pos=(0, torso_h * 0.92, 0.02), rot=(0.25, 0, 0), major_seg=10, minor_seg=5)
        elif var == "android":
            # Glowing spine/chest trim
            torso_b.add_box((chest_w * 0.82, 0.04, depth * 1.08), 4, pos=(0, torso_h * 0.72, 0))
            torso_b.add_box((0.04, torso_h * 0.65, depth * 1.06), 4, pos=(0, torso_h * 0.55, 0))
        elif var == "modern":
            # Backpack or jacket lapels
            torso_b.add_box((chest_w * 0.72, torso_h * 0.68, 0.16), 1, pos=(0, torso_h * 0.48, -depth * 0.82))
            torso_b.add_box((0.10, torso_h * 0.86, 0.04), 2, pos=(0, torso_h * 0.48, depth * 0.51))

    # Neck + Head
    neck_b = MeshBucket()
    neck_mat = 1 if var in ("robot", "android") else 3
    neck_b.add_cylinder(0.068, 0.062, 0.12, neck_mat, pos=(0, 0.05, 0), seg=8, flat=False)
    head_b = MeshBucket()
    _build_headgear(head_b, headgear, var, r_head, rng)
    head_node = make_node("Head", head_b, translation=(0.0, 0.10, 0.0))
    neck_node = make_node("Neck", neck_b, translation=(0.0, torso_h, 0.0), children=[head_node])

    # Arms (with pauldrons for knight/robot/android)
    arm_children = []
    shoulder_x = chest_w * 0.58 + 0.04
    for side, sname in ((-1, "L"), (1, "R")):
        ab = MeshBucket()
        if var in ("medieval", "robot", "android"):
            ab.add_sphere((0.105, 0.095, 0.105), 2 if var != "robot" else 1, pos=(side * 0.02, 0.0, 0), seg=8, rings=6, flat=True)
        ab.add_capsule(0.052 * w_mul, 0.062 * w_mul, 0.28, 0 if var != "caveman" else 3, pos=(side * 0.02, -0.16, 0), seg=8, flat=(var == "robot"))
        ab.add_capsule(0.046 * w_mul, 0.052 * w_mul, 0.26, 3 if var != "robot" else 1, pos=(side * 0.03, -0.42, 0.02), rot=(-0.18, 0, 0), seg=8, flat=(var == "robot"))
        hand_mat = 1 if var in ("robot", "medieval") else 3
        ab.add_sphere(0.052 * w_mul, hand_mat, pos=(side * 0.03, -0.57, 0.05), seg=7, rings=5)

        if side == 1 and weapon != "none":
            _build_weapon(ab, weapon, -0.55)
        elif side == -1 and weapon == "shield_sword":
            ab.add_extruded_poly(
                [(-0.20, 0.22), (0.20, 0.22), (0.22, -0.06), (0.0, -0.32), (-0.22, -0.06)],
                0.045,
                2,
                pos=(-0.10, -0.38, 0.14),
                rot=(0.0, -0.35, 0.0),
            )
        arm_children.append(
            make_node(
                f"Arm_{sname}",
                ab,
                translation=(side * shoulder_x, torso_h - 0.07, 0.0),
                rotation=euler_to_quat(0.0, 0.0, side * 0.08),
            )
        )

    torso_children = [neck_node] + arm_children

    # Tail for kemonomimi characters!
    tail_node = None
    if var == "kemonomimi" and headgear in ("cat_ears", "fox_ears", "wolf_ears", "bunny_ears", "dragon_horns"):
        tb = MeshBucket()
        if headgear == "bunny_ears":
            tb.add_sphere(0.11, 1, pos=(0, 0.02, -0.14), seg=8, rings=6)
        elif headgear == "fox_ears":
            tb.add_tube([[0, 0, 0], [0, -0.08, -0.22], [0, 0.06, -0.46], [0, 0.22, -0.54]], [0.06, 0.12, 0.10, 0.03], 1, seg=8)
            tb.add_sphere(0.055, 2, pos=(0, 0.22, -0.54), seg=7, rings=5)
        else:
            tb.add_tube([[0, 0, 0], [0, -0.08, -0.20], [0, 0.05, -0.42], [0, 0.26, -0.46]], [0.038, 0.034, 0.028, 0.022], 1, seg=7)
        tail_node = make_node("Tail_0", tb, translation=(0.0, 0.0, -depth * 0.45))

    torso_node = make_node("Torso", torso_b, translation=(0.0, 0.12, 0.0), children=torso_children)

    # Legs
    leg_children = []
    hip_x = waist_w * 0.34 + 0.01
    for side, sname in ((-1, "L"), (1, "R")):
        lb = MeshBucket()
        lb.add_capsule(0.066 * w_mul, 0.078 * w_mul, 0.34, 1 if var != "caveman" else 3, pos=(0, -0.19, 0), seg=8, flat=(var == "robot"))
        lb.add_capsule(0.056 * w_mul, 0.064 * w_mul, 0.32, 3 if var == "caveman" else (0 if var == "robot" else 1), pos=(0, -0.50, 0), seg=8, flat=(var == "robot"))
        lb.add_box((0.12 * w_mul, 0.09, 0.22), 3 if var != "medieval" else 0, pos=(0, -0.71, 0.05), flat=True)
        leg_children.append(make_node(f"Leg_{sname}", lb, translation=(side * hip_x, 0.0, 0.0)))

    hips_children = [torso_node] + leg_children + ([tail_node] if tail_node else [])
    hips_node = make_node("Hips", hips_b, translation=(0.0, hip_y, 0.0), children=hips_children)
    root = make_node("Root", children=[hips_node])
    _scale_node_uniform(root, entry["target_height_m"])

    tracks = [
        _sin_bob_track("Hips", (0.0, hip_y, 0.0), 0.018),
        _sin_rot_track("Torso", "x", 0.035),
        _sin_rot_track("Head", "y", 0.08, phase=0.4),
        _sin_rot_track("Arm_L", "x", 0.07, base_euler=(0.0, 0.0, -0.08)),
        _sin_rot_track("Arm_R", "x", 0.07, base_euler=(0.0, 0.0, 0.08), phase=math.pi),
    ]
    if tail_node:
        tracks.append(_sin_rot_track("Tail_0", "y", 0.22))
    return root, mats, AnimationClip("Idle", tracks)


# ==============================================================================
# 2) QUADRUPED BUILDER (Horses, Unicorns, Wolves, Foxes, Cats, Bunnies, Deer, Bears, Sheep, Pigs, Cows, Capybaras)
# ==============================================================================

def build_quadruped(entry: dict) -> Tuple[NodeDef, List[MaterialDef], AnimationClip]:
    rng = random.Random(entry["seed"])
    mats = _make_materials(entry)
    var = entry["variant"]
    is_mon = entry["super_category"] == "Monster"

    # Special case: Happy Frog
    if var == "frog":
        body_b = MeshBucket()
        body_b.add_sphere((0.28, 0.20, 0.30), 0, pos=(0, 0.22, 0), seg=12, rings=8)
        body_b.add_sphere((0.24, 0.12, 0.26), 1, pos=(0, 0.15, 0.03), seg=10, rings=6)
        head_b = MeshBucket()
        for s in (-1, 1):
            head_b.add_sphere(0.075, 0, pos=(s * 0.15, 0.14, 0.12), seg=8, rings=6)
            head_b.add_sphere(0.045, 5, pos=(s * 0.16, 0.15, 0.18), seg=7, rings=5)
        legs = []
        for s, sn in ((-1, "L"), (1, "R")):
            lb = MeshBucket()
            lb.add_sphere((0.10, 0.13, 0.16), 0, pos=(s * 0.24, 0.13, -0.10), seg=8, rings=6)
            lb.add_box((0.11, 0.04, 0.22), 2, pos=(s * 0.28, 0.02, 0.02))
            lb.add_cylinder(0.04, 0.035, 0.18, 0, pos=(s * 0.18, 0.10, 0.20), rot=(0.2, 0, 0), seg=6)
            legs.append(make_node(f"Leg_{sn}", lb))
        body_node = make_node("Body", body_b, translation=(0, 0, 0), children=[make_node("Head", head_b, translation=(0, 0.24, 0.12))] + legs)
        root = make_node("Root", children=[body_node])
        _scale_node_uniform(root, entry["target_height_m"])
        return root, mats, AnimationClip("Idle", [_sin_bob_track("Body", (0, 0, 0), 0.03)])

    # Proportion presets per quadruped species
    presets = {
        "horse":    dict(bw=0.34, bh=0.36, bl=0.92, leg_h=0.78, leg_r=0.068, neck_h=0.56, neck_tilt=0.52, head_s=(0.16, 0.18, 0.32), ears="point", tail="horse"),
        "pony":     dict(bw=0.34, bh=0.34, bl=0.76, leg_h=0.54, leg_r=0.072, neck_h=0.40, neck_tilt=0.50, head_s=(0.17, 0.18, 0.28), ears="point", tail="horse"),
        "unicorn":  dict(bw=0.34, bh=0.36, bl=0.92, leg_h=0.80, leg_r=0.066, neck_h=0.58, neck_tilt=0.48, head_s=(0.16, 0.18, 0.32), ears="point", tail="horse"),
        "donkey":   dict(bw=0.33, bh=0.34, bl=0.80, leg_h=0.60, leg_r=0.068, neck_h=0.42, neck_tilt=0.62, head_s=(0.16, 0.17, 0.30), ears="long", tail="tuft"),
        "camel":    dict(bw=0.38, bh=0.40, bl=0.96, leg_h=0.88, leg_r=0.070, neck_h=0.68, neck_tilt=0.55, head_s=(0.16, 0.18, 0.30), ears="round", tail="tuft"),
        "llama":    dict(bw=0.34, bh=0.36, bl=0.72, leg_h=0.68, leg_r=0.062, neck_h=0.64, neck_tilt=0.14, head_s=(0.14, 0.15, 0.24), ears="point", tail="fluffy"),
        "sheep":    dict(bw=0.42, bh=0.38, bl=0.68, leg_h=0.42, leg_r=0.062, neck_h=0.22, neck_tilt=0.55, head_s=(0.15, 0.16, 0.22), ears="floppy", tail="cotton"),
        "goat":     dict(bw=0.30, bh=0.30, bl=0.68, leg_h=0.50, leg_r=0.055, neck_h=0.34, neck_tilt=0.38, head_s=(0.14, 0.16, 0.25), ears="point", tail="short"),
        "cow":      dict(bw=0.46, bh=0.44, bl=0.98, leg_h=0.62, leg_r=0.082, neck_h=0.34, neck_tilt=0.85, head_s=(0.20, 0.21, 0.30), ears="side", tail="tuft"),
        "yak":      dict(bw=0.48, bh=0.48, bl=0.96, leg_h=0.58, leg_r=0.088, neck_h=0.30, neck_tilt=0.92, head_s=(0.22, 0.22, 0.30), ears="side", tail="horse"),
        "pig":      dict(bw=0.40, bh=0.34, bl=0.68, leg_h=0.32, leg_r=0.068, neck_h=0.14, neck_tilt=1.2, head_s=(0.20, 0.20, 0.22), ears="floppy", tail="curl"),
        "boar":     dict(bw=0.42, bh=0.38, bl=0.76, leg_h=0.38, leg_r=0.072, neck_h=0.18, neck_tilt=1.1, head_s=(0.22, 0.22, 0.28), ears="point", tail="tuft"),
        "deer":     dict(bw=0.30, bh=0.32, bl=0.82, leg_h=0.74, leg_r=0.050, neck_h=0.52, neck_tilt=0.30, head_s=(0.13, 0.15, 0.26), ears="point", tail="cotton"),
        "deer_cute":dict(bw=0.28, bh=0.28, bl=0.66, leg_h=0.56, leg_r=0.048, neck_h=0.40, neck_tilt=0.26, head_s=(0.14, 0.16, 0.23), ears="point", tail="cotton"),
        "wolf":     dict(bw=0.30, bh=0.30, bl=0.82, leg_h=0.52, leg_r=0.058, neck_h=0.28, neck_tilt=0.70, head_s=(0.17, 0.16, 0.26), ears="point", tail="bushy"),
        "dog":      dict(bw=0.30, bh=0.30, bl=0.72, leg_h=0.48, leg_r=0.058, neck_h=0.26, neck_tilt=0.62, head_s=(0.18, 0.18, 0.24), ears="floppy", tail="curl"),
        "dog_cute": dict(bw=0.30, bh=0.26, bl=0.58, leg_h=0.24, leg_r=0.058, neck_h=0.18, neck_tilt=0.48, head_s=(0.21, 0.20, 0.22), ears="point", tail="cotton"),
        "fox":      dict(bw=0.26, bh=0.26, bl=0.66, leg_h=0.42, leg_r=0.048, neck_h=0.24, neck_tilt=0.58, head_s=(0.17, 0.16, 0.23), ears="point", tail="fluffy"),
        "red_panda":dict(bw=0.28, bh=0.26, bl=0.62, leg_h=0.28, leg_r=0.056, neck_h=0.18, neck_tilt=0.65, head_s=(0.19, 0.17, 0.20), ears="round", tail="fluffy"),
        "cat_cute": dict(bw=0.26, bh=0.24, bl=0.54, leg_h=0.32, leg_r=0.048, neck_h=0.20, neck_tilt=0.45, head_s=(0.19, 0.18, 0.18), ears="point", tail="cat"),
        "feline":   dict(bw=0.32, bh=0.32, bl=0.84, leg_h=0.50, leg_r=0.062, neck_h=0.26, neck_tilt=0.72, head_s=(0.19, 0.18, 0.24), ears="round", tail="cat"),
        "bunny":    dict(bw=0.30, bh=0.28, bl=0.48, leg_h=0.24, leg_r=0.055, neck_h=0.14, neck_tilt=0.35, head_s=(0.19, 0.19, 0.19), ears="long", tail="cotton"),
        "bear":     dict(bw=0.48, bh=0.48, bl=0.92, leg_h=0.54, leg_r=0.105, neck_h=0.22, neck_tilt=0.95, head_s=(0.24, 0.23, 0.28), ears="round", tail="short"),
        "panda":    dict(bw=0.46, bh=0.44, bl=0.78, leg_h=0.44, leg_r=0.098, neck_h=0.20, neck_tilt=0.85, head_s=(0.26, 0.24, 0.24), ears="round", tail="cotton"),
        "bear_cute":dict(bw=0.38, bh=0.36, bl=0.58, leg_h=0.32, leg_r=0.082, neck_h=0.18, neck_tilt=0.55, head_s=(0.24, 0.22, 0.22), ears="round", tail="cotton"),
        "capybara": dict(bw=0.38, bh=0.34, bl=0.76, leg_h=0.28, leg_r=0.065, neck_h=0.18, neck_tilt=0.95, head_s=(0.19, 0.19, 0.30), ears="round", tail="short"),
        "otter":    dict(bw=0.22, bh=0.20, bl=0.72, leg_h=0.20, leg_r=0.044, neck_h=0.18, neck_tilt=0.85, head_s=(0.16, 0.14, 0.19), ears="round", tail="bushy"),
        "raccoon":  dict(bw=0.28, bh=0.26, bl=0.58, leg_h=0.28, leg_r=0.052, neck_h=0.18, neck_tilt=0.65, head_s=(0.18, 0.16, 0.20), ears="point", tail="fluffy"),
        "squirrel": dict(bw=0.22, bh=0.22, bl=0.44, leg_h=0.20, leg_r=0.042, neck_h=0.14, neck_tilt=0.40, head_s=(0.16, 0.16, 0.16), ears="point", tail="squirrel"),
        "hedgehog": dict(bw=0.28, bh=0.24, bl=0.46, leg_h=0.14, leg_r=0.040, neck_h=0.08, neck_tilt=1.1, head_s=(0.15, 0.14, 0.20), ears="round", tail="short"),
        "armored":  dict(bw=0.48, bh=0.44, bl=0.96, leg_h=0.56, leg_r=0.098, neck_h=0.24, neck_tilt=0.92, head_s=(0.24, 0.22, 0.34), ears="none", tail="spiked"),
        "reptile":  dict(bw=0.34, bh=0.28, bl=0.92, leg_h=0.40, leg_r=0.068, neck_h=0.32, neck_tilt=0.95, head_s=(0.18, 0.15, 0.34), ears="none", tail="spiked"),
    }
    p = presets.get(var, presets["wolf"])
    bw, bh, bl = p["bw"], p["bh"], p["bl"]
    leg_h, leg_r = p["leg_h"], p["leg_r"]
    body_y = leg_h + bh * 0.55

    body_b = MeshBucket()
    if var == "sheep":
        # Fluffy cloud wool torso!
        for ox, oy, oz, rr in [(0, 0, 0, 0.30), (0, 0.04, 0.18, 0.26), (0, 0.02, -0.18, 0.27), (0.14, 0.03, 0, 0.22), (-0.14, 0.03, 0, 0.22)]:
            body_b.add_sphere(rr, 0, pos=(ox, oy, oz), seg=9, rings=6)
    elif var == "camel":
        body_b.add_sphere((bw * 0.58, bh * 0.58, bl * 0.54), 0, seg=12, rings=8)
        body_b.add_sphere((0.18, 0.24, 0.22), 0, pos=(0, bh * 0.65, 0.04), seg=9, rings=6)
    elif var == "hedgehog":
        body_b.add_sphere((bw * 0.58, bh * 0.54, bl * 0.56), 0, seg=10, rings=7)
        for i in range(12):
            ang = i * 0.52
            body_b.add_cone(0.036, 0.14, 1, pos=(math.cos(ang) * 0.14, 0.14 + (i % 2) * 0.05, math.sin(ang) * 0.18 - 0.03), rot=(-0.5, 0, math.cos(ang) * 0.4), seg=5)
    elif var == "panda":
        body_b.add_sphere((bw * 0.56, bh * 0.56, bl * 0.56), 1, seg=12, rings=8)
        body_b.add_box((bw * 1.05, bh * 0.46, 0.24), 3, pos=(0, 0.04, bl * 0.24))  # black shoulder band
    else:
        body_b.add_sphere((bw * 0.56, bh * 0.56, bl * 0.56), 0, seg=12, rings=8, flat=(var in ("armored", "reptile")))
        body_b.add_sphere((bw * 0.42, bh * 0.34, bl * 0.44), 1, pos=(0, -bh * 0.28, 0.0), seg=10, rings=6)  # belly patch

    if var in ("horse", "unicorn", "pony") and rng.random() > 0.35:
        # Cozy riding saddle!
        body_b.add_box((bw * 1.08, 0.09, 0.32), 2, pos=(0, bh * 0.50, 0.02))
        body_b.add_box((bw * 0.92, 0.08, 0.09), 2, pos=(0, bh * 0.58, -0.14))

    if var in ("armored", "reptile") or (is_mon and rng.random() > 0.45):
        # Dorsal spines / crystals
        for z_off in (-0.28, -0.10, 0.08, 0.26):
            body_b.add_cone(0.055, 0.18, 4 if "Crystal" in entry["name"] or "Magma" in entry["name"] else 2, pos=(0, bh * 0.56, z_off), rot=(-0.3, 0, 0), seg=5)

    # Neck
    nh = p["neck_h"]
    nt = p["neck_tilt"]
    neck_b = MeshBucket()
    neck_mat = 3 if var == "sheep" else 0
    neck_b.add_capsule(bw * 0.30, bw * 0.22, nh, neck_mat, pos=(0, nh * 0.45, 0), seg=9, flat=(var in ("armored", "reptile")))
    if var in ("horse", "unicorn", "pony"):
        # Flowing horse mane crest!
        for k in range(5):
            neck_b.add_box((0.06, 0.13, 0.10), 1, pos=(0, nh * (0.15 + k * 0.18), -0.11), rot=(-0.2, 0, 0))

    # Head
    hsx, hsy, hsz = p["head_s"]
    head_b = MeshBucket()
    head_mat = 3 if var in ("sheep", "llama") else (1 if var == "panda" else 0)
    head_b.add_sphere((hsx, hsy, hsz), head_mat, pos=(0, 0.02, hsz * 0.35), seg=10, rings=7, flat=(var in ("armored", "reptile")))
    # Snout / Muzzle
    snout_mat = 1 if var in ("horse", "pony", "deer_cute", "fox", "red_panda", "dog") else (2 if var == "pig" else head_mat)
    if var == "pig":
        head_b.add_cylinder(0.09, 0.085, 0.10, 2, pos=(0, -0.02, hsz * 1.15), rot=(math.pi * 0.5, 0, 0), seg=10)
    else:
        head_b.add_sphere((hsx * 0.58, hsy * 0.52, hsz * 0.52), snout_mat, pos=(0, -hsy * 0.22, hsz * 1.05), seg=8, rings=6)
    head_b.add_sphere(0.036, 5, pos=(0, -hsy * 0.12, hsz * 1.48), seg=6, rings=4)  # nose
    # Eyes
    eye_mat = 4 if is_mon and entry["colors"]["emissive"] != "#000000" else 5
    for s in (-1, 1):
        head_b.add_sphere(0.034 if not is_mon else 0.038, eye_mat, pos=(s * hsx * 0.72, hsy * 0.25, hsz * 0.72), seg=7, rings=5)

    # Ears
    et = p["ears"]
    if et == "point":
        for s in (-1, 1):
            head_b.add_cone(0.055, 0.16, 0, pos=(s * hsx * 0.65, hsy * 1.0, 0.0), rot=(-0.15, 0, -s * 0.28), seg=5)
    elif et == "long":
        eh = 0.36 if var == "bunny" else 0.28
        for s in (-1, 1):
            head_b.add_capsule(0.044, 0.035, eh, 0, pos=(s * hsx * 0.58, hsy * 0.9 + eh * 0.45, -0.03), rot=(-0.22, 0, -s * 0.16), seg=7)
            head_b.add_capsule(0.024, 0.018, eh * 0.72, 2, pos=(s * hsx * 0.58, hsy * 0.9 + eh * 0.44, 0.015), rot=(-0.22, 0, -s * 0.16), seg=5)
    elif et == "round":
        ear_m = 3 if var == "panda" else 0
        for s in (-1, 1):
            head_b.add_sphere(0.068, ear_m, pos=(s * hsx * 0.74, hsy * 0.92, -0.02), seg=7, rings=5)
    elif et == "floppy":
        for s in (-1, 1):
            head_b.add_capsule(0.045, 0.055, 0.18, 1, pos=(s * hsx * 0.98, 0.02, 0.02), rot=(0.1, 0, s * 0.32), seg=6)
    elif et == "side":
        for s in (-1, 1):
            head_b.add_box((0.14, 0.05, 0.08), 0, pos=(s * hsx * 1.05, hsy * 0.55, -0.02), rot=(0, 0, s * 0.2))

    # Special Horns / Antlers / Unicorn Horn / Tusks / Mane!
    if var == "unicorn":
        head_b.add_cone(0.045, 0.44, 4 if entry["colors"]["emissive"] != "#000000" else 2, pos=(0, hsy * 1.25, hsz * 0.85), rot=(0.55, 0, 0), seg=8)
    elif var in ("deer",):
        for s in (-1, 1):
            head_b.add_tube([[s * 0.07, hsy * 0.95, 0], [s * 0.22, hsy * 2.2, -0.08], [s * 0.32, hsy * 3.1, -0.14]], [0.028, 0.020, 0.010], 2, seg=5)
            head_b.add_tube([[s * 0.18, hsy * 1.9, -0.05], [s * 0.34, hsy * 2.4, 0.14]], [0.018, 0.008], 2, seg=5)
    elif var in ("cow", "yak", "goat", "armored"):
        for s in (-1, 1):
            head_b.add_tube([[s * hsx * 0.72, hsy * 0.8, 0.02], [s * hsx * 1.38, hsy * 1.3, 0.06], [s * hsx * 1.15, hsy * 1.95, 0.16]], [0.04, 0.03, 0.012], 2, seg=6)
    elif var == "boar":
        for s in (-1, 1):
            head_b.add_cone(0.032, 0.16, 2, pos=(s * hsx * 0.65, -hsy * 0.35, hsz * 1.15), rot=(-0.4, 0, -s * 0.3), seg=5)

    head_node = make_node(
        "Head",
        head_b,
        translation=(0.0, nh * 0.86, 0.02),
        rotation=euler_to_quat(-nt * 0.75, 0.0, 0.0),
    )
    neck_node = make_node(
        "Neck",
        neck_b,
        translation=(0.0, bh * 0.14, bl * 0.36),
        rotation=euler_to_quat(nt, 0.0, 0.0),
        children=[head_node],
    )

    # 4 Articulated Legs
    legs = []
    leg_mat = 3 if var in ("sheep", "panda", "red_panda") else 0
    for zsign, zname in ((1, "F"), (-1, "B")):
        for xsign, xname in ((-1, "L"), (1, "R")):
            lb = MeshBucket()
            lb.add_capsule(leg_r * 0.82, leg_r * 1.05, leg_h * 0.56, leg_mat, pos=(0, -leg_h * 0.25, 0), seg=8)
            lb.add_capsule(leg_r * 0.66, leg_r * 0.78, leg_h * 0.46, leg_mat, pos=(0, -leg_h * 0.70, 0), seg=8)
            lb.add_cylinder(leg_r * 0.88, leg_r * 0.72, 0.08, 3, pos=(0, -leg_h * 0.96, 0.02), seg=8)
            legs.append(
                make_node(
                    f"Leg_{zname}{xname}",
                    lb,
                    translation=(xsign * bw * 0.34, -bh * 0.16, zsign * bl * 0.32),
                )
            )

    # Tail
    tb = MeshBucket()
    tt = p["tail"]
    if tt == "horse":
        tb.add_tube([[0, 0, 0], [0, -0.14, -0.16], [0, -0.44, -0.22], [0, -0.62, -0.18]], [0.055, 0.085, 0.095, 0.032], 1, seg=7)
    elif tt in ("fluffy", "bushy"):
        tb.add_tube([[0, 0, 0], [0, 0.06, -0.20], [0, 0.18, -0.42]], [0.055, 0.115, 0.065], 0, seg=8)
        tb.add_sphere(0.065, 1, pos=(0, 0.19, -0.44), seg=7, rings=5)
    elif tt == "squirrel":
        tb.add_tube([[0, 0, 0], [0, 0.16, -0.14], [0, 0.34, -0.10], [0, 0.42, 0.02]], [0.06, 0.12, 0.13, 0.06], 0, seg=8)
    elif tt == "cat":
        tb.add_tube([[0, 0, 0], [0, 0.08, -0.18], [0, 0.28, -0.28], [0, 0.42, -0.22]], [0.036, 0.032, 0.028, 0.024], 0, seg=7)
    elif tt == "cotton":
        tb.add_sphere(0.09, 1, pos=(0, 0.02, -0.06), seg=8, rings=6)
    elif tt == "spiked":
        tb.add_tube([[0, 0, 0], [0, -0.05, -0.28], [0, -0.02, -0.56], [0, 0.08, -0.82]], [0.095, 0.072, 0.048, 0.018], 0, seg=7)
        tb.add_cone(0.055, 0.18, 2, pos=(0, 0.12, -0.88), rot=(-math.pi * 0.45, 0, 0), seg=5)
    elif tt == "curl":
        tb.add_torus(0.055, 0.022, 0, pos=(0, 0.04, -0.08), rot=(0, math.pi * 0.5, 0), major_seg=9, minor_seg=5)
    elif tt == "tuft":
        tb.add_tube([[0, 0, 0], [0, -0.22, -0.10], [0, -0.40, -0.14]], [0.028, 0.022, 0.018], 0, seg=6)
        tb.add_sphere(0.055, 1, pos=(0, -0.42, -0.14), seg=6, rings=5)
    else:
        tb.add_capsule(0.04, 0.03, 0.12, 0, pos=(0, 0, -0.06), rot=(0.9, 0, 0), seg=6)

    tail_node = make_node("Tail_0", tb, translation=(0.0, bh * 0.10, -bl * 0.48))
    body_node = make_node("Body", body_b, translation=(0.0, body_y, 0.0), children=[neck_node, tail_node] + legs)
    root = make_node("Root", children=[body_node])
    _scale_node_uniform(root, entry["target_height_m"])

    tracks = [
        _sin_bob_track("Body", (0.0, body_y, 0.0), 0.018),
        _sin_rot_track("Neck", "x", 0.06, base_euler=(nt, 0.0, 0.0)),
        _sin_rot_track("Tail_0", "y", 0.24),
    ]
    return root, mats, AnimationClip("Idle", tracks)


# ==============================================================================
# 3) GOLEM / BRUTE BUILDER (Rock, Lava, Treant, Yeti, Minotaur, Mech Golem)
# ==============================================================================

def build_golem(entry: dict) -> Tuple[NodeDef, List[MaterialDef], AnimationClip]:
    mats = _make_materials(entry)
    var = entry["variant"]

    hips_b = MeshBucket()
    hips_b.add_box((0.68, 0.34, 0.48), 1, pos=(0, 0.0, 0), flat=True)
    torso_b = MeshBucket()
    torso_b.add_box((1.05, 0.92, 0.68), 0, pos=(0, 0.50, 0), taper_bot=(0.68, 0.72), flat=True)
    # Glowing elemental core in chest
    torso_b.add_sphere(0.20, 4, pos=(0, 0.56, 0.32), seg=8, rings=6, flat=True)
    torso_b.add_torus(0.24, 0.045, 2, pos=(0, 0.56, 0.30), rot=(math.pi * 0.5, 0, 0), major_seg=8, minor_seg=5, flat=True)

    # Biome/variant shoulder details
    for s in (-1, 1):
        if var == "treant":
            torso_b.add_tube([[s * 0.46, 0.86, 0], [s * 0.68, 1.32, -0.04], [s * 0.86, 1.56, 0.06]], [0.10, 0.07, 0.03], 1, seg=6)
            torso_b.add_sphere((0.26, 0.20, 0.24), 2, pos=(s * 0.74, 1.48, 0.04), seg=7, rings=5, flat=True)
        elif var in ("rock", "lava", "moss", "armored"):
            torso_b.add_cone(0.18, 0.42, 4 if var == "lava" else 2, pos=(s * 0.52, 1.06, -0.04), rot=(-0.15, 0, -s * 0.42), seg=5)
        else:
            torso_b.add_sphere((0.26, 0.24, 0.28), 0, pos=(s * 0.58, 0.82, 0), seg=7, rings=5, flat=True)

    head_b = MeshBucket()
    head_b.add_box((0.46, 0.42, 0.42), 0, pos=(0, 0.20, 0.06), flat=True)
    for s in (-1, 1):
        head_b.add_box((0.11, 0.06, 0.06), 4, pos=(s * 0.11, 0.24, 0.27))
    if var in ("minotaur", "brute", "lava"):
        for s in (-1, 1):
            head_b.add_tube([[s * 0.22, 0.34, 0.04], [s * 0.44, 0.46, 0.10], [s * 0.48, 0.68, 0.18]], [0.065, 0.048, 0.016], 2, seg=6)
    elif var == "treant":
        head_b.add_sphere((0.36, 0.24, 0.32), 2, pos=(0, 0.48, -0.02), seg=8, rings=5, flat=True)

    head_node = make_node("Head", head_b, translation=(0, 0.94, 0.06))
    arm_nodes = []
    for s, sn in ((-1, "L"), (1, "R")):
        ab = MeshBucket()
        ab.add_box((0.30, 0.54, 0.30), 0, pos=(s * 0.06, -0.26, 0), flat=True)
        ab.add_box((0.38, 0.58, 0.38), 1, pos=(s * 0.08, -0.78, 0.06), taper_top=(0.8, 0.8), flat=True)
        arm_nodes.append(make_node(f"Arm_{sn}", ab, translation=(s * 0.66, 0.78, 0)))

    leg_nodes = []
    for s, sn in ((-1, "L"), (1, "R")):
        lb = MeshBucket()
        lb.add_box((0.32, 0.54, 0.34), 0, pos=(0, -0.28, 0), flat=True)
        lb.add_box((0.38, 0.32, 0.46), 1, pos=(0, -0.70, 0.06), flat=True)
        leg_nodes.append(make_node(f"Leg_{sn}", lb, translation=(s * 0.28, -0.10, 0)))

    torso_node = make_node("Torso", torso_b, translation=(0, 0.16, 0), children=[head_node] + arm_nodes)
    hips_node = make_node("Hips", hips_b, translation=(0, 0.92, 0), children=[torso_node] + leg_nodes)
    root = make_node("Root", children=[hips_node])
    _scale_node_uniform(root, entry["target_height_m"])

    tracks = [
        _sin_bob_track("Hips", (0, 0.92, 0), 0.032, dur=2.8),
        _sin_rot_track("Arm_L", "x", 0.08, dur=2.8),
        _sin_rot_track("Arm_R", "x", 0.08, phase=math.pi, dur=2.8),
    ]
    return root, mats, AnimationClip("Idle", tracks)


# ==============================================================================
# 4) INSECT / ARACHNID / BUTTERFLY BUILDER
# ==============================================================================

def build_insect(entry: dict) -> Tuple[NodeDef, List[MaterialDef], AnimationClip]:
    mats = _make_materials(entry)
    var = entry["variant"]

    # Thorax center
    thorax_b = MeshBucket()
    is_spider = var == "spider"
    is_scorp = var == "scorpion"
    has_wings = var in ("wasp", "moth", "dragonfly", "locust", "firefly", "cicada", "butterfly")

    thorax_b.add_sphere((0.20, 0.16, 0.26), 0, seg=10, rings=7, flat=(var in ("beetle", "ant", "scorpion")))
    # Head
    head_b = MeshBucket()
    head_b.add_sphere((0.15, 0.13, 0.16), 1, pos=(0, 0.0, 0.08), seg=9, rings=6)
    eye_m = 4 if entry["colors"]["emissive"] != "#000000" else 5
    for s in (-1, 1):
        head_b.add_sphere(0.055, eye_m, pos=(s * 0.11, 0.03, 0.14), seg=7, rings=5)
        # Antennae
        head_b.add_tube([[s * 0.06, 0.08, 0.16], [s * 0.14, 0.20, 0.30], [s * 0.22, 0.26, 0.42]], [0.015, 0.010, 0.006], 2, seg=5)
        # Mandibles
        head_b.add_cone(0.028, 0.14 if var != "beetle" else 0.24, 2, pos=(s * 0.07, -0.04, 0.24), rot=(math.pi * 0.42, 0, s * 0.25), seg=5)
    head_node = make_node("Head", head_b, translation=(0, 0.04, 0.26))

    # Abdomen
    abd_b = MeshBucket()
    if var in ("dragonfly", "centipede"):
        abd_b.add_tube([[0, 0, 0], [0, -0.02, -0.35], [0, -0.01, -0.70], [0, 0.02, -1.02]], [0.12, 0.095, 0.08, 0.055], 1, seg=8)
    elif var == "firefly":
        abd_b.add_sphere((0.18, 0.16, 0.28), 1, pos=(0, -0.02, -0.22), seg=10, rings=7)
        abd_b.add_sphere((0.15, 0.13, 0.16), 4, pos=(0, -0.02, -0.44), seg=9, rings=6)  # glowing lantern!
    elif is_scorp:
        abd_b.add_sphere((0.20, 0.14, 0.32), 0, pos=(0, 0.0, -0.24), seg=9, rings=6, flat=True)
        # Iconic arched scorpion stinger tail
        abd_b.add_tube(
            [[0, 0.04, -0.50], [0, 0.22, -0.68], [0, 0.50, -0.62], [0, 0.66, -0.42], [0, 0.60, -0.22]],
            [0.09, 0.075, 0.062, 0.048, 0.022],
            2,
            seg=7,
        )
        abd_b.add_cone(0.036, 0.14, 4, pos=(0, 0.56, -0.14), rot=(math.pi * 0.68, 0, 0), seg=5)
    else:
        abd_b.add_sphere((0.24 if is_spider else 0.20, 0.20, 0.36), 0 if var != "wasp" else 2, pos=(0, -0.02, -0.32), seg=10, rings=7)
        if var == "wasp":
            for z_s in (-0.20, -0.32, -0.44):
                abd_b.add_torus(0.18, 0.026, 3, pos=(0, -0.02, z_s), rot=(math.pi * 0.5, 0, 0), major_seg=10, minor_seg=5)
    abd_node = make_node("Abdomen", abd_b, translation=(0, 0.0, -0.20))

    # Multi-jointed legs (6 for insects, 8 for spiders)
    n_pairs = 4 if is_spider else 3
    leg_nodes = []
    for p in range(n_pairs):
        z_off = 0.14 - p * (0.28 / max(1, n_pairs - 1))
        for s, sn in ((-1, "L"), (1, "R")):
            lb = MeshBucket()
            if is_scorp and p == 0:
                # Oversized scorpion pincer claws!
                lb.add_tube([[0, 0, 0], [s * 0.26, 0.02, 0.24], [s * 0.22, 0.04, 0.48]], [0.045, 0.042, 0.055], 0, seg=6)
                lb.add_cone(0.04, 0.18, 2, pos=(s * 0.18, 0.05, 0.62), rot=(math.pi * 0.45, -s * 0.2, 0), seg=5)
                lb.add_cone(0.036, 0.16, 2, pos=(s * 0.27, 0.05, 0.61), rot=(math.pi * 0.45, s * 0.25, 0), seg=5)
            else:
                lb.add_tube(
                    [[0, 0, 0], [s * 0.26, 0.10, z_off * 0.25], [s * 0.42, -0.26, z_off * 0.45]],
                    [0.028, 0.022, 0.012],
                    1,
                    seg=5,
                )
            leg_nodes.append(make_node(f"Leg_{p}_{sn}", lb, translation=(s * 0.16, -0.02, z_off)))

    # Translucent / colorful wings
    wing_nodes = []
    if has_wings:
        wspan = 0.78 if var in ("dragonfly", "butterfly", "moth") else 0.56
        wchord = 0.58 if var in ("butterfly", "moth") else 0.26
        wmat = 4 if var in ("firefly", "moth") else 2
        for s, sn in ((-1, "L"), (1, "R")):
            wb = MeshBucket()
            wb.add_wing(wspan, wchord, wmat, 1, side=s, style="insect", pos=(0, 0, 0))
            if var in ("butterfly", "dragonfly", "moth"):
                wb.add_wing(wspan * 0.74, wchord * 0.78, wmat, 1, side=s, style="insect", pos=(0, -0.02, -0.14), rot=(0, -s * 0.35, 0))
            wing_nodes.append(make_node(f"Wing_{sn}", wb, translation=(s * 0.14, 0.12, 0.04)))

    thorax_y = 0.32
    thorax_node = make_node("Thorax", thorax_b, translation=(0, thorax_y, 0), children=[head_node, abd_node] + leg_nodes + wing_nodes)
    root = make_node("Root", children=[thorax_node])
    _scale_node_uniform(root, entry["target_height_m"])

    tracks = [_sin_bob_track("Thorax", (0, thorax_y, 0), 0.035 if has_wings else 0.012, dur=1.4 if has_wings else 2.2)]
    if has_wings:
        tracks.append(_sin_rot_track("Wing_L", "z", 0.42, dur=0.7))
        tracks.append(_sin_rot_track("Wing_R", "z", -0.42, dur=0.7))
    return root, mats, AnimationClip("Idle", tracks)


# ==============================================================================
# 5) FLYING BUILDER (Dragons, Wyverns, Griffins, Birds, Penguins, Owls, Swans, Skyrays)
# ==============================================================================

def build_flying(entry: dict) -> Tuple[NodeDef, List[MaterialDef], AnimationClip]:
    mats = _make_materials(entry)
    var = entry["variant"]
    is_dragon = var in ("dragon", "bat", "gargoyle", "skyray", "serpent_fly")
    is_cute_bird = var in ("chicken", "duck", "swan", "penguin", "owl", "songbird", "peacock")

    body_b = MeshBucket()
    if is_dragon:
        body_b.add_sphere((0.36, 0.34, 0.72), 0, seg=10, rings=7, flat=True)
        body_b.add_sphere((0.28, 0.22, 0.56), 1, pos=(0, -0.20, 0.0), seg=9, rings=6)
        neck_b = MeshBucket()
        neck_b.add_tube([[0, 0, 0], [0, 0.34, 0.28], [0, 0.62, 0.48]], [0.22, 0.16, 0.13], 0, seg=8)
        head_b = MeshBucket()
        head_b.add_box((0.26, 0.22, 0.46), 0, pos=(0, 0.02, 0.18), taper_top=(0.82, 0.9), flat=True)
        for s in (-1, 1):
            head_b.add_sphere(0.042, 4, pos=(s * 0.13, 0.06, 0.22), seg=6, rings=5)
            head_b.add_tube([[s * 0.09, 0.12, 0.04], [s * 0.18, 0.30, -0.18], [s * 0.22, 0.44, -0.34]], [0.048, 0.032, 0.012], 2, seg=6)
        head_node = make_node("Head", head_b, translation=(0, 0.62, 0.50))
        neck_node = make_node("Neck", neck_b, translation=(0, 0.16, 0.48), children=[head_node])
        tail_b = MeshBucket()
        tail_b.add_tube([[0, 0, 0], [0, -0.10, -0.52], [0, -0.02, -1.06], [0, 0.16, -1.48]], [0.18, 0.12, 0.075, 0.024], 0, seg=7)
        tail_b.add_extruded_poly([(0, 0), (0.14, -0.12), (0, -0.28), (-0.14, -0.12)], 0.04, 2, pos=(0, 0.16, -1.50), rot=(math.pi * 0.5, 0, 0))
        tail_node = make_node("Tail_0", tail_b, translation=(0, 0.04, -0.62))
        wspan, wchord, wstyle = 1.95, 0.92, "dragon"
        body_y = 0.92
    elif is_cute_bird:
        if var == "penguin":
            body_b.add_capsule(0.24, 0.20, 0.52, 0, pos=(0, 0, 0), seg=12)
            body_b.add_sphere((0.19, 0.28, 0.16), 1, pos=(0, -0.02, 0.12), seg=10, rings=7)
            body_y = 0.38
        elif var == "swan":
            body_b.add_sphere((0.26, 0.24, 0.46), 0, seg=12, rings=8)
            body_y = 0.36
        else:
            body_b.add_sphere((0.24, 0.22, 0.32), 0, seg=10, rings=7)
            body_y = 0.38
        neck_b = MeshBucket()
        if var == "swan":
            neck_b.add_tube([[0, 0, 0], [0, 0.24, 0.14], [0, 0.48, 0.08], [0, 0.62, 0.18]], [0.09, 0.07, 0.06, 0.055], 0, seg=8)
            head_t = (0, 0.62, 0.20)
        else:
            neck_b.add_cylinder(0.11, 0.10, 0.14, 0, pos=(0, 0.06, 0), seg=8)
            head_t = (0, 0.18, 0.04)
        head_b = MeshBucket()
        head_b.add_sphere(0.145, 0, pos=(0, 0.02, 0), seg=10, rings=7)
        head_b.add_cone(0.055, 0.15, 2, pos=(0, 0.0, 0.18), rot=(math.pi * 0.52, 0, 0), seg=6)  # beak
        for s in (-1, 1):
            head_b.add_sphere(0.028, 5, pos=(s * 0.082, 0.06, 0.11), seg=6, rings=4)
        if var == "owl":
            for s in (-1, 1):
                head_b.add_cone(0.036, 0.10, 1, pos=(s * 0.09, 0.14, -0.02), rot=(0, 0, -s * 0.3), seg=5)
        elif var == "chicken":
            head_b.add_box((0.04, 0.09, 0.12), 2, pos=(0, 0.16, 0.02))
        head_node = make_node("Head", head_b, translation=head_t)
        neck_node = make_node("Neck", neck_b, translation=(0, 0.22 if var == "penguin" else 0.12, 0.12 if var != "penguin" else 0.02), children=[head_node])
        tail_b = MeshBucket()
        if var == "peacock":
            tail_b.add_extruded_poly([(0, 0), (0.58, 0.45), (0.42, 0.78), (0, 0.90), (-0.42, 0.78), (-0.58, 0.45)], 0.04, 2, pos=(0, 0.08, -0.32), rot=(-0.35, 0, 0))
        else:
            tail_b.add_extruded_poly([(-0.10, 0), (0.10, 0), (0.18, -0.26), (-0.18, -0.26)], 0.035, 1, pos=(0, 0.02, -0.28), rot=(0.65, 0, 0))
        tail_node = make_node("Tail_0", tail_b, translation=(0, 0, -0.10))
        wspan = 0.26 if var == "penguin" else 0.64
        wchord = 0.16 if var == "penguin" else 0.32
        wstyle = "feathered"
    else:
        # Griffin / Phoenix / Hawk / Harpy / Dread Mothra
        body_b.add_sphere((0.32, 0.30, 0.56), 0, seg=10, rings=7)
        neck_b = MeshBucket()
        neck_b.add_capsule(0.16, 0.13, 0.32, 1, pos=(0, 0.16, 0.08), rot=(0.4, 0, 0), seg=8)
        head_b = MeshBucket()
        head_b.add_sphere((0.18, 0.17, 0.21), 0, pos=(0, 0.04, 0.04), seg=10, rings=7)
        head_b.add_cone(0.065, 0.20, 2, pos=(0, 0.0, 0.26), rot=(math.pi * 0.56, 0, 0), seg=6)
        for s in (-1, 1):
            head_b.add_sphere(0.038, 4, pos=(s * 0.11, 0.06, 0.15), seg=6, rings=5)
        head_node = make_node("Head", head_b, translation=(0, 0.30, 0.20))
        neck_node = make_node("Neck", neck_b, translation=(0, 0.18, 0.36), children=[head_node])
        tail_b = MeshBucket()
        tail_b.add_extruded_poly([(-0.14, 0), (0.14, 0), (0.34, -0.68), (0, -0.78), (-0.34, -0.68)], 0.045, 2, pos=(0, 0.02, -0.42), rot=(1.35, 0, 0))
        tail_node = make_node("Tail_0", tail_b, translation=(0, 0.04, -0.32))
        wspan, wchord, wstyle = 1.65, 0.72, "feathered"
        body_y = 0.85

    # Wings
    wing_nodes = []
    for s, sn in ((-1, "L"), (1, "R")):
        wb = MeshBucket()
        if var == "penguin":
            wb.add_capsule(0.06, 0.035, 0.34, 0, pos=(s * 0.04, -0.14, 0), rot=(0, 0, s * 0.28), seg=6)
        else:
            wb.add_wing(wspan, wchord, 2 if not is_dragon else 1, 0, side=s, style=wstyle, pos=(0, 0, 0))
        wing_nodes.append(make_node(f"Wing_{sn}", wb, translation=(s * (0.24 if is_cute_bird else 0.30), 0.12, 0.12)))

    # Legs / Talons
    leg_nodes = []
    leg_len = 0.18 if is_cute_bird else 0.42
    for s, sn in ((-1, "L"), (1, "R")):
        lb = MeshBucket()
        lb.add_cylinder(0.032, 0.042, leg_len, 2, pos=(0, -leg_len * 0.5, 0), seg=6)
        lb.add_box((0.12, 0.04, 0.18), 2, pos=(0, -leg_len, 0.05))
        leg_nodes.append(make_node(f"Leg_{sn}", lb, translation=(s * 0.14, -0.18, 0.0)))

    body_node = make_node("Body", body_b, translation=(0, body_y, 0), children=[neck_node, tail_node] + wing_nodes + leg_nodes)
    root = make_node("Root", children=[body_node])
    _scale_node_uniform(root, entry["target_height_m"])

    tracks = [
        _sin_bob_track("Body", (0, body_y, 0), 0.05 if not is_cute_bird else 0.018, dur=1.8),
        _sin_rot_track("Wing_L", "z", 0.38 if var != "penguin" else 0.15, dur=1.8),
        _sin_rot_track("Wing_R", "z", -0.38 if var != "penguin" else -0.15, dur=1.8),
        _sin_rot_track("Tail_0", "x", 0.12, dur=1.8),
    ]
    return root, mats, AnimationClip("Idle", tracks)


# ==============================================================================
# 6) AQUATIC BUILDER (Sharks, Dolphins, Whales, Sea Serpents, Octopuses, Jellyfish, Crabs, Turtles, Anglers, Fish)
# ==============================================================================

def build_aquatic(entry: dict) -> Tuple[NodeDef, List[MaterialDef], AnimationClip]:
    mats = _make_materials(entry)
    var = entry["variant"]
    is_mon = entry["super_category"] == "Monster"

    if var in ("octopus", "jelly"):
        dome_b = MeshBucket()
        if var == "jelly":
            dome_b.add_sphere((0.52, 0.38, 0.52), 2, pos=(0, 0.65, 0), seg=12, rings=8)
            dome_b.add_torus(0.50, 0.045, 4, pos=(0, 0.42, 0), major_seg=14, minor_seg=5)
            tent_base_y = 0.42
            n_t = 8
        else:
            dome_b.add_sphere((0.40, 0.44, 0.46), 0, pos=(0, 0.56, 0), seg=12, rings=8)
            for s in (-1, 1):
                dome_b.add_sphere(0.07, 4 if is_mon else 5, pos=(s * 0.24, 0.46, 0.34), seg=7, rings=5)
            tent_base_y = 0.30
            n_t = 8
        tents = []
        for i in range(n_t):
            ang = 2.0 * math.pi * i / n_t
            cx, cz = math.cos(ang) * 0.26, math.sin(ang) * 0.26
            ox, oz = math.cos(ang) * 0.55, math.sin(ang) * 0.55
            tb = MeshBucket()
            tb.add_tube(
                [[cx, 0, cz], [cx * 1.4, -0.26, cz * 1.4], [ox, -0.58, oz], [ox * 1.15, -0.78, oz * 1.15]],
                [0.068, 0.050, 0.032, 0.014],
                0 if var == "octopus" else 4,
                seg=6,
            )
            tents.append(make_node(f"Tentacle_{i}", tb, translation=(0, tent_base_y, 0)))
        body_node = make_node("Body", dome_b, translation=(0, 0.60, 0), children=tents)
        root = make_node("Root", children=[body_node])
        _scale_node_uniform(root, entry["target_height_m"])
        tracks = [_sin_bob_track("Body", (0, 0.60, 0), 0.08, dur=2.6)]
        for i in range(n_t):
            tracks.append(_sin_rot_track(f"Tentacle_{i}", "x", 0.14, phase=i * 0.6, dur=2.6))
        return root, mats, AnimationClip("Idle", tracks)

    if var in ("crab", "turtle"):
        body_b = MeshBucket()
        body_b.add_sphere((0.52, 0.26 if var == "turtle" else 0.22, 0.44 if var == "crab" else 0.56), 0, seg=10, rings=7, flat=True)
        body_b.add_sphere((0.46, 0.14, 0.40), 1, pos=(0, -0.10, 0), seg=9, rings=6)
        head_b = MeshBucket()
        head_b.add_sphere((0.16, 0.13, 0.19), 1, pos=(0, 0.0, 0.12), seg=8, rings=6)
        for s in (-1, 1):
            head_b.add_sphere(0.032, 4 if is_mon else 5, pos=(s * 0.10, 0.06, 0.22), seg=6, rings=4)
        head_node = make_node("Head", head_b, translation=(0, -0.02, 0.48))
        limbs = []
        if var == "turtle":
            for s, sn in ((-1, "L"), (1, "R")):
                fb = MeshBucket()
                fb.add_extruded_poly([(0, 0), (s * 0.42, -0.08), (s * 0.52, -0.22), (s * 0.14, -0.18)], 0.055, 1, pos=(s * 0.36, -0.08, 0.22), rot=(math.pi * 0.5, 0, 0))
                limbs.append(make_node(f"Flipper_{sn}", fb))
                bb = MeshBucket()
                bb.add_extruded_poly([(0, 0), (s * 0.22, -0.08), (s * 0.24, -0.22), (s * 0.06, -0.18)], 0.045, 1, pos=(s * 0.26, -0.08, -0.36), rot=(math.pi * 0.5, 0, 0))
                limbs.append(make_node(f"Hind_{sn}", bb))
        else:
            for p in range(3):
                for s, sn in ((-1, "L"), (1, "R")):
                    lb = MeshBucket()
                    lb.add_tube([[0, 0, 0], [s * 0.28, 0.06, 0], [s * 0.44, -0.26, 0]], [0.04, 0.032, 0.016], 1, seg=5)
                    limbs.append(make_node(f"Leg_{p}_{sn}", lb, translation=(s * 0.38, -0.04, 0.16 - p * 0.18)))
            for s, sn in ((-1, "L"), (1, "R")):
                cb = MeshBucket()
                cb.add_tube([[0, 0, 0], [s * 0.24, 0.04, 0.26], [s * 0.28, 0.06, 0.52]], [0.07, 0.08, 0.11], 0, seg=6)
                cb.add_cone(0.08, 0.24, 2, pos=(s * 0.22, 0.08, 0.68), rot=(math.pi * 0.46, -s * 0.22, 0), seg=6)
                limbs.append(make_node(f"Claw_{sn}", cb, translation=(s * 0.34, 0.0, 0.32)))
        body_node = make_node("Body", body_b, translation=(0, 0.34, 0), children=[head_node] + limbs)
        root = make_node("Root", children=[body_node])
        _scale_node_uniform(root, entry["target_height_m"])
        return root, mats, AnimationClip("Idle", [_sin_bob_track("Body", (0, 0.34, 0), 0.025)])

    if var in ("serpent", "eel"):
        body_b = MeshBucket()
        pts = [[math.sin(i * 0.72) * 0.28, 0.35 + math.sin(i * 0.5) * 0.10, 0.9 - i * 0.36] for i in range(9)]
        rads = [0.22, 0.26, 0.24, 0.21, 0.18, 0.15, 0.11, 0.07, 0.025]
        body_b.add_tube(pts, rads, 0, seg=9)
        for i in range(1, 7):
            p = pts[i]
            body_b.add_cone(0.06, 0.24, 2, pos=(p[0], p[1] + rads[i] + 0.06, p[2]), rot=(-0.3, 0, 0), seg=5)
        head_b = MeshBucket()
        head_b.add_box((0.30, 0.24, 0.48), 0, pos=(0, 0.02, 0.16), taper_top=(0.8, 0.9), flat=True)
        for s in (-1, 1):
            head_b.add_sphere(0.05, 4, pos=(s * 0.15, 0.06, 0.22), seg=6, rings=5)
            head_b.add_cone(0.04, 0.22, 2, pos=(s * 0.12, 0.20, -0.02), rot=(-0.4, 0, -s * 0.3), seg=5)
        head_node = make_node("Head", head_b, translation=tuple(pts[0]))
        body_node = make_node("Body", body_b, translation=(0, 0.15, 0), children=[head_node])
        root = make_node("Root", children=[body_node])
        _scale_node_uniform(root, entry["target_height_m"])
        return root, mats, AnimationClip("Idle", [_sin_rot_track("Body", "y", 0.08, dur=2.6)])

    if var == "ray":
        body_b = MeshBucket()
        body_b.add_extruded_poly(
            [(0, 0.56), (0.98, 0.08), (0.72, -0.34), (0.0, -0.48), (-0.72, -0.34), (-0.98, 0.08)],
            0.09,
            0,
            pos=(0, 0, 0),
            rot=(math.pi * 0.5, 0, 0),
        )
        body_b.add_sphere((0.28, 0.14, 0.36), 1, pos=(0, 0.05, 0.04), seg=9, rings=6)
        tail_b = MeshBucket()
        tail_b.add_tube([[0, 0, 0], [0, 0.02, -0.45], [0, 0.05, -0.95]], [0.05, 0.03, 0.01], 2, seg=6)
        body_node = make_node("Body", body_b, translation=(0, 0.45, 0), children=[make_node("Tail_0", tail_b, translation=(0, 0, -0.44))])
        root = make_node("Root", children=[body_node])
        _scale_node_uniform(root, entry["target_height_m"])
        return root, mats, AnimationClip("Idle", [_sin_bob_track("Body", (0, 0.45, 0), 0.05, dur=2.8), _sin_rot_track("Tail_0", "y", 0.22)])

    # Streamlined fish / shark / dolphin / whale / angler / koi / seal
    body_b = MeshBucket()
    is_shark = var == "shark"
    is_dolphin = var in ("dolphin", "whale")
    is_angler = var == "angler"
    is_puffer = var == "puffer"
    if is_puffer:
        body_b.add_sphere(0.42, 0, seg=10, rings=7)
        for i in range(14):
            a = i * 0.9
            y = -0.22 + (i % 5) * 0.11
            body_b.add_cone(0.045, 0.14, 2, pos=(math.cos(a) * 0.40, y, math.sin(a) * 0.40), rot=(0, -a, math.pi * 0.5), seg=5)
    elif var == "seal":
        body_b.add_capsule(0.24, 0.20, 0.85, 0, pos=(0, 0, 0), rot=(math.pi * 0.46, 0, 0), seg=10)
        body_b.add_sphere(0.20, 0, pos=(0, 0.12, 0.52), seg=9, rings=7)
        for s in (-1, 1):
            body_b.add_sphere(0.032, 5, pos=(s * 0.10, 0.18, 0.66), seg=6, rings=4)
    else:
        body_b.add_sphere((0.30, 0.34 if not is_shark else 0.30, 0.82), 0, seg=12, rings=8)
        body_b.add_sphere((0.23, 0.20, 0.68), 1, pos=(0, -0.14, 0.04), seg=10, rings=6)
        if is_shark or is_dolphin:
            body_b.add_extruded_poly([(0, 0), (0.04, 0.42), (-0.28, 0.0)], 0.055, 0, pos=(0, 0.28, 0.0), rot=(0, math.pi * 0.5, 0))
        if is_dolphin:
            body_b.add_capsule(0.08, 0.05, 0.32, 0, pos=(0, -0.04, 0.84), rot=(math.pi * 0.52, 0, 0), seg=8)
        if is_angler:
            body_b.add_tube([[0, 0.26, 0.46], [0, 0.56, 0.72], [0, 0.32, 0.98]], [0.025, 0.018, 0.012], 2, seg=5)
            body_b.add_sphere(0.09, 4, pos=(0, 0.28, 0.98), seg=8, rings=6)
        for s in (-1, 1):
            body_b.add_sphere(0.045, 4 if (is_mon and not is_dolphin) else 5, pos=(s * 0.22, 0.06, 0.48), seg=7, rings=5)
            body_b.add_extruded_poly([(0, 0), (s * 0.42, -0.12), (s * 0.22, -0.28)], 0.04, 2, pos=(s * 0.22, -0.08, 0.16), rot=(math.pi * 0.48, 0, 0))

    tail_b = MeshBucket()
    if is_dolphin or var == "seal":
        tail_b.add_extruded_poly([(0, 0), (0.36, -0.18), (0.28, -0.32), (0, -0.20), (-0.28, -0.32), (-0.36, -0.18)], 0.045, 0, pos=(0, 0, -0.08), rot=(math.pi * 0.5, 0, 0))
    else:
        tail_b.add_extruded_poly([(0, 0), (0.04, 0.34), (-0.34, 0.42), (-0.18, 0), (-0.34, -0.36), (0.04, -0.28)], 0.04, 2, pos=(0, 0, -0.08), rot=(0, math.pi * 0.5, 0))
    tail_node = make_node("Tail_0", tail_b, translation=(0, 0, -0.68))

    body_node = make_node("Body", body_b, translation=(0, 0.52, 0), children=[tail_node])
    root = make_node("Root", children=[body_node])
    _scale_node_uniform(root, entry["target_height_m"])

    tracks = [
        _sin_bob_track("Body", (0, 0.52, 0), 0.04, dur=2.2),
        _sin_rot_track("Tail_0", "y", 0.28, dur=1.4),
    ]
    return root, mats, AnimationClip("Idle", tracks)


def build_character(entry: dict) -> Tuple[NodeDef, List[MaterialDef], AnimationClip]:
    bp = entry["body_plan"]
    if bp == "humanoid":
        return build_humanoid(entry)
    if bp == "quadruped":
        return build_quadruped(entry)
    if bp == "golem":
        return build_golem(entry)
    if bp == "insect":
        return build_insect(entry)
    if bp == "flying":
        return build_flying(entry)
    if bp == "aquatic":
        return build_aquatic(entry)
    return build_quadruped(entry)
