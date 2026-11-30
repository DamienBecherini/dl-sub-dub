"""The order of the work: step by step (every video subtitled, then every video dubbed) or video by video (each video
dubbed right after its subtitles, then the next one; a video that waits for the user holds the next ones)."""
import pytest

from helpers import at
from subtitles.web import card
from subtitles.web import observed
from subtitles import config
from subtitles.project import Stage, StageState
from subtitles.states import TaskState
from subtitles.web import downloads
from subtitles.web.manager import Manager
from subtitles.web.tasks import TaskQueue

S = StageState


@pytest.fixture
def g(tmp_path, monkeypatch):
    cfg = {"output_dir": str(tmp_path / "out"), "youtube": {"command": ["yt-dlp"]}, "target_languages": ["fr"],
           "dubbing": {"enabled": True, "command": ["python"], "model": "k2-fsa/OmniVoice", "steps": 32}}
    monkeypatch.setattr(config, "load", lambda *_a, **_k: cfg)
    monkeypatch.setattr(downloads.DownloadJob, "start", lambda self: None)
    g = Manager(TaskQueue(history=[]), start=False)
    monkeypatch.setattr(observed, "measure_durations", lambda *_a: None)
    monkeypatch.setattr(card, "ready", lambda run, wait: True)
    return g


def project(g, tmp_path, order):
    videos = []
    for n in ("one", "two"):
        f = tmp_path / f"{n}.mp4"
        f.write_bytes(b"x")
        videos.append({"source": f.as_posix()})
    run = g.projects.create(tmp_path.as_posix(), videos, {}, "Order", [Stage.SUBTITLES, Stage.DUBBING], start=False)
    assert g.projects.set_project_settings(run.id, {"order": order, "pause": True})
    assert g.projects.start(run.id)
    return run


def subtitled(g, item):
    """The subtitles task of the item ends (translated)."""
    g.queue.get(item.stages[Stage.SUBTITLES].task).state = TaskState.DONE
    at(item, Stage.SUBTITLES, S.DONE)
    item.facts["translated"] = True


def test_video_by_video_dubs_each_one_before_the_next(g, tmp_path):
    run = project(g, tmp_path, "videos")
    one, two = run.project.items
    assert run.summary()["order"] == "videos"
    g.projects.feed()
    assert (one.state(Stage.SUBTITLES), two.state(Stage.SUBTITLES)) == (S.RUNNING, S.TODO)
    assert g.queue.get(one.stages[Stage.SUBTITLES].task).options["pause"] is True      # a paid model asks first here too
    subtitled(g, one)
    g.projects.feed()
    assert one.state(Stage.DUBBING) == S.RUNNING and two.state(Stage.SUBTITLES) == S.TODO
    g.queue.get(one.stages[Stage.DUBBING].task).state = TaskState.DONE
    at(one, Stage.DUBBING, S.DONE)
    g.projects.feed()
    assert two.state(Stage.SUBTITLES) == S.RUNNING


def test_video_by_video_a_video_that_waits_holds_the_next_ones(g, tmp_path):
    run = project(g, tmp_path, "videos")
    one, two = run.project.items
    g.projects.feed()
    t = g.queue.get(one.stages[Stage.SUBTITLES].task)
    t.state, t.waits = TaskState.PAUSED, "translation"          # its translation costs: it waits for the go-ahead
    g.projects.task_changed(t)
    g.projects.feed()
    assert run.state == "awaiting_translation" and two.state(Stage.SUBTITLES) == S.TODO and run.phase == 1
    assert g.projects.translate(run.id, None, None, None, {"spend_agreed": True})
    assert (run.state, run.phase, t.state, one.state(Stage.SUBTITLES)) == ("running", 1, TaskState.QUEUED, S.RUNNING)
    assert t.options["spend_agreed"] is True and run.options["spend_agreed"] is True       # not asked again in this project
    g.projects.feed()
    assert two.state(Stage.SUBTITLES) == S.TODO                 # one video at a time: the first one goes to its end
    subtitled(g, one)
    g.projects.feed()
    assert one.state(Stage.DUBBING) == S.RUNNING


def test_step_by_step_subtitles_every_video_first(g, tmp_path):
    run = project(g, tmp_path, "steps")
    one, two = run.project.items
    assert run.summary()["order"] == "steps" and "order" not in run.options     # the default is not written
    g.projects.feed()
    assert g.queue.get(one.stages[Stage.SUBTITLES].task).options["pause"] is True
    subtitled(g, one)
    g.projects.feed()
    assert one.state(Stage.DUBBING) == S.TODO and two.state(Stage.SUBTITLES) == S.RUNNING


