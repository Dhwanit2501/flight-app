"""Small orthographic aircraft renderer; no GPU or runtime model downloads.

A320 geometry is GPL-2.0: see assets/aircraft/idg-a320/PROVENANCE.md.
Additional GPL models have source/license notes in assets/aircraft/fg-*/.
Fallback meshes below are schematic aircraft, not exact manufacturer models.
"""
import json
import math
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageChops
from aircraft_models import BLENDER_KINDS

ASSET = Path(__file__).parent / "assets/aircraft/idg-a320/mesh.json"


def model_for(code):
    code = (code or "").upper().strip()
    if code == "A320":
        return "a320", "A320  3D"
    if code in {"A318", "A319", "A321", "A20N", "A21N", "A19N"}:
        return "a320", f"{code} / A320 REF"
    if code == "B738":
        return "b738", "737-800  3D"
    if code in {"B736", "B737", "B739"}:
        return "b738", f"{code} / B738 REF"
    if code == "B38M":
        return "b38m", "737 MAX 8  3D"
    if code in {"B37M", "B39M", "B3XM"}:
        return "b38m", f"{code} / MAX8 REF"
    if code in {"E175", "E75L", "E75S"}:
        return "e175", "E175  3D"
    if code == "E170":
        return "e175", "E170 / E175 REF"
    if code == "B789":
        return "b789", "787-9  3D"
    if code in {"B788", "B78X"}:
        return "b789", f"{code} / B789 REF"
    if code == "B744":
        return "b744", "747-400  3D"
    if code in {"B741", "B742", "B743", "B748", "B74S", "B74R"}:
        return "b744", f"{code} / B744 REF"
    if code == "A388":
        return "a388", "A380-800  3D"
    if code == "P28A":
        return "pa28", "PA28-161 REF"
    if code == "R44":
        return "r44", "R44  3D"
    if code == "C550":
        return "c550", "CITATION II  3D"
    if code == "DHC6":
        return "dhc6", "DHC6-300 REF"
    if code == "C172":
        return "c172", "C172P REF"
    if code.startswith(("C1", "C2", "PA", "SR", "DA", "BE")):
        return "pa28", "PA28 REF / APPROX"
    if code.startswith(("R22", "R44", "R66", "EC", "H1", "AS", "B06", "S76")):
        return "r44", "R44 REF / APPROX"
    if code.startswith(("AT", "DH8", "SF34")):
        return "dhc6", "DHC6 REF / APPROX"
    return "c550", "C550 REF / APPROX"


def schematic(kind):
    vertices, faces = [], []

    def polygon(points):
        base = len(vertices)
        vertices.extend(points)
        faces.extend((base, base + i, base + i + 1) for i in range(1, len(points) - 1))

    def solid(points, axis, thickness):
        """Give wings and engine mounts thickness so they survive side views."""
        top = [tuple(v + (thickness / 2 if i == axis else 0) for i, v in enumerate(p)) for p in points]
        bottom = [tuple(v - (thickness / 2 if i == axis else 0) for i, v in enumerate(p)) for p in points]
        polygon(top)
        polygon(bottom[::-1])
        for i in range(len(points)):
            j = (i + 1) % len(points)
            polygon([top[i], top[j], bottom[j], bottom[i]])

    def nacelle(x, y, z):
        # Open intake, rounded lip, barrel and tapered exhaust. These read as
        # engines at panel resolution rather than detached miniature fuselages.
        rings = []
        for dx, r in [(-2.1, .63), (-2.2, .82), (-1.9, .92), (.7, .86), (1.6, .52)]:
            rings.append([(x + dx, y + r * math.cos(i * math.tau / 16),
                           z + r * math.sin(i * math.tau / 16)) for i in range(16)])
        for a, b in zip(rings, rings[1:]):
            for i in range(16):
                j = (i + 1) % 16
                polygon([a[i], a[j], b[j], b[i]])

    def body(length, radius, offset=(0, 0, 0)):
        rings = []
        for x, r in [(-.5, .08), (-.40, .8), (-.28, 1), (.25, 1), (.46, .35), (.5, .03)]:
            rings.append([(x * length + offset[0], radius * r * math.cos(i * math.tau / 10) + offset[1],
                           radius * r * math.sin(i * math.tau / 10) + offset[2]) for i in range(10)])
        for a, b in zip(rings, rings[1:]):
            for i in range(10):
                j = (i + 1) % 10
                polygon([a[i], a[j], b[j], b[i]])

    body(24, 1.45 if kind == "jet" else 1.2)
    if kind == "heli":
        polygon([(-6, 2.4, -12), (-5, 2.4, -12), (3, 2.4, 12), (2, 2.4, 12)])
        polygon([(-12, 2.4, 2), (-12, 2.4, 3), (12, 2.4, -5), (12, 2.4, -6)])
    else:
        for side in (-1, 1):
            sweep = 5 if kind == "jet" else 0
            solid([(-4, 0, side), (sweep, .8, side * 12), (sweep + 2, .8, side * 12), (3, 0, side)], 1, .24)
            solid([(7, .6, side), (10, 1.0, side * 5), (12, 1.0, side * 5), (11, .6, side)], 1, .18)
            if kind in ("jet", "turboprop"):
                nacelle(-1.6, -1.05, side * 5)
                solid([(-2.5, -.45, side * 5), (-.65, .48, side * 5),
                       (2.0, .48, side * 5), (0.0, -.7, side * 5)], 2, .44)
            if kind == "turboprop":
                polygon([(-3.9, -4, side * 5), (-3.9, 2, side * 5), (-3.9, 2, side * 5 + .4), (-3.9, -4, side * 5 + .4)])
        if kind == "prop":
            polygon([(-12.1, -3, -.2), (-12.1, 3, -.2), (-12.1, 3, .2), (-12.1, -3, .2)])
    polygon([(6, 1, 0), (10, 6, 0), (12, 6, 0), (11, 1, 0)])
    return vertices, faces


