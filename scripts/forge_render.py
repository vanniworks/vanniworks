"""Renders assets/fire.webp: scripts/forge/forge.html (a raymarched fire on a bed of coals,
the forged-steel V standing in it) is rendered frame by frame in headless Chrome (GPU), then
bloom, film grain and the corner labels are composited here and the loop is encoded as
animated WebP.

usage: python scripts/forge_render.py            # full loop -> assets/fire.webp (FIRE_OUT, FIRE_HUD to change)
       python scripts/forge_render.py preview 30 # one frame (index of 120) -> /tmp-ish png
needs Pillow and fonts/JetBrainsMono.ttf (python scripts/fonts.py)
"""
import base64
import io
import json
import math
import os
import re
import subprocess
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
PAGE = os.path.join(ROOT, "scripts", "forge", "forge.html")
W, H, N, FPS = 1280, 360, 120, 24
ORA, YEL, GRAY, DIMG = (188, 68, 45), (212, 85, 59), (156, 156, 156), (92, 92, 92)


def render(only=None, ss=2):
    q = f"?w={W}&h={H}&n={N}&ss={ss}" + (f"&only={only}" if only is not None else "")
    p = subprocess.run([CHROME, "--headless=new", "--use-angle=metal", "--enable-gpu", "--allow-file-access-from-files",
                        "--virtual-time-budget=600000", "--dump-dom", "file://" + PAGE + q],
                       capture_output=True, text=True, timeout=1800)
    m = re.search(r'<pre id="o">(.*?)</pre>', p.stdout, re.S)
    data = json.loads(m.group(1).replace("&amp;", "&"))
    if data and data[0].startswith("ERROR"):
        raise SystemExit(data[0])
    return [Image.open(io.BytesIO(base64.b64decode(d.split(",", 1)[1]))).convert("RGB") for d in data]


def font(size, wght=500):
    f = ImageFont.truetype(os.path.join(ROOT, "fonts", "JetBrainsMono.ttf"), size)
    try:
        f.set_variation_by_axes([wght])
    except Exception:
        pass
    return f


F_HUD = font(13, 500)
# the four corner labels; FIRE_HUD="tl|tr|bl|br" swaps them (the status repo uses its own)
HUD = os.environ.get("FIRE_HUD", "> exit 0|[ ohrid / skopje, mk ]|built in 0 and 1|vanniworks / forge").split("|")

def overlay(img, i):
    t = i / N
    base = img.copy()
    # bloom: bright pass, wide + tight blur, added back
    bright = base.point(lambda v: max(0, v - 200) * 2)
    glow = ImageChops.add(bright.filter(ImageFilter.GaussianBlur(18)), bright.filter(ImageFilter.GaussianBlur(5)))
    base = ImageChops.add(base, glow.point(lambda v: int(v * 0.3)))
    # film grain (fresh every frame, like film)
    g = Image.effect_noise((W, H), 14).convert("RGB")
    base = ImageChops.add(base, g.point(lambda v: max(0, v - 128) // 6))
    base = ImageChops.subtract(base, g.point(lambda v: max(0, 128 - v) // 6))
    # HUD
    d = ImageDraw.Draw(base)
    tl, tr, bl, br = HUD
    d.text((42, 38), tl, font=F_HUD, fill=GRAY)
    if int(t * N / (FPS / 2)) % 2 == 0:
        w = d.textlength(tl + " ", font=F_HUD)
        d.rectangle([42 + w, 39, 42 + w + 8, 53], fill=ORA)
    d.text((W - 42 - d.textlength(tr, font=F_HUD), 38), tr, font=F_HUD, fill=GRAY)
    d.text((42, H - 54), bl, font=F_HUD, fill=ORA)
    d.text((W - 42 - d.textlength(br, font=F_HUD), H - 54), br, font=F_HUD, fill=DIMG)
    return base


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "preview":
        k = int(sys.argv[2]) if len(sys.argv) > 2 else 30
        out = sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.environ.get("TMPDIR", "/tmp"), f"forge_{k}.png")
        overlay(render(k)[0], k).save(out)
        print(out)
    else:
        # shipped at 1024 wide: still sharp on a phone, and a third less to decode every frame
        ow = int(os.environ.get("OUT_W", 1024))
        frames = [overlay(f, i).resize((ow, round(H * ow / W)), Image.LANCZOS) for i, f in enumerate(render())]
        path = os.environ.get("FIRE_OUT") or os.path.join(ROOT, "assets", "fire.webp")
        frames[0].save(path, save_all=True, append_images=frames[1:], duration=round(1000 / FPS), loop=0,
                       quality=int(os.environ.get("Q", 70)), method=6)
        print(path, f"{os.path.getsize(path) / 1e6:.2f} MB", len(frames), "frames")
