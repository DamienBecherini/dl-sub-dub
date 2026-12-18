"""The voices that dub a video, behind one port: OmniVoice as before, Pocket TTS on the processor (a sentence too long
for its room is said faster; the voices of the video are cloned only when the job says so and the engine can)."""
import json
import sys
import types
from pathlib import Path

import pytest

from subtitles import bricks, dubbing, voices

sys.path.insert(0, str(Path(bricks.__file__).resolve().parent))      # the programs of the voices import their neighbours by name
import dubbing_voices as dv  # noqa: E402


# --- a sentence and its room ---
def test_a_sentence_that_holds_in_its_room_is_left_as_it_is():
    assert dv.tempo_for(2.0, 3.0) == 1.0 and dv.tempo_for(3.0, 3.0) == 1.0
    assert dv.tempo_for(3.05, 3.0) == 1.0                                # three hundredths over: nobody hears it
    assert dv.tempo_for(2.0, 0) == 1.0                                   # no room known: nothing to fit to


def test_a_sentence_too_long_is_said_faster_but_never_too_fast():
    assert dv.tempo_for(3.6, 3.0) == pytest.approx(1.2)
    assert dv.tempo_for(9.0, 3.0) == dv.FASTEST                          # beyond: it runs over, said as fast as one can follow


def test_faster_asks_ffmpeg_for_the_tempo_and_keeps_the_pitch():
    np = pytest.importorskip("numpy")
    asked = []

    def run(args, input, **_k):  # noqa: A002 (the name subprocess.run gives it)
        asked.append(args)
        return types.SimpleNamespace(stdout=input[: len(input) // 2])

    audio = np.ones(dv.RATE * 4, dtype=np.float32)
    assert dv.faster(audio, 5.0, run=run) is audio and not asked          # it holds: ffmpeg is not even started
    out = dv.faster(audio, 3.2, run=run)
    assert "atempo=1.250" in asked[0] and asked[0][0] == "ffmpeg" and len(out) == len(audio) // 2


def test_the_silence_around_a_sentence_does_not_count_in_its_length():
    np = pytest.importorskip("numpy")
    audio = np.concatenate([np.zeros(dv.RATE), np.full(dv.RATE, 0.5), np.zeros(2 * dv.RATE)]).astype(np.float32)
    kept = dv.trimmed(audio)
    assert len(kept) == dv.RATE + 2 * int(dv.EDGE_S * dv.RATE)
    silence = np.zeros(100, dtype=np.float32)
    assert dv.trimmed(silence) is silence                                 # nothing said: nothing to cut


def test_a_neutral_voice_of_pocket_tts_is_an_address_a_file_or_a_voice_of_kyutai():
    assert dv.pocket_voice("") == dv.POCKET_VOICES.format(voice=dv.POCKET_NEUTRAL)
    assert dv.pocket_voice("someone/calm").startswith("hf://kyutai/tts-voices/someone/calm.wav@")
    assert dv.pocket_voice("D:/voices/me.wav") == "D:/voices/me.wav" and dv.pocket_voice("https://x/y") == "https://x/y"


# --- Pocket TTS, with a model in its place ---
class _Sound:
    def __init__(self, seconds):
        self.seconds = seconds

    def detach(self):
        return self

    def cpu(self):
        return self

    def numpy(self):
        import numpy as np
        return np.full(int(self.seconds * dv.RATE), 0.5, dtype=np.float32)


class _Model:
    sample_rate = dv.RATE

    def __init__(self, clones):
        self.clones, self.said = clones, []

    def get_state_for_audio_prompt(self, ref):
        if not self.clones and ref != dv.POCKET_READY_MADE:
            raise ValueError("We could not download the weights for the model with voice cloning")
        return f"print of {ref}"

    def generate_audio(self, state, text):
        self.said.append((state, text))
        return _Sound(2.0)


def pocket(monkeypatch, clones=True, language="fr", **job):
    loaded = []

    class TTSModel:
        @staticmethod
        def load_model(language):
            loaded.append(language)
            return _Model(clones)

    monkeypatch.setitem(sys.modules, "pocket_tts", types.SimpleNamespace(TTSModel=TTSModel))
    return dv.PocketDub({"language": language, **job}, "cpu", Path("."), lambda *_a, **_k: None), loaded


def test_pocket_tts_refuses_a_language_it_does_not_speak_before_loading_anything(monkeypatch):
    with pytest.raises(SystemExit) as stop:
        pocket(monkeypatch, language="ja")
    assert "ja" in str(stop.value) and "fr, de" in str(stop.value)


def test_pocket_tts_says_whether_it_can_clone_here(monkeypatch):
    with_weights, loaded = pocket(monkeypatch, clones=True)
    assert with_weights.clones("ref.wav") is True and loaded == ["french"]
    without, _ = pocket(monkeypatch, clones=False)
    assert without.clones("ref.wav") is False                            # the conditions not accepted, or no sign-in


def test_pocket_tts_clones_the_passage_or_says_it_with_its_neutral_voice(monkeypatch):
    pytest.importorskip("numpy")
    voice, loaded = pocket(monkeypatch, clones=True)
    cloned = voice.say("Bonjour.", "fr", "passage.wav", "Hello.", 2.5, 3.0)
    neutral = voice.say("Bonsoir.", "fr", None, None, 2.5, 3.0)
    said = voice.model_of("fr").said
    assert said == [("print of passage.wav", "Bonjour."), (f"print of {dv.pocket_voice('')}", "Bonsoir.")] and loaded == ["french"]
    assert len(cloned) == len(neutral) == 2 * dv.RATE                     # 2 s said, 3 s of room: as it is


def test_the_neutral_voice_of_pocket_tts_needs_no_account_in_a_dubbing_either(monkeypatch):
    pytest.importorskip("numpy")
    voice, _ = pocket(monkeypatch, clones=False)
    voice.say("Bonsoir.", "fr", None, None, 2.5, 3.0)
    assert voice.model_of("fr").said == [(f"print of {dv.POCKET_READY_MADE}", "Bonsoir.")]


def test_a_sentence_is_named_after_the_engine_and_the_kind_of_voice(monkeypatch):
    voice, _ = pocket(monkeypatch, neutral_voice="someone/calm")
    assert voice.identity(True) != voice.identity(False) and "someone/calm" in voice.identity(False)
    omni = object.__new__(dv.OmniVoiceDub)
    omni.name = "k2-fsa/OmniVoice"
    assert omni.identity(True) == "k2-fsa/OmniVoice"                      # as before the port: a dubbing stopped then takes its sentences
    assert omni.identity(False) not in (omni.identity(True), voice.identity(False))
    assert set(dv.VOICES) == set(voices.DUBS)                             # every type that dubs has its adapter


# --- what the job says ---
def job_of(tmp_path, monkeypatch, table: dict, code: str = "fr") -> dict:
    tmp_path.mkdir(parents=True, exist_ok=True)
    p = tmp_path / "fake.py"
    p.write_text("import json, sys\nt = json.loads(sys.stdin.readline())\nopen(t['output'], 'w', encoding='utf-8').write(json.dumps(t))\n", encoding="utf-8")
    monkeypatch.setattr(dubbing, "WORKER", p)
    cfg = {"dubbing": {"enabled": True, "command": [sys.executable], **table}}
    return json.loads(dubbing.dub(cfg, Path("v.mp4"), tmp_path, Path("a.srt"), Path("b.srt"), code, log=lambda _m: None).read_text(encoding="utf-8"))


def test_no_engine_clones_the_voices_of_a_video_unless_told(tmp_path, monkeypatch):
    before = job_of(tmp_path / "a", monkeypatch, {"model": "m"})          # a table written before the types: an OmniVoice
    assert (before["engine"], before["clone"], before["model"], before["steps"]) == ("omnivoice", False, "m", 32)
    quiet = job_of(tmp_path / "b", monkeypatch, {"type": "pocket", "neutral_voice": "someone/calm"})
    assert (quiet["engine"], quiet["clone"], quiet["neutral_voice"]) == ("pocket", False, "someone/calm")
    assert job_of(tmp_path / "c", monkeypatch, {"type": "pocket", "clone": True})["clone"] is True
    assert job_of(tmp_path / "d", monkeypatch, {"model": "m", "clone": True})["clone"] is True


def test_a_language_pocket_tts_does_not_speak_is_said_before_any_work(tmp_path, monkeypatch):
    with pytest.raises(dubbing.DubbingError) as said:
        job_of(tmp_path, monkeypatch, {"type": "pocket"}, code="ja")
    assert "Pocket TTS" in str(said.value) and "ja" in str(said.value)
    assert not list(tmp_path.rglob("*.m4a"))                              # nothing was started


def test_pocket_tts_is_set_up_for_the_dubbing_without_a_model():
    table = {"enabled": True, "command": ["python"]}
    assert not dubbing.available({"dubbing": table})                      # an OmniVoice needs its model
    assert dubbing.available({"dubbing": {**table, "type": "pocket"}})


def test_the_dubbing_table_takes_the_type_of_its_engine():
    cfg = {"voices": [{"id": "pocket", "type": "pocket", "command": ["py"], "neutral_voice": "someone/calm"},
                      {"id": "omni", "type": "omnivoice", "command": ["py"], "model": "m"}],
           "dubbing": {"engine": "pocket"}}
    assert voices.roles(cfg)["dubbing"] == "pocket"
    table = voices.apply(cfg)["dubbing"]
    assert (table["type"], table["neutral_voice"], table["enabled"], table["model"]) == ("pocket", "someone/calm", True, "")
    cfg["dubbing"]["engine"] = "omni"
    table = voices.apply(cfg)["dubbing"]
    assert (table["type"], table["model"], table["steps"]) == ("omnivoice", "m", 32)
