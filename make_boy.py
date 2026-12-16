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
        "name": "ASYLBER DENTAL",
        "disc": "Қарсы көрсетілімдері бар. Маман кеңесі қажет.",
    },
    "ru": {
        "city": "Шымкент",
        "script": "лечим зубы",
        "head": "ВО СНЕ",
        "feat": [("Через маску", "без уколов"), ("Все зубы", "за 1 визит"), ("Контроль", "анестезиолога")],
        "bar": [("Под Севораном", "Bold"), (" · без страха и слёз", "Medium")],
        "button": "Записаться на консультацию",
        "addr": "ул. Кожанова, 2/5",
        "name": "ASYLBER DENTAL",
        "disc": "Есть противопоказания. Необходима консультация специалиста.",
    },
}

SS = 3   # суперсэмплинг для гладких краёв


def mfont(size, weight="Medium"):
    f = ImageFont.truetype(MONT, size)
    f.set_variation_by_name(weight)
    return f


def sfont(size):
    f = ImageFont.truetype(SCRIPT, size)
    f.set_variation_by_name("Bold")
    return f


def row_fill(img, box, edge=6):
    """Стереть область на гладком фоне: каждая строка — плавный переход между цветами левого и правого края."""
    a = np.array(img).astype(float)
    x0, y0, x1, y1 = box
    for y in range(y0, y1):
        l = a[y, max(0, x0 - edge):x0].mean(0)
        r = a[y, x1:x1 + edge].mean(0)
        u = np.linspace(0, 1, x1 - x0)[:, None]
        a[y, x0:x1] = l * (1 - u) + r * u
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


def make(lang):
    tx = TEXTS[lang]
    src = Image.open(SRC).convert("RGB")
    img = src.copy()
    tooth_icon = src.crop((432, 340, 502, 410))      # иконку «зуб» из оригинала оставляем

    # 1) стираем старые тексты
    img = row_fill(img, (300, 22, 790, 96))           # плашка «Москва»
    img = row_fill(img, (140, 92, 960, 300))          # «детский СТОМАТОЛОГ»
    img = Image.fromarray(np.array(img))
    d0 = ImageDraw.Draw(img)
    d0.rounded_rectangle((185, 336, 905, 414), 10, fill=CARD)          # содержимое карточки
    img = row_fill(img, (205, 466, 900, 512))         # текст на бирюзовой полосе
    img = row_fill(img, (345, 1255, 858, 1316))       # текст кнопки
    img = inpaint(img, (280, 1362, 840, 1408), dark_thr=330, grow=3)   # адрес/телефон на нагруднике

    # 2) новые тексты и элементы
    def draw(d):
        S = SS
        # плашка города
        f = mfont(34 * S, "Medium")
        pw = f.getlength(tx["city"]) / S + 90
        d.rounded_rectangle(((543 - pw / 2) * S, 30 * S, (543 + pw / 2) * S, 88 * S), 29 * S, fill=TEAL)
        text_center(d, 543 * S, 58 * S, tx["city"], f, WHITE)
        # заголовок
        hs = fit(tx["head"], lambda z: mfont(z, "Black"), 150 * S, 770 * S)
        hs = min(hs, 118 * S)
        text_center(d, 546 * S, 251 * S, tx["head"], mfont(hs, "Black"), DARK)
        # рукописное слово — поверх заголовка, как в оригинале
        ss_ = fit(tx["script"], sfont, 150 * S, 560 * S)
        text_center(d, 543 * S, 168 * S, tx["script"], sfont(ss_), TEAL)
        # карточка преимуществ: 3 колонки
        cols = [(165, 418), (418, 671), (671, 924)]
        for k, ((x0, x1), (l1, l2)) in enumerate(zip(cols, tx["feat"])):
            icx = x0 + 52
            if k == 0:
                icon_mask(d, icx * S, 376 * S, 30 * S, TEAL, 3 * S)
            elif k == 2:
                icon_monitor(d, icx * S, 372 * S, 30 * S, TEAL, 3 * S)
            fs = min(fit(l1, lambda z: mfont(z, "Medium"), 22 * S, (x1 - x0 - 110) * S),
                     fit(l2, lambda z: mfont(z, "Medium"), 22 * S, (x1 - x0 - 110) * S))
            ff = mfont(fs, "Medium")
            d.text(((x0 + 96) * S, 349 * S), l1, font=ff, fill=TEXT)
            d.text(((x0 + 96) * S, 375 * S), l2, font=ff, fill=TEXT)
            if k:
                d.line((x0 * S, 350 * S, x0 * S, 402 * S), fill=(215, 215, 215), width=2 * S)
        # оффер на полосе
        parts = tx["bar"]
        bsz = 30 * S
        while sum(mfont(bsz, w).getlength(t) for t, w in parts) > 700 * S:
            bsz -= S
        total = sum(mfont(bsz, w).getlength(t) for t, w in parts)
        x = 545 * S - total / 2
        for t, w in parts:
            f = mfont(bsz, w)
            l, tp, r, b = d.textbbox((0, 0), "Аy", font=f)
            d.text((x, 488 * S - (b - tp) / 2 - tp), t, font=f, fill=WHITE)
            x += f.getlength(t)
        # кнопка
        bs = fit(tx["button"], lambda z: mfont(z, "Bold"), 34 * S, 480 * S)
        f = mfont(bs, "Bold")
        text_center(d, 600 * S, 1285 * S, tx["button"], f, WHITE)
        # адрес | название
        f = mfont(22 * S, "Medium")
        fb = mfont(22 * S, "Bold")
        a_w, n_w = f.getlength(tx["addr"]) / S, fb.getlength(tx["name"]) / S
        total = 30 + a_w + 50 + n_w
        x = 545 - total / 2
        icon_pin(d, (x + 10) * S, 1386 * S, 16 * S, (60, 60, 60), 2 * S)
        d.text(((x + 34) * S, 1373 * S), tx["addr"], font=f, fill=(55, 55, 55))
        sx = x + 34 + a_w + 25
        d.line((sx * S, 1374 * S, sx * S, 1398 * S), fill=(90, 90, 90), width=2 * S)
        d.text(((sx + 25) * S, 1373 * S), tx["name"], font=fb, fill=(40, 120, 120))
        # дисклеймер мед. рекламы
        f = mfont(15 * S, "Medium")
        text_center(d, 543 * S, 1428 * S, tx["disc"], f, (70, 70, 70))

    img = overlay_draw(img, draw)
    img.paste(tooth_icon, (418 + 52 - 35, 340))       # зуб — в центр второй колонки
    # подложка под дисклеймер, чтобы читался на нагруднике
    return img


def main():
    os.makedirs(OUT, exist_ok=True)
    for lang in TEXTS:
        p = os.path.join(OUT, f"boy_maket_{lang}.png")
        make(lang).save(p)
        print("Готово:", p)


if __name__ == "__main__":
    main()
