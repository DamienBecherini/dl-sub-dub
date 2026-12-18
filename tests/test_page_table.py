"""The Around the table tab in a real browser, on the real service (fixture `studio`, see page_site.py), the table made by
the test (no device, no engine): what it needs, the bubbles as they come, a name given by pointing at one, the button to
speak (mouse and space bar), the pause, the end, and the voices kept removed at once."""
import re
import time
from types import SimpleNamespace

import pytest

from page_site import until
from subtitles import config, live_audio
from subtitles.web import service
from subtitles.web import table as table_module
from subtitles.web.table import Table, Tables
from test_table import DEVICES, Speaker, kept, named, voice_of

PAGE = "/static/v2/table.html"


@pytest.fixture
def tables(studio, monkeypatch, tmp_path):
    monkeypatch.setattr(live_audio, "available", lambda: True)
    monkeypatch.setattr(live_audio, "devices", lambda: DEVICES)
    studio.settings(table={"voices_dir": str(tmp_path / "voices"), "speakers": {"command": ["x"], "model": "m", "voiceprint": "v"}})
    one = Tables()
    asked = []

    def start(body):
        asked.append(body)
        table = Table(body["me"], body["other"], body["name"], {"id": "local", "name": "Local"}, body["keep"], tmp_path,
                      table_module.known_voices(config.load()) if body["keep_voices"] else None)
        table.ready.update(transcription=True, translation=True, speakers=True, voice=True)
        table.speaker, table.mic_name = Speaker(), "Micro"
        one.current = table
        return table
    one.start, one.asked = start, asked
    monkeypatch.setattr(service, "tables", one)
    yield one
    if one.current:
        one.current.stop()
        one.current.closed.wait(10)


def said(table, text, translated="", voice=None, who="other"):
    line = table.new_line(who, text, "de" if who == "other" else "fr", "fr" if who == "other" else "de", time.time(), time.time())
    line["translated"], line["done"] = translated, bool(translated)
    if voice is not None:
        table.people.add(line["n"], voice_of(voice), 3.5)
        line["person"] = table.people.who(line["n"])
    table.add(line)
    return line


def listening(page, studio, tables) -> Table:
    page.goto(studio.url + PAGE)
    page.get_by_role("button", name="Écouter la table").click()
    page.get_by_text("Personne n'a encore parlé").wait_for()
    return tables.current


def test_what_is_chosen_is_sent_and_found_again(page, studio, tables):
    page.goto(studio.url + PAGE)
    page.get_by_text("Tout reste sur cet ordinateur, sans internet.").wait_for()
    keep_voices = page.locator(".table-keep-voices")
    assert not keep_voices.is_checked()                        # nothing of anyone kept unless asked
    page.get_by_label("Votre prénom").fill("Camille")
    page.get_by_text("On se tutoie").click()
    until(page, lambda: '"familiar":false' in (page.evaluate("localStorage.getItem('dsd.table.last')") or ""))
    page.reload()
    page.get_by_role("button", name="Écouter la table").click()
    until(page, lambda: tables.asked)
    body = tables.asked[0]
    assert (body["me"], body["other"], body["name"], body["familiar"]) == ("fr", "de", "Camille", False)
    assert body["keep"] is False and body["keep_voices"] is False and body["spend_agreed"] is False


@pytest.mark.parametrize("name", ["table", "conversation", "live"])
def test_the_language_chosen_shows_at_once(page, studio, tables, name):
    page.goto(f"{studio.url}/static/v2/{name}.html")
    page.get_by_text("Autour de la table", exact=True).first.wait_for()
    page.locator(".lang-button").click()
    page.get_by_role("menuitemradio", name="English", exact=True).click()
    page.get_by_text("Around the table", exact=True).first.wait_for(timeout=5000)
    assert page.get_by_text("Autour de la table", exact=True).count() == 0


