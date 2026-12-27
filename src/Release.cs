// SPDX-License-Identifier: GPL-3.0-only
using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;

// Only the official public repository and its immutable versioned asset names.
// No file names, paths, preferences or device IDs leave this computer.
internal sealed class Release
{
    internal const string Api = "https://api.github.com/repos/hfatih/Starlit-Akis/releases/latest";
    internal const string Downloads = "https://github.com/hfatih/Starlit-Akis/releases/download/";
    internal const string Portable = "Starlit-Akis-Portable-x64.zip";
    internal const string Installer = "Starlit-Akis-Setup-x64.msi";
    internal const int MaxBytes = 350 * 1024 * 1024;

    public sealed class Info
    {
        public string tag_name { get; set; }
        public bool? prerelease { get; set; }
        public bool? draft { get; set; }
        public Asset[] assets { get; set; }
    }

    public sealed class Asset
    {
        public string name { get; set; }
        public string browser_download_url { get; set; }
        public string digest { get; set; }
        public long size { get; set; }
        public string state { get; set; }
    }

    internal Version Version;
    internal Asset Package;

    internal static Version ParseVersion(string number)
    {
        Version result;
        if (number == null || !Regex.IsMatch(number, @"\A[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,5}\z") ||
            !Version.TryParse(number, out result) || result.ToString(3) != number ||
            result.Major > 255 || result.Minor > 255 || result.Build > 65535)
            throw new InvalidDataException("Unexpected version.");
        return result;
    }

    internal static Release Parse(string json, bool installed)
    {
        var info = new JavaScriptSerializer { MaxJsonLength = 1048576, RecursionLimit = 32 }.Deserialize<Info>(json);
        if (info == null || info.draft != false || info.prerelease != false || info.assets == null ||
            String.IsNullOrEmpty(info.tag_name) || info.tag_name[0] != 'v')
            throw new InvalidDataException("No stable release.");
        Version version = ParseVersion(info.tag_name.Substring(1));
        string name = installed ? Installer : Portable;
        var file = info.assets.Single(a => a != null && a.name == name);
        if (file.state != "uploaded" || file.size <= 0 || file.size > MaxBytes ||
            file.browser_download_url != Downloads + info.tag_name + "/" + name ||
            !Regex.IsMatch(file.digest ?? "", @"\Asha256:[0-9a-f]{64}\z"))
            throw new InvalidDataException("Unverified package.");
        return new Release { Version = version, Package = file };
    }

    internal static bool TrustedRedirect(Uri uri)
    {
        return uri.Scheme == Uri.UriSchemeHttps && uri.IsDefaultPort && uri.UserInfo == "" &&
            (uri.Host == "github.com" || uri.Host == "release-assets.githubusercontent.com" ||
             uri.Host == "objects.githubusercontent.com");
    }

    private static void Fetch(string address, Stream output, long limit, bool metadata)
    {
        var uri = new Uri(address);
        var elapsed = Stopwatch.StartNew();
        for (int hop = 0; hop < 5; hop++)
        {
            var request = (HttpWebRequest)WebRequest.Create(uri);
            request.UserAgent = "Starlit-Akis";
            request.AllowAutoRedirect = false;
            request.Timeout = request.ReadWriteTimeout = metadata ? 9000 : 30000;
            if (metadata) request.Accept = "application/vnd.github+json";
            using (var response = (HttpWebResponse)request.GetResponse())
            {
                int status = (int)response.StatusCode;
                if (!metadata && (status == 301 || status == 302 || status == 303 || status == 307 || status == 308))
                {
                    uri = new Uri(uri, response.Headers["Location"]);
                    if (!TrustedRedirect(uri)) throw new InvalidDataException("Unexpected redirect.");
                    continue;
                }
                if (status != 200 || response.ContentLength > limit) throw new InvalidDataException("Invalid response.");
                var bytes = new byte[65536];
                using (var input = response.GetResponseStream())
                {
                    int n;
                    while ((n = input.Read(bytes, 0, bytes.Length)) > 0)
                    {
                        if (elapsed.Elapsed.TotalSeconds > (metadata ? 18 : 600)) throw new TimeoutException();
                        if (output.Length + n > limit) throw new InvalidDataException("File too large.");
                        output.Write(bytes, 0, n);
                    }
                }
                return;
            }
        }
        throw new InvalidDataException("Too many redirects.");
    }

    internal static Release Latest(bool installed)
    {
        using (var stream = new MemoryStream())
        {
            Fetch(Api, stream, 1048576, true);
            return Parse(Encoding.UTF8.GetString(stream.ToArray()), installed);
        }
    }

    internal static string Digest(Stream stream)
    {
        using (var sha = SHA256.Create())
            return "sha256:" + BitConverter.ToString(sha.ComputeHash(stream)).Replace("-", "").ToLowerInvariant();
    }

    internal void Verify(Stream stream)
    {
        stream.Position = 0;
        if (stream.Length != Package.size || Digest(stream) != Package.digest)
            throw new InvalidDataException("SHA-256 mismatch.");
        stream.Position = 0;
    }

    internal void Download(string path)
    {
        using (var stream = new FileStream(path, FileMode.CreateNew, FileAccess.ReadWrite, FileShare.None))
        {
            Fetch(Package.browser_download_url, stream, Package.size, false);
            Verify(stream);
        }
    }
}
