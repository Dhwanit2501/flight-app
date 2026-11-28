"""Continuous two-axis model rendering through a small local CPU rasterizer."""
import ctypes
import math
import struct
from functools import lru_cache
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).parent/'assets/aircraft'


@lru_cache(maxsize=1)
def library():
    lib = ctypes.CDLL(str(ROOT/'raster.so'))
    fn = lib.aircraft_render
    fn.argtypes = [ctypes.POINTER(ctypes.c_float), ctypes.c_int,
                   *([ctypes.c_float]*5), ctypes.c_int, ctypes.c_int,
                   ctypes.POINTER(ctypes.c_uint8)]
    fn.restype = ctypes.c_int
    return lib


@lru_cache(maxsize=10)
def geometry(kind):
    path = ROOT/f'interactive-{kind}.mesh'
    if not path.exists():
        # Existing schematic types remain approximations, but also support
        # continuous movement. Never substitute one licensed type for another.
        if kind not in ('jet','prop','turboprop','heli'):
            raise OSError(f'Missing interactive mesh: {kind}')
        from radar_3d import mesh
        vertices, faces, _, materials = mesh(kind)
        records = []
        converted = [(p[0],p[2],p[1]) for p in vertices]
        radius = max(math.hypot(p[0],p[1]) for p in converted)
        height = max(abs(p[2]) for p in converted)
        for face, material in zip(faces, materials):
            a,b,c = [converted[i] for i in face]
            u,v = [b[i]-a[i] for i in range(3)], [c[i]-a[i] for i in range(3)]
            normal = (u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0])
            length = math.sqrt(sum(n*n for n in normal)) or 1
            normal = tuple(n/length for n in normal)
            for p in (a,b,c):
                records.extend((*p,*normal))
            records.append(material/255 if material is not None else .8)
        data = (ctypes.c_float*len(records))(*records)
        return data, len(faces), radius, height
    raw = path.read_bytes()
    if len(raw)<16:
        raise ValueError('Truncated interactive mesh')
    magic,count,radius,height = struct.unpack_from('<4sIff',raw)
    if magic!=b'LPM1' or not 0<count<=1000000 or len(raw)!=16+count*76:
        raise ValueError('Invalid interactive mesh')
    if not math.isfinite(radius) or radius<=0 or not math.isfinite(height) or height<0:
        raise ValueError('Invalid interactive bounds')
    data = (ctypes.c_float*(count*19)).from_buffer_copy(raw[16:])
    return data,count,radius,height


@lru_cache(maxsize=8)
def render(kind, yaw=35.0, pitch=27.0, zoom=1.0):
    if not all(math.isfinite(v) for v in (yaw,pitch,zoom)):
        raise ValueError('Invalid camera')
    data,count,radius,height = geometry(kind)
    output = (ctypes.c_uint8*(400*160))()
    result = library().aircraft_render(data,count,yaw%360,max(-80,min(80,pitch)),
                                      max(.75,min(2,zoom)),radius,height,400,160,output)
    if result:
        raise ValueError(f'Aircraft renderer failed: {result}')
    return Image.frombytes('L',(400,160),bytes(output)).convert('1', dither=Image.Dither.NONE)
