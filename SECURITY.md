# Security

**English** · [Français](SECURITY.fr.md)

dl-sub-dub runs on your machine, for you alone. Its page is served by a small local service; it reads videos, calls the
engines you chose, and writes subtitles and dubbed tracks next to your videos. This page lists what protects you, your
keys and your machine, where it lives in the code, and what it does not cover.

## At a glance

| Risk | What stops it | Where |
|---|---|---|
| Another computer reaches the service | It listens on `127.0.0.1` only, unless `[web]` opens the Conversation tab alone to a proxy that signs the user in (see The network) | [`web/server.py`](subtitles/web/server.py), `serve`; [`web/remote.py`](subtitles/web/remote.py) |
| A website you visit drives the API (CSRF) | `POST`/`PUT` carrying the `Origin` of another site are refused; so is any request the browser marks as made by another site (`Sec-Fetch-Site`) | `Handler._foreign` |
| A website sends a form that reads as JSON | A body is read as JSON only when the request says so (`Content-Type: application/json`), which a page of another site cannot send without asking the service first; anything else is refused (415). A second lock after `Origin` | [`web/router.py`](subtitles/web/router.py), `Request.json` |
| A website reaches the service through its own name (DNS rebinding) | Any `Host` other than `127.0.0.1` or `localhost` on the port is refused (the names of `[web] names` are accepted too when the Conversation is opened from a phone) | `Handler._foreign` |
| A website shows the page in a hidden frame and steers your clicks (clickjacking) | `X-Frame-Options: DENY` and `frame-ancestors 'none'` on every answer | `Handler._security_headers` |
| A website reads the answers of the API | No CORS header is ever sent: the browser keeps them from other sites | `Handler._send` |
| An API key written in clear text in a file | Refused: a key is a reference, `env:NAME`, `file:/path` or `sops:/file.env#NAME`, read only when used | [`config.py`](subtitles/config.py), `save`, `resolve_key` |
| A file named `.mp4` that is a program | Media files are only read (ffprobe, ffmpeg); **Open** plays only video and sound extensions, through the system's player | [`web/desktop.py`](subtitles/web/desktop.py), `open_path`, `PLAYABLE` |
| A command built from a name or a title | Every program is started with a list of arguments, never through a shell | everywhere `subprocess` is used |
| The site of a video gives a trapped language code (`../../x`) to one of its tracks | The code names a file and goes into options of yt-dlp: only a plain code (letters, digits, hyphens) is accepted, the other tracks are not offered | [`tracks.py`](subtitles/tracks.py), `is_language` |
| A language asked for that is a path (`?language=../../x`) | It names the file of the translation kept: only a plain code is accepted, the same rule | [`web/routes/projects.py`](subtitles/web/routes/projects.py), `item_subtitles` |
| A list of files sent in place of a sound (the Conversation) | ffmpeg is told what a sound may be (WebM, Ogg, MP4, WAV, MP3, FLAC) and to read that file alone: a playlist or a list of files is refused, not followed to what it names | [`web/conversation.py`](subtitles/web/conversation.py), `SOUND_ALONE` |
| A program named like one of ours (`ffmpeg.exe`) in the folder the tool is started from | Windows looks in the current folder first: here a program is looked for in the `PATH` only, and Windows is told the same for what is started by its name | [`programs.py`](subtitles/programs.py) |
| A path that climbs out of the page's folder | Static files are served only from inside `web/static/` | [`web/routes/pages.py`](subtitles/web/routes/pages.py), `static_file` |
| A file dropped on the page overwrites another | Only its name is kept (no folder), and it goes into the output folder; a different file of that name stays, the copy takes "name (2).ext" | [`web/routes/videos.py`](subtitles/web/routes/videos.py), `upload_file`, `free_name` |
| A file dropped on the page fills the disk | The page says where it will be copied and how much room is left, and asks first; the service refuses a copy the disk has no room for | [`web/routes/videos.py`](subtitles/web/routes/videos.py), `upload_room`, `upload_file` |
| A title, a log line or a subtitle that holds HTML | The page writes text, never HTML: Preact escapes it; the only HTML comes from the tool's own catalogs | [`web/static/v2/`](subtitles/web/static/v2/) |
| A script slipped into the page anyway | A strict Content Security Policy: only the service's own script files run (no inline code, no eval, nothing from elsewhere), and the page talks only to the service | `CSP` in `web/server.py` |
| A request too large | JSON bodies over 5 MB are refused | [`web/router.py`](subtitles/web/router.py), `Request.json` |
| A full disk, a file cut in the middle | Free space checked before a download and before an MKV, with a clear message | [`space.py`](subtitles/space.py) |
| An old yt-dlp, or one replaced behind your back | Its age is read from its own version (nothing asked on the network); the update runs only on your click, with `yt-dlp -U`, which downloads its official build from its GitHub releases and checks it; never during a download; installed with pip or a package, only the command is shown | [`ytdlp.py`](subtitles/ytdlp.py) |
| Another program asks for the text of videos (`/api/transcripts`) | A named token per program, its value only in a file readable by you; allowed sites only, no generic extractor, no address of your machine or network; a quota per program; one request at a time, stopped from the page | [`transcripts/`](subtitles/transcripts/), [`web/transcript_jobs.py`](subtitles/web/transcript_jobs.py) |
| A service left running | It stops by itself after an hour without activity (setting), and, started by the application, once its window is closed and its work done (`POST /api/window`, under the same protections as every `POST`) | [`web/idle.py`](subtitles/web/idle.py) |

