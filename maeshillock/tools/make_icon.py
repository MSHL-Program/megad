"""Draws icon.ico and assets/mark*.png: a green maesil (green plum) with a keyhole. Needs Pillow."""

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
PLUM = (134, 196, 107, 255)
PLUM_DARK = (98, 160, 78, 255)
LEAF = (64, 128, 60, 255)
STEM = (110, 80, 50, 255)
HOLE = (16, 22, 18, 255)
BG = (22, 26, 31, 255)


def draw(size: int, bg: bool = True) -> Image.Image:
    s = size * 4
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if bg:
        d.rounded_rectangle((0, 0, s - 1, s - 1), radius=s * 0.22, fill=BG)
    # fruit: two overlapping circles give the slight crease of a maesil
    box = (s * 0.14, s * 0.24, s * 0.86, s * 0.92)
    d.ellipse(box, fill=PLUM)
    d.ellipse((s * 0.14, s * 0.24, s * 0.58, s * 0.92), fill=PLUM_DARK)
    d.ellipse((s * 0.20, s * 0.24, s * 0.86, s * 0.92), fill=PLUM)
    # stem + leaf
    d.line((s * 0.50, s * 0.28, s * 0.53, s * 0.12), fill=STEM, width=max(2, int(s * 0.035)))
    d.ellipse((s * 0.54, s * 0.07, s * 0.80, s * 0.20), fill=LEAF)
    # keyhole
    cx, cy, r = s * 0.52, s * 0.52, s * 0.085
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=HOLE)
    d.polygon([(cx - r * 0.55, cy + r * 0.3), (cx + r * 0.55, cy + r * 0.3),
               (cx + r * 0.85, cy + r * 2.7), (cx - r * 0.85, cy + r * 2.7)], fill=HOLE)
    return im.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    (ROOT / "assets").mkdir(exist_ok=True)
    draw(256).save(ROOT / "icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    draw(36).save(ROOT / "assets" / "mark_small.png")
    draw(512, bg=False).save(ROOT / "assets" / "mark.png")
    print("icon.ico, assets/mark_small.png, assets/mark.png")
