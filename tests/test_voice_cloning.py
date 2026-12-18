"""Cloning the voices of a video is a choice of the project (the people heard agree), which a video may change for
itself, and it reaches the dubbing program; an engine whose model waits for conditions on Hugging Face says what is
missing on this machine, and takes a token without keeping it; Pocket TTS installed dubs when what a dubbing needs
came with it. Nothing is downloaded and no account is used: the programs that go to the network are replaced."""
import json
import re
import sys
import threading
import types
import urllib.error
import urllib.request
from pathlib import Path
from types import SimpleNamespace

import pytest

from subtitles import advice, bricks, config, dubbing, hub_access, muxing, pipeline, project_cli, voices
from subtitles.machine import Chip, Machine
from subtitles.project import Stage, settings
from subtitles.project.choices import STEP_OF_SETTING, normalized
from subtitles.web import remote, server

sys.path.insert(0, str(Path(bricks.__file__).resolve().parent))      # hub_probe is a program of its own, imported by name
import hub_probe  # noqa: E402

WITH_CARD = Machine("windows", "x", 16, 32212, (Chip("nvidia", "NVIDIA", 8151),))
WITHOUT = Machine("linux", "x", 8, 16000)
POCKET = {"id": "pocket", "type": "pocket", "name": "Pocket TTS", "command": [sys.executable], "wsl": False}
OMNI = {"id": "omni", "type": "omnivoice", "name": "OmniVoice", "command": ["python"], "model": "m"}


# --- the choice: of the project, of a video, down to the program ---
def test_a_project_does_not_clone_unless_it_says_so_and_a_video_may_choose():
    assert settings.defaults({})["clone"] is False
    assert "clone" in settings.ITEM_KEYS and "clone" in settings.PROJECT_KEYS and STEP_OF_SETTING["clone"] == Stage.DUBBING
    assert normalized({"clone": 1})["clone"] is True and normalized({"clone": None})["clone"] is None     # None: as the project


