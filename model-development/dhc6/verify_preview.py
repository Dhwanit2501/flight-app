"""Private renderer QA; uses existing interactive_aircraft ctypes library unchanged.
Requires Pillow. Optional first argument is a private contact-sheet PNG path.
"""
import sys, ctypes, struct, math, json, time
from pathlib import Path
from PIL import Image, ImageDraw
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
from interactive_aircraft import library
raw=(HERE/'interactive-dhc6.mesh').read_bytes()
magic,count,radius,height=struct.unpack_from('<4sIff',raw)
assert magic==b'LPM1' and len(raw)==16+76*count and radius>0 and height>0
floats=struct.unpack_from('<'+str(count*19)+'f',raw,16)
assert all(math.isfinite(v) for v in floats)
normal_lengths=[]
for i in range(count):
    for k in (0,6,12):
        j=i*19+k
        assert math.hypot(floats[j],floats[j+1])<=radius+1e-5
        assert abs(floats[j+2])<=height+1e-5
        normal_lengths.append(math.sqrt(sum(v*v for v in floats[j+3:j+6])))
assert min(normal_lengths)>.99 and max(normal_lengths)<1.01
required={'LHEngine','RHEngine','glass','LHdoor.glass','RHdoor.glass',
          'FrtWheel','Lwheel','Rwheel',*[s+str(i) for s in ('Lprop.','Rprop.') for i in (1,2,3)]}
assert required<=set(json.loads((HERE/'build-report.json').read_text())['included_triangles'])
data=(ctypes.c_float*(count*19)).from_buffer_copy(raw[16:])
angles=[(35,27),(145,27),(215,27),(325,27),(0,0),(90,0),(0,75),(90,-30)]
sheet=Image.new('L',(800,8*185//2),255); draw=ImageDraw.Draw(sheet)
times=[]
for idx,(yaw,pitch) in enumerate(angles):
    output=(ctypes.c_uint8*(400*160))(); t=time.perf_counter()
    result=library().aircraft_render(data,count,yaw,pitch,1.0,radius,height,400,160,output)
    times.append((time.perf_counter()-t)*1000); assert result==0
    image=Image.frombytes('L',(400,160),bytes(output)); assert image.getextrema()[0]<100
    x=idx%2*400;y=idx//2*185
    sheet.paste(image,(x,y+20));draw.text((x+10,y+3),f'DHC-6-300 | yaw {yaw} pitch {pitch}',fill=0)
if len(sys.argv)>1:sheet.save(sys.argv[1])
report={'triangles':count,'bytes':len(raw),'finite':True,'normal_range':[min(normal_lengths),max(normal_lengths)],'views':len(angles),'render_ms':times,'library':'flightradar/assets/aircraft/raster.so','result':'PASS'}
(HERE/'validation-report.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
