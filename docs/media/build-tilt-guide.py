"""Build a schematic tilt guide with Pillow. No device access or network."""
from pathlib import Path
import math
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).with_name('how-to-tilt-lapis.gif')
W, H = 800, 520
font = ImageFont.load_default(size=23)
small = ImageFont.load_default(size=17)
big = ImageFont.load_default(size=30)
frames = []

def centered(d, y, text, f, color='#e8eef7'):
    box = d.textbbox((0, 0), text, font=f)
    d.text(((W - box[2]) / 2, y), text, font=f, fill=color)

def arrow(d, a, b):
    d.line([a, b], fill='#66ddd0', width=5)
    t = math.atan2(b[1]-a[1], b[0]-a[0])
    d.polygon([b, (b[0]-16*math.cos(t-.5), b[1]-16*math.sin(t-.5)),
               (b[0]-16*math.cos(t+.5), b[1]-16*math.sin(t+.5))], fill='#66ddd0')

for i in range(144):
    phase = i // 48
    t = (i % 48) / 48
    motion = math.sin(t * math.tau)
    roll = motion * .28 if phase == 0 else 0
    pitch = motion * .38 if phase == 1 else 0
    def project(x, y):
        z = y * math.sin(pitch) + x * math.sin(roll)
        x *= math.cos(roll)
        y *= math.cos(pitch)
        scale = 650 / (650 + z)
        return (400 + x * scale, 275 + y * scale)
    im = Image.new('RGB', (W, H), '#101927')
    d = ImageDraw.Draw(im)
    centered(d, 22, 'Tilt your Lapis on the MODEL page', big)
    titles = ['1. Tilt your Lapis left and right',
              '2. Tilt your Lapis forward and back',
              '3. Hold your Lapis level']
    centered(d, 78, titles[phase], font, '#66ddd0')
    # Generic device outline, not a hardware-accurate product illustration.
    corners = [(-155,-110),(155,-110),(155,110),(-155,110)]
    poly = [project(x,y) for x,y in corners]
    d.polygon([(x+8,y+12) for x,y in poly], fill='#070c14')
    d.polygon(poly, fill='#35455c', outline='#b0bfd1', width=3)
    screen = [project(x,y) for x,y in [(-137,-89),(137,-89),(137,62),(-137,62)]]
    d.polygon(screen, fill='#06090e', outline='#788ba6', width=2)
    # Stylized aircraft icon to distinguish the MODEL screen.
    aircraft = [(0,-55),(10,-18),(69,10),(69,19),(11,7),(8,41),
                (30,56),(30,63),(0,51),(-30,63),(-30,56),(-8,41),
                (-11,7),(-69,19),(-69,10),(-10,-18)]
    d.polygon([project(x,y-15) for x,y in aircraft], fill='#eef3f8')
    x,y = project(0,84)
    d.ellipse((x-10,y-10,x+10,y+10), outline='#b0bfd1', width=2)
    if phase == 0:
        arrow(d, (205,255), (155,255)); arrow(d, (595,255), (645,255))
        hint = 'Changes the horizontal aircraft view'
    elif phase == 1:
        arrow(d, (610,270), (610,200)); arrow(d, (190,270), (190,340))
        hint = 'Changes the aircraft viewing elevation'
    else:
        d.line((200,390,600,390), fill='#66ddd0', width=3)
        hint = 'Begins a gentle return to the default view and 1x zoom'
    centered(d, 423, hint, small)
    centered(d, 461, 'Small tilts are enough. Use Up/Down buttons to zoom.', small, '#abbcd2')
    centered(d, 493, 'Schematic illustration. Device shape and motion are simplified.', small, '#8193aa')
    frames.append(im)
frames[0].save(OUT, save_all=True, append_images=frames[1:], duration=83, loop=0, optimize=True)
print(OUT)
