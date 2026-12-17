#!/usr/bin/env python3
"""Анимированный рекламный ролик из 6 картинок-инфографик — ASYLBEK DENTAL, Шымкент.

Берём иллюстрации из картинок (src/lookok/*.jpg), старый текст полностью убираем
(кроп + плашки поверх подписей) и пишем новый на казахском с анимацией.
1080x1920 (9:16), 30 fps, ~22 сек, музыка синтезируется.

Запуск:  python3 make_visual_reel.py               → out/visual_reel.mp4
Превью:  python3 make_visual_reel.py preview 3 7 11 16 20
"""
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, "src", "lookok")
OUT_DIR = os.path.join(ROOT, "out")
F_HEAD = os.path.join(ROOT, "fonts", "Oswald.ttf")
F_TEXT = os.path.join(ROOT, "fonts", "Geologica.ttf")

# ============================ НАСТРОЙКИ ============================
CLINIC_NAME = "ASYLBEK DENTAL"
CLINIC_ADDRESS = "Шымкент қ., Қожанов к-сі, 2/5"
CLINIC_PHONE = ""        # например "+7 700 000 00 00" — пусто = не показывать
FOOTER = "ASYLBEK DENTAL  •  ШЫМКЕНТ"
# Длительности слайдов, сек
DURS = [4.5, 4.2, 4.2, 4.6, 4.3]
SFX = True               # звуки на появление текста (вжух, клики, печать, поп)
MUSIC_STYLE = "tech"     # "tech" — кинематографичная электроника, "house" — поп-хаус
# ===================================================================

W, H, FPS = 1080, 1920, 30
XF = 0.4                                   # длительность перехода
STARTS = [0.0]
for d in DURS[:-1]:
    STARTS.append(STARTS[-1] + d)
DUR = STARTS[-1] + DURS[-1]

BG0 = (6, 11, 20)
BG1 = (12, 24, 38)
BLUE = (56, 182, 232)
BLUE_D = (28, 120, 170)
WHITE = (255, 255, 255)
GREY = (170, 186, 204)


# ----------------------------- helpers -----------------------------
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease_out(t):
    t = clamp(t)
    return 1 - (1 - t) ** 3


def ease_in_out(t):
    t = clamp(t)
    return 4 * t ** 3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def ease_back(t):
    t = clamp(t)
    return 1 + 2.70158 * (t - 1) ** 3 + 1.70158 * (t - 1) ** 2


def prog(t, start, dur):
    return clamp((t - start) / dur)


_fonts = {}


def font(path, size, weight):
    key = (path, size, weight)
    if key not in _fonts:
        f = ImageFont.truetype(path, size)
        f.set_variation_by_name(weight)
        _fonts[key] = f
    return _fonts[key]


def head(size, weight="Bold"):
    return font(F_HEAD, size, weight)


def body(size, weight="Regular"):
    return font(F_TEXT, size, weight)


_tcache = {}


def rich(text, f, base=WHITE, accent=BLUE, spacing=0, glow=False):
    """Строка с акцентами: слова в [скобках] — голубым."""
    key = (text, id(f), base, accent, spacing, glow)
    if key in _tcache:
        return _tcache[key]
    parts, cur, acc = [], "", False
    for ch in text:
        if ch in "[]":
            if cur:
                parts.append((cur, acc))
            cur, acc = "", ch == "["
        else:
            cur += ch
    if cur:
        parts.append((cur, acc))
    asc, desc = f.getmetrics()
    full = "".join(p for p, _ in parts)
    width = int(f.getlength(full) + spacing * len(full)) + 40
    img = Image.new("RGBA", (width, asc + desc + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x = 20
    glow_l = Image.new("RGBA", img.size, (0, 0, 0, 0)) if glow else None
    for txt, a in parts:
        col = accent if a else base
        if spacing:
            for c in txt:
                d.text((x, 20), c, font=f, fill=col)
                if glow and a:
                    ImageDraw.Draw(glow_l).text((x, 20), c, font=f, fill=col + (255,))
                x += f.getlength(c) + spacing
        else:
            d.text((x, 20), txt, font=f, fill=col)
            if glow and a:
                ImageDraw.Draw(glow_l).text((x, 20), txt, font=f, fill=col + (255,))
            x += f.getlength(txt)
    if glow:
        g = glow_l.filter(ImageFilter.GaussianBlur(14))
        g.putalpha(g.getchannel("A").point(lambda v: int(v * 0.8)))
        g.alpha_composite(img)
        img = g
    img = img.crop((0, 0, int(x) + 20, img.height))
    _tcache[key] = img
    return img


def paste(canvas, img, x, y, alpha=1.0, scale=1.0, anchor="c", fast=False):
    if alpha <= 0.003 or scale <= 0.01:
        return
    if abs(scale - 1) > 1e-3:
        img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))),
                         Image.BILINEAR if fast else Image.LANCZOS)
    if alpha < 0.997:
        img = img.copy()
        img.putalpha(img.getchannel("A").point(lambda v: int(v * alpha)))
    if anchor == "c":
        x, y = x - img.width / 2, y - img.height / 2
    elif anchor == "l":
        y = y - img.height / 2
    canvas.alpha_composite(img, (int(round(x)), int(round(y))))


