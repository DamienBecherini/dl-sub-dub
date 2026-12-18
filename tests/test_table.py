"""The Around the table tab, without its page: the sound cut where the voice changes (table_cut), the people found from
their voices and named by pointing (table_people), the voices kept 7 days at most, the translation as it is written
(table_translation, a false server), who speaks (web/table_speakers, a false program), and the table itself (web/table,
every engine false, the sound given block by block)."""
import http.server
import json
import socket
import sys
import threading
import time
from types import SimpleNamespace

import pytest

np = pytest.importorskip("numpy")

from subtitles import config, live_audio, local_transcription, table_cut, table_people, table_translation, translation  # noqa: E402
from subtitles.web import service, table_speakers  # noqa: E402
from subtitles.web import table as table_module  # noqa: E402
from subtitles.web.table import Table, TableError, Tables  # noqa: E402

RATE, BLOCK = live_audio.RATE, live_audio.BLOCK


def until(condition, seconds=10):
    end = time.time() + seconds
    while not (got := condition()):
        assert time.time() < end, "it never came"
        time.sleep(0.01)
    return got


def tone(seconds, level=0.1):
    return (level * np.sin(2 * np.pi * 220 * np.arange(round(seconds * RATE)) / RATE)).astype(np.float32)


def voices_at(*stretches):
    """Who speaks, 10 ms a row: (seconds, voice or None or a tuple of voices) one after the other."""
    rows = []
    for seconds, who in stretches:
        p = np.full((round(seconds * 100), table_cut.VOICES), 0.02, np.float32)
        for v in () if who is None else who if isinstance(who, tuple) else (who,):
            p[:, v] = 0.95
        rows.append(p)
    return np.concatenate(rows)


def turns(p, step=8, **kw):
    c, out = table_cut.TurnCutter(**kw), []
    for i in range(0, len(p), step):
        out += c.feed(p[i:i + step])
    return out + c.flush()


# --- the sound cut ---
def test_a_piece_ends_at_a_silence():
    got = turns(voices_at((1, None), (2, 0), (1, None), (1.5, 0), (1, None)))
    assert len(got) == 2
    assert got[0].start <= 100 and 300 <= got[0].end <= 320
    assert got[0].clean.sum() == pytest.approx(200, abs=2)


def test_a_piece_ends_where_the_voice_changes_without_a_silence():
    got = turns(voices_at((0.5, None), (2, 0), (2, 3), (1, None)))
    assert len(got) == 2 and got[0].end == got[1].start
    assert got[0].end == pytest.approx(250, abs=12)


def test_a_word_of_someone_else_does_not_cut():
    assert len(turns(voices_at((2, 0), (0.3, (0, 2)), (2, 0), (1, None)))) == 1


def test_two_voices_at_once_are_not_clean():
    got = turns(voices_at((1, 0), (1, (0, 1)), (1, 0), (1, None)))
    assert len(got) == 1 and got[0].clean.sum() == pytest.approx(200, abs=3)


def test_a_long_one_is_cut_at_its_quietest_moment():
    got = turns(voices_at((12, 0), (1, None)), quietest=lambda a, b: a + 50)
    assert len(got) == 2 and got[0].end == got[1].start < table_cut.TurnCutter.LONGEST


def test_the_silences_only_when_nobody_tells_who_speaks():
    c, out = table_cut.SilenceCutter(), []
    noise = (0.001 * np.random.default_rng(1).standard_normal(RATE)).astype(np.float32)
    sound = np.concatenate([noise, tone(1.5), noise, tone(1), noise])
    for i in range(0, len(sound) - BLOCK + 1, BLOCK):
        out += c.feed(sound[i:i + BLOCK])
    out += c.flush()
    assert len(out) == 2 and all(p.clean is None for p in out)


def words(*said):
    """(when, word)… as a transcription gives them, 0.2 s each."""
    return [{"word": word, "start": at, "end": at + 0.2} for at, word in said]


def test_the_words_of_a_piece_are_those_after_the_sound_given_with_it():
    heard = words((8.0, "Wo"), (8.3, "denn?"), (10.1, "Auf"), (10.4, "die"), (10.7, "was?"))
    assert table_cut.own_words(heard, 10, "Wo denn?") == "Auf die was?"
    assert table_cut.own_words(heard[:2], 10, "Wo denn?") == ""


