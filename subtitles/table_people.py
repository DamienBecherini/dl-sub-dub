"""Who is who around a table (the Around the table tab), without anyone introducing themselves.

`Voiceprint` makes 256 numbers of a stretch of voice (a WeSpeaker ResNet34 model in ONNX, on the processor: about 20 ms):
two stretches of the same person look alike. `People` groups them as they come: at each sentence, every print heard so
far is grouped again (the closest two first, as long as they look alike enough), so that a newcomer becomes a person
by speaking, and an early mistake is put right by what is heard later. The user names a person by one of their
sentences, gives the same name to two of them (they are one), or says whose one sentence is. That sentence is then
theirs for good, and two sentences given to two people are never grouped together; the rest of the group may still
change (named early, a group that held two people kept them under one name: 21 % of the sentences in the worst trial).

`KnownVoices` keeps the prints of the people named, so that they are recognised the next days: never the sound, only
when asked, KEEP_DAYS at most from the day a voice was first kept (hearing it again does not renew it), and all of
them removed on demand.

The thresholds were set on eight voices and checked on nine others never used to set them (16/12/2026, read speech in
a simulated room): 79 to 85 % of the sentences right at once, 85 to 90 % once heard longer.
"""
import base64
import json
import logging
import os
import threading
import time
from pathlib import Path

log = logging.getLogger("subtitles.web")

RATE = 16000
KEEP_DAYS = 7
DAY_S = 86400


