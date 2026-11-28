# Flight App — Lapis built-in display

A live, interactive flight tracker for the Lapis device's own 400×240 display.
Six screens, driven entirely by the hardware you already have. No web
server, no browser, no dashboard.

```
panel_app.py ──► adsb.lol (ODbL)      live positions
             ──► adsbdb.com           routes, airframes, photos
             ──► ESRI basemaps        map tiles (cached on disk, dithered)
             ──► ai.pamir.Lapis1      CreateWindow + LPFW frame socket
                    └─► 400×240 1-bit panel
             ◄── Fingerprint           Up / Down / Left / Right / Press / Hold
             ◄── Buttons               Up (103) / Down (108) / Home (102) / combos
```

---

## Tilt the Lapis to explore the aircraft

On the **MODEL** page, physically tilting your Lapis changes the aircraft's
view in real time:

- **Tilt left/right** to rotate the aircraft horizontally.
- **Tilt forward/back** to change the viewing elevation.
- **Hold the device level** to begin a gentle return to the default view and 1× zoom.
- Use the **Up/Down buttons** to zoom; tilting controls rotation, not zoom.

Swipe right from **DETAIL** to reach MODEL. Tilt controls rotation speed rather
than mapping the device's angle directly to the model's angle, and movement is
bounded so the aircraft stays easy to inspect. Hidden views do not keep rotating.

![Flight App MODEL view rotating through different aircraft viewing angles](docs/media/flight-app-model-tilt.gif)

*10-second demonstration from the actual model renderer, using scripted
viewing angles and illustrative flight data. This is not a physical recording
of a hand tilting the device. The GIF is enlarged from the 400×240 panel layout.*

## Screens

*Images below are offline previews with illustrative flight data, enlarged from
the 400×240 panel layout—not live captures.*

The panel uses named PATH / TRAFFIC / LIST / DETAIL / MODEL / STATS badges, with a six-stop
page indicator beneath the badge. A filled dot at the top right indicates a
fresh feed; an outlined dot indicates older data. Map telemetry is divided into
separate cells, and zoom / tilt hints sit above the scale bar. Physical Up/Down
buttons zoom PATH and TRAFFIC; on LIST they change the search radius. Fingerprint
Up/Down selects an aircraft, Left/Right changes page, and tap opens DETAIL.
DETAIL displays the aircraft photo and telemetry; a flight trail is shown when
no photo is available. Swipe right to MODEL for a large rotating 3D aircraft
view, using a 400×160 viewport. A320, B738, B38M, E175, B789 and C172P use
bundled GPL exterior geometry; related variants are labeled REF, and other aircraft use
schematic models labeled APPROX. The bottom 25 pixels remain reserved for the device.

For a reproducible offline visual review with sample traffic, run
`python3 preview_ui.py /tmp/radar-ui.png` using the app's Python dependencies.

### PATH

![Flight App path screen — offline preview](docs/media/flight-app-path-screen.png)

**PATH** — the screen you land on. It shows the selected flight's **entire route**
over the chart: the great-circle path with the flown portion drawn solid and the
remainder dotted, origin and destination markers with their codes, and the
aircraft itself sitting on the path with a pulsing ring. The bottom bar carries
altitude, speed, percent flown and distance remaining.

PATH initially auto-fits the route or observed track. The Up/Down zoom controls
then move closer to or farther from that fitted view using the same range presets
as MAP. At 25 nm and closer, the camera centers on the selected airplane rather
than the route midpoint and replaces the compact contact glyph with a larger,
heading-aligned top-down aircraft silhouette. The 10 nm and 5 nm levels provide
close follow views without shrinking live feed coverage below 60 nm.