def test_a_word_at_the_edge_goes_to_one_bubble_and_only_one():
    heard = words((9.8, "Freust"), (10.1, "du"), (10.3, "dich?"))
    assert table_cut.own_words(heard, 10, "Jetzt gerade.") == "Freust du dich?"
    assert table_cut.own_words(heard, 10, "Jetzt gerade. Freust") == "du dich?"


# --- the people ---
RNG = np.random.default_rng(4)


def voice_of(i, noise=0.35):
    v = np.zeros(256)
    v[i] = 1
    v = v + noise * RNG.standard_normal(256) / 16
    return v / np.linalg.norm(v)


def heard(people, *who, seconds=3.5, first=1):
    for n, i in enumerate(who, first):
        people.add(n, voice_of(i), seconds)


def test_people_are_found_on_their_own_newcomers_too():
    people = table_people.People()
    heard(people, 0, 1, 0, 1, 1)
    assert people.who(1) == people.who(3) != people.who(2) == people.who(4)
    heard(people, 2, 0, 2, first=6)
    assert len(people.to_list()) == 3 and [p["place"] for p in people.to_list()] == [0, 1, 2]
    assert people.who(7) == people.who(1)


def test_a_name_is_given_to_all_of_a_person_and_the_same_name_joins_two():
    people = table_people.People()
    heard(people, 0, 1, 0, 2)
    people.name(people.who(1), "Anna", 1)
    assert people.name_of(people.who(3)) == "Anna" and people.name_of(people.who(2)) == ""
    people.name(people.who(4), "anna", 4)                    # two colours for one person
    assert people.who(4) == people.who(1) and len(people.to_list()) == 2


def test_a_name_for_one_sentence_only():
    people = table_people.People()
    between = voice_of(0) + 0.8 * voice_of(1)                  # two voices in one sentence: put with the first
    for key, voiceprint in ((1, voice_of(0)), (2, between / np.linalg.norm(between)), (3, voice_of(0)), (4, voice_of(0))):
        people.add(key, voiceprint, 3.5)
    people.name(people.who(1), "Anna", 1)
    people.say(2, "Bernd")
    assert [people.name_of(people.who(k)) for k in (1, 2, 3, 4)] == ["Anna", "Bernd", "Anna", "Anna"]
    people.say(1, "Bernd")                                     # the very sentence that gave Anna her name
    assert [people.name_of(people.who(k)) for k in (1, 2, 3, 4)] == ["Bernd", "Bernd", "Anna", "Anna"]


def test_a_short_sentence_like_nobody_has_no_one():
    people = table_people.People()
    heard(people, 0, 0)
    people.add(3, voice_of(0), 0.5)
    people.add(4, voice_of(9), 0.5)
    assert people.who(3) == people.who(1) and people.who(4) is None


# --- the voices kept ---
DAY = 86400


def kept(folder, days=7.0, now=1000 * DAY):
    clock = SimpleNamespace(now=now)
    return table_people.KnownVoices(folder, days, clock=lambda: clock.now), clock


def named(*names):
    people = table_people.People()
    heard(people, *range(len(names)))
    for n, name in enumerate(names, 1):
        people.name(people.who(n), name, n)
    return people.named_voices()


def test_a_voice_kept_is_recognised_the_next_day(tmp_path):
    known, _ = kept(tmp_path)
    known.remember(named("Anna", "Bernd"))
    people = table_people.People(known.load())
    assert people.to_list() == []                              # nobody heard yet
    heard(people, 1, 0, 5)
    assert [people.name_of(people.who(k)) for k in (1, 2, 3)] == ["Bernd", "Anna", ""]
    assert {"id", "name", "place", "known"} == set(people.to_list()[0])


def test_only_the_people_named_are_kept_and_never_their_sentences(tmp_path):
    people = table_people.People()
    heard(people, 0, 1)
    people.name(people.who(1), "Anna", 1)
    known, _ = kept(tmp_path)
    known.remember(people.named_voices())
    stored = json.loads(known.file.read_text(encoding="utf-8"))["voices"]
    assert [v["name"] for v in stored] == ["Anna"] and set(stored[0]) == {"name", "place", "weight", "since", "print"}