def test_the_bubbles_as_they_come_a_colour_a_person(page, studio, tables):
    table = listening(page, studio, tables)
    line = said(table, "Gib mir mal das Salz.", voice=0)
    bubble = page.locator(".table-bubble").first
    bubble.get_by_text("Gib mir mal das Salz.").wait_for()
    assert bubble.get_by_text("traduction…").is_visible()
    line["translated"] = "Passe-moi"
    table.touch(line)
    table.tell()
    bubble.get_by_text("Passe-moi").wait_for()
    said(table, "Hier, bitte.", "Tiens.", voice=1)
    said(table, "Ähm.", "Euh.")
    page.get_by_text("Euh.").wait_for()
    assert [re.search(r"\b(c\d|unknown)\b", b.get_attribute("class")).group() for b in page.locator(".table-bubble").all()] == ["c0", "c1", "unknown"]
    assert page.locator(".table-people-chips .table-chip").all_inner_texts() == ["Voix 1", "Voix 2"]
    colours = [b.evaluate("e => getComputedStyle(e).backgroundColor") for b in page.locator(".table-bubble").all()]
    assert len(set(colours)) == 3


def test_a_click_names_a_voice_all_its_bubbles_or_one(page, studio, tables):
    table = listening(page, studio, tables)
    for text, voice in (("Eins.", 0), ("Zwei.", 1), ("Drei.", 0)):
        said(table, text, f"FR {text}", voice=voice)
    who = page.locator(".table-bubble .table-who")
    who.nth(2).click()
    page.get_by_label("Qui est-ce ?").fill("Anna")
    page.keyboard.press("Space")                               # typed, not the button to speak
    page.keyboard.press("Enter")
    until(page, lambda: who.all_inner_texts() == ["Anna", "Voix 2", "Anna"])
    assert table.talk is None
    who.nth(2).click()
    page.get_by_label("Qui est-ce ?").fill("Bernd")
    page.get_by_role("button", name="Seulement cette bulle").click()
    until(page, lambda: who.all_inner_texts() == ["Anna", "Voix 2", "Bernd"])
    who.nth(1).click()                                         # two colours for one person: the name of the other chosen
    page.locator(".table-names").get_by_role("button", name="Anna").click()
    page.get_by_role("button", name="Enregistrer").click()
    until(page, lambda: who.all_inner_texts() == ["Anna", "Anna", "Bernd"])


def test_the_button_and_the_space_bar_held_to_speak(page, studio, tables):
    table = listening(page, studio, tables)
    button = page.locator(".table-talk")
    button.hover()
    page.mouse.down()
    page.get_by_text("Je vous écoute…").wait_for()
    assert table.talk is not None and table.talk["until"] is None
    page.mouse.up()
    until(page, lambda: table.talk["until"])
    table.talk = None                                          # what the microphone would have done
    table.tell()
    page.get_by_text("Je vous écoute…").wait_for(state="hidden")
    page.keyboard.down("Space")
    until(page, lambda: table.talk and table.talk["until"] is None)
    page.keyboard.up("Space")
    until(page, lambda: table.talk["until"])
    line = said(table, "Je voudrais de l'eau.", "Ich hätte gern Wasser.", who="me")
    table.speaker.say(line)
    table.touch(line)
    table.tell()
    page.get_by_role("button", name="Redire").click()
    until(page, lambda: len(table.speaker.said) == 2)


