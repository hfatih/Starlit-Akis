#![windows_subsystem = "windows"]
#![forbid(unsafe_code)]

mod associations;

use std::env;
use std::io::{self, Write};
use std::path::{Path, PathBuf};
use std::process::{Command, ExitCode};

fn video_dialog() -> rfd::FileDialog {
    rfd::FileDialog::new()
        .set_title("Akış  ·  Video aç")
        .add_filter("Video", &associations::extensions())
        .add_filter("Tüm dosyalar", &["*"])
}

fn player(dir: &Path, files: &[PathBuf]) -> Command {
    let mut cmd = Command::new(dir.join("mpv.exe"));
    if files.is_empty() {
        cmd.args(["--idle=yes", "--force-window=immediate", "--geometry=59%"]);
    }
    cmd.arg("--").args(files);
    cmd
}

fn start() -> io::Result<()> {
    let exe = env::current_exe()?;
    let files: Vec<PathBuf> = env::args_os().skip(1).map(PathBuf::from).collect();
    if files.len() == 1 && files[0] == Path::new("--simgeleri-yenile") {
        return associations::refresh_icons(&exe, true);
    }
    // A locked-down registry must not prevent playback.
    let _ = associations::refresh_icons(&exe, false);
    if files.len() == 1 {
        let picks: Vec<PathBuf> = match files[0].to_str() {
            Some("--videolari-akisla-ac") => return associations::guide(&exe),
            Some("--varsayilan") => return associations::settings(&exe, false),
            Some("--kaydi-kaldir") => return associations::settings(&exe, true),
            Some("--sec") => video_dialog().pick_file().into_iter().collect(),
            Some("--ekle") => video_dialog()
                .set_title("Akış  ·  Listeye ekle")
                .pick_files()
                .unwrap_or_default(),
            Some("--altyazi") => rfd::FileDialog::new()
                .set_title("Akış  ·  Altyazı yükle")
                .add_filter(
                    "Altyazı",
                    &["srt", "ass", "ssa", "vtt", "sub", "idx", "sup"],
                )
                .pick_file()
                .into_iter()
                .collect(),
            _ => return launch(&files),
        };
        let mut out = io::stdout().lock();
        for file in picks {
            writeln!(out, "{}", file.to_string_lossy())?;
        }
        return Ok(());
    }
    launch(&files)
}

fn launch(files: &[PathBuf]) -> io::Result<()> {
    let app = env::current_exe()?;
    let dir = app
        .parent()
        .ok_or_else(|| io::Error::other("Uygulama dizini bulunamadı."))?;
    if let Some(missing) = files.iter().find(|p| !p.is_file()) {
        return Err(io::Error::other(format!(
            "Dosya bulunamadı\n{}",
            missing.display()
        )));
    }
    player(dir, files).spawn()?;
    Ok(())
}

fn main() -> ExitCode {
    if let Err(e) = start() {
        rfd::MessageDialog::new()
            .set_level(rfd::MessageLevel::Error)
            .set_title("Akış")
            .set_description(e.to_string())
            .show();
        return ExitCode::FAILURE;
    }
    ExitCode::SUCCESS
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn home_uses_the_standalone_window() {
        let cmd = player(Path::new("."), &[]);
        assert!(cmd.get_args().any(|a| a == "--idle=yes"));
    }
    #[test]
    fn keeps_paths_separate_from_options() {
        let paths = [
            PathBuf::from("D:\\Klipler\\Yayın 01.mp4"),
            PathBuf::from("--idle.mkv"),
        ];
        let cmd = player(Path::new("C:\\Akış"), &paths);
        assert_eq!(cmd.get_program(), Path::new("C:\\Akış\\mpv.exe"));
        let mut args = cmd.get_args();
        assert_eq!(args.next(), Some(std::ffi::OsStr::new("--")));
        assert!(args.eq(paths.iter().map(|p| p.as_os_str())));
    }
}
