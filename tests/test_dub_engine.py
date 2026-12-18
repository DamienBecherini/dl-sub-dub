"""The voice engine that dubs a project is chosen for it, from the engines of Settings › Voice that can dub: by default
the one of the settings. The project sees the settings through it (its [dubbing] table), down to the dubbing program
and the graphics card it needs or not."""
import json

from page_site import opened
from subtitles import config, dubbing, gpu, voices
from subtitles.project import Stage
from subtitles.project.choices import normalized
from subtitles.project.settings import PROJECT_KEYS, defaults

OMNI = {"id": "omni", "type": "omnivoice", "name": "OmniVoice", "command": ["python"], "model": "k2-fsa/OmniVoice"}
POCKET = {"id": "pocket", "type": "pocket", "name": "Pocket TTS", "command": ["wsl", "--", "/env/bin/python"], "wsl": True}


def settings(**dubbing_table) -> dict:
    cfg = {"voices": [OMNI, POCKET], "dubbing": {"engine": "omni", "gpu_sharing": "auto", **dubbing_table}}
    return voices.apply(cfg)


def test_a_project_sees_the_dubbing_through_its_own_engine():
    cfg = settings()
    assert cfg["dubbing"]["type"] == "omnivoice" and dubbing.on_card(cfg["dubbing"])
    seen = voices.with_dubbing(cfg, "pocket")
    d = seen["dubbing"]
    assert (d["type"], d["command"], d["wsl"], d["model"], d["engine"], d["gpu_sharing"]) == ("pocket", POCKET["command"], True, "", "pocket", "auto")
    assert dubbing.available(seen) and not dubbing.on_card(d) and gpu.sharing(seen) == "together"   # on the processor: no card to share
    assert dubbing.engine_label(d) == "Pocket TTS" and voices.roles(seen)["dubbing"] == "pocket"
    assert cfg["dubbing"]["type"] == "omnivoice"                                       # the settings themselves unchanged
    assert voices.with_dubbing(cfg, "") is cfg and voices.with_dubbing(cfg, "deleted") is cfg     # none, or gone: the settings'


def test_a_project_may_dub_when_the_settings_give_no_engine_to_the_dubbing():
    cfg = settings(engine="")
    assert not dubbing.available(cfg) and dubbing.available(voices.with_dubbing(cfg, "pocket"))


def test_the_choice_is_a_setting_of_the_project_only():
    assert defaults({})["dub_engine"] == "" and "dub_engine" in PROJECT_KEYS
    assert normalized({"dub_engine": "pocket"})["dub_engine"] == "pocket" and normalized({"dub_engine": ""})["dub_engine"] is None


def test_the_page_chooses_the_engine_of_a_project_and_the_dubbing_uses_it(page, studio, monkeypatch):
    video = studio.video()
    cfg = json.loads(config.USER_FILE.read_text(encoding="utf-8"))
    command = cfg["dubbing"]["command"]
    studio.settings(voices=[{**OMNI, "command": command}, {**POCKET, "command": command, "wsl": False}],
                    dubbing={**cfg["dubbing"], "enabled": True, "engine": "omni"})
    used = []
    made = dubbing.dub                                                  # the studio's: it makes a small sound
    monkeypatch.setattr(dubbing, "dub", lambda c, *a, **k: used.append(c["dubbing"]["type"]) or made(c, *a, **k))
    run = studio.project(video, stages=(Stage.SUBTITLES, Stage.DUBBING), stop="dubbing")
    opened(page, studio, run)
    page.locator(".ps-head").click()
    choice = page.get_by_label("Moteur du doublage")
    assert choice.locator("option").all_inner_texts() == ["Par défaut (OmniVoice)", "OmniVoice", "Pocket TTS"]
    page.get_by_text("Moteur : OmniVoice, 32 étapes de génération").wait_for()
    choice.select_option("pocket")
    page.get_by_text("Moteur : Pocket TTS, sur le processeur (sans carte graphique)").wait_for()
    assert run.options.get("dub_engine") == "pocket" and page.locator(".settings-section h2", has_text="Carte graphique").count() == 0
    page.locator(".run-main").click()
    page.locator(".nav-bar .chip.state-done").wait_for()
    assert used == ["pocket"] and studio.dubbed == [("Episode 1.mp4", "fr")]
    choice.select_option("")                                            # back to the settings'
    page.get_by_text("Moteur : OmniVoice, 32 étapes de génération").wait_for()
    assert "dub_engine" not in run.options
