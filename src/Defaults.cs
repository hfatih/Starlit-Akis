// SPDX-License-Identifier: GPL-3.0-only
// Windows owns the default. Read effective handlers and guide the user through Settings.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Automation;
using System.Windows.Forms;
using Microsoft.Win32;
using Forms = System.Windows.Forms;

[assembly: AssemblyTitle("Starlit Akış · Video türleri")]
[assembly: AssemblyProduct("Starlit Akış")]
[assembly: AssemblyCompany("Starlit")]
[assembly: AssemblyVersion("AKIS_VERSION.0")]

internal static class Defaults
{
    internal const string Name = "Starlit Akış";
    internal const string ProgId = "Starlit.Akis.Video";
    internal static readonly string[] Types = ReadTypes();

    private static string[] ReadTypes()
    {
        using (var s = Assembly.GetExecutingAssembly().GetManifestResourceStream("types"))
        using (var reader = new StreamReader(s))
            return reader.ReadToEnd().Split((char[])null, StringSplitOptions.RemoveEmptyEntries)
                .Select(x => "." + x).ToArray();
    }

    [DllImport("shlwapi.dll", CharSet = CharSet.Unicode, ExactSpelling = true)]
    private static extern int AssocQueryStringW(uint flags, uint kind, string extension,
        string verb, StringBuilder value, ref uint length);

    [DllImport("shell32.dll")]
    private static extern void SHChangeNotify(uint change, uint flags, IntPtr a, IntPtr b);

    private static string Query(string extension, uint kind)
    {
        uint length = 2048;
        var value = new StringBuilder((int)length);
        return AssocQueryStringW(0, kind, extension, "open", value, ref length) == 0 ? value.ToString() : "";
    }

    internal static string RegisteredPlayer()
    {
        string cmd = Registry.GetValue(@"HKEY_CURRENT_USER\Software\Classes\" + ProgId +
            @"\shell\open\command", "", "") as string;
        const string suffix = "\" \"%1\"";
        if (String.IsNullOrEmpty(cmd) || cmd.Length <= suffix.Length + 1 || !cmd.StartsWith("\"") || !cmd.EndsWith(suffix)) return null;
        string path = cmd.Substring(1, cmd.Length - suffix.Length - 1);
        return File.Exists(path) && String.Equals(Path.GetFileName(path), "Akis.exe",
            StringComparison.OrdinalIgnoreCase) ? path : null;
    }

    internal static bool IsOurs(string extension, string player)
    {
        if (player == null) return false;
        string target = Query(extension, 2); // ASSOCSTR_EXECUTABLE
        if (target.Length != 0) return String.Equals(target, player, StringComparison.OrdinalIgnoreCase);
        return String.Equals(Query(extension, 20), ProgId, StringComparison.OrdinalIgnoreCase);
    }

    internal static string[] Pending(string player)
    {
        return Types.Where(ext => !IsOurs(ext, player)).ToArray();
    }

    internal static void OpenSettings()
    {
        Process.Start(new ProcessStartInfo("ms-settings:defaultapps?registeredAppUser=" +
            Uri.EscapeDataString(Name)) { UseShellExecute = true });
    }

    [STAThread]
    private static int Main(string[] args)
    {
        if (args.Length == 1 && args[0] == "--refresh-shell")
        {
            SHChangeNotify(0x08000000, 0x1000, IntPtr.Zero, IntPtr.Zero);
            return 0;
        }
        if (args.Length == 1 && args[0] == "--status")
        {
            string path = RegisteredPlayer();
            foreach (string ext in Types) Console.WriteLine(ext + " " + (IsOurs(ext, path) ? "Akis" : "pending"));
            return path == null ? 1 : 0;
        }
        bool first;
        using (new Mutex(true, @"Local\Starlit.Akis.Defaults", out first))
        {
            if (!first) return 0;
            try
            {
                Application.EnableVisualStyles();
                Application.SetCompatibleTextRenderingDefault(false);
                string player = RegisteredPlayer();
                if (player == null) throw new InvalidOperationException("Önce Akış menüsünden video türlerini kaydet.");
                SHChangeNotify(0x08000000, 0x2000, IntPtr.Zero, IntPtr.Zero);
                using (var form = new ProgressWindow(player)) Application.Run(form);
                return 0;
            }
            catch (Exception ex)
            {
                MessageBox.Show(ex.Message, Name, MessageBoxButtons.OK, MessageBoxIcon.Information);
                return 1;
            }
        }
    }
}

