# SPDX-License-Identifier: GPL-3.0-only
"""Windows integration smoke test. Use a non-private test clip at least 10 seconds long."""
import argparse
import base64
import json
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
PROBE = """
mp.register_event("playback-restart",function()
    local f=assert(io.open("ready","w"));f:write(mp.get_property("playlist-pos"));f:close()
end)
mp.add_periodic_timer(.05,function()
    local f=io.open("action","r")
    if not f then return end
    local action=f:read("*l");f:close();os.remove("action")
    if action=="share" then mp.commandv("keypress","Ctrl+Alt+m")
    elseif action=="audio" then mp.commandv("script-message-to","osc","mcp-audio")
    elseif action=="eof" then
        mp.commandv("seek",mp.get_property_number("duration")-.45,"absolute+exact")
        mp.set_property_bool("pause",false)
    elseif action=="restart" then
        mp.set_property_bool("pause",true)
        mp.commandv("seek",2.5,"absolute+exact")
    elseif action=="play" then mp.set_property_bool("pause",false)
    elseif action=="next" then mp.commandv("playlist-next")
    elseif action=="quit" then mp.commandv("quit") end
end)
mp.add_timeout(1200,function()mp.commandv("quit")end)
"""


def until(fn, condition=bool):
    deadline = time.monotonic() + 6
    while time.monotonic() < deadline:
        value = fn()
        if condition(value):
            return value
        time.sleep(.08)
    raise AssertionError(f"Timed out, last response: {str(value)[:240]}")


