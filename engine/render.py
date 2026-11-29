import bisect, json, math, os, random, subprocess, sys
from multiprocessing import Pool
from PIL import Image, ImageDraw, ImageFont

W, H, FPS, S = 854, 480, 24, 2
FONTP = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
TL, VARIANT, SER, STARTS, GSTART = None, "lyrics", {}, [], {}
NF = 0.0
_fc = {}


def font(sz):
    k = int(sz * S)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(FONTP, k)
    return _fc[k]


def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def lerp(a, b, t): return a + (b - a) * t
def lc(c1, c2, t): return tuple(int(lerp(c1[i], c2[i], t)) for i in range(3))
def smooth(t): t = clamp(t); return t * t * (3 - 2 * t)
def bounce_in(t): return 0.0 if t <= 0 else 1 - math.exp(-6 * t) * math.cos(10 * t)
def sh(c, a=0.6): return lc(c, (18, 24, 62), NF * a)


class P:
    def __init__(s, img): s.d = ImageDraw.Draw(img)

    def ell(s, cx, cy, rx, ry, fill, out=None, w=1.5):
        if rx <= 0 or ry <= 0: return
        s.d.ellipse([(cx - rx) * S, (cy - ry) * S, (cx + rx) * S, (cy + ry) * S], fill=fill,
                    outline=out, width=max(1, int(w * S)) if out else 0)

    def circ(s, cx, cy, r, fill, out=None, w=1.5): s.ell(cx, cy, r, r, fill, out, w)

    def rect(s, x0, y0, x1, y1, fill, r=0, out=None, w=1.5):
        if x1 <= x0 or y1 <= y0: return
        box = [x0 * S, y0 * S, x1 * S, y1 * S]
        ww = max(1, int(w * S)) if out else 0
        if r > 0: s.d.rounded_rectangle(box, radius=min(r, (y1 - y0) / 2, (x1 - x0) / 2) * S, fill=fill, outline=out, width=ww)
        else: s.d.rectangle(box, fill=fill, outline=out, width=ww)

    def poly(s, pts, fill, out=None): s.d.polygon([(x * S, y * S) for x, y in pts], fill=fill, outline=out)
    def line(s, pts, fill, w=2): s.d.line([(x * S, y * S) for x, y in pts], fill=fill, width=max(1, int(w * S)), joint="curve")

    def arc(s, cx, cy, r, a0, a1, fill, w=2):
        if r <= 0: return
        s.d.arc([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S], a0, a1, fill=fill, width=max(1, int(w * S)))


OL = (50, 40, 40)

# ---------------- characters ----------------
def cow(p, x, y, k, t, ph=0):
    X = lambda d: x + d * k; Y = lambda d: y + d * k; R = lambda r: r * k
    sw = math.sin(t * 7 + ph)
    for i, lx in enumerate((-24, -12, 12, 24)):
        o = sw * 3 * (1 if i % 2 == 0 else -1)
        p.rect(X(lx - 4 + o), Y(-24), X(lx + 4 + o), Y(0), sh((240, 240, 240)), out=OL, w=1)
    p.line([(X(-36), Y(-46)), (X(-46), Y(-30))], sh((60, 60, 60)), 2.5 * k)
    p.ell(X(0), Y(-40), R(37), R(22), sh((250, 250, 250)), OL)
    p.ell(X(-14), Y(-46), R(9), R(7), sh((50, 50, 55))); p.ell(X(11), Y(-34), R(10), R(6), sh((50, 50, 55)))
    p.ell(X(0), Y(-20), R(9), R(5), sh((255, 170, 180)))
    p.ell(X(40), Y(-54), R(15), R(14), sh((250, 250, 250)), OL)
    p.ell(X(50), Y(-48), R(10), R(8), sh((255, 175, 185)), OL, 1)
    p.circ(X(47), Y(-48), R(1.5), sh((120, 60, 70))); p.circ(X(53), Y(-48), R(1.5), sh((120, 60, 70)))
    p.circ(X(43), Y(-59), R(2.4), (20, 20, 20))
    p.ell(X(30), Y(-65), R(7), R(3.5), sh((50, 50, 55)))
    p.poly([(X(35), Y(-66)), (X(33), Y(-76)), (X(39), Y(-68))], sh((240, 230, 200)), OL)


