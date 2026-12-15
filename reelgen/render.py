"""reelgen.render - 1-bit DedSec-glitch reel renderer (PIL + numpy -> ffmpeg).

Frames are drawn sequentially (t increasing); the road scene keeps a little
state (rider spring, reticle lerp), so do not render frames out of order.
"""
import math
import os
import subprocess
import textwrap
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def A(*p):
    return os.path.join(ROOT, "assets", *p)


WHITE = (242, 242, 242)
GREEN = (166, 255, 0)
MAG = (255, 45, 149)
RED = (255, 42, 42)
GREY = (120, 120, 120)
BLACK = (0, 0, 0)
CAP = "Anton-Regular.ttf"
MONO = "DejaVuSansMono-Bold.ttf"


@lru_cache(None)
def font(name, size):
    return ImageFont.truetype(A("fonts", name), size)


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def lerp(a, b, t):
    return a + (b - a) * t


# ---------------------------------------------------------------- dither
def _bayer(n):
    if n == 1:
        return np.array([[0]])
    m = _bayer(n // 2)
    return np.block([[4 * m, 4 * m + 2], [3 + 4 * m, 1 + 4 * m]])


GW, GH = W // 3, H // 3
THR = np.tile(_bayer(8) / 64.0, (GH // 8 + 1, GW // 8 + 1))[:GH, :GW]


def halo_field(cx, cy, r, power=1.5, level=0.55):
    yy, xx = np.mgrid[0:GH, 0:GW]
    d = np.hypot(xx * 3 - cx, yy * 3 - cy) / r
    return np.clip(1 - d, 0, 1) ** power * level


FIELD = halo_field(540, 900, 820)


def make_bg(t, tint):
    m = FIELD > np.roll(THR, int(t * 14), axis=0)
    big = np.repeat(np.repeat(m, 3, axis=0), 3, axis=1)
    return (big[..., None] * np.array(tint, dtype=np.uint8)).astype(np.uint8)


# ---------------------------------------------------------------- mascot
class Mascot:
    def __init__(self):
        g = Image.open(A("mascot.jpg")).convert("L")
        g = g.point(lambda v: 255 if v > 120 else 0)
        self.g = g.crop(g.getbbox())

    def draw(self, im, cx, cy, width, color, angle=0.0):
        h = max(1, int(width * self.g.height / self.g.width))
        m = self.g.resize((width, h), Image.NEAREST)
        if angle:
            m = m.rotate(angle, expand=True, resample=Image.NEAREST)
        layer = Image.new("RGB", m.size, color)
        im.paste(layer, (int(cx - m.width / 2), int(cy - m.height / 2)), m)


# ---------------------------------------------------------------- timeline
def build_timeline(script, durations=None):
    t, lines = 0.5, []
    for i, l in enumerate(script["lines"]):
        n = len(l["text"].split())
        d = durations[i] if durations else max(1.1, n * 0.36 + 0.25)
        lines.append({**l, "start": t, "end": t + d})
        t += d + 0.2
    return lines, t + 0.6


def word_times(line):
    ws = line["text"].split()
    wt = [len(x) + 1.5 for x in ws]
    tot, t, out = sum(wt), line["start"], []
    span = line["end"] - line["start"]
    for x, w in zip(ws, wt):
        d = span * w / tot
        out.append((x, t, t + d))
        t += d
    return out


# ---------------------------------------------------------------- geometry
VY, GY = 470, 1150


def ypos(s):
    return VY + (GY - VY) * s ** 1.8


def hw(s):
    return 60 + 640 * s


def chevron(d, x, y, col, size=1.0):
    pts = [(x, y - 60 * size), (x + 46 * size, y + 40 * size),
           (x, y + 14 * size), (x - 46 * size, y + 40 * size)]
    d.polygon(pts, fill=col)


def reticle(d, pos, r, col, t, label):
    x, y = pos
    d.ellipse((x - r, y - r, x + r, y + r), outline=col, width=5)
    d.ellipse((x - r * .28, y - r * .28, x + r * .28, y + r * .28), outline=col, width=4)
    for a in (0, 120, 240):
        a0 = a + t * 140
        d.arc((x - r * 1.3, y - r * 1.3, x + r * 1.3, y + r * 1.3), a0, a0 + 50, fill=col, width=6)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        d.line((x + dx * r * 1.0, y + dy * r * 1.0, x + dx * r * 1.55, y + dy * r * 1.55), fill=col, width=5)
    d.text((x, y - r * 1.8), label, font=font(MONO, 30), fill=col, anchor="mm")


# ---------------------------------------------------------------- renderer
class Renderer:
    def __init__(self, script, lines, total):
        self.script, self.lines, self.total = script, lines, total
        self.mascot = Mascot()
        self.onsets = [w[1] for l in lines for w in word_times(l)]
        self.events = [(l["start"], 0.8) for l in lines] + [(o, 0.25) for o in self.onsets]
        road = [l for l in lines if l["scene"] == "road"]
        self.has_road = bool(road)
        if road:
            self.t0 = road[0]["start"]
            hit = [l for l in road if l.get("focus") == "pothole"]
            self.t_hit = (hit[-1] if hit else road[0])["end"]
            self.events.append((self.t_hit, 1.0))
            self.rate = 0.65 / max(0.5, self.t_hit - self.t0)
        self.rx, self.rv, self.trail = 540.0, 0.0, []
        self.focus, self.f_t, self.f_from, self.ret = None, 0.0, None, None

    # -- helpers
    def energy(self, t):
        v = [a * math.exp(-(t - t0) / 0.12) for t0, a in self.events if t >= t0]
        return min(1.0, max(v)) if v else 0.0

    def pulse(self, t):
        v = [math.exp(-(t - o) / 0.1) for o in self.onsets if t >= o]
        return max(v) if v else 0.0

    def line_at(self, t):
        cur = self.lines[0]
        for l in self.lines:
            if l["start"] <= t:
                cur = l
        return cur

    # -- scenes
    def scene_hook(self, im, d, t, line):
        p = 1 + 0.07 * self.pulse(t)
        w = int(780 * p)
        e = self.energy(t)
        dx = int(4 + 22 * e)
        ang = 4 * math.sin(t * 3)
        self.mascot.draw(im, 540 + dx, 760, w, MAG, ang)
        self.mascot.draw(im, 540 - dx, 760, w, GREEN, ang)
        self.mascot.draw(im, 540, 760, w, WHITE, ang)

    def scene_cta(self, im, d, t, line):
        p = 1 + 0.06 * self.pulse(t)
        w = int(620 * p)
        dx = int(4 + 16 * self.energy(t))
        self.mascot.draw(im, 540 + dx, 620, w, MAG)
        self.mascot.draw(im, 540 - dx, 620, w, GREEN)
        self.mascot.draw(im, 540, 620, w, WHITE)
        d.text((540, 1020), "@" + self.script["handle"].upper(), font=font(CAP, 140),
               fill=WHITE, anchor="mm", stroke_width=8, stroke_fill=BLACK)
        if int(t * 3) % 2 == 0:
            d.rectangle((300, 1110, 780, 1190), fill=MAG)
            d.text((540, 1150), "> FOLLOW_", font=font(MONO, 48), fill=BLACK, anchor="mm")

    def scene_card(self, im, d, t, line):
        x0, y0, x1, y1 = 80, 360, 1000, 1120
        d.rounded_rectangle((x0, y0, x1, y1), radius=18, fill=(8, 8, 8), outline=WHITE, width=4)
        d.rectangle((x0 + 2, y0 + 2, x1 - 2, y0 + 64), fill=WHITE)
        for i, c in enumerate((RED, (255, 200, 0), GREEN)):
            d.ellipse((x0 + 24 + i * 40, y0 + 22, x0 + 44 + i * 40, y0 + 42), fill=c)
        d.text((x0 + 170, y0 + 33), "dedsec@biker:~$ cat tip", font=font(MONO, 28), fill=BLACK, anchor="lm")
        rows = []
        for c in line.get("card", []):
            rows += textwrap.wrap(c, 28, subsequent_indent="  ")
        full = "\n".join(rows)
        prog = ease((t - line["start"]) / max(0.5, (line["end"] - line["start"]) * 0.85))
        shown = full[: int(len(full) * prog)] + ("█" if int(t * 3) % 2 == 0 else "")
        d.multiline_text((x0 + 40, y0 + 110), shown, font=font(MONO, 46), fill=GREEN, spacing=24)
        self.mascot.draw(im, 880, 250, int(230 * (1 + 0.06 * self.pulse(t))), WHITE)

    def scene_road(self, im, d, t, line):
        ph = (t * self.rate) % 1
        # wireframe floor
        for k in range(16):
            sk = (k / 16 + ph) % 1
            v = int(30 + 90 * sk)
            d.line((0, ypos(sk), W, ypos(sk)), fill=(v, v, v), width=2)
        for u in np.linspace(-2.2, 2.2, 11):
            d.line((540 + u * hw(0.02), ypos(0.02), 540 + u * hw(1.0), GY), fill=(45, 45, 45), width=2)
        for sgn in (-1, 1):
            d.line((540 + sgn * hw(0.02), ypos(0.02), 540 + sgn * hw(1.0), GY), fill=WHITE, width=8)
        d.line((0, GY, W, GY), fill=GREY, width=3)
        for k in range(10):
            sk = (k / 10 + ph) % 1
            s2 = min(1.0, sk + 0.035)
            d.line((540, ypos(sk), 540, ypos(s2)), fill=WHITE, width=int(4 + 18 * sk))

        focus = line.get("focus", "pothole")
        sp = 0.30 + 0.65 * (t - self.t0) / (self.t_hit - self.t0)
        pot = None
        if 0.15 < sp <= 1.02:
            px, py = 540 - 0.38 * hw(sp), ypos(sp)
            rx = 30 + 150 * sp
            ry = rx * 0.4
            d.ellipse((px - rx, py - ry, px + rx, py + ry), fill=(14, 0, 0), outline=RED, width=6)
            for i in range(-2, 3):
                d.line((px + i * rx * .35 - rx * .15, py + ry * .5, px + i * rx * .35 + rx * .15, py - ry * .5),
                       fill=(120, 20, 20), width=3)
            d.text((px, py + ry + 105), "HAZARD", font=font(MONO, 30), fill=RED, anchor="mm")
            pot = (px, py)
        gx, gy = 540 + 0.42 * hw(0.7), ypos(0.7)
        if focus == "gap":
            d.text((gx, gy + 70), "[ CLEAR LINE ]", font=font(MONO, 30), fill=GREEN, anchor="mm")
            d.text((gx, gy + 110), ">>  >>  >>", font=font(MONO, 34), fill=GREEN, anchor="mm")

        # reticle follows what the rider LOOKS at
        look_pothole = focus.startswith("pothole")
        tgt = pot if (look_pothole and pot) else ((gx, gy) if not look_pothole else (self.ret or (gx, gy)))
        if focus != self.focus:
            self.focus, self.f_t = focus, t
            self.f_from = self.ret or tgt
        a = ease((t - self.f_t) / 0.25)
        pos = (lerp(self.f_from[0], tgt[0], a), lerp(self.f_from[1], tgt[1], a))
        self.ret = pos
        r = 70 * (1 + 0.7 * (1 - ease((t - self.f_t) / 0.3)))
        reticle(d, pos, r, RED if look_pothole else GREEN, t, "LOCKED" if look_pothole else "TARGET")

        # rider: the bike goes where the eyes go
        rider_gap_x = 540 + 0.42 * hw(0.95)
        trx = (pot[0] if pot else self.rx) if look_pothole else rider_gap_x
        k = 0.10 if focus == "pothole_look" else 1.0
        dt = 1.0 / FPS
        self.rv += (k * 26 * (trx - self.rx) - 10 * self.rv) * dt
        self.rx = min(1020, max(60, self.rx + self.rv * dt))
        self.trail = (self.trail + [self.rx])[-14:]
        for i, x in enumerate(self.trail[:-1:2]):
            f = i / max(1, len(self.trail[:-1:2]))
            chevron(d, x, 1100 + (1 - f) * 22, (int(MAG[0] * f * .6), int(MAG[1] * f * .6), int(MAG[2] * f * .6)))
        chevron(d, self.rx, 1100, WHITE)
        if self.t_hit <= t < self.t_hit + 0.5 and int(t * 12) % 2 == 0:
            d.text((540, 960), "!! IMPACT !!", font=font(CAP, 120), fill=RED, anchor="mm",
                   stroke_width=8, stroke_fill=BLACK)
        self.mascot.draw(im, 900, 250, int(220 * (1 + 0.06 * self.pulse(t))), WHITE)

    # -- overlays
    def hud(self, d, t):
        d.text((60, 230), "DEDSEC//BIKER", font=font(MONO, 34), fill=WHITE)
        d.text((60, 276), self.script.get("title", ""), font=font(MONO, 26), fill=GREY)
        if int(t * 2) % 2 == 0:
            d.ellipse((60, 326, 82, 348), fill=RED)
        d.text((100, 337), f"REC {int(t // 60):02d}:{t % 60:05.2f}", font=font(MONO, 26), fill=WHITE, anchor="lm")

    def caption(self, d, t, line):
        if t < self.lines[0]["start"]:
            return
        wt = word_times(line)
        idx = max([i for i, (_, a, _) in enumerate(wt) if a <= t] or [0])
        ci = idx // 3
        chunk = wt[ci * 3: ci * 3 + 3]
        emph = {e.lower() for e in line.get("emph", [])}
        size, gap = 132, 36

        def measure(sz):
            f = font(CAP, sz)
            return f, [d.textlength(w.upper(), font=f) for w, _, _ in chunk]

        f, ws = measure(size)
        while sum(ws) + gap * (len(ws) - 1) > W - 170:
            size -= 6
            f, ws = measure(size)
        x = (W - (sum(ws) + gap * (len(ws) - 1))) / 2
        y = 1330 + int(30 * (1 - ease((t - chunk[0][1]) / 0.12)))
        for k, ((w, _, _), wd) in enumerate(zip(chunk, ws)):
            col = GREEN if w.lower().strip(".,!?:;") in emph else WHITE
            d.text((x, y), w.upper(), font=f, fill=col, anchor="lm", stroke_width=10, stroke_fill=BLACK)
            if ci * 3 + k == idx and t <= line["end"] + 0.15:
                d.rectangle((x, y + size // 2 + 14, x + wd, y + size // 2 + 24), fill=MAG)
            x += wd + gap

    def frame(self, t, fi):
        line = self.line_at(t)
        tint = {"cta": (70, 0, 40), "hook": (70, 70, 70)}.get(line["scene"], (55, 55, 55))
        im = Image.fromarray(make_bg(t, tint))
        d = ImageDraw.Draw(im)
        getattr(self, "scene_" + line["scene"])(im, d, t, line)
        self.hud(d, t)
        self.caption(d, t, line)
        return post(np.asarray(im), self.energy(t), fi)


def post(a, e, fi):
    rng = np.random.default_rng(fi)
    a = a.copy()
    dx = int(2 + 16 * e)
    a[..., 0] = np.roll(a[..., 0], dx, axis=1)
    a[..., 2] = np.roll(a[..., 2], -dx, axis=1)
    if e > 0.12:
        for _ in range(int(2 + 6 * e)):
            y = int(rng.integers(0, H - 130))
            h = int(rng.integers(16, 120))
            sh = int(rng.integers(-1, 2) * (20 + 120 * e))
            a[y:y + h] = np.roll(a[y:y + h], sh, axis=1)
    a[3::4] = (a[3::4] * 0.8).astype(np.uint8)
    return a


def render_video(script, lines, total, out_path, audio_cmd):
    """audio_cmd = (extra_ffmpeg_input_args, filter_complex, map_args)."""
    r = Renderer(script, lines, total)
    n = int(total * FPS)
    extra_in, filt, maps = audio_cmd
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", *extra_in, "-filter_complex", filt, *maps,
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-maxrate", "7M", "-bufsize", "14M",
           "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.2f}", "-movflags", "+faststart", out_path]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(n):
        p.stdin.write(r.frame(i / FPS, i).tobytes())
    p.stdin.close()
    p.wait()
    return r
