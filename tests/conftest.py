"""The tests check the French messages: language imposed, whatever the system's. They never touch the files of the
user folder (history, last project, speeds): an archived task would otherwise replace the real history."""
import os
import re
import tempfile
import time
from pathlib import Path

import pytest

# Before the code is imported: the folder of the application and of the user's data is a temporary one for the whole
# test process. The modules keep the paths of the data files from their import (last project, history, speeds…), and
# a thread of a test can save after the end of the test, once its own redirection below is undone: it then writes in
# this folder, never in the user's (02/12/2026: the project of a test became the user's last project, offered by the
# page). The processes the tests start inherit it.
_STATE = tempfile.mkdtemp(prefix="dl-sub-dub-tests-")
os.environ["LOCALAPPDATA"] = _STATE
os.environ["XDG_CONFIG_HOME"] = _STATE

from subtitles.web import last_project  # noqa: E402
from subtitles import gpu, i18n, language, source, tracks, transcripts  # noqa: E402
from subtitles.web import tasks, timing  # noqa: E402


@pytest.fixture(autouse=True)
def _french_language():
    i18n.set_language("fr")
    yield
    i18n.set_language(None)


def _redirect_user_files(patch, folder):
    patch.setattr(tasks, "HISTORY_FILE", folder / "history.json")
    patch.setattr(last_project, "FILE", folder / "last_project.json")
    patch.setattr(timing, "FILE", folder / "speeds.json")
    patch.setattr(timing, "_memory", None)
    patch.setattr(language, "USER_LISTS", folder / "function_words")     # the lists of the tool alone
    patch.setattr(transcripts, "ROOT", folder / "transcripts")            # tokens, cache, journal


@pytest.fixture(autouse=True)
def _user_files_in_tmp(tmp_path, monkeypatch):
    _redirect_user_files(monkeypatch, tmp_path / "user")


@pytest.fixture(autouse=True)
def _no_site_reading(monkeypatch):
    """The projects read the information of the sites in the background: never for real in the tests (no network,
    no yt-dlp); the tests of that reading replace it with their own."""
    def offline(url, command):
        raise source.SourceError("no site reading in the tests")
    monkeypatch.setattr(tracks, "site_info", offline)


@pytest.fixture(autouse=True)
def _no_card(monkeypatch):
    """The same result on every machine: what depends on the size of the graphics card gives it in its own test."""
    monkeypatch.setattr(gpu, "read_memory", lambda: None)


# --- the page in a real browser (tests/test_page_*.py) ---------------------------------------------------------------

@pytest.fixture(scope="session")
def _browser():
    """A browser driven by Playwright, for the tests of the page: `pip install ".[ui]"`. The one Playwright installed
    (`playwright install chromium`) if there is one, otherwise the Chrome or Edge of the machine. Without Playwright
    or without any browser, these tests are skipped: the rest of the suite needs neither. PAGE_TESTS=required (the
    CI) makes them fail instead: a job meant to run them must not pass by skipping them. PAGE_BROWSER=firefox runs
    them in the Firefox of the machine instead (WebDriver BiDi, a profile of its own made for the tests)."""
    required = os.environ.get("PAGE_TESTS") == "required"
    if required:
        import playwright.sync_api as sync_api
    else:
        sync_api = pytest.importorskip("playwright.sync_api", reason='tests of the page: pip install ".[ui]"')
    with sync_api.sync_playwright() as p:
        browser = None
        if os.environ.get("PAGE_BROWSER") == "firefox":
            browser = p.firefox.launch(channel="moz-firefox")
        for channel in (None, "chrome", "msedge") if browser is None else ():
            try:
                browser = p.chromium.launch(channel=channel)
                break
            except sync_api.Error:
                continue
        if browser is None:
            (pytest.fail if required else pytest.skip)("tests of the page: no browser (playwright install chromium, or Chrome, or Edge)")
        yield browser
        browser.close()


@pytest.fixture(scope="session")
def _small_media(tmp_path_factory):
    """A real small video and a voice file, made once by ffmpeg for all the tests of the page (see page_site.py)."""
    import page_site
    return page_site.small_media(tmp_path_factory.mktemp("media"))


@pytest.fixture
def studio(tmp_path, monkeypatch, _small_media):
    """The real service at work on real small videos, its edge alone replaced (see page_site.py)."""
    import page_site
    yield from page_site.serve(tmp_path, monkeypatch, _small_media)


@pytest.fixture
def page(_browser, request):
    """A page of its own for each test (nothing kept from one to the next), in French, which fails the test on an
    error of the page's code (an exception not caught, a console error). It is opened after the service of the test
    and closed before it stops: a request still on its way when the service stops would count as such an error."""
    for service_of_the_test in ("studio", "site"):
        if service_of_the_test in request.fixturenames:
            request.getfixturevalue(service_of_the_test)
    context = _browser.new_context(locale="fr-FR", viewport={"width": 1100, "height": 900})
    context.set_default_timeout(10_000)
    p = context.new_page()
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("console", lambda m: errors.append(f"{m.text} ({m.location.get('url', '')})") if m.type == "error" else None)
    p.tolerated = []                     # patterns of the errors a test expects (a project the service no longer knows: 404)
    yield p
    context.close()
    errors = [e for e in errors if not any(re.search(pattern, e) for pattern in p.tolerated)]
    assert not errors, errors


FAILURES_LOG = Path(__file__).parent / "failures.log"     # ignored by git


def pytest_runtest_logreport(report):
    """Each failure is written down with its date, so that a test that fails once in a while leaves a trace even when
    the next run passes: tests/failures.log (name of the test, phase, last line of the error)."""
    if report.failed:
        last = (report.longreprtext.strip().splitlines() or [""])[-1][:300]
        with FAILURES_LOG.open("a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {report.nodeid}  [{report.when}]  {last}\n")
