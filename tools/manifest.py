"""输入文件清单：记录并校验补丁构建读取的原版文件。

生成清单:
    python tools/manifest.py record --game "<游戏目录>"
校验:
    python tools/manifest.py verify --game "<游戏目录>"
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pbd_assets as pa  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DEFAULT = ROOT / "manifest" / "inputs.json"


def input_files(game: Path) -> list[tuple[str, str]]:
    data = pa.game_data_dir(game)
    rel = lambda p: p.relative_to(game).as_posix()  # noqa: E731
    files = [(rel(data / f), "LocalizedString 文本") for f in pa.SERIALIZED_FILES]
    files[0] = (files[0][0], "LocalizedString 文本、关卡编辑器 YAML 文本表、TMP 组件文字")
    files[1] = (files[1][0], "LocalizedString 文本、TMP 字体、TMP 组件文字")
    files += [(rel(data / f), "TMP 组件文字") for f in pa.STATIC_TEXT_FILES]
    for b in pa.bundle_paths(data):
        files.append((rel(b), "可寻址内容包：LocalizedString 文本、TMP 字体"))
    files.append((rel(data / "StreamingAssets/aa/catalog.json"), "可寻址目录：内容包 CRC"))
    return files


def record(game: Path, path: Path, build_id: str) -> None:
    items = []
    for rel, role in input_files(game):
        p = game / rel
        items.append({"path": rel, "size": p.stat().st_size, "sha256": pa.sha256_file(p), "role": role})
        print(rel, items[-1]["sha256"])
    doc = {
        "game": "POSTAL: Brain Damaged",
        "platform": "Windows x64 (Steam, app 1359980)",
        "build": build_id,
        "engine": "Unity 2021.3.14f1, IL2CPP",
        "files": items,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def verify_inputs(game: Path, path: Path) -> None:
    doc = json.loads(path.read_text(encoding="utf-8"))
    bad = []
    for it in doc["files"]:
        p = game / it["path"]
        if not p.exists():
            bad.append(f"缺少 {it['path']}")
        elif p.stat().st_size != it["size"] or pa.sha256_file(p) != it["sha256"]:
            bad.append(f"不匹配 {it['path']}")
    if bad:
        raise SystemExit("输入文件和支持的版本不一致（游戏已更新，或已经装过补丁）:\n  " + "\n  ".join(bad))
    print(f"输入文件校验通过: {doc['build']}")


def write_output_manifest(out_root: Path, path: Path) -> None:
    items = []
    for p in sorted(out_root.rglob("*")):
        if p.is_file():
            items.append({"path": p.relative_to(out_root).as_posix(), "size": p.stat().st_size, "sha256": pa.sha256_file(p)})
    path.write_text(json.dumps({"files": items}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["record", "verify"])
    ap.add_argument("--game", required=True)
    ap.add_argument("--build-id", default="Steam build 21193832")
    ap.add_argument("--manifest", default=str(DEFAULT))
    a = ap.parse_args()
    if a.cmd == "record":
        record(Path(a.game), Path(a.manifest), a.build_id)
    else:
        verify_inputs(Path(a.game), Path(a.manifest))


if __name__ == "__main__":
    main()
