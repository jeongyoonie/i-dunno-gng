"""The living, and the neighbours -> assets/char/*.glb. See docs/assets.md, "Characters".

    <blender python> tools/people.py [hands neighbour_a neighbour_b neighbour_c you unit_para unit_pc]      (no names = all)
"""
import sys
from characters import *


# ── Hands, bare: any adult's ─────────────────────────────────────────────────

LIVING = 'a07d69', ('86604f', '9c5949', '8d7360', '76656a', '6b4a3b')


def plain_hand(p, s, up=.05, fine=1):
    """Hand and wrist, up to `up` above it."""
    i, H, b = p.rig.i, p.rig.head, p.geo('body')
    e, h = H[i('lowerarm_' + s)], H[i('hand_' + s)]
    own = b.pt['w'][:, [i(n) for n in p.rig.names if n.endswith('_' + s) and n.split('_')[0] in FINGERS + ('hand', 'thumb', 'lowerarm')]].sum(1)
    g = b.keep(((b.v - h) @ unit(h - e) > -up)[b.f].all(1) & (own > .5)[b.f].all(1))
    g = g.subdivide(fine)
    _, B = palm(p.rig, s)
    n, out = g.normals(), 0
    back = smooth(-(n @ B[:, 2]), .1, .6)
    for f in FINGERS:                                              # the cords under the skin, and the creases over the joints
        a, c, d = (H[i(f'{f}_0{j}_{s}')] for j in (1, 2, 3))
        r, t = to_path(g.v, [h + (a - h) * .3, a])
        out = out + .0012 * np.exp(-(r / .006) ** 2) * back * smooth(t, 0, .3)
        out = out + .0018 * np.exp(-(np.linalg.norm(g.v - a, axis=1) / .011) ** 2) * back
        for q in (c, d):
            u = unit(d - a); x = (g.v - q) @ u; near = np.exp(-(np.linalg.norm(g.v - q, axis=1) / .009) ** 2 * .8)
            out = out + near * back * (.0010 - .0006 * (np.abs((x / .0032) % 1 - .5) < .2))
    g.v = g.v + n * out[:, None]
    g.pt['joint'] = np.max([back * np.exp(-(np.linalg.norm(g.v - H[i(f'{f}_0{j}_{s}')], axis=1) / (.012, .008, .007)[j - 1]) ** 2) for f in FINGERS for j in (1, 2, 3)], 0)[:, None]
    return g


def palm(r, s):
    """The big knuckle of a hand at rest, and [thumb side, fingers, out of the palm] as columns."""
    H, i = r.head, r.i
    k = H[i('middle_01_' + s)]; f = unit(k - H[i('hand_' + s)])
    a = H[i('index_01_' + s)] - H[i('pinky_01_' + s)]; a = unit(a - f * (a @ f))
    d = [unit(r.tail[i(f'middle_0{j}_{s}')] - H[i(f'middle_0{j}_{s}')]) for j in (1, 3)]
    n = np.cross(a, f)
    return k, np.stack([a, f, n * np.sign(n @ (d[1] - d[0]))], 1)


def curl(r, s, q, thumb=None):
    """Finger rotations: q flexes index .. pinky, 1 = a fist. As body.solve does it."""
    D = {}
    for f, k in zip(FINGERS + ('thumb',), (*q, thumb or 0)):
        b = [f'{f}_0{j}_{s}' for j in (1, 2, 3)]
        d = [unit(r.tail[r.i(n)] - r.head[r.i(n)]) for n in b]
        for n, a in zip(b, (74, 88, 55) if f != 'thumb' else (18, 32, 45)):
            D[n] = turn(np.cross(d[0], d[2]), a * k)
    return D