def test_the_voice_chosen_at_the_start_and_changed_while_it_listens(page, studio, tables, tmp_path):
    (tmp_path / "mine.wav").write_bytes(b"RIFF")
    studio.settings(voices=[{"id": "p", "type": "pocket", "name": "Pocket", "command": ["x"]}],
                    table={"my_voice": "recorded", "my_voice_file": str(tmp_path / "mine.wav"), "my_voice_name": "Camille"})
    page.goto(studio.url + PAGE)
    mine, neutral = page.get_by_role("button", name="Voix de Camille"), page.get_by_role("button", name="Neutre")
    mine.wait_for()
    assert mine.get_attribute("aria-pressed") == "true"
    neutral.click()
    page.get_by_role("button", name="Écouter la table").click()
    page.get_by_text("Personne n'a encore parlé").wait_for()
    table = tables.current
    assert tables.asked[0]["my_voice"] == "neutral"
    table.own_voice, used = "recorded", []                     # what the start of the real service sets
    table.speaker.use = used.append
    table.tell()
    mine.click()
    until(page, lambda: table.my_voice == "recorded" and mine.get_attribute("aria-pressed") == "true")
    page.keyboard.down("Space")                                # the space bar still speaks, it does not press the choice again
    until(page, lambda: table.talk is not None)
    page.keyboard.up("Space")
    neutral.click()
    until(page, lambda: table.my_voice == "neutral")
    assert used == [True, False]


def test_pause_then_the_end_and_the_voices_named_kept_then_removed(page, studio, tables, tmp_path):
    page.goto(studio.url + PAGE)
    page.locator(".table-keep-voices").check()
    page.get_by_text("Garder le texte", exact=True).click()
    page.get_by_role("button", name="Écouter la table").click()
    page.get_by_text("Personne n'a encore parlé").wait_for()
    table = tables.current
    said(table, "Eins.", "Un.", voice=0)
    page.get_by_role("button", name="Pause").click()
    page.locator(".live-dot.paused").wait_for()
    assert table.paused
    page.get_by_role("button", name="Reprendre").click()
    until(page, lambda: not table.paused)
    page.locator(".table-bubble .table-who").click()
    page.get_by_label("Qui est-ce ?").fill("Anna")
    page.get_by_role("button", name="Enregistrer").click()
    page.locator(".table-bubble .table-who", has_text="Anna").wait_for()
    page.get_by_role("button", name="Arrêter").click()
    assert not table.ended                                     # asked first
    page.locator("dialog").get_by_role("button", name="Arrêter").click()
    page.get_by_text("Écoute terminée").wait_for()
    page.get_by_text(re.compile("Voix gardées : Anna")).wait_for()
    assert "Anna : Eins." in table.file.read_text(encoding="utf-8")
    page.get_by_role("button", name="Supprimer toutes les voix").click()
    page.locator("dialog").get_by_role("button", name="Supprimer toutes les voix").click()
    page.get_by_text("1 voix supprimée.").wait_for()
    assert list((tmp_path / "voices").iterdir()) == []


def test_the_voices_kept_before_are_shown_and_removed_from_the_start(page, studio, tables, tmp_path):
    kept(tmp_path / "voices", now=time.time())[0].remember(named("Anna", "Bernd"))
    page.goto(studio.url + PAGE)
    page.get_by_text(re.compile("Voix gardées : Anna, Bernd")).wait_for()
    page.get_by_role("button", name="Supprimer toutes les voix").click()
    page.locator("dialog").get_by_role("button", name="Supprimer toutes les voix").click()
    page.get_by_text("2 voix supprimées.").wait_for()
    assert page.get_by_text(re.compile("Voix gardées")).count() == 0


def test_what_is_missing_is_said_and_the_page_opened_again_finds_the_table(page, studio, tables):
    table = listening(page, studio, tables)
    said(table, "Eins.", "Un.", voice=0)
    table.note("speakers", "no card")
    page.get_by_text("Les voix ne sont pas suivies (no card)").wait_for()
    page.reload()
    page.get_by_text("Un.", exact=True).wait_for()
    page.set_viewport_size({"width": 390, "height": 800})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def test_what_goes_through_internet_is_said(page, studio, tables, monkeypatch):
    real = table_module.engines
    monkeypatch.setattr("subtitles.web.routes.table.engines", lambda cfg: {**real(cfg), "transcription_here": False})
    page.goto(studio.url + PAGE)
    page.get_by_text("Ce qui est dit passe par internet : la transcription.").wait_for()
    assert SimpleNamespace(**tables.__dict__).current is None
