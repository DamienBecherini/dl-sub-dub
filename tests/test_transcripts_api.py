"""The text of a video for other programs, through the real service: the token, the three routes and their codes,
the three origins of the text end to end (a false yt-dlp, a false transcription server: no network), the cache, the
quota, the stop in each state, the turn shared with the tasks of the page, the routes of the page."""
import http.server
import json
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from types import SimpleNamespace

import pytest

from subtitles import config, space, transcripts
from subtitles.transcripts import store, tokens
from subtitles.transcripts.errors import TranscriptError
from subtitles.web import server, service, transcript_jobs
from subtitles.web.tasks import TaskQueue

FAKE = Path(__file__).with_name("fake_ytdlp.py")
WORDS = [{"word": w, "start": s, "end": s + 0.4} for w, s in (("Bonjour", 0.1), ("tout", 0.5), ("le", 0.9), ("monde.", 1.3))]


class Transcriber(http.server.BaseHTTPRequestHandler):
    """A false transcription server: /health, and the words of a short French sentence (after `delay` seconds)."""
    delay = 0.0
    calls: list = []
    fails = ""                                   # an error 500 with this text instead of the words

    def log_message(self, *_a):
        pass

    def do_GET(self):
        self._send({"state": "ready"})

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        Transcriber.calls.append(self.path)
        if Transcriber.fails:
            self.send_error(500, explain=Transcriber.fails)
            return
        end = time.time() + Transcriber.delay
        while time.time() < end:                 # works, watching the connection as transcription-handy-like does
            time.sleep(0.1)
            try:
                if self.connection.recv(1, socket.MSG_PEEK) == b"":
                    return                       # the client left: the work stops
            except (BlockingIOError, OSError):
                pass
        self._send({"language": "fr", "text": "Bonjour tout le monde.", "segments": [], "words": WORDS, "duration": 2.0})

    def _send(self, d):
        body = json.dumps(d).encode()
        try:
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except OSError:
            pass


def public(host, port, family=0, kind=0):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", port))]


@pytest.fixture
def api(tmp_path, monkeypatch):
    Transcriber.delay, Transcriber.calls = 0.0, []
    tr = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Transcriber)
    threading.Thread(target=tr.serve_forever, daemon=True).start()
    monkeypatch.setattr(config, "USER_FILE", tmp_path / "settings" / "config.json")
    cfg = config.load()
    cfg["youtube"]["command"] = [sys.executable, str(FAKE)]
    cfg["transcriptions"] = [{"id": "fake", "name": "Fake", "url": f"http://127.0.0.1:{tr.server_address[1]}", "speed": 20}]
    cfg["active_transcription"] = "fake"
    cfg["output_dir"] = str(tmp_path / "out")
    config.save(cfg)
    monkeypatch.setenv("FAKE_YTDLP_LOG", str(tmp_path / "ytdlp.log"))
    page = {"busy": False}
    queue = TaskQueue(history=[])
    jobs = transcript_jobs.Jobs(queue, lambda: page["busy"], lambda: "vidéo 3/22", lambda: 1260, resolve=public)
    monkeypatch.setattr(service, "transcript_jobs", jobs)
    httpd = server.Server(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    token = tokens.create("vault-watch-agent").read_text(encoding="utf-8").strip()

    def call(method, path, body=None, token=token, headers=None):
        h = {"Content-Type": "application/json", "X-Language": "en", **(headers or {})}
        if token:
            h["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(base + path, method=method, headers=h,
                                     data=None if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode()))
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def ask(video, **body):
        return call("POST", "/api/transcripts", {"url": f"https://www.youtube.com/watch?v={video}", **body})

    def wait(ident, states=transcript_jobs.FINISHED, timeout=30):
        end = time.time() + timeout
        while time.time() < end:
            code, d = call("GET", f"/api/transcripts/{ident}")
            if d.get("state") in states:
                return d
            time.sleep(0.05)
        raise AssertionError(f"still {d.get('state')}")

    def ytdlp_calls():
        f = tmp_path / "ytdlp.log"
        return [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines()] if f.exists() else []

    yield SimpleNamespace(call=call, ask=ask, wait=wait, token=token, jobs=jobs, queue=queue, page=page, base=base,
                          ytdlp_calls=ytdlp_calls, root=transcripts.root())
    for j in list(jobs.jobs.values()):
        j.cancellation.cancel()
    httpd.shutdown()
    httpd.server_close()
    tr.shutdown()
    tr.server_close()


