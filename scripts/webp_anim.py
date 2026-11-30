"""Encodes a folder of PNG frames (with alpha) as a looping animated WebP.

usage: python scripts/webp_anim.py FRAMES_DIR OUT.webp FPS [QUALITY] [crop]
  crop: trim to what's drawn (alpha) and write its box to OUT.json
"""
import json
import os
import sys

from PIL import Image, ImageChops

src, out, fps = sys.argv[1], sys.argv[2], float(sys.argv[3])
q = int(sys.argv[4]) if len(sys.argv) > 4 else 72
frames = [Image.open(os.path.join(src, f)).convert("RGBA") for f in sorted(os.listdir(src)) if f.endswith(".png")]
total = len(frames)
if sys.argv[5:] == ["crop"]:
    box = frames[0].getchannel("A").getbbox()
    frames = [f.crop(box) for f in frames]
    with open(os.path.splitext(out)[0] + ".json", "w") as fh:
        json.dump(dict(x=box[0], y=box[1], w=box[2] - box[0], h=box[3] - box[1]), fh)
# merge runs of identical frames into one longer frame: a held frame costs nothing to decode
step = 1000 / fps
uniq, durs = [], []
for f in frames:
    if uniq and ImageChops.difference(uniq[-1], f).getbbox() is None:
        durs[-1] += step
    else:
        uniq.append(f)
        durs.append(step)
if len(uniq) > 1 and ImageChops.difference(uniq[-1], uniq[0]).getbbox() is None:
    durs[0] += durs.pop()  # the loop's tail is its head: fold it in
    uniq.pop()
durs = [round(d) for d in durs]
uniq[0].save(out, save_all=True, append_images=uniq[1:], duration=durs if len(durs) > 1 else durs[0], loop=0,
             quality=q, method=6, kmax=1)  # every frame a keyframe: no patchy blocks in dark gradients
print(f"{os.path.basename(out)}: {len(uniq)} distinct of {total} frames, {os.path.getsize(out) / 1e6:.2f} MB")
