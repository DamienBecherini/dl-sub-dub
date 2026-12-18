"""The voice engines (Settings › Engines › Voice): the programs that say a text with a voice, and who does what.

`voices`, a list like the translators: {id, type, name, command, wsl, …}, each type with its own fields:
- "omnivoice": clones a voice and fits it to the length of each subtitle, on the graphics card: `model` (a Hugging Face
  id or a folder), `device`, `steps` (a dubbing, 32), `conversation_steps` (a sentence of the Conversation, 16);
- "pocket": Pocket TTS, clones a voice on the processor, 7 languages: `neutral_voice` (a voice of kyutai/tts-voices).

Who does what: `[dubbing] engine` (one of the types of DUBS; "" = no dubbing),
`[conversation] voice_engine` and `voice_fallback` (the voice of the Conversation, then the one when the first cannot).

Settings written before this list: the engines are drawn from the `[dubbing]` table (its command, model, steps, device,
wsl: OmniVoice, and Pocket TTS in the same environment), the roles from `[dubbing] enabled`. Once the list is saved,
the `[dubbing]` table takes its command, model, steps, device and wsl from the engine of the dubbing (`apply`), so the
dubbing reads them where it always did."""

TYPES = ("omnivoice", "pocket")
LABELS = {"omnivoice": "OmniVoice", "pocket": "Pocket TTS"}
ON_CARD = ("omnivoice",)                        # the types made for the graphics card (the others: for the processor)
DUBS = ("omnivoice", "pocket")                  # the types that can dub a video: each has its adapter in dubbing_voices.py
WITHOUT_MODEL = ("pocket",)                     # the types whose model is not a setting (it comes with their package)
POCKET_NEUTRAL = "alba-mackenna/casual"          # a voice of Kyutai's own (kyutai/tts-voices), the same every time
POCKET_LANGUAGES = ("en", "fr", "de", "es", "it", "pt", "nl")
SPEAKS = {"pocket": POCKET_LANGUAGES}            # the types that speak some languages only (the others: any)
CONVERSATION_STEPS = 16                         # half the steps of a dubbing: a sentence in under a second, still clear


def clean(v: dict) -> dict:
    """An engine with every field of its type, its defaults filled."""
    kind = v.get("type") if v.get("type") in TYPES else "omnivoice"
    e = {"id": str(v.get("id") or kind), "type": kind, "name": str(v.get("name") or v.get("id") or kind),
         "command": [str(x) for x in (v.get("command") or [])], "wsl": bool(v.get("wsl"))}
    if kind == "omnivoice":
        e.update(model=str(v.get("model") or "k2-fsa/OmniVoice"), device=str(v.get("device") or "auto"),
                 steps=int(v.get("steps") or 32), conversation_steps=int(v.get("conversation_steps") or CONVERSATION_STEPS))
    else:
        e.update(neutral_voice=str(v.get("neutral_voice") or POCKET_NEUTRAL))
    return e


def saved(cfg: dict) -> bool:
    """The list was saved (Settings › Engines › Voice), not drawn from the [dubbing] table."""
    return isinstance(cfg.get("voices"), list)


def engines(cfg: dict) -> list[dict]:
    if saved(cfg):
        return [clean(v) for v in cfg["voices"] if isinstance(v, dict)]
    d = cfg.get("dubbing") or {}
    same = {"command": d.get("command") or ["python"], "wsl": d.get("wsl")}
    return [clean({"id": "omnivoice", "type": "omnivoice", "name": "OmniVoice", **same, "model": d.get("model"),
                    "device": d.get("device"), "steps": d.get("steps")}),
            clean({"id": "pocket", "type": "pocket", "name": "Pocket TTS", **same})]


def get(cfg: dict, ident: str) -> dict | None:
    return next((e for e in engines(cfg) if ident and e["id"] == ident), None)


def roles(cfg: dict) -> dict:
    """{dubbing, conversation, fallback}: the id of each engine, "" for none (an id that no engine has: none)."""
    d, c = cfg.get("dubbing") or {}, cfg.get("conversation") or {}
    on = bool(d.get("enabled"))                     # before the list: the dubbing set up, its environment for both
    dub = d.get("engine") if "engine" in d else ("omnivoice" if on else "")
    first = c.get("voice_engine") if "voice_engine" in c else ("omnivoice" if on else "")
    second = c.get("voice_fallback") if "voice_fallback" in c else ("pocket" if on else "")
    e = get(cfg, dub)
    return {"dubbing": dub if e and e["type"] in DUBS else "",
            "conversation": first if get(cfg, first) else "",
            "fallback": second if get(cfg, second) and second != first else ""}


