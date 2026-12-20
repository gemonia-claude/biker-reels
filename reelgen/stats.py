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
            d0 = r.json()["data"][0]
            out[{"saved": "saves"}.get(metric, metric)] = d0["values"][0]["value"] if d0.get("values") else d0.get("total_value", {}).get("value", 0)
        else:
            print("instagram insight", metric, "unavailable:", r.status_code, r.text[:160])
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


import math
import random
from datetime import datetime, timezone

GLOBAL_K = 2  # how strongly small samples are pulled toward the overall average


def _age_hours(r):
    try:
        t = datetime.strptime(r["posted_at"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
        return (datetime.now(timezone.utc) - t).total_seconds() / 3600
    except Exception:
        return 0


def _quality(m):
    """Saves and shares matter most, then comments, then likes, measured per view so a big reel is not automatically better."""
    v = max(m.get("views", 0), 50)
    return (2 * m.get("likes", 0) + 3 * m.get("comments", 0) + 5 * m.get("saves", 0) + 5 * m.get("shares", 0)) / v * 100


def _median(xs):
    xs = sorted(xs)
    return xs[len(xs) // 2] if xs else 0


def scores(st, min_hours=24):
    """One fair score per reel. Only reels older than min_hours count, so new reels are not judged before people saw them.
    Each platform is scored against that platform's own typical reel (median), so Instagram and YouTube mix fairly.
    score = 60% reach (views vs typical) + 40% quality (saves, shares, comments, likes per view vs typical)."""
    rs = {k: r for k, r in st["reels"].items() if r.get("status") == "posted" and r.get("stats") and _age_hours(r) >= min_hours}
    W = {"instagram": 0.6, "youtube": 0.4}
    med = {}
    for plat in W:
        ms = [r["stats"][plat] for r in rs.values() if isinstance(r["stats"].get(plat), dict)]
        med[plat] = (max(_median([m.get("views", 0) for m in ms]), 1), max(_median([_quality(m) for m in ms]), 0.01)) if ms else (1, 0.01)
    out = {}
    for k, r in rs.items():
        parts = []
        for plat, w in W.items():
            m = r["stats"].get(plat)
            if isinstance(m, dict):
                vr = min(m.get("views", 0) / med[plat][0], 5)
                qr = min(_quality(m) / med[plat][1], 5)
                parts.append((w, 0.6 * vr + 0.4 * qr))
        if parts:
            out[k] = sum(w * x for w, x in parts) / sum(w for w, _ in parts)
    return out


def score(r):  # kept for compatibility
    return 0


def pace_bucket(w):
    return "fast (over 170 wpm)" if w >= 170 else ("medium (140 to 170 wpm)" if w >= 140 else "slow (under 140 wpm)")


def groups(st):
    sc = scores(st)
    g = {n: defaultdict(list) for n in ("hook", "topic", "pace", "voice", "music", "style", "format")}
    for rid, r in st["reels"].items():
        if rid not in sc:
            continue
        t, x = r["meta"]["tags"], sc[rid]
        g["hook"][t.get("hook_type", "?")].append(x)
        g["topic"][t.get("topic", "?")].append(x)
        g["pace"][pace_bucket(t.get("pace_wpm", 0))].append(x)
        g["voice"][t.get("voice", "?")].append(x)
        g["music"][t.get("music", "?")].append(x)
        g["style"][t.get("style", "?")].append(x)
        g["format"][t.get("format", "bike")].append(x)
    return g


def _gmean(st):
    v = list(scores(st).values())
    return sum(v) / len(v) if v else 1.0


def shrunk(vals, gm, k=GLOBAL_K):
    """Average that does not trust 1 or 2 lucky reels: pulled toward the overall average until there is more data."""
    return (sum(vals) + k * gm) / (len(vals) + k)


def report(st):
    sc = scores(st)
    posted = [(rid, r) for rid, r in st["reels"].items() if r.get("status") == "posted"]
    lines = [f"{len(posted)} reels posted, {len(sc)} old enough (24h+) to be judged."]
    for rid, r in posted:
        s = r.get("stats", {})
        ig, yt = s.get("instagram", {}), s.get("youtube", {})
        t = r["meta"]["tags"]
        lines.append(f'{r["meta"]["title"]} [{t.get("format", "bike")}, {t.get("style")}, {t.get("hook_type")}, {t.get("pace_wpm")} wpm] | '
                     f'IG views {ig.get("views", "-")} likes {ig.get("likes", "-")} saves {ig.get("saves", "-")} shares {ig.get("shares", "-")} | '
                     f'YT views {yt.get("views", "-")} likes {yt.get("likes", "-")} | score {sc[rid]:.2f}' if rid in sc else
                     f'{r["meta"]["title"]} | too new to judge')
    gm = _gmean(st)
    for name, d in groups(st).items():
        rows = sorted(((shrunk(v, gm), k, len(v)) for k, v in d.items()), reverse=True)
        if rows:
            lines.append(f"By {name}: " + "; ".join(f"{k} {a:.2f} ({n} reels)" for a, k, n in rows))
    return "\n".join(lines)


def guidance(st, min_reels=3):
    """Plain sentence handed to the script writer. Empty until there is enough data to say anything."""
    if len(scores(st)) < min_reels:
        return ""
    gm, bits = _gmean(st), []
    for name, d in groups(st).items():
        if name in ("pace", "voice", "music", "style", "format"):
            continue
        rows = sorted(((shrunk(v, gm), k) for k, v in d.items() if len(v) >= 2), reverse=True)
        if len(rows) > 1 and rows[0][0] > 1.2 * max(rows[-1][0], 0.05):
            bits.append(f"the {name} '{rows[0][1]}' did best, so use it more")
    return "; ".join(bits)


def write_guidance(st):
    p = os.path.join(ROOT, "data", "guidance.txt")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write(guidance(st))


def _count(st, tag, val, default=None):
    return sum(1 for r in st["reels"].values() if r.get("meta", {}).get("tags", {}).get(tag, default) == val)


def pick_style(st, styles, explore=0.15):
    """Try every look twice. After that: best average (with small samples pulled to the mean) plus a bonus for the less tried looks."""
    d, gm = groups(st)["style"], _gmean(st)
    low = [s for s in styles if _count(st, "style", s) < 2]
    if low:
        return min(low, key=lambda s: _count(st, "style", s))
    if random.random() < explore:
        return random.choice(styles)
    return max(styles, key=lambda s: shrunk(d.get(s, []), gm) + 0.5 / math.sqrt(len(d.get(s, [])) + 1))


def pick_format(st, tips_share=0.3):
    """About 30% non-bike tip reels at first; shifts toward whichever format performs better."""
    d, gm = groups(st)["format"], _gmean(st)
    if _count(st, "format", "tips", "bike") < 2:
        return "tips" if random.random() < 0.5 else "bike"
    a_t, a_b = shrunk(d.get("tips", []), gm), shrunk(d.get("bike", []), gm)
    if a_t > 1.25 * a_b:
        tips_share = 0.6
    elif a_t < 0.8 * a_b:
        tips_share = 0.1
    return "tips" if random.random() < tips_share else "bike"
