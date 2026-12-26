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
    'P' remembers where each point was on the pattern: seams and tape are drawn there and hang with the cloth."""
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
    g.pt = {'P': g.v.copy(), 'w': carry(t.v, t.pt['w'], g.v), 'arm': carry(t.v, a, g.v)[:, None], 'along': np.where(left, way[0, 1] * L[0], way[1, 1] * L[1])[:, None]}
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
    m = f.mean(0); f = m + (f - m) * [1.16, 1.10, 1.08]
    f = np.r_[f[f[:, 2] < .115], f[f[:, 2] < .04] * [1, 1, 0]]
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
    g = hang(pts, np.linspace(1.0, .20, 60), lambda z: .012 + .012 * smooth(z, .7, .3), n=48)
    n = g.normals()
    fold = noise(g.v, .16, 3 if m > 0 else 9, 2, stretch=(1, 1, 2.6)) * (.004 + .012 * smooth(np.abs(g.v[:, 2] - .70), .22, .0) + .014 * smooth(g.v[:, 2], .42, .2))
    g.v += n * fold[:, None]
    b = p.geo('body')
    g.pt = {'w': carry(b.v, b.pt['w'], g.v)}
    return g


VENT = .98
TAPE = [('z', 1.30, 1.365), ('z', 1.07, 1.135), ('z', .70, .765), ('along', .23, .29), ('along', .49, .55)]
BRACE, PATCH = (.066, .124), (.17, 1.50, 1.63)


def officer_coat_low(p, high):
    """Cuts the tape, the blank patch and the front vent into a light copy of the coat. Material 1 = tape."""
    g = high.decimate(1500)
    g.pt['lock'] = g.border()[:, None] * 1.
    ahead = lambda q, s: np.maximum(s, (q[:, 1] + .02) * 4)                                        # this line runs down the front only
    behind = lambda q, s: np.maximum(s, (.02 - q[:, 1]) * 4)
    lines = [lambda q, a, v=v, k=k: (q[:, 2] if k == 'z' else a) - v for k, *ab in TAPE for v in ab]
    lines += [lambda q, a, v=v: ahead(q, np.abs(q[:, 0]) - v) for v in BRACE] + [lambda q, a: ahead(q, q[:, 0])]
    lines += [lambda q, a: behind(q, np.abs(q[:, 0]) - PATCH[0])] + [lambda q, a, v=v: behind(q, q[:, 2] - v) for v in PATCH[1:]]
    for f in lines:
        g, _ = split(g, f(g.pt['P'], g.pt['along'][:, 0]))
    m = lambda a: a[g.f].mean(1)
    P, arm, along = m(g.pt['P']), m(g.pt['arm'][:, 0]) > .5, m(g.pt['along'][:, 0])
    ax, back = np.abs(P[:, 0]), P[:, 1] > -.02
    tape = ~arm & ~back & (ax > BRACE[0]) & (ax < BRACE[1]) & (P[:, 2] > TAPE[0][2]) | ~arm & back & (ax < PATCH[0]) & (P[:, 2] > PATCH[1]) & (P[:, 2] < PATCH[2])
    for k, a, b in TAPE:
        tape |= (~arm & (P[:, 2] > a) & (P[:, 2] < b)) if k == 'z' else (arm & (along > a) & (along < b))
    g.mat = tape.astype(int)
    left = P[:, 0] > 0
    chart = np.where(arm, 3 + left * 2 + (P[:, 1] > np.interp(along, [0, .3, .7], [0, .0, -.12])), np.where(back, 2, left * 1))
    q, n = g.pt['P'], len(g.v)                                    # the vent: the right front edge gets its own points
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
    for dr, dz, rest in ((-.004, -.02, None), (.002, .030, None), (.016, .037, None), (.044, 0, .012), (.074, 0, .007)):
        r = r0 + dr + (tip * .045 if dr > .07 else 0)
        x, y = np.sin(f) * r, c[1] + np.cos(f) * r
        z = z0 + dz
        if rest is not None:
            for j in range(len(f)):
                h = tree.ray_cast(Vector((x[j], y[j], 2.2)), Vector((0, 0, -1)))
                z[j] = min(h[0].z + rest if h[0] else z[j], z0[j] + .03)
        rows.append(np.c_[x, y, z])
    v = np.concatenate(rows); n = len(f)
    q = [[k * n + j, k * n + j + 1, (k + 1) * n + j + 1, (k + 1) * n + j] for k in range(4) for j in range(n - 1)]
    g = Geo(v, np.array(q)[:, ::-1])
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


def officer():
    p = officer_body(); wear_away(p)
    r = p.rig
    coat = cached('coat1', lambda: officer_coat(p))
    P, S = {}, 1024                                               # name: (light, heavy)
    head = cached('head1', lambda: officer_head(p))
    b = head.pt['b']
    face = np.clip(smooth(-b[:, 1], .02, .10) * smooth(b[:, 2], .60, .66) + .5 * np.clip(touched('l-ear-scale-decr')[:1], 0, 0), 0, 1)
    P['head'] = head.decimate(2700, dense=face), head
    for s in 'lr':
        h = hand(p, s)
        P['hand_' + s] = h.decimate(640), h
        e = p.geo(f'helper-{s}-eye'); P['eye_' + s] = e, e.subdivide(1)
    t = p.geo('helper-upper-teeth', 'helper-lower-teeth'); P['teeth'] = t, t.subdivide(1)
    low, chart = officer_coat_low(p, coat)
    P['coat'] = low, coat
    c = officer_collar(p, coat); P['collar'] = c, c.subdivide(2)
    for s in 'lr':
        h = trouser(p, s); P['trouser_' + s] = h.decimate(360), h
        h = boot(p, s); P['boot_' + s] = h.decimate(260), h
    skirt(r, low, 1.16, .56, VENT)
    for k, (lo, hi) in P.items():
        if k == 'coat':
            lo = unwrap(lo, chart)
        elif k in ('head', 'hand_l', 'hand_r', 'eye_l', 'eye_r', 'teeth'):
            lo = base_uv(lo, {'head': 1.7, 'eye_l': 2.2, 'eye_r': 2.2, 'teeth': .8}.get(k, 1.3))
        else:                                                     # tubes: cut down the inside and the outside
            f = lo.v[lo.f].mean(1); m = f.mean(0)
            q = lo.normals()[lo.f].mean(1)
            lab = (f[:, 1] > m[1]) if k != 'collar' else np.zeros(len(f), int)
            if 'boot' in k:
                lab = np.where(q[:, 2] < -.8, 2, lab)
            lo = unwrap(lo, lab)
            if 'trouser' in k or 'boot' in k:
                lo.uv['uv'] *= .7
        P[k] = lo, hi
    print('uv used', round(pack([lo for lo, _ in P.values()], .003), 2), {k: lo.ntris() for k, (lo, _) in P.items()}, sum(lo.ntris() for lo, _ in P.values()))
    for (_, hi), a in zip(P.values(), occlusion([hi for _, hi in P.values()])):
        hi.pt['ao'] = a[:, None]
    im = officer_paint(P, S).images()
    from PIL import Image
    if os.environ.get('CHAR_CACHE'):
        for k, a in im.items():
            Image.fromarray(a).save(f'{os.environ["CHAR_CACHE"]}/officer_{k}.png')
    face_, rest = join(*[P[k][0] for k in ('head', 'eye_l', 'eye_r', 'teeth')]), [P[k][0] for k in P if k not in ('head', 'eye_l', 'eye_r', 'teeth')]
    for g in rest:
        w = g.pt['w']; g.pt = {'w': np.c_[w, np.zeros((len(w), len(r.names) - w.shape[1]))]}
    face_.pt = {k: a for k, a in face_.pt.items() if k == 'w' or k.startswith('m_')}
    for k in 'mouth', 'eyes_open', 'scream':
        face_.pt['m_' + k] = face_.pt['m_' + k]
    export('officer', {'officer_face': face_, 'officer_body': join(*rest)}, [('officer', im), ('reflective', im)], r, officer_clips(r))


def officer_paint(P, S):
    out = []
    for k, (lo, hi) in P.items():
        b = bake(lo, hi, S)
        b['mat'] = lo.mat[np.r_[np.arange(len(lo.f)), np.nonzero(lo.f[:, 3] != lo.f[:, 2])[0]]][b['tri']]
        t = Paint(b, S)
        ao = b['ao'][:, 0] if 'ao' in b else np.ones(len(b['P']))
        q = b['P']
        if k in ('head', 'hand_l', 'hand_r'):
            t.mix('a99c86', 1, .5)
            t.mix('8d7f74', smooth(noise(q, .09, 1), -.2, .8) * .6)
            t.mix('b9a68e', smooth(noise(q, .03, 2), .1, .9) * .4)
            t.mix('6d5a58', smooth(noise(q, .05, 3), .35, .9) * .45)
            if k == 'head':
                m = b['mask']
                t.mix('6b4f4d', m[:, 0] * .7, .35); t.mix('5d4742', m[:, 1] * .55); t.mix('120a0a', m[:, 5] * 1.2, .3)
                t.mix('c7b59f', b['worn'][:, 0] * .5, .22)
            else:
                t.mix('4a2320', smooth(b['worn'][:, 0], .1, .4) * .9, .35); t.mix('d8ccb0', smooth(b['worn'][:, 0], .45, .7), .3)
        elif k.startswith('eye'):
            t.mix('c9c2b2', 1, .12); d = np.hypot(b['b'][:, 0] - np.sign(b['b'][:, 0]) * .0315, b['b'][:, 2] - b['b'][:, 2].mean())
            t.mix('1a1512', smooth(d, .0065, .0045), .08)
        elif k == 'teeth':
            t.mix('8a7a58', 1, .3)
        elif k in ('coat', 'collar'):
            t.mix('a9b10a', 1, .38)
            t.mix('6f7408', smooth(noise(q, .35, 4), -.3, .7) * .5); t.mix('30300c', smooth(noise(q, .12, 5, stretch=(1, 1, .3)), .1, .9) * .35)
            t.mix('23200f', smooth(q[:, 2] + .06 * noise(q, .1, 6), .80, .56) * .75, .5)
            t.mix('b8b8b0', b['mat'], .3)
        elif k.startswith('trouser'):
            t.mix('1b1c22', 1, .55)
        else:
            t.mix('100f0e', 1, .35)
        t.mul(.35 + .65 * ao)
        out.append((b, t))
    keys = ('px', 'P', 'N', 'gu', 'gv', 'hN')
    m = Paint({k: np.concatenate([b[k] for b, _ in out]) for k in keys}, S)
    m.col, m.rough, m.h = (np.concatenate([getattr(t, k) for _, t in out]) for k in ('col', 'rough', 'h'))
    return m


# ── Clips ────────────────────────────────────────────────────────────────────
LAID = dict(neck=(2, -46, 0), head=(4, -40, -4), chest=(5, -5, 0), clav_r=(0, 15, 0), clav_l=(0, 3, 0), elbow_l=(9,), elbow_r=(12,), arm_l=(0, 6, 0), arm_r=(0, -5, 0), fist_l=(.12,), fist_r=(.3,))
UP = dict(neck=(8, 0, 0), head=(-9, 0, 0), chest=(1, 0, 0), clav_r=(0, 0, 0), clav_l=(0, 0, 0), elbow_l=(3,), elbow_r=(3,), arm_l=(0, 4, 0), arm_r=(0, -4, 0), fist_l=(-.1,), fist_r=(-.1,))


def officer_clips(r):
    c = {}
    c['idle'] = clip(r, 6, {0: LAID, 1.6: dict(chest=(7, -5.6, 0)), 3.1: dict(chest=(5, -5, 0)), 4.6: dict(chest=(7, -5.6, 0))}, loop=True)
    T = 51 / 30
    c['walk'] = clip(r, T, {0: LAID}, loop=True, speed=.85, hips=lambda t: wave(T, (.022, 0, 0), 1, .31)(t) + wave(T, (0, 0, .012), 2, .33)(t),
                     pelvis=lambda t: wave(T, (0, 0, -5), 1, 0)(t) + wave(T, (0, -2.5, 0), 1, .3)(t), chest=lambda t: wave(T, (0, 0, 3), 1, .05)(t) + wave(T, (1.5, 0, 0), 2, .08)(t),
                     arm_l=wave(T, (9, 0, 0), 1, 0), arm_r=wave(T, (-4, 0, 0), 1, .04), head=wave(T, (0, -2, 0), 2, .12), **gait(T, .85, duty=.64, lift=.05, strike=10, off=32))
    c['listen'] = clip(r, 3, {0: LAID, 1.2: dict(chest=(24, -8, 38), hips=(0, .06, -.05))})
    c['knock'] = clip(r, 2.2, {0: {**LAID, 'reach_r': (-.12, -.30, 1.70, .6)}, .30: dict(reach_r=(-.12, -.22, 1.72, 1)), .45: dict(reach_r=(-.12, -.36, 1.70, 1), fist_r=(1,)), .62: dict(reach_r=(-.12, -.24, 1.72, 1)), .842: dict(reach_r=(-.12, -.36, 1.70, 1)),
                                1.02: dict(reach_r=(-.12, -.24, 1.72, 1)), 1.221: dict(reach_r=(-.12, -.36, 1.70, 1))})
    c['snap'] = clip(r, 1, {0: LAID, .03: LAID, .17: UP})
    T = 19 / 30
    c['stalk'] = clip(r, T, {0: UP}, loop=True, speed=3.65, hips=wave(T, (.015, 0, 0), 1, .25), pelvis=lambda t: wave(T, (0, 0, -9), 1, 0)(t) + wave(T, (0, -4, 0), 1, .25)(t), **gait(T, 3.65, duty=.5, lift=.10, strike=18, off=48))
    c['grab'] = clip(r, 1.4, {0: UP, .18: dict(chest=(34, 0, 0), neck=(18, 0, 0), head=(-30, 0, 0), reach_l=(.12, -.62, 1.62, 1), reach_r=(-.12, -.62, 1.62, 1), fist_l=(.25,), fist_r=(.25,))}, morphs=dict(scream={0: 0, .25: 0, .8: 1}))
    c['stand_listen'] = clip(r, 2.4, {0: LAID, 1.4: dict(chest=(12, -48, 0), pelvis=(0, -16, 0), hips=(.10, .05, -.1), neck=(5, -24, 0), head=(4, -20, 0))})
    for k in c.values():
        sway(r, k)
    return c


FIGURES = dict(officer=officer)

if __name__ == '__main__':
    for n in sys.argv[1:] or FIGURES:
        FIGURES[n]()
