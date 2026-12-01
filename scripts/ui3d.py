"""The profile README's 3D keycap buttons (assets/key-*.svg). Headers and the bio line are
scripts/type.py; the fire is scripts/forge_render.py -> assets/fire.webp.

Every 3D bit is projected here (perspective, backface culling, lighting) and baked
into SMIL/CSS, so it runs inside GitHub's <img> sandbox: no JS, no filters, no
external fonts (all type is converted to paths).

run: python scripts/ui3d.py   (needs fonttools, and the fonts: python scripts/fonts.py)
"""
import math
import os
import random

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
FONTS = os.path.join(ROOT, "fonts")

BLACK = "#000000"
BONE = "#F5F3F1"
GRAY = "#9C9C9C"
DIM = "#1F1F1F"
YEL = "#D4553B"
ORA = "#BC442D"
RED = "#BC442D"
CREAM = "#FFFFFF"
W = 1280
TAU = 2 * math.pi
RM = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"


def n(v):
    s = f"{v:.1f}"
    if s.endswith(".0"):
        s = s[:-2]
    return "0" if s == "-0" else s


class Font:
    def __init__(self, file, wght, **axes):
        f = instantiateVariableFont(TTFont(os.path.join(FONTS, file)), {"wght": wght, **axes})
        self.gs, self.cmap, self.upm, self.hmtx = f.getGlyphSet(), f.getBestCmap(), f["head"].unitsPerEm, f["hmtx"]

    def glyphs(self, text, size, x, y, tracking=0.0, anchor="start"):
        s = size / self.upm
        names = [self.cmap[ord(c)] for c in text]
        width = sum(self.hmtx[g][0] * s for g in names) + tracking * (len(text) - 1)
        x -= width / 2 if anchor == "middle" else width if anchor == "end" else 0
        out, cx = [], x
        for c, g in zip(text, names):
            pen = SVGPathPen(self.gs, ntos=n)
            self.gs[g].draw(TransformPen(pen, (s, 0, 0, -s, cx, y)))
            adv = self.hmtx[g][0] * s
            out.append((c, pen.getCommands(), cx, adv))
            cx += adv + tracking
        return out, width

    def path(self, text, size, x, y, tracking=0.0, anchor="start"):
        gl, w = self.glyphs(text, size, x, y, tracking, anchor)
        return "".join(g[1] for g in gl), w


# the vanniworks.com type for the key legends: Archivo Expanded + JetBrains Mono
J7 = Font("Archivo.ttf", 800, wdth=112)
J8 = Font("Archivo.ttf", 800, wdth=118)
G5 = Font("JetBrainsMono.ttf", 500)


def txt(t, size, x, y, fill=GRAY, font=G5, anchor="start", tracking=None, extra=""):
    tr = size * 0.08 if tracking is None else tracking
    d, _ = font.path(t, size, x, y, tr, anchor)
    return f'<path d="{d}" fill="{fill}"{extra}/>'


def width_of(t, size, font=G5, tracking=None):
    tr = size * 0.08 if tracking is None else tracking
    return font.path(t, size, 0, 0, tr)[1]


# ---------------------------------------------------------------- 3D math
def rot(p, yaw, pitch, roll=0.0):
    x, y, z = p
    c, s = math.cos(yaw), math.sin(yaw)
    x, z = x * c + z * s, -x * s + z * c
    c, s = math.cos(pitch), math.sin(pitch)
    y, z = y * c - z * s, y * s + z * c
    if roll:
        c, s = math.cos(roll), math.sin(roll)
        x, y = x * c - y * s, x * s + y * c
    return (x, y, z)


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def norm(v):
    l = math.sqrt(dot(v, v)) or 1
    return tuple(a / l for a in v)


def mix(a, b, t):
    t = max(0.0, min(1.0, t))
    a = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def ramp(stops, t):
    """color along [(pos, hex), ...]"""
    t = max(stops[0][0], min(stops[-1][0], t))
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        if t <= p1:
            return mix(c0, c1, (t - p0) / (p1 - p0 or 1))
    return stops[-1][1]


