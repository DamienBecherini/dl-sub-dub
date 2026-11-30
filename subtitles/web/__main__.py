"""Starts the web interface: python -m subtitles.web [--port 4420] [--open]

The tokens of the other programs (/api/transcripts): --token-add NAME writes a new one and prints the file that holds
it (never the value), --token-remove NAME revokes it, --tokens lists them."""
import argparse
import sys
import webbrowser

from .. import config, i18n
from ..transcripts import tokens


def main():
    for stream in (sys.stdout, sys.stderr):     # a pipe on Windows (Git Bash) would get cp1252: "écrit" shown as "�crit"
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(prog="python -m subtitles.web")
    i18n.set_language(config.load().get("ui_language"))
    p.add_argument("--port", type=int, help=i18n.t("cli.port"))
    p.add_argument("--open", action="store_true", help=i18n.t("cli.open"))
    p.add_argument("--idle", type=float, help=i18n.t("cli.idle"))
    p.add_argument("--app", action="store_true", help=argparse.SUPPRESS)   # started by python -m subtitles.app
    p.add_argument("--token-add", metavar="NAME", help=i18n.t("cli.token_add"))
    p.add_argument("--token-remove", metavar="NAME", help=i18n.t("cli.token_remove"))
    p.add_argument("--tokens", action="store_true", help=i18n.t("cli.tokens"))
    a = p.parse_args()
    if a.token_add or a.token_remove or a.tokens:
        sys.exit(manage_tokens(a))
    from . import service, single
    from .server import serve
    cfg = config.load()
    port = a.port or int(cfg.get("web", {}).get("port", 4420))
    try:
        lock = single.hold(port)        # noqa: F841 (held while the service runs, released by the system at its end)
    except single.AlreadyRunning as e:  # one service at a time on this folder of data: the one there is named
        there = e.info.get("port")
        print(i18n.t("srv.already_running", port=there or "?", pid=e.info.get("pid") or "?",
                     folder=config.state_dir()), file=sys.stderr)
        if a.open and there:
            webbrowser.open(f"http://127.0.0.1:{there}/")
        sys.exit(single.ALREADY_RUNNING)
    if a.open:
        webbrowser.open(f"http://127.0.0.1:{port}/")
    service.launched_by_app = a.app
    serve(port, a.idle)


def manage_tokens(a) -> int:
    """The tokens, without starting the service (it reads them at each request)."""
    if a.token_add:
        if not tokens.NAME.fullmatch(a.token_add):
            print(i18n.t("err.transcript.token_name"), file=sys.stderr)
            return 2
        f = tokens.create(a.token_add)
        print(i18n.t("cli.token_written", name=a.token_add, file=f, reference=f"file:{f.as_posix()}"))
    if a.token_remove:
        print(i18n.t("cli.token_removed" if tokens.revoke(a.token_remove) else "cli.token_unknown", name=a.token_remove))
    if a.tokens:
        found = tokens.clients()
        for c in found:
            print(f"{c['name']}  {c['created']}  {c['file']}")
        if not found:
            print(i18n.t("cli.tokens_none"))
    return 0


if __name__ == "__main__":
    main()
