#!/usr/bin/env python3
"""Премиальный ортодонтический ролик: оригинальное видео + 3D-элементы + кинетическая типографика.

    python3 ortho_premium.py <доктор.mov>                      → out/ortho_premium_4k.mp4 (2160x3840)
    python3 ortho_premium.py <доктор.mov> preview 0 3 8.6 16   → кадры-превью в out/

Исходное видео не меняется по содержанию (только цветокоррекция HDR→SDR и апскейл до 4K).
Поверх: хромированные брекеты, 3D-зубы-стикеры, значки улыбки, дуга, стрелки, блики.
Все надписи — на казахском. Стикеры не заходят на лицо: позиция лица берётся
детектором YuNet (OpenCV) и стикер плавно гаснет, если приближается к лицу.
"""
import json
import math
import os
import subprocess
import sys
import wave
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import ortho3d as O

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(ROOT, "out")
FONT = os.path.join(ROOT, "fonts", "Montserrat.ttf")
S = 2                       # масштаб: макет в координатах 1080x1920, вывод 4K
W, H, FPS = 1080 * S, 1920 * S, 30

# ============================ НАСТРОЙКИ ============================
HOOK_TAG = "ОРТОДОНТИЯ"
HOOK_1 = "Жаңа жылға —"
HOOK_2 = "ЖАҢА КҮЛКІ"
NAME_TAG = "ОРТОДОНТ ДӘРІГЕР"
NAME = "АЛИБЕК АХМЕТ"
PRICE_TAG = "БРЕКЕТ ЖҮЙЕСІ"
PRICE_NUM = 29999
PRICE_SUFFIX = " ₸-ден"
CTA_1 = "ТЕГІН"
CTA_2 = "КОНСУЛЬТАЦИЯ"
END_1 = "Арманыңыздағы күлкі"
END_2 = "бізбен басталады"
END_PRICE_TAG = "Брекет жүйесі"
END_BADGE = "ТЕГІН КОНСУЛЬТАЦИЯ"
END_BUTTON = "ТОЛЫҒЫРАҚ"
END_DUR = 2.9

# Сцены верхнего блока (время видео): (начало, конец)
SC_HOOK = (-1.0, 5.62)   # заголовок уже собран на первом кадре
SC_NAME = (5.62, 7.28)
SC_PRICE = (7.28, 11.12)
SC_CTA = (11.12, 99)

# Субтитры: (слово, начало, конец)
SUBS = [
    [("Тоқтаңыз!", 0.00, 0.86)],
    [("Жаңа", 0.90, 1.24), ("жылға", 1.24, 1.54), ("не", 1.54, 1.76), ("тілейсіз?", 1.76, 2.14)],
    [("Егер", 2.18, 2.86), ("әдемі", 2.86, 3.14), ("күлкі", 3.14, 3.34)],
    [("болатын", 3.34, 3.66), ("болса,", 3.66, 3.94)],
    [("оны", 3.94, 4.32), ("жоспарға", 4.32, 4.82)],
    [("айналдыратын", 4.82, 5.20), ("кез", 5.20, 5.40), ("келді!", 5.40, 5.66)],
    [("Мен", 5.70, 6.00), ("ортодонт", 6.00, 6.38)],
    [("Алибек", 6.38, 6.78), ("Ахмет.", 6.78, 7.24)],
    [("Бізде", 7.32, 7.68), ("брекет", 7.68, 8.22), ("небәрі", 8.22, 8.50)],
    [("29 999", 8.50, 9.96), ("теңгеден", 9.96, 10.36)],
    [("болып", 10.36, 10.66), ("жатыр.", 10.66, 11.00)],
    [("Тегін", 11.22, 11.92), ("консультацияға", 11.92, 12.46)],
    [("жазылғыңыз", 12.46, 12.90), ("келсе,", 12.90, 13.22)],
    [("төмендегі", 13.22, 13.74), ("«Толығырақ»", 13.74, 14.12)],
    [("батырмасын", 14.12, 14.70), ("басыңыз!", 14.70, 15.30)],
]
ACCENT = {"күлкі", "29 999", "теңгеден", "Тегін", "«Толығырақ»", "Тоқтаңыз!"}
SUB_Y = 1500
# ===================================================================

TURQ = (22, 196, 188)
TURQ_L = (120, 236, 226)
TEAL_D = (8, 70, 78)
WHITE = (255, 255, 255)


def P(v):
    return int(round(v * S))


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def prog(t, a, d):
    return clamp((t - a) / d)


def ease_out(t):
    t = clamp(t)
    return 1 - (1 - t) ** 3


def ease_in_out(t):
    t = clamp(t)
    return 4 * t ** 3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def ease_back(t, s=1.9):
    t = clamp(t)
    return 1 + (s + 1) * (t - 1) ** 3 + s * (t - 1) ** 2


# ----------------------------- типографика ---------------------------
_fonts, _cache = {}, {}


def font(size, weight):
    k = (size, weight)
    if k not in _fonts:
        f = ImageFont.truetype(FONT, P(size))
        f.set_variation_by_name(weight)
        _fonts[k] = f
    return _fonts[k]


GRADS = {
    "silver": [(0, (255, 255, 255)), (0.48, (232, 239, 243)), (0.56, (176, 192, 202)), (1, (240, 246, 248))],
    "turq": [(0, (150, 245, 236)), (0.5, (30, 206, 196)), (1, (10, 150, 150))],
    "teal": [(0, (20, 120, 126)), (1, (6, 66, 74))],
}


