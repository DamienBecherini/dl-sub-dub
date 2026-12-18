"""The small models this tool installs by itself: the voices (Pocket TTS, OmniVoice) and who speaks around a table.

They go into one Python environment of their own, in the folder of the application (never the one of the service), with
the versions models.toml names: the ones the measures were made with, and for everything these bring with them the
versions of models-constraints.txt: the ones the installer was tried with. Nothing is downloaded before `plan()` was shown
(what, how big, under which licence) and agreed to. The big models (the translation, the transcription server) have
their own installers: docs/models.md.

    plan(brick, machine)   what would be done → {brick, steps, download_gb, licence, commercial, settles…}; nothing touched
    install(plan, log)     does it and puts it in the settings, one installation at a time on this machine:
      run(plan, log)       the steps, in order; a step already done is not done again
      settle(cfg, plan)    the settings that use it, as its `settles` of models.toml says
    installed(plan)        it was installed to its end, and is still there

A step is data ({"do": "pip", …}); `RUNNERS` says what does each kind."""
import hashlib
import os
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path

from . import advice, config, i18n, source, voices
from .machine import Machine

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
CONSTRAINTS = Path(__file__).with_name("models-constraints.txt")       # the version of every package an installation brings
HUB = ("import sys\nfrom huggingface_hub import snapshot_download\n"
       "snapshot_download(sys.argv[1], revision=sys.argv[2], local_dir=sys.argv[3], allow_patterns=sys.argv[4:] or None)\n")


LOCK = "install.lock"
POLL_S = 0.5            # how often a running step looks whether it was stopped


class BrickError(Exception):
    pass


class Stopped(BrickError):
    """The user stopped it: not a failure."""

    def __init__(self):
        super().__init__(i18n.t("setup.err.stopped"))


class Busy(BrickError):
    """Another installation runs in this folder (the page, or the command line)."""


def root() -> Path:
    return config.state_dir() / "models"


def python_of(folder: Path) -> Path:
    return folder / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def brick(ident: str) -> dict:
    found = next((b for b in advice.known()["bricks"] if b["id"] == ident), None)
    if found is None:
        raise BrickError(i18n.t("setup.err.unknown_brick", id=ident))
    return found


def _torch(m: Machine) -> tuple[list[str], float]:
    """Where torch comes from on this machine → (the arguments of pip, the size)."""
    env = advice.known()["environment"]
    if m.system == "macos":
        return env["torch"], env["torch_gb"]["pypi"]
    kind = "nvidia" if m.chip("nvidia") else "cpu"
    return [*env["torch"], "--index-url", env["indexes"][kind]], env["torch_gb"][kind]


def plan(ident: str, m: Machine, folder: Path | None = None) -> dict:
    b, model = brick(ident), advice.model(ident)
    folder = folder or root()
    env = folder / "env"
    torch, torch_gb = _torch(m)
    steps = [{"do": "venv", "to": str(env), "gb": 0},
             {"do": "pip", "args": torch, "gb": torch_gb},
             {"do": "pip", "args": b["packages"], "gb": b.get("packages_gb", 0)}]
    steps += [{"do": "pip", "args": x["packages"], "gb": x["gb"], "gives": x["gives"]} for x in b.get("extras", [])]
    steps += [{"do": "hub", "repo": h["repo"], "revision": h["revision"], "files": h.get("files", []), "to": str(folder / h["folder"]),
               "gb": h["gb"]} for h in b.get("hub", [])]
    steps += [{"do": "file", "url": f["url"], "sha256": f["sha256"], "to": str(folder / f["name"]), "gb": f["gb"]} for f in b.get("files", [])]
    shared = 0 if any(folder.glob("*" + DONE)) else torch_gb            # torch comes once, with the first one installed
    return {"brick": ident, "name": model["name"], "licence": model["licence"], "commercial": model.get("commercial", True), "settles": b["settles"],
            "folder": str(folder), "python": str(python_of(env)), "steps": steps,
            "download_gb": round(sum(s["gb"] for s in steps) - torch_gb, 1), "shared_gb": shared}


