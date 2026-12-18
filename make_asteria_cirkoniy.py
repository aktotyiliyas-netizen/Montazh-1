#!/usr/bin/env python3
"""Рекламный ролик «Цирконий коронка» — ASTERIA DENTAL, Шымкент.

Формат: 1080x1920 (9:16), 30 fps, 20 секунд, H.264 + AAC
(Instagram Reels / Stories, TikTok, WhatsApp-статус).

    python3 make_asteria_cirkoniy.py                → out/asteria_cirkoniy.mp4
    python3 make_asteria_cirkoniy.py preview 2 6 10 → out/preview_*.png

Тексты, цена, телефон — в блоке НАСТРОЙКИ ниже.
"""
import math
import os
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

# ============================ НАСТРОЙКИ ============================
CLINIC = "ASTERIA DENTAL"
CITY = "Шымкент қаласы"
ADDRESS = "Жангелдин көшесі, 9а"
PHONE = ""                      # например "+7 700 000 00 00" — пусто = не показывать

HOOK = ["Күлуге", "ұяласыз ба?"]
HOOK_SUB = "Шешімі бар!"
TITLE = ["Цирконий", "коронка"]
TITLE_SUB = "Табиғи. Берік. Әдемі."
BENEFITS_TITLE = "Неге цирконий?"
BENEFITS = [
    "Тісті ішінен шірітпейді",
    "Деснаны қызартпайды, көгертпейді",
    "Өз тісіңіздей табиғи көрінеді",
    "Ағзаға зиянсыз, ұзақ қызмет етеді",
]
PRICE_LABEL = "Акция!"
OLD_PRICE = "80 000 ₸"
NEW_PRICE = "49 990 ₸"
CTA_BUTTON = "ЖАЗЫЛУ"
CTA_NOTE = "Орын саны шектеулі"
PRICE_NOTE = "Тек осы айда!"
OUT_NAME = "asteria_cirkoniy.mp4"

# Вариант 2 — другой текст:  python3 make_asteria_cirkoniy.py v2  → out/asteria_cirkoniy_v2.mp4
V2 = dict(
    HOOK=["Тісіңіз", "бұзылды ма?"],
    HOOK_SUB="Күлкіңізді қайтарамыз!",
    TITLE=["Цирконий", "коронка"],
    TITLE_SUB="Ақ. Мықты. Табиғи.",
    BENEFITS_TITLE="Артықшылықтары",
    BENEFITS=[
        "Металсыз — аллергия тудырмайды",
        "Түсі өз тісіңізден айырмашылықсыз",
        "Шайнағанда өте берік",
        "Жылдар бойы түсі өзгермейді",
    ],
    PRICE_LABEL="Арнайы баға",
    PRICE_NOTE="Сапалы әрі қолжетімді",
    CTA_BUTTON="ЖАЗЫЛЫҢЫЗ",
    CTA_NOTE="Әдемі күлкі осыдан басталады",
    OUT_NAME="asteria_cirkoniy_v2.mp4",
)
if "v2" in sys.argv:
    globals().update(V2)

MUSIC = True
# ===================================================================

W, H, FPS, DUR = 1080, 1920, 30, 20.0
ROOT = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(ROOT, "fonts", "Geologica.ttf")
OUT_DIR = os.path.join(ROOT, "out")

NAVY = (10, 24, 52)
NAVY2 = (22, 48, 94)
GOLD = (233, 190, 106)
GOLD_L = (255, 226, 160)
WHITE = (255, 255, 255)
SOFT = (196, 210, 235)
RED = (255, 84, 84)
TEAL = (64, 214, 196)

T1, T2, T3, T4, T5 = 0.0, 3.5, 8.0, 12.6, 16.0   # начала сцен


# ----------------------------- helpers -----------------------------
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease_out(t):
    t = clamp(t)
    return 1 - (1 - t) ** 3


def ease_in_out(t):
    t = clamp(t)
    return 4 * t ** 3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def ease_back(t, s=1.9):
    t = clamp(t)
    return 1 + (s + 1) * (t - 1) ** 3 + s * (t - 1) ** 2


def ease_in(t):
    t = clamp(t)
    return t * t * t


def prog(t, start, dur):
    return clamp((t - start) / dur)


_fonts = {}


def font(size, weight="Bold"):
    k = (size, weight)
    if k not in _fonts:
        f = ImageFont.truetype(FONT, size)
        f.set_variation_by_name(weight)
        _fonts[k] = f
    return _fonts[k]


_tc = {}


