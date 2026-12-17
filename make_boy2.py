#!/usr/bin/env python3
"""Второй макет с мальчиком (assets/boy2_template.jpg, сторис 1080×1920):
фото, плашки и иконки — как в оригинале, заменены только тексты (kz + ru).

  python3 make_boy2.py  → out/boy2_story_{kz,ru}.png (9:16), out/boy2_post_{kz,ru}.png (4:5)

Шрифты: Caveat Bold с белой обводкой — рукописное слово, Montserrat Black — заголовок,
Montserrat Medium — подзаголовок и плашки.
"""
import os

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from make_boy import mfont, sfont, fit, icon_pin, SS

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, "assets", "boy2_template.jpg")
OUT = os.path.join(ROOT, "out")

SCRIPT_COL = (64, 156, 179)   # рукописное слово
NAVY = (27, 67, 78)           # заголовок
INK = (12, 12, 12)            # подзаголовок, плашки
WHITE = (255, 255, 255)
GRAY = (110, 118, 122)

TEXTS = {
    "kz": {
        "script": "балалар тісін",
        "head": "ҰЙҚЫДА ЕМДЕУ",
        "sub": ["Севоран газымен — бала ұйықтап жатқанда", "барлық тісін бір келуде емдейміз"],
        "pills": [("Инесіз,", "маска арқылы"), ("Анестезиолог", "бақылауында")],
        "name": "ASYLBEK DENTAL",
        "addr": "Шымкент, Қожанов көшесі, 2/5",
        "disc": "Қарсы көрсетілім бар. Мамандар кеңесі қажет.",
        "cta": "Тегін консультацияға жазылыңыз",
    },
    "ru": {
        "script": "лечим зубы",
        "head": "ВО СНЕ",
        "sub": ["Под Севораном — ребёнок спит, а мы лечим", "все зубы за один визит"],
        "pills": [("Без уколов,", "через маску"), ("Под контролем", "анестезиолога")],
        "name": "ASYLBEK DENTAL",
        "addr": "Шымкент, ул. Кожанова, 2/5",
        "disc": "Есть противопоказания. Необходима консультация специалиста.",
        "cta": "Запишитесь на бесплатную консультацию",
    },
}

SHOW_DISC = False   # предупреждение о противопоказаниях (убрано по просьбе заказчика)

PILLS = [(130, 624, 525, 748), (555, 624, 950, 748)]   # белые плашки оригинала
PILL_TEXT = [(245, 640, 515, 738), (668, 640, 940, 738)]


