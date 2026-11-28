"""Local copy of Flight Radar build_aircraft_mesh.read_ac (2026-09-23).
Only parsing change: search for the trans keyword AFTER the material name,
so DHC6's material literally named 'trans' does not collide with the keyword.
AC3D axes: X aft, Y up, Z lateral. Output conversion is in build_preview.py.
"""
import shlex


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
                              float(fields[fields.index("trans", 2)+1])))
        if line.startswith("OBJECT"):
            obj(offset)
            break
    return faces

