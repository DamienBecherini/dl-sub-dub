# Third-party notices

**English** · [Français](THIRD_PARTY_NOTICES.fr.md)

dl-sub-dub itself is under the MIT licence ([LICENSE](LICENSE)) and its service uses the Python standard library only.
It ships one third-party file, and it calls engines that you install yourself: each has its own licence, and you are
the one who accepts it. This file gathers them for the engines the documentation recommends (read in November 2026:
check the source before relying on it).

## Shipped with the tool

| File | What | Licence |
|---|---|---|
| `subtitles/web/static/vendor/preact-htm.js` | [htm](https://github.com/developit/htm) 3.1.1 with [Preact](https://github.com/preactjs/preact) 10, as one module (details in the [README of that folder](subtitles/web/static/vendor/README.md)) | htm: Apache-2.0; Preact: MIT |

## Called, not shipped

### Download and media

| Engine | Used for | Licence |
|---|---|---|
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | Downloading videos, playlists, tracks and subtitles of a site | The Unlicense |
| [FFmpeg](https://ffmpeg.org) (`ffmpeg`, `ffprobe`) | Extracting the audio, reading a file, making the MKV | LGPL 2.1 or later, or GPL, depending on the build you install |

### Transcription (recommended server)

| Engine | Used for | Licence |
|---|---|---|
| [transcription-handy-like](https://github.com/DamienBecherini/transcription-handy-like) | The transcription server | MIT (its own [notices](https://github.com/DamienBecherini/transcription-handy-like/blob/main/THIRD_PARTY_NOTICES.md) list what it uses) |
| Parakeet Ultra (`handy-computer/parakeet-ultra-gguf`) | Its speech model | CC BY 4.0 |
| Silero VAD v6.2 (`handy-computer/silero-vad-v6.2-gguf`) | Its voice detection | MIT |
| Cohere Transcribe 2.0 | The speech model advised around a table, when the server has it | Apache-2.0 |

### Translation

| Engine | Used for | Licence |
|---|---|---|
| A local model (llama.cpp, Ollama, LM Studio…) | Translating on your machine | That of the model you choose: read its card. The servers themselves: llama.cpp and Ollama are under MIT. |
| The Claude API, with the optional `anthropic` package (MIT) | Translating, reviewing the proper names | Anthropic's terms of service; paid |
| Claude Code, on your Claude subscription | Translating, reviewing | Anthropic's terms for that use of a subscription (they changed in 2026: check them) |
| Another OpenAI-compatible API | Translating | The provider's terms |
| The local models advised in [docs/models.md](docs/models.md): Qwen4-35B-A3B, Qwen3.6-35B-A3B, TranslateGemma 4B | Translating on your machine | Qwen: Apache-2.0; TranslateGemma: the Gemma terms of use. You download them yourself. |
| [PolyStrata](https://github.com/simplexai-labs/PolyStrata) | Running the 2-bit build of Qwen4 | MIT |

### The application window (optional)

Installed with `pip install ".[app]"`, for `python -m subtitles.app`.

| Package | Used for | Licence |
|---|---|---|
| [pywebview](https://github.com/r0x0r/pywebview), with bottle and proxy_tools | The window around the page | BSD-3-Clause; bottle and proxy_tools: MIT |
| pythonnet, clr_loader, cffi, pycparser (Windows, with pywebview) | Reaching the browser engine of Windows | MIT; pycparser: BSD-3-Clause |
| pywin32 (Windows) | The shortcut of the Start menu | PSF |
| The browser engine of the system: WebView2 (Windows), WebKit (macOS), GTK or Qt (Linux) | Showing the page | Part of the system, or installed with it |

### Dubbing (optional)

| Engine | Used for | Licence |
|---|---|---|
| [OmniVoice](https://github.com/k2-fsa/OmniVoice), the code (`omnivoice` on PyPI) | Cloning the voice | Apache-2.0 |
| OmniVoice, the pre-trained model (`k2-fsa/OmniVoice`) | Cloning the voice | **CC BY-NC: non-commercial use only** ("due to constraints from its training data", says its card) |
| Its audio tokenizer (Higgs Audio 2, in the same model) | Coding and decoding the audio | Boson Higgs Audio 2 Community License (based on the Meta Llama 3 Community License; an expanded licence is asked above 100,000 annual active users) |
| [Demucs](https://github.com/adefossez/demucs) | Separating the voice from the background | MIT |
| WavLM for speaker verification (`microsoft/wavlm-base-plus-sv`) | Telling the speakers apart | Not stated on its Hugging Face card: see the [WavLM repository](https://github.com/microsoft/unilm/tree/master/wavlm) |
| PyTorch, torchaudio, Transformers, SoundFile | Running the models | Apache-2.0 and BSD-style licences (PyTorch bundles several: see its package) |
| num2words | Reading numbers aloud | LGPL |

### The translated voice of the Conversation (optional)

OmniVoice, above, when the dubbing is installed; on the processor, Pocket TTS:

| Engine | Used for | Licence |
|---|---|---|
| [Pocket TTS](https://github.com/kyutai-labs/pocket-tts), the code (`pocket-tts` on PyPI) | Saying a translation with a cloned voice, on the processor | MIT |
| Its model with voice cloning (`kyutai/pocket-tts`) | Cloning the voice | CC BY 4.0, given once its conditions are accepted on Hugging Face; its card forbids "voice impersonation or cloning without explicit and lawful consent" |
| The neutral voice (`alba-mackenna`, in `kyutai/tts-voices`) | The voice of a person who is not cloned | CC BY 4.0 (other voices of that repository have other licences, some for non-commercial use only) |
| PyTorch, SoundFile, num2words | Running the model, writing the sound, reading numbers aloud | As for the dubbing |

### Video calls and listening (optional)

Installed with `pip install ".[live]"` and `".[overlay]"`, or by yourself ([docs/video-calls.md](docs/video-calls.md)).

| Tool | Used for | Licence |
|---|---|---|
| [SoundCard](https://github.com/bastibe/SoundCard) | Listening to the sound of the computer | BSD-3-Clause |
| [pywebrtc-audio](https://github.com/strands-labs/pywebrtc-audio) | The echo cancellation of WebRTC | Apache-2.0 |
| [soxr](https://github.com/dofuuz/python-soxr) | Resampling the voice played | LGPL 2.1 |
| [pycaw](https://github.com/AndreMiras/pycaw) (Windows) | Lowering the video call while a translation speaks | MIT |
| PySide6-Essentials (Qt) | The window « Subtitles on top » | LGPL-3.0-only, GPL-2.0-only or GPL-3.0-only |
| [VB-CABLE](https://vb-audio.com/Cable/) (Windows) | The virtual microphone given to the meeting app | Donationware: free to use, a donation is welcome (see its site) |
| [OBS Studio](https://github.com/obsproject/obs-studio) | The virtual camera | GPL v2 or later |

### Around the table (optional)

Installed with `pip install ".[table]"`, from Settings › Installation or by yourself ([docs/table.md](docs/table.md)); this repository ships none of it.

| Tool | Used for | Licence |
|---|---|---|
| [onnxruntime](https://github.com/microsoft/onnxruntime) | Running the model of the prints of the voices | MIT |
| [WeSpeaker](https://github.com/wenet-e2e/wespeaker), `voxceleb_resnet34_LM` | The print of each voice | The toolkit: Apache-2.0; the model: CC BY 4.0 |
| [Nemotron-3-Diarization](https://huggingface.co/nvidia/Nemotron-3-Diarization) | Who speaks when | See its page (OpenMDW 1.1) |
| PyTorch, Transformers, [librosa](https://github.com/librosa/librosa) | Running that model, in its own environment | BSD-style, Apache-2.0, ISC |

### The Conversation on a phone (optional)

What the guide ([docs/phone.md](docs/phone.md)) was tried with; none of it is needed on a computer.

| Tool | Used for | Licence |
|---|---|---|
| [Caddy](https://github.com/caddyserver/caddy) | The reverse proxy: HTTPS | Apache-2.0 |
| [Authelia](https://github.com/authelia/authelia) | The sign-in of the proxy | Apache-2.0 |
| [lego](https://github.com/go-acme/lego) | The certificate, by the DNS challenge | MIT |
| [WireGuard](https://www.wireguard.com/) | The VPN | The kernel module and its tools: GPLv2; the Android application: Apache-2.0 |
| [Tailscale](https://github.com/tailscale/tailscale) (the short way) | The VPN, the name and its certificate | The client: BSD-3-Clause; the service: Tailscale's terms, with an account |

The image built by `docker/Dockerfile` holds Python, the FFmpeg of Debian and, with the voice, what the section of
the translated voice lists: this repository ships none of it.

## What it means in practice

- Subtitles only (download, transcription, translation): nothing above restricts what you do with your subtitles, apart
  from the terms of a translation API if you use one.
- Dubbing: the voice model is for **non-commercial use**. And whatever the licence, clone a voice only with the right
  to use that voice and the content.
- The translated voice of a conversation, on the processor: the model of Pocket TTS allows a commercial use, with
  attribution, but not a voice cloned without the explicit and lawful consent of its owner. Ask the person in front
  of you, or keep the neutral voice for them (`other_voice` of the `[conversation]` table).
- The videos: download and process only those you have the right to use.
