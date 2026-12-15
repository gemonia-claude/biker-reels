"""Script JSON -> finished 9:16 mp4.   python -m reelgen.pipeline scripts/tip_001.json out/tip_001.mp4 [--voice]"""
import argparse
import json
import os
import tempfile

from .music import make_music
from .render import build_timeline, render_video


def make_reel(script_path, out_path, voice=False):
    script = json.load(open(script_path, encoding="utf-8"))
    work = tempfile.mkdtemp(prefix="reel_")
    durations, paths = None, None
    if voice:
        from .voice import synth_lines
        cfg = script.get("voice", {})
        paths, durations = synth_lines(script["lines"], work, cfg.get("name", "en-IN-PrabhatNeural"),
                                       cfg.get("rate", "+6%"))
    lines, total = build_timeline(script, durations)
    music = os.path.join(work, "music.wav")
    make_music(music, total + 0.5)
    if voice:
        from .voice import place_voice
        vwav = os.path.join(work, "voice.wav")
        place_voice(paths, [l["start"] for l in lines], vwav)
        audio = (["-i", music, "-i", vwav],
                 "[1:a]volume=0.22[m];[2:a]volume=1.0[v];[m][v]amix=inputs=2:duration=longest:normalize=0[a]",
                 ["-map", "0:v", "-map", "[a]"])
    else:
        audio = (["-i", music], "[1:a]volume=0.8[a]", ["-map", "0:v", "-map", "[a]"])
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    render_video(script, lines, total, out_path, audio)
    print("done ->", out_path, f"({total:.1f}s)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("script")
    ap.add_argument("out")
    ap.add_argument("--voice", action="store_true", help="add edge-tts voiceover (needs internet)")
    a = ap.parse_args()
    make_reel(a.script, a.out, a.voice)
