"""Coordinate mapping and mesh preparation shared by the checks and the exporters.

Convention: 1 Blender unit = 1 Roblox stud, Z is up in Blender, and a model's front faces -Y.
"""
import bpy
from mathutils import Matrix, Vector

TRI_LIMIT = 20_000   # Roblox triangle limit for one mesh
MAX_SIZE = 2048      # Roblox maximum size of a part along any axis

FBX_SETTINGS = dict(
    use_selection=True, object_types={"MESH"}, mesh_smooth_type="FACE", use_mesh_modifiers=True,
    path_mode="COPY", embed_textures=True, axis_forward="-Z", axis_up="Y",
    apply_scale_options="FBX_SCALE_ALL", bake_anim=False, add_leaf_bones=False,
)


def roblox_size(dimensions):
    """Blender (x, y, z) extents -> Roblox (X, Y, Z) extents."""
    return Vector((dimensions[0], dimensions[2], dimensions[1]))


def roblox_position(location):
    """Where a Blender world position lands in a Roblox place after File > Import 3D.

    The 3D Importer mirrors placement along Z relative to the plain FBX axis conversion,
    so Blender +Y maps to Roblox +Z. See docs/importer-traps.md.
    """
    return Vector((location[0], location[2], location[1]))


def mesh_objects(objects):
    return [o for o in objects if o.type == "MESH"]


def baked_mesh(obj):
    """A new Mesh with modifiers and the full world transform applied. The caller removes it."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(depsgraph), depsgraph=depsgraph)
    matrix = obj.matrix_world.copy()
    mesh.transform(matrix)
    if matrix.determinant() < 0:  # mirrored objects would otherwise export inside out
        mesh.flip_normals()
    mesh.update()
    return mesh


def bounds(points):
    points = list(points)
    low = Vector(tuple(min(p[i] for p in points) for i in range(3)))
    high = Vector(tuple(max(p[i] for p in points) for i in range(3)))
    return low, high


class TemporaryCopies:
    """Export-ready copies of objects, named like the originals, removed again on exit.

    The scene the artist is working in is left exactly as it was.
    """

    def __init__(self, objects):
        self.objects = mesh_objects(objects)

    def __enter__(self):
        context = bpy.context
        self.selected = list(context.selected_objects)
        self.active = context.view_layer.objects.active
        self.names = [(o, o.name) for o in self.objects]
        meshes = [baked_mesh(o) for o in self.objects]
        for obj, name in self.names:
            obj.name = name + ".source"
        self.copies = []
        for mesh, (_, name) in zip(meshes, self.names):
            mesh.name = name
            copy = bpy.data.objects.new(name, mesh)
            copy.matrix_world = Matrix.Identity(4)
            context.scene.collection.objects.link(copy)
            self.copies.append(copy)
        return self.copies

    def __exit__(self, *exc):
        for copy in self.copies:
            mesh = copy.data
            bpy.data.objects.remove(copy)
            bpy.data.meshes.remove(mesh)
        for obj, name in self.names:
            obj.name = name
        for obj in bpy.context.selected_objects:
            obj.select_set(False)
        for obj in self.selected:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = self.active
        return False


def export_fbx(objects, path):
    for obj in bpy.context.selected_objects:
        obj.select_set(False)
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.fbx(filepath=path, **FBX_SETTINGS)
    return path
