#!/usr/bin/env python3
"""«Тісті бір күнде қайтару» — ролик на казахском для ASYLBEK DENTAL.

Смысл взят из русского ролика другой клиники (только часть про классическую имплантацию),
переведён на казахский и озвучен синтезом речи (Piper TTS, голос kk_KZ-issai-high, диктор 0).
Из чужого ролика берём только графику импланта (без врача, логотипа, кабинетов и русского
текста); диагностика и установка — кадры ASYLBEK DENTAL, плюс 3D-анимация импланта.

Запуск:
    python3 make_implant_kz.py ASYLBEK_ОПЕРАЦИЯ.mp4 3D_АНИМАЦИЯ.mp4 РУС_РОЛИК.mp4 ГОЛОС.onnx
    (добавьте  preview 1 5 9  — для кадров-превью)
→ out/implant_kz.mp4
"""
import math
import os
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import make_visual_reel as V          # общий стиль: фон, шрифты, плашки, финальная карточка

W, H, FPS = 1080, 1920, 30
SR = 22050
ROOT = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(ROOT, "out")

# ============================ НАСТРОЙКИ ============================
SPEAKER = 0            # 0 — мужской голос (лучше всего распознаётся)
LENGTH_SCALE = 1.08    # >1 — говорить медленнее
PANEL_W, PANEL_H, PANEL_Y = 980, 820, 905

# Источники: a — съёмка ASYLBEK DENTAL, b — 3D-анимация, c — русский ролик (только графика)
# crop = (x, y, w, h) в исходнике 720x1280; white = закрасить белым (x, y, w, h) — русская надпись
SECTIONS = [
    dict(text="Жоғалған тісті бір күнде қайтаруға болады.",
         title=["ТІСТІ [БІР КҮНДЕ]", "ҚАЙТАРУҒА БОЛАДЫ"],
         clips=[("b", 0.0, 4.0, (0, 300, 720, 600))]),
    dict(text="Ең сенімді әдіс — классикалық импланттау.",
         title=["ЕҢ СЕНІМДІ ӘДІС —", "[КЛАССИКАЛЫҚ ИМПЛАНТТАУ]"],
         clips=[("c", 8.9, 0.7, (30, 575, 660, 550), (0, 440, 720, 150))]),
    dict(text="Алдымен дәрігер диагностика жасап, компьютерлік томография түсіреді.",
         title=["[1] ДИАГНОСТИКА", "ЖӘНЕ [ТОМОГРАФИЯ]"], step=0,
         clips=[("a", 18.0, 1.9, (0, 200, 720, 600))]),
    dict(text="Сүйек тінінің көлемі мен сапасын бағалайды.",
         title=["СҮЙЕК ТІНІН", "[БАҒАЛАЙДЫ]"], step=0,
         clips=[("b", 3.0, 4.0, (0, 300, 720, 600))]),
    dict(text="Содан кейін дәрігер имплант орнатады.",
         title=["[2] ИМПЛАНТ", "[ОРНАТУ]"], step=1,
         clips=[("c", 16.0, 1.25, (180, 250, 540, 450)), ("a", 22.4, 2.0, (0, 300, 720, 600))]),
    dict(text="Үстіне уақытша коронка бекітеді.",
         title=["[3] УАҚЫТША", "[КОРОНКА]"], step=2,
         clips=[("c", 17.35, 2.2, (240, 246, 480, 400))]),
    dict(text="Қабылдаудан кейін-ақ шайнап, күле аласыз.",
         title=["ҚАБЫЛДАУДАН КЕЙІН-АҚ", "[ШАЙНАП, КҮЛЕ АЛАСЫЗ]"],
         clips=[("b", 8.0, 4.0, (0, 300, 720, 600))]),
    dict(text="Асылбек Дентал стоматологиясы. Шымкент қаласы, Қожанов көшесі. Кеңеске қазір жазылыңыз!",
         title=None, end=True, clips=[]),
]
STEPS = ["ДИАГНОСТИКА", "ИМПЛАНТ ОРНАТУ", "УАҚЫТША КОРОНКА"]
GAP = 0.35             # пауза между фразами
# ===================================================================


