# Installing dl-sub-dub with an AI coding agent

This file is for an AI coding agent (Claude Code, Codex, Cursor…) asked to install and configure
dl-sub-dub on the user's machine. The human-facing documentation is [README.md](README.md). Follow the
steps in order, and keep the user in the loop: they choose the engines and the languages, you find what the
machine already has.

## Ground rules

- **Ask before anything that needs a password, administrator rights, a new account, a paid service or a change to
  another program** (Docker, a package manager, a firewall). Show the exact command and let the user run it if
  they prefer.
- **Never write a secret in a file you create, nor in the conversation.** An API key in the settings is a
  reference: `env:NAME`, `file:/path/to/file` or `sops:/path/to/file.env#NAME`; a plain value is refused. When a
  translator needs a key, tell the user where to create it and where to store it, then write only the reference.
- **Discovery is read-only.** Look for programs and listening ports; do not change them, do not scan the network.
- **Show the settings before writing them**, and explain each choice in one line.
- **Only process videos the user has the right to use**, and only clone a voice (dubbing) with that right too.
- **The interface texts are in English and French**; the code, the API, the JSON fields and the setting keys are
  in English. Explain them in the user's language.

## 1. Find out where you are

- Operating system: Windows, Linux or macOS. Python 3.11 or later is required: `python` on Windows, `python3` on
  Linux and macOS (Debian and Ubuntu may lack the `python3-venv` package: installing it needs administrator
  rights).
- `ffmpeg` and `ffprobe` must be in the `PATH` (`ffmpeg -version`). If they are missing, propose the usual way and
  ask first: `winget install Gyan.FFmpeg` (Windows), `brew install ffmpeg` (macOS), `sudo apt install ffmpeg`
  (Debian, Ubuntu).
- `yt-dlp` is needed only for video and playlist addresses (tested: YouTube, Dailymotion, PeerTube, Arte; other sites it supports may work, not those that require an account). Ask whether the
  user wants them; if so, propose `winget install yt-dlp.yt-dlp`, `brew install yt-dlp` or `pipx install yt-dlp`.
  For YouTube, recent versions also need a JavaScript runtime (Deno, or Node 22 or later given with
  `--js-runtimes node:<path>` in the yt-dlp configuration file): check with `yt-dlp --simulate <a short public video>`.
- The port: 4420. If something already answers on `http://127.0.0.1:4420/`, ask what it is before going on.
- Install folder: ask, and default to `~/dl-sub-dub`.
- **The power of the machine**, read-only, for the recommendations of steps 3 and 4: processor and number of
  cores, RAM, graphics card and its video memory (`nvidia-smi --query-gpu=name,memory.total --format=csv`;
  Windows: `Get-CimInstance Win32_VideoController`; macOS: `system_profiler SPHardwareDataType SPDisplaysDataType`,
  where Apple Silicon memory is shared by the processor and the graphics), free disk space (a local model takes
  5 to 25 GB). Also note a local model server already installed or running (llama.cpp, Ollama, LM Studio).

## 2. Install

```
git clone https://github.com/DamienBecherini/dl-sub-dub.git <install folder>
cd <install folder>
python3 -m venv .venv                         # Windows: python -m venv .venv
.venv/bin/pip install .                       # Windows: .venv/Scripts/python -m pip install .
```

Add `".[claude]"` instead of `.` if the user chooses the Claude API in step 4. `pip install .` copies the code into
the virtual environment: after a `git pull`, run it again.

## 3. A transcription server