def sheep(p, x, y, k, t, ph=0):
    X = lambda d: x + d * k; Y = lambda d: y + d * k; R = lambda r: r * k
    sw = math.sin(t * 7 + ph)
    for i, lx in enumerate((-16, -6, 10, 20)):
        o = sw * 2.5 * (1 if i % 2 == 0 else -1)
        p.rect(X(lx - 2.5 + o), Y(-20), X(lx + 2.5 + o), Y(0), sh((60, 55, 60)))
    for dx, dy, r in ((-16, -34, 14), (0, -40, 16), (16, -34, 14), (-6, -26, 13), (10, -26, 13), (-22, -26, 10)):
        p.circ(X(dx), Y(dy), R(r), sh((250, 248, 245)), (200, 195, 200), 1)
    p.ell(X(32), Y(-38), R(10), R(11), sh((70, 62, 68)))
    p.ell(X(26), Y(-46), R(5), R(3), sh((70, 62, 68)))
    p.circ(X(35), Y(-41), R(2.3), (250, 250, 250)); p.circ(X(35.6), Y(-41), R(1.1), (10, 10, 10))
    p.circ(X(30), Y(-48), R(7), sh((250, 248, 245)))


def duck(p, x, y, k, t, ph=0):
    X = lambda d: x + d * k; Y = lambda d: y + d * k; R = lambda r: r * k
    wob = math.sin(t * 6 + ph) * 2
    for lx in (-6, 6):
        p.line([(X(lx), Y(-6)), (X(lx), Y(0)), (X(lx + 5), Y(0))], sh((250, 150, 40)), 2 * k)
    p.poly([(X(-18), Y(-20 + wob)), (X(-32), Y(-32)), (X(-14), Y(-12))], sh((250, 215, 60)), OL)
    p.ell(X(0), Y(-18), R(22), R(15), sh((255, 225, 70)), OL)
    p.ell(X(-4), Y(-16), R(11), R(7), sh((245, 195, 40)))
    p.circ(X(17), Y(-38 + wob), R(12), sh((255, 225, 70)), OL)
    p.ell(X(29), Y(-36 + wob), R(8), R(4), sh((250, 140, 30)), OL, 1)
    p.circ(X(20), Y(-41 + wob), R(2.4), (15, 15, 15))


def chicken(p, x, y, k, t, ph=0):
    X = lambda d: x + d * k; Y = lambda d: y + d * k; R = lambda r: r * k
    pk = max(0, math.sin(t * 5 + ph)) * 5
    for lx in (-5, 6):
        p.line([(X(lx), Y(-8)), (X(lx), Y(0))], sh((250, 190, 50)), 2 * k)
    for ang, col in ((-60, (230, 70, 50)), (-35, (250, 150, 40)), (-10, (230, 70, 50))):
        a = math.radians(ang + 180)
        p.ell(X(-20 + 14 * math.cos(a) * -1), Y(-30 + 14 * math.sin(a)), R(8), R(6), sh(col))
    p.ell(X(0), Y(-24), R(22), R(18), sh((252, 250, 245)), OL)
    p.ell(X(-4), Y(-22), R(11), R(7), sh((235, 232, 225)))
    p.circ(X(19 + pk * 0.4), Y(-46 + pk), R(10), sh((252, 250, 245)), OL)
    for dx in (-5, 0, 5): p.circ(X(19 + dx + pk * 0.4), Y(-57 + pk), R(4), sh((225, 50, 50)))
    p.poly([(X(28 + pk * 0.4), Y(-47 + pk)), (X(37 + pk * 0.4), Y(-44 + pk)), (X(28 + pk * 0.4), Y(-42 + pk))], sh((250, 190, 40)), OL)
    p.circ(X(23 + pk * 0.4), Y(-49 + pk), R(2), (15, 15, 15))