def touch(r, s, D, goal, pad=.007):
    """Bends the fingers named in goal until their pads reach those points (rest space). D comes back with them in it."""
    from scipy.optimize import least_squares
    D = dict(D); _, B = palm(r, s); H, i = r.head, r.i
    for f, to in goal.items():
        b = [f'{f}_0{j}_{s}' for j in (1, 2, 3)]
        h = [H[i(n)] for n in b] + [r.tail[i(b[2])]]
        d = [unit(h[j + 1] - h[j]) for j in range(3)]
        ax = unit(np.cross(d[0], d[2])); front = unit(np.cross(ax, d[2])) * pad

        def turns(x):
            if f == 'thumb':
                q = turn(x[:3] + 1e-9, np.linalg.norm(x[:3])) if np.abs(x[:3]).max() > 1e-6 else np.eye(3)
                return q, turn(ax, x[3]), turn(ax, x[4])
            return turn(B[:, 2], x[1]) @ turn(ax, x[0]), turn(ax, x[2]), turn(ax, .6 * x[2])

        def miss(x):
            R, at = np.eye(3), h[0]
            for j, q in enumerate(turns(x)):
                R = R @ q; at = at + R @ (h[j + 1] - h[j])
            return np.r_[(at + R @ front - to) / .001, (x - rest) / soft]
        rest, soft = (np.array([0, 0, 0, 15., 15.]), np.array([25., 25, 25, 25, 25])) if f == 'thumb' else (np.array([30., 0, 40.]), np.array([60., 20, 60.]))
        x = least_squares(miss, rest).x
        for n, q in zip(b, turns(x)):
            D[n] = q
    return D


# ── First person ─────────────────────────────────────────────────────────────
# Everything below is in the player's eyes: x to the right, y away, z up. The camera is at 0.

PHONE = np.array([.039, .076, .0047])                              # half of it
SCREEN = np.array([.0355, .0632])


def sleeve(seed=0, fine=1):
    """Dark hoodie: a ribbed cuff, and the arm bunching over it. The cuff's edge is at 0, the elbow up +z; x = the wide way of the wrist."""
    zs = np.r_[np.linspace(-.004, .05, 8 * fine), np.linspace(.056, .34, 22 * fine)]
    r = np.interp(zs, [-.004, .0, .045, .054, .075, .13, .34], [.0315, .0335, .0325, .036, .048, .050, .060])
    th = np.linspace(0, 2 * np.pi, 20 * fine, endpoint=False)
    g = tube([np.c_[1.13 * q * np.cos(th), .92 * q * np.sin(th), np.full(len(th), z)] for z, q in zip(zs[::-1], r[::-1])])
    z = g.v[:, 2]; loose = smooth(z, .05, .075); n = g.normals()
    ring = noise(g.v * [.55, .55, 1.], .040, 71 + seed, 2) + .5 * noise(g.v * [.4, .4, 1], .10, 72 + seed, 2)
    g.v += n * (loose * ring * .0085)[:, None]
    return g


