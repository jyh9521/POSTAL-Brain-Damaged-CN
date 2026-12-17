"""盘点预制体和场景里直接写在 TextMeshPro 组件上的文本（未走 LocalizedString 的部分）。

    python tools/scan_static_text.py --game "<游戏目录>" > work/static_text.tsv

输出: 文件 \t path_id \t 是否挂了 LocalizedText \t 文本
组件的类型树取自内容包；独立文件里的同类组件用它来解析。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pbd_assets as pa  # noqa: E402

TMP_CLASSES = {("TMPro", "TextMeshProUGUI"), ("TMPro", "TextMeshPro")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", required=True)
    a = ap.parse_args()
    data = pa.game_data_dir(a.game)
    bpath = pa.bundle_paths(data)[0]
    benv = pa.load(bpath)
    scripts = pa.script_map(benv)
    nodes = {}
    for obj in benv.objects:
        if obj.type.name != "MonoBehaviour" or not obj.serialized_type or not obj.serialized_type.node:
            continue
        try:
            tt = obj.read_typetree()
        except Exception:
            continue
        cls = scripts.get(tt.get("m_Script", {}).get("m_PathID"))
        if cls in TMP_CLASSES and cls not in nodes:
            nodes[cls] = obj.serialized_type.node
        if cls == ("Hyperstrange.PBD", "LocalizedText") and "loc" not in nodes:
            nodes["loc"] = obj.serialized_type.node

    files = [bpath] + [data / f for f in ["resources.assets", "globalgamemanagers.assets"] + [f"sharedassets{i}.assets" for i in range(28)] + [f"level{i}" for i in range(28)]]
    out = sys.stdout
    for p in files:
        if not p.exists():
            continue
        env = benv if p == bpath else pa.load(p)
        sm = pa.script_map(env)
        # 外部引用的脚本：通过 m_Script 的 FileID 找不到时用类型名匹配
        for obj in env.objects:
            if obj.type.name != "MonoBehaviour":
                continue
            text = None
            for cls, node in nodes.items():
                if cls == "loc":
                    continue
                try:
                    tt = obj.read_typetree(nodes=node) if p != bpath else obj.read_typetree()
                except Exception:
                    continue
                if "m_text" in tt and isinstance(tt["m_text"], str):
                    text = tt["m_text"]
                    break
            if text and text.strip():
                go = tt.get("m_GameObject", {})
                out.write(f"{p.name}\t{obj.path_id}\t{go.get('m_PathID')}\t{text!r}\n")
        if p != bpath:
            del env


if __name__ == "__main__":
    main()
