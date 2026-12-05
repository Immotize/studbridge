"""Headless entry point.

    blender -b model.blend -P cli.py -- check
    blender -b model.blend -P cli.py -- kit    --out export --name Kit
    blender -b model.blend -P cli.py -- pieces --out export/Pieces --name Pieces

Exit code is 1 when a check finds an error (or, with --strict, any warning).
"""
import argparse
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import studbridge  # noqa: E402


def main(argv):
    parser = argparse.ArgumentParser(prog="studbridge", description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("check", "kit", "pieces"))
    parser.add_argument("--out", default="export", help="output folder")
    parser.add_argument("--name", default="Kit", help="file name stem")
    parser.add_argument("--collection", help="only objects in this collection")
    parser.add_argument("--no-palette", action="store_true", help="keep the original materials")
    parser.add_argument("--strict", action="store_true", help="treat warnings as failures")
    args = parser.parse_args(argv)

    if args.collection:
        if args.collection not in bpy.data.collections:
            print(f"no collection named {args.collection!r}")
            return 2
        source = bpy.data.collections[args.collection].all_objects
    else:
        source = bpy.context.scene.objects
    objects = [o for o in source if o.type == "MESH" and not o.hide_render]
    if not objects:
        print("no mesh objects to work on")
        return 2

    issues = studbridge.check_objects(objects)
    for issue in issues:
        print(issue)
    errors = sum(i.level == "ERROR" for i in issues)
    warnings = sum(i.level == "WARNING" for i in issues)
    print(f"{len(objects)} meshes, {errors} errors, {warnings} warnings")
    if errors or (args.strict and warnings):
        return 1

    if args.command == "kit":
        print("wrote", studbridge.export_kit(objects, args.out, args.name, not args.no_palette))
    elif args.command == "pieces":
        print("wrote", studbridge.export_pieces(objects, args.out, args.name, not args.no_palette))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]))
