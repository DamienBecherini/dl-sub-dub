"""The stable codes of the contract: what a client tests (`error.code`), with a neutral message for a human. A message
never holds a path of the machine, an address of the local network nor the raw output of yt-dlp or ffmpeg: those go to
the log of the service only.

A code can be added without changing the version of the contract; removing or renaming one changes it."""
from .. import i18n

# Refused at once: the HTTP status of the answer.
HTTP = {"invalid_request": 400, "invalid_url": 400, "token_missing": 401, "token_invalid": 401, "local_address": 403,
        "site_not_allowed": 403, "not_found": 404, "agent_busy": 409, "quota_exceeded": 429}
# Met on the way: the request ends `failed` with one of them.
ON_THE_WAY = ("busy", "playlist", "live", "too_long", "unavailable", "no_audio", "disk_full", "transcription_unavailable",
              "transcription_failed", "gpu_busy", "timeout", "site_error", "internal")
CODES = (*HTTP, *ON_THE_WAY)


class TranscriptError(Exception):
    """A code of the contract, with its details (numbers, names: never a path)."""

    def __init__(self, code: str, **details):
        assert code in CODES, code
        super().__init__(code)
        self.code = code
        self.details = details

    @property
    def status(self) -> int:
        return HTTP.get(self.code, 500)

    def message(self) -> str:
        """The text for a human; a detail in seconds (`work_s`) is also given to it in minutes (`work_min`)."""
        minutes = {k[:-2] + "_min": max(1, round(v / 60)) for k, v in self.details.items()
                   if k.endswith("_s") and isinstance(v, (int, float)) and v > 0}
        return i18n.t("err.transcript." + self.code, **minutes, **self.details)

    def to_dict(self) -> dict:
        return {"code": self.code, "message": self.message(), **self.details}


class Cancelled(Exception):
    """Stopped on request: the processes are killed, the connection to the server closed."""
