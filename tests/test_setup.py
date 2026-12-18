"""What this machine has, the models advised for it, and what the settings have ready: machine.py, advice.py (the
choices of models.toml), setup.py. No machine is read and no address is asked for real: each test gives its own."""
import json
import sys
import threading
import time
from datetime import date

import pytest

from subtitles import advice, i18n, machine, setup
from subtitles.machine import Chip, Machine


def nvidia(mib: int) -> tuple[Chip, ...]:
    return (Chip("nvidia", "NVIDIA GeForce", mib),)


OURS = Machine("windows", "Core Ultra 9", 16, 32212, nvidia(8151) + (Chip("intel", "Intel(R) Arc(TM) 140T GPU", 0),), 190)


def chosen(m: Machine, use: str, **options) -> dict:
    return {c["role"]: c for c in advice.choose(m, use, **options)["choices"]}


# --- the machine ---
def test_the_cards_are_read_from_what_nvidia_smi_says():
    assert machine.nvidia("NVIDIA GeForce RTX 5070 Laptop GPU, 8151\nNVIDIA RTX A2000, 12282\n\nnot a line") == [
        Chip("nvidia", "NVIDIA GeForce RTX 5070 Laptop GPU", 8151), Chip("nvidia", "NVIDIA RTX A2000", 12282)]


def test_the_exact_memory_of_a_card_replaces_what_the_system_lists_of_it():
    listed = [Chip("nvidia", "NVIDIA GeForce", 4095), Chip("intel", "Intel Arc", 0)]       # Windows stops at 4 GB in one of its fields
    assert machine.merged(nvidia(8151) and list(nvidia(8151)), listed) == (Chip("nvidia", "NVIDIA GeForce", 8151), Chip("intel", "Intel Arc", 0))
    assert machine.merged([], listed) == tuple(listed)                                     # no nvidia-smi: what the system says


@pytest.mark.parametrize("name, kind", [("NVIDIA GeForce RTX 5070", "nvidia"), ("AMD Radeon RX 9070 XT", "amd"), ("Radeon Graphics", "amd"),
                                        ("Intel(R) Arc(TM) 140T GPU", "intel"), ("Apple M4 Pro", "apple"), ("Microsoft Basic Display", "")])
def test_a_chip_is_known_by_its_name(name, kind):
    assert machine.kind_of(name) == kind


def test_on_linux_the_name_of_a_chip_comes_from_the_list_of_devices_of_the_system(tmp_path):
    listed = tmp_path / "pci.ids"
    listed.write_text("# a comment\n10de  NVIDIA Corporation\n\t7d51  Not this one, another maker\n8086  Intel Corporation\n"
                      "\t7d51  Arrow Lake-P [Arc Pro 130T/140T]\n\t\t8086 7d51  A board of it\n\t7dd1  Arrow Lake-P [Intel Graphics]\n", encoding="utf-8")
    for card, vendor, device, memory in (("card0", "0x8086", "0x7d51", ""), ("card1", "0x1002", "0x7550", str(16 * 2**30)), ("card2", "0x1234", "0x1", "")):
        folder = tmp_path / "drm" / card / "device"
        folder.mkdir(parents=True)
        (folder / "vendor").write_text(vendor + "\n")
        (folder / "device").write_text(device + "\n")
        if memory:
            (folder / "mem_info_vram_total").write_text(memory)
    (tmp_path / "drm" / "card0-eDP-1").mkdir()                          # a screen, not a chip
    chips = machine._linux_chips(tmp_path / "drm", (tmp_path / "none", listed))
    assert chips == [Chip("intel", "Intel Arrow Lake-P [Arc Pro 130T/140T]", 0), Chip("amd", "AMD", 16384)]     # a device the list does not have: its maker
    assert machine._linux_chips(tmp_path / "drm", (tmp_path / "none",))[0] == Chip("intel", "Intel", 0)         # no list on this system
    assert machine.pci_name(listed.read_text(encoding="utf-8"), "0x8086", "0x7DD1") == "Arrow Lake-P [Intel Graphics]"
    # what it is for: a model advised on a family of chips (Cohere on Arc) is advised on Linux too
    with_name, without = (Machine("linux", "x", 8, 32000, (c,)) for c in (chips[0], Chip("intel", "Intel", 0)))
    assert chosen(with_name, "table")["transcription"]["chip"] == "intel" and chosen(without, "table")["transcription"]["chip"] == "cpu"


