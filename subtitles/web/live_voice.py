"""The translated voices of a video call (the Video calls and listening tab), each sentence said once translated:

- yours, for the others: each of your sentences said with your voice (cloned) into an output of the computer, the
  virtual cable VB-CABLE that the meeting app takes as its microphone (docs/video-calls.md): the others hear your
  words in their language, and only them;
- theirs, for you: each of their sentences said in your language into your headset (the output listened to as
  theirs), with a neutral voice, or theirs cloned when they agreed. The voice played is taken out of the listening of
  the headset (live_audio.VoiceRemover: it would come back as their words), and the video call is lowered while it
  speaks (live_duck.Ducker, Windows).

The voice engines are those of the Conversation (Settings › Engines › Voice: OmniVoice on the graphics card, Pocket TTS
on the processor when it cannot; voice.Voice, its model loaded once), one for both directions: a sentence is said
after the other. A voice is cloned from the longest sentence of its speaker so far, 10 s at most, as the Conversation
does. For each direction one thread makes the sound of each sentence, another plays them in their order: the next one
is made while one plays.
"""
import logging
from collections import deque
import queue
import shutil
import tempfile
import threading
import time
from pathlib import Path

from .. import hub_access, i18n, live_audio, voice

log = logging.getLogger("subtitles.web")

REF_MAX_S = 10                    # the longest recording a voice is cloned from


def cable(outputs: list[dict]) -> dict | None:
    """The input of the virtual cable among the outputs of the computer (what is played into it comes out of its
    microphone, « CABLE Output »)."""
    return next((d for d in outputs if d["name"].startswith("CABLE Input")), None)


def engine(chain: list[dict]) -> tuple[voice.Voice, Path]:
    """The voice engines of a listening (one for both directions), and the folder they work in."""
    folder = Path(tempfile.mkdtemp(prefix="dsd-live-voice-"))
    return voice.Voice(chain, folder), folder


class Reference:
    """The sentence a speaker's voice is cloned from: their longest so far, up to REF_MAX_S (a short « yes » clones
    badly; past it, a shorter one is better). Kept by the listening from its start, so that a voice switched on later
    has one at once."""

    def __init__(self):
        self.lock = threading.Lock()
        self.best: tuple | None = None             # (samples, what was said, seconds)
        self.version = 0

    def remember(self, samples, said: str):
        seconds = len(samples) / live_audio.RATE
        with self.lock:
            have = self.best
            if have is None or (have[2] < seconds <= REF_MAX_S) or (have[2] > REF_MAX_S and seconds <= REF_MAX_S):
                self.best = (samples.copy() if hasattr(samples, "copy") else samples, said, seconds)
                self.version += 1

    def get(self) -> tuple[tuple | None, int]:
        with self.lock:
            return self.best, self.version


class Recorded(Reference):
    """A recording made beforehand (`path`, saying `said`): the voice is always cloned from it, whatever is said since."""

    def __init__(self, path: Path, said: str = ""):
        super().__init__()
        self.path, self.said = path, said

    def remember(self, samples, said: str):
        pass


# Behind: a sentence whose voice would start more than CALM_S after its end is said faster, SPEED_PER_S more for each
# second more, up to MAX_SPEED. They spoke without a pause and the French is longer than their English: each voice
# waited for the one before, 7.5 to 11 s behind, and never caught up (28/11/2026).
CALM_S = 3.0
SPEED_PER_S = 0.06
MAX_SPEED = 1.35
MAKE_S = 0.8                      # what a sentence takes to make, about (OmniVoice on the graphics card)
WARM_TEXT = {"fr": "Bonjour à tous.", "en": "Hello everyone.", "es": "Hola a todos.", "de": "Hallo zusammen.",
             "it": "Ciao a tutti.", "pt": "Olá a todos."}


def speed_for(behind_s: float) -> float | None:
    """How much faster a sentence is said when its voice would start `behind_s` after its end (None: as it comes)."""
    if behind_s <= CALM_S:
        return None
    return round(min(MAX_SPEED, 1 + SPEED_PER_S * (behind_s - CALM_S)), 2)


def seconds_of(path: Path) -> float:
    import wave
    with wave.open(str(path)) as w:
        return w.getnframes() / float(w.getframerate() or 1)


