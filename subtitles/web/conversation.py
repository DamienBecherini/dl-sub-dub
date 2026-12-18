"""A conversation face to face (the Conversation tab): two people, two languages, each speaks in turn.

The page records one turn while its button is held (the browser gives the microphone to a page of 127.0.0.1, or to an https:// page: a phone, remote.py) and sends
it when it is released; here it is transcribed by the transcription server of the settings, then translated into the
other person's language by the translator chosen, with the turns before as context. The conversation is written as it
goes into a .txt (`<output folder>/Conversations/<date>.txt`), both languages, if asked; the sounds of the turns too
(`<date>/001-me.webm`…), only if asked apart (someone's voice is kept: off by default), sent to the recycle bin on demand.

One conversation at a time (a new one ends the one before). It ends by itself after `[conversation] idle_end_min`
without a turn (the page closed without ending it, a phone left on a table), so the voice frees the graphics card and a
translator its process. At its end, its .txt may be handed to a command of the settings (`[conversation] hand_to`, its
text on the standard input: a notes inbox on another machine, for instance), then removed once the command succeeded. It does not take the turn of the task queue: a turn is a
few seconds of sound, and a project at work goes on (its transcriptions and translations go first on the servers they
share, a turn may then wait a little). A paid translator is used only with the user's agreement, given with its
estimated cost (`spend_agreed`), as everywhere else in the tool.
"""
import logging
import re
import secrets
import shutil
import subprocess
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

from .. import config, estimation, gpu, i18n, language, local_transcription, muxing, source, transcription, translation, voice, voices

log = logging.getLogger("subtitles.web")

MAX_TURN_BYTES = 20 * 2**20                # a turn of several minutes of Opus stays far below
TURN_TIMEOUT_S = 120
CONTEXT_TURNS = 4                          # the turns before, given to the translator for the sense
TOKENS_PER_TURN = (450, 60)                # the instructions and a sentence in, a sentence out: the estimate of a paid model
ESTIMATE_TURNS = 100
REF_MAX_S = 10                             # the longest recording a voice is cloned from (a longer one is replaced by a shorter one)
HAND_TIMEOUT_S = 60                        # the command the text is handed to, at the end
IDLE_LOOK_S = 30                           # how often a conversation without a turn is looked at
WORK_KEPT_S = 120                          # the sentences said and the recordings they were cloned from, after the end: the time for the page to fetch the last ones, then removed

SYSTEM = """Tu es un interprète. Deux personnes se parlent face à face ; tu traduis en {langue} ce que l'une vient de dire à voix haute.
Règles :
- La ligne numérotée en entrée donne exactement une ligne numérotée en sortie, avec le même numéro.
- Traduction naturelle et fidèle, registre de l'oral, sans rien ajouter ni retirer ; une phrase mal transcrite se traduit au mieux de son sens.
- Le contexte (les tours d'avant, déjà dans la langue cible) sert au sens, aux noms et aux accords ; ne le reprends pas.
- Pas de commentaire, pas d'explication, pas de guillemets : uniquement « 1. texte »."""