def _grad(h, stops):
    y = np.linspace(0, 1, h)
    out = np.zeros((h, 3))
    for (a, ca), (b, cb) in zip(stops, stops[1:]):
        m = (y >= a) & (y <= b)
        k = ((y[m] - a) / max(b - a, 1e-6))[:, None]
        out[m] = np.array(ca) * (1 - k) + np.array(cb) * k
    return out


def text(s, size, weight="Black", fill="white", tracking=0, shadow=0.55):
    """Текст → RGBA: заливка цветом или градиентом, мягкая тень. tracking — в долях кегля."""
    k = (s, size, weight, str(fill), tracking, shadow)
    if k in _cache:
        return _cache[k]
    f = font(size, weight)
    asc, desc = f.getmetrics()
    tr = tracking * P(size)
    widths = [f.getlength(ch) for ch in s]
    tw = int(sum(widths) + tr * (len(s) - 1)) if tracking else int(f.getlength(s))
    pad = P(30)
    w, h = tw + 2 * pad, asc + desc + 2 * pad
    mask = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(mask)
    if tracking:
        x = pad
        for ch, cw in zip(s, widths):
            d.text((x, pad), ch, font=f, fill=255)
            x += cw + tr
    else:
        d.text((pad, pad), s, font=f, fill=255)
    if isinstance(fill, str) and fill in GRADS:
        g = _grad(asc + desc, GRADS[fill])
        col = np.zeros((h, w, 3))
        col[pad:pad + asc + desc] = g[:, None, :]
        col[:pad] = g[0]
        col[pad + asc + desc:] = g[-1]
    else:
        col = np.broadcast_to(np.array(WHITE if fill == "white" else fill, float), (h, w, 3))
    img = Image.fromarray(np.dstack([col, np.asarray(mask)]).astype(np.uint8), "RGBA")
    if shadow:
        sh = Image.new("RGBA", (w, h), (0, 28, 34, 0))
        sa = Image.new("L", (w, h), 0)
        sa.paste(mask.point(lambda v: int(v * shadow)), (0, P(5)))
        sh.putalpha(sa.filter(ImageFilter.GaussianBlur(P(9))))
        sh.alpha_composite(img)
        img = sh
    _cache[k] = img
    return img


def shine(img, ph, strength=0.9):
    """Блик, пробегающий по тексту (ph 0→1)."""
    if not 0 < ph < 1:
        return img
    arr = np.asarray(img).astype(np.float32)
    h, w = arr.shape[:2]
    xx = np.arange(w)[None, :] + 0.35 * np.arange(h)[:, None]
    cx = -0.2 * w + ph * 1.5 * w
    band = np.exp(-((xx - cx) / (w * 0.05)) ** 2)[..., None] * strength
    arr[..., :3] = arr[..., :3] + (255 - arr[..., :3]) * band
    return Image.fromarray(arr.astype(np.uint8), "RGBA")


def paste(c, img, cx, cy, alpha=1.0, scale=1.0, rot=0.0, blur=0.0):
    if alpha <= 0.01 or scale <= 0.01:
        return
    if abs(scale - 1) > 1e-3:
        img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.BICUBIC)
    if rot:
        img = img.rotate(rot, resample=Image.BICUBIC, expand=True)
    if blur > 0.6:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    if alpha < 0.999:
        img = img.copy()
        img.putalpha(img.getchannel("A").point(lambda v: int(v * alpha)))
    c.alpha_composite(img, (int(cx - img.width / 2), int(cy - img.height / 2)))


