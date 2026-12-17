using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Threading;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Documents;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Imaging;

namespace PbdZh
{
    class MainWindow : Window
    {
        const string GlyphFolder = "\uE8B7", GlyphGame = "\uE7FC", GlyphGlobe = "\uE774", GlyphCheck = "\uE73E",
            GlyphWarn = "\uE7BA", GlyphSearch = "\uE721", GlyphDownload = "\uE896", GlyphPlay = "\uE768",
            GlyphShield = "\uEA18", GlyphClose = "\uE8BB", GlyphMin = "\uE921", GlyphDone = "\uE930";

        public const string FakeDir = "<preview>";
        readonly PatchData patch;
        GameLocation game;
        GameState state = GameState.Missing;
        bool busy, installed;

        TextBlock pathText, buildText, statusText, patchText, title, subtitle;
        StatusChip buildChip, patchChip;
        M3Button changeBtn, mainBtn, uninstallBtn;
        WavyProgress progress;
        enum MainAction { Install, Browse, Elevate, Launch, None }
        MainAction action = MainAction.None;

        public MainWindow(PatchData patch, string presetDir)
        {
            this.patch = patch;
            Title = "POSTAL: Brain Damaged 简体中文汉化补丁";
            Width = 880; Height = 560;
            WindowStyle = WindowStyle.None;
            AllowsTransparency = true;
            Background = Brushes.Transparent;
            ResizeMode = ResizeMode.NoResize;
            WindowStartupLocation = WindowStartupLocation.CenterScreen;
            UseLayoutRounding = true;
            TextOptions.SetTextFormattingMode(this, TextFormattingMode.Display);
            try { Icon = LoadImage("icon.png"); } catch { }
            Content = Build();
            if (presetDir != FakeDir) Loaded += (s, e) => Detect(presetDir);
        }

        public static BitmapImage LoadImage(string name)
        {
            var bi = new BitmapImage();
            using (var s = Assembly.GetExecutingAssembly().GetManifestResourceStream(name))
            {
                bi.BeginInit();
                bi.CacheOption = BitmapCacheOption.OnLoad;
                bi.StreamSource = s;
                bi.EndInit();
            }
            bi.Freeze();
            return bi;
        }

        UIElement Build()
        {
            var root = new Border
            {
                CornerRadius = new CornerRadius(28),
                Background = M3.Surface,
                Margin = new Thickness(16),
                Effect = Fx.Shadow(24, 6, 0.55),
            };
            root.MouseLeftButtonDown += (s, e) => { if (e.ButtonState == MouseButtonState.Pressed) DragMove(); };
            var grid = new Grid { Margin = new Thickness(12) };
            grid.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(340) });
            grid.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
            root.Child = grid;

            // 左侧：汉化 Logo
            var hero = new Border { CornerRadius = new CornerRadius(22), ClipToBounds = true };
            var glow = new RadialGradientBrush { GradientOrigin = new Point(0.5, 0.42), Center = new Point(0.5, 0.42), RadiusX = 0.75, RadiusY = 0.6 };
            glow.GradientStops.Add(new GradientStop(M3.C(0x6E1028), 0));
            glow.GradientStops.Add(new GradientStop(M3.C(0x2E1519), 0.6));
            glow.GradientStops.Add(new GradientStop(M3.C(0x22191B), 1));
            hero.Background = glow;
            var heroGrid = new Grid();
            heroGrid.RowDefinitions.Add(new RowDefinition { Height = new GridLength(1, GridUnitType.Star) });
            heroGrid.RowDefinitions.Add(new RowDefinition { Height = GridLength.Auto });
            var logo = new Image { Stretch = Stretch.Uniform, Margin = new Thickness(6, 18, 6, 0) };
            try { logo.Source = LoadImage("logo.png"); } catch { }
            RenderOptions.SetBitmapScalingMode(logo, BitmapScalingMode.HighQuality);
            heroGrid.Children.Add(logo);
            var tag = new StackPanel { Margin = new Thickness(24, 0, 24, 26) };
            var tagLine = M3.Label("简体中文汉化补丁", 22, M3.OnSurface, FontWeights.Bold);
            tagLine.FontFamily = M3.Display;
            tag.Children.Add(tagLine);
            var ver = new Border
            {
                Background = M3.PrimaryContainer, CornerRadius = new CornerRadius(12), Padding = new Thickness(12, 4, 12, 5),
                HorizontalAlignment = HorizontalAlignment.Left, Margin = new Thickness(0, 10, 0, 0),
                Child = M3.Label("v" + patch.Version + " · 差分安装", 13, M3.OnPrimaryContainer, FontWeights.SemiBold),
            };
            tag.Children.Add(ver);
            Grid.SetRow(tag, 1);
            heroGrid.Children.Add(tag);
            hero.Child = heroGrid;
            grid.Children.Add(hero);

