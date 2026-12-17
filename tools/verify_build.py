"""读回构建输出，确认译文、字体和 catalog 改动都已写入，且未改动的条目保持原样。

用法:
    python tools/verify_build.py --game "<游戏目录>" [--patch build/patch]
"""
from __future__ import annotations

import argparse
import base64
import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build as bd  # noqa: E402
import font_patch as fp  # noqa: E402
import pbd_assets as pa  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def loc_values(env, node, res_name):
    out = {}
    for obj, tt in pa.iter_localized_strings(env, node):
        out[(obj.path_id)] = (tt["_id"], dict(zip(tt["_keys"], tt["_values"])))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", required=True)
    ap.add_argument("--patch", default=str(ROOT / "build" / "patch"))
    ap.add_argument("--locale", default="zh-CN")
    a = ap.parse_args()
    data = pa.game_data_dir(a.game)
    pdata = Path(a.patch) / pa.DATA_DIR_NAME
    targets = bd.load_targets(a.locale)
    errors = []

    bpath = pa.bundle_paths(data)[0]
    ob = pa.load(bpath)
    node = pa.localized_string_node(ob)
    pb = pa.load(pdata / pa.AA_REL / bpath.name)

    pairs = [(pa.load(data / f), pa.load(pdata / f), f) for f in pa.SERIALIZED_FILES]
    pairs.append((ob, pb, "aa/" + bpath.name.split("_")[-1][:8]))
    checked = 0
    for oenv, penv, res in pairs:
        ov, pv = loc_values(oenv, node, res), loc_values(penv, node, res)
        if ov.keys() != pv.keys():
            errors.append(f"{res}: LocalizedString 对象集合变了")
            continue
        for pid, (sid, ovals) in ov.items():
            _, pvals = pv[pid]
            full = "LOC:" + sid
            t = targets.get(pa.variant_id(full, res), targets.get(full))
            want = dict(ovals)
            if t is not None:
                want[bd.LANG_SLOT] = t
            if pvals != want:
                errors.append(f"{res}: {sid} 内容不符")
            checked += 1

    # YAML 文本表
    for oenv, penv, res in pairs[:1]:
        for o, p in zip(oenv.objects, penv.objects):
            if o.type.name != "TextAsset":
                continue
            od, pd = o.read(), p.read()
            if od.m_Name not in pa.I18N_TEXTASSETS:
                if od.m_Script != pd.m_Script:
                    errors.append(f"无关 TextAsset 被改动: {od.m_Name}")
                continue
            odoc, pdoc = yaml.safe_load(od.m_Script), yaml.safe_load(pd.m_Script)
            for lang in odoc["languages"]:
                for k, v in odoc["languages"][lang].items():
                    want = targets.get(f"I18N:{k}", v) if lang == "en" else v
                    if pdoc["languages"][lang].get(k) != want:
                        errors.append(f"YAML {od.m_Name}:{lang}:{k} 不符")
                    checked += 1

    # TMP 组件文字：按对象逐个比对
    tnode = pa.tmp_text_node(ob)
    gscripts = pa.script_map(pa.load(data / pa.SCRIPT_FILE))
    tmp_pairs = [(o, p, r, tnode) for o, p, r in pairs[:-1]]
    tmp_pairs += [(pa.load(data / f), pa.load(pdata / f), f, tnode) for f in pa.STATIC_TEXT_FILES]
    tmp_pairs.append((ob, pb, pairs[-1][2], None))
    for oenv, penv, res, tn in tmp_pairs:
        gs = gscripts if tn is not None else None
        ot = {o.path_id: tt["m_text"] for o, tt in pa.iter_tmp_texts(oenv, tn, gs)}
        pt = {o.path_id: tt for o, tt in pa.iter_tmp_texts(penv, tn, gs)}
        if ot.keys() != pt.keys():
            errors.append(f"{res}: TMP 组件集合变了")
            continue
        for pid, src in ot.items():
            want = targets.get(pa.static_id(src), src)
            if pt[pid]["m_text"] != want:
                errors.append(f"{res}: TMP {pid} 文字不符")
            checked += 1

    # 字体：内容包和 sharedassets0 两处副本
    from fontTools.ttLib import TTFont
    import io

    font_node = fp.font_asset_node(pb)
    font_envs = [("内容包", pb, None)] + [(fn, pa.load(pdata / fn), font_node) for fn in fp.FONT_FILES]
    for label, env, fnode in font_envs:
        fonts = fp.collect_fonts(env, fnode)
        fbo, fb = fonts[fp.FALLBACK_NAME]
        pobjs = {o.path_id: o for o in env.objects}
        fd = pobjs[fb["m_SourceFontFile"]["m_PathID"]].read()
        cmap = TTFont(io.BytesIO(bytes(fd.m_FontData))).getBestCmap()
        missing = sorted({c for t in targets.values() for c in t if c not in "\n\r\t" and ord(c) not in cmap})
        if missing:
            errors.append(f"{label} 字体缺字: {''.join(missing[:50])}")
        for name in fp.ADD_FALLBACK_TO:
            if not any(r["m_PathID"] == fbo.path_id for r in fonts[name][1]["m_FallbackFontAssetTable"]):
                errors.append(f"{label} {name} 没有后备字体")
        tex = pobjs[fb["m_AtlasTextures"][0]["m_PathID"]].read()
        if (tex.m_Width, tex.m_Height) != (fp.ATLAS, fp.ATLAS):
            errors.append(f"{label} 图集尺寸不对")
        print(f"{label} 字体检查完成")

    # 图片：每张重绘图在原图出现过的每个文件里都要换掉，读回的像素要和生成的 PNG 一致
    import numpy as np
    from PIL import Image

    img_dir = ROOT / "build" / "images"
    want = {p.stem: p for p in img_dir.glob("*.png")} if img_dir.exists() else {}
    if not want:
        print("没有重绘图片，跳过图片检查")
    tex_pairs = [(pa.load(data / f), pa.load(pdata / f), f) for f in pa.SERIALIZED_FILES] + [(ob, pb, "内容包")]
    seen = set()
    for oenv, penv, label in tex_pairs if want else []:
        names = {o.peek_name() for o in oenv.objects if o.type.name == "Texture2D"} & want.keys()
        for o in penv.objects:
            if o.type.name != "Texture2D" or o.peek_name() not in names:
                continue
            n = o.peek_name()
            got = np.asarray(o.read().image.convert("RGBA"), dtype=np.int16)
            exp = np.asarray(Image.open(want[n]).convert("RGBA"), dtype=np.int16)
            if got.shape != exp.shape or np.abs(got - exp).max() > 1:
                errors.append(f"{label} 贴图 {n} 和重绘图不一致")
            seen.add(n)
    if want and seen != want.keys():
        errors.append(f"这些重绘图没有写进游戏: {sorted(want.keys() - seen)}")
    elif want:
        print(f"图片检查完成：{len(seen)} 张")

    # catalog
    oc = json.loads((data / "StreamingAssets/aa/catalog.json").read_text(encoding="utf-8"))
    pc = json.loads((pdata / "StreamingAssets/aa/catalog.json").read_text(encoding="utf-8"))
    for k in oc:
        if k != "m_ExtraDataString" and oc[k] != pc[k]:
            errors.append(f"catalog 字段 {k} 被改动")
    ox, px = base64.b64decode(oc["m_ExtraDataString"]), base64.b64decode(pc["m_ExtraDataString"])
    diff = [i for i in range(len(ox)) if ox[i] != px[i]] if len(ox) == len(px) else None
    if diff is None or not diff or diff[-1] - diff[0] > 40:
        errors.append("catalog CRC 改动范围异常")

    print(f"核对 {checked} 项文本")
    if errors:
        print("失败:")
        for e in errors[:100]:
            print(" ", e)
        sys.exit(1)
    print("构建输出校验通过")


if __name__ == "__main__":
    main()