def slab(fine=1):
    """The phone. Face to -y, on its own axes. Material 1 = the glass that is drawn on."""
    n = 5 * fine; a = np.linspace(0, np.pi / 2, n); c = .0085
    turnings = [(sx * (PHONE[0] - c) + c * np.cos(o + b), sz * (PHONE[1] - c) + c * np.sin(o + b)) for o, sx, sz in ((0, 1, 1), (np.pi / 2, -1, 1), (np.pi, -1, -1), (np.pi * 1.5, 1, -1)) for b in a]
    e = np.array(turnings); y = PHONE[2]
    rim = lambda k, d: np.c_[e[:, 0] * k[0], np.full(len(e), d), e[:, 1] * k[1]]
    k = lambda m: 1 - m / PHONE[:2]
    g = tube([rim(k(q), d) for q, d in ((.0032, y), (.0010, y * .8), (0, y * .35), (0, -y * .45), (.0008, -y * .85), (.0022, -y))])
    m = len(e); f = [[0, j, j + 1, j + 1] for j in range(1, m - 1)] + [[5 * m, 5 * m + j + 1, 5 * m + j, 5 * m + j] for j in range(1, m - 1)]
    g = Geo(g.v, np.r_[g.f, f])
    q = Geo([[x * SCREEN[0], -y - .0003, z * SCREEN[1]] for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [[0, 1, 2, 3]], uv={'uv': [[[0, 0], [1, 0], [1, 1], [0, 1]]]}, mat=[1])
    return g, q


def prop(name, file='props_home'):
    """A prop's mesh as the game has it: the thing in your hand is the thing you picked up. Material = index of its own."""
    import struct
    d = open(f'{ROOT}/assets/{file}.glb', 'rb').read(); n = struct.unpack('<I', d[12:16])[0]
    J, B = json.loads(d[20:20 + n]), d[28 + n:]

    def acc(k):
        a = J['accessors'][k]; b = J['bufferViews'][a['bufferView']]; t = {5126: '<f4', 5123: '<u2', 5125: '<u4', 5121: '|u1'}[a['componentType']]
        w = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]; o = b.get('byteOffset', 0) + a.get('byteOffset', 0); size = np.dtype(t).itemsize * w
        q = b.get('byteStride', size)
        return np.stack([np.frombuffer(B, t, w, o + i * q) for i in range(a['count'])])
    m = next(x for x in J['nodes'] if x['name'] == name + '_mesh'); out = []
    for k, p in enumerate(J['meshes'][m['mesh']]['primitives']):
        v = acc(p['attributes']['POSITION']).astype(float) + m.get('translation', [0, 0, 0]); f = acc(p['indices']).reshape(-1, 3)
        out.append(Geo(np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1), np.c_[f, f[:, 2]], mat=np.full(len(f), k)))
    return join(*out)


def place(r, s, at, f, n):
    """Rest space -> view: the big knuckle goes to `at`, the fingers point along f, the palm looks along n."""
    k, B = palm(r, s); f = unit(np.array(f, float)); n = np.array(n, float); n = unit(n - f * (n @ f))
    R = np.stack([np.cross(f, n) * np.sign(np.cross(B[:, 1], B[:, 2]) @ B[:, 0]), f, n], 1) @ B.T
    return R, np.array(at) - R @ k


def limb(r, s, M, elbow):
    """Where the forearm goes once the wrist has bent: (R, t) for whatever hangs on it, rest space -> view, and the sleeve's own frame."""
    R, t = M; H, i = r.head, r.i
    w, e = R @ H[i('hand_' + s)] + t, unit(R @ (H[i('lowerarm_' + s)] - H[i('hand_' + s)]))
    to = unit(np.array(elbow, float) - w); c = np.cross(e, to)
    Q = turn(c, math.degrees(math.asin(min(np.linalg.norm(c), 1)))) if np.linalg.norm(c) > 1e-4 else np.eye(3)
    side = R @ palm(r, s)[1][:, 0]; side = unit(side - to * (side @ to))
    return Q @ R, w - Q @ R @ H[i('hand_' + s)], (np.stack([side, np.cross(to, side), to], 1), w + to * .012)


def held_out(r, s, g, cloth, M, D, elbow):
    """A posed hand and its sleeve, in view."""
    R, t = M; A, a, (S, o) = limb(r, s, M, elbow)
    k = np.clip(g.pt['w'][:, [r.i('lowerarm_' + s)]], 0, 1)
    v = r.skin(g.v, g.pt['w'], *r.fk(D))
    h = g.copy(); h.v = (v @ R.T + t) * (1 - k) + (g.v @ A.T + a) * k
    c = cloth.copy(); c.v = cloth.v @ S.T + o
    return h, c


def handle(r, s, D, M):
    """The middle of what a fist is closed round, and the way it runs (towards the thumb), in view."""
    R, P = r.fk(D); _, B = palm(r, s); c = []
    for f in FINGERS:
        b = [r.i(f'{f}_0{j}_{s}') for j in (1, 2, 3)]
        tip = P[b[2]] + R[b[2]] @ (r.tail[b[2]] - r.head[b[2]])
        c.append(np.mean([P[b[0]] + B[:, 2] * .016, P[b[1]], P[b[2]], tip], 0))
    c = np.array(c); m = c.mean(0); u = np.linalg.svd(c - m)[2][0]; u = u * np.sign(u @ B[:, 0])
    return M[0] @ m + M[1], M[0] @ u