def clean_base():
    img = Image.open(SRC).convert("RGB")
    a = np.array(img)
    # 1) надписи над фото: тёмный текст + бирюзовое слово с белой обводкой → inpaint + размытие
    y0, y1, x0, x1 = 190, 600, 90, 1000
    reg = a[y0:y1, x0:x1].astype(int)
    lum = reg.mean(2)
    m = (lum < 205) | ((reg[..., 2] - reg[..., 0]) > 45)
    m = m.astype(np.uint8) * 255
    m = cv2.dilate(m, np.ones((3, 3), np.uint8), iterations=11)
    mask = np.zeros(a.shape[:2], np.uint8)
    mask[y0:y1, x0:x1] = m
    bgr = cv2.cvtColor(a, cv2.COLOR_RGB2BGR)
    fill = cv2.inpaint(bgr, mask, 21, cv2.INPAINT_TELEA)
    fill = cv2.GaussianBlur(fill, (0, 0), 18)
    soft = cv2.GaussianBlur(mask, (0, 0), 6).astype(float)[..., None] / 255
    soft = np.clip(soft * 1.6, 0, 1)
    out = bgr * (1 - soft) + fill * soft
    a = cv2.cvtColor(out.clip(0, 255).astype(np.uint8), cv2.COLOR_BGR2RGB)
    # 2) текст внутри белых плашек — заливаем белым, иконки остаются
    pm = Image.new("L", img.size, 0)
    pd = ImageDraw.Draw(pm)
    for (px0, py0, px1, py1), (bx0, by0, bx1, by1) in zip(PILLS, PILL_TEXT):
        pd.rounded_rectangle((px0 + 3, py0 + 3, px1 - 3, py1 - 3), (py1 - py0) // 2 - 3, fill=255)
        box = np.zeros(a.shape[:2], bool)
        box[by0:by1, bx0:bx1] = True
        a[box & (np.array(pm) > 0)] = 255
    return Image.fromarray(a)


def layer(size):
    return Image.new("RGBA", (size[0] * SS, size[1] * SS), (0, 0, 0, 0))


def put(base, lay):
    base.alpha_composite(lay.resize(base.size, Image.LANCZOS))


def draw_texts(img, t, top, scale):
    """top — y-координаты (script, head, sub) в пикселях холста; scale — размер шрифтов."""
    W = img.width
    cx = W // 2
    ys, yh, ysub = top
    # заголовок
    lay = layer(img.size)
    d = ImageDraw.Draw(lay)
    hf = mfont(fit(t["head"], lambda s: mfont(s, "Black"), int(118 * scale) * SS, 820 * SS), "Black")
    d.text((cx * SS, yh * SS), t["head"], font=hf, fill=NAVY, anchor="mm")
    put(img, lay)
    # рукописное слово с белой обводкой, слегка заходит на заголовок (как в оригинале)
    lay = layer(img.size)
    d = ImageDraw.Draw(lay)
    sf = sfont(fit(t["script"], sfont, int(150 * scale) * SS, 760 * SS))
    d.text((cx * SS, ys * SS), t["script"], font=sf, fill=SCRIPT_COL, anchor="mm",
           stroke_width=6 * SS, stroke_fill=(236, 246, 249))
    sh = lay.filter(ImageFilter.GaussianBlur(4 * SS))
    a = np.array(sh)
    a[..., :3] = (40, 110, 130)
    a[..., 3] = (a[..., 3] * 0.25).astype(np.uint8)
    img.alpha_composite(Image.fromarray(a).resize(img.size, Image.LANCZOS))
    put(img, lay)
    # подзаголовок
    lay = layer(img.size)
    d = ImageDraw.Draw(lay)
    size = int(40 * scale) * SS
    while max(d.textlength(s, font=mfont(size, "Medium")) for s in t["sub"]) > 880 * SS:
        size -= SS
    f = mfont(size, "Medium")
    lh = size * 1.25
    for i, s in enumerate(t["sub"]):
        d.text((cx * SS, ysub * SS + i * lh), s, font=f, fill=INK, anchor="mm")
    put(img, lay)


def draw_pills(img, t, dy):
    lay = layer(img.size)
    d = ImageDraw.Draw(lay)
    for (bx0, by0, bx1, by1), (l1, l2) in zip(PILL_TEXT, t["pills"]):
        cx = (bx0 + bx1) / 2 - 8
        cy = (by0 + by1) / 2 + dy
        size = 38 * SS
        while max(d.textlength(s, font=mfont(size, "Medium")) for s in (l1, l2)) > (bx1 - bx0 - 16) * SS:
            size -= SS
        f = mfont(size, "Medium")
        d.text((cx * SS, cy * SS - size * 0.6), l1, font=f, fill=INK, anchor="mm")
        d.text((cx * SS, cy * SS + size * 0.6), l2, font=f, fill=INK, anchor="mm")
    put(img, lay)


def draw_footer(img, t, y0, k=1.0):
    """Белая плашка внизу: адрес, название клиники, предупреждение."""
    if not SHOW_DISC:
        y0 += int(38 * k)   # плашка ниже на высоту строки, низ остаётся на месте
    W = img.width
    x0, x1, h = 130, W - 130, int((150 if SHOW_DISC else 112) * k)
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((x0, y0 + 8, x1, y0 + h + 8), 40, fill=(20, 60, 75, 70))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14)))
    lay = layer(img.size)
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle((x0 * SS, y0 * SS, x1 * SS, (y0 + h) * SS), 40 * SS, fill=(255, 255, 255, 245))
    cx = W // 2
    nf = mfont(int(40 * k) * SS, "ExtraBold")
    d.text((cx * SS, (y0 + 38 * k) * SS), t["name"], font=nf, fill=NAVY, anchor="mm")
    af = mfont(int(30 * k) * SS, "Medium")
    aw = d.textlength(t["addr"], font=af)
    icon_pin(d, cx * SS - aw / 2 - 22 * k * SS, (y0 + 82 * k) * SS, 26 * k * SS, SCRIPT_COL, 4 * SS)
    d.text((cx * SS + 12 * k * SS, (y0 + 82 * k) * SS), t["addr"], font=af, fill=INK, anchor="mm")
    if SHOW_DISC:
        df = mfont(fit(t["disc"], lambda s: mfont(s, "Medium"), int(22 * k) * SS, (x1 - x0 - 60) * SS), "Medium")
        d.text((cx * SS, (y0 + 122 * k) * SS), t["disc"], font=df, fill=GRAY, anchor="mm")
    put(img, lay)