def A(dur):
    return f'dur="{dur}s" repeatCount="indefinite"'


def discrete(vals, attr, dur):
    N = len(vals)
    if all(v == vals[0] for v in vals):
        return "", vals[0]
    kt, vv = [], []
    for i, v in enumerate(vals):
        if i == 0 or v != vals[i - 1]:
            kt.append(f"{i / N:.4f}")
            vv.append(str(v))
    return f'<animate attributeName="{attr}" calcMode="discrete" keyTimes="{";".join(kt)}" values="{";".join(vv)}" {A(dur)}/>', vals[0]


class Cam:
    def __init__(self, F, CX, CY):
        self.F, self.CX, self.CY = F, CX, CY

    def p(self, v):
        return self.CX + self.F * v[0] / v[2], self.CY - self.F * v[1] / v[2]

    def affine(self, P, ex, ey, unit=1.0):
        """screen affine of a plane through P with 3D axes ex, ey (per local unit), decomposed for SMIL"""
        X, Y, Z = P
        F = self.F

        def J(v):
            return (F / Z * (v[0] - X / Z * v[2]) * unit, -F / Z * (v[1] - Y / Z * v[2]) * unit)

        a, b = J(ex)
        c, d = J(ey)
        th = math.atan2(-c, d)
        sy = math.hypot(c, d)
        sx = math.cos(th) * a + math.sin(th) * b
        k = -math.sin(th) * a + math.cos(th) * b
        e, f = self.p(P)
        return dict(e=e, f=f, th=math.degrees(th), sx=sx, sy=sy, psi=math.degrees(math.atan(k / sy)), J=J)


def aff_anim(fr, dur):
    f0 = fr[0]
    tf = f'translate({n(f0["e"])} {n(f0["f"])}) rotate({f0["th"]:.2f}) scale({f0["sx"]:.4f} {f0["sy"]:.4f}) skewY({f0["psi"]:.2f})'
    a = A(dur)
    an = (f'<animateTransform attributeName="transform" type="translate" values="{";".join(n(x["e"]) + " " + n(x["f"]) for x in fr)}" {a}/>'
          f'<animateTransform attributeName="transform" type="rotate" additive="sum" values="{";".join(f"{x["th"]:.2f}" for x in fr)}" {a}/>'
          f'<animateTransform attributeName="transform" type="scale" additive="sum" values="{";".join(f"{x["sx"]:.4f} {x["sy"]:.4f}" for x in fr)}" {a}/>'
          f'<animateTransform attributeName="transform" type="skewY" additive="sum" values="{";".join(f"{x["psi"]:.2f}" for x in fr)}" {a}/>')
    return tf, an


def poly_anim(frames_pts, fills, vis, dur, stroke="", extra=""):
    """one 3D face: per-frame screen polygons, fills and visibility"""
    ds = ["M" + " ".join(f"{n(x)} {n(y)}" for x, y in pts) + "Z" for pts in frames_pts]
    va, v0 = discrete(vis, "opacity", dur) if vis is not None else ("", 1)
    if vis is not None and not va and v0 == 0:
        return ""
    fa = f'<animate attributeName="fill" values="{";".join(fills)}" {A(dur)}/>' if len(set(fills)) > 1 else ""
    return (f'<path d="{ds[0]}" fill="{fills[0]}" opacity="{v0}"{stroke}{extra}>'
            f'<animate attributeName="d" values="{";".join(ds)}" {A(dur)}/>{fa}{va}</path>')


def write(name, svg):
    svg = "\n".join(l.strip() for l in svg.splitlines() if l.strip())
    with open(os.path.join(ASSETS, name), "w") as f:
        f.write(svg)
    print(f"{name:20s} {len(svg) / 1024:7.1f} KB")


