# 构建与打包指南

本地构建需要 Windows 10/11、Python 3.11+，以及受支持的 Steam 原版游戏（目标构建号与文件指纹见 [manifest/inputs.json](manifest/inputs.json)）。以下所有命令均在仓库根目录的 PowerShell 中执行。

## 环境与字体准备

1. 创建虚拟环境并安装 Python 依赖：

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python -m pip install -r requirements.txt
   ```

2. 下载以下四款 **SIL Open Font License 1.1** 开源字体，统一放入 `build/dependencies/` 目录：

   | 用途 | 文件名 | 上游获取地址 | 说明 |
   | --- | --- | --- | --- |
   | 游戏内主字体 | `ZCOOLQingKeHuangYou-Regular.ttf` | [google/fonts（站酷庆科黄油体）](https://github.com/google/fonts/tree/main/ofl/zcoolqingkehuangyou) | 注入游戏 TMP 动态后备字库 |
   | 缺字补齐与贴图重绘 | `SourceHanSansSC-Regular.otf` | [adobe-fonts/source-han-sans](https://github.com/adobe-fonts/source-han-sans/releases) | 补齐黄油体缺失的 `·`、`ç`、`ê`、`ñ` 等字形，并用于重绘 Logo 与招牌 |
   | 贴图重绘（手写风） | `ZCOOLKuaiLe-Regular.ttf` | [google/fonts（站酷快乐体）](https://github.com/google/fonts/tree/main/ofl/zcoolkuaile) | 仅在构建期生成重绘贴图 |
   | 贴图重绘（衬线刊头） | `NotoSerifSC-VF.ttf` | [notofonts/noto-cjk](https://github.com/notofonts/noto-cjk/releases) | 思源宋体可变字重版，仅在构建期生成杂志刊头贴图 |

3. 若需打包发布版安装程序或压缩包，还需从上述字体仓库提取对应的 `OFL.txt` 或 `LICENSE.txt`，按以下文件名放入 `build/dependencies/licenses/`：
   - `ZCOOLQingKeHuangYou-OFL.txt`
   - `SourceHanSans-LICENSE.txt`
   - `ZCOOLKuaiLe-OFL.txt`
   - `NotoSerifSC-OFL.txt`

## 合并与检查译文

修改 `locales/zh-CN/translations/*.json` 后，合并至总目录并执行离线校验：

```powershell
.\.venv\Scripts\python tools\apply_translations.py
.\.venv\Scripts\python tools\check_translations.py --baseline "<汉化基准目录>"
```

- `check_translations.py` 会逐条比对富文本标签、按键占位标记、格式控制符与换行符是否与英文原文严格一致，并对非剧情、非对白文本执行汉化基准的句末标点检查。
- 脚本会先将富文本标签剥离为实际可见文本后再送检，从而妥善处理通用 `validate_catalog.py` 对带标签条目报出的 `zh_style_review`。汉化基准目录也可通过环境变量 `L10N_BASELINE` 指定。

## 构建与回读校验

```powershell
.\.venv\Scripts\python tools\apply_translations.py
.\.venv\Scripts\python tools\build.py --game "C:\Program Files (x86)\Steam\steamapps\common\POSTAL Brain Damaged" --font build\dependencies\ZCOOLQingKeHuangYou-Regular.ttf --fill-font build\dependencies\SourceHanSansSC-Regular.otf
.\.venv\Scripts\python tools\verify_build.py --game "C:\Program Files (x86)\Steam\steamapps\common\POSTAL Brain Damaged"
```

- `tools/build.py` 首先校验原版输入文件的 SHA-256，不匹配时立即中止；随后调用 `tools/redraw_images.py` 基于本机原图在 `build/images/` 中生成重绘贴图（传入 `--no-images` 可跳过贴图，仅构建文本与字库）。
- 完整产物输出至 `build/patch/`（约 1.7 GB，主要体积来自重新 LZ4 压缩的 Addressables 内容包），全程只读访问游戏目录。
- `tools/verify_build.py` 会重新解析 `build/patch/` 中的所有产物，逐项核对译文写入结果、未翻译残留、字库参数、重绘贴图像素以及 `catalog.json` 的 CRC 改动。

## 生成差分安装程序

正式发布采用轻量级差分安装程序：先对比原版文件与 `build/patch/` 生成对象级差分包，再将其与界面资源一并编译为单文件 EXE：

```powershell
.\.venv\Scripts\python tools\make_delta.py --orig "C:\Program Files (x86)\Steam\steamapps\common\POSTAL Brain Damaged" --version 1.1.0
.\.venv\Scripts\python tools\build_installer.py --version 1.1.0
```

- `--orig` 必须指向干净的原版游戏目录；若本机游戏目录已通过 `install.py` 安装过补丁，可将其指向备份目录 `<游戏目录>\zh-CN-backup`。
- `build_installer.py` 直接调用 Windows 系统自带的 .NET Framework 4 编译器（`%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe`），无需安装 Visual Studio 或第三方 NuGet 包。最终产物位于 `dist/POSTAL-Brain-Damaged-zh-CN-v<版本>-Setup.exe`（约 12 MB）。

发布前可在不触碰真实游戏目录的前提下执行命令行空跑验收：

```powershell
dist\POSTAL-Brain-Damaged-zh-CN-v1.1.0-Setup.exe --apply "<原版文件目录>" "<空输出目录>"
dist\POSTAL-Brain-Damaged-zh-CN-v1.1.0-Setup.exe --check "<游戏目录>"
```

- `--apply` 会将差分数据完整还原至指定的空输出目录，并对每个生成文件校验 SHA-256；
- `--check` 仅执行只读状态检测，在终端输出 `Original`、`Installed`、`Mismatch` 或 `Missing`。

此外，`tools\package.py --version <版本>` 仍可将 `build/patch/` 打包为整文件覆盖版 ZIP（约 1.4 GB），仅在特殊离线分发场景下按需使用。

## 本地开发安装与卸载

开发调试阶段可通过 `tools/install.py` 直接将 `build/patch/` 部署至本机游戏目录（运行前请先退出游戏）：

```powershell
# 备份原件并安装
.\.venv\Scripts\python tools\install.py install --game "C:\Program Files (x86)\Steam\steamapps\common\POSTAL Brain Damaged"

# 校验并还原原版备份
.\.venv\Scripts\python tools\install.py uninstall --game "C:\Program Files (x86)\Steam\steamapps\common\POSTAL Brain Damaged"
```

- 安装前会自动核对原版文件哈希，将待替换文件备份至游戏目录下的 `zh-CN-backup/`，逐个写入并回读校验；若检测到当前已是最新汉化状态则幂等跳过。
- 卸载时仅在目标文件仍为本补丁写入的哈希版本时执行还原，避免误删外部改动；若本地备份目录遗失，也可直接通过 Steam 的“验证游戏文件完整性”恢复原版。
- 游戏官方更新导致原版文件哈希变更后，构建与安装脚本均会主动拒绝执行，需先使用 `tools/extract.py` 合并新版本原文并更新 `manifest/inputs.json`。
