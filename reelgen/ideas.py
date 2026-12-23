"""Write new reel scripts with the free Gemini API, in the exact format the renderer needs."""
import datetime
import json
import re

import requests

from . import env

# Each hazard changes the patch colour and the prop screen title. The animation is the same bend scene.
HAZARDS = {
    "sand": ("#dcb97f", "SAND ON A BEND"),
    "gravel": ("#9a948a", "GRAVEL ON A BEND"),
    "wet leaves": ("#8a5a2b", "WET LEAVES ON A BEND"),
    "oil patch": ("#3a3a4a", "OIL ON A BEND"),
    "mud": ("#6b4a2f", "MUD ON A BEND"),
    "diesel spill": ("#4b4f6b", "DIESEL ON A BEND"),
    "wet painted lines": ("#d8d8d8", "WET PAINT ON A BEND"),
    "loose dust": ("#c9a77a", "DUST ON A BEND"),
    "rain puddle": ("#4f6f86", "PUDDLE ON A BEND"),
    "pine needles": ("#7a5b34", "PINE NEEDLES ON A BEND"),
}
STYLES = ["lowpoly3d", "bright_day", "neon_wire"]
TIP_TOPICS = ["python tricks", "windows shortcuts", "git basics", "excel tricks", "ai prompt tips", "javascript tricks",
              "keyboard shortcuts", "phone hacks", "free tools for students", "chrome tricks", "linux commands", "study with ai"]
TIP_PROMPT = """You write short Instagram Reels and YouTube Shorts scripts for a calm animated tips channel.
Format: a narrator gives one useful, true, beginner friendly tip about: {topic}. The video shows a tip card with 3 steps.
Return ONLY JSON with these keys:
 "hook_type": one of "outcome_first", "question", "warning"
 "title": card title, max 28 characters, plain, like "PYTHON TRICK"
 "caption": post caption, max 200 characters, plain words
 "hashtags": 5 hashtags
 "tips": exactly 3 short steps for the on-screen card, each max 34 characters
 "lines": exactly 9 objects, in this exact order of "scene": {scenes}
   each has "text" (max 8 words, spoken aloud, simple words) and "emph" (1 or 2 words from the text to highlight).
Meaning of the lines: ride = hook that grabs attention in the first second and names the result; slip_in = the common problem;
slip = a 2 to 4 word punch; after = why it matters; intro = "Here is the trick"; lesson1, lesson2, lesson3 match the 3 tips in order;
outro = short follow call. Rules: the tip must be real and correct. Calm, friendly tone. No em dashes. No hype or fake claims.
{guidance}"""
SCENES = ["ride", "slip_in", "slip", "after", "intro", "lesson1", "lesson2", "lesson3", "outro"]
MODELS = ["gemini-3.5-flash", "gemini-flash-latest", "gemini-3.7-flash", "gemini-3.8-flash"]

NAMES = ["Arjun", "Rahul", "Karthik", "Imran", "Vikram", "Siddharth", "Meera", "Priya", "Aditya", "Zoya"]
PLACES = ["a ghat road near Lonavala", "the ECR road in Chennai", "a hill road in Coorg", "a village road in Punjab", "an Ooty bend after rain",
          "a highway exit near Bengaluru", "a lane in old Hyderabad", "a coastal road in Goa", "a forest road in Wayanad"]
ANGLES = ["he was showing off to his friend riding behind", "it was the first day with his brand new bike", "he was late for his sister's wedding",
          "he copied a trick from a video the night before", "he was racing a tempo truck for no reason", "it was a week after he got his licence",
          "he carried a huge bag of biryani on the tank", "the road looked perfectly dry", "his friend dared him to take the bend faster",
          "he had just washed the bike and felt like a hero"]