CTA_COL = (38, 128, 152)


def draw_cta(img, t, y0, h=86, arrow=80):
    """Бирюзовая кнопка «Тегін консультацияға жазылыңыз» и стрелка вниз под ней."""
    W = img.width
    cx = W // 2
    lay = layer(img.size)
    d = ImageDraw.Draw(lay)
    size = fit(t["cta"], lambda s: mfont(s, "Bold"), int(h * 0.42) * SS, (W - 330) * SS)
    f = mfont(size, "Bold")
    tw = d.textlength(t["cta"], font=f) / SS
    x0, x1 = cx - tw / 2 - 48, cx + tw / 2 + 48
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((x0, y0 + 8, x1, y0 + h + 8), h // 2, fill=(15, 60, 75, 90))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(12)))
    d.rounded_rectangle((x0 * SS, y0 * SS, x1 * SS, (y0 + h) * SS), h // 2 * SS, fill=CTA_COL,
                        outline=WHITE, width=3 * SS)
    d.text((cx * SS, (y0 + h / 2) * SS), t["cta"], font=f, fill=WHITE, anchor="mm")
    # стрелка вниз: белая подложка + бирюзовая стрелка
    ya, yb = y0 + h + 14, y0 + h + 14 + arrow
    hw = arrow * 0.42
    for col, w in ((WHITE, 22), (CTA_COL, 12)):
        d.line([(cx * SS, ya * SS), (cx * SS, (yb - 4) * SS)], fill=col, width=w * SS)
        d.line([((cx - hw) * SS, (yb - hw) * SS), (cx * SS, yb * SS), ((cx + hw) * SS, (yb - hw) * SS)],
               fill=col, width=w * SS, joint="curve")
        r = w / 2
        for px, py in ((cx, ya), (cx - hw, yb - hw), (cx + hw, yb - hw), (cx, yb)):
            d.ellipse(((px - r) * SS, (py - r) * SS, (px + r) * SS, (py + r) * SS), fill=col)
    put(img, lay)


def make(base, lang, fmt):
    t = TEXTS[lang]
    if fmt == "story":
        img = base.convert("RGBA")
        draw_texts(img, t, (290, 400, 505), 1.0)
        draw_pills(img, t, 0)
        draw_footer(img, t, 1430)
        draw_cta(img, t, 1608)
    else:   # пост 4:5 — окно 1080×1350 с y=340, шрифты чуть меньше
        oy = 340
        img = base.crop((0, oy, 1080, oy + 1350)).convert("RGBA")
        draw_texts(img, t, (55, 138, 217), 0.78)
        draw_pills(img, t, -oy)
        draw_footer(img, t, 1084, k=0.8)
        draw_cta(img, t, 1212, h=64, arrow=42)
    path = os.path.join(OUT, f"boy2_{fmt}_{lang}.png")
    img.convert("RGB").save(path, optimize=True)
    print("Готово:", path)


def main():
    os.makedirs(OUT, exist_ok=True)
    base = clean_base()
    for lang in TEXTS:
        for fmt in ("story", "post"):
            make(base, lang, fmt)


if __name__ == "__main__":
    main()
