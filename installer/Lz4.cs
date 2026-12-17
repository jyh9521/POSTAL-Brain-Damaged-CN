using System;

namespace PbdZh
{
    /// <summary>LZ4 块格式的解压和压缩（贪心匹配，够用且不依赖第三方库）。</summary>
    static class Lz4
    {
        public static void Decompress(byte[] src, int srcOff, int srcLen, byte[] dst, int dstLen)
        {
            int ip = srcOff, iend = srcOff + srcLen, op = 0;
            while (ip < iend)
            {
                int token = src[ip++];
                int lit = token >> 4;
                if (lit == 15)
                {
                    int b;
                    do { b = src[ip++]; lit += b; } while (b == 255);
                }
                if (op + lit > dstLen || ip + lit > iend) throw new InvalidOperationException("LZ4 数据损坏");
                Buffer.BlockCopy(src, ip, dst, op, lit);
                ip += lit; op += lit;
                if (ip >= iend) break;
                int offset = src[ip] | (src[ip + 1] << 8);
                ip += 2;
                int mlen = token & 15;
                if (mlen == 15)
                {
                    int b;
                    do { b = src[ip++]; mlen += b; } while (b == 255);
                }
                mlen += 4;
                int m = op - offset;
                if (offset == 0 || m < 0 || op + mlen > dstLen) throw new InvalidOperationException("LZ4 数据损坏");
                if (offset >= mlen)
                {
                    Buffer.BlockCopy(dst, m, dst, op, mlen);
                    op += mlen;
                }
                else
                {
                    for (int i = 0; i < mlen; i++) dst[op++] = dst[m++];
                }
            }
            if (op != dstLen) throw new InvalidOperationException("LZ4 解压长度不符");
        }

        const int HashLog = 16;
        [ThreadStatic] static int[] table;

        public static int MaxCompressed(int n) { return n + n / 255 + 16; }

        static uint Read32(byte[] b, int i) { return (uint)(b[i] | (b[i + 1] << 8) | (b[i + 2] << 16) | (b[i + 3] << 24)); }
        static int Hash(uint v) { return (int)((v * 2654435761u) >> (32 - HashLog)); }

        /// <summary>压缩 src[0..n) 到 dst，返回压缩后长度。</summary>
        public static int Compress(byte[] src, int n, byte[] dst)
        {
            if (table == null) table = new int[1 << HashLog];
            Array.Clear(table, 0, table.Length);
            int op = 0, anchor = 0, ip = 0;
            int limit = n - 12, matchLimit = n - 5;
            if (n >= 13)
            {
                int searches = 0;
                while (ip < limit)
                {
                    uint seq = Read32(src, ip);
                    int h = Hash(seq);
                    int r = table[h] - 1;
                    table[h] = ip + 1;
                    if (r >= 0 && ip - r <= 65535 && Read32(src, r) == seq)
                    {
                        while (ip > anchor && r > 0 && src[ip - 1] == src[r - 1]) { ip--; r--; }
                        int len = 4;
                        while (ip + len < matchLimit && src[ip + len] == src[r + len]) len++;
                        op = Sequence(src, anchor, ip - anchor, ip - r, len, dst, op);
                        ip += len;
                        anchor = ip;
                        if (ip - 2 >= 0 && ip - 2 < limit) table[Hash(Read32(src, ip - 2))] = ip - 2 + 1;
                        searches = 0;
                    }
                    else
                    {
                        searches++;
                        ip += 1 + (searches >> 6);
                    }
                }
            }
            return Last(src, anchor, n - anchor, dst, op);
        }

        static int WriteLen(byte[] dst, int op, int len)
        {
            while (len >= 255) { dst[op++] = 255; len -= 255; }
            dst[op++] = (byte)len;
            return op;
        }

        static int Sequence(byte[] src, int litStart, int lit, int offset, int mlen, byte[] dst, int op)
        {
            int ml = mlen - 4;
            dst[op++] = (byte)(((lit >= 15 ? 15 : lit) << 4) | (ml >= 15 ? 15 : ml));
            if (lit >= 15) op = WriteLen(dst, op, lit - 15);
            Buffer.BlockCopy(src, litStart, dst, op, lit);
            op += lit;
            dst[op++] = (byte)offset;
            dst[op++] = (byte)(offset >> 8);
            if (ml >= 15) op = WriteLen(dst, op, ml - 15);
            return op;
        }

        static int Last(byte[] src, int litStart, int lit, byte[] dst, int op)
        {
            dst[op++] = (byte)((lit >= 15 ? 15 : lit) << 4);
            if (lit >= 15) op = WriteLen(dst, op, lit - 15);
            Buffer.BlockCopy(src, litStart, dst, op, lit);
            return op + lit;
        }
    }
}
