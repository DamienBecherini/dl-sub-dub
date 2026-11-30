"""« Subtitles on top », the window of its own (subtitles/overlay.py, drawn by Qt), without a screen (Qt's offscreen
platform): what each sentence shows as time goes (Animator: the others only, or yours too; the translation alone from
its first words, or under what was said; typed letter by letter and faster when behind, word by word, rising, faded;
an old one whole at once; gone once its time is over, fading out); the rows of words; the service followed (its
events); and the window drawn: its background seen through as much as chosen while the letters stay opaque, the top
of the text fading out, light or dark; its controls only while the mouse is over it, a change saved, not one read
from the service; its size and place kept."""
import json
import os

import pytest

from subtitles import config, i18n, overlay

S = dict(overlay.DEFAULTS)
STILL = {**S, "animation": "none"}                            # drawn whole at once


def line(n, who="other", said="Hello there.", translated="Bonjour à tous.", done=True, t_end=100.0, seconds=1.0):
    return {"n": n, "who": who, "said": said, "translated": translated, "done": done, "t_end": t_end, "seconds": seconds,
            "error": ""}


# --- what each sentence shows (no Qt) ---
def test_the_others_translated_alone_or_under_what_was_said_yours_when_asked():
    lines = [line(1), line(2, who="me", translated="Hi."), line(3, translated="", done=False)]
    a = overlay.Animator()
    assert [x.n for x in a.frame(lines, {**S, "animation": "none"}, 100.5)] == [1]    # 3 shown from its first words
    shown = a.frame(lines, {**S, "animation": "none", "mine": True, "original": True}, 100.6)
    assert [(x.n, x.who, x.original, x.text) for x in shown] == [
        (1, "other", "Hello there.", "Bonjour à tous."), (2, "me", "Hello there.", "Hi."), (3, "other", "Hello there.", "")]


def test_typed_letter_by_letter_faster_when_it_lags_behind():
    lines = [line(1, translated="", done=False, t_end=200.0, seconds=None)]
    a = overlay.Animator()
    s = {**S, "original": True}
    a.frame(lines, s, 200.0)
    lines[0]["translated"] = "Bonjour"
    x = a.frame(lines, s, 200.0)[0]
    assert x.chars == 0 and x.typing
    x = a.frame(lines, s, 200.05)[0]
    assert 2 <= x.chars < 7                                  # 70 letters a second
    whole = "Bonjour à tous, voici une longue phrase qui arrive d'un seul coup."
    lines[0]["translated"] = whole
    t = 200.05
    while t < 200.5:
        t += 0.033
        x = a.frame(lines, s, t)[0]
    assert x.chars == len(whole) and not x.typing            # caught up within about 0.35 s
    lines[0]["translated"] = "Bonjour à vous."               # written again before what was typed: from where they part
    assert a.frame(lines, s, t + 0.033)[0].chars <= len("Bonjour à ") + 3


def test_an_old_sentence_is_shown_whole_at_once():
    x = overlay.Animator().frame([line(1, t_end=100.0)], S, 104.0)[0]
    assert x.chars == len("Bonjour à tous.") and not x.typing and x.alpha == 1


def test_word_by_word_rising_and_faded_in():
    lines = [line(1, translated="Bonjour", done=False, t_end=300.0, seconds=None)]
    a = overlay.Animator()
    words = {**S, "animation": "words"}
    assert a.frame(lines, words, 300.0)[0].words == [0.0]
    lines[0]["translated"] = "Bonjour à tous"
    x = a.frame(lines, words, 300.11)[0]
    assert x.words[0] == pytest.approx(0.5) and x.words[1:] == [0.0, 0.0]          # the new words start from nothing
    assert overlay.Animator.moving([x])
    for kind, rise in (("rise", 0.3), ("fade", 0.0)):
        a = overlay.Animator()
        a.frame(lines, {**S, "animation": kind}, 300.0)
        x = a.frame(lines, {**S, "animation": kind}, 300.14)[0]
        assert x.alpha == pytest.approx(0.5) and x.rise == pytest.approx(rise)
        assert a.frame(lines, {**S, "animation": kind}, 301.0)[0].alpha == 1


def test_a_sentence_fades_out_then_goes_once_its_time_is_over():
    lines = [line(1, t_end=100.0, seconds=1.0)]                      # translated at 101: goes at 111 (10 s)
    a = overlay.Animator()
    a.frame(lines, S, 101.0)
    assert a.frame(lines, S, 110.6)[0].alpha == pytest.approx(0.5)
    assert a.frame(lines, S, 111.0) == [] and a.state == {}
    assert a.frame(lines, {**S, "linger_s": 30}, 112.0)[0].alpha == 1     # a longer time chosen