def test_a_voice_goes_7_days_after_it_was_first_kept_even_heard_since(tmp_path):
    known, clock = kept(tmp_path, days=30)                     # more than 7 days asked: 7
    known.remember(named("Anna"))
    clock.now += 5 * DAY
    known.remember(named("Anna", "Bernd"))
    clock.now += 2 * DAY - 10
    assert known.summary()["names"] == ["Anna", "Bernd"]
    clock.now += 20
    assert known.summary()["names"] == ["Bernd"]
    assert "Anna" not in known.file.read_text(encoding="utf-8")       # from the file too
    clock.now += 5 * DAY
    assert known.load() == [] and not known.file.exists()


def test_a_name_put_right_replaces_the_old_one_without_more_days(tmp_path):
    known, clock = kept(tmp_path)
    known.remember(named("Ana"))
    clock.now += 3 * DAY
    people = table_people.People(known.load())
    heard(people, 0)
    people.name(people.who(1), "Anna", 1)
    known.remember(people.named_voices(), instead_of=["Ana"])
    assert known.summary()["names"] == ["Anna"]
    assert known.summary()["until"] == (1000 + 7) * DAY


def test_all_the_voices_removed_at_once_and_a_broken_file_too(tmp_path):
    known, _ = kept(tmp_path)
    known.remember(named("Anna", "Bernd"))
    assert known.forget() == 2 and list(tmp_path.iterdir()) == [] and known.summary()["names"] == []
    known.file.write_text("{broken", encoding="utf-8")
    assert known.load() == [] and not known.file.exists()


# --- the translation ---
class Model(http.server.BaseHTTPRequestHandler):
    """A false local model: its answer word by word, as llama.cpp and its like stream it."""
    answer = "Passe-moi le sel."
    asked: list = []
    health = {"status": "ok", "loaded": True}

    def log_message(self, *_a):
        pass

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(Model.health).encode())

    def do_POST(self):
        Model.asked.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        self.send_response(200)
        self.end_headers()
        for word in Model.answer.split(" "):
            self.wfile.write(f"data: {json.dumps({'choices': [{'delta': {'content': word + ' '}}]})}\n\n".encode())
        self.wfile.write(b"data: [DONE]\n\n")


@pytest.fixture
def model(monkeypatch):
    Model.asked, Model.answer, Model.health = [], "Passe-moi le sel.", {"status": "ok", "loaded": True}
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Model)
    server.handle_error = lambda *_a: None                     # the reader leaves before the end of a comment
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield {"id": "local", "url": f"http://127.0.0.1:{server.server_port}", "model": "m", "extra": {"reasoning_effort": "none"}}
    server.shutdown()
    server.server_close()


def test_a_sentence_is_translated_as_it_is_written_with_the_ones_before(model):
    i = table_translation.Interpreter(model, "fr", "de", "Camille")
    shown = []
    assert i.to_me("Gib mir mal das Salz.", ["Anna : Wer braucht noch was?"], shown.append) == "Passe-moi le sel."
    assert shown[0] == "Passe-moi" and shown[-1] == "Passe-moi le sel."
    asked = Model.asked[-1]
    assert asked["reasoning_effort"] == "none" and asked["stream"] is True
    assert "Camille" in asked["messages"][0]["content"] and "Anna : Wer braucht noch was?" in asked["messages"][1]["content"]


def test_a_comment_after_the_translation_is_left_out(model):
    Model.answer = "Passe-moi le sel.\n\nNote: informal."
    assert table_translation.Interpreter(model, "fr", "de").to_me("Gib mir mal das Salz.", []) == "Passe-moi le sel."


@pytest.mark.parametrize("sentence, answer, kept", [
    ("Du bist so rüngend.", "« rüngend » → « rührend » : Tu es touchant.", "Tu es touchant."),
    ("Das ist das grässlichste erlauben, aber ansonsten...",
     "« Das ist das grässlichste erlauben » — absurde. Peut-être « das Grässlichste » ? Traduisons : « C'est le pire, mais sinon… »", "C'est le pire, mais sinon…"),
    ("Ich drück mir jetzt an.", "« Ich drück mir jetzt an » — ça n'a pas de sens clair.", "…"),
    ("Bescherung!", "« Bescherung », c'est la remise des cadeaux.", "« Bescherung », c'est la remise des cadeaux."),      # its own quotes stay
    ("Er hat Nein gesagt: genug.", "« Non » : c'est ce qu'il a dit.", "« Non » : c'est ce qu'il a dit."),
])
def test_what_the_model_says_of_the_sentence_is_not_its_translation(model, sentence, answer, kept):
    Model.answer = answer
    assert table_translation.Interpreter(model, "fr", "de").to_me(sentence, []) == kept


