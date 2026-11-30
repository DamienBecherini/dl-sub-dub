"""The sound of a listening (the Video calls and listening tab): the devices of the computer, and one capture per
source, cut into sentences at the silences.

A source is a microphone (you), or the listening of an output: what the computer plays on those speakers or that
headset, the sound of a video call application (Zoom, Teams) or of a video player. Both come through SoundCard, the
optional dependency `live` (pip install ".[live]"; docs/video-calls.md): on Windows it listens to any output without
anything else to install; on Linux through PulseAudio or PipeWire; macOS cannot listen to an output (a virtual cable,
BlackHole, is then needed).

The sound is read at 16 kHz mono, by blocks of 20 ms, and `Cutter` makes sentences of it: a sentence starts when the
level rises clearly above the noise of the room (followed as it goes), and ends after a silence; a sentence too long
is cut at its quietest moment. A listening of an output gives silence while nothing plays (no block is missing).
"""
import logging
import os
import threading
import time
import warnings
from collections import deque

log = logging.getLogger("subtitles.web")

RATE = 16000                    # what every transcription server reads
BLOCK = 320                     # 20 ms
# The sound Windows keeps for us between two reads. SoundCard takes its `blocksize` for it: given the block read
# (20 ms), any delay of the program longer than that lost sound (measured on 26/11/2026: 0.9 s lost out of 6 with a
# pause of 200 ms every second, none with 2 s). It does not delay anything: a block still comes every 20 ms.
BUFFER = RATE * 2
LATE_S = 0.1                    # a block that took this long to come: the program was late (the PC busy)
STOP_S = 0.2                    # the sound exactly at zero this long in the middle of a sentence: the source stopped
SILENT_S = 10.0                 # nothing at all this long: the page asks whether the sound goes elsewhere (Capture.silent)


_com_held = threading.Event()


def _com():
    """Windows: SoundCard works through COM, initialised only in the thread that imported it; a thread of a request
    of the service ends with its request. One thread of the service holds the multithreaded COM for good: every other
    thread then uses it without initialising anything (the "implicit MTA" of Windows)."""
    if os.name != "nt" or _com_held.is_set():
        return

    def hold():
        import ctypes
        ctypes.windll.ole32.CoInitializeEx(None, 0)       # COINIT_MULTITHREADED
        _com_held.set()
        threading.Event().wait()
    # SoundCard warns of each "data discontinuity" (always one at the start of a recording); the sound lost is
    # counted here by the clock instead (Capture.stats). Said once for the process: warnings.catch_warnings is not
    # made for several threads.
    warnings.filterwarnings("ignore", message="data discontinuity in recording")
    threading.Thread(target=hold, daemon=True, name="live-com").start()
    _com_held.wait(5)


def _first_in_line():
    """The thread that reads the sound goes before the others of the PC (a transcription, a model that starts)."""
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetThreadPriority(ctypes.windll.kernel32.GetCurrentThread(), 2)   # THREAD_PRIORITY_HIGHEST


def available() -> bool:
    """SoundCard (and numpy) installed: the optional dependency `live`."""
    try:
        import soundcard  # noqa: F401
        return True
    except Exception:                      # noqa: BLE001 (ImportError, or a sound system that does not answer)
        return False


def devices() -> dict:
    """{microphones: [{id, name, default}], outputs: [...]}: the inputs of the computer (without the listenings of the
    outputs, listed apart), and the outputs it can listen to."""
    _com()
    import soundcard as sc
    try:
        mic, out = sc.default_microphone().id, sc.default_speaker().id
    except Exception:                      # noqa: BLE001 (no default device)
        mic = out = ""
    return {"microphones": [{"id": m.id, "name": m.name, "default": m.id == mic} for m in sc.all_microphones()],
            "outputs": [{"id": s.id, "name": s.name, "default": s.id == out} for s in sc.all_speakers()]}