def text_img(text, size, color, weight="Bold", shadow=True, spacing=0):
    key = (text, size, color, weight, shadow, spacing)
    if key in _tc:
        return _tc[key]
    f = font(size, weight)
    if spacing:
        widths = [f.getlength(ch) + spacing for ch in text]
        tw = int(sum(widths))
    else:
        l, _, r, _ = f.getbbox(text)
        tw = r - l
    asc, desc = f.getmetrics()
    pad = 30
    img = Image.new("RGBA", (tw + 2 * pad, asc + desc + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if spacing:
        x = pad
        for ch, w in zip(text, widths):
            d.text((x, pad), ch, font=f, fill=color)
            x += w
    else:
        d.text((pad - f.getbbox(text)[0], pad), text, font=f, fill=color)
    if shadow:
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        sh.putalpha(img.getchannel("A").filter(ImageFilter.GaussianBlur(10)).point(lambda v: int(v * 0.55)))
        sh = ImageChops.offset(sh, 0, 6)
        sh.alpha_composite(img)
        img = sh
    _tc[key] = img
    return img


def paste(canvas, img, x, y, alpha=1.0, scale=1.0, center=True):
    if alpha <= 0.003 or scale <= 0.01:
        return
    if abs(scale - 1) > 1e-3:
        img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.BICUBIC)
    if alpha < 0.997:
        img = img.copy()
        img.putalpha(img.getchannel("A").point(lambda v: int(v * alpha)))
    if center:
        x, y = x - img.width / 2, y - img.height / 2
    canvas.alpha_composite(img, (int(round(x)), int(round(y))))


_bc = {}


def round_box(w, h, r, fill, shadow=True, outline=None, ow=0):
    key = (w, h, r, fill, shadow, outline, ow)
    if key in _bc:
        return _bc[key]
    ss, pad = 2, (40 if shadow else 4)
    img = Image.new("RGBA", ((w + 2 * pad) * ss, (h + 2 * pad) * ss), (0, 0, 0, 0))
    if shadow:
        ImageDraw.Draw(img).rounded_rectangle((pad * ss, (pad + 14) * ss, (pad + w) * ss, (pad + h + 14) * ss),
                                              r * ss, fill=(0, 0, 0, 90))
        img = img.filter(ImageFilter.GaussianBlur(18 * ss))
    ImageDraw.Draw(img).rounded_rectangle((pad * ss, pad * ss, (pad + w) * ss, (pad + h) * ss), r * ss,
                                          fill=fill, outline=outline, width=ow * ss)
    img = img.resize((w + 2 * pad, h + 2 * pad), Image.LANCZOS)
    _bc[key] = img
    return img


def in_out(t, t_in, t_out, d_in=0.5, d_out=0.35, dist=70):
    a_in = ease_out(prog(t, t_in, d_in))
    a_out = 1 - ease_in_out(prog(t, t_out, d_out))
    return a_in * a_out, (1 - a_in) * dist - (1 - a_out) * dist


def star(d, cx, cy, r, col, k=0.22):
    pts = []
    for i in range(8):
        rr = r if i % 2 == 0 else r * k
        a = -math.pi / 2 + i * math.pi / 4
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.polygon(pts, fill=col)


# --------------------------- background ----------------------------
def make_bg():
    y = np.linspace(0, 1, H)[:, None, None]
    x = np.linspace(-1, 1, W)[None, :, None]
    top, bot = np.array(NAVY2, float), np.array(NAVY, float)
    arr = top * (1 - y) + bot * y
    glow = np.exp(-((x * 0.9) ** 2 + ((y - 0.55) * 2.2) ** 2) * 1.6)
    arr = arr + glow * np.array([30, 40, 60])
    arr = np.broadcast_to(arr, (H, W, 3))
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")


BG = make_bg()
rng = np.random.default_rng(3)
PARTICLES = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(2, 6), rng.uniform(0, 6.28), rng.uniform(15, 45))
             for _ in range(45)]


def draw_particles(c, t):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for x, y, r, ph, sp in PARTICLES:
        yy = (y - t * sp) % H
        xx = x + 18 * math.sin(t * 0.7 + ph)
        a = int(60 + 70 * (0.5 + 0.5 * math.sin(t * 2 + ph)))
        d.ellipse((xx - r, yy - r, xx + r, yy + r), fill=GOLD_L + (a,))
    c.alpha_composite(layer.filter(ImageFilter.GaussianBlur(1.5)))


def logo_mark(size):
    img = Image.new("RGBA", (size * 2, size * 2), (0, 0, 0, 0))
    star(ImageDraw.Draw(img), size, size, size * 0.95, GOLD + (255,), 0.28)
    return img.resize((size, size), Image.LANCZOS)


