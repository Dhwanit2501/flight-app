# Citation II detailed business-jet reference — OFFLINE PROTOTYPE

## Identity / recommended mapping

**Cessna Citation II (C550 reference)**. Recommended short generic-review label:
**BIZJET / C550 REF** (or **BUSINESS JET — CITATION II REFERENCE**).
Only **C550** is a direct type match. C551 is closely related but not separately
verified here. Do not call this a Citation X, C750, Citation CJ, Gulfstream,
Learjet, or a type-accurate model of every aircraft assigned generic `jet`.
A generic fallback substitution needs an explicit reference/approximation label.
No installed mapping, runtime code, or other detailed model was changed.

## Source, licensing and attribution

Public upstream: https://github.com/reiszner/Citation
Pinned commit: `e29b3054c194c3bf43ada1d3b519eb929fdb160f`
(2022-11-02; “added: Systems/annunciator.xml”).
Source discovered through public web search and obtained by public HTTPS git.

Upstream `AUTHORS` explicitly licenses `Files: *` **GPL-2+**, attributing
Curtis L. Olson (2004), Ludovic Brenta (2014–2015), and chris_blues (2014–2015).
Original `AUTHORS` and GPL v2 `COPYING` are retained unmodified. Its exception
for carpet/seats/leather PNGs is CC-BY-4.0, attributing Emmanuel PUYBARET / eTeks
and Scopia Visual Interfaces Systems (2014), with color adjustments by chris_blues.
`source/Models/carpet.png` is retained as an original AC texture dependency under
that exception; the full CC-BY-4.0 terms are in AUTHORS. Textures are not sampled
or embedded into LPM1. Other retained textures remain covered by the general
GPL-2+ declaration. Aircraft names are identification, not endorsement.

All copied original files are inventoried and SHA-256 pinned in
`source-manifest.json`. The original authored `Citation-II.blend` is retained
as preferred editable source as well as the AC3D export, XML assembly, set/common
XML, and directly referenced textures. This is an exterior-source subset, not
a runnable FlightGear package. The derivative mesh and conversion modifications
are distributed under GPL-2.0-or-later; preserve attribution and corresponding
source/build scripts if redistributing. No claim of legal clearance beyond the
upstream stated license is made.

## Reproduce

From repository root:

```sh
# Optional network restore; verifies every copied file against the manifest:
python3 model-development/c550/fetch_source.py
blender -b -t 2 \
  --python model-development/c550/build_preview.py
# Requires Pillow; imports installed raster.so without changing assets:
python3 model-development/c550/render_private.py
```

Tested Blender 5.1.1. AC reader is locally vendored from the existing project
reader to prevent later runtime edits changing the conversion. Output is
`interactive-c550.mesh`, LPM1 header plus **135,317 triangle records × 19 floats**.
`build-report.json` records bounds, object triangle counts, exclusions, and hash.
No decimation, procedural replacement geometry, invented windows, or stretched
engines. Authentic cockpit glazing, side window glazing, nacelles, intakes,
engine cones/fans, tail, wings and flight-control surface geometry come directly
from the original AC3D vertices.

## Assembly / rendering decisions and caveats

The root XML resolves `Citation-II.ac`: both engines, pylons, exterior and
windows are already positioned in that root model. XML children are cabin,
flightdeck, lighting, effects, humans and ground equipment — not detached engines.
We intentionally omit those children (listed in build report) because this is an
opaque-glazing exterior review. The cockpit *windows and frames* are authentic;
this is not an instrument-panel/interior simulation.

XML variant 0 is standard Citation II; variant 1 nozzle covers are excluded.
Only slow fan/turbine surfaces are kept, not overlapping fast/medium texture
billboards. Emissive light billboards/coronas are omitted. AC local hierarchy
translations are respected. Static authored pose is retained, with neutral
surfaces, closed doors and retracted gear as authored; FlightGear dynamic
animations, controls, effects, wing flex and lighting are not evaluated.
AC `(aft,up,right)` is changed to `(aft,right,up)`, winding is flipped, and
Blender recalculates smooth vertex normals per source object/material to retain
seams. Object/material semantic grayscale tones replace textures. Original
glazing is rendered opaque dark to remain legible in the monochrome renderer;
no transparency or livery artwork is represented.

Private installed-rasterizer ctypes review: `private-review.png`, six views,
400×160 each. Inspected both side profiles, front, three-quarter, high and reverse
views: cockpit panes and cabin window row are visible, paired intakes present,
and complete empennage/wing shape coherent. Measured ~27.8 ms/frame for 36 yaw
samples on this device (not a UI performance guarantee). This is substantially
heavier than schematic fallback geometry. Review before deployment; never install
silently or claim generic business-jet identity is exact.
