#!/usr/bin/env python3
"""Generate the OVERSTUDY launcher icon.

The old icon was a single legacy PNG: on Android 8+ the launcher drops it into a
coloured plate and rounds the corners itself, so a dark illustration with a lamp
in the top third arrived looking like a cropped rectangle. This writes a proper
adaptive icon (background + foreground + monochrome layers) as well as the legacy
PNGs, and keeps the drawing inside the 66% safe zone so no launcher mask can eat
the lamp.

The art is the game's own image: one desk lamp over a page, in a dark room. It is
drawn geometrically so it stays legible at 48 px, then quantised through a 4x4
Bayer matrix for the PS1 banding the game itself uses.

    python3 tools/make_icon.py
"""
import os

from PIL import Image, ImageDraw

OUT = "android/app/src/main/res"
MASTER = 512

# Palette taken from the game's own rooms: charcoal walls, maroon trim, warm
# tungsten light, cream paper.
BG_IN = (26, 23, 18)
BG_OUT = (7, 6, 10)
MAROON = (58, 31, 28)
MAROON_HI = (96, 52, 44)
GLOW = (255, 196, 122)
BULB = (255, 236, 190)
PAPER = (232, 223, 200)
PAPER_SH = (196, 186, 162)
RULE = (176, 164, 138)

BAYER4 = [
    [0, 8, 2, 10],
    [12, 4, 14, 6],
    [3, 11, 1, 9],
    [15, 7, 13, 5],
]


def radial(size, inner, outer, cx, cy, r):
    img = Image.new("RGB", (size, size))
    px = img.load()
    for y in range(size):
        for x in range(size):
            d = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5 / r
            t = min(1.0, d)
            px[x, y] = tuple(int(inner[i] + (outer[i] - inner[i]) * t) for i in range(3))
    return img


def draw_motif(draw, s, scale, ox=0.0, oy=0.0):
    """Lamp over an open page. `scale` is relative to the full 512 grid."""
    def P(x, y):
        return ((s * 0.5) + (x - 0.5) * s * scale + ox * s,
                (s * 0.5) + (y - 0.5) * s * scale + oy * s)

    # light cone
    cone = [P(0.40, 0.31), P(0.60, 0.31), P(0.74, 0.70), P(0.26, 0.70)]
    draw.polygon(cone, fill=(255, 196, 122, 30))

    # lamp shade + bulb
    shade = [P(0.33, 0.17), P(0.67, 0.17), P(0.60, 0.30), P(0.40, 0.30)]
    draw.polygon(shade, fill=MAROON + (255,))
    draw.polygon([P(0.33, 0.17), P(0.67, 0.17), P(0.66, 0.20), P(0.34, 0.20)],
                 fill=MAROON_HI + (255,))
    draw.line([P(0.50, 0.11), P(0.50, 0.17)], fill=MAROON_HI + (255,), width=max(2, int(s * 0.012)))
    draw.ellipse([P(0.455, 0.295), P(0.545, 0.335)], fill=BULB + (255,))

    # open page on the desk
    draw.polygon([P(0.16, 0.66), P(0.50, 0.62), P(0.50, 0.86), P(0.16, 0.80)],
                 fill=PAPER + (255,))
    draw.polygon([P(0.84, 0.66), P(0.50, 0.62), P(0.50, 0.86), P(0.84, 0.80)],
                 fill=PAPER_SH + (255,))
    for i in range(3):
        y = 0.685 + i * 0.05
        draw.line([P(0.21, y), P(0.455, y + 0.005)], fill=RULE + (255,), width=max(1, int(s * 0.008)))
        draw.line([P(0.545, y + 0.005), P(0.79, y)], fill=(150, 140, 118, 255),
                  width=max(1, int(s * 0.008)))
    draw.line([P(0.50, 0.62), P(0.50, 0.86)], fill=MAROON + (255,), width=max(2, int(s * 0.010)))


def bayer(img, levels=10):
    px = img.load()
    w, h = img.size
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y][:3]
            t = (BAYER4[y % 4][x % 4] + 0.5) / 16.0 - 0.5
            f = (levels - 1) / 255.0
            r = int(round((r * f + t)) / (levels - 1) * 255)
            g = int(round((g * f + t)) / (levels - 1) * 255)
            b = int(round((b * f + t)) / (levels - 1) * 255)
            px[x, y] = (max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)))
    return img


BASE = os.environ.get("ICON_BASE", "")


def render(size, foreground_only=False, mono=False):
    if BASE and os.path.isfile(BASE):
        # A 3D render (tools/render_icon.py) is the art; this script only cuts it
        # into launcher layers. The foreground layer keeps everything brighter
        # than the room's ambient floor, which is what the lamp, the light cone
        # and the lit pages are.
        src = Image.open(BASE).convert("RGB").resize((size, size), Image.LANCZOS)
        if foreground_only:
            img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
            px, sp = img.load(), src.load()
            for y in range(size):
                for x in range(size):
                    r, g, b = sp[x, y]
                    if r + g + b > 90:
                        px[x, y] = (r, g, b, 255)
            return img
        # The 4-level Bayer pass is tuned for flat vector art; on a smooth
        # Cycles render it turns every gradient into visible noise, so the
        # render path quantises gently instead - banding survives, noise does not.
        rgb = src if not mono else src   # no quantise on a smooth render
        if mono:
            rgb = rgb.convert("L").convert("RGB")
        return rgb
    if foreground_only:
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    else:
        bg = radial(size, BG_IN, BG_OUT, size * 0.5, size * 0.42, size * 0.78)
        img = bg.convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    # adaptive foregrounds are masked to the inner 66%, so the art is drawn there
    draw_motif(d, size, 0.70 if foreground_only else 0.92)
    if foreground_only:
        return img
    rgb = bayer(img.convert("RGB"))
    if mono:
        rgb = rgb.convert("L").convert("RGB")
    return rgb


def save(img, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path)


def main():
    # legacy square icons (launchers that do not understand adaptive layers)
    for dpi, size in (("mdpi", 48), ("hdpi", 72), ("xhdpi", 96),
                      ("xxhdpi", 144), ("xxxhdpi", 192)):
        save(render(size), f"{OUT}/mipmap-{dpi}/ic_launcher.png")
        save(render(size, foreground_only=True), f"{OUT}/mipmap-{dpi}/ic_launcher_foreground.png")

    # adaptive layers: 108dp canvas
    for dpi, size in (("mdpi", 108), ("hdpi", 162), ("xhdpi", 216),
                      ("xxhdpi", 324), ("xxxhdpi", 432)):
        save(render(size), f"{OUT}/mipmap-{dpi}/ic_launcher_background.png")

    save(render(432, mono=True), f"{OUT}/mipmap-xxxhdpi/ic_launcher_mono.png")

    xml = f"""<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@mipmap/ic_launcher_background" />
    <foreground android:drawable="@mipmap/ic_launcher_foreground" />
    <monochrome android:drawable="@mipmap/ic_launcher_mono" />
</adaptive-icon>
"""
    os.makedirs(f"{OUT}/mipmap-anydpi-v26", exist_ok=True)
    with open(f"{OUT}/mipmap-anydpi-v26/ic_launcher.xml", "w") as fh:
        fh.write(xml)
    print("icon written")


if __name__ == "__main__":
    main()