def wipe(canvas, img, x, y, p, anchor="c"):
    """Строка «выезжает» снизу из-под невидимой маски."""
    if p <= 0:
        return
    e = ease_out(p)
    off = int((1 - e) * img.height * 0.9)
    part = img.crop((0, 0, img.width, img.height - off))
    if anchor == "c":
        x = x - img.width / 2
    canvas.alpha_composite(part, (int(x), int(y - img.height / 2 + off)))


_box = {}


def rbox(w, h, r, fill=None, outline=None, width=2, ss=2):
    key = (w, h, r, fill, outline, width)
    if key not in _box:
        img = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
        ImageDraw.Draw(img).rounded_rectangle((width * ss, width * ss, (w - width) * ss, (h - width) * ss),
                                              r * ss, fill=fill, outline=outline, width=width * ss)
        _box[key] = img.resize((w, h), Image.LANCZOS)
    return _box[key]


# --------------------------- background ----------------------------
def make_bg():
    y = np.linspace(0, 1, H)[:, None, None]
    x = np.linspace(-1, 1, W)[None, :, None]
    base = np.array(BG0) * (1 - y) + np.array(BG1) * y
    vign = 1 - 0.35 * (x ** 2)
    arr = np.broadcast_to(base * vign, (H, W, 3)).astype(np.uint8)
    img = Image.fromarray(arr).convert("RGBA")
    d = ImageDraw.Draw(img)
    for gx in range(0, W, 90):
        d.line([(gx, 0), (gx, H)], fill=(40, 70, 100, 18))
    for gy in range(0, H, 90):
        d.line([(0, gy), (W, gy)], fill=(40, 70, 100, 18))
    return img


BG = make_bg()
_rng = np.random.default_rng(3)
PARTS = [(_rng.uniform(0, W), _rng.uniform(0, H), _rng.uniform(1.5, 4), _rng.uniform(8, 30), _rng.uniform(0, 6))
         for _ in range(45)]


def draw_particles(c, t):
    d = ImageDraw.Draw(c)
    for x, y, r, sp, ph in PARTS:
        yy = (y - t * sp) % H
        a = int(60 + 60 * math.sin(t * 1.5 + ph))
        d.ellipse((x - r, yy - r, x + r, yy + r), fill=BLUE + (a,))


def frame_lines(c):
    """HUD-уголки по краям кадра."""
    d = ImageDraw.Draw(c)
    col = BLUE + (110,)
    for (x, y, sx, sy) in [(36, 36, 1, 1), (W - 36, 36, -1, 1), (36, H - 36, 1, -1), (W - 36, H - 36, -1, -1)]:
        d.line([(x, y + sy * 60), (x, y), (x + sx * 60, y)], fill=col, width=3)


def footer(c, a=1.0):
    im = rich(FOOTER, body(30, "Medium"), base=GREY, spacing=4)
    paste(c, im, W / 2, 1855, a)
    d = ImageDraw.Draw(c)
    half = im.width / 2 + 20
    d.line([(70, 1855), (W / 2 - half, 1855)], fill=(90, 110, 130, int(160 * a)), width=2)
    d.line([(W / 2 + half, 1855), (W - 70, 1855)], fill=(90, 110, 130, int(160 * a)), width=2)


# ------------------------------ images -----------------------------
_layers = {}


def layer(name, box, scale, feather=(60, 60, 60, 60), covers=()):
    """Кроп иллюстрации: старые подписи закрашены, края растушёваны."""
    key = (name, box, scale)
    if key in _layers:
        return _layers[key]
    im = Image.open(os.path.join(SRC, name)).convert("RGBA")
    d = ImageDraw.Draw(im)
    for (x0, y0, x1, y1) in covers:
        d.rounded_rectangle((x0, y0, x1, y1), (y1 - y0) // 2, fill=(12, 22, 34, 255))
    im = im.crop(box)
    im = im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS)
    w, h = im.size
    m = np.ones((h, w))
    l, t, r, b = feather
    if l:
        m *= np.clip(np.arange(w) / l, 0, 1)[None, :]
    if r:
        m *= np.clip((w - 1 - np.arange(w)) / r, 0, 1)[None, :]
    if t:
        m *= np.clip(np.arange(h) / t, 0, 1)[:, None]
    if b:
        m *= np.clip((h - 1 - np.arange(h)) / b, 0, 1)[:, None]
    a = np.array(im.getchannel("A"), float) * (m ** 1.5)
    im.putalpha(Image.fromarray(a.astype(np.uint8)))
    _layers[key] = im
    return im


def show_layer(c, lay, cx, cy, t, t_in=0.25, extra=None, scan=True):
    """Появление с наездом + медленный зум + световая полоса-сканер."""
    p = ease_out(prog(t, t_in, 0.8))
    if p <= 0:
        return
    img = lay
    if extra or scan:
        img = lay.copy()
        if scan:
            sp = prog(t, t_in + 0.5, 1.3)
            if 0 < sp < 1:
                band = Image.new("RGBA", img.size, (0, 0, 0, 0))
                yb = int(sp * (img.height + 200) - 100)
                bd = ImageDraw.Draw(band)
                bd.rectangle((0, yb - 3, img.width, yb + 3), fill=BLUE + (200,))
                band = band.filter(ImageFilter.GaussianBlur(10))
                bd = ImageDraw.Draw(band)
                bd.line([(0, yb), (img.width, yb)], fill=(170, 230, 255, 230), width=2)
                band.putalpha(Image.fromarray((np.array(band.getchannel("A"), float) *
                                               (np.array(lay.getchannel("A"), float) / 255)).astype(np.uint8)))
                img.alpha_composite(band)
        if extra:
            extra(img, t)
    s = 1.08 - 0.08 * p + 0.035 * prog(t, t_in + 0.8, 4.0)
    paste(c, img, cx, cy, p, s, fast=True)


