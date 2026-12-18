"""A listening (the Video calls and listening tab): your microphone and the sound of the computer (a video call, a
video) listened to by the service, each sentence transcribed as soon as it ends, then translated into the language of
the one who listens; the page shows the sentence, then its translation as it is written.

Two sources at most: the microphone is "me" (you, in your language), the listening of an output is "other" (the
others, in theirs); either may be left out (listen to a video alone, or subtitle oneself). Each source has its own
capture (live_audio.Capture), a worker that transcribes its sentences in order (the transcription server of the
settings, the local one started if needed), and a worker that translates them in order (live_translation.Direction:
one per direction, with Claude Code a `claude` kept open). The text is written as it goes into a .txt, both languages,
if asked (`<output folder>/Visio/<date>.txt`); the sound is never kept.

Each translation may be said (web/live_voice.py): yours to the others with your voice, into the virtual cable; theirs to
you in your headset (switched on and off during the listening: the page, the subtitles window), with a neutral voice
or theirs cloned, taken out of the listening of the headset, the video call lowered while it speaks.

One listening at a time; the service does not stop while it listens. A paid translator only with the agreement of
the user (`spend_agreed`), as everywhere in the tool.
"""
import difflib
import os
import logging
import re
import queue
import secrets
import shutil
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

from .. import (config, estimation, gpu, i18n, language, live_audio, live_duck, live_mic, live_translation,
               local_transcription, process_loopback, transcription, voices)
from . import live_voice
from .conversation import plain_language
from .runs import Changes

log = logging.getLogger("subtitles.web")

SENTENCE_TIMEOUT_S = 60
KEEP_LINES = 400                 # sentences sent to the page (the .txt keeps them all)
ECHO_S = 20                      # a sentence of your microphone this close to the others' one it repeats: an echo
# The others' sound this close to a sentence of your microphone: it may be in it (the sentence ends a silence later
# than its sound, cut from the microphone cleaned a little later; their sound comes back a little late).
ECHO_NEAR_S = 1.0
# Our voice for you said a sentence this long after theirs, at most (it waits for the ones before it).
VOICE_BACK_S = 60
# A trial listening: the service started with this variable set to a folder keeps there the sound of each listening
# and what became of each sentence (live_audio.TrialRecord), to check the cutting against what was really said. The
# page says it while it records. Never set by the tool itself.
RECORD_VARIABLE = "DL_SUB_DUB_LIVE_RECORD"


# Each side keeps its language: what language a sentence is in counts only from this many words. On a short one the
# engine guesses (« Ça a l'air de marcher. » Hungarian, « J'ai l'impression que oui. » Spanish), and « Laissez-moi
# qu'on va parler. », taken for English, was dropped as an echo of the others (28/11/2026).
LANGUAGE_MIN_WORDS = 8


def heard_language(said: str, spoken: str, guess: str = "") -> str:
    """The language a sentence of a side speaking `spoken` is in: `spoken`, unless it is long enough
    (LANGUAGE_MIN_WORDS) for the function words (language.detect), or else the engine (`guess`), to tell another."""
    if len(re.findall(r"\w+", said)) < LANGUAGE_MIN_WORDS:
        return spoken
    return language.detect(said) or guess or spoken


def similar(a: str, b: str) -> bool:
    """Two sentences that say almost the same words (an echo, transcribed twice a little differently), or one whose
    words are almost all in the other, in the same order: a piece of the others' sentence cut apart by your microphone
    (« Regular updates, verified backups. » in « In exchange, it takes […] regular updates, verified backups, and […] »:
    seen on 27/11/2026)."""
    wa, wb = re.findall(r"\w+", a.lower()), re.findall(r"\w+", b.lower())
    if len(wa) < 3 or len(wb) < 3:
        return False
    match = difflib.SequenceMatcher(None, wa, wb, autojunk=False)
    common = sum(m.size for m in match.get_matching_blocks())
    return match.ratio() >= 0.6 or common >= 0.8 * min(len(wa), len(wb))