def exercise(folder, proc, server, test_audio, full):
    def rpc(method, params=None):
        request = dict(jsonrpc="2.0", id="test", method=method, params=params or {})
        server.stdin.write(json.dumps(request) + "\n")
        server.stdin.flush()
        response = json.loads(server.stdout.readline())
        assert response["id"] == "test"
        return response

    def call(name, **args):
        return rpc("tools/call", dict(name=name, arguments=args))

    def status():
        result = call("akis_status")["result"]
        return None if result.get("isError") else json.loads(result["content"][0]["text"])

    def action(name):
        (folder / "pending").write_text(name, encoding="ascii")
        (folder / "pending").rename(folder / "action")
        until(lambda: not (folder / "action").exists())
        assert proc.poll() is None

    def image(part):
        assert part["type"] == "image" and part["mimeType"] == "image/jpeg"
        jpg = base64.b64decode(part["data"], validate=True)
        assert jpg.startswith(b"\xff\xd8") and jpg.endswith(b"\xff\xd9")
        return jpg

    assert rpc("initialize", dict(protocolVersion="2025-06-18", capabilities={},
                                  clientInfo=dict(name="test", version="1")))["result"]["protocolVersion"] == "2025-06-18"
    server.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
    assert rpc("ping")["result"] == {}
    assert {t["name"] for t in rpc("tools/list")["result"]["tools"]} == {
        "akis_status", "akis_frame", "akis_storyboard", "akis_transcribe", "akis_sounds",
        "akis_analyze", "akis_analysis"}
    for invalid in (call("mpv_command"), call("akis_frame", path="private.mp4"),
                    call("akis_frame", seconds=True), call("akis_frame", seconds=-1),
                    call("akis_transcribe", duration_seconds=-1), call("akis_transcribe", language="bad"),
                    call("akis_analysis", job_id="wrong"), call("akis_analysis", job_id="a"*32, index=-1),
                    call("akis_analyze", source="any.mp4"), call("akis_analyze", detail="bad"),
                    call("akis_sounds", path="sample.wav"), call("akis_sounds", duration_seconds=0),
                    call("akis_storyboard", start_seconds=0, end_seconds=10, count=7)):
        assert invalid["error"]["code"] == -32602
    assert rpc("resources/read")["error"]["code"] == -32601
    until((folder / "ready").exists)
    assert status() is None and call("akis_frame")["result"]["isError"]
    print("PASS protocol, argument limits, no sharing by default")
    assert "Oynatıcı açık" in call("akis_status")["result"]["content"][0]["text"]
    action("share")
    before = until(status)
    assert before["paused"] and abs(before["position"] - 2.5) < .1, before
    assert before["subtitle"] == "Akış · Çığ Şölen", before
    assert "path" not in before and "pid" not in before
    assert before["mcp_version"] == "0.10.1" and not before["at_end"]
    assert before["player_version"] == before["mcp_version"]
    assert before["mcp_source"] == "player" and before["version_match"], before
    assert before["overlap_review"] is True
    assert not before["embedded_subtitle"]  # the temporary SRT must not be opened by the worker
    # A new stdio client can read a currently shared video without inheriting a job.
    with sp.Popen(server.args, cwd=folder, stdin=sp.PIPE, stdout=sp.PIPE, text=True,
                  encoding="utf8", creationflags=sp.CREATE_NO_WINDOW) as other:
        query = dict(jsonrpc="2.0", id=1, method="tools/call", params=dict(name="akis_status"))
        reply, _ = other.communicate(json.dumps(query) + "\n", timeout=12)
        assert json.loads(json.loads(reply)["result"]["content"][0]["text"]) == before
    print("PASS new client reconnected to same share, version and external subtitle isolation")
    print("PASS shortcut, media metadata, Unicode subtitles", ascii(before))
    current = image(call("akis_frame")["result"]["content"][1])
    later = image(call("akis_frame", seconds=7)["result"]["content"][1])
    assert later != current
    samples = call("akis_storyboard", start_seconds=1, end_seconds=9)["result"]["content"]
    assert len(samples) == 8 and len({image(p) for p in samples[1::2]}) == 4
    assert [p["text"].split("~")[1] for p in samples[::2]] == ["2.000 s","4.000 s","6.000 s","8.000 s"]
    assert status() == before
    assert call("akis_frame", seconds=before["duration"])["result"]["isError"]
    assert call("akis_storyboard", start_seconds=5, end_seconds=2)["result"]["isError"]
    assert not list(folder.rglob("*.jpg"))
    print("PASS current, timed and sampled JPEGs, untouched playhead, invalid ranges")
    assert not before["audio_shared"]
    assert all(call(t)["result"]["isError"] for t in ("akis_sounds", "akis_transcribe"))
    assert call("akis_analyze", mode="all")["result"]["isError"]
    assert call("akis_transcribe", duration_seconds=75)["result"]["isError"]
    if test_audio:
        def run_tool(name, **kwargs):
            response = call(name, **kwargs)["result"]
            assert not response.get("isError"), response
            return json.loads(response["content"][0]["text"]), response["content"][1:]

        visual, _ = run_tool("akis_analyze", start_seconds=1, duration_seconds=6, detail="high")
        assert visual["mode"] == "visual" and visual["chunk_seconds"] == 10
        info, parts = run_tool("akis_analysis", job_id=visual["job_id"], wait_seconds=25)
        page = json.loads(parts[0]["text"])
        assert info["next_index"] is None and info["status"] == "complete"
        assert page["start"] == 1 and page["end"] == 7 and len(page["frame_seconds"]) > 1
        assert page["sample_count"] > 10 and "segments" not in page and "events" not in page
        image(parts[1])
        print("PASS visual-only fallback, high detail time range")
        action("audio")
        until(status, lambda v: v and v["audio_shared"])
        for name, key in (("akis_transcribe", "segments"), ("akis_sounds", "events")):
            result = call(name, start_seconds=0, duration_seconds=10)["result"]
            assert not result.get("isError"), result
            data = json.loads(result["content"][0]["text"])
            assert data[key] and data["end"] <= 10.01
            assert all(0 <= row["start"] <= row["end"] <= 10.01 for row in data[key])
            print("PASS", name, len(data[key]), data.get("language"))
        long_job, _ = run_tool("akis_sounds", start_seconds=0, duration_seconds=62)
        assert long_job["end"] == min(before["duration"], 62) and long_job["mode"] == "sounds"
        job = long_job["job_id"]
        info, _ = run_tool("akis_analysis", job_id=job, action="pause")
        assert info["status"] in ("paused", "complete")
        run_tool("akis_analysis", job_id=job, action="resume")
        cursor = 0
        while cursor is not None:
            info, parts = run_tool("akis_analysis", job_id=job, index=cursor, wait_seconds=25)
            assert parts and info["status"] != "failed"
            for item in parts:
                chunk = json.loads(item["text"])
                assert chunk["index"] == cursor and chunk["start"] == 30 * cursor
                assert chunk["end"] <= long_job["end"] and "frame_seconds" not in chunk
                cursor += 1
            assert cursor == info["next_index"] or (cursor == info["total"] and info["next_index"] is None)
            cursor = info["next_index"]
        assert info["processed_until"] == long_job["end"]
        run_tool("akis_analysis", job_id=job, action="cancel")
        assert call("akis_analysis", job_id=job)["result"]["isError"]
        combined, _ = run_tool("akis_analyze", mode="all")
        assert combined["video"] and combined["audio"] and combined["end"] == before["duration"]
        job = combined["job_id"]
        action("audio")
        until(status, lambda s: s == before)
        assert call("akis_analysis", job_id=job)["result"]["isError"]
        action("audio")
        until(status, lambda s: s and s["audio_shared"])
        assert call("akis_analysis", job_id=job)["result"]["isError"]
        print("PASS long audio, pause/resume, cancellation and revoked session isolation")
        assert status()["position"] == before["position"]
        server.stdin.write(json.dumps(dict(jsonrpc="2.0", id="stop-audio", method="tools/call",
                                params=dict(name="akis_transcribe", arguments=dict(
                                    start_seconds=0, duration_seconds=10)))) + "\n")
        server.stdin.flush()
        time.sleep(.4)
        action("audio")
        stopped = json.loads(server.stdout.readline())["result"]
        assert stopped["isError"] and status() == before
        assert call("akis_sounds")["result"]["isError"]
        assert not list(folder.rglob("*.wav"))
        print("PASS audio withdrawn mid-request, video consent preserved")
        action("audio")
        until(status, lambda v: v and v["audio_shared"])
        if full:
            action("eof")
            until(status, lambda s: s and s["at_end"] and s["audio_shared"])
            tail, _ = run_tool("akis_sounds", duration_seconds=3)
            assert abs(tail["start"] - max(0, before["duration"]-3)) < .01
            scan, _ = run_tool("akis_analyze", mode="all", detail="high", language="tr")
            cursor, speakers, recovered = 0, set(), 0
            while cursor is not None:
                info, parts = run_tool("akis_analysis", job_id=scan["job_id"], index=cursor,
                                       limit=2, wait_seconds=20)
                assert info["status"] in ("running", "complete"), info
                for part in parts:
                    if part["type"] == "image":
                        image(part)
                        continue
                    page = json.loads(part["text"])
                    assert page["index"] == cursor and page.get("frame_seconds")
                    assert "audio_coverage" in page and not page.get("no_audio_samples")
                    if "segments" in page:
                        assert page["speaker_status"] == "ready", page["speaker_status"]
                        recovered += page["recovered"]
                        for row in page["segments"]:
                            assert page["start"] <= row["start"] < row["end"] <= page["end"] + .001
                            if row["speaker"] is not None:
                                speakers.add(row["speaker"])
                        assert page["caption_source"] in ("ocr", "embedded"), page["caption_source"]
                        assert page["separation"] in ("stereo_difference", "mono", "no_side_signal")
                        for item in page["overlaps"]:
                            assert item["uncertain"] and page["start"] <= item["start"] < item["end"] <= page["end"]+.001
                        if page["index"] + 1 == scan["total"]:
                            print("TAIL", page["segments"][-1].get("near_audio_end", False)
                                  if page["segments"] else None)
                        assert page["visual_speaker_status"] == "ready"
                        assert page["separator_status"] == "ready", page.get("separator_status")
                        assert page["speech_device"] in ("cuda", "cpu")
                        for pair in page["voice_pairs"]:
                            assert page["start"] <= pair["start"] < pair["end"] <= page["end"] + .001
                            assert pair["uncertain"] and len(pair["streams"]) == 2
                        for row in page["segments"]:
                            face = row.get("visual_speaker")
                            if face:
                                assert face["uncertain"] and row["start"] <= face["at"] <= row["end"]
                                assert all(0 <= v <= 1 for v in face["box"])
                        for row in page["segments"] + page["overlaps"]:
                            if "overlap_review" in row:
                                check = row["overlap_review"]
                                assert check["uncertain"] and check["supported"] and check["readings"]
                                print("REVIEW", row["start"], row["text"], check)
                        print("FRAMES", cursor, len(page["frame_seconds"]), "audio", page["audio_coverage"])
                        print("AUDIT", cursor, page["speech_model"], page["audio_coverage"],
                              [s["visual_speaker"]["sync"] for s in page["segments"] if s.get("visual_speaker")
                               and s["visual_speaker"]["sync"]], [c["question_candidate"] for c in page["caption_checks"]
                               if c.get("question_candidate")], [c["status"] for c in page["caption_checks"]])
                        print("LOCAL", cursor, page["speech_device"], page["voice_pairs"],
                              [(r["start"], r["visual_speaker"]["track"]) for r in page["segments"]
                               if r.get("visual_speaker")])
                        print("CHECK", cursor, page["caption_source"], len(page["caption_checks"]),
                              [c.get("suggestions") for c in page["caption_checks"] if c.get("suggestions")],
                              "overlaps", page["overlaps"])
                        print("PAGE", cursor, "gaps", page["speech_gaps"], "segments",
                              [(r["start"], r["speaker"], r["text"]) for r in page["segments"]])
                    cursor += 1
                if info["next_index"] is None:
                    assert info["status"] == "complete" and cursor == scan["total"]
                else:
                    assert info["next_index"] == cursor
                cursor = info["next_index"]
            assert status()["at_end"] and status()["audio_shared"]
            print("PASS scan at EOF", scan["total"], "pages, voices", sorted(speakers), "recovered", recovered)
            action("restart")
            until(status, lambda s: s and not s["at_end"])
    action("share")
    until(status, lambda x: x is None)
    action("share")
    assert not until(status)["audio_shared"]
    action("eof")
    ended = until(status, lambda s: s and s["at_end"] and s["paused"])
    assert not ended["audio_shared"]
    image(call("akis_frame", seconds=1)["result"]["content"][1])
    image(call("akis_frame")["result"]["content"][1])
    action("restart")
    until(status, lambda s: s and not s["at_end"] and abs(s["position"]-2.5)<.1)
    print("PASS shared file held at EOF even with a next item, frame and restart")
    action("play")
    until(status, lambda s: s and not s["paused"] and s["position"] > before["position"])
    server.stdin.write(json.dumps(dict(jsonrpc="2.0", id="stop-test", method="tools/call",
                            params=dict(name="akis_storyboard", arguments=dict(
                                start_seconds=0, end_seconds=9, count=6)))) + "\n")
    server.stdin.flush()
    time.sleep(.075)
    action("share")
    interrupted = json.loads(server.stdout.readline())["result"]
    assert interrupted["isError"] and all(p["type"] == "text" for p in interrupted["content"])
    print("PASS live playback, no frames returned after mid-request revocation")
    action("share")
    until(status)
    action("next")
    until(lambda: (folder / "ready").read_text() == "1")
    assert status() is None
    action("share")
    until(status)
    action("quit")
    proc.wait(5)
    assert status() is None
    print("PASS revocation, next file, exit")