## The network

- **Local only, by default.** The service binds `127.0.0.1:4420`. Nothing on your network can open it.
- **The Conversation from a phone** (off by default; docs/reference.md, "The Conversation from a phone"). With
  `[web] listen` set elsewhere, the service refuses to start unless `only = "conversation"`, `proxies` and `names`
  are set. Then only the Conversation tab is served (the projects, the settings, the files of the machine answer 404,
  to this machine too), only the listed proxies may connect, and only with the user they signed in (`Remote-User`; the manifest of the page and its two icons, public, excepted);
  the listed names are accepted in `Host` and in an `https://` `Origin`, no other. The encryption and the sign-in are
  the proxy's: put it behind a VPN rather than on the Internet. A proxy on the machine of the service itself (Tailscale
  beside it in a container: docs/phone.md, "The short way") comes from `127.0.0.1`, which the service always accepts:
  no signed-in user is asked then, and that proxy alone decides who opens the page (every device of your Tailscale
  network; never switch Funnel on). The service believes `Remote-User` from the address of `proxies` and cannot check
  more: nothing else must be able to reach its port from that address. In a container the port is published on its
  machine alone by default, because Docker may show every caller under one address ([docker/README.md](docker/README.md)). Everything else, to use it from another
  machine you would have to expose it yourself, which this tool does not do and does not recommend.
- **Requests from web pages.** A page you visit in your browser can send requests to `127.0.0.1`. Four locks stop it:
  - **Origin.** A browser always sends `Origin` with a `POST` or `PUT`. One from another site is refused before any
    route runs. Scripts and the command line send no `Origin` and are not concerned.
  - **Sec-Fetch-Site.** The browser itself says who made a request. One made by another site, or by another port of
    this computer, is refused, reading included; only opening the page from a link stays possible.
  - **Host.** A site can make its own name point to `127.0.0.1` (DNS rebinding) to look like the same origin. Its
    requests still carry its name in `Host`, which is refused.
  - **Frames.** The page refuses to be shown inside another site, so no click there can land on a button here.
- **Content Security Policy.** Every answer carries `default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data: https:; manifest-src 'self'`… The page has no inline script nor inline handler (the theme and the size are set by `static/boot.js`), so even text that would get past the escaping could not run, nor send anything elsewhere. Pictures may come from `https:` sites: the thumbnails of the video addresses.
- **No reading by other sites.** Without CORS headers, the browser hides every answer of the API from other origins.

## Your keys

- **Never in clear text.** The settings refuse a plain key: a translator or a transcription server takes a
  *reference* (`env:ANTHROPIC_API_KEY`, `file:C:/keys/claude.txt`, `sops:D:/secrets/ai.env#KEY`). The key is read
  at the moment of a call, and `sops` is started with a list of arguments.
- **What the page and the API show** is the reference, never the key.
- **The agent procedure** ([AGENTS.md](AGENTS.md)) forbids an AI agent to write a key in a file or in the
  conversation, and asks before anything that needs a password, an account or a paid service.

## Files and programs

- **Media are data.** Videos and sounds are read by ffprobe, ffmpeg and yt-dlp, never executed. A program renamed
  `.mp4` makes the step fail with a "file not readable" message.