The tool sends the audio to a server that returns **word timestamps** (contract in `docs/reference.md`, "Transcription
server: the contract"). Check, in this order:

1. Something answers on `http://127.0.0.1:8000/health`: probably a server already installed. Ask the user.
2. The user has one on another machine (home server, NAS): ask for its address, and whether it needs an API key
   (then a reference, see the ground rules).
3. Otherwise, propose **[transcription-handy-like](https://github.com/DamienBecherini/transcription-handy-like)**
   with Docker: three commands in its quick start, about 1 GB of models downloaded on first start, then
   `{"state":"ready"}` on `/health`. Docker is needed: if it is missing, installing it needs administrator rights,
   so ask. It runs on the processor, no graphics card needed: as a guide, a recent laptop (Core Ultra 9)
   transcribes about 16 times faster than real time and a small home server (4th-generation Core i5) about 7 times. On an old or
   very small machine (2 cores, a Raspberry Pi), suggest running it on another computer of the home instead.

Any OpenAI-compatible server that returns words with `start` and `end` works too. One that returns only segments is
refused with a clear message.

**The languages of the engine and the lists of function words.** The tool finds the spoken language, and warns when a
transcription looks little like its language (an engine that does not know the language writes it by ear), from lists
of function words: one file a language, those of the 25 languages of Parakeet come with it (`docs/reference.md`, "The
lists of function words"). When the user's engine knows other languages they need (a Whisper model: Arabic, Turkish…),
offer to add their lists: write `<settings folder>/function_words/<code>.txt` (about 25 of the most frequent small
words of the spoken language, lower case, separated by spaces; `#` starts a comment line), then measure it on a real
transcription or on subtitles in that language with `.venv/bin/python -m subtitles.language <file> <code>`: 15 % or
more for its own language, clearly more than every other list, otherwise add words and measure again. Do the same to
improve a list of the tool that gives too little on the user's videos (a file of the same name in that folder
replaces it), and tell the user the figures. Never write a list you did not measure.

## 4. Choose the languages and the translator, with the user

Ask in one short message:

- The languages of the subtitles they want (`target_languages`, for example `["fr", "es"]`). The spoken language is
  detected, and its own subtitles are always produced.
- How to translate, if at all:
  - **No translation**: subtitles in the spoken language only (translator `none`).
  - **A local model** already running (llama.cpp, Ollama, LM Studio…): type `openai`, its base address without
    `/v1` (llama.cpp `http://127.0.0.1:8080`, Ollama `http://127.0.0.1:11434`), its model name. Free; slower.
  - **The Claude API**: type `claude`, a paid key from the Anthropic Console stored as a reference (for example
    `env:ANTHROPIC_API_KEY`), and `pip install ".[claude]"`. A project stops after transcription to show the
    estimated cost before spending anything.
  - **Claude Code, on the user's Claude subscription**: type `claude_code`, when `claude` is installed on this
    machine and signed in with a Claude plan (`claude auth status`: `"authMethod": "claude.ai"`). No key, nothing
    billed: the usage counts in the limits of the plan. Anthropic's terms for this use of a subscription apply, and
    they changed in 2026: tell the user to check them. The Settings page proposes it when it is found.
  - **Another OpenAI-compatible API** (OpenAI, Mistral, Groq…): type `openai`, its base address, model, key reference.
- **Give a recommendation for the translator from what you measured in step 1**, with the reason, then let the
  user decide with full knowledge: it is advice, never a gate. A user whose machine is below the recommendation
  may still want to try a local model: help them, and say what to expect (speed, quality, memory). Translation quality depends mostly on the model; a local model is free and private but slower, an
  API is fast and better on idioms and names but paid and sends the subtitles text to the provider. Guide:

  | Machine | Recommendation |
  |---|---|
  | Graphics card with 8 GB of video memory or more, and 32 GB of RAM or more | A local "mixture of experts" model of about 30 to 35 billion parameters with about 3 billion active, quantized to 4 bits (Q4), run by llama.cpp with the experts in RAM and the rest on the card (llama.cpp `--fit on`, or `--n-cpu-moe`). Example measured on a laptop with an 8 GB RTX 5070 and 32 GB of RAM: Qwen3.6-35B-A3B Q4_K_XL, about 34 tokens/s, good translations. |
  | 16 GB of video memory or more (or Apple Silicon with 32 GB or more) | The same kind of model fully in video memory (faster), or a larger one. |
  | Smaller card, or 16 GB of RAM | A dense model of 7 to 9 billion parameters in Q4 works, slower and weaker on idioms: fine to try, an API for long projects. |
  | No graphics card, or under 16 GB of RAM | An API (Claude, or another OpenAI-compatible provider). |

  **Offer to measure instead of guessing**, if the user wants: with their agreement, start the candidate local
  model and translate a sample of about 25 subtitles (from a test video or a short `.srt` they provide) through
  its OpenAI-compatible API, then report the speed (seconds per subtitle, so the time for a whole video) and show a
  few translated lines so they judge the quality. With an API, the same sample costs about a cent: offer
  it the same way. Then the user picks, possibly both (a local model for long projects, an API for the episodes
  that matter).

  Prefer the newest models of these sizes over the names above, which date from November 2026. Installing a
  model server and downloading a model (several GB) is a change to the machine: ask first. With an API, a project
  stops after transcription and shows the estimated cost, so the user decides before spending; suggest trying one
  short video first.
- Where the `.srt` files go: next to each video (players load them by themselves; the default) and/or in an output
  folder.

Dubbing is optional and off by default: see step 7.

## 5. Write the settings

Start the web service, then write the settings through its API, which refuses a plain key:

```
.venv/bin/python -m subtitles.web                  # Windows: .venv/Scripts/python -m subtitles.web
curl -s http://127.0.0.1:4420/api/config           # current settings (defaults merged with the user's)
```

Change the returned object (keep the fields you do not touch) and send it back whole with
`curl -s -X PUT http://127.0.0.1:4420/api/config -H "Content-Type: application/json" --data @settings.json`. The
fields: `transcriptions` (list of `{id, name, url, key}`), `active_transcription`, `translators` (list of
`{id, type, name, url, model, key}`), `active_translator`, `target_languages`, `destination`
(`{next_to_video, output_dir}`), `output_dir`. The settings land in `config.json` in the user folder
(`%LOCALAPPDATA%\subtitles` on Windows, `~/.config/subtitles` elsewhere); `subtitles/config.toml` holds the
defaults and stays as it is. Delete your temporary `settings.json` afterwards.

## 6. Check every engine

```
curl -s -X POST http://127.0.0.1:4420/api/test -H "Content-Type: application/json" \
  -d '{"kind": "transcription", "engine": <the transcription entry>}'
curl -s -X POST http://127.0.0.1:4420/api/test -H "Content-Type: application/json" \
  -d '{"kind": "translator", "engine": <the translator entry>}'
```

Each answers `{"ok": true, …}`, or `{"ok": false, "detail": …}` with the reason. Fix what fails before going on.
Then, if the user agrees, subtitle a short video of theirs (a minute is enough) from the page
`http://127.0.0.1:4420/` and check that the `.srt` appears where expected.

## 7. Dubbing (optional)

It dubs the videos in the translated languages with the original voice cloned. Offer it once, in a sentence, when step
1 found an NVIDIA graphics card (about 4.3 GB of video memory are used while dubbing; tested on an 8 GB card);
otherwise mention it only if the user asks. Before installing anything, tell the user:

- **What it takes**: a separate Python environment of about 6 GB (torch with CUDA and its libraries), a voice model
  of about 3 GB downloaded from Hugging Face on the first dubbing, and a 380 MB speaker model
  (`microsoft/wavlm-base-plus-sv`) downloaded the same way.
- **The licences**: the code of [OmniVoice](https://github.com/k2-fsa/OmniVoice) is under Apache 2.0, but its
  pre-trained model is under **CC BY-NC (non-commercial use)**, and its audio tokenizer under the Boson Higgs Audio 2
  Community License. The user decides whether that fits what they do with the dubbed videos.
- **The rights**: a voice is cloned only with the right to use that voice and the content.

Tested on Windows through WSL 2, which is a real Linux (Ubuntu 24.04, Python 3.12, torch 2.15 with CUDA, omnivoice 0.2.1,
demucs 4.1.0; November 2026). On a Linux machine, the same commands apply directly. On Windows, prefer WSL: without
it, PyTorch must first be installed with CUDA from the PyTorch index (`pip install torch` alone gives a build without
the graphics card there), which was not tried. Without an NVIDIA card the tool computes on the chip of an Apple
Silicon Mac (not tried), otherwise on the processor (tried: about 30 times slower, 18 min for a video of 38 s): say so
before installing, and see the table of the README ("Dubbing") for what was tried.
With the user's agreement:

```
python3 -m venv <dubbing folder>/.venv                       # for example ~/dl-sub-dub-dubbing; inside WSL on Windows
<dubbing folder>/.venv/bin/pip install omnivoice demucs soundfile num2words
<dubbing folder>/.venv/bin/python -c "import torch, omnivoice, demucs; print(torch.cuda.is_available())"   # must print True
```

`ffmpeg` and `ffprobe` must be in the `PATH` of that environment too (inside WSL: `sudo apt install ffmpeg`, ask
first). Then set the voice engines in the settings (step 5; the object
returned by `GET /api/config` always holds a `voices` list, so the `dubbing` table alone is no longer read). In
`voices`, give the OmniVoice engine its command and its model:
`{"id": "omnivoice", "type": "omnivoice", "name": "OmniVoice", "command": ["<dubbing folder>/.venv/bin/python"], "model": "k2-fsa/OmniVoice"}`;
on Windows through WSL, `"command": ["wsl", "-d", "<distribution>", "--", "<dubbing folder>/.venv/bin/python"]` and
`"wsl": true`. Then say who does what: `"engine": "omnivoice"` in the `dubbing` table, `"voice_engine": "omnivoice"` in
the `conversation` table. Settings › Engines › Voice shows them. Pocket TTS (processor, seven languages) can be added
to the list in the same environment, as the fallback of the Conversation (`"voice_fallback": "pocket"`) or as its only
engine (`pip install pocket-tts`, optional; its models need the user to accept their terms on Hugging Face and
`hf auth login`: the user does it).

Check it: when the translator is a local model on the same graphics card, run **Check the graphics card** in the
settings of a project (it measures whether both fit, about a minute), then dub a short video (a minute) the user has
the right to use, and let them listen to the result.

## 8. Tell the user how to use it

- The page: `.venv/bin/python -m subtitles.web --open`. It listens on `127.0.0.1` only and stops by itself after
  60 minutes without activity.
- The command line: `.venv/bin/python -m subtitles "<video, folder, video or playlist address>"` (several addresses,
  or a `.txt` file with one per line, make one project); a folder or a
  playlist becomes a project that resumes after an interruption.
- Downloads (Settings): the folder of the downloaded videos, the maximum quality (1080p by default) and other yt-dlp
  options, such as `--cookies-from-browser firefox` for videos that need an account.
- Where the settings are, and that **Settings** on the page changes them later.
- The AI review, optional and off by default (Subtitles settings of a project; Settings, New projects, for the
  default): a model of the settings reads the transcription again before the translation and proposes fixes (the
  proper names, or every subtitle), which the user validates on the page. With a paid model the estimated cost is
  shown first; a small local model finds fewer mistakes. For videos in a language the user does not read, mention the
  box "Apply the sure fixes without asking me" under the AI review of a project: only what the model says sure is
  applied, never a removed line, and each fix applied can be undone on the page; advise a strong model for it.
- Offer, without insisting, the application: the page in a window of its own, started from a shortcut, without a
  terminal (README "The page"). If the user wants it: `pip install ".[app]"`, then
  `<install folder>/.venv/bin/python -m subtitles.app --shortcut` (add `desktop` for a desktop shortcut too).
  On Windows, tell them to pin it themselves (right click, Pin to taskbar); on Linux, the window needs GTK or Qt
  (installation of pywebview; not tried, ask before installing system packages), otherwise the page opens in the
  browser.
- If the user runs another program that should read videos (an agent such as
  [vault-watch-agent](https://github.com/DamienBecherini/vault-watch-agent), a script), say that it can ask for the
  text of a video (README "Other programs: the text of a video"). Only if they want it: create its token with
  `<install folder>/.venv/bin/python -m subtitles.web --token-add <name of the program>`, which prints the reference
  `file:…` to give to that program (never the value: do not open the file nor copy the token anywhere).
- The tab Video calls and listening (subtitles of a video call or a video while it speaks) needs SoundCard
  (`pip install ".[live]"`) and, for a video call, a virtual cable, OBS and a headset: mention it in a sentence; only
  if the user wants it, follow [docs/video-calls.md](docs/video-calls.md), and never install a driver yourself (the user
  runs it, with administrator rights).
- The Conversation on a phone (the Conversation tab alone, served by a machine of the home that stays on, opened from
  a phone through a reverse proxy and a VPN): mention it in a sentence when the user has a home server or asks for
  their phone; only if they want it, follow [docs/phone.md](docs/phone.md). It is a second installation, on that
  machine. The guide has two ways, and the user chooses: a container beside Tailscale (shorter; say that it needs an
  account at a third party and that the page then has no sign-in: every device of their Tailscale network opens
  it), or their own name, proxy and VPN. Everything around the service is the user's to decide and to run: a domain name and its DNS records, a
  port forwarded by the router, the sign-in of the proxy, the keys of the VPN. Never open the service to another
  machine in any other way (no `listen` without the proxy, no port forwarded to it).
- The translated voice of the Conversation needs neither the dubbing nor a graphics card: Pocket TTS on the processor
  (English, French, German, Spanish, Italian, Portuguese, Dutch). Mention it in a sentence; only if the user wants it,
  install it (`pip install pocket-tts soundfile num2words`, torch from the CPU index when there is no card), let the
  user accept the terms of `kyutai/pocket-tts` on Hugging Face (they forbid cloning a voice without explicit and
  lawful consent) and run `hf auth login`, then set `voices` and `conversation.voice_engine` as in
  [docs/phone.md](docs/phone.md), step 7.
- If the user uses an AI assistant (Claude Desktop, Claude Code…), offer, without insisting, to register the MCP
  server (`<install folder>/.venv/bin/python -m subtitles.mcp_server`, README "An AI assistant (MCP)"): do it only if
  they want it.
