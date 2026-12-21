"""Zero-dependency glTF 2.0 binary (.glb) writer with hierarchy, PBR materials,
and embedded keyframe TRS animations.

Produces spec-compliant Y-up glTF 2.0 files compatible with Blender 4.x,
Three.js GLTFLoader, Unity (glTFast), Unreal Engine 5, and Godot 4.
"""

from __future__ import annotations

import json
import math
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np


@dataclass
class MaterialDef:
    name: str
    base_color: Tuple[float, float, float, float] = (0.7, 0.7, 0.7, 1.0)
    metallic: float = 0.05
    roughness: float = 0.65
    emissive: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    double_sided: bool = False
    alpha_mode: str = "OPAQUE"  # OPAQUE, MASK, BLEND

    def to_gltf(self) -> dict:
        pbr: dict = {
            "baseColorFactor": [round(float(c), 4) for c in self.base_color],
            "metallicFactor": round(float(max(0.0, min(1.0, self.metallic))), 4),
            "roughnessFactor": round(float(max(0.04, min(1.0, self.roughness))), 4),
        }
        mat: dict = {
            "name": self.name,
            "pbrMetallicRoughness": pbr,
        }
        if any(c > 0.001 for c in self.emissive):
            mat["emissiveFactor"] = [round(float(max(0.0, min(1.0, c))), 4) for c in self.emissive]
        if self.double_sided:
            mat["doubleSided"] = True
        if self.alpha_mode != "OPAQUE":
            mat["alphaMode"] = self.alpha_mode
        return mat


@dataclass
class PrimitiveData:
    positions: np.ndarray  # (N, 3) float32
    normals: np.ndarray  # (N, 3) float32
    indices: np.ndarray  # (M,) uint32
    material_index: int
    uvs: Optional[np.ndarray] = None  # (N, 2) float32


@dataclass
class NodeDef:
    name: str
    translation: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    rotation: Tuple[float, float, float, float] = (0.0, 0.0, 0.0, 1.0)  # xyzw
    scale: Tuple[float, float, float] = (1.0, 1.0, 1.0)
    primitives: List[PrimitiveData] = field(default_factory=list)
    children: List["NodeDef"] = field(default_factory=list)


@dataclass
class AnimTrack:
    node_name: str
    path: str  # "translation", "rotation", or "scale"
    times: List[float]
    values: List[Tuple[float, ...]]  # len 3 for trans/scale, len 4 (xyzw) for rot


@dataclass
class AnimationClip:
    name: str = "Idle"
    tracks: List[AnimTrack] = field(default_factory=list)


def euler_to_quat(rx: float, ry: float, rz: float) -> Tuple[float, float, float, float]:
    """Convert XYZ Euler angles (radians) to glTF quaternion (x, y, z, w)."""
    cx, sx = math.cos(rx * 0.5), math.sin(rx * 0.5)
    cy, sy = math.cos(ry * 0.5), math.sin(ry * 0.5)
    cz, sz = math.cos(rz * 0.5), math.sin(rz * 0.5)
    qw = cx * cy * cz + sx * sy * sz
    qx = sx * cy * cz - cx * sy * sz
    qy = cx * sy * cz + sx * cy * sz
    qz = cx * cy * sz - sx * sy * cz
    n = math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw) or 1.0
    return (qx / n, qy / n, qz / n, qw / n)


def _pad4(buf: bytearray, pad_byte: bytes = b"\x00") -> None:
    rem = len(buf) % 4
    if rem:
        buf.extend(pad_byte * (4 - rem))


def _mat4_from_trs(
    t: Tuple[float, float, float],
    q: Tuple[float, float, float, float],
    s: Tuple[float, float, float],
) -> np.ndarray:
    x, y, z, w = q
    sx, sy, sz = s
    m = np.eye(4, dtype=np.float64)
    m[0, 0] = (1 - 2 * (y * y + z * z)) * sx
    m[0, 1] = (2 * (x * y - z * w)) * sy
    m[0, 2] = (2 * (x * z + y * w)) * sz
    m[1, 0] = (2 * (x * y + z * w)) * sx
    m[1, 1] = (1 - 2 * (x * x + z * z)) * sy
    m[1, 2] = (2 * (y * z - x * w)) * sz
    m[2, 0] = (2 * (x * z - y * w)) * sx
    m[2, 1] = (2 * (y * z + x * w)) * sy
    m[2, 2] = (1 - 2 * (x * x + y * y)) * sz
    m[0, 3], m[1, 3], m[2, 3] = t
    return m