def rigid(g, B, at):
    q = g.copy(); q.v = g.v @ np.asarray(B).T + at
    return q


def axes(x, y):
    """Columns: x kept, y as near as it can be."""
    x = unit(np.asarray(x, float)); y = np.asarray(y, float); y = unit(y - x * (x @ y))
    return np.stack([x, y, np.cross(x, y)], 1)


def phone_hand(r, g, cloth, box):
    """Left hand. Returns hand, sleeve and phone, in view."""
    B = rot(x=-9) @ rot(z=-8) @ rot(y=6); at = np.array([-.170, .262, -.079])
    on = lambda x, y, z: at + B @ [x, -y, z]                       # phone's own: right, towards you, up
    M = place(r, 'l', on(-.006, -.030, -.034), B @ [.36, -.06, .92], B @ [.20, -1, .05])
    back = lambda p: (p - M[1]) @ M[0]
    W, T = PHONE[0], PHONE[2]
    goal = dict(index=on(W + .003, T, .022), middle=on(W + .004, T, -.002), ring=on(W + .003, T, -.025), pinky=on(W, T, -.046), thumb=on(-W + .002, T + .004, .040))
    D = touch(r, 'l', {}, {f: back(p) for f, p in goal.items()})
    return *held_out(r, 'l', g, cloth, M, D, (-.34, .05, -.47)), *[rigid(b, B, at) for b in box]


def hammer_hand(r, g, cloth, tool):
    """Right hand. The prop lies on its side, head to +x, face to -y."""
    up = [-.10, .56, .82]
    M = place(r, 'r', (.205, .300, -.185), [-.30, .86, -.42], [-.95, -.30, .0])
    D = curl(r, 'r', (.90, .96, 1., 1.02), .5)
    m, u = handle(r, 'r', D, M)
    Q = turn(np.cross(u, unit(np.array(up))), math.degrees(math.acos(unit(np.array(up)) @ u)))      # turn the whole hand until the handle runs that way
    M = Q @ M[0], m + Q @ (M[1] - m)
    h, c = held_out(r, 'r', g, cloth, M, D, (.30, .02, -.44))
    x = unit(np.array(up)); B = axes(x, [.25, -1, .3])
    return h, c, rigid(tool, B, m - B @ [-.095, 0, .0145])


FISTS = {0: ((-.110, .335, -.128), (.16, .97, -.10), (.12, -.20, -.97), (-.30, .02, -.42)), 1: ((-.170, .300, -.105), (.02, .98, .10), (.05, .05, -1.), (-.42, .02, -.36))}


def cord_hands(r, left, right, cloth, pull):
    """Both fists and the middle of the cord in each. pull 0: slack between them, 1: as far apart as it goes."""
    at, f, n, e = FISTS[pull]; out, ends = [], []
    for s, g, m in (('l', left, 1), ('r', right, -1)):
        k = np.array([m, 1, 1.])
        M, D = place(r, s, at * k, f * k, n * k), curl(r, s, (.98, 1.03, 1.05, 1.08), .75)
        out += held_out(r, s, g, cloth, M, D, e * k); ends.append(handle(r, s, D, M))
    return out, ends


