"""把 build/patch/ 的输出打成发布用的覆盖包。

    python tools/package.py --version 1.0.0

输出 dist/POSTAL-Brain-Damaged-zh-CN-v<版本>.zip，里面是：
  POSTAL Brain Damaged_Data/   直接覆盖到游戏目录
  README.txt                   安装和卸载说明
  licenses/                    字体许可
"""
from __future__ import annotations

import argparse
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATCH = ROOT / "build" / "patch"
LICENSES = ROOT / "build" / "dependencies" / "licenses"
LICENSE_FILES = [
    "ZCOOLQingKeHuangYou-OFL.txt",
    "SourceHanSans-LICENSE.txt",
    "ZCOOLKuaiLe-OFL.txt",
    "NotoSerifSC-OFL.txt",
]

README = """《POSTAL: Brain Damaged》简体中文汉化补丁 v{version}
===============================================

适用版本：{build}。其他版本请不要安装，文件不匹配时游戏可能无法正常运行。

安装
----
1. 退出游戏。在 Steam 库里右键 POSTAL: Brain Damaged → 管理 → 浏览本地文件，打开游戏目录。
2. 建议先备份游戏目录里的 "POSTAL Brain Damaged_Data" 文件夹（至少备份下面列出的文件）。
3. 把压缩包里的 "POSTAL Brain Damaged_Data" 文件夹复制到游戏目录，提示重复时选“替换”。
4. 启动游戏，在设置里把语言选成 English（显示为“简体中文”）。

补丁会替换这些文件：
{files}

卸载
----
在 Steam 库里右键游戏 → 属性 → 已安装文件 → 验证游戏文件的完整性，被替换的文件会还原成原版。
也可以用安装前的备份覆盖回去。

游戏更新后
----------
游戏更新会覆盖或改动上面的文件，补丁可能失效或与新版本不匹配。请等待补丁更新，期间先按上面的方法还原原版。

汉化内容
--------
- 界面、对话、道具说明、关卡编辑器等全部文本
- 中文字体：站酷庆科黄油体，缺字由思源黑体补齐
- 标题 Logo 和场景里带英文的广告牌、招牌、海报、横幅按原图重绘成中文

字体许可见 licenses 文件夹。游戏文本和图片归原权利人所有，本补丁仅供已购买正版游戏的玩家使用。

项目主页：https://github.com/jyh9521/POSTAL-Brain-Damaged-CN
问题反馈请附上补丁版本、出问题的关卡或菜单、操作步骤和截图。

伯翎飞云
https://blog.blfy.cc/
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True)
    ap.add_argument("--out", default=str(ROOT / "dist"))
    a = ap.parse_args()

    files = sorted(p for p in PATCH.rglob("*") if p.is_file())
    if not files:
        raise SystemExit("build/patch 是空的，先运行 build.py")
    for name in LICENSE_FILES:
        if not (LICENSES / name).exists():
            raise SystemExit(f"缺少许可文件 build/dependencies/licenses/{name}")
    build = json.loads((ROOT / "manifest" / "inputs.json").read_text(encoding="utf-8"))["build"]

    rel = [p.relative_to(PATCH).as_posix() for p in files]
    readme = README.format(version=a.version, build=build, files="\n".join(f"  {r}" for r in rel))
    out = Path(a.out) / f"POSTAL-Brain-Damaged-zh-CN-v{a.version}.zip"
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.writestr("README.txt", readme.replace("\n", "\r\n").encode("utf-8-sig"))
        for name in LICENSE_FILES:
            z.write(LICENSES / name, f"licenses/{name}")
        for p, r in zip(files, rel):
            # 内容包已经是 LZ4 压缩，直接存入
            method = zipfile.ZIP_STORED if p.suffix == ".bundle" else zipfile.ZIP_DEFLATED
            z.write(p, r, compress_type=method)
            print("打包", r)
    print(f"完成: {out} ({out.stat().st_size / 2**20:.0f} MiB)")


if __name__ == "__main__":
    main()
