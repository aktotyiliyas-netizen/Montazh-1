#!/usr/bin/env python3
"""Монтаж ролика «Цирконий коронка»: хук с фото коронки, 3D-анимация, субтитры.

Сначала один раз отрендерить коронку:  python3 crown_render.py
    python3 edit_hook.py <исходник.MOV>          → out/cirkoniy_hook_subs.mp4
    python3 edit_hook.py <исходник.MOV> preview 1.0 3.2 8.5   → кадры-превью в out/

Тексты субтитров и тайминги — в SUBS ниже (можно поправить и пересобрать).
"""
import math
import os
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(ROOT, "fonts", "Geologica.ttf")
OUT_DIR = os.path.join(ROOT, "out")
W, H, FPS = 1080, 1920, 30

# ============================ НАСТРОЙКИ ============================
OLD_PRICE = "80 000 ₸"
NEW_PRICE = "49 990 ₸"
TOP_BADGE = "Цирконий коронка"
WEIGHT = "Bold"        # один стиль шрифта для всех надписей (как в верхней плашке)

# Субтитры: фраза = список (слово, начало, конец) в секундах.
SUBS = [
    [("80 000", 0.00, 0.86), ("теңгелік", 0.86, 1.20)],
    [("цирконий", 1.20, 1.60), ("коронка,", 1.60, 2.00)],
    [("енді", 2.12, 2.40), ("небәрі", 2.40, 2.82)],
    [("49 990", 2.82, 3.86), ("теңге!", 3.86, 4.70)],
    [("Цирконий", 4.90, 5.66), ("коронка", 5.66, 6.10)],
    [("тісіңізді", 6.10, 6.70), ("ішінен", 6.70, 6.88)],
    [("шірітпейді,", 6.88, 7.50)],
    [("Деснаңызды", 7.60, 8.34)],
    [("уақыт", 8.34, 8.66), ("өте келе", 8.66, 9.02)],
    [("қызартып,", 9.02, 9.44), ("көгертпейді.", 9.44, 10.10)],
    [("Өзіңіздің", 10.18, 11.08), ("тісіңіздей", 11.08, 11.50)],
    [("көрінеді,", 11.50, 12.00)],
    [("ағзаға", 12.00, 12.68), ("берік.", 12.68, 13.10)],
    [("Бүгінгі", 13.30, 14.00), ("емес,", 14.00, 14.30)],
    [("бірнеше", 14.38, 14.90), ("жылдан", 14.90, 15.24), ("кейінгі", 15.24, 15.46)],
    [("күлкіңізді", 15.46, 16.02), ("ойлаңыз", 16.02, 16.80)],
]
# слова, которые подсвечиваются особым цветом
ACCENT = {"49 990", "шірітпейді,", "көгертпейді.", "берік.", "күлкіңізді", "80 000"}
SUB_Y = 1470          # центр строки субтитров (над интерфейсом Reels)
HOOK_END = 4.8        # первый монтажный стык исходника
PHOTO_END = 2.82      # 0 … PHOTO_END — полноэкранное «фото» коронки (хук)
BROLL = (4.8, 7.6)    # вставка: 3D-анимация — коронку надевают на зуб
CUTS = [4.8, 7.6, 13.4333]
SMILE_IMG = os.path.join(ROOT, "assets", "smile.jpg")    # финал: «бірнеше жылдан кейінгі күлкіңізді»
SMILE_START = 14.38
ALL_CUTS = CUTS
CROWN_DIR = os.path.join(OUT_DIR, "_crown")
BEFORE_IMG = os.path.join(ROOT, "assets", "do.jpg")      # фото ДО (хук)
AFTER_IMG = os.path.join(ROOT, "assets", "posle.jpg")    # фото ПОСЛЕ (хук)
WIPE = (1.05, 0.65)                                      # начало и длительность шторки ДО → ПОСЛЕ
# ===================================================================

YELLOW = (255, 214, 64)
RED = (255, 72, 72)
TEAL = (20, 184, 166)
BLUE = (30, 110, 220)      # цвет кресла из видео
WHITE = (255, 255, 255)
DARK = (14, 22, 38)


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease_out(t):
    t = clamp(t)
    return 1 - (1 - t) ** 3


def ease_in_out(t):
    t = clamp(t)
    return 4 * t ** 3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def ease_back(t, s=2.2):
    t = clamp(t)
    return 1 + (s + 1) * (t - 1) ** 3 + s * (t - 1) ** 2


def prog(t, a, d):
    return clamp((t - a) / d)


_fonts = {}


def font(size, weight=None):
    weight = weight or WEIGHT
    k = (size, weight)
    if k not in _fonts:
        f = ImageFont.truetype(FONT, size)
        f.set_variation_by_name(weight)
        _fonts[k] = f
    return _fonts[k]


