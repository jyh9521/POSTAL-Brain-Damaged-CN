"""安装或卸载汉化补丁。

    python tools/install.py install   --game "<游戏目录>" [--patch build/patch]
    python tools/install.py uninstall --game "<游戏目录>"
    python tools/install.py status    --game "<游戏目录>"

安装前会核对游戏文件是否为支持的原版，再把要替换的原版文件备份到
游戏目录下的 zh-CN-backup/，逐个写入并读回校验。中途失败时按日志恢复。
卸载只在已安装文件仍是本补丁写入的版本时才还原，避免覆盖其他改动。
运行前请先关闭游戏。
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pbd_assets as pa  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BACKUP_DIR = "zh-CN-backup"
STATE = "install-state.json"


def safe_rel(rel: str) -> Path:
    p = Path(rel)
    if p.is_absolute() or ".." in p.parts or p.drive:
        raise SystemExit(f"非法路径: {rel}")
    return p


def inside(root: Path, p: Path) -> Path:
    r = p.resolve()
    if os.path.commonpath([str(root.resolve()), str(r)]) != str(root.resolve()):
        raise SystemExit(f"路径越界: {p}")
    return r


def file_state(path: Path, original: dict, patched: dict) -> str:
    if not path.exists():
        return "missing"
    size = path.stat().st_size
    if size == original["size"] and pa.sha256_file(path) == original["sha256"]:
        return "original"
    if size == patched["size"] and pa.sha256_file(path) == patched["sha256"]:
        return "patched"
    return "unknown"


def plan(game: Path, patch: Path):
    inputs = {f["path"]: f for f in json.loads((ROOT / "manifest/inputs.json").read_text(encoding="utf-8"))["files"]}
    outputs = {f["path"]: f for f in json.loads((ROOT / "build/patch-manifest.json").read_text(encoding="utf-8"))["files"]}
    if set(outputs) - set(inputs):
        raise SystemExit("补丁里有不在原版清单中的文件，拒绝安装")
    items = []
    for rel, out in outputs.items():
        safe_rel(rel)
        tgt = inside(game, game / rel)
        src = patch / rel
        if not src.exists() or src.stat().st_size != out["size"]:
            raise SystemExit(f"补丁文件缺失或不完整: {rel}，请先运行 tools/build.py")
        items.append((rel, tgt, src, inputs[rel], out))
    return items


def cmd_status(game: Path, patch: Path):
    for rel, tgt, _src, inp, out in plan(game, patch):
        print(f"{file_state(tgt, inp, out):9s} {rel}")


def cmd_install(game: Path, patch: Path):
    items = plan(game, patch)
    states = {rel: file_state(tgt, inp, out) for rel, tgt, _s, inp, out in items}
    bad = {r: s for r, s in states.items() if s not in ("original", "patched")}
    if bad:
        raise SystemExit("以下文件既不是支持的原版也不是本补丁，未做任何改动:\n  " + "\n  ".join(f"{s}: {r}" for r, s in bad.items()))
    if all(s == "patched" for s in states.values()):
        print("补丁已安装且校验一致，无需操作")
        return
    bdir = inside(game, game / BACKUP_DIR)
    bdir.mkdir(exist_ok=True)
    need = sum(out["size"] for rel, _t, _s, inp, out in items if states[rel] == "original")
    need += sum(inp["size"] for rel, _t, _s, inp, out in items if states[rel] == "original" and not (bdir / rel).exists())
    free = shutil.disk_usage(game).free
    if free < need * 1.1:
        raise SystemExit(f"磁盘空间不足: 需要约 {need >> 20} MB，可用 {free >> 20} MB")

    # 1. 备份并校验
    for rel, tgt, _src, inp, _out in items:
        if states[rel] != "original":
            continue
        b = bdir / rel
        if b.exists() and pa.sha256_file(b) == inp["sha256"]:
            continue
        b.parent.mkdir(parents=True, exist_ok=True)
        tmp = b.with_name(b.name + ".tmp")
        shutil.copyfile(tgt, tmp)
        if pa.sha256_file(tmp) != inp["sha256"]:
            tmp.unlink()
            raise SystemExit(f"备份校验失败: {rel}")
        os.replace(tmp, b)
        print("已备份", rel)

    # 2. 写入，每步记日志
    journal = bdir / STATE
    done = []
    try:
        for rel, tgt, src, _inp, out in items:
            if states[rel] == "patched":
                continue
            tmp = tgt.with_name(tgt.name + ".zhcn-tmp")
            shutil.copyfile(src, tmp)
            if pa.sha256_file(tmp) != out["sha256"]:
                tmp.unlink()
                raise RuntimeError(f"写入校验失败: {rel}")
            os.replace(tmp, tgt)
            done.append(rel)
            journal.write_text(json.dumps({"state": "installing", "done": done}, ensure_ascii=False), encoding="utf-8")
            print("已写入", rel)
    except BaseException as e:
        print(f"安装失败（{e}），正在还原已写入的文件", file=sys.stderr)
        for rel in done:
            shutil.copyfile(bdir / rel, game / rel)
        journal.write_text(json.dumps({"state": "rolled_back", "error": str(e)}, ensure_ascii=False), encoding="utf-8")
        raise SystemExit(1)
    journal.write_text(json.dumps({"state": "installed", "files": [i[0] for i in items]}, ensure_ascii=False), encoding="utf-8")
    print("安装完成。备份在", bdir)


def cmd_uninstall(game: Path):
    inputs = json.loads((ROOT / "manifest/inputs.json").read_text(encoding="utf-8"))["files"]
    outputs = {f["path"]: f for f in json.loads((ROOT / "build/patch-manifest.json").read_text(encoding="utf-8"))["files"]}
    bdir = inside(game, game / BACKUP_DIR)
    todo = []
    for inp in inputs:
        rel = inp["path"]
        if rel not in outputs:
            continue
        tgt = inside(game, game / safe_rel(rel))
        st = file_state(tgt, inp, outputs[rel])
        if st == "original":
            continue
        if st != "patched":
            raise SystemExit(f"{rel} 已被其他程序改动（或补丁版本不同），未做任何还原")
        b = bdir / rel
        if not b.exists() or pa.sha256_file(b) != inp["sha256"]:
            raise SystemExit(f"备份缺失或损坏: {rel}。可以用 Steam 的“验证游戏文件完整性”恢复")
        todo.append((rel, tgt, b))
    for rel, tgt, b in todo:
        shutil.copyfile(b, tgt)
        print("已还原", rel)
    (bdir / STATE).write_text(json.dumps({"state": "uninstalled"}), encoding="utf-8")
    print("卸载完成" if todo else "游戏文件已是原版，无需操作")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["install", "uninstall", "status"])
    ap.add_argument("--game", required=True)
    ap.add_argument("--patch", default=str(ROOT / "build" / "patch"))
    a = ap.parse_args()
    game = Path(a.game)
    pa.game_data_dir(game)
    if a.cmd == "install":
        cmd_install(game, Path(a.patch))
    elif a.cmd == "uninstall":
        cmd_uninstall(game)
    else:
        cmd_status(game, Path(a.patch))


if __name__ == "__main__":
    main()
