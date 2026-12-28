// SPDX-License-Identifier: GPL-3.0-only
using System;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Net;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;

[assembly: AssemblyTitle("Starlit Akış · Güncellemeler")]
[assembly: AssemblyProduct("Starlit Akış")]
[assembly: AssemblyVersion("AKIS_VERSION.0")]

internal static class Updater
{
    internal static readonly Version Current = new Version("AKIS_VERSION");
    private static readonly string Exe = Assembly.GetExecutingAssembly().Location;
    private static readonly string Home = Path.GetDirectoryName(Exe);
    private static readonly string Cache = Path.Combine(Environment.GetFolderPath(
        Environment.SpecialFolder.LocalApplicationData), "Starlit", "AkisUpdates");

    internal static void RequireNew(Version installed, Version requested, Version offered)
    {
        if (requested <= installed || requested != offered)
            throw new InvalidDataException("Version changed.");
    }

    internal static string PlayerDirectory(Process process)
    {
        string file = process.MainModule.FileName;
        if (!String.Equals(Path.GetFileName(file), "mpv.exe", StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException();
        string dir = Path.GetDirectoryName(file);
        Install.VerifyLauncher(dir, Current);
        return dir;
    }

    private static int Reply(string message)
    {
        Console.WriteLine(message);
        return message == "error" ? 1 : 0;
    }

    // Run a private copy so the updater itself can also be upgraded. Nothing
    // is passed through cmd.exe. Only numbers and a random event ID are sent.
    private static int Start(Version version, int pid, bool resume)
    {
        using (var player = Process.GetProcessById(pid))
        {
            if (version <= Current || !String.Equals(PlayerDirectory(player), Home, StringComparison.OrdinalIgnoreCase))
                return Reply("error");
        }
        Directory.CreateDirectory(Cache);
        string token = Guid.NewGuid().ToString("N");
        string runner = Path.Combine(Cache, "Update-" + token + ".exe");
        using (var signal = new EventWaitHandle(false, EventResetMode.ManualReset, @"Local\Akis-" + token))
        {
            ClearOldWorkers();
            File.Copy(Exe, runner);
            File.SetLastWriteTimeUtc(runner, DateTime.UtcNow);
            using (var p = Process.Start(new ProcessStartInfo(runner,
                "--worker " + version + " " + pid + " " + (resume ? "1" : "0") + " " + token)
                { UseShellExecute = true, WorkingDirectory = Cache }))
            {
                while (!signal.WaitOne(250))
                {
                    if (p.HasExited) return Reply(p.ExitCode == 2 ? "busy" : "error");
                }
                return Reply("ready");
            }
        }
    }

    private static void ClearOldWorkers()
    {
        try
        {
            if (!Directory.Exists(Cache)) return;
            foreach (var file in Directory.GetFiles(Cache, "Update-*.exe"))
            {
                string name = Path.GetFileNameWithoutExtension(file);
                Guid token;
                if (name.Length == 39 && Guid.TryParseExact(name.Substring(7), "N", out token) &&
                    File.GetLastWriteTimeUtc(file) < DateTime.UtcNow.AddHours(-1))
                    File.Delete(file);
            }
        }
        catch (IOException) { }
        catch (UnauthorizedAccessException) { }
    }

    private static void Restart(string home, bool resume)
    {
        string args = "";
        string last = Path.Combine(home, "portable_config", "son.txt");
        if (resume && File.Exists(last))
        {
            string path = File.ReadAllText(last).Trim();
            if (Path.IsPathRooted(path) && path.IndexOf('"') == -1 && File.Exists(path))
                args = "\"" + path + "\"";
        }
        Process.Start(new ProcessStartInfo(Path.Combine(home, "Akis.exe"), args)
            { WorkingDirectory = home, UseShellExecute = false });
    }

    private static bool ContainsLinks(string dir)
    {
        foreach (string folder in Directory.GetDirectories(dir))
            if ((File.GetAttributes(folder) & FileAttributes.ReparsePoint) != 0 || ContainsLinks(folder)) return true;
        return false;
    }

    internal static void Cleanup(string home, string temp)
    {
        if (!String.Equals(Path.GetDirectoryName(temp), home, StringComparison.OrdinalIgnoreCase) ||
            !Path.GetFileName(temp).StartsWith(".akis-update-", StringComparison.Ordinal)) return;
        // Windows can leave recently closed files pending deletion for a moment.
        for (int attempt = 0; ; attempt++)
        {
            if (!Directory.Exists(temp) || (File.GetAttributes(temp) & FileAttributes.ReparsePoint) != 0 ||
                ContainsLinks(temp)) return;
            try { Directory.Delete(temp, true); return; }
            catch (IOException)
            {
                if (attempt >= 4) throw;
                Thread.Sleep(75 << attempt);
            }
        }
    }

    private static int Worker(Version version, Process player, bool resume, EventWaitHandle ready)
    {
        string home = PlayerDirectory(player);
        bool msi = Install.IsMsi(home);
        string temp = Path.Combine(home, ".akis-update-" + Guid.NewGuid().ToString("N"));
        string staging = Path.Combine(temp, "new");
        string backup = Path.Combine(temp, "previous");
        bool keep = false, closed = false;
        try
        {
            Install.Preflight(home, player.Id);
            var latest = Release.Latest(msi);
            RequireNew(Current, version, latest.Version);
            Directory.CreateDirectory(staging);
            string package = Path.Combine(temp, latest.Package.name);
            latest.Download(package);
            using (var input = File.OpenRead(package))
            {
                latest.Verify(input);
                if (!msi)
                {
                    Install.Extract(input, staging);
                    Install.VerifyLauncher(staging, version);
                }
                if (player.HasExited) return 1;
                Install.Preflight(home, player.Id);
                // mpv explicitly saves its watch-later data and exits. Never
                // terminate a session on the user's behalf if it cannot close.
                ready.Set();
                if (!player.WaitForExit(45000)) return 1;
                closed = true;
                Install.Preflight(home, -1);
                Install.VerifyLauncher(home, Current);
                if (msi) Install.MsiUpdate(home, package, backup);
                else Install.PortableUpdate(home, staging, backup, Install.Files);
                Install.VerifyLauncher(home, version);
            }
            return 0;
        }
        catch (Install.RecoveryNeeded e)
        {
            keep = true;
            MessageBox.Show("Geri yükleme tamamlanamadı. Önceki dosyalar korundu.\n" + e.Message,
                "Akış · Güncelleme", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return 1;
        }
        catch (Exception)
        {
            if (closed)
                MessageBox.Show("Güncelleme tamamlanamadı. Akış sürümünü kontrol edip yeniden dene.",
                    "Akış · Güncelleme", MessageBoxButtons.OK, MessageBoxIcon.Information);
            return 1;
        }
        finally
        {
            if (!keep)
            {
                try { Cleanup(home, temp); } catch (IOException) { } catch (UnauthorizedAccessException) { }
                if (closed) Restart(home, resume);
            }
        }
    }

    [STAThread]
    private static int Main(string[] args)
    {
        try
        {
            ServicePointManager.SecurityProtocol = SecurityProtocolType.Tls12;
            // The stable stdio loader reads only the runtime carried by this
            // release. No network request or write to the player's directory.
            if (args.Length == 1 && args[0] == "--mcp-bundle")
            {
                using (var bundle = Assembly.GetExecutingAssembly().GetManifestResourceStream("mcp.zip"))
                using (var output = Console.OpenStandardOutput())
                {
                    if (bundle == null) return 3;
                    bundle.CopyTo(output);
                }
                return 0;
            }
            if (args.Length == 1 && args[0] == "--check")
            {
                ClearOldWorkers();
                var latest = Release.Latest(Install.IsMsi(Home));
                return Reply(latest.Version > Current ? latest.Version.ToString(3) : "current");
            }
            if (args.Length == 4 && args[0] == "--install")
            {
                bool first;
                using (new Mutex(true, @"Local\Starlit.Akis.Update", out first))
                    return first ? Start(Release.ParseVersion(args[1]), Int32.Parse(args[2], CultureInfo.InvariantCulture),
                        args[3] == "1") : Reply("busy");
            }
            Guid token;
            if (args.Length == 5 && args[0] == "--worker" && Guid.TryParseExact(args[4], "N", out token))
            {
                using (var ready = EventWaitHandle.OpenExisting(@"Local\Akis-" + token.ToString("N")))
                using (var player = Process.GetProcessById(Int32.Parse(args[2], CultureInfo.InvariantCulture)))
                    return Worker(Release.ParseVersion(args[1]), player, args[3] == "1", ready);
            }
        }
        catch (Exception) { return Reply("error"); }
        return 1;
    }
}
