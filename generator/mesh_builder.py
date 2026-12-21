"""Procedural stylized low-poly geometry builder for game-ready 3D characters.

Provides clean, outward-wound, transformable primitives (rounded capsules,
tapered limbs, curved spline loft tubes, arched dragon/bird/insect wings,
beveled armor torsos, extruded blades/shields/fins, horns, ears, visors, etc.)
grouped by material inside articulated glTF nodes.
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from gltf_writer import NodeDef, PrimitiveData


def _rot_matrix(rx: float, ry: float, rz: float) -> np.ndarray:
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    mx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], dtype=np.float32)
    my = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], dtype=np.float32)
    mz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]], dtype=np.float32)
    return mz @ my @ mx


def _transform(
    pos: np.ndarray,
    nrm: np.ndarray,
    translate: Sequence[float] = (0.0, 0.0, 0.0),
    rotate: Sequence[float] = (0.0, 0.0, 0.0),
    scale: Sequence[float] = (1.0, 1.0, 1.0),
) -> Tuple[np.ndarray, np.ndarray]:
    s = np.asarray(scale, dtype=np.float32)
    p = pos.astype(np.float32) * s
    n = nrm.astype(np.float32) / np.where(np.abs(s) < 1e-6, 1.0, s)
    if any(abs(a) > 1e-6 for a in rotate):
        r = _rot_matrix(float(rotate[0]), float(rotate[1]), float(rotate[2]))
        p = p @ r.T
        n = n @ r.T
    lens = np.linalg.norm(n, axis=1, keepdims=True)
    n = n / np.where(lens < 1e-8, 1.0, lens)
    t = np.asarray(translate, dtype=np.float32)
    p = p + t
    return p, n


def _facetize(pos: np.ndarray, idx: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Duplicate vertices per triangle to produce crisp low-poly flat normals."""
    tris = idx.reshape(-1, 3)
    p0 = pos[tris[:, 0]]
    p1 = pos[tris[:, 1]]
    p2 = pos[tris[:, 2]]
    fn = np.cross(p1 - p0, p2 - p0)
    lens = np.linalg.norm(fn, axis=1, keepdims=True)
    fn = fn / np.where(lens < 1e-8, 1.0, lens)
    new_pos = np.empty((tris.shape[0] * 3, 3), dtype=np.float32)
    new_pos[0::3] = p0
    new_pos[1::3] = p1
    new_pos[2::3] = p2
    new_nrm = np.repeat(fn, 3, axis=0).astype(np.float32)
    new_idx = np.arange(tris.shape[0] * 3, dtype=np.uint32)
    return new_pos, new_nrm, new_idx


def _compute_smooth_normals(pos: np.ndarray, idx: np.ndarray) -> np.ndarray:
    tris = idx.reshape(-1, 3)
    nrm = np.zeros_like(pos, dtype=np.float32)
    fn = np.cross(pos[tris[:, 1]] - pos[tris[:, 0]], pos[tris[:, 2]] - pos[tris[:, 0]])
    np.add.at(nrm, tris[:, 0], fn)
    np.add.at(nrm, tris[:, 1], fn)
    np.add.at(nrm, tris[:, 2], fn)
    lens = np.linalg.norm(nrm, axis=1, keepdims=True)
    return nrm / np.where(lens < 1e-8, 1.0, lens)


def _auto_uvs(pos: np.ndarray) -> np.ndarray:
    """Simple cylindrical/planar box projection UVs for engine compatibility."""
    u = np.arctan2(pos[:, 0], pos[:, 2]) / (2.0 * math.pi) + 0.5
    v = (pos[:, 1] - float(pos[:, 1].min()))
    span = float(pos[:, 1].max() - pos[:, 1].min()) or 1.0
    v = v / span
    return np.stack([u, v], axis=1).astype(np.float32)


