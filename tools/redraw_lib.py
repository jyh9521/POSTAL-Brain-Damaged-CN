"""重绘贴图文字的公共函数：抹除原文字、按原风格绘制中文。"""
from __future__ import annotations

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


def to_np(img: Image.Image) -> np.ndarray:
    return np.array(img.convert("RGBA"))


def color_mask(rgb: np.ndarray, h=(0, 180), s=(0, 255), v=(0, 255)) -> np.ndarray:
    """按 HSV 范围（OpenCV 取值：H 0-180）取掩码。"""
    hsv = cv2.cvtColor(rgb[..., :3], cv2.COLOR_RGB2HSV)
    m = (hsv[..., 0] >= h[0]) & (hsv[..., 0] <= h[1]) & (hsv[..., 1] >= s[0]) & (hsv[..., 1] <= s[1]) & (hsv[..., 2] >= v[0]) & (hsv[..., 2] <= v[1])
    return m.astype(np.uint8)


def grow(mask: np.ndarray, px: int) -> np.ndarray:
    if px <= 0:
        return mask
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * px + 1, 2 * px + 1))
    return cv2.dilate(mask, k)


def box_mask(shape, boxes) -> np.ndarray:
    m = np.zeros(shape[:2], np.uint8)
    for x0, y0, x1, y1 in boxes:
        m[y0:y1, x0:x1] = 1
    return m


def inpaint(img: Image.Image, mask: np.ndarray, radius: int = 9, grain: float = 0.0) -> Image.Image:
    """抹掉掩码区域并用周围内容填补；grain>0 时在填补区补一点与周围相近的颗粒，避免一片糊。"""
    a = to_np(img)
    rgb = cv2.cvtColor(a[..., :3], cv2.COLOR_RGB2BGR)
    out = cv2.inpaint(rgb, (mask > 0).astype(np.uint8) * 255, radius, cv2.INPAINT_TELEA)
    out = cv2.cvtColor(out, cv2.COLOR_BGR2RGB)
    if grain > 0:
        rng = np.random.default_rng(1)
        noise = rng.normal(0, grain, out.shape).astype(np.float32)
        m = (mask > 0)[..., None]
        out = np.where(m, np.clip(out.astype(np.float32) + noise, 0, 255), out).astype(np.uint8)
    res = a.copy()
    res[..., :3] = out
    return Image.fromarray(res, "RGBA")


def fill_flat(img: Image.Image, mask: np.ndarray, color) -> Image.Image:
    """在纯色底上抹字：用底色填，再按原图噪声补纹理。"""
    a = to_np(img)
    m = mask > 0
    a[m, :3] = color
    return Image.fromarray(a, "RGBA")


def fit_font(path: str, lines: list[str], box_w: int, box_h: int, line_gap: float = 0.0, max_size: int = 400) -> ImageFont.FreeTypeFont:
    lo, hi = 4, max_size
    while lo < hi:
        mid = (lo + hi + 1) // 2
        f = ImageFont.truetype(path, mid)
        w = max(f.getbbox(t)[2] - f.getbbox(t)[0] for t in lines)
        h = sum(f.getbbox(t)[3] - f.getbbox(t)[1] for t in lines) + line_gap * mid * (len(lines) - 1)
        if w <= box_w and h <= box_h:
            lo = mid
        else:
            hi = mid - 1
    return ImageFont.truetype(path, lo)


def styled_text(size, lines, font_path, box, *, fill=(255, 220, 0), fill2=None, outline=(0, 0, 0), outline_w=0.08,
                halo=None, halo_w=0.0, shadow=None, shadow_off=(0.0, 0.0), shadow_blur=0.0,
                rotate=0.0, align="center", line_gap=0.05, stretch_y=1.0, max_size=400) -> Image.Image:
    """在 size 大小的透明层上，把多行文字排进 box（x0,y0,x1,y1），返回 RGBA 层。
    线宽、偏移按字号比例给出。fill2 给出时做上下渐变。"""
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0, y1 - y0
    font = fit_font(font_path, lines, bw, int(bh / stretch_y), line_gap, max_size)
    fs = font.size
    ow = max(1, round(outline_w * fs)) if outline else 0
    hw = max(1, round(halo_w * fs)) if halo else 0
    pad = ow + hw + 8
    # 先在不旋转的画布上排版
    heights = [font.getbbox(t)[3] - font.getbbox(t)[1] for t in lines]
    widths = [font.getbbox(t)[2] - font.getbbox(t)[0] for t in lines]
    tw, th = max(widths), int(sum(heights) + line_gap * fs * (len(lines) - 1))
    W, H = tw + 2 * pad, th + 2 * pad
    glyph = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(glyph)
    y = pad
    pos = []
    for t, w, h in zip(lines, widths, heights):
        bb = font.getbbox(t)
        x = pad + {"center": (tw - w) / 2, "left": 0, "right": tw - w}[align] - bb[0]
        pos.append((x, y - bb[1], t))
        d.text((x, y - bb[1]), t, font=font, fill=255)
        y += h + line_gap * fs

    def stroke_mask(width):
        m = Image.new("L", (W, H), 0)
        dd = ImageDraw.Draw(m)
        for x, yy, t in pos:
            dd.text((x, yy), t, font=font, fill=255, stroke_width=width, stroke_fill=255)
        return m

    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if halo:
        layer.paste(Image.new("RGBA", (W, H), halo + (255,)), (0, 0), stroke_mask(ow + hw))
    if outline:
        layer.paste(Image.new("RGBA", (W, H), outline + (255,)), (0, 0), stroke_mask(ow))
    if fill2:
        grad = Image.new("RGBA", (W, H))
        ga = np.zeros((H, W, 4), np.uint8)
        t = np.linspace(0, 1, H)[:, None]
        for c in range(3):
            ga[..., c] = (fill[c] * (1 - t) + fill2[c] * t).astype(np.uint8)
        ga[..., 3] = 255
        grad = Image.fromarray(ga, "RGBA")
        layer.paste(grad, (0, 0), glyph)
    else:
        layer.paste(Image.new("RGBA", (W, H), fill + (255,)), (0, 0), glyph)
    if stretch_y != 1.0:
        layer = layer.resize((W, int(H * stretch_y)), Image.LANCZOS)
    if rotate:
        layer = layer.rotate(rotate, resample=Image.BICUBIC, expand=True)
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    px, py = int(cx - layer.width / 2), int(cy - layer.height / 2)
    if shadow:
        sh = Image.new("RGBA", layer.size, shadow + (0,))
        sh.putalpha(layer.getchannel("A").point(lambda v: int(v * 0.8)))
        if shadow_blur:
            sh = sh.filter(ImageFilter.GaussianBlur(shadow_blur * fs))
        out.alpha_composite(sh, (px + int(shadow_off[0] * fs), py + int(shadow_off[1] * fs)))
    out.alpha_composite(layer, (px, py))
    return out


def compose(base: Image.Image, *layers: Image.Image) -> Image.Image:
    out = base.convert("RGBA").copy()
    for l in layers:
        out.alpha_composite(l)
    return out
