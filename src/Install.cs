// SPDX-License-Identifier: GPL-3.0-only
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using Microsoft.Win32;

internal static class Install
{
    internal static readonly string[] Config = { "mpv.conf", "input.conf", "menu.conf" };
    internal static readonly string[] Files = Manifest();

    private static string[] Manifest()
    {
        using (var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("files"))
        using (var reader = new StreamReader(stream))
            return reader.ReadToEnd().Split(new[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries);
    }

    internal static bool IsMsi(string home)
    {
        string installed = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Starlit Akis");
        return String.Equals(home, installed, StringComparison.OrdinalIgnoreCase) &&
            Registry.GetValue(@"HKEY_CURRENT_USER\Software\Starlit\Akis\Files", "File_Akis_exe", null) != null;
    }

    internal static void CheckPath(string root, string name)
    {
        string path = root;
        foreach (string part in name.Split('\\'))
        {
            if (part == "" || part == "." || part == ".." || part.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0)
                throw new InvalidDataException("Illegal package path.");
            path = Path.Combine(path, part);
            try
            {
                if ((File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0)
                    throw new InvalidDataException("Linked application file.");
            }
            catch (FileNotFoundException) { }
            catch (DirectoryNotFoundException) { }
        }
    }

    internal static void Extract(Stream zip, string staging)
    {
        // Match against this build's own manifest. Never expand user data or
        // use an archive-supplied destination, even after verifying the digest.
        var remaining = new HashSet<string>(Files, StringComparer.Ordinal);
        using (var archive = new ZipArchive(zip, ZipArchiveMode.Read, true))
        {
            const string prefix = "Starlit-Akis/";
            long total = 0;
            foreach (var entry in archive.Entries)
            {
                if (!entry.FullName.StartsWith(prefix, StringComparison.Ordinal) ||
                    entry.FullName.Contains("\\") || entry.Length <= 0 ||
                    entry.Length > 512L * 1024 * 1024 - total)
                    throw new InvalidDataException("Invalid ZIP entry.");
                total += entry.Length;
                string name = entry.FullName.Substring(prefix.Length).Replace('/', '\\');
                if (!remaining.Remove(name)) throw new InvalidDataException("Unexpected ZIP entry.");
                CheckPath(staging, name);
                string path = Path.Combine(staging, name);
                Directory.CreateDirectory(Path.GetDirectoryName(path));
                entry.ExtractToFile(path);
                if (new FileInfo(path).Length != entry.Length) throw new InvalidDataException("Truncated ZIP entry.");
            }
        }
        if (remaining.Count != 0) throw new InvalidDataException("Incomplete package.");
    }

    internal static bool Customized(string name, string path)
    {
        if (!File.Exists(path)) return false;
        using (var embedded = Assembly.GetExecutingAssembly().GetManifestResourceStream(name))
        using (var input = File.OpenRead(path))
            return Release.Digest(input) != Release.Digest(embedded);
    }

    internal static void VerifyLauncher(string directory, Version expected)
    {
        var player = FileVersionInfo.GetVersionInfo(Path.Combine(directory, "Akis.exe"));
        if (player.ProductName != "Starlit Akış" || player.ProductVersion != expected.ToString(3))
            throw new InvalidDataException("Launcher version mismatch.");
    }

    internal static void Preflight(string home, int exceptPid)
    {
        foreach (string file in Files) CheckPath(home, file);
        foreach (string file in new[] { "mpv", "Akis.Defaults", "Akis" })
        {
            foreach (Process p in Process.GetProcessesByName(file))
            using (p)
            {
                try
                {
                    if (p.Id != exceptPid && String.Equals(p.MainModule.FileName, Path.Combine(home, file + ".exe"), StringComparison.OrdinalIgnoreCase))
                        throw new IOException("Application in use.");
                }
                catch (InvalidOperationException) { }
                catch (System.ComponentModel.Win32Exception) { }
            }
        }
    }

    internal static void PortableUpdate(string home, string staging, string backup, IEnumerable<string> files)
    {
        var done = new Stack<string>();
        try
        {
            foreach (string name in files)
            {
                CheckPath(home, name);
                string target = Path.Combine(home, name);
                if (Config.Contains(Path.GetFileName(name)) && Customized(Path.GetFileName(name), target)) continue;
                string source = Path.Combine(staging, name);
                string old = Path.Combine(backup, name);
                Directory.CreateDirectory(Path.GetDirectoryName(target));
                Directory.CreateDirectory(Path.GetDirectoryName(old));
                if (File.Exists(target))
                {
                    File.Move(target, old);
                    done.Push(name);
                    File.Move(source, target);
                }
                else
                {
                    File.Move(source, target);
                    done.Push(name);
                }
            }
        }
        catch
        {
            // Reverse only completed operations. Keep the backup if even one
            // file is locked during recovery.
            bool recovered = true;
            foreach (string name in done)
            {
                try
                {
                    string target = Path.Combine(home, name);
                    string old = Path.Combine(backup, name);
                    if (File.Exists(target)) File.Move(target, Path.Combine(staging, name));
                    if (File.Exists(old)) File.Move(old, target);
                }
                catch (IOException) { recovered = false; }
                catch (UnauthorizedAccessException) { recovered = false; }
            }
            if (!recovered) throw new RecoveryNeeded(backup);
            throw;
        }
    }

    internal sealed class RecoveryNeeded : IOException
    {
        internal RecoveryNeeded(string backup) : base(backup) { }
    }

    internal static void MsiUpdate(string home, string msi, string backup)
    {
        Directory.CreateDirectory(backup);
        foreach (string name in Config)
        {
            string path = Path.Combine(home, "portable_config", name);
            if (Customized(name, path)) File.Copy(path, Path.Combine(backup, name));
        }
        try
        {
            // MSI owns the product registration and the rollback transaction.
            using (var p = Process.Start(new ProcessStartInfo(Path.Combine(Environment.SystemDirectory, "msiexec.exe"),
                "/i \"" + msi + "\" /qn /norestart MSIRESTARTMANAGERCONTROL=Disable")
                { UseShellExecute = false, CreateNoWindow = true }))
            {
                p.WaitForExit();
                if (p.ExitCode != 0 && p.ExitCode != 3010) throw new IOException("Windows Installer " + p.ExitCode);
            }
        }
        finally
        {
            try
            {
                foreach (string name in Config)
                {
                    string saved = Path.Combine(backup, name);
                    if (File.Exists(saved)) File.Copy(saved, Path.Combine(home, "portable_config", name), true);
                }
            }
            catch (Exception) { throw new RecoveryNeeded(backup); }
        }
    }
}
