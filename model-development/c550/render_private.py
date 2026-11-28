"""Private QA using installed rasterizer via ctypes; no asset installation."""
import sys,struct,ctypes,time
from pathlib import Path
from PIL import Image,ImageDraw
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
import interactive_aircraft as ia
raw=(HERE/'interactive-c550.mesh').read_bytes()
magic,count,radius,height=struct.unpack_from('<4sIff',raw)
assert magic==b'LPM1' and len(raw)==16+76*count
buf=(ctypes.c_float*(count*19)).from_buffer_copy(raw[16:])
sheet=Image.new('RGB',(820,620),'#dddddd');d=ImageDraw.Draw(sheet)
for i,(yaw,pitch) in enumerate([(35,27),(0,10),(180,10),(35,70),(90,15),(215,27)]):
 out=(ctypes.c_uint8*(400*160))()
 assert ia.library().aircraft_render(buf,count,yaw,pitch,1,radius,height,400,160,out)==0
 im=Image.frombytes('L',(400,160),bytes(out))
 x=10+410*(i%2);y=30+200*(i//2)
 d.text((x,y-20),f'Citation II | yaw {yaw}, pitch {pitch}',fill='black');sheet.paste(im,(x,y))
sheet.save(HERE/'private-review.png')
t=time.monotonic()
for yaw in range(0,360,10): ia.library().aircraft_render(buf,count,yaw,27,1,radius,height,400,160,out)
print('36-view mean ms',1000*(time.monotonic()-t)/36)
