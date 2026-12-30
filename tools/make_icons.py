"""Regenerates every NetPulse icon from one design: assets/netpulse.ico (app + installer), static/favicon.ico, favicon.svg, icon-180.png.
    pip install pillow && python tools/make_icons.py
"""
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
PTS = [(8, 34), (21, 34), (27, 18), (37, 48), (44, 26), (48, 34), (56, 34)]  # the pulse line, on a 64 x 64 grid

SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#050d08"/>\
<rect x="1.5" y="1.5" width="61" height="61" rx="12.5" fill="none" stroke="#1d5c36" stroke-width="3"/>\
<path d="M{}" fill="none" stroke="#39ff88" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/></svg>
""".format(" L".join(f"{x} {y}" for x, y in PTS))


def draw(size: int) -> Image.Image:
    k = 4  # draw big, then shrink, for smooth edges
    big = size * k
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    u = big / 64
    d.rounded_rectangle([0, 0, big - 1, big - 1], radius=int(14 * u), fill=(5, 13, 8, 255))
    if size >= 32:  # the thin border disappears at tiny sizes, so skip it there
        d.rounded_rectangle([1.5 * u, 1.5 * u, big - 1.5 * u, big - 1.5 * u], radius=int(12.5 * u), outline=(29, 92, 54, 255), width=max(1, int(3 * u)))
    w = int((5 if size >= 32 else 7) * u)  # bolder line when small
    line = [(x * u, y * u) for x, y in PTS]
    d.line(line, fill=(57, 255, 136, 255), width=w, joint="curve")
    for x, y in (line[0], line[-1]):
        d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=(57, 255, 136, 255))
    return im.resize((size, size), Image.LANCZOS)


sizes = [16, 24, 32, 48, 64, 128, 256]
imgs = [draw(s) for s in sizes]
imgs[-1].save(ROOT / "assets" / "netpulse.ico", sizes=[(s, s) for s in sizes], append_images=imgs[:-1])
imgs[-1].save(ROOT / "static" / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)], append_images=[imgs[0], imgs[2], imgs[3]])
draw(180).save(ROOT / "static" / "icon-180.png")
(ROOT / "static" / "favicon.svg").write_text(SVG, encoding="utf-8")
print("icons written")
