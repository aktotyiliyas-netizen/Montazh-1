#!/usr/bin/env python3
"""Севоран — дополнительные варианты для таргета (на основе make_sevoran.py).

  python3 make_variants.py music     — ролик mix с 4 другими музыкальными стилями (kz)
  python3 make_variants.py short     — короткий ролик 7,5 сек (kz + ru)
  python3 make_variants.py qa        — «Вопрос родителя — ответ врача» (kz + ru)
  python3 make_variants.py hooks     — ролик mix с 4 разными крючками (kz), для A/B-теста
  python3 make_variants.py formats   — ролик mix в 4:5 и 1:1 для ленты (kz + ru)
  python3 make_variants.py all       — всё сразу

Вся музыка синтезируется кодом — без авторских прав.
"""
import math
import os
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import make_sevoran as S
from make_sevoran import (W, H, FPS, NAVY, VIOLET, VIOLET_D, YELLOW, CORAL, WHITE, NIGHT_TOP,
                          TEXTS, MIX, OUT_DIR, ROOT, clamp, prog, ease_out, ease_back, ease_in_out,
                          paste, round_box, text_img, font, wrap, kinetic, iris, cover, photo,
                          photo_layers, clinic_layers, disclaimer, draw_bg, tooth_char, CLOUD, zzz)

SR = 44100

# ============================== МУЗЫКА ==============================
def _env(n, att=0.005):
    s = np.arange(n) / SR
    return s, np.minimum(1, s / att)


def pluck(f, d=0.6, decay=4.0, harm=6, bright=3.0):
    s, a = _env(int(d * SR), 0.003)
    return a * sum(np.sin(2 * np.pi * k * f * s) * np.exp(-s * (decay + bright * k)) / k for k in range(1, harm + 1))


def dombyra(f, d=0.5):
    """Шертпе: яркий «носовой» щипок с лёгким дребезгом."""
    s, a = _env(int(d * SR), 0.002)
    out = sum(np.sin(2 * np.pi * k * f * s * (1 + 0.0015 * k)) * np.exp(-s * (5 + 2.2 * k)) * (1.0 if k % 2 else 0.6) / k
              for k in range(1, 10))
    return a * out


def bell(f, d=1.2, decay=3.0):
    s, a = _env(int(d * SR), 0.002)
    return a * (np.sin(2 * np.pi * f * s) + 0.3 * np.sin(2 * np.pi * f * 4.02 * s) * np.exp(-s * 7)) * np.exp(-s * decay)


def rhodes(f, d=1.6):
    s, a = _env(int(d * SR), 0.004)
    trem = 1 + 0.15 * np.sin(2 * np.pi * 4.5 * s)
    return a * trem * (np.sin(2 * np.pi * f * s) + 0.25 * np.sin(2 * np.pi * 2 * f * s) * np.exp(-s * 5)) * np.exp(-s * 1.6)


def pad(freqs, d):
    s = np.arange(int(d * SR)) / SR
    env = np.minimum(1, s / 0.6) * np.minimum(1, (d - s) / 0.6)
    return env * sum(np.sin(2 * np.pi * f * s) + 0.5 * np.sin(2 * np.pi * f * 1.004 * s) for f in freqs) / len(freqs)


def saw(f, d, cutoff_h=8):
    s, a = _env(int(d * SR), 0.003)
    return a * sum(np.sin(2 * np.pi * k * f * s) / k for k in range(1, cutoff_h)) * np.exp(-s * 6)


def kick(d=0.35, f0=50, sweep=90, decay=10):
    s = np.arange(int(d * SR)) / SR
    return np.sin(2 * np.pi * (f0 * s + sweep / 28 * (1 - np.exp(-s * 28)))) * np.exp(-s * decay)


def noise(d, decay, hp=0, lp=0, rng=np.random.default_rng(3)):
    x = rng.standard_normal(int(d * SR))
    if lp > 1:
        x = np.convolve(x, np.ones(lp) / lp, "same")
    if hp > 1:
        x = x - np.convolve(x, np.ones(hp) / hp, "same")
    return x * np.exp(-np.arange(len(x)) / SR * decay)


