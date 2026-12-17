#!/usr/bin/env python3
"""Рекламный ролик «Тіс импланттау» для таргета — ASYLBEK DENTAL, Шымкент.

Формат: 1080x1920 (9:16), 30 fps, 16 секунд, H.264 + AAC. Язык — казахский.
Запуск:  python3 make_implant.py      → out/implant_target.mp4
Превью:  python3 make_implant.py preview 1.5 6.5 10 14

Тексты, цвета и контакты меняются в блоке НАСТРОЙКИ ниже.
"""
import math
import os
import subprocess
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ============================ НАСТРОЙКИ ============================
CLINIC_NAME = "ASYLBEK DENTAL"
CLINIC_ADDRESS = "Шымкент қ., Қожанов к-сі, 2/5"
CLINIC_PHONE = ""       # например "+7 700 000 00 00" — пусто = не показывать

HOOK = ["Тісіңіз", "түсіп қалды ма?"]
HEADLINE = ["Тіс импланттау", "өз тісіңіздей"]
SUBLINE = "Берік, әдемі әрі табиғи"
BENEFITS_TITLE = "Неге біз?"
BENEFITS = [
    "Тегін кеңес және диагностика",
    "Сапалы импланттар, кепілдік",
    "Тәжірибелі хирург-имплантолог",
]
CTA_TITLE = ["Кеңеске", "жазылыңыз"]
CTA_BUTTON = "ЖАЗЫЛУ"
CTA_NOTE = "Орын саны шектеулі"
LBL_BEFORE, LBL_AFTER = "ДЕЙІН", "КЕЙІН"

MUSIC = True            # фоновая музыка (сгенерированная, без авторских прав)
# ===================================================================

W, H, FPS, DUR = 1080, 1920, 30, 16.0
ROOT = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(ROOT, "fonts", "Geologica.ttf")
OUT_DIR = os.path.join(ROOT, "out")

NAVY = (16, 37, 66)
TEAL = (20, 184, 166)
TEAL_DARK = (13, 148, 136)
CORAL = (255, 99, 82)
WHITE = (255, 255, 255)
BG_TOP = (224, 246, 243)
BG_BOT = (255, 255, 255)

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


_fonts = {}


def font(size, weight="Bold"):
    key = (size, weight)
    if key not in _fonts:
        f = ImageFont.truetype(FONT, size)
        f.set_variation_by_name(weight)
        _fonts[key] = f
    return _fonts[key]


_text_cache = {}


def text_img(text, size, color, weight="Bold"):
    key = (text, size, color, weight)
    if key not in _text_cache:
        f = font(size, weight)
        l, _, r, _ = f.getbbox(text)
        asc, desc = f.getmetrics()
        img = Image.new("RGBA", (r - l + 8, asc + desc + 8), (0, 0, 0, 0))
        ImageDraw.Draw(img).text((4 - l, 4), text, font=f, fill=color)
        _text_cache[key] = img
    return _text_cache[key]


def wrap(text, size, max_w, weight="Bold"):
    f = font(size, weight)
    words, lines, cur = text.split(), [], ""
    for w in words:
        cand = (cur + " " + w).strip()
        if f.getlength(cand) <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def paste(canvas, img, x, y, alpha=1.0, scale=1.0, center=True):
    if alpha <= 0.001:
        return
    if abs(scale - 1) > 1e-3:
        nw, nh = max(1, int(img.width * scale)), max(1, int(img.height * scale))
        img = img.resize((nw, nh), Image.LANCZOS)
    if alpha < 0.999:
        img = img.copy()
        a = img.getchannel("A").point(lambda v: int(v * alpha))
        img.putalpha(a)
    if center:
        x, y = x - img.width // 2, y - img.height // 2
    canvas.alpha_composite(img, (int(x), int(y)))


def round_box(w, h, r, fill, shadow=True, ss=2):
    """Скруглённая плашка с мягкой тенью (суперсэмплинг для сглаживания)."""
    pad = 40 if shadow else 0
    img = Image.new("RGBA", ((w + 2 * pad) * ss, (h + 2 * pad) * ss), (0, 0, 0, 0))
    if shadow:
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle(
            (pad * ss, (pad + 14) * ss, (pad + w) * ss, (pad + h + 14) * ss), r * ss, fill=(16, 37, 66, 40))
        img = sh.filter(ImageFilter.GaussianBlur(18 * ss))
    ImageDraw.Draw(img).rounded_rectangle(
        (pad * ss, pad * ss, (pad + w) * ss, (pad + h) * ss), r * ss, fill=fill)
    return img.resize((w + 2 * pad, h + 2 * pad), Image.LANCZOS)


