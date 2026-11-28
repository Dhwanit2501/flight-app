"""Review native shaded and panel renders for the additional aircraft pack."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from convert_blender_views import panel_image

ROOT = Path(__file__).resolve().parent/'render-review'


def main():
    sheet = Image.new('RGB', (1440, 1040), '#151b20')
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=22)
    for i, (kind, label) in enumerate((('c172','CESSNA 172P'), ('e175','EMBRAER E175'),
                                      ('b38m','737 MAX 8'), ('b789','787-9 DREAMLINER'))):
        x, y = (i % 2)*720, (i // 2)*520
        draw.text((x+24,y+16),label,font=font,fill='white')
        path = ROOT/kind/f'{kind}-000.png'
        with Image.open(path) as source:
            im = source.convert('RGBA')
            sheet.paste(im,(x,y+52),im)
        sheet.paste(panel_image(path,(400,160)).convert('RGB'),(x+160,y+348))
    path = ROOT/'common-aircraft-pack.png'
    sheet.save(path)
    print(path)


if __name__ == '__main__':
    main()
