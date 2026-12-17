#!/usr/bin/env python3
"""Рекламный ролик «Тіс импланттау» из двух исходников — ASYLBEK DENTAL, Шымкент.

1-й исходник: съёмка операции (берём только кадры установки импланта, звук выключен).
2-й исходник: 3D-анимация импланта.
Сверху — анимированные заголовки и субтитры на казахском, вспышки на склейках,
финальная карточка с кнопкой и адресом. Музыка синтезируется скриптом.

Запуск:
    python3 make_implant_reel.py операция.mp4 анимация.mp4      → out/implant_reel.mp4
    python3 make_implant_reel.py операция.mp4 анимация.mp4 preview 1 5 12 25
"""
import math
import os
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ============================ НАСТРОЙКИ ============================
CLINIC_NAME = "ASYLBEK DENTAL"
CLINIC_ADDRESS = "Шымкент қ., Қожанов к-сі, 2/5"
CLINIC_PHONE = ""       # например "+7 700 000 00 00" — пусто = не показывать

# Планы: (источник 'a' | 'b', начало в исходнике, длительность в исходнике, скорость)
SHOTS = [
    ("a", 6.0, 4.0, 1.0),     # бор в полости рта
    ("a", 14.0, 3.0, 1.0),    # имплант на наконечнике
    ("a", 22.4, 3.5, 1.0),    # вкручивание ключом
    ("b", 0.0, 15.0, 1.25),   # 3D-анимация импланта (ускорена)
]
END_DUR = 4.5                 # финальная карточка

HOOK = ["Тісіңіз", "түсіп қалды ма?"]
# Субтитры: (время в ролике, текст, акцент-цвет)
CAPTIONS = [
    (0.0, "Шешімі бар!", False),
    (1.9, "Тіс импланттау", True),
    (4.0, "Сапалы импланттар", False),
    (7.0, "Тәжірибелі хирург", False),
    (10.5, "Имплант сүйекпен бірігеді", False),
    (14.5, "Табиғи тістей берік", True),
    (18.5, "Ұзақ жылдар қызмет етеді", False),
]
CTA_TITLE = ["Кеңеске", "жазылыңыз"]
CTA_BUTTON = "ЖАЗЫЛУ"
CTA_NOTE = "Орын саны шектеулі"

MUSIC = True
MUSIC_STYLE = "house"   # "house" — энергичная (120 BPM), "soft" — первая, спокойная
# ===================================================================

W, H, FPS = 1080, 1920, 30
ROOT = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(ROOT, "fonts", "Geologica.ttf")
OUT_DIR = os.path.join(ROOT, "out")

NAVY = (16, 37, 66)
TEAL = (20, 184, 166)
TEAL_DARK = (13, 148, 136)
CORAL = (255, 99, 82)
YELLOW = (255, 214, 102)
WHITE = (255, 255, 255)

CAP_Y = 1494          # центр плашки субтитров — закрывает «вшитые» субтитры исходника 1
CAP_MIN_W, CAP_H = 820, 160

# границы планов в ролике
CUTS = [0.0]
for _, _, d, sp in SHOTS:
    CUTS.append(CUTS[-1] + d / sp)
END_T = CUTS[-1]
DUR = END_T + END_DUR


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


def fit_size(text, size, max_w, weight="ExtraBold"):
    while size > 30 and font(size, weight).getlength(text) > max_w:
        size -= 2
    return size


_text_cache = {}


def text_img(text, size, color, weight="Bold", shadow=False):
    """Текст; shadow=True — тёмная обводка и тень для читаемости поверх видео."""
    key = (text, size, color, weight, shadow)
    if key not in _text_cache:
        f = font(size, weight)
        l, _, r, _ = f.getbbox(text)
        asc, desc = f.getmetrics()
        pad = 30 if shadow else 4
        img = Image.new("RGBA", (r - l + 2 * pad, asc + desc + 2 * pad), (0, 0, 0, 0))
        if shadow:
            sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
            ImageDraw.Draw(sh).text((pad - l, pad + 6), text, font=f, fill=(0, 0, 0, 200),
                                    stroke_width=8, stroke_fill=(0, 0, 0, 200))
            img = sh.filter(ImageFilter.GaussianBlur(10))
            ImageDraw.Draw(img).text((pad - l, pad), text, font=f, fill=color,
                                     stroke_width=5, stroke_fill=NAVY + (255,))
        else:
            ImageDraw.Draw(img).text((pad - l, pad), text, font=f, fill=color)
        _text_cache[key] = img
    return _text_cache[key]


