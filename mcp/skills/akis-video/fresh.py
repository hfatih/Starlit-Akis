# SPDX-License-Identifier: GPL-3.0-only
"""Open one fresh registered Akış stdio connection for a shared video (Python 3.11+)."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tomllib


def registered():
    config = Path(os.environ.get("CODEX_HOME") or Path.home()/".codex") / "config.toml"
    with config.open("rb") as source:
        spec = tomllib.load(source).get("mcp_servers", {}).get("akis", {})
    args = spec.get("args", [])
    interpreter = Path(spec.get("command", ""))
    # Respect disabled servers and tool restrictions. Only handle the standard
    # local registration. Never launch shell commands or accept a video path.
    if (not spec.get("enabled", True) or spec.get("disabled_tools") or "enabled_tools" in spec
            or spec.get("env") or spec.get("env_vars") or spec.get("cwd")
            or not interpreter.is_absolute() or interpreter.name.lower() != "python.exe"
            or len(args) < 5 or args[5:] not in ([], ["--require-bundle"])
            or args[:2] != ["-I", "-B"] or args[3] != "--player"
            or Path(args[2]).name != "akis_mcp.py" or Path(args[4]).name.lower() != "mpv.exe"
            or not all(p.is_file() and p.is_absolute() and not p.drive.startswith("\\")
                       for p in (interpreter, Path(args[2]), Path(args[4])))):
        sys.exit("Standart ve etkin bir yerel Akış kaydı gerekli. Codex-Bagla.cmd ile denetleyin.")
    return [str(interpreter), *args]


def read(client, options):
    def request(method, params):
        data = dict(jsonrpc="2.0", id=1, method=method, params=params)
        client.stdin.write((json.dumps(data)+"\n").encode())
        client.stdin.flush()
        for line in client.stdout:
            obj = json.loads(line)
            if "id" not in obj:
                continue
            if "error" in obj or not obj.get("result"):
                sys.exit("MCP bağlantısı yenilenemedi.")
            return obj["result"]
        sys.exit("MCP oturumu sona erdi.")

    def call(name, **args):
        data = request("tools/call", dict(name="akis_"+name, arguments=args))
        if data.get("isError"):
            sys.exit(data["content"][0]["text"])
        return data["content"]

    service = request("initialize", dict(protocolVersion="2025-06-18", capabilities={},
                      clientInfo=dict(name="akis-video", version="1")))["serverInfo"]
    client.stdin.write(b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
    client.stdin.flush()
    print(json.dumps(service), flush=True)
    state = json.loads(call("status")[0]["text"])
    print(json.dumps(state), flush=True)
    if not options.scan:
        return
    if not state.get("version_match") or state["mcp_source"] != "player":
        sys.exit("Oynatıcı ve sunucuyu güncelleyin.")
    if state.get("analysis"):
        sys.exit("Mevcut tarama sürüyor.")
    job = json.loads(call("analyze", mode=options.mode, detail="high", language=options.language)[0]["text"])
    cursor = 0
    while cursor is not None:
        parts = call("analysis", job_id=job["job_id"], index=cursor, limit=1, wait_seconds=20)
        info = json.loads(parts[0]["text"])
        if info["status"] not in ("running", "complete"):
            sys.exit("Tarama durdu.")
        print(json.dumps(parts), flush=True)
        cursor = info["next_index"]
    if info["status"] != "complete":
        sys.exit("Eksik tarama.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scan", action="store_true")
    parser.add_argument("--mode", choices=["auto", "visual", "all", "speech", "sounds"], default="auto")
    parser.add_argument("--language", default="auto")
    opts = parser.parse_args()
    with subprocess.Popen(registered(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          creationflags=subprocess.CREATE_NO_WINDOW) as child:
        try:
            read(child, opts)
        finally:
            child.stdin.close()
