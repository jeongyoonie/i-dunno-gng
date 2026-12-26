"""The people and the things in Nightjar House -> assets/char/*.glb. See docs/assets.md, "Characters".

    <blender python> tools/characters.py [officer held ear]      (no names = all)

Rule for all of them: start from real anatomy, break one or two things badly, leave the rest ordinary.
"""
import sys
from body import *

OUT = f'{ROOT}/assets/char'


# ── The Officer ──────────────────────────────────────────────────────────────

def officer_body():
    face = {'head-age-incr': .4, 'head-fat-decr': 1, '*-cheek-volume-decr': 1, '*-cheek-bones-incr': .6, '*-cheek-inner-decr': .5,
            'forehead-temple-decr': .45, 'chin-height-incr': .3, 'chin-width-decr': .3, 'nose-scale-vert-incr': .3, 'nose-hump-incr': .3,
            'nose-width2-decr': .3, '*-eye-bag-incr': .6, '*-ear-scale-incr': .4, '*-ear-lobe-incr': .5, 'mouth-upperlip-volume-decr': .7,
            'mouth-lowerlip-volume-decr': .5, 'mouth-philtrum-volume-decr': .3, 'neck-scale-horiz-decr': .6, 'neck-scale-depth-decr': .5,
            'eyebrows-trans-forward': .3, 'jawOpen': .035, 'head-oval': .5, 'forehead-scale-vert-decr': .5}
    shut = {'eye-left-closure': 1, 'eye-right-closure': 1}
    D, L = {}, {'neck_01': 1.75, 'spine_03': 1.08, 'spine_01': 1.1}
    for s, k in (('l', 1), ('r', -1)):
        D.update({f'upperarm_{s}': rot(y=k * 26), f'lowerarm_{s}': rot(x=8, y=k * 8), f'thigh_{s}': rot(y=k * 3)})
        L.update({f'calf_{s}': 1.34, f'thigh_{s}': 1.14, f'lowerarm_{s}': 1.66, f'upperarm_{s}': 1.16, f'foot_{s}': 1.08})
        L.update({f'{f}_0{i}_{s}': 1.35 for f in ('index', 'middle', 'ring', 'pinky', 'thumb') for i in (1, 2, 3)})
    wide = {'eye-left-closure': -1, 'eye-right-closure': -1, 'eyeWideLeft': 2.2, 'eyeWideRight': 2.2, 'eye-left-opened-up': 1.1, 'eye-right-opened-up': 1.1}
    p = Person(macro(1, .95, .2, .03, .6), face, shut, D=D, length=L, girth={'calf_l': .92, 'calf_r': .92},
                  morphs=dict(mouth={'jawOpen': .3, 'mouthFunnel': .15, 'mouthLowerDownLeft': .3, 'mouthLowerDownRight': .3}, eyes_open=wide,
                              scream={'jawOpen': 1.2, 'mouthFunnel': .5}))
    b, k = p.pt['b'], touched('jawOpen')
    m = p.pt['m_scream']                                           # past the hinge: the whole jaw goes on down, the corners close in
    m += (k ** 1.3)[:, None] * [0, .012, -.062]
    m[:, 0] -= b[:, 0] * .42 * smooth(k, .12, .5)
    tongue = np.r_[np.zeros(13380), np.ones(226), np.zeros(len(b) - 13606)]
    m += (tongue * smooth(-b[:, 1], .06, .13))[:, None] * [0, .03, -.02]
    inside = np.maximum(p.pt['mask'][:, 5], group_points('helper-upper-teeth', 'helper-lower-teeth', 'helper-tongue'))
    p.v[:, 0] *= 1 - .16 * inside                                  # the cheeks have sunk; keep the mouth behind them
    m[:, 0] -= b[:, 0] * .35 * inside * smooth(k, .12, .5)
    p.v[:, 0] *= 1 - .15 * smooth(b[:, 2], .775, .85)              # rounder crown
    return p


def wear_away(p):
    """Years of doors: his right ear and cheek are rubbed down like a step."""
    b = p.pt['b']
    g = Geo(p.v, base()[2]).keep(group('body'))                    # indices 0..13379 are kept in order
    n = len(g.v)
    side = smooth(-b[:n, 0], .035, .062) * smooth(b[:n, 2], .60, .65) * smooth(-b[:n, 2], -.80, -.755) * smooth(-b[:n, 1], -.02, .0)
    ear = np.clip(touched('r-ear-scale-decr')[:n] * 3, 0, 1) * (b[:n, 0] < -.05)
    v = p.v[:n].copy()
    hub = v[(ear > .9) & (np.abs(b[:n, 0] + .058) < .006)].mean(0)
    v[:, 0] += ear * (hub[0] + .004 - v[:, 0]) * .62                  # flatten the shell onto the skull
    v += ear[:, None] * (hub - v) * [0, .22, .18]
    g.v = v
    v = g.smooth(.7, 14, mask=ear * .8)
    g.v = v
    v = g.smooth(.7, 10, mask=np.clip(side - ear * .3, 0, 1))
    d = v - p.v[:n]
    p.v = p.v.copy(); p.v[:n] = v
    p.pt['worn'] = np.r_[np.clip(side + ear, 0, 1), np.zeros(len(p.v) - n)][:, None]


def officer_head(p):
    """High-detail head, neck and the strip of chest the coat leaves open."""
    g = p.geo('body')
    c = g.pt['b'][g.f].mean(1)
    g = g.keep((c[:, 2] > .545) & (np.abs(c[:, 0]) < .16) | (c[:, 1] < -.045) & (c[:, 2] > .33) & (np.abs(c[:, 0]) < .125))
    g = g.subdivide(2)
    # neck: he has held his head over for years and the cords stand out
    ridge(g, [(.058, -.018, .655), (.047, -.045, .62), (.03, -.066, .575), (.012, -.078, .535)], .0075, .0055)      # sternomastoid
    ridge(g, [(.056, -.030, .652), (.050, -.038, .60), (.055, -.045, .56)], .0032, .0022)                             # jugular
    ridge(g, [(.012, -.085, .600), (.014, -.072, .570), (.016, -.082, .54)], .004, .003)
    dent(g, (0, -.072, .592), (.012, .02, .011), .008, both=False)                                                    # larynx
    dent(g, (0, -.085, .528), (.013, .02, .012), -.010, both=False)                                                   # notch
    ridge(g, [(.018, -.088, .522), (.06, -.092, .532), (.11, -.08, .552), (.15, -.05, .568)], .009, .008)             # collarbones
    dent(g, (.065, -.066, .565), (.04, .03, .014), -.012)                                                             # hollows above them
    for i, z in enumerate((.495, .465, .435, .405, .375)):                                                            # ribs beside the breastbone
        ridge(g, [(.012, -.115, z), (.05, -.13, z - .002), (.10, -.125, z + .012)], .0065, .0038)
    ridge(g, [(0, -.105, .50), (0, -.125, .44), (0, -.15, .37)], .008, -.003, both=False)
    # face: hollows a small light can fall into
    dent(g, (.047, -.118, .672), (.013, .03, .024), -.0055)                                                           # cheeks
    dent(g, (.066, -.085, .752), (.02, .02, .02), -.002)
    dent(g, (.030, -.150, .752), (.018, .02, .006), .0025)                                                            # brow
    dent(g, (.013, -.142, .735), (.006, .02, .007), -.003)                                                            # inner corners
    for k, z in enumerate((.764, .774, .785, .797)):                                                                  # forehead
        x = .042 - .004 * k
        ridge(g, [(-x, -.14, z - .004), (-.02, -.15, z + .0015), (0, -.15, z - .001), (.017, -.15, z + .002), (x + .004, -.14, z - .003)], .0021, -.0009 - .0004 * (k % 2), both=False, ends=.35)
    for a in (-.35, 0, .35, .7):                                                                                      # crow's feet
        ridge(g, [(.047, -.118, .729), (.057, -.10, .729 + .012 * a - .003)], .0011, -.0008)
    ridge(g, [(.022, -.148, .700), (.030, -.142, .683), (.034, -.135, .665), (.033, -.130, .648)], .0022, -.0022)     # nasolabial
    ridge(g, [(.004, -.158, .742), (.0055, -.157, .755)], .0016, -.001)
    return g


def officer_coat(p):
    """Traffic coat. Cut around the body with its arms out, then the arms come down and gravity does the folds.
    'pat' remembers where each point was on the pattern: seams and tape are drawn there and hang with the cloth."""
    i = p.rig.i
    arms = (('upperarm_l', (0, -38, 0)), ('upperarm_r', (0, 38, 0)), ('lowerarm_l', (-14, 0, 0)), ('lowerarm_r', (-14, 0, 0)))
    up = lambda k: p.rig.fk({b: rot(*[k * a for a in e]) for b, e in arms})
    body, w, q = p.geo('body'), p.pt['w'], Person.__new__(Person)
    q.v, q.pt, q.rig = p.rig.skin(p.v, w, *up(1)), p.pt, p.rig
    P = up(1)[1]
    t = q.geo('helper-tights')
    t = t.keep(t.v[t.f].mean(1)[:, 2] > 1.02)
    a = np.clip(t.pt['w'][:, [i(b + s) for b in ('upperarm_', 'lowerarm_', 'hand_') for s in 'lr']].sum(1), 0, 1)
    trunk = t.v[(a < .05) & (t.v[:, 2] < 1.74)]
    t.v = t.v + t.normals() * ((.016 * (1 - a) + .034 * a) * (1 - .3 * smooth(t.v[:, 2], 1.62, 1.74) * (1 - a)))[:, None]
    t.v = t.smooth(.6, 4)
    hem = .64
    g = voxel([cap(t), cap(hang(trunk, np.linspace(1.70, hem - .1, 40), lambda z: .03 + .075 * np.clip((1.45 - z) / .8, 0, 1)))], .0125)
    g.v = g.smooth(.6, 8)
    g = cut(g, g.v[:, 2] - hem)
    for s in 'lr':                                                # too short in the arm
        e, h = P[i('lowerarm_' + s)], P[i('hand_' + s)]
        d = unit(h - e)
        k = -((g.v - h) @ d) - .10
        k[np.linalg.norm(np.cross(g.v - h, d), axis=1) > .13] = 1
        g = cut(g, k)
    n = p.rig.head[i('neck_01')]
    d = unit(np.array([0, -.35, 1.]))
    k = .012 - (g.v - n) @ d
    k[np.hypot(g.v[:, 0], g.v[:, 1] - n[1]) > .16] = 1
    g = cut(g, k)
    g = biggest(cut(g, np.where(g.v[:, 1] < n[1] - .02, np.abs(g.v[:, 0]) - np.interp(g.v[:, 2], [1.60, 1.70, 1.95], [-.004, .024, .125]), 1.)))
    way = np.array([(to_path(g.v, P[[i(b + s) for b in ('upperarm_', 'lowerarm_', 'hand_')]])) for s in 'lr'])
    L = [np.linalg.norm(np.diff(P[[i(b + s) for b in ('upperarm_', 'lowerarm_', 'hand_')]], axis=0), axis=1).sum() for s in 'lr']
    left = g.v[:, 0] > 0
    g.pt = {'pat': g.v.copy(), 'w': carry(t.v, t.pt['w'], g.v), 'arm': carry(t.v, a, g.v)[:, None], 'along': np.where(left, way[0, 1] * L[0], way[1, 1] * L[1])[:, None]}
    low = body.decimate(9000)
    col = low.copy(); col.v = p.rig.skin(low.v, low.pt['w'], *up(1))
    moves = [(int(8 + 7 * j), p.rig.skin(low.v, low.pt['w'], *up(1 - j / 5))) for j in range(1, 6)]
    pin = (np.linalg.norm((g.v - n) * [1, 1, .6], axis=1) < .105) | ((np.abs(g.v[:, 0]) < .10) & (g.v[:, 2] > 1.84))
    return drape(g, [col], pin=pin, frames=66, moves=moves, mass=.7, stiff=45, bend=45, grow=.035, damp=8)


def hull(pts):
    from scipy.spatial import ConvexHull
    h = ConvexHull(pts); f = h.simplices.copy()
    flip = (np.cross(pts[f[:, 1]] - pts[f[:, 0]], pts[f[:, 2]] - pts[f[:, 0]]) * h.equations[:, :3]).sum(1) < 0
    f[flip] = f[flip][:, ::-1]
    used, f = np.unique(f, return_inverse=True)
    f = f.reshape(-1, 3)
    return Geo(pts[used], np.c_[f, f[:, 2]])


