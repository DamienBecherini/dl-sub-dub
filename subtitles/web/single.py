"""One service at a time on a folder of data: two services on two ports would not know each other (the project of the
page, the requests of the other programs, the graphics card: each would believe it alone), so a second one refuses to
start and names the one already there.

The lock is `service.lock` in the folder of the application (config.state_dir(): the same for every port of this
user), held by the running service for its whole life: the system releases it when the process ends, even killed, so
it never stays behind. The file says the port and the pid of its holder, readable while it is held (on Windows the
locked byte is far past the text)."""
import json
import os

from .. import config

LOCK = "service.lock"
ALREADY_RUNNING = 4                     # exit code of a second service, refused (its message on stderr)
_FAR = 1 << 30                          # Windows locks a range: one byte well beyond the text, which stays readable


class AlreadyRunning(Exception):
    """Another service holds the lock: `info` is {port, pid}, or {} when it has not written them yet."""

    def __init__(self, info: dict):
        super().__init__(info)
        self.info = info


def _lock(f, on: bool = True) -> bool:
    try:
        if os.name == "nt":
            import msvcrt
            f.seek(_FAR)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK if on else msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, (fcntl.LOCK_EX | fcntl.LOCK_NB) if on else fcntl.LOCK_UN)
        return True
    except OSError:
        return False


def _read(f) -> dict:
    try:
        f.seek(0)
        d = json.loads(f.read(4096).decode("utf-8") or "{}")
        return {"port": int(d["port"]), "pid": int(d["pid"])}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def _open():
    path = config.state_dir() / LOCK
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch(exist_ok=True)
    return open(path, "r+b")


def hold(port: int):
    """The lock taken for this service on `port` (keep the returned file open for its whole life), or AlreadyRunning."""
    f = _open()
    if not _lock(f):
        info = _read(f)
        f.close()
        raise AlreadyRunning(info)
    f.seek(0)
    f.truncate()
    f.write(json.dumps({"port": port, "pid": os.getpid()}).encode("utf-8"))
    f.flush()
    return f


def running() -> dict | None:
    """The service holding the lock, {port, pid} ({} if not written yet), or None when there is none."""
    if not (config.state_dir() / LOCK).is_file():
        return None
    try:
        f = _open()
    except OSError:
        return None
    with f:
        if _lock(f):                    # free: nobody runs
            _lock(f, on=False)
            return None
        return _read(f)