def pig(p, x, y, k, t, ph=0):
    X = lambda d: x + d * k; Y = lambda d: y + d * k; R = lambda r: r * k
    sw = math.sin(t * 8 + ph)
    pink = sh((255, 175, 190))
    for i, lx in enumerate((-18, -8, 12, 22)):
        o = sw * 2.5 * (1 if i % 2 == 0 else -1)
        p.rect(X(lx - 3.5 + o), Y(-16), X(lx + 3.5 + o), Y(0), sh((240, 150, 170)), out=OL, w=1)
    p.arc(X(-32), Y(-34), R(6), 90, 330, sh((240, 140, 160)), 2 * k)
    p.ell(X(0), Y(-30), R(32), R(21), pink, OL)
    p.circ(X(32), Y(-34), R(15), pink, OL)
    p.poly([(X(24), Y(-46)), (X(30), Y(-58)), (X(35), Y(-47))], sh((240, 140, 160)), OL)
    p.ell(X(44), Y(-31), R(8), R(6.5), sh((255, 150, 170)), OL, 1)
    p.circ(X(42), Y(-31), R(1.6), sh((150, 60, 80))); p.circ(X(47), Y(-31), R(1.6), sh((150, 60, 80)))
    p.circ(X(35), Y(-39), R(2.4), (15, 15, 15))


def bunny(p, x, y, k, t, ph=0):
    X = lambda d: x + d * k; Y = lambda d: y + d * k; R = lambda r: r * k
    hop = abs(math.sin(t * 5 + ph)) * 6
    Y0 = Y(-hop)
    p.circ(X(-18), Y0 - 22 * k, R(7), sh((255, 255, 255)), (210, 210, 215), 1)
    p.ell(X(0), Y0 - 18 * k, R(19), R(15), sh((252, 252, 252)), (210, 210, 215))
    p.ell(X(18), Y0 - 38 * k, R(12), R(11), sh((252, 252, 252)), (210, 210, 215))
    for dx in (13, 22):
        p.ell(X(dx), Y0 - 62 * k, R(4.5), R(14), sh((252, 252, 252)), (210, 210, 215), 1)
        p.ell(X(dx), Y0 - 62 * k, R(2), R(10), sh((255, 175, 195)))
    p.circ(X(24), Y0 - 40 * k, R(2.2), (15, 15, 15)); p.circ(X(29), Y0 - 36 * k, R(2), sh((255, 140, 170)))


def apple(p, x, y, k, t, ph=0):
    p.circ(x, y - 18 * k, 17 * k, (225, 40, 45), (150, 20, 25)); p.circ(x - 6 * k, y - 24 * k, 4 * k, (255, 150, 150))
    p.line([(x, y - 34 * k), (x + 3 * k, y - 44 * k)], (100, 60, 30), 2.5 * k)
    p.ell(x + 10 * k, y - 42 * k, 8 * k, 4 * k, (70, 170, 70), (30, 110, 40), 1)


def sunflower(p, x, y, k, t, ph=0):
    p.line([(x, y), (x + 1, y - 34 * k)], (60, 150, 60), 3 * k)
    p.ell(x + 8 * k, y - 14 * k, 9 * k, 4 * k, (70, 170, 70))
    cx, cy = x, y - 46 * k
    for i in range(12):
        a = i * math.pi / 6 + t * 0.4
        p.ell(cx + 15 * k * math.cos(a), cy + 15 * k * math.sin(a), 8 * k, 4.5 * k, (255, 210, 40), (220, 160, 20), 1)
    p.circ(cx, cy, 10 * k, (110, 65, 30), (70, 40, 20), 1)


BALLOONS = [(230, 60, 70), (60, 140, 240), (250, 200, 40), (80, 190, 90), (190, 90, 220), (250, 140, 40)]


def balloon(p, x, y, k, t, ph=0):
    c = BALLOONS[int(ph) % len(BALLOONS)]
    sway = math.sin(t * 2 + ph) * 4 * k
    top = y - 48 * k
    p.line([(x + sway, y - 28 * k), (x + sway * 0.4, y - 14 * k), (x, y)], (120, 120, 120), 1.5)
    p.ell(x + sway, top, 15 * k, 19 * k, c, tuple(int(v * 0.6) for v in c))
    p.ell(x + sway - 5 * k, top - 6 * k, 3 * k, 5 * k, lc(c, (255, 255, 255), 0.6))
    p.poly([(x + sway - 3 * k, y - 27 * k), (x + sway + 3 * k, y - 27 * k), (x + sway, y - 31 * k)], c)