def test_this_machine_is_read_without_an_error():
    m = machine.read()
    assert m.system in ("windows", "linux", "macos") and m.cores > 0 and m.ram_mib > 0
    json.dumps(m.to_dict())


# --- the advice ---
def test_every_model_has_its_place_its_licence_and_a_known_level():
    known = advice.known()
    ids = [m["id"] for m in known["models"]]
    assert len(ids) == len(set(ids))
    roles = {r for rs in advice.ROLES.values() for r in rs}
    for m in known["models"]:
        assert m["role"] in roles and m["places"] and set(m["uses"]) <= set(advice.USES), m["id"]
        assert "licence" in m and m["engine"], m["id"]
        assert ("download_gb" in m) != (m["engine"] == "brick"), m["id"]             # its own weight, or what its brick brings: said once
        assert advice.download_gb(m) > 0 or m.get("online"), m["id"]
        for p in m["places"]:
            assert p["level"] in advice.LEVELS and p["chip"] in (*machine.KINDS, "cpu"), m["id"]


def test_our_machine_gets_what_was_measured_on_it():
    """8 GB of card, an Intel chip, 32 GB: the set found in December 2026, each model where it ran."""
    table = advice.choose(OURS, "table")
    got = {c["role"]: (c["model"], c["chip"]) for c in table["choices"]}
    assert got == {"translation": ("qwen4-iq2", "nvidia"), "speakers": ("nemotron-3-diarization", "nvidia"),
                   "voice": ("pocket-tts", "cpu"), "transcription": ("cohere-transcribe-2", "intel")}
    assert table["level"] == "measured" and table["vram_mib"] < table["total_mib"]
    assert chosen(OURS, "videos")["voice"]["model"] == "omnivoice"       # one step at a time: the card is free for the voice


def test_a_bigger_card_takes_the_voice_too_and_says_nobody_tried():
    m = Machine("windows", "x", 16, 32212, nvidia(12282))
    table = advice.choose(m, "table")
    assert {c["role"]: c["model"] for c in table["choices"]}["voice"] == "omnivoice"
    assert table["level"] == "computed"


def test_what_is_on_the_card_together_never_goes_over_it():
    for mib in (4096, 6144, 8188, 10240, 12282, 16376, 24564):
        for ram in (16000, 32212, 64000):
            for use in ("conversation", "table"):
                r = advice.choose(Machine("linux", "x", 16, ram, nvidia(mib)), use)
                assert r["vram_mib"] + advice.known()["reserve_mib"] <= mib, (mib, ram, use)


def test_without_a_card_the_translation_goes_online_and_the_rest_on_the_processor():
    m = Machine("linux", "x", 8, 16000)
    got = chosen(m, "conversation")
    assert (got["translation"]["model"], got["voice"]["model"], got["transcription"]["model"]) == ("claude", "pocket-tts", "parakeet-ultra")
    assert got["translation"]["online"] is True
    assert chosen(m, "conversation", offline=True)["translation"]["model"] == ""       # nothing local fits: said, not hidden
    assert chosen(m, "table")["speakers"]["model"] == ""                               # who speaks needs a card or many cores


def test_a_small_memory_does_not_get_the_models_that_fill_it():
    m = Machine("windows", "x", 12, 16200, nvidia(8188))
    assert chosen(m, "videos")["translation"]["model"] == "qwen4-iq2"                  # not Qwen3.6, which leaves no RAM
    assert advice.choose(m, "videos")["level"] == "published"


