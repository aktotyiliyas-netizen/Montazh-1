#!/usr/bin/env python3
"""Клубника в шоколаде: новогодняя акция — прайс поверх видео.

Запуск:  python3 edit_akciya.py исходник.mp4   → out/klubnika_akciya.mp4
Тексты и цены меняются в блоке НАСТРОЙКИ ниже.
"""
import math
import os
import random
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ============================ НАСТРОЙКИ ============================
TITLE = ["НОВОГОДНЯЯ", "АКЦИЯ"]
CITY = "ШЫМКЕНТ"
SUBTITLE = ["Свежая отборная клубника", "Премиальный бельгийский шоколад"]
PRICES = [  # (кол-во, новая цена, старая цена — зачёркнута)
    ("9 шт", "4.490 тг", "5.490 тг"),
    ("12 шт", "5.990 тг", "6.990 тг"),
    ("16 шт", "8.490 тг", "9.490 тг"),
    ("20 шт", "10.590 тг", "11.590 тг"),
    ("25 шт", "12.990 тг", "13.990 тг"),
    ("30 шт", "15.990 тг", "16.990 тг"),
]
PROMO = ["АКЦИЯ!", "ТОЛЬКО 3 ДНЯ!"]
PAY = ["РАССРОЧКА / РЕД", "Удобная оплата"]
# ===================================================================

W, H, FPS = 1080, 1920, 30
ROOT = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(ROOT, "fonts", "Rubik.ttf")
OUT = os.path.join(ROOT, "out", "klubnika_akciya.mp4")

RED = (214, 22, 40)
RED_DARK = (150, 10, 24)
GOLD = (255, 214, 102)
WHITE = (255, 255, 255)
INK = (30, 20, 22)


def font(size, weight="Bold"):
    f = ImageFont.truetype(FONT, size)
    f.set_variation_by_name(weight)
    return f


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease_back(t):
    t = clamp(t)
    c = 1.70158
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


def ease_out(t):
    return 1 - (1 - clamp(t)) ** 3


