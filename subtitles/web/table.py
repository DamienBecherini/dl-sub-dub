"""The Around the table tab: people around you speak another language, the microphone of the computer listens without a
break, and each sentence becomes a bubble, in the order they come: what was said, then its translation as it is
written, in the colour of who said it. Nobody introduces themselves: the people are found from their voices, newcomers
too (table_people.py); the user gives them their names by pointing at a bubble. A button held, the user speaks: what
they say is translated and said aloud, the listening deaf meanwhile (it would take that voice for someone).

What works for it, all made ready at the start and stopped at the end: who speaks when (table_speakers.py, where the
sentences are cut: table_cut.py), the transcription server of the settings, the translator (table_translation.py; a
local one may be started with the listening), a voice (live_voice.Speaker). Without who speaks, the sentences are cut at
the silences; without the print of a voice, they have no colour: the page says it, the listening goes on.

Kept only if asked: the text (.txt), and the prints of the voices named, KEEP_DAYS at most (table_people.KnownVoices).
The sound, never. One table at a time; the service does not stop, nor the computer sleep, while it listens.
"""
import logging
import os
import queue
import re
import secrets
import shutil
import tempfile
import threading
import time
from collections import deque
from datetime import datetime
from pathlib import Path

from .. import config, estimation, i18n, live_audio, local_transcription, table_cut, table_people, table_translation, transcription, voices
from . import live_voice, table_speakers
from .conversation import engines as conversation_engines
from .conversation import plain_language
from .live import heard_language
from .runs import Changes

log = logging.getLogger("subtitles.web")

RATE, FRAME = live_audio.RATE, table_cut.FRAME
SOUND_S = 120                     # the sound kept in memory, for the sentences not transcribed yet
BEFORE_S = 0.25                   # kept before the button was pressed: one speaks as one presses
AFTER_S = 0.2                     # ... and after it was released
CONTEXT_S = 10                    # the sound before a sentence, transcribed with it: a word alone is not understood (_hear)
MIN_TALK_S = 0.4                  # a button pressed for less: a mistake
MAX_TALK_S = 60
DEAF_AFTER_S = 0.4                # the listening stays deaf that long after the voice (the room rings)
TRANSCRIPTION_TIMEOUT_S = 60
LAST_S = 25                       # the last sentences are waited for that long at the end