            // 右侧
            var right = new Grid { Margin = new Thickness(28, 0, 8, 0) };
            Grid.SetColumn(right, 1);
            grid.Children.Add(right);
            for (int i = 0; i < 6; i++) right.RowDefinitions.Add(new RowDefinition { Height = GridLength.Auto });
            right.RowDefinitions[4].Height = new GridLength(1, GridUnitType.Star);

            var bar = new StackPanel { Orientation = Orientation.Horizontal, HorizontalAlignment = HorizontalAlignment.Right, Margin = new Thickness(0, 0, -8, 0) };
            var minBtn = new M3Button(M3Button.Kind.Icon, null, GlyphMin, 40);
            minBtn.Click += (s, e) => WindowState = WindowState.Minimized;
            var closeBtn = new M3Button(M3Button.Kind.Icon, null, GlyphClose, 40);
            closeBtn.Click += (s, e) => { if (!busy) Close(); };
            bar.Children.Add(minBtn);
            bar.Children.Add(closeBtn);
            right.Children.Add(bar);

            var head = new StackPanel { Margin = new Thickness(0, 0, 0, 22) };
            title = M3.Label("POSTAL: Brain Damaged", 32, M3.OnSurface, FontWeights.Bold);
            title.FontFamily = M3.Display;
            subtitle = M3.Label("自动找到游戏、核对版本，确认无误后一键安装", 14, M3.OnSurfaceVariant, FontWeights.Normal);
            subtitle.Margin = new Thickness(0, 6, 0, 0);
            head.Children.Add(title);
            head.Children.Add(subtitle);
            Grid.SetRow(head, 1);
            right.Children.Add(head);

            var card = new Border { Background = M3.SurfaceContainer, CornerRadius = new CornerRadius(24), Padding = new Thickness(8) };
            var list = new StackPanel();
            changeBtn = new M3Button(M3Button.Kind.Tonal, "更改", null, 36);
            changeBtn.Click += (s, e) => Browse();
            buildChip = new StatusChip();
            patchChip = new StatusChip();
            list.Children.Add(Row(GlyphFolder, "游戏目录", out pathText, changeBtn));
            list.Children.Add(Row(GlyphGame, "游戏版本", out buildText, buildChip));
            list.Children.Add(Row(GlyphGlobe, "汉化状态", out patchText, patchChip));
            card.Child = list;
            Grid.SetRow(card, 2);
            right.Children.Add(card);

            var prog = new StackPanel { Margin = new Thickness(4, 26, 4, 0) };
            progress = new WavyProgress();
            statusText = M3.Label("", 13, M3.OnSurfaceVariant, FontWeights.Normal);
            statusText.TextTrimming = TextTrimming.None;
            statusText.TextWrapping = TextWrapping.Wrap;
            statusText.Margin = new Thickness(0, 10, 0, 0);
            prog.Children.Add(progress);
            prog.Children.Add(statusText);
            Grid.SetRow(prog, 3);
            right.Children.Add(prog);

            var foot = new Grid { Margin = new Thickness(0, 0, 0, 2) };
            foot.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
            foot.ColumnDefinitions.Add(new ColumnDefinition { Width = GridLength.Auto });
            var credit = new TextBlock { FontFamily = M3.Text, FontSize = 13, Foreground = M3.OnSurfaceVariant, VerticalAlignment = VerticalAlignment.Bottom, Margin = new Thickness(4, 0, 0, 6) };
            credit.Inlines.Add(new Run("伯翎飞云") { FontWeight = FontWeights.SemiBold, Foreground = M3.OnSurface });
            credit.Inlines.Add(new Run("  ·  "));
            var link = new Hyperlink(new Run("blog.blfy.cc")) { NavigateUri = new Uri("https://blog.blfy.cc/"), Foreground = M3.Primary, TextDecorations = null, Cursor = Cursors.Hand };
            link.RequestNavigate += (s, e) => { Open(e.Uri.AbsoluteUri); e.Handled = true; };
            link.MouseEnter += (s, e) => link.TextDecorations = TextDecorations.Underline;
            link.MouseLeave += (s, e) => link.TextDecorations = null;
            credit.Inlines.Add(link);
            foot.Children.Add(credit);