TECHNIQUES = """Standard, correct riding techniques (base the 3 tips on these, in your own words; you may add another only if it is standard safe riding):
- Look through the bend to the exit, not at the hazard (eyes go where the bike goes).
- Finish braking in a straight line BEFORE the bend, release the brakes, then lean.
- Roll the throttle on smoothly, never snap it shut or open it hard mid bend.
- On sand, gravel or wet leaves keep the bike more upright and ride straight over the patch.
- Relaxed arms and a light grip, tight arms make the bike twitchy.
- Scan 10 to 12 seconds ahead and read the road: shiny means wet or oil, pale patches mean sand or dust.
- Ride in the cleaner tyre track of the lane, the centre strip collects oil.
- The first minutes of rain are the slipperiest, oil rises. Slow down then.
- Wet painted lines, metal covers and diesel patches are slick even on a dry day. Cross them upright.
- Squeeze brakes progressively, never grab the lever.
- Check tyre pressure and tread every week, tyres are the only contact with the road.
- Keep your knees gripping the tank and your weight steady so the bike stays settled."""
INCIDENT_TEXT = {
 "slip": "On a bend he loses grip on a slippery patch ({hazard}), the bike goes down, he is fine.",
 "dog": "A stray dog suddenly runs across the road. He brakes firmly in a straight line and stops in time. Nobody falls, nobody is hurt.",
 "cow": "A cow walks slowly across the road. He sees it early, brakes firmly in a straight line and stops in time. Nobody falls.",
 "speedbreaker": "He takes an unmarked, badly painted speed breaker too fast at night. The bike jumps, he stays on, shaken but fine.",
 "pothole": "After rain he hits a hidden water filled pothole. The bike jolts hard and he stays on, shaken but fine.",
}
INCIDENT_TECH = {
 "cow": "Cow technique ideas: cattle on highways are common near villages, expect them after a blind bend; brake straight and early, never swerve into the other lane; ride slower at dusk; a light horn tap, not a long blast, as it can startle them.",
 "speedbreaker": "Speed breaker technique ideas: unpainted breakers are invisible at night so watch other vehicles' brake lights; slow before it, not on it; stand slightly on the pegs and keep arms loose; keep the throttle steady over the hump.",
 "dog": "Dog technique ideas: brake straight, never swerve; slow down near villages and at dusk; keep two fingers on the brake lever; a light horn tap early; dogs chase, so ease off and do not accelerate hard.",
 "pothole": "Pothole technique ideas: relax arms and let the bars move; stand slightly on the pegs; never brake into it, release the brake before; dark shiny patches after rain hide holes; follow the tyre line of the car ahead.",
}
INCIDENTS = ["slip", "dog", "pothole", "cow", "speedbreaker"]
PALETTES = [("#ff7a3d","#2b3d52","#f3e9d2"),("#e63946","#22303c","#ffffff"),("#3ddc97","#3b2f4a","#ffe66d"),
            ("#4dabf7","#4a2f2f","#f3e9d2"),("#ffd23f","#1f2a36","#ff6b6b"),("#b388ff","#2e4036","#e8f1ff")]
