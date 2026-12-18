"""The requests of other programs for the text of a video (/api/transcripts, contract in docs/reference.md): their
states, their work in a thread of their own, the turn they share with the tasks of the page, their stop.

One request of another program at a time, all clients together (409 agent_busy). Reading the site (its information,
its subtitles) is light and takes no turn. Downloading the audio and transcribing it take the turn of the task queue
(TaskQueue.hold), the one the transcription server supports: if the page is at work, the request ends `busy` with what
runs and its time left, it never waits behind a project; while it holds the turn, a task of the page waits for it.

A request leaves nothing behind: its working folder is deleted whatever its end (done, failed, cancelled), and at the
start of the service; its end is said only then, its turn given back. A finished request stays readable KEEP_S, then 404; its text stays in the cache.
"""
import logging
import secrets
import shutil
import threading
import time
from datetime import datetime

from .. import config, gpu, i18n, language, local_transcription, pipeline, segmentation, space, transcription, transcripts, tracks
from ..transcripts import addresses, lines, site, store
from ..transcripts.errors import Cancelled, TranscriptError
from ..cancellation import Cancellation
from . import timing

log = logging.getLogger("subtitles.web")

KEEP_S = 86400
UNMEASURED_RATE = 0.25                 # seconds of transcription a second of sound, before the engine is measured: cautious
STATES = ("queued", "fetching", "downloading", "transcribing", "done", "failed", "cancelled")
FINISHED = ("done", "failed", "cancelled")
FIELDS = ("url", "language", "fresh")


def _iso(t: float | None) -> str | None:
    return datetime.fromtimestamp(t).astimezone().isoformat(timespec="seconds") if t else None


class Job:
    def __init__(self, client: str, request: dict, address: addresses.Address):
        self.id = secrets.token_hex(6)
        self.client, self.request, self.address = client, request, address
        self.state, self.progress, self.remaining_s = "queued", None, None
        self.message = i18n.t("transcript.state.queued")
        self.created, self.started, self.finished = time.time(), None, None
        self.cached = False
        self.result: dict | None = None
        self.error: TranscriptError | None = None
        self.cancellation = Cancellation()
        self.duration_s: float | None = None
        self.stage_started = time.time()
        self.expected_s: float | None = None      # of the step under way (transcription), for its progress
        self.counted = False

    def set(self, state: str, progress=None):
        self.state, self.progress, self.stage_started = state, progress, time.time()
        self.message = i18n.t("transcript.state." + state)

    def to_dict(self) -> dict:
        progress, remaining = self.progress, self.remaining_s
        if self.state == "transcribing" and self.expected_s:
            done = time.time() - self.stage_started
            progress = round(min(0.99, done / self.expected_s), 2)
            remaining = max(1, round(self.expected_s - done))
        message = self.error.message() if self.error else i18n.t("transcript.state." + self.state)
        if self.state == "done" and self.result:
            message = i18n.t("transcript.state.done_lines", n=len(self.result["lines"]))
        return {"contract": transcripts.CONTRACT, "id": self.id, "client": self.client, "request": dict(self.request),
                "state": self.state, "progress": progress, "remaining_s": remaining, "message": message,
                "created_at": _iso(self.created), "started_at": _iso(self.started), "finished_at": _iso(self.finished),
                "cached": self.cached, "result": self.result, "error": self.error.to_dict() if self.error else None}


