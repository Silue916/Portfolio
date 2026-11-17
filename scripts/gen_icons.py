"""Génère favicon.ico et apple-touch-icon.png aux couleurs du portfolio.

Usage : python3 scripts/gen_icons.py
Palette : fond #101210, accent #c1fa78 (thème par défaut du site).
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "static" / "portfolio"
OUT.mkdir(parents=True, exist_ok=True)

BG_TOP = (16, 18, 16)      # #101210
BG_BOTTOM = (28, 36, 26)   # légère teinte verte vers le bas
ACCENT = (193, 250, 120)   # #c1fa78
SIZE = 512
RADIUS = 112


def font_for(px: int):
    for candidate, index in [
        ("/System/Library/Fonts/Menlo.ttc", 1),
        ("/System/Library/Fonts/Helvetica.ttc", 1),
        ("/System/Library/Fonts/Helvetica.ttc", 0),
    ]:
        try:
            return ImageFont.truetype(candidate, px, index=index)
        except OSError:
            continue
    return ImageFont.load_default()


def gradient(size: int) -> Image.Image:
    img = Image.new("RGB", (size, size))
    draw = ImageDraw.Draw(img)
    for y in range(size):
        ratio = y / (size - 1)
        color = tuple(
            round(top + (bottom - top) * ratio)
            for top, bottom in zip(BG_TOP, BG_BOTTOM)
        )
        draw.line([(0, y), (size, y)], fill=color)
    return img


def rounded(img: Image.Image, radius: int) -> Image.Image:
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, img.size[0] - 1, img.size[1] - 1), radius=radius, fill=255
    )
    result = Image.new("RGB", img.size, (0, 0, 0))
    result.paste(img, mask=mask)
    return result


master = gradient(SIZE)
draw = ImageDraw.Draw(master)
draw.rounded_rectangle((0, 0, SIZE - 1, SIZE - 1), radius=RADIUS, fill=None,
                       outline=(43, 52, 40), width=6)

text = "</>"
font = font_for(230)
left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
draw.text(((SIZE - (right - left)) / 2 - left, (SIZE - (bottom - top)) / 2 - top),
          text, font=font, fill=ACCENT)

# favicon.ico : multi-tailles, coins arrondis sur fond opaque
ico = rounded(master, RADIUS)
ico.save(OUT / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])

# apple-touch-icon.png : 180×180, plein (iOS remplit les pixels transparents en noir)
apple = ImageOps.expand(rounded(master, RADIUS).resize((180, 180), Image.LANCZOS),
                        border=0)
apple.save(OUT / "apple-touch-icon.png")
(OUT / "apple-touch-icon-precomposed.png").write_bytes(
    (OUT / "apple-touch-icon.png").read_bytes()
)

print("OK :", *[f"{p.name} ({p.stat().st_size} o)" for p in sorted(OUT.glob('*icon*'))])
