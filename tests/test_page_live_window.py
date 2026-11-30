"""« Subtitles on top », the subtitles of a listening in a small window kept on top (static/v2/live-subtitles.html,
the view live-subtitles-view.js), in a real browser on the real service (fixture `studio`, see page_site.py), the
listening made by the test (no sound): the others' sentences translated, the newest at the bottom, followed as they
come; the translation alone from its first words, or under what was said, which stays in its place (no blink); a
sentence gone once its time is over; the settings of the service, changed by the window's own controls; and how the
listening opens it (the service's window, tests/test_overlay.py; a picture-in-picture window; a small window), the
listening stopped only once confirmed."""
import time

import pytest

from page_site import until
from subtitles import config, live_audio
from subtitles.web import live_window, service
from subtitles.web.live import LiveError, Listening, Listenings

WINDOW = "/static/v2/live-subtitles.html"


class Overlay:
    """The window program, as the service holds it (live_window.Overlay): never started here."""
    answer = ""

    def __init__(self):
        self.asked = []

    def open(self, port, title, language):
        self.asked.append((port, title, language))
        return Overlay.answer


@pytest.fixture
def listenings(studio, monkeypatch):
    monkeypatch.setattr(live_audio, "available", lambda: False)        # no device of the machine listed
    monkeypatch.setattr(live_window.Overlay, "possible", staticmethod(lambda: False))
    monkeypatch.setattr(service, "overlay", Overlay())
    Overlay.answer = ""
    one = Listenings()
    monkeypatch.setattr(service, "listenings", one)
    return one


def started(listenings, tmp_path) -> Listening:
    listening = Listening("fr", "en", {"id": "local", "name": "Local"}, False, tmp_path)
    listening.ready = {"transcription": True, "translation": True}
    listenings.current = listening
    return listening


def said(listening, who, text, translated="", ago=0.0):
    line = {"n": 0, "who": who, "language": "en" if who == "other" else "fr", "said": text,
            "target": "fr" if who == "other" else "en", "translated": translated, "done": bool(translated),
            "at": time.time() - ago, "heard_s": 0.3, "seconds": 0.8 if translated else None, "t_end": time.time() - ago}
    assert listening.add(line)
    return line


def window_settings(**values):
    cfg = config.load()
    cfg.setdefault("live", {})["window"] = {**live_window.DEFAULTS, "animation": "none", **values}
    config.save(cfg)


def translations(page) -> list[str]:
    return page.locator(".sub-tr").all_inner_texts()


def test_the_others_translated_the_newest_at_the_bottom_followed_as_they_come(page, studio, listenings, tmp_path):
    window_settings()
    page.goto(studio.url + WINDOW)
    page.get_by_text("Aucune écoute en cours").wait_for()                  # opened before the listening
    assert page.title() == "Sous-titres · dl-sub-dub"
    listening = started(listenings, tmp_path)
    page.get_by_text("À l'écoute").wait_for()                              # found within 2 s, nothing said yet
    said(listening, "other", "Good morning everyone.", "Bonjour à tous.")
    mine = said(listening, "me", "On commence ?", "Shall we start?")
    line = said(listening, "other", "Let us start with the budget.")
    until(page, lambda: translations(page) == ["Bonjour à tous."], "the others' only, translated")
    assert not page.get_by_text("Let us start with the budget.").count()   # the translation alone: nothing before it
    line["translated"] = "Commençons"                                      # written as it comes
    listening.tell()
    until(page, lambda: translations(page)[-1:] == ["Commençons"], "from its first words")
    line["translated"], line["done"], line["seconds"] = "Commençons par le budget.", True, 1.0
    listening.tell()
    until(page, lambda: translations(page)[-1:] == ["Commençons par le budget."], "then whole")

    page.get_by_role("button", name="Vous aussi").click()                  # its controls change the service's settings
    until(page, lambda: len(translations(page)) == 3, "yours too")
    assert translations(page)[1] == f"Vous · {mine['translated']}" and config.load()["live"]["window"]["mine"] is True
    size = page.locator(".sub").evaluate("e => getComputedStyle(e).fontSize")
    page.get_by_role("button", name="Texte plus grand").click()
    page.get_by_role("button", name="Fond clair ou sombre").click()
    until(page, lambda: config.load()["live"]["window"]["colors"] == "dark", "saved")
    assert config.load()["live"]["window"]["size"] == 34 and page.locator(".sub.dark").count() == 1
    page.reload()                                                          # kept by the service
    until(page, lambda: len(translations(page)) == 3, "kept")
    assert page.locator(".sub").evaluate("e => getComputedStyle(e).fontSize") != size
    assert page.get_by_role("button", name="Vous aussi").get_attribute("aria-pressed") == "true"
    assert not page.locator(".sub-opacity").count()                       # a window of the browser: never seen through

    listening.ended = time.time()                                          # over: waiting for the next one
    listening.tell()
    page.get_by_text("Aucune écoute en cours").wait_for()


