"""Automatic subtitles for a video (YouTube or file): self-hosted transcription, then translation."""
import os

__version__ = "0.4.0"

if os.name == "nt":
    # Windows looks for a program in the current folder before the PATH: never here, nor in what is started from
    # here (programs.py).
    os.environ.setdefault("NoDefaultCurrentDirectoryInExePath", "1")
