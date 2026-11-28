#!/usr/bin/env python3
"""
Lapis Flight Radar — interactive map app for the built-in 400x240 display.

Four screens, driven entirely by the device's own hardware:

    PATH    the selected flight's whole route over a map, with its position on it
    MAP     local traffic over a map
    LIST    scrolling traffic list
    DETAIL  one flight: photo, telemetry, flown-progress

    fingerprint swipe  ↑ ↓          move the selection through traffic
    fingerprint swipe  ← →          change screen
    fingerprint tap                 open the selected flight's details
    fingerprint hold                back to the flight path
    Up / Down buttons               zoom in / out (5 / 10 / 25 / 60 / 100 / 250 nm)
    Home button                     back to the flight path

Frames go to the system window manager over the mediated app-window protocol
("LPFW"); the app never touches DRM or input devices. The bottom 25 px of the
panel belong to the daemon and are never drawn on.

The default chart comes from radar_tiles (cached land/water masks with a crisp
coastline); optional imagery styles are dithered. The camera eases between
targets so switching flights glides instead of jumping.

    python3 panel_app.py                        # run it, no arguments needed
    python3 panel_app.py --preview out.png --view path
    python3 panel_app.py --probe-input          # log gestures/buttons
"""

from __future__ import annotations

import argparse
from motion_filter import OneEuro, MotionTiming
import asyncio
from dataclasses import replace
import math
import os
import socket
import struct
import sys
import time

from dbus_fast import BusType, Message, MessageType
from dbus_fast.aio import MessageBus

import radar_data as data
import radar_tiles as tiles
import radar_ui as ui
from monitor_sink import MonitorLink

# ── display protocol ────────────────────────────────────────────────────────

SERVICE = "ai.pamir.Lapis1"
WM_PATH = "/ai/pamir/Lapis1/AppWindowManager"
WM_IFACE = "ai.pamir.Lapis1.AppWindowManager"
BTN_PATH = "/ai/pamir/Lapis1/Button"
FP_PATH = "/ai/pamir/Lapis1/Fingerprint"
IMU_PATH = "/ai/pamir/Lapis1/Imu"
IMU_IFACE = "ai.pamir.Lapis1.Imu"

W, H, STRIDE = 400, 240, 50
FRAME_BYTES = STRIDE * H
HEADER_BYTES = 56
KIND_VISIBILITY, KIND_FRAME_REQUEST, KIND_CLOSING = 2, 3, 6

RANGES = (5.0, 10.0, 25.0, 60.0, 100.0, 250.0)
VIEWS = ("path", "map", "list", "detail", "model", "stats")
MAP_VIEWS = ("path", "map")
KEY_UP, KEY_DOWN, KEY_HOME = 103, 108, 102

MINI_W, MINI_H = 168, 92
WIPE_SECONDS = 0.42
CAM_TAU = 0.11                     # camera easing time constant (seconds)
LOCATION_REFRESH_SECONDS = 30 * 60
TILT_DWELL_SECONDS = 0.30


class TiltLens:
    """Turn accelerometer tilt into stable, deliberate two-axis map input."""

    DEAD_ZONE = 0.12               # g: ignore normal handling/table vibration
    RELEASE_ZONE = 0.07            # hysteresis prevents edge chatter
    FULL_TILT = 0.52               # g: reaches maximum pan here
    HOLD_SECONDS = 0.30
    RESPONSE = .32

    def __init__(self):
        self.pending_since = None
        self.active = False
        self.east = self.north = 0.0

    @classmethod
    def _axis(cls, value):
        magnitude = abs(value)
        if magnitude <= cls.DEAD_ZONE:
            return 0.0
        scaled = min(1.0, (magnitude - cls.DEAD_ZONE)
                     / (cls.FULL_TILT - cls.DEAD_ZONE))
        return math.copysign(scaled, value)

    def update(self, accel_x, accel_y, now):
        magnitude = math.hypot(accel_x, accel_y)
        if magnitude < self.RELEASE_ZONE:
            self.pending_since = None
            self.active = False
            self.east = self.north = 0.0
            return self.east, self.north, self.active
        if magnitude < self.DEAD_ZONE and not self.active:
            self.pending_since = None
            return self.east, self.north, self.active
        if not self.active:
            if self.pending_since is None:
                self.pending_since = now
                return self.east, self.north, self.active
            if now - self.pending_since < self.HOLD_SECONDS:
                return self.east, self.north, self.active
            self.active = True

        target_east = self._axis(accel_x)
        # On the physical unit, tipping the top edge forward produces positive
        # screen-Y acceleration. Treat that as cursor-up (north), matching the
        # user's view rather than the accelerometer's Cartesian convention.
        target_north = self._axis(accel_y)
        # Low-pass the hand motion; camera easing then removes the last step.
        self.east += (target_east-self.east)*self.RESPONSE
        self.north += (target_north-self.north)*self.RESPONSE
        return self.east, self.north, self.active


class ModelTiltLens(TiltLens):
    """Continuous, time-based filtering without TRAFFIC's activation gate."""
    DEAD_ZONE = .012
    # Raw flat-table detection must tolerate the unit's ~0.022 g static
    # screen-Y bias. This does not change filtered hand-tilt sensitivity.
    RELEASE_ZONE = .027
    LEVEL_EXIT = .032
    FULL_TILT = .20
    def __init__(self):
        super().__init__()
        self.last_sample = None
        # Rate integration already smooths the displayed angle. Use a faster
        # speed filter than the old direct-angle control needed, especially on
        # direction changes; keep the continuous integrator and limits intact.
        self.axis_filters = tuple(OneEuro(min_cutoff=3.0,beta=10.0,
                                         derivative_cutoff=2.0) for _ in range(2))

    @classmethod
    def _axis(cls, value):
        x = super()._axis(value)
        # Short soft knee at neutral, then nearly linear response: smoothstep
        # across the entire travel was suppressing deliberate small tilts.
        magnitude = abs(x)
        return math.copysign(1.04*magnitude*magnitude/(magnitude+.04),x)

    def update(self, accel_x, accel_y, now):
        self.last_sample = now
        self.east = self.axis_filters[0].update(self._axis(accel_x),now)
        self.north = self.axis_filters[1].update(self._axis(accel_y),now)
        self.active = max(abs(self.east),abs(self.north)) > 1e-5
        return self.east, self.north, self.active


def parse_mount_matrix(value):
    """Parse the IIO mount matrix used to rotate sensor axes into screen axes."""
    try:
        rows = [[float(cell.strip()) for cell in row.split(",")]
                for row in str(value).split(";")]
        if len(rows) == 3 and all(len(row) == 3 for row in rows):
            return rows
    except (TypeError, ValueError):
        pass
    return [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]


def mounted_accel(accel, matrix):
    """Raw acceleration transformed to display-right/down/out coordinates."""
    return tuple(sum(matrix[row][col] * float(accel[col]) for col in range(3))
                 for row in range(3))


def make_frame(header: bytes, payload: bytes, seq: int) -> bytes:
    wid = struct.unpack_from("<I", header, 12)[0]
    wgen = struct.unpack_from("<I", header, 16)[0]
    vgen = struct.unpack_from("<I", header, 20)[0]
    vtok = struct.unpack_from("<Q", header, 32)[0]
    out = bytearray(HEADER_BYTES + FRAME_BYTES)
    out[0:4] = b"LPFW"
    struct.pack_into("<HHHH", out, 4, 1, 1, HEADER_BYTES, 1)
    struct.pack_into("<I", out, 12, wid)
    struct.pack_into("<I", out, 16, wgen)
    struct.pack_into("<I", out, 20, vgen)
    struct.pack_into("<Q", out, 24, seq)
    struct.pack_into("<Q", out, 32, vtok)
    struct.pack_into("<QII", out, 40, 0, FRAME_BYTES, 0)
    out[HEADER_BYTES:] = payload
    return bytes(out)


async def create_window(title: str, icon: str):
    client, server = socket.socketpair(
        socket.AF_UNIX, socket.SOCK_SEQPACKET | socket.SOCK_NONBLOCK | socket.SOCK_CLOEXEC)
    client.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 16 * 1024)
    bus = None
    try:
        bus = await MessageBus(bus_type=BusType.SYSTEM, negotiate_unix_fd=True).connect()
        reply = await bus.call(Message(
            destination=SERVICE, path=WM_PATH, interface=WM_IFACE,
            member="CreateWindow", signature="ssh",
            body=[title, icon, 0], unix_fds=[server.fileno()]))
        if reply.message_type == MessageType.ERROR:
            detail = reply.body[0] if reply.body else reply.error_name
            raise RuntimeError(f"CreateWindow failed: {reply.error_name}: {detail}")
        return bus, client, reply.body[0]
    except Exception:
        client.close()
        if bus is not None:
            try:
                bus.disconnect()
            except Exception:                                      # noqa: BLE001
                pass
        raise
    finally:
        server.close()


# ── camera ──────────────────────────────────────────────────────────────────

def unwrap_lon(lon: float, ref: float) -> float:
    """Shift `lon` into the 360-degree window centred on `ref` (antimeridian)."""
    return lon + 360.0 * round((ref - lon) / 360.0)


