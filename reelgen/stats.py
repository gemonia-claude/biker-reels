"""Learning step: read results from Instagram and YouTube, find what works, write guidance for the next scripts."""
import os
import time
from collections import defaultdict

import requests

from . import env, publish
from .env import ROOT


def ig_stats(media_id):
    host = env.get("IG_GRAPH_HOST") or "https://graph.facebook.com"
    tok = env.get("IG_ACCESS_TOKEN")
    out = {}
    r = requests.get(f"{host}/{media_id}", params={"fields": "like_count,comments_count", "access_token": tok}, timeout=60)
    if r.ok:
        j = r.json()
        out["likes"], out["comments"] = j.get("like_count", 0), j.get("comments_count", 0)
    for metric in ("views", "reach", "saved", "shares"):  # one by one, so one unsupported metric never blocks the rest
        r = requests.get(f"{host}/{media_id}/insights", params={"metric": metric, "access_token": tok}, timeout=60)
        if r.ok and r.json().get("data"):
            out[{"saved": "saves"}.get(metric, metric)] = r.json()["data"][0]["values"][0]["value"]
    return out


def yt_stats(video_ids):
    if not video_ids:
        return {}
    yt = publish._yt_service()
    res = yt.videos().list(part="statistics", id=",".join(video_ids)).execute()
    return {i["id"]: {"views": int(i["statistics"].get("viewCount", 0)), "likes": int(i["statistics"].get("likeCount", 0)),
                      "comments": int(i["statistics"].get("commentCount", 0))} for i in res.get("items", [])}


def update(st):
    """Refresh numbers for every posted reel that is at least 1 hour old."""
    yt_ids = [r["posted"]["youtube"] for r in st["reels"].values() if r.get("posted", {}).get("youtube")]
    try:
        yt = yt_stats(yt_ids) if os.path.exists(os.path.join(ROOT, "token.json")) else {}
    except Exception as e:
        print("youtube stats skipped:", e)
        yt = {}
    for r in st["reels"].values():
        p = r.get("posted") or {}
        s = r.setdefault("stats", {})
        try:
            if p.get("instagram") and env.get("IG_ACCESS_TOKEN"):
                s["instagram"] = ig_stats(p["instagram"])
        except Exception as e:
            print("instagram stats skipped:", e)
        if p.get("youtube") in yt:
            s["youtube"] = yt[p["youtube"]]
        s["at"] = time.strftime("%Y-%m-%d %H:%M")


def score(r):
    """One number per reel: saves and shares count most, then likes, then plain views."""
    n = 0
    for plat in (r.get("stats") or {}).values():
        if isinstance(plat, dict):
            n += plat.get("views", 0) + 2 * plat.get("likes", 0) + 3 * plat.get("comments", 0) + 5 * plat.get("saves", 0) + 5 * plat.get("shares", 0)
    return n


def pace_bucket(w):
    return "fast (over 170 wpm)" if w >= 170 else ("medium (140 to 170 wpm)" if w >= 140 else "slow (under 140 wpm)")


def groups(st):
    g = {"hook": defaultdict(list), "topic": defaultdict(list), "pace": defaultdict(list), "voice": defaultdict(list), "music": defaultdict(list), "style": defaultdict(list), "format": defaultdict(list)}
    for r in st["reels"].values():
        if r.get("status") != "posted" or not r.get("stats"):
            continue
        t, sc = r["meta"]["tags"], score(r)
        g["hook"][t.get("hook_type", "?")].append(sc)
        g["topic"][t.get("topic", "?")].append(sc)
        g["pace"][pace_bucket(t.get("pace_wpm", 0))].append(sc)
        g["voice"][t.get("voice", "?")].append(sc)
        g["music"][t.get("music", "?")].append(sc)
        g["style"][t.get("style", "?")].append(sc)
        g["format"][t.get("format", "bike")].append(sc)
    return g


def report(st):
    reels = [r for r in st["reels"].values() if r.get("status") == "posted"]
    lines = [f"{len(reels)} reels posted."]
    for rid, r in st["reels"].items():
        if r.get("status") != "posted":
            continue
        s = r.get("stats", {})
        ig, yt = s.get("instagram", {}), s.get("youtube", {})
        lines.append(f'{r["meta"]["title"]} ({r["meta"]["tags"].get("hook_type")}, {r["meta"]["tags"].get("pace_wpm")} wpm) | '
                     f'IG views {ig.get("views", "-")} likes {ig.get("likes", "-")} saves {ig.get("saves", "-")} shares {ig.get("shares", "-")} | '
                     f'YT views {yt.get("views", "-")} likes {yt.get("likes", "-")} | score {score(r)}')
    for name, d in groups(st).items():
        rows = sorted(((sum(v) / len(v), k, len(v)) for k, v in d.items()), reverse=True)
        lines.append(f"By {name}: " + "; ".join(f"{k} avg {a:.0f} ({n} reels)" for a, k, n in rows))
    return "\n".join(lines)


def guidance(st, min_reels=3):
    """Plain sentence handed to the script writer. Empty until there is enough data to say anything."""
    posted = [r for r in st["reels"].values() if r.get("status") == "posted" and r.get("stats")]
    if len(posted) < min_reels:
        return ""
    bits = []
    for name, d in groups(st).items():
        if name in ("pace", "voice", "music", "style", "format"):
            continue
        rows = sorted(((sum(v) / len(v), k, len(v)) for k, v in d.items() if len(v) >= 1), reverse=True)
        if len(rows) > 1 and rows[0][0] > 1.3 * max(rows[-1][0], 1):
            bits.append(f"the {name} '{rows[0][1]}' did best, so use it more")
    return "; ".join(bits)


def write_guidance(st):
    p = os.path.join(ROOT, "data", "guidance.txt")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write(guidance(st))


def pick_style(st, styles, explore=0.3):
    """Try every look at least twice, then mostly repeat the best one but keep exploring."""
    import random
    d = groups(st)["style"]
    counts = {s: sum(1 for r in st["reels"].values() if r.get("meta", {}).get("tags", {}).get("style") == s) for s in styles}
    low = [s for s in styles if counts[s] < 2]
    if low:
        return min(low, key=lambda s: counts[s])
    avg = {s: (sum(d[s]) / len(d[s]) if d.get(s) else 0) for s in styles}
    return random.choice(styles) if random.random() < explore else max(styles, key=lambda s: avg[s])


def pick_format(st, tips_share=0.3):
    """About 30% non-bike tip reels at first; shifts toward whichever format performs better."""
    import random
    d = groups(st)["format"]
    n_tips = sum(1 for r in st["reels"].values() if r.get("meta", {}).get("tags", {}).get("format") == "tips")
    if n_tips < 2:
        return "tips" if random.random() < 0.5 else "bike"
    a_t = sum(d["tips"]) / len(d["tips"]) if d.get("tips") else 0
    a_b = sum(d["bike"]) / len(d["bike"]) if d.get("bike") else 0
    if a_t > 1.3 * max(a_b, 1):
        tips_share = 0.6
    elif a_t < 0.7 * a_b:
        tips_share = 0.1
    return "tips" if random.random() < tips_share else "bike"
