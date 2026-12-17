#!/usr/bin/env python3
"""«Севоран газы — балалар тісін ұйқыда емдеу»: видео и макеты для таргета.

Что получается (папка out/):
  sevoran_kz.mp4 / sevoran_ru.mp4          — 1080x1920 (9:16), 15 сек, 30 fps, H.264 + AAC
  sevoran_story_kz.png / _ru.png           — макет сторис 1080x1920
  sevoran_post_kz.png / _ru.png            — макет поста в ленту 1080x1350 (4:5)

Запуск:
  python3 make_sevoran.py                  — всё (видео + макеты, оба языка)
  python3 make_sevoran.py maket            — только макеты
  python3 make_sevoran.py preview kz 1.5 5 9 13   — кадры видео в PNG

Тексты, цена и контакты — в блоке НАСТРОЙКИ.
"""
import math
import os
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ============================ НАСТРОЙКИ ============================
SHOW_DISC = False   # предупреждение о противопоказаниях (убрано по просьбе заказчика)
CLINIC_NAME = "ASYLBEK DENTAL"   # пусто = не показывать
CLINIC_PHONE = ""       # например "+7 700 000 00 00" — пусто = не показывать
PRICE = ""              # например "45 000 ₸" — пусто = не показывать

TEXTS = {
    "kz": {
        "hook": ["Балаңыз тіс", "емдеуден қорқа ма?"],
        "hook_sub": "Жылау, ұстап отыру, стресс…",
        "headline": ["Севоран газымен", "ұйқыда емдейміз"],
        "headline_sub": "Бала тәтті ұйықтайды — қорқыныш жоқ",
        "benefits_title": "Неге Севоран?",
        "benefits": [
            "Маска арқылы жеңіл ұйықтайды — инесіз",
            "Бір келуде барлық тісті емдейміз",
            "Анестезиолог үнемі бақылауда",
            "Тез оянады, сол күні үйге қайтады",
        ],
        "cta": ["Кеңеске", "жазылыңыз"],
        "button": "ЖАЗЫЛУ",
        "price_label": "бастап",
        "note": "Директке жазыңыз немесе қоңырау шалыңыз",
        "disclaimer": "Қарсы көрсетілім бар. Мамандар кеңесі қажет.",
        "post_title": ["Балалар тісін", "ұйқыда емдеу"],
        "post_badge": "СЕВОРАН ГАЗЫ",
        "photo_hook": "Тіс емдеуден қорқа ма?",
        "real_tag": "Клиникадағы нақты емдеу",
        "address": "Шымкент, Қожанов көшесі, 2/5",
    },
    "ru": {
        "hook": ["Ребёнок боится", "лечить зубы?"],
        "hook_sub": "Слёзы, уговоры, стресс…",
        "headline": ["Лечим во сне", "под Севораном"],
        "headline_sub": "Малыш спокойно спит — никакого страха",
        "benefits_title": "Почему Севоран?",
        "benefits": [
            "Засыпает через маску — без уколов",
            "Все зубы за один визит",
            "Под постоянным контролем анестезиолога",
            "Быстро просыпается, домой в тот же день",
        ],
        "cta": ["Запишитесь", "на консультацию"],
        "button": "ЗАПИСАТЬСЯ",
        "price_label": "от",
        "note": "Пишите в директ или звоните",
        "disclaimer": "Есть противопоказания. Необходима консультация специалиста.",
        "post_title": ["Лечение зубов", "детям во сне"],
        "post_badge": "СЕВОРАН ГАЗ",
        "photo_hook": "Боится лечить зубы?",
        "real_tag": "Реальное лечение в клинике",
        "address": "г. Шымкент, ул. Кожанова, 2/5",
    },
}
HOOK_PHOTO = "assets/hook_photo.jpg"   # фото для крючка (0–3 с) и фото-макетов; пусто = без фото
PHOTO_FOCUS = (0.58, 0.40)              # где на фото лицо (доля ширины, высоты)
CLINIC_VIDEO = "assets/clinic_video.mp4"   # реальное видео лечения из клиники; пусто = не делать
CLINIC_VIDEO_IN = 0.3                      # с какой секунды брать видео
CLINIC_VIDEO_GAIN = 0.5                    # громкость живого звука клиники под музыкой (0 = без него)
MUSIC = True
# ===================================================================

W, H, FPS, DUR = 1080, 1920, 30, 15.0
ROOT = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(ROOT, "fonts", "Geologica.ttf")
OUT_DIR = os.path.join(ROOT, "out")

NAVY = (36, 33, 84)          # тёмно-фиолетовый для текста
VIOLET = (124, 92, 236)
VIOLET_D = (96, 66, 210)
SKY = (118, 196, 255)
YELLOW = (255, 204, 77)
PINK = (255, 133, 161)
CORAL = (255, 107, 107)
WHITE = (255, 255, 255)
DAY_TOP, DAY_BOT = (255, 236, 236), (255, 250, 244)      # тревожная сцена
NIGHT_TOP, NIGHT_BOT = (214, 206, 255), (236, 246, 255)  # «сон»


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
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def prog(t, start, dur):
    return clamp((t - start) / dur)


def lerp_col(a, b, k):
    return tuple(int(x + (y - x) * k) for x, y in zip(a, b))


_fonts = {}


def font(size, weight="Bold"):
    key = (size, weight)
    if key not in _fonts:
        f = ImageFont.truetype(FONT, size)
        f.set_variation_by_name(weight)
        _fonts[key] = f
    return _fonts[key]


_text_cache = {}


def text_img(text, size, color, weight="Bold", stroke=0):
    key = (text, size, color, weight, stroke)
    if key not in _text_cache:
        f = font(size, weight)
        l, _, r, _ = f.getbbox(text)
        asc, desc = f.getmetrics()
        pd = 4 + stroke
        img = Image.new("RGBA", (r - l + 2 * pd, asc + desc + 2 * pd), (0, 0, 0, 0))
        ImageDraw.Draw(img).text((pd - l, pd), text, font=f, fill=color,
                                 stroke_width=stroke, stroke_fill=(20, 12, 50, 170))
        _text_cache[key] = img
    return _text_cache[key]


def fit_size(text, size, max_w, weight="ExtraBold"):
    while size > 30 and font(size, weight).getlength(text) > max_w:
        size -= 2
    return size


def wrap(text, size, max_w, weight="Bold"):
    f = font(size, weight)
    lines, cur = [], ""
    for w in text.split():
        cand = (cur + " " + w).strip()
        if f.getlength(cand) <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def paste(canvas, img, x, y, alpha=1.0, scale=1.0, center=True, angle=0.0):
    if alpha <= 0.001 or scale <= 0.01:
        return
    if abs(scale - 1) > 1e-3:
        img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.LANCZOS)
    if abs(angle) > 0.05:
        img = img.rotate(angle, resample=Image.BICUBIC, expand=True)
    if alpha < 0.999:
        img = img.copy()
        img.putalpha(img.getchannel("A").point(lambda v: int(v * alpha)))
    if center:
        x, y = x - img.width // 2, y - img.height // 2
    canvas.alpha_composite(img, (int(x), int(y)))


_box_cache = {}


def round_box(w, h, r, fill, shadow=True, ss=2):
    key = (w, h, r, fill, shadow)
    if key in _box_cache:
        return _box_cache[key]
    pad = 40 if shadow else 0
    img = Image.new("RGBA", ((w + 2 * pad) * ss, (h + 2 * pad) * ss), (0, 0, 0, 0))
    if shadow:
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle(
            (pad * ss, (pad + 14) * ss, (pad + w) * ss, (pad + h + 14) * ss), r * ss, fill=(60, 40, 140, 45))
        img = sh.filter(ImageFilter.GaussianBlur(18 * ss))
    ImageDraw.Draw(img).rounded_rectangle((pad * ss, pad * ss, (pad + w) * ss, (pad + h) * ss), r * ss, fill=fill)
    out = img.resize((w + 2 * pad, h + 2 * pad), Image.LANCZOS)
    _box_cache[key] = out
    return out


def in_out(t, t_in, t_out, d_in=0.45, d_out=0.3):
    a_in = ease_out(prog(t, t_in, d_in))
    a_out = 1 - ease_in_out(prog(t, t_out, d_out))
    return a_in * a_out, (1 - a_in) * 60 - (1 - a_out) * 60


def star(d, cx, cy, r, fill):
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.polygon(pts, fill=fill)


def sparkle(d, cx, cy, r, fill):
    d.polygon([(cx, cy - r), (cx + r * .22, cy - r * .22), (cx + r, cy), (cx + r * .22, cy + r * .22),
               (cx, cy + r), (cx - r * .22, cy + r * .22), (cx - r, cy), (cx - r * .22, cy - r * .22)], fill=fill)


# --------------------------- background ----------------------------
def grad(top, bot, w=W, h=H):
    g = np.linspace(0, 1, h)[:, None, None]
    arr = np.array(top) * (1 - g) + np.array(bot) * g
    return Image.fromarray(np.broadcast_to(arr, (h, w, 3)).astype(np.uint8)).convert("RGBA")


BG_DAY, BG_NIGHT = grad(DAY_TOP, DAY_BOT), grad(NIGHT_TOP, NIGHT_BOT)
STARS = [(120, 260, 16, 0.0), (960, 190, 20, 1.1), (840, 420, 12, 2.3), (200, 760, 12, 0.7),
         (980, 900, 14, 1.9), (90, 1240, 16, 2.9), (1000, 1420, 12, 0.4), (160, 1700, 14, 1.4),
         (920, 1760, 18, 2.6), (560, 150, 10, 3.3)]
BLOBS = [(160, 360, 260, VIOLET, 0.0), (930, 760, 220, SKY, 1.7),
         (120, 1450, 200, PINK, 3.1), (960, 1650, 250, VIOLET, 4.4)]