def test_what_was_said_above_stays_in_its_place_as_its_translation_comes(page, studio, listenings, tmp_path):
    window_settings(original=True)
    listening = started(listenings, tmp_path)
    line = said(listening, "other", "Let us start with the budget.")
    page.goto(studio.url + WINDOW)
    original = page.locator(".sub-orig")
    original.get_by_text("Let us start with the budget.").wait_for()
    box = original.bounding_box()
    line["translated"], line["done"], line["seconds"] = "Commençons par le budget.", True, 1.0
    listening.tell()
    page.locator(".sub-tr").get_by_text("Commençons par le budget.").wait_for()     # under it, not instead of it
    after = original.bounding_box()
    assert original.inner_text() == "Let us start with the budget." and after["y"] <= box["y"]
    assert page.locator(".sub-tr").bounding_box()["y"] > after["y"]


def test_a_sentence_goes_once_its_time_is_over(page, studio, listenings, tmp_path):
    window_settings(linger_s=3)
    listening = started(listenings, tmp_path)
    said(listening, "other", "Long ago.", "Il y a longtemps.", ago=30)            # its time over before the window opened
    said(listening, "other", "Just now.", "À l'instant.")
    page.goto(studio.url + WINDOW)
    until(page, lambda: translations(page) == ["À l'instant."], "the recent one only")
    until(page, lambda: translations(page) == [], "gone 3 s after its translation", seconds=8)


def test_a_full_window_shows_the_newest_and_fades_at_the_top(page, studio, listenings, tmp_path):
    window_settings()
    page.set_viewport_size({"width": 560, "height": 200})
    listening = started(listenings, tmp_path)
    for n in range(1, 9):
        said(listening, "other", f"Sentence {n}.", f"Phrase numéro {n}, assez longue pour prendre une bonne place à l'écran.")
    page.goto(studio.url + WINDOW)
    newest = page.locator(".sub-line").last
    until(page, lambda: newest.count() and "numéro 8" in newest.inner_text(), "the last one")
    box = newest.bounding_box()
    assert box["y"] + box["height"] <= 200 and page.evaluate("document.scrollingElement.scrollTop") == 0     # at the bottom, in view
    assert page.locator(".sub-line").first.bounding_box()["y"] < 0                                         # the oldest out at the top
    assert "linear-gradient" in page.locator(".sub-fade").evaluate("e => getComputedStyle(e).maskImage || getComputedStyle(e).webkitMaskImage")


def opener(page, studio, listenings, tmp_path, script=""):
    if script:
        page.add_init_script(script)
    said(started(listenings, tmp_path), "other", "Hello.", "Bonjour.")
    page.goto(studio.url + "/static/v2/live.html")
    button = page.get_by_role("button", name="Sous-titres par-dessus")
    button.wait_for()
    return button


def test_the_service_opens_its_window(page, studio, listenings, tmp_path):
    Overlay.answer = "opened"
    opener(page, studio, listenings, tmp_path).click()
    until(page, lambda: service.overlay.asked, "asked of the service")
    port = int(studio.url.rsplit(":", 1)[1])
    assert service.overlay.asked == [(port, "Sous-titres · dl-sub-dub", "fr")] and len(page.context.pages) == 1   # in the page's language


def test_without_it_in_chrome_a_picture_in_picture_window(page, studio, listenings, tmp_path):
    # Document Picture-in-Picture: its window stands in for one (a popup); the page fills it as it would fill the real one
    button = opener(page, studio, listenings, tmp_path, """
        Object.defineProperty(window, "documentPictureInPicture", {configurable: true, value: {
          requestWindow: async (size) => { window.asked = size; return window.open("about:blank", "pip", "popup"); }}});""")
    with page.expect_popup() as popup:
        button.click()
    pip = popup.value
    pip.locator(".sub-tr").get_by_text("Bonjour.").wait_for()            # drawn there by the listening's page, followed
    assert page.evaluate("window.asked") == {"width": 560, "height": 200} and pip.title() == "Sous-titres · dl-sub-dub"
    assert pip.evaluate("document.documentElement.className") == "sub-page"
    assert pip.locator(".sub").evaluate("e => getComputedStyle(e).backgroundColor") == "rgb(16, 16, 16)"   # its style sheet there
    said(listenings.current, "other", "Next.", "Ensuite.")
    pip.locator(".sub-tr").get_by_text("Ensuite.").wait_for()
    listenings.stop(listenings.current.id)
    pip.wait_for_event("close")                                           # closed with the listening


def test_elsewhere_a_small_window(page, studio, listenings, tmp_path):
    button = opener(page, studio, listenings, tmp_path,
                    'Object.defineProperty(window, "documentPictureInPicture", {configurable: true, value: undefined});')
    with page.expect_popup() as popup:
        button.click()
    small = popup.value
    small.locator(".sub-tr").get_by_text("Bonjour.").wait_for()
    assert small.url.endswith(WINDOW)
    listenings.stop(listenings.current.id)
    small.wait_for_event("close")                                         # closed with the listening


