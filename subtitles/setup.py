"""What this machine could run, what is set up and what is missing: the answer to "what do I install here?".

    python -m subtitles.setup [--json] [--commercial] [--offline]
    python -m subtitles.setup --measure [videos|conversation|live|table]     the engines of a tab, measured together (measure.py)
    python -m subtitles.setup --install <model> [--yes]                      a small model installed (bricks.py); without --yes, only what it would do

Three things, each read only:
- the machine (machine.py) and the models advised for it, use by use (advice.py, models.toml);
- the model servers already answering on this machine (the `servers` of models.toml: llama.cpp, PolyStrata, Ollama,
  LM Studio, a transcription server), so that one already there is used rather than installed again;
- tab by tab, what the settings have and whether it answers.

`--commercial`: no model whose licence forbids a commercial use. `--offline`: nothing that needs the internet.
`--json`: the same as data, for the Settings page and for an agent."""
import argparse
import http.client
import json
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import Future, ThreadPoolExecutor

from . import advice, config, i18n, live_audio, machine, programs, translation, voices

# What each tab uses. "sound": the sound of this computer taken by the service itself (the Conversation takes the
# microphone of the browser: it needs none of it).
TABS = {"videos": ("transcription", "translation", "voice"), "conversation": ("transcription", "translation", "voice"),
        "live": ("sound", "transcription", "translation", "voice"), "table": ("sound", "transcription", "translation", "speakers", "voice")}
OPTIONAL = ("voice", "speakers")                        # a tab works without them
UNTRANSLATED = ("videos",)                              # works with no translator chosen: the subtitles in the language spoken
NO_SOUND = {"table": "setup.why.no_sound_table"}        # which optional dependency is missing; the others: "live"
# The engines of the settings, by what they do: (their list, the key of the one in use). A server found on this machine
# (models.toml) is one of them, by its `role`.
ENGINES = {"transcription": ("transcriptions", "active_transcription"), "translation": ("translators", "active_translator")}
PROBE_S = 1.5


def _answer(url: str, timeout: float = PROBE_S):
    """What a local address answers: its JSON, {} for any other answer (a refusal too: something listens), None for
    nothing."""
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            body = r.read(200_000)
    except (urllib.error.HTTPError, http.client.HTTPException):
        return {}
    except (urllib.error.URLError, OSError, ValueError):
        return None
    try:
        d = json.loads(body or b"{}")
    except ValueError:
        return {}
    return d if isinstance(d, dict) else {}


class Asked:
    """`_answer`, each address asked once however many tabs name it: the first one to ask does, the others wait for its
    answer. With the tabs looked at together (`state`), a server of the network that is switched off costs one wait,
    not one a tab."""

    def __init__(self):
        self._lock = threading.Lock()
        self._answers: dict[str, Future] = {}

    def __call__(self, url: str):
        with self._lock:
            answer = self._answers.get(url)
            mine = answer is None
            if mine:
                answer = self._answers[url] = Future()
        if mine:
            try:
                answer.set_result(_answer(url))
            except BaseException as e:                  # noqa: BLE001 (given to those who wait, then raised here)
                answer.set_exception(e)
                raise
        return answer.result()


def _port(url: str) -> tuple[str, int | None]:
    u = urllib.parse.urlsplit(url or "")
    return ("127.0.0.1" if u.hostname in ("localhost", "::1") else u.hostname or ""), u.port


def servers(cfg: dict, ask=None) -> list[dict]:
    """The known servers that answer now → [{id, name, role, url, models, used}]. `used`: the settings already have an
    engine at this address. A server whose role has no engine in the settings is not looked for."""
    ask = ask or Asked()
    known = [s for s in advice.known().get("servers") or [] if s["role"] in ENGINES]
    mine = {role: cfg.get(listed) or [] for role, (listed, _) in ENGINES.items()}
    with ThreadPoolExecutor(max_workers=len(known) or 1) as pool:
        answers = list(pool.map(lambda s: ask(s["url"] + s["probe"]), known))
    out = []
    for s, d in zip(known, answers):
        if d is None:
            continue
        models = [str(m.get("id")) for m in d.get("data") or [] if isinstance(m, dict) and m.get("id")]
        out.append({"id": s["id"], "name": s["name"], "role": s["role"], "url": s["url"], "models": models[:20],
                    "used": any(_port(m.get("url")) == _port(s["url"]) for m in mine[s["role"]])})
    return out


def _program(command) -> bool:
    return bool(command) and bool(programs.which(str(command[0])))


def _engine(cfg: dict, role: str, tab: str, field: str):
    """The engine of this role the tab uses: its own (`field` of its settings), otherwise the one in use."""
    try:
        return config.engine(cfg, *ENGINES[role], (cfg.get(tab) or {}).get(field) or None)
    except config.ConfigError:
        return None