class Cutter:
    """Blocks of sound in, finished sentences out (numpy arrays of float32 at `rate`). Pure: no device, tested alone.

    The noise of the room is measured on the first `learn_s` (nobody is taken to speak yet: a room already noisy is not
    taken for a voice), then followed while nobody speaks (it falls at once, rises slowly); a block is speech when its
    level is `ratio` times that noise and above `min_level`. A sentence keeps `pre_s` before its first block of speech
    (the start of a word is quiet), ends after `end_silence_s` of silence, and counts only with `min_speech_s` of speech
    (a cough, a click: dropped). Past `max_s` it is cut at its quietest block of the last `look_back_s`, and the rest
    starts the next one.

    `min_level` is low: a headset's microphone hears a voice that speaks normally quietly (0.017 at its peaks, measured
    on 27/11/2026), and the others' sound no longer reaches it once taken out (Canceller)."""

    MAX_S = 12.0                           # the longest sentence

    def __init__(self, rate: int = RATE, block: int = BLOCK, end_silence_s: float = 0.6, min_speech_s: float = 0.4,
                 max_s: float = MAX_S, look_back_s: float = 2.0, pre_s: float = 0.25, ratio: float = 3.0,
                 min_level: float = 0.002, learn_s: float = 0.5):
        import numpy as np
        self.np = np
        self.threshold = min_level
        self.rate, self.block = rate, block
        self.block_s = block / rate
        self.end_blocks = round(end_silence_s / self.block_s)
        self.min_speech_blocks = round(min_speech_s / self.block_s)
        self.max_blocks = round(max_s / self.block_s)
        self.look_back_blocks = round(look_back_s / self.block_s)
        self.ratio, self.min_level = ratio, min_level
        self.noise = min_level / ratio
        self.before = deque(maxlen=max(1, round(pre_s / self.block_s)))
        self.level = 0.0                   # the level of the last block (a meter for the page)
        self.learning: list[float] | None = []          # the levels of the first blocks, until the noise is known
        self.learn_blocks = max(1, round(learn_s / self.block_s))
        self.fed = 0                      # samples received so far
        self.start_at = 0                  # the sample where the sentence going on starts
        # Each sentence ended, kept or dropped (too little speech): (first sample, sample after the last, kept), for a
        # trial listening (TrialRecord); whoever reads them empties the list.
        self.cuts: list[tuple[int, int, bool]] = []
        self._reset()

    def _reset(self):
        self.blocks: list = []
        self.levels: list[float] = []
        self.speech = 0                    # blocks of speech in the sentence going on
        self.silence = 0                   # blocks of silence since its last one

    @property
    def speaking(self) -> bool:
        return bool(self.blocks)

    def feed(self, block) -> list:
        np = self.np
        block = np.asarray(block, dtype=np.float32).reshape(-1)
        level = float(np.sqrt(np.mean(block * block))) if block.size else 0.0
        self.level = level
        self.fed += block.size
        if self.learning is not None:
            self.learning.append(level)
            self.before.append(block)
            if len(self.learning) >= self.learn_blocks:
                self.noise = float(np.percentile(self.learning, 20))     # the pauses between words, if someone already speaks
                self.learning = None
            return []
        self.threshold = max(self.min_level, self.noise * self.ratio)
        voiced = level > self.threshold
        if not self.blocks and not voiced:         # the noise of the room, followed between the sentences
            self.noise = level if level < self.noise else self.noise * 0.995 + level * 0.005
        out = []
        if not self.blocks:
            if voiced:
                self.blocks = list(self.before) + [block]
                self.levels = [0.0] * len(self.before) + [level]
                self.speech, self.silence = 1, 0
                self.start_at = self.fed - sum(b.size for b in self.blocks)
            self.before.append(block)
            return out
        self.blocks.append(block)
        self.levels.append(level)
        if voiced:
            self.speech += 1
            self.silence = 0
        else:
            self.silence += 1
        if self.silence >= self.end_blocks:
            out += self._finish(len(self.blocks) - self.silence + min(self.silence, round(0.15 / self.block_s)))
        elif len(self.blocks) >= self.max_blocks:
            start = max(1, len(self.blocks) - self.look_back_blocks)
            quiet = start + int(np.argmin(self.levels[start:]))
            rest, rest_levels = self.blocks[quiet + 1:], self.levels[quiet + 1:]
            out += self._finish(quiet + 1)
            if rest:                                 # the rest is the start of the next sentence
                self.blocks, self.levels = rest, rest_levels
                self.start_at = self.fed - sum(b.size for b in rest)
                self.speech = sum(1 for lv in rest_levels if lv > self.threshold)
                self.silence = 0
        return out

    def _finish(self, keep: int) -> list:
        blocks, speech = self.blocks[:keep], self.speech
        self._reset()
        self.before.clear()
        kept = speech >= self.min_speech_blocks and bool(blocks)
        self.cuts.append((self.start_at, self.start_at + sum(b.size for b in blocks), kept))
        if not kept:
            return []
        return [self.np.concatenate(blocks)]

    def flush(self) -> list:
        """The sentence going on, at the end of a listening."""
        if not self.blocks:
            return []
        return self._finish(len(self.blocks))


def can_cancel() -> bool:
    """pywebrtc-audio installed (the optional dependency `live`): the others' sound can be taken out of your
    microphone (Canceller)."""
    try:
        import pywebrtc_audio  # noqa: F401
        return True
    except Exception:                      # noqa: BLE001 (ImportError, or a library that does not load)
        return False


