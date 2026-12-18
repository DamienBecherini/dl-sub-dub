# The AI models: which ones, on which machine

*[Français](models.fr.md)*

dl-sub-dub holds no AI model. It gives four jobs to models that other programs run: **listen** (sound to text), **translate**, **speak** (text to voice) and, in the Around the table tab, **know who speaks**. Which models to take depends on the machine, and finding a set that fits took days of trials on ours. This page gives the result, says how far each figure can be trusted, and how to measure on your own machine.

The short way, on any machine:

```
.venv/bin/python -m subtitles.setup            # Windows: .venv/Scripts/python -m subtitles.setup
```

It reads the machine (processor, RAM, graphics chips, free disk), says what each tab still lacks, which models are advised here and which model servers already answer. **Settings › Installation** shows the same on the page, with a button to use a server found and one to install each small model. Add `--json` for a program or an agent, `--commercial` to leave out the models whose licence forbids commercial use, `--offline` to leave out what needs the internet.

## Who starts what

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/en/who-starts-what-dark.svg">
  <img src="images/en/who-starts-what-light.svg" alt="dl-sub-dub starts the transcription and the voices itself; a big translation model is started by its own server, with or without a supervisor">
</picture>

Three kinds of things, and only the first one is in this repository:

- **The code of dl-sub-dub**: the service, and three small programs it starts itself in a Python environment of their own (the voice, the dubbing, who speaks), because their libraries (PyTorch) weigh several GB and have nothing to do in the service.
- **Other programs**, which dl-sub-dub talks to over HTTP: a transcription server, and a model server for the translation (llama.cpp, PolyStrata, Ollama, LM Studio, or an API over the internet). An entry of the settings with a `command` is started when needed and stopped afterwards; without one, the server already running is used.
- **The models**: files on the disk, from 30 MB to 36 GB, each under its own licence.

A **supervisor** is optional: a program of yours that starts and stops the big models, one at a time, for several tools that share the same graphics card (setting `supervision`). dl-sub-dub works the same without one.

## The models, and what each one takes

