#!/usr/bin/env python3
"""Animate a still braces image "in place": float, gentle sway, light sweep, chrome sparkles.

    python3 animate_image.py image.jpg            -> out/braces_loop.mp4 (1080x1920, 6 s seamless loop)
    python3 animate_image.py image.jpg preview    -> out/braces_loop_preview.png
"""
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H, FPS, DUR = 1080, 1920, 30, 6.0
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
# bracket highlight spots in the source image (pixel coords) and when they sparkle (seconds)
SPARKLES = [((232, 212), 0.9), ((503, 178), 1.35), ((643, 158), 1.8), ((470, 228), 3.9), ((207, 262), 4.4)]


def star(size):
    s = np.zeros((size, size), np.float32)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) - size / 2
    r = np.hypot(xx, yy) / (size / 2)
    s += np.exp(-(r / 0.12) ** 2)
    s += 0.35 * np.exp(-(r / 0.35) ** 2)
    for ax, ay, wdt in [(xx, yy, 0.035), (yy, xx, 0.035)]:
        s += np.exp(-(ay / (size * wdt)) ** 2) * np.clip(1 - np.abs(ax) / (size / 2), 0, 1) ** 2
    d1, d2 = (xx + yy) / math.sqrt(2), (xx - yy) / math.sqrt(2)
    for ax, ay in [(d1, d2), (d2, d1)]:
        s += 0.5 * np.exp(-(ay / (size * 0.02)) ** 2) * np.clip(1 - np.abs(ax) / (size * 0.28), 0, 1) ** 2
    return np.clip(s, 0, 1)


def background():
    y = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, W, dtype=np.float32)[None, :]
    base = np.ones((H, W, 3), np.float32)
    # soft silver toward the bottom and edges, white centre
    silver = np.clip((y - 0.62) / 0.38, 0, 1) ** 1.5 * 0.16 + (np.hypot(x - 0.5, (y - 0.45) * 0.56) ** 2) * 0.22
    base -= silver[..., None] * np.array([1.0, 0.98, 0.94], np.float32)
    # subtle red accent glows
    for cx, cy, rad, a in [(0.0, 0.92, 0.55, 0.10), (1.0, 0.06, 0.45, 0.07)]:
        g = np.exp(-(((x - cx) ** 2 + ((y - cy) * 0.56) ** 2) / (rad * 0.5) ** 2))
        base -= (g * a)[..., None] * np.array([0.0, 0.85, 0.75], np.float32)
    return np.clip(base, 0, 1)


def main():
    src_path = sys.argv[1]
    preview = len(sys.argv) > 2 and sys.argv[2] == "preview"
    src = Image.open(src_path).convert("RGB")
    scale = 1000 / src.width
    sw, sh = round(src.width * scale), round(src.height * scale)
    img = np.asarray(src.resize((sw, sh), Image.LANCZOS), np.float32) / 255
    dark = 1 - img  # "ink" layer: white -> 0, so the image multiplies cleanly onto the background
    objmask = np.asarray(Image.fromarray((np.clip(dark.max(2) * 6, 0, 1) * 255).astype(np.uint8))
                         .filter(ImageFilter.GaussianBlur(4)), np.float32) / 255
    bg = background()
    st = star(160)
    cx0, cy0 = W / 2, H * 0.47

    def frame(t):
        ph = 2 * math.pi * t / DUR
        lift = 26 * math.sin(ph)                       # float up/down
        ang = 1.6 * math.sin(ph + 0.9)                 # gentle sway (deg)
        sc = 1 + 0.018 * math.sin(2 * ph)              # breathing
        out = bg.copy()
        # contact shadow, smaller/lighter when lifted
        sh_img = Image.new("L", (W, H), 0)
        k = 1 - 0.12 * math.sin(ph)
        ImageDraw.Draw(sh_img).ellipse([cx0 - 360 * k, cy0 + sh / 2 + 5, cx0 + 360 * k, cy0 + sh / 2 + 60], fill=int(70 * k))
        shadow = np.asarray(sh_img.filter(ImageFilter.GaussianBlur(28)), np.float32) / 255
        out *= (1 - shadow * 0.55)[..., None]
        # light sweep across the object (once per loop)
        p = (t % DUR) / DUR
        band_pos = -0.3 + 1.6 * min(1, max(0, (p - 0.3) / 0.35))
        yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)
        u = (xx / sw) * 0.8 + (yy / sh) * 0.2
        band = np.exp(-((u - band_pos) / 0.07) ** 2) * objmask
        d = dark * (1 - 0.55 * band[..., None])        # brighten = less ink
        # transform the ink layer (rotate + scale around centre)
        layer = Image.fromarray((np.clip(d, 0, 1) * 255).astype(np.uint8))
        layer = layer.resize((round(sw * sc), round(sh * sc)), Image.BICUBIC).rotate(ang, Image.BICUBIC, expand=True, fillcolor=(0, 0, 0))
        L = np.asarray(layer, np.float32) / 255
        x0, y0 = round(cx0 - L.shape[1] / 2), round(cy0 - lift - L.shape[0] / 2)
        out[y0:y0 + L.shape[0], x0:x0 + L.shape[1]] *= 1 - L
        # chrome sparkles on the brackets
        a = math.radians(-ang)
        for (px, py), ts in SPARKLES:
            e = ((t - ts) % DUR) / 0.7
            if e >= 1:
                continue
            amp = math.sin(math.pi * e) ** 1.5
            dx, dy = (px * scale - sw / 2) * sc, (py * scale - sh / 2) * sc
            X = cx0 + dx * math.cos(a) - dy * math.sin(a)
            Y = cy0 - lift + dx * math.sin(a) + dy * math.cos(a)
            size = int(80 + 150 * amp)
            s = np.asarray(Image.fromarray((st * 255).astype(np.uint8)).resize((size, size), Image.BICUBIC)
                           .rotate(40 * e, Image.BICUBIC), np.float32) / 255 * amp
            sx, sy = round(X - size / 2), round(Y - size / 2)
            reg = out[sy:sy + size, sx:sx + size]
            reg += (1 - reg) * s[:reg.shape[0], :reg.shape[1], None]
        return (np.clip(out, 0, 1) * 255).astype(np.uint8)

    os.makedirs(OUT, exist_ok=True)
    if preview:
        frames = [frame(t) for t in (0.0, 1.35, 2.6, 4.4)]
        Image.fromarray(np.hstack(frames)).resize((W * 2, H // 2)).save(os.path.join(OUT, "braces_loop_preview.png"))
        return
    dst = os.path.join(OUT, "braces_loop.mp4")
    ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "16",
                           "-pix_fmt", "yuv420p", "-movflags", "+faststart", dst], stdin=subprocess.PIPE)
    for i in range(int(DUR * FPS)):
        ff.stdin.write(frame(i / FPS).tobytes())
    ff.stdin.close()
    ff.wait()
    print("wrote", dst)


if __name__ == "__main__":
    main()