def compute_bounds(root: NodeDef) -> Tuple[np.ndarray, np.ndarray]:
    """Compute world-space axis-aligned bounding box (min, max) of a node hierarchy."""
    mins = []
    maxs = []

    def walk(node: NodeDef, parent_mat: np.ndarray) -> None:
        world = parent_mat @ _mat4_from_trs(node.translation, node.rotation, node.scale)
        for prim in node.primitives:
            if prim.positions.shape[0] == 0:
                continue
            pts = prim.positions.astype(np.float64)
            ones = np.ones((pts.shape[0], 1), dtype=np.float64)
            hom = np.hstack([pts, ones]) @ world.T
            xyz = hom[:, :3]
            mins.append(xyz.min(axis=0))
            maxs.append(xyz.max(axis=0))
        for ch in node.children:
            walk(ch, world)

    walk(root, np.eye(4, dtype=np.float64))
    if not mins:
        return np.zeros(3), np.zeros(3)
    return np.min(np.vstack(mins), axis=0), np.max(np.vstack(maxs), axis=0)


def count_geometry(root: NodeDef) -> Tuple[int, int, int]:
    """Return (vertex_count, triangle_count, node_count)."""
    verts = 0
    tris = 0
    nodes = 0

    def walk(node: NodeDef) -> None:
        nonlocal verts, tris, nodes
        nodes += 1
        for prim in node.primitives:
            verts += int(prim.positions.shape[0])
            tris += int(prim.indices.shape[0] // 3)
        for ch in node.children:
            walk(ch)

    walk(root)
    return verts, tris, nodes


def align_root_to_ground(root: NodeDef) -> Tuple[float, Tuple[float, float, float]]:
    """Shift root so bounding-box min.y == 0.0 and center X/Z around 0."""
    bmin, bmax = compute_bounds(root)
    dy = float(-bmin[1])
    cx = float((bmin[0] + bmax[0]) * 0.5)
    cz = float((bmin[2] + bmax[2]) * 0.5)
    root.translation = (
        root.translation[0] - cx,
        root.translation[1] + dy,
        root.translation[2] - cz,
    )
    dims = (
        round(float(bmax[0] - bmin[0]), 4),
        round(float(bmax[1] - bmin[1]), 4),
        round(float(bmax[2] - bmin[2]), 4),
    )
    return dy, dims


def write_glb(
    out_path: Path,
    root: NodeDef,
    materials: Sequence[MaterialDef],
    animations: Optional[Sequence[AnimationClip]] = None,
    generator_name: str = "DR-Vibess 3D-PACK Procedural Generator v1.0",
    align_ground: bool = True,
) -> dict:
    """Serialize node hierarchy to a binary glTF 2.0 (.glb) file and return stats."""
    if align_ground:
        dy, dims = align_root_to_ground(root)
        # Shift any root-level translation animation tracks so min.y stays aligned
        if animations and abs(dy) > 1e-6:
            cx_shift = root.translation[0]
            cz_shift = root.translation[2]
            for clip in animations:
                for tr in clip.tracks:
                    if tr.node_name == root.name and tr.path == "translation":
                        tr.values = [
                            (v[0] + cx_shift, v[1] + dy, v[2] + cz_shift)
                            for v in tr.values
                        ]
    else:
        bmin, bmax = compute_bounds(root)
        dims = (
            round(float(bmax[0] - bmin[0]), 4),
            round(float(bmax[1] - bmin[1]), 4),
            round(float(bmax[2] - bmin[2]), 4),
        )

    bin_buf = bytearray()
    buffer_views: List[dict] = []
    accessors: List[dict] = []
    meshes: List[dict] = []
    nodes: List[dict] = []
    node_name_to_idx: Dict[str, int] = {}

    def add_bytes(raw: bytes, target: Optional[int] = None) -> int:
        _pad4(bin_buf, b"\x00")
        offset = len(bin_buf)
        bin_buf.extend(raw)
        bv: dict = {
            "buffer": 0,
            "byteOffset": offset,
            "byteLength": len(raw),
        }
        if target is not None:
            bv["target"] = target
        buffer_views.append(bv)
        return len(buffer_views) - 1

    def add_accessor(
        arr: np.ndarray,
        component_type: int,
        acc_type: str,
        target: Optional[int] = None,
        with_minmax: bool = False,
    ) -> int:
        raw = np.ascontiguousarray(arr).tobytes()
        bv_idx = add_bytes(raw, target=target)
        acc: dict = {
            "bufferView": bv_idx,
            "componentType": component_type,
            "count": int(arr.shape[0]),
            "type": acc_type,
        }
        if with_minmax and arr.shape[0] > 0:
            if arr.ndim == 1:
                acc["min"] = [float(arr.min())]
                acc["max"] = [float(arr.max())]
            else:
                acc["min"] = [round(float(v), 6) for v in arr.min(axis=0)]
                acc["max"] = [round(float(v), 6) for v in arr.max(axis=0)]
        accessors.append(acc)
        return len(accessors) - 1

    def register_node(node: NodeDef) -> int:
        idx = len(nodes)
        nd: dict = {"name": node.name}
        nodes.append(nd)
        node_name_to_idx[node.name] = idx

        tx, ty, tz = node.translation
        if abs(tx) > 1e-6 or abs(ty) > 1e-6 or abs(tz) > 1e-6:
            nd["translation"] = [round(float(tx), 5), round(float(ty), 5), round(float(tz), 5)]
        qx, qy, qz, qw = node.rotation
        if abs(qx) > 1e-6 or abs(qy) > 1e-6 or abs(qz) > 1e-6 or abs(qw - 1.0) > 1e-6:
            nd["rotation"] = [round(float(qx), 5), round(float(qy), 5), round(float(qz), 5), round(float(qw), 5)]
        sx, sy, sz = node.scale
        if abs(sx - 1.0) > 1e-6 or abs(sy - 1.0) > 1e-6 or abs(sz - 1.0) > 1e-6:
            nd["scale"] = [round(float(sx), 5), round(float(sy), 5), round(float(sz), 5)]

        if node.primitives:
            gltf_prims = []
            for prim in node.primitives:
                if prim.positions.shape[0] == 0 or prim.indices.shape[0] == 0:
                    continue
                pos = np.asarray(prim.positions, dtype=np.float32)
                nrm = np.asarray(prim.normals, dtype=np.float32)
                # Normalize safely
                lens = np.linalg.norm(nrm, axis=1, keepdims=True)
                lens = np.where(lens < 1e-8, 1.0, lens)
                nrm = nrm / lens

                pos_acc = add_accessor(pos, 5126, "VEC3", target=34962, with_minmax=True)
                nrm_acc = add_accessor(nrm, 5126, "VEC3", target=34962)
                attrs: dict = {"POSITION": pos_acc, "NORMAL": nrm_acc}

                if prim.uvs is not None and prim.uvs.shape[0] == pos.shape[0]:
                    uv = np.asarray(prim.uvs, dtype=np.float32)
                    uv_acc = add_accessor(uv, 5126, "VEC2", target=34962)
                    attrs["TEXCOORD_0"] = uv_acc

                ind = np.asarray(prim.indices, dtype=np.uint32)
                if pos.shape[0] < 65535:
                    ind16 = ind.astype(np.uint16)
                    idx_acc = add_accessor(ind16, 5123, "SCALAR", target=34963)
                else:
                    idx_acc = add_accessor(ind, 5125, "SCALAR", target=34963)

                gltf_prims.append(
                    {
                        "attributes": attrs,
                        "indices": idx_acc,
                        "material": int(prim.material_index),
                        "mode": 4,  # TRIANGLES
                    }
                )
            if gltf_prims:
                meshes.append({"name": f"{node.name}_Mesh", "primitives": gltf_prims})
                nd["mesh"] = len(meshes) - 1

        if node.children:
            nd["children"] = [register_node(ch) for ch in node.children]

        return idx

    root_idx = register_node(root)

    gltf_animations: List[dict] = []
    if animations:
        for clip in animations:
            samplers: List[dict] = []
            channels: List[dict] = []
            for tr in clip.tracks:
                if tr.node_name not in node_name_to_idx:
                    continue
                target_node = node_name_to_idx[tr.node_name]
                times_arr = np.asarray(tr.times, dtype=np.float32)
                vals_arr = np.asarray(tr.values, dtype=np.float32)
                t_acc = add_accessor(times_arr, 5126, "SCALAR", with_minmax=True)
                acc_type = "VEC4" if tr.path == "rotation" else "VEC3"
                v_acc = add_accessor(vals_arr, 5126, acc_type)
                samplers.append(
                    {
                        "input": t_acc,
                        "output": v_acc,
                        "interpolation": "LINEAR",
                    }
                )
                channels.append(
                    {
                        "sampler": len(samplers) - 1,
                        "target": {"node": target_node, "path": tr.path},
                    }
                )
            if channels:
                gltf_animations.append(
                    {
                        "name": clip.name,
                        "samplers": samplers,
                        "channels": channels,
                    }
                )

    _pad4(bin_buf, b"\x00")

    doc: dict = {
        "asset": {
            "version": "2.0",
            "generator": generator_name,
        },
        "scene": 0,
        "scenes": [{"name": "Scene", "nodes": [root_idx]}],
        "nodes": nodes,
        "meshes": meshes,
        "materials": [m.to_gltf() for m in materials],
        "bufferViews": buffer_views,
        "accessors": accessors,
        "buffers": [{"byteLength": len(bin_buf)}],
    }
    if gltf_animations:
        doc["animations"] = gltf_animations

    json_bytes = json.dumps(doc, separators=(",", ":")).encode("utf-8")
    pad_len = (4 - (len(json_bytes) % 4)) % 4
    if pad_len:
        json_bytes += b" " * pad_len

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_buf)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("wb") as f:
        # GLB header
        f.write(struct.pack("<III", 0x46546C67, 2, total_len))
        # JSON chunk
        f.write(struct.pack("<II", len(json_bytes), 0x4E4F534A))
        f.write(json_bytes)
        # BIN chunk
        f.write(struct.pack("<II", len(bin_buf), 0x004E4942))
        f.write(bin_buf)

    verts, tris, node_cnt = count_geometry(root)
    return {
        "vertices": verts,
        "triangles": tris,
        "nodes": node_cnt,
        "dimensions_m": dims,
        "file_size_bytes": out_path.stat().st_size,
        "has_animation": bool(gltf_animations),
    }