# --- the steps ---
def _process(command: list[str], log, cancelled):
    """A program run to its end, its last lines given to `log`; stopped when `cancelled()`, and what it started with it.

    Its output is read on a thread of its own: a download writes nothing for minutes (pip without its bar, the hub
    whose progress has no end of line), and a stop asked meanwhile must not wait for the next line."""
    try:
        p = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, creationflags=NO_WINDOW)
    except OSError as e:
        raise BrickError(f"{command[0]}: {e}") from e
    tail = []

    def said(raw: str):
        line = raw.strip()
        if line:
            tail[:] = (tail + [line])[-6:]
            log(line[:200])
    reader = threading.Thread(target=source._read_lines, args=(p.stdout, said), daemon=True)
    reader.start()
    while True:
        try:
            p.wait(timeout=POLL_S)
            break
        except subprocess.TimeoutExpired:
            if cancelled():
                source._kill_tree(p)                 # pip and the hub download through children of their own
                raise Stopped from None
    reader.join(timeout=5)
    if p.returncode != 0:
        raise BrickError(" | ".join(tail)[-600:] or f"{command[0]}: {p.returncode}")


def _venv(step, python, log, cancelled):
    if not python.is_file():
        _process([sys.executable, "-m", "venv", step["to"]], log, cancelled)


def _pip(step, python, log, cancelled):
    _process([str(python), "-m", "pip", "install", "--disable-pip-version-check", "--progress-bar", "off", "-c", str(CONSTRAINTS), *step["args"]],
             log, cancelled)


def _hub(step, python, log, cancelled):
    _process([str(python), "-c", HUB, step["repo"], step["revision"], step["to"], *step["files"]], log, cancelled)