class TableError(Exception):
    """A refusal said to the page, with its HTTP status."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


class Microphone(threading.Thread):
    """The microphone read until `stop()`: `on_block(block, now)` every 20 ms. The computer does not sleep meanwhile,
    nor its screen go dark: nobody touches it at a table."""

    def __init__(self, device: str, on_block, on_error):
        super().__init__(daemon=True, name="table-mic")
        self.device, self.on_block, self.on_error = device, on_block, on_error
        self.stopping = threading.Event()

    @staticmethod
    def _awake(on: bool):
        if os.name == "nt":
            import ctypes
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | (0x1 | 0x2 if on else 0))   # CONTINUOUS | SYSTEM | DISPLAY

    def run(self):
        try:
            live_audio._com()
            import soundcard as sc
            source = sc.get_microphone(self.device) if self.device else sc.default_microphone()
            live_audio._first_in_line()
            self._awake(True)
            with source.recorder(samplerate=RATE, channels=1, blocksize=live_audio.BUFFER) as rec:
                while not self.stopping.is_set():
                    data = rec.record(numframes=live_audio.BLOCK)
                    self.on_block(data[:, 0] if data.ndim == 2 else data, time.time())
        except Exception as e:                           # noqa: BLE001 (unplugged, refused, unknown)
            log.warning("table: the microphone stopped: %s", e)
            self.on_error(str(e))
        finally:
            self._awake(False)

    def stop(self):
        self.stopping.set()


class Table:
    def __init__(self, me: str, other: str, name: str, translator: dict, keep: bool, output_dir: Path,
                 known: table_people.KnownVoices | None = None):
        import numpy as np
        self.np = np
        self.id = secrets.token_hex(6)
        self.me, self.other, self.name = me, other, name
        self.translator = translator
        self.started = time.time()
        self.ended: float | None = None
        self.closed = threading.Event()              # everything stopped, what is kept written
        self.parts = threading.Lock()                # what is started for it, and its end: nothing is started after it
        self.ready = {"transcription": False, "translation": False, "speakers": False, "voice": False}
        self.error = ""                              # stops the work; `notes`: what is missing, the work goes on
        self.notes: dict[str, str] = {}
        self.off: set[str] = set()                   # what will not be ready: not waited for
        self.mic_name = ""
        self.changes = Changes()
        self.lock = threading.RLock()                # the lines and the people
        self.lines: list[dict] = []
        self.numbered = self.rev = 0
        self.known = known                           # the voices kept, and kept again at the end; None: not asked
        loaded = known.load() if known else []
        self.kept_names = [v["name"] for v in loaded]          # what this table put, or found, in that file
        self.people = table_people.People(loaded)
        self.print: table_people.Voiceprint | None = None
        # the sound
        self.sound_lock = threading.Lock()
        self.sound = np.zeros(SOUND_S * RATE, np.float32)      # the last of it, in a ring, silent where the listening is deaf
        self.came = 0                                # samples received
        self.before: deque = deque(maxlen=round(BEFORE_S * RATE / live_audio.BLOCK))      # as it came, before the button
        self.talk: dict | None = None                # {blocks, until}: the button held
        self.paused = False
        self.zeros = 0                               # blocks exactly at zero in a row
        self.speaking = False
        self.mic: Microphone | None = None
        self.speakers: table_speakers.Speakers | None = None
        self.turns = table_cut.TurnCutter(self._quietest)
        self.silences: table_cut.SilenceCutter | None = None  # takes over without the speakers; from this frame on:
        self.silences_from = 0
        # the work
        self.heard: queue.Queue = queue.Queue()
        self.to_translate: queue.Queue = queue.Queue()
        self.mine: queue.Queue = queue.Queue()
        self.workers: list[threading.Thread] = []
        self.interpreter: table_translation.Interpreter | None = None
        self.speaker: live_voice.Speaker | None = None
        self.voice_dir: Path | None = None
        self.own_voice = ""                          # the voice there is besides the neutral one: "recorded", "cloned", "" (none)
        self.my_voice = "neutral"                    # the one that speaks
        self.file: Path | None = None
        if keep:
            folder = Path(output_dir) / "Table"
            folder.mkdir(parents=True, exist_ok=True)
            self.file = folder / (datetime.now().strftime("%Y-%m-%d %H-%M-%S") + ".txt")
            self.write()

    # --- for the page ---
    def tell(self):
        self.changes.tell()

    def touch(self, line: dict):
        """A line changed: sent again to the page."""
        with self.lock:
            self.rev += 1
            line["rev"] = self.rev

    def to_dict(self, since: int = 0) -> dict:
        """The table, with the lines changed after `since` (a `rev` given before)."""
        with self.lock:
            lines = [{k: v for k, v in line.items() if k not in ("t_end", "told")} for line in self.lines if line["rev"] > since]
            people = self.people.to_list()
            count, rev = len(self.lines), self.rev
        speaker = self.speaker
        return {"id": self.id, "me": self.me, "other": self.other, "name": self.name,
                "translator": config.engine_name(self.translator), "started": self.started, "ended": self.ended,
                "closed": self.closed.is_set(), "ready": dict(self.ready), "error": self.error, "notes": dict(self.notes),
                "mic": self.mic_name, "silent": self.zeros * live_audio.BLOCK / RATE >= live_audio.SILENT_S and not self.paused,
                "paused": self.paused, "talking": self.talk is not None, "speaking": self.speaking,
                "saying": bool(speaker and speaker.playing_since), "voice": speaker.to_dict() if speaker else None,
                "own_voice": self.own_voice, "my_voice": self.my_voice,
                "file": str(self.file).replace("\\", "/") if self.file else "", "keeps_voices": self.known is not None,
                "people": people, "lines": lines, "count": count, "rev": rev}

    def note(self, kind: str, detail: str):
        self.notes[kind] = detail
        self.tell()

    # --- the sound ---
    def deaf(self, now: float) -> bool:
        speaker = self.speaker
        return self.paused or self.talk is not None or bool(speaker and speaker.sounded(now, now, near_s=DEAF_AFTER_S))

    def hear(self, block, now: float):
        """A block of the microphone: kept, given to who follows the voices, and to what the user says."""
        np = self.np
        block = np.asarray(block, np.float32).reshape(-1)
        done = None
        with self.sound_lock:
            was_silent = self.zeros * live_audio.BLOCK / RATE >= live_audio.SILENT_S
            self.zeros = 0 if np.any(block) else self.zeros + 1
            kept = np.zeros_like(block) if self.deaf(now) else block
            at = (self.came + np.arange(block.size)) % self.sound.size
            self.sound[at] = kept
            self.came += block.size
            if self.talk is not None:
                self.talk["blocks"].append(block)
                long = len(self.talk["blocks"]) * live_audio.BLOCK / RATE
                if (self.talk["until"] and now >= self.talk["until"]) or long > MAX_TALK_S:
                    done, self.talk = self.talk, None
            self.before.append(block)
        if done is not None:
            self._talked(done)
        if was_silent != (self.zeros * live_audio.BLOCK / RATE >= live_audio.SILENT_S):
            self.tell()
        silences = self.silences
        if silences is not None:
            self._cut(silences.feed(kept), silences.speaking, self.silences_from)
        elif self.speakers is not None:
            self.speakers.feed(kept)

    def frames(self, p):
        """Who speaks, as it is told (the thread of the speakers)."""
        if self.silences is None:
            self._cut(self.turns.feed(p), self.turns.speaking)

    def without_speakers(self, detail: str):
        """Who speaks is not followed (any more): the sentences cut at the silences from now on, the one going on first."""
        pieces = self.turns.flush()
        self.silences_from = self.came // FRAME
        self.silences = table_cut.SilenceCutter()
        self.ready["speakers"] = False
        self._cut(pieces, False)
        self.note("speakers", detail)

    def _cut(self, pieces: list, speaking: bool, first: int = 0):
        for piece in pieces:
            self.heard.put(piece._replace(start=piece.start + first, end=piece.end + first))
        if speaking != self.speaking:
            self.speaking = speaking
            self.tell()

    def samples(self, start: int, end: int):
        """The sound from frame `start` to `end` (what is no longer kept left out)."""
        with self.sound_lock:
            a, b = max(start * FRAME, self.came - self.sound.size, 0), min(end * FRAME, self.came)
            return self.sound[self.np.arange(a, b) % self.sound.size] if b > a else self.sound[:0]

    def _quietest(self, a: int, b: int) -> int:
        sound = self.samples(a, b)
        n = len(sound) // (2 * FRAME)
        return a + 2 * int((sound[:n * 2 * FRAME].reshape(n, -1) ** 2).mean(1).argmin()) if n else b

    # --- the lines ---
    def add(self, line: dict) -> dict:
        with self.lock:
            self.lines.append(line)
            self.touch(line)
        self.tell()
        return line

    def new_line(self, who: str, said: str, spoken: str, target: str, at: float, t_end: float) -> dict:
        with self.lock:
            self.numbered += 1
            return {"n": self.numbered, "who": who, "person": None, "said": said, "language": spoken, "target": target,
                    "translated": "", "done": False, "at": at, "t_end": t_end, "heard_s": round(time.time() - t_end, 2),
                    "seconds": None, "rev": 0}

    def sort_people(self):
        """Each line given the person it is now (a sentence heard may put right those before)."""
        with self.lock:
            for line in self.lines:
                if line["who"] == "other" and line["person"] != (person := self.people.who(line["n"])):
                    line["person"] = person
                    self.touch(line)

    def label(self, line: dict) -> str:
        if line["who"] == "me":
            return self.name or i18n.t("table.me")
        if line["person"] is None:
            return "?"
        return self.people.name_of(line["person"]) or i18n.t("table.voice", n=self.people.people[self.people.one(line["person"])]["place"] + 1)

    def context(self, line: dict) -> list[str]:
        """The sentences before a line, in the language of the others."""
        with self.lock:
            before = [x for x in self.lines if x["n"] < line["n"]][-table_translation.CONTEXT:]
            return [f"{self.label(x)} : {text}" for x in before if (text := x["said"] if x["who"] == "other" else x["translated"])]

    def write(self):
        """The text written whole again: the names change as they are given."""
        if not self.file:
            return
        with self.lock:
            text = i18n.t("table.file_head", date=datetime.fromtimestamp(self.started).strftime("%Y-%m-%d %H:%M")) + "\n\n"
            for x in self.lines:
                text += f"[{datetime.fromtimestamp(x['at']).strftime('%H:%M:%S')}] {self.label(x)} : {x['said']}\n"
                if x["translated"]:
                    text += f"           → {x['translated']}\n"
            self.file.write_text(text, encoding="utf-8")

    # --- the work, a thread each ---
    def work(self, transcribe):
        """`transcribe(samples, language)` → its words, {"word", "start", "end"} in seconds."""
        for target, name in ((self._hear_them, "hear"), (self._translate, "translate"), (self._hear_me, "mine")):
            t = threading.Thread(target=target, args=(transcribe,) if target != self._translate else (), daemon=True, name=f"table-{name}")
            self.workers.append(t)
            t.start()

    def _wait(self, what: str) -> bool:
        while not self.ready[what] and what not in self.off and not self.error and not self.closed.is_set():
            time.sleep(0.05)
        return self.ready[what]

    def _hear(self, transcribe, piece, samples) -> str:
        """What was said in a piece. Transcribed with the CONTEXT_S before it: alone, a short one comes out in any
        language (« After what? » for « Auf die was? »). Measured on 17/12/2026 on four minutes of a family evening, 80
        bubbles, the share of wrong words: 29 % → 26 % as recorded, 37 → 27 % in a room at 1 m, 47 → 33 % at 2 m, for
        0.5 s more a sentence. Sentences already waiting: less of it, not to fall behind."""
        context = CONTEXT_S if self.heard.empty() else CONTEXT_S / 2
        around = self.samples(piece.start - round(context * RATE / FRAME), piece.end)
        since = max(0, len(around) - len(samples)) / RATE
        with self.lock:
            last = next((x["said"] for x in reversed(self.lines) if x["who"] == "other"), "")
        said = table_cut.own_words(transcribe(around, self.other), since, last)
        return said if re.search(r"\w", said) else ""

    def _hear_them(self, transcribe):
        while (piece := self.heard.get()) is not None:
            samples = self.samples(piece.start, piece.end)
            t_end = time.time() - (self.came / RATE - piece.end / 100)
            if not len(samples) or not self._wait("transcription"):
                continue
            try:
                said = self._hear(transcribe, piece, samples)
            except transcription.TranscriptionError as e:
                self.note("transcription", str(e))
                continue
            if not said:
                continue
            spoken = heard_language(said, self.other)
            line = self.new_line("other", said, spoken, self.me, t_end - len(samples) / RATE, t_end)
            self._recognise(line["n"], samples, piece.clean)
            line["person"] = self.people.who(line["n"])
            if spoken == self.me:                        # said in the user's language: nothing to translate
                line["done"] = True
            self.add(line)
            self.sort_people()
            if not line["done"]:
                self.to_translate.put(line)
        self.to_translate.put(None)

    def _recognise(self, key: int, samples, clean):
        if self.print is None:
            return
        np = self.np
        clean_s = len(samples) / RATE / 2                # not known: half of it trusted
        if clean is not None:
            clean = clean[:len(samples) // FRAME]
            clean_s = float(clean.sum()) / 100
            if clean_s >= 0.6:
                samples = samples[:len(clean) * FRAME][np.repeat(clean, FRAME)]
        try:
            voiceprint = self.print(samples)
        except Exception as e:                           # noqa: BLE001 (its line then has no colour)
            log.warning("table: no print of the sentence %d: %s", key, e)
            return
        with self.lock:
            self.people.add(key, voiceprint, clean_s)

    def _translated(self, line: dict, way: str):
        def shown(text):
            line["translated"] = text
            self.touch(line)
            self.tell()
        try:
            if not self._wait("translation"):
                raise RuntimeError("no translator")
            line["translated"] = getattr(self.interpreter, way)(line["said"], self.context(line), shown)
            if line["translated"].strip() in table_translation.NO_SENSE:
                line["translated"], line["unclear"] = "", True
        except Exception as e:                           # noqa: BLE001 (a sentence lost, said on its line; the next ones go on)
            line["error"] = str(e)[:300]
            log.warning("table: the sentence %d not translated: %s", line["n"], e)
        line["done"] = True
        line["seconds"] = round(time.time() - line["t_end"], 2)
        log.info("table: #%d (%s) shown %.1f s, translated %.1f s after its end", line["n"], line["who"], line["heard_s"], line["seconds"])
        self.touch(line)
        self.tell()
        self.write()

    def _translate(self):
        while (line := self.to_translate.get()) is not None:
            self._translated(line, "to_me")

    def _hear_me(self, transcribe):
        while (item := self.mine.get()) is not None:
            samples, t_end = item
            if not self._wait("transcription"):
                continue
            try:
                said = " ".join(str(w["word"]).strip() for w in transcribe(samples, self.me))
            except transcription.TranscriptionError as e:
                self.note("transcription", str(e))
                continue
            if not re.search(r"\w", said):
                self.note("mine", i18n.t("table.nothing_heard"))
                continue
            self.notes.pop("mine", None)
            line = self.add(self.new_line("me", said, self.me, self.other, t_end - len(samples) / RATE, t_end))
            self._translated(line, "to_them")
            if self.speaker and line["translated"] and not line.get("error"):
                self.speaker.remember(samples, said)
                self.speaker.say(line)

    def voice_told(self):
        """The voice tells that something changed: the lines it says sent again."""
        with self.lock:
            for line in [x for x in self.lines if x["who"] == "me"][-10:]:
                now = (line.get("voice"), line.get("voice_error"))
                if now != line.get("told"):
                    line["told"] = now
                    self.touch(line)
        self.ready["voice"] = bool(self.speaker and self.speaker.voice.state == "ready")
        self.tell()

    # --- what the user does ---
    def speak_with(self, kind: str):
        """The voice that says what you say: "neutral", or the other one there is. From the next sentence on."""
        if kind not in ("neutral", self.own_voice) or not kind:
            raise TableError(400, i18n.t("err.invalid_request", error="voice"))
        self.my_voice = kind
        if self.speaker:
            self.speaker.use(kind != "neutral")
        self.tell()

    def hold(self, on: bool):
        """The button to speak, held or released."""
        with self.sound_lock:
            if on and self.talk is None:
                self.paused = False
                self.talk = {"blocks": list(self.before), "until": None, "since": time.time()}
            elif not on and self.talk is not None and not self.talk["until"]:
                self.talk["until"] = time.time() + AFTER_S
        self.tell()

    def _talked(self, talk: dict):
        self.tell()
        if time.time() - talk["since"] - AFTER_S >= MIN_TALK_S:
            self.mine.put((self.np.concatenate(talk["blocks"]), time.time() - AFTER_S))

    def pause(self, on: bool):
        self.paused = on
        self.tell()

    def rename(self, n: int, name: str, alone: bool):
        """A name given by pointing at the line `n`: to its person (all their lines, and those to come), or to this
        line `alone`."""
        with self.lock:
            line = next((x for x in self.lines if x["n"] == n and x["who"] == "other"), None)
            if line is None:
                raise TableError(404, i18n.t("table.err.line"))
            name = " ".join(name.split())
            if not name:
                raise TableError(400, i18n.t("table.err.name"))
            person = self.people.who(n)
            if alone or person is None:
                self.people.say(n, name)
            else:
                self.people.name(person, name, n)
            self.sort_people()
        if self.closed.is_set():                         # named once it is over: the voices kept know it too
            self.keep_voices()
        self.tell()
        self.write()

    def again(self, n: int):
        with self.lock:
            line = next((x for x in self.lines if x["n"] == n and x["who"] == "me"), None)
        if line is None or self.speaker is None or not self.speaker.again(line):
            raise TableError(404, i18n.t("table.err.not_said"))

    def part(self, name: str, make):
        """A part of the table (its microphone, who speaks, its voice) made and kept, unless the table ended meanwhile:
        made after the end, nothing would ever stop it (a microphone left open, a model left on the card). → the part, or None."""
        with self.parts:
            if self.ended:
                return None
            made = make()
            setattr(self, name, made)
            return made

    # --- the end ---
    def stop(self):
        with self.parts:
            if self.ended:
                return
            self.ended = time.time()
        if self.mic:
            self.mic.stop()
        with self.sound_lock:
            talk, self.talk = self.talk, None
        if talk is not None:
            self._talked(talk)
        self.tell()
        threading.Thread(target=self._close, daemon=True, name="table-close").start()

    def _close(self):
        try:
            if self.mic and self.mic.is_alive():
                self.mic.join(2)
            if self.speakers:                            # the last sound read to its end first
                self.speakers.stop()
            self._cut([] if self.silences else self.turns.flush(), False)
            if self.silences:
                self._cut(self.silences.flush(), False, self.silences_from)
            self.heard.put(None)
            self.mine.put(None)
            end = time.time() + (LAST_S if self.ready["translation"] else 1)
            for t in self.workers:
                t.join(max(0.1, end - time.time()))
            self.write()
            self.keep_voices()
        finally:
            self.closed.set()
            if self.speaker:
                self.speaker.stop(10)
                self.speaker.voice.stop()
            if self.voice_dir:
                shutil.rmtree(self.voice_dir, ignore_errors=True)
            if self.interpreter:
                self.interpreter.close()
            self.sound = self.sound[:0]                  # the sound, gone
            self.tell()

    def keep_voices(self):
        if self.known is not None:
            with self.lock:
                named = self.people.named_voices()
            self.known.remember(named, instead_of=self.kept_names)
            self.kept_names = [v["name"] for v in named]


class Tables:
    """The table of the page (one at a time)."""

    def __init__(self):
        self.current: Table | None = None
        self.lock = threading.Lock()

    def start(self, body: dict) -> Table:
        if not live_audio.available():
            raise TableError(503, i18n.t("table.err.not_installed"))
        cfg = config.load()
        me, other = plain_language(str(body.get("me") or "")), plain_language(str(body.get("other") or ""))
        if not me or not other or me == other:
            raise TableError(400, i18n.t("conv.err.languages"))
        own = cfg.get("table") or {}
        try:
            m = config.engine(cfg, "translators", "active_translator", str(body.get("translator") or own.get("translator") or "") or None)
            tr = transcription_of(cfg)
        except config.ConfigError as e:
            raise TableError(400, str(e)) from None
        if (m.get("type") or "openai") == "none":
            raise TableError(400, i18n.t("conv.err.no_translator"))
        if estimation.pause_by_default(m) and body.get("spend_agreed") is not True:
            raise TableError(402, i18n.t("conv.err.paid", name=config.engine_name(m)))
        devices = live_audio.devices()
        mic = self._device(devices["microphones"], body.get("mic"))
        output = self._device(devices["outputs"], body.get("output"))
        if mic is None:
            raise TableError(400, i18n.t("live.err.no_device"))
        table = Table(me, other, " ".join(str(body.get("name") or "").split())[:40], m, body.get("keep") is True,
                      Path(cfg["output_dir"]), known_voices(cfg) if body.get("keep_voices") is True else None)
        table.mic_name = mic["name"]
        table.own_voice = own_voice(cfg)[0]
        wanted = body.get("my_voice") or own.get("my_voice")
        table.my_voice = table.own_voice if table.own_voice and wanted == table.own_voice else "neutral"
        with self.lock:
            before, self.current = self.current, table
        if before:
            before.stop()
            before.closed.wait(LAST_S)                   # the card given back before the next one takes it
        familiar = body.get("familiar") is not False
        threading.Thread(target=self._prepare, args=(table, cfg, tr, mic, output if body.get("say") is not False else None, familiar),
                         daemon=True, name="table-prepare").start()
        return table

    @staticmethod
    def _device(listed: list[dict], wanted) -> dict | None:
        return next((d for d in listed if d["id"] == wanted), None) or next((d for d in listed if d["default"]), None)

    def _prepare(self, table: Table, cfg: dict, tr: dict, mic: dict, output: dict | None, familiar: bool):
        """Everything made ready at once; the microphone first: what is said meanwhile waits."""
        own = cfg.get("table") or {}
        speakers = own.get("speakers") or {}

        def who_speaks():
            if not speakers.get("voiceprint"):
                table.note("voiceprint", i18n.t("table.not_set"))
                return
            try:
                table.print = table_people.Voiceprint(os.path.expanduser(speakers["voiceprint"]))
            except Exception as e:                       # noqa: BLE001 (onnxruntime missing, the file too)
                table.note("voiceprint", f"{type(e).__name__}: {e}"[:300])

        def transcription_ready():
            try:
                if tr.get("command"):
                    local_transcription.LocalServer.for_engine(tr).ensure(lambda line: log.info("%s", line))
                table.ready["transcription"] = True
            except (local_transcription.LocalServerError, OSError) as e:      # OSError: its program is not there
                table.error = str(e)
            table.tell()

        def translation_ready():
            try:
                interpreter = table_translation.Interpreter(table.translator, table.me, table.other, table.name, familiar)
                table.interpreter = interpreter
                interpreter.prepare()
                table.ready["translation"] = True
            except Exception as e:                       # noqa: BLE001 (the sentences still shown, not translated)
                table.off.add("translation")
                table.note("translation", i18n.t("conv.err.translation", detail=str(e)[:300]))
            if table.closed.is_set() and table.interpreter:          # stopped meanwhile
                table.interpreter.close()
            table.tell()

        def voice_ready():
            chain = voice_chain(cfg)
            if output is None or not chain:
                if output is not None:
                    table.note("voice", i18n.t("live.err.no_voice"))
                return
            kind, file = own_voice(cfg)
            if own.get("my_voice") == "recorded" and not kind:        # said all the same, with the neutral voice
                table.note("my_voice", i18n.t("table.no_recording"))

            def speaker():
                engine, table.voice_dir = live_voice.engine(chain)
                return live_voice.Speaker(
                    engine, output, table.voice_told, language=table.other, clone=table.my_voice != "neutral",
                    reference=live_voice.Recorded(file, own.get("my_voice_text") or "") if file else None)
            if table.part("speaker", speaker):
                table.speaker.use(table.my_voice != "neutral")        # changed on the page meanwhile

        who_speaks()                                     # under a second, and every sentence needs it
        table.work(self._transcriber(tr))

        def off(detail):
            if not table.ended:
                table.without_speakers(detail)

        def on():
            table.ready["speakers"] = True
            table.tell()
        if table_speakers.possible(speakers):
            table.part("speakers", lambda: table_speakers.Speakers(speakers, table.frames, on, off))
        else:
            table.without_speakers(i18n.t("table.not_set"))

        def mic_failed(detail):
            table.error = i18n.t("live.err.capture", detail=detail)
            table.tell()

        def microphone():
            listening = Microphone(mic["id"], table.hear, mic_failed)
            listening.start()
            return listening
        if table.part("mic", microphone) is None:        # stopped while it was made ready: nothing more to start
            return
        for f in (transcription_ready, translation_ready, voice_ready):
            threading.Thread(target=f, daemon=True, name=f"table-{f.__name__}").start()

    @staticmethod
    def _transcriber(tr: dict):
        key = config.resolve_key(tr.get("key", "")) if tr.get("key") else ""

        def transcribe(samples, spoken: str) -> list[dict]:
            with tempfile.TemporaryDirectory(prefix="dsd-table-") as folder:
                wav = Path(folder) / "sentence.wav"
                live_audio.to_wav(samples, wav)
                r = transcription.transcribe(tr["url"], wav, spoken if spoken != "fr" else None, timeout_s=TRANSCRIPTION_TIMEOUT_S, key=key)
            return r["words"] or []
        return transcribe

    def get(self, ident: str) -> Table:
        with self.lock:
            table = self.current
        if table is None or table.id != ident:
            raise TableError(404, i18n.t("table.err.unknown"))
        return table

    def going_on(self, ident: str) -> Table:
        table = self.get(ident)
        if table.ended:
            raise TableError(409, i18n.t("table.err.unknown"))
        return table

    def forget_voices(self) -> int:
        """Every voice kept removed. The table going on no longer keeps any: they would come back at its end."""
        with self.lock:
            table = self.current
        if table is not None:
            table.known = None
            table.tell()
        n = known_voices(config.load()).forget()
        log.info("table: %d voice(s) removed on demand", n)
        return n

    @staticmethod
    def tidy():
        """The service starts: the voices kept too long go, even if this tab is not opened."""
        try:
            known_voices(config.load()).summary()
        except (OSError, config.ConfigError) as e:
            log.warning("table: the voices kept could not be looked at: %s", e)

    def busy(self) -> bool:
        """Listening, or stopping: the service must not stop under it."""
        table = self.current
        return bool(table and not table.closed.is_set())

    def close(self):
        """The service stops: the table with it, the model of the translation too."""
        table = self.current
        if table is not None and not table.closed.is_set():
            table.stop()
            table.closed.wait(LAST_S)


def known_voices(cfg: dict) -> table_people.KnownVoices:
    folder = (cfg.get("table") or {}).get("voices_dir")
    return table_people.KnownVoices(Path(os.path.expanduser(folder)) if folder else config.state_dir())


def voice_chain(cfg: dict) -> list[dict]:
    """The voice of the table: the one of its settings, otherwise one on the processor (the translation takes the
    card), otherwise the Conversation's."""
    return voices.table_chain(cfg)