# ------------------------------ voice ------------------------------
def tts(text, model, path):
    subprocess.run([sys.executable, "-m", "piper", "-m", model, "-s", str(SPEAKER),
                    "--length-scale", str(LENGTH_SCALE), "-f", path],
                   input=text.encode(), check=True, capture_output=True)
    with wave.open(path) as w:
        sr = w.getframerate()
        a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    if sr != SR:
        raise SystemExit(f"неожиданная частота {sr}")
    return a


def build_voice(model):
    tmp = os.path.join(OUT_DIR, "_tts.wav")
    pieces, t = [], 0.4
    for s in SECTIONS:
        a = tts(s["text"], model, tmp)
        nz = np.where(np.abs(a) > 0.01)[0]          # срезаем тишину по краям
        a = a[max(0, nz[0] - 300):nz[-1] + 600]
        s["v0"], s["v1"] = t, t + len(a) / SR
        pieces.append((t, a))
        t = s["v1"] + GAP
    os.remove(tmp)
    for i, s in enumerate(SECTIONS):                  # границы секций по голосу
        s["t0"] = 0.0 if i == 0 else SECTIONS[i - 1]["v1"] + GAP / 2
    end = SECTIONS[-1]
    total = max(end["v1"] + 1.8, end["t0"] + 5.0)
    for i, s in enumerate(SECTIONS):
        s["t1"] = SECTIONS[i + 1]["t0"] if i + 1 < len(SECTIONS) else total
    voice = np.zeros(int(total * SR) + SR)
    for t0, a in pieces:
        voice[int(t0 * SR):int(t0 * SR) + len(a)] += a
    return voice[:int(total * SR)], total


# ------------------------------ video ------------------------------
def read_clip(path, start, length, crop, white, out_len):
    """Кадры клипа, растянутые на out_len секунд, уже кадрированные под панель."""
    speed = length / out_len
    x, y, w, h = crop
    vf = []
    if white:
        vf.append("drawbox=x={}:y={}:w={}:h={}:color=white:t=fill".format(*white))
    vf += [f"crop={w}:{h}:{x}:{y}", f"setpts=PTS/{speed:.4f}", f"fps={FPS}",
           f"scale={PANEL_W + 60}:{int((PANEL_W + 60) * h / w)}:flags=lanczos"]
    cmd = ["ffmpeg", "-v", "error", "-ss", str(start), "-t", str(length), "-i", path, "-an",
           "-vf", ",".join(vf), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    fw, fh = PANEL_W + 60, int((PANEL_W + 60) * h / w)
    n = len(raw) // (fw * fh * 3)
    return [Image.frombuffer("RGB", (fw, fh), raw[i * fw * fh * 3:(i + 1) * fw * fh * 3]) for i in range(n)]


def load_clips(src):
    for s in SECTIONS:
        s["frames"] = []
        if not s["clips"]:
            continue
        dur = s["t1"] - s["t0"] + V.XF
        part = dur / len(s["clips"])
        for cl in s["clips"]:
            key, st, ln, crop = cl[:4]
            white = cl[4] if len(cl) > 4 else None
            s["frames"].append(read_clip(src[key], st, ln, crop, white, part))
        s["part"] = part


_mask = None


def panel_mask():
    global _mask
    if _mask is None:
        m = Image.new("L", (PANEL_W * 2, PANEL_H * 2), 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, PANEL_W * 2, PANEL_H * 2), 56, fill=255)
        _mask = m.resize((PANEL_W, PANEL_H), Image.LANCZOS)
    return _mask


