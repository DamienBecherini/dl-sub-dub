# Around the table: installing it and using it

*[Français](table.fr.md)*

The **Around the table** tab (`/static/v2/table.html`) listens without a break to several people who speak another language than yours: each sentence
becomes a bubble, in the order they come, with what was said then its translation, in the colour of the person who speaks. A button, or the space bar,
is there to speak in your turn: your sentence is translated and said aloud.

**Being tried**: measured on conversations put together for it (8 German voices that interrupt each other) and on the video of a family evening, not in a
real room yet.

## What it needs

| For what | What | Without it |
|---|---|---|
| Hearing | A microphone, and `pip install ".[table]"` (SoundCard, onnxruntime) | The tab does not start |
| Transcribing, translating | A transcription and a translator of the Settings | The tab does not start |
| Knowing who speaks, and cutting where the voice changes | [Nemotron-3-Diarization](https://huggingface.co/nvidia/Nemotron-3-Diarization) in a Python environment with torch and transformers (about 0.5 GB of graphics card) | The sentences are cut at the silences |
| Recognising the same person | A [WeSpeaker](https://github.com/wenet-e2e/wespeaker) model in ONNX (`voxceleb_resnet34_LM.onnx`, on the processor) | The bubbles stay grey |
| Saying your sentences | A voice engine; Pocket TTS, on the processor, leaves the card to the translator | Your translation is only shown |

**Installing "who speaks".** In **Settings › Installation**, the **Install** button beside it: it says the size (0.5 GB, plus PyTorch the first time), the
folder and the licences, and asks. Or the command line:

```
.venv/bin/python -m subtitles.setup --install nemotron-3-diarization          # says what it would do
.venv/bin/python -m subtitles.setup --install nemotron-3-diarization --yes    # does it
```

Both models are downloaded into a Python environment of their own, and the `speakers` table below is written for you. The voice is installed the same
way (`pocket-tts`). Tried on Windows 11, without WSL.

The settings, in the `config.json` of the user (each field is explained in `subtitles/config.toml`, `[table]`). Installed from the page, `speakers` is
already there, with its paths; this example is one written by hand, with the environment of "who speaks" inside WSL:

```json
"table": {
  "transcription": "local",
  "translator": "local",
  "voice_engine": "pocket",
  "speakers": {
    "command": ["wsl", "--", "/home/me/table/.venv/bin/python"],
    "wsl": true,
    "model": "/home/me/models/Nemotron-3-Diarization",
    "voiceprint": "~/models/voxceleb_resnet34_LM.onnx"
  }
}
```

A local translator whose entry has a `command` (or a `supervision`, a service that starts it) is started with the listening and stopped with it: it
gives the graphics card back. `extra`, in that entry, adds fields to each request (for instance `{"reasoning_effort": "none"}` for a model that thinks before it answers).

**Without internet**: everything works offline if the transcription, the translator and the voice are on this machine, once their models are downloaded.
The page says "Everything stays on this computer" when the transcription and the translator are on it, otherwise what leaves it.

## Using it

- **The names**: nobody introduces themselves. A colour comes with each voice; a click on "Voice 2" names it, for all its bubbles and the next ones. Two
  colours for one person: the same name makes them one. A bubble given to the wrong person: **This bubble only**. "?": a sentence too short to know.
- **Speaking**: hold the button or the space bar, speak, release. The listening is deaf meanwhile, and while the voice speaks.
- **The voice that says the translation** is chosen before the start and while it listens, above the button: neutral, or yours once it is set
  (`my_voice` in `[table]`: the one at the start): `"neutral"`, a neutral voice; `"cloned"`, yours, from your longest sentence; `"recorded"`, yours, from a file made
  beforehand (`my_voice_file`, a WAV of 15 s or so). Best recorded in the language of the table: cloned from another one, the accent follows. If you do not
  speak it, OmniVoice can say that text once with your voice; read its licence before a professional use. Only your voice, or that of someone who agrees.
- **Pause** for a moment; **Stop** closes the engines (some twenty seconds to start again).
- **Where it stands matters more than the settings**: the computer near the middle of the table, away from the music and the kitchen. Two conversations at
  once get mixed: nothing here can tell them apart. On the family evening, with echo and noise added: about one word in four wrong at 1 m from the
  microphone and one in three at 2 m with Parakeet, one in five and nearly one in four with Cohere Transcribe ([the measures](models.md#what-we-measured)). Each sentence is transcribed with the ten seconds before it: alone, a short word comes out in any language.

## What is kept

- **The sound, never**: the last two minutes in memory, erased at the end.
- **The text, if you tick the box**: a `.txt` in the `Table` folder of the output folder.
- **The voices, if you tick the box**: to recognise the people named, the next days. A print of 256 numbers a person, not their sound; removed 7 days
  after it was first kept, even if the person spoke again since. **Remove all the voices** erases them at once. A voice too old is erased the first time
  the service starts after these 7 days: if the service is never started again, the file stays. Put `voices_dir` in a folder your backups leave out,
  otherwise they keep it longer.

A print of a voice makes it possible to recognise someone: it is sensitive personal data. **Ask for people's agreement**, for the listening as for their
voice. In Germany, listening to or recording a private conversation with a device without the agreement of those who speak may be punished (section 201
of the Criminal Code).
