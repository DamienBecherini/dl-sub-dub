"""The translation of a listening (the Video calls and listening tab), one sentence at a time, as fast as possible.

With Claude Code (the subscription), one `claude` is kept open for the whole listening, in each direction, and each
sentence goes to it as a message of the same conversation: about 0.6 s a sentence with Sonnet, its first words in
0.4 s, against 1.5 to 1.8 s when `claude -p` is started again for each one (most of it is Claude Code starting;
measured on 25/11/2026). The conversation it keeps is the context of the next sentences. So that it does not grow
without end in a long call, a relief is started in the background after `ROTATE_TURNS` sentences, with the last
`RELIEF_CONTEXT` sentences and their translations as context; it takes over between two sentences, and the one before
is closed: no sentence waits for it. The same relief takes over when a `claude` stops or does not answer.

With another translator (a local model, an API), each sentence is a request of its own, with the `CONTEXT` sentences
before.
"""
import json
import logging
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from . import i18n, language, translation

log = logging.getLogger("subtitles.web")

ROTATE_TURNS = 40               # sentences a `claude` translates before its relief takes over
RELIEF_CONTEXT = 10             # sentences (with their translations) the relief is given
CONTEXT = 3                     # sentences before, for a translator asked once per sentence
SENTENCE_TIMEOUT_S = 20
START_TIMEOUT_S = 60
LIVE_MODEL = "sonnet"           # Claude Code in a listening: as good as Opus on these sentences, a little faster

SYSTEM = """Tu es un interprète pendant une visio ou une écoute. Les phrases arrivent une par une, transcrites automatiquement à la volée ; tu traduis chacune en {langue}.
Règles :
- La ligne numérotée en entrée donne exactement une ligne numérotée en sortie, avec le même numéro.
- Traduction naturelle et fidèle, registre de l'oral, sans rien ajouter ni retirer ; une phrase mal transcrite ou coupée se traduit au mieux de son sens.
- Les phrases d'avant (le contexte, et les messages précédents de cette conversation) servent au sens, aux noms et aux accords ; ne les reprends pas.
- Pas de commentaire, pas d'explication, pas de guillemets : uniquement « 1. texte »."""

WARM_UP = "Réponds seulement « 1. ok »."


def request(sentence: str, context: list[str] | None = None) -> str:
    return (("Contexte (déjà en langue cible) :\n" + "\n".join(context) + "\n\n") if context else "") + f"À traduire :\n1. {sentence}"


def answer_text(answer: str) -> str:
    return (translation.parse_answer(answer, 1).get(1) or answer).strip()


class KeptClaude:
    """One `claude -p` kept open, its messages in and out as JSON lines (stream-json): a sentence sent, its
    translation read as it is written (`on_text` with the text so far), the end given by its "result"."""

    def __init__(self, program: str | list, model: str, effort: str, system: str):
        self.folder = tempfile.mkdtemp(prefix="dsd-live-")
        instructions = Path(self.folder) / "instructions.txt"
        instructions.write_text(system, encoding="utf-8")
        command = [*([program] if isinstance(program, str) else program), "-p", "--safe-mode", "--tools", "", "--strict-mcp-config", "--no-session-persistence",
                   "--disable-slash-commands", "--model", model, "--effort", effort, "--input-format", "stream-json",
                   "--output-format", "stream-json", "--include-partial-messages", "--verbose",
                   "--system-prompt-file", str(instructions)]
        self.process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                        cwd=self.folder, env=translation._claude_code_env(),
                                        creationflags=translation._NO_WINDOW)
        self.turns = 0
        self.tokens_in = self.tokens_out = 0
        self.lock = threading.Lock()               # one sentence at a time
        self._got = threading.Condition()
        self._text = ""
        self._result: str | None = None
        self._error = ""
        threading.Thread(target=self._read, daemon=True, name="live-claude").start()

    def _read(self):
        for line in self.process.stdout:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            ev = d.get("event") or {}
            with self._got:
                if ev.get("type") == "content_block_delta" and (ev.get("delta") or {}).get("type") == "text_delta":
                    self._text += ev["delta"].get("text") or ""
                elif d.get("type") == "result":
                    if d.get("is_error"):
                        self._error = str(d.get("result") or d.get("subtype") or "?")[:300]
                    u = d.get("usage") or {}
                    self.tokens_in += sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
                    self.tokens_out += int(u.get("output_tokens") or 0)
                    self._result = str(d.get("result") or "")
                else:
                    continue
                self._got.notify_all()
        with self._got:
            self._error = self._error or "claude stopped"
            self._got.notify_all()

    def alive(self) -> bool:
        return self.process.poll() is None and not self._error

    def ask(self, text: str, on_text=None, timeout: float = SENTENCE_TIMEOUT_S) -> str:
        with self.lock:
            with self._got:
                self._text, self._result, self._error = "", None, ""
            message = {"type": "user", "message": {"role": "user", "content": text}}
            try:
                self.process.stdin.write((json.dumps(message, ensure_ascii=False) + "\n").encode("utf-8"))
                self.process.stdin.flush()
            except OSError as e:
                raise translation.TranslationError(i18n.t("err.claude_code_failed", detail=e)) from e
            end, shown = time.monotonic() + timeout, ""
            with self._got:
                while self._result is None and not self._error:
                    left = end - time.monotonic()
                    if left <= 0:
                        raise translation.TranslationError(i18n.t("err.claude_code_failed", detail="timeout"))
                    self._got.wait(left)
                    if on_text and self._text != shown:
                        shown = self._text
                        on_text(shown)
                if self._error:
                    raise translation.TranslationError(i18n.t("err.claude_code_failed", detail=self._error))
                self.turns += 1
                return self._result

    def close(self):
        try:
            self.process.stdin.close()
        except OSError:
            pass
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.kill()