def test_words_in_rows():
    assert overlay.wrap(["aa", "bb", "cc"], 5, len, 1) == [[(0, 0.0), (1, 3.0)], [(2, 0.0)]]
    assert overlay.wrap(["toolongword", "a"], 5, len, 1) == [[(0, 0.0)], [(1, 0.0)]]


def test_the_listening_followed_by_its_events(monkeypatch):
    got = []
    stream = [b"data: " + json.dumps({"id": "x", "lines": [line(1)]}).encode() + b"\n", b"\n", b": beat\n",
              b"data: not json\n", b"data: " + json.dumps({"id": "x", "ended": 1.0}).encode() + b"\n",
              b"data: " + json.dumps({"id": "x", "lines": []}).encode() + b"\n"]

    class Answer(list):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    monkeypatch.setattr(overlay.urllib.request, "urlopen", lambda url, timeout: Answer(stream))
    feed = overlay.Feed("http://127.0.0.1:1", got.append, None, None)
    assert feed._events("x") is True                              # it ended
    assert got == [{"id": "x", "lines": [line(1)]}]              # stopped at its end, the beat and a broken one passed


def test_the_window_closes_with_the_listening_it_followed(monkeypatch):
    got, ended = [], []
    feed = overlay.Feed("http://127.0.0.1:1", got.append, None, None, lambda: ended.append(1))
    monkeypatch.setattr(feed, "get", lambda path: {"listening": {"id": "x", "lines": []}})
    monkeypatch.setattr(feed, "_events", lambda ident: True)
    feed._follow()                                                # returns once it ended
    assert ended == [1] and got == [{"id": "x", "lines": []}]


def test_the_window_closes_once_the_service_is_gone(monkeypatch):
    gone, clock = [], [0.0]
    monkeypatch.setattr(overlay.time, "monotonic", lambda: clock[0])
    feed = overlay.Feed("http://127.0.0.1:1", None, None, lambda: gone.append(1))
    clock[0] = overlay.GONE_S - 1
    assert not feed._missed() and not gone
    clock[0] = overlay.GONE_S + 1
    assert feed._missed() and gone == [1]


# --- the window drawn (Qt, without a screen) ---
@pytest.fixture
def window():
    pytest.importorskip("PySide6", reason='the window of its own: pip install ".[overlay]"')
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    w = overlay.window_class()("Sous-titres")
    w.resize(640, 220)
    w.clock = lambda: 1000.0
    w.pointer_inside = lambda: False
    yield w
    w.timer.stop()
    w.deleteLater()


def drawn(w):
    w.tick()
    return w.grab().toImage()


def alpha_at(img, x, y):
    return img.pixelColor(x, y).alpha()


def test_its_background_is_seen_through_as_chosen_and_its_letters_are_not(window):
    window.set_settings({**STILL, "opacity": 0.0})
    window.set_listening({"id": "x", "lines": [line(1, translated="Bonjour à tous, voici les sous-titres.", t_end=999.0)]})
    img = drawn(window)
    assert alpha_at(img, 320, 40) == 0                                   # no background: what is behind is seen
    letters = [img.pixelColor(x, y) for x in range(14, 600) for y in range(150, 215)]
    assert sum(c.alpha() == 255 and c.red() > 230 for c in letters) > 200    # white letters, opaque
    assert sum(c.alpha() > 200 and c.red() < 40 for c in letters) > 100      # their dark halo
    window.set_settings({**STILL, "opacity": 0.5})
    c = drawn(window).pixelColor(320, 40)
    assert 120 <= c.alpha() <= 135 and c.red() == 16                     # half seen through, dark
    window.set_settings({**STILL, "opacity": 1.0, "colors": "dark"})
    img = drawn(window)
    assert img.pixelColor(320, 40).red() == 250 and alpha_at(img, 320, 40) == 255
    letters = [img.pixelColor(x, y) for x in range(14, 600) for y in range(150, 215)]
    assert sum(c.red() < 40 for c in letters) > 200                      # black letters on a light background


def test_the_top_of_the_text_fades_out(window):
    window.set_settings({**STILL, "opacity": 0.0, "size": 34})
    window.set_listening({"id": "x", "lines": [line(n, translated=f"Phrase numéro {n}, assez longue pour remplir.", t_end=999.0)
                                               for n in range(1, 9)]})
    img = drawn(window)
    top = max(alpha_at(img, x, y) for x in range(14, 600) for y in range(0, 6))
    middle = max(alpha_at(img, x, y) for x in range(14, 600) for y in range(100, 130))
    assert middle == 255 and top < 90


