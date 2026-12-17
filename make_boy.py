#!/usr/bin/env python3
"""Макет с мальчиком (assets/boy_template.jpg): фото, цвета и композиция — как в оригинале,
заменены только тексты (kz + ru) и иконки преимуществ.

  python3 make_boy.py   → out/boy_maket_kz.png, out/boy_maket_ru.png

Шрифты: Caveat Bold (рукописный, с казахскими буквами) вместо рукописного «детский»,
Montserrat Black / Medium / Bold — для заголовка, преимуществ и кнопок.
"""
import os

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, "assets", "boy_template.jpg")
OUT = os.path.join(ROOT, "out")
MONT = os.path.join(ROOT, "fonts", "Montserrat.ttf")
SCRIPT = os.path.join(ROOT, "fonts", "Caveat.ttf")

TEAL = (46, 172, 171)        # плашка города, рукописное слово, иконки
TEAL_BAR = (42, 166, 166)    # полоса с оффером
DARK = (51, 51, 51)          # заголовок
TEXT = (68, 68, 68)          # подписи
WHITE = (255, 255, 255)
CARD = (250, 250, 250)

TEXTS = {
    "kz": {
        "city": "Шымкент",
        "script": "балалар тісін",
        "head": "ҰЙҚЫДА ЕМДЕУ",
        "feat": [("Маска арқылы", "инесіз"), ("Бір келуде", "барлық тіс"), ("Анестезиолог", "бақылауы")],
        "bar": [("Севоран газымен", "Bold"), (" · қорқынышсыз емдеу", "Medium")],
        "button": "Кеңеске жазылу",
        "addr": "Қожанов к-сі, 2/5",
        "name": "ASYLBEK DENTAL",
        "disc": "Қарсы көрсетілім бар. Мамандар кеңесі қажет.",
    },
    "ru": {
        "city": "Шымкент",
        "script": "лечим зубы",
        "head": "ВО СНЕ",
        "feat": [("Через маску", "без уколов"), ("Все зубы", "за 1 визит"), ("Контроль", "анестезиолога")],
        "bar": [("Под Севораном", "Bold"), (" · без страха и слёз", "Medium")],
        "button": "Записаться на консультацию",
        "addr": "ул. Кожанова, 2/5",
        "name": "ASYLBEK DENTAL",
        "disc": "Есть противопоказания. Необходима консультация специалиста.",
    },
}

SHOW_DISC = False   # предупреждение о противопоказаниях (убрано по просьбе заказчика)

SS = 3   # суперсэмплинг для гладких краёв


def mfont(size, weight="Medium"):
    f = ImageFont.truetype(MONT, size)
    f.set_variation_by_name(weight)
    return f


def sfont(size):
    f = ImageFont.truetype(SCRIPT, size)
    f.set_variation_by_name("Bold")
    return f


def row_fill(img, box, edge=6, feather=0):
    """Стереть область на гладком фоне: каждая строка — плавный переход между цветами левого и правого края.
    feather — сколько строк ниже области плавно смешать с оригиналом (без видимого шва)."""
    a = np.array(img).astype(float)
    orig = a.copy()
    x0, y0, x1, y1 = box
    u = np.linspace(0, 1, x1 - x0)[:, None]
    for y in range(y0, min(a.shape[0], y1 + feather)):
        l = orig[y, max(0, x0 - edge):x0].mean(0)
        r = orig[y, x1:x1 + edge].mean(0)
        fill = l * (1 - u) + r * u
        w = 1.0 if y < y1 else 1 - (y - y1) / feather
        w = w * w * (3 - 2 * w)
        a[y, x0:x1] = fill * w + orig[y, x0:x1] * (1 - w)
    # мягкие боковые края области
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))


