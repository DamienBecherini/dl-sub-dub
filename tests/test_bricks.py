"""The small models installed from the Settings (bricks.py, the routes of /api/setup): what would be done is said
first, nothing starts without an agreement, a file that is not the one expected is not kept, and the settings use what
was installed. Nothing is downloaded: the steps that go to the network are replaced."""
import hashlib
import json
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from subtitles import advice, bricks, config, voices
from subtitles.machine import Chip, Machine
from subtitles.web import server, service
from subtitles.web.routes import setup as setup_routes

sys.path.insert(0, str(Path(bricks.__file__).resolve().parent))      # the programs of the voices import their neighbours by name
import voice_worker  # noqa: E402

WITH_CARD = Machine("windows", "x", 16, 32000, (Chip("nvidia", "NVIDIA", 8151),))
WITHOUT = Machine("linux", "x", 8, 16000)


# --- what would be done ---
def test_every_brick_is_a_model_with_pinned_versions():
    for b in advice.known()["bricks"]:
        model = advice.model(b["id"])                                   # its name and its licence are the model's
        assert model["engine"] == "brick" and b["settles"]["as"] in bricks.SETTLERS
        assert b["settles"].get("type", voices.TYPES[0]) in voices.TYPES
        assert advice.download_gb(model) == bricks.plan(b["id"], WITHOUT)["download_gb"]     # the advice and the plan say one size
        assert all("==" in p or p == "numpy" for p in b["packages"]), b["id"]
        assert all(len(h["revision"]) == 40 for h in b.get("hub", [])) and all(len(f["sha256"]) == 64 for f in b.get("files", []))


def test_the_plan_says_everything_before_anything_is_done(tmp_path):
    p = bricks.plan("nemotron-3-diarization", WITH_CARD, tmp_path)
    assert [s["do"] for s in p["steps"]] == ["venv", "pip", "pip", "hub", "file"]
    assert p["download_gb"] + p["shared_gb"] == pytest.approx(sum(s["gb"] for s in p["steps"]), abs=0.05) and p["licence"]
    assert p["shared_gb"] == p["steps"][1]["gb"] > 2                    # torch, said apart: it comes once for all of them
    assert not list(tmp_path.iterdir())                                 # nothing touched
    (tmp_path / "pocket-tts.installed").write_text("Pocket TTS\n")      # another one came first, torch with it
    assert bricks.plan("nemotron-3-diarization", WITH_CARD, tmp_path)["shared_gb"] == 0
    assert bricks.plan("omnivoice", WITH_CARD, tmp_path)["commercial"] is False


WSL_PYTHON = ["wsl", "-d", "Ubuntu", "--", "/home/me/doublage/.venv/bin/python"]


def test_a_model_set_up_another_way_is_said_and_not_offered(tmp_path):
    """OmniVoice and Pocket TTS installed by hand in WSL, who speaks too: Installation offered to install them all
    (18/12/2026). The one with a role is named, the engines made here are not « elsewhere »."""
    omni, pocket, speakers = (bricks.plan(b, WITH_CARD, tmp_path) for b in ("omnivoice", "pocket-tts", "nemotron-3-diarization"))
    assert all(bricks.elsewhere({}, p) is None for p in (omni, pocket, speakers))          # nothing set up: all to install
    cfg = {"voices": [{"id": "omnivoice", "type": "omnivoice", "name": "OmniVoice", "command": WSL_PYTHON, "wsl": True, "model": "/m"},
                      {"id": "offline", "type": "pocket", "name": "Pocket TTS, offline", "command": WSL_PYTHON, "wsl": True},
                      {"id": "pocket", "type": "pocket", "name": "Pocket TTS", "command": WSL_PYTHON, "wsl": True}],
           "dubbing": {"engine": "omnivoice"}, "conversation": {"voice_engine": "omnivoice", "voice_fallback": "pocket"},
           "table": {"speakers": {"command": WSL_PYTHON, "wsl": True, "model": "/d", "voiceprint": "/v"}}}
    assert bricks.elsewhere(cfg, omni) == {"name": "OmniVoice", "wsl": True, "voice": "omnivoice"}
    assert bricks.elsewhere(cfg, pocket) == {"name": "Pocket TTS", "wsl": True, "voice": "pocket"}    # the one with a role
    assert bricks.elsewhere(cfg, speakers) == {"name": "", "wsl": True, "voice": ""}
    ours = {"voices": [{"id": "pocket", "type": "pocket", "name": "Pocket TTS", "command": [pocket["python"]]}],
            "table": {"speakers": {"command": [speakers["python"]], "model": "/d"}}}
    assert bricks.elsewhere(ours, pocket) is None and bricks.elsewhere(ours, speakers) is None     # made here
    before = {"dubbing": {"enabled": True, "command": WSL_PYTHON, "wsl": True, "model": "/m"}}     # [dubbing] alone, no list
    assert bricks.elsewhere(before, omni)["name"] == "OmniVoice" and bricks.elsewhere(before, pocket) is None