class MeshBucket:
    """Collects geometry parts for one articulated NodeDef, merged by material."""

    def __init__(self) -> None:
        self._parts: Dict[int, List[Tuple[np.ndarray, np.ndarray, np.ndarray]]] = {}

    def add_raw(
        self,
        pos: np.ndarray,
        nrm: np.ndarray,
        idx: np.ndarray,
        mat: int,
        translate: Sequence[float] = (0.0, 0.0, 0.0),
        rotate: Sequence[float] = (0.0, 0.0, 0.0),
        scale: Sequence[float] = (1.0, 1.0, 1.0),
        flat: bool = False,
    ) -> None:
        if flat:
            p, n, i = _facetize(pos.astype(np.float32), idx.astype(np.uint32))
        else:
            p, n, i = pos.astype(np.float32), nrm.astype(np.float32), idx.astype(np.uint32)
        p, n = _transform(p, n, translate, rotate, scale)
        self._parts.setdefault(mat, []).append((p, n, i))

    def to_primitives(self) -> List[PrimitiveData]:
        prims: List[PrimitiveData] = []
        for mat_idx, items in self._parts.items():
            all_p = []
            all_n = []
            all_i = []
            offset = 0
            for p, n, i in items:
                all_p.append(p)
                all_n.append(n)
                all_i.append(i + offset)
                offset += p.shape[0]
            pos = np.vstack(all_p).astype(np.float32)
            nrm = np.vstack(all_n).astype(np.float32)
            idx = np.concatenate(all_i).astype(np.uint32)
            uvs = _auto_uvs(pos)
            prims.append(PrimitiveData(positions=pos, normals=nrm, indices=idx, material_index=mat_idx, uvs=uvs))
        return prims

    # ------------------------------------------------------------------
    # High-level stylized low-poly primitives
    # ------------------------------------------------------------------

    def add_box(
        self,
        size: Sequence[float],
        mat: int,
        pos: Sequence[float] = (0, 0, 0),
        rot: Sequence[float] = (0, 0, 0),
        taper_top: Tuple[float, float] = (1.0, 1.0),
        taper_bot: Tuple[float, float] = (1.0, 1.0),
        flat: bool = True,
    ) -> None:
        sx, sy, sz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
        tx, tz = taper_top
        bx, bz = taper_bot
        v = np.array(
            [
                [-sx * bx, -sy, -sz * bz],
                [sx * bx, -sy, -sz * bz],
                [sx * bx, -sy, sz * bz],
                [-sx * bx, -sy, sz * bz],
                [-sx * tx, sy, -sz * tz],
                [sx * tx, sy, -sz * tz],
                [sx * tx, sy, sz * tz],
                [-sx * tx, sy, sz * tz],
            ],
            dtype=np.float32,
        )
        # CCW outward faces
        f = np.array(
            [
                [0, 3, 2], [0, 2, 1],  # bottom (-Y)
                [4, 5, 6], [4, 6, 7],  # top (+Y)
                [3, 7, 6], [3, 6, 2],  # front (+Z)
                [0, 1, 5], [0, 5, 4],  # back (-Z)
                [1, 2, 6], [1, 6, 5],  # right (+X)
                [0, 4, 7], [0, 7, 3],  # left (-X)
            ],
            dtype=np.uint32,
        ).reshape(-1)
        n = _compute_smooth_normals(v, f)
        self.add_raw(v, n, f, mat, translate=pos, rotate=rot, flat=flat)

    def add_sphere(
        self,
        radius: float | Sequence[float],
        mat: int,
        pos: Sequence[float] = (0, 0, 0),
        rot: Sequence[float] = (0, 0, 0),
        seg: int = 12,
        rings: int = 8,
        flat: bool = False,
    ) -> None:
        if isinstance(radius, (int, float)):
            rx = ry = rz = float(radius)
        else:
            rx, ry, rz = float(radius[0]), float(radius[1]), float(radius[2])
        verts = []
        for r in range(rings + 1):
            phi = math.pi * r / rings
            sy = math.cos(phi)
            sr = math.sin(phi)
            for s in range(seg):
                theta = 2.0 * math.pi * s / seg
                x = sr * math.cos(theta)
                z = sr * math.sin(theta)
                verts.append([x * rx, sy * ry, z * rz])
        v = np.array(verts, dtype=np.float32)
        faces = []
        for r in range(rings):
            for s in range(seg):
                ns = (s + 1) % seg
                a = r * seg + s
                b = r * seg + ns
                c = (r + 1) * seg + s
                d = (r + 1) * seg + ns
                if r != 0:
                    faces.append([a, b, c])
                if r != rings - 1:
                    faces.append([b, d, c])
        idx = np.array(faces, dtype=np.uint32).reshape(-1)
        n = _compute_smooth_normals(v, idx)
        self.add_raw(v, n, idx, mat, translate=pos, rotate=rot, flat=flat)

    def add_capsule(
        self,
        r_bot: float,
        r_top: float,
        length: float,
        mat: int,
        pos: Sequence[float] = (0, 0, 0),
        rot: Sequence[float] = (0, 0, 0),
        seg: int = 10,
        flat: bool = False,
    ) -> None:
        """Tapered smooth capsule aligned along Y from -length/2 to +length/2."""
        half = length * 0.5
        profile = []
        # Bottom cap
        for i in range(4):
            ang = -math.pi * 0.5 + (math.pi * 0.5) * (i / 3.0)
            profile.append((-half + math.sin(ang) * r_bot, math.cos(ang) * r_bot))
        # Mid ring for fuller silhouette
        profile.append((0.0, (r_bot + r_top) * 0.52))
        # Top cap
        for i in range(4):
            ang = (math.pi * 0.5) * (i / 3.0)
            profile.append((half + math.sin(ang) * r_top, math.cos(ang) * r_top))
        self._add_lathe(profile, mat, pos=pos, rot=rot, seg=seg, flat=flat)

    def add_cylinder(
        self,
        r_bot: float,
        r_top: float,
        height: float,
        mat: int,
        pos: Sequence[float] = (0, 0, 0),
        rot: Sequence[float] = (0, 0, 0),
        seg: int = 10,
        flat: bool = True,
        cap_bot: bool = True,
        cap_top: bool = True,
    ) -> None:
        half = height * 0.5
        verts = []
        for s in range(seg):
            th = 2.0 * math.pi * s / seg
            verts.append([math.cos(th) * r_bot, -half, math.sin(th) * r_bot])
        for s in range(seg):
            th = 2.0 * math.pi * s / seg
            verts.append([math.cos(th) * r_top, half, math.sin(th) * r_top])
        faces = []
        for s in range(seg):
            ns = (s + 1) % seg
            a, b = s, ns
            c, d = seg + s, seg + ns
            faces.append([a, c, b])
            faces.append([b, c, d])
        if cap_bot and r_bot > 1e-5:
            ci = len(verts)
            verts.append([0.0, -half, 0.0])
            for s in range(seg):
                ns = (s + 1) % seg
                faces.append([ci, s, ns])
        if cap_top and r_top > 1e-5:
            ci = len(verts)
            verts.append([0.0, half, 0.0])
            for s in range(seg):
                ns = (s + 1) % seg
                faces.append([ci, seg + ns, seg + s])
        v = np.array(verts, dtype=np.float32)
        idx = np.array(faces, dtype=np.uint32).reshape(-1)
        n = _compute_smooth_normals(v, idx)
        self.add_raw(v, n, idx, mat, translate=pos, rotate=rot, flat=flat)

    def add_cone(
        self,
        radius: float,
        height: float,
        mat: int,
        pos: Sequence[float] = (0, 0, 0),
        rot: Sequence[float] = (0, 0, 0),
        seg: int = 8,
        flat: bool = True,
    ) -> None:
        self.add_cylinder(radius, 0.002, height, mat, pos=pos, rot=rot, seg=seg, flat=flat)

    def add_torus(
        self,
        major_r: float,
        minor_r: float,
        mat: int,
        pos: Sequence[float] = (0, 0, 0),
        rot: Sequence[float] = (0, 0, 0),
        major_seg: int = 14,
        minor_seg: int = 6,
        flat: bool = False,
    ) -> None:
        verts = []
        for i in range(major_seg):
            u = 2.0 * math.pi * i / major_seg
            cu, su = math.cos(u), math.sin(u)
            for j in range(minor_seg):
                v = 2.0 * math.pi * j / minor_seg
                cv, sv = math.cos(v), math.sin(v)
                r = major_r + minor_r * cv
                verts.append([r * cu, minor_r * sv, r * su])
        faces = []
        for i in range(major_seg):
            ni = (i + 1) % major_seg
            for j in range(minor_seg):
                nj = (j + 1) % minor_seg
                a = i * minor_seg + j
                b = ni * minor_seg + j
                c = i * minor_seg + nj
                d = ni * minor_seg + nj
                faces.append([a, c, b])
                faces.append([b, c, d])
        v = np.array(verts, dtype=np.float32)
        idx = np.array(faces, dtype=np.uint32).reshape(-1)
        n = _compute_smooth_normals(v, idx)
        self.add_raw(v, n, idx, mat, translate=pos, rotate=rot, flat=flat)

    def _add_lathe(
        self,
        profile: Sequence[Tuple[float, float]],
        mat: int,
        pos: Sequence[float] = (0, 0, 0),
        rot: Sequence[float] = (0, 0, 0),
        seg: int = 10,
        flat: bool = False,
    ) -> None:
        verts = []
        rings = len(profile)
        for y, r in profile:
            rr = max(0.001, r)
            for s in range(seg):
                th = 2.0 * math.pi * s / seg
                verts.append([math.cos(th) * rr, y, math.sin(th) * rr])
        faces = []
        for r in range(rings - 1):
            for s in range(seg):
                ns = (s + 1) % seg
                a = r * seg + s
                b = r * seg + ns
                c = (r + 1) * seg + s
                d = (r + 1) * seg + ns
                faces.append([a, c, b])
                faces.append([b, c, d])
        v = np.array(verts, dtype=np.float32)
        idx = np.array(faces, dtype=np.uint32).reshape(-1)
        n = _compute_smooth_normals(v, idx)
        self.add_raw(v, n, idx, mat, translate=pos, rotate=rot, flat=flat)

    def add_tube(
        self,
        points: Sequence[Sequence[float]],
        radii: Sequence[float],
        mat: int,
        seg: int = 8,
        flat: bool = False,
        cap_end: bool = True,
    ) -> None:
        """Sweep a circular cross-section smoothly along a 3D polyline."""
        pts = [np.asarray(p, dtype=np.float32) for p in points]
        n_pts = len(pts)
        if n_pts < 2:
            return
        verts = []
        prev_up = np.array([0.0, 1.0, 0.0], dtype=np.float32)
        for i in range(n_pts):
            if i == 0:
                tangent = pts[1] - pts[0]
            elif i == n_pts - 1:
                tangent = pts[-1] - pts[-2]
            else:
                tangent = pts[i + 1] - pts[i - 1]
            tlen = float(np.linalg.norm(tangent))
            tangent = tangent / (tlen if tlen > 1e-6 else 1.0)
            if abs(float(np.dot(tangent, prev_up))) > 0.94:
                prev_up = np.array([1.0, 0.0, 0.0], dtype=np.float32)
            right = np.cross(tangent, prev_up)
            rlen = float(np.linalg.norm(right))
            right = right / (rlen if rlen > 1e-6 else 1.0)
            up = np.cross(right, tangent)
            prev_up = up
            rad = max(0.002, float(radii[i]))
            for s in range(seg):
                th = 2.0 * math.pi * s / seg
                offset = right * (math.cos(th) * rad) + up * (math.sin(th) * rad)
                verts.append((pts[i] + offset).tolist())
        faces = []
        for i in range(n_pts - 1):
            for s in range(seg):
                ns = (s + 1) % seg
                a = i * seg + s
                b = i * seg + ns
                c = (i + 1) * seg + s
                d = (i + 1) * seg + ns
                faces.append([a, b, c])
                faces.append([b, d, c])
        if cap_end:
            ci0 = len(verts)
            verts.append(pts[0].tolist())
            for s in range(seg):
                ns = (s + 1) % seg
                faces.append([ci0, ns, s])
            ci1 = len(verts)
            verts.append(pts[-1].tolist())
            base = (n_pts - 1) * seg
            for s in range(seg):
                ns = (s + 1) % seg
                faces.append([ci1, base + s, base + ns])
        v = np.array(verts, dtype=np.float32)
        idx = np.array(faces, dtype=np.uint32).reshape(-1)
        n = _compute_smooth_normals(v, idx)
        self.add_raw(v, n, idx, mat, flat=flat)

    def add_extruded_poly(
        self,
        poly_xy: Sequence[Tuple[float, float]],
        thickness: float,
        mat: int,
        pos: Sequence[float] = (0, 0, 0),
        rot: Sequence[float] = (0, 0, 0),
        flat: bool = True,
    ) -> None:
        """Extrude a convex/star 2D polygon along Z (centered at Z=0)."""
        n = len(poly_xy)
        if n < 3:
            return
        hz = thickness * 0.5
        verts = []
        for x, y in poly_xy:
            verts.append([x, y, hz])
        for x, y in poly_xy:
            verts.append([x, y, -hz])
        cx = sum(p[0] for p in poly_xy) / n
        cy = sum(p[1] for p in poly_xy) / n
        cf = len(verts)
        verts.append([cx, cy, hz])
        cb = len(verts)
        verts.append([cx, cy, -hz])
        faces = []
        for i in range(n):
            ni = (i + 1) % n
            # front (+Z)
            faces.append([cf, i, ni])
            # back (-Z)
            faces.append([cb, n + ni, n + i])
            # side
            faces.append([i, n + i, ni])
            faces.append([ni, n + i, n + ni])
        v = np.array(verts, dtype=np.float32)
        idx = np.array(faces, dtype=np.uint32).reshape(-1)
        nrm = _compute_smooth_normals(v, idx)
        self.add_raw(v, nrm, idx, mat, translate=pos, rotate=rot, flat=flat)

    def add_wing(
        self,
        span: float,
        chord: float,
        mat_membrane: int,
        mat_bone: int,
        side: int = 1,
        style: str = "dragon",
        pos: Sequence[float] = (0, 0, 0),
        rot: Sequence[float] = (0, 0, 0),
    ) -> None:
        """Create stylized articulated wing (dragon, feathered, insect, or ray)."""
        s = float(side)
        if style == "insect":
            # Sleek translucent petal-shaped insect wing
            poly = [
                (0.0, 0.0),
                (s * span * 0.35, chord * 0.30),
                (s * span * 0.85, chord * 0.25),
                (s * span, chord * 0.02),
                (s * span * 0.78, -chord * 0.24),
                (s * span * 0.30, -chord * 0.20),
            ]
            if side < 0:
                poly = list(reversed(poly))
            self.add_extruded_poly(poly, 0.015, mat_membrane, pos=pos, rot=(math.pi * 0.45 + rot[0], rot[1], rot[2]), flat=True)
            self.add_tube(
                [[pos[0], pos[1], pos[2]], [pos[0] + s * span * 0.85, pos[1] + 0.03, pos[2] + chord * 0.12]],
                [0.018, 0.008],
                mat_bone,
                seg=5,
            )
            return

        if style == "feathered":
            # Broad arched bird/angel wing with tiered feather tips
            poly = [
                (0.0, chord * 0.18),
                (s * span * 0.35, chord * 0.36),
                (s * span * 0.75, chord * 0.32),
                (s * span, chord * 0.08),
                (s * span * 0.82, -chord * 0.28),
                (s * span * 0.56, -chord * 0.22),
                (s * span * 0.32, -chord * 0.30),
                (s * span * 0.08, -chord * 0.20),
            ]
            if side < 0:
                poly = list(reversed(poly))
            self.add_extruded_poly(poly, 0.045, mat_membrane, pos=pos, rot=rot, flat=True)
            # Leading feather ridge
            self.add_tube(
                [
                    [pos[0], pos[1] + chord * 0.12, pos[2]],
                    [pos[0] + s * span * 0.4, pos[1] + chord * 0.30, pos[2] + 0.02],
                    [pos[0] + s * span * 0.92, pos[1] + chord * 0.12, pos[2]],
                ],
                [0.055, 0.042, 0.022],
                mat_bone,
                seg=6,
            )
            return

        # Dragon / bat / wyvern wing with arched finger spars + scalloped membrane
        pts_arm = [
            [0.0, 0.0, 0.0],
            [s * span * 0.38, chord * 0.42, 0.05],
            [s * span * 0.95, chord * 0.20, -0.05],
        ]
        # Build flat-curved membrane triangles
        verts = np.array(
            [
                [0.0, 0.0, 0.0],
                [s * span * 0.38, chord * 0.42, 0.04],
                [s * span * 0.98, chord * 0.22, -0.05],
                [s * span * 0.78, -chord * 0.32, -0.08],
                [s * span * 0.45, -chord * 0.18, -0.02],
                [s * span * 0.18, -chord * 0.36, -0.06],
            ],
            dtype=np.float32,
        )
        faces = np.array(
            [
                [0, 1, 5],
                [1, 4, 5],
                [1, 3, 4],
                [1, 2, 3],
            ],
            dtype=np.uint32,
        ).reshape(-1)
        if side < 0:
            faces = faces.reshape(-1, 3)[:, [0, 2, 1]].reshape(-1)
        nrm = _compute_smooth_normals(verts, faces)
        self.add_raw(verts, nrm, faces, mat_membrane, translate=pos, rotate=rot, flat=True)
        # Main bone spar
        r = _rot_matrix(float(rot[0]), float(rot[1]), float(rot[2]))
        t = np.asarray(pos, dtype=np.float32)
        world_arm = [(np.asarray(p, dtype=np.float32) @ r.T + t).tolist() for p in pts_arm]
        self.add_tube(world_arm, [0.055, 0.042, 0.02], mat_bone, seg=6)
        # Finger ribs
        for tip_idx in (3, 4, 5):
            tip = (verts[tip_idx] @ r.T + t).tolist()
            self.add_tube([world_arm[1], tip], [0.024, 0.01], mat_bone, seg=5)


def make_node(
    name: str,
    bucket: Optional[MeshBucket] = None,
    translation: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    rotation: Tuple[float, float, float, float] = (0.0, 0.0, 0.0, 1.0),
    scale: Tuple[float, float, float] = (1.0, 1.0, 1.0),
    children: Optional[List[NodeDef]] = None,
) -> NodeDef:
    return NodeDef(
        name=name,
        translation=translation,
        rotation=rotation,
        scale=scale,
        primitives=bucket.to_primitives() if bucket else [],
        children=list(children) if children else [],
    )
