# Continuous two-axis MODEL rendering

The old 300 ms tilt activation, heavy filtering and 3-degree image increments
were unsuitable for direct manipulation. MODEL now has its own ModelTiltLens:
no activation gate, a soft-knee .012 g dead zone, One Euro speed-adaptive
filtering and nominal 50 Hz polling. `motion_filter.py` implements the equations
from Casiez, Roussel & Vogel, CHI 2012: https://gery.casiez.net/1euro/.
This is a local implementation, not vendored upstream source; no package or paid
service is required. Per-axis min-cutoff=3 Hz, beta=10, derivative-cutoff=2 Hz,
with normalized tilt units. Actual monotonic sample intervals determine alpha.
These faster rate-control parameters replace the more conservative direct-angle
parameters (1.5/8/1). In an idealized 50 Hz .05 normalized speed step, time to 90%
drops from 140 ms to 80 ms. This measures filter response, not display latency.
TRAFFIC's original
settings are unchanged. Left/right controls angular speed (up to 36°/second),
integrated on every animation tick as in the earlier unrestricted model viewer.
Yaw is bounded to 35° ±25°. Forward/back controls pitch speed up to 36°/second,
bounded to 27° ±15°. Zoom is button-controlled within 0.75×–2×.
Speed tapers through the last 6° yaw / 4° pitch, integrated
analytically for tick-independent limits without overshoot.
Reversing away from a limit restores the full commanded speed. A 9 rad/s spring
is retained only for the separate home trajectory. Stale
samples (>300 ms), hiding or switching tabs stop motion. The app draws
at the panel's request cadence. The former 30 fps time gate could repeat frames
when a request arrived just before its deadline; changed poses now render on
every request. Actual display rate remains hardware-dependent.

Raw level input starts a six-second smootherstep return to yaw 35°/pitch 27° and 1× zoom,
as the spring's target, starting from the currently displayed pose.
Settling adds a short spring tail after the six-second trajectory. Level detection
enters below .012 g on both screen axes and exits above .022 g, overriding the
filtered input tail at rest. Active movements toward center intentionally track
the hand quickly; only entering the level zone triggers slow automatic return.
Regression tests check continuous motion between sensor samples, the 36°/second
rate, tick-independent soft limits, reversal, and slow return. They do not measure
physical display latency or guarantee perceived smoothness.
Full-speed tilt is .20 g; a short near-linear soft-knee mapping replaces the
full-range smoothstep. Small 2° tilts are regression-tested in all four directions
from level. TRAFFIC sensitivity remains unchanged.
The former one-second
table-rest dwell is removed for direct card interaction. Zoom interpolates from
its current value to 1× using the same smootherstep timeline. A zoom-button
press restarts the return from its new scale instead of jumping to an old origin.
New tilt cancels the return immediately; stale data or leaving MODEL stops it.
The renderer adds a low-strength, view-dependent paint sheen to complement the
bounded motion; this is a surface effect, not a blinking screen effect.

## Renderer

Timing diagnostics print bounded p50/p95/max summaries every ten seconds while
MODEL frames are requested. `journalctl --user -u lapis-flight-radar.service`
shows `MODEL timing` with sensor intervals, frame request intervals, latest
sample age, frame computation duration, reply preparation and rendered-pose age.
These do not measure physical panel
presentation latency. Idle gaps over 300 ms are excluded from interval summaries.
Sensor polling subtracts DBus processing time from its 20 ms budget.
`sensor_fresh_ms` separately measures changes in the full-precision raw D-Bus
tuple, allowing gaps up to three seconds; polling frequency is NOT freshness.

Hardware source correction: daemon 0.9.0 ClaimSensor takes `interval_ms`, not Hz.
Installed binary introspection documentation and temporary claims confirm 50 ms
maps to 26 Hz hardware, 20 ms to 52 Hz, 5 ms to 208 Hz, and 2 ms to 416 Hz.
Read-only comparison showed the existing path returning new raw tuples only
every ~0.9 s at the old claim, ~146 ms at 5 ms, and ~78 ms at 2 ms. Raw sysfs
axis reads were also slow, so the app does not bypass the daemon or write sysfs.
Visible MODEL now claims 2 ms, switching back to 50 ms when hidden or leaving
MODEL. Claims are handed over acquire-first and released on disconnect/error.
This is a supported-rate workaround, not a claim of 416 Hz D-Bus delivery; it
uses more sensor power only while MODEL is visible. No root daemon change needed.

`MODEL motion` journal entries contain JSON batches sampled at at most 5 Hz and
flushed alongside timing summaries every ten seconds. Each batch names columns:
monotonic milliseconds, screen-mounted raw acceleration in g, filtered input,
applied speed command, logical yaw/pitch and the pose selected for the latest
display reply (degrees), plus level/return/tilt mode. Display-reply pose is not a
measurement of physical presentation. The in-memory trace holds at most 60 rows;
journal retention follows the system journal settings. No callsigns, locations,
flight records or account information are included. Sampling is MODEL-only.

