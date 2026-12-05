"""The two export modes: one FBX that keeps its layout, or one FBX per piece plus positions."""
import json
import os
import re

from mathutils import Matrix, Vector

from . import core, palette

PLACEMENT_VERSION = 1


def safe_name(name):
    return re.sub(r"[^A-Za-z0-9_.\- ]", "_", name).strip() or "piece"


def export_kit(objects, out_dir, name="Kit", use_palette=True):
    """One FBX holding every object at its place. Import it once and the layout is already right."""
    if not core.mesh_objects(objects):
        raise ValueError("nothing to export: no mesh objects")
    out_dir = os.path.abspath(out_dir)  # Blender cannot embed an image saved to a relative path
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, safe_name(name) + ".fbx")
    try:
        with core.TemporaryCopies(objects) as copies:
            if use_palette:
                palette.apply_palette(copies, os.path.join(out_dir, safe_name(name) + "_palette.png"))
            core.export_fbx(copies, path)
    finally:
        palette.discard_palette()
    return path


def export_pieces(objects, out_dir, name="Pieces", use_palette=True):
    """One FBX per object with its origin at the bottom centre, and <name>.placement.json.

    Rotation and scale are baked into each mesh, so the JSON only needs positions.
    The JSON is written next to the FBX folder so that folder stays "select all and import".
    """
    objects = core.mesh_objects(objects)
    if not objects:
        raise ValueError("nothing to export: no mesh objects")
    files = [safe_name(o.name) for o in objects]
    if len({f.lower() for f in files}) != len(files):
        raise ValueError("two objects would export to the same file name; rename them")
    out_dir = os.path.abspath(out_dir)
    os.makedirs(out_dir, exist_ok=True)
    pieces = []
    palette_path = os.path.join(os.path.dirname(out_dir), safe_name(name) + "_palette.png")
    try:
        with core.TemporaryCopies(objects) as copies:
            if use_palette:
                palette.apply_palette(copies, palette_path)
            for copy, file_name in zip(copies, files):
                low, high = core.bounds(v.co for v in copy.data.vertices)
                bottom = Vector(((low.x + high.x) / 2, (low.y + high.y) / 2, low.z))
                copy.data.transform(Matrix.Translation(-bottom))
                core.export_fbx([copy], os.path.join(out_dir, file_name + ".fbx"))
                pieces.append({
                    "name": copy.name,
                    "position": [round(c, 4) for c in core.roblox_position(bottom)],
                    "size": [round(c, 4) for c in core.roblox_size(high - low)],
                })
    finally:
        palette.discard_palette()
    sidecar = os.path.join(os.path.dirname(out_dir), safe_name(name) + ".placement.json")
    with open(sidecar, "w", encoding="utf-8") as handle:
        json.dump({"version": PLACEMENT_VERSION, "units": "studs", "pieces": pieces}, handle, indent=1)
    return sidecar
