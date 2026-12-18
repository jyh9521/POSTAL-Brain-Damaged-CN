# 翻译与编辑说明

## 数据文件与职责

- **`locales/zh-CN/catalog.json`**：结构化总目录，字段定义遵循汉化基准的数据合同。该文件由 `tools/extract.py` 从原版资源提取生成，并由 `tools/apply_translations.py` 写入译文，**请勿直接手工修改其中的原文与指纹字段**。
- **`locales/zh-CN/translations/*.json`**：人工维护的模块化译文文件，采用 `{"条目 ID": "译文"}` 键值结构，按界面、编辑器、图鉴、制作人员、过场、HUD、主角台词与静态组件文字分文件存放。
- **[`locales/zh-CN/STYLE.md`](locales/zh-CN/STYLE.md)**：本项目的固定译名表与简体中文标点约定。

## 条目 ID 命名空间

| 前缀格式 | 数据来源 |
| --- | --- |
| `LOC:<_id>` | `Hyperstrange.Base.LocalizedString` 标准本地化资产（跨文件原文不一致时追加 `@<资源文件名>` 后缀） |
| `I18N:<键名>` | `resources.assets` 中的关卡编辑器 YAML 文本表（`readycode-i18n` 系列） |
| `TMP:<哈希前 12 位>` | 预制体与场景 `TextMeshPro` 组件上直接硬编码的 `m_text` 字符串（按原文 SHA-256 前 12 位去重归并） |

## 翻译与校验规范

- **保护控制标记**：原样保留所有 TMP 富文本标签（如 `<br>`、`<color=...>`、`<size=...>`）、按键绑定占位符及换行结构。
- **区分文本角色与句末标点**：除剧情过场（`story`）与人物语音台词（`dialogue`）外，句中不含逗号或顿号的单句末尾不加句号；台词与剧情叙述照常使用完整标点。
- **状态流转与离线检查**：新增或修订后的译文在目录中默认标记为 `draft`，完成实机对照审校后再提升审校状态。每次提交译文前请依次运行 `tools/apply_translations.py` 与 `tools/check_translations.py`。