def test_a_translator_started_here_is_ready_once_its_model_is_loaded(model):
    assert local_transcription._responds(model["url"])
    Model.health = {"status": "ok", "loaded": False}
    assert not local_transcription._responds(model["url"])
    assert local_transcription._ready({"state": "ready"}) and not local_transcription._ready({"state": "loading", "status": "x"})


# --- who speaks, a program of its own ---
FAKE_SPEAKERS = r'''
import base64, json, sys
job = json.loads(sys.stdin.buffer.readline())
if job["model"] == "broken":
    print("» " + json.dumps({"ready": False, "detail": "no card"}), flush=True)
    sys.exit()
print("a warning of torch", flush=True)
print("» " + json.dumps({"ready": True, "latency_ms": 640}), flush=True)
while pcm := sys.stdin.buffer.read(3200):
    n = len(pcm) // 320
    print("» " + json.dumps({"n": n, "p": base64.b64encode(b"\x00\x3c" * 8 * n).decode()}), flush=True)
    if job["model"] == "dies":
        sys.exit("out of memory")
'''


def speakers(tmp_path, monkeypatch, model_name):
    program = tmp_path / "speakers.py"
    program.write_text(FAKE_SPEAKERS, encoding="utf-8")
    monkeypatch.setattr(table_speakers, "WORKER", program)
    monkeypatch.setenv("PYTHONIOENCODING", "utf-8")
    got = SimpleNamespace(frames=0, ready=threading.Event(), off=[])
    s = table_speakers.Speakers({"command": [sys.executable], "model": model_name}, lambda p: setattr(got, "frames", got.frames + len(p)),
                                got.ready.set, got.off.append)
    return s, got


def test_the_sound_that_comes_before_the_voices_are_followed_waits_for_it(tmp_path, monkeypatch):
    s, got = speakers(tmp_path, monkeypatch, "good")
    for _ in range(100):                                       # 2 s, while it starts
        s.feed(tone(0.02))
    assert got.ready.wait(20)
    s.stop()
    assert got.off == []
    assert got.frames == 300                                   # the second of silence that brings out the last words
    assert s.process.poll() is not None


@pytest.mark.parametrize("model_name, why", [("broken", "no card"), ("dies", "out of memory")])
def test_who_speaks_is_said_to_be_off_once(tmp_path, monkeypatch, model_name, why):
    s, got = speakers(tmp_path, monkeypatch, model_name)
    for _ in range(50):
        s.feed(tone(0.02))
    until(lambda: got.off)
    s.stop()
    assert len(got.off) == 1 and why in got.off[0]


# --- the table ---
class Interpreter:
    def __init__(self, *_a, **_k):
        self.asked, self.closed = [], False

    def prepare(self):
        pass

    def to_me(self, sentence, before, on_text):
        self.asked.append((sentence, list(before)))
        if "kaputt" in sentence:
            raise translation.TranslationError("no answer")
        if "lom die" in sentence:
            return "…"
        on_text("FR")
        return f"FR {sentence}"

    def to_them(self, sentence, before, on_text):
        self.asked.append((sentence, list(before)))
        return f"DE {sentence}"

    def close(self):
        self.closed = True


class Speaker:
    """live_voice.Speaker, silent."""
    playing_since = None

    def __init__(self):
        self.said, self.now = [], False
        self.voice = SimpleNamespace(state="ready", stop=lambda: None)

    def sounded(self, start, end, near_s=1.0):
        return self.now

    def to_dict(self):
        return {"device": "Speakers", "state": "ready"}

    def remember(self, samples, said):
        pass

    def say(self, line):
        line["voice"] = "said"
        self.said.append(line["translated"])

    def again(self, line):
        self.said.append(line["translated"])
        return True

    def stop(self, _wait_s=0):
        pass


