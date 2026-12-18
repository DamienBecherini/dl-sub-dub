"""The dubbing program stops when its input closes (Stop, Cancel, the service going down), and its wait for that end
does not hold the input: on Windows, a read left waiting on the pipe froze the program at its first library."""
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

SUBTITLES = Path(__file__).resolve().parent.parent / "subtitles"
WATCHED = """
import sys, threading, time
sys.path.insert(0, sys.argv[1])
import dubbing_worker
sys.stdin.readline()                                   # its job, as the real program reads it
threading.Thread(target=dubbing_worker.watch_input, daemon=True).start()
time.sleep(0.5)                                        # the watch is waiting
{then}
print("up", flush=True)
time.sleep(30)
"""


def _program(then: str = "") -> subprocess.Popen:
    p = subprocess.Popen([sys.executable, "-c", WATCHED.format(then=then), str(SUBTITLES)], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    p.stdin.write(b"{}\n")
    p.stdin.flush()
    return p


def _up(p: subprocess.Popen, within_s: float = 20) -> bool:
    """It said "up" in time: read in a thread, a frozen program never answers."""
    import threading
    said = []
    t = threading.Thread(target=lambda: said.append(p.stdout.readline()), daemon=True)
    t.start()
    t.join(within_s)
    return bool(said) and said[0].strip() == b"up"


def test_the_program_stops_when_its_input_closes():
    p = _program()
    try:
        assert _up(p)
        start = time.time()
        p.stdin.close()
        assert p.wait(timeout=10) == 130
        assert time.time() - start < 5
    finally:
        p.kill()


@pytest.mark.skipif(os.name != "nt", reason="the pipes of Windows")
def test_the_wait_for_the_end_does_not_hold_the_input():
    """What numpy's library does while it loads (its runtime takes the standard input for itself): it must be let
    through while the watch waits. With a read left waiting on the pipe, this call never came back, nor the import."""
    asks = "import os; os.close(os.dup(0))"
    p = _program(asks)
    try:
        assert _up(p, within_s=10)
        p.stdin.close()
        assert p.wait(timeout=10) == 130
    finally:
        p.kill()