def panel(c, s, lt):
    p = V.ease_out(V.prog(lt, 0.0, 0.5))
    ci = min(len(s["frames"]) - 1, int(lt / s["part"]))
    fr = s["frames"][ci]
    u = (lt - ci * s["part"]) / s["part"]
    img = fr[min(len(fr) - 1, int(u * len(fr)))]
    z = 1.0 + 0.06 * u                                 # медленный наезд
    cw, ch = PANEL_W / z, PANEL_H / z
    bx = (img.width - cw) / 2
    by = (img.height - ch) / 2
    view = img.resize((PANEL_W, PANEL_H), Image.BICUBIC, box=(bx, by, bx + cw, by + ch)).convert("RGBA")
    view.putalpha(panel_mask())
    if ci > 0 and u * s["part"] < 0.12:               # вспышка на смене клипа внутри секции
        k = 1 - u * s["part"] / 0.12
        fl = Image.new("RGBA", view.size, (255, 255, 255, int(150 * k)))
        fl.putalpha(Image.fromarray((np.array(panel_mask(), float) * 0.6 * k).astype(np.uint8)))
        view.alpha_composite(fl)
    glow = V.rbox(PANEL_W + 16, PANEL_H + 16, 64, outline=V.BLUE + (255,), width=4)
    sc = 0.94 + 0.06 * p
    V.paste(c, view, W / 2, PANEL_Y + (1 - p) * 40, p, sc, fast=True)
    V.paste(c, glow, W / 2, PANEL_Y + (1 - p) * 40, p, sc)


def steps(c, s, lt, t):
    cur = s.get("step")
    if cur is None:
        return
    first = next(i for i, x in enumerate(SECTIONS) if x.get("step") is not None)
    y0 = PANEL_Y + PANEL_H / 2 + 70
    for i, name in enumerate(STEPS):
        if i > cur:
            continue
        sec_t0 = next(x["t0"] for x in SECTIONS if x.get("step") == i)
        a = V.ease_out(V.prog(t, sec_t0 + 0.2, 0.4)) if i == cur else 1.0
        if SECTIONS.index(s) == first:
            a *= V.ease_out(V.prog(lt, 0.2, 0.4))
        col = V.BLUE if i == cur else (120, 140, 160)
        num = V.rich(str(i + 1), V.head(64, "Bold"), base=col)
        txt = V.rich(name, V.head(44, "Medium" if i != cur else "Bold"), base=V.WHITE if i == cur else (150, 165, 180))
        x = 120 + i * 0
        y = y0 + i * 70
        V.paste(c, num, x + (1 - a) * -30, y, a)
        V.paste(c, txt, x + 40 + (1 - a) * -30, y + 2, a, anchor="l")


def caption(c, s, t):
    """Субтитр фразы: слова «загораются» по мере произнесения."""
    if t < s["v0"] - 0.1:
        return
    words = s["text"].split()
    total = sum(len(w) + 1 for w in words)
    prog_chars = (t - s["v0"]) / max(0.1, s["v1"] - s["v0"]) * total
    f = V.body(40, "SemiBold")
    lines, cur = [], []
    for w in words:
        if f.getlength(" ".join(cur + [w])) > 900 and cur:
            lines.append(cur)
            cur = []
        cur.append(w)
    lines.append(cur)
    y = 1655 - (len(lines) - 1) * 28
    a = V.ease_out(V.prog(t, s["v0"] - 0.1, 0.25))
    bw = int(max(f.getlength(" ".join(l)) for l in lines) + 70)
    bh = 56 * len(lines) + 34
    V.paste(c, V.rbox(bw, bh, 26, fill=(8, 16, 28, 215)), W / 2, y + (len(lines) - 1) * 28, a)
    done = 0
    for li, ln in enumerate(lines):
        lw = f.getlength(" ".join(ln))
        x = W / 2 - lw / 2
        for w in ln:
            on = done + len(w) / 2 <= prog_chars
            col = V.WHITE if on else (110, 128, 148)
            img = V.rich(w, f, base=col)
            V.paste(c, img, x - 20, y + li * 56, a, anchor="l")
            x += f.getlength(w + " ")
            done += len(w) + 1


