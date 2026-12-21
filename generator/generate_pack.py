#!/usr/bin/env python3
"""Reusable procedural 3D character & creature pack generator.

Generates game-ready glTF 2.0 (.glb) models with articulated scene graphs,
PBR metallic-roughness materials, foot-origin Y-up alignment, embedded Idle
animations, and complete structured JSON + CSV catalogs.

Examples:
    # Generate the full 1,200-character open-world pack:
    python3 generator/generate_pack.py --out . --monsters 400 --animals 200 --humanoids 600

    # Export a custom recolored / rescaled variant of any existing character:
    python3 generator/generate_pack.py --out ./custom --variant-of HUM_0501 \
        --name "Neon Cinema Hero" --height 2.05 --primary "#1D3557" --accent "#FF4D6D" --emissive "#00F5D4"
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Dict, List

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from catalog_data import build_catalog
from gltf_writer import write_glb
from rig_builders import build_character


CSV_COLUMNS = [
    "id",
    "name",
    "super_category",
    "category",
    "sub_category",
    "archetype",
    "body_plan",
    "variant",
    "size_class",
    "height_m",
    "width_m",
    "depth_m",
    "movement_type",
    "combat_role",
    "temperament",
    "biomes",
    "world_spawn_zone",
    "rig_type",
    "primary_color",
    "secondary_color",
    "accent_color",
    "detail_color",
    "emissive_color",
    "vertices",
    "triangles",
    "nodes",
    "has_idle_animation",
    "file_size_bytes",
    "model_path",
    "tags",
    "description",
]


def _write_csv(path: Path, entries: List[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for e in entries:
            dims = e.get("dimensions_m", [0, 0, 0])
            c = e["colors"]
            writer.writerow(
                {
                    "id": e["id"],
                    "name": e["name"],
                    "super_category": e["super_category"],
                    "category": e["category"],
                    "sub_category": e["sub_category"],
                    "archetype": e["archetype"],
                    "body_plan": e["body_plan"],
                    "variant": e["variant"],
                    "size_class": e["size_class"],
                    "height_m": dims[1],
                    "width_m": dims[0],
                    "depth_m": dims[2],
                    "movement_type": e["movement_type"],
                    "combat_role": e["combat_role"],
                    "temperament": e["temperament"],
                    "biomes": " | ".join(e["biomes"]),
                    "world_spawn_zone": e["world_spawn_zone"],
                    "rig_type": e["rig_type"],
                    "primary_color": c["primary"],
                    "secondary_color": c["secondary"],
                    "accent_color": c["accent"],
                    "detail_color": c["detail"],
                    "emissive_color": c["emissive"],
                    "vertices": e["vertices"],
                    "triangles": e["triangles"],
                    "nodes": e["nodes"],
                    "has_idle_animation": e["has_idle_animation"],
                    "file_size_bytes": e["file_size_bytes"],
                    "model_path": e["model_path"],
                    "tags": " | ".join(e["tags"]),
                    "description": e["description"],
                }
            )


def _generate_one(entry: dict, out_root: Path) -> dict:
    root, mats, idle_clip = build_character(entry)
    out_file = out_root / entry["model_path"]
    stats = write_glb(out_file, root, mats, animations=[idle_clip], align_ground=True)
    result = dict(entry)
    result["dimensions_m"] = list(stats["dimensions_m"])
    result["height_m"] = stats["dimensions_m"][1]
    result["vertices"] = stats["vertices"]
    result["triangles"] = stats["triangles"]
    result["nodes"] = stats["nodes"]
    result["file_size_bytes"] = stats["file_size_bytes"]
    result["has_idle_animation"] = stats["has_animation"]
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="DR-Vibess 3D-PACK Procedural Character Generator")
    parser.add_argument("--out", default=".", help="Output root directory")
    parser.add_argument("--monsters", type=int, default=400, help="Number of monsters to generate")
    parser.add_argument("--animals", type=int, default=200, help="Number of domestic/cute animals to generate")
    parser.add_argument("--humanoids", type=int, default=600, help="Number of humanoids to generate")
    parser.add_argument("--seed", type=int, default=42, help="Master deterministic seed")
    parser.add_argument("--variant-of", default="", help="Generate a single custom variant of an existing ID (e.g. HUM_0501)")
    parser.add_argument("--name", default="", help="Custom name for --variant-of")
    parser.add_argument("--height", type=float, default=0.0, help="Custom height (m) for --variant-of")
    parser.add_argument("--primary", default="", help="Override primary hex color")
    parser.add_argument("--secondary", default="", help="Override secondary hex color")
    parser.add_argument("--accent", default="", help="Override accent hex color")
    parser.add_argument("--emissive", default="", help="Override emissive hex color")
    parser.add_argument("--no-split", action="store_true", help="Skip writing split category JSON files")
    args = parser.parse_args()

    out_root = Path(args.out).resolve()
    t0 = time.time()

    catalog = build_catalog(
        n_monsters=args.monsters,
        n_animals=args.animals,
        n_humanoids=args.humanoids,
        master_seed=args.seed,
    )

    if args.variant_of:
        matches = [e for e in catalog if e["id"].upper() == args.variant_of.upper()]
        if not matches:
            print(f"ERROR: Character ID '{args.variant_of}' not found.", file=sys.stderr)
            return 1
        e = json.loads(json.dumps(matches[0]))
        e["id"] = f"{e['id']}_VAR"
        if args.name:
            e["name"] = args.name
        if args.height > 0:
            e["target_height_m"] = args.height
        if args.primary:
            e["colors"]["primary"] = args.primary
        if args.secondary:
            e["colors"]["secondary"] = args.secondary
        if args.accent:
            e["colors"]["accent"] = args.accent
        if args.emissive:
            e["colors"]["emissive"] = args.emissive
        e["model_path"] = f"variants/{e['id'].lower()}.glb"
        res = _generate_one(e, out_root)
        print(json.dumps(res, indent=2))
        return 0

    completed: List[dict] = []
    total = len(catalog)
    print(f"Generating {total} game-ready .glb characters into {out_root} ...")

    for i, entry in enumerate(catalog, 1):
        completed.append(_generate_one(entry, out_root))
        if i % 150 == 0 or i == total:
            elapsed = time.time() - t0
            print(f"  [{i:4d}/{total}] {i / elapsed:6.1f} models/sec ({elapsed:.1f}s elapsed)")

    # Write catalogs
    cat_dir = out_root / "catalog"
    cat_dir.mkdir(parents=True, exist_ok=True)
    with (cat_dir / "characters.json").open("w", encoding="utf-8") as f:
        json.dump(completed, f, separators=(",", ":"))
    _write_csv(cat_dir / "characters.csv", completed)

    if not args.no_split:
        for key, fname in (("Monster", "monsters.json"), ("Animal", "animals.json"), ("Humanoid", "humanoids.json")):
            sub = [e for e in completed if e["super_category"] == key]
            with (cat_dir / fname).open("w", encoding="utf-8") as f:
                json.dump(sub, f, separators=(",", ":"))

    total_bytes = sum(e["file_size_bytes"] for e in completed)
    total_tris = sum(e["triangles"] for e in completed)
    total_verts = sum(e["vertices"] for e in completed)
    by_super = Counter(e["super_category"] for e in completed)
    by_sub = Counter(f"{e['super_category']} / {e['sub_category']}" for e in completed)
    by_biome = Counter(b for e in completed for b in e["biomes"])
    by_rig = Counter(e["rig_type"] for e in completed)

    summary = {
        "pack_name": "DR-Vibess Open-World 3D Character Pack",
        "world_spec": "50x50 km main landmass + 25 km surrounding ocean ring",
        "format": "glTF 2.0 binary (.glb), Y-up, +Z forward, foot-origin aligned (min.y = 0.0), PBR metallic-roughness, embedded Idle animation",
        "total_characters": len(completed),
        "total_triangles": total_tris,
        "total_vertices": total_verts,
        "total_glb_size_bytes": total_bytes,
        "total_glb_size_mb": round(total_bytes / (1024 * 1024), 2),
        "counts_by_super_category": dict(by_super),
        "counts_by_sub_category": dict(by_sub),
        "counts_by_biome": dict(by_biome.most_common()),
        "counts_by_rig_type": dict(by_rig),
        "generation_seconds": round(time.time() - t0, 2),
        "master_seed": args.seed,
    }
    with (cat_dir / "summary.json").open("w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print(f"\nDONE in {summary['generation_seconds']}s!")
    print(f"  Models : {summary['total_characters']} ({summary['total_glb_size_mb']} MB total)")
    print(f"  Tris   : {total_tris:,}  |  Verts: {total_verts:,}")
    for k, v in by_sub.items():
        print(f"    - {k}: {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
