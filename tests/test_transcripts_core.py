"""The text of a video for other programs, its parts without a service: the addresses accepted, the tokens, the cache,
the journal and the quota, the subtitles of a site read and cleaned, the choice of the subtitles, the messages."""
import ipaddress
import json
import os
import socket

import pytest

from subtitles import i18n, transcripts
from subtitles.transcripts import addresses, errors, lines, site, store, tokens
from subtitles.transcripts.errors import TranscriptError

SETTINGS = transcripts.settings({"transcripts": {"sites": ["youtube.com", "youtu.be", "arte.tv"], "peertube": ["tube.example.org"]}})
PUBLIC = "8.8.8.8"
HOME = str(ipaddress.IPv4Address((10 << 24) + 7))           # an address of a home network, built (none written in the repository)


def resolver(*ips):
    return lambda host, port, family=0, kind=0: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port)) for ip in ips]


def code_of(fn) -> str:
    with pytest.raises(TranscriptError) as e:
        fn()
    return e.value.code


# --- addresses -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("url", ["", "   ", None, 42, "ftp://www.youtube.com/x", "file:///etc/passwd", "C:/videos/a.mp4",
                                 "https://", "https://user:pw@www.youtube.com/watch?v=a", "https://www.youtube.com:8080/watch?v=a",
                                 "https://www.youtube.com/watch?v=a b", "https://www.youtube.com/" + "a" * 2000])
def test_what_is_not_an_address_of_a_video_is_refused(url):
    assert code_of(lambda: addresses.check(url, SETTINGS, resolver(PUBLIC))) == "invalid_url"


@pytest.mark.parametrize("host", ["127.0.0.1", "[::1]", HOME, "169.254.1.1", "[fe80::1]", "0.0.0.0"])
def test_the_machine_and_the_home_network_are_refused(host):
    assert code_of(lambda: addresses.check(f"http://{host}/video", SETTINGS, resolver(PUBLIC))) == "local_address"


def test_a_name_that_points_home_is_refused_even_on_an_allowed_site():
    assert code_of(lambda: addresses.check("https://www.youtube.com/watch?v=a", SETTINGS, resolver(HOME))) == "local_address"
    assert code_of(lambda: addresses.check("https://www.youtube.com/watch?v=a", SETTINGS, resolver(PUBLIC, "127.0.0.1"))) == "local_address"
    assert code_of(lambda: addresses.check("https://www.youtube.com/watch?v=a", SETTINGS, resolver(PUBLIC, "::ffff:127.0.0.1"))) == "local_address"


def test_only_the_allowed_sites():
    with pytest.raises(TranscriptError) as e:
        addresses.check("https://www.youtube.com.evil.org/watch?v=a", SETTINGS, resolver(PUBLIC))
    assert e.value.code == "site_not_allowed" and e.value.details == {"site": "www.youtube.com.evil.org"}
    assert code_of(lambda: addresses.check(f"https://{PUBLIC}/watch?v=a", SETTINGS, resolver(PUBLIC))) == "site_not_allowed"
    a = addresses.check("https://www.arte.tv/fr/videos/1/x/", SETTINGS, resolver(PUBLIC))
    assert a.host == "www.arte.tv" and a.ytdlp_url == a.url


def test_a_name_that_does_not_resolve():
    def fails(*_a, **_k):
        raise socket.gaierror("no such name")
    assert code_of(lambda: addresses.check("https://www.youtube.com/watch?v=a", SETTINGS, fails)) == "invalid_url"


def test_a_peertube_instance_of_the_list_goes_to_the_peertube_extractor():
    a = addresses.check("https://tube.example.org/w/9c9de5e8-0a1e-484a-b099-e80766180a6d", SETTINGS, resolver(PUBLIC))
    assert a.ytdlp_url == "peertube:tube.example.org:9c9de5e8-0a1e-484a-b099-e80766180a6d"
    assert addresses.check("https://tube.example.org/videos/watch/abc123", SETTINGS, resolver(PUBLIC)).ytdlp_url == "peertube:tube.example.org:abc123"
    assert code_of(lambda: addresses.check("https://other.example.org/w/abc", SETTINGS, resolver(PUBLIC))) == "site_not_allowed"


