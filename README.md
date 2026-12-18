# 《POSTAL: Brain Damaged》简体中文汉化

面向 Steam 版《POSTAL: Brain Damaged》（《夺命邮差：脑损伤》）的简体中文汉化补丁与可复现构建工程。界面菜单、台词字幕、道具与图鉴说明、成就及关卡编辑器文本均已完整汉化；游戏内主字体选用贴合原版粗犷气质的**站酷庆科黄油体**，标题主视觉 Logo 与场景中的英文广告牌、超市招牌、海报及横幅也已按原图风格重绘为中文。

## 支持版本与当前状态

- **当前版本**：**[v1.1.0](https://github.com/jyh9521/POSTAL-Brain-Damaged-CN/releases/tag/v1.1.0)**（约 12 MB 的独立差分安装程序；此前已安装过 v1.0.0 覆盖版的无需重装，安装器会自动识别为“已安装”）
- **支持基线**：**Steam 版（App ID `1359980`）Build `21193832`**，受支持原版文件的大小与 SHA-256 清单见 [manifest/inputs.json](manifest/inputs.json)
- **兼容边界**：其他分发平台或不同构建版本均未测试，文件哈希不匹配时安装器会拒绝写入。

> [!NOTE]
> 主菜单、关卡流程、中文字体渲染与重绘贴图已于 2026-12-17 完成实机流程验证；全量译文目前仍为首轮初稿（`draft`），尚未完成逐条人工审校。游玩中若发现错译、漏译或显示异常，欢迎提交反馈。

## 下载与安装

前往 [Releases](https://github.com/jyh9521/POSTAL-Brain-Damaged-CN/releases) 下载最新的 `POSTAL-Brain-Damaged-zh-CN-v*-Setup.exe`（约 12 MB），双击运行：

1. 安装程序会自动检索本机 Steam 库定位游戏目录，并逐一校验原版文件指纹；若未能自动定位，可点击 **更改** 手动选择游戏根目录。
2. 状态栏显示 **版本匹配** 后，请确认游戏已退出，再点击 **安装汉化**。安装程序仅携带增量差分数据，在本机基于原版文件合成汉化资源，待全部临时文件通过 SHA-256 与长度校验后才统一替换，中途失败不会破坏原有游戏文件。
3. 启动游戏，在选项设置中将语言切换为 **English**（语言列表中已显示为 **简体中文**）。

安装程序基于 Windows 10/11 系统自带的 .NET Framework 4.x 运行，无需额外安装运行时。若游戏安装在受系统保护的目录（如 `Program Files (x86)`），安装程序会自动提示提权以管理员身份运行。

## 卸载与版本更新

- **卸载还原**：打开安装程序点击 **卸载**（自动清理补丁标记并唤起 Steam 校验），或直接在 Steam 库中右键游戏 → **属性 → 已安装文件 → 验证游戏文件的完整性**，被替换的文件即会恢复为原版。
- **官方更新后**：游戏更新会改变原版资源哈希，安装程序检测到版本不符时会拒绝安装以避免损坏新版本文件；此前已安装的汉化也可能被更新覆盖，请等待后续补丁适配。

## 汉化范围

| 模块 | 覆盖范围与处理方式 |
| --- | --- |
| 标准本地化文本 | 共 1,326 条（`LocalizedString` 资源 1,177 条 + 关卡编辑器 YAML 文本表 149 条），涵盖菜单、台词字幕、道具、图鉴、过场、成就、制作人员与编辑器教程，已全部译出 |
| 场景与预制体硬编码文本 | `TextMeshPro` 组件上直接写死的 `m_text` 共 80 条：60 条实际可见界面与编辑器文案已译出；20 条运行时会被脚本覆写的开发占位符保留原样 |
| 游戏内中文字体 | 采用站酷庆科黄油体（按译文字符集裁剪），缺失的少量间隔号与西文重音字符由思源黑体自动补齐 |
| 标题主视觉 Logo | 按原版裂纹质感、紫色立体描边与外发光重绘为“夺命邮差 / 脑损伤” |
| 关卡与界面贴图 | 广告牌、超市招牌与货架标签、警示牌、竞选横幅、海报及杂志封面共 10 张贴图抹字补底后按原风格重绘，明细见 [TECHNICAL.md](TECHNICAL.md#图片里的文字) |
| 代码硬编码字符串 | IL2CPP 元数据（`global-metadata.dat`）内的代码字符串尚未盘点与处理 |

## 从源码构建

本地构建需要 Windows 10/11、Python 3.11+、版本匹配的 Steam 原版游戏，以及放入 `build/dependencies/` 目录的开源字体文件。

在仓库根目录打开 PowerShell 执行：

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python tools\build.py --game "C:\Program Files (x86)\Steam\steamapps\common\POSTAL Brain Damaged" --font build\dependencies\ZCOOLQingKeHuangYou-Regular.ttf --fill-font build\dependencies\SourceHanSansSC-Regular.otf
.\.venv\Scripts\python tools\verify_build.py --game "C:\Program Files (x86)\Steam\steamapps\common\POSTAL Brain Damaged"
.\.venv\Scripts\python tools\install.py install --game "C:\Program Files (x86)\Steam\steamapps\common\POSTAL Brain Damaged"
```

- 构建开始前会按 [manifest/inputs.json](manifest/inputs.json) 严格核对原版文件 SHA-256，`verify_build.py` 会回读构建产物逐项核验译文、字体、贴图像素与 Addressables 目录。
- 开发安装脚本 `tools\install.py` 会先将原版文件备份至游戏目录下的 `zh-CN-backup/`，可通过 `tools\install.py uninstall` 安全还原。
- 发布用的独立差分安装程序由 `tools\make_delta.py` 与 `tools\build_installer.py` 编译 `installer/` 目录下的 C#／WPF 源码生成。字体准备与打包细节见 [BUILDING.md](BUILDING.md)。

## 参与翻译与问题反馈

- **修改译文**：译文按功能模块拆分在 `locales/zh-CN/translations/*.json`，修改后运行 `tools\apply_translations.py` 合并至目录，并用 `tools\check_translations.py` 校验富文本标签、占位符与标点规范；详见 [TRANSLATING.md](TRANSLATING.md) 与 [STYLE.md](locales/zh-CN/STYLE.md)。
- **问题反馈**：提交 [Issues](https://github.com/jyh9521/POSTAL-Brain-Damaged-CN/issues) 时，请尽量附上补丁版本、出现问题的关卡或菜单页面、复现步骤及画面截图。

## 仓库结构与文档

| 路径 | 说明 |
| --- | --- |
| `installer/` | C#／WPF 单文件差分安装程序源码（Steam 自动寻路、LZ4 重打包与校验替换） |
| `tools/` | 文本提取、字库补字注入、贴图程序化重绘、构建回读校验与差分打包脚本 |
| `locales/zh-CN/` | 结构化目录 `catalog.json`、分模块译文 JSON 与简体中文风格约定 |
| `manifest/inputs.json` | Steam 支持版本的 10 个目标输入文件大小与 SHA-256 清单 |
| `requirements.txt` | Python 构建依赖（`UnityPy`、`PyYAML`、`fonttools`、`numpy`、`opencv-python-headless`） |

相关文档：

- [BUILDING.md](BUILDING.md) — 字体准备、译文检查、资源构建、差分安装器打包与本地安装说明
- [TECHNICAL.md](TECHNICAL.md) — Unity 资源结构、语言槽替换、动态 TMP 字体、贴图重绘与对象级差分原理
- [TRANSLATING.md](TRANSLATING.md) — 译文文件组织、条目 ID 规则与编辑约束
- [AGENTS.md](AGENTS.md) — 工程维护路由与仓库操作约定

## 许可与致谢

- 本项目自编工具、安装程序源码与工程文档采用 [MIT](LICENSE) 许可发布。
- 项目使用的四款字体均采用 SIL Open Font License 1.1：站酷庆科黄油体（游戏内主字体）、思源黑体（缺字补齐与贴图重绘）、站酷快乐体与思源宋体（贴图重绘）。安装补丁时，各字体的许可证全文会自动写入游戏目录下的 `zh-CN-licenses` 文件夹。
- 原版游戏程序、文本与美术资产版权归 Running With Scissors 与 Hyperstrange 所有。本仓库不包含任何游戏原始文件，仅保存译文、工具源码与程序化重绘配方；发布的安装程序仅含二进制差分指令，须在合法持有正版游戏的本机上由原版文件生成汉化资源。
