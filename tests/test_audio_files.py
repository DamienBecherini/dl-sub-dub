"""An audio file (a podcast, an interview) as a source: named as a sound, its plain text next to its subtitles, its
dubbed versions next to it (or one .mka with every track), never replaced."""
from types import SimpleNamespace

from subtitles import cleanup, dubbing, formats, muxing, pipeline, source, steps
from subtitles.project import Item
from subtitles.project import settings as project_settings
from subtitles.project.choices import normalized, until_of

SRT = """1
00:00:00,000 --> 00:00:02,000
A green dot
means everything's fine.

2
00:00:02,100 --> 00:00:04,000
Orange: something to check.

3
00:00:07,000 --> 00:00:09,000
Silence isn't success.
"""


def test_an_audio_file_by_its_extension():
    assert source.is_audio_file("D:/Podcasts/Episode 1.MP3") and source.is_audio_file("talk.opus")
    assert not source.is_audio_file("talk.mp4") and not source.is_audio_file("https://example.org/episode.mp3")
    assert Item("D:/Podcasts/Episode 1.mp3").is_audio and not Item("D:/Videos/Talk.mkv").is_audio
    assert not Item("https://example.org/watch?v=1").is_audio                     # an address: a video until downloaded


def test_the_plain_text_of_a_sound_in_paragraphs():
    assert formats.plain_text(SRT) == ("A green dot means everything's fine. Orange: something to check.\n\n"
                                       "Silence isn't success.\n")                  # 3 s of silence: a new paragraph
    assert formats.plain_text("") == ""


def test_the_plain_text_in_the_working_folder_goes_with_the_subtitles_when_cleaned(tmp_path):
    for name in ("Episode.fr.srt", "Episode.fr.txt", "log-20261125-1102-abc.txt"):
        (tmp_path / name).write_text("x", encoding="utf-8")
    cleanup.clean_folder(tmp_path, {**cleanup.DEFAULTS, "audio": False, "subtitles": True}, lambda *_: None)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["log-20261125-1102-abc.txt"]   # the logs stay


def test_where_the_dubbing_of_a_sound_goes():
    assert steps.mkv_path("D:/P/Episode.mp3").name == "Episode.multi.mka"
    assert steps.mkv_path("D:/V/Talk.mp4").name == "Talk.multi.mkv"
    assert steps.dubbed_copy("D:/P/Episode.mp3", "en").name == "Episode.en.m4a"
    assert steps.audio_output("mka") == "mka" and steps.audio_output("wav") == "m4a" and steps.audio_output(None) == "m4a"


def test_what_the_disk_shows_done_for_a_sound(tmp_path):
    work, sound = tmp_path / "work", tmp_path / "Episode.mp3"
    sound.write_bytes(b"x")
    steps.mux_mark(work).parent.mkdir(parents=True)
    steps.mux_mark(work).write_text('{"languages": ["en", "de"]}', encoding="utf-8")
    steps.dubbed_copy(sound, "en").write_bytes(b"x")
    done = steps.observe(work, sound, ["en", "de"], "fr", set(), ["en", "de"])
    assert not done["muxed"] and done["final"] == ""                              # one of its two dubbed versions only
    steps.dubbed_copy(sound, "de").write_bytes(b"x")
    done = steps.observe(work, sound, ["en", "de"], "fr", set(), ["en", "de"])
    assert done["muxed"] and done["final"] == str(steps.dubbed_copy(sound, "en"))
    steps.mkv_path(sound).write_bytes(b"x")                                       # its .mka: opened first
    assert steps.observe(work, sound, ["en", "de"], "fr", set(), ["en", "de"])["final"] == str(steps.mkv_path(sound))


def _sound(tmp_path, monkeypatch, output):
    voices = {c: steps.dubbing_file(tmp_path / "work", c) for c in ("en", "de")}
    for v in voices.values():
        v.parent.mkdir(parents=True, exist_ok=True)
        v.write_bytes(b"voice " + v.stem.encode())
    dubbed = []
    monkeypatch.setattr(dubbing, "dub", lambda cfg, video, work, src, srt, target, *a, **k: dubbed.append(target) or voices[target])
    monkeypatch.setattr(dubbing, "clear_temporary", lambda work: None)
    monkeypatch.setattr(pipeline, "_integrate", lambda *a: (_ for _ in ()).throw(AssertionError("a sound is never replaced")))
    files = [SimpleNamespace(language="fr", path=tmp_path / "Episode.fr.srt", translated=False),
             SimpleNamespace(language="en", path=tmp_path / "Episode.en.srt", translated=True),
             SimpleNamespace(language="de", path=tmp_path / "Episode.de.srt", translated=True)]
    r, p = SimpleNamespace(redo=False, cfg={}, audio_output=output), SimpleNamespace(work=tmp_path / "work")
    sound = tmp_path / "Episode.mp3"
    sound.write_bytes(b"sound")
    return r, p, SimpleNamespace(video=sound, language="fr", files=files), dubbed


def test_a_sound_dubbed_gets_its_dubbed_versions_next_to_it(tmp_path, monkeypatch):
    r, p, res, dubbed = _sound(tmp_path, monkeypatch, "m4a")
    said = []
    out = pipeline.dub_and_mux(r, p, res, "mux", log=said.append, replace=True)       # replace asked: not for a sound
    assert [steps.dubbed_copy(res.video, c).read_bytes() for c in ("en", "de")] == [b"voice en", b"voice de"]
    assert out["copies"] == [str(steps.dubbed_copy(res.video, c)) for c in ("en", "de")]
    assert steps.muxed_languages(p.work) == ["en", "de"] and not steps.mkv_path(res.video).exists()
    assert not list(tmp_path.glob("*.part"))
    dubbed.clear()
    assert pipeline.dub_and_mux(r, p, res, "mux", log=said.append)["copies"]     # made: nothing again
    assert not dubbed


def test_a_sound_dubbed_into_one_mka(tmp_path, monkeypatch):
    r, p, res, _ = _sound(tmp_path, monkeypatch, "mka")
    made = []
    monkeypatch.setattr(muxing, "mux", lambda video, dubbed, target, spoken, subs, log, redo, **k: made.append(dubbed) or steps.mkv_path(video))
    out = pipeline.dub_and_mux(r, p, res, "mux", log=lambda *_: None, replace=True)
    assert out["mkv"].endswith("Episode.multi.mka") and [c for c, _ in made[0]] == ["en", "de"]
    assert not steps.dubbed_copy(res.video, "en").exists()


def test_a_sound_dubbed_always_goes_to_its_final_file():
    sound, video = Item("D:/P/Episode.mp3"), Item("D:/V/Talk.mp4", overrides={"mkv": False})
    assert until_of(sound, "dubbing") == "mux" and until_of(sound, "translation") == "translation"
    assert until_of(video, "mux") == "dubbing"                                     # a video keeps its own choice


def test_the_settings_of_the_audio_files():
    assert normalized({"audio_output": "wav", "audio_text": 0}) == {"audio_output": "m4a", "audio_text": False}
    assert {"audio_output", "audio_text"} <= project_settings.PROJECT_KEYS and "audio_output" in project_settings.ITEM_KEYS
    assert project_settings.starting({"projects": {"audio_output": "mka", "audio_text": False}}) == {"audio_output": "mka", "audio_text": False}
    assert project_settings.starting({"projects": {"audio_output": "m4a", "audio_text": True}}) == {}       # the defaults: not written
    d = project_settings.defaults({})
    assert d["audio_output"] == "m4a" and d["audio_text"] is True
