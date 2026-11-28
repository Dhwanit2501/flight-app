"""
Map tiles for the Lapis Flight Radar panel app.

Slippy-map tiles are fetched, cached on disk as small grayscale JPEGs and
stitched into a canvas. The default style becomes a clean land/water chart;
optional imagery styles are tone-mapped and dithered to the panel's 1-bit format.

Why the cartographic "dark" style is the default
------------------------------------------------
Satellite imagery dithered to 400x240 pure black/white turns into noise: at the
zoom levels a 60-mile scope needs, photo texture has more high-frequency detail
than two tones can carry, and white overlays drown in it. A cartographic dark
basemap has large flat shapes, so it survives dithering as readable geography
(coastlines, cities, water) and leaves the ink for the aircraft. `--style sat`
is still available, and is genuinely nicer on a colour display.

Nothing here blocks the frame loop: the app keeps a composed canvas and asks for
a new one when the view changes, while the fetch happens on a worker thread.
"""

from __future__ import annotations

import io
import math
import os
import threading
import time
import urllib.request
from collections import OrderedDict
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

USER_AGENT = "lapis-flightradar-panel/3.0 (self-hosted open-data display)"

TILE = 256
# name: (service, attribution, gamma, dim, chart_level)
#
# `chart_level` is the greyscale threshold that separates water from land in that
# basemap, or None for imagery that must stay a dithered raster.
#
#   ESRI dark canvas: water ~35, land ~64-95, urban up to ~110. 48 sits in the
#   gap, verified on tiles of open ocean and of the San Francisco Bay.
#
# gamma/dim shape the raster path: a gamma curve crushes mid-tone texture while
# leaving coastlines bright. Plain autocontrast + scaling produced a heavy
# stipple that fought the overlays.
SERVICES = {
    "dark": ("Canvas/World_Dark_Gray_Base", "© ESRI / OSM", 2.4, 0.58, 48),
    "sat": ("World_Imagery", "© ESRI / MAXAR", 1.6, 0.42, None),
    "streets": ("World_Street_Map", "© ESRI / OSM", 2.6, 0.50, None),
}
BASE_URL = "https://server.arcgisonline.com/ArcGIS/rest/services/{svc}/MapServer/tile/{z}/{y}/{x}"

MIN_ZOOM, MAX_ZOOM = 1, 17
CANVAS_MARGIN = 150          # px of spare canvas around the visible window
MAX_TILES = 700              # disk cache ceiling (~7 MB of small JPEGs)
MEM_TILES = 220              # in-memory tile ceiling (~14 MB as 8-bit images)
COAST_LEVEL = 48             # fallback water/land threshold
LAND_DOT_STEP = 3            # dense screen-locked land fill; water stays empty
WINDOW_CACHE = 48            # composed windows kept (idle frames cost nothing)


# ── projection ──────────────────────────────────────────────────────────────

def world_px(lat: float, lon: float, zoom: int):
    """Web-Mercator world pixel coordinates at an integer zoom."""
    n = TILE * (1 << zoom)
    x = (lon + 180.0) / 360.0 * n
    s = math.sin(math.radians(max(-85.05112878, min(85.05112878, lat))))
    y = (0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * n
    return x, y


def world_px_f(lat: float, lon: float, zoom: float):
    """Same projection with fractional zoom, for continuous animation."""
    n = TILE * (2.0 ** zoom)
    x = (lon + 180.0) / 360.0 * n
    s = math.sin(math.radians(max(-85.05112878, min(85.05112878, lat))))
    y = (0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * n
    return x, y


def px_latlon(x: float, y: float, zoom: int):
    n = TILE * (1 << zoom)
    lon = x / n * 360.0 - 180.0
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))
    return lat, lon


def nm_per_px(lat: float, zoom: float) -> float:
    """Ground resolution: used for scale bars and zoom fitting."""
    metres = 156543.03392 * math.cos(math.radians(lat)) / (2.0 ** zoom)
    return metres / 1852.0


