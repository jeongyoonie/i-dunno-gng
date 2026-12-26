"""The living, and the neighbours -> assets/char/*.glb. See docs/assets.md, "Characters".

    <blender python> tools/people.py [hands neighbour_a neighbour_b neighbour_c you unit_para unit_pc]      (no names = all)
"""
import sys
from characters import *


# ── Hands, bare: any adult's ─────────────────────────────────────────────────

LIVING = 'a07d69', ('86604f', '935c4c', '8d7360', '76656a', '6b4a3b')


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
    R = hold(r, s, f, n)
    return R, np.array(at) - R @ palm(r, s)[0]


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


def phone_grip(r):
    """How the left hand and the phone meet: the phone's axes and place in view, the hand's (R, t), and a way to name a point on the phone."""
    B = rot(x=-9) @ rot(z=-8) @ rot(y=6); at = np.array([-.170, .262, -.079])
    on = lambda x, y, z: at + B @ [x, -y, z]                       # phone's own: right, towards you, up
    M = place(r, 'l', on(-.006, -.030, -.034), B @ [.36, -.06, .92], B @ [.20, -1, .05])
    return B, at, M, on


def phone_hand(r, g, cloth, box):
    """Left hand. Returns hand, sleeve and phone, in view."""
    B, at, M, on = phone_grip(r)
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


FISTS = {0: ((-.110, .335, -.128), (.16, .97, -.10), (.12, -.20, -.97), (-.30, .02, -.42)), 1: ((-.178, .300, -.012), (.02, .98, .10), (.05, .05, -1.), (-.44, .02, -.40))}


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


def cord_paths(ends, pull):
    """Out of either fist. Slack, the two lie along each other in the middle; pulled, they have crossed at the nape, and each goes round the neck."""
    (a, u), (b, w) = ends; t = np.linspace(0, .62, 40)[:, None]; A, Z = a + u * .045, b + w * .045; out = []
    for P, Q, m in ((A, Z, 1), (Z, A, -1)):
        if pull:
            k = t / .62; far = np.array([m * .047, .335, .030 + m * .006]); p = P * (1 - k) + far * k + [0, 0, -.010] * np.sin(k * np.pi); out.append(np.r_[p, [far + [m * .007, .02, .002], far + [m * .008, .05, .004]]])
        else:
            p = P * (1 - t) + Q * t - np.array([0, 0, .16]) * t * (1 - t); out.append(np.r_[p, p[-1:] * [1, 1, 1] + [m * .001, 0, 0], p[-1:] + [m * .002, 0, 0]])
    return out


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
    for pull, (o, e) in enumerate(tight):
        for path in cord_paths(e, pull):
            c = coil(path, 15, (.0072, .0045)[pull]); c.uv = {'tile': np.repeat(sq[None], len(c.f), 0)}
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
    t.mix('8a4d40', j * .42 * k); t.mix('b48f80', smooth(m[:, 3], .3, .7) * .75, .30)
    t.mix('4b3a30', np.exp(-((m[:, 3] - .35) / .14) ** 2) * .55)
    t.h += noise(q, .0045, 86, 2) * .00012


def jersey(t, q, a, cuff, base='2a2c33'):
    """Sweatshirt cloth, once dark, washed often. a: the angle round the limb, for the ribs of the cuff."""
    t.mix(base, 1, .88); t.mix('3a3c43', smooth(noise(q, .07, 87), -.1, .9) * .55); t.mix('15161a', smooth(noise(q, .045, 88), .15, .9) * .6)
    rib = np.cos(a * 46); t.mix('17181c', cuff * smooth(rib, .1, -.8) * .7); t.h += cuff * rib * .0006
    t.h += noise(q, .012, 89, 2) * .0005
    t.mix('4a4a4c', smooth(noise(q, .006, 90, 1), .85, 1.2) * .5)


# ── Somebody, and what they have on ──────────────────────────────────────────

ARMS = {f'{b}_{s}': r for s, k in (('l', 1), ('r', -1)) for b, r in (('upperarm', rot(y=k * 26)), ('lowerarm', rot(x=8, y=k * 8)), ('thigh', rot(y=k * 3)))}
LIMB = [('upperarm', 'lowerarm', 'hand'), ('thigh', 'calf', 'foot', 'ball')]


def person(*recipe, length={}, girth={}, **kw):
    """Standing, arms at their sides. pt 'limb' = how much of a point is left arm, right arm, left leg, right leg; 'along' = metres down that limb, on the neutral body."""
    p = Person(*recipe, D=ARMS, length=length, girth=girth, **kw)
    w, r, b = p.pt['w'], Rig(base()[0]), base()[0]
    limbs = [[r.i(f'{n}_{s}') for n in names] for names in LIMB for s in 'lr']
    p.pt['limb'] = np.stack([w[:, l].sum(1) for l in limbs], 1)
    along = np.zeros((len(b), 4))
    for k, l in enumerate(limbs):
        path = r.head[l]
        along[:, k] = to_path(b, path)[1] * np.linalg.norm(np.diff(path, axis=0), axis=1).sum()
    p.pt['along'] = along
    return p


def arm_of(g):
    """(how much arm, metres from the shoulder; the elbow is at .23, the wrist at .48)"""
    l = g.pt['limb'][:, :2]; k = l.argmax(1)
    return l.max(1), g.pt['along'][np.arange(len(k)), k]


def wear(p, keep, ease=.012, over=(), fine=1, pin=None, frames=40, grow=.05, **kw):
    """A garment: the body's own pattern where keep(g) > 0, eased out, and hung on what is underneath."""
    t = p.geo('helper-tights').subdivide(fine)
    t.pt['n0'] = t.normals()
    g = biggest(cut(t, keep(t))); b = g.pt['b']
    g.v[:, :2] = g.smooth(.6, 60, smooth(b[:, 1], .0, .03) * smooth(np.abs(b[:, 0]), .080, .045) * smooth(b[:, 2], -.08, -.03) * smooth(b[:, 2], .20, .13))[:, :2]         # cloth goes straight across a seat
    e = ease(g) if callable(ease) else ease
    g.v = g.v + g.pt['n0'] * (e * np.ones(len(g.v)))[:, None]
    if frames:
        body = p.geo('body').decimate(8000)
        g = drape(g, [*(over or [body])], pin=pin(g), frames=frames, grow=grow, **{**dict(mass=.3, stiff=18, bend=1.5, damp=6, gap=.003), **kw})
    return g


def neckline(g, w=.078, front=.53, d=.100):
    """> 0 outside a round neck: half its width, how far down it comes in front."""
    b = g.pt['b']
    return np.maximum((np.hypot(b[:, 0] / w, (b[:, 1] + .02) / d) - 1) * .08, front - b[:, 2])


def charts(g):
    """Front and back of the trunk and of every limb."""
    m = lambda a: a[g.f].mean(1)
    l = m(g.pt['limb']); k = np.where(l.max(1) > .5, 1 + l.argmax(1), 0)
    return k * 2 + (m(g.pt['n0'])[:, 1] > 0)


def sew(g, rim):
    """Closes a hole whose edge is the points of rim: two rows between its left and right corners, each point to the one across."""
    near = {}
    for q in g.f.tolist():
        for a, b in zip(q, q[1:] + q[:1]):
            if a != b:
                near.setdefault(a, set()).add(b); near.setdefault(b, set()).add(a)
    left = set(rim.tolist()); a = c = min(left, key=lambda i: g.v[i, 0]); loop = [a]; left.discard(a)
    while True:                                                    # round the edge
        n = [i for i in near[loop[-1]] if i in left]
        if not n:
            break
        i = min(n, key=lambda i: np.linalg.norm(g.v[i] - g.v[loop[-1]])); loop.append(i); left.discard(i)
    k = int(np.argmax(g.v[loop, 0])); one, two = loop[1:k], loop[k + 1:][::-1]
    to = np.arange(len(g.v))
    if one and two:
        for i in one:
            j = two[np.abs(g.v[two, 0] - g.v[i, 0]).argmin()]; g.v[j] = (g.v[i] + g.v[j]) / 2; to[i] = j
        used = np.array(sorted(set(to[one])))
        for j in two:
            if j not in used:
                to[j] = used[np.abs(g.v[used, 0] - g.v[j, 0]).argmin()]
    g.f = to[g.f]
    return g.keep(np.array([len(set(q)) > 2 for q in g.f.tolist()]))


def fair(g, inside, *names):
    """The surface carries on across `inside` as if nothing had ever been there: least bending. Point data in names goes with it."""
    from scipy.sparse import identity
    from scipy.sparse.linalg import spsolve
    L = (g.graph() - identity(len(g.v))).tocsr(); A = (L.T @ L).tocsr(); i, o = np.nonzero(inside)[0], np.nonzero(~inside)[0]
    M = A[i][:, i].tocsc()
    for x in (g.v, *[g.pt[n] for n in names]):
        x[i] = spsolve(M, -(A[i][:, o] @ x[o])).reshape(len(i), -1)
    return g


def blank(p):
    """The whole skin, with no eyes, nose or mouth in the face: brow to chin, one smooth bulge."""
    g = seal(p.geo('body'))
    g = g.keep(~(g.pt['mask'][:, 5] > .5)[g.f].all(1))
    e = np.nonzero(g.border())[0]; b = g.pt['b'][e]
    g = sew(g, e[(np.abs(b[:, 0]) < .04) & (b[:, 2] > .64) & (b[:, 2] < .70) & (b[:, 1] < -.08)])
    b = g.pt['b'].copy(); d = (np.abs(b[:, 0]) / .054) ** 3 + (np.abs(b[:, 2] - .708) / .062) ** 3 + 9 * (b[:, 1] > -.05)
    g = fair(g, d < 1, 'b')
    from scipy.interpolate import RBFInterpolator                  # the way round is right now; the depth comes from the ring of face that is left
    o = g.v[(d < 1)].mean(0) + [0, .10, 0]; q = g.v - o; r = np.hypot(q[:, 0], q[:, 1]); at = np.c_[np.arctan2(q[:, 0], -q[:, 1]) * .1, q[:, 2]]
    ring = (d >= 1) & (d < 4) & (b[:, 1] < -.06); i = d < 1
    k = RBFInterpolator(at[ring], r[ring], kernel='thin_plate_spline', smoothing=1e-6)(at[i]) / r[i]
    g.v[i, :2] = o[:2] + q[i, :2] * k[:, None]
    g.v = g.smooth(.5, 12, mask=smooth(d, 2.2, .7))
    return g


def scalp(b, brow=.785, nape=.665):
    """0-1, where hair grows. In base coordinates."""
    top = smooth(b[:, 2] - .035 * smooth(-b[:, 1], .0, .13), brow - .025, brow + .015) * smooth(b[:, 1] + .9 * (b[:, 2] - .80), -.125, -.09)
    return np.maximum(top, smooth(b[:, 1], -.015, .02) * smooth(b[:, 2], nape - .01, nape + .03))


def cropped(b, *at):
    """The same painted on the skin, with what grows in front of the ears."""
    o = b['b']; return np.maximum(scalp(o, *at), smooth(o[:, 1], -.088, -.070) * smooth(o[:, 2], .712, .735) * (1 - b['mask'][:, 2]))


def shell(p, grow, thick, dense=1):
    """Hair as one lump that sits on the head: grow(b) 0-1 where, thick(g) metres."""
    g = p.geo('body'); b = g.pt['b']
    g = g.keep((b[:, 2] > .55)[g.f].all(1) & (np.abs(b[:, 0]) < .12)[g.f].all(1)).subdivide(dense)
    k = grow(g.pt['b']) - .10
    g.pt['grow'] = np.clip(k / .9, 0, 1)[:, None]
    g = biggest(cut(g, k - 1.2 * smooth(g.pt['mask'][:, 2], .15, .5)))
    g.v = g.smooth(.6, 6)
    g.v = g.v + g.normals() * (g.pt['grow'][:, 0] ** .5 * thick(g) - .001)[:, None]
    return g