@pytest.fixture
def made(tmp_path):
    """A table ready, its engines false: `texts` is what the transcription answers, in order; `prints` what each
    sentence sounds like (a person's number)."""
    tables = []

    def make(texts=(), prints=(), keep=False, known=None):
        table = Table("fr", "de", "Camille", {"id": "local", "name": "Local"}, keep, tmp_path, known)
        table.texts, prints = list(texts), list(prints)
        table.heard_samples = []
        table.interpreter, table.speaker = Interpreter(), Speaker()
        if prints:
            table.print = lambda samples: voice_of(prints.pop(0))
        table.ready.update(transcription=True, translation=True)

        def transcribe(samples, language):
            seconds = len(samples) / RATE
            table.heard_samples.append((seconds, language, float(np.abs(samples).max())))
            return [{"word": w, "start": seconds - 0.1, "end": seconds} for w in (table.texts.pop(0) if table.texts else "").split()]
        table.work(transcribe)
        tables.append(table)
        return table
    yield make
    for t in tables:
        t.stop()
        t.closed.wait(10)


def sound(table, samples, start=1000.0):
    for i in range(0, len(samples) - BLOCK + 1, BLOCK):
        table.hear(samples[i:i + BLOCK], start + i / RATE)


def say(table, *stretches):
    """People speaking: the sound, then who speaks in it."""
    p = voices_at(*stretches)
    sound(table, tone(len(p) / 100))
    table.frames(p)


def done(table, n):
    return until(lambda: len(table.lines) >= n and all(x["done"] for x in table.lines) and table.lines)


def test_a_bubble_a_person_in_the_order_they_spoke_with_its_translation(made):
    table = made(["Gib mir mal das Salz.", "Hier, bitte schön."], [0, 1])
    say(table, (0.5, None), (4, 0), (4, 1), (1, None))
    lines = done(table, 2)
    assert [(x["said"], x["translated"]) for x in lines] == [("Gib mir mal das Salz.", "FR Gib mir mal das Salz."), ("Hier, bitte schön.", "FR Hier, bitte schön.")]
    assert lines[0]["person"] != lines[1]["person"] and [p["place"] for p in table.to_dict()["people"]] == [0, 1]
    assert table.interpreter.asked[1][1] == ["Voix 1 : Gib mir mal das Salz."]      # the sentence before, as context


def test_a_sentence_is_transcribed_with_the_sound_before_it(made):
    table = made(["Freust du dich auf die Bescherung?", "Auf die was?"], [0, 1])
    say(table, (14, None), (4, 0), (1, None))
    done(table, 1)
    say(table, (1, 1), (1, None))
    assert [x["said"] for x in done(table, 2)] == ["Freust du dich auf die Bescherung?", "Auf die was?"]
    first, second = (seconds for seconds, *_ in table.heard_samples)
    assert first == pytest.approx(table_module.CONTEXT_S + 4.5, abs=0.5) and second == pytest.approx(table_module.CONTEXT_S + 1.5, abs=0.5)
    assert table.lines[1]["at"] == pytest.approx(table.lines[1]["t_end"] - 1.5, abs=0.5)      # when it was said, not the sound before


def test_the_page_gets_only_what_changed(made):
    table = made(["Eins.", "Zwei."], [0, 0])
    say(table, (3, 0), (1, None))
    done(table, 1)
    first = table.to_dict()
    assert [x["n"] for x in first["lines"]] == [1] and "t_end" not in first["lines"][0]
    say(table, (3, 0), (1, None))
    done(table, 2)
    assert [x["n"] for x in table.to_dict(first["rev"])["lines"]] == [2]
    json.dumps(table.to_dict())


def test_a_name_goes_to_all_the_bubbles_and_to_the_text_kept(made, tmp_path):
    table = made(["Eins ist gut.", "Zwei ist besser.", "Drei auch."], [0, 1, 0], keep=True)
    say(table, (4, 0), (4, 1), (4, 0), (1, None))
    done(table, 3)
    table.rename(1, "  Anna ", alone=False)
    text = until(lambda: (t := table.file.read_text(encoding="utf-8")).count("Anna : ") == 2 and t)
    assert "Voix 2 : Zwei ist besser." in text and "→ FR Drei auch." in text and table.file.parent == tmp_path / "Table"
    table.rename(3, "Bernd", alone=True)
    assert [table.label(x) for x in table.lines] == ["Anna", "Voix 2", "Bernd"]
    for n, name, status in ((99, "X", 404), (1, " ", 400)):
        with pytest.raises(TableError) as e:
            table.rename(n, name, False)
        assert e.value.status == status


def test_a_sentence_in_your_language_is_shown_as_it_is(made):
    table = made(["Est-ce que vous voulez encore un peu de fromage avec le pain ?"], [0])
    say(table, (4, 0), (1, None))
    line = done(table, 1)[0]
    assert line["language"] == "fr" and line["translated"] == "" and table.interpreter.asked == []


