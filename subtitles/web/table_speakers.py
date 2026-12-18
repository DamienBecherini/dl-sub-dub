"""Who speaks around a table, followed by speakers_worker.py in the environment of [table.speakers]: the sound written
to it as it comes, what it says read back and given on. It is started with the listening (about 10 s): the sound that
comes meanwhile waits for it, and is read faster than real time then."""
import base64
import json
import logging
import queue
import subprocess
import threading
from pathlib import Path

from .. import dubbing
from ..live_audio import RATE
from ..table_cut import VOICES

log = logging.getLogger("subtitles.web")

WORKER = Path(__file__).resolve().parent.parent / "speakers_worker.py"
PREFIX = "» "
READY_TIMEOUT_S = 90
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def possible(settings: dict) -> bool:
    return bool(settings.get("command") and settings.get("model"))


class Speakers:
    """`on_frames(p)`: how likely each voice is to be speaking, 10 ms a row. `on_off(detail)`: it stopped, or never
    started (nothing is given on after it). `state`: "starting", "ready", "off"."""

    def __init__(self, settings: dict, on_frames, on_ready, on_off):
        self.settings = settings
        self.on_frames, self.on_ready, self.on_off = on_frames, on_ready, on_off
        self.state = "starting"
        self.ending = False                         # asked to stop: its end is no trouble
        self.waiting: queue.Queue = queue.Queue()
        self.process: subprocess.Popen | None = None
        self.lock = threading.Lock()
        self.done = threading.Event()               # everything it had to say was given on
        threading.Thread(target=self._run, daemon=True, name="table-speakers").start()

    def _run(self):
        s = self.settings
        try:
            worker = dubbing.path_for({"dubbing": {"wsl": s.get("wsl")}}, WORKER)
            self.process = subprocess.Popen([*s["command"], worker], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                            stderr=subprocess.STDOUT, creationflags=_NO_WINDOW)
            job = {k: s.get(k) for k in ("model", "latency", "device")}
            self.process.stdin.write((json.dumps(job) + "\n").encode("utf-8"))
            self.process.stdin.flush()
        except OSError as e:
            self._off(f"{type(e).__name__}: {e}")
            return
        timer = threading.Timer(READY_TIMEOUT_S, lambda: self.state == "starting" and self._off("timeout"))
        timer.daemon = True
        timer.start()
        threading.Thread(target=self._write, daemon=True, name="table-speakers-write").start()
        tail: list[str] = []
        for raw in iter(self.process.stdout.readline, b""):
            line = raw.decode("utf-8", "replace").rstrip()
            if not line.startswith(PREFIX):
                tail = (tail + [line])[-5:] if line.strip() else tail
                continue
            d = json.loads(line[len(PREFIX):])
            if "ready" in d:
                if not d["ready"]:
                    self._off(d.get("detail") or "?")
                elif self.state == "starting":
                    self.state = "ready"
                    log.info("table: who speaks is followed, %s ms behind", d.get("latency_ms"))
                    self.on_ready()
            elif self.state == "ready":
                self._given(d)
        self._off(" | ".join(tail)[-300:] or "stopped")
        self.done.set()

    def _given(self, d: dict):
        import numpy as np
        self.on_frames(np.frombuffer(base64.b64decode(d["p"]), np.float16).reshape(d["n"], VOICES).astype(np.float32))

    def _write(self):
        while (pcm := self.waiting.get()) is not None:
            try:
                self.process.stdin.write(pcm)
                if self.waiting.empty():
                    self.process.stdin.flush()
            except (OSError, ValueError):
                return
        try:
            self.process.stdin.close()
        except OSError:
            pass

    def _off(self, detail: str):
        with self.lock:
            if self.state == "off":
                return
            self.state = "off"
        if not self.ending:
            log.warning("table: who speaks is no longer followed: %s", detail)
            self.on_off(detail)
            self._kill()

    def feed(self, block):
        """A block of the sound (float32), never waited for."""
        if self.state in ("starting", "ready"):
            import numpy as np
            self.waiting.put((np.clip(block, -1, 1) * 32767).astype("<i2").tobytes())

    def stop(self, wait_s: float = 5):
        """The last sound read to its end, then the program ends and gives the card back."""
        self.ending = True
        self.waiting.put(bytes(2 * RATE))          # a second of silence: what the model keeps back comes out
        self.waiting.put(None)
        if self.process is not None and self.state == "ready":
            self.done.wait(wait_s)
        with self.lock:
            self.state = "off"
        self._kill()

    def _kill(self):
        if self.process is not None:
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
