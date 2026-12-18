# 技术说明

## 目标基线

- **游戏与版本**：`POSTAL: Brain Damaged`（Steam App ID `1359980`，Build `21193832`）
- **引擎架构**：Unity `2021.3.14f1`（IL2CPP，Addressables 可寻址资源系统，TextMeshPro）
- **输入校验清单**：构建读取与改写的 10 个原始文件及其字节大小、SHA-256 均锁定在 [manifest/inputs.json](manifest/inputs.json)

## 文本资源结构

原版游戏内置 8 种语言（英、波、法、德、意、西、巴葡、匈），不含中文。可提取的标准文本分为两类：

| 资源类型 | 承载内容 | 所在位置 | 条目数量 |
| --- | --- | --- | --- |
| `Hyperstrange.Base.LocalizedString` | 主菜单、HUD、语音台词字幕、图鉴、过场文本、成就与制作人员名单等 | `resources.assets`、`sharedassets0.assets` 及 Addressables 内容包 | 1,177 个 `_id` |
| `readycode-i18n`、`readycode-i18n-custom` | 关卡编辑器（模组工具）界面文案与交互教程 | `resources.assets` 内的 YAML 格式 `TextAsset` | 149 个键 |

- **多副本同步改写**：`LocalizedString` 对象包含 `_id`、`_keys`（`[EN]`、`[PL]`、`[FR]`、`[DE]`、`[IT]`、`[ES]`、`[BR-POR]`、`[HU]`）与 `_values` 三个字段。同一 `_id` 往往在独立 `.assets` 文件与 Addressables 内容包中各存有一份副本，构建时会同步覆写所有副本。
- **同 ID 异文特例**：`NPC_CoronaLover` 在内容包与 `sharedassets0.assets` 中的英文原文为 `"Farty Pants"`，而在 `resources.assets` 中为 `"Covid"`；提取器将后者单独拆分为 `LOC:NPC_CoronaLover@resources.assets` 分别维护。
- **跨文件借用类型树**：独立 `.assets` 文件在打包时剥离了 TypeTree，而 Addressables 内容包保留了完整类型树；工具从内容包中提取 `LocalizedString` 的类型树节点，用于无损解析和回写独立 `.assets` 中的同类对象。

## 语言槽借用与目录 CRC 处理

- **复用 `[EN]` 语言槽**：中文译文直接写入每条资源的 `[EN]`（及 YAML 的 `en`）槽位，并将语言选择列表中的 `English` 译为“简体中文”。玩家在设置中选择该项即可显示中文，无需修改 IL2CPP 编译后的二进制代码或扩充语言枚举。
- **有效内容包筛选**：`StreamingAssets/aa/StandaloneWindows64/` 目录下共存三个 `defaultlocalgroup_assets_all_*.bundle`，但 `StreamingAssets/aa/catalog.json` 仅引用哈希为 `7041d315…` 的当前包，其余两个均为历史版本残留、运行时不会加载，因此只修改该活跃包。
- **等长抹除本地包 CRC**：重打包内容包后文件 CRC 会改变，而 Addressables 加载本地包时会校验 `catalog.json` 内 `m_ExtraDataString`（Base64 编码的 UTF-16LE JSON 载荷）中的 `"m_Crc"` 字段。构建脚本将该十进制数字等长替换为 `0` 加若干空格（JSON 语法合法且字节长度严格不变），在不改动任何二进制偏移的前提下关闭 CRC 校验。

## 字体子集与动态后备链

原版界面使用的 TextMeshPro 字体资产主要为仅含西文字符的静态图集：

| TMP 字体资产 | 原始字形来源 | 原版后备（Fallback）配置 |
| --- | --- | --- |
| `FONT_Text`、`FONT_InputText` | Veteran Typewriter | 无 |
| `FONT_Clickable`、`FONT_NotClickable` | Smash | `FONT_Text` |
| `LiberationSans SDF` | Liberation Sans | `LiberationSans SDF - Fallback` |
| `LiberationSans SDF - Fallback` | Liberation Sans | 动态模式（内嵌原始 TTF `Font` 对象） |

上述字体资产在 Addressables 内容包与 `sharedassets0.assets` 中各有一份独立副本。实机测试确认主菜单等内置场景直接引用 `sharedassets0.assets` 中的副本（仅修改内容包会导致主菜单中文全部显示为方框），因此两处副本必须同步借助内容包中的 `TMP_FontAsset` 类型树进行改造。

构建时，`tools/font_patch.py` 对两处 `LiberationSans SDF - Fallback` 执行以下三步：

