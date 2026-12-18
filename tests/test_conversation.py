"""The Conversation tab: a conversation started with two languages, each turn (a recorded sound) transcribed and
translated into the other's language with the turns before as context, written into its .txt; a paid translator only
with the user's agreement; the language of the other person learnt at their first turn."""
import http.server
import io
import json
import shutil
import sys
import threading
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path
from types import SimpleNamespace

import pytest

from subtitles import config, muxing, translation, voice
from subtitles.web import conversation, server, service
from subtitles.web.conversation import Conversations


class Transcriber(http.server.BaseHTTPRequestHandler):
    """A false transcription server: the next answer of `answers` ({"language", "text"}), the language asked noted."""
    answers: list = []
    asked: list = []

    def log_message(self, *_a):
        pass

    def do_GET(self):
        self._send({"state": "ready"})

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        Transcriber.asked.append(b'name="language"' in body and body.split(b'name="language"\r\n\r\n')[1].split(b"\r\n")[0].decode())
        a = Transcriber.answers.pop(0)
        self._send({**a, "segments": [], "words": [{"word": w, "start": 0, "end": 1} for w in a["text"].split()]})

    def _send(self, d):
        body = json.dumps(d).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class Translator:
    """A false translator: « [<language>] <text> », the requests kept (their context)."""
    requests: list = []
    finished = 0

    def __init__(self, m, log):
        pass

    def prepare(self):
        pass

    def complete(self, system, request):
        Translator.requests.append((system, request))
        return "1. [" + system.split(" en ")[1].split(" ce qu")[0] + "] " + request.rsplit("1. ", 1)[1]

    def finish(self):
        Translator.finished += 1


def until(true, seconds=10):
    end = time.time() + seconds
    while not true():
        assert time.time() < end, "too long"
        time.sleep(0.02)


def sound() -> bytes:
    """Half a second of silence, as a WAV (ffmpeg reads it like the WebM of a browser)."""
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b"\0\0" * 8000)
    return out.getvalue()


