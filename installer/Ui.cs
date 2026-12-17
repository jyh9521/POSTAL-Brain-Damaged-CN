using System;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Animation;
using System.Windows.Media.Effects;

namespace PbdZh
{
    /// <summary>Material 3 深色配色，种子色取自汉化 Logo 的红色。</summary>
    static class M3
    {
        static SolidColorBrush B(uint argb)
        {
            var b = new SolidColorBrush(Color.FromArgb((byte)(argb >> 24), (byte)(argb >> 16), (byte)(argb >> 8), (byte)argb));
            b.Freeze();
            return b;
        }
        public static Color C(uint rgb) { return Color.FromRgb((byte)(rgb >> 16), (byte)(rgb >> 8), (byte)rgb); }

        public static readonly SolidColorBrush Surface = B(0xFF1A1113);
        public static readonly SolidColorBrush SurfaceLow = B(0xFF22191B);
        public static readonly SolidColorBrush SurfaceContainer = B(0xFF271D1F);
        public static readonly SolidColorBrush SurfaceHigh = B(0xFF32282A);
        public static readonly SolidColorBrush SurfaceHighest = B(0xFF3D3235);
        public static readonly SolidColorBrush OnSurface = B(0xFFF1DEE0);
        public static readonly SolidColorBrush OnSurfaceVariant = B(0xFFD7C1C4);
        public static readonly SolidColorBrush Outline = B(0xFF9F8C8F);
        public static readonly SolidColorBrush OutlineVariant = B(0xFF524346);
        public static readonly SolidColorBrush Primary = B(0xFFFFB2BD);
        public static readonly SolidColorBrush OnPrimary = B(0xFF660025);
        public static readonly SolidColorBrush PrimaryContainer = B(0xFF9A0E3C);
        public static readonly SolidColorBrush OnPrimaryContainer = B(0xFFFFD9DE);
        public static readonly SolidColorBrush SecondaryContainer = B(0xFF5C3F44);
        public static readonly SolidColorBrush OnSecondaryContainer = B(0xFFFFD9DE);
        public static readonly SolidColorBrush Success = B(0xFFA7D59A);
        public static readonly SolidColorBrush SuccessContainer = B(0xFF294E22);
        public static readonly SolidColorBrush OnSuccessContainer = B(0xFFC3F1B5);
        public static readonly SolidColorBrush Error = B(0xFFFFB4AB);
        public static readonly SolidColorBrush ErrorContainer = B(0xFF93000A);
        public static readonly SolidColorBrush OnErrorContainer = B(0xFFFFDAD6);
        public static readonly SolidColorBrush Transparent = B(0x00000000);

        public static readonly FontFamily Text = new FontFamily("Microsoft YaHei UI, Segoe UI");
        public static readonly FontFamily Display = new FontFamily("Segoe UI Variable Display, Microsoft YaHei UI, Segoe UI");
        public static readonly FontFamily Icons = new FontFamily("Segoe Fluent Icons, Segoe MDL2 Assets");

        public static SolidColorBrush Alpha(SolidColorBrush b, double a)
        {
            var c = b.Color;
            var r = new SolidColorBrush(Color.FromArgb((byte)(255 * a), c.R, c.G, c.B));
            r.Freeze();
            return r;
        }

        public static TextBlock Label(string text, double size, Brush fg, FontWeight w)
        {
            return new TextBlock { Text = text, FontSize = size, Foreground = fg, FontWeight = w, FontFamily = Text, TextTrimming = TextTrimming.CharacterEllipsis };
        }

        public static TextBlock Icon(string glyph, double size, Brush fg)
        {
            return new TextBlock { Text = glyph, FontFamily = Icons, FontSize = size, Foreground = fg, VerticalAlignment = VerticalAlignment.Center, HorizontalAlignment = HorizontalAlignment.Center };
        }
    }

    /// <summary>
    /// M3 按钮：填充 / 色调 / 文字三种。按下时圆角从胶囊形收成圆角矩形再弹回，是 Expressive 的形状变化。
    /// </summary>
    class M3Button : Border
    {
        public enum Kind { Filled, Tonal, Text, Icon }
        public event EventHandler Click;
        readonly Border layer;
        readonly TextBlock label, glyph;
        readonly Kind kind;
        bool enabled = true, pressed, hover;
        Brush fill, fg;
        readonly double height;

        public static readonly DependencyProperty RadiusProperty =
            DependencyProperty.Register("Radius", typeof(double), typeof(M3Button), new PropertyMetadata(0.0, (d, e) =>
            {
                var b = (M3Button)d;
                var r = new CornerRadius((double)e.NewValue);
                b.CornerRadius = r;
                b.layer.CornerRadius = r;
            }));

        public double Radius { get { return (double)GetValue(RadiusProperty); } set { SetValue(RadiusProperty, value); } }