def leg_part(p, s, *bones):
    b = p.geo('body')
    return b.v[b.pt['w'][:, [p.rig.i(f'{n}_{s}') for n in bones]].sum(1) > .5]


def boot(p, s):
    """A heavy boot around the bare foot, sole on the floor."""
    f, c = leg_part(p, s, 'foot', 'ball'), leg_part(p, s, 'calf')
    m = f.mean(0); f = m + (f - m) * [1.16, 1.02, 1.08]
    u = smooth(-(f[:, 1] - m[1]), .06, .14)                       # a steel toe: broad, high and blunt
    f = m + (f - m) * np.stack([1 + .30 * u, 1 - .10 * u, 1 + 0 * u], 1)
    f = np.r_[f[f[:, 2] < .115], f[f[:, 2] < .04] * [1, 1, 0], f[(u > .5) & (u < .97)] * [1, 1, 0] + [0, 0, .062]]
    c = c[(c[:, 2] > .07) & (c[:, 2] < .33)]; o = c.mean(0) * [1, 1, 0]
    shaft = tube([np.c_[o[0] + np.cos(t) * .058, o[1] + .004 + np.sin(t) * .068, np.full(20, z)] for z in np.linspace(.34, .05, 9) for t in [np.linspace(0, 2 * np.pi, 20, endpoint=False)]])
    g = voxel([hull(f), cap(shaft)], .008)
    g.v = g.smooth(.6, 6); g.v[:, 2] -= g.v[:, 2].min()
    b = p.geo('body')
    g.pt = {'w': carry(b.v, b.pt['w'], g.v)}
    return g


def trouser(p, s):
    """Hangs straight from the thigh, too short, over the boot."""
    m = 1 if s == 'l' else -1
    pts = leg_part(p, s, 'thigh', 'calf'); pts = pts[(pts[:, 2] < 1.02) & (pts[:, 0] * m > .025)]
    zs, th, rings = np.linspace(1.0, .20, 60), np.linspace(0, 2 * np.pi, 48, endpoint=False), []
    for z in zs:                                                  # loose below the knee, tight where the coat covers it
        q = pts[np.abs(pts[:, 2] - z) < .06][:, :2]; c = q.mean(0); d = np.stack([np.cos(th), np.sin(th)], 1)
        rings.append(np.c_[c + d * np.maximum(((q - c) @ d.T).max(0) + .008 + .010 * smooth(z, .85, .6), .062 * smooth(z, .8, .6))[:, None], np.full(48, z)])
    g = tube(rings)
    n = g.normals()
    fold = noise(g.v, .16, 3 if m > 0 else 9, 2, stretch=(1, 1, 2.6)) * (.003 + .010 * smooth(np.abs(g.v[:, 2] - .66), .16, .0) + .014 * smooth(g.v[:, 2], .42, .2))
    g.v += n * fold[:, None]
    b = p.geo('body')
    g.pt = {'w': carry(b.v, b.pt['w'], g.v)}
    return g


VENT = .98
TAPE = [('z', 1.30, 1.365), ('z', 1.07, 1.135), ('z', .70, .765), ('along', .23, .29), ('along', .49, .55)]
PATCH = (.17, 1.50, 1.63)


def officer_coat_low(p, high):
    """Cuts the tape, the blank patch and the front vent into a light copy of the coat. Material 1 = tape."""
    g = high.decimate(1900)
    g.pt['lock'] = g.border()[:, None] * 1.
    ahead = lambda q, s: np.maximum(s, (q[:, 1] + .02) * 4)                                        # this line runs down the front only
    behind = lambda q, s: np.maximum(s, (.02 - q[:, 1]) * 4)
    lines = [lambda q, a, v=v, k=k: (q[:, 2] if k == 'z' else a) - v for k, *ab in TAPE for v in ab]
    lines += [lambda q, a: ahead(q, q[:, 0])]
    lines += [lambda q, a: behind(q, np.abs(q[:, 0]) - PATCH[0])] + [lambda q, a, v=v: behind(q, q[:, 2] - v) for v in PATCH[1:]]
    for f in lines:
        g, _ = split(g, f(g.pt['pat'], g.pt['along'][:, 0]))
    m = lambda a: a[g.f].mean(1)
    P, arm, along = m(g.pt['pat']), m(g.pt['arm'][:, 0]) > .5, m(g.pt['along'][:, 0])
    ax, back = np.abs(P[:, 0]), P[:, 1] > -.02
    tape = ~arm & back & (ax < PATCH[0]) & (P[:, 2] > PATCH[1]) & (P[:, 2] < PATCH[2])
    for k, a, b in TAPE:
        tape |= (~arm & (P[:, 2] > a) & (P[:, 2] < b)) if k == 'z' else (arm & (along > a) & (along < b))
    g.mat = tape.astype(int)
    left = P[:, 0] > 0
    chart = np.where(arm, 3 + left * 2 + (P[:, 1] > np.interp(along, [0, .3, .7], [0, .0, -.12])), np.where(back, 2, left * 1))
    q, n = g.pt['pat'], len(g.v)                                    # the vent: the right front edge gets its own points
    line = np.nonzero((np.abs(q[:, 0]) < 1e-5) & (q[:, 1] < -.05) & (q[:, 2] < VENT - .01))[0]
    new = np.arange(n); new[line] = n + np.arange(len(line))
    g.v, g.pt = np.r_[g.v, g.v[line]], {k: np.r_[a, a[line]] for k, a in g.pt.items()}
    g.f[~left] = new[g.f[~left]]
    w = g.pt['w']
    for _ in range(8):
        w = w + .5 * (g.graph() @ w - w)
    g.pt['w'] = w / w.sum(1, keepdims=True)
    return g, chart


def officer_collar(p, coat):
    """Folded down, wet through, lying on the shoulders."""
    from mathutils.bvhtree import BVHTree
    from mathutils import Vector
    c = p.rig.head[p.rig.i('neck_01')]
    e = coat.v[coat.border()]; e = e[(e[:, 2] > 1.80) & (np.hypot(e[:, 0], e[:, 1] - c[1]) < .17)]
    a = np.arctan2(e[:, 0], e[:, 1] - c[1]); o = np.argsort(a)                                     # 0 = nape
    f = np.radians(np.linspace(-138, 138, 25))
    r0, z0 = (np.interp(f, a[o], x[o], period=2 * np.pi) for x in (np.hypot(e[:, 0], e[:, 1] - c[1]), e[:, 2]))
    tree = BVHTree.FromPolygons(coat.v.tolist(), coat.tris().tolist())
    tip = smooth(np.abs(f), 1.4, 2.35)
    rows = []
    for dr, dz, rest in ((-.004, -.02, None), (.001, .024, None), (.012, .029, None), (.030, 0, .011), (.046, 0, .006)):
        r = r0 + dr + (tip * .022 if dr > .04 else 0)
        x, y = np.sin(f) * r, c[1] + np.cos(f) * r
        z = z0 + dz
        if rest is not None:
            for j in range(len(f)):
                h = tree.ray_cast(Vector((x[j], y[j], 2.2)), Vector((0, 0, -1)))
                z[j] = min(h[0].z + rest if h[0] else z[j], z0[j] + .03)
        rows.append(np.c_[x, y, z])
    v = np.concatenate(rows); n = len(f)
    q = [[k * n + j, k * n + j + 1, (k + 1) * n + j + 1, (k + 1) * n + j] for k in range(4) for j in range(n - 1)]
    g = Geo(v, np.array(q))
    g.pt = {'w': carry(coat.v, coat.pt['w'], v)}
    return g


def hand(p, s):
    """Hand and wrist. The right one has knocked on every door in the building."""
    i = p.rig.i; b = p.geo('body'); H = p.rig.head
    e, h = H[i('lowerarm_' + s)], H[i('hand_' + s)]
    own = b.pt['w'][:, [i(n) for n in p.rig.names if n.endswith('_' + s) and n.split('_')[0] in ('hand', 'index', 'middle', 'ring', 'pinky', 'thumb')]].sum(1)
    g = b.keep(((b.v - h) @ unit(h - e) > -.17)[b.f].all(1) & ((own + b.pt['w'][:, i('lowerarm_' + s)]) > .5)[b.f].all(1))
    hi = g.subdivide(1)
    n = hi.normals()
    k0 = [H[i(f'{f}_01_{s}')] for f in FINGERS]
    back = unit(np.cross(k0[0] - k0[3], k0[1] - h)) * (1 if s == 'l' else -1)
    back = back if back @ n[np.linalg.norm(hi.v - k0[1], axis=1).argmin()] > 0 else back
    up = n @ back
    if up[np.linalg.norm(hi.v - k0[1] - back * .012, axis=1).argmin()] < 0:
        back, up = -back, -up
    top, out = smooth(up, .1, .6), 0
    for f in FINGERS:                                              # cords from the wrist, and every joint a knob
        a, c, d = (H[i(f'{f}_0{j}_{s}')] for j in (1, 2, 3))
        r, t = to_path(hi.v, [h + (a - h) * .25, a, c])
        out = out + .0028 * np.exp(-(r / .0085) ** 2) * top * smooth(t, 0, .2)
        for q, z, m in ((a, .0042, .013), (c, .003, .009), (d, .002, .008)):
            out = out + z * np.exp(-(np.linalg.norm(hi.v - q, axis=1) / m) ** 2 * .8)
        r, t = to_path(hi.v, [h + (a - h) * .4, a]); out = out - .0016 * np.exp(-((r - .012) / .005) ** 2) * top
    hi.v = hi.v + n * np.asarray(out)[:, None]
    worn = np.zeros(len(hi.v))
    if s == 'r':
        for f, z in zip(FINGERS, (.8, 1, .95, .7)):
            a, c = H[i(f'{f}_01_{s}')], H[i(f'{f}_02_{s}')]
            q = a + back * .013
            lim = (hi.v - q) @ unit(back * .75 + unit(c - a) * .65)                                # rubbed flat, square to the door
            near = np.exp(-(np.linalg.norm(hi.v - q, axis=1) / .017) ** 2)
            hi.v = hi.v - unit(back * .75 + unit(c - a) * .65) * (np.maximum(lim + .0015, 0) * smooth(near, .1, .5))[:, None]
            worn = np.maximum(worn, z * near * smooth(up, -.1, .3))
    hi.pt['worn'] = worn[:, None]
    return hi


def base_uv(g, density=1.):
    """The source mesh's own layout, brought to real scale."""
    g = g.copy(); g.uv = {'uv': metric(g, g.uv['uv0'], density)}
    return g


def officer_model():
    p = officer_body(); wear_away(p)
    r = p.rig
    coat = cached('officer_coat', lambda: officer_coat(p))
    P, S = {}, 1024                                               # name: (light, heavy)
    head = officer_head(p)
    b = head.pt['b']
    P['head'] = head.decimate(2800, dense=smooth(-b[:, 1], .02, .10) * smooth(b[:, 2], .60, .66)), head
    for s in 'lr':
        h = hand(p, s)
        P['hand_' + s] = h.decimate(660), h
        e = p.geo(f'helper-{s}-eye'); P['eye_' + s] = e, e.subdivide(1)
    t = p.geo('helper-upper-teeth', 'helper-lower-teeth'); P['teeth'] = t, t.subdivide(1)
    low, chart = officer_coat_low(p, coat)
    P['coat'] = low, coat
    c = officer_collar(p, coat); P['collar'] = c, c.subdivide(2)
    for s in 'lr':
        h = trouser(p, s); P['trouser_' + s] = h.decimate(360), h
        h = boot(p, s); P['boot_' + s] = h.decimate(260), h
    skirt(r, low, 1.16, .56, VENT)
    face = ('head', 'eye_l', 'eye_r', 'teeth')
    for k, (lo, hi) in P.items():
        if k == 'coat':
            lo = unwrap(lo, chart)
        elif k in face or 'hand' in k:
            lo = base_uv(lo, {'head': 2., 'eye_l': 2.4, 'eye_r': 2.4, 'teeth': .8}.get(k, 1.4))
        else:                                                     # tubes: cut down the inside and the outside
            f = lo.v[lo.f].mean(1)
            lab = (f[:, 1] > f[:, 1].mean()) * (k != 'collar')
            lo = unwrap(lo, np.where((lo.normals()[lo.f].mean(1)[:, 2] < -.8) & ('boot' in k), 2, lab))
            lo.uv['uv'] *= .7
        P[k] = lo, hi
    used = pack([lo for lo, _ in P.values()], .003)
    print(f'officer: {used:.2f} of the sheet used', {k: lo.ntris() for k, (lo, _) in P.items()})
    for (_, hi), a in zip(P.values(), occlusion([hi for _, hi in P.values()])):
        hi.pt['ao'] = a[:, None]
    im = officer_paint(P, S).images()
    keep = lambda g, m: Geo(g.v, g.f, {k: a for k, a in g.pt.items() if k in m}, {'uv': g.uv['uv']}, g.mat)
    w = lambda g: Geo(g.v, g.f, {**g.pt, 'w': np.c_[g.pt['w'], np.zeros((len(g.v), len(r.names) - g.pt['w'].shape[1]))]}, g.uv, g.mat)
    f = join(*[keep(P[k][0], ('w', 'm_mouth', 'm_eyes_open', 'm_scream')) for k in face])
    return f, join(*[w(keep(P[k][0], ('w',))) for k in P if k not in face]), im, r