def test_a_commercial_use_leaves_out_the_voice_that_forbids_it():
    m = Machine("windows", "x", 16, 32212, nvidia(16376))
    assert chosen(m, "conversation")["voice"]["model"] == "omnivoice"
    assert chosen(m, "conversation", commercial=True)["voice"]["model"] == "pocket-tts"


def test_the_choice_says_when_it_is_old():
    checked = advice.known()["checked"]
    assert not advice.stale(checked) and advice.stale(date(checked.year + 1, checked.month, 1))


# --- what the settings have ---
def test_the_servers_found_are_the_ones_that_answer(monkeypatch):
    answers = {"http://127.0.0.1:8080/v1/models": {"data": [{"id": "qwen4"}, {"id": "other"}]}, "http://127.0.0.1:11434/v1/models": {}}
    monkeypatch.setattr(setup, "_answer", lambda url, timeout=1.5: answers.get(url))
    cfg = {"translators": [{"id": "local", "type": "openai", "url": "http://localhost:8080/"}], "transcriptions": []}
    found = {s["id"]: s for s in setup.servers(cfg)}
    assert set(found) == {"openai-8080", "ollama"}
    assert found["openai-8080"]["models"] == ["qwen4", "other"] and found["openai-8080"]["used"] is True
    assert found["ollama"]["used"] is False


def test_a_server_whose_role_the_settings_do_not_have_is_not_looked_for(monkeypatch):
    assert {s["role"] for s in advice.known()["servers"]} <= set(setup.ENGINES)
    monkeypatch.setitem(advice.known(), "servers", [*advice.known()["servers"],
                                                     {"id": "a-voice", "name": "A voice server", "role": "voice", "url": "http://127.0.0.1:9000", "probe": "/"}])
    monkeypatch.setattr(setup, "_answer", lambda url, timeout=1.5: {})
    assert "a-voice" not in [s["id"] for s in setup.servers({})] and len(setup.servers({})) == 4


def test_every_tab_is_looked_at_together_and_an_address_asked_once(monkeypatch):
    asked, lock = [], threading.Lock()

    def slow(url, timeout=1.5):                                          # a server of the network that is switched off
        with lock:
            asked.append(url)
        time.sleep(0.4)
        return None
    monkeypatch.setattr(setup, "_answer", slow)
    monkeypatch.setattr(setup.live_audio, "available", lambda: True)
    cfg = {"active_transcription": "t", "active_translator": "local", "transcriptions": [{"id": "t", "url": "http://192.0.2.9:8000"}],
           "translators": [{"id": "local", "type": "openai", "url": "http://192.0.2.9:8080"}]}
    start = time.time()
    tabs = setup.state(cfg)
    assert sorted(asked) == ["http://192.0.2.9:8000/health", "http://192.0.2.9:8080/v1/models"]     # four tabs, two addresses
    assert time.time() - start < 1.5 and not any(t["ready"] for t in tabs)                              # one wait, not one a tab
    asked.clear()
    monkeypatch.setattr(setup.machine, "read", lambda: OURS)
    setup.report({**cfg, "translators": [{"id": "local", "type": "openai", "url": "http://127.0.0.1:8080"}]})
    assert asked.count("http://127.0.0.1:8080/v1/models") == 1           # a server looked for and the engine of a tab: the same address