        public M3Button(Kind kind, string text, string icon, double height)
        {
            this.kind = kind;
            this.height = height;
            Height = height;
            Cursor = Cursors.Hand;
            SnapsToDevicePixels = true;
            switch (kind)
            {
                case Kind.Filled: fill = M3.Primary; fg = M3.OnPrimary; break;
                case Kind.Tonal: fill = M3.SecondaryContainer; fg = M3.OnSecondaryContainer; break;
                default: fill = M3.Transparent; fg = kind == Kind.Icon ? M3.OnSurfaceVariant : M3.Primary; break;
            }
            Background = fill;
            var grid = new Grid();
            layer = new Border { Background = M3.Transparent, IsHitTestVisible = false };
            grid.Children.Add(layer);
            var row = new StackPanel { Orientation = Orientation.Horizontal, HorizontalAlignment = HorizontalAlignment.Center, VerticalAlignment = VerticalAlignment.Center };
            double fs = height >= 56 ? 17 : 14;
            if (icon != null)
            {
                glyph = M3.Icon(icon, height >= 56 ? 20 : 16, fg);
                row.Children.Add(glyph);
            }
            if (text != null)
            {
                label = M3.Label(text, fs, fg, FontWeights.SemiBold);
                label.VerticalAlignment = VerticalAlignment.Center;
                if (icon != null) label.Margin = new Thickness(10, 0, 0, 1);
                row.Children.Add(label);
            }
            grid.Children.Add(row);
            Child = grid;
            if (kind == Kind.Icon) { Width = height; }
            else Padding = new Thickness(kind == Kind.Text ? 16 : (height >= 56 ? 28 : 20), 0, kind == Kind.Text ? 16 : (height >= 56 ? 32 : 22), 0);
            Radius = height / 2;
            RenderTransformOrigin = new Point(0.5, 0.5);
            RenderTransform = new ScaleTransform(1, 1);

            MouseEnter += (s, e) => { hover = true; Refresh(); };
            MouseLeave += (s, e) => { hover = false; if (pressed) { pressed = false; Release(); } Refresh(); };
            MouseLeftButtonDown += (s, e) =>
            {
                e.Handled = true;
                if (!enabled) return;
                pressed = true;
                CaptureMouse();
                Press();
                Refresh();
            };
            MouseLeftButtonUp += (s, e) =>
            {
                e.Handled = true;
                bool was = pressed;
                pressed = false;
                ReleaseMouseCapture();
                Release();
                Refresh();
                if (was && enabled && IsMouseOver && Click != null) Click(this, EventArgs.Empty);
            };
        }

        void Press()
        {
            var a = new DoubleAnimation(kind == Kind.Icon ? height / 2 : Math.Min(12, height / 4), TimeSpan.FromMilliseconds(140)) { EasingFunction = new CubicEase { EasingMode = EasingMode.EaseOut } };
            BeginAnimation(RadiusProperty, a);
            var st = (ScaleTransform)RenderTransform;
            var sa = new DoubleAnimation(0.96, TimeSpan.FromMilliseconds(120));
            st.BeginAnimation(ScaleTransform.ScaleXProperty, sa);
            st.BeginAnimation(ScaleTransform.ScaleYProperty, sa);
        }

        void Release()
        {
            var spring = new ElasticEase { Oscillations = 1, Springiness = 6, EasingMode = EasingMode.EaseOut };
            BeginAnimation(RadiusProperty, new DoubleAnimation(height / 2, TimeSpan.FromMilliseconds(520)) { EasingFunction = spring });
            var st = (ScaleTransform)RenderTransform;
            var sa = new DoubleAnimation(1, TimeSpan.FromMilliseconds(420)) { EasingFunction = spring };
            st.BeginAnimation(ScaleTransform.ScaleXProperty, sa);
            st.BeginAnimation(ScaleTransform.ScaleYProperty, sa);
        }

        void Refresh()
        {
            var on = (SolidColorBrush)fg;
            if (!enabled)
            {
                Background = kind == Kind.Filled || kind == Kind.Tonal ? M3.Alpha(M3.OnSurface, 0.12) : M3.Transparent;
                SetFg(M3.Alpha(M3.OnSurface, 0.38));
                layer.Background = M3.Transparent;
                Cursor = Cursors.Arrow;
                return;
            }
            Cursor = Cursors.Hand;
            Background = fill;
            SetFg(fg);
            layer.Background = pressed ? M3.Alpha(on, 0.12) : hover ? M3.Alpha(on, 0.08) : M3.Transparent;
        }

        void SetFg(Brush b)
        {
            if (label != null) label.Foreground = b;
            if (glyph != null) glyph.Foreground = b;
        }

        public bool Enabled { get { return enabled; } set { enabled = value; Refresh(); } }