def zoom_for_span(span_nm: float, pixels: float, lat: float) -> float:
    """Zoom that fits `span_nm` across `pixels`."""
    if span_nm <= 0 or pixels <= 0:
        return 8.0
    want = span_nm / pixels                      # nm per pixel
    z = math.log2(156543.03392 * math.cos(math.radians(lat)) / 1852.0 / max(1e-6, want))
    return max(MIN_ZOOM, min(MAX_ZOOM, z))


# ── tile cache ──────────────────────────────────────────────────────────────

class TileStore:
    """Disk-backed tile cache. Grayscale JPEG, LRU-trimmed, thread-safe."""

    def __init__(self, root: Path, style: str = "dark", brighten: float = 1.0):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        entry = SERVICES.get(style) or SERVICES["dark"]
        self.style = style if style in SERVICES else "dark"
        (self.service, self.attribution, self.gamma, self.dim,
         self.level) = entry
        self.chart = self.level is not None
        self.dim = min(1.0, self.dim * brighten)
        self._lut = [min(255, int(255 * ((i / 255.0) ** self.gamma) * self.dim))
                     for i in range(256)]
        self._mem: OrderedDict = OrderedDict()
        self._mem_limit = MEM_TILES
        self._lock = threading.Lock()
        self._errors = 0
        self._fetches = 0

    def _path(self, z, x, y) -> Path:
        return self.root / f"{self.style}_{z}_{x}_{y}.jpg"

    def _remember(self, key, image):
        """Bounded LRU: a long-running panel must not grow without limit."""
        with self._lock:
            self._mem[key] = image
            self._mem.move_to_end(key)
            while len(self._mem) > self._mem_limit:
                self._mem.popitem(last=False)

    def cached(self, z, x, y):
        """Memory/disk cache hit only — never blocks on the network."""
        key = (z, x, y)
        with self._lock:
            hit = self._mem.get(key)
            if hit is not None:
                self._mem.move_to_end(key)
        if hit is not None:
            return hit
        path = self._path(z, x, y)
        if path.exists():
            try:
                im = Image.open(path)
                im.load()
                im = im.convert("L")
                self._remember(key, im)
                return im
            except Exception:                                      # noqa: BLE001
                try:
                    path.unlink()
                except OSError:
                    pass
        return None

    def fetch(self, z, x, y):
        """Fetch and cache a tile. Blocking: call from a worker thread."""
        n = 1 << z
        if not (0 <= y < n):
            return None
        x %= n
        hit = self.cached(z, x, y)
        if hit is not None:
            return hit
        url = BASE_URL.format(svc=self.service, z=z, y=y, x=x)
        tmp = None
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=12) as resp:
                blob = resp.read()
            im = Image.open(io.BytesIO(blob)).convert("L")
            with self._lock:
                self._fetches += 1
            # Unique temporary path: the full-screen and inset stores share a
            # directory and may legitimately fetch the same tile concurrently.
            tmp = self._path(z, x, y).with_name(
                self._path(z, x, y).name + f".{threading.get_ident()}.tmp")
            im.save(tmp, format="JPEG", quality=82)
            os.replace(tmp, self._path(z, x, y))
            self._remember((z, x, y), im)
            return im
        except Exception:                                          # noqa: BLE001
            with self._lock:
                self._errors += 1
            return None
        finally:
            if tmp is not None:
                try:
                    tmp.unlink(missing_ok=True)
                except OSError:
                    pass

    def trim(self, limit: int = MAX_TILES):
        files = sorted(self.root.glob(f"{self.style}_*.jpg"),
                       key=lambda p: p.stat().st_mtime)
        for path in files[:-limit] if len(files) > limit else []:
            try:
                path.unlink()
            except OSError:
                pass

    @property
    def stats(self):
        with self._lock:
            files = len(list(self.root.glob(f"{self.style}_*.jpg")))
        return {"style": self.style, "on_disk": files,
                "fetched": self._fetches, "errors": self._errors,
                "attribution": self.attribution}


# ── composed canvas ─────────────────────────────────────────────────────────