def test_its_controls_only_while_the_mouse_is_over_it_and_a_change_saved(window):
    saved = []
    window.feed = type("Feed", (), {"put": lambda self, path, body: saved.append((path, body))})()
    window.set_settings({**S})
    drawn(window)
    assert window.tools.isHidden()
    window.pointer_inside = lambda: True
    drawn(window)
    assert not window.tools.isHidden()
    window.invert.click()
    window.larger.click()
    window.opacity.setValue(30)
    window.mine.click()
    assert saved == [("/api/live/window", {"colors": "dark"}), ("/api/live/window", {"size": 34}),
                     ("/api/live/window", {"opacity": 0.3}), ("/api/live/window", {"mine": True})]
    window.set_settings({**S, "opacity": 0.9, "controls": False})         # read from the service: not sent back
    assert len(saved) == 4 and window.opacity.value() == 90 and window.invert.isHidden() and not window.close_button.isHidden()


def test_their_voice_switched_from_the_window(window):
    sent = []
    window.feed = type("Feed", (), {"put": lambda self, path, body, method="PUT": sent.append((method, path, body))})()
    window.set_settings({**S})
    window.set_listening({"id": "abc", "lines": [], "others_voice": {"on": False, "toggle": False}})
    assert window.others.isHidden()                                       # its switch not wanted in the window
    window.set_listening({"id": "abc", "lines": [], "others_voice": {"on": False, "toggle": True}})
    window.pointer_inside = lambda: True
    drawn(window)
    assert not window.others.isHidden() and not window.others.isChecked()
    window.others.click()
    assert sent == [("POST", "/api/live/abc/others-voice", {"on": True})] and window.others.isChecked()
    window.set_listening({"id": "abc", "lines": [], "others_voice": {"on": False, "toggle": True}})     # switched off elsewhere
    assert not window.others.isChecked()


def test_its_controls_in_a_bar_along_its_top_over_no_text(window):
    # at its right they covered the words of the subtitles (28/11/2026)
    window.set_settings({**STILL, "opacity": 0.0, "size": 24})
    window.set_listening({"id": "x", "lines": [line(n, translated=f"Phrase numéro {n}, assez longue pour remplir la ligne.",
                                                     t_end=999.0) for n in range(1, 9)]})
    img = drawn(window)
    assert max(alpha_at(img, x, y) for x in range(14, 600) for y in range(36, 44)) > 200       # text there without the bar
    window.pointer_inside = lambda: True
    img = drawn(window)
    bar = window.tools.geometry()
    assert bar.top() == overlay.BAR[0] and bar.height() == overlay.BAR[1] and bar.width() == window.width() - 16
    assert window.close_button.geometry().right() > bar.width() - 40                          # × at its right end
    text = window.text_layer(overlay.COLORS["light"])
    assert max(alpha_at(text, x, y) for x in range(0, 640) for y in range(0, int(overlay.text_top(True)))) == 0
    bottom = [alpha_at(text, x, y) for x in range(14, 600) for y in range(190, 212)]
    assert max(bottom) == 255                                                                # the newest, in place


def test_resized_by_its_edges_and_corners():
    assert overlay.edges_at(300, 100, 640, 220) == ()
    assert overlay.edges_at(2, 100, 640, 220) == ("left",)
    assert overlay.edges_at(638, 218, 640, 220) == ("right", "bottom")
    assert overlay.edges_at(1, 1, 640, 220) == ("left", "top")
    assert overlay.text_top(False) == 0 and overlay.text_top(True) > sum(overlay.BAR)


def test_it_says_when_your_sentences_are_left_out(window):
    # a trial alone showed nothing at all: only your sentences, « You too » off (28/11/2026)
    window.set_settings({**STILL})
    assert window.empty_text() == ""                                     # the service has not answered yet
    window.set_listening(None)
    assert window.empty_text() == i18n.t("v2.live.window_none")
    window.set_listening({"id": "x", "lines": []})
    assert window.empty_text() == i18n.t("v2.live.window_empty")
    window.set_listening({"id": "x", "lines": [line(1, who="me", translated="And so now.", t_end=999.0)]})
    drawn(window)
    assert not window.shown and window.empty_text() == i18n.t("v2.live.window_mine_hidden")
    window.set_settings({**STILL, "mine": True})
    drawn(window)
    assert [x.text for x in window.shown] == ["And so now."]


def test_its_size_and_place_are_kept(window, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "state_dir", lambda: tmp_path)
    assert overlay.read_geometry() is None
    window.setGeometry(40, 600, 700, 240)
    overlay.save_geometry(window)
    assert overlay.read_geometry() == (40, 600, 700, 240)
