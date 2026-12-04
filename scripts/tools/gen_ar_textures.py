#!/usr/bin/env python3
"""Generate wave-1 Arabic textures (standalone banners/buttons) from localization/en/Textures.

Output goes to localization/ar/Textures/<same path> with the exact same pixel size.
Needs Pillow built with libraqm (Arabic shaping + RTL). No other dependencies.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "localization" / "en" / "Textures"
DST = ROOT / "localization" / "ar" / "Textures"
FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",
    str(ROOT / "localization" / "ar" / "Fonts" / "Arabic.ttf"),
)
FONT_PATH = next((p for p in FONT_CANDIDATES if Path(p).is_file()), None)
if FONT_PATH is None:
    sys.exit("no Arabic font found")

RED = (236, 14, 14, 255)
BLACK = (0, 0, 0, 255)


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_PATH, size)


def text_layer(text, target_w, target_h, fill, stroke=0, stroke_fill=BLACK, shadow=0, shadow_fill=(0, 0, 0, 150)):
    """Render RTL Arabic text fitted into target_w x target_h; returns a tight RGBA layer."""
    best = None
    lo, hi = 4, 400
    while lo <= hi:
        mid = (lo + hi) // 2
        f = font(mid)
        probe = ImageDraw.Draw(Image.new("L", (1, 1)))
        l, t, r, b = probe.multiline_textbbox(
            (0, 0), text, font=f, direction="rtl", language="ar", stroke_width=stroke, align="center", spacing=2
        )
        if r - l + shadow <= target_w and b - t + shadow <= target_h:
            best = (mid, l, t, r, b)
            lo = mid + 1
        else:
            hi = mid - 1
    if best is None:
        best = (4, 0, 0, target_w, target_h)
    size, l, t, r, b = best
    l, t, r, b = math.floor(l), math.floor(t), math.ceil(r), math.ceil(b)
    f = font(size)
    pad = stroke + shadow + 2
    w, h = r - l + 2 * pad, b - t + 2 * pad
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    xy = (pad - l, pad - t)
    kw = dict(font=f, direction="rtl", language="ar", align="center", spacing=2)
    if shadow:
        d.multiline_text((xy[0] + shadow, xy[1] + shadow), text, fill=shadow_fill, stroke_width=stroke,
                         stroke_fill=shadow_fill, **kw)
    d.multiline_text(xy, text, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill, **kw)
    return layer


def paste_center(img, layer, cx, cy, angle=0.0):
    if angle:
        layer = layer.rotate(-angle, resample=Image.BICUBIC, expand=True)
    img.alpha_composite(layer, (round(cx - layer.width / 2), round(cy - layer.height / 2)))


def mask_stats(mask):
    """Centroid, tilt angle (deg, clockwise positive in image coords) and extents along/across axis."""
    pts = [(x, y) for y in range(mask.height) for x in range(mask.width) if mask.getpixel((x, y))]
    if not pts:
        return None
    n = len(pts)
    cx = sum(p[0] for p in pts) / n
    cy = sum(p[1] for p in pts) / n
    sxx = sum((p[0] - cx) ** 2 for p in pts)
    sxy = sum((p[0] - cx) * (p[1] - cy) for p in pts)
    ang = math.degrees(math.atan(sxy / sxx)) if sxx else 0.0
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    us = [(p[0] - cx) * ca + (p[1] - cy) * sa for p in pts]
    vs = [-(p[0] - cx) * sa + (p[1] - cy) * ca for p in pts]
    return cx, cy, ang, max(us) - min(us) + 1, max(vs) - min(vs) + 1, ((max(us) + min(us)) / 2, (max(vs) + min(vs)) / 2)


def build_mask(img, rule, box=None, erode=0, grow=1, exclude=None):
    px = img.load()
    m = Image.new("L", img.size, 0)
    mp = m.load()
    x0, y0, x1, y1 = box or (0, 0, img.width, img.height)
    for y in range(max(0, y0), min(img.height, y1)):
        for x in range(max(0, x0), min(img.width, x1)):
            r, g, b, a = px[x, y]
            if exclude and exclude[0] <= x < exclude[2] and exclude[1] <= y < exclude[3]:
                continue
            if a > 200 and rule(r, g, b):
                mp[x, y] = 255
    if erode:
        interior = img.getchannel("A").point(lambda v: 255 if v > 200 else 0).filter(ImageFilter.MinFilter(erode * 2 + 1))
        m = ImageChops.multiply(m, interior)
    return m, (m.filter(ImageFilter.MaxFilter(grow * 2 + 1)) if grow else m)


def erase(img, mask):
    """Fill masked pixels by peeling inwards from known neighbours, then lightly smooth."""
    px = img.load()
    mp = mask.load()
    todo = {(x, y) for y in range(img.height) for x in range(img.width) if mp[x, y]}
    while todo:
        done = {}
        for (x, y) in todo:
            acc = [0, 0, 0]
            n = 0
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    q = (x + dx, y + dy)
                    if (dx or dy) and 0 <= q[0] < img.width and 0 <= q[1] < img.height and q not in todo:
                        p = px[q]
                        if p[3] > 200:
                            acc[0] += p[0]; acc[1] += p[1]; acc[2] += p[2]
                            n += 1
            if n:
                done[(x, y)] = (acc[0] // n, acc[1] // n, acc[2] // n, 255)
        if not done:
            break
        for q, c in done.items():
            px[q] = c
            todo.discard(q)
    blurred = img.filter(ImageFilter.GaussianBlur(1.2))
    img.paste(blurred, (0, 0), mask.filter(ImageFilter.MaxFilter(3)))


def lum(r, g, b):
    return 0.299 * r + 0.587 * g + 0.114 * b


def opaque_median(img):
    vals = [p[:3] for p in img.getdata() if p[3] > 200]
    return tuple(sorted(v[i] for v in vals)[len(vals) // 2] for i in range(3)) + (255,)


# ---- jobs -----------------------------------------------------------------

def banner(rel, text, stroke, shadow, inflate=1.0, hfull=0.0):
    img = Image.open(SRC / rel).convert("RGBA")
    l, t, r, b = img.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox()
    w, h = (r - l) * inflate, max((b - t) * inflate, img.height * hfull)
    layer = text_layer(text, w, h, RED, stroke=stroke, shadow=shadow)
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    paste_center(out, layer, (l + r) / 2, (t + b) / 2)
    return out


def plain_text(rel, text, shadow=0):
    img = Image.open(SRC / rel).convert("RGBA")
    l, t, r, b = img.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox()
    fill = opaque_median(img)
    layer = text_layer(text, r - l, b - t, fill, shadow=shadow)
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    paste_center(out, layer, (l + r) / 2, (t + b) / 2)
    return out


def retext(rel, text, rule, box=None, erode=0, grow=1, fill=(10, 10, 16, 255), stroke=0, stroke_fill=BLACK,
           fit=0.94, max_h=None, angle=None, hscale=1.0, exclude=None):
    img = Image.open(SRC / rel).convert("RGBA")
    core, wide = build_mask(img, rule, box, erode, grow, exclude=exclude)
    st = mask_stats(core)
    if st is None:
        raise RuntimeError(f"no text pixels found in {rel}")
    cx, cy, ang, w, h, (mu, mv) = st
    if angle is not None:
        ang = angle
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    # center in image coordinates of the text extents
    ccx, ccy = cx + mu * ca - mv * sa, cy + mu * sa + mv * ca
    erase(img, wide)
    th = h * fit * hscale if max_h is None else min(h * fit * hscale, max_h)
    layer = text_layer(text, w * fit, th, fill, stroke=stroke, stroke_fill=stroke_fill)
    paste_center(img, layer, ccx, ccy, ang)
    return img


def dark(r, g, b):
    return lum(r, g, b) < 48


def jobs():
    J = {}
    for name, text in (("StartReady", "استعد..."), ("StartSet", "تهيأ..."), ("StartPlant", "ازرع!")):
        J[f"Game/{name}.png"] = lambda n=name, t=text: banner(f"Game/{n}.png", t, stroke=5, shadow=4)
    J["Game/FinalWave.png"] = lambda: banner("Game/FinalWave.png", "الموجة الأخيرة!", stroke=3, shadow=3)
    J["Game/HugeWave.png"] = lambda: banner("Game/HugeWave.png", "موجة ضخمة قادمة!", stroke=2, shadow=2, hfull=0.9)

    def flag():
        img = Image.open(SRC / "Game/FlagMeterLevelProgress.png").convert("RGBA")
        core, wide = build_mask(img, lambda r, g, b: lum(r, g, b) < 110, box=(4, 3, img.width - 4, img.height - 3))
        st = mask_stats(core)
        cx, cy, _, w, h, _ = st
        ink = min((img.getpixel((x, y)) for y in range(img.height) for x in range(img.width)
                   if core.getpixel((x, y))), key=lambda p: lum(*p[:3]))
        erase(img, wide)
        layer = text_layer("المرحلة", img.width - 12, img.height - 3, ink)
        paste_center(img, layer, img.width / 2, img.height / 2)
        return img
    J["Game/FlagMeterLevelProgress.png"] = flag

    for v in ("1", "2"):
        J[f"Menu/SelectorScreen_Help{v}.png"] = lambda v=v: plain_text(f"Menu/SelectorScreen_Help{v}.png", "مساعدة")
        J[f"Menu/SelectorScreen_Options{v}.png"] = lambda v=v: plain_text(f"Menu/SelectorScreen_Options{v}.png", "خيارات")
        J[f"Menu/SelectorScreen_Quit{v}.png"] = lambda v=v: plain_text(f"Menu/SelectorScreen_Quit{v}.png", "خروج")

    plaques = {
        "Challenge": "التحدي",
        "Challenges": "الألغاز",
        "Vasebreaker": "البقاء",
    }
    for key, text in plaques.items():
        for kind in ("button", "highlight"):
            for rel in (f"Menu/SelectorScreen_{key}_{kind}.png", f"Menu/SelectorScreen_{key.lower()}_{kind}.png"):
                if (SRC / rel).is_file():
                    J[rel] = lambda rel=rel, t=text: retext(rel, t, dark, erode=6, grow=2, fit=0.92)

    for kind in ("button", "highlight"):
        rel = f"Menu/SelectorScreen_Adventure_{kind}.png"

        def adv(rel=rel):
            img = retext(rel, "المغامرة", lambda r, g, b: dark(r, g, b), erode=6, grow=2, fit=0.92, exclude=(95, 80, 200, 112))
            return img
        img_w = 332
        J[rel] = adv

    # LEVEL sub-label on the Adventure plaque: light letters on a black plate.
    def adv_level(img):
        core, wide = build_mask(img, lambda r, g, b: lum(r, g, b) > 150, box=(100, 82, 152, 104))
        st = mask_stats(core)
        if st is None:
            return img
        cx, cy, ang, w, h, (mu, mv) = st
        ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        erase(img, wide)
        layer = text_layer("المرحلة", w, h, (240, 240, 240, 255))
        paste_center(img, layer, cx + mu * ca - mv * sa, cy + mu * sa + mv * ca, ang)
        return img
    for kind in ("button", "highlight"):
        rel = f"Menu/SelectorScreen_Adventure_{kind}.png"
        J[rel] = lambda f=J[rel]: adv_level(f())

    wood_green = lambda r, g, b: g > 130 and g > r + 25 and g > b + 40
    J["Menu/SelectorScreen_WoodSign1.png"] = lambda: retext(
        "Menu/SelectorScreen_WoodSign1.png", "مرحباً بعودتك", wood_green, grow=2,
        fill=(120, 235, 30, 255), stroke=1, stroke_fill=(20, 40, 5, 255), fit=0.95, hscale=1.8)
    for rel in ("Menu/SelectorScreen_WoodSign2.png", "Menu/SelectorScreen_WoodSign2_press.png"):
        J[rel] = lambda rel=rel: retext(
            rel, "لست أنت؟ انقر هنا", lambda r, g, b: (g > 130 and g > r + 15 and g > b + 40) or lum(r, g, b) > 205,
            grow=1, fill=(150, 235, 40, 255), stroke=1, stroke_fill=(30, 45, 5, 255), fit=0.95, hscale=1.7)

    for rel in ("Menu/SelectorScreen_Almanac.png", "Menu/SelectorScreen_AlmanacHighlight.png"):
        J[rel] = lambda rel=rel: retext(
            rel, "الموسوعة", lambda r, g, b: r < 100 and g < 190 and b < 110 and g > r + 20,
            box=(20, 20, 78, 58), grow=1, fill=(20, 110, 25, 255), fit=0.95)
    for rel in ("Menu/SelectorScreen_ZenGarden.png", "Menu/SelectorScreen_ZenGardenHighlight.png"):
        J[rel] = lambda rel=rel: retext(
            rel, "حديقة\nالزن", lambda r, g, b: lum(r, g, b) > 205, box=(55, 70, 135, 135), grow=2,
            fill=(255, 255, 240, 255), stroke=1, stroke_fill=(10, 50, 40, 255), fit=0.95)
    return J


def main() -> int:
    only = sys.argv[1:]
    for rel, fn in jobs().items():
        if only and not any(o in rel for o in only):
            continue
        out = fn()
        src_size = Image.open(SRC / rel).size
        assert out.size == src_size, (rel, out.size, src_size)
        target = DST / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        out.save(target, optimize=True)
        print("ok", rel, f"{out.width}x{out.height}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