def test_the_token_is_asked(api):
    for token, code in ((None, "token_missing"), ("wrong", "token_invalid")):
        status, d = api.call("POST", "/api/transcripts", {"url": "https://www.youtube.com/watch?v=written"}, token=token)
        assert status == 401 and d["contract"] == 1 and d["error"]["code"] == code
        assert api.call("GET", "/api/transcripts/abcdef", token=token)[1]["error"]["code"] == code
    tokens.revoke("vault-watch-agent")
    assert api.ask("written")[1]["error"]["code"] == "token_invalid"


def test_written_subtitles_of_the_site(api):
    status, d = api.ask("written")
    assert status == 202 and d["contract"] == 1 and d["state"] in ("queued", "fetching") and d["client"] == "vault-watch-agent"
    assert d["request"] == {"url": "https://www.youtube.com/watch?v=written", "language": None, "fresh": False}
    done = api.wait(d["id"])
    r = done["result"]
    assert done["state"] == "done" and done["progress"] == 1 and done["remaining_s"] == 0 and done["error"] is None
    assert r["origin"] == "site" and r["language"] == "fr" and r["language_from"] == "site"
    assert r["lines"] == [{"start": 1.0, "end": 3.5, "text": "Bonjour & bienvenue."},
                          {"start": 3.5, "end": 6.0, "text": "Aujourd'hui, on parle du sol."}]
    assert r["text"] == "Bonjour & bienvenue. Aujourd'hui, on parle du sol."
    assert r["url"] == "https://www.youtube.com/watch?v=written" and r["site"] == "youtube" and r["video_id"] == "written"
    assert r["title"] == "Talk written" and r["channel"] == "A channel" and r["upload_date"] == "2026-10-03" and r["duration_s"] == 61.0
    assert r["description"].startswith("Sources") and r["chapters"] == [{"start": 0.0, "title": "Start"}] and r["doubt"] is None
    assert done["finished_at"] and "T" in done["created_at"] and done["cached"] is False
    for args in api.ytdlp_calls():                   # never the accounts nor the commands of the user
        assert "--no-cookies-from-browser" in args and "--no-cookies" in args and "--no-exec" in args
        assert args[args.index("--use-extractors") + 1] == "default,-generic"
    assert not (api.root / "work" / d["id"]).exists()
    assert store.journal()[0]["outcome"] == "done" and store.journal()[0]["client"] == "vault-watch-agent"


def test_generated_subtitles_are_given_once(api):
    r = api.wait(api.ask("generated")[1]["id"])["result"]
    assert r["origin"] == "auto" and r["language"] == "en"
    assert r["text"] == "hello everyone welcome to the talk about living soil."


def test_without_subtitles_the_sound_alone_is_transcribed(api):
    d = api.wait(api.ask("audio")[1]["id"])
    r = d["result"]
    assert d["state"] == "done", d
    assert r["origin"] == "transcribed" and r["language"] == "fr" and r["language_from"] == "transcription"
    assert r["text"] == "Bonjour tout le monde." and r["lines"][0]["start"] == 0.1
    assert Transcriber.calls == ["/v1/audio/transcriptions"]
    download = next(a for a in api.ytdlp_calls() if "-f" in a)
    assert download[download.index("-f") + 1] == "ba/w"
    assert api.queue.held_by is None and list((api.root / "work").glob("**/*")) == []