# --- the videos of a run: those ticked when it was launched (a video added or ticked meanwhile waits for the next) ---
def to_the_end(g, run):
    """Each task the run starts ends at once, until the run is done."""
    for _ in range(20):
        g.projects.feed()
        for item in run.project.items:
            if item.state(Stage.SUBTITLES) == S.RUNNING:
                subtitled(g, item)
            if item.state(Stage.DUBBING) == S.RUNNING:
                g.queue.get(item.stages[Stage.DUBBING].task).state = TaskState.DONE
                at(item, Stage.DUBBING, S.DONE)
        if run.state == "done":
            return
    raise AssertionError(f"the run did not end: {run.state}")


def new_video(g, run, tmp_path, name="three"):
    f = tmp_path / f"{name}.mp4"
    f.write_bytes(b"x")
    assert g.projects.add_items(run.id, [{"source": f.as_posix()}]) == 1
    return run.project.items[-1]


@pytest.mark.parametrize("order", ["steps", "videos"])
def test_a_video_added_during_a_run_waits_for_the_next_one(g, tmp_path, order):
    run = project(g, tmp_path, order)
    g.projects.feed()
    three = new_video(g, run, tmp_path)                      # added while the first one is subtitled
    assert three.selected and three.ticked(Stage.SUBTITLES)  # ticked, as a video added outside a run
    view = {i["id"]: i for i in run.summary()["items"]}
    assert view[three.id]["next_run"] and not view[run.project.items[0].id]["next_run"]     # the page says it
    to_the_end(g, run)
    assert three.state(Stage.SUBTITLES) == S.TODO            # not taken by the run going on
    assert all(i.state(Stage.DUBBING) == S.DONE for i in run.project.items[:2])
    assert not {i["id"]: i for i in run.summary()["items"]}[three.id]["next_run"]          # the run ended: next is now
    assert g.projects.start(run.id)                          # the next run takes it
    g.projects.feed()
    assert three.state(Stage.SUBTITLES) == S.RUNNING


def test_an_address_added_during_a_run_is_not_downloaded_by_it(g, tmp_path):
    run = project(g, tmp_path, "steps")
    g.projects.feed()
    assert g.projects.add_items(run.id, [{"source": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"}]) == 1
    address = run.project.items[-1]
    assert address.is_address and address.ticked(Stage.DOWNLOAD)
    g.projects.fetching.feed_all()
    assert address.state(Stage.DOWNLOAD) == S.TODO and address.id not in g.projects.fetching.downloads


def test_a_video_ticked_during_a_run_waits_for_the_next_one(g, tmp_path):
    videos = []
    for n in ("one", "two"):
        (tmp_path / f"{n}.mp4").write_bytes(b"x")
        videos.append({"source": (tmp_path / f"{n}.mp4").as_posix()})
    run = g.projects.create(tmp_path.as_posix(), videos, {}, "Ticks", [Stage.SUBTITLES], start=False)
    two = run.project.items[1]
    assert g.projects.select(run.id, {two.id: False})        # unticked when the run is launched
    assert g.projects.start(run.id)
    assert run.project.run_items == [run.project.items[0].id]
    one = run.project.items[0]
    g.projects.feed()
    assert g.projects.select(run.id, {two.id: True})         # ticked during the run: it waits
    assert {i["id"]: i for i in run.summary()["items"]}[two.id]["next_run"]
    subtitled(g, one)
    for _ in range(3):
        g.projects.feed()
    assert run.state == "done" and two.state(Stage.SUBTITLES) == S.TODO      # the run ended without it


def test_a_video_run_from_its_line_during_a_run_joins_it(g, tmp_path):
    run = project(g, tmp_path, "steps")
    g.projects.feed()
    three = new_video(g, run, tmp_path)
    assert g.projects.run_item(run.id, three.id, Stage.SUBTITLES)   # its own button: now, and in the run from then
    assert three.state(Stage.SUBTITLES) == S.RUNNING and three.id in run.project.run_items
    assert not {i["id"]: i for i in run.summary()["items"]}[three.id]["next_run"]
    to_the_end(g, run)
    assert three.state(Stage.DUBBING) == S.DONE                     # the run took it to the end with the others


def test_the_videos_of_a_run_are_kept_with_the_project(g, tmp_path):
    from subtitles.project.model import Project
    run = project(g, tmp_path, "steps")
    three = new_video(g, run, tmp_path)
    again = Project.from_dict(run.project.to_dict())         # the service restarted: the run resumed is the same
    assert again.run_items == [i.id for i in run.project.items[:2]] and not again.in_run(again.item(three.id))
    old = run.project.to_dict()
    del old["run_items"]                                     # a project written before: every ticked video is in it
    assert Project.from_dict(old).run_items is None
