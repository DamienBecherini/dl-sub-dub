"""Where a program is (ffmpeg, yt-dlp, nvidia-smi, wsl…): in the PATH, never in the current folder.

Windows looks in the current folder before the PATH: started from a folder of downloaded videos, the service would run
a file named ffmpeg.exe found there in place of the real one. Two locks:
- NoDefaultCurrentDirectoryInExePath, set when the package is imported (subtitles/__init__.py): Windows then leaves the
  current folder out for a program started by its bare name, here and in every program started from here, and
  shutil.which obeys it too;
- which(), which leaves the current folder out even when the variable was taken out of the environment.
"""
import os
import shutil
import sys

VARIABLE = "NoDefaultCurrentDirectoryInExePath"


def which(name: str) -> str | None:
    """shutil.which, without the current folder: a name alone is looked for in the folders of the PATH."""
    found = shutil.which(name)
    if not found or os.path.isabs(found) or os.path.dirname(name) or sys.platform != "win32":
        return found
    endings = [e for e in os.environ.get("PATHEXT", ".COM;.EXE;.BAT;.CMD").split(os.pathsep) if e]
    if os.path.splitext(name)[1]:
        endings.insert(0, "")              # "ffmpeg.exe": as written first
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        for ending in endings if os.path.isabs(folder) else ():
            path = os.path.join(folder, name + ending)
            if os.path.isfile(path):
                return path
    return None
