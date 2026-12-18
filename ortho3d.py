"""Псевдо-3D элементы для ортодонтической рекламы.

Каждый элемент строится как карта высот → нормали → освещение (хром с отражением
студийного окружения, глянцевая эмаль, глянцевый пластик). Рендер с суперсэмплингом,
варианты с разным положением света дают «живой» бегущий блик при анимации.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

TURQ = np.array([22, 196, 188], float)
TURQ_D = np.array([8, 120, 124], float)
SS = 2  # суперсэмплинг


# ----------------------------- маски --------------------------------
def _canvas(n):
    return Image.new("L", (n, n), 0)


def rrect(n, box, r):
    im = _canvas(n)
    x0, y0, x1, y1 = [v * n for v in box]
    ImageDraw.Draw(im).rounded_rectangle((x0, y0, x1, y1), r * n, fill=255)
    return np.asarray(im) > 127


def ellipse(n, box):
    im = _canvas(n)
    ImageDraw.Draw(im).ellipse([v * n for v in box], fill=255)
    return np.asarray(im) > 127


def polygon(n, pts):
    im = _canvas(n)
    ImageDraw.Draw(im).polygon([(x * n, y * n) for x, y in pts], fill=255)
    return np.asarray(im) > 127


def smooth_mask(m, r):
    """Скругляет углы маски: размытие + порог."""
    return ndimage.gaussian_filter(m.astype(float), r) > 0.5


def bevel(m, width):
    """Скруглённая фаска: 0 на краю → 1 внутри на расстоянии width (в пикселях)."""
    d = ndimage.distance_transform_edt(m)
    x = np.clip(d / max(width, 1e-6), 0, 1)
    return np.sin(x * math.pi / 2)


def dome(m, k=1.0):
    d = ndimage.distance_transform_edt(m)
    x = np.clip(d / max(d.max() * k, 1e-6), 0, 1)
    h = np.sqrt(1 - (1 - x) ** 2)
    return ndimage.gaussian_filter(h, m.shape[0] * 0.012) * m


# ----------------------------- освещение ----------------------------
def normals(h):
    gy, gx = np.gradient(h)
    n = np.dstack([-gx, -gy, np.ones_like(h)])
    return n / np.linalg.norm(n, axis=2, keepdims=True)


def _light(angle):
    L = np.array([math.cos(angle) * 0.65, math.sin(angle) * 0.65 - 0.35, 0.75])
    return L / np.linalg.norm(L)


def env(R):
    """Студийное окружение для хрома: светлый верх, софтбокс, бирюзовый рефлекс, тёмный низ."""
    ry, rx = R[..., 1], R[..., 0]
    top = np.array([252, 253, 254], float)
    mid = np.array([170, 184, 194], float)
    low = np.array([58, 70, 80], float)
    t = np.clip((ry + 1) / 2, 0, 1)[..., None]
    mid = np.array([196, 208, 216], float)
    col = np.where(t < 0.6, top + (mid - top) * (t / 0.6), mid + (low - mid) * ((t - 0.6) / 0.4))
    col = col + 90 * np.exp(-((ry + 0.42) / 0.09) ** 2)[..., None]       # полоса софтбокса
    col = col + 60 * np.exp(-((ry - 0.25) / 0.06) ** 2)[..., None]       # нижний рефлекс
    col = col + (TURQ - 120) * 0.55 * np.exp(-((rx - 0.55) / 0.28) ** 2)[..., None]
    return col


def shade(h, mat, angle):
    """h — высоты (px), mat — словарь материал → маска. Возвращает RGB float."""
    n = normals(h)
    L = _light(angle)
    V = np.array([0, 0, 1.0])
    Hh = (L + V) / np.linalg.norm(L + V)
    ndl = np.clip(n @ L, 0, 1)[..., None]
    ndh = np.clip(n @ Hh, 0, 1)[..., None]
    fres = (1 - n[..., 2:3]) ** 2
    out = np.zeros(h.shape + (3,))
    for kind, (m, col) in mat.items():
        m = m[..., None]
        if kind.startswith("metal"):
            # лёгкий наклон отражения вместе со светом — плоские грани «играют» бликом
            nt = n + np.array([0.22 * math.sin(angle), 0.22 * math.cos(angle) - 0.12, 0])
            nt = nt / np.linalg.norm(nt, axis=2, keepdims=True)
            R = 2 * nt[..., 2:3] * nt - V
            c = env(R) * (np.array(col) / 255.0)
            c = c * (0.62 + 0.38 * ndl) + 255 * 1.3 * ndh ** 160
        elif kind.startswith("enamel"):
            base = np.array(col, float)
            c = base * (0.55 + 0.45 * ndl) + 255 * 0.55 * ndh ** 45 + 255 * 0.9 * ndh ** 400
            c = c + np.array([30, 60, 70]) * fres * 0.9     # холодный край
        else:  # глянцевый пластик
            base = np.array(col, float)
            c = base * (0.45 + 0.6 * ndl) + 255 * 0.7 * ndh ** 90 + 255 * 0.35 * fres
        out = np.where(m, c, out)
    return np.clip(out, 0, 255)


def _finish(rgb, alpha, size, shadow=True, glow=None):
    """Даунсэмпл + мягкая тень (и цветное свечение) → RGBA PIL."""
    n = alpha.shape[0]
    a = ndimage.gaussian_filter(alpha.astype(float), 0.7)
    img = Image.fromarray(np.dstack([rgb, a * 255]).astype(np.uint8), "RGBA")
    pad = n // 6
    canvas = Image.new("RGBA", (n + 2 * pad, n + 2 * pad), (0, 0, 0, 0))
    if glow is not None:
        g = Image.new("RGBA", canvas.size, tuple(int(v) for v in glow) + (0,))
        ga = Image.new("L", canvas.size, 0)
        ga.paste(Image.fromarray((a * 150).astype(np.uint8)), (pad, pad))
        g.putalpha(ga.filter(ImageFilter.GaussianBlur(n / 14)))
        canvas.alpha_composite(g)
    if shadow:
        sa = Image.new("L", canvas.size, 0)
        sa.paste(Image.fromarray((a * 120).astype(np.uint8)), (pad + n // 40, pad + n // 22))
        sh = Image.new("RGBA", canvas.size, (0, 30, 36, 0))
        sh.putalpha(sa.filter(ImageFilter.GaussianBlur(n / 40)))
        canvas.alpha_composite(sh)
    canvas.alpha_composite(img, (pad, pad))
    out_px = int(size * (n + 2 * pad) / n)
    return canvas.resize((out_px, out_px), Image.LANCZOS)


# ----------------------------- элементы -----------------------------
def bracket_geom(n, wire=True, ring=True):
    pad = rrect(n, (0.13, 0.14, 0.87, 0.86), 0.12)
    wings = np.zeros((n, n), bool)
    for box in [(0.18, 0.16, 0.46, 0.43), (0.54, 0.16, 0.82, 0.43),
                (0.18, 0.57, 0.46, 0.84), (0.54, 0.57, 0.82, 0.84)]:
        wings |= rrect(n, box, 0.07)
    h = bevel(pad, n * 0.05) * n * 0.05 + bevel(wings, n * 0.06) * n * 0.11
    mask = pad | wings
    ring_top = np.zeros((n, n), bool)
    wire_top = np.zeros((n, n), bool)
    if ring:  # бирюзовая эластичная лигатура вокруг крыльев
        outer = rrect(n, (0.12, 0.10, 0.88, 0.90), 0.22)
        inner = rrect(n, (0.20, 0.18, 0.80, 0.82), 0.16)
        ring_m = outer & ~inner & ~rrect(n, (0.0, 0.44, 1.0, 0.56), 0)
        d = ndimage.distance_transform_edt(ring_m)
        rh = np.sqrt(np.clip(d / max(d.max(), 1), 0, 1)) * n * 0.05 + n * 0.10
        ring_top = ring_m & (rh > h)
        h = np.where(ring_top, rh, h)
        mask |= ring_m
    if wire:  # дуга через паз
        yy = np.arange(n)[:, None]
        d = np.abs(yy - n / 2)
        r = n * 0.045
        wh = np.broadcast_to(np.sqrt(np.clip(r ** 2 - d ** 2, 0, None)) + n * 0.105, (n, n))
        wm = np.broadcast_to(d < r, (n, n))
        wire_top = wm & (wh > h)
        h = np.where(wire_top, wh, h)
        mask |= wm
    mats = {"metal": (mask & ~ring_top & ~wire_top, (235, 240, 245)),
            "plastic": (ring_top, tuple(TURQ)),
            "metal_w": (wire_top, (250, 252, 255))}
    return h, mask, mats


def bracket(size, angle=0.0, wire=True, ring=True, glow=TURQ):
    n = int(size * SS)
    h, m, mats = bracket_geom(n, wire, ring)
    rgb = shade(h, mats, angle)
    alpha = m.astype(float)
    if wire:  # концы проволоки плавно исчезают
        xx = np.arange(n)[None, :] / n
        fade = np.clip(np.minimum(xx, 1 - xx) / 0.08, 0, 1)
        alpha = np.where(mats["metal_w"][0], fade, alpha)
    return _finish(rgb, alpha, size, glow=glow)


def tooth_mask(n):
    crown = rrect(n, (0.14, 0.10, 0.86, 0.58), 0.22)
    bumps = ellipse(n, (0.12, 0.04, 0.54, 0.40)) | ellipse(n, (0.46, 0.04, 0.88, 0.40))
    root_l = polygon(n, [(0.16, 0.45), (0.46, 0.45), (0.40, 0.86), (0.30, 0.93), (0.22, 0.86)])
    root_r = polygon(n, [(0.54, 0.45), (0.84, 0.45), (0.78, 0.86), (0.70, 0.93), (0.60, 0.86)])
    notch = ellipse(n, (0.42, 0.56, 0.58, 0.72))
    m = (crown | bumps | root_l | root_r) & ~notch
    return smooth_mask(m, n * 0.02)


def tooth_sticker(size, angle=0.0):
    """Глянцевый 3D-зуб с брекетом и дугой, белая «вырубка» стикера по контуру."""
    n = int(size * SS)
    m = tooth_mask(n)
    h = dome(m, 0.55) * n * 0.16
    mats = {"enamel": (m, (246, 246, 242))}
    rgb = shade(h, mats, angle)
    # бортик стикера
    d_out = ndimage.distance_transform_edt(~m)
    border = (d_out > 0) & (d_out < n * 0.05)
    bh = bevel(border | m, n * 0.03) * n * 0.02
    brgb = shade(bh, {"plastic": (border, (250, 252, 252))}, angle)
    rgb = np.where(border[..., None], brgb, rgb)
    alpha = (m | border).astype(float)
    img = _finish(rgb, alpha, size, glow=TURQ)
    # брекет на коронке + дуга
    pad = (img.width - size) / 2
    br = bracket(size * 0.34, angle, wire=False, glow=None)
    wire = wire_strip(int(size * 0.80), int(size * 0.07), angle)
    img.alpha_composite(wire, (int(pad + size * 0.10), int(pad + size * 0.33 - wire.height / 2)))
    img.alpha_composite(br, (int(pad + size * 0.5 - br.width / 2), int(pad + size * 0.33 - br.height / 2)))
    return img


def wire_strip(length, thick, angle=0.0):
    """Короткий отрезок проволоки (горизонтальная хромированная трубка)."""
    w, hgt = length * SS, thick * SS
    yy = np.arange(hgt)[:, None]
    r = hgt / 2
    d = np.abs(yy - r + 0.5)
    h = np.broadcast_to(np.sqrt(np.clip(r ** 2 - d ** 2, 0, None)), (hgt, w)).copy()
    m = h > 0
    rgb = shade(h, {"metal": (m, (248, 250, 253))}, angle)
    xx = np.arange(w)[None, :] / w
    a = m * np.clip(np.minimum(xx, 1 - xx) / 0.1, 0, 1)
    img = Image.fromarray(np.dstack([rgb, a * 255]).astype(np.uint8), "RGBA")
    return img.resize((length, thick), Image.LANCZOS)


def wire_curve(width, height, pts, radius, angle=0.0):
    """Длинная хромированная дуга по ломаной pts (в пикселях итогового размера)."""
    import cv2
    w, hgt = width * SS, height * SS
    line = np.zeros((hgt, w), np.uint8)
    cv2.polylines(line, [np.array([[x * SS, y * SS] for x, y in pts], np.int32)], False, 255, 1, cv2.LINE_8)
    d = ndimage.distance_transform_edt(line == 0)
    r = radius * SS
    h = np.sqrt(np.clip(r ** 2 - d ** 2, 0, None))
    m = d < r
    rgb = shade(h, {"metal": (m, (250, 252, 255))}, angle)
    a = np.clip(r - d + 0.5, 0, 1)
    img = Image.fromarray(np.dstack([rgb, a * 255]).astype(np.uint8), "RGBA")
    return img.resize((width, height), Image.LANCZOS)


def smile_icon(size, angle=0.0):
    """Глянцевый бирюзовый значок с улыбкой."""
    n = int(size * SS)
    disc = ellipse(n, (0.06, 0.06, 0.94, 0.94))
    h = dome(disc, 0.9) * n * 0.14
    im = _canvas(n)
    d = ImageDraw.Draw(im)
    d.arc((0.26 * n, 0.22 * n, 0.74 * n, 0.72 * n), 25, 155, fill=255, width=int(n * 0.075))
    d.ellipse((0.33 * n, 0.33 * n, 0.43 * n, 0.45 * n), fill=255)
    d.ellipse((0.57 * n, 0.33 * n, 0.67 * n, 0.45 * n), fill=255)
    face = smooth_mask(np.asarray(im) > 127, n * 0.006) & disc
    h = h + bevel(face, n * 0.02) * n * 0.025
    mats = {"plastic": (disc & ~face, tuple(TURQ)), "plastic_w": (face, (252, 255, 255))}
    rgb = shade(h, mats, angle)
    return _finish(rgb, disc.astype(float), size, glow=TURQ)


def arrow(size, angle=0.0):
    """Объёмная стрелка вниз: глянцевый лицевой слой + выдавленный бок."""
    n = int(size * SS)
    m = polygon(n, [(0.36, 0.06), (0.64, 0.06), (0.64, 0.46), (0.88, 0.46), (0.5, 0.92),
                    (0.12, 0.46), (0.36, 0.46)])
    m = smooth_mask(m, n * 0.018)
    h = bevel(m, n * 0.07) * n * 0.08
    rgb = shade(h, {"plastic": (m, tuple(TURQ))}, angle)
    depth = int(n * 0.05)
    side = np.zeros((n, n), bool)
    for k in range(1, depth + 1):
        side |= np.roll(np.roll(m, k, 0), k // 3, 1)
    side &= ~m
    side_rgb = np.broadcast_to(TURQ_D * 0.8, (n, n, 3))
    rgb = np.where(side[..., None], side_rgb, rgb)
    return _finish(rgb, (m | side).astype(float), size, glow=TURQ)


def sparkle(size, color=(255, 255, 255), glow=(120, 240, 230)):
    s = int(size * 4)
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    c = s / 2
    g = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(g).ellipse((c - s * 0.2, c - s * 0.2, c + s * 0.2, c + s * 0.2), fill=glow + (170,))
    g = g.filter(ImageFilter.GaussianBlur(s * 0.09))
    d = ImageDraw.Draw(im)
    w = s * 0.045
    d.polygon([(c, 0), (c + w, c - w), (s, c), (c + w, c + w), (c, s), (c - w, c + w), (0, c), (c - w, c - w)],
              fill=color + (255,))
    d.polygon([(c, c - s * 0.2), (c + w * 0.6, c), (c, c + s * 0.2), (c - w * 0.6, c)], fill=color + (255,))
    g.alpha_composite(im)
    return g.resize((size, size), Image.LANCZOS)
