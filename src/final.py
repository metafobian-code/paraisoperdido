import numpy as np, cv2, subprocess, sys, json
from PIL import Image, ImageDraw, ImageFont
import animate as A   # 8 s periodic base effects: LEDs, phone light, serpent, holo-city flicker, dust
from final_snakes import draw_snakes, SNAKES

W, H, FPS = A.W, A.H, A.FPS
TOTAL = 32.0
NF = int(TOTAL * FPS)
T2 = TOTAL
TAU = 2 * np.pi

# =====================================================================
#  FOG  (tileable value noise, seamless drift via crossfade)
# =====================================================================
def tile_noise(gh, gw, seed):
    g = np.random.default_rng(seed).random((gh, gw)).astype(np.float32)
    big = cv2.resize(np.tile(g, (1, 3)), (3 * W, H), interpolation=cv2.INTER_CUBIC)
    return big[:, W:2 * W]
fogN = tile_noise(7, 18, 1) * 0.65 + tile_noise(14, 40, 2) * 0.35
fogN = np.clip((fogN - fogN.min()) / (fogN.max() - fogN.min()), 0, 1) ** 1.4
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
fog_band = np.exp(-((yy - 640) / 120) ** 2) * 1.0 + np.exp(-((yy - 900) / 160) ** 2) * 0.35
fig = np.exp(-(((xx - 1250) / 380) ** 2 + ((yy - 640) / 330) ** 2))   # figure/pile area -> thinner fog
fog_band = fog_band * (1 - 0.55 * fig)
FOG_V = 22.0
def fog(f, t):
    a = t / T2
    n1 = np.roll(fogN, int(FOG_V * t), axis=1)
    n2 = np.roll(fogN, int(FOG_V * (t - T2)), axis=1)
    n = n1 * (1 - a) + n2 * a
    al = (0.26 * fog_band * n)[..., None]
    return f * (1 - al) + al * np.array([0.80, 0.79, 0.77], np.float32)

# =====================================================================
#  MONITORS (static, rolling bar, text fragments)
# =====================================================================
SCREENS = [(1160, 600, 1224, 660), (1106, 702, 1168, 774), (1252, 668, 1318, 742)]
scr_masks = []
for (x0, y0, x1, y1) in SCREENS:
    m = np.zeros((H, W), np.float32)
    cv2.rectangle(m, (x0 + 2, y0 + 2), (x1 - 2, y1 - 2), 1, -1)
    m = cv2.GaussianBlur(m, (0, 0), 1.5)
    scr_masks.append((m, cv2.GaussianBlur(m, (0, 0), 14)))
CRT = np.array([0.95, 0.92, 0.80], np.float32)   # BGR cold white-blue

def screen_on(i, t):
    if i == 0:
        return 0.75 + 0.25 * np.sin(TAU * 5 * t / T2) ** 2
    if i == 1:   # turns on at 6 s, off at 30.5 s
        if 6.0 <= t < 6.15 or 6.3 <= t < 6.4:
            return 1.4
        return 1.0 if 6.4 <= t < 30.5 else 0.0
    return 0.9

def screen_text(i, t):
    if i == 1 and 9 <= t < 30:
        return "666" if int(t * 2) % 7 else "6 6 6"
    if i == 2:
        seq = ["SOY", "YO", "", "INFIERNO", "", "SOY YO", ""]
        return seq[int(t / 1.6) % len(seq)]
    return ""

