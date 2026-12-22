"""Daily theme: yesterday's best topic becomes today's 4 reels, each told in a different way.
The topic and the look change every day."""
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


def pick(st, today):
    """Return (topic, why). Never repeats the animation of the last themed day."""
    themes = st.setdefault("themes", {})
    past = sorted(d for d in themes if d < today.isoformat())
    last = _incident(themes[past[-1]]["topic"]) if past else None
    recent = {themes[d]["topic"] for d in past[-2:]}
    known = set(ideas.HAZARDS) | set(ideas.INCIDENTS) - {"slip"}
    for days, why in ((1, "best yesterday"), (7, "best of the last 7 days")):
        found = []
        for r in st["reels"].values():
            topic = r.get("meta", {}).get("tags", {}).get("topic")
            if r.get("status") != "posted" or topic not in known or not r.get("posted_at"):
                continue
            age = (today - _ist_day(r["posted_at"])).days
            if 1 <= age <= days and topic not in recent and _incident(topic) != last:
                found.append((_points(r), topic))
        if found:
            return max(found)[1], why
    spare = [t for t in ideas.INCIDENTS[1:] + list(ideas.HAZARDS) if t not in recent and _incident(t) != last]
    return spare[today.toordinal() % len(spare)], "no results to judge, so a fresh topic"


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
        topic, why = pick(st, today)
        themes[today.isoformat()] = {"topic": topic, "style": LOOKS[today.toordinal() % len(LOOKS)], "why": why, "made": 0}
    day = themes[today.isoformat()]
    topic, inc = day["topic"], _incident(day["topic"])
    print("today's theme:", topic, "| look:", day["style"], "| reason:", day["why"])
    saved = ideas.INCIDENTS, ideas.HAZARDS, ideas.ANGLES, ideas._call
    out = []
    try:
        ideas.INCIDENTS = [inc] * len(saved[0])  # same length, because generate() uses one weight per entry
        if topic in saved[1]:
            ideas.HAZARDS = {topic: saved[1][topic]}
        ideas._call = _patient(saved[3])
        for _ in range(n):
            hook, angle = TAKES[day["made"] % len(TAKES)]
            ideas.ANGLES = [angle]
            used = [r["meta"].get("caption", "") for r in list(st["reels"].values())[-4:]]
            extra = (f'Today has 4 reels on one topic. This is version {day["made"] % 4 + 1}. Use hook_type "{hook}". '
                     f"Write a new story and new tips wording, unlike these recent captions: {' / '.join(used)}")
            out += ideas.generate(1, (guidance + " " if guidance else "") + extra,
                                  styles=[day["style"]], formats=["bike"])
            out[-1]["id"] += f'_{len(out)}'  # keeps ids different when several are made in one run
            day["made"] += 1
    finally:
        ideas.INCIDENTS, ideas.HAZARDS, ideas.ANGLES, ideas._call = saved
    return out
