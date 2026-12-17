#!/usr/bin/env python3
"""Макет «девочка с игрушечным зубом» (assets/girl_tooth_template.jpg, 1200×1200):
фото, стеклянные плашки и иконки — как в оригинале, заменены только тексты (kz + ru),
добавлены ASYLBEK DENTAL, адрес, кнопка «Тегін консультацияға жазылыңыз» со стрелкой и предупреждение.

  python3 make_girl.py → out/girl_{square,post,story}_{kz,ru}.png
     square 1080×1080, post 1080×1350 (4:5), story 1080×1920 (9:16)
"""
import os

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from make_boy import mfont, fit, icon_pin, SS

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, "assets", "girl_tooth_template.jpg")
OUT = os.path.join(ROOT, "out")

NAVY = (5, 19, 62)        # заголовок
SUB = (24, 41, 64)        # подзаголовок
TITLE = (14, 46, 81)      # «Когда обратиться»
ROW = (26, 36, 58)        # пункты
BLUE = (37, 99, 190)      # кнопка, стрелка
HEART = (110, 160, 215)
GRAY = (95, 105, 120)
WHITE = (255, 255, 255)

TEXTS = {
    "kz": {
        "head": ["БАЛАЛАР ТІСІН", "ҰЙҚЫДА ЕМДЕУ"],
        "sub": ["Севоран газымен бала тыныш", "ұйықтайды, біз тісін емдейміз"],
        "title": "Неліктен Севоран:",
        "rows": [("Барлық тісті", "бір келуде емдеу"), ("Анестезиолог", "бақылауында"),
                 ("Маска арқылы,", "инесіз"), ("Қорқыныш пен", "стресссіз")],
        "bar": ["Жайлы орта, заманауи әдістер", "және балаға мұқият көзқарас"],
        "name": "ASYLBEK DENTAL",
        "addr": "Шымкент, Қожанов көшесі, 2/5",
        "cta": "Тегін консультацияға жазылыңыз",
        "disc": "Қарсы көрсетілім бар. Мамандар кеңесі қажет.",
    },
    "ru": {
        "head": ["ЛЕЧИМ ЗУБЫ", "ВО СНЕ"],
        "sub": ["Под Севораном ребёнок спокойно", "спит, а мы лечим зубы"],
        "title": "Почему Севоран:",
        "rows": [("Все зубы", "за один визит"), ("Под контролем", "анестезиолога"),
                 ("Через маску,", "без уколов"), ("Без страха", "и стресса")],
        "bar": ["Уютная атмосфера, современное", "оборудование и бережный подход"],
        "name": "ASYLBEK DENTAL",
        "addr": "Шымкент, ул. Кожанова, 2/5",
        "cta": "Запишитесь на бесплатную консультацию",
        "disc": "Есть противопоказания. Необходима консультация специалиста.",
    },
}

SHOW_DISC = False   # предупреждение о противопоказаниях (убрано по просьбе заказчика)

ROW_Y = [545, 643, 743, 842]   # центры пунктов в карточке


# ------------------------------ очистка шаблона ------------------------------
def erase(a, box, thr, grow, radius, blur):
    x0, y0, x1, y1 = box
    reg = a[y0:y1, x0:x1].astype(int)
    m = (reg.sum(2) < thr).astype(np.uint8) * 255
    m = cv2.dilate(m, np.ones((3, 3), np.uint8), iterations=grow)
    mask = np.zeros(a.shape[:2], np.uint8)
    mask[y0:y1, x0:x1] = m
    bgr = cv2.cvtColor(a, cv2.COLOR_RGB2BGR)
    fill = cv2.inpaint(bgr, mask, radius, cv2.INPAINT_TELEA)
    if blur:
        fill = cv2.GaussianBlur(fill, (0, 0), blur)
    soft = cv2.GaussianBlur(mask, (0, 0), 3).astype(float)[..., None] / 255
    soft = np.clip(soft * 1.8, 0, 1)
    out = bgr * (1 - soft) + fill * soft
    return cv2.cvtColor(out.clip(0, 255).astype(np.uint8), cv2.COLOR_BGR2RGB)


