"""The Conversation tab opened from another device through a proxy (web/remote.py): the settings that allow it, and
what such a service answers, to the proxy and to anyone else."""
import http.client
import json
import socket
import threading

import pytest

from subtitles import config
from subtitles.web import remote, server

NAME = "conversation.example.invalid"
PROXY = "127.0.0.2"            # a second address of this machine, standing for the proxy (any other one is refused)


# --- the settings ---
def web(**kw):
    return {"web": kw}


def test_by_default_this_machine_only():
    a = remote.access({})
    assert a.listen == "127.0.0.1" and not a.remote
    assert a.allowed_path("GET", "/api/config") and a.allowed_path("PUT", "/api/config")


@pytest.mark.parametrize("settings, word", [
    (web(listen="0.0.0.0"), "conversation"),                                              # everything served: never
    (web(listen="0.0.0.0", only="conversation"), "proxies"),                              # no proxy, no name
    (web(listen="0.0.0.0", only="conversation", proxies=["192.0.2.1"]), "names"),
    (web(listen="0.0.0.0", only="conversation", names=[NAME]), "proxies"),
    (web(only="everything"), "everything"),
    (web(only="conversation", proxies=["proxy.example.invalid"]), "proxy.example.invalid"),   # an address, not a name
])
def test_listening_elsewhere_needs_every_safeguard(settings, word):
    with pytest.raises(config.ConfigError) as e:
        remote.access(settings)
    assert word in str(e.value)


def test_the_conversation_tab_alone():
    a = remote.access(web(listen="0.0.0.0", only="conversation", names=[NAME.upper()], proxies=["192.0.2.1"]))
    assert a.remote and a.names == {NAME}
    for method, path in [("GET", "/"), ("GET", "/static/v2/conversation.js"), ("GET", "/locales/fr.json"),
                         ("GET", "/api/conversation"), ("POST", "/api/conversation"), ("POST", "/api/conversation/ab12/turn"),
                         ("POST", "/api/conversation/ab12/end"), ("GET", "/api/conversation/ab12/voice/3"),
                         ("POST", "/api/conversation/ab12/sounds/trash"), ("POST", "/api/conversation/shareable"), ("GET", "/api/health"), ("GET", "/api/languages")]:
        assert a.allowed_path(method, path), (method, path)
    for method, path in [("GET", "/api/config"), ("PUT", "/api/config"), ("GET", "/api/projects"), ("POST", "/api/open"),
                         ("POST", "/api/dialog"), ("GET", "/api/status"), ("GET", "/settings"), ("GET", "/api/conversation/sounds"),
                         ("POST", "/api/conversation/sounds/trash"), ("GET", "/api/live"), ("POST", "/api/test"),
                         ("GET", "/api/transcripts"), ("PUT", "/api/conversation"), ("GET", "/api/conversation/ab12/turn")]:
        assert not a.allowed_path(method, path), (method, path)


# --- a service that serves it ---
@pytest.fixture
def remote_service(tmp_path, monkeypatch):
    cfg = {"output_dir": str(tmp_path / "out"), "transcriptions": [], "translators": [], "ui_language": "fr",
           **web(listen="127.0.0.1", only="conversation", names=[NAME], proxies=[PROXY])}
    monkeypatch.setattr(config, "load", lambda *_a, **_k: json.loads(json.dumps(cfg)))
    monkeypatch.setattr(config, "save", lambda *_a, **_k: pytest.fail("the settings were written"))
    httpd = server.Server(("127.0.0.1", 0), server.Handler)
    httpd.access = remote.access(cfg)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:                                       # can this machine connect from a second loopback address?
        socket.create_connection(("127.0.0.1", httpd.server_address[1]), timeout=2, source_address=(PROXY, 0)).close()
    except OSError:
        httpd.shutdown()
        pytest.skip(f"{PROXY} cannot be used as a source address here")
    yield httpd.server_address[1]
    httpd.shutdown()
    httpd.server_close()