def draw_bg(canvas, t, night):
    """night: 0 = день (тревога), 1 = ночь (сон)."""
    if night <= 0:
        canvas.alpha_composite(BG_DAY)
    elif night >= 1:
        canvas.alpha_composite(BG_NIGHT)
    else:
        canvas.alpha_composite(Image.blend(BG_DAY, BG_NIGHT, night))
    layer = Image.new("RGBA", (W // 4, H // 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for x, y, r, c, ph in BLOBS:
        x += 40 * math.sin(t * 0.6 + ph)
        y += 50 * math.cos(t * 0.5 + ph)
        c = lerp_col(CORAL, c, night) if c is not SKY else c
        d.ellipse(((x - r) / 4, (y - r) / 4, (x + r) / 4, (y + r) / 4), fill=c + (34,))
    canvas.alpha_composite(layer.filter(ImageFilter.GaussianBlur(14)).resize((W, H), Image.BILINEAR))
    if night > 0:
        sl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sl)
        for x, y, r, ph in STARS:
            tw = 0.55 + 0.45 * math.sin(t * 3 + ph * 2)
            star(sd, x, y, r * (0.8 + 0.3 * tw), (255, 255, 255, int(220 * night * tw)))
        canvas.alpha_composite(sl)


# --------------------------- tooth hero ----------------------------
SS = 2
CW, CH = 760, 760   # холст персонажа


_body = {}


def tooth_body(cx, top, bw, bh):
    """Силуэт зуба (коронка + 2 корня) с обводкой — считается один раз."""
    if "img" in _body:
        return _body["img"]
    s = SS
    m = Image.new("L", (CW * s, CH * s), 0)
    d = ImageDraw.Draw(m)
    d.rounded_rectangle(((cx - bw / 2) * s, top * s, (cx + bw / 2) * s, (top + bh) * s), 150 * s, fill=255)
    for sx in (-1, 1):
        rx = cx + sx * 112
        d.rounded_rectangle(((rx - 72) * s, (top + bh - 140) * s, (rx + 72) * s, (top + bh + 165) * s),
                            72 * s, fill=255)
    d.rectangle(((cx - 60) * s, (top + bh - 80) * s, (cx + 60) * s, (top + bh + 40) * s), fill=255)
    d.rectangle(((cx - 40) * s, (top + bh + 70) * s, (cx + 40) * s, (top + bh + 200) * s), fill=0)
    d.ellipse(((cx - 40) * s, (top + bh + 30) * s, (cx + 40) * s, (top + bh + 110) * s), fill=0)
    outline = m.filter(ImageFilter.MaxFilter(25))
    img = Image.new("RGBA", m.size, (196, 186, 238, 0))
    img.putalpha(outline)
    white = Image.new("RGBA", m.size, (255, 255, 255, 0))
    white.putalpha(m)
    img.alpha_composite(white)
    _body["img"] = img
    return img


def tooth_char(fear, sleep, cap, t):
    """Мультяшный зуб. fear 0..1 — испуг, sleep 0..1 — спит, cap 0..1 — колпак."""
    img = Image.new("RGBA", (CW * SS, CH * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s = SS
    cx, top = CW / 2, 170
    bw, bh = 420, 300                     # коронка

    img.alpha_composite(tooth_body(cx, top, bw, bh))
    # блик
    d.rounded_rectangle(((cx - 170) * s, (top + 40) * s, (cx - 135) * s, (top + 170) * s), 18 * s,
                        fill=(232, 236, 255, 255))

    ey = top + 140
    # щёчки
    blush = int(90 + 80 * sleep)
    for sx in (-1, 1):
        d.ellipse(((cx + sx * 140 - 42) * s, (ey + 40) * s, (cx + sx * 140 + 42) * s, (ey + 80) * s),
                  fill=(255, 150, 170, blush))
    # глаза
    for sx in (-1, 1):
        ex = cx + sx * 85
        if sleep < 0.5:
            r = 34 + 10 * fear
            d.ellipse(((ex - r) * s, (ey - r) * s, (ex + r) * s, (ey + r) * s), fill=NAVY + (255,))
            pr = 12 + 2 * fear
            d.ellipse(((ex + 6 - pr) * s, (ey - 12 - pr) * s, (ex + 6 + pr) * s, (ey - 12 + pr) * s), fill=WHITE + (255,))
            if fear > 0.3:                # бровки домиком
                d.line([((ex - sx * 40) * s, (ey - 70) * s), ((ex + sx * 18) * s, (ey - 88) * s)],
                       fill=NAVY + (255,), width=10 * s, joint="curve")
            # веко закрывается
            if sleep > 0:
                k = sleep / 0.5
                d.rectangle(((ex - r - 2) * s, (ey - r - 2) * s, (ex + r + 2) * s, (ey - r + 2 * r * k) * s),
                            fill=(255, 255, 255, 255))
        else:                             # закрытые глаза-дуги
            d.arc(((ex - 36) * s, (ey - 30) * s, (ex + 36) * s, (ey + 26) * s), 20, 160, fill=NAVY + (255,),
                  width=11 * s)
    # рот
    my = ey + 92
    if sleep >= 0.5:
        d.arc(((cx - 30) * s, (my - 26) * s, (cx + 30) * s, (my + 14) * s), 20, 160, fill=NAVY + (255,), width=10 * s)
    elif fear > 0.3:
        # волнистый испуганный рот
        pts = [((cx - 50 + i * 10) * s, (my + 6 * math.sin(i * 1.6 + t * 20)) * s) for i in range(11)]
        d.line(pts, fill=NAVY + (255,), width=10 * s, joint="curve")
    else:
        d.arc(((cx - 40) * s, (my - 30) * s, (cx + 40) * s, (my + 20) * s), 20, 160, fill=NAVY + (255,), width=10 * s)
    # капля пота
    if fear > 0.3 and sleep < 0.3:
        dx, dy = cx + 200, top + 40 + 10 * math.sin(t * 6)
        d.polygon([((dx) * s, (dy - 40) * s), ((dx - 22) * s, (dy + 4) * s), ((dx + 22) * s, (dy + 4) * s)],
                  fill=(120, 200, 255, 255))
        d.ellipse(((dx - 22) * s, (dy - 16) * s, (dx + 22) * s, (dy + 26) * s), fill=(120, 200, 255, 255))
    # ночной колпак
    if cap > 0:
        k = ease_back(cap)
        cy0 = top + 30 - (1 - k) * 260
        tipx, tipy = cx + 230, cy0 - 140 + 20 * math.sin(t * 2)
        d.polygon([((cx - 190) * s, (cy0 + 10) * s), ((cx + 170) * s, (cy0 + 10) * s), (tipx * s, tipy * s)],
                  fill=VIOLET + (255,))
        for i in range(4):                # звёздочки на колпаке
            u = (i + 0.6) / 5
            px = (cx - 120) * (1 - u) + tipx * u + 20
            py = (cy0 - 10) * (1 - u) + tipy * u + 10
            star(d, px * s, py * s, 13 * s, YELLOW + (255,))
        d.rounded_rectangle(((cx - 210) * s, (cy0 - 10) * s, (cx + 200) * s, (cy0 + 40) * s), 25 * s,
                            fill=WHITE + (255,), outline=(196, 186, 238, 255), width=5 * s)
        d.ellipse(((tipx - 30) * s, (tipy - 30) * s, (tipx + 30) * s, (tipy + 30) * s), fill=WHITE + (255,),
                  outline=(196, 186, 238, 255), width=5 * s)
    return img.resize((CW, CH), Image.LANCZOS)


def cloud_img(w=820, h=220, col=(255, 255, 255, 255)):
    img = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for (x, y, r) in [(0.18, 0.62, 0.34), (0.38, 0.42, 0.42), (0.62, 0.45, 0.40), (0.82, 0.62, 0.32)]:
        d.ellipse(((x * w - r * h) * SS, (y * h - r * h) * SS, (x * w + r * h) * SS, (y * h + r * h) * SS), fill=col)
    d.rounded_rectangle((0.1 * w * SS, 0.5 * h * SS, 0.9 * w * SS, 0.95 * h * SS), int(0.22 * h * SS), fill=col)
    return img.resize((w, h), Image.LANCZOS)


CLOUD = cloud_img()


def zzz(canvas, x, y, t, a):
    for i in range(3):
        ph = ((t * 0.7) + i / 3) % 1
        size = int(46 + 30 * i)
        al = a * math.sin(math.pi * ph)
        paste(canvas, text_img("Z", size, VIOLET_D, "Black"), x + 60 * ph + i * 40, y - 200 * ph - i * 30, al,
              angle=-12)


_moon = {}


def zzz_static(canvas, x, y, k=1.0):
    for i, sz in enumerate((40, 56, 74)):
        paste(canvas, text_img("Z", int(sz * k), VIOLET_D, "Black"), x + i * 46 * k, y - i * 62 * k,
              0.55 + 0.2 * i, angle=-12)


def moon(canvas, x, y, a=1.0, r=90):
    if r not in _moon:
        k = 4
        size = r * 2 * k
        pad = r * k
        m = Image.new("L", (size + 2 * pad, size + 2 * pad), 0)
        d = ImageDraw.Draw(m)
        d.ellipse((pad, pad, pad + size, pad + size), fill=255)
        d.ellipse((pad + size * 0.35, pad - size * 0.15, pad + size * 1.3, pad + size * 0.75), fill=0)
        glow = m.filter(ImageFilter.GaussianBlur(r * k * 0.25)).point(lambda v: int(v * 0.55))
        img = Image.new("RGBA", m.size, YELLOW + (0,))
        img.putalpha(glow)
        body = Image.new("RGBA", m.size, YELLOW + (0,))
        body.putalpha(m)
        img.alpha_composite(body)
        _moon[r] = img.resize((m.width // k, m.height // k), Image.LANCZOS)
    paste(canvas, _moon[r], x, y, a)


# ------------------------------ photo ------------------------------
_photo = {}


def photo():
    if "img" not in _photo:
        path = os.path.join(ROOT, HOOK_PHOTO) if HOOK_PHOTO else ""
        _photo["img"] = Image.open(path).convert("RGB") if path and os.path.exists(path) else None
    return _photo["img"]


def cover(img, w, h, zoom=1.0, focus=None):
    """Заполнить w×h с обрезкой вокруг точки focus (по умолчанию — лицо)."""
    fx, fy = focus or PHOTO_FOCUS
    sc = max(w / img.width, h / img.height) * zoom
    nw, nh = img.width * sc, img.height * sc
    left = clamp(fx * nw - w / 2, 0, nw - w)
    top = clamp(fy * nh - h / 2, 0, nh - h)
    box = (left / sc, top / sc, (left + w) / sc, (top + h) / sc)
    return img.resize((w, h), Image.LANCZOS, box=box).convert("RGBA")


def fade_overlay(w, h, col, y0, y1, a0, a1):
    """Вертикальный градиент цвета col: альфа a0 на y0 → a1 на y1."""
    g = np.clip((np.arange(h) - y0) / max(1, y1 - y0), 0, 1)
    alpha = (a0 + (a1 - a0) * g)[:, None].repeat(w, axis=1)
    img = Image.new("RGBA", (w, h), col + (0,))
    img.putalpha(Image.fromarray(alpha.astype(np.uint8)))
    return img


_hook_ov = {}


def draw_hook_photo(canvas, t):
    """0–3 с: реальное фото с медленным наездом, сверху светлая плашка под текст."""
    a = 1 - ease_in_out(prog(t, 2.75, 0.45))
    if a <= 0 or photo() is None:
        return
    layer = cover(photo(), W, H, zoom=1.14 + 0.08 * ease_in_out(prog(t, 0, 3.2)), focus=(PHOTO_FOCUS[0], 0.2))
    if "ov" not in _hook_ov:
        ov = fade_overlay(W, H, DAY_BOT, 380, 820, 245, 0)
        ov.alpha_composite(fade_overlay(W, H, DAY_BOT, 1660, 1920, 0, 220))
        _hook_ov["ov"] = ov
    layer.alpha_composite(_hook_ov["ov"])
    paste(canvas, layer, 0, 0, a, center=False)


# ------------------------------ scenes -----------------------------
T2, T3, T4 = 3.0, 7.0, 11.0
HERO_Y = 1120


def title_lines(canvas, lines, t, t_in, t_out, y0, size, accent=VIOLET_D, step=0.12, accent_idx=1):
    for i, line in enumerate(lines):
        sz = fit_size(line, size, W - 120)
        col = accent if i == accent_idx else NAVY
        a, dy = in_out(t, t_in + i * step, t_out)
        paste(canvas, text_img(line, sz, col, "ExtraBold"), W / 2, y0 + i * (size * 1.18) + dy, a)


def scene_hero(canvas, t):
    a, dy = in_out(t, 3.1 if photo() is not None else 0.25, T3 - 0.35, 0.5, 0.35)
    if a <= 0:
        return
    fear = 1 - ease_in_out(prog(t, 3.2, 0.6))
    sleep = ease_in_out(prog(t, 3.6, 0.9))
    cap = prog(t, 4.0, 0.7)
    night = ease_in_out(prog(t, 3.0, 1.0))
    shake = 7 * math.sin(t * 45) * fear * (1 if t < T2 else 0)
    breathe = 1 + 0.025 * math.sin(t * 2.4) * sleep
    # облако-подушка
    if night > 0:
        paste(canvas, CLOUD, W / 2, HERO_Y + 300 + dy, a * night)
    paste(canvas, tooth_char(fear, sleep, cap, t), W / 2 + shake, HERO_Y + dy, a, scale=breathe)
    if sleep > 0.6:
        zzz(canvas, W / 2 + 230, HERO_Y - 170 + dy, t, a * prog(t, 4.3, 0.4))
    moon(canvas, 170, 820 + dy, a * night)
    # «молнии тревоги»
    if t < T2 + 0.2 and photo() is None:
        aa = a * (1 - prog(t, T2 - 0.2, 0.3))
        for (x, y, ang) in [(190, 880, 20), (890, 920, -20), (160, 1300, -10)]:
            im = text_img("!", 120, CORAL, "Black")
            paste(canvas, im, x, y + 8 * math.sin(t * 10 + x), aa * (0.6 + 0.4 * abs(math.sin(t * 6 + x))),
                  angle=ang)


def scene1(canvas, t, tx):
    y0 = 270 if photo() is not None else 330
    title_lines(canvas, tx["hook"], t, 0.1, T2 - 0.3, y0, 96, accent=CORAL)
    a, dy = in_out(t, 0.7, T2 - 0.3)
    paste(canvas, text_img(tx["hook_sub"], 44, NAVY, "Medium"), W / 2, y0 + 245 + dy, a)


def scene2(canvas, t, tx):
    title_lines(canvas, tx["headline"], t, T2 + 0.2, T3 - 0.35, 330, 96)
    a, dy = in_out(t, T2 + 0.8, T3 - 0.35)
    sz = fit_size(tx["headline_sub"], 44, W - 140, "Medium")
    paste(canvas, text_img(tx["headline_sub"], sz, NAVY, "Medium"), W / 2, 580 + dy, a)


def check_icon(size=96, col=VIOLET):
    circ = round_box(size, size, size // 2, col + (255,), shadow=False).copy()
    chk = Image.new("RGBA", (size * 2, size * 2), (0, 0, 0, 0))
    ImageDraw.Draw(chk).line([(size * .52, size * 1.04), (size * .85, size * 1.37), (size * 1.5, size * .69)],
                             fill=WHITE, width=int(size / 6), joint="curve")
    circ.alpha_composite(chk.resize((size, size), Image.LANCZOS))
    return circ


def benefit_cards(canvas, t, tx, y, t_start, t_out, card_w=940, size=44, min_h=150, gap=34):
    for i, b in enumerate(tx["benefits"]):
        st = t_start + i * 0.35
        p = ease_out(prog(t, st, 0.5))
        al = p * (1 - ease_in_out(prog(t, t_out, 0.3)))
        lines = wrap(b, size, card_w - 230, "SemiBold")
        lh = size * 1.3
        ch = int(max(min_h, 50 + len(lines) * lh))
        cx = W / 2 + (1 - p) * 500
        paste(canvas, round_box(card_w, ch, 40, (255, 255, 255, 255)), cx, y + ch / 2, al)
        paste(canvas, check_icon(84, VIOLET if i % 2 == 0 else PINK), cx - card_w / 2 + 90, y + ch / 2, al)
        ty = y + ch / 2 - len(lines) * lh / 2 - 6
        for j, ln in enumerate(lines):
            paste(canvas, text_img(ln, size, NAVY, "SemiBold"), cx - card_w / 2 + 160, ty + j * lh, al, center=False)
        y += ch + gap
    return y


def scene3(canvas, t, tx):
    a, dy = in_out(t, T3, T4 - 0.3)
    paste(canvas, text_img(tx["benefits_title"], fit_size(tx["benefits_title"], 92, W - 120), NAVY, "ExtraBold"),
          W / 2, 400 + dy, a)
    benefit_cards(canvas, t, tx, 560, T3 + 0.3, T4 - 0.3)


def cta_block(canvas, t, tx, y, t0, show_arrow=True, show_note=True):
    p = ease_back(prog(t, t0, 0.6))
    if p > 0:
        pulse = 1 + 0.04 * math.sin((t - t0) * 2 * math.pi * 1.6) * prog(t, t0 + 0.6, 0.3)
        paste(canvas, round_box(780, 170, 85, VIOLET + (255,)), W / 2, y, clamp(p), p * pulse)
        bsz = fit_size(tx["button"], 64, 640)
        paste(canvas, text_img(tx["button"], bsz, WHITE, "ExtraBold"), W / 2, y - 6, clamp(p), p * pulse)
    a, dy = in_out(t, t0 + 0.4, 99)
    y += 150
    if PRICE and show_note:
        txt = f'{tx["price_label"]} {PRICE}' if tx["price_label"] == "от" else f'{PRICE} {tx["price_label"]}'
        paste(canvas, round_box(560, 110, 55, YELLOW + (255,), shadow=False), W / 2, y + dy, a)
        paste(canvas, text_img(txt, 56, NAVY, "ExtraBold"), W / 2, y - 4 + dy, a)
        y += 130
    if show_note:
        nsz = fit_size(tx["note"], 40, W - 140, "Medium")
        paste(canvas, text_img(tx["note"], nsz, NAVY, "Medium"), W / 2, y + dy, a)
        y += 80
    for line, sz, wt in ((CLINIC_NAME, 56, "ExtraBold"), (tx.get("address", ""), 40, "Medium"),
                         (CLINIC_PHONE, 48, "Bold")) if show_note else ():
        if line:
            sz = fit_size(line, sz, W - 140, wt)
            paste(canvas, text_img(line, sz, VIOLET_D if wt != "Medium" else NAVY, wt), W / 2, y + dy, a)
            y += sz + 26
    if show_arrow:
        a2 = ease_out(prog(t, t0 + 0.8, 0.5))
        if a2 > 0:
            bounce = 18 * math.sin((t - t0) * 2 * math.pi * 1.2)
            arr = Image.new("RGBA", (240, 240), (0, 0, 0, 0))
            ImageDraw.Draw(arr).line([(40, 80), (120, 160), (200, 80)], fill=VIOLET + (255,), width=26, joint="curve")
            paste(canvas, arr.resize((110, 110), Image.LANCZOS), W / 2, y + 40 + bounce, a2)
    return y


def scene4(canvas, t, tx):
    title_lines(canvas, tx["cta"], t, T4, 99, 330, 100)
    # маленький спящий зуб
    a, dy = in_out(t, T4 + 0.2, 99)
    paste(canvas, CLOUD, W / 2, 990 + dy, a, scale=0.55)
    paste(canvas, tooth_char(0, 1, 1, t), W / 2, 850 + dy, a, scale=0.42 * (1 + 0.02 * math.sin(t * 2.4)))
    zzz(canvas, W / 2 + 150, 760 + dy, t, a)
    cta_block(canvas, t, tx, 1200, T4 + 0.5)


def disclaimer(canvas, tx, a=1.0, y=H - 70, size=30, cx=W / 2, col=NAVY + (170,)):
    if not SHOW_DISC:
        return
    lines = wrap(tx["disclaimer"], size, W - 120, "Medium")
    for i, ln in enumerate(lines[::-1]):
        paste(canvas, text_img(ln, size, col, "Medium"), cx, y - i * size * 1.33, a)


def render_frame(t, lang):
    tx = TEXTS[lang]
    c = Image.new("RGBA", (W, H))
    draw_bg(c, t, ease_in_out(prog(t, 3.0, 1.0)))
    draw_hook_photo(c, t)
    if t < T2:
        scene1(c, t, tx)
    if T2 - 0.1 <= t < T3:
        scene2(c, t, tx)
    if t < T3:
        scene_hero(c, t)
    if T3 - 0.05 <= t < T4:
        scene3(c, t, tx)
    if t >= T4 - 0.05:
        scene4(c, t, tx)
    disclaimer(c, tx)   # дисклеймер мед. рекламы — на всё время ролика
    return c.convert("RGB")


# ------------------------------ макеты -----------------------------
def maket_story(lang):
    tx = TEXTS[lang]
    c = Image.new("RGBA", (W, H))
    draw_bg(c, 1.2, 1.0)
    badge = tx["post_badge"]
    paste(c, round_box(int(font(38, "ExtraBold").getlength(badge)) + 80, 80, 40, YELLOW + (255,), shadow=False),
          W / 2, 150)
    paste(c, text_img(badge, 38, NAVY, "ExtraBold"), W / 2, 146)
    for i, line in enumerate(tx["post_title"]):
        sz = fit_size(line, 100, W - 100)
        paste(c, text_img(line, sz, VIOLET_D if i else NAVY, "ExtraBold"), W / 2, 280 + i * 118)
    sub = tx["headline_sub"]
    paste(c, text_img(sub, fit_size(sub, 42, W - 140, "Medium"), NAVY, "Medium"), W / 2, 500)
    moon(c, 190, 720)
    paste(c, CLOUD, W / 2, 950, scale=0.66)
    paste(c, tooth_char(0, 1, 1, 1.2), W / 2, 790, scale=0.48)
    zzz_static(c, W / 2 + 150, 700)
    if PRICE:
        txt = f'{tx["price_label"]} {PRICE}' if tx["price_label"] == "от" else f'{PRICE} {tx["price_label"]}'
        paste(c, round_box(400, 90, 45, YELLOW + (255,)), 860, 940, angle=8)
        paste(c, text_img(txt, 44, NAVY, "ExtraBold"), 860, 936, angle=8)
    benefit_cards(c, 99, tx, 1005, 0, 999, card_w=960, size=36, min_h=100, gap=16)
    cta_block(c, 99, tx, 1660, 0, show_arrow=False, show_note=False)
    y = 1785
    for line, sz, wt, col in ((CLINIC_NAME, 44, "ExtraBold", VIOLET_D), (tx["address"], 34, "Medium", NAVY),
                              (CLINIC_PHONE, 38, "Bold", VIOLET_D)):
        if line:
            sz = fit_size(line, sz, W - 140, wt)
            paste(c, text_img(line, sz, col, wt), W / 2, y)
            y += sz + 12
    disclaimer(c, tx, y=H - 28, size=24)
    return c.convert("RGB")


def maket_post(lang):
    PW, PH = 1080, 1350
    tx = TEXTS[lang]
    c = Image.new("RGBA", (PW, PH))
    c.alpha_composite(grad(NIGHT_TOP, NIGHT_BOT, PW, PH))
    sd = ImageDraw.Draw(c)
    for x, y, r, _ in STARS[:7]:
        star(sd, x, y * 0.7, r, (255, 255, 255, 200))
    badge = tx["post_badge"]
    bw = int(font(34, "ExtraBold").getlength(badge)) + 70
    paste(c, round_box(bw, 70, 35, YELLOW + (255,), shadow=False), 70 + bw / 2, 110)
    paste(c, text_img(badge, 34, NAVY, "ExtraBold"), 70 + bw / 2, 106)
    sz = min(fit_size(line, 92, 620) for line in tx["post_title"])
    for i, line in enumerate(tx["post_title"]):
        paste(c, text_img(line, sz, VIOLET_D if i else NAVY, "ExtraBold"), 70, 170 + i * 108, center=False)
    moon(c, 930, 180, r=80)
    # герой справа снизу
    paste(c, CLOUD, 760, 1090, scale=0.62)
    paste(c, tooth_char(0, 1, 1, 1.2), 760, 930, scale=0.56)
    zzz_static(c, 880, 800)
    # преимущества слева
    y = 440
    for i, b in enumerate(tx["benefits"][:3]):
        lines = wrap(b, 36, 380, "SemiBold")
        paste(c, check_icon(64, VIOLET if i % 2 == 0 else PINK), 102, y + 32)
        for j, ln in enumerate(lines):
            paste(c, text_img(ln, 36, NAVY, "SemiBold"), 150, y + j * 46, center=False)
        y += max(110, len(lines) * 46 + 50)
    # кнопка
    paste(c, round_box(440, 110, 55, VIOLET + (255,)), 70 + 220, 1110)
    paste(c, text_img(tx["button"], fit_size(tx["button"], 46, 380), WHITE, "ExtraBold"), 70 + 220, 1106)
    yy = 1185
    price = [(f'{tx["price_label"]} {PRICE}' if tx["price_label"] == "от" else f'{PRICE} {tx["price_label"]}',
              36, "ExtraBold", VIOLET_D)] if PRICE else []
    for line, sz, wt, col in price + [(CLINIC_NAME, 38, "ExtraBold", VIOLET_D), (tx["address"], 30, "Medium", NAVY),
                                       (CLINIC_PHONE, 32, "Bold", VIOLET_D)]:
        if line:
            paste(c, text_img(line, sz, col, wt), 66, yy, center=False)
            yy += sz + 10
    disclaimer(c, tx, y=PH - 22, size=24)
    return c.convert("RGB")


# ------------------------------ music ------------------------------
def make_music(path, sr=44100, whooshes=None):
    """Спокойная «колыбельная»: тревожные такты в начале, затем мягкая мелодия."""
    n = int(DUR * sr)
    tt = np.arange(n) / sr
    out = np.zeros(n)
    beat = 60 / 96

    def note(t0, f, dur, amp, decay=3.0):
        a0, a1 = int(t0 * sr), min(n, int((t0 + dur) * sr))
        if a0 >= n:
            return
        s = tt[a0:a1] - tt[a0]
        env = np.minimum(1, s / 0.01) * np.exp(-s * decay)
        out[a0:a1] += amp * env * (np.sin(2 * np.pi * f * s) + 0.25 * np.sin(4 * np.pi * f * s))

    # 0–3 с: тревожная пульсация (минор)
    for b in range(int(T2 / (beat / 2))):
        note(b * beat / 2, [220.0, 233.08][b % 2], 0.25, 0.10, 10)
    # 3–15 с: колыбельная, музыкальная шкатулка (C – Am – F – G)
    chords = [[261.63, 329.63, 392.0], [220.0, 261.63, 329.63], [174.61, 220.0, 261.63], [196.0, 246.94, 293.66]]
    mel = [784, 659, 698, 659, 587, 523, 587, 659, 523, 440, 523, 587, 659, 587, 523, 494]
    bar = beat * 4
    k = 0
    t0 = T2
    while t0 < DUR:
        ch = chords[k % 4]
        for f in ch:
            note(t0, f / 2, bar, 0.05, 0.6)
        for e in range(4):
            note(t0 + e * beat, mel[(k * 4 + e) % len(mel)], beat * 1.5, 0.12, 2.5)
            note(t0 + e * beat + beat / 2, ch[e % 3] * 2, beat, 0.04, 4)
        t0 += bar
        k += 1
    # «вжух» на сменах сцен
    for ts in (whooshes or (T2, T3, T4)):
        a0, a1 = int((ts - 0.3) * sr), int((ts + 0.1) * sr)
        s = np.linspace(0, 1, a1 - a0)
        noise = np.convolve(np.random.randn(a1 - a0), np.ones(30) / 30, "same")
        out[a0:a1] += 0.2 * noise * np.sin(np.pi * s) ** 2
    fade = int(1.0 * sr)
    out[-fade:] *= np.linspace(1, 0, fade)
    out /= np.max(np.abs(out)) + 1e-9
    pcm = (out * 0.7 * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


# ------------------------------ render -----------------------------
# --------------------- видео целиком на фото ----------------------
_pv = {}


def photo_layers():
    if not _pv:
        _pv["blur"] = cover(photo(), W, H, zoom=1.2, focus=(PHOTO_FOCUS[0], 0.3)).filter(ImageFilter.GaussianBlur(28))
        _pv["day"] = fade_overlay(W, H, DAY_BOT, 380, 820, 245, 0)
        night = fade_overlay(W, H, (58, 38, 150), 300, 780, 235, 0)
        night.alpha_composite(fade_overlay(W, H, (58, 38, 150), 1250, 1650, 0, 235))
        _pv["night"] = night
        _pv["lav"] = Image.new("RGBA", (W, H), NIGHT_TOP + (205,))
        _pv["bottom"] = fade_overlay(W, H, DAY_BOT, 1660, 1920, 0, 220)
    return _pv


def photo_scene2(canvas, t, tx):
    """3–7 с: фото остаётся, сверху и снизу фиолетовая «ночь», белый заголовок, спящий зуб."""
    for i, line in enumerate(tx["headline"]):
        sz = fit_size(line, 100, W - 110)
        a, dy = in_out(t, T2 + 0.2 + i * 0.12, T3 - 0.35)
        paste(canvas, text_img(line, sz, YELLOW if i else WHITE, "ExtraBold"), W / 2, 280 + i * 118 + dy, a)
    a, dy = in_out(t, T2 + 0.8, T3 - 0.35)
    sub = tx["headline_sub"]
    paste(canvas, text_img(sub, fit_size(sub, 42, W - 140, "Medium"), WHITE, "Medium"), W / 2, 500 + dy, a)
    # карточка снизу со спящим зубом
    p = ease_back(prog(t, T2 + 0.5, 0.6)) * (1 - ease_in_out(prog(t, T3 - 0.35, 0.3)))
    if p > 0:
        sleep = ease_in_out(prog(t, T2 + 0.9, 0.8))
        paste(canvas, CLOUD, W / 2, 1720, clamp(p), scale=0.6 * p)
        paste(canvas, tooth_char(1 - sleep, sleep, prog(t, T2 + 1.3, 0.6), t), W / 2, 1580, clamp(p),
              scale=0.44 * p * (1 + 0.02 * math.sin(t * 2.4)))
        if sleep > 0.6:
            zzz(canvas, W / 2 + 140, 1470, t, clamp(p))


def render_frame_photo(t, lang):
    tx = TEXTS[lang]
    L = photo_layers()
    c = cover(photo(), W, H, zoom=1.14 + 0.08 * ease_in_out(prog(t, 0, T3)), focus=(PHOTO_FOCUS[0], 0.2))
    c.alpha_composite(L["bottom"])
    if t < T2 + 0.3:   # светлая плашка под крючок
        paste(c, L["day"], 0, 0, 1 - ease_in_out(prog(t, T2 - 0.2, 0.5)), center=False)
    if T2 - 0.3 < t < T3 + 0.4:
        paste(c, L["night"], 0, 0, ease_in_out(prog(t, T2 - 0.3, 0.6)) * (1 - prog(t, T3 - 0.2, 0.5)),
              center=False)
    k = ease_in_out(prog(t, T3 - 0.3, 0.6))   # размытое фото + лавандовая вуаль под карточки и CTA
    if k > 0:
        paste(c, L["blur"], 0, 0, k, center=False)
        paste(c, L["lav"], 0, 0, k, center=False)
    if t < T2:
        scene1(c, t, tx)
    if T2 - 0.1 <= t < T3:
        photo_scene2(c, t, tx)
    if T3 - 0.05 <= t < T4:
        scene3(c, t, tx)
    if t >= T4 - 0.05:
        scene4(c, t, tx)
    disclaimer(c, tx, col=(NAVY + (170,)) if not (T2 < t < T3) else (255, 255, 255, 220))
    return c.convert("RGB")


# ------------------ видео: фото + реальное лечение ------------------
class ClinicReader:
    """Последовательно читает кадры видео клиники 1080x1920 @30fps (с учётом поворота)."""

    def __init__(self, path, start, grade="eq=saturation=1.08:contrast=1.04"):
        self.proc = subprocess.Popen(
            ["ffmpeg", "-loglevel", "error", "-ss", str(start), "-i", path, "-vf",
             f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},{grade}",
             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        self.last = None

    def next(self):
        buf = self.proc.stdout.read(W * H * 3)
        if len(buf) == W * H * 3:
            self.last = Image.frombuffer("RGB", (W, H), buf).convert("RGBA")
        return self.last

    def close(self):
        self.proc.stdout.close()
        self.proc.wait()


def clinic_len():
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                          os.path.join(ROOT, CLINIC_VIDEO)], capture_output=True, text=True).stdout
    return float(out) - CLINIC_VIDEO_IN - 0.15


_cl = {}


def clinic_layers():
    if not _cl:
        dark = (24, 16, 60)
        top = fade_overlay(W, H, dark, 150, 760, 215, 0)
        top.alpha_composite(fade_overlay(W, H, dark, 1250, 1920, 0, 225))
        _cl["shade"] = top
    return _cl


def caption_card(c, text, y, a, dx=0, icon_col=VIOLET):
    lines = wrap(text, 46, 760, "Bold")
    lh = 58
    ch = max(130, 50 + len(lines) * lh)
    cx = W / 2 + dx
    paste(c, round_box(940, ch, 44, (255, 255, 255, 250)), cx, y, a)
    paste(c, check_icon(82, icon_col), cx - 470 + 85, y, a)
    ty = y - len(lines) * lh / 2 - 6
    for j, ln in enumerate(lines):
        paste(c, text_img(ln, 46, NAVY, "Bold"), cx - 470 + 150, ty + j * lh, a, center=False)


def render_clinic(lang):
    tx = TEXTS[lang]
    seg = clinic_len()
    t_end = T2 + seg                # конец видео клиники
    cta_len = 4.0
    dur = t_end + cta_len
    out = os.path.join(OUT_DIR, f"sevoran_clinic_{lang}.mp4")
    audio = os.path.join(OUT_DIR, "sevoran_music.wav")
    global DUR
    saved = DUR
    DUR = dur
    try:
        np.random.seed(7)
        make_music(audio)
    finally:
        DUR = saved
    src = os.path.join(ROOT, CLINIC_VIDEO)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", audio]
    if CLINIC_VIDEO_GAIN > 0:
        d = int(T2 * 1000)
        cmd += ["-ss", str(CLINIC_VIDEO_IN), "-t", f"{seg:.2f}", "-i", src, "-filter_complex",
                f"[2:a]aformat=channel_layouts=mono,volume={CLINIC_VIDEO_GAIN},afade=t=in:d=0.3,"
                f"afade=t=out:st={seg - 0.5:.2f}:d=0.5,adelay={d}|{d}[cl];"
                f"[1:a][cl]amix=inputs=2:duration=first:normalize=0[a]", "-map", "0:v", "-map", "[a]"]
    else:
        cmd += ["-map", "0:v", "-map", "1:a"]
    cmd += ["-c:a", "aac", "-b:a", "160k", "-c:v", "libx264", "-preset", "slow", "-crf", "18",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-t", f"{dur:.2f}", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    reader = ClinicReader(src, CLINIC_VIDEO_IN)
    L, P = clinic_layers(), photo_layers()
    benefits = tx["benefits"]
    b_start = T2 + 2.8
    b_len = (t_end - 0.3 - b_start) / len(benefits)
    last_blur = None
    total = int(dur * FPS)
    for i in range(total):
        t = i / FPS
        if t < T2:                                         # 0–3 с: фото-крючок
            c = cover(photo(), W, H, zoom=1.14 + 0.08 * ease_in_out(prog(t, 0, T2)), focus=(PHOTO_FOCUS[0], 0.2))
            c.alpha_composite(P["bottom"])
            c.alpha_composite(P["day"])
            scene1(c, t, tx)
            fl = prog(t, T2 - 0.15, 0.15)                  # вспышка-переход
            if fl > 0:
                c.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(255 * fl))))
            disclaimer(c, tx)
        elif t < t_end:                                    # реальное лечение
            fr = reader.next()
            c = fr.copy()
            c.alpha_composite(L["shade"])
            fl = 1 - prog(t, T2, 0.25)
            if fl > 0:
                c.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(255 * fl))))
            # метка «реальное лечение»
            a, dy = in_out(t, T2 + 0.2, t_end - 0.2)
            tag = tx["real_tag"]
            tw = int(font(32, "Bold").getlength(tag)) + 90
            paste(c, round_box(tw, 64, 32, CORAL + (255,), shadow=False), W / 2, 250 + dy, a)
            paste(c, text_img(tag, 32, WHITE, "Bold"), W / 2 + 14, 246 + dy, a)
            blink = 0.55 + 0.45 * math.sin(t * 7)
            paste(c, round_box(18, 18, 9, WHITE + (255,), shadow=False), W / 2 - tw / 2 + 38, 250 + dy, a * blink)
            # заголовок
            for k, line in enumerate(tx["headline"]):
                sz = fit_size(line, 96, W - 110)
                a2, dy2 = in_out(t, T2 + 0.35 + k * 0.12, t_end - 0.25)
                paste(c, text_img(line, sz, YELLOW if k else WHITE, "ExtraBold"), W / 2, 380 + k * 112 + dy2, a2)
            a3, dy3 = in_out(t, T2 + 0.9, b_start)
            sub = tx["headline_sub"]
            paste(c, text_img(sub, fit_size(sub, 42, W - 140, "Medium"), WHITE, "Medium"), W / 2, 590 + dy3, a3)
            # преимущества по очереди внизу
            for k, b in enumerate(benefits):
                st = b_start + k * b_len
                p_in = ease_out(prog(t, st, 0.35))
                p_out = ease_in_out(prog(t, st + b_len - 0.25, 0.25)) if k < len(benefits) - 1 else \
                    ease_in_out(prog(t, t_end - 0.25, 0.25))
                al = p_in * (1 - p_out)
                if al > 0:
                    caption_card(c, b, 1560, al, dx=(1 - p_in) * 300 - p_out * 300,
                                 icon_col=VIOLET if k % 2 == 0 else PINK)
            disclaimer(c, tx, col=(255, 255, 255, 220))
            last_blur = None
        else:                                              # CTA
            if last_blur is None:
                base = (reader.last or Image.new("RGBA", (W, H))).filter(ImageFilter.GaussianBlur(26))
                base.alpha_composite(Image.new("RGBA", (W, H), NIGHT_TOP + (215,)))
                last_blur = base
            c = last_blur.copy()
            fl = 1 - prog(t, t_end, 0.25)
            if fl > 0:
                c.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(255 * fl))))
            scene4(c, t - t_end + T4, tx)
            disclaimer(c, tx)
        proc.stdin.write(c.convert("RGB").tobytes())
        if i % 90 == 0:
            print(f"[clinic {lang}] кадр {i}/{total}")
    reader.close()
    proc.stdin.close()
    proc.wait()
    os.remove(audio)
    print("Готово:", out, f"({dur:.1f} c)")