def inpaint(img, box, dark_thr=None, light_thr=None, grow=4):
    """Удалить текст на текстурном фоне (OpenCV inpaint по маске тёмных/светлых пикселей)."""
    a = np.array(img)
    x0, y0, x1, y1 = box
    reg = a[y0:y1, x0:x1].astype(int)
    m = np.zeros(reg.shape[:2], np.uint8)
    if dark_thr is not None:
        m |= (reg.sum(2) < dark_thr).astype(np.uint8)
    if light_thr is not None:
        m |= (reg.min(2) > light_thr).astype(np.uint8)
    full = np.zeros(a.shape[:2], np.uint8)
    full[y0:y1, x0:x1] = m * 255
    full = cv2.dilate(full, np.ones((grow * 2 + 1, grow * 2 + 1), np.uint8))
    out = cv2.inpaint(cv2.cvtColor(a, cv2.COLOR_RGB2BGR), full, 7, cv2.INPAINT_TELEA)
    return Image.fromarray(cv2.cvtColor(out, cv2.COLOR_BGR2RGB))


def overlay_draw(img, fn):
    """Рисовать в 3× разрешении на прозрачном слое и наложить — сглаженные края."""
    lay = Image.new("RGBA", (img.width * SS, img.height * SS), (0, 0, 0, 0))
    fn(ImageDraw.Draw(lay))
    lay = lay.resize(img.size, Image.LANCZOS)
    base = img.convert("RGBA")
    base.alpha_composite(lay)
    return base.convert("RGB")


def text_center(d, cx, cy, text, font, fill):
    l, t, r, b = d.textbbox((0, 0), text, font=font)
    d.text((cx - (r - l) / 2 - l, cy - (b - t) / 2 - t), text, font=font, fill=fill)


def fit(text, fontfn, size, max_w):
    while size > 8 and fontfn(size).getlength(text) > max_w:
        size -= 1
    return size


