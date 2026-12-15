# Podlesí – first street kit

Original architecture, signs, fixtures and procedurally painted atlas. Blender 4.5.17 LTS on Apple Silicon. No reference images, downloaded meshes or external fonts are embedded. The pub sign uses Georgia Bold, Pekárna uses Trebuchet MS Bold Italic and Drogerie uses Verdana. Only the final words are outlined; no typeface data is distributed. House numbers and the menu board use Blender’s internal Bfont. Regeneration requires these installed system fonts in macOS Supplemental or MYWORLD_FONTS. The FBX files and Blender scene can be opened without the fonts. The authoring scene has a packed copy of the atlas; the generic floor, sun and camera are for inspecting the models only.

Run these from the source directory. Use a copy to experiment: the generator replaces its own source scene, stats and exports. It does not update a Unity project.

    B="$HOME/Applications/Blender.app/Contents/MacOS/Blender"
    "$B" -b --factory-startup --python-exit-code 1 -P make_street.py -P check_street.py -- preview

Use `-- signs` or `-- house` for signage or residential previews. Without any preview switch, only exports and checks are run. The PNG previews show the three model exteriors under studio lighting in Blender, not gameplay. The four FBXs are each a single static mesh with two opaque material slots sharing one 2048 × 2048 sRGB atlas (`MW_Architecture.png`).

| Asset | Ground footprint, m | Triangles | Forward features |
|---|---:|---:|---|
| Hostinec | 16 × 10 | 20,513 | Projecting antler sign, inn balcony and flower boxes, awnings, menu board |
| Pekarna | 10 × 9 | 13,228 | Boarded gable, shutters, display shelves, striped awnings |
| Drogerie | 11 × 9 | 9,401 | Stepped centre bay, slate roof, glazed shopfront, stock shelves |
| Dum | 10 × 9 | 8,059 | Unbranded residence with a low roof, two dormers, wood porch and shutters |

Pivots sit on the ground at the footprint centre. Blender front is −Y; FBXs are Y-up, +Z forward export setting, unit scale in FBX, named slots preserved. To confirm the front in your importer, look for the inn's balcony at 6.62 m from the pivot versus 5.66 m at the back. Do not use render bounds as a collider: use the footprint and small local proxies only for low props that warrant them. Keep at least 1.25 m clear between adjacent side walls due to eaves, downpipes and sills. This checkpoint is exterior-only.

Use the same texture on both materials with a white tint. For URP/Lit use metallic 0, smoothness 0.20 on `MW_Architecture`; metallic 0.12, smoothness 0.60 on `MW_ArchGlass`. The latter contains opaque stylised reflections. Import UV0 as-is; do not generate a tiled UV channel over it.
