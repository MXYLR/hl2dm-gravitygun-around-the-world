// HL2DM 重力枪移植安装器 —— 单文件 WinForms 程序。
//
// 支持的游戏：
//   Half-Life 2 (2024 合并版)   hl2_complete / episodic / hl2 三份 server.dll
//   RtB: Redux                  <mod>\bin\server.dll
//   Swelter                     <引擎根>\Swelter\bin\server.dll
//   TWHL Tower: Source          <mod>\bin\server.dll + client.dll
//
// 插件：
//   重力枪 / 移植 DLL        替换 server.dll（DLL 内已编入重力枪、usecycle、
//                            no_trigger_autosave 三者）
//   存档防崩溃               autoexec 设置 + FileSystem_Stdio.dll 补丁
//   usecycle 绑定示例        autoexec 写入注释形式的示例绑定
//   手电筒图标修复           vguimatsurface.dll 的 GetGlyphOutlineA -> W
//                            （中日韩等 DBCS 代码页下 HUD 手电筒显示成 ↓ 的问题）
//   热成像夜视（仅 HL2）     替换 client.dll，并把 LUT / 材质放进
//                            custom\hl2dm_physgun；游戏内 impulse 100 开关。
//                            client 必须与同次构建的 server 成对，因此勾选它
//                            也会替换 server.dll。
//
// 备份后缀：<文件>.gg-orig；兼容旧的 .twhl-orig / .orig。

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using System.Text.RegularExpressions;
using System.Windows.Forms;
using Microsoft.Win32;

namespace GravityGunInstaller
{
    internal enum GameKind { HL2, RtB, Swelter, TWHL }

    internal sealed class GameBox
    {
        public GameKind Kind;
        public CheckBox Enabled;
        public TextBox PathBox;
        public Button Browse;
        public Label Status;
        public CheckBox Gravity;
        public CheckBox SaveGuard;
        public CheckBox UseCycle;
        public CheckBox FontFix;
        public CheckBox Thermal;

        public string Path
        {
            get { return PathBox.Text.Trim().TrimEnd('\\', '/'); }
        }
    }