def chain(cfg: dict, choice: str = "auto") -> list[dict]:
    """The engines of the Conversation, in order: the first, then the one when it cannot; `choice` an id: that one alone
    (one of the two)."""
    r = roles(cfg)
    ids = [x for x in (r["conversation"], r["fallback"]) if x]
    if choice and choice != "auto":
        ids = [x for x in ids if x == choice]
    return [e for e in (get(cfg, x) for x in ids) if e and e["command"]]


def on_card(e: dict) -> bool:
    """This engine takes the graphics card now (beside a local translation model, it is the one that may not fit):
    one made for the card, unless its `device` sends it to the processor."""
    return e["type"] in ON_CARD and e.get("device") != "cpu"


def table_chain(cfg: dict) -> list[dict]:
    """The voice of the table: the one of its settings, otherwise one on the processor (the translation takes the
    card), otherwise the Conversation's."""
    wanted = get(cfg, (cfg.get("table") or {}).get("voice_engine") or "")
    on_processor = [e for e in engines(cfg) if e["type"] not in ON_CARD and e["command"]] if saved(cfg) else []     # made for it: fast there
    return [wanted] if wanted and wanted["command"] else on_processor[:1] or chain(cfg)


def dubbing_chain(cfg: dict) -> list[dict]:
    """The engine that dubs the videos, alone; none when the dubbing is not set up."""
    d = cfg.get("dubbing") or {}
    e = get(cfg, roles(cfg)["dubbing"])
    return [e] if e and e["command"] and (saved(cfg) or (d.get("command") and d.get("model"))) else []


CHAINS = {"videos": dubbing_chain, "table": table_chain}       # the voices of a tab, in order; the other tabs: the Conversation's


def of_tab(cfg: dict, tab: str) -> list[dict]:
    return CHAINS.get(tab, chain)(cfg)


def apply(cfg: dict) -> dict:
    """The [dubbing] table from the engine of the dubbing, once the list is saved (see the module)."""
    if not saved(cfg):
        return cfg
    d = cfg.setdefault("dubbing", {})
    e = get(cfg, roles(cfg)["dubbing"])
    d["enabled"] = bool(e)
    if e:
        _fill(d, e)
    return cfg


def _fill(d: dict, e: dict):
    """A [dubbing] table takes what the dubbing program needs of a voice engine."""
    d.update(command=e["command"], wsl=e["wsl"], type=e["type"], model=e.get("model", ""), device=e.get("device", "auto"),
             steps=e.get("steps", 0), neutral_voice=e.get("neutral_voice", ""))


def dubbers(cfg: dict) -> list[dict]:
    """The engines of the list that can dub a video: what a project chooses from."""
    return [e for e in engines(cfg) if e["type"] in DUBS]


def with_dubbing(cfg: dict, ident: str) -> dict:
    """The settings as a project sees them that chose its own engine for the dubbing (`dub_engine`): the [dubbing]
    table taken from that engine, the rest shared; `cfg` itself is not changed. An id no engine able to dub has ("",
    or an engine deleted since) leaves the engine of the settings."""
    e = next((x for x in dubbers(cfg) if ident and x["id"] == ident), None)
    if e is None:
        return cfg
    d = {**(cfg.get("dubbing") or {}), "enabled": True, "engine": e["id"]}
    _fill(d, e)
    return {**cfg, "dubbing": d}


def with_engines(cfg: dict) -> dict:
    """The settings for the page: the list (drawn from [dubbing] if never saved) and who does what, always given."""
    cfg = dict(cfg)
    cfg["voices"] = engines(cfg)
    r = roles(cfg)
    cfg["dubbing"] = {**(cfg.get("dubbing") or {}), "engine": r["dubbing"]}
    cfg["conversation"] = {**(cfg.get("conversation") or {}), "voice_engine": r["conversation"], "voice_fallback": r["fallback"]}
    return cfg