class Canvas:
    """A composed mosaic covering a region at one integer zoom.

    Two kinds of canvas, because the two basemap families want opposite
    treatment:

    * ``chart``  — cartographic basemaps get thresholded into a land/water
      *mask*. Dithering a cartographic raster is what made the map look like
      noise: it carries terrain shading, urban polygons and a road network, all
      of which survive the dither as speckle. A mask throws that detail away and
      keeps the one thing that actually reads at panel size, the coastline.
    * ``raster`` — imagery (the satellite style) keeps the dithered form, since
      thresholding a photograph into land/water would be nonsense.
    """

    def __init__(self, image: Image.Image, zoom: int, left: float, top: float,
                 mask: Image.Image | None = None,
                 cover: Image.Image | None = None):
        self.image = image            # "L", raster mode (already toned)
        self.mask = mask              # "1", chart mode (land = white)
        self.cover = cover            # "1", or None when every tile is present
        self.zoom = zoom
        self.left = left              # world-pixel origin of image pixel (0,0)
        self.top = top

    @property
    def chart(self) -> bool:
        return self.mask is not None

    @property
    def size(self):
        src = self.mask if self.chart else self.image
        return src.width, src.height

    def covers(self, cx: float, cy: float, w: float, h: float) -> bool:
        cw, ch = self.size
        return (self.left <= cx - w / 2 and self.top <= cy - h / 2
                and self.left + cw >= cx + w / 2
                and self.top + ch >= cy + h / 2)


