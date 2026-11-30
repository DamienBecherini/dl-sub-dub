"""The sound of the video call lowered while the others' translated voice speaks into your headset (the Video calls and
listening tab): their words in your language are heard over their own voice, quieter, as an interpreter's are. On
Windows only, through the volume of each application (pycaw, the optional dependency `live`): every application that
plays on that headset but the service is brought to `FACTOR` of its volume, then given its volume back.

How much: half (about -6 dB). Measured on 28/11/2026 on the virtual cable (another program playing the sound of a
video, our voice played over it, the listening cleaned of it by live_audio.VoiceRemover): at 50 % their words were all
transcribed (63 out of 63, none more, twice); at 30 %, 57 and 58 out of 63, 2 more: where our voice covers theirs, the
echo cancellation of then took more of a voice quieter than ours (the subtraction since leaves their sound as it
came). On macOS and Linux nothing is lowered (`possible`). Their sound alone, lowered, is transcribed as well down to 10 %.

A volume lowered and not given back (the service stopped while the voice spoke) is given back at the next start: the
volumes before are kept in `<state folder>/ducked.json` while they are lowered.
"""
import json
import logging
import os
import queue
import threading

from . import config

log = logging.getLogger("subtitles.web")

FACTOR = 0.5                       # the others' sound while their translation speaks (about -6 dB; 30 % lost words)
HOLD_S = 0.8                       # the sound given back this long after the last sentence: not up and down between two
STATE = "ducked.json"


def possible() -> bool:
    """Windows, with pycaw installed."""
    if os.name != "nt":
        return False
    try:
        import pycaw  # noqa: F401
        return True
    except Exception:                       # noqa: BLE001 (ImportError, a COM library that does not load)
        return False


class Ducker:
    """The applications playing on `device` (an id of the outputs) lowered by `duck`, given back by `restore` (after
    HOLD_S, unless the next sentence comes first). All the work of the volumes in one thread of its own.

    `sessions` (for the tests) gives the sessions instead of Windows: [(key, process id, volume)], the volume having
    GetMasterVolume() and SetMasterVolume(value, None)."""

    def __init__(self, device: str, factor: float = FACTOR, sessions=None, hold_s: float = HOLD_S):
        self.device, self.factor, self.hold_s = device, factor, hold_s
        self._sessions = sessions
        self.lowered: dict[str, float] = {}        # session → its volume before
        self.jobs: queue.Queue = queue.Queue()
        self.idle = threading.Event()
        self.idle.set()
        self.thread = threading.Thread(target=self._run, daemon=True, name="live-duck")
        self.thread.start()

    def duck(self):
        self.idle.clear()
        self.jobs.put("duck")

    def restore(self):
        self.idle.clear()
        self.jobs.put("restore")

    def close(self, wait_s: float = 3.0):
        """Everything given back at once, the thread ended."""
        self.jobs.put("now")
        self.jobs.put(None)
        self.thread.join(wait_s)

    # --- its thread ---
    def _run(self):
        if self._sessions is None:
            try:
                import comtypes
                comtypes.CoInitializeEx(0)          # COINIT_MULTITHREADED, as the sound of the service (live_audio._com)
            except Exception as e:                  # noqa: BLE001 (already initialised so: fine)
                log.debug("live: COM for the volumes: %s", e)
        self._given_back_from_before()
        pending = False
        while True:
            try:
                job = self.jobs.get(timeout=self.hold_s if pending else None)
            except queue.Empty:                     # HOLD_S without a new sentence: given back
                self._safely(self._restore)
                pending = False
                self.idle.set()
                continue
            if job is None:
                self.idle.set()
                return
            if job == "duck":
                pending = False
                self._safely(self._duck)
            elif job == "restore":
                pending = True
                continue
            elif job == "now":
                pending = False
                self._safely(self._restore)
            if self.jobs.empty() and not pending:
                self.idle.set()

    def _safely(self, work):
        try:
            work()
        except Exception as e:                      # noqa: BLE001 (a device unplugged, an application closed meanwhile)
            log.warning("live: the volume of the video call could not be changed: %s", e)

    def sessions(self):
        if self._sessions is not None:
            return self._sessions()
        import comtypes
        from pycaw.pycaw import AudioUtilities, IAudioSessionControl2, IAudioSessionManager2, ISimpleAudioVolume
        device = AudioUtilities.GetDeviceEnumerator().GetDevice(self.device)
        manager = device.Activate(IAudioSessionManager2._iid_, comtypes.CLSCTX_ALL, None).QueryInterface(IAudioSessionManager2)
        found = manager.GetSessionEnumerator()
        out = []
        for i in range(found.GetCount()):
            control = found.GetSession(i)
            if control is None:
                continue
            control = control.QueryInterface(IAudioSessionControl2)
            out.append((str(control.GetSessionInstanceIdentifier()), int(control.GetProcessId()),
                        control.QueryInterface(ISimpleAudioVolume)))
        return out

    def _duck(self):
        for key, pid, volume in self.sessions():
            if pid in (0, os.getpid()) or key in self.lowered:      # the sounds of Windows, the service's own voice
                continue
            before = float(volume.GetMasterVolume())
            self.lowered[key] = before
            volume.SetMasterVolume(before * self.factor, None)
        self._keep()

    def _restore(self):
        if not self.lowered:
            return
        for key, _pid, volume in self.sessions():
            if key in self.lowered:
                volume.SetMasterVolume(self.lowered[key], None)
        self.lowered.clear()
        self._keep()

    def _keep(self):
        """The volumes before, kept while some are lowered: given back at the next start if the service stops now."""
        path = config.state_dir() / STATE
        try:
            if self.lowered:
                path.write_text(json.dumps({"device": self.device, "volumes": self.lowered}), encoding="utf-8")
            else:
                path.unlink(missing_ok=True)
        except OSError as e:
            log.warning("live: %s: %s", path, e)

    def _given_back_from_before(self):
        path = config.state_dir() / STATE
        try:
            kept = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if kept.get("device") != self.device:       # another headset: kept for when it is listened to again
            return
        if isinstance(kept.get("volumes"), dict):
            self.lowered = {str(k): float(v) for k, v in kept["volumes"].items()}
            log.warning("live: the volumes lowered by a listening that did not end are given back")
            self._safely(self._restore)
        path.unlink(missing_ok=True)
