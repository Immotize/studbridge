"""Turn flat material colours into one palette texture.

Roblox's 3D Importer ignores FBX material colours, so an untextured model arrives grey.
Embedding a small palette image and pointing every face's UVs at its colour fixes that, and
leaves one material per mesh (so one MeshPart per object).
"""
import math

import bpy

from . import checks

SWATCH = 16
MATERIAL_NAME = "studbridge_palette"


def linear_to_srgb(c):
    c = min(max(c, 0.0), 1.0)
    return c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def material_color(material):
    """The material's flat colour as sRGB bytes (what a colour picker would show)."""
    if material is None:
        linear = (0.8, 0.8, 0.8)
    else:
        linear = material.diffuse_color[:3]
        if material.use_nodes:
            node = next((n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if node:
                linear = node.inputs["Base Color"].default_value[:3]
    return tuple(round(linear_to_srgb(c) * 255) for c in linear)


def apply_palette(objects, image_path):
    """Recolour export copies in place. Objects with node-driven colours are left untouched.

    Returns the list of sRGB colours in the palette. Only call this on temporary copies.
    """
    targets = [o for o in objects if not any(checks.has_linked_base_color(m) for m in o.data.materials)]
    colors, faces = [], []
    for obj in targets:
        materials = list(obj.data.materials)
        for polygon in obj.data.polygons:
            material = materials[polygon.material_index] if polygon.material_index < len(materials) else None
            color = material_color(material)
            if color not in colors:
                colors.append(color)
            faces.append((obj, polygon.index, colors.index(color)))
    if not colors:
        return []

    grid = max(1, math.ceil(math.sqrt(len(colors))))
    size = 2 ** math.ceil(math.log2(grid * SWATCH))
    cell = size // grid
    pixels = [0.0] * (size * size * 4)
    for index, color in enumerate(colors):
        column, row = index % grid, index // grid
        rgba = [color[0] / 255, color[1] / 255, color[2] / 255, 1.0]
        for y in range(size - (row + 1) * cell, size - row * cell):
            for x in range(column * cell, (column + 1) * cell):
                pixels[(y * size + x) * 4:(y * size + x) * 4 + 4] = rgba

    image = bpy.data.images.new(MATERIAL_NAME, size, size, alpha=False)
    image.pixels.foreach_set(pixels)
    image.filepath_raw = image_path
    image.file_format = "PNG"
    image.save()

    material = bpy.data.materials.new(MATERIAL_NAME)
    material.use_nodes = True
    tree = material.node_tree
    shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    texture = tree.nodes.new("ShaderNodeTexImage")
    texture.image = image
    texture.interpolation = "Closest"
    tree.links.new(texture.outputs["Color"], shader.inputs["Base Color"])

    for obj in targets:
        mesh = obj.data
        while mesh.uv_layers:
            mesh.uv_layers.remove(mesh.uv_layers[0])
        mesh.uv_layers.new(name="UVMap")
    for obj, polygon_index, color_index in faces:
        polygon = obj.data.polygons[polygon_index]
        column, row = color_index % grid, color_index // grid
        uv = ((column + 0.5) * cell / size, 1 - (row + 0.5) * cell / size)
        layer = obj.data.uv_layers[0]
        for loop in polygon.loop_indices:
            layer.data[loop].uv = uv
    for obj in targets:
        obj.data.materials.clear()
        obj.data.materials.append(material)
        for polygon in obj.data.polygons:
            polygon.material_index = 0
    return colors


def discard_palette():
    for material in [m for m in bpy.data.materials if m.name.startswith(MATERIAL_NAME)]:
        bpy.data.materials.remove(material)
    for image in [i for i in bpy.data.images if i.name.startswith(MATERIAL_NAME)]:
        bpy.data.images.remove(image)
