from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
import numpy as np, sys

SRC = 'build/clean_full.png'
OUT = sys.argv[1] if len(sys.argv) > 1 else 'output/diablo_holograma.png'
base = Image.open(SRC).convert('RGB')
W, H = base.size

# Panel geometry (full-res px) - floating in the sky, left of the figure
PX, PY, PW, PH = 80, 70, 980, 450
CYAN = (110, 215, 255)

F_QUOTE = ImageFont.truetype('fonts/InterDisplay-Regular.otf', 46)
F_HUD = ImageFont.truetype('fonts/DejaVuSansMono.ttf', 20)
F_AUTH = ImageFont.truetype('fonts/InterDisplay-Italic.otf', 30)

lines = [
    "Todos los caminos me llevan al infierno.",
    "Pero ¡si el infierno soy yo!",
    "¡Si por profundo que sea su abismo,",
    "tengo dentro de mí otro más horrible!",
]
author = "— John Milton, El paraíso perdido"

# ---------- panel background (translucent fill + scanlines + gradient)
fill = Image.new('L', (W, H), 0)
d = ImageDraw.Draw(fill)
d.rounded_rectangle([PX, PY, PX + PW, PY + PH], radius=18, fill=150)
arr = np.array(fill, np.float32) / 255
yy = np.arange(H)[:, None]
scan = 0.82 + 0.18 * (np.sin(yy * np.pi / 2.0) ** 2)          # fine scanlines
vgrad = np.clip(1.15 - (yy - PY) / PH * 0.5, 0.6, 1.15)          # brighter at top
arr = arr * scan * vgrad
fill_a = arr

# ---------- line art (border, brackets, HUD details) and text on separate layers
lines_l = Image.new('L', (W, H), 0)
dl = ImageDraw.Draw(lines_l)
dl.rounded_rectangle([PX, PY, PX + PW, PY + PH], radius=18, outline=170, width=2)
L = 46
for cx, cy, sx, sy in [(PX - 10, PY - 10, 1, 1), (PX + PW + 10, PY - 10, -1, 1),
                       (PX - 10, PY + PH + 10, 1, -1), (PX + PW + 10, PY + PH + 10, -1, -1)]:
    dl.line([(cx, cy + sy * L), (cx, cy), (cx + sx * L, cy)], fill=255, width=4)
# header bar
dl.line([(PX + 30, PY + 62), (PX + PW - 30, PY + 62)], fill=140, width=1)
dl.text((PX + 32, PY + 26), "ARCHIVO_666 // PARADISE LOST · 1667", font=F_HUD, fill=230)
dl.text((PX + PW - 32, PY + 26), "● TRANSMITIENDO", font=F_HUD, fill=230, anchor='ra')
# footer bar with ticks
fy = PY + PH - 42
dl.line([(PX + 30, fy), (PX + PW - 30, fy)], fill=120, width=1)
for i in range(0, 41):
    x = PX + 30 + i * (PW - 60) / 40
    dl.line([(x, fy), (x, fy + (10 if i % 5 == 0 else 5))], fill=120, width=1)
dl.text((PX + 32, fy + 14), "SIGNAL 98.6%", font=F_HUD, fill=170)
dl.text((PX + PW - 32, fy + 14), "LAT 0°00' INFERNUM", font=F_HUD, fill=170, anchor='ra')

text_l = Image.new('L', (W, H), 0)
dt = ImageDraw.Draw(text_l)
ty = PY + 98
for ln in lines:
    dt.text((PX + 58, ty), ln, font=F_QUOTE, fill=255)
    ty += 64
dt.text((PX + PW - 58, ty + 18), author, font=F_AUTH, fill=215, anchor='ra')
# accent bar beside quote
dl.line([(PX + 36, PY + 104), (PX + 36, PY + 98 + 64 * 4 - 10)], fill=230, width=3)

# ---------- compose hologram light (additive), with glow + chromatic aberration
def L2(img):
    return np.array(img, np.float32) / 255

sharp = np.maximum(L2(lines_l), L2(text_l))
glow = L2(Image.fromarray((sharp * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(10)))
glow2 = L2(Image.fromarray((sharp * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3)))
outer = L2(Image.fromarray((fill_a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(30)))

col = np.array(CYAN, np.float32) / 255
b = np.array(base, np.float32) / 255

# darken/tint panel region for legibility (glass)
glass = fill_a[..., None]
b = b * (1 - glass * 0.72) + glass * 0.72 * np.array([0.02, 0.09, 0.17])
b = b + glass * 0.10 * col

# light emission
emit = (sharp * 0.95 + glow2 * 0.6 + glow * 0.55 + outer * 0.18)[..., None] * col
b = 1 - (1 - b) * (1 - np.clip(emit, 0, 1))  # screen blend

# chromatic fringe: shifted red and blue copies of the sharp layer
shiftR = np.roll(sharp, 3, axis=1) * 0.35
shiftB = np.roll(sharp, -3, axis=1) * 0.25
b[..., 0] = np.clip(b[..., 0] + shiftR * 0.6, 0, 1)
b[..., 2] = np.clip(b[..., 2] + shiftB * 0.4, 0, 1)
# white-hot core on text
b = np.clip(b + (L2(text_l) * 0.35)[..., None], 0, 1)

# subtle glitch slices
rng = np.random.default_rng(3)
img = (b * 255).astype(np.uint8)
for y in (PY + 70, PY + PH - 30):
    h = int(rng.uniform(3, 7)); dx = int(rng.choice([-8, -5, 6, 9]))
    img[y:y + h, PX:PX + PW] = np.roll(img[y:y + h, PX:PX + PW], dx, axis=1)

Image.fromarray(img).save(OUT)
print('ok', OUT)
