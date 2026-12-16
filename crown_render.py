#!/usr/bin/env python3
"""Цирконий коронканың 3D-рендері (SDF ray marching, тек numpy).

Екі сахна:
  * "photo"  — студиялық «фото»: коронка жалғыз, баяу айналады (хук үшін)
  * "place"  — анимация: коронка қызыл иектегі қайралған тіске кигізіледі

    python3 crown_render.py            → out/_crown/photo_XXX.png, out/_crown/place_XXX.png
Кадрлар RGBA (мөлдір фонмен), edit_hook.py оларды видеоға салады.
"""
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(ROOT, "out", "_crown")
FPS = 30

PHOTO_FRAMES = 144       # 4.8 с (хук + бұрыштағы карточка)
PHOTO_SIZE = 900
PLACE_FRAMES = 84        # 2.8 с
PLACE_SIZE = (1080, 1080)

# материалдар
M_CROWN, M_TOOTH, M_STUMP, M_GUM = 0, 1, 2, 3
ALBEDO = {
    M_CROWN: np.array([0.97, 0.955, 0.92]),   # цирконий — ақ, сәл жылы
    M_TOOTH: np.array([0.92, 0.88, 0.78]),    # табиғи тіс
    M_STUMP: np.array([0.86, 0.72, 0.52]),    # қайралған тіс (дентин)
    M_GUM:   np.array([0.86, 0.33, 0.38]),    # қызыл иек
}


# ------------------------------ SDF ---------------------------------
def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def round_box(x, y, z, bx, by, bz, r):
    qx, qy, qz = np.abs(x) - bx, np.abs(y) - by, np.abs(z) - bz
    out = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2 + np.maximum(qz, 0) ** 2)
    return out + np.minimum(np.maximum(qx, np.maximum(qy, qz)), 0) - r


def capsule(x, y, z, a, b, r):
    pa = np.stack([x - a[0], y - a[1], z - a[2]])
    ba = np.array(b) - np.array(a)
    h = np.clip((pa * ba[:, None]).sum(0) / ba.dot(ba), 0, 1)
    d = pa - ba[:, None] * h
    return np.sqrt((d * d).sum(0)) - r


def crown_sdf(x, y, z):
    """Азу тіс коронкасы, центр ~0, биіктігі ~0.9."""
    u = np.clip(-y / 0.45, 0, 1)
    s = 1 + 0.30 * u * u * (3 - 2 * u)            # мойын жағы жіңішкереді (тегіс)
    d = round_box(x * s, y, z * s, 0.27, 0.17, 0.23, 0.19) / s
    c = None
    for cx, cz, r in [(0.20, 0.17, 0.175), (-0.20, 0.17, 0.165), (0.20, -0.17, 0.165), (-0.20, -0.17, 0.175)]:
        e = np.sqrt((x - cx) ** 2 + ((y - 0.27) * 1.1) ** 2 + (z - cz) ** 2) - r
        c = e if c is None else smin(c, e, 0.05)
    d = smin(d, c, 0.09)
    g = np.minimum(capsule(x, y, z, (-0.27, 0.45, 0.0), (0.27, 0.45, 0.0), 0.06),
                   capsule(x, y, z, (0.0, 0.45, -0.23), (0.0, 0.45, 0.23), 0.055))
    d = smax(d, -g, 0.05)
    return np.maximum(d, -0.40 - y)


def rot_y(x, z, a):
    c, s = math.cos(a), math.sin(a)
    return c * x - s * z, s * x + c * z


def rot_x(y, z, a):
    c, s = math.cos(a), math.sin(a)
    return c * y - s * z, s * y + c * z


class Scene:
    """Сахна параметрлері: коронка позициясы/бұрышы, тістер бар-жоғы."""

    def __init__(self, crown_pos=(0, 0, 0), crown_yaw=0.0, crown_tilt=0.0, jaw=False):
        self.cp, self.yaw, self.tilt, self.jaw = crown_pos, crown_yaw, crown_tilt, jaw

    def eval(self, x, y, z):
        cx, cy, cz = x - self.cp[0], y - self.cp[1], z - self.cp[2]
        cx, cz = rot_y(cx, cz, self.yaw)
        cy, cz = rot_x(cy, cz, self.tilt)
        d = crown_sdf(cx, cy, cz)
        mat = np.full(x.shape, M_CROWN, np.int8)
        if not self.jaw:
            return d, mat

        def put(e, m):
            nonlocal d
            sel = e < d
            d = np.where(sel, e, d)
            mat[sel] = m

        # көрші тістер
        for tx in (-1.12, 1.12):
            put(crown_sdf((x - tx) * 1.04, y + 0.02, z * 1.04) / 1.04, M_TOOTH)
        # қайралған тіс (культя)
        r = 0.23 - 0.06 * np.clip((y + 0.40) / 0.52, 0, 1)
        stump = np.maximum(np.sqrt(x * x + (z * 1.08) ** 2) - r, np.maximum(y - 0.10, -0.6 - y)) - 0.035
        put(stump, M_STUMP)
        # қызыл иек — толқынды жиекпен
        top = -0.40 + 0.08 * np.cos(x * math.pi / 1.12) ** 2   # тіс маңында иек жоғарырақ
        gum = smax(round_box(x, y + 0.75, z, 1.75, 0.32, 0.36, 0.16), y - top, 0.08)
        put(gum, M_GUM)
        return d, mat