def test_torch_comes_with_cuda_only_where_a_card_can_use_it(tmp_path):
    index = lambda m: bricks.plan("pocket-tts", m, tmp_path)["steps"][1]["args"]      # noqa: E731
    assert index(WITH_CARD)[-1].endswith("/cu132") and index(WITHOUT)[-1].endswith("/cpu")
    assert "--index-url" not in index(Machine("macos", "Apple M4", 10, 24000, (Chip("apple", "Apple M4", 16000),)))
    with pytest.raises(bricks.BrickError):
        bricks.plan("unknown", WITH_CARD, tmp_path)


# --- doing it ---
def test_the_steps_run_in_order_and_a_failure_stops_them(tmp_path, monkeypatch):
    done = []
    monkeypatch.setattr(bricks, "_process", lambda command, log, cancelled: done.append(command))
    monkeypatch.setitem(bricks.RUNNERS, "file", lambda step, python, log, cancelled: done.append(["file", step["to"]]))
    p = bricks.plan("nemotron-3-diarization", WITH_CARD, tmp_path)
    seen = []
    bricks.run(p, step=lambda i, n: seen.append((i, n)))
    assert seen == [(i, 5) for i in range(5)]
    assert done[0][:3] == [sys.executable, "-m", "venv"] and done[1][:4] == [p["python"], "-m", "pip", "install"]
    assert done[3][:2] == [p["python"], "-c"] and done[3][3:6] == ["nvidia/Nemotron-3-Diarization", p["steps"][3]["revision"], p["steps"][3]["to"]]

    def fails(command, log, cancelled):
        raise bricks.BrickError("no network")
    monkeypatch.setattr(bricks, "_process", fails)
    with pytest.raises(bricks.BrickError):
        bricks.run(p)
    with pytest.raises(bricks.BrickError):
        bricks.run(p, cancelled=lambda: True)                           # stopped before its first step


def _made(step, python, log, cancelled):
    """A step done without the network: what it would bring is there."""
    to = python if step["do"] in ("venv", "pip") else Path(step["to"])
    to.parent.mkdir(parents=True, exist_ok=True)
    to.write_bytes(b"")


def test_only_what_was_installed_to_its_end_is_said_installed(tmp_path, monkeypatch):
    for kind in ("venv", "pip", "hub", "file"):
        monkeypatch.setitem(bricks.RUNNERS, kind, _made)
    who, pocket = bricks.plan("nemotron-3-diarization", WITH_CARD, tmp_path), bricks.plan("pocket-tts", WITH_CARD, tmp_path)
    assert not bricks.installed(who) and not bricks.installed(pocket)
    with pytest.raises(bricks.BrickError):                              # stopped at its last step: its folders are there, not all of it
        monkeypatch.setitem(bricks.RUNNERS, "file", lambda *a: (_ for _ in ()).throw(bricks.BrickError("stopped")))
        bricks.run(who)
    assert bricks.python_of(tmp_path / "env").is_file() and not bricks.installed(who)
    monkeypatch.setitem(bricks.RUNNERS, "file", _made)
    bricks.run(who)
    assert bricks.installed(who)
    assert not bricks.installed(pocket)                                 # it shares the environment, and was never installed in it
    Path(who["steps"][-1]["to"]).unlink()
    assert not bricks.installed(who)                                    # a file of it removed since


