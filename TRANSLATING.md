# 翻译说明

## 文件

- `locales/zh-CN/catalog.json`：全部条目，字段含义按基准的数据合同。由 `tools/extract.py` 生成，`tools/apply_translations.py` 写入译文。
- `locales/zh-CN/translations/*.json`：译文，按模块分文件，格式是 `{"条目 ID": "译文"}`。
- `locales/zh-CN/STYLE.md`：术语和标点。

条目 ID 是 `LOC:<_id>`（LocalizedString）或 `I18N:<键>`（关卡编辑器文本表）。

## 规则

- 保留富文本标签（`<br>`、`<color=...>` 等）和占位符原样。
- 非剧情、非对白文本，一句话里没有逗号和顿号就不加句末句号。台词和剧情文字照常用标点。
- 新写或改动的译文状态是 `draft`，审校后再改状态。
