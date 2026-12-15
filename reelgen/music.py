"""Tiny generated beat (kick + hat + bass) so every reel has royalty-free music."""
import wave

import numpy as np


def make_music(path, dur, bpm=104, sr=44100):
    n = int(dur * sr)
    out = np.zeros(n)
    beat = 60.0 / bpm
    rng = np.random.default_rng(1)
    for k in range(int(dur / beat) + 1):
        i = int(k * beat * sr)
        L = min(int(0.28 * sr), n - i)
        if L <= 0:
            break
        tt = np.arange(L) / sr
        ph = 2 * np.pi * np.cumsum(45 + 90 * np.exp(-tt * 30)) / sr
        out[i:i + L] += 0.9 * np.sin(ph) * np.exp(-tt * 9)
    for k in range(int(dur / (beat / 2)) + 1):
        if k % 2 == 1:
            i = int(k * beat / 2 * sr)
            L = min(int(0.05 * sr), n - i)
            if L > 0:
                out[i:i + L] += 0.10 * rng.standard_normal(L) * np.exp(-np.arange(L) / sr * 70)
    notes = [55.0, 55.0, 65.41, 49.0]
    for k in range(int(dur / beat) + 1):
        i = int(k * beat * sr)
        L = min(int(beat * sr), n - i)
        if L <= 0:
            break
        tt = np.arange(L) / sr
        f = notes[k % 4]
        w = np.sin(2 * np.pi * f * tt) + 0.5 * np.sin(4 * np.pi * f * tt) + 0.25 * np.sin(6 * np.pi * f * tt)
        out[i:i + L] += 0.22 * w * np.exp(-tt * 3.0)
    out = out / max(1e-6, np.abs(out).max()) * 0.7
    fade = int(0.6 * sr)
    out[-fade:] *= np.linspace(1, 0, fade)
    pcm = (np.stack([out, out], axis=1) * 32767).astype("<i2")
    with wave.open(path, "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(2)
        f.setframerate(sr)
        f.writeframes(pcm.tobytes())
