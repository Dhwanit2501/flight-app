"""Offline R44 exterior assembly. Run with Blender --background --python FILE."""
import sys,math,struct,xml.etree.ElementTree as ET
from pathlib import Path
import bpy
from mathutils import Matrix,Vector
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE.parents[1]))
from build_aircraft_mesh import read_ac
from aircraft_models import shade
ROOT=HERE/'source';records=[]
def visible(n):
 n=n.lower()
 return not (n.startswith(('remove','propblur','propdisc')) or n in {'greenlight','redlight','lights','supportlampe','verrelampe'})
def transform(node):
 o=node.find('offsets')
 if o is None:return Matrix.Identity(4)
 def f(k):return float(o.findtext(k,'0'))
 return Matrix.Translation(Vector((f('x-m'),f('y-m'),f('z-m'))))@Matrix.Rotation(math.radians(f('heading-deg')),4,'Z')@Matrix.Rotation(math.radians(-f('pitch-deg')),4,'Y')@Matrix.Rotation(math.radians(f('roll-deg')),4,'X')
def add(path,matrix):
 verts=[];faces=[];tones=[];lookup={}
 for name,tri,mat in read_ac(path,(0,0,0),metadata=True,object_filter=visible):
  face=[]
  for p in tri:
   p=tuple(matrix@Vector((p[0],p[2],p[1])))
   if p not in lookup:lookup[p]=len(verts);verts.append(p)
   face.append(lookup[p])
  if len(set(face))<3:continue
  faces.append(face);tones.append([.8,.07,.5,.65,.16][shade('r44',name,mat)])
 mesh=bpy.data.meshes.new(path.stem);mesh.from_pydata(verts,[],faces);mesh.update();mesh.flip_normals()
 for poly in mesh.polygons:poly.use_smooth=True
 mesh.update()
 for poly,tone in zip(mesh.polygons,tones):
  rec=[]
  for i in poly.vertices:v=mesh.vertices[i];rec.extend((*v.co,*v.normal))
  rec.append(tone);records.append(rec)
def resolve(p,parent):
 return ROOT/p[len('Aircraft/R44/'):] if p.startswith('Aircraft/R44/') else parent/p
def walk(path,parent):
 node=ET.parse(path).getroot();matrix=parent@transform(node)
 add(resolve(node.findtext('path'),path.parent),matrix)
 for child in node.findall('model'):
  walk(resolve(child.findtext('path'),path.parent),matrix@transform(child))
add(ROOT/'Models/r44.ac',Matrix.Identity(4))
node=ET.parse(ROOT/'Models/main.xml').getroot()
for child in node.findall('model'):
 p=child.findtext('path','')
 if '/MainRotor/' in p or '/TailRotor/' in p:walk(resolve(p,ROOT/'Models'),transform(child))
points=[r[k:k+3] for r in records for k in (0,6,12)]
low=[min(p[i] for p in points) for i in range(3)];high=[max(p[i] for p in points) for i in range(3)];center=[(a+b)/2 for a,b in zip(low,high)]
radius=height=0
for r in records:
 for k in (0,6,12):
  for i in range(3):r[k+i]-=center[i]
  radius=max(radius,math.hypot(r[k],r[k+1]));height=max(height,abs(r[k+2]))
with (HERE/'interactive-r44.mesh').open('wb') as f:
 f.write(struct.pack('<4sIff',b'LPM1',len(records),radius,height))
 for r in records:f.write(struct.pack('<19f',*r))
print('R44',len(records),'triangles bounds',low,high)
