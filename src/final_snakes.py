import numpy as np, cv2
W, H = 1920, 1072
TAU = 2 * np.pi

def catmull(pts, n=60):
    P = np.array(pts, np.float64)
    P = np.vstack([P[0] * 2 - P[1], P, P[-1] * 2 - P[-2]])
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for u in np.linspace(0, 1, n, endpoint=False):
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3))
    out.append(P[-2])
    return np.array(out)

class Snake:
    def __init__(self, pts, t0, t1, length, width, amp, lam, nstr, seed):
        self.c = catmull(pts)
        seg = np.linalg.norm(np.diff(self.c, axis=0), axis=1)
        self.s = np.concatenate([[0], np.cumsum(seg)])
        self.t0, self.t1, self.len, self.w, self.amp, self.lam = t0, t1, length, width, amp, lam
        self.v = (self.s[-1] - 0) / (t1 - t0)          # head travels full path
        r = np.random.default_rng(seed)
        self.str = [(r.uniform(-0.5, 0.5), r.uniform(0, TAU), r.random() < 0.3) for _ in range(nstr)]
        self.tipph = r.uniform(0, TAU, nstr)

    def pos(self, s):
        x = np.interp(s, self.s, self.c[:, 0]); y = np.interp(s, self.s, self.c[:, 1])
        dx = np.interp(s + 2, self.s, self.c[:, 0]) - np.interp(s - 2, self.s, self.c[:, 0])
        dy = np.interp(s + 2, self.s, self.c[:, 1]) - np.interp(s - 2, self.s, self.c[:, 1])
        n = np.hypot(dx, dy) + 1e-9
        return x, y, -dy / n, dx / n          # point + normal

    def state(self, t):
        if not (self.t0 <= t <= self.t1):
            return None
        return (t - self.t0) * self.v

SNAKES = [
    # foreground, right -> left
    Snake([(2150, 1010), (1700, 1030), (1250, 1000), (800, 1040), (350, 1010), (-350, 1030)], 1.5, 23.0, 460, 62, 30, 270, 14, 1),
    # midground, from the left, curving toward the viewer and out the bottom
    Snake([(-300, 870), (150, 885), (480, 930), (700, 1010), (820, 1160)], 9.0, 25.0, 340, 46, 22, 210, 12, 2),
    # from the bottom edge, curving out to the right behind the pile's foot
    Snake([(1450, 1170), (1560, 1050), (1760, 990), (2000, 975), (2250, 985)], 14.0, 28.5, 380, 52, 26, 230, 13, 3),
]

def persp(y):
    return np.clip(0.55 + 0.45 * (y - 850) / 220, 0.5, 1.15)

SH = 8   # subpixel shift bits for cv2 drawing
def P(pts):
    return [np.round(pts * (1 << SH)).astype(np.int32)]

def draw_snakes(f, t):
    dark = np.zeros((H, W), np.float32); hi = np.zeros((H, W), np.float32)
    fib = np.zeros((H, W), np.float32); glow = np.zeros((H, W), np.float32)
    shadow = np.zeros((H, W), np.float32); body = np.zeros((H, W), np.float32)
    act = []
    for sn in SNAKES:
        sh = sn.state(t)
        if sh is None:
            continue
        nb = 90
        ss = sh - np.linspace(0, sn.len, nb)          # head -> tail
        x, y, nx, ny = sn.pos(np.clip(ss, 0, sn.s[-1]))
        u = np.linspace(0, 1, nb)                      # 0 head, 1 tail
        sc = persp(y)
        taper_amp = np.clip(u * 4, 0, 1) * (1 - 0.4 * u)
        lat = sn.amp * sc * taper_amp * np.sin(TAU * ss / sn.lam)
        cx, cy = x + nx * lat, y + ny * lat
        width = sn.w * sc * (0.35 + 0.65 * np.clip(u * 6, 0, 1)) * (1 - 0.75 * u ** 1.5)
        valid = ss > 0
        if valid.sum() < 3:
            continue
        act.append((sn, float(cx[0])))
        # shadow
        sp = np.stack([cx[valid] + 3 * sc[valid], cy[valid] + 5 * sc[valid]], 1)
        cv2.polylines(shadow, P(sp), False, 1.0, max(2, int(sn.w * 0.8 * sc.mean())), cv2.LINE_AA, SH)
        # body mass (tube)
        for i in range(0, nb, 1):
            if valid[i]:
                cv2.circle(body, (int(cx[i] * 4), int(cy[i] * 4)), int(max(1, width[i] * 0.42) * 4), 1.0, -1, cv2.LINE_AA, shift=2)
        # strands (braided)
        for j, (o, ph, isfib) in enumerate(sn.str):
            twist = np.cos(ss * 0.045 + ph)
            spread = np.where(u < 0.06, 1 + (0.06 - u) * 14, 1.0)   # fan out at the head
            off = o * width * twist * spread
            px, py = cx + nx * off, cy + ny * off
            pts = np.stack([px[valid], py[valid]], 1)
            th = max(1, int(round(2.6 * sc.mean())))
            if isfib:
                cv2.polylines(fib, P(pts), False, 0.55, th, cv2.LINE_AA, SH)
            else:
                cv2.polylines(dark, P(pts), False, 1.0, th + 1, cv2.LINE_AA, SH)
                cv2.polylines(hi, P(pts - [0, 0.8]), False, 0.5, 1, cv2.LINE_AA, SH)
            # glowing fiber tip at the head
            if valid[0]:
                a = 0.6 + 0.4 * np.sin(t * 6 + sn.tipph[j])
                cv2.circle(glow, (int(px[0] * 4), int(py[0] * 4)), int(2.6 * sc[0] * 4), float(a), -1, cv2.LINE_AA, shift=2)
            # light pulses running tail -> head
            for k in range(2):
                q = 1 - ((t * 0.55 + j * 0.19 + k * 0.5) % 1.0)
                i = int(q * (nb - 1))
                if valid[i]:
                    cv2.circle(glow, (int(px[i] * 4), int(py[i] * 4)), int(1.4 * sc[i] * 4), 0.7, -1, cv2.LINE_AA, shift=2)
    if not act:
        return f, act
    shadow = cv2.GaussianBlur(shadow, (0, 0), 4)[..., None]
    f = f * (1 - 0.38 * shadow)
    body = cv2.GaussianBlur(body, (0, 0), 1.2)[..., None]
    f = f * (1 - 0.8 * body) + body * 0.8 * np.array([0.10, 0.09, 0.08], np.float32)
    dark = dark[..., None]; f = f * (1 - 0.85 * dark) + dark * 0.85 * np.array([0.07, 0.07, 0.07], np.float32)
    f = f + hi[..., None] * (0.62 - f) * 0.8
    blue = np.array([1.0, 0.75, 0.35], np.float32)
    f = f + fib[..., None] * (blue * 0.55 - f * 0.5)
    g = cv2.GaussianBlur(glow, (0, 0), 1.0) * 1.3 + cv2.GaussianBlur(glow, (0, 0), 5) * 2.0 + cv2.GaussianBlur(fib, (0, 0), 3) * 0.25
    f = f + g[..., None] * blue
    return f, act