def in_out(t, t_in, t_out, d_in=0.45, d_out=0.3):
    """Возвращает (alpha, сдвиг_по_y) для появления/исчезновения элемента."""
    a_in = ease_out(prog(t, t_in, d_in))
    a_out = 1 - ease_in_out(prog(t, t_out, d_out))
    return a_in * a_out, (1 - a_in) * 60 - (1 - a_out) * 60


# --------------------------- background ----------------------------
def make_bg():
    g = np.linspace(0, 1, H)[:, None]
    top, bot = np.array(BG_TOP), np.array(BG_BOT)
    arr = (top * (1 - g) + bot * g)[:, None, :].repeat(W, axis=1).squeeze()
    arr = np.broadcast_to((top * (1 - g) + bot * g)[:, None, :], (H, W, 3))
    return Image.fromarray(arr.astype(np.uint8)).convert("RGBA")


BG = make_bg()
BLOBS = [(180, 380, 260, TEAL, 0.0), (900, 820, 200, CORAL, 1.7),
         (140, 1450, 180, TEAL, 3.1), (950, 1650, 240, TEAL, 4.4)]


def draw_blobs(canvas, t):
    layer = Image.new("RGBA", (W // 4, H // 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for x, y, r, c, ph in BLOBS:
        x += 40 * math.sin(t * 0.6 + ph)
        y += 50 * math.cos(t * 0.5 + ph)
        d.ellipse(((x - r) / 4, (y - r) / 4, (x + r) / 4, (y + r) / 4), fill=c + (38,))
    layer = layer.filter(ImageFilter.GaussianBlur(14)).resize((W, H), Image.BILINEAR)
    canvas.alpha_composite(layer)


def fit_size(text, size, max_w, weight="ExtraBold"):
    """Уменьшает кегль, пока строка не влезет в max_w."""
    while size > 30 and font(size, weight).getlength(text) > max_w:
        size -= 2
    return size


# ----------------------------- implant -----------------------------
SS = 2
TW, TH = 940, 560                       # область иллюстрации
GUM_Y = 330                             # верх десны
SLOTS = [130, 140, 160, 140, 130]       # ширины зубов, средний — отсутствует
GAP_I = 2
SLOT_GAP = 12


def slot_x():
    total = sum(SLOTS) + SLOT_GAP * (len(SLOTS) - 1)
    x, xs = (TW - total) / 2, []
    for w in SLOTS:
        xs.append(x)
        x += w + SLOT_GAP
    return xs


def tooth_shape(d, x, y, w, h, fill=(255, 255, 255, 255)):
    d.rounded_rectangle((x * SS, y * SS, (x + w) * SS, (y + h) * SS), radius=int(w / 2.4) * SS,
                        fill=fill, outline=(214, 226, 232, 255), width=3 * SS)
    d.rounded_rectangle(((x + w * 0.18) * SS, (y + h * 0.14) * SS, (x + w * 0.34) * SS, (y + h * 0.55) * SS),
                        radius=8 * SS, fill=(232, 244, 248, 255))


def draw_gum(d, alpha=255):
    d.rounded_rectangle((20 * SS, GUM_Y * SS, (TW - 20) * SS, (TH - 10) * SS), 70 * SS,
                        fill=(244, 150, 160, alpha))
    d.rounded_rectangle((40 * SS, (GUM_Y + 30) * SS, (TW - 40) * SS, (TH - 40) * SS), 55 * SS,
                        fill=(250, 176, 184, alpha))


def draw_screw(d, cx, top, phase):
    """Титановый имплант: абатмент + конусный винт с резьбой; phase — вращение."""
    # абатмент
    d.polygon([((cx - 30) * SS, (top + 60) * SS), ((cx - 22) * SS, top * SS),
               ((cx + 22) * SS, top * SS), ((cx + 30) * SS, (top + 60) * SS)], fill=(205, 214, 224, 255))
    d.rectangle(((cx - 40) * SS, (top + 58) * SS, (cx + 40) * SS, (top + 74) * SS), fill=(150, 162, 176, 255))
    # тело винта
    b0, b1 = top + 74, top + 74 + 190
    body = [((cx - 38) * SS, b0 * SS), ((cx + 38) * SS, b0 * SS), ((cx + 24) * SS, (b1 - 20) * SS),
            ((cx + 8) * SS, b1 * SS), ((cx - 8) * SS, b1 * SS), ((cx - 24) * SS, (b1 - 20) * SS)]
    d.polygon(body, fill=(168, 180, 194, 255))
    # резьба (смещается по фазе — эффект вкручивания)
    step = 24
    off = (phase % 1.0) * step
    y = b0 + off - step
    while y < b1 - 14:
        if y > b0 + 4:
            k = (y - b0) / (b1 - b0)
            half = 38 - 22 * k + 10
            d.line([((cx - half) * SS, (y + 7) * SS), ((cx + half) * SS, (y - 7) * SS)],
                   fill=(110, 124, 140, 255), width=6 * SS)
        y += step
    # блик
    d.line([((cx - 18) * SS, (b0 + 8) * SS), ((cx - 12) * SS, (b1 - 40) * SS)], fill=(225, 232, 240, 200),
           width=5 * SS)


def draw_implant(screw, crown, shine, pulse):
    """screw/crown/shine: 0..1 — прогресс этапов; pulse — время для мигающего кольца."""
    img = Image.new("RGBA", (TW * SS, TH * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    draw_gum(d)

    xs = slot_x()
    gx = xs[GAP_I] + SLOTS[GAP_I] / 2
    th = [190, 215, 230, 215, 190]

    # имплант: опускается сверху и вкручивается
    if screw > 0:
        final_top = GUM_Y - 70
        top = final_top - (1 - ease_out(screw)) * 420
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        draw_screw(ImageDraw.Draw(layer), gx, top, screw * 7)
        a = clamp(screw * 4)
        layer.putalpha(layer.getchannel("A").point(lambda v: int(v * a)))
        img.alpha_composite(layer)
        # десна поверх нижней части — «рентген»-эффект
        over = Image.new("RGBA", img.size, (0, 0, 0, 0))
        draw_gum(ImageDraw.Draw(over), 150)
        img.alpha_composite(over)

    d = ImageDraw.Draw(img)
    for i, (x, w) in enumerate(zip(xs, SLOTS)):
        if i == GAP_I:
            continue
        tooth_shape(d, x, GUM_Y + 40 - th[i], w, th[i])

    # мигающее кольцо на месте отсутствующего зуба
    if screw <= 0:
        k = 0.5 + 0.5 * math.sin(pulse * 2 * math.pi * 1.3)
        r = 70 + 12 * k
        cy = GUM_Y - 80
        d.ellipse(((gx - r) * SS, (cy - r) * SS, (gx + r) * SS, (cy + r) * SS),
                  outline=CORAL + (int(140 + 110 * k),), width=8 * SS)
        d.text((gx * SS, cy * SS), "?", font=font(90 * SS, "ExtraBold"), fill=CORAL + (255,), anchor="mm")

    # коронка падает сверху на абатмент
    if crown > 0:
        w, h = SLOTS[GAP_I], th[GAP_I]
        final_y = GUM_Y + 40 - h
        y = final_y - (1 - ease_back(crown)) * 380
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        tooth_shape(ImageDraw.Draw(layer), gx - w / 2, y, w, h)
        a = clamp(crown * 3)
        layer.putalpha(layer.getchannel("A").point(lambda v: int(v * a)))
        img.alpha_composite(layer)

    out = img.resize((TW, TH), Image.LANCZOS)
    if shine > 0:
        draw_sparkles(out, shine, gx)
    return out


def draw_sparkles(img, p, gx):
    d = ImageDraw.Draw(img)
    for (sx, sy, r, delay) in [(gx - 120, 110, 38, 0.0), (gx + 110, 70, 46, 0.15), (gx + 40, 300, 30, 0.3),
                               (160, 150, 28, 0.2), (780, 170, 30, 0.35)]:
        k = math.sin(math.pi * clamp((p - delay) / 0.7))
        if k <= 0:
            continue
        rr = r * k
        col = (255, 214, 102, int(255 * k))
        d.polygon([(sx, sy - rr), (sx + rr * 0.25, sy - rr * 0.25), (sx + rr, sy),
                   (sx + rr * 0.25, sy + rr * 0.25), (sx, sy + rr), (sx - rr * 0.25, sy + rr * 0.25),
                   (sx - rr, sy), (sx - rr * 0.25, sy - rr * 0.25)], fill=col)


# ------------------------------ scenes -----------------------------
T1, T2, T3, T4 = 0.0, 3.0, 8.5, 12.0
SCREW_T, CROWN_T, SHINE_T = (3.4, 1.6), (5.4, 0.7), (6.3, 1.0)
CARD_Y = 1080


def title_lines(canvas, lines, t, t_in, t_out, y0, size=104, color=NAVY, accent_idx=None, step=0.12):
    for i, line in enumerate(lines):
        col = TEAL_DARK if i == accent_idx else color
        a, dy = in_out(t, t_in + i * step, t_out)
        sz = fit_size(line, size, W - 120)
        im = text_img(line, sz, col, "ExtraBold")
        paste(canvas, im, W / 2, y0 + i * (size * 1.2) + dy, a)


def brand_tag(canvas, t):
    """Название клиники вверху кадра — весь ролик, кроме финала (там оно крупно)."""
    a = ease_out(prog(t, 0.0, 0.4)) * (1 - ease_in_out(prog(t, T4 - 0.3, 0.3)))
    if a <= 0:
        return
    im = text_img(CLINIC_NAME, 40, WHITE, "Bold")
    pill = round_box(im.width + 70, 78, 39, NAVY + (255,), shadow=False)
    paste(canvas, pill, W / 2, 170, a)
    paste(canvas, im, W / 2, 168, a)


def scene_implant(canvas, t):
    a, dy = in_out(t, 0.3, T3 - 0.35, 0.5, 0.35)
    if a <= 0:
        return
    screw = prog(t, *SCREW_T)
    crown = prog(t, *CROWN_T)
    shine = prog(t, *SHINE_T)
    card = round_box(TW + 40, TH + 40, 60, (255, 255, 255, 255))
    paste(canvas, card, W / 2, CARD_Y + dy, a)
    paste(canvas, draw_implant(screw, crown, shine, t), W / 2, CARD_Y + dy, a)
    after = t >= CROWN_T[0] + CROWN_T[1]
    lbl, col = (LBL_AFTER, TEAL) if after else (LBL_BEFORE, CORAL)
    im = text_img(lbl, 36, WHITE, "ExtraBold")
    badge = round_box(im.width + 70, 70, 35, col + (255,), shadow=False)
    by = CARD_Y + TH / 2 + 20
    paste(canvas, badge, W / 2, by + dy, a)
    paste(canvas, im, W / 2, by - 2 + dy, a)


def scene1(canvas, t):
    title_lines(canvas, HOOK, t, 0.1, T2 - 0.3, 440, size=112, accent_idx=1)


def scene2(canvas, t):
    title_lines(canvas, HEADLINE, t, T2, T3 - 0.35, 440, size=100, accent_idx=1)
    a, dy = in_out(t, T2 + 0.5, T3 - 0.35)
    paste(canvas, text_img(SUBLINE, 44, NAVY, "Medium"), W / 2, 1500 + dy, a)


def scene3(canvas, t):
    a, dy = in_out(t, T3, T4 - 0.3)
    paste(canvas, text_img(BENEFITS_TITLE, 96, NAVY, "ExtraBold"), W / 2, 440 + dy, a)
    y = 640
    for i, b in enumerate(BENEFITS):
        st = T3 + 0.35 + i * 0.4
        p = ease_out(prog(t, st, 0.5))
        out = 1 - ease_in_out(prog(t, T4 - 0.3, 0.3))
        al = p * out
        x_off = (1 - p) * 500
        lines = wrap(b, 46, 640, "SemiBold")
        ch = max(190, 70 + len(lines) * 60)
        card = round_box(900, ch, 40, (255, 255, 255, 255))
        cx = W / 2 + x_off
        paste(canvas, card, cx, y + ch / 2, al)
        circ = round_box(96, 96, 48, TEAL + (255,), shadow=False)
        paste(canvas, circ, cx - 450 + 100, y + ch / 2, al)
        chk = Image.new("RGBA", (96 * 2, 96 * 2), (0, 0, 0, 0))
        ImageDraw.Draw(chk).line([(50, 100), (82, 132), (144, 66)], fill=WHITE, width=16, joint="curve")
        paste(canvas, chk.resize((96, 96), Image.LANCZOS), cx - 450 + 100, y + ch / 2, al)
        ty = y + ch / 2 - (len(lines) * 60) / 2 - 6
        for j, ln in enumerate(lines):
            im = text_img(ln, 46, NAVY, "SemiBold")
            paste(canvas, im, cx - 450 + 180, ty + j * 60, al, center=False)
        y += ch + 50


def pin_icon(size, color):
    s = 4
    img = Image.new("RGBA", (size * s, int(size * 1.3) * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    r = size * s / 2
    d.ellipse((0, 0, 2 * r, 2 * r), fill=color)
    d.polygon([(r * 0.28, r * 1.45), (r * 1.72, r * 1.45), (r, img.height)], fill=color)
    d.ellipse((r * 0.58, r * 0.58, r * 1.42, r * 1.42), fill=WHITE)
    return img.resize((size, int(size * 1.3)), Image.LANCZOS)


def scene4(canvas, t):
    title_lines(canvas, CTA_TITLE, t, T4, DUR + 1, 330, size=104, accent_idx=1)
    # кнопка с пульсацией
    p = ease_back(prog(t, T4 + 0.4, 0.6))
    if p > 0:
        pulse = 1 + 0.04 * math.sin((t - T4) * 2 * math.pi * 1.6) * prog(t, T4 + 1.0, 0.3)
        btn = round_box(720, 160, 80, CORAL + (255,))
        paste(canvas, btn, W / 2, 720, clamp(p), p * pulse)
        paste(canvas, text_img(CTA_BUTTON, 62, WHITE, "ExtraBold"), W / 2, 716, clamp(p), p * pulse)
    a, dy = in_out(t, T4 + 0.7, DUR + 1)
    paste(canvas, text_img(CTA_NOTE, 42, NAVY, "Medium"), W / 2, 880 + dy, a)

    # карточка клиники: название + адрес
    a2, dy2 = in_out(t, T4 + 1.0, DUR + 1, 0.5)
    if a2 > 0:
        ch = 420 if CLINIC_PHONE else 340
        card = round_box(940, ch, 50, (255, 255, 255, 255))
        cy = 1240
        paste(canvas, card, W / 2, cy + dy2, a2)
        name = text_img(CLINIC_NAME, fit_size(CLINIC_NAME, 84, 840), NAVY, "Black")
        paste(canvas, name, W / 2, cy - ch / 2 + 95 + dy2, a2)
        paste(canvas, text_img("стоматология", 38, TEAL_DARK, "SemiBold"), W / 2, cy - ch / 2 + 165 + dy2, a2)
        addr_sz = fit_size(CLINIC_ADDRESS, 46, 760, "Bold")
        addr = text_img(CLINIC_ADDRESS, addr_sz, NAVY, "Bold")
        pin = pin_icon(46, CORAL + (255,))
        total = pin.width + 18 + addr.width
        ax = W / 2 - total / 2
        ay = cy - ch / 2 + 255 + dy2
        paste(canvas, pin, ax + pin.width / 2, ay, a2)
        paste(canvas, addr, ax + pin.width + 18 + addr.width / 2, ay, a2)
        if CLINIC_PHONE:
            paste(canvas, text_img(CLINIC_PHONE, 50, TEAL_DARK, "Bold"), W / 2, ay + 80, a2)

    # стрелка вниз (на кнопку рекламы)
    a3 = ease_out(prog(t, T4 + 1.4, 0.5))
    if a3 > 0:
        bounce = 18 * math.sin((t - T4) * 2 * math.pi * 1.2)
        arr = Image.new("RGBA", (240, 240), (0, 0, 0, 0))
        ImageDraw.Draw(arr).line([(40, 80), (120, 160), (200, 80)], fill=TEAL + (255,), width=26, joint="curve")
        paste(canvas, arr.resize((120, 120), Image.LANCZOS), W / 2, 1560 + bounce, a3)


def render_frame(t):
    c = BG.copy()
    draw_blobs(c, t)
    brand_tag(c, t)
    if t < T2:
        scene1(c, t)
    if T2 - 0.1 <= t < T3:
        scene2(c, t)
    if t < T3:
        scene_implant(c, t)
    if T3 - 0.05 <= t < T4:
        scene3(c, t)
    if t >= T4 - 0.05:
        scene4(c, t)
    return c.convert("RGB")


# ------------------------------ music ------------------------------
def make_music(path, sr=44100):
    n = int(DUR * sr)
    tt = np.arange(n) / sr
    out = np.zeros(n)
    bpm = 112
    beat = 60 / bpm
    # аккорды: C – Am – F – G (по 2 такта)
    chords = [[261.63, 329.63, 392.0], [220.0, 261.63, 329.63], [174.61, 220.0, 261.63], [196.0, 246.94, 293.66]]
    bar = beat * 4
    for k in range(int(DUR / (bar * 2)) + 1):
        ch = chords[k % 4]
        s0, s1 = int(k * bar * 2 * sr), min(n, int((k + 1) * bar * 2 * sr))
        if s0 >= n:
            break
        seg = tt[s0:s1] - tt[s0]
        env = np.minimum(1, seg / 0.3) * np.minimum(1, (seg[-1] - seg + 1e-3) / 0.3)
        for f in ch:
            out[s0:s1] += 0.06 * env * (np.sin(2 * np.pi * f * seg) + 0.3 * np.sin(2 * np.pi * f * 2 * seg))
        # арпеджио восьмыми
        for e in range(16):
            f = ch[e % 3] * 2
            a0 = s0 + int(e * beat / 2 * sr)
            a1 = min(n, a0 + int(0.25 * sr))
            if a0 >= n:
                break
            s = tt[a0:a1] - tt[a0]
            out[a0:a1] += 0.05 * np.exp(-s * 12) * np.sin(2 * np.pi * f * s)
    # бочка и хэт
    for b in range(int(DUR / beat) + 1):
        a0 = int(b * beat * sr)
        if a0 >= n:
            break
        a1 = min(n, a0 + int(0.25 * sr))
        s = tt[a0:a1] - tt[a0]
        out[a0:a1] += 0.35 * np.exp(-s * 18) * np.sin(2 * np.pi * (50 + 80 * np.exp(-s * 30)) * s)
        h0 = a0 + int(beat / 2 * sr)
        h1 = min(n, h0 + int(0.05 * sr))
        if h0 < n:
            out[h0:h1] += 0.04 * np.random.randn(h1 - h0) * np.exp(-np.arange(h1 - h0) / sr * 80)
    # «вжух» на сменах сцен
    for ts in (T2, T3, T4):
        a0, a1 = int((ts - 0.3) * sr), int((ts + 0.1) * sr)
        s = np.linspace(0, 1, a1 - a0)
        noise = np.convolve(np.random.randn(a1 - a0), np.ones(30) / 30, "same")
        out[a0:a1] += 0.25 * noise * np.sin(np.pi * s) ** 2
    # «дзинь» — коронка встала на место
    a0 = int((CROWN_T[0] + CROWN_T[1] * 0.6) * sr)
    s = np.arange(min(n - a0, int(1.2 * sr))) / sr
    out[a0:a0 + len(s)] += 0.3 * np.exp(-s * 4) * (np.sin(2 * np.pi * 1568 * s) + 0.5 * np.sin(2 * np.pi * 2349 * s))
    # затухание в конце
    fade = int(1.0 * sr)
    out[-fade:] *= np.linspace(1, 0, fade)
    out /= np.max(np.abs(out)) + 1e-9
    out *= 0.7
    pcm = (out * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


# ------------------------------ render -----------------------------
def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    out = os.path.join(OUT_DIR, "implant_target.mp4")
    audio = os.path.join(OUT_DIR, "music_implant.wav")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if MUSIC:
        np.random.seed(7)
        make_music(audio)
        cmd += ["-i", audio, "-c:a", "aac", "-b:a", "160k", "-shortest"]
    cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    total = int(DUR * FPS)
    for i in range(total):
        proc.stdin.write(render_frame(i / FPS).tobytes())
        if i % 60 == 0:
            print(f"кадр {i}/{total}")
    proc.stdin.close()
    proc.wait()
    if MUSIC and os.path.exists(audio):
        os.remove(audio)
    print("Готово:", out)


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "preview":
        os.makedirs(OUT_DIR, exist_ok=True)
        for ts in map(float, sys.argv[2:]):
            render_frame(ts).save(os.path.join(OUT_DIR, f"preview_implant_{ts:.1f}.png"))
    else:
        main()
