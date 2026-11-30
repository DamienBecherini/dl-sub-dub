"""Writing of the SRT and WebVTT subtitle files, and of the plain text of a sound (its subtitles without the times)."""
import re

from .segmentation import Cue, Settings, wrap_lines

PARAGRAPH_GAP_S = 2.0                  # a silence this long between two subtitles starts a new paragraph of the text
_TIMES = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)")


def hms(t: float, separator: str = ",") -> str:
    t = max(0.0, t)
    ms = round(t * 1000)
    h, rest = divmod(ms, 3_600_000)
    m, rest = divmod(rest, 60_000)
    s, ms = divmod(rest, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{separator}{ms:03d}"


def srt(cues: list[Cue], r: Settings | None = None) -> str:
    r = r or Settings()
    blocks = []
    for i, s in enumerate(cues, 1):
        blocks.append(f"{i}\n{hms(s.start)} --> {hms(s.end)}\n" + "\n".join(wrap_lines(s.text, r)) + "\n")
    return "\n".join(blocks)


def vtt(cues: list[Cue], r: Settings | None = None) -> str:
    r = r or Settings()
    blocks = ["WEBVTT\n"]
    for s in cues:
        blocks.append(f"{hms(s.start, '.')} --> {hms(s.end, '.')}\n" + "\n".join(wrap_lines(s.text, r)) + "\n")
    return "\n".join(blocks)


def plain_text(srt_text: str) -> str:
    """The text of a .srt without its numbers nor its times, to read or quote a podcast or an interview: the lines of a
    subtitle joined, the subtitles one after the other, a new paragraph after a silence of PARAGRAPH_GAP_S or more."""
    paragraphs, current, end = [], [], None
    for block in re.split(r"\n\s*\n", srt_text.replace("\r\n", "\n").strip()):
        lines = block.split("\n")
        at = next((n for n, line in enumerate(lines) if _TIMES.search(line)), None)
        if at is None:
            continue
        t = [int(x) for x in _TIMES.search(lines[at]).groups()]
        start, stop = t[0] * 3600 + t[1] * 60 + t[2] + t[3] / 1000, t[4] * 3600 + t[5] * 60 + t[6] + t[7] / 1000
        text = " ".join(" ".join(lines[at + 1:]).split())
        if not text:
            continue
        if current and end is not None and start - end >= PARAGRAPH_GAP_S:
            paragraphs.append(" ".join(current))
            current = []
        current.append(text)
        end = stop
    if current:
        paragraphs.append(" ".join(current))
    return "\n\n".join(paragraphs) + ("\n" if paragraphs else "")
