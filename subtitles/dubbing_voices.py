"""The voices that dub a video, behind one port: dubbing_worker.py asks for a sentence and does not know the engine.

The port: `card` (made for the graphics card), `steps`, and three members: `identity(clone)` (what its sentences are named after: another engine, model or voice is
another sentence), `clones(ref)` (can it clone this passage here, asked once before the first sentence) and
`say(text, language, ref, ref_text, seconds, room)`, the sentence as mono samples at RATE. `ref` and `ref_text` are
the passage of the original voice to clone; None: the neutral voice, the same for the whole video. `seconds` is the
time of the sentence in the video, `room` the time before the next one starts.

- OmniVoice fits a sentence to its time itself (`duration`), and clones whatever it is given.
- Pocket TTS, on the processor, does neither by itself. A sentence longer than its room is said faster, its pitch
  kept (`faster`: ffmpeg's atempo, FASTEST at most). It clones only with the weights that Kyutai gives once its
  conditions are accepted on Hugging Face: without them `clones` says no, and the video gets the neutral voice.

Another engine is one more class here and its type in VOICES (and in `subtitles/voices.py`: DUBS). Run in the
environment of the engine: does not depend on the subtitles package. voice_worker.py takes from here what the voice
of a conversation shares with a dubbing: the voices of Pocket TTS and the neutral voice of OmniVoice.
"""
import subprocess
from pathlib import Path

RATE = 24000
FASTEST = 1.35                  # said faster than this, a sentence is hard to follow
SLACK = 1.03                    # 3 % over its room: left as it is
QUIET = 0.004                   # under this, the start and the end of a sentence are silence
EDGE_S = 0.05                   # the silence kept around a sentence

POCKET_LANGUAGES = {"en": "english", "fr": "french", "de": "german", "es": "spanish", "it": "italian", "pt": "portuguese", "nl": "dutch"}
POCKET_NEUTRAL = "alba-mackenna/casual"                                 # a voice of Kyutai's own, the same every time
POCKET_READY_MADE = "alba"                                              # one of its ready-made voices: no account needed
# The voices of Kyutai are downloaded at their first use: this version of them, not the latest (the models of Pocket
# TTS have theirs written in the package, whose version the installer fixes).
POCKET_VOICES = "hf://kyutai/tts-voices/{voice}.wav@323332d33f997de8394f24a193e1a76df720e01a"
NEUTRAL_SEED = 1234                                                    # OmniVoice: the neutral voice drawn once, always the same
NEUTRAL_TEXT = {"fr": "Bonjour, je vais vous lire la traduction de ce qui vient d'être dit.",
                "en": "Hello, I am going to read you the translation of what was just said."}


def pocket_voice(voice: str | None) -> str:
    """Where a neutral voice of Pocket TTS is: an address or a file as it is, otherwise a voice of kyutai/tts-voices."""
    voice = (voice or POCKET_NEUTRAL).strip()
    return voice if "://" in voice or voice.endswith(".wav") else POCKET_VOICES.format(voice=voice)


def pocket_print(model, ref, neutral: bool):
    """The print of a voice from its recording. Pocket TTS makes one only with the weights that clone a voice, which
    need Kyutai's conditions accepted on Hugging Face and a sign-in: without them, the neutral voice is one of its
    ready-made voices (no account), and a voice to clone stays refused, with its reason."""
    try:
        return model.get_state_for_audio_prompt(ref)
    except ValueError:
        if not neutral:
            raise
        return model.get_state_for_audio_prompt(POCKET_READY_MADE)


def omni_neutral(model, torch, language: str, folder: Path) -> tuple[str, str]:
    """The neutral voice of OmniVoice (its recording, its text): drawn once with a fixed seed, kept as a reference so
    that every sentence has it."""
    ref = Path(folder) / "neutral-omnivoice.wav"
    text = NEUTRAL_TEXT.get(language, NEUTRAL_TEXT["en"])
    if not ref.is_file():
        import soundfile as sf
        torch.manual_seed(NEUTRAL_SEED)
        audio = model.generate(text=text, language=language if language in NEUTRAL_TEXT else "en", num_step=32)[0]
        sf.write(ref, audio, RATE)
    return str(ref), text


def trimmed(audio, rate: int = RATE):
    """The sentence without the silence before and after it (EDGE_S of it kept): what it lasts is what is said."""
    import numpy as np
    loud = np.flatnonzero(np.abs(audio) > QUIET)
    if not len(loud):
        return audio
    edge = int(EDGE_S * rate)
    return audio[max(0, loud[0] - edge):loud[-1] + 1 + edge]