            var buttons = new StackPanel { Orientation = Orientation.Horizontal, HorizontalAlignment = HorizontalAlignment.Right };
            uninstallBtn = new M3Button(M3Button.Kind.Text, "卸载", null, 40) { Margin = new Thickness(0, 0, 8, 0), VerticalAlignment = VerticalAlignment.Center };
            uninstallBtn.Click += (s, e) => Uninstall();
            mainBtn = new M3Button(M3Button.Kind.Filled, "安装汉化", GlyphDownload, 56);
            mainBtn.Click += (s, e) => Main();
            buttons.Children.Add(uninstallBtn);
            buttons.Children.Add(mainBtn);
            Grid.SetColumn(buttons, 1);
            foot.Children.Add(buttons);
            Grid.SetRow(foot, 5);
            right.Children.Add(foot);
            return root;
        }

        UIElement Row(string glyph, string label, out TextBlock value, FrameworkElement trailing)
        {
            var g = new Grid { Margin = new Thickness(8, 8, 8, 8) };
            g.ColumnDefinitions.Add(new ColumnDefinition { Width = GridLength.Auto });
            g.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
            g.ColumnDefinitions.Add(new ColumnDefinition { Width = GridLength.Auto });
            var ic = new Border { Width = 44, Height = 44, CornerRadius = new CornerRadius(14), Background = M3.SurfaceHighest, Child = M3.Icon(glyph, 18, M3.Primary) };
            g.Children.Add(ic);
            var tx = new StackPanel { Margin = new Thickness(16, 0, 12, 0), VerticalAlignment = VerticalAlignment.Center };
            tx.Children.Add(M3.Label(label, 12, M3.OnSurfaceVariant, FontWeights.Normal));
            value = M3.Label("", 15, M3.OnSurface, FontWeights.SemiBold);
            value.Margin = new Thickness(0, 2, 0, 0);
            tx.Children.Add(value);
            Grid.SetColumn(tx, 1);
            g.Children.Add(tx);
            if (trailing != null)
            {
                trailing.VerticalAlignment = VerticalAlignment.Center;
                Grid.SetColumn(trailing, 2);
                g.Children.Add(trailing);
            }
            return g;
        }

        static void Open(string url)
        {
            try { Process.Start(new ProcessStartInfo(url) { UseShellExecute = true }); } catch { }
        }

        void Ui(Action a) { Dispatcher.BeginInvoke(a); }

        void SetMain(MainAction a, string text, string glyph, bool enabled)
        {
            action = a;
            mainBtn.SetContent(text, glyph);
            mainBtn.Enabled = enabled;
        }

        void Status(string text, Brush color)
        {
            statusText.Text = text;
            statusText.Foreground = color ?? M3.OnSurfaceVariant;
        }

        // ---------------- 检测 ----------------

        void Detect(string presetDir)
        {
            busy = true;
            progress.Value = -1;
            pathText.Text = "正在查找…";
            buildText.Text = "—";
            patchText.Text = "—";
            buildChip.Set(null, null, null, null);
            patchChip.Set(null, null, null, null);
            changeBtn.Enabled = false;
            uninstallBtn.Visibility = Visibility.Collapsed;
            SetMain(MainAction.None, "安装汉化", GlyphDownload, false);
            Status("正在查找 Steam 里的游戏", null);
            var t = new Thread(() =>
            {
                GameLocation loc = presetDir != null ? Steam.FromFolder(presetDir, patch.AppId) : Steam.Find(patch.AppId);
                Ui(() => Located(loc));
            });
            t.IsBackground = true;
            t.Start();
        }

        void Located(GameLocation loc)
        {
            game = loc;
            changeBtn.Enabled = true;
            if (loc == null)
            {
                busy = false;
                progress.Value = 0;
                pathText.Text = "没有找到游戏";
                buildChip.Set(null, null, null, null);
                Status("没在 Steam 库里找到 POSTAL: Brain Damaged。如果装在别处，请手动选择游戏目录。", null);
                SetMain(MainAction.Browse, "选择游戏目录", GlyphFolder, true);
                return;
            }
            pathText.Text = ShortPath(loc.Dir);
            pathText.ToolTip = loc.Dir;
            buildText.Text = loc.BuildId != null ? "Steam build " + loc.BuildId : "未知（不在 Steam 库中）";
            buildChip.Set("\uE895", "核对中", M3.SurfaceHighest, M3.OnSurfaceVariant);
            Status("正在核对游戏文件", null);
            var t = new Thread(() =>
            {
                string detail = null;
                GameState st;
                try
                {
                    st = patch.Check(loc.Dir, p => Ui(() =>
                    {
                        progress.Value = p;
                        Status("正在核对游戏文件 " + (int)(p * 100) + "%", null);
                    }), out detail);
                }
                catch (Exception ex) { st = GameState.Missing; detail = ex.Message; }
                Ui(() => Checked(st, detail));
            });
            t.IsBackground = true;
            t.Start();
        }

        static string ShortPath(string p)
        {
            if (p.Length <= 34) return p;
            var parts = p.TrimEnd('\\').Split('\\');
            return parts[0] + "\\…\\" + parts[parts.Length - 1];
        }

        string MarkerVersion()
        {
            try
            {
                string f = Path.Combine(game.Dir, PatchData.Marker);
                if (!File.Exists(f)) return null;
                var line = File.ReadAllLines(f)[0];
                int i = line.LastIndexOf('v');
                return i >= 0 ? line.Substring(i) : null;
            }
            catch { return null; }
        }

        void Checked(GameState st, string detail)
        {
            busy = false;
            state = st;
            installed = st == GameState.Installed;
            bool buildOk = game.BuildId == null || game.BuildId == patch.BuildId;
            uninstallBtn.Visibility = Visibility.Collapsed;
            switch (st)
            {
                case GameState.Original:
                    progress.Value = 0;
                    buildChip.Set(GlyphCheck, "版本匹配", M3.SuccessContainer, M3.OnSuccessContainer);
                    patchText.Text = "未安装";
                    patchChip.Set(null, null, null, null);
                    Status("游戏文件和补丁支持的版本一致，可以安装。安装时会改写 10 个游戏文件，请先退出游戏。", null);
                    SetMain(MainAction.Install, "安装汉化", GlyphDownload, true);
                    break;
                case GameState.Installed:
                    progress.Value = 1;
                    buildChip.Set(GlyphCheck, "版本匹配", M3.SuccessContainer, M3.OnSuccessContainer);
                    string mv = MarkerVersion();
                    patchText.Text = mv != null ? "已安装 " + mv : "已安装";
                    patchChip.Set(GlyphDone, "已安装", M3.SuccessContainer, M3.OnSuccessContainer);
                    Status("汉化已经装好了。进游戏后在设置里把语言选成 English（显示为“简体中文”）。", null);
                    SetMain(MainAction.Launch, "启动游戏", GlyphPlay, true);
                    uninstallBtn.SetContent("卸载", null);
                    uninstallBtn.Visibility = Visibility.Visible;
                    break;
                default:
                    progress.Value = 0;
                    buildChip.Set(GlyphWarn, buildOk ? "文件不符" : "版本不符", M3.ErrorContainer, M3.OnErrorContainer);
                    patchText.Text = "无法安装";
                    patchChip.Set(null, null, null, null);
                    string why = !buildOk
                        ? "这个补丁只支持 Steam build " + patch.BuildId + "，当前是 " + game.BuildId + "。游戏可能已经更新，请等补丁跟进。"
                        : "游戏文件和补丁支持的版本对不上（" + detail + "），可能装过其他修改或文件损坏。可以先在 Steam 里验证游戏文件完整性再试。";
                    Status(why, M3.Error);
                    SetMain(MainAction.None, "无法安装", GlyphWarn, false);
                    uninstallBtn.SetContent("验证游戏文件", null);
                    uninstallBtn.Visibility = buildOk ? Visibility.Visible : Visibility.Collapsed;
                    break;
            }
        }

        // ---------------- 操作 ----------------

        void Browse()
        {
            if (busy) return;
            using (var dlg = new System.Windows.Forms.FolderBrowserDialog())
            {
                dlg.Description = "选择 POSTAL: Brain Damaged 的游戏目录（含 POSTAL Brain Damaged_Data 文件夹）";
                dlg.ShowNewFolderButton = false;
                if (game != null) dlg.SelectedPath = game.Dir;
                if (dlg.ShowDialog() != System.Windows.Forms.DialogResult.OK) return;
                var loc = Steam.FromFolder(dlg.SelectedPath, patch.AppId);
                if (loc == null)
                {
                    Status("这个目录里没有 POSTAL Brain Damaged_Data，不是游戏目录。", M3.Error);
                    return;
                }
                Detect(loc.Dir);
            }
        }

        void Main()
        {
            if (busy) return;
            switch (action)
            {
                case MainAction.Browse: Browse(); break;
                case MainAction.Install: Install(); break;
                case MainAction.Elevate: Elevate(); break;
                case MainAction.Launch: Open("steam://rungameid/" + patch.AppId); break;
            }
        }

        void Elevate()
        {
            try
            {
                Process.Start(new ProcessStartInfo(Assembly.GetExecutingAssembly().Location, "--dir \"" + game.Dir + "\"") { UseShellExecute = true, Verb = "runas" });
                Close();
            }
            catch { Status("没有获得管理员权限。", M3.Error); }
        }

        void Install()
        {
            if (Steam.GameRunning())
            {
                Status("游戏正在运行，请先退出游戏再安装。", M3.Error);
                return;
            }
            if (!Steam.CanWrite(game.Dir))
            {
                Status("没有写入游戏目录的权限，需要以管理员身份运行安装程序。", M3.Error);
                SetMain(MainAction.Elevate, "以管理员身份运行", GlyphShield, true);
                return;
            }
            busy = true;
            changeBtn.Enabled = false;
            SetMain(MainAction.None, "正在安装", GlyphDownload, false);
            progress.Value = 0;
            string dir = game.Dir;
            var t = new Thread(() =>
            {
                try
                {
                    patch.Apply(dir, dir, (p, msg) => Ui(() =>
                    {
                        progress.Value = p;
                        Status(msg + "  " + (int)(p * 100) + "%", null);
                    }));
                    Ui(() =>
                    {
                        busy = false;
                        changeBtn.Enabled = true;
                        progress.Value = 1;
                        installed = true;
                        patchText.Text = "已安装 v" + patch.Version;
                        patchChip.Set(GlyphDone, "已安装", M3.SuccessContainer, M3.OnSuccessContainer);
                        Status("安装完成。进游戏后在设置里把语言选成 English（显示为“简体中文”）。", M3.Success);
                        SetMain(MainAction.Launch, "启动游戏", GlyphPlay, true);
                        uninstallBtn.Visibility = Visibility.Visible;
                    });
                }
                catch (Exception ex)
                {
                    Ui(() =>
                    {
                        busy = false;
                        changeBtn.Enabled = true;
                        progress.Value = 0;
                        Status("安装失败，游戏文件没有改动：" + ex.Message, M3.Error);
                        SetMain(MainAction.Install, "重试", GlyphDownload, true);
                    });
                }
            });
            t.IsBackground = true;
            t.Start();
        }

        void Uninstall()
        {
            if (busy || game == null) return;
            try { File.Delete(Path.Combine(game.Dir, PatchData.Marker)); } catch { }
            Open("steam://validate/" + patch.AppId);
            Status("已让 Steam 验证游戏文件完整性，验证完成后被替换的文件会还原成原版。", null);
            patchChip.Set(null, null, null, null);
            patchText.Text = "等待 Steam 还原";
            SetMain(MainAction.None, "安装汉化", GlyphDownload, false);
            uninstallBtn.Visibility = Visibility.Collapsed;
        }

        // ---------------- 预览截图（开发用） ----------------

        public void FakeState(string s)
        {
            game = new GameLocation { Dir = @"C:\Program Files (x86)\Steam\steamapps\common\POSTAL Brain Damaged", BuildId = patch.BuildId };
            pathText.Text = ShortPath(game.Dir);
            buildText.Text = "Steam build " + patch.BuildId;
            changeBtn.Enabled = true;
            if (s == "ready") Checked(GameState.Original, null);
            else if (s == "installed") Checked(GameState.Installed, null);
            else if (s == "mismatch") { game.BuildId = "22000000"; buildText.Text = "Steam build 22000000"; Checked(GameState.Mismatch, null); }
            else if (s == "installing")
            {
                Checked(GameState.Original, null);
                progress.Value = 0.62;
                SetMain(MainAction.None, "正在安装", GlyphDownload, false);
                changeBtn.Enabled = false;
                Status("正在生成 defaultlocalgroup_assets_all_7041d31508ab04c9c4d8a6e7353a35dd.bundle  62%", null);
            }
        }
    }
}
