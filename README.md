# studbridge

[![tests](https://github.com/Immotize/studbridge/actions/workflows/test.yml/badge.svg)](https://github.com/Immotize/studbridge/actions/workflows/test.yml)

**Get Blender models into Roblox Studio at the right size, in the right place, with their colours.**

![A small floating island with trees, crates and a lamp post, exported and re-imported with studbridge](images/hero.png)

*Rendered in Blender from the exported FBX, so the colours come from the generated palette texture.*

## Why

A model that looks finished in Blender often arrives in Studio with surprises:

| Problem | What studbridge does |
| --- | --- |
| Untextured models arrive grey | Bakes flat material colours into one small palette texture, embedded in the FBX |
| One model splits into many MeshParts | Leaves one material per mesh |
| Pieces arrive piled up or out of place | Exports a whole kit with its layout, or pieces plus a placement file and script |
| Import fails or looks broken | Checks triangle and size limits, open edges and loose vertices first |
| Flickering surfaces in game | Finds overlapping coplanar faces between objects (z-fighting) |

Your scene is never modified: everything happens on temporary copies.

## Install

Built for Blender 4.2 or newer; tested on 4.5.4 LTS.

1. Build the extension zip:
   ```
   blender --command extension build --source-dir studbridge --output-dir dist
   ```
2. In Blender: **Edit > Preferences > Get Extensions > Install from Disk**, and pick the zip.
3. The panel is in the 3D Viewport sidebar (press `N`), under **studbridge**.

## Use

Work at **1 Blender unit = 1 stud**, Z up, with the front of your model facing -Y.

### In the panel

- **Check for Roblox** checks the selected meshes (or all visible ones).
- **Export one FBX** writes a single file that keeps your layout. Start here.
- **Export pieces + positions** writes one FBX per object and a `.placement.json`.
- **Add studs** puts real 3D studs on flat, up-facing faces.

### From the command line

```
blender -b model.blend -P cli.py -- check
blender -b model.blend -P cli.py -- kit    --out export --name Village
blender -b model.blend -P cli.py -- pieces --out export/Pieces --name Pieces
```

Add `--collection Props` to limit what is exported, or `--strict` to fail on warnings.
The exit code is non-zero when a check fails, so it works in build scripts.

### From Python

```python
import studbridge

objects = bpy.context.selected_objects
for issue in studbridge.check_objects(objects):
    print(issue)
studbridge.export_kit(objects, "export", "Village")
```

### In Roblox Studio

For a single FBX: **File > Import 3D**, and you are done.

For separate pieces: import every FBX, paste the `.placement.json` into
[`roblox/place-pieces.luau`](roblox/place-pieces.luau), **select the imported models**, and run it from the
Command Bar. Only the selection is moved.

**First time in a project:** import the arrow from the examples and confirm it faces the way you
expect. If not, set `YAW_DEGREES = 180` in the script.

## Try the examples

```
blender -b --factory-startup -P examples/models.py -- --out examples/output
```

## What the checks report

| Code | Level | Meaning |
| --- | --- | --- |
| `triangles` | error | Over 20,000 triangles in one mesh |
| `size` | error | Over 2048 studs on an axis |
| `empty` | error | No faces |
| `z-fighting` | warning | Two objects share a visible plane |
| `open-edges` | warning | Holes; backfaces are invisible in Roblox |
| `non-manifold` | warning | An edge shared by three or more faces |
| `loose-verts` | warning | Vertices that belong to no face |
| `materials` | info | Several materials; the palette export merges them |
| `textured` | warning | Node-driven colour that the palette cannot bake |

## Status

Early (0.1.0). Be aware of what has and has not been tested:

- The Blender side has automated tests, run on Blender 4.5.4 LTS on Windows and, in CI, on Linux.
- The FBX files are verified by re-importing them into Blender.
- `place-pieces.luau` has **not yet been tested in Studio** in this form. Try it on a copy of your
  place first. The position mapping it relies on comes from one earlier real import; see
  [importer traps](docs/importer-traps.md).
- The palette handles flat colours only. Image textures are left as they are.

Bug reports with a small `.blend` that reproduces the problem are very welcome.

## Development

```
blender -b --factory-startup --python-exit-code 3 -P tests/run_tests.py
```

See [CONTRIBUTING.md](CONTRIBUTING.md) and the [placement format](docs/placement-format.md).

## Licence

The Blender add-on and tools are [GPL-3.0-or-later](LICENSE).
The Studio script in `roblox/` is [MIT](roblox/LICENSE), so you can use it in any game.

studbridge is an independent project and is not affiliated with Roblox or the Blender Foundation.