def pill(w, h, style="turq"):
    """Плашка: бирюзовая (градиент + блик) / стекло / белая."""
    k = ("pill", w, h, style)
    if k in _cache:
        return _cache[k]
    pad = P(30)
    W2, H2 = w + 2 * pad, h + 2 * pad
    img = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    sh = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((pad, pad + P(8), pad + w, pad + h + P(8)), h // 2, fill=(0, 40, 46, 90))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(P(12))))
    m = Image.new("L", (W2, H2), 0)
    ImageDraw.Draw(m).rounded_rectangle((pad, pad, pad + w, pad + h), h // 2, fill=255)
    if style == "turq":
        g = _grad(H2, [(0, (90, 232, 222)), (0.45, (24, 196, 188)), (1, (10, 140, 142))])
        a = 255
    elif style == "glass":
        g = _grad(H2, [(0, (255, 255, 255)), (1, (220, 246, 244))])
        a = 60
    else:
        g = _grad(H2, [(0, (255, 255, 255)), (1, (232, 240, 242))])
        a = 250
    body = Image.fromarray(np.broadcast_to(g[:, None, :], (H2, W2, 3)).astype(np.uint8)).convert("RGBA")
    body.putalpha(m.point(lambda v: v * a // 255))
    img.alpha_composite(body)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((pad, pad, pad + w, pad + h), h // 2, outline=(255, 255, 255, 150 if style != "white" else 0),
                        width=max(2, P(2)))
    hl = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))   # верхний глянцевый блик
    ImageDraw.Draw(hl).rounded_rectangle((pad + h * 0.3, pad + P(5), pad + w - h * 0.3, pad + h * 0.42), h // 4,
                                         fill=(255, 255, 255, 70 if style == "turq" else 30))
    img.alpha_composite(hl.filter(ImageFilter.GaussianBlur(P(3))))
    _cache[k] = img
    return img


def kinetic(c, s, size, cx, cy, t, t_in, t_out, weight="Black", fill="white", stagger=0.07, tracking=0,
            shine_ph=None, words=True):
    """Слова/буквы влетают: zoom 1.35→1, расфокус → резкость, подъём; на выходе — zoom-out + blur."""
    units = s.split(" ") if words else list(s)
    sp = font(size, weight).getlength(" ") if words else tracking * P(size)
    imgs = [text(u, size, weight, fill, 0 if words else 0) for u in units]
    pad = P(30)
    ws = [im.width - 2 * pad for im in imgs]
    total = sum(ws) + sp * (len(units) - 1)
    x = cx - total / 2
    q = ease_in_out(prog(t, t_out, 0.35))
    for i, (im, wd) in enumerate(zip(imgs, ws)):
        p = prog(t, t_in + i * stagger, 0.5)
        if p > 0 and q < 1:
            e = ease_out(p)
            if shine_ph is not None:
                im = shine(im, shine_ph - i * 0.08)
            sc = (1.35 - 0.35 * e) * (1 - 0.08 * q)
            paste(c, im, x + wd / 2, cy + P(34) * (1 - e) - P(24) * q, clamp(p * 1.8) * (1 - q), sc,
                  blur=P(9) * (1 - e) + P(10) * q)
        x += wd + sp


def tag(c, s, cx, cy, t, t_in, t_out, style="turq", size=30, color=WHITE):
    """Плашка-тег с разрядкой: раскрывается по ширине, текст проявляется."""
    p = ease_out(prog(t, t_in, 0.45))
    q = ease_in_out(prog(t, t_out, 0.3))
    if p <= 0 or q >= 1:
        return
    tim = text(s, size, "Bold", color, tracking=0.22, shadow=0.3 if style == "turq" else 0)
    w, h = tim.width - P(60) + P(56), P(size * 2.0)
    pl = pill(int(w), int(h), style)
    sx = 0.3 + 0.7 * ease_back(prog(t, t_in, 0.5), 1.4)
    pl2 = pl.resize((max(1, int(pl.width * sx)), pl.height), Image.BICUBIC)
    a = 1 - q
    paste(c, pl2, cx, cy, a * clamp(p * 2), 1 - 0.06 * q)
    paste(c, tim, cx, cy - P(1), a * prog(t, t_in + 0.15, 0.3), 1 - 0.06 * q)


# ----------------------------- 3D-элементы ---------------------------
NV = 12  # вариантов освещения


def variants(name, size):
    k = ("el", name, size)
    if k not in _cache:
        fn = {"bracket": O.bracket, "tooth": O.tooth_sticker, "smile": O.smile_icon, "arrow": O.arrow}[name]
        _cache[k] = [fn(P(size), 2 * math.pi * i / NV) for i in range(NV)]
    return _cache[k]


def element(c, name, size, cx, cy, t, t_in, t_out, face=None, phase=0.0, bob=12, rot=6):
    """Стикер: pop-in (ease-back), парение, покачивание, бегущий блик, pop-out. Гаснет у лица."""
    p = prog(t, t_in, 0.55)
    q = prog(t, t_out, 0.3)
    if p <= 0 or q >= 1:
        return
    vs = variants(name, size)
    img = vs[int((t * 5 + phase * 7) % NV)]
    sc = ease_back(p, 2.2) * (1 - ease_in_out(q))
    x = P(cx) + P(6) * math.sin(t * 1.3 + phase)
    y = P(cy) + P(bob) * math.sin(t * 2.1 + phase * 2)
    r = rot * math.sin(t * 1.6 + phase)
    a = clamp(p * 2) * (1 - q) * face_safe(face, x, y, img.width * 0.45)
    paste(c, img, x, y, a, sc, r)


def face_safe(face, x, y, r):
    """1 — далеко от лица, 0 — пересекает лицо (с запасом). face = (x, y, w, h) в пикселях 4K."""
    if face is None:
        return 1.0
    fx, fy, fw, fh = face
    m = P(70)
    dx = max(fx - m - x, 0, x - (fx + fw + m))
    dy = max(fy - m - y, 0, y - (fy + fh + m))
    d = math.hypot(dx, dy) - r
    return clamp(d / P(60))


_spark = {}


def spark(c, x, y, t, ph, size=60, period=1.7, alpha=1.0):
    k = size
    if k not in _spark:
        _spark[k] = O.sparkle(P(size))
    a = ((t + ph) % period) / 0.7
    if a < 1:
        v = math.sin(a * math.pi)
        paste(c, _spark[k], P(x), P(y), v * alpha, 0.4 + 0.8 * v, rot=a * 70)


def wire(c, key, pts, t, t_in, t_out, radius=7, alpha=1.0):
    """Хромированная дуга рисуется слева направо, по ней бежит искра."""
    p = ease_in_out(prog(t, t_in, 0.8))
    q = prog(t, t_out, 0.3)
    if p <= 0 or q >= 1:
        return
    ys = [y for _, y in pts]
    y0 = min(ys) - radius - 10
    hgt = int(max(ys) - y0 + radius + 20)
    kk = ("wire", key)
    if kk not in _cache:
        _cache[kk] = [O.wire_curve(W, P(hgt), [(P(x), P(y - y0)) for x, y in pts], P(radius), a)
                      for a in (0.4, 2.0, 3.6)]
    img = _cache[kk][int(t * 4) % 3]
    xr = int(W * p)
    if xr < 4:
        return
    crop = img.crop((0, 0, xr, img.height))
    paste(c, crop, xr / 2, P(y0) + img.height / 2, alpha * (1 - q))
    if p < 1:   # искра на кончике
        xs = xr / S
        yi = np.interp(xs, [x for x, _ in pts], ys)
        spark(c, xs, yi, 0.35, 0, 90, period=1.0)


# ----------------------------- слои ---------------------------------
def scrims():
    """Затемнение-градиент сверху (под заголовки) и снизу (под субтитры), глубокий бирюзовый."""
    y = np.linspace(0, 1, H)[:, None]
    top = np.clip(1 - y / 0.42, 0, 1) ** 1.25 * 0.86
    bot = np.clip((y - 0.66) / 0.34, 0, 1) ** 1.4 * 0.62
    a = np.maximum(top, bot)
    col = np.array([5, 42, 50], float)
    arr = np.zeros((H, 1, 4))
    arr[..., :3] = col
    arr[..., 3] = a * 255
    return Image.fromarray(arr.astype(np.uint8), "RGBA").resize((W, H))


SCRIM = None


def light_sweep(c, t, t0):
    """Диагональный световой пролёт на смене сцен."""
    p = prog(t, t0, 0.6)
    if not 0 < p < 1:
        return
    k = "sweep"
    if k not in _cache:
        w = P(700)
        im = Image.new("RGBA", (w, H), (0, 0, 0, 0))
        xx = np.linspace(-1, 1, w)
        a = np.exp(-(xx / 0.35) ** 2) * 70
        arr = np.zeros((1, w, 4))
        arr[..., :3] = (200, 255, 250)
        arr[..., 3] = a
        im = Image.fromarray(arr.astype(np.uint8), "RGBA").resize((w, H))
        _cache[k] = im.rotate(-14, expand=True, resample=Image.BICUBIC)
    im = _cache[k]
    x = -im.width / 2 + p * (W + im.width)
    paste(c, im, x, H / 2, math.sin(p * math.pi))


# ----------------------------- сцены --------------------------------
def scene_hook(c, t, face):
    a, b = SC_HOOK
    tag(c, HOOK_TAG, P(540), P(205), t, a, b - 0.3)
    kinetic(c, HOOK_1, 74, P(540), P(305), t, a + 0.08, b - 0.3, weight="ExtraBold", fill="white")
    kinetic(c, HOOK_2, 132, P(540), P(418), t, a + 0.25, b - 0.3, fill="silver",
            shine_ph=((t - 0.6) % 2.6) / 1.1 if t < 2.9 else (t - 3.05) / 0.9, stagger=0.1)
    pts = [(x, 520 + 18 * math.sin(x / 1080 * 2 * math.pi * 1.2 + 0.5)) for x in range(-20, 1101, 8)]
    wire(c, "hook", pts, t, 0.0, b - 0.3, radius=6)
    element(c, "bracket", 190, 150, 650, t, 0.05, b - 0.25, face, 0.0)
    element(c, "tooth", 230, 935, 670, t, 0.2, b - 0.2, face, 1.3)
    element(c, "smile", 120, 905, 1015, t, 0.45, b - 0.15, face, 2.1)
    for i, (x, y) in enumerate([(120, 300), (980, 230), (800, 140), (260, 470), (1010, 520)]):
        spark(c, x, y, t, i * 0.37, 56, alpha=clamp(t + 0.4))
    if 3.0 < t < 3.9:   # «күлкі» — всплеск искр вокруг заголовка
        for i in range(6):
            ang = i / 6 * 2 * math.pi
            spark(c, 540 + 380 * math.cos(ang), 418 + 90 * math.sin(ang), t - 3.0, i * 0.05, 70, period=9)


def scene_name(c, t, face):
    a, b = SC_NAME
    tag(c, NAME_TAG, P(540), P(215), t, a + 0.05, b - 0.3)
    kinetic(c, NAME, 104, P(540), P(335), t, a + 0.15, b - 0.3, fill="silver", stagger=0.12)
    pts = [(x, 430) for x in range(140, 941, 8)]
    wire(c, "name", pts, t, a + 0.3, b - 0.3, radius=5)
    element(c, "smile", 130, 140, 700, t, a + 0.2, b - 0.2, face, 0.7)
    element(c, "bracket", 150, 945, 690, t, a + 0.3, b - 0.2, face, 1.9)


def count_text(t):
    p = ease_out(prog(t, 8.5, 1.3))
    v = int(round(PRICE_NUM * p))
    return f"{v:,}".replace(",", " ")


def scene_price(c, t, face):
    a, b = SC_PRICE
    tag(c, PRICE_TAG, P(540), P(165), t, 7.62, b - 0.3)
    pts = [(x, 262 + 10 * math.sin(x / 1080 * math.pi)) for x in range(-20, 1101, 8)]
    wire(c, "price", pts, t, a + 0.05, b - 0.3, radius=7)
    # три брекета «защёлкиваются» на дуге
    for i, x in enumerate((300, 540, 780)):
        t0 = 7.7 + i * 0.16
        p = prog(t, t0, 0.45)
        q = prog(t, b - 0.3, 0.3)
        if p > 0 and q < 1:
            img = variants("bracket", 118)[int((t * 5 + i * 3) % NV)]
            y = 262 + 10 * math.sin(x / 1080 * math.pi) - 150 * (1 - ease_back(p, 1.6))
            paste(c, img, P(x), P(y), clamp(p * 2.5) * (1 - q), 1 - 0.3 * q)
            if 0.35 < p < 0.75:
                spark(c, x + 50, y - 40, (p - 0.35) * 2, 0, 70, period=9)
    # цена: счётчик синхронно с речью
    if t >= 8.45:
        num = count_text(t)
        p = prog(t, 8.45, 0.35)
        q = ease_in_out(prog(t, b - 0.3, 0.35))
        img = text(num + PRICE_SUFFIX, 132, "Black", "silver")
        if t > 9.9:
            img = shine(img, (t - 9.95) / 0.8)
        pop = 1 + 0.08 * math.sin(math.pi * prog(t, 9.9, 0.3))
        paste(c, img, P(540), P(410) - P(20) * q, clamp(p * 2) * (1 - q), (0.85 + 0.15 * ease_back(p)) * pop,
              blur=P(8) * (1 - ease_out(p)) + P(10) * q)
    element(c, "tooth", 210, 140, 760, t, 8.0, b - 0.2, face, 0.4)
    for i, (x, y) in enumerate([(160, 380), (930, 380), (700, 150), (380, 150)]):
        spark(c, x, y, t, i * 0.41, 60, alpha=prog(t, 8.5, 0.3))


def scene_cta(c, t, face):
    a = SC_CTA[0]
    kinetic(c, CTA_1, 150, P(540), P(235), t, a + 0.05, 99, fill="turq", stagger=0.0)
    kinetic(c, CTA_2, 82, P(540), P(365), t, a + 0.25, 99, weight="ExtraBold", fill="white")
    pts = [(x, 455) for x in range(200, 881, 8)]
    wire(c, "cta", pts, t, a + 0.5, 99, radius=5)
    element(c, "smile", 130, 935, 640, t, a + 0.3, 99, face, 0.2)
    element(c, "bracket", 160, 140, 690, t, a + 0.45, 99, face, 1.1)
    # стрелки вниз к кнопке «Толығырақ»
    for i in range(3):
        p = prog(t, 13.2 + i * 0.12, 0.45)
        if p > 0:
            vs = variants("arrow", 120)
            img = vs[int((t * 5 + i * 4) % NV)]
            bounce = 16 * math.sin((t - 13.2) * 7 - i * 0.9)
            x = 540 + (i - 1) * 190
            paste(c, img, P(x), P(1715 + bounce), clamp(p * 2), ease_back(p, 2.2))
    for i, (x, y) in enumerate([(150, 260), (940, 210), (820, 470), (260, 470)]):
        spark(c, x, y, t, i * 0.33, 58, alpha=prog(t, a, 0.4))


# ----------------------------- субтитры ------------------------------
def subtitles(c, t):
    live = [ph for ph in SUBS if ph[0][1] - 0.3 <= t < ph[-1][2] + 0.18]
    if not live:
        return
    ph = live[-1]
    en = ph[-1][2]
    q = ease_in_out(prog(t, en + 0.03, 0.15))
    size = 66
    imgs = [text(w, size, "ExtraBold", "white", shadow=0.8) for w, _, _ in ph]
    pad = P(30)
    gap = P(24)
    ws = [im.width - 2 * pad for im in imgs]
    total = sum(ws) + gap * (len(ws) - 1)
    k = min(1.0, P(940) / total)
    x = P(540) - total * k / 2
    cy = P(SUB_Y)
    for (w, ws_, we), im, wd in zip(ph, imgs, ws):
        cx = x + wd * k / 2
        p = prog(t, ws_ - (0.3 if ws_ == 0 else 0.04), 0.22)
        active = ws_ - (0.3 if ws_ == 0 else 0.04) <= t < we + 0.05
        if p > 0:
            e = ease_out(p)
            if active:   # бирюзовая плашка под текущим словом
                pl = pill(int(wd * k + P(40)), int(P(size) * 1.32 * k), "turq")
                paste(c, pl, cx, cy + P(4), (1 - q) * clamp(p * 3), (0.8 + 0.2 * ease_back(p, 2.4)))
            img = im
            if not active and w in ACCENT:
                img = text(w, size, "ExtraBold", TURQ_L, shadow=0.8)
            paste(c, img, cx, cy + P(22) * (1 - e), (1 - q) * clamp(p * 2), k * (1.25 - 0.25 * e),
                  blur=P(6) * (1 - e))
        x += (wd + gap) * k


# ----------------------------- финальная карточка ---------------------
def end_card(t, last_blur):
    """t — от начала финала. Фон — размытый последний кадр + стекло; по центру карточка."""
    c = last_blur.copy()
    p0 = ease_in_out(prog(t, 0, 0.45))
    veil = Image.new("RGBA", (W, H), (235, 250, 249, int(120 * p0)))
    c.alpha_composite(veil)
    # стеклянная панель
    pw, ph_ = P(900), P(880)
    k = ("panel",)
    if k not in _cache:
        pad = P(40)
        im = Image.new("RGBA", (pw + 2 * pad, ph_ + 2 * pad), (0, 0, 0, 0))
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle((pad, pad + P(16), pad + pw, pad + ph_ + P(16)), P(64),
                                             fill=(0, 60, 66, 70))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(P(24))))
        ImageDraw.Draw(im).rounded_rectangle((pad, pad, pad + pw, pad + ph_), P(64), fill=(255, 255, 255, 236),
                                             outline=(255, 255, 255, 255), width=P(3))
        _cache[k] = im
    panel = _cache[k]
    pp = prog(t, 0.05, 0.5)
    paste(c, panel, P(540), P(980) + P(60) * (1 - ease_out(pp)), clamp(pp * 2), 0.94 + 0.06 * ease_back(pp))
    # 3D-зуб над панелью
    vs = variants("tooth", 300)
    pz = prog(t, 0.2, 0.6)
    paste(c, vs[int(t * 5) % NV], P(540), P(555) + P(14) * math.sin(t * 2.2), clamp(pz * 2), ease_back(pz, 2.2))
    for i, (x, y) in enumerate([(380, 470), (720, 450), (760, 640), (330, 640)]):
        spark(c, x, y, t, i * 0.3, 62, alpha=pz)
    kinetic(c, END_1, 66, P(540), P(780), t, 0.35, 99, weight="ExtraBold", fill="teal", stagger=0.08)
    kinetic(c, END_2, 76, P(540), P(870), t, 0.55, 99, weight="Black", fill="turq", stagger=0.08)
    # серебряная линия
    lp = ease_out(prog(t, 0.8, 0.5))
    if lp > 0:
        d = ImageDraw.Draw(c)
        half = P(300) * lp
        d.rounded_rectangle((P(540) - half, P(945), P(540) + half, P(945) + P(4)), P(2), fill=(170, 200, 205, 255))
    kinetic(c, END_PRICE_TAG, 40, P(540), P(1010), t, 0.9, 99, weight="SemiBold", fill=(90, 120, 126), stagger=0.05)
    kinetic(c, "29 999" + PRICE_SUFFIX, 92, P(540), P(1100), t, 1.0, 99, weight="Black", fill="teal", stagger=0.1)
    tag(c, END_BADGE, P(540), P(1250), t, 1.25, 99, "turq", size=34)
    # кнопка + стрелки
    bp = prog(t, 1.5, 0.5)
    if bp > 0:
        pulse = 1 + 0.04 * math.sin(max(0, t - 2.0) * 7)
        btn = pill(P(560), P(130), "turq")
        paste(c, btn, P(540), P(1520), clamp(bp * 2), ease_back(bp, 2.2) * pulse)
        paste(c, text(END_BUTTON, 52, "Black", "white", tracking=0.12), P(540), P(1518), clamp(bp * 2),
              ease_back(bp, 2.2) * pulse)
        vs = variants("arrow", 110)
        paste(c, vs[int(t * 5) % NV], P(540), P(1690 + 16 * math.sin(t * 7)), clamp(bp * 2), ease_back(bp, 2))
    return c