class Canceller:
    """The others' sound taken out of your microphone, when both are listened to: a headset leaks into its microphone,
    speakers are heard by it, and without this their words come back as yours. It is the echo cancellation of WebRTC
    (AEC3, the one of the browsers, through pywebrtc-audio): it knows what the others said (the listening of the output
    gives it each block, `others`), learns how it comes back into the microphone, and takes it out of each block of
    the microphone (`clean`); your voice stays, even over theirs.

    Measured on 27/11/2026 on a headset whose leak reached 2 to 14 % of the others' level, as loud as half a quiet
    voice: the leak fell by about 37 dB (no sentence of it left), your voice alone stayed whole. A threshold on the
    level could not tell them apart: too low, the leak was taken for you; too high, you went unheard over them.

    Both sources come from two devices, each in its own thread: their blocks are put side by side by the time they
    were heard (the time each block came, less the sound before it: the earliest gives where each source starts). The
    canceller must be given their sound before it comes back into the microphone, never after (it could not find it):
    theirs is taken `lead_s` ahead of yours, and each block of yours is cleaned `late_blocks` later (60 ms), when theirs
    of the same moment has surely come, whichever thread is first. The cutter hears your microphone that much later."""

    def __init__(self, keep_s: float = 2.0, lead_s: float = 0.02, late_blocks: int = 3, processor=None):
        import numpy as np
        self.np = np
        if processor is None:                # (a test gives its own: anything with process(near, far))
            from pywebrtc_audio import AudioProcessor
            processor = AudioProcessor(sample_rate=RATE, echo_cancellation=True)
        self.processor = processor
        self.lock = threading.Lock()
        self.theirs = np.zeros(round(keep_s * RATE), dtype=np.float32)     # the last ones received, in a ring
        self.received = 0                    # their samples received so far
        self.heard = 0                       # the microphone's samples received so far
        self.their_start: float | None = None          # when their first sample was heard (time.time)
        self.my_start: float | None = None
        self.lead = round(lead_s * RATE)
        self.waiting: deque = deque()        # your blocks not cleaned yet: (block, its first sample)
        self.late_blocks = late_blocks
        self.late_s = late_blocks * BLOCK / RATE

    @staticmethod
    def start_of(start: float | None, now: float, received: int) -> float:
        """When a source's first sample was heard: a block came at `now` with `received` samples before its end; the
        earliest such time (the one that came with the least delay) is the right one."""
        at = now - received / RATE
        return at if start is None else min(start, at)

    def others(self, block, now: float):
        """A block of the others (the listening of the output), as it comes."""
        np = self.np
        block = np.asarray(block, dtype=np.float32).reshape(-1)
        with self.lock:
            places = (self.received + np.arange(block.size)) % self.theirs.size
            self.theirs[places] = block
            self.received += block.size
            self.their_start = self.start_of(self.their_start, now, self.received)

    def _theirs_from(self, first: int, n: int):
        """Their samples `first` to `first + n` (counted from their start), silence for those not received yet or gone."""
        np = self.np
        out = np.zeros(n, dtype=np.float32)
        lo, hi = max(first, self.received - self.theirs.size, 0), min(first + n, self.received)
        if hi > lo:
            out[lo - first:hi - first] = self.theirs[np.arange(lo, hi) % self.theirs.size]
        return out

    def clean(self, block, now: float):
        """A block of your microphone in → the one of `late_blocks` before, without the others' sound (float32, the
        same length; silence for the first ones)."""
        np = self.np
        block = np.asarray(block, dtype=np.float32).reshape(-1)
        with self.lock:
            self.my_start = self.start_of(self.my_start, now, self.heard + block.size)
            self.waiting.append((block, self.heard))
            self.heard += block.size
            if len(self.waiting) <= self.late_blocks:
                return np.zeros(block.size, dtype=np.float32)
            mine, first = self.waiting.popleft()
            if self.their_start is None:
                theirs = np.zeros(mine.size, dtype=np.float32)
            else:
                heard_at = self.my_start + first / RATE             # when the first sample of that block was heard
                theirs = self._theirs_from(round((heard_at - self.their_start) * RATE) + self.lead, mine.size)
        return self.processor.process(mine, theirs)      # outside the lock: only the microphone's thread calls it


def resample(data, rate: int, to: int = RATE):
    """A sound (float32, mono) brought to another rate by SoX's resampler (soxr, in `.[live]`): a voice we play as the
    listening receives it. Linearly (np.interp), its high notes folded down where the mixer of Windows filters them:
    20 dB of the voice were left that no filter could take out, and read alone (28/11/2026)."""
    import numpy as np
    data = np.asarray(data, dtype=np.float32).reshape(-1)
    if rate == to or not data.size:
        return data
    import soxr
    return soxr.resample(data, rate, to, quality="HQ").astype(np.float32)


