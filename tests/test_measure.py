"""The engines of a tab measured together (measure.py), and the two commands of `python -m subtitles.setup` that act
(--measure, --install). No model runs: each engine is a false one that says what it was asked."""
import json

import pytest

from subtitles import bricks, config, gpu, heat, i18n, measure, setup, transcription, translation
from subtitles import voice

CFG = {"target_languages": ["fr"], "active_transcription": "t", "active_translator": "local",
       "transcriptions": [{"id": "t", "name": "Listening", "url": "http://127.0.0.1:8000"}],
       "translators": [{"id": "local", "type": "openai", "name": "Local model", "url": "http://127.0.0.1:8080", "model": "m"},
                       {"id": "none", "type": "none"}],
       "voices": [{"id": "pocket", "type": "pocket", "name": "Pocket TTS", "command": ["python"]}],
       "conversation": {"voice_engine": "pocket"}, "table": {}}


class Translator:
    asked, finished = [], 0

    def prepare(self):
        pass

    def complete(self, system, request, schema=None, effort=None):
        Translator.asked.append((system, request))
        return f"FR {request}"

    def finish(self):
        Translator.finished += 1


@pytest.fixture
def engines(monkeypatch):
    Translator.asked, Translator.finished = [], 0
    card = {"memory": (6900, 8151), "heat": (62, 25)}
    monkeypatch.setattr(translation, "create", lambda m, log: Translator())
    monkeypatch.setattr(voice, "test", lambda engine, folder, language: {"ok": True, "loaded_s": 3.2, "sentence_s": 0.5, "engine": "pocket"})
    monkeypatch.setattr(transcription, "transcribe", lambda url, wav, language, timeout_s=0, key="": {
        "words": [{"word": w} for w in "Hello this is a test of the choice".split()]})
    monkeypatch.setattr(gpu, "read_memory", lambda: card["memory"])
    monkeypatch.setattr(heat, "read", lambda: card["heat"])
    monkeypatch.setattr(measure.time, "sleep", lambda s: None)
    return card


def test_every_engine_of_the_tab_is_measured_and_the_card_read_at_its_highest(engines):
    r = measure.measure(CFG, "table", log=lambda m: None)
    assert r["translation"]["ok"] and len(r["translation"]["samples"]) == 5 and r["translation"]["samples"][0][1].startswith("FR Guten Abend")
    assert "French" in Translator.asked[0][0] and Translator.finished == 1          # asked in German, for French; the model freed at the end
    assert r["voice"]["ok"] and r["voice"]["sentence_s"] == 0.5 and "file" not in r["voice"]
    assert r["transcription"]["ok"] and (r["transcription"]["words_right"], r["transcription"]["words"]) == (7, 8)
    assert r["card"] == {"peak_mib": 6900, "total_mib": 8151, "hottest_c": 62, "margin_c": 25, "fits": True}
    json.dumps(r)


def test_a_card_almost_full_is_said_too_tight(engines):
    engines["memory"] = (7900, 8151)
    r = measure.measure(CFG, "table", log=lambda m: None)
    assert r["card"]["fits"] is False
    i18n.set_language("fr")
    assert "trop juste" in measure.text(r) and "7,7 Go" in measure.text(r)


def test_a_card_at_its_limit_stops_the_measure_and_frees_the_model(engines):
    engines["heat"] = (88, 0)
    r = measure.measure(CFG, "table", log=lambda m: None)
    assert not r["translation"]["ok"] and "temp" in r["translation"]["detail"] and len(Translator.asked) < 5
    assert Translator.finished == 1


def test_a_dubbing_voice_made_for_the_card_is_not_said_failed_without_one(engines, monkeypatch):
    """`--measure videos` said « OmniVoice · failed: no graphics card » on a machine where the dubbing works (18/12/2026)."""
    monkeypatch.setattr(voice, "test", lambda engine, folder, language: {"ok": False, "detail": "OmniVoice: RuntimeError: no graphics card"})
    omni = {"id": "omni", "type": "omnivoice", "name": "OmniVoice", "command": ["python"], "model": "m"}
    cfg = {**CFG, "active_translator": "none", "voices": [omni], "dubbing": {"engine": "omni"}, "conversation": {"voice_engine": "omni"}}
    videos = measure.measure(cfg, "videos", log=lambda m: None)
    assert videos["voice"]["ok"] is False and videos["voice"]["why"] == "dub_on_processor"
    i18n.set_language("en")
    said = measure.text(videos)
    assert "dubs on the processor" in said and "failed" not in said
    live = measure.measure(cfg, "conversation", log=lambda m: None)     # live, it does not speak without a card: a failure
    assert "why" not in live["voice"] and "failed" in measure.text(live)


