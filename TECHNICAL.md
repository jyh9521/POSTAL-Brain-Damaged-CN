# 技术说明

## 分析的版本

- 游戏：POSTAL: Brain Damaged，Steam 版（app 1359980），build 21193832
- 引擎：Unity 2021.3.14f1，IL2CPP，Addressables，TextMeshPro
- 读取和改动的原版文件及哈希见 [manifest/inputs.json](manifest/inputs.json)

## 文本资源

游戏自带 8 种语言（英、波、法、德、意、西、巴葡、匈），没有中文。文本分两类：

| 资源 | 内容 | 位置 | 数量 |
|---|---|---|---|
| `Hyperstrange.Base.LocalizedString` | 菜单、HUD、台词字幕、图鉴、过场、制作人员等 | `resources.assets`、`sharedassets0.assets`、内容包 | 1177 个 `_id` |
| `readycode-i18n`、`readycode-i18n-custom` | 关卡编辑器（模组工具）界面和教程 | `resources.assets` 里的 TextAsset，YAML | 149 个键 |

`LocalizedString` 的字段是 `_id`、`_keys`（语言标签 `[EN]` `[PL]` `[FR]` `[DE]` `[IT]` `[ES]` `[BR-POR]` `[HU]`）和 `_values`。同一个 `_id` 会在几个文件里各有一份拷贝，构建时每份都改。

`NPC_CoronaLover` 是例外：内容包和 `sharedassets0.assets` 里英文是 “Farty Pants”，`resources.assets` 里是 “Covid”。目录里把后者单列为 `LOC:NPC_CoronaLover@resources.assets`。

独立的 `.assets` 文件没有类型树，内容包有。工具从内容包取 `LocalizedString` 的类型树，再拿它解析和写回独立文件里的同类对象。

## 补丁方式

译文写进 `[EN]` 槽位，游戏语言选 English 时显示中文，语言列表里的 English 显示为“简体中文”。这样不用改代码，也不用新增语言枚举。

`StreamingAssets/aa/StandaloneWindows64/` 下有三个 `defaultlocalgroup_assets_all_*.bundle`，`catalog.json` 只引用 `7041d315…` 这一个，另外两个是旧版残留，不会加载，所以只改这一个。

内容包改动后 CRC 会变。`catalog.json` 的 `m_ExtraDataString` 里记录了内容包 CRC（`m_Crc`），Addressables 加载本地包时会校验它。构建时把这个数字等长替换成 `0` 加空格（JSON 允许空白），不改变任何偏移，CRC 为 0 时不做校验。

## 字体

界面字体都是静态 TMP 字体，只含西文：

| TMP 字体 | 源字体 | 后备 |
|---|---|---|
| FONT_Text、FONT_InputText | Veteran Typewriter | 无 |
| FONT_Clickable、FONT_NotClickable | Smash | FONT_Text |
| LiberationSans SDF | Liberation Sans | LiberationSans SDF - Fallback |
| LiberationSans SDF - Fallback | Liberation Sans | 动态模式，带源字体 |

这几款字体在内容包和 `sharedassets0.assets` 里各有一份。主菜单等内置场景引用的是 `sharedassets0.assets` 里的副本，只改内容包时主菜单中文全显示成方块（实机确认过），所以两处都要改。独立文件没有类型树，用内容包里 TMP_FontAsset 的类型树读写。

`LiberationSans SDF - Fallback` 是动态字体，两处都带着它的 Font 对象。构建时对每一处：

1. 把这个 Font 对象的字体数据换成按译文用字裁剪过的站酷庆科黄油体（ZCOOL QingKe HuangYou）。它缺的字（`·ç ê ñ`）先从思源黑体复制字形补进去：三次曲线转成二次，两者 unitsPerEm 都是 1000，不用缩放。
2. 清空它原有的 25 个字形，采样字号改为 64、间距 7，图集放大到 4096×4096 并开启多图集；同步改材质的 `_TextureWidth`、`_TextureHeight`、`_GradientScale`。
3. 把它加到 FONT_Text 和 FONT_InputText 的后备列表。Smash 两款通过 FONT_Text 间接用到。

中文字形在运行时由 TMP 按需生成。

## TMP 组件上写死的文字

预制体和场景里有一部分文字直接写在 TextMeshPro 组件的 `m_text` 上，不走 `LocalizedString`。分布在内容包、`resources.assets`、`sharedassets0.assets`，以及 `pbd_assets.STATIC_TEXT_FILES` 列出的 `sharedassets26.assets`、`level2`、`level18`、`level21`、`level26`（关卡编辑器）、`level27`。

独立文件没有类型树，识别方法是按 MonoBehaviour 开头的固定布局（`m_GameObject` 12 字节、`m_Enabled` 含对齐 4 字节、`m_Script` 12 字节）读出 `m_Script`，在 `globalgamemanagers.assets` 的 MonoScript 里查类名，只对 `TextMeshProUGUI`/`TextMeshPro` 用内容包里的类型树解析。

这类文字按原文建条目，ID 为 `TMP:` 加原文 SHA-256 前 12 位，同样的原文在各处共用一条译文。共 80 条，其中大部分是运行时会被代码改写的占位文字（数字、`New Text`、`Lorem ipsum`、波兰语开发用词），按 `keep_source` 保留原文；关卡编辑器面板、弹窗按钮、输入框提示等 60 条已翻译。哪些在游戏里实际可见，要实机确认。

## 尚未处理

- 代码里写死的字符串（`global-metadata.dat`）还没盘点。
- 图片里的文字：已导出候选图核对过，界面图片里只有标题 Logo 带字；带英文的主要是场景贴图（广告牌、招牌、海报）。还没决定改哪些。
