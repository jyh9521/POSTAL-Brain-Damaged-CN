# 构建与安装

需要 Windows、Python 3.11 或更高版本，以及 Steam 版游戏（版本见 [manifest/inputs.json](manifest/inputs.json)）。命令都在仓库根目录的 PowerShell 里运行。

## 准备

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
```

中文字体用思源黑体 SC Regular（`SourceHanSansSC-Regular.otf`，SIL OFL 1.1），从 [adobe-fonts/source-han-sans](https://github.com/adobe-fonts/source-han-sans/releases) 下载后放到 `build/dependencies/`。

## 构建

```powershell
.\.venv\Scripts\python tools\apply_translations.py
.\.venv\Scripts\python tools\build.py --game "C:\Program Files (x86)\Steam\steamapps\common\POSTAL Brain Damaged" --font build\dependencies\SourceHanSansSC-Regular.otf
.\.venv\Scripts\python tools\verify_build.py --game "C:\Program Files (x86)\Steam\steamapps\common\POSTAL Brain Damaged"
```

`build.py` 先校验原版文件哈希，不一致就停止。输出在 `build/patch/`，约 1.7 GB，大部分是重新压缩的内容包。`verify_build.py` 读回输出，逐条核对译文、未翻译条目、字体和 catalog 改动。

## 安装与卸载

先关闭游戏。

```powershell
.\.venv\Scripts\python tools\install.py install --game "C:\Program Files (x86)\Steam\steamapps\common\POSTAL Brain Damaged"
```

安装前核对游戏文件，把要替换的四个原版文件备份到游戏目录下的 `zh-CN-backup/`，逐个写入并校验。重复运行时如果已经装好会直接跳过。

```powershell
.\.venv\Scripts\python tools\install.py uninstall --game "C:\Program Files (x86)\Steam\steamapps\common\POSTAL Brain Damaged"
```

卸载只在文件仍是本补丁写入的版本时还原。备份丢失时也可以用 Steam 的“验证游戏文件完整性”恢复原版。

游戏更新后原版哈希会变，构建和安装都会拒绝运行，需要先重新提取和更新清单。