_cache = {}


def label(text, size, fill, stroke=0, stroke_fill=(0, 0, 0), weight=None, shadow=True):
    """Текст с обводкой и мягкой тенью → RGBA (кэшируется)."""
    k = (text, size, fill, stroke, stroke_fill, weight, shadow)
    if k in _cache:
        return _cache[k]
    f = font(size, weight)
    l, _, r, _ = f.getbbox(text, stroke_width=stroke)
    asc, desc = f.getmetrics()
    pad = 30
    w, h = r - l + 2 * pad, asc + desc + 2 * pad + stroke * 2
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if shadow:
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((pad - l, pad + stroke + 8), text, font=f, fill=(0, 0, 0, 150),
                                stroke_width=stroke, stroke_fill=(0, 0, 0, 150))
        img = sh.filter(ImageFilter.GaussianBlur(9))
    ImageDraw.Draw(img).text((pad - l, pad + stroke), text, font=f, fill=fill,
                             stroke_width=stroke, stroke_fill=stroke_fill)
    _cache[k] = img
    return img


def pill(w, h, fill, r=None, shadow=True):
    k = ("pill", w, h, fill, r, shadow)
    if k in _cache:
        return _cache[k]
    r = h // 2 if r is None else r
    ss, pad = 2, 34
    img = Image.new("RGBA", ((w + 2 * pad) * ss, (h + 2 * pad) * ss), (0, 0, 0, 0))
    if shadow:
        ImageDraw.Draw(img).rounded_rectangle((pad * ss, (pad + 10) * ss, (pad + w) * ss, (pad + h + 10) * ss),
                                              r * ss, fill=(0, 0, 0, 110))
        img = img.filter(ImageFilter.GaussianBlur(14 * ss))
    ImageDraw.Draw(img).rounded_rectangle((pad * ss, pad * ss, (pad + w) * ss, (pad + h) * ss), r * ss, fill=fill)
    img = img.resize((w + 2 * pad, h + 2 * pad), Image.LANCZOS)
    _cache[k] = img
    return img


def paste(canvas, img, cx, cy, alpha=1.0, scale=1.0, rot=0.0):
    if alpha <= 0.01 or scale <= 0.01:
        return
    if abs(scale - 1) > 1e-3:
        img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.BICUBIC)
    if rot:
        img = img.rotate(rot, resample=Image.BICUBIC, expand=True)
    if alpha < 0.999:
        img = img.copy()
        img.putalpha(img.getchannel("A").point(lambda v: int(v * alpha)))
    canvas.alpha_composite(img, (int(cx - img.width / 2), int(cy - img.height / 2)))


# --------------------------- камера --------------------------------
FACE = (510, 800)   # лицо в первом кадре — центр для зумов хука


def camera(t):
    """Возвращает (zoom, cx, cy, dx, dy) для кадра t."""
    if t < HOOK_END:
        z = 1.25 - 0.17 * ease_out(prog(t, 0, 0.35))          # punch-out на старте
        z += 0.05 * prog(t, 0.35, 2.4)                         # медленный наезд
        z += 0.22 * ease_out(prog(t, 2.82, 0.12)) * (1 - ease_in_out(prog(t, 3.9, 0.8)))  # удар на цене
        sh = math.exp(-max(0, t - 2.82) * 9) if t >= 2.82 else 0
        dx = 16 * sh * math.sin(t * 95)
        dy = 12 * sh * math.cos(t * 83)
        return z, FACE[0], FACE[1], dx, dy
    # после хука — лёгкий наезд внутри каждого плана + punch-in на стыках
    starts = [HOOK_END] + CUTS[1:]
    s = max(c for c in starts if c <= t)
    z = 1.0 + 0.04 * prog(t, s, 4.0) + 0.08 * (1 - ease_out(prog(t, s, 0.3)))
    for b in BEATS:                                   # punch-in на начале фраз
        if b <= t < CUTS[-1]:
            z += 0.035 + 0.09 * (1 - ease_out(prog(t, b, 0.35)))
    return z, W / 2, H * 0.42, 0, 0


def apply_camera(frame, t):
    z, cx, cy, dx, dy = camera(t)
    if z <= 1.001 and not dx and not dy:
        return frame
    cw, ch = W / z, H / z
    # масштаб вокруг точки (cx, cy): она остаётся на своём месте в кадре
    x0 = clamp(cx - cx / z + dx, 0, W - cw)
    y0 = clamp(cy - cy / z + dy, 0, H - ch)
    return frame.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + ch))


# --------------------------- коронка: фото и анимация ----------------
def crown_sprite(kind, i):
    k = ("crown", kind, i)
    if k not in _cache:
        _cache[k] = Image.open(os.path.join(CROWN_DIR, f"{kind}_{i:03d}.png")).convert("RGBA")
    return _cache[k]