def _land_pattern(size, step: int = LAND_DOT_STEP) -> Image.Image:
    """Screen-locked land fill: a uniform dot lattice, not a dither.

    Deliberately in screen space, not map space. A uniform pattern locks to the
    pixel grid and stays perfectly still while the map pans underneath, which is
    how a printed chart behaves. A map-space pattern would crawl and shimmer.
    """
    im = Image.new("1", size, 0)
    d = ImageDraw.Draw(im)
    half = step // 2
    for y in range(0, size[1], step):
        for x in range((y // step % 2) * half - step, size[0] + step, step):
            if 0 <= x < size[0]:
                d.point((x, y), fill=1)
    return im


def _erode(mask: Image.Image) -> Image.Image:
    """One-pixel erosion by four shifted copies (outside counts as set).

    About nine times faster than ``MinFilter(3)`` on a panel-sized image, and
    because it tests only the four orthogonal neighbours it leaves a thinner,
    crisper coastline. Returns mode "1" so the results can be combined with
    ``ImageChops.logical_and``.
    """
    l = mask.convert("L")
    w, h = l.size
    eroded = l
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        shifted = Image.new("L", (w, h), 255)
        shifted.paste(l, (dx, dy))
        eroded = ImageChops.darker(eroded, shifted)
    return eroded.convert("1")


def _coastline(mask: Image.Image) -> Image.Image:
    """One-pixel land/water boundary: the mask minus its erosion."""
    return ImageChops.difference(mask.convert("L"), _erode(mask).convert("L")).convert("1")


def build_canvas(store: TileStore, lat: float, lon: float, zoom: int,
                 width: int, height: int, margin: int = CANVAS_MARGIN,
                 network_allowed=None) -> Canvas:
    """Fetch/stitch the region around a point into a canvas."""
    cw, ch = width + 2 * margin, height + 2 * margin
    cx, cy = world_px(lat, lon, zoom)
    left, top = cx - cw / 2.0, cy - ch / 2.0
    mosaic = Image.new("L", (cw, ch), 0)
    cover = Image.new("1", (cw, ch), 0)
    complete = True
    x0, y0 = int(left // TILE), int(top // TILE)
    x1, y1 = int((left + cw) // TILE), int((top + ch) // TILE)
    for tx in range(x0, x1 + 1):
        for ty in range(y0, y1 + 1):
            tile = store.cached(zoom, tx % (1 << zoom), ty)
            if tile is None and (network_allowed is None or network_allowed()):
                tile = store.fetch(zoom, tx % (1 << zoom), ty)
            px, py = int(tx * TILE - left), int(ty * TILE - top)
            if tile is None:
                # A hole. Left black it would read as water and, worse, the
                # seam against real land would be drawn as a coastline that is
                # not there, so the hole is recorded and masked out later.
                complete = False
                continue
            mosaic.paste(tile, (px, py))
            cover.paste(1, (px, py, px + TILE, py + TILE))

    # Soften before thresholding: the tiles are JPEGs and the shoreline arrives
    # with compression speckle along it. A blur gives the mask a smooth edge
    # instead of a ragged one, and costs nothing at this stage.
    blur = mosaic.filter(ImageFilter.GaussianBlur(1.4))
    if store.chart:
        mask = blur.point(lambda p: 255 if p >= store.level else 0).convert("1")
        return Canvas(None, zoom, left, top, mask=mask,
                      cover=None if complete else cover)

    toned = blur.filter(ImageFilter.GaussianBlur(1.1)).point(store._lut)
    return Canvas(toned, zoom, left, top)


# ── view ────────────────────────────────────────────────────────────────────

class MapView:
    """Serves panel-sized 1-bit windows, composing canvases in the background.

    The app calls request() whenever the view target changes and window() every
    frame. window() never touches the network: it returns the best available
    canvas, scaled for fractional zoom, or a blank image while the first canvas
    is still being built.
    """

    def __init__(self, root: Path, style: str = "dark", size=(400, 240),
                 brighten: float = 1.0, dot_step: int = LAND_DOT_STEP,
                 network_allowed=None):
        self.store = TileStore(root, style, brighten)
        self.dot_step = dot_step
        self.network_allowed = network_allowed
        self.size = size
        self._canvas: Canvas | None = None
        self._lock = threading.Lock()
        self._pending = None          # (lat, lon, zoom) being built
        self._want = None
        self._busy = False
        self._last_ok = 0.0
        self._win_cache: OrderedDict = OrderedDict()
        self._land_pat: Image.Image | None = None
        self._retry_after = 0.0

    # -- background -------------------------------------------------------

    def request(self, lat: float, lon: float, zoom: float):
        """Ask for a canvas covering this target (idempotent, non-blocking)."""
        # Build at ceil(zoom): a slightly sharper mosaic is downscaled for
        # fractional zoom, which looks better than upscaling a coarser one.
        zoom_i = int(math.ceil(max(MIN_ZOOM, min(MAX_ZOOM, zoom))))
        want = (round(lat, 3), round(lon, 3), zoom_i)
        with self._lock:
            if self._want == want and (self._busy or self._canvas is not None):
                return
            self._want = want

    def work(self):
        """Called from a worker thread: build the pending canvas if needed."""
        with self._lock:
            want = self._want
            if want is None:
                return False
            lat, lon, zoom = want
            canvas = self._canvas
            if canvas and canvas.zoom == zoom:
                cx, cy = world_px(lat, lon, zoom)
                if canvas.covers(cx, cy, self.size[0], self.size[1]):
                    if canvas.cover is None:
                        self._want = None
                        return False
                    # A partial canvas is useful now, but retry at a civilised
                    # cadence rather than every 120 ms while the server is down.
                    if time.monotonic() < self._retry_after:
                        self._want = None
                        return False
            self._busy = True
        try:
            built = build_canvas(self.store, lat, lon, zoom,
                                 self.size[0], self.size[1],
                                 network_allowed=self.network_allowed)
        except Exception:                                          # noqa: BLE001
            with self._lock:
                self._busy = False
            return False
        with self._lock:
            # keep a newer canvas if one appeared meanwhile
            if self._want == want or self._canvas is None:
                self._canvas = built
                self._want = None
                self._win_cache.clear()     # boxes are relative to this canvas
                self._retry_after = (time.monotonic() + 15.0
                                     if built.cover is not None else 0.0)
            self._busy = False
            self._last_ok = time.time()
        self.store.trim()
        return True

    # -- frame path -------------------------------------------------------

    def blank(self) -> Image.Image:
        return Image.new("1", self.size, 0)

    def window(self, lat: float, lon: float, zoom: float) -> Image.Image:
        """Panel-sized 1-bit image for this target, or blank if not ready.

        Chart mode composes a coastline + land fill per call, which is more
        expensive than a crop, so results are cached on the source rectangle: a
        settled camera redraws nothing, and only a moving one pays.
        """
        with self._lock:
            canvas = self._canvas
        if canvas is None:
            return self.blank()

        # Source region measured in canvas pixels for the requested fractional
        # zoom, then scaled to the panel: 1.0 when the zooms agree.
        scale = 2.0 ** (canvas.zoom - zoom)
        w, h = self.size
        cw, ch = canvas.size
        cx, cy = world_px(lat, lon, canvas.zoom)
        src_w, src_h = w * scale, h * scale
        left, top = cx - src_w / 2.0, cy - src_h / 2.0

        # Outside the mosaic: clamp to the nearest covered area rather than
        # showing nothing, and let the next canvas catch up.
        if cw > src_w:
            left = max(canvas.left, min(left, canvas.left + cw - src_w))
        else:
            left = canvas.left
        if ch > src_h:
            top = max(canvas.top, min(top, canvas.top + ch - src_h))
        else:
            top = canvas.top

        box = (max(0, int(round(left - canvas.left))),
               max(0, int(round(top - canvas.top))),
               min(cw, int(round(left - canvas.left + src_w))),
               min(ch, int(round(top - canvas.top + src_h))))
        if box[2] - box[0] < 2 or box[3] - box[1] < 2:
            return self.blank()

        if canvas.chart:
            key = (box, round(scale, 3))
            with self._lock:
                hit = self._win_cache.get(key)
                if hit is not None:
                    self._win_cache.move_to_end(key)
                    return hit
            out = self._compose_chart(canvas, box, w, h)
            with self._lock:
                self._win_cache[key] = out
                while len(self._win_cache) > WINDOW_CACHE:
                    self._win_cache.popitem(last=False)
            return out

        crop = canvas.image.crop(box)
        if crop.size != (w, h):
            crop = crop.resize((w, h), Image.BILINEAR)
        return crop.convert("1")

    def _compose_chart(self, canvas: Canvas, box, w: int, h: int) -> Image.Image:
        """Water black, land as a uniform dot fill, coastline drawn crisp.

        The mask is rescaled for fractional zoom *before* the coastline is
        extracted, so the line is always exactly one pixel at the size it is
        displayed — resizing a drawn line would smear or drop it.
        """
        crop = canvas.mask.crop(box)
        if crop.size != (w, h):
            grey = crop.convert("L").resize((w, h), Image.BILINEAR)
            crop = grey.point(lambda p: 255 if p >= 128 else 0).convert("1")

        usable = None
        if canvas.cover is not None:
            usable = canvas.cover.crop(box)
            if usable.size != (w, h):
                usable = usable.convert("L").resize((w, h), Image.NEAREST)
                usable = usable.point(lambda p: 255 if p >= 128 else 0).convert("1")
            # Only trust the mask one pixel away from a hole: right at the edge
            # of one, the land/water transition is an artefact of the missing
            # tile rather than a real shoreline.
            usable = _erode(usable)
            crop = ImageChops.logical_and(crop, usable)

        out = Image.new("1", (w, h), 0)
        out.paste(self._pattern(), (0, 0), crop)
        coast = _coastline(crop)
        if usable is not None:
            coast = ImageChops.logical_and(coast, usable)
        out.paste(1, (0, 0), coast)
        return out

    def _pattern(self) -> Image.Image:
        with self._lock:
            if self._land_pat is None:
                self._land_pat = _land_pattern(self.size, self.dot_step)
            return self._land_pat

    @property
    def ready(self) -> bool:
        with self._lock:
            return self._canvas is not None

    @property
    def attribution(self) -> str:
        return self.store.attribution


def scale_bar(d, lat: float, zoom: float, x: int, y: int, max_px: int = 90):
    """Draw a labelled distance scale — map views feel wrong without one."""
    nmpp = nm_per_px(lat, zoom)
    # pick a round distance that fits the space
    nice = (1, 2, 5, 10, 20, 50, 100, 200, 500)
    span = nmpp * max_px
    dist = next((n for n in nice if n <= span), nice[0])
    for n in reversed(nice):
        if n <= span:
            dist = n
            break
    px = int(dist / nmpp)
    from radar_ui import text
    d.line((x, y, x + px, y), fill=1, width=2)
    d.line((x, y - 3, x, y + 3), fill=1)
    d.line((x + px, y - 3, x + px, y + 3), fill=1)
    text(d, f"{dist} nm", x + px / 2, y - 13, 9, "center", mono=True)
    return px
