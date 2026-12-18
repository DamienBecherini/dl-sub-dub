"""The Video calls and listening tab: the sentences cut at the silences (live_audio.Cutter), the translation kept open
with its relief (live_translation, a false `claude` that answers as Claude Code does in stream-json), and the listening
of the service (web/live.py: a false capture that says sentences, a false transcription server, a false translator)."""
import http.server
import json
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from types import SimpleNamespace

import pytest

np = pytest.importorskip("numpy")

from subtitles import config, live_audio, live_translation, translation  # noqa: E402
from subtitles.web import server, service  # noqa: E402
from subtitles.web.live import Listenings  # noqa: E402

RATE, BLOCK = live_audio.RATE, live_audio.BLOCK


def tone(seconds, level=0.1):
    t = np.arange(int(seconds * RATE)) / RATE
    return (level * np.sin(2 * np.pi * 220 * t)).astype(np.float32)


def quiet(seconds, level=0.001):
    return (level * np.random.default_rng(1).standard_normal(int(seconds * RATE))).astype(np.float32)


def cut(signal):
    c = live_audio.Cutter()
    out = []
    for i in range(0, len(signal) - BLOCK + 1, BLOCK):
        out += c.feed(signal[i:i + BLOCK])
    return out + c.flush()


# --- the sentences ---
def test_a_sentence_ends_after_a_silence_with_a_little_before_and_after():
    got = cut(np.concatenate([quiet(1), tone(1.5), quiet(1)]))
    assert len(got) == 1
    assert 1.5 + 0.2 <= len(got[0]) / RATE <= 1.5 + 0.25 + 0.2          # the start of the word kept, little of the silence


def test_a_click_or_a_cough_is_not_a_sentence():
    assert cut(np.concatenate([quiet(1), tone(0.2), quiet(1)])) == []


def test_two_sentences_apart_and_the_noise_of_the_room_followed():
    noisy = 0.01                                    # a room louder than the threshold at the start: learnt, not speech
    got = cut(np.concatenate([quiet(2, noisy), tone(1, 0.2), quiet(1, noisy), tone(2, 0.2), quiet(1, noisy)]))
    assert [round(len(s) / RATE) for s in got] == [1, 2]


def test_a_sentence_too_long_is_cut_at_its_quietest_moment():
    speech = np.concatenate([tone(10.5), quiet(0.3, 0.004), tone(5)])   # a short breath, too short to end a sentence
    got = cut(np.concatenate([quiet(1), speech, quiet(1)]))
    assert len(got) == 2
    assert 10.5 <= len(got[0]) / RATE <= 11.2                          # cut in the breath, not in a word


def speech_like(seconds, level=0.1, seed=2):
    """Words and short pauses: a tone switched on and off every few tenths of a second."""
    rng = np.random.default_rng(seed)
    out, total = [], 0.0
    while total < seconds:
        n = rng.uniform(0.2, 0.5) if len(out) % 2 == 0 else 0.15
        out.append(tone(n, level) if len(out) % 2 == 0 else quiet(n))
        total += n
    return np.concatenate(out)[:int(seconds * RATE)]


# --- the others' sound taken out of your microphone (live_audio.Canceller) ---
def babble(seconds, level=0.1, seed=2):
    """Words and short pauses of a voice: noise shaped a little like one (an echo canceller learns the way back of
    every pitch: a pure tone would teach it one only)."""
    rng = np.random.default_rng(seed)
    out, total = [], 0.0
    while total < seconds:
        word = len(out) % 2 == 0
        n = int((rng.uniform(0.2, 0.5) if word else 0.15) * RATE)
        x = np.convolve(rng.standard_normal(n), np.ones(6) / 6, mode="same") if word else np.zeros(n)
        out.append(level * x / (x.std() or 1))
        total += n / RATE
    return np.concatenate(out)[:int(seconds * RATE)].astype(np.float32)