def render_section(i, t):
    s = SECTIONS[i]
    lt = t - s["t0"]
    c = V.BG.copy()
    V.draw_particles(c, t)
    if s.get("end"):
        V.slide7(c, lt)
        return c
    tag = V.rich("ASYLBEK DENTAL  •  [ИМПЛАНТТАУ]", V.body(32, "Medium"), base=V.GREY, accent=V.BLUE, spacing=3)
    V.paste(c, tag, W / 2, 118, V.ease_out(V.prog(t, 0, 0.5)))
    V.title(c, lt, s["title"], 245, size=118, t0=0.05)
    panel(c, s, lt)
    steps(c, s, lt, t)
    caption(c, s, t)
    return c


def render_frame(t):
    i = max(k for k, s in enumerate(SECTIONS) if s["t0"] <= t)
    cur = render_section(i, t)
    lt = t - SECTIONS[i]["t0"]
    if i > 0 and lt < V.XF:
        k = V.ease_in_out(lt / V.XF)
        prev = render_section(i - 1, t)
        cur = Image.blend(prev, cur, k)
        fl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        y = int(k * (H + 400) - 200)
        ImageDraw.Draw(fl).rectangle((0, y - 40, W, y + 40), fill=V.BLUE + (int(110 * math.sin(math.pi * k)),))
        cur.alpha_composite(fl.filter(ImageFilter.GaussianBlur(30)))
    V.frame_lines(cur)
    V.footer(cur)
    return cur.convert("RGB")


# ------------------------------ audio ------------------------------
def build_audio(voice, total, path):
    V.STARTS = [s["t0"] for s in SECTIONS]
    V.DURS = [s["t1"] - s["t0"] for s in SECTIONS]
    V.DUR = total
    V.SFX = False
    mpath = path + ".music.wav"
    V.make_music_tech(mpath)
    with wave.open(mpath) as w:
        msr = w.getframerate()
        m = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32).reshape(-1, 2) / 32768
    os.remove(mpath)
    # голос → 44.1 кГц
    vx = np.interp(np.arange(int(total * msr)) / msr, np.arange(len(voice)) / SR, voice)
    n = min(len(vx), len(m))
    vx, m = vx[:n], m[:n]
    # «дакинг»: музыка тише, пока звучит голос
    env = np.convolve(np.abs(vx), np.ones(4410) / 4410, "same")
    duck = 1 - 0.55 * np.clip(env / 0.03, 0, 1)
    vx = vx / (np.max(np.abs(vx)) + 1e-9) * 0.9
    mix = m * (0.32 * duck)[:, None] + vx[:, None]
    mix = np.tanh(mix * 1.1)
    mix = mix / (np.max(np.abs(mix)) + 1e-9) * 0.9
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(msr)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())


def main():
    if len(sys.argv) < 5:
        sys.exit(__doc__)
    src = {"a": sys.argv[1], "b": sys.argv[2], "c": sys.argv[3]}
    model = sys.argv[4]
    os.makedirs(OUT_DIR, exist_ok=True)
    print("Озвучка…")
    voice, total = build_voice(model)
    for s in SECTIONS:
        print(f"  {s['t0']:5.2f}–{s['t1']:5.2f}  {s['text']}")
    print("Клипы…")
    load_clips(src)
    if len(sys.argv) > 5 and sys.argv[5] == "preview":
        for ts in map(float, sys.argv[6:]):
            render_frame(ts).save(os.path.join(OUT_DIR, f"preview_kz_{ts:.1f}.png"))
        return
    audio = os.path.join(OUT_DIR, "_mix_kz.wav")
    build_audio(voice, total, audio)
    out = os.path.join(OUT_DIR, "implant_kz.mp4")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", audio, "-c:a", "aac", "-b:a", "192k", "-shortest",
           "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = int(round(total * FPS))
    for i in range(n):
        proc.stdin.write(render_frame(i / FPS).tobytes())
        if i % 90 == 0:
            print(f"кадр {i}/{n}")
    proc.stdin.close()
    proc.wait()
    os.remove(audio)
    print("Готово:", out)


if __name__ == "__main__":
    main()