# ============ «MIX»: мульт-анимация + реальное видео в середине ============
MIX = {
    "kz": {
        "hook": [["Тіс", "емдеу", "—"], ["балаға", "стресс", "пе?"]],
        "hook_hl": {"стресс"},
        "pill": "Шешімі бар!",
        "sol": [["Севоран", "газымен"], ["ұйқыда", "емдейміз"]],
        "sol_hl": {"ұйқыда"},
        "caps": [(["Бала", "тыныш", "ұйықтайды"], {"тыныш"}),
                 (["Анестезиолог", "үнемі", "қасында"], {"Анестезиолог"}),
                 (["Барлық", "тіс", "—", "бір", "келуде"], {"бір", "келуде"})],
        "steps_title": [["Қалай", "өтеді?"]],
        "steps": ["Маска арқылы тәтті ұйықтайды", "Дәрігер емдейді, анестезиолог бақылайды",
                  "Оянады да, үйге қайтады"],
        "cta": [["Балаңыз"], ["күлімдеп", "жүрсін!"]],
        "cta_hl": {"күлімдеп"},
    },
    "ru": {
        "hook": [["Лечение", "зубов", "—"], ["стресс", "для", "ребёнка?"]],
        "hook_hl": {"стресс"},
        "pill": "Есть решение!",
        "sol": [["Лечим", "во", "сне"], ["под", "Севораном"]],
        "sol_hl": {"во", "сне"},
        "caps": [(["Малыш", "спокойно", "спит"], {"спокойно"}),
                 (["Анестезиолог", "всегда", "рядом"], {"Анестезиолог"}),
                 (["Все", "зубы", "—", "за", "один", "визит"], {"один", "визит"})],
        "steps_title": [["Как", "это", "проходит?"]],
        "steps": ["Засыпает через маску", "Врач лечит, анестезиолог следит", "Просыпается и едет домой"],
        "cta": [["Сохраним", "улыбку"], ["вашего", "малыша!"]],
        "cta_hl": {"улыбку"},
    },
}


