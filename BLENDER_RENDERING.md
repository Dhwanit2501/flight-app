# Offline Blender aircraft rendering

MODEL now primarily uses continuous CPU rendering of exported meshes; the
offline Cycles atlases below are preserved for fallback and visual reference.
See INTERACTIVE_RENDERING.md for the active rendering path and benchmarks.

Blender 5.1.1 ARM was used as an optional offline build tool. Set `BLENDER`
to your local Blender executable (for example, `BLENDER=blender`).

Nixpkgs revision: `95ca1e203c0750115fd4a6f17d5a245dfe6b1edd`.
Blender store output: `/nix/store/ci8p8zrgagwckqvfzpvlsnn0yy14q497-blender-5.1.1`.
Dependencies took approximately 907 MiB to download / 3.5 GiB installed. This
does not replace the app's Python dependencies or install a running service.

The tested host is ARM64 with 8 logical CPUs and about 8 GB RAM. CPU Cycles
rendering works without a display server. Use four threads and low priority
while the radar is running. Rendering is a build step, never done by the app.

## Rebuild

Use the app's Pillow-enabled Python environment for the Python scripts:

```bash
python3 export_blender_markings.py
"$BLENDER" -b -t 4 --python-exit-code 1 --python blender_aircraft.py -- --output render-review --frames 0,30,60,90 --samples 32
python3 convert_blender_views.py render-review
```

Review `render-review/panel-review.png` at native size. For a complete rotation:

```bash
nice -n 10 "$BLENDER" -b -t 4 --python-exit-code 1 --python blender_aircraft.py -- --output render-review --frames all --samples 32
python3 convert_blender_views.py render-review --atlas render-review/a320-atlas.png
```

The conversion rejects missing frames and clipped/empty silhouettes. Inspect
the result before copying it to `assets/aircraft/views-a320-360x144.png` and
restarting Flight App. Keep a copy of the previous atlas before replacement.
The existing 120-frame / 6 FPS playback requires no application changes.

The expanded MODEL layout uses a 400×160 viewport (about 11% larger in each
dimension). Reconvert the same full-resolution Blender frames with:
`python3 convert_blender_views.py render-review --expanded --atlas assets/aircraft/views-a320-400x160.png`.
The model label moves to the footer to preserve vertical space. Other aircraft
use scaled cached views until native expanded renders are available.

## Geometry and licensing

Blender uses original AC3D geometry (not the clustered display mesh), retaining
the fuselage, wings, tail, nacelles, pylons, wingtip fences and engine interiors.
Source geometry is pinned GPL-2.0 material from IDG-A32X; see
`assets/aircraft/idg-a320/PROVENANCE.md` and the included license/credits.

Window/door markings are illustrative geometry exported from the existing
renderer, not an exact airline livery. The preparation code is included. Review-scene outputs under `render-review/`
are intentionally not committed; rebuild them locally if needed.

The AC3D up-axis conversion reverses winding. Normal correction preserves
authored surface orientation; topology-wide normal recalculation is avoided
because it proved very slow on the overlapping simulation geometry.

The scene uses orthographic cameras, three area lights, material-specific
roughness/metal response, smooth exterior normals, crisp mechanical-part
normals, and Cycles CPU ray tracing. Source material metadata now survives the
A320 and 737-800 imports as well as the common-aircraft pack. Control surfaces,
glazing/rubber, polished engine metal and neutral paint use separate finishes.
RGBA output is rendered at 720×288 then downsampled
to panel resolution, with fixed ordered dithering and silhouette preservation.
The models listed below use Blender atlases; unsupported types retain the
earlier schematic renderer.

## Boeing 737-800

The pinned FlightGear GPL-2.0 exterior has its own geometry, modeled windows,
engine assemblies and winglets. See `assets/aircraft/fg-b738/PROVENANCE.md`.
No A320 window overlays are applied. Rebuild independently without modifying
the A320 atlas:

```bash
nice -n 10 "$BLENDER" -b -t 4 --python-exit-code 1 --python blender_aircraft.py -- --model b738 --output render-review/b738 --frames all --samples 24
python3 convert_blender_views.py render-review/b738 --model b738
python3 convert_blender_views.py render-review/b738 --model b738 --expanded --atlas assets/aircraft/views-b738-400x160.png
```

B738 displays `737-800 3D`; other NG variants show `B738 REF`. MAX aircraft
use their separate model below. The 737 atlas is also reused for
smaller viewports with aspect-ratio-preserving scaling.

## Common-aircraft pack

Selected from the user's cached traffic types, not a claim about global fleet
rankings: C172, B38M and E75L are especially common in this app's cache. B789
adds a distinct widebody silhouette. Build IDs are `c172`, `b38m`, `e175`, `b789`.
Each source is pinned, with original geometry, license and credits in its
`assets/aircraft/fg-*/` directory. No textures or geometry are downloaded at runtime.

```bash
for kind in c172 e175 b38m b789; do
  nice -n 15 "$BLENDER" -b -t 3 --python-exit-code 1 --python blender_aircraft.py -- --model "$kind" --output "render-review/$kind" --frames all --samples 24 || break
  python3 convert_blender_views.py "render-review/$kind" --model "$kind" --expanded --atlas "assets/aircraft/views-$kind-400x160.png" || break
done
python3 preview_aircraft_pack.py
python3 -m unittest test_core.py
```

Definitions in `aircraft_models.py` remove inappropriate simulation objects
before normalizing display scale and centering. Fixed landing gear is retained
on the Cessna; airliner gear is omitted. Cessna lighting sprites, interaction
hotspots, tie-downs and maintenance accessories are omitted. Source glazing,
dark materials and engine interiors are retained in neutral monochrome form.
MAX cabin windows are illustrative surface-fitted geometry, not livery textures.
These are display models, not complete flight simulator states.

The A320 uses its detailed native cabin and cockpit window geometry without the
older illustrative overlay. The E175 retains its 19 authored cabin windows per
side and adds narrow surface-fitted bezels around them, following each window's
native position and dimensions. Glazing has a separate low-roughness reflective
finish instead of sharing the engine-interior material.

E175 resolves E75L/E75S feed aliases, without claiming every winglet option.
C172 is labeled C172P REF. Other MAX/787/E170 variants explicitly use REF labels.
Existing A320 and 737-800 atlases are not overwritten by the pack build.
At most two three-thread render jobs were used concurrently, at low priority.