def run(folder, player, clip, test_audio, full):
    config = folder / "portable_config"
    config.mkdir()
    (config / "scripts").mkdir()
    binary = folder / "mpv.exe"
    shutil.copyfile(player, binary)
    shutil.copyfile(player.with_name("Akis.Update.exe"), folder / "Akis.Update.exe")
    config_source = ROOT / "Akis" / "portable_config"
    if not (config_source / "pencere.lua").is_file():
        config_source = player.parent / "portable_config"
    for name in ("scripts/osc.lua", "pencere.lua", "input.conf", "akis.bgra", "cam.glsl"):
        shutil.copyfile(config_source / name, config / name)
    (config / "gorunum.json").write_text('{"baslat":2,"updates":2,"history":2}')
    (folder / "probe.lua").write_text(PROBE, encoding="utf8")
    (folder / "test.srt").write_text("1\n00:00:00,000 --> 00:00:09,000\nAkış · Çığ Şölen\n", encoding="utf8")
    cmd = [binary, "--config-dir=portable_config", "--load-scripts=no", "--no-osc", "--no-terminal", "--vo=null",
           "--ao=null", "--no-resume-playback", "--no-save-position-on-quit", "--pause", "--start=2.5",
           "--hr-seek=yes", "--hr-seek-demuxer-offset=3",
           "--script=portable_config/scripts/osc.lua", "--script=probe.lua", "--input-conf=portable_config/input.conf",
           "--sub-file=test.srt", "--sid=1", "--log-file=probe.log", "--", clip, clip]
    mcp = [sys.executable, "-I", "-B", Path(__file__).resolve().with_name("akis_mcp.py"), "--player", binary, "--require-bundle"]
    common = dict(cwd=folder, creationflags=sp.CREATE_NO_WINDOW)
    with sp.Popen(mcp, stdin=sp.PIPE, stdout=sp.PIPE, text=True, encoding="utf8", **common) as server:
        with sp.Popen(cmd, **common) as proc:
            try:
                exercise(folder, proc, server, test_audio, full)
            except Exception:
                log = (folder / "probe.log").read_text(encoding="utf8", errors="replace")
                print("\n".join(l[:230] for l in log.splitlines() if any(
                    tag in l for tag in ("[e]", "[f]", "[w]", "MCP", "keypress", "script-message-to"))) [-1800:])
                raise
            finally:
                if proc.poll() is None:
                    proc.terminate()
                server.stdin.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--player", type=Path, required=True)
    parser.add_argument("--clip", type=Path, required=True)
    parser.add_argument("--audio", action="store_true", help="Require speech and sound events in the first 10s")
    parser.add_argument("--full", action="store_true",
                        help="Also run a full audio/visual scan at EOF on this test clip")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="akis-mcp-") as tmp:
        run(Path(tmp), args.player.resolve(strict=True), args.clip.resolve(strict=True), args.audio or args.full, args.full)
