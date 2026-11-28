"""Build a labeled review sheet from direct Blender studio renders."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parent / "render-review" / "blender-before-conversion"
MODELS = (
    ("a320", "AIRBUS A320"),
    ("b738", "BOEING 737-800"),
    ("b38m", "BOEING 737 MAX 8"),
    ("b789", "BOEING 787-9"),
    ("e175", "EMBRAER E175"),
    ("c172", "CESSNA 172P"),
)


def main():
    cell_w, cell_h = 720, 320
    sheet = Image.new("RGB", (cell_w * 2, cell_h * 3), "#11171c")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=22)
    small = ImageFont.load_default(size=15)
    for index, (kind, label) in enumerate(MODELS):
        x, y = (index % 2) * cell_w, (index // 2) * cell_h
        draw.rectangle((x, y, x + cell_w - 1, y + cell_h - 1), outline="#35434d")
        draw.text((x + 20, y + 12), label, font=font, fill="white")
        draw.text((x + cell_w - 172, y + 17), "DIRECT BLENDER", font=small, fill="#9db0bd")
        with Image.open(ROOT / f"{kind}.png") as source:
            aircraft = source.convert("RGBA")
            sheet.paste(aircraft, (x, y + 32), aircraft)
    output = ROOT / "all-models.png"
    sheet.save(output)
    print(output)


if __name__ == "__main__":
    main()
