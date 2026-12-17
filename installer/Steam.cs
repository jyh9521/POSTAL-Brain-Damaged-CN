using System;
using System.Collections.Generic;
using System.IO;
using System.Text.RegularExpressions;
using Microsoft.Win32;

namespace PbdZh
{
    sealed class GameLocation
    {
        public string Dir;      // 游戏根目录（含 POSTAL Brain Damaged_Data）
        public string BuildId;  // Steam appmanifest 里的 buildid，找不到时为 null
    }

    static class Steam
    {
        public const string DataDir = "POSTAL Brain Damaged_Data";

        static IEnumerable<string> SteamRoots()
        {
            var keys = new[]
            {
                new KeyValuePair<RegistryKey, string>(Registry.CurrentUser, @"Software\Valve\Steam|SteamPath"),
                new KeyValuePair<RegistryKey, string>(Registry.LocalMachine, @"SOFTWARE\WOW6432Node\Valve\Steam|InstallPath"),
                new KeyValuePair<RegistryKey, string>(Registry.LocalMachine, @"SOFTWARE\Valve\Steam|InstallPath"),
            };
            foreach (var kv in keys)
            {
                string val = null;
                try
                {
                    var parts = kv.Value.Split('|');
                    using (var k = kv.Key.OpenSubKey(parts[0]))
                        if (k != null) val = k.GetValue(parts[1]) as string;
                }
                catch { }
                if (!string.IsNullOrEmpty(val)) yield return val.Replace('/', '\\');
            }
            yield return @"C:\Program Files (x86)\Steam";
        }

        static IEnumerable<string> Libraries()
        {
            var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach (var root in SteamRoots())
            {
                if (seen.Add(root)) yield return root;
                string vdf = Path.Combine(root, @"steamapps\libraryfolders.vdf");
                if (!File.Exists(vdf)) continue;
                string text;
                try { text = File.ReadAllText(vdf); } catch { continue; }
                foreach (Match m in Regex.Matches(text, "\"path\"\\s+\"([^\"]+)\""))
                {
                    string p = m.Groups[1].Value.Replace(@"\\", @"\");
                    if (seen.Add(p)) yield return p;
                }
            }
        }

        static string AcfValue(string text, string key)
        {
            var m = Regex.Match(text, "\"" + key + "\"\\s+\"([^\"]*)\"");
            return m.Success ? m.Groups[1].Value : null;
        }

        public static GameLocation Find(int appId)
        {
            foreach (var lib in Libraries())
            {
                string acf = Path.Combine(lib, @"steamapps\appmanifest_" + appId + ".acf");
                if (!File.Exists(acf)) continue;
                string text;
                try { text = File.ReadAllText(acf); } catch { continue; }
                string dir = AcfValue(text, "installdir");
                if (dir == null) continue;
                string game = Path.Combine(lib, @"steamapps\common", dir);
                if (Directory.Exists(Path.Combine(game, DataDir)))
                    return new GameLocation { Dir = game, BuildId = AcfValue(text, "buildid") };
            }
            return null;
        }

        /// <summary>手动选的目录：认出游戏根目录，并尽量从所在 Steam 库里读出 buildid。</summary>
        public static GameLocation FromFolder(string folder, int appId)
        {
            string game = folder;
            if (Path.GetFileName(game.TrimEnd('\\')).Equals(DataDir, StringComparison.OrdinalIgnoreCase))
                game = Path.GetDirectoryName(game.TrimEnd('\\'));
            if (game == null || !Directory.Exists(Path.Combine(game, DataDir))) return null;
            string build = null;
            try
            {
                var common = Directory.GetParent(game);
                var steamapps = common == null ? null : common.Parent;
                if (steamapps != null)
                {
                    string acf = Path.Combine(steamapps.FullName, "appmanifest_" + appId + ".acf");
                    if (File.Exists(acf)) build = AcfValue(File.ReadAllText(acf), "buildid");
                }
            }
            catch { }
            return new GameLocation { Dir = game, BuildId = build };
        }

        public static bool GameRunning()
        {
            return System.Diagnostics.Process.GetProcessesByName("POSTAL Brain Damaged").Length > 0;
        }

        public static bool CanWrite(string dir)
        {
            try
            {
                string probe = Path.Combine(dir, ".zhcn-write-test");
                File.WriteAllText(probe, "");
                File.Delete(probe);
                return true;
            }
            catch { return false; }
        }
    }
}
