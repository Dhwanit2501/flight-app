"""Convert Blender review PNGs into panel-size previews or a validated atlas.

python convert_blender_views.py render-review
python convert_blender_views.py render-review --atlas render-review/a320-atlas.png
An atlas is written only to the explicitly supplied --atlas destination.
"""
import argparse
from pathlib import Path
from PIL import Image, ImageChops, ImageFilter, ImageDraw
from aircraft_models import BLENDER_KINDS


def panel_image(path, size=(360,144)):
    with Image.open(path) as source:
        rgba = source.convert('RGBA').resize(size, Image.Resampling.LANCZOS)
    grey = rgba.convert('L')
    alpha = rgba.getchannel('A')
    # Slight contrast lift, stable screen-space dithering, opaque silhouette.
    bayer = ((0,8,2,10),(12,4,14,6),(3,11,1,9),(15,7,13,5))
    pixels = grey.tobytes()
    coverage = alpha.tobytes()
    output = Image.new('1',size)
    output.putdata([255 if coverage[i] > 100 and min(255, v*1.10) > bayer[i//size[0]%4][i%4]*16+7 else 0
                    for i,v in enumerate(pixels)])
    mask = alpha.point(lambda p: 255 if p > 127 else 0).convert('1')
    edge = ImageChops.subtract(mask, mask.filter(ImageFilter.MinFilter(3)))
    return ImageChops.lighter(output, edge)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('directory', type=Path)
    parser.add_argument('--atlas', type=Path)
    parser.add_argument('--model', choices=BLENDER_KINDS, default='a320')
    parser.add_argument('--expanded', action='store_true', help='400x160 model viewport')
    args = parser.parse_args()
    width, height = (400,160) if args.expanded else (360,144)
    files = sorted(args.directory.glob(f'{args.model}-[0-9][0-9][0-9].png'))
    if not files:
        raise SystemExit('No Blender renders found')
    if args.atlas:
        expected = [args.directory/f'{args.model}-{i:03d}.png' for i in range(120)]
        if files != expected:
            raise SystemExit('Atlas requires exactly frames 000 through 119')
        atlas = Image.new('1',(width*10,height*12))
        for i,path in enumerate(files):
            image = panel_image(path, (width,height))
            box = image.getbbox()
            if box is None or box[0] < 2 or box[1] < 2 or box[2] > width-2 or box[3] > height-2:
                raise SystemExit(f'Empty or clipped aircraft in {path}: {box}')
            atlas.paste(image,((i%10)*width,(i//10)*height))
        atlas.save(args.atlas)
        print(args.atlas)
    else:
        files = [p for p in files if int(p.stem.rsplit('-',1)[1]) in (0,30,60,90)] or files[:4]
        sheet = Image.new('RGB',(720, 168*((len(files)+1)//2)), '#20262b')
        draw = ImageDraw.Draw(sheet)
        for i,path in enumerate(files):
            x,y = (i%2)*360,(i//2)*168
            draw.text((x+8,y+4),path.stem,fill='white')
            sheet.paste(panel_image(path),(x,y+20))
        sheet.save(args.directory/'panel-review.png')
        print(args.directory/'panel-review.png')


if __name__ == '__main__':
    main()