def test_a_program_that_says_nothing_is_stopped_at_once():
    asked = []
    start = time.time()
    with pytest.raises(bricks.BrickError):
        bricks._process([sys.executable, "-c", "import time; time.sleep(60)"], print, lambda: asked.append(1) or True)
    assert asked and time.time() - start < 20                           # not at its next line: it writes none
    said = []
    bricks._process([sys.executable, "-c", "print('Collecting torch')"], said.append, lambda: False)
    assert said == ["Collecting torch"]
    with pytest.raises(bricks.BrickError, match="no such package"):
        bricks._process([sys.executable, "-c", "import sys; print('no such package'); sys.exit(1)"], said.append, lambda: False)


def test_one_installation_at_a_time_and_the_settings_read_after_the_downloads(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "USER_FILE", tmp_path / "settings" / "config.json")
    p = bricks.plan("pocket-tts", WITHOUT, tmp_path / "models")
    seen = {}

    def run(p, log, cancelled, step):
        with pytest.raises(bricks.Busy):                                # the command line, while the page installs
            bricks.install(p)
        cfg = config.load()
        cfg["ui_language"] = "en"                                       # changed on the page during the download
        config.save(cfg)
        seen["ran"] = True
    monkeypatch.setattr(bricks, "run", run)
    cfg = bricks.install(p)
    assert seen and cfg["ui_language"] == "en" and config.load()["ui_language"] == "en"
    assert [e["id"] for e in voices.engines(config.load())] == ["pocket"]
    bricks.install(p)                                                   # the lock was given back


class _Files(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"the model")

    def log_message(self, *a):
        pass


def test_a_file_is_kept_only_if_it_is_the_one_expected(tmp_path):
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Files)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        url, to = f"http://127.0.0.1:{httpd.server_address[1]}/m.onnx", tmp_path / "models/m.onnx"
        with pytest.raises(bricks.BrickError):
            bricks._file({"url": url, "sha256": "0" * 64, "to": str(to)}, None, print, lambda: False)
        assert not to.exists() and not list(to.parent.glob("*.partial"))
        good = {"url": url, "sha256": hashlib.sha256(b"the model").hexdigest(), "to": str(to)}
        bricks._file(good, None, print, lambda: False)
        assert to.read_bytes() == b"the model"
        httpd.shutdown()
        bricks._file(good, None, print, lambda: False)                  # already there, the right one: not asked again
    finally:
        httpd.server_close()


# --- the settings that use it ---
def test_the_first_voice_installed_gets_every_role_it_can_have(tmp_path):
    cfg = config.load(user_file=None)
    bricks.settle(cfg, bricks.plan("pocket-tts", WITHOUT, tmp_path))
    python = str(bricks.python_of(tmp_path / "env"))
    assert [(e["id"], e["command"]) for e in voices.engines(cfg)] == [("pocket", [python])]
    assert voices.roles(cfg) == {"dubbing": "", "conversation": "pocket", "fallback": ""} and not cfg["dubbing"]["enabled"]
    assert [e["id"] for e in voices.table_chain(cfg)] == ["pocket"]

    bricks.settle(cfg, bricks.plan("omnivoice", WITH_CARD, tmp_path))
    assert voices.roles(cfg) == {"dubbing": "omnivoice", "conversation": "pocket", "fallback": "omnivoice"}     # the first choice is kept
    assert cfg["dubbing"]["enabled"] and cfg["dubbing"]["command"] == [python] and cfg["dubbing"]["model"] == str(tmp_path / "OmniVoice")


def test_an_environment_of_the_user_is_not_lost(tmp_path):
    cfg = config.load(user_file=None)
    cfg["dubbing"].update(enabled=True, command=["wsl", "--", "mine/python"], wsl=True, model="/home/me/model")
    bricks.settle(cfg, bricks.plan("nemotron-3-diarization", WITH_CARD, tmp_path))
    assert cfg["dubbing"]["command"] == ["wsl", "--", "mine/python"] and "voices" not in cfg       # who speaks: nothing of the voices touched
    assert cfg["table"]["speakers"]["command"] == [str(bricks.python_of(tmp_path / "env"))]
    assert cfg["table"]["speakers"]["model"] == str(tmp_path / "Nemotron-3-Diarization") and cfg["table"]["speakers"]["latency"]
    bricks.settle(cfg, bricks.plan("pocket-tts", WITH_CARD, tmp_path))
    kept = {e["id"]: e for e in voices.engines(cfg)}
    assert kept["omnivoice"]["command"] == ["wsl", "--", "mine/python"] and kept["omnivoice"]["wsl"] is True
    assert kept["pocket"]["command"] == [str(bricks.python_of(tmp_path / "env"))] and kept["pocket"]["wsl"] is False
    assert voices.roles(cfg)["dubbing"] == "omnivoice" and cfg["dubbing"]["command"] == ["wsl", "--", "mine/python"]


