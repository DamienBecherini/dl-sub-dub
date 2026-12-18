"""The sound of a table (the Around the table tab) cut into bubbles: one for what one person says in one go.

`TurnCutter` follows who speaks when (speakers_worker.py: for each 10 ms, how likely each voice is to be speaking) and
ends a piece at a silence, or where the voice changes: cut at the silences only, two bubbles out of three held two
people (measured on 16/12/2026 on eight German voices). `SilenceCutter` does without it, at the silences only
(live_audio.Cutter): what is left when the model of the voices cannot run.

Both count in frames of 10 ms from the start of the listening, and give `Piece`s. Pure: no device, tested alone.

A piece is transcribed with the sound before it, of which `own_words` then leaves the words out.
"""
import re
from typing import NamedTuple

from . import live_audio

FRAME = live_audio.RATE // 100          # samples in a frame
VOICES = 8                              # the voices the model tells apart at once


class Piece(NamedTuple):
    start: int                          # first frame
    end: int                            # frame after the last
    clean: object                       # for each frame, whether that voice speaks alone there (bool array), None: not known


EDGE_S = 0.2                            # a word this much before a piece is still its own: the times of the words are not exact


def own_words(words: list[dict], since: float, last: str) -> str:
    """What was said in a piece transcribed with the sound before it: its words ({"word", "start", "end"}, in seconds)
    from `since` on, where it starts. `last`: the bubble before, which may have the word at the edge already."""
    def plain(text):
        return re.findall(r"\w+", text.lower())
    middles = [((w["start"] + w["end"]) / 2, str(w["word"]).strip()) for w in words]
    edge = [word for at, word in middles if since - EDGE_S <= at < since]
    if edge and (end := plain(edge[-1])) and end[-1] in plain(last)[-3:]:
        edge = []
    return " ".join(edge + [word for at, word in middles if at >= since])


class TurnCutter:
    """`quietest(a, b)` → the quietest frame between two, where a sentence too long is cut."""

    SPEAKS = 0.5                        # a voice this likely speaks
    SMOOTH = 20                         # frames a voice is followed over: a word of someone else does not cut
    BEFORE = 35                         # kept before the first frame of a voice (the model hears it a little late)
    SILENCE = 45                        # a silence that ends a piece
    AFTER = 12                          # kept of it
    CHANGE = 45                         # another voice for that long: theirs from its start
    LONGEST = 900
    LOOK_BACK = 200
    SHORTEST = 40

    def __init__(self, quietest=lambda a, b: b):
        import numpy as np
        self.np = np
        self.quietest = quietest
        self.frames = 0
        self.kept = np.zeros((0, VOICES), np.float32)      # the last frames, from `first`
        self.first = 0
        self.start: int | None = None                      # the piece going on
        self.voice = self.active = 0
        self.other: tuple[int, int] | None = None          # another voice, and since when

    @property
    def speaking(self) -> bool:
        return self.start is not None

    def feed(self, p) -> list[Piece]:
        np, out = self.np, []
        p = np.asarray(p, np.float32).reshape(-1, VOICES)
        self.kept = np.concatenate([self.kept, p])
        for _ in range(len(p)):
            out += self._frame(self.frames)
            self.frames += 1
        keep = min(self.frames - self.SMOOTH, self.start if self.start is not None else self.frames) - self.BEFORE
        if keep - self.first > 1000:
            self.kept, self.first = self.kept[keep - self.first:], keep
        return out

    def _at(self, a: int, b: int):
        return self.kept[max(0, a - self.first):max(0, b - self.first)]

    def _frame(self, i: int) -> list[Piece]:
        now = self._at(max(0, i - self.SMOOTH + 1), i + 1).mean(0)
        loudest, speaks = int(now.argmax()), now.max() > self.SPEAKS
        if self.start is None:
            if speaks:
                self.start, self.voice, self.active, self.other = max(0, i - self.BEFORE), loudest, i, None
            return []
        if self._at(i, i + 1).max() > self.SPEAKS:
            self.active = i
        if i - self.active >= self.SILENCE:
            return self._end(self.active + self.AFTER)
        if speaks and loudest != self.voice and now[self.voice] < self.SPEAKS:
            if self.other is None or self.other[0] != loudest:
                self.other = (loudest, i - self.SMOOTH // 2)
            if i - self.other[1] >= self.CHANGE:
                voice, since = self.other
                return self._end(since, voice)
            return []
        self.other = None
        if i - self.start >= self.LONGEST:
            return self._end(min(i, max(self.start + 1, self.quietest(i - self.LOOK_BACK, i))), self.voice)
        return []

    def _end(self, end: int, then: int | None = None) -> list[Piece]:
        """The piece ends at `end`; `then`: the voice that goes on from there."""
        start, voice = self.start, self.voice
        self.start, self.other = (None if then is None else end), None
        if then is not None:
            self.voice = then
        if end - start < self.SHORTEST:
            return []
        p = self._at(start, end)
        others = self.np.delete(p, voice, axis=1).max(1)
        return [Piece(start, end, (p[:, voice] > self.SPEAKS) & (others < 0.4))]

    def flush(self) -> list[Piece]:
        return [] if self.start is None else self._end(min(self.frames, self.active + self.AFTER))


class SilenceCutter:
    """The same from the sound alone: a piece a sentence, whoever speaks in it."""

    def __init__(self):
        self.cutter = live_audio.Cutter(end_silence_s=0.5)

    @property
    def speaking(self) -> bool:
        return self.cutter.speaking

    def feed(self, block) -> list[Piece]:
        self.cutter.feed(block)
        return self._cuts()

    def _cuts(self) -> list[Piece]:
        cuts, self.cutter.cuts = self.cutter.cuts, []
        return [Piece(a // FRAME, b // FRAME, None) for a, b, kept in cuts if kept]

    def flush(self) -> list[Piece]:
        self.cutter.flush()
        return self._cuts()