def paste(canvas, img, x, y, alpha=1.0, scale=1.0, center=True):
    if alpha <= 0.001 or scale <= 0.01:
        return
    if abs(scale - 1) > 1e-3:
        img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.LANCZOS)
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
            (pad * ss, (pad + 14) * ss, (pad + w) * ss, (pad + h + 14) * ss), r * ss, fill=(0, 0, 0, 90))
        img = sh.filter(ImageFilter.GaussianBlur(18 * ss))
    ImageDraw.Draw(img).rounded_rectangle((pad * ss, pad * ss, (pad + w) * ss, (pad + h) * ss), r * ss, fill=fill)
    out = img.resize((w + 2 * pad, h + 2 * pad), Image.LANCZOS)
    _box_cache[key] = out
    return out


# ------------------------------ video ------------------------------
def read_shot(path, start, dur, speed):
    """Кадры плана: 30 fps, 720x1280 (масштаб/зум делаем сами), без звука."""
    vf = f"setpts=PTS/{speed},fps={FPS}" if speed != 1 else f"fps={FPS}"
    cmd = ["ffmpeg", "-v", "error", "-ss", str(start), "-t", str(dur), "-i", path,
           "-vf", vf + ",scale=720:1280", "-an", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    n = len(raw) // (720 * 1280 * 3)
    return [Image.frombuffer("RGB", (720, 1280), raw[i * 2764800:(i + 1) * 2764800]) for i in range(n)]


def zoom_frame(img, z, cy=0.5, fixed=None):
    """Кроп с зумом z (>=1) и масштаб до 1080x1920.
    fixed — доля высоты, которая остаётся на месте (строка вшитых субтитров)."""
    w, h = img.size
    cw, ch = w / z, h / z
    x0 = (w - cw) / 2
    y0 = fixed * (h - ch) if fixed is not None else clamp(cy * h - ch / 2, 0, h - ch)
    return img.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + ch))


# ------------------------------ overlays ---------------------------
def caption_at(t):
    cur = None
    for i, (ts, txt, acc) in enumerate(CAPTIONS):
        if t >= ts:
            cur = (i, ts, txt, acc)
    return cur


def draw_caption(c, t):
    if t >= END_T - 0.15:
        return
    cap = caption_at(t)
    if not cap:
        return
    i, ts, txt, acc = cap
    p = ease_back(prog(t, ts, 0.35))
    size = fit_size(txt, 64, 900, "ExtraBold")
    im = text_img(txt, size, WHITE if acc else NAVY, "ExtraBold")
    bw = max(CAP_MIN_W, im.width + 90)
    box = round_box(bw, CAP_H, 40, (TEAL_DARK if acc else WHITE) + (255,))
    # плашка всегда на месте (закрывает вшитые субтитры), «прыгает» при смене текста
    sc = 0.95 + 0.05 * p
    paste(c, box, W / 2, CAP_Y, 1.0, sc)
    paste(c, im, W / 2, CAP_Y - 4, clamp(p * 1.5), sc)


def draw_hook(c, t):
    for i, line in enumerate(HOOK):
        st = 0.1 + i * 0.25
        p = ease_back(prog(t, st, 0.45))
        out = 1 - ease_in_out(prog(t, CUTS[1] - 0.35, 0.3))
        a = clamp(p * 1.5) * out
        sz = fit_size(line, 120 if i == 0 else 108, W - 100)
        im = text_img(line, sz, WHITE if i == 0 else YELLOW, "Black", shadow=True)
        paste(c, im, W / 2, 620 + i * 140, a, 0.6 + 0.4 * p)


def draw_brand(c, t):
    """Название клиники на 3D-анимации (в исходнике 1 логотип уже есть)."""
    a = ease_out(prog(t, CUTS[3], 0.4)) * (1 - ease_in_out(prog(t, END_T - 0.2, 0.2)))
    if a <= 0:
        return
    im = text_img(CLINIC_NAME, 40, WHITE, "Bold")
    pill = round_box(im.width + 70, 78, 39, NAVY + (255,), shadow=False)
    paste(c, pill, W / 2, 170, a)
    paste(c, im, W / 2, 168, a)