# --------------------------- иконки (линия) ---------------------------
def icon_mask(d, cx, cy, s, col, w):
    d.rounded_rectangle((cx - 0.55 * s, cy - 0.3 * s, cx + 0.55 * s, cy + 0.45 * s), 0.3 * s, outline=col, width=w)
    d.line([(cx - 0.95 * s, cy - 0.05 * s), (cx - 0.55 * s, cy + 0.02 * s)], fill=col, width=w)
    d.line([(cx + 0.55 * s, cy + 0.02 * s), (cx + 0.95 * s, cy - 0.05 * s)], fill=col, width=w)
    d.line([(cx, cy + 0.45 * s), (cx, cy + 0.85 * s)], fill=col, width=w)
    for k, (dx, dy, r) in enumerate([(-0.15, -0.6, 0.09), (0.1, -0.78, 0.12), (0.35, -0.6, 0.07)]):
        d.ellipse((cx + dx * s - r * s, cy + dy * s - r * s, cx + dx * s + r * s, cy + dy * s + r * s), outline=col, width=max(2, w * 2 // 3))


def icon_monitor(d, cx, cy, s, col, w):
    d.rounded_rectangle((cx - 0.8 * s, cy - 0.6 * s, cx + 0.8 * s, cy + 0.45 * s), 0.14 * s, outline=col, width=w)
    pts = [(-0.6, 0), (-0.25, 0), (-0.1, -0.32), (0.08, 0.25), (0.22, -0.08), (0.6, -0.08)]
    d.line([(cx + x * s, cy + y * s) for x, y in pts], fill=col, width=w, joint="curve")
    d.line([(cx, cy + 0.45 * s), (cx, cy + 0.75 * s)], fill=col, width=w)
    d.line([(cx - 0.35 * s, cy + 0.78 * s), (cx + 0.35 * s, cy + 0.78 * s)], fill=col, width=w)


def icon_pin(d, cx, cy, s, col, w):
    d.ellipse((cx - 0.45 * s, cy - 0.75 * s, cx + 0.45 * s, cy + 0.15 * s), outline=col, width=w)
    d.line([(cx - 0.4 * s, cy - 0.1 * s), (cx, cy + 0.7 * s), (cx + 0.4 * s, cy - 0.1 * s)], fill=col, width=w, joint="curve")
    d.ellipse((cx - 0.15 * s, cy - 0.45 * s, cx + 0.15 * s, cy - 0.15 * s), outline=col, width=w)


_base = {}


def clean_base():
    """Оригинал без надписей, плашек, карточки и полосы (кнопка остаётся, но без текста)."""
    if "img" not in _base:
        src = Image.open(SRC).convert("RGB")
        _base["tooth"] = src.crop((432, 340, 502, 410))
        img = row_fill(src, (300, 22, 790, 96))            # плашка «Москва»
        img = row_fill(img, (140, 92, 960, 300))           # «детский СТОМАТОЛОГ»
        img = row_fill(img, (150, 305, 940, 440))          # карточка преимуществ (с тенью)
        img = row_fill(img, (150, 440, 940, 538), feather=40)   # бирюзовая полоса + её тень
        img = row_fill(img, (345, 1255, 858, 1316))        # текст кнопки
        img = inpaint(img, (280, 1362, 840, 1408), dark_thr=330, grow=3)   # адрес/телефон
        _base["img"] = img
    return _base["img"], _base["tooth"]


# Раскладки. photo: (масштаб, сдвиг x, сдвиг y) — как фото оригинала ложится в кадр.
LAYOUTS = {
    "orig":  dict(size=(1086, 1448), photo=(1.0, 0, 0), pill=58, script=168, head=251,
                  card=(165, 320, 924, 428), bar=(165, 449, 924, 527), k=1.0),
    "post":  dict(size=(1080, 1350), photo=(1.0, -3, -90), pill=40, script=134, head=214,
                  card=(162, 262, 918, 362), bar=(162, 380, 918, 452), k=1.0),
    "story": dict(size=(1080, 1920), photo=(1920 / 1448, -180, 0), pill=215, script=318, head=410,
                  card=(162, 485, 918, 590), bar=(162, 610, 918, 688), k=1.0),
}


def card_shadow(img, box):
    x0, y0, x1, y1 = box
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((x0, y0 + 8, x1, y1 + 8), 26, fill=(60, 60, 60, 38))
    from PIL import ImageFilter
    sh = sh.filter(ImageFilter.GaussianBlur(14))
    base = img.convert("RGBA")
    base.alpha_composite(sh)
    return base.convert("RGB")


def make(lang, fmt="orig"):
    tx, L = TEXTS[lang], LAYOUTS[fmt]
    base, tooth = clean_base()
    Wf, Hf = L["size"]
    sc, ox, oy = L["photo"]
    big = base.resize((round(base.width * sc), round(base.height * sc)), Image.LANCZOS) if sc != 1 else base
    img = Image.new("RGB", (Wf, Hf))
    img.paste(big, (ox, oy))
    T = lambda x, y: (x * sc + ox, y * sc + oy)          # координаты фото оригинала → кадр
    cx = Wf / 2
    img = card_shadow(img, L["card"])

    def draw(d):
        S = SS
        # плашка города
        f = mfont(34 * S, "Medium")
        pw = f.getlength(tx["city"]) / S + 90
        py = L["pill"]
        d.rounded_rectangle(((cx - pw / 2) * S, (py - 29) * S, (cx + pw / 2) * S, (py + 29) * S), 29 * S, fill=TEAL)
        text_center(d, cx * S, py * S, tx["city"], f, WHITE)
        # заголовок + рукописное слово поверх
        hs = min(fit(tx["head"], lambda z: mfont(z, "Black"), 150 * S, 770 * S), 118 * S)
        text_center(d, (cx + 3) * S, L["head"] * S, tx["head"], mfont(hs, "Black"), DARK)
        ss_ = fit(tx["script"], sfont, 150 * S, 560 * S)
        text_center(d, cx * S, L["script"] * S, tx["script"], sfont(ss_), TEAL)
        # карточка преимуществ
        x0c, y0c, x1c, y1c = L["card"]
        d.rounded_rectangle((x0c * S, y0c * S, x1c * S, y1c * S), 26 * S, fill=CARD)
        mid = (y0c + y1c) / 2
        cw = (x1c - x0c) / 3
        for k, (l1, l2) in enumerate(tx["feat"]):
            x0 = x0c + k * cw
            icx = x0 + 52
            if k == 0:
                icon_mask(d, icx * S, (mid + 2) * S, 30 * S, TEAL, 3 * S)
            elif k == 2:
                icon_monitor(d, icx * S, (mid - 2) * S, 30 * S, TEAL, 3 * S)
            fs = min(fit(l1, lambda z: mfont(z, "Medium"), 22 * S, (cw - 110) * S),
                     fit(l2, lambda z: mfont(z, "Medium"), 22 * S, (cw - 110) * S))
            ff = mfont(fs, "Medium")
            d.text(((x0 + 96) * S, (mid - 25) * S), l1, font=ff, fill=TEXT)
            d.text(((x0 + 96) * S, (mid + 1) * S), l2, font=ff, fill=TEXT)
            if k:
                d.line((x0 * S, (mid - 26) * S, x0 * S, (mid + 26) * S), fill=(215, 215, 215), width=2 * S)
        # полоса с оффером
        x0b, y0b, x1b, y1b = L["bar"]
        d.rounded_rectangle((x0b * S, y0b * S, x1b * S, y1b * S), (y1b - y0b) / 2 * S, fill=TEAL_BAR)
        parts = tx["bar"]
        bsz = 30 * S
        while sum(mfont(bsz, w).getlength(t) for t, w in parts) > (x1b - x0b - 60) * S:
            bsz -= S
        total = sum(mfont(bsz, w).getlength(t) for t, w in parts)
        x = cx * S - total / 2
        by = (y0b + y1b) / 2
        for t, w in parts:
            f = mfont(bsz, w)
            l, tp, r, b = d.textbbox((0, 0), "Аy", font=f)
            d.text((x, by * S - (b - tp) / 2 - tp), t, font=f, fill=WHITE)
            x += f.getlength(t)
        # текст кнопки (кнопка — часть фото)
        bx, byy = T(600, 1285)
        bs = fit(tx["button"], lambda z: mfont(z, "Bold"), round(34 * sc) * S, 480 * sc * S)
        text_center(d, bx * S, byy * S, tx["button"], mfont(bs, "Bold"), WHITE)
        # адрес | название
        fz = round(22 * min(sc, 1.2))
        f, fb = mfont(fz * S, "Medium"), mfont(fz * S, "Bold")
        a_w, n_w = f.getlength(tx["addr"]) / S, fb.getlength(tx["name"]) / S
        total = 30 + a_w + 50 + n_w
        fx, fy = T(545, 1386)
        x = fx - total / 2
        icon_pin(d, (x + 10) * S, fy * S, 16 * S, (60, 60, 60), 2 * S)
        d.text(((x + 34) * S, (fy - 13) * S), tx["addr"], font=f, fill=(55, 55, 55))
        sx = x + 34 + a_w + 25
        d.line((sx * S, (fy - 12) * S, sx * S, (fy + 12) * S), fill=(90, 90, 90), width=2 * S)
        d.text(((sx + 25) * S, (fy - 13) * S), tx["name"], font=fb, fill=(40, 120, 120))
        # дисклеймер мед. рекламы
        if SHOW_DISC:
            f = mfont(round(15 * min(sc, 1.2)) * S, "Medium")
            text_center(d, cx * S, (Hf - 20) * S, tx["disc"], f, (70, 70, 70))

    img = overlay_draw(img, draw)
    x0c, y0c, x1c, y1c = L["card"]
    img.paste(tooth, (round(x0c + (x1c - x0c) / 3 + 52 - 35), round((y0c + y1c) / 2 - 35)))
    return img


def main():
    os.makedirs(OUT, exist_ok=True)
    names = {"orig": "boy_maket", "post": "boy_post", "story": "boy_story"}
    for fmt, name in names.items():
        for lang in TEXTS:
            p = os.path.join(OUT, f"{name}_{lang}.png")
            make(lang, fmt).save(p)
            print("Готово:", p)


if __name__ == "__main__":
    main()