# --------------------------- рендер ---------------------------------
def look_at(eye, target, w, h, fov=26):
    eye, target = np.array(eye, float), np.array(target, float)
    f = target - eye
    f /= np.linalg.norm(f)
    r = np.cross(f, [0, 1, 0])
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    t = math.tan(math.radians(fov) / 2)
    ys, xs = np.mgrid[0:h, 0:w]
    px = (2 * (xs + 0.5) / w - 1) * t * w / max(w, h)
    py = (1 - 2 * (ys + 0.5) / h) * t * h / max(w, h)
    d = f[:, None] * 1 + r[:, None] * px.ravel() + u[:, None] * py.ravel()
    d /= np.linalg.norm(d, axis=0)
    return eye, d, 2 * t / max(w, h)


def normal(sc, p):
    e = 1e-3
    n = np.stack([
        sc.eval(p[0] + e, p[1], p[2])[0] - sc.eval(p[0] - e, p[1], p[2])[0],
        sc.eval(p[0], p[1] + e, p[2])[0] - sc.eval(p[0], p[1] - e, p[2])[0],
        sc.eval(p[0], p[1], p[2] + e)[0] - sc.eval(p[0], p[1], p[2] - e)[0]])
    return n / (np.linalg.norm(n, axis=0) + 1e-9)


def render(sc, eye, target, w, h, fov=26, glow=0.0):
    eye, rd, pix = look_at(eye, target, w, h, fov)
    n = rd.shape[1]
    t = np.full(n, 0.5)
    mind = np.full(n, 1e9)          # шеттерді тегістеу үшін
    hit = np.zeros(n, bool)
    alive = np.arange(n)
    tmax = np.linalg.norm(eye) + 4
    for _ in range(140):
        if alive.size == 0:
            break
        p = eye[:, None] + rd[:, alive] * t[alive]
        d, _ = sc.eval(p[0], p[1], p[2])
        mind[alive] = np.minimum(mind[alive], d / (pix * t[alive]))
        h_ = d < 4e-4 * t[alive]
        hit[alive[h_]] = True
        t[alive] += d * 0.9
        keep = (~h_) & (t[alive] < tmax)
        alive = alive[keep]

    col = np.zeros((3, n))
    idx = np.nonzero(hit)[0]
    if idx.size:
        p = eye[:, None] + rd[:, idx] * t[idx]
        _, mat = sc.eval(p[0], p[1], p[2])
        nr = normal(sc, p)
        v = -rd[:, idx]
        alb = np.stack([ALBEDO[m] for m in range(4)])[mat].T
        # амбиент окклюзия
        ao = np.ones(idx.size)
        for i in range(1, 6):
            hh = 0.035 * i
            q = p + nr * hh
            ao -= (hh - sc.eval(q[0], q[1], q[2])[0]) * (1.6 / 2 ** i)
        ao = np.clip(ao, 0.25, 1)
        out = np.zeros((3, idx.size))
        lights = [((-0.55, 0.75, 0.6), (1.0, 0.97, 0.92), 1.05),
                  ((0.8, 0.25, 0.4), (0.75, 0.85, 1.0), 0.45),
                  ((0.1, 0.4, -1.0), (0.85, 0.9, 1.0), 0.6)]
        gloss = np.where(mat == M_GUM, 40, np.where(mat == M_STUMP, 30, 140))
        spec_k = np.where(mat == M_GUM, 0.25, np.where(mat == M_STUMP, 0.15, 0.85))
        for ld, lc, li in lights:
            l = np.array(ld) / np.linalg.norm(ld)
            ndl = (nr * l[:, None]).sum(0)
            wrap = np.clip((ndl + 0.35) / 1.35, 0, 1)        # «жарық өткізгіштік»
            hv = l[:, None] + v
            hv /= np.linalg.norm(hv, axis=0)
            sp = np.clip((nr * hv).sum(0), 0, 1) ** gloss * spec_k * (gloss + 8) / 60
            out += np.array(lc)[:, None] * li * (alb * wrap + sp * (ndl > 0))
        sky = 0.5 + 0.5 * nr[1]
        out += alb * (0.22 + 0.18 * sky) * ao
        out *= (0.55 + 0.45 * ao)
        ndv = np.clip((nr * v).sum(0), 0, 1)
        rf = 2 * ndv * nr - v                                   # шағылу векторы
        env = 0.25 + 0.9 * np.clip((rf[1] - 0.15) / 0.6, 0, 1) ** 2 \
            + 0.6 * np.exp(-((rf[0] + 0.6) / 0.25) ** 2) * (rf[1] > -0.2)
        refl = np.where(mat == M_GUM, 0.08, np.where(mat == M_STUMP, 0.04, 0.14)) * (0.3 + 0.7 * (1 - ndv) ** 3)
        out = out * (1 - refl) + env * refl * 1.3
        fres = (1 - ndv) ** 4
        rim = np.where(mat == M_GUM, 0.15, 0.55)
        out += np.array([0.75, 0.88, 1.0])[:, None] * fres * rim
        sss = np.where(mat == M_CROWN, 1.0, 0.0) * (1 - np.clip((nr * v).sum(0), 0, 1)) ** 2
        out += np.array([0.25, 0.18, 0.08])[:, None] * sss * 0.35
        if glow:
            gl = np.where(mat == M_CROWN, glow, 0)
            out += np.array([0.55, 0.8, 1.0])[:, None] * gl * (0.3 + fres)
        col[:, idx] = out
    a = np.where(hit, 1.0, np.clip(0.5 - mind, 0, 1))
    # тональ сығу (filmic)
    col = 1 - np.exp(-col * 1.35)
    col = col ** (1 / 1.12)
    rgba = np.concatenate([np.clip(col, 0, 1), a[None]], 0).T.reshape(h, w, 4)
    # жиектердегі түстер — ең жақын соғылған пиксельден
    rgb = rgba[..., :3]
    miss = ~hit.reshape(h, w)
    for _ in range(2):
        sh = np.maximum.reduce([np.roll(rgb, s, ax) for ax in (0, 1) for s in (-1, 1)])
        rgb = np.where(miss[..., None], sh, rgb)
    rgba[..., :3] = rgb
    return Image.fromarray((rgba * 255 + 0.5).astype(np.uint8), "RGBA")


