// SPDX-License-Identifier: GPL-3.0-only
using System;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Text;
using System.Web.Script.Serialization;

internal static class UpdateTests
{
    private static int passed;

    private static void Check(bool ok, string label)
    {
        if (!ok) throw new Exception(label);
        passed++;
    }

    private static void Reject(Action action, string label)
    {
        try { action(); }
        catch (InvalidDataException) { passed++; return; }
        catch (InvalidOperationException) { passed++; return; }
        throw new Exception(label);
    }

    private static MemoryStream Zip(string extra)
    {
        var stream = new MemoryStream();
        using (var zip = new ZipArchive(stream, ZipArchiveMode.Create, true))
        {
            foreach (string name in Install.Files.Concat(extra == null ? new string[0] : new[] { extra }))
            {
                var entry = zip.CreateEntry("Starlit-Akis/" + name.Replace('\\', '/'));
                using (var writer = new StreamWriter(entry.Open())) writer.Write("new");
            }
        }
        stream.Position = 0;
        return stream;
    }

    private static void Write(string root, string name, string data)
    {
        string file = Path.Combine(root, name);
        Directory.CreateDirectory(Path.GetDirectoryName(file));
        File.WriteAllText(file, data);
    }

    private static string Read(string root, string name)
    {
        return File.ReadAllText(Path.Combine(root, name));
    }

    private static void Feeds()
    {
        var bytes = new MemoryStream(Encoding.UTF8.GetBytes("asset"));
        var digest = Release.Digest(bytes);
        var info = new Release.Info { tag_name = "v1.10.0", draft = false, prerelease = false,
            assets = new[] { Release.Portable, Release.Installer }.Select(name => new Release.Asset {
                name = name, size = bytes.Length, state = "uploaded", digest = digest,
                browser_download_url = Release.Downloads + "v1.10.0/" + name
            }).ToArray() };
        string sample = new JavaScriptSerializer().Serialize(info);
        var release = Release.Parse(sample, false);
        Check(release.Package.name == Release.Portable, "portable");
        Check(Release.Parse(sample, true).Package.name == Release.Installer, "MSI");
        Check(release.Version > new Version("1.9.9"), "numeric");
        release.Verify(bytes);
        bytes.WriteByte(30);
        Reject(() => release.Verify(bytes), "digest");
        Reject(() => release.Verify(new MemoryStream()), "length");
        Reject(() => Release.Parse(sample.Replace("false", "true"), false), "pre-release");
        Reject(() => Release.Parse(sample.Replace("v1.10.0", "v1.10.0-rc1"), false), "suffix");
        Reject(() => Release.Parse(sample.Replace("github.com", "example.org"), false), "third party");
        Reject(() => Release.Parse(sample.Replace("uploaded", "partial"), false), "incomplete upload");
        Reject(() => Release.Parse(sample.Replace("sha256:", "unknown:"), false), "missing digest");
        Reject(() => Release.Parse(sample.Replace(Release.Portable, "different.zip"), false), "wrong ZIP");
        Reject(() => Release.Parse(sample.Replace(Release.Installer, Release.Portable), false), "ambiguous ZIP");
        Reject(() => Release.Parse("{}", false), "malformed feed");
        Check(!Release.TrustedRedirect(new Uri("http://github.com/release")), "HTTPS");
        Check(!Release.TrustedRedirect(new Uri("https://github.com.invalid/")), "lookalike");
        Check(Release.TrustedRedirect(new Uri("https://release-assets.githubusercontent.com/a")), "CDN");
        var old = new Version("1.9.0");
        Reject(() => Updater.RequireNew(old, old, old), "same version");
        Reject(() => Updater.RequireNew(release.Version, old, old), "downgrade");
        Reject(() => Updater.RequireNew(old, release.Version, new Version("2.0.0")), "different version");
        Updater.RequireNew(old, release.Version, release.Version);
    }

    private static void Files(string home)
    {
        var stage = Path.Combine(home, "stage");
        var backup = Path.Combine(home, "backup");
        string[] prefs = { "son.txt", "yer-imleri.json", "gorunum.json", "ses.txt", @"watch_later\A",
            @"Kareler\image.png", @"script-opts\settings.conf", "input.conf", "mpv.conf", "menu.conf" };
        foreach (string pref in prefs) Write(home, @"portable_config\" + pref, "personal");
        Write(home, "Akis.exe", "old");
        Write(home, @"portable_config\scripts\osc.lua", "old");
        using (var archive = Zip(null)) Install.Extract(archive, stage);
        Install.PortableUpdate(home, stage, backup, Install.Files);
        Check(Read(home, "Akis.exe") == "new", "new binary");
        Check(Read(home, @"portable_config\scripts\osc.lua") == "new", "new menu");
        Check(Read(backup, "Akis.exe") == "old", "old binary retained");
        foreach (string pref in prefs)
            Check(Read(home, @"portable_config\" + pref) == "personal", pref);
        foreach (string bad in new[] { "../escape", "portable_config/son.txt", "Akis.exe", "other.exe" })
        {
            using (var archive = Zip(bad))
                Reject(() => Install.Extract(archive, Path.Combine(home, Guid.NewGuid().ToString("N"))), bad);
        }
        Reject(() => Install.CheckPath(home, @"..\outside"), "outside");
        Reject(() => Install.CheckPath(home, "file:stream"), "stream");
        Write(stage, "Akis.exe", "broken");
        Write(stage, "added", "new");
        bool failed = false;
        try { Install.PortableUpdate(home, stage, Path.Combine(home,"rollback"),
            new[] { "Akis.exe", "added", "missing" }); }
        catch (FileNotFoundException) { failed = true; }
        Check(failed && Read(home, "Akis.exe") == "new", "rollback old binary");
        Check(!File.Exists(Path.Combine(home, "added")), "rollback new file");
        Check(Read(home, @"portable_config\yer-imleri.json") == "personal", "rollback prefs");
    }

    public static int Main()
    {
        string root = Path.GetDirectoryName(AssemblyPath());
        string test = Path.Combine(root, ".akis-update-" + Guid.NewGuid().ToString("N"));
        try
        {
            Feeds();
            Files(test);
            Console.WriteLine("{0} update checks passed", passed);
            return 0;
        }
        catch (Exception e) { Console.Error.WriteLine(e); return 1; }
        finally { Updater.Cleanup(root, test); }
    }

    private static string AssemblyPath() { return typeof(UpdateTests).Assembly.Location; }
}