# ----------------------------- кадр ---------------------------------
FACES = []


def face_at(td):
    if not FACES:
        return None
    f = FACES[min(max(int(td * FPS), 0), len(FACES) - 1)]
    return None if f is None else tuple(v * 2 * S for v in f)   # детекция была в 540x960


def overlay(frame, td):
    global SCRIM
    if SCRIM is None:
        SCRIM = scrims()
    c = frame.convert("RGBA")
    c.alpha_composite(SCRIM)
    face = face_at(td)
    if td < SC_HOOK[1]:
        scene_hook(c, td, face)
    if SC_NAME[0] <= td < SC_NAME[1] + 0.1:
        scene_name(c, td, face)
    if SC_PRICE[0] <= td < SC_PRICE[1] + 0.1:
        scene_price(c, td, face)
    if td >= SC_CTA[0]:
        scene_cta(c, td, face)
    for t0 in (SC_NAME[0] - 0.25, SC_PRICE[0] - 0.25, SC_CTA[0] - 0.25):
        light_sweep(c, td, t0)
    subtitles(c, td)
    return c


# ----------------------------- видео I/O -----------------------------
GRADE = ("zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,"
         "zscale=t=bt709:m=bt709:r=tv,format=yuv420p,eq=gamma=1.26:contrast=1.07:saturation=1.08,"
         "colorbalance=bs=0.025:bm=0.01:rh=0.01,"
         f"scale={W}:{H}:flags=lanczos,unsharp=5:5:0.45,format=rgb24")