def corners(w, h, inset=18, arm=26, col=ORA, op=1):
    return (f'<path d="M{inset} {inset + arm}V{inset}H{inset + arm}M{w - inset - arm} {inset}H{w - inset}V{inset + arm}'
            f'M{w - inset} {h - inset - arm}V{h - inset}H{w - inset - arm}M{inset + arm} {h - inset}H{inset}V{h - inset - arm}" '
            f'fill="none" stroke="{col}" stroke-width="2" opacity="{op}"/>')


# ---------------------------------------------------------------- keycaps
def icon_svg(kind, col):
    if kind == "globe":
        return (f'<g fill="none" stroke="{col}" stroke-width="2.4"><circle r="13"/><ellipse rx="5.5" ry="13"/>'
                f'<path d="M-13 0H13M-11 -6.5H11M-11 6.5H11"/></g>')
    if kind == "in":
        d, _ = J8.path("in", 15, 0, 5.2, -0.3, "middle")
        return f'<rect x="-13" y="-13" width="26" height="26" rx="5" fill="{col}"/><path d="{d}" fill="#0b0b0b"/>'
    if kind == "ig":
        return (f'<g fill="none" stroke="{col}" stroke-width="2.6"><rect x="-13" y="-13" width="26" height="26" rx="8"/><circle r="6"/></g>'
                f'<circle cx="7.6" cy="-7.6" r="1.9" fill="{col}"/>')
    if kind == "live":
        return (f'<circle r="6.5" fill="#0b0b0b"/><circle r="6.5" fill="none" stroke="#0b0b0b" stroke-width="2" class="ping"/>')
    return ""


def footprint(hw, hd, r, seg=4, dz=0.0):
    pts = []
    for cx, cz, a0 in ((hw - r, -hd + r, -90), (hw - r, hd - r, 0), (-hw + r, hd - r, 90), (-hw + r, -hd + r, 180)):
        for j in range(seg + 1):
            a = math.radians(a0 + 90 * j / seg)
            pts.append((cx + r * math.cos(a), cz + r * math.sin(a) + dz))
    return pts


def frustum(bot, top, y0, y1):
    """faces of a convex frustum between two footprints: [top, side, side, ...]"""
    B = [(x, y0, z) for x, z in bot]
    T = [(x, y1, z) for x, z in top]
    m = len(B)
    return [T] + [[B[i], B[(i + 1) % m], T[(i + 1) % m], T[i]] for i in range(m)]


