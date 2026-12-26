#!/usr/bin/env python3
"""Every texture and decal, from nothing:   tools/textures.py [name ...]      Contract: docs/assets.md

A material is one function that works on the current sheet and returns albedo (sRGB 0-255), height (mm) and roughness
(plus alpha). Units are metres, y runs DOWN the wall, and every helper wraps at the edges, so what they build tiles.
Think in causes, not noise: water runs down, hands grease, feet wear, dirt sits in whatever is lowest."""
import json, os, sys, zlib
from math import cos, hypot, pi, sin
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import fft
from scipy.ndimage import distance_transform_edt, map_coordinates
from scipy.spatial import cKDTree
from scipy.special import ndtr

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEX, DEC = {}, {}


def tex(w, h=None, metal=0):
    return lambda f: TEX.setdefault(f.__name__, (f, w, h or w, metal))[0]


def decal(w, h=None):
    return lambda f: DEC.setdefault(f.__name__, (f, w, h or w))[0]


# ── The sheet ────────────────────────────────────────────────────────────────────────────────────────────────
def canvas(name, w, h, pw=1024, ph=1024):
    """Start a sheet w x h metres. Drawn at twice the saved size, which is all the anti-aliasing there is."""
    global W, H, PW, PH, X, Y, KX, KY, R
    W, H, PW, PH = w, h, pw, ph
    Y, X = np.meshgrid(np.arange(ph, dtype='f4') * h / ph, np.arange(pw, dtype='f4') * w / pw, indexing='ij')
    KY, KX = np.meshgrid(fft.fftfreq(ph, h / ph), fft.rfftfreq(pw, w / pw), indexing='ij')     # cycles per metre
    R = np.random.default_rng(zlib.crc32(name.encode()))


def noise(size, beta=1.7, sx=1, sy=1):
    """Features up to `size` metres, amplitude falling as k^-beta; sx/sy stretch them. Uniform 0..1: `> .9` is a tenth."""
    k = np.hypot(KX * sx, KY * sy)
    k[0, 0] = 1e9
    s = np.where(k * size < .99, 0, k ** -beta) * (R.normal(size=k.shape) + 1j * R.normal(size=k.shape))
    n = fft.irfft2(s, (PH, PW))
    return ndtr(n / n.std()).astype('f4')


def blur(a, s):
    g = np.exp(-2 * (pi * s) ** 2 * (KX ** 2 + KY ** 2))
    return fft.irfft2(fft.rfft2(a, axes=(0, 1)) * (g if a.ndim == 2 else g[..., None]), (PH, PW), axes=(0, 1)).astype('f4')


def rank(f):
    """Any field to uniform 0..1, so a threshold is an exact share of the sheet."""
    o = np.empty(f.size, 'f4')
    o[np.argsort(f, axis=None)] = np.linspace(0, 1, f.size, dtype='f4')
    return o.reshape(f.shape)


def ss(a, b, x):
    """Smoothstep from a to b; a > b falls."""
    t = np.clip((x - a) / np.where(np.equal(a, b), 1e-9, np.subtract(b, a)), 0, 1)
    return t * t * (3 - 2 * t)


def cells(size, jitter=1., warp=0., k=2):
    """Worley: distances to the k nearest of a jittered grid (metres) and the id of the nearest."""
    nx, ny = max(1, round(W / size)), max(1, round(H / size))
    j, i = np.meshgrid(np.arange(ny), np.arange(nx), indexing='ij')
    p = np.stack([(i + .5 + jitter * R.uniform(-.5, .5, i.shape)) / nx * W, (j + .5 + jitter * R.uniform(-.5, .5, i.shape)) / ny * H], -1)
    q = [X, Y] if not warp else [X + (noise(size * 2) - .5) * warp * size, Y + (noise(size * 2) - .5) * warp * size]
    d, n = cKDTree(p.reshape(-1, 2) % (W, H), boxsize=(W, H)).query(np.stack([q[0] % W, q[1] % H], -1).reshape(-1, 2) % (W, H), k)
    return d.reshape(PH, PW, k).astype('f4'), n.reshape(PH, PW, k)[..., 0]


def cracks(size, width, keep=.5, warp=.8):
    """Worley seams on a buckled sheet that start, wander and give out."""
    d, _ = cells(size, warp=warp)
    w = width * ss(1 - keep, 1.2 - keep, noise(size * 2)) * (.4 + noise(size / 3)) + 1e-6
    return ss(w, w * .3, d[..., 1] - d[..., 0]) * (w > width * .15)


def dist(mask, reach):
    """Metres to the nearest True pixel, up to `reach`."""
    p = int(reach * max(PW / W, PH / H)) + 2
    return distance_transform_edt(~np.pad(mask, p, 'wrap'), sampling=(H / PH, W / PW))[p:-p, p:-p].astype('f4')


def cavity(z, s, depth):
    """0..1: how far below its surroundings each point sits. Where dirt goes."""
    return np.clip((blur(z, s) - z) / depth, 0, 1)


