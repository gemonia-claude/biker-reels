"""Story reel pipeline: script JSON -> voice (Kokoro, free, offline) -> 3D render -> mixed mp4.

    python make_reel.py scripts/story_001.json
"""
import hashlib
import json
import os
import subprocess
import sys
import time

import numpy as np
import soundfile as sf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SR, FPS = 24000, 30
DEFAULT_VOICES = {"S": {"name": "am_michael", "speed": 0.95}, "A": {"name": "am_liam", "speed": 0.95}}


def model_paths():
    d = os.environ.get("KOKORO_DIR") or os.path.join(ROOT, "models")
    return os.path.join(d, "kokoro-v1.0.int8.onnx"), os.path.join(d, "voices-v1.0.bin")


def _trim(x, pad=0.06):
    idx = np.where(np.abs(x) > 0.01)[0]
    if len(idx) == 0:
        return x
    a, b = max(0, idx[0] - int(pad * SR)), min(len(x), idx[-1] + int(pad * SR))
    return x[a:b]


def synth(script, cache_dir):
    os.makedirs(cache_dir, exist_ok=True)
    voices = script.get("voices", DEFAULT_VOICES)
    kokoro, wavs = None, []
    for l in script["lines"]:
        cfg = voices[l.get("speaker", "S")]
        key = hashlib.sha1(f'{l["text"]}|{cfg["name"]}|{cfg.get("speed", 0.95)}'.encode()).hexdigest()[:16]
        path = os.path.join(cache_dir, key + ".wav")
        if not os.path.exists(path):
            if kokoro is None:
                from kokoro_onnx import Kokoro
                m, v = model_paths()
                if not os.path.exists(m):
                    sys.exit("Voice model missing. Run: python scripts/download_models.py")
                kokoro = Kokoro(m, v)
            x, sr = kokoro.create(l["text"], voice=cfg["name"], speed=cfg.get("speed", 0.95), lang="en-us")
            sf.write(path, _trim(x.astype(np.float32)), sr)
            print("voice:", l["text"][:50])
        x, sr = sf.read(path, dtype="float32")
        assert sr == SR
        wavs.append(x)
    return wavs


def timeline(script, wavs):
    t, lines = 0.25, []
    for l, w in zip(script["lines"], wavs):
        d = len(w) / SR
        lines.append({**l, "start": round(t, 3), "end": round(t + d, 3)})
        t += d + l.get("gap", 0.15)
    total = t - script["lines"][-1].get("gap", 0.15) + 1.0
    return lines, round(total, 2)