class LiveError(Exception):
    """A refusal said to the page, with its HTTP status."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


class Listening:
    def __init__(self, me: str, other: str, translator: dict, keep: bool, output_dir: Path):
        self.id = secrets.token_hex(6)
        self.me, self.other = me, other
        self.translator = translator
        self.translator_name = config.engine_name(translator)
        self.started = time.time()
        self.ended: float | None = None
        self.lines: list[dict] = []
        self.sources: dict[str, dict] = {}         # who → {kind, name, capture, speaking}
        self.ready = {"transcription": False, "translation": False}
        self.error = ""
        self.changes = Changes()
        self.lock = threading.Lock()
        self.directions: dict[str, live_translation.Direction] = {}
        self.queues: list[queue.Queue] = []
        self.numbered = 0
        self.canceller = None                        # live_audio.Canceller when both sources are listened to
        self.record: live_audio.TrialRecord | None = None     # a trial listening (RECORD_VARIABLE): the sound kept
        self.engine = None                                    # the voice engines, for both directions (voice.Voice)
        self.engine_dir: Path | None = None
        self.refs = {"me": live_voice.Reference(), "other": live_voice.Reference()}    # what each voice is cloned from
        self.speaker: live_voice.Speaker | None = None        # your translation said with your voice (the cable)
        self.default_mic: live_mic.DefaultMic | None = None   # ... the cable the computer's microphone meanwhile (Windows)
        self.others: live_voice.Speaker | None = None         # theirs said into your headset
        self.say_others = False                               # ... now (switched on and off during the listening)
        self.voice_back = 0                                   # their sentences dropped: our voice come back
        self.without_us = False                               # theirs listened to without our sound (process_loopback)
        self.others_clone = False                             # ... with their voice cloned (they agreed), or the neutral one
        self.others_toggle = True                             # its switch shown in the subtitles window too
        self.remover: live_audio.VoiceRemover | None = None   # their voice taken out of the listening of the headset
        self.file: Path | None = None
        self.head = i18n.t("live.file_head", me=i18n.language_name(me), other=i18n.language_name(other),
                           date=datetime.now().strftime("%Y-%m-%d %H:%M")) + "\n\n"
        if keep:
            folder = output_dir / "Visio"
            folder.mkdir(parents=True, exist_ok=True)
            self.file = folder / (datetime.now().strftime("%Y-%m-%d %H-%M-%S") + ".txt")
            self.file.write_text(self.head, encoding="utf-8")

    def add(self, line: dict) -> bool:
        """A sentence heard, unless it is an echo: the others heard again by your microphone (the sound of a headset
        leaks into its microphone, speakers are heard by it), what the Canceller left of it or all of it without
        pywebrtc-audio. A sentence of your microphone is one when it is in the
        others' language while their sound played (the transcription worker, `others_sounded`), or when it says almost
        what the others said within `ECHO_S`; such a sentence already shown
        goes away when the others' one comes after it. → False when the sentence is dropped."""
        with self.lock:
            near = [x for x in self.lines if x["who"] != line["who"] and abs(x["at"] - line["at"]) < ECHO_S
                    and similar(x["said"], line["said"])]
            if line["who"] == "me" and near:
                log.info("live: an echo of the others in your microphone, dropped: %s", line["said"][:80])
                self.trace("dropped", who="me", t_end=line.get("t_end"), why="like the others'", said=line["said"])
                return False
            if line["who"] == "me" and any(x["who"] == "other" and x.get("voice") and abs(x["at"] - line["at"]) < ECHO_S
                                           and similar(x.get("translated") or "", line["said"]) for x in self.lines):
                log.info("live: their translated voice heard by your microphone, dropped: %s", line["said"][:80])
                self.trace("dropped", who="me", t_end=line.get("t_end"), why="their voice said", said=line["said"])
                return False
            if line["who"] == "other" and any(x["who"] == "other" and x.get("voice") in ("playing", "said")
                                              and 0 <= line["at"] - x["at"] < VOICE_BACK_S
                                              and similar(x.get("translated") or "", line["said"]) for x in self.lines):
                log.warning("live: our voice for you came back as their words (not taken out), dropped: %s", line["said"][:80])
                self.trace("dropped", who="other", t_end=line.get("t_end"), why="our voice back", said=line["said"])
                self.voice_back += 1
                return False
            gone = [x for x in near if x["who"] == "me"]
            for x in gone:
                x["dropped"] = True
                self.lines.remove(x)
                log.info("live: an echo of the others in your microphone, taken away: %s", x["said"][:80])
                self.trace("dropped", who="me", t_end=x.get("t_end"), n=x["n"], why="like the others' after it",
                           said=x["said"])
            self.numbered += 1
            line["n"] = self.numbered
            self.lines.append(line)
        self.trace("shown", who=line["who"], t_end=line.get("t_end"), n=line["n"], said=line["said"])
        if gone:
            self.rewrite()
        self.tell()
        return True

    def others_sounded(self, start: float, end: float) -> bool:
        """Whether the others' sound played between `start` and `end` (time.time()), give or take `ECHO_NEAR_S`: your
        microphone can only hear it again then. A short sentence of yours can look like their language (« On reprend,
        on reprend, on reprend »: three times "on", a word of the English list and not of the French one), and was
        dropped while nothing played (27/11/2026). Their sound not listened to: nothing tells, True."""
        s = self.sources.get("other")
        if not s or s.get("capture") is None:
            return True
        return s["capture"].sounded(start - ECHO_NEAR_S, end + ECHO_NEAR_S)

    def to_dict(self) -> dict:
        with self.lock:
            lines = [dict(line) for line in self.lines[-KEEP_LINES:]]
        return {"id": self.id, "me": self.me, "other": self.other, "translator": self.translator_name,
                "started": self.started, "ended": self.ended, "ready": dict(self.ready), "error": self.error,
                "sources": {who: {"kind": s["kind"], "name": s["name"], "speaking": bool(s["capture"] and s["capture"].speaking),
                                  "silent": bool(getattr(s["capture"], "silent", False))}
                            for who, s in self.sources.items()},
                "lines": lines, "count": len(self.lines),
                "file": str(self.file).replace("\\", "/") if self.file else "",
                "recording": str(self.record.folder).replace("\\", "/") if self.record else "",
                "speaker": self.speaker.to_dict() if self.speaker else None,
                "default_mic": self.default_mic.name if self.default_mic and self.default_mic.switched else "",
                "others_voice": self.others_voice()}

    def others_voice(self) -> dict | None:
        """Their translated voice in your headset: whether it speaks now, its switch shown in the subtitles window, the
        voice (theirs cloned, or neutral), and its engine once it was switched on. None without their sound."""
        if "other" not in self.sources:
            return None
        return {"on": self.say_others, "toggle": self.others_toggle, "clone": self.others_clone,
                **(self.others.to_dict() if self.others else {"device": self.sources["other"]["name"], "state": "off"})}

    def trace(self, kind: str, **fields):
        """What became of a sentence, written down in a trial listening."""
        if self.record:
            self.record.event(kind, **fields)

    def tell(self):
        self.changes.tell()

    def fail(self, message: str):
        self.error = message
        self.tell()

    @staticmethod
    def block(line: dict) -> str:
        who = i18n.t("live.me") if line["who"] == "me" else i18n.t("live.other")
        stamp = datetime.fromtimestamp(line["at"]).strftime("%H:%M:%S")
        block = f"[{stamp}] {who} ({line['language']}) : {line['said']}"
        if line["translated"]:
            block += f"\n           → ({line['target']}) {line['translated']}"
        return block + "\n"

    def write(self, line: dict):
        if not self.file or line.get("dropped"):
            return
        with self.lock, open(self.file, "a", encoding="utf-8") as f:
            f.write(self.block(line))

    def rewrite(self):
        """The .txt written again without the sentences taken away (an echo found after it was written)."""
        if not self.file:
            return
        with self.lock:
            text = self.head + "".join(self.block(x) for x in self.lines if x["done"])
            self.file.write_text(text, encoding="utf-8")