def ask(port, path, method="GET", body=None, source=PROXY, host=NAME, user="damien", headers=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10, source_address=(source, 0))
    h = {"Host": host, "X-Language": "fr", **({"Remote-User": user} if user else {}), **({} if body is None else {"Content-Type": "application/json"}),
         **(headers or {})}
    c.request(method, path, body=None if body is None else json.dumps(body), headers=h)
    r = c.getresponse()
    data = r.read()
    c.close()
    return r.status, data


def test_the_proxy_gets_the_conversation_and_nothing_else(remote_service):
    port = remote_service
    code, page = ask(port, "/")
    assert code == 200 and b"/static/v2/conversation.js" in page          # the address of the service: the Conversation
    code, data = ask(port, "/api/conversation")
    assert code == 200 and json.loads(data)["remote"] is True
    assert ask(port, "/static/v2/conversation.js")[0] == 200
    for method, path in [("GET", "/api/config"), ("PUT", "/api/config"), ("GET", "/api/projects"), ("POST", "/api/open"),
                         ("GET", "/api/status"), ("GET", "/api/conversation/sounds"), ("GET", "/settings")]:
        assert ask(port, path, method, {} if method != "GET" else None)[0] == 404, (method, path)


def test_the_conversation_can_be_installed_on_the_phone(remote_service):
    """Added to the home screen: the page links its manifest (fetched with the session of the proxy), which starts on
    the Conversation, opens without an address bar, and gives icons the service serves."""
    port = remote_service
    page = ask(port, "/")[1].decode()
    assert '<link rel="manifest" href="/static/v2/conversation.webmanifest">' in page
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10, source_address=(PROXY, 0))
    c.request("GET", "/static/v2/conversation.webmanifest", headers={"Host": NAME, "Remote-User": "damien"})
    r = c.getresponse()
    manifest = json.loads(r.read())
    assert r.status == 200 and r.getheader("Content-Type") == "application/manifest+json"
    c.close()
    assert manifest["display"] == "standalone" and manifest["start_url"] == "/static/v2/conversation.html"
    assert ask(port, manifest["start_url"])[0] == 200
    assert {i["purpose"] for i in manifest["icons"]} == {"any", "maskable"}
    # Without the user signed in (Firefox for Android fetches the manifest without the session): these files alone.
    assert ask(port, "/static/v2/conversation.webmanifest", user=None)[0] == 200
    assert ask(port, "/", user=None)[0] == 403 and ask(port, "/static/v2/conversation.js", user=None)[0] == 403
    assert ask(port, "/static/v2/conversation.webmanifest", source="127.0.0.3", user=None)[0] == 403   # not a proxy
    for icon in manifest["icons"]:
        assert ask(port, icon["src"], user=None)[0] == 200
        code, data = ask(port, icon["src"])
        side = int(icon["sizes"].split("x")[0])
        assert code == 200 and data[:8] == b"\x89PNG\r\n\x1a\n"
        assert (int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")) == (side, side)


def test_the_page_of_the_proxy_may_write_another_site_may_not(remote_service):
    port = remote_service
    ours = ask(port, "/api/conversation", "POST", {"me": "fr", "other": "fr"}, headers={"Origin": f"https://{NAME}"})
    assert ours[0] == 400                      # refused by the route (the same language twice), not as a foreign request
    for origin in ("https://evil.example", f"http://{NAME}", "null"):
        assert ask(port, "/api/conversation", "POST", {"me": "fr", "other": "en"}, headers={"Origin": origin})[0] == 403, origin


def test_without_the_signed_in_user_or_by_another_name_refused(remote_service):
    port = remote_service
    code, data = ask(port, "/api/conversation", user="")
    assert code == 403 and "Remote-User" in json.loads(data)["error"]
    assert ask(port, "/api/conversation", host="evil.example")[0] == 403                    # DNS rebinding
    assert ask(port, "/api/conversation", host=f"{NAME}:443")[0] == 200


def test_this_machine_gets_the_conversation_alone_too(remote_service):
    port = remote_service
    local = lambda path: ask(port, path, source="127.0.0.1", host=f"127.0.0.1:{port}", user="")   # noqa: E731
    assert local("/api/conversation")[0] == 200
    assert local("/api/config")[0] == 404
