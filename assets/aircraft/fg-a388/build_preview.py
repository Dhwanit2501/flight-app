"""Build an offline A380 assembly from pinned FlightGear sources using Blender."""
import sys,math,struct,json,xml.etree.ElementTree as ET
from pathlib import Path
import bpy
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree
HERE=Path(__file__).parent; sys.path.insert(0,str(HERE));sys.path.insert(0,str(HERE.parents[1]))
from read_3ds import read_3ds
from build_aircraft_mesh import read_ac
from aircraft_models import shade
from window_geometry import cabin_triangles
ROOT=Path(sys.argv[sys.argv.index('--')+1]) if '--' in sys.argv else HERE/'source'
used=set(); records=[]
# Fit the optional legacy windshield onto the current fuselage skin. The
# upstream glazing otherwise sits inside the hull and is depth-occluded.
hull=read_ac(ROOT/'Models/a380.ac',(0,0,0),metadata=True,object_filter=lambda n: True)
hullverts=[(p[0],p[2],p[1]) for n,tri,mat in hull if n=='Fuselage' for p in tri]
hulltree=BVHTree.FromPolygons(hullverts,[(i,i+1,i+2) for i in range(0,len(hullverts),3)],all_triangles=True)
def visible(n):
 n=n.lower()
 return not (any(s in n for s in ('tyre','strut','axle','truck','gear','panel','console','light','wheel','steercyl','collar','linklower','linkupper')) or 'bgdoor' in n or 'wgdoor' in n or n.startswith(('nglh','ngrh')))
def resolve(s,parent):
 return ROOT/s[len('Aircraft/A380/'):] if s.startswith('Aircraft/A380/') else (parent/s).resolve()
def transform(node):
 o=node.find('offsets')
 if o is None:return Matrix.Identity(4)
 def f(n):return float(o.findtext(n,'0'))
 return Matrix.Translation(Vector((f('x-m'),f('y-m'),f('z-m')))) @ Matrix.Rotation(math.radians(f('heading-deg')),4,'Z') @ Matrix.Rotation(math.radians(-f('pitch-deg')),4,'Y') @ Matrix.Rotation(math.radians(f('roll-deg')),4,'X')
def walk(path,parent,extra=None):
 used.add(path); root=ET.parse(path).getroot(); matrix=parent @ transform(root)
 p=root.findtext('path')
 if p:
  model=resolve(p,path.parent);used.add(model)
  if model.suffix=='.ac':
   items=read_ac(model,(0,0,0),metadata=True,object_filter=visible)
   if model.name=='a380.ac': items+=cabin_triangles(model.parent,json.loads((HERE/'window-boxes.json').read_text()))
   rows=[(n,[(p[0],p[2],p[1]) for p in tri],mat) for n,tri,mat in items]
  elif model.suffix=='.3ds':
   rows=[]
   for n,tri in read_3ds(model):
    if model.name=='windshield.3ds':
     fitted=[]
     for p in tri:
      pos,normal,_,_=hulltree.find_nearest(Vector(p))
      if pos is None: raise ValueError('Cannot fit windshield')
      outward=pos-Vector((13,0,6))
      if normal.dot(outward)<0: normal=-normal
      fitted.append(tuple(pos+normal*.025))
     tri=fitted
    rows.append((n,tri,('paint',(1,1,1),0)))
  else: raise ValueError(model)
  verts=[];faces=[];tones=[];lookup={}
  for name,tri,mat in rows:
   face=[]
   for p in tri:
    p=tuple(matrix@Vector(p))
    if p not in lookup:lookup[p]=len(verts);verts.append(p)
    face.append(lookup[p])
   if len(set(face))<3:continue
   faces.append(face)
   tone=[.8,.07,.5,.65,.16][shade('a388',name,mat)]
   if 'windshield' in str(model) or any(s in name.lower() for s in ('fan','bypass','cone')):tone=.10
   tones.append(tone)
  mesh=bpy.data.meshes.new(model.stem);mesh.from_pydata(verts,[],faces);mesh.update()
  if model.suffix=='.ac':mesh.flip_normals()
  for poly in mesh.polygons:poly.use_smooth=True
  mesh.update()
  for poly,tone in zip(mesh.polygons,tones):
   rec=[]
   for i in poly.vertices:v=mesh.vertices[i];rec.extend((*v.co,*v.normal))
   rec.append(tone);records.append(rec)
 for child in root.findall('model'):
  p=child.findtext('path','')
  if any(s in p for s in ('/Wings/','/Engines/','/htp.xml')):
   walk(resolve(p,path.parent),matrix@transform(child))
walk(ROOT/'XML/A380.xml',Matrix.Identity(4))
# The source's optional windshield is a separate exterior glazing assembly.
walk(ROOT/'XML/windshield.xml',Matrix.Translation(Vector((-30,0,-8.7))))
points=[r[k:k+3] for r in records for k in (0,6,12)]
low=[min(p[i] for p in points) for i in range(3)];high=[max(p[i] for p in points) for i in range(3)];center=[(a+b)/2 for a,b in zip(low,high)]
radius=height=0
for r in records:
 for k in (0,6,12):
  for i in range(3):r[k+i]-=center[i]
  radius=max(radius,math.hypot(r[k],r[k+1]));height=max(height,abs(r[k+2]))
with (HERE/'interactive-a388.mesh').open('wb') as f:
 f.write(struct.pack('<4sIff',b'LPM1',len(records),radius,height))
 for r in records:f.write(struct.pack('<19f',*r))
(HERE/'used-sources.txt').write_text('\n'.join(str(p.relative_to(ROOT)) for p in sorted(used)))
print('A388',len(records),'triangles; bounds',low,high)
