"""Real 3D studs on the up-facing faces of a mesh, for hero props."""
import math

import bmesh
import bpy
from mathutils import Vector

STUD_SINK = 0.02  # studs start slightly inside the surface so no face is coplanar with it


def _inside(x, y, polygon, margin):
    def contains(px, py):
        inside = False
        for i, a in enumerate(polygon):
            b = polygon[(i + 1) % len(polygon)]
            if (a.y > py) != (b.y > py) and px < a.x + (py - a.y) / (b.y - a.y) * (b.x - a.x):
                inside = not inside
        return inside

    return all(contains(x + dx, y + dy) for dx, dy in ((0, 0), (margin, 0), (-margin, 0), (0, margin), (0, -margin)))


def stud_positions(obj, spacing=1.0, radius=0.3):
    """World positions of every stud that fits completely on a flat, up-facing face."""
    matrix = obj.matrix_world
    rotation = matrix.to_3x3().inverted_safe().transposed()
    found = []
    for polygon in obj.data.polygons:
        if (rotation @ polygon.normal).normalized().z < 0.999:
            continue
        points = [matrix @ obj.data.vertices[i].co for i in polygon.vertices]
        z = sum(p.z for p in points) / len(points)
        x = math.floor(min(p.x for p in points) / spacing) * spacing + spacing / 2
        while x < max(p.x for p in points):
            y = math.floor(min(p.y for p in points) / spacing) * spacing + spacing / 2
            while y < max(p.y for p in points):
                if _inside(x, y, points, radius * 0.999):
                    found.append(Vector((x, y, z)))
                y += spacing
            x += spacing
    return found


def add_studs(obj, spacing=1.0, radius=0.3, height=0.2, segments=8):
    """Join closed cylinder studs into obj. Returns how many were added.

    Each stud costs 4 * segments - 4 triangles, so keep an eye on the triangle limit.
    """
    positions = stud_positions(obj, spacing, radius)
    if not positions:
        return 0
    to_local = obj.matrix_world.inverted()
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    for centre in positions:
        rings = []
        for z in (centre.z - STUD_SINK, centre.z + height):
            rings.append([bm.verts.new(to_local @ Vector((
                centre.x + radius * math.cos(2 * math.pi * k / segments),
                centre.y + radius * math.sin(2 * math.pi * k / segments), z))) for k in range(segments)])
        bottom, top = rings
        faces = [bm.faces.new(bottom[::-1]), bm.faces.new(top)]
        for k in range(segments):
            n = (k + 1) % segments
            faces.append(bm.faces.new((bottom[k], bottom[n], top[n], top[k])))
        for face in faces:
            face.smooth = False
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return len(positions)
