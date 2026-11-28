"""GPL-2.0-or-later. Offline FlightGear DHC-6-300 exterior conversion.
Run: blender -b -t 2 --python model-development/dhc6/build_preview.py
Unmodified source AC3D -> Blender smooth normals -> LPM1, 19 floats/triangle.
No procedural geometry, textures, runtime files, or registration changes.
"""
import sys, math, struct, json, hashlib
from pathlib import Path
from collections import Counter
import bpy
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from read_ac import read_ac

EXCLUDE = {'bluntnose', 'float.fairing', 'SpinnerLRot', 'SpinnerRRot',
           'Lprop.disk', 'Rprop.disk', 'strobe.1', 'strobe.2',
           'LHLNDlight', 'RHLNDlight', 'sphere', 'FrtSki', 'Lski', 'Rski',
           'taxilight.flare'}
def visible(name):
    return name not in EXCLUDE and not any(s in name.lower() for s in ('hotspot', '_interior'))
def tone(name, material):
    n = name.lower()
    if 'glass' in n: return .065
    if n.startswith(('lprop.', 'rprop.')) or 'wheel' in n and 'fairing' not in n: return .08
    if 'exhaust' in n or material[0] in ('flat', 'lit'): return .15
    if 'spinner' in n: return .58
    return .8

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
records = []; counts = Counter(); removed = Counter()
for filename in ('dhc-6.ac', 'wheels.ac'):
    # XML wheels model offset is identity; engines, propellers and windows are
    # native in dhc-6.ac already. Preserve authored static closed-door pose.
    vertices=[]; faces=[]; tones=[]; lookup={}
    for name, tri, material in read_ac(HERE/'source/Models'/filename, (0,0,0), metadata=True, object_filter=lambda n: True):
        if not visible(name):
            removed[name] += 1; continue
        face=[]
        for p in tri:
            # Keep separate object/material normals across glazing and seams.
            p = (p[0], p[2], p[1]); key=(name,material,p)
            if key not in lookup: lookup[key]=len(vertices); vertices.append(p)
            face.append(lookup[key])
        if len(set(face)) < 3: continue
        faces.append(face); tones.append(tone(name,material)); counts[name]+=1
    mesh=bpy.data.meshes.new(filename)
    mesh.from_pydata(vertices,[],faces); mesh.update(); mesh.flip_normals()
    obj=bpy.data.objects.new(filename,mesh); bpy.context.collection.objects.link(obj)
    for poly in mesh.polygons: poly.use_smooth=True
    mesh.update()
    for poly, value in zip(mesh.polygons,tones):
        record=[]
        for i in poly.vertices:
            v=mesh.vertices[i]; record.extend((*v.co,*v.normal))
        record.append(value); records.append(record)
points=[r[k:k+3] for r in records for k in (0,6,12)]
low=[min(p[i] for p in points) for i in range(3)]
high=[max(p[i] for p in points) for i in range(3)]
center=[(a+b)/2 for a,b in zip(low,high)]
radius=height=0
for r in records:
    for k in (0,6,12):
        for i in range(3): r[k+i]-=center[i]
        radius=max(radius,math.hypot(r[k],r[k+1])); height=max(height,abs(r[k+2]))
out=HERE/'interactive-dhc6.mesh'
with out.open('wb') as f:
    f.write(struct.pack('<4sIff',b'LPM1',len(records),radius,height))
    for r in records: f.write(struct.pack('<19f',*r))
report=dict(triangles=len(records),bounds_metres=[low,high],center=center,radius=radius,height=height,
            included_triangles=dict(counts),excluded_triangles=dict(removed),sha256=hashlib.sha256(out.read_bytes()).hexdigest(),blender=bpy.app.version_string)
(HERE/'build-report.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if not k.endswith('triangles')},indent=2))
