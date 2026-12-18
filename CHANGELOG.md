# Changelog

## Unreleased

- **Settings › Installation no longer offers to install a small model your settings already have**, installed
  another way (by hand, in WSL): it says « already set up » and which engine, instead of an Install button.
- **A project chooses the voice engine that dubs it**, among those of Settings › Voice that can dub (a list in
  its dubbing settings, `--dub-engine` on the command line); by default the one of the settings, as before.
- **A dubbing no longer clones a voice unless you say the people heard agree.** By default one neutral voice says
  the translation, whatever the engine: OmniVoice cloned the voices of every video before. **Clone the original
  voices**, in the settings of a project (always in sight above its list), is your word that the people heard agree (a voice is personal
  data); a video can do otherwise than its project in its Dubbing tab, and the line of each video says the voice its
  dubbing will have. `--clone-voices` on the command line. A project made before gets the neutral voice until its box
  is ticked.
- **Dubbing without a graphics card, with Pocket TTS.** It can be chosen for « Dubbing of the videos » (Settings ›
  Voice), and the installer gives it that role when no other engine dubs (demucs comes with it; where demucs does
  not install, Linux on ARM, Pocket TTS is installed all the same and only speaks). Seven languages; a sentence too
  long for its subtitle is said up to 1.35 times faster, and the log counts those that still run over. Tried for
  real on a Core Ultra 9 285H, processor alone: about 30 s for a video of 38 s with its neutral voice, about 1 min 20
  with the voices cloned (inside WSL 2); OmniVoice takes 18 min there. The advice of Settings › Installation gives
  Pocket TTS for the videos on a machine without an NVIDIA card. A dubbing on the processor no longer waits for the
  graphics card nor frees it.
- **Pocket TTS says what its cloning waits for.** Cloning a voice with it needs a Hugging Face account that accepted
  the conditions of its model, and the machine signed in. Where a cloning is asked for (a project, a video, the
  start of a Conversation, Settings › Installation), the page now says which step is missing, with its link, the
  command for a terminal, a field for a read token and a button to check again; a sentence of a conversation that
  could not be cloned says what to do, not the message of the engine. The token goes to the environment of the engine
  and is kept neither in the settings nor in a log.
- **The title of a dubbed track names the engine that made it** (it always said OmniVoice), and so does the page.
- **`--measure videos` on a machine without a graphics card** said « OmniVoice · failed: no graphics card », though a
  dubbing works there: it now says that it dubs on the processor, slowly, and that Pocket TTS dubs without a card.

- **Security: a site you visit could make the service read a path of its choosing** (0.4.0 has it). Opening the page
  from a link of another site is allowed, and that exception covered the API too: a hidden frame could ask
  `/api/cleanup` or `/api/files/room` about a folder, and on Windows a network path there sends the print of the
  password of your session (NTLM) to the server it names. A navigation from another site now opens the pages only,
  never the API.
- **Security: the address given to `/api/youtube` was not checked** (0.4.0 has it): one starting with `--` was read by
  yt-dlp as an option. Only the page itself or a program of this machine could send it. It is refused now, and every
  address goes to yt-dlp after `--`.
- **Hardening** (second locks; nothing here was known to be used):
  - **A body read as JSON must say it is JSON**: a request whose `Content-Type` is not `application/json` is refused
    (415), whatever its origin. A script that posts with `curl -d` adds `-H "Content-Type: application/json"`; the
    page, the MCP server and the examples of the documentation already did.
  - `?language=` of `GET /api/projects/<id>/items/<item>/subtitles` takes a plain language code only: it names a file.
  - A sound sent to the Conversation is read as a sound (WebM, Ogg, MP4, WAV, MP3, FLAC) and from its file alone:
    ffmpeg no longer guesses among every format it knows, some of which read other files.
  - On Windows, a program (ffmpeg, yt-dlp, wsl…) is looked for in the `PATH`, never in the folder the tool is started
    from (`subtitles/programs.py`).
  - What a voice downloads at its first use is a fixed version: the speaker model of the dubbing, the voices of Kyutai.
  - `docker/compose.proxy.yaml` publishes the port on its machine alone (`127.0.0.1`) by default: with a proxy on
    another machine, set `CONVERSATION_BIND` in `.env` and close the port to the others (docker/README.md). The
    packages of `VOICE=1` are at the versions of the installer.
- **Python 3.12 or later** (it was 3.11). The small models cannot be installed with Python 3.11 at the versions they
  were tried with (librosa 1.0.1, which « who speaks » needs, has no version for it), and nothing was ever run with
  it but the tests. Debian 12, whose Python is 3.11: the container, or a newer Python.
- **An installation brings what it was tried with**: every package it installs comes at the version of
  `subtitles/models-constraints.txt`, not only the ones `models.toml` names. Pocket TTS installed from the page did
  not start: it asks for `tokenizers` without a version, and its version 1.0 no longer has what Pocket TTS calls.
  The commands given to do it by hand and the container (`VOICE=1`) use the same file. The three models were
  installed for real and started, from the page on Windows and from the command line on Linux (WSL 2), with the
  NVIDIA card and as a machine without one installs them (PyTorch without CUDA: Pocket TTS and « who speaks » run on
  the processor, OmniVoice speaks live with a graphics card only); the page
  stopped an installation under way and took it up again. The question asked before an installation speaks of
  PyTorch only when it is still to come; an installation stopped is said stopped, by the name of its model, and no
  longer failed (`state: "stopped"` of `GET /api/setup/install`); a model installed no longer shows a size to download.
- **`--measure videos` measures what a project does**: the voice that dubs (it measured the voice of the
  Conversation), and one step at a time on a card that cannot hold the translation model and the dubbing together.
- **Settings › Installation** says what there is to download for each model advised; the page reloads after an
  installation however short, and writes the date of the last review in its own language, on the right day. The
  report asks each address once and every part at once: a server of the network that is off no longer holds it for
  12 s. `python -m subtitles.setup --help` says what each option does.
- **Linux: the graphics chips have their names** (read from `pci.ids`; they were all "Intel", "AMD" or "NVIDIA"),
  so that a model advised for a given chip (Cohere Transcribe on an Intel Arc) is advised there too. Read on a real
  list of chips, not tried on a Linux machine with that chip.
- **Settings › Installation, and `python -m subtitles.setup`: which models for this machine, and what is ready.**
  The tool reads the machine (processor, RAM, each graphics chip, free disk), says for each tab what is ready and what
  is missing, and advises a set of models for the videos, a conversation and Around the table, with how far to trust
  it: measured on a machine like this one, published by the authors, or computed and never run. The model servers
  that already answer (llama.cpp, PolyStrata, Ollama, LM Studio, a transcription server) are listed with a **Use**
  button. The small models (Pocket TTS, OmniVoice, who speaks) are installed from the page or with `--install`, in
  a Python environment of their own, at pinned versions, after saying the size, the folder and the licence. The
  models and what each takes are data (`subtitles/models.toml`). Guide: docs/models.md, with two diagrams
  (`docs/diagrams.py`). Routes: `GET /api/setup`, `POST /api/setup/use`, `POST /api/setup/install` (`GET`: where it
  stands; `…/stop`).
- **`python -m subtitles.setup --measure <tab>`**: the engines of a tab run as the tab runs them, on a spoken sentence
  and five written ones, the times of each and the memory of the graphics card at its highest: whether the set fits.
- **The graphics card is watched under a local model the tool started**: the model is stopped before the card
  reaches the temperature where it slows itself down, and the page says why. Nothing to set, the card gives its own
  margin; NVIDIA cards that report it.
- **Windows without WSL**: the voices, who speaks and the dubbing were tried there. The dubbing froze for ever on
  Windows outside WSL (a thread waiting on the standard input blocked the load of a library); fixed.