def sha256(file: Path) -> str:
    h = hashlib.sha256()
    with open(file, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _file(step, python, log, cancelled):
    """A file by its address, kept only if it is the one expected (its SHA-256)."""
    to = Path(step["to"])
    if to.is_file() and sha256(to) == step["sha256"]:
        return
    to.parent.mkdir(parents=True, exist_ok=True)
    partial = to.with_name(to.name + ".partial")
    try:
        with urllib.request.urlopen(step["url"], timeout=60) as r, open(partial, "wb") as f:
            for block in iter(lambda: r.read(1 << 20), b""):
                if cancelled():
                    raise Stopped
                f.write(block)
        if sha256(partial) != step["sha256"]:
            raise BrickError(i18n.t("setup.err.not_the_file", name=to.name))
        os.replace(partial, to)
    except (urllib.error.URLError, OSError) as e:
        raise BrickError(f"{to.name}: {e}") from e
    finally:
        partial.unlink(missing_ok=True)


RUNNERS = {"venv": _venv, "pip": _pip, "hub": _hub, "file": _file}
DONE = ".installed"     # <folder>/<brick>.installed: written after its last step
WITHOUT = {"dubs": "setup.log.without_dubs"}     # an extra that did not install (`gives`) → what is said of the brick without it


def _done(p: dict) -> Path:
    return Path(p["folder"]) / (p["brick"] + DONE)


def run(p: dict, log=print, cancelled=lambda: False, step=lambda i, n: None):
    """Every step of a plan, in order. `step(i, n)`: which one starts. Its mark is written after the last one: a brick
    stopped half-way, or one that only shares the environment of another, is not an installed one. A step the brick can
    do without (`gives`, an extra of models.toml) that fails is said and passed; those done are in `p["got"]`."""
    python = Path(p["python"])
    p["got"] = []
    for i, s in enumerate(p["steps"]):
        step(i, len(p["steps"]))
        if cancelled():
            raise Stopped
        try:
            RUNNERS[s["do"]](s, python, log, cancelled)
        except BrickError as e:
            if "gives" not in s:
                raise
            log(i18n.t(WITHOUT[s["gives"]], name=p["name"], error=str(e)[-300:]))
            continue
        if "gives" in s:
            p["got"].append(s["gives"])
    try:
        _done(p).write_text(p["name"] + "\n", encoding="utf-8")
    except OSError as e:
        raise BrickError(f"{_done(p).name}: {e}") from e


def installed(p: dict) -> bool:
    """It was installed to its end, and nothing of it was removed since."""
    return _done(p).is_file() and Path(p["python"]).is_file() and all(Path(s["to"]).exists() for s in p["steps"] if "to" in s)


# --- the settings that use what was installed ---
def _fetched(p: dict, do: str) -> list[str]:
    """Where the steps of this kind ("hub": a folder, "file") put what they download."""
    return [s["to"] for s in p["steps"] if s["do"] == do]


def _voice(cfg: dict, p: dict):
    """A voice engine made of what was installed (its model: the folder downloaded, when it has one), put in the list
    of voices in place of one of the same id, and given every role nothing else has."""
    folders = _fetched(p, "hub")
    engine = {"id": p["settles"]["id"], "type": p["settles"]["type"], "name": p["name"], "command": [p["python"]], "wsl": False,
              **({"model": folders[0], "device": "auto"} if folders else {})}
    listed = cfg["voices"] if voices.saved(cfg) else (voices.engines(cfg) if (cfg.get("dubbing") or {}).get("enabled") else [])
    cfg["voices"] = [e for e in listed if e.get("id") != engine["id"]] + [engine]
    roles = voices.roles(cfg)
    talk, dub = cfg.setdefault("conversation", {}), cfg.setdefault("dubbing", {})
    first = roles["conversation"] or engine["id"]
    talk["voice_engine"] = first
    talk["voice_fallback"] = roles["fallback"] or (engine["id"] if engine["id"] != first else "")
    if p["settles"].get("dubs") or "dubs" in p.get("got", ()):    # what a dubbing needs came with it (models.toml)
        dub["engine"] = roles["dubbing"] or engine["id"]
    voices.apply(cfg)


def _speakers(cfg: dict, p: dict):
    s = cfg.setdefault("table", {}).setdefault("speakers", {})
    s.update(command=[p["python"]], wsl=False, model=_fetched(p, "hub")[0], voiceprint=_fetched(p, "file")[0])


SETTLERS = {"voice": _voice, "speakers": _speakers}        # `settles.as` of a brick → what puts it in the settings


def _ours(command, p: dict) -> bool:
    """The command is the Python of this installation."""
    return isinstance(command, list) and len(command) == 1 and Path(str(command[0])) == Path(p["python"])


def _voice_elsewhere(cfg: dict, p: dict) -> dict | None:
    """An engine of the same kind in the list of voices, not made here: the one with a role first. A list never saved
    names only the engine of its dubbing (the [dubbing] table of before the list), when the dubbing is set up."""
    roles = voices.roles(cfg)
    listed = voices.engines(cfg) if voices.saved(cfg) else [e for e in voices.engines(cfg) if e["id"] == roles["dubbing"]]
    found = [e for e in listed if e["type"] == p["settles"]["type"] and e["command"] and not _ours(e["command"], p)]
    e = next((e for e in found if e["id"] in roles.values()), found[0] if found else None)
    return {"name": e["name"], "wsl": bool(e.get("wsl")), "voice": e["id"]} if e else None


def _speakers_elsewhere(cfg: dict, p: dict) -> dict | None:
    s = (cfg.get("table") or {}).get("speakers") or {}
    if s.get("command") and s.get("model") and not _ours(s["command"], p):
        return {"name": "", "wsl": bool(s.get("wsl")), "voice": ""}
    return None


ELSEWHERE = {"voice": _voice_elsewhere, "speakers": _speakers_elsewhere}   # `settles.as` → what the settings have in its place


def elsewhere(cfg: dict, p: dict) -> dict | None:
    """What the settings already have in place of this brick, set up another way (by hand, in WSL): {name, wsl, voice}
    (`voice`: the id of the voice engine, "" for another role); None when nothing. Installing it from here too would
    put another engine in place of that one (same id), so the page offers no installation then."""
    return ELSEWHERE[p["settles"]["as"]](cfg, p)


def settle(cfg: dict, p: dict) -> dict:
    """`cfg` with what was installed put to use (the caller saves it)."""
    SETTLERS[p["settles"]["as"]](cfg, p)
    return cfg


# --- the whole of it ---
@contextmanager
def _alone(folder: Path):
    """One installation at a time in a folder, whoever asks (the page, the command line): two pip in one environment
    break it. A lock of the system on a file: released when its holder ends, even killed."""
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / LOCK, "a+b") as f:
        try:
            if os.name == "nt":
                import msvcrt
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise Busy(i18n.t("setup.err.running")) from None
        yield                                       # closing the file releases the lock


def install(p: dict, log=print, cancelled=lambda: False, step=lambda i, n: None) -> dict:
    """A plan done and put in the settings → the settings saved. They are read after the downloads, which take minutes:
    what was changed meanwhile is kept."""
    with _alone(Path(p["folder"])):
        run(p, log=log, cancelled=cancelled, step=step)
        cfg = settle(config.load(), p)
        config.save(cfg)
        return cfg