def test_a_sentence_not_translated_says_so_and_the_next_ones_go_on(made):
    table = made(["Das ist kaputt.", "Das geht wieder."], [0, 0])
    say(table, (3, 0), (1, None), (3, 0), (1, None))
    lines = done(table, 2)
    assert lines[0]["error"] == "no answer" and lines[1]["translated"] == "FR Das geht wieder."


def test_words_without_any_sense_are_said_to_be_heard_badly(made):
    table = made(["Kaschpa lom die Trichen."], [0])
    say(table, (3, 0), (1, None))
    line = done(table, 1)[0]
    assert line["unclear"] and line["translated"] == "" and "error" not in line


def test_what_you_say_is_translated_said_aloud_and_the_table_does_not_hear_it(made):
    table = made(["Je voudrais de l'eau."])
    now = time.time()
    sound(table, tone(1, 0.01), now)
    table.hold(True)
    assert table.to_dict()["talking"]
    time.sleep(0.45)
    sound(table, tone(2, 0.5), now + 1)
    table.hold(False)
    sound(table, tone(0.1), time.time())                       # the end of the word, after the button
    time.sleep(0.25)
    sound(table, tone(0.5, 0.01), time.time() + 1)
    line = done(table, 1)[0]
    assert (line["who"], line["translated"], line["target"]) == ("me", "DE Je voudrais de l'eau.", "de")
    assert until(lambda: table.speaker.said) == ["DE Je voudrais de l'eau."]
    seconds, language, _ = table.heard_samples[0]
    assert language == "fr" and 2.2 <= seconds <= 2.7          # a little before the button, a little after
    assert np.abs(table.samples(120, 280)).max() == 0          # the table was deaf meanwhile
    table.again(line["n"])
    assert len(table.speaker.said) == 2


def test_a_button_pressed_by_mistake_says_nothing(made):
    table = made(["Nothing."])
    table.hold(True)
    table.hold(False)
    time.sleep(0.25)
    sound(table, tone(0.5), time.time())
    assert table.talk is None and table.mine.empty() and table.lines == []


def test_deaf_on_pause_and_while_the_voice_speaks_without_losing_the_time(made):
    table = made()
    table.pause(True)
    sound(table, tone(1))
    table.pause(False)
    table.speaker.now = True
    sound(table, tone(1))
    table.speaker.now = False
    sound(table, tone(1))
    assert np.abs(table.samples(0, 200)).max() == 0 and np.abs(table.samples(200, 300)).max() > 0.05


def test_without_who_speaks_the_sentences_are_still_cut_and_translated(made):
    table = made(["Guten Appetit zusammen."])
    table.without_speakers("no card")
    noise = (0.001 * np.random.default_rng(1).standard_normal(RATE)).astype(np.float32)
    sound(table, np.concatenate([noise, tone(1.5), noise]))
    line = done(table, 1)[0]
    assert line["person"] is None and line["translated"] == "FR Guten Appetit zusammen." and table.notes["speakers"] == "no card"


def test_who_speaks_lost_on_the_way_loses_no_sentence(made):
    table = made(["Erster Satz hier.", "Zweiter Satz hier."])
    noise = (0.001 * np.random.default_rng(1).standard_normal(RATE)).astype(np.float32)
    say(table, (2, 0))                                         # going on when the program stops
    table.without_speakers("gone")
    sound(table, np.concatenate([noise, tone(1.5), noise]))
    assert [x["said"] for x in done(table, 2)] == ["Erster Satz hier.", "Zweiter Satz hier."]
    assert table.lines[1]["t_end"] - table.lines[1]["at"] == pytest.approx(2, abs=0.4)


def test_the_end_keeps_the_last_sentence_gives_everything_back_and_forgets_the_sound(made, tmp_path):
    table = made(["Bis morgen dann."], [0], known=kept(tmp_path)[0])
    say(table, (3, 0))                                         # no silence after it
    table.stop()
    assert table.closed.wait(10)
    assert [x["translated"] for x in table.lines] == ["FR Bis morgen dann."]
    assert table.interpreter.closed and len(table.sound) == 0 and not table.known.file.exists()
    table.rename(1, "Ana", False)                              # named once it is over, then put right
    table.rename(1, "Anna", False)
    assert table.known.summary()["names"] == ["Anna"]


