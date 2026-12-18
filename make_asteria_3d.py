#!/usr/bin/env python3
"""ASTERIA DENTAL — «Цирконий коронка», 3D-стикеры и современная анимация.

1080x1920 (9:16), 30 fps, 20 с, H.264 + AAC.

    python3 make_asteria_3d.py                → out/asteria_cirkoniy_3d.mp4
    python3 make_asteria_3d.py preview 2 6 10 → out/preview_*.png

3D-стикеры рисуются процедурно: форма → карта высот → освещение (диффуз +
блик) → белая «вырубка» стикера с тенью. Тексты — в блоке НАСТРОЙКИ.
"""
import math
import os
import subprocess
import sys
import wave
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

# ============================ НАСТРОЙКИ ============================
CITY = "Шымкент қаласы"
ADDRESS = "Жангелдин көшесі, 9а"
PHONE = ""                      # например "+7 700 000 00 00" — пусто = не показывать

HOOK = [["Тісіңіз"], ["бұзылды", "ма?"]]
HOOK_SUB = "Күлкіңізді қайтарамыз!"
TITLE = [["Цирконий"], ["коронка"]]
TITLE_SUB = "Ақ. Мықты. Табиғи."
BENEFITS_TITLE = "Артықшылықтары"
BENEFITS = [  # (иконка, текст)
    ("shield", "Металсыз — аллергия тудырмайды"),
    ("tooth", "Түсі өз тісіңізден айырмашылықсыз"),
    ("gem", "Шайнағанда өте берік"),
    ("star", "Жылдар бойы түсі өзгермейді"),
]
PRICE_LABEL = "Арнайы баға"
PRODUCT = "Цирконий коронка"
OLD_PRICE = "80 000 ₸"
NEW_PRICE = "49 990 ₸"
PRICE_NOTE = "Сапалы әрі қолжетімді"
CTA_BUTTON = "ЖАЗЫЛЫҢЫЗ"
CTA_NOTE = "Әдемі күлкі осыдан басталады"
OUT_NAME = "asteria_cirkoniy_3d.mp4"
# ===================================================================

W, H, FPS, DUR = 1080, 1920, 30, 20.0
T = [0.0, 3.5, 8.0, 12.6, 16.0, DUR]          # начала сцен
ROOT = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(ROOT, "fonts", "Geologica.ttf")
OUT_DIR = os.path.join(ROOT, "out")

NAVY = (9, 20, 48)
WHITE = (255, 255, 255)
SOFT = (200, 214, 240)
GOLD = (240, 192, 84)
GOLD_TOP, GOLD_BOT = (255, 238, 172), (236, 164, 52)
RED = (240, 70, 88)
BLUE = (88, 168, 255)
GREEN = (44, 196, 132)
PINK = (255, 96, 146)


# ============================= easing ==============================
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def prog(t, a, d):
    return clamp((t - a) / d)


def ease_out(t):
    t = clamp(t)
    return 1 - (1 - t) ** 3


def ease_in(t):
    t = clamp(t)
    return t * t


def ease_io(t):
    t = clamp(t)
    return 4 * t ** 3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def spring(p, k=7.0, f=11.0):
    """0 → 1 с упругим перелётом (как в современных моушн-пресетах)."""
    if p <= 0:
        return 0.0
    return 1 - math.exp(-k * p) * math.cos(f * p)


# ============================== fonts ==============================
_fonts = {}


def font(size, weight="Bold"):
    k = (size, weight)
    if k not in _fonts:
        f = ImageFont.truetype(FONT, size)
        f.set_variation_by_name(weight)
        _fonts[k] = f
    return _fonts[k]


def blur(im, r):
    return im.filter(ImageFilter.GaussianBlur(r))


# ========================= 3D-шейдинг формы ========================
LIGHT = np.array([-0.45, -0.62, 0.64])
LIGHT /= np.linalg.norm(LIGHT)
HALF = LIGHT + np.array([0, 0, 1.0])
HALF /= np.linalg.norm(HALF)


def _box(a, r, axis):
    if r < 1:
        return a
    c = np.cumsum(np.pad(a, [(r + 1, r) if i == axis else (0, 0) for i in range(2)], mode="edge"), axis=axis)
    hi = np.take(c, np.arange(2 * r + 1, c.shape[axis]), axis=axis)
    lo = np.take(c, np.arange(0, c.shape[axis] - 2 * r - 1), axis=axis)
    return (hi - lo) / (2 * r + 1)


def fblur(a, sigma):
    """Гауссово размытие во float (без 8-битных «ступенек»)."""
    r = max(1, int(round(sigma * 0.95)))
    for _ in range(3):
        a = _box(_box(a, r, 0), r, 1)
    return a


def shade(mask, base, depth=1.0, soft=None, amb=0.46, spec_k=0.9, spec_pow=26, bounce=(110, 150, 255)):
    """Маска (L) → «надутый» 3D-объект с освещением (RGBA)."""
    w, h = mask.size
    soft = soft or max(3.0, min(w, h) * 0.09)
    m = np.asarray(mask, np.float32) / 255
    hg = fblur(m.astype(np.float64), soft)
    hg = np.clip(hg, 0, 1) ** 0.55 * soft * 1.5 * depth
    gy, gx = np.gradient(hg)
    n = np.sqrt(gx * gx + gy * gy + 1)
    nx, ny, nz = -gx / n, -gy / n, 1 / n
    diff = np.clip(nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2], 0, 1)
    spec = np.clip(nx * HALF[0] + ny * HALF[1] + nz * HALF[2], 0, 1) ** spec_pow
    rim = np.clip(ny, 0, 1) * (1 - nz)
    b = np.array(base, np.float32)
    col = (b * (amb + (1 - amb) * diff)[..., None] + 255 * spec_k * spec[..., None]
           + np.array(bounce, np.float32) * 0.35 * rim[..., None])
    rgba = np.dstack([np.clip(col, 0, 255), m * 255]).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA")


def roundify(mask, r):
    return blur(mask, r).point(lambda v: 0 if v < 96 else 255 if v > 160 else int((v - 96) * 255 / 64))


def sticker(obj, b):
    """Белая вырубка стикера + мягкая тень."""
    a = obj.getchannel("A")
    dil = blur(blur(a, b).point(lambda v: min(255, v * 4)), 1.2)
    border = shade(dil, (255, 255, 255), depth=0.35, soft=b * 1.1, amb=0.8, spec_k=0.25, spec_pow=18,
                   bounce=(170, 190, 255))
    sh = Image.new("RGBA", obj.size, (4, 8, 28, 0))
    sh.putalpha(blur(dil, b * 1.4).point(lambda v: int(v * 0.5)))
    sh = ImageChops.offset(sh, 0, int(b * 1.1))
    out = Image.new("RGBA", obj.size, (0, 0, 0, 0))
    out.alpha_composite(sh)
    out.alpha_composite(border)
    out.alpha_composite(obj)
    return out