- **Pocket TTS without a Hugging Face account**: the neutral voice falls back on a ready-made voice when the model
  that clones is refused. Cloning a voice still needs its conditions accepted.
- **A fourth tab, Around the table** (being tried): several people around you speak another language, the microphone of
  the computer listens without a break, each sentence is a bubble in the order they come, then its translation as it is
  written, a colour a person. The people are found from their voices, newcomers too, and named with a click. A button or
  the space bar held: what you say is translated and said aloud. Everything can run on the machine, without internet: a
  local translator with a `command` is started with the listening and stopped with it. The sound is never kept; the
  text and the prints of the voices named only if asked, these 7 days at most, with a button that removes them all.
  Each sentence is transcribed with the ten seconds before it, which a short one needs to be understood.
  What you say is said with a neutral voice, or yours, from what you say or from a recording made beforehand,
  changed on the page at any time.
  Optional dependency `table`, settings `[table]`, guide: docs/table.md. Routes: `GET` and `POST /api/table`, then
  `/api/table/<id>/events`, `talk`, `voice`, `pause`, `name`, `say/<n>`, `stop`, and `POST /api/table/voices/forget`.
- **Downloads: the original sound, not an automatic dubbing.** YouTube adds automatic dubbings (often in English) to
  videos and may mark one as the default track, which yt-dlp took: a French video came down in English. The format
  asks for the track noted "original" first, then falls back as before (other sites). What the site says of the video
  gives the language of its original track as the spoken one (yt-dlp gives the default track's). The sound limit goes
  from 128 to 160 kb/s by default: the best sound of YouTube (Opus, 251) is some 130 kb/s, so 128 left a poorer
  original track or the dubbed one.
- **Downloads on hold when yt-dlp cannot solve YouTube's challenge.** When YouTube changes its player, an older
  yt-dlp warns "n challenge solving failed" and goes on slowed down (some 300 KB/s) or in a poorer format. The
  download now stops at that warning, before its first byte (partial files deleted), the video goes back to do, and
  no other download starts: the page says why, shows the message of yt-dlp, and offers **Update and resume** (`yt-dlp
  -U`; already up to date: no fix yet, said so, with **Try again**) or **Go on all the same** (until the service
  restarts). `POST /api/ytdlp/hold`, `ytdlp_hold` in the summary of a project.
- **A local translator with a `command` is started on demand in every tab**, and stopped at the end if it was started
  there: only Around the table did it, Conversation said that the server did not answer. Its `extra` fields are sent
  everywhere too.
- **One large model at a time on the graphics card.** `engine` in the entry of a translator: which model its
  supervision starts, when it has several; another one already running is left alone and named, a refusal gives its
  reason, and the two directions of a video call no longer ask twice. Its `command` is used when the supervision does
  not answer. Beside a local translation model, on a card under 16 GB, OmniVoice leaves its place to the other voice
  engine in the Conversation and the video calls; it no longer loads on a card already taken.
- **Saving the Settings keeps what the page does not show** of an engine (`command` of a translator, `cwd`, `extra`,
  `engine`…): they were lost.
- **The text of a video for other programs: the end of a request is said once nothing is left of it.** It said `done`,
  `failed` or `cancelled` a moment before its folder was deleted and its turn given back: a request sent at once could
  find the place still taken.
- **The language of the interface changes at once** in Conversation, Video calls and listening and Around the table: the
  texts stayed in the language before until the page was reloaded.
- **Packaging**: the licence written as an SPDX expression (`license = "MIT"`, `license-files`), which setuptools 77
  and later expect; the table form it warned about stops building on 2027-02-18. The description of the package says
  the three uses, as the repository does (it spoke of videos only).

## 0.4.0 (2026-11-30)

Three tabs: the Conversation, face to face, also on a phone; video calls and listening (alpha); videos and files, audio files included.

- **The Conversation: a sound shared with another application**, on the end screen: next to each ▶ (what was said, its
  translation said), a button hands the sound to the share sheet of the device (a messaging application…) with the
  sentence as its text; a browser that cannot share a file saves it. The service makes an M4A of it first
  (`POST /api/conversation/shareable`, nothing kept), which these applications play. Tried from an Android phone.
- **README: the three tabs**, not the first one only: an introduction by what the tool is for (three uses, one a tab),
  what the repository shows moved to « Development », the video calls said to be in alpha; the tabs from the top, a section with a screenshot for each (the
  Conversation on a phone too), the Conversation and the video calls as their own subsections of « Use », what the
  voice, the video calls and the phone need. Screenshots taken again (the home and its tabs, the voice engines).
- **The Conversation on a phone: the ▶ buttons are round**: under a finger every button is given 44px of height, which
  made them ovals; they are a little larger there, and the area around them answers too.
- **The Conversation: the voice of the person in front of you is neutral unless they agree**, by default (`other_voice`
  of the `[conversation]` table was « cloned », with a reminder to tell them): a box of the start screen, « they agree to
  their voice being cloned ». A request to `POST /api/conversation` gets their voice only with `clone_other: true`.
  Settings already saved keep what they say.
- **The Conversation: nothing of a voice stays after it.** The sounds the translated voice works from (the recording
  each voice is cloned from, the sentences said) stayed in their temporary folder until the next conversation: for good
  on a service that never stops. They are now removed two minutes after the end; the turn being handled goes once
  handled; and no recording is kept of a person said with the neutral voice.
- **The Conversation on a phone**: a second way to run the service, on a machine of the home that stays on. With
  `[web] only = "conversation"`, `listen`, `names` and `proxies`, it serves the Conversation tab alone (the projects,
  the settings and the files answer 404), to a reverse proxy alone, only with the user that proxy signed in
  (`Remote-User`) and under the names listed; HTTPS and the sign-in are the proxy's. The page installs on the home
  screen of the phone as an application (a manifest, an icon). A conversation ends by itself when its page is closed or
  after `idle_end_min` without a turn (15 min), and `hand_to` gives a kept conversation to a command of yours at its
  end, then removes it from the server. Nothing changes on a computer: the default is still this machine only. The
  installation step by step, as tried on a small home server and an Android phone (Caddy, Authelia, WireGuard,
  Pocket TTS on the processor for the voice): docs/phone.md. **In a container** (`docker/`): a Dockerfile and two
  compose files, the short way with Tailscale (the VPN, the name and its certificate at once: no domain name, no port
  forwarded, no proxy) or behind a proxy of your own; everything that lasts in one folder, nothing of the user in the
  image.
- **Video calls and listening**, the third tab of the page: your microphone and the sound of the computer (a video call
  application, a video) listened to by the service, each sentence cut at the silences, transcribed and shown at once, then
  translated as it is written (about a second after its end with Claude Code: one `claude` kept open per direction, Sonnet,
  a relief that takes over every 40 sentences or when one stops); the text kept as a .txt, never the sound. The others'
  sound that your microphone hears again (a headset that leaks, speakers) is taken out of it by the echo cancellation
  of WebRTC, your voice kept even over theirs. **Your voice for the others**: each of your sentences, translated, said
  with your voice cloned into the virtual cable VB-CABLE, that the meeting app takes as its microphone (the voice
  engines of the Conversation); on Windows the cable is made the microphone of the computer meanwhile and yours given
  back at the end, so a meeting app left on its default microphone needs no setting. **Their voice in your headset**: each of their sentences, translated, said in your
  language into your headset (a neutral voice, or theirs cloned if they agreed), taken out of what is listened to by
  subtraction (each voice found in it, fitted, subtracted: their words under it kept whole, which the echo cancellation
  did not), the video call lowered to half meanwhile (Windows, pycaw); switched on and off during the listening from the
  page or the subtitles window, silent once it stops; said faster when behind, the engine warmed up at once; a sentence of theirs that is our voice come back (a headset's audio enhancements) dropped, never said again. Tried on Windows only (not on macOS nor Linux, where the video
  call is not lowered); on Windows 10 version 2004 or later the default output is listened to without the service's
  own sound (process loopback), so a headset's audio enhancements do not matter, and your microphone is given on
  cleaned while our voice speaks. Needs SoundCard, pywebrtc-audio and soxr (`pip install ".[live]"`); the tools for a video
  call step by step: docs/video-calls.md. **Subtitles on top**: what the others say, translated, in a small window
  kept above the video call, opened by the service from any browser (drawn by Qt: no frame, seen through; `pip install ".[overlay]"`), each
  sentence appearing letter by letter or as chosen, gone after 10 s, the window closed with the listening; Settings ›
  Video calls and listening, with a preview, and its own controls. Stopping a listening asks first.
- **A run keeps its videos**: those ticked when it is launched. A video added or ticked while it goes on was taken by
  it (its download started within a second); it now waits for the next run, and its line says so. Run from its line, it
  starts at once and joins the run. The videos of a run are kept with the project: a run resumed after a restart is the
  same.
- **Voice engines** (Settings › Engines › Voice): a list like the translators, OmniVoice (graphics card) and Pocket TTS
  (processor), each with its command, its model or its neutral voice, and **Test** (it says a sentence); who does what:
  the dubbing (an OmniVoice, or none: the box « Dubbing enabled » is gone), the Conversation and its fallback, which no
  longer need the dubbing. The start screen of the Conversation chooses Automatic or one engine alone. The settings
  written before keep working: the `[dubbing]` table gives the engines until the list is saved.
- **One service at a time**: a second `python -m subtitles.web` on the same folder, even on another port, refuses to
  start, names the one already there (port, pid) and ends with the code 4; the application uses the one there.
- **The text of a video**: the graphics card full, taken by another program, ends a request with `gpu_busy` (try again
  later; `free_mb` when the server is on this PC), no longer with a failure without a reason. Its limit is the
  estimated work, no longer the length of the video (`max_work_min`, 60 min, Settings › Other programs): the duration
  by the measured speed of the transcription engine, only when the sound must be transcribed (`too_long`: `work_s`,
  `max_work_s`, `duration_s`; `max_duration_min` and `max_duration_s` are gone).
- **Settings in groups**: Videos and files (New projects, Downloads, Subtitle layout, Other programs),
  Conversation, Engines shared by every tab (Transcription, Translation, Voice: the category Dubbing renamed) and
  General. **Conversation › What is kept**: the boxes ticked at the start of a conversation (the text; the sounds,
  off by default), the sounds kept by every conversation counted, their folder opened, all of them to the recycle
  bin in two clicks (the texts stay). The start screen of the Conversation tab takes the languages, the
  microphone and the translator of the last conversation, and links to its settings.
- **Conversation**, a second tab of the page: someone in front of you who speaks another language. Each one speaks
  in turn, holding their button (or the space bar for you, Enter for the other person); released, the sentence is
  transcribed and translated into the other's language with the turns before as context. One screen: the last
  sentence in large, in the language of the one who listens, the ones before in small above, a button per person
  at the bottom; **Full screen** if wanted. The microphone of the browser, the transcription server and the
  translator of the settings (a paid one only with the agreement, its cost shown); the conversation kept as a `.txt`
  if asked, its sounds too if asked apart (to the recycle bin from the end screen); ▶ plays a turn again. The translation said aloud, with the voice of the one who
  spoke cloned from what they just said: OmniVoice on the graphics card (the model kept loaded for the whole
  conversation: under a second a sentence), Pocket TTS on the processor when the card cannot; never a synthetic
  voice of the system. The voice of the person in front of you cloned (they are told) or neutral unless they agree
  (Settings › Conversation); its speaker before the translation while it is made
  and said by itself, then ▶ as for every sound heard again (■ while it plays). The end screen of a conversation shows its
  actions first, the turns under them; the Settings opened from the Conversation tab go back to it, its choices kept. Tabs on the home page: **Videos and files**, **Conversation**.
- **Audio files** (a podcast, an interview): added alone or found in a folder (but not an audio file that belongs
  to another one of the folder: a track next to its video, a dubbed version next to its sound). Their line says
  **audio**, its menu **Open** and **Open the dubbed version**, its Information a waveform instead of a picture.
  - Their plain text too, next to their subtitles (`<name>.<language>.txt`, in paragraphs): a box of the project,
    ticked by default (`audio_text`; Settings, New projects).
  - Dubbed: their dubbed versions next to them (`<name>.<language>.m4a`), or one `<name>.multi.mka` with every track
    (`audio_output`, for the project, a file, or New projects); never replaced.
- **Information**: the rate (kbit/s) and the sample rate (kHz) of each audio track, videos included.
- **Dubbing**: the engine named by its name (« Engine: OmniVoice »), its model in the bubble; a local folder
  showed only its last word.
- **Command line**: `python -m subtitles` and `python -m subtitles.web --token-add` write in UTF-8, so their accents
  survive a pipe on Windows (Git Bash showed « parl�e »).
- **The text of a video for other programs**: an agent (the first one is
  [vault-watch-agent](https://github.com/DamienBecherini/vault-watch-agent)), an assistant or a script asks for the text
  of one video of a site, with the time of each line, in its spoken language: the subtitles written on the site,
  otherwise those it generates (each line given once), otherwise its sound alone transcribed by the server of the
  settings. Nothing is translated, no project is made. `POST /api/transcripts`, `GET /api/transcripts/<id>`,
  `POST /api/transcripts/<id>/cancel`, contract 1 (`transcript_contract` in `/api/health`), and the MCP tools
  `get_transcript`, `transcript_status`, `cancel_transcript`.
  - A named token per program (`python -m subtitles.web --token-add <name>`, or Settings > Other programs): its value
    only in a file readable by the user, read by its reference.
  - Allowed sites only (PeerTube instances added by hand), yt-dlp without its generic extractor, never an address of the
    machine or of the local network, never the user's cookies nor yt-dlp options; a quota per program, a limit on the
    estimated work (see above), a time limit per step, a lower priority.
  - One request at a time, sharing the turn of the tasks: if the page works, a request that needs the transcription
    server ends `busy` instead of waiting; while it transcribes, a task of the page waits for its turn. Stopped at once
    from the page (**Stop**, on a band that says which program works) or by the program; nothing left on the disk.
  - A cache of the texts, and the journal of the requests in Settings > Other programs.

## 0.3.4 (2026-11-21)

A button to give your opinion, report a bug or suggest an idea, from the page.

- **Give my opinion**, in the header and at the bottom of the page, as in vault-watch and ia-on-prem: a note out of
  five, an opinion, a bug or an idea, all optional. The tool sends nothing: it opens a GitHub issue already filled in
  (the form `.github/ISSUE_TEMPLATE/feedback.yml`), an e-mail, or copies the text, and shows before what will be sent.
  Nothing of the user's work goes with it; the technical information (system, Python, window or browser, the kinds of
  the engines: `GET /api/about`) only when ticked. A security flaw goes to the private report of the repository,
  never to a public issue. Settings, Application: the button of the header can be hidden (`web.feedback_button`);
  it stays at the bottom.

## 0.3.3 (2026-11-21)

The sure fixes of the AI review applied without asking, for a language you do not read; a video goes on by itself
once its names are decided; the choices of New projects followed by the work; and what must always hold tested
whatever the order of the clicks, which found and fixed several defects of the flow.

- The sure fixes of the AI review can be applied without asking, for a video in a language you do not read (you could
  not judge the proposals) or a long project: the box "Apply the sure fixes without asking me", under the AI review of
  a project, off by default (Settings, New projects, for the default). The names and the lines the model says sure
  are accepted without stopping the project; never a removed line, nor a name the model could not identify. The other
  proposals are not applied: they stay to decide and the project does not wait for them. What was applied is listed
  above the videos with its reasons, and "Undo" takes a fix back. A paid model still asks for its cost first. Mind
  that the confidence is what the model says of itself: a small local model is also wrong with confidence. API:
  `review_auto` in the settings of a project, `applied` in `GET /api/projects/<id>/review`, `undo` in
  `POST /api/projects/<id>/validate`.
- The choices of Settings > New projects were shown on a new project but not followed by the work: the order "video by
  video", the AI review and its model, the pause before a free translation, the dubbed track alone and the MKV in
  place of the video (only the Dubbing box was). They are now written in the project when the page or an assistant
  makes it, and the project does what it shows; a change of the Settings no longer changes what older projects show.
- A video asked to be made again whose names or fixes were decided at its pause was transcribed a second time, and
  the fixes just accepted were lost: its subtitles are now cut again from the transcription just made.
- Once the names (or the lines) proposed by the AI review are decided, the video goes on by itself when what follows is
  free. Before, it waited for a second click in the go-ahead panel, which also offered another model: in one project,
  a video that stopped for its names could end translated by another model than the others. A paid translation, or the
  pause asked before a free one, still asks first.
- "Do not ask me again before spending in this project" now lasts until the service stops: it is not written in the
  project any more, so a restart (or the stop of the service after a while without activity) asks again. The command
  line still gives its go-ahead for its own run.
- A go-ahead given for videos run on their own, from their line, gives the model chosen to these videos, not to the
  whole project (the next videos of the project keep its translator).
- The button at the bottom says "Resume" only on a project run then paused or stopped. A video run on its own, from its
  line, no longer turns "Run" into "Resume", nor the state of the project into "paused".
- Fixed: video by video, cancelling the video that waited for the go-ahead ended the project, the next videos never
  done; a project waiting for the go-ahead after its last waiting video was translated from its line kept asking for a
  go-ahead with nothing to accept; a finished project with a video ticked again said "done"; while a video ran on its
  own, a project with another video waiting for the go-ahead said "in progress" next to the go-ahead panel.
- What must always hold, whatever the order of the clicks, is tested (`tests/test_invariants.py`, Hypothesis): the
  invariants validated (no paid model without a go-ahead, a video that waits can always be unblocked, "Resume" only
  after a pause, the state shown tells the truth…), checked after each action of sequences of user actions drawn at
  random, on the real service. It found the defects above.

## 0.3.2 (2026-11-20)

A language the engine does not know is said before anything is spent on it, the spoken language is found among 25
languages, a video run on its own is told by its project, the settings can live in a folder of your choice, and the
page is tested in a real browser.

- The settings, the history, the measured speeds and the last project can move to a folder of your choice (one
  that is backed up, for instance): Settings > Folders > "Folder of the settings and the history". Nothing is
  overwritten, the service uses the new folder at once, and `%LOCALAPPDATA%\subtitles` keeps only what belongs to
  the machine (log, window, thumbnails) and `location.json`, which names that folder.
- A doubtful language is said before anything is spent on it. When few words of a transcription are function words
  of its language (under 12 %, when a right one has 15 % or more: measured on 286 real transcriptions), the engine
  probably does not know the language spoken and wrote it by ear: the video of a project waits, even before free
  models, and the go-ahead panel shows the measure with "Cancel this video", a model to ask which language it hears
  (`POST /api/tasks/<id>/language`), or going on anyway. Before, a video in Arabic transcribed by an engine for
  European languages was found "Italian", reviewed and translated as such.
- The spoken language is found among the 25 languages of Parakeet (7 before): the lists of function words are now
  files, one a language (`subtitles/function_words/<code>.txt`), each with what was measured for it. You add a
  language or replace a list with a file of the same shape in the folder `function_words` of your settings folder,
  read at once: an engine that knows other languages needs their lists. `python -m subtitles.language <file> [code]`
  measures a text against the lists (reference, "The lists of function words").
- A video run on its own, from its line, in a project that does not run (finished, paused, never run), is now told
  by the project too. While it is at work, Run waits ("Nothing else to run") instead of offering the step already
  running, and a finished project says "in progress". When it stops before a paid model, the go-ahead panel with the
  estimated cost is shown above the list as for a whole project (before, only the log of the video said it), the
  project says "waiting for your go-ahead", a notification is sent, and "See the request" in the bottom bar brings the
  panel into sight.
- The button of a line that waits ("Give the go-ahead…", formerly "Translate") first shows what it starts and what
  it costs for that video, and asks: a paid model no longer starts from a click that did not show its cost.
- A project paused or never run says "in progress" too while a video run from its line is at work (it said
  "paused"). A project paused while it translates stays "paused": it no longer shows the go-ahead again for the
  videos that already had it and wait for their turn.
- A cost is written the same way everywhere, on the page and in the logs, as the language writes it: "≈ 0,37 $" in
  French, "≈ $0.37" in English, and "< 0,01 $" for what costs less than a cent.
- Tests of the page in a real browser (Playwright, `pip install ".[ui]"`), run by the CI in a job of their own: what
  waits for your go-ahead, then the paths of a user on real small videos, from a video added on the page to its
  subtitles, its dubbing and its MKV.
- On a busy machine the page could miss one of its scripts or an answer, and stay empty or stale: the service kept
  only 5 connections waiting, where the page opens more at once. It keeps 128.
- The go-ahead panel said "1 videos transcribed": it says "1 video(s)".

## 0.3.1 (2026-11-17)

- A fix accepted after the translation now reaches the translation made by an earlier version too (one that did not
  keep its originals): its lines are compared with the subtitles cut without the accepted fixes, and those that differ
  are translated again. Before, such a translation was kept as it was.
- A dubbed voice made before its translation changed is made again, and the MKV with it ("the translation changed
  since the voice was made" in the log). A chain of steps asked again for a video (Subtitles then Dubbing) makes again
  its steps already done instead of skipping them. Not for a video whose MKV replaced the original file.

## 0.3.0 (2026-11-17)

The AI review of whole videos, by any model of the Settings or by an assistant through the MCP server; Claude Code
of the machine as a translator, on a Claude subscription; and a paid model that always asks first.

- Full AI review of a video, optional, before the translation: besides the proper names, a model reads every
  subtitle in order and proposes the lines to fix (a word heard wrong, a number, a sentence never said), each with its
  reason. You accept, retouch or refuse them in the page; the accepted ones replace the words of the line before the
  subtitles are cut and translated (`transcription.json` is never rewritten). The review of a project is now a choice:
  none, the names, full (a project or settings with `review = true` read as "the names").
- The model that reviews is any translator of the Settings (Claude, a local model, a model on another machine, an
  OpenAI-compatible API), chosen for the project (`review_engine`) with a default for new projects. Without a choice: a
  Claude translator if there is one, as before, otherwise the translator of the project (before, no Claude translator
  meant no review).
- Claude Code as a translator (type `claude_code`), for the review and the translation: when Claude Code is installed
  on the machine and signed in with a Claude subscription, the Settings propose to add it. It then works without an
  API key and without a bill (the usage counts in the limits of the subscription; the estimate is in tokens), so the
  project does not stop for a cost. It runs bare (no tools, none of the user's hooks, instructions or MCP servers, no
  conversation kept) and is refused when Claude Code is signed in otherwise (it would be billed). Without a choice, the
  review prefers it to the paid Claude API. Measured 17/11/2026 on a French episode of 613 subtitles: full review by
  Sonnet at a medium effort in 8 s, 12 lines proposed, about 14,000 tokens. API: `GET /api/claude-code`.
- A paid model always asks first, whatever the order of the work: the project stops before a review or a translation
  by a paid model and shows its estimated cost for each model (the review can be given to another model or dropped
  there). Before, video by video, a video continued on its own or retried, and the review of the names, ran a paid
  model without a question. "Do not ask me again before spending in this project", in the go-ahead panel, ends the
  questions for one project; it is the only way: the pause setting "Never" is gone (a project or settings with
  `pause = false` read as not set), and the box of a project now only makes a free translation wait too. The command
  line still runs without a question (the command is the go-ahead), and a script says `spend_agreed`.
- What the review proposes (names, lines) always waits for your decision before the translation: before, with a free
  translator, the translation went on without waiting for the names. Video by video, the project now stops at each
  video that waits, and the next ones wait for it.
- The AI review is among the quick settings of a project (none, names, full; the model that reviews unfolds in place),
  and one video can have its own (its Subtitles tab).
- The effort of the AI review is set per Claude translator (Settings, "Effort for the AI review", medium by default;
  `review_effort`), and the estimate follows it. Measured on a noisy French episode of 613 subtitles: Sonnet 5.5 at
  medium proposes 9 lines (0.04 $), at high 30 (0.08 $); Opus 5.5 at high 48 (0.18 $).
- An AI assistant can review a video itself through the MCP server: `get_subtitles` (the subtitles of a video,
  numbered, in the spoken language or a translation with its original), `propose_corrections` (lines to fix, kept under
  the rules of the AI review; they arrive on the page, even open, and wait for your decision there) and
  `pending_corrections`. API: `GET /api/projects/<id>/items/<video>/subtitles`, `POST …/items/<video>/corrections`.
- A fix accepted after the translation (or a name validated after it) is now translated too: when the Subtitles step of
  the video runs again, only the lines whose original changed are translated again (the originals of a translation are
  kept in `translation.<language>.source.json`). Before, the translation kept its old line.
- What the review proposes is decided before the go-ahead: while proposals wait, their panel is shown alone ("Validate
  and go on"), and the go-ahead for the translation comes once they are decided. Before, both panels were shown, the
  go-ahead above, and translating first left everything unfixed. "Later" goes on without deciding (nothing is fixed, the
  proposals stay under the go-ahead).
- API: `GET /api/projects/<id>/review` also gives the lines to check (`corrections`), `POST …/validate` takes them
  (`lines`), `GET …/estimate` says what the videos wait for (`waits`) and the estimate of the review (`review`), `POST
  …/translate` takes `review`, `review_engine` and `spend_agreed`.

## 0.2.0 (2026-11-17)

An application of its own, Run that does what is ticked, and the project file in a new form (schema 2): a project
saved by this version is refused by 0.1.0, with a clear message.

- One dialog box at a time (File…, Folder…, List of addresses…, Open a project, the folders of the Settings): the
  clicks while one is open are ignored, and the service refuses a second one (409, from another tab or page) and
  brings the first to the front, instead of piling boxes up.
- Run says "Nothing to run" and waits when nothing ticked is left to do (every box unticked, or the steps ticked all
  done); it named the steps done and started and stopped at once.
- Run runs what is ticked: the steps of a project are the columns ticked for at least one video (each step for the
  videos ticked for it), and nothing else. Ticking the column of the dubbing (or one video) after the project was made
  without it now dubs with Run, once the subtitles are made; before, Run did only the steps chosen in a folded
  "Steps" block of the settings of the project, and a box ticked outside them was dashed and left aside. That block and
  the dashed boxes are gone. A new video is ticked for the steps of the project. The project file is schema 2: a
  project written before is read with its videos unticked for the steps it did not run. `POST
  /api/projects/<id>/stages` ticks those steps for every video ticked (with the steps they need: the download of an
  address to subtitle).
- dl-sub-dub as an application: `python -m subtitles.app` opens the page in a window of its own, with its icon, and
  starts the service without a console if it does not run; `--shortcut` creates the shortcut (Windows Start menu,
  Linux menu of the applications; `desktop` on the desktop too, `remove` removes them). Closing the window stops the
  service as soon as its work is done (`POST /api/window`); a service started otherwise is used and left running. A
  second start brings the window to the front. Optional: `pip install ".[app]"` (pywebview, and pywin32 on Windows);
  without it, the page opens in the browser.
- A line of the list that could not be read (the service stopped or restarting, a site that did not answer) has a
  Retry button: the line is read again and its videos take its place. On a phone, such a line shows its title, its
  message in full, then Retry (its title disappeared and its buttons fell on a row of their own).
- The cards of the compact list on a phone: the step boxes first, the action of the line after them. The action stays
  at the end of the row of boxes while it fits, and goes alone to the next row otherwise; it no longer takes a column
  of its own, which pushed the third box to a second row (at 360 px, the three boxes now fit on one row).

## 0.1.0 (2026-11-17)

First public version.

- One vocabulary: what the code, the API and the texts still called a "batch" is a project. The routes
  `/api/batches/…` are `/api/projects/…` (`GET /api/projects` lists them, `POST /api/projects` takes the settings of
  the project too and runs it with `start`, so a script still needs one request); `--new-batch` is `--new-project`;
  the Local service module says "video 3/22" where it said "batch 3/22". An old `subtitles.batch.json` is still read
  as a project. The 313 texts of the old page that no code named, and its style rules, are gone.
- Code, no change of use: a step of a video is a state machine (`Item.apply`, a table of events; an event heard too
  late, such as a Stop after a Cancel, changes nothing); what can be done now (the buttons of a line, what a step
  lacks, what Run takes) is decided once by the service (`project/rules.py`) and shown by the page, which worked it
  out again on its side; the flags slipped into option dictionaries are named fields, and the state of the graphics
  card is no longer written in the project file; the stream of a project to the page sleeps until the project changes
  instead of comparing its summary twice a second.
- Code, no change of use: the two longest files are cut by what each part does. `web/orchestrator.py` (1,300 lines)
  keeps the commands of a project, on `scheduler.py` (what starts and when), `fetching.py` (downloads, sites,
  tracks), `observed.py` (what the disk shows done), `card.py` (the graphics card), `last_project.py` and
  `project/choices.py`. `web/server.py` (1,300 lines) keeps the checks of each request; the routes are in
  `web/routes/`, one file per family of addresses. The style sheet of the page (700 lines) is five files by part of
  the page, written with the nesting of CSS; the page looks the same to the pixel.
- On a phone, the mark of a video's own settings stays on the row of its title, and the head of the compact list holds
  on one row (the steps as icons, a (?) that names them).
- A stopped dubbing takes its sentences again: each one is written as it is made, so a resume makes only those left
  (it started again from the first sentence: up to 13 minutes of graphics card for an episode).
- A French video with only French asked says "no other language to dub" on its line, as its mark did (it said "no
  translation"); what a step lacks has its full sentence in a bubble on the line too. The notice of addresses that
  cannot be subtitled before being downloaded counts those addresses only (it also counted videos waiting for their
  subtitles before a dubbing).
- Downloads: the title is cut in the name of the file to what a disk holds (180 bytes; shorter on Windows in a folder
  with a long path), where a long title, or one of 80 Japanese characters, failed with "File name too long"; a name
  still too long says so on the line. Stopping a project keeps the partial files of its downloads, and they resume
  where they stopped (they started again from zero). Adding the address a file of the project comes from says which
  file it is, instead of downloading a second copy.
- Several dubbed languages: while the first voice was put together with the background, the line said "about 14 s"
  (that mixing alone) with two voices still to dub, its ring fell back to almost empty, and the next voices kept the
  label of the mixing with no time left. The time left now counts the voices still to dub, the ring keeps its place,
  and the line says which voice it is on ("Dubbing (voice 2 of 3)").
- Dubbing: the voice separated from the background is made once per video and shared by the dubbed languages (it was
  made again for each language, about 2 minutes each on a graphics card, and after a stop when the languages had
  changed); it is deleted, with what a stopped language left, once every voice asked is made.
- The Run and Resume button names the steps with work left, as the state of each step of each video says (stopped
  during the dubbing, it said "Resume: Download + Subtitles + Dubbing" with the first two done).
- Stop during a dubbing takes effect at once: the request was only looked at when the dubbing program wrote its next
  line (every 25 sentences: up to half a minute, the fan still blowing), and a separation under way went on. The
  cancellation is now heard by listeners (`cancellation.py`): what waits for yt-dlp, the dubbing program or the
  transcription request is told the moment it is asked, instead of looking at a flag twice a second.
- The current tab of a line looks like a tab: its colour above it, a tinted background; the others answer to the pointer.
- The tabs of a line have the icon of their step before their name; on a phone only the icons, the current tab
  keeping its name (the five names wrapped on two rows).
- The log of a line follows the step that starts (unfolded during the subtitles, it kept showing them while the
  dubbing ran), and the step whose log is shown is marked.
- Cleanup: a stopped dubbing keeps only the separated voice, which a resume takes again; its other temporary files
  go when it is stopped (they stayed on the disk for good when it was never resumed: 1.5 GB for a 50-minute video).
  "Clean now" removes the separated voice too, and its sizes count these files.
- The languages of the subtitles and of the dubbed voices are locked while a video is being subtitled or dubbed (on
  the page, and refused by the service): that video kept the languages it started with, so a language added meanwhile
  left it done without it.
- Security: the language code of a track, given by the site of the video, is checked before it names a file or goes to
  yt-dlp (a code such as `../../x` would have written the track outside the folder); the partial files a project file
  names are deleted only in the folder of the project.
- Docs and help bubbles checked again: the English reference follows the French one, the dubbing no longer said to need
  an NVIDIA card, the WSL box of the dubbing explained as it works (the command itself starts with `wsl`), the original
  video said to go to the recycle bin (not deleted) when the MKV takes its place.
- Dubbing: where the voice models run is chosen (`[dubbing] device`: automatic, an NVIDIA card, an Apple chip, the
  processor alone), no longer CUDA only; measured on the processor: about 30 times slower. MKV tracks named in their
  own language, the dubbed voice saying what made it. A video whose file is gone says so on its line; adding a video
  already in the project says which line holds it. THIRD_PARTY_NOTICES in French.
- MKV: a picture kept as a video track of one frame (an MKV made by an earlier version, used as the source of a
  new dubbing) is a cover too and is no longer copied as a track: the added voices and subtitles went to the end of
  the file and played silent.
- THIRD_PARTY_NOTICES.md: the licences of the engines the tool calls. README: the languages each engine handles, how
  to uninstall, a phone screenshot. A path too long for Windows is said (ffmpeg wrote nothing and said nothing).
- The README rethought: what the tool does, what it needs, how to install it, how to connect the engines, how to use
  it, what is worth knowing, troubleshooting; the detail in `docs/reference.md`, the presentation merged into the
  README. AGENTS.md: an optional Dubbing step (the environment, the settings, the licences: the voice model of
  OmniVoice is under CC BY-NC).
- A video file whose address is known (yt-dlp writes it in the file; otherwise "Give its address…" in its ▾) has
  the Download tab too: what its site offers, read only when asked, and audio tracks or subtitles of the site added
  to the file without downloading the video again.
- An MCP server (`python -m subtitles.mcp_server`, standard library only) over the local API: an AI assistant
  (Claude Desktop, Claude Code, a voice assistant) makes projects, runs their steps or those of one video, follows them,
  and asks before a paid translation.
- Several dubbed languages: tick them or type their codes, for the project and for a video ("as the project" by
  default). One dubbed voice per language, all in the MKV, each named; a language not among the subtitles is added to
  them and translated first. A voice already made is kept: a language added later makes the MKV again with every voice
  (or adds the new one to a video the MKV replaced). The estimate counts one dubbing per language. A language chosen
  but not translated is said in the log, no longer replaced by another one.
  Ticking a dubbed language ticks it in the subtitles too (of the video, or of the project), so it is seen.
  Taking off the subtitles a language that is also dubbed asks first: take it off the dubbing too, keep the dubbing
  (its translation still made for the voice), or cancel.
- A video with settings of its own shows a small icon after its title (which ones in its bubble, a click opens their
  tab) instead of the words "own settings". An unticked line dims its content, not its ▾ menu (it was see-through
  and under the next lines).
- Each line has a ▾ next to its button: everything for this video alone (first the steps left in a row,
  Download + subtitle + dub or Subtitle + dub, each started when the one before ends; then download again with the quality and tracks
  of its tab, add tracks, subtitle again, dub or dub again, open the video, the dubbed MKV or the folder; what is not
  possible greyed with the reason). A language added to a video done makes its subtitles (and dubbing) to do again: its
  translation is made, the rest kept. Downloads write their address in the video (yt-dlp `--embed-metadata`): the
  Information tab shows it as Source.
- Compact list in columns: above, All, and for each step a box that ticks the step for every video (a dash when only
  some) and its icon; on each line the box of the step under it and the mark of its state under the icon (a ring,
  filling while it runs, orange when transcribed but not yet translated, an hourglass, a warning, a green ring checked
  once done). A video already transcribed shows Translate instead of Subtitle. An unfolded line always has the tabs of
  its steps, ticked or not; a video may choose its own final file (MKV or the dubbed voice alone) and whether its MKV
  replaces it (asked first). Choosing a setting of its own in the tab of a step ticks that step for the video (not
  back to the project's, nor a step done or running). A step ticked for a video ticks the steps it needs and are not
  done (the dubbing its subtitles, the subtitles of an address its download); unticked, it unticks the steps that
  need it; Run also runs the steps before that ticked videos still need: nothing ticked waits for a step that will not
  run. Help bubbles sized to their text (a short one was placed too far left).
- Compact list (the default) or Detailed, a switch above the list kept in the browser: in Compact, one row a video in columns: the icon
  of each step once above its column (its name in its bubble), on each line the box of the video, a box per step and
  beside it the mark of its state (percent while it runs, hourglass, warning, pause; its words in its bubble, a target
  of its own so a tap reads it without ticking), a green mark once done; the box of the header ticks every video.
  Detailed keeps the named boxes.
- Calmer page: the steps run alone are in a ▾ next to Run (Only download, Only subtitle, Only dub, with what is left
  to do) instead of three buttons above the list; adding videos folds into **+ Add videos** once the project has some
  (a file dragged over the page opens it); the count, the progress and one Tick all / Untick all button on one row; a
  line has its title alone on the first row and the kind, duration, boxes (left, in columns) and button under it, the x
  away from the button; nothing shown for "to do" (the box ticked says it), a step done a green mark instead of its box (Run skips it; Open plays the furthest result). The name of the project in the header is plain text (Modify
  renames it). Run on two lines (the verb, the steps smaller), so the bar holds on one row; the button of a line right
  after its boxes, away from the x. A step that cannot start yet shows an hourglass in its box (red when it cannot
  happen), its reason in a bubble (hover or tap); the ▾ menu counts them too: "Only dub (1 to do · 2 ⧗)".
- One page instead of the Batch and the Workshop: the list, with what the Batch had (where the project stands above the
  list, 1 of 2 finished and the time left). The running step of a line shows its percent and time left in its cell, with
  a thin bar. A video file has an **Information** tab (a picture made by ffmpeg, title, duration, size, quality, audio
  tracks and subtitles inside, subtitle files next to it; `GET /api/projects/{id}/items/{item}/media` and `/thumbnail`).
  A video can choose its own transcription server and translator (Subtitles tab of its line); a line with settings of
  its own is marked. The order of the work also next to Run; an Open button for the folder of the project. A paused
  translation resumes with the languages of its video (it took the project's).
- Translation: the chunks of a video can be sent several at once (translator field `chunks_at_once`, Settings
  "Chunks sent at once"); the first chunk of each wave keeps the lines translated before it as context, the others
  get the original lines before them. With a local llama.cpp started with `--parallel 4 --kv-unified`, measured on
  200 subtitles: 86-96 s one at a time, 60 s two at once, 50 s four at once.
- The spoken language, when it is not given and its common words do not tell it (another language than the seven
  known, a short or mixed text), is asked to the translator (a language model, which reads the subtitles anyway)
  from a sample, before translating: the subtitles of the spoken language get its code instead of `xx`, kept in
  `language.json` of the working folder.
- yt-dlp too old: past 60 days (or 14 when a download failed) the page says so and offers the update. yt-dlp's
  own builds (`.exe`, the single Unix file, in WSL too) update themselves: the service runs `yt-dlp -U` and the
  page shows its log live; installed with pip, pipx, Homebrew or a package, the command to run is shown. Never
  during a download. The Settings show the version and its age (`GET /api/ytdlp`, `POST /api/ytdlp/update`).
- Notifications: a bell in the header, off by default. The browser asks its permission only on a click on it, never
  again once refused (the bell then says how to allow it in the browser). When on, the end of a project, a video in
  error and a decision waiting (the cost of a paid translation) are notified while the page is not in sight. The
  bell can be hidden in the Settings (`web.notify_button`).
- Before Run: the time the steps ticked would take, from the speed measured on this machine (or announced in the
  settings) and the duration of each video, its detail per step in a bubble (downloads and videos of unknown duration
  not counted, and said so); the project summary gives the speeds (`rates`). The header stays on one line on wide
  screens (the name of the project gives way).
- Videos dropped on the page: a window says first that they will be copied (the browser does not give their path),
  where, their size and the room left on that disk, and offers to choose them in the file dialog instead (no copy),
  to paste their path, or to cancel. The service refuses a copy the disk has no room for (`GET /api/files/room`
  asks first; `PUT /api/files` answers 507).
- A strict Content Security Policy on every answer: only the service's own script files run (no inline code, no eval,
  nothing from elsewhere), the page talks only to the service, pictures from https: sites only (thumbnails). The
  pages hold no inline code any more (a test checks it).
- Themes: every palette of the Theme window can be changed (background, text, secondary text, accent; the other colours
  derived), and the user can make their own, listed with the light or dark palettes according to their background.
  While choosing, the contrasts are checked against WCAG (AAA, AA, large text only, not enough) with each pair and its
  ratio; saving is allowed anyway. A changed built-in palette has "Back to factory theme"; one's own theme can be
  deleted. Each palette shows its level. Kept in the browser and applied before the first paint (`static/boot.js`).
- Accessibility: two magnifiers (- and +) in the header of both pages make the whole page smaller or larger (80 to
  160 %, kept in the browser); on a touch screen or a phone width every target is at least 44 px, the boxes to tick
  larger, more space between a field and its buttons, the help bubbles with a 44 px touch area. The banner of the
  last project no longer overflows on a phone; the fold buttons have a name for screen readers. The theme and the
  size are set before the first paint by one script (`static/boot.js`) instead of inline code.

- SECURITY.md (and .fr): what protects the user, the keys and the machine, where, and what is not covered. Every answer
  forbids being framed by another site and type guessing (X-Frame-Options, frame-ancestors, nosniff, no referrer).
  Free space checked before a download (from its duration and height) and before an MKV, with a clear message.
- File... and List of addresses... take several files at once (Ctrl or Shift in the dialog box: Windows, zenity, kdialog,
  macOS); `POST /api/dialog` answers `paths` too.
- Settings: a **?** next to the fields explains them (the generation steps of the dubbing among them), on the page too;
  Cancel leaves the page; the bar Cancel / Save stays in sight under the header. A signature footer (author's site,
  repository). Cleanup: the dubbed voices as a category, the age of the logs in hours, days or months, limits of the
  whole working folder (`max_age_days`, `max_size_mb`: the oldest videos' folders go), the extracted audio removed when
  a video is cancelled or stopped too.
- The Batch shows the work in progress: the step of each video's task in words with its progress and time left
  (`work` of the project summary), the log of the video in progress unfolded, any row's log on a click. While a paused
  project finishes its videos, the page says so and offers Stop now; a project stopped stays paused (Resume), not new.
- Two modes on one project instead of the four step screens: the Batch (everything on one panel, then Run; a table of
  each video in each step once started) and the Workshop (one list, each video with its own boxes for the steps, its
  settings and its log). The first video read creates the project. The order of the work: step by step (the default)
  or video by video (`order` setting of the project, `--order videos` on the command line: each video dubbed right after its subtitles; no pause before the
  translation). A project made over finished videos reads "done", a new one "ready".
- The name and the folder of a project are chosen from the start (before anything is added, without waiting for the
  details of an address); once created, the project is renamed from its name in the header or Change in Select, and
  moved while nothing has started (`POST /api/projects/<id>/location`).
- While a project runs: Pause and Stop next to the run button (in its place), which reads Resume: … with its steps
  once paused; Cancel removed from the page (a cancelled project could not be run again; the API keeps it). The
  unfinished project offered in Select says the steps it resumes. A video ticked for download during a transcription
  starts at once (the downloads have a thread of their own), and the button of a step runs its videos left to do
  while the project runs (it was greyed).
- The page of the four steps is the page (`/`); the old page of batches and single videos is gone (its API stays).
  Settings have a page of their own (`/settings`), with the defaults of a new project and the dubbing; a project left
  unfinished is offered in Select, Open a project… opens one again (an old `subtitles.batch.json` too: it becomes a
  project, a finished one stays finished); every line has a Log tab (download, subtitles, dubbing).
- The project pushed to the page as soon as it changes (Server-Sent Events); the polling of a tab left open no longer
  keeps the service running.
- Command line: `--stages dl,sub,dub`, the four steps as on the page (`--project-dir`, `--name`, `--no-mkv`).
- `pip install .` ships the whole page (static/v2 and static/vendor were missing).
- docs/presentation.md: what the tool does, the loop, a project from start to end, what it measures, its choices and limits.
- Web interface and command line: one video, or a whole folder as a resumable batch.
- Transcription through any OpenAI-compatible server that returns word timestamps.
- Translation through a local LLM, the Claude API, any OpenAI-compatible API, or none.
- File pickers and "open folder" on Windows, macOS and Linux.
- Batches run several translations at once through a remote API, and show the time per video.
- Choose at the start: subtitles only, or subtitles with dubbing. Step-by-step batches, with a button to take one episode to the end first.
- AI review of proper names, validated by you before translation, and a glossary shared by the batch.
- Optional voice dubbing (off by default) and a multi-track MKV next to the video, which can replace the original once checked.
- Subtitle files edited by hand are no longer overwritten.
- Local JSON API documented in the README; the batch status shows the running video's actual step (transcription, translation…).
- English and French interface, task logs, error messages and command line; the page follows the browser language, a selector fixes it. Adding a language takes one file (`subtitles/locales/<code>.json`).
- Health endpoint `GET /api/health` following the "local service" contract v2: busy state, activity, remaining time, idle shutdown.
- Code, API, settings, command line options and data files in English: package `subtitles` (`python -m subtitles`), routes such as `/api/tasks` and `/api/batches`, `X-Language` header, `ui_language` setting, batch file `subtitles.batch.json`, working folders `.work/`. The French interface texts are unchanged.
- Web server: one function per route, declared with `@route("GET", "/api/tasks/{id}")`, and errors handled in one place. A malformed query (`?since=abc`) or an unreadable configuration now answers 400 instead of dropping the connection, and an answer sent before the request body is read is no longer lost on Windows.
- Security: the local API refuses requests from other websites (`Origin`) and DNS rebinding (`Host`). Before, a page open in the browser could make the service run a program or send a configured key to its own server.
- Playlists: the address of a playlist (YouTube playlist or channel, PeerTube channel…) is downloaded into a folder named after it, videos numbered in the order of the list, then processed as a batch like any folder. On the page, the preview offers **Download the playlist**; on the command line, a playlist address is enough (`--playlist` for the whole list from the address of one of its videos). Unavailable videos are skipped and reported; running it again resumes. A playlist address given as a single video is refused instead of downloading the whole list.
- Download settings (Settings > Downloads, `[youtube]` table): folder of the downloaded videos, maximum quality (1080p, sound up to 128 kb/s by default), merge into MP4, retries, other yt-dlp options. Video addresses tested with YouTube, Dailymotion, PeerTube and Arte.
- Batches: **Stop** pauses at once; the running video is interrupted within seconds and goes back to the list (what it finished is kept), instead of Cancel, which ends the batch. A transcription in progress is interrupted for real: the connection is closed, and transcription-handy-like stops between two chunks. A task stopped during translation is now cancelled, not in error.
- Theme window (🎨 in the header): mode (system, light, dark) and a palette per mode, five light and four dark (three without blue light), remembered in the browser. Phone header: title, theme, palettes and Settings on the first line, the title shortened if needed.
- A translation model on this machine and the dubbing share the graphics card: setting Graphics card (automatic from the check, together, or one AI at a time), Check the graphics card (loads the model, dubs a few seconds of a video of the project while it stays loaded, measures the memory: fits only with 512 MiB left at the peak, Windows overflowing into the RAM otherwise), and one at a time the card is freed before the dubbing: addresses of free_gpu (stop, then start once the dubbing is over), an Ollama model unloaded, or the project waits and the page asks to stop the model (Done, dub). A dubbing that runs out of memory says so on its line, with a button One AI at a time.
- Download screen: a download under way shows on its line a bar of one segment per part (video, each audio track, then the finishing) and the step in plain words: reading the site, pause asked by the site, video, audio, subtitles, merging, metadata, thumbnail, with the percentage, the size, the speed and the time left. The unfolded line has two tabs, Settings and Log: the log of yt-dlp as a terminal shows it (a progress line replaces the one before, the folder of the project written …/), opened first while the download runs or after an error, kept after the end until the service stops.
- Dubbing screen: the engine of the settings (or what is missing to use it), the dubbed language (the first one translated by default, or another one, for the project or for one video), an MKV with every track or the dubbed voice alone, the MKV in place of the original video; a line unfolds on the dubbed language of the video and what was made. The diagram says when the dubbing is not set up.
- The dubbing takes only the videos already subtitled and translated, and never starts their subtitles (a translation may be paid): the others say "subtitles first" or "no translation" instead of their button, and are not counted in "Dub the ticked videos". The steps a new project finds done on the disk (subtitles translated, MKV made) show as done. A dubbing with nothing translated is an error on its line with the reason, no longer "done". The location block of Select takes three compact lines.
- Buttons named after what they do: Download, Subtitle, Dub on a line, "Download the ticked videos (n to do)" under the list of a step, "Run: Download + Subtitles + Dubbing" (the steps ticked) at the bottom of the page. Open on a line done plays the video in the default player (the MKV on the Dubbing screen); only videos and sounds can be played this way.
- Select screen: where the project goes. A folder (by default the download folder with addresses, the folder the files share otherwise), typed or chosen with Browse…, a subfolder named after the project or not, and the resulting folder shown before the project is created.
- Subtitles screen: engines of transcription and translation, languages wanted, spoken language, pause before a paid translation (on by default for a paid translator), AI review of the names and where the files go, for the project; spoken language and languages for one video; the translation waiting for the go-ahead with its estimate per translator, and the names to check. A line unfolds with a click anywhere on it but its controls.
- Download screen: each address unfolds on what the site offers (read in the background: picture, author, date, heights, audio tracks original, dubbed or dubbed by AI, subtitles by hand or automatic), and takes its own quality, audio tracks (several in one file) and subtitles of the site (saved as `name.site.language.srt`). Once downloaded, a track can still be added without downloading the video again. The quality of the project is chosen at the top of the screen.
- Page of the four steps: each step has its own ticks (download four videos, subtitle two of them), each line its own buttons (Run, Retry, Translate when its translation waits, Cancel) for that video and that step only, and "Run this step" runs one step for the videos ticked on its screen.
- New page of the four steps, as a preview at `/v2` (link in the header): a diagram of the steps Select, Download, Subtitles, Dubbing (tick the steps to run, click one to see it), and the Select screen, where addresses, playlists, video files, folders and `.txt` lists are mixed in one list of videos to tick. "Run the ticked steps" creates the project and runs it; the other steps show where each video stands until they get their own screens.
  Each line added shows at once and gets its title within a fraction of a second (YouTube, Dailymotion, Vimeo), then its details (several lines read at once); an address that cannot be read shows its error on its line. Language, theme, palettes and Settings are in its header too.
- Batches are now projects (`dl-sub-dub.project.json`, next to the videos or in the output folder): each video is an item with its own steps (download, subtitles, dubbing), settings chosen per video on top of those of the project, and addresses downloaded two at a time while the videos already there are transcribed. Older `subtitles.batch.json` files are read and continued as projects.
- Cancelling a download stops it at once, not only between two videos: yt-dlp is killed (in WSL too) and its partial files are deleted. After a playlist or a list of addresses is stopped, the videos already downloaded open as a batch, and **Resume the download** fetches the rest into the same folder.
- Lists of addresses: several addresses (videos or playlists), one per line in the address field, in a `.txt` file (**List of addresses…**, or dropped on the page) or one after the other on the command line, are downloaded into one folder (named after the file, or `List <date>`), then processed as a batch.
- A cancelled single video can be resumed: **Resume** in the history and under its log, like **Retry** for a video in error (same settings, what is done is reused).
- Demo videos: Unsplash photos slowly zooming in behind the title (credits in `docs/demo/backgrounds/CREDITS.md`) instead of a plain gradient; screenshots taken again.
- Renamed **dl-sub-dub** (was auto-generate-subtitles): download, subtitle, dub, the first and last optional. Page and tab title, package name, repository addresses. The Python module (`subtitles`), the commands, the port and the settings folder do not change.
- Batch in pause: choosing Claude as translator shows its model and effort, saved in its settings, as before translation.
- A cancelled batch shows **Resume** too: it is read back from its file, finished videos kept, the others to do again.
- A batch resumed with another transcription engine moves the video still being transcribed to that engine, instead of letting it finish on the old one (Pause lets the running video go on).
- Cleanup: 0 hours of logs kept now deletes every log, even one just written (on Windows its date could be a few milliseconds ahead of the clock, so it was kept).
- Once a video or a batch is started, the settings of the page fold into a one-line summary; **Edit**, or giving a new video, folder or address, unfolds them.
- Quick start with an AI coding agent: a prompt to paste in the READMEs, and `AGENTS.md`, the install procedure the agent follows (hardware audit, recommended translator with an optional trial, settings through the API, test of each engine).
- Changing the interface language no longer reloads the page: the texts are translated in place, and what is being prepared (folder selection, languages per video, typed fields, open panels) stays as it is.
- Code: the task queue and the batch manager are separate classes (`web/tasks.py`, `web/batch_manager.py`), states are `StrEnum` (`subtitles/states.py`); the tests no longer write to the user folder.
