"""The voice engines (Settings › Engines › Voice): the programs that say a text with a voice, and who does what.

`voices`, a list like the translators: {id, type, name, command, wsl, …}, each type with its own fields:
- "omnivoice": clones a voice and fits it to the length of each subtitle, on the graphics card: `model` (a Hugging Face
  id or a folder), `device`, `steps` (a dubbing, 32), `conversation_steps` (a sentence of the Conversation, 16);
- "pocket": Pocket TTS, clones a voice on the processor, 7 languages: `neutral_voice` (a voice of kyutai/tts-voices).

Who does what: `[dubbing] engine` (an OmniVoice: the only one that fits a voice to a duration; "" = no dubbing),
`[conversation] voice_engine` and `voice_fallback` (the voice of the Conversation, then the one when the first cannot).

Settings written before this list: the engines are drawn from the `[dubbing]` table (its command, model, steps, device,
wsl: OmniVoice, and Pocket TTS in the same environment), the roles from `[dubbing] enabled`. Once the list is saved,
the `[dubbing]` table takes its command, model, steps, device and wsl from the engine of the dubbing (`apply`), so the
dubbing reads them where it always did."""

TYPES = ("omnivoice", "pocket")
LABELS = {"omnivoice": "OmniVoice", "pocket": "Pocket TTS"}
POCKET_NEUTRAL = "alba-mackenna/casual"          # a voice of Kyutai's own (kyutai/tts-voices), the same every time
POCKET_LANGUAGES = ("en", "fr", "de", "es", "it", "pt", "nl")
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
    return {"dubbing": dub if e and e["type"] == "omnivoice" else "",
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


def apply(cfg: dict) -> dict:
    """The [dubbing] table from the engine of the dubbing, once the list is saved (see the module)."""
    if not saved(cfg):
        return cfg
    d = cfg.setdefault("dubbing", {})
    e = get(cfg, roles(cfg)["dubbing"])
    d["enabled"] = bool(e)
    if e:
        d.update(command=e["command"], wsl=e["wsl"], model=e["model"], device=e["device"], steps=e["steps"])
    return cfg


def with_engines(cfg: dict) -> dict:
    """The settings for the page: the list (drawn from [dubbing] if never saved) and who does what, always given."""
    cfg = dict(cfg)
    cfg["voices"] = engines(cfg)
    r = roles(cfg)
    cfg["dubbing"] = {**(cfg.get("dubbing") or {}), "engine": r["dubbing"]}
    cfg["conversation"] = {**(cfg.get("conversation") or {}), "voice_engine": r["conversation"], "voice_fallback": r["fallback"]}
    return cfg
