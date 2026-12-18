"""The graphics card kept from overheating under a local model this tool started itself.

A card protects itself: at its limit it slows down, then switches off before any damage. That is in the card, on every
machine. What this adds is the stop before the slowdown, and the reason said: on a laptop that breathes badly, a
translation would otherwise just become slow without a word.

Nothing to set: the card says itself how far it is from its limit (`temperature.gpu.tlimit` of nvidia-smi, the degrees
left before it slows down), so the same rule holds for every NVIDIA card that says it. A card that does not say it
(AMD, Intel, Apple, some older NVIDIA ones) is left to its own protection.

Only a server started from here is stopped. One started by a supervision (a service that starts the model servers,
with its own watch) or by the user is theirs."""
import subprocess
import threading
import time

from . import programs

MARGIN_C = 3                            # stopped this close to the temperature where the card slows itself down…
HOLD_S = 15                             # …once it stayed there this long (at once when no margin is left)
EVERY_S = 5
COOL_S = 120                            # and not started again before this long
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def parse(line: str) -> tuple[int, int] | None:
    """A line of nvidia-smi ("71, 16") → (temperature, degrees left before the slowdown); None when one is missing."""
    try:
        temperature, margin = (int(float(x)) for x in line.split(","))
    except ValueError:
        return None
    return temperature, margin


def read() -> tuple[int, int] | None:
    """The first NVIDIA card now, or None: no nvidia-smi, or a card that does not say its margin."""
    smi = programs.which("nvidia-smi")
    if not smi:
        return None
    try:
        out = subprocess.run([smi, "--query-gpu=temperature.gpu,temperature.gpu.tlimit", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=10, creationflags=NO_WINDOW).stdout
        return parse(out.splitlines()[0])
    except (OSError, IndexError, subprocess.SubprocessError):
        return None


def near(reading: tuple[int, int] | None, margin_c: int = MARGIN_C) -> bool:
    """The card says it is within `margin_c` degrees of the temperature where it slows down (one that says nothing: no)."""
    return reading is not None and reading[1] <= margin_c


class Guard:
    """Watches the card while a model runs; `on_hot(temperature, margin)` is called once, then it ends. It ends too as
    soon as `alive()` says the model is gone: a card heated by something else is not its business."""

    def __init__(self, on_hot, read=read, every_s: float = EVERY_S, margin_c: int = MARGIN_C, hold_s: float = HOLD_S,
                 alive=lambda: True):
        self.on_hot, self.read, self.alive = on_hot, read, alive
        self.every_s, self.margin_c, self.hold_s = every_s, margin_c, hold_s
        self.near_since: float | None = None
        self._end = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True, name="card-heat")

    def too_hot(self, reading: tuple[int, int] | None, now: float) -> bool:
        """Whether to stop, given what the card says now and how long it has been near its limit."""
        if not near(reading, self.margin_c):
            self.near_since = None                      # cooled down, or nothing read: the count starts again
            return False
        if reading[1] <= 0:
            return True
        if self.near_since is None:
            self.near_since = now
        return now - self.near_since >= self.hold_s

    def start(self) -> "Guard":
        self._thread.start()
        return self

    def end(self):
        self._end.set()

    def _run(self):
        while not self._end.wait(self.every_s):
            if not self.alive():
                return
            reading = self.read()
            if self.too_hot(reading, time.monotonic()):
                self._end.set()
                self.on_hot(*reading)