def _gradient(top, bottom, glow_y, glow_col, glow_r):
    y, x = np.ogrid[:H, :W]
    v = (y / H)[..., None]
    img = np.array(top, np.float32) * (1 - v) + np.array(bottom, np.float32) * v
    img = np.broadcast_to(img, (H, W, 3)).copy()
    d = np.sqrt(((x - W / 2) / glow_r) ** 2 + ((y - glow_y) / glow_r) ** 2)
    a = (np.clip(1 - d, 0, 1) ** 2)[..., None]
    img = img * (1 - a) + np.array(glow_col, np.float32) * a
    noise = np.random.default_rng(1).normal(0, 1.6, (H, W, 1))   # против полос на градиенте
    return Image.fromarray(np.clip(img + noise, 0, 255).astype(np.uint8)).convert("RGBA")


_BG = {}


def photo_bg():
    if "photo" not in _BG:
        _BG["photo"] = _gradient((10, 40, 96), (4, 14, 36), 760, (70, 140, 235), 760)
    return _BG["photo"].copy()


def broll_bg():
    if "broll" not in _BG:
        _BG["broll"] = _gradient((150, 192, 242), (40, 96, 196), 760, (236, 244, 255), 620)
    return _BG["broll"].copy()


PH_W, PH_H, PH_Y = 960, 500, 380        # карточка ДО/ПОСЛЕ над головой врача: размер и центр по Y


def _load_photo(path):
    k = ("ph", path)
    if k not in _cache:
        im = Image.open(path).convert("RGB")
        sc = max(PH_W / im.width, PH_H / im.height)
        im = im.resize((round(im.width * sc), round(im.height * sc)), Image.LANCZOS)
        x0, y0 = (im.width - PH_W) // 2, (im.height - PH_H) // 2
        _cache[k] = im.crop((x0, y0, x0 + PH_W, y0 + PH_H))
    return _cache[k]


def before_after(c, t):
    """Хук: поверх видео (врач говорит) — карточка ДО → шторка → ПОСЛЕ."""
    if t >= PHOTO_END:
        return
    before, after = _load_photo(BEFORE_IMG), _load_photo(AFTER_IMG)
    u = ease_in_out(prog(t, *WIPE))
    split = int(PH_W * u)
    ph = before.copy()
    if split > 0:
        ph.paste(after.crop((0, 0, split, PH_H)), (0, 0))
    # медленный наезд внутри карточки
    z = 1.0 + 0.06 * prog(t, 0, PHOTO_END)
    if z > 1.001:
        cw, ch = PH_W / z, PH_H / z
        ph = ph.resize((PH_W, PH_H), Image.BICUBIC,
                       box=((PH_W - cw) / 2, (PH_H - ch) / 2, (PH_W + cw) / 2, (PH_H + ch) / 2))
    k = ("phmask",)
    if k not in _cache:
        m = Image.new("L", (PH_W * 2, PH_H * 2), 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, PH_W * 2 - 1, PH_H * 2 - 1), 72, fill=255)
        _cache[k] = m.resize((PH_W, PH_H), Image.LANCZOS)
    ph = ph.convert("RGBA")
    ph.putalpha(_cache[k])
    s = 1.06 - 0.06 * ease_out(prog(t, 0, 0.35))
    paste(c, pill(PH_W + 16, PH_H + 16, WHITE + (255,), r=44), W / 2, PH_Y, 1, s)
    paste(c, ph, W / 2, PH_Y, 1, s)
    top, left = PH_Y - PH_H * s / 2, W / 2 - PH_W * s / 2
    # линия шторки с ручкой
    if 0 < u < 1:
        x = left + split * s
        d = ImageDraw.Draw(c)
        d.rectangle((x - 4, top, x + 4, top + PH_H * s), fill=WHITE + (255,))
        d.ellipse((x - 34, PH_Y - 34, x + 34, PH_Y + 34), fill=WHITE + (255,))
        d.polygon([(x - 8, PH_Y - 13), (x - 22, PH_Y), (x - 8, PH_Y + 13)], fill=BLUE + (255,))
        d.polygon([(x + 8, PH_Y - 13), (x + 22, PH_Y), (x + 8, PH_Y + 13)], fill=BLUE + (255,))
    # подписи ДО / ПОСЛЕ
    a_do = ease_back(prog(t, 0.1, 0.35)) * (1 - prog(t, WIPE[0] + 0.1, 0.25))
    a_po = ease_back(prog(t, WIPE[0] + WIPE[1] - 0.15, 0.4))
    for txt, a, col in (("До", a_do, RED), ("После", a_po, TEAL)):
        if a > 0.01:
            lb = label(txt, 50, WHITE, shadow=False)
            paste(c, pill(lb.width + 6, 84, col + (255,)), left + 40 + lb.width / 2, top + 75, 1, a)
            paste(c, lb, left + 40 + lb.width / 2, top + 75, 1, a)
    if a_po > 0:
        sparkles(c, t - (WIPE[0] + WIPE[1] - 0.2), 1, cy=PH_Y)