def test_the_language_asked(api):
    r = api.wait(api.ask("written", language="en")[1]["id"])["result"]
    assert r["origin"] == "site" and r["language"] == "en" and r["language_from"] == "requested"
    r = api.wait(api.ask("written", language="de")[1]["id"])["result"]      # no German on the site: transcribed
    assert r["origin"] == "transcribed" and r["language"] == "de" and r["language_from"] == "requested"


def test_the_cache(api):
    first = api.wait(api.ask("written")[1]["id"])
    status, again = api.ask("written")
    assert status == 200 and again["cached"] and again["state"] == "done" and again["result"] == first["result"]
    assert len(api.ytdlp_calls()) == 2                        # the information and the subtitles, once
    assert store.journal()[0]["cached"] and not store.journal()[0]["counted"]
    status, fresh = api.ask("written", fresh=True)
    assert status == 202 and not fresh["cached"]
    api.wait(fresh["id"])
    status, other = api.call("POST", "/api/transcripts", {"url": "https://youtube.com/watch?v=written&t=42"})
    assert status == 200 and other["cached"]                  # the same video, a moment of it


@pytest.mark.parametrize("url,status,code", [
    ("ftp://www.youtube.com/watch?v=a", 400, "invalid_url"),
    ("http://127.0.0.1:4420/api/config", 400, "invalid_url"),
    ("http://127.0.0.1/api/config", 403, "local_address"),
    ("https://example.org/video", 403, "site_not_allowed"),
])
def test_refused_addresses(api, url, status, code):
    got, d = api.call("POST", "/api/transcripts", {"url": url})
    assert (got, d["error"]["code"]) == (status, code) and d["contract"] == 1
    assert api.ytdlp_calls() == []


@pytest.mark.parametrize("body", [{"url": "https://www.youtube.com/watch?v=a", "language": "../x"},
                                  {"url": "https://www.youtube.com/watch?v=a", "fresh": "yes"},
                                  {"url": "https://www.youtube.com/watch?v=a", "other": 1}, b"not json", b"[1]"])
def test_refused_requests(api, body):
    status, d = api.call("POST", "/api/transcripts", body)
    assert status == 400 and d["error"]["code"] == "invalid_request"


@pytest.mark.parametrize("video,code,details", [("playlist", "playlist", {}), ("live", "live", {}),
                                                ("private", "unavailable", {})])
def test_failures_on_the_way(api, video, code, details):
    d = api.wait(api.ask(video)[1]["id"])
    assert d["state"] == "failed" and d["result"] is None and d["error"]["code"] == code
    assert {k: v for k, v in d["error"].items() if k not in ("code", "message")} == details
    assert "Sign in" not in d["error"]["message"]           # the output of yt-dlp stays in the log of the service


def limit(minutes, speed=20):
    """[transcripts] max_work_min, and the announced speed of the false engine (None: not known)."""
    cfg = config.load()
    cfg["transcripts"]["max_work_min"] = minutes
    cfg["transcriptions"][0]["speed"] = speed
    config.save(cfg)