def mouth_env(lines, wavs, total):
    n, hop = int(total * FPS) + 2, SR // FPS
    env, per = np.zeros(n), []
    for l, w in zip(lines, wavs):
        if l.get("speaker", "S") != "S":
            continue
        r = np.array([np.sqrt(np.mean(w[j * hop:(j + 1) * hop] ** 2)) for j in range(len(w) // hop)])
        per.append((int(l["start"] * FPS), r))
    ref = np.percentile(np.concatenate([r for _, r in per]), 92) or 1.0
    for s, r in per:
        v = np.convolve(np.clip(r / ref, 0, 1), [0.25, 0.5, 0.25], "same")
        e = min(n, s + len(v))
        env[s:e] = v[: e - s]
    return [round(float(x), 3) for x in env]


def make_music(dur, seed=4):
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    chords = [[220.0, 261.63, 329.63, 392.0], [174.61, 220.0, 261.63, 329.63], [261.63, 329.63, 392.0, 493.88], [196.0, 246.94, 293.66, 329.63]]
    seg = 8.0
    for k in range(int(dur / seg) + 2):
        t0 = k * seg - 1.5
        for f in chords[k % 4]:
            for det in (-0.4, 0.4):
                tt = t - t0
                env = np.where((tt > 0) & (tt < seg + 3), np.sin(np.pi * np.clip(tt / (seg + 3), 0, 1)) ** 2, 0)
                out += 0.05 * np.sin(2 * np.pi * (f + det) * t) * env
    out += 0.07 * np.sin(2 * np.pi * 55.0 * t)
    rng = np.random.default_rng(seed)
    notes = [440.0, 523.25, 587.33, 659.25, 783.99]
    tp = 2.0
    while tp < dur - 2:
        f = notes[int(rng.integers(0, 5))]
        i = int(tp * SR)
        L = min(int(2.0 * SR), n - i)
        tt = np.arange(L) / SR
        out[i:i + L] += 0.05 * np.sin(2 * np.pi * f * tt) * np.exp(-tt * 2.2)
        tp += 2.4 + float(rng.random()) * 1.6
    out /= max(1e-6, np.abs(out).max())
    fade = int(1.2 * SR)
    out[:fade] *= np.linspace(0, 1, fade)
    out[-fade:] *= np.linspace(1, 0, fade)
    return out


def make_sfx(total, slip_t, seed=2):
    n = int(total * SR)
    out = np.zeros(n)
    rng = np.random.default_rng(seed)
    L = int(3.2 * SR)
    i = int(slip_t * SR)
    nz = rng.standard_normal(L)
    band = np.convolve(nz, np.ones(8) / 8, "same") - np.convolve(nz, np.ones(64) / 64, "same")
    tt = np.arange(L) / SR
    env = np.minimum(1, tt / 0.05) * np.exp(-tt * 1.1)
    out[i:i + L] += 0.9 * band * env
    j = int((slip_t + 0.7) * SR)
    tt = np.arange(int(0.4 * SR)) / SR
    out[j:j + len(tt)] += 0.5 * np.sin(2 * np.pi * 70 * tt) * np.exp(-tt * 10)
    return out


def run(script_path):
    script = json.load(open(script_path, encoding="utf-8"))
    rid = script["id"]
    outdir = os.path.join(ROOT, "out")
    os.makedirs(outdir, exist_ok=True)
    wavs = synth(script, os.path.join(outdir, "cache"))
    lines, total = timeline(script, wavs)

    voice = np.zeros(int(total * SR) + SR)
    for l, w in zip(lines, wavs):
        i = int(l["start"] * SR)
        voice[i:i + len(w)] += w
    voice /= max(1e-6, np.abs(voice).max()) / 0.85
    mix = voice + 0.16 * make_music(total + 1)[: len(voice)] + 0.35 * make_sfx(total + 1, next(l["start"] for l in lines if l["scene"] == "slip"))[: len(voice)]
    mix /= max(1.0, np.abs(mix).max() / 0.95)
    wav_path = os.path.join(outdir, rid + ".mix.wav")
    sf.write(wav_path, mix[: int(total * SR)].astype(np.float32), SR)

    story = {"total": total, "lines": lines, "mouth": mouth_env(lines, wavs, total), "screen": script.get("screen"), "patch_color": script.get("patch_color"), "style": script.get("style", "lowpoly3d"), "format": script.get("format", "bike"), "incident": script.get("incident", "slip"), "palette": script.get("palette"), "badge": script.get("badge")}
    story_path = os.path.join(outdir, rid + ".story.json")
    json.dump(story, open(story_path, "w"))

    silent = os.path.join(outdir, rid + ".silent.mp4")
    t0 = time.time()
    subprocess.check_call(["node", "render.js", story_path, silent], cwd=os.path.join(ROOT, "web"))
    print(f"render took {time.time() - t0:.0f}s")

    final = os.path.join(outdir, f'{rid}.{script.get("style", "lowpoly3d")}.mp4')
    subprocess.check_call(["ffmpeg", "-y", "-v", "error", "-i", silent, "-i", wav_path, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                           "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest",
                           "-movflags", "+faststart", final])
    words = sum(len(l["text"].split()) for l in lines)
    speech = sum(len(w) for w in wavs) / SR
    vo = script.get("voices", DEFAULT_VOICES)
    tags = {"style": script.get("style", "lowpoly3d"), "animation": script.get("animation", "bolt_toothy_v1"),
            "pace_wpm": round(words / speech * 60), "voice": vo["S"]["name"], "voice_speed": vo["S"].get("speed"),
            "music": "ambient_aminor_v1", "hook_type": script.get("hook_type", ""), "hook": lines[0]["text"],
            "topic": script.get("topic", ""), "format": script.get("format", "bike"), "incident": script.get("incident", "slip"), "duration_s": total}
    meta = {"id": rid, "style": script.get("style", "lowpoly3d"), "topic": script.get("topic", ""), "title": script.get("title", ""),
            "caption": script.get("caption", ""), "hashtags": script.get("hashtags", []), "duration": total, "tags": tags,
            "file": os.path.basename(final), "created": time.strftime("%Y-%m-%d %H:%M:%S")}
    json.dump(meta, open(os.path.join(outdir, rid + ".meta.json"), "w"), indent=2)
    os.remove(silent)
    print("DONE:", final)
    return final


if __name__ == "__main__":
    run(sys.argv[1])