class VoiceRemover:
    """The others' translated voice, played into the headset listened to as theirs, taken out of that listening: what we
    play is in what the headset plays, and would come back as their words (the transcription found the words of the
    voice in it). The way from our player to that listening is digital (the mixer of Windows: our samples, resampled,
    at a fixed delay and level), so each voice is found in what comes (`played` tells it, its start sought from there
    on by correlation), its level fitted (least squares on what was heard of it so far) and subtracted. Their sound is
    left as it came.

    Measured on 28/11/2026 for real, on the virtual cable (another program playing a video, our voice played over it
    by the service, the video lowered to half meanwhile): our voice alone fell by 31 to 53 dB (8 voices found out of 8,
    twice), none came back as their words, and over their sound their words were transcribed whole (« Keep three copies of your data, on two different media… »). The echo
    cancellation of WebRTC (as Canceller) did it first: it took the voice out as well, but where both spoke it took
    their words with it (« data » gone), and the holes it left cut their sentences into bits transcribed as « Yeah. »,
    « Oh »; a voice it was given a little late (the next one, played at once after) it did not take out at all.

    The digital way makes it work wherever what is played comes back as it was (an output listened to on Windows,
    the monitor of PulseAudio or PipeWire, BlackHole on macOS): tried on Windows only.

    Each block comes out `late_s` later than it came (the cutter hears it that much later): a voice is found once its
    first `head_s` came and `beyond_s` more, and its start must still be ahead of what is given on by then."""

    def __init__(self, late_s: float = 0.3, head_s: float = 0.2, beyond_s: float = 0.05, search_s: float = 1.0,
                 give_up_s: float = 1.5, taps: int = 16, forget_s: float | None = 1.0, keep: int = 64):
        import numpy as np
        self.np = np
        self.lock = threading.Lock()
        self.voices: deque = deque(maxlen=keep)     # see played
        self.late_s = late_s
        self.late = round(late_s * RATE)
        self.head = round(head_s * RATE)
        self.beyond = round(beyond_s * RATE)        # compared past the best place before it is taken (_find)
        self.search = round(search_s * RATE)        # the stretch the start of a voice is sought in, the latest
        self.give_up = round(give_up_s * RATE)      # not found that long after it should have come: not in this sound
        self.taps = taps                            # the filter a voice is fitted by: that many samples around it
        self.forget = round(forget_s * RATE) if forget_s else 0
        self.heard = 0                              # samples received so far
        self.last: float | None = None              # when the last block came (time.time())
        self.raw = np.zeros(0, dtype=np.float32)    # what came, from sample `first` on: kept until given on
        self.first = 0
        self.said = self.found = 0                  # voices played, and found in what came (stats)

    def stats(self) -> dict:
        """{voices: played, voices_found: found in what came, so taken out of it}: a voice not found was played into
        another output, or its sound never came."""
        return {"voices": self.said, "voices_found": self.found}

    def played(self, data, rate: int, at: float | None = None):
        """A voice that starts playing now (or `at`), into the output listened to: it cannot be in what came before."""
        np = self.np
        samples = resample(data, rate)
        peak = float(np.abs(samples).max()) if samples.size else 0.0
        loud = np.flatnonzero(np.abs(samples) >= 0.1 * peak) if peak > 0 else np.zeros(0, dtype=int)
        at = time.time() if at is None else at
        late = max(0.0, at - self.last) if self.last is not None else 0.0
        v = {"samples": samples, "onset": int(loud[0]) if loud.size else 0,   # its quiet start, if any, not sought
             "from": self.heard,                                            # sought from what came after it began
             "until": self.heard + round(late * RATE) + self.give_up + (int(loud[0]) if loud.size else 0),
             "at": None, "lost": peak == 0, "fitted": 0, "rr": np.zeros((self.taps, self.taps)),
             "ry": np.zeros(self.taps), "h": None, "rows": None}
        with self.lock:
            self.voices.append(v)
            self.said += 1

    def _find(self, v: dict):
        """Where the voice starts in what came, once its first `head_s` came: the place where what came looks most
        like it (normalised correlation, through the FFT); sure from 0.4, given up past `until` (played elsewhere)."""
        np = self.np
        s, onset = v["samples"], v["onset"]
        head = s[onset:onset + self.head]
        lo = max(v["from"] + onset, self.heard - self.search, self.first)
        if head.size < BLOCK or self.heard - lo < head.size:
            if head.size < BLOCK or self.heard > v["until"]:
                v["lost"] = True
            return
        region = self.raw[lo - self.first:self.heard - self.first].astype(np.float64)
        h = head.astype(np.float64)
        size = 1 << int(np.ceil(np.log2(region.size + h.size)))
        c = np.fft.irfft(np.fft.rfft(region, size) * np.conj(np.fft.rfft(h, size)), size)[:region.size - h.size + 1]
        sums = np.concatenate([[0.0], np.cumsum(region * region)])
        energy = sums[h.size:] - sums[:-h.size]
        score = c / (np.sqrt(np.maximum(energy, 1e-12) * float(h @ h)))
        k = int(np.argmax(score))
        # A voice looks like itself one period of its pitch later (5 ms): the best place is taken once what came
        # `beyond` it was compared too (the place 88 samples too early was taken, 28/11/2026: its level fitted wrong).
        if score[k] >= 0.4 and score.size - 1 - k >= self.beyond:
            v["at"] = lo + k - onset
            v["fitted"] = v["at"] - self.taps // 2
            self.found += 1
        elif self.heard > v["until"]:
            v["lost"] = True

    def _rows(self, v: dict, b0: int, b1: int):
        """For each sample b0 to b1 of what came, the samples of the voice around it (`taps`): row i is the voice from
        i - taps/2 to i + taps/2 (zeros past its ends)."""
        np = self.np
        if v["rows"] is None:
            pad = np.concatenate([np.zeros(self.taps), v["samples"].astype(np.float64), np.zeros(self.taps)])
            v["rows"] = np.lib.stride_tricks.sliding_window_view(pad, self.taps)
        shift = self.taps // 2 - v["at"]
        return v["rows"][b0 + shift:b1 + shift]

    def _span(self, v: dict) -> tuple[int, int]:
        """The samples of what came the voice is in (its filter spreads it a little)."""
        return v["at"] - self.taps // 2, v["at"] + v["samples"].size + self.taps // 2

    def _fit(self, v: dict):
        """How it came back: the filter that makes what came of it from the voice, by least squares on all that came
        of it so far (their sound does not look like it)."""
        np = self.np
        start, end = self._span(v)
        b0, b1 = max(v["fitted"], self.first, start), min(self.heard, end)
        if b1 <= b0:
            return
        x = self._rows(v, b0, b1)
        y = self.raw[b0 - self.first:b1 - self.first].astype(np.float64)
        if self.forget:                               # what came long ago counts less: the clocks drift apart
            keep = float(np.exp(-(b1 - b0) / self.forget))
            v["rr"] *= keep
            v["ry"] *= keep
        v["rr"] += x.T @ x
        v["ry"] += x.T @ y
        v["fitted"] = b1
        ridge = 1e-6 * float(np.trace(v["rr"])) / self.taps + 1e-12
        v["h"] = np.linalg.solve(v["rr"] + ridge * np.eye(self.taps), v["ry"])

    def clean(self, block, now: float):
        """A block of the listening, received at `now` → the one received `late_s` before, without our voice (float32,
        the same length; silence at first)."""
        np = self.np
        block = np.asarray(block, dtype=np.float32).reshape(-1)
        n = block.size
        self.raw = np.concatenate([self.raw, block])
        self.heard += n
        self.last = now
        with self.lock:
            voices = list(self.voices)
        for v in voices:
            if v["at"] is None and not v["lost"]:
                self._find(v)
            if v["at"] is not None:
                self._fit(v)
        lo, hi = self.heard - n - self.late, self.heard - self.late
        out = np.zeros(n, dtype=np.float32)
        a = max(lo, self.first, 0)
        if hi > a:
            part = self.raw[a - self.first:hi - self.first].copy()
            for v in voices:
                if v["at"] is None or v["h"] is None:
                    continue
                start, end = self._span(v)
                b0, b1 = max(a, start), min(hi, end)
                if b1 > b0:
                    part[b0 - a:b1 - a] -= (self._rows(v, b0, b1) @ v["h"]).astype(np.float32)
            out[a - lo:] = part
        self._forget(voices, hi)
        return out

    def _forget(self, voices: list, given: int):
        """What was given on, and the voices all given on (or not found), let go; what a voice not found yet may start
        in is kept."""
        keep = [v for v in voices if not v["lost"] and (v["at"] is None or self._span(v)[1] > given)]
        sought = [max(v["from"], self.heard - self.search) for v in keep if v["at"] is None]
        start = max(min([given, *sought]), self.heard - self.search - self.late, 0)
        if start > self.first:
            self.raw = self.raw[start - self.first:]
            self.first = start
        if len(keep) != len(voices):
            with self.lock:
                gone = {id(v) for v in voices} - {id(v) for v in keep}
                self.voices = deque((v for v in self.voices if id(v) not in gone), maxlen=self.voices.maxlen)