def crown_photo(t):
    """Хук: студийное фото коронки на весь экран."""
    c = photo_bg()
    i = min(int(t * FPS), 143)
    sp = crown_sprite("photo", i)
    s = (0.86 + 0.10 * ease_out(prog(t, 0, 2.8))) * (1.12 - 0.12 * ease_out(prog(t, 0, 0.35)))
    # мягкая тень под коронкой
    sh = Image.new("RGBA", (700, 160), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse((60, 40, 640, 120), fill=(0, 0, 0, 150))
    paste(c, sh.filter(ImageFilter.GaussianBlur(26)), W / 2, 1090, 1, s)
    float_y = 6 * math.sin(t * 2.4)
    paste(c, sp, W / 2, 730 + float_y, 1, s * 1.05)
    # блики-звёздочки на глазури
    d = ImageDraw.Draw(c)
    for k, (sx, sy, ph) in enumerate([(-170, -230, 0.3), (210, -120, 1.1), (-60, 60, 1.9)]):
        a = max(0.0, math.sin((t * 1.6 + ph) * math.pi)) ** 6
        if a > 0.02:
            r = 38 * a
            x, y = W / 2 + sx * s, 730 + sy * s + float_y
            d.polygon([(x, y - r), (x + r * .18, y - r * .18), (x + r, y), (x + r * .18, y + r * .18),
                       (x, y + r), (x - r * .18, y + r * .18), (x - r, y), (x - r * .18, y - r * .18)],
                      fill=(255, 255, 255, int(235 * a)))
    return c


def crown_card(c, t):
    """После фото: коронка в круглой карточке рядом с новой ценой."""
    if not (PHOTO_END <= t < HOOK_END):
        return
    p = ease_back(prog(t, PHOTO_END + 0.05, 0.4))
    out = 1 - ease_in_out(prog(t, HOOK_END - 0.25, 0.25))
    if p <= 0:
        return
    k = ("card",)
    if k not in _cache:
        r = 165
        m = Image.new("L", (2 * r * 2, 2 * r * 2), 0)
        ImageDraw.Draw(m).ellipse((0, 0, 4 * r - 1, 4 * r - 1), fill=255)
        _cache[k] = (r, m.resize((2 * r, 2 * r), Image.LANCZOS))
    r, mask = _cache[k]
    card = Image.new("RGBA", (2 * r + 40, 2 * r + 40), (0, 0, 0, 0))
    ring = pill(2 * r + 24, 2 * r + 24, WHITE + (255,))
    inner = _BG.get("photo") or photo_bg()
    inner = inner.crop((W // 2 - 380, 350, W // 2 + 380, 1110)).resize((2 * r, 2 * r))
    sp = crown_sprite("photo", min(int(t * FPS), 143)).resize((2 * r + 30, 2 * r + 30), Image.LANCZOS)
    inner.alpha_composite(sp, (-15, -5))
    inner.putalpha(mask)
    card.alpha_composite(inner, (20, 20))
    cx, cy = W - 205, 640
    paste(c, ring, cx, cy, out, p)
    paste(c, card, cx, cy, out, p, rot=8 * (1 - ease_out(prog(t, PHOTO_END, 0.5))))


SMILE_CROP = (20, 250, 683, 830)        # участок фото с улыбкой
SMILE_W, SMILE_H, SMILE_Y = 620, 430, 1185


def smile_card(c, t):
    """Финал: поверх видео (врач говорит) — карточка с фото улыбки на уровне груди."""
    if t < SMILE_START:
        return
    k = ("smile",)
    if k not in _cache:
        im = Image.open(SMILE_IMG).convert("RGB").crop(SMILE_CROP)
        sc = max(SMILE_W / im.width, SMILE_H / im.height)
        im = im.resize((round(im.width * sc), round(im.height * sc)), Image.LANCZOS)
        x0, y0 = (im.width - SMILE_W) // 2, (im.height - SMILE_H) // 2
        im = im.crop((x0, y0, x0 + SMILE_W, y0 + SMILE_H)).filter(ImageFilter.UnsharpMask(2, 50, 2))
        m = Image.new("L", (SMILE_W * 2, SMILE_H * 2), 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, SMILE_W * 2 - 1, SMILE_H * 2 - 1), 64, fill=255)
        _cache[k] = (im, m.resize((SMILE_W, SMILE_H), Image.LANCZOS))
    im, mask = _cache[k]
    z = 1.0 + 0.08 * ease_in_out(prog(t, SMILE_START, 2.4))     # медленный наезд внутри карточки
    cw, ch = SMILE_W / z, SMILE_H / z
    ph = im.resize((SMILE_W, SMILE_H), Image.BICUBIC,
                   box=((SMILE_W - cw) / 2, (SMILE_H - ch) / 2, (SMILE_W + cw) / 2, (SMILE_H + ch) / 2))
    ph = ph.convert("RGBA")
    ph.putalpha(mask)
    p = ease_back(prog(t, SMILE_START, 0.45))
    rot = -6 * (1 - ease_out(prog(t, SMILE_START, 0.6)))
    paste(c, pill(SMILE_W + 18, SMILE_H + 18, WHITE + (255,), r=40), W / 2, SMILE_Y, 1, p, rot)
    paste(c, ph, W / 2, SMILE_Y, 1, p, rot)
    sparkles(c, t - SMILE_START - 0.2, 1, cy=SMILE_Y)


def broll(t):
    """Вставка: 3D-анимация — циркониевую коронку надевают на подготовленный зуб."""
    c = broll_bg()
    i = min(int(round((t - BROLL[0]) * FPS)), 83)
    sp = crown_sprite("place", i)
    k = ("fade",)
    if k not in _cache:                       # низ десны плавно растворяется в фоне
        a = np.ones((sp.height, sp.width), np.float32)
        ramp = np.linspace(1, 0, 260) ** 1.5
        a[-260:] *= ramp[:, None]
        _cache[k] = Image.fromarray((a * 255).astype(np.uint8))
    sp = sp.copy()
    sp.putalpha(Image.fromarray((np.asarray(sp.getchannel("A"), np.float32)
                                 * np.asarray(_cache[k], np.float32) / 255).astype(np.uint8)))
    z = 1.0 + 0.06 * prog(t, BROLL[0], 2.8)
    paste(c, sp, W / 2, 840, 1, z)
    # «щелчок» посадки: кольцо-волна + звёздочки
    land = BROLL[0] + 1.25
    u = prog(t, land, 0.55)
    if 0 < u < 1:
        ring = Image.new("RGBA", (900, 900), (0, 0, 0, 0))
        rr = 120 + 300 * ease_out(u)
        ImageDraw.Draw(ring).ellipse((450 - rr, 450 - rr * 0.5, 450 + rr, 450 + rr * 0.5),
                                     outline=(255, 255, 255, int(220 * (1 - u))), width=10)
        paste(c, ring.filter(ImageFilter.GaussianBlur(2)), W / 2, 700, 1, z)
        sparkles(c, t - land, 1, cy=640)
    # подпись над коронкой
    q = ease_back(prog(t, land + 0.25, 0.4))
    if q > 0:
        txt = label("Цирконий", 50, WHITE, shadow=False)
        paste(c, pill(txt.width + 10, 92, BLUE + (255,)), W / 2, 470, 1, q)
        paste(c, txt, W / 2, 470, 1, q)
        tri = Image.new("RGBA", (60, 40), (0, 0, 0, 0))
        ImageDraw.Draw(tri).polygon([(0, 0), (60, 0), (30, 34)], fill=BLUE + (255,))
        paste(c, tri, W / 2, 530, 1, q)
    return c


# --------------------------- графика хука ---------------------------
def hook_graphics(c, t):
    if t >= HOOK_END:
        return
    out = 1 - ease_in_out(prog(t, HOOK_END - 0.25, 0.25))
    # бейдж сверху
    p = ease_back(prog(t, PHOTO_END + 0.1, 0.45))
    if p > 0:
        txt = label(TOP_BADGE, 54, WHITE, shadow=False)
        bg = pill(txt.width + 20, 104, BLUE + (255,))
        paste(c, bg, W / 2, 300, out, p)
        paste(c, txt, W / 2, 300, out, p)
    # старая цена
    p_old = ease_back(prog(t, 0.08, 0.45))
    if p_old > 0:
        shrink = 1 - 0.28 * ease_in_out(prog(t, 2.82, 0.3))
        lift = -100 * ease_in_out(prog(t, 2.82, 0.3))
        old = label(OLD_PRICE, 120, WHITE, 6, (0, 0, 0))
        oy = 1200 + lift
        paste(c, old, W / 2, oy, out, p_old * shrink)
        # зачёркивание
        sp = ease_out(prog(t, 2.12, 0.35))
        if sp > 0:
            lw = (old.width - 70) * shrink
            ln = Image.new("RGBA", (int(lw) + 20, 40), (0, 0, 0, 0))
            ImageDraw.Draw(ln).rounded_rectangle((10, 8, 10 + int(lw * sp), 32), 12, fill=RED + (255,))
            paste(c, ln, W / 2, oy + 6, out, 1, rot=6)
    # «небәрі» + новая цена
    pn = prog(t, 2.82, 0.42)
    if pn > 0:
        s = ease_back(pn, 3.0)
        lab = label("Небәрі", 66, WHITE, 5, (0, 0, 0))
        paste(c, lab, W / 2, 1215, out, s)
        price = label(NEW_PRICE, 210, BLUE, 12, WHITE)
        fit = min(1.0, (W - 20) / price.width)        # длинная цена — уменьшаем под ширину кадра
        pulse = 1 + 0.03 * math.sin((t - 3.3) * 10) * prog(t, 3.3, 0.2)
        paste(c, price, W / 2, 1365, out, s * pulse * fit, rot=-3 * (1 - ease_out(pn)))
        sparkles(c, t - 2.82, out)
    # вспышка
    fl = max(0.0, 1 - abs(t - 2.84) / 0.12) * 0.75 + max(0.0, 1 - t / 0.12) * 0.6
    if fl > 0:
        c.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(255 * fl))))