| Job | Model | Download | Licence | Where it runs, what it takes |
|---|---|---|---|---|
| Listen | **Parakeet Ultra, Q8** | 0.7 GB | CC BY 4.0 | The processor. No graphics card. |
| Listen | **Cohere Transcribe 2.0, Q4** | 1.4 GB | Apache 2.0 | The graphics chip of a recent Intel processor (Arc), or the processor with 12 cores or more. Fewer wrong words in a room where people talk over each other. |
| Translate | **Qwen4-35B-A3B, 2 bits** (UD-IQ2_XS) with [PolyStrata](https://github.com/simplexai-labs/PolyStrata) | 24.5 GB | Apache 2.0 | NVIDIA card: 5.8 GB of video memory and about 8 GB of RAM. The fastest we measured: it follows a conversation. |
| Translate | **Qwen3.6-35B-A3B, 4 bits** (UD-Q4_K_XL) with llama.cpp | 22 GB | Apache 2.0 | NVIDIA card: about 6 GB of video memory, and nearly all of 32 GB of RAM. Slower; fine for videos, which wait. |
| Translate | **Qwen4-35B-A3B, 4 bits** (UD-Q4_K_XL) with PolyStrata | 36.2 GB | Apache 2.0 | A card of 16 GB and 32 GB of RAM. Not run by us. |
| Translate | **TranslateGemma 4B, Q8** with llama.cpp | 4.1 GB | Gemma | 4.6 GB of video memory. Fast, but three times more mistakes: when nothing bigger fits and it must stay local. |
| Translate | **Claude**, or another API | none | (a service) | Nothing on the machine. Paid or on a subscription; the text goes to the provider. |
| Speak | **OmniVoice** | 3.3 GB | **CC BY-NC: non-commercial** | NVIDIA card, 4.3 GB of video memory. Clones a voice, many languages. On the processor: for a trial only (30 times slower). |
| Speak | **Pocket TTS** | 0.3 GB a language | CC BY 4.0 (its code: MIT) | The processor. Seven languages. Speaks in the Conversation and dubs the videos, without a graphics card. A ready-made voice without any account; cloning a voice needs its conditions accepted on Hugging Face (the page says which step is missing). |
| Who speaks | **Nemotron 3 Diarization** and **WeSpeaker ResNet34** | 0.5 GB | OpenMDW 1.1, CC BY 4.0 | NVIDIA card, less than 0.5 GB of video memory; the print of each voice is computed by the service itself. |

The licence is that of the model, which is not always that of its code: read it before a professional use. The list is data, in [`subtitles/models.toml`](../subtitles/models.toml): a model is added there, not in the code.

## Which set, for which machine

What `python -m subtitles.setup` advises. The videos work one step at a time, so their models never share the card; a conversation needs them all at once, and that is what decides.

| Machine | Videos and files | Conversation | Around the table | How far to trust it |
|---|---|---|---|---|
| **NVIDIA card of 8 GB, 32 GB of RAM, recent Intel chip** | Parakeet · Qwen3.6 4 bits · OmniVoice | Parakeet · Qwen4 2 bits · Pocket TTS | Cohere on the Intel chip · Qwen4 2 bits · Nemotron · Pocket TTS | **Measured**: our test machine. |
| NVIDIA card of 8 GB, 16 GB of RAM | Parakeet · Qwen4 2 bits · OmniVoice | Parakeet · Qwen4 2 bits · Pocket TTS | Parakeet · Qwen4 2 bits · Nemotron · Pocket TTS | Published: 16 GB of RAM is the floor PolyStrata gives for this model. Not tried. |
| NVIDIA card of 12 GB, 32 GB of RAM | As with 8 GB | Parakeet · Qwen4 2 bits · **OmniVoice** (10.1 GB) | Cohere on the processor · Qwen4 2 bits · Nemotron · **OmniVoice** (10.6 GB) | Computed from the sizes measured one by one. Never run together. |
| NVIDIA card of 16 GB or more, 32 GB of RAM | Parakeet · **Qwen4 4 bits** · OmniVoice | Parakeet · Qwen4 4 bits · OmniVoice (13.3 GB) | Cohere · Qwen4 4 bits · Nemotron · OmniVoice (13.8 GB) | Computed. Not tried. |
| NVIDIA card of 6 GB | Parakeet · an API (TranslateGemma if it must stay local) · OmniVoice | The same | The same, with Nemotron | Computed. |
| AMD card of 16 GB, 32 GB of RAM | Parakeet · Qwen4 4 bits · Pocket TTS | Parakeet · Qwen4 4 bits · Pocket TTS | Cohere on the processor · Qwen4 4 bits · Nemotron on the processor · Pocket TTS | Published by PolyStrata for the translation (RX 9070 XT, about 14 GB taken); the rest computed. Not tried. |
| Apple Silicon, 32 GB | Parakeet · Qwen4 2 bits · Pocket TTS | Parakeet · Qwen4 2 bits · Pocket TTS | The same, with Nemotron on the processor | Published and computed. **dl-sub-dub itself was never tried on macOS.** |
| No graphics card, a smaller one, or little RAM | Parakeet · an API · Pocket TTS | Parakeet · an API · Pocket TTS | Parakeet · an API · Pocket TTS; who speaks only with 12 cores, or on a small card | Computed; each piece measured on the processor. |

Two things the table cannot say in a cell:

- **On the processor, Cohere and Nemotron are advised from 12 cores.** With fewer, Parakeet listens, and nothing tells who speaks unless a graphics card holds Nemotron.
- **On a card of 12 GB, the cloned voice beside the translation model is your decision.** Under 16 GB the tool does not put them together by itself: in the Conversation and the video calls, OmniVoice leaves the card to a local translation model as long as the setting "Graphics card" is not on "Translation model and dubbing together", and Around the table takes a voice on the processor unless `voice_engine` of `[table]` names another. Measure first (below), then set them.

Three words, always given with an advice:

- **Measured**: the whole set ran as advised on a machine like yours.
- **Published**: the figure comes from the authors of the engine or of the model, on another machine.
- **Computed**: from the sizes of the files and what was measured elsewhere. It should fit; nobody ran it.

It is advice, never a gate: every engine can be set by hand in the Settings.

### The room on a card of 8 GB

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/en/card-room-dark.svg">
  <img src="images/en/card-room-light.svg" alt="On a card of 8 GB, a big translation model and who speaks fit together; the same model and the cloned voice do not">
</picture>

On Windows a card that is full does not stop: it overflows into the RAM without a word, and everything becomes ten times slower. That is why the advice keeps 0.7 GB for the screen and the system and 0.4 GB of margin, and why a cloned voice beside a big translation model waits for a card of 12 GB (and, under 16 GB, for your word: see above).

## What we measured

On the test machine: a laptop with a Core Ultra 9 285H, 32 GB of RAM, an RTX 5070 Laptop of 8 GB and the Arc 140T chip of the processor, Windows 11, in December 2026.

**Listen**: German, people around a table, the same recording played close to the microphone, at 1 m and at 2 m. Wrong words:

| Model | Close | 1 m | 2 m | Speed |
|---|---|---|---|---|
| Cohere Transcribe 2.0, Q4 | 21% | 20% | 23% | about 0.5 s for 12 s of sound, on the Intel chip |
| Parakeet Ultra, Q8 | 25% | 28% | 31% | 0.63 s, on the processor |
| Qwen3-ASR 1.7B | 29% | 33% | 40% | |
| Whisper large-v3 turbo | 30% | 34% | 44% | |

These are hard recordings (several voices, some at once); a single clear voice gives far fewer wrong words.

**Translate**: 42 sentences of a family evening, from German into French, a sentence at a time:

| Model and engine | A sentence | Sentences with a mistake | Takes |
|---|---|---|---|
| Qwen4-35B-A3B 2 bits, PolyStrata | 0.35 to 0.6 s | about 2 | 5.8 GB of video memory, about 8 GB of RAM |
| Qwen3.6-35B-A3B 4 bits, llama.cpp | 1.5 s (0.49 s once tuned) | about 2 | about 6 GB of video memory, nearly all the RAM |
| TranslateGemma 4B Q8, llama.cpp | 0.3 s | about 7 | 4.6 GB of video memory |
| Claude Opus, on a subscription (Claude Code) | 1.4 to 1.5 s | | nothing on the machine |
| Claude Sonnet, API | 0.5 to 0.9 s | | nothing on the machine |

**Speak**: OmniVoice, about 0.5 s a sentence on the card (4.3 GB of video memory); Pocket TTS, about 0.5 to 0.7 s a sentence on the processor once started. **Dub a video without a graphics card**: Pocket TTS, about 30 s for a video of 38 s with its neutral voice (most of it the voice taken out of the background), about 1 min 20 with the voices cloned, inside WSL 2; OmniVoice on the processor takes 18 min for that video, and stays possible for a trial.

**Who speaks**: Nemotron 3 Diarization, 464 MB of video memory; a minute of sound read in less than 4 s.

**The whole chain of Around the table** (Cohere, Qwen4 2 bits, Nemotron, Pocket TTS): the translation appears about 2 s after the end of the sentence; the card stays between 6.5 and 7.0 GB.

## Measure on your machine

An advice marked "computed" is settled in two minutes:

```
.venv/bin/python -m subtitles.setup --measure table      # or videos, conversation, live
```

It needs nothing of yours, no microphone, no video: the voice says a sentence, the transcription listens to that sentence, the translator translates five written ones, with the translation model loaded meanwhile as in a real use. It reports the time of each engine and the memory of the card at its highest, which says whether the set fits. On the test machine:

```
The engines of the tab Around the table, measured together
  transcription: Cohere Transcribe 2.0, on the Intel chip of this PC · ready in 8.1 s · 0.33 s a sentence · 8 words out of 8 heard right
  translation: Qwen 4, 2 bits, on this PC · ready in 24.3 s · 0.31 s a sentence
      Guten Abend, schön, dass ihr da seid.  →  Bonsoir, je suis content que vous soyez là.
  voice: Pocket TTS · ready in 8.1 s · first sentence in 2.87 s (the next ones are faster)
  graphics card: 6.2 GB used at the highest, out of 8 GB: this set fits
  highest temperature: 55 °C, 31 °C left before the card slows down
```

The engines are run as the tab runs them: together for the Conversation, the video calls and the table; for `videos`, one step at a time when the card cannot hold the translation model and the dubbing together (the translation first, its model stopped, then the voice that dubs), and the first line says so.

Do not run it during a project or a listening: it loads the card. A paid translator is asked five short sentences, well under a cent.

**The models age fast.** The choice above was last looked at on the date written in `models.toml` (`checked`); after four months the page and the command say so. Before installing 25 GB, look for what came out since: a newer model of the same size often does better. Then measure it the same way.

## Installing

### The small models: from the page

**Settings › Installation**, or the command line:

```
.venv/bin/python -m subtitles.setup --install pocket-tts          # says what it would do
.venv/bin/python -m subtitles.setup --install pocket-tts --yes    # does it
```

| Model | `--install` | Downloaded |
|---|---|---|
| Pocket TTS (voice, processor) | `pocket-tts` | 0.1 GB, then about 0.3 GB a language at its first sentence |
| OmniVoice (voice and dubbing, graphics card) | `omnivoice` | 3.7 GB |
| Who speaks | `nemotron-3-diarization` | 0.5 GB |

The first one installed also brings PyTorch into the same environment: 2.2 GB with an NVIDIA card, 0.2 GB without. Everything goes into one folder (`models` in the folder of the application: `%LOCALAPPDATA%\subtitles` on Windows, `~/.config/subtitles` elsewhere), never into the environment of dl-sub-dub, with the versions the measures were made with, everything these bring with them at the versions the installer was tried with ([`subtitles/models-constraints.txt`](../subtitles/models-constraints.txt): the three models installed and started, on Windows and on Linux inside WSL 2), and each model at a fixed revision: those the installer downloads, and those Pocket TTS fetches at its first sentence, whose revisions its package names. The packages are not checked against a known print (no `--require-hashes`). The settings are updated at the end. To remove them, delete that folder.

Before downloading, the page says the size, the folder and the licence, and asks.

### The big ones: their own installer

A translation model is 20 to 36 GB and depends on the card, the driver and the system: its engine has an installer that knows them better than this tool would.

- **[PolyStrata](https://github.com/simplexai-labs/PolyStrata)** (the Qwen4 models): download it, then `START-HERE.bat --family qwen4` on Windows, `./setup.sh --family qwen4` on Linux and macOS. It asks which size, downloads the model and serves it on `http://127.0.0.1:8080`.
- **llama.cpp** (`llama-server -m <model.gguf> --port 8080`), **Ollama**, **LM Studio**: any server with an OpenAI-compatible API.
- **Transcription**: [transcription-handy-like](https://github.com/DamienBecherini/transcription-handy-like), three commands with Docker; Parakeet on the processor by default, Cohere Transcribe 2.0 with `TRANSCRIPTION_MODEL=cohere-transcribe-2` ([choose the model and the device](https://github.com/DamienBecherini/transcription-handy-like#choose-the-model-and-the-device)).

Once a server answers, **Settings › Installation** lists it under "Model servers answering on this machine" with a **Use** button, which writes it into the settings. To have dl-sub-dub start it only when needed and stop it afterwards, give its entry a `command` (an example is in [`subtitles/config.toml`](../subtitles/config.toml), under `[[translators]]`).

### Windows without WSL

Nothing here needs WSL. Tried on Windows 11 in December 2026, with the environment made by the page: Pocket TTS (0.5 s a sentence), OmniVoice on the card (0.55 s a sentence, 3.6 GB of video memory), who speaks (a minute of sound in 3.8 s) and the whole dubbing of a video of 37 s in 29 s. An environment inside WSL still works (`"wsl": true` on the engine).

### Not tried

- The page and the installation on Linux alone and on macOS (the automatic tests run on Linux, without any model).
- A card of 12, 16 or 24 GB, an AMD card, Apple Silicon: every line marked "computed" or "published" above.
- The download of OmniVoice by the installer (its libraries were installed that way; the model was already on the disk).

Did you try one of these? [Tell me how it went](https://github.com/DamienBecherini/dl-sub-dub/issues/new): the machine, and the output of `python -m subtitles.setup --measure`.

## The temperature of the card

A graphics card protects itself: at its limit it slows down, then switches off before any damage, on every machine. dl-sub-dub adds the step before: a local translation model **it started itself** is stopped when the card stays 15 s within 3 °C of the point where it would slow down, and the page says why instead of just becoming slow. After two minutes it can start again.

Nothing to set: the card says itself how far it is from its limit (`nvidia-smi`, `temperature.gpu.tlimit`), so the rule is right for a desktop card and for a thin laptop alike. Limits:

- NVIDIA cards only. An AMD, Intel or Apple chip, or an older NVIDIA card that does not say its margin, is left to its own protection.
- Only what dl-sub-dub started. A server you started yourself, or one started by a supervisor, is not stopped: it is theirs.
- The voices and the dubbing run for a few seconds to a few minutes at a time and are not watched.

If it happens, the cause is nearly always the air: a laptop on a bed, a dusty fan, a hot room.