If the flight has no route on file (private, military, ferry, or a callsign
adsbdb doesn't know), PATH falls back to a map of where the aircraft has actually
been, drawn from its accumulated ground track.

### TRAFFIC (map)

![Flight App traffic screen — offline preview](docs/media/flight-app-traffic-screen.png)

**MAP** — local traffic around the scope centre, with the selected contact
reticle'd and tagged, and nearby airports labelled. This replaced a PPI radar
scope: on a 400×240 mono panel the radar was cluttered and told you less than a
chart does.

On TRAFFIC, tilt toward another aircraft to preview a directional selection
relative to the current aircraft. The confirmation ring fills over 300 ms;
selection switches once per gesture. Return the device level to rearm and
smoothly recenter on the selected aircraft. A neutral dead zone and activation
delay ignore ordinary handling. Tilt selection is disabled on other pages.

### LIST

![Flight App list screen — offline preview](docs/media/flight-app-list-screen.png)

**LIST** — full-screen traffic, nearest first, with an inverted selection bar,
climb/descend trend arrows, column captions and a scrollbar.

Ground traffic is excluded from every screen. A contact disappears as soon as
its ADS-B altitude state reports `ground`.

### DETAIL

![Flight App detail screen — offline preview](docs/media/flight-app-detail-screen.png)

**DETAIL** — one flight: origin → destination with a flown-progress bar, an
aircraft photograph, live telemetry (altitude, speed, vertical rate, distance,
bearing, squawk), and the airframe record. Missing photos fall back to a trail.

### MODEL

![Flight App model screen — offline preview](docs/media/flight-app-model-screen.png)

**MODEL** — a dedicated large tilt-controlled aircraft view, reached by swiping right
from DETAIL. Swipe left to return; swipe up/down to change aircraft.
Physical Up/Down zoom the model through 0.75×, 1×, 1.25×, 1.5× and 2×.
The header shows the current scale. Model zoom is independent of map zoom and
feed range and remains set while switching aircraft/tabs within the session.
Zoom now reprojects the model at panel resolution rather than magnifying pixels.
Close-up wings/tails can extend outside the viewport; zoom out to see the whole
aircraft. Holding Up still hides the app without changing its zoom.
MODEL uses continuous tilt-controlled rotation around the default three-quarter
angle (35° yaw, 27° elevation). Tilt controls speed, not an absolute angle.
Left/right rotates within ±25°, easing through the final 6° at a maximum
36°/second. Forward/back rotates vertically within ±15° of the default elevation,
at up to 36°/second, easing through the final 4°. Tilt does not change zoom;
buttons step to the adjacent zoom preset within 0.75×–2×.
A subtle view-dependent
paint highlight shifts across the surface without a screen-wide flash.
Leveling starts a gentle six-second return to center and restores zoom to 1×;
tilting again immediately takes control. There is no separate table-rest dwell
in this mode. Hidden tabs and stale sensor data stop movement.
MODEL uses the same mounted sensor axes with no activation gate, a soft-edged
dead zone, One Euro speed-adaptive filtering and nominal 50 Hz polling.
The daemon's ClaimSensor argument is an interval in milliseconds, not Hz.
Visible MODEL requests 2 ms (supported hardware ODR 416 Hz); other views/hidden
state use the previous 50 ms claim. This mitigates the daemon/kernel's slow
readout path: fresh D-Bus values measured about 78 ms apart versus ~900 ms
previously. Higher hardware rate is not the same as delivered sample rate.
High-sensitivity MODEL input uses a .012 g dead zone, .022 g level-release
threshold (roughly 1.3° from flat), and full speed at .20 g (roughly 11.5°).
A short soft knee avoids suppressing small deliberate movements.
Each axis uses min-cutoff 3 Hz, beta 10 and derivative-cutoff 2 Hz on normalized
tilt. Filtered speed is integrated every animation tick, including between sensor
readings, with no extra active tracking spring.
The separate six-second home trajectory retains a 9 rad/s spring. Raw level detection uses
hysteresis to prevent small sensor noise from restarting that return.
While MODEL is visible, bounded timing summaries are logged every ten seconds:
sensor interval, frame-request interval, sample age and render duration.
MODEL renders copied snapshots on a background worker with only one render in
flight. Display requests use the latest completed frame, freeing sensor polling
from rasterization delays. Logs also include reply preparation and pose age.
TRAFFIC retains its original
300 ms delay and filtering. More tilt reveals more of that side, within limits.
Automatic spinning is disabled. View angles remain when changing aircraft/tabs,
and stale sensor readings stop rotation. A small local native CPU renderer
provides continuous angles paced by panel requests, smooth normals and
depth-buffered surfaces. Lighting is simpler than the offline Cycles images.
No GPU or network access is needed. Cached atlases remain as a labeled yaw-only
fallback if the native renderer/mesh is unavailable. Rotation is an illustration, not
the live aircraft's bank or attitude. DETAIL photo downloads are enabled.

Bundled exterior: IDG A320 (GPL-2.0). See
`assets/aircraft/idg-a320/PROVENANCE.md` for pinned sources, credits, modifications,
and rebuild instructions. A320-family substitutes are explicitly labeled REF.
Jet, light propeller, turboprop and helicopter schematics are labeled APPROX.
Exterior coverage includes A320, Boeing 737-800 (B738), 737 MAX 8 (B38M),
Embraer E175 (E175/E75L/E75S), Boeing 787-9 (B789), and Cessna 172P.
Each model's pinned source, license and preparation notes are under
`assets/aircraft/`. B736/B737/B739 show B738 REF; other MAX variants show MAX8
REF, E170 shows E175 REF, B788/B78X show B789 REF. C172 shows C172P REF because
the feed type does not resolve the subvariant. Models do not resolve every
individual airframe modification, engine option or winglet option.

The large A320 MODEL animation now uses Blender Cycles renders of the original
geometry, including wingtip fences, engine interiors, and engine mounts. The
panel still plays cached monochrome frames; Blender is an offline development
tool only. See `BLENDER_RENDERING.md` to reproduce this atlas. The simpler
`build_aircraft_views.py --large` pipeline would replace it with the earlier
software-rendered version, so use the Blender pipeline when updating the A320.
The common-aircraft pack also supplies simplified interactive meshes. Preview
the original offline images with `python3 preview_aircraft_pack.py`; preview
the current live renderer and benchmark it with `python3 benchmark_interactive.py`.

The MODEL view includes illustrative cockpit/cabin windows, door outlines, and
recessed intake faces on schematic jets. Markings are attached to the rotating
geometry and shaded for monochrome readability; they do not represent an exact
airline livery. Rebuild both atlas sizes after changing geometry or materials.

Photos are the hardest thing to render in one bit, and the tone handling decides
whether they work. The pipeline takes a **percentile cut of 20% off each end of
the histogram** before dithering, which clamps flat regions (sky, tarmac) to pure
black or white so the subject reads as a photograph. A plain autocontrast leaves
the sky as mid-grey, and a dithered mid-grey sky is a mud field that swallows the
aircraft; equalising is worse still, because it spreads the histogram instead of
clamping it. Side by side on real airframe photos the difference is the
difference between a recognisable aircraft and noise.

---

### STATS

![Flight App stats screen — offline preview](docs/media/flight-app-stats-screen.png)

The STATS page summarizes observed traffic. Counters in this preview are
illustrative, not current live totals.

## Controls

| Gesture / button | Action |
| --- | --- |
| Fingerprint swipe **↑ / ↓** | move the selection through traffic |
| Fingerprint swipe **← / →** | change screen (path ⇄ map ⇄ list ⇄ detail) |
| Fingerprint **tap** | open the selected flight's details |
| Hold **Up** | hide Flight App (hold again to bring it back) |
| Hold **Down** | NEAR ME: jump to the nearest fresh aircraft |
| Press **Up/Down** on PATH or MAP | camera zoom only; traffic range is unchanged |
| Press **Up/Down** on LIST | change traffic range: 5 ⇄ 10 ⇄ 25 ⇄ 60 ⇄ 100 ⇄ 250 nm |
| Turn the **knob** | zoom — but only while Flight App is the window on screen |

The fingerprint sensor (FPC2534) reports real swipe directions, so the app is
navigated by swiping rather than tapping through menus.

Holding **Up** toggles the app: it closes the window and pauses live traffic/map
work, and holding it again brings the window back. Holding **Down** instead runs
NEAR ME. Neither changes the zoom, even though a hold always begins with a press:
each action undoes the zoom its own press caused, and a hold that is reopening a
hidden window ignores its own tail rather than closing the window it just opened.
When Flight App is hidden, it makes no flight-data or map-tile API requests. A single press of either Up or Down also opens it; that first press is consumed as the launch action, and later presses zoom
normally. Fingerprint holds are deliberately ignored so Pomodoro can own that
gesture.

The hold threshold is about half a second, not the two seconds it looks like it
needs — measured with a listener on the button signals: `Pressed` at 10.1 s,
`LongPress` at 10.6 s.

### The knob is shared, so it only drives what is on screen

The USB knob is read nonexclusively and its press is reserved for Pomodoro, so
both apps see the same rotation. Flight App therefore acts on it **only while
its own window is visible** (`acts_on_knob` in `knob_input.py`) and never uses it
to launch itself. Without that rule the knob became a second launcher: with
Flight App closed, turning the knob in Pomodoro opened Flight App and zoomed
it, and did the same on an otherwise idle device. The Up/Down buttons remain the
only way to reopen a hidden Flight App.

**The knob does not change the volume, and that is not something this app can
fix.** It presents as a USB HID keyboard and sends the standard `KEY_VOLUMEUP` /
`KEY_VOLUMEDOWN` codes, so a knob turn on an idle device ought to adjust the
volume. Nothing on the device maps those codes: `lapis-hwserviced`'s button
module acts on `KEY_PROG1/2/3`, `KEY_UP`, `KEY_DOWN`, `KEY_HOME`, `KEY_VENDOR` and
`KEY_POWER` only (the device's own buttons, matched by product name). The
`KEY_VOLUME*` names that appear in that binary are the embedded keycode *name
table* from its `input` crate, not a handler — an easy and costly misreading.

The volume API itself is fine, and was verified by hand:

```
busctl --system get-property ai.pamir.Lapis1 /ai/pamir/Lapis1/Audio ai.pamir.Lapis1.Audio Volume
busctl --system call ai.pamir.Lapis1 /ai/pamir/Lapis1/Audio ai.pamir.Lapis1.Audio SetVolume y 70
```

So the missing piece is a key-to-volume binding at the system level. Writing one
was offered and deliberately declined, so the knob stays as it is.

Note that with the services installed, hiding is a pause, not a stop: the service
keeps running and the monitor is cleared to black rather than left holding a stale
picture. To stop
it, see [Installing it permanently](#installing-it-permanently).

---

## Smoothness and frame rate

The panel's measured frame-request cadence is about **29 ms** (~34 requests/s).
The app defaults to 28 fps for idle/timed redraws, but tab slides and moving
map cameras render on every panel request to avoid a second cap repeating
alternate frames. Actual delivered FPS depends on render cost and the daemon:

- The map raster is **composed once and reused**. Tiles are stitched into a
  mask, then a chart window (land fill + coastline) is composed per frame at
  **1.6–5 ms**, and **0.1 ms** once the camera settles, because windows are
  cached on the source rectangle. Only overlays are redrawn each frame.
- Tiles are fetched and canvases composed on a worker thread, never on the frame
  loop.
- Screen changes use a **directional smoothstep slide** (~0.42 s), not a hard
  cut. The last presented frame is reused as the outgoing page when current;
  both pages are then frozen during the slide, and only the inexpensive
  composite is updated on every panel frame request.
- The camera **eases** between targets, so moving the selection glides to the new
  flight instead of jumping. PATH fits the selected route/track, MAP returns to
  the home scope, and changing range changes the visible chart scale.
- The frame socket uses readiness wakeups rather than a 4 ms receive / 10 ms
  send polling loop, reducing request-to-render scheduling jitter while still
  waking immediately for queued physical controls.
- Only the current screen animates; LIST and DETAIL don't redraw needlessly.

`--fps 28` is the default cap for idle/timed animation; slides and moving
maps follow panel requests instead. None of these settings changes feed polling.

---

## How the map is drawn

This is the part that took the most iteration, so it is worth writing down.

### The map is a chart, not a picture

The default basemap is ESRI's World Dark Gray Canvas. Rendering it the obvious
way — dither the raster to one bit — looks like noise, and not because the tone
curve is wrong: that basemap carries terrain shading, urban polygons and a road
network, thousands of small features, and every one of them survives the dither
as speckle. No amount of blur fixes it; more blur only makes the map fuzzy *and*
noisy.

So the raster is never dithered. It is used to derive a **land/water mask**, and
the map is then *drawn*:

| Step | What it does |
| --- | --- |
| Blur 1.4 px | the tiles are JPEGs; this smooths the compression speckle along a shoreline into a clean edge |
| Threshold at 48 | water in this basemap sits near grey 35, land near 64–95, so 48 falls in the gap (verified against tiles of open ocean and of the Bay) |
| Land fill | a **dense 3 px uniform dot lattice**, not a dither — uniform is what makes it read as deliberate land rather than grainy noise |
| Coastline | the mask minus its erosion, drawn solid, one pixel |

The land pattern is deliberately **screen-locked, not map-locked**: it stays put
while the geography slides underneath, exactly like a printed chart. A map-space
pattern would crawl and shimmer as you pan.

The coastline is extracted *after* scaling the mask for fractional zoom, so the
line is always exactly one pixel at the size actually displayed. Extracting it
first and then resizing would smear or drop it.

Erosion is done with four shifted copies rather than `MinFilter(3)` — about nine
times faster on a panel-sized image, and it leaves a thinner line because it
tests only the four orthogonal neighbours.

### Missing tiles

A tile that fails to download would otherwise read as water, and the seam where
it meets real land would be drawn as a **coastline that isn't there**. The canvas
therefore records which pixels came from a real tile, and the mask is only
trusted one pixel away from a hole. Holes come out empty rather than invented.

### Reference points

A coastline tells you where you are; an airport code tells you what you are
looking at. Known airports — collected automatically from every route that has
been resolved, so no dataset is bundled and nothing needs attributing — are drawn
as a small ring with their code. The set starts empty on a fresh install and
fills in as you browse. A **dotted graticule** with an interval chosen to land a
line every ~80 px gives the grid something to hang on, from a 5 nm scope out to
a 250 nm one.

### Cost

| | |
| --- | --- |
| Compose a chart window | **1.6–5 ms** |
| Cached (camera settled) | **0.1 ms** |

Windows are cached on the source rectangle, so a still camera redraws nothing and
only a moving one pays.

### Satellite

`--style sat` keeps the old dithered-raster path, because thresholding a
photograph into land/water would be nonsense. It is genuinely nice on a colour
display; on this panel it is a texture rather than a map, which is why it is not
the default. `--style streets` also uses the raster path.

Tiles come from ESRI's keyless ArcGIS services, cached on disk as small grayscale
JPEGs (**700 tile ceiling, ~7 MB**), with an in-memory LRU capped at 220 tiles so
a panel left running for weeks cannot grow without limit. Attribution (`© ESRI /
OSM`) is drawn on every map screen.

---

## Running it

No arguments needed. It finds its own scope centre once (IP geolocation, cached
to disk), paints the last good traffic sweep immediately at startup, and replaces
it with live traffic as soon as the first request succeeds.

```bash
python3 panel_app.py                       # just run it
python3 panel_app.py --lat 51.47 --lon -0.45 --range 100
python3 panel_app.py --style sat           # try satellite imagery
python3 panel_app.py --fps 28              # idle/timed animation cap (default)
python3 panel_app.py --probe-input         # log every gesture/button
```

| Option | Default | Meaning |
| --- | --- | --- |
| `--lat` / `--lon` | remembered / IP | scope centre (saved for next run) |
| `--range` | 60 | scope radius in nm (changed at runtime with Up or Down) |
| `--fps` | 28 | idle/timed animation cap; moving views follow panel requests |
| `--style dark\|sat\|streets` | dark | basemap (`dark` is the chart; the others are dithered rasters) |
| `--refresh-location` | off | ignore the remembered centre and geolocate again |
| `--preview PNG` | — | render one screen to a file without touching the panel |
| `--view path\|map\|list\|detail` | path | which screen `--preview` renders |
| `--select LABEL` | — | with `--preview`, force the selection |
| `--offline` | off | with `--preview`, caches only, no network |
| `--probe-input` | off | log gestures and buttons as they arrive |
| `--monitor SOCK` | off | mirror every rendered frame to the TYPEC#1 monitor |

Iterating on layout without touching the panel or hammering a volunteer API:

```bash
python3 panel_app.py --preview /tmp/path.png --view path --select UAL60 --offline
python3 panel_app.py --preview /tmp/map.png --view map --offline
```

---

## On an external monitor (TYPEC#1)

A monitor plugged into the device's TYPEC#1 port (DisplayPort altmode) shows
the **same screens at the same time as the built-in panel**. This is not a
second, higher-resolution UI: it is the 400x215 app area magnified, the way a
larger window onto the same drawing. The panel's bottom 25 px are cropped,
because they belong to the display daemon and are never drawn.

The two halves are deliberately separate processes:

```
panel_app.py ──AF_UNIX datagram──► monitor_sink.py ──stdin──► gst-launch
(every rendered frame,                 (1-bit → 8x RGB,          fdsrc →
 non-blocking, drops when behind)       tint, letterbox)          kmssink → card0)
```

The panel app never waits for the monitor. If the sink is absent or slow, the
datagram socket refuses the frame and the panel carries on — measured drops are
harmless, because the sink always presents the newest frame it has rather than
a queue.

```bash
# mirror the live app (in another terminal, or as the installed service)
python3 monitor_sink.py --socket /tmp/flightradar-monitor.sock
python3 panel_app.py --monitor /tmp/flightradar-monitor.sock

# or drive the monitor on its own, with no panel app at all
python3 monitor_sink.py --test-pattern          # 1-bit test card
python3 monitor_sink.py --image screen.png      # one rendered screen, held
```

| Option | Default | Meaning |
| --- | --- | --- |
| `--socket PATH` | `/tmp/flightradar-monitor.sock` | mirror frames from the panel app |
| `--image PNG` | — | show one rendered screen and hold it |
| `--test-pattern` | — | push a test card through the same path |
| `--mode WxH` | monitor's native | override the display mode |
| `--max-mode WxH` | — | cap it, e.g. `1920x1080` |
| `--scale N` | largest whole fit | magnification factor |
| `--fractional` | off | allow a fractional scale (uneven pixels) |
| `--magnify pipeline\|pillow` | `pipeline` | who enlarges the frame |
| `--method nearest\|bilinear\|lanczos\|catrom\|…` | `nearest` | interpolation |
| `--tint white\|amber\|green\|ice` | white | panel colour |
| `--keep-daemon-strip` | off | include the panel's bottom 25 px |
| `--heartbeat N` | 2 s | re-present the last frame after N idle seconds |
| `--blank-after N` | 8 s | blank the display after N seconds with no frames (0 = keep the last frame) |
| `--link-check N` | 2 s | how often to poll the connector for an unplug |
| `--max-backoff N` | 5 s | longest wait between display rebuilds |

### Why nearest, and why the pipeline scales it

Both answers came from measuring rather than choosing. Magnifying in Python at
the monitor's native size costs **42 ms per frame** against **2.5 ms** for
handing over a panel-sized frame and letting GStreamer's `videoscale` do it, so
the pipeline scales by default (`--magnify pillow` keeps the old path).

Interpolation is the more interesting result. Smoothing a strictly 1-bit source
cannot recover detail the renderer never drew — it can only soften edges that
were deliberately crisp. Compared side by side on the real monitor, bilinear and
lanczos both made the app's small text mushy, and nearest was preferred. "Rough"
at 6x is the source's own texture. Cost per frame and appetite:

| Method | Where | Capacity at 3440x1440 |
| --- | --- | --- |
| nearest | pipeline | 40 fps |
| bilinear | pipeline | 32 fps |
| lanczos | pipeline | 25 fps |
| nearest | Pillow | 24 fps |
| bilinear | Pillow | 20 fps — under the app's own rate |

If the letterforms ever need to be genuinely sharper, no interpolation setting
will do it: the fix is rendering the UI at a higher resolution, which is a
separate piece of work (see the note about a native render below).

### What it costs

Measured on the device at the monitor's native 3440x1440: **2.5 ms of Python per frame**
plus GStreamer's scaling, which peaks at 40 fps for nearest (the app publishes at
20 fps, so there is ample margin). The earlier Pillow path cost 42 ms a frame for
the same picture. Rendering happens at panel size and is then magnified —
colourising 86k pixels instead of 3.5M is worth ~20 ms a frame — and the
letterbox is `videobox` padding rather than a composited canvas.

### Hotplug, and how it recovers

This port is unreliable in the way the hardware notes describe, and there are
two distinct traps, both found the hard way.

**A connected port with nothing read.** A connector can report `connected` with
an empty mode list and a 0-byte EDID; the first pipeline to touch it re-probes
the link, re-reads the EDID and wakes the monitor. So the sink treats "start a
pipeline" as its recovery path: it retries with backoff, rebuilds the pipeline
if the monitor drops off, and keeps going. It also re-presents the last frame
every couple of seconds, so a static map does not look like a dead link to the
monitor. It never reports success it has not got — if the monitor is genuinely
unplugged, it waits quietly and says so in its log.

**Silence blanks the screen rather than freezing it.** The heartbeat re-presents
the last frame so a static map keeps the link awake, which also means a source
that simply stops — the app's window closed, the app stopped, a crash — would
otherwise leave the previous picture on screen indefinitely. A frozen radar
picture looks live while showing aircraft positions that are minutes old, so
there are two protections: the app publishes an empty frame when it closes its
window, and independently the sink blanks itself after `--blank-after` seconds
(8 by default) with no frames. `--blank-after 0` keeps the last frame instead,
for a wall display that should hold its picture. Hiding the app is therefore
distinguishable on the monitor from a stale one: the screen goes black, and comes
back when the window does.

**A mode set that never happens.** `kmssink` only re-configures the display when
the mode it wants *differs* from what the CRTC already holds, and a previous run
leaves its mode behind. Restarting on that same mode is therefore a no-op at the
DRM layer: the pipeline reports `PLAYING`, the log is completely clean, and the
screen stays black. Measured on the device:

| Sequence | Mode sets | On screen |
| --- | --- | --- |
| 1280x720, then 3440x1440 | 2 | picture |
| 3440x1440 again | **0** | **black, no error** |

`restore-crtc=true` does not avoid this. The fix is to step through a different
mode first (`alternate_mode`, 1280x720 or 1920x1080) so that the real start is a
genuine mode set. It costs about a second at startup and is the difference
between a black rectangle and a working display, so it is done on every
bring-up rather than conditionally.

Two deliberate refusals: the sink will not address any connector but `card0`,
and `kmssink` is pinned with `driver-name=rockchip` rather than a card index,
because an unpinned sink can select the device's own status panel (`card1`).

**A pipeline that drops every frame but the first.** The pipeline is
*deliberately* not `is-live`. With `fdsrc is-live=true` and the default clock
sync, frames arrive at the panel's pace — often one per second when idle,
sometimes a 20 fps burst during an animation — rather than the 30 fps the
pipeline was told to expect. basesink then treats nearly every buffer as late
and drops it, so the screen freezes on the preroll frame while the pipeline
reports `PLAYING`, GStreamer prints **nothing at all**, and the publish counters
look healthy. Measured on the device: 209 frames published, 209 received by the
sink, 0 errors — and no change on screen.

`sync=false` with `max-lateness=-1` presents each frame as it arrives, which is
what a mirror wants. Pacing then comes from how fast frames are written: the
live path inherits the app's cadence, and the test-card and still-image paths
pace themselves explicitly. A writer that falls behind becomes backpressure at
the publisher rather than a frozen picture.

**A monitor that is unplugged while the sink is running.** `kmssink` does not
fail when its connector goes away — it keeps accepting buffers, nothing errors,
and the frame counter keeps climbing. Measured on the device: 5,217 frames
"drawn" into a monitor that had been physically unplugged, with zero errors and
no teardown, so nothing ever rebuilt when the monitor came back. The connector
state is therefore polled (`--link-check`, 2 s); a link that is no longer ready
(disconnected, or connected but unread) tears the pipeline down and resets the
retry backoff, so a replug re-probes and re-trains the link within a few
seconds. Replug evidence, with the sink never restarting:

```
154107  usb 3-1: USB disconnect
154143  Update mode to 1920x1080p60          (bring-up step)
154143  dw-dp: full-training ... succeeded    (link re-trained)
154144  Update mode to 3440x1440p100          (real mode, re-trained again)
```

**The four failure modes are silent, so diagnose in this order.** 1) No mode set
for your run (`dmesg | grep vop2_crtc_atomic_enable`) ⇒ nothing was scanned out.
2) Connector `connected` with an empty mode list and a 0-byte EDID ⇒ it has not
been probed. 3) A picture that never changes ⇒ frames are being dropped as late.
4) The sink kept counting frames through an unplug ⇒ the polled link check.

