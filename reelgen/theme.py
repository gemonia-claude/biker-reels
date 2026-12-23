"""Two-day cycle.
Test day: 4 reels with 4 different topics and animations.
Winner day: the best reel of the test day gives its topic and animation to 4 new reels."""
import time
from datetime import datetime, timedelta, timezone

from . import ideas

IST = timezone(timedelta(hours=5, minutes=30))
LOOKS = ["lowpoly3d", "bright_day"]  # one per day, in turn (neon did much worse, so it is left out)
TAKES = [
    ("outcome_first", "it was the first day with his brand new bike"),
    ("question", "his friend dared him to go faster"),
    ("myth", "he copied a trick from a video the night before"),
    ("warning", "he was late for his sister's wedding"),
]


def _ist_day(utc_text):
    t = datetime.strptime(utc_text, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    return t.astimezone(IST).date()


def _incident(topic):
    return topic if topic in ideas.INCIDENTS else "slip"


def _points(r):
    total = 0
    for m in (r.get("stats") or {}).values():
        if isinstance(m, dict):
            total += m.get("views", 0) + 30 * (m.get("likes", 0) + m.get("comments", 0))
    return total


def winner(st, day):
    """Topic and look of the best posted reel of that day, or None if there is nothing to judge."""
    found = []
    for r in st["reels"].values():
        tags = r.get("meta", {}).get("tags", {})
        if r.get("status") != "posted" or not r.get("posted_at") or _ist_day(r["posted_at"]) != day:
            continue
        if tags.get("topic") in set(ideas.HAZARDS) | set(ideas.INCIDENTS) - {"slip"} and _points(r) > 0:
            found.append((_points(r), tags["topic"], tags.get("style", LOOKS[0])))
    return list(max(found)[1:]) if found else None


def plan_for(st, today):
    """Return (mode, 4 pairs of [topic, look])."""
    themes = st.setdefault("themes", {})
    yesterday = today - timedelta(days=1)
    if themes.get(yesterday.isoformat(), {}).get("mode") == "test":
        best = winner(st, yesterday)
        if best:
            return "winner", [best] * 4
    n = today.toordinal()
    hazards = list(ideas.HAZARDS)
    incidents = [ideas.INCIDENTS[(n + i) % len(ideas.INCIDENTS)] for i in range(4)]  # 4 of the 5, rotating
    topics = [hazards[n % len(hazards)] if x == "slip" else x for x in incidents]
    return "test", [[t, LOOKS[(n + i) % len(LOOKS)]] for i, t in enumerate(topics)]


def _patient(call):
    """Gemini is sometimes busy (503). Wait and try again, for up to about 10 minutes."""
    def run(prompt):
        start = time.time()
        for wait in (60, 120, 240):
            try:
                return call(prompt)
            except RuntimeError as e:
                if time.time() - start > 420:
                    raise
                print("Gemini busy, trying again in", wait, "seconds:", e)
                time.sleep(wait)
        return call(prompt)
    return run


def scripts(n, st, guidance=""):
    today = datetime.now(IST).date()
    themes = st.setdefault("themes", {})
    if today.isoformat() not in themes:
        mode, plan = plan_for(st, today)
        themes[today.isoformat()] = {"mode": mode, "plan": plan, "made": 0}
    day = themes[today.isoformat()]
    if "plan" not in day:  # a day that was started by the older version of this file
        day["mode"], day["plan"] = "winner", [[day["topic"], day["style"]]] * 4
    saved = ideas.INCIDENTS, ideas.HAZARDS, ideas.ANGLES, ideas._call
    out = []
    try:
        ideas._call = _patient(saved[3])
        for _ in range(n):
            k = day["made"] % 4
            topic, style = day["plan"][k]
            print(day["mode"], "day | topic:", topic, "| look:", style)
            # same length as before, because generate() uses one weight per entry
            ideas.INCIDENTS = [_incident(topic)] * len(saved[0])
            ideas.HAZARDS = {topic: saved[1][topic]} if topic in saved[1] else saved[1]
            hook, angle = TAKES[k]
            ideas.ANGLES = [angle]
            used = [r["meta"].get("caption", "") for r in list(st["reels"].values())[-4:]]
            extra = (f'Use hook_type "{hook}". Write a new story and new tips wording, '
                     f"unlike these recent captions: {' / '.join(used)}")
            out += ideas.generate(1, (guidance + " " if guidance else "") + extra,
                                  styles=[style], formats=["bike"])
            out[-1]["id"] += f'_{len(out)}'  # keeps ids different when several are made in one run
            day["made"] += 1
    finally:
        ideas.INCIDENTS, ideas.HAZARDS, ideas.ANGLES, ideas._call = saved
    return out
