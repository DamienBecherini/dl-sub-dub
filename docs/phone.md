# The Conversation on a phone: the installation

*[Français](phone.fr.md)*

<img src="images/en/conversation-phone-light.png" alt="The Conversation on a phone: the tab alone, two turns, a button per person" width="280">

dl-sub-dub runs in two ways:

| | On your computer | On a home server, for a phone |
|---|---|---|
| What is served | The whole page: the videos, the Conversation, the video calls, the settings | The Conversation tab alone |
| Who opens it | That computer only (`127.0.0.1`) | A phone or a tablet, through a proxy that signs you in (or Tailscale, the short way) |
| How | The default: nothing to set (README, "Install") | The `web` settings of step 1, on the machine that runs the service |

The way is chosen on the machine that runs the service, not by the device that opens the page: a phone does not run
the service, it opens the page of a machine that does. To have both, install it twice: on the computer as usual, and
on a machine that stays on as below. The two installations share nothing but, if you wish, the transcription server.

This guide is the second way, from nothing to the icon on the home screen of the phone:

```
phone ── VPN ── reverse proxy (HTTPS, sign-in) ── dl-sub-dub, the Conversation tab alone
                                                    ├─ transcription server
                                                    └─ translator (an API, or a local model)
```

| Piece | What for | Tried with |
|---|---|---|
| A machine that stays on | It runs the service | A Debian 13 container on a small home server (4th-generation Core i5, 4 cores, no graphics card) |
| A transcription server | The text of each turn | [transcription-handy-like](https://github.com/DamienBecherini/transcription-handy-like) on the same server, in another container |
| A translator | The translation of each turn | The Claude API (Sonnet): paid, agreed to at each conversation on the page |
| A reverse proxy | HTTPS (a phone gives its microphone only to an `https://` page) and the sign-in (the service has none) | Caddy with Authelia (a passkey) |
| A name and its certificate | What the phone opens | A name of a domain you own, pointing to the private address of the proxy; a Let's Encrypt certificate obtained by the DNS challenge (lego) |
| A VPN | The home reached from outside, without the proxy on the Internet | WireGuard: one UDP port forwarded by the router |
| The translated voice (optional) | The translation said aloud, with the voice of the one who spoke | Pocket TTS on the processor of the same machine |

The steps below were followed in November 2026 with an Android phone (Chrome; Firefox for the page in a tab), on
mobile data and on the home network. Not tried: an iPhone, a tablet, a rented server (VPS) in place of the home machine, a proxy of your own other than Caddy, a VPN other than
WireGuard and Tailscale, your own proxy and the service on the same machine. The addresses are examples: `192.0.2.20` the machine of
the service, `192.0.2.10` the proxy, `192.0.2.30` the transcription server, `conversation.example.invalid` the name.

What it takes on the machine of the service, measured: 110 MB of memory at rest and 1.4 GB at the peak with the
voice; 3.5 GB of disk in all, the system included, of which 1.7 GB for the voice (1.3 GB of Python environment with
it, about 220 MB of model a language).

## The short way: a container and Tailscale

[Tailscale](https://tailscale.com/) gives at once the VPN, the name and its certificate: no domain name, no port
forwarded by the router, no proxy and no sign-in to set up (steps 3 to 5), and Docker installs the service (step 1).
What it costs:

- **An account at a third party.** Tailscale knows your devices and their names; what they exchange is encrypted
  between them. The name of the machine and the one of your Tailscale network are written in the public logs of the
  certificates: put nothing personal in them.
- **No sign-in on the page.** Any device of your Tailscale network opens the Conversation, and no one else. Never
  switch on Funnel, which would open it to the Internet.

1. **Tailscale**: create the account, install the application on the phone and sign in. In the admin console, page
   **DNS**: MagicDNS on, then **HTTPS Certificates › Enable HTTPS**. The same page gives the name of your network
   (`<network>.ts.net`).
2. **The machine that stays on**, with Docker and its compose plugin:
   ```
   git clone https://github.com/DamienBecherini/dl-sub-dub.git ~/dl-sub-dub
   cd ~/dl-sub-dub/docker
   mkdir -p data/config/subtitles
   cp config.tailscale.json data/config/subtitles/config.json
   cp .env.example .env && chmod 600 .env
   ```
   In `config.json`: `names` (`conversation.<network>.ts.net`) and the address of the transcription server (step 2).
   In `.env`: the key of the translator, your account (`id -u`, `id -g`), your time zone, `VOICE=1` for the voice
   (step 7, with `"command": ["python"]`; its models: `docker compose run --rm dl-sub-dub hf auth login`). Then:
   ```
   docker compose up -d --build
   docker compose logs tailscale        # an address https://login.tailscale.com/…: open it once, signed in, to add the machine
   ```
3. **The phone**: Tailscale on, open `https://conversation.<network>.ts.net` in Chrome, then step 6.

Everything of the service that lasts is in `docker/data`: the settings, the kept conversations, the voice models (the
place of the machine in your Tailscale network is in a Docker volume). To update:
`git pull`, then `docker compose up -d --build`. The files and what else they can do (a proxy of your own instead of
Tailscale, the transcription server run beside): [docker/README.md](../docker/README.md).

Tried in November 2026 with Docker 29 in a Debian 13 container (unprivileged LXC, nothing added on its host) on the
same home server, and the same phone, on mobile data and on the home network: nothing to set in the application of
Tailscale, the page installed on the home screen, the voice as fast as installed by hand (the first sentence in
each language after 8 to 10 s, the time to load its model, then about a second). The image: 0.9 GB, 2.5 GB with the
voice.

The rest of this guide is the other way, with your own name, proxy and VPN, and nothing at a third party.

## 1. The service

On the machine that stays on (Python 3.12 or later; here Debian 13, Python 3.13):

```
sudo apt install git python3 python3-venv ffmpeg
git clone https://github.com/DamienBecherini/dl-sub-dub.git ~/dl-sub-dub
cd ~/dl-sub-dub
python3 -m venv .venv
.venv/bin/pip install ".[claude]"          # "." alone without the Claude API
```

**The settings.** In this way of running the page has no Settings: they are written by hand, in
`~/.config/subtitles/config.json`. A whole file, to adapt:

```json
{
  "output_dir": "/home/you/conversations",
  "transcriptions": [
    {"id": "home", "name": "Parakeet", "url": "http://192.0.2.30:8000", "key": ""}
  ],
  "active_transcription": "home",
  "translators": [
    {"id": "claude", "type": "claude", "name": "Claude Sonnet", "model": "claude-sonnet-5-5", "effort": "low",
     "key": "file:/home/you/secrets/anthropic"}
  ],
  "active_translator": "claude",
  "conversation": {"keep": false, "voice": false},
  "web": {
    "listen": "0.0.0.0",
    "only": "conversation",
    "names": ["conversation.example.invalid"],
    "proxies": ["192.0.2.10"],
    "idle_min": 0,
    "feedback_button": false,
    "notify_button": false
  }
}
```

- `web` is what makes it the second way: `listen` (the address listened on, `0.0.0.0` for all those of the machine),
  `only` (the Conversation tab alone), `names` (the name the phone opens), `proxies` (the address of the proxy, the
  only other machine allowed to connect), `idle_min` at 0 (the service never stops by itself). Without `only`, a proxy and a
  name, the service refuses to listen elsewhere than `127.0.0.1` and says what is missing. What each one does:
  [reference, "The Conversation from a phone"](reference.md#the-conversation-from-a-phone).
- `key` is never the key itself but where it is: here a file that holds it alone, readable by your account only
  (`chmod 600`), or `env:NAME`. A plain key is refused.
- The translator can be a local model on another machine of the home instead (type `openai`, its address, its model:
  README, "Translation"): free, and nothing leaves the home.
- `"keep": false`: the box « Keep the conversation written » starts unticked, so nothing stays on the server unless
  you tick it. See step 8 to send a kept conversation elsewhere.

**Check the engines** before closing the door: start the service once without the `web` table, and ask it to test
each engine, from the machine itself (the two commands of [AGENTS.md](../AGENTS.md), step 6: `POST /api/test`). With
the `web` table these routes answer 404, as everything that is not the Conversation.

**Start it with the machine**, as a service of your account. In `~/.config/systemd/user/dl-sub-dub.service`:

```
[Unit]
Description=dl-sub-dub, the Conversation tab alone
After=network-online.target

[Service]
ExecStart=%h/dl-sub-dub/.venv/bin/python -m subtitles.web
Environment=PYTHONUNBUFFERED=1
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
```

```
sudo loginctl enable-linger "$USER"        # the services of your account start with the machine, without a session
systemctl --user daemon-reload
systemctl --user enable --now dl-sub-dub
curl -s http://127.0.0.1:4420/api/health   # {"state": "ready", …}
journalctl --user -u dl-sub-dub -n 20      # a refused setting is said here
```

From any other machine than the proxy, `curl -si http://192.0.2.20:4420/api/health` must answer 403.

## 2. The transcription server

Any machine of the home that the service reaches: the same one, or another. The
[quick start of transcription-handy-like](https://github.com/DamienBecherini/transcription-handy-like#quick-start-on-your-computer)
takes three commands with Docker and needs no graphics card (about 7 times faster than real time on the 4th-generation
Core i5). Put its address in `transcriptions` (step 1). It has no
sign-in: keep it on the home network, never on the Internet.

## 3. The name and its certificate

The phone must open an `https://` page with a certificate it trusts, otherwise the browser gives no microphone.

1. **A name of a domain you own**, for instance `conversation.<your domain>`, with an `A` record that gives the
   private address of the proxy (`192.0.2.10`). The name is public, the address behind it is reachable only at home
   and through the VPN.
2. **A certificate for that name by the DNS challenge** (DNS-01): Let's Encrypt cannot reach a private address, so it
   checks a record of the DNS zone instead. Tried with [lego](https://go-acme.github.io/lego/), renewed by a
   scheduled task, the certificate given to Caddy as two files; Caddy can also do it itself with the module of your
   DNS provider (not tried). A wildcard (`*.home.<your domain>`) serves every service of the home at once.

A certificate of your own authority (Caddy's `tls internal`) would have to be installed on each phone: not tried.

## 4. The reverse proxy: HTTPS and the sign-in

The service trusts one thing: a connection from the address of `proxies` that carries the header `Remote-User`, the
user the proxy signed in. So the proxy must (1) sign in before anything, (2) remove any `Remote-User` a client sent,
(3) let three public files through without sign-in: the manifest of the page and its two icons, which the browser
fetches without the session to install the page as an application.

Tried with Caddy 2 and [Authelia](https://www.authelia.com/) 4.39 (a passkey on the phone, registered once in its
portal). The part of the `Caddyfile`, Authelia running beside it as `authelia:9091`:

```
# The identity headers a client sends are always removed: otherwise anyone could claim to be signed in.
(strip_client_identity) {
	request_header -Remote-User
	request_header -Remote-Groups
	request_header -Remote-Email
	request_header -Remote-Name
}

# Authelia checks the session, then gives the user in Remote-User. « route » keeps the written order: without it
# Caddy runs request_header after forward_auth, and removes the Remote-User that Authelia has just set.
(protected) {
	route {
		import strip_client_identity
		forward_auth authelia:9091 {
			uri /api/authz/forward-auth
			copy_headers Remote-User Remote-Groups Remote-Email Remote-Name
		}
	}
}

conversation.example.invalid {
	tls /certs/example.crt /certs/example.key
	@installable path /static/v2/conversation.webmanifest /static/v2/conversation-192.png /static/v2/conversation-512.png
	handle @installable {
		import strip_client_identity
		reverse_proxy 192.0.2.20:4420
	}
	handle {
		import protected
		reverse_proxy 192.0.2.20:4420
	}
}
```

Check, from a computer of the home: `https://conversation.example.invalid` shows the sign-in page of Authelia;
`curl -si -H "Remote-User: me" https://conversation.example.invalid/` is sent to it too (a forged user opens nothing);
`https://conversation.example.invalid/static/v2/conversation.webmanifest` answers without sign-in.

Two traps are written in this file: the identity headers a client sends are always removed (otherwise anyone would
say they are signed in), and `route` keeps the order written (without it, Caddy also removes the `Remote-User`
Authelia has just set).

## 5. The VPN

So that the phone reaches the proxy from outside, without opening the proxy to the Internet. Tried with
[WireGuard](https://www.wireguard.com/) on a machine of the home: the router forwards one UDP port (51820) to it, its
firewall lets the phones of the tunnel reach only what they need: here the proxy, on port 443.

The configuration of the phone (application WireGuard, a tunnel scanned as a QR code), with the four settings that
mobile data needed here:

```
[Interface]
PrivateKey = <the key of the phone, made for it>
Address = <the address of the phone in the tunnel>/32
DNS = 1.1.1.1, 8.8.8.8
MTU = 1280

[Peer]
PublicKey = <the key of the VPN machine>
Endpoint = <the public address of the home>:51820
AllowedIPs = 192.0.2.10/32
PersistentKeepalive = 25
```

- **`MTU = 1280`.** With the automatic one (1420), on mobile data, an HTTPS page loaded without end and the sign-in
  failed: the small packets passed, not the certificate.
- **`DNS`.** The operator's DNS did not always give the private address of the name: a tab already open worked, any
  new connection timed out without sending anything into the tunnel. A private DNS imposed in the settings of Android
  comes first: leave it on automatic.
- **`PersistentKeepalive = 25`**, and in Android, the battery of WireGuard **unrestricted** and the VPN **always on**:
  otherwise the tunnel falls asleep with the phone.
- **Leave the tunnel on**, at home too. Each time it is switched, the network of the phone changes and the pages
  already open stay on the old one (`ERR_NETWORK_CHANGED`).

## 6. On the phone

1. The tunnel on, open `https://conversation.example.invalid` in Chrome: the sign-in of the proxy, then the start
   screen of the Conversation.
2. **⋮ › Add to home screen › Install.** The page becomes an application: its icon (two bubbles), no address bar. When
   the session of the proxy has expired, it opens on the sign-in first.
3. At the first turn, allow the microphone.

A conversation ends with « End », when the application is closed, or by itself after 15 minutes without a turn
(`idle_end_min` of the `conversation` table).

## 7. The translated voice (optional)

The translation said aloud by the phone, with the voice of the one who spoke, cloned from their own turns. Without a
graphics card: [Pocket TTS](https://github.com/kyutai-labs/pocket-tts) on the processor, for English, French, German,
Spanish, Italian, Portuguese and Dutch.

**With the installer.** This way of running has no Settings page, so it is the command:

```
.venv/bin/python -m subtitles.setup --install pocket-tts          # says what it would download, where, under which licence
.venv/bin/python -m subtitles.setup --install pocket-tts --yes    # does it
```

It makes a Python environment of its own in `~/.config/subtitles/models` (torch without CUDA on a machine without
an NVIDIA card: about 0.3 GB in all), with the versions the measures were made with, and writes the voice engine in
`config.json` (`voices`, and `voice_engine` of `conversation`). Tried on Windows and on Linux inside WSL 2, with an NVIDIA card and as a machine without one installs it: the voice says a sentence on the processor.

**By hand**, in the environment of the service (the way that was tried on this server), with the same versions (`-c`:
the file that gives every package they bring the version the installer was tried with):

```
.venv/bin/pip install -c subtitles/models-constraints.txt torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu    # torch without CUDA: gigabytes less
.venv/bin/pip install -c subtitles/models-constraints.txt pocket-tts==4.0.1 soundfile==0.14.0 num2words==0.5.14
```

**Cloning a voice needs an account; the neutral voice does not.** The model that clones a voice is under conditions
on Hugging Face: accept them on the page of [kyutai/pocket-tts](https://huggingface.co/kyutai/pocket-tts) with your
account, then give a read token of that account to `hf auth login` (`.venv/bin/hf`, or
`~/.config/subtitles/models/env/bin/hf` with the installer). Without it, only the neutral voice speaks. The models
are downloaded at the first conversation in each language.

Then, in `config.json` (the installer wrote `voices` already; by hand, write it too):

```json
  "voices": [
    {"id": "pocket", "type": "pocket", "name": "Pocket TTS", "command": ["/home/you/dl-sub-dub/.venv/bin/python"]}
  ],
  "conversation": {"keep": false, "voice": true, "voice_engine": "pocket", "voice_fallback": "",
                   "other_voice": "neutral"},
```

`"other_voice": "neutral"`: the person in front of you is said with a neutral voice unless they agree to theirs being
cloned (a box of the start screen); yours is always cloned. Restart the service
(`systemctl --user restart dl-sub-dub`).

Measured on the 4th-generation Core i5: the model of a language loaded in 5 s (once a conversation, while you speak),
a voice prepared in 3 s, then a sentence said about twice as fast as its length (0.7 to 1.9 s for 1.4 to 4 s of
voice). A faster voice, and a closer one, is OmniVoice on a graphics card (README, "Dubbing").

## 8. What is kept

Nothing by default with `"keep": false`: the sounds the translated voice works from (the recording a voice is cloned from, the sentences said) are in a temporary folder, removed two minutes after the end of the conversation. A conversation whose box is ticked is written in
`<output_dir>/Conversations/<date>.txt`, on the server. To get it where you read your notes, `hand_to` gives it to a
command of yours at its end, then removes it from the server once the command succeeded
([reference, "Conversation"](reference.md#conversation): `hand_to`, `hand_to_name`). Tried: a script that sends it by
`ssh` to a folder shared with the computer, under a key that can do only that.

## 9. Update

```
cd ~/dl-sub-dub && git pull
.venv/bin/pip install ".[claude]"
systemctl --user restart dl-sub-dub
```

## When it does not work

| What you see | Why, and what to do |
|---|---|
| The service does not start | `journalctl --user -u dl-sub-dub -n 20` says which setting is refused (`listen` without `only`, a proxy or a name; an unknown `only`; a proxy that is not an IP address). |
| A turn fails: « plain-text key refused » | `key` holds the key itself: put where it is instead (`file:…`, `env:…`, step 1). |
| 403 through the proxy | The address the service sees is not in `proxies`, the proxy sent no `Remote-User` (the `route` of step 4), or the name the phone opens is not in `names` (the short way: `names` of `config.json` still holds the example). |
| On mobile data, the page loads without end | The MTU of the tunnel (step 5). |
| A new tab times out, an old one works | The DNS of the tunnel (step 5). |
| The tunnel is on, nothing passes | Switch it off and on again; on the VPN machine, `wg show` gives the last handshake of each phone. |
| « Install » is missing, or a mere shortcut is made that opens the browser | The browser did not get the manifest: let the three public paths through the proxy without sign-in (step 4). |
| No microphone | The page is not `https://`, or the microphone was refused once: allow it again in the settings of the site, in the browser. |
| The translation is not said | The page says why: the engine is not installed, the terms of the model are not accepted, the language is not one of the seven. |

## What protects it

The service has no sign-in and no encryption of its own: both are the proxy's. It accepts the proxy alone, only with
the user it signed in, only under the names of `names`, and serves nothing but the Conversation. Keep the proxy
behind the VPN rather than on the Internet. In the short way, Tailscale is the proxy and the VPN: it comes from
`127.0.0.1`, no user is asked, and every device of your Tailscale network opens the page. More:
[SECURITY.md](../SECURITY.md), "The Conversation from a phone".