def star(p, x, y, k, t, ph=0):
    pts = []
    for i in range(10):
        r = (21 if i % 2 == 0 else 9) * k
        a = -math.pi / 2 + i * math.pi / 5 + math.sin(t * 2 + ph) * 0.15
        pts.append((x + r * math.cos(a), y - 22 * k + r * math.sin(a)))
    p.poly(pts, (255, 215, 50), (220, 150, 20))


ANIMALS = {"cow": cow, "sheep": sheep, "duck": duck, "chicken": chicken, "pig": pig, "bunny": bunny}
ITEMS = dict(ANIMALS, apple=apple, sunflower=sunflower, balloon=balloon, star=star)
ACTOR_X = {"cow": 520, "sheep": 640, "duck": 750, "chicken": 590, "pig": 700, "bunny": 810}


def wheel(p, cx, cy, r, ang):
    p.circ(cx, cy, r, (32, 32, 38), (10, 10, 14), 2)
    for i in range(14):
        a = ang + i * math.pi * 2 / 14
        p.circ(cx + r * 0.88 * math.cos(a), cy + r * 0.88 * math.sin(a), r * 0.09, (70, 70, 78))
    p.circ(cx, cy, r * 0.6, (250, 200, 45), (190, 140, 20), 2)
    for i in range(6):
        a = ang + i * math.pi / 3
        p.line([(cx, cy), (cx + r * 0.55 * math.cos(a), cy + r * 0.55 * math.sin(a))], (200, 150, 30), 2)
    p.circ(cx, cy, r * 0.17, (140, 140, 150), (80, 80, 90), 1.5)


def tractor(p, x, y, t, talk, blink, night):
    y -= abs(math.sin(t * 7)) * 2.5
    for i in range(6):
        ph = (t * 0.8 + i / 6) % 1
        p.circ(x + 51 - ph * 80, y - 150 - ph * 55, 5 + ph * 15, lc((240, 240, 240), (175, 180, 195), ph))
    ang = t * 140 / 52
    blue, dblue, lblue = (40, 120, 238), (22, 80, 175), (90, 160, 250)
    p.rect(x + 44, y - 168, x + 58, y - 112, (125, 130, 140), r=3, out=(70, 75, 85))
    p.rect(x + 40, y - 172, x + 62, y - 164, (90, 95, 105), r=3)
    wheel(p, x + 82, y - 31, 31, ang * 1.67)
    p.rect(x - 75, y - 78, x + 112, y - 44, dblue, r=6, out=(15, 55, 130))
    p.rect(x + 0, y - 118, x + 118, y - 56, blue, r=14, out=dblue, w=2)
    p.rect(x + 8, y - 112, x + 112, y - 100, lblue, r=6)
    for i in range(4): p.line([(x + 108 - i * 0, y - 92 + i * 7), (x + 117, y - 92 + i * 7)], (200, 225, 255), 2)
    p.circ(x + 112, y - 100, 8 if not night else 12, (255, 240, 130) if not night else (255, 250, 190), (190, 150, 30), 1.5)
    wheel(p, x - 55, y - 54, 54, ang)
    p.rect(x - 86, y - 180, x - 2, y - 160, dblue, r=8, out=(15, 55, 130))
    p.rect(x - 80, y - 172, x - 8, y - 66, blue, r=12, out=dblue, w=2)
    p.rect(x - 70, y - 158, x - 18, y - 92, (175, 228, 255), r=9, out=dblue, w=2)
    p.line([(x - 66, y - 150), (x - 52, y - 164)], (255, 255, 255), 2)
    ey = y - 128
    for ex in (x - 55, x - 33):
        p.ell(ex, ey, 11, 12 * (0.12 if blink else 1), (255, 255, 255), (60, 60, 80), 1.2)
        if not blink: p.circ(ex + 3, ey + 1, 5, (20, 25, 45)); p.circ(ex + 4.5, ey - 1, 1.6, (255, 255, 255))
    mx, my = x + 56, y - 80
    if talk > 0:
        o = (0.5 + 0.5 * math.sin(t * 17)) * 8 * talk + 2
        p.ell(mx, my + 2, 18, o, (120, 20, 40), (60, 10, 20), 1.5)
        p.ell(mx, my + 2 + o * 0.45, 9, o * 0.45, (240, 100, 120))
    else:
        p.arc(mx, my - 4, 18, 20, 160, (60, 15, 25), 3)
    p.circ(x + 28, y - 84, 5, (255, 140, 150)); p.circ(x + 86, y - 84, 5, (255, 140, 150))