class TrialRecord:
    """A trial listening, to check the cutting against the real sound (the service started with the environment
    variable DL_SUB_DUB_LIVE_RECORD=<folder>; never otherwise, and the page says it): in `<folder>/<listening id>/`,
    each source's sound as the service received it (`mic.wav`, `output.wav`, 16 kHz mono, block after block), its
    blocks (`mic.csv`: the sample where each starts, when it came, its level, the noise of the room, the threshold, the
    others' leak, a sentence going on) and what became of each sentence (`events.jsonl`: cut, transcribed, dropped,
    translated, with the samples it covers). Both tracks start on the same clock: the time each block came is kept."""

    def __init__(self, folder):
        import json
        from pathlib import Path
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.json = json
        self.lock = threading.Lock()
        self.events = open(self.folder / "events.jsonl", "a", encoding="utf-8")

    def event(self, kind: str, **fields):
        line = self.json.dumps({"t": round(time.time(), 3), "event": kind, **fields}, ensure_ascii=False)
        with self.lock:
            if not self.events.closed:
                self.events.write(line + "\n")
                self.events.flush()

    def track(self, kind: str) -> "Track":
        return Track(self, kind)

    def close(self):
        with self.lock:
            self.events.close()


class Track:
    """The sound and the blocks of one source of a TrialRecord: `<kind>.wav` as received, `<kind>-clean.wav` as the
    cutter heard it when the others' sound was taken out of it (Canceller), `<kind>.csv` (the levels: those the cutter
    heard)."""

    def __init__(self, record: TrialRecord, kind: str):
        self.record, self.kind = record, kind
        self.wav = self._wav(kind)
        self.clean_wav = None                # opened with the first cleaned block
        self.csv = open(record.folder / f"{kind}.csv", "w", encoding="utf-8")
        self.csv.write("sample,t,level,noise,threshold,speaking\n")
        self.sample = 0

    def _wav(self, name: str):
        import wave
        w = wave.open(str(self.record.folder / f"{name}.wav"), "wb")
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        return w

    @staticmethod
    def _pcm(block) -> bytes:
        import numpy as np
        return (np.clip(block, -1, 1) * 32767).astype("<i2").tobytes()

    def block(self, block, now: float, cutter: "Cutter", heard=None):
        self.wav.writeframes(self._pcm(block))
        if heard is not None and heard is not block:
            self.clean_wav = self.clean_wav or self._wav(f"{self.kind}-clean")
            self.clean_wav.writeframes(self._pcm(heard))
        self.csv.write(f"{self.sample},{now:.3f},{cutter.level:.5f},{cutter.noise:.5f},{cutter.threshold:.5f},"
                       f"{int(cutter.speaking)}\n")
        self.sample += len(block)

    def cut(self, start: int, end: int, kept: bool, t_end: float):
        self.record.event("cut", source=self.kind, start=start, end=end, kept=kept, t_end=round(t_end, 3),
                          seconds=round((end - start) / RATE, 2))

    def close(self):
        self.wav.close()
        if self.clean_wav:
            self.clean_wav.close()
        self.csv.close()


