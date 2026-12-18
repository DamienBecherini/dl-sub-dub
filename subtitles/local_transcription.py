"""A server started on this PC on demand: a "transcriptions" entry with a `command`, or a "translators" one (the Around the
table tab: a local model started with the listening, stopped with it)."""
import atexit
import json
import os
import re
import subprocess
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

from . import heat, i18n, transcription

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
STARTUP_FAILURE_CODE = 3                # uvicorn: listening on the port failed


class LocalServerError(Exception):
    pass


def _ready(d) -> bool:
    """What /health says: {"state": "ready"} (transcription), {"status": "ok"} (llama.cpp and the like; "loaded": false
    while their model is not)."""
    return transcription.health_state(d) == "ready" or (isinstance(d, dict) and d.get("status") == "ok" and d.get("loaded") is not False)


def _responds(url: str) -> bool:
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/health", timeout=2) as r:
            return _ready(json.loads(r.read() or b"{}"))
    except (OSError, ValueError):
        return False


def port_owner(url: str) -> str:
    """Program listening on the port of `url`: "name (pid n)", or "" if there is none or outside Windows."""
    if os.name != "nt":
        return ""
    port = urllib.parse.urlsplit(url).port
    try:
        lines = subprocess.run(["netstat", "-ano", "-p", "tcp"], capture_output=True, text=True, errors="replace", timeout=20,
                               creationflags=_NO_WINDOW).stdout.splitlines()
        pid = next((p[4] for p in map(str.split, lines) if len(p) == 5 and p[1].endswith(f":{port}") and p[3] == "LISTENING"), None)
        if not pid:
            return ""
        name = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"], capture_output=True, text=True, errors="replace", timeout=20,
                              creationflags=_NO_WINDOW).stdout.split(",")[0].strip().strip('"')
        return f"{name or i18n.t('state.unknown_program')} (pid {pid})"
    except (OSError, subprocess.SubprocessError):
        return ""


class LocalServer:
    """A single process per URL; `ensure()` starts it if it does not answer, `stop()` stops it if it was started here."""

    _instances: dict[str, "LocalServer"] = {}
    _lock = threading.Lock()

    def __init__(self, m: dict):
        self.url = m["url"].rstrip("/")
        self.command = m["command"]
        self.cwd = m.get("cwd") or None
        self.process: subprocess.Popen | None = None
        self.watch_heat = bool(m.get("type"))       # a translation model: it loads the graphics card for as long as it runs
        self.guard: heat.Guard | None = None
        self.too_hot: tuple[str, float] | None = None       # why it was stopped for the heat of the card, and when
        name = f"local-{re.sub(r'[^A-Za-z0-9_-]', '-', str(m.get('id')))}" if m.get("type") else "local-transcription"   # a translator has a type
        self.log_file = Path(os.environ.get("TEMP", ".")) / f"{name}.log"

    @classmethod
    def for_engine(cls, m: dict) -> "LocalServer":
        with cls._lock:
            if m["url"] not in cls._instances:
                cls._instances[m["url"]] = cls(m)
            return cls._instances[m["url"]]

    def log_size(self) -> int:
        """Where its log is now: what it writes from here is read by `log_since`."""
        try:
            return self.log_file.stat().st_size
        except OSError:
            return 0

    def log_since(self, mark: int, most: int = 65536) -> str:
        """What it wrote in its log since `mark` (the end of it, at most `most` bytes): why it failed."""
        try:
            with open(self.log_file, "rb") as f:
                f.seek(max(mark, f.seek(0, 2) - most))
                return f.read().decode("utf-8", "replace")
        except OSError:
            return ""

    def running_here(self) -> bool:
        return self.process is not None and self.process.poll() is None

    def state(self) -> str:
        if _responds(self.url):
            return "ready"
        return "starting" if self.running_here() else "stopped"

    def ensure(self, log=print, wait_s: int = 180) -> bool:
        """Returns True if it had to be started."""
        if _responds(self.url):
            return False
        if self.too_hot:
            if time.time() - self.too_hot[1] < heat.COOL_S:                   # stopped for the heat: the card cools first
                raise LocalServerError(self.too_hot[0])
            self.too_hot = None                                               # cooled: what fails from here is not the heat
        if not self.running_here():
            log(i18n.t("log.local_server_starting", url=self.url))
            out = open(self.log_file, "ab")
            self.process = subprocess.Popen(self.command, cwd=self.cwd, stdout=out, stderr=subprocess.STDOUT,
                                            creationflags=_NO_WINDOW)
            out.close()
            atexit.register(self.stop)
            if self.watch_heat:
                self._unwatch()                                               # the one of a run that died by itself
                self.guard = heat.Guard(self._overheated, alive=self.running_here).start()
        start = time.time()
        while time.time() - start < wait_s:
            if _responds(self.url):
                log(i18n.t("log.local_server_ready", s=round(time.time() - start)))
                return True
            if self.process and self.process.poll() is not None:
                code = self.process.returncode
                owner = port_owner(self.url) if code == STARTUP_FAILURE_CODE else ""
                detail = i18n.t("err.port_used_by", program=owner) if owner else ""
                raise LocalServerError(i18n.t("err.local_server_stopped", code=code, detail=detail, log=self.log_file))
            time.sleep(1)
        raise LocalServerError(i18n.t("err.local_server_timeout"))

    def _overheated(self, temperature: int, margin: int):
        """The card is at its limit under this model: stopped, and the reason kept for whoever asks it next."""
        self.too_hot = (i18n.t("err.card_too_hot", temp=temperature, margin=max(margin, 0)), time.time())
        self.stop()

    def _unwatch(self):
        if self.guard:
            self.guard.end()
            self.guard = None

    def stop(self):
        self._unwatch()
        if self.running_here():
            p = self.process
            try:
                if os.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True, timeout=20,
                                   creationflags=_NO_WINDOW)
                else:
                    p.terminate()
                p.wait(timeout=10)
            except (subprocess.SubprocessError, OSError):
                pass
        self.process = None
