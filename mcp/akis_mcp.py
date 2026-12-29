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
import time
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
    def __init__(self, player, require_bundle=False):
        self.require_bundle = require_bundle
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

    def fingerprint(self):
        try:
            stat = self.updater.stat()
            return stat.st_ino, stat.st_size, stat.st_mtime_ns
        except FileNotFoundError:
            return ()

    def refresh(self):
        # During atomic replacement the updater can be absent or locked briefly.
        # Never downgrade an active bundled connection to a stale adjacent copy.
        for attempt in range(4):
            stamp = self.fingerprint()
            if self.current and self.stamp == stamp:
                return False
            try:
                if not stamp and (self.workspace or self.require_bundle):
                    raise FileNotFoundError("player update in progress")
                self.load(stamp)
                return True
            except (OSError, zipfile.BadZipFile, ValueError):
                if attempt == 3:
                    raise
                time.sleep(.08 * (attempt + 1))

    def load(self, stamp):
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
                elif result.stdout or result.returncode != 1 or self.workspace or self.require_bundle:
                    raise ValueError("unexpected updater response")
                # 0.8 and earlier return 1 for unknown flags. Keep the adjacent
                # add-on available until the first player upgrade.
            if stamp != self.fingerprint():
                raise OSError("player changed while loading")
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
    args.add_argument("--require-bundle", action="store_true",
                      help="Use only the MCP service embedded in Akış 0.9 or newer.")
    options = args.parse_args()
    player = options.player.resolve()
    if player.name.lower() != "mpv.exe" or not player.is_file():
        args.error("Akış mpv.exe bulunamadı.")
    runtime = Runtime(player, options.require_bundle)
    initialized = False
    try:
        for line in sys.stdin.buffer:
            try:
                request = json.loads(line)
            except (ValueError, RecursionError):
                response = {"jsonrpc": "2.0", "id": None,
                            "error": {"code": -32700, "message": "Parse error"}}
            else:
                try:
                    changed = runtime.refresh()
                    if changed and initialized:
                        notice = {"jsonrpc": "2.0", "method": "notifications/tools/list_changed"}
                        sys.stdout.buffer.write(json.dumps(notice).encode("ascii") + b"\n")
                        sys.stdout.buffer.flush()
                    response = runtime.current["respond"](player, request)
                    if isinstance(request, dict) and request.get("method") == "notifications/initialized":
                        initialized = True
                except Exception:
                    if not isinstance(request, dict) or "id" not in request:
                        continue
                    response = {"jsonrpc": "2.0", "id": request["id"], "error": {
                        "code": -32603, "message": "Akış MCP paketi açılamadı. Güncellemeyi tamamlayın ve Akış 0.9+ yolunu denetleyin."}}
            if response is not None:
                sys.stdout.buffer.write(json.dumps(response, ensure_ascii=True).encode("ascii") + b"\n")
                sys.stdout.buffer.flush()
    finally:
        runtime.close()


if __name__ == "__main__":
    main()