def test_the_key_of_the_cache_leaves_out_what_changes_nothing():
    assert addresses.key_of("https://www.youtube.com/watch?v=abc&t=42s&si=xyz#comments") == "https://youtube.com/watch?v=abc"
    assert addresses.key_of("http://m.youtube.com/watch?utm_source=a&v=abc") == "https://youtube.com/watch?v=abc"


# --- tokens ----------------------------------------------------------------------------------------------------------

def test_a_token_is_written_once_and_only_its_fingerprint_is_kept():
    f = tokens.create("vault-watch-agent")
    value = f.read_text(encoding="utf-8").strip()
    assert len(value) >= 40
    registry = (transcripts.root() / "tokens.json").read_text(encoding="utf-8")
    assert value not in registry and "sha256" in registry
    assert tokens.identify(f"Bearer {value}") == "vault-watch-agent"
    assert [c["name"] for c in tokens.clients()] == ["vault-watch-agent"] and value not in json.dumps(tokens.clients())
    if os.name != "nt":
        assert f.stat().st_mode & 0o077 == 0
    assert code_of(lambda: tokens.identify(None)) == "token_missing"
    assert code_of(lambda: tokens.identify("Basic abc")) == "token_missing"
    assert code_of(lambda: tokens.identify("Bearer wrong")) == "token_invalid"
    again = tokens.create("vault-watch-agent").read_text(encoding="utf-8").strip()        # replaced: the old one opens nothing
    assert code_of(lambda: tokens.identify(f"Bearer {value}")) == "token_invalid" and tokens.identify(f"Bearer {again}")
    assert tokens.revoke("vault-watch-agent") and not tokens.file_of("vault-watch-agent").exists()
    assert code_of(lambda: tokens.identify(f"Bearer {again}")) == "token_invalid"


def test_tokens_on_the_command_line(capsys):
    from types import SimpleNamespace

    from subtitles.web.__main__ import manage_tokens
    i18n.set_language("en")
    assert manage_tokens(SimpleNamespace(token_add="vault-watch-agent", token_remove=None, tokens=True)) == 0
    out = capsys.readouterr().out
    value = tokens.file_of("vault-watch-agent").read_text(encoding="utf-8").strip()
    assert "file:" in out and str(tokens.file_of("vault-watch-agent")) in out and value not in out
    assert manage_tokens(SimpleNamespace(token_add="../x", token_remove=None, tokens=False)) == 2
    manage_tokens(SimpleNamespace(token_add=None, token_remove="vault-watch-agent", tokens=True))
    assert "revoked" in capsys.readouterr().out and tokens.clients() == []


