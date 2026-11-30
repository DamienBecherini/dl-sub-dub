"""One service at a time on a folder of data (web/single.py): a second `python -m subtitles.web`, even on another port,
refuses to start, names the one there and ends with its own code; the lock goes with its holder."""
import os
import subprocess
import sys

from subtitles.web import single


def test_a_second_service_refuses_to_start_and_names_the_first(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert single.running() is None
    held = single.hold(4501)
    try:
        assert single.running() == {"port": 4501, "pid": os.getpid()}
        env = {**os.environ, "LOCALAPPDATA": str(tmp_path), "XDG_CONFIG_HOME": str(tmp_path), "PYTHONIOENCODING": "utf-8"}
        second = subprocess.run([sys.executable, "-m", "subtitles.web", "--port", "4502"], capture_output=True, text=True,
                                encoding="utf-8", env=env, timeout=60)
        assert second.returncode == single.ALREADY_RUNNING
        assert "http://127.0.0.1:4501/" in second.stderr and f"pid {os.getpid()}" in second.stderr
        try:
            single.hold(4503)
            raise AssertionError("taken twice")
        except single.AlreadyRunning as e:
            assert e.info == {"port": 4501, "pid": os.getpid()}
    finally:
        held.close()
    assert single.running() is None                     # its holder gone: free again
    single.hold(4504).close()
