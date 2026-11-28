"""Convert pinned IDG A320 AC3D sources into a small GPL-2.0 display mesh.

Run with Python 3. Source geometry and attribution live beside the output.
AC3D axes: X aft, Y up, Z right. FlightGear XML offsets use X aft, Y right, Z up.
"""
import json
import shlex
from pathlib import Path

ROOT = Path(__file__).parent / "assets/aircraft/idg-a320"


def read_ac(path, offset, *, named=False, metadata=False, object_filter=None):
    lines = iter(path.read_text().splitlines())
    faces = []
    materials = []

    def obj(parent, hidden=False):
        loc = parent
        verts = []
        refs = []
        name = ""
        mat = 0
        for line in lines:
            words = line.split()
            if not words:
                continue
            key = words[0]
            if key == "name":
                name = line[5:].strip('"')
            elif key == "loc":
                loc = tuple(a + float(b) for a, b in zip(parent, words[1:]))
            elif key == "rot":
                raise ValueError("Rotation needs explicit conversion")
            elif key == "mat":
                mat = int(words[1])
            elif key == "numvert":
                verts = [tuple(float(v) + o for v, o in zip(next(lines).split(), loc))
                         for _ in range(int(words[1]))]
            elif key == "refs":
                refs = [int(next(lines).split()[0]) for _ in range(int(words[1]))]
                visible = (object_filter(name) if object_filter else "int" not in name.lower())
                if len(refs) >= 3 and visible and not hidden:
                    for j in range(1, len(refs) - 1):
                        triangle = [verts[k] for k in (refs[0], refs[j], refs[j + 1])]
                        if metadata:
                            faces.append((name, triangle, materials[mat]))
                        else:
                            faces.append((name, triangle) if named else triangle)
            elif key == "kids":
                for _ in range(int(words[1])):
                    assert next(lines).startswith("OBJECT")
                    obj(loc, hidden or (object_filter is not None and not object_filter(name)))
                return

    for line in lines:
        if line.startswith("MATERIAL"):
            fields = shlex.split(line)
            rgb = fields.index("rgb")
            materials.append((fields[1], tuple(map(float, fields[rgb+1:rgb+4])),
                              float(fields[fields.index("trans")+1])))
        if line.startswith("OBJECT"):
            obj(offset)
            break
    return faces


def main():
    parts = [("fuselage", (0, 0, 0)), ("wings", (15.280, -1.06019, 0)),
             ("hstab", (34.1512207, 0, 0)), ("vstab", (32.2535728, 0, 0)),
             ("nacelle", (15.280 - 1.6387912, -1.06019 - 1.0170087, -5.755)),
             ("nacelle", (15.280 - 1.6387912, -1.06019 - 1.0170087, 5.755)),
             ("pylon-left", (15.280 - 1.6387912, -1.06019 - 1.0170087, -5.755)),
             ("pylon-right", (15.280 - 1.6387912, -1.06019 - 1.0170087, 5.755))]
    triangles = []
    for name, offset in parts:
        triangles.extend(read_ac(ROOT / "source" / (name + ".ac"), offset))
    # Vertex clustering removes details much smaller than one panel pixel.
    vertices, ids, faces, seen = [], {}, [], set()
    for tri in triangles:
        face = []
        for v in tri:
            v = tuple(round(round(c / .15) * .15, 3) for c in v)
            if v not in ids:
                ids[v] = len(vertices)
                vertices.append(v)
            face.append(ids[v])
        key = tuple(sorted(face))
        if len(set(face)) == 3 and key not in seen:
            faces.append(face)
            seen.add(key)
    (ROOT / "mesh.json").write_text(json.dumps({"vertices": vertices, "faces": faces}, separators=(",", ":")))
    print(f"A320: {len(vertices)} vertices, {len(faces)} triangles")


if __name__ == "__main__":
    main()