def test_tokens_on_the_command_line_written_in_utf8_into_a_pipe(tmp_path):
    """Git Bash on Windows reads a pipe in UTF-8, where Python would write cp1252: the accents must survive."""
    import subprocess
    import sys
    from pathlib import Path
    (tmp_path / "subtitles").mkdir()
    (tmp_path / "subtitles" / "config.json").write_text('{"ui_language": "fr"}', encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONIOENCODING", "PYTHONUTF8")}
    env.update(LOCALAPPDATA=str(tmp_path), XDG_CONFIG_HOME=str(tmp_path))
    done = subprocess.run([sys.executable, "-m", "subtitles.web", "--token-add", "essai"], capture_output=True,
                          env=env, cwd=Path(__file__).resolve().parent.parent, timeout=60)
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")
    out = done.stdout.decode("utf-8")
    assert "écrit" in out and "Référence" in out and "file:" in out


def test_the_start_of_the_service_leaves_nothing_of_a_request_cut():
    from subtitles.web import transcript_jobs
    (transcripts.root() / "work" / "abc").mkdir(parents=True)
    (transcripts.root() / "work" / "abc" / "audio.m4a").write_bytes(b"x")
    transcript_jobs.clean_leftovers()
    assert not (transcripts.root() / "work").exists()


@pytest.mark.parametrize("name", ["", "../x", "Agent", "a b", "a" * 41])
def test_a_name_of_client_is_a_plain_name(name):
    with pytest.raises(ValueError):
        tokens.create(name)


# --- cache, journal, quota -------------------------------------------------------------------------------------------

def test_the_cache_by_video_and_by_address():
    result = {"title": "Talk", "lines": [{"start": 0, "end": 1, "text": "Hi"}]}
    video, address = store.video_key("youtube", "abc", None), store.address_key("https://youtube.com/watch?v=abc", None)
    store.keep(result, video, address, 200)
    assert store.cached(video, 7) == result and store.cached(address, 7) == result
    assert store.cached(store.video_key("youtube", "abc", "fr"), 7) is None          # another language asked
    assert store.cached(video, 0) is None                                            # cache turned off
    later = os.path.getmtime(next(store.cache_dir().glob("*.json"))) + 8 * 86400
    assert store.cached(video, 7, now=later) is None                                 # past its life
    store.forget_old(7, now=later)
    assert list(store.cache_dir().glob("*.json")) == []


def test_the_cache_keeps_under_its_ceiling():
    big = {"text": "x" * 400_000}
    for i in range(5):
        store.keep(big, store.video_key("youtube", str(i), None), None, 1)           # 1 MB: two texts at most
    assert len(list(store.cache_dir().glob("*.json"))) == 2
    assert store.cached(store.video_key("youtube", "4", None), 7) and not store.cached(store.video_key("youtube", "0", None), 7)


def test_the_cache_keeps_the_newest_even_within_one_tick_of_the_clock(monkeypatch):
    """Results kept within the same tick of the clock (or of the file system) had the same date: the trimming removed
    one at random, sometimes the one just kept (the test above failed now and then). Now each one is dated after the
    one before, and the one just kept is never removed, even when the dates are equal."""
    import os
    import time as clock
    monkeypatch.setattr(clock, "time_ns", lambda: 1_800_000_000 * 10**9)            # the clock does not move
    monkeypatch.setattr(store, "_last_ns", 0)
    big = {"text": "x" * 400_000}
    for i in range(5):
        store.keep(big, store.video_key("youtube", str(i), None), None, 1)
    name = lambda i: store._name(store.video_key("youtube", str(i), None))         # noqa: E731
    assert {f.name for f in store.cache_dir().glob("*.json")} == {name(3), name(4)}   # in the order they were kept
    for f in store.cache_dir().glob("*.json"):                                     # a file system that dates them alike
        os.utime(f, ns=(10**18, 10**18))
    with store._lock:
        store._limit(1, {name(3)})                                                 # 1 byte: all must go, but the one just kept
    assert {f.name for f in store.cache_dir().glob("*.json")} == {name(3)}


def test_the_quota_counts_per_client_and_survives_a_restart():
    now = [1_000_000.0]
    q = store.Quota(clock=lambda: now[0])
    q.take("a", 2, 10)
    q.take("a", 2, 10)
    q.take("b", 2, 10)                                         # another client: its own count
    with pytest.raises(TranscriptError) as e:
        q.take("a", 2, 10)
    assert e.value.code == "quota_exceeded" and e.value.status == 429
    assert e.value.details == {"retry_after_s": 3600, "limit": 2, "window": "hour"}
    now[0] += 3601
    q.take("a", 2, 3)
    with pytest.raises(TranscriptError) as e:
        q.take("a", 2, 3)
    assert e.value.details["window"] == "day"
    for t in (now[0] - 10, now[0] - 5):                        # the journal of a service started before
        store.note({"client": "c", "at_s": t, "counted": True})
    store.note({"client": "c", "at_s": now[0] - 1, "counted": False})      # a text of the cache: not counted
    with pytest.raises(TranscriptError):
        store.Quota(clock=lambda: now[0]).take("c", 2, 10)
    assert store.Quota(clock=lambda: now[0]).take("c", 3, 10) is None


def test_the_journal_keeps_the_last_requests():
    for i in range(store.JOURNAL_SIZE + 60):
        store.note({"client": "a", "n": i})
    kept = store.journal()
    assert len(kept) <= store.JOURNAL_SIZE + 50 and kept[0]["n"] == store.JOURNAL_SIZE + 59


# --- subtitles of a site ---------------------------------------------------------------------------------------------

def test_written_subtitles_lose_their_tags_and_entities():
    vtt = "WEBVTT\n\nNOTE a note\n\n1\n00:00:01.000 --> 00:00:03.500 align:start\n<i>Bonjour</i> &amp; bienvenue\n\n" \
          "00:01:02,250 --> 00:01:04,000\nsur deux\nlignes\n"
    assert lines.from_subtitles(vtt, generated=False) == [{"start": 1.0, "end": 3.5, "text": "Bonjour & bienvenue"},
                                                          {"start": 62.25, "end": 64.0, "text": "sur deux lignes"}]


def test_generated_subtitles_roll_and_are_given_once():
    import fake_ytdlp
    got = lines.from_subtitles(fake_ytdlp.VTT_GENERATED, generated=True)
    assert " ".join(x["text"] for x in got) == "hello everyone welcome to the talk about living soil."
    assert all(len(x["text"]) <= lines.MAX_CHARS and x["end"] >= x["start"] for x in got)
    assert [x["start"] for x in got] == sorted(x["start"] for x in got)


def test_the_subtitles_chosen():
    base = {"language": "", "subtitles": [], "auto": []}
    assert site.choose({**base, "language": "fr", "subtitles": ["en", "fr-FR"]}, None) == {"key": "fr-FR", "generated": False, "language": "fr"}
    assert site.choose({**base, "language": "en", "auto": ["en-orig", "fr"]}, None) == {"key": "en-orig", "generated": True, "language": "en"}
    assert site.choose({**base, "auto": ["de-orig", "fr"]}, None) == {"key": "de-orig", "generated": True, "language": "de"}
    assert site.choose({**base, "subtitles": ["en", "fr"]}, None) is None        # no language known: translations, perhaps
    assert site.choose({**base, "language": "en", "subtitles": ["fr"]}, None) is None
    assert site.choose({**base, "language": "en", "subtitles": ["en"]}, "fr") is None      # the language asked wins


def test_what_is_kept_of_the_site():
    s = site.summarize({"_type": "video", "id": "a", "extractor_key": "Youtube", "upload_date": "20261003", "duration": 61,
                        "live_status": "is_upcoming", "chapters": [{"start_time": 12.5, "title": "Two"}],
                        "subtitles": {"live_chat": [], "fr": []}, "automatic_captions": {"en-orig": []}})
    assert s["site"] == "youtube" and s["upload_date"] == "2026-10-03" and s["live"] and s["subtitles"] == ["fr"]
    assert s["chapters"] == [{"start": 12.5, "title": "Two"}] and s["description"] == ""
    assert site.summarize({"_type": "playlist"})["type"] == "playlist"


def test_the_options_keep_the_accounts_and_the_commands_of_the_user_out():
    o = site.AGENT_OPTIONS
    for option in ("--no-cookies-from-browser", "--no-cookies", "--no-exec", "--no-playlist", "--no-download-archive", "--no-sponsorblock"):
        assert option in o
    assert o[o.index("--use-extractors") + 1] == "default,-generic"


# --- the codes and their messages ------------------------------------------------------------------------------------

@pytest.mark.parametrize("code", ["fr", "en"])
def test_every_code_has_a_message_without_a_path(code):
    i18n.set_language(code)
    for c in errors.CODES:
        message = TranscriptError(c).message()
        assert message != "err.transcript." + c, c
        assert ":/" not in message and "\\" not in message
    for state in ("queued", "fetching", "downloading", "transcribing", "done", "failed", "cancelled"):
        assert i18n.t("transcript.state." + state) != "transcript.state." + state