class Mix:
    def __init__(self, dur):
        self.n = int(dur * SR)
        self.L, self.R = np.zeros(self.n), np.zeros(self.n)
        self.dur = dur

    def add(self, t0, sig, gain=1.0, pan=0.0):
        a0 = int(t0 * SR)
        if a0 < 0 or a0 >= self.n:
            return
        a1 = min(self.n, a0 + len(sig))
        self.L[a0:a1] += gain * (1 - max(0, pan)) * sig[:a1 - a0]
        self.R[a0:a1] += gain * (1 + min(0, pan)) * sig[:a1 - a0]

    def whooshes(self, times, gain=0.22):
        rng = np.random.default_rng(9)
        for ts in times:
            b0, b1 = int((ts - 0.3) * SR), min(self.n, int((ts + 0.15) * SR))
            w = np.convolve(rng.standard_normal(b1 - b0), np.ones(25) / 25, "same") * np.sin(np.linspace(0, np.pi, b1 - b0)) ** 2
            self.L[b0:b1] += gain * w
            self.R[b0:b1] += gain * w

    def save(self, path, lowpass=0, drive=1.3):
        st = np.stack([self.L, self.R], 1)
        if lowpass > 1:
            k = np.ones(lowpass) / lowpass
            st = np.stack([np.convolve(st[:, 0], k, "same"), np.convolve(st[:, 1], k, "same")], 1)
        fade = int(1.2 * SR)
        st[-fade:] *= np.linspace(1, 0, fade)[:, None]
        st = np.tanh(st / (np.max(np.abs(st)) + 1e-9) * drive)
        rms = np.sqrt((st ** 2).mean()) + 1e-9
        st = np.clip(st * (10 ** (-17 / 20) / rms), -0.95, 0.95)      # одинаковая громкость у всех стилей
        pcm = (st * 32767).astype(np.int16)
        with wave.open(path, "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(pcm.tobytes())


def grid(dur, bpm, drop):
    beat = 60 / bpm
    bar = beat * 4
    base = drop - bar * math.ceil(drop / bar)
    return beat, [(b, base + b * bar) for b in range(int((dur - base) / bar) + 1)]


def music_lullaby(path, dur, drop=3.0, whooshes=()):
    """Колыбельная: музыкальная шкатулка + мягкий пэд, 76 BPM, без барабанов."""
    m = Mix(dur)
    beat, bars = grid(dur, 76, drop)
    chords = [[261.63, 329.63, 392.0], [220.0, 261.63, 329.63], [174.61, 220.0, 261.63], [196.0, 246.94, 293.66]]
    for b, t0 in bars:
        ch = chords[b % 4]
        m.add(t0, pad([f / 2 for f in ch], beat * 4 + 0.6), 0.10)
        arp = ch + [ch[1] * 2, ch[0] * 2, ch[2]]
        for e in range(8):
            m.add(t0 + e * beat / 2, bell(arp[e % 6] * 2, 1.4, 2.5), 0.09 if t0 >= drop else 0.06, pan=0.3 * math.sin(e))
        if t0 >= drop:
            m.add(t0, bell(ch[0], 2.0, 1.5), 0.10)
    m.whooshes(whooshes, 0.12)
    m.save(path, lowpass=3, drive=1.1)


def music_lofi(path, dur, drop=3.0, whooshes=()):
    """Lo-fi: электропиано (Rhodes), свинг-бит, «винил», 82 BPM."""
    m = Mix(dur)
    beat, bars = grid(dur, 82, drop)
    chords = [[261.63, 329.63, 392.0, 493.88], [220.0, 261.63, 329.63, 392.0],
              [293.66, 349.23, 440.0, 523.25], [196.0, 246.94, 293.66, 349.23]]
    bass = [65.41, 55.0, 73.42, 49.0]
    sw = beat * 0.58   # свинг
    for b, t0 in bars:
        ch = chords[b % 4]
        for j, f in enumerate(ch):
            m.add(t0 + j * 0.018, rhodes(f, 2.2), 0.09, pan=-0.2 + 0.13 * j)
            m.add(t0 + beat + sw + j * 0.018, rhodes(f, 1.2), 0.05, pan=0.2 - 0.13 * j)
        if t0 >= drop:
            m.add(t0, pluck(bass[b % 4], 1.4, decay=2.5, harm=3, bright=1), 0.4)
            m.add(t0 + 2 * beat + sw, pluck(bass[b % 4], 0.8, decay=3, harm=3, bright=1), 0.3)
            for k, (pos, kind) in enumerate([(0, "k"), (1, "s"), (2 + 0.58, "k"), (3, "s")]):
                if kind == "k":
                    m.add(t0 + pos * beat, kick(0.3, 45, 60, 12), 0.55)
                else:
                    m.add(t0 + pos * beat, noise(0.2, 18, hp=4, lp=3), 0.13)
            for h in range(4):
                m.add(t0 + h * beat + sw, noise(0.05, 70, hp=3), 0.035, pan=0.4)
                m.add(t0 + h * beat, noise(0.04, 80, hp=3), 0.03, pan=0.4)
    rng = np.random.default_rng(4)
    for _ in range(int(dur * 14)):          # потрескивание винила
        m.add(rng.uniform(0, dur), noise(0.004, 900, hp=2), 0.05 * rng.uniform(0.3, 1), pan=rng.uniform(-0.6, 0.6))
    m.whooshes(whooshes, 0.15)
    m.save(path, lowpass=4, drive=1.4)


def music_dynamic(path, dur, drop=3.0, whooshes=()):
    """Динамичный: 126 BPM, бочка на каждую долю, бас на офбит, арпеджио. Для коротких роликов."""
    m = Mix(dur)
    beat, bars = grid(dur, 126, drop)
    chords = [[220.0, 261.63, 329.63], [174.61, 220.0, 261.63], [261.63, 329.63, 392.0], [196.0, 246.94, 293.66]]
    bass = [55.0, 43.65, 65.41, 49.0]
    for b, t0 in bars:
        ch = chords[b % 4]
        on = t0 >= drop
        for e in range(16):
            m.add(t0 + e * beat / 4, saw(ch[e % 3] * 2, 0.18, 6), 0.05 if on else 0.035, pan=0.35 if e % 2 else -0.35)
        if on:
            for k in range(4):
                m.add(t0 + k * beat, kick(0.3, 52, 110, 11), 0.75)
                m.add(t0 + (k + 0.5) * beat, saw(bass[b % 4], 0.22, 5), 0.32)
                m.add(t0 + (k + 0.5) * beat, noise(0.05, 60, hp=2), 0.05)
                if k % 2:
                    m.add(t0 + k * beat, noise(0.16, 20, hp=6), 0.2)
            m.add(t0, pad([f * 2 for f in ch], beat * 4), 0.05)
    # подъём перед drop
    r = noise(1.2, 0, hp=4)
    r *= np.linspace(0, 1, len(r)) ** 3
    m.add(drop - 1.2, r, 0.08)
    m.whooshes(whooshes, 0.25)
    m.save(path, drive=1.6)


def music_dombyra(path, dur, drop=3.0, whooshes=()):
    """Ұлттық реңк: домбыра-шертпе (пентатоника ля-минор) + современный бит, 104 BPM."""
    m = Mix(dur)
    beat, bars = grid(dur, 104, drop)
    A, C, D, E, G = 220.0, 261.63, 293.66, 329.63, 392.0
    roots = [A / 2, A / 2, G / 2, E / 2]
    tunes = [[A, C, D, E], [E, D, C, A], [G, E, D, C], [D, E, A, A]]
    for b, t0 in bars:
        r = roots[b % 4]
        tune = tunes[b % 4]
        on = t0 >= drop
        # «тақ-та-тақ» триольный страм: бас-струна + мелодия
        for k in range(4):
            for j, frac in enumerate((0, 1 / 3, 2 / 3)):
                st = t0 + (k + frac) * beat
                if j == 0:
                    m.add(st, dombyra(r, 0.45), 0.16, pan=-0.15)
                    m.add(st, dombyra(r * 1.5, 0.45), 0.09, pan=-0.15)
                else:
                    m.add(st, dombyra(tune[k] if j == 1 else tune[k] * 1.5, 0.35), 0.11 if j == 1 else 0.06, pan=0.2)
        if on:
            for k in range(4):
                if k % 2 == 0:
                    m.add(t0 + k * beat, kick(0.4, 46, 70, 8), 0.7)
                else:
                    m.add(t0 + k * beat, noise(0.25, 14, lp=4) + 0.4 * kick(0.25, 120, 40, 16)[:int(0.25 * SR)], 0.18)
                m.add(t0 + (k + 0.5) * beat, noise(0.05, 70, hp=3), 0.04, pan=0.3)
            m.add(t0, pad([r * 2, r * 3], beat * 4), 0.05)
    m.whooshes(whooshes, 0.2)
    m.save(path, drive=1.4)


def music_warm(path, dur, drop=3.0, whooshes=()):
    """Тёплый акустический: фортепиано + гитарный перебор, мягкий шейкер, 88 BPM (Fmaj7–C/E–Dm7–B♭)."""
    m = Mix(dur)
    beat, bars = grid(dur, 88, drop)
    chords = [[174.61, 220.0, 261.63, 329.63], [164.81, 196.0, 261.63, 329.63],
              [146.83, 174.61, 220.0, 261.63], [116.54, 174.61, 233.08, 293.66]]
    mel = [659.25, 587.33, 523.25, 440.0, 523.25, 587.33, 523.25, 466.16]

    def piano(f, d=2.0, amp=1.0):
        s_, a = _env(int(d * SR), 0.004)
        x = (np.sin(2 * np.pi * f * s_) + 0.4 * np.sin(2 * np.pi * 2 * f * s_) * np.exp(-s_ * 3)
             + 0.15 * np.sin(2 * np.pi * 3 * f * s_) * np.exp(-s_ * 5))
        return amp * a * x * np.exp(-s_ * 1.4)

    for b, t0 in bars:
        ch = chords[b % 4]
        on = t0 >= drop
        m.add(t0, piano(ch[0] / 2, 3.0, 0.22))
        for j, f in enumerate(ch[1:]):
            m.add(t0 + 0.01 * j, piano(f, 2.6, 0.08), pan=-0.2 + 0.2 * j)
        pattern = [0, 2, 1, 3, 2, 1, 3, 2]                      # перебор восьмыми
        for e, idx in enumerate(pattern):
            m.add(t0 + e * beat / 2, pluck(ch[idx] * 2, 0.8, decay=3, harm=5, bright=2), 0.07, pan=0.35)
        if on:
            m.add(t0 + 2 * beat, piano(mel[(b * 2) % 8] , 1.6, 0.10), pan=-0.1)
            m.add(t0 + 3.5 * beat, piano(mel[(b * 2 + 1) % 8], 1.2, 0.08), pan=-0.1)
            for k in range(4):
                if k % 2 == 0:
                    m.add(t0 + k * beat, kick(0.3, 48, 50, 12), 0.35)
                else:
                    m.add(t0 + k * beat, noise(0.12, 30, hp=3, lp=2), 0.07)
                for h in range(2):
                    m.add(t0 + (k + h / 2) * beat, noise(0.06, 55, hp=2), 0.03, pan=0.5)
    m.whooshes(whooshes, 0.1)
    m.save(path, lowpass=2, drive=1.1)


def music_marimba(path, dur, drop=3.0, whooshes=()):
    """Яркий поп: маримба, прыгучий бас, хлопки, 118 BPM (C–G–Am–F)."""
    m = Mix(dur)
    beat, bars = grid(dur, 118, drop)
    chords = [[261.63, 329.63, 392.0], [196.0, 246.94, 293.66], [220.0, 261.63, 329.63], [174.61, 220.0, 261.63]]
    bass = [65.41, 49.0, 55.0, 43.65]
    riff = [0, 2, 1, 2, 0, 2, 1, 0]

    def marimba(f, d=0.5):
        s_, a = _env(int(d * SR), 0.002)
        return a * (np.sin(2 * np.pi * f * s_) + 0.25 * np.sin(2 * np.pi * 4 * f * s_) * np.exp(-s_ * 30)) * np.exp(-s_ * 9)

    for b, t0 in bars:
        ch = chords[b % 4]
        on = t0 >= drop
        for e, idx in enumerate(riff):
            m.add(t0 + e * beat / 2, marimba(ch[idx] * 2), 0.16 if on else 0.12, pan=0.3 if e % 2 else -0.3)
        if on:
            for k in range(4):
                m.add(t0 + k * beat, kick(0.3, 50, 90, 12), 0.6 if k % 2 == 0 else 0.35)
                m.add(t0 + (k + 0.5) * beat, pluck(bass[b % 4], 0.3, decay=6, harm=4, bright=1), 0.35)
                if k % 2:
                    for j in range(3):   # хлопок из 3 слоёв
                        m.add(t0 + k * beat + j * 0.008, noise(0.12, 28, hp=5), 0.07)
                m.add(t0 + (k + 0.5) * beat, noise(0.04, 80, hp=2), 0.04, pan=0.4)
            if b % 2 == 1:
                for e, f in enumerate([ch[2] * 2, ch[1] * 4, ch[2] * 4]):
                    m.add(t0 + (3 + e / 3) * beat, bell(f, 0.6, 4), 0.06, pan=0.5)
    r = noise(0.8, 0, hp=4)
    r *= np.linspace(0, 1, len(r)) ** 3
    m.add(drop - 0.8, r, 0.05)
    m.whooshes(whooshes, 0.2)
    m.save(path, drive=1.4)


STYLES = {"lullaby": music_lullaby, "lofi": music_lofi, "dynamic": music_dynamic, "dombyra": music_dombyra}


# ============================ ВИДЕО-ХЕЛПЕРЫ ============================
def encode(out, dur, frame_fn, music_fn, drop, whooshes, clinic_at=None, clinic_len_=0.0):
    """clinic_at — с какой секунды ролика подмешать живой звук видео клиники."""
    audio = out + ".wav"
    music_fn(audio, dur, drop=drop, whooshes=whooshes)
    amap = ["-map", "0:v", "-map", "1:a"]
    extra = []
    if clinic_at is not None and S.CLINIC_VIDEO_GAIN > 0:
        dl = int(clinic_at * 1000)
        extra = ["-ss", str(S.CLINIC_VIDEO_IN), "-t", f"{clinic_len_:.2f}", "-i", os.path.join(ROOT, S.CLINIC_VIDEO)]
        amap = ["-filter_complex",
                f"[2:a]aformat=channel_layouts=stereo,volume={S.CLINIC_VIDEO_GAIN * 0.5},afade=t=in:d=0.3,"
                f"afade=t=out:st={clinic_len_ - 0.5:.2f}:d=0.5,adelay={dl}|{dl}[cl];"
                f"[1:a][cl]amix=inputs=2:duration=first:normalize=0[a]", "-map", "0:v", "-map", "[a]"]
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", audio] + extra + amap + ["-c:a", "aac", "-b:a", "192k",
           "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
           "-t", f"{dur:.2f}", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    total = int(dur * FPS)
    for i in range(total):
        proc.stdin.write(frame_fn(i / FPS).convert("RGB").tobytes())
    proc.stdin.close()
    proc.wait()
    os.remove(audio)
    print("Готово:", out, f"({dur:.1f} c)")


def photo_hook_frame(t, t_len, lines, hl):
    P = photo_layers()
    c = cover(photo(), W, H, zoom=1.14 + 0.1 * ease_in_out(prog(t, 0, t_len)), focus=(S.PHOTO_FOCUS[0], 0.2))
    c.alpha_composite(P["bottom"])
    c.alpha_composite(P["day"])
    kinetic(c, lines, t, 0.15, 250, 104, NAVY, CORAL, hl, marker=YELLOW + (150,))
    return c


# =========================== КОРОТКИЙ 7,5 с ===========================
SHORT = {
    "kz": {"sol": [["Севоранмен"], ["ұйқыда", "емдейміз"]], "sol_hl": {"ұйқыда"}, "cta": [["Жазылыңыз!"]]},
    "ru": {"sol": [["Лечим", "во", "сне"], ["под", "Севораном"]], "sol_hl": {"во", "сне"}, "cta": [["Запишитесь!"]]},
}


def render_short(lang):
    tx, mx, sh = TEXTS[lang], MIX[lang], SHORT[lang]
    TA, TB, dur = 2.2, 5.0, 7.5
    reader = S.ClinicReader(os.path.join(ROOT, S.CLINIC_VIDEO), 2.5)
    L = clinic_layers()

    def frame(t):
        if t < TA:
            c = photo_hook_frame(t, TA, mx["hook"], mx["hook_hl"])
        elif t < TB:
            c = reader.next().copy()
            c.alpha_composite(L["shade"])
            kinetic(c, sh["sol"], t, TA + 0.1, 380, 104, WHITE, YELLOW, sh["sol_hl"], stroke=4)
            a = ease_out(prog(t, TA + 0.2, 0.4))
            tag = S.CLINIC_NAME or tx["real_tag"]
            tw = int(font(34, "ExtraBold").getlength(tag)) + 80
            paste(c, round_box(tw, 70, 35, CORAL + (255,), shadow=False), W / 2, 250, a)
            paste(c, text_img(tag, 34, WHITE, "ExtraBold"), W / 2, 246, a)
        else:
            c = Image.new("RGBA", (W, H))
            draw_bg(c, t, 1.0)
            kinetic(c, sh["cta"], t, TB + 0.1, 330, 110, VIOLET_D, VIOLET_D, ())
            a = ease_out(prog(t, TB + 0.2, 0.4))
            paste(c, CLOUD, W / 2, 760, a, scale=0.5)
            paste(c, tooth_char(0, 1, 1, t), W / 2, 630, a, scale=0.38)
            zzz(c, W / 2 + 140, 560, t, a)
            S.cta_block(c, t, tx, 1000, TB + 0.3)
        for tc in (TA, TB):
            iris(c, t, tc, VIOLET)
        disclaimer(c, tx, col=(255, 255, 255, 220) if TA <= t < TB else NAVY + (170,))
        return c

    encode(os.path.join(OUT_DIR, f"sevoran_short_{lang}.mp4"), dur, frame, music_dynamic, TA, (TA, TB))
    reader.close()


# ===================== ВОПРОС РОДИТЕЛЯ — ОТВЕТ ВРАЧА =====================
QA = {
    "kz": {
        "hook": [["Ата-аналардың"], ["3", "сұрағы"]], "hook_hl": {"3", "сұрағы"},
        "parent": "Ата-ана", "doctor": "Дәрігер",
        "qa": [("Севоран деген не?",
                "Маска арқылы берілетін ингаляциялық наркоз. Бала тез ұйықтап, тез оянады."),
               ("Бұл қауіпсіз бе?",
                "Емдеу алдында анестезиолог баланы тексереді, процедура бойы мониторда бақылайды."),
               ("Неше жастан болады?",
                "Баланың жасы мен денсаулығына қарай анестезиолог кеңесте шешеді.")],
    },
    "ru": {
        "hook": [["3", "вопроса"], ["родителей"]], "hook_hl": {"3", "вопроса"},
        "parent": "Родитель", "doctor": "Врач",
        "qa": [("Что такое Севоран?",
                "Ингаляционный наркоз через маску. Ребёнок быстро засыпает и быстро просыпается."),
               ("Это безопасно?",
                "Перед лечением анестезиолог осматривает ребёнка и следит за ним по монитору всю процедуру."),
               ("С какого возраста?",
                "Решение принимает анестезиолог на консультации — с учётом возраста и здоровья.")],
    },
}


def qa_bg():
    if "bg" not in _qa:
        r = S.ClinicReader(os.path.join(ROOT, S.CLINIC_VIDEO), 5.0)
        fr = r.next()
        r.close()
        bg = fr.filter(ImageFilter.GaussianBlur(30))
        bg.alpha_composite(Image.new("RGBA", (W, H), NIGHT_TOP + (215,)))
        _qa["bg"] = bg
    return _qa["bg"]


_qa = {}


def bubble(c, text, x_side, y, a, scale, col, txt_col, size, label, label_col):
    lines = wrap(text, size, 840, "Bold" if txt_col == NAVY else "SemiBold")
    lh = int(size * 1.3)
    bw = min(W - 100, int(max(font(size, "Bold").getlength(l) for l in lines)) + 100)
    bh = len(lines) * lh + 70
    cx = 60 + bw / 2 if x_side == "left" else W - 60 - bw / 2
    paste(c, round_box(bw, bh, 44, col + (255,)), cx, y + bh / 2, a, scale)
    lx = 80 if x_side == "left" else W - 80 - font(30, "Bold").getlength(label)
    paste(c, text_img(label, 36, label_col, "Bold"), lx, y - 58, a, center=False)
    if scale > 0.98:
        for j, l in enumerate(lines):
            paste(c, text_img(l, size, txt_col, "Bold" if txt_col == NAVY else "SemiBold"),
                  cx - bw / 2 + 50, y + 30 + j * lh, a, center=False)
    return y + bh


def render_qa(lang):
    tx, q = TEXTS[lang], QA[lang]
    T0, step = 2.8, 5.2
    TD = T0 + step * len(q["qa"])
    dur = TD + 4.2

    def frame(t):
        if t < T0:
            c = photo_hook_frame(t, T0, q["hook"], q["hook_hl"])
        elif t < TD:
            c = qa_bg().copy()
            k = int((t - T0) // step)
            u = t - T0 - k * step
            ques, ans = q["qa"][k]
            out = 1 - ease_in_out(prog(u, step - 0.35, 0.3))
            # счётчик 1/3
            paste(c, round_box(190, 84, 42, YELLOW + (255,), shadow=False), W / 2, 330, out)
            paste(c, text_img(f"{k + 1} / {len(q['qa'])}", 44, NAVY, "ExtraBold"), W / 2, 326, out)
            # вопрос: печатается
            n_ch = int(len(ques) * clamp(u / 0.7))
            p = ease_back(prog(u, 0.0, 0.35))
            y = bubble(c, ques[:max(1, n_ch)], "left", 600, out * clamp(p), 1.0, WHITE, NAVY, 70, q["parent"], NAVY)
            # «печатает…» → ответ
            ya = y + 140
            if 0.9 < u < 1.5:
                dots = "•" * (1 + int(u * 6) % 3)
                paste(c, round_box(180, 96, 48, VIOLET + (255,)), W - 60 - 90, ya + 48, out)
                paste(c, text_img(dots.replace("•", "."), 64, WHITE, "ExtraBold"), W - 60 - 90, ya + 34, out)
            if u >= 1.5:
                pa = ease_back(prog(u, 1.5, 0.4))
                bubble(c, ans, "right", ya, out * clamp(pa * 2), 0.6 + 0.4 * pa, VIOLET, WHITE, 54, q["doctor"], VIOLET_D)
        else:
            c = Image.new("RGBA", (W, H))
            draw_bg(c, t, 1.0)
            S.scene4(c, t - TD + S.T4, tx)
        for tc in (T0, TD):
            iris(c, t, tc, VIOLET)
        disclaimer(c, tx)
        return c

    whoosh = [T0, TD] + [T0 + step * k for k in range(1, len(q["qa"]))]
    encode(os.path.join(OUT_DIR, f"sevoran_qa_{lang}.mp4"), dur, frame, music_lofi, T0, whoosh)


# ================= ФОТО «спокойный ребёнок» + видео клиники =================
CALM_PHOTO = "assets/calm_photo.jpg"
CALM_FOCUS = (0.60, 0.47)
CALM = {
    "kz": {"hook": [["Бала", "тыныш", "—"], ["сіз", "де", "тыныш"]], "hook_hl": {"тыныш"},
           "pill": "Севоран газымен емдеу"},
    "ru": {"hook": [["Ребёнок", "спокоен", "—"], ["и", "вы", "спокойны"]], "hook_hl": {"спокоен", "спокойны"},
           "pill": "Лечение под Севораном"},
}
_calm = {}


def calm_img():
    if "img" not in _calm:
        _calm["img"] = Image.open(os.path.join(ROOT, CALM_PHOTO)).convert("RGB")
        bg = cover(_calm["img"], W, H, zoom=1.15, focus=CALM_FOCUS).filter(ImageFilter.GaussianBlur(28))
        bg.alpha_composite(Image.new("RGBA", (W, H), NIGHT_TOP + (205,)))
        _calm["blur"] = bg
    return _calm["img"]


def render_calm(lang):
    tx, mx, cm = TEXTS[lang], MIX[lang], CALM[lang]
    TA = 3.2
    seg = S.clinic_len()
    TB = TA + seg
    dur = TB + 4.2
    reader = S.ClinicReader(os.path.join(ROOT, S.CLINIC_VIDEO), S.CLINIC_VIDEO_IN)
    P, L = photo_layers(), clinic_layers()
    sol_end = TA + 2.8
    caps_len = (TB - sol_end) / len(mx["caps"])

    def frame(t):
        if t < TA:                                         # спокойная девочка
            c = cover(calm_img(), W, H, zoom=1.05 + 0.12 * ease_in_out(prog(t, 0, TA)), focus=CALM_FOCUS)
            c.alpha_composite(P["bottom"])
            c.alpha_composite(P["day"])
            p = ease_back(prog(t, 0.1, 0.45))
            pw = int(font(36, "ExtraBold").getlength(cm["pill"])) + 80
            paste(c, round_box(pw, 76, 38, YELLOW + (255,)), W / 2, 190, clamp(p), p)
            paste(c, text_img(cm["pill"], 36, NAVY, "ExtraBold"), W / 2, 186, clamp(p), p)
            kinetic(c, cm["hook"], t, 0.4, 330, 104, NAVY, VIOLET_D, cm["hook_hl"], marker=YELLOW + (160,))
            dcol = NAVY + (170,)
        elif t < TB:                                       # видео лечения
            c = reader.next().copy()
            c.alpha_composite(L["shade"])
            a = ease_out(prog(t, TA + 0.2, 0.4)) * (1 - ease_in_out(prog(t, TB - 0.3, 0.3)))
            tag = S.CLINIC_NAME or tx["real_tag"]
            tw = int(font(34, "ExtraBold").getlength(tag)) + 100
            paste(c, round_box(tw, 70, 35, CORAL + (255,), shadow=False), W / 2, 260, a)
            paste(c, text_img(tag, 34, WHITE, "ExtraBold"), W / 2 + 16, 256, a)
            paste(c, round_box(18, 18, 9, WHITE + (255,), shadow=False), W / 2 - tw / 2 + 40, 260,
                  a * (0.55 + 0.45 * math.sin(t * 7)))
            paste(c, text_img(tx["real_tag"] if S.CLINIC_NAME else tx["address"], 34, WHITE, "SemiBold", 2),
                  W / 2, 335, a)
            if t < sol_end + 0.1:
                kinetic(c, mx["sol"], t, TA + 0.25, 520, 100, WHITE, YELLOW, mx["sol_hl"], stroke=4,
                        t_out=sol_end - 0.3)
            for k, (words, hl) in enumerate(mx["caps"]):
                st = sol_end + k * caps_len
                if st - 0.1 <= t < st + caps_len + 0.05:
                    kinetic(c, [words], t, st + 0.05, 1440, 88, WHITE, YELLOW, hl, step=0.11, max_w=W - 140,
                            t_out=st + caps_len - 0.3, stroke=4)
            bw = int((W - 200) * prog(t, TA, seg))
            paste(c, round_box(W - 200, 10, 5, (255, 255, 255, 90), shadow=False), W / 2, 1700, a)
            if bw > 10:
                paste(c, round_box(bw, 10, 5, YELLOW + (255,), shadow=False), 100, 1695, a, center=False)
            dcol = (255, 255, 255, 220)
        else:                                              # призыв на фоне размытого фото
            calm_img()
            c = _calm["blur"].copy()
            S.floating_stars(c, t, ease_out(prog(t, TB, 0.6)))
            S.scene4(c, t - TB + S.T4, tx)
            dcol = NAVY + (170,)
        for tc in (TA, TB):
            iris(c, t, tc, VIOLET)
        disclaimer(c, tx, col=dcol)
        return c

    encode(os.path.join(OUT_DIR, f"sevoran_calm_{lang}.mp4"), dur, frame, S.make_music_pop, TA, (TA, TB),
           clinic_at=TA, clinic_len_=seg)
    reader.close()


# ============ «Сторис-слайды» на фото спокойного ребёнка (без видео) ============
SLIDES = {
    "kz": {"hook": [["Шымкенттегі"], ["ата-аналарға!"]], "hook_hl": {"ата-аналарға!"},
           "hook_sub": "Балаңыздың тісін ұйқыда, қорқынышсыз емдейміз"},
    "ru": {"hook": [["Родители"], ["Шымкента!"]], "hook_hl": {"Шымкента!"},
           "hook_sub": "Лечим зубы детям во сне — без страха"},
}


def story_bars(c, t, n, seg, t0=0.0):
    gap, x0, y = 10, 50, 120
    bw = (W - 2 * x0 - gap * (n - 1)) / n
    for k in range(n):
        x = x0 + k * (bw + gap)
        paste(c, round_box(int(bw), 10, 5, (36, 33, 84, 70), shadow=False), x, y, center=False)
        fill = clamp((t - t0 - k * seg) / seg)
        if fill > 0.01:
            paste(c, round_box(max(10, int(bw * fill)), 10, 5, VIOLET + (255,), shadow=False), x, y, center=False)


def render_slides(lang):
    tx, mx, sl = TEXTS[lang], MIX[lang], SLIDES[lang]
    calm_img()
    n, seg = 5, 2.7
    dur = n * seg + 0.6
    P = photo_layers()
    crops = [(1.05, (0.60, 0.47)), (1.35, (0.62, 0.42)), (1.25, (0.75, 0.40)), (1.2, (0.45, 0.55))]
    shade = S.fade_overlay(W, H, (24, 16, 60), 1050, 1920, 0, 200)

    def slide_bg(k, u):
        z, f = crops[k % len(crops)]
        return cover(_calm["img"], W, H, zoom=z + 0.06 * u / seg, focus=f)

    def slide(k, t, u):
        if k == 0:                                        # 1) крючок
            c = slide_bg(0, u)
            c.alpha_composite(P["day"])
            kinetic(c, sl["hook"], t, 0.15, 300, 110, NAVY, VIOLET_D, sl["hook_hl"], marker=YELLOW + (160,))
            a = ease_out(prog(u, 0.9, 0.4))
            sub = sl["hook_sub"]
            for j, ln in enumerate(wrap(sub, 46, W - 160, "SemiBold")):
                paste(c, text_img(ln, 46, NAVY, "SemiBold"), W / 2, 560 + j * 60, a)
        elif k <= 3:                                      # 2–4) шаги
            c = slide_bg(k, u)
            c.alpha_composite(shade)
            p = ease_back(prog(u, 0.1, 0.45))
            tt = " ".join(mx["steps_title"][0])
            tw = int(font(40, "ExtraBold").getlength(tt)) + 90
            paste(c, round_box(tw, 84, 42, YELLOW + (255,)), W / 2, 260, clamp(p), p)
            paste(c, text_img(tt, 40, NAVY, "ExtraBold"), W / 2, 256, clamp(p), p)
            pc = ease_out(prog(u, 0.25, 0.5))
            y = 1450 + (1 - pc) * 300
            paste(c, round_box(960, 300, 54, (255, 255, 255, 250)), W / 2, y, pc)
            paste(c, S.step_icon(k - 1, t, 190), W / 2 - 480 + 150, y, pc, scale=0.7 + 0.3 * ease_back(prog(u, 0.4, 0.5)))
            paste(c, round_box(70, 70, 35, CORAL + (255,), shadow=False), W / 2 - 480 + 70, y - 100, pc)
            paste(c, text_img(str(k), 40, WHITE, "ExtraBold"), W / 2 - 480 + 70, y - 104, pc)
            lines = wrap(mx["steps"][k - 1], 54, 600, "Bold")
            for j, ln in enumerate(lines):
                st = 0.5 + j * 0.15
                al = pc * ease_out(prog(u, st, 0.35))
                paste(c, text_img(ln, 54, NAVY, "Bold"), W / 2 - 480 + 280 + (1 - al) * 40,
                      y - len(lines) * 35 + j * 70 - 6, al, center=False)
        else:                                             # 5) призыв
            c = _calm["blur"].copy()
            S.floating_stars(c, t, ease_out(prog(u, 0, 0.6)))
            kinetic(c, [tx["cta"][0:1], tx["cta"][1:2]], t, k * seg + 0.1, 360, 104, NAVY, VIOLET_D, set(tx["cta"][1:2]))
            a = ease_out(prog(u, 0.2, 0.4))
            paste(c, CLOUD, W / 2, 960, a, scale=0.5)
            paste(c, tooth_char(0, 1, 1, t), W / 2, 830, a, scale=0.38 * (1 + 0.02 * math.sin(t * 2.4)))
            zzz(c, W / 2 + 140, 770, t, a)
            S.cta_block(c, t, tx, 1190, k * seg + 0.4)
        return c

    def frame(t):
        k = min(n - 1, int(t // seg))
        u = t - k * seg
        c = slide(k, t, u)
        sw = 0.28
        if k > 0 and u < sw:                              # «свайп»: новый слайд въезжает справа
            prev = slide(k - 1, t, seg + u)
            p = ease_in_out(u / sw)
            mixed = Image.new("RGBA", (W, H))
            mixed.alpha_composite(prev, (int(-W * p * 0.35), 0))
            mixed.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(90 * p))))
            mixed.alpha_composite(c, (int(W * (1 - p)), 0))
            c = mixed
        story_bars(c, t, n, seg)
        dark = 1 <= k <= 3 and not (u < 0.28)
        disclaimer(c, tx, col=(255, 255, 255, 220) if dark else NAVY + (170,))
        return c

    encode(os.path.join(OUT_DIR, f"sevoran_slides_{lang}.mp4"), dur, frame, music_lofi, seg,
           tuple(seg * k for k in range(1, n)))


def render_calm_makets():
    """Макеты поста 4:5 и сторис с фото спокойного ребёнка."""
    calm_img()
    saved = (S.photo, S.PHOTO_FOCUS)
    S.photo, S.PHOTO_FOCUS = (lambda: _calm["img"]), CALM_FOCUS
    try:
        for lang in TEXTS:
            old = TEXTS[lang]["photo_hook"]
            TEXTS[lang]["photo_hook"] = " ".join(" ".join(l) for l in CALM[lang]["hook"])
            S.maket_photo_post(lang).save(os.path.join(OUT_DIR, f"sevoran_calm_post_{lang}.png"))
            S.maket_photo_story(lang).save(os.path.join(OUT_DIR, f"sevoran_calm_story_{lang}.png"))
            TEXTS[lang]["photo_hook"] = old
    finally:
        S.photo, S.PHOTO_FOCUS = saved
    print("Макеты: out/sevoran_calm_post_*.png, out/sevoran_calm_story_*.png")


# ===== «WARM»: анимация в цветах фото (крем, карамель, какао) + видео клиники =====
CREAM, LINEN, PEACH = (248, 240, 233), (229, 216, 203), (230, 196, 170)
CARAMEL, TERRA, COCOA, ROSE = (202, 146, 108), (178, 108, 74), (94, 67, 52), (205, 125, 120)
WARM_GRADE = "colorbalance=rs=0.06:gs=0.02:bs=-0.07:rm=0.04:bm=-0.05,eq=saturation=0.92:contrast=1.03:brightness=0.02"

WARM = {
    "kz": {
        "label": "ASYLBEK DENTAL · Шымкент",
        "hook": ["Тіс емдеу", "енді қорқынышты емес"],
        "sev": ["Севоран —", "жеңіл ұйқы,", "жайлы емдеу"],
        "sev_sub": "маска арқылы берілетін ингаляциялық наркоз",
        "clinic_label": "Біздің клиникада · нақты емдеу",
        "caps": ["Бала маска арқылы ұйықтайды", "Дәрігер мен анестезиолог — бірге", "Бір ұйқыда — бірнеше тіс"],
        "cta": ["Балаңыздың тісін", "қамқорлықпен емдейік"],
    },
    "ru": {
        "label": "ASYLBEK DENTAL · Шымкент",
        "hook": ["Лечить зубы", "больше не страшно"],
        "sev": ["Севоран —", "лёгкий сон,", "бережное лечение"],
        "sev_sub": "ингаляционный наркоз через маску",
        "clinic_label": "В нашей клинике · реальное лечение",
        "caps": ["Малыш засыпает через маску", "Врач и анестезиолог — вместе", "За один сон — несколько зубов"],
        "cta": ["Позаботимся", "о зубках малыша"],
    },
}
_wm = {}


def warm_bg(t):
    if "bg" not in _wm:
        _wm["bg"] = S.grad((252, 246, 240), (240, 228, 216))
    c = _wm["bg"].copy()
    lay = Image.new("RGBA", (W // 4, H // 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for x, y, r, col, ph in [(150, 300, 230, PEACH, 0), (950, 700, 260, LINEN, 1.5), (120, 1400, 220, ROSE, 3.0),
                             (980, 1650, 240, PEACH, 4.2)]:
        x += 50 * math.sin(t * 0.5 + ph)
        y += 60 * math.cos(t * 0.4 + ph)
        d.ellipse(((x - r) / 4, (y - r) / 4, (x + r) / 4, (y + r) / 4), fill=col + (70 if col != ROSE else 35,))
    c.alpha_composite(lay.filter(ImageFilter.GaussianBlur(16)).resize((W, H), Image.BILINEAR))
    return c


def arch_mask(w, h, ss=2):
    m = Image.new("L", (w * ss, h * ss), 0)
    d = ImageDraw.Draw(m)
    d.rounded_rectangle((0, w * ss // 2, w * ss - 1, h * ss - 1), 56 * ss, fill=255)
    d.ellipse((0, 0, w * ss - 1, w * ss - 1), fill=255)
    return m.resize((w, h), Image.LANCZOS)


def arch_frame(w, h, border=16):
    key = ("frame", w, h)
    if key not in _wm:
        pad = 60
        big = arch_mask(w + 2 * border, h + 2 * border)
        sh = Image.new("L", (w + 2 * border + 2 * pad, h + 2 * border + 2 * pad), 0)
        sh.paste(big, (pad, pad + 18))
        sh = sh.filter(ImageFilter.GaussianBlur(22)).point(lambda v: int(v * 0.35))
        img = Image.new("RGBA", sh.size, COCOA + (0,))
        img.putalpha(sh)
        white = Image.new("RGBA", big.size, (255, 252, 248, 0))
        white.putalpha(big)
        img.alpha_composite(white, (pad, pad))
        _wm[key] = (img, arch_mask(w, h), pad + border)
    return _wm[key]


def framed(c, img, cx, cy, w, h, zoom, focus, a=1.0, scale=1.0):
    frame, mask, off = arch_frame(w, h)
    lay = frame.copy()
    ph = cover(img, w, h, zoom=zoom, focus=focus)
    ph.putalpha(mask)
    lay.alpha_composite(ph, (off, off))
    paste(c, lay, cx, cy, a, scale)


def rounded_video(c, fr, cx, cy, w, h, a=1.0, scale=1.0):
    key = ("rv", w, h)
    if key not in _wm:
        m = Image.new("L", (w * 2, h * 2), 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), 110, fill=255)
        _wm[key] = m.resize((w, h), Image.LANCZOS)
    lay = Image.new("RGBA", (w + 32, h + 32), (0, 0, 0, 0))
    paste(lay, round_box(w + 32, h + 32, 70, (255, 252, 248, 255), shadow=False), 0, 0, center=False)
    v = cover(fr, w, h, focus=(0.5, 0.42))
    v.putalpha(_wm[key])
    lay.alpha_composite(v, (16, 16))
    sh = round_box(w + 32, h + 32, 70, (0, 0, 0, 0))
    paste(c, sh, cx, cy, a, scale)
    paste(c, lay, cx, cy, a, scale)


def reveal(c, text, size, col, cx, cy, p, weight="Bold"):
    """Текст «поднимается» из-под невидимой маски."""
    if p <= 0:
        return
    im = text_img(text, size, col, weight)
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    lay.alpha_composite(im, (0, int((1 - ease_out(p)) * im.height)))
    paste(c, lay, cx, cy, clamp(p * 2))


def underline(c, cx, cy, width, p, col=CARAMEL, thick=9):
    if p <= 0:
        return
    pts = [(cx - width / 2 + width * u, cy + 7 * math.sin(u * math.pi * 2.2)) for u in np.linspace(0, ease_in_out(p), 40)]
    lay = Image.new("RGBA", c.size, (0, 0, 0, 0))
    if len(pts) > 1:
        ImageDraw.Draw(lay).line(pts, fill=col + (255,), width=thick, joint="curve")
    c.alpha_composite(lay)


def line_moon(c, cx, cy, p, t, r=110):
    """Линейная луна и звёзды «рисуются» тонкой линией."""
    if p <= 0:
        return
    s = 2
    n = r * 4
    lay = Image.new("RGBA", (n * s, n * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    o = n * s / 2
    end = 360 * ease_in_out(p)
    d.arc((o - r * s, o - r * s, o + r * s, o + r * s), 60, 60 + end * 0.72, fill=CARAMEL + (255,), width=7 * s)
    if p > 0.5:
        d.arc((o - r * 0.55 * s, o - r * 1.05 * s, o + r * 1.25 * s, o + r * 0.75 * s), 105,
              105 + 150 * ease_in_out((p - 0.5) * 2), fill=CARAMEL + (255,), width=7 * s)
    for k, (dx, dy, sr) in enumerate([(1.5, -0.9, 22), (1.9, -0.1, 14), (1.25, 0.55, 12)]):
        q = clamp((p - 0.4 - k * 0.15) / 0.3)
        if q > 0:
            tw = 0.75 + 0.25 * math.sin(t * 4 + k)
            S.sparkle(d, o + dx * r * s * 0.8, o + dy * r * s, sr * s * q * tw, ROSE + (255,))
    paste(c, lay.resize((n, n), Image.LANCZOS), cx, cy)


def curtain(c, t, tc, col=PEACH, d=0.35):
    """Тёплая «шторка»: панель поднимается снизу, закрывает кадр и уходит вверх."""
    if tc - d < t < tc:
        h = int(H * ease_in_out(prog(t, tc - d, d)))
        c.alpha_composite(Image.new("RGBA", (W, h), col + (255,)), (0, H - h))
    elif tc <= t < tc + d:
        h = int(H * (1 - ease_in_out(prog(t, tc, d))))
        if h > 0:
            c.alpha_composite(Image.new("RGBA", (W, h), col + (255,)), (0, 0))


def warm_label(c, text, y, a, col=TERRA):
    tw = int(font(32, "SemiBold").getlength(text)) + 70
    paste(c, round_box(tw, 66, 33, (255, 252, 248, 235), shadow=False), W / 2, y, a)
    paste(c, text_img(text, 32, col, "SemiBold"), W / 2, y - 4, a)


def render_warm(lang):
    tx, wm = TEXTS[lang], WARM[lang]
    calm_img()
    TA, TB = 3.4, 6.6
    seg = S.clinic_len()
    TC = TB + seg
    dur = TC + 4.6
    reader = S.ClinicReader(os.path.join(ROOT, S.CLINIC_VIDEO), S.CLINIC_VIDEO_IN, grade=WARM_GRADE)
    cap_len = seg / len(wm["caps"])

    def frame(t):
        if t < TA:                                         # 1) фото в арке + крючок
            c = warm_bg(t)
            a = ease_out(prog(t, 0.0, 0.6))
            reveal(c, wm["label"], 32, TERRA, W / 2, 150, prog(t, 0.1, 0.5), "SemiBold")
            sz1 = fit(wm["hook"][0], 100)
            sz2 = fit(wm["hook"][1], 86)
            reveal(c, wm["hook"][0], sz1, COCOA, W / 2, 270, prog(t, 0.25, 0.55))
            reveal(c, wm["hook"][1], sz2, TERRA, W / 2, 385, prog(t, 0.45, 0.55))
            underline(c, W / 2, 445, font(sz2, "Bold").getlength(wm["hook"][1]) * 0.9, prog(t, 0.9, 0.6))
            framed(c, _calm["img"], W / 2, 1150 + (1 - a) * 120, 800, 1120,
                   1.05 + 0.1 * ease_in_out(prog(t, 0, TA)), CALM_FOCUS, a)
        elif t < TB:                                       # 2) Севоран — лёгкий сон
            c = warm_bg(t)
            u = t - TA
            for k, line in enumerate(wm["sev"]):
                col = TERRA if k == 0 else COCOA
                reveal(c, line, fit(line, 112), col, W / 2, 520 + k * 140, prog(u, 0.15 + k * 0.22, 0.55))
            underline(c, W / 2, 1000, 520, prog(u, 1.0, 0.6), ROSE)
            reveal(c, wm["sev_sub"], fit(wm["sev_sub"], 42, "Medium", W - 160), COCOA, W / 2, 1080,
                   prog(u, 1.1, 0.5), "Medium")
            line_moon(c, W / 2, 1400, prog(u, 0.6, 1.6), t)
        elif t < TC:                                       # 3) видео клиники в рамке
            c = warm_bg(t)
            fr = reader.next()
            u = t - TB
            a = ease_out(prog(u, 0, 0.5)) * (1 - ease_in_out(prog(t, TC - 0.35, 0.3)))
            warm_label(c, wm["clinic_label"], 175, a)
            rounded_video(c, fr, W / 2, 880, 900, 1240, a, 0.94 + 0.06 * ease_out(prog(u, 0, 0.6)))
            k = min(len(wm["caps"]) - 1, int(u // cap_len))
            cu = u - k * cap_len
            cap = wm["caps"][k]
            out = 1 - ease_in_out(prog(cu, cap_len - 0.3, 0.3))
            lines = wrap(cap, 60, W - 140, "Bold")
            for j, ln in enumerate(lines):
                reveal(c, ln, 60, COCOA, W / 2, 1610 + j * 74 - (len(lines) - 1) * 37, prog(cu, 0.1 + j * 0.1, 0.45) * out)
            underline(c, W / 2, 1610 + len(lines) * 37 + 16, 260, prog(cu, 0.45, 0.5) * out, CARAMEL, 7)
            # точки-индикатор
            for j in range(len(wm["caps"])):
                col = TERRA if j == k else LINEN
                paste(c, round_box(16 if j != k else 44, 16, 8, col + (255,), shadow=False),
                      W / 2 + (j - 1) * 50, 1765, a)
        else:                                              # 4) призыв
            c = warm_bg(t)
            u = t - TC
            reveal(c, wm["label"], 32, TERRA, W / 2, 150, prog(u, 0.1, 0.5), "SemiBold")
            reveal(c, wm["cta"][0], fit(wm["cta"][0], 92), COCOA, W / 2, 260, prog(u, 0.2, 0.5))
            reveal(c, wm["cta"][1], fit(wm["cta"][1], 92), TERRA, W / 2, 370, prog(u, 0.35, 0.5))
            a = ease_out(prog(u, 0.2, 0.6))
            framed(c, _calm["img"], W / 2, 820, 520, 700, 1.25, (0.62, 0.45), a, 0.9 + 0.1 * a)
            p = ease_back(prog(u, 0.7, 0.6))
            if p > 0:
                pulse = 1 + 0.035 * math.sin(u * 2 * math.pi * 1.4) * prog(u, 1.3, 0.3)
                paste(c, round_box(720, 150, 75, TERRA + (255,)), W / 2, 1330, clamp(p), p * pulse)
                paste(c, text_img(tx["button"], fit(tx["button"], 58, "ExtraBold", 600), WHITE, "ExtraBold"),
                      W / 2, 1325, clamp(p), p * pulse)
                # блик по кнопке
                sx = -400 + 1200 * ((u * 0.6) % 1)
                if p >= 0.99:
                    gl = Image.new("RGBA", (720, 150), (0, 0, 0, 0))
                    ImageDraw.Draw(gl).polygon([(sx, 0), (sx + 60, 0), (sx - 20, 150), (sx - 80, 150)],
                                               fill=(255, 255, 255, 70))
                    m = Image.new("L", (720 * 2, 300), 0)
                    ImageDraw.Draw(m).rounded_rectangle((0, 0, 1439, 299), 150, fill=255)
                    gl.putalpha(Image.fromarray(np.minimum(np.array(gl.getchannel("A")),
                                                           np.array(m.resize((720, 150))))))
                    paste(c, gl, W / 2, 1330, 1.0, pulse)
            a2 = ease_out(prog(u, 1.0, 0.5))
            y = 1470
            for line, sz, wt, col in ((S.CLINIC_NAME, 50, "ExtraBold", TERRA), (tx["address"], 38, "Medium", COCOA),
                                      (S.CLINIC_PHONE, 44, "Bold", TERRA)):
                if line:
                    paste(c, text_img(line, sz, col, wt), W / 2, y + (1 - a2) * 30, a2)
                    y += sz + 22
        curtain(c, t, TA, PEACH)
        curtain(c, t, TB, LINEN)
        curtain(c, t, TC, PEACH)
        disclaimer(c, tx, col=COCOA + (170,))
        return c

    encode(os.path.join(OUT_DIR, f"sevoran_warm_{lang}.mp4"), dur, frame, music_warm, TA, (TA, TB, TC),
           clinic_at=TB, clinic_len_=seg)
    reader.close()


def fit(text, size, weight="Bold", max_w=W - 120):
    return S.fit_size(text, size, max_w, weight)


# ======= «SMILE»: стикеры, конфетти, страх → улыбка + видео клиники =======
SMILE_PHOTO = "assets/smile_photo.jpg"
SMILE_FOCUS = (0.57, 0.52)
BLUE, BLUE_D, SKY_L, SUN = (96, 138, 232), (38, 66, 160), (220, 232, 255), (255, 206, 72)
CANDY = (255, 128, 160)
SMILE = {
    "kz": {"fear": "Қорқыныш", "joy": "Күлкі!", "hook": [["Қорқыныштан", "—"], ["күлкіге!"]], "hook_hl": {"күлкіге!"},
           "caps": [["Біздің клиникада", "нақты емдеу"], ["Бала тыныш", "ұйықтайды"], ["Дәрігерлер жұмыста"]],
           "title": [["Біз", "үшін", "бастысы", "—"], ["бала", "күлкісі"]], "title_hl": {"күлкісі"},
           "chips": ["Маска арқылы — инесіз", "Анестезиолог бақылайды", "Бір келуде — барлық тіс"],
           "cta": [["Балаңыздың"], ["күлкісі", "үшін!"]], "cta_hl": {"күлкісі"}, "badge": "СЕВОРАН"},
    "ru": {"fear": "Страх", "joy": "Улыбка!", "hook": [["От", "страха", "—"], ["к", "улыбке!"]], "hook_hl": {"улыбке!"},
           "caps": [["Реальное лечение", "в нашей клинике"], ["Малыш", "спокойно спит"], ["Врачи за работой"]],
           "title": [["Для", "нас", "главное", "—"], ["улыбка", "ребёнка"]], "title_hl": {"улыбка"},
           "chips": ["Через маску — без уколов", "Анестезиолог следит", "Все зубы — за один визит"],
           "cta": [["Ради", "улыбки"], ["вашего", "малыша!"]], "cta_hl": {"улыбки"}, "badge": "СЕВОРАН"},
}
_sm = {}


def smile_imgs():
    if not _sm:
        _sm["joy"] = Image.open(os.path.join(ROOT, SMILE_PHOTO)).convert("RGB")
        fear = photo()
        g = fear.convert("L").convert("RGB")
        _sm["fear"] = Image.blend(fear, g, 0.65)                       # «страх» — почти ч/б
        bg = cover(_sm["joy"], W, H, zoom=1.2, focus=SMILE_FOCUS).filter(ImageFilter.GaussianBlur(26))
        bg.alpha_composite(Image.new("RGBA", (W, H), SKY_L + (200,)))
        _sm["blur"] = bg
        _sm["top"] = S.fade_overlay(W, H, (255, 255, 255), 420, 860, 240, 0)
        _sm["bot"] = S.fade_overlay(W, H, (16, 28, 80), 1250, 1920, 0, 210)
    return _sm


def sticker(c, text, cx, cy, size, bg, fg, p, angle=0.0, wobble=0.0):
    """Наклейка: плашка с белой обводкой и тенью; появляется с отскоком."""
    if p <= 0:
        return
    key = ("st", text, size, bg, fg)
    if key not in _sm:
        f = font(size, "ExtraBold")
        tw = int(f.getlength(text))
        w, h = tw + size * 2, int(size * 1.9)
        img = Image.new("RGBA", (w + 24, h + 24), (0, 0, 0, 0))
        img.alpha_composite(round_box(w + 24, h + 24, (h + 24) // 2, (255, 255, 255, 255), shadow=False))
        img.alpha_composite(round_box(w, h, h // 2, bg + (255,), shadow=False), (12, 12))
        ti = text_img(text, size, fg, "ExtraBold")
        img.alpha_composite(ti, (12 + (w - ti.width) // 2, 12 + (h - ti.height) // 2))
        sh = round_box(w + 24, h + 24, (h + 24) // 2, (0, 0, 0, 0))
        out = sh.copy()
        out.alpha_composite(img, (40, 40))
        _sm[key] = out
    sc = ease_back(p)
    paste(c, _sm[key], cx, cy, clamp(p * 2), sc, angle=angle + wobble)


def burst(c, cx, cy, t0, t, n=14, cols=(SUN, CANDY, BLUE, WHITE)):
    u = t - t0
    if u < 0 or u > 1.2:
        return
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for k in range(n):
        ang = k / n * 2 * math.pi + 0.3
        dist = 60 + 330 * ease_out(u / 1.2)
        x, y = cx + math.cos(ang) * dist, cy + math.sin(ang) * dist
        r = (22 if k % 2 else 14) * (1 - u / 1.2)
        col = cols[k % len(cols)]
        S.star(d, x, y, r, col + (255,)) if k % 3 else d.ellipse((x - r * .6, y - r * .6, x + r * .6, y + r * .6), fill=col + (255,))
    c.alpha_composite(lay)


def confetti(c, t, t0, a=1.0):
    u = t - t0
    if u < 0:
        return
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rng = np.random.default_rng(21)
    for k in range(46):
        x0, sp, ph, sz = rng.uniform(0, W), rng.uniform(260, 520), rng.uniform(0, 6), rng.uniform(14, 26)
        y = -60 + (u * sp + rng.uniform(0, 400)) % (H + 120)
        x = x0 + 40 * math.sin(u * 2 + ph)
        col = [SUN, CANDY, BLUE, (120, 220, 170)][k % 4]
        piece = Image.new("RGBA", (int(sz * 2), int(sz)), col + (int(230 * a),))
        piece = piece.rotate((u * 220 + ph * 60) % 360, expand=True)
        lay.alpha_composite(piece, (int(x), int(y)))
    c.alpha_composite(lay)


def badge_round(c, text, cx, cy, r, t, a):
    key = ("badge", text, r)
    if key not in _sm:
        s = 2
        n = r * 2 * s
        img = Image.new("RGBA", (n + 40, n + 40), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        pts = []
        for k in range(48):     # «зубчатый» край наклейки
            ang = k / 48 * 2 * math.pi
            rr = (r if k % 2 == 0 else r * 0.92) * s
            pts.append((n / 2 + 20 + rr * math.cos(ang), n / 2 + 20 + rr * math.sin(ang)))
        d.polygon(pts, fill=SUN + (255,))
        f = font(int(r * 0.34) * s, "Black")
        tw = f.getlength(text)
        d.text((n / 2 + 20 - tw / 2, n / 2 + 20 - r * 0.32 * s), text, font=f, fill=BLUE_D)
        S.star(d, n / 2 + 20, n / 2 + 20 + r * 0.42 * s, r * 0.16 * s, (255, 255, 255, 255))
        _sm[key] = img.resize(((n + 40) // s, (n + 40) // s), Image.LANCZOS)
    paste(c, _sm[key], cx, cy, a, ease_back(a), angle=8 * math.sin(t * 1.5))


def render_smile(lang):
    tx, sm = TEXTS[lang], SMILE[lang]
    I = smile_imgs()
    TA = 3.4
    seg = S.clinic_len()
    TB = TA + seg
    TC = TB + 4.2
    dur = TC + 4.4
    reader = S.ClinicReader(os.path.join(ROOT, S.CLINIC_VIDEO), S.CLINIC_VIDEO_IN,
                            grade="eq=saturation=1.12:contrast=1.05:brightness=0.02")
    L = clinic_layers()
    cap_len = seg / len(sm["caps"])

    def joy_frame(t, zoom):
        return cover(I["joy"], W, H, zoom=zoom, focus=SMILE_FOCUS)

    def frame(t):
        if t < TA:                                       # 1) страх → улыбка
            fear = cover(I["fear"], W, H, zoom=1.14 + 0.05 * t, focus=(S.PHOTO_FOCUS[0], 0.2))
            joy = joy_frame(t, 1.1 + 0.04 * t)
            p = ease_in_out(prog(t, 1.4, 0.5))              # диагональная шторка
            if p <= 0:
                c = fear
            elif p >= 1:
                c = joy
            else:
                m = Image.new("L", (W, H), 0)
                off = -H + p * (W + 2 * H)
                ImageDraw.Draw(m).polygon([(off, H), (off + H, 0), (-W, 0), (-W, H)], fill=255)
                c = fear.copy()
                j = joy.copy()
                j.putalpha(m)
                c.alpha_composite(j)
                lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                ImageDraw.Draw(lay).line([(off, H), (off + H, 0)], fill=SUN + (255,), width=26)
                c.alpha_composite(lay)
            c.alpha_composite(I["top"])
            if t < 1.6:
                sticker(c, sm["fear"], 300, 1150, 52, (120, 120, 130), WHITE, prog(t, 0.2, 0.4) * (1 - prog(t, 1.4, 0.2)),
                        angle=-8, wobble=2 * math.sin(t * 30))
            sticker(c, sm["joy"], 760, 1200, 60, SUN, BLUE_D, prog(t, 1.8, 0.45), angle=7, wobble=3 * math.sin(t * 3))
            burst(c, 760, 1200, 1.8, t)
            kinetic(c, sm["hook"], t, 0.2, 260, 110, BLUE_D, BLUE, sm["hook_hl"], step=0.15,
                    marker=SUN + (170,))
        elif t < TB:                                     # 2) видео клиники
            c = reader.next().copy()
            c.alpha_composite(I["bot"])
            u = t - TA
            badge_round(c, sm["badge"], 880, 330, 120, t, ease_out(prog(u, 0.3, 0.5)) * (1 - prog(t, TB - 0.3, 0.3)))
            k = min(len(sm["caps"]) - 1, int(u // cap_len))
            cu = u - k * cap_len
            out = 1 - ease_in_out(prog(cu, cap_len - 0.25, 0.25))
            lines = sm["caps"][k]
            cols = [(BLUE, WHITE), (SUN, BLUE_D), (CANDY, WHITE)]
            for j, ln in enumerate(lines):
                bg, fg = cols[(k + j) % 3]
                sticker(c, ln, W / 2 + (j * 2 - 1) * 30 * (len(lines) > 1), 1450 + j * 130,
                        54, bg, fg, prog(cu, 0.1 + j * 0.15, 0.4) * out, angle=(-3 if (k + j) % 2 else 3))
        elif t < TC:                                     # 3) улыбка + «наклейки»-преимущества
            u = t - TB
            c = joy_frame(t, 1.18 + 0.05 * u / 4)
            c.alpha_composite(I["top"])
            kinetic(c, sm["title"], t, TB + 0.15, 230, 88, BLUE_D, BLUE, sm["title_hl"], marker=SUN + (170,),
                    t_out=TC - 0.3)
            spots = [(380, 1360, -5), (700, 1530, 4), (400, 1700, -3)]
            cols = [(BLUE, WHITE), (SUN, BLUE_D), (CANDY, WHITE)]
            for k, chip in enumerate(sm["chips"]):
                x, y, ang = spots[k]
                bg, fg = cols[k]
                sz = 46
                while font(sz, "ExtraBold").getlength(chip) > 720 and sz > 30:
                    sz -= 2
                x = min(max(x, 60 + font(sz, "ExtraBold").getlength(chip) / 2 + sz),
                        W - 60 - font(sz, "ExtraBold").getlength(chip) / 2 - sz)
                p = prog(u, 0.6 + k * 0.45, 0.45) * (1 - prog(t, TC - 0.3, 0.3))
                sticker(c, chip, x, y + 8 * math.sin(t * 2 + k), sz, bg, fg, p, angle=ang)
                burst(c, x, y, TB + 0.6 + k * 0.45, t, n=10)
        else:                                            # 4) призыв + конфетти
            u = t - TC
            c = I["blur"].copy()
            confetti(c, t, TC, ease_out(prog(u, 0, 0.5)))
            kinetic(c, sm["cta"], t, TC + 0.15, 300, 104, BLUE_D, BLUE, sm["cta_hl"], marker=SUN + (170,))
            a = ease_out(prog(u, 0.3, 0.5))
            # круглое фото-«наклейка»
            ph = cover(I["joy"], 460, 460, zoom=1.6, focus=(0.56, 0.5))
            m = Image.new("L", (920, 920), 0)
            ImageDraw.Draw(m).ellipse((0, 0, 919, 919), fill=255)
            ph.putalpha(m.resize((460, 460), Image.LANCZOS))
            ring = round_box(500, 500, 250, (255, 255, 255, 255))
            paste(c, ring, W / 2, 790, a, ease_back(prog(u, 0.3, 0.5)), angle=-4)
            paste(c, ph, W / 2, 790, a, ease_back(prog(u, 0.3, 0.5)), angle=-4)
            badge_round(c, sm["badge"], W / 2 + 230, 600, 90, t, ease_out(prog(u, 0.8, 0.4)))
            p = ease_back(prog(u, 0.7, 0.6))
            if p > 0:
                pulse = 1 + 0.04 * math.sin(u * 2 * math.pi * 1.6) * prog(u, 1.3, 0.3)
                paste(c, round_box(760, 160, 80, BLUE + (255,)), W / 2, 1200, clamp(p), p * pulse, angle=-2)
                paste(c, text_img(tx["button"], fit(tx["button"], 64, "ExtraBold", 620), WHITE, "ExtraBold"),
                      W / 2, 1194, clamp(p), p * pulse, angle=-2)
            a2 = ease_out(prog(u, 1.0, 0.5))
            y = 1360
            for line, sz, wt, col in ((S.CLINIC_NAME, 52, "ExtraBold", BLUE_D), (tx["address"], 38, "SemiBold", NAVY),
                                      (S.CLINIC_PHONE, 44, "Bold", BLUE_D)):
                if line:
                    paste(c, text_img(line, sz, col, wt), W / 2, y + (1 - a2) * 30, a2)
                    y += sz + 22
        for tc in (TA, TB, TC):
            iris(c, t, tc, BLUE if tc != TB else SUN)
        disclaimer(c, tx, col=(255, 255, 255, 225) if TA <= t < TB else NAVY + (170,))
        return c

    encode(os.path.join(OUT_DIR, f"sevoran_smile_{lang}.mp4"), dur, frame, music_marimba, TA, (TA, TB, TC),
           clinic_at=TA, clinic_len_=seg)
    reader.close()


# ======================= МАКЕТЫ: smile и warm =======================
def contacts_block(c, tx, y, cols, sizes=(48, 34, 40), cx=W / 2, center=True):
    for line, sz, wt, col in ((S.CLINIC_NAME, sizes[0], "ExtraBold", cols[0]), (tx["address"], sizes[1], "SemiBold", cols[1]),
                              (S.CLINIC_PHONE, sizes[2], "Bold", cols[0])):
        if line:
            paste(c, text_img(line, sz, col, wt), cx, y, center=center)
            y += sz + 16
    return y


def button(c, text, cx, cy, w, h, col, size):
    paste(c, round_box(w, h, h // 2, col + (255,)), cx, cy)
    paste(c, text_img(text, fit(text, size, "ExtraBold", w - 80), WHITE, "ExtraBold"), cx, cy - 5)


def smile_story(lang):
    tx, sm = TEXTS[lang], SMILE[lang]
    I = smile_imgs()
    c = cover(I["joy"], W, H, zoom=1.0, focus=(SMILE_FOCUS[0], 0.5))
    c.alpha_composite(S.fade_overlay(W, H, (255, 255, 255), 330, 720, 235, 0))
    kinetic(c, sm["hook"], 99, 0, 210, 112, BLUE_D, BLUE, sm["hook_hl"], marker=SUN + (170,))
    badge_round(c, sm["badge"], 905, 1380, 110, 0.6, 1.0)
    cols = [(BLUE, WHITE), (SUN, BLUE_D), (CANDY, WHITE)]
    for k, (chip, (x, y, ang)) in enumerate(zip(sm["chips"], [(400, 470, -4), (680, 585, 3), (420, 700, -3)])):
        sz = 42
        hw = font(sz, "ExtraBold").getlength(chip) / 2 + sz + 20
        sticker(c, chip, min(max(x, 40 + hw), W - 40 - hw), y, sz, cols[k][0], cols[k][1], 1.0, angle=ang)
    panel = Image.new("RGBA", (W, 420), (0, 0, 0, 0))
    ImageDraw.Draw(panel).rounded_rectangle((0, 0, W - 1, 480), 60, fill=(255, 255, 255, 245))
    c.alpha_composite(panel, (0, H - 400))
    button(c, tx["button"], W / 2, H - 290, 680, 124, BLUE, 56)
    contacts_block(c, tx, H - 175, (BLUE_D, NAVY), sizes=(46, 32, 38))
    disclaimer(c, tx, y=H - 40, size=24)
    return c.convert("RGB")


def smile_post(lang):
    tx, sm = TEXTS[lang], SMILE[lang]
    I = smile_imgs()
    PW, PH = 1080, 1350
    c = Image.new("RGBA", (PW, PH), (255, 255, 255, 255))
    c.alpha_composite(cover(I["joy"], PW, 1030, zoom=1.0, focus=(SMILE_FOCUS[0], 0.5)))
    c.alpha_composite(S.fade_overlay(PW, PH, (255, 255, 255), 170, 400, 235, 0))
    kinetic(c, sm["hook"], 99, 0, 105, 88, BLUE_D, BLUE, sm["hook_hl"], marker=SUN + (170,))
    badge_round(c, sm["badge"], 940, 870, 95, 0.6, 1.0)
    panel = Image.new("RGBA", (PW, 400), (0, 0, 0, 0))
    ImageDraw.Draw(panel).rounded_rectangle((0, 0, PW - 1, 460), 56, fill=(255, 255, 255, 255))
    c.alpha_composite(panel, (0, 970))
    cols = [BLUE, SUN, CANDY]
    y = 1020
    for k, chip in enumerate(sm["chips"]):
        paste(c, S.check_icon(46, cols[k] if k != 1 else (240, 180, 40)), 92, y + 26)
        for ln in wrap(chip, 32, 400, "Bold"):
            paste(c, text_img(ln, 32, NAVY, "Bold"), 130, y + 8, center=False)
            y += 42
        y += 22
    button(c, tx["button"], 790, 1060, 440, 104, BLUE, 44)
    contacts_block(c, tx, 1145, (BLUE_D, NAVY), sizes=(38, 27, 32), cx=790)
    disclaimer(c, tx, y=PH - 24, size=22)
    return c.convert("RGB")


def warm_story(lang):
    tx, wm = TEXTS[lang], WARM[lang]
    calm_img()
    c = warm_bg(1.0)
    reveal(c, wm["label"], 32, TERRA, W / 2, 140, 1, "SemiBold")
    s1, s2 = fit(wm["hook"][0], 100), fit(wm["hook"][1], 84)
    reveal(c, wm["hook"][0], s1, COCOA, W / 2, 250, 1)
    reveal(c, wm["hook"][1], s2, TERRA, W / 2, 360, 1)
    underline(c, W / 2, 418, font(s2, "Bold").getlength(wm["hook"][1]) * 0.9, 1)
    framed(c, _calm["img"], W / 2, 960, 720, 900, 1.1, CALM_FOCUS)
    sev = " ".join(wm["sev"])
    paste(c, text_img(sev, fit(sev, 42, "SemiBold", W - 140), COCOA, "SemiBold"), W / 2, 1490)
    button(c, tx["button"], W / 2, 1620, 680, 130, TERRA, 56)
    contacts_block(c, tx, 1745, (TERRA, COCOA), sizes=(44, 32, 38))
    disclaimer(c, tx, y=H - 30, size=24, col=COCOA + (170,))
    return c.convert("RGB")


def warm_post(lang):
    tx, wm = TEXTS[lang], WARM[lang]
    calm_img()
    PW, PH = 1080, 1350
    c = warm_bg(1.0).crop((0, 0, PW, PH))
    framed(c, _calm["img"], 790, 640, 440, 800, 1.15, CALM_FOCUS)
    x0, y = 70, 110
    paste(c, text_img(wm["label"], 28, TERRA, "SemiBold"), x0, y, center=False)
    y += 70
    paste(c, text_img(wm["hook"][0], 78, COCOA, "Bold"), x0, y, center=False)
    y += 100
    for ln in wrap(wm["hook"][1], 62, 480, "Bold"):
        paste(c, text_img(ln, 62, TERRA, "Bold"), x0, y, center=False)
        y += 78
    underline(c, x0 + 180, y + 10, 360, 1)
    y += 70
    for ln in wm["sev"]:
        paste(c, text_img(ln, 40, COCOA, "SemiBold"), x0, y, center=False)
        y += 54
    y += 10
    for ln in wrap(wm["sev_sub"], 28, 470, "Medium"):
        paste(c, text_img(ln, 28, COCOA + (200,), "Medium"), x0, y, center=False)
        y += 38
    button(c, tx["button"], x0 + 220, 1115, 440, 110, TERRA, 46)
    contacts_block(c, tx, 1200, (TERRA, COCOA), sizes=(38, 28, 32), cx=x0, center=False)
    disclaimer(c, tx, y=PH - 22, size=22, col=COCOA + (170,))
    return c.convert("RGB")


def render_new_makets():
    for lang in TEXTS:
        smile_story(lang).save(os.path.join(OUT_DIR, f"sevoran_smile_story_{lang}.png"))
        smile_post(lang).save(os.path.join(OUT_DIR, f"sevoran_smile_post_{lang}.png"))
        warm_story(lang).save(os.path.join(OUT_DIR, f"sevoran_warm_story_{lang}.png"))
        warm_post(lang).save(os.path.join(OUT_DIR, f"sevoran_warm_post_{lang}.png"))
    print("Макеты: out/sevoran_{smile,warm}_{story,post}_*.png")


# ============================ КРЮЧКИ A/B ============================
HOOKS_KZ = {
    "A": ([["Бала", "жыламайды,"], ["сіз", "уайымдамайсыз"]], {"жыламайды,"}),
    "B": ([["Барлық", "тіс", "—"], ["бір", "ұйқыда"]], {"бір", "ұйқыда"}),
    "C": ([["Анестезиолог"], ["үнемі", "бақылауда"]], {"Анестезиолог"}),
    "D": ([["Балаңыз", "тіс", "дәрігерінен"], ["қорықпай", "өссін"]], {"қорықпай"}),
}


def render_hooks():
    for key, (lines, hl) in HOOKS_KZ.items():
        mx = dict(MIX["kz"], hook=lines, hook_hl=hl)
        S.render_mix("kz", mx=mx, name=f"sevoran_hook{key}")


# ============================ МУЗЫКА / ФОРМАТЫ ============================
def render_music():
    for style, fn in STYLES.items():
        S.remix_audio("kz", "sevoran_mix", music=fn, out_name=f"sevoran_mix_{style}")


def render_formats(base="sevoran_mix", sizes=None):
    """Вертикальное видео 9:16 → 4:5 / 1:1: по центру целиком, по бокам — размытая копия."""
    sizes = sizes or {"4x5": (1080, 1350), "1x1": (1080, 1080)}
    for lang in TEXTS:
        src = os.path.join(OUT_DIR, f"{base}_{lang}.mp4")
        for name, (fw, fh) in sizes.items():
            out = os.path.join(OUT_DIR, f"{base}_{name}_{lang}.mp4")
            fc = (f"[0:v]scale={fw}:{fh}:force_original_aspect_ratio=increase,crop={fw}:{fh},boxblur=40:2,"
                  f"eq=brightness=-0.04:saturation=1.1[bg];[0:v]scale=-2:{fh}[fg];[bg][fg]overlay=(W-w)/2:0[v]")
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-filter_complex", fc, "-map", "[v]",
                            "-map", "0:a", "-c:v", "libx264", "-preset", "slow", "-crf", "19", "-pix_fmt", "yuv420p",
                            "-c:a", "copy", "-movflags", "+faststart", out], check=True)
            print("Готово:", out)


if __name__ == "__main__":
    os.makedirs(OUT_DIR, exist_ok=True)
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    langs = sys.argv[2:] or list(TEXTS)
    if what in ("music", "all"):
        render_music()
    if what in ("formats", "all"):
        render_formats()
    if what in ("short", "all"):
        for lg in langs:
            render_short(lg)
    if what in ("qa", "all"):
        for lg in langs:
            render_qa(lg)
    if what in ("calm", "all"):
        for lg in langs:
            render_calm(lg)
    if what in ("slides", "all"):
        for lg in langs:
            render_slides(lg)
    if what in ("calm_maket", "all"):
        render_calm_makets()
    if what in ("warm", "all"):
        for lg in langs:
            render_warm(lg)
    if what.startswith("wprev"):
        pass
    if what in ("smile", "all"):
        for lg in langs:
            render_smile(lg)
    if what in ("makets2", "all"):
        render_new_makets()
    if what in ("calm_post", "all"):
        render_formats("sevoran_calm", {"4x5": (1080, 1350)})
    if what in ("hooks", "all"):
        render_hooks()
    if what.startswith("preview_"):      # preview_short kz 1 3 6
        kind, lg = what.split("_", 1)[1], sys.argv[2]
        print("preview not implemented for", kind)
