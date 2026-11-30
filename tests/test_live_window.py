"""« Subtitles on top », the service's side (web/live_window.py): the settings checked and saved, the window program
(subtitles/overlay.py, tests/test_overlay.py) started once and brought to the front after, the page told when PySide6
is missing."""
import sys
from pathlib import Path

import tomllib

from subtitles import config
from subtitles.web import live_window

ROOT = Path(__file__).resolve().parents[1]


def test_the_defaults_are_those_of_the_settings_file():
    table = tomllib.loads((ROOT / "subtitles" / "config.toml").read_text(encoding="utf-8"))["live"]["window"]
    assert table == live_window.DEFAULTS


def test_each_setting_is_checked():
    assert live_window.clean({}) == live_window.DEFAULTS
    got = live_window.clean({"animation": "spin", "colors": "pink", "size": 300, "linger_s": 0, "opacity": "0.333",
                             "mine": "yes", "original": True, "other": 1})
    assert got == {**live_window.DEFAULTS, "size": 48, "linger_s": 3, "opacity": 0.33, "original": True}    # "other": dropped
    base = {**live_window.DEFAULTS, "colors": "dark"}
    assert live_window.clean({"size": 20}, base) == {**base, "size": 20}                                    # the rest kept


def test_a_change_is_saved_with_the_rest(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "USER_FILE", tmp_path / "config.json")
    assert live_window.save({"opacity": 0.4}) == {**live_window.DEFAULTS, "opacity": 0.4}
    assert live_window.save({"colors": "dark"}) == {**live_window.DEFAULTS, "opacity": 0.4, "colors": "dark"}
    assert config.load()["live"]["window"]["opacity"] == 0.4 and config.load()["live"]["keep"] is True


def test_the_window_is_started_once_then_brought_to_the_front(monkeypatch):
    started, fronted = [], []

    class Process:
        pid, alive = 42, True

        def __init__(self, command, **kw):
            started.append((command, kw))

        def poll(self):
            return None if self.alive else 0

        def terminate(self):
            self.alive = False
    monkeypatch.setattr(live_window.subprocess, "Popen", Process)
    monkeypatch.setattr(live_window, "front", fronted.append)
    monkeypatch.setattr(live_window.Overlay, "possible", staticmethod(lambda: True))
    o = live_window.Overlay()
    assert o.open(4420, "Sous-titres") == "opened"
    (command, kw), = started
    assert command == [sys.executable, "-m", "subtitles.overlay", "--port", "4420", "--title", "Sous-titres", "--language", ""]
    assert Path(kw["cwd"], "subtitles", "overlay.py").is_file()           # where the package is, whatever the folder
    assert o.open(4420, "Sous-titres") == "shown" and fronted == ["Sous-titres"] and len(started) == 1
    o.close()
    assert o.open(4420, "Sous-titres") == "opened" and len(started) == 2     # closed meanwhile: started again
    monkeypatch.setattr(live_window.Overlay, "possible", staticmethod(lambda: False))
    assert live_window.Overlay().open(4420, "Sous-titres") == ""             # no pywebview: the page opens one itself
