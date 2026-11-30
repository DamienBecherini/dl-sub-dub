"""The Video calls and listening tab: the devices and engines, start a listening, follow it (events), stop it."""
import json
import time

from ... import config, i18n
from .. import live_window, service
from ..live import LiveError, engines
from ..router import RequestError, Stream, route

EVENTS_GROUP_S = 0.08            # a translation written word by word: its changes this close are sent as one
EVENTS_BEAT_S = 15


@route("GET", "/api/live")
def live_state(req):
    """SoundCard installed or not, the microphones and the outputs, the engines, and the listening going on, if any."""
    listening = service.listenings.current
    return 200, {**engines(config.load()), "listening": listening.to_dict() if listening and not listening.ended else None}


@route("POST", "/api/live")
def live_start(req):
    """{me, other, mic (a device id, "" = the default one, absent = not listened to), output (likewise), translator?,
    keep?, spend_agreed?, say? (your voice for the others), say_to? (an output: the cable by default), say_others?
    (their voice in your headset), others_voice? ("neutral" or "cloned"), voice_engine?} → the listening (it gets ready,
    then listens: follow it by its events)."""
    try:
        return 200, service.listenings.start(req.json()).to_dict()
    except LiveError as e:
        raise RequestError(e.status, str(e)) from None


@route("GET", "/api/live/{ident}/events")
def live_events(req, ident):
    """Server-Sent Events: the listening (as POST /api/live gives it) each time it changes; "gone" when it is over or
    replaced."""
    try:
        listening = service.listenings.get(ident)
    except LiveError as e:
        raise RequestError(e.status, str(e)) from None

    def events():
        last, beat, seen = None, time.monotonic(), listening.changes.count
        while True:
            body = json.dumps(listening.to_dict(), ensure_ascii=False)
            if body != last:
                last, beat = body, time.monotonic()
                yield f"data: {body}\n\n"
            elif time.monotonic() - beat > EVENTS_BEAT_S:
                beat = time.monotonic()
                yield ": beat\n\n"
            if service.listenings.current is not listening or (listening.ended and time.time() - listening.ended > 15):
                yield "event: gone\ndata: {}\n\n"
                return
            before = seen
            seen = listening.changes.wait(seen, EVENTS_BEAT_S)
            if seen != before:
                time.sleep(EVENTS_GROUP_S)
                seen = listening.changes.count
    return 200, Stream(events())


@route("GET", "/api/live/window")
def window_settings(req):
    """« Subtitles on top »: its settings (web/live_window.py), and whether the service can open it as a window of its
    own (PySide6 installed)."""
    return 200, {"settings": live_window.settings(config.load()), "own_window": live_window.Overlay.possible()}


@route("PUT", "/api/live/window")
def window_settings_save(req):
    """Some of its settings → all of them, saved (the Settings page, its own controls)."""
    body = req.json()
    if not isinstance(body, dict):
        raise RequestError(400, i18n.t("err.invalid_request", error="{}"))
    return 200, {"settings": live_window.save(body)}


@route("POST", "/api/live/window/open")
def window_open(req):
    """The window opened by the service, in the page's language: {"opened": "opened" | "shown" (already open, brought to
    the front) | "" (PySide6 missing: the page opens one itself)}."""
    port = int((req.headers.get("Host") or "").rsplit(":", 1)[-1] or 0) or 4420   # the Host was checked: ours
    return 200, {"opened": service.overlay.open(port, i18n.t("app.subtitles_title"), i18n.language())}


@route("POST", "/api/live/{ident}/others-voice")
def live_others_voice(req, ident):
    """{on: bool} → the listening: their translated voice in your headset switched on or off (the page, the subtitles
    window)."""
    body = req.json()
    if not isinstance(body, dict) or not isinstance(body.get("on"), bool):
        raise RequestError(400, i18n.t("err.invalid_request", error="{on}"))
    try:
        return 200, service.listenings.others_voice(ident, body["on"]).to_dict()
    except LiveError as e:
        raise RequestError(e.status, str(e)) from None


@route("POST", "/api/live/{ident}/stop")
def live_stop(req, ident):
    try:
        return 200, service.listenings.stop(ident).to_dict()
    except LiveError as e:
        raise RequestError(e.status, str(e)) from None
