<div align="center">
  <img src="Akis.png" width="80" alt="Starlit Akış">
  <h1>Starlit Akış</h1>
  <p>A Windows video player with a Turkish interface, built for long recordings and frame-by-frame review.</p>
  <p><a href="https://github.com/hfatih/Starlit-Akis/releases/latest/download/Starlit-Akis-Setup-x64.msi"><strong>Install for Windows x64</strong></a> · <a href="https://github.com/hfatih/Starlit-Akis/releases/latest/download/Starlit-Akis-Portable-x64.zip">Portable ZIP</a> · <a href="https://github.com/hfatih/Starlit-Akis/releases/latest/download/Starlit-Akis-MCP.zip">MCP add-on</a> · <a href="README.md">Türkçe</a></p>
  <img src="docs/playback.png" width="920" alt="Playing a frame counter test clip with speed controls visible">
</div>

## [0.10.1](https://github.com/hfatih/Starlit-Akis/releases/tag/v0.10.1) · Overlapping speech and Codex connections

Akış checks overlapping voices using several short audio windows. It keeps the first transcript, shows which words recur at matching timestamps and lists alternative readings. An ellipsis marks a gap between words when the intervening speech is unclear.

The Codex connector checks the server bundled with the player before changing your registration. If it cannot load that bundle, it reports the problem instead of silently starting an older copy.

### Updating

