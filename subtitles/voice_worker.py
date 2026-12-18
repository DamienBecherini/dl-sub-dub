"""Program run by web/voice.py in the environment of a voice engine (Settings › Engines › Voice): the translated voice of
the Conversation tab, one sentence at a time, the models kept loaded for the whole conversation.

The engines of the job, tried in their order for each sentence: OmniVoice on the graphics card (torch, omnivoice,
soundfile, num2words: under a second a sentence once loaded; the card full, it gives way for the rest of the
conversation), Pocket TTS on the processor (pocket-tts) for the 7 languages it knows. Never a machine voice: a sentence
none can say is not said.

Each voice is cloned from a recording of the person (the page's turn and its transcription), its print made once and
kept; « neutral » is one fixed voice, the same for the whole conversation.

Input: the job on the first line ({"engines": [{type, model, steps, device, neutral_voice}], "neutral_dir"}), then one
request a line ({"id", "text", "language", "voice", "ref_audio", "ref_text", "out"}); stops when its input closes.
Output: lines beginning with "» " and holding JSON: {"ready", "engine", "detail"} once, then {"id", "ok", "engine",
"seconds"} or {"id", "ok": false, "error"} for each request.
"""
import json
import sys
import time
import traceback
from pathlib import Path

for stream in (sys.stdin, sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="replace")

from dubbing_worker import numbers_to_words, pick_device  # noqa: E402 (its neighbour; imported before the input is read)

# What a conversation shares with a dubbing (dubbing_voices.py): the voices of Pocket TTS, the neutral voice of OmniVoice.
from dubbing_voices import (POCKET_LANGUAGES, POCKET_NEUTRAL, POCKET_READY_MADE, POCKET_VOICES,  # noqa: E402, F401 (some are read from here)
                            omni_neutral, pocket_print, pocket_voice)

LABELS = {"omnivoice": "OmniVoice", "pocket": "Pocket TTS"}


def words(text, language):
    """The numbers said in words (num2words); an environment without it (Pocket TTS alone): as they are."""
    try:
        return numbers_to_words(text, language)
    except ImportError:
        return text


def tell(**d):
    print("» " + json.dumps(d, ensure_ascii=False), flush=True)


def out_of_memory(e: BaseException) -> bool:
    t = f"{type(e).__name__} {e}".lower()
    return "out of memory" in t or "outofmemoryerror" in t


OMNI_MIB = 4300                                     # what OmniVoice takes (some 4 GB measured)


class Omni:
    """OmniVoice on the graphics card, the print of each voice kept."""
    name = "omnivoice"

    def __init__(self, e):
        if pick_device(e.get("device") or "auto") != "cuda":
            raise RuntimeError("no graphics card")
        import torch
        free = torch.cuda.mem_get_info()[0] // 2**20
        if free < OMNI_MIB:                        # Windows would not fail: it overflows into the RAM, and all of it crawls
            raise RuntimeError(f"graphics card taken by another program ({free} MiB free, {OMNI_MIB} needed)")
        from omnivoice import OmniVoice
        self.torch = torch
        self.model = OmniVoice.from_pretrained(e["model"], device_map="cuda:0", dtype=torch.float16)
        self.steps = int(e.get("steps") or 16)
        self.prints = {}

    def knows(self, language):
        return True

    def neutral(self, language, folder: Path):
        """The neutral voice: drawn once with a fixed seed, kept as a reference so that every sentence has it."""
        return omni_neutral(self.model, self.torch, language, folder)

    def say(self, r, folder: Path):
        ref, ref_text = (r["ref_audio"], r["ref_text"]) if r["voice"] != "neutral" else self.neutral(r["language"], folder)
        key = (r["voice"], ref)
        if key not in self.prints:
            self.prints[key] = self.model.create_voice_clone_prompt(ref_audio=ref, ref_text=ref_text)
        audio = self.model.generate(text=words(r["text"], r["language"]), language=r["language"],
                                    voice_clone_prompt=self.prints[key], num_step=self.steps, speed=r.get("speed"))[0]
        return audio, 24000

    def close(self):
        del self.model
        self.torch.cuda.empty_cache()


class Pocket:
    """Pocket TTS on the processor: one model a language, loaded at its first sentence."""
    name = "pocket"

    def __init__(self, e):
        from pocket_tts import TTSModel
        self.TTSModel = TTSModel
        self.models, self.prints = {}, {}
        self.neutral = pocket_voice(e.get("neutral_voice"))

    def close(self):
        self.models.clear()

    def knows(self, language):
        return language in POCKET_LANGUAGES

    @staticmethod
    def print_of(model, ref, neutral: bool):
        """The print of a voice from its recording (dubbing_voices.pocket_print: without the weights that clone a
        voice, the neutral voice is a ready-made one and a voice to clone stays refused)."""
        return pocket_print(model, ref, neutral)

    def say(self, r, folder: Path):
        name = POCKET_LANGUAGES[r["language"]]
        if name not in self.models:
            self.models[name] = self.TTSModel.load_model(language=name)
        model = self.models[name]
        ref = r["ref_audio"] if r["voice"] != "neutral" else self.neutral
        key = (name, r["voice"], ref)
        if key not in self.prints:
            self.prints[key] = self.print_of(model, ref, r["voice"] == "neutral")
        audio = model.generate_audio(self.prints[key], words(r["text"], r["language"]))
        return audio.detach().cpu().numpy(), model.sample_rate


def main():
    job = json.loads(sys.stdin.readline())
    folder = Path(job["neutral_dir"])
    folder.mkdir(parents=True, exist_ok=True)
    import soundfile as sf

    loaded, detail = [], []
    for e in job.get("engines") or []:
        label = LABELS.get(e.get("type"), str(e.get("type")))
        try:
            loaded.append((Omni if e.get("type") == "omnivoice" else Pocket)(e))
        except Exception as x:                           # noqa: BLE001 (any failure: the next engine)
            detail.append(f"{label}: {type(x).__name__}: {str(x)[:200]}")
    tell(ready=True, engine=loaded[0].name if loaded else "", detail=" | ".join(detail))

    for line in sys.stdin:
        if not line.strip():
            continue
        r = json.loads(line)
        t0 = time.time()
        audio = engine = None
        errors = []
        for m in list(loaded):
            if not m.knows(r["language"]):
                continue
            try:
                audio, rate = m.say(r, folder)
                engine = m.name
                break
            except Exception as x:                       # noqa: BLE001
                errors.append(f"{LABELS[m.name]}: {type(x).__name__}: {str(x)[:200]}")
                print(traceback.format_exc()[-800:], flush=True)
                if out_of_memory(x):                     # the card is taken: the next engine for the rest of the conversation
                    m.close()
                    loaded.remove(m)
        if audio is None:
            tell(id=r["id"], ok=False, error=" | ".join(errors) or "no voice for this language")
            continue
        sf.write(r["out"], audio, rate)
        tell(id=r["id"], ok=True, engine=engine, seconds=round(time.time() - t0, 2))


if __name__ == "__main__":
    main()
