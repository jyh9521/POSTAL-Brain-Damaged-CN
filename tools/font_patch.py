"""把动态 TMP 字体 "LiberationSans SDF - Fallback" 改成中文字体（内容包和 sharedassets0 各有一份）。

做法：替换它引用的 Font 对象的字体数据，清空原有字形表，放大图集并开启多图集，
再把它加入游戏主字体 FONT_Text / FONT_InputText 的后备列表。游戏运行时由 TMP
按需从中文字体生成字形，不需要预先烘焙图集。
"""
from __future__ import annotations

import io
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

FALLBACK_NAME = "LiberationSans SDF - Fallback"
ADD_FALLBACK_TO = ("FONT_Text", "FONT_InputText")

POINT_SIZE = 64
PADDING = 7
ATLAS = 4096


def fill_missing(font: TTFont, fill_src: Path, chars: set[str]) -> list[str]:
    """把主字体缺的字从补字字体复制过来（三次曲线转为二次），返回补上的字。"""
    from fontTools.pens.cu2quPen import Cu2QuPen
    from fontTools.pens.ttGlyphPen import TTGlyphPen

    cmap = font.getBestCmap()
    missing = sorted(c for c in chars if ord(c) not in cmap and c.isprintable())
    if not missing:
        return []
    if "glyf" not in font:
        raise SystemExit("补字只支持 TrueType 轮廓的主字体")
    fill = TTFont(str(fill_src))
    fcmap = fill.getBestCmap()
    scale = font["head"].unitsPerEm / fill["head"].unitsPerEm
    if scale != 1:
        raise SystemExit("补字字体和主字体的 unitsPerEm 不同")
    gs = fill.getGlyphSet()
    added = []
    for c in missing:
        src = fcmap.get(ord(c))
        if src is None:
            continue
        name = f"fill_{ord(c):04X}"
        pen = TTGlyphPen(None)
        gs[src].draw(Cu2QuPen(pen, max_err=1.0, reverse_direction=True))
        g = pen.glyph()
        font["glyf"][name] = g
        g.recalcBounds(font["glyf"])
        font["hmtx"][name] = (fill["hmtx"][src][0], getattr(g, "xMin", 0))
        for t in font["cmap"].tables:
            if t.isUnicode():
                t.cmap[ord(c)] = name
        added.append(c)
    order = list(font["glyf"].glyphOrder)  # glyf 赋值时已追加新字形名
    font.setGlyphOrder(order)
    font["maxp"].numGlyphs = len(order)
    return added


def subset_font(src: Path, chars: set[str], fill_src: Path | None = None, log=print) -> bytes:
    font = TTFont(str(src))
    if fill_src is not None:
        added = fill_missing(font, fill_src, chars)
        if added:
            log(f"从 {fill_src.name} 补字: {''.join(added)}")
    opts = subset.Options()
    opts.layout_features = ["*"]
    opts.name_IDs = ["*"]
    opts.name_languages = ["*"]
    opts.notdef_outline = True
    opts.hinting = False
    opts.glyph_names = False
    sub = subset.Subsetter(opts)
    sub.populate(unicodes={ord(c) for c in chars})
    sub.subset(font)
    buf = io.BytesIO()
    font.save(buf)
    return buf.getvalue()


def face_info(font_bytes: bytes, old: dict) -> dict:
    f = TTFont(io.BytesIO(font_bytes))
    upem = f["head"].unitsPerEm
    s = POINT_SIZE / upem
    hhea = f["hhea"]
    os2 = f["OS/2"]
    post = f["post"]
    asc = hhea.ascent * s
    desc = hhea.descent * s
    line = (hhea.ascent - hhea.descent + hhea.lineGap) * s
    cap = (getattr(os2, "sCapHeight", 0) or 0.7 * upem) * s
    mean = (getattr(os2, "sxHeight", 0) or 0.5 * upem) * s
    names = f["name"]
    fi = dict(old)
    fi.update(
        m_FamilyName=names.getDebugName(1) or "Source Han Sans SC",
        m_StyleName=names.getDebugName(2) or "Regular",
        m_PointSize=POINT_SIZE,
        m_Scale=1.0,
        m_LineHeight=line,
        m_AscentLine=asc,
        m_CapLine=round(cap),
        m_MeanLine=round(mean),
        m_Baseline=0.0,
        m_DescentLine=desc,
        m_SuperscriptOffset=asc,
        m_SubscriptOffset=post.underlinePosition * s,
        m_UnderlineOffset=post.underlinePosition * s,
        m_UnderlineThickness=post.underlineThickness * s,
        m_StrikethroughOffset=mean / 2.5,
        m_StrikethroughThickness=post.underlineThickness * s,
        m_TabWidth=(f["hmtx"]["space"][0] if "space" in f["hmtx"].metrics else upem / 4) * s * 10 / 10,
    )
    return fi


FONT_NAMES = {FALLBACK_NAME, *ADD_FALLBACK_TO}
# 主菜单等场景直接引用 sharedassets0 里的同名字体副本，内容包里的副本只供可寻址资源使用，两处都要改
FONT_FILES = ("sharedassets0.assets",)


def font_asset_node(bundle_env):
    """内容包里 TMP_FontAsset 的类型树，用来解析没有类型树的独立文件。"""
    from pbd_assets import TMP_FONT_CLASS, find_by_script

    return find_by_script(bundle_env, TMP_FONT_CLASS)[0][0].serialized_type.node


