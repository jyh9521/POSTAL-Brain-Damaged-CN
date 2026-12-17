# POSTAL: Brain Damaged 简体中文汉化

POSTAL: Brain Damaged（Steam 版）的简体中文汉化工程，包括文本提取、译文、中文字体和补丁构建工具。

## 当前状态

测试版。

- 文本：1406 条（1326 条本地化文本加 80 条 TMP 组件文字）全部处理完，译文状态都是 draft，尚未逐条校对。
- 字体：中文用站酷庆科黄油体，风格接近原版的粗犷字体；它缺的少数字符用思源黑体补上。按译文用字裁剪后打进游戏的动态字体。
- 预制体和场景里写死在 TMP 组件上的文字也已覆盖（占位文字保留原文）。
- 图片：标题 Logo 和 10 张带英文的场景贴图（广告牌、招牌、海报、横幅）抹掉原文后按原风格重绘成中文，详见 [TECHNICAL.md](TECHNICAL.md#图片里的文字)。
- 未覆盖：代码里写死的字符串。
- 实机：主菜单中文显示、游戏运行和译文已在游戏里试过（2026-12-17）；黄油体、TMP 组件文字和重绘图片的效果还没在游戏里看过。

支持的游戏版本是 Steam build 21193832，具体文件哈希见 [manifest/inputs.json](manifest/inputs.json)。其他版本会被构建和安装工具拒绝。

## 使用

补丁要用工具从本机的原版游戏文件生成，步骤见 [BUILDING.md](BUILDING.md)。仓库不包含游戏文件。

装好后在游戏设置里把语言选成 English（显示为“简体中文”）。

## 文档

- [TECHNICAL.md](TECHNICAL.md)：资源格式和补丁方式
- [TRANSLATING.md](TRANSLATING.md)：译文文件与规则
- [locales/zh-CN/STYLE.md](locales/zh-CN/STYLE.md)：术语和标点

## 许可

工具代码按 MIT 许可发布。游戏文本版权归原作者 Running With Scissors 与 Hyperstrange 所有，仓库里的原文仅用于对照翻译。站酷庆科黄油体（Copyright 2018 The ZCOOL QingKe HuangYou Project Authors）和思源黑体（Copyright Adobe）均按 SIL Open Font License 1.1 使用，不随仓库分发。