LOGO = logo_mark(46)


def top_brand(c, t):
    a = ease_out(prog(t, 0.2, 0.6)) * (1 - ease_in_out(prog(t, T5 - 0.3, 0.3)))
    if a <= 0:
        return
    im = text_img(CLINIC, 40, WHITE, "SemiBold", shadow=False, spacing=6)
    total = LOGO.width + 18 + im.width - 60
    x0 = W / 2 - total / 2
    paste(c, LOGO, x0 + LOGO.width / 2, 150, a)
    paste(c, im, x0 + LOGO.width + 18 - 30, 150 - im.height / 2 + 2, a, center=False)


# ------------------------------ tooth ------------------------------
TOOTH_PTS = [(0.06, 0.30), (0.14, 0.07), (0.32, 0.13), (0.50, 0.06), (0.68, 0.13), (0.86, 0.07),
             (0.94, 0.30), (0.90, 0.52), (0.86, 0.80), (0.80, 0.98), (0.69, 0.96), (0.61, 0.66),
             (0.50, 0.60), (0.39, 0.66), (0.31, 0.96), (0.20, 0.98), (0.14, 0.80), (0.10, 0.52)]
STUMP_PTS = [(0.22, 0.30), (0.30, 0.22), (0.50, 0.19), (0.70, 0.22), (0.78, 0.30), (0.84, 0.52),
             (0.86, 0.80), (0.80, 0.98), (0.69, 0.96), (0.61, 0.66), (0.50, 0.60), (0.39, 0.66),
             (0.31, 0.96), (0.20, 0.98), (0.14, 0.80), (0.16, 0.52)]


def smooth(pts, w, h, ox, oy, n=12):
    out, m = [], len(pts)
    P = [(ox + x * w, oy + y * h) for x, y in pts]
    for i in range(m):
        p0, p1, p2, p3 = P[i - 1], P[i], P[(i + 1) % m], P[(i + 2) % m]
        for s in range(n):
            u = s / n
            u2, u3 = u * u, u * u * u
            out.append(tuple(0.5 * (2 * p1[k] + (-p0[k] + p2[k]) * u + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * u2
                                    + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * u3) for k in range(2)))
    return out


TS = 2                      # суперсэмплинг
TWW, THH = 560, 640         # холст иллюстрации
TX, TY, TWD, THT = 110, 70, 340, 470   # положение зуба на холсте


def shape_mask(pts):
    m = Image.new("L", (TWW * TS, THH * TS), 0)
    ImageDraw.Draw(m).polygon(smooth(pts, TWD * TS, THT * TS, TX * TS, TY * TS), fill=255)
    return m


TOOTH_MASK = shape_mask(TOOTH_PTS)
STUMP_MASK = shape_mask(STUMP_PTS)
GUM_Y = TY + THT * 0.50


def vgrad(c1, c2):
    y = np.linspace(0, 1, THH * TS)[:, None, None]
    arr = np.array(c1, float) * (1 - y) + np.array(c2, float) * y
    return Image.fromarray(np.broadcast_to(arr, (THH * TS, TWW * TS, 3)).astype(np.uint8)).convert("RGBA")


def fill_mask(mask, img):
    out = img.copy()
    out.putalpha(mask)
    return out


def outline(mask, col, wdt):
    edge = mask.filter(ImageFilter.MaxFilter(wdt * 2 + 1))
    o = Image.new("RGBA", mask.size, col)
    o.putalpha(edge)
    return o