def strokes(paths, width):
    """Polylines [(m, 2) metres] as a 0..1 mask, wrapped. width: metres, one or one each."""
    im = Image.new('L', (PW, PH))
    d, s = ImageDraw.Draw(im), np.array([PW / W, PH / H])
    for p, w in zip(paths, np.broadcast_to(width, len(paths))):
        q, w = np.asarray(p) * s, max(1, round(w * s[0]))
        lo, hi = q.min(0) - w, q.max(0) + w
        for ox in np.arange(-(hi[0] // PW), -(lo[0] // PW) + 1) * PW:
            for oy in np.arange(-(hi[1] // PH), -(lo[1] // PH) + 1) * PH:
                d.line([tuple(v) for v in q + (ox, oy)], 255, w, 'curve')
    return np.asarray(im, 'f4') / 255


def arcs(n, length, ang=(0, pi), curl=1., y=(0, 1), x=(0, 1)):
    """n loose scratches; ang in radians, x/y the share of the sheet they start in."""
    out = []
    for _ in range(n):
        l, a, c = length * R.uniform(.15, 1), R.uniform(*ang), R.normal(0, curl)
        t = np.linspace(0, 1, 12)
        th = a + c * t
        out.append(np.c_[R.uniform(*x) * W + np.cumsum(np.cos(th)) * l / 12, R.uniform(*y) * H + np.cumsum(np.sin(th)) * l / 12])
    return out


def drips(n, length, width, at=None, wander=1., bead=.5):
    """n runs of water starting where `at` is high: they wander, thin out and stop in a bead."""
    m, w0 = np.zeros((PH, PW), 'f4'), width * PW / W
    p = None if at is None else at.ravel().astype('f8') / at.sum(dtype='f8')
    for s in R.choice(PH * PW, n, p=p):
        L = max(8, int(length * R.uniform(.2, 1) * PH / H))
        k, knots = np.arange(L), np.arange(0, L + 48, 24)
        x = s % PW + np.interp(k, knots, np.cumsum(R.normal(0, wander, len(knots))))
        w = w0 * R.uniform(.4, 1.1) * (.7 + .5 * np.exp(-k / (w0 * 6)) + bead * np.exp(-((L - k) / (w0 * 3)) ** 2))
        a = R.uniform(.35, 1) * np.interp(k, knots, R.uniform(.55, 1, len(knots))) * (1 - .6 * k / L) * ss(0, 6, L - k)
        c = np.arange(-int(w0 * 3) - 2, int(w0 * 3) + 3)
        v = a[:, None] * np.exp(-((c - (x % 1)[:, None]) / w[:, None]) ** 2 * 1.4)
        np.maximum.at(m, ((s // PW + k)[:, None] % PH, (np.floor(x).astype(int)[:, None] + c) % PW), v.astype('f4'))
    return m


class Relief:
    """A z-buffer of round things: cable, wire, splinters, grass. Remembers what is on top and where on it we are:
    u metres along, v -1..1 across."""

    def __init__(s, z=0.):
        s.z, s.id = np.full(PH * PW, z, 'f4'), np.full(PH * PW, -1, 'i4')
        s.u, s.v, s.n = np.zeros(PH * PW, 'f4'), np.zeros(PH * PW, 'f4'), 0

    def tube(s, x, y, z, r, flat=1., step=.6):
        """A path in metres, height z of its axis, radius r. flat=0 is a strip lying at z. Returns its id."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        px, d = W / PW, np.r_[0, np.cumsum(np.hypot(np.diff(x), np.diff(y)))]
        t = np.linspace(0, d[-1], max(3, int(d[-1] / px / step)))
        x, y, z, r = (np.interp(t, d, np.broadcast_to(a, d.shape)) for a in (x, y, z, r))
        dx, dy = np.gradient(x), np.gradient(y)
        m = np.hypot(dx, dy) + 1e-12
        c = np.linspace(-1, 1, max(3, int(2 * r.max() / px / step) | 1))
        o = c * r[:, None]
        i = (np.rint((y[:, None] + dx[:, None] / m[:, None] * o) * PH / H).astype(int) % PH * PW
             + np.rint((x[:, None] - dy[:, None] / m[:, None] * o) / px).astype(int) % PW).ravel()
        h = (z[:, None] + flat * r[:, None] * np.sqrt(1 - c * c)).ravel()
        o = np.argsort(h, kind='stable')                        # low to high: the last write to a pixel is the top one
        o = o[h[o] > s.z[i[o]]]
        i = i[o]
        s.z[i], s.id[i], s.u[i], s.v[i] = h[o], s.n, np.repeat(t, len(c))[o], np.tile(c, len(t))[o]
        s.n += 1
        return s.n - 1

    def map(s, *k):
        return [getattr(s, a).reshape(PH, PW) for a in k or ('z', 'id', 'u', 'v')]


def shrinkwrap(under, pull, coarse=5, its=160):
    """The lowest taut sheet that stays above `under` (metres); `pull` (1/m) sucks it down between the high points."""
    pull, h = np.broadcast_to(np.asarray(pull, 'f4'), under.shape), None
    for k in 2 ** np.arange(coarse, -1, -1):
        o = under.reshape(PH // k, k, PW // k, k).max((1, 3))
        g = pull[::k, ::k] * (W / PW * k) ** 2 / 4
        h = np.full_like(o, o.max()) if h is None else np.maximum(o, blur_up(h))
        for _ in range(its):
            h = np.maximum(o, (np.roll(h, 1, 0) + np.roll(h, -1, 0) + np.roll(h, 1, 1) + np.roll(h, -1, 1)) / 4 - g)
    return h


def blur_up(h):
    n, m = h.shape
    y, x = np.meshgrid((np.arange(n * 2) - .5) / 2, (np.arange(m * 2) - .5) / 2, indexing='ij')
    return map_coordinates(h, [y, x], order=1, mode='grid-wrap')


# ── Colour and wear ──────────────────────────────────────────────────────────────────────────────────────────
def C(h):
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], 'f4')


def flat(h):
    return np.broadcast_to(C(h), (PH, PW, 3)).copy()


def mix(a, b, m):
    return a + ((C(b) if isinstance(b, str) else b) - a) * np.clip(m, 0, 1)[..., None]


def ramp(t, *cols):
    c = np.array([C(h) for h in cols])
    return np.stack([np.interp(t, np.linspace(0, 1, len(c)), c[:, i]) for i in range(3)], -1).astype('f4')


def tide(f, t, w=.03):
    """Water that crept to where field f passes t, then dried: (inside, the brown line it left)."""
    inside = ss(t - .004, t + .004, f)
    return inside, inside * np.exp(-np.maximum(f - t, 0) / w)


def plates(f, size, warp=.5):
    """f averaged over broken plates, so that paint cut from it comes off in flakes and not in froth."""
    _, n = cells(size, warp=warp)
    return (np.bincount(n.ravel(), f.ravel()) / np.maximum(np.bincount(n.ravel()), 1))[n].astype('f4')


def spots(size, f):
    """Mould: round colonies, each grown as far as the density f (0..1) allows it where it sits; they merge when crowded."""
    d, n = cells(size)
    g = size * .75 * np.clip(f - .75 * R.random(n.max() + 1)[n], 0, 1)
    return ss(g, g * .55, d[..., 0]) * (g > size * .03)


def blots(n, big, small, rough=.3, flung=0):
    """Spills: a few big, many small. Distance over radius to whichever is nearest: 1 at the rim, 0 in the middle.
    flung: droplets thrown off each of the big ones."""
    w, q, todo = 2 * rough * (noise(big, 2) - .5), np.full((PH, PW), 9., 'f4'), []
    for k in range(n):
        r = big if k == 0 else small * (big / small) ** (R.random() ** 2.2)
        x, y, a = R.uniform(0, W), R.uniform(0, H), R.uniform(0, 2 * pi)
        todo.append((x, y, r, R.uniform(.75, 1.3)))
        for _ in range(int(flung * r / big)):
            b, l = a + R.normal(0, .5), r * R.uniform(1.1, 3)
            todo.append((x + cos(b) * l, y + sin(b) * l, r * R.uniform(.03, .16), 1))
    for x, y, r, e in todo:
        dx, dy = (X - x + W / 2) % W - W / 2, (Y - y + H / 2) % H - H / 2
        q = np.minimum(q, np.hypot(dx * e, dy / e) / r + w)
    return q


def eaten(f, *at):
    """Layers lost, outermost first: each is gone where f passes its threshold. Crisp, because paint snaps."""
    return [ss(t - .002, t + .004, f) for t in at]


# ── Writing files ────────────────────────────────────────────────────────────────────────────────────────────
def half(a):
    return (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4


def image(a):
    return Image.fromarray(np.uint8(np.clip(a + .5, 0, 255)))


def make_tex(name):
    f, w, h, _ = TEX[name]
    canvas(name, w, h)
    a, z, r, *alpha = f()
    out = f'{ROOT}/assets/tex/{name}'
    a = half(np.clip(a, 20, 200))
    if alpha:
        a = np.dstack([a, half(alpha[0]) * 255])
    image(a).save(out + '.webp', quality=80, method=6, exact=True)
    z = blur(z, .5 * w / PW)
    gx, gy = ((np.roll(z, -1, k) - np.roll(z, 1, k)) / (2000 * s) for k, s in ((1, w / PW), (0, h / PH)))
    if name == 'corridor':                                      # does not wrap top to bottom
        gy[0], gy[-1] = gy[1], gy[-2]
    n = half(np.stack([-gx, gy, np.ones_like(gx)], -1) / np.sqrt(gx * gx + gy * gy + 1)[..., None])
    image(n / np.linalg.norm(n, axis=-1, keepdims=True) * 127.5 + 127.5).save(out + '_n.webp', quality=82, method=6)
    image(half(np.clip(r, .04, 1)) * 255).save(out + '_r.webp', quality=72, method=6)


def make_decal(name):
    f, w, h = DEC[name]
    s = 1024 / max(w, h)
    canvas(name, w, h, round(w * s / 2) * 2, round(h * s / 2) * 2)
    a, alpha = f()
    image(np.dstack([half(np.clip(a, 0, 255)), half(np.clip(alpha, 0, 1)) * 255])).save(
        f'{ROOT}/assets/decal/{name}.webp', quality=80, method=6, exact=True)      # exact: keep the colour under alpha 0


def main(only):
    for d in ('tex', 'decal'):
        os.makedirs(f'{ROOT}/assets/{d}', exist_ok=True)
    unknown = set(only) - set(TEX) - set(DEC)
    if unknown:
        sys.exit(f'no such texture: {", ".join(sorted(unknown))}')
    json.dump({n: {'size': [w, h], 'metal': m} for n, (_, w, h, m) in TEX.items()}, open(f'{ROOT}/assets/tex/meta.json', 'w'), indent=1)
    json.dump({n: {'size': [w, h]} for n, (_, w, h) in DEC.items()}, open(f'{ROOT}/assets/decal/meta.json', 'w'), indent=1)
    for n in only or [*TEX, *DEC]:
        (make_tex if n in TEX else make_decal)(n)
        print(n, flush=True)


# ── Flat 94 ──────────────────────────────────────────────────────────────────────────────────────────────────
def leaf(cx, cy, l, w, a, px, py):
    """A pointed leaf repeated every px, py: (blade, midrib)."""
    dx, dy = (X - cx + px / 2) % px - px / 2, (Y - cy + py / 2) % py - py / 2
    u, v = (dx * cos(a) + dy * sin(a)) / l, (dy * cos(a) - dx * sin(a)) / w
    e = abs(v) - (1 - u * u)
    return ss(.06, -.06, e) * (abs(u) < 1), ss(.16, .06, abs(v)) * (abs(u) < .9)


@tex(1.5)
def wallpaper():
    # three drops of half-metre paper, big brown-orange flowers on a half-drop repeat
    ground = a = flat('b8a580')
    for cx, cy, l, w, t in ((.2, .3, .085, .03, .9), (.05, .27, .075, .027, 2.3), (.31, .06, .08, .028, -.7), (.45, .19, .08, .028, 1.1),
                            (.23, .02, .06, .022, 1.9), (.44, .52, .06, .02, .4)):
        for o in (0, .25):
            blade, rib = leaf(cx + o, cy + o, l, w, t, .5, .5)
            a = mix(mix(a, '6d6a3e', blade), '9a9260', rib * blade)
    def flower(cx, cy, s, rings):
        nonlocal a
        dx, dy = (X - cx + .25) % .5 - .25, (Y - cy + .25) % .5 - .25
        r, t = np.hypot(dx, dy) / s, np.arctan2(dy, dx)
        for rad, deep, col, n, rot in rings:
            a = mix(a, col, ss(.012, -.012, r - rad * (1 - deep + deep * abs(np.cos(t * n / 2 + rot)) ** .6)))
    big = ((1.06, .3, '5b3a22', 10, 0), (1, .3, 'a8622c', 10, 0), (.74, .3, 'c08a3e', 10, .8), (.5, .25, '7a4020', 10, 0), (.3, .1, '4a2f1c', 8, 0), (.17, 0, 'c29a50', 1, 0))
    flower(.125, .125, .118, big)
    flower(.375, .375, .118, big)
    small = ((1.08, .35, '6a4a28', 5, 0), (1, .35, 'c09a55', 5, 0), (.45, .1, '7a4622', 5, 0))
    flower(.375, .12, .05, small)
    flower(.125, .37, .05, small)
    print_ = ss(12, 60, abs(a - ground).sum(-1))
    z = .12 * print_ + .1 * noise(.01, 1)

    a = mix(a, ground, .22 + .3 * noise(.9, 2.2))                              # thirty years of afternoons
    a *= (1 - .18 * noise(.5, 2, sy=3))[..., None] * C('fff4dc') / 255
    seam = (X + .25) % .5 - .25                                                # >0: right of a seam
    curl = ss(.45, .9, noise(.45, 2, sx=.2)) * ss(0, .002, seam)
    damp = rank(noise(1.1, 2.3) + .16 * noise(.2, 1.6) + .12 * np.exp(-abs(seam) / .04) + .1 * noise(.05, 1.4, sy=4))
    wet, line = tide(damp, .7, .035)
    _, old = tide(damp, .58, .02)
    a = mix(mix(a, '8a7046', .5 * wet), '4a3218', .8 * line + .45 * old)
    mould = wet * ss(.72, .98, damp + .12 * noise(.06)) * ss(.62, .7, noise(.016, .7))
    a = mix(a, '23241c', mould * .92)
    z += 3.2 * wet * noise(.13, 2.6) ** 3 + 1.2 * noise(.6, 2.4)               # blisters where the paste let go
    z += 6.5 * curl * np.exp(-np.maximum(seam, 0) / .014)
    a = mix(a, '6b4e2c', (.2 + .6 * noise(.12)) * np.exp(-(seam / .012) ** 2))
    a = mix(a, '1e1710', ss(.0022, .0008, abs(seam) / (.35 + 2.6 * ss(.4, .9, noise(.45, 2, sx=.2)))))

    torn = rank(noise(.5, 2) + .75 * np.exp(-np.maximum(seam, 0) / .06) * (seam > 0) + .2 * noise(.03, 1.2))
    back, bare = eaten(torn, .955, .966 + .012 * noise(.05))
    plaster = mix(flat('7f7768'), '5c5140', noise(.12)) * (.9 + .2 * noise(.01, 1))[..., None]
    a = mix(mix(a, 'b9ae93', back), plaster, bare)
    z += -.5 * back - .5 * bare + 1.6 * blur(back, .004) * (1 - back)
    r = .72 - .34 * wet * (.4 + .6 * noise(.1)) + .1 * bare + .1 * noise(.05) - .1 * print_ * (1 - back)
    return a, z, r


@tex(1)
def woodchip():
    s = Relief()
    for x, y in R.random((1500, 2)):
        l, t = R.uniform(.004, .015), R.uniform(0, pi)
        s.tube([x, x + l * cos(t)], [y, y + l * sin(t)], 0, R.uniform(.0018, .0038), flat=.6)
    z = blur(s.map('z')[0] * 1000, .0011)                                      # two fat coats of magnolia
    tops = ss(.35, 1.2, z)
    g = rank(noise(.7, 1.9) + .35 * noise(.12, 1.6))
    a = mix(flat('c2b48c'), 'a08c5e', .75 * noise(1, 2.2, sy=2))               # nicotine
    a *= (.93 + .1 * noise(.02, 1))[..., None]
    run = drips(34, .9, .007)
    a = mix(a, '7d6238', .55 * run)
    a = mix(a, '6d6047', ss(.5, 1, g) * (.25 + .6 * tops))                     # shoulders and hands: the chips catch it first
    a = mix(a, '7a6a48', .5 * cavity(z, .004, .9))
    wet, line = tide(rank(noise(.8, 2.3) + .2 * noise(.09, 1.5, sy=2)), .8, .03)
    a = mix(mix(a, '8d7748', .45 * wet), '54401f', .75 * line)
    a = mix(a, '2a2b20', wet * ss(.66, .74, noise(.014, .7)) * ss(.3, .8, noise(.2)))
    loss = rank(noise(.35, 1.9) + .25 * noise(.04, 1.3) + .1 * tops)
    top, under = eaten(loss, .972, .984)
    a = mix(mix(a, '71806f', top), '8f8674', under)                            # an older green under it, then plaster
    z += .8 * noise(.4, 2.3) - .7 * top - .9 * under + 1.1 * blur(top, .003) * (1 - top)
    r = .56 - .2 * ss(.6, 1, g) * tops - .22 * wet - .15 * run + .3 * top + .12 * noise(.08)
    return a, z, r


@tex(1.5)
def carpet():
    # Axminster: a half-drop of three-armed scrolls with smaller ones turning the other way between them
    def scroll(cx, cy, size, arms, turn, wind):
        p = .5
        k = np.floor((X - cx) / p + .5)
        dx, dy = (X - cx + p / 2) % p - p / 2, Y - cy + (k % 3) * p / 3
        dy = (dy + p / 2) % p - p / 2
        r, t = np.hypot(dx, dy) / size, np.arctan2(dy, dx) * turn
        return r + .13 * np.cos(arms * 2 * t + 1), np.cos(arms * t + wind * np.sqrt(r + .02) * 2 * pi)
    j = .012 * (noise(.12, 2) - .5)
    X0, Y0 = X.copy(), Y.copy()
    X[:], Y[:] = X0 + j + .003 * (noise(.006, .5) - .5), Y0 - j + .003 * (noise(.006, .5) - .5)
    a = flat('3a2417')
    for cx, cy, s, arms, turn, wind, cols in ((.25, .25, .115, 2, -1, 1.1, ('6b4526', '9a7436')), (.0, .0, .2, 3, 1, 1.5, ('7a3f1c', 'a8702c', '2a1a12'))):
        r, w = scroll(cx, cy, s, arms, turn, wind)
        body = ss(1.02, .98, r)
        a = mix(a, '241710', ss(1.12, 1.08, r))
        a = mix(a, cols[0], body * ss(-.25, -.15, w))
        a = mix(a, cols[1], body * ss(.45, .55, w))
        if len(cols) > 2:
            a = mix(a, cols[2], body * ss(.2, .17, r))
            a = mix(a, 'b08d4a', body * ss(.1, .07, r))
    X[:], Y[:] = X0, Y0
    tuft = noise(.009, .6)
    a *= (.72 + .5 * tuft)[..., None]
    path = rank(noise(1.2, 2.2) + .2 * noise(.15, 1.6))
    worn = ss(.55, .95, path)
    a = mix(a, '6a5c48', .5 * worn)                                            # trodden grey
    bare = eaten(rank(path + .22 * noise(.05, 1.2)), .965)[0]
    jute = mix(flat('7d6a48'), '4c3d28', (np.sin(X * 2 * pi * 240 / 1.5) * np.sin(Y * 2 * pi * 240 / 1.5) > 0) * .8)
    a = mix(a, jute, bare)
    spill, ring = tide(rank(noise(.45, 2.2) + .1 * noise(.05, 1.4)), .87, .03)
    a = mix(mix(a, '1d1410', .55 * spill), '120c08', .5 * ring)
    burns = blur((R.random((PH, PW)) > 1 - 9 / PH / PW).astype('f4'), .004)
    a = mix(a, '0c0806', ss(.25, .6, burns / burns.max()))
    z = 2.4 * tuft * (1 - .75 * worn) + 2.5 * noise(.09, 1.8) * (1 - worn) - 2.5 * bare + .8 * noise(.5, 2.3)
    r = .96 - .1 * worn - .5 * spill * ss(.2, .7, noise(.12)) + 0 * z
    return a, z, r


@tex(1.2)
def lino():
    q = .3
    i, j = np.floor(X / q).astype(int), np.floor(Y / q).astype(int)
    fx, fy = X % q, Y % q
    dark = (i + j) % 2
    v = np.where(R.random((4, 4))[j, i] > .5, noise(.09, 1.5, sx=5), noise(.09, 1.5, sy=5))     # marbling runs either way
    a = np.where(dark[..., None], ramp(v, '3a2a20', '4c382a', '61493a', '3a2a20'), ramp(v, 'a89a7a', 'b8aa88', '9c8c68', 'bdb090'))
    a *= (.9 + .2 * R.random((4, 4)))[j, i][..., None]
    e = np.minimum(np.minimum(fx, q - fx), np.minimum(fy, q - fy))
    cx, cy = np.where(fx < q / 2, 0, 1), np.where(fy < q / 2, 0, 1)
    d = np.hypot(np.minimum(fx, q - fx), np.minimum(fy, q - fy))
    lift = (R.random((4, 4, 2, 2)) ** 2.2)[j, i, cy, cx] * np.exp(-(d / .055) ** 1.5)           # corners curl
    z = 9 * lift + .5 * (R.random((4, 4)))[j, i] + .5 * noise(.3, 2.3)
    lost = eaten(rank(1 - d * 6 + (R.random((4, 4, 2, 2)) > .9)[j, i, cy, cx] * .9 + .3 * noise(.08, 1.5)), .987)[0]
    walk = rank(noise(.9, 2.2) + .15 * noise(.1, 1.5))
    dull = ss(.45, .85, walk)
    a = mix(a, '6d6148', .35 * dull)
    grease = ss(.35, 1, noise(.6, 2)) * np.exp(-e / .03) + .5 * ss(.8, 1, noise(.25, 1.8))
    a = mix(a, '3b2f1c', .6 * grease)
    scuff = strokes(arcs(26, .16, curl=.7), R.uniform(.0012, .004, 26))
    a = mix(a, '241c16', .55 * scuff)
    a = mix(a, '1a130d', ss(.0028, .0012, e / (1 + 2.5 * lift)))
    a = mix(a, mix(flat('2a2119'), '4a3b28', noise(.05, 1.2)), lost)
    z += -1.5 * ss(.003, .001, e) * (lift < .1) - 2.2 * lost
    spill, ring = tide(rank(noise(.35, 2.2) + .06 * noise(.05)), .9, .02)
    a = mix(a, '33240f', .7 * ring + .15 * spill)
    r = .26 + .38 * dull + .22 * scuff + .15 * noise(.12) - .1 * grease + .5 * lost - .1 * spill
    return a, z, r


@tex(1)
def tile_white():
    n, q = 10, .1
    i, j = np.floor(X / q).astype(int) % n, np.floor(Y / q).astype(int) % n
    fx, fy = X % q - q / 2, Y % q - q / 2
    e = q / 2 - np.maximum(abs(fx), abs(fy)) + .0012 * (noise(.03, 1.5) - .5)
    rnd = lambda *s: R.random((n, n, *s))[j, i]
    grout = ss(.0034, .0022, e)
    tilt = rnd(2) - .5
    z = 1000 * (fx * tilt[..., 0] + fy * tilt[..., 1]) * .05 + 1.1 * ss(.001, .009, e) - .9 * grout + .5 * rnd()
    a = mix(flat('bdb8a4'), 'a79f86', rnd() ** 3 * .8 + .25 * noise(.5, 2))
    d, _ = cells(.011, warp=.6)
    craze = ss(.0011, .0002, d[..., 1] - d[..., 0]) * (rnd() > .55) * ss(.3, .7, noise(.12))
    a = mix(a, '7c6a48', .55 * craze)
    broke = strokes([np.cumsum(np.r_[[[.31, .02]], R.normal((.035, .045), .012, (9, 2))], 0), np.cumsum(np.r_[[[.9, .55]], R.normal((-.05, .02), .014, (7, 2))], 0)], .0022)
    chip = eaten(rank(np.exp(-np.hypot(q / 2 - abs(fx), q / 2 - abs(fy)) / .012) * rnd(1)[..., 0] + .25 * noise(.02, 1.4)), .985)[0]
    soap = drips(60, .7, .012, wander=.4)
    film = ss(.35, .95, noise(.5, 2, sy=2)) * .7 + .3 * soap
    a = mix(a, '8d8468', .5 * film)
    mould = ss(.45, .95, noise(.4, 1.9))
    a = mix(a, mix(flat('8b8068'), '201f18', .35 + .75 * mould), grout)
    a = mix(a, '35301f', .8 * mould * np.exp(-e / .006) * ss(.3, .7, noise(.03, 1.3)))
    rust = drips(5, .5, .006, at=grout * ss(.6, 1, noise(.3)), wander=.5)
    a = mix(a, '7a4a20', .8 * rust)
    a = mix(a, '1c1812', broke)
    a = mix(a, '8a5f42', chip * (1 - grout))
    z -= .8 * broke + 1.2 * chip * (1 - grout)
    r = .13 + .33 * film + .7 * grout + .5 * chip + .2 * rust + .3 * broke + .2 * mould * np.exp(-e / .006)
    return a, z, r


@tex(2)
def ceiling():
    # artex: each twist of the brush laid over the last
    top, d0, ang = np.zeros((PH, PW)), np.zeros((PH, PW), 'f4'), np.zeros((PH, PW), 'f4')
    for k, (i, j) in enumerate(R.permutation([(i, j) for i in range(11) for j in range(11)])):
        cx, cy = (i + (j % 2) * .5 + R.normal(0, .07)) * W / 11, (j + R.normal(0, .07)) * H / 11
        dx, dy = (X - cx + W / 2) % W - W / 2, (Y - cy + H / 2) % H - H / 2
        d = np.hypot(dx, dy)
        m = d < R.uniform(.125, .165)
        top[m], d0[m], ang[m] = k + 1, d[m], (np.arctan2(dy, dx)[m] + R.uniform(0, 6))
    d0 += .004 * (noise(.05, 1.6) - .5)
    comb = abs(np.sin(d0 * pi / .0125 + top)) ** .7 * ss(.005, .03, d0)
    step = np.abs(np.roll(top, 1, 0) - top) + np.abs(np.roll(top, 1, 1) - top) > 0
    edge = blur(step.astype('f4'), .004)
    z = 2.6 * comb + 1.6 * edge / edge.max() + 1.5 * noise(.5, 2.2)
    a = mix(flat('b7ad92'), '8f7748', ss(.2, 1, noise(1.4, 2.2)))              # nicotine
    a = mix(a, '6f5a38', .45 * cavity(z, .006, 2))
    damp = rank(noise(1.2, 2.4) + .14 * noise(.16, 1.7))
    for t, s in ((.72, .75), (.8, .6), (.9, .85)):                             # a leak that keeps coming back
        wet, line = tide(damp, t, .018)
        a = mix(mix(a, '8a6a36', .25 * wet), '4b3114', s * line)
    a = mix(a, '26231a', ss(.9, 1, damp) * ss(.55, .7, noise(.02, .8)) * .8)
    off = eaten(rank(damp + .5 * noise(.07, 1.6)), .975)[0]
    a = mix(a, '9c9484', off)
    z += -2.2 * off + 2.5 * blur(off, .006) * (1 - off)
    crack = cracks(.7, .004, .4)
    a, z = mix(a, '2c2418', .8 * crack), z - 1.2 * crack
    r = .82 - .3 * ss(.72, .95, damp) + .1 * noise(.1)
    return a, z, r


def grain(size, sy, lines, beta=2.4, sx=1):
    """Contour lines of a stretched noise are flame-cut veneer. Returns (0..1 across each ring, the field)."""
    f = noise(size, beta, sx, sy)
    f = f + .02 * noise(size / 6, 1.6, sx, sy * 2)
    return f * lines % 1, f


@tex(1)
def wood_dark():
    g, f = grain(.5, 7, 16)
    late = g ** 3 * ss(1, .94, g)
    a = mix(ramp(f, '4e3018', '6a4122', '5a361c', '7a4d29'), '2a180c', .75 * late)
    pores = ss(.8, .95, noise(.012, 1, sy=14))
    a = mix(a, '1e1209', .5 * pores)
    a *= (.85 + .25 * noise(.03, 1.3, sy=30))[..., None]
    hands = rank(noise(.6, 2) + .1 * noise(.05))
    a = mix(a, '2b2014', .5 * ss(.6, 1, hands))
    r = .3 + .22 * noise(.4, 1.9) + .12 * late + .1 * pores
    dull = 0
    for _ in range(3):                                                         # cups put down wet
        cx, cy, s = *R.random(2), R.uniform(.036, .044)
        d = np.hypot((X - cx + .5) % 1 - .5, (Y - cy + .5) % 1 - .5)
        dull = np.maximum(dull, np.exp(-((d - s) / .0025) ** 2) * ss(.15, .6, noise(.06, 2)))
    a = mix(a, '9a7a55', .5 * dull)
    sc = strokes(arcs(60, .3, curl=.25), R.uniform(.001, .002, 60))
    deep = strokes(arcs(9, .2, curl=.15), .0025)
    a = mix(mix(a, '8d6a45', .3 * sc), 'a07c50', .75 * deep)
    lift = eaten(rank(noise(.3, 2, sy=2) + .3 * noise(.03, 1.2, sy=6)), .987)[0]         # veneer gone, chipboard under
    a = mix(a, mix(flat('8a6d48'), '5a4228', noise(.012, .8)), lift)
    z = -.12 * pores - .2 * late - .25 * deep - .8 * lift + .5 * noise(.5, 2.4) + .5 * blur(lift, .003) * (1 - lift)
    r = r + .25 * dull + .2 * sc + .4 * lift - .12 * ss(.75, 1, hands)
    return a, z, r


@tex(1)
def wood_door():
    # hung with its foot on the tile's bottom edge, so the wrap line is both floor and handle height: grease collects there
    hand = np.exp(-(np.minimum(Y, 1 - Y) / .17) ** 2)
    g, _ = grain(.4, 8, 14)
    brush = noise(.03, 1.1, sy=40)
    a = mix(flat('bfb08a'), 'a4905f', .7 * noise(.8, 2, sy=3))
    a *= (.94 + .09 * brush)[..., None]
    runs = drips(16, .35, .008, wander=.25, bead=1.2)                          # gloss put on too thick
    grease = rank(noise(.3, 1.9) + .9 * hand + .12 * noise(.03, 1.4))
    drag = strokes(arcs(70, .22, (pi * .35, pi * .65), .4, y=(-.2, .15)), R.uniform(.007, .013, 70))
    drag = blur(drag, .002) * ss(.3, .8, noise(.06))
    a = mix(a, '6a5838', .62 * ss(.62, 1, grease))
    a = mix(a, '53432a', .4 * drag * hand)
    loss = rank(noise(.3, 1.8) + .28 * noise(.03, 1.2, sy=2) + .3 * hand)
    c1, c2, c3 = eaten(loss, .945, .965, .978)
    wood = mix(flat('8a6a42'), '4e3820', g ** 2 * .8)
    a = mix(mix(mix(a, '6f8272', c1), '4a3526', c2), wood, c3)                 # cream over eau-de-nil over brown over deal
    knocks = strokes(arcs(26, .1, curl=.3), R.uniform(.0015, .004, 26))
    a = mix(a, '3a2d1e', .6 * knocks)
    rim = blur(c1, .003) * (1 - c1)
    a = mix(a, '4a3c26', .7 * rim)
    z = .22 * brush + .1 * g + .9 * runs + .9 * noise(.4, 2.3) - .5 * (c1 + c2 + c3) + .6 * rim - .5 * knocks
    r = .25 + .12 * noise(.2) - .1 * ss(.7, 1, grease) + .16 * drag + .45 * c1 + .25 * knocks
    return a, z, r


# ── Nightjar House ───────────────────────────────────────────────────────────────────────────────────────────
@tex(2.6)
def corridor():
    up = H - Y
    row, by = np.floor(Y / H * 12).astype(int), Y / H * 12 % 1                 # painted 440 blockwork
    bx = (X / W * 6 + row % 2 * .5) % 6
    col, bx = bx.astype(int), bx % 1
    joint = ss(.011, .004, np.minimum(np.minimum(bx, 1 - bx) * W / 6, np.minimum(by, 1 - by) * H / 12) + .005 * (noise(.06) - .5))
    block = R.random((12, 6))[row, col]
    hand_cut = .008 * (noise(.7, 2.2, sy=.1) - .5)
    dado = ss(-.003, .003, 1.25 + hand_cut - up)
    line = ss(.0135, .0105, abs(up - 1.262 - hand_cut * 1.5)) * ss(.08, .2, noise(.1, 1.5))

    cream = mix(flat('b3a67f'), '8d7a4e', .7 * noise(1.6, 2.2, sy=2) + .15 * block)
    green = mix(flat('24452f'), '18301f', .8 * noise(1.2, 2) + .2 * block)
    a = mix(mix(cream, green, dado), '14120f', line)
    film = drips(90, 1.6, .016, at=np.exp(-((up - 2.5) / .5) ** 2), wander=.5)                    # condensation, both coats
    a = mix(a, '6b5630', .55 * film * (1 - dado))
    soot = ss(2.1, 2.6, up + .35 * noise(.6, 2))
    a = mix(a, '5c4d31', .6 * soot)
    rub = np.exp(-((up - 1.4) / .11) ** 2) * ss(.2, .8, noise(.7, 1.9, sx=3))                     # sleeves
    a = mix(a, '5d5138', .7 * rub * (1 - dado))
    grease = np.exp(-((up - 1.05) / .15) ** 2) * ss(.25, .85, noise(.4, 1.8, sx=2))               # hands
    a = mix(a, '3d4a30', .5 * grease * dado)
    wash = drips(80, .9, .022, at=np.exp(-((up - 1.1) / .12) ** 2), wander=.4)                    # rags and spit
    a = mix(a, '54684a', .35 * wash * dado)

    bias = .5 * ss(.4, .0, up) + .28 * np.exp(-((up - .92) / .035) ** 2) + .16 * joint + .12 * ss(.35, 0, abs(up - 1.9)) - .1 * (up > 2.3)
    loss = rank(noise(.7, 1.8) + .34 * noise(.05, 1.3) + bias)
    c1, c2, c3 = eaten(loss, .93, .952, .966)
    under = mix(flat('8c805e'), '51705f', 1 - dado)                                                 # last coat's colours, swapped
    grey = mix(flat('77736a'), '55514a', noise(.03, 1.1))
    a = mix(mix(mix(a, under, c1), '5b3b28', c2), grey, c3)
    rim = blur(c1, .005) * (1 - c1)
    a = mix(a, '1a1712', .55 * rim)

    scuff = strokes(arcs(120, .5, (-.35, .35), .5, y=(.83, .985)) + arcs(30, .9, (-.06, .06), .1, y=(.62, .68)), np.r_[R.uniform(.003, .011, 120), R.uniform(.002, .006, 30)])
    scuff = scuff * ss(.25, .6, noise(.05, 1.2))
    a = mix(a, '100f0d', .7 * scuff)
    mop = ss(.2, .03, up + .16 * (noise(.25, 1.6) - .5))
    a = mix(a, '3b352a', .7 * mop)
    rain = drips(16, 1.9, .02, at=np.exp(-((up - 2.45) / .12) ** 2) * ss(.6, .9, noise(.8)), wander=.7)
    a = mix(a, '3d2a14', .75 * rain)

    z = -1.5 * joint + 1.1 * block + .35 * noise(.03, 1.3) + 1.6 * noise(1, 2.4) + .5 * line
    z += -.55 * (c1 + c2) - .8 * c3 + .9 * rim + 1.1 * ss(.35, 0, up) * noise(.05, 1.8) ** 2 * (1 - c1)
    r = np.where(dado > .5, .2 + .14 * noise(.5), .4 + .14 * noise(.5)) - .1 * grease + .2 * wash * dado - .12 * film
    r = r + .5 * c1 + .25 * scuff + .35 * mop + .15 * soot - .2 * rain
    return a, z, r


@tex(2.5)
def concrete():
    n = 20                                                                     # sawn boards, 125 mm, laid level
    row, fy = np.floor(Y / H * n).astype(int), Y / H * n % 1
    butt = (X / W + R.random(n)[row]) % 1 * 2                                  # two boards to a course
    board, fx = row * 2 + butt.astype(int), butt % 1
    e = np.minimum(np.minimum(fy, 1 - fy) * H / n, np.minimum(fx, 1 - fx) * W / 2)
    rnd = lambda: R.random(n * 2)[board]
    shift = (R.random(n * 2) * W)[board]
    def per_board(f):                                                          # every plank is cut from another tree
        return f[(np.arange(PH)[:, None] + board * 137) % PH, (np.arange(PW)[None] + (shift / W * PW).astype(int)) % PW]
    g, f = grain(.22, 1, 13, 2.2, 9)
    g = per_board(g)
    fin = ss(.006, .001, e) * ss(.35, .75, noise(.2, 1.4))
    z = 2.8 * rnd() + .9 * g + 2.2 * fin - 1.4 * ss(.004, .001, e) * (1 - fin) + .5 * noise(.02, 1.1)
    holes = np.zeros((PH, PW), 'f4')
    for x, y in ((.625, .62), (1.875, .62), (.625, 1.87), (1.875, 1.87)):
        holes = np.maximum(holes, ss(.021, .017, np.hypot(X - x, Y - y)))
    pits = ss(.965, .985, noise(.018, 1)) * ss(.3, .8, noise(.3))
    z -= 11 * holes + 2 * pits
    a = mix(ramp(rnd(), '7d7a70', '6d6a61', '88847a', '736f64'), '57534a', .5 * g ** 2 + .3 * noise(.1, 1.4))
    a = mix(a, '2a2823', .85 * holes + .7 * pits + .5 * ss(.004, .001, e) * (1 - fin))
    head = noise(1.4, 2.1) ** 2
    soot = drips(150, 2.2, .035, at=head, wander=.5)
    fine = drips(120, 1.4, .012, at=head, wander=.5)
    a = mix(a, '2e2c26', .72 * soot + .3 * fine)
    a = mix(a, '46482f', .5 * ss(.6, 1, noise(.9, 2, sy=2)) * ss(.2, .8, noise(.05, 1.3)))      # green where it never dries
    lime = drips(18, .9, .012, at=ss(.004, .001, e) * noise(.5) ** 4, wander=.4, bead=1)
    a = mix(a, 'b5b1a2', .75 * lime)
    rust = drips(7, 1., .012, at=holes * (noise(.8) > .4) + 1e-6, wander=.4)
    a = mix(a, '6d3f1d', .8 * rust)
    crack = cracks(1.1, .006, .35)
    a, z = mix(a, '1f1d19', .85 * crack), z - 3 * crack + 1.5 * lime
    spall = eaten(rank(noise(.35, 1.9) + .25 * noise(.04, 1.2) + .1 * (e < .02)), .985)[0]
    a = mix(a, mix(flat('6d675a'), '8a8271', cells(.016)[0][..., 0] < .006), spall)
    z -= 6 * spall * (.6 + .4 * noise(.02, 1.2))
    r = .86 - .5 * soot * ss(.4, .9, noise(.7)) - .2 * fine + .05 * g
    return a, z, r


@tex(2.5)
def concrete_floor():
    z = .8 * noise(.03, 1.1) + 3 * noise(1.2, 2.4)
    a = mix(ramp(noise(.9, 2), '6e6b63', '7c786e', '68645b'), '55514a', .35 * noise(.08, 1.3))
    trowel = abs(np.sin((cells(.55, .9)[0][..., 0]) * pi / .02)) ** 6 * ss(.4, .9, noise(.4))
    z += .35 * trowel
    walk = rank(noise(1.5, 2.2) + .12 * noise(.12, 1.5))
    a = mix(a, '8e897c', .35 * ss(.6, 1, walk))                                # polished pale by feet
    a = mix(a, '3d392f', .6 * ss(.35, 0, walk))                                # and black where none go
    wet, line = tide(rank(noise(1, 2.3) + .1 * noise(.1, 1.6)), .78, .02)
    a = mix(mix(a, '2b2924', .7 * wet), '1f1b14', .5 * line)
    for t, c in ((.9, '1c1a17'), (.94, '3a2c1c')):
        s, _ = tide(rank(noise(.35, 2.1) + .12 * noise(.03, 1.3)), t)
        a = mix(a, c, .6 * s * ss(.1, .6, noise(.06)))
    gum = np.zeros((PH, PW), 'f4')
    for x, y in R.random((26, 2)) * W:
        d = np.hypot((X - x + W / 2) % W - W / 2, (Y - y + H / 2) % H - H / 2) / R.uniform(.011, .022)
        gum = np.maximum(gum, ss(1.05, .85, d * (1 + .15 * noise(.03, 1.5))))
    a, z = mix(a, '25231f', .8 * gum), z + 1.2 * gum
    crack = cracks(.9, .008, .55)
    a, z = mix(a, '191713', .9 * crack), z - 3.5 * crack
    mend = ss(.018, .012, dist(cracks(1.6, .006, .3) > .5, .03) + .008 * noise(.05))
    a, z = mix(a, '8d897f', .7 * mend * (1 - crack)), z + .9 * mend
    spall = eaten(rank(noise(.3, 1.9) + .3 * noise(.03, 1.2) + .3 * blur(crack, .02)), .984)[0]
    a = mix(a, mix(flat('5e584c'), '8b8272', cells(.018)[0][..., 0] < .007), spall)
    z -= 4 * spall * (.6 + .4 * noise(.02, 1.2))
    r = .85 - .25 * ss(.6, 1, walk) - .62 * wet * ss(.2, .55, noise(.5, 2)) + .1 * noise(.1)
    return a, z, r


@tex(1.5)
def terrazzo():
    q = .3
    i, j = np.floor(X / q).astype(int), np.floor(Y / q).astype(int)
    e = np.minimum(np.minimum(X % q, q - X % q), np.minimum(Y % q, q - Y % q))
    tone = R.random((5, 5))[j, i]
    a = mix(flat('85806f'), '6d685a', tone)
    for size, gap in ((.022, .0026), (.011, .0018)):                           # marble chip, two grades
        d, n = cells(size)
        pick = R.random(20000)[n]
        chip = ss(gap * .6, gap, d[..., 1] - d[..., 0]) * (pick < (.5 if size > .02 else .8))
        a = mix(a, ramp(R.random(20000)[n], '2e2b28', 'a69c86', '6d655a', '8f6250', 'b3aa96', '4a4640', '9a917c'), chip)
    z = .9 * tone + .12 * noise(.02, 1.2) + 1.6 * noise(.9, 2.4)
    walk = rank(noise(1.4, 2.2) + .1 * noise(.1, 1.5))
    a = mix(a, '746a55', .5 * ss(.5, 1, walk))
    grime = ss(.45, .0, walk)
    a = mix(a, '2e281d', .55 * grime + .5 * np.exp(-e / .012) * noise(.2))
    a = mix(a, '1c1813', ss(.0028, .0014, e))
    crack = cracks(.55, .005, .42)
    a, z = mix(a, '15120e', .9 * crack), z - 1.6 * crack - 1.2 * ss(.003, .001, e)
    wet, line = tide(rank(noise(.7, 2.3) + .08 * noise(.06, 1.5)), .86, .02)
    a = mix(mix(a, '3a3226', .5 * wet), '261c10', .6 * line)
    r = .24 + .4 * ss(.4, .95, walk) + .3 * grime - .16 * wet + .4 * crack + .1 * noise(.05)
    return a, z, r


def rust(size=1.):
    """Scale over pits: (colour, height mm)."""
    f = noise(.25 * size, 1.5)
    a = ramp(.75 * f + .25 * noise(.02, .9), '20140e', '3c2114', '6b361a', '8a4c22', '5a2e18', 'a0652f')
    return a, 1.3 * noise(.03 * size, 1.4) - 1.6 * ss(.8, .97, noise(.02 * size, 1.1))


@tex(1, metal=.1)
def metal_paint():
    a = mix(flat('6e7471'), '585e59', noise(.8, 2, sy=2))
    peel = .04 * (noise(.012, 1.4))
    loss = rank(noise(.4, 1.9) + .32 * noise(.04, 1.3))
    c1, c2 = eaten(loss, .925, .945)
    ra, rz = rust()
    weep = drips(60, .45, .007, at=c2, wander=.3)
    dirt = drips(60, .9, .02, wander=.4)
    a = mix(a, '3a3a33', .5 * dirt)
    a = mix(a, '5e3518', .85 * weep)
    a = mix(mix(a, '7a3b28', c1), ra, c2)                                      # red oxide, then what it was meant to stop
    rim = blur(c1, .004) * (1 - c1)
    a = mix(a, '4a2c18', .8 * rim)
    knocks = strokes(arcs(40, .16, curl=.2), R.uniform(.001, .003, 40))
    a = mix(a, '9a9c96', .6 * knocks)
    z = peel + 2.4 * noise(.3, 2.3) - .5 * c1 + c2 * (.6 * rz - .2) + 1.6 * rim - .25 * knocks
    r = .36 + .18 * noise(.3) + .2 * dirt + .45 * c1 + .15 * weep - .1 * knocks
    return a, z, r


@tex(1, metal=.25)
def metal_rust():
    a, z = rust()
    plate = rank(noise(.3, 1.8) + .2 * noise(.03, 1.2))
    p1, p2, p3 = eaten(plate, .38, .62, .8)                                    # scale comes off in sheets
    a = mix(a, '2c1a12', .55 * (1 - p1)) * (1 + .18 * p2 - .3 * p3)[..., None]
    edge = blur(p1, .003) * (1 - p1) + blur(p2, .003) * (1 - p2)
    a = mix(a, 'a8662c', .5 * edge)
    run = drips(70, .8, .012, wander=.5)
    a = mix(a, 'a05a22', .45 * run)
    a = mix(a, '18100c', .5 * drips(30, .7, .016))
    paint = eaten(rank(noise(.5, 2) + .2 * noise(.04, 1.2)), .93)[0]
    a = mix(a, '6d7068', .85 * paint)
    z += -1.1 * (p1 + p2 + p3) + 2 * edge + .8 * paint
    r = .9 - .12 * p2 - .35 * run * noise(.2) - .4 * paint
    return a, z, r


@tex(1, metal=1)
def metal_brushed():
    line = noise(.02, .8, sx=60) - .5
    a = flat('9a9a94') * (1 + .16 * line + .12 * (noise(.9, 2, sx=3) - .5))[..., None]
    sc = strokes(arcs(120, .5, curl=.12), R.uniform(.001, .002, 120))
    keyed = strokes(arcs(26, .35, curl=.6), .0032)
    a = mix(mix(a, 'c4c4bd', .4 * sc), 'c8c6bc', .8 * keyed)
    smear = rank(noise(.35, 1.9, sy=2) + .1 * noise(.03, 1.3))
    a = mix(a, '6b675a', .55 * ss(.6, 1, smear))
    run = drips(20, .8, .012)
    a = mix(a, '55503f', .55 * run)
    spots = ss(.93, .97, noise(.02, 1.1)) * ss(.6, .9, noise(.3))
    a = mix(a, '5e4026', .8 * spots)
    z = .05 * line + 3 * noise(.4, 2.5) - .3 * keyed - .08 * sc
    r = .3 + .1 * line + .28 * ss(.55, 1, smear) + .2 * run + .15 * sc + .3 * spots
    return a, z, r


# ── The estate ───────────────────────────────────────────────────────────────────────────────────────────────
@tex(3)
def asphalt():
    d, n = cells(.017)
    stone, tone = ss(.0105, .004, d[..., 0]) * (.35 + .65 * R.random(n.max() + 1)[n]), R.random(n.max() + 1)[n]
    low = noise(1.6, 2.4)
    # a gas-board trench, filled and sealed
    q = np.maximum(abs(X - 1.0) - .42, abs(Y - 1.55) - .8) + .03 * (noise(.4, 1.9) - .5)
    fill, seal = ss(.004, -.004, q), ss(.032, .024, abs(q + .012 * (noise(.2) - .5)))
    stone = stone * (1 - .75 * seal) * (1 - .4 * fill)
    a = mix(flat('2b2b2a'), ramp(tone, '3c3c3a', '4d4c48', '63605a', '46443f'), stone)
    a = mix(a, '262625', .55 * fill + .8 * seal)
    z = 2.2 * stone + 9 * low - 5 * fill + 2.5 * seal + 1.2 * noise(.08, 1.3)
    crack = np.maximum(cracks(.8, .012, .55), cracks(.16, .007, .3) * ss(.1, .0, abs(q)))
    a, z = mix(a, '191918', crack), z - 6 * crack
    pool = rank(-blur(z, .02) + .5 * noise(.12, 1.6))
    water, damp = ss(.80, .815, pool), ss(.25, .8, pool)
    a = a * (1 - .4 * damp - .25 * water)[..., None]
    grit = ss(.6, .9, noise(.5)) * (1 - water)
    a = mix(a, '57503f', .35 * grit * noise(.03, .8))
    z = np.where(water > .5, blur(z, .03) * .15 + .85 * np.median(z[water > .5]), z)
    r = .62 - .26 * damp + .1 * grit - .12 * stone * damp
    return a, z, mix(r[..., None], np.float32(.06), water)[..., 0]


def blades(s, n, at, length, r, lean=.6, z=0.):
    """Grass: short curved strokes, tips highest, rooted where `at` is high."""
    p = at.ravel().astype('f8')
    for i in R.choice(PH * PW, n, p=p / p.sum()):
        l, t, b = length * R.uniform(.3, 1), R.uniform(0, 2 * pi), R.normal(0, lean)
        k = np.linspace(0, 1, 6)
        s.tube((i % PW) * W / PW + np.cumsum(np.cos(t + b * k)) * l / 6, (i // PW) * H / PH + np.cumsum(np.sin(t + b * k)) * l / 6,
               z + k * l * R.uniform(.1, .45), r * (1.05 - k), step=.7)


@tex(2.4)
def paving():
    q, n = .6, 4
    i, j = np.floor(X / q).astype(int), np.floor(Y / q).astype(int)
    rnd = lambda *s: R.random((n, n, *s))[j, i]
    fx, fy = X % q - q / 2, Y % q - q / 2
    e = q / 2 - np.maximum(abs(fx), abs(fy)) + .006 * (noise(.08, 1.6) - .5)
    joint = ss(.009, .005, e)
    t = rnd(2) - .5
    z = 9 * rnd() + 1000 * (fx * t[..., 0] + fy * t[..., 1]) * .028 + 2 * ss(0, .02, e) + .5 * noise(.02, 1.1)
    a = mix(ramp(rnd(), '6f6c63', '7d776a', '66645e', '857a69'), '4e4b43', .4 * noise(.2, 1.5) + .3 * ss(.05, 0, e))
    d, c = cells(.33, warp=.35)
    snap = ss(.006, .002, d[..., 1] - d[..., 0]) * (rnd() > .62)
    a, z = mix(a, '1d1b17', .9 * snap), z - 4 * snap + 3 * (rnd() > .62) * R.random(500)[c]
    gum = np.zeros((PH, PW), 'f4')
    for x, y in R.random((34, 2)) * W:
        gum = np.maximum(gum, ss(1.05, .85, np.hypot((X - x + W / 2) % W - W / 2, (Y - y + H / 2) % H - H / 2) / R.uniform(.01, .02)))
    a = mix(a, '2f2d29', .75 * gum)
    pool = rank(-blur(z, .03) + 9 * noise(.5, 2))
    damp, water = ss(.45, .85, pool), ss(.9, .915, pool)
    a *= (1 - .42 * damp)[..., None]
    moss = ss(.45, .8, noise(.35)) * np.exp(-np.maximum(e, 0) / .022) + joint * .5
    a = mix(a, mix(flat('26241d'), '3d4426', ss(.3, .8, noise(.35))), joint)
    a = mix(a, '3f4527', .8 * moss * ss(.35, .7, noise(.02, 1)))
    z = z - 7 * joint + 3 * moss * noise(.015, 1)
    s = Relief(-1)
    blades(s, 900, (joint + .02) * ss(.55, .8, noise(.5, 1.9)) + 1e-7, .085, .0022)
    g, gid = s.map('z', 'id')
    on = (g > -.5).astype('f4')
    a = mix(a, ramp(R.random(s.n)[gid], '4a4c28', '6b6338', '8a7c4c', '3a3f22'), on)
    z = z + on * (3 + 60 * np.maximum(g, 0))
    r = .82 - .35 * damp + .1 * noise(.1) - .1 * gum
    return a, z, mix(r[..., None], np.float32(.07), water * (1 - on))[..., 0]


@tex(2)
def grass():
    bald = rank(noise(.9, 2) + .25 * noise(.12, 1.6))
    mud = ss(.62, .82, bald)
    z = 14 * noise(.35, 2) + 6 * noise(.05, 1.6) * mud
    a = mix(ramp(noise(.15, 1.4), '2b2318', '3a2f20', '473a28'), '1f1a13', .5 * mud)
    s = Relief(-1)
    lay = .012 * noise(.3)
    blades(s, 9000, (1 - mud) * (.15 + noise(.12, 1.2) ** 2) + .01, .12, .0024, .5)
    g, gid = s.map('z', 'id')
    on = (g > -.5).astype('f4')
    a = mix(a, ramp(.75 * R.random(s.n)[gid] + .25 * noise(.4), '3b3a22', '56502e', '7c6e42', '9a8a5a', '4a4427'), on)
    depth = cavity(np.where(on > 0, g * 1000, 0) + z, .012, 14)
    a *= (1 - .55 * depth)[..., None]
    z += on * (4 + 550 * np.maximum(g, 0) * .1 + lay)
    pool = rank(-z + 40 * mud)
    water = ss(.93, .945, pool) * (1 - on)
    r = .86 - .3 * mud * (1 - on) + .05 * noise(.1)
    return a, z, mix(r[..., None], np.float32(.08), water)[..., 0]


@tex(1.5)
def brick():
    rows, n = 20, 7
    row, fy = np.floor(Y / H * rows).astype(int), Y / H * rows % 1
    bx = (X / W * n + row % 2 * .5) % n
    col, fx = bx.astype(int), bx % 1
    rnd = lambda *s: R.random((rows, n, *s))[row, col]
    e = np.minimum(np.minimum(fx, 1 - fx) * W / n, np.minimum(fy, 1 - fy) * H / rows) + .004 * (noise(.03, 1.4) - .5)
    m = ss(.0065, .0045, e)
    a = ramp(rnd(), '5a4330', '6d5138', '4b382b', '7a6044', '55423a', '3a302a')
    a = mix(a, '2f2822', .5 * noise(.04, 1.2) + .3 * ss(.6, 1, noise(.5)))
    z = 1.6 * rnd() + 5 * ss(0, .012, e) + .9 * noise(.012, 1) - 1000 * 0
    burnt = (rnd() > .86) * ss(.3, .7, noise(.06))
    a = mix(a, '26201d', .7 * burnt)
    spall = eaten(rank(.6 * plates(rnd() + .3 * noise(.1), .03) + .3 * noise(.05, 1.6) - m), .965)[0]
    a = mix(a, mix(flat('8a5b3c'), '6d4630', noise(.015, 1)), spall * (1 - m))
    z -= 7 * spall * (.6 + .4 * noise(.02, 1.2))
    a = mix(a, mix(flat('7d7565'), '4a443a', noise(.12, 1.5)), m)
    z = np.where(m > 0, z * (1 - m) + m * (-2 + 1.2 * noise(.012, 1)), z)
    salt = ss(.6, .95, noise(.55, 2)) * ss(.25, .75, noise(.03, 1.2))
    a = mix(a, 'a9a294', .55 * salt)
    soot = drips(60, 1.2, .03, wander=.5)
    a = mix(a, '241f1a', .55 * soot)
    moss = ss(.75, 1, noise(.6, 2)) * ss(.4, .8, noise(.02, 1.1)) * (.3 + .7 * m)
    a = mix(a, '3a4025', .8 * moss)
    r = .9 - .3 * soot * noise(.4) + .05 * salt
    return a, z + 2 * moss, r


@tex(6, 2.8)
def facade():
    up, half_x = H - Y, X % 3
    side = (X > 3).astype(int)
    a = mix(ramp(noise(.03, .9, sx=1), '6a665c', '7b766a', '5c584f', '88826f'), '55524a', .4 * noise(1.5, 2))
    z = 1.5 * noise(.03, .9) + 3 * noise(1.4, 2.4)
    slab = ss(.31, .3, up)                                                     # edge of the floor slab
    a = mix(a, mix(flat('77736a'), '5a564d', noise(.4, 1.7, sx=3)), slab)
    z += 9 * slab
    seam = np.maximum(ss(.02, .012, np.minimum(half_x, 3 - half_x)) * (1 - slab), ss(.012, .007, abs(up - .305)))
    a, z = mix(a, '1f1e1b', .9 * seam), z - 10 * seam
    # window: 1.8 x 1.25, sill at 0.95
    wx, wy = half_x - 1.5, up - 1.58
    q = np.maximum(abs(wx) - .92, abs(wy) - .64)
    frame, pane = ss(.004, -.004, q), ss(.004, -.004, np.maximum(abs(wx) - .87, abs(wy) - .59))
    bars = np.maximum(ss(.032, .026, abs(wx - .27)), ss(.026, .02, abs(wy - .3)) * (wx > .27))
    pane = pane * (1 - bars)
    paint = eaten(rank(noise(.4, 1.6) + .3 * noise(.05, 1.2)), .75)[0]
    a = mix(a, mix(flat('9a968a'), '4c4338', .8 * paint + .3 * noise(.3)), frame)
    glass = mix(flat('16181a'), '23282a', noise(.8, 2))
    folds = abs(np.sin(wx * 34 + 3 * noise(.5, 2, sy=3))) ** .6
    net = np.where(side == 0, ss(.62, .55, abs(wx + .25) * 1.0) * (wx < .25), ss(.02, .06, wy - .12 + .05 * wx)) # a net; a blind that never went back up
    a = mix(a, mix(glass, mix(flat('4e4c44'), '35342f', folds), .75 * net), pane)
    z = np.where(frame > .5, -18 + 9 * (1 - pane), z)
    sill = ss(.03, .024, abs(up - .905)) * ss(1.02, 1.01, abs(wx))
    a = mix(a, '7a756a', sill)
    z = np.where(sill > .5, 22, z)
    under = ss(.88, .86, up) * ss(1.06, .95, abs(wx))
    at = np.exp(-((up - .86) / .02) ** 2) * (.25 * (abs(wx) < 1) + 3 * np.exp(-((abs(wx) - .96) / .05) ** 2))
    run = drips(130, .75, .05, at=at + 1e-9, wander=.3)
    a = mix(a, '1f1e1a', .85 * run)
    top = drips(90, 1.1, .05, at=np.exp(-((up - 2.74) / .03) ** 2) + 1e-9, wander=.3) * (1 - frame)
    a = mix(a, '33312a', .55 * top)
    rusty = drips(8, .5, .03, at=np.exp(-((up - .9) / .02) ** 2) * (abs(abs(wx) - .9) < .04) + 1e-9, wander=.2)
    a = mix(a, '6a3f20', .75 * rusty)
    r = .88 - .2 * run - .8 * pane * (1 - .0 * net) - .25 * frame * (1 - pane)
    return a, z, r


@tex(1, metal=.2)
def metal_corrugated():
    n = 13
    wave = np.cos(X * 2 * pi * n)
    z = 8 * wave + 4 * noise(.5, 2.4)
    lap = ss(.004, 0, abs(X - .5 + .001 * (noise(.2) - .5)))
    a = mix(flat('626a63'), '4d534c', noise(.8, 2, sy=2) + .1 * wave)
    ra, rz = rust()
    f = rank(noise(.5, 1.9, sy=2) + .22 * plates(noise(.1), .03) + .12 * noise(.03, 1.2) + .3 * ss(.75, 1, Y) + .3 * ss(.05, 0, Y))
    c1, c2 = eaten(f, .72, .76)
    run = drips(60, .7, .009, at=c2 + 1e-9, wander=.1)
    a = mix(a, '6b4022', .7 * run)
    a = mix(mix(a, '8d8b80', c1), ra, c2)
    a = mix(a, '2c2a24', .5 * ss(-.3, -1, wave) * noise(.3, 1.8, sy=3) + .8 * lap)
    bolts = np.zeros((PH, PW), 'f4')
    for k in range(0, n, 3):
        for y in (.08, .58):
            bolts = np.maximum(bolts, ss(.011, .009, np.hypot((X - k / n + .5) % 1 - .5, Y - y)))
    weep = drips(40, .3, .008, at=bolts + 1e-9, wander=.1)
    a = mix(mix(a, '5a3018', .8 * weep), '3a2a20', bolts)
    z += 3.5 * bolts - 3 * lap + c2 * rz - .5 * c1
    r = .42 + .18 * noise(.3) + .4 * c2 + .15 * run
    return a, z, r


@tex(1, metal=.4)
def chainlink():
    s, n = Relief(-1), 20
    for i in range(n):
        t = np.linspace(0, 1, 641)
        w = 2 * abs((t * n / 2 + .5 * (i % 2)) % 1 * 2 - 1) - 1                                    # each strand zigzags and hooks its neighbour
        w = np.clip(w * 1.06, -1, 1) * .53
        s.tube((i + .5 + w) / n, t, .002 * w, .0021)
    z, _, u, v = s.map()
    on = (z > -.5).astype('f4')
    f = rank(noise(.35, 1.8) + .3 * noise(.03, 1.1))
    a = mix(mix(flat('7d7f7a'), '5d5f5a', noise(.1)), '6b3c20', ss(.55, .75, f))
    a = mix(a, '35231a', ss(.85, .95, f))
    bags = ss(.965, .98, noise(.05, 1.6))
    r = .42 + .4 * ss(.55, .75, f)
    return a, np.where(on > 0, z * 1000, 0), r, blur(on, .0006)


# ── The control room ─────────────────────────────────────────────────────────────────────────────────────────
@tex(1)
def carpet_tile():
    i, j = (X * 2).astype(int), (Y * 2).astype(int)
    turn = (i + j) % 2
    along, across = np.where(turn, X, Y), np.where(turn, Y, X)
    rib = .5 + .5 * np.sin(across * 2 * pi * 100 + .6 * np.sin(along * 2 * pi * 60))
    fleck = noise(.008, .4)
    a = mix(flat('55575a'), '3c3e42', .5 * fleck + .5 * turn * .5)
    a = mix(a, '7a7a76', .6 * ss(.93, .97, noise(.01, .4)))
    a *= (.86 + .28 * rib)[..., None]
    e = np.minimum(abs(X % .5 - .25), abs(Y % .5 - .25))
    e = .25 - np.maximum(abs(X % .5 - .25), abs(Y % .5 - .25))
    walk = rank(noise(.9, 2.2) + .1 * noise(.08))
    a = mix(a, '46423a', .5 * ss(.5, 1, walk))
    spill, ring = tide(rank(noise(.45, 2.6) + .03 * noise(.05, 1.5)), .88, .03)
    a = mix(mix(a, '2a1f15', .55 * spill), '1a120b', .6 * ring)
    a = mix(a, '17171a', ss(.0035, .0015, e))
    lift = R.random((2, 2, 4))[j, i] ** 2
    z = 1.3 * rib * (1 - .6 * ss(.5, 1, walk)) + .5 * fleck + 5 * lift[..., 0] * np.exp(-e / .012) - 2 * ss(.003, .001, e)
    r = .95 - .1 * ss(.5, 1, walk) - .3 * spill * noise(.1)
    return a, z, r


@tex(.8)
def panel_fabric():
    n = 128
    wx, wy = np.sin(X / W * 2 * pi * n), np.sin(Y / H * 2 * pi * n)
    weave = np.where((np.floor(X / W * n * 2) + np.floor(Y / H * n * 2)) % 2 > 0, abs(wx), abs(wy))
    a = mix(flat('55616d'), '3f4a55', .6 * weave + .4 * noise(.01, .6))
    a = mix(a, '6b7074', .35 * ss(.4, 1, noise(.7, 2.2)))
    ghost = np.maximum(abs(X - .3) - .105, abs(Y - .42) - .148) < 0                                # where a rota was pinned for years
    a = mix(a, '465261', .5 * ghost)
    grease = rank(noise(.5, 2) + .1 * noise(.05))
    a = mix(a, '33352f', .5 * ss(.6, 1, grease))
    spill, ring = tide(rank(noise(.4, 2.6, sy=2) + .04 * noise(.05, 1.4)), .9, .03)
    a = mix(mix(a, '3a3226', .4 * spill), '2a2014', .6 * ring)
    pins = np.zeros((PH, PW), 'f4')
    for x, y in np.r_[R.random((26, 2)) * W, [[.2, .28], [.4, .28], [.2, .56], [.4, .56]]]:
        pins = np.maximum(pins, ss(.0022, .001, np.hypot(X - x, Y - y)))
    a = mix(a, '15171a', pins)
    z = .5 * weave + 2.5 * noise(.5, 2.4) - 1.2 * pins
    return a, z, .93 - .2 * ss(.6, 1, grease) - .1 * spill


@tex(1.2)
def ceiling_tile():
    q = .6
    i, j = (X / q).astype(int), (Y / q).astype(int)
    fx, fy = X % q - q / 2, Y % q - q / 2
    e = q / 2 - np.maximum(abs(fx), abs(fy))
    rnd = lambda *s: R.random((2, 2, *s))[j, i]
    bar = ss(.0125, .0115, e)
    fissure = ss(.86, .9, np.where(rnd() > .5, noise(.03, 1.2, sx=3), noise(.03, 1.2, sy=3))) * ss(.2, .6, noise(.1))
    pin = ss(.0022, .0012, cells(.012)[0][..., 0])
    a = mix(flat('b0ab9c'), 'a39c86', .5 * rnd() + .5 * noise(.7, 2))
    a = mix(a, '4e4a40', .75 * fissure + .55 * pin)
    leak = rank(noise(.8, 2.6) + .03 * noise(.06, 1.5) + .3 * (rnd() > .7))
    for t, k in ((.74, .6), (.82, .75), (.9, .9)):
        wet, line = tide(leak, t, .015)
        a = mix(mix(a, '8a6c3e', .3 * wet), '4c3215', k * line)
    a = mix(a, '2a271d', .85 * spots(.02, ss(.9, 1, leak)))
    sag = np.cos(fx / q * pi) * np.cos(fy / q * pi) * rnd()
    z = 14 * sag - 1.6 * fissure - .8 * pin + .3 * noise(.01, 1)
    a = mix(a, mix(flat('a6a294'), '6a4a2c', .8 * ss(.72, .9, leak) * noise(.05)), bar)
    a = mix(a, '35322b', ss(.0035, .0015, abs(e - .0135)) * (.4 + .6 * noise(.2)))
    z = np.where(bar > .5, 16, z)
    r = np.where(bar > .5, .45, .94) - .25 * ss(.8, 1, leak)
    return a, z, r


@tex(2.5)
def plasterboard():
    a = mix(flat('aba695'), '9a9480', .6 * noise(1.6, 2.2))
    j = abs((X + .625) % 1.25 - .625)                                          # taped joints every 1.25
    band = ss(.13, .05, j + .03 * noise(.3))
    a = mix(a, 'b5b1a4', .45 * band)
    z = .9 * band + .3 * noise(.02, 1.1) + 2 * noise(1.1, 2.4) - 1.1 * cracks(.5, .003, .3) * (j < .02)
    a = mix(a, '6a6455', .5 * ss(.002, 0, abs((X + .625) % 1.25 - .625 + .004 * (noise(.4, sy=.5) - .5))) * ss(.4, .7, noise(.6)))
    for x in (.02, .625, 1.23, 1.87, 2.48):
        for y in np.arange(.15, 2.5, .3):
            d = np.hypot((X - x + W / 2) % W - W / 2, Y - y - R.normal(0, .01))
            pop = ss(.016, .008, d) * (R.random() > .45)
            z += .9 * pop
            a = mix(a, '7d7768', .35 * ss(.004, .001, abs(d - .013)) * (pop.max() > 0))
    rub = strokes(arcs(80, .7, (-.12, .12), .12), R.uniform(.004, .014, 80)) * ss(.25, .6, noise(.05, 1.2))
    a = mix(a, '34322d', .55 * rub * ss(.3, .7, noise(1, 2, sx=3)))
    dirt = rank(noise(1.2, 2, sx=2) + .1 * noise(.1))
    a = mix(a, '7a725e', .5 * ss(.55, 1, dirt))
    tack = np.zeros((PH, PW), 'f4')
    for x, y in R.random((9, 2)) * (W - .5):
        for dx, dy in ((0, 0), (.21, 0), (0, .3), (.21, .3)):
            tack = np.maximum(tack, ss(1.2, .6, np.hypot(X - x - dx, Y - y - dy) / R.uniform(.006, .011)))
    a = mix(a, '6d6a55', .5 * tack)
    dent = eaten(rank(plates(noise(.6), .03) + .3 * noise(.03, 1.2)), .992)[0]
    a = mix(a, '7f6f58', dent)
    z -= 2.5 * dent
    r = .72 + .1 * noise(.2) - .2 * ss(.6, 1, dirt) - .2 * tack - .1 * rub
    return a, z, r


# ── Soft and plain ───────────────────────────────────────────────────────────────────────────────────────────
def crumple(n, k, warp=.12):
    """Folded and folded again: triangle waves at whole-tile frequencies, bent, each fading in and out. 0..1."""
    z = 0
    for _ in range(n):
        v = R.integers(-k, k + 1, 2)
        if v.any():
            p = v[0] * X / W + v[1] * Y / H + R.random() + warp * 4 * (noise(W / 2, 2.4) - .5)
            z = z + abs(2 * (p % 1) - 1) ** 1.3 / hypot(*v) * noise(W / 2, 2)
    return (z - z.min()) / np.ptp(z)


@tex(.6)
def fabric_sofa():
    crush = rank(noise(.25, 1.9) + .2 * noise(.03, 1.3))                                          # velour: every hand leaves a mark
    a = mix(flat('4a3222'), '6d4c33', .8 * ss(.2, .8, crush))
    a *= (.85 + .3 * noise(.006, .5))[..., None]
    rib = .5 + .5 * np.cos(X / W * 2 * pi * 30)
    a *= (.8 + .25 * rib)[..., None]
    worn = rank(noise(.45, 2) + .15 * noise(.03, 1.3))
    a = mix(a, '83694c', .55 * ss(.75, 1, worn))
    spill, ring = tide(rank(noise(.35, 2.5) + .04 * noise(.04, 1.4)), .87, .03)
    a = mix(mix(a, '22150d', .5 * spill), '150d08', .5 * ring)
    burn = ss(.007, .004, np.hypot(X - .43, Y - .18))
    a = mix(a, '0b0806', burn)
    z = 1.6 * rib * (1 - .6 * ss(.75, 1, worn)) + .8 * crush + 3 * noise(.4, 2.4) - 2 * burn
    return a, z, .9 - .22 * ss(.5, 1, crush) - .15 * spill


@tex(1)
def fabric_sheet():
    c = crumple(16, 5)
    z = 16 * c + .3 * noise(.01, 1)
    a = mix(flat('aaa491'), '948c76', .6 * noise(.8, 2) + .3 * cavity(z, .02, 5))
    stripe = ss(.35, .5, abs((X * 20) % 1 - .5) * 1.0) * .5 + ss(.42, .46, abs((X * 20 + .25) % 1 - .5))
    a = mix(a, '74808a', .3 * stripe)
    f = rank(noise(.7, 2.6) + .025 * noise(.05, 1.5))
    for t, k, col in ((.58, .5, '8d7a4e'), (.72, .65, '7c6538'), (.86, .8, '5c3d22')):              # sweat, and sweat, and not sweat
        wet, line = tide(f, t, .02)
        a = mix(mix(a, col, .32 * wet), '5a4524', k * line)
    a = mix(a, '3a1712', .6 * ss(.95, 1, f))
    return a, z, .88 - .2 * ss(.7, 1, f)


@tex(.5)
def fabric_dark():
    n = 90
    tw = .5 + .5 * np.sin((X + Y) / W * 2 * pi * n)
    a = mix(flat('26262a'), '34343a', .6 * tw + .4 * noise(.01, .6))
    a = mix(a, '45423e', .4 * ss(.55, 1, noise(.3, 1.8)))
    lint = strokes(arcs(120, .02, (0, 2 * pi), 2), .0006)
    a = mix(a, '8a8478', .5 * lint)
    return a, .5 * tw + 6 * crumple(9, 4), .92 - .1 * noise(.2)


@tex(.6)
def plastic_white():
    a = mix(flat('b8b196'), '9d8b5c', .75 * noise(.7, 2.3))
    dirt = rank(noise(.35, 1.9) + .12 * noise(.03, 1.3))
    a = mix(a, '6a5c40', .5 * ss(.6, 1, dirt))
    sc = strokes(arcs(70, .2, curl=.3), .0008)
    a = mix(a, '5c5038', .5 * sc)
    run = drips(14, .5, .006)
    a = mix(a, '7a5c30', .55 * run)
    chip = eaten(rank(plates(noise(.3), .014) + .3 * noise(.02, 1.2)), .985)[0]
    a = mix(a, '33261c', chip)
    z = .1 * noise(.012, 1.2) + 1. * noise(.3, 2.4) - .5 * chip
    return a, z, .28 + .3 * ss(.5, 1, dirt) + .2 * sc + .4 * chip + .1 * run


@tex(.6)
def plastic_dark():
    a = mix(flat('262729'), '303133', noise(.3, 2))
    grain_ = noise(.007, .8)
    dust = rank(noise(.4, 2) + .1 * noise(.04))
    a = mix(a, '57534a', .45 * ss(.5, 1, dust))
    sc = strokes(arcs(80, .15, curl=.4), .0008)
    a = mix(a, '6a6862', .45 * sc)
    grease = ss(.7, .95, noise(.2, 1.9))
    z = .22 * grain_ + .8 * noise(.3, 2.4)
    return a, z, .5 + .12 * grain_ + .3 * ss(.5, 1, dust) - .22 * grease


@tex(.5)
def wired_glass():
    n = 32
    s = Relief(-1)
    for k in range(n):
        t = np.linspace(0, W, 257)
        bend = .0007 * np.sin(t / W * 2 * pi * R.integers(1, 5) + R.uniform(0, 6))
        s.tube(t, (k + .5) / n * H + bend, .0004 * np.cos(t / W * 2 * pi * n / 2 + pi * k), .0008)
        s.tube((k + .5) / n * W + bend, t, -.0004 * np.cos(t / W * 2 * pi * n / 2 + pi * k), .0008)
    wire = blur((s.map('z')[0] > -.5).astype('f4'), .0004)
    run = drips(40, .45, .006, wander=.3)
    dirt = rank(noise(.35, 1.9) + .1 * noise(.03, 1.2))
    wipe = blur(strokes(arcs(16, .5, (-.5, .5), 1.2), .02), .003) * noise(.02, 1, sx=4)
    film = np.clip(.10 + .4 * ss(.5, 1, dirt) + .3 * run - .15 * wipe, .06, .7)
    a = mix(flat('6d6a5c'), '4a4538', noise(.2))
    a = mix(a, '2b2a27', wire)
    z = .5 * np.where(wire > .1, 1, 0) * 0 + 1.2 * noise(.05, 2.2)
    return a, z, .08 + .5 * ss(.4, 1, dirt) + .3 * run + .2 * wire, np.maximum(film, .9 * wire)


# ── The other side ───────────────────────────────────────────────────────────────────────────────────────────
def wave(n, amp, k=4):
    """A random closed wave: n samples, the ends meet."""
    t = np.linspace(0, 2 * pi, n)
    return amp * sum(R.normal() * np.sin(j * t + R.uniform(0, 2 * pi)) / j for j in range(1, k + 1))


class Loom(Relief):
    """Telephone cable, by the hundredweight. Every tube also gets a colour."""

    def __init__(s, z):
        super().__init__(z)
        s.col = []

    def lay(s, x, y, z, r, col, flat=1.):
        s.tube(x, y, z, r, flat)
        s.col.append(C(col) * R.uniform(.8, 1.12))

    def sag(s, y0, hooks, drop, z, r, col, n=240):
        """Edge to edge, slung between hooks."""
        t = np.linspace(0, hooks, n, endpoint=False)
        hy = R.normal(0, .06, hooks)
        k = t.astype(int)
        f = t - k
        y = y0 + hy[k] * (1 - f) + hy[(k + 1) % hooks] * f + 4 * drop * f * (1 - f)
        y = np.r_[y, y[0]]
        x = np.linspace(0, W, n + 1) + R.uniform(0, W)
        s.lay(x, y + wave(n + 1, .006), z + wave(n + 1, r * 1.4, 6), r, col)

    def bundle(s, x, y, z, n, rad, r, twist, cols):
        """n cables round one spine, slowly turning over each other."""
        dx, dy = np.gradient(x), np.gradient(y)
        m = np.hypot(dx, dy)
        t = np.linspace(0, 2 * pi * twist, len(x))
        for k in range(n):
            q, a = rad * np.sqrt((k + .5) / n), k * 2.4
            o = q * np.cos(a + t) + wave(len(x), .002)
            s.lay(x - dy / m * o, y + dx / m * o, z + q * np.sin(a + t), r * R.uniform(.75, 1.2), cols[R.integers(len(cols))])

    def curl(s, x, y, z, rad, r, col):
        """A handset cord: a helix round the path."""
        L = np.hypot(np.diff(x), np.diff(y)).sum()
        n = int(L / (2.1 * r) * 14)
        t = np.linspace(0, 1, n)
        x, y, z = (np.interp(t, np.linspace(0, 1, len(x)), np.broadcast_to(v, len(x))) for v in (x, y, z))
        dx, dy = np.gradient(x), np.gradient(y)
        m, p = np.hypot(dx, dy), t * L / (2.1 * r) * 2 * pi
        s.lay(x - dy / m * rad * np.cos(p), y + dx / m * rad * np.cos(p), z + rad * np.sin(p), r, col)

    def fray(s, x, y, a, n=12, l=.09, z=0.):
        """Where a cable was cut: pairs splayed out, insulation, then bare copper."""
        for _ in range(n):
            t, b, k = np.linspace(0, 1, 14), a + R.normal(0, .5), l * R.uniform(.5, 1.1)
            th = b + R.normal(0, .9) * t
            px, py, pz = x + np.cumsum(np.cos(th)) * k / 14, y + np.cumsum(np.sin(th)) * k / 14 + .02 * t ** 2, z + R.uniform(0, .03) * t
            c = R.integers(4, 10)
            s.lay(px[:c + 1], py[:c + 1], pz[:c + 1], .0028, ('6d7480', '8a6a45', '6f7a62', '9a958a', '7a4a40')[R.integers(5)])
            s.lay(px[c:], py[c:], pz[c:], .0021, 'c07a45')

    def shade(s):
        """Albedo per cable with grime along it."""
        z, i, u, v = s.map()
        col = np.array(s.col + [C('14110e')])
        a = col[i]
        n1 = noise(.3, 1.3)
        streak = n1[(u * PH / H).astype(int) % PH, (i * 61 + (v * 3).astype(int)) % PW]
        return z, i, u, v, a, streak


GREYS = '7a7a74', '6a6a66', '87867c', '5c5d5a'
CREAMS = 'b3a988', 'a3966f', 'bab39a'
BLACKS = '242424', '1c1c1d', '2c2a28'


@tex(2)
def other_cable():
    s = Loom(-.075)
    pick = lambda g=.42, c=.3: R.choice(GREYS) if (q := R.random()) < g else R.choice(CREAMS) if q < g + c else R.choice(BLACKS) if q < .94 else R.choice(('5a4a3a', '4c5648', '5a3a34'))
    for _ in range(110):
        x = R.uniform(0, W)
        s.lay(x + wave(200, .02), np.linspace(0, H, 200), -.058 + wave(200, .004), R.uniform(.005, .009), pick())
    for _ in range(120):
        s.sag(R.uniform(0, H), R.integers(2, 5), R.uniform(.02, .16), R.uniform(-.045, -.02), R.uniform(.005, .010), pick())
    for k in range(9):
        t = np.linspace(0, 1, 260)
        if k % 3:
            x, y = np.linspace(0, W, 260) + R.uniform(0, W), R.uniform(0, H) + wave(260, .13, 2)
        else:
            x, y = R.uniform(0, W) + wave(260, .1, 2), np.linspace(0, H, 260)
        s.bundle(x, y, R.uniform(-.02, .004), R.integers(12, 22), R.uniform(.022, .04), .008, R.integers(1, 3), GREYS + CREAMS + BLACKS[:1])
    for _ in range(12):
        s.sag(R.uniform(0, H), R.integers(1, 3), R.uniform(.05, .3), R.uniform(-.005, .02), R.uniform(.012, .021), R.choice(BLACKS + GREYS[:2]))
    for _ in range(5):
        t = np.linspace(0, 1, 60)
        x0, y0, l = R.uniform(0, W), R.uniform(0, H), R.uniform(.5, 1.1)
        s.curl(x0 + R.normal(0, .12) * np.sin(t * pi), y0 + l * t, .03, .0125, .0042, R.choice(('2a2928', 'a89c78', '6d6a62')))
    for _ in range(16):
        s.fray(R.uniform(0, W), R.uniform(0, H), R.uniform(.2, pi - .2), z=.015)
    for _ in range(14):
        x, y, a = R.uniform(0, W), R.uniform(0, H), pi / 2 + R.normal(0, .25)
        s.lay([x, x + .085 * cos(a)], [y, y + .085 * sin(a)], .034, .021, 'b0a27a', 0)
    z, i, u, v, a, streak = s.shade()
    z = z * 1000
    a = mix(a, '4a3d28', .55 * ss(.35, 1, streak))
    gy = blur(np.roll(z, -1, 0) - np.roll(z, 1, 0), .002)
    a = mix(a, '6d6350', .45 * ss(.3, 2.5, gy) * ss(.3, .9, noise(.4)))                           # dust on whatever faces up
    deep = np.maximum(cavity(z, .03, 38), .8 * cavity(z, .008, 14))
    a = mix(a, '15110d', .85 * deep)
    wet = np.maximum(ss(.5, .85, rank(noise(.8, 2, sy=2))), drips(70, 1.3, .03, wander=.6))
    a *= (1 - .3 * wet)[..., None]
    copper = np.array([c[0] > 150 and c[2] < 85 for c in s.col] + [False])[i]
    r = .62 - .42 * wet + .2 * deep + .12 * streak
    return a, z, np.where(copper, .25, r)


def ear(s, cx, cy, size, rot, flip, mess):
    """The ridges of an ear, in the order cartilage folds them. mess bends every control point."""
    def ridge(pts, r, z):
        p = np.array(pts, float) + R.normal(0, mess, (len(pts), 2))
        t, k = np.linspace(0, len(p) - 1, 50), np.arange(len(p))
        q = np.stack([np.interp(t, k, p[:, c]) for c in (0, 1)], -1)
        for _ in range(6):
            q[1:-1] = (q[:-2] + 2 * q[1:-1] + q[2:]) / 4
        x, y = q[:, 0] * flip * size, -q[:, 1] * size
        e = np.linspace(0, 1, 50)
        s.tube(cx + x * cos(rot) - y * sin(rot), cy + x * sin(rot) + y * cos(rot), np.interp(e, np.linspace(0, 1, len(z)), z) * size,
               np.interp(e, np.linspace(0, 1, len(r)), r) * size)
    ridge([(0, 0), (0, -.1)], [.3, .3], [-.24, -.24])                                              # the plate it stands on
    ridge([(.02, .2), (.05, 0)], [.28, .26], [-.22, -.22])
    ridge([(-.04, .02), (-.2, .1), (-.25, .27), (-.14, .44), (.05, .5), (.23, .42), (.32, .22), (.31, .02), (.22, -.17), (.12, -.32)],
          [.02, .045, .055, .06, .06, .06, .055, .05, .045, .06], [0, .04, .07, .09, .1, .1, .1, .08, .06, .02])    # helix
    ridge([(.14, -.3), (.05, -.44), (-.08, -.42), (-.13, -.28)], [.07, .11, .1, .05], [.0, .0, -.02, -.03])         # lobe
    ridge([(.0, -.2), (.13, -.12), (.18, .05), (.14, .2), (.04, .36)], [.05, .05, .05, .045, .03], [.03, .05, .06, .05, .02])   # antihelix
    ridge([(.14, .2), (.02, .25), (-.12, .24)], [.04, .035, .02], [.04, .02, 0])                   # its lower fork
    ridge([(-.2, .02), (-.17, -.08), (-.16, -.18)], [.045, .06, .04], [.02, .05, .01])             # tragus


@tex(2)
def other_skin():
    s = Loom(-.06)
    for k in range(9):
        t = np.linspace(0, 1, 240)
        s.lay(R.uniform(0, W) + wave(240, .1, 3), np.linspace(0, H, 240), R.uniform(-.045, -.02) + wave(240, .012), R.uniform(.012, .026), '000000')
    for k in range(13):
        s.sag(R.uniform(0, H), R.integers(1, 4), R.uniform(.03, .22), R.uniform(-.045, -.015), R.uniform(.010, .022), '000000')
    under = s.map('z')[0]
    e = Relief(-1)
    ears = []
    for k in range(11):
        for _ in range(80):
            x, y, l = R.uniform(0, W), R.uniform(0, H), R.uniform(.13, .27)
            if all(hypot((x - p + 1) % 2 - 1, (y - q + 1) % 2 - 1) > .62 * (l + m) for p, q, m in ears):
                break
        ears.append((x, y, l))
        ear(e, x, y, l, R.normal(0, .8), R.choice((-1, 1)), R.uniform(.0, .055))
    ez = e.map('z')[0]
    near = blur((ez > -.5).astype('f4'), .02)
    under = np.maximum(under, np.where(ez > -.5, ez - .012, -1))
    skin = shrinkwrap(under, 9 + 95 * near)
    z = skin * 1000
    pull = blur(cavity(z, .02, 9), .004)
    fine = noise(.03, 1.2, sx=3) * noise(.2) + noise(.03, 1.2, sy=3) * noise(.2)
    goose = ss(.007, .001, cells(.014)[0][..., 0]) * ss(.45, .8, noise(.5))
    z = z + .7 * fine + .7 * goose
    high = np.clip((z - blur(z, .035)) / 9, 0, 1)
    a = mix(ramp(noise(.9, 2), '9d9080', 'a89c8a', '8c8074', '988a78'), '7a6a62', .4 * noise(.12, 1.5))
    a = mix(a, 'bdb29c', .6 * high)                                            # blanched where something presses up
    a = mix(a, '74463e', .6 * pull)
    b = rank(noise(.7, 2.1) + .12 * noise(.08, 1.5))
    a = mix(a, ramp(ss(.66, 1, b), '9a9468', '7c7660', '66505a', '452f42', '33202f'), .85 * ss(.64, .78, b))
    v = Relief(0)
    for _ in range(26):
        grow(v, R.uniform(0, W), R.uniform(0, H), R.uniform(0, 2 * pi), R.uniform(.004, .007), R.uniform(.3, .7))
    vein = v.map('z')[0] * 1000
    a = mix(a, '4b5c60', .5 * np.clip(blur(vein, .004) / 2.2, 0, 1) + .35 * ss(.5, 3, vein) * ss(.2, .7, noise(.3)))
    z += .28 * blur(vein, .002)
    a = mix(a, '96554a', .45 * near * high)
    a = mix(a, '241412', .9 * cavity(z, .012, 9) ** 1.5)
    wet = np.maximum(ss(.45, .85, rank(noise(.6, 2, sy=2))), drips(60, .9, .025, wander=.7))
    a *= (1 - .15 * wet)[..., None]
    r = .5 - .27 * wet + .12 * noise(.02, 1) - .1 * pull
    return a, z, r


def grow(s, x, y, a, r, l, z=0.):
    """A vein: wanders, thins, forks."""
    n = max(4, int(l / .012))
    th = a + np.cumsum(R.normal(0, .28, n))
    px, py = x + np.r_[0, np.cumsum(np.cos(th) * l / n)], y + np.r_[0, np.cumsum(np.sin(th) * l / n)]
    s.tube(px, py, z, np.linspace(r, r * .55, n + 1))
    if r > .0016:
        for k in range(2 if R.random() < .75 else 1):
            j = n if k == 0 else R.integers(n // 3, n)
            grow(s, px[j], py[j], th[min(j, n - 1)] + R.normal(0, .3) + (.6 if k else -.3) * R.choice((-1, 1)), r * R.uniform(.55, .75), l * R.uniform(.5, .9), z)


@tex(1.5)
def other_floor():
    s = Loom(-.05)
    for _ in range(46):
        s.sag(R.uniform(0, H), R.integers(1, 3), R.uniform(-.12, .12), R.uniform(-.035, -.01), R.uniform(.007, .02), R.choice(GREYS + CREAMS + BLACKS))
    for _ in range(14):
        s.lay(R.uniform(0, W) + wave(200, .1, 3), np.linspace(0, H, 200), R.uniform(-.02, .0), R.uniform(.008, .022), R.choice(GREYS + BLACKS))
    for _ in range(9):
        s.fray(R.uniform(0, W), R.uniform(0, H), R.uniform(0, 6.28), z=0.)
    z, i, u, v, a, streak = s.shade()
    a = mix(a, '14110f', .5 + .4 * cavity(z * 1000, .02, 20))
    over = shrinkwrap(z, 14)
    net, n = Relief(-1), 24
    for k in range(n):
        t = np.linspace(0, W, 400)
        for d in (1, -1):
            x, y = t + .010 * np.sin(t / W * 2 * pi * n + pi * k) * 0, (k / n * H + d * t + wave(400, .012, 3))
            q = over[(y * PH / H).astype(int) % PH, (x * PW / W).astype(int) % PW]
            net.tube(x, y, q + .004 + .002 * d * np.cos(t / W * 2 * pi * n + 0 * k), .0042)
    nz = net.map('z')[0]
    on = nz > z
    z = np.where(on, nz, z) * 1000
    a = np.where(on[..., None], mix(flat('1b1b1c'), '2c2a28', noise(.1)), a)
    level = np.quantile(z, .3)
    pool = ss(level + 1, level - 1, z)
    z = np.maximum(z, level)
    a = mix(a, '141210', .9 * pool)
    r = np.where(on, .22 + .3 * noise(.2), .4 + .2 * streak)
    return a, z, mix(r[..., None], np.float32(.05), pool)[..., 0]


@tex(2)
def other_ceiling():
    s = Loom(-.09)
    for _ in range(170):
        n, a = 160, R.uniform(0, 2 * pi)
        t = np.linspace(0, 1, n)
        l, b = R.uniform(.6, 2.2), R.normal(0, 1.4)
        th = a + b * t + wave(n, .3, 3)
        x, y = R.uniform(0, W) + np.cumsum(np.cos(th)) * l / n, R.uniform(0, H) + np.cumsum(np.sin(th)) * l / n
        s.lay(x, y, R.uniform(-.08, -.03) + R.uniform(0, .07) * np.sin(t * pi), R.uniform(.005, .012), R.choice(GREYS + BLACKS + BLACKS + CREAMS[:2]))
    for _ in range(26):                                                        # loops that have come down
        t = np.linspace(0, 2 * pi, 200)
        q = R.uniform(.06, .22)
        s.lay(R.uniform(0, W) + q * np.cos(t) * R.uniform(.5, 1), R.uniform(0, H) + q * np.sin(t), .0 + .025 * np.sin(t + R.uniform(0, 6)), R.uniform(.006, .013), R.choice(BLACKS + GREYS + CREAMS[:1]))
    for _ in range(9):
        t = np.linspace(0, 1, 80)
        a, l = R.uniform(0, 6.28), R.uniform(.3, .8)
        s.curl(R.uniform(0, W) + l * t * cos(a), R.uniform(0, H) + l * t * sin(a) + .1 * np.sin(t * pi), .02, .0125, .0042, R.choice(('2a2928', 'a89c78', '6d6a62')))
    for _ in range(20):
        s.fray(R.uniform(0, W), R.uniform(0, H), R.uniform(0, 6.28), z=.02)
    z, i, u, v, a, streak = s.shade()
    z *= 1000
    a = mix(a, '3d3426', .6 * ss(.3, 1, streak))
    deep = np.maximum(cavity(z, .03, 40), .8 * cavity(z, .008, 14))
    a = mix(a, '110e0b', .88 * deep)
    wet = ss(.55, .85, rank(noise(.7, 2)))
    copper = np.array([c[0] > 150 and c[2] < 85 for c in s.col] + [False])[i]
    return a, z, np.where(copper, .25, .68 - .42 * wet + .2 * deep)


# ── Decals: grime ────────────────────────────────────────────────────────────────────────────────────────────
# A decal returns (colour, alpha). The colour is painted right across the sheet, never masked, so edges have no halo.
def edge(m, x=True):
    """1 inside, 0 at the border, giving out irregularly over m metres."""
    d = np.minimum(Y, H - Y) if not x else np.minimum(np.minimum(X, W - X), np.minimum(Y, H - Y))
    return ss(0, m, d - .5 * m * noise(m * 2))


@decal(1, 1.5)
def stain_drip_1():
    # a leak at the ceiling line that has come through more than once
    f = 1 - Y / .5 - (abs(X - .5) / .42) ** 2 * .8 + .55 * (noise(.35, 2.1) - .5)
    wet, l1 = tide(f, .1, .1)
    _, l2 = tide(f, .35, .06)
    side = ss(.48, .3, abs(X - .5))
    run = drips(75, 1.05, .02, at=wet * (Y < .42) * ss(0, .4, l1 + .1) + 1e-9, wander=.6) * side
    a = mix(ramp(noise(.2), '3d2a14', '4e3719', '2e2011'), '1c140b', run * .6)
    return a, np.maximum(np.maximum(.42 * wet + .4 * l1 + .3 * l2, .8 * run), 0) * side * ss(1.5, 1.3, Y)


@decal(1, 1.5)
def stain_drip_2():
    # an overflow that has run for years: soot either side, green in the wet, lime down the middle
    w = .06 + .15 * (Y / H) ** .7
    d = abs(X - .5 - .03 * (noise(.8, 2.2) - .5)) / w
    at = np.exp(-((X - .5) / .13) ** 2 - (Y / .12) ** 2)
    run = np.maximum(drips(60, 1.4, .02, at=at + 1e-12, wander=.35), .6 * drips(60, .9, .03, at=at + 1e-12, wander=.5))
    lime = drips(9, 1.3, .009, at=np.exp(-((X - .5) / .03) ** 2 - (Y / .06) ** 2) + 1e-12, wander=.2, bead=1)
    body = ss(1.25, .35, d + .5 * (noise(.12, 1.6, sy=5) - .5)) * ss(1.5, .7, Y)
    a = mix(flat('1b1b15'), '2b3018', ss(.4, .9, noise(.4, 2, sy=3)) * ss(1.1, .4, d))
    a = mix(a, 'a39d8b', .85 * lime)
    return a, np.maximum.reduce([.62 * body, .8 * run, .8 * lime]) * ss(1.5, 1.25, Y) * edge(.04) ** .5 * ss(0, .01, Y + .01)


@decal(1.5)
def stain_damp():
    f = 1 - np.hypot(X - .75, (Y - .72) * 1.15) / .62 + .42 * (noise(.5, 2.3) - .5) + .05 * (noise(.05, 1.4) - .5)
    out, body = 0, 0
    for t, k, w in ((.08, .85, .05), (.22, .5, .035), (.34, .6, .04), (.52, .4, .05)):
        wet, line = tide(f, t, w)
        out, body = np.maximum(out, k * line), np.maximum(body, wet * (.12 + .3 * t))
    m = spots(.03, ss(.35, .95, f) * (.6 + .6 * noise(.15)))
    a = mix(ramp(noise(.3), '55391a', '66471f', '45301a'), '191a13', m)
    return a, np.maximum(np.maximum(out, body), .85 * m) * edge(.06)


@decal(1)
def mould():
    f = ss(.02, .8, 1 - np.hypot(X - .5, Y - .5) / .5 + .7 * (noise(.25, 1.7) - .5))
    m = np.maximum(spots(.045, f * .9), np.maximum(spots(.022, f * .95), spots(.011, f)))
    haze = blur(m, .012)
    return mix(flat('20231a'), '34382a', noise(.03)), np.maximum(.88 * m, .7 * haze) * edge(.05)


def crackle(x, y, a, l, w, out, turn=.5, fork=.35, home=.12):
    """A crack: straight until it isn't. Appends (path, width) and forks thinner ones."""
    p, b = [(x, y)], a
    while l > 0 and w > .0008:
        s = R.uniform(.012, .05)
        b = b + R.normal(0, turn) + (a - b) * home * 3
        x, y, l = x + cos(b) * s, y + sin(b) * s, l - s
        p.append((x, y))
        if R.random() < fork * s / .04:
            crackle(x, y, b + R.choice((-1, 1)) * R.uniform(.5, 1.2), l * R.uniform(.2, .6), w * .55, out, turn, fork * .7, home)
        if len(p) > 4:                                                         # draw it in pieces so that it tapers
            out.append((p, w))
            p, w = p[-1:], w * R.uniform(.82, 1)
    if len(p) > 1:
        out.append((p, w))


def crack_decal(starts):
    out = []
    for q in starts:
        crackle(*q, out)
    core = strokes([p for p, _ in out], [w for _, w in out])
    lip = np.maximum(blur(core, .003), 0)
    chip = eaten(rank(plates(blur(core, .012) + .035 * noise(.05), .014)), .965)[0]
    a = mix(flat('8d8676'), '6e6757', noise(.03))
    a = mix(a, '120f0c', np.maximum(core, ss(.35, .8, lip)))
    halo = blur(core, .02)
    return a, np.maximum.reduce([core, .75 * ss(.1, .5, lip), .8 * chip, .5 * halo * noise(.1)]) * edge(.04)


@decal(1)
def crack_1():
    return crack_decal([(.42, .03, pi * .5, 1.1, .011)])


@decal(1)
def crack_2():
    c = [(.5, .5, k * 2 * pi / 7 + R.normal(0, .3), R.uniform(.28, .5), R.uniform(.004, .008)) for k in range(7)]
    return crack_decal(c)


BLOOD = '2a0806', '430d0a', '5a1510'


@decal(1.2, .6)
def blood_smear():
    # a hand that slid along the wall
    t = np.linspace(0, 1, 40)
    drop = .16 * t ** 1.6
    m, u = np.zeros((PH, PW), 'f4'), np.clip((X - .14) / .95, 0, 1)
    for k, (o, w, l) in enumerate(((-.115, .034, .95), (-.06, .04, 1), (.0, .04, .93), (.055, .032, .8), (.1, .07, .55))):
        p = np.c_[.16 + .92 * l * t, .26 + o * (1 - .25 * t) + drop + wave(40, .003)]
        m = np.maximum(m, blur(strokes([p], w), .006))
    palm = ss(1.05, .7, np.hypot((X - .17) / .11, (Y - .27) / .15) + .3 * (noise(.08) - .5))
    dry = noise(.04, 1.1, sx=16)
    m = np.maximum(m * ss(0, .3, 1.12 - u - .75 * dry * ss(.02, .5, u)), palm * ss(.05, .4, noise(.05, 1.3) + .3))
    run = drips(9, .26, .008, at=palm * (Y > .3) * (Y < .4) + 1e-9, wander=.3, bead=1)
    a = ramp(np.clip(m * .8 + .3 * dry, 0, 1), '6a2016', *BLOOD[::-1])
    return a, np.maximum(ss(.1, .6, m) * (.6 + .35 * m), .9 * run) * edge(.03)


@decal(1.2)
def blood_pool():
    q = np.hypot((X - .58) / .43, (Y - .6) / .36) + .6 * (noise(.45, 2.4) - .5)
    q = np.minimum(q, np.hypot((X - .86) / .2, (Y - .36) / .16) + .5 * (noise(.3, 2.2) - .5))
    for _ in range(26):
        b, l = R.uniform(0, 2 * pi), R.uniform(.38, .56)
        q = np.minimum(q, np.hypot(X - .6 - cos(b) * l, Y - .58 - sin(b) * l) / R.uniform(.004, .016))
    inside = ss(1.01, .985, q)
    rim = inside * np.exp(-(1 - np.minimum(q, 1)) / .035)
    a = mix(mix(flat('2c0807'), '1a0504', ss(.8, .3, q)), '4a120c', .75 * rim)
    return a, np.maximum(inside * (.93 - .15 * rim), .35 * ss(1.12, 1, q)) * edge(.04)


@decal(.8, 2.4)
def blood_drag():
    c = .4 + .07 * np.sin(Y * 2.6 + .4) + .02 * np.sin(Y * 9)
    d = (X - c) / .2
    dry = noise(.05, 1.1, sy=22)
    along = Y / H
    m = ss(1.05, .75, abs(d) + .25 * (noise(.12, 1.6, sy=4) - .5)) * ss(0, .35, .35 + along - .85 * dry)
    for o in (-.55, .5):                                                       # heels
        m = np.maximum(m, ss(.13, .06, abs(d - o)) * ss(0, .3, .8 - .8 * dry + .3 * along))
    m = np.maximum(m, ss(1, .9, np.hypot(d * .95, (Y - 2.08) / .22) + .5 * (noise(.2, 2) - .5)))
    a = ramp(np.clip(m * .7 + .35 * dry, 0, 1), '64201a', *BLOOD[::-1])
    return a, ss(.08, .7, m) * (.5 + .42 * along) * ss(0, .5, Y + .2 * dry) * edge(.04)


def hand(cx, cy, size, rot, flip, slide=0., slip=pi / 2):
    """Where a hand actually touches: pads, not an outline. Optionally dragged."""
    pads = [(.12, -.17, .10, .17, .1), (-.12, -.15, .11, .18, -.35), (0, .09, .2, .062, 0), (.0, -.02, .1, .06, 0)]
    for x, a, l, w in ((-.15, .13, .40, .052), (-.05, .02, .45, .055), (.06, -.09, .41, .052), (.16, -.25, .32, .044)):
        for k, e in ((.27, .085), (.55, .08), (.87, .078)):
            pads.append((x - np.sin(a) * l * k, .13 + np.cos(a) * l * k, w, e, a))
    for k, e in ((.35, .09), (.8, .085)):
        pads.append((-.23 - .24 * k, -.06 + .22 * k, .055, e, .85))
    m = np.zeros((PH, PW), 'f4')
    n = 10 if slide else 1
    for j in range(n):
        dx, dy = X - cx - cos(slip) * slide * j / n, Y - cy - sin(slip) * slide * j / n
        u, v = (dx * cos(rot) + dy * sin(rot)) * flip / size, (dx * sin(rot) - dy * cos(rot)) / size
        q = np.full((PH, PW), 9., 'f4')
        for x, y, w, h, a in pads:
            q = np.minimum(q, np.hypot(((u - x) * cos(a) + (v - y) * sin(a)) / w, ((v - y) * cos(a) - (u - x) * sin(a)) / h))
        m = np.maximum(m, ss(1.12, .7, q) * (1 - .75 * j / n))
    return m


@decal(1)
def hand_prints():
    m = np.zeros((PH, PW), 'f4')
    for k in range(17):
        s = .17 * R.uniform(.88, 1.12) if k else .1                            # one of them is small
        x, y = (R.uniform(.17, .83), R.uniform(.2, .8)) if k else (.62, .78)
        h = hand(x, y, s, R.normal(0, .35), R.choice((-1, 1)), R.choice((0, 0, .06, .16)), pi / 2 + R.normal(0, .25))
        m = 1 - (1 - m) * (1 - h * R.uniform(.35, .85))
    m = m * (.35 + .75 * noise(.03, 1.2)) + .16 * blur(m, .03)
    return mix(flat('2c2416'), '3e3320', noise(.1)), np.clip(m * .8, 0, .8) * edge(.05)


@decal(.5)
def knuckle_dents():
    a, al = mix(flat('3a2a1c'), '241810', noise(.02)), np.zeros((PH, PW), 'f4')
    for k, x in enumerate((.12, .25, .375)):
        y = .17 + R.normal(0, .008)
        t, r = np.arctan2(Y - y, X - x), np.hypot(X - x, (Y - y) * .92)
        q = r / (.031 * (1 + .25 * (noise(.05) - .5)))
        star = np.zeros((PH, PW), 'f4')
        out = []
        for j in range(7):
            crackle(x + .02 * cos(j * .9), y + .02 * sin(j * .9), j * .9 + R.normal(0, .25), R.uniform(.02, .05), .0022, out, .3, .2)
        star = strokes([p for p, _ in out], [w for _, w in out])
        a = mix(a, '0c0806', ss(1.0, .3, q))
        a = mix(a, '7d6d52', .8 * ss(.1, .0, abs(q - 1.05)) * ss(-.3, .8, np.sin(t)))              # the lower lip catches light
        al = np.maximum.reduce([al, .95 * ss(1.12, 1, q), .85 * star, .3 * ss(2.1, 1, q)])
        a = mix(a, '0f0a07', star)
    at = np.exp(-((Y - .2) / .008) ** 2) * (np.minimum.reduce([abs(X - x) for x in (.12, .25, .375)]) < .018)
    wet = drips(16, .3, .0055, at=at + 1e-9, wander=.25, bead=1)
    a = mix(a, '1e0c08', .8 * wet)
    return a, np.maximum(al, .8 * wet) * edge(.03)


@decal(1.5)
def puddle():
    q = np.hypot((X - .72) / .55, (Y - .78) / .42) + .75 * (noise(.6, 2.4) - .5)
    q = np.minimum(q, np.hypot((X - 1.12) / .22, (Y - .38) / .16) + .6 * (noise(.35, 2.3) - .5))
    a = mix(flat('1a1914'), '0f0f0d', ss(1, .6, q))
    return a, np.maximum(.8 * ss(1.0, .985, q) * (.82 + .18 * ss(1, .7, q)), .42 * ss(1.18, 1, q + .2 * (noise(.05) - .5))) * edge(.06)


@decal(.4, 2)
def footprints_wet():
    al = np.zeros((PH, PW), 'f4')
    for k in range(4):
        x, y, f = .2 + (-1) ** k * .085, .25 + .5 * k, (-1) ** k
        dx, dy = (X - x) * f, Y - y
        a = .10
        u, v = dx * cos(a) + dy * sin(a), dy * cos(a) - dx * sin(a)
        fore = np.hypot((u + .004) / .056, (v + .058) / .1)
        heel = np.hypot(u / .041, (v - .108) / .052)
        waist = np.maximum(abs(u - .004) / .034, abs(v - .04) / .06)
        q = np.minimum(np.minimum(fore, heel), waist)
        lug = ss(.25, .45, abs((v * 1.0 + abs(u) * .55) / .019 % 1 - .5) * 2) * ss(.0025, .005, abs(u))
        part = noise(.09, 1.6)
        al = np.maximum(al, ss(1.03, .97, q) * (.38 + .5 * lug) * ss(.0, .3, part + .12 * (3 - k)))
    drops = ss(1.05, .9, blots(26, .012, .003, .1))
    al = np.maximum(al, .6 * drops * ss(.2, .1, abs(X - .2)))
    return mix(flat('14130f'), '201e18', noise(.1)), al * .9 * edge(.02, x=True)


def scatter(n, size, shapes, spread=.5):
    """Cut-outs dropped at random, wet and dark: polygons with a midrib. Returns colour and alpha."""
    im = Image.new('RGBA', (PW, PH), (40, 30, 20, 0))
    d, k = ImageDraw.Draw(im), PW / W
    for _ in range(n):
        x, y = np.clip(R.normal(.5, spread * .42, 2), .06, .94) * (W, H)
        s, a = size * R.uniform(.55, 1.15), R.uniform(0, 2 * pi)
        shape, cols = shapes[R.integers(len(shapes))]
        p = shape() * s
        rot = np.array([[cos(a), sin(a)], [-sin(a), cos(a)]])
        p = (p @ rot + (x, y)) * k
        c = C(cols[R.integers(len(cols))]) * R.uniform(.7, 1.15)
        d.polygon([tuple(v) for v in p + 3], (12, 10, 8, 150))                 # the damp it lies in
        d.polygon([tuple(v) for v in p], tuple(int(v) for v in c) + (255,))
        rib = (np.array([[-.5, 0], [.62, .02]]) * s @ rot + (x, y)) * k
        d.line([tuple(v) for v in rib], tuple(int(v * .6) for v in c) + (255,), 3)
        for side in (-1, 1):
            for j in (-.2, .05, .28):
                v = (np.array([[j, 0], [j + .16, side * .2]]) * s @ rot + (x, y)) * k
                d.line([tuple(q) for q in v], tuple(int(q * .72) for q in c) + (255,), 2)
    a = np.asarray(im, 'f4')
    return a[..., :3], a[..., 3] / 255


def sycamore():
    t = np.linspace(-pi, pi, 90)
    r = .34 + .2 * abs(np.cos(t * 2.5)) ** 1.2 + .03 * np.cos(t * 21)
    r *= 1 - .45 * np.exp(-((abs(t) - pi) / .35) ** 2) + .1 * np.cos(t)
    return np.c_[r * np.cos(t), r * np.sin(t)] * (1, R.uniform(.7, 1.05))


def ovate():
    t = np.linspace(0, 1, 26)
    w = .27 * np.sin(pi * t ** .8) ** .9 * R.uniform(.7, 1.1) * (1 + .06 * np.sin(t * 60))
    return np.r_[np.c_[t - .5, w], np.c_[t - .5, -w][::-1]]


@decal(1.5)
def leaves():
    c, al = scatter(75, .11, [(sycamore, ('5a4023', '6b4a26', '46321e', '7a5a2e')), (sycamore, ('4a3620', '3a2c1c')), (ovate, ('6e5628', '54401f', '3c2e1a'))], .55)
    c = c * (.75 + .45 * noise(.03, 1.3))[..., None]
    return c, al


@decal(1)
def litter():
    k = PW / W
    im = Image.new('RGBA', (PW, PH), (60, 56, 48, 0))
    d = ImageDraw.Draw(im)
    def poly(pts, col, x, y, a, s=1.):
        q = np.array(pts, float) * s @ np.array([[cos(a), sin(a)], [-sin(a), cos(a)]]) + (x, y)
        d.polygon([tuple(v * k) for v in q + .004], (10, 9, 8, 140))
        d.polygon([tuple(v * k) for v in q], tuple(int(v) for v in C(col)) + (255,))
        return q
    spot = lambda: (*np.clip(R.normal(.5, .22, 2), .1, .9), R.uniform(0, 2 * pi))
    for _ in range(3):                                                         # newspaper, gone to pulp
        x, y, a = spot()
        w, h = R.uniform(.08, .14), R.uniform(.06, .1)
        n = 9
        rim = [(-w, -h + R.normal(0, .008)), *[(-w + 2 * w * t, -h + R.normal(0, .01)) for t in np.linspace(.1, .9, n)], (w, -h), *[(w + R.normal(0, .01), -h + 2 * h * t) for t in np.linspace(.1, .9, n)], (w, h),
               *[(w - 2 * w * t, h + R.normal(0, .012)) for t in np.linspace(.1, .9, n)], (-w, h)]
        poly(rim, '8f8a78', x, y, a)
        for r in np.arange(-h + .015, h - .01, .009):
            l = np.array([[-w + .012, r], [w * R.uniform(.5, .9), r]]) @ np.array([[cos(a), sin(a)], [-sin(a), cos(a)]]) + (x, y)
            d.line([tuple(v * k) for v in l], (70, 67, 60, 255), 3)
    for col, band in (('6a2a24', 'a39c88'), ('3c5a44', '9a9484')):              # crisp packets
        x, y, a = spot()
        p = [(-.07, -.045), (-.03, -.055), (.02, -.047), (.07, -.052), (.076, -.01), (.066, .048), (.01, .054), (-.03, .046), (-.072, .05), (-.062, .0)]
        poly(p, col, x, y, a)
        poly([(-.03, -.03), (.035, -.026), (.03, .024), (-.034, .02)], band, x, y, a + .05)
        poly([(-.012, -.05), (-.004, -.05), (.006, .05), (-.004, .05)], '1e1c1a', x, y, a + .3, .8)
    x, y, a = spot()                                                           # a can somebody trod on
    poly([(-.05, -.034), (.0, -.026), (.05, -.036), (.057, 0), (.05, .034), (.004, .024), (-.05, .036), (-.058, 0)], '7d7f80', x, y, a)
    poly([(-.03, -.028), (.0, -.024), (.03, -.029), (.03, .028), (.0, .022), (-.03, .029)], '5a2a28', x, y, a)
    poly([(-.056, -.02), (-.05, -.03), (-.045, 0), (-.05, .03), (-.056, .02)], '4a4b4c', x, y, a)
    for _ in range(24):                                                        # fag ends
        x, y, a = spot()
        l = R.uniform(.012, .03)
        poly([(0, -.004), (l, -.004), (l, .004), (0, .004)], '9a9484', x, y, a)
        poly([(-.02, -.0042), (0, -.0042), (0, .0042), (-.02, .0042)], '8a5f34', x, y, a)
        poly([(l, -.004), (l + .004, -.003), (l + .004, .003), (l, .004)], '1a1816', x, y, a)
    for _ in range(5):                                                         # till receipts, bottle tops
        x, y, a = spot()
        poly([(-.025, -.04), (.02, -.043), (.024, .03), (-.02, .045)], '9c978a', x, y, a, R.uniform(.5, 1))
        x, y, a = spot()
        poly([(.015 * cos(t), .015 * sin(t)) for t in np.linspace(0, 6.28, 14)], R.choice(('6a6a68', '5a2622', '4a4438')), x, y, a)
    c = np.asarray(im, 'f4')
    a = c[..., :3] * (.62 + .5 * noise(.025, 1.4))[..., None]
    a = mix(a, '2a241a', .5 * ss(.5, .9, noise(.2)))
    return a, c[..., 3] / 255


@decal(1)
def oil():
    q = np.hypot((X - .47) / .3, (Y - .5) / .26) + .6 * (noise(.35, 2.2) - .5)
    for _ in range(30):
        x, y = np.clip(R.normal((.55, .5), .19), .07, .93)
        q = np.minimum(q, np.hypot(X - x, Y - y) / R.uniform(.004, .028))
    sheen = ramp((q * 3 + noise(.3)) % 1, '1a1714', '211c20', '1c2020', '1f1f17')
    a = mix(sheen, '0e0d0b', ss(1, .5, q))
    return a, np.maximum(.9 * ss(1, .93, q), .5 * ss(1.35, .95, q + .25 * (noise(.04) - .5))) * edge(.05)


@decal(.5, 3)
def tyre():
    u = (X - .25 - .012 * np.sin(Y * 1.4)) / .092
    rib = ss(.1, .2, abs((u * 2.5) % 1 - .5) * 1.0)
    lug = ss(.18, .32, abs(((Y + abs(u) * .03) / .034) % 1 - .5)) * (abs(u) > .55) + (abs(u) <= .55) * ss(.12, .2, abs(((Y - u * .02) / .028) % 1 - .5))
    dust = noise(.1, 1.3, sy=5)
    al = ss(1.06, .98, abs(u)) * (.3 + .7 * rib * lug) * ss(.05, .6, dust + .1) * ss(0, .7, Y) * ss(3, 2.2, Y)
    return mix(flat('17150f'), '2a251a', noise(.3)), .72 * al


@decal(2, .5)
def grime_edge():
    up = H - Y
    f = up + .16 * (noise(.35, 1.7) - .5)
    base = ss(.36, .0, f) ** 1.7
    splash = drips(30, .12, .012) * ss(.3, .1, up)
    fluff = ss(.72, .9, noise(.03, 1.1, sx=2)) * ss(.07, .02, up)
    a = mix(ramp(noise(.3), '1c1811', '2a2318', '15130f'), '4a4436', .6 * fluff)
    return a, np.clip(.9 * base + .12 * splash * base + .4 * fluff, 0, .95) * ss(0, .06, Y)


@decal(1)
def blob():
    return flat('000000'), .82 * np.clip(1 - np.hypot(X - .5, Y - .5) / .5, 0, 1) ** 1.4 * 1.15


# ── Decals: handwriting ──────────────────────────────────────────────────────────────────────────────────────
# One stroke alphabet for spray, nail, biro and crayon: points on a 4 x 6 grid, y down, strokes split by |.
GLYPH = dict(A='06 20 46|14 34', B='00 06|00 30 41 42 33 03|33 44 45 36 06', C='41 30 10 01 05 16 36 45', D='00 06|00 20 42 44 26 06', E='40 00 06 46|03 33',
             F='40 00 06|03 33', G='41 30 10 01 05 16 36 45 43 23', H='00 06|40 46|03 43', I='20 26', J='40 45 36 16 05', K='00 06|40 03 46', L='00 06 46',
             M='06 00 23 40 46', N='06 00 46 40', O='20 01 05 16 36 45 41 20', P='06 00 30 41 42 33 03', Q='20 01 05 16 36 45 41 20|24 47', R='06 00 30 41 42 33 03|23 46',
             S='41 30 10 01 02 13 33 44 45 36 16 05', T='00 40|20 26', U='00 05 16 36 45 40', V='00 26 40', W='00 16 22 36 40', X='00 46|40 06', Y='00 23 40|23 26', Z='00 40 06 46')
GLYPH.update({'0': '20 01 05 16 36 45 41 20', '1': '11 20 26', '2': '01 10 30 41 42 06 46', '3': '01 10 30 41 42 33 44 45 36 16 05', '4': '30 04 44|30 36', '5': '40 00 02 32 43 45 36 06',
              '6': '40 12 04 05 16 36 45 44 33 13 04', '7': '00 40 16', '8': '13 01 10 30 41 33 13 05 16 36 45 33', '9': '46 34 41 30 10 01 02 13 42', '!': '20 24|26 26', '.': '26 26',
              '-': '03 43', ':': '22 22|25 25', "'": '20 21', ' ': ''})


def write(text, x, y, h, wild=.05, slant=0., gap=.32):
    """Text as polylines in metres, top left at x, y, letters h high. Nobody writes the same letter twice."""
    out, u = [], h / 6
    for ch in text:
        a, k, dy = R.normal(0, wild), 1 + R.normal(0, wild), R.normal(0, wild * h)
        for stroke in GLYPH[ch].split('|') if ch != ' ' else ():
            q = np.array([(int(t[0]), int(t[1])) for t in stroke.split()], float) + R.normal(0, wild * 3, (len(stroke.split()), 2))
            for _ in range(2 if len(q) > 3 else 1):                            # round the corners off
                q = np.r_[q[:1], np.stack([.75 * q[:-1] + .25 * q[1:], .25 * q[:-1] + .75 * q[1:]], 1).reshape(-1, 2), q[-1:]]
            q = (q - (2, 3)) * u * k * (.86, 1)
            q = np.c_[q[:, 0] * cos(a) - q[:, 1] * sin(a) - q[:, 1] * slant, q[:, 0] * sin(a) + q[:, 1] * cos(a)]
            out.append(q + (x + 2 * u, y + 3 * u + dy))
        x += u * (4 * .86 + 6 * gap) * (.55 if ch in "I!.':1" else .8 if ch == ' ' else 1)
    return out


def across(text, w, h, **k):
    """write(), centred on (0, 0) and squeezed to width w."""
    q = write(text, 0, 0, h, **k)
    lo, hi = min(p[:, 0].min() for p in q), max(p[:, 0].max() for p in q)
    return [(p - ((lo + hi) / 2, h / 2)) * (w / (hi - lo), 1) for p in q]


def move(paths, x, y):
    return [p + (x, y) for p in paths]


def spray(paths, width, col, run=26):
    """A can held too close: a dense core, a soft edge, speckle past that, and it runs."""
    core = strokes(paths, width * .72)
    soft = np.clip(blur(core, width * .13) * 1.15, 0, 1)
    mist = blur(core, width * .55)
    heavy = ss(.55, .95, blur(core, width * .3)) * ss(.35, .8, noise(.12))
    drip = drips(run, .28 * H, width * .13, at=heavy * (Y < .72 * H) + 1e-9, wander=.25, bead=1.1) if run else 0
    al = np.maximum.reduce([soft * (.82 + .18 * noise(.02)), .75 * mist * (R.random((PH, PW)) < mist * .9), .9 * drip + 0 * soft])
    return mix(flat(col), C(col) * .72, noise(.05)), al


@decal(2, .8)
def graffiti_heard():
    q = move(across('WE ALL', 1.05, .3, wild=.045), .72, .22) + move(across('HEARD', 1.5, .34, wild=.05), 1.08, .58)
    a, al = spray(q, .05, 'b3ada0', 34)
    scrub = strokes(arcs(22, .5, (-.4, .4), 1.5, y=(.5, .9), x=(.4, .95)), .05)          # somebody from the council had a go at it
    return a, al * (1 - .45 * blur(scrub, .01) * noise(.03, 1, sx=5)) * edge(.02)


@decal(1.4, .7)
def graffiti_rang():
    a, al = spray(move(across('SHE', .74, .27, wild=.05), .5, .19) + move(across('RANG', 1.08, .29, wild=.05), .74, .5), .042, '1c1a1a', 30)
    return a, al * edge(.02)


@decal(1)
def graffiti_tag():
    q = move(across('KEZ', .62, .36, wild=.09, slant=.25, gap=.1), .47, .42)
    t = np.linspace(0, 1, 40)
    q += [np.c_[.14 + .74 * t, .74 - .1 * t + .035 * np.sin(t * 9)], np.c_[.88 - .5 * t, .64 + .16 * t]]
    q += [np.array([(.66, .17), (.7, .07), (.75, .16), (.8, .06), (.84, .17)])]
    q += move(write('31', 0, 0, .1, wild=.05), .78, .76)
    a, al = spray(q, .026, '232026', 14)
    return a, al * edge(.02)


@decal(.5, .3)
def scratch_quiet():
    # over and over, with the end of a key
    def scored(text, x, y, w, h, passes, wide):
        return [(p + R.normal(0, .0011, p.shape), wide * R.uniform(.6, 1.1)) for _ in range(passes) for p in move(across(text, w, h, wild=.05), x, y)]
    faint = []
    for k in range(9):
        faint += scored(('WHEN DID IT GO QUIET', 'GO QUIET', 'WHEN'), 0, 0, 1, 1, 0, 0) if False else scored(R.choice(('WHEN DID IT GO QUIET', 'WHEN DID IT', 'GO QUIET')), R.uniform(.15, .35), .03 + .03 * k, R.uniform(.2, .4), .022, 1, .0009)
    deep = scored('WHEN DID IT', .245, .095, .4, .078, 3, .0021) + scored('GO QUIET', .255, .205, .34, .085, 4, .0023)
    f, d = (strokes([p for p, _ in q], [w for _, w in q]) for q in (faint, deep))
    lip = np.clip(blur(d, .0012) * 1.6, 0, 1)
    a = mix(mix(flat('2a2723'), '6d6a62', .8 * f), '9a978c', d * (.5 + .5 * noise(.02)))
    return a, np.maximum.reduce([.95 * d, .55 * f * noise(.06), .6 * lip]) * edge(.01)


# ── Decals: signs and paper ──────────────────────────────────────────────────────────────────────────────────
FONTS = '/usr/share/fonts/truetype/'
BOLD, SANS, MONO, SERIF = 'liberation/LiberationSans-Bold', 'liberation/LiberationSans-Regular', 'liberation/LiberationMono-Bold', 'liberation/LiberationSerif-Bold'


class Print:
    """Flat artwork in metres on the current sheet."""

    def __init__(s, col):
        s.im = Image.new('RGB', (PW, PH), tuple(int(v) for v in C(col)))
        s.d, s.k = ImageDraw.Draw(s.im), PW / W

    def box(s, x0, y0, x1, y1, col, r=0, line=None, w=0):
        rgb = lambda c: c and tuple(int(v) for v in C(c))
        s.d.rounded_rectangle([x0 * s.k, y0 * s.k, x1 * s.k, y1 * s.k], r * s.k, rgb(col), rgb(line), max(1, round(w * s.k)) if line else 0)

    def poly(s, pts, col):
        s.d.polygon([(x * s.k, y * s.k) for x, y in pts], tuple(int(v) for v in C(col)))

    def disc(s, x, y, r, col, ry=None):
        ry = ry or r
        s.d.ellipse([(x - r) * s.k, (y - ry) * s.k, (x + r) * s.k, (y + ry) * s.k], tuple(int(v) for v in C(col)))

    def line(s, pts, col, w):
        s.d.line([(x * s.k, y * s.k) for x, y in pts], tuple(int(v) for v in C(col)), max(1, round(w * s.k)), 'curve')

    def text(s, x, y, t, h, col='1c1b19', font=BOLD, fit=None, at='mm', lead=1.2):
        """h: type size in metres; fit: the width it must not pass. Several lines are several calls down the page."""
        for j, l in enumerate(t.split('\n')):
            f = ImageFont.truetype(f'{FONTS}{font}.ttf', h * s.k)
            if fit and f.getlength(l) > fit * s.k:
                f = ImageFont.truetype(f'{FONTS}{font}.ttf', h * s.k * fit * s.k / f.getlength(l))
            s.d.text((x * s.k, (y + j * h * lead) * s.k), l, tuple(int(v) for v in C(col)), f, at)

    def pixels(s):
        return np.asarray(s.im, 'f4').copy()


def sheet_of(r=.0, wob=.0):
    """Alpha for a rectangular thing with corners of radius r whose edge is not quite true."""
    m = .0015 * max(W, H)
    q = np.minimum(np.minimum(X, W - X), np.minimum(Y, H - Y)) - m + (wob * (noise(.05) - .5) if wob else 0)
    if r:
        cx, cy = np.maximum(r - np.minimum(X, W - X), 0), np.maximum(r - np.minimum(Y, H - Y), 0)
        q = np.minimum(q, r - np.hypot(cx, cy) - m)
    return ss(0, W / PW * 2.5, q), q


def paper(a, tint='c9c2ac', folds=(), damp=.8, dirt=.5):
    """What years on a wall do to a printed sheet."""
    alpha, e = sheet_of(0, .0012)
    s = max(W, H)
    a = a * (C(tint) / 200)[None, None]
    a = mix(a, C(tint), .12 + .16 * noise(s, 2.2))                             # ink fades
    for ax, at in folds:
        d = (X - at * W if ax == 'x' else Y - at * H) + .002 * s * (noise(s / 3) - .5)
        a = mix(a, 'e0dccd', .55 * ss(.004 * s, 0, abs(d)) * ss(.2, .6, noise(s / 12)))
        a *= (1 - .10 * ss(.06 * s, 0, d) * (d > 0))[..., None]
    f = rank(noise(s, 2.5) + .5 * Y / H + .05 * noise(s / 14, 1.4))
    wet, line = tide(f, damp, .03)
    a = mix(mix(a, '8d7748', .35 * wet), '5a4320', .6 * line)
    a = mix(a, '4a4130', dirt * (.6 * np.exp(-np.maximum(e, 0) / (.02 * s)) * noise(s / 8) + .3 * ss(.75, 1, noise(s / 4))))
    a *= (.94 + .1 * noise(s / 90, .8))[..., None]
    return a, alpha


def enamel(a, r=.02, screws=(), rust_at=.955, sun=.2, back='4a2e1c'):
    """A painted metal sign after thirty winters."""
    alpha, e = sheet_of(r)
    s = max(W, H)
    a = mix(a, 'a8a594', sun * (.5 + .6 * noise(s / 2, 2)))
    bias = .28 * np.exp(-np.maximum(e, 0) / (.012 * s))
    for x, y in screws:
        bias = bias + .3 * np.exp(-np.hypot(X - x, Y - y) / (.012 * s))
    c1, c2 = eaten(rank(.4 * noise(s / 5) + .3 * plates(noise(s / 8), s / 60) + .08 * noise(s / 60, 1.2) + bias), rust_at, rust_at + .012)
    weep = drips(26, H * .5, s * .004, at=c2 + 1e-9, wander=.2)
    a = mix(a, '6d4526', .55 * weep)
    a = mix(mix(a, '8a8577', c1), ramp(noise(s / 30, 1.2), '2e1a10', back, '6b3c1e'), c2)
    dirt = drips(50, H * .8, s * .008, at=np.exp(-Y / (.15 * H)) + 1e-9, wander=.3)
    a = mix(a, '35332a', .4 * dirt + .3 * ss(.7, 1, Y / H + .3 * noise(s / 4)))
    a = mix(a, '3c4428', .35 * ss(.65, 1, noise(s / 4)) * np.exp(-np.maximum(e, 0) / (.05 * s)))
    for x, y in screws:
        d = np.hypot(X - x, Y - y)
        a = mix(a, '6a665c', ss(.0075, .006, d))
        a = mix(a, '1a1613', ss(.0012, .0004, abs(Y - y + .4 * (X - x))) * ss(.006, .005, d))
    return a, alpha


@decal(1.6, .6)
def sign_nightjar():
    p = Print('24382d')
    p.box(.025, .025, 1.575, .575, None, .02, 'b5b09c', .008)
    p.text(.09, .22, 'NIGHTJAR HOUSE', .165, 'c2bda9', fit=1.03, at='lm')
    p.box(1.17, .135, 1.175, .305, 'b5b09c')
    p.text(1.36, .22, '1\u201398', .165, 'c2bda9', at='mm')
    p.box(.09, .355, 1.51, .36, 'b5b09c')
    p.text(.09, .44, 'DUNMERE ESTATE', .085, 'c2bda9', SANS, at='lm')
    p.text(1.51, .44, 'Dunmere Homes', .045, 'a19c8a', SANS, at='rm')
    return enamel(p.pixels(), .03, [(.06, .06), (1.54, .06), (.06, .54), (1.54, .54)], .958)


@decal(.6, .4)
def sign_noball():
    p = Print('b9b5a4')
    p.box(.012, .012, .588, .388, None, .012, '7a2620', .012)
    p.text(.3, .128, 'NO BALL', .115, '1d1c1b', fit=.5)
    p.text(.3, .245, 'GAMES', .115, '1d1c1b', fit=.5)
    p.text(.3, .338, 'BY ORDER   DUNMERE HOMES', .023, '7a2620', fit=.5)
    a, alpha = enamel(p.pixels(), .018, [(.03, .2), (.57, .2)], .965)
    for x, y in ((.21, .25), (.36, .1), (.4, .29), (.13, .11)):                # what the ball did instead; or an airgun
        d = np.hypot(X - x, Y - y)
        a = mix(mix(a, '5d3a22', ss(.011, .006, d)), '1c1410', ss(.004, .0025, d))
    return a, alpha


@decal(.8, 1.1)
def board_appeal():
    p = Print('c4a92c')
    p.box(0, 0, .8, .19, '1d2f55')
    p.text(.4, .098, 'POLICE', .16, 'c9c8c0', fit=.62)
    for k in range(17):
        for j in range(2):
            p.box(k * .05, .19 + j * .03, k * .05 + .05, .22 + j * .03, ('c9c8c0', '1d2f55')[(k + j) % 2])
    p.text(.4, .305, 'WITNESS APPEAL', .075, '1b1a17', fit=.7)
    p.box(.05, .355, .75, .36, '1b1a17')
    p.text(.4, .425, 'SERIOUS INCIDENT HERE', .07, '1b1a17', fit=.7)
    p.box(.05, .475, .75, .645, 'cbc7b4', .008)
    p.text(.4, .522, '17 NOVEMBER', .07, '1b1a17', fit=.6)
    p.text(.4, .598, '03.00 \u2013 05.30', .07, '1b1a17', fit=.6)
    p.text(.4, .72, 'DID YOU SEE OR', .068, '1b1a17', fit=.7)
    p.text(.4, .795, 'HEAR ANYTHING?', .068, '1b1a17', fit=.7)
    p.box(0, 1.0, .8, 1.1, '1d2f55')
    p.text(.4, 1.036, 'IN CONFIDENCE', .034, 'c9c8c0', fit=.7)
    p.text(.4, 1.073, 'Incident Room  01632 960317', .03, 'c9c8c0', fit=.7)
    a = p.pixels()
    biro = [q + R.normal(0, .0006, q.shape) for _ in range(3) for q in move(across('YES', .15, .062, wild=.03), .45, .89)]
    a = mix(a, '1e2440', .92 * strokes(biro, .0032))
    a = mix(a, 'a39b72', .22 * noise(.8, 2.2) + .1)
    mud = ss(.35, 0, H - Y + .3 * (noise(.12, 1.4) - .5)) * ss(.35, .8, noise(.04, 1.2)) + .6 * ss(1.05, .95, blots(50, .012, .002, .2)) * (Y > .6)
    a = mix(a, '3d3322', .8 * mud)
    run = drips(40, .7, .008, at=np.exp(-Y / .2), wander=.3)
    a = mix(a, '4a4530', .4 * run)
    alpha, e = sheet_of(.02)
    a = mix(a, '2a2719', .5 * np.exp(-np.maximum(e, 0) / .012) * noise(.1))
    return a, alpha


@decal(.21, .3)
def notice_lift():
    p = Print('c8c4b4')
    p.box(0, 0, .21, .044, '24382d')
    p.text(.105, .0155, 'DUNMERE HOMES', .0165, 'c8c4b4', fit=.18)
    p.text(.105, .033, 'NOTICE TO RESIDENTS', .0105, 'c8c4b4', fit=.18)
    p.text(.105, .067, 'The lift is', .0165, font=SANS)
    p.text(.105, .092, 'OUT OF SERVICE', .024, '7a1f1a', fit=.185)
    p.box(.014, .112, .196, .1132, '1c1b19')
    p.text(.014, .127, 'If you require assistance\nplease call the number\nbelow and hold.', .0142, at='lm', font=SANS, lead=1.25)
    p.text(.105, .191, '01632 960317', .0225, fit=.18)
    p.text(.014, .222, 'An engineer is on the way.', .0142, at='lm', fit=.182)
    p.box(.014, .241, .196, .2418, '1c1b19')
    p.text(.014, .257, 'Issued:  17 NOVEMBER', .0105, font=MONO, at='lm', fit=.13)
    p.text(.014, .275, 'Signed for the Housing Officer', .0075, font=SANS, at='lm')
    a = p.pixels()
    a = mix(a, '2b3050', .85 * strokes(move(write('NIGHTJAR', 0, 0, .009, wild=.09, slant=.3, gap=.05), .118, .268), .0007))
    return paper(a, 'c6bd9f', [('y', .5)], .74)


@decal(.21, .3)
def notice_a():
    p = Print('c8c4b4')
    p.box(0, 0, .21, .05, '5a2622')
    p.text(.105, .025, 'NOISE NUISANCE', .024, 'c8c4b4', fit=.185)
    p.text(.105, .072, 'Is a neighbour keeping you up?', .0135, fit=.185)
    p.text(.014, .098, 'Before you ring us, please:', .0118, font=SANS, at='lm')
    for k, t in enumerate(('Wait until the morning.', 'Turn up your own television.', 'Ask whether somebody else\nwill have reported it already.')):
        p.text(.02, .119 + .02 * k, f'{k + 1}', .0135, '5a2622', at='lm')
        p.text(.036, .119 + .02 * k, t, .0125, font=SANS, at='lm', fit=.165)
    p.box(.014, .191, .196, .236, '5a2622', .003)
    p.text(.105, .2135, 'MOST NOISE\nSTOPS BY ITSELF', .0165, 'c8c4b4', at='mm', fit=.17) if False else (p.text(.105, .204, 'MOST NOISE', .0172, 'c8c4b4', fit=.17), p.text(.105, .223, 'STOPS BY ITSELF', .0172, 'c8c4b4', fit=.17))
    p.text(.105, .262, 'DUNMERE HOMES', .0125, '24382d')
    p.text(.105, .278, 'Tenancy Services', .009, '24382d', SANS)
    return paper(p.pixels(), 'c4b893', [('y', .33), ('y', .66)], .8)


@decal(.21, .3)
def notice_b():
    p = Print('c8c4b4')
    p.text(.105, .032, 'WHO IS AT', .029, fit=.18)
    p.text(.105, .064, 'YOUR DOOR?', .029, fit=.18)
    p.box(.0, .086, .21, .142, '24382d')
    p.box(.032, .096, .062, .132, 'c8c4b4', .002)                              # a door, a chain, an ear of a caller
    p.box(.036, .1, .058, .132, '24382d')
    p.disc(.053, .117, .0018, 'c8c4b4')
    p.text(.136, .114, 'STOP. CHAIN. CHECK.', .015, 'c8c4b4', fit=.125)
    p.text(.014, .162, 'A genuine officer will always:', .0125, at='lm', fit=.182)
    for k, t in enumerate(('knock', 'say who they are', 'show a card', 'be happy to wait')):
        p.box(.018, .1765 + .0165 * k, .0255, .184 + .0165 * k, None, 0, '1c1b19', .0009)
        p.text(.034, .1805 + .0165 * k, t, .0125, font=SANS, at='lm')
    p.text(.105, .257, 'IF YOU ARE NOT SURE', .0125, '7a1f1a', fit=.182)
    p.text(.105, .272, 'DO NOT MAKE A SOUND', .0145, '7a1f1a', fit=.182)
    p.text(.105, .289, 'DUNMERE HOMES', .008, '24382d')
    a = p.pixels()
    ticks = [np.array([(.0185, .18), (.021, .1835), (.028, .174)]) + (0, .0165 * k) for k in (0, 1)]
    a = mix(a, '232c55', .9 * strokes(ticks, .0011))
    return paper(a, 'bfb8a2', [('x', .5)], .86)


@decal(.42, .6)
def poster_smile():
    # one enormous halftone mouth and the boom of a headset
    a = flat('b9b3a2')
    u, v = (X - .21) / .165, (Y - .235) / .165
    curve = -.34 * (1 - u * u) + .17                                           # the line the teeth hang from
    top = -.36 * (1 - u * u) ** 1.0 - .10 * np.exp(-((abs(u) - .2) / .17) ** 2) + .05 * np.exp(-(u / .08) ** 2)
    corner = ss(1.03, .97, abs(u))
    lip_t, lip_b = v + .17 - top - .17, v
    up_edge = -.42 * (1 - u ** 2) + .05 * np.exp(-(u / .1) ** 2)
    in_top, in_bot, low_edge = -.2 * (1 - u ** 2), .34 * (1 - u ** 2), .56 * (1 - u ** 2) ** .8
    lips = ss(-.01, .01, v - up_edge) * ss(.01, -.01, v - low_edge) * corner
    mouth = ss(-.008, .008, v - in_top) * ss(.008, -.008, v - in_bot) * ss(.93, .9, abs(u))
    tw = .118 * (1 - .22 * abs(u))
    tooth = abs((u / tw + .5) % 1 - .5) * 2
    bite = .1 * (1 - u ** 2)
    teeth = mouth * np.maximum(ss(.93, .8, tooth) * ss(.012, .03, abs(v - bite)), 0)
    face = .34 + .28 * np.hypot(u * .6, v * .8) - .1 * np.exp(-((np.hypot(u, v * 1.2) - 1.05) / .2) ** 2)
    tone = np.clip(face, 0, .75)
    tone = tone * (1 - lips) + lips * (.66 + .14 * abs(v) - .34 * np.exp(-((v - .43) / .05) ** 2 - (u / .4) ** 2))
    tone = tone * (1 - mouth) + mouth * .97
    tone = tone * (1 - teeth) + teeth * (.05 + .3 * u * u + .12 * ss(.6, 1, tooth))
    mic = np.hypot((u - .92) / .24, (v - .74) / .13)
    boom = ss(.05, .035, abs(np.hypot(u - .3, v + .55) - 1.45)) * (u > .85) * (v < .75)
    tone = np.maximum(tone, np.maximum(ss(1.03, .97, mic) * (.86 + .1 * np.sin(u * 160) * np.sin(v * 160)), .93 * boom))
    c, k = .7071, 150
    dot = (np.cos((X * c + Y * c) * 2 * pi * k) + np.cos((X * c - Y * c) * 2 * pi * k)) / 4 + .5
    pic = mix(flat('c0b9a6'), '4c2a34', ss(-.12, .12, tone - dot))
    pic = mix(pic, '8a3a3c', .55 * lips * (1 - mouth))
    a = np.where((Y < .455)[..., None], pic, a)
    p = Print('000000')
    p.im = image(a)
    p.d = ImageDraw.Draw(p.im)
    p.box(0, .455, .42, .6, '4c2a34')
    p.text(.21, .492, 'CALLERS CAN', .046, 'c0b9a6', fit=.36)
    p.text(.21, .537, 'HEAR YOU SMILE', .046, 'c0b9a6', fit=.36)
    p.text(.21, .579, 'Smile before you dial.  Smile before you pick up.', .012, 'a39c8b', SANS, fit=.36)
    return paper(p.pixels(), 'c4beac', [('y', .5), ('x', .5)], .9, .35)


@decal(.42, .6)
def poster_seconds():
    p = Print('b9b3a2')
    p.box(0, 0, .42, .43, '3d4a45')
    p.disc(.21, .235, .158, '1e2321')
    p.box(.192, .045, .228, .085, '1e2321')
    p.box(.18, .034, .24, .052, '1e2321', .004)
    p.disc(.21, .235, .143, 'c0baa8')
    wedge = [(.21, .235)] + [(.21 + .134 * sin(t), .235 - .134 * cos(t)) for t in np.linspace(0, 2 * pi * 168 / 300, 60)]          # 2 m 48 s of a five-minute dial
    p.poly(wedge, '8a3a34')
    for k in range(60):
        t, l = k * pi / 30, .014 if k % 12 == 0 else .009 if k % 6 == 0 else .005
        p.line([(.21 + .137 * sin(t), .235 - .137 * cos(t)), (.21 + (.137 - l) * sin(t), .235 - (.137 - l) * cos(t))], '1e2321', .003 if k % 12 == 0 else .0016)
    for k in range(5):
        t = k * 2 * pi / 5
        p.text(.21 + .107 * sin(t), .235 - .107 * cos(t), str(k or 5), .026, '1e2321')
    t = 2 * pi * 168 / 300
    p.line([(.21 - .02 * sin(t), .235 + .02 * cos(t)), (.21 + .128 * sin(t), .235 - .128 * cos(t))], '1e2321', .005)
    p.disc(.21, .235, .009, '1e2321')
    p.text(.21, .472, 'EVERY SECOND', .046, '2a2f2d', fit=.37)
    p.text(.21, .519, 'COUNTS', .054, '8a3a34', fit=.37)
    p.box(.025, .551, .395, .5525, '2a2f2d')
    p.text(.21, .572, 'Target handling time:  under 3 minutes', .0145, '2a2f2d', SANS, fit=.36)
    return paper(p.pixels(), 'c4beac', [('y', .5)], .84, .4)


@decal(.4, .16)
def exit_sign():
    p = Print('2c6b45')
    w = 'c6cbb8'
    p.box(.014, .014, .142, .146, w, .003)                                     # the doorway, and him in it
    p.box(.056, .026, .13, .146, '2c6b45')
    man = lambda pts, t: p.line(pts, w, t)
    p.disc(.103, .043, .0098, w)
    p.poly([(.088, .058), (.106, .055), (.099, .093), (.082, .090)], w)
    man([(.091, .061), (.074, .070), (.066, .086)], .0085)
    man([(.104, .060), (.116, .075), (.127, .071)], .0085)
    man([(.094, .089), (.107, .103), (.103, .125), (.112, .127)], .0105)
    man([(.086, .089), (.078, .108), (.058, .112), (.054, .121)], .0105)
    p.box(0, .146, .4, .16, '2c6b45')
    p.text(.268, .08, 'FIRE EXIT', .05, w, fit=.215)
    a = p.pixels()
    a = mix(a, 'a3a489', .1 + .15 * noise(.2, 2))
    alpha, e = sheet_of(.004)
    a = mix(a, '2b2a20', .55 * np.exp(-np.maximum(e, 0) / .008) * noise(.05) + .35 * ss(.7, 1, noise(.08)))
    dead = ss(1, .8, blots(9, .003, .001, .2))                                 # flies, in the bottom of the box
    return mix(a, '17150f', .9 * dead * (Y > .12)), alpha


@decal(.3)
def clock_face():
    p = Print('bdb596')
    for k in range(60):
        t, l = k * pi / 30, .013 if k % 5 == 0 else .007
        p.line([(.15 + .139 * sin(t), .15 - .139 * cos(t)), (.15 + (.139 - l) * sin(t), .15 - (.139 - l) * cos(t))], '1d1c1a', .0042 if k % 5 == 0 else .0018)
    for k in range(1, 13):
        t = k * pi / 6
        p.text(.15 + .107 * sin(t), .15 - .107 * cos(t), str(k), .034, '1d1c1a')
    p.text(.15, .2, 'QUARTZ', .009, '4a463c', SANS)
    a, r = p.pixels(), np.hypot(X - .15, Y - .15)
    a = mix(a, '8d7748', .3 * noise(.25, 2.2) + .45 * ss(.11, .147, r))
    wet, line = tide(rank(noise(.25, 2.5) + .8 * Y / H), .8, .02)
    a = mix(mix(a, '7a6436', .3 * wet), '4e3a1c', .5 * line)
    a = mix(a, '4a4436', .5 * spots(.008, .35 * noise(.1)))
    return a, ss(.1485, .147, r)


@decal(.1, .13)
def photo_cat():
    # flash photograph: a basin, two taps, and the management
    s = Loom(-.03)
    cx, cy = .05, .068
    r = np.maximum(np.hypot((X - cx) / .037, (Y - cy) / .046), 0)
    basin = -.026 + .026 * ss(.55, 1.02, r) - .004 * ss(1.02, 1.12, r)
    s.z[:] = basin.ravel()
    t = np.linspace(0, 1, 120)
    a = -.5 + 5.3 * t                                                          # nose to rump, once round the plughole
    rad = .0165 + .002 * np.sin(t * 6)
    body = s.tube(cx + rad * np.cos(a) * 1.0, cy + .004 + rad * np.sin(a) * 1.22, -.012, np.interp(t, [0, .12, .3, .62, .9, 1], [.0085, .0105, .0145, .0165, .013, .007]), .95)
    tail = s.tube(cx + .0255 * np.cos(3.9 + 2.9 * t), cy + .006 + .031 * np.sin(3.9 + 2.9 * t), -.006 + .004 * t, np.interp(t, [0, 1], [.0052, .0036]))
    hx, hy = cx + .0115, cy - .0125
    head = s.tube([hx - .003, hx + .003], [hy, hy + .001], .0005, .0108, .9)
    ears = [s.tube([hx + d, hx + d * 1.7], [hy - .007, hy - .0165], [.003, .0045], [.0045, .0004], .5) for d in (-.0062, .0062)]
    muzzle = s.tube([hx - .0028, hx + .0028], [hy + .0062, hy + .0062], .0062, .0042, .8)
    paw = s.tube([hx + .012, hx + .002], [hy + .012, hy + .0145], .002, .0042)
    z, i, u, v = s.map()
    fur = noise(.0035, .9, sx=1, sy=3)
    tabby = .5 + .5 * np.sin(u * 2 * pi / .0085 + 2.2 * v * v + 3 * noise(.02))
    cat = i >= 0
    col = mix(mix(flat('b5733a'), '8a4a1e', ss(.35, .8, tabby)), 'd3a472', .55 * ss(.4, 1, abs(v)) * (i == body))
    col = mix(col, 'cfc3ac', ((i == muzzle) | (i == paw)) * .9)
    col = mix(col, 'a5634a', np.isin(i, ears) * ss(.6, 0, abs(v)))
    col *= (.82 + .36 * fur)[..., None]
    enam = mix(flat('c9c5b8'), 'a7a08c', .5 * noise(.05))
    side = mix(flat('7d8a78'), '6a7566', noise(.03))
    side = mix(side, 'a9a593', ss(.0008, .0004, abs((X + .004) % .024 - .012)) + ss(.0008, .0004, abs(Y % .024 - .012)))
    a = np.where(cat[..., None], col, np.where((r < 1.12)[..., None], enam, side))
    zz = blur(z, .0006)
    gx, gy = ((np.roll(zz, -1, k) - np.roll(zz, 1, k)) / (2 * W / PW) for k in (1, 0))
    n = 1 / np.sqrt(gx ** 2 + gy ** 2 + 1)
    a *= (.42 + .62 * np.clip(n * (1 - .35 * gx - .25 * gy), 0, 1.15))[..., None] * (1 - .55 * cavity(z, .004, .012))[..., None]
    for sg in (-1, 1):                                                         # eyes shut
        ex, ey = hx + sg * .0043, hy + .001
        d = abs(np.hypot((X - ex), (Y - ey + .0022) * 1.1) - .0028) + 9 * (Y < ey - .0002)
        a = mix(a, '3a1e0e', .9 * ss(.0006, .0002, d))
    a = mix(a, '7a4038', ss(1.1, .8, np.hypot((X - hx) / .0012, (Y - hy - .0045) / .0009)))
    for sg in (-1, 1):                                                         # taps
        tx, ty = cx + sg * .013, .0175
        d = np.hypot((X - tx) / .0048, (Y - ty) / .0048)
        a = mix(a, ramp(np.clip(.5 + (Y - ty) / .01 + .3 * np.cos(np.arctan2(Y - ty, X - tx) * 4), 0, 1), 'd8d6cc', '6d6d68', 'b5b2a6'), ss(1.05, .95, d))
        a = mix(a, C('8a2a24') if sg < 0 else C('2f4a6a'), ss(.32, .28, d))
    a *= (1.12 - .5 * np.hypot((X - .05) / .07, (Y - .06) / .09) ** 2)[..., None]
    a = mix(a, 'b8884a', .16)
    rim = np.minimum(np.minimum(X, W - X), np.minimum(Y, H - Y))
    a = np.where((rim < .0052)[..., None], C('c4bda6'), blur(a, .00022))
    a = mix(a, '6a5a3c', .3 * ss(.8, 1, noise(.06)) + .25 * np.exp(-rim / .002) * noise(.02))
    a = mix(a, 'd6cfb8', .5 * ss(.0005, 0, abs(X + .55 * Y - .135)) * ss(.02, .06, Y - .06))     # a crease
    return a, sheet_of(.001)[0]


@decal(.3, .42)
def calendar():
    # November of a year that began on a Saturday: the 17th is a Thursday, the vet is open on the 19th
    y = Y - .012
    sky = ramp(y / .1, '8a9298', 'a8a08c', 'c0a87c')
    a = sky
    for h0, amp, c0, c1 in ((.075, .02, '6a7270', '7d8078'), (.092, .016, '4e5648', '5d6048'), (.112, .012, '4a3f28', '6d5530')):
        line = h0 - amp * (np.interp(X, np.linspace(0, W, 30), .5 + wave(30, .4)[:30]))
        a = mix(a, ramp(np.clip((Y - line) / .06, 0, 1), c0, c1), ss(-.0006, .0006, Y - line))
    a = mix(a, '7d6a44', .5 * (noise(.012, .8) > .72) * ss(.1, .13, Y))
    p = Print('000000')
    p.im = image(a)
    p.d = ImageDraw.Draw(p.im)
    p.box(0, .165, .3, .42, 'c6c1b0')
    p.box(0, 0, .3, .012, 'c6c1b0')
    p.text(.15, .185, 'NOVEMBER', .024, '3a4238', fit=.26)
    x0, y0, cw, ch = .012, .213, .2760 / 7, .0375
    for k, d in enumerate('MTWTFSS'):
        p.text(x0 + (k + .5) * cw, .206, d, .009, '5a5a50')
    for n in range(1, 31):
        c, r = n % 7, (n + 0) // 7                                             # the 1st is a Tuesday
        x, yy = x0 + c * cw, y0 + r * ch
        p.box(x, yy, x + cw, yy + ch, 'cdc8b8', 0, '8a877a', .0006)
        p.text(x + .0025, yy + .0055, str(n), .0088, '7a2620' if c > 4 else '2a2a26', at='lm')
    a = p.pixels()
    def cell(n):
        return x0 + n % 7 * cw + .0025, y0 + n // 7 * ch + .012
    biro = []
    for n, rows in ((14, ('NIGHTS',)), (15, ('NIGHTS',)), (16, ('NIGHTS',)), (17, ('LAST ONE', 'THEN FOUR', 'OFF!!')), (18, ('SLEEP',)), (19, ('VET-', 'BISCUIT', '10.20'))):
        x, yy = cell(n)
        for j, w in enumerate(rows):
            big = len(rows) == 1
            q = across(w, min(cw - .006, len(w) * (.0056 if big else .0046)), .0072 if big else .0056, wild=.05)
            biro += move(q, x + cw / 2 - .0025, yy + .0065 + j * .0081)
    a = mix(a, '26305a', .92 * strokes(biro, .0009))
    x, yy = x0 + 3.5 * cw, y0 + 2.5 * ch
    t = np.linspace(0, 6.9, 60)
    rings = [np.c_[x + (.0225 + d) * np.cos(t + o) * (1 + .03 * np.sin(2 * t)), yy + (.0215 + d) * np.sin(t + o)] for d, o in ((0, 2), (.0022, 4.1))]
    a = mix(a, '7d1e1c', .9 * strokes(rings, .0013))
    holes = ss(.0022, .0016, np.hypot((X + .005) % .01 - .005, Y - .006))
    a, al = paper(a, 'c8c1aa', [], .93, .4)
    a = mix(a, '55524a', .9 * ss(.0011, .0006, abs(np.hypot((X + .005) % .01 - .005, Y - .004) - .0036)))
    return a, al * (1 - holes)


def scribble(mask, a, gap, w, jit=.0012):
    """Crayon: one zigzag line, back and forth across the shape."""
    c, s = cos(a), sin(a)
    L = hypot(W, H)
    q, k = [], 0
    for o in np.arange(-L, L, gap):
        ends = [(-L, o), (L, o + gap / 2)][::(-1) ** k]
        q += [np.linspace(ends[0], ends[1], 60)]
        k += 1
    q = np.concatenate(q)
    q = np.c_[q[:, 0] * c - q[:, 1] * s, q[:, 0] * s + q[:, 1] * c] + (W / 2, H / 2) + wave(len(q), .004, 9)[:, None] + R.normal(0, jit, q.shape)
    im = Image.new('L', (PW, PH))
    ImageDraw.Draw(im).line([tuple(v) for v in q * PW / W], 255, max(1, round(w * PW / W)))
    return np.asarray(im, 'f4') / 255 * mask


@decal(.21, .3)
def drawing():
    a, grain_ = flat('c5bfae'), noise(.0016, .5)
    def crayon(m, col, press=.9):
        nonlocal a
        a = mix(a, col, np.clip(m, 0, 1) * ss(1 - press - .25, 1 - press + .15, grain_))
    def shape(*pts):
        im = Image.new('L', (PW, PH))
        ImageDraw.Draw(im).polygon([(x * PW / W, y * PW / W) for x, y in np.array(pts) + R.normal(0, .0012, (len(pts), 2))], 255)
        return np.asarray(im, 'f4') / 255
    def oval(x, y, rx, ry):
        return ss(1.03, .97, np.hypot((X - x) / rx, (Y - y) / ry) + .08 * (noise(.03) - .5))
    ln = lambda pts, col, w=.0024, press=.95: crayon(strokes([np.array(pts, float) + R.normal(0, .0009, (len(pts), 2))], w), col, press)
    ring = lambda x, y, rx, ry, col, w=.002: ln([(x + rx * cos(t), y + ry * sin(t)) for t in np.linspace(0, 6.6, 30)], col, w)
    crayon(scribble(ss(.028, .02, Y + .008 * noise(.03)), .06, .0042, .003), '5b7fa8', .75)                  # sky lives at the top
    crayon(scribble(ss(.232, .24, Y + .006 * noise(.03)), 1.35, .0034, .0028), '4f7a3e', .8)
    crayon(scribble(oval(.188, .03, .02, .02), .7, .003, .0026), 'c9972f', .85)
    for t in np.linspace(1.4, 3.6, 6):
        ln([(.188 + .025 * cos(t), .03 + .025 * sin(t)), (.188 + .04 * cos(t), .03 + .04 * sin(t))], 'c9972f')
    # Mum: mostly jacket
    coat = shape((.050, .105), (.098, .105), (.112, .188), (.038, .188))
    for o in (.4, 1.25, .8):
        crayon(scribble(coat, o, .0028, .0027), 'd0b52a', .92)
    ln([(.050, .105), (.098, .105), (.112, .188), (.038, .188), (.050, .105)], '7a6a1c', .002)
    for y in (.142, .168):
        crayon(scribble(shape((.044, y), (.106, y), (.107, y + .008), (.042, y + .008)), .1, .0022, .002), '8d8f8c', .95)
    crayon(scribble(oval(.074, .078, .021, .023), .9, .0026, .0022), 'c79a7c', .7)
    ring(.074, .078, .021, .023, '4a3022')
    for k in range(16):
        x = .054 + .0026 * k
        ln([(x, .066 - .012 * sin((k + .5) / 16 * pi)), (x + R.normal(0, .003), .084 - .02 * sin((k + .5) / 16 * pi) + R.uniform(0, .012) * (k in (0, 1, 14, 15)))], '4a2d18', .0026)
    for x in (.067, .081):
        crayon(oval(x, .077, .0018, .0024), '1d1a18')
    ln([(.065 + .003 * k, .085 + .0055 * sin(k / 6 * pi)) for k in range(7)], '8a2a24', .002)
    for x in (.062, .088):
        ln([(x, .189), (x, .226)], '26304a', .006)
        ln([(x - .001, .227), (x + (.012 if x > .07 else -.012), .228)], '1d1a18', .0055)
    ln([(.045, .113), (.028, .14), (.024, .152)], 'd0b52a', .0065)
    # the other person: smaller, pencil, holding on
    ln([(.104, .113), (.122, .138), (.136, .148)], 'd0b52a', .0065)
    ring(.158, .124, .0145, .016, '4d4a48', .0017)
    ln([(.158, .140), (.158, .188)], '4d4a48', .002)
    dress = shape((.150, .146), (.166, .146), (.178, .196), (.138, .196))
    crayon(scribble(dress, .5, .0036, .0016), '6d5a78', .75)
    ln([(.150, .146), (.166, .146), (.178, .196), (.138, .196), (.150, .146)], '4d4a48', .0014)
    ln([(.151, .151), (.141, .149), (.136, .148)], '4d4a48', .0022)
    ln([(.166, .151), (.180, .172)], '4d4a48', .0022)
    for x in (.150, .166):
        ln([(x, .196), (x, .228), (x + .006, .229)], '4d4a48', .0022)
    for x in (.153, .163):
        crayon(oval(x, .122, .0013, .0017), '3a3836')
    ln([(.153, .1315), (.158, .1325), (.163, .1315)], '4d4a48', .0014)
    for k in range(9):
        ln([(.146 + .003 * k, .112 - .004 * sin(k / 8 * pi)), (.143 + .0038 * k, .136 if k in (0, 1, 7, 8) else .113)], '5a4028', .0018)
    ln([(.133, .146), (.139, .151)], 'c79a7c', .005)
    crayon(strokes(move(across('MY MUM', .1, .015, wild=.09), .09, .047), .0021), '7a2a4a')
    crayon(strokes(move(across('HELPS PEOPLE', .17, .0165, wild=.1), .105, .272), .0022), '7a2a4a')
    return paper(a, 'cbc4ae', [('x', .5), ('y', .34), ('y', .67)], .93, .5)


if __name__ == '__main__':
    main(sys.argv[1:])
