"""studbridge: get Blender models into Roblox Studio at the right size, place and colour."""
import bpy

from . import checks, core, export, palette, studs
from .checks import check_objects
from .export import export_kit, export_pieces
from .studs import add_studs

__version__ = "0.1.0"
__all__ = ["add_studs", "check_objects", "export_kit", "export_pieces", "register", "unregister"]

bl_info = {
    "name": "studbridge",
    "author": "Immotize",
    "version": (0, 1, 0),
    "blender": (4, 2, 0),
    "location": "3D Viewport > Sidebar > studbridge",
    "description": "Check and export models for Roblox Studio",
    "category": "Import-Export",
}


def _targets(context):
    selected = core.mesh_objects(context.selected_objects)
    return selected or core.mesh_objects(context.visible_objects)


class STUDBRIDGE_OT_check(bpy.types.Operator):
    bl_idname = "studbridge.check"
    bl_label = "Check for Roblox"
    bl_description = "Check the selected (or all visible) meshes"

    def execute(self, context):
        issues = check_objects(_targets(context))
        for issue in issues:
            print(issue)
        context.scene.studbridge_report = "\n".join(str(i) for i in issues) or "No problems found"
        errors = sum(i.level == checks.ERROR for i in issues)
        self.report({"ERROR" if errors else "INFO"}, f"{errors} errors, {sum(i.level == checks.WARNING for i in issues)} warnings")
        return {"FINISHED"}


class _Export:
    def execute(self, context):
        scene = context.scene
        folder = bpy.path.abspath(scene.studbridge_folder)
        if scene.studbridge_folder.startswith("//") and not bpy.data.filepath:
            self.report({"ERROR"}, "Save the .blend first, or pick an absolute export folder")
            return {"CANCELLED"}
        errors = [i for i in check_objects(_targets(context), overlaps=False) if i.level == checks.ERROR]
        if errors:
            self.report({"ERROR"}, str(errors[0]))
            return {"CANCELLED"}
        try:
            path = self.run(_targets(context), folder, scene)
        except (ValueError, OSError) as error:
            self.report({"ERROR"}, str(error))
            return {"CANCELLED"}
        self.report({"INFO"}, f"Wrote {path}")
        return {"FINISHED"}


class STUDBRIDGE_OT_export_kit(_Export, bpy.types.Operator):
    bl_idname = "studbridge.export_kit"
    bl_label = "Export one FBX"
    bl_description = "One file that keeps the layout"

    def run(self, objects, folder, scene):
        return export_kit(objects, folder, scene.studbridge_name, scene.studbridge_palette)


class STUDBRIDGE_OT_export_pieces(_Export, bpy.types.Operator):
    bl_idname = "studbridge.export_pieces"
    bl_label = "Export pieces + positions"
    bl_description = "One file per object, plus a placement JSON for the Roblox script"

    def run(self, objects, folder, scene):
        return export_pieces(objects, bpy.path.native_pathsep(folder + "/" + scene.studbridge_name), scene.studbridge_name,
                             scene.studbridge_palette)


class STUDBRIDGE_OT_add_studs(bpy.types.Operator):
    bl_idname = "studbridge.add_studs"
    bl_label = "Add studs"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        added = sum(add_studs(o) for o in core.mesh_objects(context.selected_objects))
        self.report({"INFO"}, f"Added {added} studs")
        return {"FINISHED"}


class STUDBRIDGE_PT_panel(bpy.types.Panel):
    bl_idname = "STUDBRIDGE_PT_panel"
    bl_label = "studbridge"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "studbridge"

    def draw(self, context):
        layout, scene = self.layout, context.scene
        layout.operator("studbridge.check", icon="CHECKMARK")
        layout.operator("studbridge.add_studs", icon="MESH_CYLINDER")
        layout.separator()
        layout.prop(scene, "studbridge_folder")
        layout.prop(scene, "studbridge_name")
        layout.prop(scene, "studbridge_palette")
        layout.operator("studbridge.export_kit", icon="EXPORT")
        layout.operator("studbridge.export_pieces", icon="PACKAGE")
        for line in scene.studbridge_report.splitlines()[:12]:
            layout.label(text=line)


CLASSES = (STUDBRIDGE_OT_check, STUDBRIDGE_OT_export_kit, STUDBRIDGE_OT_export_pieces,
           STUDBRIDGE_OT_add_studs, STUDBRIDGE_PT_panel)

PROPERTIES = {
    "studbridge_folder": lambda: bpy.props.StringProperty(name="Folder", subtype="DIR_PATH", default="//export"),
    "studbridge_name": lambda: bpy.props.StringProperty(name="Name", default="Kit"),
    "studbridge_palette": lambda: bpy.props.BoolProperty(name="Bake colours to a palette", default=True),
    "studbridge_report": lambda: bpy.props.StringProperty(default=""),
}


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    for name, make in PROPERTIES.items():
        setattr(bpy.types.Scene, name, make())


def unregister():
    for name in PROPERTIES:
        delattr(bpy.types.Scene, name)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