def clean_base():
    a = np.array(Image.open(SRC).convert("RGB"))
    a = erase(a, (65, 80, 805, 300), 450, 6, 15, 12)        # заголовок
    a = erase(a, (75, 305, 625, 402), 520, 4, 9, 6)         # подзаголовок
    # сердечко справа от подзаголовка (голубой контур)
    x0, y0, x1, y1 = 625, 330, 695, 400
    reg = a[y0:y1, x0:x1].astype(int)
    hm = ((reg[..., 2] - reg[..., 0]) > 35).astype(np.uint8) * 255
    hm = cv2.dilate(hm, np.ones((3, 3), np.uint8), iterations=4)
    mask = np.zeros(a.shape[:2], np.uint8)
    mask[y0:y1, x0:x1] = hm
    a = cv2.cvtColor(cv2.inpaint(cv2.cvtColor(a, cv2.COLOR_RGB2BGR), mask, 9, cv2.INPAINT_TELEA), cv2.COLOR_BGR2RGB)
    a = erase(a, (105, 432, 455, 488), 450, 3, 5, 0)        # «Когда обратиться:»
    a = erase(a, (205, 505, 575, 885), 520, 3, 5, 0)        # 4 пункта
    a = erase(a, (205, 1030, 785, 1112), 520, 3, 5, 0)      # текст нижней плашки
    return Image.fromarray(a)


# ------------------------------ холст и расширение фона ------------------------------
def extend(photo, W, H, py):
    """Фото 1200×1200 на холсте W×H с y=py; поля сверху/снизу — размытое зеркало фото, светлеющее к краю."""
    canvas = np.zeros((H, W, 3), float)
    p = np.array(photo).astype(float)
    canvas[py:py + 1200] = p
    tint = np.array([236, 243, 250], float)
    if py > 0:
        band = p[:py][::-1]
        blur = cv2.GaussianBlur(band, (0, 0), 28)
        k = np.linspace(1, 0.15, py)[::-1][:, None, None]   # у края — почти светлый фон
        canvas[:py] = blur * k + tint * (1 - k)
    bot = H - py - 1200
    if bot > 0:
        band = p[-bot:][::-1] if bot <= 1200 else np.concatenate([p[::-1]] * 2)[:bot]
        blur = cv2.GaussianBlur(band, (0, 0), 28)
        k = np.linspace(1, 0.1, bot)[:, None, None]
        canvas[py + 1200:] = blur * k + tint * (1 - k)
    # мягкий шов: размытие фото у границ
    img = canvas.clip(0, 255).astype(np.uint8)
    soft = cv2.GaussianBlur(img, (0, 0), 14).astype(float)
    wmap = np.zeros((H, 1, 1))
    for edge, on in ((py, py > 0), (py + 1200, bot > 0)):
        if on:
            for dy in range(-40, 41):
                y = edge + dy
                if 0 <= y < H:
                    wmap[y] = max(wmap[y, 0, 0], 1 - abs(dy) / 40)
    img = (img * (1 - wmap) + soft * wmap).clip(0, 255).astype(np.uint8)
    return Image.fromarray(img).convert("RGBA")


def layer(size):
    return Image.new("RGBA", (size[0] * SS, size[1] * SS), (0, 0, 0, 0))


def put(base, lay):
    base.alpha_composite(lay.resize(base.size, Image.LANCZOS))


def heart(d, cx, cy, s, col, w):
    pts = []
    for i in range(121):
        t = i / 120 * 2 * np.pi
        x = 16 * np.sin(t) ** 3
        y = 13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t)
        pts.append((cx + x * s / 32, cy - y * s / 32))
    d.line(pts, fill=col, width=w, joint="curve")