class Direction:
    """The translation of one direction of a listening (into `target`): `translate(sentence, on_text)` → the
    translation; `on_text` gets it as it is written (Claude Code), or once (another translator)."""

    def __init__(self, m: dict, target: str):
        self.m = m
        self.target = target
        self.system = SYSTEM.format(langue=language.name(target))
        self.kind = m.get("type") or "openai"
        self.done: list[tuple[str, str]] = []      # (sentence, translation), the newest last
        self.lock = threading.Lock()
        self.closed = False
        self.tokens_in = self.tokens_out = 0
        self.current: KeptClaude | None = None
        self.relief: KeptClaude | None = None
        self.relief_ready = threading.Event()
        self.generation = 0                         # the relief asked last: an older one, ready late, is closed
        self.other = None                           # the translator asked once per sentence
        if self.kind == "claude_code":
            self.program = translation.claude_code_program(m)
            if not self.program:
                raise translation.TranslationError(i18n.t("err.claude_code_missing"))
            translation.create(m).prepare()          # signed in with a subscription, or refused (never an API billed)
            self.model = m.get("live_model") or LIVE_MODEL
            self.effort = m.get("live_effort") or "low"
            self._prepare_relief(first=True)
        else:
            self.other = translation.create(m, lambda line: log.info("%s", line))
            self.other.prepare()

    # --- Claude Code: the one at work, and its relief always ready ---
    def _prepare_relief(self, first: bool = False):
        """A new relief, given the last sentences as context; the relief before, not taken, is closed."""
        context = [f"{s} → {t}" for s, t in self.done[-RELIEF_CONTEXT:]]
        system = self.system + (("\n\nLa conversation jusqu'ici (phrase → traduction) :\n" + "\n".join(context)) if context else "")
        self.generation += 1
        generation = self.generation
        self.relief_ready.clear()
        old, self.relief = self.relief, None
        if old:
            threading.Thread(target=self._count_and_close, args=(old,), daemon=True).start()

        def start():
            try:
                k = KeptClaude(self.program, self.model, self.effort, system)
                k.ask(WARM_UP, timeout=START_TIMEOUT_S)          # its start paid now, not by a sentence
                k.turns = 0
            except Exception as e:                  # noqa: BLE001 (refused, not signed in: said at the next sentence)
                log.warning("live: a claude did not start: %s", e)
                k = None
            if self.closed or generation != self.generation:
                if k:
                    self._count_and_close(k)
                return
            self.relief = k
            self.relief_ready.set()
        threading.Thread(target=start, daemon=True, name="live-relief").start()
        if first:
            self.relief_ready.wait(START_TIMEOUT_S)

    def _take_relief(self):
        """The relief takes over (the one before closed), and a new relief is prepared."""
        self.relief_ready.wait(START_TIMEOUT_S)
        before, self.current, self.relief = self.current, self.relief, None
        if before:
            threading.Thread(target=self._count_and_close, args=(before,), daemon=True).start()
        if self.current is None:
            raise translation.TranslationError(i18n.t("err.claude_code_failed", detail="claude did not start"))
        self._prepare_relief()

    def _count_and_close(self, k: KeptClaude):
        self.tokens_in += k.tokens_in
        self.tokens_out += k.tokens_out
        k.close()

    def translate(self, sentence: str, on_text=lambda text: None) -> str:
        with self.lock:
            if self.kind != "claude_code":
                answer = self.other.complete(self.system, request(sentence, [t for _, t in self.done[-CONTEXT:]]))
                text = answer_text(answer)
                on_text(text)
            else:
                fresh = self.current is None or not self.current.alive()
                if fresh:
                    self._take_relief()
                shown = lambda so_far: on_text(answer_text(so_far))      # noqa: E731
                context = [t for _, t in self.done[-CONTEXT:]] if fresh and self.done else None
                try:
                    answer = self.current.ask(request(sentence, context), shown)
                except translation.TranslationError:        # stopped or silent: once more with the relief
                    self._take_relief()
                    answer = self.current.ask(request(sentence, [t for _, t in self.done[-CONTEXT:]]), shown)
                text = answer_text(answer)
                turns = self.current.turns
                if turns == ROTATE_TURNS - 3:
                    self.done.append((sentence, text))
                    self._prepare_relief()           # with the context of now, ready a few sentences later
                    return text
                if turns >= ROTATE_TURNS and self.relief_ready.is_set() and self.relief is not None:
                    self.done.append((sentence, text))
                    self._take_relief()              # between two sentences: nothing waits
                    return text
            self.done.append((sentence, text))
            return text

    def close(self):
        self.closed = True
        for k in (self.current, self.relief):
            if k:
                self._count_and_close(k)
        self.current = self.relief = None
        if self.other is not None:
            self.other.finish()
