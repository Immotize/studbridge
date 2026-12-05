# Placement format, version 1

`export_pieces` writes `<name>.placement.json` next to the FBX folder.

```json
{
 "version": 1,
 "units": "studs",
 "pieces": [
  { "name": "Crate", "position": [2.0, 3.0, 1.5], "size": [4.0, 4.0, 4.0] }
 ]
}
```

| Field | Meaning |
| --- | --- |
| `name` | Object name, which is also the FBX file name and the Roblox instance name |
| `position` | The bottom centre of the piece, in Roblox coordinates |
| `size` | The piece's extents in Roblox axes (X, Y, Z); used to catch a wrong import scale |

Rotation and scale are baked into each mesh, so no rotation is stored.

## Axis mapping

| | Blender | Roblox |
| --- | --- | --- |
| Position `(x, y, z)` | `(x, y, z)` | `(x, z, y)` |
| Size `(x, y, z)` | `(x, y, z)` | `(x, z, y)` |

See [importer traps](importer-traps.md) for why Y is not negated.