1. **字形补齐与子集化**：以按译文实际用字裁剪后的**站酷庆科黄油体**（`ZCOOL QingKe HuangYou`）替换其内嵌 `Font` 对象的原始字体字节；黄油体缺失的 `·`、`ç`、`ê`、`ñ` 等字符预先从**思源黑体**复制轮廓补入（将三次贝塞尔曲线转换为 TrueType 二次曲线，两者 `unitsPerEm` 均为 `1000`，无需额外缩放）。
2. **扩容动态 SDF 图集**：清空原有的 25 个预烤字形，将采样字号设为 `64`、边距设为 `7`，图集尺寸扩展至 `4096×4096` 并开启多图集动态扩展（Multi Atlas Textures），同时同步更新配套材质球的 `_TextureWidth`、`_TextureHeight` 与 `_GradientScale`。
3. **挂载全局后备链**：将该动态字体挂载到 `FONT_Text` 与 `FONT_InputText` 的后备列表中（两款 `Smash` 字体亦通过 `FONT_Text` 间接继承后备），使全游戏所有 TMP 文本组件均能在运行时按需光栅化中文字形。

## TMP 组件硬编码文本

部分预制体与场景直接将英文字符串硬编码在 `TextMeshPro`／`TextMeshProUGUI` 组件的 `m_text` 字段上，未接入 `LocalizedString` 系统。此类对象分布在内容包、`resources.assets`、`sharedassets0.assets`，以及 `pbd_assets.STATIC_TEXT_FILES` 列出的 `sharedassets26.assets`、`level2`、`level18`、`level21`、`level26`（关卡编辑器）与 `level27` 中。

对于无类型树的独立文件，扫描器利用 Unity `MonoBehaviour` 对象头部固定布局（`m_GameObject` 12 字节 + `m_Enabled` 含对齐 4 字节 + `m_Script` 12 字节）读取脚本引用，对照 `globalgamemanagers.assets` 中的 `MonoScript` 表识别类名，仅对 `TextMeshProUGUI` 与 `TextMeshPro` 实例套用内容包类型树做精确读写。

此类条目以 `TMP:<原文 SHA-256 前 12 位>` 作为稳定 ID，相同原文跨场景共用同一译文。全库共提取出 **80** 条：其中 **60** 条关卡编辑器面板、弹窗按钮与输入框提示已译为中文；其余 **20** 条属于运行时会被代码覆写的开发占位符（纯数字、`New Text`、`Lorem ipsum` 及波兰语测试词），按 `keep_source` 原样保留。

## 图片里的文字

逐一导出并核查 `resources.assets`、`sharedassets0.assets` 与内容包中的候选贴图后确认：UI 贴图中仅主菜单标题 Logo（`UI_PBDLogo`）含有文字，其余带英文的贴图均为关卡场景贴图。

`tools/redraw_images.py` 为每张目标贴图维护了独立的程序化重绘配方：先按色彩空间与连通域面积定位原文字像素，调用 OpenCV 修补算法（Inpaint）抹除英文并还原底图噪点纹理，再按原图美术风格绘制中文。仓库内不存储任何原图或成品图片，所有贴图均在构建时由本机游戏资源实时合成至 `build/images/`。

| 贴图名称 | 原始内容 | 中文重绘方案 |
| --- | --- | --- |
| `UI_PBDLogo` | 游戏主标题 Logo | 重绘为“夺命邮差 / 脑损伤”，复刻原版的裂纹肌理、紫色立体侧边与外发光 |
| `Bilboard_01`、`Bilboard_02` | 复古厨房巨幅广告牌 | “留下来吃甜点！”／“请慢用！” |
| `Wallmarkt_signs` | 超市外墙招牌与货架分类牌 | 货架分类牌全部译出；保留恶搞品牌名 `Wallmarkt`，副标题译为“超级中心” |
| `Hay_Sign` | `LEAP OF HAY` 木牌 | 重绘为“干草之跃”（原图仅 256 px，放大 4 倍后绘制以保笔画清晰） |
| `Signs` | `DADDYS ROOM DO NOT ENTER!` 门牌 | 重绘为“老爸房间 禁止入内！”（原图仅 128 px，放大 4 倍；因场景模型采用镜像 UV，文字同步做水平镜像） |
| `DLC_Vote_Banners`、`DLC_Bilboard_Dixon` | 竞选横幅与路边广告牌 | “迪克森”“投票”“只投”“里昂” |
| `WH_Posters` | 白宫宣传海报 | “老二哥在盯着你！”／“红毛佬 站住！” |
| `ComicCon_Posters_2` | 里昂·达斯克漫展见面会海报 | 译出“见面会”“会议厅”“凌晨 3:33”“光明会成员专用”；保留同图内其他客串游戏的封面与商标 |
| `Menu_NewspaperHQ` | 主菜单背景杂志刊头 `FASHION` | 重绘为“时尚”；人物发丝遮挡区域仅在背景层落字，保留前景发丝层级 |

