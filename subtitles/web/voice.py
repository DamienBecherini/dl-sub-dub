"""The translated voice of a conversation: `voice_worker.py` in the environment of each voice engine of the Conversation
(Settings › Engines › Voice: the first, then the one when it cannot), started with the conversation and kept for it
(its model loaded once: under a second a sentence), stopped at its end.

The engines that share an environment (the same command) run in one worker, tried in their order; engines in
different environments, one worker each, all started at once. Here, one request at a time, its answer awaited, the
sound written into the conversation's own temporary folder; a sentence the first worker cannot say goes to the next.
"""
import json
import logging
import subprocess
import threading
from pathlib import Path

from .. import dubbing, voices

log = logging.getLogger("subtitles.web")

WORKER = Path(__file__).resolve().parent.parent / "voice_worker.py"
PREFIX = "» "
READY_TIMEOUT_S = 180                     # WSL started, the model loaded (about 15 s; a first download is longer)
SENTENCE_TIMEOUT_S = 90
TEST_TEXT = {"fr": "Bonjour, ceci est un essai de la voix.", "en": "Hello, this is a test of the voice."}


def possible(cfg: dict) -> bool:
    """A voice can be tried: the Conversation has a voice engine set up (Settings, Engines, Voice)."""
    return bool(voices.chain(cfg))


def _path(engine: dict, p) -> str:
    """A path as the engine's environment sees it (WSL: /mnt/<drive>/…)."""
    return dubbing.path_for({"dubbing": {"wsl": engine.get("wsl")}}, p)


def _job(e: dict) -> dict:
    return {k: e.get(k) for k in ("type", "model", "device", "neutral_voice")} | {"steps": e.get("conversation_steps") or voices.CONVERSATION_STEPS}