class Camera:
    """Eased camera. Targets change instantly; the view glides to them."""

    def __init__(self, lat, lon, zoom):
        self.lat, self.lon, self.zoom = lat, lon, zoom
        self.t_lat, self.t_lon, self.t_zoom = lat, lon, zoom

    def target(self, lat, lon, zoom):
        self.t_lat, self.t_lon, self.t_zoom = lat, lon, zoom
        # keep the eased longitude in the same wrap window as the target
        self.lon = unwrap_lon(self.lon, lon)

    def jump(self, lat, lon, zoom):
        self.lat = self.t_lat = lat
        self.lon = self.t_lon = lon
        self.zoom = self.t_zoom = zoom

    @property
    def settled(self) -> bool:
        return (abs(self.lat - self.t_lat) < 1e-4
                and abs(self.lon - self.t_lon) < 1e-4
                and abs(self.zoom - self.t_zoom) < 1e-3)

    def tick(self, dt: float):
        if self.settled:
            return False
        k = 1.0 - math.exp(-min(0.25, dt) / CAM_TAU)
        self.lat += (self.t_lat - self.lat) * k
        self.lon += (self.t_lon - self.lon) * k
        self.zoom += (self.t_zoom - self.zoom) * k
        if self.settled:
            self.jump(self.t_lat, self.t_lon, self.t_zoom)
        return True


def fit_points(points, w: float, h: float, pad: float = 1.25):
    """Camera that frames a set of (lat, lon) points."""
    lat0 = points[0][0]
    lon0 = points[0][1]
    lats = [p[0] for p in points]
    lons = [unwrap_lon(p[1], lon0) for p in points]
    c_lat = (min(lats) + max(lats)) / 2.0
    c_lon = (min(lons) + max(lons)) / 2.0
    lat_span_nm = (max(lats) - min(lats)) * 60.0
    lon_span_nm = (max(lons) - min(lons)) * 60.0 * max(0.05, math.cos(math.radians(c_lat)))
    span = max(lat_span_nm, lon_span_nm) * pad
    zoom = tiles.zoom_for_span(max(span, 1.0), min(w, h), c_lat)
    return c_lat, ((c_lon + 180.0) % 360.0) - 180.0, zoom, c_lon


# ── input ───────────────────────────────────────────────────────────────────

class Input:
    """Hardware gestures/buttons -> app actions, with debouncing."""

    def __init__(self, queue: asyncio.Queue, log=False):
        self.queue = queue
        self.log = log
        self._last: dict = {}

    def _emit(self, action: str, debounce=0.12):
        now = time.monotonic()
        if now - self._last.get(action, -9) < debounce:
            return
        self._last[action] = now
        if self.log:
            print(f"  input → {action}", flush=True)
        self.queue.put_nowait(action)

    def handle_gesture(self, gesture: str, source: str):
        if self.log:
            print(f"  gesture: {gesture} ({source})", flush=True)
        # This method is called only for NavigationGesture signals from the
        # fingerprint DBus interface, so do not discard a valid swipe merely
        # because firmware changed the auxiliary source label/capitalization.
        name = str(gesture).strip().lower().replace("_", "").replace("-", "")
        {"up": lambda: self._emit("prev"),
         "down": lambda: self._emit("next"),
         "left": lambda: self._emit("view_left", 0.22),
         "right": lambda: self._emit("view_right", 0.22),
         "press": lambda: self._emit("open", 0.3),
         "tap": lambda: self._emit("open", 0.3),
         }.get(name, lambda: None)()

    def handle_button(self, member: str, body):
        if self.log:
            print(f"  button: {member} {body}", flush=True)
        if member == "Combo":
            codes = body[0] if body else []
            if KEY_UP in codes and KEY_DOWN in codes:
                self._emit("range", 0.6)
            return
        if member == "LongPress":
            # Measured on this device with an evdev/DBus listener: both buttons
            # emit LongPress, ~0.5 s after Pressed — not 2 s. Codes are
            # inverted relative to the labels: physical Down is Linux KEY_UP
            # (103) and physical Up is KEY_DOWN (108).
            #   Down (103) + hold -> NEAR ME
            #   Up   (108) + hold -> hide
            # The pairing is not arbitrary: each action undoes the zoom its own
            # preceding Pressed caused (near_me <- zoom_in, hide_app <-
            # zoom_out), which is what keeps a hold from changing the range.
            codes = body[0] if body else None
            code = codes[0] if isinstance(codes, (list, tuple)) and codes else codes
            if code == KEY_UP:
                self._emit("near_me", 0.6)
            elif code == KEY_DOWN:
                self._emit("hide_app", 0.6)
            return
        if member != "Pressed":
            return
        code = body[0] if body else None
        {KEY_UP: lambda: self._emit("zoom_in", 0.15),
         KEY_DOWN: lambda: self._emit("zoom_out", 0.15),
         KEY_HOME: lambda: self._emit("home", 0.3),
         }.get(code, lambda: None)()


async def subscribe_input(bus: MessageBus, inp: Input):
    for path, iface, member in (
        (FP_PATH, "ai.pamir.Lapis1.Fingerprint", "NavigationGesture"),
        (BTN_PATH, "ai.pamir.Lapis1.Button", "Pressed"),
        (BTN_PATH, "ai.pamir.Lapis1.Button", "LongPress"),
        (BTN_PATH, "ai.pamir.Lapis1.Button", "Combo"),
    ):
        try:
            bus._add_match_rule(f"type='signal',sender='{SERVICE}',path='{path}',"
                                f"interface='{iface}',member='{member}'")
        except Exception as exc:                                   # noqa: BLE001
            print(f"  match rule failed: {exc}", file=sys.stderr)

    def handler(msg):
        if msg.message_type != MessageType.SIGNAL:
            return
        if msg.interface == "ai.pamir.Lapis1.Fingerprint" and msg.member == "NavigationGesture":
            gesture, _usec, source = (list(msg.body) + ["", "", ""])[:3]
            inp.handle_gesture(str(gesture), str(source))
        elif msg.interface == "ai.pamir.Lapis1.Button":
            inp.handle_button(msg.member, list(msg.body))
        return False

    bus.add_message_handler(handler)


# ── app ─────────────────────────────────────────────────────────────────────

