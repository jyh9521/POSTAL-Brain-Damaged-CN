"""把译文写回游戏资源，输出到 build/patch/ 下与游戏目录相同的结构。

用法:
    python tools/build.py --game "<游戏目录>" --font "<ZCOOLQingKeHuangYou-Regular.ttf>" --fill-font "<SourceHanSansSC-Regular.otf>"

译文写入每条 LocalizedString 的 [EN] 槽位，所以游戏语言选 English 时显示中文。
原版文件只读，不会被修改。
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import time
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import font_patch  # noqa: E402
import redraw_images  # noqa: E402
import texture_patch  # noqa: E402
import manifest as mf  # noqa: E402
import pbd_assets as pa  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LANG_SLOT = "[EN]"


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def load_targets(locale: str) -> dict[str, str]:
    doc = json.loads((ROOT / "locales" / locale / "catalog.json").read_text(encoding="utf-8"))
    out = {}
    for e in doc["strings"]:
        if e["disposition"] in ("translated", "keep_source", "intentional_empty") and e["target"] is not None:
            out[e["id"]] = e["target"]
    return out


def patch_loc_env(env, node, res_name: str, targets: dict[str, str], is_bundle: bool) -> int:
    n = 0
    for obj, tt in pa.iter_localized_strings(env, node):
        sid = "LOC:" + tt["_id"]
        vid = pa.variant_id(sid, res_name)
        t = targets.get(vid, targets.get(sid))
        if t is None:
            continue
        i = tt["_keys"].index(LANG_SLOT)
        if tt["_values"][i] == t:
            continue
        tt["_values"][i] = t
        if is_bundle:
            obj.save_typetree(tt)
        else:
            obj.save_typetree(tt, nodes=node)
        n += 1
    return n


def patch_tmp_env(env, node, gscripts, targets: dict[str, str]) -> int:
    """改写 TMP 组件上直接写死的文字。node 为 None 表示文件带类型树（内容包）。"""
    n = 0
    for obj, tt in pa.iter_tmp_texts(env, node, gscripts):
        t = targets.get(pa.static_id(tt["m_text"]))
        if t is None or t == tt["m_text"]:
            continue
        tt["m_text"] = t
        if node is None:
            obj.save_typetree(tt)
        else:
            obj.save_typetree(tt, nodes=node)
        n += 1
    return n


def patch_i18n_textassets(env, targets: dict[str, str]) -> int:
    n = 0
    for obj in env.objects:
        if obj.type.name != "TextAsset":
            continue
        d = obj.read()
        if d.m_Name not in pa.I18N_TEXTASSETS:
            continue
        doc = yaml.safe_load(d.m_Script)
        en = doc["languages"]["en"]
        changed = False
        for k in list(en):
            t = targets.get(f"I18N:{k}")
            if t is not None and en[k] != t:
                en[k] = t
                changed = True
                n += 1
        if changed:
            d.m_Script = yaml.safe_dump(doc, allow_unicode=True, sort_keys=False, width=1 << 20)
            d.save()
    return n


CRC_RE = re.compile(rb'"\x00m\x00_\x00C\x00r\x00c\x00"\x00:\x00((?:[0-9]\x00)+)')


def blank_catalog_crc(src: Path, dst: Path, bundle_hash: str) -> None:
    """把被改动内容包的 CRC 置 0（等长替换，用空格补齐），其余内容不动。"""
    cat = json.loads(src.read_text(encoding="utf-8"))
    import base64

    raw = bytearray(base64.b64decode(cat["m_ExtraDataString"]))
    anchor = ('"m_Hash":"' + bundle_hash + '"').encode("utf-16-le")
    pos = raw.find(anchor)
    if pos < 0 or raw.find(anchor, pos + 1) >= 0:
        raise SystemExit("catalog 里找不到唯一的内容包记录")
    m = CRC_RE.search(raw, pos)
    if not m or m.start() - pos > 200:
        raise SystemExit("catalog 里找不到内容包 CRC")
    digits = m.group(1)
    new = "0".encode("utf-16-le") + " ".encode("utf-16-le") * (len(digits) // 2 - 1)
    raw[m.start(1):m.end(1)] = new
    cat["m_ExtraDataString"] = base64.b64encode(bytes(raw)).decode()
    text = src.read_text(encoding="utf-8")
    old_b64 = json.loads(text)["m_ExtraDataString"]
    if text.count(old_b64) != 1:
        raise SystemExit("catalog 结构和预期不同")
    dst.write_text(text.replace(old_b64, cat["m_ExtraDataString"]), encoding="utf-8")


def collect_chars(targets: dict[str, str], extra: Path) -> set[str]:
    chars = set()
    for t in targets.values():
        chars.update(t)
    if extra.exists():
        chars.update(extra.read_text(encoding="utf-8"))
    chars.update(chr(c) for c in range(0x20, 0x7F))
    chars.discard("\n")
    return chars


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", required=True)
    ap.add_argument("--font", required=True, help="中文字体，默认用站酷庆科黄油体 ZCOOLQingKeHuangYou-Regular.ttf")
    ap.add_argument("--fill-font", help="补字字体，主字体缺的字（如 · ç ñ）从这里复制，用思源黑体 SourceHanSansSC-Regular.otf")
    ap.add_argument("--locale", default="zh-CN")
    ap.add_argument("--out", default=str(ROOT / "build" / "patch"))
    ap.add_argument("--no-images", action="store_true", help="不替换图片（只汉化文本和字体）")
    ap.add_argument("--skip-manifest", action="store_true", help="跳过输入文件哈希校验（仅调试用）")
    args = ap.parse_args()

    data = pa.game_data_dir(args.game)
    if not args.skip_manifest:
        mf.verify_inputs(Path(args.game), ROOT / "manifest" / "inputs.json")
    out_root = Path(args.out)
    out_data = out_root / pa.DATA_DIR_NAME
    if out_root.exists():
        shutil.rmtree(out_root)
    out_data.mkdir(parents=True)

    targets = load_targets(args.locale)
    log(f"可用译文 {len(targets)} 条")

    bundles = pa.bundle_paths(data)
    if len(bundles) != 1:
        raise SystemExit("内容包数量和预期不同")
    bpath = bundles[0]
    benv = pa.load(bpath)
    node = pa.localized_string_node(benv)
    font_node = font_patch.font_asset_node(benv)
    tmp_node = pa.tmp_text_node(benv)
    gscripts = pa.script_map(pa.load(data / pa.SCRIPT_FILE))
    chars = collect_chars(targets, ROOT / "locales" / args.locale / "font_charset.txt")
    font_bytes = font_patch.subset_font(Path(args.font), chars, Path(args.fill_font) if args.fill_font else None, log=log)
    images = {} if args.no_images else redraw_images.generate(data, ROOT / "build" / "images", log=log)

    for fn in pa.SERIALIZED_FILES:
        env = pa.load(data / fn)
        n = patch_loc_env(env, node, fn, targets, is_bundle=False)
        if fn == "resources.assets":
            n += patch_i18n_textassets(env, targets)
        n += patch_tmp_env(env, tmp_node, gscripts, targets)
        log(f"{fn}: 改动 {n} 条")
        if fn in font_patch.FONT_FILES:
            font_patch.patch_fonts(env, font_bytes, node=font_node, log=log)
        texture_patch.patch_textures(env, images, log=log)
        f = list(env.files.values())[0]
        (out_data / fn).write_bytes(f.save())
        del env, f

    for fn in pa.STATIC_TEXT_FILES:
        env = pa.load(data / fn)
        n = patch_tmp_env(env, tmp_node, gscripts, targets)
        log(f"{fn}: 改动 {n} 条")
        f = list(env.files.values())[0]
        (out_data / fn).write_bytes(f.save())
        del env, f

    n = patch_loc_env(benv, node, "aa/" + bpath.name.split("_")[-1][:8], targets, is_bundle=True)
    n += patch_tmp_env(benv, None, None, targets)
    log(f"{bpath.name}: 改动 {n} 条")
    font_patch.patch_fonts(benv, font_bytes, log=log)
    texture_patch.patch_textures(benv, images, log=log)
    bfile = list(benv.files.values())[0]
    log("正在压缩内容包（需要几分钟）")
    out_b = out_data / pa.AA_REL / bpath.name
    out_b.parent.mkdir(parents=True, exist_ok=True)
    out_b.write_bytes(bfile.save(packer="lz4"))
    del benv, bfile

    bundle_hash = bpath.stem.split("_")[-1]
    blank_catalog_crc(data / "StreamingAssets/aa/catalog.json", out_data / "StreamingAssets/aa/catalog.json", bundle_hash)
    log("catalog.json 已更新")
    mf.write_output_manifest(out_root, ROOT / "build" / "patch-manifest.json")
    log("完成")


if __name__ == "__main__":
    main()
