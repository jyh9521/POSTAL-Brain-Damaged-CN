# 《POSTAL: Brain Damaged》简体中文汉化

Steam 版《POSTAL: Brain Damaged》的简体中文汉化补丁。界面、对话、道具说明、关卡编辑器等全部文本中文化，中文字体选了风格接近原版粗犷字体的站酷庆科黄油体，标题 Logo 和场景里带英文的广告牌、招牌、海报也按原图重绘成了中文。

## 下载和安装

到 [Releases](https://github.com/jyh9521/POSTAL-Brain-Damaged-CN/releases) 下载最新的 `POSTAL-Brain-Damaged-zh-CN-v*-Setup.exe`（约 12 MB），双击运行：

1. 安装程序会自动在 Steam 库里找到游戏，核对游戏版本和文件。找不到时可以点“更改”手动选择游戏目录。
2. 显示“版本匹配”后，先退出游戏，再点“安装汉化”。安装程序只下发改动的部分，在本机把原版文件改成汉化版，全部校验通过才替换，中途失败不会改动游戏文件。
3. 启动游戏，在设置里把语言选成 English（显示为“简体中文”）。

运行需要 .NET Framework 4.x，Windows 10/11 自带，不用另装。游戏装在需要管理员权限的目录时，安装程序会提示以管理员身份重新运行。

**卸载：** 在安装程序里点“卸载”，或在 Steam 里对游戏“验证游戏文件的完整性”，被替换的文件会还原成原版。

**游戏更新后：** 安装程序会提示版本不符并拒绝安装。更新可能已经覆盖了汉化，请等补丁跟进。

## 支持的版本

只支持 Steam 版（app 1359980）build 21193832，各文件的哈希见 [manifest/inputs.json](manifest/inputs.json)。其他平台和版本没有测试。

## 汉化范围

| 内容 | 状态 |
|---|---|
| 本地化文本（界面、对话、道具、成就、关卡编辑器等，1326 条） | 已翻译 |
| 预制体和场景里写死在 TMP 组件上的文字（80 条） | 已翻译；运行时会被覆盖的占位文字保留原文 |
| 中文字体 | 站酷庆科黄油体，缺的少数字符用思源黑体补齐 |
| 标题 Logo | 重绘为“夺命邮差 / 脑损伤” |
| 场景贴图（广告牌、超市招牌、货架标签、标牌、海报、横幅，10 张） | 抹掉原文后按原风格重绘，清单见 [TECHNICAL](TECHNICAL.md#图片里的文字) |
| 代码里写死的字符串 | 未处理 |

已在游戏里试过主菜单、游戏流程、译文和重绘图片（2026-12-17）。译文还没有逐条校对，发现错译、漏译或显示问题欢迎反馈，请附上补丁版本、出问题的关卡或菜单、操作步骤和截图。

## 从源码构建

需要 Windows、Python 3.11 以上和本机的 Steam 版游戏。在仓库根目录用 PowerShell 执行：

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python tools\build.py --game "C:\Program Files (x86)\Steam\steamapps\common\POSTAL Brain Damaged" --font build\dependencies\ZCOOLQingKeHuangYou-Regular.ttf --fill-font build\dependencies\SourceHanSansSC-Regular.otf
.\.venv\Scripts\python tools\verify_build.py --game "C:\Program Files (x86)\Steam\steamapps\common\POSTAL Brain Damaged"
.\.venv\Scripts\python tools\install.py install --game "C:\Program Files (x86)\Steam\steamapps\common\POSTAL Brain Damaged"
```

构建前会核对原版文件的 SHA-256，字体等依赖要先放进 `build/dependencies/`。`install.py` 会先把原文件备份到游戏目录下的 `zh-CN-backup/`，用 `install.py uninstall` 还原。发布用的差分安装程序由 `tools\make_delta.py` 和 `tools\build_installer.py` 生成，源码在 [installer/](installer/)。详细步骤见 [BUILDING](BUILDING.md)。

## 参与翻译

译文在 `locales/zh-CN/translations/`，按条目 ID 存放，改完用 `tools\apply_translations.py` 合并、`tools\check_translations.py` 检查。规则见 [TRANSLATING](TRANSLATING.md)，术语和标点见 [STYLE](locales/zh-CN/STYLE.md)。

## 文档

- [BUILDING](BUILDING.md)：构建环境、依赖、命令和安装
- [TECHNICAL](TECHNICAL.md)：资源格式、字体、写死文字、贴图的补丁方式和差分安装程序
- [TRANSLATING](TRANSLATING.md)：译文文件与规则

## 许可与致谢

- 工具代码和文档按 MIT 许可发布，见 [LICENSE](LICENSE)。
- 字体均为 SIL Open Font License 1.1：站酷庆科黄油体（游戏内中文字体），思源黑体（补字，以及重绘图片），站酷快乐体和思源宋体（重绘图片）。安装时许可全文会放到游戏目录的 `zh-CN-licenses` 文件夹。
- 游戏文本和图片版权归 Running With Scissors 与 Hyperstrange 所有。仓库不包含游戏文件，只保存译文、工具和重绘配方；发布的安装程序只含差分数据，要在已购买正版游戏的电脑上由原版文件生成汉化文件。
