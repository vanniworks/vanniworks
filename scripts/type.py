"""The README's type: section headers (assets/t-*.svg) and the bio line (assets/bio.svg).
Headlines are Archivo Expanded, the bio and code bits JetBrains Mono (the vanniworks.com type). All type is
converted to paths, so it renders the same inside GitHub's <img>; backgrounds are transparent
and the colours follow the viewer's light or dark scheme.

run: python scripts/type.py   (needs fonttools, and the fonts: python scripts/fonts.py)
"""
import os
import random

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = os.path.join(ROOT, "fonts")
W, H = 1280, 150
BONE, YEL, ORA = "#F5F3F1", "#D4553B", "#BC442D"
RM = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"


def n(v):
    s = f"{v:.1f}"
    s = s[:-2] if s.endswith(".0") else s
    return "0" if s == "-0" else s


class Font:
    def __init__(self, file, wght, **axes):
        f = instantiateVariableFont(TTFont(os.path.join(FONTS, file)), {"wght": wght, **axes})
        self.gs, self.cmap, self.upm, self.hmtx = f.getGlyphSet(), f.getBestCmap(), f["head"].unitsPerEm, f["hmtx"]

    def glyphs(self, text, size, x, y, tracking=0.0, anchor="start"):
        """[(char, path d, x offset, advance)], total width"""
        s = size / self.upm
        names = [self.cmap[ord(c)] for c in text]
        width = sum(self.hmtx[g][0] * s for g in names) + tracking * (len(text) - 1)
        x -= width / 2 if anchor == "middle" else width if anchor == "end" else 0
        out, cx = [], x
        for c, g in zip(text, names):
            pen = SVGPathPen(self.gs, ntos=n)
            self.gs[g].draw(TransformPen(pen, (s, 0, 0, -s, cx, y)))
            adv = self.hmtx[g][0] * s
            out.append((c, pen.getCommands(), cx - x, adv))
            cx += adv + tracking
        return out, width

    def path(self, text, size, x, y, tracking=0.0, anchor="start"):
        gl, w = self.glyphs(text, size, x, y, tracking, anchor)
        return "".join(g[1] for g in gl), w


D8 = Font("Archivo.ttf", 800, wdth=118)  # Archivo Expanded: headlines
JB5 = Font("JetBrainsMono.ttf", 500)
JB4 = Font("JetBrainsMono.ttf", 400)
GM4 = Font("JetBrainsMono.ttf", 400)
GM6 = Font("JetBrainsMono.ttf", 700)