class Jobs:
    def __init__(self, queue, page_busy=lambda: False, page_activity=lambda: "", page_remaining=lambda: None,
                 resolve=None, clock=time.time):
        self.queue = queue                         # TaskQueue: hold / release of the turn
        self.page_busy, self.page_activity, self.page_remaining = page_busy, page_activity, page_remaining
        self.resolve = resolve                     # name resolution (tests); None: the system's
        self.lock = threading.Lock()
        self.jobs: dict[str, Job] = {}
        self.quota = store.Quota(clock)

    # --- what the service asks ---
    def active(self) -> Job | None:
        with self.lock:
            return next((j for j in self.jobs.values() if j.state not in FINISHED), None)

    def busy(self) -> bool:
        return self.active() is not None

    def activity(self) -> str:
        j = self.active()
        if not j:
            return ""
        d = j.to_dict()
        percent = f" {round(d['progress'] * 100)} %" if d["progress"] is not None else ""
        return i18n.t("activity.transcript", client=j.client, state=i18n.t("transcript.state." + j.state).rstrip("."),
                      percent=percent)

    def remaining_s(self) -> int | None:
        j = self.active()
        return j.to_dict()["remaining_s"] if j else None

    # --- the routes ---
    def submit(self, client: str, body) -> tuple[int, dict]:
        """A new request → (HTTP status, the request); TranscriptError for a refusal at once."""
        if not isinstance(body, dict) or set(body) - set(FIELDS):
            raise TranscriptError("invalid_request")
        url, wanted, fresh = body.get("url"), body.get("language"), body.get("fresh", False)
        if wanted is not None and not (isinstance(wanted, str) and tracks.is_language(wanted)):
            raise TranscriptError("invalid_request")
        if not isinstance(fresh, bool):
            raise TranscriptError("invalid_request")
        cfg = config.load()
        s = transcripts.settings(cfg)
        address = addresses.check(url, s, **({"resolve": self.resolve} if self.resolve else {}))
        request = {"url": address.url, "language": wanted, "fresh": fresh}
        self._forget_old()
        if not fresh:
            kept = store.cached(store.address_key(address.key, wanted), s["cache_days"])
            if kept:
                job = Job(client, request, address)
                job.started = job.finished = job.created
                job.state, job.progress, job.remaining_s, job.cached, job.result = "done", 1, 0, True, kept
                with self.lock:
                    self.jobs[job.id] = job
                self._note(job, "done")
                return 200, job.to_dict()
        with self.lock:
            running = next((j for j in self.jobs.values() if j.state not in FINISHED), None)
            if running:
                d = running.to_dict()
                raise TranscriptError("agent_busy", running={"client": running.client, "state": running.state,
                                                             "progress": d["progress"], "remaining_s": d["remaining_s"]})
            self.quota.take(client, s["per_hour"], s["per_day"])
            job = Job(client, request, address)
            job.counted = True
            self.jobs[job.id] = job
        threading.Thread(target=self._run, args=(job,), daemon=True, name=f"transcript-{job.id}").start()
        return 202, job.to_dict()

    def get(self, client: str, ident: str) -> Job:
        self._forget_old()
        with self.lock:
            j = self.jobs.get(ident)
        if j is None or (client is not None and j.client != client):    # another client's request does not exist for it
            raise TranscriptError("not_found")
        return j

    def cancel(self, client: str | None, ident: str) -> Job:
        """Stops the request (`client` None: the page, which may stop any of them)."""
        j = self.get(client, ident)
        if j.state not in FINISHED:
            j.cancellation.cancel()
        return j

    def _forget_old(self):
        now = time.time()
        with self.lock:
            for k in [k for k, j in self.jobs.items() if j.finished and now - j.finished > KEEP_S]:
                del self.jobs[k]

    # --- the work ---
    def _run(self, job: Job):
        cfg = config.load()
        s = transcripts.settings(cfg)
        work = transcripts.root() / "work" / job.id
        job.started = time.time()
        held, end, error = False, "failed", None            # the end is said last, once nothing is left of the work
        try:
            work.mkdir(parents=True, exist_ok=True)
            self._check(job)
            job.set("fetching")
            info = site.info(job.address.ytdlp_url, cfg, job.cancellation)
            self._check(job)
            if info["type"] != "video":
                raise TranscriptError("playlist")
            if info["live"]:
                raise TranscriptError("live")
            duration = float(info["duration_s"] or 0) or None
            job.duration_s = duration
            wanted = job.request["language"]
            key = store.video_key(info["site"], info["video_id"], wanted)
            kept = None if job.request["fresh"] else store.cached(key, s["cache_days"])
            if kept:
                job.cached, job.result, end = True, kept, "done"
                return
            job.remaining_s = self._estimate(cfg, duration)
            chosen = site.choose(info, wanted)
            text, origin, code = [], "", ""
            if chosen:
                raw = site.subtitles(job.address.ytdlp_url, cfg, chosen, work, job.cancellation)
                text = lines.from_subtitles(raw, chosen["generated"])
                origin, code = ("auto" if chosen["generated"] else "site"), chosen["language"]
                language_from = "requested" if wanted else "site"
            if not text:
                self._work_limit(cfg, s, duration)          # only what must be transcribed: written subtitles cost nothing
                if not self.queue.hold(job, self.page_busy):
                    raise TranscriptError("busy", activity=self.page_activity(), remaining_s=self.page_remaining())
                held = True
                text, code = self._transcribe(job, cfg, info, work, wanted)
                origin = "transcribed"
                language_from = "requested" if wanted else "transcription"
            self._check(job)
            joined = " ".join(x["text"] for x in text)
            doubt = language.doubt(joined, code) if code else None
            job.result = {"url": info["url"] or job.address.url, "site": info["site"], "video_id": info["video_id"],
                          "title": info["title"], "channel": info["channel"], "description": info["description"],
                          "chapters": info["chapters"], "upload_date": info["upload_date"],
                          "duration_s": duration, "language": code, "language_from": language_from, "origin": origin,
                          "doubt": {"code": doubt["code"], "share": doubt["share"]} if doubt else None,
                          "fetched_at": _iso(time.time()), "lines": text, "text": joined}
            store.keep(job.result, key, store.address_key(job.address.key, wanted), s["cache_mb"])
            end = "done"
        except Cancelled:
            end = "cancelled"
        except TranscriptError as e:
            if job.cancellation():
                end = "cancelled"
            else:
                error = e
        except Exception:                                   # noqa: BLE001 (a request must not kill the service)
            log.exception("transcripts: request %s", job.id)
            error = TranscriptError("internal")
        finally:
            if held:
                self.queue.release(job)
            shutil.rmtree(work, ignore_errors=True)
            job.finished = time.time()
            try:
                self._note(job, end, error)
            finally:
                job.error, job.remaining_s = error, 0 if end == "done" else None
                job.set(end, 1 if end == "done" else None)

    def _check(self, job: Job):
        if job.cancellation():
            raise Cancelled()

    @staticmethod
    def _work_limit(cfg: dict, s: dict, duration: float | None):
        """`too_long` before anything is downloaded, when the transcription would take more than `max_work_min`: the
        duration of the video by the measured speed of the transcription engine (the one of the projects), a quarter of
        it while that speed is not measured. A video of 8 hours on a fast card may pass, one of 2 hours on a small
        processor not."""
        if not duration or s["max_work_min"] <= 0:
            return
        rate = timing.known_rate(1, {"transcription": cfg.get("active_transcription") or "", "pause": True}) or UNMEASURED_RATE
        work = duration * rate
        if work > s["max_work_min"] * 60:
            raise TranscriptError("too_long", duration_s=round(duration), work_s=round(work), max_work_s=round(s["max_work_min"] * 60))

    def _estimate(self, cfg: dict, duration: float | None) -> int | None:
        """Seconds left from the duration of the video and the measured speed of the transcription server (the one of
        the projects), as soon as the duration is known; a few seconds when the site has subtitles, but that is known
        only after reading them."""
        if not duration:
            return None
        rate = timing.known_rate(1, {"transcription": cfg.get("active_transcription") or "", "pause": True})
        return round(duration * rate + duration / 60 * 2) if rate else None

    def _transcribe(self, job: Job, cfg: dict, info: dict, work, wanted: str | None) -> tuple[list[dict], str]:
        try:
            m = config.engine(cfg, "transcriptions", "active_transcription")
        except config.ConfigError:
            raise TranscriptError("transcription_unavailable") from None
        local = local_transcription.LocalServer.for_engine(m) if m.get("command") else None
        mark = local.log_size() if local else 0            # what the server started here writes from now: why it failed
        try:                                               # before downloading anything: a server that answers
            if local:
                local.ensure(lambda line: log.info("%s", line))
            transcription.health(m["url"])
        except (transcription.TranscriptionError, local_transcription.LocalServerError, KeyError) as e:
            self._card_taken(local, mark, str(e))
            raise TranscriptError("transcription_unavailable") from None
        duration = job.duration_s or 0
        need = int(duration / 60 * site.AUDIO_MB_PER_MINUTE * 2**20)
        try:
            space.check(work, need)
        except space.NotEnoughSpace:
            free = shutil.disk_usage(work).free
            raise TranscriptError("disk_full", need_mb=round((need + space.MARGIN) / 2**20), free_mb=round(free / 2**20)) from None
        job.set("downloading", 0.0)
        audio = site.audio(job.address.ytdlp_url, cfg, work, job.cancellation,
                           progress=lambda p: setattr(job, "progress", round(p / 100, 2)))
        self._check(job)
        job.set("transcribing")
        duration = duration or local_duration(audio)
        rate = timing.known_rate(1, {"transcription": m.get("id") or "", "pause": True})
        job.expected_s = duration * rate if rate and duration else None
        t0 = time.time()
        try:
            key = config.resolve_key(m.get("key", ""))
        except config.ConfigError:
            raise TranscriptError("transcription_unavailable") from None
        asked = wanted if wanted != "fr" else None         # as the projects do (pipeline.prepare)
        timeout = pipeline.transcription_timeout(m, duration)
        try:
            try:
                tr = transcription.transcribe(m["url"], audio, asked, timeout_s=timeout, key=key, cancelled=job.cancellation)
            except transcription.TranscriptionTimeout:
                tr = transcription.transcribe(m["url"], audio, asked, timeout_s=timeout, key=key, cancelled=job.cancellation)
        except transcription.TranscriptionCancelled:
            raise Cancelled() from None
        except transcription.TranscriptionTimeout:
            raise TranscriptError("timeout", step="transcribing") from None
        except transcription.TranscriptionError as e:
            log.warning("transcripts: the transcription server failed: %s", e)
            self._card_taken(local, mark, str(e))
            raise TranscriptError("transcription_failed") from None
        finally:
            audio.unlink(missing_ok=True)                  # the audio goes as soon as the transcription is over
        if duration and time.time() - t0 >= timing.MIN_DURATION_S:
            timing.record(timing.key(1, {"transcription": m.get("id") or "", "pause": True}), (time.time() - t0) / duration)
        words = tr.get("words") or []
        if not words:
            raise TranscriptError("transcription_failed")
        settings = segmentation.Settings(**cfg.get("subtitles", {}))
        cues = segmentation.build(segmentation.from_json(words), settings)
        text = tr.get("text") or " ".join(str(w.get("word", "")) for w in words)
        code = wanted or tr.get("language") or language.detect(text) or ""
        return lines.from_cues(cues), code

    @staticmethod
    def _card_taken(local, mark: int, error: str):
        """The graphics card full (another program on it: a local model, a game): `gpu_busy`, to try again later, instead
        of a failure without a reason. Said by the error of the server, or by the log of the one started here; then
        the free memory of the card when it is this PC's."""
        if not (gpu.is_full(error) or (local and gpu.is_full(local.log_since(mark)))):
            return
        free = gpu.free_mb() if local else None
        log.warning("transcripts: the graphics card is full (%s MiB free)", "?" if free is None else free)
        raise TranscriptError("gpu_busy", **({"free_mb": free} if free is not None else {}))

    def _note(self, job: Job, end: str, error: TranscriptError | None = None):
        r = job.result or {}
        try:
            store.note({"at": _iso(job.created), "at_s": job.created, "client": job.client, "url": job.address.url,
                        "title": r.get("title", ""), "origin": r.get("origin", ""), "cached": job.cached,
                        "work_s": round((job.finished or time.time()) - (job.started or job.created), 1),
                        "outcome": error.code if error else end, "counted": job.counted,
                        **({"details": {k: v for k, v in error.details.items() if isinstance(v, (int, float, str))}}
                           if error and error.details else {})})
        except OSError as e:
            log.warning("transcripts: journal not written: %s", e)


def local_duration(audio) -> float:
    from .. import source
    try:
        return source.duration(audio)
    except source.SourceError:
        return 0.0


def clean_leftovers():
    """At the start of the service: working folders of requests cut by a stop, texts past their life."""
    shutil.rmtree(transcripts.root() / "work", ignore_errors=True)
    try:
        store.forget_old(transcripts.settings(config.load())["cache_days"])
    except (config.ConfigError, OSError, ValueError):
        pass