def pill(img, x, yc, w, h, text, p, sub=None):
    """Подпись-«пилюля» на иллюстрации (координаты слоя)."""
    if p <= 0:
        return
    e = ease_back(p)
    box = rbox(int(w), int(h), int(h / 2), fill=(10, 20, 32, 245), outline=BLUE + (255,), width=3)
    tx = rich(text, head(int(h * 0.5), "Medium"), spacing=1)
    tile = box.copy()
    if sub:
        paste(tile, tx, w / 2, h * 0.36)
        paste(tile, rich(sub, body(int(h * 0.26), "Medium"), base=BLUE), w / 2, h * 0.7)
    else:
        paste(tile, tx, w / 2, h / 2 - 2)
    paste(img, tile, x + w / 2, yc, clamp(p * 2), 0.7 + 0.3 * e)


# ------------------------------ text blocks ------------------------
def tag(c, t, text, y=118):
    p = ease_out(prog(t, 0.1, 0.5))
    im = rich(text, body(32, "Medium"), base=GREY, accent=BLUE, spacing=3)
    paste(c, im, W / 2 - (1 - p) * 60, y, p)


def title(c, t, lines, y0, size=138, step=0.13, t0=0.2, anchor="c", x=W / 2, lh=1.08, max_w=W - 110):
    for i, ln in enumerate(lines):
        sz = size
        while sz > 40 and head(sz).getlength(ln.replace("[", "").replace("]", "")) > max_w:
            sz -= 4
        im = rich(ln, head(sz), glow=True)
        wipe(c, im, x, y0 + i * size * lh, prog(t, t0 + i * step, 0.55), anchor)


def subtitle(c, t, lines, y0, size=38, t0=0.6, x=W / 2, anchor="c"):
    a = ease_out(prog(t, t0, 0.5))
    for i, ln in enumerate(lines):
        im = rich(ln, body(size, "Regular"), base=(210, 222, 235))
        paste(c, im, x if anchor == "c" else x, y0 + i * size * 1.35 + (1 - a) * 20, a, anchor=anchor)


def bottom(c, t, lines, y0=1640, size=74, t0=1.5):
    for i, ln in enumerate(lines):
        im = rich(ln, head(size, "Bold"), glow=True)
        wipe(c, im, W / 2, y0 + i * size * 1.15, prog(t, t0 + i * 0.15, 0.55))


