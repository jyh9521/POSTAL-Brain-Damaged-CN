# POSTAL-Brain-Damaged-CN 维护入口

本仓库是《POSTAL: Brain Damaged》的简体中文汉化工程，遵循共享汉化基准维护。与本作直接相关的逆向结论、输入基线及风格决定以本仓库文档为准；通用工程规范以汉化基准原文为准，不在本仓库重复拷贝。

## 任务文档路由

| 维护任务 | 对应文档 |
| --- | --- |
| 引擎结构、字库注入、贴图重绘与差分安装原理 | [TECHNICAL.md](TECHNICAL.md) |
| 译文编辑、条目 ID 约定与标点术语规范 | [TRANSLATING.md](TRANSLATING.md) · [简体中文风格](locales/zh-CN/STYLE.md) |
| 依赖准备、构建校验、差分安装器编译与本地部署 | [BUILDING.md](BUILDING.md) |
| 受支持的 Steam 构建版本与原始文件 SHA-256 清单 | [manifest/inputs.json](manifest/inputs.json) |

## 工程维护约定

- **原版资产只读**：所有脚本只读读取本机游戏目录；生成的补丁资源、重绘贴图与差分中间产物统一输出至 `build/` 与 `dist/`，严禁将游戏原始资产或派生大文件提交入库。
- **单一译文入口**：修改译文时仅编辑 `locales/zh-CN/translations/*.json`，随后运行 `tools/apply_translations.py` 同步至 `locales/zh-CN/catalog.json` 并通过 `tools/check_translations.py` 校验，不要直接手改 `catalog.json` 中的源文字段。
- **游戏版本升级流程**：官方推送更新后，应先运行 `tools/extract.py` 提取并按稳定 ID 合并新版原文，复核变更条目后再同步更新 `manifest/inputs.json`。
- **实机验收边界**：`verify_build.py` 与 `check_translations.py` 通过仅代表离线数据与资源回读无误，排版效果、动态字形与贴图观感须以游戏内实际画面为准。