# --- Pocket TTS without an account ---
class _PocketModel:
    """Like Pocket TTS without the weights that clone a voice: a recording is refused, a ready-made voice is not."""

    def get_state_for_audio_prompt(self, ref):
        if ref != voice_worker.POCKET_READY_MADE:
            raise ValueError("We could not download the weights for the model with voice cloning")
        return f"print of {ref}"


def test_the_neutral_voice_of_pocket_tts_needs_no_account():
    assert voice_worker.Pocket.print_of(_PocketModel(), "hf://kyutai/tts-voices/alba-mackenna/casual.wav", neutral=True) == "print of alba"
    with pytest.raises(ValueError):                                      # someone's voice: refused with its reason, not replaced
        voice_worker.Pocket.print_of(_PocketModel(), "someone.wav", neutral=False)


# --- the routes ---
class _Manager:
    """What the routes tell of the service: the settings changed."""

    def __init__(self):
        self.told = 0
        self.projects = self

    def settings_changed(self):
        self.told += 1


@pytest.fixture
def web(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "USER_FILE", tmp_path / "settings" / "config.json")
    monkeypatch.setattr(bricks, "root", lambda: tmp_path / "models")
    monkeypatch.setattr(setup_routes.machine, "read", lambda: WITH_CARD)
    monkeypatch.setattr(setup_routes.setup, "_answer", lambda url, timeout=1.5: {"data": [{"id": "qwen4"}, {"id": "small"}]} if ":8080" in url else None)
    manager = _Manager()
    monkeypatch.setattr(service, "manager", manager, raising=False)
    setup_routes.JOB.update(state="idle", brick="", step=0, steps=0, line="", error="")
    httpd = server.Server(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"

    def call(method, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(base + path, data=data, method=method, headers={"Content-Type": "application/json", "X-Language": "en"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)
    call.manager = manager
    yield call
    httpd.shutdown()
    httpd.server_close()


def test_the_page_gets_the_machine_the_advice_and_what_is_left_to_install(web):
    code, d = web("GET", "/api/setup")
    assert code == 200 and d["machine"]["chips"][0]["vram_mib"] == 8151 and d["job"]["state"] == "idle"
    assert [u["use"] for u in d["advice"]["uses"]] == ["videos", "conversation", "table"]
    assert {b["id"]: b["installed"] for b in d["bricks"]} == {"pocket-tts": False, "omnivoice": False, "nemotron-3-diarization": False}
    assert [(s["id"], s["used"]) for s in d["servers"]] == [("openai-8080", True)]        # the default settings name that address
    code, d = web("GET", "/api/setup?commercial=1")
    assert "omnivoice" not in [c["model"] for u in d["advice"]["uses"] for c in u["choices"]]


def test_nothing_is_installed_without_an_agreement(web, monkeypatch):
    ran = []
    monkeypatch.setattr(bricks, "run", lambda p, **k: ran.append(p["brick"]))
    assert web("POST", "/api/setup/install", {"brick": "pocket-tts"})[0] == 400
    assert web("POST", "/api/setup/install", {"brick": "pocket-tts", "agreed": "yes"})[0] == 400
    assert web("POST", "/api/setup/install", {"brick": "nothing", "agreed": True})[0] == 400
    assert ran == [] and web("GET", "/api/setup/install")[1]["state"] == "idle"


def test_an_installation_ends_in_the_settings_and_a_second_one_waits(web, monkeypatch):
    go = threading.Event()

    def run(p, log, cancelled, step):
        step(0, 3)
        log("Collecting pocket-tts")
        assert go.wait(10)
    monkeypatch.setattr(bricks, "run", run)
    code, job = web("POST", "/api/setup/install", {"brick": "pocket-tts", "agreed": True})
    assert code == 202 and job["state"] == "running"
    assert web("POST", "/api/setup/install", {"brick": "omnivoice", "agreed": True})[0] == 409
    go.set()
    for _ in range(100):
        job = web("GET", "/api/setup/install")[1]
        if job["state"] != "running":
            break
        time.sleep(0.05)
    assert job["state"] == "done" and job["steps"] == 3
    saved = config.load()
    assert [e["id"] for e in voices.engines(saved)] == ["pocket"] and voices.roles(saved)["conversation"] == "pocket"
    assert web.manager.told == 1


def test_a_failed_installation_says_why_and_changes_no_setting(web, monkeypatch):
    def run(p, log, cancelled, step):
        raise bricks.BrickError("ERROR: No matching distribution found for torch==2.15.0")
    monkeypatch.setattr(bricks, "run", run)
    assert web("POST", "/api/setup/install", {"brick": "omnivoice", "agreed": True})[0] == 202
    for _ in range(100):
        job = web("GET", "/api/setup/install")[1]
        if job["state"] != "running":
            break
        time.sleep(0.05)
    assert job["state"] == "error" and "No matching distribution" in job["error"]
    assert not config.USER_FILE.exists() and web.manager.told == 0


def test_an_installation_that_breaks_is_never_left_running(web, monkeypatch):
    def run(p, log, cancelled, step):
        raise KeyError("voices")                                        # nothing foreseen
    monkeypatch.setattr(bricks, "run", run)
    assert web("POST", "/api/setup/install", {"brick": "pocket-tts", "agreed": True})[0] == 202
    for _ in range(100):
        job = web("GET", "/api/setup/install")[1]
        if job["state"] != "running":
            break
        time.sleep(0.05)
    assert job["state"] == "error" and "KeyError" in job["error"]
    monkeypatch.setattr(bricks, "run", lambda p, log, cancelled, step: None)
    assert web("POST", "/api/setup/install", {"brick": "pocket-tts", "agreed": True})[0] == 202      # the next one is taken


def test_stop_ends_the_installation_under_way_and_the_next_one_is_not_stopped_by_it(web, monkeypatch):
    def run(p, log, cancelled, step):
        for _ in range(200):                                            # a download: it looks whether it was stopped
            if cancelled():
                raise bricks.Stopped
            time.sleep(0.05)
    monkeypatch.setattr(bricks, "run", run)
    assert web("POST", "/api/setup/install/stop", {})[0] == 200          # nothing under way: nothing to say
    code, job = web("POST", "/api/setup/install", {"brick": "omnivoice", "agreed": True})
    assert code == 202 and job["state"] == "running"                     # not stopped by the Stop of before
    time.sleep(0.2)
    assert web("GET", "/api/setup/install")[1]["state"] == "running"
    assert web("POST", "/api/setup/install/stop", {})[0] == 200
    for _ in range(100):
        job = web("GET", "/api/setup/install")[1]
        if job["state"] != "running":
            break
        time.sleep(0.05)
    assert job["state"] == "stopped" and not job["error"]           # asked for: not a failure
    assert not config.USER_FILE.exists() and web.manager.told == 0       # nothing of it in the settings


def test_the_answer_to_an_installation_asked_always_says_it_runs(web, monkeypatch):
    monkeypatch.setattr(bricks, "run", lambda p, log, cancelled, step: None)         # over at once
    for _ in range(20):                                                  # the page follows it from this answer
        code, job = web("POST", "/api/setup/install", {"brick": "pocket-tts", "agreed": True})
        assert (code, job["state"]) == (202, "running")
        for _ in range(100):
            if web("GET", "/api/setup/install")[1]["state"] == "done":
                break
            time.sleep(0.02)


def test_a_server_found_is_put_to_use(web):
    cfg = config.load()
    cfg["translators"] = [{"id": "none", "type": "none"}]                # nothing of the user's own at that address
    cfg["active_translator"] = "none"
    config.save(cfg)
    assert web("POST", "/api/setup/use", {"server": "ollama"})[0] == 404   # it does not answer
    code, d = web("POST", "/api/setup/use", {"server": "openai-8080", "model": "small"})
    assert code == 200 and d == {"id": "openai-8080", "active": True}
    saved = config.load()
    assert saved["active_translator"] == "openai-8080"
    assert saved["translators"][-1] == {"id": "openai-8080", "name": "llama.cpp / PolyStrata", "url": "http://127.0.0.1:8080", "key": "",
                                        "type": "openai", "model": "small"}
    assert web("POST", "/api/setup/use", {"server": "openai-8080"})[1] == {"id": ""}       # already there: not added twice
    assert len(config.load()["translators"]) == 2
