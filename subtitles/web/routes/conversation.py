"""The Conversation tab: start a conversation, send each turn (the sound recorded while its button was held), end it.
Under the protections of every route (this machine, this page)."""
from pathlib import Path

from ... import config, i18n
from .. import service
from ..conversation import MAX_TURN_BYTES, ConversationError, engines, shareable
from ..router import Raw, RequestError, route


def _refused(e: ConversationError):
    raise RequestError(e.status, str(e))


def _sound(req) -> tuple[bytes, str]:
    """The sound a request carries as its body, and its kind (the extension ffmpeg is given), from its Content-Type;
    any other kind as a WebM: ffmpeg reads what the sound is, whatever its name says."""
    if req.length > MAX_TURN_BYTES:
        while req.read(1 << 20):           # read all the same: a connection closed on unread data is reset
            pass
        raise RequestError(413, i18n.t("err.body_too_large"))
    audio = req.read(req.length)
    if len(audio) < req.length:
        raise RequestError(400, i18n.t("err.incomplete_upload"))
    said = req.headers.get("Content-Type") or ""
    return audio, next((ext for word, ext in (("ogg", ".ogg"), ("mp4", ".mp4")) if word in said), ".webm")


@route("GET", "/api/conversation")
def conversation_state(req):
    """The engines it would use (transcription, translators with their cost if paid) and the conversation open, if any."""
    conv = service.conversations.current
    return 200, {**engines(config.load()), "conversation": conv.to_dict() if conv and not conv.ended else None,
                 "remote": req.remote}       # opened from another device: the page shows the Conversation alone


@route("POST", "/api/conversation")
def conversation_start(req):
    """{me, other ("" = found at its first turn), translator?, keep?, keep_sounds?, voice? (the translation said aloud),
    voice_engine? (an id of voices; absent: the first, then the fallback), clone_other? (true: their voice cloned, with
    their agreement; otherwise the neutral voice), spend_agreed?} → the conversation (a new one ends the one before)."""
    try:
        return 200, service.conversations.start(req.json()).to_dict()
    except ConversationError as e:
        _refused(e)


@route("POST", "/api/conversation/{ident}/turn")
def conversation_turn(req, ident):
    """?who=me|other, body = the sound of the turn (the recording of the page) → the turn: what was said, in which
    language, its translation."""
    audio, kind = _sound(req)
    try:
        return 200, service.conversations.turn(ident, req.arg("who", ""), audio, kind)
    except ConversationError as e:
        _refused(e)


@route("POST", "/api/conversation/shareable")
def conversation_shareable(req):
    """Body = a sound the page holds (a turn as recorded, a translation said) → the same as an M4A, which the page hands
    to another application (« Share ») or saves; nothing is kept."""
    audio, kind = _sound(req)
    try:
        return 200, Raw(shareable(audio, kind), "audio/x-m4a")
    except ConversationError as e:
        _refused(e)


@route("POST", "/api/conversation/{ident}/end")
def conversation_end(req, ident):
    try:
        return 200, service.conversations.end(ident).to_dict()
    except ConversationError as e:
        _refused(e)


@route("GET", "/api/conversation/{ident}/voice/{n:\\d+}")
def conversation_voice(req, ident, n):
    """The translation of turn `n` said aloud (a WAV), waited for while it is being said; 404 with the reason when no
    voice could say it."""
    try:
        return 200, Raw(service.conversations.voice_of(ident, int(n)).read_bytes(), "audio/wav")
    except ConversationError as e:
        _refused(e)


@route("GET", "/api/conversation/sounds")
def conversation_sounds(req):
    """The sounds kept by every conversation (Settings, Conversation) → {conversations, files, bytes, folder}."""
    return 200, service.conversations.sounds_kept(Path(config.load()["output_dir"]))


@route("POST", "/api/conversation/sounds/trash")
def conversation_trash_all_sounds(req):
    """The sounds of every conversation to the recycle bin (the texts stay; the one going on is left alone) →
    {trashed, left}."""
    return 200, service.conversations.trash_all_sounds(Path(config.load()["output_dir"]))


@route("POST", "/api/conversation/{ident}/sounds/trash")
def conversation_trash_sounds(req, ident):
    """The sounds kept of the conversation to the recycle bin (the .txt stays) → {trashed, count}."""
    try:
        return 200, service.conversations.trash_sounds(ident)
    except ConversationError as e:
        _refused(e)