def monitors(f, t, k):
    rng = np.random.default_rng(k % NF + 5000)
    for i, ((x0, y0, x1, y1), (m, mg)) in enumerate(zip(SCREENS, scr_masks)):
        on = screen_on(i, t)
        if on <= 0:
            continue
        cw, ch = x1 - x0, y1 - y0
        noise = rng.random((ch // 2 + 1, cw // 2 + 1)).astype(np.float32)
        c = cv2.resize(noise, (cw, ch), interpolation=cv2.INTER_NEAREST) * 0.55 + 0.15
        c *= (0.85 + 0.15 * (np.arange(ch)[:, None] % 3 != 0))                  # scanlines
        bar = ((t * 0.6 + i * 0.3) % 1.0) * ch
        c += 0.35 * np.exp(-((np.arange(ch)[:, None] - bar) / 5) ** 2)           # rolling bar
        txt = screen_text(i, t)
        if txt:
            tl = np.zeros((ch, cw), np.uint8)
            scale = 0.9
            while cv2.getTextSize(txt, cv2.FONT_HERSHEY_SIMPLEX, scale, 2)[0][0] > cw - 14:
                scale -= 0.05
            th_ = 2 if scale > 0.5 else 1
            (tw, th), _ = cv2.getTextSize(txt, cv2.FONT_HERSHEY_SIMPLEX, scale, th_)
            jx = int(rng.integers(-2, 3)) if rng.random() < 0.2 else 0
            cv2.putText(tl, txt, ((cw - tw) // 2 + jx, (ch + th) // 2), cv2.FONT_HERSHEY_SIMPLEX, scale, 255, th_, cv2.LINE_AA)
            c = c * 0.55 + tl.astype(np.float32) / 255 * 1.0
        flick = 0.85 + 0.15 * rng.random()
        c = np.clip(c * flick * min(on, 1.4), 0, 1.6)
        full = np.zeros((H, W), np.float32)
        full[y0:y1, x0:x1] = c
        a = (m * 0.7 * min(on, 1.0))[..., None]
        f = f * (1 - a) + a * (full[..., None] * CRT)
        f = f + (mg * 0.09 * on * flick)[..., None] * CRT
    return f

# =====================================================================
#  SPIRE WARNING LIGHTS, DRONES, SATELLITE
# =====================================================================
SPIRES = [(111, 571, 0.0), (453, 634, 0.7), (740, 568, 1.3)]
def point_glow(layer, x, y, a, r=1.6):
    cv2.circle(layer, (int(x * 4), int(y * 4)), int(r * 4), float(a), -1, cv2.LINE_AA, shift=2)

def sky_lights(f, t):
    red = np.zeros((H, W), np.float32)
    white = np.zeros((H, W), np.float32)
    dark = np.zeros((H, W), np.float32)
    for x, y, ph in SPIRES:
        u = (t + ph) % 2.0
        a = 1.0 if u < 0.45 else max(0, 1 - (u - 0.45) * 4)
        point_glow(red, x, y, a, 2.0)
    for j, (yb, ph) in enumerate([(505, 0.0), (470, 8.0)]):   # drones: period 16 s
        u = ((t + ph) % 16.0) / 16.0
        x = 140 + u * 700 if j == 0 else 860 - u * 640
        y = yb + 6 * np.sin(TAU * u * 3)
        fade = min(1, u * 8, (1 - u) * 8)
        point_glow(dark, x, y, 0.8 * fade, 2.2)
        point_glow(dark, x - 5, y, 0.6 * fade, 1.2); point_glow(dark, x + 5, y, 0.6 * fade, 1.2)
        if (t * 1.5 + j * 0.3) % 1.0 < 0.18:
            point_glow(red, x - 5, y + 1, fade, 1.4)
        if (t * 1.1 + 0.5 + j * 0.2) % 1.0 < 0.08:
            point_glow(white, x + 5, y + 1, fade, 1.4)
    u = (t % 16.0) / 16.0                                       # satellite, top-right sky
    sx, sy = 1260 + u * 640, 22 + u * 18
    point_glow(white, sx, sy, 0.55 * min(1, u * 6, (1 - u) * 6), 1.0)
    f = f * (1 - cv2.GaussianBlur(dark, (0, 0), 0.7)[..., None] * 0.7)
    rg = cv2.GaussianBlur(red, (0, 0), 1.2) + cv2.GaussianBlur(red, (0, 0), 6) * 1.6
    wg = cv2.GaussianBlur(white, (0, 0), 0.8) + cv2.GaussianBlur(white, (0, 0), 4) * 0.8
    f = f + rg[..., None] * np.array([0.2, 0.2, 1.0], np.float32) + wg[..., None] * np.array([1, 1, 1], np.float32)
    return f

# =====================================================================
#  EYES
# =====================================================================
EYES = [(1015, 349, 5, 2), (997, 353, 3, 2)]
eye_core = np.zeros((H, W), np.float32)
for x, y, rx, ry in EYES:
    cv2.ellipse(eye_core, (x, y), (rx, ry), -8, 0, 360, 1, -1, cv2.LINE_AA)
eye_glow = cv2.GaussianBlur(eye_core, (0, 0), 3) * 2.0 + cv2.GaussianBlur(eye_core, (0, 0), 10) * 3.0
eye_spill = cv2.GaussianBlur(eye_core, (0, 0), 35) * 25
EYE_ON, EYE_FULL, EYE_DIM, EYE_OFF = None, None, 27.8, 29.3
def eye_level(t):
    global EYE_ON, EYE_FULL
    if t < EYE_ON or t >= EYE_OFF:
        return 0.0
    if t < EYE_FULL:
        u = (t - EYE_ON) / (EYE_FULL - EYE_ON)
        return u ** 2 * (1.0 if int(t * 24) % 5 else 0.6)   # flickering ignition
    if t < EYE_DIM:
        return 0.88 + 0.12 * np.sin(TAU * t / 2.0)
    return (1 - (t - EYE_DIM) / (EYE_OFF - EYE_DIM)) * 0.88
def eyes(f, t):
    e = eye_level(t)
    if e <= 0:
        return f
    redc = np.array([0.12, 0.15, 1.0], np.float32)
    f = f * (1 - (eye_core * e * 0.9)[..., None]) + (eye_core * e)[..., None] * np.array([0.6, 0.7, 1.0], np.float32)
    return f + ((eye_glow * 0.8 + eye_spill * 0.12) * e)[..., None] * redc

# =====================================================================
#  EMBERS and ASH (periodic in 32 s)
# =====================================================================
rng0 = np.random.default_rng(11)
EMB_L = T2 / 8
embers = [dict(x=rng0.uniform(860, 1640), y=rng0.uniform(640, 900), vy=rng0.uniform(-60, -25),
               ph=rng0.uniform(0, EMB_L), wf=rng0.uniform(1.5, 3.5), wa=rng0.uniform(4, 12),
               a=rng0.uniform(0.5, 1.0), fp=rng0.uniform(0, TAU)) for _ in range(64)]
def embers_fx(f, t):
    layer = np.zeros((H, W), np.float32)
    for e in embers:
        lt = (t + e['ph']) % EMB_L
        u = lt / EMB_L
        a = np.sin(np.pi * u) ** 1.5 * e['a'] * (0.65 + 0.35 * np.sin(TAU * 4 * u + e['fp']))
        x = e['x'] + e['wa'] * np.sin(e['wf'] * lt + e['fp'])
        y = e['y'] + e['vy'] * lt
        point_glow(layer, x, y, a, 1.7)
    g = cv2.GaussianBlur(layer, (0, 0), 0.8) * 1.8 + cv2.GaussianBlur(layer, (0, 0), 5) * 3.5
    return f + g[..., None] * np.array([0.10, 0.45, 1.0], np.float32)

ash = []
for _ in range(240):
    m = int(rng0.integers(1, 3))
    ash.append(dict(x=rng0.uniform(0, W), y=rng0.uniform(0, H + 30), m=m,
                    j=int(rng0.integers(2, 6)), A=rng0.uniform(6, 22), ph=rng0.uniform(0, TAU),
                    r=rng0.uniform(0.7, 1.4) * (1.35 if m == 2 else 1.0),
                    a=rng0.uniform(0.25, 0.6), light=rng0.random() < 0.6))
def ash_fx(f, t):
    Ll = np.zeros((H, W), np.float32); Ld = np.zeros((H, W), np.float32)
    for p in ash:
        y = (p['y'] + p['m'] * (H + 30) * t / T2) % (H + 30) - 15
        x = (p['x'] + p['A'] * np.sin(TAU * p['j'] * t / T2 + p['ph'])) % W
        point_glow(Ll if p['light'] else Ld, x, y, p['a'], p['r'])
    Ll = cv2.GaussianBlur(Ll, (0, 0), 0.7)[..., None]; Ld = cv2.GaussianBlur(Ld, (0, 0), 0.7)[..., None]
    f = f + Ll * (0.88 - f)
    return f + Ld * (0.12 - f)

# =====================================================================
#  HOLOGRAM:  EN typing -> glitch translate -> ES decode
# =====================================================================
PX, PY, PW, PH = 80, 70, 980, 450
CX0, CY0, CX1, CY1 = PX - 50, PY - 50, PX + PW + 50, PY + PH + 50
CW, CH = CX1 - CX0, CY1 - CY0
s = W / 2752
VX0, VY0, VX1, VY1 = round(CX0 * s), round(CY0 * s), round(CX1 * s), round(CY1 * s)
VW, VH = VX1 - VX0, VY1 - VY0
ox, oy = PX - CX0, PY - CY0
CYAN = np.array([255, 215, 110], np.float32) / 255
GLASS = np.array([0.17, 0.09, 0.02], np.float32)
FD = 'fonts/'
F_Q = ImageFont.truetype(FD + 'InterDisplay-Regular.otf', 46)
F_A = ImageFont.truetype(FD + 'InterDisplay-Italic.otf', 30)
F_H = ImageFont.truetype('fonts/DejaVuSansMono.ttf', 20)

EN = ["Which way I fly is Hell; myself am Hell;", "And in the lowest deep a lower deep",
      "Still threat’ning to devour me opens wide,", "To which the Hell I suffer seems a Heav’n."]
EN_A = "— John Milton, Paradise Lost (IV, 75–78)"
ES = ["Todos los caminos me llevan al infierno.", "Pero ¡si el infierno soy yo!",
      "¡Si por profundo que sea su abismo,", "tengo dentro de mí otro más horrible!"]
ES_A = "— John Milton, El paraíso perdido"

def make_segs(lines, auth):
    out, ty = [], oy + 98
    for ln in lines:
        out.append((ln, F_Q, ox + 58, ty, 255)); ty += 64
    out.append((auth, F_A, ox + PW - 58 - F_A.getlength(auth), ty + 18, 215))
    return out
SEG_EN, SEG_ES = make_segs(EN, EN_A), make_segs(ES, ES_A)

# typing schedule (EN)
ev_en, t = [], 1.4
for si, (txt, *_r) in enumerate(SEG_EN):
    if si == 4:
        t += 0.5
    for ch in txt:
        ev_en.append(t)
        t += (0.03 if si == 4 else 0.041) + (0.22 if ch in '.,;!' else 0) + np.random.default_rng(len(ev_en)).uniform(-0.012, 0.015)
    t += 0.35
EN_END = ev_en[-1]
TR_START = EN_END + 1.8
TR_END = TR_START + 0.9
DEC_START, DEC_DUR = TR_END + 0.1, 2.8
DEC_END = DEC_START + DEC_DUR + 0.5
FADE_START, FADE_END = 29.3, 30.3
n_es = sum(len(sg[0]) for sg in SEG_ES)
rr = np.random.default_rng(77)
dec_times = [DEC_START + DEC_DUR * i / n_es + rr.uniform(0, 0.45) for i in range(n_es)]
SCR = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789#$%&@*<>/\\|=+?¡!"

EYE_ON, EYE_FULL = DEC_END + 0.2, DEC_END + 1.6
glitch_frames = set()
gr = np.random.default_rng(5)
for k in range(NF):
    tt = k / FPS
    if 1.4 < tt < FADE_START and not (TR_START - 0.2 < tt < DEC_END) and gr.random() < 0.02:
        glitch_frames.add(k)

# static layers
glass = Image.new('L', (CW, CH), 0)
ImageDraw.Draw(glass).rounded_rectangle([ox, oy, ox + PW, oy + PH], radius=18, fill=150)
glass = np.array(glass, np.float32) / 255
cyy = np.arange(CH)[:, None]
glass *= (0.82 + 0.18 * np.sin(cyy * np.pi / 2.0) ** 2) * np.clip(1.15 - (cyy - oy) / PH * 0.5, 0.6, 1.15)
outer = cv2.GaussianBlur(glass, (0, 0), 30)
hud = Image.new('L', (CW, CH), 0)
d = ImageDraw.Draw(hud)
d.rounded_rectangle([ox, oy, ox + PW, oy + PH], radius=18, outline=170, width=2)
for cx, cy, a_, b_ in [(ox - 10, oy - 10, 1, 1), (ox + PW + 10, oy - 10, -1, 1), (ox - 10, oy + PH + 10, 1, -1), (ox + PW + 10, oy + PH + 10, -1, -1)]:
    d.line([(cx, cy + b_ * 46), (cx, cy), (cx + a_ * 46, cy)], fill=255, width=4)
d.line([(ox + 30, oy + 62), (ox + PW - 30, oy + 62)], fill=140, width=1)
d.text((ox + 32, oy + 26), "ARCHIVO_666 // PARADISE LOST · 1667", font=F_H, fill=230)
fy = oy + PH - 42
d.line([(ox + 30, fy), (ox + PW - 30, fy)], fill=120, width=1)
for i in range(41):
    x = ox + 30 + i * (PW - 60) / 40
    d.line([(x, fy), (x, fy + (10 if i % 5 == 0 else 5))], fill=120, width=1)
d.text((ox + PW - 32, fy + 14), "LAT 0°00' INFERNUM", font=F_H, fill=170, anchor='ra')
d.line([(ox + 36, oy + 104), (ox + 36, oy + 98 + 64 * 4 - 10)], fill=230, width=3)
hud = np.array(hud, np.float32) / 255

def dyn_layer(t, k):
    """text + status + footer + cursor  -> (sharp_text, sharp_misc)"""
    im = Image.new('L', (CW, CH), 0); dd = ImageDraw.Draw(im)
    mi = Image.new('L', (CW, CH), 0); dm = ImageDraw.Draw(mi)
    rng = np.random.default_rng(k + 31)
    cur = None
    if t < TR_START + 0.5:                    # English typing / shown
        n = int(np.searchsorted(ev_en, t, side='right'))
        left = n
        for txt, font, x, y, br in SEG_EN:
            part = txt[:max(0, left)]
            if part:
                dd.text((x, y), part, font=font, fill=br)
            if left <= len(txt):
                cur = (x + font.getlength(part) + 5, y, font.size); break
            left -= len(txt)
        if cur is None:
            txt, font, x, y, br = SEG_EN[-1]; cur = (x + font.getlength(txt) + 5, y, font.size)
        lang = "EN"
        status = ("ESCRIBIENDO" + "." * (int(t * 3) % 4)) if 1.4 <= t <= EN_END + 0.25 else "TRANSMITIENDO"
        typing = 1.4 <= t <= EN_END + 0.25
        if t >= TR_START:
            status = "TRADUCIENDO" + "." * (int(t * 3) % 4); cur = None
    else:                                     # Spanish decode
        lang = "EN→ES" if t < DEC_END else "ES"
        status = ("TRADUCIENDO" + "." * (int(t * 3) % 4)) if t < DEC_END else "TRANSMITIENDO"
        typing = False
        gi = 0
        if t >= DEC_END - 0.3:
            for txt, font, x, y, br in SEG_ES:
                dd.text((x, y), txt, font=font, fill=br)
            gi = 10 ** 9
        for txt, font, x, y, br in (SEG_ES if gi == 0 else []):
            for ci, ch in enumerate(txt):
                td = dec_times[gi]; gi += 1
                if ch == ' ' or t < td - 0.6:
                    continue
                cx = x + font.getlength(txt[:ci])
                if t >= td:
                    dd.text((cx, y), ch, font=font, fill=br)
                else:
                    dd.text((cx, y), SCR[int(rng.integers(len(SCR)))], font=font, fill=int(br * 0.55))
        if t >= DEC_END - 0.3:
            txt, font, x, y, br = SEG_ES[-1]; cur = (x + font.getlength(txt) + 5, y, font.size)
    x0 = ox + PW - 32 - F_H.getlength("X" * 14)
    dm.text((x0, oy + 26), status.ljust(14), font=F_H, fill=230)
    if (t * 2) % 2 < 1.3:
        dm.text((x0 - 30, oy + 26), "●", font=F_H, fill=230)
    dm.text((ox + 32, fy + 14), f"SIGNAL 98.6% · IDIOMA: {lang}", font=F_H, fill=170)
    if cur is not None and t >= 1.2 and (typing or (t % 1.0) < 0.55):
        x, y, fs = cur
        dm.rectangle([x, y + fs * 0.12, x + fs * 0.42, y + fs * 1.12], fill=235)
    return np.array(im, np.float32) / 255, np.array(mi, np.float32) / 255

def holo_state(t, k):
    rng = np.random.default_rng(k + 999)
    if t < 0.3 or t >= FADE_END:
        return 0, 0, 0
    if t < 1.2:
        u = (t - 0.3) / 0.9
        on = 1.0 if rng.random() < 0.35 + 0.65 * u else 0.15
        return u * on, u * on, 0.6 * (1 - u)
    if TR_START <= t < TR_END:                # heavy translate glitch
        on = 0.35 if rng.random() < 0.3 else 1.0
        return 1, on, 1.3
    if t < FADE_START:
        g = 0.55 if k in glitch_frames else 0
        return 1, 0.94 + 0.06 * np.sin(t * 23) * np.sin(t * 7), g
    u = (t - FADE_START) / (FADE_END - FADE_START)
    on = 1.0 if rng.random() > u * 0.8 else 0.2
    return (1 - u) * on, (1 - u) * on, 0.5 + u

def down(a):
    return cv2.resize(a, (VW, VH), interpolation=cv2.INTER_AREA)

def hologram(f, t, k):
    alpha, inten, glitch = holo_state(t, k)
    if alpha <= 0.001:
        return f
    txt, misc = dyn_layer(t, k)
    if TR_START <= t < TR_END:                # EN text tearing apart
        u = (t - TR_START) / (TR_END - TR_START)
        txt = txt * (1 - u) * (np.random.default_rng(k).random() > 0.25)
    sharp = np.maximum(np.maximum(hud, txt), misc)
    if t < 1.6:
        yb = oy + (t - 0.3) / 1.3 * PH
        sharp = np.maximum(sharp, np.exp(-((cyy - yb) / 6.0) ** 2) * (glass > 0.05) * 0.8)
    sv = down(sharp)
    glow = cv2.GaussianBlur(sv, (0, 0), 7); glow2 = cv2.GaussianBlur(sv, (0, 0), 2)
    gl = down(glass) * alpha
    emit = (sv * 0.95 + glow2 * 0.6 + glow * 0.55 + down(outer) * 0.18 * alpha) * inten
    core = down(txt) * 0.35 * inten
    reg = f[VY0:VY1, VX0:VX1]
    reg = reg * (1 - gl[..., None] * 0.72) + gl[..., None] * 0.72 * GLASS + gl[..., None] * 0.10 * CYAN
    reg = 1 - (1 - np.clip(reg, 0, 1)) * (1 - np.clip(emit[..., None] * CYAN, 0, 1))
    reg[..., 2] = np.clip(reg[..., 2] + np.roll(sv, 2, axis=1) * 0.2 * inten, 0, 1)
    reg[..., 0] = np.clip(reg[..., 0] + np.roll(sv, -2, axis=1) * 0.12 * inten, 0, 1)
    reg = np.clip(reg + core[..., None], 0, 1)
    if glitch > 0:
        rng = np.random.default_rng(k)
        for _ in range(int(2 + glitch * 6)):
            y = int(rng.uniform(0, VH - 8)); h = int(rng.uniform(2, 9))
            reg[y:y + h] = np.roll(reg[y:y + h], int(rng.uniform(-14, 14) * glitch), axis=1)
    f[VY0:VY1, VX0:VX1] = reg
    return f

# =====================================================================
#  POST: chromatic aberration, vignette, grain
# =====================================================================
cxm, cym = (W - 1) / 2, (H - 1) / 2
def scale_map(sc):
    return ((xx - cxm) / sc + cxm).astype(np.float32), ((yy - cym) / sc + cym).astype(np.float32)
MAP_R, MAP_B = scale_map(1.0022), scale_map(0.9978)
rr2 = ((xx - cxm) / cxm) ** 2 + ((yy - cym) / cym) ** 2
VIG = (1 - 0.30 * np.clip(rr2 / 2, 0, 1) ** 1.1)[..., None].astype(np.float32)
def post(f, k):
    f = np.clip(f, 0, 1)
    f[..., 2] = cv2.remap(f[..., 2], *MAP_R, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    f[..., 0] = cv2.remap(f[..., 0], *MAP_B, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    f = f * VIG
    g = np.random.default_rng(k % NF + 12345).standard_normal((H // 2, W // 2)).astype(np.float32)
    g = cv2.resize(g, (W, H), interpolation=cv2.INTER_LINEAR)
    lum = f.mean(-1, keepdims=True)
    f = f + g[..., None] * 0.028 * (0.4 + lum * (1 - lum) * 2.4)
    return np.clip(f, 0, 1)

def render(k):
    t = k / FPS
    f = A.frame(k % A.N).astype(np.float32) / 255
    f = fog(f, t)
    f = monitors(f, t, k)
    f = sky_lights(f, t)
    f, _ = draw_snakes(f, t)
    f = embers_fx(f, t)
    f = hologram(f, t, k)
    f = ash_fx(f, t)
    f = post(f, k)
    return (f * 255 + 0.5).astype(np.uint8)

def events():
    return dict(en_chars=[float(x) for x in ev_en], dec_times=[float(x) for x in dec_times],
                tr_start=TR_START, tr_end=TR_END, dec_end=DEC_END, fade=(FADE_START, FADE_END),
                glitch=[k / FPS for k in sorted(glitch_frames)], eyes=(EYE_ON, EYE_FULL, EYE_DIM, EYE_OFF),
                mon2=(6.0, 30.5), total=TOTAL, fps=FPS)

if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'preview':
        for tt in map(float, sys.argv[2:]):
            cv2.imwrite(f'build/preview_{tt:.1f}.png', render(int(tt * FPS)))
    elif mode == 'events':
        json.dump(events(), open('build/events.json', 'w'))
        acts = []
        for tt in np.arange(0, TOTAL, 0.02):
            row = []
            for sn in SNAKES:
                sh = sn.state(tt)
                if sh is None: row.append([0, 0]); continue
                x, y, _, _ = sn.pos(np.clip(sh, 0, sn.s[-1]))
                vis = 1.0 if -100 < x < W + 100 and y < H + 60 else 0.0
                row.append([vis, float(x) / W])
            acts.append(row)
        json.dump(acts, open('build/snakes.json', 'w'))
        print('EN_END', EN_END, 'TR', TR_START, 'DEC_END', DEC_END)
    elif mode == 'chunk':
        a, b, out = int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
        p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24',
                              '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast',
                              '-crf', '18', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
        for k in range(a, b):
            p.stdin.write(render(k).tobytes())
        p.stdin.close(); p.wait(); print('chunk done', out)
