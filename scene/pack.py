"""Turn the rendered layers into web images. python pack.py <folder of pngs> <site folder>"""
import json, sys
import numpy as np
from PIL import Image, ImageFilter

src, out = sys.argv[1], sys.argv[2]
layout = {}
for view in ("wide", "tall"):
    s = Image.open(f"{src}/set-{view}.png").convert("RGB")
    W, H = s.size
    s.save(f"{out}/img/set-{view}.webp", quality=84, method=6)
    Image.open(f"{src}/body-{view}.png").save(f"{out}/img/body-{view}.webp", quality=86, alpha_quality=92, method=6)
    layout[view] = {"ratio": round(W / H, 5)}
    for part in ("handL", "handR", "mic"):
        im = Image.open(f"{src}/{part}-{view}.png")
        a = np.array(im)[..., 3] > 3
        ys, xs = np.where(a.any(1))[0], np.where(a.any(0))[0]
        x0, x1, y0, y1 = max(0, xs[0] - 2), min(W, xs[-1] + 3), max(0, ys[0] - 2), min(H, ys[-1] + 3)
        if part == "mic":
            y0 = 0
        im.crop((x0, y0, x1, y1)).save(f"{out}/img/{part}-{view}.webp", quality=88, alpha_quality=95, method=6)
        layout[view][part] = [round(100 * v, 4) for v in (x0 / W, y0 / H, (x1 - x0) / W, (y1 - y0) / H)]
json.dump(layout, open(f"{out}/img/layout.json", "w"))
rng = np.random.default_rng(3)
n = rng.normal(128, 46, (200, 200)).clip(0, 255).astype("uint8")
Image.fromarray(n).save(f"{out}/img/grain.png", optimize=True)
# card stock: pale board with faint fibres
b = rng.normal(0, 1, (480, 480))
f = lambda r: np.array(Image.fromarray(((b - b.min()) / np.ptp(b) * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(r)), float)
t = sum((f(r) - f(r).mean()) / f(r).std() * w for r, w in ((0.6, 1.5), (3, 1.2), (14, 1.1)))
rgb = np.stack([246 + t, 238 + t, 221 + t * 1.15], -1).clip(0, 255).astype("uint8")
Image.fromarray(rgb).save(f"{out}/img/board.jpg", quality=80)
