# Flight App

Live flight tracking for the Lapis device's 400×240 display. Browse nearby aircraft, follow routes, and tilt your Lapis to explore 3D aircraft models.

- Six screens with fingerprint swipe navigation.
- Tilt-controlled aircraft views and button zoom.
- Optional external monitor mirror over TYPEC#1.
- Flight-data polling and map-tile requests pause while hidden.

## Install

Requires a Lapis device, Python 3.13 with Pillow and dbus-fast, and a C compiler. Run as the normal `lapis` user:

```bash
git clone https://github.com/Dhwanit2501/flight-app.git
cd flight-app
gcc -O3 -shared -fPIC aircraft_raster.c -o assets/aircraft/raster.so -lm
bash deploy/install-flightradar-user.sh
```

See [INSTALL.md](INSTALL.md) for prerequisites, updates, troubleshooting, and uninstall instructions. Service filenames retain their original identifiers for compatibility.

## Screens

These are offline previews with illustrative data, enlarged from the native panel resolution.

### PATH

Follow the selected flight's route or observed track.

![Flight App PATH preview](docs/media/flight-app-path-screen.png)

### TRAFFIC

See nearby aircraft on the map. Tilt toward an aircraft to select it, then level the device to rearm.

![Flight App TRAFFIC preview](docs/media/flight-app-traffic-screen.png)

### LIST

Browse nearby aircraft, nearest first.

![Flight App LIST preview](docs/media/flight-app-list-screen.png)

### DETAIL

View aircraft information, route, photo, and flight telemetry.

![Flight App DETAIL preview](docs/media/flight-app-detail-screen.png)

### MODEL

Explore the selected aircraft in 3D. Related aircraft variants are labelled REF; schematic models are labelled APPROX.

![Flight App MODEL preview](docs/media/flight-app-model-screen.png)

### STATS

View a summary of observed traffic.

![Flight App STATS preview](docs/media/flight-app-stats-screen.png)

## How to tilt your Lapis

On the MODEL page:

- Tilt your Lapis left/right to rotate the aircraft horizontally.
- Tilt your Lapis forward/back to change the viewing elevation.
- Hold your Lapis level to gently return to the default view and 1× zoom.
- Press Up/Down to zoom from 0.75× to 2×.

Tilt controls rotation speed, not an exact viewing angle. Rotation is bounded and stops when the view is hidden.

![Animated guide showing how to tilt your Lapis](docs/media/how-to-tilt-lapis.gif)

*Animated using the official Lapis One product image from [Pamir.ai](https://www.pamir.ai/). Motion is illustrative, not live footage; the product image retains its original screen content. [Media credits](docs/media/MEDIA-CREDITS.md).*

### Aircraft view demo

![Flight App model rotation demo](docs/media/flight-app-model-tilt.gif)

*10-second demo from the actual renderer with scripted angles and illustrative data. This is not footage of someone physically tilting the device.*

## Navigation

| Control | Action |
| --- | --- |
| Fingerprint swipe left/right | Change screen |
| Fingerprint swipe up/down | Change selected aircraft |
| Fingerprint tap | Open flight details |
| Up/Down on PATH or TRAFFIC | Zoom the map |
| Up/Down on LIST | Change traffic range |
| Up/Down on MODEL | Zoom the aircraft |
| Hold Up | Hide or reopen the app |
| Hold Down | Select the nearest fresh aircraft |
| Optional USB knob | Zoom while the app is visible |

## Data and aircraft licences

Flight positions come from [adsb.lol](https://adsb.lol/) under ODbL. [adsbdb.com](https://www.adsbdb.com/) supplies route and aircraft metadata. Map tiles and aircraft photos have their own provider terms. Coverage and route availability vary; estimated time en route is not an airline schedule.

Bundled aircraft models retain their original GPL notices, creator credits, source files, and provenance. The Citation II also includes a CC-BY-4.0 texture exception. See [ASSET-LICENSES.md](ASSET-LICENSES.md) for the model-by-model summary. Preserve these notices and corresponding sources when redistributing.

## Development

- [Interactive renderer](INTERACTIVE_RENDERING.md)
- [Offline Blender rendering](BLENDER_RENDERING.md)
- [Watchlist configuration](WATCHLIST.md)

Build the renderer, configure the Python dependencies, then run the offline tests:

```bash
PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -m unittest discover -p 'test_*.py'
```
