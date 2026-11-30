"""The text of a video for other programs (contract in docs/reference.md, "For other programs: the text of a video"):
a named token in `Authorization: Bearer`, then one request at a time, followed and stopped by its id.

Every answer carries `contract`; a refusal is {"contract", "error": {code, message, …}} with the HTTP status of its
code (transcripts/errors.py). The page reaches the requests without a token (it is the page, under the protections
of every route): it shows them and stops them."""
import re

from ... import i18n, transcripts
from ...transcripts import store, tokens
from ...transcripts.errors import CODES, TranscriptError
from .. import service
from ..router import route


def _refused(e: TranscriptError) -> tuple[int, dict]:
    return e.status, {"contract": transcripts.CONTRACT, "error": e.to_dict()}


def _short(message: str) -> str:
    """The head of a message, for a column of the journal ("Vidéo trop longue : 14400 s…" → "Vidéo trop longue")."""
    return re.split(r"\s?:\s", message, maxsplit=1)[0].rstrip(".")


def _client(req) -> str:
    return tokens.identify(req.headers.get("Authorization"))


@route("POST", "/api/transcripts")
def transcript_new(req):
    """{url, language?, fresh?} → the request (202), or the request already done from the cache (200)."""
    try:
        client = _client(req)
        try:
            body = req.json()
        except ValueError:
            raise TranscriptError("invalid_request") from None
        return service.transcript_jobs.submit(client, body)
    except TranscriptError as e:
        return _refused(e)


@route("GET", "/api/transcripts/{ident}")
def transcript_state(req, ident):
    try:
        return 200, service.transcript_jobs.get(_client(req), ident).to_dict()
    except TranscriptError as e:
        return _refused(e)


@route("POST", "/api/transcripts/{ident}/cancel")
def transcript_cancel(req, ident):
    try:
        return 200, service.transcript_jobs.cancel(_client(req), ident).to_dict()
    except TranscriptError as e:
        return _refused(e)


# --- for the page (no token: the page itself) ---
@route("GET", "/api/agents")
def agents_overview(req):
    """The request of another program at work (or null), the clients (names and files of their tokens, never a
    value) and the journal of the requests, for Settings > Other programs and the band of the page."""
    j = service.transcript_jobs.active()
    journal = []
    for e in store.journal(100):
        outcome = str(e.get("outcome") or "")
        details = e.get("details") if isinstance(e.get("details"), dict) else {}
        text = (TranscriptError(outcome, **details).message() if outcome in CODES
                else i18n.t("transcript.state." + outcome) if outcome in ("done", "cancelled", "failed") else outcome)
        origin = str(e.get("origin") or "")
        journal.append({**e, "outcome_text": text, "outcome_short": _short(text),
                        "origin_text": i18n.t("transcript.origin." + origin) if origin else ""})
    return 200, {"running": j.to_dict() if j else None, "clients": tokens.clients(), "journal": journal,
                 "contract": transcripts.CONTRACT}


@route("POST", "/api/agents/{ident}/stop")
def agents_stop(req, ident):
    """The page stops a request of another program, even if that program no longer answers."""
    try:
        return 200, service.transcript_jobs.cancel(None, ident).to_dict()
    except TranscriptError as e:
        return _refused(e)


@route("POST", "/api/agents/token")
def agents_token(req):
    """{name}: a new token for this client (an existing one is replaced) → {name, file}: the file that holds it,
    for the reference of the client (`file:…`). The value itself is never sent."""
    name = str(req.json().get("name") or "")
    if not tokens.NAME.fullmatch(name):
        return 400, {"error": i18n.t("err.transcript.token_name")}
    return 200, {"name": name, "file": str(tokens.create(name))}


@route("POST", "/api/agents/revoke")
def agents_revoke(req):
    """{name}: the token of this client no longer opens anything; its file is deleted."""
    return 200, {"revoked": tokens.revoke(str(req.json().get("name") or ""))}
