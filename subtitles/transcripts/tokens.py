"""One named token per client (vault-watch-agent…), asked in `Authorization: Bearer <token>` on /api/transcripts.

The value is written once in `tokens/<name>.token`, readable by the user alone; the client reads it by a reference
(`file:…`), as the keys of the engines. The service keeps only its SHA-256 (`tokens.json`), so the list of the
clients shows nothing that would open the API.

What it protects, said in SECURITY.md: it names the client (the journal, the quota) and keeps a program that does not
know it from asking by mistake; a program running under the user's account can read the file, and the other routes
stay open as before.
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from pathlib import Path

from . import root
from .errors import TranscriptError

NAME = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}")
_lock = threading.Lock()


def folder() -> Path:
    return root() / "tokens"


def _registry() -> Path:
    return root() / "tokens.json"


def _read() -> dict:
    try:
        d = json.loads(_registry().read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(d: dict):
    f = _registry()
    f.parent.mkdir(parents=True, exist_ok=True)
    partial = f.with_name(f.name + ".partial")
    partial.write_text(json.dumps(d, indent=1), encoding="utf-8")
    os.replace(partial, f)


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def file_of(name: str) -> Path:
    return folder() / f"{name}.token"


def create(name: str) -> Path:
    """A new token for `name` (an existing one is replaced): the file that holds it, for the client's reference."""
    if not NAME.fullmatch(name or ""):
        raise ValueError(name)
    token = secrets.token_urlsafe(32)
    f = file_of(name)
    f.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(f.parent, 0o700)
    except OSError:
        pass
    f.unlink(missing_ok=True)
    fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)     # never readable by others, even for an instant
    with os.fdopen(fd, "w", encoding="utf-8") as out:
        out.write(token + "\n")
    with _lock:
        d = _read()
        d[name] = {"sha256": _digest(token), "created": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
        _write(d)
    return f


def revoke(name: str) -> bool:
    with _lock:
        d = _read()
        found = d.pop(name, None) is not None
        if found:
            _write(d)
    if NAME.fullmatch(name or ""):                 # a name that could not be a file name names no file
        file_of(name).unlink(missing_ok=True)
    return found


def clients() -> list[dict]:
    """[{name, created, file}] — never the value."""
    return [{"name": n, "created": v.get("created", ""), "file": str(file_of(n))} for n, v in sorted(_read().items())]


def identify(header: str | None) -> str:
    """The name of the client of `Authorization: Bearer <token>`, or TranscriptError token_missing / token_invalid."""
    scheme, _, token = (header or "").strip().partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise TranscriptError("token_missing")
    digest = _digest(token.strip())
    for name, v in _read().items():
        if hmac.compare_digest(str(v.get("sha256", "")), digest):
            return name
    raise TranscriptError("token_invalid")
