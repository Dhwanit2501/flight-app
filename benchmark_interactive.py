"""Measure real render cost (not cache hits) and generate an angle review."""
import statistics
import time
from pathlib import Path
from PIL import Image, ImageDraw
import interactive_aircraft as renderer

kinds = ('a320','b738','c172','e175','b38m','b789')
sheet = Image.new('RGB',(1200,6*190),'#151b20')
draw = ImageDraw.Draw(sheet)
for row, kind in enumerate(kinds):
    renderer.geometry(kind)
    samples = []
    for i in range(40):
        start = time.perf_counter()
        renderer.render(kind,35+i*.55,-15+i*2,2.0)
        samples.append((time.perf_counter()-start)*1000)
    print(f'{kind}: mean={statistics.mean(samples):.2f}ms '
          f'p95={sorted(samples)[37]:.2f}ms max={max(samples):.2f}ms',flush=True)
    for col, pitch in enumerate((27,75,-65)):
        x,y=col*400,row*190
        draw.text((x+12,y+5),f'{kind.upper()} / ELEVATION {pitch}',fill='white')
        sheet.paste(renderer.render(kind,35,pitch,1.0).convert('RGB'),(x,y+24))
path = Path(__file__).parent/'render-review/interactive-angles.png'
sheet.save(path)
print(path)