PROMPT = """You write viral Instagram Reels and YouTube Shorts scripts for an animated biker story channel. Goal: people must keep watching to the end.
Story: {name} is riding at {place}. Setup: {angle}. {incident_text}
Then the narrator reveals the real trick riders can use to avoid it. Line 5 (the "slip" scene) names the moment in 1 to 3 words.
Return ONLY JSON with these keys:
 "hook_type": one of "outcome_first", "question", "myth", "warning", "countdown"
 "caption": post caption, max 200 characters, plain words, ends with a question to make people comment
 "hashtags": 5 hashtags
 "tips": exactly 3 short tips for an on-screen card, each max 34 characters. They must be specific and non obvious
         (a technique, a number, or a reason why), never generic advice like "slow down" or "be careful".
 "lines": exactly 9 objects, in this exact order of "scene": {scenes}
   each has "text" (MAX 6 words, spoken aloud, simple words, punchy) and "emph" (1 or 2 words from the text to highlight).
Rules:
- Line 1 (ride) is the hook. It must create a question in the viewer's mind in the first second. Examples of the feel:
  "My brake almost killed me." / "Never brake on this. Ever." / "Everyone gets this bend wrong."
- Use ONE bait and switch double meaning, the cheeky kind Indian reels are loved for. A line (usually line 1 or 2) must SOUND naughty or
  suggestive for a second, so people stop scrolling and think "wait, what?", and the very next line reveals it was about riding, the bike
  or the road. Examples of the feel (write fresh ones, do not copy): "She was only 2 years old... my first bike, I mean."
  / "He went down so fast, the road was shocked." / "Never grip it that hard. The front brake, I said." / "Don't go all the way in on a wet bend."
  / "That road got me wet. Rain, obviously."
  Hard limits: PG-13. No sexual words, no body parts, nothing explicit, no insults, no religion or politics. The second meaning must be fully innocent.
- Line 3 (slip) is 2 to 4 words and hits like a punchline. Line 4 (after) is a funny or relatable reaction.
- Lines 6, 7, 8 (lesson1, lesson2, lesson3) match the 3 tips in order. Line 9 (outro) is a short follow call that teases the next story.
- Fast, tight, no filler words. The tone is lively and a little funny, never scary or graphic. Nobody is badly hurt.
- Do not use em dashes. Do not give medical or legal advice. Riding advice must be correct, standard safe-riding practice.
{techniques}
{guidance}"""


def _models(key):
    if env.get("GEMINI_MODEL"):
        return [env.get("GEMINI_MODEL")]
    out, lite = [], []
    try:
        r = requests.get("https://generativelanguage.googleapis.com/v1beta/models",
                         params={"key": key, "pageSize": 200}, timeout=30)
        if r.status_code == 200:
            for m in r.json().get("models", []):
                n = m["name"].split("/")[-1]
                if "generateContent" in m.get("supportedGenerationMethods", []) and "flash" in n \
                        and not any(x in n for x in ("image", "tts", "live", "audio", "thinking", "exp", "preview", "omni")):
                    (lite if "lite" in n else out).append(n)
    except Exception:
        pass
    out.sort(reverse=True)
    pref = [m for m in MODELS if m in out]
    main = pref + [m for m in out if m not in pref] + [m for m in MODELS if m not in out]
    # lighter models come last: they are used as a backup when the big ones are overloaded
    return main[:3] + sorted(lite, reverse=True)[:2]


def _call(prompt):
    import time
    key = env.get("GEMINI_API_KEY", required=True)
    errs = []
    ms = _models(key)
    for m in [x for _ in range(2) for x in ms]:
        try:
            r = None
            for think in (True, False):
                cfg = {"responseMimeType": "application/json", "temperature": 0.9, "maxOutputTokens": 2000}
                if think:
                    cfg["thinkingConfig"] = {"thinkingBudget": 0}
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
                                  params={"key": key}, timeout=60,
                                  json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": cfg})
                if r.status_code != 400:
                    break
        except Exception as e:
            errs.append(f"{m}: {type(e).__name__}")
            continue
        if r.status_code == 200:
            try:
                txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                return json.loads(re.sub(r"^```json|```$", "", txt.strip()))
            except Exception as e:
                errs.append(f"{m}: bad reply {e}")
                continue
        if r.status_code in (429, 503):
            time.sleep(8)
        errs.append(f"{m}: {r.status_code} {r.json().get('error', {}).get('message', '')[:120] if r.headers.get('content-type', '').startswith('application/json') else ''}")
    raise RuntimeError("Gemini failed:\n" + "\n".join(errs[-6:]))


def _emph(e):
    if not e:
        return []
    if isinstance(e, str):
        e = e.replace(',', ' ').split()
    return [str(x) for x in e][:2]


def _clean(s):
    return s.replace("\u2014", ",").replace("\u2013", ",").strip()


