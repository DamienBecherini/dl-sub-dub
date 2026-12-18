"""What this machine has to run models on: processor, memory, graphics chips and their own memory, free disk. Read only,
from the system (the registry on Windows, /sys and /proc on Linux, sysctl on macOS) and nvidia-smi; nothing installed,
nothing sent. `read()` → Machine; what could not be read is 0 or "", never guessed.

The name of a chip matters: models.toml advises some models on a family of chips only (`name = "arc"`). Windows and
nvidia-smi give it. Linux gives two numbers, the maker and the device: the name is looked up in the list of devices
the system has (pci.ids, the one `lspci` reads); without that list, the chip keeps the name of its maker alone."""
import json
import os
import platform
import re
import shutil
import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import programs

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
KINDS = ("nvidia", "amd", "intel", "apple")
MAC_SHARE = 0.66                        # of the memory of an Apple chip, what its graphics may take (macOS's own limit, about)
_DISPLAY_CLASS = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
_PCI = {"0x10de": "nvidia", "0x1002": "amd", "0x8086": "intel"}
_PCI_MAKERS = {"nvidia": "NVIDIA", "amd": "AMD", "intel": "Intel"}
_PCI_NAMES = (Path("/usr/share/hwdata/pci.ids"), Path("/usr/share/misc/pci.ids"))     # Fedora and others; Debian, Ubuntu


@dataclass(frozen=True)
class Chip:
    kind: str                           # one of KINDS
    name: str
    vram_mib: int = 0                   # its own memory; 0: none (an integrated chip takes the RAM), or not read


@dataclass(frozen=True)
class Machine:
    system: str                         # "windows", "linux", "macos"
    processor: str = ""
    cores: int = 0
    ram_mib: int = 0
    chips: tuple[Chip, ...] = field(default=())
    disk_free_gb: int = 0

    def chip(self, *kinds: str) -> Chip | None:
        """The best chip of these kinds: the one with the most memory of its own."""
        return max((c for c in self.chips if c.kind in kinds), key=lambda c: c.vram_mib, default=None)

    def to_dict(self) -> dict:
        return asdict(self)


def _run(*command: str) -> str:
    program = programs.which(command[0])
    if not program:
        return ""
    try:
        return subprocess.run([program, *command[1:]], capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=15, creationflags=NO_WINDOW).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def kind_of(name: str) -> str:
    n = name.lower()
    return next((k for k, words in (("nvidia", ("nvidia", "geforce", "quadro")), ("amd", ("amd", "radeon")), ("intel", ("intel",)),
                                    ("apple", ("apple",))) if any(w in n for w in words)), "")


def nvidia(text: str) -> list[Chip]:
    """The lines of nvidia-smi ("name, MiB")."""
    out = []
    for line in text.splitlines():
        name, _, mib = line.rpartition(",")
        if name.strip() and mib.strip().isdigit():
            out.append(Chip("nvidia", name.strip(), int(mib)))
    return out


def merged(cards: list[Chip], listed: list[Chip]) -> tuple[Chip, ...]:
    """nvidia-smi says the memory of the NVIDIA cards exactly: it replaces what the system lists of them."""
    return tuple(cards + [c for c in listed if not (cards and c.kind == "nvidia")])


def _windows_chips() -> list[Chip]:
    import winreg
    out = []
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _DISPLAY_CLASS) as root:
        for i in range(winreg.QueryInfoKey(root)[0]):
            name = winreg.EnumKey(root, i)
            if not name.isdigit():
                continue
            try:
                with winreg.OpenKey(root, name) as k:
                    label = str(winreg.QueryValueEx(k, "DriverDesc")[0])
                    try:
                        memory = int(winreg.QueryValueEx(k, "HardwareInformation.qwMemorySize")[0])
                    except (OSError, TypeError, ValueError):
                        memory = 0
            except OSError:
                continue
            if kind_of(label) and label not in [c.name for c in out]:
                mib = memory // 2**20
                out.append(Chip(kind_of(label), label, mib if mib >= 1024 else 0))     # an integrated chip says 128 MiB or so
    return out