MODEL rendering now runs in a background thread using a copied UI snapshot.
Only one render is in flight; each completed frame replaces the previous result.
The display protocol replies with that latest result without waiting for another
render. The first frame or a changed aircraft waits at most 100 ms for a
matching result; obsolete view generations are rejected. Native ctypes rendering
releases the GIL, leaving the event loop available for IMU polling. The worker
allows zoom changes during an in-flight render, like yaw changes, so continuous
return-to-default zoom cannot starve frame publication. The header rounds scale to two decimal
places while geometry uses the continuous scale. The worker
targets at most 50 frames/s, pauses outside visible MODEL, and never queues frames.
The faster producer budget gives headroom over the panel's roughly 28 ms request
cadence. Actual throughput depends on render time. MODEL's immutable header and
footer layout is cached by callsign/type/zoom/label (24 entries), avoiding font
layout/rasterization on every tilt update. Geometry and output pixels are unchanged.
Other tabs retain their existing render path. The image resolution and model
geometry are unchanged. Async tests require unrestricted local socket wakeups;
the filesystem/network sandbox can hang Python's executor shutdown.
MODEL snapshots omit whole-feed position prediction and retain only the selected
aircraft and any emergency overlay contact. `snapshot_ms` reports preparation
cost separately; `render_ms` includes snapshot preparation and worker turnaround.

interactive_aircraft.py loads a local shared library through ctypes and caches
geometry and the last eight rendered views. aircraft_raster.c implements an
orthographic depth buffer, smooth vertex lighting, ordered monochrome dithering
and silhouette outlines. It has no external runtime graphics dependencies.
At zoom, geometry is reprojected at full panel resolution. Camera fit adapts
smoothly to elevation, using conservative bounds that do not depend on yaw.

The mesh exporter uses the same six editable Blender studio scenes as the
offline images, including fitted glazing and proper engine assemblies. Large
objects are vertex-clustered to .05 model units; small objects are retained.
Degenerate and duplicate triangles are removed. Paint, glazing/rubber, polished
metal, and control-surface finishes are preserved as separate neutral values.
Exterior skins remain smoothly shaded while fan blades, exhaust hardware,
propellers, wheels, struts and hinges retain crisp mechanical normals. Source
simulation simplifications remain:
airliner gear/interiors are absent, while Cessna fixed gear remains.
Lighting lacks Cycles ray-traced shadows/ambient occlusion, in exchange for
continuous interactive viewpoints. The original atlases remain untouched.

## Rebuild

```bash
gcc -O3 -Wall -Wextra -shared -fPIC aircraft_raster.c -o assets/aircraft/raster.so -lm
# First export A320 from render-review/a320-studio.blend, then the other models:
blender -b render-review/a320-studio.blend --python-exit-code 1 --python export_interactive_mesh.py -- --output assets/aircraft/interactive-a320.mesh
for kind in b738 c172 e175 b38m b789; do
  blender -b "render-review/$kind/$kind-studio.blend" --python-exit-code 1 --python export_interactive_mesh.py -- --output "assets/aircraft/interactive-$kind.mesh" || break
done
python3 benchmark_interactive.py
python3 -m unittest test_core.py
```

The editable `render-review/` Blender scenes referenced above are optional
local review artifacts and are not included in the published repository. The
prebuilt interactive meshes and their original aircraft sources are included;
rebuilding the shared renderer requires only gcc. Blender rebuilds of meshes
require regenerating the review scenes, or using the per-model build scripts
under `assets/aircraft/` and `model-development/`. Use a local Blender install
and the app's Pillow/dbus Python dependencies. raster.so is architecture-specific; rebuild it when
moving hosts. The app never invokes a compiler or Blender at runtime. If loading
fails it shows a cached yaw-only view with an explicit fallback label.

The refined benchmark on this ARM device at 2× zoom (40 uncached angles per
model) gave 9–15 ms mean and <20 ms maximum renderer time across the six models. This does
not include sensor, IPC, UI layout or physical display latency. A rerun is
available via benchmark_interactive.py, with a multi-elevation review image.

## Provenance

interactive-a320.mesh inherits the IDG A320 source and GPL-2.0 notices in
assets/aircraft/idg-a320/PROVENANCE.md. interactive-b738, c172, e175, b38m and
b789 inherit the corresponding assets/aircraft/fg-*/PROVENANCE.md notices and
included licenses (E175 GPL-2.0-or-later, the others GPL-2.0). Keep those original
sources, licenses, credits, studio build scripts and this export script with
distributed derivatives. Geometry is not represented as manufacturer-authored.
