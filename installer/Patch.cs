using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;

namespace PbdZh
{
    sealed class PatchFile
    {
        public string Path, Kind, SrcSha, DstSha, Header;
        public long SrcSize, DstSize, OpsOff, OpsLen;
        public List<BundleNode> Nodes = new List<BundleNode>();
    }

    enum GameState { Original, Installed, Mismatch, Missing }

    sealed class PatchData
    {
        public string Version, BuildId;
        public int AppId;
        public List<PatchFile> Files = new List<PatchFile>();
        byte[] payload;
        public const string Marker = "zh-CN-patch.txt";

        public static PatchData LoadEmbedded()
        {
            using (var s = Assembly.GetExecutingAssembly().GetManifestResourceStream("patch.bin"))
            {
                var ms = new MemoryStream();
                s.CopyTo(ms);
                return Parse(ms.ToArray());
            }
        }

        public static PatchData Parse(byte[] all)
        {
            if (Encoding.ASCII.GetString(all, 0, 8) != "PBDZHDP1") throw new InvalidDataException("补丁数据损坏");
            int n = BitConverter.ToInt32(all, 8);
            var p = new PatchData();
            string man = Encoding.UTF8.GetString(all, 12, n);
            p.payload = new byte[all.Length - 12 - n];
            Buffer.BlockCopy(all, 12 + n, p.payload, 0, p.payload.Length);
            PatchFile cur = null;
            foreach (var line in man.Split('\n'))
            {
                if (line.Length == 0) continue;
                if (line == "file") { cur = new PatchFile(); continue; }
                if (line == "end") { p.Files.Add(cur); cur = null; continue; }
                int eq = line.IndexOf('=');
                string k = line.Substring(0, eq), v = line.Substring(eq + 1);
                if (cur == null)
                {
                    if (k == "version") p.Version = v;
                    else if (k == "buildid") p.BuildId = v;
                    else if (k == "appid") p.AppId = int.Parse(v);
                    continue;
                }
                switch (k)
                {
                    case "path": cur.Path = v; break;
                    case "kind": cur.Kind = v; break;
                    case "src_sha": cur.SrcSha = v; break;
                    case "dst_sha": cur.DstSha = v; break;
                    case "src_size": cur.SrcSize = long.Parse(v); break;
                    case "dst_size": cur.DstSize = long.Parse(v); break;
                    case "ops_off": cur.OpsOff = long.Parse(v); break;
                    case "ops_len": cur.OpsLen = long.Parse(v); break;
                    case "header": cur.Header = v; break;
                    case "node":
                        var f = v.Split('|');
                        cur.Nodes.Add(new BundleNode { Name = f[0], Offset = long.Parse(f[1]), Size = long.Parse(f[2]), Flags = uint.Parse(f[3]) });
                        break;
                }
            }
            return p;
        }

        /// <summary>补丁里的中文字体都是 SIL OFL 1.1，随补丁附上许可全文。</summary>
        static void WriteLicenses(string dir)
        {
            try
            {
                var asm = Assembly.GetExecutingAssembly();
                foreach (var name in asm.GetManifestResourceNames())
                {
                    if (!name.StartsWith("lic/")) continue;
                    Directory.CreateDirectory(dir);
                    using (var s = asm.GetManifestResourceStream(name))
                    using (var f = File.Create(System.IO.Path.Combine(dir, name.Substring(4))))
                        s.CopyTo(f);
                }
            }
            catch { }
        }

        public long TotalSrc { get { long t = 0; foreach (var f in Files) t += f.SrcSize; return t; } }
        public long TotalDst { get { long t = 0; foreach (var f in Files) t += f.DstSize; return t; } }

        static string Local(string root, string rel) { return System.IO.Path.Combine(root, rel.Replace('/', '\\')); }

        public static string Hex(byte[] h)
        {
            var sb = new StringBuilder(h.Length * 2);
            foreach (var b in h) sb.Append(b.ToString("x2"));
            return sb.ToString();
        }

        static string HashFile(string path, Action<long> progress)
        {
            using (var sha = SHA256.Create())
            using (var fs = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 20))
            {
                var buf = new byte[1 << 20];
                int r;
                while ((r = fs.Read(buf, 0, buf.Length)) > 0)
                {
                    sha.TransformBlock(buf, 0, r, null, 0);
                    progress(r);
                }
                sha.TransformFinalBlock(buf, 0, 0);
                return Hex(sha.Hash);
            }
        }

        /// <summary>检查游戏目录里的文件是原版、已装汉化还是对不上。progress 参数为 0..1。</summary>
        public GameState Check(string root, Action<double> progress, out string detail)
        {
            detail = "";
            long total = 0, done = 0;
            foreach (var f in Files)
            {
                var path = Local(root, f.Path);
                if (!File.Exists(path)) { detail = "缺少文件 " + f.Path; return GameState.Missing; }
                total += new FileInfo(path).Length;
            }
            bool allSrc = true, allDst = true;
            foreach (var f in Files)
            {
                var path = Local(root, f.Path);
                long len = new FileInfo(path).Length;
                bool maybeSrc = len == f.SrcSize, maybeDst = f.Kind == "file" ? len == f.DstSize : true;
                string h = null;
                if (maybeSrc || maybeDst)
                    h = HashFile(path, n => { done += n; progress((double)done / total); });
                else
                    done += len;
                progress((double)done / total);
                if (h != f.SrcSha) allSrc = false;
                if (f.Kind == "file" && h != f.DstSha) allDst = false;
                if (!allSrc && !allDst) { detail = f.Path; return GameState.Mismatch; }
            }
            if (allSrc) return GameState.Original;
            return GameState.Installed;
        }

