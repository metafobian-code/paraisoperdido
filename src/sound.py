import numpy as np, json, wave

E = json.load(open('build/events.json'))
SR = 48000
T = E['total']
N = int(SR * T)
t = np.arange(N) / SR
rng = np.random.default_rng(3)
L = np.zeros(N); R = np.zeros(N)

def add(sig, start, gain=1.0, pan=0.0):
    """pan -1 left .. +1 right"""
    i = int(start * SR)
    if i >= N:
        return
    sig = sig[:N - i] * gain
    L[i:i + len(sig)] += sig * np.sqrt((1 - pan) / 2)
    R[i:i + len(sig)] += sig * np.sqrt((1 + pan) / 2)

def env(n, a, d):
    x = np.arange(n) / SR
    return np.minimum(1, x / max(a, 1e-4)) * np.exp(-x / d)

def periodic_noise(lo, hi, slope=1.0, seed=0):
    """noise with band-limited spectrum, perfectly periodic over the whole length (loops seamlessly)"""
    sp = np.fft.rfft(np.random.default_rng(seed).standard_normal(N))
    f = np.fft.rfftfreq(N, 1 / SR)
    shape = np.where((f > lo) & (f < hi), 1 / np.maximum(f, 1) ** (slope / 2), 0)
    x = np.fft.irfft(sp * shape, N)
    return x / np.abs(x).max()

def bandnoise(n, lo, hi, seed):
    sp = np.fft.rfft(np.random.default_rng(seed).standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / SR)
    x = np.fft.irfft(sp * ((f > lo) & (f < hi)), n)
    return x / (np.abs(x).max() + 1e-9)

# ---- 1. dark ambient drone (loops seamlessly: all freqs are multiples of 1/32 Hz)
lfo = 0.75 + 0.25 * np.sin(2 * np.pi * t / 8)
drone = (np.sin(2 * np.pi * 55 * t) + 0.8 * np.sin(2 * np.pi * 55.0625 * t)
         + 0.35 * np.sin(2 * np.pi * 82.5 * t + 1) + 0.18 * np.sin(2 * np.pi * 110 * t))
L += 0.16 * drone * lfo; R += 0.16 * drone * (1.5 - lfo)
wind = periodic_noise(60, 900, 1.6, 1)
wind2 = periodic_noise(60, 900, 1.6, 2)
wl = 0.6 + 0.4 * np.sin(2 * np.pi * t / 16) ** 2
L += 0.13 * wind * wl; R += 0.13 * wind2 * (1.2 - wl * 0.5)
hiss = periodic_noise(3000, 12000, 0.0, 3)                     # CRT static bed
L += 0.012 * hiss; R += 0.018 * hiss

# ---- 2. hologram electric hum (follows the panel's on/off state)
fs, fe = E['fade']
hum_env = np.clip((t - 0.3) / 0.9, 0, 1) * np.clip((fe - t) / (fe - fs), 0, 1)
flick = 1 + 0.15 * np.sin(2 * np.pi * 23 * t) * np.sin(2 * np.pi * 7 * t)
hum = sum(np.sin(2 * np.pi * 120 * h * t) / h for h in range(1, 7))
add(hum * hum_env * flick, 0, 0.05, -0.5)

# ---- 3. boot sweep + power down
n = int(0.95 * SR); x = np.arange(n) / SR
f_ = 180 + 1100 * (x / 0.95) ** 2
add(np.sin(2 * np.pi * np.cumsum(f_) / SR) * np.sin(np.pi * x / 0.95) ** 0.5, 0.3, 0.10, -0.5)
add(bandnoise(int(0.06 * SR), 1000, 8000, 9) * env(int(0.06 * SR), 0.001, 0.02), 0.3, 0.25, -0.5)
n = int((fe - fs) * SR); x = np.arange(n) / SR
f_ = 900 * np.exp(-x * 2.5) + 60
add(np.sin(2 * np.pi * np.cumsum(f_) / SR) * (1 - x / x[-1]), fs, 0.10, -0.5)