class ConversationError(Exception):
    """A refusal said to the page, with its HTTP status."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


# What ffmpeg may take a sound sent to the service for: the containers a browser records in (WebM, Ogg, MP4), the WAV
# of a translation said, MP3 and FLAC, read from the file itself. Left to guess among all it knows, it would take a
# list of files (concat, a playlist) for a sound, and go and read what the list names, on this disk or on the network.
SOUND_FORMATS = "matroska,webm,ogg,mov,mp4,wav,mp3,flac"
SOUND_ALONE = ["-protocol_whitelist", "file", "-format_whitelist", SOUND_FORMATS]


def shareable(audio: bytes, kind: str) -> bytes:
    """A sound the page holds (a turn as recorded: WebM/Opus; a translation said: WAV) as an M4A (AAC, mono), which the
    messaging applications of a phone play: the page hands it to another application (« Share », on its end screen).
    Nothing is kept: the sound comes from the page and goes back to it."""
    with tempfile.TemporaryDirectory(prefix="dsd-share-") as tmp:
        raw = Path(tmp) / ("sound" + (kind if kind.startswith(".") else ".webm"))
        raw.write_bytes(audio)
        out = Path(tmp) / "sound.m4a"
        done = subprocess.run([source.tool("ffmpeg"), "-loglevel", "error", "-y", *SOUND_ALONE, "-i", str(raw), "-vn", "-ac", "1", "-c:a", "aac",
                               "-b:a", "64k", "-movflags", "+faststart", str(out)],
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
        if done.returncode or not out.is_file():
            raise ConversationError(400, i18n.t("conv.err.sound", detail=done.stderr.strip()[-200:]))
        return out.read_bytes()


def engines(cfg: dict) -> dict:
    """What the page shows before starting: the transcription server and the translators (paid or not, with the
    estimated cost of a hundred sentences for a paid one), the active one first."""
    try:
        tr = config.engine(cfg, "transcriptions", "active_transcription")
    except config.ConfigError:
        tr = None
    active = cfg.get("active_translator") or ""
    out = []
    for m in cfg.get("translators") or []:
        if (m.get("type") or "openai") == "none":
            continue
        paid = estimation.pause_by_default(m)
        usd = estimation.cost_usd(cfg, m.get("model") or "", *(n * ESTIMATE_TURNS for n in TOKENS_PER_TURN)) if paid else None
        out.append({"id": m.get("id") or "", "name": config.engine_name(m), "paid": paid,
                    "cost": estimation.cost_text(usd) if usd is not None else "", "estimate_turns": ESTIMATE_TURNS})
    out.sort(key=lambda m: m["id"] != active)
    kept = cfg.get("conversation") or {}
    return {"transcription": config.engine_name(tr) if tr else "", "translators": out, "active": active,
            "keep": kept.get("keep") is not False, "keep_sounds": kept.get("keep_sounds") is True,
            "voice_possible": voice.possible(cfg), "voice": kept.get("voice") is not False,
            "voice_engines": [{"id": e["id"], "name": e["name"], "type": e["type"]} for e in voices.chain(cfg)],
            "other_voice": "cloned" if kept.get("other_voice") == "cloned" else "neutral",
            "idle_end_min": idle_minutes(cfg), "hand_name": str(kept.get("hand_to_name") or "") if hand_command(cfg) else ""}


def idle_minutes(cfg: dict) -> float:
    """`[conversation] idle_end_min`: a conversation without a turn for this long ends by itself; 0, never."""
    try:
        return max(0.0, float((cfg.get("conversation") or {}).get("idle_end_min", 15)))
    except (TypeError, ValueError):
        return 15.0


def hand_command(cfg: dict) -> list[str]:
    """`[conversation] hand_to`: the command the written conversation is handed to at its end ([] : none)."""
    command = (cfg.get("conversation") or {}).get("hand_to") or []
    return [str(a) for a in command] if isinstance(command, list) else []


def plain_language(code: str) -> str:
    return (code or "").lower().split("-")[0]


SOUND_FOLDER = re.compile(r"\d{4}-\d{2}-\d{2} \d{2}-\d{2}-\d{2}")      # the name of a conversation (its date), as its .txt
SOUND_FILE = re.compile(r"\d{3}-(me|other)\.\w+")


def sound_folders(output_dir: Path) -> list[Path]:
    """The folders of sounds kept by the conversations: named as a conversation, beside its .txt, holding only sounds of
    turns. Nothing else of the Conversations folder is ever taken for one."""
    root = Path(output_dir) / "Conversations"
    if not root.is_dir():
        return []
    return sorted(d for d in root.iterdir() if d.is_dir() and SOUND_FOLDER.fullmatch(d.name) and d.with_suffix(".txt").is_file()
                  and all(f.is_file() and SOUND_FILE.fullmatch(f.name) for f in d.iterdir()))


class Conversation:
    def __init__(self, me: str, other: str, translator_id: str, keep: bool, output_dir: Path, keep_sounds: bool = False):
        self.id = secrets.token_hex(6)
        self.me, self.other = plain_language(me), plain_language(other)       # other "": found at its first turn
        self.translator_id = translator_id
        self.started = time.time()
        self.last = self.started                     # the end of the last turn: the conversation ends after idle_end_min
        self.ended_by = ""                           # "idle": ended by itself
        self.closing = threading.Event()
        self.hand_to: list[str] = []                 # the command its .txt is handed to at the end, and what it said
        self.handed: dict | None = None
        self.turns: list[dict] = []
        self.file = None
        self.sounds = None                          # the folder of the sounds of the turns, beside the .txt, if asked
        if keep:
            folder = output_dir / "Conversations"
            folder.mkdir(parents=True, exist_ok=True)
            self.file = folder / (datetime.now().strftime("%Y-%m-%d %H-%M-%S") + ".txt")
            if keep_sounds:
                self.sounds = self.file.with_suffix("")
            self.file.write_text(i18n.t("conv.file_head", me=i18n.language_name(self.me),
                                        other=i18n.language_name(self.other) if self.other else i18n.t("conv.detected"),
                                        date=datetime.now().strftime("%Y-%m-%d %H:%M")) + "\n\n", encoding="utf-8")
        self.translator = None
        self.translator_lock = threading.Lock()      # a local model started with the conversation, awaited by its first turn
        self.lock = threading.Lock()                 # one turn at a time: each one is the context of the next
        self.ended = None
        # The translated voice, if asked: its worker, its folder (the recordings it clones, the sentences it says), the
        # reference of each person (their longest turn so far), and the sentence of each turn, awaited by the page.
        self.voice = None
        self.clone_other = False
        self.work: Path | None = None
        self.refs: dict[str, tuple[Path, str, float]] = {}
        self.voices: dict[int, dict] = {}

    def to_dict(self) -> dict:
        kept = sorted(f for f in self.sounds.iterdir() if f.is_file()) if self.sounds and self.sounds.is_dir() else []
        return {"id": self.id, "me": self.me, "other": self.other, "translator": self.translator_id, "started": self.started,
                "ended": self.ended, "turns": self.turns, "file": str(self.file).replace("\\", "/") if self.file else "",
                "sounds": str(self.sounds).replace("\\", "/") if self.sounds else "", "sounds_count": len(kept),
                "sounds_bytes": sum(f.stat().st_size for f in kept), "voice": self.voice.to_dict() if self.voice else None,
                "clone_other": self.clone_other, "ended_by": self.ended_by, "handed": self.handed}

    def hand(self):
        """The .txt handed to the command of the settings, its text on the standard input; in its arguments `{start}`
        (its date, 2026-11-29_190700), `{id}` (the conversation's), `{name}` (the name of the .txt) and `{sounds}` (the
        folder of the sounds of its turns, "" when none are kept). Once the command succeeded, the .txt is removed, and
        its sounds with it if the command was given them (`{sounds}`); otherwise they stay, the .txt beside them. A
        conversation without a turn hands nothing: its .txt, only a heading, goes."""
        if not self.file or not self.hand_to:
            return
        if not self.turns:
            self.file.unlink(missing_ok=True)
            self.file = None
            return
        stamp = datetime.fromtimestamp(self.started).strftime("%Y-%m-%d_%H%M%S")
        sounds = self.sounds if self.sounds and self.sounds.is_dir() else None
        args = [a.replace("{start}", stamp).replace("{id}", self.id).replace("{name}", self.file.name)
                 .replace("{sounds}", str(sounds or "")) for a in self.hand_to]
        try:
            done = subprocess.run(args, input=self.file.read_bytes(), capture_output=True, timeout=HAND_TIMEOUT_S)
            detail = "" if done.returncode == 0 else (done.stderr.decode("utf-8", "replace").strip()[-300:] or f"code {done.returncode}")
        except (OSError, subprocess.TimeoutExpired) as e:
            detail = str(e)[:300] or type(e).__name__
        if detail:
            log.warning("conversation: its text was not handed on (%s); it stays in %s", detail, self.file)
            self.handed = {"ok": False, "detail": detail}
            return
        self.handed = {"ok": True}
        with_sounds = sounds is not None and any("{sounds}" in a for a in self.hand_to)
        log.info("conversation: its text handed on (%d turns)%s", len(self.turns), ", its sounds too" if with_sounds else "")
        if with_sounds:
            shutil.rmtree(sounds, ignore_errors=True)
            self.sounds = None
        if sounds is None or with_sounds:
            self.file.unlink(missing_ok=True)
            self.file = None

    def reference(self, who: str, wav: Path, said: str) -> tuple[Path, str]:
        """The recording a person's voice is cloned from: their longest turn so far up to REF_MAX_S (a short « yes »
        clones badly), kept in the conversation's folder."""
        seconds = max(0.0, (wav.stat().st_size - 44) / 32000)          # 16 kHz, mono, 16 bits
        have = self.refs.get(who)
        if have is None or (have[2] < seconds <= REF_MAX_S) or (have[2] > REF_MAX_S and seconds <= REF_MAX_S):
            kept = self.work / f"ref-{who}-{len(self.turns)}.wav"
            shutil.copyfile(wav, kept)
            self.refs[who] = (kept, said, seconds)
        return self.refs[who][0], self.refs[who][1]

    def speak(self, n: int, turn: dict, wav: Path):
        """The translation of turn `n` said, in the background: with the voice of the one who spoke (the other's only if
        they agreed, otherwise the neutral voice: nothing of their own voice is then kept, not even here). The page
        fetches it (`voice_of`)."""
        voice_name = "me" if turn["who"] == "me" else "other" if self.clone_other else "neutral"
        ref, ref_text = self.reference(turn["who"], wav, turn["said"]) if voice_name != "neutral" else (None, "")
        slot = self.voices[n] = {"done": threading.Event(), "file": self.work / f"voice-{n}.wav", "answer": None}
        turn["voice"] = n

        def run():
            slot["answer"] = self.voice.say(turn["translated"], turn["target"], voice_name, ref, ref_text, slot["file"])
            slot["done"].set()
        threading.Thread(target=run, daemon=True).start()

    def keep_sound(self, turn: dict, audio: bytes, kind: str):
        """The sound of a turn kept (`<n>-<who>.<ext>`), if the sounds are kept."""
        if not self.sounds:
            return
        self.sounds.mkdir(parents=True, exist_ok=True)
        name = f"{len(self.turns):03d}-{turn['who']}{kind if kind.startswith('.') else '.webm'}"
        (self.sounds / name).write_bytes(audio)
        turn["sound"] = name

    def context(self, target: str) -> list[str]:
        """The turns before, as they read in the `target` language (said in it, or translated into it)."""
        lines = []
        for t in self.turns[-CONTEXT_TURNS:]:
            text = t["said"] if t["language"] == target else t["translated"] if t["target"] == target else ""
            if text:
                lines.append(f"- {text}")
        return lines

    def write(self, turn: dict):
        if not self.file:
            return
        who = i18n.t("conv.you") if turn["who"] == "me" else i18n.t("conv.other")
        at = datetime.fromtimestamp(turn["at"]).strftime("%H:%M:%S")
        block = f"[{at}] {who} ({turn['language'] or '?'}) : {turn['said']}\n"
        if turn["translated"]:
            block += f"{' ' * (len(at) + 3)}→ ({turn['target']}) : {turn['translated']}\n"
        with self.file.open("a", encoding="utf-8") as f:
            f.write(block + "\n")