def keycap(fname, label, sub_label, accent, icon, phase, wide=3.3, w_px=420, h_px=180, cap="#1b1b1b", legend=None, aria=""):
    N, DUR = 120, 7.0
    cam = Cam(600, w_px / 2, h_px / 2 - 2)
    hw, hd, Hc = wide / 2, 0.7, 0.4
    INS, ZF, ZB = 0.15, 0.2, 0.08
    PRESS = 0.16
    legend = legend or accent
    light = norm((-0.4, 0.8, -0.45))
    DIST = 6.1
    t_hw, t_hd, t_dz = hw - INS, hd - (ZF + ZB) / 2, (ZF - ZB) / 2
    bot = footprint(hw, hd, 0.16)
    topf = footprint(t_hw, t_hd, 0.13, dz=t_dz)
    pbot = footprint(hw + 0.09, hd + 0.09, 0.2)

    def pose(t):
        yaw = math.radians(9 * math.sin(TAU * (t + phase)))
        pitch = math.radians(-52 + 2.5 * math.sin(TAU * (2 * t + phase)))
        u = (t - phase) % 1.0
        press = PRESS * math.sin(math.pi * u / 0.08) if u < 0.08 else 0.0
        return yaw, pitch, press

    def world(p, yaw, pitch):
        r = rot(p, yaw, pitch)
        return (r[0], r[1] + 0.02, r[2] + DIST)

    plate = frustum(pbot, pbot, -0.16, 0.0)
    nplate, ncap = len(plate), len(bot) + 1
    P = {k: [[] for _ in range(m)] for k, m in (("pp", nplate), ("pf", nplate), ("pv", nplate), ("cp", ncap), ("cf", ncap), ("cv", ncap))}
    top_aff, glow_op = [], []
    for i in range(N + 1):
        t = i / N
        yaw, pitch, press = pose(t)
        capf = frustum(bot, topf, 0.0, Hc - press)
        for faces, center, kp, kf, kv, base in ((plate, (0, -0.08, 0), "pp", "pf", "pv", "#070707"),
                                                (capf, (0, (Hc - press) / 2, 0), "cp", "cf", "cv", cap)):
            wc = world(center, yaw, pitch)
            for fi, f in enumerate(faces):
                wp = [world(p, yaw, pitch) for p in f]
                nr = norm(cross(sub(wp[1], wp[0]), sub(wp[2], wp[0])))
                if dot(nr, sub(wp[0], wc)) < 0:
                    nr = tuple(-a for a in nr)
                lit = max(0.0, dot(nr, light))
                P[kp][fi].append([cam.p(p) for p in wp])
                if i < N:
                    P[kv][fi].append(1 if dot(nr, wp[0]) < 0 else 0)
                    P[kf][fi].append(mix(mix(base, "#000000", .62), mix(base, "#ffffff", .2), lit ** 1.25))
        Pc = world((0, Hc - press, t_dz), yaw, pitch)
        top_aff.append(cam.affine(Pc, rot((1, 0, 0), yaw, pitch), rot((0, 0, -1), yaw, pitch), unit=0.01))
        glow_op.append(f"{0.45 + 0.55 * press / PRESS:.2f}")
    for k in ("pf", "cf"):
        for f in P[k]:
            f.append(f[0])
    xs = [x for k in ("pp", "cp") for face in P[k] for fr_ in face for x, _ in fr_]
    ys = [y for k in ("pp", "cp") for face in P[k] for fr_ in face for _, y in fr_]
    fit = min((w_px - 24) / (max(xs) - min(xs)), (h_px - 34) / (max(ys) - min(ys)))
    fx = w_px / 2 - fit * (max(xs) + min(xs)) / 2
    fyy = h_px / 2 - fit * (max(ys) + min(ys)) / 2 - 2
    wrap = f'translate({n(fx)} {n(fyy)}) scale({fit:.4f})'
    edge = f' stroke="{mix(cap, "#ffffff", .3)}" stroke-opacity=".28" stroke-width=".7" stroke-linejoin="round"'
    plate_svg = "".join(poly_anim(P["pp"][k], P["pf"][k], P["pv"][k], DUR) for k in range(1, nplate))
    rim = poly_anim(P["pp"][0], P["pf"][0], None, DUR, stroke=f' stroke="{accent}" stroke-width="1.4" stroke-linejoin="round"',
                    extra=f' class="rim"')
    cap_svg = "".join(poly_anim(P["cp"][k], P["cf"][k], P["cv"][k], DUR, stroke=edge) for k in range(1, ncap))
    top_svg = poly_anim(P["cp"][0], P["cf"][0], None, DUR, stroke=edge)
    tf, an = aff_anim(top_aff, DUR)
    tw, td = 2 * t_hw * 100, 2 * t_hd * 100
    lab_size = 40 if len(label) < 12 else 32
    lw = width_of(label, lab_size, J7, -0.8)
    sw = width_of(sub_label, 19, G5, 0.6) if sub_label else 0
    has_icon = bool(icon)
    # centre the whole legend (icon + label, and the line under it), not just the top row
    gx = -((56 if has_icon else 0) + max(lw, sw)) / 2
    oy = -7 if sub_label else 0
    legend_svg = f'<g transform="translate({n(gx + 16)} {n(oy - 12)}) scale(1.25)">{icon_svg(icon, legend)}</g>' if has_icon else ""
    lx = gx + (56 if has_icon else 0)
    legend_svg += txt(label, lab_size, lx, oy + 1, legend, J7, tracking=-0.8)
    if sub_label:
        legend_svg += txt(sub_label, 19, lx + 1, oy + 31, mix(legend, cap, .45) if cap == ORA else mix(BONE, cap, .4), G5, tracking=0.6)
    dish = (f'<path d="M{n(-tw / 2)} {n(-td / 2)}h{n(tw)}v{n(td)}h{n(-tw)}z" fill="url(#dish)"/>')
    sheen = f'<rect class="sheen" x="{n(-tw)}" y="{n(-td / 2)}" width="{n(tw * 0.45)}" height="{n(td)}" fill="url(#sh)"/>'
    clip = f'<clipPath id="tc"><rect x="{n(-tw / 2)}" y="{n(-td / 2)}" width="{n(tw)}" height="{n(td)}" rx="12"/></clipPath>'
    gcx, gcy = cam.p(world((0, -0.1, 0), 0, math.radians(-52)))
    css = (f".sheen{{animation:sh {DUR}s ease-in-out infinite;animation-delay:{phase * DUR + 0.3:.2f}s}}"
           f"@keyframes sh{{0%{{transform:translateX(0)}}30%,100%{{transform:translateX({n(tw * 2)}px)}}}}"
           ".ping{transform-box:fill-box;transform-origin:center;animation:ping 1.6s ease-out infinite}"
           "@keyframes ping{from{transform:scale(1);opacity:.9}to{transform:scale(2.6);opacity:0}}"
           ".rim{animation:rim 2.4s ease-in-out infinite alternate}@keyframes rim{from{stroke-opacity:.35}to{stroke-opacity:.9}}" + RM)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w_px} {h_px}" width="{w_px}" height="{h_px}" role="img" aria-label="{aria or label}">