def officer():
    face, body, im, r = cached('officer', officer_model)
    export('officer', {'officer_face': face, 'officer_body': body}, [('officer', im), ('reflective', im)], r, officer_clips(r))


def skin(t, b, base='7d7263', tones=('5f5750', '6a4a44', '4a4a45', '4b4a55', '3d2c22')):
    """Old, drowned, badly lit skin."""
    q = b['P']
    t.mix(base, 1, .52)
    t.mix(tones[0], smooth(noise(q, .10, 1), -.2, .9) * .7)
    t.mix(tones[1], smooth(noise(q, .045, 2), .05, .9) * .55)                                       # blood under it
    t.mix(tones[2], smooth(noise(q, .03, 3, stretch=(1, 1, .5)), .25, .9) * .5)
    v = np.abs(noise(q, .06, 11, 2)); t.mix(tones[3], smooth(v, .05, 0) * .45)                      # veins
    t.mix(tones[4], smooth(noise(q, .012, 12, 2), .75, 1.1) * .6)                                   # spots
    t.rough += noise(q, .02, 13) * .10


def officer_paint(P, S):
    out = []
    for k, (lo, hi) in P.items():
        b = bake(lo, hi, S)
        b['mat'] = lo.mat[np.r_[np.arange(len(lo.f)), np.nonzero(lo.f[:, 3] != lo.f[:, 2])[0]]][b['tri']]
        t, q, ao = Paint(b, S), b['P'], b['ao'][:, 0]
        if k == 'head':
            skin(t, b)
            m, w = b['mask'], b['worn'][:, 0]; c = b['b']; x = np.abs(c[:, 0])
            t.mix('3c2b2c', np.exp(-(((x - .031) / .021) ** 2 + ((c[:, 2] - .738) / .017) ** 2)) * smooth(-c[:, 1], .08, .11) * .85, .40)   # sockets
            t.mix('4a3230', m[:, 0] * .8, .34)
            t.mix('3a4040', smooth(noise(c, .008, 14, 2), -.2, .5) * np.exp(-((c[:, 2] - .655) / .028) ** 2) * smooth(-c[:, 1], .05, .10) * .45)    # beard under the skin
            t.mix('8f806a', w * .75, .24)                                                          # rubbed: waxy, no pores
            t.mix('3a201b', smooth(np.abs(w - .32 + .10 * noise(q, .02, 15)), .16, .0) * .75, .3)
            e = np.array([0, -.02, .86]); d = unit(c - e); a = np.arctan2(d[:, 0], -d[:, 1])         # hair, what there is, stuck down
            cap_ = smooth(c[:, 2] - .035 * smooth(-c[:, 1], .0, .13), .755, .80) * smooth(c[:, 1] + .9 * (c[:, 2] - .80), -.125, -.07)
            back = smooth(c[:, 1], -.02, .05) * smooth(c[:, 2], .66, .70)
            lock_ = noise(np.c_[a * .30 + .02 * noise(c, .05, 17), c[:, 2] * .10, 0 * a], .035, 16, 3)
            h = np.clip(np.maximum(cap_ * smooth(lock_, .02, .35), back * smooth(lock_, -.35, .1)), 0, 1)
            t.mix('17130f', h * .93, .30); t.h += h * .0012
            t.mix('0a0606', smooth(m[:, 5], .2, .7), .25)
        elif 'hand' in k:
            skin(t, b, '776b5c')
            w = b['worn'][:, 0]
            t.mix('221a14', smooth(b['mask'][:, 3], .3, .7) * .8, .35)
            t.mix('3b1511', smooth(w, .06, .32) * .95, .30); t.mix('b9ab8a', smooth(w + .10 * noise(q, .008, 18), .42, .58), .26)
        elif k.startswith('eye'):
            c = b['b']; d = np.hypot(np.abs(c[:, 0]) - .0315, c[:, 2] - .7385) + 9 * (c[:, 1] > -.115)
            t.mix('8c8472', 1, .10); t.mix('5a2f28', smooth(noise(q, .006, 19), .2, .8) * .5)
            t.mix('20201c', smooth(d, .0068, .0056), .06); t.mix('050505', smooth(d, .0030, .0022), .05)
        elif k == 'teeth':
            t.mix('5e5138', 1, .3); t.mix('1f1509', smooth(noise(q, .01, 20), 0, .8) * .8)
        elif k == 'coat':
            coat_paint(t, b)
        elif k == 'collar':
            t.mix('14161c', 1, .62); t.mix('2b2d33', smooth(noise(q, .03, 21), .1, .9) * .6); t.h += noise(q, .012, 22, 2) * .0006
        elif 'trouser' in k:
            t.mix('17181d', 1, .60); t.mix('2a2a2e', smooth(noise(q, .08, 23, stretch=(1, 1, .3)), .1, .9) * .6, .42)
            t.mix('2b2218', smooth(q[:, 2] + .10 * noise(q, .06, 24), .42, .18) * .8, .7)
        else:
            t.mix('0d0c0b', 1, .42); t.mix('2e261c', smooth(noise(q, .05, 25) - 3 * (q[:, 2] - .05), -.2, .8) * .7, .75); t.mix('3a3834', smooth(noise(q, .02, 26), .6, 1) * .5)
        t.mul(.18 + .82 * ao ** (1.5 if k == 'head' else 1.2))
        out.append((b, t))
    return sheet(out, S)


def sheet(out, S):
    """Painted parts -> one Paint."""
    keys = ('px', 'P', 'N', 'gu', 'gv', 'hN')
    m = Paint({k: np.concatenate([b[k] for b, _ in out]) for k in keys}, S)
    m.col, m.rough, m.h = (np.concatenate([getattr(t, k) for _, t in out]) for k in ('col', 'rough', 'h'))
    if out[0][1].glow is not None:
        m.glow = np.concatenate([t.glow for _, t in out])
    return m


def coat_paint(t, b):
    """Hi-vis, soaked, years out of date. Drawn on the pattern (o), stained where it hangs (q)."""
    q, o, arm, along = b['P'], b['pat'], b['arm'][:, 0] > .5, b['along'][:, 0]
    t.mix('8a8f0c', 1, .56)
    t.mix('5d620a', smooth(noise(q, .40, 4), -.4, .8) * .75, .46)                                     # wetter here than there
    run = noise(q, .055, 5, stretch=(1, 1, .10))
    t.mix('33340d', smooth(run, .15, .95) * smooth(q[:, 2], 1.95, 1.2) * .7, .32)                     # what has run down it
    t.mix('a8a634', smooth(noise(q, .025, 27, 2), .7, 1.1) * .35, .7)                                 # rubbed through
    t.mix('1d1a10', smooth(q[:, 2] + .09 * noise(q, .09, 6), .86, .56) * .88, .62)                    # floors
    t.mix('1d1a10', smooth(along + .03 * noise(q, .05, 28), .50, .63) * arm * .8, .55)
    t.mix('2b2110', np.exp(-(np.linalg.norm((q - [-.20, -.04, 1.83]) * [1, 1, .8], axis=1) / .10) ** 2) * .9, .28)    # where the cheek lies
    line = lambda d, w=.0035: np.exp(-(d / w) ** 2)
    front = o[:, 1] < -.05
    seam = np.where(~arm, np.maximum(line(o[:, 0] - .030) * front, line(o[:, 0] + .004, .005) * front * (o[:, 2] < 1.62)), 0)      # storm flap
    seam = np.maximum(seam, line(q[:, 2] - .585) * .6)
    pk = np.maximum(np.abs(np.abs(o[:, 0]) - .125) - .062, np.abs(o[:, 2] - 1.215) - .034)                                     # pocket flaps
    seam = np.maximum(seam, line(np.where(~arm & front, pk, 9), .003))
    seam = np.maximum(seam, line(np.where(arm, along - .02, 9), .004) * .7)
    t.mix('15150a', seam * .85, .6); t.h -= seam * .0012
    for z in (1.50, 1.25, 1.0):
        t.mix('2a2a28', smooth(np.hypot(o[:, 0] - .014, o[:, 2] - z), .010, .007) * front * ~arm, .3)
    t.h += noise(q, .05, 29, 3, stretch=(1, 1, .45)) * .0016 + noise(q, .018, 30, 2) * .0005          # wet cloth
    m = b['mat'].astype(float)
    t.mix('70716e', m, .42); t.mix('2c2b26', m * smooth(noise(q, .04, 31), .1, .8) * .8, .6)
    t.h += m * .0010


# ── The Held ─────────────────────────────────────────────────────────────────

RAISED = rot(x=-12) @ rot(x=-20)                                  # how the thing in the mouth holds the head


def held_body():
    thin = {f'*-{a}-{b}-decr': 1 for a in ('upperarm', 'lowerarm', 'upperleg', 'lowerleg') for b in ('fat', 'muscle')}
    thin.update({'measure-waist-circ-decr': .9, 'torso-scale-depth-decr': .5, 'torso-muscle-pectoral-decr': 1, 'hip-scale-horiz-decr': .4, 'stomach-tone-incr': .6})
    face = {'head-age-incr': .5, 'head-fat-decr': 1, '*-cheek-volume-decr': 1, '*-cheek-bones-incr': .9, '*-cheek-inner-decr': .7, 'forehead-temple-decr': .7,
            'nose-width2-decr': .5, 'nose-scale-depth-decr': .2, 'mouth-upperlip-volume-decr': 1, 'mouth-lowerlip-volume-decr': 1, 'neck-scale-horiz-decr': .7, 'chin-width-decr': .4,
            'eye-left-closure': 1, 'eye-right-closure': 1}
    jaw = {'jawOpen': 1.15, 'noseSneerLeft': .5, 'noseSneerRight': .5}
    for s in ('Left', 'Right'):
        jaw.update({f'mouthUpperUp{s}': .9, f'mouthLowerDown{s}': .5})
    D, L, G = {'neck_01': rot(x=-12), 'head': rot(x=-20)}, {'neck_01': 1.18}, {}
    for s, k in (('l', 1), ('r', -1)):
        D.update({f'upperarm_{s}': rot(y=k * 26), f'lowerarm_{s}': rot(x=8, y=k * 8), f'thigh_{s}': rot(y=k * 3)})
        L.update({f'lowerarm_{s}': 1.14, f'upperarm_{s}': 1.05, f'calf_{s}': 1.05})
        L.update({f'{f}_0{i}_{s}': 1.15 for f in FINGERS + ('thumb',) for i in (1, 2, 3)})
        G.update({f'upperarm_{s}': .86, f'lowerarm_{s}': .88, f'thigh_{s}': .84, f'calf_{s}': .86})
    p = Person(macro(.7, .62, 0, 0, .42), thin, face, jaw, D=D, length=L, girth=G)
    b, k = p.pt['b'], touched('jawOpen')
    d = (k ** 1.3)[:, None] * [0, .010, -.040]                     # past the hinge, and left there
    d[:, 0] -= b[:, 0] * .10 * smooth(k, .12, .5)
    inside = np.maximum(p.pt['mask'][:, 5], group_points('helper-upper-teeth', 'helper-lower-teeth', 'helper-tongue'))
    d[:, 0] -= b[:, 0] * .42 * inside                              # the cheeks have sunk; keep the mouth behind them
    p.v += d @ RAISED.T
    return p