def test_a_tab_is_ready_when_all_it_cannot_do_without_is(monkeypatch):
    monkeypatch.setattr(setup, "_answer", lambda url, timeout=1.5: {} if ":8000" in url else None)
    monkeypatch.setattr(setup.live_audio, "available", lambda: True)
    cfg = {"active_transcription": "t", "active_translator": "none", "transcriptions": [{"id": "t", "url": "http://127.0.0.1:8000"}],
           "translators": [{"id": "none", "type": "none"}, {"id": "local", "type": "openai", "url": "http://127.0.0.1:8080"}],
           "dubbing": {"enabled": False}, "table": {"translator": "local"}}
    tabs = {t["tab"]: t for t in setup.state(cfg)}
    parts = {p["role"]: p for p in tabs["videos"]["parts"]}
    assert parts["transcription"]["ready"] and parts["translation"]["why"] == "setup.why.no_translation"
    assert tabs["videos"]["ready"] and not parts["voice"]["ready"] and parts["voice"]["optional"]    # subtitles in the language spoken
    talk = {p["role"]: p for p in tabs["conversation"]["parts"]}
    assert not tabs["conversation"]["ready"] and not talk["translation"]["ready"]      # a conversation is a translation
    table = {p["role"]: p for p in tabs["table"]["parts"]}
    assert table["translation"]["why"] == "setup.why.no_answer"                        # its own translator, which does not answer
    cfg["active_translator"] = "local"
    cfg["translators"][1]["command"] = [sys.executable]                                 # started when needed: ready
    assert {t["tab"]: t["ready"] for t in setup.state(cfg)} == {"videos": True, "conversation": True, "live": True, "table": True}
    cfg["translators"][1]["command"] = ["no-such-program-of-dl-sub-dub"]                # its program removed since
    assert {t["tab"]: t["ready"] for t in setup.state(cfg)} == {"videos": False, "conversation": False, "live": False, "table": False}

    monkeypatch.setattr(setup.live_audio, "available", lambda: False)                   # the sound of this computer not installed
    cfg["translators"][1]["command"] = [sys.executable]
    tabs = {t["tab"]: t for t in setup.state(cfg)}
    assert tabs["conversation"]["ready"] and "sound" not in [p["role"] for p in tabs["conversation"]["parts"]]   # the microphone of the browser
    assert [next(p["why"] for p in tabs[t]["parts"] if p["role"] == "sound") for t in ("live", "table")] == ["setup.why.no_sound", "setup.why.no_sound_table"]


@pytest.mark.parametrize("code", ["fr", "en"])
def test_the_report_is_written_in_each_language(monkeypatch, code):
    i18n.set_language(code)
    monkeypatch.setattr(setup, "_answer", lambda url, timeout=1.5: None)
    monkeypatch.setattr(setup.machine, "read", lambda: OURS)
    cfg = {"active_transcription": "t", "active_translator": "none", "transcriptions": [{"id": "t", "url": "http://127.0.0.1:8000"}],
           "translators": [{"id": "none", "type": "none"}]}
    r = setup.report(cfg)
    text = setup.text(r)
    assert "setup." not in text and "Qwen4-35B-A3B" in text and "8 " in text
    assert {"fr": "24,5 Go à télécharger", "en": "24.5 GB to download"}[code] in text     # what the model advised weighs, before it is fetched
    json.dumps(r)


@pytest.mark.parametrize("code, word", [("fr", "installe un petit modèle (pocket-tts"), ("en", "install a small model (pocket-tts")])
def test_the_help_of_the_command_says_what_each_option_does(monkeypatch, tmp_path, capsys, code, word):
    monkeypatch.setattr(setup.config, "USER_FILE", tmp_path / "config.json")
    (tmp_path / "config.json").write_text(json.dumps({"ui_language": code}), encoding="utf-8")
    with pytest.raises(SystemExit):
        setup.main(["--help"])
    out = " ".join(capsys.readouterr().out.split())
    assert word in out and "cli.setup" not in out
    for option in ("--json", "--commercial", "--offline", "--measure", "--install", "--yes"):
        assert option in out


def test_a_number_and_a_memory_are_written_one_way():
    i18n.set_language("fr")
    assert (i18n.number(0.35, 2), i18n.number(3.0), i18n.number(24.5), i18n.number(3.96)) == ("0,35", "3", "24,5", "4")
    assert (i18n.gb(4300), i18n.gb(8151), i18n.gb(8192), i18n.gb(32212)) == ("4,2", "8", "8", "31")
    i18n.set_language("en")
    assert i18n.gb(5800) == "5.7"