def coil(path, turns, rad, wire=.0021, seg=7, sides=3):
    """Telephone cord along a path."""
    t = np.linspace(0, 1, turns * seg + 1); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    p = np.stack([np.interp(t * L[-1], L, path[:, k]) for k in range(3)], 1); d = unit(np.gradient(p, axis=0))
    x = unit(np.cross(d, [0, 1., 0])); y = np.cross(d, x); a = t[:, None] * turns * 2 * np.pi
    c = p + (np.cos(a) * x + np.sin(a) * y) * rad
    u = unit(np.gradient(c, axis=0)); o = unit(c - p); q = np.cross(u, o); b = 2 * np.pi * np.arange(sides) / sides
    g = tube([c[i] + wire * (np.cos(b)[:, None] * o[i] + np.sin(b)[:, None] * q[i]) for i in range(len(c))])
    g.pt['along'] = np.repeat(t, sides)[:, None]
    return g


def cord_path(ends, sag):
    """Out of one fist, across, into the other; and the two ends that hang below."""
    (a, u), (b, w) = ends; t = np.linspace(0, 1, 40)[:, None]
    A, Z = a + u * .045, b + w * .045
    mid = A * (1 - t) + Z * t + np.array([0, 0, -1.]) * sag * 4 * t * (1 - t)
    return mid


def hands():
    im, parts = cached('hands', hands_model)
    export('hands', parts, [('hands', im), ('screen', im)])


def hands_model():
    p = Person(macro(.5, .45, .5, .45, .5)); r = p.rig; S = 1024
    P = {'hand_' + s: (g.decimate(1500), g) for s in 'lr' for g in [plain_hand(p, s, fine=2)]}
    P['sleeve'] = sleeve(0, 2).decimate(520), sleeve(0, 3)
    P['slab'] = slab(1)[0], slab(3)[0]
    tool = prop('hammer'); P['hammer'] = tool, tool
    sq = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], float)
    P['cord'] = (Geo(np.c_[sq * .02 + 5, np.zeros(4)], [[0, 1, 2, 3]], uv={'tile': sq[None]}),) * 2
    for k, (lo, hi) in P.items():
        n = lo.normals()[lo.f].mean(1); c = lo.v[lo.f].mean(1)
        if 'hand_' in k:
            lo = base_uv(lo, 1.5)
        elif k == 'cord':
            lo = lo.copy(); lo.uv['uv'] = lo.uv['tile'] * .02
        else:
            lo = unwrap(lo, dict(sleeve=c[:, 0] > 0, slab=np.where(n[:, 1] < -.7, 0, np.where(n[:, 1] > .7, 1, 2 + (c[:, 0] > 0))), hammer=lo.mat * 2 + (n[:, 2] > 0))[k])
            lo.uv['uv'] *= dict(sleeve=.8, slab=1.6, hammer=1.1)[k]
        P[k] = lo, hi
    print('hands: %.2f of the sheet used' % pack([lo for lo, _ in P.values()], .003), {k: lo.ntris() for k, (lo, _) in P.items()})
    get = lambda j: {k: q[j] for k, q in P.items()}

    def views(q):
        a = phone_hand(r, q['hand_l'], q['sleeve'], (q['slab'], slab()[1]))
        b = hammer_hand(r, q['hand_r'], q['sleeve'], q['hammer'])
        return a, b
    a, b = views(get(1)); ao = occlusion([*a[:3], *b], .12)
    for k, x in zip(('hand_l', 'sleeve', 'slab', 'hand_r', None, 'hammer'), ao):
        if k:
            P[k][1].pt['ao'] = x[:, None]
    P['cord'][1].pt['ao'] = np.ones((4, 1))
    im = hands_paint(P, S).images()
    q = get(0); a, b = views(q)
    tight = [cord_hands(r, q['hand_l'], q['hand_r'], q['sleeve'], k) for k in (0, 1)]
    for (o, e), sag, rad in zip(tight, (.04, .001), (.0072, .0045)):
        c = coil(cord_path(e, sag), 24, rad); c.uv = {'tile': np.repeat(sq[None], len(c.f), 0)}
        o.append(onto(c, q['cord']))
    plain = lambda g, m=0: Geo(g.v, g.f, {k: x for k, x in g.pt.items() if k == 'm_pull'}, {'uv': g.uv['uv']}, np.full(len(g.f), m))
    for g, h in zip(tight[0][0], tight[1][0]):
        g.pt['m_pull'] = h.v - g.v
    return im, {'hand_phone': join(*[plain(g) for g in a[:3]], plain(a[3], 1)), 'hand_hammer': join(*[plain(g) for g in b]), 'hands_cord': join(*[plain(g) for g in tight[0][0]])}