def icon(kind, size=64):
    s = 3
    img = Image.new("RGBA", (size * s, size * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    S = size * s
    d.rounded_rectangle((3, 3, S - 3, S - 3), 14 * s, outline=BLUE + (255,), width=3 * s)
    c = S / 2
    w = 4 * s
    if kind == "target":
        for r in (0.3, 0.17):
            d.ellipse((c - S * r, c - S * r, c + S * r, c + S * r), outline=WHITE, width=w)
        d.line([(c, S * 0.12), (c, S * 0.32)], fill=WHITE, width=w)
        d.line([(c, S * 0.68), (c, S * 0.88)], fill=WHITE, width=w)
    elif kind == "shield":
        d.polygon([(c, S * 0.18), (S * 0.76, S * 0.3), (S * 0.72, S * 0.6), (c, S * 0.84), (S * 0.28, S * 0.6),
                   (S * 0.24, S * 0.3)], outline=WHITE, width=w)
        d.line([(S * 0.38, S * 0.5), (S * 0.47, S * 0.6), (S * 0.64, S * 0.4)], fill=BLUE, width=w)
    elif kind == "tooth":
        d.rounded_rectangle((S * 0.26, S * 0.2, S * 0.74, S * 0.55), 12 * s, outline=WHITE, width=w)
        d.line([(S * 0.32, S * 0.52), (S * 0.36, S * 0.82)], fill=WHITE, width=w)
        d.line([(S * 0.68, S * 0.52), (S * 0.64, S * 0.82)], fill=WHITE, width=w)
    elif kind == "check":
        d.line([(S * 0.28, S * 0.52), (S * 0.44, S * 0.68), (S * 0.74, S * 0.34)], fill=WHITE, width=w)
    return img.resize((size, size), Image.LANCZOS)


# ------------------------------ slides -----------------------------
def slide1(c, t):
    """Хук: имплант и коронка справа, заголовок слева."""
    lay = layer("1_implant.jpg", (440, 370, 736, 1120), 1.85, feather=(200, 90, 0, 140))
    show_layer(c, lay, W - lay.width / 2 + 10, 1010, t, 0.15)
    p = ease_out(prog(t, 0.05, 0.4))
    paste(c, rich(CLINIC_NAME, body(32, "SemiBold"), base=WHITE, spacing=6), 70, 118, p, anchor="l")
    title(c, t, ["ТІС ЖОҚ", "ПА?", "[ШЕШІМІ —]", "[ИМПЛАНТ!]"], 300, size=128, x=56, anchor="l", lh=1.12,
          max_w=490)
    subtitle(c, t, ["Бір тістен бастап", "толық жаққа дейін"], 960, size=38, t0=0.8, x=70, anchor="l")
    # блок преимуществ
    a = ease_out(prog(t, 1.2, 0.5))
    if a > 0:
        paste(c, rbox(520, 470, 26, fill=(10, 20, 32, 200), outline=(70, 110, 150, 255), width=2),
              60, 1080 + (1 - a) * 30, a, anchor="tl")
        paste(c, rich("[ИМПЛАНТТАУДЫҢ]", head(36, "Medium")), 86, 1125, a, anchor="l")
        paste(c, rich("АРТЫҚШЫЛЫҒЫ", head(36, "Medium")), 86, 1170, a, anchor="l")
    items = [("tooth", "ТАБИҒИ КӨРІНІС", "өз тісіңіздей"),
             ("shield", "БЕРІК БЕКІТУ", "сүйекпен бірігеді"),
             ("target", "ҚАЛЫПТЫ ШАЙНАУ", "кез келген тағам")]
    for i, (k, t1, t2) in enumerate(items):
        q = ease_out(prog(t, 1.5 + i * 0.2, 0.45))
        y = 1255 + i * 100
        dx = (1 - q) * -40
        paste(c, icon(k, 70), 120 + dx, y, q)
        paste(c, rich(t1, head(34, "Medium")), 165 + dx, y - 14, q, anchor="l")
        paste(c, rich(t2, body(26), base=GREY), 165 + dx, y + 22, q, anchor="l")
    bottom(c, t, ["СІЗДІҢ КҮЛКІҢІЗ —", "[БІЗДІҢ МІНДЕТІМІЗ]"], y0=1660, size=72, t0=2.0)


def slide3(c, t):
    s = 1.42
    lay = layer("4_layers.jpg", (0, 398, 736, 1030), s, feather=(0, 30, 40, 80),
                covers=[(555, 452, 728, 501), (555, 542, 728, 591), (555, 631, 728, 680), (555, 723, 728, 772),
                        (552, 812, 728, 880), (552, 910, 728, 978)])

    def labels(img, tt):
        ls = [(476, "КОРОНКА", None), (566, "АБАТМЕНТ", None), (655, "ҚЫЗЫЛ ИЕК", None),
              (747, "ИМПЛАНТ", None), (846, "СҮЙЕК", "қатты қабат"), (944, "СҮЙЕК", "кеуекті қабат")]
        for i, (yc, txt, sub) in enumerate(ls):
            h = 64 if sub else 48
            pill(img, 552 * s, (yc - 398) * s, 176 * s, h * s, txt, prog(tt, 1.0 + i * 0.15, 0.4), sub)

    tag(c, t, "[01]  •  ИМПЛАНТ ҚҰРЫЛЫМЫ")
    title(c, t, ["ИМПЛАНТ", "[ҚАЛАЙ ҚОЙЫЛАДЫ?]"], 245, size=126)
    subtitle(c, t, ["Әр бөлшегі табиғи тістің орнын басады"], 500, size=36)
    a = ease_out(prog(t, 0.5, 0.4))
    paste(c, rich("СЫРТЫНАН", head(40, "Medium"), base=GREY, spacing=3), 240, 575, a)
    paste(c, rich("[ІШІНЕН]", head(40, "Medium"), spacing=3), 690, 575, a)
    show_layer(c, lay, W / 2, 1075, t, 0.3, extra=labels)
    bottom(c, t, ["[ТАБИҒИ ТІСТЕЙ] КӨРІНЕДІ,", "[ТАБИҒИ ТІСТЕЙ] ШАЙНАЙДЫ"], y0=1660, size=66, t0=1.8)


def slide5(c, t):
    lay = layer("5_clinic.jpg", (15, 362, 722, 762), 1.42, feather=(20, 20, 20, 20))
    tag(c, t, "[02]  •  БІЗДІҢ КЛИНИКА")
    title(c, t, ["ЗАМАНАУИ", "[КЛИНИКА]"], 245, size=138)
    subtitle(c, t, ["Шымкент қаласындағы " + CLINIC_NAME], 505, size=36)
    a = ease_out(prog(t, 0.4, 0.4))
    paste(c, rich("КАБИНЕТ", head(46, "Medium"), spacing=3), 290, 600, a)
    paste(c, rich("[ЕМДЕУ]", head(46, "Medium"), spacing=3), 790, 600, a)
    show_layer(c, lay, W / 2, 940, t, 0.3)
    cols = [(60, [("Заманауи жабдық", "check"), ("Стерильділік", "shield")]),
            (565, [("Дәл жоспарлау", "target"), ("Сапалы материал", "tooth")])]
    for ci, (x0, its) in enumerate(cols):
        q0 = ease_out(prog(t, 1.0 + ci * 0.15, 0.4))
        paste(c, rbox(455, 250, 24, fill=(10, 20, 32, 210), outline=(70, 110, 150, 255), width=2),
              x0, 1270 + (1 - q0) * 30, q0, anchor="tl")
        for i, (txt, k) in enumerate(its):
            q = ease_out(prog(t, 1.2 + ci * 0.15 + i * 0.15, 0.4))
            y = 1340 + i * 110
            paste(c, icon(k, 64), x0 + 64, y, q)
            paste(c, rich(txt, body(32, "Medium")), x0 + 104, y, q, anchor="l")
    bottom(c, t, ["СІЗДІҢ ТІСІҢІЗ —", "[СЕНІМДІ ҚОЛДА]"], y0=1645, size=78, t0=1.9)


def slide6(c, t):
    tag(c, t, "[03]  •  ҚЫЗМЕТТЕР")
    title(c, t, ["БАРЛЫҒЫ", "[БІР ЖЕРДЕ]"], 245, size=138)
    subtitle(c, t, ["Диагностикадан протездеуге дейін"], 505, size=36)
    cards = [((30, 448, 245, 772), "ДИАГНОСТИКА", "Дәл тексеру"),
             ((262, 448, 476, 772), "ЕМДЕУ", "Тіс арнасын емдеу"),
             ((492, 448, 708, 772), "ПРОТЕЗДЕУ", "Коронка қою")]
    for i, (box, t1, t2) in enumerate(cards):
        q = ease_back(prog(t, 0.4 + i * 0.18, 0.55))
        if q <= 0:
            continue
        cw, ch = 316, 700
        tile = rbox(cw, ch, 26, fill=(10, 20, 32, 255), outline=(90, 140, 185, 255), width=3).copy()
        img = layer(f"6_cards.jpg", box, 1.38, feather=(0, 30, 0, 30))
        paste(tile, img, cw / 2, 330)
        paste(tile, rich(t1, head(40, "Bold"), spacing=1), cw / 2, 70)
        d = ImageDraw.Draw(tile)
        d.line([(30, 590), (cw - 30, 590)], fill=BLUE + (200,), width=3)
        paste(tile, rich(t2, body(28, "Medium"), base=(220, 230, 240)), cw / 2, 637)
        x = 200 + i * 340
        paste(c, tile, x, 990 + (1 - clamp(q)) * 120, clamp(q * 1.5), 0.9 + 0.1 * q)
    bottom(c, t, ["[КЕҢЕСКЕ] ЖАЗЫЛЫҢЫЗ"], y0=1480, size=92, t0=1.4)
    a = ease_out(prog(t, 1.8, 0.4))
    d = ImageDraw.Draw(c)
    im = rich("ДИРЕКТКЕ [ЖАЗЫҢЫЗ]", body(32, "SemiBold"), spacing=4)
    paste(c, im, W / 2, 1580, a)
    if a > 0:
        hw = im.width / 2 + 20
        d.line([(100, 1580), (W / 2 - hw, 1580)], fill=BLUE + (int(200 * a),), width=2)
        d.line([(W / 2 + hw, 1580), (W - 100, 1580)], fill=BLUE + (int(200 * a),), width=2)
    q = ease_back(prog(t, 2.1, 0.5))
    if q > 0:
        pulse = 1 + 0.03 * math.sin((t - 2.1) * 2 * math.pi * 1.5) * prog(t, 2.6, 0.3)
        btn = rbox(940, 150, 22, fill=BLUE + (255,))
        paste(c, btn, W / 2, 1715, clamp(q), (0.8 + 0.2 * q) * pulse)
        paste(c, rich("ЖАЗЫЛУ", head(84, "Bold"), base=BG0), W / 2, 1708, clamp(q), (0.8 + 0.2 * q) * pulse)


def slide7(c, t):
    """Финал: название клиники и адрес."""
    lay = layer("1_implant.jpg", (440, 370, 736, 1120), 1.6, feather=(120, 120, 120, 120))
    a0 = ease_out(prog(t, 0.0, 0.8))
    g = lay.filter(ImageFilter.GaussianBlur(3))
    paste(c, g, W / 2, 900, 0.35 * a0, 1.0 + 0.04 * prog(t, 0, 4), fast=True)
    title(c, t, ["КЕҢЕСКЕ", "[ЖАЗЫЛЫҢЫЗ]"], 330, size=150, t0=0.15)
    q = ease_back(prog(t, 0.6, 0.5))
    if q > 0:
        pulse = 1 + 0.04 * math.sin((t - 0.6) * 2 * math.pi * 1.5) * prog(t, 1.1, 0.3)
        paste(c, rbox(720, 150, 75, fill=BLUE + (255,)), W / 2, 700, clamp(q), q * pulse)
        paste(c, rich("ЖАЗЫЛУ", head(76, "Bold"), base=BG0), W / 2, 693, clamp(q), q * pulse)
    a = ease_out(prog(t, 0.9, 0.5))
    if a > 0:
        dy = (1 - a) * 60
        ch = 470 if CLINIC_PHONE else 400
        paste(c, rbox(940, ch, 30, fill=(10, 20, 32, 235), outline=BLUE + (255,), width=3), W / 2, 1120 + dy, a)
        paste(c, rich(CLINIC_NAME, head(104, "Bold"), spacing=4, glow=True), W / 2, 1000 + dy, a)
        paste(c, rich("[СТОМАТОЛОГИЯ]", body(34, "Medium"), spacing=8), W / 2, 1085 + dy, a)
        ImageDraw.Draw(c).line([(200, 1140 + dy), (W - 200, 1140 + dy)], fill=(70, 110, 150, int(255 * a)), width=2)
        pin = Image.new("RGBA", (120, 156), (0, 0, 0, 0))
        pd = ImageDraw.Draw(pin)
        pd.ellipse((0, 0, 120, 120), fill=BLUE + (255,))
        pd.polygon([(17, 87), (103, 87), (60, 156)], fill=BLUE + (255,))
        pd.ellipse((35, 35, 85, 85), fill=BG0 + (255,))
        pin = pin.resize((40, 52), Image.LANCZOS)
        addr = rich(CLINIC_ADDRESS, body(42, "SemiBold"))
        tw = pin.width + 16 + addr.width - 40
        x0 = W / 2 - tw / 2
        paste(c, pin, x0 + 20, 1210 + dy, a)
        paste(c, addr, x0 + pin.width + 16 + addr.width / 2 - 20, 1210 + dy, a)
        if CLINIC_PHONE:
            paste(c, rich(f"[{CLINIC_PHONE}]", head(56, "Medium")), W / 2, 1285 + dy, a)
    a3 = ease_out(prog(t, 1.4, 0.5))
    if a3 > 0:
        b = 16 * math.sin(t * 2 * math.pi * 1.2)
        arr = Image.new("RGBA", (240, 240), (0, 0, 0, 0))
        ImageDraw.Draw(arr).line([(40, 80), (120, 160), (200, 80)], fill=BLUE + (255,), width=24, joint="curve")
        paste(c, arr.resize((110, 110), Image.LANCZOS), W / 2, 1520 + b, a3)


SLIDES = [slide1, slide3, slide5, slide6, slide7]


def render_slide(i, lt, t):
    c = BG.copy()
    draw_particles(c, t)
    SLIDES[i](c, lt)
    return c


def render_frame(t):
    i = max(k for k in range(len(SLIDES)) if STARTS[k] <= t)
    lt = t - STARTS[i]
    cur = render_slide(i, lt, t)
    # переход: новый слайд «въезжает» с лёгким зумом поверх старого
    if i > 0 and lt < XF:
        k = ease_in_out(lt / XF)
        prev = render_slide(i - 1, lt + DURS[i - 1], t)
        prev = prev.resize((int(W * (1 + 0.05 * k)), int(H * (1 + 0.05 * k))), Image.BILINEAR)
        prev = prev.crop(((prev.width - W) // 2, (prev.height - H) // 2,
                          (prev.width - W) // 2 + W, (prev.height - H) // 2 + H))
        cur = Image.blend(prev, cur, k)
        # вспышка-полоса
        flash = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        y = int(k * (H + 400) - 200)
        ImageDraw.Draw(flash).rectangle((0, y - 40, W, y + 40), fill=BLUE + (int(120 * math.sin(math.pi * k)),))
        cur.alpha_composite(flash.filter(ImageFilter.GaussianBlur(30)))
    frame_lines(cur)
    footer(cur)
    return cur.convert("RGB")


# ------------------------------ render -----------------------------
# Звуки для титров: (слайд, время от начала слайда, тип)
SFX_EVENTS = {
    0: [(0.05, "tick"), (0.2, "grow"), (0.33, "grow"), (0.46, "grow"), (0.59, "grow"), (0.65, "scan"),
        (0.8, "soft"), (1.2, "whoosh"), (1.5, "click"), (1.7, "click"), (1.9, "click"), (2.0, "grow"), (2.15, "grow")],
    1: [(0.1, "type"), (0.2, "grow"), (0.33, "grow"), (0.5, "pop"), (0.6, "soft"), (0.8, "scan")] +
       [(1.0 + i * 0.15, "blip") for i in range(6)] + [(1.8, "grow"), (1.95, "grow")],
    2: [(0.1, "type"), (0.2, "grow"), (0.33, "grow"), (0.4, "pop"), (0.6, "soft"), (0.8, "scan"),
        (1.0, "whoosh"), (1.15, "whoosh"), (1.2, "click"), (1.35, "click"), (1.5, "click"),
        (1.9, "grow"), (2.05, "grow")],
    3: [(0.1, "type"), (0.2, "grow"), (0.33, "grow"), (0.4, "pop"), (0.58, "pop"), (0.76, "pop"), (0.6, "soft"),
        (1.4, "grow"), (1.8, "type"), (2.1, "bigpop")],
    4: [(0.15, "grow"), (0.28, "grow"), (0.6, "bigpop"), (0.9, "whoosh"), (1.4, "click")],
}


def make_sfx(n, sr):
    """Синтез звуков для титров (без чужих сэмплов)."""
    rng = np.random.default_rng(5)
    L, R = np.zeros(n), np.zeros(n)

    def lp(x, k):
        return np.convolve(x, np.ones(k) / k, "same")

    def add(t0, sig, pan=0.0, vol=1.0):
        a0 = int(t0 * sr)
        a1 = min(n, a0 + len(sig))
        if 0 <= a0 < n:
            L[a0:a1] += vol * sig[:a1 - a0] * (1 - pan)
            R[a0:a1] += vol * sig[:a1 - a0] * (1 + pan)

    def sweep(f0, f1, dur, curve=1.0):
        s = np.arange(int(dur * sr)) / sr
        f = f0 + (f1 - f0) * (s / dur) ** curve
        return np.sin(2 * np.pi * np.cumsum(f) / sr), s

    def click():
        s = np.arange(int(0.012 * sr)) / sr
        return rng.standard_normal(len(s)) * np.exp(-s * 600) + np.sin(2 * np.pi * 2600 * s) * np.exp(-s * 400)

    for si, evs in SFX_EVENTS.items():
        for lt, kind in evs:
            t0 = STARTS[si] + lt
            pan = rng.uniform(-0.3, 0.3)
            if kind == "grow":            # «прорастание»: резиновый свип вверх + шорох бумаги
                tone, s = sweep(180, 520, 0.22, 0.7)
                env = np.sin(np.pi * s / 0.22) ** 2
                paper = lp(rng.standard_normal(len(s)), 3) - lp(rng.standard_normal(len(s)), 20)
                add(t0, (0.5 * tone + 0.6 * paper) * env, pan, 0.22)
            elif kind == "whoosh":
                s = np.arange(int(0.4 * sr)) / sr
                sig = lp(rng.standard_normal(len(s)), 10) * np.sin(np.pi * s / 0.4) ** 3
                add(t0, sig * (1 - s / 0.4), -0.5, 0.5)
                add(t0, sig * (s / 0.4), 0.5, 0.5)
            elif kind == "soft":
                s = np.arange(int(0.25 * sr)) / sr
                sig = (lp(rng.standard_normal(len(s)), 4) - lp(rng.standard_normal(len(s)), 30)) * np.sin(np.pi * s / 0.25) ** 2
                add(t0, sig, pan, 0.15)
            elif kind in ("click", "tick"):
                add(t0, click(), pan, 0.35 if kind == "click" else 0.25)
            elif kind == "blip":          # UI-«мерцание»
                tone, s = sweep(1300, 1750, 0.07)
                add(t0, tone * np.minimum(1, s / 0.004) * np.exp(-s * 40), pan, 0.18)
            elif kind in ("pop", "bigpop"):
                d = 0.12 if kind == "pop" else 0.25
                tone, s = sweep(700 if kind == "pop" else 500, 140 if kind == "pop" else 70, d, 0.4)
                sig = tone * np.exp(-s * (30 if kind == "pop" else 14))
                add(t0, sig, pan, 0.35 if kind == "pop" else 0.55)
                add(t0, click(), pan, 0.2)
            elif kind == "type":          # печатная машинка
                for j in range(7):
                    add(t0 + j * 0.045 + rng.uniform(0, 0.012), click(), rng.uniform(-0.2, 0.2), rng.uniform(0.15, 0.28))
            elif kind == "scan":          # электронный сканер под световой полосой
                tone, s = sweep(400, 1800, 1.3, 1.5)
                env = np.sin(np.pi * s / 1.3) ** 2 * (0.6 + 0.4 * np.sin(2 * np.pi * 18 * s))
                sig = tone * env
                add(t0, sig * (1 - s / 1.3), -0.6, 0.05)
                add(t0, sig * (s / 1.3), 0.6, 0.05)
    return L, R


def make_music_tech(path, sr=44100):
    """Кинематографичная tech-электроника, 100 BPM, Dm–B♭–F–C: суб-бас восьмыми,
    фильтрованное арпеджио, мягкие хэты и «бум» + обратный свип на каждой смене слайда."""
    import wave
    rng = np.random.default_rng(21)
    n = int(DUR * sr)
    tt = np.arange(n) / sr
    L, R = np.zeros(n), np.zeros(n)
    beat = 0.6
    bar = beat * 4
    roots = [73.42, 58.27, 87.31, 65.41]                       # D2 B♭1 F2 C2
    chords = [[293.66, 349.23, 440.0], [233.08, 293.66, 349.23], [349.23, 440.0, 523.25], [261.63, 329.63, 392.0]]

    def add(a0, sig, pan=0.0):
        a0 = int(a0)
        a1 = min(n, a0 + len(sig))
        if 0 <= a0 < n:
            L[a0:a1] += sig[:a1 - a0] * (1 - pan)
            R[a0:a1] += sig[:a1 - a0] * (1 + pan)

    def lowpass(x, k):
        return np.convolve(x, np.ones(k) / k, "same")

    # тёмный пэд-подложка
    for k in range(int(DUR / bar) + 1):
        a0 = int(k * bar * sr)
        seg = np.arange(int(bar * sr)) / sr
        env = np.minimum(1, seg / 0.6) * np.minimum(1, (bar - seg) / 0.4)
        sig = np.zeros(len(seg))
        for f in chords[k % 4]:
            for det in (-0.003, 0.003):
                sig += np.sin(2 * np.pi * f * (1 + det) * seg) * 0.018
        add(a0, sig * env)

    # суб-бас восьмыми с «качанием»
    step = beat / 2
    for i in range(int(DUR / step)):
        t0 = i * step
        f = roots[int(t0 // bar) % 4]
        s = np.arange(int(step * sr)) / sr
        env = np.minimum(1, s / 0.01) * np.exp(-s * 5)
        sig = env * (np.sin(2 * np.pi * f * s) + 0.5 * np.sin(4 * np.pi * f * s) + 0.2 * np.sin(6 * np.pi * f * s))
        add(t0 * sr, 0.22 * sig * (1.0 if i % 2 else 0.75))

    # арпеджио шестнадцатыми, фильтр раскрывается к концу каждого слайда
    s16 = beat / 4
    pat = [0, 1, 2, 1, 0, 2, 1, 2]
    for i in range(int(DUR / s16)):
        t0 = i * s16
        ch = chords[int(t0 // bar) % 4]
        f = ch[pat[i % 8]] * (2 if (i // 8) % 2 else 1)
        s = np.arange(int(0.22 * sr)) / sr
        saw = 2 * ((f * s) % 1) - 1
        si = max(k for k in range(len(STARTS)) if STARTS[k] <= t0)
        open_ = (t0 - STARTS[si]) / DURS[si]
        sig = lowpass(saw, int(24 - 18 * open_)) * np.exp(-s * 16)
        add(t0 * sr, 0.06 * sig, 0.35 * (1 if i % 2 else -1))

    # хэты (шестнадцатые, акцент на офбитах) и тики
    for i in range(int(DUR / s16)):
        t0 = i * s16
        if t0 < STARTS[1]:
            continue
        s = np.arange(int(0.05 * sr)) / sr
        h = rng.standard_normal(len(s))
        h = (h - lowpass(h, 4)) * np.exp(-s * 90)
        add(t0 * sr, (0.09 if i % 4 == 2 else 0.035) * h, 0.25)

    # бочка + клэп с реверберацией
    for b in range(int(DUR / beat) + 1):
        t0 = b * beat
        if t0 < STARTS[1] or t0 >= STARTS[-1] + 1.5:
            continue
        s = np.arange(int(0.4 * sr)) / sr
        add(t0 * sr, 0.75 * np.exp(-s * 8) * np.sin(2 * np.pi * (42 * s + 3.2 * (1 - np.exp(-s * 22)))))
        if b % 4 == 2:
            s = np.arange(int(0.5 * sr)) / sr
            cl = rng.standard_normal(len(s))
            cl = (cl - lowpass(cl, 8)) * (np.exp(-s * 25) + 0.15 * np.exp(-s * 5))
            add(t0 * sr, 0.25 * cl)

    # переходы: обратный свип перед сменой слайда и «бум» на ней
    for ts in STARTS[1:]:
        s = np.arange(int(0.8 * sr)) / sr
        sw = lowpass(rng.standard_normal(len(s)), 6) * (s / s[-1]) ** 3
        add((ts - 0.8) * sr, 0.35 * sw)
        s = np.arange(int(1.6 * sr)) / sr
        boom = np.exp(-s * 3) * np.sin(2 * np.pi * (35 * s + 2.0 * (1 - np.exp(-s * 10))))
        add(ts * sr, 0.9 * boom)
    # финальный «дзинь»
    s = np.arange(int(2.0 * sr)) / sr
    add((STARTS[-1] + 0.6) * sr, 0.3 * np.exp(-s * 2.5) * (np.sin(2 * np.pi * 1174.7 * s) +
                                                           0.5 * np.sin(2 * np.pi * 1760 * s)))
    fade = int(1.5 * sr)
    L[-fade:] *= np.linspace(1, 0, fade)
    R[-fade:] *= np.linspace(1, 0, fade)
    if SFX:                               # музыку чуть тише, звуки титров поверх
        sl, sr_ = make_sfx(n, sr)
        L, R = L * 0.75 + sl, R * 0.75 + sr_
    st = np.tanh(np.stack([L, R], 1) * 1.3)
    st = st / (np.max(np.abs(st)) + 1e-9) * 0.85
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((st * 32767).astype(np.int16).tobytes())


def make_audio(path):
    if MUSIC_STYLE == "tech":
        return make_music_tech(path)
    import make_implant_reel as m
    m.DUR = DUR
    m.CUTS = STARTS[:]          # склейки = начала слайдов; бит стартует со 2-го слайда
    m.END_T = STARTS[-1]
    m.make_music_house(path)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    if len(sys.argv) > 1 and sys.argv[1] == "preview":
        for ts in map(float, sys.argv[2:]):
            render_frame(ts).save(os.path.join(OUT_DIR, f"preview_visual_{ts:.1f}.png"))
        return
    out = os.path.join(OUT_DIR, "visual_reel.mp4")
    audio = os.path.join(OUT_DIR, "music_visual.wav")
    make_audio(audio)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", audio, "-c:a", "aac", "-b:a", "192k",
           "-shortest", "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
           "-movflags", "+faststart", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    total = int(round(DUR * FPS))
    for i in range(total):
        proc.stdin.write(render_frame(i / FPS).tobytes())
        if i % 90 == 0:
            print(f"кадр {i}/{total}")
    proc.stdin.close()
    proc.wait()
    os.remove(audio)
    print("Готово:", out)


if __name__ == "__main__":
    main()