def level_of(block) -> float:
    import numpy as np
    block = np.asarray(block, dtype=np.float32).reshape(-1)
    return float(np.sqrt(np.mean(block * block))) if block.size else 0.0


class Capture(threading.Thread):
    """One source recorded until `stop()`: each sentence given to `on_sentence(samples, t_end)`; the level of the
    sound and whether a sentence is going on are kept for the page (`level`, `speaking`). With a `canceller` (both
    sources listened to), the output gives it each of its blocks, the microphone has the others' sound taken out of
    each of its own before cutting them (Canceller)."""

    def __init__(self, kind: str, device: str, on_sentence, on_error, on_change=lambda: None,
                 canceller: Canceller | None = None, record: TrialRecord | None = None, remover: VoiceRemover | None = None,
                 without_us: bool = False):
        super().__init__(daemon=True, name=f"live-{kind}")
        self.kind, self.device = kind, device            # kind: "mic" or "output" (the listening of an output)
        self.on_sentence, self.on_error, self.on_change = on_sentence, on_error, on_change
        self.canceller = canceller
        self.remover = remover               # the listening of an output: the voice we play into it taken out (may come later)
        self.without_us = without_us         # the sound of the computer but ours (process_loopback, Windows)
        # Your microphone: whether a sentence between two times (time.time()) is given on cleaned rather than as it
        # came (our voice for you played meanwhile: web/live.py).
        self.clean_when = lambda start, end: False
        self.track = record.track(kind) if record else None
        # Your microphone as it came, its last seconds (a sentence lasts MAX_S at most): with a canceller, a sentence
        # is cut in what it left (their sound no longer starts one) but given on as it came (see _said).
        self.as_came: deque = deque(maxlen=round((Cutter.MAX_S + 4) * RATE / BLOCK))
        self.came = 0                       # samples of it received so far
        self.stopping = threading.Event()
        self.level = 0.0
        self.speaking = False
        self.spoke: deque = deque(maxlen=100)        # (start, end) of its last sentences, time.time() (sounded)
        self._since: float | None = None            # the start of the one going on
        self.cutter = Cutter()
        # What went wrong with the sound, for the log at the end (stats): the time listened and the sound received, the
        # blocks that came late, the times the sound was exactly at zero in the middle of a sentence.
        self.listened_s = self.received_s = 0.0
        self.late = 0
        self.latest_s = 0.0
        self.stops = 0
        self._zeros = 0                     # blocks exactly at zero in a row
        self._peak = self._last = 0.0       # the loudest block of the sentence going on, and the last one with sound
        self._sudden = False

    def stats(self) -> dict:
        """{listened_s, lost_s (sound that never came: the program was late and the buffer overflowed), late (blocks
        that took more than LATE_S to come), latest_s (the longest), stops (the sound fallen exactly to zero for more
        than STOP_S while the voice was still loud: in the middle of a word, not at the end of a sentence, which fades:
        a player that stutters, a source that pauses)}, and with a VoiceRemover its own (the voices played into it)."""
        mine = {"listened_s": round(self.listened_s, 1), "lost_s": round(max(0.0, self.listened_s - self.received_s), 2),
                "late": self.late, "latest_s": round(self.latest_s, 2), "stops": self.stops}
        remover = self.remover
        return {**mine, **remover.stats()} if remover is not None and hasattr(remover, "stats") else mine

    @property
    def late_s(self) -> float:
        """How much later than it came the cutter hears the sound (a VoiceRemover gives it on that much later)."""
        remover = self.remover
        return float(getattr(remover, "late_s", 0.0)) if self.kind == "output" and remover is not None else 0.0

    def _watch(self, block, took: float):
        self.received_s += len(block) / RATE
        if took > LATE_S:
            self.late += 1
            self.latest_s = max(self.latest_s, took)
        level = level_of(block)
        was_silent = self.silent
        if level == 0.0:
            if self._zeros == 0:            # the voice still loud just before: a stop in the middle of a word
                self._sudden = self.cutter.speaking and self._peak > 0 and self._last >= 0.3 * self._peak
            self._zeros += 1
            if self._sudden and self._zeros * BLOCK / RATE >= STOP_S:
                self.stops += 1
                self._sudden = False
        else:
            self._zeros = 0
            self._peak = max(self._peak, level) if self.cutter.speaking else level
            self._last = level
        if self.silent != was_silent:       # the page says it (or no longer)
            self.on_change()

    def _turn(self, now: float):
        """After a block received at `now`: whether a sentence goes on, for the page and for `sounded` (when it was
        heard: the cutter may hear it later, `late_s`)."""
        speaking = self.cutter.speaking
        if speaking == self.speaking:
            return
        self.speaking = speaking
        now -= self.late_s
        if speaking:                        # it started with the sound kept before its first loud block
            self._since = now - (self.cutter.fed - self.cutter.start_at) / RATE
        elif self._since is not None:
            self.spoke.append((self._since, now))
            self._since = None
        self.on_change()

    def sounded(self, start: float, end: float) -> bool:
        """Whether a sentence went on in this source between `start` and `end` (time.time()): the others' sound can
        only be heard again by your microphone while it plays."""
        since = self._since
        return (since is not None and since <= end) or any(a <= end and b >= start for a, b in list(self.spoke))

    @property
    def silent(self) -> bool:
        """Nothing at all comes, not even the faint noise of a room or of a player: exactly zero for SILENT_S. The
        listening of an output that plays nothing (the sound goes to another one: a headset, while the speakers are
        listened to; seen on 27/11/2026), or a microphone switched off."""
        return self._zeros * BLOCK / RATE >= SILENT_S

    def hear(self, block, now: float):
        """A block as received at `now` → what the cutter hears of it: your microphone without the others' sound,
        theirs given to the canceller as it came (what we play into the headset may leak into your microphone too),
        and without the voice we play into it (VoiceRemover)."""
        if self.kind == "output":
            if self.canceller is not None and not self.without_us:
                self.canceller.others(block, now)
            remover = self.remover
            return remover.clean(block, now) if remover is not None else block
        if self.canceller is None:
            return block
        self.as_came.append(block)
        self.came += len(block)
        return self.canceller.clean(block, now)

    def _as_it_came(self, start: int, end: int):
        """Samples `start` to `end` of what the cutter heard (the microphone cleaned, `late_blocks` later), as they came."""
        import numpy as np
        came = np.concatenate(self.as_came) if self.as_came else np.zeros(0, dtype=np.float32)
        first = self.came - len(came)                    # the first sample still kept
        late = self.canceller.late_blocks * BLOCK
        return came[max(0, start - late - first):max(0, end - late - first)]

    def stop(self):
        self.stopping.set()

    def _source(self):
        _com()
        import soundcard as sc
        if self.kind == "output" and self.without_us:
            from . import process_loopback
            return process_loopback.Source()
        if self.kind == "output":
            return sc.get_microphone(self.device or sc.default_speaker().id, include_loopback=True)
        return sc.get_microphone(self.device) if self.device else sc.default_microphone()

    def _all_of_it(self):
        """Listened to without us: what the headset plays, all of it (its loopback, our voice in it), for the canceller
        of your microphone, which hears it all leak into it. Our voice was missing from what it was given: it stayed in
        your sentences, which were cut with it and dropped as our voice (28/11/2026)."""
        try:
            _com()
            import soundcard as sc
            mic = sc.get_microphone(self.device or sc.default_speaker().id, include_loopback=True)
            _first_in_line()
            with mic.recorder(samplerate=RATE, channels=1, blocksize=BUFFER) as rec:
                while not self.stopping.is_set():
                    data = rec.record(numframes=BLOCK)
                    self.canceller.others(data[:, 0] if data.ndim == 2 else data, time.time())
        except Exception as e:                           # noqa: BLE001 (your microphone then cleaned of theirs only)
            log.warning("live: the loopback of the output for the canceller stopped: %s", e)

    def run(self):
        if self.kind == "output" and self.without_us and self.canceller is not None:
            threading.Thread(target=self._all_of_it, daemon=True, name="live-output-all").start()
        try:
            source = self._source()
            _first_in_line()
            with source.recorder(samplerate=RATE, channels=1, blocksize=BUFFER) as rec:
                started = asked = time.time()
                while not self.stopping.is_set():
                    data = rec.record(numframes=BLOCK)
                    block = data[:, 0] if data.ndim == 2 else data
                    now = time.time()
                    self._watch(block, now - asked)
                    asked = now
                    heard = self.hear(block, now)
                    self._said(self.cutter.feed(heard))
                    if self.track:
                        self.track.block(block, now, self.cutter, heard)
                    self._turn(now)
                    self.level = self.cutter.level
                self.listened_s = time.time() - started
            self._said(self.cutter.flush())
        except Exception as e:                           # noqa: BLE001 (a device unplugged, refused, unknown)
            log.warning("live: the capture %s stopped: %s", self.kind, e)
            self.on_error(str(e))
        finally:
            if self.track:
                self.track.close()

    def _said(self, sentences: list):
        """The sentences ended by the last block, given on; the cuts written down in a trial listening.

        Your microphone cleaned by a canceller is cut, but its sentences are given on as they came: where you speak
        over the others, the canceller takes out of your voice what sounds like theirs, and the transcription found
        nothing in what was left where the sound as it came gave the whole sentence (27/11/2026). Their sound, much
        quieter than your voice there, does not trouble it."""
        t_end = time.time() - self.late_s                # when it was heard
        cuts, self.cutter.cuts = self.cutter.cuts, []
        if self.track:
            for start, end, kept in cuts:
                self.track.cut(start, end, kept, t_end)
        kept = [(start, end) for start, end, ok in cuts if ok]
        if self.canceller is not None and self.kind == "mic" and len(kept) == len(sentences):
            # Our voice for you, in your language, leaking into your microphone while you spoke: cleaned, your words
            # came out better (« Ah non, des fois il y a des petits couacs » where, as it came, « Ah, non déployé des
            # petits croques », 28/11/2026).
            sentences = [s if self.clean_when(t_end - (end - start) / RATE, t_end) else self._as_it_came(start, end)
                         for s, (start, end) in zip(sentences, kept)]
        for sentence in sentences:
            if len(sentence):
                self.on_sentence(sentence, t_end)


