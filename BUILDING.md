# 构建与安装

需要 Windows、Python 3.11 或更高版本，以及 Steam 版游戏（版本见 [manifest/inputs.json](manifest/inputs.json)）。命令都在仓库根目录的 PowerShell 里运行。

## 准备

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
```

中文字体需要两个文件，都按 SIL OFL 1.1 授权，下载后放到 `build/dependencies/`：

- 主字体：站酷庆科黄油体 `ZCOOLQingKeHuangYou-Regular.ttf`，来自 [google/fonts](https://github.com/google/fonts/tree/main/ofl/zcoolqingkehuangyou)。
- 补字字体：思源黑体 SC Regular `SourceHanSansSC-Regular.otf`，来自 [adobe-fonts/source-han-sans](https://github.com/adobe-fonts/source-han-sans/releases)。黄油体缺 `·`、`ç`、`ê`、`ñ` 等字，构建时从这里复制字形补上。

重绘图片还要两个字体，同样放到 `build/dependencies/`，也都是 SIL OFL 1.1，只用来生成图片：

- 站酷快乐体 `ZCOOLKuaiLe-Regular.ttf`，来自 [google/fonts](https://github.com/google/fonts/tree/main/ofl/zcoolkuaile)。
- 思源宋体可变字重版 `NotoSerifSC-VF.ttf`，来自 [notofonts/noto-cjk](https://github.com/notofonts/noto-cjk/releases)。

## 检查译文

```powershell
.\.venv\Scripts\python tools\apply_translations.py
.\.venv\Scripts\python tools\check_translations.py --baseline <汉化基准目录>
```

`check_translations.py` 检查富文本标签、按键标记、占位符和换行是否与原文一致，并对非剧情、非对白文本跑基准里的句末句号规则。标签会先换成可见文本再检查，所以基准自带的 `validate_catalog.py` 对带标签条目报出的 `zh_style_review` 由这个脚本处理。基准目录也可以用环境变量 `L10N_BASELINE` 指定。

## 构建

```powershell
.\.venv\Scripts\python tools\apply_translations.py
.\.venv\Scripts\python tools\build.py --game "C:\Program Files (x86)\Steam\steamapps\common\POSTAL Brain Damaged" --font build\dependencies\ZCOOLQingKeHuangYou-Regular.ttf --fill-font build\dependencies\SourceHanSansSC-Regular.otf
.\.venv\Scripts\python tools\verify_build.py --game "C:\Program Files (x86)\Steam\steamapps\common\POSTAL Brain Damaged"
```

`build.py` 先校验原版文件哈希，不一致就停止。然后用 `tools/redraw_images.py` 从原图生成重绘贴图到 `build/images/`，加 `--no-images` 可以只汉化文本和字体。输出在 `build/patch/`，约 1.7 GB，大部分是重新压缩的内容包。`verify_build.py` 读回输出，逐条核对译文、未翻译条目、字体、贴图和 catalog 改动。

## 打发布包

发布用的是差分安装程序，先用原版文件和 `build/patch/` 生成差分数据，再编译安装程序：

```powershell
.\.venv\Scripts\python tools\make_delta.py --orig "C:\Program Files (x86)\Steam\steamapps\common\POSTAL Brain Damaged" --version 1.1.0
.\.venv\Scripts\python tools\build_installer.py --version 1.1.0
```

`--orig` 要指向原版文件；本机装过补丁的话，指向 `install.py` 留下的 `zh-CN-backup/`。输出是 `dist/POSTAL-Brain-Damaged-zh-CN-v<版本>-Setup.exe`，约 12 MB。编译用 Windows 自带的 .NET Framework 4 编译器（`%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe`），不需要装 Visual Studio。字体许可要先放到 `build/dependencies/licenses/`：`ZCOOLQingKeHuangYou-OFL.txt`、`SourceHanSans-LICENSE.txt`、`ZCOOLKuaiLe-OFL.txt`、`NotoSerifSC-OFL.txt`，取自各字体仓库里的 OFL.txt 或 LICENSE.txt，编译时嵌进安装程序。

发布前不动游戏目录先试一遍：

```powershell
dist\POSTAL-Brain-Damaged-zh-CN-v1.1.0-Setup.exe --apply "<原版文件目录>" "<空的输出目录>"
```

它把差分应用到输出目录，每个文件生成后都核对 SHA-256。`--check "<游戏目录>"` 只报告检测结果（Original、Installed、Mismatch、Missing）。

`tools\package.py` 仍可把 `build/patch/` 打成整文件覆盖的压缩包（约 1.4 GB），只在需要时使用。

## 安装与卸载

先关闭游戏。

```powershell
.\.venv\Scripts\python tools\install.py install --game "C:\Program Files (x86)\Steam\steamapps\common\POSTAL Brain Damaged"
```

安装前核对游戏文件，把要替换的原版文件备份到游戏目录下的 `zh-CN-backup/`，逐个写入并校验。重复运行时如果已经装好会直接跳过。

```powershell
.\.venv\Scripts\python tools\install.py uninstall --game "C:\Program Files (x86)\Steam\steamapps\common\POSTAL Brain Damaged"
```

卸载只在文件仍是本补丁写入的版本时还原。备份丢失时也可以用 Steam 的“验证游戏文件完整性”恢复原版。

游戏更新后原版哈希会变，构建和安装都会拒绝运行，需要先重新提取和更新清单。