def hands_paint(P, S):
    out = []
    for k, (lo, hi) in P.items():
        b = bake(lo, hi, S, .008); t, q, ao = Paint(b, S), b['P'], b['ao'][:, 0]
        if 'hand_' in k:
            skin(t, b, *LIVING); flesh(t, b, k[-1])
        elif k == 'sleeve':
            jersey(t, q, np.arctan2(q[:, 1], q[:, 0]), q[:, 2] < .048)
        elif k == 'slab':
            x, z = np.abs(q[:, 0]), q[:, 2]; face = b['N'][:, 1] < -.7
            t.mix('1d1e21', 1, .42); t.mix('4b4c4e', smooth(noise(q, .010, 81), .3, .9) * ~face * .8, .30)
            t.mix('050607', face, .10)
            t.mix('15171a', face * (np.hypot(np.maximum(x - .007, 0), z - .0700) < .0011), .6)
            t.mix('101a24', face * (np.hypot(q[:, 0] - .016, z - .0700) < .0020), .05)
            crack = np.abs(noise(q, .030, 82, 2)); t.mix('6d7275', face * smooth(crack, .02, .0) * smooth(np.hypot(q[:, 0] + .036, z + .073), .03, .005) * .8, .5)
        elif k == 'hammer':
            steel = lo.mat[np.r_[np.arange(len(lo.f)), np.nonzero(lo.f[:, 3] != lo.f[:, 2])[0]]][b['tri']] == STEEL_IS
            t.mix('6a4a2c', 1, .55); t.mix('3f2a18', smooth(noise(q, .010, 83, 3, stretch=(.08, 1, 1)), -.1, .9) * .8); t.mix('2b1d12', smooth(q[:, 0], .0, -.14) * .55, .42)
            t.mix('56585a', steel, .36); t.mix('33251c', steel * smooth(noise(q, .014, 84), .05, .7) * .85, .7); t.mix('8b8d8c', steel * smooth(-q[:, 1], .050, .058) * .7, .25)
            t.h += noise(q, .004, 85, 2) * .0001
        else:
            t.mix('6f6752', 1, .42)
        t.mul(.22 + .78 * ao ** 1.2)
        out.append((b, t))
    return sheet(out, S)


STEEL_IS = 1


def flesh(t, b, s, k=1.):
    """What makes a hand somebody's: red over the joints, nails, a little dirt."""
    m, q = b['mask'], b['P']; j = b['joint'][:, 0]
    t.mix('8f4a3c', j * .55 * k); t.mix('b48f80', smooth(m[:, 3], .3, .7) * .75, .30)
    t.mix('4b3a30', np.exp(-((m[:, 3] - .35) / .14) ** 2) * .55)
    t.h += noise(q, .0045, 86, 2) * .00012


def jersey(t, q, a, cuff, base='2a2c33'):
    """Sweatshirt cloth, once dark, washed often. a: the angle round the limb, for the ribs of the cuff."""
    t.mix(base, 1, .88); t.mix('3a3c43', smooth(noise(q, .07, 87), -.1, .9) * .55); t.mix('15161a', smooth(noise(q, .045, 88), .15, .9) * .6)
    rib = np.cos(a * 46); t.mix('17181c', cuff * smooth(rib, .1, -.8) * .7); t.h += cuff * rib * .0006
    t.h += noise(q, .012, 89, 2) * .0005
    t.mix('4a4a4c', smooth(noise(q, .006, 90, 1), .85, 1.2) * .5)


FIGURES = dict(hands=hands)

if __name__ == '__main__':
    for n in sys.argv[1:] or FIGURES:
        FIGURES[n]()