- **Open** plays only a file whose extension is a video or a sound (`.mp4 .mkv .webm .mov .avi .m4a .mp3 .opus .ogg
  .wav .flac`), in the default player: on Windows, `os.startfile` picks the program from the extension, so an
  `.mp4` goes to the video player. Showing a folder uses the file manager with the path as an argument.
- **No shell.** yt-dlp, ffmpeg, ffprobe, PowerShell (dialog boxes), osascript, zenity, kdialog, sops, WSL and the
  dubbing worker are started with argument lists. The PowerShell of the dialog boxes reads the starting folder, its
  title and its filter from its environment, and the AppleScript of macOS gets them as arguments: never pasted into
  code (PowerShell also ends a quoted string at a typographic apostrophe, as in a folder « d’été »).
- **Addresses.** Only `http://` and `https://` addresses go to yt-dlp, after its options and after `--`: an entry
  cannot become an option. The address written in a video file (the one it was downloaded from) is contacted only if you ask for the
  tracks of its site.
- **What the site of a video says is data.** Its title names the file: yt-dlp replaces the characters a disk
  refuses, and the tool cuts it to the length a file name accepts. The language code of a track is checked before it
  names a file.
- **Your files are left alone.** The cleanup touches only the working folder `.work/` (audio extracted, copies,
  logs, and, if you ask, whole folders of old videos). Subtitles, videos and MKVs next to your videos are never
  deleted. A subtitle file you edited by hand is not overwritten unless you ask to redo it.

## Other programs