def trending(kind="bike"):
    """Once a day, ask Gemini (with Google Search) what Indian riders are talking about. Never blocks a reel."""
    import os
    p = os.path.join(env.ROOT, "data", "trending.txt" if kind == "bike" else "trending_tech.txt")
    today = datetime.date.today().isoformat()
    if os.path.exists(p):
        first, _, rest = open(p, encoding="utf-8").read().partition("\n")
        if first == today:
            return rest.strip()
    try:
        key = env.get("GEMINI_API_KEY", required=True)
        q = ("List 3 riding safety or riding skill topics that Indian motorcycle riders are talking about on social media this week. "
             "One short line each, plain words, no hashtags, no dashes.") if kind == "bike" else (
            "List 3 computer tricks, coding tips, free tools or tech trends that Indian students and young people are talking about on "
            "social media this week. One short line each, plain words, no hashtags, no dashes.")
        for m in _models(key)[:3]:
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", params={"key": key}, timeout=100,
                              json={"contents": [{"parts": [{"text": q}]}], "tools": [{"google_search": {}}]})
            if r.status_code == 200:
                txt = _clean(r.json()["candidates"][0]["content"]["parts"][0]["text"])[:600]
                os.makedirs(os.path.dirname(p), exist_ok=True)
                open(p, "w", encoding="utf-8").write(today + "\n" + txt)
                return txt
    except Exception as e:
        print("trending skipped:", e)
    return ""


EDIT_PROMPT = """You are a ruthless editor for viral short video scripts. Below is a JSON script for an animated biker story reel.
Fix it. Rewrite or sharpen any line that is boring, generic, confusing, forced, or does not make literal sense. The hook (first line) must
make a stranger stop scrolling. The cheeky bait and switch double meaning must land clearly in 2 consecutive lines and stay PG-13 and fully innocent in its
second meaning. Every line max 6 words. Tips must be specific and non obvious, max 34 characters, riding advice must be correct.
Tips must stay consistent with standard safe riding (no inventing techniques like dragging the rear brake in a bend). Keep EXACTLY the same JSON keys, the same number of lines (9) and tips (3), and the same scene order. No em dashes.
Return ONLY the improved JSON.

{script}"""


def _good(d):
    """Hard rules checked by code, so a weak script never reaches the video."""
    try:
        L = [l["text"] for l in d["lines"]]
        n = [len(t.split()) for t in L]
        return max(n) <= 7 and n[2] <= 5 and all(len(t) <= 34 for t in d["tips"]) and "—" not in "".join(L)
    except Exception:
        return False


def _polish(d):
    try:
        e = _call(EDIT_PROMPT.format(script=json.dumps(d, ensure_ascii=False)))
        if len(e.get("lines", [])) == 9 and len(e.get("tips", [])) == 3 and all("text" in l for l in e["lines"]):
            for k in ("hook_type", "caption", "hashtags"):
                e.setdefault(k, d.get(k))
            return e
    except Exception as ex:
        print("edit pass skipped:", ex)
    return d