# --- started by the service ---
DEVICES = {"microphones": [{"id": "mic-1", "name": "Micro", "default": True}], "outputs": [{"id": "out-1", "name": "Speakers", "default": True}]}


@pytest.fixture
def tables(monkeypatch, tmp_path):
    monkeypatch.setattr(live_audio, "available", lambda: True)
    monkeypatch.setattr(live_audio, "devices", lambda: DEVICES)
    monkeypatch.setattr(table_module, "Microphone", lambda *a: SimpleNamespace(start=lambda: None, stop=lambda: None, is_alive=lambda: False))
    monkeypatch.setattr(table_translation, "Interpreter", Interpreter)
    cfg = config.load()
    with socket.socket() as s:      # a port nothing listens on: 18765 is the one of the local transcription of this machine
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    cfg.update(translators=[{"id": "local", "type": "openai", "name": "Local", "url": "http://127.0.0.1:8082", "model": "m"},
                            {"id": "claude", "type": "claude", "name": "Claude", "model": "claude-sonnet-5-5", "key": "env:X"}],
               active_translator="local", transcriptions=[{"id": "t", "name": "T", "url": f"http://127.0.0.1:{port}"}],
               active_transcription="t", output_dir=str(tmp_path), table={"voices_dir": str(tmp_path / "voices")})
    config.save(cfg)
    one = Tables()
    monkeypatch.setattr(service, "tables", one)
    yield one
    one.close()


def test_a_table_started_is_busy_until_it_is_closed(tables):
    table = tables.start({"me": "fr", "other": "de", "name": " Camille  B ", "say": False})
    until(lambda: table.ready["transcription"] and table.ready["translation"])
    assert tables.busy() and table.name == "Camille B" and table.mic_name == "Micro" and table.file is None
    assert table.notes["speakers"] and table.notes["voiceprint"]           # not set up: said, and it listens all the same
    table.stop()
    assert table.closed.wait(10) and not tables.busy()


def test_a_table_stopped_while_it_is_made_ready_starts_nothing_more(tables, monkeypatch):
    """Start then Stop at once: the microphone and the program that tells who speaks would be made after the end, and
    nothing would ever stop them."""
    started, go = [], threading.Event()

    def voiceprint(path):                                # under a second in real life: the time of a click
        assert go.wait(10)
    monkeypatch.setattr(table_module.table_people, "Voiceprint", voiceprint)
    monkeypatch.setattr(table_module, "Microphone", lambda *a: started.append("mic"))
    monkeypatch.setattr(table_module.table_speakers, "possible", lambda s: True)
    monkeypatch.setattr(table_module.table_speakers, "Speakers", lambda *a: started.append("speakers"))
    cfg = config.load()
    cfg["table"]["speakers"] = {"voiceprint": "x.onnx"}
    config.save(cfg)
    table = tables.start({"me": "fr", "other": "de"})
    table.stop()
    go.set()
    assert table.closed.wait(10)
    until(lambda: not any(t.name == "table-prepare" for t in threading.enumerate()))
    assert started == [] and table.mic is None and table.speaker is None


def test_a_transcription_program_that_is_not_there_is_said(tables):
    cfg = config.load()
    cfg["transcriptions"][0]["command"] = ["no-such-program-of-dl-sub-dub"]
    config.save(cfg)
    table = tables.start({"me": "fr", "other": "de", "say": False})
    until(lambda: table.error)                           # not waited for without an end
    assert not table.ready["transcription"]


