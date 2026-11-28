"""Compare existing render outputs without changing the app or its assets."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import radar_3d

ROOT = Path(__file__).resolve().parent


def main():
    sheet = Image.new('RGB', (1440, 1010), '#151b20')
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=22)
    small = ImageFont.load_default(size=17)
    for col, (kind, title, folder) in enumerate([
            ('a320', 'AIRBUS A320', ROOT/'render-review'),
            ('b738', 'BOEING 737-800', ROOT/'render-review/b738')]):
        x = col*720
        draw.text((x+24, 18), title, font=font, fill='white')
        for row, frame in enumerate((0, 18)):
            y = 64+row*320
            draw.text((x+24, y), f'Matching angle {row+1} | original shaded render',
                      font=small, fill='#aab7c2')
            with Image.open(folder/f'{kind}-{frame:03d}.png') as source:
                rgba = source.convert('RGBA')
                sheet.paste(rgba, (x, y+26), rgba)
        draw.text((x+24, 716), 'Actual panel output | 400 x 160 pixels',
                  font=small, fill='#aab7c2')
        sheet.paste(radar_3d.render(kind, 0, 400, 160).convert('RGB'), (x+160, 750))
    draw.text((24, 947), 'Existing app assets, identical camera angles. Each model has its own auto-fit scale.',
              font=small, fill='#aab7c2')
    draw.text((24, 975), 'Compare shape, not physical size. No geometry or shading has been altered here.',
              font=small, fill='#aab7c2')
    path = ROOT/'render-review/a320-vs-737.png'
    sheet.save(path)
    print(path)


if __name__ == '__main__':
    main()
