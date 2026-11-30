"""yt-dlp for the requests of other programs: the information of the video, the subtitles of the site, the audio alone.

yt-dlp runs with the command of the settings, but none of their download options, and with what keeps a request of
an agent from using the user's accounts or doing more than reading: no cookies (neither a file nor a browser, even if
its configuration file asks for them), no command run after a download, no archive of downloads, no generic extractor
(see addresses.py), one video, no thumbnail, no SponsorBlock (it would cut the audio and shift the times). Its own
configuration file is still read: it declares the JavaScript runtime YouTube needs.

The programs run with a lower priority, and each one has a time limit; a cancellation kills them with their children.
Their output stays in the log of the service, never in an answer.
"""
import json
import logging
import os
import re
import shutil
import subprocess
import threading
from collections import deque
from pathlib import Path

from .. import cancellation, source, ytdlp
from ..web import dlprogress
from .errors import Cancelled, TranscriptError

log = logging.getLogger("subtitles.web")

AGENT_OPTIONS = ["--no-playlist", "--use-extractors", "default,-generic", "--no-cookies-from-browser", "--no-cookies",
                 "--no-exec", "--no-download-archive", "--no-sponsorblock", "--no-write-thumbnail", "--no-embed-thumbnail",
                 "--no-write-comments", "--no-split-chapters"]
INFO_TIMEOUT_S = 180
SUBTITLES_TIMEOUT_S = 300
AUDIO_TIMEOUT_S = 1800
AUDIO_MB_PER_MINUTE = 4                      # generous: the audio alone, or the smallest file when there is none
_UNAVAILABLE = re.compile(r"private video|video unavailable|has been removed|not available|sign in|members[- ]only|"
                          r"confirm your age|age-restricted|geo|country|copyright|this video is no longer|http error 404|"
                          r"http error 410|does not exist", re.I)


def _lower_priority() -> tuple[list[str], dict]:
    """What starts a program with a lower priority: a prefix of the command, options of Popen."""
    if os.name == "nt":
        return [], {"creationflags": subprocess.BELOW_NORMAL_PRIORITY_CLASS}
    nice = shutil.which("nice")
    return ([nice, "-n", "10"] if nice else []), {}


