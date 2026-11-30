"""The virtual cable made the microphone of the computer while your translated voice is said into it (the Video calls
and listening tab): Teams, Meet, Zoom or WhatsApp left on their « default » microphone (as they come) then hear your
translation without being set up, and hear your microphone again once the listening ends.

On Windows only, through pycaw (the optional dependency `live`): `AudioUtilities.SetDefaultDevice`, the interface of
Windows that EarTrumpet and SoundSwitch use too (IPolicyConfig: not documented by Microsoft, the same since Windows 7).
Windows has three default microphones, one a use: the console, the multimedia and the communications one (Teams takes
that one); the three are switched. Elsewhere nothing is switched (`possible`): on Linux and macOS the virtual cable is
not found by the service yet (web/live_voice.cable).

Given back at the end of the listening, each use to its microphone before, unless it was changed meanwhile (by you,
in the settings of Windows: then left as you set it). A microphone switched and not given back (the service stopped
during a listening) is given back at the next start of the service, or of a listening: the microphones before are
kept in `<state folder>/default_mic.json` while the cable is the default one.
"""
import json
import logging
import os
import threading

from . import config

log = logging.getLogger("subtitles.web")

ROLES = (0, 1, 2)                  # eConsole, eMultimedia, eCommunications: the three default microphones of Windows
STATE = "default_mic.json"
_lock = threading.Lock()
_active = 0                        # the DefaultMic of this service switched now (their state file is theirs)


def possible() -> bool:
    """Windows, with a pycaw that can change the default device."""
    if os.name != "nt":
        return False
    try:
        from pycaw.pycaw import AudioUtilities
        return hasattr(AudioUtilities, "SetDefaultDevice")
    except Exception:                       # noqa: BLE001 (ImportError, a COM library that does not load)
        return False


def cable(microphones: list[dict]) -> dict | None:
    """The output of the virtual cable among the microphones of the computer: what is said into « CABLE Input » comes
    out of it, the microphone of the video call."""
    return next((d for d in microphones if d["name"].startswith("CABLE Output")), None)


class Windows:
    """The default microphones of Windows, read and changed (pycaw)."""

    def defaults(self) -> dict[int, str]:
        from pycaw.pycaw import AudioUtilities
        _com()
        enumerator = AudioUtilities.GetDeviceEnumerator()
        out = {}
        for role in ROLES:
            try:
                out[role] = str(enumerator.GetDefaultAudioEndpoint(1, role).GetId())    # 1: eCapture
            except Exception:               # noqa: BLE001 (no microphone at all)
                out[role] = ""
        return out

    def set(self, device: str, roles):
        from pycaw.constants import ERole
        from pycaw.pycaw import AudioUtilities
        _com()
        AudioUtilities.SetDefaultDevice(device, [ERole(r) for r in roles])


def _com():
    from . import live_audio
    live_audio._com()                       # the requests' threads use the COM held by the service (live_audio._com)


class DefaultMic:
    """`to` (an id of the microphones: the cable) made the default microphone by `switch`, the ones before given back
    by `restore`. `system` (for the tests) replaces Windows: defaults() → {role: id}, set(id, roles)."""

    def __init__(self, to: str, name: str = "", system=None):
        self.to, self.name = to, name
        self.system = system or Windows()
        self.before: dict[int, str] = {}           # use → its microphone before, while the cable replaces it

    @property
    def switched(self) -> bool:
        return bool(self.before)

    def switch(self) -> bool:
        """The cable made the default microphone; False if it could not be (said in the log, the listening goes on:
        the video call then hears the microphone set in it)."""
        global _active
        with _lock:
            try:
                current = self.system.defaults()
                self.before = {r: d for r, d in current.items() if d and d != self.to}
                if not self.before:         # already the cable (set by you in Windows): nothing to give back
                    return True
                _keep({"to": self.to, "before": self.before})
                _active += 1
                self.system.set(self.to, list(self.before))
                log.info("live: %s made the microphone of the computer while your voice is said", self.name or self.to)
                return True
            except Exception as e:          # noqa: BLE001 (a COM error, the cable unplugged)
                log.warning("live: the virtual cable could not be made the microphone of the computer: %s", e)
                if self.before:             # some uses may have been switched before the error
                    _give_back(self.system, self.to, self.before)
                    _active -= 1
                self.before = {}
                _keep(None)
                return False

    def restore(self):
        global _active
        with _lock:
            if self.before:
                _give_back(self.system, self.to, self.before)
                _active -= 1
            self.before = {}
            _keep(None)


def _give_back(system, to: str, before: dict[int, str]):
    """Each use given its microphone before, if it is still the cable."""
    try:
        current = system.defaults()
        for role, device in before.items():
            if current.get(role) == to and device:
                system.set(device, [role])
        log.info("live: the microphone of the computer given back")
    except Exception as e:                  # noqa: BLE001 (that microphone unplugged meanwhile)
        log.warning("live: the microphone of the computer could not be given back: %s", e)


def _keep(state: dict | None):
    path = config.state_dir() / STATE
    try:
        if state:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"to": state["to"], "before": {str(k): v for k, v in state["before"].items()}}),
                            encoding="utf-8")
        else:
            path.unlink(missing_ok=True)
    except OSError as e:
        log.warning("live: %s: %s", path, e)


def given_back_from_before(system=None):
    """The microphones switched by a listening that did not end (the service stopped during it) given back. Not while
    a listening of this service has the cable switched: the file is then its own."""
    path = config.state_dir() / STATE
    if not path.exists():
        return
    with _lock:
        if _active:
            return
        try:
            kept = json.loads(path.read_text(encoding="utf-8"))
            before = {int(k): str(v) for k, v in kept["before"].items()}
            to = str(kept["to"])
        except (OSError, ValueError, KeyError, TypeError):
            path.unlink(missing_ok=True)
            return
        if system is None:
            if not possible():
                return
            system = Windows()
        log.warning("live: the microphone of the computer switched by a listening that did not end is given back")
        _give_back(system, to, before)
        path.unlink(missing_ok=True)