# ------------------------------ отрисовка ------------------------------
def draw_main(img, t, oy):
    """Тексты на местах оригинала; oy — сдвиг фото по вертикали на холсте."""
    lay = layer(img.size)
    d = ImageDraw.Draw(lay)
    S = lambda v: v * SS
    # заголовок: одна высота для обеих строк, ширина ≤ 720
    hs = min(fit(s, lambda z: mfont(z, "Black"), S(112), S(720)) for s in t["head"])
    hf = mfont(hs, "Black")
    d.text((S(80), S(oy + 197)), t["head"][0], font=hf, fill=NAVY, anchor="ls")
    d.text((S(80), S(oy + 290)), t["head"][1], font=hf, fill=NAVY, anchor="ls")
    # подзаголовок + сердечко
    ss = min(fit(s, lambda z: mfont(z, "Medium"), S(34), S(540)) for s in t["sub"])
    sf = mfont(ss, "Medium")
    d.text((S(86), S(oy + 341)), t["sub"][0], font=sf, fill=SUB, anchor="ls")
    d.text((S(86), S(oy + 385)), t["sub"][1], font=sf, fill=SUB, anchor="ls")
    w2 = d.textlength(t["sub"][1], font=sf) / SS
    heart(d, S(86 + w2 + 40), S(oy + 368), S(44), HEART, S(3))
    # заголовок карточки
    tf = mfont(fit(t["title"], lambda z: mfont(z, "Bold"), S(32), S(330)), "Bold")
    d.text((S(117), S(oy + 470)), t["title"], font=tf, fill=TITLE, anchor="ls")
    # пункты
    rs = min(fit(s, lambda z: mfont(z, "Medium"), S(27), S(345)) for r in t["rows"] for s in r)
    rf = mfont(rs, "Medium")
    for cy, (l1, l2) in zip(ROW_Y, t["rows"]):
        d.text((S(215), S(oy + cy - 4)), l1, font=rf, fill=ROW, anchor="ls")
        d.text((S(215), S(oy + cy + 29)), l2, font=rf, fill=ROW, anchor="ls")
    put(img, lay)


def draw_bar_text(img, lines, oy, bold_first=False):
    lay = layer(img.size)
    d = ImageDraw.Draw(lay)
    bs = min(fit(s, lambda z: mfont(z, "Medium"), 27 * SS, 560 * SS) for s in lines)
    f1 = mfont(bs + (3 * SS if bold_first else 0), "ExtraBold" if bold_first else "Medium")
    f2 = mfont(bs, "Medium")
    d.text((214 * SS, (oy + 1064) * SS), lines[0], font=f1, fill=NAVY if bold_first else ROW, anchor="ls")
    d.text((214 * SS, (oy + 1099) * SS), lines[1], font=f2, fill=ROW, anchor="ls")
    put(img, lay)


