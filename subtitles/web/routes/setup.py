"""Settings › Installation: what this machine could run, what is ready, the model servers already answering (and one
of them put to use), the small models installed from here (bricks.py)."""
import logging
import re
import threading

from ... import bricks, config, i18n, machine, setup
from .. import service
from ..router import RequestError, route

log = logging.getLogger("subtitles.web")

# The installation under way, or the last one. state: idle, running, done, stopped (by the user), error (`error` says why).
JOB = {"state": "idle", "brick": "", "step": 0, "steps": 0, "line": "", "error": ""}
JOB_LOCK = threading.Lock()
STOP = threading.Event()


def _bricks(m: machine.Machine, cfg: dict) -> list[dict]:
    out = []
    for b in setup.advice.known()["bricks"]:
        p = bricks.plan(b["id"], m)
        done = bricks.installed(p)
        out.append({"id": p["brick"], "name": p["name"], "licence": p["licence"], "commercial": p["commercial"], "download_gb": p["download_gb"], "shared_gb": p["shared_gb"],
                    "folder": p["folder"], "installed": done, "elsewhere": None if done else bricks.elsewhere(cfg, p),
                    "voice": p["settles"]["id"] if p["settles"]["as"] == "voice" else ""})    # the voice engine it makes, for what its cloning waits for
    return out


@route("GET", "/api/setup")
def report(req):
    """The machine, the models advised for it, the servers found, what each tab has ready, the small models to install."""
    m = machine.read()
    cfg = config.load()
    r = setup.report(cfg, commercial=req.arg("commercial", "") == "1", offline=req.arg("offline", "") == "1", m=m)
    with JOB_LOCK:
        job = dict(JOB)
    return 200, {**r, "bricks": _bricks(m, cfg), "job": job}


@route("GET", "/api/setup/install")
def install_state(req):
    with JOB_LOCK:
        return 200, dict(JOB)


@route("POST", "/api/setup/install")
def install(req):
    """{brick, agreed: true}: downloads and installs a small model, in the background (GET for where it stands), then
    puts it in the settings. `agreed`: the page showed its size and its licence, and the user said yes."""
    d = req.json()
    try:
        p = bricks.plan(str(d.get("brick") or ""), machine.read())
    except bricks.BrickError as e:
        raise RequestError(400, str(e)) from e
    if d.get("agreed") is not True:
        raise RequestError(400, i18n.t("setup.err.not_agreed"))
    with JOB_LOCK:
        if JOB["state"] == "running":
            raise RequestError(409, i18n.t("setup.err.running"))
        JOB.update(state="running", brick=p["brick"], step=0, steps=len(p["steps"]), line="", error="")
        started = dict(JOB)                              # the answer: always "running", however short the installation
    STOP.clear()
    language = i18n.language()

    def tell(**values):
        with JOB_LOCK:
            JOB.update(values)

    def work():
        i18n.for_request(language)                       # its messages in the language of the page that asked
        try:
            bricks.install(p, log=lambda line: tell(line=line), cancelled=STOP.is_set, step=lambda i, n: tell(step=i + 1, steps=n))
            service.manager.projects.settings_changed()
            tell(state="done", line="")
            log.info("setup: %s installed in %s", p["brick"], p["folder"])
        except bricks.Stopped:
            tell(state="stopped", line="")
            log.info("setup: the installation of %s was stopped", p["brick"])
        except (bricks.BrickError, config.ConfigError, OSError) as e:
            tell(state="error", error=str(e)[:600])
            log.warning("setup: %s not installed: %s", p["brick"], e)
        except Exception as e:                           # noqa: BLE001 (never left "running": the next one would be refused until a restart)
            tell(state="error", error=f"{type(e).__name__}: {e}"[:600])
            log.exception("setup: %s not installed", p["brick"])
    threading.Thread(target=work, daemon=True, name="setup-install").start()
    return 202, started


@route("POST", "/api/setup/install/stop")
def install_stop(req):
    STOP.set()
    return 200, {}


def _free_id(taken: set, wanted: str) -> str:
    base = re.sub(r"[^a-z0-9-]+", "-", wanted.lower()).strip("-") or "local"
    return next(x for x in (base, *(f"{base}-{n}" for n in range(2, 100))) if x not in taken)


@route("POST", "/api/setup/use")
def use(req):
    """{server, model?}: a server found on this machine put in the settings, and made the active one when nothing
    usable was chosen."""
    d = req.json()
    cfg = config.load()
    found = next((s for s in setup.servers(cfg) if s["id"] == d.get("server")), None)
    if found is None:
        raise RequestError(404, i18n.t("setup.err.server_gone"))
    if found["used"]:
        return 200, {"id": ""}
    key, active = setup.ENGINES[found["role"]]
    listed = cfg.setdefault(key, [])
    entry = {"id": _free_id({m.get("id") for m in listed}, found["id"]), "name": found["name"], "url": found["url"], "key": ""}
    if found["role"] == "translation":
        model = str(d.get("model") or "")
        entry.update(type="openai", model=model if model in found["models"] else (found["models"][0] if found["models"] else ""))
    listed.append(entry)
    if cfg.get(active) in ("none", "example", "", None):           # nothing of the user's own chosen yet
        cfg[active] = entry["id"]
    config.save(cfg)
    service.manager.projects.settings_changed()
    return 200, {"id": entry["id"], "active": cfg.get(active) == entry["id"]}
