"""The engines of a tab measured on this machine, as the tab runs them: the answer the advice cannot give ("computed,
never tried").

    python -m subtitles.setup --measure [videos|conversation|live|table]

Nothing of the user is needed, no microphone, no video: the voice says a sentence, the transcription listens to that
sentence, the translator translates a few written ones. In a live tab the model of the translation stays loaded
meanwhile, as in a real use, so the memory of the card read at its highest is the one that matters: whether the set
fits. The videos work one step at a time (advice.ONE_AT_A_TIME): the translation is measured first and the card given
back as a project does before its dubbing (gpu.free), then the engine that dubs says the sentence; with the setting
"Translation model and dubbing together", they are measured together like the others.

It takes a minute or two and loads the card: not while a project or a listening runs. A paid translator is asked a few
short sentences (well under a cent). The card is watched (heat.py): near its limit, the measure stops."""
import re
import shutil
import statistics
import tempfile
import threading
import time
from pathlib import Path

from . import advice, config, gpu, heat, i18n, local_transcription, transcription, translation, voice, voices

# What is translated: short sentences of a table, in the two languages most asked for. Fixed, so that two machines
# (and two models) are compared on the same thing.
SENTENCES = {
    "de": ["Guten Abend, schön, dass ihr da seid.", "Wir fahren morgen früh zu meinen Eltern.", "Möchtest du noch ein Stück Kuchen?",
           "Das Wetter soll am Wochenende besser werden.", "Kannst du mir bitte das Salz geben?"],
    "en": ["Good evening, it is nice to see you all.", "We are driving to my parents tomorrow morning.", "Would you like another piece of cake?",
           "The weather should be better this weekend.", "Could you pass me the salt, please?"],
}
SYSTEM = "Translate what the user says into {language}. Answer with the translation only, nothing else."
SPARE_MIB = advice.known()["margin_mib"]


class MeasureError(Exception):
    pass


class Card:
    """The memory and the heat of the card at their highest while the measure runs; `hot` once it must stop."""

    def __init__(self):
        self.peak = self.total = self.hottest = 0
        self.margin: int | None = None
        self.hot = threading.Event()
        self._end = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True, name="measure-card")

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._end.set()
        self._thread.join(timeout=15)

    def _run(self):
        while not self._end.is_set():
            m, h = gpu.read_memory(), heat.read()
            if m:
                self.peak, self.total = max(self.peak, m[0]), m[1]
            if h:
                self.hottest = max(self.hottest, h[0])
                self.margin = h[1] if self.margin is None else min(self.margin, h[1])
                if heat.near(h):                        # at the first reading near the limit: a measure has nothing to hold on for
                    self.hot.set()
            self._end.wait(1)

    def result(self) -> dict:
        fits = None if not self.total else self.peak + SPARE_MIB <= self.total
        return {"peak_mib": self.peak, "total_mib": self.total, "hottest_c": self.hottest, "margin_c": self.margin, "fits": fits}


def _engine(cfg: dict, list_key: str, active_key: str, tab: str, field: str) -> dict | None:
    try:
        return config.engine(cfg, list_key, active_key, (cfg.get(tab) or {}).get(field) or None)
    except config.ConfigError:
        return None


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


NO_CARD = "no graphics card"                 # what voice_worker says of an engine made for the card, without one
WHY = {"dub_on_processor": "measure.dub_on_processor"}     # a measure not made, and why (`why` of a result) → what is said


def _voice(cfg: dict, tab: str, folder: Path, language: str) -> dict | None:
    chain = voices.of_tab(cfg, tab)
    if not chain:
        return None
    r = voice.test(chain[0], folder, language)
    said = voice.TEST_TEXT.get(language, voice.TEST_TEXT["en"])
    detail = str(r.get("detail") or "")[:300]
    # The measure makes the engine speak as a live tab does, where an engine made for the card refuses to run without
    # one. A dubbing is not live: it runs on the processor too, slowly. Said as it is, not as a failure.
    why = {"why": "dub_on_processor"} if tab == "videos" and not r["ok"] and NO_CARD in detail else {}
    return {"name": chain[0]["name"], "ok": r["ok"], "detail": detail, "loaded_s": r.get("loaded_s"),
            "sentence_s": r.get("sentence_s"), "said": said, "file": str(folder / "sentence.wav"), **why}


def _transcription(cfg: dict, tab: str, wav: Path, said: str, language: str, log) -> dict | None:
    m = _engine(cfg, "transcriptions", "active_transcription", tab, "transcription")
    if not m:
        return None
    out = {"name": config.engine_name(m), "ok": False, "detail": ""}
    try:
        t0 = time.time()
        if m.get("command"):
            local_transcription.LocalServer.for_engine(m).ensure(log)
        out["loaded_s"] = round(time.time() - t0, 1)
        t0 = time.time()
        heard = transcription.transcribe(m["url"], wav, language, timeout_s=120, key=config.resolve_key(m.get("key") or ""))
        out["sentence_s"] = round(time.time() - t0, 2)
        got, wanted = _words(" ".join(w["word"] for w in heard["words"])), _words(said)
        out.update(ok=True, heard=" ".join(got), words_right=sum(1 for w in wanted if w in got), words=len(wanted))
    except (transcription.TranscriptionError, local_transcription.LocalServerError, config.ConfigError, OSError) as e:
        out["detail"] = str(e)[:300]
    return out