def loosen(g, h, size, seed=0, stretch=None):
    """Folds that no one simulated."""
    g.v = g.v + g.normals() * (h * noise(g.v, size, seed, 2, stretch=stretch))[:, None]
    return g


def tights(p):
    t = p.geo('helper-tights').subdivide(1); t.pt['n0'] = t.normals()
    return t


def gown(p, hem=.27):
    """Dressing gown: everything above the waist from the pattern, a tent below it, and a cord round the middle."""
    t = tights(p); arm, along = arm_of(t); b = t.pt['b']
    trunk = t.v[(arm < .05) & (b[:, 2] > -.35)]; waist = t.v[np.abs(b[:, 2] - .16) < .01][:, 2].mean()
    u = t.keep((b[:, 2] > .05)[t.f].all(1)); a = arm_of(u)[0]
    u.v = u.v + u.pt['n0'] * (.013 + .020 * a)[:, None]
    g = voxel([cap(u), cap(hang(trunk, np.linspace(t.v[b[:, 2] > .50][:, 2].mean() - .03, hem - .1, 40), lambda z: .016 + .05 * np.clip((waist + .05 - z) / .8, 0, 1)))], .0125)
    g.v = g.smooth(.6, 6)
    g.pt = {k: carry(t.v, t.pt[k], g.v) for k in ('b', 'w', 'limb', 'along', 'n0', 'mask')}
    arm, along = arm_of(g); q = g.pt['b']
    s = np.minimum(g.v[:, 2] - hem, np.where(arm > .5, .445 - along, 1))
    v = np.maximum((np.hypot(q[:, 0] / np.interp(q[:, 2], [.41, .53, .60], [.004, .060, .085]), np.minimum(q[:, 1] + .02, 0) / .5) - 1) * .06, np.maximum(.40 - q[:, 2], (q[:, 1] + .015) * 4))
    v = np.minimum(v, neckline(g, .085, .572, .095))
    g = biggest(cut(g, np.minimum(s, v)))
    q = g.pt['b']; body = p.geo('body').decimate(8000)
    pin = (q[:, 2] > .555) & (np.abs(q[:, 0]) < .12) | (np.abs(g.v[:, 2] - waist) < .012) & (arm_of(g)[0] < .3)
    c = g.v[np.abs(g.v[:, 2] - waist) < .03].mean(0)
    g.v[:, :2] -= (g.v[:, :2] - c[:2]) * (.13 * np.exp(-((g.v[:, 2] - waist) / .05) ** 2) * (arm_of(g)[0] < .3))[:, None]
    g = drape(g, [body], pin=pin * 1., frames=46, mass=.45, stiff=25, bend=9, grow=.03, damp=7)
    ridge(g, [(.040, .035, .600), (.080, .0, .575), (.072, -.08, .52), (.045, -.12, .46), (.004, -.13, .38), (.0, -.13, .26)], .018, .010)
    g.pt['belt'] = np.full((len(g.v), 1), waist)
    return g, waist


def belt(g, z, r=.011, tail=(.05, .30)):
    """A cord tied round it at height z, ends hanging."""
    arm = g.pt['limb'][:, :2].max(1); q = g.v[(np.abs(g.v[:, 2] - z) < .02) & (arm < .4)]; c = q.mean(0); a = np.arctan2(q[:, 0] - c[0], c[1] - q[:, 1]); o = np.argsort(a)
    th = np.linspace(-np.pi, np.pi, 28, endpoint=False); d = np.interp(th, a[o], np.hypot(q[:, 0] - c[0], q[:, 1] - c[1])[o], period=2 * np.pi) + r * .7
    ring = np.c_[c[0] + np.sin(th) * d, c[1] - np.cos(th) * d, z + .004 * np.sin(th * 2)]
    out = [pipe(np.r_[ring, ring[:1]], r, 6)]
    f = np.array([c[0] + tail[0], c[1] - np.interp(0, a[o], np.hypot(q[:, 0] - c[0], q[:, 1] - c[1])[o]) - r * 1.6, z])
    for m, l in ((-1, tail[1]), (1, tail[1] * .8)):
        out.append(cap(pipe(np.array([f + [m * .012 + m * .05 * k, .012 * math.sin(k * 3), -l * k ** 1.3] for k in np.linspace(0, 1, 7)]), r * .8, 5)))
    out.append(voxel([cap(pipe(np.array([f - [.02, 0, 0], f + [.02, 0, -.004]]), r * 1.7, 8))], .006))
    return join(*[Geo(x.v, x.f) for x in out])


def pipe(path, r, n=6):
    """A round tube along a path; r may change along it."""
    path = np.asarray(path, float); d = unit(np.gradient(path, axis=0)); r = np.ones(len(path)) * r
    x = np.cross(d, [0, 0, 1.]); x = np.where(np.linalg.norm(x, axis=1, keepdims=True) < .1, np.cross(d, [0, 1., 0]), x); x = unit(x); y = np.cross(d, x); a = 2 * np.pi * np.arange(n) / n
    return tube([path[i] + r[i] * (np.cos(a)[:, None] * x[i] + np.sin(a)[:, None] * y[i]) for i in range(len(path))])


def slipper(p, s, top=.055):
    """Felt, trodden down at the back."""
    f = leg_part(p, s, 'foot', 'ball'); m = f.mean(0); f = f[f[:, 2] < .085]; f = m + (f - m) * [1.16, 1.05, 1.05] + [0, 0, .006]
    toe = f[:, 1].min(); g = voxel([hull(np.r_[f, f * [1, 1, 0]])], .007); g.v = g.smooth(.6, 6); g.v[:, 2] -= g.v[:, 2].min()
    back = g.v[:, 1] - (toe + .135)
    g = cut(g, np.maximum(-back, .026 + .012 * smooth(back, .06, .10) - g.v[:, 2]))
    b = p.geo('body'); g.pt = {'w': carry(b.v, b.pt['w'], g.v)}
    return g


def dress(name, P, S, paint, rig):
    """P {part: (light, heavy, texel density, charts or None = the source mesh's own)}. Lays out, bakes and paints them. -> one Geo, images"""
    for k, (lo, hi, d, chart) in P.items():
        if chart is None:
            lo = base_uv(lo, d(lo) if callable(d) else d)
        else:
            lo = unwrap(lo, chart(lo)); lo.uv['uv'] *= d
        P[k] = lo, hi
    print(name + ': %.2f of the sheet used' % pack([lo for lo, _ in P.values()], .004), {k: lo.ntris() for k, (lo, _) in P.items()}, sum(lo.ntris() for lo, _ in P.values()))
    for (_, hi), a in zip(P.values(), occlusion([hi for _, hi in P.values()])):
        hi.pt['ao'] = a[:, None]
    out = []
    for k, (lo, hi) in P.items():
        b = bake(lo, hi, S); b['mat'] = lo.mat[np.r_[np.arange(len(lo.f)), np.nonzero(lo.f[:, 3] != lo.f[:, 2])[0]]][b['tri']]
        t = Paint(b, S); t.glow = np.zeros((len(b['px']), 3)) if 'phone' in P else None
        paint(k, t, b, b['P'], b.get('b'))
        if k != 'maw':
            t.mul(.20 + .80 * b['ao'][:, 0] ** 1.25)
        out.append((b, t))
    keys = {'w'} | {m for lo, _ in P.values() for m in lo.pt if m.startswith('m_')}; parts = []
    for lo, _ in P.values():
        w = np.c_[lo.pt['w'], np.zeros((len(lo.v), len(rig.names) - lo.pt['w'].shape[1]))]
        parts.append(Geo(lo.v, lo.f, {'w': w, **{m: lo.pt.get(m, np.zeros((len(lo.v), 3))) for m in keys if m != 'w'}}, {'uv': lo.uv['uv']}, lo.mat * 0 + (k == 'tape') if False else lo.mat))
    return join(*parts), sheet(out, S).images()


def ring_uv(g):
    """For cords and other pipes: cut along the inside, ends apart."""
    c = g.v[g.f].mean(1); return (g.normals()[g.f].mean(1)[:, 1] > 0).astype(int)


# ── The neighbours ───────────────────────────────────────────────────────────

SLIT = .674, .038                                                  # where the mouth is not: height and half its width, on the neutral body


def torn(b, below, w=SLIT[1]):
    """How far a point of the face goes when it screams. below: the point is under the slit."""
    x, z = np.abs(b[:, 0]), b[:, 2] - slit(b[:, 0])
    c = np.sqrt(np.clip(1 - (x / w) ** 2, 0, 1)); s = np.where(below, 1, -1)
    k = .5 + .5 * s * (1 - (1 - c) * np.exp(-np.abs(z) / .013))
    jaw = k * smooth(b[:, 2], .545, .640) * smooth(-b[:, 1], .02, .10)
    lip = np.where(below, 0, np.exp(-np.maximum(z, 0) / .016)) * c
    d = jaw[:, None] * [0, .014, -.088] + lip[:, None] * [0, .003, .020]
    d[:, 0] -= b[:, 0] * .16 * np.exp(-(z / .03) ** 2) * smooth(-b[:, 1], .08, .11)
    for e in (1, -1):                                              # and the holes where the eyes would be
        d[:, 1] += .011 * np.exp(-((b[:, 0] - e * .031) / .015) ** 2 - ((b[:, 2] - .737) / .013) ** 2) * (b[:, 1] < -.05)
    return d


def slit(x):
    return SLIT[0] - .0045 * np.cos(x * 60) + .0016 * np.sin(x * 420 + 1) + .0010 * np.sin(x * 900)