# Each check: (settings, tab, ask) → (ready, name, why). `ask`: what an address answers (Asked).
def _sound(cfg: dict, tab: str, ask) -> tuple[bool, str, str]:
    ok = live_audio.available()
    return ok, "", "" if ok else NO_SOUND.get(tab, "setup.why.no_sound")


def _transcription(cfg: dict, tab: str, ask) -> tuple[bool, str, str]:
    m = _engine(cfg, "transcription", tab, "transcription")
    if not m:
        return False, "", "setup.why.none"
    name = config.engine_name(m)
    if m.get("command"):
        return (True, name, "setup.why.on_demand") if _program(m["command"]) else (False, name, "setup.why.no_program")
    return (True, name, "") if ask(m["url"].rstrip("/") + "/health") is not None else (False, name, "setup.why.no_answer")


def _claude(m: dict, ask) -> str:
    try:
        return "" if config.resolve_key(m.get("key") or "") else "setup.why.no_key"
    except config.ConfigError:
        return "setup.why.no_key"


def _openai(m: dict, ask) -> str:
    if m.get("command"):
        return "setup.why.on_demand" if _program(m["command"]) else "setup.why.no_program"
    if m.get("supervision"):
        return "setup.why.on_demand"
    return "" if ask(m["url"].rstrip("/") + "/v1/models") is not None else "setup.why.no_answer"


# Why a translator of each type is not ready ("": it is; on_demand: started when needed).
TRANSLATORS = {"none": lambda m, ask: "setup.why.no_translation", "claude": _claude, "openai": _openai,
               "claude_code": lambda m, ask: "" if translation.claude_code_program(m) else "setup.why.no_program"}


def _translation(cfg: dict, tab: str, ask) -> tuple[bool, str, str]:
    m = _engine(cfg, "translation", tab, "translator")
    if not m:
        return False, "", "setup.why.none"
    kind = m.get("type") or "openai"
    why = TRANSLATORS.get(kind, _openai)(m, ask)
    if kind == "none":
        return tab in UNTRANSLATED, "", why
    return why in ("", "setup.why.on_demand"), config.engine_name(m), why


def _voice(cfg: dict, tab: str, ask) -> tuple[bool, str, str]:
    chain = voices.of_tab(cfg, tab)
    if not chain:
        return False, "", "setup.why.none"
    return (True, chain[0]["name"], "") if _program(chain[0]["command"]) else (False, chain[0]["name"], "setup.why.no_program")


def _speakers(cfg: dict, tab: str, ask) -> tuple[bool, str, str]:
    s = (cfg.get("table") or {}).get("speakers") or {}
    if not (s.get("command") and s.get("model")):
        return False, "", "setup.why.none"
    return (True, "", "") if _program(s["command"]) else (False, "", "setup.why.no_program")


CHECKS = {"sound": _sound, "transcription": _transcription, "translation": _translation, "voice": _voice, "speakers": _speakers}


def state(cfg: dict, ask=None) -> list[dict]:
    """Tab by tab → [{tab, ready, parts: [{role, ready, optional, name, why}]}]. A tab is ready when everything it cannot do
    without is. Every part of every tab is looked at at the same time, each address asked once (`ask`)."""
    ask = ask or Asked()
    wanted = [(tab, role) for tab, roles in TABS.items() for role in roles]
    with ThreadPoolExecutor(max_workers=len(wanted)) as pool:
        found = dict(zip(wanted, pool.map(lambda w: CHECKS[w[1]](cfg, w[0], ask), wanted)))
    out = []
    for tab, roles in TABS.items():
        parts = [{"role": role, "ready": ok, "optional": role in OPTIONAL, "name": name, "why": why}
                 for role in roles for ok, name, why in [found[tab, role]]]
        out.append({"tab": tab, "ready": all(p["ready"] or p["optional"] for p in parts), "parts": parts})
    return out


def report(cfg: dict, commercial: bool = False, offline: bool = False, m: machine.Machine | None = None) -> dict:
    """`m`: the machine, when the caller has read it already."""
    m = m or machine.read()
    ask = Asked()                                       # a server found is often the engine of a tab too: asked once
    return {"machine": m.to_dict(), "advice": advice.for_machine(m, commercial, offline), "servers": servers(cfg, ask), "state": state(cfg, ask)}


