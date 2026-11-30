"""Which addresses a client may ask for: http(s) only, a site of the allowed list, never the machine nor the local
network.

The address is checked before yt-dlp sees it, and yt-dlp then runs without its generic extractor (see site.py), which
would open any page: only the extractors of known sites read an address. The name of the site is resolved, and one
address that is not public is enough to refuse it (a name that points to a machine of the home, to 127.0.0.1). What is left,
said in SECURITY.md: a redirection made by an allowed site itself.

A PeerTube instance is not known to yt-dlp by its name: the address of one of the list is given to its PeerTube
extractor as `peertube:<instance>:<id>`, which it accepts for any instance.
"""
import ipaddress
import re
import socket
from dataclasses import dataclass
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from .errors import TranscriptError

MAX_LENGTH = 2000
_PEERTUBE_VIDEO = re.compile(r"^/(?:w|videos/watch|videos/embed)/([0-9A-Za-z-]{1,64})/?$")
# Parameters that change nothing to the video: a moment, a share, a campaign (kept out of the key of the cache).
_NOISE = re.compile(r"^(t|si|feature|pp|start|time_continue|utm_\w+)$")


@dataclass
class Address:
    url: str                                 # as received
    host: str
    ytdlp_url: str                           # what yt-dlp gets (a PeerTube address rewritten)
    key: str                                 # the address without what changes nothing (key of the cache)


def _allowed(host: str, names: list[str]) -> bool:
    return any(host == n or host.endswith("." + n) for n in names)


def _public(ip: str) -> bool:
    a = ipaddress.ip_address(ip.split("%", 1)[0])
    if a.version == 6 and a.ipv4_mapped:
        a = a.ipv4_mapped
    return a.is_global and not a.is_multicast


def key_of(url: str) -> str:
    u = urlsplit(url)
    query = urlencode([(k, v) for k, v in parse_qsl(u.query, keep_blank_values=True) if not _NOISE.match(k)])
    host = (u.hostname or "").lower().removeprefix("www.").removeprefix("m.")
    return urlunsplit(("https", host, u.path.rstrip("/") or "/", query, ""))


def check(url, settings: dict, resolve=socket.getaddrinfo) -> Address:
    """The address accepted, or TranscriptError: invalid_url, local_address, site_not_allowed."""
    if not isinstance(url, str) or not url.strip() or len(url) > MAX_LENGTH:
        raise TranscriptError("invalid_url")
    url = url.strip()
    try:
        u = urlsplit(url)
        port = u.port
    except ValueError:
        raise TranscriptError("invalid_url") from None
    host = (u.hostname or "").lower().rstrip(".")
    if u.scheme not in ("http", "https") or not host or u.username or u.password or any(c.isspace() for c in url):
        raise TranscriptError("invalid_url")
    if port not in (None, 80, 443):
        raise TranscriptError("invalid_url")
    try:
        literal = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        literal = None
    if literal is not None:
        raise TranscriptError("local_address") if not _public(str(literal)) else TranscriptError("site_not_allowed", site=host)
    peertube = _allowed(host, settings["peertube"])
    if not peertube and not _allowed(host, settings["sites"]):
        raise TranscriptError("site_not_allowed", site=host)
    try:
        found = {info[4][0] for info in resolve(host, port or (443 if u.scheme == "https" else 80), 0, socket.SOCK_STREAM)}
    except (OSError, UnicodeError):
        raise TranscriptError("invalid_url") from None
    if not found or not all(_public(ip) for ip in found):
        raise TranscriptError("local_address")
    target = url
    if peertube and (m := _PEERTUBE_VIDEO.match(u.path)):
        target = f"peertube:{host}:{m.group(1)}"
    return Address(url, host, target, key_of(url))
