"""yt-dlp cannot solve YouTube's challenge (the site changed its player): the download would go on slowed down or in a
poorer format, so it stops before it starts, its message kept, and the downloads wait for the user's choice (update
yt-dlp, or go on all the same). And the original sound before an automatic dubbing the site marks as its default."""
import sys
import time
from pathlib import Path

import pytest

from subtitles import config, source, tracks
from subtitles.project import Stage, StageState
from subtitles.web import downloads, observed
from subtitles.web.manager import Manager
from subtitles.web.tasks import TaskQueue
from helpers import titled

S = StageState
A, B, C = "https://x.example/a", "https://x.example/b", "https://x.example/c"

# What yt-dlp wrote on 2026-12-11 with an EJS solver too old for YouTube's new player, then it went on slowly.
DEGRADED = r'''
import sys, time
from pathlib import Path
out = Path(sys.argv[sys.argv.index("-o") + 1].replace("%(ext)s", "mp4"))
print("[youtube] [jsc:node] Solving JS challenges using node", flush=True)
print('WARNING: [youtube] [jsc] Error solving n challenge request using "node" provider: Error running node process (returncode: 1): <anonymous_script>:4332', flush=True)
print("    a.addOnDisposeCallback(g.vb(g.yk, b));", flush=True)
print("", flush=True)
print("TypeError: a.addOnDisposeCallback is not a function", flush=True)
print("    at g.W (eval at <anonymous> ([stdin]:58:6268), <anonymous>:4332:7)", flush=True)
print("WARNING: [youtube] zToOAvC_gIM: n challenge solving failed: Some formats may be missing.", flush=True)
(out.parent / (out.name + ".part")).write_text("x")
if "--done" in sys.argv:
    out.write_text("video")
    raise SystemExit(0)
time.sleep(60)
'''


def _fake(tmp_path, text):
    fake = tmp_path / "fake_ytdlp.py"
    fake.write_text(text, encoding="utf-8")
    return [sys.executable, str(fake)]


@pytest.fixture
def info(monkeypatch):
    monkeypatch.setattr(source, "youtube_info", lambda url, command, folder, name: {"title": "Clip", "video": Path(folder) / "Clip.mp4"})


def test_stopped_before_it_runs_slowed_down_with_its_message(tmp_path, info):
    lines = []
    t0 = time.monotonic()
    with pytest.raises(source.DownloadDegraded) as stopped:
        source.download_youtube(A, _fake(tmp_path, DEGRADED), lambda s: None, tmp_path, "Clip", on_line=lines.append, stop_if_degraded=True)
    assert time.monotonic() - t0 < 20                                       # killed, not waited for
    said = stopped.value.lines
    assert said[0].startswith("WARNING: [youtube] [jsc] Error solving") and "TypeError: a.addOnDisposeCallback is not a function" in said
    assert said[-1].endswith("Some formats may be missing.") and "" not in said
    assert str(stopped.value) == source.i18n.t("err.ytdlp_degraded")
    assert not list(tmp_path.glob("Clip.mp4*"))                             # its partial files deleted


def test_going_on_all_the_same_downloads(tmp_path, info):
    command = [*_fake(tmp_path, DEGRADED), "--done"]
    assert source.download_youtube(A, command, lambda s: None, tmp_path, "Clip", on_line=lambda s: None) == tmp_path / "Clip.mp4"


def test_a_runtime_that_fails_before_another_succeeds_is_no_reason_to_stop(tmp_path, info):
    text = '''
import sys
from pathlib import Path
out = Path(sys.argv[sys.argv.index("-o") + 1].replace("%(ext)s", "mp4"))
print('WARNING: [youtube] [jsc] Error solving n challenge request using "deno" provider: not found', flush=True)
print("[youtube] [jsc:node] Solving JS challenges using node", flush=True)
out.write_text("video")
'''
    assert source.download_youtube(A, _fake(tmp_path, text), lambda s: None, tmp_path, "Clip", on_line=lambda s: None,
                                   stop_if_degraded=True) == tmp_path / "Clip.mp4"


def test_the_original_sound_before_a_dubbing_marked_default():
    f = source.ytdlp_format(1080, 160)
    assert f.split("/")[:3] == ["bv*[height<=1080]+ba[abr<=160][format_note*=original]", "bv*[height<=1080]+ba[format_note*=original]",
                                "bv*[height<=1080]+ba[abr<=160]"]
    site = tracks.summarize({"language": "en-US", "formats": [
        {"vcodec": "none", "language": "en-US", "format_note": "American English - dubbed-auto (default)"},
        {"vcodec": "none", "language": "fr-FR", "format_note": "Français (France) - original (original)"}]})
    assert site["language"] == "fr-FR"                                      # spoken: the original, not yt-dlp's default
    assert tracks.summarize({"language": "it", "formats": []})["language"] == "it"


# --- the downloads of a project wait for the user's choice ---
@pytest.fixture
def g(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "load", lambda: {"output_dir": str(tmp_path / "out"), "youtube": {"command": ["yt-dlp"], "max_height": 1080}})
    monkeypatch.setattr(downloads.DownloadJob, "start", lambda self: None)       # run by hand below
    monkeypatch.setattr(observed, "measure_durations", lambda *_a: None)
    return Manager(TaskQueue(history=[]), start=False)


def test_the_downloads_wait_for_the_choice_then_go_on(g, tmp_path, monkeypatch):
    asked = []

    def download(url, command, log, folder, name, cancelled, extra=(), on_line=None, keep_partial=lambda: False, stop_if_degraded=False):
        asked.append((url, stop_if_degraded))
        if stop_if_degraded:
            raise source.DownloadDegraded("stopped", ["WARNING: [youtube] x: n challenge solving failed"])
        f = Path(folder) / (titled(name, url[-1]) + ".mp4")
        f.write_bytes(b"video")
        return f

    monkeypatch.setattr(source, "download_youtube", download)
    (tmp_path / "list").mkdir()
    run = g.projects.create((tmp_path / "list").as_posix(), [{"source": s} for s in (A, B, C)], {"pause": False}, title="List")
    fetching = g.projects.fetching
    g.projects.feed()
    for job in list(fetching.downloads.values()):
        job.run()
    assert [i.state(Stage.DOWNLOAD) for i in run.project.items] == [S.TODO, S.TODO, S.TODO]    # back to do, not failed
    hold = run.summary()["ytdlp_hold"]
    assert hold["lines"] == ["WARNING: [youtube] x: n challenge solving failed"] and len(hold["titles"]) == 2
    g.projects.feed()
    assert not fetching.downloads                                           # none starts while it waits
    assert run.state == "running"                                           # the project waits for them
    fetching.release(allow_degraded=True)                                   # "go on all the same"
    assert run.summary()["ytdlp_hold"] is None
    g.projects.feed()
    for job in list(fetching.downloads.values()):
        job.run()
    assert asked[-2:] == [(A, False), (B, False)]
    assert [i.state(Stage.DOWNLOAD) for i in run.project.items][:2] == [S.DONE, S.DONE]
