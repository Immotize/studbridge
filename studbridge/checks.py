"""Find the problems that otherwise only show up after importing into Roblox Studio."""
from dataclasses import dataclass

import bmesh
import bpy
from mathutils import Vector

from . import core

ERROR, WARNING, INFO = "ERROR", "WARNING", "INFO"
COPLANAR_TOLERANCE = 0.002      # studs between two planes that will still z-fight
OVERLAP_TRIANGLE_CAP = 60_000   # the overlap test is skipped above this, and says so


@dataclass(frozen=True)
class Issue:
    level: str
    code: str
    object: str
    message: str

    def __str__(self):
        return f"{self.level:7} {self.code:14} {self.object}: {self.message}"


def has_linked_base_color(material):
    if not material or not material.use_nodes:
        return False
    return any(n.type == "BSDF_PRINCIPLED" and n.inputs["Base Color"].is_linked for n in material.node_tree.nodes)


def check_mesh(name, mesh, materials):
    issues = []

    def add(level, code, message):
        issues.append(Issue(level, code, name, message))

    if not mesh.polygons:
        add(ERROR, "empty", "the mesh has no faces")
        return issues
    triangles = sum(len(p.vertices) - 2 for p in mesh.polygons)
    if triangles > core.TRI_LIMIT:
        add(ERROR, "triangles", f"{triangles} triangles is over the {core.TRI_LIMIT} limit; split or decimate it")
    low, high = core.bounds(v.co for v in mesh.vertices)
    if max(high - low) > core.MAX_SIZE:
        add(ERROR, "size", f"{max(high - low):.0f} studs is over the {core.MAX_SIZE} part size limit")
    used = {i for p in mesh.polygons for i in p.vertices}
    if len(used) < len(mesh.vertices):
        add(WARNING, "loose-verts", f"{len(mesh.vertices) - len(used)} vertices belong to no face")
    bm = bmesh.new()
    bm.from_mesh(mesh)
    open_edges = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    shared = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    bm.free()
    if open_edges:
        add(WARNING, "open-edges", f"{open_edges} open edges; backfaces are invisible in Roblox")
    if shared:
        add(WARNING, "non-manifold", f"{shared} edges are shared by more than two faces")
    if any(has_linked_base_color(m) for m in materials):
        add(WARNING, "textured", "a Base Color is driven by nodes, so the palette bake cannot colour it")
    elif len([m for m in materials if m]) > 1:
        add(INFO, "materials", "several materials; the palette export merges them into one")
    return issues


def _triangles_overlap(a, b, shrink):
    """Separating axis test for two 2D triangles; touching edges do not count."""
    for tri in (a, b):
        for i in range(3):
            edge = tri[(i + 1) % 3] - tri[i]
            axis = Vector((-edge.y, edge.x))
            if axis.length < 1e-9:
                continue
            axis.normalize()
            pa = [axis.dot(p) for p in a]
            pb = [axis.dot(p) for p in b]
            if max(pa) <= min(pb) + shrink or max(pb) <= min(pa) + shrink:
                return False
    return True


def find_overlaps(named_meshes, tolerance=COPLANAR_TOLERANCE):
    """Coplanar, same-facing, overlapping faces between different meshes (these z-fight in game)."""
    triangles = []
    for name, mesh in named_meshes:
        mesh.calc_loop_triangles()
        for tri in mesh.loop_triangles:
            points = [mesh.vertices[i].co.copy() for i in tri.vertices]
            normal = Vector(tri.normal)
            if normal.length < 0.5:
                continue
            triangles.append((normal.dot(points[0]), normal, points, name))
    if len(triangles) > OVERLAP_TRIANGLE_CAP:
        return [Issue(WARNING, "overlap-skip", "scene", f"{len(triangles)} triangles; overlap test not run")]
    pairs = set()
    for cluster in _coplanar_clusters(triangles, tolerance):
        if len({t[3] for t in cluster}) < 2:
            continue
        normal = cluster[0][1]
        u = normal.orthogonal().normalized()
        v = normal.cross(u)
        flat = []
        for _, _, points, name in cluster:
            corners = [Vector((p.dot(u), p.dot(v))) for p in points]
            xs = [c.x for c in corners]
            ys = [c.y for c in corners]
            flat.append((min(xs), max(xs), min(ys), max(ys), corners, name))
        flat.sort(key=lambda f: f[0])  # sweep along x so far-apart triangles are never compared
        for i, (_, max_x, min_y, max_y, corners, name) in enumerate(flat):
            for other_min_x, _, other_min_y, other_max_y, other_corners, other in flat[i + 1:]:
                if other_min_x >= max_x:
                    break
                if name == other or other_min_y >= max_y or other_max_y <= min_y:
                    continue
                key = tuple(sorted((name, other)))
                if key not in pairs and _triangles_overlap(corners, other_corners, tolerance):
                    pairs.add(key)
    return [Issue(WARNING, "z-fighting", a, f"shares a visible plane with {b}; offset one by 0.05 studs")
            for a, b in sorted(pairs)]


def _coplanar_clusters(triangles, tolerance):
    """Group triangles that face the same way and lie within tolerance of one plane."""
    by_normal = {}
    for triangle in triangles:
        by_normal.setdefault(tuple(round(c * 50) for c in triangle[1]), []).append(triangle)
    for group in by_normal.values():
        group.sort(key=lambda t: t[0])
        start = 0
        for i in range(1, len(group) + 1):
            if i == len(group) or group[i][0] - group[i - 1][0] > tolerance:
                yield group[start:i]
                start = i


def check_objects(objects, overlaps=True):
    """All issues for the mesh objects, measured after modifiers and transforms."""
    issues, meshes = [], []
    try:
        for obj in core.mesh_objects(objects):
            mesh = core.baked_mesh(obj)
            meshes.append((obj.name, mesh))
            issues += check_mesh(obj.name, mesh, [slot.material for slot in obj.material_slots])
        if overlaps:
            issues += find_overlaps(meshes)
    finally:
        for _, mesh in meshes:
            bpy.data.meshes.remove(mesh)
    return issues
