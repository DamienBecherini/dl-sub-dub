"""Which models for this machine, for each use (the videos, a conversation or a video call, a table): the choices that
cost us days of trials, kept as data (models.toml) so that nobody has to find them again.

For each use, the roles are filled in the order that decides for the others: the translation first (a local one takes
most of the card), then who speaks, the voice with what is left, the transcription last (it can go on another chip).
Each role takes the first model, by its rank for that use, that has a place here: its chip, its memory on the card beside
what is already there, the RAM of the machine. The videos work one step at a time, the card freed between two: nothing is
beside anything there.

A choice is advice, never a gate. `level` says what it is worth: "measured" (run by us on such a machine), "published"
(by the author of the model or of its engine) or "computed" (it should fit, nobody tried on such a machine)."""
import tomllib
from datetime import date
from functools import lru_cache
from pathlib import Path

from .machine import Machine

FILE = Path(__file__).resolve().parent / "models.toml"
USES = ("videos", "conversation", "table")
ROLES = {"videos": ("translation", "voice", "transcription"), "conversation": ("translation", "voice", "transcription"),
         "table": ("translation", "speakers", "voice", "transcription")}
ONE_AT_A_TIME = ("videos",)
LEVELS = ("measured", "published", "computed")              # from the surest to the least
STALE_DAYS = 120


@lru_cache(maxsize=1)
def known() -> dict:
    with open(FILE, "rb") as f:
        return tomllib.load(f)


def model(ident: str) -> dict:
    return next(m for m in known()["models"] if m["id"] == ident)


def download_gb(m: dict) -> float:
    """What this model makes one download: the weight of its files, or for one this tool installs, what its brick
    brings (without torch, which comes once for all of them)."""
    b = next((b for b in known()["bricks"] if b["id"] == m["id"]), None)
    if b is None:
        return m.get("download_gb", 0)
    return round(b.get("packages_gb", 0) + sum(x["gb"] for x in (*b.get("hub", []), *b.get("files", []), *b.get("extras", []))), 1)


def stale(today: date | None = None) -> bool:
    """The choice of models was looked at long ago: newer ones are worth a search."""
    return ((today or date.today()) - known()["checked"]).days > STALE_DAYS


def _fits(place: dict, machine: Machine, use: str, taken_mib: int) -> bool:
    if use not in place.get("only", (use,)) or machine.cores < place.get("cores", 0):
        return False
    if machine.ram_mib < place.get("ram_gib", 0) * 1000:              # "32 GB" is read as 31 to 32 GiB, less what the system keeps
        return False
    if place["chip"] == "cpu":
        return True
    chip = machine.chip(place["chip"])
    if chip is None or place.get("name", "") not in chip.name.lower() or chip.vram_mib < place.get("total_mib", 0):
        return False
    need = place.get("vram_mib", 0)
    spared = known()["reserve_mib"] + (known()["margin_mib"] if taken_mib else 0)
    return not need or chip.vram_mib >= need + taken_mib + spared


def _place(m: dict, machine: Machine, use: str, taken: dict) -> dict | None:
    return next((p for p in m["places"] if _fits(p, machine, use, taken.get(p["chip"], 0))), None)


def _like_ours(machine: Machine) -> bool:
    ours, card = known()["measured_on"], machine.chip("nvidia")
    low, high = ours["vram_mib"]
    return bool(card and low <= card.vram_mib <= high and machine.ram_mib >= ours["ram_mib"] and machine.system == ours["system"])


def choose(machine: Machine, use: str, commercial: bool = False, offline: bool = False) -> dict:
    """{use, level, choices: [{role, model, name, engine, chip, vram_mib, download_gb, level, slow, online, others}],
    vram_mib, total_mib}. `commercial`: no model whose licence forbids it; `offline`: nothing that needs the internet.
    A role nothing can fill is a choice without a model (model "")."""
    taken: dict[str, int] = {}
    choices = []
    for role in ROLES[use]:
        ranked = sorted((m for m in known()["models"] if m["role"] == role and use in m["uses"]
                         and not (commercial and m.get("commercial") is False) and not (offline and m.get("online"))),
                        key=lambda m: m["uses"][use])
        possible = [(m, p) for m in ranked if (p := _place(m, machine, use, taken))]
        possible.sort(key=lambda found: found[1].get("slow", False))      # a place said slow: after every model that is not, whatever its rank
        if not possible:
            choices.append({"role": role, "model": "", "name": "", "engine": "", "chip": "", "vram_mib": 0, "download_gb": 0,
                            "level": "computed", "slow": False, "online": False, "others": []})
            continue
        m, place = possible[0]
        need = place.get("vram_mib", 0)
        if use not in ONE_AT_A_TIME:
            taken[place["chip"]] = taken.get(place["chip"], 0) + need
        choices.append({"role": role, "model": m["id"], "name": m["name"], "engine": m["engine"], "chip": place["chip"], "vram_mib": need,
                        "download_gb": download_gb(m), "level": place["level"], "slow": place.get("slow", False), "online": m.get("online", False),
                        "others": [o["id"] for o, _ in possible[1:]]})
    worst = max((LEVELS.index(c["level"]) for c in choices), default=0)
    on_the_card = [c for c in choices if c["vram_mib"]]
    if LEVELS[worst] == "measured" and not _like_ours(machine):
        worst = LEVELS.index("computed")                              # measured, but on another machine than this one
    card = machine.chip("nvidia", "amd", "apple")
    total = sum(c["vram_mib"] for c in on_the_card) if use not in ONE_AT_A_TIME else max((c["vram_mib"] for c in on_the_card), default=0)
    return {"use": use, "level": LEVELS[worst], "choices": choices, "vram_mib": total, "total_mib": card.vram_mib if card else 0}


def for_machine(machine: Machine, commercial: bool = False, offline: bool = False) -> dict:
    return {"checked": known()["checked"].isoformat(), "stale": stale(),
            "uses": [choose(machine, use, commercial, offline) for use in USES]}
