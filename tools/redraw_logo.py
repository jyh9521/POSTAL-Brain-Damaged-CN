"""重画标题 Logo：“夺命邮差 / 脑损伤”，仿原版的手撕碎片字、立体厚度、黑色描边与外发光。"""
from __future__ import annotations

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

RED = (255, 28, 64)
RED_EXT = (137, 24, 126)
PINK = (255, 190, 182)
PINK_EXT = (196, 30, 110)
INK = (24, 4, 18)


def glyph_mask(ch: str, font_path: str, size: int, bold: float = 0.0) -> np.ndarray:
    f = ImageFont.truetype(font_path, size)
    bb = f.getbbox(ch)
    pad = size // 4
    im = Image.new("L", (bb[2] - bb[0] + 2 * pad, bb[3] - bb[1] + 2 * pad), 0)
    ImageDraw.Draw(im).text((pad - bb[0], pad - bb[1]), ch, font=f, fill=255)
    m = np.array(im)
    if bold:
        r = max(1, round(bold * size))
        m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)))
    return m


def roughen(m: np.ndarray, rng, amp: float, scale: int) -> np.ndarray:
    """低频位移把规整的字形边缘扭成手撕的样子，再用多边形近似出硬折角。"""
    h, w = m.shape
    def field():
        f = rng.normal(0, 1, (max(2, h // scale), max(2, w // scale))).astype(np.float32)
        return cv2.resize(f, (w, h), interpolation=cv2.INTER_CUBIC) * amp
    gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    out = cv2.remap(m, gx + field(), gy + field(), cv2.INTER_LINEAR)
    _, out = cv2.threshold(out, 127, 255, cv2.THRESH_BINARY)
    cnts, hier = cv2.findContours(out, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    res = np.zeros_like(out)
    for i, c in enumerate(cnts):
        eps = 0.0015 * cv2.arcLength(c, True) + 0.8
        poly = cv2.approxPolyDP(c, eps, True)
        color = 0 if hier[0][i][3] >= 0 else 255
        cv2.fillPoly(res, [poly], color)
    return res


def cracks(m: np.ndarray, rng, n: int, width: int) -> np.ndarray:
    """在字形内部画几道碎裂线，线从边缘向内折进去。"""
    lines = np.zeros_like(m)
    ys, xs = np.nonzero(m)
    if len(xs) == 0:
        return lines
    h, w = m.shape
    for _ in range(int(n)):
        i = rng.integers(len(xs))
        x, y = float(xs[i]), float(ys[i])
        ang = rng.uniform(0, 2 * np.pi)
        pts = [(x, y)]
        for _s in range(rng.integers(2, 4)):
            ang += rng.uniform(-0.9, 0.9)
            L = rng.uniform(0.06, 0.16) * max(h, w)
            x, y = x + np.cos(ang) * L, y + np.sin(ang) * L
            pts.append((x, y))
        cv2.polylines(lines, [np.array(pts, np.int32)], False, 255, width, cv2.LINE_AA)
    return cv2.bitwise_and(lines, m)


def render_char(ch, font_path, size, rng, *, fill, ext, ext_vec, rough_amp, n_cracks, outline, bold=0.0):
    m = roughen(glyph_mask(ch, font_path, size, bold), rng, rough_amp, max(6, size // 14))
    ex, ey = ext_vec
    steps = int(max(abs(ex), abs(ey)))
    pad = steps + outline + 4
    h, w = m.shape
    H, W = h + 2 * pad, w + 2 * pad
    base = np.zeros((H, W), np.uint8)
    base[pad:pad + h, pad:pad + w] = m
    shift = lambda a, dx, dy: cv2.warpAffine(a, np.float32([[1, 0, dx], [0, 1, dy]]), (W, H))  # noqa: E731
    extr = np.zeros_like(base)
    for s in range(1, steps + 1):
        extr = np.maximum(extr, shift(base, ex * s / steps, ey * s / steps))
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * outline + 1, 2 * outline + 1))
    whole = cv2.dilate(np.maximum(extr, base), k)
    rgba = np.zeros((H, W, 4), np.uint8)
    rgba[whole > 0] = INK + (255,)
    # 厚度面：比描边略小，留出黑线
    ext_face = cv2.erode(extr, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    rgba[ext_face > 0] = ext + (255,)
    # 厚度上的竖向折线
    ext_lines = cracks(ext_face, rng, max(2, n_cracks // 2), max(1, outline // 2))
    rgba[ext_lines > 0] = INK + (255,)
    face = base
    rgba[face > 0] = fill + (255,)
    cr = cracks(face, rng, n_cracks, max(1, outline // 2 + 1))
    rgba[cr > 0] = INK + (255,)
    return Image.fromarray(rgba, "RGBA")


def build_logo(size, title_font, sub_font, seed=7) -> Image.Image:
    rng = np.random.default_rng(seed)
    W, H = size
    canvas = Image.new("RGBA", size, (0, 0, 0, 0))

    def row(chars, cy, target_w, gap, place):
        """按实际字形宽度排一行，整行宽缩放到 target_w，水平中心在 cx。"""
        imgs = []
        for i, ch in enumerate(chars):
            im = place(i, ch)
            imgs.append(im.crop(im.getchannel("A").getbbox()))
        total = sum(im.width for im in imgs) + gap * (len(imgs) - 1)
        k = target_w / total
        imgs = [im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS) for im in imgs]
        x = (W - target_w) / 2 + W * 0.02
        for i, im in enumerate(imgs):
            dy = offsets(i, len(imgs))
            canvas.alpha_composite(im, (int(x), int(cy - im.height / 2 + dy)))
            x += im.width + gap * k
        return

    # 上排：夺命邮差，大号红色碎片字，整体略呈拱形
    cs = int(W * 0.2)

    def title_char(i, ch):
        img = render_char(ch, title_font, cs, rng, fill=RED, ext=RED_EXT, ext_vec=(-cs * 0.03, cs * 0.05),
                          rough_amp=cs * 0.008, n_cracks=3, outline=max(4, cs // 36), bold=0.028)
        return img.rotate(float(rng.uniform(-5, 5)), resample=Image.BICUBIC, expand=True)

    offsets = lambda i, n: -np.sin((i + 0.5) / n * np.pi) * H * 0.03 + i * H * 0.012 + rng.uniform(-6, 6)  # noqa: E731
    row("夺命邮差", H * 0.37, W * 0.72, cs * 0.02, title_char)

    # 下排：脑损伤，粉色手写碎片字，向右下错落
    ss = int(W * 0.18)

    def sub_char(i, ch):
        img = render_char(ch, sub_font, ss, rng, fill=PINK, ext=PINK_EXT, ext_vec=(ss * 0.03, ss * 0.04),
                          rough_amp=ss * 0.008, n_cracks=0, outline=max(4, ss // 40))
        return img.rotate(float(rng.uniform(-9, 9)), resample=Image.BICUBIC, expand=True)

    offsets = lambda i, n: i * H * 0.03 + rng.uniform(-8, 8)  # noqa: E731
    row("脑损伤", H * 0.585, W * 0.5, ss * 0.06, sub_char)
    # 外发光：和原版一样是一圈半透明的黑
    a = np.array(canvas.getchannel("A"))
    glow = cv2.GaussianBlur(cv2.dilate(a, np.ones((25, 25), np.uint8)), (0, 0), W * 0.06)
    glow = (glow.astype(np.float32) * 0.85).clip(0, 255).astype(np.uint8)
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    g = np.zeros((H, W, 4), np.uint8)
    g[..., 3] = glow
    out.alpha_composite(Image.fromarray(g, "RGBA"))
    out.alpha_composite(canvas)
    return out
