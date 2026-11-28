"""Bake the 120 camera angles per mesh; no costly geometry work in the UI loop."""
import time
import argparse
from PIL import Image
import radar_3d

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--large", action="store_true")
    args = parser.parse_args()
    width, height = (360, 144) if args.large else (168, 78)
    suffix = f"-{width}x{height}" if args.large else ""
    for kind in ("a320", "jet", "prop", "turboprop", "heli"):
        start = time.perf_counter()
        sheet = Image.new("1", (width * 10, height * 12))
        for frame in range(120):
            sheet.paste(radar_3d.rasterize(kind, frame, width, height), ((frame % 10) * width, (frame // 10) * height))
        sheet.save(radar_3d.ASSET.parent.parent / f"views-{kind}{suffix}.png", optimize=True)
        print(f"{kind}: 120 views in {time.perf_counter() - start:.2f}s", flush=True)