def test_your_sentences_left_out_it_says_so(page, studio, listenings, tmp_path):
    # a trial alone showed nothing at all: only your sentences, « You too » off (28/11/2026)
    window_settings()
    listening = started(listenings, tmp_path)
    page.goto(studio.url + WINDOW)
    page.get_by_text("À l'écoute : ce que disent les autres").wait_for()
    said(listening, "me", "Et donc là.", "And so now.")
    page.get_by_text("Vos phrases ne s'affichent pas ici : « Vous aussi » pour les voir.").wait_for()
    page.locator(".sub-window").hover()
    bar = page.get_by_role("toolbar").bounding_box()
    assert bar["y"] < 12 and bar["height"] < 40                           # a bar along its top (at its right, over the words)
    mask = page.locator(".sub-fade").evaluate("e => getComputedStyle(e).maskImage || getComputedStyle(e).webkitMaskImage")
    assert "30px" in mask                                                 # the text stops under it
    page.get_by_role("button", name="Vous aussi").click()
    page.locator(".sub-tr").get_by_text("And so now.").wait_for()
    listenings.stop(listening.id)
    page.get_by_text("Aucune écoute en cours").wait_for()                 # opened by hand: it waits for the next one


def test_a_listening_stops_only_once_confirmed(page, studio, listenings, tmp_path):
    opener(page, studio, listenings, tmp_path)
    stop = page.locator(".live-status").get_by_role("button", name="Arrêter")
    stop.click()
    dialog = page.get_by_role("alertdialog", name="Arrêter l'écoute ?")
    dialog.get_by_role("button", name="Annuler").click()
    page.wait_for_timeout(300)
    assert not listenings.current.ended and page.locator(".live-status").count()
    stop.click()
    dialog.get_by_role("button", name="Arrêter").click()
    until(page, lambda: listenings.current.ended, "stopped")
    page.locator(".live-done").wait_for()


# --- their translation said in your headset: ticked at the start as the Settings say, switched during the listening ---
def test_their_voice_ticked_at_the_start_as_the_settings_say(page, studio, listenings, monkeypatch):
    from subtitles.web.routes import live as live_routes
    devices = {"microphones": [{"id": "mic-1", "name": "Micro", "default": True}],
               "outputs": [{"id": "out-1", "name": "Casque", "default": True}]}
    monkeypatch.setattr(live_routes, "engines", lambda cfg: {
        "available": True, "devices": devices, "transcription": "Local", "translators": [{"id": "local", "name": "IA locale", "paid": False}],
        "active": "local", "keep": True, "voice": True, "cable": "", "say_others": True, "others_voice": "cloned"})
    page.goto(studio.url + "/static/v2/live.html")
    box = page.get_by_role("checkbox", name="Dire leur traduction dans votre casque")
    box.wait_for()
    assert box.is_checked() and box.is_enabled()
    page.get_by_text("Avec leur voix clonée (Réglages) : prévenez-les.").wait_for()      # cloned: tell them
    asked = []

    def start(body):                                      # what the page asks of the service (not started here)
        asked.append(body)
        raise LiveError(503, "pas ici")
    monkeypatch.setattr(listenings, "start", start)
    page.tolerated.append("503")
    page.get_by_role("button", name="Commencer l'écoute").click()
    until(page, lambda: asked, "asked to start")
    assert asked[0]["say_others"] is True and asked[0]["output"] == ""    # the headset of Windows


def test_their_voice_switched_on_and_off_from_the_page_and_the_window(page, studio, listenings, tmp_path, monkeypatch):
    listening = started(listenings, tmp_path)
    listening.sources = {"other": {"kind": "output", "device": "out-1", "name": "Casque", "capture": None}}
    asked = []

    def switch(ident, on):                                # the service's switch (tests/test_live.py tests it)
        asked.append(on)
        listening.say_others = on
        listening.tell()
        return listening
    monkeypatch.setattr(listenings, "others_voice", switch)
    page.goto(studio.url + "/static/v2/live.html")
    toggle = page.get_by_role("button", name="Leur voix")
    toggle.wait_for()
    assert toggle.get_attribute("aria-pressed") == "false"
    page.get_by_text("Leur voix : coupée").wait_for()
    toggle.click()
    until(page, lambda: toggle.get_attribute("aria-pressed") == "true", "switched on, as the service says")
    assert asked == [True]
    window_settings()
    small = page.context.new_page()
    small.goto(studio.url + WINDOW)
    small.locator(".sub-window").hover()
    there = small.get_by_role("toolbar").get_by_role("button", name="Leur voix")
    until(small, lambda: there.get_attribute("aria-pressed") == "true", "the same switch in the window")
    there.click()
    until(page, lambda: toggle.get_attribute("aria-pressed") == "false", "switched off from the window")
    assert asked == [True, False]
    listening.others_toggle = False                       # its switch not wanted: neither on the page nor in the window
    listening.tell()
    until(page, lambda: not page.get_by_role("button", name="Leur voix").count(), "no switch on the page")
    small.close()
