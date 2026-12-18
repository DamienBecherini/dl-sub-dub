"""What is locked beyond the protections of the routes: a program is never taken from the current folder, what is
downloaded later is a fixed version, an installation brings the versions it was tried with, and the container opens
its port to this machine alone. (A sound sent to the
service: test_conversation.py; the language asked for: test_full_review.py; a body said to be JSON:
test_server_routes.py.)"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import subtitles
from subtitles import advice, bricks, dubbing_worker, programs

ROOT = Path(subtitles.__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "subtitles"))      # the workers are programs of their own: they import their neighbour by its name
import voice_worker  # noqa: E402

REVISION = re.compile(r"[0-9a-f]{40}")


# --- a program is looked for in the PATH, never in the current folder ---

def test_windows_is_told_to_leave_the_current_folder_out():
    """Set when the package is imported, for this program and those it starts (wsl, ffmpeg, yt-dlp by their name)."""
    assert os.environ.get(programs.VARIABLE) == "1" or os.name != "nt"


@pytest.mark.skipif(sys.platform != "win32", reason="the current folder comes first on Windows only")
def test_a_program_of_the_current_folder_is_not_taken(tmp_path, monkeypatch):
    """A folder of downloaded videos that holds a file named like a program we start: not found, with or without the
    variable, and not run by its name."""
    name = "dsd-not-in-the-path"
    shutil.copyfile(Path(os.environ["SystemRoot"]) / "System32" / "hostname.exe", tmp_path / f"{name}.exe")
    monkeypatch.chdir(tmp_path)
    assert programs.which(name) is None
    with pytest.raises(OSError):
        subprocess.run([name], capture_output=True)
    monkeypatch.delenv(programs.VARIABLE)                    # without it, shutil.which looks in the current folder first
    assert shutil.which(name) and programs.which(name) is None
    shutil.copyfile(tmp_path / f"{name}.exe", tmp_path / "hostname.exe")          # one named like a real one
    real = Path(programs.which("hostname"))
    assert shutil.which("hostname").startswith(".") and real.is_absolute() and real.parent != tmp_path      # the real one is still found
    assert programs.which(str(tmp_path / f"{name}.exe"))     # a full path is what was asked for


def test_no_module_looks_for_a_program_by_itself():
    found = [f.name for f in (ROOT / "subtitles").rglob("*.py") if f.name != "programs.py" and "shutil.which" in f.read_text(encoding="utf-8")]
    assert not found, found


# --- what is downloaded later is a fixed version ---

def test_what_a_voice_downloads_at_its_first_use_is_a_fixed_version():
    assert REVISION.fullmatch(dubbing_worker.SPEAKER_REVISION)
    source = Path(dubbing_worker.__file__).read_text(encoding="utf-8")
    assert source.count("from_pretrained(SPEAKER_MODEL, revision=SPEAKER_REVISION)") == 2 and "from_pretrained(SPEAKER_MODEL)" not in source
    address, _, revision = voice_worker.POCKET_VOICES.format(voice=voice_worker.POCKET_NEUTRAL).rpartition("@")
    assert address == "hf://kyutai/tts-voices/alba-mackenna/casual.wav" and REVISION.fullmatch(revision)


def test_the_container_installs_the_versions_of_the_installer():
    """docker/Dockerfile installs the voice by itself (no installer in a container): the same versions as models.toml."""
    text = (ROOT / "docker" / "Dockerfile").read_text(encoding="utf-8")
    known = advice.known()
    brick = next(b for b in known["bricks"] if b["id"] == "pocket-tts")
    torch = next(p for p in known["environment"]["torch"] if p.startswith("torch=="))
    for package in (torch, *brick["packages"]):
        assert re.search(rf"pip install [^\n]*{re.escape(package)}(\s|;)", text), package
    assert not re.findall(r"pip install (?:--[\w-]+ )*(?:torch|pocket-tts|soundfile|num2words)(?:\s|$)", text)      # none without its version


# --- an installation brings what it was tried with ---

def _tried() -> dict:
    """models-constraints.txt → {package: version}; one `name==version` a line, a package once."""
    lines = [line for line in bricks.CONSTRAINTS.read_text(encoding="utf-8").splitlines() if line and not line.startswith("#")]
    pairs = [line.split("==") for line in lines]
    assert all(len(p) == 2 and re.fullmatch(r"[a-z0-9-]+", p[0]) and re.fullmatch(r"[\w.]+", p[1]) for p in pairs)
    assert len({name for name, _ in pairs}) == len(pairs)
    return dict(pairs)


def test_every_pip_of_an_installation_is_given_the_versions_it_was_tried_with(monkeypatch):
    """Pocket TTS asks for tokenizers without a version: installed the day tokenizers 1.0 was out, it did not start."""
    done = []
    monkeypatch.setattr(bricks, "_process", lambda command, log, cancelled: done.append(command))
    bricks._pip({"args": ["pocket-tts==4.0.1"]}, Path("env/python"), print, lambda: False)
    assert done[0][done[0].index("-c") + 1] == str(bricks.CONSTRAINTS) and done[0][-1] == "pocket-tts==4.0.1"
    assert bricks.CONSTRAINTS.is_file() and "tokenizers" in _tried()
    assert '"models-constraints.txt"' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")       # it travels with the package


def test_the_versions_tried_are_those_of_the_models_and_leave_torch_to_the_machine():
    known, tried = advice.known(), _tried()
    for package in {p for b in known["bricks"] for p in b["packages"]}:
        name, _, version = package.partition("==")
        assert name in tried and version in ("", tried[name]), package       # named without a version: the one of the file
    assert not {"torch", "torchaudio"} & set(tried)                # their build depends on the machine: models.toml, [environment]
    assert not [n for n in tried if n.startswith(("nvidia-", "cuda-"))]      # torch asks for these itself, each at one version


def test_the_container_and_the_commands_by_hand_take_the_same_versions():
    docker = (ROOT / "docker" / "Dockerfile").read_text(encoding="utf-8")
    assert "COPY subtitles/models-constraints.txt /tmp/models-constraints.txt" in docker
    assert all(" -c /tmp/models-constraints.txt " in line for line in docker.splitlines() if "pip install" in line and "==" in line)
    for page in ("README.md", "README.fr.md", "docs/phone.md", "docs/phone.fr.md"):
        lines = (ROOT / page).read_text(encoding="utf-8").splitlines()
        asked = [line for line in lines if line.startswith(("~", ".")) and re.search(r"pip install .*(pocket-tts|omnivoice|torch==)", line)]
        assert asked and all(" -c subtitles/models-constraints.txt " in line for line in asked), page


# --- the container behind a proxy ---

def test_the_container_behind_a_proxy_opens_its_port_to_this_machine_alone():
    compose = (ROOT / "docker" / "compose.proxy.yaml").read_text(encoding="utf-8")
    assert '"${CONVERSATION_BIND:-127.0.0.1}:${CONVERSATION_PORT:-4420}:4420"' in compose and "0.0.0.0" not in compose
    env = (ROOT / "docker" / ".env.example").read_text(encoding="utf-8")
    assert "\nCONVERSATION_BIND=127.0.0.1\n" in env.replace("\r\n", "\n")
    assert "CONVERSATION_BIND" in (ROOT / "docker" / "README.md").read_text(encoding="utf-8")