---

## Installing it permanently

**Use the user-service installer.** See [INSTALL.md](INSTALL.md) for a complete
installation and upgrade walkthrough. Units placed in `/etc/systemd/system`
work until the next reboot and then vanish — see below.

```bash
cd deploy
bash install-flightradar-user.sh              # app + monitor, enable + restart
bash install-flightradar-user.sh --uninstall  # remove both
```

### Why not a unit in /etc

`/etc` on this device is a copy-on-write overlay whose upper layer is rebuilt at
boot, keeping only an allowlist of files:

```
overlay on /etc type overlay (rw,lowerdir=/etc,upperdir=/data/lapis-etc/upper,workdir=/data/lapis-etc/work)
```

A unit written into `/etc/systemd/system` is live immediately and **gone after the
next reboot** — which is how this app appeared to work for a week and then
stopped, with no failure recorded anywhere: `systemctl` reported the unit as
`not-found`, not `failed`. `/home` does persist and lingering is enabled for user
`lapis`, so user units survive and start at boot. That is also how the Pomodoro
app is installed (`~lapis/.config/systemd/user/lapis-pomodoro.service`).

User `lapis` is already in every group the two services need — `video` for
`/dev/dri/card0`, `input` for the USB knob, `lapis-display-client` for the
app-window API — so no group changes are involved.

