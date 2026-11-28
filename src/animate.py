import numpy as np, cv2, subprocess, sys

SRC = 'assets/diablo_qwen.png'
W, H = 1920, 1072
FPS, SECS = 24, 8
N = FPS * SECS
OUT = sys.argv[1] if len(sys.argv) > 1 else 'output/diablo_base_loop.mp4'
PREVIEW = '--preview' in sys.argv

full = cv2.imread(SRC)  # BGR 2752x1536

# ---- 1) Remove fake signature: copy clean engraving texture from the same rows to the right
y0, y1, x0, x1 = 1435, 1515, 25, 215
shift = 230
patch = full[y0:y1, x0 + shift:x1 + shift].copy()
m = np.zeros((y1 - y0, x1 - x0), np.float32)
m[8:-8, 8:-8] = 1
m = cv2.GaussianBlur(m, (0, 0), 5)[..., None]
full[y0:y1, x0:x1] = (patch * m + full[y0:y1, x0:x1] * (1 - m)).astype(np.uint8)
cv2.imwrite('build/clean_full.png', full)

sx = W / full.shape[1]
base8 = cv2.resize(full, (W, H), interpolation=cv2.INTER_AREA)
base = base8.astype(np.float32) / 255.0
B, G, R = base[..., 0], base[..., 1], base[..., 2]
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
T = SECS
rng = np.random.default_rng(7)

def S(v):  # scale full-res coord
    return int(v * sx)

def box(xa, ya, xb, yb):
    k = np.zeros((H, W), np.float32)
    k[S(ya):S(yb), S(xa):S(xb)] = 1
    return k

# ---- 2) Red LEDs
redcore = ((R > 0.6) & (R - G > 0.25) & (R - B > 0.25)).astype(np.uint8)
n, lab, st, cen = cv2.connectedComponentsWithStats(redcore)
leds = []
for i in range(1, n):
    if st[i, 4] < 4:
        continue
    core = (lab == i).astype(np.float32)
    core = cv2.dilate(core, np.ones((3, 3), np.uint8))
    glow = cv2.GaussianBlur(core, (0, 0), 9) * 3.0 + cv2.GaussianBlur(core, (0, 0), 3) * 1.2
    leds.append((core, np.clip(glow, 0, 1.5), rng.uniform(0, 2 * np.pi)))

# ---- 3) Phone / face blue light
blueness = np.clip((B - R) * 3.0, 0, 1)
phone_m = cv2.GaussianBlur(blueness * box(1250, 420, 1760, 760), (0, 0), 6)
screen = cv2.GaussianBlur(blueness * box(1300, 590, 1420, 760) * (B > 0.7), (0, 0), 2)

# ---- 4) Fiber-optic serpent
snake_m = np.clip((B - R) * 4.0, 0, 1) * box(950, 1180, 2250, 1530)
snake_m = cv2.GaussianBlur(snake_m, (0, 0), 1.0)
tips = ((B > 0.8) & (B - R > 0.2)).astype(np.float32) * box(950, 1180, 2250, 1530)
ty, tx = np.nonzero(tips)
sel = rng.choice(len(ty), size=min(70, len(ty)), replace=False)
sparks = [(tx[i], ty[i], rng.uniform(0, 2 * np.pi), rng.integers(1, 4)) for i in sel]
blue_col = np.array([1.0, 0.75, 0.35], np.float32)  # BGR: light electric blue

# ---- 5) Holograms
holo_m = np.clip((B - R) * 6.0, 0, 1) * (base.mean(-1) > 0.45) * box(120, 420, 1300, 1060)
holo_m = cv2.GaussianBlur(holo_m, (0, 0), 2.5)

