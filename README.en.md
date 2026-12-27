<div align="center">
  <img src="Akis.png" width="80" alt="Starlit Akış">
  <h1>Starlit Akış</h1>
  <p>A Windows video player with a Turkish interface, built for long recordings and frame-by-frame review.</p>
  <p><a href="https://github.com/hfatih/Starlit-Akis/releases/latest/download/Starlit-Akis-Setup-x64.msi"><strong>Install for Windows x64</strong></a> · <a href="https://github.com/hfatih/Starlit-Akis/releases/latest/download/Starlit-Akis-Portable-x64.zip">Portable ZIP</a> · <a href="README.md">Türkçe</a></p>
  <img src="docs/playback.png" width="920" alt="Playing a frame counter test clip with speed controls visible">
</div>

## Install

On Windows 10 or 11 x64, run the per-user MSI or extract the full ZIP to a writable folder and launch `Akis.exe`. The playback engine is included. The files are unsigned. You can compare the SHA-256 hash of your download with [the published checksums](https://github.com/hfatih/Starlit-Akis/releases/latest/download/SHA256SUMS.txt).

## Watching a recording

Drop a file into the window. Press **F** for fullscreen or drag the picture to another display. Click the speaker to mute or use the volume slider directly. Select **1×** to adjust speed from 0.25× to 4×. Press **Backspace** to reset.

| Keys | Action |
| --- | --- |
| Ctrl + G, Ctrl + Z | Jump to a timestamp, undo a seek |
| Ctrl + B, Ctrl + K | Add a bookmark, browse bookmarks |
| Comma, period | Previous or next frame |
| Ctrl + L | Set the start and end of a loop, then clear it |
| Ctrl + J, Ctrl + R | Load subtitles, open the ten-band equalizer |
| Ctrl + M, Ctrl + T | Mini player, appearance |
| F2 | Show source FPS, refresh rate, decoder and frame drops |
| F3, F4, F5 | Automatic, performance, quality |
| Ctrl + Q | Save position and quit |

## Under the hood

The [Rust launcher](src/main.rs) uses native file dialogs and launches an unmodified mpv process. [Lua](Akis/portable_config/scripts/akis.lua) manages hardware decoding, caching and scaling. Dragging the timeline requests up to 15 keyframe seeks per second. Releasing it requests a precise seek. Timestamps and keyframe spacing affect accuracy.

When playback speed or resolution pushes up the workload, the automatic profile can use a lighter scaler. The [GLSL shader](Akis/portable_config/cam.glsl) samples the playing video behind the controls. It is disabled when they disappear. The test clip shown above has a 240 FPS source. Actual presentation depends on the display, hardware and file.

## Remove or update

Quit the player before updating or removing it. Use **Settings → Apps → Starlit Akış → Uninstall**. The MSI keeps user-created data such as bookmarks, screenshots and resume positions under `%LOCALAPPDATA%\Starlit Akis\portable_config`. To remove everything, save anything you want to keep and delete the remaining application folder. The portable version stores this directory beside its executable.

## Build

Use 64-bit PowerShell 7.2+, a current Rust MSVC toolchain and the Visual Studio C++ Build Tools with the Windows SDK. Run `pwsh -File ./package.ps1` from the repository root. The script verifies pinned mpv and WiX archives, runs the Rust tests, then creates an MSI, a ZIP and SHA-256 checksums in `dist/`.

[GPL-3.0-only](LICENSE) · [Third-party notices](THIRD-PARTY.md) · [Report a bug](https://github.com/hfatih/Starlit-Akis/issues/new)

[Code signing policy](docs/code-signing.md)