# ---------------- scenery ----------------
SKY_KEYS = [(0.0, (110, 140, 215), (255, 185, 140)), (0.25, (75, 165, 250), (185, 228, 255)),
            (0.6, (85, 165, 245), (255, 232, 185)), (0.8, (90, 85, 165), (255, 150, 100)),
            (1.0, (12, 18, 58), (48, 58, 115))]
_r = random.Random(7)
STARS = [(_r.uniform(0, W), _r.uniform(0, 200), _r.uniform(0, 6.3)) for _ in range(50)]
FLOW = [(_r.uniform(0, W + 40), _r.uniform(0, 1), _r.choice([(255, 90, 120), (255, 220, 60), (255, 255, 255), (170, 110, 240)])) for _ in range(34)]
MFLOW = [(_r.uniform(0, W + 40), _r.uniform(278, 330), _r.choice([(255, 255, 255), (255, 220, 60), (255, 130, 160)])) for _ in range(40)]
CLOUDS = [(100, 70, 1.0, 9), (380, 40, 1.3, 6), (640, 95, 0.9, 11), (860, 55, 1.1, 7)]


def sky_cols(v):
    for (a, ta, ba), (b, tb, bb) in zip(SKY_KEYS, SKY_KEYS[1:]):
        if v <= b:
            u = (v - a) / (b - a)
            return lc(ta, tb, u), lc(ba, bb, u)
    return SKY_KEYS[-1][1], SKY_KEYS[-1][2]


def ser(key, t):
    pts = SER[key]
    if t <= pts[0][0]: return pts[0][1]
    for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
        if t <= t1: return lerp(v0, v1, smooth((t - t0) / max(1e-6, t1 - t0)))
    return pts[-1][1]


def active(t):
    i = bisect.bisect_right(STARTS, t) - 1
    if i < 0 or t >= TL["lines"][i]["slot1"]: return -1
    return i


def fit_text(txt, maxw, size):
    while size > 14 and font(size).getlength(txt) / S > maxw: size -= 2
    return size


def stext(p, cx, cy, txt, size, fill, stroke=(40, 40, 90), sw=3):
    f = font(size)
    p.d.text((cx * S, cy * S), txt, font=f, fill=fill, anchor="mm", stroke_width=int(sw * S), stroke_fill=stroke)


def caption(p, ln, t):
    words = ln["text"].split(" ")
    tot = sum(len(w) for w in words)
    cur = clamp((t - ln["t0"]) / max(0.2, ln["t1"] - ln["t0"]))
    size = 26
    rows = [words]
    if font(size).getlength(ln["text"]) / S > 780:
        h = len(words) // 2 + len(words) % 2
        rows = [words[:h], words[h:]]
        size = 22
    bh = 16 + len(rows) * (size + 4)
    p.rect(26, 472 - bh, W - 26, 470, (24, 36, 92), r=16, out=(255, 255, 255), w=2.5)
    acc = 0
    ytop = 472 - bh + 8 + size / 2
    for ri, row in enumerate(rows):
        full = " ".join(row)
        wd = font(size).getlength(full) / S
        x = W / 2 - wd / 2
        for w in row:
            col = (255, 226, 80) if (acc + len(w) / 2) / tot <= cur + 0.02 else (255, 255, 255)
            ww = font(size).getlength(w + " ") / S
            p.d.text(((x + ww / 2 - font(size).getlength(" ") / S / 2) * S, (ytop + ri * (size + 4)) * S), w, font=font(size), fill=col, anchor="mm")
            x += ww
            acc += len(w)


