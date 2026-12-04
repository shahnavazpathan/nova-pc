"""Generate the Nova app icon (assets/nova.ico + assets/nova.png).

Run from the repo root:  python scripts/make_icon.py
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
SIZE = 1024
ACCENT = (25, 195, 125, 255)
BG = (11, 15, 20, 255)


def render() -> Image.Image:
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle(
        [0, 0, SIZE - 1, SIZE - 1], radius=int(SIZE * 0.22), fill=BG
    )

    # Soft green glow behind the mark.
    glow = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    pad = int(SIZE * 0.24)
    gdraw.ellipse([pad, pad, SIZE - pad, SIZE - pad], fill=(25, 195, 125, 70))
    glow = glow.filter(ImageFilter.GaussianBlur(SIZE * 0.07))
    img.alpha_composite(glow)

    draw = ImageDraw.Draw(img)

    # Ring.
    ring = [int(SIZE * 0.22), int(SIZE * 0.22), int(SIZE * 0.78), int(SIZE * 0.78)]
    draw.ellipse(ring, outline=ACCENT, width=int(SIZE * 0.045))

    # Four-point star (the "nova").
    cx = cy = SIZE / 2
    outer = SIZE * 0.205
    inner = SIZE * 0.052
    points = []
    for i in range(8):
        angle = -math.pi / 2 + i * math.pi / 4
        radius = outer if i % 2 == 0 else inner
        points.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    draw.polygon(points, fill=(245, 255, 250, 255))

    # Small accent spark.
    draw.ellipse(
        [int(SIZE * 0.70), int(SIZE * 0.22), int(SIZE * 0.79), int(SIZE * 0.31)],
        fill=ACCENT,
    )
    return img


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    img = render()
    img.save(ASSETS / "nova.png")
    img.save(
        ASSETS / "nova.ico",
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    favicon = img.resize((64, 64), Image.Resampling.LANCZOS)
    favicon.save(ROOT / "assets" / "www" / "favicon.png")
    print("wrote assets/nova.ico, assets/nova.png, assets/www/favicon.png")


if __name__ == "__main__":
    main()