def drop_shadow(obj, r, dy):
    sh = Image.new("RGBA", obj.size, (4, 8, 28, 0))
    sh.putalpha(blur(obj.getchannel("A"), r).point(lambda v: int(v * 0.5)))
    out = Image.new("RGBA", obj.size, (0, 0, 0, 0))
    out.alpha_composite(ImageChops.offset(sh, 0, dy))
    out.alpha_composite(obj)
    return out


SS = 2  # суперсэмплинг стикеров


def build(w, h, draw_fn, base, details=None, border=12, depth=1.0, pad=None, **kw):
    pad = pad if pad is not None else int(border * 3 + 16)
    cw, ch = (w + 2 * pad) * SS, (h + 2 * pad) * SS
    mask = Image.new("L", (cw, ch), 0)
    box = (pad * SS, pad * SS, w * SS, h * SS)
    draw_fn(ImageDraw.Draw(mask), *box, mask)
    obj = shade(mask, base, depth, **kw)
    if details:
        details(obj, *box)
    out = sticker(obj, border * SS) if border else drop_shadow(obj, 10 * SS, 8 * SS)
    return out.resize((cw // SS, ch // SS), Image.LANCZOS)


def overlay(obj, draw_fn, base, depth=0.7, **kw):
    """Дорисовать на объекте ещё одну объёмную деталь (глаза, галочку…)."""
    m = Image.new("L", obj.size, 0)
    draw_fn(ImageDraw.Draw(m), m)
    obj.alpha_composite(shade(m, base, depth, **kw))


def catmull(pts, w, h, ox, oy, n=14):
    P = [(ox + x * w, oy + y * h) for x, y in pts]
    out, m = [], len(P)
    for i in range(m):
        p0, p1, p2, p3 = P[i - 1], P[i], P[(i + 1) % m], P[(i + 2) % m]
        for s in range(n):
            u = s / n
            out.append(tuple(0.5 * (2 * p1[k] + (-p0[k] + p2[k]) * u
                                    + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * u * u
                                    + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * u ** 3) for k in range(2)))
    return out


# ============================ стикеры ==============================
TOOTH_PTS = [(0.06, 0.28), (0.15, 0.06), (0.32, 0.11), (0.50, 0.05), (0.68, 0.11), (0.85, 0.06),
             (0.94, 0.28), (0.91, 0.52), (0.86, 0.80), (0.79, 0.98), (0.68, 0.95), (0.61, 0.70),
             (0.50, 0.64), (0.39, 0.70), (0.32, 0.95), (0.21, 0.98), (0.14, 0.80), (0.09, 0.52)]
TW0, TH0 = 380, 450


def tooth_shape(d, ox, oy, w, h, m):
    d.polygon(catmull(TOOTH_PTS, w, h, ox, oy), fill=255)


def ell(d, cx, cy, rx, ry, fill=255):
    d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=fill)


def eyes(obj, ox, oy, w, h, sad=False):
    for ex in (0.37, 0.63):
        cx, cy = ox + ex * w, oy + 0.29 * h
        overlay(obj, lambda d, m: ell(d, cx, cy, 0.052 * w, 0.064 * h), (34, 28, 58), 0.6, spec_k=0.6)
        dd = ImageDraw.Draw(obj)
        ell(dd, cx - 0.018 * w, cy - 0.024 * h, 0.017 * w, 0.017 * w, (255, 255, 255, 255))
        ell(dd, cx + 0.017 * w, cy + 0.02 * h, 0.008 * w, 0.008 * w, (255, 255, 255, 230))
        if sad:  # брови «домиком»
            s = 1 if ex < 0.5 else -1
            dd.line([(cx - s * 0.07 * w, cy - 0.085 * h), (cx + s * 0.04 * w, cy - 0.115 * h)],
                    fill=(70, 50, 40, 255), width=int(0.024 * w))


def blush(obj, ox, oy, w, h):
    m = Image.new("L", obj.size, 0)
    d = ImageDraw.Draw(m)
    for bx in (0.25, 0.75):
        ell(d, ox + bx * w, oy + 0.39 * h, 0.06 * w, 0.03 * h, 150)
    m = ImageChops.multiply(blur(m, 0.02 * w), obj.getchannel("A"))
    p = Image.new("RGBA", obj.size, (255, 120, 150, 0))
    p.putalpha(m)
    obj.alpha_composite(p)


def happy_face(obj, ox, oy, w, h):
    blush(obj, ox, oy, w, h)
    eyes(obj, ox, oy, w, h)
    cx, my = ox + 0.5 * w, oy + 0.375 * h
    mouth = Image.new("L", obj.size, 0)
    ell(ImageDraw.Draw(mouth), cx, my, 0.115 * w, 0.075 * h)
    ImageDraw.Draw(mouth).rectangle((0, 0, obj.width, my), fill=0)
    mo = shade(mouth, (70, 24, 44), 0.5, spec_k=0.3)
    tongue = Image.new("L", obj.size, 0)
    ell(ImageDraw.Draw(tongue), cx, my + 0.075 * h, 0.07 * w, 0.04 * h)
    tg = shade(ImageChops.multiply(tongue, mouth), (255, 110, 130), 0.4, spec_k=0.3)
    obj.alpha_composite(mo)
    obj.alpha_composite(tg)


def sad_face(obj, ox, oy, w, h):
    # кариес + трещина
    overlay(obj, lambda d, m: ell(d, ox + 0.70 * w, oy + 0.15 * h, 0.075 * w, 0.055 * h), (92, 58, 30), 0.5,
            spec_k=0.25, amb=0.6)
    overlay(obj, lambda d, m: ell(d, ox + 0.705 * w, oy + 0.155 * h, 0.04 * w, 0.03 * h), (48, 30, 16), 0.4,
            spec_k=0.15, amb=0.7)
    ImageDraw.Draw(obj).line([(ox + 0.24 * w, oy + 0.1 * h), (ox + 0.29 * w, oy + 0.17 * h),
                              (ox + 0.25 * w, oy + 0.24 * h)], fill=(150, 112, 60, 255), width=int(0.014 * w))
    eyes(obj, ox, oy, w, h, sad=True)
    cx, my = ox + 0.5 * w, oy + 0.42 * h
    ImageDraw.Draw(obj).arc((cx - 0.09 * w, my - 0.01 * h, cx + 0.09 * w, my + 0.1 * h), 200, 340,
                            fill=(70, 40, 40, 255), width=int(0.022 * w))
    # слеза

    def tear(d, m):
        tx, ty, r = ox + 0.30 * w, oy + 0.40 * h, 0.035 * w
        ell(d, tx, ty, r, r)
        d.polygon([(tx - r * 0.92, ty - r * 0.35), (tx + r * 0.92, ty - r * 0.35), (tx, ty - r * 2.4)], fill=255)
    overlay(obj, tear, BLUE, 0.8, spec_k=1.0)


def crown_shape(d, ox, oy, w, h, m):
    tooth_shape(d, ox, oy, w, h, m)
    d.rectangle((0, oy + 0.53 * h, m.width, m.height), fill=0)
    m.paste(roundify(m, 0.012 * w))


def star_pts(cx, cy, r, k=0.36, n=4):
    pts = []
    for i in range(2 * n):
        rr = r if i % 2 == 0 else r * k
        a = -math.pi / 2 + i * math.pi / n
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return pts


def star_shape(d, ox, oy, w, h, m):
    d.polygon(star_pts(ox + w / 2, oy + h / 2, w / 2, 0.36), fill=255)
    m.paste(roundify(m, 0.03 * w))


def shield_shape(d, ox, oy, w, h, m):
    d.polygon(catmull([(0.5, 0.02), (0.82, 0.12), (0.98, 0.14), (0.94, 0.55), (0.5, 0.98), (0.06, 0.55),
                       (0.02, 0.14), (0.18, 0.12)], w, h, ox, oy), fill=255)


def check_detail(obj, ox, oy, w, h):
    overlay(obj, lambda d, m: d.line([(ox + 0.27 * w, oy + 0.50 * h), (ox + 0.44 * w, oy + 0.66 * h),
                                      (ox + 0.74 * w, oy + 0.32 * h)], fill=255, width=int(0.13 * w),
                                     joint="curve"), (255, 255, 255), 0.6, amb=0.75)


def gem_shape(d, ox, oy, w, h, m):
    d.polygon([(ox + 0.24 * w, oy + 0.04 * h), (ox + 0.76 * w, oy + 0.04 * h), (ox + w, oy + 0.34 * h),
               (ox + 0.5 * w, oy + h), (ox, oy + 0.34 * h)], fill=255)
    m.paste(roundify(m, 0.03 * w))


def gem_detail(obj, ox, oy, w, h):
    d = ImageDraw.Draw(obj)
    c = (255, 255, 255, 120)
    lw = max(2, int(0.025 * w))
    y1 = oy + 0.34 * h
    d.line([(ox + 0.04 * w, y1), (ox + 0.96 * w, y1)], fill=c, width=lw)
    for a, b in [(0.24, 0.36), (0.76, 0.64), (0.5, 0.36), (0.5, 0.64)]:
        d.line([(ox + a * w, oy + (0.06 if a in (0.24, 0.76) else 0.06) * h), (ox + b * w, y1)], fill=c, width=lw)
    for a in (0.36, 0.64):
        d.line([(ox + a * w, y1), (ox + 0.5 * w, oy + 0.96 * h)], fill=c, width=lw)


def tag_shape(d, ox, oy, w, h, m):
    d.polygon([(ox + 0.3 * w, oy), (ox + w, oy), (ox + w, oy + h), (ox + 0.3 * w, oy + h), (ox, oy + 0.5 * h)],
              fill=255)
    m.paste(roundify(m, 0.04 * h))
    ell(ImageDraw.Draw(m), ox + 0.2 * w, oy + 0.5 * h, 0.075 * h, 0.075 * h, 0)


def text_detail(txt, size_k, col=(255, 255, 255), cx_k=0.6):
    def f(obj, ox, oy, w, h):
        fnt = font(int(h * size_k), "Black")

        def dr(d, m):
            d.text((ox + cx_k * w, oy + 0.5 * h), txt, font=fnt, fill=255, anchor="mm")
        overlay(obj, dr, col, 0.5, amb=0.78, spec_k=0.5)
    return f


def pin_shape(d, ox, oy, w, h, m):
    ell(d, ox + w / 2, oy + w / 2, w / 2, w / 2)
    d.polygon([(ox + 0.08 * w, oy + 0.68 * w), (ox + 0.92 * w, oy + 0.68 * w), (ox + 0.5 * w, oy + h)], fill=255)
    m.paste(roundify(m, 0.03 * w))


def pin_detail(obj, ox, oy, w, h):
    overlay(obj, lambda d, m: ell(d, ox + w / 2, oy + w / 2, 0.2 * w, 0.2 * w), (255, 255, 255), 0.6, amb=0.75)


def heart_shape(d, ox, oy, w, h, m):
    r = w * 0.27
    ell(d, ox + 0.28 * w, oy + 0.3 * h, r, r)
    ell(d, ox + 0.72 * w, oy + 0.3 * h, r, r)
    d.polygon([(ox + 0.03 * w, oy + 0.42 * h), (ox + 0.97 * w, oy + 0.42 * h), (ox + 0.5 * w, oy + 0.97 * h)],
              fill=255)
    m.paste(roundify(m, 0.04 * w))


def circle_shape(d, ox, oy, w, h, m):
    d.ellipse((ox, oy, ox + w, oy + h), fill=255)


def pill_shape(d, ox, oy, w, h, m):
    d.rounded_rectangle((ox, oy, ox + w, oy + h), h // 2, fill=255)


print("Стикеры…", flush=True)
S_SAD = build(TW0, TH0, tooth_shape, (238, 212, 150), sad_face, border=13)
S_HAPPY = build(TW0, TH0, tooth_shape, (246, 250, 255), happy_face, border=13)
S_CROWN = build(TW0, TH0, crown_shape, (236, 244, 255), None, border=13, spec_pow=34)
S_STAR = build(90, 90, star_shape, GOLD, border=7)
S_STAR_BIG = build(190, 190, star_shape, GOLD, border=12)
S_STAR_S = build(40, 40, star_shape, GOLD_TOP, border=0, pad=8)
S_EXCL = build(130, 130, circle_shape, RED, text_detail("!", 0.75, cx_k=0.5), border=10)
S_TAG = build(260, 140, tag_shape, RED, text_detail("%", 0.62, cx_k=0.62), border=11)
S_PIN = build(96, 128, pin_shape, RED, pin_detail, border=8)
S_HEART = build(120, 108, heart_shape, PINK, border=9)
ICONS = {
    "shield": build(110, 124, shield_shape, GREEN, check_detail, border=8),
    "tooth": build(int(TW0 * 0.3), int(TH0 * 0.3), tooth_shape, (246, 250, 255), happy_face, border=7),
    "gem": build(124, 110, gem_shape, BLUE, gem_detail, border=8),
    "star": build(116, 116, star_shape, GOLD, border=8),
}
S_HAPPY_MINI = ICONS["tooth"]


def pill_sprite(text, h, col, tcol, size, wpad=56):
    tw = int(font(size, "ExtraBold").getlength(text))
    sp = build(tw + 2 * wpad, h, pill_shape, col, None, border=0, pad=24, depth=0.8, spec_k=0.55)
    ImageDraw.Draw(sp).text((sp.width / 2, sp.height / 2 - 4), text, font=font(size, "ExtraBold"), fill=tcol,
                            anchor="mm")
    return sp


P_BEFORE = pill_sprite("ДЕЙІН", 84, RED, WHITE, 42)
P_AFTER = pill_sprite("КЕЙІН", 84, GOLD, NAVY, 42)
P_LABEL = pill_sprite(PRICE_LABEL, 104, RED, WHITE, 58)
P_SUB1 = None
BTN = build(int(font(66, "Black").getlength(CTA_BUTTON)) + 150, 150, pill_shape, GOLD, None, border=0, pad=30,
            depth=0.9, spec_k=0.7)
BTN_TXT = Image.new("RGBA", BTN.size, (0, 0, 0, 0))
ImageDraw.Draw(BTN_TXT).text((BTN.width / 2, BTN.height / 2 - 8), CTA_BUTTON, font=font(66, "Black"),
                             fill=NAVY, anchor="mm")
BTN_MASK = Image.new("L", BTN.size, 0)
ImageDraw.Draw(BTN_MASK).rounded_rectangle((30, 30, BTN.width - 30, BTN.height - 30), 75, fill=255)


# ============================ 3D-текст =============================
_tc = {}


def darker(c, k=0.55):
    return tuple(int(v * k) for v in c)


def text3d(text, size, color, weight="Black", depth=0, grad=None, shadow=True):
    """Текст с объёмом (экструзия вниз), градиентом и тенью. → (img, ширина_текста)."""
    key = (text, size, color, weight, depth, grad, shadow)
    if key in _tc:
        return _tc[key]
    f = font(size, weight)
    l, t0, r, b = f.getbbox(text)
    pad = 40
    w, h = r - l + 2 * pad, b - t0 + 2 * pad + depth
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).text((pad - l, pad - t0), text, font=f, fill=255)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if depth:
        side_col = darker(grad[1] if grad else color, 0.62)
        for i in range(depth, 0, -1):
            k = 0.85 + 0.15 * (1 - i / depth)
            lay = Image.new("RGBA", (w, h), tuple(int(v * k) for v in side_col) + (0,))
            lay.putalpha(ImageChops.offset(m, 0, i))
            img.alpha_composite(lay)
    if grad:
        y = np.linspace(0, 1, h)[:, None, None]
        arr = np.array(grad[0], float) * (1 - y) + np.array(grad[1], float) * y
        front = Image.fromarray(np.broadcast_to(arr, (h, w, 3)).astype(np.uint8)).convert("RGBA")
    else:
        front = Image.new("RGBA", (w, h), color + (0,))
    front.putalpha(m)
    img.alpha_composite(front)
    if shadow:
        sh = Image.new("RGBA", (w, h), (2, 6, 24, 0))
        sh.putalpha(blur(img.getchannel("A"), 12).point(lambda v: int(v * 0.6)))
        sh = ImageChops.offset(sh, 0, 10)
        sh.alpha_composite(img)
        img = sh
    _tc[key] = (img, r - l)
    return _tc[key]


# ============================= helpers =============================
def put(c, img, x, y, a=1.0, s=1.0, rot=0.0, sx=1.0, sy=1.0):
    if a <= 0.003:
        return
    fx, fy = s * sx, s * sy
    if fx <= 0.01 or fy <= 0.01:
        return
    if abs(fx - 1) > 1e-3 or abs(fy - 1) > 1e-3:
        img = img.resize((max(1, int(img.width * fx)), max(1, int(img.height * fy))), Image.BICUBIC)
    if abs(rot) > 0.05:
        img = img.rotate(rot, Image.BICUBIC, expand=True)
    if a < 0.997:
        img = img.copy()
        img.putalpha(img.getchannel("A").point(lambda v: int(v * a)))
    x0, y0 = int(round(x - img.width / 2)), int(round(y - img.height / 2))
    cx0, cy0 = max(0, -x0), max(0, -y0)
    cx1, cy1 = min(img.width, c.width - x0), min(img.height, c.height - y0)
    if cx1 <= cx0 or cy1 <= cy0:
        return
    if (cx0, cy0, cx1, cy1) != (0, 0, img.width, img.height):
        img = img.crop((cx0, cy0, cx1, cy1))
    c.alpha_composite(img, (x0 + cx0, y0 + cy0))


def pop(t, t0, d=0.7):
    """(масштаб, альфа, поворот) для «вылета» стикера."""
    p = (t - t0) / d
    if p <= 0:
        return 0.0, 0.0, 0.0
    s = spring(p, 6.5, 12)
    return s, clamp(p * 4), (1 - ease_out(p)) * -25


def kinetic(c, lines, t, t0, y0, size, colors, step=0.075, lh=1.12, depth=10, weight="Black"):
    """Слова вылетают по одному: масштаб с перелётом, поворот, подъём."""
    k = 0
    for li, words in enumerate(lines):
        col = colors[li % len(colors)]
        grad = (GOLD_TOP, GOLD_BOT) if col == "gold" else None
        base = GOLD if col == "gold" else col
        imgs = [text3d(wd, size, base, weight, depth, grad) for wd in words]
        gap = size * 0.28
        total = sum(w for _, w in imgs) + gap * (len(imgs) - 1)
        x = W / 2 - total / 2
        y = y0 + li * size * lh
        for img, w in imgs:
            p = (t - t0 - k * step) / 0.6
            if p > 0:
                s = spring(p, 6, 11)
                put(c, img, x + w / 2, y + (1 - ease_out(p)) * 50, clamp(p * 3.5), 0.4 + 0.6 * s,
                    (1 - ease_out(p)) * -10)
            x += w + gap
            k += 1


_gc = {}


def glass(w, h, r=44):
    key = (w, h, r)
    if key not in _gc:
        ss = 2
        img = Image.new("RGBA", (w * ss + 80, h * ss + 80), (0, 0, 0, 0))
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle((40, 60, 40 + w * ss, 60 + h * ss), r * ss, fill=(0, 0, 20, 90))
        img.alpha_composite(blur(sh, 30))
        body = Image.new("RGBA", img.size, (0, 0, 0, 0))
        gy = np.linspace(0, 1, img.height)[:, None]
        a = (46 - 26 * gy) * np.ones((1, img.width))
        fill = Image.new("RGBA", img.size, (255, 255, 255, 0))
        fill.putalpha(Image.fromarray(a.astype(np.uint8)))
        msk = Image.new("L", img.size, 0)
        ImageDraw.Draw(msk).rounded_rectangle((40, 40, 40 + w * ss, 40 + h * ss), r * ss, fill=255)
        fill.putalpha(ImageChops.multiply(fill.getchannel("A"), msk))
        body.alpha_composite(fill)
        ImageDraw.Draw(body).rounded_rectangle((40, 40, 40 + w * ss, 40 + h * ss), r * ss,
                                               outline=(255, 255, 255, 90), width=3 * ss)
        img.alpha_composite(body)
        _gc[key] = img.resize((img.width // ss, img.height // ss), Image.LANCZOS)
    return _gc[key]


def label(text, size, col, weight="SemiBold"):
    return text3d(text, size, col, weight, 0, None, True)


# ========================== фон и частицы ==========================
def make_base():
    y = np.linspace(0, 1, H)[:, None, None]
    arr = np.array((20, 40, 92), float) * (1 - y) + np.array((7, 14, 38), float) * y
    return Image.fromarray(np.broadcast_to(arr, (H, W, 3)).astype(np.uint8)).convert("RGBA")


BASE = make_base()
VIGN = Image.new("RGBA", (W, H), (0, 0, 0, 0))
_vy, _vx = np.mgrid[0:H, 0:W]
_vd = np.sqrt(((_vx - W / 2) / (W * 0.75)) ** 2 + ((_vy - H / 2) / (H * 0.7)) ** 2)
VIGN.putalpha(Image.fromarray((np.clip(_vd - 0.45, 0, 1) * 170).astype(np.uint8)))
BLOBS = [((60, 110, 235), 0.25, 0.30, 0.42, 0.0), ((130, 80, 230), 0.80, 0.55, 0.38, 1.7),
         ((30, 180, 200), 0.20, 0.80, 0.36, 3.1), ((240, 180, 80), 0.75, 0.15, 0.22, 4.2)]
rng = np.random.default_rng(5)
PARTS = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(0.35, 1.0), rng.uniform(0, 6.28),
          rng.uniform(25, 60)) for _ in range(26)]


def background(t):
    c = BASE.copy()
    sw, sh = W // 8, H // 8
    lay = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for col, x, y, r, ph in BLOBS:
        cx = (x + 0.12 * math.sin(t * 0.45 + ph)) * sw
        cy = (y + 0.08 * math.cos(t * 0.38 + ph)) * sh
        rr = r * sw * (1 + 0.1 * math.sin(t * 0.7 + ph))
        d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=col + (95,))
    c.alpha_composite(blur(lay, 16).resize((W, H), Image.BILINEAR))
    for x, y, s, ph, sp in PARTS:
        yy = (y - t * sp) % (H + 60) - 30
        tw = 0.6 + 0.4 * math.sin(t * 2.6 + ph * 3)
        put(c, S_STAR_S, x + 20 * math.sin(t * 0.8 + ph), yy, 0.55 * tw * s, s * tw, t * 40 * (s - 0.5))
    return c


