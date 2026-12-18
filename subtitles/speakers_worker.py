"""Program run by web/table.py in an environment with torch and transformers (Settings, [table.speakers]): who speaks when,
as the sound comes, up to 8 voices (NVIDIA Nemotron-3-Diarization, streaming).

Input: the job on the first line ({"model": folder, "latency", "device"}), then the sound itself, raw (16 kHz, mono,
16-bit); stops when its input closes.
Output: lines beginning with "» " and holding JSON: {"ready": true, "latency_ms"} once (or {"ready": false, "detail"}),
then, for each stretch of sound read, {"n": frames, "p": base64 of float16, frames × voices}: for each 10 ms, how likely
each voice is to be speaking. The frames follow each other without a hole: frame i is the sound from i × 10 ms.
"""
import base64
import json
import sys
import traceback

RATE = 16000
READ = 640 * 2                    # 40 ms of 16-bit samples


def tell(**d):
    print("» " + json.dumps(d, ensure_ascii=False), flush=True)


class Streaming:
    """The model fed as the sound comes: its processor says which stretch of the sound each step needs."""

    def __init__(self, job: dict):
        import numpy as np
        import torch
        from transformers import AutoModelForAudioFrameClassification, AutoProcessor
        self.np, self.torch = np, torch
        torch.set_num_threads(2)                          # the transcription and the voice need the processor too
        device = job.get("device") or "auto"
        if device == "auto":
            device = "cuda" if torch.cuda.is_available() else "cpu"
        self.processor = AutoProcessor.from_pretrained(job["model"])
        self.model = AutoModelForAudioFrameClassification.from_pretrained(job["model"], dtype=torch.float32).to(device).eval()
        self.processor.set_streaming_mode(job.get("latency") or "very_low_latency")
        self.latency_ms = self.processor.streaming_latency_ms
        self._restart()
        self._step(np.zeros(self.processor.num_samples_first_audio_chunk, np.float32))      # the first one is slow
        self._restart()

    def _restart(self):
        self.cache, self.first, self.mel = None, True, 0
        self.sound, self.base = self.np.zeros(0, self.np.float32), 0       # the sound kept, and its first sample

    def _step(self, samples):
        inputs = self.processor(samples, sampling_rate=RATE, is_streaming=True, is_first_audio_chunk=self.first)
        inputs = inputs.to(self.model.device, dtype=self.model.dtype)
        with self.torch.inference_mode():
            out = self.model(**inputs, speaker_cache=self.cache)
        self.cache, self.first = out.speaker_cache, False
        return self.torch.sigmoid(out.logits)[0].float().cpu().numpy()

    def feed(self, pcm: bytes):
        np, p = self.np, self.processor
        self.sound = np.concatenate([self.sound, np.frombuffer(pcm, np.int16).astype(np.float32) / 32768])
        while True:
            start = 0 if self.first else p.audio_chunk_start(self.mel)
            n = p.num_samples_first_audio_chunk if self.first else p.num_samples_per_audio_chunk
            if self.base + len(self.sound) < start + n:
                return
            yield self._step(self.sound[start - self.base:start - self.base + n])
            self.mel += p.num_mel_frames_per_step
            keep = max(self.base, p.audio_chunk_start(self.mel))
            self.sound, self.base = self.sound[keep - self.base:], keep


def main():
    stdin = sys.stdin.buffer
    try:
        job = json.loads(stdin.readline())
        model = Streaming(job)
    except Exception as e:                    # noqa: BLE001 (torch, the model, the card: said to the service)
        traceback.print_exc()
        tell(ready=False, detail=f"{type(e).__name__}: {e}"[:300])
        return
    tell(ready=True, latency_ms=model.latency_ms)
    while pcm := stdin.read(READ):
        for p in model.feed(pcm[:len(pcm) // 2 * 2]):
            tell(n=len(p), p=base64.b64encode(p.astype("float16").tobytes()).decode())


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    main()
