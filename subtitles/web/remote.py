"""The Conversation tab opened from another device (a phone), through a proxy that signs the user in.

By default the service listens on 127.0.0.1 only and serves everything to this machine. Another device reaches it only
when the settings say so ([web] in config.toml), and then only in a narrow way, checked here before any route:

- `only = "conversation"`: only the Conversation tab is served (its page, its files, its routes); the projects, the
  settings, the files of the machine, the other tabs answer 404. Required to listen elsewhere than 127.0.0.1.
- `listen`: the address the service listens on (127.0.0.1 by default).
- `proxies`: the addresses allowed to connect when it listens elsewhere; any other gets 403. A proxy must sign the user
  in and say who in `Remote-User` (Authelia behind Caddy does): a request of a proxy without it is refused, so a proxy
  left without its sign-in does not open the tab to everyone who reaches it.
- `names`: the names the page is opened by through the proxy (the Host and the Origin it sends); any other name is
  refused, as a name other than 127.0.0.1 always is (DNS rebinding).

Encryption (HTTPS, which a phone requires for its microphone) is the proxy's: the service speaks HTTP behind it.
"""
import ipaddress
import re
from dataclasses import dataclass, field

from .. import config, i18n

LOOPBACK = {"127.0.0.1", "::1", "localhost"}

# What the Conversation tab needs, and nothing else (method, address): its page and the files of every page, the
# catalogs of the texts, the languages, the health of the service (the local service contract), its routes. Not the
# sounds of every conversation (Settings), nor the settings themselves.
ONLY_CONVERSATION = [
    ("GET", re.compile(r"/")),
    ("GET", re.compile(r"/static/.+")),
    ("GET", re.compile(r"/locales/[\w-]+\.json")),
    ("GET", re.compile(r"/api/languages")),
    ("GET", re.compile(r"/api/health")),
    ("GET", re.compile(r"/api/conversation")),
    ("POST", re.compile(r"/api/conversation")),
    ("POST", re.compile(r"/api/conversation/shareable")),
    ("POST", re.compile(r"/api/conversation/[0-9a-f]+/(turn|end|sounds/trash)")),
    ("GET", re.compile(r"/api/conversation/[0-9a-f]+/voice/\d+")),
]
CONVERSATION_PAGE = "v2/conversation.html"
# What makes the page installable on a phone's home screen, public (also in the published repository): given to a proxy
# without its signed-in user, because a browser may fetch it without the session (Firefox for Android does).
WITHOUT_USER = frozenset({"/static/v2/conversation.webmanifest", "/static/v2/conversation-192.png",
                          "/static/v2/conversation-512.png"})


@dataclass(frozen=True)
class Access:
    listen: str = "127.0.0.1"
    only: str = ""
    names: frozenset = field(default_factory=frozenset)
    proxies: frozenset = field(default_factory=frozenset)

    @property
    def remote(self) -> bool:
        return self.only == "conversation"

    def allowed_path(self, command: str, path: str) -> bool:
        if not self.remote:
            return True
        return any(command == m and rule.fullmatch(path) for m, rule in ONLY_CONVERSATION)

    def host_ok(self, host: str, port: int) -> bool:
        """The Host sent: 127.0.0.1 or localhost on our port, or one of the names (with or without a port)."""
        host = (host or "").lower()
        if host in {f"127.0.0.1:{port}", f"localhost:{port}"}:
            return True
        return host.rsplit(":", 1)[0] in self.names if self.names else False

    def origin_ok(self, origin: str, port: int) -> bool:
        """The Origin of a POST or PUT of a browser: this machine on our port, or https:// one of the names."""
        origin = (origin or "").lower()
        if origin.removeprefix("http://") in {f"127.0.0.1:{port}", f"localhost:{port}"}:
            return True
        return origin.startswith("https://") and origin.removeprefix("https://") in self.names

    def client_refused(self, address: str, headers, command: str = "", path: str = "") -> str:
        """Why a connection is refused ("" = accepted): this machine always passes; a proxy only with the user it
        signed in, except for the manifest and its icons (WITHOUT_USER); anyone else never."""
        if address in LOOPBACK or address.startswith("::ffff:127."):
            return ""
        if address not in self.proxies:
            return i18n.t("err.remote.not_a_proxy")
        if command == "GET" and path in WITHOUT_USER:
            return ""
        if not (headers.get("Remote-User") or "").strip():
            return i18n.t("err.remote.no_user")
        return ""


def access(cfg: dict) -> Access:
    """The [web] settings of the access, checked: listening elsewhere than this machine needs the Conversation tab
    alone, at least one proxy and one name (otherwise the service does not start: a ConfigError says why)."""
    web = cfg.get("web") or {}
    listen = str(web.get("listen") or "127.0.0.1").strip()
    only = str(web.get("only") or "").strip()
    names = frozenset(str(n).strip().lower() for n in web.get("names") or [] if str(n).strip())
    proxies = frozenset(str(p).strip() for p in web.get("proxies") or [] if str(p).strip())
    if only not in ("", "conversation"):
        raise config.ConfigError(i18n.t("err.remote.only", value=only))
    for p in proxies:
        try:
            ipaddress.ip_address(p)
        except ValueError:
            raise config.ConfigError(i18n.t("err.remote.proxy", value=p)) from None
    if listen not in LOOPBACK:
        if only != "conversation":
            raise config.ConfigError(i18n.t("err.remote.listen_needs_only", listen=listen))
        if not proxies or not names:
            raise config.ConfigError(i18n.t("err.remote.listen_needs_proxy", listen=listen))
    return Access(listen=listen, only=only, names=names, proxies=proxies)