def about():
    lines = ["software engineer and student at finki.", "i build websites, saas products and apps for clients locally and globally."]
    full = " ".join(lines)
    size = 21
    rnd = random.Random(7)
    chars, clips = [], []
    css = [".ch{animation:ch .5s steps(1) both}@keyframes ch{from{opacity:0}to{opacity:1}}",
           ".bn{animation:bn .5s steps(1) both}@keyframes bn{0%{opacity:0}1%{opacity:1}99%{opacity:1}100%{opacity:0}}",
           ".car{animation:blink 1s steps(1) infinite}@keyframes blink{50%{opacity:0}}",
           ".glint{animation:gl 7s ease-in-out 3s infinite}@keyframes gl{0%{transform:translateX(-300px)}40%,100%{transform:translateX(1500px)}}",
           f".b1{{fill:{YEL}}}.b2{{fill:{BONE}}}.dim{{fill:#5c5c5c}}",
           "@media (prefers-color-scheme:light){.b1{fill:#A33B26}.b2{fill:#1F2328}.dim{fill:#8C959F}.glint{display:none}}",
           RM]
    k = 0
    car = None
    for li, line in enumerate(lines):
        font = JB4 if li else JB5
        gl, lw = font.glyphs(line, size, 0, 0, -0.1)
        x0 = (W - lw) / 2
        y = 62 + li * 40
        col = "b2" if li else "b1"
        for c, d, cx, adv in gl:
            k += 1
            if c == " ":
                continue
            delay = 0.25 + k * 0.014
            bit, _ = GM6.path(rnd.choice("01"), size * 0.92, x0 + cx + adv / 2, y, 0, "middle")
            chars.append(f'<path class="bn" style="animation-delay:{delay - 0.5:.3f}s" d="{bit}" fill="{ORA}"/>')
            dd, _ = font.path(c, size, x0 + cx, y, 0)
            chars.append(f'<path class="ch {col}" style="animation-delay:{delay - 0.5:.3f}s" d="{dd}"/>')
        clips.append(font.path(line, size, x0, y, -0.1)[0])
        car = (x0 + lw + 6, y)
        if li == 0:
            chars.append(f'<path d="{GM6.path(">", size, x0 - 30, y, 0)[0]}" fill="{ORA}"/>')
    sub = f'<path class="dim" d="{GM4.path("// whoami", 13, W / 2, 22, 2, "middle")[0]}"/>'
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{full}">
<title>{full}</title>
<defs><style>{"".join(css)}</style>
<linearGradient id="g" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<clipPath id="tc"><path d="{"".join(clips)}"/></clipPath></defs>
{sub}
{"".join(chars)}
<g clip-path="url(#tc)"><rect class="glint" x="0" y="30" width="260" height="{H - 30}" fill="url(#g)" opacity=".8"/></g>
<rect class="car" x="{n(car[0])}" y="{car[1] - 19}" width="3" height="24" fill="{ORA}"/>
</svg>'''
    svg = "\n".join(l.strip() for l in svg.splitlines() if l.strip())
    with open(os.path.join(ROOT, "assets", "bio.svg"), "w") as f:
        f.write(svg)
    print(f"bio.svg {len(svg) / 1024:.1f} KB")


def header(fname, cmd, title):
    """the word in Archivo Expanded ExtraBold: it rises in letter by letter, a caret blinks after
    it, and every few seconds a slow wave lifts the letters a couple of pixels"""
    H = 124
    size = 66
    x0, base = 2, 98
    gl, tw = D8.glyphs(title, size, x0, base, -0.025 * size)
    css = [
        ".l{animation:in .9s cubic-bezier(.16,1,.3,1) both,wave 7s ease-in-out 2s infinite}",
        "@keyframes in{from{opacity:0;transform:translateY(22px)}to{opacity:1;transform:none}}",
        "@keyframes wave{0%,8%,100%{transform:none}4%{transform:translateY(-3px)}}",
        ".t{fill:#F5F3F1}.d{fill:#9C9C9C}.r{fill:#262626}",
        "@media (prefers-color-scheme:light){.t{fill:#1F2328}.d{fill:#59636E}.r{fill:#D8DEE4}}",
        ".car{animation:blink 1.1s steps(1) infinite}@keyframes blink{50%{opacity:0}}",
        ".bar{transform-box:fill-box;transform-origin:left;animation:grow 1.2s cubic-bezier(.16,1,.3,1) .3s both}",
        "@keyframes grow{from{transform:scaleX(0)}to{transform:scaleX(1)}}",
        RM,
    ]
    letters = []
    for i, (c, d, cx, adv) in enumerate(gl):
        if c == " ":
            continue
        # the wave reaches each letter a little later, and the entrance staggers the same way
        letters.append(f'<path class="l t" style="animation-delay:{0.05 + i * 0.045:.3f}s,{2 + i * 0.06:.2f}s" d="{d}"/>')
    prompt = (f'<path d="{GM4.path(">", 17, x0, 22, 0)[0]}" fill="{ORA}"/>'
              f'<path class="d" d="{GM4.path(cmd, 17, x0 + 20, 22, 0.4)[0]}"/>')
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{title}">
<title>{title}</title>
<defs><style>{"".join(css)}</style></defs>
{prompt}
{"".join(letters)}
<rect class="car" x="{n(x0 + tw + 10)}" y="{base - 48}" width="3" height="50" fill="{ORA}"/>
<rect class="r" x="0" y="{H - 2}" width="{W}" height="1"/>
<rect class="bar" x="0" y="{H - 3}" width="72" height="3" fill="{ORA}"/>
</svg>'''
    svg = "\n".join(l.strip() for l in svg.splitlines() if l.strip())
    with open(os.path.join(ROOT, "assets", fname), "w") as f:
        f.write(svg)
    print(f"{fname} {len(svg) / 1024:.1f} KB")


if __name__ == "__main__":
    header("t-contrib.svg", "./git-stats.sh", "contributions")
    header("t-contact.svg", "./say-hi.sh", "contact")
    about()