- **写回与回读验证**：原版贴图多为存储在外部 `.resS` 流中的 `DXT`／`BC7` 压缩格式。`tools/texture_patch.py` 将重绘图像编码为未压缩的 `RGBA32`（无透明通道贴图用 `RGB24`）直接内联写入 `Texture2D` 对象体，保持 `.resS` 文件不动，并按新分辨率重建完整 mipmap 链（模型 UV 为归一化坐标，放大贴图尺寸不影响映射位置）。独立文件与内容包中同时存在的同名贴图均同步替换，最后由 `verify_build.py` 解码回读，确认像素与 `build/images/` 中的 PNG 完全一致。
- **重绘字体**：标题主字与多数标牌采用思源黑体，手写涂鸦风标牌与横幅采用站酷快乐体，杂志刊头采用思源宋体（均为 SIL OFL 1.1，仅构建期栅格化使用，不随包分发字体文件）。
- **明确保留原样的贴图**：`Piss_Signs`、`Toilet_Gender_Sign` 为纯图形符号；`Horde_Mode_Signboard` 为艺术变形装饰字母；漫展海报中的客串游戏封面与 `T_CateBase_Logo` 等属于品牌标识，均保持原貌。

## 对象级差分安装程序

补丁涉及的 10 个目标文件中，Addressables 内容包体积达 1.1 GB、`sharedassets0.assets` 达 440 MB，而汉化真正改动的序列化对象仅占数十 MB。为避免分发上 GB 的完整资源包，发布版采用**对象级二进制差分安装程序**，在玩家本机直接由原版文件离线重建汉化文件。

`tools/make_delta.py` 按 Unity 序列化对象粒度生成差分指令流：未改动对象记为“从原文件指定偏移复制 N 字节（`C` 指令）”，文件头、对象目录表及已修改对象则原样写入新增块（`A` 指令）；针对 UnityFS 内容包，先解压为连续数据流后再按相同规则比对，其中完全未改动的 `.resS` 与 `.resource` 大体积流节点直接整段复制。全部操作流经 raw deflate 压缩后封装为 `PBDZHDP1` 容器，总体积仅约 **12 MB**。

安装程序源码位于 `installer/`（C# 5 + 纯代码构建的 WPF 界面，零第三方依赖，由系统内置 .NET Framework 4 `csc.exe` 直接编译）：

- **`Steam.cs`**：读取注册表定位 Steam 安装路径，解析 `libraryfolders.vdf` 与 `appmanifest_1359980.acf` 自动获取游戏目录及当前 `buildid`。
- **`Patch.cs`**：计算 10 个目标文件的长度与 SHA-256，判定 `Original`、`Installed`、`Mismatch` 或 `Missing` 状态；执行安装时先在同目录写出 `.zhcn-new` 临时文件并逐一校验长度与哈希，全部通过后才统一覆盖原文件，最后写入 `zh-CN-patch.txt` 标记与 `zh-CN-licenses/` 字体许可证。
- **`UnityFs.cs`、`Lz4.cs`**：流式解压原版 UnityFS 包（支持 `LZ4`／`LZ4HC` 块），应用差分后再按 `128 KiB` 分块重新执行 LZ4 压缩并封装（块表置于文件末尾，标志位 `0xC2`，与 UnityPy 输出结构一致）。由于内置 C# LZ4 压缩器与 Python `lz4` 库的字节级压缩率略有差异，内容包不比对压缩后外壳哈希，而是在写出前直接校验解压后数据流的完整 SHA-256。
- **`Ui.cs`、`MainWindow.cs`**：实现 Material 3 Expressive 深色主题界面，包含按压形变按钮、状态标签与波浪进度条；卸载操作清理补丁标记后直接调用 `steam://validate/1359980` 交由 Steam 恢复原版文件，无需在玩家磁盘上额外占用 1.7 GB 备份空间。

## 尚未处理的范围

- IL2CPP `global-metadata.dat` 中由代码直接引用的硬编码字符串尚未盘点。
- 少量次要贴图尚未重绘：`ComicCon_Posters_1` 中的多处小尺寸 `"SORRY THE GAME IS POSTPONED"` 与 `"FLUFFY FRIENDS FESTIVAL O' FUN"` 横幅，以及低清版杂志封面贴图 `Menu_Newspaper`。
