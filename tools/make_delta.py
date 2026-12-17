"""由原版文件和 build/patch/ 的输出生成差分补丁数据 build/delta/patch.bin。

    python tools/make_delta.py --orig "<原版文件根目录>" --version 1.0.0

--orig 指向一份原版文件（目录结构同游戏目录，至少含被替换的文件），
通常就是游戏目录；装过补丁的话用 install.py 留下的 zh-CN-backup/。

差分按对象做：序列化文件里内容没变的对象记成“从原文件第几字节复制多少”，
其余字节（文件头、对象表、改过的对象）原样存入。内容包先解压成数据流再按同样方式比较，
安装程序负责解压原包、拼出新数据流、重新按 LZ4 分块压缩。

patch.bin 结构：
    8 字节标记 PBDZHDP1
    4 字节小端整数 N，随后 N 字节 UTF-8 清单（每行 key=value，见 write_manifest）
    各文件的操作流，raw deflate 压缩，位置记在清单里

操作流（解压后，小端）：
    'C' int64 源偏移 int64 长度    从源数据复制
    'A' int64 长度 + 字节           写入新字节
    'E'                             结束
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import struct
import sys
import zlib
from pathlib import Path

import UnityPy
from UnityPy.files import BundleFile, SerializedFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pbd_assets as pa  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PATCH = ROOT / "build" / "patch"
OUT = ROOT / "build" / "delta" / "patch.bin"
APPID = 1359980
MIN_COPY = 64


class Ops:
    def __init__(self):
        self.buf = io.BytesIO()
        self.pending = None  # (src, len) 合并相邻复制
        self.copied = 0
        self.added = 0

    def copy(self, src: int, n: int):
        if n <= 0:
            return
        if self.pending and self.pending[0] + self.pending[1] == src:
            self.pending = (self.pending[0], self.pending[1] + n)
        else:
            self._flush()
            self.pending = (src, n)
        self.copied += n

    def add(self, data: bytes):
        if not data:
            return
        self._flush()
        self.buf.write(b"A" + struct.pack("<q", len(data)) + data)
        self.added += len(data)

    def _flush(self):
        if self.pending:
            self.buf.write(b"C" + struct.pack("<qq", *self.pending))
            self.pending = None

    def finish(self) -> bytes:
        self._flush()
        self.buf.write(b"E")
        return self.buf.getvalue()


def object_spans(sf: SerializedFile) -> dict[int, tuple[int, int]]:
    return {pid: (o.byte_start, o.byte_size) for pid, o in sf.objects.items()}


def diff_serialized(ops: Ops, src: bytes, src_base: int, src_spans, tgt: bytes, tgt_spans):
    """tgt 中与 src 同 path_id 且字节相同的对象记为复制，其余字节原样写入。"""
    pos = 0
    for pid, (start, size) in sorted(tgt_spans.items(), key=lambda kv: kv[1][0]):
        s = src_spans.get(pid)
        if s is None or s[1] != size or size < MIN_COPY:
            continue
        if src[s[0]:s[0] + size] != tgt[start:start + size]:
            continue
        ops.add(tgt[pos:start])
        ops.copy(src_base + s[0], size)
        pos = start + size
    ops.add(tgt[pos:])


def load_serialized(path: Path) -> tuple[bytes, SerializedFile]:
    data = path.read_bytes()
    env = UnityPy.load(data)
    return data, list(env.files.values())[0]


def bundle_nodes(path: Path):
    """返回 [(名称, 标志, 字节, SerializedFile 或 None)]，按数据流顺序。"""
    env = UnityPy.load(str(path))
    bf: BundleFile = list(env.files.values())[0]
    out = []
    for name, f in bf.files.items():
        if isinstance(f, SerializedFile):
            out.append((name, f.flags, bytes(f.reader.bytes), f))
        else:
            out.append((name, f.flags, bytes(f.bytes), None))
    return out


def bundle_header(path: Path) -> tuple[str, int, str, str]:
    with open(path, "rb") as f:
        head = f.read(64)
    parts = head.split(b"\0", 3)
    sig = parts[0].decode()
    fmt = struct.unpack(">I", head[len(sig) + 1:len(sig) + 5])[0]
    rest = head[len(sig) + 5:].split(b"\0", 2)
    return sig, fmt, rest[0].decode(), rest[1].decode()


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--orig", required=True)
    ap.add_argument("--version", required=True)
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    orig_root = Path(a.orig)
    inputs = json.loads((ROOT / "manifest" / "inputs.json").read_text(encoding="utf-8"))
    want = {f["path"]: f for f in inputs["files"]}
    buildid = inputs["build"].split()[-1]

    records = []
    payload = io.BytesIO()
    for tpath in sorted(p for p in PATCH.rglob("*") if p.is_file()):
        rel = tpath.relative_to(PATCH).as_posix()
        spath = orig_root / rel
        info = want.get(rel)
        if info is None:
            raise SystemExit(f"{rel} 不在 manifest/inputs.json 里")
        src_raw = spath.read_bytes()
        if sha(src_raw) != info["sha256"]:
            raise SystemExit(f"{spath} 不是支持版本的原版文件")
        ops = Ops()
        rec = {"path": rel, "src_sha": info["sha256"], "src_size": len(src_raw)}
        if tpath.suffix == ".bundle":
            src_nodes = bundle_nodes(spath)
            tgt_nodes = bundle_nodes(tpath)
            src_off, off = {}, 0
            for name, _fl, data, _sf in src_nodes:
                src_off[name] = off
                off += len(data)
            src_by = {n[0]: n for n in src_nodes}
            h = hashlib.sha256()
            nodes, off = [], 0
            for name, fl, data, sf in tgt_nodes:
                sname, _sfl, sdata, ssf = src_by[name]
                if data == sdata:
                    ops.copy(src_off[name], len(data))
                elif sf is not None and ssf is not None:
                    diff_serialized(ops, sdata, src_off[name], object_spans(ssf), data, object_spans(sf))
                else:
                    ops.add(data)
                h.update(data)
                nodes.append((name, off, len(data), fl))
                off += len(data)
            sig, fmt, v1, v2 = bundle_header(spath)
            rec.update(kind="bundle", dst_sha=h.hexdigest(), dst_size=off, nodes=nodes,
                       header=f"{sig}|{fmt}|{v1}|{v2}")
            del src_nodes, tgt_nodes
        else:
            tgt_raw = tpath.read_bytes()
            try:
                _, ssf = load_serialized(spath)
                _, tsf = load_serialized(tpath)
                diff_serialized(ops, src_raw, 0, object_spans(ssf), tgt_raw, object_spans(tsf))
            except Exception:
                ops = Ops()
                ops.add(tgt_raw)
            rec.update(kind="file", dst_sha=sha(tgt_raw), dst_size=len(tgt_raw))
        raw = ops.finish()
        comp = zlib.compressobj(9, zlib.DEFLATED, -15)
        cdata = comp.compress(raw) + comp.flush()
        rec.update(ops_off=payload.tell(), ops_len=len(cdata))
        payload.write(cdata)
        records.append(rec)
        print(f"{rel}: 复制 {ops.copied / 2**20:.1f} MiB，新增 {ops.added / 2**20:.1f} MiB，压缩后 {len(cdata) / 2**20:.2f} MiB")

    lines = [f"version={a.version}", f"appid={APPID}", f"buildid={buildid}"]
    for r in records:
        lines += ["file", f"path={r['path']}", f"kind={r['kind']}", f"src_sha={r['src_sha']}",
                  f"src_size={r['src_size']}", f"dst_sha={r['dst_sha']}", f"dst_size={r['dst_size']}",
                  f"ops_off={r['ops_off']}", f"ops_len={r['ops_len']}"]
        if r["kind"] == "bundle":
            lines.append(f"header={r['header']}")
            lines += [f"node={n}|{o}|{s}|{fl}" for n, o, s, fl in r["nodes"]]
        lines.append("end")
    man = ("\n".join(lines) + "\n").encode("utf-8")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "wb") as f:
        f.write(b"PBDZHDP1" + struct.pack("<i", len(man)) + man + payload.getvalue())
    print(f"完成: {out} ({out.stat().st_size / 2**20:.1f} MiB)")


if __name__ == "__main__":
    main()