def _translation(tr, name: str, source: str, target: str, card: Card) -> dict:
    out = {"name": name, "ok": False, "detail": "", "samples": []}
    times = []
    try:
        for sentence in SENTENCES[source]:
            if card.hot.is_set():
                raise MeasureError(i18n.t("measure.err.hot"))
            t0 = time.time()
            answer = tr.complete(SYSTEM.format(language=i18n.text_in("en", f"lang.{target}")), sentence)
            times.append(time.time() - t0)
            out["samples"].append([sentence, answer.strip()[:200]])
        out.update(ok=True, sentence_s=round(statistics.median(times), 2), slowest_s=round(max(times), 2))
    except (translation.TranslationError, MeasureError) as e:
        out["detail"] = str(e)[:300]
    return out


def together(cfg: dict, tab: str) -> bool:
    """The engines of this tab are loaded at the same time: every live tab, and the videos once the settings say the
    translation model and the dubbing fit together."""
    return tab not in advice.ONE_AT_A_TIME or gpu.sharing(cfg) == "together"


def measure(cfg: dict, tab: str = "table", log=print) -> dict:
    """{tab, together, translation, voice, transcription, card}: each engine of the tab, None when the tab has none.
    `together` False: one step at a time, the translation then has `freed` (the card was given back before the voice)."""
    target = (cfg.get("target_languages") or ["fr"])[0]
    source = "en" if target == "de" else "de"           # what is translated: German, or English for who reads German
    spoken = "fr" if target == "en" else "en"           # what the voice says and the transcription hears (the voice test has these two)
    folder = Path(tempfile.mkdtemp(prefix="dsd-measure-"))
    m = _engine(cfg, "translators", "active_translator", tab, "translator")
    tr = None
    at_once = together(cfg, tab)
    result = {"tab": tab, "together": at_once, "translation": None, "voice": None, "transcription": None}

    def translated() -> dict:
        return {**_translation(tr, name, source, target, card), "loaded_s": loaded}

    try:
        with Card() as card:
            if m and m.get("type") != "none":
                name = config.engine_name(m)
                try:
                    tr = translation.create(m, log)
                    t0 = time.time()
                    tr.prepare()
                    loaded = round(time.time() - t0, 1)
                except (translation.TranslationError, config.ConfigError) as e:
                    result["translation"] = {"name": name, "ok": False, "detail": str(e)[:300], "samples": []}
                    tr = None
            if tr is not None and not at_once:          # the videos: the translation, then the card given back as before a dubbing
                result["translation"] = translated()
                tr.finish()
                tr = None
                result["translation"]["freed"] = gpu.free(cfg, m, log)
            # The voice and the transcription: beside the model of the translation in a live tab, after it otherwise.
            result["voice"] = _voice(cfg, tab, folder, spoken)
            v = result["voice"]
            if v and v["ok"]:
                result["transcription"] = _transcription(cfg, tab, Path(v["file"]), v["said"], spoken, log)
            if tr is not None:
                result["translation"] = translated()
            time.sleep(1.5)                             # the last reading of the card with everything still loaded
        result["card"] = card.result()
    finally:
        if tr is not None:
            tr.finish()
        if not at_once:
            gpu.restore(cfg, log)                       # what `free_gpu` of the settings stopped is started again
        shutil.rmtree(folder, ignore_errors=True)
    if result["voice"]:
        result["voice"].pop("file", None)
    return result


def _line(role: str, r: dict | None) -> list[str]:
    t = i18n.t
    label, colon = i18n.label("setup.role.", role), i18n.colon()
    if r is None:
        return [f"  {label}{colon}{t('setup.why.none')}"]
    if not r["ok"] and r.get("why") in WHY:
        return [f"  {label}{colon}{r['name']} · {t(WHY[r['why']])}"]
    if not r["ok"]:
        return [f"  {label}{colon}{r['name']} · {t('measure.failed')}{colon}{r['detail']}"]
    parts = [r["name"]]
    if r.get("loaded_s") is not None:
        parts.append(t("measure.loaded", s=i18n.number(r["loaded_s"])))
    if r.get("sentence_s") is not None:
        # the voice says one sentence, its first: slower than the next ones (its model of the language loads with it)
        parts.append(t("measure.first_sentence" if role == "voice" else "measure.sentence", s=i18n.number(r["sentence_s"], 2)))
    if "words" in r:
        parts.append(t("measure.heard", right=r["words_right"], n=r["words"]))
    if r.get("freed") is False:
        parts.append(t("measure.not_freed"))
    return [f"  {label}{colon}{' · '.join(parts)}"] + [f"      {a}  →  {b}" for a, b in r.get("samples", [])[:2]]


def text(r: dict) -> str:
    t = i18n.t
    lines = [t("measure.title" if r.get("together", True) else "measure.title_in_turn", tab=i18n.label("setup.tab.", r["tab"]))]
    for role in ("transcription", "translation", "voice"):
        lines += _line(role, r[role])
    card = r["card"]
    if card["total_mib"]:
        verdict = t("measure.fits") if card["fits"] else t("measure.too_tight")
        lines.append("  " + t("measure.card", peak=i18n.gb(card["peak_mib"]), total=i18n.gb(card["total_mib"])) + i18n.colon() + verdict)
        if card["margin_c"] is not None:
            lines.append("  " + t("measure.heat", temp=card["hottest_c"], margin=card["margin_c"]))
    else:
        lines.append("  " + t("measure.no_card"))
    return "\n".join(lines)