def test_the_limit_is_the_estimated_work_of_the_transcription(api):
    # 60 min by default: 4 hours of video at 20 times real time, 12 min of work, pass
    d = api.wait(api.ask("long")[1]["id"])
    assert d["state"] == "done" and d["result"]["origin"] == "transcribed" and len(Transcriber.calls) == 1

    limit(5)                                     # low: 5 min, the same video refused, before anything is downloaded
    d = api.wait(api.ask("long", fresh=True)[1]["id"])
    assert d["state"] == "failed" and d["error"]["code"] == "too_long"
    assert {k: v for k, v in d["error"].items() if k != "message"} == {"code": "too_long", "duration_s": 14400, "work_s": 720, "max_work_s": 300}
    assert all(f"{n} min" in d["error"]["message"] for n in (12, 240, 5)), d["error"]["message"]
    assert len(Transcriber.calls) == 1

    limit(0.01)                                  # very low (under a second): the subtitles of the site cost nothing, pass
    d = api.wait(api.ask("written")[1]["id"])
    assert d["state"] == "done" and d["result"]["origin"] == "site"

    limit(0.06)                                  # 3.6 s: 61 s of sound at 20 times real time (3 s) pass…
    assert api.wait(api.ask("audio")[1]["id"])["state"] == "done"
    limit(0.04)                                  # …2.4 s: refused
    d = api.wait(api.ask("audio", fresh=True)[1]["id"])
    assert d["error"]["code"] == "too_long" and d["error"]["work_s"] == 3

    limit(0.2, speed=None)                       # the speed not known: a quarter of the duration, 15 s, beyond 12 s
    d = api.wait(api.ask("audio", fresh=True)[1]["id"])
    assert d["error"]["code"] == "too_long" and d["error"]["work_s"] == 15 and d["error"]["max_work_s"] == 12

    limit(0)                                     # 0: no limit
    assert api.wait(api.ask("long", fresh=True)[1]["id"])["state"] == "done"
    assert len(Transcriber.calls) == 3


def test_the_page_at_work(api):
    api.page["busy"] = True
    d = api.wait(api.ask("audio")[1]["id"])
    assert d["state"] == "failed" and d["error"] == {"code": "busy", "message": d["error"]["message"], "activity": "vidéo 3/22", "remaining_s": 1260}
    assert Transcriber.calls == [] and api.queue.held_by is None
    assert api.wait(api.ask("written")[1]["id"])["state"] == "done"       # the subtitles of the site take no turn


def test_one_request_of_a_program_at_a_time(api):
    first = api.ask("slow")[1]
    status, d = api.ask("written")
    assert status == 409 and d["error"]["code"] == "agent_busy" and d["error"]["running"]["client"] == "vault-watch-agent"
    api.call("POST", f"/api/transcripts/{first['id']}/cancel")
    api.wait(first["id"])


def test_another_client_does_not_see_the_request(api):
    d = api.ask("written")[1]
    other = tokens.create("other").read_text(encoding="utf-8").strip()
    assert api.call("GET", f"/api/transcripts/{d['id']}", token=other) == (404, {"contract": 1, "error": {"code": "not_found", "message": "Unknown request, or too old."}})
    assert api.call("POST", f"/api/transcripts/{d['id']}/cancel", token=other)[0] == 404
    api.wait(d["id"])


def test_the_quota(api, monkeypatch):
    cfg = config.load()
    cfg["transcripts"] = {**cfg["transcripts"], "per_hour": 2}
    config.save(cfg)
    for video in ("written", "generated"):
        api.wait(api.ask(video)[1]["id"])
    assert api.ask("written")[0] == 200                       # from the cache: not counted, not refused
    status, d = api.ask("audio")
    assert status == 429 and d["error"]["code"] == "quota_exceeded" and d["error"]["window"] == "hour"
    assert 0 < d["error"]["retry_after_s"] <= 3600


@pytest.mark.parametrize("video,state", [("slow", "fetching"), ("slowaudio", "downloading"), ("audio", "transcribing")])
def test_stopped_in_each_state(api, video, state):
    Transcriber.delay = 30
    d = api.ask(video)[1]
    api.wait(d["id"], (state,))
    t = time.time()
    status, stopped = api.call("POST", f"/api/transcripts/{d['id']}/cancel")
    assert status == 200
    end = api.wait(d["id"], timeout=15)
    assert end["state"] == "cancelled" and end["error"] is None and time.time() - t < 12
    assert not (api.root / "work" / d["id"]).exists() and api.queue.held_by is None
    assert api.jobs.active() is None