class Worker:
    """One program: the engines of one environment. `state`: "starting", "ready" (with `engine`), "off" (with `detail`)."""

    def __init__(self, engines: list[dict], folder: Path):
        self.engines, self.folder = engines, folder
        self.state, self.engine, self.detail = "starting", "", ""
        self.ready = threading.Event()
        self.answers: dict[int, dict] = {}
        self.waiting: dict[int, threading.Event] = {}
        self.next_id = 0
        self.process = None
        threading.Thread(target=self._start, daemon=True).start()

    def _start(self):
        first = self.engines[0]
        try:
            self.process = subprocess.Popen([*first["command"], _path(first, WORKER)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                            stderr=subprocess.STDOUT, bufsize=0)
            job = {"engines": [_job(e) for e in self.engines], "neutral_dir": _path(first, self.folder)}
            self.process.stdin.write((json.dumps(job) + "\n").encode("utf-8"))
            self.process.stdin.flush()
        except (OSError, KeyError, IndexError) as e:
            self._off(f"{type(e).__name__}: {e}")
            return
        threading.Timer(READY_TIMEOUT_S, lambda: self.ready.is_set() or self._off("timeout")).start()
        tail = []
        for raw in iter(self.process.stdout.readline, b""):
            line = raw.decode("utf-8", "replace").rstrip()
            if not line.startswith(PREFIX):
                if line.strip():
                    tail = (tail + [line])[-6:]
                continue
            try:
                d = json.loads(line[len(PREFIX):])
            except ValueError:
                continue
            if d.get("ready"):
                self.engine, self.detail = d.get("engine") or "", d.get("detail") or ""
                self.state = "ready" if self.engine else "off"
                if self.detail:
                    log.info("conversation voice: %s", self.detail)
                self.ready.set()
            elif "id" in d:
                self.answers[d["id"]] = d
                if d.get("ok"):
                    self.engine = d.get("engine") or self.engine   # OmniVoice may give way to Pocket TTS (the card taken)
                event = self.waiting.get(d["id"])
                if event:
                    event.set()
        if self.state != "off":
            self._off(" | ".join(tail)[-300:] or "stopped")

    def _off(self, detail: str):
        self.state, self.detail = "off", detail
        self.ready.set()
        for event in self.waiting.values():
            event.set()

    def say(self, ask: dict) -> dict:
        if not self.ready.wait(READY_TIMEOUT_S) or self.state != "ready":
            return {"ok": False, "error": self.detail or "no voice"}
        e = self.engines[0]
        self.next_id += 1
        ident = self.next_id
        event = self.waiting[ident] = threading.Event()
        ask = {**ask, "id": ident, "ref_audio": _path(e, ask["ref_audio"]) if ask["ref_audio"] else "", "out": _path(e, ask["out"])}
        try:
            self.process.stdin.write((json.dumps(ask, ensure_ascii=False) + "\n").encode("utf-8"))
            self.process.stdin.flush()
        except (OSError, ValueError) as x:
            self._off(f"{type(x).__name__}: {x}")
        event.wait(SENTENCE_TIMEOUT_S)
        self.waiting.pop(ident, None)
        return self.answers.pop(ident, None) or {"ok": False, "error": self.detail or "timeout"}

    def stop(self):
        self.state = "off" if self.state == "starting" else self.state
        p = self.process
        if p is None:
            return
        try:
            p.stdin.close()
        except OSError:
            pass
        try:
            p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            p.kill()


class Voice:
    """The voice of one conversation: `chain`, its engines in order (voices.chain). `state`: "starting", "ready" (with
    `engine`: the type of the one that speaks, omnivoice or pocket), "off" (with `detail`: why)."""

    def __init__(self, chain: list[dict], folder: Path):
        self.lock = threading.Lock()              # one sentence at a time: the workers answer in order
        groups: list[list[dict]] = []
        for e in chain:                           # neighbours in one environment: one worker
            if groups and groups[-1][0]["command"] == e["command"] and groups[-1][0]["wsl"] == e["wsl"]:
                groups[-1].append(e)
            else:
                groups.append([e])
        self.workers = [Worker(g, folder) for g in groups]
        self.spoke = ""                           # the engine of the last sentence said

    @property
    def state(self) -> str:
        states = [w.state for w in self.workers]
        return "ready" if "ready" in states else "starting" if "starting" in states else "off"

    @property
    def engine(self) -> str:
        return self.spoke or next((w.engine for w in self.workers if w.state == "ready"), "")

    @property
    def detail(self) -> str:
        return " | ".join(w.detail for w in self.workers if w.detail)

    def to_dict(self) -> dict:
        return {"state": self.state, "engine": self.engine if self.state == "ready" else "", "detail": self.detail}

    def say(self, text: str, language: str, voice: str, ref_audio: Path | None, ref_text: str, out: Path,
            speed: float | None = None) -> dict:
        """The sentence said into `out` (a WAV) → {ok, engine, seconds} or {ok: False, error}: the first worker that
        can, in order. `speed` above 1: said faster (OmniVoice; Pocket TTS says it as it says it)."""
        ask = {"text": text, "language": language, "voice": voice, "ref_audio": ref_audio, "ref_text": ref_text, "out": out}
        if speed and speed != 1:
            ask["speed"] = round(float(speed), 2)
        errors = []
        with self.lock:
            for w in self.workers:
                answer = w.say(ask)
                if answer.get("ok"):
                    self.spoke = answer.get("engine") or w.engine
                    return answer
                errors.append(str(answer.get("error") or ""))
        return {"ok": False, "error": " | ".join(x for x in errors if x) or "no voice"}

    @property
    def busy(self) -> bool:
        return self.lock.locked()

    def stop(self):
        """The workers end (their input closed), the graphics card freed."""
        for w in self.workers:
            w.stop()


def test(engine: dict, folder: Path, language: str = "fr") -> dict:
    """Settings › Engines › Voice › Test: the engine alone says a sentence with its neutral voice → {ok, detail}."""
    import time
    t0 = time.time()
    v = Voice([engine], folder)
    try:
        w = v.workers[0]
        w.ready.wait(READY_TIMEOUT_S)
        loaded = time.time() - t0
        if w.state != "ready":
            return {"ok": False, "detail": w.detail or "no voice"}
        folder.mkdir(parents=True, exist_ok=True)
        answer = v.say(TEST_TEXT.get(language, TEST_TEXT["en"]), language if language in TEST_TEXT else "en", "neutral",
                       None, "", folder / "sentence.wav")
        if not answer.get("ok"):
            return {"ok": False, "detail": answer.get("error") or "no voice"}
        return {"ok": True, "loaded_s": round(loaded, 1), "sentence_s": answer.get("seconds"), "engine": answer.get("engine")}
    finally:
        v.stop()
