"""The interpreter of a table (the Around the table tab): each sentence heard translated for you, as it is written, and what
you say translated for them.

One prompt a direction, short (a small local model reads it again at each sentence), with the sentences before and who
said them: the sense, the names, « du » or « ihr ». What helps between two given languages is in HINTS, not in the code.
A translator that can write its answer as it comes (`stream`: a server compatible with OpenAI, with the fields of its
entry, `extra`: what a given server needs, for instance to answer without thinking) is read as it writes; any other
translator of the settings gives its answer at once.
"""
import logging
import re
import threading

from . import language, translation

log = logging.getLogger("subtitles.web")

CONTEXT = 6                       # sentences before, with who said them
TIMEOUT_S = 30
MAX_TOKENS = 220
NO_SENSE = ("…", "...")           # what the model answers to words put together by mistake: without it, it made a sentence up (16/12/2026)

FOR_ME = """Tu es l'interprète de {moi}, à table avec des gens qui parlent {eux}. Les phrases arrivent une par une, transcrites automatiquement à la volée. Traduis en {langue} la dernière phrase, et elle seule.
Règles :
- Langue naturelle et parlée, fidèle, sans rien ajouter ni retirer. Une expression se rend par l'expression équivalente.
- La transcription se trompe parfois d'un mot : si un mot est absurde ici et qu'un mot qui sonne pareil va de soi, traduis le mot évident.
- La conversation d'avant sert au sens, aux noms et aux accords ; ne la reprends pas.{indices}
- Une suite de mots sans aucun sens, même avec des mots mal entendus : réponds seulement « … ». Une phrase coupée ou hésitante a un sens : traduis-la.
- Réponds par la traduction seule, sur une ligne : ni guillemets, ni nom, ni remarque, ni deuxième version."""
FOR_THEM = """Tu es l'interprète de {moi}, à table avec des gens qui parlent {eux}. Traduis en {langue} parlé et naturel ce que {moi} vient de dire.
Règles :
- Fidèle, sans rien ajouter ni retirer ; une phrase mal transcrite se traduit au mieux de son sens.
- La conversation d'avant sert au sens et aux noms ; ne la reprends pas.{indices}
- Réponds par la traduction seule, sur une ligne : ni guillemets, ni remarque."""

# (from, to) → what a small model gets wrong between the two
HINTS = {
    ("de", "fr"): ["Heures : « halb acht » = 7 h 30, « Viertel vor neun » = 8 h 45, « um halb » = à la demie."],
}
FAMILIAR = {                      # (to) → how people who know each other speak
    "fr": "On se tutoie.",
    "de": "On se tutoie : « du » à une personne (« tu » en français), « ihr » à plusieurs (« vous »), jamais « Sie ».",
}


def prompt(base: str, me: str, them: str, target: str, name: str, familiar: bool) -> str:
    source = them if target == me else me
    hints = HINTS.get((source, target), []) + ([FAMILIAR[target]] if familiar and target in FAMILIAR else [])
    who = name or f"une personne qui parle {language.name(me)}"
    return base.format(moi=who, eux=language.name(them), langue=language.name(target), indices="".join(f"\n- {h}" for h in hints))


def request(sentence: str, before: list[str]) -> str:
    return ("Conversation d'avant :\n" + "\n".join(before[-CONTEXT:]) + "\n\n" if before else "") + f"Dernière phrase :\n{sentence}"


def without_comment(line: str, sentence: str) -> str:
    """The translation in an answer that first discusses the sentence, NO_SENSE if there is none. A small model does it
    when a word was misheard, whatever the instructions say (seen on 16 and 17/12/2026: « rüngend » → « rührend » : Tu
    es touchant. / « Das ist das grässlichste erlauben » — absurde […] Traduisons : « C'est le truc le plus horrible. »).
    It is told by what it quotes: words of the sentence itself, which a translation does not have."""
    quoted = re.match(r"[«\"“„]\s*([^»\"”“]+?)\s*[»\"”“]\s*([—–→:-])", line)
    if not quoted:
        return line
    words = re.findall(r"\w+", quoted[1].lower())
    if not words or not set(words) <= set(re.findall(r"\w+", sentence.lower())):
        return line
    after = re.search(r".*\s:\s*(\S.*)$", line[quoted.end(1):], re.S)
    found = after[1].strip(" «»\"“”„") if after else ""
    return found if found and found.lower().strip(" .!?…") not in sentence.lower() else NO_SENSE[0]


def cleaned(answer: str, sentence: str = "") -> str:
    """The translation alone: its first line, without the quotes or the « 1. » some models put around it, nor what they
    say of the `sentence`."""
    text = re.sub(r"<think>.*?(</think>|$)", "", answer, flags=re.S).strip()
    line = text.split("\n")[0].strip()
    line = re.sub(r"^1[.)]\s+", "", line)
    line = without_comment(line, sentence)
    return line[1:-1].strip() if len(line) > 2 and line[0] + line[-1] in ("«»", '""', "“”", "„“") else line


class Interpreter:
    """`to_me(sentence, before, on_text)` and `to_them(…)` → the translation; `on_text` gets it as it is written.
    `before`: the sentences before, « Name : what was said »."""

    def __init__(self, engine: dict, me: str, them: str, name: str = "", familiar: bool = True):
        self.for_me = prompt(FOR_ME, me, them, me, name, familiar)
        self.for_them = prompt(FOR_THEM, me, them, them, name, familiar)
        self.translator = translation.create(engine, lambda line: log.info("%s", line))
        self.streams = hasattr(self.translator, "stream")  # it writes its answer as it comes: shown as it is written
        self.lock = threading.Lock()                       # one sentence at a time: a local model does one

    def prepare(self):
        """The server started if its entry says how, the translator answering, and a first sentence (the first one is
        slow: the instructions read, the card woken up)."""
        self.translator.prepare()
        self._ask(self.for_me, request("Hallo.", []), lambda text: None)

    def to_me(self, sentence: str, before: list[str], on_text=lambda text: None) -> str:
        return self._ask(self.for_me, request(sentence, before), on_text, sentence)

    def to_them(self, sentence: str, before: list[str], on_text=lambda text: None) -> str:
        return self._ask(self.for_them, request(sentence, before), on_text, sentence)

    def _ask(self, system: str, text: str, on_text, sentence: str = "") -> str:
        with self.lock:
            if not self.streams:
                answer = cleaned(self.translator.complete(system, text), sentence)
                on_text(answer)
                return answer
            said = ""
            for piece in self.translator.stream(system, text, max_tokens=MAX_TOKENS, temperature=0, timeout=TIMEOUT_S):
                said += piece
                if "\n" in said.strip():                    # a second line is a comment: not waited for
                    break
                on_text(cleaned(said, sentence))
            return cleaned(said, sentence)

    def close(self):
        """The model stopped if it was started here: it holds most of the graphics card."""
        try:
            self.translator.finish()
        except Exception:                                  # noqa: BLE001 (a server that stops badly must not keep the page waiting)
            log.warning("table: the translator did not stop cleanly", exc_info=True)