def cta_pill(img, t, cx, y0, h, max_w, arrow_in=False):
    """Синяя кнопка. arrow_in — стрелка в кружке справа внутри кнопки; иначе стрелка рисуется отдельно."""
    lay = layer(img.size)
    d = ImageDraw.Draw(lay)
    extra = h if arrow_in else 0
    size = fit(t["cta"], lambda z: mfont(z, "Bold"), int(h * 0.4) * SS, (max_w - 80 - extra) * SS)
    f = mfont(size, "Bold")
    tw = d.textlength(t["cta"], font=f) / SS
    pw = tw + 80 + extra
    x0 = cx - pw / 2
    x1 = x0 + pw
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((x0, y0 + 8, x1, y0 + h + 8), h // 2, fill=(10, 40, 100, 80))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(12)))
    d.rounded_rectangle((x0 * SS, y0 * SS, x1 * SS, (y0 + h) * SS), h // 2 * SS, fill=BLUE)
    d.text(((x0 + 40 + tw / 2) * SS, (y0 + h / 2) * SS), t["cta"], font=f, fill=WHITE, anchor="mm")
    if arrow_in:
        acx, acy, r = x1 - h / 2 - 2, y0 + h / 2, h / 2 - 9
        d.ellipse(((acx - r) * SS, (acy - r) * SS, (acx + r) * SS, (acy + r) * SS), fill=WHITE)
        arrow(d, acx, acy - r * 0.55, acy + r * 0.55, r * 0.45, BLUE, 5)
    put(img, lay)


def arrow(d, cx, ya, yb, hw, col, w):
    d.line([(cx * SS, ya * SS), (cx * SS, (yb - 2) * SS)], fill=col, width=w * SS)
    d.line([((cx - hw) * SS, (yb - hw) * SS), (cx * SS, yb * SS), ((cx + hw) * SS, (yb - hw) * SS)],
           fill=col, width=w * SS, joint="curve")
    r = w / 2
    for px, py in ((cx, ya), (cx - hw, yb - hw), (cx + hw, yb - hw), (cx, yb)):
        d.ellipse(((px - r) * SS, (py - r) * SS, (px + r) * SS, (py + r) * SS), fill=col)


def draw_arrow(img, cx, ya, length):
    lay = layer(img.size)
    d = ImageDraw.Draw(lay)
    for col, w in ((WHITE, 20), (BLUE, 11)):
        arrow(d, cx, ya, ya + length, length * 0.42, col, w)
    put(img, lay)


def name_addr(img, t, x, y, size=1.0, center=False):
    lay = layer(img.size)
    d = ImageDraw.Draw(lay)
    nf = mfont(int(38 * size) * SS, "ExtraBold")
    af = mfont(int(28 * size) * SS, "Medium")
    aw = d.textlength(t["addr"], font=af) / SS
    if center:
        d.text((x * SS, y * SS), t["name"], font=nf, fill=NAVY, anchor="ms")
        ax = x - (aw + 34 * size) / 2
    else:
        d.text((x * SS, y * SS), t["name"], font=nf, fill=NAVY, anchor="ls")
        ax = x
    yy = y + 44 * size
    icon_pin(d, (ax + 11 * size) * SS, (yy - 10 * size) * SS, 24 * size * SS, BLUE, 4 * SS)
    d.text(((ax + 34 * size) * SS, yy * SS), t["addr"], font=af, fill=SUB, anchor="ls")
    put(img, lay)


def disclaimer(img, t, x, y, size, center=False, max_w=1040):
    if not SHOW_DISC:
        return
    lay = layer(img.size)
    d = ImageDraw.Draw(lay)
    f = mfont(fit(t["disc"], lambda z: mfont(z, "Medium"), size * SS, max_w * SS), "Medium")
    pos = (x * SS, y * SS)
    anchor = "ms" if center else "ls"
    d.text(pos, t["disc"], font=f, fill=(255, 255, 255, 200), anchor=anchor, stroke_width=2 * SS,
           stroke_fill=(255, 255, 255, 120))
    d.text(pos, t["disc"], font=f, fill=GRAY, anchor=anchor)
    put(img, lay)


def make(base, lang, fmt):
    t = TEXTS[lang]
    if fmt == "square":
        img = base.convert("RGBA")
        draw_main(img, t, 0)
        # нижняя плашка: название и адрес клиники
        draw_bar_text(img, [t["name"], t["addr"]], 0, bold_first=True)
        cta_pill(img, t, 435, 918, 76, 720, arrow_in=True)
        disclaimer(img, t, 80, 1165, 24, max_w=720)
        size = (1080, 1080)
    elif fmt == "post":
        img = extend(base, 1200, 1500, 0)
        draw_main(img, t, 0)
        draw_bar_text(img, t["bar"], 0)
        name_addr(img, t, 600, 1218, 1.0, center=True)
        cta_pill(img, t, 600, 1290, 84, 900)
        draw_arrow(img, 600, 1390, 52)
        disclaimer(img, t, 600, 1478, 22, center=True)
        size = (1080, 1350)
    else:   # story
        oy = 380
        img = extend(base, 1200, 2133, oy)
        draw_main(img, t, oy)
        draw_bar_text(img, t["bar"], oy)
        name_addr(img, t, 600, oy + 1262, 1.1, center=True)
        cta_pill(img, t, 600, oy + 1350, 96, 980)
        draw_arrow(img, 600, oy + 1466, 74)
        disclaimer(img, t, 600, oy + 1610, 24, center=True)
        size = (1080, 1920)
    path = os.path.join(OUT, f"girl_{fmt}_{lang}.png")
    img.convert("RGB").resize(size, Image.LANCZOS).save(path, optimize=True)
    print("Готово:", path)


def main():
    os.makedirs(OUT, exist_ok=True)
    base = clean_base()
    for lang in TEXTS:
        for fmt in ("square", "post", "story"):
            make(base, lang, fmt)


if __name__ == "__main__":
    main()
