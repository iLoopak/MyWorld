# MyWorld · první chodníky ke vchodům (WIP, čeká kontrolu v Playeru)

Use the original 04-ulice-unity sample in ArtSource/Vzorkovnice: the existing slab colour, grain and longitudinal UV phase are unchanged. Stone plaza remains distinct; one narrow flush settling/gutter band divides setts from the main sidewalk. No decoration is meant to conceal a mismatched edge.

## Files
- `MyWorldTownPaving.cs` → `Assets/MyWorld/`.
- `Surface.patch` → small change to defer/complete flat town geometry; unchanged road, trail, brook, terrain grading.
- `Entry.patch` → merge guide near BuildStreet/Place. Add the actual new parcel placements separately after importing the new assets. Don't replace unrelated Entry changes.
- `collider-proof.cs.txt` → optional proof hook for the native harness.

Keep `Mark`, `GroundY`, `CanPlant`, and the procedural road materials unchanged. The solver cuts the existing flat ground at the approach/no-approach boundaries: each plan point owns one surface, not overlapping grass and a decorative slab. Stock roadside tile material, old square material, and one existing Kerb material are reused. The path tile v-coordinate follows the road alignment.

## Data measured from Blender source
Asset units = metres, +Y up, local outward = −Z (standard imported frontage). Local porch dimensions are in the profile table. Original closed buildings keep their full simple footprint colliders; the sill colliders use the actual measured front, rear and elevation. The new two retain the portal cutouts plus closed door face. New parcels:
- Radnice: `Place("Radnice",-42.35f,12f,-90f)`, sightline across square. Clear portal width 2.882 m, land nose 2.80 m. Square paving reaches beneath facade at x −37.35, not only to nose around x −36.69.
- RohovyDum: `Place("RohovyDum",12.8f,-19.5f,90f)`, separate frontage in east row. Near nose 1.651 m. Assets retain their own trim, steps and plinth.
- Studna is furniture. Leave out of approach profile; if added, use a measured small collider. Both view and walk to Radnice should remain clear of it.

No change to the player's step height or collider radii, vehicle code, or square dimensions except the surveyed local civic connection.

## Verification so far
`dotnet run -c Release` builds against the selected Unity 6000.3.29f1 assemblies and uses real mesh geometry calculations (no mock mesh). Unity itself was not launched in this lane.
- 4,345 lateral/longitudinal paved-path checks near 8 doors; none crossed grass. 0% approach grade, minimum nose clear width 1.65 m, tallest individual tread riser 9.8 cm; actual lowest-to-highest tread faces independently checked against all 6 exported FBXs (parser fbx_vertices.py), not a render AABB.
- 83 disjoint planar areas, 166 front-facing triangles, no slivers. Area sum agrees with the exact two-town-flank rectangle within 0.001 m²; no vestigial grass triangles in the carved area. No infringement on the protected ±5.8 m of sidewalk and carriageway.
- `-legacyTownPaving` shows old material fill with same assets/cameras, `-worldProof` renders normal baseline view 01 and lower eye 08/09/10. Compare goal: no grass band at either storefront, Radnice porch appears borne by square, facade approaches on both sides meet the main footway without weird texture flips. Confirm native ground ray and walking proof (including the controller at the thresholds) before calling approved.

Catalogue addendum (after in-game review): update an existing 04 street sample or add a new card only with side-by-side same-eye captures. This is a material/through-path sample, not a new city-model style.