@pytest.mark.parametrize("there", [True, False])
def test_your_voice_from_a_recording_or_the_neutral_one_when_it_is_missing(tables, tmp_path, monkeypatch, there):
    made = []

    class Said(Speaker):
        def __init__(self, engine, device, tell, **how):
            super().__init__()
            made.append(how)
            self.clone = how["clone"]

        def use(self, clone):
            self.clone = clone

        def stop(self, wait_s=60):
            pass
    monkeypatch.setattr(table_module.live_voice, "engine", lambda chain: (SimpleNamespace(stop=lambda: None), tmp_path / "none"))
    monkeypatch.setattr(table_module.live_voice, "Speaker", Said)
    monkeypatch.setattr(table_module, "voice_chain", lambda cfg: [{"id": "pocket"}])
    file = tmp_path / "mine.wav"
    if there:
        file.write_bytes(b"RIFF")
    cfg = config.load()
    cfg["table"].update(my_voice="recorded", my_voice_file=str(file), my_voice_text="Guten Tag.")
    config.save(cfg)
    table = tables.start({"me": "fr", "other": "de", "say": True})
    until(lambda: table.speaker)
    assert made[0]["clone"] is there and (table.own_voice, table.my_voice) == (("recorded", "recorded") if there else ("", "neutral"))
    assert (made[0]["reference"].path == file) if there else (made[0]["reference"] is None and "my_voice_file" in table.notes["my_voice"])
    table.speak_with("neutral")                                  # someone else speaks: at any time
    assert table.speaker.clone is False and table.to_dict()["my_voice"] == "neutral"
    if there:
        table.speak_with("recorded")
        assert table.speaker.clone is True
    for wrong in ("cloned", "", *([] if there else ["recorded"])):
        with pytest.raises(TableError):
            table.speak_with(wrong)
    table.stop()
    assert table.closed.wait(10)
    table = tables.start({"me": "fr", "other": "de", "say": True, "my_voice": "neutral"})      # chosen before the start
    assert table.my_voice == "neutral" and table.own_voice == ("recorded" if there else "")
    until(lambda: table.speaker)
    assert table.speaker.clone is False
    table.stop()
    assert table.closed.wait(10)


def test_what_is_refused_at_the_start(tables):
    for body, status in (({"me": "fr", "other": "fr"}, 400), ({"me": "fr"}, 400), ({"me": "fr", "other": "de", "translator": "claude"}, 402)):
        with pytest.raises(TableError) as e:
            tables.start(body)
        assert e.value.status == status
    assert not tables.busy()


def test_the_voices_removed_while_it_listens_are_not_kept_again_at_its_end(tables, tmp_path):
    known = table_module.known_voices(config.load())
    known.remember(named("Anna"))
    assert known.file.parent == tmp_path / "voices"
    table = tables.start({"me": "fr", "other": "de", "say": False, "keep_voices": True})
    assert table.to_dict()["keeps_voices"]
    assert tables.forget_voices() == 1 and not known.file.exists()
    table.stop()
    assert table.closed.wait(10) and not known.file.exists() and not table.to_dict()["keeps_voices"]


def test_the_page_knows_whether_everything_stays_here(tables):
    e = table_module.engines(config.load())
    assert e["transcription_here"] and {m["id"]: m["here"] for m in e["translators"]} == {"local": True, "claude": False}
    cfg = config.load()
    cfg["transcriptions"].append({"id": "nas", "name": "NAS", "url": "http://192.0.2.9:8000"})
    cfg["active_transcription"] = "nas"
    assert not table_module.engines(cfg)["transcription_here"]
    cfg["table"]["transcription"] = "t"                        # this tab has its own
    assert table_module.engines(cfg)["transcription_here"]
    assert e["known"] == {"names": [], "days": 7.0, "until": None} and not e["speakers"]


def test_a_model_with_a_command_is_stopped_only_if_started_here(monkeypatch):
    """Every tab gets its translator from translation.create: the start on demand and the fields of its own are there."""
    did, sent = [], []
    server = SimpleNamespace(ensure=lambda log, wait_s: did.append("ensure") or started, stop=lambda: did.append("stop"),
                             running_here=lambda: started)
    monkeypatch.setattr(local_transcription.LocalServer, "for_engine", classmethod(lambda cls, m: server))

    def answer(url, body=None, key="", timeout=10):
        if body is None:
            raise OSError("not started yet")
        sent.append(body)
        return {"choices": [{"message": {"content": "Salut."}}]}
    monkeypatch.setattr(translation, "_json", answer)
    entry = {"id": "x", "url": "http://127.0.0.1:9", "model": "m", "command": ["model"], "extra": {"reasoning_effort": "none"}}
    for here, expected in ((True, ["ensure", "stop"]), (False, ["ensure"])):
        started = here                                         # read by the false server
        did.clear()
        t = translation.create(entry, lambda line: None)
        t.prepare()
        assert t.complete("s", "r") == "Salut." and sent[-1]["reasoning_effort"] == "none"
        t.finish()
        t.finish()
        assert did == expected

    def refused(log, wait_s):
        raise local_transcription.LocalServerError("port taken")
    server.ensure = refused
    with pytest.raises(translation.TranslationError, match="port taken"):
        translation.create(entry, lambda line: None).prepare()