// Navigation is limited to the visible Settings page for this app. No mouse,
// keyboard, private association data, or automatic confirmation of a default.
internal static class SettingsGuide
{
    [DllImport("user32.dll")] private static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] private static extern uint GetWindowThreadProcessId(IntPtr h, out int pid);

    internal static bool Matches(string label, string ext)
    {
        if (String.IsNullOrWhiteSpace(label)) return false;
        label = label.Trim();
        return label.StartsWith(ext, StringComparison.OrdinalIgnoreCase) &&
            (label.Length == ext.Length || " ,:;\r\n\t".IndexOf(label[ext.Length]) >= 0);
    }

    private static AutomationElement ButtonFor(AutomationElement e)
    {
        for (int i = 0; i < 5 && e != null; i++, e = TreeWalker.ControlViewWalker.GetParent(e))
        {
            if (e.Current.ControlType == ControlType.Button) return e;
            if (e.Current.ControlType == ControlType.Window) break;
        }
        return null;
    }

    private static bool IsSettings(IntPtr h)
    {
        int id;
        if (h == IntPtr.Zero || GetWindowThreadProcessId(h, out id) == 0) return false;
        using (var p = Process.GetProcessById(id))
            return p.ProcessName == "SystemSettings" || p.ProcessName == "ApplicationFrameHost";
    }

    private static bool InSettings(AutomationElement e)
    {
        using (var p = Process.GetProcessById(e.Current.ProcessId))
            return p.ProcessName == "SystemSettings";
    }

    // Select only a unique, exact player entry in the picker for the type we
    // just requested. The user always presses the Windows confirmation button.
    private static void SuggestPlayer(string extension, CancellationToken stop)
    {
        for (int i = 0; i < 7; i++)
        {
            if (stop.WaitHandle.WaitOne(270)) return;
            IntPtr h = GetForegroundWindow();
            int id;
            if (h == IntPtr.Zero || GetWindowThreadProcessId(h, out id) == 0) return;
            using (var p = Process.GetProcessById(id))
                if (p.ProcessName != "OpenWith" && p.ProcessName != "SystemSettings" &&
                    p.ProcessName != "ApplicationFrameHost") return;
            var root = AutomationElement.FromHandle(h);
            var items = root.FindAll(TreeScope.Descendants,
                new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.ListItem));
            var matches = items.Cast<AutomationElement>().Where(e =>
                e.Current.Name == Defaults.Name && !e.Current.IsOffscreen && e.Current.IsEnabled).ToList();
            if (matches.Count != 1) continue;
            var entry = matches[0];
            using (var p = Process.GetProcessById(entry.Current.ProcessId))
                if (p.ProcessName != "OpenWith" && p.ProcessName != "SystemSettings") return;
            var labels = root.FindAll(TreeScope.Descendants,
                new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Text));
            // The label needs to mention the extension in the chooser title,
            // not just in the Settings list behind it.
            if (!labels.Cast<AutomationElement>().Any(e => !e.Current.IsOffscreen &&
                IsTitle(e.Current.Name, extension))) continue;
            object pattern;
            if (!stop.IsCancellationRequested && h == GetForegroundWindow() &&
                entry.TryGetCurrentPattern(SelectionItemPattern.Pattern, out pattern))
                ((SelectionItemPattern)pattern).Select();
            return;
        }
    }

    internal static bool IsTitle(string label, string extension)
    {
        if (String.IsNullOrEmpty(label)) return false;
        string[] words = label.Split(new[] { ' ', '\t', '\n', '\r', '\u00a0', '"', '“', '”', '\'', '’', ':', '(', ')' },
            StringSplitOptions.RemoveEmptyEntries);
        return words.Length >= 3 && words.Contains(extension, StringComparer.OrdinalIgnoreCase);
    }

    internal static bool OpenNext(string extension, CancellationToken stop)
    {
        IntPtr h = GetForegroundWindow();
        if (!IsSettings(h) || stop.IsCancellationRequested) return false;
        var root = AutomationElement.FromHandle(h);
        var elements = root.FindAll(TreeScope.Descendants, new OrCondition(
            new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Text),
            new PropertyCondition(AutomationElement.ControlTypeProperty, ControlType.Button)));
        bool page = false;
        AutomationElement candidate = null;
        var seen = new HashSet<string>();
        foreach (AutomationElement e in elements)
        {
            if (stop.IsCancellationRequested) return false;
            string label = e.Current.Name;
            if (label == Defaults.Name && !e.Current.IsOffscreen && InSettings(e)) page = true;
            if (String.IsNullOrEmpty(label) || label[0] != '.') continue;
            string type = Defaults.Types.FirstOrDefault(x => Matches(label, x));
            if (type == null) continue;
            seen.Add(type);
            if (type == extension && candidate == null) candidate = ButtonFor(e);
        }
        if (!page || seen.Count < 2 || candidate == null || !candidate.Current.IsEnabled ||
            !InSettings(candidate) || stop.IsCancellationRequested || h != GetForegroundWindow()) return false;
        object pattern;
        if (candidate.Current.IsOffscreen &&
            candidate.TryGetCurrentPattern(ScrollItemPattern.Pattern, out pattern))
            ((ScrollItemPattern)pattern).ScrollIntoView();
        if (stop.IsCancellationRequested || h != GetForegroundWindow() ||
            !candidate.TryGetCurrentPattern(InvokePattern.Pattern, out pattern)) return false;
        ((InvokePattern)pattern).Invoke();
        try { SuggestPlayer(extension, stop); }
        catch (ElementNotAvailableException) { } // Picker closed while it was loading.
        return true;
    }
}

