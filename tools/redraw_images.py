"""从原版贴图生成汉化贴图：抹掉原文字，按原风格重绘中文。

    python tools/redraw_images.py --game "<游戏目录>" [--only 名称 ...]

输出到 build/images/<贴图名>.png，build.py 会把它们写回游戏。仓库里只放这份重绘配方，
不放游戏原图和成品图。坐标都按原图像素给出。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pbd_assets as pa  # noqa: E402
import redraw_lib as R  # noqa: E402
import redraw_logo  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DEP = ROOT / "build" / "dependencies"
SANS = str(DEP / "SourceHanSansSC-Regular.otf")
HAND = str(DEP / "ZCOOLKuaiLe-Regular.ttf")
SERIF = str(DEP / "NotoSerifSC-VF.ttf")
OUT = ROOT / "build" / "images"

WHITE = (255, 255, 255)
INK = (28, 22, 12)


def region(m, box, maxw=None, maxh=None, skip_top=False):
    """取 box 内的掩码；给出 maxw/maxh 时只保留不超过该尺寸的连通块（去掉边框、底纹等大块）。"""
    x0, y0, x1, y1 = box
    out = np.zeros_like(m)
    sub = m[y0:y1, x0:x1]
    if maxw is None and maxh is None and not skip_top:
        out[y0:y1, x0:x1] = sub
        return out
    n, lab, st, _ = cv2.connectedComponentsWithStats(sub, 8)
    keep = np.zeros_like(sub)
    for i in range(1, n):
        x, y, w, h, _a = st[i]
        if skip_top and y == 0:
            continue
        if (maxw is None or w <= maxw) and (maxh is None or h <= maxh):
            keep[lab == i] = 1
    out[y0:y1, x0:x1] = keep
    return out


def upscale(img, k):
    return img.resize((img.width * k, img.height * k), Image.NEAREST)


def vtext(size, box, lines, color, maxs, font=SANS, bold=0.03, gap=0.08, rot=90):
    """竖条招牌上的横排文字，整体旋转 rot 度后居中放进 box。"""
    x0, y0, x1, y1 = box
    w, h = (y1 - y0, x1 - x0) if rot in (90, 270) else (x1 - x0, y1 - y0)
    t = R.styled_text((w + 60, h + 60), lines, font, (30, 30, 30 + w, 30 + h), fill=color, outline=color,
                      outline_w=bold, line_gap=gap, max_size=maxs)
    t = t.crop(t.getbbox()).rotate(rot, expand=True)
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    layer.alpha_composite(t, (int((x0 + x1) / 2 - t.width / 2), int((y0 + y1) / 2 - t.height / 2)))
    return layer


# ---------------- 各贴图的配方 ----------------

def ui_pbdlogo(img):
    return redraw_logo.build_logo(img.size, SANS, HAND)


def billboard(lines, cut_x, box):
    def f(img):
        a = R.to_np(img)
        y = R.color_mask(a, h=(15, 40), s=(120, 255), v=(150, 255))
        y[:, cut_x:] = 0
        clean = R.inpaint(img, R.grow(y, 9), radius=9, grain=2.5)
        t = R.styled_text(img.size, lines, HAND, box, fill=(255, 236, 40), fill2=(255, 190, 0), outline=(15, 8, 5),
                          outline_w=0.07, halo=(120, 30, 10), halo_w=0.025, rotate=4, line_gap=0.0)
        return R.compose(clean, t)
    return f


def wallmarkt_signs(img):
    a = R.to_np(img)
    white = R.color_mask(a, s=(0, 75), v=(160, 255))
    yellow = R.color_mask(a, h=(10, 35), s=(100, 255), v=(110, 255))
    signs = [((19, 140, 64, 238), ["零食"]), ((180, 140, 224, 238), ["玩具"]), ((232, 140, 276, 238), ["收银台"]),
             ((286, 140, 330, 238), ["特价！"]), ((446, 140, 490, 238), ["杂货区"]), ((180, 243, 224, 340), ["家居"]),
             ((286, 243, 330, 340), ["生鲜"]), ((339, 243, 383, 340), ["乳制品"]), ((392, 243, 436, 340), ["烘焙"]),
             ((445, 243, 490, 340), ["饮料"])]
    mask = np.zeros(a.shape[:2], np.uint8)
    for (x0, y0, x1, y1), _ in signs:
        mask |= region(white, (x0 + 3, y0, x1 - 3, y1), maxw=0.85 * (x1 - x0 - 6), maxh=0.95 * (y1 - y0))
    for b in [(72, 168, 88, 237), (131, 168, 170, 237), (338, 172, 367, 236), (407, 168, 438, 237)]:
        mask |= region(white, b, maxw=0.85 * (b[2] - b[0]), maxh=0.95 * (b[3] - b[1]))
    mask = R.grow(mask, 1)
    ub = region(yellow, (168, 468, 326, 504), maxw=0.85 * 158, maxh=0.95 * 36)
    ubm = np.maximum(R.grow(ub, 2), np.roll(np.roll(R.grow(ub, 1), 2, 0), 2, 1))
    ubm[:470, :] = 0
    ubm &= (1 - white)
    clean = R.inpaint(img, mask | ubm, radius=3, grain=3)
    layers = [vtext(img.size, (x0 + 10, y0 + 22, x1 - 10, y1 - 8), l, WHITE, 22) for (x0, y0, x1, y1), l in signs]
    layers += [vtext(img.size, (73, 172, 87, 234), ["折扣"], WHITE, 12),
               vtext(img.size, (133, 176, 169, 234), ["超低", "价格"], WHITE, 15),
               vtext(img.size, (340, 176, 364, 232), ["快囤", "厕纸"], WHITE, 11),
               vtext(img.size, (409, 172, 436, 234), ["病毒", "要来了！"], WHITE, 11)]
    box = (187, 474, 317, 502)
    sh = R.styled_text(img.size, ["超级中心"], SANS, box, fill=(20, 40, 110), outline=(20, 40, 110), outline_w=0.04, max_size=26)
    layers.append(sh.transform(sh.size, Image.AFFINE, (1, 0, -2, 0, 1, -2)))
    layers.append(R.styled_text(img.size, ["超级中心"], SANS, box, fill=(248, 176, 30), outline=(248, 176, 30), outline_w=0.04, max_size=26))
    return R.compose(clean, *layers)


def hay_sign(img):
    img = upscale(img, 4)
    a = R.to_np(img)
    m = region(R.color_mask(a, v=(0, 120)), (224, 600, 460, 704))
    clean = R.inpaint(img, R.grow(m, 4), radius=6, grain=6)
    t = R.styled_text(img.size, ["干草之跃"], SANS, (232, 612, 456, 692), fill=INK, outline=INK, outline_w=0.045, max_size=70)
    return R.compose(clean, t)


def signs(img):
    """门牌在模型上是镜像贴的，中文也要镜像。"""
    img = upscale(img, 4)
    a = R.to_np(img)
    m = region(R.color_mask(a, v=(0, 130)), (32, 296, 232, 356))
    clean = R.inpaint(img, R.grow(m, 3), radius=5, grain=6)
    t = R.styled_text(img.size, ["老爸房间", "禁止入内！"], SANS, (44, 298, 224, 354), fill=INK, outline=INK,
                      outline_w=0.035, line_gap=0.04, max_size=30)
    t = ImageOps.mirror(t)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    layer.alpha_composite(t, (44 + 224 - img.width, 0))
    return R.compose(clean, layer)


def vote_banners(img):
    a = R.to_np(img)
    blue = R.color_mask(a, h=(100, 135), s=(80, 255), v=(30, 255))
    dark = R.color_mask(a, v=(0, 120))
    red = R.color_mask(a, h=(0, 10), s=(80, 255), v=(60, 255)) | R.color_mask(a, h=(165, 180), s=(80, 255), v=(60, 255))
    mask = region(blue, (48, 52, 138, 98), 60, 45, True) | region(blue, (50, 194, 136, 224), 30, 30) | region(blue, (216, 400, 322, 460), 60, 50)
    for x0, x1 in [(200, 280), (291, 368)]:
        mask |= region(dark, (x0, 4, x1, 25)) | region(dark, (x0, 72, x1, 95))
    mask |= region(dark, (384, 6, 462, 34)) | region(red, (384, 38, 462, 90))
    clean = R.inpaint(img, R.grow(mask, 2), radius=4, grain=5)
    navy, bred = (22, 30, 130), (170, 30, 25)
    T = lambda lines, box, col, rot=0, w=0.04: R.styled_text(img.size, lines, HAND, box, fill=col, outline=col, outline_w=w, rotate=rot)  # noqa: E731
    return R.compose(clean,
                     T(["迪克森"], (52, 58, 134, 96), navy, 2), T(["投票"], (60, 195, 128, 224), navy),
                     T(["迪克森"], (220, 402, 318, 458), navy, 3),
                     T(["只投"], (210, 5, 270, 25), INK, -3, 0.03), T(["迪克森"], (205, 73, 276, 95), INK, 2, 0.03),
                     T(["只投"], (300, 5, 360, 25), INK, 2, 0.03), T(["迪克斯"], (298, 73, 362, 95), INK, -2, 0.03),
                     T(["投票"], (392, 8, 456, 34), INK, -2), T(["迪克斯"], (388, 42, 460, 86), bred, -4))


def bilboard_dixon(img):
    a = R.to_np(img)
    blue = R.color_mask(a, h=(100, 135), s=(80, 255), v=(30, 255))
    mask = region(blue, (214, 368, 296, 460), 60, 50)
    clean = R.inpaint(img, R.grow(mask, 2), radius=4, grain=4)
    navy = (25, 30, 135)
    T = lambda lines, box, rot: R.styled_text(img.size, lines, HAND, box, fill=navy, outline=navy, outline_w=0.04, rotate=rot)  # noqa: E731
    return R.compose(clean, T(["迪克森"], (216, 372, 294, 410), 3), T(["&"], (240, 410, 270, 428), 0),
                     T(["里昂"], (230, 428, 282, 458), -2))


def wh_posters(img):
    a = R.to_np(img)
    red = R.color_mask(a, h=(0, 10), s=(120, 255), v=(90, 255)) | R.color_mask(a, h=(168, 180), s=(120, 255), v=(90, 255))
    dark = R.color_mask(a, v=(0, 90))
    poster = np.zeros_like(red)
    poster[150:280, 12:102] = 1
    m1 = poster & (1 - red)
    m2 = region(dark, (410, 282, 504, 310), 40, 30)
    halt = (red | dark) & np.pad(np.ones((40, 92), np.uint8), ((368, 104), (410, 10)))
    m2 |= region(halt, (410, 368, 502, 408), 40, 45)
    clean = R.inpaint(img, R.grow(m1, 1) | R.grow(m2, 2), radius=4, grain=3)
    out = (40, 10, 10)
    return R.compose(clean,
                     R.styled_text(img.size, ["老二哥"], HAND, (18, 152, 96, 196), fill=WHITE, outline=out, outline_w=0.07, rotate=-4),
                     R.styled_text(img.size, ["在盯着"], HAND, (16, 200, 100, 244), fill=INK, outline=None, rotate=3),
                     R.styled_text(img.size, ["你！"], HAND, (34, 246, 82, 280), fill=WHITE, outline=out, outline_w=0.07, rotate=-2),
                     R.styled_text(img.size, ["红毛佬"], HAND, (414, 284, 500, 308), fill=INK, outline=INK, outline_w=0.04, rotate=-1),
                     R.styled_text(img.size, ["站住！"], HAND, (414, 370, 498, 406), fill=(235, 20, 35), outline=(45, 20, 20),
                                   outline_w=0.06, rotate=-3))


def comiccon_posters_2(img):
    a = R.to_np(img)
    white = R.color_mask(a, s=(0, 60), v=(200, 255))
    m = np.zeros(a.shape[:2], np.uint8)
    for box in [(90, 686, 366, 718), (66, 730, 440, 782), (86, 840, 400, 870), (176, 876, 304, 904)]:
        m |= region(white, box, 60, 50)
    grown = R.grow(m, 3)
    shadow = grown | np.roll(np.roll(grown, 3, 0), 2, 1) | np.roll(np.roll(grown, 3, 0), -2, 1)
    red = R.color_mask(a, h=(0, 10), s=(120, 255), v=(100, 255)) | R.color_mask(a, h=(168, 180), s=(120, 255), v=(100, 255))
    sign = region(red, (616, 158, 730, 212), 20, 20)
    clean = R.inpaint(img, shadow | R.grow(sign, 1), radius=5, grain=3)

    def italic(layer, cy):
        k = 0.2
        return layer.transform(layer.size, Image.AFFINE, (1, k, -k * cy, 0, 1, 0), resample=Image.BICUBIC)

    def drop(lines, box, mx):
        cy = (box[1] + box[3]) / 2
        sh = R.styled_text(img.size, lines, SANS, box, fill=(25, 25, 25), outline=(25, 25, 25), outline_w=0.045, max_size=mx)
        sh = italic(sh, cy).transform(sh.size, Image.AFFINE, (1, 0, 2, 0, 1, -3))
        return [sh, italic(R.styled_text(img.size, lines, SANS, box, fill=WHITE, outline=WHITE, outline_w=0.045, max_size=mx), cy)]

    layers = drop(["见面会"], (130, 684, 310, 720), 40) + drop(["里昂·达斯克"], (70, 728, 424, 784), 64)
    layers += drop(["会议厅"], (150, 838, 330, 872), 34) + drop(["凌晨 3:33"], (170, 874, 310, 906), 32)
    layers.append(R.styled_text(img.size, ["光明会", "成员专用"], SANS, (626, 160, 724, 210), fill=(225, 20, 25),
                                outline=(225, 20, 25), outline_w=0.01, line_gap=0.1))
    return R.compose(clean, *layers)


def newspaper_hq(img):
    """杂志刊头 FASHION 换成“时尚”；人物头发压在字上，所以新字只画在背景上。"""
    a = R.to_np(img)
    white = R.color_mask(a, s=(0, 50), v=(170, 255))
    m = region(white, (266, 170, 504, 216))
    clean = R.inpaint(img, R.grow(m, 1), radius=3, grain=1)
    t = R.styled_text(img.size, ["时 尚"], SERIF, (272, 166, 500, 216), fill=(245, 245, 245), outline=(245, 245, 245), outline_w=0.0)
    figure = (R.color_mask(a, s=(70, 255), v=(50, 255)) > 0)
    figure[:195] = False
    ta = np.array(t)
    ta[..., 3] = (ta[..., 3] * (~figure)).astype(np.uint8)
    return R.compose(clean, Image.fromarray(ta, "RGBA"))


RECIPES = {
    "UI_PBDLogo": ui_pbdlogo,
    "Bilboard_01": billboard(["留下来", "吃甜点！"], 300, (40, 18, 300, 182)),
    "Bilboard_02": billboard(["请慢用！"], 330, (30, 30, 330, 160)),
    "Wallmarkt_signs": wallmarkt_signs,
    "Hay_Sign": hay_sign,
    "Signs": signs,
    "DLC_Vote_Banners": vote_banners,
    "DLC_Bilboard_Dixon": bilboard_dixon,
    "WH_Posters": wh_posters,
    "ComicCon_Posters_2": comiccon_posters_2,
    "Menu_NewspaperHQ": newspaper_hq,
}


def load_originals(data: Path, names) -> dict[str, Image.Image]:
    """按名称从独立文件里取原图（内容包里同名的是同一张图的副本）。"""
    want, got = set(names), {}
    for fn in ["resources.assets", "sharedassets0.assets"]:
        env = pa.load(data / fn)
        for o in env.objects:
            if o.type.name != "Texture2D":
                continue
            n = o.peek_name()
            if n in want and n not in got:
                got[n] = o.read().image.convert("RGBA")
        del env
    missing = want - got.keys()
    if missing:
        raise SystemExit(f"找不到原图: {sorted(missing)}")
    return got


def generate(data: Path, out_dir: Path = OUT, names=None, log=print) -> dict[str, Path]:
    """生成全部（或指定的）汉化贴图，返回 名称 -> PNG 路径。"""
    names = list(names or RECIPES)
    orig = load_originals(data, names)
    out_dir.mkdir(parents=True, exist_ok=True)
    result = {}
    for n in names:
        img = RECIPES[n](orig[n])
        result[n] = out_dir / f"{n}.png"
        img.save(result[n])
        log(f"重绘 {n}: {orig[n].size} -> {img.size}")
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--game")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--src", help="改用已导出的原图目录（<名称>.png），调配方时用")
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    if a.src:
        out_dir = Path(a.out)
        out_dir.mkdir(parents=True, exist_ok=True)
        for n in a.only or list(RECIPES):
            RECIPES[n](Image.open(Path(a.src) / f"{n}.png").convert("RGBA")).save(out_dir / f"{n}.png")
            print(n)
    else:
        if not a.game:
            ap.error("需要 --game 或 --src")
        generate(pa.game_data_dir(a.game), Path(a.out), a.only)


if __name__ == "__main__":
    main()