def build_tooth_layers():
    # больной зуб: жёлтый, с тёмным пятном и трещиной
    sick = fill_mask(TOOTH_MASK, vgrad((236, 214, 160), (210, 180, 120)))
    d = ImageDraw.Draw(sick)
    s = TS
    d.ellipse(((TX + 170) * s, (TY + 70) * s, (TX + 250) * s, (TY + 135) * s), fill=(92, 66, 40, 255))
    d.ellipse(((TX + 185) * s, (TY + 82) * s, (TX + 230) * s, (TY + 118) * s), fill=(58, 40, 24, 255))
    d.line([((TX + 90) * s, (TY + 40) * s), ((TX + 110) * s, (TY + 95) * s), ((TX + 98) * s, (TY + 150) * s)],
           fill=(150, 116, 70, 255), width=5 * s)
    sick.putalpha(ImageChops.multiply(sick.getchannel("A"), TOOTH_MASK))
    sick_l = outline(TOOTH_MASK, (120, 92, 56, 255), 4 * s)
    sick_l.alpha_composite(sick)

    stump = fill_mask(STUMP_MASK, vgrad((230, 206, 160), (214, 188, 136)))
    stump_l = outline(STUMP_MASK, (140, 110, 70, 255), 4 * s)
    stump_l.alpha_composite(stump)

    # циркониевая коронка: только верхняя часть контура
    crown_mask = TOOTH_MASK.copy()
    ImageDraw.Draw(crown_mask).rectangle((0, int((GUM_Y + 18) * s), TWW * s, THH * s), fill=0)
    crown = fill_mask(crown_mask, vgrad((255, 255, 255), (222, 234, 246)))
    hl = Image.new("L", crown_mask.size, 0)
    ImageDraw.Draw(hl).rounded_rectangle(((TX + 60) * s, (TY + 45) * s, (TX + 105) * s, (TY + 200) * s),
                                         22 * s, fill=200)
    hl = ImageChops.multiply(hl.filter(ImageFilter.GaussianBlur(8 * s)), crown_mask)
    white = Image.new("RGBA", crown_mask.size, (255, 255, 255, 0))
    white.putalpha(hl)
    crown.alpha_composite(white)
    crown_l = outline(crown_mask, (170, 196, 224, 255), 3 * s)
    crown_l.alpha_composite(crown)

    # десна (поверх корней)
    gum = Image.new("RGBA", (TWW * s, THH * s), (0, 0, 0, 0))
    gd = ImageDraw.Draw(gum)
    gb = GUM_Y + 120
    gd.rounded_rectangle(((TX - 70) * s, int((GUM_Y - 4) * s), (TX + TWD + 70) * s, int(gb * s)), 60 * s,
                         fill=(226, 108, 128, 255))
    gd.rounded_rectangle(((TX - 58) * s, int((GUM_Y + 8) * s), (TX + TWD + 58) * s, int((gb - 12) * s)), 50 * s,
                         fill=(246, 146, 160, 255))
    # дуга десны вокруг шейки зуба
    gd.ellipse(((TX + 10) * s, int((GUM_Y - 30) * s), (TX + TWD - 10) * s, int((GUM_Y + 34) * s)),
               fill=(226, 108, 128, 255))
    gd.ellipse(((TX + 22) * s, int((GUM_Y - 16) * s), (TX + TWD - 22) * s, int((GUM_Y + 44) * s)),
               fill=(246, 146, 160, 255))
    # блик на десне
    gd.rounded_rectangle(((TX - 30) * s, int((GUM_Y + 60) * s), (TX + 40) * s, int((GUM_Y + 76) * s)), 8 * s,
                         fill=(255, 190, 200, 255))
    # прячем корни ниже десны
    cut = Image.new("L", gum.size, 255)
    ImageDraw.Draw(cut).rectangle((0, int((gb - 6) * s), TWW * s, THH * s), fill=0)
    for lay in (sick_l, stump_l):
        lay.putalpha(ImageChops.multiply(lay.getchannel("A"), cut))
    down = lambda im: im.resize((TWW, THH), Image.LANCZOS)
    return down(sick_l), down(stump_l), down(crown_l), down(gum)


SICK, STUMP, CROWN, GUM = build_tooth_layers()
CROWN_SHADOW = Image.new("RGBA", CROWN.size, (0, 0, 0, 0))
CROWN_SHADOW.putalpha(CROWN.getchannel("A").filter(ImageFilter.GaussianBlur(14)).point(lambda v: int(v * 0.45)))


def with_alpha(img, a):
    if a >= 0.997:
        return img
    img = img.copy()
    img.putalpha(img.getchannel("A").point(lambda v: int(v * a)))
    return img


def draw_tooth(t):
    """Сцены 1–2: больной зуб → обточка → на него садится коронка → блеск."""
    img = Image.new("RGBA", (TWW, THH), (0, 0, 0, 0))
    to_stump = ease_in_out(prog(t, 4.6, 0.7))
    crown_p = prog(t, 5.4, 0.75)
    # лёгкое «покачивание» больного зуба
    if to_stump < 1:
        wob = math.sin(t * 7) * 2.5 * (1 - to_stump) * (1 if t < 3.6 else 0.3)
        s = SICK.rotate(wob, resample=Image.BICUBIC, center=(TWW / 2, GUM_Y))
        img.alpha_composite(with_alpha(s, 1 - to_stump))
    if to_stump > 0:
        img.alpha_composite(with_alpha(STUMP, to_stump))
    if crown_p > 0:
        y = -520 * (1 - ease_in(crown_p)) if crown_p < 1 else 0
        bounce = 0
        if t > 6.15:
            bounce = -10 * math.exp(-(t - 6.15) * 9) * math.sin((t - 6.15) * 30)
        sh = with_alpha(CROWN_SHADOW, prog(crown_p, 0.8, 0.2))
        img.alpha_composite(sh, (0, int(10)))
        img.alpha_composite(CROWN, (0, int(y + bounce)))
    img.alpha_composite(GUM)
    return img