def seal(g):
    """No eyes: the pockets behind the lids go, the lids are sewn edge to edge, and the skin draws tight over the hole."""
    lab = islands(g.f, g.uv['uv0'])
    g = g.keep(np.bincount(lab)[lab] != 293)                       # that many faces line each pocket
    rim = np.nonzero(g.border())[0]
    to = np.arange(len(g.v))
    for m in (1, -1):
        e = rim[g.v[rim, 0] * m > 0]; x = g.pt['b'][e, 0] * m; z = g.pt['b'][e, 2]
        a, c = x.argmin(), x.argmax()
        line = np.interp(x, [x[a], x[c]], [z[a], z[c]]); up, low = e[z > line + 1e-6], e[z < line - 1e-6]
        for i in up:                                                # each point of the upper lid takes its opposite with it
            j = low[np.abs(g.pt['b'][low, 0] - g.pt['b'][i, 0]).argmin()]
            g.v[j] = (g.v[i] + g.v[j]) / 2; to[i] = j
        for i in low[~np.isin(low, to[up])]:
            to[i] = low[np.isin(low, to[up])][np.abs(g.v[low[np.isin(low, to[up])], 0] - g.v[i, 0]).argmin()]
    g.f = to[g.f]
    g = g.keep(np.array([len(set(q)) > 2 for q in g.f.tolist()]))
    b = g.pt['b']; r = np.linalg.norm((np.c_[np.abs(b[:, 0]), b[:, 1:]] - [.033, -.140, .734]) / [.026, .04, .019], axis=1)
    g.v = g.smooth(.6, 300, mask=smooth(r, 1.2, .8))
    return g


def held_sculpt(g):
    """What hunger leaves: every bone. All of it in base coordinates."""
    ridge(g, [(.058, -.018, .655), (.047, -.045, .62), (.03, -.066, .575), (.012, -.078, .535)], .0075, .0075)      # sternomastoid
    ridge(g, [(.056, -.030, .652), (.050, -.038, .60), (.055, -.045, .56)], .0032, .0025)
    ridge(g, [(.018, -.088, .522), (.06, -.092, .532), (.11, -.08, .552), (.15, -.05, .568)], .009, .010)             # collarbones
    dent(g, (.065, -.066, .565), (.04, .03, .014), -.018)
    dent(g, (0, -.085, .528), (.013, .02, .012), -.008, both=False)
    dent(g, (0, -.080, .600), (.020, .04, .045), .011, both=False)                                                    # the handset, going down
    dent(g, (0, -.085, .563), (.032, .05, .022), .017, both=False)
    for i in range(8):                                                                                                # ribs
        z = .495 - .031 * i
        ridge(g, [(.012, -.12, z), (.06, -.13, z - .008), (.11, -.105, z + .002), (.145, -.04, z + .03), (.13, .05, z + .06), (.05, .09, z + .085)], .0075, .0060)
    ridge(g, [(0, -.105, .50), (0, -.125, .44), (0, -.15, .37)], .008, -.004, both=False)
    dent(g, (0, -.14, .22), (.11, .09, .10), -.022, both=False)                                                       # nothing in there
    dent(g, (.115, -.09, .125), (.03, .04, .025), .014)                                                              # hips
    b = g.pt['b']; back = b[(np.abs(b[:, 0]) < .008) & (b[:, 1] > 0)]
    for z in np.linspace(.12, .60, 16):                                                                              # spine
        dent(g, back[np.abs(back[:, 2] - z).argmin()], .011, .006, both=False)
    ridge(g, [(.06, .12, .50), (.075, .12, .42), (.10, .11, .37)], .012, .009)                                       # shoulder blades
    dent(g, (.168, -.01, .562), .024, .007)
    dent(g, (.30, .02, .345), .026, .008)                                                                            # elbows
    ridge(g, [(.315, .015, .335), (.37, -.06, .285), (.425, -.15, .24)], .006, .004)
    dent(g, (.16, -.09, -.365), (.030, .04, .032), .010)                                                             # knees
    dent(g, (.16, -.09, -.300), (.035, .05, .025), -.008)
    ridge(g, [(.165, -.075, -.42), (.185, -.06, -.55), (.205, -.04, -.70)], .008, .005)                              # shins
    dent(g, (.255, .0, -.748), .013, .005); dent(g, (.186, -.005, -.738), .013, .005)
    for x in (.195, .212, .228, .243):                                                                               # the cords of the feet
        ridge(g, [(.215, -.06, -.765), (x, -.12, -.795), (x, -.15, -.81)], .0045, .003)
    dent(g, (.047, -.118, .672), (.014, .03, .026), -.011)                                                            # cheeks
    dent(g, (.066, -.085, .752), (.02, .02, .02), -.005)
    dent(g, (.034, -.150, .752), (.020, .02, .006), .0045)                                                            # brow
    dent(g, (.033, -.142, .733), (.017, .03, .012), -.0075)                                                           # where the eyes were
    for x in (.022, .027, .032, .037, .042):                                                                         # drawn together
        ridge(g, [(x + .001, -.145, .739), (x, -.145, .7305), (x - .001, -.14, .722)], .0013, -.0008)
    for x, y in ((.040, -.135), (.050, -.12), (.058, -.105), (.064, -.09)):                                          # skin strung from the upper jaw to the lower
        ridge(g, [(x + .004, y, .700), (x, y, .670), (x - .008, y, .632)], .0032, .0028)
    ridge(g, [(.022, -.148, .700), (.030, -.142, .683), (.034, -.135, .665), (.033, -.130, .648)], .0024, -.0028)
    for k, z in enumerate((.764, .774, .785, .797)):
        ridge(g, [(-.042, -.14, z - .003), (0, -.15, z + .001), (.042, -.14, z - .003)], .0021, -.0012, both=False, ends=.35)


# What he is bound with. A path is pulled tight round some of his bones first, then it becomes a strip that remembers its place on one small tile of curls.
CURL, TILE = .0078, 12                                            # radius of the curls, curls on the tile

def around(a, b, r, turns, at=0., tip=0.):
    """A loose spiral from a to b, and the middle it goes round. tip: how far each turn leans, never twice the same way."""
    t = np.linspace(0, 1, int(turns * 40)); th = np.radians(at) + t * turns * 2 * np.pi
    a, b = np.asarray(a, float), np.asarray(b, float); u = unit(b - a); s = unit(np.cross(u, [0, 1., 0])); q = np.cross(u, s)
    c = a + (b - a) * t[:, None]
    return c + r * (np.cos(th)[:, None] * s + np.sin(th)[:, None] * q) + u * (tip * np.sin(th * 1.27 + 1))[:, None], c


def surface(p, *bones):
    from mathutils.bvhtree import BVHTree
    b = p.geo('body'); g = b.keep(b.pt['w'][:, [p.rig.i(n) for n in bones]].sum(1)[b.f].mean(1) > .5)
    return BVHTree.FromPolygons(g.v.tolist(), g.tris().tolist())


def taut(loose, tree, gap, step):
    """Drawn in towards the middle until it lies on something, then pulled straight over the hollows.
    -> points about step apart, and the way out from the skin."""
    from mathutils import Vector
    q = []
    for x, c in zip(*loose):
        at, n, *_ = tree.ray_cast(Vector(x), Vector(c - x))
        q.append(np.array(at) + np.array(n) * gap if at else x)
    def lay(q):
        near = [tree.find_nearest(Vector(x)) for x in q]
        at, out = np.array([a for a, *_ in near]), np.array([b for _, b, *_ in near])
        return np.where(((q - at) * out).sum(1, keepdims=True) < gap, at + out * gap, q), out
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    q = np.stack([np.interp(np.linspace(0, t[-1], round(t[-1] / step) + 1), t, np.array(q)[:, i]) for i in range(3)], 1)
    for _ in range(8):
        q[1:-1] += .5 * ((q[:-2] + q[2:]) / 2 - q[1:-1]); q, out = lay(q)
    for _ in range(3):
        out[1:-1] = unit(out[:-2] + 2 * out[1:-1] + out[2:])
    return q, out


def strip(q, out, sec, per):
    """Sweeps a section (sideways, outwards), or one for every point, along q. 'tile' = where each corner lies on its tile; per = steps to one tile."""
    q, sec = np.asarray(q, float), np.asarray(sec, float); sec = np.broadcast_to(sec, (len(q), *sec.shape[-2:])); T = unit(np.gradient(q, axis=0)); U = unit(out - T * (out * T).sum(1, keepdims=True)); S = np.cross(T, U)
    n, k = sec.shape[:2]
    v = (q[:, None] + S[:, None] * sec[..., :1] + U[:, None] * sec[..., 1:]).reshape(-1, 3)
    j, a = (x.ravel() for x in np.meshgrid(np.arange(n - 1), np.arange(k - 1), indexing='ij'))
    f = np.stack([j * k + a, j * k + a + 1, (j + 1) * k + a + 1, (j + 1) * k + a], 1)
    s, t = (j % per) / per, a / (k - 1)
    return Geo(v, f, {'q': np.repeat(q, k, 0)}, {'tile': np.stack([np.stack([s, t], 1), np.stack([s, t + 1 / (k - 1)], 1), np.stack([s + 1 / per, t + 1 / (k - 1)], 1), np.stack([s + 1 / per, t], 1)], 1)})


ROUND = lambda n: [(CURL * math.sin(a), CURL * math.cos(a)) for a in np.radians(np.linspace(-100, 100, n))]


def curls(path, pitch, seg=6, wire=.0042):
    """The real thing, for where it hangs free: a flat wire going round and round."""
    path = np.asarray(path, float)
    from scipy.interpolate import CubicSpline
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]; f = CubicSpline(t, path)
    n = int(t[-1] / pitch) * seg; x = np.linspace(0, t[-1], n + 1); c, T = f(x), unit(f(x, 1))
    U = np.zeros_like(c); u = unit(np.cross(T[0], [1., 0, 0]))
    for i in range(n + 1):
        u = U[i] = unit(u - T[i] * (u @ T[i]))
    a = 2 * np.pi * np.arange(n + 1)[:, None] / seg; o = U * np.cos(a) + np.cross(T, U) * np.sin(a)
    g = strip(c + o * CURL, o, [(-wire / 2, 0), (wire / 2, 0)], 1)
    g.pt['q'] = np.repeat(c, 2, 0); g.pt['along'] = np.repeat(x / t[-1], 2)[:, None]
    return g


def held_cords(p):
    """-> [(points, outwards)] of what is wound round him, and the path of the loop that hangs from the mouth."""
    H = lambda n: p.rig.head[p.rig.i(n)]
    trunk = ('pelvis', 'spine_01', 'spine_02', 'spine_03', 'clavicle_l', 'clavicle_r', 'neck_01')
    n0, up = H('neck_01'), lambda z: [0, -.02, z]
    neck = around(n0 + [0, -.035, .075], n0 + [0, -.01, -.005], .10, 2.2, 60, .006)
    C = [taut(neck, surface(p, 'neck_01', 'head', 'spine_03'), CURL * .5, .021)]
    body = [np.concatenate(x) for x in zip(around(up(1.29), up(1.14), .24, 2.5, 20, .035), around(up(1.125), up(.90), .24, 3.5, 200, .022))]
    C.append(taut(body, surface(p, *trunk, 'thigh_l', 'thigh_r'), .006 + CURL * .5, .034))
    sash = np.array([[-.09, -.03, 1.42], [-.09, -.16, 1.36], [-.04, -.22, 1.29], [.06, -.22, 1.22], [.16, -.12, 1.16], [.20, .02, 1.12]])
    C.append(taut((sash, sash * [0, 0, 1] - [0, .02, 0]), surface(p, *trunk), .004 + CURL * .5, .034))
    for a, b, r, turns, at, tip, step in (('thigh_r', 'calf_r', .13, 2.6, 0, .02, .030), ('lowerarm_l', 'hand_l', .07, 5.4, 90, .006, .018), ('upperarm_l', 'lowerarm_l', .09, 2.2, 0, .012, .020), ('calf_l', 'foot_l', .10, 3.3, 40, .010, .022), ('lowerarm_r', 'hand_r', .07, 2.4, 0, .004, .018)):
        A, B = H(a), H(b); k = {'thigh_r': (.38, .92), 'lowerarm_l': (.12, 1.), 'upperarm_l': (.2, .85), 'calf_l': (.45, .98), 'lowerarm_r': (.68, 1.)}[a]
        s = a[-1]; own = [a, b] + [f'lowerarm_{s}'] * ('arm' in a)
        C.append(taut(around(A + (B - A) * k[0], A + (B - A) * k[1], r, turns, at, tip), surface(p, *own), CURL * .45 + .006 * (a == 'thigh_r'), step))
    m, q = MOUTH, C[1][0]
    return C, [m + [-.010, .030, -.022], m + [-.016, -.012, -.044], m + [-.028, -.038, -.090], m + [-.038, -.044, -.155], m + [-.024, -.042, -.212], m + [.014, -.036, -.235], m + [.060, -.018, -.240], q[np.linalg.norm(q - [.115, -.12, 1.285], axis=1).argmin()]]


