"""GPL-2.0-or-later. Offline Citation II exterior conversion; no runtime writes.
Run Blender -b -t 2 --python build_preview.py. Pinned sources are adjacent.
"""
import sys, math, struct, json, hashlib
from pathlib import Path
import xml.etree.ElementTree as ET
import bpy
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from ac_reader import read_ac
xml=ET.parse(HERE/'source/Models/Citation-II.xml').getroot()
# Exterior, glazing and BOTH engines are already assembled in this root AC.
# XML's additional models are interior, occupants, lights, ground equipment or
# particles, not engine geometry. Do not duplicate or translate the engines.
source=HERE/'source/Models'/xml.findtext('path')
assert source.name=='Citation-II.ac'
# Select standard Citation II variant 0 and the slow (not alpha-blurred) fans.
excluded={'beacon.light','nav.green.light','nav.red.light','nav.white.light','strobe.left.light','strobe.right.light'} # XML-positioned emissive billboards, not airframe
for a in xml.findall('animation'):
 if a.findtext('type')!='select': continue
 c=a.find('condition')
 if c is not None and c.findtext('equals/property')=='sim/model/variant' and c.findtext('equals/value')=='1':
  excluded.update(n.text for n in a.findall('object-name'))
def visible(name):
 n=name.lower()
 return name not in excluded and not any(s in n for s in ('.inside','.corona','.dazzle','.fast','.medium')) and not n.endswith('.on')
def tone(n,mat):
 n=n.lower()
 if n in ('cockpit.glass','cockpit.window','window.glass','door.glass'): return .065
 if 'glass.seal' in n: return .12
 if any(s in n for s in ('fan.','turbine','nozzle')): return .13
 if any(s in n for s in ('boot','heater','tire')): return .16
 if 'intake' in n or mat[0]=='chrome': return .54
 if n.startswith('gear.'): return .48
 return .81
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
# Keep vertices separate across source objects/materials to retain real seams.
groups={}
for name,tri,mat in read_ac(source,(0,0,0),metadata=True,object_filter=visible):
 groups.setdefault((name,mat),[]).append(tri)
records=[]; inventory={}
for (name,mat),triangles in groups.items():
 verts=[]; faces=[]; lookup={}
 for tri in triangles:
  face=[]
  for p in tri:
   p=(p[0],p[2],p[1])
   if p not in lookup: lookup[p]=len(verts); verts.append(p)
   face.append(lookup[p])
  if len(set(face))==3: faces.append(face)
 mesh=bpy.data.meshes.new(name); mesh.from_pydata(verts,[],faces); mesh.update(); mesh.flip_normals()
 ob=bpy.data.objects.new(name,mesh); bpy.context.collection.objects.link(ob)
 for poly in mesh.polygons: poly.use_smooth=True
 mesh.update()
 for poly in mesh.polygons:
  rec=[]
  for i in poly.vertices:
   v=mesh.vertices[i]; rec.extend((*v.co,*v.normal))
  rec.append(tone(name,mat)); records.append(rec)
 inventory[name]=inventory.get(name,0)+len(mesh.polygons)
points=[r[k:k+3] for r in records for k in (0,6,12)]
low=[min(p[i] for p in points) for i in range(3)]; high=[max(p[i] for p in points) for i in range(3)]
center=[(a+b)/2 for a,b in zip(low,high)]; radius=height=0
for r in records:
 for k in (0,6,12):
  for i in range(3): r[k+i]-=center[i]
  radius=max(radius,math.hypot(r[k],r[k+1])); height=max(height,abs(r[k+2]))
out=HERE/'interactive-c550.mesh'
with out.open('wb') as f:
 f.write(struct.pack('<4sIff',b'LPM1',len(records),radius,height))
 for r in records: f.write(struct.pack('<19f',*r))
report={'triangles':len(records),'bounds':[low,high],'radius':radius,'height':height,'sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'objects':inventory,'excluded_variant_objects':sorted(excluded),'xml_submodels_omitted':[m.findtext('path') for m in xml.findall('model')]}
(HERE/'build-report.json').write_text(json.dumps(report,indent=2)+'\n')
print(out, len(records), low, high)