### Starting and stopping it

The monitor is an output of the app, so systemd keeps the pair together: the app
unit declares `Wants=lapis-flight-radar-monitor.service` and the monitor declares
`PartOf=lapis-flight-radar.service`.

```bash
systemctl --user restart lapis-flight-radar      # both, after a code change
systemctl --user stop lapis-flight-radar         # stops the monitor too
systemctl --user start lapis-flight-radar        # starts the monitor too
```

`stop` is not undone by `Restart=always` — that policy covers failures, not a
deliberate stop. Use `disable` to keep them from starting at boot.

### User-service scope

The installed services run as `lapis`. They use the user runtime socket
(`%t/flightradar-monitor.sock`) and save app data under the user's local
state directory. The optional monitor uses the external TYPEC#1 DRM connector;
it does not drive the built-in display directly. User `lapis` needs access
to the device's app-window API and, for the mirror, the external display.

---

## How the panel works

| | |
| --- | --- |
| Service | `ai.pamir.Lapis1` |
| Object | `/ai/pamir/Lapis1/AppWindowManager` |
| Method | `CreateWindow(title, icon, frame_socket_fd)` → window object path |
| Socket | `AF_UNIX`, `SOCK_SEQPACKET`, non-blocking |
| Framing | `LPFW` magic, 56-byte header, then the raw bitmap |
| Frame | `MONO_1BPP_MSB_FIRST`, 400×240, stride 50 B → **12 000 B** |
| Reserved | bottom 25 px are the daemon's status toolbar |

