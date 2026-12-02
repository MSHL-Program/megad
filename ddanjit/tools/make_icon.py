"""Draws icon.ico and assets/mark_small.png (a timer with a slash-free '0'). Needs Pillow."""

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ACCENT = (255, 138, 61, 255)
DARK = (22, 26, 31, 255)


def draw(size: int) -> Image.Image:
    s = size * 4
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, s - 1, s - 1), radius=s * 0.22, fill=DARK)
    pad = s * 0.17
    w = max(2, int(s * 0.1))
    d.ellipse((pad, pad + s * 0.04, s - pad, s - pad + s * 0.04), outline=ACCENT, width=w)
    d.rounded_rectangle((s * 0.42, s * 0.06, s * 0.58, s * 0.15), radius=s * 0.03, fill=ACCENT)
    cx, cy = s / 2, s / 2 + s * 0.04
    d.pieslice((cx - s * 0.22, cy - s * 0.22, cx + s * 0.22, cy + s * 0.22), -90, 60, fill=ACCENT)
    return im.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    (ROOT / "assets").mkdir(exist_ok=True)
    big = draw(256)
    big.save(ROOT / "icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    draw(36).save(ROOT / "assets" / "mark_small.png")
    draw(512).save(ROOT / "assets" / "mark.png")
    print("icon.ico, assets/mark_small.png, assets/mark.png")
