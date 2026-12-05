"""Small original example models, built from code.

    blender -b --factory-startup -P examples/models.py -- --out examples/output
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import studbridge  # noqa: E402


def material(name, hex_color):
    found = bpy.data.materials.get(name)
    if found:
        return found
    srgb = [int(hex_color[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]
    made = bpy.data.materials.new(name)
    made.use_nodes = True
    shader = next(n for n in made.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = (*linear, 1)
    shader.inputs["Roughness"].default_value = 0.7
    made.diffuse_color = (*linear, 1)
    return made


class Builder:
    """Collects closed boxes and prisms into one object."""

    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.materials = []

    def _slot(self, mat):
        if mat not in self.materials:
            self.materials.append(mat)
        return self.materials.index(mat)

    def prism(self, rings, mat, bevel=0.0):
        part = bmesh.new()
        verts = [[part.verts.new(p) for p in ring] for ring in rings]
        sides = len(rings[0])
        part.faces.new(verts[0][::-1])
        part.faces.new(verts[-1])
        for lower, upper in zip(verts, verts[1:]):
            for k in range(sides):
                n = (k + 1) % sides
                part.faces.new((lower[k], lower[n], upper[n], upper[k]))
        bmesh.ops.recalc_face_normals(part, faces=part.faces)
        if bevel:
            bmesh.ops.bevel(part, geom=list(part.edges), offset=bevel, segments=1, affect="EDGES",
                            clamp_overlap=True)
        index = self._slot(mat)
        for face in part.faces:
            face.material_index = index
        temp = bpy.data.meshes.new("part")
        part.to_mesh(temp)
        part.free()
        self.bm.from_mesh(temp)
        bpy.data.meshes.remove(temp)

    def box(self, low, high, mat, bevel=0.0):
        (x0, y0, z0), (x1, y1, z1) = low, high
        self.prism([[(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)] for z in (z0, z1)], mat, bevel)

    def round(self, centre, radii, heights, mat, sides=8, bevel=0.0):
        cx, cy = centre
        rings = [[(cx + r * math.cos((k + 0.5) * 2 * math.pi / sides),
                   cy + r * math.sin((k + 0.5) * 2 * math.pi / sides), z) for k in range(sides)]
                 for r, z in zip(radii, heights)]
        self.prism(rings, mat, bevel)

    def finish(self, location=(0, 0, 0)):
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        for mat in self.materials:
            mesh.materials.append(mat)
        obj = bpy.data.objects.new(self.name, mesh)
        obj.location = location
        bpy.context.scene.collection.objects.link(obj)
        bpy.context.view_layer.update()
        return obj


def crate(location=(0, 0, 0)):
    wood, trim = material("wood", "C8924E"), material("trim", "7A4F2A")
    b = Builder("Crate")
    b.box((-1.9, -1.9, 0.1), (1.9, 1.9, 3.9), wood, 0.08)
    for x in (-1.7, 1.7):
        for y in (-1.7, 1.7):
            b.box((x - 0.3, y - 0.3, 0.0), (x + 0.3, y + 0.3, 4.0), trim, 0.06)
    for z in (0.3, 3.7):
        for side in (-1.88, 1.88):
            b.box((-1.45, side - 0.14, z - 0.22), (1.45, side + 0.14, z + 0.22), trim, 0.05)
            b.box((side - 0.14, -1.45, z - 0.22), (side + 0.14, 1.45, z + 0.22), trim, 0.05)
    return b.finish(location)


def lamp_post(location=(0, 0, 0)):
    iron, glow = material("iron", "3A4254"), material("glow", "FFD45E")
    b = Builder("LampPost")
    b.round((0, 0), (1.1, 0.9), (0.0, 0.6), iron, bevel=0.08)
    b.round((0, 0), (0.35, 0.28), (0.5, 7.2), iron)
    b.box((-0.75, -0.75, 7.1), (0.75, 0.75, 7.45), iron, 0.06)
    b.box((-0.55, -0.55, 7.4), (0.55, 0.55, 8.6), glow, 0.1)
    for x in (-0.58, 0.58):
        for y in (-0.58, 0.58):
            b.box((x - 0.1, y - 0.1, 7.35), (x + 0.1, y + 0.1, 8.65), iron)
    b.round((0, 0), (1.05, 0.15), (8.55, 9.4), iron, sides=4)
    return b.finish(location)


def arrow(location=(0, 0, 0)):
    """Asymmetric on every axis: import it once to confirm which way your pieces face."""
    red, white = material("red", "D9434E"), material("white", "F2F0EA")
    b = Builder("Arrow")
    b.box((-0.4, -1.0, 0.0), (0.4, 2.0, 0.6), white, 0.05)
    head = [(-1.2, -0.9), (1.2, -0.9), (0.0, -2.8)]
    b.prism([[(x, y, z) for x, y in head] for z in (-0.05, 0.65)], red, 0.05)  # points to -Y, the front
    b.box((0.2, 1.2, 0.55), (0.9, 1.8, 1.4), red, 0.05)  # fin: top, back, +X side
    return b.finish(location)


def island(location=(0, 0, 0)):
    grass, soil, rock = material("grass", "6FBF4B"), material("soil", "8A5A34"), material("rock", "6E6A75")
    b = Builder("Island")
    b.round((0, 0), (5.2, 5.6), (2.4, 3.0), grass, sides=10, bevel=0.1)
    b.round((0, 0), (3.9, 5.1), (1.2, 2.5), soil, sides=10)
    b.round((0, 0), (1.2, 4.0), (-1.4, 1.3), rock, sides=10)
    return b.finish(location)


def tree(location=(0, 0, 0), name="Tree"):
    bark, leaf, light = material("bark", "7A4F2A"), material("leaf", "3F9A55"), material("leaf_light", "5BBF6A")
    b = Builder(name)
    b.round((0, 0), (0.55, 0.4), (0.0, 2.4), bark, sides=6)
    b.round((0, 0), (2.1, 0.5), (2.0, 4.3), leaf, bevel=0.08)
    b.round((0, 0), (1.65, 0.4), (3.3, 5.4), leaf, bevel=0.08)
    b.round((0, 0), (1.2, 0.08), (4.5, 6.6), light, bevel=0.05)
    return b.finish(location)


def build_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    base = island()
    studbridge.add_studs(base, spacing=1.6, radius=0.35, height=0.2)
    big = crate((-0.9, -1.2, 2.965))
    big.scale = (0.68, 0.68, 0.68)
    big.rotation_euler.z = math.radians(-8)
    small = crate((1.9, -2.5, 2.965))
    small.name = "SmallCrate"
    small.scale = (0.4, 0.4, 0.4)
    small.rotation_euler.z = math.radians(24)
    objects = [base, big, small, lamp_post((3.0, 0.9, 2.965)), tree((-2.2, 2.0, 2.965)),
               tree((0.9, 3.3, 2.965), "SmallTree")]
    objects[-1].scale = (0.62, 0.62, 0.62)
    bpy.context.view_layer.update()
    return objects


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = argv[argv.index("--out") + 1] if "--out" in argv else os.path.join(os.path.dirname(__file__), "output")
    objects = build_scene() + [arrow((9.0, 0.0, 0.0))]  # the orientation test piece sits beside the island
    for issue in studbridge.check_objects(objects):
        print(issue)
    print("wrote", studbridge.export_kit(objects, out, "ExampleKit"))
    print("wrote", studbridge.export_pieces(objects, os.path.join(out, "ExamplePieces"), "ExamplePieces"))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(os.path.abspath(out), "example.blend"))