@pytest.fixture
def conv(tmp_path, monkeypatch):
    Transcriber.answers, Transcriber.asked, Translator.requests, Translator.finished = [], [], [], 0
    tr = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Transcriber)
    threading.Thread(target=tr.serve_forever, daemon=True).start()
    monkeypatch.setattr(config, "USER_FILE", tmp_path / "settings" / "config.json")
    cfg = config.load()
    cfg["transcriptions"] = [{"id": "fake", "name": "Fake", "url": f"http://127.0.0.1:{tr.server_address[1]}"}]
    cfg["active_transcription"] = "fake"
    cfg["translators"] = [{"id": "local", "name": "Local AI", "type": "openai", "url": "http://127.0.0.1:8080", "model": "qwen"},
                          {"id": "claude", "name": "Claude", "type": "claude", "model": "claude-sonnet-5-5", "key": "env:NONE"},
                          {"id": "none", "type": "none"}]
    cfg["active_translator"] = "local"
    cfg["output_dir"] = str(tmp_path / "out")
    config.save(cfg)
    monkeypatch.setattr(translation, "create", Translator)
    monkeypatch.setattr(service, "conversations", Conversations())
    httpd = server.Server(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"

    def call(method, path, body=None, kind="application/json"):
        data = None if body is None else body if isinstance(body, bytes) else json.dumps(body).encode()
        req = urllib.request.Request(base + path, method=method, data=data, headers={"Content-Type": kind, "X-Language": "fr"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def turn(ident, who, language, text):
        Transcriber.answers.append({"language": language, "text": text})
        return call("POST", f"/api/conversation/{ident}/turn?who={who}", sound(), "audio/wav")

    yield SimpleNamespace(call=call, turn=turn, out=tmp_path / "out", base=base)
    httpd.shutdown()
    httpd.server_close()
    tr.shutdown()
    tr.server_close()


def test_what_the_page_is_told_before_starting(conv):
    code, d = conv.call("GET", "/api/conversation")
    assert code == 200 and d["conversation"] is None and d["transcription"] == "Fake"
    assert [(m["id"], m["paid"]) for m in d["translators"]] == [("local", False), ("claude", True)]   # the active one first, never "none"
    assert d["translators"][1]["cost"] and d["translators"][1]["estimate_turns"] == 100


def test_a_sound_of_the_page_made_shareable(conv):
    """« Share », on the end screen: a sound the page holds comes back as an M4A (what messaging applications play),
    whatever it was; a body that is no sound is refused."""
    def shareable(body, kind):
        req = urllib.request.Request(conv.base + "/api/conversation/shareable", method="POST", data=body, headers={"Content-Type": kind})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, r.headers.get("Content-Type"), r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers.get("Content-Type"), e.read()
    code, kind, body = shareable(sound(), "audio/wav")
    assert (code, kind) == (200, "audio/x-m4a") and body[4:8] == b"ftyp"
    assert shareable(sound(), "audio/webm;codecs=opus")[0] == 200          # ffmpeg reads the sound, not the name given
    code, _, body = shareable(b"not a sound", "audio/webm")
    assert code == 400 and "error" in json.loads(body)


def test_a_paid_translator_only_with_the_agreement(conv):
    assert conv.call("POST", "/api/conversation", {"me": "fr", "other": "en", "translator": "claude"})[0] == 402
    assert conv.call("POST", "/api/conversation", {"me": "fr", "other": "fr"})[0] == 400          # nothing to translate
    code, d = conv.call("POST", "/api/conversation", {"me": "fr", "other": "en", "translator": "claude", "spend_agreed": True})
    assert code == 200 and d["translator"] == "claude"


def test_a_conversation_in_turns(conv):
    code, c = conv.call("POST", "/api/conversation", {"me": "fr", "other": "en"})
    assert code == 200 and c["file"].endswith(".txt")
    code, t = conv.turn(c["id"], "me", "fr", "Bonjour, je cherche la gare.")
    assert code == 200 and (t["language"], t["target"], t["translated"]) == ("fr", "en", "[anglais] Bonjour, je cherche la gare.")
    code, t = conv.turn(c["id"], "other", "en", "It is ten minutes on foot.")
    assert t["translated"] == "[français] It is ten minutes on foot."
    assert "Contexte" in Translator.requests[1][1] and "Bonjour, je cherche la gare." in Translator.requests[1][1]   # the turn before, in French
    assert Transcriber.asked == [False, "en"]                  # French is not asked (as the projects do), English is
    text = open(c["file"], encoding="utf-8").read()
    assert "Bonjour, je cherche la gare." in text and "→ (en) : [anglais] Bonjour" in text and "It is ten minutes" in text
    code, t = conv.turn(c["id"], "me", "fr", "")               # nothing heard: said so, not kept
    assert code == 200 and t["said"] == ""
    code, d = conv.call("GET", "/api/conversation")
    assert len(d["conversation"]["turns"]) == 2
    code, d = conv.call("POST", f"/api/conversation/{c['id']}/end", {})
    assert code == 200 and d["ended"] and Translator.finished == 1
    assert conv.turn(c["id"], "me", "fr", "Encore ?")[0] == 404    # ended


def test_a_local_model_is_started_with_the_conversation_and_stopped_with_it(conv, monkeypatch):
    cfg = config.load()
    cfg["translators"][0]["command"] = ["a-model"]
    config.save(cfg)
    ready, prepared = threading.Event(), []

    class Slow(Translator):
        def prepare(self):
            prepared.append(1)
            assert ready.wait(10)
    monkeypatch.setattr(translation, "create", Slow)
    c = conv.call("POST", "/api/conversation", {"me": "fr", "other": "en", "translator": "local"})[1]
    until(lambda: prepared)                                      # before anyone has spoken
    threading.Timer(0.3, ready.set).start()
    code, t = conv.turn(c["id"], "me", "fr", "Bonjour.")         # the first turn waits for it
    assert code == 200 and t["translated"] and len(prepared) == 1
    conv.call("POST", f"/api/conversation/{c['id']}/end")
    assert Translator.finished == 1
    ready.clear()
    c = conv.call("POST", "/api/conversation", {"me": "fr", "other": "en", "translator": "local"})[1]
    until(lambda: len(prepared) == 2)
    conv.call("POST", f"/api/conversation/{c['id']}/end")        # ended while it starts: stopped all the same
    ready.set()
    until(lambda: Translator.finished == 2)


def test_the_language_of_the_other_found_at_their_first_turn(conv):
    _, c = conv.call("POST", "/api/conversation", {"me": "fr", "other": "", "keep": False})
    assert c["file"] == ""
    _, t = conv.turn(c["id"], "me", "fr", "Bonjour.")
    assert t["translated"] == "" and t["note"]                 # their language not known yet: said
    _, t = conv.turn(c["id"], "other", "es", "Hola, buenos días.")
    assert t["language"] == "es" and t["translated"] == "[français] Hola, buenos días."
    _, t = conv.turn(c["id"], "me", "fr", "Merci.")
    assert t["target"] == "es" and t["translated"] == "[espagnol] Merci."


def test_the_sounds_kept_only_when_asked_then_to_the_recycle_bin(conv, monkeypatch):
    _, c = conv.call("POST", "/api/conversation", {"me": "fr", "other": "en"})
    conv.turn(c["id"], "me", "fr", "Bonjour.")
    assert c["sounds"] == "" and conv.call("POST", f"/api/conversation/{c['id']}/end", {})[1]["sounds_count"] == 0  # off by default
    _, c = conv.call("POST", "/api/conversation", {"me": "fr", "other": "en", "keep_sounds": True})
    _, t = conv.turn(c["id"], "me", "fr", "Bonjour.")
    assert t["sound"] == "001-me.webm"
    conv.turn(c["id"], "me", "fr", "")                         # not understood: not kept, nor its sound
    _, t = conv.turn(c["id"], "other", "en", "Hello.")
    assert t["sound"] == "002-other.webm"
    _, d = conv.call("POST", f"/api/conversation/{c['id']}/end", {})
    folder = conv.out / "Conversations" / d["sounds"].rsplit("/", 1)[1]
    assert d["sounds_count"] == 2 and d["sounds_bytes"] == 2 * len(sound()) and folder.with_suffix(".txt").is_file()
    trashed = []
    monkeypatch.setattr(muxing, "to_trash", lambda f: False)
    assert conv.call("POST", f"/api/conversation/{c['id']}/sounds/trash", {})[1] == {"trashed": False, "count": 2}
    assert folder.is_dir()                                    # no recycle bin: they stay
    monkeypatch.setattr(muxing, "to_trash", lambda f: (trashed.append(f), shutil.rmtree(f), True)[2])
    assert conv.call("POST", f"/api/conversation/{c['id']}/sounds/trash", {})[1] == {"trashed": True, "count": 2}
    assert trashed == [folder] and not folder.exists() and folder.with_suffix(".txt").is_file()   # the folder at once; the text stays
    _, c = conv.call("POST", "/api/conversation", {"me": "fr", "other": "en", "keep": False, "keep_sounds": True})
    assert c["sounds"] == ""                                   # no text kept, no sounds beside it


def test_what_is_kept_by_default_and_the_sounds_of_every_conversation(conv, monkeypatch):
    d = conv.call("GET", "/api/conversation")[1]
    assert (d["keep"], d["keep_sounds"]) == (True, False)          # the voice of someone: only when asked
    cfg = config.load()
    cfg["conversation"] = {"keep": True, "keep_sounds": True}      # Settings, Conversation, What is kept
    config.save(cfg)
    assert conv.call("GET", "/api/conversation")[1]["keep_sounds"] is True
    root = conv.out / "Conversations"
    for name, files in {"2026-11-20 10-00-00": ["001-me.webm", "002-other.webm"], "2026-11-21 10-00-00": ["001-me.ogg"],
                        "2026-11-22 10-00-00": ["001-me.webm", "notes.docx"],    # something else in it: not a folder of sounds
                        "Mes enregistrements": ["001-me.webm"]}.items():          # not named as a conversation
        (root / name).mkdir(parents=True)
        (root / name).with_suffix(".txt").write_text("…", encoding="utf-8")
        for f in files:
            (root / name / f).write_bytes(b"x" * 100)
    (root / "2026-11-23 10-00-00").mkdir()                          # no .txt beside it
    (root / "2026-11-23 10-00-00" / "001-me.webm").write_bytes(b"x")
    _, c = conv.call("POST", "/api/conversation", {"me": "fr", "other": "en", "keep_sounds": True})
    conv.turn(c["id"], "me", "fr", "Bonjour.")                       # the conversation going on: left alone
    d = conv.call("GET", "/api/conversation/sounds")[1]
    assert (d["conversations"], d["files"], d["bytes"]) == (2, 3, 300) and d["folder"].endswith("/Conversations")
    trashed = []
    monkeypatch.setattr(muxing, "to_trash", lambda f: (trashed.append(f.name), shutil.rmtree(f), True)[2])
    assert conv.call("POST", "/api/conversation/sounds/trash", {})[1] == {"trashed": 2, "left": 0}
    assert sorted(trashed) == ["2026-11-20 10-00-00", "2026-11-21 10-00-00"]
    assert (root / "2026-11-20 10-00-00.txt").is_file() and (root / "Mes enregistrements").is_dir()   # the texts, and the rest, stay
    assert (Path(c["file"]).with_suffix("") / "001-me.webm").is_file()
    conv.call("POST", f"/api/conversation/{c['id']}/end", {})
    assert conv.call("GET", "/api/conversation/sounds")[1]["conversations"] == 1      # ended: its sounds are counted now


FAKE_VOICE = '''import json, sys, wave
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
job = json.loads(sys.stdin.readline())
first = job["engines"][0]["type"]
asked = Path(job["neutral_dir"]) / "asked.jsonl"
print("» " + json.dumps({"ready": True, "engine": first, "detail": ""}), flush=True)
for line in sys.stdin:
    r = json.loads(line)
    with asked.open("a", encoding="utf-8") as f:
        f.write(json.dumps({**r, "engines": job["engines"]}) + "\\n")
    if r["language"] == "xx" or (first == "omnivoice" and "Card full" in r["text"]):
        print("» " + json.dumps({"id": r["id"], "ok": False, "error": "no voice here"}), flush=True)
        continue
    with wave.open(r["out"], "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(b"\\0\\0" * 2400)
    print("» " + json.dumps({"id": r["id"], "ok": True, "engine": first, "seconds": 0.1}), flush=True)
'''


def test_the_translation_said_aloud_with_the_voice_of_the_one_who_spoke(conv, monkeypatch, tmp_path):
    assert conv.call("GET", "/api/conversation")[1]["voice_possible"] is False      # the Voice engine not set up: no voice offered
    worker = tmp_path / "fake_voice.py"
    worker.write_text(FAKE_VOICE, encoding="utf-8")
    monkeypatch.setattr(voice, "WORKER", worker)
    cfg = config.load()
    cfg["dubbing"] = {**cfg["dubbing"], "enabled": True, "command": [sys.executable], "model": "fake", "wsl": False}
    config.save(cfg)
    d = conv.call("GET", "/api/conversation")[1]
    assert (d["voice_possible"], d["voice"], d["other_voice"]) == (True, True, "neutral")     # theirs only if they agree

    def heard(c, n):
        try:
            with urllib.request.urlopen(f"{conv.base}/api/conversation/{c['id']}/voice/{n}", timeout=20) as r:
                return r.status, r.headers["Content-Type"], r.read()[:4]
        except urllib.error.HTTPError as e:
            return e.code, "", json.loads(e.read())["error"]

    _, c = conv.call("POST", "/api/conversation", {"me": "fr", "other": "en", "voice": True, "clone_other": False})
    _, t = conv.turn(c["id"], "me", "fr", "Bonjour, je cherche la gare.")
    assert t["voice"] == 1 and heard(c, 1) == (200, "audio/wav", b"RIFF")
    _, t = conv.turn(c["id"], "other", "en", "It is ten minutes on foot.")
    assert heard(c, 2)[0] == 200
    assert conv.call("GET", "/api/conversation")[1]["conversation"]["voice"]["engine"] == "omnivoice"
    work = Path(service.conversations.current.work)
    asked = [json.loads(x) for x in (work / "asked.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [(a["voice"], a["language"], bool(a["ref_audio"])) for a in asked] == [("me", "en", True), ("neutral", "fr", False)]
    assert asked[0]["ref_text"] == "Bonjour, je cherche la gare."
    assert [(e["type"], e["steps"]) for e in asked[0]["engines"]] == [("omnivoice", 16), ("pocket", 16)]   # one environment: one worker
    conv.call("POST", f"/api/conversation/{c['id']}/end", {})
    assert heard(c, 1)[0] == 200                               # ended: what was said can still be fetched
    _, c2 = conv.call("POST", "/api/conversation", {"me": "fr", "other": "en", "voice": True, "clone_other": True})    # their voice cloned: they agreed
    assert not work.exists()                                   # the voice of the conversation before: gone
    conv.turn(c2["id"], "other", "en", "Hello.")
    assert heard(c2, 1)[0] == 200
    asked = [json.loads(x) for x in (Path(service.conversations.current.work) / "asked.jsonl").read_text(encoding="utf-8").splitlines()]
    assert asked[-1]["voice"] == "other" and asked[-1]["ref_audio"]
    _, c3 = conv.call("POST", "/api/conversation", {"me": "fr", "other": "en"})                 # not asked: no voice
    _, t = conv.turn(c3["id"], "me", "fr", "Bonjour.")
    assert "voice" not in t and heard(c3, 1)[0] == 404


def test_nothing_of_a_voice_stays_after_the_conversation(conv, monkeypatch, tmp_path):
    """The translated voice needs sounds of the two persons while they speak: the turn being handled, the recording a
    voice is cloned from, the sentences said. None outlives the conversation (a service that never stops, on a home
    server, would otherwise keep the last one for good), and nothing of a person whose voice is not cloned is kept."""
    worker = tmp_path / "fake_voice.py"
    worker.write_text(FAKE_VOICE, encoding="utf-8")
    monkeypatch.setattr(voice, "WORKER", worker)
    monkeypatch.setattr(conversation, "WORK_KEPT_S", 0.3)
    cfg = config.load()
    cfg["dubbing"] = {**cfg["dubbing"], "enabled": True, "command": [sys.executable], "model": "fake", "wsl": False}
    config.save(cfg)

    def heard(c, n):
        try:
            with urllib.request.urlopen(f"{conv.base}/api/conversation/{c['id']}/voice/{n}", timeout=20) as r:
                return r.status
        except urllib.error.HTTPError as e:
            return e.code

    _, c = conv.call("POST", "/api/conversation", {"me": "fr", "other": "en", "voice": True, "clone_other": False})
    conv.turn(c["id"], "me", "fr", "Bonjour, je cherche la gare.")
    conv.turn(c["id"], "other", "en", "It is ten minutes on foot.")
    assert (heard(c, 1), heard(c, 2)) == (200, 200)
    work = Path(service.conversations.current.work)
    assert not (work / "turn.wav").exists()                                    # the turn itself: gone once handled
    assert sorted(f.name for f in work.glob("ref-*")) == ["ref-me-1.wav"]      # their voice is neutral: no recording of it
    conv.call("POST", f"/api/conversation/{c['id']}/end", {})
    for _ in range(100):                                                       # a moment for the page to fetch the last ones
        if not work.exists():
            break
        time.sleep(0.05)
    assert not work.exists() and heard(c, 1) == 404                            # then gone, without waiting for another one


def test_the_voice_engines_of_the_settings(conv, monkeypatch, tmp_path):
    worker = tmp_path / "fake_voice.py"
    worker.write_text(FAKE_VOICE, encoding="utf-8")
    monkeypatch.setattr(voice, "WORKER", worker)
    page = conv.call("GET", "/api/config")[1]                  # never saved: drawn from [dubbing], which is off
    assert [(e["id"], e["type"]) for e in page["voices"]] == [("omnivoice", "omnivoice"), ("pocket", "pocket")]
    assert (page["dubbing"]["engine"], page["conversation"]["voice_engine"], page["conversation"]["voice_fallback"]) == ("", "", "")

    cfg = config.load()                                        # two environments: the card, the processor
    cfg["voices"] = [{"id": "gpu", "type": "omnivoice", "name": "Carte", "command": [sys.executable], "model": "m", "steps": "24"},
                     {"id": "cpu", "type": "pocket", "name": "Processeur", "command": [sys.executable, "-X", "utf8"]}]
    cfg["dubbing"]["engine"] = "gpu"
    cfg["conversation"].update(voice_engine="gpu", voice_fallback="cpu")
    config.save(cfg)
    d = config.load()["dubbing"]                               # the dubbing reads its engine where it always did
    assert (d["enabled"], d["command"], d["model"], d["steps"]) == (True, [sys.executable], "m", 24)
    info = conv.call("GET", "/api/conversation")[1]
    assert info["voice_possible"] and [e["id"] for e in info["voice_engines"]] == ["gpu", "cpu"]

    _, c = conv.call("POST", "/api/conversation", {"me": "fr", "other": "en", "voice": True})
    _, t = conv.turn(c["id"], "me", "fr", "Bonjour.")          # the card says it
    with urllib.request.urlopen(f"{conv.base}/api/conversation/{c['id']}/voice/{t['voice']}", timeout=20) as r:
        assert r.status == 200                                 # said (in the background): its engine is known
    assert conv.call("GET", "/api/conversation")[1]["conversation"]["voice"]["engine"] == "omnivoice"
    _, t = conv.turn(c["id"], "me", "fr", "Card full now.")    # the card cannot: the processor says it
    with urllib.request.urlopen(f"{conv.base}/api/conversation/{c['id']}/voice/{t['voice']}", timeout=20) as r:
        assert r.status == 200
    assert conv.call("GET", "/api/conversation")[1]["conversation"]["voice"]["engine"] == "pocket"

    _, c = conv.call("POST", "/api/conversation", {"me": "fr", "other": "en", "voice": True, "voice_engine": "cpu"})   # one alone
    conv.turn(c["id"], "me", "fr", "Bonjour.")
    said = Path(service.conversations.current.work) / "asked.jsonl"
    for _ in range(200):                                        # said in the background: written once the engine was asked
        if said.is_file() and said.read_text(encoding="utf-8").strip():
            break
        time.sleep(0.05)
    asked = [json.loads(x) for x in said.read_text(encoding="utf-8").splitlines()]
    assert [[e["type"] for e in a["engines"]] for a in asked] == [["pocket"]]

    r = conv.call("POST", "/api/test", {"kind": "voice", "engine": cfg["voices"][1]})[1]    # Settings › Test: a sentence said
    assert r["ok"] and "Pocket TTS" in r["detail"], r

    cfg = config.load()
    cfg["dubbing"]["engine"] = ""                              # « None: no dubbing »
    config.save(cfg)
    assert config.load()["dubbing"]["enabled"] is False


def test_a_new_conversation_ends_the_one_before(conv):
    _, a = conv.call("POST", "/api/conversation", {"me": "fr", "other": "en"})
    conv.turn(a["id"], "me", "fr", "Bonjour.")
    _, b = conv.call("POST", "/api/conversation", {"me": "en", "other": "de"})
    assert Translator.finished == 1 and conv.turn(a["id"], "me", "fr", "Encore.")[0] == 404
    assert conv.call("GET", "/api/conversation")[1]["conversation"]["id"] == b["id"]
    assert conv.call("POST", f"/api/conversation/{b['id']}/turn?who=someone", sound(), "audio/wav")[0] == 400


def hand_to(command, name="the notes"):
    cfg = config.load()
    cfg["conversation"] = {**cfg["conversation"], "hand_to": command, "hand_to_name": name}
    config.save(cfg)


def test_the_text_handed_to_a_command_at_the_end_then_removed(conv, tmp_path):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    hand_to([sys.executable, "-c", "import sys, pathlib; pathlib.Path(sys.argv[1]).write_bytes(sys.stdin.buffer.read())",
             str(inbox / "{start}-conversation-{id}.txt")])
    assert conv.call("GET", "/api/conversation")[1]["hand_name"] == "the notes"
    _, c = conv.call("POST", "/api/conversation", {"me": "fr", "other": "en"})
    conv.turn(c["id"], "me", "fr", "Bonjour, je cherche la gare.")
    _, d = conv.call("POST", f"/api/conversation/{c['id']}/end", {})
    assert d["handed"] == {"ok": True} and d["file"] == "" and not Path(c["file"]).exists()      # handed, not copied
    (sent,) = inbox.iterdir()
    assert sent.name.endswith(f"-conversation-{c['id']}.txt") and sent.name[:4].isdigit() and "_" in sent.name
    assert "Bonjour, je cherche la gare." in sent.read_text(encoding="utf-8")
    # Without a turn: nothing handed, its .txt (a heading only) goes.
    _, c = conv.call("POST", "/api/conversation", {"me": "fr", "other": "en"})
    _, d = conv.call("POST", f"/api/conversation/{c['id']}/end", {})
    assert d["handed"] is None and d["file"] == "" and not Path(c["file"]).exists() and len(list(inbox.iterdir())) == 1


COPY_WITH_SOUNDS = """import shutil, sys, pathlib
out = pathlib.Path(sys.argv[1])
(out / sys.argv[2]).write_bytes(sys.stdin.buffer.read())
if sys.argv[3]:
    shutil.copytree(sys.argv[3], out / pathlib.Path(sys.argv[3]).name)
"""


def test_the_sounds_handed_with_the_text_when_the_command_takes_them(conv, tmp_path):
    folder = tmp_path / "shared"
    folder.mkdir()
    hand_to([sys.executable, "-c", COPY_WITH_SOUNDS, str(folder), "{name}", "{sounds}"])
    _, c = conv.call("POST", "/api/conversation", {"me": "fr", "other": "en", "keep_sounds": True})
    conv.turn(c["id"], "me", "fr", "Bonjour.")
    conv.turn(c["id"], "other", "en", "Hello.")
    _, d = conv.call("POST", f"/api/conversation/{c['id']}/end", {})
    name = Path(c["file"]).name
    assert d["handed"] == {"ok": True} and d["file"] == "" and d["sounds"] == ""
    assert not Path(c["file"]).exists() and not Path(c["sounds"]).exists()            # nothing left here
    assert "Bonjour." in (folder / name).read_text(encoding="utf-8")
    assert sorted(f.name for f in (folder / Path(c["sounds"]).name).iterdir()) == ["001-me.webm", "002-other.webm"]
    # A command not given {sounds}: the text handed on, the sounds stay here with their .txt.
    hand_to([sys.executable, "-c", COPY_WITH_SOUNDS, str(folder), "{name}", ""])
    _, c = conv.call("POST", "/api/conversation", {"me": "fr", "other": "en", "keep_sounds": True})
    conv.turn(c["id"], "me", "fr", "Encore.")
    _, d = conv.call("POST", f"/api/conversation/{c['id']}/end", {})
    assert d["handed"] == {"ok": True} and Path(c["file"]).is_file() and Path(c["sounds"]).is_dir()


def test_a_text_that_could_not_be_handed_stays(conv):
    hand_to([sys.executable, "-c", "import sys; sys.stdin.read(); sys.stderr.write('name refused'); sys.exit(2)"])
    _, c = conv.call("POST", "/api/conversation", {"me": "fr", "other": "en"})
    conv.turn(c["id"], "me", "fr", "Bonjour.")
    _, d = conv.call("POST", f"/api/conversation/{c['id']}/end", {})
    assert d["handed"] == {"ok": False, "detail": "name refused"} and d["file"] == c["file"] and Path(c["file"]).is_file()
    hand_to([])                                                # none: kept as before, nothing said
    _, c = conv.call("POST", "/api/conversation", {"me": "fr", "other": "en"})
    _, d = conv.call("POST", f"/api/conversation/{c['id']}/end", {})
    assert d["handed"] is None and Path(c["file"]).is_file()


def test_a_conversation_without_a_turn_ends_by_itself(conv):
    cfg = config.load()
    assert cfg["conversation"]["idle_end_min"] == 15
    cfg["conversation"]["idle_end_min"] = 0.02                 # 1.2 s
    config.save(cfg)
    _, c = conv.call("POST", "/api/conversation", {"me": "fr", "other": "en"})
    assert conv.call("GET", "/api/conversation")[1]["idle_end_min"] == 0.02
    time.sleep(0.6)
    assert conv.turn(c["id"], "me", "fr", "Bonjour.")[0] == 200     # a turn: the time starts again
    time.sleep(0.8)
    assert conv.call("GET", "/api/conversation")[1]["conversation"]["id"] == c["id"]
    time.sleep(1.5)
    assert conv.call("GET", "/api/conversation")[1]["conversation"] is None
    assert service.conversations.current.ended_by == "idle" and Translator.finished == 1
    assert conv.turn(c["id"], "me", "fr", "Encore ?")[0] == 404


def test_a_list_of_files_sent_as_a_sound_is_not_read(conv, tmp_path):
    """ffmpeg left to guess takes a list of files for a sound and reads what it names: a file of this disk would come
    back in the answer. Refused as any body that is no sound."""
    def shareable(body):
        req = urllib.request.Request(conv.base + "/api/conversation/shareable", method="POST", data=body, headers={"Content-Type": "audio/webm"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status
        except urllib.error.HTTPError as e:
            return e.code
    kept = tmp_path / "kept.wav"
    kept.write_bytes(sound())
    assert shareable(sound()) == 200
    assert shareable(f"ffconcat version 1.0\nfile '{kept.as_posix()}'\n".encode()) == 400
    assert shareable(f"#EXTM3U\n#EXTINF:1,\n{kept.as_posix()}\n#EXT-X-ENDLIST\n".encode()) == 400
    assert set(conversation.SOUND_FORMATS.split(",")) >= {"webm", "ogg", "mp4", "wav"}        # what a browser records