def test_the_choice_reaches_the_dubbing(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(dubbing, "dub", lambda *a, clone=None, **k: seen.append(clone) or tmp_path / "d.m4a")
    files = [SimpleNamespace(language="en", path=tmp_path / "v.en.srt", translated=False),
             SimpleNamespace(language="fr", path=tmp_path / "v.fr.srt", translated=True)]
    res, p = SimpleNamespace(video=tmp_path / "v.mp4", language="en", files=files), SimpleNamespace(work=tmp_path / "work")
    for clone in (True, False):
        pipeline.dub_and_mux(SimpleNamespace(redo=False, cfg={}, clone=clone), p, res, "dubbing", log=lambda *_: None)
    assert seen == [True, False]
    assert pipeline.Request("v.mp4", {}).clone is False                 # one video from the command line: a neutral voice


def test_the_job_of_the_dubbing_takes_the_choice_over_its_table(tmp_path, monkeypatch):
    fake = tmp_path / "fake.py"
    fake.write_text("import json, sys\nt = json.loads(sys.stdin.readline())\nopen(t['output'], 'w', encoding='utf-8').write(json.dumps(t))\n", encoding="utf-8")
    monkeypatch.setattr(dubbing, "WORKER", fake)

    def job(table: dict, **choice) -> dict:
        cfg = {"dubbing": {"enabled": True, "command": [sys.executable], "type": "pocket", **table}}
        return json.loads(dubbing.dub(cfg, Path("v.mp4"), tmp_path, Path("a.srt"), Path("b.srt"), "fr", log=lambda _m: None, redo=True,
                                      **choice).read_text(encoding="utf-8"))
    assert job({}, clone=True)["clone"] is True and job({"clone": True}, clone=False)["clone"] is False
    assert job({"clone": True})["clone"] is True and job({})["clone"] is False       # no choice given: what its table says


def test_the_command_line_says_the_agreement_with_an_option(tmp_path, monkeypatch):
    from subtitles.project import sources
    from subtitles.web import downloads, observed
    from subtitles.web.manager import Manager
    from subtitles.web.tasks import TaskQueue
    cfg = {"output_dir": str(tmp_path / "out"), "youtube": {"command": ["yt-dlp"], "download_dir": str(tmp_path / "dl")},
           "transcriptions": [], "translators": [{"id": "none", "type": "none"}], "active_translator": "none", "target_languages": ["fr"]}
    monkeypatch.setattr(config, "load", lambda *_a, **_k: cfg)
    monkeypatch.setattr(downloads.DownloadJob, "start", lambda self: None)
    found = {"items": [{"source": str(tmp_path / "v" / "a.mp4"), "title": "a", "duration": 30, "kind": "file", "origin": ""}], "errors": [], "title": "Mine"}
    monkeypatch.setattr(sources, "resolve", lambda entries, command: found)
    monkeypatch.setattr(observed, "measure_durations", lambda *_a: None)
    runs = []
    monkeypatch.setattr(project_cli, "follow", lambda g_, run, log, cfg_, ask=None: runs.append(run) or 0)
    for n, clone in enumerate((True, False)):
        g = Manager(TaskQueue(history=[]), start=False)
        project_cli.run(["x"], [Stage.SUBTITLES, Stage.DUBBING], cfg, lambda _m: None, manager=g, clone=clone, project_dir=str(tmp_path / f"p{n}"))
    assert runs[0].options.get("clone") is True and not runs[1].options.get("clone")


def test_a_dubbed_track_is_named_after_the_engine_that_made_it(tmp_path):
    assert dubbing.engine_label({"type": "pocket"}) == "Pocket TTS" and dubbing.engine_label({}) == "OmniVoice"
    assert "Pocket TTS" in muxing.dub_title("fr", "Pocket TTS") and "OmniVoice" in muxing.dub_title("fr")
    info = {"streams": [{"codec_type": "video", "index": 0}, {"codec_type": "audio", "index": 1}]}
    cmd = muxing.command("ffmpeg", tmp_path / "v.mp4", info, tmp_path / "fr.m4a", "fr", "en", [], tmp_path / "v.mkv", engine="Pocket TTS")
    assert any("Pocket TTS" in x for x in cmd) and not any("OmniVoice" in x for x in cmd)


def test_the_settings_page_offers_every_type_that_dubs():
    page = Path(bricks.__file__).with_name("web") / "static" / "settings.js"
    listed = re.search(r"^const DUBS = \[(.*?)\];", page.read_text(encoding="utf-8"), re.M).group(1)
    assert tuple(re.findall(r'"(\w+)"', listed)) == voices.DUBS


# --- Pocket TTS installed: what a dubbing needs comes with it, when the machine can take it ---
def _made(step, python, log, cancelled):
    to = python if step["do"] in ("venv", "pip") else Path(step["to"])
    to.parent.mkdir(parents=True, exist_ok=True)
    to.write_bytes(b"")


def test_pocket_tts_installed_dubs_when_demucs_came_with_it(tmp_path, monkeypatch):
    for kind in ("venv", "hub", "file"):
        monkeypatch.setitem(bricks.RUNNERS, kind, _made)
    monkeypatch.setitem(bricks.RUNNERS, "pip", _made)
    p = bricks.plan("pocket-tts", WITHOUT, tmp_path)
    extra = [s for s in p["steps"] if s.get("gives")]
    assert [s["gives"] for s in extra] == ["dubs"] and all("==" in x for s in extra for x in s["args"])
    bricks.run(p)
    assert p["got"] == ["dubs"] and bricks.installed(p)
    cfg = bricks.settle(config.load(user_file=None), p)
    assert voices.roles(cfg) == {"dubbing": "pocket", "conversation": "pocket", "fallback": ""}
    assert cfg["dubbing"]["enabled"] and cfg["dubbing"]["type"] == "pocket" and dubbing.available(cfg)


def test_pocket_tts_is_installed_all_the_same_where_demucs_does_not_install(tmp_path, monkeypatch):
    def pip(step, python, log, cancelled):
        if step.get("gives"):
            raise bricks.BrickError("no matching distribution found for sphn")
        _made(step, python, log, cancelled)
    monkeypatch.setitem(bricks.RUNNERS, "venv", _made)
    monkeypatch.setitem(bricks.RUNNERS, "pip", pip)
    p, said = bricks.plan("pocket-tts", WITHOUT, tmp_path), []
    bricks.run(p, log=said.append)
    assert p["got"] == [] and bricks.installed(p) and any("sphn" in line for line in said)     # said, and not an error
    cfg = bricks.settle(config.load(user_file=None), p)
    assert voices.roles(cfg) == {"dubbing": "", "conversation": "pocket", "fallback": ""} and not cfg["dubbing"]["enabled"]


def test_a_step_a_brick_cannot_do_without_still_stops_it(tmp_path, monkeypatch):
    monkeypatch.setitem(bricks.RUNNERS, "venv", _made)
    monkeypatch.setitem(bricks.RUNNERS, "pip", lambda *a: (_ for _ in ()).throw(bricks.BrickError("no network")))
    p = bricks.plan("pocket-tts", WITHOUT, tmp_path)
    with pytest.raises(bricks.BrickError):
        bricks.run(p)
    assert not bricks.installed(p)


def test_without_a_card_the_videos_are_dubbed_by_pocket_tts():
    def voice(m, **options):
        return next(c for c in advice.choose(m, "videos", **options)["choices"] if c["role"] == "voice")
    alone = voice(WITHOUT)
    assert alone["model"] == "pocket-tts" and not alone["slow"] and "omnivoice" in alone["others"]     # OmniVoice: possible, slow, second
    assert voice(WITH_CARD)["model"] == "omnivoice"                                # a card: the engine made for it
    assert voice(WITH_CARD, commercial=True)["model"] == "pocket-tts"              # a licence that allows it


# --- what the cloning of an engine waits for on Hugging Face ---
def test_the_command_that_signs_in_is_the_one_of_the_environment():
    assert hub_access.login_command({"command": ["D:/Tools/sub titles/env/Scripts/python.exe"]}) == '"D:/Tools/sub titles/env/Scripts/hf" auth login'
    assert hub_access.login_command({"command": ["wsl", "-d", "Ubuntu", "--", "/home/me/env/bin/python"]}) == "wsl -d Ubuntu -- /home/me/env/bin/hf auth login"
    assert hub_access.login_command({"command": ["python"]}) == "hf auth login"


@pytest.fixture
def probed(tmp_path, monkeypatch):
    """The program run in the environment of the engine, replaced by one that answers from a file and notes what it was asked."""
    fake = tmp_path / "probe.py"
    fake.write_text("import json, sys, pathlib\nhere = pathlib.Path(__file__).parent\njob = json.loads(sys.stdin.readline())\n"
                    "(here / 'asked.jsonl').open('a', encoding='utf-8').write(json.dumps(job) + '\\n')\n"
                    "print('a line of a library')\nprint((here / 'answer.json').read_text(encoding='utf-8'))\n", encoding="utf-8")
    monkeypatch.setattr(hub_access, "PROBE", fake)
    monkeypatch.setattr(hub_access, "_known", {})

    def answer(state: str):
        (tmp_path / "answer.json").write_text(json.dumps({"state": state, "detail": ""}), encoding="utf-8")
    answer.asked = lambda: [json.loads(x) for x in (tmp_path / "asked.jsonl").read_text(encoding="utf-8").splitlines()]
    answer("signed_out")
    return answer


def test_an_engine_without_conditions_is_never_asked(probed):
    s = hub_access.status(voices.clean(OMNI))
    assert (s["needed"], s["state"], s["repo"]) == (False, "ready", "") and hub_access.status(None)["needed"] is False
    with pytest.raises(FileNotFoundError):
        probed.asked()                                                  # the program was not even run


def test_the_environment_is_asked_once_then_only_on_demand(probed):
    engine = voices.clean(POCKET)
    s = hub_access.status(engine)
    assert (s["needed"], s["state"], s["repo"], s["name"]) == (True, "signed_out", "kyutai/pocket-tts", "Pocket TTS")
    assert s["login"].endswith("hf auth login")
    probed("ready")
    assert hub_access.status(engine)["state"] == "signed_out" and len(probed.asked()) == 1     # kept
    assert hub_access.status(engine, fresh=True)["state"] == "ready" and probed.asked()[-1] == {"repo": "kyutai/pocket-tts"}


def test_a_token_goes_to_the_environment_and_nowhere_else(probed, tmp_path):
    engine, token = voices.clean(POCKET), "hf_" + "a1B2" * 8
    for typed in ("", "hello", "hf_short", "hf_with space" + "x" * 12, "sk-" + "a" * 30):
        with pytest.raises(hub_access.TokenError):
            hub_access.sign_in(engine, typed)
    with pytest.raises(FileNotFoundError):
        probed.asked()                                                  # what is not a token is not even sent
    probed("terms")
    s = hub_access.sign_in(engine, f"  {token}\n")
    assert s["state"] == "terms" and token not in json.dumps(s)         # by its standard input, and not in the answer
    assert probed.asked() == [{"repo": "kyutai/pocket-tts", "token": token}]
    assert hub_access.status(engine)["state"] == "terms" and len(probed.asked()) == 1


def test_an_environment_that_cannot_be_asked_is_said_not_raised(tmp_path, monkeypatch):
    monkeypatch.setattr(hub_access, "_known", {})
    gone = hub_access.probe(voices.clean({**POCKET, "command": [str(tmp_path / "no-python")]}))
    assert gone["state"] == "error" and gone["detail"]
    silent = tmp_path / "silent.py"
    silent.write_text("import sys\nprint('not json')\nprint('why', file=sys.stderr)\n", encoding="utf-8")
    monkeypatch.setattr(hub_access, "PROBE", silent)
    assert hub_access.probe(voices.clean(POCKET)) == {"state": "error", "detail": "why"}


def test_what_an_engine_says_when_its_cloning_is_locked():
    assert hub_access.refused("Pocket TTS: ValueError: We could not download the weights for the model with voice cloning")
    assert hub_access.refused("GatedRepoError: 403") and not hub_access.refused("CUDA out of memory")


# --- the program run in the environment ---
class _Gated(Exception):
    pass


class _Http(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.response = SimpleNamespace(status_code=code)


def _hub(monkeypatch, token: str, check, login=None):
    """A `huggingface_hub` in its place: `check(repo, token)` is its auth_check."""
    errors = types.ModuleType("huggingface_hub.errors")
    errors.GatedRepoError, errors.HfHubHTTPError = _Gated, _Http
    hub = types.ModuleType("huggingface_hub")
    hub.get_token = lambda: token
    hub.HfApi = lambda: SimpleNamespace(auth_check=lambda repo, token=None: check(repo, token))
    hub.login = login or (lambda token, add_to_git_credential=False: None)
    monkeypatch.setitem(sys.modules, "huggingface_hub", hub)
    monkeypatch.setitem(sys.modules, "huggingface_hub.errors", errors)
    return hub


def _raising(error):
    def check(repo, token):
        raise error
    return check


@pytest.mark.parametrize("token, check, state", [
    ("", lambda repo, token: None, "signed_out"),
    ("hf_x", lambda repo, token: None, "ready"),
    ("hf_x", _raising(_Gated()), "terms"),
    ("hf_x", _raising(_Http(401)), "signed_out"),                       # a token deleted since
    ("hf_x", _raising(_Http(503)), "offline"),
    ("hf_x", _raising(OSError("no network")), "offline"),
])
def test_the_program_says_what_is_missing(monkeypatch, token, check, state):
    _hub(monkeypatch, token, check)
    assert hub_probe.answer({"repo": "kyutai/pocket-tts"})["state"] == state


def test_the_program_keeps_a_token_only_when_hugging_face_takes_it(monkeypatch, capsys):
    given = []
    _hub(monkeypatch, "hf_x", lambda repo, token: None, login=lambda token, add_to_git_credential=False: (print("Login successful"), given.append(token)))
    assert hub_probe.answer({"repo": "r", "token": " hf_new "}) == {"state": "ready", "detail": ""} and given == ["hf_new"]
    assert capsys.readouterr().out == ""                                # what the library prints is not the answer
    _hub(monkeypatch, "", lambda repo, token: None, login=_raising(ValueError("Invalid token hf_secret")))
    refused = hub_probe.answer({"repo": "r", "token": "hf_secret"})
    assert refused["state"] == "bad_token" and "hf_secret" not in json.dumps(refused)


def test_the_program_without_the_library_says_so(monkeypatch):
    monkeypatch.setitem(sys.modules, "huggingface_hub", None)           # import raises ImportError
    assert hub_probe.answer({"repo": "r"})["state"] == "no_library"


# --- the routes ---
@pytest.fixture
def web(tmp_path, monkeypatch, probed):
    monkeypatch.setattr(config, "USER_FILE", tmp_path / "settings" / "config.json")
    config.USER_FILE.parent.mkdir(parents=True)
    config.USER_FILE.write_text(json.dumps({"voices": [POCKET, OMNI], "dubbing": {"engine": "pocket"}, "conversation": {"voice_engine": "omni"}}), encoding="utf-8")
    httpd = server.Server(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"

    def call(method, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(base + path, data=data, method=method, headers={"Content-Type": "application/json", "X-Language": "en"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)
    call.probed = probed
    yield call
    httpd.shutdown()
    httpd.server_close()


def test_the_page_is_told_what_the_cloning_waits_for(web):
    code, s = web("GET", "/api/voices/cloning?role=dubbing")
    assert code == 200 and (s["engine"], s["needed"], s["state"], s["repo"]) == ("pocket", True, "signed_out", "kyutai/pocket-tts")
    assert web("GET", "/api/voices/cloning?role=conversation")[1]["needed"] is False        # an OmniVoice: nothing to accept
    assert web("GET", "/api/voices/cloning?engine=nobody")[0] == 404
    web.probed("ready")
    assert web("GET", "/api/voices/cloning?engine=pocket")[1]["state"] == "signed_out"      # kept
    assert web("GET", "/api/voices/cloning?engine=pocket&fresh=1")[1]["state"] == "ready"


def test_a_token_given_on_the_page(web, caplog):
    token = "hf_" + "Zz9" * 10
    assert web("POST", "/api/voices/cloning/token", {"engine": "pocket", "token": "not one"})[0] == 400
    assert web("POST", "/api/voices/cloning/token", {"engine": "nobody", "token": token})[0] == 404
    web.probed("terms")
    with caplog.at_level("DEBUG"):
        code, s = web("POST", "/api/voices/cloning/token", {"engine": "pocket", "token": token})
    assert code == 200 and s["state"] == "terms" and token not in json.dumps(s)
    assert token not in caplog.text and token not in config.USER_FILE.read_text(encoding="utf-8")     # neither logged nor kept


def test_another_device_is_never_served_the_cloning_routes():
    a = remote.access({"web": {"listen": "0.0.0.0", "only": "conversation", "names": ["talk.example.invalid"], "proxies": ["192.0.2.1"]}})
    assert not a.allowed_path("GET", "/api/voices/cloning") and not a.allowed_path("POST", "/api/voices/cloning/token")
