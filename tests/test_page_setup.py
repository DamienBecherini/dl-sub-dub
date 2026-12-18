"""Settings › Installation in a real browser, on the real service (fixture `studio`, see page_site.py): the machine and
what is ready shown, a small model installed after its size and its licence were agreed to, the page loaded again once
it is in the settings (however short the installation), an installation stopped. Nothing is downloaded: the steps of
an installation are replaced, the machine is one of the test, and no address is asked."""
import threading
from pathlib import Path

import pytest


from subtitles import bricks, config, hub_access, machine, setup
from subtitles.machine import Chip, Machine

PAGE = "/settings#setup"
OURS = Machine("windows", "Core Ultra 9", 16, 32212, (Chip("nvidia", "NVIDIA GeForce RTX", 8151), Chip("intel", "Intel(R) Arc(TM) 140T GPU", 0)), 190)


@pytest.fixture
def installer(studio, monkeypatch, tmp_path):
    """The installer without the network: `go` lets an installation end (set: it ends at once)."""
    monkeypatch.setattr(machine, "read", lambda: OURS)
    monkeypatch.setattr(setup, "_answer", lambda url, timeout=1.5: None)
    monkeypatch.setattr(bricks, "root", lambda: tmp_path / "models")
    monkeypatch.setattr(hub_access, "probe", lambda engine, token="": {"state": "signed_out", "detail": ""})    # no account on this machine
    monkeypatch.setattr(hub_access, "_known", {})
    go = threading.Event()
    go.set()

    def run(p, log=print, cancelled=lambda: False, step=lambda i, n: None):
        step(0, len(p["steps"]))
        log("Collecting " + p["brick"])
        while not go.wait(0.05):
            if cancelled():
                raise bricks.Stopped
        for s in p["steps"]:                                # what each step would bring is there
            for made in (Path(p["python"]), *([Path(s["to"])] if "to" in s and s["do"] != "venv" else [])):
                made.parent.mkdir(parents=True, exist_ok=True)
                made.write_bytes(b"")
        bricks._done(p).write_text(p["name"], encoding="utf-8")
    monkeypatch.setattr(bricks, "run", run)
    return go


def _row(page, name: str):
    return page.locator(".setup-list li").filter(has_text=name)


def test_the_page_says_the_machine_what_is_ready_and_what_is_advised(page, studio, installer):
    page.goto(studio.url + PAGE)
    page.get_by_text("Core Ultra 9 · 16 cœurs · 31 Go de mémoire").wait_for()
    page.get_by_text("NVIDIA GeForce RTX · 8 Go sur la carte").wait_for()
    assert page.locator(".setup-tab").count() == 4
    advised = page.locator(".setup-advice")
    assert "Qwen4-35B-A3B, UD-IQ2_XS" in advised.inner_text() and "24,5 Go à télécharger" in advised.inner_text()
    assert _row(page, "Pocket TTS").get_by_role("button", name="Installer").is_enabled()
    page.get_by_text("Aucun serveur de modèle ne répond sur cette machine").wait_for()


def test_a_model_set_up_in_wsl_is_said_already_set_up_with_no_install_button(page, studio, installer):
    wsl = ["wsl", "-d", "Ubuntu", "--", "/home/me/doublage/.venv/bin/python"]
    studio.settings(voices=[{"id": "omnivoice", "type": "omnivoice", "name": "OmniVoice", "command": wsl, "wsl": True, "model": "/m"}],
                    dubbing={"engine": "omnivoice"}, conversation={"voice_engine": "omnivoice"},
                    table={"speakers": {"command": wsl, "wsl": True, "model": "/d", "voiceprint": "/v"}})
    page.goto(studio.url + PAGE)
    _row(page, "OmniVoice").get_by_text("déjà réglé : OmniVoice (par WSL)").wait_for()
    assert _row(page, "OmniVoice").get_by_role("button").count() == 0 and "à télécharger" not in _row(page, "OmniVoice").inner_text()
    assert _row(page, "Nemotron").get_by_text("déjà réglé (par WSL)").is_visible() and _row(page, "Nemotron").get_by_role("button").count() == 0
    assert _row(page, "Pocket TTS").get_by_role("button", name="Installer").is_enabled()          # not in the settings: to install


def test_the_day_the_choice_was_reviewed_is_written_as_the_page_speaks_wherever_one_is(page, studio, installer):
    """The day came out as the browser writes it, and as the one before anywhere west of Greenwich (18/12/2026)."""
    context = page.context.browser.new_context(locale="en-US", timezone_id="America/Los_Angeles")
    try:
        far = context.new_page()
        far.goto(studio.url + PAGE)                         # the page is in French: the settings of the test say so
        y, m, d = setup.advice.known()["checked"].isoformat().split("-")
        far.get_by_text(f"choix revu le {d}/{m}/{y}").wait_for()
    finally:
        context.close()


def test_a_model_is_installed_after_an_agreement_and_the_page_reads_the_settings_again(page, studio, installer):
    page.goto(studio.url + PAGE)
    row = _row(page, "Pocket TTS")
    row.get_by_role("button", name="Installer").click()
    asked = page.get_by_role("alertdialog")
    assert "Installer Pocket TTS" in asked.inner_text() and "CC-BY-4.0" in asked.inner_text() and "2,3 Go" in asked.inner_text()     # PyTorch with it
    assert "PyTorch (2,2 Go de ce total)" in asked.inner_text()
    asked.get_by_role("button", name="Annuler").click()
    assert not config.load().get("voices")                  # nothing done without a yes
    row.get_by_role("button", name="Installer").click()
    # over before the page could see it run: it loads again all the same, the other settings must show the new engine
    with page.expect_navigation():
        page.get_by_role("alertdialog").get_by_role("button", name="Installer").click()
    _row(page, "Pocket TTS").get_by_text("installé").wait_for()
    assert "à télécharger" not in _row(page, "Pocket TTS").inner_text() and "CC-BY-4.0" in _row(page, "Pocket TTS").inner_text()
    assert [e["id"] for e in config.load()["voices"]] == ["pocket"]
    locked = page.locator(".clone-unlock")                            # it speaks; what its cloning waits for is said under the list
    locked.get_by_text("Pocket TTS ne peut pas encore cloner une voix sur cette machine").wait_for()
    assert locked.get_by_label("Jeton Hugging Face").is_visible() and "hf auth login" in locked.locator("code").inner_text()
    _row(page, "OmniVoice").get_by_role("button", name="Installer").click()
    assert "PyTorch" not in page.get_by_role("alertdialog").inner_text()        # it is there now: no longer spoken of


def test_an_installation_is_followed_and_stopped_from_the_page(page, studio, installer):
    installer.clear()                                       # a long download
    page.goto(studio.url + PAGE)
    row = _row(page, "OmniVoice")
    row.get_by_role("button", name="Installer").click()
    asked = page.get_by_role("alertdialog")
    assert "interdit l'usage commercial" in asked.inner_text() or "usage commercial" in asked.inner_text()
    asked.get_by_role("button", name="Installer").click()
    row.get_by_text("étape 1 sur").wait_for()
    page.get_by_text("Collecting omnivoice").wait_for()
    assert _row(page, "Pocket TTS").get_by_role("button", name="Installer").is_disabled()       # one at a time
    row.get_by_role("button", name="Arrêter").click()
    page.get_by_text("L'installation de OmniVoice a été arrêtée. Installer la reprend.").wait_for()      # by its name, and not as a failure
    assert page.get_by_role("alert").count() == 0
    assert row.get_by_role("button", name="Installer").is_enabled() and not config.load().get("voices")
