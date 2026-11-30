"""The requests of other programs in a real browser (fixture `studio`, see page_site.py): the band of the page while one
works, and its Stop, which ends the request even though the program that asked never comes back; Settings > Other
programs: a token created (its reference shown, never its value), then revoked."""
import socket
import sys
from pathlib import Path

from page_site import opened, until
from subtitles import config
from subtitles.transcripts import tokens
from subtitles.web import service, transcript_jobs

FAKE = Path(__file__).with_name("fake_ytdlp.py")


def agent_reading_a_slow_site(studio, monkeypatch):
    cfg = config.load()
    cfg["youtube"] = {**cfg["youtube"], "command": [sys.executable, str(FAKE)]}
    config.save(cfg)
    jobs = transcript_jobs.Jobs(studio.manager.queue, resolve=lambda host, port, family=0, kind=0: [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", port))])
    monkeypatch.setattr(service, "transcript_jobs", jobs)
    status, d = jobs.submit("vault-watch-agent", {"url": "https://www.youtube.com/watch?v=slow"})
    assert status == 202
    return jobs, jobs.jobs[d["id"]]


def test_the_band_says_who_works_and_stops_it(page, studio, monkeypatch):
    jobs, job = agent_reading_a_slow_site(studio, monkeypatch)
    opened(page, studio)
    band = page.locator(".agent-band")
    band.wait_for()
    assert "Travail en cours pour un autre programme : vault-watch-agent" in band.inner_text()
    assert "Il demande le texte d'une vidéo" in band.inner_text() and "youtube.com/watch?v=slow" in band.inner_text()
    band.get_by_role("button", name="Arrêter").click()
    until(page, lambda: job.state == "cancelled", "the request stopped")
    band.wait_for(state="detached", timeout=10_000)
    assert jobs.active() is None


def test_a_token_is_made_and_revoked_from_the_settings(page, studio):
    page.goto(studio.url + "/settings#programs")
    page.get_by_role("heading", name="Autres programmes").wait_for()
    page.get_by_label("Nom du programme").fill("mon-agent")
    page.get_by_role("button", name="Créer son jeton").click()
    made = page.locator(".attention", has_text="Jeton de mon-agent créé")
    made.wait_for()
    value = tokens.file_of("mon-agent").read_text(encoding="utf-8").strip()
    assert "file:" in made.inner_text() and "mon-agent.token" in made.inner_text() and value not in page.content()
    row = page.locator(".agent-clients li", has_text="mon-agent")
    row.get_by_role("button", name="Révoquer").click()
    until(page, lambda: tokens.clients() == [], "the token revoked")
    row.wait_for(state="detached")
    assert page.get_by_text("Aucun programme n'a de jeton.").is_visible()
