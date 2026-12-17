"""生成差分安装程序 dist/POSTAL-Brain-Damaged-zh-CN-v<版本>-Setup.exe。

    python tools/build_installer.py --version 1.1.0

前提：已经跑过 build.py（有 build/patch/ 和 build/images/UI_PBDLogo.png）和
make_delta.py（有 build/delta/patch.bin）。

用 Windows 自带的 .NET Framework 4 编译器 csc.exe 编译 installer/ 下的源码，
补丁数据和 Logo 作为资源嵌进 exe，运行时只需要系统自带的 .NET Framework 4.x。
"""
from __future__ import annotations

import argparse
import os
import struct
import subprocess
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "installer"
WORK = ROOT / "build" / "installer"
FW = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Microsoft.NET" / "Framework64" / "v4.0.30319"
REFS = ["WPF/PresentationFramework.dll", "WPF/PresentationCore.dll", "WPF/WindowsBase.dll",
        "System.Xaml.dll", "System.Windows.Forms.dll", "System.dll", "System.Core.dll"]

MANIFEST = """<?xml version="1.0" encoding="utf-8"?>
<assembly manifestVersion="1.0" xmlns="urn:schemas-microsoft-com:asm.v1">
  <assemblyIdentity version="1.0.0.0" name="PbdZhInstaller"/>
  <trustInfo xmlns="urn:schemas-microsoft-com:asm.v2">
    <security><requestedPrivileges xmlns="urn:schemas-microsoft-com:asm.v3">
      <requestedExecutionLevel level="asInvoker" uiAccess="false"/>
    </requestedPrivileges></security>
  </trustInfo>
  <compatibility xmlns="urn:schemas-microsoft-com:compatibility.v1">
    <application><supportedOS Id="{8e0f7a12-bfb3-4fe8-b9a5-48fd50a15a9a}"/></application>
  </compatibility>
  <application xmlns="urn:schemas-microsoft-com:asm.v3">
    <windowsSettings>
      <dpiAware xmlns="http://schemas.microsoft.com/SMI/2005/WindowsSettings">true/pm</dpiAware>
      <dpiAwareness xmlns="http://schemas.microsoft.com/SMI/2016/WindowsSettings">PerMonitorV2</dpiAwareness>
    </windowsSettings>
  </application>
</assembly>
"""

ASSEMBLY_INFO = """using System.Reflection;
[assembly: AssemblyTitle("POSTAL: Brain Damaged 简体中文汉化补丁安装程序")]
[assembly: AssemblyProduct("POSTAL: Brain Damaged 简体中文汉化补丁")]
[assembly: AssemblyCompany("伯翎飞云")]
[assembly: AssemblyCopyright("伯翎飞云 https://blog.blfy.cc/")]
[assembly: AssemblyVersion("{v}.0")]
[assembly: AssemblyFileVersion("{v}.0")]
"""


def make_assets():
    WORK.mkdir(parents=True, exist_ok=True)
    logo = Image.open(ROOT / "build" / "images" / "UI_PBDLogo.png").convert("RGBA")
    logo.crop((60, 200, 1260, 1080)).resize((720, 528), Image.LANCZOS).save(WORK / "logo.png")
    # 图标用“夺”字
    glyph = logo.crop((205, 335, 395, 525))
    glyph.resize((256, 256), Image.LANCZOS).save(WORK / "icon.png")
    sizes = [256, 64, 48, 32, 24, 16]
    imgs = [glyph.resize((s, s), Image.LANCZOS) for s in sizes]
    imgs[0].save(WORK / "app.ico", sizes=[(s, s) for s in sizes], append_images=imgs[1:])
    (WORK / "app.manifest").write_text(MANIFEST, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True)
    a = ap.parse_args()
    patch = ROOT / "build" / "delta" / "patch.bin"
    with open(patch, "rb") as f:
        head = f.read(12)
        man = f.read(struct.unpack("<i", head[8:])[0]).decode("utf-8")
    if f"version={a.version}\n" not in man:
        raise SystemExit("patch.bin 的版本和 --version 不一致，先用同一版本号重新运行 make_delta.py")
    make_assets()
    (WORK / "AssemblyInfo.cs").write_text(ASSEMBLY_INFO.replace("{v}", a.version), encoding="utf-8-sig")
    out = ROOT / "dist" / f"POSTAL-Brain-Damaged-zh-CN-v{a.version}-Setup.exe"
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [str(FW / "csc.exe"), "/nologo", "/target:winexe", "/optimize+", "/platform:anycpu", "/codepage:65001",
           f"/out:{out}", f"/win32icon:{WORK / 'app.ico'}", f"/win32manifest:{WORK / 'app.manifest'}",
           f"/resource:{patch},patch.bin", f"/resource:{WORK / 'logo.png'},logo.png", f"/resource:{WORK / 'icon.png'},icon.png"]
    lic = ROOT / "build" / "dependencies" / "licenses"
    for name in ["ZCOOLQingKeHuangYou-OFL.txt", "SourceHanSans-LICENSE.txt", "ZCOOLKuaiLe-OFL.txt", "NotoSerifSC-OFL.txt"]:
        if not (lic / name).exists():
            raise SystemExit(f"缺少许可文件 build/dependencies/licenses/{name}")
        cmd.append(f"/resource:{lic / name},lic/{name}")
    cmd += [f"/reference:{FW / r}" for r in REFS]
    cmd += [str(p) for p in sorted(SRC.glob("*.cs"))] + [str(WORK / "AssemblyInfo.cs")]
    r = subprocess.run(cmd, capture_output=True)
    print((r.stdout + r.stderr).decode("mbcs", errors="replace"))
    if r.returncode:
        raise SystemExit("编译失败")
    print(f"完成: {out} ({out.stat().st_size / 2**20:.1f} MiB)")


if __name__ == "__main__":
    main()
