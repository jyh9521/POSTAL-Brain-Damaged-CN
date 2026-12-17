# POSTAL-Brain-Damaged-CN 维护入口

这是 POSTAL: Brain Damaged 的简体中文汉化工程，按共享的汉化基准维护。项目里的事实和决定以本仓库文档为准，通用规则以基准原文为准，这里不复制。

## 按任务查阅

| 任务 | 先读 |
|---|---|
| 引擎、资源格式、补丁方式 | [TECHNICAL.md](TECHNICAL.md) |
| 翻译与校对 | [TRANSLATING.md](TRANSLATING.md)、[中文风格](locales/zh-CN/STYLE.md) |
| 构建、安装、卸载 | [BUILDING.md](BUILDING.md) |
| 支持的游戏版本 | [manifest/inputs.json](manifest/inputs.json) |

## 约定

- 原版游戏文件只读。构建输出写到 `build/`，不进仓库。
- 译文只改 `locales/zh-CN/translations/*.json`，再用 `tools/apply_translations.py` 合并进 `catalog.json`；不要手改 `catalog.json` 的原文字段。
- 游戏更新后先跑 `tools/extract.py` 合并新原文，再更新 `manifest/inputs.json`。
- 实机效果只有在游戏里看过才算验证，离线校验通过不等于显示正确。