    internal static class Program
    {
        [STAThread]
        private static void Main()
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new MainForm());
        }
    }

    internal sealed class MainForm : Form
    {
        private const string RES_HL2_EPISODIC = "hl2.episodic.dll";
        private const string RES_HL2_HL2 = "hl2.hl2.dll";
        private const string RES_HL2_EPISODIC_CLIENT = "hl2.episodic.client.dll";
        private const string RES_HL2_HL2_CLIENT = "hl2.hl2.client.dll";
        private const string RES_THERMAL_LUT = "thermal.thermalvision.raw";
        private const string RES_THERMAL_GLOW = "thermal.glow_color.vmt";
        private const string RES_THERMAL_HALO = "thermal.halo_add_to_screen.vmt";
        private const string RES_RTBR = "rtbr.server.dll";
        private const string RES_SWELTER = "swelter.server.dll";
        private const string RES_TWHL_SERVER = "twhl.server.dll";
        private const string RES_TWHL_CLIENT = "twhl.client.dll";

        private const string SG_BEGIN = "// ===== HL2DM Gravity Gun Around the World: save guard (begin) =====";
        private const string SG_END = "// ===== HL2DM Gravity Gun Around the World: save guard (end) =====";
        private const string UC_BEGIN = "// ===== HL2DM Gravity Gun Around the World: usecycle (begin) =====";
        private const string UC_END = "// ===== HL2DM Gravity Gun Around the World: usecycle (end) =====";

        private const string SG_BLOCK =
            SG_BEGIN + "\r\n" +
            "// 1 = 跳过地图触发的自动存档（某张地图存档会闪退/卡死时改成 1）\r\n" +
            "no_trigger_autosave 0\r\n" +
            "sv_autosave 1\r\n" +
            "save_screenshot 0\r\n" +
            "save_async 1\r\n" +
            "save_history_count 1\r\n" +
            SG_END;

        private const string UC_BLOCK =
            UC_BEGIN + "\r\n" +
            "// usecycle <武器> [武器...]：从当前武器起向后找下一把\"已拥有且可用\"的武器。\r\n" +
            "// 组内没有别的可切武器时原地不动，所以单武器组不会按一下切走。\r\n" +
            "// 示例（取消注释后生效，按键按需修改）：\r\n" +
            "// bind \"MWHEELUP\" \"usecycle weapon_crowbar weapon_physcannon\"\r\n" +
            "// bind \"MWHEELDOWN\" \"usecycle weapon_pistol weapon_smg1 weapon_ar2 weapon_shotgun\"\r\n" +
            UC_END;

        // FileSystem_Stdio.dll UNC 卡顿补丁（与 patch_fs_unc.ps1 同一份构建）
        private const int FsExpectSize = 679424;
        private const int FsCallOff = 0x4539;
        private const int FsCaveOff = 0x7CEFD;
        private const int FsVStrncpyOff = 0x29210;

        private static readonly byte[] FsOrigCall = { 0xFF, 0x90, 0xC0, 0x01, 0x00, 0x00 };
        private static readonly byte[] FsNewCall = { 0xE8, 0xBF, 0x89, 0x07, 0x00, 0x90 };
        private static readonly byte[] FsVStrncpyHead = { 0x55, 0x8B, 0xEC, 0x56, 0x8B, 0x75, 0x10, 0x57, 0x8B, 0x7D, 0x08 };
        private static readonly byte[] FsCave =
        {
            0x8B, 0xD1,
            0x8B, 0x44, 0x24, 0x04,
            0x66, 0x81, 0x38, 0x2F, 0x2F,
            0x74, 0x08,
            0x8B, 0x02,
            0xFF, 0xA0, 0xC0, 0x01, 0x00, 0x00,
            0x8B, 0x4C, 0x24, 0x0C,
            0x8B, 0x54, 0x24, 0x08,
            0x51, 0x50, 0x52,
            0xE8, 0xEE, 0xC2, 0xFA, 0xFF,
            0x83, 0xC4, 0x0C,
            0xC2, 0x0C, 0x00
        };

        private readonly List<GameBox> _games = new List<GameBox>();
        private readonly List<string> _libraries = new List<string>();
        private TextBox _log;
        private ProgressBar _bar;
        private Label _status;
        private Button _btnInstall;
        private Button _btnRestore;

        public MainForm()
        {
            this.AutoScaleMode = AutoScaleMode.Dpi;
            this.AutoScaleDimensions = new SizeF(96F, 96F);
            BuildUi();
            _libraries.AddRange(FindSteamLibraries());
            DetectInstalled();
        }

        // ------------------------------------------------------------------
        // UI
        // ------------------------------------------------------------------
        private void BuildUi()
        {
            this.Text = "HL2DM 重力枪移植安装器";
            this.ClientSize = new Size(860, 760);
            this.FormBorderStyle = FormBorderStyle.FixedSingle;
            this.MaximizeBox = false;
            this.StartPosition = FormStartPosition.CenterScreen;
            this.Font = new Font("Microsoft YaHei", 9F);

            Label title = new Label();
            title.Text = "HL2DM 重力枪移植安装器";
            title.Font = new Font("Microsoft YaHei", 15F, FontStyle.Bold);
            title.SetBounds(16, 12, 828, 32);
            this.Controls.Add(title);

            Label info = new Label();
            info.Text = "安装前请完全退出游戏。重力枪 / 存档 / usecycle 编在 server.dll 里，勾选任一项都会替换它；热成像夜视是可选插件，会同时替换 client.dll。";
            info.ForeColor = Color.FromArgb(80, 80, 80);
            info.SetBounds(18, 46, 828, 20);
            this.Controls.Add(info);

            AddGame(GameKind.HL2, "Half-Life 2（2024 合并版）", 74);
            AddGame(GameKind.RtB, "RtB: Redux", 178);
            AddGame(GameKind.Swelter, "Swelter", 282);
            AddGame(GameKind.TWHL, "TWHL Tower: Source", 386);

            Label hint = new Label();
            hint.Text = "需要管理员权限。备份后缀：.gg-orig";
            hint.ForeColor = Color.DimGray;
            hint.SetBounds(16, 500, 480, 20);
            this.Controls.Add(hint);

            _btnInstall = new Button();
            _btnInstall.Text = "安装所选";
            _btnInstall.SetBounds(520, 492, 140, 32);
            _btnInstall.Click += delegate { InstallSelected(); };
            this.Controls.Add(_btnInstall);

            _btnRestore = new Button();
            _btnRestore.Text = "还原所选";
            _btnRestore.SetBounds(668, 492, 110, 32);
            _btnRestore.Click += delegate { RestoreSelected(); };
            this.Controls.Add(_btnRestore);

            Button exit = new Button();
            exit.Text = "退出";
            exit.SetBounds(786, 492, 58, 32);
            exit.Click += delegate { this.Close(); };
            this.Controls.Add(exit);

            _bar = new ProgressBar();
            _bar.SetBounds(16, 532, 828, 20);
            _bar.Minimum = 0;
            _bar.Maximum = 100;
            this.Controls.Add(_bar);

            _status = new Label();
            _status.Text = "就绪";
            _status.SetBounds(16, 556, 828, 20);
            this.Controls.Add(_status);

            _log = new TextBox();
            _log.Multiline = true;
            _log.ReadOnly = true;
            _log.ScrollBars = ScrollBars.Vertical;
            _log.Font = new Font("Consolas", 9F);
            _log.SetBounds(16, 582, 828, 162);
            this.Controls.Add(_log);
        }

        private void AddGame(GameKind kind, string title, int y)
        {
            GroupBox gb = new GroupBox();
            gb.Text = title;
            gb.SetBounds(16, y, 828, 96);
            this.Controls.Add(gb);

            GameBox g = new GameBox();
            g.Kind = kind;

            g.Enabled = new CheckBox();
            g.Enabled.Text = "安装到此游戏";
            g.Enabled.SetBounds(14, 22, 118, 22);
            g.Enabled.Checked = true;
            gb.Controls.Add(g.Enabled);

            g.PathBox = new TextBox();
            g.PathBox.SetBounds(138, 20, 528, 24);
            gb.Controls.Add(g.PathBox);

            g.Browse = new Button();
            g.Browse.Text = "浏览...";
            g.Browse.SetBounds(672, 18, 72, 26);
            gb.Controls.Add(g.Browse);

            g.Status = new Label();
            g.Status.SetBounds(138, 46, 640, 20);
            g.Status.Font = new Font("Microsoft YaHei", 8F);
            g.Status.ForeColor = Color.DimGray;
            g.Status.AutoEllipsis = true;
            gb.Controls.Add(g.Status);

            g.Gravity = new CheckBox();
            g.Gravity.Text = "重力枪 / 移植 DLL";
            g.Gravity.SetBounds(24, 70, 196, 22);
            g.Gravity.Checked = true;
            gb.Controls.Add(g.Gravity);

            g.SaveGuard = new CheckBox();
            g.SaveGuard.Text = "存档防崩溃";
            g.SaveGuard.SetBounds(224, 70, 104, 22);
            g.SaveGuard.Checked = true;
            gb.Controls.Add(g.SaveGuard);

            g.UseCycle = new CheckBox();
            g.UseCycle.Text = "usecycle 绑定示例";
            g.UseCycle.SetBounds(332, 70, 132, 22);
            g.UseCycle.Checked = true;
            gb.Controls.Add(g.UseCycle);

            g.FontFix = new CheckBox();
            g.FontFix.Text = "手电筒图标修复（中文系统）";
            g.FontFix.SetBounds(468, 70, 190, 22);
            g.FontFix.Checked = true;
            gb.Controls.Add(g.FontFix);

            g.Thermal = new CheckBox();
            g.Thermal.Text = kind == GameKind.HL2 ? "热成像夜视（可选）" : "热成像夜视（仅 HL2）";
            g.Thermal.SetBounds(662, 70, 150, 22);
            g.Thermal.Checked = false;
            g.Thermal.Enabled = kind == GameKind.HL2;
            gb.Controls.Add(g.Thermal);

            g.Browse.Click += delegate { BrowseGame(g); };
            g.PathBox.TextChanged += delegate { UpdateStatus(g); };
            g.Enabled.CheckedChanged += delegate
            {
                bool on = g.Enabled.Checked;
                g.PathBox.Enabled = on;
                g.Browse.Enabled = on;
                g.Gravity.Enabled = on;
                g.SaveGuard.Enabled = on;
                g.UseCycle.Enabled = on;
                g.FontFix.Enabled = on;
                g.Thermal.Enabled = on && g.Kind == GameKind.HL2;
            };

            _games.Add(g);
        }

        private void BrowseGame(GameBox g)
        {
            FolderBrowserDialog dlg = new FolderBrowserDialog();
            dlg.Description = g.Kind == GameKind.Swelter
                ? "选择 Swelter 引擎根目录（里面有 Swelter 子目录）"
                : (g.Kind == GameKind.HL2
                    ? "选择 Half-Life 2 目录（里面有 hl2.exe）"
                    : "选择 mod 根目录（里面有 gameinfo.txt）");
            dlg.ShowNewFolderButton = false;
            if (g.Path.Length > 0 && Directory.Exists(g.Path)) dlg.SelectedPath = g.Path;
            if (dlg.ShowDialog(this) == DialogResult.OK)
            {
                g.PathBox.Text = dlg.SelectedPath;
                UpdateStatus(g);
            }
        }

        // ------------------------------------------------------------------
        // 检测
        // ------------------------------------------------------------------
        private static List<string> FindSteamLibraries()
        {
            List<string> libs = new List<string>();
            List<string> roots = new List<string>();

            string steamPath = null;
            try
            {
                using (RegistryKey k = Registry.CurrentUser.OpenSubKey(@"Software\Valve\Steam"))
                {
                    if (k != null)
                    {
                        object v = k.GetValue("SteamPath");
                        if (v != null) steamPath = v.ToString();
                    }
                }
            }
            catch { }
            if (string.IsNullOrEmpty(steamPath))
            {
                try
                {
                    using (RegistryKey k = Registry.LocalMachine.OpenSubKey(@"SOFTWARE\WOW6432Node\Valve\Steam"))
                    {
                        if (k != null)
                        {
                            object v = k.GetValue("InstallPath");
                            if (v != null) steamPath = v.ToString();
                        }
                    }
                }
                catch { }
            }
            if (!string.IsNullOrEmpty(steamPath))
            {
                steamPath = steamPath.Replace('/', '\\');
                if (Directory.Exists(steamPath)) roots.Add(steamPath);
            }

            string[] drives = { "C", "D", "E", "F", "G", "H", "I", "J" };
            foreach (string d in drives)
            {
                AddIfDir(roots, d + ":\\SteamLibrary");
                AddIfDir(roots, d + ":\\Steam");
                AddIfDir(roots, d + ":\\Program Files (x86)\\Steam");
            }

            foreach (string root in roots)
            {
                if (!libs.Contains(root)) libs.Add(root);
                string vdf = Path.Combine(Path.Combine(root, "steamapps"), "libraryfolders.vdf");
                if (!File.Exists(vdf)) continue;
                try
                {
                    string text = File.ReadAllText(vdf);
                    foreach (Match m in Regex.Matches(text, "\"path\"\\s+\"([^\"]+)\""))
                    {
                        string p = m.Groups[1].Value.Replace("\\\\", "\\");
                        if (Directory.Exists(p) && !libs.Contains(p)) libs.Add(p);
                    }
                }
                catch { }
            }
            return libs;
        }

        private static void AddIfDir(List<string> list, string p)
        {
            if (Directory.Exists(p) && !list.Contains(p)) list.Add(p);
        }

        private static string FindSourceMod(string namePart)
        {
            string lower = namePart.ToLowerInvariant();
            List<string> libs = FindSteamLibraries();
            foreach (string lib in libs)
            {
                string sm = Path.Combine(Path.Combine(lib, "steamapps"), "sourcemods");
                if (!Directory.Exists(sm)) continue;
                foreach (string d in Directory.GetDirectories(sm))
                {
                    string n = Path.GetFileName(d).ToLowerInvariant();
                    if (n == lower && File.Exists(Path.Combine(d, "gameinfo.txt"))) return d;
                }
                foreach (string d in Directory.GetDirectories(sm))
                {
                    string n = Path.GetFileName(d).ToLowerInvariant();
                    if (n.Contains(lower) && File.Exists(Path.Combine(d, "gameinfo.txt"))) return d;
                }
            }
            return null;
        }

        private static string DetectGame(GameKind kind)
        {
            List<string> libs = FindSteamLibraries();
            switch (kind)
            {
                case GameKind.HL2:
                    string best = null;
                    foreach (string lib in libs)
                    {
                        string p = Path.Combine(Path.Combine(lib, "steamapps"), Path.Combine("common", "Half-Life 2"));
                        if (!File.Exists(Path.Combine(p, "hl2.exe"))) continue;
                        if (best == null) best = p;
                        if (Directory.Exists(Path.Combine(p, "hl2_complete"))) return p;
                    }
                    return best;

                case GameKind.RtB:
                    return FindSourceMod("raisingthebarredux") ?? FindSourceMod("raisingthebar");

                case GameKind.Swelter:
                    foreach (string lib in libs)
                    {
                        string p = Path.Combine(Path.Combine(lib, "steamapps"), Path.Combine("common", "Swelter"));
                        if (Directory.Exists(Path.Combine(p, "Swelter"))) return p;
                    }
                    return null;

                case GameKind.TWHL:
                    return FindSourceMod("twhltower") ?? FindSourceMod("twhl");
            }
            return null;
        }

        private void DetectInstalled()
        {
            foreach (GameBox g in _games)
            {
                string p = DetectGame(g.Kind);
                if (p != null)
                {
                    g.PathBox.Text = p;
                    g.Enabled.Checked = true;
                }
                else
                {
                    g.Enabled.Checked = false;
                }
                UpdateStatus(g);
            }
        }

        private void UpdateStatus(GameBox g)
        {
            string err = ValidatePath(g.Kind, g.Path);
            if (err == null)
            {
                g.Status.ForeColor = Color.Green;
                g.Status.Text = "OK  " + DescribeTargets(g.Kind, g.Path);
            }
            else
            {
                g.Status.ForeColor = Color.DimGray;
                g.Status.Text = g.Path.Length == 0 ? "未检测到，请手动选择" : err;
            }
        }

        private static string DescribeTargets(GameKind kind, string p)
        {
            switch (kind)
            {
                case GameKind.HL2:
                    List<string> dirs = new List<string>();
                    foreach (string d in new string[] { "hl2_complete", "episodic", "hl2", "lostcoast" })
                        if (Directory.Exists(Path.Combine(Path.Combine(p, d), "bin"))) dirs.Add(d);
                    return "将处理：" + string.Join("、", dirs.ToArray());
                case GameKind.RtB:
                    return "mod 路径：" + p;
                case GameKind.Swelter:
                    return "mod 路径：" + Path.Combine(p, "Swelter");
                case GameKind.TWHL:
                    return "mod 路径：" + p + "（server+client 成对安装）";
            }
            return "";
        }

        private static string ValidatePath(GameKind kind, string p)
        {
            if (string.IsNullOrEmpty(p)) return "路径为空";
            if (!Directory.Exists(p)) return "目录不存在";
            switch (kind)
            {
                case GameKind.HL2:
                    if (!File.Exists(Path.Combine(p, "hl2.exe"))) return "找不到 hl2.exe，不是 Half-Life 2 目录";
                    if (!Directory.Exists(Path.Combine(Path.Combine(p, "hl2_complete"), "bin")) &&
                        !Directory.Exists(Path.Combine(Path.Combine(p, "episodic"), "bin")) &&
                        !Directory.Exists(Path.Combine(Path.Combine(p, "hl2"), "bin")))
                        return "找不到 hl2_complete / episodic / hl2 的 bin 目录";
                    return null;
                case GameKind.RtB:
                    if (!File.Exists(Path.Combine(p, "gameinfo.txt"))) return "找不到 gameinfo.txt（应选择 mod 根目录）";
                    if (!File.Exists(Path.Combine(Path.Combine(p, "bin"), "server.dll"))) return "找不到 bin\\server.dll";
                    return null;
                case GameKind.Swelter:
                    string mod = Path.Combine(p, "Swelter");
                    if (!Directory.Exists(mod)) return "找不到 Swelter 子目录（应选择 Swelter 引擎根目录）";
                    if (!File.Exists(Path.Combine(Path.Combine(mod, "bin"), "server.dll"))) return "找不到 Swelter\\bin\\server.dll";
                    return null;
                case GameKind.TWHL:
                    if (!File.Exists(Path.Combine(p, "gameinfo.txt"))) return "找不到 gameinfo.txt（应选择 mod 根目录）";
                    if (!File.Exists(Path.Combine(Path.Combine(p, "bin"), "server.dll"))) return "找不到 bin\\server.dll";
                    return null;
            }
            return "未知游戏";
        }

        // ------------------------------------------------------------------
        // 安装 / 还原
        // ------------------------------------------------------------------
        private void InstallSelected()
        {
            List<GameBox> selected = GetSelected();
            if (selected == null) return;

            string preview = "";
            foreach (GameBox g in selected)
            {
                preview += "  " + GameName(g.Kind) + "\r\n";
            }
            DialogResult r = MessageBox.Show(
                "即将安装到：\r\n" + preview + "\r\n继续？",
                "确认安装", MessageBoxButtons.OKCancel, MessageBoxIcon.Question);
            if (r != DialogResult.OK) return;

            Run(selected, false);
        }

        private void RestoreSelected()
        {
            List<GameBox> selected = GetSelected();
            if (selected == null) return;

            DialogResult r = MessageBox.Show(
                "将把所选游戏替换过的 DLL 还原为安装前的原版，并从 autoexec 移除本安装器写入的设置。\r\n"
                + "热成像夜视写入 custom\\hl2dm_physgun 的素材文件会一并删除。\r\n"
                + "（FileSystem_Stdio.dll 的存档路径优化与 vguimatsurface.dll 的手电筒图标修复不会撤掉，可安全保留。）\r\n\r\n继续？",
                "确认还原", MessageBoxButtons.OKCancel, MessageBoxIcon.Warning);
            if (r != DialogResult.OK) return;

            Run(selected, true);
        }

        private List<GameBox> GetSelected()
        {
            List<GameBox> selected = new List<GameBox>();
            foreach (GameBox g in _games)
            {
                if (g.Enabled.Checked) selected.Add(g);
            }
            if (selected.Count == 0)
            {
                MessageBox.Show(this, "请先勾选至少一个游戏。", "提示", MessageBoxButtons.OK, MessageBoxIcon.Information);
                return null;
            }
            foreach (GameBox g in selected)
            {
                string err = ValidatePath(g.Kind, g.Path);
                if (err != null)
                {
                    MessageBox.Show(this, GameName(g.Kind) + "：" + err, "路径无效",
                        MessageBoxButtons.OK, MessageBoxIcon.Warning);
                    return null;
                }
            }
            return selected;
        }

        private void Run(List<GameBox> selected, bool restore)
        {
            if (Process.GetProcessesByName("hl2").Length > 0)
            {
                MessageBox.Show(this, "检测到 hl2.exe 正在运行。请完全退出游戏后再试。",
                    "游戏正在运行", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }

            _btnInstall.Enabled = false;
            _btnRestore.Enabled = false;
            _log.Clear();
            _bar.Value = 0;
            SetStatus(0, restore ? "准备还原..." : "准备安装...");
            Log(restore ? "=== 开始还原 ===" : "=== 开始安装 ===");

            int failed = 0;
            for (int i = 0; i < selected.Count; i++)
            {
                GameBox g = selected[i];
                int pct = (int)((i * 90.0) / selected.Count);
                SetStatus(pct, (restore ? "正在还原 " : "正在安装 ") + GameName(g.Kind));
                Log("");
                Log("--- " + GameName(g.Kind) + " ---");
                try
                {
                    if (restore) RestoreGame(g);
                    else InstallGame(g);
                }
                catch (Exception ex)
                {
                    failed++;
                    Log("[错误] " + ex.Message);
                }
                Application.DoEvents();
            }

            _bar.Value = 100;
            SetStatus(100, restore ? "还原完成" : "安装完成");
            Log("");
            Log(failed == 0
                ? (restore ? "=== 还原完成 ===" : "=== 安装完成 ===")
                : "=== 完成，但有 " + failed + " 个游戏出错，见上方日志 ===");

            _btnInstall.Enabled = true;
            _btnRestore.Enabled = true;

            MessageBox.Show(this,
                failed == 0
                    ? (restore ? "还原完成。请完全退出 Steam 后重新启动游戏。" : "安装完成。请完全退出 Steam 后重新启动游戏。")
                    : "操作完成，但有 " + failed + " 个游戏失败。请查看下方日志。",
                restore ? "还原" : "安装",
                MessageBoxButtons.OK,
                failed == 0 ? MessageBoxIcon.Information : MessageBoxIcon.Warning);
        }

        private void InstallGame(GameBox g)
        {
            bool sg = g.SaveGuard.Checked;
            bool uc = g.UseCycle.Checked;
            bool font = g.FontFix.Checked;
            bool thermal = g.Thermal.Checked;
            bool dllPlugins = g.Gravity.Checked || sg || uc || thermal;
            bool any = dllPlugins || font;
            if (!any)
            {
                Log("所有插件都未勾选，跳过。");
                return;
            }

            if (g.Gravity.Checked) Log("插件：重力枪 / 移植 DLL");
            if (sg) Log("插件：存档防崩溃");
            if (uc) Log("插件：usecycle 绑定示例");
            if (font) Log("插件：手电筒图标修复");
            if (thermal) Log("插件：热成像夜视（client.dll + server.dll 成对替换）");

            switch (g.Kind)
            {
                case GameKind.HL2:
                    InstallHL2(g.Path, dllPlugins, sg, uc, font, thermal);
                    break;
                case GameKind.RtB:
                    InstallRtB(g.Path, dllPlugins, sg, uc, font);
                    break;
                case GameKind.Swelter:
                    InstallSwelter(g.Path, dllPlugins, sg, uc, font);
                    break;
                case GameKind.TWHL:
                    InstallTWHL(g.Path, dllPlugins, sg, uc, font);
                    break;
            }
        }

        private void InstallHL2(string root, bool dllPlugins, bool sg, bool uc, bool font, bool thermal)
        {
            if (dllPlugins)
            {
                string[] dirs = { "hl2_complete", "episodic", "hl2", "lostcoast" };
                int deployed = 0;
                foreach (string d in dirs)
                {
                    string bin = Path.Combine(Path.Combine(root, d), "bin");
                    if (!Directory.Exists(bin)) continue;
                    bool hl2Build = (d == "hl2" || d == "lostcoast");
                    DeployDll(Path.Combine(bin, "server.dll"), hl2Build ? RES_HL2_HL2 : RES_HL2_EPISODIC);
                    if (thermal && DeployDll(Path.Combine(bin, "client.dll"), hl2Build ? RES_HL2_HL2_CLIENT : RES_HL2_EPISODIC_CLIENT))
                    {
                        DeployThermalAssets(Path.Combine(root, d));
                    }
                    deployed++;
                }
                if (deployed == 0) throw new Exception("没有找到任何可安装的 bin 目录。");

                foreach (string d in new string[] { "hl2_complete", "episodic", "hl2", "ep1", "ep2", "lostcoast" })
                {
                    string cfg = Path.Combine(Path.Combine(root, d), "cfg");
                    if (Directory.Exists(cfg)) UpdateAutoexec(cfg, sg, uc);
                }
            }

            if (font) PatchFontForGame(GameKind.HL2, root, "Half-Life 2");
        }

        // The thermal client reads its look-up table and glow materials from the
        // game's custom folder. Same layout deploy.sh uses, so a manual deploy and
        // the installer never disagree about where the assets live.
        private static readonly string[] ThermalAssets =
        {
            RES_THERMAL_LUT, RES_THERMAL_GLOW, RES_THERMAL_HALO
        };

        private static string ThermalAssetTarget(string gameDir, string resourceName)
        {
            string custom = Path.Combine(Path.Combine(gameDir, "custom"), "hl2dm_physgun");
            switch (resourceName)
            {
                case RES_THERMAL_LUT:
                    return Path.Combine(Path.Combine(Path.Combine(custom, "scripts"), "colorcorrection"), "thermalvision.raw");
                case RES_THERMAL_GLOW:
                    return Path.Combine(Path.Combine(Path.Combine(custom, "materials"), "dev"), "glow_color.vmt");
                default:
                    return Path.Combine(Path.Combine(Path.Combine(custom, "materials"), "dev"), "halo_add_to_screen.vmt");
            }
        }

        private void DeployThermalAssets(string gameDir)
        {
            foreach (string res in ThermalAssets)
            {
                string target = ThermalAssetTarget(gameDir, res);
                Directory.CreateDirectory(Path.GetDirectoryName(target));
                byte[] data = LoadPayload(res);
                File.WriteAllBytes(target, data);
                Log("已写入热成像素材（" + data.Length + " 字节）-> " + target);
            }
        }

        private void RemoveThermalAssets(string gameDir)
        {
            foreach (string res in ThermalAssets)
            {
                string target = ThermalAssetTarget(gameDir, res);
                if (!File.Exists(target)) continue;
                File.Delete(target);
                Log("已删除热成像素材：" + target);
            }
        }

        private void InstallRtB(string mod, bool dllPlugins, bool sg, bool uc, bool font)
        {
            if (dllPlugins)
            {
                DeployDll(Path.Combine(Path.Combine(mod, "bin"), "server.dll"), RES_RTBR);
                UpdateAutoexec(Path.Combine(mod, "cfg"), sg, uc);
            }
            if (sg) PatchFsIfPresent("RtB", FindSdkFsDll());
            if (font) PatchFontForGame(GameKind.RtB, mod, "RtB");
        }

        private void InstallSwelter(string root, bool dllPlugins, bool sg, bool uc, bool font)
        {
            if (dllPlugins)
            {
                string mod = Path.Combine(root, "Swelter");
                DeployDll(Path.Combine(Path.Combine(mod, "bin"), "server.dll"), RES_SWELTER);
                UpdateAutoexec(Path.Combine(mod, "cfg"), sg, uc);
            }
            if (sg) PatchFsIfPresent("Swelter", Path.Combine(Path.Combine(root, "bin"), "FileSystem_Stdio.dll"));
            if (font) PatchFontForGame(GameKind.Swelter, root, "Swelter");
        }

        private void InstallTWHL(string mod, bool dllPlugins, bool sg, bool uc, bool font)
        {
            if (dllPlugins)
            {
                string bin = Path.Combine(mod, "bin");
                DeployDll(Path.Combine(bin, "server.dll"), RES_TWHL_SERVER);
                DeployDll(Path.Combine(bin, "client.dll"), RES_TWHL_CLIENT);
                UpdateAutoexec(Path.Combine(mod, "cfg"), sg, uc);
            }
            if (sg) PatchFsIfPresent("TWHL", FindSdkFsDll());
            if (font) PatchFontForGame(GameKind.TWHL, mod, "TWHL");
        }

        private void RestoreGame(GameBox g)
        {
            switch (g.Kind)
            {
                case GameKind.HL2:
                    foreach (string d in new string[] { "hl2_complete", "episodic", "hl2", "lostcoast" })
                    {
                        string bin = Path.Combine(Path.Combine(g.Path, d), "bin");
                        if (Directory.Exists(bin))
                        {
                            RestoreDll(Path.Combine(bin, "server.dll"));
                            // A client.dll backup only exists if the installer
                            // installed thermal vision; without one the DLL may
                            // be a manual deploy and its assets stay.
                            string client = Path.Combine(bin, "client.dll");
                            if (FindBackup(client) != null)
                            {
                                RestoreDll(client);
                                RemoveThermalAssets(Path.Combine(g.Path, d));
                            }
                        }
                        string cfg = Path.Combine(Path.Combine(g.Path, d), "cfg");
                        if (Directory.Exists(cfg)) UpdateAutoexec(cfg, false, false);
                    }
                    foreach (string d in new string[] { "ep1", "ep2" })
                    {
                        string cfg = Path.Combine(Path.Combine(g.Path, d), "cfg");
                        if (Directory.Exists(cfg)) UpdateAutoexec(cfg, false, false);
                    }
                    break;

                case GameKind.RtB:
                    RestoreDll(Path.Combine(Path.Combine(g.Path, "bin"), "server.dll"));
                    UpdateAutoexec(Path.Combine(g.Path, "cfg"), false, false);
                    break;

                case GameKind.Swelter:
                    string mod = Path.Combine(g.Path, "Swelter");
                    RestoreDll(Path.Combine(Path.Combine(mod, "bin"), "server.dll"));
                    UpdateAutoexec(Path.Combine(mod, "cfg"), false, false);
                    break;

                case GameKind.TWHL:
                    RestoreDll(Path.Combine(Path.Combine(g.Path, "bin"), "server.dll"));
                    RestoreDll(Path.Combine(Path.Combine(g.Path, "bin"), "client.dll"));
                    UpdateAutoexec(Path.Combine(g.Path, "cfg"), false, false);
                    break;
            }
        }

        private static string GameName(GameKind kind)
        {
            switch (kind)
            {
                case GameKind.HL2: return "Half-Life 2 (2024)";
                case GameKind.RtB: return "RtB: Redux";
                case GameKind.Swelter: return "Swelter";
                case GameKind.TWHL: return "TWHL Tower: Source";
            }
            return "?";
        }

        // ------------------------------------------------------------------
        // DLL 备份 / 部署 / 还原
        // ------------------------------------------------------------------
        private bool DeployDll(string target, string resourceName)
        {
            string dir = Path.GetDirectoryName(target);
            if (dir == null || !Directory.Exists(dir))
            {
                Log("跳过（目录不存在）：" + target);
                return false;
            }
            if (!File.Exists(target) && FindBackup(target) == null)
            {
                Log("跳过（找不到原文件，也没有备份）：" + target);
                return false;
            }
            EnsureBackup(target);
            byte[] data = LoadPayload(resourceName);
            File.WriteAllBytes(target, data);
            Log("已部署 " + Path.GetFileName(target) + "（" + data.Length + " 字节）-> " + target);
            return true;
        }

        private void RestoreDll(string target)
        {
            string bak = FindBackup(target);
            if (bak == null)
            {
                Log("没有备份，跳过：" + target);
                return;
            }
            File.Copy(bak, target, true);
            Log("已还原 " + target + " <- " + Path.GetFileName(bak));
        }

        private static string FindBackup(string target)
        {
            string[] suffixes = { ".gg-orig", ".twhl-orig", ".orig" };
            foreach (string s in suffixes)
            {
                string b = target + s;
                if (File.Exists(b)) return b;
            }
            return null;
        }

        private void EnsureBackup(string target)
        {
            if (FindBackup(target) != null) return;
            if (!File.Exists(target)) return;
            string bak = target + ".gg-orig";
            File.Copy(target, bak, false);
            Log("已备份原版 -> " + bak);
        }

        private static byte[] LoadPayload(string name)
        {
            Assembly asm = Assembly.GetExecutingAssembly();
            using (Stream s = asm.GetManifestResourceStream(name))
            {
                if (s == null) throw new InvalidOperationException("安装包缺少内嵌资源：" + name);
                using (MemoryStream ms = new MemoryStream())
                {
                    byte[] buf = new byte[81920];
                    int n;
                    while ((n = s.Read(buf, 0, buf.Length)) > 0) ms.Write(buf, 0, n);
                    return ms.ToArray();
                }
            }
        }

        // ------------------------------------------------------------------
        // autoexec 设置
        // ------------------------------------------------------------------
        private void UpdateAutoexec(string cfgDir, bool saveguard, bool usecycle)
        {
            string path = Path.Combine(cfgDir, "autoexec.cfg");
            if (!Directory.Exists(cfgDir))
            {
                if (!saveguard && !usecycle) return;
                Directory.CreateDirectory(cfgDir);
            }

            string text = "";
            Encoding enc = Encoding.ASCII;
            if (File.Exists(path)) text = ReadTextFile(path, out enc);

            text = StripBlock(text, SG_BEGIN, SG_END);
            text = StripBlock(text, UC_BEGIN, UC_END);
            text = StripLegacyTwhlBlock(text);
            text = text.TrimEnd('\r', '\n');

            StringBuilder sb = new StringBuilder(text);
            if (saveguard)
            {
                if (sb.Length > 0) sb.Append("\r\n\r\n");
                sb.Append(SG_BLOCK);
            }
            if (usecycle)
            {
                if (sb.Length > 0) sb.Append("\r\n\r\n");
                sb.Append(UC_BLOCK);
            }
            if (sb.Length > 0) sb.Append("\r\n");

            File.WriteAllText(path, sb.ToString(), enc);
            if (saveguard || usecycle)
                Log("已更新 " + path + "（" + (saveguard ? "存档防崩溃" : "") + (saveguard && usecycle ? " + " : "") + (usecycle ? "usecycle 示例" : "") + "）");
            else
                Log("已清理 " + path + " 中本安装器写入的设置");
        }

        private static string StripBlock(string text, string begin, string end)
        {
            int i;
            while ((i = text.IndexOf(begin, StringComparison.Ordinal)) >= 0)
            {
                int j = text.IndexOf(end, i, StringComparison.Ordinal);
                if (j < 0)
                {
                    text = text.Substring(0, i);
                    break;
                }
                text = text.Substring(0, i) + text.Substring(j + end.Length);
            }
            return text;
        }

        private static string StripLegacyTwhlBlock(string text)
        {
            string[] lines = text.Replace("\r\n", "\n").Split('\n');
            List<string> outp = new List<string>();
            for (int i = 0; i < lines.Length; i++)
            {
                if (lines[i].Trim() == "// TWHL save settings")
                {
                    while (i + 1 < lines.Length && IsLegacyCvar(lines[i + 1].Trim())) i++;
                    continue;
                }
                outp.Add(lines[i]);
            }
            return string.Join("\r\n", outp.ToArray());
        }

        private static bool IsLegacyCvar(string line)
        {
            return line.StartsWith("sv_autosave") ||
                   line.StartsWith("twhl_no_trigger_autosave") ||
                   line.StartsWith("no_trigger_autosave") ||
                   line.StartsWith("save_screenshot") ||
                   line.StartsWith("save_async") ||
                   line.StartsWith("save_history_count");
        }

        private static string ReadTextFile(string path, out Encoding enc)
        {
            byte[] b = File.ReadAllBytes(path);
            if (b.Length >= 3 && b[0] == 0xEF && b[1] == 0xBB && b[2] == 0xBF)
            {
                enc = new UTF8Encoding(true);
                return enc.GetString(b, 3, b.Length - 3);
            }
            bool ascii = true;
            for (int i = 0; i < b.Length; i++)
            {
                if (b[i] >= 0x80) { ascii = false; break; }
            }
            if (ascii)
            {
                enc = Encoding.ASCII;
                return enc.GetString(b);
            }
            enc = Encoding.Default;
            return enc.GetString(b);
        }

        // ------------------------------------------------------------------
        // vguimatsurface.dll 手电筒图标补丁（GetGlyphOutlineA -> W）
        // ------------------------------------------------------------------
        private string FindSdkVguiSurface()
        {
            foreach (string lib in _libraries)
            {
                string p = Path.Combine(
                    Path.Combine(lib, "steamapps"),
                    Path.Combine("common", "Source SDK Base 2013 Singleplayer"));
                p = Path.Combine(Path.Combine(p, "bin"), "vguimatsurface.dll");
                if (File.Exists(p)) return p;
            }
            return null;
        }

        private void PatchFontForGame(GameKind kind, string p, string label)
        {
            List<string> targets = new List<string>();
            switch (kind)
            {
                case GameKind.HL2:
                    AddFontTarget(targets, Path.Combine(Path.Combine(p, "bin"), "vguimatsurface.dll"));
                    break;
                case GameKind.Swelter:
                    AddFontTarget(targets, Path.Combine(Path.Combine(p, "bin"), "vguimatsurface.dll"));
                    AddFontTarget(targets, Path.Combine(Path.Combine(Path.Combine(p, "Swelter"), "bin"), "vguimatsurface.dll"));
                    break;
                case GameKind.RtB:
                case GameKind.TWHL:
                    bool local = AddFontTarget(targets, Path.Combine(Path.Combine(p, "bin"), "vguimatsurface.dll"));
                    if (!local) AddFontTarget(targets, FindSdkVguiSurface());
                    break;
            }
            if (targets.Count == 0)
            {
                Log("未找到 " + label + " 的 vguimatsurface.dll，跳过手电筒图标修复");
                return;
            }
            foreach (string t in targets) PatchFontDll(t);
        }

        private static bool AddFontTarget(List<string> list, string path)
        {
            if (path != null && File.Exists(path) && !list.Contains(path))
            {
                list.Add(path);
                return true;
            }
            return false;
        }

        private void PatchFontDll(string dllPath)
        {
            byte[] b = File.ReadAllBytes(dllPath);
            int aOff;
            bool hasW;
            FindGlyphImport(b, out aOff, out hasW);

            if (aOff < 0)
            {
                if (hasW) Log("手电筒图标修复已启用：" + dllPath);
                else Log("vguimatsurface.dll 未找到 GetGlyphOutlineA 导入，跳过：" + dllPath);
                return;
            }

            EnsureBackup(dllPath);
            b[aOff] = (byte)'W';
            File.WriteAllBytes(dllPath, b);
            Log("已修复手电筒图标（DBCS 代码页显示 ↓）：" + dllPath);
        }

        // 在导入表里找 gdi32!GetGlyphOutlineA：aNameOff 指向名字最后一个字符。
        private static void FindGlyphImport(byte[] b, out int aNameOff, out bool hasW)
        {
            aNameOff = -1;
            hasW = false;
            if (b.Length < 0x40 || b[0] != (byte)'M' || b[1] != (byte)'Z') return;

            int pe = BitConverter.ToInt32(b, 0x3C);
            if (pe < 0 || pe + 24 > b.Length) return;
            if (b[pe] != (byte)'P' || b[pe + 1] != (byte)'E') return;

            int numSect = BitConverter.ToUInt16(b, pe + 6);
            int optSize = BitConverter.ToUInt16(b, pe + 20);
            int opt = pe + 24;
            if (opt + 2 > b.Length) return;

            ushort magic = BitConverter.ToUInt16(b, opt);
            bool plus = magic == 0x20B;
            if (!plus && magic != 0x10B) return;

            int dd = opt + (plus ? 112 : 96);
            if (dd + 16 > b.Length) return;
            int impRva = BitConverter.ToInt32(b, dd + 8);
            if (impRva <= 0) return;

            int sectOff = opt + optSize;
            int desc = PeRvaToOff(b, sectOff, numSect, impRva);
            if (desc < 0) return;

            int stride = plus ? 8 : 4;
            for (int d = 0; d < 4096; d++)
            {
                int o = desc + 20 * d;
                if (o + 20 > b.Length) break;
                uint oft = BitConverter.ToUInt32(b, o);
                uint dllRva = BitConverter.ToUInt32(b, o + 12);
                uint ft = BitConverter.ToUInt32(b, o + 16);
                if (oft == 0 && dllRva == 0 && ft == 0) break;

                int dllOff = PeRvaToOff(b, sectOff, numSect, (int)dllRva);
                string dll = dllOff >= 0 ? ReadAscii(b, dllOff, 64) : "";
                if (!dll.ToLowerInvariant().StartsWith("gdi32")) continue;

                uint thunkRva = oft != 0 ? oft : ft;
                int thunkOff = PeRvaToOff(b, sectOff, numSect, (int)thunkRva);
                if (thunkOff < 0) continue;

                for (int i = 0; i < 65536; i++)
                {
                    int e = thunkOff + stride * i;
                    if (e + stride > b.Length) break;
                    ulong ent = plus
                        ? BitConverter.ToUInt64(b, e)
                        : BitConverter.ToUInt32(b, e);
                    if (ent == 0) break;

                    bool ordinal = plus
                        ? (ent & 0x8000000000000000UL) != 0
                        : (ent & 0x80000000U) != 0;
                    if (ordinal) continue;

                    int nameOff = PeRvaToOff(b, sectOff, numSect, (int)(ent & 0x7FFFFFFFUL));
                    if (nameOff < 0) continue;
                    string fn = ReadAscii(b, nameOff + 2, 128);
                    if (fn == "GetGlyphOutlineW") hasW = true;
                    if (fn == "GetGlyphOutlineA") aNameOff = nameOff + 2 + fn.Length - 1;
                }
            }
        }

        private static int PeRvaToOff(byte[] b, int sectOff, int numSect, int rva)
        {
            for (int i = 0; i < numSect; i++)
            {
                int s = sectOff + 40 * i;
                if (s + 40 > b.Length) break;
                uint va = BitConverter.ToUInt32(b, s + 12);
                uint vsize = BitConverter.ToUInt32(b, s + 8);
                uint rawSize = BitConverter.ToUInt32(b, s + 16);
                uint rawPtr = BitConverter.ToUInt32(b, s + 20);
                uint span = Math.Max(vsize, rawSize);
                if (va <= (uint)rva && (uint)rva < va + span)
                {
                    int off = (int)(rawPtr + ((uint)rva - va));
                    if (off >= 0 && off < b.Length) return off;
                }
            }
            return -1;
        }

        private static string ReadAscii(byte[] b, int off, int max)
        {
            if (off < 0 || off >= b.Length) return "";
            int end = off;
            while (end < b.Length && end - off < max && b[end] != 0) end++;
            return Encoding.ASCII.GetString(b, off, end - off);
        }

        // ------------------------------------------------------------------
        // FileSystem_Stdio.dll UNC 补丁
        // ------------------------------------------------------------------
        private string FindSdkFsDll()
        {
            foreach (string lib in _libraries)
            {
                string p = Path.Combine(
                    Path.Combine(lib, "steamapps"),
                    Path.Combine("common", "Source SDK Base 2013 Singleplayer"));
                p = Path.Combine(Path.Combine(p, "bin"), "FileSystem_Stdio.dll");
                if (File.Exists(p)) return p;
            }
            return null;
        }

        private void PatchFsIfPresent(string label, string dll)
        {
            if (dll == null || !File.Exists(dll))
            {
                Log("未找到 " + label + " 的 FileSystem_Stdio.dll，跳过存档路径优化");
                return;
            }
            PatchFsDll(dll);
        }

        private void PatchFsDll(string dllPath)
        {
            byte[] b = File.ReadAllBytes(dllPath);
            bool buildOk = b.Length == FsExpectSize &&
                SliceEquals(b, FsVStrncpyOff, FsVStrncpyHead);

            int state = -1; // -1 未知 0 原版 1 已打
            if (SliceEquals(b, FsCallOff, FsOrigCall)) state = 0;
            else if (SliceEquals(b, FsCallOff, FsNewCall)) state = 1;

            if (!buildOk)
            {
                Log("FileSystem_Stdio.dll 版本不匹配（大小 " + b.Length + "），跳过存档路径优化");
                return;
            }
            if (state < 0)
            {
                Log("FileSystem_Stdio.dll 调用点无法识别，跳过");
                return;
            }
            if (state == 1 && SliceEquals(b, FsCaveOff, FsCave))
            {
                Log("存档路径优化已启用：" + dllPath);
                return;
            }
            if (state == 0 && !SliceAllZero(b, FsCaveOff, FsCave.Length))
            {
                Log("FileSystem_Stdio.dll 代码洞不空，跳过");
                return;
            }

            EnsureBackup(dllPath);
            Array.Copy(FsCave, 0, b, FsCaveOff, FsCave.Length);
            Array.Copy(FsNewCall, 0, b, FsCallOff, FsNewCall.Length);
            File.WriteAllBytes(dllPath, b);
            Log("已优化存档路径（Save 不再卡顿数秒）：" + dllPath);
        }

        private static bool SliceEquals(byte[] data, int off, byte[] want)
        {
            if (data.Length < off + want.Length) return false;
            for (int i = 0; i < want.Length; i++)
                if (data[off + i] != want[i]) return false;
            return true;
        }

        private static bool SliceAllZero(byte[] data, int off, int len)
        {
            if (data.Length < off + len) return false;
            for (int i = 0; i < len; i++)
                if (data[off + i] != 0) return false;
            return true;
        }

        // ------------------------------------------------------------------
        // 日志
        // ------------------------------------------------------------------
        private void Log(string s)
        {
            _log.AppendText(s + "\r\n");
            _log.SelectionStart = _log.TextLength;
            _log.ScrollToCaret();
            Application.DoEvents();
        }

        private void SetStatus(int pct, string text)
        {
            if (pct < 0) pct = 0;
            if (pct > 100) pct = 100;
            _bar.Value = pct;
            _status.Text = pct + "%  " + text;
            Application.DoEvents();
        }
    }
}
