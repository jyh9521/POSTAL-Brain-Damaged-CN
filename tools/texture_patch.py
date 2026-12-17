"""把重绘好的贴图写回 Texture2D。

原图多用 DXT/BC7 压缩并放在 .resS 里。这里改存成不压缩的 RGBA32（不透明的用 RGB24），
数据直接写进对象本身，.resS 保持原样不动。原图带 mipmap 的，按新尺寸重新生成整条 mipmap。
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image

RGB24, RGBA32 = 3, 4


def target_format(img: Image.Image) -> int:
    return RGBA32 if img.mode == "RGBA" and img.getchannel("A").getextrema()[0] < 255 else RGB24


def patch_textures(env, images: dict[str, Path], log=print) -> int:
    n = 0
    for obj in env.objects:
        if obj.type.name != "Texture2D":
            continue
        name = obj.peek_name()
        if name not in images:
            continue
        tex = obj.read()
        img = Image.open(images[name]).convert("RGBA")
        fmt = target_format(img)
        if fmt == RGB24:
            img = img.convert("RGB")
        mips = 1
        if (tex.m_MipCount or 1) > 1:
            mips = int(math.log2(min(img.size))) - 1
        tex.set_image(img, target_format=fmt, mipmap_count=mips)
        tex.save()
        n += 1
        log(f"  贴图 {name}: {img.size[0]}x{img.size[1]} 格式 {fmt} mip {tex.m_MipCount}")
    return n