def frame(i):
    global NF
    t = i / FPS
    img = Image.new("RGB", (W * S, H * S))
    p = P(img)
    v = ser("sky", t)
    NF = clamp((v - 0.7) / 0.3)
    top, bot = sky_cols(v)
    n = 30
    for j in range(n):
        p.rect(0, j * 10, W, j * 10 + 11, lc(top, bot, j / (n - 1)))
    # sun / moon / stars
    if v < 0.95:
        u = v / 0.92
        sx, sy = lerp(110, 740, u), 215 - math.sin(math.pi * clamp(u)) * 150
        for r, c in ((46, lc(bot, (255, 240, 170), 0.35)), (36, lc(bot, (255, 240, 170), 0.6))): p.circ(sx, sy, r, c)
        for q in range(12):
            a = q * math.pi / 6 + t * 0.5
            p.line([(sx + 34 * math.cos(a), sy + 34 * math.sin(a)), (sx + 46 * math.cos(a), sy + 46 * math.sin(a))], (255, 225, 90), 3)
        p.circ(sx, sy, 27, (255, 232, 100), (255, 190, 50), 2)
    ms = smooth((v - 0.72) / 0.15)
    if ms > 0:
        p.circ(710, 70, 26 * ms, (245, 243, 215)); p.circ(722, 63, 22 * ms, sky_cols(v)[0])
        for sx, sy, ph in STARS:
            if sy < 180: p.circ(sx, sy, (1.5 + math.sin(t * 3 + ph)) * ms, (255, 255, 230))
    rain = ser("rain", t)
    if rain > 0.02:
        for q, c in enumerate([(235, 60, 60), (250, 150, 40), (250, 225, 60), (90, 200, 90), (70, 150, 240), (130, 90, 220)]):
            p.arc(430, 300, (215 - q * 9) * smooth(rain), 180, 360, sh(c), 9)
    for cx0, cy, k, sp in CLOUDS:
        cx = (cx0 - t * sp) % (W + 300) - 150
        c = lc((255, 255, 255), (95, 100, 150), NF * 0.8)
        for dx, dy, r in ((0, 0, 22), (26, -6, 18), (-26, -4, 16), (10, -15, 16)): p.circ(cx + dx * k, cy + dy * k, r * k, c)
    # hills
    off = t * 6
    pts = [(x, 222 + 18 * math.sin((x + off) * 0.011) + 10 * math.sin((x + off) * 0.027 + 1)) for x in range(0, W + 16, 16)]
    p.poly(pts + [(W, 300), (0, 300)], sh((110, 175, 120)))
    off = t * 18
    pts = [(x, 252 + 9 * math.sin((x + off) * 0.02) + 6 * math.sin((x + off) * 0.05 + 2)) for x in range(0, W + 16, 16)]
    p.poly(pts + [(W, 300), (0, 300)], sh((78, 175, 88)))
    for wx in (0, 200, 410, 620, 790):
        tx = (wx - t * 18) % 960 - 60
        ty = 252 + 9 * math.sin((tx + off) * 0.02) + 6 * math.sin((tx + off) * 0.05 + 2)
        p.rect(tx - 3, ty - 18, tx + 3, ty + 4, sh((110, 70, 40)))
        p.circ(tx, ty - 30, 17, sh((50, 150, 70))); p.circ(tx - 9, ty - 22, 12, sh((60, 165, 80)))
    p.rect(0, 268, W, 345, sh((98, 192, 86)))
    for fx, fy, c in MFLOW:
        x = (fx - t * 40) % (W + 40) - 20
        p.circ(x, fy, 2.2, sh(c))
    fa = ser("field", t)
    if fa > 0.02:
        y0 = 345 - fa * 77
        p.rect(0, y0, W, 345, sh((130, 88, 50)))
        for r in range(8):
            yy = y0 + 6 + r * 10
            if yy < 342: p.rect(0, yy, W, yy + 3, sh((98, 64, 36)))
        for q in range(26):
            x = (q * 38 - t * 40) % (W + 40) - 20
            yy = 280 + (q * 7) % 55
            if yy > y0 + 4:
                g = clamp((t * 0.5 + q * 0.13) % 1 * 2)
                p.poly([(x - 4, yy), (x, yy - 9 * g), (x + 4, yy)], sh((70, 190, 70)))
    # actors
    ai = active(t)
    L = TL["lines"][ai] if ai >= 0 else None
    prevp = TL["lines"][ai - 1]["props"] if ai > 0 else []
    curp = L["props"] if L else []
    el = (t - L["slot0"]) if L else 0.0
    for kind in ANIMALS:
        incur, inprev = kind in curp, kind in prevp
        if incur and inprev: x = ACTOR_X[kind]
        elif incur: x = lerp(-120, ACTOR_X[kind], smooth(el / 1.2))
        elif inprev and el < 1.2: x = lerp(ACTOR_X[kind], 980, smooth(el / 1.2))
        else: continue
        jump = abs(math.sin(t * 6 + ACTOR_X[kind])) * (7 if (L and L.get("chorus")) else 2)
        ANIMALS[kind](p, x, 326 - jump, 0.95, t, ACTOR_X[kind] * 0.01)
    # road
    p.rect(0, 335, W, 400, sh((205, 180, 125)))
    p.rect(0, 335, W, 341, sh((170, 145, 95))); p.rect(0, 394, W, 400, sh((170, 145, 95)))
    for q in range(-1, 11):
        x = q * 90 - (t * 140) % 90
        p.rect(x, 366, x + 44, 371, sh((250, 245, 225)))
    # tractor
    tx = 300.0
    if t < TL["lead"]: tx = lerp(-190, 300, smooth(t / (TL["lead"] * 0.85)))
    end0 = TL["duration"] - 2.6
    if t > end0: tx = lerp(300, W + 260, smooth((t - end0) / 2.2))
    talk = 1.0 if any(l.get("mouth") and l["t0"] <= t <= l["t1"] for l in TL["lines"]) else 0.0
    tractor(p, tx, 392, t, talk, (t % 3.3) < 0.13, NF > 0.3)
    # foreground grass + flowers
    gp = [(0, 480)]
    for q in range(-2, 31):
        x = q * 32 - (t * 200) % 32
        gp += [(x, 404), (x + 10, 396), (x + 16, 404)]
    p.poly(gp + [(W, 480)], sh((62, 158, 66)))
    p.rect(0, 410, W, 480, sh((62, 158, 66)))
    for fx, fr, c in FLOW:
        x = (fx - t * 200) % (W + 40) - 20
        y = 420 + fr * 52
        p.line([(x, y), (x, y + 12)], sh((40, 120, 50)), 2); p.circ(x, y, 4, sh(c)); p.circ(x, y, 1.5, (255, 200, 40))
    # count panel
    c = L.get("count") if L else None
    pa = ser("panel", t)
    if pa > 0.01 and VARIANT is not None and TL.get("has_count"):
        oy = -(1 - smooth(pa)) * 230
        p.rect(118, 12 + oy, 742, 202 + oy, (150, 100, 55), r=18, out=(95, 60, 30), w=3)
        p.rect(126, 20 + oy, 734, 194 + oy, (255, 246, 218), r=14)
        if c:
            g0 = GSTART.get(L["group"], L["slot0"])
            nn = c["n"]
            cols = nn if nn <= 5 else (nn + 1) // 2
            rows = [list(range(0, min(nn, cols))), list(range(cols, nn))]
            shown = 0
            for ri, row in enumerate(rows):
                if not row: continue
                kk = 1.15 if nn <= 5 else 0.74
                base = 150 if nn <= 5 else (100 if ri == 0 else 178)
                span = 520.0 / cols
                for ci, idx in enumerate(row):
                    tp = g0 + 0.35 + idx * 0.42
                    s = bounce_in((t - tp) / 0.55)
                    if s > 0:
                        shown += 1
                        ITEMS[c["kind"]](p, 150 + span * (ci + 0.5) + oy * 0, base + oy, kk * s, t, idx)
            if shown:
                bx, by = 690, 106 + oy
                p.circ(bx, by, 40, (255, 120, 60), (180, 60, 20), 3)
                stext(p, bx, by + 2, str(shown), 54 if shown < 10 else 44, (255, 255, 255), (150, 50, 20), 2)
    # chorus notes
    if rain > 0.5:
        for q in range(6):
            nx = 330 + q * 90 + math.sin(t * 2 + q) * 12
            ny = 250 - ((t * 36 + q * 41) % 150)
            col = [(235, 60, 90), (60, 140, 240), (250, 180, 30), (90, 190, 90), (190, 90, 220), (250, 120, 40)][q]
            p.ell(nx, ny, 7, 5, col); p.line([(nx + 6, ny), (nx + 6, ny - 22)], col, 2.2); p.line([(nx + 6, ny - 22), (nx + 15, ny - 15)], col, 2.2)
    # title / bye
    if t < TL["lead"] + 0.5:
        yy = 100 + math.sin(t * 3) * 4 - (smooth((t - TL["lead"] + 0.4) / 0.9) * 200)
        sz = fit_text(TL["title"], 780, 62)
        stext(p, W / 2, yy, TL["title"], sz, (255, 232, 80), (30, 60, 150), 4)
        stext(p, W / 2, yy + 52, TL["subtitle"], 26, (255, 255, 255), (30, 60, 150), 3)
    if t > TL["duration"] - 4.2:
        a = smooth((t - (TL["duration"] - 4.2)) / 0.8)
        stext(p, W / 2, 110 - (1 - a) * 160, TL["bye"], fit_text(TL["bye"], 780, 58), (255, 232, 80), (30, 60, 150), 4)
    if VARIANT == "lyrics" and L and L["slot0"] <= t < L["slot1"]:
        caption(p, L, t)
    return img.reduce(S).tobytes()


