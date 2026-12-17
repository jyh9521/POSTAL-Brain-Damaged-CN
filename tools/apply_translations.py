"""把 locales/<locale>/translations/*.json 里的译文合并进 catalog.json。

译文文件格式: {"<条目 ID>": "<译文>", ...}。按文件名顺序合并，后面的覆盖前面的。
只有译文真正变化的条目才会被重置为 draft，审校状态保持诚实。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--locale", default="zh-CN")
    a = ap.parse_args()
    loc = ROOT / "locales" / a.locale
    cat_path = loc / "catalog.json"
    doc = json.loads(cat_path.read_text(encoding="utf-8"))
    by_id = {e["id"]: e for e in doc["strings"]}

    merged: dict[str, str] = {}
    for f in sorted((loc / "translations").glob("*.json")):
        part = json.loads(f.read_text(encoding="utf-8"))
        for k, v in part.items():
            if k not in by_id:
                sys.exit(f"{f.name}: 未知条目 {k}")
            merged[k] = v

    rules = json.loads((loc / "roles.json").read_text(encoding="utf-8"))["rules"]

    def role_of(sid: str) -> str:
        for r in rules:
            if ("exact" in r and sid == r["exact"]) or ("prefix" in r and sid.startswith(r["prefix"])) or (
                "suffix" in r and sid.split("@")[0].endswith(r["suffix"])
            ):
                return r["role"]
        return "other"

    changed = 0
    for e in doc["strings"]:
        role = role_of(e["id"])
        if e["text_role"] != role:
            e["text_role"] = role
            if e["review"] in ("reviewed", "in_game_verified"):
                e["review"] = "needs_review"
    for k, v in merged.items():
        e = by_id[k]
        if e["target"] == v:
            continue
        e["target"] = v
        if v == e["source"]:
            e["disposition"] = "keep_source"
            e["reason"] = e["reason"] or (
                "TMP 组件上的占位或开发用文字，运行时会被覆盖或玩家看不到，保留原文"
                if k.startswith("TMP:") else "专有名词或无需翻译的符号，保留原文")
        elif v == "":
            e["disposition"] = "intentional_empty"
            e["reason"] = e["reason"] or "原文无可显示内容"
        else:
            e["disposition"] = "translated"
        e["review"] = "draft"
        changed += 1
    cat_path.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    total = len(doc["strings"])
    done = sum(1 for e in doc["strings"] if e["disposition"] != "untranslated")
    print(f"更新 {changed} 条；已处理 {done}/{total}")


if __name__ == "__main__":
    main()