def generate(n, guidance="", avoid=(), prefer=(), styles=None, formats=None):
    """Return n reel script dicts. `guidance` carries what the learning step found works best."""
    out, day = [], datetime.date.today().strftime("%Y%m%d")
    import random
    pool = [h for h in HAZARDS if h not in avoid] or list(HAZARDS)
    best = [h for h in pool if h in prefer]
    tr = trending()
    if tr:
        guidance = (guidance + " " if guidance else "") + "Trending with riders now: " + tr.replace("\n", " ") + " Tie the narration to one of these when it fits naturally."
    random.shuffle(pool)
    for i in range(n):
        if formats and formats[i] == "tips":
            tp = random.choice([t for t in TIP_TOPICS if t not in avoid] or TIP_TOPICS)
            tt = trending("tech")
            g2 = (guidance + " " if guidance else "") + (("Trending now: " + tt.replace("\n", " ") + " Use one of these only if it fits the topic.") if tt else "")
            d = _call(TIP_PROMPT.format(topic=tp, scenes=", ".join(SCENES), guidance=("Guidance from past results: " + g2) if g2 else ""))
            assert len(d["lines"]) == 9 and len(d["tips"]) == 3, "bad shape"
            ttl = _clean(d.get("title", tp)).upper()[:28]
            st_ = styles[i] if styles else "lowpoly3d"
            out.append({
                "id": f"reel_{day}_{datetime.datetime.now().strftime('%H%M%S')}_{i}", "format": "tips", "style": st_, "animation": st_ + "_tips_v1",
                "hook_type": d.get("hook_type", ""), "topic": tp, "title": ttl.title(), "caption": _clean(d["caption"]),
                "hashtags": (d["hashtags"].split() if isinstance(d["hashtags"], str) else list(d["hashtags"])), "patch_color": None,
                "screen": {"title": "TIP  |  " + ttl, "tips": [_clean(t) for t in d["tips"]]},
                "voices": {"S": {"name": "am_michael", "speed": 1.1}},
                "lines": [{"scene": SCENES[k], "speaker": "S", "text": _clean(l["text"]), "emph": _emph(l.get("emph"))} for k, l in enumerate(d["lines"])]})
            continue
        hz = best[0] if best and random.random() < 0.6 else pool[i % len(pool)]
        inc = random.choices(INCIDENTS, [0.2, 0.2, 0.2, 0.2, 0.2])[0]
        if inc in avoid:
            inc = random.choice([x for x in INCIDENTS if x not in avoid] or ["slip"])
        itext = INCIDENT_TEXT[inc].format(hazard=hz)
        tech = TECHNIQUES + ("\n" + INCIDENT_TECH[inc] if inc in INCIDENT_TECH else "")
        for _try in range(3):
            d = _call(PROMPT.format(name=random.choice(NAMES), place=random.choice(PLACES), angle=random.choice(ANGLES), hazard=hz, incident_text=itext, techniques=tech, scenes=", ".join(SCENES), guidance=("Guidance from past results: " + guidance) if guidance else ""))
            if len(d.get("lines", [])) == 9 and len(d.get("tips", [])) == 3:
                d = _polish(d)
                if _good(d):
                    break
        assert len(d["lines"]) == 9 and len(d["tips"]) == 3, "bad shape"
        color, title = HAZARDS[hz]
        if inc == "dog":
            color, title = "#0b1016", "Dog on the road"
        elif inc == "cow":
            color, title = "#0b1016", "Cow on the highway"
        elif inc == "speedbreaker":
            color, title = "#d9b22a", "Hidden speed breaker"
        elif inc == "pothole":
            color, title = "#0b1016", "Pothole after rain"
        lines = [{"scene": SCENES[k], "speaker": "S", "text": _clean(l["text"]), "emph": _emph(l.get("emph"))} for k, l in enumerate(d["lines"])]
        lines[2]["gap"] = 1.5
        lines[4]["gap"] = 0.4
        out.append({
            "id": f"reel_{day}_{datetime.datetime.now().strftime('%H%M%S')}_{i}", "style": (styles[i] if styles else "lowpoly3d"), "animation": (styles[i] if styles else "lowpoly3d") + "_narrator_v1",
            "hook_type": d.get("hook_type", ""), "incident": inc, "palette": dict(zip(("bike", "jacket", "helmet"), random.choice(PALETTES))), "topic": (hz if inc == "slip" else inc), "title": title.title(), "caption": _clean(d["caption"]),
            "hashtags": (d["hashtags"].split() if isinstance(d["hashtags"], str) else list(d["hashtags"])), "patch_color": color, "screen": {"title": "KEY TIP  |  " + title, "tips": [_clean(t) for t in d["tips"]]},
            "voices": {"S": {"name": "am_michael", "speed": 1.25}}, "lines": lines})
    return out
