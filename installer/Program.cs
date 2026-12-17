using System;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;

namespace PbdZh
{
    static class Program
    {
        [DllImport("kernel32.dll")] static extern bool AttachConsole(int pid);

        [STAThread]
        static int Main(string[] args)
        {
            PatchData patch;
            try { patch = PatchData.LoadEmbedded(); }
            catch (Exception ex)
            {
                MessageBox.Show("安装程序已损坏，请重新下载。\n" + ex.Message, "汉化补丁");
                return 2;
            }

            // 开发用：把差分应用到另一个目录，不动游戏
            if (args.Length == 3 && args[0] == "--apply")
            {
                AttachConsole(-1);
                var sw = Stopwatch.StartNew();
                try
                {
                    int last = -1;
                    patch.Apply(args[1], args[2], (p, msg) =>
                    {
                        int pc = (int)(p * 100);
                        if (pc / 10 != last / 10) { Console.WriteLine("{0,3}% {1}", pc, msg); last = pc; }
                    });
                    Console.WriteLine("完成，用时 {0:F1} 秒", sw.Elapsed.TotalSeconds);
                    return 0;
                }
                catch (Exception ex) { Console.WriteLine("失败: " + ex); return 1; }
            }
            if (args.Length == 2 && args[0] == "--check")
            {
                AttachConsole(-1);
                string detail;
                var st = patch.Check(args[1], p => { }, out detail);
                Console.WriteLine(st + " " + detail);
                return 0;
            }

            var app = new Application { ShutdownMode = ShutdownMode.OnMainWindowClose };
            if (args.Length == 3 && args[0] == "--screenshot")
            {
                var w = new MainWindow(patch, MainWindow.FakeDir) { Left = -3000, Top = 0, WindowStartupLocation = WindowStartupLocation.Manual, ShowInTaskbar = false };
                w.ContentRendered += (s, e) =>
                {
                    w.FakeState(args[2]);
                    var timer = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(900) };
                    timer.Tick += (s2, e2) =>
                    {
                        timer.Stop();
                        var el = (FrameworkElement)w.Content;
                        var bmp = new RenderTargetBitmap((int)((el.ActualWidth + 32) * 2), (int)((el.ActualHeight + 32) * 2), 192, 192, PixelFormats.Pbgra32);
                        bmp.Render(el);
                        var enc = new PngBitmapEncoder();
                        enc.Frames.Add(BitmapFrame.Create(bmp));
                        using (var f = File.Create(args[1])) enc.Save(f);
                        w.Close();
                    };
                    timer.Start();
                };
                app.Run(w);
                return 0;
            }

            string dir = null;
            if (args.Length == 2 && args[0] == "--dir") dir = args[1];
            app.Run(new MainWindow(patch, dir));
            return 0;
        }
    }
}