@lru_cache(maxsize=5)
def mesh(kind):
    if kind == "a320":
        obj = json.loads(ASSET.read_text())
        vertices, faces = obj["vertices"], obj["faces"]
    else:
        vertices, faces = schematic(kind)
    vertices = list(vertices)
    faces = list(faces)
    materials = [None] * len(faces)

    def patch(points, tone=12):
        base = len(vertices)
        vertices.extend(points)
        for i in range(1, len(points) - 1):
            faces.append((base, base + i, base + i + 1))
            materials.append(tone)

    # Surface-attached markings participate in depth ordering with the mesh;
    # windows on the far side are covered by the fuselage and wings.
    if kind == "a320":
        from build_aircraft_mesh import read_ac, ROOT
        skin = [v for face in read_ac(ROOT / "source/fuselage.ac", (0, 0, 0)) for v in face]
        skin = list(set(v for v in skin if abs(v[2]) > .6))
    else:
        skin = None

    def surface(x, y, side):
        if skin is not None:
            nearby = sorted((v for v in skin if v[2] * side > 0),
                            key=lambda v: (v[0]-x)**2 + (v[1]-y)**2)[:4]
            weights = [1 / max(.0001, (v[0]-x)**2 + (v[1]-y)**2) for v in nearby]
            z = sum(v[2]*w for v,w in zip(nearby, weights)) / sum(weights)
        else:
            radius = 1.45 if kind == "jet" else 1.2
            # Match the fallback body's tapered nose and tail.
            profile = [(-12,.08),(-9.6,.8),(-6.72,1),(6,1),(11.04,.35),(12,.03)]
            factor = 1.0
            for (a, ra), (b, rb) in zip(profile, profile[1:]):
                if a <= x <= b:
                    factor = ra + (rb-ra)*(x-a)/(b-a)
                    break
            z = side * math.sqrt(max(.05, (radius*factor)**2-y*y))
        return (x, y, z + side * .07)

    def rectangle(x, y, w, h, side):
        patch([surface(a,b,side) for a,b in ((x,y),(x+w,y),(x+w,y+h),(x,y+h))])

    for side in (-1, 1):
        if kind in ("a320", "jet", "turboprop"):
            start, stop, step = (9.0, 32.0, .82) if kind == "a320" else (-5.7, 5.6, .85)
            x = start
            while x < stop:
                rectangle(x, .5, .33, .40, side)
                x += step
            # Forward/aft doors and over-wing emergency exits, drawn as outlines.
            doors = (7.8, 33.0, 18.4, 19.5) if kind == "a320" else (-7.0, 6.3)
            for x in doors:
                for xx, yy, w, h in ((x,-.65,.07,1.9),(x+.65,-.65,.07,1.9),
                                      (x,-.65,.72,.07),(x,1.18,.72,.07)):
                    rectangle(xx,yy,w,h,side)
        # Cockpit panes with a visible divider.
        nose = 5.4 if kind == "a320" else -9.4
        for i in range(2):
            rectangle(nose+i*.7, .35, .56, .55, side)
        if kind in ("prop", "heli"):
            rectangle(-6.0, .15, 1.2, .7, side)
            rectangle(-4.5, .15, 1.2, .7, side)
        if kind in ("jet", "turboprop"):
            # Recessed dark fan face and bright spinner inside the intake rim.
            for radius, tone, x in ((.61, 12, -3.68), (.15, 230, -3.70)):
                patch([(x, -1.05 + radius*math.cos(i*math.tau/20),
                        side*5 + radius*math.sin(i*math.tau/20)) for i in range(20)], tone)
    center = [(min(p[i] for p in vertices) + max(p[i] for p in vertices)) / 2 for i in range(3)]
    vertices = [tuple(p[i] - center[i] for i in range(3)) for p in vertices]
    radius = max(math.hypot(p[0], p[2]) for p in vertices)
    return vertices, faces, radius, materials


