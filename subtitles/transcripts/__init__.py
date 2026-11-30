"""The text of a video for other programs (an agent, an assistant): `/api/transcripts` (see docs/reference.md, "For
other programs: the text of a video").

One request is one public video of an allowed site; it returns its timestamped text in its spoken language: the
subtitles written on the site, otherwise those the site generates, otherwise the audio alone transcribed by the
transcription server of the settings. Nothing is translated nor dubbed, no project is made.

The modules: `errors` (the stable codes of the contract), `addresses` (which addresses are accepted), `tokens` (one
named token per client), `store` (cache, journal, quota), `lines` (subtitles of the site read and cleaned), `site`
(yt-dlp, without the user's accounts nor options). The work of one request is in web/transcript_jobs.py, its routes
in web/routes/transcripts.py.
"""
from pathlib import Path

from .. import config

CONTRACT = 1
ROOT: Path | None = None               # the tests put it elsewhere; otherwise <folder of the settings>/transcripts


def root() -> Path:
    """The folder of this function: cache, journal, working folders (read again at each call: the folder of the
    settings can move)."""
    return ROOT or config.user_dir() / "transcripts"


def settings(cfg: dict) -> dict:
    """The [transcripts] table of the settings, with its defaults."""
    t = dict(cfg.get("transcripts") or {})
    return {"sites": [str(s).lower().strip(".") for s in t.get("sites") or [] if str(s).strip()],
            "peertube": [str(s).lower().strip(".") for s in t.get("peertube") or [] if str(s).strip()],
            "max_work_min": float(t.get("max_work_min", 60) or 0),
            "per_hour": int(t.get("per_hour", 20) or 0), "per_day": int(t.get("per_day", 100) or 0),
            "cache_days": float(t.get("cache_days", 7) or 0), "cache_mb": float(t.get("cache_mb", 200) or 0)}
