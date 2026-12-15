#!/usr/bin/env python3
"""Рекламный ролик «Брекеты» для таргета (Instagram Reels / Stories, TikTok).

Формат: 1080x1920 (9:16), 30 fps, 15 секунд, H.264 + AAC.
Запуск:  python3 make_video.py      → out/brekety_target.mp4

Тексты, цвета и контакты меняются в блоке НАСТРОЙКИ ниже.
"""
import math
import os
import subprocess
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ============================ НАСТРОЙКИ ============================
CLINIC_NAME = ""        # например "Стоматология Улыбка" — пусто = не показывать
CLINIC_PHONE = ""       # например "+7 700 000 00 00"   — пусто = не показывать

HOOK = ["Стесняетесь", "улыбаться?"]
HEADLINE = ["Ровная улыбка", "с брекетами"]
BENEFITS_TITLE = "Почему к нам?"
BENEFITS = [
    "Бесплатная консультация ортодонта",
    "Металлические, керамические и сапфировые брекеты",
    "Рассрочка без переплат",
]
CTA_TITLE = ["Запишитесь", "на консультацию"]
CTA_BUTTON = "ЗАПИСАТЬСЯ"
CTA_NOTE = "Количество мест ограничено"

MUSIC = True            # фоновая музыка (сгенерированная, без авторских прав)
# ===================================================================

W, H, FPS, DUR = 1080, 1920, 30, 15.0
ROOT = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(ROOT, "fonts", "Montserrat.ttf")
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


# ------------------------------ teeth ------------------------------
SS = 2
TW, TH = 940, 400                       # область иллюстрации
TEETH = [  # (ширина, высота, смещение_y, поворот°) — «кривое» состояние
    (112, 190, 30, 14), (118, 205, -22, -10), (150, 235, 18, 8),
    (150, 235, -26, -9), (118, 205, 24, 12), (112, 190, -18, -12),
]