class App:
    def __init__(self, args):
        self.args = args
        self.home = (37.323, -122.0322)
        self.place = None
        self.range_nm = args.range
        self.zoom_nm = args.range
        self.model_zoom = 1.0
        self.model_card = False
        self.model_angle = 0.0       # fractional atlas frame, 120 frames per turn
        self.model_pitch = 27.0
        self.model_tilt_velocity = 0.0
        self.model_tilt_vertical = 0.0
        self.model_tilt_at = 0.0
        self.model_return_origin = None
        self.model_return_elapsed = 0.0
        self.model_return_duration = 4.0
        self.model_motion_velocity = (0.0, 0.0)
        self.model_level = False
        self.model_timing = MotionTiming()
        self.model_frame_ready = asyncio.Event()
        self.model_frame_result = None
        self.model_sent_pose = None
        self.model_view_generation = 0
        self.contacts: list[data.Contact] = []
        self.filters: dict[str, data.AircraftKalman] = {}
        self.tracks: dict[str, list] = {}
        self.selected_hex: str | None = None
        self.view = "path"
        self.prev_view = "path"
        self.wipe = 0.0
        self.wipe_t = 0.0
        self.wipe_from = None
        self.wipe_dir = 1
        self.wipe_old: bytes | None = None
        self.wipe_new: bytes | None = None
        self.route: data.Route | None = None
        self.airframe: data.Airframe | None = None
        self.photo = None
        self.error: str | None = None
        self.last_ok = 0.0
        self.next_fetch = 0.0
        self.rate_limit_delay = data.RATE_LIMIT_COOLDOWN
        self.enrich_key = None
        self.status = "starting"
        self.hint = ""
        self.hint_until = 0.0
        from watchlist import Watchlist
        self.watchlist = Watchlist()
        from watch_delivery import load
        load(self.watchlist)
        self.watch_notice = ''
        self.watch_until = 0.0
        from traffic_stats import TrafficStats
        self.traffic_stats = TrafficStats(data.STATE_DIR/'traffic-stats.sqlite3')
        self.stats_summary = {}
        self.stats_error = None
        try:
            self.stats_summary = self.traffic_stats.summary()
        except Exception as exc:
            self.stats_error = str(exc)
        self.alert_hex = None
        self.alert_until = 0.0
        self.seen_alert: dict[str, tuple[str | None, float]] = {}
        self.changed = True
        self.queue: asyncio.Queue = asyncio.Queue()
        self.input = Input(self.queue, log=args.probe_input)
        self.visible = True
        self.window_enabled = True
        self._down_zoom_restore = None
        self._opened_at = 0.0
        self.tilt_pan = (0.0, 0.0)       # cursor right/up offset in pixels
        self.tilt_velocity = (0.0, 0.0)  # normalized joystick velocity
        self.tilt_follow = False         # sticky after first deliberate tilt
        self.tilt_active = False
        self.tilt_anchor = None
        self.tilt_hover_hex = None
        self.tilt_hover_since = 0.0
        self.tilt_locked_hex = None
        self.tilt_magnet_blocked_until = 0.0
        self.last_render = 0.0
        self.frame_interval = 1.0 / max(1.0, args.fps)
        self._payload: bytes | None = None
        # Mirroring to an external monitor (TYPEC#1) is best-effort: the link
        # drops frames rather than ever delaying the panel.
        self.monitor = MonitorLink(getattr(args, "monitor", None))
        self.log = args.probe_input

        state_root = data.STATE_DIR / "tiles"
        # Slight lift over the base curve: at panel scale the untouched tone reads
        # as texture rather than geography. Still well below the ink weight.
        self.map = tiles.MapView(state_root, args.style, (W, H), brighten=1.35,
                                 network_allowed=lambda: self.visible and self.window_enabled)
        # The inset is small and looked at closely, so it gets its own lift and a
        # slightly sparser land fill: at 168x92 the full-screen dot density crowds the
        # track and the position ring, which are the whole point of the inset.
        self.mini = tiles.MapView(state_root, args.style, (MINI_W, MINI_H),
                                  brighten=1.8, dot_step=4,
                                  network_allowed=lambda: self.visible and self.window_enabled)
        self.camera = Camera(self.home[0], self.home[1], 8.0)
        self.mini_zoom = 9.5
        self.airports = data.known_airports()
        self._cam_key = None
        self._mini_key = None

    # -- derived -----------------------------------------------------------

    def view_contacts(self):
        """Contacts navigable in this view; LIST honors its chosen radius."""
        if self.view == "list":
            contacts = [c for c in self.contacts if c.dst <= self.range_nm]
            previous = getattr(self, '_list_order', [])
            rank = {hexid: i for i, hexid in enumerate(previous)}
            contacts.sort(key=lambda c: (rank.get(c.hex, len(rank)), c.dst))
            self._list_order = [c.hex for c in contacts]
            return contacts
        self._list_order = []
        return self.contacts

    @property
    def selected(self) -> int:
        contacts = self.view_contacts()
        if not contacts:
            return 0
        if self.selected_hex:
            for i, c in enumerate(contacts):
                if c.hex == self.selected_hex:
                    return i
        return 0

    @property
    def sel(self) -> data.Contact | None:
        contacts = self.view_contacts()
        return contacts[self.selected] if contacts else None

    def hint_for(self, msg, seconds=2.5):
        self.hint = msg
        self.hint_until = time.monotonic() + seconds

    # -- lifecycle ---------------------------------------------------------

    async def start(self):
        lat, lon, place = await asyncio.get_running_loop().run_in_executor(
            None, lambda: data.locate(allow_network=False))
        self.home = (lat, lon)
        self.place = place
        self.status = f"located: {place}" if place else "located"
        self.camera.jump(lat, lon, self.map_zoom())

        # Show the last good sweep immediately while the first live request is
        # in flight. Preserve its recorded age rather than pretending it is new.
        cached, age = data.load_last_scan()
        if cached:
            self._apply(cached, live=False)
            self.last_ok = time.time() - age
            self.status = "cached traffic"
            # A restart should not immediately add another request to a feed
            # that may already be rate-limiting this device's public IP.
            self.next_fetch = time.monotonic() + data.MIN_FETCH_INTERVAL
        self.sync_camera(jump=True)
        self.changed = True

    def update_location(self, lat, lon, place):
        """Install a fresh receiver fix and discard traffic from the old area."""
        moved_nm = data.haversine_nm(self.home[0], self.home[1], lat, lon)
        self.home = (lat, lon)
        self.place = place
        self.status = f"located: {place}" if place else "location updated"
        if moved_nm >= 2.0:
            self.contacts = []
            self.filters.clear()
            self.tracks.clear()
            self.selected_hex = None
            self.route = self.airframe = self.photo = None
            self.enrich_key = None
            self.next_fetch = 0.0
            self.tilt_follow = False
            self.tilt_anchor = None
        self._cam_key = None
        self.sync_camera(jump=moved_nm >= 2.0)
        self.changed = True

    async def location_loop(self):
        """Refresh approximate public-IP location now and every 30 minutes."""
        if self.args.lat is not None and self.args.lon is not None:
            return
        while True:
            if not self.visible or not self.window_enabled:
                await asyncio.sleep(0.5)
                continue
            try:
                lat, lon, place = await asyncio.get_running_loop().run_in_executor(
                    None, lambda: data.locate(True))
                self.update_location(lat, lon, place)
            except Exception as exc:                              # noqa: BLE001
                if self.log:
                    print(f"location refresh failed: {exc}", file=sys.stderr, flush=True)
            await asyncio.sleep(LOCATION_REFRESH_SECONDS)

    def map_zoom(self) -> float:
        """Zoom whose visible map height represents the range diameter."""
        map_h = 92 if self.view == 'path' else ui.BAR_TOP - ui.HEADER_H
        return tiles.zoom_for_span(self.zoom_nm * 2.0, map_h, self.home[0])

    def fetch_range(self) -> float:
        """Keep enough feed coverage to follow a plane while closely zoomed."""
        self.watchlist.reload()
        watch_range = max((float(r['radius_nm'])+3 for r in self.watchlist.config.get('rules',[])),default=0) if self.watchlist.config.get('enabled') else 0
        return max(60.0, self.range_nm, watch_range)

    async def fetch_loop(self):
        while True:
            if time.monotonic() >= self.next_fetch:
                self.watchlist.reload()
                if not self.visible or not self.window_enabled:
                    self.traffic_stats.pause()
                    await asyncio.sleep(0.5)
                    continue
                self.status = "loading traffic"
                try:
                    found = await asyncio.get_running_loop().run_in_executor(
                        None, data.fetch_contacts, self.home[0], self.home[1],
                        self.fetch_range())
                    self._apply(found)
                    if self.visible:
                        try:
                            def update_stats():
                                self.traffic_stats.record(found,self.home)
                                return self.traffic_stats.summary()
                            self.stats_summary = await asyncio.get_running_loop().run_in_executor(None,update_stats)
                            self.stats_error = None
                        except Exception as exc:
                            self.stats_error = str(exc)
                            self.traffic_stats.pause()
                    else:
                        self.traffic_stats.pause()
                    self.error = None
                    self.status = ""
                    self.rate_limit_delay = data.RATE_LIMIT_COOLDOWN
                    self.next_fetch = time.monotonic() + data.MIN_FETCH_INTERVAL
                except Exception as exc:                            # noqa: BLE001
                    code = getattr(exc, "code", None)
                    self.error = f"HTTP {code}" if code else type(exc).__name__
                    if code == 429:
                        self.next_fetch = time.monotonic() + self.rate_limit_delay
                        self.rate_limit_delay = min(self.rate_limit_delay * 2, 10 * 60.0)
                    else:
                        self.next_fetch = time.monotonic() + data.ERROR_BACKOFF
                self.changed = True
                data.ROUTES.flush()
                data.AIRFRAMES.flush()
            await asyncio.sleep(0.25)

    def _apply(self, found: list[data.Contact], live: bool = True):
        # Keep every view airborne-only, including startup data written by an
        # older version that still cached ground traffic.
        found = [c for c in found if not c.gnd]
        now = time.monotonic()
        for c in found:
            measured_at = now - max(0.0, c.seen_pos or 0.0)
            filt = self.filters.get(c.hex)
            if filt is None:
                self.filters[c.hex] = data.AircraftKalman(
                    self.home[0], self.home[1], c, measured_at)
            else:
                filt.update(c, measured_at)
        live_hexes = {c.hex for c in found}
        self.filters = {hexid: filt for hexid, filt in self.filters.items()
                        if hexid in live_hexes}
        prev = {c.hex: c for c in self.contacts}
        for c in found:
            old = prev.get(c.hex)
            # A cached Contact already carries its persisted trail. Prefer it on
            # startup; otherwise merge the in-memory trail from the previous
            # sweep. This prevents restart from collapsing every trail to one
            # point and then overwriting the good disk copy.
            track = (list(c.track) if c.track else
                     old.track if old and old.track else
                     list(self.tracks.get(c.hex, [])))
            if not track or abs(track[-1][0] - c.lat) > 0.0003 or abs(track[-1][1] - c.lon) > 0.0003:
                track = (track + [(c.lat, c.lon)])[-90:]
            c.track = track
            self.tracks[c.hex] = track
        for hexid in list(self.tracks):
            if hexid not in live_hexes:
                self.tracks.pop(hexid, None)

        self.contacts = found
        if live and self.visible and self.window_enabled:
            notices = self.watchlist.evaluate(found, self.home, time.time())
            if self.watchlist.config.get('lapis_notifications'):
                try:
                    from watch_delivery import commit
                    commit(self.watchlist, notices)
                except OSError as exc:
                    print(f'Watch notification queue unavailable: {exc}',file=sys.stderr,flush=True)
            if notices:
                extra = f' (+{len(notices)-1})' if len(notices)>1 else ''
                self.watch_notice = notices[0]+extra
                self.watch_until = time.monotonic()+8
                self.changed = True
        if live:
            self.last_ok = time.time()
            data.save_scan(found)       # overwrite the raw sweep with attached tracks
        if found:
            if self.selected_hex not in live_hexes:
                self.selected_hex = found[0].hex
            if live:
                now = time.monotonic()
                for c in found:
                    prior_sqk, prior_at = self.seen_alert.get(c.hex, (None, -999.0))
                    if c.emerg and (c.squawk != prior_sqk or now - prior_at > 300):
                        self.seen_alert[c.hex] = (c.squawk, now)
                        self.alert_hex = c.hex
                        self.alert_until = now + 12.0
                        self.hint_for(f"EMERGENCY {c.squawk or ''} {c.label}", 8.0)
                        break
        else:
            self.selected_hex = None
        self.sync_camera()

    async def enrich_loop(self):
        """Route/airframe for the selection, plus the detail mini-map raster."""
        while True:
            if not self.visible or not self.window_enabled:
                await asyncio.sleep(0.5)
                continue
            sel = self.sel
            key = (sel.cs, sel.hex) if sel else None
            if key and key != self.enrich_key:
                self.enrich_key = key
                # Never show the previous aircraft's route or photo under the
                # newly-selected callsign while the replacement is loading.
                self.route = self.airframe = self.photo = None
                self.status = "loading flight details"
                self.changed = True
                self.sync_camera()
                cs, hexid = key
                loop = asyncio.get_running_loop()
                route, frame = await asyncio.gather(
                    loop.run_in_executor(None, data.get_route, cs),
                    loop.run_in_executor(None, data.get_airframe, hexid))
                if self.enrich_key == key and self.visible and self.window_enabled:
                    self.route = route
                    self.airframe = frame
                    self.photo = None
                    if frame and frame.photo and self.visible and self.window_enabled:
                        photo = await loop.run_in_executor(None, data.load_photo, frame.photo)
                        if self.enrich_key != key or not self.visible or not self.window_enabled:
                            continue
                        self.photo = photo
                    self.airports = data.known_airports()
                    self.status = ""
                    self.sync_camera()
                    self.changed = True
            elif not key:
                self.route = self.airframe = self.photo = None
                self.enrich_key = None
            await asyncio.sleep(0.2)

    async def map_loop(self):
        """Compose map canvases on a worker thread, off the frame loop."""
        loop = asyncio.get_running_loop()
        while True:
            if self.visible and self.window_enabled and self.view in MAP_VIEWS:
                await loop.run_in_executor(None, self.map.work)
                await loop.run_in_executor(None, self.mini.work)
            await asyncio.sleep(0.12)

    # -- camera targets ----------------------------------------------------

    def camera_targets(self):
        """(big_map_target, mini_map_target) for the current view.

        Each is a (lat, lon, zoom) tuple or None when that map is not shown.
        """
        sel = self.sel
        if self.view == "map":
            # Wide TRAFFIC views describe the area around the receiver.  At
            # close range, however, this is a follow view: keep the selected
            # aircraft under the camera instead of zooming into an unrelated
            # patch around home.
            if self.tilt_active and self.tilt_anchor:
                center = self.tilt_anchor
            else:
                center = ((sel.lat, sel.lon) if sel and
                          (self.zoom_nm <= 25.0 or self.tilt_follow) else self.home)
            return (center[0], center[1], self.map_zoom()), None
        if sel is None:
            return (self.home[0], self.home[1], self.map_zoom()), None

        route = self.route if _credible(self.route, sel) else None
        if self.view == "path":
            # Close PATH presets are an absolute aircraft-centred scope. Do not
            # derive them from the full route: a long route otherwise remains
            # surprisingly wide even at the nominal 5 NM maximum zoom.
            if self.zoom_nm <= 25.0:
                return (sel.lat, sel.lon, self.map_zoom()), None
            # PATH starts by fitting the complete route/track, then honors the
            # same range presets as MAP. The 60 nm preset is neutral; smaller
            # ranges zoom in and larger ranges zoom out around that fit.
            zoom_delta = math.log2(60.0 / self.zoom_nm)
            if route:
                pts = route.path_points(48) + [(sel.lat, sel.lon)]
                lat, lon, zoom, _lon_u = fit_points(
                    pts, W - 32, 72, pad=1.32)
                return (lat, lon, max(1.0, min(17.0, zoom + zoom_delta))), None
            if len(sel.track) > 2:
                lat, lon, zoom, _lon_u = fit_points(
                    sel.track, W - 32, 72, pad=1.4)
                return (lat, lon, max(1.0, min(17.0, zoom + zoom_delta))), None
            return (sel.lat, sel.lon,
                    max(1.0, min(17.0, 8.0 + zoom_delta))), None
        if self.view in ("detail", "model"):
            return None, None
        return None, None

    def sync_camera(self, jump=False):
        """Apply the target for the current view/selection/range."""
        big, mini = self.camera_targets()
        if big:
            key = tuple(round(v, 4) for v in big)
            if jump or key != self._cam_key:
                (self.camera.jump if jump else self.camera.target)(*big)
                self._cam_key = key
                self.map.request(*big)
        if mini:
            key = tuple(round(v, 4) for v in mini)
            if key != self._mini_key:
                self._mini_key = key
                self.mini_zoom = mini[2]
                self.mini.request(*mini)
        else:
            self._mini_key = None

    def set_tilt_pan(self, east, north, active):
        """Set TRAFFIC cursor velocity; accumulated pan is advanced per frame."""
        was_active = self.tilt_active
        if active and not was_active:
            self.tilt_follow = True
            # Freeze the chart where it is while the cursor moves over it.
            self.tilt_anchor = (self.camera.lat, self.camera.lon)
            self.tilt_locked_hex = None
            self.tilt_magnet_blocked_until = 0.0
            self.tilt_pan = (0.0, 0.0)
        self.tilt_active = active
        self.tilt_velocity = (east, north) if active else (0.0, 0.0)
        if not active:
            self.tilt_anchor = None
            self.tilt_hover_hex = None
            self.tilt_hover_since = 0.0
            self.tilt_locked_hex = None
            self.tilt_magnet_blocked_until = 0.0
            self.tilt_pan = (0.0, 0.0)
        if self.view == "map":
            self._cam_key = None
            self.sync_camera()
            self.changed = True

    def advance_tilt_pan(self, dt):
        """Compatibility hook; tilt now navigates contacts rather than a cursor."""

    def set_model_tilt(self, east, active, now=None, north=0.0, accel=None):
        now = time.monotonic() if now is None else now
        if accel is not None:
            # Detect rest before the filtered tilt finishes decaying. Otherwise
            # tracking pulls the model home quickly BEFORE slow return starts.
            magnitude = max(abs(accel[0]), abs(accel[1]))
            self.model_level = magnitude < (ModelTiltLens.LEVEL_EXIT
                if self.model_level else ModelTiltLens.RELEASE_ZONE)
            if self.model_level:
                east, north, active = 0.0, 0.0, False
        # Both tilt axes command rotation speed; zoom is button-controlled.
        self.model_tilt_velocity = max(-1.0, min(1.0, east)) if active else 0.0
        self.model_tilt_vertical = max(-1.0, min(1.0, north)) if active else 0.0
        self.model_tilt_at = now
        if abs(self.model_tilt_velocity)>.01 or abs(self.model_tilt_vertical)>.01:
            self.model_return_origin = None

    def advance_model_rotation(self, dt, now=None):
        now = time.monotonic() if now is None else now
        if (self.view != "model" or not self.visible or not self.window_enabled
                or now-self.model_tilt_at > .3):
            self.model_tilt_velocity = 0.0
            self.model_tilt_vertical = 0.0
            self.model_return_origin = None
            self.model_motion_velocity = (0.0, 0.0)
            return
        old = (self.model_angle, self.model_pitch, self.model_zoom)
        elapsed = max(0.0, min(dt,.1))
        if abs(self.model_tilt_velocity)<=.01 and abs(self.model_tilt_vertical)<=.01:
            if self.model_return_origin is None:
                self.model_return_origin = (self.model_angle,
                    (-self.model_angle+60)%120-60, self.model_pitch, self.model_zoom)
                self.model_return_elapsed = 0.0
                # Smootherstep peaks at 1.875 times its average speed.
                angle,delta,pitch,zoom = self.model_return_origin
                self.model_return_duration = max(4.0,1.875*max(abs(delta)*3,abs(27-pitch))/25)
            self.model_return_elapsed = min(self.model_return_duration,self.model_return_elapsed+elapsed)
            t = self.model_return_elapsed/self.model_return_duration
            # Smootherstep: zero velocity and acceleration at both endpoints.
            ease = t*t*t*(t*(6*t-15)+10)
            angle,delta,pitch,zoom = self.model_return_origin
            target_angle = (angle+delta*ease+60)%120-60
            target_pitch = pitch+(27.0-pitch)*ease
            self.model_zoom = zoom+(1.0-zoom)*ease
        else:
            # Restore the original continuous 36 degrees/second rate control.
            # Integrating on every animation tick bridges sensor sample gaps.
            angle = (self.model_angle+60)%120-60
            self.model_angle = self._bounded_model_step(
                angle,self.model_tilt_velocity*12,elapsed,-25/3,25/3,2)%120
            self.model_pitch = self._bounded_model_step(
                self.model_pitch,self.model_tilt_vertical*36,elapsed,12,42,4)
            self.model_motion_velocity = (0.0,0.0)
            if (self.model_angle,self.model_pitch,self.model_zoom) != old:
                self.changed = True
            return
        # The spring is used ONLY for the automatic home trajectory.
        angle = (self.model_angle+60)%120-60
        target_angle = angle+(target_angle-angle+60)%120-60
        positions = []
        velocities = []
        for position, target, velocity in zip(
                (angle,self.model_pitch), (target_angle,target_pitch),
                self.model_motion_velocity):
            offset = position-target
            omega = 9.0
            impulse = velocity+omega*offset
            decay = math.exp(-omega*elapsed)
            position = target+(offset+impulse*elapsed)*decay
            velocity = (velocity-omega*impulse*elapsed)*decay
            if abs(position-target)<1e-7 and abs(velocity)<1e-6:
                position,velocity = target,0.0
            positions.append(position)
            velocities.append(velocity)
        self.model_angle,self.model_pitch = positions[0]%120,positions[1]
        self.model_motion_velocity = tuple(velocities)
        if (self.model_angle, self.model_pitch, self.model_zoom) != old:
            self.changed = True

    @staticmethod
    def _bounded_model_step(position, speed, elapsed, low, high, soft_zone):
        """Integrate constant speed, easing only toward the approached limit.

        Inside the soft zone, speed scales with remaining distance. Its exact
        exponential solution is independent of tick frequency and cannot
        overshoot. Reversing direction immediately leaves the previous edge.
        """
        position = max(low,min(high,position))
        if speed == 0 or elapsed <= 0:
            return position
        direction = 1 if speed > 0 else -1
        boundary = high if direction > 0 else low
        distance = abs(boundary-position)
        travel = abs(speed)*elapsed
        straight = min(travel,max(0,distance-soft_zone))
        distance -= straight
        travel -= straight
        if travel > 0:
            distance *= math.exp(-travel/soft_zone)
        if distance < 1e-7:
            distance = 0.0
        return boundary-direction*distance

    def _tilt_contact_position(self, c, now):
        filt = self.filters.get(c.hex)
        return filt.position(now) if filt is not None else (c.lat, c.lon)

    def update_tilt_target(self, now=None):
        """Dwell-select the nearest aircraft in the direction of device tilt."""
        if not self.tilt_active or self.view != "map":
            return
        now = time.monotonic() if now is None else now
        # One selection per deliberate tilt. Leveling clears this latch.
        if self.tilt_locked_hex:
            return
        east, north = self.tilt_velocity
        magnitude = math.hypot(east, north)
        if magnitude < 0.05:
            return
        east, north = east / magnitude, north / magnitude
        world_x, world_y = tiles.world_px_f(
            self.camera.lat, self.camera.lon, self.camera.zoom)
        origin = self.sel
        if origin is None:
            return
        o_lat, o_lon = self._tilt_contact_position(origin, now)
        o_lon += 360.0 * round((self.camera.lon - o_lon) / 360.0)
        ox, oy = tiles.world_px_f(o_lat, o_lon, self.camera.zoom)
        best = None
        for c in self.contacts:
            if c.hex == origin.hex:
                continue
            lat, lon = self._tilt_contact_position(c, now)
            lon = lon + 360.0 * round((self.camera.lon - lon) / 360.0)
            px, py = tiles.world_px_f(lat, lon, self.camera.zoom)
            dx, up = px - ox, -(py - oy)
            forward = dx * east + up * north
            if forward <= 3.0:
                continue
            sideways = abs(dx * north - up * east)
            # A broad forward cone feels natural while still rejecting planes
            # that are mainly in a different direction.
            if sideways > max(35.0, forward * 1.25):
                continue
            score = forward + sideways * 1.6
            if best is None or score < best[0]:
                best = (score, c)
        hover = best[1] if best else None
        hover_hex = hover.hex if hover else None
        if hover_hex != self.tilt_hover_hex:
            self.tilt_hover_hex = hover_hex
            self.tilt_hover_since = now
            self.changed = True
            return
        if (hover and hover.hex != self.tilt_locked_hex
                and now - self.tilt_hover_since >= TILT_DWELL_SECONDS):
            self.tilt_locked_hex = hover.hex
            if hover.hex != self.selected_hex:
                self.selected_hex = hover.hex
                self.enrich_key = None
                self.route = self.airframe = self.photo = None
                self.hint_for(hover.label)
            self.changed = True

    # -- actions -----------------------------------------------------------

    def move(self, delta: int, page=False):
        contacts = self.view_contacts()
        if not contacts:
            return
        step = 5 if page else 1
        i = self.selected + delta * step
        self.selected_hex = contacts[max(0, min(i, len(contacts) - 1))].hex
        self.enrich_key = None
        self.route = self.airframe = self.photo = None
        self.sync_camera()
        if self.view in ("map", "path"):
            self.hint_for(contacts[self.selected].label)
        self.changed = True

    def set_view(self, view: str, wipe=True, direction=1):
        if view == self.view:
            return
        if wipe:
            # The last panel payload is the frame the user actually saw. Use
            # it for the outgoing side instead of synchronously recomposing a
            # map/photo on the input path. Re-render only if state changed
            # after that frame was produced or no frame has been presented.
            old_frame = (self._payload if self._payload is not None and not self.changed
                         else ui.render(self.snapshot()))
            self.prev_view, self.wipe_from, self.wipe_t = self.view, self.view, 0.0
            self.wipe = 0.0001
            self.wipe_dir = 1 if direction >= 0 else -1
            self.wipe_old = old_frame
            self.wipe_new = None
        else:
            self.wipe, self.wipe_from, self.wipe_old, self.wipe_new = 0.0, None, None, None
        if view != self.view:
            self._list_order = []
        self.view = view
        self.model_view_generation += 1
        self.model_sent_pose = None
        self.set_model_tilt(0.0, False)
        self.set_tilt_pan(0.0, 0.0, False)
        self._cam_key = None
        self.sync_camera()
        self.changed = True

    def cycle_range(self):
        i = min(range(len(RANGES)), key=lambda n: abs(RANGES[n] - self.range_nm))
        self.range_nm = RANGES[(i + 1) % len(RANGES)]
        self._range_changed()

    def adjust_range(self, step: int):
        """LIST changes feed range; map screens change camera zoom only."""
        if self.view == "model":
            levels = (.75, 1.0, 1.25, 1.5, 2.0)
            if step < 0:
                self.model_zoom = next((z for z in levels if z>self.model_zoom+1e-6),levels[-1])
            elif step > 0:
                self.model_zoom = next((z for z in reversed(levels) if z<self.model_zoom-1e-6),levels[0])
            self.model_return_origin = None
            self.hint_for(f"MODEL {self.model_zoom:g}X", 2.0)
            self.changed = True
            return
        if self.view == "detail":
            self.hint_for("ZOOM AVAILABLE ON PATH / TRAFFIC", 2.0)
            return
        attr = "range_nm" if self.view == "list" else "zoom_nm"
        value = getattr(self, attr)
        i = min(range(len(RANGES)), key=lambda n: abs(RANGES[n] - value))
        new_i = max(0, min(i + step, len(RANGES) - 1))
        if new_i == i:
            edge = "maximum" if step < 0 else "minimum"
            noun = "range" if self.view == "list" else "zoom"
            self.hint_for(f"{edge} {noun} · {value:.0f} nm", 2.0)
            self.changed = True
            return
        setattr(self, attr, RANGES[new_i])
        self._range_changed(feed=(attr == "range_nm"))

    def _range_changed(self, feed=True):
        # Reframe immediately, but let the existing fetch schedule stand.
        # Zoom controls must never bypass a normal interval or 429 cooldown.
        self._cam_key = None
        self.sync_camera()
        value = self.range_nm if feed else self.zoom_nm
        noun = "range" if feed else "zoom"
        self.hint_for(f"{noun} {value:.0f} nm", 3.0)
        self.changed = True

    def apply(self, action: str):
        # The physical Up/Down buttons are Flight Radar's launcher when its
        # window is hidden. Consume that first press as "open"; once visible,
        # the same buttons resume their normal zoom behavior.
        if not self.window_enabled and action in ("zoom_in", "zoom_out"):
            self.window_enabled = True
            # Reopening requests a new window; wait for its visibility signal
            # before resuming any network worker.
            self.visible = False
            self._opened_at = time.monotonic()
            self.changed = True
            return
        if action == "hide_app":
            # A hold always starts with a press, so the gesture that hides the
            # window is also the one that reopens it. When hidden, the press
            # above has just done the reopening and this tail must not undo it —
            # otherwise holding Up could never bring the app back, because every
            # hold would open it and immediately re-hide it.
            if time.monotonic() - self._opened_at < 2.0:
                self._opened_at = 0.0
                self._down_zoom_restore = None
                return
            self.set_model_tilt(0.0, False)
            # A hardware hold emits Pressed before LongPress. Undo the zoom-out
            # caused by that initial Down event so hiding never changes range.
            if self._down_zoom_restore:
                at, previous_range, previous_zoom, previous_model_zoom = self._down_zoom_restore
                if time.monotonic() - at < 2.0:
                    self.range_nm = previous_range
                    self.zoom_nm = previous_zoom
                    self.model_zoom = previous_model_zoom
            self._down_zoom_restore = None
            self.window_enabled = False
            self.visible = False
            # An in-flight enrichment may complete after hiding. Force a fresh
            # cache/network decision when this window is shown again.
            self.enrich_key = None
            # Take the monitor down with the window. Without this the sink holds
            # the last frame, which looks live while showing stale positions.
            self.monitor.publish(bytes(FRAME_BYTES))
            self.changed = True
        elif action == "near_me":
            if not self.visible or not self.window_enabled:
                return
            # Physical Down / key 103 first emits zoom_in before LongPress.
            restore = getattr(self, '_near_me_zoom_restore', None)
            if restore:
                at, previous_range, previous_zoom, previous_model_zoom = restore
                if time.monotonic() - at < 2.0:
                    self.range_nm = previous_range
                    self.zoom_nm = previous_zoom
                    self.model_zoom = previous_model_zoom
            self._near_me_zoom_restore = None
            from near_me import choose, describe
            age = time.time()-self.last_ok if self.last_ok else float('inf')
            contact = choose(self.contacts, self.home, self.range_nm, age)
            if contact is None:
                self.hint_for('NEAR ME: NO FRESH AIRCRAFT', 5)
                self.changed = True
                return
            self.selected_hex = contact.hex
            self.tilt_follow = True
            self.tilt_active = False
            self.tilt_anchor = None
            self.zoom_nm = 10.0
            self.set_view('map', direction=1)
            self.sync_camera()
            self.hint_for('NEAR ME '+describe(contact,self.home), 7)
            self.changed = True
        elif action == "range":
            self.cycle_range()
        elif action == "zoom_in":
            previous = (self.range_nm, self.zoom_nm, self.model_zoom)
            self.adjust_range(-1)
            self._near_me_zoom_restore = (time.monotonic(), *previous)
        elif action == "zoom_out":
            previous = (self.range_nm, self.zoom_nm, self.model_zoom)
            self.adjust_range(1)
            self._down_zoom_restore = (time.monotonic(), *previous)
        elif action in ("prev", "next"):
            self.move(-1 if action == "prev" else 1)
        elif action == "open":
            if self.view == "model":
                self.model_card = not self.model_card
                self.model_view_generation += 1
                self.changed = True
            elif self.view != "detail":
                self.set_view("detail", direction=1)
        elif action in ("back", "home"):
            self.set_view("path", direction=-1)
        elif action in ("view_left", "view_right"):
            i = VIEWS.index(self.view) if self.view in VIEWS else 0
            step = 1 if action == "view_right" else -1
            j = max(0, min(len(VIEWS) - 1, i + step))
            if j != i:
                self.set_view(VIEWS[j], direction=step)

    def pump(self):
        while not self.queue.empty():
            self.apply(self.queue.get_nowait())

    # -- animation ---------------------------------------------------------

    def tick(self, dt: float):
        self.advance_tilt_pan(dt)
        self.advance_model_rotation(dt)
        # Keep a frozen incoming map aligned with its camera during the slide;
        # resume the usual camera easing afterwards instead of jumping at the end.
        if self.wipe <= 0:
            self.camera.tick(dt)
        self.update_tilt_target()
        if self.wipe > 0:
            self.wipe_t = min(1.0, self.wipe_t + dt / WIPE_SECONDS)
            # Smoothstep caps the peak slide speed at 1.5x its average;
            # the old cubic ease-in-out peaked at 3x and jumped ~130 px
            # between adjacent panel requests near the midpoint.
            t = self.wipe_t
            self.wipe = t * t * (3 - 2 * t)
            if self.wipe_t >= 1.0:
                self.wipe, self.wipe_from, self.wipe_old, self.wipe_new = 0.0, None, None, None
                self.changed = True
        if self.hint and time.monotonic() > self.hint_until:
            self.hint = ""
            self.changed = True

    # -- rendering ---------------------------------------------------------

    def snapshot(self) -> ui.UI:
        sel = self.sel
        age = time.time() - self.last_ok if self.last_ok else 999.0
        # ADS-B positions arrive in discrete sweeps. Per-aircraft Kalman filters
        # smooth those measurements and advance their velocity estimates between
        # sweeps. Freeze after 25 seconds rather than allowing unbounded drift.
        display_contacts = []
        now = time.monotonic()
        # MODEL needs type/label, not predicted positions for the entire feed.
        # Keep an emergency contact as well so its overlay remains available.
        source_contacts = self.view_contacts() if self.view == "list" else self.contacts
        if self.view == "model":
            source_contacts = [c for c in self.contacts
                               if c is sel or c.hex == self.alert_hex]
        for c in source_contacts:
            filt = self.filters.get(c.hex) if self.view != "model" else None
            if filt is not None:
                lat, lon = filt.position(now)
                display_contacts.append(replace(
                    c, lat=lat, lon=lon,
                    dst=data.haversine_nm(self.home[0], self.home[1], lat, lon)))
            else:
                display_contacts.append(c)
        if self.view == "list":
            display_contacts = [c for c in display_contacts
                                if c.dst <= self.range_nm]
        display_selected = next(
            (i for i, c in enumerate(display_contacts) if c.hex == self.selected_hex), 0)
        alert = None
        if self.alert_hex and time.monotonic() < self.alert_until:
            alert = next((c for c in display_contacts if c.hex == self.alert_hex), None)
        tilt_hover = next((c for c in display_contacts
                           if c.hex == self.tilt_hover_hex), None)

        big = self.camera
        base = None
        if self.view in MAP_VIEWS:
            base = self.map.window(big.lat, big.lon, big.zoom)
            self.map.request(big.lat, big.lon, big.zoom)

        mini_img = None

        status = self.status
        if not self.map.ready and self.view in MAP_VIEWS:
            status = "loading chart"

        return ui.UI(
            view=self.view,
            contacts=display_contacts,
            selected=display_selected,
            range_nm=self.range_nm,
            zoom_nm=self.zoom_nm,
            center=self.home,
            place=self.place,
            route=self.route,
            airframe=self.airframe,
            photo=self.photo,
            base=base,
            mini=mini_img if self.photo is None else None,
            mini_zoom=self.mini_zoom,
            airports=self.airports,
            zoom=big.zoom,
            map_center=(big.lat, ((big.lon + 180.0) % 360.0) - 180.0),
            attribution=self.map.attribution,
            pulse=(time.monotonic() * 0.7) % 1.0,
            model_frame=self.model_angle % 120,
            model_pitch=self.model_pitch,
            model_zoom=self.model_zoom,
            model_card=self.model_card,
            status=status,
            error=self.error,
            age=age,
            alert=alert,
            traffic_camera_mode=('HOLD' if self.tilt_active and self.tilt_anchor
                                 else 'FOLLOW' if sel and (self.zoom_nm <= 25 or self.tilt_follow)
                                 else 'HOME'),
            tilt_active=self.tilt_active and self.view == "map",
            tilt_cursor=self.tilt_pan,
            tilt_hover=tilt_hover,
            tilt_hover_progress=(min(1.0, max(0.0, time.monotonic()
                                 - self.tilt_hover_since) / TILT_DWELL_SECONDS)
                                 if tilt_hover else 0.0),
            alert_flash=bool(alert and int(time.monotonic() * 3) % 2 == 0),
            wipe=self.wipe,
            wipe_from=self.wipe_from,
            wipe_dir=self.wipe_dir,
            wipe_old=self.wipe_old,
            wipe_new=self.wipe_new,
            stats=self.stats_summary,
            stats_error=self.stats_error,
            watch_notice=(self.watch_notice if time.monotonic()<self.watch_until else ''),
            hint=self.hint,
            place_label=(self.place or "").upper()[:20],
            scroll=self.scroll(display_selected, len(display_contacts)),
        )

    def model_frame_key(self):
        # Zoom moves continuously during return. Rejecting a completed frame
        # for every intervening zoom tick would starve the display worker.
        return (self.model_view_generation, self.selected_hex,
                self.watch_notice if time.monotonic()<self.watch_until else '',
                self.sel.actype if self.sel else None,
                self.airframe.icao_type if self.airframe else None)

    async def model_render_loop(self):
        """One render in flight; latest completed result replaces its predecessor.

        Native rasterization releases the GIL via ctypes.CDLL. The worker only
        sees a snapshot, never live App state; state publication stays here on
        the event loop. Frames are not queued behind slow work.
        """
        while True:
            if self.view != "model" or not self.visible or not self.window_enabled:
                self.model_frame_result = None
                self.model_frame_ready.clear()
                await asyncio.sleep(.02)
                continue
            started = time.monotonic()
            key = self.model_frame_key()
            self.advance_model_rotation(0,now=started)
            snapshot = self.snapshot()
            snapshot.contacts = [replace(c) for c in snapshot.contacts]
            if snapshot.airframe is not None:
                snapshot.airframe = replace(snapshot.airframe)
            self.model_timing.duration("snapshot",time.monotonic()-started)
            try:
                payload = await asyncio.to_thread(ui.render,snapshot)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                print(f"MODEL render failed: {exc}",file=sys.stderr,flush=True)
                await asyncio.sleep(.1)
                continue
            self.model_timing.duration("render",time.monotonic()-started)
            if (self.view == "model" and self.visible and self.window_enabled
                    and self.model_frame_key() == key):
                pose = (35+((snapshot.model_frame+60)%120-60)*3,snapshot.model_pitch)
                self.model_frame_result = (key,payload,started,pose)
                self.model_frame_ready.set()
            # Keep up with the panel's ~28 ms request cadence rather than
            # matching it so closely that phase drift forces repeated frames.
            # Still only one render in flight, never an accumulating queue.
            await asyncio.sleep(max(.001,.020-(time.monotonic()-started)))

    async def panel_frame(self):
        if self.view != "model" or self.wipe > 0:
            return self.frame()
        while True:
            if not self.visible or not self.window_enabled:
                return self._payload or bytes(FRAME_BYTES)
            result = self.model_frame_result
            if result is not None and result[0] == self.model_frame_key():
                self._payload = result[1]
                self.monitor.publish(self._payload)
                self.model_sent_pose = result[3]
                self.model_timing.duration("pose_age",time.monotonic()-result[2])
                return self._payload
            # First frame / changed aircraft: wait for the worker, not a
            # synchronous fallback that would block sensor polling again.
            self.model_frame_ready.clear()
            try:
                await asyncio.wait_for(self.model_frame_ready.wait(),.1)
            except asyncio.TimeoutError:
                # Keep the protocol/input loop alive even if a worker fails.
                # Never present a stale aircraft as the newly selected one.
                return bytes(FRAME_BYTES)

    def frame(self) -> bytes:
        now = time.monotonic()
        animated = (not self.camera.settled or self.wipe > 0
                    or (self.alert_hex and time.monotonic() < self.alert_until)
                    or self.view in MAP_VIEWS)
        timed = bool(self.error or (self.last_ok and now - self.last_render >= 1.0))
        moving = animated or timed
        # The panel already paces requests (~29 ms). Do not impose a second,
        # slightly slower deadline on the wipe or an actively moving camera:
        # it would systematically repeat alternate frames. Keep the cap for
        # idle maps and timed/status animation to avoid needless redraws.
        request_paced = self.wipe > 0 or (self.view in MAP_VIEWS and
                         (not self.camera.settled or self.tilt_active))
        if (self._payload is None or self.changed or request_paced
                or (moving and now - self.last_render >= self.frame_interval)):
            snapshot = self.snapshot()
            if self.wipe > 0 and self.wipe_new is None:
                # Freeze the incoming page once, just as the outgoing page is
                # frozen. Repeated map/stat/model renders inside a short slide
                # can exceed the panel's request interval and skip positions.
                snapshot.wipe = 0.0
                self.wipe_new = ui.render(snapshot)
                snapshot.wipe = self.wipe
                snapshot.wipe_new = self.wipe_new
            self._payload = ui.render(snapshot)
            self.monitor.publish(self._payload)
            self.last_render = now
            self.changed = False
        return self._payload

    def scroll(self, selected=None, count=None) -> int:
        rows = ui.LIST_ROWS
        sel = self.selected if selected is None else selected
        total = len(self.view_contacts()) if count is None else count
        return max(0, min(max(0, sel - rows // 2), max(0, total - rows)))


def _credible(rt, c) -> bool:
    if not rt:
        return False
    off = rt.off_track_nm(c.lat, c.lon)
    return off is None or off <= 250.0


async def _wait_socket(sock, *, writable=False):
    """Wake on LPFW socket readiness instead of polling at 4/10 ms intervals."""
    loop = asyncio.get_running_loop()
    ready = loop.create_future()
    fd = sock.fileno()
    if writable:
        loop.add_writer(fd, ready.set_result, None)
    else:
        loop.add_reader(fd, ready.set_result, None)
    try:
        await ready
    finally:
        if writable:
            loop.remove_writer(fd)
        else:
            loop.remove_reader(fd)


async def _wait_frame_or_input(app: App, sock):
    """Wake for a panel request or a queued control, whichever comes first."""
    frame = asyncio.create_task(_wait_socket(sock))
    control = asyncio.create_task(app.queue.get())
    try:
        done, pending = await asyncio.wait((frame, control),
                                           return_when=asyncio.FIRST_COMPLETED)
        if control in done:
            app.apply(control.result())
    finally:
        for task in (frame, control):
            if not task.done():
                task.cancel()
        await asyncio.gather(frame, control, return_exceptions=True)


async def serve(app: App, sock):
    seq = 1
    last = time.monotonic()
    while True:
        now = time.monotonic()
        app.tick(now - last)
        last = now
        app.pump()
        if not app.window_enabled:
            return
        try:
            packet = sock.recv(HEADER_BYTES + FRAME_BYTES)
        except BlockingIOError:
            await _wait_frame_or_input(app, sock)
            continue
        if not packet:
            return
        if len(packet) < HEADER_BYTES or packet[:4] != b"LPFW":
            raise RuntimeError("invalid display protocol packet")
        kind = struct.unpack_from("<H", packet, 6)[0]
        if kind == KIND_VISIBILITY:
            app.visible = bool(struct.unpack_from("<H", packet, 10)[0] & 1)
            if not app.visible:
                # A suspended enrichment must be retried when shown again.
                app.enrich_key = None
        elif kind == KIND_FRAME_REQUEST:
            frame_started = time.monotonic()
            if app.view == "model":
                app.model_timing.interval("frame_request",frame_started)
                app.model_timing.duration("sample_age",frame_started-app.model_tilt_at)
            outgoing = make_frame(packet, await app.panel_frame(), seq)
            if app.view == "model":
                app.model_timing.duration("reply_prepare",time.monotonic()-frame_started)
                app.model_timing.report(time.monotonic())
            while True:
                try:
                    sock.send(outgoing)
                    break
                except BlockingIOError:
                    await _wait_socket(sock, writable=True)
            seq += 1
        elif kind == KIND_CLOSING:
            return


def imu_claim_interval(app):
    # ClaimSensor takes milliseconds, NOT Hz. The driver's slow one-shot
    # readout improves substantially at the supported 416 Hz ODR selected by
    # a 2 ms claim. Keep that higher-power mode confined to visible MODEL.
    return 2 if app.view == "model" and app.visible and app.window_enabled else 50


async def claim_imu(bus, interval_ms):
    reply = await bus.call(Message(
        destination=SERVICE,path=IMU_PATH,interface=IMU_IFACE,
        member="ClaimSensor",signature="u",body=[interval_ms]))
    if reply.message_type == MessageType.ERROR:
        raise RuntimeError(reply.body[0] if reply.body else reply.error_name)
    return int(reply.body[0])


async def imu_loop(app: App):
    """Share the mounted IMU between TRAFFIC selection and MODEL rotation."""
    lens = TiltLens()
    last_view = None
    while True:
        bus = None
        token = None
        try:
            bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
            claim_interval = imu_claim_interval(app)
            token = await claim_imu(bus,claim_interval)
            last_raw_accel = None
            reply = await bus.call(Message(
                destination=SERVICE, path=IMU_PATH,
                interface="org.freedesktop.DBus.Properties",
                member="Get", signature="ss", body=[IMU_IFACE, "MountMatrix"]))
            if reply.message_type == MessageType.ERROR:
                raise RuntimeError(reply.body[0] if reply.body else reply.error_name)
            matrix_value = reply.body[0]
            mount_matrix = parse_mount_matrix(
                matrix_value.value if hasattr(matrix_value, "value") else matrix_value)
            while True:
                requested = imu_claim_interval(app)
                if requested != claim_interval:
                    # Acquire first to keep a valid claim throughout the handoff.
                    previous_token = token
                    token = await claim_imu(bus,requested)
                    claim_interval = requested
                    reply = await bus.call(Message(
                        destination=SERVICE,path=IMU_PATH,interface=IMU_IFACE,
                        member="ReleaseSensor",signature="t",body=[previous_token]))
                    if reply.message_type == MessageType.ERROR:
                        raise RuntimeError(reply.body[0] if reply.body else reply.error_name)
                    last_raw_accel = None
                    app.model_timing.last.pop("sensor_fresh",None)
                    print(f"IMU claim interval: {claim_interval} ms",file=sys.stderr,flush=True)
                if app.view != last_view:
                    lens = ModelTiltLens() if app.view == "model" else TiltLens()
                    app.set_model_tilt(0.0, False)
                    app.set_tilt_pan(0.0, 0.0, False)
                    last_view = app.view
                if not app.visible or not app.window_enabled or app.view not in ("map", "model"):
                    lens = ModelTiltLens() if app.view == "model" else TiltLens()
                    app.set_tilt_pan(0.0, 0.0, False)
                    app.set_model_tilt(0.0, False)
                    await asyncio.sleep(0.15)
                    continue
                sample_view = app.view
                sample_started = time.monotonic()
                reply = await bus.call(Message(
                    destination=SERVICE, path=IMU_PATH,
                    interface="org.freedesktop.DBus.Properties",
                    member="Get", signature="ss", body=[IMU_IFACE, "Accel"]))
                if reply.message_type == MessageType.ERROR:
                    raise RuntimeError(reply.body[0] if reply.body else reply.error_name)
                value = reply.body[0]
                accel = value.value if hasattr(value, "value") else value
                if app.view != sample_view:
                    continue
                screen_accel = mounted_accel(accel, mount_matrix)
                east, north, active = lens.update(
                    screen_accel[0], screen_accel[1],
                    time.monotonic())
                if sample_view == "model":
                    app.model_timing.interval("sensor",time.monotonic())
                    raw_tuple = tuple(accel)
                    if raw_tuple != last_raw_accel:
                        app.model_timing.interval("sensor_fresh",time.monotonic(),max_gap=3)
                        last_raw_accel = raw_tuple
                    app.set_model_tilt(east, active, north=north, accel=screen_accel)
                    app.model_timing.movement(
                        time.monotonic(),screen_accel,(east,north),
                        (app.model_tilt_velocity,app.model_tilt_vertical),
                        (35+((app.model_angle+60)%120-60)*3,app.model_pitch),
                        app.model_sent_pose,
                        "level" if app.model_level else
                        "return" if app.model_return_origin is not None else "tilt")
                else:
                    app.set_tilt_pan(east, north, active)
                # Include DBus processing in the 20 ms sampling budget.
                await asyncio.sleep(max(0,.02-(time.monotonic()-sample_started))
                                    if sample_view == "model" else .05)
        except asyncio.CancelledError:
            raise
        except Exception as exc:                                   # noqa: BLE001
            print(f"IMU unavailable, retrying: {exc}", file=sys.stderr, flush=True)
            await asyncio.sleep(2.0)
        finally:
            lens = TiltLens()
            last_view = None
            app.set_model_tilt(0.0, False)
            app.set_tilt_pan(0.0, 0.0, False)
            if bus is not None and token is not None:
                try:
                    await bus.call(Message(
                        destination=SERVICE, path=IMU_PATH, interface=IMU_IFACE,
                        member="ReleaseSensor", signature="t", body=[token]))
                except Exception:                                  # noqa: BLE001
                    pass
            if bus is not None:
                try:
                    bus.disconnect()
                except Exception:                                  # noqa: BLE001
                    pass


# ── entry points ────────────────────────────────────────────────────────────

async def run(args):
    app = App(args)
    await app.start()

    if args.preview:
        return await render_preview(app, args)

    from knob_input import knob_loop
    # The workers start before CreateWindow returns. Treat that interval as
    # hidden until the window manager confirms actual presentation.
    app.visible = False
    tasks = [asyncio.create_task(coro) for coro in
             (app.fetch_loop(), app.enrich_loop(), app.map_loop(),
              app.location_loop(), imu_loop(app), app.model_render_loop(),
              knob_loop(app))]
    for task in tasks:
        task.add_done_callback(lambda t: print(
            f"background task failed: {t.exception()}", file=sys.stderr, flush=True)
            if not t.cancelled() and t.exception() else None)

    delay = 1.0
    while True:
        try:
            bus, sock, obj = await create_window("Flight App", args.icon)
        except Exception as exc:                                   # noqa: BLE001
            print(f"window unavailable, retrying in {delay:.0f}s: {exc}",
                  file=sys.stderr, flush=True)
            await asyncio.sleep(delay)
            delay = min(delay * 2, 30)
            continue
        delay = 1.0
        # CreateWindow presents a new window. The daemon need not send a
        # visibility event before requesting its first frame; a later hide
        # event still suspends every network worker.
        app.visible = True
        print(f"panel window {obj} open", flush=True)
        try:
            await subscribe_input(bus, app.input)
        except Exception as exc:                                   # noqa: BLE001
            print(f"input subscription failed: {exc}", file=sys.stderr, flush=True)
        try:
            await serve(app, sock)
            if app.window_enabled:
                print("window closed; re-opening", flush=True)
            else:
                print("panel hidden; tap Up or Down to reopen", flush=True)
        except Exception as exc:                                   # noqa: BLE001
            print(f"window error: {exc}", file=sys.stderr, flush=True)
        finally:
            app.visible = False
            sock.close()
        # Keep this bus subscribed while the window is hidden.  That lets the
        # same on-device hold gesture bring the app back without a shell.
        while not app.window_enabled:
            app.pump()
            await asyncio.sleep(0.03)
        try:
            bus.disconnect()
        except Exception:                                          # noqa: BLE001
            pass
        app.changed = True
        await asyncio.sleep(1.0)


def _fetch_once(app):
    app._apply(data.fetch_contacts(app.home[0], app.home[1], app.fetch_range()))
    app.error = None
    app.last_ok = time.time()


async def render_preview(app: "App", args) -> int:
    """Render one screen to a PNG without touching the panel."""
    from PIL import Image
    loop = asyncio.get_running_loop()

    if not args.offline:
        try:
            await loop.run_in_executor(None, _fetch_once, app)
        except Exception as exc:                                   # noqa: BLE001
            app.error = str(exc)
            print(f"  (live fetch failed: {exc})", file=sys.stderr)
    if not app.contacts:
        cached, age = data.load_last_scan()
        if cached:
            app._apply(cached, live=False)
            app.last_ok = time.time() - age
            app.error = None
            print(f"  (using cached sweep, {age:.0f}s old)", file=sys.stderr)

    app.view = args.view
    app._cam_key = None
    if args.select and app.contacts:
        # Match a callsign, a label, an ICAO hex or a registration: previews are
        # much easier to drive when the aircraft isn't identified by callsign
        # alone (many contacts transmit none).
        want = args.select.strip().lower()
        for c in app.contacts:
            keys = (c.label.lower(), (c.cs or "").lower(), c.hex,
                    (c.reg or "").lower())
            if want in keys:
                app.selected_hex = c.hex
                break
        else:
            print(f"  (no contact matches --select {args.select!r}; "
                  f"using the default selection)", file=sys.stderr)
    sel = app.sel
    if sel:
        if args.offline:
            app.route = data.get_route(sel.cs, allow_network=False)
            app.airframe = data.get_airframe(sel.hex, allow_network=False)
        else:
            app.route = await loop.run_in_executor(None, data.get_route, sel.cs)
            app.airframe = await loop.run_in_executor(None, data.get_airframe, sel.hex)
        if app.airframe and app.airframe.photo:
            app.photo = await loop.run_in_executor(None, data.load_photo, app.airframe.photo)
    app.hint = ""

    # settle the camera, then compose the map the way the live app would
    app.sync_camera()
    for _ in range(40):
        app.camera.tick(1 / 30)
        if app.camera.settled:
            break
    big, mini = app.camera_targets()
    if big:
        app.camera.jump(*big)
        app.map.request(*big)
        await loop.run_in_executor(None, app.map.work)
    if mini:
        app.mini_zoom = mini[2]
        app.mini.request(*mini)
        await loop.run_in_executor(None, app.mini.work)

    state = app.snapshot()
    data.ROUTES.flush(force=True)
    data.AIRFRAMES.flush(force=True)
    Image.frombytes("1", (W, H), ui.render(state)).convert("L").save(args.preview)
    print(f"wrote {args.preview}  view={args.view}  contacts={len(app.contacts)}"
          f"  sel={sel.label if sel else '-'}"
          f"  route={'yes' if app.route else 'no'}"
          f"  photo={'yes' if app.photo else 'no'}"
          f"  map={'ready' if app.map.ready else 'blank'}"
          f"  tiles={app.map.store.stats}")
    return 0


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Flight App (panel app)")
    p.add_argument("--lat", type=float, default=None)
    p.add_argument("--lon", type=float, default=None)
    p.add_argument("--range", type=float, default=60.0)
    p.add_argument("--fps", type=float, default=28.0,
                   help="idle/timed animation cap (default 28; moving views follow panel requests)")
    p.add_argument("--style", choices=sorted(tiles.SERVICES), default="dark",
                   help="map style (dark cartography is the default; sat is noisier at 1-bit)")
    p.add_argument("--refresh-location", action="store_true")
    p.add_argument("--icon", default="info")
    p.add_argument("--monitor", metavar="SOCK", default=None,
                   help="also show every frame on the TYPEC#1 monitor, via the "
                        "monitor_sink socket at this path "
                        "(env FLIGHTRADAR_MONITOR)")
    p.add_argument("--preview", metavar="PNG")
    p.add_argument("--view", choices=VIEWS, default="path")
    p.add_argument("--select", default=None,
                   help="with --preview: pick the contact matching this callsign/reg/hex")
    p.add_argument("--offline", action="store_true",
                   help="with --preview: caches only, no network")
    p.add_argument("--probe-input", action="store_true")
    args = p.parse_args(argv)
    args.range = max(5.0, min(250.0, args.range))
    if args.lat is not None and args.lon is not None:
        data.save_state(lat=args.lat, lon=args.lon, place="manual")
    return args


def main():
    args = parse_args()
    try:
        return asyncio.run(run(args)) or 0
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
