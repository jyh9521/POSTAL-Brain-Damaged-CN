"""盘点预制体和场景里直接写在 TextMeshPro 组件上的文本（未走 LocalizedString 的部分）。

    python tools/scan_static_text.py --game "<游戏目录>" > work/static_text.tsv

输出: 文件 \t 组件 path_id \t GameObject path_id \t 同物体上的本地化组件 \t 文本
独立文件没有类型树：先按 MonoBehaviour 开头固定布局取出 m_Script，
只对 TextMeshPro 组件用内容包里的类型树解析。
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pbd_assets as pa  # noqa: E402

TMP_CLASSES = {("TMPro", "TextMeshProUGUI"), ("TMPro", "TextMeshPro")}
LOC_CLASSES = {("Hyperstrange.PBD", "LocalizedText"), ("Ready.Unity.Localization", "TMP_Localized"),
               ("", "LocalizableText"), ("Hyperstrange.PBD", "LocalizedInput")}
SCRIPT_FILE = "globalgamemanagers.assets"


def script_ref(obj):
    """MonoBehaviour 开头: m_GameObject(12) m_Enabled(4, 含对齐) m_Script(12)。"""
    raw = obj.get_raw_data()
    go_fid, go_pid, _en, s_fid, s_pid = struct.unpack_from("<iqiiq", raw, 0)
    return go_pid, s_fid, s_pid


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", required=True)
    a = ap.parse_args()
    data = pa.game_data_dir(a.game)
    bpath = pa.bundle_paths(data)[0]
    benv = pa.load(bpath)

    bscripts = pa.script_map(benv)
    node = None
    for obj in benv.objects:
        if obj.type.name != "MonoBehaviour":
            continue
        try:
            tt = obj.read_typetree()
        except Exception:
            continue
        if bscripts.get(tt.get("m_Script", {}).get("m_PathID")) in TMP_CLASSES:
            node = obj.serialized_type.node
            break
    gscripts = pa.script_map(pa.load(data / SCRIPT_FILE))

    out = sys.stdout
    # 内容包：自带类型树
    loc_go, rows = set(), []
    for obj in benv.objects:
        if obj.type.name != "MonoBehaviour":
            continue
        try:
            tt = obj.read_typetree()
        except Exception:
            continue
        cls = bscripts.get(tt.get("m_Script", {}).get("m_PathID"))
        go = tt.get("m_GameObject", {}).get("m_PathID")
        if cls in LOC_CLASSES:
            loc_go.add(go)
        elif cls in TMP_CLASSES and tt.get("m_text", "").strip():
            rows.append((obj.path_id, go, tt["m_text"]))
    for pid, go, text in rows:
        out.write(f"{bpath.name}\t{pid}\t{go}\t{int(go in loc_go)}\t{text!r}\n")

    names = ["resources.assets"] + [f"sharedassets{i}.assets" for i in range(40)] + [f"level{i}" for i in range(40)]
    for name in names:
        p = data / name
        if not p.exists():
            continue
        env = pa.load(p)
        sf = list(env.files.values())[0]
        ext = [x.path.split("/")[-1] for x in sf.externals]
        loc_go, rows = set(), []
        for obj in env.objects:
            if obj.type.name != "MonoBehaviour":
                continue
            go, s_fid, s_pid = script_ref(obj)
            if s_fid == 0 or ext[s_fid - 1] != SCRIPT_FILE:
                continue
            cls = gscripts.get(s_pid)
            if cls in LOC_CLASSES:
                loc_go.add(go)
            elif cls in TMP_CLASSES:
                tt = obj.read_typetree(nodes=node)
                if tt.get("m_text", "").strip():
                    rows.append((obj.path_id, go, tt["m_text"]))
        for pid, go, text in rows:
            out.write(f"{name}\t{pid}\t{go}\t{int(go in loc_go)}\t{text!r}\n")
        out.flush()
        print(f"{name}: {len(rows)}", file=sys.stderr)
        del env, sf


if __name__ == "__main__":
    main()