def sparkles(c, cx, cy, t0, t):
    p = t - t0
    if p <= 0 or p > 2.2:
        return
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for i, (dx, dy, r, dl) in enumerate([(-150, -170, 46, 0.0), (140, -210, 60, 0.12), (190, -30, 36, 0.25),
                                         (-200, 10, 30, 0.35), (40, -290, 34, 0.45), (-90, -260, 26, 0.6)]):
        k = math.sin(math.pi * clamp((p - dl) / 0.9))
        if k > 0:
            star(d, cx + dx, cy + dy, r * k, (255, 255, 255, int(255 * k)), 0.18)
    glow = layer.filter(ImageFilter.GaussianBlur(10))
    c.alpha_composite(glow)
    c.alpha_composite(layer)


def flash(c, t, t0, strength=0.55, d=0.35):
    p = prog(t, t0, d)
    if 0 < p < 1:
        a = strength * (1 - p) ** 2
        c.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(255 * a))))


def tag(c, text, col, txt_col, x, y, a, scale=1.0):
    im = text_img(text, 40, txt_col, "ExtraBold", shadow=False, spacing=4)
    box = round_box(im.width - 20, 80, 40, col + (255,), shadow=True)
    paste(c, box, x, y, a, scale)
    paste(c, im, x, y + 1, a, scale)


TOOTH_CY = 1200


def scene_tooth(c, t):
    a = ease_out(prog(t, 0.25, 0.6)) * (1 - ease_in_out(prog(t, T3 - 0.4, 0.4)))
    if a <= 0:
        return
    rise = (1 - ease_out(prog(t, 0.25, 0.7))) * 160 - ease_in_out(prog(t, T3 - 0.4, 0.4)) * 120
    sc = 1.45 + 0.06 * ease_in_out(prog(t, 6.1, 1.5))
    # мягкое свечение за зубом после установки коронки
    gp = ease_out(prog(t, 6.1, 0.8))
    if gp > 0:
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse((W / 2 - 330, TOOTH_CY - 380, W / 2 + 330, TOOTH_CY + 200),
                                  fill=GOLD + (int(70 * gp * a),))
        c.alpha_composite(g.filter(ImageFilter.GaussianBlur(70)))
    paste(c, draw_tooth(t), W / 2, TOOTH_CY + rise, a, sc)
    sparkles(c, W / 2, TOOTH_CY + rise - 40, 6.15, t)
    # бейджи ДЕЙІН / КЕЙІН
    if t < 6.1:
        ba = a * ease_back(prog(t, 1.0, 0.5)) * (1 - prog(t, 5.9, 0.2))
        tag(c, "ДЕЙІН", RED, WHITE, W / 2, TOOTH_CY + 290 + rise, clamp(ba), clamp(ba, 0, 1.2))
    else:
        ba = ease_back(prog(t, 6.2, 0.5))
        tag(c, "КЕЙІН", GOLD, NAVY, W / 2, TOOTH_CY + 290 + rise, a * clamp(ba), ba)


# ------------------------------ scenes -----------------------------
def title_lines(c, lines, t, t_in, t_out, y0, size, colors, step=0.14, weight="ExtraBold"):
    for i, line in enumerate(lines):
        a, dy = in_out(t, t_in + i * step, t_out)
        p = ease_back(prog(t, t_in + i * step, 0.55))
        paste(c, text_img(line, size, colors[i % len(colors)], weight), W / 2, y0 + i * size * 1.15 + dy, a,
              0.85 + 0.15 * p)


def scene1(c, t):
    title_lines(c, HOOK, t, 0.15, T2 - 0.35, 380, 118, [WHITE, GOLD])
    a, dy = in_out(t, 1.4, T2 - 0.35)
    paste(c, text_img(HOOK_SUB, 54, SOFT, "Medium"), W / 2, 640 + dy, a)


def scene2(c, t):
    title_lines(c, TITLE, t, T2, T3 - 0.35, 380, 124, [WHITE, GOLD])
    a, dy = in_out(t, T2 + 0.5, T3 - 0.35)
    paste(c, text_img(TITLE_SUB, 50, SOFT, "Medium"), W / 2, 650 + dy, a)