def kinetic(c, lines, t, t0, y0, size, col, hl_col, hl=(), step=0.09, t_out=None, marker=None, stroke=0,
            weight="ExtraBold", max_w=W - 100):
    """Кинетическая типографика: слова выпрыгивают по одному, ключевые — цветом и маркером."""
    idx = 0
    split = []
    for words in lines:   # длинную строку делим на две, чтобы не мельчить шрифт
        if len(words) > 1 and fit_size(" ".join(words), size, max_w, weight) < size * 0.85:
            k = min(range(1, len(words)), key=lambda j: abs(len(" ".join(words[:j])) - len(" ".join(words[j:]))))
            split += [words[:k], words[k:]]
        else:
            split.append(words)
    for li, words in enumerate(split):
        sz = fit_size(" ".join(words), size, max_w, weight)
        f = font(sz, weight)
        space = f.getlength(" ")
        widths = [f.getlength(w) for w in words]
        x = W / 2 - (sum(widths) + space * (len(words) - 1)) / 2
        y = y0 + li * size * 1.2
        for w, ww in zip(words, widths):
            st = t0 + idx * step
            p = prog(t, st, 0.38)
            a = clamp(p * 3)
            if t_out is not None:
                a *= 1 - ease_in_out(prog(t, t_out, 0.3))
            if a > 0:
                is_hl = w in hl
                if is_hl and marker:
                    mw = int((ww + 24) * ease_out(prog(t, st + 0.2, 0.35)))
                    if mw > 4:
                        mh = int(sz * 0.42)
                        bar = Image.new("RGBA", (mw, mh), (0, 0, 0, 0))
                        ImageDraw.Draw(bar).rounded_rectangle((0, 0, mw - 1, mh - 1), mh // 2, fill=marker)
                        paste(c, bar, x - 12, y + sz * 0.12, a, center=False)
                im = text_img(w, sz, hl_col if is_hl else col, weight, stroke)
                paste(c, im, x + ww / 2, y + (1 - ease_out(p)) * 40, a, scale=0.35 + 0.65 * ease_back(p))
            x += ww + space
            idx += 1


def iris(c, t, tc, col=VIOLET, d=0.3):
    """Переход «диафрагма»: круг закрывает кадр к tc, после tc — растворяется."""
    if tc - d < t < tc:
        r = int(1150 * ease_in_out(prog(t, tc - d, d)))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(lay).ellipse((W / 2 - r, H / 2 - r, W / 2 + r, H / 2 + r), fill=col + (255,))
        c.alpha_composite(lay)
    elif tc <= t < tc + d:
        c.alpha_composite(Image.new("RGBA", (W, H), col + (int(255 * (1 - ease_out(prog(t, tc, d)))),)))


def step_icon(kind, t, size=170):
    s = 2
    n = size * s
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((0, 0, n - 1, n - 1), fill=(238, 232, 255, 255))
    if kind == 0:      # маска + «облачка газа»
        d.rounded_rectangle((n * .26, n * .36, n * .74, n * .72), n * .16, fill=WHITE + (255,),
                            outline=VIOLET + (255,), width=6 * s)
        d.line([(n * .12, n * .48), (n * .26, n * .5)], fill=VIOLET + (255,), width=5 * s)
        d.line([(n * .74, n * .5), (n * .88, n * .48)], fill=VIOLET + (255,), width=5 * s)
        d.line([(n * .5, n * .72), (n * .5, n * .9)], fill=SKY + (255,), width=9 * s)
        for k in range(3):
            ph = (t * 0.9 + k / 3) % 1
            r = n * (0.03 + 0.03 * ph)
            cx, cy = n * (0.42 + 0.08 * k), n * (0.34 - 0.22 * ph)
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=SKY + (int(255 * (1 - ph)),))
    elif kind == 1:    # монитор с бегущей кардиограммой
        d.rounded_rectangle((n * .18, n * .26, n * .82, n * .70), n * .06, fill=NAVY + (255,))
        pts = []
        for k in range(41):
            u = k / 40
            ph = (u * 2 - t * 1.2) % 1
            yv = 0
            if 0.40 < ph < 0.44:
                yv = -0.14
            elif 0.44 < ph < 0.48:
                yv = 0.08
            pts.append((n * (.22 + .56 * u), n * (.50 + yv)))
        d.line(pts, fill=(90, 230, 150, 255), width=4 * s, joint="curve")
        d.rectangle((n * .44, n * .70, n * .56, n * .78), fill=NAVY + (255,))
        d.rounded_rectangle((n * .34, n * .77, n * .66, n * .81), 4 * s, fill=NAVY + (255,))
    else:              # дом + солнце с вращающимися лучами
        sx, sy, sr = n * .70, n * .30, n * .09
        for k in range(8):
            a = t * 1.5 + k * math.pi / 4
            d.line([(sx + math.cos(a) * sr * 1.4, sy + math.sin(a) * sr * 1.4),
                    (sx + math.cos(a) * sr * 1.9, sy + math.sin(a) * sr * 1.9)], fill=YELLOW + (255,), width=4 * s)
        d.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=YELLOW + (255,))
        d.polygon([(n * .22, n * .52), (n * .45, n * .32), (n * .68, n * .52)], fill=PINK + (255,))
        d.rectangle((n * .28, n * .52, n * .62, n * .78), fill=WHITE + (255,), outline=VIOLET + (255,), width=5 * s)
        d.rounded_rectangle((n * .40, n * .60, n * .50, n * .78), 4 * s, fill=VIOLET + (255,))
    return img.resize((size, size), Image.LANCZOS)


