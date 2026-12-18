#!/usr/bin/env python3
"""Новогодняя открытка: монтаж видео ортодонта + анимация + субтитры.

    python3 new_year.py <доктор.mov> <брекеты.mp4>                → out/new_year_card.mp4
    python3 new_year.py <доктор.mov> <брекеты.mp4> preview 1 5 9  → кадры-превью в out/

Структура (1080x1920, 30 fps):
  интро-открытка (гирлянда опускается, снег, «Жаңа жылыңызбен!», 2027)
  → видео доктора с гирляндой, снегом и субтитрами по словам
    (на словах про брекеты — вставка 3D-анимации брекетов и цена)
  → финальная открытка с призывом нажать «Подробнее».
Гирлянда — assets/garland.png (вырезана из присланной картинки).
"""
import math
import os
import random
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import edit_hook as E
from edit_hook import clamp, ease_back, ease_in_out, ease_out, label, paste, pill, prog

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(ROOT, "out")
W, H, FPS = 1080, 1920, 30

# ============================ НАСТРОЙКИ ============================
YEAR = "2027"
HOOK_RIBBON = "ЖАҢА ЖЫЛДЫҚ АКЦИЯ"
HOOK_LINE = "БРЕКЕТ"
HOOK_NOTE = "Жаңа жылға — жаңа күлкімен!"
HOOK_SRC = (13.0, 16.4)  # отрезок анимации брекетов внутри шара на хуке
OUTRO_TITLE = ["Жаңа жылда —", "жаңа күлкі!"]
OUTRO_BADGE = "ТЕГІН КОНСУЛЬТАЦИЯ"
OUTRO_BUTTON = "Подробнее"
PRICE = "29 999 ₸"

INTRO = 2.8          # длительность хука (первый кадр сразу полностью собран)
OUTRO = 3.6          # длительность финала
# Субтитры (время внутри видео доктора): фраза = [(слово, начало, конец), ...]
SUBS = [
    [("Тоқтаңыз!", 0.00, 0.86)],
    [("Жаңа", 0.90, 1.24), ("жылға", 1.24, 1.54)],
    [("не", 1.54, 1.76), ("тілейсіз?", 1.76, 2.14)],
    [("Егер", 2.18, 2.86), ("әдемі", 2.86, 3.14), ("күлкі", 3.14, 3.34)],
    [("болатын", 3.34, 3.66), ("болса,", 3.66, 3.94)],
    [("оны", 3.94, 4.32), ("жоспарға", 4.32, 4.82)],
    [("айналдыратын", 4.82, 5.20), ("кез келді!", 5.20, 5.66)],
    [("Мен", 5.70, 6.00), ("ортодонт", 6.00, 6.38)],
    [("Алибек", 6.38, 6.78), ("Ахмет.", 6.78, 7.24)],
    [("Бізде", 7.32, 7.68), ("брекет", 7.68, 8.22)],
    [("небәрі", 8.22, 8.50), ("29 999", 8.50, 9.96)],
    [("теңгеден", 9.96, 10.36), ("болып жатыр.", 10.36, 11.00)],
    [("Тегін", 11.22, 11.92), ("консультацияға", 11.92, 12.46)],
    [("жазылғыңыз", 12.46, 12.90), ("келсе,", 12.90, 13.22)],
    [("астындағы", 13.22, 13.74), ("«Подробнее»", 13.74, 14.12)],
    [("батырмасын", 14.12, 14.70), ("басыңыз!", 14.70, 15.30)],
]
ACCENT = {"Тоқтаңыз!", "Жаңа", "жылға", "күлкі", "29 999", "теңгеден", "Тегін", "«Подробнее»"}
SUB_Y = 1440
BRACES = (7.32, 11.05)   # вставка анимации брекетов (время видео доктора)
BRACES_SRC = (0.0, 12.0)  # какой отрезок анимации показать (ускоряется)
MUSIC_VOL = 0.75
# ===================================================================

NAVY = (12, 28, 62)
NAVY2 = (28, 56, 112)
GOLD = (255, 205, 90)
GOLD_D = (214, 150, 40)
RED = (214, 30, 46)
WHITE = (255, 255, 255)
YELLOW = (255, 214, 64)

_garland = Image.open(os.path.join(ROOT, "assets", "garland.png")).convert("RGBA")
GARLAND = _garland.resize((W, int(_garland.height * W / _garland.width)), Image.LANCZOS)
# центры шаров/звёзд на гирлянде (для мерцания), в координатах кадра
GLINTS = [(145, 290), (270, 228), (330, 60), (410, 65), (825, 290), (880, 110), (860, 50), (1040, 230),
          (60, 80), (220, 30), (230, 270), (920, 255)]


# --------------------------- фон и снег -----------------------------
def _bg_card():
    y = np.linspace(0, 1, H)[:, None, None]
    x = np.linspace(-1, 1, W)[None, :, None]
    top, bot = np.array(NAVY2, float), np.array(NAVY, float)
    g = top * (1 - y) + bot * y
    glow = np.exp(-((x * 0.9) ** 2 + ((y - 0.42) * 2.2) ** 2) * 2.2)
    g = g + glow * np.array([40, 60, 110])
    return Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)).convert("RGBA")


