"""The people and the things in Nightjar House -> assets/char/*.glb. See docs/assets.md, "Characters".

    <blender python> tools/characters.py [officer held neighbour_a ...]      (no names = all)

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
        L.update({f'calf_{s}': 1.34, f'thigh_{s}': 1.14, f'lowerarm_{s}': 1.3, f'upperarm_{s}': 1.12, f'foot_{s}': 1.08})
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
    """Traffic coat. Cut around the body with its arms out, then the arms come down and gravity does the folds."""
    i = p.rig.i
    up = {'upperarm_l': rot(y=-38), 'upperarm_r': rot(y=38), 'lowerarm_l': rot(x=-14), 'lowerarm_r': rot(x=-14)}
    mid = lambda k: {b: rot(*[k * a for a in e]) for b, e in (('upperarm_l', (0, -38, 0)), ('upperarm_r', (0, 38, 0)), ('lowerarm_l', (-14, 0, 0)), ('lowerarm_r', (-14, 0, 0)))}
    body, w = p.geo('body'), p.pt['w']
    pose = lambda D: p.rig.skin(p.v, w, *p.rig.fk(D))
    rest, q = p.v, Person.__new__(Person)
    q.v, q.pt, q.rig = pose(up), p.pt, p.rig
    R, P = p.rig.fk(up)
    arm = lambda g: np.clip(g.pt['w'][:, [i(b + s) for b in ('upperarm_', 'lowerarm_', 'hand_') for s in 'lr']].sum(1), 0, 1)
    t = q.geo('helper-tights')
    t = t.keep(t.v[t.f].mean(1)[:, 2] > 1.02)
    a = arm(t)
    trunk = t.v[(a < .05) & (t.v[:, 2] < 1.74)]
    t.v = t.v + t.normals() * ((.016 * (1 - a) + .034 * a) * (1 - .3 * smooth(t.v[:, 2], 1.62, 1.74) * (1 - a)))[:, None]
    t.v = t.smooth(.6, 4)
    hem = .64
    g = voxel([cap(t), cap(hang(trunk, np.linspace(1.70, hem - .1, 40), lambda z: .03 + .075 * np.clip((1.45 - z) / .8, 0, 1)))], .0125)
    g.v = g.smooth(.6, 8)
    g = cut(g, g.v[:, 2] - hem)
    for s in 'lr':                                                # a little too short in the arm
        e, h = P[i('lowerarm_' + s)], P[i('hand_' + s)]
        d = (h - e) / np.linalg.norm(h - e)
        k = -((g.v - h) @ d) - .055
        k[np.linalg.norm(np.cross(g.v - h, d), axis=1) > .13] = 1
        g = cut(g, k)
    n = p.rig.head[i('neck_01')]
    d = np.array([0, -.35, 1.]) / np.linalg.norm([0, -.35, 1.])
    k = .012 - (g.v - n) @ d
    k[np.hypot(g.v[:, 0], g.v[:, 1] - n[1]) > .16] = 1
    g = cut(g, k)
    g = biggest(cut(g, np.where(g.v[:, 1] < n[1] - .02, np.abs(g.v[:, 0]) - np.interp(g.v[:, 2], [1.60, 1.70, 1.95], [-.004, .024, .125]), 1.)))
    g.pt = {'P': g.v.copy(), 'w': carry(t.v, t.pt['w'], g.v), 'arm': carry(t.v, a, g.v)[:, None]}
    low = body.decimate(9000)
    col = low.copy(); col.v = p.rig.skin(low.v, low.pt['w'], *p.rig.fk(up))
    moves = [(int(8 + 7 * j), p.rig.skin(low.v, low.pt['w'], *p.rig.fk(mid(1 - j / 5)))) for j in range(1, 6)]
    pin = (np.linalg.norm((g.v - n) * [1, 1, .6], axis=1) < .105) | ((np.abs(g.v[:, 0]) < .10) & (g.v[:, 2] > 1.84))
    return drape(g, [col], pin=pin, frames=66, moves=moves, mass=.7, stiff=45, bend=45, grow=.035, damp=8)


FIGURES = {}

if __name__ == '__main__':
    for n in sys.argv[1:] or FIGURES:
        FIGURES[n]()