# --- the print of a voice ---
class Voiceprint:
    """print(samples) → 256 numbers of length 1. The model reads what Kaldi's filter banks give (80 bands, 25 ms
    every 10 ms, their mean taken out)."""

    def __init__(self, model: str | Path, threads: int = 4):
        import numpy as np
        import onnxruntime
        self.np = np
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = threads
        self.session = onnxruntime.InferenceSession(str(model), options, providers=["CPUExecutionProvider"])
        self.input = self.session.get_inputs()[0].name
        self.window = np.hamming(400).astype(np.float32)
        self.bands = self._bands()

    def _bands(self, n: int = 80, size: int = 512):
        np = self.np

        def mel(f):
            return 1127.0 * np.log(1 + f / 700.0)
        edges = np.linspace(mel(20.0), mel(RATE / 2), n + 2)
        f = mel(np.arange(size // 2 + 1) * RATE / size)
        up = (f - edges[:-2, None]) / (edges[1:-1] - edges[:-2])[:, None]
        down = (edges[2:, None] - f) / (edges[2:] - edges[1:-1])[:, None]
        return np.maximum(np.minimum(up, down), 0).astype(np.float32).T

    def _features(self, samples):
        np = self.np
        x = np.ascontiguousarray(samples, np.float32) * 32768
        frames = np.lib.stride_tricks.sliding_window_view(x, 400)[::160].copy()
        frames -= frames.mean(1, keepdims=True)
        frames[:, 1:] -= 0.97 * frames[:, :-1]
        frames[:, 0] *= 0.03
        power = np.abs(np.fft.rfft(frames * self.window, 512)) ** 2
        bands = np.log(np.maximum(power @ self.bands, 1.2e-7))
        return (bands - bands.mean(0)).astype(np.float32)

    def __call__(self, samples):
        np = self.np
        if len(samples) < RATE // 2:                      # too short for the model: said again
            samples = np.tile(samples, int(np.ceil(RATE / 2 / max(1, len(samples)))))
        out = self.session.run(None, {self.input: self._features(samples)[None]})[0][0]
        return out / (np.linalg.norm(out) or 1.0)


# --- who is who ---
class People:
    """The sentences are known by a key (the number of the line); a person by a number, with a name once the user gave
    one, and a place (its colour, and « Voice n » until it has a name)."""

    ALIKE = 0.30                 # two groups this alike on average are one person
    SAME = 0.28                  # a short sentence this alike to a person is theirs ...
    MARGIN = 0.05                # ... and that much more than to the next one
    CLEAN_S = 0.8                # a sentence with that much of one voice alone counts in the groups
    NEW_S = 3.0                  # a group is a person from that much speech
    MOST_S = 4.0                 # a sentence counts for that much at most
    KEPT = 240                   # sentences grouped again each time; the older ones stay with their person, as one
    FOLD = 80
    SHORT_KEPT = 120             # short sentences looked at again each time

    def __init__(self, known: list[dict] = ()):
        import numpy as np
        self.np = np
        self.people: dict[int, dict] = {}                 # person → {name, place, known}
        self.same: dict[int, int] = {}                    # a person found to be another one → that one
        self.recent: list[dict] = []                      # {key, print, weight}: grouped again at each sentence
        self.short: list[dict] = []                       # too short to count: named after the people found
        self.found: dict[int, int | None] = {}            # key → person, as grouped
        self.said: dict[int, int] = {}                    # key → person, as the user said
        self.sums: dict[int, list] = {}                   # person → [sum of prints × weight, weight]: what is settled
        self.centres: dict[int, object] = {}
        self.next = 1
        for k in known:
            person = self._new(k.get("place"))
            self.people[person].update(name=k["name"], known=True, since=k.get("since"))
            self.sums[person] = [np.asarray(k["mean"], np.float64) * k["weight"], float(k["weight"])]
        self._centres({})

    # --- people ---
    def _new(self, place: int | None = None) -> int:
        person, self.next = self.next, self.next + 1
        taken = {self.people[p]["place"] for p in self._shown()}
        if place is None or place in taken:
            place = next(i for i in range(len(taken) + 1) if i not in taken)
        self.people[person] = {"name": "", "place": place, "known": False}
        return person

    def _shown(self) -> set[int]:
        """The people who have a sentence, a name, or a settled voice."""
        have = {self.one(p) for p in (*self.found.values(), *self.said.values(), *self.sums) if p is not None}
        return have | {p for p, d in self.people.items() if d["name"] and self.one(p) == p}

    def one(self, person: int) -> int:
        while person in self.same:
            person = self.same[person]
        return person

    def who(self, key: int) -> int | None:
        person = self.said.get(key, self.found.get(key))
        return None if person is None else self.one(person)

    def name_of(self, person: int | None) -> str:
        return self.people[self.one(person)]["name"] if person is not None else ""

    # --- the sentences ---
    def add(self, key: int, voiceprint, clean_s: float):
        """A sentence heard, its print made on the `clean_s` seconds where its voice speaks alone."""
        item = {"key": key, "print": self.np.asarray(voiceprint, self.np.float64), "weight": min(clean_s, self.MOST_S)}
        if clean_s < self.CLEAN_S:
            self.short = [*self.short, item][-self.SHORT_KEPT:]
            self.found[key] = self._nearest(item["print"])
            return
        self.recent.append(item)
        self._group()
        if len(self.recent) > self.KEPT:
            self._fold()

    def _group(self):
        """Every recent sentence grouped again, with what is settled of each person. Groups: the closest two joined,
        their likeness being the mean of the likenesses of their sentences (the product of their means)."""
        np = self.np
        settled = list(self.sums)
        means = [self.sums[p][0] / self.sums[p][1] for p in settled] + [i["print"] for i in self.recent]
        if not means:
            return
        weight = np.array([self.sums[p][1] for p in settled] + [i["weight"] for i in self.recent])
        n = len(means)
        likeness = np.stack(means) @ np.stack(means).T
        owner = np.array([p if self.people[p]["name"] else 0 for p in settled]
                         + [self.one(self.said[i["key"]]) if i["key"] in self.said else 0 for i in self.recent])
        told = owner > 0                                   # what the user told apart: never one
        apart = told[:, None] & told[None, :] & (owner[:, None] != owner[None, :])
        likeness[apart] = -9
        np.fill_diagonal(likeness, -9)
        group = np.arange(n)
        while True:
            i, j = divmod(int(likeness.argmax()), n)
            if likeness[i, j] < self.ALIKE:
                break
            both = (likeness[i] * weight[i] + likeness[j] * weight[j]) / (weight[i] + weight[j])
            apart[i] |= apart[j]
            both[apart[i] | (likeness[i] == -9) | (likeness[j] == -9)] = -9
            likeness[i], likeness[:, i] = both, both
            likeness[j], likeness[:, j] = -9, -9
            likeness[i, i] = -9
            apart[:, i] = apart[i]
            weight[i] += weight[j]
            group[group == j] = i
        self._people_of(group, settled, weight)

    def _people_of(self, group, settled: list[int], weight):
        """Each group given the person settled in it, or the one most of its sentences were, or a new one."""
        np, taken, found = self.np, set(), {}
        sure = {g for i, g in enumerate(group.tolist()) if i < len(settled) or self.recent[i - len(settled)]["key"] in self.said}
        for g in sorted(set(group.tolist()), key=lambda g: (g not in sure, -weight[g])):
            at = np.flatnonzero(group == g)
            items = [self.recent[i - len(settled)] for i in at if i >= len(settled)]
            told = [self.one(self.said[i["key"]]) for i in items if i["key"] in self.said]
            own = [settled[i] for i in at if i < len(settled)]
            before = [self.one(p) for p in (self.found.get(i["key"]) for i in items) if p is not None]
            person = self._most(told) or self._heaviest(own) or self._most([p for p in before if p not in taken])
            if person is None:
                if weight[g] < self.NEW_S:
                    found.update((i["key"], None) for i in items)
                    continue
                person = self._new()
            for other in own:                              # two people settled apart, found to be one
                if other != person:
                    self._join(other, person)
            taken.add(person)
            found.update((i["key"], person) for i in items)
        self.found.update(found)
        self._centres(found)
        for i in self.short:
            self.found[i["key"]] = self._nearest(i["print"])

    def _heaviest(self, own: list[int]) -> int | None:
        named = [p for p in own if self.people[p]["name"]]
        return max(named or own, key=lambda p: self.sums[p][1], default=None)

    @staticmethod
    def _most(people: list[int]) -> int | None:
        return max(dict.fromkeys(people), key=people.count, default=None)

    def _centres(self, found: dict):
        np = self.np
        sums = {p: s[0].copy() for p, s in self.sums.items()}
        for i in self.recent:
            person = self.said.get(i["key"], found.get(i["key"]))
            if person is not None:
                person = self.one(person)
                sums[person] = sums.get(person, 0) + i["print"] * i["weight"]
        self.centres = {p: s / (np.linalg.norm(s) or 1.0) for p, s in sums.items()}

    def _nearest(self, voiceprint) -> int | None:
        best = sorted(((float(c @ voiceprint), p) for p, c in self.centres.items()), reverse=True)
        if not best or best[0][0] < self.SAME or (len(best) > 1 and best[0][0] - best[1][0] <= self.MARGIN):
            return None
        return best[0][1]

    def _fold(self):
        """The oldest sentences settled with their person: grouping them again at each new one would take longer and
        longer. Those of nobody are let go."""
        old, self.recent = self.recent[:self.FOLD], self.recent[self.FOLD:]
        for i in old:
            person = self.who(i["key"])
            if person is not None:
                self._settle(person, i)

    def _settle(self, person: int, item: dict):
        s = self.sums.setdefault(person, [self.np.zeros_like(item["print"]), 0.0])
        s[0], s[1] = s[0] + item["print"] * item["weight"], s[1] + item["weight"]

    def _join(self, gone: int, into: int):
        gone, into = self.one(gone), self.one(into)
        if gone == into:
            return
        self.same[gone] = into
        since = [s for p in (gone, into) if (s := self.people[p].get("since"))]
        if since:                                          # kept since the first of the two
            self.people[into]["since"] = min(since)
        if gone in self.sums:
            s = self.sums.pop(gone)
            mine = self.sums.setdefault(into, [self.np.zeros_like(s[0]), 0.0])
            mine[0], mine[1] = mine[0] + s[0], mine[1] + s[1]

    # --- what the user says ---
    def name(self, person: int, name: str, key: int | None = None) -> int:
        """A person named, by the sentence `key` the user pointed at (none: the one most like them); a name another one
        has: the two are one person. → the person."""
        person, name = self.one(person), " ".join(name.split())[:40]
        if person not in self.people:
            raise KeyError(person)
        if key is None:
            key = self._most_like(person)
        twin = self._named(name)
        if twin is not None and twin != person:
            self._join(person, twin)
            person = twin
        self.people[person]["name"] = name
        if key is not None:
            self.said[key] = person
        self._group()
        return person

    def _most_like(self, person: int, but: int | None = None) -> int | None:
        """The sentence most like a person (`but` left out)."""
        mine = [i for i in self.recent if self.who(i["key"]) == person and i["key"] != but]
        return max(mine, key=lambda i: float(self.centres[person] @ i["print"]) * i["weight"])["key"] if mine else None

    def say(self, key: int, name: str) -> int:
        """Whose one sentence is, by name (someone already there, or a new person)."""
        name = " ".join(name.split())[:40]
        before = self.who(key)
        if self.said.get(key) is not None and self.name_of(before):      # their name was given by this very sentence:
            instead = self._most_like(before, but=key)                   # they keep it by another one
            if instead is not None:
                self.said.setdefault(instead, before)
        person = self._named(name)
        if person is None:
            person = self._new()
            self.people[person]["name"] = name
            for i in self.short:                           # known by a short sentence only: better than nothing
                if i["key"] == key:
                    self._settle(person, i)
        else:                                              # put with someone else by mistake: two voices in it, or an
            self.recent = [i for i in self.recent if i["key"] != key]      # odd one, which says little of theirs
        self.said[key] = person
        self._group()
        return person

    def _named(self, name: str) -> int | None:
        return next((p for p, d in self.people.items() if name and d["name"].casefold() == name.casefold()
                     and self.one(p) == p), None)

    # --- for the page, and for the next days ---
    def to_list(self) -> list[dict]:
        """The people heard so far, in the order of their places (a known voice only once heard)."""
        heard = {self.who(k) for k in {**self.found, **self.said}} - {None}
        return sorted(({"id": p, **{k: self.people[p][k] for k in ("name", "place", "known")}} for p in heard), key=lambda d: (d["place"], d["id"]))

    def named_voices(self) -> list[dict]:
        """What KnownVoices keeps: the people with a name, their mean print and its weight."""
        out = []
        for p, d in self.people.items():
            if d["name"] and self.one(p) == p:
                total, weight = [self.np.zeros(0), 0.0] if p not in self.sums else [self.sums[p][0].copy(), self.sums[p][1]]
                for i in self.recent:
                    if self.who(i["key"]) == p:
                        total, weight = (total + i["print"] * i["weight"] if weight else i["print"] * i["weight"]), weight + i["weight"]
                if weight >= self.CLEAN_S:
                    out.append({"name": d["name"], "place": d["place"], "mean": total / weight, "weight": min(weight, 60.0),
                                "since": d.get("since")})
        return out


# --- the voices kept ---
class KnownVoices:
    """The prints of the people named, in one file. Read: what is too old goes first, from the file too."""

    FILE = "table-voices.json"

    def __init__(self, folder: Path, days: float = KEEP_DAYS, clock=time.time):
        self.file = Path(folder) / self.FILE
        self.days = min(KEEP_DAYS, max(0.0, float(days)))
        self.clock = clock
        self.lock = threading.Lock()

    def _read(self) -> list[dict]:
        try:
            kept = json.loads(self.file.read_text(encoding="utf-8"))["voices"]
            return [v for v in kept if v["name"] and v["print"] and float(v["since"]) and float(v["weight"]) > 0]
        except FileNotFoundError:
            return []
        except (OSError, ValueError, KeyError, TypeError) as e:
            log.warning("table: the voices kept could not be read (%s): removed", type(e).__name__)
            self.file.unlink(missing_ok=True)
            return []

    def _write(self, voices: list[dict]):
        if not voices:
            self.file.unlink(missing_ok=True)
            return
        self.file.parent.mkdir(parents=True, exist_ok=True)
        partial = self.file.with_name(self.file.name + ".partial")
        partial.write_text(json.dumps({"voices": voices}, ensure_ascii=False), encoding="utf-8")
        os.replace(partial, self.file)

    def _current(self) -> list[dict]:
        kept = self._read()
        now = self.clock()
        fresh = [v for v in kept if 0 <= now - v["since"] < self.days * DAY_S]
        if len(fresh) != len(kept):
            log.info("table: %d voice(s) kept for %g days removed", len(kept) - len(fresh), self.days)
            self._write(fresh)
        return fresh

    def load(self) -> list[dict]:
        """For People: [{name, place, mean, weight}]."""
        import numpy as np
        with self.lock:
            return [{"name": v["name"], "place": v.get("place"), "weight": float(v["weight"]), "since": v["since"],
                     "mean": np.frombuffer(base64.b64decode(v["print"]), np.float32)} for v in self._current()]

    def summary(self) -> dict:
        """{names, until: the day the last one goes (time.time()), days}."""
        with self.lock:
            kept = self._current()
        return {"names": [v["name"] for v in kept], "days": self.days,
                "until": max((v["since"] for v in kept), default=0) + self.days * DAY_S if kept else None}

    def remember(self, voices: list[dict], instead_of=()):
        """The people of a table (People.named_voices): added, or their print brought up to date, `instead_of` the names
        this table had (one of them may have been given another name since). The day a voice was first kept stays."""
        import numpy as np
        if not (voices or instead_of) or not self.days:
            return
        with self.lock:
            kept = {v["name"].casefold(): v for v in self._current()}
            before = {name.casefold(): kept.pop(name.casefold(), None) for name in instead_of}
            for v in voices:
                had = kept.get(v["name"].casefold()) or before.get(v["name"].casefold())
                since = [s for s in (had and had["since"], v.get("since")) if s]
                kept[v["name"].casefold()] = {
                    "name": v["name"], "place": v["place"], "weight": round(float(v["weight"]), 1),
                    "since": min(since) if since else self.clock(),
                    "print": base64.b64encode(np.asarray(v["mean"], np.float32).tobytes()).decode()}
            self._write(list(kept.values()))

    def forget(self) -> int:
        """All of them removed, at once. → how many there were."""
        with self.lock:
            n = len(self._read())
            self.file.unlink(missing_ok=True)
            self.file.with_name(self.file.name + ".partial").unlink(missing_ok=True)
        return n
