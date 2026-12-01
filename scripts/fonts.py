"""Fetches the type into fonts/ (gitignored): Archivo and JetBrains Mono (the vanniworks.com
type), plus the older Plus Jakarta Sans, Geist and Geist Mono, all OFL from github.com/google/fonts, and cuts the static weights the 3D
text needs (three.js reads static outlines only).

run: python scripts/fonts.py   (needs fonttools)
"""
import os
import urllib.request

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = os.path.join(ROOT, "fonts")
BASE = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
FILES = {
    "PlusJakartaSans.ttf": "plusjakartasans/PlusJakartaSans%5Bwght%5D.ttf",
    "Geist.ttf": "geist/Geist%5Bwght%5D.ttf",
    "GeistMono.ttf": "geistmono/GeistMono%5Bwght%5D.ttf",
    "Archivo.ttf": "archivo/Archivo%5Bwdth,wght%5D.ttf",
    "JetBrainsMono.ttf": "jetbrainsmono/JetBrainsMono%5Bwght%5D.ttf",
}

os.makedirs(FONTS, exist_ok=True)
for name, path in FILES.items():
    dst = os.path.join(FONTS, name)
    if not os.path.exists(dst):
        urllib.request.urlretrieve(BASE + path, dst)
        print("fetched", name)
for w in (500, 600, 700, 800):
    dst = os.path.join(FONTS, f"PlusJakartaSans-{w}.ttf")
    if not os.path.exists(dst):
        instantiateVariableFont(TTFont(os.path.join(FONTS, "PlusJakartaSans.ttf")), {"wght": w}).save(dst)
        print("cut", os.path.basename(dst))
