using System;
using System.Collections.Generic;
using System.IO;
using System.Text;

namespace PbdZh
{
    static class BE
    {
        public static uint U32(byte[] b, int i) { return (uint)((b[i] << 24) | (b[i + 1] << 16) | (b[i + 2] << 8) | b[i + 3]); }
        public static ushort U16(byte[] b, int i) { return (ushort)((b[i] << 8) | b[i + 1]); }
        public static long I64(byte[] b, int i) { return ((long)U32(b, i) << 32) | U32(b, i + 4); }
        public static void Put(Stream s, uint v) { s.WriteByte((byte)(v >> 24)); s.WriteByte((byte)(v >> 16)); s.WriteByte((byte)(v >> 8)); s.WriteByte((byte)v); }
        public static void Put(Stream s, ushort v) { s.WriteByte((byte)(v >> 8)); s.WriteByte((byte)v); }
        public static void Put(Stream s, long v) { Put(s, (uint)(v >> 32)); Put(s, (uint)v); }
        public static string CStr(Stream s)
        {
            var sb = new List<byte>();
            int c;
            while ((c = s.ReadByte()) > 0) sb.Add((byte)c);
            return Encoding.UTF8.GetString(sb.ToArray());
        }
    }

    /// <summary>以只读、随机访问的方式读取 UnityFS 包解压后的数据流。</summary>
    sealed class BundleSource : IDisposable
    {
        readonly FileStream fs;
        readonly long dataStart;
        readonly uint[] usz, csz;
        readonly ushort[] bflag;
        readonly long[] uoff, coff;
        public readonly long Length;
        // 小缓存：差分里的复制基本按顺序进行
        readonly int[] cacheIdx = { -1, -1, -1, -1 };
        readonly byte[][] cacheData = new byte[4][];
        int cacheNext;
        byte[] cbuf = new byte[0];

        public BundleSource(string path)
        {
            fs = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 16);
            string sig = BE.CStr(fs);
            if (sig != "UnityFS") throw new InvalidDataException("不是 UnityFS 包");
            var h = new byte[4];
            fs.Read(h, 0, 4);
            uint fmt = BE.U32(h, 0);
            BE.CStr(fs); BE.CStr(fs);
            var hb = new byte[20];
            fs.Read(hb, 0, 20);
            long size = BE.I64(hb, 0);
            uint infoC = BE.U32(hb, 8), infoU = BE.U32(hb, 12), flags = BE.U32(hb, 16);
            if (fmt >= 7) fs.Position = (fs.Position + 15) / 16 * 16;
            var info = new byte[infoC];
            long afterHeader = fs.Position;
            if ((flags & 0x80) != 0) fs.Position = fs.Length - infoC;
            ReadFull(info, (int)infoC);
            if ((flags & 0x80) != 0) fs.Position = afterHeader;
            byte[] raw = info;
            if ((flags & 0x3F) != 0)
            {
                if ((flags & 0x3F) != 2 && (flags & 0x3F) != 3) throw new InvalidDataException("不支持的压缩方式");
                raw = new byte[infoU];
                Lz4.Decompress(info, 0, (int)infoC, raw, (int)infoU);
            }
            if ((flags & 0x200) != 0) fs.Position = (fs.Position + 15) / 16 * 16;
            dataStart = fs.Position;
            int n = (int)BE.U32(raw, 16);
            usz = new uint[n]; csz = new uint[n]; bflag = new ushort[n]; uoff = new long[n]; coff = new long[n];
            int p = 20;
            long u = 0, c = 0;
            for (int i = 0; i < n; i++)
            {
                usz[i] = BE.U32(raw, p); csz[i] = BE.U32(raw, p + 4); bflag[i] = BE.U16(raw, p + 8);
                p += 10;
                uoff[i] = u; coff[i] = c;
                u += usz[i]; c += csz[i];
            }
            Length = u;
        }

        void ReadFull(byte[] b, int n)
        {
            int got = 0;
            while (got < n)
            {
                int r = fs.Read(b, got, n - got);
                if (r <= 0) throw new EndOfStreamException();
                got += r;
            }
        }

        byte[] Block(int i)
        {
            for (int k = 0; k < 4; k++) if (cacheIdx[k] == i) return cacheData[k];
            int slot = cacheNext; cacheNext = (cacheNext + 1) & 3;
            if (cacheData[slot] == null || cacheData[slot].Length < usz[i]) cacheData[slot] = new byte[usz[i]];
            fs.Position = dataStart + coff[i];
            int comp = bflag[i] & 0x3F;
            if (comp == 0)
            {
                ReadFull(cacheData[slot], (int)usz[i]);
            }
            else if (comp == 2 || comp == 3)
            {
                if (cbuf.Length < csz[i]) cbuf = new byte[csz[i]];
                ReadFull(cbuf, (int)csz[i]);
                Lz4.Decompress(cbuf, 0, (int)csz[i], cacheData[slot], (int)usz[i]);
            }
            else throw new InvalidDataException("不支持的块压缩方式");
            cacheIdx[slot] = i;
            return cacheData[slot];
        }