def draw_teeth(t_crooked, brackets, wire, shine, wobble):
    """t_crooked: 1 = кривые, 0 = ровные; brackets/wire/shine: 0..1."""
    img = Image.new("RGBA", (TW * SS, TH * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # десна
    d.rounded_rectangle((20 * SS, 40 * SS, (TW - 20) * SS, 200 * SS), 90 * SS, fill=(244, 150, 160, 255))
    d.rounded_rectangle((40 * SS, 60 * SS, (TW - 40) * SS, 170 * SS), 70 * SS, fill=(250, 176, 184, 255))

    gap = 10
    total = sum(w for w, *_ in TEETH) + gap * (len(TEETH) - 1)
    x = (TW - total) / 2
    centers = []
    for i, (w, h, dy, rot) in enumerate(TEETH):
        k = t_crooked
        wob = math.sin(wobble * 3 + i) * 3 * k
        oy, ang = dy * k + wob, rot * k
        tooth = Image.new("RGBA", ((w + 60) * SS, (h + 60) * SS), (0, 0, 0, 0))
        td = ImageDraw.Draw(tooth)
        td.rounded_rectangle((30 * SS, 30 * SS, (30 + w) * SS, (30 + h) * SS),
                             radius=(w // 2.4) * SS, fill=(255, 255, 255, 255),
                             outline=(214, 226, 232, 255), width=3 * SS)
        # блик
        td.rounded_rectangle(((30 + w * 0.18) * SS, (30 + h * 0.18) * SS,
                              (30 + w * 0.34) * SS, (30 + h * 0.62) * SS),
                             radius=8 * SS, fill=(232, 244, 248, 255))
        bx, by = 30 + w / 2, 30 + h * 0.6
        if brackets > 0:
            bp = ease_back(clamp(brackets * len(TEETH) - i))
            if bp > 0:
                s = 26 * bp
                td.rounded_rectangle(((bx - s) * SS, (by - s) * SS, (bx + s) * SS, (by + s) * SS),
                                     radius=7 * SS, fill=(160, 174, 188, 255), outline=(110, 124, 140, 255),
                                     width=3 * SS)
                td.rectangle(((bx - s * 0.75) * SS, (by - 4) * SS, (bx + s * 0.75) * SS, (by + 4) * SS),
                             fill=(110, 124, 140, 255))
        tooth = tooth.rotate(ang, resample=Image.BICUBIC, center=(bx * SS, by * SS))
        top = 120 + oy
        img.alpha_composite(tooth, (int((x - 30) * SS), int((top - 30) * SS)))
        centers.append((x + w / 2, top + h * 0.6))
        x += w + gap

    if wire > 0:
        n = len(centers)
        pts = []
        steps = 60
        for s in range(steps + 1):
            u = s / steps * (n - 1)
            j = min(int(u), n - 2)
            f = u - j
            px = centers[j][0] * (1 - f) + centers[j + 1][0] * f
            py = centers[j][1] * (1 - f) + centers[j + 1][1] * f
            pts.append((px * SS, py * SS))
        cut = max(2, int(len(pts) * clamp(wire)))
        d.line(pts[:cut], fill=(70, 86, 104, 255), width=7 * SS, joint="curve")
        d.line(pts[:cut], fill=(196, 210, 222, 255), width=3 * SS, joint="curve")

    out = img.resize((TW, TH), Image.LANCZOS)
    if shine > 0:
        draw_sparkles(out, shine)
    return out


def draw_sparkles(img, p):
    d = ImageDraw.Draw(img)
    for (sx, sy, r, delay) in [(250, 150, 34, 0.0), (650, 120, 42, 0.15), (470, 380, 28, 0.3)]:
        k = math.sin(math.pi * clamp((p - delay) / 0.7))
        if k <= 0:
            continue
        rr = r * k
        col = (255, 214, 102, int(255 * k))
        d.polygon([(sx, sy - rr), (sx + rr * 0.25, sy - rr * 0.25), (sx + rr, sy),
                   (sx + rr * 0.25, sy + rr * 0.25), (sx, sy + rr), (sx - rr * 0.25, sy + rr * 0.25),
                   (sx - rr, sy), (sx - rr * 0.25, sy - rr * 0.25)], fill=col)


# ------------------------------ scenes -----------------------------
T1, T2, T3, T4 = 0.0, 3.0, 7.0, 11.0


def title_lines(canvas, lines, t, t_in, t_out, y0, size=104, color=NAVY, accent_idx=None, step=0.12):
    for i, line in enumerate(lines):
        col = TEAL_DARK if i == accent_idx else color
        a, dy = in_out(t, t_in + i * step, t_out)
        im = text_img(line, size, col, "ExtraBold")
        paste(canvas, im, W / 2, y0 + i * (size * 1.2) + dy, a)


def scene_teeth(canvas, t):
    # иллюстрация живёт с 0.3 до 7.0 c
    a, dy = in_out(t, 0.3, T3 - 0.35, 0.5, 0.35)
    if a <= 0:
        return
    crooked = 1 - ease_in_out(prog(t, 4.9, 1.4))
    brackets = prog(t, 3.3, 1.0)
    wire = ease_in_out(prog(t, 4.3, 0.6))
    shine = prog(t, 6.2, 0.8)
    card = round_box(TW + 40, TH + 40, 60, (255, 255, 255, 255))
    paste(canvas, card, W / 2, 1040 + dy, a)
    paste(canvas, draw_teeth(crooked, brackets, wire, shine, t), W / 2, 1040 + dy, a)
    # бейдж «до / после»
    lbl, col = ("ДО", CORAL) if t < 5.6 else ("ПОСЛЕ", TEAL)
    badge = round_box(220 if lbl == "ПОСЛЕ" else 140, 70, 35, col + (255,), shadow=False)
    paste(canvas, badge, W / 2, 1300 + dy, a)
    paste(canvas, text_img(lbl, 36, WHITE, "ExtraBold"), W / 2, 1300 + dy, a)


def scene1(canvas, t):
    title_lines(canvas, HOOK, t, 0.1, T2 - 0.3, 470, size=112, accent_idx=1)


def scene2(canvas, t):
    title_lines(canvas, HEADLINE, t, T2, T3 - 0.35, 470, size=104, accent_idx=1)
    a, dy = in_out(t, T2 + 0.5, T3 - 0.35)
    paste(canvas, text_img("Исправим прикус бережно и надёжно", 40, NAVY, "Medium"), W / 2, 1440 + dy, a)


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
        lines = wrap(b, 46, 660, "SemiBold")
        ch = max(190, 70 + len(lines) * 60)
        card = round_box(900, ch, 40, (255, 255, 255, 255))
        cx = W / 2 + x_off
        paste(canvas, card, cx, y + ch / 2, al)
        # галочка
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


def scene4(canvas, t):
    title_lines(canvas, CTA_TITLE, t, T4, DUR + 1, 520, size=96, accent_idx=1)
    # кнопка с пульсацией
    p = ease_back(prog(t, T4 + 0.4, 0.6))
    if p > 0:
        pulse = 1 + 0.04 * math.sin((t - T4) * 2 * math.pi * 1.6) * prog(t, T4 + 1.0, 0.3)
        btn = round_box(760, 170, 85, CORAL + (255,))
        paste(canvas, btn, W / 2, 940, clamp(p), p * pulse)
        paste(canvas, text_img(CTA_BUTTON, 64, WHITE, "ExtraBold"), W / 2, 935, clamp(p), p * pulse)
    a, dy = in_out(t, T4 + 0.8, DUR + 1)
    paste(canvas, text_img(CTA_NOTE, 42, NAVY, "Medium"), W / 2, 1110 + dy, a)
    y = 1220
    for line, sz, w in [(CLINIC_NAME, 52, "Bold"), (CLINIC_PHONE, 52, "Bold")]:
        if line:
            paste(canvas, text_img(line, sz, TEAL_DARK, w), W / 2, y + dy, a)
            y += 80
    # стрелка вниз (на кнопку рекламы)
    a2 = ease_out(prog(t, T4 + 1.2, 0.5))
    if a2 > 0:
        bounce = 18 * math.sin((t - T4) * 2 * math.pi * 1.2)
        arr = Image.new("RGBA", (240, 240), (0, 0, 0, 0))
        ImageDraw.Draw(arr).line([(40, 80), (120, 160), (200, 80)], fill=TEAL + (255,), width=26, joint="curve")
        paste(canvas, arr.resize((120, 120), Image.LANCZOS), W / 2, max(y, 1300) + 90 + bounce, a2)


def render_frame(t):
    c = BG.copy()
    draw_blobs(c, t)
    if t < T2:
        scene1(c, t)
    if T2 - 0.1 <= t < T3:
        scene2(c, t)
    if t < T3:
        scene_teeth(c, t)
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
    out = os.path.join(OUT_DIR, "brekety_target.mp4")
    audio = os.path.join(OUT_DIR, "music.wav")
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
            render_frame(ts).save(os.path.join(OUT_DIR, f"preview_{ts:.1f}.png"))
    else:
        main()