def burst(c, t, t0, cx, cy, n=34, seed=1, spread=1.0):
    """Конфетти/искры из точки."""
    tau = t - t0
    if tau <= 0 or tau > 1.6:
        return
    r = np.random.default_rng(seed)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    cols = [GOLD, WHITE, BLUE, PINK, (64, 214, 196), GOLD_TOP]
    a = clamp(1 - tau / 1.6)
    for i in range(n):
        ang = r.uniform(0, 2 * math.pi)
        sp = r.uniform(500, 1300) * spread
        x = cx + math.cos(ang) * sp * (1 - math.exp(-tau * 3)) / 3
        y = cy + math.sin(ang) * sp * (1 - math.exp(-tau * 3)) / 3 + 260 * tau * tau
        sz = r.uniform(9, 18)
        rot = r.uniform(0, 6.28) + tau * r.uniform(-12, 12)
        col = cols[i % len(cols)]
        if i % 3 == 0:
            d.polygon(star_pts(x, y, sz * 1.2, 0.4), fill=col + (int(255 * a),))
        else:
            w2, h2 = sz, sz * 0.5 * abs(math.cos(rot * 1.7)) + 2
            pts = [(-w2, -h2), (w2, -h2), (w2, h2), (-w2, h2)]
            cr, sr = math.cos(rot), math.sin(rot)
            d.polygon([(x + px * cr - py * sr, y + px * sr + py * cr) for px, py in pts], fill=col + (int(255 * a),))
    c.alpha_composite(lay)