MOUTH, CUP = np.array([.004, -.127, 1.552]), .092
OUT = unit(np.array([.28, -.80, .52]))                            # the way the handset leaves it, and what the earpiece looks at
FACE = unit(np.cross(np.cross(OUT, [-.45, -.55, -.70]), OUT))


def handset(n, fine=1):
    """The end of it that did not go down. 'h' = the same points lying on a table: x along it, z up its back."""
    sec = lambda x, w, h, z: [np.r_[x, w * np.sign(np.cos(a)) * abs(np.cos(a)) ** .7, z + h * np.sign(np.sin(a)) * abs(np.sin(a)) ** .7] for a in np.linspace(0, 2 * np.pi, n, endpoint=False)]
    bar = [sec(*q) for q in ((.1222, .0001, .0001, .008), (.122, .016, .008, .008), (.116, .0225, .0125, .007), (.094, .0235, .0135, .007), (.064, .0170, .0118, .012), (.025, .0158, .0110, .014), (-.045, .0158, .0110, .013))]
    pro = [(.0245, -.0145), (.0262, -.012), (.0262, -.004), (.0235, .006), (.017, .014)] if fine == 1 else [(.0238, -.0145), (.0252, -.0140), (.0262, -.0125), (.0263, -.004), (.0255, .001), (.0225, .008), (.017, .014)]
    cup = [[(CUP + r * math.cos(a), -r * math.sin(a), z) for a in np.linspace(0, 2 * np.pi, n + 4, endpoint=False)] for r, z in pro]
    cup = [[(CUP, 0, -.0118)] * (n + 4), [(CUP + .0205 * math.cos(a), -.0205 * math.sin(a), -.0118) for a in np.linspace(0, 2 * np.pi, n + 4, endpoint=False)]] + cup
    a, b = tube(bar), tube(cup)
    g = join(a, b); g.pt['h'] = g.v.copy(); g.mat = np.r_[np.zeros(len(a.f)), 1 + (b.v[b.f].mean(1)[:, 2] > -.0119) * (np.arange(len(b.f)) >= 2 * (n + 4))].astype(int)
    if fine > 1:
        m = g.mat; g = g.subdivide(1); g.mat = np.repeat(m, 4)[:len(g.f)]
    B = np.stack([OUT, np.cross(-FACE, OUT), -FACE], 1)
    g.v = MOUTH + g.v @ B.T
    return g


def held_rags(p, cords):
    """What he had on, in one piece as far as that goes: off one shoulder, no hem, and holes. Cut first, then hung between the cords."""
    t = p.geo('helper-tights'); w, i = t.pt['w'], p.rig.i
    far = w[:, [i(b + s) for b in ('lowerarm_', 'hand_', 'foot_') for s in 'lr']].sum(1)
    t = t.keep((far < .5)[t.f].all(1) & (t.pt['b'][t.f].mean(1)[:, 2] > -.55)).subdivide(1)
    b = t.pt['b']; x, z = b[:, 0], b[:, 2]; sh, el = np.array([.168, -.015, .525]), np.array([.313, -.013, .349])
    arm = ((np.c_[np.abs(x), b[:, 1:]] - sh) @ (el - sh)) / ((el - sh) @ (el - sh))
    fray = noise(b, .036, 41, 2, stretch=(1, 1, .08)); rag = noise(b, .045, 42, 2)
    s = np.interp(x, [-.16, -.10, -.03, .04, .12, .2], [.80, .60, .50, .455, .425, .41]) + .020 * rag - z                      # neckline
    s = np.minimum(s, np.where((x < -.14) & (z > .25), .80 - arm + .40 * noise(b, .036, 43, 2, stretch=(.1, 1, .1)), 9) * .22)                                   # one sleeve
    s = np.minimum(s, z - np.minimum(np.where(x > 0, -.19, -.30) + .20 * fray, -.10))                                                             # legs
    for c, r in (((-.125, -.07, .345), (.05, .08, .055)), ((.10, .09, .33), (.06, .08, .07)), ((.15, -.07, -.09), (.035, .08, .05)), ((-.10, .08, -.16), (.05, .07, .07))):
        s = np.minimum(s, (np.linalg.norm((b - c) / r, axis=1) - 1 + .45 * rag) * .04)
    d = np.min([to_path(t.v, q)[0] for q, _ in cords[1:4]], 0)
    t.v = t.v + t.normals() * (.004 + .009 * smooth(d, .010, .035))[:, None]
    t.pt['bind'] = smooth(d, .013, .007)[:, None]
    g = biggest(cut(t, s))
    pin = np.maximum(g.pt['bind'][:, 0], smooth(g.pt['b'][:, 2], .50, .54) * (g.pt['b'][:, 0] < -.05))
    return drape(g, [p.geo('body').decimate(9000)], pin=pin, frames=44, mass=.3, stiff=18, bend=.8, grow=.07, damp=6, gap=.003)


def hidden(g, over, margin=.04):
    """Faces that something lies over for good, but for a margin along its edges."""
    from mathutils.bvhtree import BVHTree
    from mathutils import Vector
    from scipy.spatial import cKDTree
    tree, n = BVHTree.FromPolygons(over.v.tolist(), over.tris().tolist()), g.normals()
    bare = np.array([tree.ray_cast(Vector(v), Vector(d), .06)[0] is None for v, d in zip(g.v, n)])
    return (cKDTree(g.v[bare]).query(g.v)[0] > margin)[g.f].all(1)


