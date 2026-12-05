# Roblox importer traps

Notes from getting studded maps and models out of Blender and into Studio.

- **Material colours are ignored.** An FBX with only material base colours imports grey. Embed a
  texture, or set `Color3` on each MeshPart afterwards. studbridge embeds a palette.
- **One material becomes one MeshPart.** A mesh with five materials arrives as five parts.
- **Pivots are centred.** Imported meshes pivot from their middle. `place-pieces.luau` resets each
  piece to an upright bottom-centre pivot.
- **Placement along Z is mirrored.** Compared with the plain FBX axis conversion
  `(x, z, -y)`, pieces land correctly with `(x, z, +y)`. This was found on one real import of an
  off-centre model. If your pieces land mirrored, please open an issue with your Studio version.
- **Orientation:** confirm with an asymmetric test piece once per project before a big batch.
- **Scripts cannot run the 3D Importer.** Importing is always a manual step, so keep every FBX for
  a batch flat in one folder and select them all at once.
- **Z-fighting:** two visible faces on the same plane flicker. Offset one by about 0.05 studs, or
  sink parts into each other.