def ring(c, t, t0, cx, cy, r0=60, r1=360, d=0.6, col=WHITE):
    p = prog(t, t0, d)
    if 0 < p < 1:
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        r = r0 + (r1 - r0) * ease_out(p)
        wdt = max(2, int(26 * (1 - p)))
        ImageDraw.Draw(lay).ellipse((cx - r, cy - r, cx + r, cy + r), outline=col + (int(220 * (1 - p)),),
                                    width=wdt)
        c.alpha_composite(lay)


def flash(c, t, t0, k=0.5, d=0.3):
    p = prog(t, t0, d)
    if 0 < p < 1:
        c.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(255 * k * (1 - p) ** 2))))


def glow(c, cx, cy, rx, ry, col, a):
    if a <= 0:
        return
    lay = Image.new("RGBA", (W // 4, H // 4), (0, 0, 0, 0))
    ImageDraw.Draw(lay).ellipse(((cx - rx) / 4, (cy - ry) / 4, (cx + rx) / 4, (cy + ry) / 4),
                                fill=col + (int(255 * a),))
    c.alpha_composite(blur(lay, 14).resize((W, H), Image.BILINEAR))


# ============================== сцены ==============================
LOGO_MINI = S_STAR.resize((S_STAR.width // 2, S_STAR.height // 2), Image.LANCZOS)


def header(c, t):
    a = ease_out(prog(t, 0.2, 0.5)) * (1 - prog(t, T[4] - 0.3, 0.3))
    if a <= 0:
        return
    im, w = text3d("ASTERIA DENTAL", 38, WHITE, "Bold", 0, None, True)
    x0 = W / 2 - (w + 60) / 2
    put(c, LOGO_MINI, x0 + 20, 150, a, 1, t * 30)
    put(c, im, x0 + 60 + w / 2, 150, a)


TOOTH_X, TOOTH_Y, TOOTH_S = W / 2, 1190, 1.22
LAND = 5.2            # момент, когда коронка садится на зуб


def tooth_layer(c, t):
    """Персонаж-зуб живёт через сцены 1–2."""
    s, a, r = pop(t, 0.35, 0.8)
    if a <= 0:
        return
    fl = 14 * math.sin(t * 2.2)
    if t < LAND:
        sway = 5 * math.sin(t * 3.1) + (3 * math.sin(t * 40) * prog(t, 4.4, 0.2) if t > 4.4 else 0)
        put(c, S_SAD, TOOTH_X, TOOTH_Y + fl, a, TOOTH_S * s, r + sway)
        # коронка падает
        cp = prog(t, LAND - 0.6, 0.6)
        if cp > 0:
            e = ease_in(cp)
            y = TOOTH_Y + fl - 300 * (1 - e)
            put(c, S_CROWN, TOOTH_X, y, clamp(cp * 2.5), TOOTH_S * (1.7 - 0.7 * e), 14 * (1 - e))
    else:
        u = t - LAND
        sq = math.exp(-u * 7) * math.sin(u * 26)        # «желе» при приземлении
        glow(c, TOOTH_X, TOOTH_Y - 60, 340, 340, GOLD, 0.35 * ease_out(prog(u, 0, 0.5)))
        put(c, S_HAPPY, TOOTH_X, TOOTH_Y + fl, 1, TOOTH_S, 4 * math.sin(t * 2.0), 1 + 0.12 * sq, 1 - 0.14 * sq)
        ring(c, t, LAND, TOOTH_X, TOOTH_Y - 80, 120, 520, 0.7)
        burst(c, t, LAND, TOOTH_X, TOOTH_Y - 120, 40, 3)
        for i, (dx, dy, sc) in enumerate([(-250, -250, 1.0), (260, -190, 1.25), (220, 150, 0.8),
                                          (-270, 120, 0.7)]):
            ss_, aa, rr = pop(t, LAND + 0.15 + i * 0.12, 0.6)
            tw = 1 + 0.15 * math.sin(t * 5 + i * 2)
            put(c, S_STAR, TOOTH_X + dx, TOOTH_Y + dy + fl * 0.5, aa, sc * ss_ * tw, rr + t * 25 * (1 if i % 2 else -1))
    # бейджи
    if t < LAND:
        ps, pa, pr = pop(t, 1.0, 0.6)
        put(c, P_BEFORE, TOOTH_X, TOOTH_Y + 330, pa, ps, pr * 0.3)
    else:
        ps, pa, pr = pop(t, LAND + 0.25, 0.6)
        put(c, P_AFTER, TOOTH_X, TOOTH_Y + 330, pa, ps, pr * 0.3)
    flash(c, t, LAND, 0.55, 0.3)


def scene1(c, u):
    kinetic(c, HOOK, u, 0.1, 360, 124, [WHITE, "gold"])
    s, a, r = pop(u, 0.85, 0.7)
    put(c, S_EXCL, W / 2 + 250, 880 + 10 * math.sin(u * 4), a, s, r + 8 * math.sin(u * 6))
    p = ease_out(prog(u, 1.3, 0.5))
    if p > 0:
        im, w = label(HOOK_SUB, 50, WHITE, "SemiBold")
        put(c, glass(w + 80, 92, 46), W / 2, 640 + (1 - p) * 40, p)
        put(c, im, W / 2, 636 + (1 - p) * 40, p)


def scene2(c, u):
    kinetic(c, TITLE, u, 0.05, 360, 130, [WHITE, "gold"])
    p = ease_out(prog(u, 0.6, 0.5))
    if p > 0:
        im, w = label(TITLE_SUB, 48, WHITE, "SemiBold")
        put(c, glass(w + 80, 90, 45), W / 2, 646 + (1 - p) * 40, p)
        put(c, im, W / 2, 642 + (1 - p) * 40, p)


def wrap(text, size, maxw, weight="SemiBold"):
    f = font(size, weight)
    lines, cur = [], ""
    for wd in text.split():
        cand = (cur + " " + wd).strip()
        if f.getlength(cand) <= maxw or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = wd
    return lines + [cur]


def scene3(c, u):
    kinetic(c, [[BENEFITS_TITLE]], u, 0.05, 400, 88, [WHITE], depth=8)
    for i, (icon, txt) in enumerate(BENEFITS):
        t0 = 0.4 + i * 0.42
        p = (u - t0) / 0.8
        if p <= 0:
            continue
        side = 1 if i % 2 == 0 else -1
        x = W / 2 + side * 800 * (1 - spring(p, 5.5, 9))
        y = 600 + i * 228
        tilt = side * 6 * (1 - ease_out(p))
        put(c, glass(940, 190), x, y + 95, clamp(p * 3), 1, tilt)
        s, a, r = pop(u, t0 + 0.2, 0.7)
        bob = 6 * math.sin(u * 3 + i)
        put(c, ICONS[icon], x - 470 + 100, y + 95 + bob, a, s, r + 5 * math.sin(u * 2.5 + i))
        lines = wrap(txt, 46, 660)
        tp = ease_out(prog(u, t0 + 0.25, 0.45))
        for j, ln in enumerate(lines):
            im, w = label(ln, 46, WHITE, "SemiBold")
            put(c, im, x - 470 + 195 + w / 2 + (1 - tp) * 40, y + 95 + (j - (len(lines) - 1) / 2) * 60, tp)


def scene4(c, u):
    s, a, r = pop(u, 0.1, 0.8)
    put(c, S_TAG, 230, 420 + 10 * math.sin(u * 3), a, s, -18 + r + 6 * math.sin(u * 2.4))
    s2, a2, r2 = pop(u, 0.3, 0.6)
    put(c, P_LABEL, W / 2 + 90, 470, a2, s2, r2 * 0.3)
    kinetic(c, [[PRODUCT]], u, 0.5, 630, 64, [WHITE], depth=5, weight="Bold")
    p = ease_out(prog(u, 0.7, 0.5))
    old, ow = text3d(OLD_PRICE, 96, SOFT, "SemiBold", 0, None, True)
    dim = 1 - 0.4 * prog(u, 1.3, 0.3)
    put(c, old, W / 2, 790 + (1 - p) * 40, p * dim)
    sp = ease_out(prog(u, 1.0, 0.3))
    if sp > 0:
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        x0 = W / 2 - ow / 2 - 14
        x1 = x0 + (ow + 28) * sp
        ImageDraw.Draw(lay).line([(x0, 815), (x1, 815 - 34 * sp)], fill=RED + (255,), width=13)
        c.alpha_composite(lay)
    t0 = 1.45
    if u > t0:
        q = (u - t0) / 0.6
        sc = 1.9 - 0.9 * spring(q, 7, 13)
        shake = 14 * math.exp(-(u - t0) * 9) * math.sin((u - t0) * 80)
        pulse = 1 + 0.03 * math.sin((u - t0 - 0.7) * 7) * prog(u, t0 + 0.7, 0.3)
        glow(c, W / 2, 1020, 460, 190, GOLD, 0.35 * clamp(q * 2))
        im, _ = text3d(NEW_PRICE, 176, GOLD, "Black", 16, (GOLD_TOP, GOLD_BOT), True)
        put(c, im, W / 2 + shake, 1020, clamp(q * 4), sc * pulse, shake * 0.2)
        ring(c, u, t0, W / 2, 1020, 100, 620, 0.7, GOLD_TOP)
        burst(c, u, t0 + 0.02, W / 2, 1010, 46, 7, 1.2)
        flash(c, u, t0, 0.35, 0.25)
    pn = ease_out(prog(u, 2.1, 0.5))
    if pn > 0:
        im, w = label(PRICE_NOTE, 48, WHITE, "SemiBold")
        put(c, glass(w + 80, 90, 45), W / 2, 1240 + (1 - pn) * 40, pn)
        put(c, im, W / 2, 1236 + (1 - pn) * 40, pn)


def scene5(c, u):
    # логотип: 3D-звезда, поворот по оси Y
    s, a, r = pop(u, 0.05, 0.8)
    spin = math.cos(min(1, ease_out(prog(u, 0.05, 1.1))) * 2 * math.pi)
    glow(c, W / 2, 360, 200, 200, GOLD, 0.3 * a)
    put(c, S_STAR_BIG, W / 2, 360 + 8 * math.sin(u * 2.5), a, s, 0, max(0.06, abs(spin)), 1)
    # ASTERIA — буквы по одной
    word = "ASTERIA"
    f = font(132, "Black")
    tw = f.getlength(word) + 12 * (len(word) - 1)
    x = W / 2 - tw / 2
    for i, ch in enumerate(word):
        im, w = text3d(ch, 132, WHITE, "Black", 10, None, True)
        p = (u - 0.25 - i * 0.05) / 0.6
        adv = f.getlength(ch)
        if p > 0:
            put(c, im, x + adv / 2, 570 - (1 - ease_out(p)) * 80, clamp(p * 3), 0.5 + 0.5 * spring(p, 6, 12),
                (1 - ease_out(p)) * 20)
        x += adv + 12
    p = ease_out(prog(u, 0.7, 0.5))
    im, w = text3d("D E N T A L", 54, GOLD, "Bold", 0, (GOLD_TOP, GOLD_BOT), True)
    put(c, im, W / 2, 694 + (1 - p) * 30, p)
    # адрес
    p = (u - 0.85) / 0.7
    if p > 0:
        y = 900 + (1 - spring(p, 6, 10)) * 120
        put(c, glass(920, 220, 50), W / 2, y, clamp(p * 3))
        ps, pa, pr = pop(u, 1.0, 0.6)
        bounce = -abs(math.sin(u * 3.2)) * 18
        put(c, S_PIN, W / 2 - 460 + 100, y + bounce - 4, pa, ps, pr)
        im1, w1 = label(CITY, 42, SOFT, "Medium")
        im2, w2 = text3d(ADDRESS, 54, WHITE, "Bold", 0, None, True)
        put(c, im1, W / 2 - 460 + 190 + w1 / 2, y - 34, clamp(p * 3))
        put(c, im2, W / 2 - 460 + 190 + w2 / 2, y + 32, clamp(p * 3))
    y = 1130
    if PHONE:
        pp = ease_out(prog(u, 1.1, 0.5))
        im, w = text3d(PHONE, 60, GOLD, "Bold", 0, (GOLD_TOP, GOLD_BOT), True)
        put(c, im, W / 2, y - 10 + (1 - pp) * 30, pp)
        y += 110
    # 3D-кнопка с бликом
    q = (u - 1.15) / 0.7
    if q > 0:
        pulse = 1 + 0.045 * math.sin((u - 1.8) * 2 * math.pi * 1.4) * prog(u, 1.8, 0.3)
        btn = BTN.copy()
        btn.alpha_composite(BTN_TXT)
        sh = ((u - 1.6) % 1.8) / 0.7
        if 0 <= sh <= 1:
            band = Image.new("L", btn.size, 0)
            bx = -200 + (btn.width + 400) * sh
            ImageDraw.Draw(band).polygon([(bx, 0), (bx + 90, 0), (bx + 30, btn.height), (bx - 60, btn.height)],
                                         fill=170)
            band = ImageChops.multiply(blur(band, 6), BTN_MASK)
            wl = Image.new("RGBA", btn.size, (255, 255, 255, 0))
            wl.putalpha(band)
            btn.alpha_composite(wl)
        put(c, btn, W / 2, y + 120, clamp(q * 3), spring(q, 6, 12) * pulse)
    pn = ease_out(prog(u, 1.6, 0.5))
    im, w = label(CTA_NOTE, 44, SOFT, "Medium")
    put(c, im, W / 2, y + 260 + (1 - pn) * 30, pn)
    # персонажи внизу
    s, a, r = pop(u, 1.35, 0.8)
    put(c, S_HAPPY_MINI, W / 2 - 300, y + 440 + 12 * math.sin(u * 2.4), a, 1.5 * s, r + 10 * math.sin(u * 3.4))
    s, a, r = pop(u, 1.55, 0.7)
    put(c, S_HEART, W / 2 + 300, y + 430 + 12 * math.sin(u * 2.4 + 1), a, s * (1 + 0.08 * math.sin(u * 7)), r - 8)
    s, a, r = pop(u, 1.7, 0.7)
    put(c, S_STAR, W / 2 + 150, y + 520, a, 0.7 * s, r + u * 30)
    burst(c, u, 0.05, W / 2, 360, 30, 11, 0.8)


SCENES = [scene1, scene2, scene3, scene4, scene5]


def zoom_layer(c, lay, p):
    """Выход сцены: «наезд» камеры + растворение."""
    if p <= 0:
        c.alpha_composite(lay)
        return
    s = 1 + 0.35 * ease_in(p)
    put(c, lay, W / 2, H / 2, 1 - ease_io(p), s)


def render_frame(t):
    c = background(t)
    header(c, t)
    for i, fn in enumerate(SCENES):
        a, b = T[i], T[i + 1]
        if a - 0.02 <= t < b + 0.32 and (i < 4 or t >= a):
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            u = t - a
            # вход сцены: лёгкий отъезд
            fn(lay, u)
            out_p = prog(t, b - 0.02, 0.32) if i < 4 else 0
            if u < 0.3 and i > 0:
                q = ease_out(u / 0.3)
                tmp = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                put(tmp, lay, W / 2, H / 2, q, 0.88 + 0.12 * q)
                lay = tmp
            zoom_layer(c, lay, out_p)
    if t < T[2] + 0.32:
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        tooth_layer(lay, t)
        zoom_layer(c, lay, prog(t, T[2] - 0.02, 0.32))
    for tb in T[1:5]:
        flash(c, t, tb, 0.18, 0.25)
    c.alpha_composite(VIGN)
    fi = 1 - prog(t, 0, 0.25)
    fo = prog(t, DUR - 0.45, 0.45)
    k = max(fi, fo)
    if k > 0:
        c.alpha_composite(Image.new("RGBA", (W, H), NAVY + (int(255 * k),)))
    return c.convert("RGB")


def frame_bytes(i):
    return render_frame(i / FPS).tobytes()


# ============================== звук ===============================
def make_audio(path, sr=44100):
    n = int(DUR * sr)
    tt = np.arange(n) / sr
    out = np.zeros(n)
    rs = np.random.default_rng(2)
    bpm = 110
    beat = 60 / bpm
    chords = [[220.0, 261.63, 329.63], [174.61, 220.0, 261.63], [261.63, 329.63, 392.0], [196.0, 246.94, 293.66]]
    bar = beat * 4
    k = 0
    while k * bar < DUR:
        ch = chords[k % 4]
        s0, s1 = int(k * bar * sr), min(n, int((k + 1) * bar * sr))
        seg = tt[s0:s1] - tt[s0]
        env = np.minimum(1, seg / 0.2) * np.minimum(1, (seg[-1] - seg + 1e-3) / 0.2)
        for f in ch:
            for det in (0.996, 1.004):
                out[s0:s1] += 0.03 * env * np.sin(2 * np.pi * f * det * seg)
        # бас с «пампингом»
        pump = 0.35 + 0.65 * np.minimum(1, (seg % beat) / 0.12)
        out[s0:s1] += 0.11 * env * pump * np.sin(2 * np.pi * ch[0] / 2 * seg)
        for e in range(16):
            f = ch[[0, 2, 1, 2, 0, 1, 2, 1][e % 8]] * (2 if e % 4 else 4)
            a0 = s0 + int(e * beat / 4 * sr)
            a1 = min(n, a0 + int(0.3 * sr))
            if a0 >= n or e % 2:
                continue
            s = tt[a0:a1] - tt[a0]
            out[a0:a1] += 0.035 * np.exp(-s * 9) * np.sin(2 * np.pi * f * s)
        k += 1
    for b in range(int(DUR / beat) + 1):
        tb = b * beat
        a0 = int(tb * sr)
        if a0 >= n or tb < 3.3 or (DUR - 1.2 < tb):
            continue
        a1 = min(n, a0 + int(0.3 * sr))
        s = tt[a0:a1] - tt[a0]
        out[a0:a1] += 0.34 * np.exp(-s * 15) * np.sin(2 * np.pi * (46 + 100 * np.exp(-s * 38)) * s)
        if b % 2:
            a1 = min(n, a0 + int(0.16 * sr))
            out[a0:a1] += 0.1 * rs.standard_normal(a1 - a0) * np.exp(-np.arange(a1 - a0) / sr * 26)
        for hh in (0.5,):
            h0 = a0 + int(beat * hh * sr)
            h1 = min(n, h0 + int(0.04 * sr))
            if h0 < n:
                out[h0:h1] += 0.04 * rs.standard_normal(h1 - h0) * np.exp(-np.arange(h1 - h0) / sr * 90)

    def add(t0, sig):
        a0 = int(t0 * sr)
        if a0 < 0 or a0 >= n:
            return
        a1 = min(n, a0 + len(sig))
        out[a0:a1] += sig[:a1 - a0]

    def pop_snd(vol=0.22):
        s = np.arange(int(0.12 * sr)) / sr
        f = 500 + 1400 * s / 0.12
        return vol * np.exp(-s * 35) * np.sin(2 * np.pi * np.cumsum(f) / sr)

    def whoosh(d=0.4, vol=0.3):
        m = int(d * sr)
        x = np.convolve(rs.standard_normal(m), np.ones(20) / 20, "same")
        return vol * 4 * x * np.sin(np.linspace(0, np.pi, m)) ** 2

    def ding(f=1568.0, vol=0.16):
        s = np.arange(int(1.2 * sr)) / sr
        return vol * np.exp(-s * 4) * (np.sin(2 * np.pi * f * s) + 0.4 * np.sin(2 * np.pi * f * 2.01 * s))

    def impact(vol=0.6):
        s = np.arange(int(0.5 * sr)) / sr
        return vol * np.exp(-s * 9) * np.sin(2 * np.pi * (38 + 70 * np.exp(-s * 20)) * s)

    def riser(d=0.6, vol=0.12):
        s = np.arange(int(d * sr)) / sr
        f = 300 + 1500 * (s / d) ** 2
        return vol * (s / d) * np.sin(2 * np.pi * np.cumsum(f) / sr)

    for tb in T[1:5]:
        add(tb - 0.3, whoosh())
    for tp in [0.35, 0.95, 1.0, 1.4 + 0.1, T[1] + 0.6]:
        add(tp, pop_snd())
    add(LAND - 0.6, riser())
    add(LAND, impact(0.55))
    add(LAND, ding())
    add(LAND + 0.15, ding(2093.0, 0.1))
    for i in range(4):
        add(LAND + 0.15 + i * 0.12, pop_snd(0.12))
        add(T[2] + 0.4 + i * 0.42, whoosh(0.3, 0.12))
        add(T[2] + 0.6 + i * 0.42, pop_snd(0.18))
    add(T[3] + 0.1, pop_snd())
    add(T[3] + 0.3, pop_snd())
    add(T[3] + 1.0, whoosh(0.25, 0.15))
    add(T[3] + 1.45, impact(0.75))
    add(T[3] + 1.47, ding(1318.5, 0.16))
    add(T[4] + 0.05, ding(1760.0, 0.12))
    for tp in (1.0, 1.15, 1.35, 1.55, 1.7):
        add(T[4] + tp, pop_snd(0.15))
    fade = int(1.2 * sr)
    out[-fade:] *= np.linspace(1, 0, fade)
    out /= np.max(np.abs(out)) + 1e-9
    pcm = (out * 0.75 * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    out = os.path.join(OUT_DIR, OUT_NAME)
    audio = os.path.join(OUT_DIR, "_sfx.wav")
    make_audio(audio)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", audio, "-c:a", "aac", "-b:a", "160k", "-shortest",
           "-c:v", "libx264", "-preset", "slow", "-crf", "19", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
           out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    total = int(DUR * FPS)
    with Pool(os.cpu_count() or 2) as pool:
        for i, fb in enumerate(pool.imap(frame_bytes, range(total), chunksize=3)):
            proc.stdin.write(fb)
            if i % 60 == 0:
                print(f"кадр {i}/{total}", flush=True)
    proc.stdin.close()
    proc.wait()
    os.remove(audio)
    print("Готово:", out)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "preview":
        os.makedirs(OUT_DIR, exist_ok=True)
        for ts in map(float, sys.argv[2:]):
            render_frame(ts).save(os.path.join(OUT_DIR, f"preview_{ts:.1f}.png"))
    else:
        main()