class Speaker:
    """The sentences of `who` ("me": yours, "other": theirs) said into `device` ({id, name}) by `engine` (voice.Voice,
    shared): cloned from their own voice (`clone`), or the neutral voice. Each line said gets `voice`: "making",
    "playing", "said" or "failed" (with `voice_error`); `tell` is called at each change. `remover` is given what plays
    (the headset listened to: taken out of it), `ducker` lowers the video call while it plays."""

    def __init__(self, engine: voice.Voice, device: dict, tell, record: live_audio.TrialRecord | None = None,
                 who: str = "me", clone: bool = True, remover: live_audio.VoiceRemover | None = None, ducker=None,
                 reference: Reference | None = None, language: str = ""):
        self.device, self.tell, self.record = device, tell, record
        self.language = language                          # what it says: the engine warmed up in it
        self.free_at = 0.0                                # when what is made so far will have been said (about)
        self.played: deque = deque(maxlen=100)            # (start, end) of the sentences said, time.time()
        self.playing_since: float | None = None
        self.who, self.clone, self.remover, self.ducker = who, clone, remover, ducker
        self.name = who                                   # the voice asked of the engine when it is cloned
        self.work = Path(tempfile.mkdtemp(prefix=f"dsd-live-{who}-"))
        self.voice = engine                               # its model loads while the first sentences are said
        self.reference = reference or Reference()
        self.ref: tuple[Path, str, float] | None = None   # the reference written for the engine
        self.ref_version = 0
        self.to_make: queue.Queue = queue.Queue()
        self.to_play: queue.Queue = queue.Queue()
        self.done = threading.Event()
        threading.Thread(target=self._make, daemon=True, name=f"live-voice-{who}-make").start()
        threading.Thread(target=self._play, daemon=True, name=f"live-voice-{who}-play").start()
        threading.Thread(target=self._told_when_ready, daemon=True, name=f"live-voice-{who}-ready").start()

    def _told_when_ready(self):
        """The page told once the voice is ready (or off), which nothing else would tell it; then the engine warmed
        up by a sentence not played, once a language (its first sentence draws the neutral voice and wakes the
        graphics card: 9.7 s where the next took 0.6, 28/11/2026)."""
        for w in self.voice.workers:
            w.ready.wait(voice.READY_TIMEOUT_S)
        self.tell()
        self._warm()

    def use(self, clone: bool):
        """The voice changed while it runs, from the next sentence made on: the speaker's own, or the neutral one."""
        if clone != self.clone:
            self.clone = clone
            threading.Thread(target=self._warm, daemon=True, name=f"live-voice-{self.who}-warm").start()

    def _warm(self):
        # a recorded voice is there already: its print is made now, not at the first sentence
        name, ref = (self.name, self._reference()) if self.clone and isinstance(self.reference, Recorded) else ("neutral", (None, ""))
        warmed = self.voice.__dict__.setdefault("warmed", set())
        if self.voice.state != "ready" or not self.language or (self.language, name) in warmed:
            return
        if not self.to_make.empty() or self.voice.busy:   # a real sentence waits: it warms it up (the sentence not
            return                                        # played made it 6 s later, 28/11/2026)
        warmed.add((self.language, name))
        began = time.time()
        answer = self.voice.say(WARM_TEXT.get(self.language, "OK."), self.language, name, *ref, self.work / "warm.wav")
        log.info("live: the voice warmed up in %s (%.1f s): %s", self.language, time.time() - began,
                 "ok" if answer.get("ok") else answer.get("error"))

    def to_dict(self) -> dict:
        return {"device": self.device["name"], **self.voice.to_dict()}

    def sounded(self, start: float, end: float, near_s: float = 1.0) -> bool:
        """Whether it said something between `start` and `end` (time.time()), give or take `near_s`."""
        since = self.playing_since
        return ((since is not None and since <= end + near_s)
                or any(a <= end + near_s and b >= start - near_s for a, b in list(self.played)))

    def remember(self, samples, said: str):
        """A sentence of the speaker, as it came (Reference)."""
        self.reference.remember(samples, said)

    def _reference(self) -> tuple[Path, str] | None:
        """The recording the voice is cloned from, written for the engine when it changed."""
        if isinstance(self.reference, Recorded):
            return self.reference.path, self.reference.said
        best, version = self.reference.get()
        if best is None:
            return None
        if version != self.ref_version:
            path = self.work / f"ref-{version}.wav"
            live_audio.to_wav(best[0], path)
            self.ref, self.ref_version = (path, best[1], best[2]), version
        return self.ref[0], self.ref[1]

    def say(self, line: dict):
        """A line translated: said after those before it."""
        line["voice"] = "making"
        self.to_make.put(line)
        self.tell()

    def again(self, line: dict) -> bool:
        """A sentence already said, said once more. → False when its sound is not there."""
        out = self.work / f"say-{line['n']}.wav"
        if not out.is_file() or line.get("voice") not in ("said", "failed"):
            return False
        line.pop("voice_error", None)
        self.to_play.put((line, out))
        return True

    def quiet(self):
        """Switched off: the sentences waiting, to be made or made, are not said (the one being made or said ends)."""
        for waiting in (self.to_make, self.to_play):
            while True:
                try:
                    item = waiting.get_nowait()
                except queue.Empty:
                    break
                if item is None:                          # stopping meanwhile: kept for its thread
                    waiting.put(None)
                    break
                (item if waiting is self.to_make else item[0]).pop("voice", None)
        self.tell()

    def _failed(self, line: dict, error: str):
        line["voice"] = "failed"
        line["voice_error"] = i18n.t("live.err.clone_locked") if hub_access.refused(error) else error[:300]     # what to do, not its message
        log.warning("live: the sentence #%s (%s) not said: %s", line.get("n"), self.who, error)
        self.tell()

    def _make(self):
        while (line := self.to_make.get()) is not None:
            clone = self.clone                           # `use` may change it meanwhile
            ref, ref_text = (self._reference() or (None, "")) if clone else (None, "")
            if clone and ref is None:
                self._failed(line, "no recording of the voice yet")
                continue
            out = self.work / f"say-{line['n']}.wav"
            began = time.time()
            behind = max(began + MAKE_S, self.free_at) - float(line.get("t_end") or began)
            speed = speed_for(behind)
            answer = self.voice.say(line["translated"], line["target"], self.name if clone else "neutral", ref, ref_text, out, speed=speed)
            if not answer.get("ok"):
                self._failed(line, str(answer.get("error") or "no voice"))
                continue
            line["voice_made_s"] = round(time.time() - began, 2)
            line["voice_speed"] = speed or 1.0
            try:
                self.free_at = max(time.time(), self.free_at) + seconds_of(out)
            except Exception:                            # noqa: BLE001 (a WAV it cannot read: no estimate)
                self.free_at = time.time()
            self.to_play.put((line, out))
        self.to_play.put(None)

    def _play(self):
        while (item := self.to_play.get()) is not None:
            line, out = item
            line["voice"] = "playing"
            self.tell()
            began = time.time()
            if self.ducker:
                self.ducker.duck()
            self.playing_since = time.time()
            try:
                live_audio.play(self.device["id"], out, started=self.remover.played if self.remover else None)
            except Exception as e:                       # noqa: BLE001 (the cable removed, a device that refuses)
                self._failed(line, str(e))
                continue
            finally:
                self.played.append((self.playing_since, time.time()))
                self.playing_since = None
                if self.ducker and self.to_play.empty():   # given back after the last one (a little later: Ducker)
                    self.ducker.restore()
            line["voice"] = "said"
            if self.record:
                kept = f"said-{line['n']}.wav" if self.who == "me" else f"said-{self.who}-{line['n']}.wav"
                shutil.copyfile(out, self.record.folder / kept)
                self.record.event("said", who=self.who, t_end=line.get("t_end"), n=line["n"], made_s=line.get("voice_made_s"),
                                  played_s=round(time.time() - began, 2), engine=self.voice.engine,
                                  speed=line.get("voice_speed", 1.0))
            self.tell()
        self.done.set()

    def stop(self, wait_s: float = 60):
        """After the last sentences: the video call given back its volume, the folder removed. The engine is stopped by
        whoever made it (shared)."""
        self.to_make.put(None)
        self.done.wait(wait_s)
        if self.ducker:
            self.ducker.close()
        shutil.rmtree(self.work, ignore_errors=True)
