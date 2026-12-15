"""Free text-to-speech with edge-tts (needs internet; runs on your laptop).

Each script line is synthesised separately so caption timing = real audio length.
"""
import asyncio
import os
import subprocess


def _probe(path):
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path])
    return float(out.decode().strip())


async def _synth(text, path, voice, rate):
    import edge_tts
    await edge_tts.Communicate(text, voice, rate=rate).save(path)


def synth_lines(lines, workdir, voice="en-IN-PrabhatNeural", rate="+6%"):
    os.makedirs(workdir, exist_ok=True)
    paths, durs = [], []
    for i, l in enumerate(lines):
        p = os.path.join(workdir, f"line{i}.mp3")
        asyncio.run(_synth(l["text"], p, voice, rate))
        paths.append(p)
        durs.append(_probe(p))
    return paths, durs


def place_voice(paths, starts, out_wav):
    """Mix per-line audio at their start times into one wav."""
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for p in paths:
        cmd += ["-i", p]
    parts = [f"[{i}:a]adelay={int(s * 1000)}|{int(s * 1000)}[a{i}]" for i, s in enumerate(starts)]
    mix = "".join(f"[a{i}]" for i in range(len(paths)))
    filt = ";".join(parts) + f";{mix}amix=inputs={len(paths)}:normalize=0[v]"
    cmd += ["-filter_complex", filt, "-map", "[v]", out_wav]
    subprocess.check_call(cmd)
