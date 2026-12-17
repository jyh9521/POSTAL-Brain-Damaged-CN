"""检查译文：控制标记是否原样保留，以及非剧情、非对白文本的句末句号规则。

    python tools/check_translations.py [--locale zh-CN] [--baseline <汉化基准目录>]

句号规则使用汉化基准里的 locale_policies（通过 --baseline 或环境变量
L10N_BASELINE 指定基准目录）。游戏标记先换成可见文本再检查：
<input>X</input> 视为一个按键名，<color> 标签去掉，<br> 视为换行，{0} 视为数字。
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

TOKEN_RE = re.compile(r"<input>[^<]*</input>|</?[A-Za-z][^>]*>|\{\d+\}|\[[A-Z_]+\]")


def tokens(s: str) -> collections.Counter:
    return collections.Counter(TOKEN_RE.findall(s))


def visible(s: str) -> str:
    s = re.sub(r"<input>[^<]*</input>", "键", s)
    s = re.sub(r"<br>", "\n", s)
    s = re.sub(r"</?color[^>]*>", "", s)
    s = re.sub(r"\{\d+\}", "0", s)
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--locale", default="zh-CN")
    ap.add_argument("--baseline", default=os.environ.get("L10N_BASELINE"))
    a = ap.parse_args()
    doc = json.loads((ROOT / "locales" / a.locale / "catalog.json").read_text(encoding="utf-8"))

    analyze = None
    if a.baseline:
        sys.path.insert(0, str(Path(a.baseline) / "tools"))
        from locale_policies.zh_sentence_endings import analyze  # type: ignore

    errors, style, review = [], [], []
    for e in doc["strings"]:
        t = e["target"]
        if t is None:
            continue
        if tokens(t) != tokens(e["source"]):
            errors.append(f"{e['id']}: 标记不一致 {dict(tokens(e['source']))} → {dict(tokens(t))}")
        if t.count("\n") != e["source"].count("\n"):
            errors.append(f"{e['id']}: 换行数不一致")
        if e["text_role"] == "unknown":
            errors.append(f"{e['id']}: text_role 未定")
        # keep_source 条目保留的是英文原文，不按中文标点规则检查
        if analyze and e["text_role"] == "other" and e["disposition"] != "keep_source" and a.locale.lower().startswith("zh"):
            for kind, idx, reason in analyze(visible(t)):
                (style if kind == "violation" else review).append(f"{e['id']}: {reason}: {t}")

    total = len(doc["strings"])
    done = sum(1 for e in doc["strings"] if e["disposition"] != "untranslated")
    print(f"已处理 {done}/{total}")
    if not analyze:
        print("未指定汉化基准，跳过句号规则检查")
    for title, items in (("标记错误", errors), ("句号规则", style), ("需人工确认", review)):
        if items:
            print(f"{title} {len(items)} 条:")
            for i in items:
                print("  " + i)
    sys.exit(1 if errors or style else 0)


if __name__ == "__main__":
    main()