def heard_by_both(others, mic, canceller, mic_late=640):
    """The blocks of the output and of the microphone given as their two threads would, by the time each comes (the
    microphone started `mic_late` samples after the output, as on 27/11/2026: 40 ms) → where each sentence of the
    microphone starts, in seconds from the start of the output."""
    mine = mic[mic_late:]
    comes = [((i + 1) * BLOCK / RATE, "theirs", i) for i in range(len(others) // BLOCK)]
    comes += [((mic_late + (j + 1) * BLOCK) / RATE + 0.003, "mine", j) for j in range(len(mine) // BLOCK)]
    cutter, got = live_audio.Cutter(), []
    for t, who, i in sorted(comes):
        block = (others if who == "theirs" else mine)[i * BLOCK:(i + 1) * BLOCK]
        if who == "theirs":
            if canceller:
                canceller.others(block, 1000 + t)
            continue
        if cutter.feed(canceller.clean(block, 1000 + t) if canceller else block):
            got.append(round((mic_late + cutter.cuts[-1][0]) / RATE, 1))
    return got


def test_your_voice_heard_over_the_others_without_their_sound_that_leaks_into_your_microphone():
    """The case of 27/11/2026: a headset whose earpieces leak into its microphone (their sound back 30 ms later, at
    about a tenth of its level), and a voice that speaks quietly (about twice as loud as the leak only). The others
    speak for 20 s; you speak twice over them, and once after."""
    pytest.importorskip("pywebrtc_audio")
    others = np.concatenate([quiet(1), babble(20), quiet(6)])
    way_back = np.zeros(int(0.03 * RATE) + 32, dtype=np.float32)
    way_back[int(0.03 * RATE):] = 0.06 * 0.5 ** np.arange(32)                    # 30 ms later, a short ring
    leak = np.convolve(others, way_back)[:len(others)]
    voice = np.zeros_like(others)
    for start, length, seed in ((6, 2.0, 5), (13, 2.5, 6), (22, 2.0, 7)):
        n = int(length * RATE)
        voice[int(start * RATE):int(start * RATE) + n] = babble(length, 0.03, seed)
    mic = (leak + voice + quiet(len(others) / RATE, 0.0002)).astype(np.float32)
    loud = [np.percentile(np.sqrt((x[:len(x) // BLOCK * BLOCK].reshape(-1, BLOCK) ** 2).mean(1)), 90) for x in (leak, voice)]
    assert 0.3 < loud[0] / loud[1] < 0.6                                       # the leak about half as loud as your voice
    got = heard_by_both(others, mic, live_audio.Canceller())
    assert len(got) == 3 and all(abs(a - b) < 0.5 for a, b in zip(got, (6, 13, 22)))   # yours, and yours only
    assert heard_by_both(others, mic, None)[0] < 5                               # without it: their words taken for yours


class Pairs:
    """A canceller's processor that says what it was given as the others' sound."""
    def process(self, near, far):
        return far


def test_the_others_sound_paired_with_yours_by_the_time_it_was_heard():
    c = live_audio.Canceller(processor=Pairs())
    theirs = np.arange(RATE, dtype=np.float32) / RATE              # each of their samples says when it was heard
    for i in range(4):
        got = c.clean(np.ones(BLOCK, dtype=np.float32), 99.0 + i * 0.02)
    assert not got.any()                                           # nothing of theirs yet: silence given as theirs
    c = live_audio.Canceller(processor=Pairs())
    paired = {}
    for i in range(30):                    # their blocks, one of them late; your microphone started 40 ms after them
        c.others(theirs[i * BLOCK:(i + 1) * BLOCK], 100 + (i + 1) * 0.02 + (0.03 if i == 5 else 0))
        paired[i] = c.clean(np.ones(BLOCK, dtype=np.float32), 100.04 + (i + 1) * 0.02)
    assert not any(paired[i].any() for i in range(c.late_blocks))  # yours cleaned 3 blocks later: silence first
    # your block 10, heard from 0.04 + 0.2 s, cleaned 3 blocks later, with theirs 20 ms ahead (given before its leak)
    assert np.allclose(paired[13], 0.04 + 0.2 + 0.02 + np.arange(BLOCK) / RATE, atol=1e-4)
    assert np.allclose(paired[3], 0.06 + np.arange(BLOCK) / RATE, atol=1e-4)
    for i in range(30, 120):                                         # theirs no longer come (the output stopped)
        last = c.clean(np.ones(BLOCK, dtype=np.float32), 100.04 + (i + 1) * 0.02)
    assert not last.any()                                            # silence past the last received


def test_a_sound_that_stops_in_the_middle_of_a_word_is_counted_not_the_end_of_a_sentence():
    capture = live_audio.Capture("output", "", lambda *_: None, lambda *_: None)
    fading = tone(1.5) * np.concatenate([np.ones(RATE), np.linspace(1, 0.02, RATE // 2)]).astype(np.float32)   # a sentence that ends
    zeros = np.zeros(RATE // 2, dtype=np.float32)
    signal = np.concatenate([quiet(1), fading, zeros, zeros, tone(1), zeros, tone(1), quiet(1)])        # then one cut in a word
    for i in range(0, len(signal) - BLOCK + 1, BLOCK):
        block = signal[i:i + BLOCK]
        capture._watch(block, 0.02 if i != RATE * 2 else 0.35)       # one block came late
        capture.cutter.feed(block)
    s = capture.stats()
    assert (s["stops"], s["late"], s["latest_s"]) == (1, 1, 0.35)
    assert live_audio.BUFFER >= RATE                                 # a second at least kept by Windows between two reads


def test_a_source_that_gives_nothing_at_all_is_said_to_the_page():
    """The listening of an output that plays nothing (the sound went to a headset while the speakers were listened to,
    27/11/2026) gives exact zeros: the page asks whether the sound goes elsewhere, and stops asking once it comes."""
    told = []
    capture = live_audio.Capture("output", "", lambda *_: None, lambda *_: None, on_change=lambda: told.append(capture.silent))
    zeros = np.zeros(BLOCK, dtype=np.float32)
    for _ in range(int(live_audio.SILENT_S * RATE / BLOCK) - 1):
        capture._watch(zeros, 0.02)
    assert not capture.silent and told == []
    for block in (zeros, quiet(0.02, 0.0005)):            # 10 s of nothing, then the faint noise of a player
        capture._watch(block, 0.02)
    assert told == [True, False] and not capture.silent
    for _ in range(100):                                   # a room, however quiet, is never exactly zero
        capture._watch(quiet(0.02, 0.0001), 0.02)
    assert told == [True, False]


def test_a_wav_for_the_transcription_server(tmp_path):
    live_audio.to_wav(tone(0.5), tmp_path / "s.wav")
    import wave
    with wave.open(str(tmp_path / "s.wav")) as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()) == (1, 2, RATE, RATE // 2)


# --- the translation kept open ---
FAKE_CLAUDE = r'''
import json, os, sys
for line in sys.stdin:
    text = json.loads(line)["message"]["content"]
    sentence = text.rsplit("1. ", 1)[1]
    answer = "1. ok" if "ok" in text and "À traduire" not in text else f"1. EN:{sentence} ({os.getpid()})"
    half = len(answer) // 2
    for part in (answer[:half], answer[half:]):
        print(json.dumps({"type": "stream_event", "event": {"type": "content_block_delta", "delta": {"type": "text_delta", "text": part}}}), flush=True)
    print(json.dumps({"type": "result", "subtype": "success", "result": answer, "usage": {"input_tokens": 10, "output_tokens": 3}}), flush=True)
'''


@pytest.fixture
def fake_claude(tmp_path, monkeypatch):
    program = tmp_path / "claude.py"
    program.write_text(FAKE_CLAUDE, encoding="utf-8")
    monkeypatch.setattr(translation, "claude_code_program", lambda m=None: [sys.executable, str(program)])
    monkeypatch.setattr(translation, "create", lambda m, log=print: SimpleNamespace(prepare=lambda: None))
    monkeypatch.setattr(live_translation, "ROTATE_TURNS", 4)
    return {"type": "claude_code", "id": "cc", "model": "opus"}


def pid(text):
    return text.rsplit("(", 1)[1].rstrip(")")


def test_one_claude_kept_open_its_relief_takes_over_and_a_stopped_one_is_replaced(fake_claude):
    d = live_translation.Direction(fake_claude, "en")
    try:
        shown, texts = [], []
        for n in range(1, 11):
            texts.append(d.translate(f"phrase {n}", shown.append))
            d.relief_ready.wait(10)                 # the time the next sentence is spoken: the relief gets ready
        assert [t.split(" (")[0] for t in texts] == [f"EN:phrase {n}" for n in range(1, 11)]
        assert any(s.startswith("EN:phrase 1") for s in shown)         # shown while written
        processes = [pid(t) for t in texts]
        assert processes[:4] == [processes[0]] * 4 and processes[4] != processes[0]   # a relief after 4 sentences
        assert len(set(processes)) == 3
        d.current.process.kill()
        d.current.process.wait()
        after = d.translate("phrase 11")
        assert after.startswith("EN:phrase 11") and pid(after) not in processes
    finally:
        d.close()


def test_another_translator_is_asked_once_a_sentence_with_the_ones_before(monkeypatch):
    asked = []

    class Local:
        def prepare(self):
            pass

        def complete(self, system, request):
            asked.append(request)
            return "1. EN:" + request.rsplit("1. ", 1)[1]

        def finish(self):
            pass
    monkeypatch.setattr(translation, "create", lambda m, log=print: Local())
    d = live_translation.Direction({"type": "openai"}, "en")
    for n in range(1, 6):
        d.translate(f"phrase {n}")
    assert "phrase 4" not in asked[0] and asked[4].count("EN:phrase") == live_translation.CONTEXT
    d.close()


# --- the listening of the service ---
class Transcriber(http.server.BaseHTTPRequestHandler):
    """A false transcription server: the next text of `texts`."""
    texts: list = []

    def log_message(self, *_a):
        pass

    def do_GET(self):
        self._send({"state": "ready"})

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        text = Transcriber.texts.pop(0) if Transcriber.texts else ""
        self._send({"language": "fr", "text": text, "segments": [], "words": [{"word": w, "start": 0, "end": 1} for w in text.split()]})

    def _send(self, d):
        body = json.dumps(d).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class Capture:
    """A false capture: says `sentences` (that many sentences of sound) once started, every source or the `only` one;
    whether a sentence went on in it at a given time (`sounded`): the next answer of `sounding`."""
    sentences = 0
    only: str | None = None
    sounding: list = []
    started: list = []
    instances: list = []
    cancellers: list = []

    def __init__(self, kind, device, on_sentence, on_error, on_change=lambda: None, canceller=None, record=None, remover=None,
                 without_us=False):
        self.kind, self.device, self.on_sentence = kind, device, on_sentence
        self.remover, self.without_us = remover, without_us
        self.speaking = False
        Capture.started.append((kind, device))
        Capture.cancellers.append(canceller)
        Capture.instances.append(self)

    def start(self):
        def say():
            for _ in range(Capture.sentences if Capture.only in (None, self.kind) else 0):
                self.on_sentence(tone(1), time.time())
        threading.Thread(target=say, daemon=True).start()

    def sounded(self, start, end):
        return Capture.sounding.pop(0)

    def stop(self):
        pass

    def join(self, timeout=None):
        pass


DEVICES = {"microphones": [{"id": "mic-1", "name": "Micro", "default": True}],
           "outputs": [{"id": "out-1", "name": "Speakers", "default": True}, {"id": "cable", "name": "CABLE Input", "default": False}]}


@pytest.fixture
def live(tmp_path, monkeypatch):
    Transcriber.texts, Capture.sentences, Capture.started, Capture.cancellers, Capture.instances = [], 0, [], [], []
    Capture.only, Capture.sounding = None, []
    tr = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Transcriber)
    threading.Thread(target=tr.serve_forever, daemon=True).start()
    monkeypatch.setattr(config, "USER_FILE", tmp_path / "settings" / "config.json")
    cfg = config.load()
    cfg["transcriptions"] = [{"id": "fake", "name": "Fake", "url": f"http://127.0.0.1:{tr.server_address[1]}"}]
    cfg["active_transcription"] = "fake"
    cfg["translators"] = [{"id": "local", "name": "Local AI", "type": "openai", "url": "http://127.0.0.1:8080", "model": "qwen"},
                          {"id": "claude", "name": "Claude", "type": "claude", "model": "claude-sonnet-5-5", "key": "env:NONE"}]
    cfg["active_translator"] = "local"
    cfg["output_dir"] = str(tmp_path / "out")
    config.save(cfg)

    class Local:
        def __init__(self, m, log=print):
            pass

        def prepare(self):
            pass

        def complete(self, system, request):
            return "1. EN:" + request.rsplit("1. ", 1)[1]

        def finish(self):
            pass
    monkeypatch.setattr(translation, "create", Local)
    monkeypatch.setattr(live_audio, "available", lambda: True)
    monkeypatch.setattr(live_audio, "devices", lambda: DEVICES)
    monkeypatch.setattr(live_audio, "Capture", Capture)
    from subtitles import process_loopback
    monkeypatch.setattr(process_loopback, "possible", lambda: False)      # their loopback, as on Linux and macOS
    from subtitles import live_mic
    monkeypatch.setattr(live_mic, "possible", lambda: False)              # the microphones of Windows left alone
    monkeypatch.setattr(service, "listenings", Listenings())
    httpd = server.Server(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"

    def call(method, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(base + path, method=method, data=data, headers={"Content-Type": "application/json", "X-Language": "fr"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    yield SimpleNamespace(call=call, base=base, out=tmp_path / "out")
    service.listenings.current and service.listenings._stop(service.listenings.current)
    httpd.shutdown()
    httpd.server_close()
    tr.shutdown()
    tr.server_close()


def test_what_the_page_is_told_before_starting(live):
    code, d = live.call("GET", "/api/live")
    assert code == 200 and d["available"] and d["listening"] is None and d["transcription"] == "Fake"
    assert d["devices"] == DEVICES and [m["id"] for m in d["translators"]] == ["local", "claude"]


def test_what_is_refused(live, monkeypatch):
    assert live.call("POST", "/api/live", {"me": "en", "other": "en", "mic": ""})[0] == 400        # nothing to translate
    assert live.call("POST", "/api/live", {"me": "en", "other": "fr"})[0] == 400                    # nothing listened to
    assert live.call("POST", "/api/live", {"me": "en", "other": "fr", "mic": "", "translator": "claude"})[0] == 402
    monkeypatch.setattr(live_audio, "available", lambda: False)
    code, d = live.call("POST", "/api/live", {"me": "en", "other": "fr", "mic": ""})
    assert code == 503 and "SoundCard" in d["error"]


def test_a_listening_of_the_others_transcribed_translated_and_kept(live):
    Transcriber.texts = ["Bonjour à tous.", "On commence ?"]
    Capture.sentences = 2
    code, d = live.call("POST", "/api/live", {"me": "en", "other": "fr", "output": "cable"})
    assert code == 200 and set(d["sources"]) == {"other"} and d["sources"]["other"]["name"] == "CABLE Input"
    for _ in range(100):                                    # listened to just after the answer
        if Capture.started:
            break
        time.sleep(0.02)
    assert Capture.started == [("output", "cable")]
    assert service.busy()                                      # the service does not stop while it listens
    for _ in range(100):
        d = live.call("GET", "/api/live")[1]["listening"]
        if d and len(d["lines"]) == 2 and all(line["done"] for line in d["lines"]):
            break
        time.sleep(0.05)
    assert [(line["who"], line["language"], line["said"], line["target"], line["translated"]) for line in d["lines"]] == [
        ("other", "fr", "Bonjour à tous.", "en", "EN:Bonjour à tous."), ("other", "fr", "On commence ?", "en", "EN:On commence ?")]
    code, end = live.call("POST", f"/api/live/{d['id']}/stop")
    assert code == 200 and end["ended"] and not service.busy()
    text = (live.out / "Visio").glob("*.txt").__next__().read_text(encoding="utf-8")
    assert "Bonjour à tous." in text and "EN:On commence ?" in text


def test_the_events_of_a_listening(live):
    Transcriber.texts = ["Une phrase."]
    Capture.sentences = 1
    d = live.call("POST", "/api/live", {"me": "en", "other": "fr", "mic": ""})[1]
    assert set(d["sources"]) == {"me"} and d["sources"]["me"]["name"] == "Micro"           # "" = the default one
    got = []
    with urllib.request.urlopen(f"{live.base}/api/live/{d['id']}/events", timeout=20) as r:
        for raw in r:
            if raw.startswith(b"data: "):
                e = json.loads(raw[6:])
                got.append(e)
                if e["lines"] and e["lines"][0]["done"]:
                    break
    assert got[-1]["lines"][0]["translated"] == "EN:Une phrase." and got[-1]["lines"][0]["who"] == "me"


def test_both_sources_share_the_canceller_and_a_listening_goes_on_without_it(live, monkeypatch):
    monkeypatch.setattr(live_audio, "can_cancel", lambda: True)
    monkeypatch.setattr(live_audio, "Canceller", lambda: "the canceller")
    d = live.call("POST", "/api/live", {"me": "fr", "other": "en", "mic": "", "output": "cable"})[1]
    for _ in range(100):
        if len(Capture.started) == 2:
            break
        time.sleep(0.02)
    assert Capture.cancellers == ["the canceller", "the canceller"]          # the output gives it theirs, the mic cleans
    live.call("POST", f"/api/live/{d['id']}/stop")
    Capture.started, Capture.cancellers = [], []
    monkeypatch.setattr(live_audio, "can_cancel", lambda: False)             # pywebrtc-audio missing: listened anyway
    d = live.call("POST", "/api/live", {"me": "fr", "other": "en", "mic": "", "output": "cable"})[1]
    for _ in range(100):
        if len(Capture.started) == 2:
            break
        time.sleep(0.02)
    assert Capture.cancellers == [None, None]
    live.call("POST", f"/api/live/{d['id']}/stop")
    d = live.call("POST", "/api/live", {"me": "fr", "other": "en", "mic": ""})[1]          # one source: nothing to take out
    live.call("POST", f"/api/live/{d['id']}/stop")


# --- a trial listening: the sound kept, to check the cutting against it ---
def test_a_trial_listening_keeps_the_sound_and_where_each_sentence_was_cut(tmp_path):
    import wave
    class Halves:                          # a canceller's processor: what the cutter hears is half of what came
        def process(self, near, far):
            return near * 0.5
    record = live_audio.TrialRecord(tmp_path / "trial")
    said = []
    capture = live_audio.Capture("mic", "", lambda s, t: said.append(s), lambda *_: None, record=record,
                                 canceller=live_audio.Canceller(processor=Halves()))
    signal = np.concatenate([quiet(1), tone(1.5), quiet(1), tone(0.2), quiet(1)])      # a sentence, then a click
    for i in range(0, len(signal) - BLOCK + 1, BLOCK):                                  # what Capture.run does
        block = signal[i:i + BLOCK]
        now = 100 + (i + BLOCK) / RATE
        heard = capture.hear(block, now)
        capture._said(capture.cutter.feed(heard))
        capture.track.block(block, now, capture.cutter, heard)
    capture._said(capture.cutter.flush())
    capture.track.close()
    record.close()
    folder = tmp_path / "trial"
    with wave.open(str(folder / "mic.wav")) as w, wave.open(str(folder / "mic-clean.wav")) as c:     # as received, as heard
        assert w.getframerate() == RATE and w.getnframes() == c.getnframes() == len(signal) // BLOCK * BLOCK
        received, heard = (np.frombuffer(x.readframes(x.getnframes()), dtype="<i2").astype(float) for x in (w, c))
        late = 3 * BLOCK                   # (cleaned 3 blocks later: Canceller)
        assert not heard[:late].any() and np.allclose(heard[late:], received[:-late] / 2, atol=1)
    rows = (folder / "mic.csv").read_text(encoding="utf-8").splitlines()
    assert rows[0] == "sample,t,level,noise,threshold,speaking" and len(rows) == 1 + len(signal) // BLOCK
    events = [json.loads(x) for x in (folder / "events.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [(e["event"], e["source"], e["kept"]) for e in events] == [("cut", "mic", True), ("cut", "mic", False)]
    first = events[0]
    assert 0.76 <= first["start"] / RATE <= 0.86 and 2.66 <= first["end"] / RATE <= 2.76   # the word's start, a little after (+ 60 ms)
    assert len(said) == 1 and len(said[0]) == first["end"] - first["start"]          # the samples given are those
    late = 3 * BLOCK                       # cut in what the cutter heard (half), given on as it came (whole)
    assert np.array_equal(said[0], signal[first["start"] - late:first["end"] - late])


def test_a_trial_listening_says_what_became_of_each_sentence(live, monkeypatch, tmp_path):
    monkeypatch.setenv("DL_SUB_DUB_LIVE_RECORD", str(tmp_path / "trials"))
    Transcriber.texts = ["Bonjour à tous."]
    Capture.sentences = 1
    d = live.call("POST", "/api/live", {"me": "en", "other": "fr", "output": "cable"})[1]
    assert d["recording"].endswith("/trials/" + d["id"])                       # the page says it
    for _ in range(100):
        got = live.call("GET", "/api/live")[1]["listening"]
        if got["lines"] and got["lines"][0]["done"]:
            break
        time.sleep(0.05)
    live.call("POST", f"/api/live/{d['id']}/stop")
    events = [json.loads(x) for x in (tmp_path / "trials" / d["id"] / "events.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [e["event"] for e in events] == ["start", "transcribed", "shown", "translated", "stop"]
    assert events[0]["sources"] == {"other": "CABLE Input"} and events[3]["translated"] == "EN:Bonjour à tous."
    assert events[1]["t_end"] == events[2]["t_end"] == events[3]["t_end"]         # one sentence followed from end to end


def test_no_sound_is_kept_without_the_trial_variable(live, monkeypatch):
    monkeypatch.delenv("DL_SUB_DUB_LIVE_RECORD", raising=False)
    d = live.call("POST", "/api/live", {"me": "en", "other": "fr", "mic": ""})[1]
    assert d["recording"] == ""
    live.call("POST", f"/api/live/{d['id']}/stop")


# --- the echo: the others heard again by your microphone ---
def test_an_echo_of_the_others_in_your_microphone_is_taken_away(tmp_path):
    from subtitles.web.live import Listening, similar
    assert similar("That is exactly what the status dots are for.", "That's exactly what the status dots are for")
    assert not similar("Une fois par mois.", "That is exactly what the status dots are for.")
    assert similar("Regular updates, verified backups.", "In exchange, it takes a little discipline, regular updates, "
                   "verified backups, and an eye on the state of your machines.")             # a piece of theirs
    assert not similar("Je fais des sauvegardes vérifiées.", "In exchange, it takes regular updates, verified backups.")
    listening = Listening("fr", "en", {"id": "local", "name": "Local"}, True, tmp_path)
    now = time.time()

    def line(who, said, at):
        return {"n": 0, "who": who, "language": "fr" if who == "me" else "en", "said": said, "target": "", "translated": "T",
                "done": True, "at": at, "heard_s": 0.5, "seconds": 1}
    mine = line("me", "That is exactly what the status dots are for.", now)      # heard first by the microphone
    assert listening.add(mine)
    listening.write(mine)
    assert listening.add(line("other", "That is exactly what the status dots are for.", now + 1))
    assert [x["who"] for x in listening.lines] == ["other"] and mine.get("dropped")      # taken away, from the .txt too
    assert "Vous" not in listening.file.read_text(encoding="utf-8")
    assert not listening.add(line("me", "That is exactly what the status dots are for!", now + 2))   # then: never shown
    assert listening.add(line("me", "Une fois par mois, et on garde une trace.", now + 3))
    assert listening.add(line("me", "That is exactly what the status dots are for.", now + 60))      # long after: not an echo


def test_a_sentence_in_the_others_language_in_your_microphone_is_an_echo(live):
    Transcriber.texts = ["Bonjour, je suis là et je vous entends bien.", "In exchange it takes a little discipline and an eye on the machines."]
    Capture.sentences = 2
    d = live.call("POST", "/api/live", {"me": "fr", "other": "en", "mic": ""})[1]
    for _ in range(100):
        got = live.call("GET", "/api/live")[1]["listening"]
        if got and got["lines"] and got["lines"][0]["done"] and not Transcriber.texts:
            break
        time.sleep(0.05)
    time.sleep(0.3)
    got = live.call("GET", "/api/live")[1]["listening"]
    assert [line["said"] for line in got["lines"]] == ["Bonjour, je suis là et je vous entends bien."]
    live.call("POST", f"/api/live/{d['id']}/stop")


def test_each_side_keeps_its_language_but_in_a_long_sentence():
    from subtitles.web.live import heard_language
    assert heard_language("Ça a l'air de marcher.", "fr", "hu") == "fr"                 # short: the engine guessed
    assert heard_language("Laissez-moi qu'on va parler.", "fr", "en") == "fr"
    assert heard_language("In exchange it takes a little discipline and an eye on the machines.", "fr", "") == "en"
    assert heard_language("Merci beaucoup à vous tous pour être venus ce matin si tôt", "fr", "it") == "fr"


def test_a_sentence_of_yours_in_their_language_is_an_echo_only_while_their_sound_plays(live):
    """« On reprend, on reprend, on reprend » looks English (three times "on"): dropped while nothing played, in a
    trial listening of 27/11/2026."""
    Transcriber.texts = ["On reprend, on reprend, on reprend.", "In exchange it takes a little discipline and an eye on the machines."]
    Capture.sentences, Capture.only = 2, "mic"
    Capture.sounding = [True]                    # the others speaking during the second (the first, short, stays yours)
    d = live.call("POST", "/api/live", {"me": "fr", "other": "en", "mic": "", "output": "out-1"})[1]
    for _ in range(100):
        got = live.call("GET", "/api/live")[1]["listening"]
        if got and got["lines"] and got["lines"][0]["done"] and not Capture.sounding:
            break
        time.sleep(0.05)
    time.sleep(0.3)
    got = live.call("GET", "/api/live")[1]["listening"]
    assert [line["said"] for line in got["lines"]] == ["On reprend, on reprend, on reprend."] and not Capture.sounding
    live.call("POST", f"/api/live/{d['id']}/stop")


def test_when_a_source_had_a_sentence_going_on():
    capture = live_audio.Capture("output", "", lambda samples, t: None, lambda e: None)
    sound = np.concatenate([np.zeros(RATE, np.float32), babble(1), np.zeros(2 * RATE, np.float32), babble(0.5, seed=3)])
    t0 = 100.0
    for i in range(len(sound) // BLOCK):
        capture.cutter.feed(sound[i * BLOCK:(i + 1) * BLOCK])
        capture._turn(t0 + (i + 1) * BLOCK / RATE)
    (start, end), = capture.spoke                  # the first sentence, from a little before its sound to its silence
    assert 100.5 < start < 101.0 and 102.0 < end < 102.8
    assert capture.sounded(101.2, 101.5) and capture.sounded(99.0, 101.0) and not capture.sounded(100.0, 100.4)
    assert not capture.sounded(103.0, 103.5)       # between both
    assert capture.speaking and capture.sounded(104.2, 104.4) and capture.sounded(104.1, 200.0)    # the one going on


# --- your translation said to the others, with your voice, into the virtual cable (web/live_voice.py) ---
class FakeVoice:
    """The voice engines (voice.Voice): ready at once; says a sentence as a short sound, or fails on « nope »."""
    asked: list = []
    warmed: list = []
    speeds: list = []

    def __init__(self, chain, folder):
        self.workers = [SimpleNamespace(ready=threading.Event())]
        self.workers[0].ready.set()
        self.state, self.engine, self.detail, self.stopped = "ready", "omnivoice", "", False
        self.busy = False

    def to_dict(self):
        return {"state": self.state, "engine": self.engine, "detail": self.detail}

    def say(self, text, language, voice, ref_audio, ref_text, out, speed=None):
        if Path(out).name == "warm.wav":                  # the engine warmed up, nothing played
            FakeVoice.warmed.append((text, language, voice))
            return {"ok": True, "engine": "omnivoice", "seconds": 0.1}
        FakeVoice.asked.append((text, language, voice, Path(ref_audio).name if ref_audio else None, ref_text))
        FakeVoice.speeds.append(speed)
        if text == "nope":
            return {"ok": False, "error": "the card is full"}
        live_audio.to_wav(tone(0.1), out)
        return {"ok": True, "engine": "omnivoice", "seconds": 0.1}

    def stop(self):
        self.stopped = True


@pytest.fixture
def speaking(monkeypatch):
    from subtitles.web import live_voice
    FakeVoice.asked, FakeVoice.warmed, FakeVoice.speeds = [], [], []
    played = []
    monkeypatch.setattr(live_voice.voice, "Voice", FakeVoice)

    def play(device, path, started=None):
        played.append((device, Path(path).name))
        if started:
            started(tone(0.1), RATE)
    monkeypatch.setattr(live_audio, "play", play)
    return SimpleNamespace(module=live_voice, played=played)


def test_your_sentences_said_in_order_with_your_longest_one_as_the_voice(speaking, tmp_path):
    told = []
    engine = FakeVoice([{"id": "omni"}], tmp_path)
    s = speaking.module.Speaker(engine, {"id": "cable", "name": "CABLE Input"}, lambda: told.append(1))
    lines = [{"n": n, "translated": t, "target": "en"} for n, t in ((1, "Hello."), (2, "nope"), (3, "Fine, thanks."))]
    s.say(lines[0])                                        # nothing of your voice yet: not said
    deadline = time.time() + 5
    while lines[0].get("voice") != "failed" and time.time() < deadline:      # (before your voice is heard)
        time.sleep(0.01)
    for seconds, said in ((1.5, "Bonjour."), (6, "Une longue phrase."), (14, "Trop longue."), (3, "Courte.")):
        s.remember(tone(seconds), said)
    for line in lines[1:]:
        s.say(line)
    s.stop()
    assert [x["voice"] for x in lines] == ["failed", "failed", "said"]
    assert "voice" in lines[0]["voice_error"] and lines[1]["voice_error"] == "the card is full"
    assert [a[0] for a in FakeVoice.asked] == ["nope", "Fine, thanks."]
    assert {a[4] for a in FakeVoice.asked} == {"Une longue phrase."}       # cloned from the longest under 10 s
    assert speaking.played == [("cable", "say-3.wav")] and told                # into the cable, the page told
    assert not s.work.exists() and not engine.stopped                        # its folder removed; the engine is the listening's


def test_a_voice_recorded_beforehand_is_the_one_cloned_whatever_is_said(speaking, tmp_path):
    mine = tmp_path / "mine.wav"
    live_audio.to_wav(tone(1), mine)
    s = speaking.module.Speaker(FakeVoice([], tmp_path), {"id": "out", "name": "Speakers"}, lambda: None, language="de",
                                reference=speaking.module.Recorded(mine, "Guten Tag."))
    until = time.time() + 5
    while not FakeVoice.warmed and time.time() < until:
        time.sleep(0.01)
    assert FakeVoice.warmed == [("Hallo zusammen.", "de", "me")]             # its print made before the first sentence
    s.remember(tone(6), "Une longue phrase.")
    lines = [{"n": n, "translated": "Danke.", "target": "de"} for n in (1, 2, 3)]
    for line, clone in zip(lines, (True, False, True)):                      # someone else speaks, then you again
        s.use(clone)
        s.say(line)
        until = time.time() + 5
        while line.get("voice") != "said" and time.time() < until:
            time.sleep(0.01)
    s.stop()
    mine_asked = ("Danke.", "de", "me", "mine.wav", "Guten Tag.")
    assert FakeVoice.asked == [mine_asked, ("Danke.", "de", "neutral", None, ""), mine_asked]
    assert mine.is_file()


def test_a_voice_is_played_with_sound_queued_ahead_and_to_its_end(tmp_path, monkeypatch):
    """SoundCard queues 10 ms by default: the program late by more left a hole in the voice (27/11/2026)."""
    written, asked = [], []

    class Player:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            written.append("stopped")

        def play(self, data):
            written.append(np.array(data))

    class Speaker:
        def player(self, samplerate, channels, blocksize):
            asked.append((samplerate, channels, blocksize))
            return Player()
    monkeypatch.setitem(sys.modules, "soundcard", SimpleNamespace(get_speaker=lambda device: Speaker()))
    monkeypatch.setattr(live_audio, "_com", lambda: None)
    live_audio.to_wav(babble(1, 0.01), tmp_path / "said.wav")
    live_audio.play("cable", tmp_path / "said.wav")
    ahead = round(RATE * live_audio.PLAY_AHEAD_S)
    assert asked == [(RATE, 1, ahead)] and ahead >= RATE // 4                  # far more than SoundCard's 10 ms
    voice, tail, end = written
    assert voice.shape == (RATE, 1) and np.abs(voice).max() > 0.05               # at a normal level
    assert tail.shape == (ahead, 1) and not tail.any() and end == "stopped"     # all of it played before the stop


def test_a_quiet_voice_is_said_at_a_normal_level_never_clipped():
    quiet_voice = babble(2, 0.01)                         # cloned from a quiet microphone
    loud = live_audio.to_speech_level(quiet_voice, RATE)
    levels = np.sqrt((loud[: len(loud) // BLOCK * BLOCK].reshape(-1, BLOCK) ** 2).mean(1))
    assert np.percentile(levels, 90) == pytest.approx(live_audio.SPEECH_LEVEL, rel=0.05) or np.abs(loud).max() <= 0.95
    assert np.abs(loud).max() <= 0.95 + 1e-6
    spiky = quiet_voice.copy()
    spiky[100] = 0.5                                      # a click in it: the peak limits the gain, nothing clips
    assert np.abs(live_audio.to_speech_level(spiky, RATE)).max() == pytest.approx(0.95)
    assert not live_audio.to_speech_level(np.zeros(RATE, dtype=np.float32), RATE).any()     # silence stays silent


def test_the_cable_is_found_among_the_outputs(speaking):
    assert speaking.module.cable(DEVICES["outputs"])["id"] == "cable"
    assert speaking.module.cable([{"id": "x", "name": "Speakers"}]) is None


def test_your_voice_for_the_others_in_a_listening(live, speaking, monkeypatch):
    from subtitles import voices
    body = {"me": "fr", "other": "en", "mic": "", "output": "out-1", "say": True}
    monkeypatch.setattr(voices, "chain", lambda cfg, choice="auto": [])
    code, d = live.call("POST", "/api/live", body)
    assert code == 400 and "Voix" in d["error"]                             # no voice engine
    engine = {"id": "omni", "name": "OmniVoice", "type": "omnivoice", "command": ["python"], "wsl": False}
    monkeypatch.setattr(voices, "chain", lambda cfg, choice="auto": [engine])
    assert live.call("POST", "/api/live", {**body, "mic": None})[0] == 400     # your microphone not listened to
    code, d = live.call("POST", "/api/live", {**body, "say_to": "out-1"})
    assert code == 400 and "Speakers" in d["error"]                          # into the output listened to: a loop
    state = live.call("GET", "/api/live")
    assert state[1].get("cable") == "cable", state
    Transcriber.texts = ["Bonjour, je vous entends très bien."]
    Capture.sentences = 1
    code, d = live.call("POST", "/api/live", {"me": "fr", "other": "en", "mic": "", "say": True})
    assert code == 200 and d["speaker"]["device"] == "CABLE Input"           # the cable by default
    for _ in range(100):
        got = live.call("GET", "/api/live")[1]["listening"]
        if got["lines"] and got["lines"][0].get("voice") == "said":
            break
        time.sleep(0.05)
    assert got["lines"][0]["voice"] == "said" and speaking.played == [("cable", "say-1.wav")]
    assert FakeVoice.asked[0][:3] == ("EN:Bonjour, je vous entends très bien.", "en", "me")
    live.call("POST", f"/api/live/{d['id']}/stop")


# --- the cable made the computer's microphone while your voice is said (live_mic) ---
class FakeMics:
    """The three default microphones of Windows (console, multimedia, communications)."""

    def __init__(self, *ids, fail_at=None):
        self.now = dict(enumerate(ids))
        self.fail_at = fail_at
        self.sets = []

    def defaults(self):
        return dict(self.now)

    def set(self, device, roles):
        for role in roles:
            if self.fail_at == (device, role):
                raise OSError("SetDefaultEndpoint failed")
            self.now[role] = device
            self.sets.append((device, role))


def test_the_cable_made_the_microphone_of_the_computer_then_yours_given_back(tmp_path, monkeypatch):
    from subtitles import live_mic
    monkeypatch.setattr(config, "state_dir", lambda: tmp_path)
    mics = FakeMics("headset", "headset", "array")             # the communications one may differ: each given back to its own
    m = live_mic.DefaultMic("cable-out", "CABLE Output", system=mics)
    assert m.switch() and m.switched and mics.now == {0: "cable-out", 1: "cable-out", 2: "cable-out"}
    assert json.loads((tmp_path / live_mic.STATE).read_text())["before"] == {"0": "headset", "1": "headset", "2": "array"}
    live_mic.given_back_from_before(mics)                     # its own listening goes on: not given back under it
    assert mics.now[0] == "cable-out"
    mics.now[1] = "usb"                                        # changed by you in Windows meanwhile: left as you set it
    m.restore()
    assert mics.now == {0: "headset", 1: "usb", 2: "array"} and not m.switched and not (tmp_path / live_mic.STATE).exists()

    already = FakeMics("cable-out", "cable-out", "cable-out")  # the cable set by you: nothing to give back at the end
    m = live_mic.DefaultMic("cable-out", system=already)
    assert m.switch() and not m.switched and not (tmp_path / live_mic.STATE).exists()
    m.restore()
    assert already.sets == []


def test_a_microphone_switched_by_a_listening_that_did_not_end_is_given_back(tmp_path, monkeypatch):
    from subtitles import live_mic
    monkeypatch.setattr(config, "state_dir", lambda: tmp_path)
    mics = FakeMics("headset", "headset", "headset")
    live_mic.DefaultMic("cable-out", system=mics).switch()     # the service stopped during the listening
    monkeypatch.setattr(live_mic, "_active", 0)                # ... a new service
    live_mic.given_back_from_before(mics)
    assert mics.now == {0: "headset", 1: "headset", 2: "headset"} and not (tmp_path / live_mic.STATE).exists()
    broken = FakeMics("headset", "headset", "headset", fail_at=("cable-out", 2))   # an error halfway: given back too
    m = live_mic.DefaultMic("cable-out", system=broken)
    assert not m.switch() and broken.now == {0: "headset", 1: "headset", 2: "headset"} and live_mic._active == 0
    assert not (tmp_path / live_mic.STATE).exists()


def test_a_listening_saying_your_voice_makes_the_cable_your_computers_microphone(live, speaking, tmp_path, monkeypatch):
    from subtitles import live_mic, voices
    from subtitles.web import live as live_web
    monkeypatch.setattr(config, "state_dir", lambda: tmp_path)
    monkeypatch.setattr(live_web, "SENTENCE_TIMEOUT_S", 0.6)
    engine = {"id": "omni", "name": "OmniVoice", "type": "omnivoice", "command": ["python"], "wsl": False}
    monkeypatch.setattr(voices, "chain", lambda cfg, choice="auto": [engine])
    devices = {**DEVICES, "microphones": DEVICES["microphones"] + [{"id": "cable-out", "name": "CABLE Output (VB-Audio)", "default": False}]}
    monkeypatch.setattr(live_audio, "devices", lambda: devices)
    mics = FakeMics("mic-1", "mic-1", "mic-1")
    monkeypatch.setattr(live_mic, "possible", lambda: True)
    monkeypatch.setattr(live_mic, "Windows", lambda: mics)
    assert live.call("GET", "/api/live")[1]["default_mic"]                 # the page says it: nothing to set in the call
    code, d = live.call("POST", "/api/live", {"me": "fr", "other": "en", "mic": "cable-out", "say": True})
    assert code == 400 and "CABLE Output" in d["error"]                     # the cable as your microphone: a loop
    code, d = live.call("POST", "/api/live", {"me": "fr", "other": "en", "mic": "", "say": True})
    assert code == 200 and d["default_mic"] == "CABLE Output (VB-Audio)" and set(mics.now.values()) == {"cable-out"}
    assert Capture.started == [] or Capture.started[-1] == ("mic", "mic-1")  # your real microphone listened to
    code, again = live.call("POST", "/api/live", {"me": "fr", "other": "en", "mic": "", "say": True})
    assert code == 200 and again["default_mic"]                             # the next listening takes the cable over
    time.sleep(1.0)                                                          # the first one closed meanwhile
    assert set(mics.now.values()) == {"cable-out"}
    live.call("POST", f"/api/live/{again['id']}/stop")
    for _ in range(100):
        if set(mics.now.values()) == {"mic-1"}:
            break
        time.sleep(0.05)
    assert mics.now == {0: "mic-1", 1: "mic-1", 2: "mic-1"}                # yours given back once the last sentence is said
    code, d = live.call("POST", "/api/live", {"me": "fr", "other": "en", "mic": "", "say": True, "say_to": "out-1"})
    assert code == 200 and not d["default_mic"]                             # your voice elsewhere: nothing switched
    live.call("POST", f"/api/live/{d['id']}/stop")
    cfg = config.load()
    cfg["live"]["default_mic"] = False                                       # the settings say not to
    config.save(cfg)
    assert not live.call("GET", "/api/live")[1]["default_mic"]
    code, d = live.call("POST", "/api/live", {"me": "fr", "other": "en", "mic": "", "say": True})
    assert code == 200 and not d["default_mic"] and set(mics.now.values()) == {"mic-1"}


# --- their translation said in your headset (web/live_voice.py, live_audio.VoiceRemover, live_duck) ---
class FakeDucker:
    """The video call lowered and given back (live_duck.Ducker), counted."""
    made: list = []

    def __init__(self, device):
        self.device, self.calls = device, []
        FakeDucker.made.append(self)

    def duck(self):
        self.calls.append("duck")

    def restore(self):
        self.calls.append("restore")

    def close(self):
        self.calls.append("close")


class FakeRemover:
    """Their voice taken out of the listening of the headset (live_audio.VoiceRemover): what was played, counted."""
    def __init__(self):
        self.voices = []

    def played(self, data, rate, at=None):
        self.voices.append((len(data), rate))


@pytest.fixture
def headset(live, speaking, monkeypatch):
    from subtitles import live_duck, voices
    engine = {"id": "omni", "name": "OmniVoice", "type": "omnivoice", "command": ["python"], "wsl": False}
    monkeypatch.setattr(voices, "chain", lambda cfg, choice="auto": [engine])
    monkeypatch.setattr(live_audio, "can_cancel", lambda: True)
    monkeypatch.setattr(live_audio, "VoiceRemover", FakeRemover)
    monkeypatch.setattr(live_duck, "possible", lambda: True)
    monkeypatch.setattr(live_duck, "Ducker", FakeDucker)
    FakeDucker.made = []
    return live


def until_line(live, test, what):
    for _ in range(150):
        got = live.call("GET", "/api/live")[1]["listening"]
        if got and test(got):
            return got
        time.sleep(0.04)
    raise AssertionError(what)


def test_their_translation_said_in_your_headset_and_taken_out_of_its_listening(headset, speaking):
    Transcriber.texts = ["Good morning, everyone."]
    Capture.sentences = 1
    code, d = headset.call("POST", "/api/live", {"me": "fr", "other": "en", "output": "out-1", "say_others": True})
    assert code == 200 and d["others_voice"]["on"] and d["others_voice"]["toggle"] and not d["others_voice"]["clone"]
    got = until_line(headset, lambda g: g["lines"] and g["lines"][0].get("voice") == "said", "their sentence said")
    assert speaking.played == [("out-1", "say-1.wav")]                       # into the headset listened to as theirs
    assert FakeVoice.asked[0][:4] == ("EN:Good morning, everyone.", "fr", "neutral", None)     # the neutral voice, in yours
    capture = next(c for c in Capture.instances if c.kind == "output")
    assert capture.remover is not None and capture.remover.voices == [(RATE // 10, RATE)]       # what played, taken out
    assert FakeDucker.made[0].device == "out-1" and FakeDucker.made[0].calls[:2] == ["duck", "restore"]
    code, d = headset.call("POST", f"/api/live/{got['id']}/others-voice", {"on": False})
    assert code == 200 and not d["others_voice"]["on"]
    Transcriber.texts = ["Next point."]
    capture.on_sentence(tone(1), time.time())
    got = until_line(headset, lambda g: len(g["lines"]) == 2 and g["lines"][1]["done"], "their second sentence")
    assert "voice" not in got["lines"][1] and len(speaking.played) == 1       # switched off: not said
    headset.call("POST", f"/api/live/{got['id']}/stop")


def test_their_voice_switched_on_during_the_listening_cloned_from_what_they_said(headset, speaking):
    cfg = config.load()
    cfg["live"] = {**cfg.get("live", {}), "others_voice": "cloned"}
    config.save(cfg)
    Transcriber.texts = ["Thank you for joining us today."]
    Capture.sentences = 1
    code, d = headset.call("POST", "/api/live", {"me": "fr", "other": "en", "output": "out-1"})
    assert code == 200 and d["others_voice"] == {"on": False, "toggle": True, "clone": True, "device": "Speakers", "state": "off"}
    got = until_line(headset, lambda g: g["lines"] and g["lines"][0]["done"], "their first sentence")
    assert "voice" not in got["lines"][0] and not speaking.played
    code, d = headset.call("POST", f"/api/live/{got['id']}/others-voice", {"on": True})
    assert code == 200 and d["others_voice"]["on"] and d["others_voice"]["state"] == "ready"
    capture = next(c for c in Capture.instances if c.kind == "output")
    assert capture.remover is not None                                       # its sound cleaned from now on
    Transcriber.texts = ["Shall we start?"]
    capture.on_sentence(tone(1), time.time())
    until_line(headset, lambda g: len(g["lines"]) == 2 and g["lines"][1].get("voice") == "said", "said once switched on")
    assert FakeVoice.asked[-1][2:] == ("other", "ref-1.wav", "Thank you for joining us today.")   # their voice, from before
    headset.call("POST", f"/api/live/{got['id']}/stop")


def test_their_voice_refused(headset, monkeypatch):
    code, d = headset.call("POST", "/api/live", {"me": "fr", "other": "en", "mic": "", "say_others": True})
    assert code == 400 and "son des autres" in d["error"]                     # their sound not listened to
    assert headset.call("POST", "/api/live/abc123/others-voice", {"on": "yes"})[0] == 400       # not a switch
    assert headset.call("POST", "/api/live/abc123/others-voice", {"on": True})[0] == 404        # no such listening


def test_their_voice_is_said_faster_when_behind_and_the_engine_warmed_up_first(headset, speaking):
    from subtitles.web import live_voice
    assert live_voice.speed_for(2.0) is None and live_voice.speed_for(3.0) is None            # in time: as it comes
    assert live_voice.speed_for(7.5) == 1.27 and live_voice.speed_for(30) == live_voice.MAX_SPEED
    Transcriber.texts = ["Good morning, everyone."]
    code, d = headset.call("POST", "/api/live", {"me": "fr", "other": "en", "output": "out-1", "say_others": True})
    deadline = time.time() + 5
    while not FakeVoice.warmed and time.time() < deadline:       # nothing said yet: warmed up at once
        time.sleep(0.02)
    assert FakeVoice.warmed == [("Bonjour à tous.", "fr", "neutral")]           # once, in your language, not played
    while not any(c.kind == "output" for c in Capture.instances) and time.time() < deadline:
        time.sleep(0.02)
    next(c for c in Capture.instances if c.kind == "output").on_sentence(tone(1), time.time())
    got = until_line(headset, lambda g: g["lines"] and g["lines"][0].get("voice") == "said", "their sentence said")
    assert FakeVoice.speeds == [None] and speaking.played == [("out-1", "say-1.wav")]
    headset.call("POST", f"/api/live/{got['id']}/stop")


def test_on_windows_the_default_output_is_listened_to_without_our_voice(headset, speaking, monkeypatch):
    from subtitles import process_loopback
    monkeypatch.setattr(process_loopback, "possible", lambda: True)
    Transcriber.texts = ["Good morning, everyone."]
    Capture.sentences = 1
    code, d = headset.call("POST", "/api/live", {"me": "fr", "other": "en", "output": "", "say_others": True})
    assert code == 200
    got = until_line(headset, lambda g: g["lines"] and g["lines"][0].get("voice") == "said", "their sentence said")
    capture = next(c for c in Capture.instances if c.kind == "output")
    assert capture.without_us and capture.remover is None         # nothing to take out: our voice is never in it
    headset.call("POST", f"/api/live/{got['id']}/stop")
    before = len(Capture.instances)
    code, d = headset.call("POST", "/api/live", {"me": "fr", "other": "en", "output": "cable", "say_others": True})
    deadline = time.time() + 5
    while len(Capture.instances) == before and time.time() < deadline:       # listened to once ready
        time.sleep(0.02)
    capture = next(c for c in reversed(Capture.instances) if c.kind == "output")
    assert code == 200 and not capture.without_us                  # another output: its loopback, our voice taken out
    headset.call("POST", f"/api/live/{d['id']}/stop")


def test_listened_to_without_us_the_canceller_gets_what_the_headset_plays_from_its_own_loopback():
    got = []
    canceller = SimpleNamespace(others=lambda block, now: got.append(block))
    capture = live_audio.Capture("output", "", lambda s, t: None, lambda e: None, canceller=canceller, without_us=True)
    block = tone(0.02)
    assert capture.hear(block, 1.0) is block and not got     # our voice is not in it: the loopback thread gives it all


def test_your_sentence_is_given_on_cleaned_while_our_voice_for_you_played():
    got = []
    capture = live_audio.Capture("mic", "mic-1", lambda s, t: got.append(s), lambda e: None,
                                 canceller=SimpleNamespace(late_blocks=0))
    came, cleaned = tone(0.02), np.zeros(BLOCK, dtype=np.float32)
    capture.as_came.append(came)
    capture.came = BLOCK
    for voice_played, want in ((False, came), (True, cleaned)):
        capture.clean_when = lambda a, b, v=voice_played: v
        capture.cutter.cuts = [(0, BLOCK, True)]
        capture._said([cleaned])
        assert np.array_equal(got[-1], want)


def test_process_loopback_is_only_for_windows_from_2004(monkeypatch):
    from subtitles import process_loopback
    monkeypatch.setattr(process_loopback.sys, "platform", "linux")
    assert not process_loopback.possible()


def test_our_voice_come_back_on_their_side_is_not_taken_for_their_words(tmp_path, speaking):
    from subtitles.web import live_voice
    from subtitles.web.live import Listening
    listening = Listening("fr", "en", {"id": "local", "name": "Local"}, False, tmp_path)
    now = time.time()
    theirs = {"who": "other", "said": "We keep three copies, one of them off site.", "at": now - 4, "done": True,
              "translated": "Nous gardons trois copies, dont une hors site.", "voice": "said"}
    assert listening.add(theirs)
    back = {"who": "other", "said": "Nous gardons trois copies dont une hors site", "at": now, "done": False, "translated": ""}
    assert not listening.add(back) and listening.voice_back == 1             # a headset whose effects changed our voice
    assert listening.add({"who": "other", "said": "Any questions before we move on?", "at": now + 1, "done": False,
                          "translated": ""})
    speaker = live_voice.Speaker(FakeVoice([], tmp_path), {"id": "out-1", "name": "Headset"}, lambda: None)
    speaker.played.append((100.0, 104.0))
    assert speaker.sounded(103.0, 106.0) and speaker.sounded(104.5, 105.0) and not speaker.sounded(106.0, 108.0)
    speaker.to_make.put(None)


def test_your_microphone_hearing_their_translated_voice_is_not_you(tmp_path):
    from subtitles.web.live import Listening
    listening = Listening("fr", "en", {"id": "local", "name": "Local"}, False, tmp_path)
    now = time.time()
    theirs = {"who": "other", "said": "We keep three copies, one of them off site.", "at": now - 4, "done": True,
              "translated": "Nous gardons trois copies, dont une hors site.", "voice": "said"}
    assert listening.add(theirs)
    yours = {"who": "me", "said": "Nous gardons trois copies dont une hors site", "at": now, "done": False, "translated": ""}
    assert not listening.add(yours)                                          # their voice, heard by your microphone
    assert listening.add({"who": "me", "said": "Très bien, merci pour ces précisions.", "at": now + 1, "done": False,
                          "translated": ""})


def headset_heard(theirs, voices, delay_s=0.14, gain=0.8):
    """What the listening of the headset gives: their sound, and each voice (samples, played at sample k) `delay_s`
    later at `gain`, as the mixer of Windows plays it."""
    heard = theirs.copy()
    for k, v in voices:
        at = k + round(delay_s * RATE)
        n = min(v.size, heard.size - at)
        heard[at:at + n] += gain * v[:n]
    return heard


def listened(remover, heard, voices, t0=100.0):
    """`heard` given to the remover block by block (each when it ends), each voice told as its play begins."""
    told, out = sorted(voices, key=lambda x: x[0]), []
    for i in range(0, heard.size - BLOCK + 1, BLOCK):
        while told and told[0][0] <= i:
            k, v = told.pop(0)
            remover.played(v, RATE, at=t0 + k / RATE)
        out.append(remover.clean(heard[i:i + BLOCK], t0 + (i + BLOCK) / RATE))
    return np.concatenate(out)


def db(x):
    return 10 * np.log10(np.mean(np.asarray(x, dtype=np.float64) ** 2) + 1e-20)


def test_the_voice_played_into_the_headset_is_taken_out_and_their_sound_left_as_it_came():
    theirs = babble(8, level=0.05, seed=7)
    theirs[6 * RATE:] = 0                                 # they stop: our voice alone at the end
    first, second = babble(3, seed=5), babble(2.5, seed=9)
    voices = [(2 * RATE, first), (5 * RATE + BLOCK, second)]        # the second at once after the first
    heard = headset_heard(theirs, voices)
    remover = live_audio.VoiceRemover()
    out = listened(remover, heard, voices)
    late = remover.late
    assert remover.late_s == pytest.approx(0.3) and not out[:late].any()       # given on 0.3 s later
    got = out[late:]
    want = theirs[:got.size]
    assert db(want - got) - db(want) < -30                                    # their sound as it came
    alone = slice(6 * RATE + RATE // 2, 7 * RATE + RATE // 2)                 # our voice alone
    assert db(heard[alone]) - db(got[alone]) > 30
    assert remover.stats() == {"voices": 2, "voices_found": 2}


def test_a_voice_that_does_not_come_back_is_not_taken_out_of_their_sound():
    theirs = babble(5, level=0.05, seed=7)
    remover = live_audio.VoiceRemover()
    out = listened(remover, theirs, [(RATE, babble(2, seed=5))])            # played into another output
    got = out[remover.late:]
    assert np.allclose(got, theirs[:got.size]) and remover.stats() == {"voices": 1, "voices_found": 0}
    assert len(remover.voices) == 0 and remover.raw.size < 2 * RATE        # forgotten, nothing kept for it


def test_the_voice_is_found_whatever_the_delay_of_the_card():
    theirs = babble(6, level=0.05, seed=3)
    for delay in (0.02, 0.14, 0.4):
        voices = [(RATE, babble(2, seed=11))]
        remover = live_audio.VoiceRemover()
        out = listened(remover, headset_heard(theirs, voices, delay_s=delay, gain=0.6), voices)
        got = out[remover.late:]
        assert db(theirs[:got.size] - got) - db(theirs) < -30, delay


def voiced(seconds, period=88, level=0.1, seed=4):
    """A voice with a pitch: one period of `period` samples (180 Hz) again and again, a little changed each time, in
    words (it looks like itself one period later, as a real voice does: babble does not), its first half second quiet
    (as the voices of OmniVoice start)."""
    rng = np.random.default_rng(seed)
    n = int(seconds * RATE)
    cycle = rng.standard_normal(period)
    x = np.tile(cycle, n // period + 1)[:n] + 0.3 * rng.standard_normal(n)
    words = (np.sin(2 * np.pi * 2.5 * np.arange(n) / RATE) > -0.3).astype(float)
    x *= words
    x[: RATE // 2] *= 0.01
    return (level * x / x[RATE // 2:][words[RATE // 2:] > 0].std()).astype(np.float32)


def test_a_voice_with_a_pitch_is_found_at_its_place_not_one_period_early():
    theirs = babble(7, level=0.05, seed=7)
    for shift in range(0, BLOCK, 40):                     # wherever its start falls in a block
        voices = [(RATE + shift, voiced(4))]
        remover = live_audio.VoiceRemover()
        out = listened(remover, headset_heard(theirs, voices), voices)
        got = out[remover.late:]
        assert db(theirs[:got.size] - got) - db(theirs) < -30, shift   # one period early, it was all left in
        assert remover.stats()["voices_found"] == 1


def test_a_listening_with_the_voice_taken_out_says_when_it_was_heard():
    capture = live_audio.Capture("output", "out-1", lambda s, t: None, lambda e: None)
    assert capture.late_s == 0
    capture.remover = live_audio.VoiceRemover()
    assert capture.late_s == pytest.approx(0.3) and capture.stats()["voices"] == 0


def test_a_sound_brought_to_another_rate_keeps_its_length():
    pytest.importorskip("soxr", reason='the voices of a listening: pip install ".[live]"')
    assert live_audio.resample(np.ones(24000, dtype=np.float32), 24000).shape == (RATE,)


def test_a_listening_of_the_headset_gives_its_sound_as_it_came_to_the_canceller_and_cleaned_to_the_cutter():
    got = []
    canceller = SimpleNamespace(others=lambda block, now: got.append(block.copy()))
    capture = live_audio.Capture("output", "out-1", lambda s, t: None, lambda e: None, canceller=canceller)
    block = tone(0.02)
    assert capture.hear(block, 1.0) is block                                  # nothing played yet
    capture.remover = SimpleNamespace(clean=lambda block, now: block * 0)      # their voice switched on
    assert not capture.hear(block, 1.02).any() and len(got) == 2 and np.array_equal(got[1], block)


def test_the_video_call_is_lowered_while_their_voice_speaks_then_given_back(tmp_path, monkeypatch):
    import os

    from subtitles import live_duck
    monkeypatch.setattr(config, "state_dir", lambda: tmp_path)

    class Volume:
        def __init__(self, v):
            self.v = v

        def GetMasterVolume(self):                         # noqa: N802 (Windows' names)
            return self.v

        def SetMasterVolume(self, v, context):             # noqa: N802
            self.v = v
    call, sounds, ours = Volume(0.8), Volume(1.0), Volume(1.0)
    sessions = [("call", 4242, call), ("system", 0, sounds), ("us", os.getpid(), ours)]
    d = live_duck.Ducker("out-1", sessions=lambda: sessions, hold_s=0.15)
    d.duck()
    time.sleep(0.1)
    assert call.v == pytest.approx(0.8 * live_duck.FACTOR) and sounds.v == 1.0 and ours.v == 1.0   # only the others
    assert json.loads((tmp_path / live_duck.STATE).read_text())["volumes"] == {"call": 0.8}     # kept while lowered
    d.restore()
    d.duck()                                              # the next sentence before HOLD_S: not given back between them
    time.sleep(0.3)
    assert call.v == pytest.approx(0.8 * live_duck.FACTOR)
    d.restore()
    time.sleep(0.4)
    assert call.v == pytest.approx(0.8) and not (tmp_path / live_duck.STATE).exists()
    d.close()
    call.v = 0.8 * live_duck.FACTOR                       # the service stopped while it was lowered
    (tmp_path / live_duck.STATE).write_text(json.dumps({"device": "out-1", "volumes": {"call": 0.8}}))
    later = live_duck.Ducker("out-1", sessions=lambda: sessions)
    time.sleep(0.2)
    assert call.v == pytest.approx(0.8) and not (tmp_path / live_duck.STATE).exists()   # given back at the next start
    later.close()
