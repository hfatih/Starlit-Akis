# SPDX-License-Identifier: GPL-3.0-only
"""Register the installed player, repairing only a plain Akış stdio entry on confirmation."""
import json
from pathlib import Path
import shutil
import subprocess
import sys


def probe(args):
    """Verify the actual player-backed service before changing the registered command."""
    request = dict(jsonrpc="2.0", id=1, method="initialize", params=dict(
        protocolVersion="2025-06-18", capabilities={}, clientInfo=dict(name="akis-link", version="1")))
    try:
        result = subprocess.run([sys.executable, *args], input=(json.dumps(request)+"\n").encode(),
                                capture_output=True, check=True, timeout=25)
        service = json.loads(result.stdout)["result"]["serverInfo"]
        if service["name"] != "starlit-akis" or tuple(map(int, service["version"].split("."))) < (0, 9):
            raise ValueError("unsupported player")
        return service["version"]
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        sys.exit("Oynatıcıdaki MCP doğrulanamadı. Akış 0.9+ kurulumunu kontrol edin. Kayıt değiştirilmedi.")


def link(player):
    cli = shutil.which("codex")
    if not cli:
        sys.exit("Codex CLI bulunamadı.")
    script = Path(__file__).resolve().with_name("akis_mcp.py")
    args = ["-I", "-B", str(script), "--player", str(player), "--require-bundle"]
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
            print("Oynatıcıdaki Akış MCP doğrulandı.", probe(args))
            return
        existing = t.get("args") or []
        if (t["type"] != "stdio" or len(existing) < 5 or existing[5:] not in ([], ["--require-bundle"]) or existing[:2] != ["-I", "-B"]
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
    version = probe(args)
    subprocess.run([*command, "add", "akis", "--", sys.executable, *args], check=True)
    check = subprocess.run([*command, "get", "akis", "--json"], capture_output=True, check=True)
    if json.loads(check.stdout)["transport"]["args"] != args:
        sys.exit("Codex kaydı doğrulanamadı.")
    print("Oynatıcıdaki Akış MCP bağlandı.", version)
    print("Eski oturumda Codex ayarlarından Akış bağlantısını yenile. Videoda Ctrl+Alt+M ile paylaş.")


if __name__ == "__main__":
    link(Path(sys.argv[1]).resolve(strict=True))