        Stream Ops(PatchFile f)
        {
            return new BufferedStream(new DeflateStream(new MemoryStream(payload, (int)f.OpsOff, (int)f.OpsLen), CompressionMode.Decompress), 1 << 16);
        }

        static void ReadExact(Stream s, byte[] b, int n)
        {
            int got = 0;
            while (got < n)
            {
                int r = s.Read(b, got, n - got);
                if (r <= 0) throw new EndOfStreamException("补丁数据不完整");
                got += r;
            }
        }

        /// <summary>按操作流生成目标数据。copy(src, len, sink) 负责从原数据取字节。</summary>
        void Run(PatchFile f, Action<long, long, Action<byte[], int, int>> copy, Action<byte[], int, int> sink)
        {
            using (var ops = Ops(f))
            {
                var hdr = new byte[16];
                var buf = new byte[1 << 20];
                while (true)
                {
                    int t = ops.ReadByte();
                    if (t == 'E') break;
                    if (t == 'C')
                    {
                        ReadExact(ops, hdr, 16);
                        copy(BitConverter.ToInt64(hdr, 0), BitConverter.ToInt64(hdr, 8), sink);
                    }
                    else if (t == 'A')
                    {
                        ReadExact(ops, hdr, 8);
                        long n = BitConverter.ToInt64(hdr, 0);
                        while (n > 0)
                        {
                            int k = (int)Math.Min(n, buf.Length);
                            ReadExact(ops, buf, k);
                            sink(buf, 0, k);
                            n -= k;
                        }
                    }
                    else throw new InvalidDataException("补丁数据损坏");
                }
            }
        }

        /// <summary>
        /// 从 srcRoot 的原版文件生成汉化文件到 dstRoot。先全部写成 .zhcn-new 并校验，
        /// 全部通过后才替换。srcRoot 和 dstRoot 可以相同（就地安装）。
        /// </summary>
        public void Apply(string srcRoot, string dstRoot, Action<double, string> progress)
        {
            long total = TotalDst, done = 0;
            var temps = new List<KeyValuePair<string, string>>();
            try
            {
                foreach (var f in Files)
                {
                    string src = Local(srcRoot, f.Path), dst = Local(dstRoot, f.Path), tmp = dst + ".zhcn-new";
                    Directory.CreateDirectory(System.IO.Path.GetDirectoryName(dst));
                    string name = (f.Kind == "bundle" ? "内容包" : System.IO.Path.GetFileName(f.Path)) + "（" + (Files.IndexOf(f) + 1) + "/" + Files.Count + "）";
                    progress((double)done / total, "正在生成 " + name);
                    using (var sha = SHA256.Create())
                    {
                        long fileDone = 0;
                        Action<byte[], int, int> count = (b, o, n) =>
                        {
                            sha.TransformBlock(b, o, n, null, 0);
                            fileDone += n;
                            if ((fileDone & 0xFFFFFF) < n) progress((double)(done + fileDone) / total, "正在生成 " + name);
                        };
                        if (f.Kind == "bundle")
                        {
                            var h = f.Header.Split('|');
                            using (var bs = new BundleSource(src))
                            using (var sink = new BundleSink(tmp, h[0], uint.Parse(h[1]), h[2], h[3]))
                            {
                                Run(f, (o, l, s) => bs.Copy(o, l, s), (b, o, n) => { count(b, o, n); sink.Write(b, o, n); });
                                sink.Finish(f.Nodes);
                            }
                        }
                        else
                        {
                            using (var input = new FileStream(src, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 16))
                            using (var output = new FileStream(tmp, FileMode.Create, FileAccess.Write, FileShare.None, 1 << 20))
                            {
                                var buf = new byte[1 << 20];
                                Run(f, (o, l, s) =>
                                {
                                    input.Position = o;
                                    while (l > 0)
                                    {
                                        int k = input.Read(buf, 0, (int)Math.Min(l, buf.Length));
                                        if (k <= 0) throw new EndOfStreamException("原版文件长度不对");
                                        s(buf, 0, k);
                                        l -= k;
                                    }
                                }, (b, o, n) => { count(b, o, n); output.Write(b, o, n); });
                                output.Flush(true);
                            }
                        }
                        sha.TransformFinalBlock(new byte[0], 0, 0);
                        temps.Add(new KeyValuePair<string, string>(tmp, dst));
                        if (Hex(sha.Hash) != f.DstSha || fileDone != f.DstSize)
                            throw new InvalidDataException(name + " 生成结果校验失败");
                        done += f.DstSize;
                    }
                }
                progress(1, "正在替换文件");
                foreach (var kv in temps)
                {
                    if (File.Exists(kv.Value)) File.Delete(kv.Value);
                    File.Move(kv.Key, kv.Value);
                }
                temps.Clear();
                File.WriteAllText(System.IO.Path.Combine(dstRoot, Marker),
                    "POSTAL: Brain Damaged 简体中文汉化补丁 v" + Version + "\r\n安装时间 " + DateTime.Now.ToString("yyyy-MM-dd HH:mm") +
                    "\r\n卸载：在 Steam 里对游戏“验证游戏文件的完整性”。\r\n", new UTF8Encoding(true));
                WriteLicenses(System.IO.Path.Combine(dstRoot, "zh-CN-licenses"));
            }
            finally
            {
                foreach (var kv in temps)
                    try { if (File.Exists(kv.Key)) File.Delete(kv.Key); } catch { }
            }
        }
    }
}