@pytest.mark.parametrize("video,end", [("audio", "done"), ("slow", "cancelled"), ("private", "failed")])
def test_a_request_says_its_end_once_it_left_nothing_behind(api, monkeypatch, video, end):
    """The end is what another program waits for: its folder, its turn and its line of the journal are settled before."""
    erase = transcript_jobs.shutil.rmtree

    def slowly(*a, **k):
        time.sleep(0.6)
        erase(*a, **k)
    monkeypatch.setattr(transcript_jobs.shutil, "rmtree", slowly)
    d = api.ask(video)[1]
    if end == "cancelled":
        api.wait(d["id"], ("fetching",))
        api.call("POST", f"/api/transcripts/{d['id']}/cancel")
    seen = api.wait(d["id"])
    assert seen["state"] == end and seen["finished_at"]
    assert not (api.root / "work" / d["id"]).exists() and api.queue.held_by is None
    assert api.call("GET", "/api/agents", token=None)[1]["journal"][0]["at"] == seen["created_at"]


def test_the_page_stops_a_request_and_sees_it(api):
    d = api.ask("slow")[1]
    api.wait(d["id"], ("fetching",))
    status, seen = api.call("GET", "/api/agents", token=None)
    assert status == 200 and seen["running"]["id"] == d["id"] and seen["clients"][0]["name"] == "vault-watch-agent"
    assert api.token not in json.dumps(seen)
    assert "vault-watch-agent" in api.jobs.activity() and service.busy()
    assert api.call("POST", f"/api/agents/{d['id']}/stop", token=None)[0] == 200
    assert api.wait(d["id"])["state"] == "cancelled"
    assert api.call("GET", "/api/agents", token=None)[1]["journal"][0]["outcome"] == "cancelled"


def test_tokens_from_the_page(api):
    status, d = api.call("POST", "/api/agents/token", {"name": "assistant"}, token=None)
    assert status == 200 and d["name"] == "assistant" and Path(d["file"]).is_file()
    value = Path(d["file"]).read_text(encoding="utf-8").strip()
    assert value not in json.dumps(d)
    assert api.call("POST", "/api/agents/token", {"name": "../x"}, token=None)[0] == 400
    assert api.call("POST", "/api/agents/revoke", {"name": "assistant"}, token=None)[1] == {"revoked": True}
    assert api.ask("written", )[0] == 202 and api.call("GET", "/api/transcripts/abc", token=value)[1]["error"]["code"] == "token_invalid"


def test_not_enough_room_on_the_disk(api, monkeypatch):
    def full(folder, need, usage=None):
        raise space.NotEnoughSpace("D:/x full")
    monkeypatch.setattr(space, "check", full)
    d = api.wait(api.ask("audio")[1]["id"])
    assert d["error"]["code"] == "disk_full" and set(d["error"]) == {"code", "message", "need_mb", "free_mb"}
    assert "D:/x" not in json.dumps(d)


@pytest.mark.parametrize("error,code", [("CUDA out of memory. Tried to allocate 2.00 GiB", "gpu_busy"),
                                        ("ggml_vulkan: Device memory allocation of size 1073741824 failed.", "gpu_busy"),
                                        ("Internal Server Error", "transcription_failed")])
def test_the_graphics_card_taken_by_another_program(api, monkeypatch, error, code):
    monkeypatch.setattr(Transcriber, "fails", error)
    d = api.wait(api.ask("audio")[1]["id"])
    assert d["state"] == "failed" and d["error"]["code"] == code
    assert set(d["error"]) == {"code", "message"}            # a server elsewhere: the memory of this PC's card says nothing
    assert "allocate" not in d["error"]["message"]