# ---- 6) Dust particles (periodic lifetimes)
NP = 140
LIFE = T / 2
dust = []
for _ in range(NP):
    dust.append(dict(
        x=rng.uniform(0, W), y=rng.uniform(H * 0.35, H * 0.98),
        vx=rng.uniform(8, 22), vy=rng.uniform(-5, 2),
        ph=rng.uniform(0, LIFE), a=rng.uniform(0.15, 0.45), r=rng.uniform(0.6, 1.6)))

def frame(k):
    t = k / FPS
    w = 2 * np.pi / T  # base angular freq (loop-safe: integer multiples only)
    f = base.copy()

    # LEDs: slow pulse, period 4 s
    for core, glow, ph in leds:
        p = 0.5 + 0.5 * np.sin(2 * w * t + ph)
        f -= (core * (1 - p) * 0.45)[..., None] * f
        f += (glow * p * 0.55)[..., None] * np.array([0.25, 0.25, 1.0], np.float32)

    # Phone light: gentle flicker + small "scroll" pulses
    fl = (1 + 0.05 * np.sin(5 * w * t) + 0.03 * np.sin(13 * w * t + 1.3)
          + 0.06 * max(0, np.sin(3 * w * t)) ** 12)
    f *= (1 + (fl - 1) * 2.0 * phone_m)[..., None]
    f += (screen * 0.12 * (0.5 + 0.5 * np.sin(7 * w * t)))[..., None] * blue_col

    # Serpent: light pulses travelling along the cables (right -> left, toward the head)
    phase = (xx * 0.012 + yy * 0.004) + 3 * w * t
    wave = np.maximum(0, np.sin(phase)) ** 10
    f += (snake_m * wave * 0.45)[..., None] * blue_col
    sp = np.zeros((H, W), np.float32)
    for x, y, ph, fr in sparks:
        a = max(0, np.sin(fr * w * t + ph)) ** 6
        if a > 0.02:
            cv2.circle(sp, (int(x), int(y)), 2, float(a), -1, cv2.LINE_AA)
    sp = cv2.GaussianBlur(sp, (0, 0), 2.0) * 2.5
    f += sp[..., None] * blue_col

    # Holograms: faint flicker + rare glitch
    hf = 1 + 0.10 * np.sin(11 * w * t) * np.sin(4 * w * t + 0.7)
    glitch = (k % N) in (40, 41, 117, 118, 119, 170)
    if glitch:
        hf *= 0.6
    f *= (1 + (hf - 1) * holo_m)[..., None]
    if glitch:
        band = (np.abs(yy - (300 + (k * 37) % 400)) < 25).astype(np.float32)
        hm = holo_m * band
        shifted = np.roll(f, 6, axis=1)
        f = f * (1 - hm[..., None]) + shifted * hm[..., None] * np.array([1.15, 1.05, 0.9], np.float32)

    # Dust
    layer = np.zeros((H, W), np.float32)
    for d in dust:
        lt = (t + d['ph']) % LIFE
        a = np.sin(np.pi * lt / LIFE) ** 2 * d['a']
        x = (d['x'] + d['vx'] * lt) % W
        y = d['y'] + d['vy'] * lt + 2 * np.sin(lt * 1.7 + d['ph'])
        cv2.circle(layer, (int(x * 4), int(y * 4)), max(1, int(d['r'] * 4)), a, -1, cv2.LINE_AA, shift=2)
    layer = cv2.GaussianBlur(layer, (0, 0), 0.8)
    f = f + layer[..., None] * (0.85 - f)

    return (np.clip(f, 0, 1) * 255).astype(np.uint8)

if __name__ == '__main__' and PREVIEW:
    for k in (0, 48, 118):
        cv2.imwrite(f'build/prev_{k}.png', frame(k))
    sys.exit()

if __name__ == '__main__':
  p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24',
                        '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                        '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18',
                        '-pix_fmt', 'yuv420p', '-movflags', '+faststart', OUT], stdin=subprocess.PIPE)
  for k in range(N):
      p.stdin.write(frame(k).tobytes())
  p.stdin.close(); p.wait()
  print('done', OUT)
