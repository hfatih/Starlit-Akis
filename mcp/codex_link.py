# SPDX-License-Identifier: GPL-3.0-only
"""Register the installed player, repairing only a plain Akış stdio entry on confirmation."""
import json
from pathlib import Path
import shutil
import subprocess
import sys


def link(player):
    cli = shutil.which("codex")
    if not cli:
        sys.exit("Codex CLI bulunamadı.")
    script = Path(__file__).resolve().with_name("akis_mcp.py")
    args = ["-I", "-B", str(script), "--player", str(player)]
    command = [cli, "mcp"]
    listing = subprocess.run([*command, "get", "akis", "--json"], capture_output=True)
    if listing.returncode and b"No MCP server named" not in listing.stderr:
        sys.exit("Codex kaydı okunamadı. Değişiklik yapılmadı.")
    old = json.loads(listing.stdout) if listing.returncode == 0 else None
    if old:
        t = old["transport"]
        if not old["enabled"]:
            sys.exit("Codex’te akis devre dışı. Mevcut tercih korunuyor.")
        if t["type"] == "stdio" and t["args"] == args and Path(t["command"]) == Path(sys.executable):
            print("Akış yolları doğru. Eski oturum açıksa Codex’i tamamen kapatıp yeniden başlat.")
            return
        existing = t.get("args") or []
        if (t["type"] != "stdio" or len(existing) != 5 or existing[:2] != ["-I", "-B"]
                or existing[3] != "--player" or Path(existing[2]).name != "akis_mcp.py"
                or Path(existing[4]).name.lower() != "mpv.exe"
                or any(t.get(k) for k in ("env", "env_vars", "cwd"))
                or any(old.get(k) is not None for k in ("enabled_tools", "disabled_tools",
                                                       "startup_timeout_sec", "tool_timeout_sec"))):
            sys.exit("Özel bir akis kaydı var. Ayarları korumak için değiştirilmedi.")
        print("Eski eklenti ve oynatıcı", existing[2], existing[4], sep="\n")
        print("Yeni eklenti ve oynatıcı", script, player, sep="\n")
        if input("Codex’teki Akış bağlantısı güncellensin mi? [E/h] ").strip().casefold() != "e":
            sys.exit("Mevcut bağlantı korundu.")
    subprocess.run([*command, "add", "akis", "--", sys.executable, *args], check=True)
    check = subprocess.run([*command, "get", "akis", "--json"], capture_output=True, check=True)
    if json.loads(check.stdout)["transport"]["args"] != args:
        sys.exit("Codex kaydı doğrulanamadı.")
    print("Akış bağlandı. Codex’i tamamen yeniden başlat. Videoda Ctrl+Alt+M ile paylaş.")


if __name__ == "__main__":
    link(Path(sys.argv[1]).resolve(strict=True))