def probe_duration(src):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", src]).strip())


def read_frames(src, start=0.0):
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{start:.4f}", "-i", src, "-vf", GRADE,
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    size = W * H * 3
    try:
        while True:
            buf = p.stdout.read(size)
            if len(buf) < size:
                break
            yield Image.frombuffer("RGB", (W, H), buf)
    finally:
        p.stdout.close()
        p.wait()


def last_blurred(src, dur):
    fr = next(read_frames(src, dur - 0.1))
    small = fr.resize((W // 8, H // 8), Image.BILINEAR).filter(ImageFilter.GaussianBlur(6))
    return small.resize((W, H), Image.BICUBIC).convert("RGBA"), fr


def frame_at(t, doc_dur, it, state, src):
    if t < doc_dur:
        fr = next(it, None) or state.get("raw")
        state["raw"] = fr
        return overlay(fr, t)
    te = t - doc_dur
    if "blur" not in state:
        state["blur"], state["lastraw"] = last_blurred(src, doc_dur)
        state["lastov"] = overlay(state["lastraw"], doc_dur - 0.05)
    c = end_card(te, state["blur"])
    p = ease_in_out(prog(te, 0, 0.4))    # переход: зум + расфокус последнего кадра
    if p < 1:
        lo = state["lastov"]
        z = 1 + 0.08 * p
        im = lo.resize((int(W * z), int(H * z)), Image.BILINEAR).crop(
            (int(W * (z - 1) / 2), int(H * (z - 1) / 2), int(W * (z - 1) / 2) + W, int(H * (z - 1) / 2) + H))
        if p > 0.05:
            im = im.filter(ImageFilter.GaussianBlur(P(14) * p))
        im.putalpha(int(255 * (1 - p)))
        c.alpha_composite(im)
    return c


def worker(args):
    src, i0, i1, doc_dur, path = args
    enc = subprocess.Popen([
        "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
        "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "17",
        "-maxrate", "38M", "-bufsize", "76M", "-profile:v", "high", "-level", "5.2", "-pix_fmt", "yuv420p",
        "-x264-params", "keyint=60:min-keyint=30", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-colorspace", "bt709", path], stdin=subprocess.PIPE)
    t_start = i0 / FPS
    it = read_frames(src, t_start) if t_start < doc_dur else iter(())
    state = {}
    for i in range(i0, i1):
        enc.stdin.write(frame_at(i / FPS, doc_dur, it, state, src).convert("RGB").tobytes())
        if (i - i0) % 30 == 0:
            print(f"  [{os.getpid()}] кадр {i}", flush=True)
    enc.stdin.close()
    enc.wait()
    return path


# ----------------------------- звук ---------------------------------
def make_audio(path, dur, doc_dur, sr=48000):
    """Своя музыка (мягкий премиальный поп: пэд, плак-арпеджио, саб-бас, лёгкие ударные) + SFX."""
    n = int(dur * sr)
    out = np.zeros(n)
    sfx = np.zeros(n)
    rng = np.random.default_rng(5)
    bpm = 100
    beat = 60 / bpm
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)

    def add(buf, t, sig, v=1.0):
        i = int(t * sr)
        if i >= n or i < 0:
            return
        j = min(n, i + len(sig))
        buf[i:j] += v * sig[: j - i]

    def pluck(f, d=0.6):
        s = np.arange(int(d * sr)) / sr
        env = np.exp(-s * 7) * (1 - np.exp(-s * 900))
        return env * sum(np.sin(2 * np.pi * f * k * s) * np.exp(-s * 3 * k) / k for k in range(1, 7))

    def pad(f, d):
        s = np.arange(int(d * sr)) / sr
        env = np.minimum(1, s / 0.5) * np.minimum(1, (d - s) / 0.6)
        return env * sum(np.sin(2 * np.pi * f * (1 + dt) * s) for dt in (-0.004, 0, 0.004)) / 3

    def sub(f, d):
        s = np.arange(int(d * sr)) / sr
        return np.sin(2 * np.pi * f * s) * np.exp(-s * 1.2) * np.minimum(1, (d - s) / 0.05) * (1 - np.exp(-s * 80))

    def kick():
        s = np.arange(int(0.35 * sr)) / sr
        return np.sin(2 * np.pi * (45 + 100 * np.exp(-s * 35)) * s) * np.exp(-s * 9)

    def hat(v=1.0, d=0.05):
        s = np.arange(int(d * sr)) / sr
        nz = rng.normal(0, 1, len(s))
        return v * (nz - np.convolve(nz, np.ones(3) / 3, "same")) * np.exp(-s * 70)

    def clap():
        s = np.arange(int(0.25 * sr)) / sr
        nz = rng.normal(0, 1, len(s))
        nz = nz - np.convolve(nz, np.ones(8) / 8, "same")
        return nz * (np.exp(-s * 25) + 0.5 * np.exp(-np.maximum(s - 0.012, 0) * 30) * (s > 0.012))

    # Dmaj7 — Bm7 — Gmaj7 — A6sus (по такту)
    prog_ = [(38, [62, 66, 69, 73]), (35, [59, 62, 66, 69]), (31, [55, 59, 62, 66]), (33, [57, 62, 64, 69])]
    arp = [0, 2, 1, 3, 2, 1, 3, 2]
    t, bar = 0.0, 0
    while t < dur:
        root, ch = prog_[bar % 4]
        for m in ch:
            add(out, t, pad(hz(m), beat * 4.2), 0.035)
        add(out, t, sub(hz(root), beat * 4), 0.22)
        for e in range(8):
            te = t + e * beat / 2
            add(out, te, pluck(hz(ch[arp[e]] + 12)), 0.06 if e % 2 == 0 else 0.045)
            add(out, te, hat(0.05 if e % 2 else 0.03))
        for q in range(4):
            if q in (0, 2):
                add(out, t + q * beat, kick(), 0.32)
            else:
                add(out, t + q * beat, clap(), 0.07)
        t += beat * 4
        bar += 1
    # реверберация
    L_ = int(1.4 * sr)
    ir = rng.normal(0, 1, L_) * np.exp(-np.arange(L_) / sr * 4.5)
    ir /= np.sqrt((ir ** 2).sum())
    N = 1 << int(np.ceil(np.log2(n + L_)))
    out = out + 0.18 * np.fft.irfft(np.fft.rfft(out, N) * np.fft.rfft(ir, N), N)[:n]

    # SFX
    def whoosh(d=0.45):
        s = np.arange(int(d * sr)) / sr
        nz = rng.normal(0, 1, len(s))
        k = np.ones(20) / 20
        nz = np.convolve(nz, k, "same")
        env = np.sin(np.pi * s / d) ** 2
        return nz * env * 3

    def pop(f=900):
        s = np.arange(int(0.12 * sr)) / sr
        return np.sin(2 * np.pi * (f + 900 * np.exp(-s * 40)) * s) * np.exp(-s * 35)

    def shimmer(d=0.9):
        s = np.arange(int(d * sr)) / sr
        sig = sum(np.sin(2 * np.pi * f * s + i) for i, f in enumerate((2637, 3136, 3951, 5274)))
        return sig * np.exp(-s * 5) * (1 - np.exp(-s * 60)) / 4

    def click():
        s = np.arange(int(0.05 * sr)) / sr
        return np.sin(2 * np.pi * 2400 * s) * np.exp(-s * 120) + rng.normal(0, 0.3, len(s)) * np.exp(-s * 200)

    add(sfx, 0.0, shimmer(), 0.25)
    add(sfx, 0.05, whoosh(0.4), 0.3)
    for t0, v in ((0.25, 0.25), (0.45, 0.2)):
        add(sfx, t0, pop(), v)
    for t0 in (SC_NAME[0], SC_PRICE[0], SC_CTA[0]):
        add(sfx, t0 - 0.3, whoosh(0.5), 0.35)
    for i in range(3):
        add(sfx, 7.7 + i * 0.16 + 0.2, click(), 0.35)
    for k in range(14):
        add(sfx, 8.5 + k * 0.1, click(), 0.06)
    add(sfx, 9.9, shimmer(), 0.3)
    add(sfx, 3.05, shimmer(0.7), 0.18)
    for i in range(3):
        add(sfx, 13.2 + i * 0.12, pop(700), 0.18)
    add(sfx, doc_dur, whoosh(0.5), 0.35)
    add(sfx, doc_dur + 0.25, shimmer(), 0.3)
    add(sfx, doc_dur + 1.5, pop(800), 0.25)

    tt = np.arange(n) / sr
    duck = 1 - 0.7 * np.clip(np.minimum((tt + 0.2) / 0.2, (doc_dur + 0.3 - tt) / 0.4), 0, 1)
    fade = np.clip(np.minimum(tt / 0.03, (dur - tt) / 1.0), 0, 1)
    out = out / max(1e-6, np.abs(out).max()) * 0.55
    mix = np.clip(out * duck * fade + sfx * 0.9, -1, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())


# ----------------------------- main ---------------------------------
def load_faces(path):
    global FACES
    if os.path.exists(path):
        FACES = json.load(open(path))


def render(src):
    os.makedirs(OUT_DIR, exist_ok=True)
    doc_dur = probe_duration(src)
    total = doc_dur + END_DUR
    nfr = int(round(total * FPS))
    procs = os.cpu_count() or 4
    bounds = np.linspace(0, nfr, procs + 1).astype(int)
    parts = [os.path.join(OUT_DIR, f"_part{i}.mp4") for i in range(procs)]
    with Pool(procs) as pool:
        pool.map(worker, [(src, int(bounds[i]), int(bounds[i + 1]), doc_dur, parts[i]) for i in range(procs)])
    lst = os.path.join(OUT_DIR, "_parts.txt")
    with open(lst, "w") as f:
        f.writelines(f"file '{p}'\n" for p in parts)
    vid = os.path.join(OUT_DIR, "_video.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", vid],
                   check=True)
    music = os.path.join(OUT_DIR, "_music.wav")
    make_audio(music, total, doc_dur)
    out = os.path.join(OUT_DIR, "ortho_premium_4k.mp4")
    subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-i", vid, "-i", src, "-i", music, "-filter_complex",
        "[1:a]aresample=48000,highpass=f=70,lowpass=f=15000,afftdn=nf=-30,"
        "acompressor=threshold=-20dB:ratio=3:attack=5:release=90,aresample=48000[v];"
        "[2:a]aresample=48000[m];[v][m]amix=inputs=2:normalize=0:duration=longest,"
        "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]",
        "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ac", "2",
        "-t", f"{total:.3f}", "-movflags", "+faststart", out], check=True)
    for p in parts + [lst, vid, music]:
        os.remove(p)
    print("Готово:", out)


def preview(src, times):
    os.makedirs(OUT_DIR, exist_ok=True)
    doc_dur = probe_duration(src)
    for t in times:
        it = read_frames(src, t) if t < doc_dur else iter(())
        img = frame_at(t, doc_dur, it, {}, src).convert("RGB")
        img.resize((1080, 1920), Image.LANCZOS).save(os.path.join(OUT_DIR, f"op_prev_{t:05.2f}.png"))
        print("превью", t, flush=True)


if __name__ == "__main__":
    load_faces(os.path.join(ROOT, "assets", "faces_doctor.json"))
    if len(sys.argv) > 2 and sys.argv[2] == "preview":
        preview(sys.argv[1], [float(x) for x in sys.argv[3:]])
    else:
        render(sys.argv[1])