def onto(g, tile):
    """Once the sheet is packed: every step of a strip shows the same tile."""
    one = lambda x: np.c_[x.reshape(-1, 2), np.ones(x.size // 2)]
    M = np.linalg.lstsq(one(tile.uv['tile']), tile.uv['uv'].reshape(-1, 2), rcond=None)[0]
    g.uv['uv'] = (one(g.uv['tile']) @ M).reshape(g.uv['tile'].shape)
    return g


def held_model():
    p = held_body(); r, P, S = p.rig, {}, 1024
    C, loop = held_cords(p)
    rag = cached('held_rags', lambda: held_rags(p, C))
    g = seal(p.geo('body'))
    g = g.keep(~hidden(g, rag)).subdivide(2); held_sculpt(g)
    from scipy.spatial import cKDTree
    line = np.concatenate([q[:-1] * (1 - k) + q[1:] * k for q, _ in C for k in np.linspace(0, 1, 8)])
    bite = np.exp(-(cKDTree(line).query(g.v)[0] / .011) ** 2)
    g.v -= g.normals() * (bite * .005)[:, None]; g.pt['bite'] = bite[:, None]
    b = g.pt['b']; x, z = np.abs(b[:, 0]), b[:, 2]
    front, hands, feet = smooth(-b[:, 1], .0, .08) * smooth(z, .57, .63), smooth(x, .40, .43) * (z < .3), z < -.72
    P['skin'] = g.decimate(4800, dense=np.max([front, hands * .72, feet * .35, .05 + .25 * (z > .55)], 0)), g
    t = p.geo('helper-upper-teeth', 'helper-lower-teeth'); P['teeth'] = t, t.subdivide(1)
    P['rag'] = rag.decimate(1750), rag
    P['handset'] = handset(9), handset(16, 2)
    q = lambda n: np.c_[np.full(n, 5.), np.zeros(n), np.linspace(0, TILE * .011, n)]                                # the tiles, out of everybody's way
    out = lambda n: np.tile([0, -1., 0], (n, 1))
    P['cord'] = strip(q(5), out(5), ROUND(3), 4), strip(q(49), out(49), ROUND(13), 48)
    P['wire'] = strip(q(2) * [1, 1, .1] + [1, 0, 0], out(2), [(-.004, 0), (.004, 0)], 1), strip(q(3) * [1, 1, .1] + [1, 0, 0], out(3), [(-.004, 0), (0, 0), (.004, 0)], 2)
    for k, (lo, hi) in P.items():
        if k == 'skin':
            m = lambda a: a[lo.f].mean(1); c = m(lo.pt['b'])
            lo = base_uv(lo, np.select([m(lo.pt['mask'])[:, 5] > .5, c[:, 2] > .62, (np.abs(c[:, 0]) > .39) & (c[:, 2] < .3), c[:, 2] < -.72], [.5, 2.2, 1.5, 1.1], .85))
        elif k == 'teeth':
            lo = base_uv(lo, 1.2)
        elif k == 'rag':
            c = lo.pt['b'][lo.f].mean(1); n = lo.normals()[lo.f].mean(1)
            lo = unwrap(lo, (n[:, 1] > 0) + 2 * (c[:, 2] < .03) * (1 + (c[:, 0] > 0)) + 8 * ((c[:, 0] < -.15) & (c[:, 2] > .3))); lo.uv['uv'] *= .8
        elif k == 'handset':
            lo = unwrap(lo, lo.mat + 4 * ((lo.mat == 0) & (lo.pt['h'][lo.f].mean(1)[:, 2] > .012))); lo.uv['uv'] *= 2
        else:
            lo.uv['uv'] = lo.uv['tile'] * ([TILE * .011, .027] if k == 'cord' else [.012, .008]) * 1.7
        P[k] = lo, hi
    used = pack([lo for lo, _ in P.values()], .003)
    cords = [strip(a, o, ROUND(3), 4) for a, o in C]
    print(f'held: {used:.2f} of the sheet used', {k: lo.ntris() for k, (lo, _) in P.items()}, 'cords', sum(c.ntris() for c in cords))
    for (_, hi), a in zip(P.values(), occlusion([hi for _, hi in P.values()] + [Geo(c.v, c.f) for c in cords])):
        hi.pt['ao'] = a[:, None]
    im = held_paint(P, S).images()
    body = p.geo('body'); on = lambda q: carry(body.v, body.pt['w'], q)
    head = np.eye(len(r.names))[r.i('head')]
    for c in cords:
        c.pt['w'] = on(c.pt['q']); onto(c, P['cord'][0])
    c = curls(loop, .013); k = smooth(c.pt['along'], .1, .9); c.pt['w'] = (1 - k) * head + k * on(loop[-1][None]); onto(c, P['wire'][0]); cords.append(c)
    P['handset'][0].pt['w'] = np.tile(head, (len(P['handset'][0].v), 1)); P['teeth'][0].pt['w'] = np.tile(head, (len(P['teeth'][0].v), 1))
    return join(*[Geo(g.v, g.f, {'w': g.pt['w']}, {'uv': g.uv['uv']}) for g in [P[k][0] for k in ('skin', 'teeth', 'rag', 'handset')] + cords]), im, r


def held():
    g, im, r = cached('held', held_model)
    export('held', {'held': g}, [('held', im)], r, held_clips(r))


COLD = ('434e53', '43353d', '2d3639', '27323f', '1d1d23')


def held_paint(P, S):
    out = []
    for k, (lo, hi) in P.items():
        b = bake(lo, hi, S); t, q, ao = Paint(b, S), b['P'], b['ao'][:, 0]
        if k == 'skin':
            skin(t, b, '5c686c', COLD)
            m, c = b['mask'], b['b']; x = np.abs(c[:, 0])
            t.mix('2e222c', np.maximum(smooth(c[:, 2], -.40, -.76), smooth(x, .36, .44) * (c[:, 2] < .3)) * (.75 + .3 * noise(q, .05, 51)), .45)       # what blood there was has gone down
            r = np.sqrt(((x - .033) / .021) ** 2 + ((c[:, 2] - .7335) / .015) ** 2) + 9 * (c[:, 1] > -.09)
            t.mix('22262b', smooth(r, 1.7, 1.) * .85); t.mix('6f787a', smooth(r, .95, .1) * .8, .34)                  # over the holes the skin is thin, and shines
            t.mix('2a1a20', np.exp(-((c[:, 2] - .7305) / .0011) ** 2) * smooth(r, 1., .7) * .7)
            t.mix('33212a', m[:, 0] * .9, .3)
            t.mix('361a1d', smooth(noise(c, .012, 52, 2), .1, .8) * np.exp(-((x - .030) / .012) ** 2 - ((c[:, 2] - .655) / .03) ** 2) * (c[:, 1] < -.08), .3)     # the corners have torn
            t.mix('120a0b', smooth(m[:, 5], .2, .7), .25)
            t.mix('261820', b['bite'][:, 0] * .85, .5)
            t.mix('24221f', smooth(m[:, 3], .3, .7) * .8, .4)
            t.mix('1f1c18', smooth(q[:, 2] + .03 * noise(q, .04, 53), .10, .01) * .75, .7)
            t.h += noise(q, .006, 54, 2) * .0002
        elif k == 'teeth':
            t.mix('6b5f45', 1, .3); t.mix('1f1509', smooth(noise(q, .01, 20), 0, .8) * .8)
        elif k == 'rag':
            c = b['b']; a = np.where(np.abs(c[:, 1]) > .06, c[:, 0], c[:, 1])
            t.mix('2d2822', 1, .85); t.mix('3b3b3a', smooth(np.abs((a / .026) % 1 - .5), .22, .30) * .6)                        # pyjamas, once
            t.mix('181511', smooth(noise(q, .16, 55), -.3, .7) * .75, .6); t.mix('1e130d', smooth(noise(q, .06, 56), .2, .8) * .6)
            t.mix('0f0c0a', smooth(c[:, 2] + .08 * noise(q, .06, 57), -.10, -.34) * .8)
            t.h += noise(q, .02, 58, 3) * .0008
        elif k == 'handset':
            h = b['h']; t.mix('857c66', 1, .32); t.mix('574b36', smooth(noise(q, .03, 59), .0, .9) * .6, .4)
            t.mix('3a2f24', smooth(h[:, 0] + .008 * noise(q, .012, 60), .025, .0) * .85, .15)                                     # as far as the teeth: wet
            u, v = h[:, 0] - CUP, h[:, 1]; face = h[:, 2] < -.0112
            hole = np.min([np.hypot(u - a * math.cos(o), v - a * math.sin(o)) for a, n in ((0, 1), (.0068, 6), (.0135, 11)) for o in 2 * np.pi * np.arange(n) / n], 0)
            t.mix('0b0a09', smooth(hole, .0024, .0017) * face, .9); t.h -= smooth(hole, .0024, .0017) * face * .001
        elif k == 'cord':
            h = q - [5, 0, 0]; th = np.degrees(np.arctan2(h[:, 0], -h[:, 1])); c = h[:, 2] / .011 + th / 360
            d = np.abs((c % 1) - .5) / .27
            t.mix('100e0c', 1, .8); t.mix('766d59', smooth(d, 1.05, .85), .4); t.mix('453c2d', smooth(d, .45, 1.) * (d < 1.05) * .8)
            t.mix('3a3123', smooth(noise(q, .03, 61), .1, .9) * .6); t.h += np.sqrt(np.clip(1 - d ** 2, 0, 1)) * .0018
        else:
            t.mix('766d59', 1, .4); t.mix('453c2d', smooth(noise(q, .008, 62), 0, .9) * .5)
        if k not in ('cord', 'wire'):
            t.mul(.16 + .84 * ao ** 1.4)
        out.append((b, t))
    return sheet(out, S)


# ── The Ear ──────────────────────────────────────────────────────────────────

EAR = 1.5, .07                                                    # as big as things are when they touch the lens, and this much nearer to it


def ear_model():
    """The officer's, the right one, against the other side of your door. Local axes: x towards his face, -y out at you, z up."""
    from mathutils.bvhtree import BVHTree
    from mathutils import Vector
    p = officer_body(); b = p.geo('body'); c = b.pt['b'][b.f].mean(1)
    g = b.keep((c[:, 0] < .004) & (c[:, 2] > .60) & (b.pt['mask'][b.f].mean(1)[:, 5] < .3)).subdivide(2)
    e = smooth(carry(base()[0], masks()[:, 2], g.pt['b'], 4), .05, .6); q = g.v[e > .8]
    hub = (q.min(0) + q.max(0)) / 2
    v = np.c_[hub[1] - g.v[:, 1], g.v[:, 0] - hub[0], g.v[:, 2] - hub[2]]
    wide, G = e, g.graph()
    for _ in range(60):
        wide = np.maximum(wide, G @ wide)
    v[:, 1] += .009 * (1 - smooth(wide, .0, .9)); v += e[:, None] * v * [.07, 0, .07]          # the ear takes the weight, and spreads
    glass, k = np.percentile(v[e > .9, 1], 15), .0009               # what would go through the door lies flat on it
    flat = smooth(-v[:, 1], -glass - .0016, -glass + .0010)
    v[:, 1] = k * np.logaddexp(v[:, 1] / k, glass / k) - glass
    g.v, g.pt['flat'], g.pt['ear'] = v, flat[:, None], e[:, None]
    P = {'ear': (g.decimate(2650, dense=np.clip(.04 + e + .5 * wide, 0, 1)), g)}
    # hair, soaked, caught between it and the door
    tree, rng, locks = BVHTree.FromPolygons(g.v.tolist(), g.tris().tolist()), np.random.default_rng(8), []
    for i in range(16):
        t = np.linspace(0, 1, 10); x0 = rng.uniform(-.052, .030); n = rng.uniform(.035, .085); w = rng.uniform(.0007, .0020) * (1 - t ** 4) + .0001
        x, z = x0 + rng.uniform(-.022, .004) * t ** 1.6 + .0022 * np.sin(t * rng.uniform(4, 9) + i), .060 - .25 * abs(x0) - n * t
        y = [(tree.ray_cast(Vector((a, -.2, h)), Vector((0, 1, 0)))[0] or Vector((0, .02, 0))).y for a, h in zip(x, z)]
        y = np.minimum(y, np.convolve(np.pad(y, 1, mode='edge'), [.3, .4, .3], 'valid')) - .0006
        locks.append(strip(np.c_[x, y, z], np.tile([0, -1., 0], (10, 1)), np.stack([np.c_[-w, 0 * t], np.c_[0 * t, .5 * w], np.c_[w, 0 * t]], 1), 9))
    q = lambda n: np.c_[np.full(n, 5.), np.zeros(n), np.linspace(.03, 0, n)]
    P['hair'] = tuple(strip(q(n), np.tile([0, -1., 0], (n, 1)), [(-.002, 0), (0, .0010), (.002, 0)], n - 1) for n in (3, 9))
    S = 1024
    P['ear'] = base_uv(P['ear'][0]), g
    P['hair'][0].uv['uv'] = P['hair'][0].uv['tile'] * [.03, .006]
    pack([lo for lo, _ in P.values()], .004)
    g.pt['ao'] = occlusion([g] + locks, dist=.03)[0][:, None]
    im = ear_paint(P, S, BVHTree.FromPolygons(*(lambda a: (a.v.tolist(), a.tris().tolist()))(join(*[Geo(x.v, x.f) for x in [g] + locks])))).images()
    out = join(*[Geo(x.v, x.f, {}, {'uv': x.uv['uv']}) for x in [P['ear'][0]] + [onto(s, P['hair'][0]) for s in locks]])
    out.v = (out.v @ rot(y=14).T) * EAR[0] - [0, EAR[1], 0]
    return out, im


def ear_paint(P, S, solid):
    from mathutils import Vector
    out = []
    for k, (lo, hi) in P.items():
        b = bake(lo, hi, S, .004); t, q = Paint(b, S), b['P']
        lamp, eye = unit(np.array([-.50, -.62, .60])), unit([0, -EAR[1] * 1.5, 0] - q * [1, 1, 1])       # the light from the end of the corridor, round the edge of the door frame
        if k == 'ear':
            skin(t, b, '84776a'); f, e, ao = b['flat'][:, 0], b['ear'][:, 0], b['ao'][:, 0]
            t.mix('7a4d45', e * .45); t.mix('7f3f39', e * smooth(noise(q, .012, 71), -.1, .8) * .55)          # worn raw
            t.mix('5a2622', np.clip(4 * f * (1 - f), 0, 1) * .75, .25); t.mix('c4b8a0', smooth(f, .6, 1.) * .8, .12)       # where it is pressed the blood has gone out of it
            lock_ = noise(q + .003 * noise(q, .02, 72)[:, None], .0034, 73, 3, stretch=(1, 1, .06), gain=.8)
            line = q[:, 2] - .7 * np.maximum(q[:, 0] - .012, 0) + .004 * noise(q, .012, 74)
            hair = np.maximum(np.maximum(smooth(lock_, -.45, -.05), smooth(line, .045, .07) * .9) * smooth(line + .010 * lock_, .030, .042), smooth(lock_, -.35, .1) * smooth(-q[:, 0] + .003 * noise(q, .012, 77), .027, .040) * smooth(q[:, 2], -.045, -.02)) * (1 - e)
            t.mix('1b1713', hair * .95, .24); t.h += hair * .0006 * lock_
            d, i = cells(q, .006, 75, 2); drop = smooth(d[:, 0], .34, .10) * ((i[:, 0] * 7919 % 10) < 4) * (1 - f)            # and it is running with water
            run = smooth(np.abs(noise(q, .02, 76, 1, stretch=(1, 1, .10))), .07, .0) * (1 - hair)
            t.h += drop * .0006 + run * .0002; t.rough += (.06 - t.rough) * np.clip(np.maximum(drop, run) + .35, 0, 1)
            t.mul(.25 + .75 * ao[:, None] ** 1.2); t.mix('080304', smooth(ao, .22, .05), .3)
        else:
            t.mix('15120f', 1, .2); ao, e = np.ones(len(q)), np.zeros(len(q))
        # no light in the scene gets to this side of him: draw it on
        N = bumped(b, S, t.h); base_, near = t.col ** 2.2, b['P'] + b['N'] * .0006; rng = np.random.default_rng(3)
        hit = lambda a, d, r: solid.ray_cast(Vector(a), Vector(d), r)[3]
        sun = np.zeros(len(q)); on = np.nonzero((b['N'] @ lamp > -.15) & (k == 'ear'))[0]
        for j in range(3):
            d = unit(lamp + rng.normal(size=(len(on), 3)) * .09)
            sun[on] += np.array([hit(a, x, .12) is None for a, x in zip(near[on].tolist(), d.tolist())]) / 3
        thin = np.zeros(len(q)); on = np.nonzero(e > .3)[0]
        thin[on] = [math.exp(-(x or 9) / .0035) for x in (hit(a, d, .03) for a, d in zip((b['P'][on] - b['N'][on] * .0008).tolist(), (-b['N'][on]).tolist()))]
        sun = sun if k == 'ear' else 1.
        shine = np.maximum((N * unit(lamp + eye)).sum(1), 0) ** (2 / np.maximum(t.rough, .1) ** 2.2) * (1.1 - t.rough)
        lit = base_ * (.15 * ao + 1.15 * sun * np.maximum(N @ lamp, 0))[:, None] * [.92, 1., .86] + (thin * e * .10)[:, None] * [1, .16, .07] + (.42 * sun * shine)[:, None] * [.92, 1., .92]
        t.glow = np.clip(lit, 0, 1) ** (1 / 2.2)
        out.append((b, t))
    return sheet(out, S)


def ear():
    g, im = cached('ear', ear_model)
    export('ear', {'ear': g}, [('ear', im)], quality=(80, 86, 78))


# ── Clips ────────────────────────────────────────────────────────────────────
LAID = dict(face=(8, -88, -4, 1), chest=(5, -5, 0), clav_r=(0, 15, 0), clav_l=(0, 3, 0), arm_l=(-3, 10, 0), arm_r=(-4, 9, 0), elbow_l=(9,), elbow_r=(12,), hand_l=(6, 0, 20), hand_r=(4, 0, 30), fist_l=(.12,), fist_r=(.45,))
UP = dict(face=(2, 0, 0, 1), chest=(3, 0, 0), clav_r=(0, 0, 0), clav_l=(0, 0, 0), arm_l=(0, 9, 0), arm_r=(0, 9, 0), elbow_l=(3,), elbow_r=(3,), hand_l=(0, 0, 20), hand_r=(0, 0, 20), fist_l=(-.1,), fist_r=(-.1,))


KNOCK = (43, 14, 3), 140                                         # his right knuckles meet a door 0.35 m in front of him


def officer_clips(r):
    c, both = {}, lambda *f: lambda t: sum(g(t) for g in f)
    raps = lambda at, k, a, b: {round(x, 3): {k: v} for t in at for x, v in ((t - .10, a), (t, b), (t + .10, a))}     # quick there, quick back
    # stands and listens to nothing. Once in a while the fist goes through it, small, against the thigh
    c['idle'] = clip(r, 6, {0: LAID, 1.7: dict(chest=(7, -5.6, 0)), 3.1: dict(chest=(5, -5, 0)), 4.6: dict(chest=(7, -5.6, 0)), **raps((3.5, 3.9, 4.3), 'hand_r', (-6, 0, 30), (22, 0, 30))}, loop=True)
    T = 51 / 30                                                   # the head keeps still in the room and the body walks under it
    c['walk'] = clip(r, T, {0: LAID}, loop=True, speed=.85, hips=both(wave(T, (.024, 0, 0), 1, .31), wave(T, (0, 0, .012), 2, .33)),
                     pelvis=both(wave(T, (0, 0, -5), 1, 0), wave(T, (0, -3, 0), 1, .3)), chest=both(wave(T, (0, 0, 3), 1, .05), wave(T, (1.5, 0, 0), 2, .08)),
                     arm_l=wave(T, (8, 0, 0), 1, .02), arm_r=wave(T, (-4, 0, 0), 1, .05), **gait(T, .85, duty=.64, lift=.05, strike=10, off=32))
    # his weight goes on to the ear
    c['listen'] = clip(r, 3, {0: LAID, .4: dict(chest=(8, -7, 10)), 1.3: dict(face=(12, 0, 90, 1), chest=(36, -43, 50), pelvis=(11, -13, 20), hips=(0, .19, -.03), clav_r=(0, 4, 0), arm_l=(-2, 4, 0), arm_r=(0, 6, 0), fist_r=(.2,))})
    # elbow low, only the forearm works. The fist stays on the door
    hit, up = dict(elbow_r=(KNOCK[1],), hand_r=(12, 0, 0)), dict(elbow_r=(KNOCK[1] + 15,), hand_r=(-14, 0, 0))
    c['knock'] = clip(r, 2.2, {0: {**LAID, 'arm_r': KNOCK[0], 'elbow_r': (KNOCK[1] - 10,), 'fist_r': (1,)}, .30: dict(elbow_r=(KNOCK[1] + 21,), hand_r=(-20, 0, 0)), .45: hit, .66: up, .842: hit, 1.04: up, 1.221: hit})
    # the tell: up in four frames, and then nothing moves at all
    c['snap'] = clip(r, 1, {0: LAID, .04: LAID, .17: UP})
    T = 19 / 30
    c['stalk'] = clip(r, T, {0: {**UP, 'chest': (9, 0, 0)}}, loop=True, speed=3.65, hips=both(wave(T, (.012, 0, 0), 1, .25), wave(T, (0, 0, .02), 2, .42)), pelvis=both(wave(T, (0, 0, -10), 1, 0), wave(T, (0, -4, 0), 1, .25)),
                      **gait(T, 3.65, duty=.46, lift=.12, strike=20, off=52))
    # down to your face; a moment of nothing; then the mouth
    shake = lambda t: np.array([1.2 * math.sin(t * 71), 1.6 * math.sin(t * 57 + 1), 1.2 * math.sin(t * 83), 0]) * smooth(t, .5, .6)
    near = dict(chest=(62, 0, 0), pelvis=(19, 0, 0), hips=(0, .335, 0), face=(-2, -7, 0, 1), reach_l=(.17, -.62, 1.60, 1), reach_r=(-.17, -.62, 1.62, 1), pole_l=(.8, .3, -.5), pole_r=(.8, .3, -.5), hand_l=(-10, 0, -60), hand_r=(-10, 0, -60), fist_l=(.18,), fist_r=(.18,))
    c['grab'] = clip(r, 1.4, {0: UP, .17: near, .5: near, .64: dict(face=(-16, -9, 0, 1)), 1.4: dict(face=(-12, -22, 0, 1))}, morphs=dict(scream={0: 0, .5: 0, .62: .9, 1.4: 1}), face=shake)
    # folds sideways at the waist until the ear is level with whatever you are in
    c['stand_listen'] = clip(r, 2.4, {0: LAID, .5: dict(chest=(8, -20, 0), pelvis=(0, -4, 0), hips=(.02, 0, 0)), 1.7: dict(face=(6, -96, 0, 1), chest=(14, -80, 0), pelvis=(4, -28, 0), hips=(.16, .03, -.14), clav_r=(0, 0, 0), arm_l=(-14, 0, 0), arm_r=(-10, 6, 0), foot_l=(.10, 0, 0, 0, 10), foot_r=(-.10, 0, 0, 0, -10), knee_l=(8,), knee_r=(8,))})
    for k in c.values():
        sway(r, k)
    return c



# He waits with the cord wound round a finger, as anybody would. When he hears you: head level, hands ready.
QUEUE = dict(face=(9, 7, -8, 1), chest=(9, 3, -4), pelvis=(-5, -2, 0), hips=(.012, 0, -.012), clav_l=(0, 7, 0), clav_r=(0, -3, 0), arm_l=(-2, 6, 0), arm_r=(-10, 14, 0), elbow_l=(12,), elbow_r=(95,), hand_l=(10, 0, 20), hand_r=(28, 0, -30), fist_l=(.25,), fist_r=(.42,), pole_r=(.75, .25, -.7), reach_r=(0, 0, 0, 1), foot_l=(-.045, -.03, 0, 0, 5), foot_r=(.045, .04, 0, 0, -14))
AIM = dict(face=(14, 0, 0, 1), chest=(17, 0, 0), pelvis=(5, 0, 0), hips=(0, -.02, -.045), clav_l=(0, -5, 0), clav_r=(0, 5, 0), arm_l=(-24, 17, 0), arm_r=(-18, 19, 0), elbow_l=(40,), elbow_r=(48,), hand_l=(-14, 0, 0), hand_r=(-14, 0, 0), fist_l=(-.15,), fist_r=(-.15,), reach_l=(0, 0, 0, 0), reach_r=(0, 0, 0, 0))
STAND = dict(foot_l=(-.025, -.10, 0, 0, 5), foot_r=(.025, .09, 0, 0, -12))
FLAT = dict(face=(-60, 6, 0, 1), chest=(-92, 0, 0), pelvis=(-86, 0, 0), hips=(0, .36, -.800), clav_l=(0, 0, 0), clav_r=(0, 0, 0), arm_l=(-60, 30, 0), arm_r=(-60, 30, 0), elbow_l=(60,), elbow_r=(60,), hand_l=(25, 0, 0), hand_r=(25, 0, 0), fist_l=(.6,), fist_r=(.6,), limp=(0,), pole_l=(.8, .1, -.6), pole_r=(.8, .1, -.6),
            foot_l=(-.02, -.12, 0, 0, 8), foot_r=(.03, -.42, 0, -60, -14), knee_l=(6,), knee_r=(8,))
GRIP = dict(reach_l=(0, 0, 0, 1), reach_r=(0, 0, 0, 1))


def rides(r, secs, keys, at, *bones, **add):
    """Where a point of the body is at every moment of a clip, for a hand to hold on to."""
    c = clip(r, secs, keys, loop=add.pop('loop', False), **add)
    p = np.mean([(c.G[:, r.i(b)] @ (np.asarray(at) - r.head[r.i(b)])) + c.P[:, r.i(b)] for b in bones], 0)
    return lambda t: np.r_[p[min(round(t * FPS), len(p) - 1)], 0]


def held_clips(r):
    c, both = {}, lambda *f: lambda t: sum(g(t) for g in f)
    grips = lambda secs, keys, **kw: dict(reach_r=rides(r, secs, keys, MOUTH + OUT * .040 + [-.050, -.012, .010], 'head', **kw), reach_l=rides(r, secs, keys, MOUTH + OUT * .012 + [.052, -.026, -.004], 'head', **kw))
    at = MOUTH + [-.012, -.036, -.228]                              # the bottom of the loop
    # half asleep on his feet: once in a while the head goes, and comes back
    T = 6
    k = {0: QUEUE, 3.5: dict(face=(9, 7, -8, 1)), 4.1: dict(face=(25, 10, -8, 1)), 4.3: dict(face=(3, 6, -8, 1)), 5: dict(face=(9, 7, -8, 1))}
    kw = dict(loop=True, hips=both(wave(T, (.024, 0, 0), 1, .2), wave(T, (.006, .010, 0), 2, .1)), chest=both(wave(T, (0, -3, 0), 1, .25), wave(T, (1.6, 0, 0), 2, .3)), pelvis=wave(T, (0, 2.5, 0), 1, .2), face=wave(T, (0, 4, 3, 0), 1, .33))
    twirl = lambda t: np.array([math.cos(t * math.pi * 4 / 3), 0, math.sin(t * math.pi * 4 / 3), 0]) * .013
    c['idle'] = clip(r, T, k, hand_r=wave(T, (0, 12, 22), 4, .1), reach_r=both(rides(r, T, k, at, 'head', 'neck_01', **kw), twirl), **kw)
    # and the head comes round, in its own time
    k = {0: QUEUE, .3: dict(face=(9, 7, -8, 1), chest=(9, 3, -4)), 1.3: dict(face=(9, 0, 38, 1)), 2.4: dict(face=(7, -6, 90, 1), chest=(8, 1, 17)), 3.2: dict(face=(7, -6, 90, 1))}
    c['turn'] = clip(r, 3.2, k, reach_r=rides(r, 3.2, k, at, 'head', 'neck_01'))
    loose = {**QUEUE, 'reach_r': (0, 0, 0, 0)}
    c['twitch'] = clip(r, 22 / 30, {0: loose, 2 / 30: dict(face=(-14, -34, 32, 1), chest=(-6, -12, 14), clav_l=(0, -20, 0), clav_r=(0, 18, 0), arm_l=(-15, 38, 0), arm_r=(15, 42, 0), elbow_l=(80,), elbow_r=(70,), fist_l=(-.3,), fist_r=(-.3,)),
                                    6 / 30: dict(face=(16, 28, -28, 1), chest=(20, 10, -14), arm_l=(-50, 20, 0), arm_r=(-8, 26, 0), elbow_l=(30,), elbow_r=(95,), foot_l=QUEUE['foot_l']), 9 / 30: {**AIM, 'face': (2, -8, 6, 1)}, 11 / 30: AIM, 22 / 30: {**AIM, **STAND}})
    # blind: one hand goes ahead of him. The right foot comes after
    T = 1.
    left, drag = gait(T, 1.15, duty=.60, lift=.055, strike=9, off=36, wide=-.035, out=6)['foot_l'], gait(T, 1.15, duty=.64, lift=.012, strike=-8, off=44, wide=-.04, out=24)['foot_r']
    c['walk'] = clip(r, T, {0: {**AIM, 'face': (7, 3, 0, 1), 'chest': (15, 0, 0), 'arm_l': (-52, 8, 0), 'elbow_l': (26,), 'hand_l': (-30, 0, 0), 'fist_l': (-.25,), 'arm_r': (-4, 7, 0), 'elbow_r': (14,), 'hand_r': (12, 0, 20), 'fist_r': (.2,), 'hips': (0, -.01, -.035)}}, loop=True, speed=1.15,
                     hips=both(wave(T, (.036, 0, .016), 1, .30), wave(T, (0, 0, .010), 2, .30)), pelvis=both(wave(T, (0, 4, 0), 1, .30), wave(T, (0, 0, -8), 1, 0)), chest=both(wave(T, (0, 9, 0), 1, .30), wave(T, (5, 0, 7), 1, .80)),
                     face=both(wave(T, (0, -9, 0, 0), 1, .38), wave(T, (4, 0, 0, 0), 1, .85)), arm_l=wave(T, (6, 5, 0), 1, .15), arm_r=wave(T, (15, 3, 0), 1, .08), elbow_r=wave(T, (7,), 1, .6), foot_l=left, foot_r=drag)
    T = 20 / 30
    c['charge'] = clip(r, T, {0: {**AIM, 'face': (4, 0, 0, 1), 'chest': (36, 0, 0), 'pelvis': (13, 0, 0), 'hips': (0, -.03, -.06), 'arm_l': (-86, 12, 0), 'arm_r': (-80, 14, 0), 'elbow_l': (24,), 'elbow_r': (30,), 'hand_l': (-30, 0, 0), 'hand_r': (-30, 0, 0), 'fist_l': (-.3,), 'fist_r': (-.3,)}}, loop=True, speed=2.5,
                       hips=both(wave(T, (.018, 0, 0), 1, .22), wave(T, (0, 0, .026), 2, .46)), pelvis=both(wave(T, (0, 0, -12), 1, 0), wave(T, (0, 5, 0), 1, .22)), chest=both(wave(T, (0, 0, 13), 1, .02), wave(T, (0, 7, 0), 1, .25)), face=both(wave(T, (0, -9, 0, 0), 1, .3), wave(T, (6, 0, 0, 0), 2, .15)),
                       arm_l=wave(T, (17, 0, 0), 1, .05), arm_r=wave(T, (17, 0, 0), 1, .55), elbow_l=wave(T, (18,), 1, .1), elbow_r=wave(T, (18,), 1, .6), **gait(T, 2.5, duty=.42, lift=.12, strike=6, off=50, wide=-.045, out=6))
    ready = {**AIM, **STAND}
    c['attack'] = clip(r, 34 / 30, {0: ready, .2: dict(face=(-10, -6, 12, 1), chest=(-10, -6, 24), pelvis=(-5, 0, 8), hips=(0, .05, -.03), arm_r=(-150, 26, 0), arm_l=(-120, 24, 0), elbow_r=(62,), elbow_l=(70,), hand_r=(-35, 0, 0), hand_l=(-35, 0, 0), fist_l=(-.35,), fist_r=(-.35,), reach_r=(.03, -1.08, 1.36, 0), reach_l=(.12, -.98, 1.20, 0), foot_l=(-.025, -.10, .02, 0, 5), foot_r=STAND['foot_r']),
                                   .3: dict(face=(-12, -6, 12, 1), chest=(-12, -6, 24), hips=(0, .06, -.03), foot_l=(-.02, -.26, .09, 0, 5), reach_r=(.03, -1.08, 1.36, 0), reach_l=(.12, -.98, 1.20, 0)),
                                   .4: dict(face=(0, 0, 0, 1), chest=(40, 4, -20), pelvis=(14, 0, -8), hips=(0, -.27, -.10), reach_r=(.03, -1.08, 1.36, 1), reach_l=(.12, -.98, 1.20, 1), hand_r=(10, 0, 0), hand_l=(10, 0, 0), fist_l=(.05,), fist_r=(.05,), foot_l=(-.02, -.42, 0, 0, 5), foot_r=(.025, .09, 0, 38, -12)),
                                   .467: dict(face=(2, 2, 0, 1), chest=(42, 4, -20), hips=(0, -.27, -.11), reach_r=(.03, -1.06, 1.30, 1), reach_l=(.12, -.97, 1.14, 1)),
                                   .633: dict(face=(10, 14, -8, 1), chest=(50, 2, -10), hips=(0, -.25, -.14), reach_r=(.02, -.78, .92, 1), reach_l=(.14, -.74, .90, 1), hand_r=(45, 0, 0), hand_l=(45, 0, 0), fist_l=(.45,), fist_r=(.45,), foot_l=(-.02, -.42, 0, 0, 5), foot_r=(.025, .09, 0, 38, -12)),
                                   .9: dict(foot_l=(-.025, -.24, .05, 0, 5), reach_r=(-.10, -.55, .95, .3), reach_l=(.18, -.52, .95, .3)), 1.0: dict(foot_l=STAND['foot_l'], reach_r=(-.10, -.5, .95, 0), reach_l=(.18, -.5, .95, 0)), 34 / 30: ready})
    # the hammer comes from his left
    c['hit'] = clip(r, 20 / 30, {0: {**ready, 'face': (-8, -16, -18, 1), 'chest': (4, -4, -6)}, 2 / 30: dict(face=(-22, -42, -40, 1), chest=(-15, -17, -22), pelvis=(-7, -6, -8), hips=(-.035, .09, -.05), arm_l=(-70, 48, 0), arm_r=(24, 44, 0), elbow_l=(75,), elbow_r=(28,), fist_l=(-.3,), fist_r=(-.3,), foot_r=(.02, .17, .05, 10, -14)),
                                 5 / 30: dict(face=(-20, -44, -42, 1), chest=(-17, -18, -24), hips=(-.04, .12, -.07), arm_l=(-50, 40, 0), arm_r=(10, 36, 0), foot_r=(.02, .28, 0, 0, -18)), 12 / 30: dict(face=(24, 12, 8, 1), chest=(28, 6, 6), hips=(0, .03, -.09), foot_r=(.02, .28, 0, 12, -18)), 16 / 30: dict(foot_r=(.02, .18, .03, 5, -14)), 20 / 30: ready})
    # down on his back, both hands at the thing: it will not come out
    k = {0: ready, 2 / 30: dict(face=(-24, 24, 22, 1), chest=(-6, 9, 10), hips=(.02, .05, -.06)), .35: dict(face=(-22, 8, 6, 1), chest=(-20, 3, 2), pelvis=(-12, 0, 0), hips=(0, .16, -.26), limp=(1,), foot_l=STAND['foot_l'], foot_r=STAND['foot_r'], knee_l=(4,), knee_r=(4,)),
         .7: dict(face=(-24, 0, 0, 1), chest=(-46, 0, 0), pelvis=(-50, 0, 0), hips=(0, .36, -.62), foot_l=(-.025, -.13, .03, -10, 6), foot_r=(.03, -.10, .10, -20, -14)), .833: dict(hips=(0, .37, -.785), chest=(-66, 0, 0), pelvis=(-74, 0, 0), face=(-30, 0, 0, 1), foot_l=(-.02, -.18, .10, -20, 8), foot_r=(.03, -.36, .16, -40, -14)),
         .933: dict(hips=(0, .36, -.800), chest=(-92, 0, 0), pelvis=(-86, 0, 0), face=(-68, 6, 0, 1), foot_l=(-.02, -.12, 0, 0, 8), foot_r=(.03, -.42, .03, -60, -14)), 1.: FLAT}
    hold = dict(reach_l={0: (0, 0, 0, 0), .10: (0, 0, 0, 0), .30: (0, 0, 0, 1), 1.: (0, 0, 0, 1)}); hold['reach_r'] = hold['reach_l']
    put = lambda k, more: {t: {**k.get(t, {}), **{n: v[t] for n, v in more.items() if t in v}} for t in sorted({*k, *[t for v in more.values() for t in v]})}
    c['fall'] = clip(r, 1, put(k, hold), **grips(1, k))
    T = 80 / 30
    pull = lambda t: np.array([5 * math.sin(2 * math.pi * 7 * t / T), 9 * math.sin(2 * math.pi * 4 * t / T), 0, 0])
    k = {0: FLAT, .45: dict(face=(-44, 16, 0, 1), chest=(-101, 8, 0), pelvis=(-99, 5, 0), hips=(.01, .33, -.70), foot_l=FLAT['foot_l'], foot_r=(.03, -.40, 0, -50, -14)), .85: dict(face=(-62, -10, 0, 1), chest=(-90, -4, 0), pelvis=(-85, -5, 0), hips=(0, .36, -.800), foot_l=FLAT['foot_l'], foot_r=(.03, -.26, .06, -20, -12)),
         1.3: dict(face=(-52, -20, 0, 1), chest=(-88, -15, 0), pelvis=(-86, -16, 0), hips=(-.02, .36, -.785), foot_l=(-.02, -.30, .05, -20, 8), foot_r=(.02, -.10, 0, 0, -12)), 1.75: dict(face=(-42, -4, 0, 1), chest=(-100, -4, 0), pelvis=(-97, -6, 0), hips=(-.01, .34, -.715), foot_l=(-.02, -.44, 0, -58, 10), foot_r=(.02, -.10, 0, 0, -12)),
         2.1: dict(face=(-62, 14, 0, 1), chest=(-91, 5, 0), pelvis=(-86, 4, 0), hips=(0, .36, -.800), foot_l=(-.02, -.36, .02, -30, 8), foot_r=(.02, -.12, 0, 0, -12)), 2.4: dict(foot_l=(-.02, -.20, .05, -8, 8), foot_r=(.03, -.30, .05, -35, -14))}
    c['down'] = clip(r, T, {t: {**v, **GRIP} for t, v in k.items()}, face=pull, **grips(T, k, face=pull, loop=True), loop=True)
    k = {0: FLAT, .35: dict(face=(-28, 0, 0, 1), chest=(-52, 0, 0), pelvis=(-66, 0, 0), hips=(0, .35, -.795), foot_l=(-.02, -.10, 0, 0, 8), foot_r=(.03, -.30, .05, -30, -14)),
         .65: dict(face=(4, 0, 0, 1), chest=(20, 0, 0), pelvis=(-20, 0, 0), hips=(0, .30, -.775), foot_l=(-.02, -.06, 0, 0, 8), foot_r=(.03, -.02, 0, 0, -14), arm_l=(10, 20, 0), arm_r=(10, 20, 0)),
         1.: dict(face=(26, 0, 0, 1), chest=(66, 0, 0), pelvis=(34, 0, 0), hips=(0, .10, -.52), foot_l=(-.02, -.06, 0, 14, 8), foot_r=(.03, .06, 0, 20, -14), limp=(1,), knee_l=(14,), knee_r=(14,), arm_l=(-30, 14, 0), arm_r=(-24, 14, 0), elbow_l=(10,), elbow_r=(10,), fist_l=(.1,), fist_r=(.1,)),
         1.45: dict(face=(44, -10, 0, 1), chest=(72, 0, 0), pelvis=(38, 0, 0), hips=(0, .04, -.17), arm_l=(-8, 6, 0), arm_r=(0, 6, 0)), 1.7: dict(face=(-20, 12, 8, 1), chest=(30, 0, 0), pelvis=(10, 0, 0), hips=(0, 0, -.06), knee_l=(0,), knee_r=(0,)), 2.: {**ready, 'limp': (1,), 'knee_l': (0,), 'knee_r': (0,)}}
    g = grips(2, k)
    floor = lambda m: {0: (0, 0, 0, 1), .12: (0, 0, 0, 1), .35: (m * .34, .46, .05, 1), .65: (m * .30, .40, .05, 1), .8: (m * .28, .1, .20, .8), 1.: (m * .24, -.38, .05, 1), 1.2: (m * .22, -.34, .10, .6), 1.4: (m * .2, -.3, .3, 0), 2.: (m * .2, -.3, .3, 0)}
    fade = lambda f: lambda t: f(t) * (1 - smooth(t, .10, .35))
    c['getup'] = clip(r, 2, put(k, dict(reach_l=floor(1), reach_r=floor(-1))), reach_l=fade(g['reach_l']), reach_r=fade(g['reach_r']))
    # one more. A hand goes up for it again, and does not get there
    k = {0: FLAT, 2 / 30: dict(face=(-26, 0, 0, 1), chest=(-68, 0, 0), pelvis=(-80, 0, 0), foot_l=(-.02, -.16, .16, 10, 8), foot_r=(.03, -.26, .22, 0, -14)), 6 / 30: dict(face=(-66, -8, 0, 1), chest=(-93, 0, 0), pelvis=(-86, 0, 0), foot_l=(-.02, -.30, .03, -25, 8), foot_r=(.03, -.42, 0, -60, -14)),
         .5: dict(foot_l=(-.02, -.36, 0, -40, 12)), 1.: dict(face=(-60, 4, 0, 1), foot_l=(-.02, -.43, 0, -58, 20)), 1.5: dict(face=(-62, 10, 0, 1)), 2.: dict(face=(-64, 42, 0, 1), chest=(-92, 2, 0)), 2.4: dict(face=(-64, 42, 0, 1), fist_l=(.35,), fist_r=(.3,))}
    g = grips(2.4, k)
    floor = dict(reach_l={0: (0, 0, 0, 1), 3 / 30: (.40, .70, .30, 1), 7 / 30: (.62, .66, .045, 1), 2.4: (.62, .66, .045, 1)}, reach_r={0: (0, 0, 0, 1), 3 / 30: (-.40, .70, .30, 1), 7 / 30: (-.58, .58, .045, 1), .6: (-.58, .58, .045, 1), 1.3: (-.24, .72, .34, 1), 1.45: (-.24, .72, .33, 1), 1.63: (-.46, .56, .045, 1), 2.4: (-.46, .56, .045, 1)},
                 limp={0: (0,), 2.4: (0,)}, hand_l={0: (25, 0, 0), 7 / 30: (-10, 0, 0), 2.4: (-6, 0, 0)}, hand_r={0: (25, 0, 0), 7 / 30: (-10, 0, 0), 1.3: (20, 0, 0), 1.63: (-6, 0, 0), 2.4: (-6, 0, 0)}, fist_l={0: (.6,), 7 / 30: (.1,)}, fist_r={0: (.6,), 7 / 30: (.1,), 1.3: (.05,), 1.63: (.3,)})
    fade = lambda f: lambda t: f(t) * (1 - smooth(t, .0, .08))
    c['die'] = clip(r, 2.4, put(k, floor), reach_l=fade(g['reach_l']), reach_r=both(fade(g['reach_r']), lambda t: np.array([math.sin(t * 61), math.sin(t * 53), math.sin(t * 67), 0]) * .006 * smooth(t, .7, 1.1) * smooth(t, 1.5, 1.4)))
    return c


FIGURES = dict(officer=officer, held=held, ear=ear)

if __name__ == '__main__':
    for n in sys.argv[1:] or FIGURES:
        FIGURES[n]()