SPARK = [(-380, -120, 1.0), (360, -150, 0.8), (-300, 150, 0.7), (400, 110, 0.9), (0, -230, 0.6),
         (-440, 10, 0.5), (450, -20, 0.6)]


def sparkles(c, dt, alpha, cy=1340):
    if dt < 0 or dt > 1.4:
        return
    d = ImageDraw.Draw(c)
    for i, (sx, sy, s) in enumerate(SPARK):
        k = math.sin(math.pi * clamp((dt - i * 0.04) / 0.9))
        if k <= 0:
            continue
        r = 46 * s * k
        x, y = W / 2 + sx * (0.7 + 0.3 * k), cy + sy * (0.7 + 0.3 * k)
        col = WHITE + (int(255 * k * alpha),)
        d.polygon([(x, y - r), (x + r * .22, y - r * .22), (x + r, y), (x + r * .22, y + r * .22),
                   (x, y + r), (x - r * .22, y + r * .22), (x - r, y), (x - r * .22, y - r * .22)], fill=col)


def corner_tag(c, t):
    """После хука — маленькая плашка с ценой сверху."""
    p = ease_back(prog(t, HOOK_END + 0.4, 0.5))
    if p <= 0:
        return
    txt = label(f"{TOP_BADGE} • {NEW_PRICE}", 44, WHITE, shadow=False)
    bg = pill(txt.width + 10, 86, BLUE + (245,))
    paste(c, bg, W / 2, 285, 1, p)
    paste(c, txt, W / 2, 285, 1, p)


