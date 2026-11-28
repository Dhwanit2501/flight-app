"""
Rendering for the Lapis Flight Radar panel app.

Everything is drawn into a 400x240 1-bit image (1 = ink). The bottom 25 px are
reserved for the daemon's status toolbar and are never drawn on.

Four screens:

    PATH    the selected flight's whole route over a map, with its position on it
    MAP     local traffic over a map (this replaced a PPI radar, which was
            cluttered and told you less than a map does)
    LIST    scrolling traffic list with an inverted selection bar
    DETAIL  one flight: dithered photo, telemetry, flown-progress

The finished 1-bit chart/imagery window is produced by radar_tiles, so this
module only draws overlays. Screens that show a map clear a black band top and
bottom first: it frames the map and keeps chrome legible over the chart.
"""

from __future__ import annotations

import math

from PIL import Image, ImageDraw, ImageFont
import radar_3d
import interactive_aircraft
from functools import lru_cache

from radar_data import (Airframe, Contact, Route,
                        bearing_deg as data_bearing,
                        great_circle as data_great_circle,
                        haversine_nm as data_haversine)
from radar_tiles import nm_per_px, world_px_f

W, H = 400, 240
CONTENT_BOTTOM = 215            # first row owned by the daemon toolbar
FOOT_TOP, FOOT_TEXT = 196, 201
HEADER_H = 29
BAR_TOP = 196                   # info bar over the map

# ── fonts ───────────────────────────────────────────────────────────────────

FONT_DIRS = ("/usr/share/fonts/truetype/liberation/",
             "/usr/share/fonts/truetype/dejavu/",
             "/usr/share/fonts/truetype/liberation2/")
_fonts: dict = {}


def _font_path(mono: bool, bold: bool):
    import os
    if mono:
        names = (("LiberationMono-Bold.ttf", "DejaVuSansMono-Bold.ttf") if bold
                 else ("LiberationMono-Regular.ttf", "DejaVuSansMono.ttf"))
    else:
        names = (("LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf") if bold
                 else ("LiberationSans-Regular.ttf", "DejaVuSans.ttf"))
    for directory in FONT_DIRS:
        for name in names:
            if os.path.exists(directory + name):
                return directory + name
    return None


def font(size: int, mono: bool = False, bold=None):
    # Telemetry defaults to bold for crisp fixed-width digits; prose defaults
    # to regular so headings and values establish a visible hierarchy.
    bold = mono if bold is None else bool(bold)
    key = (size, mono, bold)
    if key not in _fonts:
        path = _font_path(mono, bold)
        _fonts[key] = ImageFont.truetype(path, size) if path else ImageFont.load_default()
    return _fonts[key]


def text(d, label, x, y, size=12, align="left", mono=False, fill=1, bold=None):
    face = font(size, mono, bold)
    box = d.textbbox((0, 0), label, font=face)
    width = box[2] - box[0]
    if align == "center":
        x -= width / 2
    elif align == "right":
        x -= width
    d.text((round(x - box[0]), round(y - box[1])), label, font=face, fill=fill)
    return width


def tw(d, label, size=12, mono=False, bold=None) -> int:
    box = d.textbbox((0, 0), label, font=font(size, mono, bold))
    return box[2] - box[0]


def fit(d, label, max_width, size=24, mono=True, floor=9, bold=None):
    while size > floor and tw(d, label, size, mono, bold) > max_width:
        size -= 1
    return size


def ellipsize(d, label, max_width, size=12, mono=False, bold=None):
    if not label:
        return ""
    if tw(d, label, size, mono, bold) <= max_width:
        return label
    while label and tw(d, label + "…", size, mono, bold) > max_width:
        label = label[:-1]
    return (label + "…") if label else "…"


