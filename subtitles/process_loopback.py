"""The sound of the computer without that of this program: the process loopback of Windows (WASAPI, Windows 10
version 2004 or later), through comtypes (`.[live]`, with pycaw). The others' translated voice we play into the
headset is then never in what is listened to as theirs, whatever the effects of the headset's driver do to it (its
audio enhancements changed it so that it could not be found and subtracted: said again and again, 28/11/2026).

Measured on 28/11/2026 with the audio enhancements of the headset on: a video playing, a French sentence played by
this program over it; listened to without us, the video was transcribed whole and the sentence was not in it (it
looked like what came at 0.12, nothing; at 0.36 in the loopback of the output, the video under it lost).

Self-contained (nothing of the tool in it) and small, so that it can become a library of its own. It listens to every
program but this one (and its children), whatever output they play into; only the default output is listened to this
way by the tool (web/live.py)."""
import ctypes
import os
import sys
import threading
import time
from collections import deque

VIRTUAL_AUDIO_DEVICE_PROCESS_LOOPBACK = "VAD\\Process_Loopback"     # Windows' name, as it writes it
_ACTIVATION_PROCESS_LOOPBACK = 1
_EXCLUDE_TARGET_PROCESS_TREE = 1
_STREAMFLAGS = 0x00020000 | 0x00040000 | 0x80000000 | 0x08000000     # loopback, event, PCM converted, its resampler
_BUFFERFLAGS_SILENT = 0x2
_VT_BLOB = 65


def possible() -> bool:
    """Windows 10 version 2004 (build 19041) or later, with comtypes."""
    if sys.platform != "win32" or sys.getwindowsversion().build < 19041:
        return False
    try:
        import comtypes  # noqa: F401
        return True
    except Exception:                      # noqa: BLE001 (ImportError, or a library that does not load)
        return False


def _interfaces():
    """The COM interfaces and structures, defined once (comtypes imported on Windows only)."""
    global _defs
    if _defs:
        return _defs
    from ctypes import POINTER, Structure, c_ubyte, c_uint32, c_uint64, c_ulong, c_ushort, c_void_p
    from ctypes.wintypes import DWORD

    import comtypes
    from comtypes import COMMETHOD, GUID, HRESULT, IUnknown
    from pycaw.api.audioclient import IAudioClient
    from pycaw.api.audioclient.depend import WAVEFORMATEX

    class IActivateAudioInterfaceAsyncOperation(IUnknown):
        _iid_ = GUID("{72A22D78-CDE4-431D-B8CC-843A71199B6D}")
        _methods_ = [COMMETHOD([], HRESULT, "GetActivateResult", (["out"], POINTER(HRESULT), "activateResult"),
                               (["out"], POINTER(POINTER(IUnknown)), "activatedInterface"))]

    class IActivateAudioInterfaceCompletionHandler(IUnknown):
        _iid_ = GUID("{41D949AB-9862-444A-80F6-C261334DA5EB}")
        _methods_ = [COMMETHOD([], HRESULT, "ActivateCompleted",
                               (["in"], POINTER(IActivateAudioInterfaceAsyncOperation), "activateOperation"))]

    class IAgileObject(IUnknown):             # called back from any thread
        _iid_ = GUID("{94EA2B94-E9CC-49E0-C0FF-EE64CA8F5B90}")
        _methods_ = []

    class IAudioCaptureClient(IUnknown):
        _iid_ = GUID("{C8ADBD64-E71E-48A0-A4DE-185C395CD317}")
        _methods_ = [
            COMMETHOD([], HRESULT, "GetBuffer", (["out"], POINTER(POINTER(c_ubyte)), "ppData"),
                      (["out"], POINTER(c_uint32), "pNumFramesToRead"), (["out"], POINTER(DWORD), "pdwFlags"),
                      (["out"], POINTER(c_uint64), "pu64DevicePosition"), (["out"], POINTER(c_uint64), "pu64QPCPosition")),
            COMMETHOD([], HRESULT, "ReleaseBuffer", (["in"], c_uint32, "NumFramesRead")),
            COMMETHOD([], HRESULT, "GetNextPacketSize", (["out"], POINTER(c_uint32), "pNumFramesInNextPacket")),
        ]

    class LoopbackParams(Structure):          # AUDIOCLIENT_ACTIVATION_PARAMS
        _fields_ = [("ActivationType", ctypes.c_int), ("TargetProcessId", DWORD), ("ProcessLoopbackMode", ctypes.c_int)]

    class Blob(Structure):
        _fields_ = [("cbSize", c_ulong), ("pBlobData", c_void_p)]

    class PropVariant(Structure):
        _fields_ = [("vt", c_ushort), ("r1", c_ushort), ("r2", c_ushort), ("r3", c_ushort), ("blob", Blob)]

    class Done(comtypes.COMObject):
        _com_interfaces_ = [IActivateAudioInterfaceCompletionHandler, IAgileObject]

        def __init__(self):
            super().__init__()
            self.event = threading.Event()

        def ActivateCompleted(self, operation):      # noqa: N802 (Windows' name)
            self.event.set()
            return 0

    activate = ctypes.WinDLL("Mmdevapi").ActivateAudioInterfaceAsync
    activate.restype = HRESULT
    activate.argtypes = [ctypes.c_wchar_p, POINTER(GUID), POINTER(PropVariant),
                         POINTER(IActivateAudioInterfaceCompletionHandler),
                         POINTER(POINTER(IActivateAudioInterfaceAsyncOperation))]
    _defs = dict(GUID=GUID, POINTER=POINTER, IAudioClient=IAudioClient, WAVEFORMATEX=WAVEFORMATEX,
                 Operation=IActivateAudioInterfaceAsyncOperation, Handler=IActivateAudioInterfaceCompletionHandler,
                 IAudioCaptureClient=IAudioCaptureClient, LoopbackParams=LoopbackParams, Blob=Blob,
                 PropVariant=PropVariant, Done=Done, activate=activate)
    return _defs