def floating_stars(c, t, a=1.0):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for k in range(14):
        ph = (t * 0.12 + k * 0.137) % 1
        x = (k * 173) % W + 30 * math.sin(t + k)
        y = H * (1.05 - ph * 1.1)
        star(d, x, y, 10 + (k % 3) * 6, (YELLOW if k % 2 else WHITE) + (int(200 * a * math.sin(math.pi * ph)),))
    c.alpha_composite(lay)


def make_music_pop(path, dur, drop=3.0, whooshes=(), sr=44100):
    """Весёлый поп-трек 112 BPM, стерео: «укулеле»-страм, колокольчики, бас, хлопки.
    До drop — только лёгкий страм, на drop вступают барабаны."""
    n = int(dur * sr)
    tt = np.arange(n) / sr
    Lc, Rc = np.zeros(n), np.zeros(n)
    beat = 60 / 112
    rng = np.random.default_rng(5)

    def add(t0, sig, gl=1.0, gr=1.0):
        a0 = int(t0 * sr)
        if a0 >= n or a0 < 0:
            return
        a1 = min(n, a0 + len(sig))
        Lc[a0:a1] += gl * sig[:a1 - a0]
        Rc[a0:a1] += gr * sig[:a1 - a0]

    def pluck(f, d=0.6, amp=1.0):
        s_ = np.arange(int(d * sr)) / sr
        out = sum(np.sin(2 * np.pi * k * f * s_) * np.exp(-s_ * (4 + 3 * k)) / k for k in range(1, 7))
        return amp * out * np.minimum(1, s_ / 0.003)

    def bell(f, d=1.0, amp=1.0):
        s_ = np.arange(int(d * sr)) / sr
        return amp * (np.sin(2 * np.pi * f * s_) + 0.35 * np.sin(2 * np.pi * f * 4.01 * s_) * np.exp(-s_ * 6)) \
            * np.exp(-s_ * 3.5) * np.minimum(1, s_ / 0.002)

    def kick():
        s_ = np.arange(int(0.3 * sr)) / sr
        return np.sin(2 * np.pi * (48 * s_ + 90 / 28 * (1 - np.exp(-s_ * 28)))) * np.exp(-s_ * 11)

    def noise_hit(d, decay, smooth):
        x = rng.standard_normal(int(d * sr))
        if smooth > 1:
            x = x - np.convolve(x, np.ones(smooth) / smooth, "same")   # «высокие частоты»
        return x * np.exp(-np.arange(len(x)) / sr * decay)

    G, D, Em, C = [196.0, 246.94, 293.66, 392.0], [146.83, 220.0, 293.66, 369.99], \
        [164.81, 196.0, 246.94, 329.63], [130.81, 196.0, 261.63, 329.63]
    prog_ = [G, D, Em, C]
    bass = [98.0, 73.42, 82.41, 65.41]
    strum = [(0, 1), (1, 1), (1.5, -1), (2.5, -1), (3, 1), (3.5, -1)]   # D . D U . U D U
    mel = [(0, 783.99), (0.5, 659.25), (1, 587.33), (2, 659.25), (2.5, 587.33), (3, 493.88),
           (4, 587.33), (4.5, 659.25), (5, 783.99), (6, 880.0), (7, 783.99)]
    bar = beat * 4
    base = drop - bar * math.ceil(drop / bar)          # сетка тактов выровнена так, чтобы такт начинался на drop
    bars = int((dur - base) / bar) + 1
    for b in range(bars):
        t0 = base + b * bar
        ch = prog_[b % 4]
        on = t0 >= drop - 1e-3
        for pos, direction in strum:
            notes = ch if direction > 0 else ch[::-1]
            for j, f in enumerate(notes):
                add(t0 + pos * beat + j * 0.012, pluck(f, 0.5, 0.10 if on else 0.08), 0.8, 1.0)
        if on:
            add(t0, pluck(bass[b % 4] / 2, 1.2, 0.5))
            add(t0 + 2.5 * beat, pluck(bass[b % 4] / 2, 0.6, 0.35))
            for k in range(4):
                if k % 2 == 0:
                    add(t0 + k * beat, kick(), 0.7, 0.7)
                else:
                    add(t0 + k * beat, noise_hit(0.18, 22, 8), 0.16, 0.16)       # хлопок
                for h in range(2):
                    add(t0 + (k + h / 2 + 0.25) * beat, noise_hit(0.04, 90, 3), 0.035, 0.05)
            if (b // 2) % 2 == 0 or t0 > dur - 6:    # мелодия колокольчиком через такт
                for pos, f in mel:
                    st = t0 + pos * beat / 2 if b % 2 == 0 else None
                    if st is not None:
                        add(st, bell(f, 0.9, 0.09), 1.0, 0.75)
                        add(st + beat * 0.75, bell(f, 0.6, 0.03), 0.6, 1.0)   # эхо
    # подъём перед drop
    a0, a1 = int((drop - 1.0) * sr), int(drop * sr)
    rise = rng.standard_normal(a1 - a0)
    rise = (rise - np.convolve(rise, np.ones(6) / 6, "same")) * np.linspace(0, 1, a1 - a0) ** 3 * 0.035
    Lc[a0:a1] += rise
    Rc[a0:a1] += rise
    for ts in whooshes:
        b0, b1 = int((ts - 0.3) * sr), min(n, int((ts + 0.15) * sr))
        w = np.convolve(rng.standard_normal(b1 - b0), np.ones(25) / 25, "same") * np.sin(np.linspace(0, np.pi, b1 - b0)) ** 2
        Lc[b0:b1] += 0.25 * w
        Rc[b0:b1] += 0.25 * w
    fade = int(1.2 * sr)
    for ch_ in (Lc, Rc):
        ch_[-fade:] *= np.linspace(1, 0, fade)
    st_ = np.stack([Lc, Rc], 1)
    st_ = np.tanh(st_ / (np.max(np.abs(st_)) + 1e-9) * 1.4) * 0.8      # мягкая компрессия
    pcm = (st_ / np.max(np.abs(st_)) * 0.8 * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def remix_audio(lang, name="sevoran_mix", music=None, out_name=None):
    """Заменить музыку в готовом ролике mix без перерендера картинки."""
    vid = os.path.join(OUT_DIR, f"{name}_{lang}.mp4")
    TA, TB = 3.0, 6.0
    seg = clinic_len()
    TC = TB + seg
    TD = TC + 3.8
    dur = TD + 4.2
    audio = os.path.join(OUT_DIR, "sevoran_pop.wav")
    (music or make_music_pop)(audio, dur, drop=TA, whooshes=(TA, TB, TC, TD))
    tmp = vid + ".tmp.mp4"
    src = os.path.join(ROOT, CLINIC_VIDEO)
    dl = int(TB * 1000)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", vid, "-i", audio]
    if CLINIC_VIDEO_GAIN > 0:
        cmd += ["-ss", str(CLINIC_VIDEO_IN), "-t", f"{seg:.2f}", "-i", src, "-filter_complex",
                f"[2:a]aformat=channel_layouts=stereo,volume={CLINIC_VIDEO_GAIN * 0.5},afade=t=in:d=0.3,"
                f"afade=t=out:st={seg - 0.5:.2f}:d=0.5,adelay={dl}|{dl}[cl];"
                f"[1:a][cl]amix=inputs=2:duration=first:normalize=0[a]", "-map", "0:v", "-map", "[a]"]
    else:
        cmd += ["-map", "0:v", "-map", "1:a"]
    cmd += ["-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-t", f"{dur:.2f}", tmp]
    subprocess.run(cmd, check=True)
    dst = os.path.join(OUT_DIR, f"{out_name}_{lang}.mp4") if out_name else vid
    os.replace(tmp, dst)
    os.remove(audio)
    print("Музыка:", dst)


def render_mix(lang, mx=None, name="sevoran_mix", style=None):
    tx, mx = TEXTS[lang], (mx or MIX[lang])
    TA, TB = 3.0, 6.0                       # фото → мульт → видео
    seg = clinic_len()
    TC = TB + seg                           # видео → шаги
    TD = TC + 3.8                           # шаги → CTA
    dur = TD + 4.2
    out = os.path.join(OUT_DIR, f"{name}_{lang}.mp4")
    audio = os.path.join(OUT_DIR, "sevoran_music.wav")
    global DUR
    saved, DUR = DUR, dur
    try:
        np.random.seed(11)
        make_music(audio, whooshes=(TA, TB, TC, TD))   # заменяется на поп-трек в remix_audio()
    finally:
        DUR = saved
    src = os.path.join(ROOT, CLINIC_VIDEO)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", audio]
    if CLINIC_VIDEO_GAIN > 0:
        dl = int(TB * 1000)
        cmd += ["-ss", str(CLINIC_VIDEO_IN), "-t", f"{seg:.2f}", "-i", src, "-filter_complex",
                f"[2:a]aformat=channel_layouts=mono,volume={CLINIC_VIDEO_GAIN},afade=t=in:d=0.3,"
                f"afade=t=out:st={seg - 0.5:.2f}:d=0.5,adelay={dl}|{dl}[cl];"
                f"[1:a][cl]amix=inputs=2:duration=first:normalize=0[a]", "-map", "0:v", "-map", "[a]"]
    else:
        cmd += ["-map", "0:v", "-map", "1:a"]
    cmd += ["-c:a", "aac", "-b:a", "160k", "-c:v", "libx264", "-preset", "slow", "-crf", "18",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-t", f"{dur:.2f}", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    reader = ClinicReader(src, CLINIC_VIDEO_IN)
    P, L = photo_layers(), clinic_layers()
    total = int(dur * FPS)
    for i in range(total):
        t = i / FPS
        if t < TA:                                       # 1) фото-крючок
            c = cover(photo(), W, H, zoom=1.14 + 0.1 * ease_in_out(prog(t, 0, TA)), focus=(PHOTO_FOCUS[0], 0.2))
            c.alpha_composite(P["bottom"])
            c.alpha_composite(P["day"])
            kinetic(c, mx["hook"], t, 0.15, 250, 104, NAVY, CORAL, mx["hook_hl"], marker=YELLOW + (150,))
            disclaimer(c, tx)
        elif t < TB:                                     # 2) мульт: зуб засыпает
            c = Image.new("RGBA", (W, H))
            draw_bg(c, t, 1.0)
            u = t - TA
            p = ease_back(prog(u, 0.15, 0.45))
            pw = int(font(40, "ExtraBold").getlength(mx["pill"])) + 90
            paste(c, round_box(pw, 84, 42, YELLOW + (255,)), W / 2, 270, clamp(p), p, angle=-3 * p)
            paste(c, text_img(mx["pill"], 40, NAVY, "ExtraBold"), W / 2, 266, clamp(p), p, angle=-3 * p)
            kinetic(c, mx["sol"], t, TA + 0.45, 430, 100, NAVY, VIOLET_D, mx["sol_hl"], t_out=TB - 0.3,
                    marker=YELLOW + (170,))
            fear = 1 - ease_in_out(prog(u, 0.6, 0.5))
            sleep = ease_in_out(prog(u, 0.9, 0.8))
            ap = ease_out(prog(u, 0.0, 0.4))
            paste(c, CLOUD, W / 2, 1450, ap)
            paste(c, tooth_char(fear, sleep, prog(u, 1.3, 0.6), t), W / 2 + 6 * math.sin(t * 40) * fear,
                  1150 + (1 - ap) * 200, ap, scale=1 + 0.025 * math.sin(t * 2.4) * sleep)
            moon(c, 190, 800, ap)
            if sleep > 0.6:
                zzz(c, W / 2 + 230, 980, t, 1.0)
            disclaimer(c, tx)
        elif t < TC:                                     # 3) реальное видео лечения
            c = reader.next().copy()
            c.alpha_composite(L["shade"])
            a, dy = in_out(t, TB + 0.2, TC - 0.2)
            tag = CLINIC_NAME or tx["real_tag"]
            tw = int(font(34, "ExtraBold").getlength(tag)) + 100
            paste(c, round_box(tw, 70, 35, CORAL + (255,), shadow=False), W / 2, 260 + dy, a)
            paste(c, text_img(tag, 34, WHITE, "ExtraBold"), W / 2 + 16, 256 + dy, a)
            paste(c, round_box(18, 18, 9, WHITE + (255,), shadow=False), W / 2 - tw / 2 + 40, 260 + dy,
                  a * (0.55 + 0.45 * math.sin(t * 7)))
            sub = tx["real_tag"] if CLINIC_NAME else tx["address"]
            paste(c, text_img(sub, 34, WHITE, "SemiBold", 2), W / 2, 335 + dy, a)
            n = len(mx["caps"])
            ln = seg / n
            for k, (words, hl) in enumerate(mx["caps"]):
                st = TB + 0.3 + k * ln
                if st - 0.1 <= t < TB + (k + 1) * ln + 0.05:
                    kinetic(c, [words], t, st, 1440, 88, WHITE, YELLOW, hl, step=0.11, max_w=W - 140,
                            t_out=TB + (k + 1) * ln - 0.3, stroke=4)
            # полоса прогресса «процедура идёт»
            bar_w = int((W - 200) * prog(t, TB, seg))
            paste(c, round_box(W - 200, 10, 5, (255, 255, 255, 90), shadow=False), W / 2, 1700, a)
            if bar_w > 10:
                paste(c, round_box(bar_w, 10, 5, YELLOW + (255,), shadow=False), 100, 1695, a, center=False)
            disclaimer(c, tx, col=(255, 255, 255, 220))
        elif t < TD:                                     # 4) как проходит: 3 шага
            c = Image.new("RGBA", (W, H))
            draw_bg(c, t, 1.0)
            kinetic(c, mx["steps_title"], t, TC + 0.15, 330, 96, NAVY, VIOLET_D, set(mx["steps_title"][0][-1:]),
                    t_out=TD - 0.3)
            for k, txt in enumerate(mx["steps"]):
                p = ease_out(prog(t, TC + 0.5 + k * 0.45, 0.5))
                al = p * (1 - ease_in_out(prog(t, TD - 0.3, 0.3)))
                if al <= 0:
                    continue
                y = 640 + k * 330
                x = W / 2 + (1 - p) * 600
                paste(c, round_box(960, 280, 50, (255, 255, 255, 255)), x, y, al)
                paste(c, step_icon(k, t), x - 480 + 140, y, al, scale=0.8 + 0.2 * ease_back(p))
                nb = round_box(64, 64, 32, CORAL + (255,), shadow=False)
                paste(c, nb, x - 480 + 70, y - 90, al)
                paste(c, text_img(str(k + 1), 36, WHITE, "ExtraBold"), x - 480 + 70, y - 94, al)
                lines = wrap(txt, 46, 600, "Bold")
                ty = y - len(lines) * 30 - 4
                for j, l2 in enumerate(lines):
                    paste(c, text_img(l2, 46, NAVY, "Bold"), x - 480 + 260, ty + j * 60, al, center=False)
            disclaimer(c, tx)
        else:                                            # 5) призыв
            c = Image.new("RGBA", (W, H))
            draw_bg(c, t, 1.0)
            floating_stars(c, t, ease_out(prog(t, TD, 0.6)))
            kinetic(c, mx["cta"], t, TD + 0.15, 320, 98, NAVY, VIOLET_D, mx["cta_hl"], marker=YELLOW + (170,))
            a, dy = in_out(t, TD + 0.4, 99)
            paste(c, CLOUD, W / 2, 1010 + dy, a, scale=0.55)
            paste(c, tooth_char(0, 1, 1, t), W / 2, 870 + dy, a, scale=0.42 * (1 + 0.02 * math.sin(t * 2.4)))
            zzz(c, W / 2 + 150, 800 + dy, t, a)
            cta_block(c, t, tx, 1210, TD + 0.7)
            disclaimer(c, tx)
        for tc in (TA, TB, TC, TD):
            iris(c, t, tc, VIOLET if tc != TC else YELLOW)
        proc.stdin.write(c.convert("RGB").tobytes())
        if i % 90 == 0:
            print(f"[mix {lang}] кадр {i}/{total}")
    reader.close()
    proc.stdin.close()
    proc.wait()
    os.remove(audio)
    print("Готово:", out, f"({dur:.1f} c)")
    remix_audio(lang, name) if style is None else None


def render_video(lang, frame_fn=None, name="sevoran"):
    frame_fn = frame_fn or render_frame
    out = os.path.join(OUT_DIR, f"{name}_{lang}.mp4")
    audio = os.path.join(OUT_DIR, "sevoran_music.wav")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if MUSIC:
        np.random.seed(7)
        make_music(audio)
        cmd += ["-i", audio, "-c:a", "aac", "-b:a", "160k", "-shortest"]
    cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    total = int(DUR * FPS)
    for i in range(total):
        proc.stdin.write(frame_fn(i / FPS, lang).tobytes())
        if i % 90 == 0:
            print(f"[{lang}] кадр {i}/{total}")
    proc.stdin.close()
    proc.wait()
    if MUSIC and os.path.exists(audio):
        os.remove(audio)
    print("Готово:", out)


def contacts(c, tx, x, y, center=True, k=1.0):
    for line, sz, wt, col in ((CLINIC_NAME, 40, "ExtraBold", VIOLET_D), (tx["address"], 30, "Medium", NAVY),
                              (CLINIC_PHONE, 34, "Bold", VIOLET_D)):
        if line:
            sz = int(sz * k)
            paste(c, text_img(line, sz, col, wt), x, y, center=center)
            y += sz + (12 if center else 8)
    return y


def badge_at(c, text, x, y, size=34, center=True):
    bw = int(font(size, "ExtraBold").getlength(text)) + 2 * size
    bh = int(size * 2)
    cx = x if center else x + bw / 2
    paste(c, round_box(bw, bh, bh // 2, YELLOW + (255,), shadow=False), cx, y)
    paste(c, text_img(text, size, NAVY, "ExtraBold"), cx, y - 4)


def maket_photo_post(lang):
    """Пост 4:5 с фото: фото на весь кадр, снизу карточка с оффером."""
    PW, PH = 1080, 1350
    tx = TEXTS[lang]
    c = cover(photo(), PW, PH, focus=(PHOTO_FOCUS[0], 0.33))
    c.alpha_composite(fade_overlay(PW, PH, (40, 28, 90), 700, PH, 0, 150))
    badge_at(c, tx["post_badge"], 50, 80, 32, center=False)
    # карточка
    x0, y0, cw, chh = 40, 790, 1000, 500
    c.alpha_composite(round_box(cw, chh, 48, (255, 255, 255, 244)), (x0 - 40, y0 - 40))
    hook = tx["photo_hook"]
    paste(c, text_img(hook, fit_size(hook, 50, cw - 100), CORAL, "ExtraBold"), x0 + 50, y0 + 36, center=False)
    sz = min(fit_size(l, 76, cw - 100) for l in tx["headline"])
    for i, line in enumerate(tx["headline"]):
        paste(c, text_img(line, sz, VIOLET_D if i else NAVY, "ExtraBold"), x0 + 50, y0 + 104 + i * 90,
              center=False)
    # кнопка + контакты
    paste(c, round_box(400, 104, 52, VIOLET + (255,), shadow=False), x0 + 50 + 200, y0 + 380)
    paste(c, text_img(tx["button"], fit_size(tx["button"], 42, 340), WHITE, "ExtraBold"), x0 + 250, y0 + 376)
    contacts(c, tx, x0 + 490, y0 + 330, center=False, k=0.95)
    disclaimer(c, tx, y=PH - 22, size=22, cx=PW / 2, col=(255, 255, 255, 230))
    return c.convert("RGB")


def maket_photo_story(lang):
    """Сторис 9:16 с фото сверху и оффером снизу."""
    tx = TEXTS[lang]
    c = Image.new("RGBA", (W, H))
    draw_bg(c, 1.2, 1.0)
    ph = cover(photo(), W, 1220, focus=(PHOTO_FOCUS[0], 0.36))
    mask = fade_overlay(W, 1220, (0, 0, 0), 900, 1220, 255, 0).getchannel("A")
    ph.putalpha(mask)
    c.alpha_composite(ph)
    badge_at(c, tx["post_badge"], W / 2, 250, 36)
    hook = tx["photo_hook"]
    hs = fit_size(hook, 64, W - 160)
    paste(c, round_box(int(font(hs, "ExtraBold").getlength(hook)) + 90, hs + 56, (hs + 56) // 2,
                       CORAL + (255,)), W / 2, 1080)
    paste(c, text_img(hook, hs, WHITE, "ExtraBold"), W / 2, 1074)
    sz = min(fit_size(l, 96, W - 100) for l in tx["headline"])
    for i, line in enumerate(tx["headline"]):
        paste(c, text_img(line, sz, VIOLET_D if i else NAVY, "ExtraBold"), W / 2, 1220 + i * 112)
    sub = tx["headline_sub"]
    paste(c, text_img(sub, fit_size(sub, 40, W - 140, "Medium"), NAVY, "Medium"), W / 2, 1420)
    cta_block(c, 99, tx, 1560, 0, show_arrow=False, show_note=False)
    contacts(c, tx, W / 2, 1700)
    disclaimer(c, tx, y=H - 28, size=24)
    return c.convert("RGB")


def render_makets():
    for lang in TEXTS:
        maket_story(lang).save(os.path.join(OUT_DIR, f"sevoran_story_{lang}.png"))
        maket_post(lang).save(os.path.join(OUT_DIR, f"sevoran_post_{lang}.png"))
        if photo() is not None:
            maket_photo_story(lang).save(os.path.join(OUT_DIR, f"sevoran_photo_story_{lang}.png"))
            maket_photo_post(lang).save(os.path.join(OUT_DIR, f"sevoran_photo_post_{lang}.png"))
    print("Макеты готовы: out/sevoran_story_*.png, out/sevoran_post_*.png")


if __name__ == "__main__":
    os.makedirs(OUT_DIR, exist_ok=True)
    args = sys.argv[1:]
    if args and args[0] in ("preview", "preview_photo"):
        lang = args[1]
        fn = render_frame_photo if args[0] == "preview_photo" else render_frame
        for ts in map(float, args[2:]):
            fn(ts, lang).save(os.path.join(OUT_DIR, f"preview_{lang}_{ts:.1f}.png"))
    elif args and args[0] == "maket":
        render_makets()
    elif args and args[0] == "music":
        for lang in (args[1:] or list(TEXTS)):
            remix_audio(lang)
    elif args and args[0] == "mix":
        for lang in (args[1:] or list(TEXTS)):
            render_mix(lang)
    elif args and args[0] == "clinic":
        for lang in (args[1:] or list(TEXTS)):
            render_clinic(lang)
    elif args and args[0] == "photo":
        for lang in TEXTS:
            render_video(lang, render_frame_photo, "sevoran_photo")
    else:
        render_makets()
        for lang in TEXTS:
            render_video(lang)
            if photo() is not None:
                render_video(lang, render_frame_photo, "sevoran_photo")