class Conversations:
    """The conversation of the page (one at a time)."""

    def __init__(self):
        self.current: Conversation | None = None
        self.lock = threading.Lock()

    def start(self, body: dict) -> Conversation:
        cfg = config.load()
        me, other = plain_language(str(body.get("me") or "")), plain_language(str(body.get("other") or ""))
        if not me or me == other:
            raise ConversationError(400, i18n.t("conv.err.languages"))
        ident = str(body.get("translator") or "") or None
        try:
            m = config.engine(cfg, "translators", "active_translator", ident)
        except config.ConfigError as e:
            raise ConversationError(400, str(e)) from None
        if (m.get("type") or "openai") == "none":
            raise ConversationError(400, i18n.t("conv.err.no_translator"))
        if estimation.pause_by_default(m) and body.get("spend_agreed") is not True:
            raise ConversationError(402, i18n.t("conv.err.paid", name=config.engine_name(m)))
        try:
            config.engine(cfg, "transcriptions", "active_transcription")
        except config.ConfigError as e:
            raise ConversationError(400, str(e)) from None
        conv = Conversation(me, other, m.get("id") or "", body.get("keep") is not False, Path(cfg["output_dir"]),
                            keep_sounds=body.get("keep_sounds") is True)
        conv.hand_to = hand_command(cfg)
        with self.lock:
            before, self.current = self.current, conv
        if before:
            self._close(before)
            self._dispose(before)
        # « auto »: the first, then the fallback; not the one of the card beside a local model
        chain = gpu.voices_beside(cfg, m, voices.chain(cfg, str(body.get("voice_engine") or "auto")))
        if body.get("voice") is True and chain:
            conv.clone_other = body.get("clone_other") is True       # their own voice only when asked: with their agreement
            conv.work = Path(tempfile.mkdtemp(prefix="dsd-conversation-"))
            conv.voice = voice.Voice(chain, conv.work)            # the model loads while the first turn is spoken
        if m.get("command") or m.get("supervision"):  # a local model started on demand takes a while: while they begin to speak
            threading.Thread(target=self._warm_up, args=(cfg, conv), daemon=True).start()
        idle_s = idle_minutes(cfg) * 60
        if idle_s:
            threading.Thread(target=self._watch, args=(conv, idle_s), daemon=True).start()
        return conv

    def _watch(self, conv: Conversation, idle_s: float):
        """The conversation ended by itself after `idle_s` without a turn (never under a turn nor a voice at work)."""
        while not conv.closing.wait(min(IDLE_LOOK_S, idle_s / 4)):
            if self.current is not conv:
                return
            if time.time() - conv.last >= idle_s and not (conv.voice is not None and conv.voice.busy):
                if self._close(conv, idle_s=idle_s):
                    log.info("conversation: ended by itself after %g min without a turn", idle_s / 60)
                    return

    def get(self, ident: str) -> Conversation:
        with self.lock:
            conv = self.current
        if conv is None or conv.id != ident or conv.ended:
            raise ConversationError(404, i18n.t("conv.err.unknown"))
        return conv

    def end(self, ident: str) -> Conversation:
        conv = self.get(ident)
        self._close(conv)
        return conv

    def _close(self, conv: Conversation, idle_s: float | None = None) -> bool:
        """The conversation ended: its translator and its voice stopped, its text handed on. With `idle_s`, only if
        still without a turn for that long (a turn may have ended while waiting for the lock). → ended now."""
        with conv.lock:
            if conv.ended or (idle_s is not None and time.time() - conv.last < idle_s):
                return False
            conv.ended = time.time()
            conv.ended_by = "idle" if idle_s is not None else ""
            if conv.translator is not None:
                self._finish(conv.translator)
                conv.translator = None
        conv.closing.set()
        if conv.voice is not None:                  # the graphics card freed; the sentences already said stay to fetch
            threading.Thread(target=conv.voice.stop, daemon=True).start()
        if conv.work is not None:                   # … for a short while: a service that never stops would keep them for good
            timer = threading.Timer(WORK_KEPT_S, self._dispose, args=(conv,))
            timer.daemon = True
            timer.start()
        conv.hand()
        return True

    @staticmethod
    def _finish(translator):
        try:
            translator.finish()
        except Exception:                          # noqa: BLE001 (a model that stops badly must not keep the page waiting)
            log.warning("conversation: the translator did not stop cleanly", exc_info=True)

    @staticmethod
    def _dispose(conv: Conversation):
        """The folder of a conversation's voice (the sentences said, the recordings they were cloned from) removed:
        WORK_KEPT_S after its end, or at once when another one starts."""
        if conv.work is not None:
            shutil.rmtree(conv.work, ignore_errors=True)

    def busy(self) -> bool:
        """A turn at work, or its voice (the service must not stop under it)."""
        conv = self.current
        return bool(conv and not conv.ended and (conv.lock.locked() or (conv.voice is not None and conv.voice.busy)))

    def voice_of(self, ident: str, n: int) -> Path:
        """The sentence said for turn `n` (a WAV), awaited while it is being said."""
        with self.lock:
            conv = self.current
        if conv is None or conv.id != ident:
            raise ConversationError(404, i18n.t("conv.err.unknown"))
        slot = conv.voices.get(n)
        if slot is None:
            raise ConversationError(404, i18n.t("conv.err.no_voice", detail="—"))
        slot["done"].wait(voice.SENTENCE_TIMEOUT_S + voice.READY_TIMEOUT_S)
        answer = slot["answer"] or {}
        if not answer.get("ok") or not slot["file"].is_file():
            raise ConversationError(404, i18n.t("conv.err.no_voice", detail=str(answer.get("error") or "timeout")[:300]))
        return slot["file"]

    # --- one turn ---
    def turn(self, ident: str, who: str, audio: bytes, kind: str = "") -> dict:
        """The sound of one turn (the page's recording, WebM/Opus or any sound ffmpeg reads) → {who, language, said,
        target, translated, at, seconds}; `said` empty when nothing was understood (the turn is then not kept)."""
        if who not in ("me", "other"):
            raise ConversationError(400, i18n.t("conv.err.who"))
        conv = self.get(ident)
        with conv.lock:
            if conv.ended:
                raise ConversationError(404, i18n.t("conv.err.unknown"))
            cfg = config.load()
            t0 = time.time()
            heard_wav = conv.work / "turn.wav" if conv.work else None       # for the voice: the person's own sound, this turn only
            try:
                said, heard = self._transcribe(cfg, conv, who, audio, kind, heard_wav)
                spoken = (conv.me if who == "me" else conv.other) or heard
                if who == "other" and not conv.other and heard and heard != conv.me:
                    conv.other = heard                     # "detected": learnt at the first turn of the other person
                target = conv.other if who == "me" else conv.me
                turn = {"who": who, "language": spoken, "said": said, "target": target or "", "translated": "", "at": t0,
                        "note": ""}
                if said and target and target != spoken:
                    turn["translated"] = self._translate(cfg, conv, said, target)
                elif said and not target:
                    turn["note"] = i18n.t("conv.other_unknown")
                turn["seconds"] = round(time.time() - t0, 1)
                if said:
                    conv.turns.append(turn)
                    conv.write(turn)
                    conv.keep_sound(turn, audio, kind)
                    if conv.voice is not None and turn["translated"] and heard_wav and heard_wav.is_file():
                        conv.speak(len(conv.turns), turn, heard_wav)
            finally:
                if heard_wav is not None:              # what the voice is cloned from was copied (`reference`): the turn itself goes
                    heard_wav.unlink(missing_ok=True)
            conv.last = time.time()
            return turn

    def trash_sounds(self, ident: str) -> dict:
        """The sounds kept of the conversation (ended or not) sent to the recycle bin, their folder with them; the .txt
        stays. → {trashed, count}; trashed False when the recycle bin is not available (the sounds then stay)."""
        with self.lock:
            conv = self.current
        if conv is None or conv.id != ident:
            raise ConversationError(404, i18n.t("conv.err.unknown"))
        count = conv.to_dict()["sounds_count"]
        if not count:
            return {"trashed": True, "count": 0}
        with conv.lock:
            trashed = muxing.to_trash(conv.sounds)
            if trashed:
                for t in conv.turns:
                    t.pop("sound", None)
        return {"trashed": trashed, "count": count}

    def _open_folder(self) -> Path | None:
        """The sounds of the conversation going on, if any: never counted nor thrown away under it."""
        conv = self.current
        return conv.sounds if conv and not conv.ended and conv.sounds else None

    def sounds_kept(self, output_dir: Path) -> dict:
        """The sounds kept by every conversation (Settings, Conversation) → {conversations, files, bytes, folder}."""
        folders = [d for d in sound_folders(output_dir) if d != self._open_folder()]
        files = [f for d in folders for f in d.iterdir()]
        return {"conversations": len(folders), "files": len(files), "bytes": sum(f.stat().st_size for f in files),
                "folder": str(Path(output_dir) / "Conversations").replace("\\", "/")}

    def trash_all_sounds(self, output_dir: Path) -> dict:
        """The sounds of every conversation to the recycle bin (the texts stay; the conversation going on is left alone)
        → {trashed, left}: the conversations whose sounds went, and those that stayed (no recycle bin)."""
        trashed = left = 0
        for d in sound_folders(output_dir):
            if d == self._open_folder():
                continue
            if muxing.to_trash(d):
                trashed += 1
            else:
                left += 1
        return {"trashed": trashed, "left": left}

    def _transcribe(self, cfg: dict, conv: Conversation, who: str, audio: bytes, kind: str, keep_wav: Path | None = None) -> tuple[str, str]:
        try:
            m = config.engine(cfg, "transcriptions", "active_transcription")
            key = config.resolve_key(m.get("key", ""))
        except config.ConfigError as e:
            raise ConversationError(503, str(e)) from None
        wanted = conv.me if who == "me" else conv.other
        asked = wanted if wanted and wanted != "fr" else None      # as the projects do (pipeline.prepare)
        with tempfile.TemporaryDirectory(prefix="dsd-conversation-") as tmp:
            raw = Path(tmp) / ("turn" + (kind if kind.startswith(".") else ".webm"))
            raw.write_bytes(audio)
            wav = Path(tmp) / "turn.wav"           # 16 kHz mono: what every transcription server reads
            done = subprocess.run([source.tool("ffmpeg"), "-loglevel", "error", "-y", *SOUND_ALONE, "-i", str(raw), "-ac", "1", "-ar", "16000", str(wav)],
                                  capture_output=True, text=True, encoding="utf-8", errors="replace")
            if done.returncode or not wav.is_file():
                raise ConversationError(400, i18n.t("conv.err.sound", detail=done.stderr.strip()[-200:]))
            if keep_wav is not None:
                shutil.copyfile(wav, keep_wav)
            try:
                if m.get("command"):
                    local_transcription.LocalServer.for_engine(m).ensure(lambda line: log.info("%s", line))
                r = transcription.transcribe(m["url"], wav, asked, timeout_s=TURN_TIMEOUT_S, key=key)
            except (transcription.TranscriptionError, local_transcription.LocalServerError) as e:
                raise ConversationError(503, str(e)) from None
        said = " ".join(str(r.get("text") or " ".join(str(w.get("word", "")) for w in r.get("words") or [])).split())
        heard = plain_language(r.get("language") or "") or language.detect(said)
        return said, heard

    def _translator(self, cfg: dict, conv: Conversation):
        """The translator of the conversation, ready: created at the first need, once."""
        with conv.translator_lock:
            if conv.translator is None:
                m = config.engine(cfg, "translators", "active_translator", conv.translator_id or None)
                translator = translation.create(m, lambda line: log.info("%s", line))
                translator.prepare()
                conv.translator = translator
                if conv.ended:                     # ended while a local model was starting: nobody else would stop it
                    self._finish(translator)
                    raise ConversationError(404, i18n.t("conv.err.unknown"))
            return conv.translator

    def _warm_up(self, cfg: dict, conv: Conversation):
        try:
            self._translator(cfg, conv)
        except (translation.TranslationError, config.ConfigError, OSError, ConversationError) as e:
            log.warning("conversation: the translator is not ready (%s); tried again at the first turn", e)

    def _translate(self, cfg: dict, conv: Conversation, said: str, target: str) -> str:
        try:
            translator = self._translator(cfg, conv)
            context = conv.context(target)
            request = (("Contexte (déjà en langue cible) :\n" + "\n".join(context) + "\n\n") if context else "") + f"À traduire :\n1. {said}"
            answer = translator.complete(SYSTEM.format(langue=language.name(target)), request)
        except (translation.TranslationError, config.ConfigError, OSError) as e:
            raise ConversationError(503, i18n.t("conv.err.translation", detail=str(e)[:300])) from None
        got = translation.parse_answer(answer, 1)
        return (got.get(1) or answer).strip()
