"""In a real browser, on the real service (fixture `studio`, see page_site.py): yt-dlp cannot solve YouTube's challenge,
the download stops before it starts, and the page says why (with the message of yt-dlp) and asks: try again after an
update, or go on all the same; going on downloads the video and the project ends."""
from page_site import ADDRESS, opened, until
from subtitles import source
from subtitles.project import Stage

MESSAGE = ["WARNING: [youtube] [jsc] Error solving n challenge request using \"node\" provider",
           "TypeError: a.addOnDisposeCallback is not a function",
           "WARNING: [youtube] zToOAvC_gIM: n challenge solving failed: Some formats may be missing."]


def test_a_download_on_hold_says_why_and_goes_on_when_asked(page, studio, tmp_path):
    asked = []

    def download(url, command, log=print, folder=None, name=None, cancelled=lambda: False, extra=(), on_line=None,
                 keep_partial=lambda: False, stop_if_degraded=False):
        asked.append(stop_if_degraded)
        if stop_if_degraded:
            raise source.DownloadDegraded(source.i18n.t("err.ytdlp_degraded"), MESSAGE)
        return studio.download(url, command, log, folder, name, cancelled, extra, on_line, keep_partial)

    studio._monkeypatch.setattr(source, "download_youtube", download)
    opened(page, studio)
    page.locator("#v2-entries").fill(ADDRESS)
    page.get_by_role("button", name="Ajouter", exact=True).click()
    page.get_by_text("A talk online").first.wait_for()
    until(page, lambda: studio.manager.projects.all, "the project made by the page")
    run = next(iter(studio.manager.projects.all.values()))
    page.locator(".run-main").click()
    notice = page.locator(".ytdlp-notice")
    notice.get_by_text("Téléchargements en attente").wait_for()
    assert "A talk online" in notice.inner_text()
    notice.get_by_text("Message de yt-dlp").click()
    notice.get_by_text("TypeError: a.addOnDisposeCallback is not a function").wait_for()
    page.screenshot(path=str(tmp_path / "hold.png"), full_page=True)
    assert [str(i.state(Stage.DOWNLOAD)) for i in run.project.items] == ["todo"] and not studio.downloaded
    notice.get_by_role("button", name="Continuer quand même").click()
    page.locator(".nav-bar .chip.state-done").wait_for()
    assert asked == [True, False] and studio.downloaded == [ADDRESS]
    assert page.locator(".ytdlp-notice").count() == 0