# ---- 4. keyboard clicks (English typing)
for i, tc in enumerate(E['en_chars']):
    m = int(0.035 * SR)
    r = np.random.default_rng(i)
    click = bandnoise(m, 1500, 6500, 100 + i) * env(m, 0.0005, 0.007)
    tick = np.sin(2 * np.pi * r.uniform(1800, 2800) * np.arange(m) / SR) * env(m, 0.0003, 0.004)
    add(click * 0.7 + tick * 0.4, tc, r.uniform(0.16, 0.24), -0.45 + r.uniform(-0.1, 0.1))

# ---- 5. translation glitch + decode data chatter
ts, te = E['tr_start'], E['tr_end']
n = int((te - ts + 0.2) * SR); x = np.arange(n) / SR
crunch = bandnoise(n, 200, 9000, 55)
crunch = np.round(crunch * 6) / 6                                     # bit-crush
gate = (np.sin(2 * np.pi * 17 * x) > -0.2).astype(float)
sweep = np.sin(2 * np.pi * np.cumsum(1400 * np.exp(-x * 3) + 80) / SR)
add((crunch * 0.6 * gate + sweep * 0.4) * np.sin(np.pi * x / x[-1]) ** 0.4, ts, 0.28, -0.4)
dec = E['dec_times']; d0 = min(dec) - 0.6; d1 = max(dec)
cr = np.random.default_rng(8)
tt = d0
while tt < d1:
    m = int(0.012 * SR)
    add(np.sin(2 * np.pi * cr.uniform(1500, 4500) * np.arange(m) / SR) * env(m, 0.0005, 0.004), tt, 0.07, -0.4)
    tt += cr.uniform(0.018, 0.045)
for i, td in enumerate(dec[::3]):
    m = int(0.02 * SR)
    add(bandnoise(m, 2500, 7000, 300 + i) * env(m, 0.0005, 0.005), td, 0.08, -0.4)

# ---- 6. micro glitches
for i, tg in enumerate(E['glitch']):
    m = int(0.07 * SR)
    g = np.round(bandnoise(m, 300, 8000, 500 + i) * 4) / 4 * env(m, 0.001, 0.03)
    add(g, tg, 0.14, -0.4)

# ---- 7. monitor turning on (CRT thunk) at 6 s, off at 30.5 s
m_on, m_off = E['mon2']
m = int(0.4 * SR); x = np.arange(m) / SR
thunk = np.sin(2 * np.pi * (70 * np.exp(-x * 6) + 40) * x) * env(m, 0.002, 0.12)
add(thunk + bandnoise(m, 2000, 9000, 77) * env(m, 0.001, 0.05) * 0.5, m_on, 0.35, 0.2)
add(bandnoise(int(0.15 * SR), 1500, 8000, 78) * env(int(0.15 * SR), 0.001, 0.04), m_off, 0.2, 0.2)

# ---- 8. cable snakes slithering (rustle + faint electric crackle, panned by position)
acts = np.array(json.load(open('build/snakes.json')))      # [time, snake, (vis, x)] at 50 Hz
ta = np.arange(acts.shape[0]) * 0.02
for j in range(acts.shape[1]):
    vis = np.interp(t, ta, acts[:, j, 0]); xpos = np.interp(t, ta, acts[:, j, 1])
    vis = np.convolve(vis, np.ones(SR // 2) / (SR // 2), 'same')       # smooth fades
    if vis.max() < 0.01:
        continue
    rust = periodic_noise(1800, 7000, 0.5, 40 + j)
    stride = 0.55 + 0.45 * np.sin(2 * np.pi * (0.5 + 0.15 * j) * t) ** 2
    crack = (np.random.default_rng(60 + j).random(N) < 0.0004).astype(float)
    crack = np.convolve(crack, np.exp(-np.arange(200) / 30), 'same') * periodic_noise(3000, 9000, 0, 70 + j)
    sig = (rust * 0.10 * stride + crack * 0.25) * vis
    pan = np.clip(xpos * 2 - 1, -1, 1)
    L += sig * np.sqrt((1 - pan) / 2); R += sig * np.sqrt((1 + pan) / 2)

# ---- master: gentle saturation + normalize
mix = np.stack([L, R], 1)
mix = np.tanh(mix * 1.3) / np.tanh(1.3)
mix = mix / np.abs(mix).max() * 0.89
with wave.open('build/sound.wav', 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((mix * 32767).astype(np.int16).tobytes())
print('ok', mix.shape)