class Listenings:
    """The listening of the page (one at a time)."""

    def __init__(self):
        self.current: Listening | None = None
        self.lock = threading.Lock()

    def start(self, body: dict) -> Listening:
        if not live_audio.available():
            raise LiveError(503, i18n.t("live.err.not_installed"))
        cfg = config.load()
        me, other = plain_language(str(body.get("me") or "")), plain_language(str(body.get("other") or ""))
        if not me or not other or me == other:
            raise LiveError(400, i18n.t("conv.err.languages"))
        mic, output = body.get("mic"), body.get("output")           # a device id, "" = the default one, None = not listened to
        if mic is None and output is None:
            raise LiveError(400, i18n.t("live.err.no_source"))
        try:
            m = config.engine(cfg, "translators", "active_translator", str(body.get("translator") or "") or None)
            tr = config.engine(cfg, "transcriptions", "active_transcription")
        except config.ConfigError as e:
            raise LiveError(400, str(e)) from None
        if (m.get("type") or "openai") == "none":
            raise LiveError(400, i18n.t("conv.err.no_translator"))
        if estimation.pause_by_default(m) and body.get("spend_agreed") is not True:
            raise LiveError(402, i18n.t("conv.err.paid", name=config.engine_name(m)))
        live_mic.given_back_from_before()      # a listening that did not end left the cable the default microphone
        devices = live_audio.devices()
        listening = Listening(me, other, m, body.get("keep") is not False, Path(cfg["output_dir"]))
        for who, kind, device, listed in (("me", "mic", mic, devices["microphones"]), ("other", "output", output, devices["outputs"])):
            if device is None:
                continue
            device = str(device)
            found = next((d for d in listed if d["id"] == device), None) or next((d for d in listed if d["default"]), None)
            if found is None:
                raise LiveError(400, i18n.t("live.err.no_device"))
            listening.sources[who] = {"kind": kind, "device": found["id"], "name": found["name"], "capture": None,
                                      "default": bool(found.get("default"))}
        s = listening.sources.get("other")
        # The default output listened to as the sound of the computer but ours (Windows): our voice for you is never in
        # it, whatever the headset's effects do to it (process_loopback). Another output: its loopback, our voice
        # taken out of it (VoiceRemover).
        listening.without_us = bool(s and s["default"] and process_loopback.possible())
        if len(listening.sources) == 2:                # the others' sound taken out of your microphone (live_audio.Canceller)
            if live_audio.can_cancel():
                listening.canceller = live_audio.Canceller()
            else:
                log.warning("live: pywebrtc-audio is not installed (pip install \".[live]\"): the others' sound that "
                            "reaches your microphone is not taken out of it, only its sentences dropped once written")
        if os.environ.get(RECORD_VARIABLE):
            listening.record = live_audio.TrialRecord(Path(os.environ[RECORD_VARIABLE]) / listening.id)
            listening.trace("start", me=me, other=other, translator=listening.translator_name,
                            sources={who: s["name"] for who, s in listening.sources.items()},
                            cancelled_late_s=listening.canceller.late_s if listening.canceller else None)
            log.warning("live: a trial listening, its sound kept in %s", listening.record.folder)
        kept = cfg.get("live") or {}
        listening.others_toggle = kept.get("others_toggle") is not False
        listening.others_clone = str(body.get("others_voice") or kept.get("others_voice") or "neutral") == "cloned"
        cable_mic = None
        if body.get("say") is True:                    # your translation said with your voice, into the virtual cable
            listening.speaker = self._speaker(body, cfg, listening, devices["outputs"])
            cable_mic = self._cable_mic(listening, kept, devices["microphones"])
        if body.get("say_others") is True:             # theirs said in your language, into your headset
            self._others(listening, cfg, str(body.get("voice_engine") or "auto"))
            listening.say_others = True
        with self.lock:
            before, self.current = self.current, listening
        if cable_mic and before and before.default_mic and before.default_mic.to == cable_mic["id"]:
            listening.default_mic, before.default_mic = before.default_mic, None    # still switched: not given back between
        if before:
            self._stop(before)
        if cable_mic and listening.default_mic is None:
            listening.default_mic = live_mic.DefaultMic(cable_mic["id"], cable_mic["name"])
            listening.default_mic.switch()
        threading.Thread(target=self._prepare, args=(listening, cfg, tr), daemon=True, name="live-prepare").start()
        return listening

    @staticmethod
    def _speaker(body: dict, cfg: dict, listening: Listening, outputs: list[dict]) -> live_voice.Speaker:
        """Your voice for the others: your microphone listened to, a voice engine, the output it is said into (the
        cable by default), never the one listened to as the others (your voice would come back as theirs)."""
        if "me" not in listening.sources:
            raise LiveError(400, i18n.t("live.err.say_no_mic"))
        chain = gpu.voices_beside(cfg, listening.translator, voices.chain(cfg, str(body.get("voice_engine") or "auto")))
        if not chain:
            raise LiveError(400, i18n.t("live.err.no_voice"))
        wanted = str(body.get("say_to") or "")
        to = next((d for d in outputs if d["id"] == wanted), None) if wanted else live_voice.cable(outputs)
        if to is None:
            raise LiveError(400, i18n.t("live.err.no_cable"))
        if "other" in listening.sources and to["id"] == listening.sources["other"]["device"]:
            raise LiveError(400, i18n.t("live.err.say_loop", name=to["name"]))
        return live_voice.Speaker(Listenings._engine(listening, chain), to, listening.tell, listening.record,
                                  reference=listening.refs["me"], language=listening.other)

    @staticmethod
    def _cable_mic(listening: Listening, kept: dict, microphones: list[dict]) -> dict | None:
        """The output of the virtual cable, to be made the microphone of the computer while your voice is said into
        its input (Windows, unless the settings say not to): the video call left on its default microphone hears your
        translation without being set up. None when your voice goes elsewhere. Your microphone listened to cannot be
        the cable: you would hear your translation as your words."""
        cable = live_mic.cable(microphones)
        if cable and listening.sources["me"]["device"] == cable["id"]:
            raise LiveError(400, i18n.t("live.err.mic_is_cable", name=cable["name"]))
        if kept.get("default_mic") is False or not live_mic.possible() or listening.speaker is None:
            return None
        if not listening.speaker.device["name"].startswith("CABLE Input"):
            return None
        return cable

    @staticmethod
    def _engine(listening: Listening, chain: list[dict]):
        """The voice engines of the listening, made once for both directions (one model on the graphics card)."""
        if listening.engine is None:
            listening.engine, listening.engine_dir = live_voice.engine(chain)
        return listening.engine

    @staticmethod
    def _others(listening: Listening, cfg: dict, choice: str = "auto"):
        """Their voice for you: said into the output listened to as theirs (your headset), taken out of that listening
        (otherwise it comes back as their words: live_audio.VoiceRemover), the video call lowered while it speaks
        (Windows, unless the settings say not to)."""
        s = listening.sources.get("other")
        if s is None:
            raise LiveError(400, i18n.t("live.err.others_no_output"))
        chain = gpu.voices_beside(cfg, listening.translator, voices.chain(cfg, choice))
        if not chain:
            raise LiveError(400, i18n.t("live.err.no_voice"))
        if not listening.without_us:                   # its loopback: our voice in it, taken out
            listening.remover = live_audio.VoiceRemover()
            if s.get("capture"):                       # switched on during the listening: its sound cleaned from now on
                s["capture"].remover = listening.remover
        duck = (cfg.get("live") or {}).get("duck") is not False and live_duck.possible()
        listening.others = live_voice.Speaker(
            Listenings._engine(listening, chain), {"id": s["device"], "name": s["name"]}, listening.tell, listening.record,
            who="other", clone=listening.others_clone, remover=listening.remover,
            ducker=live_duck.Ducker(s["device"]) if duck else None, reference=listening.refs["other"],
            language=listening.me)

    def others_voice(self, ident: str, on: bool) -> Listening:
        """Their voice switched on or off during the listening (the page, the subtitles window). Off: the sentences
        waiting to be said are not; the one being said ends."""
        listening = self.get(ident)
        if listening.ended:
            return listening
        if on and listening.others is None:
            self._others(listening, config.load())
        listening.say_others = bool(on)
        if not on and listening.others:
            listening.others.quiet()
        listening.trace("others_voice", on=bool(on))
        listening.tell()
        return listening

    def _prepare(self, listening: Listening, cfg: dict, tr: dict):
        """The transcription server and the translators made ready (at the same time), then the sound listened to: the
        first sentence does not wait for them."""
        def transcription_ready():
            try:
                if tr.get("command"):
                    local_transcription.LocalServer.for_engine(tr).ensure(lambda line: log.info("%s", line))
                listening.ready["transcription"] = True
            except local_transcription.LocalServerError as e:
                listening.fail(str(e))
            listening.tell()

        def translation_ready():
            try:
                for who in listening.sources:
                    target = listening.other if who == "me" else listening.me
                    if target not in listening.directions:
                        listening.directions[target] = live_translation.Direction(listening.translator, target)
                listening.ready["translation"] = True
            except Exception as e:                   # noqa: BLE001 (not signed in, server down: said on the page)
                listening.fail(i18n.t("conv.err.translation", detail=str(e)[:300]))
            listening.tell()

        jobs = [threading.Thread(target=f, daemon=True) for f in (transcription_ready, translation_ready)]
        for j in jobs:
            j.start()
        for who, s in listening.sources.items():       # the sound is listened to at once: its sentences wait in their queue
            self._listen(listening, cfg, tr, who, s)
        for j in jobs:
            j.join()

    def _listen(self, listening: Listening, cfg: dict, tr: dict, who: str, s: dict):
        heard: queue.Queue = queue.Queue()
        to_translate: queue.Queue = queue.Queue()
        listening.queues += [heard, to_translate]
        spoken = listening.me if who == "me" else listening.other
        target = listening.other if who == "me" else listening.me
        key = config.resolve_key(tr.get("key", "")) if tr.get("key") else ""
        asked = spoken if spoken != "fr" else None        # as the projects and the Conversation do (pipeline.prepare)

        def transcribe():
            while True:
                item = heard.get()
                if item is None:
                    to_translate.put(None)
                    return
                samples, t_end = item
                while not listening.ready["transcription"] and not listening.error and not listening.ended:
                    time.sleep(0.05)
                if listening.error and not listening.ready["transcription"]:
                    continue
                with tempfile.TemporaryDirectory(prefix="dsd-live-") as folder:
                    wav = Path(folder) / "sentence.wav"
                    live_audio.to_wav(samples, wav)
                    began = time.time()
                    try:
                        r = transcription.transcribe(tr["url"], wav, asked, timeout_s=SENTENCE_TIMEOUT_S, key=key)
                    except transcription.TranscriptionError as e:
                        listening.trace("dropped", who=who, t_end=round(t_end, 3), why="transcription", error=str(e)[:300])
                        listening.fail(str(e))
                        continue
                said = " ".join(str(r.get("text") or " ".join(str(w.get("word", "")) for w in r.get("words") or [])).split())
                found = heard_language(said, spoken, plain_language(r.get("language") or "") if asked is None else "")
                listening.trace("transcribed", who=who, t_end=round(t_end, 3), said=said, language=found,
                                waited_s=round(began - t_end, 2), took_s=round(time.time() - began, 2))
                if not said:
                    continue
                if (who == "me" and found == listening.other and found != listening.me
                        and listening.others_sounded(t_end - len(samples) / live_audio.RATE, t_end)):
                    log.info("live: a sentence in the others' language in your microphone (an echo), dropped: %s", said[:80])
                    listening.trace("dropped", who=who, t_end=round(t_end, 3), why="the others' language", said=said)
                    continue
                if (who == "other" and found == listening.me and found != listening.other and listening.others
                        and listening.others.sounded(t_end - len(samples) / live_audio.RATE, t_end)):
                    log.warning("live: a sentence in your language on their side while our voice spoke (it came back, "
                                "not taken out), dropped: %s", said[:80])
                    listening.trace("dropped", who=who, t_end=round(t_end, 3), why="our voice back", said=said)
                    listening.voice_back += 1
                    continue
                line = {"n": 0, "who": who, "language": spoken, "said": said, "target": target, "translated": "",
                        "done": False, "at": t_end - len(samples) / live_audio.RATE, "heard_s": round(time.time() - t_end, 2),
                        "seconds": None, "t_end": round(t_end, 3)}
                if listening.add(line):
                    listening.refs[who].remember(samples, said)     # what the voice of that speaker is cloned from
                    to_translate.put((line, t_end))

        def translate():
            while True:
                item = to_translate.get()
                if item is None:
                    return
                line, t_end = item
                while not listening.ready["translation"] and not listening.error and not listening.ended:
                    time.sleep(0.05)
                direction = listening.directions.get(target)
                if line.get("dropped"):                      # an echo found meanwhile: not translated
                    continue
                if direction is not None:
                    def shown(text, line=line):
                        line["translated"] = text
                        listening.tell()
                    try:
                        line["translated"] = direction.translate(line["said"], shown)
                    except Exception as e:           # noqa: BLE001 (a sentence lost, said on its line; the next ones go on)
                        line["error"] = str(e)[:300]
                line["done"] = True
                line["seconds"] = round(time.time() - t_end, 2)
                log.info("live: #%d (%s) shown %.1f s, translated %.1f s after its end", line["n"], who, line["heard_s"],
                         line["seconds"])
                listening.trace("translated", who=who, t_end=line["t_end"], n=line["n"], translated=line["translated"],
                                heard_s=line["heard_s"], seconds=line["seconds"], error=line.get("error", ""))
                listening.tell()
                listening.write(line)
                if not line["translated"] or line.get("error") or line.get("dropped"):
                    continue
                if who == "me" and listening.speaker:                    # your voice, for the others
                    listening.speaker.say(line)
                elif who == "other" and listening.others and listening.say_others and not listening.ended:   # theirs, for you
                    listening.others.say(line)                           # (stopped: no longer, see _stop)

        for f, name in ((transcribe, "transcribe"), (translate, "translate")):
            threading.Thread(target=f, daemon=True, name=f"live-{who}-{name}").start()

        def on_error(message):
            listening.fail(i18n.t("live.err.capture", detail=message))
        options = {"record": listening.record} if listening.record else {}
        if who == "other" and listening.remover:          # their voice played into it, taken out
            options["remover"] = listening.remover
        if who == "other" and listening.without_us:
            options["without_us"] = True
        s["capture"] = live_audio.Capture(s["kind"], s["device"], lambda samples, t: heard.put((samples, t)), on_error,
                                          listening.tell, canceller=listening.canceller, **options)
        if who == "me":                                   # our voice for you leaked into it: cleaned
            s["capture"].clean_when = lambda a, b: bool(listening.others and listening.others.sounded(a, b, near_s=0))
        s["queue"] = heard
        s["capture"].start()

    def get(self, ident: str) -> Listening:
        with self.lock:
            listening = self.current
        if listening is None or listening.id != ident:
            raise LiveError(404, i18n.t("live.err.unknown"))
        return listening

    def stop(self, ident: str) -> Listening:
        listening = self.get(ident)
        self._stop(listening)
        return listening

    def _stop(self, listening: Listening):
        if listening.ended:
            return
        listening.ended = time.time()
        if listening.others:                           # their voice ends with the listening: the sentence being said
            listening.others.quiet()                   # ends, those waiting are not (they came 20 s later, 28/11/2026)
        for s in listening.sources.values():
            if s.get("capture"):
                s["capture"].stop()
        for who, s in listening.sources.items():       # the sentence going on is still transcribed and translated
            if s.get("capture"):
                s["capture"].join(2)
                stats = getattr(s["capture"], "stats", None)
                if stats:                              # what went wrong with its sound, if anything (live_audio.Capture.stats)
                    log.info("live: the sound of %s (%s): %s", who, s["name"], ", ".join(f"{k} {v}" for k, v in stats().items()))
                    listening.trace("stats", who=who, **stats())
            if s.get("queue"):
                s["queue"].put(None)
        listening.trace("stop")

        def close_later():                             # the last translations finish first
            time.sleep(SENTENCE_TIMEOUT_S / 6)
            for d in listening.directions.values():
                d.close()
            for speaker in (listening.speaker, listening.others):    # the last sentences said, then the voice ends
                if speaker:
                    speaker.stop()
            mic = listening.default_mic                # your microphone again, once your last sentence is said (unless
            if mic:                                    # the next listening took the cable over meanwhile)
                listening.default_mic = None
                mic.restore()
            if listening.engine:
                listening.engine.stop()
                shutil.rmtree(listening.engine_dir, ignore_errors=True)
            if listening.record:                       # after the last sentences: their translation written down too
                time.sleep(SENTENCE_TIMEOUT_S / 3)
                listening.record.close()
        threading.Thread(target=close_later, daemon=True).start()
        listening.tell()

    def busy(self) -> bool:
        """Listening: the service must not stop under it."""
        listening = self.current
        return bool(listening and not listening.ended)