def rasterize(kind, frame, width=168, height=78):
    vertices, faces, radius, materials = mesh(kind)
    angle = math.radians(35 + frame * 3)
    ca, sa = math.cos(angle), math.sin(angle)
    elev = math.radians(27)
    ce, se = math.cos(elev), math.sin(elev)
    scale = min((width - 14) / (2 * radius), (height - 12) / (radius * 1.35))
    rotated = []
    for x, y, z in vertices:
        rx, depth = ca * x + sa * z, -sa * x + ca * z
        rotated.append((rx, ce * y - se * depth, se * y + ce * depth))
    projected = [(width / 2 + x * scale, height / 2 - y * scale) for x, y, z in rotated]
    layer = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(layer)
    # Painter ordering hides the rear surfaces, with directional diffuse light.
    ordered = sorted(zip(faces, materials), key=lambda pair: sum(rotated[i][2] for i in pair[0]))
    for face, material in ordered:
        a, b, c = [rotated[i] for i in face]
        u, v = [b[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)]
        nx, ny, nz = u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]
        norm = math.sqrt(nx*nx + ny*ny + nz*nz)
        if norm < 1e-9:
            continue
        light = abs((-.35*nx + .65*ny + .68*nz) / norm)
        draw.polygon([projected[i] for i in face],
                     fill=material if material is not None else int(125 + min(1, light) * 120))
    # Fixed ordered dithering avoids frame-to-frame diffusion shimmer.
    bayer = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))
    result = Image.new("1", layer.size)
    result.putdata([255 if value > bayer[(i // width) % 4][i % width % 4] * 16 + 7 else 0
                    for i, value in enumerate(layer.tobytes())])
    mask = layer.point(lambda p: 255 if p else 0).convert("1")
    outline = ImageChops.subtract(mask, mask.filter(ImageFilter.MinFilter(3)))
    return ImageChops.lighter(result, outline)


@lru_cache(maxsize=10)
def atlas(kind, width=168, height=78):
    suffix = "" if (width, height) == (168, 78) else f"-{width}x{height}"
    path = ASSET.parent.parent / f"views-{kind}{suffix}.png"
    if not path.exists():
        return None
    with Image.open(path) as source:
        source.load()
        return source.convert("1")


@lru_cache(maxsize=120)
def render(kind, frame, width=168, height=78):
    """Reuse renders of the same 3D camera angles to keep panel updates cheap."""
    frame %= 120
    sheet = atlas(kind, width, height)
    if sheet is not None:
        x, y = (frame % 10) * width, (frame // 10) * height
        return sheet.crop((x, y, x + width, y + height))
    if (width, height) == (400,160):
        return render(kind, frame, 360,144).resize((400,160), Image.Resampling.NEAREST)
    if kind in BLENDER_KINDS and kind != "a320":
        # The Blender atlas is the authoritative mesh for this model.
        # Reuse it at other viewport sizes, preserving its aspect ratio.
        sheet = atlas(kind, 400, 160)
        if sheet is None:
            raise OSError(f"Missing {kind} render atlas")
        x, y = (frame % 10)*400, (frame // 10)*160
        result = Image.new("1", (width, height))
        view = sheet.crop((x, y, x+400, y+160))
        view.thumbnail((width, height), Image.Resampling.NEAREST)
        result.paste(view, ((width-view.width)//2, (height-view.height)//2))
        return result
    return rasterize(kind, frame, width, height)
