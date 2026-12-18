"""What the whole service shares: its work (the task queue and the projects, `manager`), the requests of other
programs for the text of a video (`transcript_jobs`), the download of a playlist and the inventory of a folder shown
on the page (one at a time each), and whether it is busy, for the "local service" contract (GET /api/health) and the
stop after an hour without activity. The routes and the tests reach them here: `service.manager`."""
from .. import __version__, config, folder, i18n, transcripts
from .conversation import Conversations
from .idle import IdleWatch
from .live import Listenings
from .live_window import Overlay
from .manager import Manager
from .playlist import PlaylistDownload
from .table import Tables
from .transcript_jobs import Jobs

manager = Manager()
imposed_timeout: float | None = None   # --idle of the command line
launched_by_app = False                # --app: started by the application (python -m subtitles.app), which stops it
current_scan: folder.FolderScan | None = None   # inventory of the folder in progress or displayed (one at a time)
current_download: PlaylistDownload | None = None   # download of a playlist in progress or displayed (one at a time)


def page_busy() -> bool:
    """The work of the page: tasks and projects, or the download of a playlist."""
    return manager.busy() or bool(current_download and current_download.working())


def page_activity() -> str:
    if current_download and current_download.working() and not manager.busy():
        return i18n.t("activity.playlist", done=current_download.done, n=current_download.total)
    return manager.activity()


transcript_jobs = Jobs(manager.queue, page_busy, page_activity, manager.remaining_s)
conversations = Conversations()        # the Conversation tab (one at a time)
listenings = Listenings()              # the Video calls and listening tab (one at a time)
tables = Tables()                      # the Around the table tab (one at a time)
overlay = Overlay()                    # its subtitles on top, a window of their own (one at a time)


def busy() -> bool:
    """Work in progress, the page's or another program's, or a turn of a conversation being translated (the service
    must not stop under it), or a listening going on."""
    return page_busy() or transcript_jobs.busy() or conversations.busy() or listenings.busy() or tables.busy()


def activity() -> str:
    return page_activity() or transcript_jobs.activity()


def remaining_s() -> int | None:
    page = manager.remaining_s()
    return page if page is not None else transcript_jobs.remaining_s()


def idle_timeout_s() -> float:
    if imposed_timeout is not None:
        return imposed_timeout
    try:
        return float(config.load().get("web", {}).get("idle_min", 60)) * 60
    except (config.ConfigError, OSError, ValueError):
        return 0                        # unreadable configuration: do not stop


idle = IdleWatch(idle_timeout_s, lambda: busy())


def health() -> dict:
    """Answer of GET /api/health, following the "local service" contract v2; `transcript_contract`: the version of
    the contract of /api/transcripts."""
    remaining = idle.remaining_s()
    return {"state": "ready", "contract": 2, "service": "subtitles", "version": __version__,
            "busy": busy(), "activity": activity(), "remaining_work_s": remaining_s(), "app": launched_by_app,
            "idle": {"timeout_s": idle_timeout_s(), "remaining_s": None if remaining is None else round(remaining, 1)},
            "transcript_contract": transcripts.CONTRACT}