def shadowed(layer, radius=14, alpha=110, offset=(0, 8)):
    """Добавить мягкую тень под непрозрачные части слоя."""
    a = layer.split()[3]
    sh = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    sh.putalpha(a.point(lambda v: v * alpha // 255).filter(ImageFilter.GaussianBlur(radius)))
    out = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    out.alpha_composite(sh, offset)
    out.alpha_composite(layer)
    return out


def snowflake(d, cx, cy, r, fill, width=4):
    for k in range(6):
        a = math.pi / 3 * k
        x2, y2 = cx + r * math.cos(a), cy + r * math.sin(a)
        d.line([(cx, cy), (x2, y2)], fill=fill, width=width)
        for s in (0.55,):
            bx, by = cx + r * s * math.cos(a), cy + r * s * math.sin(a)
            for da in (-0.6, 0.6):
                d.line([(bx, by), (bx + r * 0.3 * math.cos(a + da), by + r * 0.3 * math.sin(a + da))],
                       fill=fill, width=width)


# ----------------------------- элементы -----------------------------
def make_title():
    """Красная плашка «НОВОГОДНЯЯ АКЦИЯ»."""
    f1, f2 = font(80, "Black"), font(120, "Black")
    w = 900
    h = 300
    img = Image.new("RGBA", (w + 60, h + 60), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([30, 30, 30 + w, 30 + h], 46, fill=RED)
    d.rounded_rectangle([42, 42, 18 + w, 18 + h], 36, outline=GOLD, width=5)
    d.text((30 + w / 2, 30 + 95), TITLE[0], font=f1, fill=WHITE, anchor="mm")
    d.text((30 + w / 2, 30 + 210), TITLE[1], font=f2, fill=GOLD, anchor="mm")
    for (x, y, r) in [(90, 95, 26), (w - 30, 95, 26), (110, 240, 30), (w - 50, 240, 30)]:
        snowflake(d, x, y, r, WHITE, 5)
    return shadowed(img)


def make_city():
    f = font(64, "Bold")
    tw = int(f.getlength(CITY))
    pin = 52
    w, h = tw + pin + 110, 110
    img = Image.new("RGBA", (w + 40, h + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([20, 20, 20 + w, 20 + h], h // 2, fill=WHITE)
    # булавка
    px, py = 20 + 55, 20 + h // 2
    d.line([(px, py - 4), (px, py + 32)], fill=(120, 120, 120), width=5)
    d.ellipse([px - 20, py - 40, px + 20, py], fill=RED)
    d.ellipse([px - 9, py - 32, px - 1, py - 24], fill=(255, 160, 160))
    d.text((px + 40, py + 2), CITY, font=f, fill=INK, anchor="lm")
    return shadowed(img, 10, 90, (0, 5))


def make_card():
    """Белая карточка с подзаголовком и ценами; строки отдельно для анимации."""
    fs = font(40, "SemiBold")
    fq, fp = font(62, "Bold"), font(70, "Black")
    w = 980
    pad_top = 40
    sub_h = 60 * len(SUBTITLE)
    row_h = 104
    h = pad_top + sub_h + 30 + row_h * len(PRICES) + 30
    card = Image.new("RGBA", (w + 60, h + 60), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle([30, 30, 30 + w, 30 + h], 48, fill=(255, 255, 255, 238))
    y = 30 + pad_top
    for i, s in enumerate(SUBTITLE):
        d.text((30 + w / 2, y + 28 + 60 * i), s, font=fs, fill=RED_DARK, anchor="mm")
    y += sub_h + 10
    d.line([(110, y), (w - 50, y)], fill=(235, 190, 195), width=3)
    y += 20
    card = shadowed(card, 18, 120, (0, 10))

    rows = []
    fo = font(46, "SemiBold")
    for i, (q, p, old) in enumerate(PRICES):
        r = Image.new("RGBA", (w, row_h), (0, 0, 0, 0))
        rd = ImageDraw.Draw(r)
        if i % 2 == 0:
            rd.rounded_rectangle([40, 6, w - 40, row_h - 6], 26, fill=(255, 236, 238, 255))
        rd.text((70, row_h / 2), q, font=fq, fill=RED, anchor="lm")
        ox = w - 65
        rd.text((ox, row_h / 2 + 4), old, font=fo, fill=(90, 80, 82), anchor="rm")
        ow = fo.getlength(old)
        rd.line([(ox - ow - 6, row_h / 2 + 6), (ox + 6, row_h / 2 - 2)], fill=INK, width=5)
        rd.text((660, row_h / 2), p, font=fp, fill=RED, anchor="rm")
        rows.append((r, 30, y + row_h * i))
    return card, rows


def make_promo():
    """Наклонная плашка «АКЦИЯ! ТОЛЬКО 3 ДНЯ!»."""
    f1, f2 = font(62, "Black"), font(46, "Black")
    w, h = 420, 190
    img = Image.new("RGBA", (w + 40, h + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([20, 20, 20 + w, 20 + 100], 18, fill=RED)
    d.rounded_rectangle([35, 110, 20 + w, 20 + h], 18, fill=GOLD)
    d.text((20 + w / 2, 70), PROMO[0], font=f1, fill=WHITE, anchor="mm")
    d.text((28 + w / 2, 165), PROMO[1], font=f2, fill=INK, anchor="mm")
    return shadowed(img.rotate(6, Image.BICUBIC, expand=True), 10, 110, (0, 6))


def make_pay():
    """Зелёная плашка «РАССРОЧКА / РЕД — Удобная оплата»."""
    f1, f2 = font(44, "Black"), font(36, "Medium")
    w, h = 560, 190
    img = Image.new("RGBA", (w + 40, h + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    green = (46, 160, 67)
    d.rounded_rectangle([20, 20, 20 + w, 20 + 100], 50, fill=green)
    d.text((42, 70), PAY[0], font=f1, fill=WHITE, anchor="lm")
    cx, cy = 20 + w - 42, 70
    d.ellipse([cx - 34, cy - 34, cx + 34, cy + 34], fill=WHITE)
    d.line([(cx - 16, cy + 1), (cx - 4, cy + 14), (cx + 18, cy - 12)], fill=green, width=8)
    d.rounded_rectangle([50, 125, 20 + w - 30, 20 + h], 30, fill=(255, 255, 255, 240))
    d.text((20 + w / 2 - 5, 167), PAY[1], font=f2, fill=INK, anchor="mm")
    return shadowed(img, 10, 110, (0, 6))


# ----------------------------- монтаж -----------------------------
def main():
    if len(sys.argv) < 2:
        sys.exit("использование: python3 edit_akciya.py исходник.mp4")
    src = sys.argv[1]
    dur = float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src]).strip())
    n = int(round(dur * FPS))

    title, city = make_title(), make_city()
    card, rows = make_card()
    title_xy = ((W - title.width) // 2, 70)
    city_xy = ((W - city.width) // 2, title_xy[1] + title.height - 10)
    card_xy = ((W - card.width) // 2, H - card.height - 40)
    promo, pay = make_promo(), make_pay()
    promo_xy = (25, card_xy[1] - promo.height + 30)
    pay_xy = (W - pay.width - 25, card_xy[1] - pay.height + 40)

    rnd = random.Random(7)
    flakes = [(rnd.uniform(0, W), rnd.uniform(-H, H), rnd.uniform(3, 9), rnd.uniform(60, 160),
               rnd.uniform(0, 6.28)) for _ in range(70)]

    dec = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-i", src, "-vf",
         f"scale={W}:{H}:flags=lanczos,fps={FPS}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        stdout=subprocess.PIPE)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    enc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", "-i", src, "-map", "0:v", "-map", "1:a?",
         "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", OUT],
        stdin=subprocess.PIPE)

    def put(frame, layer, xy, t, start, dur_in=0.45, dy=0, scale_pop=False):
        k = (t - start) / dur_in
        if k <= 0:
            return
        e = ease_back(k) if scale_pop else ease_out(k)
        lay = layer
        if scale_pop and k < 1:
            s = max(0.05, e)
            lay = layer.resize((max(1, int(layer.width * s)), max(1, int(layer.height * s))), Image.LANCZOS)
        a = clamp(k * 1.6)
        if a < 1:
            lay = lay.copy()
            lay.putalpha(lay.split()[3].point(lambda v: int(v * a)))
        x = xy[0] + (layer.width - lay.width) // 2
        y = xy[1] + (layer.height - lay.height) // 2 + int(dy * (1 - ease_out(k)))
        frame.alpha_composite(lay, (x, y))

    i = 0
    while True:
        raw = dec.stdout.read(W * H * 3)
        if len(raw) < W * H * 3:
            break
        t = i / FPS
        frame = Image.frombytes("RGB", (W, H), raw).convert("RGBA")

        # снег
        snow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(snow)
        for (x0, y0, r, v, ph) in flakes:
            y = (y0 + v * t) % (H + 40) - 20
            x = x0 + 25 * math.sin(t * 1.3 + ph)
            sd.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 200))
        frame.alpha_composite(snow.filter(ImageFilter.GaussianBlur(1.2)))

        put(frame, title, title_xy, t, 0.15, 0.55, scale_pop=True)
        put(frame, city, city_xy, t, 0.55, 0.4, dy=-30)
        put(frame, card, card_xy, t, 0.9, 0.5, dy=120)
        put(frame, promo, promo_xy, t, 2.3, 0.5, scale_pop=True)
        put(frame, pay, pay_xy, t, 2.6, 0.5, scale_pop=True)
        for j, (r, rx, ry) in enumerate(rows):
            put(frame, r, (card_xy[0] + rx, card_xy[1] + ry), t, 1.25 + 0.15 * j, 0.35, dy=30)

        enc.stdin.write(frame.convert("RGB").tobytes())
        i += 1
    enc.stdin.close()
    enc.wait()
    dec.wait()
    print(f"{OUT}: {i} кадров")


if __name__ == "__main__":
    main()
