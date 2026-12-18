"""The card kept from overheating under a local model started from here (heat.py): what the card says of itself
decides, a moment near its limit is let through, and the model stopped says why to whoever asks it next."""
import threading
import time

import pytest

from subtitles import heat, local_transcription, translation


def test_what_the_card_says_is_read_and_a_card_that_says_nothing_is_left_alone():
    assert heat.parse("71, 16") == (71, 16) and heat.parse("86, 1\n") == (86, 1)
    assert heat.parse("71, [N/A]") is None and heat.parse("") is None      # no margin said: its own protection only


def test_a_moment_near_the_limit_is_let_through_and_staying_there_stops():
    g = heat.Guard(lambda *a: None, margin_c=3, hold_s=15)
    assert not g.too_hot((70, 17), 0)
    assert not g.too_hot((85, 2), 10)                                      # near: the count starts
    assert not g.too_hot((85, 2), 20)
    assert not g.too_hot((80, 7), 22)                                      # cooled: forgotten
    assert not g.too_hot((85, 3), 30) and not g.too_hot((86, 1), 44)
    assert g.too_hot((86, 1), 45)                                          # 15 s near the limit
    assert heat.Guard(lambda *a: None).too_hot((88, 0), 0)                 # no margin left: at once
    assert not heat.Guard(lambda *a: None).too_hot(None, 0)                # nothing read: never stopped for that
    assert heat.near((85, 3)) and heat.near((88, 0)) and not heat.near((80, 4)) and not heat.near(None)


def test_the_watch_calls_once_and_ends():
    readings = iter([(70, 17), (88, 0), (88, 0), (88, 0)])
    called = []
    done = threading.Event()
    g = heat.Guard(lambda t, m: (called.append((t, m)), done.set()), read=lambda: next(readings, (88, 0)), every_s=0.01).start()
    assert done.wait(5)
    time.sleep(0.1)
    assert called == [(88, 0)] and not g._thread.is_alive()


def test_a_model_stopped_for_the_heat_says_so_and_waits_before_starting_again(monkeypatch):
    server = local_transcription.LocalServer({"id": "qwen", "type": "openai", "url": "http://127.0.0.1:9", "command": ["never-run"]})
    assert server.watch_heat
    assert not local_transcription.LocalServer({"id": "t", "url": "http://127.0.0.1:9", "command": ["x"]}).watch_heat   # a transcription server
    monkeypatch.setattr(local_transcription, "_responds", lambda url: False)
    server._overheated(87, 1)
    with pytest.raises(local_transcription.LocalServerError, match="87 °C"):
        server.ensure(lambda m: None, wait_s=1)                            # nothing started: the card cools first

    tr = translation.OpenAITranslator({"id": "qwen", "type": "openai", "url": "http://127.0.0.1:9", "model": "m"})
    tr.server = server
    with pytest.raises(translation.TranslationError, match="87 °C"):       # the sentence under way: the reason, not "unreachable"
        tr.complete("system", "request")

    server.too_hot = (server.too_hot[0], time.time() - heat.COOL_S - 1)    # two minutes later: it may start again
    started = []
    monkeypatch.setattr(local_transcription.subprocess, "Popen", lambda *a, **k: started.append(a) or (_ for _ in ()).throw(OSError("no such program")))
    with pytest.raises(OSError):
        server.ensure(lambda m: None, wait_s=1)
    assert started and server.too_hot is None                              # a failure from here is not said to be the heat


def test_the_watch_ends_with_the_model_it_watches(monkeypatch):
    """A model that dies by itself leaves no watch behind: one would stop the next model for a card heated by a game."""
    alive, hot = [True], []
    guard = heat.Guard(lambda t, m: hot.append(t), read=lambda: (88, 0), every_s=0.01, alive=lambda: alive[0])
    alive[0] = False
    guard.start()
    guard._thread.join(timeout=5)
    assert not guard._thread.is_alive() and hot == []

    class Process:
        returncode = 1

        def __init__(self, *a, **k):
            pass

        def poll(self):
            return 1                                                       # dead at once
    made, real = [], heat.Guard
    monkeypatch.setattr(local_transcription, "_responds", lambda url: False)
    monkeypatch.setattr(local_transcription.subprocess, "Popen", Process)
    monkeypatch.setattr(local_transcription.heat, "Guard", lambda on_hot, alive: made.append(real(on_hot, read=lambda: None, every_s=0.01, alive=alive)) or made[-1])
    server = local_transcription.LocalServer({"id": "q", "type": "openai", "url": "http://127.0.0.1:9", "command": ["x"]})
    for _ in range(2):
        with pytest.raises(local_transcription.LocalServerError):
            server.ensure(lambda m: None, wait_s=5)
    assert len(made) == 2
    for guard in made:
        guard._thread.join(timeout=5)
        assert not guard._thread.is_alive()