def text(r: dict) -> str:
    """The report for a terminal, in the language of the interface."""
    t = i18n.t
    m = r["machine"]
    gb = i18n.gb
    lines = [t("setup.machine"), f"  {m['processor'] or '?'} · {t('setup.cores', n=m['cores'])} · {t('setup.ram', gb=gb(m['ram_mib']))}"]
    lines += [f"  {c['name']}" + (f" · {t('setup.vram', gb=gb(c['vram_mib']))}" if c["vram_mib"] else "") for c in m["chips"]]
    lines += [f"  {t('setup.disk', gb=m['disk_free_gb'])}", "", t("setup.advised", date=r["advice"]["checked"])]
    for use in r["advice"]["uses"]:
        lines.append(f"  {i18n.label('setup.use.', use['use'])} ({i18n.label('setup.level.', use['level'])})")
        for c in use["choices"]:
            where = i18n.label("setup.chip.", c["chip"]) + (f", {t('setup.vram', gb=gb(c['vram_mib']))}" if c["vram_mib"] else "")
            size = f" · {t('ui.setup.size', gb=i18n.number(c['download_gb']))}" if c["download_gb"] else ""
            what = f"{c['name']} ({where}){size}" if c["model"] else t("setup.nothing_fits")
            lines.append(f"    {i18n.label('setup.role.', c['role'])}{i18n.colon()}{what}")
    if r["advice"]["stale"]:
        lines += ["", t("setup.stale")]
    lines += ["", t("setup.found")]
    lines += [f"  {s['name']} · {s['url']}" + (f" · {', '.join(s['models'][:3])}" if s["models"] else "")
              + (f" · {t('setup.used')}" if s["used"] else "") for s in r["servers"]] or [f"  {t('setup.none_found')}"]
    lines += ["", t("setup.state")]
    for tab in r["state"]:
        lines.append(f"  {i18n.label('setup.tab.', tab['tab'])}{i18n.colon()}{t('setup.ready') if tab['ready'] else t('setup.not_ready')}")
        for p in tab["parts"]:
            mark = "+" if p["ready"] else ("-" if p["optional"] else "!")
            detail = " · ".join(x for x in (p["name"], t(p["why"]) if p["why"] else "") if x)
            lines.append(f"    {mark} {i18n.label('setup.role.', p['role'])}" + (f"{i18n.colon()}{detail}" if detail else ""))
    return "\n".join(lines)


def install(ident: str, agreed: bool):
    """A small model installed from the command line: what it would do is always said first, and done only with --yes."""
    from . import bricks
    try:
        p = bricks.plan(ident, machine.read())
    except bricks.BrickError as e:
        sys.exit(f"{e} ({', '.join(b['id'] for b in advice.known()['bricks'])})")
    print(i18n.t("setup.install.plan", name=p["name"], gb=i18n.number(p["download_gb"] + p["shared_gb"]), folder=p["folder"], licence=p["licence"]))
    if not p["commercial"]:
        print(i18n.t("ui.setup.ask_not_commercial"))
    if not agreed:
        print(i18n.t("setup.install.say_yes"))
        return
    try:
        bricks.install(p, log=lambda line: print("  " + line, flush=True), step=lambda i, n: print(i18n.t("ui.setup.step", i=i + 1, n=n), flush=True))
    except (bricks.BrickError, config.ConfigError) as e:
        sys.exit(str(e))
    print(i18n.t("setup.install.done", name=p["name"]))


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    cfg = config.load()
    i18n.set_language(i18n.pick(cfg.get("ui_language")) or i18n.system_language())
    t = i18n.t
    parser = argparse.ArgumentParser(prog="python -m subtitles.setup", description=t("cli.setup.description"))
    parser.add_argument("--json", action="store_true", help=t("cli.setup.json"))
    parser.add_argument("--commercial", action="store_true", help=t("cli.setup.commercial"))
    parser.add_argument("--offline", action="store_true", help=t("cli.setup.offline"))
    parser.add_argument("--measure", nargs="?", const="table", choices=list(TABS), metavar="TAB", help=t("cli.setup.measure", tabs=", ".join(TABS)))
    parser.add_argument("--install", metavar="MODEL", help=t("cli.setup.install", models=", ".join(b["id"] for b in advice.known()["bricks"])))
    parser.add_argument("--yes", action="store_true", help=t("cli.setup.yes"))
    a = parser.parse_args(argv)
    if a.measure:
        from . import measure
        r = measure.measure(cfg, a.measure, log=lambda m: print(m, file=sys.stderr, flush=True))
        print(json.dumps(r, ensure_ascii=False, indent=1) if a.json else measure.text(r))
        return
    if a.install:
        return install(a.install, a.yes)
    r = report(cfg, a.commercial, a.offline)
    print(json.dumps(r, ensure_ascii=False, indent=1) if a.json else text(r))


if __name__ == "__main__":
    main()
