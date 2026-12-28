# SPDX-License-Identifier: GPL-3.0-only
"""Stable stdio entry point for Akış. Resolve the runtime shipped with this player."""
import argparse
import io
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import zipfile

REQUIRED = {"server.py", "audio_worker.py", "video_worker.py", "captions.py", "speakers.py",
            "backend.py", "separate.py", "motion.py"}


def unpack(data, folder):
    """Only regular Python modules in a fresh private directory."""
    if len(data) > 4 << 20:
        raise ValueError("bundle too large")
    with zipfile.ZipFile(io.BytesIO(data)) as package:
        seen = set()
        total = 0
        for item in package.infolist():
            name = item.filename
            total += item.file_size
            if (not name.isascii() or not name.endswith(".py") or not name[:-3].isidentifier()
                    or name.casefold() in seen or total > 8 << 20):
                raise ValueError("invalid bundle member")
            seen.add(name.casefold())
            (folder / name).write_bytes(package.read(item))
        if not REQUIRED.issubset(seen):
            raise ValueError("incomplete bundle")


class Runtime:
    def __init__(self, player):
        self.player = player
        self.updater = player.with_name("Akis.Update.exe")
        self.current = self.workspace = self.stamp = None

    def close(self):
        if self.current:
            job = self.current["respond"].__globals__.get("analysis")
            if job:
                job.close()
                job.worker.wait(timeout=10)
        if self.workspace:
            self.workspace.cleanup()
        self.current = self.workspace = self.stamp = None

    def refresh(self):
        try:
            stat = self.updater.stat()
            stamp = (stat.st_ino, stat.st_size, stat.st_mtime_ns)
        except FileNotFoundError:
            stamp = ()
        if self.current and self.stamp == stamp:
            return
        workspace = None
        source = Path(__file__).with_name("server.py")
        try:
            if stamp:
                result = subprocess.run([str(self.updater), "--mcp-bundle"],
                                        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, cwd=self.player.parent,
                                        creationflags=subprocess.CREATE_NO_WINDOW, timeout=12)
                if result.returncode == 0:
                    workspace = tempfile.TemporaryDirectory(prefix="akis-runtime-")
                    unpack(result.stdout, Path(workspace.name))
                    source = Path(workspace.name) / "server.py"
                elif result.stdout or result.returncode != 1:
                    raise ValueError("unexpected updater response")
                # 0.8 and earlier return 1 for unknown flags. Keep the adjacent
                # add-on available until the first player upgrade.
            fresh = runpy.run_path(str(source))
            if not callable(fresh.get("respond")):
                raise ValueError("no endpoint")
            fresh["respond"].__globals__["BUNDLED"] = workspace is not None
            self.close()
            self.workspace, self.current, self.stamp = workspace, fresh, stamp
        except Exception:
            if workspace:
                workspace.cleanup()
            raise


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--player", type=Path, required=True)
    player = args.parse_args().player.resolve()
    if player.name.lower() != "mpv.exe" or not player.is_file():
        args.error("Akış mpv.exe bulunamadı.")
    runtime = Runtime(player)
    try:
        for line in sys.stdin.buffer:
            try:
                request = json.loads(line)
            except (ValueError, RecursionError):
                response = {"jsonrpc": "2.0", "id": None,
                            "error": {"code": -32700, "message": "Parse error"}}
            else:
                try:
                    runtime.refresh()
                    response = runtime.current["respond"](player, request)
                except Exception:
                    if not isinstance(request, dict) or "id" not in request:
                        continue
                    response = {"jsonrpc": "2.0", "id": request["id"], "error": {
                        "code": -32603, "message": "Akış MCP paketi açılamadı. Güncellemenin tamamlanmasını bekleyin."}}
            if response is not None:
                sys.stdout.buffer.write(json.dumps(response, ensure_ascii=True).encode("ascii") + b"\n")
                sys.stdout.buffer.flush()
    finally:
        runtime.close()


if __name__ == "__main__":
    main()