def pci_name(listed: str, vendor: str, device: str) -> str:
    """The name of a device in the text of pci.ids, "" when it is not there. A maker is a line "8086  Intel Corporation",
    its devices the lines under it after one tab: "\t7d51  Arrow Lake-P [Arc Pro 130T/140T]". `vendor` and `device`
    as /sys writes them ("0x8086")."""
    vendor, device = (x.lower().removeprefix("0x") for x in (vendor, device))
    inside = False
    for line in listed.splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        if not line.startswith("\t"):
            inside = line.split(None, 1)[0].lower() == vendor
        elif inside and not line.startswith("\t\t"):
            ident, _, name = line.strip().partition("  ")
            if ident.lower() == device:
                return name.strip()
    return ""


def _linux_chips(sys_drm: Path = Path("/sys/class/drm"), names: tuple[Path, ...] = _PCI_NAMES) -> list[Chip]:
    listed = next((f.read_text(encoding="utf-8", errors="replace") for f in names if f.is_file()), "")
    out = []
    for card in sorted(sys_drm.glob("card[0-9]")):
        try:
            vendor = (card / "device/vendor").read_text().strip()
            kind = _PCI.get(vendor, "")
        except OSError:
            continue
        try:
            name = pci_name(listed, vendor, (card / "device/device").read_text().strip())
        except OSError:
            name = ""
        try:
            mib = int((card / "device/mem_info_vram_total").read_text()) // 2**20
        except (OSError, ValueError):
            mib = 0
        if kind:
            out.append(Chip(kind, f"{_PCI_MAKERS[kind]} {name}".strip(), mib if mib >= 1024 else 0))
    return out


def _windows_processor() -> str:
    import winreg
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
        return str(winreg.QueryValueEx(k, "ProcessorNameString")[0]).strip()


def _windows_ram() -> int:
    import ctypes

    class Status(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
            (n, ctypes.c_ulonglong) for n in ("total", "free", "page_total", "page_free", "virtual", "virtual_free", "extended")]
    s = Status()
    s.length = ctypes.sizeof(s)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
    return s.total // 2**20


def _linux_processor() -> str:
    m = re.search(r"^model name\s*:\s*(.+)$", Path("/proc/cpuinfo").read_text(errors="replace"), re.M)
    return m.group(1).strip() if m else ""


def _mac() -> tuple[str, int, list[Chip]]:
    name = _run("sysctl", "-n", "machdep.cpu.brand_string").strip()
    ram = int(_run("sysctl", "-n", "hw.memsize").strip() or 0) // 2**20
    return name, ram, [Chip("apple", name, round(ram * MAC_SHARE))] if name.startswith("Apple") else []


def _try(f, default):
    try:
        return f()
    except Exception:                   # noqa: BLE001 (what cannot be read is left out)
        return default


def read(folder: Path | None = None) -> Machine:
    """This machine; `folder`: the disk looked at (the user's folder by default)."""
    system = {"Windows": "windows", "Darwin": "macos"}.get(platform.system(), "linux")
    cards = nvidia(_run("nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"))
    if system == "windows":
        processor, ram, listed = _try(_windows_processor, ""), _try(_windows_ram, 0), _try(_windows_chips, [])
    elif system == "macos":
        processor, ram, listed = _try(_mac, ("", 0, []))
    else:
        processor, listed = _try(_linux_processor, ""), _try(_linux_chips, [])
        ram = _try(lambda: os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") // 2**20, 0)
    free = _try(lambda: shutil.disk_usage(folder or Path.home()).free // 10**9, 0)
    return Machine(system, processor, os.cpu_count() or 0, ram, merged(cards, listed), free)


if __name__ == "__main__":
    print(json.dumps(read().to_dict(), ensure_ascii=False, indent=1))
