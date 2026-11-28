# DHC-6-300 Twin Otter — licensed offline prototype

- Recommended label: **DHC-6 Twin Otter (FlightGear)**.
- Recommended exact mapping: ICAO **DHC6 → dhc6** only. Do not use this geometry for ATR 72, Dash 8, or generic turboprops.
- Mesh: `interactive-dhc6.mesh` (21,713 triangles; 1,650,204 bytes).
- Public upstream: https://github.com/FGMEMBERS/DHC6
- Pinned commit: `ed826b950acfe9aed737808f24ddb26a4f9a8c78` (2019-09-22).
- Discovery/verification: `git ls-remote`, then shallow Git clone and inspection of the source, model XML, licence, and authors.
- Licence: **GPL-2.0-or-later**. `source/gui/dialogs/about.xml` identifies the dhc6 program as GNU GPL version 2 or later. `source/docs/COPYING` contains GPL version 2; a verbatim copy is also `LICENSE`. No per-AC3D licence headers were present; this conclusion relies on the upstream aircraft-package licence declaration, not a separate model-author grant.
- Main upstream authors: Syd Adams (initial model, 3D modelling, textures, FDM, etc.); Christian Thiriot (texturing, 3D modelling); Bo Lan (systems, FDM, etc.); Jonathan Schellhase (maintenance, 3D modelling, etc.). Full original attribution, including other contributors, is retained in `source/docs/README.txt`.

## Preserved sources and assembly

The vendored source files are unmodified bytes from the commit above. `source-sha256.json` records their hashes. Geometry is from `Models/dhc-6.ac` and `Models/wheels.ac`. `Models/DHC6.xml` and `Models/wheels.xml` establish assembly and selection. Aircraft set/base XML are retained for context. Only sources needed for this untextured exterior derivative plus licence/attribution context are vendored; the complete aircraft remains available at the pinned upstream commit.

The main AC3D file includes native fuselage, high wing, bracing struts, complete nacelles/intakes/exhausts, BOTH three-blade propellers, spinners, cockpit glazing, passenger glazing, doors, empennage, antenna and control surfaces. The wheel assembly has identity XML offsets. Retains the long nose appropriate to the -300 and fixed wheeled undercarriage; no floats or skis. No generated primitive geometry or fabricated window patches.

Excluded mutually exclusive short nose, float fairings, propeller blur discs/rotating alternate spinners, duplicate interior glazing, interaction hotspots, degenerate helper sphere, and billboard lighting effects. Cabin and flightdeck interiors are not loaded. Static blades are deliberately selected rather than blur discs to show the native authored blades. No animation evaluated: doors closed, controls neutral, gear uncompressed.

## Conversion

`build_preview.py` follows existing PA28/R44/B744 previews: parse AC3D, swap Y/Z, reverse winding, ask Blender for smooth vertex normals, center the bounds, write `LPM1` header `<4sIff` then `<19f` per triangle (three position+normal pairs and one grayscale tone). Geometry/material names preserve normal boundaries; no decimation. Native glass faces get a dark opaque display tone. Source texture/livery imagery is intentionally not used by this grayscale format.

`read_ac.py` is a local copy of the existing Flight Radar AC3D reader, with one necessary material-parser fix: `fields.index('trans', 2)` avoids a material literally named `trans`. No shared parser/runtime was changed.

Build from repository root:

```sh
blender -b -t 2 --python model-development/dhc6/build_preview.py
python3 model-development/dhc6/verify_preview.py /tmp/dhc6-private-review.png
```

Verifier requires Pillow and existing `assets/aircraft/raster.so`. It calls `interactive_aircraft.library().aircraft_render` through ctypes directly, with prototype geometry, without changing asset lookup or mappings. Optional PNG is private QA, not a delivered artifact.

## Validation and caveats

Built in Blender 5.1.1. `build-report.json` records per-object counts and mesh hash. `validation-report.json` records binary length, finite records, unit normals, bound checks, required engines/glazing/blades/wheels, and eight successful renderer orientations. Private 400×160 eight-angle contact sheet was visually inspected: consistent twin-engine/three-blade assembly, native dark cockpit and passenger windows, wing struts, fixed wheels and correct long-nose silhouette. Renderer measured roughly 4.6–7.8 ms/view on this device (single run, not a production performance guarantee).

Source dimensions: approximately 15.745 m long × 19.569 m span × 5.805 m high in this uncompressed pose. Cabin glazing and thin blade edges become small at native panel size. Aircraft detail is deliberately more expensive than a schematic and needs integration/performance acceptance before deployment. This is an old FlightGear source revision, not a manufacturer CAD reference. GPL attribution/licence and corresponding derivative build sources must accompany redistribution. Prototype only: no runtime installation, mapping, UI or asset changes were made.

Conversion/build/verification scripts and generated derivative added 2026-09-23; derivative released under GPL-2.0-or-later. Retain all upstream attribution and licence when distributing.