# --------------------------- субтитры ------------------------------
def subtitles(c, t):
    # берём последнюю начавшуюся фразу, чтобы уходящая не перекрывала новую
    live = [ph for ph in SUBS if ph[0][1] - 0.05 <= t < ph[-1][2] + 0.12]
    for ph in live[-1:]:
        st, en = ph[0][1], ph[-1][2]
        if not (st - 0.05 <= t < en + 0.12):
            continue
        if st <= 2.82 < en + 0.01 and st >= 2.8:   # на «49 990 теңге» говорит графика цены
            break
        a_in = ease_back(prog(t, st - 0.05, 0.22), 2.5)
        a_out = 1 - prog(t, en + 0.02, 0.1)
        size = 84
        imgs = []
        for w, ws, we in ph:
            active = ws <= t < we + (0.1 if (w, ws, we) == ph[-1] else 0)
            spoken = t >= ws
            # белые слова с чёрной обводкой, текущее слово — жёлтое
            col, stroke_col = (YELLOW, (0, 0, 0)) if active else (WHITE, (0, 0, 0))
            im = label(w, size, col, 7, stroke_col)
            pop = 1 + 0.14 * (1 - ease_out(prog(t, ws, 0.18))) if spoken and active else 1
            imgs.append((im, pop))
        gap = -2   # компенсация паддинга вокруг слов
        total = sum(im.width * p for im, p in imgs) + gap * (len(imgs) - 1)
        if total > W - 60:   # не влезает — уменьшаем
            k = (W - 60) / total
            imgs = [(im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS), p) for im, p in imgs]
            total = sum(im.width * p for im, p in imgs) + gap * k * (len(imgs) - 1)
            gap *= k
        x = W / 2 - total / 2
        for im, pop in imgs:
            paste(c, im, x + im.width * pop / 2, SUB_Y, a_out * clamp(a_in * 1.5), a_in * pop)
            x += im.width * pop + gap
        break


# --------------------------- переходы ------------------------------
BEATS = [10.18]   # начала фраз внутри длинного плана — punch-in + световой блик
WHIP = 0.22            # половина длительности whip-перехода на стыках


def hblur(img, k):
    """Горизонтальный «смаз» движения."""
    if k < 2:
        return img
    return img.resize((max(8, int(W / k)), H), Image.BILINEAR).resize((W, H), Image.BILINEAR)


