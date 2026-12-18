"""The Around the table tab: what it needs, start a table, follow it (events), speak, name the voices, stop it, and the
voices kept."""
import json
import time

from ... import config, i18n
from .. import service
from ..router import RequestError, Stream, route
from ..table import TableError, engines

EVENTS_GROUP_S = 0.05            # a translation written word by word: its changes this close are sent as one
EVENTS_BEAT_S = 15


def _do(f):
    try:
        return f()
    except TableError as e:
        raise RequestError(e.status, str(e)) from None


def _switch(req) -> bool:
    on = req.json().get("on")
    if not isinstance(on, bool):
        raise RequestError(400, i18n.t("err.invalid_request", error="{on}"))
    return on


@route("GET", "/api/table")
def table_state(req):
    """The devices, the engines, the voices kept (too old ones removed on the way), and the table going on, if any."""
    table = service.tables.current
    return 200, {**engines(config.load()), "table": table.to_dict() if table and not table.ended else None}


@route("POST", "/api/table")
def table_start(req):
    """{me, other, name? (yours), familiar?, translator?, mic? and output? (device ids; absent: the default ones), say?
    (what you say said aloud: true by default), keep? (the text), keep_voices? (the prints of the voices named, 7 days
    at most), spend_agreed?} → the table (it gets ready, then listens: follow it by its events)."""
    return 200, _do(lambda: service.tables.start(req.json())).to_dict()


@route("GET", "/api/table/{ident}/events")
def table_events(req, ident):
    """Server-Sent Events: the table each time it changes, with only the lines changed since the event before (all of
    them in the first one); "gone" when it is over or replaced."""
    table = _do(lambda: service.tables.get(ident))

    def events():
        sent, last, beat, seen = 0, None, time.monotonic(), table.changes.count
        while True:
            closed = table.closed.is_set()
            d = table.to_dict(sent)
            body = json.dumps(d, ensure_ascii=False)
            if body != last:
                last, sent, beat = json.dumps({**d, "lines": []}, ensure_ascii=False), d["rev"], time.monotonic()
                yield f"data: {body}\n\n"
            elif time.monotonic() - beat > EVENTS_BEAT_S:
                beat = time.monotonic()
                yield ": beat\n\n"
            if service.tables.current is not table or closed:
                yield "event: gone\ndata: {}\n\n"
                return
            before = seen
            seen = table.changes.wait(seen, EVENTS_BEAT_S)
            if seen != before:
                time.sleep(EVENTS_GROUP_S)
                seen = table.changes.count
    return 200, Stream(events())


@route("POST", "/api/table/{ident}/talk")
def table_talk(req, ident):
    """{on}: the button to speak, held (true) or released (false)."""
    on = _switch(req)
    _do(lambda: service.tables.going_on(ident)).hold(on)
    return 200, {"talking": on}


@route("POST", "/api/table/{ident}/voice")
def table_voice(req, ident):
    """{voice}: the voice that says what you say from now on, "neutral" or the table's `own_voice` → the table."""
    table = _do(lambda: service.tables.going_on(ident))
    _do(lambda: table.speak_with(str(req.json().get("voice") or "")))
    return 200, table.to_dict()


@route("POST", "/api/table/{ident}/pause")
def table_pause(req, ident):
    """{on}: nothing is listened to while it is on."""
    on = _switch(req)
    _do(lambda: service.tables.going_on(ident)).pause(on)
    return 200, {"paused": on}


@route("POST", "/api/table/{ident}/name")
def table_name(req, ident):
    """{n (a line), name, alone?}: the person of that line named (the same name as another one: they are one person),
    or this line only (`alone`) → the table."""
    body = req.json()
    if not isinstance(body.get("n"), int) or not isinstance(body.get("name"), str):
        raise RequestError(400, i18n.t("err.invalid_request", error="{n, name}"))
    table = _do(lambda: service.tables.get(ident))
    _do(lambda: table.rename(body["n"], body["name"], body.get("alone") is True))
    return 200, table.to_dict()


@route("POST", "/api/table/{ident}/say/{n:\\d+}")
def table_say(req, ident, n):
    """What you said, said aloud once more."""
    _do(lambda: service.tables.going_on(ident).again(int(n)))
    return 200, {"saying": True}


@route("POST", "/api/table/{ident}/stop")
def table_stop(req, ident):
    table = _do(lambda: service.tables.get(ident))
    table.stop()
    return 200, table.to_dict()


@route("POST", "/api/table/voices/forget")
def table_forget(req):
    """Every voice kept removed, at once → {removed}."""
    return 200, {"removed": service.tables.forget_voices()}