CHECK = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
ImageDraw.Draw(CHECK).ellipse((0, 0, 199, 199), fill=GOLD + (255,))
ImageDraw.Draw(CHECK).line([(52, 104), (86, 138), (150, 70)], fill=NAVY + (255,), width=22, joint="curve")
CHECK = CHECK.resize((92, 92), Image.LANCZOS)


def scene3(c, t):
    a, dy = in_out(t, T3, T4 - 0.35)
    paste(c, text_img(BENEFITS_TITLE, 96, WHITE, "ExtraBold"), W / 2, 420 + dy, a)
    y = 600
    for i, b in enumerate(BENEFITS):
        st = T3 + 0.4 + i * 0.45
        p = ease_out(prog(t, st, 0.55))
        al = p * (1 - ease_in_out(prog(t, T4 - 0.35 + i * 0.04, 0.3)))
        if al <= 0:
            y += 230
            continue
        cx = W / 2 + (1 - p) * (520 if i % 2 == 0 else -520)
        card = round_box(940, 190, 44, (255, 255, 255, 22), shadow=False, outline=GOLD + (140,), ow=2)
        paste(c, card, cx, y + 95, al)
        paste(c, CHECK, cx - 470 + 95, y + 95, al, ease_back(prog(t, st + 0.2, 0.4)))
        words, lines, cur = b.split(), [], ""
        f = font(48, "SemiBold")
        for w in words:
            cand = (cur + " " + w).strip()
            if f.getlength(cand) <= 700 or not cur:
                cur = cand
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
        ty = y + 95 - (len(lines) - 1) * 31
        for j, ln in enumerate(lines):
            im = text_img(ln, 48, WHITE, "SemiBold")
            paste(c, im, cx - 470 + 170 - 30, ty + j * 62 - im.height / 2, al, center=False)
        y += 230


def scene4(c, t):
    # «Акция!» бейдж
    p = ease_back(prog(t, T4 + 0.05, 0.5))
    out = 1 - ease_in_out(prog(t, T5 - 0.35, 0.35))
    lbl = text_img(PRICE_LABEL, 60, WHITE, "ExtraBold", shadow=False)
    rot_badge = round_box(max(360, lbl.width + 20), 110, 55, RED + (255,))
    paste(c, rot_badge, W / 2, 470, clamp(p) * out, p)
    paste(c, text_img(PRICE_LABEL, 60, WHITE, "ExtraBold", shadow=False), W / 2, 468, clamp(p) * out, p)
    a, dy = in_out(t, T4 + 0.2, T5 - 0.35)
    paste(c, text_img(" ".join(TITLE), 64, WHITE, "Bold"), W / 2, 640 + dy, a)
    # старая цена + зачёркивание
    a2, dy2 = in_out(t, T4 + 0.45, T5 - 0.35)
    old = text_img(OLD_PRICE, 92, SOFT, "SemiBold")
    paste(c, old, W / 2, 800 + dy2, a2 * (1 - 0.35 * prog(t, T4 + 1.4, 0.4)))
    sp = ease_out(prog(t, T4 + 1.0, 0.35))
    if sp > 0 and a2 > 0:
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        x0 = W / 2 - old.width / 2 + 20
        x1 = x0 + (old.width - 40) * sp
        ImageDraw.Draw(layer).line([(x0, 815 + dy2 + 20), (x1, 815 + dy2 - 20 * (2 * sp - 1))],
                                   fill=RED + (int(255 * a2),), width=12)
        c.alpha_composite(layer)
    # новая цена — удар
    p3 = prog(t, T4 + 1.55, 0.5)
    if p3 > 0:
        sc = 1.6 - 0.6 * ease_back(p3)
        shake = 10 * math.exp(-(t - T4 - 1.55) * 10) * math.sin((t - T4) * 70)
        pulse = 1 + 0.03 * math.sin((t - T4 - 2.1) * 2 * math.pi * 1.3) * prog(t, T4 + 2.1, 0.3)
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse((W / 2 - 420, 900, W / 2 + 420, 1180), fill=GOLD + (int(80 * clamp(p3 * 2)),))
        c.alpha_composite(g.filter(ImageFilter.GaussianBlur(60)))
        paste(c, text_img(NEW_PRICE, 168, GOLD, "Black"), W / 2 + shake, 1040, clamp(p3 * 3) * out, sc * pulse)
    a4, dy4 = in_out(t, T4 + 2.2, T5 - 0.35)
    paste(c, text_img(PRICE_NOTE, 52, WHITE, "Medium"), W / 2, 1250 + dy4, a4)
    flash(c, t, T4 + 1.55, 0.35, 0.3)


