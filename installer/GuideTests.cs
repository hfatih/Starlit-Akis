// SPDX-License-Identifier: GPL-3.0-only
using System;
using System.Linq;

static class GuideTests
{
    public static int Main()
    {
        var checks = new[] {
            Defaults.Types.Length == 15,
            Defaults.Types.Distinct().Count() == Defaults.Types.Length,
            Defaults.Types.All(x => x.StartsWith(".")),
            Defaults.Pending(null).SequenceEqual(Defaults.Types),
            SettingsGuide.Matches(" .MP4, Medya Oynatıcı", ".mp4"),
            SettingsGuide.Matches(".ts", ".ts"),
            !SettingsGuide.Matches(".tsv", ".ts"),
            !SettingsGuide.Matches(".mpeg4", ".mpeg"),
            !SettingsGuide.Matches("Başka bir .mp4", ".mp4"),
            !SettingsGuide.Matches("Starlit Akış", ".mp4"),
            SettingsGuide.IsTitle(".mp4 dosyaları için bir uygulama seçin", ".mp4"),
            SettingsGuide.IsTitle("Select a default app for .MP4 files", ".mp4"),
            !SettingsGuide.IsTitle(".mp4", ".mp4"),
            !SettingsGuide.IsTitle("Select an app for .m2ts", ".ts"),
            !SettingsGuide.IsTitle(null, ".mov")
        };
        Console.WriteLine("{0}/{1} Settings guide checks", checks.Count(ok => ok), checks.Length);
        return checks.All(ok => ok) ? 0 : 1;
    }
}