def engines(cfg: dict) -> dict:
    """What the page shows before starting: SoundCard installed or not, the devices, the transcription server, the
    translators (as the Conversation shows them)."""
    from .conversation import engines as conversation_engines
    out = conversation_engines(cfg)
    ok = live_audio.available()
    try:
        if ok:                                       # before the devices: the cable no longer shown as your microphone
            live_mic.given_back_from_before()
        devices = live_audio.devices() if ok else {"microphones": [], "outputs": []}
    except Exception as e:                           # noqa: BLE001 (a sound system that does not answer)
        log.warning("live: the devices could not be listed: %s", e)
        devices = {"microphones": [], "outputs": []}
    kept = cfg.get("live") or {}
    cable = live_voice.cable(devices["outputs"])
    return {"available": ok, "devices": devices, "transcription": out["transcription"], "translators": out["translators"],
            "active": out["active"], "keep": kept.get("keep") is not False,
            "voice": out.get("voice_possible", False), "cable": cable["id"] if cable else "",
            # the cable made the computer's microphone while your voice is said (live_mic): nothing to set in the call
            "default_mic": bool(cable and kept.get("default_mic") is not False and live_mic.possible()
                                and live_mic.cable(devices["microphones"])),
            "say_others": kept.get("say_others") is True, "others_voice": "cloned" if kept.get("others_voice") == "cloned" else "neutral"}