def transition(img, t):
    for cut in ALL_CUTS:
        if cut - WHIP <= t < cut:              # уезжает влево
            u = (t - (cut - WHIP)) / WHIP
            off, k = -W * u ** 3 * 0.6, 1 + 40 * u ** 2
        elif cut <= t < cut + WHIP:            # приезжает справа
            u = 1 - (t - cut) / WHIP
            off, k = W * u ** 3 * 0.6, 1 + 40 * u ** 2
        else:
            continue
        arr = np.roll(np.asarray(img), int(off), axis=1)
        return hblur(Image.fromarray(arr), k)
    for b in BEATS:                            # лёгкий смаз на punch-in
        u = 1 - prog(t, b, 0.15)
        if b <= t and u > 0:
            z = img.resize((W // 2, H // 2), Image.BILINEAR).resize((W, H), Image.BILINEAR)
            return Image.blend(img, z, 0.6 * u)
    return img


def _leak():
    y, x = np.ogrid[:H, :W]
    out = np.zeros((H, W, 4), np.float32)
    for cx, cy, r, col in [(0.1, 0.2, 0.55, (255, 170, 80)), (0.9, 0.75, 0.5, (90, 150, 255))]:
        d = np.sqrt(((x / W - cx) / r) ** 2 + ((y / H - cy) / (r * W / H)) ** 2)
        a = np.clip(1 - d, 0, 1) ** 2
        for i in range(3):
            out[..., i] = np.maximum(out[..., i], col[i] * (a > 0))
        out[..., 3] = np.maximum(out[..., 3], a * 200)
    return Image.fromarray(out.astype(np.uint8), "RGBA")


LEAK = None


def light_leak(c, t):
    global LEAK
    for b in BEATS + ALL_CUTS + [0.0]:
        k = math.sin(math.pi * prog(t, b - 0.05, 0.6))
        if k > 0.01:
            if LEAK is None:
                LEAK = _leak()
            lk = LEAK.copy()
            lk.putalpha(lk.getchannel("A").point(lambda v: int(v * k)))
            shift = int((prog(t, b - 0.05, 0.6) - 0.5) * 300)
            c.alpha_composite(lk, (shift, 0) if shift >= 0 else (0, 0), (0, 0) if shift >= 0 else (-shift, 0))
            return


# --------------------------- кадр целиком --------------------------
def cut_flash(c, t):
    for cut in ALL_CUTS:
        k = max(0.0, 1 - abs(t - cut) / 0.1)
        if k > 0:
            c.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(150 * k))))


def vignette():
    y, x = np.ogrid[:H, :W]
    d = np.sqrt(((x - W / 2) / (W / 2)) ** 2 + ((y - H / 2) / (H / 2)) ** 2)
    a = (np.clip(d - 0.75, 0, 1) * 160).astype(np.uint8)
    v = np.zeros((H, W, 4), np.uint8)
    v[..., 3] = a
    return Image.fromarray(v, "RGBA")


VIG = None


def process(frame, t):
    global VIG
    if VIG is None:
        VIG = vignette()
    if BROLL[0] <= t < BROLL[1]:
        img = broll(t)
    else:
        img = apply_camera(frame, t).convert("RGBA")
    img = transition(img.convert("RGB"), t).convert("RGBA")
    img.alpha_composite(VIG)
    before_after(img, t)
    smile_card(img, t)
    crown_card(img, t)
    hook_graphics(img, t)
    if t >= HOOK_END:
        corner_tag(img, t)
    subtitles(img, t)
    cut_flash(img, t)
    light_leak(img, t)
    return img.convert("RGB")


