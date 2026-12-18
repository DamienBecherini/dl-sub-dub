"""Cloning a voice with an engine whose model has conditions to accept on Hugging Face first (Pocket TTS).

Such an engine speaks with a ready-made voice without any account; to clone one, the machine must be signed in to
Hugging Face (a read token) with an account that accepted the conditions of the model. Both are checked where they
count, in the Python environment of the engine (hub_probe.py, run with its command, behind WSL too), and the page says
which one is missing, with the address to open.

The token is not a setting of dl-sub-dub: it is handed to the `huggingface_hub` package of that environment, which
keeps it in its own folder, and is written neither in the settings nor in a log.

`GATED`: voice type → the model whose conditions come first. An engine of another type clones without any of this.
"""
import json
import re
import subprocess
from pathlib import Path

from . import dubbing, voices

GATED = {"pocket": "kyutai/pocket-tts"}
PROBE = Path(__file__).with_name("hub_probe.py")
TIMEOUT_S = 90                                       # WSL to start, the library to load, Hugging Face to answer
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
TOKEN = re.compile(r"hf_[A-Za-z0-9]{8,200}")
_known: dict[tuple, dict] = {}                       # (command, model) → the last answer: asked again only on demand


REFUSED = ("could not download the weights", "GatedRepoError")     # what an engine says when its cloning is still locked


def refused(error: str) -> bool:
    """The error of a voice engine is its cloning not unlocked yet (and not something else gone wrong)."""
    return any(sign in str(error) for sign in REFUSED)


class TokenError(ValueError):
    """What was typed is not a token of Hugging Face."""


def repo_of(engine: dict) -> str:
    """The model whose conditions the cloning of this engine waits for; "" when it has none."""
    return GATED.get(engine.get("type") or "", "")


def login_command(engine: dict) -> str:
    """The command that signs this environment in from a terminal: `hf`, next to its Python, behind WSL too."""
    *before, python = engine.get("command") or ["python"]
    hf = re.sub(r"[^/\\]+$", "hf", python) if re.search(r"[/\\]", python) else "hf"
    return " ".join(f'"{part}"' if " " in part else part for part in [*before, hf, "auth", "login"])


def probe(engine: dict, token: str = "") -> dict:
    """{"state", "detail"} said by the environment of the engine; "error" when it could not be asked."""
    command = [*(engine.get("command") or []), dubbing.path_for({"dubbing": {"wsl": engine.get("wsl")}}, PROBE)]
    job = {"repo": repo_of(engine), **({"token": token} if token else {})}
    try:
        r = subprocess.run(command, input=json.dumps(job) + "\n", capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=TIMEOUT_S, creationflags=NO_WINDOW)
        answer = json.loads((r.stdout.strip().splitlines() or [""])[-1])
        return {"state": str(answer["state"]), "detail": str(answer.get("detail") or "")}
    except subprocess.TimeoutExpired:
        return {"state": "error", "detail": "timeout"}
    except OSError as e:                                 # its Python is not there (any more)
        return {"state": "error", "detail": str(e)[:200]}
    except (ValueError, KeyError, TypeError):            # it answered something else: the end of what it wrote
        return {"state": "error", "detail": (r.stderr.strip().splitlines() or [""])[-1][:200]}


def _key(engine: dict) -> tuple:
    return (*(engine.get("command") or []), repo_of(engine))


def status(engine: dict | None, fresh: bool = False) -> dict:
    """What the page shows of the cloning of an engine: {engine, name, type, needed, state, detail, repo, login}.
    `needed`: its cloning waits for conditions on Hugging Face; without that it is "ready" and nothing is asked.
    The environment is asked once, then again only with `fresh` (the button Check, a token just given)."""
    if not engine or not repo_of(engine):
        e = engine or {}
        return {"engine": e.get("id") or "", "name": e.get("name") or "", "type": e.get("type") or "", "needed": False, "state": "ready",
                "detail": "", "repo": "", "login": ""}
    if fresh or _key(engine) not in _known:
        _known[_key(engine)] = probe(engine)
    return {"engine": engine.get("id") or "", "name": engine.get("name") or voices.LABELS.get(engine["type"], engine["type"]),
            "type": engine["type"], "needed": True, **_known[_key(engine)], "repo": repo_of(engine), "login": login_command(engine)}


def sign_in(engine: dict, token: str) -> dict:
    """The token given to the environment of the engine, then its status. TokenError when it is not one."""
    token = (token or "").strip()
    if not TOKEN.fullmatch(token):
        raise TokenError()
    _known[_key(engine)] = probe(engine, token)
    return status(engine)


def engine_for(cfg: dict, ident: str = "", role: str = "") -> dict | None:
    """The voice engine asked about: by its id, or the one of a role ("dubbing", "conversation")."""
    return voices.get(cfg, ident or voices.roles(cfg).get(role, ""))
