"""Animate Pamir's Lapis One product image. Requires Pillow; no device access.
Image provenance and rights: MEDIA-CREDITS.md in this directory.
"""
from pathlib import Path
import math
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).parent
photo = Image.open(HERE / 'lapis-one-pamir.png').convert('RGBA')
photo = photo.crop(photo.getbbox())
photo.thumbnail((440, 310), Image.Resampling.LANCZOS)
W, H = 800, 560
frames = []
font = ImageFont.load_default(size=24)
small = ImageFont.load_default(size=17)
large = ImageFont.load_default(size=29)

def text(d, y, label, font, fill='#edf3fa'):
    box = d.textbbox((0,0), label, font=font)
    d.text(((W-box[2])/2,y), label, font=font, fill=fill)

def arrow(d, a, b):
    d.line((a,b),fill='#66ddd0',width=4)
    t = math.atan2(b[1]-a[1],b[0]-a[0])
    d.polygon([b,(b[0]-15*math.cos(t-.5),b[1]-15*math.sin(t-.5)),
               (b[0]-15*math.cos(t+.5),b[1]-15*math.sin(t+.5))],fill='#66ddd0')

for i in range(144):
    phase = i//48
    t = (i%48)/48
    motion = math.sin(t*math.tau)
    im = Image.new('RGB',(W,H),'#101927')
    d = ImageDraw.Draw(im)
    text(d,20,'How to tilt your Lapis',large)
    text(d,65,['Tilt your Lapis left and right','Tilt your Lapis forward and back',
               'Hold your Lapis level'][phase],font,'#66ddd0')
    if phase == 0:
        device = photo.rotate(10*motion,Image.Resampling.BICUBIC,expand=True)
    elif phase == 1:
        # A 2D perspective approximation, not a recovered 3D product model.
        w,h = photo.size
        device = photo.resize((w,round(h*(1-.14*motion))),Image.Resampling.LANCZOS)
        device = device.rotate(3*motion,Image.Resampling.BICUBIC,expand=True)
    else:
        device = photo
    im.paste(device,((W-device.width)//2,275-device.height//2),device)
    d = ImageDraw.Draw(im)
    if phase == 0:
        arrow(d,(160,255),(160,205)); arrow(d,(640,255),(640,305))
        hint = 'MODEL: changes the horizontal aircraft view'
    elif phase == 1:
        arrow(d,(625,220),(625,170)); arrow(d,(175,320),(175,370))
        hint = 'MODEL: changes the aircraft viewing elevation'
    else:
        d.line((240,438,560,438),fill='#66ddd0',width=3)
        hint = 'MODEL: gently returns to the default view and 1x zoom'
    text(d,455,hint,small)
    text(d,486,'Small tilts are enough. Use Up/Down buttons to zoom.',small,'#b9c7d8')
    text(d,516,'Product image: Pamir.ai. Animated motion, not live footage.',small,'#94a8bf')
    frames.append(im)
frames[0].save(HERE/'how-to-tilt-lapis.gif',save_all=True,append_images=frames[1:],
               duration=83,loop=0,optimize=True)