PIN = Image.new("RGBA", (200, 260), (0, 0, 0, 0))
_pd = ImageDraw.Draw(PIN)
_pd.ellipse((10, 10, 190, 190), fill=GOLD + (255,))
_pd.polygon([(28, 140), (172, 140), (100, 255)], fill=GOLD + (255,))
_pd.ellipse((62, 62, 138, 138), fill=NAVY + (255,))
PIN = PIN.resize((70, 91), Image.LANCZOS)


def scene5(c, t):
    # логотип клиники крупно
    p = ease_back(prog(t, T5 + 0.05, 0.6))
    big_star = logo_mark(150)
    rot = big_star.rotate(-90 * (1 - ease_out(prog(t, T5, 0.8))), resample=Image.BICUBIC)
    paste(c, rot, W / 2, 380, clamp(p), p)
    a, dy = in_out(t, T5 + 0.3, DUR + 1)
    paste(c, text_img("ASTERIA", 130, WHITE, "Black", spacing=10), W / 2, 560 + dy, a)
    paste(c, text_img("D E N T A L", 54, GOLD, "SemiBold", spacing=10), W / 2, 680 + dy, a)
    # адрес-карточка
    a2, dy2 = in_out(t, T5 + 0.7, DUR + 1)
    card = round_box(900, 250, 50, (255, 255, 255, 26), shadow=False, outline=GOLD + (160,), ow=2)
    paste(c, card, W / 2, 900 + dy2, a2)
    bob = 8 * math.sin((t - T5) * 4)
    paste(c, PIN, W / 2 - 450 + 95, 900 + dy2 + bob - 6, a2)
    for j, (txt, sz, col, wt) in enumerate([(CITY, 44, SOFT, "Medium"), (ADDRESS, 54, WHITE, "Bold")]):
        im = text_img(txt, sz, col, wt)
        paste(c, im, W / 2 - 450 + 170 - 30, 900 + dy2 - 72 + j * 72 - 4, a2, center=False)
    y = 1100
    if PHONE:
        a3, dy3 = in_out(t, T5 + 0.9, DUR + 1)
        paste(c, text_img(PHONE, 58, GOLD, "Bold"), W / 2, y + 10 + dy3, a3)
        y += 100
    # кнопка
    pb = ease_back(prog(t, T5 + 1.0, 0.6))
    if pb > 0:
        pulse = 1 + 0.045 * math.sin((t - T5) * 2 * math.pi * 1.5) * prog(t, T5 + 1.6, 0.3)
        btn = round_box(720, 160, 80, GOLD + (255,))
        paste(c, btn, W / 2, y + 120, clamp(pb), pb * pulse)
        paste(c, text_img(CTA_BUTTON, 66, NAVY, "Black", shadow=False, spacing=6), W / 2, y + 118, clamp(pb),
              pb * pulse)
    a4, dy4 = in_out(t, T5 + 1.4, DUR + 1)
    paste(c, text_img(CTA_NOTE, 44, SOFT, "Medium"), W / 2, y + 270 + dy4, a4)
    flash(c, t, T5, 0.3, 0.35)


def render_frame(t):
    c = BG.copy()
    draw_particles(c, t)
    top_brand(c, t)
    if t < T2:
        scene1(c, t)
    if T2 - 0.1 <= t < T3:
        scene2(c, t)
    if t < T3:
        scene_tooth(c, t)
        flash(c, t, 6.12, 0.5, 0.35)
    if T3 - 0.05 <= t < T4:
        scene3(c, t)
    if T4 - 0.05 <= t < T5:
        scene4(c, t)
    if t >= T5 - 0.05:
        scene5(c, t)
    # плавное появление/затухание
    fi = 1 - prog(t, 0, 0.3)
    fo = prog(t, DUR - 0.5, 0.5)
    k = max(fi, fo)
    if k > 0:
        c.alpha_composite(Image.new("RGBA", (W, H), NAVY + (int(255 * k),)))
    return c.convert("RGB")