def tempo_for(seconds: float, room: float) -> float:
    """How much faster a sentence of `seconds` is said to hold in `room`: 1 when it holds (or nearly), FASTEST at most."""
    if room <= 0 or seconds <= room * SLACK:
        return 1.0
    return min(seconds / room, FASTEST)


def faster(audio, room: float, rate: int = RATE, run=subprocess.run):
    """The sentence said faster when it is longer than its room, the pitch kept (ffmpeg: atempo)."""
    import numpy as np
    tempo = tempo_for(len(audio) / rate, room)
    if tempo == 1.0:
        return audio
    done = run(["ffmpeg", "-loglevel", "error", "-f", "f32le", "-ar", str(rate), "-ac", "1", "-i", "pipe:0",
                "-filter:a", f"atempo={tempo:.3f}", "-f", "f32le", "pipe:1"],
               input=np.asarray(audio, dtype=np.float32).tobytes(), capture_output=True, check=True)
    return np.frombuffer(done.stdout, dtype=np.float32)


class OmniVoiceDub:
    """OmniVoice: clones the passage it is given, and fits the sentence to its time itself."""
    card = True                 # made for the graphics card: on the processor alone it is slow, and the log says so

    def __init__(self, job: dict, device: str, folder: Path, log):
        import torch
        from omnivoice import OmniVoice
        self.torch, self.folder, self.steps, self.name = torch, Path(folder), int(job["steps"]), job["model"]
        # half precision on a card only: the processor and the Apple chip compute in full precision
        self.model = OmniVoice.from_pretrained(job["model"], device_map="cuda:0" if device == "cuda" else device,
                                               dtype=torch.float16 if device == "cuda" else torch.float32)

    def identity(self, clone: bool) -> str:
        return self.name if clone else f"{self.name}:neutral"          # (cloned: the name it always had, so a resume takes its sentences)

    def clones(self, ref) -> bool:
        return True

    def say(self, text, language, ref, ref_text, seconds, room):
        if ref is None:
            ref, ref_text = omni_neutral(self.model, self.torch, language, self.folder)
        return self.model.generate(text=text, ref_audio=str(ref), ref_text=ref_text, duration=seconds,
                                   num_step=self.steps, language=language)[0]


class PocketDub:
    """Pocket TTS on the processor: one model a language; a sentence too long for its room is said faster."""
    steps = 0
    card = False

    def __init__(self, job: dict, device: str, folder: Path, log):
        from pocket_tts import TTSModel
        self.TTSModel, self.models, self.prints = TTSModel, {}, {}
        self.voice = (job.get("neutral_voice") or POCKET_NEUTRAL).strip()
        self.language = job["language"]
        if self.language not in POCKET_LANGUAGES:
            raise SystemExit(f"Pocket TTS does not speak this language: {self.language} (it speaks {', '.join(POCKET_LANGUAGES)})")

    def identity(self, clone: bool) -> str:
        return "pocket-tts:cloned" if clone else f"pocket-tts:{self.voice}"

    def model_of(self, language):
        name = POCKET_LANGUAGES[language]
        if name not in self.models:
            self.models[name] = self.TTSModel.load_model(language=name)
        return self.models[name]

    def clones(self, ref) -> bool:
        try:
            self.model_of(self.language).get_state_for_audio_prompt(str(ref))
        except ValueError:                               # the weights that clone a voice are not here (see pocket_print)
            return False
        return True

    def say(self, text, language, ref, ref_text, seconds, room):
        model = self.model_of(language)
        if ref is not None:
            state = model.get_state_for_audio_prompt(str(ref))
        else:
            if language not in self.prints:
                self.prints[language] = pocket_print(model, pocket_voice(self.voice), neutral=True)
            state = self.prints[language]
        audio = model.generate_audio(state, text).detach().cpu().numpy().astype("float32").reshape(-1)
        if model.sample_rate != RATE:
            import torch
            import torchaudio
            audio = torchaudio.functional.resample(torch.from_numpy(audio), model.sample_rate, RATE).numpy()
        return faster(trimmed(audio), room)


VOICES = {"omnivoice": OmniVoiceDub, "pocket": PocketDub}       # by the type of the engine (subtitles/voices.py)
