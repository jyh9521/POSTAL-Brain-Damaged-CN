"""从游戏原版资源提取英文文本，生成或合并 locales/<locale>/catalog.json。

用法:
    python tools/extract.py --game "<游戏目录>" [--locale zh-CN]

合并规则遵循数据合同：按稳定 ID 合并，原文指纹变化时保留译文并改为 needs_review，
新条目为 untranslated，消失的条目移到 retired。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pbd_assets as pa  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def collect(game_root: str):
    data = pa.game_data_dir(game_root)
    bundles = pa.bundle_paths(data)
    if not bundles:
        raise SystemExit("找不到可寻址资源包")
    benv = pa.load(bundles[0])
    node = pa.localized_string_node(benv)

    entries: dict[str, dict] = {}
    conflicts = []

    def add(res_name: str, tt: dict):
        sid = "LOC:" + tt["_id"]
        keys, vals = tt["_keys"], tt["_values"]
        if "[EN]" not in keys:
            raise ValueError(f"{tt['m_Name']} 缺少 [EN]")
        en = vals[keys.index("[EN]")]
        refs = {k: v for k, v in zip(keys, vals) if k != "[EN]"}
        e = entries.get(sid)
        if e is not None and e["source"] != en:
            # 同一 _id 在不同文件里英文不同：按文件区分成独立条目
            conflicts.append((sid, e["source"], en, res_name))
            sid = pa.variant_id(sid, res_name)
            e = entries.get(sid)
        if e is None:
            entries[sid] = {"source": en, "resources": {res_name}, "refs": refs, "asset": tt["m_Name"]}
        else:
            e["resources"].add(res_name)

    for b in bundles:
        env = benv if b == bundles[0] else pa.load(b)
        for _obj, tt in pa.iter_localized_strings(env, node):
            add("aa/" + b.name.split("_")[-1].split(".")[0][:8], tt)
        del env
    for fn in pa.SERIALIZED_FILES:
        env = pa.load(data / fn)
        for _obj, tt in pa.iter_localized_strings(env, node):
            add(fn, tt)
        del env

    # 关卡编辑器 YAML 文本表
    env = pa.load(data / "resources.assets")
    for obj in env.objects:
        if obj.type.name != "TextAsset":
            continue
        d = obj.read()
        if d.m_Name not in pa.I18N_TEXTASSETS:
            continue
        doc = yaml.safe_load(d.m_Script)
        en = doc["languages"]["en"]
        for k, v in en.items():
            sid = f"I18N:{k}"
            if not isinstance(v, str):
                raise ValueError(f"{d.m_Name}:{k} 不是字符串")
            e = entries.get(sid)
            refs = {lang: doc["languages"][lang].get(k) for lang in doc["languages"] if lang != "en"}
            if e is None:
                entries[sid] = {"source": v, "resources": {f"resources.assets/{d.m_Name}"}, "refs": refs, "asset": d.m_Name}
            else:
                e["resources"].add(f"resources.assets/{d.m_Name}")
                if e["source"] != v:
                    conflicts.append((sid, e["source"], v, d.m_Name))
    del env

    # 预制体、场景里直接写在 TMP 组件上的文字（大多是运行时会被覆盖的占位文字）
    def add_tmp(res_name: str, text: str):
        if not text.strip() or not pa.is_text_worth_extracting(text):
            return
        sid = pa.static_id(text)
        e = entries.setdefault(sid, {"source": text, "resources": set(), "refs": {}, "asset": "TextMeshPro"})
        e["resources"].add(res_name)

    tnode = pa.tmp_text_node(benv)
    for _obj, tt in pa.iter_tmp_texts(benv):
        add_tmp("aa/" + bundles[0].name.split("_")[-1][:8], tt["m_text"])
    gscripts = pa.script_map(pa.load(data / pa.SCRIPT_FILE))
    for fn in pa.SERIALIZED_FILES + pa.STATIC_TEXT_FILES:
        env = pa.load(data / fn)
        for _obj, tt in pa.iter_tmp_texts(env, tnode, gscripts):
            add_tmp(fn, tt["m_text"])
        del env
    return entries, conflicts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", required=True)
    ap.add_argument("--locale", default="zh-CN")
    ap.add_argument("--source-revision", default="steam-build-21193832")
    args = ap.parse_args()

    entries, conflicts = collect(args.game)
    for c in conflicts:
        print("警告: 同一 ID 英文不一致", c, file=sys.stderr)

    cat_path = ROOT / "locales" / args.locale / "catalog.json"
    old = {}
    retired = []
    if cat_path.exists():
        doc = json.loads(cat_path.read_text(encoding="utf-8"))
        old = {e["id"]: e for e in doc["strings"]}
        retired = doc.get("retired", [])

    out = []
    for sid in sorted(entries):
        e = entries[sid]
        src = e["source"]
        o = old.get(sid)
        rec = {
            "id": sid,
            "resource": ";".join(sorted(e["resources"])),
            "context": o["context"] if o else "",
            "text_role": o["text_role"] if o else "unknown",
            "source": src,
            "source_sha256": sha(src),
            "target": None,
            "disposition": "untranslated",
            "review": "draft",
            "review_source_sha256": None,
            "reason": "",
        }
        if o:
            for k in ("target", "disposition", "review", "review_source_sha256", "reason"):
                rec[k] = o[k]
            if o["source_sha256"] != rec["source_sha256"] and rec["disposition"] != "untranslated":
                rec["review"] = "needs_review"
        out.append(rec)
    for sid, o in old.items():
        if sid not in entries:
            retired.append(o)

    cat_path.parent.mkdir(parents=True, exist_ok=True)
    doc = {"schema_version": 1, "locale": args.locale, "source_revision": args.source_revision, "strings": out}
    cat_path.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if retired:
        (cat_path.parent / "retired.json").write_text(json.dumps(retired, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    # 其他语言参考，供翻译时对照（不进 catalog，避免违反数据合同字段）
    refs = {sid: {"asset": e["asset"], **{k: v for k, v in e["refs"].items()}} for sid, e in entries.items()}
    ref_path = ROOT / "work" / "reference_languages.json"
    ref_path.parent.mkdir(parents=True, exist_ok=True)
    ref_path.write_text(json.dumps(refs, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"条目 {len(out)}，冲突 {len(conflicts)}，退役 {len(retired)}")


if __name__ == "__main__":
    main()
