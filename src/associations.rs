//! Per-user Windows integration. The installer owns its registration.
//! A portable copy registers only after explicit confirmation.
use rfd::{MessageButtons, MessageDialog, MessageDialogResult};
use std::io;
use std::path::Path;
use std::process::Command;
use windows_registry::{CURRENT_USER, Transaction};

const TABLE: &str = include_str!("../installer/associations.txt");
const COMMAND: &str = r"Software\Classes\Starlit.Akis.Video\shell\open\command";
const INSTALLER: &str = r"Software\Starlit\Akis";
const SETTINGS: &str = "ms-settings:defaultapps?registeredAppUser=Starlit%20Ak%C4%B1%C5%9F";

pub(super) fn extensions() -> Vec<&'static str> {
    include_str!("../installer/video-types.txt")
        .split_whitespace()
        .collect()
}

fn values(exe: &str) -> Vec<(String, String, String)> {
    let mut rows = Vec::new();
    for line in TABLE.lines() {
        let mut push = |row: &str| {
            let mut fields = row.splitn(3, '|');
            let path = fields.next().unwrap();
            let name = fields.next().unwrap();
            let value = fields.next().unwrap().replace("{exe}", exe);
            rows.push((path.to_owned(), name.to_owned(), value));
        };
        if line.contains("{ext}") {
            for ext in extensions() {
                push(&line.replace("{ext}", ext));
            }
        } else {
            push(line);
        }
    }
    rows
}

fn registered_command() -> Option<String> {
    CURRENT_USER.open(COMMAND).ok()?.get_string("").ok()
}

fn owned_by_installer() -> bool {
    CURRENT_USER
        .open(INSTALLER)
        .and_then(|key| key.get_u32("Associations"))
        .is_ok()
}

fn update(exe: &str, remove: bool) -> windows_registry::Result<()> {
    let transaction = Transaction::new()?;
    for (path, name, value) in values(exe) {
        let mut options = CURRENT_USER.options();
        options.transaction(&transaction).read().write();
        if remove {
            // Never delete a shared key or a value another app has replaced.
            if let Ok(key) = options.open(path)
                && key.get_string(&name).as_deref() == Ok(value.as_str())
            {
                key.remove_value(name)?;
            }
        } else {
            options.create().open(path)?.set_string(name, value)?;
        }
    }
    transaction.commit()
}

pub(super) fn guide(exe: &Path) -> io::Result<()> {
    if !prepare(exe, false)? {
        return Ok(());
    }
    let helper = exe.with_file_name("Akis.Defaults.exe");
    if helper.is_file() {
        Command::new(helper).spawn()?;
        return Ok(());
    }
    open_settings()
}

pub(super) fn settings(exe: &Path, remove: bool) -> io::Result<()> {
    if prepare(exe, remove)? && !remove {
        open_settings()?;
    }
    Ok(())
}

fn prepare(exe: &Path, remove: bool) -> io::Result<bool> {
    let exe = exe
        .to_str()
        .ok_or_else(|| io::Error::other("Geçersiz uygulama yolu."))?;
    let current = registered_command();
    let mine = current == Some(format!("\"{exe}\" \"%1\""));
    if remove {
        if !mine || owned_by_installer() {
            return Err(io::Error::other(
                "Bu taşınabilir kopyanın Windows kaydı yok. Kurulu sürümü Windows Ayarları’ndan kaldırabilirsiniz.",
            ));
        }
        update(exe, true).map_err(io::Error::other)?;
        return Ok(true);
    }
    if !owned_by_installer() && !mine {
        let text = if current.is_some() {
            "Diğer taşınabilir Akış kopyası yerine bu klasör Windows’a kaydedilsin mi?"
        } else {
            "Bu taşınabilir kopya Birlikte aç listesine eklensin mi? Varsayılan video türlerini Windows Ayarları’nda seçebilirsin."
        };
        let answer = MessageDialog::new()
            .set_title("Starlit Akış")
            .set_description(text)
            .set_buttons(MessageButtons::YesNo)
            .show();
        if answer != MessageDialogResult::Yes {
            return Ok(false);
        }
        update(exe, false).map_err(io::Error::other)?;
    }
    Ok(true)
}

fn open_settings() -> io::Result<()> {
    let explorer =
        std::env::var_os("WINDIR").ok_or_else(|| io::Error::other("Windows dizini bulunamadı."))?;
    Command::new(Path::new(&explorer).join("explorer.exe"))
        .arg(SETTINGS)
        .spawn()?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::collections::HashSet;

    #[test]
    fn file_dialog_and_windows_support_the_same_video_types() {
        let rows = values(r"C:\Akış & Film\Akis.exe");
        let types = extensions();
        assert_eq!(types.len(), 15);
        assert_eq!(types.iter().collect::<HashSet<_>>().len(), types.len());
        for ext in types {
            assert!(ext.chars().all(|c| c.is_ascii_alphanumeric()));
            assert!(
                rows.iter()
                    .any(|(k, n, v)| k.ends_with(r"\FileAssociations")
                        && n == &format!(".{ext}")
                        && v == "Starlit.Akis.Video")
            );
            assert!(
                rows.iter()
                    .any(|(k, n, _)| k.ends_with(r"\SupportedTypes") && n == &format!(".{ext}"))
            );
            assert!(rows.iter().any(|(k, n, _)| k
                == &format!(r"Software\Classes\.{ext}\OpenWithProgids")
                && n == "Starlit.Akis.Video"));
        }
    }

    #[test]
    fn windows_commands_quote_both_paths_and_leave_user_choices_alone() {
        let rows = values(r"C:\Akış & Film\Akis.exe");
        let mut count = 0;
        for (path, _, value) in rows {
            assert!(!path.contains("UserChoice"));
            if path.ends_with(r"\shell\open\command") {
                assert_eq!(value, "\"C:\\Akış & Film\\Akis.exe\" \"%1\"");
                count += 1;
            }
        }
        assert_eq!(count, 2);
    }
}
