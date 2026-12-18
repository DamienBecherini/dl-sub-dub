# The Conversation on a phone, in a container

The Conversation tab of dl-sub-dub alone, for a phone (what it is and everything around it: [docs/phone.md](../docs/phone.md)),
built and run by Docker instead of installed by hand. Two ways, one compose file each:

| File | Who gives HTTPS and decides who opens the page | Settings to start from |
|---|---|---|
| `compose.yaml` | Tailscale: the devices of your Tailscale network, under a name it gives, with its certificate | `config.tailscale.json` |
| `compose.proxy.yaml` | A reverse proxy of your own that signs the user in, behind your VPN (docs/phone.md, steps 3 to 5) | `config.proxy.json` |

```
cd docker
mkdir -p data/config/subtitles
cp config.tailscale.json data/config/subtitles/config.json     # or config.proxy.json; then edit it: names, the transcription server
cp .env.example .env && chmod 600 .env                         # then fill it: the key of the translator, your account (id -u, id -g)
docker compose up -d --build                                   # or: docker compose -f compose.proxy.yaml up -d --build
```

- **Everything of the service that lasts is in `data/`**, a folder of yours: the settings, the kept conversations, the
  voice models. The place of the machine in your Tailscale network and the models of the transcription server are in
  Docker volumes (`tailscale`, `models`).
  The image holds no key, no name and no model.
- **`names`** in the settings is the name the phone opens: with Tailscale, `<TS_HOSTNAME>.<your network>.ts.net`
  (shown in the admin console of Tailscale, where HTTPS certificates must be switched on); with your proxy, the name
  it serves. With your proxy, **`proxies`** is the address the service sees it come from.
- **The port, with your proxy** (`compose.proxy.yaml`): it is published on this machine only (`127.0.0.1:4420`), for
  a proxy that runs here too. For a proxy on another machine, set `CONVERSATION_BIND` in `.env` to the address of this
  machine on the network the proxy comes through, **and close the port to every other machine with the firewall of
  this one**. The service lets a request in when it comes from the address of `proxies` and carries the user the proxy
  signed in (`Remote-User`): it believes that header from that address alone, and cannot check more. Behind Docker,
  the address it sees is not always the caller's: with Docker Desktop, rootless Docker, or a proxy on the same machine,
  every request comes from the address of Docker's own network, so anyone who reaches the port counts as the proxy.
  Published on `0.0.0.0` without a firewall, any machine of the network would open the page by sending that header
  itself. Check it: from another machine than the proxy, `curl -si -H "Remote-User: me" http://<this machine>:4420/`
  must not answer.
- **The transcription server**: its address in the settings, or `COMPOSE_PROFILES=transcription` in `.env` to run
  [transcription-handy-like](https://github.com/DamienBecherini/transcription-handy-like) here too, from its
  repository cloned beside this one.
- **The translated voice**: `VOICE=1` in `.env` (the image goes from 0.9 to 2.5 GB), the `voices` and `conversation`
  tables of docs/phone.md, step 7, with `"command": ["python"]`, and once
  `docker compose run --rm dl-sub-dub hf auth login` (the terms of the model accepted on Hugging Face first).
- **Update**: `git pull`, then `docker compose up -d --build`.

## What was tried

In November 2026, with Docker 29 and Compose 5:

- **`compose.yaml`, from a phone**: in a Debian 13 container (unprivileged LXC, nothing added on its host) on a small
  home server (4th-generation Core i5), the image with the voice; an Android phone with Tailscale and Chrome, on
  mobile data and on the home network: the page opened and installed on the home screen, a conversation translated
  by the Claude API and said aloud (the first sentence in each language after 8 to 10 s, the time to load its model,
  then about a second). The transcription server was another machine of the home.
- **`compose.proxy.yaml`, without a phone** (Linux in WSL 2, this machine standing for the proxy): the page given to
  the proxy with its signed-in user, refused without one, under another name or from another site, the settings
  answering 404.
- The image built without and with the voice; the service running as the account of the host.
- **In December 2026** (Docker Desktop on Windows), once the packages of the voice came at the versions of the
  installer and the port of `compose.proxy.yaml` was published on `127.0.0.1`: the image built again without and with
  the voice (0.9 and 2.5 GB), Pocket TTS saying a sentence inside it, the service healthy and answering on
  `127.0.0.1`, refusing a caller that is not the proxy. No conversation from a phone was made again.

Not tried: `compose.proxy.yaml` behind a real proxy and from a phone (the same service installed by hand was:
docs/phone.md), the `transcription` profile, an iPhone.
