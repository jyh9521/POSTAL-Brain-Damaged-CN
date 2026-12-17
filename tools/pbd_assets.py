"""POSTAL: Brain Damaged 资源访问的公共函数。

游戏是 Unity 2021.3.14f1 (IL2CPP)。独立的 .assets 文件没有类型树，
可寻址资源包 (Addressables bundle) 带类型树，所以从包里取 LocalizedString
的类型树，再用它解析 resources.assets 与 sharedassets0.assets 里的同类对象。
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

import UnityPy

DATA_DIR_NAME = "POSTAL Brain Damaged_Data"
AA_REL = Path("StreamingAssets/aa/StandaloneWindows64")

# 含有 LocalizedString 的独立序列化文件（相对 _Data 目录）
SERIALIZED_FILES = ["resources.assets", "sharedassets0.assets"]
# 关卡编辑器的 YAML 文本表在 resources.assets 的 TextAsset 里
I18N_TEXTASSETS = ("readycode-i18n", "readycode-i18n-custom")

LOC_SCRIPT_CLASS = ("Hyperstrange.Base", "LocalizedString")
TMP_FONT_CLASS = ("TMPro", "TMP_FontAsset")

# LocalizedString._keys 里的语言标签
LANG_TAGS = ["[EN]", "[PL]", "[FR]", "[DE]", "[IT]", "[ES]", "[BR-POR]", "[HU]"]


def game_data_dir(game_root: str | os.PathLike) -> Path:
    p = Path(game_root) / DATA_DIR_NAME
    if not p.is_dir():
        raise SystemExit(f"找不到游戏数据目录: {p}")
    return p


def bundle_paths(data_dir: Path) -> list[Path]:
    """catalog.json 实际引用的内容包。目录里另外两个同名前缀的包是旧版本残留，不会被加载。"""
    import json

    cat = json.loads((data_dir / "StreamingAssets/aa/catalog.json").read_text(encoding="utf-8"))
    out = []
    for iid in cat["m_InternalIds"]:
        if iid.endswith(".bundle") and "defaultlocalgroup_assets_all_" in iid:
            out.append(data_dir / AA_REL / iid.replace("\\", "/").split("/")[-1])
    if not out:
        raise SystemExit("catalog.json 里没有内容包")
    return out


def sha256_file(path: Path, chunk: int = 1 << 22) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def script_map(env) -> dict[int, tuple[str, str]]:
    out = {}
    for obj in env.objects:
        if obj.type.name == "MonoScript":
            d = obj.read()
            out[obj.path_id] = (d.m_Namespace, d.m_ClassName)
    return out


def find_by_script(env, cls: tuple[str, str]):
    """返回带类型树的环境中某个脚本类的全部 MonoBehaviour 对象。"""
    scripts = script_map(env)
    wanted = {pid for pid, c in scripts.items() if c == cls}
    res = []
    for obj in env.objects:
        if obj.type.name != "MonoBehaviour":
            continue
        try:
            tt = obj.read_typetree()
        except Exception:
            continue
        if tt.get("m_Script", {}).get("m_PathID") in wanted:
            res.append((obj, tt))
    return res


def localized_string_node(bundle_env):
    """从资源包里取 LocalizedString 的类型树节点。"""
    for obj in bundle_env.objects:
        if obj.type.name != "MonoBehaviour":
            continue
        try:
            name = obj.peek_name()
        except Exception:
            continue
        if name and name.startswith("LOC_"):
            tt = obj.read_typetree()
            if "_keys" in tt and "_values" in tt:
                return obj.serialized_type.node
    raise SystemExit("资源包里找不到 LocalizedString 类型树")


def iter_localized_strings(env, node):
    """遍历一个环境里所有 LocalizedString（按名称前缀 LOC_ 与字段结构识别）。"""
    for obj in env.objects:
        if obj.type.name != "MonoBehaviour":
            continue
        try:
            name = obj.peek_name()
        except Exception:
            continue
        if not name or not name.startswith("LOC_"):
            continue
        tt = obj.read_typetree(nodes=node) if not obj.serialized_type or not obj.serialized_type.node else obj.read_typetree()
        if "_keys" not in tt or "_values" not in tt:
            raise ValueError(f"{name} 不是预期的 LocalizedString 结构")
        yield obj, tt


def variant_id(sid: str, res_name: str) -> str:
    """同一 _id 在某个文件里英文不同时使用的条目 ID。"""
    return f"{sid}@{res_name}"


def load(path: Path):
    return UnityPy.load(str(path))


# ---- 预制体、场景里直接写在 TextMeshPro 组件上的文字 ----

TMP_TEXT_CLASSES = {("TMPro", "TextMeshProUGUI"), ("TMPro", "TextMeshPro")}
# 独立文件里的脚本 MonoScript 都在这个文件里
SCRIPT_FILE = "globalgamemanagers.assets"
# 除 SERIALIZED_FILES 和内容包外，还含有需要翻译的 TMP 文字的文件（相对 _Data 目录）
STATIC_TEXT_FILES = ["sharedassets26.assets", "level2", "level18", "level21", "level26", "level27"]


def static_id(text: str) -> str:
    """TMP 组件文字按原文取 ID：同样的原文在各处用同一条译文。"""
    return "TMP:" + hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def is_text_worth_extracting(text: str) -> bool:
    import re

    return bool(re.search(r"[A-Za-z]{2}", text))


def tmp_text_node(bundle_env):
    scripts = script_map(bundle_env)
    for obj in bundle_env.objects:
        if obj.type.name != "MonoBehaviour":
            continue
        try:
            tt = obj.read_typetree()
        except Exception:
            continue
        if scripts.get(tt.get("m_Script", {}).get("m_PathID")) in TMP_TEXT_CLASSES:
            return obj.serialized_type.node
    raise SystemExit("内容包里找不到 TextMeshPro 组件")


def _script_ref(obj):
    """MonoBehaviour 开头固定布局: m_GameObject(12) m_Enabled(4, 含对齐) m_Script(12)。"""
    import struct

    raw = obj.get_raw_data()
    _gf, _gp, _en, s_fid, s_pid = struct.unpack_from("<iqiiq", raw, 0)
    return s_fid, s_pid


def iter_tmp_texts(env, node=None, global_scripts=None):
    """遍历 TMP 文字组件。node 为 None 表示文件带类型树（内容包）；
    否则 global_scripts 是 SCRIPT_FILE 的 script_map，用来按 m_Script 识别组件。"""
    if node is None:
        scripts = script_map(env)
        for obj in env.objects:
            if obj.type.name != "MonoBehaviour":
                continue
            try:
                tt = obj.read_typetree()
            except Exception:
                continue
            if scripts.get(tt.get("m_Script", {}).get("m_PathID")) in TMP_TEXT_CLASSES:
                yield obj, tt
        return
    sf = list(env.files.values())[0]
    ext = [x.path.split("/")[-1] for x in sf.externals]
    for obj in env.objects:
        if obj.type.name != "MonoBehaviour":
            continue
        s_fid, s_pid = _script_ref(obj)
        if s_fid == 0 or ext[s_fid - 1] != SCRIPT_FILE:
            continue
        if global_scripts.get(s_pid) in TMP_TEXT_CLASSES:
            yield obj, obj.read_typetree(nodes=node)