BG = _bg_card()

random.seed(7)
FLAKES = [dict(x=random.uniform(0, W), y=random.uniform(-H, H), r=random.choice([3, 4, 5, 6, 8, 10]),
               sp=random.uniform(70, 190), sw=random.uniform(0.6, 1.6), ph=random.uniform(0, 6.3),
               a=random.uniform(0.5, 1.0)) for _ in range(110)]
_flake_cache = {}


def _flake(r):
    if r not in _flake_cache:
        s = r * 6
        im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        ImageDraw.Draw(im).ellipse((s / 2 - r, s / 2 - r, s / 2 + r, s / 2 + r), fill=(255, 255, 255, 255))
        _flake_cache[r] = im.filter(ImageFilter.GaussianBlur(r * 0.35))
    return _flake_cache[r]


def snow(c, t, alpha=1.0, density=1.0):
    n = int(len(FLAKES) * density)
    for f in FLAKES[:n]:
        y = (f["y"] + t * f["sp"]) % (H + 200) - 100
        x = f["x"] + 40 * math.sin(t * f["sw"] + f["ph"])
        paste(c, _flake(f["r"]), x, y, alpha * f["a"])


def _star(size, col=(255, 250, 220)):
    k = ("star", size)
    if k not in E._cache:
        s = size * 4
        im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        c = s / 2
        d.polygon([(c, 0), (c + s * 0.06, c - s * 0.06), (s, c), (c + s * 0.06, c + s * 0.06), (c, s),
                   (c - s * 0.06, c + s * 0.06), (0, c), (c - s * 0.06, c - s * 0.06)], fill=col + (255,))
        glow = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        ImageDraw.Draw(glow).ellipse((c - s * 0.18, c - s * 0.18, c + s * 0.18, c + s * 0.18), fill=col + (200,))
        glow = glow.filter(ImageFilter.GaussianBlur(s * 0.08))
        glow.alpha_composite(im)
        E._cache[k] = glow
    return E._cache[k]


def glints(c, t, dy=0, alpha=1.0):
    for i, (x, y) in enumerate(GLINTS):
        ph = (t * 0.9 + i * 0.37) % 1.6
        if ph < 0.6:
            a = math.sin(ph / 0.6 * math.pi)
            paste(c, _star(34), x, y + dy, alpha * a, 0.5 + 0.7 * a, rot=ph * 90)


def garland(c, t, drop_start=None):
    """Гирлянда сверху с лёгким покачиванием; drop_start — момент, когда она опускается в кадр."""
    dy = 0
    if drop_start is not None:
        dy = -GARLAND.height * (1 - ease_back(prog(t, drop_start, 0.9), 1.4))
    rot = 0.7 * math.sin(t * 1.3)
    g = GARLAND.rotate(rot, resample=Image.BICUBIC, center=(W / 2, -400))
    c.alpha_composite(g, (0, int(dy)))
    glints(c, t, dy)


# --------------------------- текст ---------------------------------
def gold_text(text, size, stroke=6):
    """Золотой текст с градиентом и тёмной обводкой."""
    k = ("gold", text, size, stroke)
    if k in E._cache:
        return E._cache[k]
    base = label(text, size, WHITE, stroke, (90, 40, 0))
    arr = np.asarray(base).astype(np.float32)
    h = arr.shape[0]
    yy = np.linspace(0, 1, h)[:, None]
    top, mid, bot = np.array([255, 244, 190]), np.array(GOLD), np.array(GOLD_D)
    grad = np.where(yy[..., None] < 0.5, top + (mid - top) * (yy[..., None] * 2),
                    mid + (bot - mid) * ((yy[..., None] - 0.5) * 2))
    white = (arr[..., 0] > 200) & (arr[..., 1] > 200)
    arr[..., :3] = np.where(white[..., None], np.broadcast_to(grad, arr[..., :3].shape), arr[..., :3])
    im = Image.fromarray(arr.astype(np.uint8), "RGBA")
    E._cache[k] = im
    return im


def letters_in(c, text, size, cx, cy, t0, t, col=WHITE, stroke=6, stroke_col=(120, 10, 20), step=0.045):
    """Текст появляется по буквам с подскоком."""
    f = E.font(size)
    total = f.getlength(text)
    x = cx - total / 2
    for i, ch in enumerate(text):
        wch = f.getlength(ch)
        if ch != " ":
            p = prog(t, t0 + i * step, 0.35)
            if p > 0:
                im = label(ch, size, col, stroke, stroke_col)
                paste(c, im, x + wch / 2, cy + 60 * (1 - ease_out(p)), clamp(p * 2), ease_back(p, 2.0))
        x += wch