# ------------------------------ music ------------------------------
def make_music(path, sr=44100):
    n = int(DUR * sr)
    tt = np.arange(n) / sr
    out = np.zeros(n)
    bpm = 104
    beat = 60 / bpm
    # Am – F – C – G, мягкие пады + арпеджио «колокольчик»
    chords = [[220.0, 261.63, 329.63], [174.61, 220.0, 261.63], [261.63, 329.63, 392.0], [196.0, 246.94, 293.66]]
    bar = beat * 4
    k = 0
    while k * bar < DUR:
        ch = chords[k % 4]
        s0, s1 = int(k * bar * sr), min(n, int((k + 1) * bar * sr))
        seg = tt[s0:s1] - tt[s0]
        env = np.minimum(1, seg / 0.25) * np.minimum(1, (seg[-1] - seg + 1e-3) / 0.25)
        for f in ch:
            for det in (0.997, 1.003):
                out[s0:s1] += 0.035 * env * np.sin(2 * np.pi * f * det * seg)
        out[s0:s1] += 0.08 * env * np.sin(2 * np.pi * ch[0] / 2 * seg)
        for e in range(8):
            f = ch[[0, 1, 2, 1, 2, 0, 1, 2][e]] * 2
            a0 = s0 + int(e * beat / 2 * sr)
            a1 = min(n, a0 + int(0.5 * sr))
            if a0 >= n:
                break
            s = tt[a0:a1] - tt[a0]
            out[a0:a1] += 0.045 * np.exp(-s * 7) * (np.sin(2 * np.pi * f * s) + 0.3 * np.sin(2 * np.pi * f * 3 * s))
        k += 1
    rs = np.random.default_rng(1)
    for b in range(int(DUR / beat) + 1):
        if b * beat < 3.4:          # бит вступает после хука
            continue
        a0 = int(b * beat * sr)
        if a0 >= n:
            break
        a1 = min(n, a0 + int(0.3 * sr))
        s = tt[a0:a1] - tt[a0]
        out[a0:a1] += 0.32 * np.exp(-s * 16) * np.sin(2 * np.pi * (48 + 90 * np.exp(-s * 35)) * s)
        if b % 2 == 1:
            a1 = min(n, a0 + int(0.18 * sr))
            out[a0:a1] += 0.09 * rs.standard_normal(a1 - a0) * np.exp(-np.arange(a1 - a0) / sr * 25)
        h0 = a0 + int(beat / 2 * sr)
        h1 = min(n, h0 + int(0.05 * sr))
        if h0 < n:
            out[h0:h1] += 0.035 * rs.standard_normal(h1 - h0) * np.exp(-np.arange(h1 - h0) / sr * 80)

    def whoosh(ts, vol=0.25):
        a0, a1 = int(max(0, ts - 0.35) * sr), min(n, int((ts + 0.1) * sr))
        s = np.linspace(0, 1, a1 - a0)
        noise = np.convolve(rs.standard_normal(a1 - a0), np.ones(25) / 25, "same")
        out[a0:a1] += vol * noise * 4 * np.sin(np.pi * s) ** 2

    def ding(ts, f=1568.0, vol=0.18):
        a0 = int(ts * sr)
        a1 = min(n, a0 + int(1.2 * sr))
        s = tt[a0:a1] - tt[a0]
        out[a0:a1] += vol * np.exp(-s * 4) * (np.sin(2 * np.pi * f * s) + 0.5 * np.sin(2 * np.pi * f * 2.01 * s))

    def impact(ts, vol=0.6):
        a0 = int(ts * sr)
        a1 = min(n, a0 + int(0.5 * sr))
        s = tt[a0:a1] - tt[a0]
        out[a0:a1] += vol * np.exp(-s * 9) * np.sin(2 * np.pi * (40 + 60 * np.exp(-s * 20)) * s)

    for ts in (T2, T3, T4, T5):
        whoosh(ts)
    whoosh(5.4 + 0.75, 0.15)
    impact(6.12, 0.5)
    ding(6.15)
    ding(6.35, 2093.0, 0.12)
    impact(T4 + 1.55, 0.7)
    ding(T4 + 1.6, 1318.5, 0.16)
    fade = int(1.2 * sr)
    out[-fade:] *= np.linspace(1, 0, fade)
    out /= np.max(np.abs(out)) + 1e-9
    pcm = (out * 0.72 * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


# ------------------------------ render -----------------------------
def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    out = os.path.join(OUT_DIR, OUT_NAME)
    audio = os.path.join(OUT_DIR, "_music.wav")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if MUSIC:
        make_music(audio)
        cmd += ["-i", audio, "-c:a", "aac", "-b:a", "160k", "-shortest"]
    cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", "19", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    total = int(DUR * FPS)
    for i in range(total):
        proc.stdin.write(render_frame(i / FPS).tobytes())
        if i % 60 == 0:
            print(f"кадр {i}/{total}", flush=True)
    proc.stdin.close()
    proc.wait()
    if os.path.exists(audio):
        os.remove(audio)
    print("Готово:", out)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "v2"]
    if args and args[0] == "preview":
        os.makedirs(OUT_DIR, exist_ok=True)
        for ts in map(float, args[1:]):
            render_frame(ts).save(os.path.join(OUT_DIR, f"preview_{ts:.1f}.png"))
    else:
        main()
