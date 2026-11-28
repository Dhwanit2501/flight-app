"""Map cabin-window texture rectangles onto their authored UV triangles.
No livery logos/stripes are imported. Cockpit glazing uses native geometry.
"""
from pathlib import Path
import shlex

def uv_triangles(path):
    lines=iter(Path(path).read_text().splitlines()); result=[]
    def obj(parent):
        loc=parent; name=''; texture=''; verts=[]
        for line in lines:
            w=line.split()
            if not w: continue
            k=w[0]
            if k=='name': name=line[5:].strip('"')
            elif k=='texture': texture=shlex.split(line)[1]
            elif k=='loc': loc=tuple(a+float(b) for a,b in zip(parent,w[1:]))
            elif k=='rot': raise ValueError('Unsupported rotation')
            elif k=='numvert': verts=[tuple(float(v)+o for v,o in zip(next(lines).split(),loc)) for _ in range(int(w[1]))]
            elif k=='refs':
                refs=[next(lines).split() for _ in range(int(w[1]))]
                if texture=='BOE.png' and name.startswith('fuselage'):
                    for j in range(1,len(refs)-1):
                        result.append([(float(r[1]),float(r[2]),*verts[int(r[0])]) for r in (refs[0],refs[j],refs[j+1])])
            elif k=='kids':
                for _ in range(int(w[1])):
                    assert next(lines).startswith('OBJECT'); obj(loc)
                return
    for line in lines:
        if line.startswith('OBJECT'): obj((0,0,0)); break
    return result

def clip(poly,axis,bound,greater):
    out=[]
    for a,b in zip(poly,poly[1:]+poly[:1]):
        ia=(a[axis]>=bound) if greater else (a[axis]<=bound)
        ib=(b[axis]>=bound) if greater else (b[axis]<=bound)
        if ia: out.append(a)
        if ia!=ib:
            t=(bound-a[axis])/(b[axis]-a[axis]); out.append(tuple(x+t*(y-x) for x,y in zip(a,b)))
    return out

def cabin_triangles(source,boxes):
    triangles=[]
    for tri in uv_triangles(source/'747-400.ac'):
        for x0,y0,x1,y1 in boxes:
            u0,u1=x0/4096,x1/4096; v0,v1=1-y1/1024,1-y0/1024
            if max(p[0] for p in tri)<u0 or min(p[0] for p in tri)>u1 or max(p[1] for p in tri)<v0 or min(p[1] for p in tri)>v1: continue
            poly=tri
            for axis,bound,greater in [(0,u0,True),(0,u1,False),(1,v0,True),(1,v1,False)]:
                if poly: poly=clip(poly,axis,bound,greater)
            for j in range(1,len(poly)-1):
                pts=[]
                for p in (poly[0],poly[j],poly[j+1]):
                    x,y,z=p[2:]; pts.append((x,y,z+(.015 if z>=0 else -.015)))
                triangles.append(('cabin-window',pts,('glass',(0,0,0),1)))
    return triangles