An agent or a script can ask for the text of a video (`/api/transcripts`, contract in the
[reference](docs/reference.md#for-other-programs-the-text-of-a-video)). That makes your machine work without the page,
so:

- **A token per program**, in `Authorization: Bearer`, created by `--token-add <name>` or in Settings > Other programs.
  Its value is written once in a file only you can read (`0600`; on Windows, in your user folder), never shown nor logged;
  the program reads it by a reference (`file:…`), as the keys of the engines. The service keeps only its SHA-256. A
  program sees only its own requests. The token names the program (the journal, the quota) and keeps a program that does
  not know it from asking by mistake; it is not yet a wall (see below).
- **The addresses**: `http(s)` only, without a user name, on the usual ports; a site of the allowed list; the name is
  resolved, and a single address of your machine or of your local network is enough to refuse it. yt-dlp runs without
  its generic extractor, which would open any page: only the extractors of known sites read the address. The
  transcription server of your settings is not concerned (it may be on another machine of your home).
- **Not your accounts**: none of the yt-dlp options of your settings, and `--no-cookies-from-browser --no-cookies
  --no-exec --no-download-archive --no-sponsorblock` after the configuration file of yt-dlp.
- **Limits**: a quota per program, per hour and per day (every request that goes to the site, its subtitles included),
  the longest work (the transcription estimated before any download), a time limit per step, a lower priority for yt-dlp and ffmpeg.
- **One heavy work at a time**: reading a site is light; downloading and transcribing the sound take the same turn as the
  tasks of the page, only when the page has nothing running or waiting. The page shows the request with **Stop**, which
  kills the processes and closes the connection to the server even if the program never comes back; the working folder
  (the sound alone) is deleted whatever the end, and at the start of the service.
- **What it answers**: the text, the title and the description of the site, never a path of your machine nor the output
  of yt-dlp. They are data: a program that reads them must not take them for instructions (vault-watch-agent puts them
  between tags).

## What leaves your machine

- **To the transcription server you set**: the audio of each video, of each turn of a conversation, of each sentence
  of a listening. Run it at home (the recommended server runs on
  your computer or your home server); over the local network it travels as you configured it (`http://` on a LAN).
- **To the translator you set**: the text of the subtitles. A local model keeps everything at home; an API (Claude or
  another) receives the text, over HTTPS, under its own terms. The AI review, when you turn it on, sends that text to
  the model chosen for it, and the question "which language is spoken?" of a doubtful video sends about 1,500
  characters of its transcription to the model you pick there. With a paid model, a project stops before spending and
  shows its estimate, whatever the order of the work, unless you said not to be asked again for that project; the
  command line does not ask (the command is the go-ahead).
- **To the sites of the videos**: what yt-dlp asks, as when you watch them; cookies only if you added
  `--cookies-from-browser` yourself.
- **To Hugging Face**: the download of the voice models at first use (dubbing, translated voice), each at a fixed
  revision: the speaker model of the dubbing and the neutral voice of Pocket TTS in the code, the models of Pocket
  TTS in its package. An engine you write by hand with the name of a model (`k2-fsa/OmniVoice`) takes its latest
  version. The token of your account is used only to clone a voice with Pocket TTS (its ready-made voice needs none).
  You give it with `hf auth login` in the environment of the engine, or in the field the page shows where a cloning is
  asked for: the token then goes to that environment by the standard input of a program (never on a command line),
  the `huggingface_hub` package keeps it in its own folder, and dl-sub-dub writes it neither in its settings nor in a
  log. That field and its routes are not served to another device.
- **When you install a model from Settings › Installation** (or `python -m subtitles.setup --install`), and only
  then: its packages from PyPI and PyTorch's own index, at the versions `subtitles/models.toml` names; its model from
  Hugging Face, at a pinned revision; the file of the prints of the voices from its repository, kept only if its
  SHA-256 is the one expected. The page says the size and the licence first. The packages these pull in come at the
  versions of `subtitles/models-constraints.txt`, the ones the installer was tried with. None is checked against a
  known print (pip's `--require-hashes`): a package replaced on its index under the same version would be installed.
- **To Tailscale**, only in the short way of the phone (docs/phone.md): an account there,
  and the page carried through its network, encrypted between your devices.
- **Nothing else**: no telemetry, no account for the tool itself, no update check.

## Your rights over the videos

Only process videos you have the right to use, and only clone a voice (dubbing) with that right too. The tool does
not check it for you: a dubbing says the translation with a neutral voice, and clones the voices of a video only for a
project (or a video) where you ticked that the people heard agree. A voice is personal data; that box is your word.

In a conversation, your voice is cloned to say your translation; the voice of the person in front of you only as the
settings say (`other_voice`: neutral unless they agree, the default; or cloned: ask them first, the model of Pocket TTS
requires their explicit consent). What the translated voice needs
of the voices (the recording a voice is cloned from, the sentences said) lives in a temporary folder, removed two
minutes after the end of the conversation; no recording of a person said with the neutral voice is kept. The sounds
of the turns are kept only when you ask (off by default).

Around the table, the people you name can be recognised the next days, if you tick the box: what is kept is a print of
256 numbers a person, never their sound nor their sentences, removed 7 days after it was first kept
([docs/table.md](docs/table.md)). A voice is a personal thing: tell the people at the table, and tick it only if
they agree.

## What it does not protect against

- **A program already running on your machine** under your account can call the API like the page does (no
  `Origin`): the service trusts your session, as any local tool does. The token of the other programs does not change
  that: such a program can read its file, and the other routes stay open.
- **A redirection made by an allowed site.** The address asked by another program is checked, not where an extractor of
  that site may be sent afterwards.
- **A transcription server that does not watch the connection.** Stopping a request of another program (or a task)
  while it transcribes closes the connection; transcription-handy-like then stops, another server may finish its work
  first, and on Windows the request ends only with its answer.
- **A flaw in ffmpeg, yt-dlp or your video player** that a crafted file would use. Keep them up to date
  (`yt-dlp -U`, your package manager, VLC's updates).
- **The settings themselves.** A command you write in the settings (a transcription server started on demand, the
  Python of the dubbing, options of yt-dlp, the command a conversation's text is handed to) is run as written: it is yours.
- **The local network.** The audio sent to a transcription server over `http://` can be read on that network.
- **A project file written by someone else.** `dl-sub-dub.project.json` holds paths and settings, used as yours: a
  path to a network share is contacted, for instance. Open only your own projects.
- **An AI assistant connected through MCP** acts with your rights, as the page does. The titles of the videos it
  reads come from the sites: they are data, not instructions, and it is up to the assistant to treat them so.

## Reporting a problem

**Give my opinion**, in the page, prepares the report and sends nothing itself: an issue of the repository for an
opinion, a bug or an idea, and for a security flaw the private report of the repository (Security tab, « Report a
vulnerability »), never a public issue, or an e-mail to the author. What it attaches is shown before: the version, and
only if you tick it the system, Python and the kinds of the engines (local or remote, their type), never a path, an
address or a name (`GET /api/about`). Without the page: open an issue, use the private report of the Security tab, or
write to the author through [damien.becherini.fr](https://damien.becherini.fr).
