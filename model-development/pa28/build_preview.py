"""Offline PA-28-161 prototype; run with Blender --background --python FILE.
Source checkout path is supplied after --. No runtime assets are modified.
"""
import sys, math, struct, json
from pathlib import Path
import bpy
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from build_aircraft_mesh import read_ac
from aircraft_models import shade
sys.path.insert(0,str(Path(__file__).parent))
source=(Path(sys.argv[sys.argv.index('--')+1])/'Models' if '--' in sys.argv
        else Path(__file__).parent/'source')
def visible(n):
 n=n.lower()
 return (n.startswith(('blender','gear.','wheel','wing.','window')) or n in {
  'fuselage','fuselage.001','doorb','doorf','leftaileron','rightaileron',
  'leftflap','rightflap','flap.ac.wing.l','flap.ac.wing.r','propeller',
  'spinner','rudder','ruddertrim','stabilator','antiservotab','vtail'})
parts=[('PA28-161',(0,0,0))]
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
records=[]
for name,offset in parts:
 verts=[]; faces=[]; lookup={}; tones=[]
 items=read_ac(source/(name+'.ac'),offset,metadata=True,object_filter=visible)
 for obj,tri,mat in items:
  face=[]
  for p in tri:
   p=(p[0],p[2],p[1])
   if p not in lookup: lookup[p]=len(verts); verts.append(p)
   face.append(lookup[p])
  if len(set(face))!=3: continue
  faces.append(face)
  tone=[.80,.07,.5,.65,.16][shade('pa28',obj,mat)]
  if obj.lower().startswith('wheel') or obj.lower()=='propeller': tone=.08
  tones.append(tone)
 mesh=bpy.data.meshes.new(name); mesh.from_pydata(verts,[],faces); mesh.update(); mesh.flip_normals()
 ob=bpy.data.objects.new(name,mesh); bpy.context.collection.objects.link(ob)
 for poly in mesh.polygons: poly.use_smooth=True
 mesh.update()
 for poly,tone in zip(mesh.polygons,tones):
  rec=[]
  for index in poly.vertices:
   v=mesh.vertices[index]; rec.extend((*v.co,*v.normal))
  rec.append(tone); records.append(rec)
points=[r[k:k+3] for r in records for k in (0,6,12)]
low=[min(p[i] for p in points) for i in range(3)]; high=[max(p[i] for p in points) for i in range(3)]
center=[(a+b)/2 for a,b in zip(low,high)]
radius=height=0
for r in records:
 for k in (0,6,12):
  for i in range(3): r[k+i]-=center[i]
  radius=max(radius,math.hypot(r[k],r[k+1])); height=max(height,abs(r[k+2]))
out=Path(__file__).parent/'interactive-pa28.mesh'
with out.open('wb') as f:
 f.write(struct.pack('<4sIff',b'LPM1',len(records),radius,height))
 for rec in records: f.write(struct.pack('<19f',*rec))
print('PA28 triangles',len(records),'bounds',low,high,'output',out)