SPEECH_LEVEL = 0.1                # a voice at a normal level (about -20 dBFS at its loud moments)
# The sound queued ahead of what plays, when a voice is played. SoundCard queues only the period of the device by
# default (10 ms): the program late by more left a hole in the voice the others heard (12 ms in the middle of a word,
# 27/11/2026; with three busy threads, 55 holes of up to 200 ms in 20 s of sound). Nothing starts later for it: the
# sound written first plays at once.
PLAY_AHEAD_S = 0.5


def to_speech_level(data, rate: int, level: float = SPEECH_LEVEL, peak: float = 0.95):
    """A voice brought to a normal level, never clipped: a voice cloned from a quiet microphone is as quiet as it
    (0.02 at its loudest, 27/11/2026: the others would hardly hear it). Its loud moments (the 90th percentile of its
    20 ms levels) at `level`, its highest sample under `peak`."""
    import numpy as np
    block = max(1, rate // 50)
    n = len(data) // block * block
    if n == 0 or not np.abs(data).max():
        return data
    loud = float(np.percentile(np.sqrt((data[:n].reshape(-1, block) ** 2).mean(axis=1)), 90))
    gain = min(level / loud if loud else 1.0, peak / float(np.abs(data).max()))
    return (data * gain).astype(np.float32)


def play(device: str, path, started=None):
    """A WAV played on an output of the computer (its id), at a normal level, to its end: your translated voice into the
    virtual cable, theirs into your headset. `started(samples, rate)` is told what plays (mono) as it starts."""
    import wave
    import numpy as np
    _com()
    import soundcard as sc
    with wave.open(str(path)) as w:
        rate, channels, width = w.getframerate(), w.getnchannels(), w.getsampwidth()
        pcm = w.readframes(w.getnframes())
    kind = {2: "<i2", 4: "<i4"}.get(width)
    if kind is None:
        raise ValueError(f"a WAV of {width * 8} bits")
    data = to_speech_level(np.frombuffer(pcm, dtype=kind).astype(np.float32) / float(2 ** (8 * width - 1)), rate)
    ahead = round(rate * PLAY_AHEAD_S)
    with sc.get_speaker(device).player(samplerate=rate, channels=channels, blocksize=ahead) as player:
        if started:
            started(data.reshape(-1, channels).mean(axis=1), rate)
        player.play(data.reshape(-1, channels))
        player.play(np.zeros((ahead, channels), dtype=np.float32))     # what was queued played before it stops


def to_wav(samples, path):
    """A sentence (float32 at RATE) written as a 16-bit WAV, what the transcription servers read."""
    import wave
    np = __import__("numpy")
    pcm = (np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes()
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm)
