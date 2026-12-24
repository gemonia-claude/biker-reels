"""Every reel gets a different incident (and so a different animation). A hit comes back sooner."""
import time
from datetime import date, datetime, timedelta, timezone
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
                if time.time() - start > 900:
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


# A 3 day test: one story a day, told in 4 parts. After these days the normal reels come back by themselves.
SERIES_START = date(2026, 12, 24)
SERIES = [
    ("Arjun gets a message from an unknown number: do not ride tonight.", [
        ("truck", "He ignores the message and rides out."),
        ("rockfall", "A second message arrives: that truck was only the start."),
        ("cardoor", "The person in the car already knows his name."),
        ("dog", "Reveal: it was his sister, who saw his worn brake pads and wanted him to stay home.")]),
    ("Arjun finds a stranger's helmet on his bike with a note: return it before sunset.", [
        ("ball", "He sets off to find the owner."),
        ("cow", "A clue inside the helmet points to an old rider."),
        ("speedbreaker", "He learns the owner stopped riding after one mistake."),
        ("pothole", "Reveal: the old rider is his own uncle, who left it for him as a gift.")]),
    ("Arjun has one hour to reach his best friend before the friend's train leaves.", [
        ("slip", "He is already late and tempted to rush."),
        ("cardoor", "His phone shows the train is leaving early."),
        ("truck", "He must choose between a risky gap and waiting."),
        ("rockfall", "Reveal: he arrives in time because he rode calmly, and the friend was never leaving for good.")]),
]


def series_part(day, today):
    """(premise, part number, incident, what happens) while the test runs, else None."""
    k = (today - SERIES_START).days
    done = len(day.get("story", []))
    if not 0 <= k < len(SERIES) or done >= 4:
        return None
    premise, beats = SERIES[k]
    return (premise, done + 1) + beats[done]


def scripts(n, st, guidance=""):
    _register()
    now = datetime.now(IST)
    day = st.setdefault("themes", {}).setdefault(now.date().isoformat(), {})
    used_today = day.setdefault("used", [])
    saved = ideas.INCIDENTS, ideas.HAZARDS, ideas.ANGLES, ideas._call, ideas.NAMES, ideas.PLACES
    out = []
    try:
        ideas._call = _patient(saved[3])
        for _ in range(n):
            ideas.INCIDENTS = saved[0]
            ep = series_part(day, now.date())
            inc, count = ep[2] if ep else pick(st, used_today), len(st["reels"]) + len(out)
            ideas.NAMES, ideas.PLACES = saved[4], saved[5]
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
            if ep:
                premise, part, _, beat = ep
                ideas.NAMES, ideas.PLACES = ["Arjun"], ["on his ride"]
                ideas.ANGLES = [f"part {part} of a 4 part story. {premise} In this part: {beat}"]
                before = " | ".join(day.get("story", [])) or "nothing, this is the first part"
                extra = (f'This is part {part} of 4 of one continuing story. Already told: {before}. '
                         "Line 1 must hook a viewer who has not seen earlier parts. Do not name a city, place or weather. "
                         + ("Line 9 is a cliffhanger that makes them want the next part." if part < 4
                            else "Line 9 ends the story with a satisfying twist."))
            sc = ideas.generate(1, (guidance + " " if guidance else "") + extra,
                                styles=[LOOKS[count % len(LOOKS)]], formats=["bike"])[0]
            sc["id"] += f"_{len(out)}"  # keeps ids different when several are made in one run
            if inc in NEW:
                title = NEW[inc][2]
                sc["title"], sc["patch_color"] = title, "#0b1016"
                sc["screen"]["title"] = "KEY TIP  |  " + title.upper()
            if ep:
                sc["badge"] = f"PART {ep[1]} OF 4"
                sc["title"] = f'{sc["title"]} | Part {ep[1]}/4'
                sc["caption"] = f'Part {ep[1]} of 4. {sc["caption"]}'
                day.setdefault("story", []).append(f'part {ep[1]}: ' + " ".join(x["text"] for x in sc["lines"]))
            out.append(sc)
            used_today.append(inc)
    finally:
        ideas.INCIDENTS, ideas.HAZARDS, ideas.ANGLES, ideas._call, ideas.NAMES, ideas.PLACES = saved
    return out