def setup(name, variant):
    global TL, VARIANT, SER, STARTS, GSTART
    TL = json.load(open("out/%s_timeline.json" % name))
    VARIANT = variant
    ls = TL["lines"]
    STARTS = [l["slot0"] for l in ls]
    TL["has_count"] = any(l.get("count") for l in ls)
    for l in ls:
        if l.get("group"): GSTART.setdefault(l["group"], l["slot0"])
    D = TL["duration"]
    for key in ("sky", "rain", "field"):
        pts = [(0.0, float(ls[0].get(key, 0)))]
        pts += [((l["slot0"] + l["slot1"]) / 2, float(l.get(key, 0))) for l in ls]
        pts.append((D, float(ls[-1].get(key, 0))))
        SER[key] = pts
    pp = [(0.0, 0.0)]
    for l in ls:
        pp.append((l["slot0"] + 0.05, 1.0 if l.get("count") else 0.0))
        pp.append((l["slot0"] + 0.6, 1.0 if l.get("count") else 0.0))
    SER["panel"] = pp + [(D, 0.0)]


def main():
    cmd = sys.argv[1]
    if cmd == "snap":
        setup(sys.argv[2], "lyrics")
        for s in sys.argv[3:]:
            i = int(float(s) * FPS)
            Image.frombytes("RGB", (W, H), frame(i)).save("out/snap_%s.png" % s)
        return
    name, variant = cmd, sys.argv[2]
    setup(name, variant)
    total = int(TL["duration"] * FPS)
    lim = os.environ.get("LIMIT_SEC")
    if lim: total = min(total, int(float(lim) * FPS))
    outp = "out/%s_%s.mp4" % (name, variant)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H),
                           "-r", str(FPS), "-i", "-", "-i", "out/%s.wav" % name, "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", outp],
                          stdin=subprocess.PIPE)
    with Pool(os.cpu_count() or 2) as pool:
        for n, fr in enumerate(pool.imap(frame, range(total), chunksize=8)):
            ff.stdin.write(fr)
            if n % 480 == 0: print("frame %d/%d" % (n, total), flush=True)
    ff.stdin.close()
    ff.wait()
    print("wrote", outp, flush=True)


if __name__ == "__main__":
    main()
