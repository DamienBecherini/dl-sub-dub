"""What lasts between two requests: the cache of the texts, the journal of the requests and the quota of each client.

Cache: the result alone (JSON), under its video (site + id + language asked); the address asked points to it too, so
that the same address asked again is answered without going to the site. Each file lives `cache_days`; the oldest
go first past `cache_mb`.

Journal: one line per request (client, date, address, title, origin, duration of the work, outcome), the last
JOURNAL_SIZE kept; the page shows it. The quota is counted from it, so it survives a restart of the service.
"""
import hashlib
import json
import os
import threading
import time
from pathlib import Path

from . import root
from .errors import TranscriptError

JOURNAL_SIZE = 500
_lock = threading.Lock()
_STEP_NS = 10_000_000                      # 10 ms: more than the precision of the dates of a file system (NTFS: 100 ns)
_last_ns = 0                               # the date given to the last result kept (see _stamp)


def _name(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:32] + ".json"


def cache_dir() -> Path:
    return root() / "cache"


def _write_json(f: Path, data):
    f.parent.mkdir(parents=True, exist_ok=True)
    partial = f.with_name(f.name + ".partial")
    partial.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    os.replace(partial, f)


def video_key(site: str, video_id: str, language: str | None) -> str:
    return f"video|{site}|{video_id}|{language or ''}"


def address_key(address_key: str, language: str | None) -> str:
    return f"address|{address_key}|{language or ''}"


def cached(key: str, days: float, now: float | None = None) -> dict | None:
    """The result kept under `key` (an address points to its video), or None: absent, too old, unreadable."""
    if days <= 0:
        return None
    now = time.time() if now is None else now
    f = cache_dir() / _name(key)
    for _ in range(2):                       # an address, then the video it points to
        try:
            if now - f.stat().st_mtime > days * 86400:
                return None
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if isinstance(d, dict) and "points_to" in d:
            f = cache_dir() / str(d["points_to"])
            continue
        return d if isinstance(d, dict) else None
    return None


def keep(result: dict, keys_video: str, key_address: str | None, max_mb: float):
    """Writes the result under its video, the address pointing to it, then removes the oldest past `max_mb`."""
    if max_mb <= 0:
        return
    with _lock:
        written = [cache_dir() / _name(keys_video)]
        _write_json(written[0], result)
        if key_address:
            written.append(cache_dir() / _name(key_address))
            _write_json(written[1], {"points_to": _name(keys_video)})
        for f in written:
            _stamp(f)
        _limit(max_mb * 2**20, {f.name for f in written})


def _stamp(f: Path):
    """Dates the file after the one kept before it. Two results kept within the same tick of the clock (or of the file
    system) had the same date, and the trimming, which removes the oldest first, could remove the newer one: the
    result just kept."""
    global _last_ns
    _last_ns = max(time.time_ns(), _last_ns + _STEP_NS)
    os.utime(f, ns=(_last_ns, _last_ns))


def _limit(max_bytes: float, fresh: set[str] = frozenset()):
    """Removes the oldest results until the cache is under `max_bytes`; never those just kept (`fresh`)."""
    files = sorted((f for f in cache_dir().glob("*.json")), key=lambda f: f.stat().st_mtime_ns)
    total = sum(f.stat().st_size for f in files)
    for f in files:
        if total <= max_bytes:
            break
        if f.name in fresh:
            continue
        total -= f.stat().st_size
        f.unlink(missing_ok=True)


def forget_old(days: float, now: float | None = None):
    """Removes what is past its life (at the start of the service)."""
    now = time.time() if now is None else now
    for f in cache_dir().glob("*.json*"):
        try:
            if days <= 0 or now - f.stat().st_mtime > days * 86400:
                f.unlink(missing_ok=True)
        except OSError:
            pass


# --- journal ---------------------------------------------------------------------------------------------------------

def journal_file() -> Path:
    return root() / "journal.jsonl"


def note(entry: dict):
    """Adds a line to the journal; past JOURNAL_SIZE lines (with some room), the oldest go."""
    f = journal_file()
    with _lock:
        f.parent.mkdir(parents=True, exist_ok=True)
        with f.open("a", encoding="utf-8") as out:
            out.write(json.dumps(entry, ensure_ascii=False) + "\n")
        lines = f.read_text(encoding="utf-8").splitlines()
        if len(lines) > JOURNAL_SIZE + 50:
            partial = f.with_name(f.name + ".partial")
            partial.write_text("\n".join(lines[-JOURNAL_SIZE:]) + "\n", encoding="utf-8")
            os.replace(partial, f)


def journal(limit: int = JOURNAL_SIZE) -> list[dict]:
    """The last requests, the most recent first."""
    try:
        lines = journal_file().read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for line in reversed(lines[-limit:]):
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


# --- quota -----------------------------------------------------------------------------------------------------------

class Quota:
    """Requests that went to the site, per client, over the last hour and the last day. Those of the journal are
    counted at the start (the journal says `counted`), the others as they come."""

    def __init__(self, clock=time.time):
        self.clock = clock
        self.lock = threading.Lock()
        self.times: dict[str, list[float]] | None = None

    def _load(self):
        if self.times is None:
            self.times = {}
            for e in reversed(journal()):
                if e.get("counted") and e.get("client") and isinstance(e.get("at_s"), (int, float)):
                    self.times.setdefault(e["client"], []).append(float(e["at_s"]))

    def take(self, client: str, per_hour: int, per_day: int):
        """Counts one request of `client`, or TranscriptError quota_exceeded (with when to try again)."""
        with self.lock:
            self._load()
            now = self.clock()
            times = [t for t in self.times.get(client, []) if now - t < 86400]
            for limit, window, span in ((per_hour, "hour", 3600), (per_day, "day", 86400)):
                within = [t for t in times if now - t < span]
                if limit > 0 and len(within) >= limit:
                    raise TranscriptError("quota_exceeded", retry_after_s=max(1, round(within[-limit] + span - now)),
                                          limit=limit, window=window)
            times.append(now)
            self.times[client] = times