def test_the_card_full_said_by_the_log_of_the_local_server(monkeypatch):
    from subtitles import gpu
    local = SimpleNamespace(log_since=lambda mark: "INFO ...\nggml_vulkan: vk::Device::allocateMemory: ErrorOutOfDeviceMemory\n")
    monkeypatch.setattr(gpu, "read_memory", lambda: (7900, 8151))
    with pytest.raises(TranscriptError) as e:
        transcript_jobs.Jobs._card_taken(local, 0, "server unreachable: connection reset")
    assert e.value.code == "gpu_busy" and e.value.details == {"free_mb": 251}
    calm = SimpleNamespace(log_since=lambda mark: "INFO: POST /v1/audio/transcriptions 200 OK\n")
    assert transcript_jobs.Jobs._card_taken(calm, 0, "Internal Server Error") is None


def test_no_transcription_server(api):
    cfg = config.load()
    cfg["transcriptions"][0]["url"] = "http://127.0.0.1:9"
    config.save(cfg)
    d = api.wait(api.ask("audio")[1]["id"])
    assert d["error"]["code"] == "transcription_unavailable" and "127.0.0.1" not in json.dumps(d)


def test_health_says_the_version_of_the_contract(api):
    status, h = api.call("GET", "/api/health", token=None)
    assert h["contract"] == 2 and h["transcript_contract"] == 1


# --- the tools of the MCP server, over the real service ---------------------------------------------------------------

def test_the_tools_of_the_assistant(api, monkeypatch):
    from subtitles import mcp_server as m

    def tool(name, **args):
        r = m.call_tool(name, args)
        return r["isError"], (r["content"][0]["text"] if r["isError"] else json.loads(r["content"][0]["text"]))
    monkeypatch.setenv("DL_SUB_DUB_URL", api.base)
    monkeypatch.delenv("DL_SUB_DUB_TOKEN", raising=False)
    failed, text = tool("get_transcript", url="https://www.youtube.com/watch?v=written")
    assert failed and "--token-add" in text
    monkeypatch.setenv("TEST_DL_SUB_DUB_TOKEN", api.token)
    monkeypatch.setenv("DL_SUB_DUB_TOKEN", "env:TEST_DL_SUB_DUB_TOKEN")
    failed, d = tool("get_transcript", url="https://www.youtube.com/watch?v=written")
    assert not failed and d["state"] == "done" and d["origin"] == "site" and d["title"] == "Talk written"
    assert d["transcript"] == "[0:01] Bonjour & bienvenue.\n[0:03] Aujourd'hui, on parle du sol." and "data" in d["note"]
    assert tool("transcript_status", id=d["id"])[1]["transcript"] == d["transcript"]
    failed, text = tool("get_transcript", url="http://127.0.0.1/x")
    assert failed and text.startswith("local_address:") and "HTTP 403" in text
    monkeypatch.setattr(m, "TRANSCRIPT_WAIT_S", 0.5)
    failed, d = tool("get_transcript", url="https://www.youtube.com/watch?v=slow")
    assert not failed and d["state"] == "fetching" and "transcript_status" in d["next"]
    assert tool("cancel_transcript", id=d["id"])[1]["state"] in ("fetching", "cancelled")
    api.wait(d["id"])
    tools = {t["name"]: t for t in m.tool_list()}
    assert "right" in tools["get_transcript"]["description"] and tools["transcript_status"]["annotations"]["readOnlyHint"]


# --- the turn shared with the tasks of the page ----------------------------------------------------------------------

def test_a_program_takes_the_turn_only_when_nothing_waits_and_the_tasks_wait_for_it():
    q = TaskQueue(history=[])
    started = []
    q._start = lambda t: started.append(t.id)
    agent = object()
    assert q.hold(agent)
    assert not q.hold(object())                                # one at a time
    t = q.add({"source": "a.mp4"})
    q._start_queued()
    assert started == []                                       # the task of the page waits for the turn
    q.release(agent)
    q._start_queued()
    assert started == [t.id]
    assert not q.hold(agent)                                   # a task waits or runs: the program does not take it
    assert not TaskQueue(history=[]).hold(agent, busy=lambda: True)       # the rest of the page at work
