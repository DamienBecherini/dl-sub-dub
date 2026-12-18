"""A local translation model started on demand: by a supervision (one model at a time, which one: `engine`), or from here
by its `command` when there is no supervision or when it does not answer."""
import io
import json
import urllib.error

import pytest

from subtitles import local_transcription, translation

ENTRY = {"id": "live", "type": "openai", "url": "http://127.0.0.1:8082", "model": "m", "supervision": "http://127.0.0.1:8300",
         "engine": "qwen4", "stop_after": True}


class Supervision:
    """Stands for the local AI module and for the model it starts."""

    def __init__(self, state="stopped", engine="llamacpp", refuse="", down=False):
        self.state, self.engine, self.refuse, self.down = state, engine, refuse, down
        self.calls = []

    def __call__(self, url, data=None, key=None, timeout=0):
        if url.endswith("/v1/models"):
            if self.state == "ready" and self.engine == "qwen4":
                return {}
            raise urllib.error.URLError("nobody")
        if self.down:
            raise urllib.error.URLError("no supervision")
        if data is not None:
            self.calls.append((url.rsplit("/", 1)[1], data))
        if url.endswith("/start"):
            if self.refuse:
                raise urllib.error.HTTPError(url, 400, "no", {}, io.BytesIO(json.dumps({"error": self.refuse}).encode()))
            self.state, self.engine = "starting", data.get("engine", "llamacpp")
            return self.answer()
        if url.endswith("/stop"):
            self.state = "stopped"
        return self.answer()

    def answer(self):
        return {"state": self.state, "engine": self.engine, "engines": [{"id": "llamacpp", "name": "The other model"}]}


@pytest.fixture
def module(monkeypatch):
    def make(**given):
        s = Supervision(**given)
        monkeypatch.setattr(translation, "_json", s)
        monkeypatch.setattr(translation.time, "sleep", lambda _s: setattr(s, "state", "ready" if s.state == "starting" else s.state))
        return s
    return make


class Server:
    def __init__(self):
        self.started = self.stopped = 0

    def ensure(self, log, wait_s=0):
        self.started += 1
        return True

    def running_here(self):
        return self.started > self.stopped

    def stop(self):
        self.stopped += 1


@pytest.fixture
def server(monkeypatch):
    s = Server()
    monkeypatch.setattr(local_transcription.LocalServer, "for_engine", classmethod(lambda cls, m: s))
    return s


def test_the_engine_asked_is_started_then_stopped(module):
    s = module()
    t = translation.create(ENTRY)
    t.prepare()
    t.finish()
    t.finish()                                                     # once
    assert s.calls == [("start", {"engine": "qwen4"}), ("stop", {"engine": "qwen4"})]


def test_without_an_engine_the_call_is_as_before(module):
    s = module(engine="qwen4")
    s.answer = lambda: {"state": s.state}                          # a supervision that says nothing of its engines
    with pytest.raises(translation.TranslationError):
        translation.create({k: v for k, v in ENTRY.items() if k != "engine"}).prepare(wait_s=0)
    assert s.calls == [("start", {})]


def test_a_model_already_there_is_left_running(module):
    s = module(state="ready", engine="qwen4")
    t = translation.create(ENTRY)
    t.prepare()
    t.finish()
    assert s.calls == []


def test_another_model_running_is_said_and_left_alone(module, server):
    s = module(state="ready", engine="llamacpp")
    with pytest.raises(translation.TranslationError, match="The other model"):
        translation.create({**ENTRY, "command": ["a-model"]}).prepare()
    assert s.calls == [] and server.started == 0                    # nor started beside it, on the same card


def test_the_reason_of_a_refusal_is_shown(module, server):
    module(refuse="5.9 GB needed, 4.0 left")
    with pytest.raises(translation.TranslationError, match="4.0 left"):
        translation.create({**ENTRY, "command": ["a-model"]}).prepare()
    assert server.started == 0


def test_two_asked_at_the_same_moment(module):
    """The two directions of a video call: the second start is refused, the model is the one both want."""
    s = module(refuse="already running")
    calls = []

    def both(url, data=None, key=None, timeout=0):
        if url.endswith("/start"):
            calls.append(url)
            s.state, s.engine = "starting", "qwen4"                 # the other direction was first
        return Supervision.__call__(s, url, data, key, timeout)
    translation._json, before = both, translation._json
    try:
        t = translation.create(ENTRY)
        t.prepare()
        t.finish()
    finally:
        translation._json = before
    assert len(calls) == 1 and [c for c, _ in s.calls] == ["start"]  # the one that started it stops it


def test_a_model_that_dies_while_loading_is_not_waited_for(module, monkeypatch):
    s = module()
    monkeypatch.setattr(translation.time, "sleep", lambda _s: setattr(s, "state", "safety_stop"))
    with pytest.raises(translation.TranslationError):
        translation.create(ENTRY).prepare()


def test_supervision_down_the_command_is_used(module, server):
    s = module(down=True)
    t = translation.create({**ENTRY, "command": ["a-model"]})
    t.prepare()
    t.finish()
    assert (server.started, server.stopped, s.calls) == (1, 1, [])
    with pytest.raises(translation.TranslationError, match="8300"):
        translation.create(ENTRY).prepare()
