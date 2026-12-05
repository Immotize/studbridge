"""Renders images/hero.png from the example scene.

    blender -b --factory-startup -P examples/render.py
"""
import math
import os
import sys
import tempfile

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import models  # noqa: E402
import studbridge  # noqa: E402

for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj)
objects = models.build_scene()
# render what is actually exported: re-import the FBX, so colours come from the embedded palette
folder = tempfile.mkdtemp()
path = studbridge.export_kit(objects, folder, "Hero")
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj)
bpy.ops.import_scene.fbx(filepath=path)

scene = bpy.context.scene
for engine in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
    try:
        scene.render.engine = engine
        break
    except TypeError:
        pass
scene.view_settings.view_transform = "Standard"
world = bpy.data.worlds.new("sky")
scene.world = world
world.use_nodes = True
background = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
background.inputs["Color"].default_value = (0.36, 0.55, 0.82, 1)
background.inputs["Strength"].default_value = 0.8

sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 3.2
sun.rotation_euler = (math.radians(46), math.radians(10), math.radians(-35))
scene.collection.objects.link(sun)

camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
scene.collection.objects.link(camera)
scene.camera = camera
target = Vector((0.2, 0, 5.0))
camera.location = target + Vector((-0.55, -1.0, 0.55)).normalized() * 49
camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
camera.data.lens = 70

scene.render.resolution_x, scene.render.resolution_y = 1600, 1000
scene.render.filepath = os.path.join(os.path.dirname(HERE), "images", "hero.png")
bpy.ops.render.render(write_still=True)
print("wrote", scene.render.filepath)