        public void SetContent(string text, string icon)
        {
            if (label != null && text != null) label.Text = text;
            if (glyph != null && icon != null) glyph.Text = icon;
        }
    }

    /// <summary>M3 Expressive 的波浪线形进度条：已完成部分是波浪，剩余是平直轨道，末端有停止点。</summary>
    class WavyProgress : FrameworkElement
    {
        double value = -1, shown = 0, phase;

        public WavyProgress()
        {
            Height = 20;
            CompositionTarget.Rendering += Tick;
        }

        /// <summary>0..1；小于 0 表示不确定进度。</summary>
        public double Value { get { return value; } set { this.value = value; } }

        void Tick(object sender, EventArgs e)
        {
            if (!IsVisible) return;
            phase += value >= 1 ? 0.0 : 0.09;
            if (value >= 0) shown += (value - shown) * 0.12;
            InvalidateVisual();
        }

        protected override void OnRender(DrawingContext dc)
        {
            double w = ActualWidth, h = ActualHeight, cy = h / 2, thick = 4, amp = 3, wl = 30, gap = 8;
            if (w <= 0) return;
            var waveColor = M3.Primary;
            var track = M3.SecondaryContainer;
            var pen = new Pen(waveColor, thick) { StartLineCap = PenLineCap.Round, EndLineCap = PenLineCap.Round, LineJoin = PenLineJoin.Round };
            var tpen = new Pen(track, thick) { StartLineCap = PenLineCap.Round, EndLineCap = PenLineCap.Round };
            double x0 = thick / 2, x1 = w - thick / 2;
            if (value < 0)
            {
                // 不确定进度：一段波浪从左往右循环移动
                double span = (x1 - x0) * 0.35;
                double t = (phase * 0.08) % 1.4 - 0.2;
                double a = x0 + t * (x1 - x0), b = a + span;
                double ca = Math.Max(x0, a), cb = Math.Min(x1, b);
                if (ca > x0 + gap) dc.DrawLine(tpen, new Point(x0, cy), new Point(ca - gap, cy));
                if (cb < x1 - gap) dc.DrawLine(tpen, new Point(cb + gap, cy), new Point(x1, cy));
                if (cb > ca) dc.DrawGeometry(null, pen, Wave(ca, cb, cy, amp, wl));
                return;
            }
            double end = x0 + (x1 - x0) * Math.Max(0, Math.Min(1, shown));
            // 接近两端时振幅收小，避免波浪顶出边界
            double ramp = Math.Min(1, (end - x0) / 24);
            if (end > x0 + 1) dc.DrawGeometry(null, pen, Wave(x0, end, cy, amp * ramp, wl));
            if (end + gap < x1)
            {
                dc.DrawLine(tpen, new Point(end + gap, cy), new Point(x1, cy));
                dc.DrawEllipse(waveColor, null, new Point(x1, cy), 2, 2);
            }
        }

        Geometry Wave(double a, double b, double cy, double amp, double wl)
        {
            var g = new StreamGeometry();
            using (var c = g.Open())
            {
                c.BeginFigure(new Point(a, cy + amp * Math.Sin(a / wl * 2 * Math.PI - phase)), false, false);
                for (double x = a + 1.5; x < b; x += 1.5)
                    c.LineTo(new Point(x, cy + amp * Math.Sin(x / wl * 2 * Math.PI - phase)), true, true);
                c.LineTo(new Point(b, cy + amp * Math.Sin(b / wl * 2 * Math.PI - phase)), true, true);
            }
            g.Freeze();
            return g;
        }
    }

    /// <summary>状态标签（M3 assist chip 的样子）。</summary>
    class StatusChip : Border
    {
        readonly TextBlock icon, text;
        public StatusChip()
        {
            CornerRadius = new CornerRadius(8);
            Padding = new Thickness(10, 5, 12, 5);
            VerticalAlignment = VerticalAlignment.Center;
            var sp = new StackPanel { Orientation = Orientation.Horizontal };
            icon = M3.Icon("", 13, M3.OnSurface);
            text = M3.Label("", 13, M3.OnSurface, FontWeights.SemiBold);
            text.Margin = new Thickness(6, 0, 0, 1);
            sp.Children.Add(icon);
            sp.Children.Add(text);
            Child = sp;
        }

        public void Set(string glyph, string label, Brush bg, Brush fg)
        {
            icon.Text = glyph; icon.Foreground = fg;
            text.Text = label; text.Foreground = fg;
            Background = bg;
            Visibility = string.IsNullOrEmpty(label) ? Visibility.Collapsed : Visibility.Visible;
        }
    }

    static class Fx
    {
        public static Effect Shadow(double blur, double depth, double opacity)
        {
            return new DropShadowEffect { BlurRadius = blur, ShadowDepth = depth, Direction = 270, Opacity = opacity, Color = Colors.Black };
        }
    }
}