The daemon drives the loop: `FrameRequested` (kind 3) asks for a frame and the app
answers with a full bitmap; `VisibilityChanged` (kind 2) reports whether the window
is on screen (flight-data polling, enrichment and map-tile requests pause when hidden); `Closing` (kind 6) means the window is
gone and the app re-creates it with backoff.

The app never opens DRM or input devices — the window manager composites the
frames, and input arrives as D-Bus signals. That is why `/dev/dri/card2` being
unreadable does not matter: it is not the app's route to the screen.

---

## Data

| Source | Used for | Licence |
| --- | --- | --- |
| [adsb.lol](https://adsb.lol/) | live positions | community network, **ODbL** |
| [adsbdb.com](https://www.adsbdb.com/) | routes, airframes, photos | free, keyless |
| ESRI ArcGIS (World Dark Gray Canvas / World Imagery / Street Map) | basemap tiles | free with attribution |

adsb.lol is volunteer-funded, so the app caches, never polls faster than 10 s,
and backs off progressively on `HTTP 429` (starting at 60 s and doubling up to
10 minutes, while keeping the last sweep on screen). Changing map range never
bypasses that cooldown.
Airframes are cached on disk. Routes use a six-hour TTL (negative lookups 30
minutes), because flight numbers and callsigns are reused; permanent callsign
caching can silently attach yesterday's route to today's flight.

**What open ADS-B cannot give you:** scheduled departure/arrival times, gates,
delays and fares are commercial data, not broadcast. The displayed **ETE** is a
local estimate from distance remaining and current groundspeed, not a schedule. Coverage is dense over land and sparse
over oceans. MLAT positions are multilaterated from several receivers rather than
broadcast, so they are less accurate — the detail footer names the source.

Two data-quality guards, both learned from real cases in this data:

- The aircraft type in the header comes from **adsbdb when available**, because a
  transponder can broadcast a wrong type code (a 787 reporting itself as a 737).
- A callsign→route match is **checked against the aircraft's position**. If the
  contact is far off the great circle, the screen says
  `ROUTE UNCONFIRMED FOR THIS FLIGHT` instead of drawing a progress bar for a
  flight it is not flying. Callsigns get reused and adsbdb cannot know.
- Related: adsbdb's airline name for a callsign can disagree with the airframe's
  registered operator (the DETAIL footer and the route strip read from different
  adsbdb records). The airframe record is the more reliable of the two.

---

## Files and local state

- `panel_app.py`: window protocol, input and app state.
- `monitor_sink.py`: optional external monitor mirror (TYPEC#1).
- `radar_ui.py`, `radar_tiles.py`, `radar_data.py`: rendering, tiles and flight data.
- `assets/aircraft/`: bundled meshes, source, licenses and provenance.
- `deploy/install-flightradar-user.sh`: persistent user-service installer.

App state and caches live under `~/.local/state/lapis-flightradar/`. They are
not part of this repository. Runtime uses Python 3.13 with Pillow and
`dbus-fast` (resolved from the Lapis Nix store by the systemd units).

---

## Recovering the display

The window manager returns to its own UI when this process exits, so stopping a
manual run restores the device. For the service:

```bash
systemctl --user stop lapis-flight-radar.service
journalctl --user -u lapis-flight-radar.service -n 50 --no-pager
```

If the panel is blank, check whether a window is presented. This optional
D-Bus inspection needs `dbus-fast` on your Python import path:

```bash
python3 - <<'EOF'
import asyncio
from dbus_fast import BusType, Message
from dbus_fast.aio import MessageBus
async def main():
    bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
    r = await bus.call(Message(destination="ai.pamir.Lapis1",
        path="/ai/pamir/Lapis1/AppWindowManager",
        interface="ai.pamir.Lapis1.AppWindowManager", member="ListWindows"))
    print(r.body[0])
asyncio.run(main())
EOF
```