def test_an_engine_that_fails_is_said_and_the_others_still_measured(engines, monkeypatch):
    def refuses(url, wav, language, timeout_s=0, key=""):
        raise transcription.TranscriptionError("server down")
    monkeypatch.setattr(transcription, "transcribe", refuses)
    cfg = {**CFG, "active_translator": "none"}
    r = measure.measure(cfg, "conversation", log=lambda m: None)
    assert r["translation"] is None and r["voice"]["ok"] and r["transcription"] == {"name": "Listening", "ok": False, "detail": "server down", "loaded_s": 0.0}
    for code in ("fr", "en"):
        i18n.set_language(code)
        text = measure.text(r)
        assert "server down" in text and "measure." not in text and "setup." not in text


DUBBED = {**CFG, "voices": [*CFG["voices"], {"id": "omnivoice", "type": "omnivoice", "name": "OmniVoice", "command": ["python"], "model": "m"}],
          "dubbing": {"enabled": True, "engine": "omnivoice", "command": ["python"], "model": "m"}}


def test_the_videos_are_measured_one_step_at_a_time_with_the_voice_that_dubs(engines, monkeypatch):
    order = []
    monkeypatch.setattr(Translator, "finish", lambda self: order.append("model freed"))
    monkeypatch.setattr(gpu, "free", lambda cfg, m, log: order.append("card freed") or True)
    monkeypatch.setattr(gpu, "restore", lambda cfg, log: order.append("restored"))
    monkeypatch.setattr(voice, "test", lambda engine, folder, language: order.append("voice " + engine["id"]) or {"ok": True, "loaded_s": 9.0, "sentence_s": 1.2})
    r = measure.measure(DUBBED, "videos", log=lambda m: None)
    assert order == ["model freed", "card freed", "voice omnivoice", "restored"]       # the translation, the card given back, then the dubbing's voice
    assert r["together"] is False and r["translation"]["ok"] and r["translation"]["freed"] is True and r["voice"]["name"] == "OmniVoice"
    assert len(Translator.asked) == 5 and r["transcription"]["ok"]
    i18n.set_language("en")
    assert "one step at a time" in measure.text(r) and "stayed loaded" not in measure.text(r)

    monkeypatch.setattr(gpu, "free", lambda cfg, m, log: False)           # a model only its user can stop
    r = measure.measure(DUBBED, "videos", log=lambda m: None)
    assert r["translation"]["freed"] is False and "stayed loaded" in measure.text(r)

    order.clear()                                                        # the setting says both fit: measured together, like a live tab
    r = measure.measure({**DUBBED, "dubbing": {**DUBBED["dubbing"], "gpu_sharing": "together"}}, "videos", log=lambda m: None)
    assert r["together"] is True and order == ["voice omnivoice", "model freed"] and "freed" not in r["translation"]
    order.clear()
    assert measure.measure(DUBBED, "conversation", log=lambda m: None)["together"] is True and order[0] == "voice pocket"
    assert measure.measure(CFG, "videos", log=lambda m: None)["voice"] is None       # no dubbing set up: not the voice of the Conversation


def test_the_command_says_what_an_installation_would_do_and_does_it_only_with_yes(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(config, "USER_FILE", tmp_path / "config.json")
    monkeypatch.setattr(bricks, "root", lambda: tmp_path / "models")
    ran = []
    monkeypatch.setattr(bricks, "run", lambda p, **k: ran.append(p["brick"]))
    setup.main(["--install", "pocket-tts"])
    out = capsys.readouterr().out
    assert ran == [] and not (tmp_path / "config.json").exists() and "--yes" in out and "Pocket TTS" in out
    setup.main(["--install", "pocket-tts", "--yes"])
    assert ran == ["pocket-tts"] and config.load()["conversation"]["voice_engine"] == "pocket"
    with pytest.raises(SystemExit):
        setup.main(["--install", "nothing"])