def own_voice(cfg: dict) -> tuple[str, Path | None]:
    """The voice the page offers besides the neutral one → ("recorded", its file), as soon as there is a recording;
    ("cloned", None) when the settings ask for it; ("", None)."""
    own = cfg.get("table") or {}
    file = Path(os.path.expanduser(own.get("my_voice_file") or ""))
    if own.get("my_voice_file") and file.is_file():
        return "recorded", file
    return ("cloned", None) if own.get("my_voice") == "cloned" else ("", None)


def transcription_of(cfg: dict) -> dict:
    return config.engine(cfg, "transcriptions", "active_transcription", (cfg.get("table") or {}).get("transcription") or None)


def here(m: dict) -> bool:
    """An engine on this machine: nothing said goes out of it."""
    return (m.get("type") or "openai") == "openai" and bool(re.match(r"https?://(127\.|localhost|\[::1\])", m.get("url") or ""))


def engines(cfg: dict) -> dict:
    """What the page shows before starting."""
    out = conversation_engines(cfg)
    own = cfg.get("table") or {}
    ok = live_audio.available()
    try:
        devices = live_audio.devices() if ok else {"microphones": [], "outputs": []}
    except Exception as e:                               # noqa: BLE001 (a sound system that does not answer)
        log.warning("table: the devices could not be listed: %s", e)
        devices = {"microphones": [], "outputs": []}
    local = {m.get("id"): here(m) for m in cfg.get("translators") or []}
    try:
        tr = transcription_of(cfg)
    except config.ConfigError:
        tr = {}
    speakers = own.get("speakers") or {}
    return {"available": ok, "devices": devices, "transcription": config.engine_name(tr) if tr else "", "transcription_here": here(tr),
            "translators": [{**m, "here": local.get(m["id"], False)} for m in out["translators"]],
            "translator": own.get("translator") if own.get("translator") in local else out["active"],
            "voice": bool(voice_chain(cfg)), "speakers": table_speakers.possible(speakers), "voiceprint": bool(speakers.get("voiceprint")),
            "own_voice": own_voice(cfg)[0], "own_voice_name": str(own.get("my_voice_name") or ""), "my_voice": own.get("my_voice") or "neutral",
            "keep": own.get("keep") is True, "known": known_voices(cfg).summary()}
