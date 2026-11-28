#!/usr/bin/env python3
"""Per-type MODEL screen review sheet.

Renders the real MODEL screen (the same ui.render path the panel app uses) for
each supported aircraft type, offline and without touching the panel or the
network, then assembles one labelled sheet.

    python3 preview_model_pages.py /tmp/model-pages.png
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import radar_3d
import radar_ui as ui
from radar_data import Airframe, Contact

# One representative contact per supported model. Callsign/airline are
# illustrative; only the type code drives model selection.
CASES = [
    ("A320", "UAL2690", "United Airlines"),
    ("B738", "SWA285", "Southwest Airlines"),
    ("B38M", "SWA1420", "Southwest Airlines"),
    ("E175", "SKW5826", "SkyWest Airlines"),
    ("B789", "AFR084", "Air France"),
    ("C172", "N172SP", "Private owner"),
]

W, H = ui.W, ui.H
SEP = " | "


def font(size, bold=False):
    path = ("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold
            else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf")
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


def fit(draw, text, fnt, max_width):
    """Trim a caption so it cannot spill into the neighbouring column."""
    if draw.textlength(text, font=fnt) <= max_width:
        return text
    while text and draw.textlength(text + "...", font=fnt) > max_width:
        text = text[:-1]
    return text + "..."


def render_model_page(type_code, callsign):
    """Return the MODEL screen frame plus the label the screen reports."""
    contact = Contact(
        "abc123", cs=callsign, actype=type_code, lat=37.63, lon=-122.41,
        dst=5.3, alt=18200, spd=380, trk=45, vs=0,
        reg="N123AB", dir=85, squawk="1200",
    )
    state = ui.UI(
        view="model",
        contacts=[contact],
        selected=0,
        center=(37.63, -122.41),
        map_center=(37.65, -122.34),
        zoom=9.0,
        zoom_nm=25,
        range_nm=25,
        age=4,
        place_label="SAN BRUNO, CA",
        attribution="OSM",
        airframe=Airframe("abc123", model=None, owner=None),
        model_frame=0,
        model_pitch=27.0,
        model_zoom=1.0,
    )
    frame = Image.frombytes("1", (W, H), ui.render(state)).convert("RGB")
    _, label = radar_3d.model_for(type_code)
    return frame, label


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/model-pages.png")
    margin, gap = 18, 26
    caption_h = 54
    cell_w, cell_h = W, H + caption_h
    cols = 2
    rows = (len(CASES) + cols - 1) // cols
    sheet_w = margin * 2 + cols * cell_w + (cols - 1) * gap
    sheet_h = margin * 2 + 82 + rows * cell_h + (rows - 1) * gap

    sheet = Image.new("RGB", (sheet_w, sheet_h), "#12171d")
    d = ImageDraw.Draw(sheet)
    d.rectangle((0, 0, sheet_w, 66), fill="#1b2530")
    d.text((margin, 14), "FLIGHT RADAR - MODEL SCREEN BY AIRCRAFT TYPE",
           font=font(23, True), fill="#f2f6fb")
    d.text((margin, 43),
           "Rendered by the app's own ui.render path, offline - one panel per supported model",
           font=font(14), fill="#9fb4cb")

    for index, (type_code, callsign, operator) in enumerate(CASES):
        frame, label = render_model_page(type_code, callsign)
        col, row = index % cols, index // cols
        x = margin + col * (cell_w + gap)
        y = 82 + margin + row * (cell_h + gap)
        d.rectangle((x - 1, y - 1, x + cell_w + 1, y + H + 1), outline="#3d5a7a")
        sheet.paste(frame, (x, y))
        # Two short lines, each clipped to the panel width so columns never collide.
        head = fit(d, f"{type_code}{SEP}{callsign}", font(15, True), cell_w)
        detail = fit(d, f"{operator}{SEP}panel label: {label.strip()}", font(13), cell_w)
        d.text((x + 2, y + H + 8), head, font=font(15, True), fill="#eaf2fb")
        d.text((x + 2, y + H + 29), detail, font=font(13), fill="#9db7d2")

    sheet.save(out)
    print(f"wrote {out}  ({sheet_w}x{sheet_h})")
    for type_code, callsign, _ in CASES:
        _, label = radar_3d.model_for(type_code)
        print(f"  {type_code:5s} {callsign:8s} -> {label.strip()}")


if __name__ == "__main__":
    main()