# --------------------------- сахналар ------------------------------
def photo_frame(i):
    t = i / FPS
    yaw = 0.55 + 0.35 * t
    sc = Scene(crown_yaw=yaw, crown_tilt=0.12)
    return render(sc, (0, 1.75, 3.2), (0, 0.0, 0), PHOTO_SIZE, PHOTO_SIZE, fov=22)


def ease_out(u):
    u = min(max(u, 0), 1)
    return 1 - (1 - u) ** 3


def place_frame(i):
    t = i / FPS
    land = 1.25                                   # кигізілетін сәт
    u = ease_out(t / land) if t < land else 1
    bounce = 0.04 * math.exp(-(t - land) * 9) * math.sin((t - land) * 30) if t >= land else 0
    y = 1.6 * (1 - u) + bounce
    yaw = 2.4 * (1 - u) ** 2
    tilt = 0.35 * (1 - u)
    glow = max(0.0, 1 - abs(t - land - 0.08) / 0.35) * 0.9
    sc = Scene(crown_pos=(0, y, 0), crown_yaw=yaw, crown_tilt=tilt, jaw=True)
    orb = -0.35 + 0.22 * t                        # камера баяу айналады
    ex, ez = 4.6 * math.sin(orb), 4.6 * math.cos(orb)
    w, h = PLACE_SIZE
    return render(sc, (ex, 1.75, ez), (0, 0.0 + 0.3 * (1 - u), 0), w, h, fov=32, glow=glow)


def _job(args):
    kind, i = args
    path = os.path.join(CACHE, f"{kind}_{i:03d}.png")
    if not os.path.exists(path):
        (photo_frame if kind == "photo" else place_frame)(i).save(path)
    return path


def main(kinds=("photo", "place")):
    os.makedirs(CACHE, exist_ok=True)
    jobs = [(k, i) for k in kinds for i in range(PHOTO_FRAMES if k == "photo" else PLACE_FRAMES)]
    with ProcessPoolExecutor(os.cpu_count()) as ex:
        for n, _ in enumerate(ex.map(_job, jobs, chunksize=1)):
            if n % 20 == 0:
                print(f"рендер {n}/{len(jobs)}", flush=True)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "test":
        k, i = sys.argv[2], int(sys.argv[3])
        os.makedirs(CACHE, exist_ok=True)
        (photo_frame if k == "photo" else place_frame)(i).save(os.path.join(CACHE, f"test_{k}_{i}.png"))
    else:
        main(tuple(sys.argv[1:]) or ("photo", "place"))
