"""Every reel gets a different incident (and so a different animation). A hit comes back sooner."""
import time
from datetime import datetime, timedelta, timezone
from statistics import median

from . import ideas

IST = timezone(timedelta(hours=5, minutes=30))
LOOKS = ["lowpoly3d", "bright_day"]  # neon did much worse, so it is left out
TAKES = [
    ("outcome_first", "it was the first day with his brand new bike"),
    ("question", "his friend dared him to go faster"),
    ("myth", "he copied a trick from a video the night before"),
    ("warning", "he was late for his sister's wedding"),
]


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


# name: (story setup, extra riding technique, on-screen title)
NEW = {
    "truck": ("A truck pulls out of a side road and blocks the lane. The rider brakes hard and stops just in time.",
              "For trucks: look for turning wheels, do not assume the driver saw you, brake while upright.", "Truck pulling out"),
    "cardoor": ("A parked car door swings open right in front of the rider, who stops just in time.",
                "For parked cars: ride about a door's width away and watch for heads and brake lights inside.", "Car door opening"),
    "rockfall": ("Rocks tumble onto a hill road ahead and the rider stops just in time.",
                 "For hill roads: slow before blind corners, watch the slope, never stop under loose rock.", "Rocks on the road"),
    "ball": ("A ball bounces across the road and a child runs after it. The rider stops just in time.",
             "For balls: expect a child to follow, cover the brake and slow at once.", "Ball then a child"),
}


def _register():
    for key, (story, technique, _) in NEW.items():
        if key not in ideas.INCIDENTS:
            ideas.INCIDENTS.append(key)
        ideas.INCIDENT_TEXT[key], ideas.INCIDENT_TECH[key] = story, technique


def hit(st):
    """Incident of a recent reel with at least 3 times the median YouTube views, or None."""
    seen = [(r.get("stats", {}).get("youtube", {}).get("views"), r["meta"]["tags"].get("incident"))
            for r in list(st["reels"].values())[-20:] if r.get("status") == "posted"]
    seen = [x for x in seen if x[0] is not None]
    if len(seen) < 5:
        return None
    best = max(seen, key=lambda x: x[0])
    return best[1] if best[0] >= 3 * median(v for v, _ in seen) and best[0] > 0 else None


def pick(st, today_used):
    """A hit comes back once a day. Otherwise the incident that has waited longest."""
    last = {}
    for i, r in enumerate(st["reels"].values()):
        last[r.get("meta", {}).get("tags", {}).get("incident")] = i
    free = [k for k in ideas.INCIDENTS if k not in today_used] or list(ideas.INCIDENTS)
    winner = hit(st)
    return winner if winner in free else min(free, key=lambda k: last.get(k, -1))


def scripts(n, st, guidance=""):
    _register()
    now = datetime.now(IST)
    day = st.setdefault("themes", {}).setdefault(now.date().isoformat(), {})
    used_today = day.setdefault("used", [])
    saved = ideas.INCIDENTS, ideas.HAZARDS, ideas.ANGLES, ideas._call
    out = []
    try:
        ideas._call = _patient(saved[3])
        for _ in range(n):
            ideas.INCIDENTS = saved[0]
            inc, count = pick(st, used_today), len(st["reels"]) + len(out)
            # same length as the real list, because generate() uses one weight per entry (5 weights)
            ideas.INCIDENTS = [inc] * 5
            hazards = list(saved[1])
            hz = hazards[count % len(hazards)]
            ideas.HAZARDS = {hz: saved[1][hz]}
            hook, angle = TAKES[count % len(TAKES)]
            ideas.ANGLES = [angle]
            used = [r["meta"].get("caption", "") for r in list(st["reels"].values())[-4:]]
            extra = (f'Use hook_type "{hook}". Line 1 is heard over the dangerous moment itself. '
                     f"Write a new story and new tips wording, unlike these recent captions: {' / '.join(used)}")
            sc = ideas.generate(1, (guidance + " " if guidance else "") + extra,
                                styles=[LOOKS[count % len(LOOKS)]], formats=["bike"])[0]
            sc["id"] += f"_{len(out)}"  # keeps ids different when several are made in one run
            if inc in NEW:
                title = NEW[inc][2]
                sc["title"], sc["patch_color"] = title, "#0b1016"
                sc["screen"]["title"] = "KEY TIP  |  " + title.upper()
            out.append(sc)
            used_today.append(inc)
    finally:
        ideas.INCIDENTS, ideas.HAZARDS, ideas.ANGLES, ideas._call = saved
    return out
