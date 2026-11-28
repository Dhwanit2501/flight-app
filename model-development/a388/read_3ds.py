"""Minimal static 3DS triangular-mesh reader (stored vertex coordinates)."""
import struct
from pathlib import Path

def read_3ds(path):
 data=Path(path).read_bytes(); result=[]
 def chunks(start,end,name=''):
  pos=start; vertices=[]; faces=[]
  while pos+6<=end:
   tag,size=struct.unpack_from('<HI',data,pos)
   if size<6 or pos+size>end: raise ValueError('Invalid 3DS chunk')
   a=pos+6;b=pos+size
   if tag in (0x4d4d,0x3d3d,0x4100): chunks(a,b,name)
   elif tag==0x4000:
    z=data.index(b'\0',a,b); chunks(z+1,b,data[a:z].decode('latin1'))
   elif tag==0x4110:
    n=struct.unpack_from('<H',data,a)[0];vertices=[struct.unpack_from('<3f',data,a+2+i*12) for i in range(n)]
   elif tag==0x4120:
    n=struct.unpack_from('<H',data,a)[0];faces=[struct.unpack_from('<4H',data,a+2+i*8)[:3] for i in range(n)]
   pos=b
  for face in faces: result.append((name,[vertices[i] for i in face]))
 chunks(0,len(data)); return result