# --------------------------- звуковые эффекты ----------------------
def make_sfx(path, dur, sr=48000):
    n = int(dur * sr)
    out = np.zeros(n)
    rng = np.random.default_rng(3)

    def add(t0, sig):
        a = int(t0 * sr)
        b = min(n, a + len(sig))
        if a < n:
            out[a:b] += sig[: b - a]

    def whoosh(d=0.45, vol=0.35):
        m = int(d * sr)
        s = np.linspace(0, 1, m)
        nz = rng.standard_normal(m)
        # скользящий фильтр: нарастающая «яркость»
        sm = np.convolve(nz, np.ones(40) / 40, "same")
        sig = (sm * (1 - s) + nz * 0.25 * s) * np.sin(np.pi * s) ** 2
        return vol * sig / (np.abs(sig).max() + 1e-9)

    def impact(vol=0.8):
        m = int(0.9 * sr)
        s = np.arange(m) / sr
        boom = np.sin(2 * np.pi * (45 + 90 * np.exp(-s * 25)) * s) * np.exp(-s * 5)
        click = rng.standard_normal(m) * np.exp(-s * 60) * 0.5
        return vol * (boom + click) / 1.5

    def ding(vol=0.35):
        m = int(1.2 * sr)
        s = np.arange(m) / sr
        sig = sum(a * np.sin(2 * np.pi * f * s) * np.exp(-s * d)
                  for f, a, d in [(1568, 1, 4), (2349, .5, 6), (3136, .3, 8), (4699, .15, 10)])
        return vol * sig / 2

    def pop(vol=0.18):
        m = int(0.08 * sr)
        s = np.arange(m) / sr
        return vol * np.sin(2 * np.pi * (900 - 5000 * s) * s) * np.exp(-s * 50)

    add(0.0, whoosh(0.35, 0.3))
    add(0.08, pop(0.22))
    add(PHOTO_END + 0.1, pop(0.2))
    add(WIPE[0] - 0.05, whoosh(WIPE[1] + 0.1, 0.32))   # шторка ДО → ПОСЛЕ
    add(WIPE[0] + WIPE[1] - 0.1, ding(0.22))
    add(2.05, whoosh(0.35, 0.28))          # зачёркивание
    add(2.80, impact(0.75))
    add(2.82, ding(0.32))
    for cut in ALL_CUTS:
        add(cut - 0.25, whoosh(0.45, 0.3))
    add(HOOK_END + 0.4, pop(0.15))
    add(SMILE_START - 0.1, whoosh(0.3, 0.25))   # карточка улыбки
    add(SMILE_START + 0.05, ding(0.2))
    add(BROLL[0] + 1.22, impact(0.35))      # коронка «садится» на зуб
    add(BROLL[0] + 1.25, ding(0.22))
    for b in BEATS:
        add(b - 0.12, whoosh(0.3, 0.2))
        add(b, pop(0.14))
    pcm = (np.clip(out, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


# --------------------------- рендер --------------------------------
# HDR → SDR, лёгкое шумоподавление, цвет, резкость
TONEMAP = ("zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,"
           "zscale=t=bt709:m=bt709:r=tv,format=yuv420p,hqdn3d=1.2:1.0:4:4,"
           "eq=gamma=1.28:contrast=1.07:saturation=1.14,"
           f"scale={W}:{H}:flags=lanczos,unsharp=5:5:0.55:3:3:0.0,format=rgb24")


def probe_duration(src):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", src]).strip())


def read_frames(src, start=None):
    cmd = ["ffmpeg", "-v", "error"] + (["-ss", str(start)] if start is not None else []) + \
          ["-i", src, "-vf", TONEMAP, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    size = W * H * 3
    while True:
        buf = p.stdout.read(size)
        if len(buf) < size:
            break
        yield Image.frombuffer("RGB", (W, H), buf)
    p.wait()


def main(src):
    os.makedirs(OUT_DIR, exist_ok=True)
    dur = probe_duration(src)
    sfx = os.path.join(OUT_DIR, "_sfx.wav")
    make_sfx(sfx, dur)
    out = os.path.join(OUT_DIR, "cirkoniy_hook_subs.mp4")
    tmp = os.path.join(OUT_DIR, "_video.mp4")
    enc = subprocess.Popen([
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-preset", "slow", "-crf", "15", "-profile:v", "high", "-tune", "film", "-pix_fmt", "yuv420p",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", tmp],
        stdin=subprocess.PIPE)
    for i, fr in enumerate(read_frames(src)):
        enc.stdin.write(process(fr, i / FPS).tobytes())
        if i % 60 == 0:
            print(f"кадр {i}")
    enc.stdin.close()
    enc.wait()
    # звук: голос (чистка + компрессия + нормализация) + звуковые эффекты
    subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-i", tmp, "-i", src, "-i", sfx,
        "-filter_complex",
        "[1:a]aresample=48000,highpass=f=70,afftdn=nf=-28,equalizer=f=3500:t=q:w=1.2:g=2.5,acompressor=threshold=-20dB:ratio=3:attack=5:release=80,"
        "loudnorm=I=-15:TP=-1.5:LRA=9,aresample=48000[v];[2:a]aresample=48000,volume=0.9[s];"
        "[v][s]amix=inputs=2:normalize=0:duration=longest[a]",
        "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-t", f"{dur:.3f}", "-movflags", "+faststart", out], check=True)
    os.remove(sfx)
    os.remove(tmp)
    print("Готово:", out)


def preview(src, times):
    os.makedirs(OUT_DIR, exist_ok=True)
    for t in times:
        fr = next(read_frames(src, start=t))
        process(fr, t).save(os.path.join(OUT_DIR, f"prev_{t:.2f}.png"))


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[2] == "preview":
        preview(sys.argv[1], [float(x) for x in sys.argv[3:]])
    else:
        main(sys.argv[1])