internal sealed class ProgressWindow : Form
{
    private readonly string player;
    private readonly Label count, hint;
    private readonly Button open;
    private readonly Forms.Timer tick = new Forms.Timer { Interval = 1400 };
    private readonly CancellationTokenSource stop = new CancellationTokenSource();
    private string last;
    private int tries;
    private DateTime lastProgress;
    private bool checking;

    internal ProgressWindow(string path)
    {
        player = path;
        Text = "Akış  ·  Video türleri";
        Icon = Icon.ExtractAssociatedIcon(player);
        Font = new Font("Segoe UI", 10);
        AutoScaleMode = AutoScaleMode.Dpi;
        FormBorderStyle = FormBorderStyle.FixedSingle;
        BackColor = Color.FromArgb(27, 29, 34);
        ForeColor = Color.White;
        ClientSize = new Size(304, 164);
        MaximizeBox = false;
        StartPosition = FormStartPosition.Manual;
        TopMost = true;
        count = new Label { Left = 16, Top = 12, Width = 278, Height = 30,
            Font = new Font("Segoe UI Semibold", 13), ForeColor = Color.FromArgb(255, 177, 191) };
        hint = new Label { Left = 16, Top = 47, Width = 276, Height = 65 };
        open = new Button { Left = 16, Top = 117, Width = 155, Height = 32, Text = "Ayarları aç", FlatStyle = FlatStyle.Flat };
        var close = new Button { Left = 182, Top = 117, Width = 105, Height = 32, Text = "Kapat", FlatStyle = FlatStyle.Flat };
        Controls.AddRange(new Control[] { count, hint, open, close });
        CancelButton = close;
        close.Click += delegate { Close(); };
        open.Click += delegate { last = null; Defaults.OpenSettings(); tick.Start(); };
        FormClosing += delegate { stop.Cancel(); tick.Stop(); };
        tick.Tick += async delegate { await RefreshState(false); };
        Shown += async delegate {
            Rectangle area = Screen.FromControl(this).WorkingArea;
            Location = new Point(area.Left + 16, Math.Max(area.Top, area.Bottom - Height - 16));
            await RefreshState(true);
        };
    }

    private async Task RefreshState(bool initial)
    {
        if (checking || stop.IsCancellationRequested) return;
        checking = true;
        try
        {
            string[] pending = Defaults.Pending(player);
            count.Text = (Defaults.Types.Length - pending.Length) + " / " + Defaults.Types.Length + "   video türü";
            if (pending.Length == 0)
            {
                hint.Text = "Tamamlandı. Tüm video türleri Starlit Akış ile açılacak.";
                open.Visible = false;
                tick.Stop();
                return;
            }
            string next = pending[0];
            if (next != last)
            {
                last = next;
                tries = 0;
                lastProgress = DateTime.UtcNow;
            }
            hint.Text = next.ToUpperInvariant() + " için Starlit Akış’ı seçip onayla. Açılmazsa Ayarlar’da bu uzantıya tıkla.";
            if (initial)
            {
                Defaults.OpenSettings();
                tick.Start();
            }
            else if (DateTime.UtcNow - lastProgress > TimeSpan.FromMinutes(5))
            {
                tick.Stop();
                hint.Text = "Yardımcı duraklatıldı. Devam etmek için Ayarları aç’a bas.";
            }
            else if (tries++ < 4)
            {
                if (await Task.Run(() => SettingsGuide.OpenNext(next, stop.Token))) tries = 4;
            }
        }
        catch (Exception)
        {
            // Older builds and virtualized lists can hide controls from accessibility.
            if (!stop.IsCancellationRequested)
            {
                hint.Text = "Windows Ayarları’nda Starlit Akış’ı aç. Kalan türleri oradan seçebilirsin.";
                tick.Start();
            }
        }
        finally { checking = false; }
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing) { stop.Cancel(); tick.Dispose(); }
        base.Dispose(disposing);
    }
}