def tear(lo):
    """Cuts the mouth into the light mesh, edge on edge so that nothing shows, and hangs a throat behind it. -> skin, throat"""
    lo.pt['lock'] = np.zeros((len(lo.v), 1))
    for x, h in ((.009, .004), (.018, .007), (.027, .010), (.034, .013)):      # points along it, or it opens as a square
        b = lo.pt['b']; lo, _ = split(lo, np.maximum.reduce([np.abs(b[:, 0]) - x, np.abs(b[:, 2] - slit(b[:, 0])) - h, (b[:, 1] + .05) * 4]), .25)
    b = lo.pt['b']; g, s = split(lo, np.maximum(b[:, 2] - slit(b[:, 0]), (b[:, 1] + .05) * 4), .35)
    b = g.pt['b']; on = (np.abs(s) < 1e-9) & (b[:, 1] < -.09) & (np.abs(b[:, 2] - slit(b[:, 0])) < .006); line = np.nonzero(on)[0]; line = line[np.argsort(b[line, 0])]
    inner = line[np.abs(b[line, 0]) < SLIT[1]]
    a, z = [line[line.tolist().index(inner[0]) - 1]], [line[line.tolist().index(inner[-1]) + 1]]
    n = len(g.v); new = np.arange(n); new[inner] = n + np.arange(len(inner)); under = s[g.f].min(1) < -1e-9
    g.v, g.pt = np.r_[g.v, g.v[inner]], {k: np.r_[x, x[inner]] for k, x in g.pt.items()}
    g.f[under] = new[g.f[under]]
    below = np.r_[s < -1e-9, np.ones(len(inner), bool)]
    g.pt['m_scream'] = torn(g.pt['b'], below)
    up, low = np.r_[a, inner, z], np.r_[a, new[inner], z]
    m = len(up); D, V = g.pt['m_scream'], g.v; rows, move, deep = [], [], []
    for j, e in ((up, -1), (low, 1)):                             # the lining: down from one edge, up to the other, joined at the back
        for r, (d, c, t) in enumerate(((.0003, 1, 1), (.010, .97, .96), (.024, .90, .80), (.050, .70, .35))):
            mid = V[j].mean(0); p = V[j].copy(); p[:, 0] = mid[0] + (p[:, 0] - mid[0]) * c; p[:, 1] += d
            q = D[j] * t; q[:, 1] += .35 * d; rows.append(p); move.append(q); deep.append(np.full(m, r / 3.))
    f = lambda i, j: [[i * m + k, i * m + k + 1, j * m + k + 1, j * m + k] for k in range(m - 1)]
    F = sum([f(i, i + 1) for i in (0, 1, 2)] + [f(i + 1, i) for i in (4, 5, 6)] + [f(3, 7)], []); U = [np.array([[k, i], [k + 1, i], [k + 1, i + 1], [k, i + 1]]) * [.006, .009] + [0, .04 * q] for q, i in ((0, 0), (0, 1), (0, 2), (1, 0), (1, 1), (1, 2), (2, 0)) for k in range(m - 1)]
    v, mv, dp = np.concatenate(rows), np.concatenate(move), np.concatenate(deep); rng = np.random.default_rng(4)
    for i in range(7):                                             # skin that will not let go
        j = 1 + int((m - 2.01) * (i + rng.uniform(.1, .9)) / 7); k = int(np.clip(j + rng.integers(-1, 2), 1, m - 2)); o = len(v); T = np.linspace(0, 1, 5)
        p = V[up[j]] + [0, .0012, 0]; q = D[up[j]] * (1 - T[:, None]) + (D[low[k]] + V[low[k]] - V[up[j]]) * T[:, None] + np.c_[0 * T, .010 * np.sin(np.pi * T), 0 * T]; h = .0009 + .0030 * np.abs(2 * T - 1) ** 1.6
        v = np.r_[v, np.repeat(p[None], 10, 0)]; mv = np.r_[mv, np.stack([q - np.c_[h, 0 * h, 0 * h], q + np.c_[h, 0 * h, 0 * h]], 1).reshape(-1, 3)]; dp = np.r_[dp, np.full(10, -1.)]
        F += [[o + 2 * r, o + 2 * r + 1, o + 2 * r + 3, o + 2 * r + 2] for r in range(4)]; U += [np.array([[0, r], [1, r], [1, r + 1], [0, r + 1]]) * [.006, .004] + [.10 + .01 * i, 0] for r in range(4)]
    w = np.repeat(g.pt['w'][up[m // 2]][None], len(v), 0)
    return g, Geo(v, F, {'w': w, 'm_scream': mv, 'deep': dp[:, None], 'b': carry(g.v, g.pt['b'], v)}, {'uv0': np.array(U)})


def skins(p, over, face, tris):
    """What is not covered by the clothes, dense in the face and hands."""
    g = face.keep(~hidden(face, over, .03)).subdivide(1); b = g.pt['b']; x = np.abs(b[:, 0])
    k = np.max([1.5 * np.exp(-((np.abs(b[:, 2] - SLIT[0]) / .012) ** 2 + (x / .045) ** 4)) * (b[:, 1] < -.05), .85 * smooth(-b[:, 1], .02, .09) * smooth(b[:, 2], .60, .65), .75 * (x > .42) * (b[:, 2] < .3), .10 + .25 * (b[:, 2] > .55)], 0)
    return g.decimate(tris, dense=k), g


def thumb(t, q, c, k):
    """The pad of a finger. c: the middle of the face."""
    d = q - c; w = .006 * noise(q, .06, 91, 2); a = np.hypot(d[:, 0] * 1.15 + w, np.where(d[:, 2] > 0, .62, .95) * d[:, 2] + w)
    s = np.sin(2 * np.pi * (a + .0022 * noise(q, .03, 92, 2)) / .0046)
    t.h += .00020 * s * k; t.mix('6d4a40', smooth(-s, .2, 1) * k * .30)


WORN_SKIN = 'a3897b', ('8a6e62', '9a6a5e', '8b8172', '7c7478', '6b5346')
NEIGHBOURS = dict(a=dict(body=(.0, .88, .4, .6, .42), face={'head-fat-incr': .3, 'neck-double-incr': .4}),
                  b=dict(body=(1., .72, .42, 1., .50), face={'head-fat-incr': .8, 'stomach-pregnant-incr': .75, 'measure-waist-circ-incr': .5, 'neck-double-incr': .8, 'neck-scale-horiz-incr': .5}),
                  c=dict(body=(.75, .45, .3, .06, .60), face={'head-fat-decr': .7, 'neck-scale-vert-incr': .5}))
SHUT = {'eye-left-closure': 1, 'eye-right-closure': 1}


def neighbour_model(k):
    p = person(macro(*NEIGHBOURS[k]['body']), NEIGHBOURS[k]['face'], SHUT); r, P = p.rig, {}
    face = blank(p); body = p.geo('body').decimate(8000); at = lambda q, a, b: smooth(q.pt['b'][:, 2], a, b); fit = lambda name, fn: cached(f'neighbour_{k}_{name}', fn)
    legs = lambda **kw: fit('legs', lambda: wear(p, lambda g: np.minimum(.12 - g.pt['b'][:, 2], g.pt['b'][:, 2] + .755), **kw))
    if k == 'a':
        g, z = fit('gown', lambda: gown(p)); P['gown'] = g.decimate(1900), g, .85, charts
        c = belt(g, z); c.pt['w'] = carry(g.v, g.pt['w'], c.v); P['belt'] = c.decimate(420), c, 1., ring_uv
        for s in 'lr':
            c = slipper(p, s); P['slipper_' + s] = c.decimate(130), c, .8, ring_uv
        over, n = [g] + [P['slipper_' + s][1] for s in 'lr'], 2000
        h = shell(p, lambda b: scalp(b, .785, .665), lambda g: .021 + .007 * noise(g.v, .028, 5, 2)); P['hair'] = h.decimate(420), h, 1.1, ring_uv
    elif k == 'b':
        t = legs(ease=lambda g: .008 + .022 * at(g, -.1, -.5), pin=lambda g: (g.pt['b'][:, 2] > .095) * 1., grow=.05)
        v = fit('vest', lambda: wear(p, lambda g: np.minimum.reduce([neckline(g, .088, .45, .115), .132 - np.abs(g.pt['b'][:, 0]) + .6 * np.maximum(.40 - g.pt['b'][:, 2], 0), g.pt['b'][:, 2] + .02]), lambda g: .004 + .014 * at(g, .22, .10), over=[body, t], frames=30, grow=.015, stiff=30, pin=lambda g: (g.pt['b'][:, 2] > .50) * 1.))
        P['legs'], P['top'] = (t.decimate(1250), t, .75, charts), (v.decimate(750), v, .85, charts); over, n = [t, v], 3300
    else:
        t = legs(ease=lambda g: .010 + .024 * at(g, -.05, -.4) * at(g, -.75, -.68), pin=lambda g: ((g.pt['b'][:, 2] > .095) | (g.pt['b'][:, 2] < -.735)) * 1., grow=.05)
        v = fit('tee', lambda: wear(p, lambda g: np.minimum.reduce([neckline(g), np.where(arm_of(g)[0] > .5, .19 - arm_of(g)[1], 1), g.pt['b'][:, 2] - .030]), lambda g: .016 + .018 * at(g, .20, .03) * (arm_of(g)[0] < .3), over=[body, t], grow=.06, pin=lambda g: ((g.pt['b'][:, 2] > .55) & (np.abs(g.pt['b'][:, 0]) < .13)) * 1.))
        P['legs'], P['top'] = (t.decimate(1250), t, .75, charts), (v.decimate(1050), v, .85, charts); over, n = [t, v], 2500
        h = shell(p, lambda b: scalp(b, .78, .655), lambda g: .010 + .010 * noise(g.v, .030, 6, 2)); P['hair'] = h.decimate(420), h, 1.1, ring_uv
    lo, hi = skins(p, join(*[Geo(g.v, g.f) for g in over]), face, n)
    lo, maw = tear(lo)
    b = lo.pt['b'][lo.f].mean(1); P['skin'] = lo, hi, np.select([b[:, 2] > .60, (np.abs(b[:, 0]) > .40) & (b[:, 2] < .3)], [2.2, 1.4], .8), None
    P['maw'] = maw, maw, 1.6, None
    c = hi.v[(np.abs(hi.pt['b'] - [0, -.15, .705]) < [.006, .04, .006]).all(1)].mean(0)

    def paint(part, t, b, q, o):
        if part == 'skin':
            skin(t, b, *WORN_SKIN); x, z = np.abs(o[:, 0]), o[:, 2]
            f = smooth(-o[:, 1], .055, .095) * smooth(z, .635, .665) * smooth(z, .80, .765)
            t.mix('b08a7c', f * .55, .36); thumb(t, q, c, f * (1 - .5 * smooth(x, .04, .06)))
            t.mix('8a5548', np.exp(-((z - slit(o[:, 0])) / .0016) ** 2) * (x < SLIT[1] + .004) * (o[:, 1] < -.09) * .22)      # the least of lines, if you know
            t.mix('9b5a4c', b['mask'][:, 2] * .5); t.mix('b9988b', smooth(b['mask'][:, 3], .3, .7) * .6, .35)
            if k != 'a':
                s = scalp(o, .79 if k == 'b' else .78, .665); t.mix('4a4540' if k == 'b' else '241f1b', s * (.45 * smooth(o[:, 2], .80, .76) if k == 'b' else .8) * smooth(noise(q, .008, 93, 2), -.9, .3), .6)
            t.mix('6b5a4c', smooth(q[:, 2], .05, .0) * .6)
            if k == 'a':                                          # her nightdress, where the gown is open
                e = .525 + .012 * np.cos(x / .13 * 3); n = (z < e) * (x < .15); t.mix('a59c89', n, .9); t.mix('7f7666', n * smooth(noise(q, .03, 110, 2), .0, .8) * .5); t.mix('c0b8a6', n * (z > e - .010) * (np.sin(x * 900) > -.2) * .6); t.h += n * (.0012 + noise(q, .012, 111, 2) * .0006)
        elif part == 'maw':
            d = b['deep'][:, 0]; t.mix('6b2a24', 1, .22); t.mix('2a0c0c', smooth(d, .05, .55)); t.mix('060203', smooth(d, .45, 1.)); t.mix('8f5a4c', d < -.2, .3)
            t.h += noise(q, .006, 94, 2) * .0004
        else:
            NEIGHBOUR_PAINT[k](part, t, b, q, o)
    return *dress('neighbour_' + k, P, 512, paint, r), p


def cloth_grain(t, q, h=.0004, size=.010):
    t.h += noise(q, .030, 95, 3) * h * 2 + noise(q, size, 96, 2) * h


def paint_a(part, t, b, q, o):
    if part == 'gown':
        t.mix('8b7269', 1, .92); t.mix('6f5a55', smooth(noise(q, .12, 97), -.2, .9) * .6); t.mix('9d877b', smooth(noise(q, .05, 98), .1, .9) * .4)
        n = noise(q, .009, 99, 2); t.h += n * .0009; t.mix('5a4744', smooth(-n, .2, .9) * .45)                     # candlewick
        t.mix('463633', smooth(q[:, 2] + .04 * noise(q, .05, 100), .40, .27) * .6)
        x = np.abs(o[:, 0]); edge = np.exp(-((o[:, 0] - .035 - .02 * smooth(o[:, 2], .1, -.4)) / .004) ** 2) * (o[:, 1] < -.03) * (o[:, 2] < .30); t.mix('3c2e2c', edge * .8); t.h -= edge * .003
        p = np.maximum(np.abs(np.abs(o[:, 0]) - .095) - .045, np.abs(o[:, 2] - .035) - .055); t.mix('4a3a37', np.exp(-(p / .003) ** 2) * (o[:, 1] < -.02) * .7)
    elif part == 'belt':
        t.mix('7b6a60', 1, .85); t.mix('54453f', smooth(np.sin(q[:, 2] * 700 + q[:, 0] * 500), 0, 1) * .5)
    elif part == 'hair':
        n = noise(q, .013, 101, 3); t.mix('8f8a82', 1, .60); t.mix('4c4843', smooth(-n, -.1, .7) * .8); t.h += n * .0030
    else:
        t.mix('6a5560', 1, .95); cloth_grain(t, q); t.mix('3a3034', smooth(q[:, 2], .02, .0) * .8)


def paint_b(part, t, b, q, o):
    if part == 'top':
        t.mix('a39d8c', 1, .90); t.mix('86795c', smooth(noise(q, .14, 102), .0, .8) * .55); t.mix('5f5138', smooth(noise(q * [1, 1, .7], .06, 103), .35, .9) * smooth(o[:, 2], .1, .3) * .55)
        rib = np.cos(o[:, 0] * 2 * np.pi / .008); t.h += rib * .0003; t.mix('6f6856', smooth(-rib, .3, 1) * .3); cloth_grain(t, q, .0003)
    else:
        a = np.where(np.abs(b['n0'][:, 0]) > .7, o[:, 1], o[:, 0]); t.mix('4b545e', 1, .92); t.mix('7f8488', smooth(np.abs((a / .022) % 1 - .5), .40, .46) * .75); t.mix('2b3036', smooth(noise(q, .10, 104), .0, .9) * .5)
        t.mix('2a2722', smooth(q[:, 2] + .03 * noise(q, .05, 105), .16, .03) * .7); cloth_grain(t, q)


def paint_c(part, t, b, q, o):
    if part == 'top':
        t.mix('565b5c', 1, .92); t.mix('3f4345', smooth(noise(q, .12, 106), -.1, .9) * .6); cloth_grain(t, q)
        x, z = np.abs(o[:, 0]), np.abs(o[:, 2] - .36); crack = smooth(noise(q, .012, 107, 2), .1, .5); t.mix('8f8b80', (np.maximum(x / .085, z / .040) < 1) * (np.abs(z - .02) > .006) * (o[:, 1] < -.03) * (1 - crack) * .55, .6)
        a, l = b['limb'][:, :2].max(1), b['along'][:, :2].max(1); t.mix('2e3133', (np.exp(-((l - .178) / .0015) ** 2) * (a > .5)) * .8)
    elif part == 'legs':
        t.mix('24272d', 1, .90); t.mix('33363c', smooth(noise(q, .10, 108), .0, .9) * .6); s = np.abs(b['n0'][:, 0]) > .93
        t.mix('77787a', s * smooth(np.abs(np.abs(o[:, 1] + .01) - .010), .0045, .0035) * .7); t.mix('15161a', smooth(o[:, 2], -.725, -.735) * .7); cloth_grain(t, q)
    else:
        n = noise(q, .012, 109, 3, stretch=(1, .5, .5)); t.mix('241d18', 1, .55); t.mix('0f0c0a', smooth(-n, -.1, .6) * .8); t.h += n * .0025


NEIGHBOUR_PAINT = dict(a=paint_a, b=paint_b, c=paint_c)


def spot(p, x, y, z):
    """Where a point of the neutral body has gone."""
    return p.v[:13380][np.linalg.norm(base()[0][:13380] - [x, y, z], axis=1).argmin()]


MIRROR = lambda v, m: tuple(np.array(v, float) * ([m, 1, 1] if len(v) == 3 else [m, 1, 1, m, 1, 1, 1] if len(v) == 7 else [m, 1, 1, 1]))


def neighbour_clips(p, k):
    r = p.rig; both = lambda **q: {f'{n}_{s}': MIRROR(v, m) if n in ('reach', 'palm') else v for n, v in q.items() for s, m in (('l', 1), ('r', -1))}
    ear, eye, mouth = np.array(spot(p, .068, -.01, .715)), np.array(spot(p, .031, -.14, .737)), np.array(spot(p, 0, -.155, .672)); H = r.head[r.i('head')]
    feet = dict(foot_l=(-.02, -.03, 0, 0, 6), foot_r=(.02, .02, 0, 0, -8))
    down = dict(both(arm=(-4, 6, 0), elbow=(14,), hand=(8, 0, 15), fist=(.22,), clav=(0, 0, 0), reach=(.2, -.2, .9, 0), palm=(0, 0, -1, -1, 0, 0, 0)), face=(16, 0, 0, 1), chest=(9, 0, 0), pelvis=(0, 0, 0), hips=(0, 0, -.01), **feet)
    if k == 'a':
        bow = dict(face=(12, 2, 0, 1), chest=(17, 0, 0)); on = lambda e: both(reach=(*(e + [.020, -.012, .040]), 1), palm=(-.10, .22, .95, -1, .05, .05, 1), pole=(.75, -.75, -.35), fist=(.04,), clav=(0, -14, 0))
        at = ear
    elif k == 'b':
        bow = dict(face=(16, 0, 0, 1), chest=(8, 0, 0)); at = eye
        on = lambda e: both(reach=(*(e + [-.004, -.030, .026]), 1), palm=(-.30, .10, .95, -.12, 1, -.05, 1), pole=(.55, -.70, -.6), fist=(.10,), clav=(0, -12, 0))
    else:
        bow = dict(face=(10, -4, 0, 1), chest=(12, 0, 0)); at = mouth
        def on(e):
            return dict(reach_l=(*(e + [.006, -.022, .010]), 1), palm_l=(-.93, .05, .34, .10, 1, 0, 1), pole_l=(.7, -.45, -.7), reach_r=(*(e + [-.010, -.044, .004]), 1), palm_r=(.93, .05, .30, -.10, 1, 0, 1), pole_r=(-.7 * -1, -.45, -.7), fist_l=(.12,), fist_r=(.14,), clav_l=(0, -12, 0), clav_r=(0, 12, 0))
    # the hands follow the head: find where that point of the face is once it has bowed
    c = clip(r, 1 / 30, {0: {**down, **bow}}); R, P = c.G[0, r.i('head')], c.P[0, r.i('head')]
    cover = {**down, **bow, **on(R @ (at - H) + P)}
    out = {}
    out['cover'] = clip(r, 6, {0: cover}, loop=True, chest=wave(6, (.5, 0, 0), 2, .1), hips=wave(6, (.002, 0, 0), 1, .2))
    out['stand'] = clip(r, 6, {0: down}, loop=True, chest=wave(6, (.8, 0, 0), 2, .1), hips=wave(6, (.004, 0, 0), 1, .2), face=wave(6, (1, 0, 0, 0), 2, .2))
    # the hands come off it as if they had been stuck there, the arms go stiff, and all of it leans out at you and opens
    e = cover['reach_l'], cover['reach_r']; wide = lambda v: (v[0] * 3.2 + math.copysign(.10, v[0]), v[1] - .06, v[2] - .05, 1)
    off = {**cover, 'reach_l': wide(e[0]), 'reach_r': wide(e[1]), 'fist_l': (-.25,), 'fist_r': (-.25,), 'face': (bow['face'][0] + 4, 0, 0, 1)}
    stiff = dict(both(arm=(20, 17, 0), elbow=(9,), hand=(-42, 0, 0), fist=(-.28,), reach=(*e[0][:3], 0), palm=(*cover['palm_l'][:6], 0)), clav_l=(0, -15, 0), clav_r=(0, 15, 0), reach_r=(*wide(e[1])[:3], 0), reach_l=(*wide(e[0])[:3], 0), palm_l=(*cover['palm_l'][:6], 0), palm_r=(*cover['palm_r'][:6], 0))
    out_ = {**stiff, 'face': (-11, 2, 0, 1), 'chest': (17, 0, 0), 'hips': (0, -.03, -.02), 'pelvis': (5, 0, 0)}
    shake = lambda n, a: lambda t: np.array(a) * math.sin(t * n) * smooth(t, .66, .80) * smooth(t, 4.3, 3.4)
    out['reveal'] = clip(r, 4.9, {0: cover, .13: cover, .27: off, .50: {**stiff, 'face': (bow['face'][0] + 8, 0, 0, 1), 'chest': (6, 0, 0)}, .64: {**stiff, 'face': (bow['face'][0] + 8, 0, 0, 1), 'chest': (5, 0, 0)}, .80: out_, 3.7: {**out_, 'face': (-15, 17, 5, 1), 'chest': (21, 0, 0)}, 4.9: {**down, 'face': (18, 0, 0, 1)}},
                         face=lambda t: shake(83, (1.3, 0, 0, 0))(t) + shake(61, (0, 1.7, 1.0, 0))(t), chest=shake(71, (.7, .5, 0)))
    return out


def neighbour(k):
    g, im, p = cached('neighbour_' + k, lambda: neighbour_model(k))
    export('neighbour_' + k, {'neighbour_' + k: g}, [('neighbour_' + k, im)], p.rig, neighbour_clips(p, k))


# ── The living ───────────────────────────────────────────────────────────────

def shirt(p, long=.450, hem=-.004, ease=.013, over=None, pin=lambda g: ((g.pt['b'][:, 2] > .55) & (np.abs(g.pt['b'][:, 0]) < .13)) * 1., neck=(.074, .555, .092), **kw):
    """Any top with sleeves."""
    keep = lambda g: np.minimum.reduce([neckline(g, *neck), np.where(arm_of(g)[0] > .5, long - arm_of(g)[1], 1), g.pt['b'][:, 2] - hem])
    return wear(p, keep, ease, over=over or [p.geo('body').decimate(8000)], pin=pin, **{**dict(grow=.05), **kw})


def trousers(p, ease=(.009, .024), hem=-.755, waist=.12, cuff=0., **kw):
    low = lambda g: smooth(g.pt['b'][:, 2], -.06, -.45)
    return wear(p, lambda g: np.minimum(waist - g.pt['b'][:, 2], g.pt['b'][:, 2] - hem), lambda g: ease[0] + (ease[1] - ease[0]) * low(g) * (1 - cuff * smooth(g.pt['b'][:, 2], -.68, -.75)),
                pin=lambda g: ((g.pt['b'][:, 2] > waist - .025) | (cuff > 0) & (g.pt['b'][:, 2] < hem + .02)) * 1., **{**dict(grow=.05), **kw})


def shoe(p, s, tall=.10, wide=1.12):
    """Trainers, or a work boot under a trouser leg. pt 'up' = height above the floor."""
    f, c = leg_part(p, s, 'foot', 'ball'), leg_part(p, s, 'calf'); m = f.mean(0)
    f = m + (f - m) * [wide, 1.05, 1.06]; f = np.r_[f[f[:, 2] < .10], f[f[:, 2] < .04] * [1, 1, 0]]
    c = c[(c[:, 2] > .06) & (c[:, 2] < .22)]; o = c.mean(0)
    z = np.linspace(tall + .02, .04, 6); th = np.linspace(0, 2 * np.pi, 18, endpoint=False)
    g = voxel([hull(f), cap(tube([np.c_[o[0] + np.cos(th) * .047, o[1] + .002 + np.sin(th) * .057, np.full(18, q)] for q in z]))], .0075)
    g.v = g.smooth(.6, 5); g.v[:, 2] -= g.v[:, 2].min(); b = p.geo('body')
    g.pt = {'w': carry(b.v, b.pt['w'], g.v), 'b': carry(b.v, b.pt['b'], g.v)}
    return g


def on_bone(g, r, *bone):
    """Things that do not bend."""
    g.pt = {**g.pt, 'w': np.repeat(np.eye(len(r.names))[[r.i(b) for b in bone]].mean(0)[None], len(g.v), 0)}
    return g


def lathe(prof, n=14, axis=(0, 0, 1), at=(0, 0, 0)):
    """(radius, height) turned about an axis."""
    a = np.linspace(0, 2 * np.pi, n, endpoint=False); g = tube([np.c_[r * np.cos(a), r * np.sin(a), np.full(n, h)] for r, h in prof[::-1]])
    z = unit(np.array(axis, float)); x = unit(np.cross(z, [0, 1, 0] if abs(z[1]) < .9 else [1, 0, 0]))
    return Geo(g.v @ np.stack([x, np.cross(z, x), z]) + at, g.f)


def crate(size, at, R=np.eye(3), r=.004):
    """A box with its edges off."""
    h = np.array(size) / 2; c = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float)
    return Geo(*(lambda g: (g.v @ np.asarray(R).T + at, g.f))(hull(np.concatenate([c * (h - r * (1 - np.eye(3)[k])) for k in range(3)]))))


def eyes(p):
    g = join(*[p.geo(f'helper-{s}-eye') for s in 'lr']); g.pt['w'] = np.repeat(np.eye(len(p.rig.names))[p.rig.i('head')][None], len(g.v), 0)
    return g


def face_paint(t, b, q, o, lips='8a5a50', brow='3a2c22', beard=0., tired=.6):
    """An ordinary face, up since yesterday."""
    x, z = np.abs(o[:, 0]), o[:, 2]; m = b['mask']; front = smooth(-o[:, 1], .07, .10)
    t.mix('9a5f50', (np.exp(-((x - .040) / .018) ** 2 - ((z - .700) / .018) ** 2) + .8 * np.exp(-(x / .014) ** 2 - ((z - .700) / .016) ** 2)) * front * .35)
    t.mix('5e4444', np.exp(-((x - .031) / .017) ** 2 - ((z - .722) / .0075) ** 2) * front * tired)                                                            # bags
    t.mix('5a4038', np.exp(-((x - .031) / .020) ** 2 - ((z - .738) / .011) ** 2) * front * .45)
    t.mix(lips, m[:, 0] * .8, .38); t.mix('150d0a', m[:, 5] * .9, .3)
    lash = np.exp(-(((x - .0315) / .0165) ** 2 + ((z - .7385) / .0068) ** 2 - 1) ** 2 / .10) * front; t.mix('241a16', lash * .75)
    arch = .7585 + .0035 * np.cos((x - .030) / .018 * 1.4); hairs = noise(o * [2.2, 1, 1], .0045, 111, 2)
    t.mix(brow, smooth(np.abs(z - arch), .0048, .0022) * smooth(x, .010, .016) * smooth(x, .054, .044) * front * (.72 + .28 * hairs), .6)
    if beard:
        t.mix('463c36', smooth(z, .700, .690) * smooth(z, .585, .625) * smooth(-o[:, 1], .03, .07) * (1 - .8 * m[:, 0]) * smooth(np.hypot(x / .03, (z - .70) / .02), .6, 1.) * (.55 + .45 * noise(o, .004, 112, 2)) * beard, .6)


def eye_paint(t, o, iris='4a3a28'):
    d = np.hypot(np.abs(o[:, 0]) - .0315, o[:, 2] - .7385) + 9 * (o[:, 1] > -.115)
    t.mix('b9afa4', 1, .08); t.mix('8a5a50', smooth(np.abs(np.abs(o[:, 0]) - .0315), .007, .013) * .6)
    t.mix('1c1612', smooth(d, .0070, .0060), .05); t.mix(iris, smooth(d, .0060, .0050), .05); t.mix('050505', smooth(d, .0028, .0022), .04)


def living_skins(p, over, n):
    g = p.geo('body'); g = g.keep(~hidden(g, over, .03)).subdivide(1); b = g.pt['b']; x = np.abs(b[:, 0])
    k = np.max([smooth(-b[:, 1], .04, .10) * smooth(b[:, 2], .62, .66) * smooth(b[:, 2], .80, .77), .75 * (x > .42) * (b[:, 2] < .3), .10 + .2 * (b[:, 2] > .55)], 0)
    return g.decimate(n, dense=k), g


def dens(lo):
    b = lo.pt['b'][lo.f].mean(1); return np.select([b[:, 2] > .60, (np.abs(b[:, 0]) > .40) & (b[:, 2] < .3)], [2.4, 1.4], .8)


def words(o, text, x, z, w, h, back=1):
    """0-1: text on the back (or -1, the chest), centred on x, z, h tall, in base coordinates."""
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.load_default(120); l, u, r, d = f.getbbox(text); im = Image.new('L', (r - l + 8, d - u + 8)); ImageDraw.Draw(im).text((4 - l, 4 - u), text, 255, f)
    a = np.asarray(im) / 255.; i = ((.5 - (o[:, 2] - z) / h) * a.shape[0]).astype(int); j = ((.5 - back * (o[:, 0] - x) / w) * a.shape[1]).astype(int)
    ok = (i >= 0) & (i < a.shape[0]) & (j >= 0) & (j < a.shape[1]) & (o[:, 1] * back > .02)
    return np.where(ok, a[np.clip(i, 0, a.shape[0] - 1), np.clip(j, 0, a.shape[1] - 1)], 0)


# ── You ──────────────────────────────────────────────────────────────────────

def hood(p, g):
    """Down, lying on the back."""
    n = p.rig.head[p.rig.i('neck_01')]; f = np.radians(np.linspace(-150, 150, 21)); k = smooth(np.abs(f), 2.3, .6)
    ring = np.c_[np.sin(f) * (.072 + .016 * k), n[1] + np.cos(f) * (.074 + .012 * k) + .004, n[2] + .004 + .032 * k - .045 * (1 - k)]
    a, b = np.meshgrid(np.linspace(0, np.pi, 14), np.linspace(0, 2 * np.pi, 20, endpoint=False), indexing='ij')
    q = np.stack([.108 * np.sin(a) * np.cos(b), .034 * np.sin(a) * np.sin(b), -.085 * np.cos(a)], -1).reshape(-1, 3) @ rot(x=-16).T + [0, n[1] + .108, n[2] - .040]
    h = voxel([cap(pipe(ring, .013 + .016 * k, 10)), hull(q)], .008); h.v = h.smooth(.6, 5); loosen(h, .006, .05, 7)
    h.pt = {'w': carry(g.v, g.pt['w'], h.v), 'b': carry(g.v, g.pt['b'], h.v)}
    return h


def you_model():
    p = person(macro(.5, .46, .5, .42, .56)); r, P = p.rig, {}
    t = cached('you_legs', lambda: trousers(p, (.006, .018), grow=.035, stiff=30, bend=6)); u = [p.geo('body').decimate(8000), t]
    v = cached('you_top', lambda: shirt(p, .455, .030, lambda g: .017 + .012 * smooth(g.pt['b'][:, 2], .2, .04), over=u, grow=.055, bend=4))
    P['legs'], P['top'] = (t.decimate(1100), t, .7, charts), (v.decimate(1500), v, .8, charts)
    h = hood(p, v); P['hood'] = h.decimate(420), h, .8, ring_uv
    c = shell(p, lambda b: scalp(b, .765, .650), lambda g: .015 + .010 * noise(g.v, .035, 8, 2)); P['hair'] = c.decimate(480), c, 1.1, ring_uv
    for s in 'lr':
        q = shoe(p, s, .07); P['shoe_' + s] = q.decimate(170), q, .9, ring_uv
    B, at, (R, o), _ = phone_grip(r); a, b = slab(1); back = lambda g: Geo((g.v @ B.T + at - o) @ R, g.f)
    q = join(on_bone(back(a), r, 'hand_l'), on_bone(back(b), r, 'hand_l')); q.mat = np.r_[np.zeros(len(a.f)), np.ones(len(b.f))].astype(int); P['phone'] = q, q, 1.2, lambda g: g.mat * 3 + ring_uv(g)
    lo, hi = living_skins(p, join(*[Geo(g.v, g.f) for g in (t, v, h, P['shoe_l'][1], P['shoe_r'][1])]), 1900); P['skin'] = lo, hi, dens, None; P['eyes'] = (eyes(p),) * 2 + (1., None)

    def paint(part, t, b, q, o):
        if part == 'skin':
            skin(t, b, *LIVING); face_paint(t, b, q, o); t.mix('b48f80', smooth(b['mask'][:, 3], .3, .7) * .6, .35)
            t.mix('241d18', cropped(b, .765, .650) * .9, .8)
        elif part == 'eyes':
            eye_paint(t, o)
        elif part in ('top', 'hood'):
            l = b['along'][:, :2].max(1) * (b['limb'][:, :2].max(1) > .5) if part == 'top' else 0 * q[:, 0]
            jersey(t, q, np.arctan2(q[:, 1], q[:, 0]) * 4, (l > .415) | (part == 'top') & (o[:, 2] < .066) & (l < .1))
            if part == 'top':
                x = np.abs(o[:, 0]); k = np.maximum(x - .115 + .35 * np.maximum(o[:, 2] - .10, 0), np.maximum(.072 - o[:, 2], o[:, 2] - .19)); e = np.exp(-(k / .0028) ** 2) * (o[:, 1] < -.04); t.mix('121317', e * .8); t.h -= e * .002
        elif part == 'legs':
            t.mix('32425a', 1, .85); t.mix('6b7a8c', np.exp(-((np.abs(o[:, 0]) - .125) / .035) ** 2) * (o[:, 1] < -.02) * smooth(o[:, 2], -.62, -.2) * .55); t.mix('212b3a', smooth(noise(q, .06, 113), .0, .9) * .5)
            e = np.exp(-(b['n0'][:, 1] / .09) ** 2); t.mix('171b22', e * .5); cloth_grain(t, q); t.mix('23211f', smooth(q[:, 2] + .03 * noise(q, .05, 114), .14, .04) * .7)
        elif part == 'hair':
            n = noise(q, .010, 115, 3, stretch=(1, .5, .5)); t.mix('2c231c', 1, .85); t.mix('120e0b', smooth(-n, -.1, .6) * .8, .8); t.h += n * .002
        elif part == 'phone':
            m = b['mat'] > 0; t.mix('0c0d0f', 1, .3); t.glow = np.where(m[:, None], hexa('8fb0c4') * (.55 + .45 * (np.abs(noise(q, .02, 116, 1)) > .15))[:, None], 0.)
        else:
            t.mix('3a3a3c', 1, .7); t.mix('8a8780', smooth(q[:, 2], .030, .024) * .8, .6); t.mix('1c1b1a', smooth(noise(q, .03, 117), .1, .8) * .5)
    return *dress('you', P, 512, paint, r), p


def you_clips(p):
    r = p.rig; H = r.head[r.i('pelvis')][2]; to = np.array([.055, -.33, 1.325])
    B, at, (R, o), _ = phone_grip(r); K = palm(r, 'l'); tilt = rot(x=38) @ B.T                     # the phone leans back until it looks him in the eye
    f, n = tilt @ R @ K[1][:, 1], tilt @ R @ K[1][:, 2]; hand = lambda at_: at_ + tilt @ (R @ K[0] + o - at)
    base = dict(face=(33, 3, 4, 1), chest=(8, 0, 4), pelvis=(-2, 0, 0), hips=(.014, 0, -.008), clav_l=(0, -5, 0), reach_l=(*hand(to), 1), palm_l=(*f, *n, 1), pole_l=(.45, .35, -.8), fist_l=(.36,),
                arm_r=(-2, 7, 0), elbow_r=(16,), hand_r=(8, 0, 25), fist_r=(.35,), foot_l=(-.01, -.05, 0, 0, 7), foot_r=(.015, .03, 0, 0, -11))
    out = {'stand': clip(r, 6, {0: base, 2.6: dict(face=(33, 3, 4, 1)), 3.1: dict(face=(29, 1, -3, 1)), 4.4: dict(face=(29, 1, -3, 1)), 5: dict(face=(34, 4, 5, 1))}, loop=True, chest=wave(6, (.9, 0, 0), 2, .1), hips=wave(6, (.006, 0, 0), 1, .2))}
    T = 22 / 30; both = lambda *f: lambda t: sum(g(t) for g in f)                                   # one step for every .74 m, as the player does
    out['walk'] = clip(r, T, {0: {**base, 'face': (13, 2, 0, 1), 'chest': (6, 0, 0), 'pelvis': (2, 0, 0), 'hips': (0, 0, -.022), 'reach_l': (*hand(to + [0, -.01, .015]), 1)}}, loop=True, speed=1.48 / T, hips=both(wave(T, (.018, 0, 0), 1, .31), wave(T, (0, 0, .020), 2, .34)), pelvis=both(wave(T, (0, 0, -7), 1, 0), wave(T, (0, -3, 0), 1, .3)),
                       chest=both(wave(T, (0, 0, 6), 1, .03), wave(T, (1.2, 0, 0), 2, .1)), arm_r=wave(T, (-24, 0, 0), 1, .02), elbow_r=wave(T, (9,), 1, .06), reach_l=wave(T, (.006, 0, .010, 0), 2, .30), **gait(T, 1.48 / T, duty=.58, lift=.07, strike=17, off=42, wide=-.03, out=6))
    lap = np.array([.09, -.30, .66])
    s = {**base, 'face': (38, 4, 6, 1), 'chest': (20, 0, 3), 'pelvis': (-6, 0, 0), 'hips': (0, 0, .555 - H), 'reach_l': (*hand(lap), 1), 'pole_l': (.6, .4, -.5), 'arm_r': (-28, 6, 0), 'elbow_r': (62,), 'reach_r': (-.10, -.34, .62, 1), 'pole_r': (.6, .4, -.5), 'palm_r': (.35, -.8, -.45, .1, .1, -1, 1), 'fist_r': (.25,),
         'foot_l': (.01, -.44, 0, 0, 6), 'foot_r': (-.02, -.40, 0, 0, -9)}
    out['sit'] = clip(r, 6, {0: s}, loop=True, chest=wave(6, (1.0, 0, 0), 2, .1), face=wave(6, (1.2, 0, 1.5, 0), 1, .3))
    return out


def you():
    g, im, p = cached('you', you_model)
    export('you', {'you': g}, [('you', im)] * 2, p.rig, you_clips(p))


# ── The units ────────────────────────────────────────────────────────────────

UNITS = dict(
    para=dict(body=(1., .72, .5, .64, .50), face={'head-fat-incr': .35, 'browInnerUp': .55, 'mouth-angles-up': .25, '*-eye-bag-incr': .9, 'eye-left-closure': .18, 'eye-right-closure': .18, 'mouth-laugh-lines-in': .5, 'nose-scale-horiz-incr': .3, 'neck-double-incr': .3}),
    pc=dict(body=(.48, .60, .48, .5, .54), face={'head-fat-incr': .15, 'browInnerUp': .45, 'mouth-angles-up': .15, '*-eye-bag-incr': .7, 'eye-left-closure': .12, 'eye-right-closure': .12, 'mouth-laugh-lines-in': .35, 'nose-hump-incr': .2}))
BANDS = (.300, .345), (.120, .165), (.076, .114)                   # tape on the vest: two hoops and a pair of braces, on the neutral body


def waistcoat(p, over, ease, hem, neck, **kw):
    """Anything without sleeves that goes on top."""
    def keep(g):
        b = g.pt['b']; x = np.abs(b[:, 0])
        return np.minimum.reduce([neck(g), .150 - x + .55 * np.maximum(.40 - b[:, 2], 0), b[:, 2] - hem, .3 - arm_of(g)[0]])
    return wear(p, keep, ease, over=over, pin=lambda g: (g.pt['b'][:, 2] > .535) * 1., **{**dict(frames=30, grow=.02, stiff=40, bend=12), **kw})


def vee(g):
    """> 0 outside a neck that is open to the breastbone in front."""
    b = g.pt['b']; return np.where(b[:, 1] < -.02, np.abs(b[:, 0]) - .47 * (b[:, 2] - .415), neckline(g, .068, .56, .072))


def taped(lo):
    """Cuts the tape into the light vest. Material 1."""
    lo.pt['lock'] = lo.border()[:, None] * 1.; (a0, a1), (b0, b1), (c0, c1) = BANDS
    for f in [lambda b, v=v: b[:, 2] - v for v in (a0, a1, b0, b1)] + [lambda b, v=v: np.minimum(np.abs(b[:, 0]) - v, (b[:, 2] - a1 + .0001) * 9) for v in (c0, c1)]:
        lo, _ = split(lo, f(lo.pt['b']))
    c = lo.pt['b'][lo.f].mean(1); x, z = np.abs(c[:, 0]), c[:, 2]
    lo.mat = ((z > a0) & (z < a1) | (z > b0) & (z < b1) | (x > c0) & (x < c1) & (z > a1)).astype(int)
    return lo


def torch(p):
    """In the right fist, light out past the thumb. It hangs on a bone of its own at the lens, so that it can be taken away; the next one says where it points."""
    r = p.rig; m, u = handle(r, 'r', curl(r, 'r', (.8,) * 4, .5), (np.eye(3), 0))
    g = lathe([(.0125, -.075), (.0145, -.072), (.0145, .055), (.0155, .060), (.0205, .078), (.0215, .098), (.0195, .099)], 12, u, m)
    c = lathe([(.0001, .0955), (.0193, .0956)], 12, u, m); e = cap(Geo(g.v, g.f)); n = len(e.f)
    q = join(e, Geo(c.v, c.f)); q.mat = np.r_[np.zeros(n), np.ones(len(c.f))].astype(int)
    r.add('torch', 'hand_r', m + u * .10, m + u * 1.1); r.add('beam', 'torch', m + u * 1.1, m + u * 1.2)
    return on_bone(q, r, 'torch')


def cap_hat(p):
    """Flat, peaked, a chequered band."""
    H = p.rig.head[p.rig.i('head')]; b = p.geo('body'); q = b.v[(b.pt['b'][:, 2] > .782) & (b.pt['b'][:, 2] < .80)]; c = q.mean(0); a = np.linspace(0, 2 * np.pi, 28, endpoint=False)
    d = np.stack([np.sin(a), -np.cos(a)], 1); R = ((q[:, :2] - c[:2]) @ d.T).max(0) + .004
    ring = lambda k, z, tip=0: np.c_[c[:2] + d * (R + k)[:, None], c[2] + z + tip * -d[:, 1] * -1 * .0 + .012 * d[:, 1] * tip]
    band = tube([ring(.004, .040), ring(.003, -.004)]); top = tube([ring(-.050, .066, 1), ring(.000, .068, 1), ring(.028, .058, 1), ring(.030, .052, 1), ring(.006, .040)])
    o = top.v[:28].mean(0); top = Geo(np.r_[top.v, [o]], np.r_[top.f, [[28 * 5, i, (i + 1) % 28, (i + 1) % 28] for i in range(28)]])
    f = np.linspace(-1.05, 1.05, 11); e = np.stack([np.sin(f), -np.cos(f)], 1); r0 = np.interp(f % (2 * np.pi), a, R, period=2 * np.pi)
    row = lambda k, z: np.c_[c[:2] + e * (r0 + k * np.cos(f / 1.05 * 1.45) ** .6)[:, None], c[2] + z - .30 * k * np.cos(f / 1.05 * 1.45) ** .6]
    rows = np.concatenate([row(.002, .004), row(.028, .001), row(.052, -.004), row(.050, -.008), row(.002, -.002)]); n = len(f)
    peak = Geo(rows, [[i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j] for i in range(4) for j in range(n - 1)])
    g = join(band, top, peak); g.mat = np.r_[np.zeros(len(band.f)), np.ones(len(top.f)), np.full(len(peak.f), 2)].astype(int); g.pt['round'] = np.arctan2(g.v[:, 0] - c[0], c[1] - g.v[:, 1])[:, None]; g.pt['h'] = (g.v[:, 2] - c[2])[:, None]
    return on_bone(g, p.rig, 'head')


def unit_model(k):
    p = person(macro(*UNITS[k]['body']), UNITS[k]['face'], morphs=dict(gasp={'jawOpen': .34, 'eyeWideLeft': .9, 'eyeWideRight': .9, 'browInnerUp': .5, 'mouthLowerDownLeft': .3, 'mouthLowerDownRight': .3})); r, P = p.rig, {}; body = p.geo('body').decimate(8000); fit = lambda n, fn: cached(f'unit_{k}_{n}', fn)
    t = fit('legs', lambda: trousers(p, (.008, .022), hem=-.775)); v = fit('top', lambda: shirt(p, .455, .02, .013, over=[body], neck=(.070, .560, .088)))
    vest = fit('vest', lambda: waistcoat(p, [body, t, v], *((lambda g: .024 + .012 * smooth(g.pt['b'][:, 2], .3, .1), .012, vee) if k == 'para' else (.032, .100, lambda g: np.where(g.pt['b'][:, 1] < -.02, neckline(g, .092, .47, .105), neckline(g, .092, .47, .080)))), **(dict() if k == 'para' else dict(grow=.0, stiff=80, bend=90))))
    P['legs'], P['top'] = (t.decimate(900), t, .7, charts), (v.decimate(950), v, .75, charts)
    P['vest'] = (taped(vest.decimate(620)) if k == 'para' else vest.decimate(520)), vest, 1., charts
    for s in 'lr':
        q = shoe(p, s, .12, 1.15); P['shoe_' + s] = q.decimate(130), q, .8, ring_uv
    q = torch(p); P['torch'] = q, q, 1., lambda g: g.mat * 3 + ring_uv(g)
    front = lambda x, z: (lambda w: w[np.argmin(np.hypot(w[:, 0] - x, w[:, 2] - z) + 9 * (w[:, 1] > c0))])(vest.v)      # a point on the chest
    c0 = vest.v[:, 1].mean(); S = p.rig.head[r.i('clavicle_l')]; a = front(.105, S[2] - .115)
    radio = join(crate((.052, .030, .092), a + [0, -.018, -.02]), cap(pipe([a + [.016, -.018, .02], a + [.018, -.016, .085]], .0045, 6)))
    P['radio'] = on_bone(radio, r, 'spine_03'), radio, 1., ring_uv; p.radio = a + [0, -.018, -.02]
    if k == 'pc':
        q = cap_hat(p); P['cap'] = q, q, 1.2, lambda g: g.mat * 3 + (g.mat == 0) * ring_uv(g)
        b = [crate(z, front(x, h) + [0, -.012, 0], r=.006) for x, h, z in ((-.10, S[2] - .245, (.075, .034, .085)), (.095, S[2] - .250, (.085, .032, .075)), (-.095, S[2] - .115, (.06, .02, .05)))]; b = join(*b)
        P['pouches'] = on_bone(b, r, 'spine_02', 'spine_03'), b, .9, ring_uv
    else:
        n = r.head[r.i('neck_01')]; f = front(-.075, S[2] - .19); g = front(.050, S[2] - .21)
        st = join(pipe([g + [0, -.008, 0], front(.070, S[2] - .08) + [0, -.010, 0], [.080, n[1] - .01, n[2] + .012], [.045, n[1] + .070, n[2] + .038], [-.045, n[1] + .070, n[2] + .038], [-.080, n[1] - .01, n[2] + .012], front(-.085, S[2] - .08) + [0, -.010, 0], f + [0, -.008, 0]], .0052, 5), lathe([(.0001, .010), (.019, .009), (.021, .0), (.0001, -.001)], 10, (0, -1, 0), f + [0, -.006, -.01]))
        P['steth'] = on_bone(st, r, 'spine_03'), st, 1., ring_uv
    c = shell(p, lambda b: scalp(b, .79 if k == 'para' else .80, .655), lambda g: (.009 if k == 'para' else .006) + .004 * noise(g.v, .03, 9, 2)); P['hair'] = c.decimate(300), c, 1.1, ring_uv
    collar = pipe_collar(p, v); P['collar'] = collar.decimate(90), collar, 1., ring_uv
    lo, hi = living_skins(p, join(*[Geo(g.v, g.f) for g in (t, v, P['shoe_l'][1], P['shoe_r'][1])]), 1900); P['skin'] = lo, hi, dens, None; P['eyes'] = (eyes(p),) * 2 + (1., None)
    return *dress('unit_' + k, P, 512, lambda part, t, b, q, o: unit_paint(k, part, t, b, q, o), r), p


def pipe_collar(p, v):
    """A shirt collar, open at the front."""
    n = p.rig.head[p.rig.i('neck_01')]; f = np.radians(np.linspace(-152, 152, 19)); k = smooth(np.abs(f), 2.65, .9); rows = []
    for d, z in ((.074, -.014), (.057, .034), (.063, .038), (.083, .002)):
        rows.append(np.c_[np.sin(f) * (d + .004), n[1] + np.cos(f) * (d + .010) - .004, n[2] + .006 + z + .026 * k - .030 * (1 - k)])
    m = len(f); g = Geo(np.concatenate(rows), [[i * m + j, i * m + j + 1, (i + 1) * m + j + 1, (i + 1) * m + j] for i in range(3) for j in range(m - 1)]).subdivide(1)
    g.pt = {'w': carry(v.v, v.pt['w'], g.v)}
    return g


def unit_paint(k, part, t, b, q, o):
    para = k == 'para'; cloth = '2c4437' if para else '1d2334'; dark = '1c2d25' if para else '10131d'; front = o[:, 1] < -.03 if o is not None else None
    if part == 'skin':
        skin(t, b, *LIVING); face_paint(t, b, q, o, beard=.8 if para else 0., brow='51463c' if para else '33261d', tired=.75)
        hair = scalp(o, .79, .655) if para else cropped(b, .80, .655); t.mix('6b655d' if para else '2b211b', hair * .9 * smooth(noise(q, .008, 118, 2), -1., .2), .6)
        if para:                                                   # blue is help
            t.mix('2a5a9c', smooth(np.abs(o[:, 0]), .418, .424) * (o[:, 2] < .32), .38)
        else:
            t.mix('b48f80', smooth(b['mask'][:, 3], .3, .7) * .6, .35)
    elif part == 'eyes':
        eye_paint(t, o, '4b5a5e' if para else '4a3524')
    elif part in ('top', 'legs', 'collar'):
        t.mix(cloth, 1, .85); t.mix(dark, smooth(noise(q, .08, 119), -.1, .9) * .6); cloth_grain(t, q, .0003)
        if part == 'legs':
            e = np.exp(-(b['n0'][:, 1] / .07) ** 2); t.mix(dark, e * .7); p = np.maximum(np.abs(np.abs(o[:, 1] + .01) - 0) - .045, np.abs(o[:, 2] + .24) - .055); s = np.exp(-(p / .003) ** 2) * (np.abs(b['n0'][:, 0]) > .6); t.mix(dark, s); t.h -= s * .0015
            t.mix('2a2620', smooth(q[:, 2] + .04 * noise(q, .06, 120), .16, .04) * .7)
    elif part == 'vest':
        x, z = np.abs(o[:, 0]), o[:, 2]; m = b['mat'].astype(float)
        if para:
            t.mix('a3a51c', 1, .72); t.mix('7f8216', smooth(noise(q, .10, 121), -.1, .9) * .6); t.mix('3f3f1e', smooth(noise(q, .05, 122), .35, 1.) * .5); cloth_grain(t, q, .0004, .02)
            t.mix('8b8d8a', m, .40); t.h += m * .0008; t.mix('33351a', np.exp(-(o[:, 0] / .0035) ** 2) * front * .9)
            w = words(o, 'AMBULANCE', 0, .235, .230, .052); t.mix('1f3a2c', (np.abs(z - .235) < .040) * (x < .128) * (o[:, 1] > .02), .6); t.mix('c9cbc4', w, .5)
        else:
            t.mix('25282d', 1, .80); t.mix('33373d', smooth(noise(q, .07, 123), .0, .9) * .6); cloth_grain(t, q, .0005, .02); e = np.exp(-((z - .30) / .003) ** 2) + np.exp(-((z - .205) / .003) ** 2) + np.exp(-(o[:, 0] / .003) ** 2) * front; t.mix('050608', np.clip(e, 0, 1) * .9); t.h -= np.clip(e, 0, 1) * .0015
            w = np.maximum(words(o, 'POLICE', 0, .375, .200, .058), words(o, 'POLICE', -.066, .432, .076, .021, -1)); t.mix('c3c8cb', w, .5)
    elif part == 'cap':
        m = np.round(b['mat']); a = b['round'][:, 0] * .10; h = b['h'][:, 0]; t.mix('0f1217', 1, .85); cloth_grain(t, q, .0003); t.mix('07080a', m == 2, .18)
        c = (np.floor(a / .011) + np.floor((h + .001) / .0125)) % 2; t.mix(np.where(c[:, None] > 0, hexa('b9bfc4'), hexa('23427c')), (m == 0) * (h > .0) * (h < .0375), .6)
        t.mix('8d9092', (m == 1) * (np.hypot(a, h - .049) < .0115), .25)
    elif part == 'torch':
        m = b['mat'] > 0; t.mix('17181a', 1, .38); t.mix('4a4c4f', smooth(noise(q, .012, 124), .3, .9) * .5); t.mix('efe9d8', m, .1)
    elif part == 'hair':
        n = noise(q, .0035, 125, 2, stretch=(1, 1, .4)); m = noise(q, .05, 128, 2); t.mix('6c6861' if para else '2a201a', 1, .8); t.mix('97938b' if para else '3a2e25', smooth(n, .0, .8) * .55, .8); t.mix('2b2724' if para else '110d0b', smooth(-n, .1, .8) * .6 + smooth(m, .2, .9) * .25, .8); t.h += n * .0009
    else:
        t.mix('111214', 1, .5); t.mix('2b2c2f', smooth(noise(q, .03, 126), .1, .9) * .5)
        if part == 'steth':
            t.mix('8b8d90', q[:, 2] < q[:, 2].min() + .035, .25)
        if 'shoe' in part:
            t.mix('2f2820', smooth(noise(q, .05, 127) - 4 * (q[:, 2] - .04), -.1, .8) * .6, .8)


def _pull(r, secs, keys, at):
    """The hips of somebody held by the neck: what keeps it where the cord is, a hand's breadth behind where it was."""
    c = clip(r, secs, keys); y = c.P[:, r.i('neck_01'), 1] - at[1]
    return lambda t: np.array([0, .045 * smooth(t, .05, .2) * (1 - .6 * smooth(t, 5, 8)) - y[min(round(t * FPS), len(y) - 1)] * smooth(t, .0, .2), 0])


def unit_clips(p):
    r = p.rig; H = r.head[r.i('pelvis')][2]; sh = r.head[r.i('upperarm_l')]; nk = r.head[r.i('neck_01')]; B = palm(r, 'r')[1]
    u0 = unit(r.head[r.i('beam')] - r.head[r.i('torch')]); both = lambda *f: lambda t: sum(g(t) for g in f)

    def aim(d, m=(1, 0, 0), k=1):
        """The right hand with the torch pointing along d and the palm looking along m."""
        R = axes(d, m) @ axes(u0, B[:, 2]).T; return (*(R @ B[:, 1]), *(R @ B[:, 2]), k)
    side = (-sh[0] - .035, sh[1] - .23, H + .05); feet = dict(foot_l=(-.02, -.04, 0, 0, 6), foot_r=(.02, .05, 0, 0, -10))
    U = dict(face=(5, 0, 0, 1), chest=(5, 0, 0), pelvis=(0, 0, 0), hips=(.010, 0, -.012), clav_l=(0, 0, 0), clav_r=(0, 0, 0), arm_l=(-2, 8, 0), elbow_l=(16,), hand_l=(8, 0, 20), fist_l=(.28,), reach_r=(*side, 1), palm_r=aim((0, -1, -.16)), pole_r=(.35, .7, -.5), fist_r=(.8,))
    out = {}; T = 41 / 30
    out['walk'] = clip(r, T, {0: U}, loop=True, speed=1.05, hips=both(wave(T, (.022, 0, 0), 1, .31), wave(T, (0, 0, .014), 2, .33)), pelvis=both(wave(T, (0, 0, -5), 1, 0), wave(T, (0, -3, 0), 1, .3)), chest=both(wave(T, (0, 0, 5), 1, .03), wave(T, (1, 0, 0), 2, .1)),
                       arm_l=wave(T, (17, 0, 0), 1, .02), elbow_l=wave(T, (-7,), 1, .06), reach_r=wave(T, (0, -.030, .008, 0), 1, .04), face=wave(T, (.8, 0, 0, 0), 2, .2), **gait(T, 1.05, duty=.63, lift=.05, strike=15, off=36, wide=-.03, out=6))
    T = 22 / 30
    out['run'] = clip(r, T, {0: {**U, 'chest': (13, 0, 0), 'pelvis': (6, 0, 0), 'hips': (0, -.01, -.045), 'elbow_l': (84,), 'fist_l': (.5,), 'reach_r': (side[0], side[1] - .06, side[2] + .14, 1), 'palm_r': aim((0, -1, -.10))}}, loop=True, speed=3.1,
                      hips=both(wave(T, (.012, 0, 0), 1, .2), wave(T, (0, 0, .030), 2, .42)), pelvis=wave(T, (0, 0, -8), 1, 0), chest=both(wave(T, (0, 0, 9), 1, .03), wave(T, (2, 0, 0), 2, .1)), arm_l=wave(T, (34, 0, 0), 1, .02), reach_r=wave(T, (.02, -.07, .03, 0), 1, .04), palm_r=wave(T, (0, .10, 0, 0, 0, 0, 0), 1, .1),
                      **gait(T, 3.1, duty=.42, lift=.13, strike=14, off=54, wide=-.04, out=4))
    low = aim((-.10, -.62, -.78)); W = {**U, **feet}
    k = dict(reach_l=(*(p.radio + [.004, -.040, -.004]), 1), palm_l=(-.62, .12, .77, -.05, 1, -.1, 1), pole_l=(.75, -.05, -.7), clav_l=(0, -7, 0), fist_l=(.20,), face=(15, 11, 26, 1), chest=(6, 1, 5), reach_r=(side[0], side[1] + .08, side[2] - .06, 1), palm_r=low, hips=(-.016, 0, -.014), pelvis=(0, 2, 0))
    out['radio'] = clip(r, 5, {0: {**W, **k}, 1.3: dict(face=(18, 12, 28, 1)), 2.1: dict(face=(12, 9, 20, 1)), 3.6: dict(face=(19, 13, 27, 1))}, loop=True, chest=wave(5, (.8, 0, 0), 2, .1), hips=wave(5, (.006, 0, 0), 1, .2))
    L = dict(face=(3, 0, 44, 1), chest=(5, 0, 21), pelvis=(0, 0, 7), reach_r=(side[0] + .12, side[1] - .06, side[2] + .06, 1), palm_r=aim((.64, -.76, -.10)), hips=(.020, 0, -.012))
    R = dict(face=(6, 0, -46, 1), chest=(7, 0, -22), pelvis=(0, 0, -8), reach_r=(side[0] - .10, side[1] + .02, side[2] + .05, 1), palm_r=aim((-.66, -.75, -.16)), hips=(-.014, 0, -.012))
    out['look'] = clip(r, 6, {0: {**W, 'reach_r': (*side, 1)}, 1.1: L, 2.3: {**L, 'face': (8, 0, 38, 1)}, 3.6: R, 4.9: {**R, 'face': (0, 0, -38, 1)}}, loop=True, chest=wave(6, (.8, 0, 0), 2, .1))
    up = dict(reach_r=(side[0] + .03, side[1] - .14, side[2] + .22, 1), palm_r=aim((.04, -1, .0)))
    out['startle'] = clip(r, 1.2, {0: W, .07: dict(face=(-2, 0, 0, 1)), .17: dict(**up, face=(-9, -5, 0, 1), chest=(-7, 0, 5), hips=(0, .05, -.055), clav_l=(0, -15, 0), clav_r=(0, 15, 0), arm_l=(-42, 14, 0), elbow_l=(78,), hand_l=(-30, 0, 0), fist_l=(-.15,), foot_l=(-.02, -.04, 0, 0, 6), foot_r=(.03, .11, .03, 10, -12)),
                                   .26: dict(foot_r=(.03, .17, 0, 0, -14)), .45: dict(face=(-7, -5, 0, 1), chest=(-6, 0, 5), arm_l=(-42, 14, 0), elbow_l=(78,)), 1.2: dict(**up, face=(3, -8, 0, 1), chest=(6, 0, 3), hips=(0, .03, -.03), clav_l=(0, -4, 0), clav_r=(0, 4, 0), arm_l=(-16, 11, 0), elbow_l=(40,), hand_l=(0, 0, 10), fist_l=(.1,), foot_r=(.03, .17, 0, 0, -14))})
    # from behind. It takes ten seconds. The torch is the first thing he drops
    q = H / .95; kn = .455 * q - H; F0, F1 = feet['foot_l'], feet['foot_r']; low = dict(knee_l=(10,), knee_r=(10,)); S = 10
    c = {0: W, .14: dict(face=(-27, 4, 4, 1), chest=(-13, 0, 4), pelvis=(-5, 0, 0), hips=(0, 0, -.03), clav_l=(0, -13, 0), clav_r=(0, 13, 0)), .5: dict(face=(-20, -9, -8, 1), foot_l=F0), .8: dict(foot_l=(-.02, -.17, .09, -8, 10)), 1.05: dict(chest=(-20, -4, -6), foot_l=(-.03, -.33, 0, -18, 12), hips=(.015, 0, -.05)),
         1.1: dict(face=(-28, 11, 9, 1)), 1.6: dict(foot_l=(-.03, -.14, 0, 0, 10), foot_r=F1), 1.7: dict(chest=(-17, 6, 7), hips=(-.02, 0, -.05)), 1.9: dict(face=(-20, -12, -10, 1)), 2.0: dict(foot_r=(.03, -.06, .08, -4, -12)), 2.3: dict(foot_r=(.04, -.27, 0, -15, -14)), 2.7: dict(face=(-23, 10, -20, 1), chest=(-20, -6, -15), pelvis=(-6, -2, -7), hips=(.02, 0, -.07)),
         2.9: dict(foot_r=(.04, -.10, 0, 0, -12)), 3.15: dict(foot_l=(-.03, -.14, 0, 0, 10)), 3.4: dict(foot_l=(-.02, -.22, .06, -6, 12), face=(-17, 13, -14, 1)), 3.7: dict(foot_l=(-.04, -.32, 0, -17, 14)), 3.9: dict(chest=(-19, 4, 5), hips=(-.015, 0, -.08)), 4.2: dict(face=(-27, -7, 8, 1)), 4.4: dict(foot_l=(-.03, -.11, 0, 0, 10), foot_r=(.04, -.10, 0, 0, -12)),
         4.8: dict(foot_r=(.03, -.18, 0, -7, -12), pelvis=(-6, 0, 0), hips=(.01, 0, -.10)), 5.1: dict(face=(-21, 9, -5, 1), chest=(-18, -3, 0)), 5.4: dict(foot_r=(.03, -.10, 0, 6, -12)), 5.7: dict(foot_l=(-.02, -.04, 0, 10, 8), foot_r=(.03, .06, .04, 42, -12), hips=(.0, 0, -.19), knee_l=(2,), knee_r=(2,), clav_l=(0, -11, 0), clav_r=(0, 11, 0)), 6.2: dict(face=(-26, -5, 4, 1)),
         6.4: dict(chest=(-20, 2, 0), hips=(-.02, 0, -.37), foot_r=(.02, .30, 0, 86, -8)), 6.8: dict(foot_l=(-.02, -.02, 0, 24, 8), hips=(-.01, 0, -.40)), 7.15: dict(foot_l=(-.02, .16, .05, 64, 6)), 7.5: dict(face=(-18, 8, 6, 1), foot_l=(-.02, .32, 0, 90, 6), hips=(0, 0, kn), pelvis=(-13, 0, 0), chest=(-22, 0, 0), **low),
         8.4: dict(face=(-22, 12, 8, 1), hips=(0, 0, kn - .01), clav_l=(0, -4, 0), clav_r=(0, 6, 0)), 9.3: dict(face=(16, 14, 8, 1), chest=(-18, 3, 0), clav_l=(0, 4, 0), clav_r=(0, -2, 0)),
         S: dict(face=(27, 17, 10, 1), chest=(-13, 5, 2), pelvis=(-15, 0, 0), hips=(0, 0, kn - .03), foot_l=(-.02, .33, 0, 91, 6), foot_r=(.02, .32, 0, 88, -8), clav_r=(0, -4, 0), **low)}
    fit = _pull(r, S, c, nk); on = lambda t: smooth(t, .10, .30); fight = lambda t: smooth(t, .15, .5) * smooth(t, 7.6, 4.8); jerk = lambda t, n, a: np.array([math.sin(t * n), math.sin(t * n * 1.31 + 1), math.sin(t * n * .83 + 2)]) * a * fight(t)
    ride = lambda at: rides(r, S, c, at, 'neck_01', 'spine_03', hips=fit); tl, tr, back = ride(nk + [.040, -.115, .030]), ride(nk + [-.050, -.120, .015]), ride(nk + [-.125, .165, .300])
    claw = lambda t: smooth(t, 2.25, 2.65) * smooth(t, 3.95, 3.45)                                # one hand lets go of the cord and looks for your face
    grip = dict(fist_l=(.42,), fist_r=(.42,), palm_l=(-.55, .25, .80, -.25, .95, .1, 1), palm_r=(.45, .25, .80, .25, .95, .1, 1), pole_l=(.8, -.35, -.5), pole_r=(.8, -.35, -.5))
    limp = dict(arm_l=(-4, 9, 0), arm_r=(-4, 8, 0), elbow_l=(14,), elbow_r=(12,)); over = dict(fist_r=(-.10,), palm_r=(.25, .62, .74, .1, .75, -.62, 1), pole_r=(.75, -.45, .5)); hang = lambda s: {'reach_' + s: (0, 0, 0, 0), 'palm_' + s: (*grip['palm_' + s][:6], 0), 'fist_' + s: (.22,)}
    keys = {t: dict(v) for t, v in c.items()}
    for t, v in ((0, {**limp, 'reach_l': (0, 0, 0, 0), 'reach_r': (*side, 1), 'palm_l': (*grip['palm_l'][:6], 0), 'palm_r': aim((0, -1, -.16)), 'fist_r': (.8,)}), (.30, dict(reach_l=(0, 0, 0, 1), reach_r=(0, 0, 0, 1), **grip)), (2.2, grip), (2.7, over), (3.4, over), (4.0, grip), (7.9, dict(reach_l=(0, 0, 0, 1), **grip)), (8.7, hang('l')), (8.8, dict(reach_r=(0, 0, 0, 1), palm_r=grip['palm_r'], fist_r=(.42,))), (9.7, hang('r')), (S, limp)):
        keys.setdefault(t, {}).update(v)
    out['choke'] = clip(r, S, keys, reach_l=lambda t: np.r_[(tl(t)[:3] + jerk(t, 31, .010)) * on(t) * smooth(t, 8.7, 7.9), 0], reach_r=lambda t: np.r_[(tr(t)[:3] * (1 - claw(t)) + back(t)[:3] * claw(t) + jerk(t, 27, .012 + .02 * claw(t))) * on(t) * smooth(t, 9.7, 8.8) - np.array(side) * 0, 0],
                        hips=fit, face=lambda t: np.r_[jerk(t, 43, 1.4)[:2], 0, 0], chest=lambda t: np.r_[jerk(t, 23, .9)[:2], 0], morphs=dict(gasp={0: 0, .2: 1, 8: .9, 9.4: .55, S: .5}))
    # let go of, he folds up over his knees and tips on to his side, as if he were asleep
    e = {n: v for t in sorted(keys) for n, v in keys[t].items()}; y0 = fit(S)[1]; e['hips'] = (0, y0, kn - .03); fl = .150 - H; at = lambda x, y, z=.035: (x * q, y0 - .32 + y * q, z)
    out['dead'] = clip(r, 2.4, {0: {**e, 'limp': (1,)}, .28: dict(face=(64, 12, 6, 1), chest=(32, 5, 0), pelvis=(10, 2, 0), hips=(0, y0 - .06, kn + .01), limp=(1,), reach_l=(*at(-.10, -.50, .30), 0), reach_r=(*at(-.30, -.30, .30), 0), foot_l=e['foot_l'], foot_r=e['foot_r']),
                                .46: dict(face=(108, 16, 4, 1), chest=(90, 9, 0), pelvis=(46, 4, 0), hips=(.01, y0 - .15, kn + .04), limp=(0,), reach_l=(*at(-.10, -.55, .20), .6), reach_r=(*at(-.32, -.32, .20), .6)),
                                .62: dict(face=(122, 28, 0, 1), chest=(121, 18, -2), pelvis=(78, 10, 0), hips=(.02, y0 - .19, kn + .02), foot_l=(-.02, .36, 0, 96, 6), knee_l=(6,), knee_r=(12,)), .80: dict(chest=(110, 32, -5), pelvis=(84, 26, 0), hips=(.03, y0 - .26, kn - .13), foot_l=(-.02, .56, 0, 114, 6), foot_r=(-.02, .34, 0, 92, -20), knee_l=(14,), knee_r=(30,)),
                                1.0: dict(face=(94, 56, 0, 1), chest=(95, 43, -7), pelvis=(86, 36, 0), hips=(.03, y0 - .31, fl + .02), reach_l=(*at(-.36, -.72), 1), reach_r=(*at(-.36, -.42), 1)),
                                1.2: dict(chest=(92, 50, -8), pelvis=(87, 42, 0), hips=(.03, y0 - .32, fl)), 1.3: dict(face=(88, 64, 0, 1), foot_l=(-.02, .70, .0, 134, 8), foot_r=(-.10, .34, 0, 98, -34), knee_l=(0,), knee_r=(40,)),
                                2.4: dict(face=(88, 66, 0, 1), palm_l=(-.75, -.65, .05, .05, .05, 1, 1), palm_r=(-.6, -.8, 0, .1, 0, -1, 1), fist_l=(.36,), fist_r=(.26,))}, morphs=dict(gasp={0: .5, .6: .35, 2.4: .35}))
    out['choke'].size = out['dead'].size = dict(torch=.001)
    return out


def unit_(k):
    g, im, p = cached('unit_' + k, lambda: unit_model(k))
    export('unit_' + k, {'unit_' + k: g}, [('unit_' + k, im), ('reflective', im)] if k == 'para' else [('unit_' + k, im)] * 3, p.rig, unit_clips(p))


FIGURES = dict(hands=hands, **{'neighbour_' + k: (lambda k=k: neighbour(k)) for k in 'abc'}, you=you, unit_para=lambda: unit_('para'), unit_pc=lambda: unit_('pc'))

if __name__ == '__main__':
    for n in sys.argv[1:] or FIGURES:
        FIGURES[n]()