def draw_flash(c, t):
    for ct in CUTS[1:]:
        d = t - ct
        if -0.02 <= d < 0.25:
            k = 1 - d / 0.25
            c.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(200 * k * k))))


def pin_icon(size, color):
    s = 4
    img = Image.new("RGBA", (size * s, int(size * 1.3) * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    r = size * s / 2
    d.ellipse((0, 0, 2 * r, 2 * r), fill=color)
    d.polygon([(r * 0.28, r * 1.45), (r * 1.72, r * 1.45), (r, img.height)], fill=color)
    d.ellipse((r * 0.58, r * 0.58, r * 1.42, r * 1.42), fill=WHITE)
    return img.resize((size, int(size * 1.3)), Image.LANCZOS)


def draw_end(c, t):
    T4 = END_T
    for i, line in enumerate(CTA_TITLE):
        p = ease_back(prog(t, T4 + 0.1 + i * 0.15, 0.45))
        im = text_img(line, 110, WHITE if i == 0 else YELLOW, "Black", shadow=True)
        paste(c, im, W / 2, 380 + i * 135, clamp(p * 1.5), 0.6 + 0.4 * p)
    p = ease_back(prog(t, T4 + 0.5, 0.6))
    if p > 0:
        pulse = 1 + 0.045 * math.sin((t - T4) * 2 * math.pi * 1.6) * prog(t, T4 + 1.1, 0.3)
        paste(c, round_box(720, 160, 80, CORAL + (255,)), W / 2, 760, clamp(p), p * pulse)
        paste(c, text_img(CTA_BUTTON, 62, WHITE, "ExtraBold"), W / 2, 756, clamp(p), p * pulse)
    a = ease_out(prog(t, T4 + 0.8, 0.4))
    paste(c, text_img(CTA_NOTE, 44, WHITE, "SemiBold", shadow=True), W / 2, 905, a)

    a2 = ease_out(prog(t, T4 + 1.0, 0.5))
    if a2 > 0:
        dy = (1 - a2) * 80
        ch = 420 if CLINIC_PHONE else 340
        cy = 1240 + dy
        paste(c, round_box(940, ch, 50, (255, 255, 255, 255)), W / 2, cy, a2)
        name = text_img(CLINIC_NAME, fit_size(CLINIC_NAME, 84, 840, "Black"), NAVY, "Black")
        paste(c, name, W / 2, cy - ch / 2 + 95, a2)
        paste(c, text_img("стоматология", 38, TEAL_DARK, "SemiBold"), W / 2, cy - ch / 2 + 165, a2)
        addr = text_img(CLINIC_ADDRESS, fit_size(CLINIC_ADDRESS, 46, 760, "Bold"), NAVY, "Bold")
        pin = pin_icon(46, CORAL + (255,))
        ax = W / 2 - (pin.width + 18 + addr.width) / 2
        ay = cy - ch / 2 + 255
        paste(c, pin, ax + pin.width / 2, ay, a2)
        paste(c, addr, ax + pin.width + 18 + addr.width / 2, ay, a2)
        if CLINIC_PHONE:
            paste(c, text_img(CLINIC_PHONE, 50, TEAL_DARK, "Bold"), W / 2, ay + 80, a2)
    a3 = ease_out(prog(t, T4 + 1.5, 0.5))
    if a3 > 0:
        bounce = 18 * math.sin((t - T4) * 2 * math.pi * 1.2)
        arr = Image.new("RGBA", (240, 240), (0, 0, 0, 0))
        ImageDraw.Draw(arr).line([(40, 80), (120, 160), (200, 80)], fill=WHITE, width=26, joint="curve")
        paste(c, arr.resize((120, 120), Image.LANCZOS), W / 2, 1560 + bounce, a3)


# ------------------------------ frames -----------------------------
def base_frame(shots, t):
    """Кадр видео с зумом-«наездом» и толчком на склейке."""
    if t >= END_T:
        last = shots[-1][-1]
        if not hasattr(base_frame, "end_bg"):
            bg = zoom_frame(last, 1.12, 0.46).filter(ImageFilter.GaussianBlur(18))
            dark = Image.new("RGB", (W, H), NAVY)
            base_frame.end_bg = Image.blend(bg, dark, 0.45)
        k = ease_out(prog(t, END_T, 0.5))
        sharp = zoom_frame(last, 1.12, 0.46)
        return Image.blend(sharp, base_frame.end_bg, k).convert("RGBA")
    for si in range(len(SHOTS)):
        if CUTS[si] <= t < CUTS[si + 1]:
            break
    frames = shots[si]
    lt = t - CUTS[si]
    fi = min(len(frames) - 1, int(lt * FPS + 1e-6))
    u = lt / (CUTS[si + 1] - CUTS[si])
    punch = 0.08 * (1 - ease_out(prog(lt, 0, 0.35))) if si > 0 else 0.0
    if SHOTS[si][0] == "b":
        z, cy = 1.11 + 0.08 * u + punch, 0.46          # кроп убирает водяной знак снизу
    else:
        z = 1.0 + 0.07 * u + punch
        return zoom_frame(frames[fi], z, fixed=CAP_Y / H).convert("RGBA")
    return zoom_frame(frames[fi], z, cy).convert("RGBA")


def render_frame(shots, t):
    c = base_frame(shots, t)
    if t < CUTS[1]:
        # затемнение сверху под заголовок хука
        if not hasattr(render_frame, "grad"):
            g = np.zeros((H, W, 4), np.uint8)
            g[..., 3] = (np.clip(1 - np.linspace(0, 1, H) / 0.55, 0, 1) ** 1.5 * 150)[:, None]
            render_frame.grad = Image.fromarray(g, "RGBA")
        c.alpha_composite(render_frame.grad)
        draw_hook(c, t)
    draw_brand(c, t)
    draw_caption(c, t)
    if t >= END_T:
        draw_end(c, t)
    draw_flash(c, t)
    return c.convert("RGB")


# ------------------------------ music ------------------------------
def make_music_soft(path, sr=44100):
    rng = np.random.default_rng(7)
    n = int(DUR * sr)
    tt = np.arange(n) / sr
    out = np.zeros(n)
    beat = 60 / 112
    bar = beat * 4
    chords = [[261.63, 329.63, 392.0], [220.0, 261.63, 329.63], [174.61, 220.0, 261.63], [196.0, 246.94, 293.66]]
    for k in range(int(DUR / (bar * 2)) + 1):
        ch = chords[k % 4]
        s0, s1 = int(k * bar * 2 * sr), min(n, int((k + 1) * bar * 2 * sr))
        if s0 >= n:
            break
        seg = tt[s0:s1] - tt[s0]
        env = np.minimum(1, seg / 0.3) * np.minimum(1, (seg[-1] - seg + 1e-3) / 0.3)
        for f in ch:
            out[s0:s1] += 0.06 * env * (np.sin(2 * np.pi * f * seg) + 0.3 * np.sin(4 * np.pi * f * seg))
        for e in range(16):
            f = ch[e % 3] * 2
            a0 = s0 + int(e * beat / 2 * sr)
            a1 = min(n, a0 + int(0.25 * sr))
            if a0 >= n:
                break
            s = tt[a0:a1] - tt[a0]
            out[a0:a1] += 0.05 * np.exp(-s * 12) * np.sin(2 * np.pi * f * s)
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
            out[h0:h1] += 0.04 * rng.standard_normal(h1 - h0) * np.exp(-np.arange(h1 - h0) / sr * 80)
    # «вжух» на склейках
    for ts in CUTS[1:]:
        a0, a1 = max(0, int((ts - 0.3) * sr)), min(n, int((ts + 0.1) * sr))
        s = np.linspace(0, 1, a1 - a0)
        noise = np.convolve(rng.standard_normal(a1 - a0), np.ones(30) / 30, "same")
        out[a0:a1] += 0.3 * noise * np.sin(np.pi * s) ** 2
    # «дзинь» на финальной кнопке
    a0 = int((END_T + 0.6) * sr)
    s = np.arange(min(n - a0, int(1.2 * sr))) / sr
    out[a0:a0 + len(s)] += 0.3 * np.exp(-s * 4) * (np.sin(2 * np.pi * 1568 * s) + 0.5 * np.sin(2 * np.pi * 2349 * s))
    fade = int(1.0 * sr)
    out[-fade:] *= np.linspace(1, 0, fade)
    out = out / (np.max(np.abs(out)) + 1e-9) * 0.7
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((out * 32767).astype(np.int16).tobytes())



def _write_wav(path, left, right, sr):
    st = np.stack([left, right], 1)
    st = st / (np.max(np.abs(st)) + 1e-9) * 0.8
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((st * 32767).astype(np.int16).tobytes())


def make_music_house(path, sr=44100):
    """Энергичный поп-хаус 120 BPM, Am–F–C–G: бочка, клэп, хэты, бас, пэд с «качанием», плак-мелодия."""
    rng = np.random.default_rng(11)
    n = int(DUR * sr)
    tt = np.arange(n) / sr
    L, R = np.zeros(n), np.zeros(n)
    beat = 0.5
    nb = int(DUR / beat) + 1
    # аккорды по такту (2 сек): Am F C G
    roots = [110.0, 87.31, 130.81, 98.0]
    triads = [[220.0, 261.63, 329.63], [174.61, 220.0, 261.63], [261.63, 329.63, 392.0], [196.0, 246.94, 293.66]]
    drop = CUTS[1]                       # полный бит после хука
    outro = END_T                        # на финальной карточке бит мягче

    def add(buf, a0, sig):
        a1 = min(n, a0 + len(sig))
        if a0 < n:
            buf[a0:a1] += sig[:a1 - a0]

    # sidechain-огибающая (пэд «качается» от бочки)
    duck = np.ones(n)
    for b in range(nb):
        a0 = int(b * beat * sr)
        s = np.arange(int(beat * sr)) / sr
        add(duck, a0, -0.75 * np.exp(-s * 9))
    duck = np.clip(duck, 0.2, 1)

    # пэд (суперсо из расстроенных пил, сглаженных фильтром)
    pad = np.zeros(n)
    for k in range(int(DUR / 2) + 1):
        a0, a1 = int(k * 2 * sr), min(n, int((k + 1) * 2 * sr))
        if a0 >= n:
            break
        seg = tt[a0:a1] - tt[a0]
        for f in triads[k % 4]:
            for det in (-0.004, 0, 0.004):
                ph = 2 * np.pi * f * (1 + det) * seg
                pad[a0:a1] += (np.sin(ph) + 0.35 * np.sin(2 * ph) + 0.15 * np.sin(3 * ph)) * 0.02
    pad = np.convolve(pad, np.ones(8) / 8, "same") * duck
    L += pad
    R += pad

    for b in range(nb):
        t0 = b * beat
        a0 = int(t0 * sr)
        if a0 >= n:
            break
        bar = int(t0 // 2) % 4
        full = drop <= t0 < outro
        # бочка
        if full or b % 2 == 0:
            s = np.arange(int(0.35 * sr)) / sr
            k = 0.9 * np.exp(-s * 10) * np.sin(2 * np.pi * (48 * s + 120 / 25 * (1 - np.exp(-s * 25))))
            add(L, a0, k)
            add(R, a0, k)
        # клэп на 2 и 4
        if full and b % 2 == 1:
            s = np.arange(int(0.2 * sr)) / sr
            cl = rng.standard_normal(len(s)) * (np.exp(-s * 30) + 0.5 * np.exp(-np.abs(s - 0.012) * 300))
            cl = cl - np.convolve(cl, np.ones(6) / 6, "same")
            add(L, a0, 0.28 * cl)
            add(R, a0, 0.28 * cl)
        # открытый хэт на офбит
        h0 = int((t0 + beat / 2) * sr)
        s = np.arange(int(0.12 * sr)) / sr
        hat = rng.standard_normal(len(s))
        hat = (hat - np.convolve(hat, np.ones(3) / 3, "same")) * np.exp(-s * (25 if full else 45))
        add(L, h0, 0.13 * hat)
        add(R, h0, 0.09 * hat)
        # бас на офбит
        if full:
            f = roots[bar]
            s = np.arange(int(0.22 * sr)) / sr
            env = np.minimum(1, s / 0.005) * np.exp(-s * 6)
            bs = env * (np.sin(2 * np.pi * f * s) + 0.4 * np.sin(4 * np.pi * f * s))
            add(L, h0, 0.42 * bs)
            add(R, h0, 0.42 * bs)

    # плак-мелодия шестнадцатыми по паттерну
    pattern = [0, 2, 1, 2, 0, 2, 1, 3, 0, 2, 1, 2, 3, 2, 1, 2]
    step = beat / 2
    for i in range(int(DUR / step)):
        t0 = i * step
        bar = int(t0 // 2) % 4
        tri = triads[bar]
        idx = pattern[i % 16]
        f = (tri + [tri[0] * 2])[idx] * 2
        s = np.arange(int(0.3 * sr)) / sr
        pl = np.exp(-s * 14) * (np.sin(2 * np.pi * f * s) + 0.25 * np.sin(6 * np.pi * f * s))
        vol = 0.07 if t0 >= drop else 0.05
        pan = 0.3 * (1 if i % 2 else -1)
        add(L, int(t0 * sr), vol * (1 - pan) * pl)
        add(R, int(t0 * sr), vol * (1 + pan) * pl)
        # эхо на 3/16
        e0 = int((t0 + step * 1.5) * sr)
        add(L, e0, 0.35 * vol * (1 + pan) * pl)
        add(R, e0, 0.35 * vol * (1 - pan) * pl)

    # райзер перед дропом и «вжух» на склейках
    a0, a1 = int(max(0, drop - 1.5) * sr), int(drop * sr)
    s = np.linspace(0, 1, a1 - a0)
    rs = rng.standard_normal(a1 - a0) * s ** 2 * 0.25
    L[a0:a1] += rs
    R[a0:a1] += rs
    for ts in CUTS[1:]:
        a0, a1 = max(0, int((ts - 0.3) * sr)), min(n, int((ts + 0.12) * sr))
        s = np.linspace(0, 1, a1 - a0)
        noise = np.convolve(rng.standard_normal(a1 - a0), np.ones(20) / 20, "same") * np.sin(np.pi * s) ** 2
        L[a0:a1] += 0.45 * noise * (1 - s)
        R[a0:a1] += 0.45 * noise * s
    # «дзинь» на финальной кнопке
    a0 = int((END_T + 0.6) * sr)
    s = np.arange(min(n - a0, int(1.2 * sr))) / sr
    d = 0.35 * np.exp(-s * 4) * (np.sin(2 * np.pi * 1568 * s) + 0.5 * np.sin(2 * np.pi * 2349 * s))
    L[a0:a0 + len(s)] += d
    R[a0:a0 + len(s)] += d
    fade = int(1.2 * sr)
    L[-fade:] *= np.linspace(1, 0, fade)
    R[-fade:] *= np.linspace(1, 0, fade)
    # мягкая компрессия
    L, R = np.tanh(L * 1.4), np.tanh(R * 1.4)
    _write_wav(path, L, R, sr)


def make_music(path):
    (make_music_house if MUSIC_STYLE == "house" else make_music_soft)(path)


# ------------------------------ render -----------------------------
def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    src = {"a": sys.argv[1], "b": sys.argv[2]}
    os.makedirs(OUT_DIR, exist_ok=True)
    print("Чтение исходников…")
    shots = [read_shot(src[s], st, d, sp) for s, st, d, sp in SHOTS]

    if len(sys.argv) > 3 and sys.argv[3] == "preview":
        for ts in map(float, sys.argv[4:]):
            render_frame(shots, ts).save(os.path.join(OUT_DIR, f"preview_reel_{ts:.1f}.png"))
        return

    out = os.path.join(OUT_DIR, "implant_reel.mp4")
    audio = os.path.join(OUT_DIR, "music_reel.wav")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if MUSIC:
        make_music(audio)
        cmd += ["-i", audio, "-c:a", "aac", "-b:a", "160k", "-shortest"]
    cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", "19", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    total = int(round(DUR * FPS))
    for i in range(total):
        proc.stdin.write(render_frame(shots, i / FPS).tobytes())
        if i % 90 == 0:
            print(f"кадр {i}/{total}")
    proc.stdin.close()
    proc.wait()
    if MUSIC and os.path.exists(audio):
        os.remove(audio)
    print("Готово:", out)


if __name__ == "__main__":
    main()