def compass(deg) -> str:
    if deg is None:
        return ""
    pts = ("N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
           "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW")
    return pts[int(((deg % 360) + 11.25) // 22.5) % 16]


def src_label(src: str) -> str:
    return {"adsb": "ADS-B", "mlat": "MLAT", "tisb": "TIS-B",
            "mode_s": "MODE-S"}.get(src, "ADS-B")


# ── primitives ──────────────────────────────────────────────────────────────

def dotted_line(d, x0, y0, x1, y1, on=2, off=4, width=1):
    length = math.hypot(x1 - x0, y1 - y0)
    if length < 1:
        return
    steps = max(2, int(length))
    for i in range(0, steps, on + off):
        t0 = i / steps
        t1 = min(1.0, (i + on) / steps)
        if t1 > t0:
            d.line((x0 + (x1 - x0) * t0, y0 + (y1 - y0) * t0,
                    x0 + (x1 - x0) * t1, y0 + (y1 - y0) * t1), fill=1, width=width)


def plane_polygon(x, y, trk, size):
    pts = ((0.0, -1.0), (0.55, 0.62), (0.14, 0.34), (0.18, 0.92),
           (0.0, 0.78), (-0.18, 0.92), (-0.14, 0.34), (-0.55, 0.62))
    rad = math.radians(trk)
    ca, sa = math.cos(rad), math.sin(rad)
    return [(x + (px * ca - py * sa) * size, y + (px * sa + py * ca) * size)
            for px, py in pts]


def aircraft_silhouette_polygon(x, y, trk, size):
    """Recognizable top-down aircraft for close-follow map views."""
    pts = ((0.0, -1.28), (0.14, -1.02), (0.16, -0.28),
           (0.90, 0.18), (0.88, 0.38), (0.18, 0.25),
           (0.14, 0.80), (0.44, 1.04), (0.40, 1.18),
           (0.0, 1.02), (-0.40, 1.18), (-0.44, 1.04),
           (-0.14, 0.80), (-0.18, 0.25), (-0.88, 0.38),
           (-0.90, 0.18), (-0.16, -0.28), (-0.14, -1.02))
    rad = math.radians(trk)
    ca, sa = math.cos(rad), math.sin(rad)
    return [(x + (px * ca - py * sa) * size,
             y + (px * sa + py * ca) * size) for px, py in pts]


def aircraft_size_factor(type_code):
    """Approximate relative footprint from an ICAO aircraft designator.

    ADS-B supplies the type but not physical dimensions.  These groups keep a
    light aircraft visibly smaller than an airliner and a wide-body/heavy
    visibly larger, while unknown types retain the normal symbol size.
    """
    code = (type_code or "").upper().replace("-", "").strip()
    if not code:
        return 1.0
    if (code.startswith(("A38", "B74", "B77", "B78", "A33", "A34", "A35"))
            or code in {"AN22", "AN124", "AN225", "C5M", "B52"}):
        return 1.35
    if (code.startswith(("A30", "A31", "B76", "B75", "B73", "A32", "E19"))
            or code in {"MD11", "DC10", "IL96", "E290", "BCS1", "BCS3"}):
        return 1.12
    if (code.startswith(("CRJ", "E1", "AT", "DH8", "SF3", "JS", "F2TH"))
            or code in {"C130", "C17", "RJ85", "B461", "B462", "B463"}):
        return 0.88
    if code.startswith(("C1", "C2", "C3", "C4", "P", "SR", "DA", "PA", "BE", "R", "M")):
        return 0.72
    return 1.0


def glyph(d, c: Contact, x, y, size, bright=True):
    """One contact symbol. Ground traffic is a square, unknown track a dot."""
    if c.gnd:
        if bright:
            d.rectangle((x - 2, y - 2, x + 2, y + 2), fill=1)
        else:
            d.rectangle((x - 2, y - 2, x + 2, y + 2), outline=1)
        return
    if c.trk is None:
        if bright:
            d.ellipse((x - 2, y - 2, x + 2, y + 2), fill=1)
        else:
            d.ellipse((x - 2, y - 2, x + 2, y + 2), outline=1)
        return
    poly = plane_polygon(x, y, c.trk, size)
    if bright:
        d.polygon(poly, fill=1)
    else:
        d.polygon(poly, outline=1)


def detailed_aircraft_glyph(d, c: Contact, x, y, size, type_code=None):
    """Legible top-down aircraft marker with a map-clearing outline."""
    heading = c.trk if c.trk is not None else c.dir
    scaled = size * aircraft_size_factor(type_code or c.actype)
    d.polygon(aircraft_silhouette_polygon(x, y, heading, scaled + 1.5), fill=0)
    d.polygon(aircraft_silhouette_polygon(x, y, heading, scaled), fill=1)


def reticle(d, x, y, r=13, gap=5):
    for sx in (-1, 1):
        for sy in (-1, 1):
            d.line((x + sx * r, y + sy * r - sy * gap, x + sx * r, y + sy * r), fill=1)
            d.line((x + sx * r - sx * gap, y + sy * r, x + sx * r, y + sy * r), fill=1)


def pulse_ring(d, x, y, phase: float, r0=9, r1=20):
    """Expanding halo for the selected contact: the one bit of life on the map."""
    r = r0 + (r1 - r0) * phase
    if r < 3:
        return
    steps = max(12, int(2 * math.pi * r / 3))
    for i in range(steps):
        if i % 4 < 2:
            a = 2 * math.pi * i / steps
            d.ellipse((x + r * math.sin(a) - 1, y - r * math.cos(a) - 1,
                       x + r * math.sin(a) + 1, y - r * math.cos(a) + 1), fill=1)


def header(d, title, right=None, dot=None, sub=None, dots_view=None):
    d.rectangle((0, 0, W - 1, HEADER_H - 1), fill=0)
    names = {"path": "PATH", "map": "TRAFFIC", "list": "LIST", "detail": "DETAIL", "model": "MODEL", "stats": "STATS"}
    page = names.get(dots_view, "RADAR")
    d.rounded_rectangle((8, 5, 67, 21), radius=3, fill=1)
    text(d, page, 38, 9, 10, "center", bold=True, fill=0)
    # Fixed lanes prevent long identities, counts and status from colliding.
    text(d, ellipsize(d, title, 157, 13, bold=True), 77, 7, 13, bold=True)
    if right:
        text(d, ellipsize(d, right, 122, 11, mono=True),
             373, 9, 11, "right", mono=True)
    if dot is not None:
        d.ellipse((383, 10, 389, 16), fill=1 if dot else 0, outline=1)
    order = ("path", "map", "list", "detail", "model", "stats")
    for i, view in enumerate(order):
        x = 8 + i * 10
        d.line((x, 25, x + 6, 25), fill=1, width=2 if view == dots_view else 1)
    d.line((0, HEADER_H - 1, W - 1, HEADER_H - 1), fill=1)


def view_dots(d, view, y=12):
    """A compact four-stop rail: reads as navigation, not checkboxes."""
    order = ("path", "map", "list", "detail")
    active = order.index(view) if view in order else 0
    d.line((171, y + 2, 207, y + 2), fill=1)
    for i in range(4):
        cx = 171 + i * 12
        if i == active:
            d.rectangle((cx - 3, y - 1, cx + 3, y + 5), fill=1)
        else:
            d.ellipse((cx - 2, y, cx + 2, y + 4), outline=1)


def _footer_base(d):
    """One shared footer frame for all four screens."""
    d.rectangle((0, FOOT_TOP, W - 1, CONTENT_BOTTOM - 1), fill=0)
    d.line((0, FOOT_TOP, W - 1, FOOT_TOP), fill=1)


def _footer_text(value) -> str:
    """Normalize footer copy to one consistent, pixel-safe visual language."""
    return (str(value or "").upper()
            .replace("↑↓", "UP/DOWN")
            .replace("←", "BACK")
            .replace("·", "|"))


def _footer_fit(d, value, max_width, size=10) -> str:
    label = _footer_text(value)
    if tw(d, label, size, mono=True) <= max_width:
        return label
    while label and tw(d, label + "...", size, mono=True) > max_width:
        label = label[:-1]
    return label.rstrip() + "..."


def footer_strip(d, left="", right="", center=""):
    _footer_base(d)
    size = 10
    if center:
        text(d, _footer_fit(d, center, 360, size),
             200, FOOT_TEXT, size, "center", mono=True)
        return
    right = _footer_fit(d, right, 190 if left else 372, size)
    right_w = tw(d, right, size, mono=True) if right else 0
    if left:
        room = W - 28 - right_w - (16 if right else 0)
        text(d, _footer_fit(d, left, max(40, room), size),
             14, FOOT_TEXT, size, mono=True)
    if right:
        text(d, right, 386, FOOT_TEXT, size, "right", mono=True)


def info_bar(d, cells, right=None):
    """Independent telemetry cells keep later values from being truncated."""
    _footer_base(d)
    end = 390
    if right:
        badge = _footer_fit(d, right, 78, 9)
        width = tw(d, badge, 9, mono=True) + 10
        end -= width + 7
        text(d, badge, 390, FOOT_TEXT, 9, "right", mono=True)
    if not cells:
        return
    width = (end - 10) / len(cells)
    for i, (label, value) in enumerate(cells):
        x = 10 + i * width
        if i:
            d.line((int(x - 5), FOOT_TOP + 5, int(x - 5), CONTENT_BOTTOM - 5), fill=1)
        label = _footer_text(label)
        label_width = tw(d, label, 8, bold=False) + 4 if label else 0
        text(d, label, x, FOOT_TEXT + 1, 8)
        text(d, _footer_fit(d, value, max(12, width - label_width - 10), 10),
             x + label_width, FOOT_TEXT, 10, mono=True)


def map_caption(d, left, right=""):
    """Small quiet controls strip on a solid backing above the scale bar."""
    y = BAR_TOP - 39
    for label, x, align in ((left, 12, "left"), (right, 388, "right")):
        if not label:
            continue
        label = ellipsize(d, label, 182, 9)
        width = tw(d, label, 9)
        lx = x if align == "left" else x - width
        d.rectangle((lx - 3, y - 3, lx + width + 3, y + 10), fill=0)
        text(d, label, x, y, 9, align)


def attribution(d, label: str):
    text(d, label, 386, BAR_TOP - 11, 8, "right", mono=True)


def scale_bar(d, lat, zoom, x, y, max_px=80):
    nmpp = max(1e-6, nm_per_px(lat, zoom))
    span = nmpp * max_px
    unit = 10 ** math.floor(math.log10(max(span, 1e-6)))
    dist = max(n * unit for n in (1, 2, 5) if n * unit <= span)
    px = max(8, int(dist / nmpp))
    d.rectangle((x - 4, y - 17, x + px + 4, y + 5), fill=0)
    d.line((x, y, x + px, y), fill=1, width=2)
    d.line((x, y - 3, x, y + 3), fill=1)
    d.line((x + px, y - 3, x + px, y + 3), fill=1)
    text(d, f"{dist:g} nm", x + px / 2, y - 13, 9, "center", mono=True)


def latlon_grid_hint(lat, lon):
    ns = "N" if lat >= 0 else "S"
    ew = "E" if lon >= 0 else "W"
    return f"{abs(lat):.2f}{ns} {abs(lon):.2f}{ew}"


# ── render input ────────────────────────────────────────────────────────────

class UI:
    """Everything a screen needs to draw itself."""

    def __init__(self, **kw):
        self.view = "path"
        self.contacts: list = []
        self.selected = 0
        self.range_nm = 60.0
        self.zoom_nm = 60.0
        self.center = (0.0, 0.0)
        self.place = None
        self.route: Route | None = None
        self.airframe: Airframe | None = None
        self.photo: Image.Image | None = None
        self.base: Image.Image | None = None      # panel-sized map
        self.mini: Image.Image | None = None      # small map for DETAIL
        self.mini_zoom = 8.0
        self.zoom = 8.0
        self.map_center = (0.0, 0.0)
        self.airports: list = []                  # (code, lat, lon) for the chart
        self.attribution = ""
        self.pulse = 0.0
        self.model_frame = 0
        self.model_zoom = 1.0
        self.model_pitch = 27.0
        self.status = ""
        self.error: str | None = None
        self.age = 0.0
        self.alert: Contact | None = None
        self.alert_flash = False
        self.tilt_active = False
        self.tilt_cursor = (0.0, 0.0)
        self.tilt_hover: Contact | None = None
        self.tilt_hover_progress = 0.0
        self.wipe = 0.0
        self.wipe_from: str | None = None
        self.wipe_dir = 1
        self.wipe_old: bytes | None = None
        self.wipe_new: bytes | None = None
        self.hint = ""
        self.scroll = 0
        self.place_label = ""
        for k, v in kw.items():
            setattr(self, k, v)

    @property
    def sel(self) -> Contact | None:
        if not self.contacts:
            return None
        return self.contacts[max(0, min(self.selected, len(self.contacts) - 1))]


LIST_HEAD_Y, LIST_RULE_Y = 33, 46
LIST_TOP, LIST_ROW, LIST_ROWS = 52, 19, 7
GRID = (30, HEADER_H, 400, BAR_TOP)          # the map area on map screens


# ── entry point ─────────────────────────────────────────────────────────────

def render(u: UI) -> bytes:
    if u.wipe > 0 and u.wipe_from:
        return _wipe(u)
    return _screen(u, u.view)


def _screen(u: UI, view: str) -> bytes:
    im = Image.new("1", (W, H), 0)
    d = ImageDraw.Draw(im)
    if view == "map":
        _map(im, d, u)
    elif view == "list":
        _list(d, u)
    elif view == "detail":
        _detail(im, d, u)
    elif view == "model":
        _model(im, d, u)
    elif view == "stats":
        _stats(d, u)
    else:
        _path(im, d, u)
    if u.alert and u.error is None:
        _alert_band(d, u)
    _stale_band(d, u)
    notice = getattr(u, 'watch_notice', '')
    if notice and not u.alert and not u.error and u.age <= 30:
        d.rectangle((0, HEADER_H, W-1, HEADER_H+17),fill=1)
        text(d,ellipsize(d,notice,380,11,mono=True),10,HEADER_H+3,11,mono=True,fill=0)
    # Long routes and off-screen symbols must never enter daemon-owned pixels.
    d.rectangle((0, CONTENT_BOTTOM, W - 1, H - 1), fill=0)
    packed = im.tobytes()
    if len(packed) != 50 * H:
        raise RuntimeError(f"bad frame size {len(packed)}")
    return packed


def _wipe(u: UI) -> bytes:
    """Directional slide with a frozen old frame (its map never disappears)."""
    old = (Image.frombytes("1", (W, H), u.wipe_old) if u.wipe_old
           else Image.frombytes("1", (W, H), _screen(u, u.wipe_from)))
    if u.wipe_new is None:
        u.wipe_new = _screen(u, u.view)
    new = Image.frombytes("1", (W, H), u.wipe_new)
    shift = int(W * u.wipe)
    out = Image.new("1", (W, H), 0)
    if u.wipe_dir >= 0:
        out.paste(old, (-shift, 0))
        out.paste(new, (W - shift, 0))
    else:
        out.paste(old, (shift, 0))
        out.paste(new, (-W + shift, 0))
    return out.tobytes()


def _stale_band(d, u: UI):
    if not (u.error or u.age > 20 or (u.status and not u.contacts)):
        return
    if u.error == "HTTP 429":
        label = "RATE LIMITED · RETRYING"
    elif u.error:
        label = f"FEED LOST {u.error} · RETRYING"
    elif u.age > 20:
        label = f"CACHED DATA · {int(u.age)}s OLD"
    else:
        label = (u.status or "LOADING").upper()
    footer_strip(d, center=label)


def _alert_band(d, u: UI):
    if not u.alert or not u.alert_flash:
        return
    d.rectangle((0, 0, W - 1, 19), fill=1)
    text(d, f"EMERGENCY {u.alert.squawk or ''}", 8, 4, 12, mono=True, fill=0)
    text(d, (u.alert.emerg or u.alert.label)[:24], 392, 4, 11, "right", mono=True, fill=0)


def _projector(u: UI):
    """lat/lon -> panel pixels for the current map camera.

    Longitudes are unwrapped into the camera's 360-degree window so routes that
    cross the antimeridian (SFO to Sydney, say) draw as one line instead of a
    streak back across the whole map.
    """
    z = u.zoom
    c_lat, c_lon = u.map_center
    cx, cy = world_px_f(c_lat, c_lon, z)
    ox, oy = cx - W / 2.0, cy - H / 2.0

    def project(lat, lon):
        lon_u = lon + 360.0 * round((c_lon - lon) / 360.0)
        x, y = world_px_f(lat, lon_u, z)
        return x - ox, y - oy

    return project


def _map_base(im, u: UI):
    if u.base is not None:
        im.paste(u.base, (0, 0))
    # the daemon owns the bottom 25 px: keep the map out of its toolbar
    im.paste(Image.new("1", (W, H - CONTENT_BOTTOM), 0), (0, CONTENT_BOTTOM))


def _graticule(d, u: UI, project):
    """Faint dotted lat/lon grid, for orientation.

    The interval adapts to the zoom: the aim is a line every ~80 px, so the grid
    stays useful from a 5 nm scope out to a 250 nm one without ever crowding.
    """
    target_px = 110 if len(u.contacts) > 20 else 85
    for step in (0.02, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0):
        if step * 111.0 / nm_per_px(u.map_center[0], u.zoom) >= target_px:
            break
    else:
        return
    lat0 = math.floor(u.map_center[0] / step) * step
    lon0 = math.floor(u.map_center[1] / step) * step
    for i in range(-24, 25):
        la = lat0 + i * step
        if -85 < la < 85:
            _x1, y1 = project(la, u.map_center[1] - 40)
            # strictly clear of the daemon's bottom strip
            if HEADER_H <= y1 < CONTENT_BOTTOM:
                dotted_line(d, 0, y1, W, y1, on=1, off=6)
        lo = lon0 + i * step
        x1, _y1 = project(u.map_center[0] - 40, lo)
        if -4 <= x1 < W + 4:
            dotted_line(d, x1, HEADER_H, x1, CONTENT_BOTTOM - 1, on=1, off=6)


def _airports(d, u: UI, project, chosen: set = frozenset()):
    """Nearest known airports, decluttered into non-overlapping labels."""
    candidates = []
    for code, la, lo in u.airports:
        x, y = project(la, lo)
        if code in chosen or not (6 <= x < W - 6 and HEADER_H + 8 <= y < BAR_TOP - 8):
            continue
        dist = data_haversine(u.map_center[0], u.map_center[1], la, lo)
        candidates.append((dist, code, x, y))

    used = []
    for _dist, code, x, y in sorted(candidates)[:10]:
        d.ellipse((x - 2, y - 2, x + 2, y + 2), outline=1)
        if len(used) >= 6:
            continue
        width = tw(d, code, 9, mono=True)
        box = (x + 4, y - 6, x + 6 + width, y + 7)
        if box[2] >= W - 3 or box[1] <= HEADER_H or box[3] >= BAR_TOP:
            continue
        if any(not (box[2] < b[0] or box[0] > b[2]
                   or box[3] < b[1] or box[1] > b[3]) for b in used):
            continue
        text(d, code, x + 5, y - 5, 9, mono=True)
        used.append(box)


# ── PATH: the selected flight's whole route ────────────────────────────────

def _path_map_layer(im, d, u: UI):
    _map_base(im, u)
    c = u.sel
    if c is None:
        header(d, "FLIGHT APP", right="NO TRAFFIC", dot=(u.age < 15 and not u.error),
               dots_view="path")
        text(d, "NO CONTACTS IN RANGE", 200, 110, 14, "center", mono=True)
        text(d, "Open LIST and press Down to widen range", 200, 134, 10, "center")
        info_bar(d, [("", "--")], right=u.attribution)
        return

    rt = u.route if _route_credible(u.route, c) else None
    unconfirmed = rt is None and u.route is not None
    project = _projector(u)

    # PATH already carries a route/track; removing the graticule gives it the
    # visual hierarchy of a flight plan rather than another traffic map.
    _airports(d, u, project, chosen={rt.origin_code, rt.dest_code} if rt else frozenset())

    if rt:
        _draw_route(d, u, c, rt, project)
    else:
        _draw_track(d, u, c, project, unconfirmed)

    _home_marker(d, u, project)

    # selected aircraft, always drawn last and brightest
    x, y = project(c.lat, c.lon)
    if 0 <= x < W and HEADER_H + 8 <= y < BAR_TOP - 8:
        # One quiet selection cue; no pulsing ring layered over a reticle.
        reticle(d, x, y, r=13, gap=7)
        if u.zoom_nm <= 25:
            type_code = (u.airframe.icao_type
                         if u.airframe and u.airframe.icao_type else c.actype)
            # Knock out the route, track, and land stipple immediately behind
            # the aircraft so its wings and tail remain legible in one bit.
            detailed_aircraft_glyph(d, c, x, y, 10, type_code)
        else:
            glyph(d, c, x, y, 8 * aircraft_size_factor(c.actype), bright=True)

    heading = (f"{rt.origin_code or '?'} > {rt.dest_code or '?'}" if rt else c.label)
    status = ("FOLLOW" if u.zoom_nm <= 25 else "ROUTE") if rt else "TRACK ONLY"
    header(d, heading, right=status,
           dot=(u.age < 15 and not u.error),
           sub=" · ".join(b for b in (c.actype, c.reg)
                          if b and b.upper() != c.label.upper()),
           dots_view="path")

    attribution(d, u.attribution)
    scale_bar(d, u.map_center[0], u.zoom, 16, BAR_TOP - 14)
    map_caption(d, u.hint or (c.label if rt else "KNOB / UP-DN ZOOM"),
                "SOLID TRACK / DASH EST" if rt else f"{u.zoom_nm:g} NM")
    if rt:
        prog = rt.progress(c.lat, c.lon) or 0.0
        info_bar(d, [
            ("ALT", "GND" if c.gnd else (f"{c.alt:,}" if c.alt is not None else "---")),
            ("SPD", f"{int(c.spd)}" if c.spd is not None else "---"),
            ("ETE", _ete(rt, c, prog)),
            ("LEFT", f"{_remaining_nm(rt, c, prog):.0f}nm"),
        ])
    else:
        info_bar(d, [
            ("ALT", "GND" if c.gnd else (f"{c.alt:,}" if c.alt is not None else "---")),
            ("SPD", f"{int(c.spd)}" if c.spd is not None else "---"),
            ("DIST", f"{c.dst:.0f}nm"),
        ], right="UNCONFIRMED" if unconfirmed else "NO ROUTE")


def _path(im, d, u: UI):
    c = u.sel
    if c is None:
        _path_map_layer(im,d,u)
        return
    # Render map at native scale, then move its camera centre from y=120
    # to y=118. Crop the map, never stretch it or change geographic scale.
    layer = Image.new('1',(W,H),0)
    ld = ImageDraw.Draw(layer)
    _map_base(layer,u)
    source_project = _projector(u)
    rt = u.route if _route_credible(u.route,c) else None
    _airports(ld,u,source_project,chosen={rt.origin_code,rt.dest_code} if rt else frozenset())
    if rt:
        _draw_route(ld,u,c,rt,source_project)
    else:
        trail = _track_points_to_contact(c)
        for a,b in zip(trail,trail[1:]):
            ld.line((*source_project(*a),*source_project(*b)),fill=1,width=2)
    _home_marker(ld,u,source_project)
    x,y = source_project(c.lat,c.lon)
    if 0<=x<W and 75<=y<167:
        reticle(ld,x,y,r=13,gap=7)
        if u.zoom_nm<=25:
            type_code=u.airframe.icao_type if u.airframe and u.airframe.icao_type else c.actype
            detailed_aircraft_glyph(ld,c,x,y,10,type_code)
        else:
            glyph(ld,c,x,y,8*aircraft_size_factor(c.actype),bright=True)
    im.paste(layer.crop((0,74,W,166)),(0,72))
    status=('FOLLOW' if u.zoom_nm<=25 else 'ROUTE') if rt else 'TRACK ONLY'
    header(d,c.label,right=status,dot=(u.age<15 and not u.error),dots_view='path')
    if rt:
        d.rounded_rectangle((9,37,79,66),radius=4,fill=1)
        text(d,ellipsize(d,rt.origin_code or '?',62,20,bold=True),44,42,20,'center',bold=True,fill=0)
        text(d,ellipsize(d,rt.dest_code or '?',75,20,bold=True),384,42,20,'right',bold=True)
        d.line((91,52,300,52),fill=1)
        d.polygon(((294,48),(301,52),(294,56)),fill=1)
        text(d,ellipsize(d,rt.origin_city or rt.origin_name or 'DEPARTURE',201,8),91,38,8)
        text(d,ellipsize(d,rt.dest_city or rt.dest_name or 'DESTINATION',201,8),300,59,8,'right')
    else:
        d.rounded_rectangle((9,37,110,65),radius=4,outline=1)
        text(d,'OBSERVED',59,43,12,'center',bold=True)
        text(d,'FLIGHT TRAIL',125,39,15,bold=True)
        text(d,'Route unconfirmed' if u.route else 'Route unavailable',125,58,8)
    scale_bar(d,u.map_center[0],u.zoom,12,157)
    text(d,'SOLID TRACK / DASH EST' if rt else 'OBSERVED POSITIONS',388,153,8,'right')
    prog=(rt.progress(c.lat,c.lon) or 0) if rt else 0
    metrics=[('ALTITUDE',f'{c.alt:,}' if c.alt is not None else '--','FT'),
             ('SPEED',str(int(c.spd)) if c.spd is not None else '--','KT'),
             ('EST TIME',_ete(rt,c,prog) if rt else '--',''),
             ('REMAINING' if rt else 'FROM YOU',f'{_remaining_nm(rt,c,prog):.0f}' if rt else f'{c.dst:.0f}','NM')]
    for i,(key,value,unit) in enumerate(metrics):
        x=8+i*98
        d.rounded_rectangle((x,170,x+92,201),radius=3,outline=1)
        text(d,key,x+5,174,8)
        text(d,ellipsize(d,value,70,15,bold=True),x+5,184,15,bold=True)
        if unit:text(d,unit,x+87,190,7,'right')
    text(d,ellipsize(d,u.place_label,156,8),10,206,8)
    # Preserve tile-provider credit even with the new compact map layout.
    credit=u.attribution or 'KNOB / KEYS ZOOM'
    text(d,ellipsize(d,credit,218,8),390,206,8,'right')


def _remaining_nm(rt: Route, c: Contact, prog: float) -> float:
    if None in (rt.origin_lat, rt.origin_lon, rt.dest_lat, rt.dest_lon):
        return 0.0
    total = data_haversine(rt.origin_lat, rt.origin_lon, rt.dest_lat, rt.dest_lon)
    return max(0.0, total * (1.0 - prog))


def _ete(rt: Route, c: Contact, prog: float) -> str:
    """Estimated time en route at current groundspeed (not scheduled ETA)."""
    if c.gnd or c.spd is None or c.spd < 30:
        return "--"
    minutes = int(round(_remaining_nm(rt, c, prog) / c.spd * 60))
    if minutes >= 24 * 60:
        return ">24h"
    return f"{minutes // 60}h{minutes % 60:02d}" if minutes >= 60 else f"{minutes}m"


def _route_credible(rt: Route | None, c: Contact) -> bool:
    if not rt:
        return False
    off = rt.off_track_nm(c.lat, c.lon)
    return off is None or off <= 250.0


def _route_points_through_contact(rt: Route, c: Contact, steps=72):
    """Route samples whose solid/dotted join is the live aircraft position."""
    if None in (rt.origin_lat, rt.origin_lon, rt.dest_lat, rt.dest_lon):
        return [], 0
    prog = rt.progress(c.lat, c.lon)
    prog = 0.5 if prog is None else prog
    before_steps = max(2, int(steps * prog))
    after_steps = max(2, steps - before_steps)
    before = data_great_circle(
        (rt.origin_lat, rt.origin_lon), (c.lat, c.lon), before_steps)
    after = data_great_circle(
        (c.lat, c.lon), (rt.dest_lat, rt.dest_lon), after_steps)
    # The shared point is included once. `split` is the first dotted segment,
    # whose first endpoint is therefore exactly the aircraft coordinate.
    return before + after[1:], len(before) - 1


def _draw_route(d, u: UI, c: Contact, rt: Route, project):
    pts, _ = _route_points_through_contact(rt, c)
    if len(pts) < 2:
        return

    # Both route legs are estimates, including origin-to-current-position.
    # Only the actual observed trail (plus filtered display position) is solid.
    # Carry dash phase across short route segments; restarting per segment
    # can accidentally turn a densely sampled route into a solid line.
    phase = 0.0
    for a, b in zip(pts, pts[1:]):
        x1, y1 = project(*a)
        x2, y2 = project(*b)
        length = math.hypot(x2-x1, y2-y1)
        steps = max(1, int(math.ceil(length)))
        for j in range(steps):
            distance = length*j/steps
            if (phase+distance) % 9 < 4:
                x = x1+(x2-x1)*j/steps
                y = y1+(y2-y1)*j/steps
                if 0 <= x < W and HEADER_H <= y < BAR_TOP:
                    d.point((round(x), round(y)), fill=1)
        phase = (phase+length) % 9
    trail = _track_points_to_contact(c)
    for a, b in zip(trail, trail[1:]):
        x1, y1 = project(*a)
        x2, y2 = project(*b)
        # Knock out the estimate underneath so solid history is distinct.
        d.line((x1, y1, x2, y2), fill=0, width=4)
        d.line((x1, y1, x2, y2), fill=1, width=2)

    for point, code in ((rt.origin_code and (rt.origin_lat, rt.origin_lon), rt.origin_code),
                        (rt.dest_code and (rt.dest_lat, rt.dest_lon), rt.dest_code)):
        if not point or None in point[:2] if isinstance(point, tuple) else True:
            continue
        x, y = project(point[0], point[1])
        if -20 <= x < W + 20 and HEADER_H + 4 <= y < BAR_TOP - 8:
            d.ellipse((x - 6, y - 6, x + 6, y + 6), outline=1, width=2)
            d.ellipse((x - 2, y - 2, x + 2, y + 2), fill=1)
            _tag(d, code or "?", x, y, below=True)


def _track_points_to_contact(c: Contact):
    """Observed trail plus the current filtered display position."""
    trail = list(c.track)
    current = (c.lat, c.lon)
    if not trail or (abs(trail[-1][0] - current[0]) > 1e-8
                     or abs(trail[-1][1] - current[1]) > 1e-8):
        trail.append(current)
    return trail


def _draw_track(d, u: UI, c: Contact, project, unconfirmed: bool = False):
    """No usable route: show where the aircraft has actually been."""
    # `c` carries the current Kalman-filtered display position. Join the last
    # measured ADS-B fix to it so the trail remains attached while prediction
    # advances the icon between feed sweeps.
    trail = _track_points_to_contact(c)
    prev = None
    for lat, lon in trail:
        p = project(lat, lon)
        if prev:
            d.line((prev[0], prev[1], p[0], p[1]), fill=1, width=2)
        prev = p
    if prev and len(trail) >= 2:
        d.ellipse((prev[0] - 3, prev[1] - 3, prev[0] + 3, prev[1] + 3), outline=1)

    # The note belongs under the header: the middle of the map is the aircraft's.
    # A rejected route is a different story from no route at all, and saying
    # "private or military" about a flight whose callsign is simply wrong would
    # be a lie about the data.
    label = ("TRACK ONLY · ROUTE UNCONFIRMED" if unconfirmed
             else "TRACK ONLY · NO ROUTE DATA")
    lw = tw(d, label, 10, mono=True) + 12
    d.rectangle((200 - lw / 2, HEADER_H + 4, 200 + lw / 2, HEADER_H + 18), fill=0)
    text(d, label, 200, HEADER_H + 6, 10, "center", mono=True)


def _tag(d, label, x, y, below=False):
    """Small inverted label clipped to the map area."""
    label = (label or "")[:10]
    w = tw(d, label, 11, mono=True) + 8
    tx = max(4, min(x + 16, W - w - 4))
    ty = y + (18 if below else -20)
    ty = max(HEADER_H + 4, min(ty, BAR_TOP - 18))
    d.rectangle((tx, ty, tx + w, ty + 14), fill=1)
    text(d, label, tx + 4, ty + 2, 11, mono=True, fill=0)


def _home_marker(d, u: UI, project):
    """High-contrast receiver marker shared by PATH and TRAFFIC."""
    x, y = project(u.center[0], u.center[1])
    if not (8 <= x < W - 8 and HEADER_H + 8 <= y < BAR_TOP - 12):
        return
    d.ellipse((x - 7, y - 7, x + 7, y + 7), fill=0, outline=1, width=2)
    d.ellipse((x - 2, y - 2, x + 2, y + 2), fill=1)
    d.line((x, y + 7, x, y + 11), fill=1, width=2)


# ── MAP: local traffic ─────────────────────────────────────────────────────

def _traffic_tag(d, label, x, y, occupied):
    """Try four label positions; omit a secondary label rather than overlap."""
    label = (label or '')[:10]
    w = tw(d, label, 11, mono=True) + 8
    for dx, dy in ((16,-20),(16,18),(-w-16,-20),(-w-16,18)):
        tx = max(4, min(x+dx, W-w-4))
        ty = max(HEADER_H+4, min(y+dy, BAR_TOP-52))
        box = (tx,ty,tx+w,ty+14)
        if any(box[0] < b[2]+3 and box[2]+3 > b[0]
               and box[1] < b[3]+3 and box[3]+3 > b[1] for b in occupied):
            continue
        d.rectangle(box,fill=1)
        text(d,label,tx+4,ty+2,11,mono=True,fill=0)
        occupied.append(box)
        return box
    return None


def _map(im, d, u: UI):
    _map_base(im, u)
    n = len(u.contacts)
    project = _projector(u)
    sel = u.sel
    hover = u.tilt_hover if u.tilt_active else None

    _graticule(d, u, project)
    _airports(d, u, project)

    _home_marker(d, u, project)

    # nearest first so the important ones land on top; cap for legibility
    shown = list(u.contacts[:26])
    for priority in (sel, hover):
        if priority and all(c.hex != priority.hex for c in shown):
            shown.append(priority)
    occupied = []
    for priority in (sel, hover):
        if priority:
            px, py = project(priority.lat, priority.lon)
            occupied.append((px-13,py-13,px+13,py+13))
    for i, c in enumerate(reversed(shown)):
        x, y = project(c.lat, c.lon)
        if not (0 <= x < W and HEADER_H <= y < BAR_TOP):
            continue
        is_sel = sel is not None and c.hex == sel.hex
        # The selected aircraft gets a detailed silhouette below when closely
        # followed; avoid leaving the generic marker underneath it.
        if is_sel:
            continue
        base_size = 6 if is_sel else 5
        if u.zoom_nm <= 60 and not c.gnd:
            # At useful traffic ranges use the recognizable silhouette, not
            # the compact navigation-arrow marker used on wide-area views.
            detailed_aircraft_glyph(d, c, x, y, base_size, c.actype)
        else:
            glyph(d, c, x, y,
                  base_size * aircraft_size_factor(c.actype), bright=True)
    if sel:
        x, y = project(sel.lat, sel.lon)
        if 0 <= x < W and HEADER_H - 8 <= y < BAR_TOP:
            if u.zoom_nm <= 25:
                type_code = (u.airframe.icao_type
                             if u.airframe and u.airframe.icao_type else sel.actype)
                scale = aircraft_size_factor(type_code)
                detailed_aircraft_glyph(d, sel, x, y, 10, type_code)
                reticle(d, x, y, r=max(14, int(13 * scale)), gap=5)
            else:
                glyph(d, sel, x, y, 7 * aircraft_size_factor(sel.actype), bright=True)
                reticle(d, x, y, r=12, gap=5)
            _traffic_tag(d, sel.label, x, y, occupied)

    if u.tilt_active:
        # Directional navigation previews the aircraft that will be selected;
        # there is no free cursor and the chart remains stationary.
        if hover:
            hx, hy = project(hover.lat, hover.lon)
            if 0 <= hx < W and HEADER_H <= hy < BAR_TOP:
                radius = 7
                steps = max(1, int(16 * u.tilt_hover_progress))
                pts = []
                for i in range(steps + 1):
                    angle = -math.pi / 2 + 2 * math.pi * i / 16
                    pts.append((hx + radius * math.cos(angle),
                                hy + radius * math.sin(angle)))
                if len(pts) > 1:
                    d.line(pts, fill=1, width=2)
                if not sel or hover.hex != sel.hex:
                    _traffic_tag(d, hover.label, hx, hy, occupied)
                reticle(d, hx, hy, r=11, gap=4)

    # Separate map annotations and instrument strip from plotted traffic.
    d.rectangle((0,146,W-1,214),fill=0)
    scale_bar(d,u.map_center[0],u.zoom,12,159)
    text(d,f'SEARCH {u.range_nm:g} NM',388,148,9,'right')
    count = f"{len(shown)}/{n} AC" if n > len(shown) else (f"{n} AC" if n else "NONE")
    camera_mode = getattr(u,'traffic_camera_mode',
                          'FOLLOW' if sel and u.zoom_nm<=25 else 'HOME')
    header(d,f'SCOPE {u.zoom_nm:.0f} NM',right=count,
           dot=(u.age<15 and not u.error),dots_view='map')
    d.rectangle((76,0,376,23),fill=0)
    text(d,f'{u.zoom_nm:g} NM',82,5,17,bold=True)
    text(d,'SCOPE',158,13,8)
    d.line((192,6,192,23),fill=1)
    text(d,camera_mode,204,10,10,bold=True)
    text(d,count,373,9,11,'right',mono=True)

    focus=hover or sel
    d.rounded_rectangle((8,168,391,201),radius=4,outline=1)
    d.rounded_rectangle((9,169,159,200),radius=3,fill=1)
    if focus:
        text(d,ellipsize(d,focus.label,135,16,bold=True),17,173,16,bold=True,fill=0)
        type_code=(u.airframe.icao_type if focus is sel and u.airframe and u.airframe.icao_type else focus.actype)
        role='CANDIDATE' if hover and (not sel or hover.hex!=sel.hex) else 'SELECTED'
        text(d,ellipsize(d,f'{type_code or "--"} / {role}',134,8),18,191,8,fill=0)
        text(d,'ALT FT',171,173,8)
        altitude='GND' if focus.gnd else (f'{focus.alt:,}' if focus.alt is not None else '--')
        text(d,ellipsize(d,altitude,80,15,bold=True),171,184,15,bold=True)
        d.line((257,174,257,195),fill=1)
        text(d,'DIST NM',268,173,8)
        text(d,ellipsize(d,f'{focus.dst:.1f}',61,15,bold=True),268,184,15,bold=True)
        text(d,f'{int(focus.spd)} KT' if focus.spd is not None else '-- KT',382,188,9,'right',mono=True)
    else:
        text(d,'NO CONTACTS',17,176,13,bold=True,fill=0)
        text(d,'WIDEN SEARCH IN LIST',172,181,10)
    text(d,ellipsize(d,u.place_label,135,8),10,206,8)
    text(d,ellipsize(d,u.attribution or 'TILT SELECT / KNOB ZOOM',235,8),390,206,8,'right')
    notice=u.hint or ('Level to switch again' if hover and u.tilt_hover_progress>=1 else 'Hold tilt to select' if hover else '')
    if notice:
        # Temporary action feedback must not be lost to the compact layout.
        d.rectangle((8,HEADER_H+2,391,HEADER_H+17),fill=0)
        text(d,ellipsize(d,notice,374,10),12,HEADER_H+4,10)


# ── LIST ────────────────────────────────────────────────────────────────────

def _list(d, u: UI):
    n = len(u.contacts)
    header(d, f"{u.range_nm:.0f} NM RANGE", right=f"{n} AIRCRAFT",
           dot=(u.age < 15 and not u.error), dots_view="list")
    text(d, "CALLSIGN", 20, LIST_HEAD_Y, 9, bold=True)
    text(d, "TYPE", 142, LIST_HEAD_Y, 9, bold=True)
    text(d, "ALT FT", 276, LIST_HEAD_Y, 9, "right", bold=True)
    text(d, "DIST NM", 378, LIST_HEAD_Y, 9, "right", bold=True)
    d.line((18, LIST_RULE_Y, 384, LIST_RULE_Y), fill=1)

    for i in range(LIST_ROWS):
        idx = u.scroll + i
        if idx >= n:
            break
        c = u.contacts[idx]
        y = LIST_TOP + i * LIST_ROW
        selected = idx == u.selected
        if selected:
            d.rounded_rectangle((10, y - 3, 385, y + LIST_ROW - 4), radius=3, fill=1)
            d.polygon(((15, y + 3), (15, y + 9), (18, y + 6)), fill=0)
        ink = 0 if selected else 1
        text(d, ellipsize(d, c.label, 98, 13, mono=True), 24, y, 13, mono=True, fill=ink)
        trend = c.trend()
        if trend in ('▲', '▼'):
            text(d, trend, 202, y + 1, 10, mono=True, fill=ink)
        text(d, ellipsize(d, c.actype or "--", 48, 11), 142, y + 2, 11, fill=ink)
        alt = "GND" if c.gnd else (f"{c.alt:,}" if c.alt is not None else "---")
        text(d, alt, 276, y, 13, "right", mono=True, fill=ink)
        text(d, f"{c.dst:.1f}", 378, y, 13, "right", mono=True, fill=ink)

    if not n:
        text(d, "NO CONTACTS IN RANGE", 200, 110, 15, "center", mono=True)
        text(d, "Turn knob or press Down to widen range", 200, 134, 10, "center")

    if n > LIST_ROWS:
        t0, t1 = LIST_TOP - 4, LIST_TOP + LIST_ROWS * LIST_ROW - 8
        d.rectangle((390, t0, 393, t1), outline=1)
        hgt = max(6, int((t1 - t0) * LIST_ROWS / n))
        span = max(1, n - LIST_ROWS)
        y = t0 + int((t1 - t0 - hgt) * (u.scroll / span))
        d.rectangle((391, y, 392, y + hgt), fill=1)

    pos = f"{u.selected + 1}/{n}" if n else "0/0"
    footer_strip(d, f"{pos}  {u.place_label}", right=u.hint or "KNOB RANGE | TAP INFO")


# ── DETAIL ──────────────────────────────────────────────────────────────────

def _detail(im, d, u: UI):
    c = u.sel
    if not c:
        header(d, "FLIGHT DETAIL", dots_view="detail")
        text(d, "NO AIRCRAFT SELECTED", 200, 110, 14, "center", mono=True)
        footer_strip(d, u.place_label, right="← back")
        return

    actype = (u.airframe.icao_type if u.airframe and u.airframe.icao_type else c.actype)
    sub = " · ".join(b for b in (actype, c.reg) if b and b.upper() != c.label.upper())
    registration = (u.airframe.registration if u.airframe and u.airframe.registration else c.reg)
    identity = " / ".join(value for value in (registration, actype) if value) or c.hex.upper()
    header(d, c.label, right=identity,
           dot=(u.age < 15 and not u.error), sub=sub, dots_view="detail")

    # route strip with flown progress
    rt = u.route if _route_credible(u.route, c) else None
    y0 = 38
    if rt and rt.origin_code and rt.dest_code:
        text(d, rt.origin_code, 18, y0, 16, mono=True)
        text(d, ellipsize(d, rt.origin_city or rt.origin_name or "", 96, 10), 18, y0 + 19, 10)
        text(d, rt.dest_code, 384, y0, 16, "right", mono=True)
        text(d, ellipsize(d, rt.dest_city or rt.dest_name or "", 96, 10),
             384, y0 + 19, 10, "right")
        x1, x2, ly = 88, 306, y0 + 8
        prog = rt.progress(c.lat, c.lon) or 0.0
        px = x1 + (x2 - x1) * prog
        d.line((x1, ly, px, ly), fill=1, width=2)
        dotted_line(d, px, ly, x2, ly, on=1, off=3)
        d.polygon(plane_polygon(px, ly, 90, 7), fill=1)
        d.line((x1, ly - 4, x1, ly + 4), fill=1)
        d.line((x2, ly - 4, x2, ly + 4), fill=1)
        text(d, f"EST {int(prog * 100)}%", 197, y0 + 16, 9, "center", mono=True)
    elif u.route and u.route.origin_code and u.route.dest_code:
        text(d, f"{u.route.origin_code}  →  {u.route.dest_code}", 200, y0, 15,
             "center", mono=True)
        text(d, "ROUTE UNCONFIRMED FOR THIS FLIGHT", 200, y0 + 22, 10,
             "center", mono=True)
    elif c.cs:
        text(d, "NO ROUTE DATA", 200, y0 + 2, 12, "center", mono=True)
        text(d, "showing observed position", 200, y0 + 20, 10, "center")
    else:
        text(d, "NO CALLSIGN TRANSMITTED", 200, y0 + 2, 12, "center", mono=True)

    # DETAIL restores the aircraft photograph, with its trail as an offline fallback.
    px_, py_, pw_, ph_ = 18, 82, 168, 92
    if u.photo is not None:
        d.rectangle((px_ - 1, py_ - 1, px_ + pw_, py_ + ph_), outline=1)
        im.paste(u.photo.resize((pw_, ph_)), (px_, py_))
    else:
        _track_plot(d, u, (px_, py_, pw_, ph_))
        text(d, "NO PHOTO", px_ + pw_ - 7, py_ + 7, 8, "right")

    # telemetry
    gx = 198
    d.line((gx - 8, py_, gx - 8, py_ + ph_ + 4), fill=1)
    rows = (
        ("ALT", "GND" if c.gnd else (f"{c.alt:,} ft" if c.alt is not None else "---")),
        ("SPD", f"{int(c.spd)} kt" if c.spd is not None else "---"),
        ("V/S", (f"{'+' if (c.vs or 0) > 0 else ''}{c.vs:,} fpm"
                 if c.vs is not None and not c.gnd else "---")),
        ("DIST", f"{c.dst:.1f} nm"),
        ("BRG", f"{int(c.dir):03d}° {compass(c.dir)}"),
        ("SQK", c.squawk or "----"),
    )
    for i, (k, v) in enumerate(rows):
        y = py_ + 4 + i * 15
        text(d, k, gx, y + 2, 9)
        text(d, v, 384, y, 12, "right", mono=True)

    af = u.airframe
    bits = []
    if af:
        if af.model:
            bits.append(af.model.upper())
        if af.owner:
            bits.append("OWNER: " + af.owner.upper())
        elif af.manufacturer:
            bits.append("MFR: " + af.manufacturer.upper())
    if not bits and af is None:
        # No airframe record (common for a first sighting, or offline): fall back
        # to what the transponder told us rather than a bare ICAO hex code.
        bits = [b for b in (c.actype,) if b]
        if c.reg and c.reg.upper() != c.label.upper():
            bits.append(c.reg.upper())
    if not bits:
        bits.append(c.hex.upper())
    if af and af.registration and af.registration.upper() != c.label.upper():
        bits.append(af.registration.upper())
    text(d, ellipsize(d, " · ".join(bits), 364, 10), 18, 182, 10)
    footer_strip(d, "SWIPE LEFT  LIST", right="SWIPE RIGHT  MODEL")


def _stats(d, u):
    stats = getattr(u, 'stats', {}) or {}
    header(d, 'OBSERVED TODAY', right=stats.get('day',''), dots_view='stats')
    if getattr(u, 'stats_error', None):
        text(d,'LOCAL STATS UNAVAILABLE',200,90,14,'center')
        text(d,'Live traffic is unaffected',200,115,11,'center')
    elif not stats:
        text(d,'WAITING FOR LIVE SWEEP',200,95,14,'center')
        text(d,'No historical data is invented',200,120,11,'center')
    else:
        # High-contrast hero tile; all charts encode recorded data only.
        total = max(0, stats['count'])
        d.rounded_rectangle((10,38,189,96),radius=6,fill=1)
        text(d,ellipsize(d,str(total),155,32,bold=True),20,42,32,bold=True,fill=0)
        text(d,'UNIQUE AIRCRAFT TODAY',21,81,9,bold=True,fill=0)

        seconds = max(0, stats['seconds'])
        minutes = int(seconds//60)
        # 24 hour segmented gauge: outlined means unmonitored, filled observed.
        cx, cy, radius = 222, 65, 23
        fraction = min(1, seconds/86400)
        for i in range(24):
            start = -90+i*15+2
            d.arc((cx-radius,cy-radius,cx+radius,cy+radius),start,start+10,
                  fill=1,width=4 if (i+.5)/24<=fraction else 1)
        text(d,f'{fraction*100:.0f}%',cx,60,10,'center',mono=True)
        text(d,f'{minutes//60}h {minutes%60:02d}m',256,44,19,bold=True)
        text(d,'MONITORED / 24H',256,69,9)
        text(d,'VISIBLE SWEEPS ONLY',256,83,8)

        text(d,'TYPE MIX',12,105,10,bold=True)
        text(d,'SHARE OF DAILY UNIQUE',203,106,8,'right')
        for i,(kind,count) in enumerate(stats['top'][:3]):
            y = 124+i*21
            text(d,ellipsize(d,kind,57,10,mono=True),12,y,10,mono=True)
            d.rectangle((74,y+2,164,y+9),outline=1)
            width = int(87*min(1,count/max(1,total)))
            if width:
                d.rectangle((76,y+4,75+width,y+7),fill=1)
            text(d,str(count),203,y,10,'right',mono=True)
        if not stats['top']:
            text(d,'AWAITING SIGHTINGS',12,140,10)

        d.rounded_rectangle((218,104,389,183),radius=6,outline=1)
        # A small target emblem marks closest observed pass, not live position.
        d.ellipse((230,114,242,126),outline=1)
        d.ellipse((234,118,238,122),fill=1)
        text(d,'CLOSEST PASS',249,116,9,bold=True)
        nearest=stats['nearest']
        if nearest:
            text(d,f'{nearest[1]:.1f}',230,132,27,bold=True)
            text(d,'NM',378,146,11,'right',mono=True)
            text(d,ellipsize(d,nearest[0],147,10,mono=True),230,167,10,mono=True)
        else:
            text(d,'--',230,132,27,bold=True)
            text(d,'NONE OBSERVED',230,166,9)
    footer_strip(d,u.place_label,right='SWIPE LEFT  MODEL')


MODEL_NAMES = {
    'a320': 'AIRBUS A320', 'b738': 'BOEING 737-800',
    'b38m': 'BOEING 737 MAX 8', 'e175': 'EMBRAER E175',
    'b789': 'BOEING 787-9', 'c172': 'CESSNA 172P',
    'b744': 'BOEING 747-400', 'a388': 'AIRBUS A380-800',
    'pa28': 'PIPER PA-28 WARRIOR', 'r44': 'ROBINSON R44',
    'c550': 'CESSNA CITATION II', 'dhc6': 'DHC-6 TWIN OTTER',
    'jet': 'GENERIC JET', 'prop': 'LIGHT AIRCRAFT',
    'heli': 'GENERIC HELICOPTER', 'turboprop': 'GENERIC TURBOPROP',
}


@lru_cache(maxsize=24)
def _model_chrome(callsign, aircraft_type, zoom, label):
    """Immutable cached layout: do not rerasterize text on every tilt frame."""
    im = Image.new("1",(W,H),0)
    d = ImageDraw.Draw(im)
    header(d,callsign,right=f"{aircraft_type or 'AIRCRAFT'} {zoom:g}X",dots_view="model")
    kind, _ = radar_3d.model_for(aircraft_type)
    name = MODEL_NAMES.get(kind, 'AIRCRAFT MODEL')
    if label == 'CACHED VIEW / YAW ONLY':
        name = 'CACHED AIRCRAFT VIEW'
    # Keep the full 400x160 aircraft viewport. The remaining 23 pixels carry
    # a prominent name and a smaller, separate truthfulness/control line.
    text(d, ellipsize(d,name,380,14,bold=True),200,194,14,'center',bold=True)
    status = f"{aircraft_type or 'UNKNOWN'} / {label}"
    text(d,ellipsize(d,status,232,8),8,207,8)
    text(d,'TILT / KNOB-KEY ZOOM',392,207,8,'right')
    return im


def _aircraft_card(d, u, c, actype, kind, label):
    from aircraft_cards import CARDS
    header(d, c.label, right='AIRCRAFT INFO', dots_view='model')
    name = MODEL_NAMES.get(kind, 'AIRCRAFT REFERENCE')
    text(d, ellipsize(d,name,364,17,bold=True),18,40,17,bold=True)
    reference = 'REF' in label or 'APPROX' in label
    status = ('DISPLAYED REFERENCE / NOT SELECTED TYPE' if reference
              else 'TYPE REFERENCE / NOT LIVE SPECIFICATIONS')
    text(d,status,18,63,9)
    text(d,ellipsize(d,f"SELECTED: {actype or 'UNKNOWN'} / {label}",364,10),18,79,10)
    data = CARDS.get(kind)
    if data:
        category, engines, length, span, note = data
        rows = [('CLASS',category),('ENGINES',str(engines)),
                ('LENGTH',length or 'NOT VERIFIED'),
                ('ROTOR DIA' if kind=='r44' else 'WINGSPAN',span or 'NOT VERIFIED')]
        for i,(key,value) in enumerate(rows):
            y=101+i*18
            text(d,key,18,y,10)
            text(d,value,382,y,12,'right',mono=True)
        text(d,ellipsize(d,note,364,10),18,179,10)
    else:
        text(d,'NO VERIFIED SPECIFICATIONS',200,130,12,'center')
    footer_strip(d,'OFFLINE REFERENCE',right='TAP MODEL / LEFT DETAIL')


def _model(im, d, u: UI):
    c = u.sel
    if c is None:
        header(d, "AIRCRAFT VIEW", dots_view="model")
        text(d, "NO AIRCRAFT SELECTED", 200, 106, 14, "center", mono=True)
        footer_strip(d, "SWIPE LEFT  DETAIL")
        return
    actype = u.airframe.icao_type if u.airframe and u.airframe.icao_type else c.actype
    kind, label = radar_3d.model_for(actype)
    if getattr(u, 'model_card', False):
        _aircraft_card(d,u,c,actype,kind,label)
        return
    zoom = max(.75, min(2.0, u.model_zoom))
    try:
        frame = interactive_aircraft.render(kind, 35+u.model_frame*3, u.model_pitch, zoom)
    except (OSError, ValueError, KeyError):
        # Retain a safe static/one-axis view if the native module or mesh is absent.
        try:
            frame = radar_3d.render(kind, int(u.model_frame)%120, 400,160)
        except (OSError,ValueError,KeyError):
            frame = radar_3d.render("jet",int(u.model_frame)%120,400,160)
        label = "CACHED VIEW / YAW ONLY"
        if zoom != 1.0:
            scaled = frame.resize((round(400*zoom),round(160*zoom)),Image.Resampling.NEAREST)
            frame = Image.new("1", (400,160))
            frame.paste(scaled,((400-scaled.width)//2,(160-scaled.height)//2))
    # Bound header precision while tilt continuously varies the actual scale.
    im.paste(_model_chrome(c.label,actype,round(zoom,2),label),(0,0))
    im.paste(frame, (0, 32))


def _track_plot(d, u: UI, box):
    x, y, w, h = box
    d.rectangle((x, y, x + w, y + h), outline=1)
    c = u.sel
    text(d, "FLIGHT TRAIL", x + 8, y + 7, 9, bold=True)
    if c is None:
        return
    points = _track_points_to_contact(c)
    # Fit an observed trail to this inset without needing any network tiles.
    lon0 = c.lon
    cos_lat = max(.05, math.cos(math.radians(c.lat)))
    coords = [(((lon - lon0 + 180) % 360 - 180) * cos_lat, -lat)
              for lat, lon in points]
    xs, ys = zip(*coords)
    dx, dy = max(xs) - min(xs), max(ys) - min(ys)
    scale = min((w - 38) / max(dx, .001), (h - 48) / max(dy, .001))
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    path = [(x + w / 2 + (px - cx) * scale,
             y + h / 2 + 8 + (py - cy) * scale) for px, py in coords]
    if len(path) > 1:
        d.line(path, fill=1, width=2)
        sx, sy = path[0]
        d.ellipse((sx - 2, sy - 2, sx + 2, sy + 2), outline=1)
    hx, hy = path[-1]
    detailed_aircraft_glyph(d, c, hx, hy, 6, c.actype)
