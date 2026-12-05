"""Run with:  blender -b --factory-startup -P tests/run_tests.py"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "examples"))
import models  # noqa: E402
import studbridge  # noqa: E402
from studbridge import checks, core, palette  # noqa: E402


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def box(name, low, high, mat=None):
    builder = models.Builder(name)
    builder.box(low, high, mat or models.material("grey", "808080"))
    return builder.finish()


def codes(issues):
    return {i.code for i in issues}


def world_bounds(obj):
    return core.bounds(obj.matrix_world @ v.co for v in obj.data.vertices)


class MappingTests(unittest.TestCase):
    def test_axes(self):
        self.assertEqual(tuple(core.roblox_position((1, 2, 3))), (1, 3, 2))
        self.assertEqual(tuple(core.roblox_size((4, 5, 6))), (4, 6, 5))


class CheckTests(unittest.TestCase):
    def setUp(self):
        reset()

    def test_clean_box_has_no_issues(self):
        self.assertEqual(studbridge.check_objects([box("a", (0, 0, 0), (2, 2, 2))]), [])

    def test_oversize_part(self):
        self.assertIn("size", codes(studbridge.check_objects([box("big", (0, 0, 0), (3000, 1, 1))])))

    def test_triangle_limit(self):
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=110, y_subdivisions=110)
        self.assertIn("triangles", codes(studbridge.check_objects([bpy.context.object])))

    def test_open_edges(self):
        bpy.ops.mesh.primitive_plane_add()
        self.assertIn("open-edges", codes(studbridge.check_objects([bpy.context.object])))

    def test_coplanar_faces_are_reported(self):
        a, b = box("a", (0, 0, 0), (2, 2, 1)), box("b", (1, 1, 0.5), (3, 3, 1))
        self.assertIn("z-fighting", codes(studbridge.check_objects([a, b])))

    def test_offset_faces_are_not_reported(self):
        a, b = box("a", (0, 0, 0), (2, 2, 1)), box("b", (1, 1, 0.5), (3, 3, 1.05))
        self.assertNotIn("z-fighting", codes(studbridge.check_objects([a, b])))

    def test_touching_faces_are_not_reported(self):
        a, b = box("a", (0, 0, 0), (1, 1, 1)), box("b", (1, 0, 0), (2, 1, 1))
        self.assertNotIn("z-fighting", codes(studbridge.check_objects([a, b])))

    def test_textured_material_is_flagged(self):
        mat = bpy.data.materials.new("tex")
        mat.use_nodes = True
        tree = mat.node_tree
        shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
        tree.links.new(tree.nodes.new("ShaderNodeTexImage").outputs["Color"], shader.inputs["Base Color"])
        self.assertIn("textured", codes(studbridge.check_objects([box("t", (0, 0, 0), (1, 1, 1), mat)])))


class ExportTests(unittest.TestCase):
    def setUp(self):
        reset()
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)

    def scene(self):
        red = models.material("red", "D9434E")
        blue = models.material("blue", "2F4F9E")
        a = box("Alpha", (0, 0, 0), (2, 4, 6), red)
        a.data.materials.append(blue)
        a.data.polygons[0].material_index = 1
        b = box("Beta", (-1, -1, -1), (1, 1, 1), blue)
        b.location = (10, 20, 5)
        bpy.context.view_layer.update()
        return [a, b]

    def reimport(self, path):
        reset()
        bpy.ops.import_scene.fbx(filepath=path)
        return {o.name: o for o in bpy.data.objects if o.type == "MESH"}

    def test_kit_keeps_layout_names_and_one_material(self):
        path = studbridge.export_kit(self.scene(), self.folder.name, "Kit")
        meshes = self.reimport(path)
        self.assertEqual(set(meshes), {"Alpha", "Beta"})
        low, high = world_bounds(meshes["Beta"])
        self.assertTrue((low - Vector((9, 19, 4))).length < 1e-3, low)
        self.assertTrue((high - Vector((11, 21, 6))).length < 1e-3, high)
        for mesh in meshes.values():
            self.assertEqual(len(mesh.data.materials), 1)
        self.assertTrue(any(i.packed_file or i.filepath for i in bpy.data.images))

    def test_palette_is_embedded_even_for_a_relative_folder(self):
        objects = self.scene()
        previous = os.getcwd()
        os.chdir(self.folder.name)
        try:
            studbridge.export_kit(objects, "relative/out", "Kit")
        finally:
            os.chdir(previous)
        with open(os.path.join(self.folder.name, "relative", "out", "Kit.fbx"), "rb") as handle:
            self.assertIn(bytes([0x89]) + b"PNG", handle.read())

    def test_export_leaves_the_scene_alone(self):
        objects = self.scene()
        names = sorted(o.name for o in bpy.data.objects)
        materials = len(bpy.data.materials)
        studbridge.export_kit(objects, self.folder.name, "Kit")
        studbridge.export_pieces(objects, os.path.join(self.folder.name, "Pieces"), "Pieces")
        self.assertEqual(sorted(o.name for o in bpy.data.objects), names)
        self.assertEqual(len(bpy.data.materials), materials)
        self.assertEqual(len(objects[0].data.materials), 2)
        self.assertEqual(tuple(objects[1].location), (10, 20, 5))

    def test_pieces_have_bottom_centre_origin_and_positions(self):
        out = os.path.join(self.folder.name, "Pieces")
        sidecar = studbridge.export_pieces(self.scene(), out, "Pieces")
        with open(sidecar, encoding="utf-8") as handle:
            data = json.load(handle)
        by_name = {p["name"]: p for p in data["pieces"]}
        self.assertEqual(by_name["Alpha"]["position"], [1, 0, 2])
        self.assertEqual(by_name["Alpha"]["size"], [2, 6, 4])
        self.assertEqual(by_name["Beta"]["position"], [10, 4, 20])
        self.assertEqual(sorted(os.listdir(out)), ["Alpha.fbx", "Beta.fbx"])
        low, high = world_bounds(self.reimport(os.path.join(out, "Beta.fbx"))["Beta"])
        self.assertTrue((low - Vector((-1, -1, 0))).length < 1e-3, low)
        self.assertTrue((high - Vector((1, 1, 2))).length < 1e-3, high)

    def test_rotation_is_baked_into_the_mesh(self):
        obj = box("Turned", (-2, -1, 0), (2, 1, 1))
        obj.rotation_euler.z = 1.5707963
        bpy.context.view_layer.update()
        sidecar = studbridge.export_pieces([obj], os.path.join(self.folder.name, "P"), "P")
        with open(sidecar, encoding="utf-8") as handle:
            self.assertEqual(json.load(handle)["pieces"][0]["size"], [2, 1, 4])

    def test_palette_pixels_are_the_picked_colours(self):
        objects = self.scene()
        path = os.path.join(self.folder.name, "p.png")
        with core.TemporaryCopies(objects) as copies:
            colors = palette.apply_palette(copies, path)
            image = bpy.data.images.load(path)
            width, height = image.size
            pixels = list(image.pixels)
            for polygon in copies[1].data.polygons:
                uv = copies[1].data.uv_layers[0].data[polygon.loop_start].uv
                at = (int(uv.y * height) * width + int(uv.x * width)) * 4
                self.assertEqual([round(c * 255) for c in pixels[at:at + 3]], [0x2F, 0x4F, 0x9E])
        palette.discard_palette()
        self.assertEqual(sorted(colors), [(0x2F, 0x4F, 0x9E), (0xD9, 0x43, 0x4E)])

    def test_duplicate_file_names_are_refused(self):
        a, b = box("x?", (0, 0, 0), (1, 1, 1)), box("x*", (2, 0, 0), (3, 1, 1))
        with self.assertRaises(ValueError):
            studbridge.export_pieces([a, b], os.path.join(self.folder.name, "P"), "P")

    def test_empty_selection_is_refused(self):
        with self.assertRaises(ValueError):
            studbridge.export_kit([], self.folder.name)


class StudTests(unittest.TestCase):
    def setUp(self):
        reset()

    def test_studs_fit_the_top_face_and_stay_closed(self):
        obj = box("floor", (0, 0, 0), (4, 2, 1))
        self.assertEqual(studbridge.add_studs(obj), 8)
        self.assertEqual(codes(studbridge.check_objects([obj])), set())
        self.assertAlmostEqual(world_bounds(obj)[1].z, 1.2, places=4)


class ExampleAndCliTests(unittest.TestCase):
    def test_examples_have_no_errors_or_z_fighting(self):
        reset()
        issues = studbridge.check_objects(models.build_scene())
        self.assertEqual([str(i) for i in issues if i.level == checks.ERROR or i.code == "z-fighting"], [])

    def test_addon_registers_and_unregisters(self):
        reset()
        studbridge.register()
        self.assertTrue(hasattr(bpy.types.Scene, "studbridge_folder"))
        box("a", (0, 0, 0), (1, 1, 1))
        self.assertEqual(bpy.ops.studbridge.check(), {"FINISHED"})
        studbridge.unregister()
        self.assertFalse(hasattr(bpy.types.Scene, "studbridge_folder"))

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as folder:
            results = {}
            for name, size in (("good", 2), ("bad", 3000)):
                reset()
                box("a", (0, 0, 0), (size, 1, 1))
                blend = os.path.join(folder, name + ".blend")
                bpy.ops.wm.save_as_mainfile(filepath=blend)
                results[name] = subprocess.run(
                    [bpy.app.binary_path, "-b", blend, "--python-exit-code", "3", "-P",
                     os.path.join(ROOT, "cli.py"), "--", "check"], capture_output=True).returncode
            self.assertEqual(results, {"good": 0, "bad": 1})


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
