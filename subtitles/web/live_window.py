"""« Subtitles on top »: the subtitles of a listening in a small window kept above the others, the video call's too
(static/v2/live-subtitles.*). Its settings, the [live.window] table (Settings › Video calls and listening, and its own
controls while the mouse is over it), and the window itself: a program of its own (subtitles/overlay.py, drawn by
Qt: no frame, a background one can see through, on top), started by the service so that any browser asks for it,
Firefox too; without PySide6 the page opens one itself (a picture-in-picture window in Chrome and Edge, a small window
elsewhere)."""
import atexit
import importlib.util
import logging
import os
import subprocess
import sys
import threading
from pathlib import Path

from .. import config

log = logging.getLogger("subtitles.web")

ANIMATIONS = ("typewriter", "words", "rise", "fade", "none")
COLORS = ("light", "dark")
DEFAULTS = {"animation": "typewriter", "size": 28, "original": False, "colors": "light", "opacity": 0.75, "linger_s": 10,
            "mine": False, "controls": True}
SIZE = (16, 48)
LINGER_S = (3, 60)


def clean(raw: dict, base: dict = DEFAULTS) -> dict:
    """Settings of the window, each one checked: an unknown value keeps the one of `base`, a number is brought within
    its bounds, an unknown key is dropped."""
    out = dict(base)
    if raw.get("animation") in ANIMATIONS:
        out["animation"] = raw["animation"]
    if raw.get("colors") in COLORS:
        out["colors"] = raw["colors"]
    for key in ("original", "mine", "controls"):
        if isinstance(raw.get(key), bool):
            out[key] = raw[key]
    for key, (low, high), kind in (("size", SIZE, int), ("linger_s", LINGER_S, int), ("opacity", (0, 1), float)):
        try:
            out[key] = kind(min(high, max(low, float(raw[key]))))
        except (KeyError, TypeError, ValueError):
            pass
    out["opacity"] = round(out["opacity"], 2)
    return out


def settings(cfg: dict) -> dict:
    return clean((cfg.get("live") or {}).get("window") or {})


def save(changes: dict) -> dict:
    """Some settings changed (the Settings page, or the window's own controls) → all of them, saved."""
    cfg = config.load()
    now = clean(changes, settings(cfg))
    cfg.setdefault("live", {})["window"] = now
    config.save(cfg)
    return now


def front(title: str):
    """Windows: the window of that title brought to the front (restored if it was reduced)."""
    if os.name == "nt":
        import ctypes
        u = ctypes.windll.user32
        h = u.FindWindowW(None, title)
        if h:
            u.ShowWindow(h, 9)                           # SW_RESTORE
            u.SetForegroundWindow(h)


class Overlay:
    """The window program, one at a time: stopped with the service (and it stops by itself when the service no longer
    answers)."""

    def __init__(self):
        self.process: subprocess.Popen | None = None
        self.lock = threading.Lock()
        atexit.register(self.close)

    @staticmethod
    def possible() -> bool:
        return importlib.util.find_spec("PySide6") is not None

    def open(self, port: int, title: str, language: str = "") -> str:
        """"opened", "shown" (it was open: brought to the front) or "" (no PySide6: the page opens one)."""
        with self.lock:
            if self.process is not None and self.process.poll() is None:
                front(title)
                return "shown"
            if not self.possible():
                return ""
            # the folder that holds the package, as the program is run: from the repository or an installation
            self.process = subprocess.Popen([sys.executable, "-m", "subtitles.overlay", "--port", str(port), "--title", title,
                                             "--language", language],
                                            cwd=str(Path(__file__).resolve().parents[2]),
                                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            log.info("live: the subtitles on top opened (pid %s)", self.process.pid)
            return "opened"

    def close(self):
        process = self.process
        if process is not None and process.poll() is None:
            process.terminate()