        int FindBlock(long off)
        {
            int lo = 0, hi = uoff.Length - 1;
            while (lo < hi)
            {
                int mid = (lo + hi + 1) / 2;
                if (uoff[mid] <= off) lo = mid; else hi = mid - 1;
            }
            return lo;
        }

        /// <summary>把数据流 [off, off+len) 依次交给 sink。</summary>
        public void Copy(long off, long len, Action<byte[], int, int> sink)
        {
            if (off < 0 || off + len > Length) throw new InvalidDataException("复制范围超出原包");
            int i = FindBlock(off);
            while (len > 0)
            {
                byte[] b = Block(i);
                int start = (int)(off - uoff[i]);
                int n = (int)Math.Min(len, usz[i] - start);
                sink(b, start, n);
                off += n; len -= n; i++;
            }
        }

        public void Dispose() { fs.Dispose(); }
    }

    sealed class BundleNode
    {
        public string Name; public long Offset; public long Size; public uint Flags;
    }

    /// <summary>边写边按 128 KiB 分块做 LZ4 压缩，最后把块表和目录写在文件末尾。</summary>
    sealed class BundleSink : IDisposable
    {
        const int Chunk = 0x20000;
        readonly FileStream fs;
        readonly byte[] chunk = new byte[Chunk];
        readonly byte[] comp = new byte[Lz4.MaxCompressed(Chunk)];
        int fill;
        readonly List<uint> bu = new List<uint>(), bc = new List<uint>();
        readonly List<ushort> bf = new List<ushort>();
        readonly long headerPos;
        readonly string sig, v1, v2;
        readonly uint fmt;

        public BundleSink(string path, string sig, uint fmt, string v1, string v2)
        {
            this.sig = sig; this.fmt = fmt; this.v1 = v1; this.v2 = v2;
            fs = new FileStream(path, FileMode.Create, FileAccess.ReadWrite, FileShare.None, 1 << 16);
            WriteStr(sig); BE.Put(fs, fmt); WriteStr(v1); WriteStr(v2);
            headerPos = fs.Position;
            fs.Write(new byte[20], 0, 20);
            if (fmt >= 7) while (fs.Position % 16 != 0) fs.WriteByte(0);
        }

        void WriteStr(string s) { var b = Encoding.UTF8.GetBytes(s); fs.Write(b, 0, b.Length); fs.WriteByte(0); }

        public void Write(byte[] b, int off, int n)
        {
            while (n > 0)
            {
                int k = Math.Min(n, Chunk - fill);
                Buffer.BlockCopy(b, off, chunk, fill, k);
                fill += k; off += k; n -= k;
                if (fill == Chunk) FlushChunk();
            }
        }

        void FlushChunk()
        {
            if (fill == 0) return;
            int c = Lz4.Compress(chunk, fill, comp);
            if (c < fill)
            {
                fs.Write(comp, 0, c);
                bu.Add((uint)fill); bc.Add((uint)c); bf.Add(2);
            }
            else
            {
                fs.Write(chunk, 0, fill);
                bu.Add((uint)fill); bc.Add((uint)fill); bf.Add(0);
            }
            fill = 0;
        }

        public void Finish(IList<BundleNode> nodes)
        {
            FlushChunk();
            var info = new MemoryStream();
            info.Write(new byte[16], 0, 16);
            BE.Put(info, (uint)bu.Count);
            for (int i = 0; i < bu.Count; i++) { BE.Put(info, bu[i]); BE.Put(info, bc[i]); BE.Put(info, bf[i]); }
            BE.Put(info, (uint)nodes.Count);
            foreach (var nd in nodes)
            {
                BE.Put(info, nd.Offset); BE.Put(info, nd.Size); BE.Put(info, nd.Flags);
                var nb = Encoding.UTF8.GetBytes(nd.Name);
                info.Write(nb, 0, nb.Length); info.WriteByte(0);
            }
            byte[] raw = info.ToArray();
            byte[] ci = new byte[Lz4.MaxCompressed(raw.Length)];
            int cl = Lz4.Compress(raw, raw.Length, ci);
            fs.Write(ci, 0, cl);
            long total = fs.Position;
            fs.Position = headerPos;
            BE.Put(fs, total);
            BE.Put(fs, (uint)cl);
            BE.Put(fs, (uint)raw.Length);
            BE.Put(fs, (uint)0xC2); // LZ4 块信息，块信息在文件末尾，带目录
            fs.Flush(true);
        }

        public void Dispose() { fs.Dispose(); }
    }
}