def collect_fonts(env, node=None):
    """按名称找到需要改的 TMP 字体资源。node 为 None 时使用文件自带的类型树。"""
    out = {}
    for o in env.objects:
        if o.type.name != "MonoBehaviour":
            continue
        try:
            n = o.peek_name()
        except Exception:
            continue
        if n not in FONT_NAMES:
            continue
        tt = o.read_typetree(nodes=node) if node is not None else o.read_typetree()
        if "m_AtlasPopulationMode" not in tt or n in out:
            raise SystemExit(f"字体资源 {n} 结构异常或重复")
        out[n] = (o, tt)
    return out


def patch_fonts(env, font_bytes: bytes, node=None, log=print) -> None:
    """node 为 None 表示文件带类型树（内容包）；否则用给定的 TMP_FontAsset 类型树读写。"""
    objs = {o.path_id: o for o in env.objects}
    fonts = collect_fonts(env, node)
    save = (lambda o, t: o.save_typetree(t)) if node is None else (lambda o, t: o.save_typetree(t, nodes=node))
    if FALLBACK_NAME not in fonts:
        raise SystemExit(f"找不到 {FALLBACK_NAME}")
    fobj, ftt = fonts[FALLBACK_NAME]
    if ftt["m_AtlasPopulationMode"] != 1:
        raise SystemExit("后备字体不是动态模式，结构和预期不同")
    src_pid = ftt["m_SourceFontFile"]["m_PathID"]
    if ftt["m_SourceFontFile"]["m_FileID"] != 0 or src_pid not in objs:
        raise SystemExit("后备字体的源字体不在同一文件")

    # 1. Font 对象换成中文字体数据
    font_obj = objs[src_pid]
    ft = font_obj.read_typetree()
    ft["m_FontData"] = list(font_bytes) if isinstance(ft["m_FontData"], list) else font_bytes
    fam = TTFont(io.BytesIO(font_bytes))["name"].getDebugName(1) or "Source Han Sans SC"
    ft["m_FontNames"] = [fam]
    font_obj.save_typetree(ft)
    log(f"字体数据已替换: {len(font_bytes)} 字节 ({fam})")

    # 2. TMP 字体资源：清空字形，放大图集，开启多图集
    ftt["m_FaceInfo"] = face_info(font_bytes, ftt["m_FaceInfo"])
    ftt["m_GlyphTable"] = []
    ftt["m_CharacterTable"] = []
    ftt["m_UsedGlyphRects"] = []
    ftt["m_FreeGlyphRects"] = [{"m_X": 0, "m_Y": 0, "m_Width": ATLAS - 1, "m_Height": ATLAS - 1}]
    ftt["m_FontFeatureTable"]["m_GlyphPairAdjustmentRecords"] = []
    ftt["m_AtlasWidth"] = ATLAS
    ftt["m_AtlasHeight"] = ATLAS
    ftt["m_AtlasPadding"] = PADDING
    ftt["m_IsMultiAtlasTexturesEnabled"] = 1
    ftt["m_AtlasTextureIndex"] = 0
    cs = ftt["m_CreationSettings"]
    cs.update(pointSize=POINT_SIZE, padding=PADDING, atlasWidth=ATLAS, atlasHeight=ATLAS)
    if len(ftt["m_AtlasTextures"]) != 1:
        raise SystemExit("后备字体图集数量不是 1")
    tex_pid = ftt["m_AtlasTextures"][0]["m_PathID"]
    save(fobj, ftt)

    # 3. 图集纹理改为 ATLAS x ATLAS 的空白 Alpha8
    tobj = objs[tex_pid]
    tt = tobj.read_typetree()
    if tt["m_TextureFormat"] != 1:
        raise SystemExit("图集格式不是 Alpha8")
    tt["m_Width"] = ATLAS
    tt["m_Height"] = ATLAS
    tt["m_CompleteImageSize"] = ATLAS * ATLAS
    tt["m_MipCount"] = 1
    tt["image data"] = bytes(ATLAS * ATLAS)
    tt["m_StreamData"] = {"offset": 0, "size": 0, "path": ""}
    tobj.save_typetree(tt)

    # 4. 材质里的图集尺寸与梯度
    mat = objs[ftt["material"]["m_PathID"]]
    mt = mat.read_typetree()
    floats = mt["m_SavedProperties"]["m_Floats"]
    seen = set()
    for i, (k, v) in enumerate(floats):
        if k == "_TextureWidth":
            floats[i] = (k, float(ATLAS)); seen.add(k)
        elif k == "_TextureHeight":
            floats[i] = (k, float(ATLAS)); seen.add(k)
        elif k == "_GradientScale":
            floats[i] = (k, float(PADDING + 1)); seen.add(k)
    if len(seen) != 3:
        raise SystemExit(f"后备字体材质缺少属性: {seen}")
    mat.save_typetree(mt)

    # 5. 加入主字体后备列表
    ref = {"m_FileID": 0, "m_PathID": fobj.path_id}
    for name in ADD_FALLBACK_TO:
        o, t = fonts[name]
        tbl = t["m_FallbackFontAssetTable"]
        if not any(r["m_PathID"] == fobj.path_id for r in tbl):
            tbl.append(ref)
            save(o, t)
            log(f"{name} 已加入中文后备字体")