def run(args: list[str], cancelled, timeout_s: float, step: str, on_line=None) -> tuple[int, str, str]:
    """Runs a program → (exit code, its standard output, the end of its error output). Cancelled: killed with its
    children, Cancelled raised; past `timeout_s`: killed, TranscriptError timeout."""
    prefix, options = _lower_priority()
    try:
        p = subprocess.Popen([*prefix, *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
                             env={**os.environ, "PYTHONIOENCODING": "utf-8"}, **options)
    except OSError as e:
        log.warning("transcripts: %s cannot start: %s", step, e)
        raise TranscriptError("site_error") from None
    out: list[str] = []
    err: deque[str] = deque(maxlen=40)

    def read(stream, keep, tell):
        for raw in iter(stream.readline, b""):
            line = raw.decode("utf-8", "replace")
            keep(line)
            if tell:
                try:
                    tell(line)
                except Exception:                           # noqa: BLE001 (a display problem never stops the work)
                    pass
    readers = [threading.Thread(target=read, args=(p.stdout, out.append, on_line), daemon=True),
               threading.Thread(target=read, args=(p.stderr, err.append, None), daemon=True)]
    for r in readers:
        r.start()
    killed = []

    def kill():
        killed.append(True)
        source._kill_tree(p)
    forget = cancellation.listen(cancelled, kill, 0.5)
    try:
        p.wait(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        source._kill_tree(p)
        raise TranscriptError("timeout", step=step) from None
    finally:
        forget()
        for r in readers:
            r.join(timeout=5)
    if killed:
        raise Cancelled()
    return p.returncode, "".join(out), "".join(err)


def _failure(stderr: str, step: str) -> TranscriptError:
    log.warning("transcripts: yt-dlp failed (%s): %s", step, stderr.strip()[-500:])
    return TranscriptError("unavailable") if _UNAVAILABLE.search(stderr) else TranscriptError("site_error")


def _date(d: str) -> str | None:
    return f"{d[:4]}-{d[4:6]}-{d[6:8]}" if re.fullmatch(r"\d{8}", d or "") else None


def summarize(d: dict) -> dict:
    """What a request keeps of `yt-dlp -J`."""
    chapters = [{"start": round(float(c.get("start_time") or 0), 3), "title": str(c.get("title") or "")}
                for c in d.get("chapters") or [] if isinstance(c, dict)]
    return {"type": d.get("_type") or "video", "live": d.get("is_live") or d.get("live_status") in ("is_live", "is_upcoming"),
            "url": d.get("webpage_url") or d.get("original_url") or "", "site": str(d.get("extractor_key") or d.get("extractor") or "").lower(),
            "video_id": str(d.get("id") or ""), "title": d.get("title") or "", "channel": d.get("channel") or d.get("uploader") or "",
            "upload_date": _date(str(d.get("upload_date") or "")), "duration_s": d.get("duration"),
            "language": d.get("language") or "", "description": d.get("description") or "", "chapters": chapters,
            "subtitles": sorted(k for k in (d.get("subtitles") or {}) if k != "live_chat"),
            "auto": sorted(d.get("automatic_captions") or {})}


def info(url: str, cfg: dict, cancelled) -> dict:
    try:
        args = [*source._command(ytdlp.command(cfg)), *AGENT_OPTIONS, "-J", url]
    except source.SourceError:
        log.warning("transcripts: yt-dlp is not in the PATH")
        raise TranscriptError("site_error") from None
    code, out, err = run(args, cancelled, INFO_TIMEOUT_S, "fetching")
    if code != 0:
        raise _failure(err, "fetching")
    try:
        d = json.loads(out)
    except ValueError:
        raise TranscriptError("site_error") from None
    return summarize(d if isinstance(d, dict) else {})


def _base(code: str) -> str:
    return re.split(r"[-_]", code or "", maxsplit=1)[0].lower()


def choose(summary: dict, wanted: str | None) -> dict | None:
    """The subtitles of the site to read: {key, generated, language}, or None (the audio is transcribed). Written ones
    in the spoken language first, then the ones the site generates in it; without a known language, only a single
    generated track in the original language (the written ones are often translations)."""
    spoken = wanted or summary["language"]
    written, auto = summary["subtitles"], summary["auto"]
    if spoken:
        for k in written:
            if k == spoken or _base(k) == _base(spoken):
                return {"key": k, "generated": False, "language": spoken}
        for k in (f"{spoken}-orig", *(a for a in auto if a.endswith("-orig") and _base(a) == _base(spoken))):
            if k in auto:
                return {"key": k, "generated": True, "language": spoken}
        if not wanted and spoken in auto and not any(a.endswith("-orig") for a in auto):
            return {"key": spoken, "generated": True, "language": spoken}
        return None
    originals = [a for a in auto if a.endswith("-orig")]
    if len(originals) == 1:
        return {"key": originals[0], "generated": True, "language": originals[0].removesuffix("-orig")}
    return None


def subtitles(url: str, cfg: dict, chosen: dict, work: Path, cancelled) -> str:
    """The text of the subtitle file of the site (WebVTT, or SRT)."""
    base = ytdlp.command(cfg)
    try:
        args = [*source._command(base), *AGENT_OPTIONS, "--skip-download", "--sub-langs", chosen["key"],
                "--write-auto-subs" if chosen["generated"] else "--write-subs", "--sub-format", "vtt/srt/best",
                "--convert-subs", "vtt", "-o", "subtitle:" + source.remote_path(work, base) + "/subtitles.%(ext)s", url]
    except source.SourceError:
        raise TranscriptError("site_error") from None
    code, _out, err = run(args, cancelled, SUBTITLES_TIMEOUT_S, "fetching")
    if code != 0:
        raise _failure(err, "fetching")
    found = sorted(work.glob("subtitles.*.vtt")) or sorted(work.glob("subtitles.*.srt"))
    if not found:
        return ""
    return found[0].read_text(encoding="utf-8", errors="replace")


def audio(url: str, cfg: dict, work: Path, cancelled, progress=lambda percent: None) -> Path:
    """The audio alone (the smallest file of the site when it has no audio alone), in `work`."""
    base = ytdlp.command(cfg)
    try:
        args = [*source._command(base), *AGENT_OPTIONS, "--newline", "-f", "ba/w", "--no-part",
                "-o", source.remote_path(work, base) + "/audio.%(ext)s", url]
    except source.SourceError:
        raise TranscriptError("site_error") from None

    def line(text):
        m = dlprogress._PROGRESS.match(text.strip())
        if m:
            progress(min(100.0, float(m.group("percent"))))
    code, _out, err = run(args, cancelled, AUDIO_TIMEOUT_S, "downloading", on_line=line)
    if code != 0:
        raise _failure(err, "downloading")
    found = [p for p in work.glob("audio.*") if p.is_file() and not p.name.endswith((".part", ".ytdl"))]
    if not found:
        raise TranscriptError("site_error")
    got = max(found, key=lambda p: p.stat().st_size)
    try:
        kinds = source.stream_types(got)
    except source.SourceError:
        raise TranscriptError("no_audio") from None
    if "audio" not in kinds:
        raise TranscriptError("no_audio")
    if "video" in kinds:                    # no audio alone on the site: its sound is taken out, the picture left
        try:
            sound = source.extract_audio(got, work / "sound")
        except source.SourceError:
            raise TranscriptError("no_audio") from None
        got.unlink(missing_ok=True)
        got = sound
    return got
