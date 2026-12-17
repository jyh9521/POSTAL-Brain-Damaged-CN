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

## 图片里的文字

导出 `resources.assets`、`sharedassets0.assets` 和内容包里的候选贴图逐张核对过。界面图片里只有标题 Logo（`UI_PBDLogo`）带字，其余带英文的是场景贴图。

`tools/redraw_images.py` 为每张要改的贴图写了一份配方：按颜色和连通块大小找出原文字的像素，用 OpenCV 修补（inpaint）把字抹掉并补回纹理颗粒，再按原图风格画上中文。仓库里只有配方，原图和成品都在构建时从本机游戏文件生成，放在 `build/images/`。

| 贴图 | 内容 | 处理 |
|---|---|---|
| `UI_PBDLogo` | 标题 Logo | 重画为“夺命邮差 / 脑损伤”，仿原版的裂纹、紫色立体边和外发光 |
| `Bilboard_01`、`Bilboard_02` | 复古厨房广告 | 留下来吃甜点！/ 请慢用！ |
| `Wallmarkt_signs` | 超市招牌、货架标签 | 货架标签全部译出；Wallmarkt 品牌名保留，副标题改“超级中心” |
| `Hay_Sign` | LEAP OF HAY | 干草之跃 |
| `Signs` | DADDYS ROOM DO NOT ENTER! | 老爸房间 禁止入内！模型上是镜像贴的，中文也镜像 |
| `DLC_Vote_Banners`、`DLC_Bilboard_Dixon` | 竞选横幅、广告牌 | 迪克森、投票、只投、里昂 |
| `WH_Posters` | 白宫海报 | 老二哥在盯着你！/ 红毛佬 站住！ |
| `ComicCon_Posters_2` | 里昂·达斯克见面会海报 | 见面会、会议厅、凌晨 3:33、光明会成员专用；其他游戏的封面和品牌保留 |
| `Menu_NewspaperHQ` | 杂志封面 FASHION | 时尚；人物头发压在字上，新字只画在背景部分 |

`Hay_Sign`（256）和 `Signs`（128）原图太小，中文笔画糊成一团，所以放大 4 倍再画；UV 是归一化的，换尺寸不影响贴图位置。

写回时用 `tools/texture_patch.py`：原图多是 DXT/BC7 压缩并存在 `.resS` 里，改存成不压缩的 RGBA32（不透明的用 RGB24），数据直接写进对象，`.resS` 不动；原图有 mipmap 的按新尺寸重新生成。同名贴图在独立文件和内容包里各有一份的，两处都换。`verify_build.py` 读回每一份，像素要和 `build/images/` 里的 PNG 一致。

用到的字体：Logo 主标题和多数招牌用思源黑体，手写感的招牌和横幅用站酷快乐体（ZCOOL KuaiLe），杂志刊头用思源宋体（Noto Serif SC）。三者都是 SIL OFL 1.1，只用于生成图片，不打进游戏。

不改的贴图：`Piss_Signs`、`Toilet_Gender_Sign` 是图形标识没有文字；`Horde_Mode_Signboard` 上是变形的装饰字母；两张漫展海报里其他游戏的封面、`T_CateBase_Logo` 等是品牌和商标，保留原样。

还没做的：`ComicCon_Posters_1` 上的“SORRY THE GAME IS POSTPONED”（多处小图）和“FLUFFY FRIENDS FESTIVAL O' FUN”横幅，以及 `Menu_Newspaper`（低清版封面）。

## 差分安装程序

补丁要改的文件里，内容包有 1.1 GB、`sharedassets0.assets` 有 440 MB，汉化实际改动只有几十 MB。发布时不分发整个文件，而是发一个带差分数据的安装程序，在玩家电脑上由原版文件生成汉化文件。

差分由 `tools/make_delta.py` 按对象生成：序列化文件里内容没变的对象记成“从原文件某处复制若干字节”，文件头、对象表和改过的对象原样存入。内容包先解压成数据流再按同样方式比较，`.resS`、`.resource` 两个节点完全相同，整段复制。各文件的操作流用 raw deflate 压缩，合计约 12 MB，格式写在脚本开头的说明里。

安装程序源码在 `installer/`，C# 5 + WPF，用 Windows 自带的 .NET Framework 4 编译器编译，界面全部用代码构建，不依赖第三方库：

- `Steam.cs`：从注册表找 Steam，读 `libraryfolders.vdf` 和 `appmanifest_1359980.acf` 得到游戏目录和 buildid。
- `Patch.cs`：核对 10 个文件的 SHA-256，判断原版、已安装或不符；应用差分时每个文件先写成 `.zhcn-new`，哈希和长度都对上后，才统一替换。之后写入 `zh-CN-patch.txt` 和字体许可。
- `UnityFs.cs`、`Lz4.cs`：读原版 UnityFS 包（LZ4/LZ4HC 块），按 128 KiB 分块重新做 LZ4 压缩写出新包。块信息放在文件末尾，标志 0xC2，和 UnityPy 的输出一致。安装程序的压缩器和 Python lz4 库不同，所以内容包的文件哈希和 `build/patch/` 里的不一样，校验的是解压后的数据流。
- `Ui.cs`、`MainWindow.cs`：Material 3 Expressive 风格的深色界面，包括按下时形状变化的按钮和波浪进度条。

卸载交给 Steam 的“验证游戏文件完整性”（`steam://validate/1359980`），安装程序不另做备份。

## 尚未处理

- 代码里写死的字符串（`global-metadata.dat`）还没盘点。
- 上一节列出的几张还没做的贴图。