# --------------------------- сцены ---------------------------------
def _bokeh():
    """Тёплые размытые огоньки на фоне хука (слой выше кадра — для дрейфа)."""
    rnd = random.Random(11)
    im = Image.new("RGBA", (W, H + 400), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for _ in range(46):
        x, y, r = rnd.uniform(0, W), rnd.uniform(0, H + 400), rnd.uniform(18, 70)
        col = rnd.choice([(255, 200, 90), (255, 160, 80), (255, 230, 170), (255, 90, 90), (140, 190, 255)])
        d.ellipse((x - r, y - r, x + r, y + r), fill=col + (int(rnd.uniform(40, 110)),))
    return im.filter(ImageFilter.GaussianBlur(9))


BOKEH = _bokeh()
BAUBLE_R = 330          # радиус шара
BAUBLE_C = (W // 2, 1010)


def _ribbon(text):
    k = ("ribbon", text)
    if k in E._cache:
        return E._cache[k]
    t_img = label(text, 54, WHITE, 0)
    tw = t_img.width - 40
    w, h, ss = tw + 90, 100, 2
    pad = 90
    Wd, Hd = (w + 2 * pad) * ss, (h + 2 * pad) * ss
    im = Image.new("RGBA", (Wd, Hd), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = pad * ss, pad * ss, (pad + w) * ss, (pad + h) * ss
    dk, tail, drop = (120, 8, 20, 255), 80 * ss, 26 * ss
    # хвосты ленты с вырезом
    d.polygon([(x0 + 30 * ss, y0 + drop), (x0 - tail, y0 + drop), (x0 - tail + 34 * ss, (y0 + y1) / 2 + drop),
               (x0 - tail, y1 + drop), (x0 + 30 * ss, y1 + drop)], fill=dk)
    d.polygon([(x1 - 30 * ss, y0 + drop), (x1 + tail, y0 + drop), (x1 + tail - 34 * ss, (y0 + y1) / 2 + drop),
               (x1 + tail, y1 + drop), (x1 - 30 * ss, y1 + drop)], fill=dk)
    d.polygon([(x0, y1), (x0 + 30 * ss, y1 + drop), (x0 + 30 * ss, y1)], fill=(80, 0, 10, 255))
    d.polygon([(x1, y1), (x1 - 30 * ss, y1 + drop), (x1 - 30 * ss, y1)], fill=(80, 0, 10, 255))
    sh = Image.new("RGBA", (Wd, Hd), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rectangle((x0, y0 + 14 * ss, x1, y1 + 14 * ss), fill=(0, 0, 0, 130))
    im = Image.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14 * ss)), im)
    d = ImageDraw.Draw(im)
    d.rectangle((x0, y0, x1, y1), fill=GOLD + (255,))
    yy = np.linspace(0, 1, y1 - y0 - 12 * ss)[:, None, None]
    grad = np.array([236, 46, 58]) * (1 - yy) + np.array([168, 14, 30]) * yy
    band = np.broadcast_to(grad, (len(yy), x1 - x0 - 12 * ss, 3))
    im.paste(Image.fromarray(band.astype(np.uint8)), (x0 + 6 * ss, y0 + 6 * ss))
    im = im.resize((w + 2 * pad, h + 2 * pad), Image.LANCZOS)
    paste(im, t_img, im.width / 2, im.height / 2)
    E._cache[k] = im
    return im


def _bauble_overlay():
    """Золотой обод, блик и колпачок шара (поверх видео внутри круга)."""
    R, ss = BAUBLE_R, 2
    S = (2 * R + 200)
    im = Image.new("RGBA", (S * ss, S * ss), (0, 0, 0, 0))
    c = S * ss / 2
    d = ImageDraw.Draw(im)
    d.ellipse((c - R * ss, c - R * ss, c + R * ss, c + R * ss), outline=GOLD + (255,), width=18 * ss)
    d.ellipse((c - (R - 9) * ss, c - (R - 9) * ss, c + (R - 9) * ss, c + (R - 9) * ss),
              outline=(255, 245, 200, 255), width=3 * ss)
    # блик
    gl = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(gl).ellipse((c - R * 0.72 * ss, c - R * 0.86 * ss, c - R * 0.12 * ss, c - R * 0.45 * ss),
                               fill=(255, 255, 255, 120))
    gl = gl.filter(ImageFilter.GaussianBlur(22 * ss))
    im.alpha_composite(gl)
    # колпачок
    cw, chh = 150 * ss, 70 * ss
    top = c - R * ss - chh + 14 * ss
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((c - cw / 2, top, c + cw / 2, top + chh), 14 * ss, fill=GOLD_D + (255,))
    for i in range(1, 6):
        x = c - cw / 2 + i * cw / 6
        d.line((x, top + 8 * ss, x, top + chh - 8 * ss), fill=(255, 226, 140, 255), width=5 * ss)
    d.ellipse((c - 28 * ss, top - 50 * ss, c + 28 * ss, top + 6 * ss), outline=GOLD + (255,), width=9 * ss)
    return im.resize((S, S), Image.LANCZOS)


BAUBLE = _bauble_overlay()
_circle = Image.new("L", (2 * BAUBLE_R * 2, 2 * BAUBLE_R * 2), 0)
ImageDraw.Draw(_circle).ellipse((0, 0, _circle.width, _circle.height), fill=255)
CIRCLE = _circle.resize((2 * BAUBLE_R, 2 * BAUBLE_R), Image.LANCZOS)


def shine(img, t, period=1.6, delay=0.3):
    """Блик, пробегающий по тексту слева направо."""
    ph = (t - delay) % period / 0.7
    if ph >= 1 or t < delay:
        return img
    arr = np.asarray(img).astype(np.float32)
    h, w = arr.shape[:2]
    xx = np.arange(w)[None, :] + 0.4 * np.arange(h)[:, None]
    cx = -0.3 * w + ph * 1.8 * w
    band = np.exp(-((xx - cx) / (w * 0.06)) ** 2)[..., None]
    arr[..., :3] = arr[..., :3] + (255 - arr[..., :3]) * band * 0.85
    return Image.fromarray(arr.astype(np.uint8), "RGBA")


HOOK_FRAMES = []


def intro(t):
    """Хук: уже на первом кадре всё собрано — лента акции, шар с брекетами, цена."""
    c = BG.copy()
    c.alpha_composite(BOKEH.crop((0, int(200 + 120 * t) % 400, W, int(200 + 120 * t) % 400 + H)))
    snow(c, t + 5, 0.9)
    # нить шара тянется от гирлянды
    sway = 3.2 * math.sin(t * 2.4)
    bx = BAUBLE_C[0] + math.sin(math.radians(sway)) * 700
    by = BAUBLE_C[1]
    ImageDraw.Draw(c).line((W / 2, 0, bx, by - BAUBLE_R - 90), fill=(255, 220, 140, 255), width=4)
    garland(c, t)
    # шар: видео брекетов в круге + обод, мягкое «дыхание»
    zoom = 1 + 0.025 * math.sin(t * 3)
    if HOOK_FRAMES:
        fr = HOOK_FRAMES[min(int(t * FPS), len(HOOK_FRAMES) - 1)].convert("RGBA")
        fr.putalpha(CIRCLE)
        ball = Image.new("RGBA", BAUBLE.size, (0, 0, 0, 0))
        ball.alpha_composite(fr, ((BAUBLE.width - fr.width) // 2, (BAUBLE.height - fr.height) // 2))
        ball.alpha_composite(BAUBLE)
    else:
        ball = BAUBLE
    halo = E._cache.get("halo")
    if halo is None:
        halo = Image.new("RGBA", (900, 900), (0, 0, 0, 0))
        ImageDraw.Draw(halo).ellipse((90, 90, 810, 810), fill=(255, 200, 100, 90))
        halo = E._cache["halo"] = halo.filter(ImageFilter.GaussianBlur(60))
    paste(c, halo, bx, by, 0.7 + 0.3 * math.sin(t * 4))
    paste(c, ball, bx, by - 30, 1.0, zoom, rot=-sway)
    # искры вокруг шара
    for i in range(8):
        a = (t * 0.9 + i / 8) % 1.0
        ang = i * 0.785 + 0.4
        paste(c, _star(30), bx + (BAUBLE_R + 70) * math.cos(ang), by + (BAUBLE_R + 70) * math.sin(ang),
              math.sin(a * math.pi), 0.5 + 0.6 * math.sin(a * math.pi), rot=a * 90)
    # лента «Жаңа жылдық акция»
    paste(c, _ribbon(HOOK_RIBBON), W / 2, 470, 1.0, 1 + 0.03 * math.sin(t * 5))
    # «БРЕКЕТ» + цена с бегущим бликом
    paste(c, label(HOOK_LINE, 92, WHITE, 6, (60, 0, 10)), W / 2, 1420)
    price = shine(gold_text(PRICE + "-ден", 134, 8), t)
    paste(c, price, W / 2, 1550, 1.0, 1 + 0.035 * math.sin(t * 6))
    paste(c, label(HOOK_NOTE, 52, (255, 236, 200), 0, weight="SemiBold"), W / 2, 1675)
    return c


SUB_FONT = os.path.join(ROOT, "fonts", "MontserratAlternates-ExtraBold.ttf")
SUB_SIZE = 78


def sub_word(text, gold=False):
    """Слово субтитров: белое (или золотое) с тонкой тёмной обводкой и мягкой тенью."""
    k = ("subw", text, gold)
    if k in E._cache:
        return E._cache[k]
    from PIL import ImageFont
    f = ImageFont.truetype(SUB_FONT, SUB_SIZE)
    l, tp, r, bt = f.getbbox(text, stroke_width=4)
    pad = 26
    w, h = r - l + 2 * pad, bt - tp + 2 * pad
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((pad - l, pad - tp + 6), text, font=f, fill=(0, 0, 0, 170),
                            stroke_width=4, stroke_fill=(0, 0, 0, 170))
    img = sh.filter(ImageFilter.GaussianBlur(7))
    txt = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(txt).text((pad - l, pad - tp), text, font=f, fill=WHITE, stroke_width=4,
                             stroke_fill=(40, 10, 10))
    if gold:  # золотой градиент поверх белой заливки
        arr = np.asarray(txt).astype(np.float32)
        yy = np.linspace(0, 1, h)[:, None, None]
        grad = np.array([255, 246, 200]) * (1 - yy) + np.array([240, 170, 50]) * yy
        fill = (arr[..., 0] > 180) & (arr[..., 1] > 180)
        arr[..., :3] = np.where(fill[..., None], np.broadcast_to(grad, arr[..., :3].shape), arr[..., :3])
        txt = Image.fromarray(arr.astype(np.uint8), "RGBA")
    img.alpha_composite(txt)
    E._cache[k] = (img, pad)
    return img, pad


def highlight_box(w, h):
    """Красная плашка с золотой каймой под текущим словом."""
    w, h = int(w // 4 * 4), int(h)
    k = ("hbox", w, h)
    if k in E._cache:
        return E._cache[k]
    ss, pad = 2, 30
    W2, H2 = (w + 2 * pad) * ss, (h + 2 * pad) * ss
    sh = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((pad * ss, (pad + 8) * ss, (pad + w) * ss, (pad + h + 8) * ss),
                                         h * 0.32 * ss, fill=(0, 0, 0, 120))
    img = sh.filter(ImageFilter.GaussianBlur(10 * ss))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((pad * ss, pad * ss, (pad + w) * ss, (pad + h) * ss), h * 0.32 * ss,
                        fill=GOLD + (255,))
    b = 4 * ss
    inner = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    ImageDraw.Draw(inner).rounded_rectangle((pad * ss + b, pad * ss + b, (pad + w) * ss - b, (pad + h) * ss - b),
                                            h * 0.32 * ss - b, fill=(255, 255, 255, 255))
    yy = np.linspace(0, 1, H2)[:, None, None]
    grad = np.array([238, 52, 62]) * (1 - yy) + np.array([176, 16, 32]) * yy
    red = np.dstack([np.broadcast_to(grad, (H2, W2, 3)), np.asarray(inner)[..., 3:]]).astype(np.uint8)
    img.alpha_composite(Image.fromarray(red, "RGBA"))
    img = img.resize((w + 2 * pad, h + 2 * pad), Image.LANCZOS)
    E._cache[k] = img
    return img


def subtitles(c, t):
    live = [ph for ph in SUBS if ph[0][1] - 0.05 <= t < ph[-1][2] + 0.15]
    if not live:
        return
    ph = live[-1]
    st, en = ph[0][1], ph[-1][2]
    a_out = 1 - ease_in_out(prog(t, en + 0.02, 0.13))
    words = [(sub_word(w.upper(), w in ACCENT), ws, we) for w, ws, we in ph]
    gap = 50
    widths = [im.width - 2 * pad for (im, pad), _, _ in words]
    total = sum(widths) + gap * (len(words) - 1)
    k = min(1.0, (W - 120) / total)
    # позиции центров слов
    xs, x = [], W / 2 - total * k / 2
    for wd in widths:
        xs.append(x + wd * k / 2)
        x += (wd + gap) * k
    # текущее слово и плавное перемещение плашки от предыдущего
    idx = None
    for i, (_, ws, we) in enumerate(words):
        if t >= ws - 0.02:
            idx = i
    if idx is not None:
        ws = words[idx][1]
        m = ease_out(prog(t, ws - 0.02, 0.16))
        j = max(0, idx - 1) if idx > 0 else idx
        bx = xs[j] + (xs[idx] - xs[j]) * m
        bw = (widths[j] + (widths[idx] - widths[j]) * m) * k + 44
        bh = SUB_SIZE * 1.18 * k
        pop = 1 + 0.08 * math.sin(math.pi * prog(t, ws - 0.02, 0.22))
        appear = ease_back(prog(t, st - 0.05, 0.25), 2.0)
        paste(c, highlight_box(bw, bh), bx, SUB_Y + 4, a_out * clamp(appear * 1.5), appear * pop)
        # жұлдызша на углу плашки, когда начинается слово
        sp = prog(t, ws, 0.45)
        if 0 < sp < 1:
            paste(c, _star(30), bx + bw / 2 - 10, SUB_Y - bh / 2 + 4, a_out * math.sin(sp * math.pi),
                  0.6 + 0.6 * math.sin(sp * math.pi), rot=sp * 120)
    # слова: выезжают снизу по очереди
    for i, ((im, pad), ws, we) in enumerate(words):
        p = prog(t, st - 0.05 + i * 0.05, 0.28)
        if p <= 0:
            continue
        dy = 40 * (1 - ease_out(p)) - 20 * (1 - a_out)
        sc = k * (1.06 if i == idx and t < we + 0.1 else 1.0) * (0.9 + 0.1 * ease_back(p, 2))
        paste(c, im, xs[i], SUB_Y + dy, a_out * clamp(p * 2), sc)


_mask_cache = {}


def rounded_mask(w, h, r):
    k = (w, h, r)
    if k not in _mask_cache:
        m = Image.new("L", (w * 2, h * 2), 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, w * 2, h * 2), r * 2, fill=255)
        _mask_cache[k] = m.resize((w, h), Image.LANCZOS)
    return _mask_cache[k]


def braces_card(c, t, br_frame):
    """Вставка: карточка с анимацией брекетов и ценой поверх размытого видео."""
    a, b = BRACES
    p_in = ease_out(prog(t, a, 0.4))
    p_out = ease_in_out(prog(t, b - 0.35, 0.35))
    if p_in <= 0 or p_out >= 1:
        return c
    # затемнённый и размытый фон
    dim = c.filter(ImageFilter.GaussianBlur(18 * p_in * (1 - p_out)))
    shade = Image.new("RGBA", (W, H), NAVY + (int(150 * p_in * (1 - p_out)),))
    dim.alpha_composite(shade)
    c = dim
    size = 900
    sq = br_frame.resize((size, size), Image.LANCZOS).convert("RGBA")
    sq.putalpha(rounded_mask(size, size, 60))
    border = pill(size + 24, size + 24, GOLD + (255,), r=70)
    scale = (0.6 + 0.4 * ease_back(prog(t, a, 0.5), 1.6)) * (1 - 0.3 * p_out)
    alpha = clamp(p_in * 1.4) * (1 - p_out)
    cy = 830 - 300 * p_out
    paste(c, border, W / 2, cy, alpha, scale)
    paste(c, sq, W / 2, cy, alpha, scale)
    # плашка с ценой
    pp = prog(t, 8.45, 0.45)
    if pp > 0:
        badge = pill(620, 150, RED + (255,), r=75)
        bs = ease_back(pp, 2.4) * (1 - p_out)
        paste(c, badge, W / 2, 1500, clamp(pp * 2) * (1 - p_out), bs)
        paste(c, gold_text(PRICE + "-ден", 92, 5), W / 2, 1500, clamp(pp * 2) * (1 - p_out), bs)
        lbl = label("БРЕКЕТ ЖҮЙЕСІ", 54, WHITE, 5, (0, 0, 0))
        paste(c, lbl, W / 2, 1385, clamp(pp * 2) * (1 - p_out), bs)
    return c


def doctor(frame, t, br_frame):
    """t — время внутри видео доктора."""
    c = frame.convert("RGBA")
    if BRACES[0] <= t < BRACES[1] and br_frame is not None:
        c = braces_card(c, t, br_frame)
    snow(c, t, 0.8, 0.6)
    garland(c, INTRO + t)
    # во время цены на экране субтитры не нужны — цену показывает плашка
    if not (8.45 <= t < BRACES[1] - 0.3):
        subtitles(c, t)
    # кнопка «Подробнее» в конце — подсказка вниз
    pa = prog(t, 13.6, 0.4)
    if pa > 0:
        bob = 18 * math.sin(t * 9)
        arrow = _arrow()
        paste(c, arrow, W / 2, 1640 + bob, pa)
    return c


def _arrow():
    k = "arrow"
    if k not in E._cache:
        s = 140
        im = Image.new("RGBA", (s * 2, s * 2), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for off, col in ((10, (0, 0, 0, 120)), (0, YELLOW + (255,))):
            d.polygon([(s * 0.55, s * 0.5 + off), (s * 1.45, s * 0.5 + off), (s, s * 1.2 + off)], fill=col)
            d.rectangle((s * 0.82, 0 + off, s * 1.18, s * 0.55 + off), fill=col)
        E._cache[k] = im.resize((s, s), Image.LANCZOS)
    return E._cache[k]


def outro(t, last):
    """t — время от начала финала; last — последний кадр доктора (для перехода)."""
    c = BG.copy()
    snow(c, t + 20, 0.9)
    garland(c, INTRO + 15.5 + t)
    letters_in(c, OUTRO_TITLE[0], 100, W / 2, 640, 0.25, t, col=WHITE)
    letters_in(c, OUTRO_TITLE[1], 116, W / 2, 770, 0.55, t, col=GOLD, stroke_col=(110, 40, 0))
    p = prog(t, 1.2, 0.45)
    if p > 0:
        paste(c, pill(760, 120, (255, 255, 255, 40), r=60, shadow=False), W / 2, 960, p, ease_back(p, 2))
        paste(c, label(OUTRO_BADGE, 56, WHITE, 0), W / 2, 960, p, ease_back(p, 2))
    p = prog(t, 1.7, 0.5)
    if p > 0:
        pulse = 1 + 0.05 * math.sin(max(0, t - 2.2) * 7)
        paste(c, pill(640, 150, RED + (255,), r=75), W / 2, 1230, p, ease_back(p, 2.2) * pulse)
        paste(c, label(OUTRO_BUTTON + "  ›", 72, WHITE, 0), W / 2, 1230, p, ease_back(p, 2.2) * pulse)
        paste(c, _arrow(), W / 2, 1450 + 18 * math.sin(t * 9), p)
    glints(c, t + 3)
    # переход: последний кадр доктора уменьшается и улетает вверх в открытку
    pt = ease_in_out(prog(t, 0, 0.5))
    if pt < 1:
        s = 1 - 0.7 * pt
        im = last.resize((int(W * s), int(H * s)), Image.LANCZOS).convert("RGBA")
        im.putalpha(rounded_mask(im.width, im.height, int(80 * pt)))
        paste(c, im, W / 2, H / 2 - 600 * pt, 1 - pt)
    return c


def intro_to_doctor(card, frame, t):
    """Круговое раскрытие видео доктора из открытки (t — время видео доктора)."""
    p = ease_in_out(prog(t, 0, 0.55))
    if p >= 1:
        return frame
    r = int(BAUBLE_R + p * (math.hypot(W, H) / 2 + 100 - BAUBLE_R))
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).ellipse((W / 2 - r, 970 - r, W / 2 + r, 970 + r), fill=255)
    m = m.filter(ImageFilter.GaussianBlur(6))
    out = card.copy()
    out.paste(frame, (0, 0), m)
    return out


# --------------------------- музыка --------------------------------
def make_music(path, dur, speech, sr=48000):
    """«Jingle Bells» (J. Pierpont, 1857 — общественное достояние), своя аранжировка:
    челеста-колокольчики, фортепиано, бас, мягкие барабаны, бубенцы, реверберация.
    speech=(start, end) — музыка приглушается под голос."""
    n = int(dur * sr)
    out = np.zeros(n)
    rng = np.random.default_rng(3)
    bpm = 136
    beat = 60 / bpm
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)

    def add(t, sig, v=1.0):
        i = int(t * sr)
        if i >= n or i < 0:
            return
        j = min(n, i + len(sig))
        out[i:j] += v * sig[: j - i]

    def celesta(f, d):
        m = int((d + 1.2) * sr)
        s = np.arange(m) / sr
        env = np.exp(-s * 2.6) * (1 - np.exp(-s * 600))
        return env * (np.sin(2 * np.pi * f * s) + 0.35 * np.sin(2 * np.pi * 2 * f * s) * np.exp(-s * 3)
                      + 0.18 * np.sin(2 * np.pi * 4.07 * f * s) * np.exp(-s * 9))

    def piano(f, d):
        m = int((d + 0.6) * sr)
        s = np.arange(m) / sr
        env = np.exp(-s * 3.5) * (1 - np.exp(-s * 300)) * np.clip((d + 0.6 - s) / 0.3, 0, 1)
        return env * sum(np.sin(2 * np.pi * f * k * s * (1 + 0.0004 * k)) / k ** 1.4 for k in range(1, 6))

    def bass(f, d):
        m = int(d * sr)
        s = np.arange(m) / sr
        env = np.exp(-s * 2.2) * (1 - np.exp(-s * 200)) * np.clip((d - s) / 0.05, 0, 1)
        return env * (np.sin(2 * np.pi * f * s) + 0.3 * np.sin(2 * np.pi * 2 * f * s))

    def kick():
        s = np.arange(int(0.3 * sr)) / sr
        return np.sin(2 * np.pi * (50 + 90 * np.exp(-s * 30)) * s) * np.exp(-s * 12)

    def snap():
        s = np.arange(int(0.18 * sr)) / sr
        nz = rng.normal(0, 1, len(s))
        nz = nz - np.convolve(nz, np.ones(4) / 4, "same")
        return nz * np.exp(-s * 28) + 0.4 * np.sin(2 * np.pi * 190 * s) * np.exp(-s * 30)

    def sleigh(v):
        s = np.arange(int(0.16 * sr)) / sr
        nz = rng.normal(0, 1, len(s))
        hp = nz - np.convolve(nz, np.ones(3) / 3, "same")
        shimmer = 1 + 0.6 * np.sin(2 * np.pi * 38 * s)
        return v * hp * shimmer * np.exp(-s * 26)

    # мелодия припева (нота MIDI, длительность в долях)
    A4 = [(76, 1), (76, 1), (76, 2), (76, 1), (76, 1), (76, 2),
          (76, 1), (79, 1), (72, 1.5), (74, .5), (76, 4)]
    mel = (A4 + [(77, 1), (77, 1), (77, 1.5), (77, .5), (77, 1), (76, 1), (76, 1), (76, .5), (76, .5),
                 (76, 1), (74, 1), (74, 1), (76, 1), (74, 2), (79, 2)]
           + A4 + [(77, 1), (77, 1), (77, 1.5), (77, .5), (77, 1), (76, 1), (76, 1), (76, .5), (76, .5),
                   (79, 1), (79, 1), (77, 1), (74, 1), (72, 4)])
    # аккорды по тактам: C C C C F C D7 G7 | C C C C F C G7 C
    CH = {"C": (48, [60, 64, 67]), "F": (41, [57, 60, 65]), "D7": (50, [57, 60, 66]),
          "G7": (43, [59, 62, 65]), "G": (43, [59, 62, 67])}
    bars = ["C", "C", "C", "C", "F", "C", "D7", "G7", "C", "C", "C", "C", "F", "C", "G7", "C"]

    # 2 доли вступления (бубенцы), затем припев по кругу
    t0 = 2 * beat
    for b in range(4):
        add(b * beat / 2, sleigh(0.1))
        add(b * beat / 2 + beat / 4, sleigh(0.05))
    loop = 0
    while t0 + loop * 64 * beat < dur:
        base = t0 + loop * 64 * beat
        t = base
        for f, d in mel:
            add(t, celesta(hz(f), d * beat), 0.16)
            add(t, celesta(hz(f + 12), d * beat), 0.035)   # октава выше — «блеск»
            t += d * beat
        for bi, name in enumerate(bars):
            root, chord = CH[name]
            bt = base + bi * 4 * beat
            for q in range(4):
                tq = bt + q * beat
                if q % 2 == 0:   # «ум»: бас + бочка
                    add(tq, bass(hz(root if q == 0 else root + 7), beat * 0.95), 0.22)
                    add(tq, kick(), 0.22)
                else:            # «па»: аккорд + щелчок
                    for m in chord:
                        add(tq, piano(hz(m), beat * 0.6), 0.05)
                    add(tq, snap(), 0.06)
                add(tq, sleigh(0.07))
                add(tq + beat / 2, sleigh(0.045))
        loop += 1
    # реверберация (затухающий шум как импульсная характеристика)
    ir_len = int(1.6 * sr)
    ir = rng.normal(0, 1, ir_len) * np.exp(-np.arange(ir_len) / sr * 4.0)
    ir /= np.sqrt((ir ** 2).sum())
    L = 1 << int(np.ceil(np.log2(n + ir_len)))
    wet = np.fft.irfft(np.fft.rfft(out, L) * np.fft.rfft(ir, L), L)[:n]
    out = out + 0.22 * wet
    # приглушение под голос и плавные края
    tt = np.arange(n) / sr
    a, b = speech
    duck = 1 - 0.74 * np.clip(np.minimum((tt - a + 0.3) / 0.3, (b + 0.4 - tt) / 0.4), 0, 1)
    fade = np.clip(np.minimum(tt / 0.05, (dur - tt) / 1.5), 0, 1)
    out = out / max(1e-6, np.abs(out).max()) * 0.6 * MUSIC_VOL
    out = np.clip(out * duck * fade, -1, 1)
    pcm = (out * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


# --------------------------- рендер --------------------------------
def braces_frames(src, rng=BRACES_SRC, length=BRACES[1] - BRACES[0], size=900):
    """Квадратные кадры анимации брекетов: отрезок rng, растянутый/ускоренный до length секунд."""
    a, b = rng
    speed = (b - a) / length
    cmd = ["ffmpeg", "-v", "error", "-ss", str(a), "-t", str(b - a), "-i", src,
           "-vf", f"setpts=PTS/{speed:.4f},fps={FPS},crop=min(iw\\,ih):min(iw\\,ih),scale={size}:{size}",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(cmd, stdout=subprocess.PIPE, check=True).stdout
    sz = size * size * 3
    return [Image.frombuffer("RGB", (size, size), raw[i:i + sz]) for i in range(0, len(raw) - sz + 1, sz)]


def render(doc_src, br_src, times=None):
    os.makedirs(OUT_DIR, exist_ok=True)
    doc_dur = E.probe_duration(doc_src)
    brf = braces_frames(br_src)
    HOOK_FRAMES[:] = braces_frames(br_src, HOOK_SRC, INTRO + 0.6, 2 * BAUBLE_R)
    total = INTRO + doc_dur + OUTRO

    def br_at(td):
        i = int((td - BRACES[0]) * FPS)
        return brf[min(max(i, 0), len(brf) - 1)] if BRACES[0] <= td < BRACES[1] else None

    def frame_at(t, doc_iter, state):
        if t < INTRO:
            return intro(t)
        td = t - INTRO
        if td < doc_dur:
            fr = next(doc_iter, None)
            if fr is None:
                fr = state["last_raw"]
            state["last_raw"] = fr
            c = doctor(fr, td, br_at(td))
            state["last"] = c
            if td < 0.6:
                c = intro_to_doctor(intro(t), c, td)
            return c
        return outro(t - INTRO - doc_dur, state["last"])

    if times is not None:
        for t in times:
            st = {}
            if t >= INTRO:
                td = min(t - INTRO, doc_dur - 0.05)
                it = E.read_frames(doc_src, start=td)
            else:
                it = iter(())
            if t >= INTRO + doc_dur:
                st["last_raw"] = next(E.read_frames(doc_src, start=doc_dur - 0.1))
                st["last"] = doctor(st["last_raw"], doc_dur - 0.1, None)
            frame_at(t, it, st).convert("RGB").save(os.path.join(OUT_DIR, f"ny_prev_{t:05.2f}.png"))
            print("превью", t)
        return

    music = os.path.join(OUT_DIR, "_music.wav")
    make_music(music, total, (INTRO, INTRO + doc_dur))
    tmp = os.path.join(OUT_DIR, "_ny_video.mp4")
    out = os.path.join(OUT_DIR, "new_year_card.mp4")
    enc = subprocess.Popen([
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", tmp],
        stdin=subprocess.PIPE)
    doc_iter = E.read_frames(doc_src)
    state = {}
    nframes = int(round(total * FPS))
    for i in range(nframes):
        enc.stdin.write(frame_at(i / FPS, doc_iter, state).convert("RGB").tobytes())
        if i % 60 == 0:
            print(f"кадр {i}/{nframes}")
    enc.stdin.close()
    enc.wait()
    ms = int(INTRO * 1000)
    subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-i", tmp, "-i", doc_src, "-i", music,
        "-filter_complex",
        f"[1:a]aresample=48000,highpass=f=70,acompressor=threshold=-20dB:ratio=3:attack=5:release=80,"
        f"loudnorm=I=-15:TP=-1.5:LRA=9,aresample=48000,adelay={ms}:all=1[v];"
        "[2:a]aresample=48000[m];[v][m]amix=inputs=2:normalize=0:duration=longest,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]",
        "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-t", f"{total:.3f}", "-movflags", "+faststart", out], check=True)
    os.remove(tmp)
    os.remove(music)
    print("Готово:", out)


if __name__ == "__main__":
    if len(sys.argv) > 3 and sys.argv[3] == "preview":
        render(sys.argv[1], sys.argv[2], [float(x) for x in sys.argv[4:]])
    else:
        render(sys.argv[1], sys.argv[2])