_defs: dict = {}


class Recorder:
    """All the sound of the computer but that of process `pid` (this one by default) and its children, mono, 16-bit,
    at `samplerate`, as SoundCard's recorders give it: `record(numframes)` → float32 (numframes, 1). Started on enter,
    stopped on exit; the thread that enters it must have COM initialised (multithreaded)."""

    def __init__(self, samplerate: int, pid: int | None = None, buffer_s: float = 0.2):
        self.rate, self.pid, self.buffer_s = samplerate, pid or os.getpid(), buffer_s
        self.waiting: deque = deque()
        self.have = 0
        self.client = self.capture = self.event = None

    def __enter__(self):
        d = _interfaces()
        byref = ctypes.byref
        params = d["LoopbackParams"](_ACTIVATION_PROCESS_LOOPBACK, self.pid, _EXCLUDE_TARGET_PROCESS_TREE)
        prop = d["PropVariant"](_VT_BLOB, 0, 0, 0, d["Blob"](ctypes.sizeof(params), ctypes.cast(byref(params), ctypes.c_void_p)))
        done = d["Done"]()
        op = d["POINTER"](d["Operation"])()
        iid = d["GUID"](str(d["IAudioClient"]._iid_))
        d["activate"](VIRTUAL_AUDIO_DEVICE_PROCESS_LOOPBACK, byref(iid), byref(prop), done.QueryInterface(d["Handler"]),
                      byref(op))
        if not done.event.wait(5):
            raise OSError("the process loopback of Windows did not answer")
        hr, unknown = op.GetActivateResult()
        if hr != 0:
            raise OSError(f"the process loopback of Windows refused: 0x{hr & 0xFFFFFFFF:08X}")
        self.client = unknown.QueryInterface(d["IAudioClient"])
        fmt = d["WAVEFORMATEX"](1, 1, self.rate, self.rate * 2, 2, 16, 0)        # PCM, mono, 16-bit
        self.client.Initialize(0, _STREAMFLAGS, round(self.buffer_s * 10_000_000), 0, byref(fmt), None)
        self.event = ctypes.windll.kernel32.CreateEventW(None, False, False, None)
        self.client.SetEventHandle(self.event)
        self.capture = self.client.GetService(byref(d["GUID"](str(d["IAudioCaptureClient"]._iid_)))).QueryInterface(
            d["IAudioCaptureClient"])
        self.client.Start()
        return self

    def __exit__(self, *exc):
        try:
            self.client.Stop()
        finally:
            ctypes.windll.kernel32.CloseHandle(self.event)
        return False

    def _take(self):
        import numpy as np
        while self.capture.GetNextPacketSize() > 0:
            data, frames, flags, _, _ = self.capture.GetBuffer()
            if flags & _BUFFERFLAGS_SILENT:
                block = np.zeros(frames, dtype=np.float32)
            else:
                block = np.frombuffer(ctypes.string_at(data, frames * 2), dtype="<i2").astype(np.float32) / 32768
            self.capture.ReleaseBuffer(frames)
            self.waiting.append(block)
            self.have += frames

    def record(self, numframes: int):
        """The next `numframes`, waiting for them; when nothing plays Windows gives nothing: silence then, at the pace
        of the clock (what the listening of an output gives too)."""
        import numpy as np
        due = time.time() + numframes / self.rate
        while self.have < numframes:
            self._take()
            if self.have >= numframes:
                break
            left = due - time.time()
            if left <= -0.1:                            # nothing for 0.1 s more than the block: silence
                self.waiting.append(np.zeros(numframes - self.have, dtype=np.float32))
                self.have = numframes
                break
            ctypes.windll.kernel32.WaitForSingleObject(self.event, max(1, int(max(left, 0.005) * 1000)))
        parts, need = [], numframes
        while need:
            block = self.waiting.popleft()
            if block.size > need:
                self.waiting.appendleft(block[need:])
                block = block[:need]
            parts.append(block)
            need -= block.size
        self.have -= numframes
        return np.concatenate(parts).reshape(-1, 1)


class Source:
    """What SoundCard's `get_microphone(...)` gives (`recorder(samplerate, channels, blocksize)`), for live_audio.Capture."""

    def recorder(self, samplerate: int, channels: int = 1, blocksize: int | None = None):
        return Recorder(samplerate)