1. Choose **Güncelle ve yeniden aç** in Akış. The player and its MCP server update together. Your settings, playback positions and installed models stay in place.
2. **If you use Codex**, extract the [MCP ZIP](https://github.com/hfatih/Starlit-Akis/releases/latest/download/Starlit-Akis-MCP.zip) into your existing add-on folder. Run **Codex-Bagla.cmd** once to switch to the new launcher and update the `skills/akis-video` folder.
3. If a chat still shows the previous version, toggle **akis** off and on in Codex’s MCP server settings. Share the video and ask for `akis_status` in a new message. Check that `version_match` is true and `mcp_source` is `player`.

### Video analysis

> $akis-video Review the whole video. Use numbered speakers, connect the dialogue to the action on screen and flag any uncertain passages.

Akış automatically divides the recording into sections. The [Codex skill](mcp/skills/akis-video/SKILL.md) reviews selected frames alongside time-aligned transcripts and sound events. Your playback position stays put.

- Request the entire video or a specific interval in one call. Requests longer than 30 seconds run in the background.
- Check progress, pause at section boundaries, resume on the same connection or cancel the scan.
- Use high detail for fast menus and short transitions. Whisper transcribes speech. YAMNet estimates which sounds are present.
- Akış retries gaps where it detects speech but gets no words. Remaining gaps include timestamps.
- In high detail, Conv-TasNet estimates two speech sources even from mono audio. Akış transcribes each candidate and separately checks stereo differences. Crosstalk can still produce misleading words.
- YuNet locates facial landmarks. Akış compares mouth motion with nearby movement during each line. A clear candidate includes a timestamp and a box. Dubbing, games and camera motion can mislead this estimate.
- Optional **GPU-Kur.cmd** adds about 1.3 GB of NVIDIA dependencies. For Whisper Large-v3 Turbo, **Turbo-Kur.cmd** downloads about 1.62 GB of model data and keeps Small installed. Whisper tries CUDA and falls back to CPU. Vision, OCR and audio separation run on CPU.
- Compare speech with a selected embedded text track or bright centered captions in the picture. High detail runs a second audio pass and suggests changes supported by both sources. The first transcript stays intact.
- Check both player and server versions in `akis_status`. Drop your player's `mpv.exe` onto `Codex-Bagla.cmd` to check changed paths and confirm a repair.
- WeSpeaker groups similar voices within a scan. Short or overlapping lines may be unassigned or attributed incorrectly.
- A shared video pauses on its final frame even in a playlist. Keep that window open to finish reading the scan.

**Moving from 0.8.0?** Follow the connection steps above, then run **Ses-Kur.cmd** to add about 20 MB of missing model files. Models, Python dependencies and the Codex skill update separately. [Setup](#inspect-video-with-an-ai-assistant) · [Seven tools](mcp/README.md)

### File and taskbar icons

<img align="right" src="docs/video-icon.png" width="84" height="84" alt="Akış logo centered on a white document">

Videos associated with Akış now use a document icon with the pink star logo in the center. Explorer still displays video thumbnails when available. Your default apps stay the same.

Windows groups player windows under **Starlit Akış** with its own star icon. If you pinned mpv manually, unpin that shortcut and pin the running Akış window.

**Using 0.4.2 or later?** Close other Akış windows and select **Ayarlar → Güncellemeler → Güncelle ve yeniden aç**.

### One-click updates

Akış checks GitHub for the latest stable release five seconds after launch and every six hours while running. When a new version is available, click **Güncelle** in the title bar. Downloads only start on your click. Close other Akış windows first.

- Open **Ayarlar → Güncellemeler** to check manually or turn off automatic checks. On the home screen, use the gear icon.
- The [updater](src/Updater.cs) chooses the MSI or the portable ZIP, verifies the version, size and SHA-256 against GitHub, then saves your playback position and restarts. Windows Installer manages MSI upgrades. The portable updater stages the package and attempts to roll back file replacement errors.
- Volume, appearance, bookmarks, screenshots, playback positions and customized `mpv.conf`, `input.conf` and `menu.conf` files are retained. With playback history disabled, Akış returns to its home screen. Temporary playlists are not restored.

Checks send no media paths or preferences. Local playback also works offline.

## Install or upgrade

On Windows 10 or 11 x64, run the per-user MSI or extract the full ZIP to a writable folder and launch `Akis.exe`. The playback engine is included. The files are unsigned. You can compare the SHA-256 hash of your download with [the published checksums](https://github.com/hfatih/Starlit-Akis/releases/latest/download/SHA256SUMS.txt).

**Upgrading from 0.4.1 or earlier** · Install 0.10.1 manually once to enable future in-app updates. Quit Akış and run the new MSI. For a portable update, extract the contents of the ZIP’s `Starlit-Akis` folder next to your existing `Akis.exe`. Keep the existing `portable_config` folder to preserve bookmarks and playback positions.

<a id="windows"></a>
## Set Akış as your default player

The MSI registers Akış for [15 video extensions](installer/video-types.txt) in **Open with** and **Default apps**. It leaves existing defaults unchanged. Right-click a video and use **Open with → Choose another app → Starlit Akış → Always** to change one type.

1. Right-click inside Akış and choose **Ayarlar → Videoları Akış’la aç**. The MSI also adds this shortcut to the Start menu.
2. The progress window counts the types that already open with Akış. The guide tries to open the next extension in Windows Settings. If it cannot find the control, click the extension shown in the progress window.
3. Confirm **Starlit Akış** in Windows for each type you want. Close the guide at any time and reopen it to continue.

The portable edition asks before registering with Windows. The installed edition takes precedence. Before moving or deleting a registered portable copy, remove its registration. Reopen the guide to register it at its new location.

For file types opened by default in Akış, Explorer shows a video thumbnail with the Akış badge when available. Enable **Display file icon on thumbnails** in Explorer to see the badge. Small icons and files without thumbnails use a document icon with a centered Akış logo.

Run these commands in the folder containing `Akis.exe`.

| Command | Action |
| --- | --- |
| `.\Akis.exe --videolari-akisla-ac` | Launch the [guide](src/Defaults.cs) and Windows Settings. |
| `.\Akis.exe --varsayilan` | Open Windows Settings without the guide. |
| `.\Akis.exe --simgeleri-yenile` | Refresh Explorer file icons without changing default apps. |
| `.\Akis.exe --kaydi-kaldir` | Remove this portable copy’s registration. |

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

## Inspect video with an AI assistant

1. Extract the [MCP add-on](https://github.com/hfatih/Starlit-Akis/releases/latest/download/Starlit-Akis-MCP.zip) to a permanent folder. Install Codex CLI, Python 3.13 x64 and the Windows Python launcher.
2. Run **Codex-Bagla.cmd**. For portable installations, drop the player’s `mpv.exe` onto that file. The first switch to the new launcher can ask for confirmation even if the paths are unchanged.
3. Run **Ses-Kur.cmd** to install or update the local Python environment for whole-video scans and audio analysis. Initial setup downloads about 520 MB of models plus dependencies. Single frames, subtitles and short storyboards work without this step.
4. Copy the bundled `skills\akis-video` directory into `%USERPROFILE%\.codex\skills\` or your custom `CODEX_HOME\skills` directory. Restart Codex.
5. Open a video and press **Ctrl+Alt+M**. Grant audio access separately under **Ayarlar → Yapay zekâ · MCP → Ses analizine izin ver**. Press the shortcut again to stop sharing.

Normal scans sample about three frames per second in 30-second sections. High detail samples about eight per second in 10-second sections. Each section shows up to nine selected frames. Brief events may be missed and speech or sound labels may be inaccurate.

Raw audio stays on your computer. Your connected client can send frames, subtitles, transcripts and labels to your model provider. Large results can spill to temporary storage. Revoking the relevant permission, changing files or closing the MCP connection clears the scan.

To remove the add-on, run `codex mcp remove akis` and remove the add-on and skill folders. Optionally remove `%LOCALAPPDATA%\Starlit-Akis-MCP\audio-v1`. See the [tool reference](mcp/README.md) for the stdio configuration.

## Under the hood

The [Rust launcher](src/main.rs) uses native file dialogs and launches an unmodified mpv process. [Lua](Akis/portable_config/scripts/akis.lua) manages hardware decoding, caching and scaling. Dragging the timeline requests up to 15 keyframe seeks per second. Releasing it requests a precise seek. Timestamps and keyframe spacing affect accuracy.

When playback speed or resolution pushes up the workload, the automatic profile can use a lighter scaler. The [GLSL shader](Akis/portable_config/cam.glsl) samples the playing video behind the controls. It is disabled when they disappear. The test clip shown above has a 240 FPS source. Actual presentation depends on the display, hardware and file.

## Remove or update

Quit the player before updating or removing it. Use **Settings → Apps → Starlit Akış → Uninstall**. The MSI keeps user-created data such as bookmarks, screenshots and resume positions under `%LOCALAPPDATA%\Starlit Akis\portable_config`. To remove everything, save anything you want to keep and delete the remaining application folder. The portable version stores this directory beside its executable.

## Build

Use 64-bit PowerShell 7.2+, a current Rust MSVC toolchain, .NET Framework 4.8 and the Visual Studio C++ Build Tools with the Windows SDK. Run `pwsh -File ./package.ps1` from the repository root. The script verifies pinned mpv and WiX archives, builds the guide with Windows’ .NET Framework compiler, runs the Rust, file type and [update tests](installer/UpdateTests.cs), then creates an MSI, portable and MCP ZIPs and SHA-256 checksums in `dist/`.

[GPL-3.0-only](LICENSE) · [Third-party notices](THIRD-PARTY.md) · [Report a bug](https://github.com/hfatih/Starlit-Akis/issues/new)

[Code signing policy](docs/code-signing.md)