<title>{aria or label}</title>
<defs><style>{css}</style>
<radialGradient id="ug"><stop offset="0" stop-color="{accent}" stop-opacity=".7"/><stop offset=".45" stop-color="{accent}" stop-opacity=".2"/><stop offset="1" stop-color="{accent}" stop-opacity="0"/></radialGradient>
<radialGradient id="dish" cx=".5" cy=".38" r=".75"><stop offset="0" stop-color="#fff" stop-opacity=".09"/><stop offset=".55" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".35"/></radialGradient>
<linearGradient id="sh" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".14"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
{clip}</defs>
<g transform="{wrap}">
<ellipse cx="{n(gcx)}" cy="{n(gcy + 6)}" rx="{n(w_px * .5)}" ry="{n(h_px * .34)}" fill="url(#ug)" opacity="{glow_op[0]}"><animate attributeName="opacity" values="{";".join(glow_op)}" {A(DUR)}/></ellipse>
{plate_svg}
{rim}
{cap_svg}
{top_svg}
<g transform="{tf}">{an}<g clip-path="url(#tc)">{dish}{sheen}</g>{legend_svg}</g>
</g>
</svg>'''
    write(fname, svg)


# ---------------------------------------------------------------- the forge
V_POLY = [(8, 10), (30, 10), (50, 68), (70, 10), (92, 10), (62, 92), (38, 92)]


if __name__ == "__main__":
    keycap("key-live.svg", "vanniworks.com", "live / open the site", ORA, "live", 0.0, wide=4.2, w_px=560, h_px=200,
           cap=ORA, legend="#0b0b0b", aria="vanniworks.com")
    keycap("key-site.svg", "site", "vanniworks.com", ORA, "globe", 0.12, aria="site: vanniworks.com")
    keycap("key-linkedin.svg", "linkedin", "jovanvasilevski", YEL, "in", 0.22, aria="linkedin: jovanvasilevski")
    keycap("key-instagram.svg", "instagram", "@vasilevski_j", RED, "ig", 0.32, aria="instagram: @vasilevski_j")
