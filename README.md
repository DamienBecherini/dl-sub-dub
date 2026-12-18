<div align="center">

# dl-sub-dub

**Understand, and be understood, in a language you do not speak: a video, someone in front of you, people around a table, a video call. On your machine, with the engines you choose.**

[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)](https://www.python.org)
[![No dependencies](https://img.shields.io/badge/dependencies-standard%20library%20only-2EA043)](pyproject.toml)
[![FFmpeg](https://img.shields.io/badge/FFmpeg-required-007808?logo=ffmpeg&logoColor=white)](https://ffmpeg.org)
[![Output SRT / VTT](https://img.shields.io/badge/output-SRT%20%2F%20VTT-0A7EA4)](#use)
[![Translation](https://img.shields.io/badge/translation-local%20LLM%20%7C%20Claude%20%7C%20OpenAI--compatible-D97757)](#connect-the-engines)
[![Transcription server](https://img.shields.io/badge/transcription-transcription--handy--like-BC52EE)](https://github.com/DamienBecherini/transcription-handy-like)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![CI](https://github.com/DamienBecherini/dl-sub-dub/actions/workflows/ci.yml/badge.svg)](https://github.com/DamienBecherini/dl-sub-dub/actions/workflows/ci.yml)

**English** · [Français](README.fr.md) · [Reference](docs/reference.md) · [How the code fits together](docs/code.md) · [Security](SECURITY.md)

</div>

---

dl-sub-dub is for four things, one per tab of its page:

- **Watch** a documentary, a course or a talk in a language you do not speak, or share it with a friend who does not speak it. The **[Videos and files](#videos-and-files)** tab downloads the video, subtitles it, translates it and, if you like, dubs it.
- **Talk** with someone who does not speak your language, when travelling for instance, phone in hand. The **[Conversation](#conversation)** tab transcribes and translates each one in turn, and says the translation aloud if you like; on the computer or [on a phone](docs/phone.md).
- **Follow the people around you**, at a family table for instance, who speak another language among themselves. The **[Around the table](#around-the-table)** tab listens without a break, shows each sentence with its translation, in a colour a person, and says yours aloud. *Being tried.*
- **Follow a video call**, at work for instance, in another language. The **[Video calls and listening](#video-calls-and-listening)** tab subtitles and translates while people speak. *In alpha.*

The name says the chain of a video: download (dl), subtitle (sub), dub (dub); the first and the last steps are optional.

![The home of the page: its four tabs, Videos and files, Conversation, Around the table, Video calls and listening](docs/images/en/home-dark.png)

The tool runs on your machine, with the engines you choose:

- **Transcription**: by a server that you run; [transcription-handy-like](https://github.com/DamienBecherini/transcription-handy-like) is recommended.
- **Translation**: by a local LLM, the Claude API or any OpenAI-compatible API. Without a translator, only the subtitles in the spoken language are made.
- **Voice, optional**: the translation said aloud in the Conversation, around the table and in the video calls, and the dubbing of the videos. OmniVoice on a graphics card, or Pocket TTS on the processor (seven languages), without a graphics card.

## Why

It started with English talks I wanted to watch with friends who don't speak English. Online services do it, but they take the whole video away, bill by the minute and seldom show the cost first. dl-sub-dub does the work on your machine, and shows the cost before anything is spent. The Conversation, the video calls and the table came next, with the same engines.

For private use, with videos you have the right to watch, without publishing them again.

## The four tabs

### Videos and files

You add addresses, files or a folder. Each video has its line, with its steps (download, subtitles, dubbing), its state in each one, its own settings and its log; an interrupted project resumes where it stopped. Its steps: [The four steps](#the-four-steps); using it: [The page](#the-page).

- **Sources**: an online video or playlist (tested with YouTube, Dailymotion, PeerTube and Arte; other [sites yt-dlp supports](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md) may work, except those that require an account), a video file, an audio file (a podcast, an interview) or a whole folder.
- **Output**: `.srt` and `.vtt` files next to the video, which players load on their own; for an audio file, its plain text too (`.txt`).
- **Dubbing, optional**: the translation said in the translated languages by a neutral voice, or by the original voices cloned when you say the people heard agree, all gathered in an MKV (an audio file: its dubbed versions next to it, in `.m4a`). Two engines: OmniVoice on an NVIDIA graphics card (tried; an Apple Silicon Mac or an AMD card should do, without having been tried), or Pocket TTS on the processor alone, without a graphics card (seven languages; tried) ([the detail](#dubbing)). The voice model of OmniVoice is under **CC BY-NC: non-commercial use only**; the one of Pocket TTS is under CC BY 4.0.
- **Four ways to use it**: [the local web page](#the-page), [the command line](#the-command-line), [an AI assistant (MCP)](#an-ai-assistant-mcp), or [the API](#the-api) for your own scripts. Other programs (an agent such as [vault-watch-agent](https://github.com/DamienBecherini/vault-watch-agent)) can also [ask for the text of a video](#other-programs-the-text-of-a-video).

![A project: each video with its boxes for the steps, its state in each one, its own settings and its log](docs/images/en/workshop-dark.png)

### Conversation

Each one holds their button while speaking. Released, the sentence is transcribed then translated: the last one in large, in the language of the one who listens, the ones before in small above it. The translation can be said aloud, with the voice of the one who spoke; the voice of the person in front of you stays a neutral one, unless they agree to theirs being cloned. Using it: [The Conversation tab](#the-conversation-tab).

![A conversation: four turns, the last translation in large, a button per person](docs/images/en/conversation-light.png)

**On a phone**, the Conversation tab is meant to be served alone by a machine of your home that stays on, and is installed on the home screen like an application: [the guide](docs/phone.md). A rented server (VPS) should do too: not tried.

<img src="docs/images/en/conversation-phone-light.png" alt="The Conversation on a phone: the tab alone, two turns, a button per person" width="300">

### Around the table

**Being tried**: on Windows only, with recordings, not yet with a real table; it needs an installation of its own.

Several people around you speak another language. The microphone of the computer listens without a break: each sentence is a bubble, in the order they come, with its translation, in a colour a person. A click on a bubble gives a voice its name. To answer, hold the button: your sentence is translated and said aloud. The sound is never kept. Installing it and using it: [the guide](docs/table.md).

![Around the table: the sentences of three people, each in a colour, with their translations, and the button to speak](docs/images/en/table-light.png)

### Video calls and listening

**In alpha**: tried on Windows only, and not yet in a real meeting with several people; expect defects.

The service listens to your microphone and to the sound of the computer (the meeting application, a video player), cuts the sentences at the silences, then transcribes and translates them as they come: you on the left, the others on the right. **Subtitles on top** shows the translation of what the others say in a small window kept above the video call. Optionally, your translation is said to the others with your voice, and theirs in your headset. Using it: [The Video calls and listening tab](#the-video-calls-and-listening-tab).

![A listening: your sentences on the left, the others' on the right, each with its translation](docs/images/en/live-light.png)

![Subtitles on top: the window, its bar of controls shown, over a video call drawn for the screenshot](docs/images/en/live-on-top.png)

## The four steps

Those of a video, in the Videos and files tab:

```mermaid
flowchart TB
  subgraph s1["1. Select"]
    add["Addresses, playlists,<br/>files, folders,<br/>.txt lists"]
  end
  subgraph s2["2. Download"]
    dl["yt-dlp<br/>(addresses only)"]
  end
  subgraph s3["3. Subtitles"]
    direction LR
    tr["Transcription<br/>(your server)"] --> rev["AI review<br/>(optional)"] --> val["Validation<br/>by you"] --> tl["Translation<br/>(cost shown first,<br/>when it is paid)"]
  end
  subgraph s4["4. Dubbing (optional)"]
    direction LR
    sep["Voice separated<br/>from the background<br/>(demucs)"] --> spk["Who speaks?<br/>speaker recognition<br/>(WavLM)"] --> dub["Voice neutral or cloned,<br/>sentence by sentence<br/>(OmniVoice or Pocket TTS)"] --> mkv["Mixing, then MKV<br/>with every track"]
  end
  s1 -->|"address"| s2
  s1 -->|"file"| s3
  s2 --> s3
  s3 --> s4
```

1. **Select.** Paste addresses, give a folder, drop a `.txt` list: everything lands in one list, which you tick.
2. **Download.** For each address, you see what the site offers (qualities, audio tracks, subtitles) and you choose. A track can be added later without downloading the video again.
3. **Subtitles.** The words come back from the transcription server with their own timings: the subtitles are laid on the voice, not guessed. They are translated without the timings changing.
4. **Dubbing.** The voice is separated from the background; the translation is said sentence by sentence in each language, by a neutral voice or by the voice of each speaker cloned when the project says the people heard agree, then mixed back. An MKV gathers the video, every voice and every subtitle.

Each video can also run its steps on its own, and have its own settings (languages, quality, engines).

## Screenshots

The four tabs are [above](#the-four-tabs); here are the settings, and a project on a phone.

| Settings by categories: here, what a new project starts with | The voice engines, and who does what: the dubbing, the Conversation |
|---|---|
| [![Settings page](docs/images/en/settings-light.png)](docs/images/en/settings-light.png) | [![The voice engines](docs/images/en/settings-voice-light.png)](docs/images/en/settings-voice-light.png) |
| **Claude Code found on the computer: proposed as a translator, on your subscription** | **A project on a phone** |
| [![The Settings propose Claude Code](docs/images/en/settings-claude-code-dark.png)](docs/images/en/settings-claude-code-dark.png) | [<img src="docs/images/en/workshop-phone-dark.png" alt="The page on a phone: each video as a card" width="300">](docs/images/en/workshop-phone-dark.png) |

The demo videos are made on the spot (Windows speech synthesis over [Unsplash photos](docs/demo/backgrounds/CREDITS.md), `docs/demo/videos_demo.py`): an English narration,
transcribed by [transcription-handy-like](https://github.com/DamienBecherini/transcription-handy-like) and translated
into French and Spanish by a local LLM (Qwen3.6 with llama.cpp), at no cost. The WEB line of the screenshot is a public
YouTube video: only its information is read, nothing is downloaded. The screenshots of the Conversation, of the table and of the
video call show the real page with a dialogue written in advance: neither the transcription, nor the translation, nor
the voice is an engine's there; the video call behind the « Subtitles on top » window is a drawing, the window is the real one.

## What you need

| Piece | Needed? | What is recommended |
|---|---|---|
| Python 3.12 or later, `ffmpeg` and `ffprobe` | Yes | No other Python dependency: the service uses the standard library only. |
| `yt-dlp` | For addresses only | For YouTube, a recent JavaScript runtime (Deno, or Node 22 or later). |
| A transcription server | Yes | **Option 1 (recommended)**: [transcription-handy-like](https://github.com/DamienBecherini/transcription-handy-like). Three commands with Docker, no graphics card needed, and it listens on the address expected here by default.<br>**Option 2**: any other OpenAI-compatible server that returns the words with their timings ([contract](docs/reference.md#transcription-server-the-contract)). |
| A translator | No | A local model (llama.cpp, PolyStrata, Ollama, LM Studio…): free and private, slower. Or an API (Claude, or OpenAI-compatible): fast, paid, and the text of the subtitles goes to the provider. |
| The dubbing | No | A Python environment of its own, made from Settings › Installation. With Pocket TTS the processor is enough, without a graphics card (seven languages). With OmniVoice, preferably an NVIDIA graphics card (about 4.3 GB of video memory for the voice model; tested on an 8 GB card); other hardware is possible but [not all tried](#dubbing), and its voice model is under a non-commercial licence (CC BY-NC). |
| The translated voice (Conversation, video calls) | No | Pocket TTS on the processor, without a graphics card (seven languages), or OmniVoice on a graphics card. The dubbing need not be installed. The model of Pocket TTS forbids cloning a voice without explicit consent. |
| The Video calls and listening tab (in alpha) | No | SoundCard (`pip install ".[live]"`) to listen to the sound of the computer, and a headset. Depending on the use: a virtual audio cable (VB-CABLE, Windows) to say your translation to the others, Qt (`pip install ".[overlay]"`) for transparent subtitles over the video call. Tried on Windows: [the tools, step by step](docs/video-calls.md). |
| The Around the table tab (being tried) | No | SoundCard and onnxruntime (`pip install ".[table]"`), a microphone, a translator fast enough to follow, and two models to know who speaks. [The guide](docs/table.md). |
| The Conversation on a phone | No | A machine of your home that stays on (a rented server should do too: not tried), and an encrypted way to it: a container beside Tailscale (the shortest), or your own domain name, a reverse proxy and a VPN. [The guide](docs/phone.md). |

What to expect, measured on the test machine:

| What | Measure |
|---|---|
| Transcription (transcription-handy-like, processor only) | About 16 times real time on a recent laptop (Core Ultra 9 285H), 7 times on a small home server (4th-generation Core i5). |
| Translation by a local model | Qwen3.6-35B-A3B Q4 with llama.cpp, on an 8 GB RTX 5070 Laptop and 32 GB of RAM: about 34 tokens/s; 11 subtitles in about 20 s. |
| **One hour of video in French, subtitled then translated into English by the Claude API** (Sonnet) | 7 min 27 in all on the laptop: 3 min 44 of transcription, 3 min 32 of translation for 1,410 subtitles. 63,177 input tokens and 25,619 output tokens, that is **about $0.38** at the prices recorded in the tool (the estimate shown beforehand said $0.43). |
| Dubbing | OmniVoice: about 8 min 30 for 30 min of video (Core Ultra 9 285H laptop, 8 GB RTX 5070); on the processor alone, about 30 times slower (18 min for 38 s of video). Pocket TTS on the processor alone (same laptop): about 30 s for that video of 38 s with its neutral voice, about 1 min 20 with the voices cloned (measured inside WSL 2). Mac and AMD cards: not measured. |
| Translation and dubbing on the same 8 GB card | They do not fit together: the translation model takes 6.1 GB, and the card is full (a peak of 7.9 GB) as soon as the dubbing is added. The tool then runs one AI at a time. |

## The AI models

dl-sub-dub holds no AI model: it gives the listening, the translation, the voice and "who speaks" to models that other programs run, on this machine or elsewhere.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/en/who-starts-what-dark.svg">
  <img src="docs/images/en/who-starts-what-light.svg" alt="dl-sub-dub starts the transcription and the voices itself; a big translation model is started by its own server, with or without a supervisor">
</picture>

Which models to take depends on the machine. One command reads it and answers, and **Settings › Installation** shows the same on the page, with a button to use a model server found and one to install each small model (the voices, who speaks):

```
.venv/bin/python -m subtitles.setup                    # the machine, what each tab lacks, the models advised here
.venv/bin/python -m subtitles.setup --measure table    # the engines of a tab run as the tab runs them: the times, and whether the graphics card holds them
```

[The AI models](docs/models.md) gives the set advised for each kind of machine (and says which ones were really tried), our measures, the licences and how to install each one.

## Languages handled

They depend on the engines you connect, not on the tool:

| Step | With the recommended engines | Good to know |
|---|---|---|
| Transcription | Parakeet Ultra, the model of transcription-handy-like: 25 European languages. | Another server (Whisper…) brings others. |
| Translation | Those your model knows: very wide with Claude or a large local model. | Quality varies with the pair of languages and the model. |
| Dubbing | OmniVoice lists more than 600 languages on its card. | Only French and English were tried. |
| Voice of the Conversation and of the video calls | Pocket TTS: seven languages (English, French, German, Spanish, Italian, Portuguese, Dutch). OmniVoice: as for the dubbing. | Without a voice for a language, the translation stays on the screen. |

The page offers seven languages as boxes (French, English, German, Spanish, Italian, Portuguese, Dutch); any other is typed by its code (`pl`, `ru`…).

A video in a language the transcription engine does not know comes out written by ear (Arabic through Parakeet reads like broken Italian). The tool measures it and warns you before anything is reviewed or translated ([a doubtful language](docs/reference.md#ai-review-optional)). It does so with short lists of frequent words, one file a language, for the 25 languages of Parakeet; with an engine that knows others, [add their lists](docs/reference.md#the-lists-of-function-words).

## Install

### With an AI coding agent

Open Claude Code, Codex, Cursor or another agent on the machine that will make the subtitles, and paste:

```
Install and configure dl-sub-dub from https://github.com/DamienBecherini/dl-sub-dub on this machine.
Follow its AGENTS.md. Ask me before anything that needs a password or administrator rights.
```

It follows [AGENTS.md](AGENTS.md):

1. it checks Python, `ffmpeg` and `yt-dlp`;
2. it looks for a transcription server already running, or offers to set up transcription-handy-like with Docker;
3. it reads the machine (`python -m subtitles.setup`: processor, memory, graphics chips) and what already runs on it;
4. it asks you which languages you want and recommends how to translate, from your hardware;
5. it writes the settings with you (keys as references only), then tests each engine;
6. it offers the small models that fit the machine (the voice, the dubbing, who speaks), telling you first what each one downloads and under which licence.

An agent runs commands on your machine: read what it proposes before you accept.

### By hand

**1. Start a transcription server.** The [quick start of transcription-handy-like](https://github.com/DamienBecherini/transcription-handy-like#quick-start-on-your-computer) takes three commands with Docker.

**2. Install the tool.**

```
git clone https://github.com/DamienBecherini/dl-sub-dub.git
cd dl-sub-dub
python -m venv .venv
.venv/bin/pip install .             # Windows: .venv/Scripts/python -m pip install .
.venv/bin/python -m subtitles.web --open
```

On Windows, in every command of this page, `.venv/bin/python` is written `.venv/Scripts/python`.

**3. Check the connection.** On the page, open the **Settings** (the gear at the top right), **Transcription**, then click **Test** next to the server.

**4. Make your first subtitles.** Paste a video address or a file path, click **Add**, then **Run** at the bottom. The `.srt` file appears next to the video.

**5. See what your machine could run.** `.venv/bin/python -m subtitles.setup` reads the machine (processor, memory, graphics chips), then says which models are advised for it and what each tab has ready (`--help` lists its options). **Settings › Installation** shows the same on the page, and installs the small models (the translated voice, the dubbing, who speaks) once it has told you their size and their licence.

### Uninstall

1. Stop the service. If you created the shortcut of the application, remove it first: `.venv/bin/python -m subtitles.app --shortcut remove`. Then delete the install folder (it holds the `.venv` environment).
2. Delete the settings folder: `%LOCALAPPDATA%\subtitles` on Windows, `~/.config/subtitles` elsewhere (settings, history, measured speeds, your lists of function words, thumbnails, the size and storage of the window of the application; `models`, what **Settings › Installation** installed: a Python environment and the models, several GB; `table-voices.json`, the prints of the voices the Around the table tab kept, unless `voices_dir` puts them elsewhere), and the data folder chosen in Settings if you moved it (see `location.json` in that first folder).
3. Delete the working folder `.work` of the output folder (by default `~/Videos/subtitles`). Beside it, `Conversations` and `Table` hold the conversations and the tables you chose to keep: yours, nothing deletes them.
4. In the folders of your projects, `dl-sub-dub.project.json` and `subtitles.glossary.json` can go. The videos, the `.srt`, the `.vtt` and the MKV are yours: nothing deletes them.
5. If you had installed the dubbing or a voice: installed from the page, its Python environment and its models are in the `models` folder of step 2; made by hand, the environment is where you made it. Either way, what the engines download at their first use stays in `~/.cache/huggingface/hub` (WavLM; Pocket TTS, about 220 MB a language; OmniVoice, about 3 GB, when its engine was written by hand with the name of the model) and `~/.cache/torch/hub` (demucs).
6. The transcription server is removed on its own (`docker compose down` in its folder, see its README), and a declared MCP server is removed in your assistant (`claude mcp remove dl-sub-dub`).
7. The Conversation on a phone, if you installed it ([docs/phone.md](docs/phone.md)): on that machine, its service and its folder; in a container, `docker compose down` in `docker/`, then its `data/` folder and its Docker volumes.

### Update

```
git pull
.venv/bin/pip install .             # pip copies the code into the environment: run it again after each git pull
```

## Connect the engines

Everything is set in the **Settings** of the page; each engine has a **Test** button, and a **?** explains each field.

### Transcription

In **Settings › Transcription**, give the address of the server (by default `http://127.0.0.1:8000`, that of transcription-handy-like) and its key if it asks for one. You can declare several, for instance one on a home server and one on this computer, and choose the default one.

### Translation

In **Settings › Translation**, add a translator:

| Translator | Type | Address | Good to know |
|---|---|---|---|
| Local model with llama.cpp | `openai` | `http://127.0.0.1:8080` | The base address, without `/v1`. |
| Local model with Ollama | `openai` | `http://127.0.0.1:11434` | The model is unloaded before a dubbing. |
| Claude API | `claude` | (none) | First run `.venv/bin/pip install ".[claude]"`. Paid: the project stops after the transcription to show the cost. |
| Claude Code, on your Claude subscription | `claude_code` | (none) | Claude Code installed on this machine and signed in with a Claude plan: no API key, nothing billed, the usage counts in the limits of the plan. The Settings propose it when it is found. See [the reference](docs/reference.md#ai-review-optional). |
| Another OpenAI-compatible API (OpenAI, Mistral, Groq…) | `openai` | The provider's | Paid, same pause before the translation. |

[The AI models](docs/models.md) says which local model to take from the graphics card and the memory, with our measures.

### API keys

They are never typed in nor shown: the key field holds a reference, and a plain value is refused when saving.

| Reference | Meaning |
|---|---|
| `env:<NAME>` | An environment variable. |
| `file:<path>` | A file containing the key, outside the repository. |
| `sops:<file>#<NAME>` | Decrypted when used, if sops is installed. |

### Dubbing

The dubbing runs in a Python environment of its own. **Settings › Installation** makes it (the **Install** button beside OmniVoice or Pocket TTS; it says the size and the licence first, then writes the settings; a model your settings already have, installed another way, by hand or in WSL, is said **already set up** instead). Tried on Windows without WSL and on Linux inside WSL 2, with an NVIDIA card and as a machine without one installs it (PyTorch without CUDA); written for macOS too, not tried there. By hand, from the folder of dl-sub-dub, it is (`-c` gives every package the version the installer was tried with: taken at their newest, some no longer work together):

```
python3 -m venv ~/dl-sub-dub-dubbing/.venv
~/dl-sub-dub-dubbing/.venv/bin/pip install -c subtitles/models-constraints.txt omnivoice demucs soundfile num2words
~/dl-sub-dub-dubbing/.venv/bin/pip install -c subtitles/models-constraints.txt pocket-tts          # optional: Pocket TTS, on the processor (7 languages): the voice of the Conversation tab, and a dubbing without a graphics card
```

The tool chooses by itself where to compute: an NVIDIA graphics card if there is one, otherwise the chip of an Apple Silicon Mac, otherwise the processor (setting **Computing device**, in Settings › Voice). Not everything could be tried:

| Hardware | What to do | Status |
|---|---|---|
| NVIDIA card, on Windows | **Settings › Installation**. By hand: first PyTorch with CUDA from the PyTorch index (`pip install torch` alone gives a build without the graphics card on Windows), then the two commands above; or everything inside WSL 2. | **Tried** both ways: 29 s for a video of 37 s without WSL; inside WSL 2, 36 s for a video of 38 s and 8 min 30 for 30 min. |
| NVIDIA card, on Linux | The two commands above. | Tried through WSL 2, which is a real Linux; not on a standalone Linux. |
| Processor alone (no card) | Take Pocket TTS: **Install** beside it in Settings › Installation, which makes it the voice of the dubbing. | **Tried** with Pocket TTS: about 30 s for the same video of 38 s, with its neutral voice (Core Ultra 9 285H). OmniVoice works there too, but about 30 times slower (18 min for that video): for a trial, not for a series. |
| Apple Silicon Mac | Nothing more: PyTorch uses the Apple chip (MPS). | **Not tried.** The voice engine provides for it; the service itself was not tried on macOS either. |
| AMD card, on Linux | Install the PyTorch build for ROCm instead of the default one, then choose "Graphics card (CUDA)". | **Not tried.** |
| AMD or Intel card, on Windows | No simple way known: the processor remains. | Not tried. |

**Did you try one of these, or another?** Tell me how it goes by [opening an issue](https://github.com/DamienBecherini/dl-sub-dub/issues/new?template=dubbing-hardware.md) (a free GitHub account is enough): the machine, the system, the time for a short video, the error message if any. I will update this table.

Installed from the page, the settings are already written. By hand: in **Settings › Engines › Voice**, give the OmniVoice engine its command (the Python of that environment) and its model (`k2-fsa/OmniVoice`, downloaded on the first dubbing, about 3 GB), and choose it under **Who does what › Dubbing of the videos**. If the environment is inside WSL, the command is `wsl -d <distribution> -- <path>/.venv/bin/python`, and you tick WSL.

- **Licences.** The code of [OmniVoice](https://github.com/k2-fsa/OmniVoice) is under Apache 2.0, but its pre-trained model is under **CC BY-NC: non-commercial use**. Its audio tokenizer is under the Boson Higgs Audio 2 Community License. Pocket TTS: its code is under MIT; its voice-cloning model under CC BY 4.0, given once its terms are accepted on Hugging Face, which forbid cloning a voice without explicit and lawful consent.
- **A neutral voice, unless the people heard agree.** By default one neutral voice says the translation, whatever the engine. **Clone the original voices**, in the settings of a project (always in sight above its list, the other settings folded), says that you have the agreement of the people heard: a voice is personal data, and this agreement is your responsibility. A video can do otherwise than its project, in its Dubbing tab, and the line of each video says the voice its dubbing will have. On the command line: `--clone-voices`.
- **Pocket TTS, without a graphics card.** Choose it for « Dubbing of the videos » in Settings › Voice (the installer does it when no other engine dubs). It speaks seven languages and does not set the length of a sentence: one too long for its subtitle is said up to 1.35 times faster, and the log counts those that still run over the next one. Its neutral voice needs no account. To clone a voice, the machine must be signed in to a Hugging Face account that accepted the conditions of `kyutai/pocket-tts`: where the cloning is asked for, the page says which of the two steps is missing, with its link, a field for the token (handed to the environment of the engine; dl-sub-dub keeps it nowhere) and a button to check again. Until then, the neutral voice speaks.
- **Your rights.** Only clone a voice and dub content you have the right to use.
- **A translation model on the same card.** **Check the graphics card**, in the settings of a project, measures whether both fit together; otherwise the tool frees the card before the dubbing ([details](docs/reference.md#a-translation-model-on-the-same-graphics-card)).

## Use

### The page

```
.venv/bin/python -m subtitles.web --open   # http://127.0.0.1:4420/
```

**As an application**, in a window of its own with its icon, without a terminal: install with `".[app]"` instead of
`.` (it adds [pywebview](https://pywebview.flowrl.com/)), then create the shortcut once:

```
.venv/bin/pip install ".[app]"                   # Windows: .venv/Scripts/python -m pip install ".[app]"
.venv/bin/python -m subtitles.app --shortcut     # add "desktop" for the desktop too, "remove" to remove them
```

- **Windows**: "dl-sub-dub" in the Start menu (right click, **Pin to taskbar** to pin it). **Linux**: in the menu of
  the applications; the window needs GTK or Qt (see the
  [installation of pywebview](https://pywebview.flowrl.com/guide/installation.html), not tried), without them the
  page opens in the browser. **macOS**: no shortcut, `python -m subtitles.app` opens the window (not
  tried).
- A click starts the service if it does not run, and opens the window; a second click brings it to the front.
- Closing the window stops the service as soon as its work is done: a project that runs goes on to its end without
  the window. A service started otherwise (by hand, at the start of the machine) is used and left running.
- The window keeps its own storage (theme, view): choose the theme once in it. Its size and place are kept.

The page opens on its four tabs. **Videos and files**, the first one: add videos, tick the languages, click **Run**. The rest is found on the spot: each setting has a **?** that explains it, and each state icon says what it means on hover or on a tap. Each video also has its button and its **▾** menu, to run one or several of its steps without touching the others.

**Give my opinion**, in the header and at the bottom of the page: a note out of five, an opinion, a bug or an idea, all optional. The tool sends nothing: you open a GitHub issue already filled in (public, with an account), send an e-mail (no account) or copy the text, and you see what will be sent before. Nothing of your work goes with it (no video, no project, no path); the technical information (system, Python, the kinds of the engines) only if you tick it. A security flaw is reported privately, never in a public issue. The button of the header can be hidden (Settings, Application); it stays at the bottom.

### The Conversation tab

Someone in front of you who speaks another language.

- **Each in turn**: each one speaks while holding their button (or the space bar for you, Enter for the other person); released, the sentence is transcribed and translated.
- **On the screen**: the last sentence in large, in the language of the one who listens, the ones before in small above it in the same thread; a button per person at the bottom (yours on the left, theirs on the right, each person in a colour); **Full screen** on a computer if you want it.
- **The engines**: the microphone is the browser's; the transcription server and the translator are those of the settings (a paid one only with your agreement, its cost shown first).
- **What is kept**: the conversation as a `.txt` if you want it, and its sounds too if you ask; ▶ before a name plays a turn again. At the end, a button next to each sound shares it with another application (a messaging one…), or saves it.
- **The voice**: the translation can be said aloud, with the voice of the one who spoke, cloned from what they just said. The engines are those of Settings › Engines › Voice: OmniVoice, the engine of the dubbing, on a graphics card; Pocket TTS on the processor, in seven languages, alone or when the card cannot (the dubbing need not be installed). The voice of the person in front of you is cloned only if they agree (a box of the start screen); otherwise theirs is a neutral voice.

**On a phone.** dl-sub-dub runs in two ways: on your computer, the whole page, opened by that computer only (the default); or on a machine of the home that stays on, the Conversation tab alone, opened from a phone or a tablet and installed on its home screen as an application. The second way is a setting of the machine that runs the service (`[web] only = "conversation"`), behind a reverse proxy that adds HTTPS and the sign-in, reached through a VPN; or, shorter, in a container beside Tailscale, which gives the VPN, the name and its certificate at once (an account at a third party, and no sign-in on the page). The whole installation, step by step, as it was tried on a small home server and an Android phone: [docs/phone.md](docs/phone.md).

### The Around the table tab

Several people around you speak another language: the microphone of the computer listens without a break, each sentence is a bubble, then its translation, a colour a person. **Being tried**: on Windows only, with recordings, not yet with a real table. It needs its own installation: [docs/table.md](docs/table.md).

### The Video calls and listening tab

A meeting, a video, a talk, subtitled and translated while it speaks. **In alpha**: tried on Windows only, and not yet in a real meeting with several people.

- **Before starting**: your language and the others', and what is listened to: your microphone (what you say, translated for the others) and the sound of the computer (the output where the meeting application or the video plays); either can be left out. The service listens, not the page (SoundCard, `pip install ".[live]"`): the page can be minimised or closed without stopping anything. Both listened to: wear a headset, otherwise your microphone picks up the others from the speakers.
- **Each sentence**: cut at the silences, transcribed, shown at once, then translated into the language of the one who listens. Measured with Parakeet on the PC and Claude Code: the sentence shown 0.4 to 0.7 s after its end, its translation finished 1.0 to 1.3 s after that end.
- **Subtitles on top**: what the others say, translated, in a small window kept above the others, the one of the video call included; its background is transparent with Qt (`pip install ".[overlay]"`).
- **The voices, optional**: your translation said to the others with your cloned voice, through a virtual microphone (VB-CABLE); theirs said in your headset, with a neutral voice, or with their own only if they agree.
- **What is kept**: the text, in both languages, as a `.txt` if you want it; the sound, never.

**Coming next**: your words translated laid over your webcam, through the virtual camera of OBS, for the others to read; the recording of a video call, with a « recording » light laid over it the same way; a tab of the browser as a source.

The tools to install, step by step: [docs/video-calls.md](docs/video-calls.md); every detail: [the reference](docs/reference.md#video-calls-and-listening).

### The command line

```
.venv/bin/python -m subtitles "https://www.youtube.com/watch?v=..."
.venv/bin/python -m subtitles "my video.mp4" --languages fr,de
.venv/bin/python -m subtitles "D:/Series/Season 1"                      # a whole folder, resumed after an interruption
.venv/bin/python -m subtitles "https://youtu.be/..." "D:/Series/Season 1" --stages dl,sub,dub   # the steps of the page
```

Every option is in the [reference](docs/reference.md#command-line).

### An AI assistant (MCP)

An assistant without a terminal (Claude Desktop, Claude Code, a voice assistant…) can drive dl-sub-dub through
[MCP](https://modelcontextprotocol.io): *"subtitle and dub episode 9"*, *"where is my project?"*. The MCP server is a thin
layer over the API below, standard library only; the web service must run, and the page and the assistant see the same
projects.

```
.venv/bin/python -m subtitles.mcp_server        # stdio; Windows: .venv/Scripts/python -m subtitles.mcp_server
claude mcp add dl-sub-dub -- <install folder>/.venv/bin/python -m subtitles.mcp_server     # Claude Code
```

For Claude Desktop, the same command in `claude_desktop_config.json` (`"command"`: the Python of `.venv`, `"args"`:
`["-m", "subtitles.mcp_server"]`). Another port: the variable `DL_SUB_DUB_URL` (`http://127.0.0.1:4420` by default).

Tools: `service_status`, `list_projects`, `project_status` (each video, the state of each step, the estimate of a paid
translation waiting), `new_project` (addresses, files, folders, `.txt` lists; not started unless asked), `add_videos`,
`open_project`, `run_project`, `run_video` (steps of one video one after the other), `cancel_video`,
`approve_translation`, `pause_project`, and `get_transcript`, `transcript_status`, `cancel_transcript` for the text of a
video of a site without a project ([below](#other-programs-the-text-of-a-video); they need a token, given to the MCP
server by the variable `DL_SUB_DUB_TOKEN`, a reference such as `file:<the file of the token>`). A paid translation still stops to show its cost, and a video whose language
is doubtful waits too: the assistant is told to ask you before `approve_translation`. **Only for videos, and voices,
you have the right to use.**

The assistant can also review a video itself (*"read episode 3 again and fix what was heard wrong"*, *"does the English
translation hold up?"*): `get_subtitles` gives it the subtitles of a video, numbered, in the spoken language or a
translation with the original under each line; `propose_corrections` sends the lines to fix, which arrive on the page
like those of the AI review and wait for your decision there (nothing is applied without it); `pending_corrections`
says what still waits. Once you have decided, the Subtitles step of the video, run again, applies the fixes and
translates the changed lines again. It reviews the transcription, in its language: it reads a translation but does not
fix its lines.

### Other programs: the text of a video

An agent, an assistant or a script can ask for the text of one video of a site (YouTube, Arte, Dailymotion, Vimeo, the
PeerTube instances you add), with the time of each line, in its spoken language: the subtitles written on the site,
otherwise those it generates, otherwise its sound transcribed by your server. Nothing is translated, no project is made.
The first client is [vault-watch-agent](https://github.com/DamienBecherini/vault-watch-agent), an agent that keeps an
Obsidian guide up to date: it reads a talk to find what concerns the guide.

Each program has its own token; the service shows only the file that holds it, whose reference (`file:…`) the program
reads:

```
.venv/bin/python -m subtitles.web --token-add vault-watch-agent      # Windows: .venv/Scripts/python
```

or Settings > Other programs, which also shows the request at work (with **Stop**), the last requests, and what the
programs may ask: the allowed sites, the longest work (60 min of estimated transcription), a quota per program (20 requests an hour, 100 a day), the
cache of the texts. They never use your accounts (no cookies) nor your yt-dlp options, an address of your machine or
local network is refused, and one request runs at a time: if the page is at work, a request that needs the
transcription server ends `busy` instead of waiting, and while it transcribes a task of the page waits for its turn.
The contract (routes, fields, states, error codes, an example) is in the
[reference](docs/reference.md#for-other-programs-the-text-of-a-video); what it protects, in [Security](SECURITY.md#other-programs).
**Only for videos you have the right to use.**

### The API

The web page uses a local JSON API on `http://127.0.0.1:4420`, which scripts can use too. It has no authentication: by default it only listens on the local machine (the Conversation on a phone excepted, where a proxy signs the user in: [docs/phone.md](docs/phone.md)), and refuses the requests sent by other websites open in the browser (`Origin`, `Host` and `Sec-Fetch-Site` headers checked, see [Security](SECURITY.md); `curl` and scripts are accepted). A body is JSON and says so (`Content-Type: application/json`, otherwise 415). Error messages follow the `X-Language` header (`en`, `fr`). Each route is a function marked `@route` in `subtitles/web/routes/` (one file per family of addresses), with its body fields in its docstring.

| Request | Purpose |
| --- | --- |
| `POST /api/tasks` `{source, languages?, translator?, transcription?, output_dir?, pause?, spend_agreed?}` | one video (file or address) → task; a paid translator waits for `…/translate` unless `spend_agreed` is true |
| `GET /api/tasks/<id>?since=N` | state, current step, log lines from N |
| `POST /api/tasks/<id>/translate` `{translator?, languages?}` | continue a task paused before translation |
| `POST /api/tasks/<id>/language` `{engine?}` | asks a model which language is spoken in a video paused because its transcription is doubtful → `{code, engine, name}` |
| `POST /api/folder` `{path}` then `GET /api/folder/<id>?videos=1` | list the videos of a folder |
| `POST /api/youtube` `{url}` | title and duration of a video address, or the playlist it designates, without downloading |
| `POST /api/playlist` `{url}` then `GET /api/playlist/<id>` | download a whole playlist into a folder, then open it with `/api/folder` |
| `POST /api/sources` `{entries}` | what Select adds: the videos of addresses, playlists, files, folders and lists, without downloading |
| `POST /api/projects` `{items: [{source, language?}], stages?, title?, settings?: {languages?, translator?, review?, spend_agreed?…}, location?: {base, named}, start?}` | a project: its videos (files or addresses), its steps, its settings; `start` runs it at once |
| `GET /api/projects`, `GET /api/projects/<id>`, `GET /api/projects/<id>/events` | the open projects; the summary of one (`state`, `phase`, `step` of the running video, counts, time left, each video with its steps and what can be done with it), or the same pushed at each change (Server-Sent Events) |
| `POST /api/projects/load` `{file}` then `POST /api/projects/<id>/resume` | resume from a `dl-sub-dub.project.json` (or an older `subtitles.batch.json`) |
| `POST /api/projects/<id>/suspend`, `stop`, `cancel`, `translate` | control a project (`suspend`: after the running video; `stop`: now, the video goes back to the list; `translate` `{translator?, languages?, review?, review_engine?}`: the go-ahead for the AI review and the translation that wait) |
| `GET /api/projects/<id>/estimate`, `GET /api/projects/<id>/review`, `POST /api/projects/<id>/validate` `{decisions?, lines?, undo?}` | what the videos that wait would cost (AI review, translation) and those whose language is doubtful (`doubts`); what the AI review proposes (names, lines of each video) and what it applied without asking when the project asks for it (`applied`); your decisions, and the fixes applied that you take back (`undo`) |
| `POST /api/projects/<id>/location` `{title?, base?, named?}` | rename the project; move it while nothing has started |
| `POST /api/projects/<id>/start` `{stages?, only?}` (without `stages`: the steps ticked), `/select`, `/settings`, `/items/<item>/run` `{stage}` (or `{stages}`: one after the other), `/items/<item>/cancel` | run steps, tick, settings, one video one step (or several in a row) |
| `GET /api/projects/<id>/items/<item>/log` | the log of the download of a video |
| `GET /api/health` | busy or not, activity, time left ([reference](docs/reference.md#the-service)) |
| `POST /api/transcripts` `{url, language?, fresh?}`, `GET /api/transcripts/<id>`, `POST /api/transcripts/<id>/cancel` | the text of a video for another program, with its token ([contract](docs/reference.md#for-other-programs-the-text-of-a-video)) |
| `GET /api/agents`, `POST /api/agents/<id>/stop`, `POST /api/agents/token` `{name}`, `POST /api/agents/revoke` `{name}` | for the page: the request of a program at work, the tokens (never their value), the journal; stop a request, create or revoke a token |
| `GET /api/about` | the version, the repository, and what « Give my opinion » may attach: system, Python, the kinds of the engines (never an address) |

```
curl -s -X POST localhost:4420/api/projects -H "Content-Type: application/json"   -d '{"items": [{"source": "D:/Series/S1/e01.mkv"}], "settings": {"languages": ["fr"], "spend_agreed": true}, "start": true}'
curl -s localhost:4420/api/projects/<id>
```

## Good to know

- **Cost before spending.** With a paid translator, the project stops after the transcription and shows the tokens and the price for each model; a video run on its own from its line stops the same way, and its button shows its cost first. The dubbing never starts a translation by itself.
- **A language the engine does not know.** When a transcription looks little like its language, the video waits with a warning before any review or translation, even free: you cancel it, ask a model which language it hears, or go on anyway.
- **Nothing is done twice.** A step whose result is on the disk is skipped. A project resumes after an interruption, a stopped download resumes where it was, a stopped dubbing keeps the sentences it already made, and changing a language or the layout does not transcribe again.
- **Two orders of work.** Step by step (every video through one step, then the next: the cost of every translation before any is paid) or video by video (a first video finished sooner).
- **Your edits are kept.** A `.srt` edited by hand is not overwritten; the dubbing and the MKV use your version.
- **Proper names and words heard wrong.** The transcription often distorts rare names and words, and sometimes makes a sentence up during a silence. The optional AI review (the names only, or every subtitle; by Claude, a local model or any OpenAI-compatible API) proposes fixes, and nothing is changed without your validation. For a video in a language you do not read, a project can apply by itself the fixes the model says sure (a box under its AI review, off by default): never a removed line, the rest stays to decide, and what was applied is listed and can be undone. A small local model misses more of them than a large one, and is also wrong with confidence.
- **Short lines of a dialogue.** A sentence too short to clone a voice well is completed only with nearby lines of the same person, told apart by a speaker-recognition model (WavLM, 380 MB, downloaded on the first dubbing): a man does not take the voice of the woman who answers him.
- **The original is respected.** The MKV is made next to the video, without re-encoding. An option puts it in its place; the original then goes to the recycle bin.
- **A downloaded file keeps its address.** Added later to another project, it still offers the audio tracks and the subtitles of its site (Download tab of its line), and pasting its address into that project does not download it a second time.
- **File names.** A downloaded video is named after its title. The characters a disk refuses are replaced by yt-dlp, and a title too long for a file name is shortened.
- **The service stops by itself** after 60 minutes without activity (it can be changed), or, started by the application, once its window is closed; running work is never interrupted.
- **What leaves your machine.** Nothing but what you choose: the sites of the videos (yt-dlp), the audio to your transcription server if it is on another machine, the text of the subtitles to a translation API if you use one, and the download of the voice models (dubbing, translated voice). No telemetry; the service listens on `127.0.0.1` only, unless you set it up for a phone ([Security](SECURITY.md)).
- **Where your data is.** The settings in `config.json` in the user folder (`%LOCALAPPDATA%\subtitles` on Windows, `~/.config/subtitles` elsewhere, or the folder chosen in Settings > Folders); each project in a `dl-sub-dub.project.json` in its folder; the working files in `.work` of the output folder.

## Troubleshooting

| What you see | What to look at |
|---|---|
| "The dl-sub-dub service does not answer" | It stopped (by itself after 60 min, or closed): run `python -m subtitles.web` again, or click the shortcut of the application. |
| **Test** fails for the transcription | Is the server running, at the right address? A server that returns only segments, without word timestamps, is refused. |
| A YouTube download fails | Update yt-dlp (the page offers it when it is old) and check its JavaScript runtime (Deno, or Node 22 or later). |
| "Downloads on hold: yt-dlp cannot solve the challenge of YouTube" | YouTube changed its player: the download would be slowed down or in a poorer format. **Update and resume**; if yt-dlp was already up to date, the fix is not out yet: try again later, or **Go on all the same**. |
| A video needs an account | Add `--cookies-from-browser firefox` (or your browser) in **Settings › Downloads**. |
| "Doubtful language" on a video | The transcription engine probably does not know the language spoken (Parakeet: 25 European languages) and wrote it by ear: cancel the video, or use an engine that knows that language. If your engine does know it, its [list of function words](docs/reference.md#the-lists-of-function-words) is missing. |
| A subtitle shows while nobody speaks | The transcription model "heard" words in a noise, a crowd or music. Delete that subtitle in the `.srt` of each language: your edits are kept, and a new dubbing will no longer say it. |
| The dubbing runs out of memory, or becomes very slow | Choose "One AI at a time" (settings of the project, Graphics card), or run **Check the graphics card**. |
| transcription-handy-like without Docker on Windows: `WinError 4551` | Smart App Control blocks its libraries: use Docker. |

## Limits

- Sites that need an account need your cookies (a yt-dlp option).
- The dubbing has only been tried with an NVIDIA graphics card (OmniVoice) and on the processor alone (Pocket TTS; OmniVoice there is about 30 times slower). On an Apple Silicon Mac or an AMD card it should work, but I could not check it: [tell me](#dubbing). The voice model of OmniVoice does not allow commercial use.
- The subtitles are as good as the transcription.
- The Video calls and listening tab has only been tried on Windows, and the Conversation on a phone only with an Android phone (Chrome).
- **Where it was run.** The whole tool on Windows 11, and on Linux inside WSL 2. On a Linux of its own, only the Conversation for a phone (Debian, installed by hand and in a container): the other tabs, the dubbing and the window of the application were not tried there. **Nothing was ever tried on macOS**: the code provides for it (the chip of a Mac, its dialog boxes), and the tests run on Linux and on Windows only.
- The page and the messages are in English and French; [adding a language](docs/reference.md#languages-of-the-interface) takes one JSON file.

## Going further

- [Reference](docs/reference.md): the chain of one video step by step, the steps in detail, the command line, the service.
- [The Conversation on a phone](docs/phone.md): the service on a home server, in a container beside Tailscale ([docker/](docker/README.md)) or behind your own proxy and VPN, the icon on the home screen.
- [Video calls and listening: the tools to install](docs/video-calls.md).
- [The AI models](docs/models.md): which ones on which machine, our measures, how to measure on yours, the installation, the temperature of the card.
- [How the code fits together](docs/code.md): the architecture, its diagrams and its choices.
- [Security](SECURITY.md) · [AGENTS.md](AGENTS.md) · [Changelog](CHANGELOG.md)

## Development

**What this repository shows:** a Python package with no runtime dependency outside the standard library (`dependencies = []` in [pyproject.toml](pyproject.toml)), which drives FFmpeg and yt-dlp as subprocesses. The transcription comes with word timestamps from a server you run, [transcription-handy-like](https://github.com/DamienBecherini/transcription-handy-like) or any OpenAI-compatible one; the translation goes through a local LLM, the Claude API, Claude Code or any OpenAI-compatible API. More than 800 pytest tests, in which the engines, yt-dlp and the dubbing worker are fakes and nothing goes on the network, run with a ruff lint on every push and pull request (Python 3.11 and the latest stable release); more than 40 of them drive the page in a real browser (Playwright), on real small videos.

```
.venv/bin/pip install -e ".[dev,claude]"
.venv/bin/pytest -q
.venv/bin/ruff check .
.venv/bin/pip install -e ".[ui]"          # optional: the tests of the page in a real browser (Playwright), skipped without it
```

## License

MIT, see [LICENSE](LICENSE). The engines you connect have their own licences, gathered in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md): in particular, the voice model of OmniVoice is under CC BY-NC (non-commercial use).
