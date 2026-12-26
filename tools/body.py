"""Anatomy, cloth, baking, rigging and export shared by tools/characters.py.

Everything is numpy until the last moment. Blender's axes: Z up, the figure faces -Y, its left hand is +X.
The glTF exporter turns that into Y up, facing +Z.
Source: MakeHuman hm08 base mesh, targets, rig and weights (CC0), read from $MPFB_DATA, never copied here.
"""
import functools, glob, gzip, json, math, os
import bpy, bmesh
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MPFB = os.environ.get('MPFB_DATA', '/tmp/claude-0/s/414395545544/scratchpad/tc/anny_x/anny/data/mpfb2')


# ── Source data ──────────────────────────────────────────────────────────────

def _zup(a):
    """Decimetres, Y up, facing +Z -> metres, Z up, facing -Y."""
    return np.stack([a[:, 0], -a[:, 2], a[:, 1]], 1) * .1


@functools.cache
def base():
    """(verts, uvs, faces[n,4], face_uvs[n,4], face_group[n], group_names)"""
    v, vt, f, ft, fg, names = [], [], [], [], [], []
    for line in open(f'{MPFB}/3dobjs/base.obj'):
        p = line.split()
        if not p:
            continue
        if p[0] == 'v':
            v.append([float(x) for x in p[1:4]])
        elif p[0] == 'vt':
            vt.append([float(x) for x in p[1:3]])
        elif p[0] == 'g':
            if p[1] not in names:
                names.append(p[1])
            g = names.index(p[1])
        elif p[0] == 'f':
            c = [q.split('/') for q in p[1:]]
            c += c[-1:] * (4 - len(c))
            f.append([int(q[0]) - 1 for q in c])
            ft.append([int(q[1]) - 1 for q in c])
            fg.append(g)
    return _zup(np.array(v)), np.array(vt), np.array(f), np.array(ft), np.array(fg), names


@functools.cache
def _target_paths():
    out = {}
    for p in glob.glob(f'{MPFB}/targets/**/*.target*', recursive=True) + glob.glob(f'{MPFB}/../faceunits01/**/*.target*', recursive=True):
        out[os.path.basename(p).split('.target')[0]] = p
    return out


@functools.cache
def target(name):
    p = _target_paths()[name]
    d = np.zeros((len(base()[0]), 3))
    with (gzip.open(p, 'rt') if p.endswith('.gz') else open(p)) as f:
        for line in f:
            q = line.split()
            if len(q) == 4 and q[0] != '#':
                d[int(q[0])] = [float(x) for x in q[1:]]
    return _zup(d)


def macro(gender=1., age=.5, muscle=.5, weight=.5, height=.5, ideal=.5, race='caucasian'):
    """MakeHuman's macro sliders, 0-1 -> {target: weight}. age .5 = 25 years, 1 = 90."""
    def split(x, lo, mid, hi):
        return {lo: 1 - 2 * x, mid: 2 * x} if x < .5 else {mid: 2 - 2 * x, hi: 2 * x - 1}
    g = {'male': gender, 'female': 1 - gender}
    a = split(age, 'child', 'young', 'old')
    m = split(muscle, 'minmuscle', 'averagemuscle', 'maxmuscle')
    w = split(weight, 'minweight', 'averageweight', 'maxweight')
    h = split(height, 'minheight', '', 'maxheight')
    p = split(ideal, 'uncommonproportions', '', 'idealproportions')
    out = {}
    for gk, gv in g.items():
        for ak, av in a.items():
            if gv * av > 0:
                out[f'{race}-{gk}-{ak}'] = gv * av
            for mk, mv in m.items():
                for wk, wv in w.items():
                    k = gv * av * mv * wv
                    if k <= 0:
                        continue
                    out[f'universal-{gk}-{ak}-{mk}-{wk}'] = k
                    for d in (h, p):
                        for dk, dv in d.items():
                            if dk and dv > 0:
                                out[f'{gk}-{ak}-{mk}-{wk}-{dk}'] = k * dv
    return out


def shape(*recipes):
    """Sum of {target: weight} dicts on the base mesh. 'x-|name' style sides: a '*' key applies to l- and r-."""
    v = base()[0].copy()
    for r in recipes:
        for k, w in r.items():
            for n in ([k.replace('*', s) for s in 'lr'] if '*' in k else [k]):
                v += w * target(n)
    return v


def group(*names):
    """Face mask of base mesh groups."""
    _, _, _, _, fg, gn = base()
    return np.isin(fg, [gn.index(n) for n in names])


def group_points(*names):
    """The same as a 0/1 value per point."""
    v, _, f, _, _, _ = base()
    out = np.zeros(len(v))
    out[np.unique(f[group(*names)])] = 1
    return out


# ── Geo: polygons with per-point data that survives every operation ──────────

class Geo:
    """v (n,3) · f (m,4), a triangle repeats its last index · pt {name: (n,k)} · uv {name: (m,4,2)} · mat (m,)"""

    def __init__(s, v, f, pt=None, uv=None, mat=None):
        s.v, s.f = np.asarray(v, float), np.asarray(f, int)
        s.pt, s.uv = dict(pt or {}), dict(uv or {})
        s.mat = np.zeros(len(s.f), int) if mat is None else np.asarray(mat, int)

    def copy(s):
        return Geo(s.v.copy(), s.f.copy(), {k: a.copy() for k, a in s.pt.items()}, {k: a.copy() for k, a in s.uv.items()}, s.mat.copy())

    def keep(s, faces):
        """Only these faces (mask), dropping loose points."""
        f = s.f[faces]
        used, inv = np.unique(f, return_inverse=True)
        return Geo(s.v[used], inv.reshape(f.shape), {k: a[used] for k, a in s.pt.items()}, {k: a[faces] for k, a in s.uv.items()}, s.mat[faces])

    def tris(s):
        t = np.concatenate([s.f[:, [0, 1, 2]], s.f[s.f[:, 3] != s.f[:, 2]][:, [0, 2, 3]]])
        return t

    def ntris(s):
        return len(s.f) + int((s.f[:, 3] != s.f[:, 2]).sum())

    def normals(s, v=None):
        v = s.v if v is None else v
        t = s.tris()
        n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
        out = np.zeros_like(v)
        for k in range(3):
            np.add.at(out, t[:, k], n)
        return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)

    def graph(s):
        """Row-normalised adjacency: graph @ x = mean of the neighbours."""
        from scipy.sparse import coo_matrix, diags
        a = s.f[:, [0, 1, 2, 3]].ravel(); b = s.f[:, [1, 2, 3, 0]].ravel()
        ok = a != b
        a, b = np.r_[a[ok], b[ok]], np.r_[b[ok], a[ok]]
        g = coo_matrix((np.ones(len(a)), (a, b)), (len(s.v),) * 2).tocsr()
        g.data[:] = 1
        return diags(1 / np.maximum(np.asarray(g.sum(1)).ravel(), 1)) @ g

    def border(s):
        """Mask of points on an open edge."""
        e = {}
        for q in s.f.tolist():
            for a, b in zip(q, q[1:] + q[:1]):
                if a != b:
                    k = (a, b) if a < b else (b, a)
                    e[k] = e.get(k, 0) + 1
        m = np.zeros(len(s.v), bool)
        m[[i for k, c in e.items() if c == 1 for i in k]] = True
        return m

    def smooth(s, amount=1., n=1, mask=None, v=None, taubin=False):
        """Laplacian smoothing of the points, weighted by mask."""
        v = s.v.copy() if v is None else v.copy()
        g, w = s.graph(), 1. if mask is None else np.asarray(mask, float)[:, None]
        for _ in range(n):
            v += w * amount * (g @ v - v)
            if taubin:
                v -= w * amount * 1.04 * (g @ v - v)
        return v

    # Blender round trip
    def mesh(s, name='geo'):
        me = bpy.data.meshes.new(name)
        tri = s.f[:, 3] == s.f[:, 2]
        n = np.where(tri, 3, 4)
        flat = s.f.ravel()[~np.stack([np.zeros_like(tri)] * 3 + [tri], 1).ravel()]
        me.vertices.add(len(s.v)); me.vertices.foreach_set('co', s.v.astype('f').ravel())
        me.loops.add(len(flat)); me.loops.foreach_set('vertex_index', flat.astype('i'))
        me.polygons.add(len(s.f)); me.polygons.foreach_set('loop_start', np.r_[0, np.cumsum(n)[:-1]].astype('i'))
        me.polygons.foreach_set('material_index', s.mat.astype('i'))
        me.update(calc_edges=True)
        cm = ~np.stack([np.zeros_like(tri)] * 3 + [tri], 1).ravel()
        for k, a in s.uv.items():
            me.uv_layers.new(name=k).data.foreach_set('uv', a.reshape(-1, 2)[cm].astype('f').ravel())
        for k, a in s.pt.items():
            a = a.reshape(len(s.v), -1)
            a = np.concatenate([a, np.zeros((len(a), -a.shape[1] % 3))], 1)
            for i in range(a.shape[1] // 3):
                me.attributes.new(f'{k}#{i}', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', a[:, i * 3:i * 3 + 3].astype('f').ravel())
        me.shade_smooth()
        return me

    @staticmethod
    def read(me, like=None):
        """like: the Geo this mesh came from, for the widths of its attributes."""
        n, m, L = len(me.vertices), len(me.polygons), len(me.loops)
        v = np.empty(n * 3, 'f'); me.vertices.foreach_get('co', v)
        lv = np.empty(L, 'i'); me.loops.foreach_get('vertex_index', lv)
        st = np.empty(m, 'i'); me.polygons.foreach_get('loop_start', st)
        tot = np.empty(m, 'i'); me.polygons.foreach_get('loop_total', tot)
        mat = np.empty(m, 'i'); me.polygons.foreach_get('material_index', mat)
        assert tot.max() <= 4, 'ngons'
        c = st[:, None] + np.minimum(np.arange(4), tot[:, None] - 1)
        uv = {}
        for l in me.uv_layers:
            a = np.empty(L * 2, 'f'); l.data.foreach_get('uv', a); uv[l.name] = a.reshape(-1, 2)[c].astype(float)
        pt = {}
        for a in me.attributes:
            if '#' in a.name:
                k, i = a.name.split('#')
                x = np.empty(n * 3, 'f'); a.data.foreach_get('vector', x); pt.setdefault(k, {})[int(i)] = x.reshape(-1, 3)
        pt = {k: np.concatenate([d[i] for i in sorted(d)], 1).astype(float) for k, d in pt.items()}
        if like:
            pt = {k: a[:, :like.pt[k].reshape(len(like.v), -1).shape[1]].reshape((n,) + like.pt[k].shape[1:]) for k, a in pt.items()}
        return Geo(v.reshape(-1, 3), lv[c], pt, uv, mat)

    def object(s, name='geo'):
        o = bpy.data.objects.new(name, s.mesh(name))
        bpy.context.scene.collection.objects.link(o)
        return o

    def modify(s, *mods, groups=None):
        """Apply Blender modifiers: ('SUBSURF', dict(levels=2)), ... groups: {vertex group: (n,) weights}."""
        o = s.object('tmp')
        for g, w in (groups or {}).items():
            vg = o.vertex_groups.new(name=g)
            q = np.round(np.clip(w, 0, 1), 3)
            for x in np.unique(q):
                vg.add(np.nonzero(q == x)[0].tolist(), float(x), 'REPLACE')
        for t, kw in mods:
            m = o.modifiers.new(t, t)
            for k, x in kw.items():
                setattr(m, k, x)
        me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        out = Geo.read(me, s)
        old = o.data
        bpy.data.objects.remove(o); bpy.data.meshes.remove(old); bpy.data.meshes.remove(me)
        return out

    def subdivide(s, n=1):
        return s.modify(('SUBSURF', dict(levels=n, render_levels=n, boundary_smooth='PRESERVE_CORNERS')))

    def decimate(s, tris, dense=None, factor=.004):
        """Collapse to about this many triangles. dense: (n,) 0-1, higher = finer there. Attributes come along."""
        kw = dict(ratio=min(1., tris / s.ntris()), use_collapse_triangulate=True)
        if dense is not None:                                     # a weight of 0 would mean "never collapse"
            kw.update(vertex_group='w', vertex_group_factor=factor)
        return s.modify(('DECIMATE', kw), groups=None if dense is None else {'w': np.clip(1 - dense, .02, 1)})


def join(*geos):
    keys = set.intersection(*[set(g.pt) for g in geos]); uvs = set.intersection(*[set(g.uv) for g in geos])
    off = np.cumsum([0] + [len(g.v) for g in geos])
    return Geo(np.concatenate([g.v for g in geos]), np.concatenate([g.f + o for g, o in zip(geos, off)]),
               {k: np.concatenate([g.pt[k] for g in geos]) for k in keys}, {k: np.concatenate([g.uv[k] for g in geos]) for k in uvs},
               np.concatenate([g.mat for g in geos]))


# ── Rig ──────────────────────────────────────────────────────────────────────

@functools.cache
def _rig():
    r = json.load(open(f'{MPFB}/rigs/standard/rig.game_engine.json'))
    r = r.get('bones', r)
    g = json.load(open(f'{MPFB}/mesh_metadata/basemesh_vertex_groups.json'))
    w = json.load(open(f'{MPFB}/rigs/standard/weights.game_engine.json'))['weights']
    order = []
    while len(order) < len(r):                                    # parents first
        order += [n for n, b in r.items() if n not in order and (not b['parent'] or b['parent'] in order)]
    return r, g, w, order


class Rig:
    """Rest skeleton in armature space. D[bone] = 3x3 rotation about the bone's head, in rest axes, carried by the parent."""

    def __init__(s, v):
        r, g, w, s.names = _rig()
        cube = lambda n: v[np.concatenate([np.arange(a, b + 1) for a, b in g[n]])].mean(0)
        s.parent = [s.names.index(r[n]['parent']) if r[n]['parent'] else -1 for n in s.names]
        s.head = np.array([cube(r[n]['head']['cube_name']) if r[n]['head']['strategy'] == 'CUBE' else v[r[n]['head']['vertex_indices']].mean(0) for n in s.names])
        s.tail = np.array([cube(r[n]['tail']['cube_name']) if r[n]['tail']['strategy'] == 'CUBE' else v[r[n]['tail']['vertex_indices']].mean(0) for n in s.names])
        s.roll = np.array([r[n].get('roll', 0.) for n in s.names])

    def i(s, n):
        return s.names.index(n)

    def add(s, name, parent, head, tail):
        s.names = s.names + [name]
        s.parent = s.parent + [s.names.index(parent)]
        s.head, s.tail, s.roll = np.vstack([s.head, head]), np.vstack([s.tail, tail]), np.r_[s.roll, 0.]

    def weights(s):
        """(all base verts, bones), rows sum to 1."""
        _, _, w, order = _rig()
        out = np.zeros((len(base()[0]), len(s.names)))
        for n in order:
            if w.get(n):
                a = np.array(w[n]); out[a[:, 0].astype(int), s.i(n)] = a[:, 1]
        t = out.sum(1, keepdims=True)
        return out / np.where(t > 0, t, 1)

    def fk(s, D=None, root=(0, 0, 0)):
        """-> global rotation (n,3,3) and head position (n,3) of every bone."""
        D = D or {}
        R, P = np.zeros((len(s.names), 3, 3)), np.zeros((len(s.names), 3))
        for i, n in enumerate(s.names):
            p = s.parent[i]
            d = D.get(n, np.eye(3))
            R[i] = d if p < 0 else R[p] @ d
            P[i] = s.head[i] + root if p < 0 else P[p] + R[p] @ (s.head[i] - s.head[p])
        return R, P

    def skin(s, v, w, R, P):
        """Linear blend skinning."""
        out = np.zeros_like(v)
        for b in np.nonzero(w.max(0) > 0)[0]:
            m = w[:, b] > 0
            out[m] += w[m, b, None] * ((v[m] - s.head[b]) @ R[b].T + P[b])
        return out

    def restage(s, v, w, D=None, length={}, girth={}):
        """Re-proportion and re-pose the rest shape: stretch bones along their own axis, thin them across it,
        rotate them by D. Moves the rig too. Returns the new points."""
        D = D or {}
        n = len(s.names)
        R, H, S = np.zeros((n, 3, 3)), np.zeros((n, 3)), np.zeros((n, 3, 3))
        for i, b in enumerate(s.names):
            p = s.parent[i]
            ax = s.tail[i] - s.head[i]
            ax = ax / max(np.linalg.norm(ax), 1e-9)
            g = girth.get(b, 1.)
            S[i] = g * np.eye(3) + (length.get(b, 1.) - g) * np.outer(ax, ax)
            R[i] = D.get(b, np.eye(3)) if p < 0 else R[p] @ D.get(b, np.eye(3))
            H[i] = s.head[i] if p < 0 else H[p] + R[p] @ S[p] @ (s.head[i] - s.head[p])
        out = np.zeros_like(v)
        for b in np.nonzero(w.max(0) > 0)[0]:
            m = w[:, b] > 0
            out[m] += w[m, b, None] * ((v[m] - s.head[b]) @ (R[b] @ S[b]).T + H[b])
        s.tail = np.array([H[i] + R[i] @ S[i] @ (s.tail[i] - s.head[i]) for i in range(n)])
        s.head = H
        return out


def rot(x=0, y=0, z=0):
    """Degrees about armature axes, x first: x bends forward (chin to chest), y tilts to the figure's left, z turns to its left."""
    a, b, c = np.radians([x, y, z])
    X = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
    Y = np.array([[np.cos(b), 0, np.sin(b)], [0, 1, 0], [-np.sin(b), 0, np.cos(b)]])
    Z = np.array([[np.cos(c), -np.sin(c), 0], [np.sin(c), np.cos(c), 0], [0, 0, 1]])
    return Z @ Y @ X


# ── Cloth ────────────────────────────────────────────────────────────────────

def nearest(src, dst, k=6):
    """(index, weight) arrays: inverse-distance interpolation from src points to dst points."""
    from scipy.spatial import cKDTree
    d, i = cKDTree(src).query(dst, k=k)
    w = 1 / np.maximum(d, 1e-5) ** 2
    return i, w / w.sum(1, keepdims=True)


def carry(src_pts, src_attr, dst, k=6):
    i, w = nearest(src_pts, dst, k)
    return np.einsum('nk,nk...->n...', w, src_attr[i])


def cap(g):
    """Close every open loop with a fan."""
    e = {}
    for q in g.f.tolist():
        for a, b in zip(q, q[1:] + q[:1]):
            if a != b:
                e[(a, b)] = 1
    nxt = {a: b for (a, b) in e if (b, a) not in e}
    v, f = [*g.v], [*g.f]
    while nxt:
        a0, loop = next(iter(nxt)), []
        a = a0
        while a in nxt:
            loop.append(a); a = nxt.pop(a)
        c = len(v); v.append(np.mean([v[i] for i in loop], 0))
        f += [[loop[(i + 1) % len(loop)], loop[i], c, c] for i in range(len(loop))]
    return Geo(np.array(v), np.array(f))


def voxel(geos, size):
    """One skin around several closed, overlapping meshes."""
    g = join(*[Geo(x.v, x.f) for x in geos])
    return g.modify(('REMESH', dict(mode='VOXEL', voxel_size=size, use_smooth_shade=True)))


def drape(g, colliders, pin=None, frames=60, moves=None, mass=.35, stiff=20, bend=.5, grow=0., gravity=1., friction=20, damp=5, quality=6, selfcol=False, air=1., gap=.004):
    """Let a garment hang on a body with Blender's cloth solver. pin: (n,) 0-1. grow: extra cloth, 0.05 = 5 %.
    moves: [(frame, points of colliders[0]), ...] - the body changes pose under the cloth, which is what creases a sleeve."""
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, frames
    objs = []
    for c in colliders:
        o = Geo(c.v, c.f).object('collider')
        if c is colliders[0] and moves:
            o.shape_key_add(name='Basis')
            for i, (fr, v) in enumerate(moves):
                k = o.shape_key_add(name=f'k{i}'); k.data.foreach_set('co', v.astype('f').ravel())
                near = [moves[i - 1][0] if i else 1, fr] + [f for f, _ in moves[i + 1:i + 2]]
                for f, x in zip(near, (0, 1, 0)):
                    k.value = x; k.keyframe_insert('value', frame=f)
        o.modifiers.new('c', 'COLLISION')
        o.collision.thickness_outer, o.collision.thickness_inner = gap, .01
        o.collision.cloth_friction = friction
        objs.append(o)
    o = Geo(g.v, g.f).object('cloth')
    m = o.modifiers.new('cloth', 'CLOTH')
    s, c = m.settings, m.collision_settings
    s.quality, s.mass, s.air_damping = quality, mass, air
    s.tension_stiffness = s.compression_stiffness = stiff
    s.shear_stiffness, s.bending_stiffness = stiff * .4, bend
    s.tension_damping = s.compression_damping = s.shear_damping = damp
    s.shrink_min = -grow
    s.effector_weights.gravity = gravity
    c.use_collision, c.distance_min, c.collision_quality, c.use_self_collision = True, gap, 3, selfcol
    if selfcol:
        c.self_distance_min = gap
    if pin is not None:
        vg = o.vertex_groups.new(name='pin')
        q = np.round(np.clip(pin, 0, 1), 2)
        for x in np.unique(q):
            vg.add(np.nonzero(q == x)[0].tolist(), float(x), 'REPLACE')
        s.vertex_group_mass, s.pin_stiffness = 'pin', 1.
    m.point_cache.frame_start, m.point_cache.frame_end = 1, frames
    for i in range(1, frames + 1):
        sc.frame_set(i)
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    v = np.empty(len(g.v) * 3, 'f'); ev.data.vertices.foreach_get('co', v)
    for x in objs + [o]:
        d = x.data; bpy.data.objects.remove(x); bpy.data.meshes.remove(d)
    out = g.copy(); out.v = v.reshape(-1, 3).astype(float)
    return out


# ── Cutting and pattern making ───────────────────────────────────────────────

def split(g, s, snap=.3):
    """Cut along the line where the per-point value s is 0. Returns (geo, s) with points on the line and no face across it."""
    g, s = g.copy(), np.array(s, float)
    q = g.f[:, 3] != g.f[:, 2]
    f = np.concatenate([g.f[:, [0, 1, 2]], g.f[q][:, [0, 2, 3]]])
    uv = {k: np.concatenate([a[:, [0, 1, 2]], a[q][:, [0, 2, 3]]]) for k, a in g.uv.items()}
    mat = np.r_[g.mat, g.mat[q]]
    e = np.unique(np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1), axis=0)
    x = e[s[e[:, 0]] * s[e[:, 1]] < 0]
    t = s[x[:, 0]] / (s[x[:, 0]] - s[x[:, 1]])
    best = {}
    for (a, b), k in zip(x.tolist(), t.tolist()):                 # nudge close points onto the line: no slivers
        i, j, k = (a, b, k) if k < .5 else (b, a, 1 - k)
        if k < snap and k < best.get(i, (9,))[0]:
            best[i] = (k, j)
    src = {'v': g.v.copy(), **{k: a.copy() for k, a in g.pt.items()}}
    for i, (k, j) in best.items():
        g.v[i] = src['v'][i] * (1 - k) + src['v'][j] * k
        for n in g.pt:
            g.pt[n][i] = src[n][i] * (1 - k) + src[n][j] * k
        s[i] = 0
    x = e[s[e[:, 0]] * s[e[:, 1]] < 0]
    t = (s[x[:, 0]] / (s[x[:, 0]] - s[x[:, 1]]))
    new = {tuple(p): (len(g.v) + i, t[i]) for i, p in enumerate(x.tolist())}
    mix = lambda a: np.concatenate([a, a[x[:, 0]] * (1 - t).reshape((-1,) + (1,) * (a.ndim - 1)) + a[x[:, 1]] * t.reshape((-1,) + (1,) * (a.ndim - 1))])
    g.v, g.pt, s = mix(g.v), {k: mix(a) for k, a in g.pt.items()}, np.r_[s, np.zeros(len(x))]
    F, U, M = [], {k: [] for k in uv}, []
    for fi, tri in enumerate(f.tolist()):
        pts = []                                                  # (vertex, corner weights)
        for c in range(3):
            a, b = tri[c], tri[(c + 1) % 3]
            pts.append((a, np.eye(3)[c]))
            h = new.get((min(a, b), max(a, b)))
            if h:
                k = h[1] if a < b else 1 - h[1]
                pts.append((h[0], np.eye(3)[c] * (1 - k) + np.eye(3)[(c + 1) % 3] * k))
        if len(pts) == 3:
            out = [pts]
        elif len(pts) == 4:                                       # one crossing, one corner on the line
            i = next(i for i, p in enumerate(pts) if p[0] >= len(g.v) - len(x))
            out = [[pts[i], pts[(i + 1) % 4], pts[(i + 2) % 4]], [pts[i], pts[(i + 2) % 4], pts[(i + 3) % 4]]]
        else:                                                     # two crossings: a corner triangle and a quad
            n0 = len(g.v) - len(x)
            i = next(i for i in range(5) if pts[i][0] < n0 and pts[i - 1][0] >= n0 and pts[(i + 1) % 5][0] >= n0)
            p = [pts[(i + j) % 5] for j in range(5)]
            out = [[p[4], p[0], p[1]], [p[1], p[2], p[3], p[4]]]
        for o in out:
            o = o + [o[-1]] * (4 - len(o))
            F.append([p[0] for p in o]); M.append(mat[fi])
            for k in uv:
                U[k].append([p[1] @ uv[k][fi] for p in o])
    return Geo(g.v, F, g.pt, {k: np.array(a) for k, a in U.items()}, M), s


def cut(g, s):
    """Keep the side where s > 0, with a clean edge."""
    g, s = split(g, s)
    return g.keep(s[g.f].mean(1) > 0)


def biggest(g):
    """Largest connected piece."""
    from scipy.sparse.csgraph import connected_components
    from scipy.sparse import coo_matrix
    a = g.f.ravel(); b = np.roll(g.f, 1, 1).ravel()
    _, lab = connected_components(coo_matrix((np.ones(len(a)), (a, b)), (len(g.v),) * 2))
    return g.keep(lab[g.f[:, 0]] == np.bincount(lab[g.f[:, 0]]).argmax())


def tube(rings):
    """Closed rings of n points each -> quads. rings (r,n,3), first ring at the top, counter-clockwise from above."""
    rings = np.asarray(rings, float)
    r, n = rings.shape[:2]
    i = np.arange(r - 1)[:, None] * n + np.arange(n)[None]
    j = np.arange(r - 1)[:, None] * n + (np.arange(n)[None] + 1) % n
    return Geo(rings.reshape(-1, 3), np.stack([i, i + n, j + n, j], -1).reshape(-1, 4))


def hang(pts, zs, ease, n=64):
    """The tube a loose garment makes: at each height the convex hull of everything above it, eased out.
    pts: body points that carry it. ease: f(z) -> metres."""
    from scipy.spatial import ConvexHull
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    d = np.stack([np.cos(th), np.sin(th)], 1)
    c = pts[:, :2].mean(0)
    rings = []
    for z in zs:
        p = pts[pts[:, 2] >= z - .02][:, :2] - c
        h = p[ConvexHull(p).vertices]
        h = np.concatenate([h * (1 - k) + np.roll(h, -1, 0) * k for k in np.linspace(0, 1, 12, endpoint=False)])
        a = np.arctan2(h[:, 1], h[:, 0]) % (2 * np.pi)
        o = np.argsort(a)
        r = np.interp(th, a[o], np.linalg.norm(h, axis=1)[o], period=2 * np.pi) + ease(z)
        rings.append(np.c_[c + d * r[:, None], np.full(n, z)])
    return tube(rings)


# ── UVs ──────────────────────────────────────────────────────────────────────

def _edit(o, fn):
    bpy.context.view_layer.objects.active = o
    for x in bpy.context.view_layer.objects:
        x.select_set(x is o)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    fn()
    bpy.ops.object.mode_set(mode='OBJECT')
    g = Geo.read(o.data)
    d = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(d)
    return g


def unwrap(g, chart):
    """One UV island per connected patch of equal chart label (per face). Real scale: 1 UV unit = 1 m."""
    o = Geo(g.v, g.f, uv={'uv': np.zeros((len(g.f), 4, 2))}).object('uv')
    me, seen, seams = o.data, {}, set()
    for q, c in zip(g.f.tolist(), np.asarray(chart).tolist()):
        for a, b in zip(q, q[1:] + q[:1]):
            if a != b:
                k = (min(a, b), max(a, b))
                if seen.setdefault(k, c) != c:
                    seams.add(k)
    ev = np.empty(len(me.edges) * 2, 'i'); me.edges.foreach_get('vertices', ev)
    me.edges.foreach_set('use_seam', [tuple(sorted(e)) in seams for e in ev.reshape(-1, 2).tolist()])
    u = _edit(o, lambda: bpy.ops.uv.unwrap(method='CONFORMAL', margin=.01, correct_aspect=False)).uv['uv']
    out = g.copy(); out.uv['uv'] = metric(g, u)
    return out


def _area(p, f):
    """Areas of the two triangles of each face; p per corner (m,4,k)."""
    p = np.concatenate([p, np.zeros(p.shape[:2] + (3 - p.shape[2],))], 2)
    return .5 * (np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1) + np.linalg.norm(np.cross(p[:, 2] - p[:, 0], p[:, 3] - p[:, 0]), axis=1))


def islands(f, uv):
    """Island label per face."""
    from scipy.sparse.csgraph import connected_components
    from scipy.sparse import coo_matrix
    key = np.c_[np.repeat(np.arange(len(f)), 4), f.ravel(), np.round(uv.reshape(-1, 2) * 1e5).astype(int)]
    _, c = np.unique(key[:, 1:], axis=0, return_inverse=True)
    c = c.ravel(); m = c.max() + 1
    _, lab = connected_components(coo_matrix((np.ones(len(c)), (key[:, 0], c + len(f))), (len(f) + m,) * 2), directed=False)
    return np.unique(lab[:len(f)], return_inverse=True)[1]


def metric(g, uv, density=1.):
    """Scale every island to real size times density."""
    uv, lab = uv.copy(), islands(g.f, uv)
    a3, a2 = _area(g.v[g.f], g.f), _area(uv, g.f)
    k = np.sqrt(np.bincount(lab, a3) / np.maximum(np.bincount(lab, a2), 1e-12)) * density
    return uv * k[lab][:, None, None]


def pack(parts, margin=.004):
    """Fit the 'uv' layers of all parts into one square, keeping their relative scale."""
    g = join(*[Geo(p.v, p.f, uv={'uv': p.uv['uv'] + [i * 50, 0]}) for i, p in enumerate(parts)])
    o = g.object('pack')

    def fn():
        bpy.context.scene.tool_settings.use_uv_select_sync = True
        bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method='FRACTION', margin=margin, shape_method='CONCAVE')
    u = _edit(o, fn).uv['uv']
    i = 0
    for p in parts:
        p.uv['uv'] = u[i:i + len(p.f)]; i += len(p.f)
    return _area(u, g.f).sum()


# ── Baking: texel by texel, matched to three.js' derivative tangent frame ────

def occlusion(geos, dist=.35, samples=48):
    """Ambient occlusion per point of each geo, all of them shadowing each other. Cycles does the rays."""
    g = join(*[Geo(x.v, x.f) for x in geos])
    o = g.object('ao')
    o.data.color_attributes.new('ao', 'FLOAT_COLOR', 'POINT'); o.data.color_attributes.active_color_index = 0
    m = bpy.data.materials.new('ao'); m.use_nodes = True
    n = m.node_tree.nodes; n.clear()
    a, e, u = n.new('ShaderNodeAmbientOcclusion'), n.new('ShaderNodeEmission'), n.new('ShaderNodeOutputMaterial')
    a.inputs['Distance'].default_value = dist; a.samples = 8
    m.node_tree.links.new(a.outputs['AO'], e.inputs[0]); m.node_tree.links.new(e.outputs[0], u.inputs[0])
    o.data.materials.append(m)
    hide = [x for x in bpy.data.objects if x is not o and x.type == 'MESH' and not x.hide_render]
    for x in hide:
        x.hide_render = True
    sc = bpy.context.scene
    sc.render.engine, sc.cycles.device, sc.cycles.samples = 'CYCLES', 'CPU', max(1, samples // 8)
    sc.render.threads_mode, sc.render.threads = 'FIXED', 2
    bpy.context.view_layer.objects.active = o
    for x in bpy.context.view_layer.objects:
        x.select_set(x is o)
    sc.render.bake.target = 'VERTEX_COLORS'
    bpy.ops.object.bake(type='EMIT', target='VERTEX_COLORS')
    c = np.empty(len(g.v) * 4, 'f'); o.data.color_attributes['ao'].data.foreach_get('color', c)
    for x in hide:
        x.hide_render = False
    d = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(d)
    c = c.reshape(-1, 4)[:, 0].astype(float)
    return np.split(c, np.cumsum([len(x.v) for x in geos])[:-1])


def cavity(g, n=6):
    """+ in creases, - on ridges, metres, at the scale of n smoothing steps."""
    return ((g.smooth(.5, n) - g.v) * g.normals()).sum(1)


def bake(low, high, size, reach=.015):
    """Texels of low's 'uv' matched to the surface of high. -> dict of arrays, one row per texel:
    px (row, col) · P low point · N low normal · gu gv surface gradients of u and v · hP hN high point and normal · every pt of high."""
    from mathutils.bvhtree import BVHTree
    from mathutils import Vector
    q = low.f[:, 3] != low.f[:, 2]
    f = np.concatenate([low.f[:, [0, 1, 2]], low.f[q][:, [0, 2, 3]]])
    uv = np.concatenate([low.uv['uv'][:, [0, 1, 2]], low.uv['uv'][q][:, [0, 2, 3]]])
    ln = low.normals()
    rows, cols, tri, bar = [], [], [], []
    xy = np.stack([uv[..., 0] * size - .5, (1 - uv[..., 1]) * size - .5], -1)
    lo, hi = np.floor(xy.min(1)).astype(int), np.ceil(xy.max(1)).astype(int)
    for i in range(len(f)):
        x0, y0 = np.maximum(lo[i], 0); x1, y1 = np.minimum(hi[i], size - 1)
        X, Y = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        a, b, c = xy[i]
        d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(d) < 1e-9:
            continue
        w1 = ((X - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (Y - a[1])) / d
        w2 = ((b[0] - a[0]) * (Y - a[1]) - (X - a[0]) * (b[1] - a[1])) / d
        m = (w1 > -.02) & (w2 > -.02) & (w1 + w2 < 1.02)
        rows.append(Y[m]); cols.append(X[m]); tri.append(np.full(m.sum(), i)); bar.append(np.c_[1 - w1[m] - w2[m], w1[m], w2[m]])
    rows, cols, tri, bar = map(np.concatenate, (rows, cols, tri, bar))
    _, one = np.unique(rows * size + cols, return_index=True)
    rows, cols, tri, bar = rows[one], cols[one], tri[one], bar[one]
    unit = lambda x: x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-12)
    P = (low.v[f[tri]] * bar[..., None]).sum(1)
    N = unit((ln[f[tri]] * bar[..., None]).sum(1))
    e1, e2 = low.v[f[:, 1]] - low.v[f[:, 0]], low.v[f[:, 2]] - low.v[f[:, 0]]
    d1, d2 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
    c2, c1 = np.cross(e2[tri], N), np.cross(N, e1[tri])
    det = np.maximum((np.cross(e1, e2)[tri] * N).sum(1, keepdims=True), 1e-14)
    gu = (c2 * d1[tri, :1] + c1 * d2[tri, :1]) / det
    gv = (c2 * d1[tri, 1:] + c1 * d2[tri, 1:]) / det
    out = dict(px=np.c_[rows, cols], P=P, N=N, gu=gu, gv=gv, tri=tri)
    ht = high.tris()
    tree = BVHTree.FromPolygons(high.v.tolist(), ht.tolist())
    hi_i, hi_p = np.empty(len(P), int), np.empty((len(P), 3))
    start = (P + N * reach).tolist(); dirs = (-N).tolist(); Pl = P.tolist()
    for i in range(len(P)):
        r = tree.ray_cast(Vector(start[i]), Vector(dirs[i]), 2 * reach)
        if r[0] is None:
            r = tree.find_nearest(Vector(Pl[i]))
        hi_p[i], hi_i[i] = r[0], r[2]
    T = ht[hi_i]
    a, b, c = high.v[T[:, 0]], high.v[T[:, 1]], high.v[T[:, 2]]
    n = np.cross(b - a, c - a); nn = np.maximum((n * n).sum(1), 1e-18)
    w1 = (np.cross(hi_p - a, c - a) * n).sum(1) / nn
    w2 = (np.cross(b - a, hi_p - a) * n).sum(1) / nn
    W = np.clip(np.c_[1 - w1 - w2, w1, w2], 0, 1); W /= W.sum(1, keepdims=True)
    get = lambda x: np.einsum('nk,nk...->n...', W, x[T])
    out['hP'], out['hN'] = hi_p, unit(get(high.normals()))
    for k, x in high.pt.items():
        out[k] = get(x)
    return out


def merge(bakes):
    """Bakes of several parts into one, with 'part' = index. Only shared keys survive."""
    keys = set.intersection(*[set(b) for b in bakes])
    out = {k: np.concatenate([b[k] for b in bakes]) for k in keys}
    out['part'] = np.concatenate([np.full(len(b['px']), i) for i, b in enumerate(bakes)])
    return out


def image(px, val, size, fill=True):
    """Texel rows -> image, holes filled from the nearest texel so mipmaps never bleed."""
    from scipy.ndimage import distance_transform_edt
    val = np.asarray(val, float)
    im = np.zeros((size, size) + val.shape[1:]); hole = np.ones((size, size), bool)
    im[px[:, 0], px[:, 1]] = val; hole[px[:, 0], px[:, 1]] = False
    if fill:
        i = distance_transform_edt(hole, return_distances=False, return_indices=True)
        im = im[i[0], i[1]]
    return im


def tangent_normals(b, size, height=None):
    """High normal, bent by an extra height field (metres per texel row), in three.js' tangent frame -> (n,3) in 0-1."""
    h = b['hN'].copy()
    if height is not None:
        H = image(b['px'], height, size)
        dv, du = np.gradient(H, 1 / size)
        r, c = b['px'].T
        h -= b['gu'] * du[r, c][:, None] - b['gv'] * dv[r, c][:, None]     # rows run down, v runs up
        h /= np.linalg.norm(h, axis=1, keepdims=True)
    s = 1 / np.sqrt(np.maximum((b['gu'] ** 2).sum(1), (b['gv'] ** 2).sum(1)))[:, None]
    M = np.stack([b['gu'] * s, b['gv'] * s, b['N']], 2)
    bad = np.abs(np.linalg.det(M)) < .05
    M[bad] = np.eye(3)
    x = np.linalg.solve(M, h[..., None])[..., 0]
    x[bad] = 0, 0, 1
    x[:, 2] = np.maximum(x[:, 2], .15)
    return x / np.linalg.norm(x, axis=1, keepdims=True) * .5 + .5


# ── Paint ────────────────────────────────────────────────────────────────────

@functools.cache
def _volume(n=96, cell=4):
    from scipy.ndimage import gaussian_filter
    v = gaussian_filter(np.random.default_rng(5).normal(size=(n,) * 3), cell * .42, mode='wrap')
    return (v / v.std()).astype('f')


def noise(p, size, seed=0, octaves=3, gain=.55, stretch=None):
    """Smooth 3D noise, about -1..1 (sd .45). size: metres across one blob. stretch: per-axis scale of p."""
    from scipy.ndimage import map_coordinates
    v = _volume()
    p = np.asarray(p) * (np.ones(3) if stretch is None else np.asarray(stretch))
    out, a, t = 0, 1., 0.
    for o in range(octaves):
        r = np.random.default_rng(seed * 97 + o).uniform(0, 96, 3)
        out = out + a * map_coordinates(v, (p * (4 * 2.03 ** o / size) + r).T, order=1, mode='grid-wrap')
        t += a * a; a *= gain
    return np.clip(out / math.sqrt(t) * .45, -1.6, 1.6)


def cells(p, size, seed=0, k=2):
    """Worley: distances to the k nearest of points scattered ~size apart, in units of size."""
    from scipy.spatial import cKDTree
    c = np.unique(np.floor(p / size).astype(int), axis=0)
    c = np.unique(np.concatenate([c + d for d in np.stack(np.meshgrid(*[[-1, 0, 1]] * 3), -1).reshape(-1, 3)]), axis=0)
    h = (c * [73856093, 19349663, 83492791]).sum(1) * 2654435761 + seed * 7919
    j = np.stack([(h >> s & 1023) / 1023 for s in (3, 13, 23)], 1)
    d, i = cKDTree((c + j) * size).query(p, k=k)
    return d / size, i


def smooth(x, a, b):
    """0 at a, 1 at b."""
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def to_path(p, path):
    """(distance, position 0-1 along) from points to a polyline."""
    path = np.asarray(path, float)
    d2, t = np.full(len(p), np.inf), np.zeros(len(p))
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    for i in range(len(path) - 1):
        a, e = path[i], path[i + 1] - path[i]
        k = np.clip(((p - a) @ e) / max(e @ e, 1e-12), 0, 1)
        d = ((p - a - k[:, None] * e) ** 2).sum(1)
        m = d < d2
        d2[m], t[m] = d[m], (L[i] + k[m] * (L[i + 1] - L[i])) / L[-1]
    return np.sqrt(d2), t


def hexa(s):
    return np.array([int(s[i:i + 2], 16) / 255 for i in (0, 2, 4)])


class Paint:
    """Colour (sRGB 0-1), roughness and height (metres) for every texel of a bake."""

    def __init__(s, b, size):
        s.b, s.size, n = b, size, len(b['px'])
        s.col, s.rough, s.h = np.full((n, 3), .5), np.full(n, .7), np.zeros(n)

    def __getitem__(s, k):
        return s.b[k]

    def mix(s, color, k, rough=None):
        c = hexa(color) if isinstance(color, str) else np.asarray(color)
        k = np.clip(k, 0, 1) * np.ones(len(s.col))
        s.col += (c - s.col) * k[:, None]
        if rough is not None:
            s.rough += (rough - s.rough) * k

    def mul(s, m):
        s.col *= np.asarray(m).reshape(len(s.col), -1)

    def save(s, path):
        """-> three PNG paths: colour, normal, roughness (glTF layout: green)."""
        from PIL import Image
        px, n = s.b['px'], s.size
        r = image(px, np.clip(s.rough, .04, 1), n)
        ims = {'c': image(px, np.clip(s.col, 0, 1), n), 'n': image(px, tangent_normals(s.b, n, s.h), n), 'r': np.stack([np.ones_like(r), r, np.zeros_like(r)], -1)}
        out = {}
        for k, im in ims.items():
            out[k] = f'{path}_{k}.png'
            Image.fromarray((im * 255 + .5).astype('uint8')).save(out[k])
        return out


# ── People ───────────────────────────────────────────────────────────────────

@functools.cache
def masks():
    """Soft regions of the skin, (n,6): lips, eyelids, ears, nails, face, inside of the mouth."""
    from PIL import Image
    _, vt, f, ft, _, _ = base()
    b = group('body')
    out = np.zeros((len(base()[0]), 6))
    for i, n in enumerate(('lips', 'eyelids', 'ears', 'fingernails', 'face', 'inside-mouth')):
        im = np.asarray(Image.open(f'{MPFB}/textures/mpfb_{n}.jpg').convert('L')) / 255.
        uv = vt[ft[b]]
        s = im[np.clip(((1 - uv[..., 1]) * len(im)).astype(int), 0, len(im) - 1), np.clip((uv[..., 0] * len(im)).astype(int), 0, len(im) - 1)]
        np.maximum.at(out[:, i], f[b].ravel(), s.ravel())
    return out


def touched(name):
    """0-1: how much a target moves each point. Targets double as anatomical selections."""
    d = np.linalg.norm(target(name), axis=1)
    return d / d.max()


class Person:
    """A shaped body standing on z = 0 with its rig, weights and morphs. 'b' = the same point on the neutral base mesh:
    sculpting and painting are written in those coordinates, so they fit every figure."""

    def __init__(s, *recipes, D=None, length={}, girth={}, morphs={}):
        s.v = shape(*recipes)
        s.rig = Rig(s.v)
        w = s.rig.weights()
        s.pt = {'w': w, 'b': base()[0], 'mask': masks()}
        for k, r in morphs.items():
            s.pt['m_' + k] = shape(*recipes, r) - s.v
        s.v = s.rig.restage(s.v, w, D, length, girth)
        z = s.v[base()[2][group('body')]].min((0, 1))[2]
        s.v[:, 2] -= z; s.rig.head[:, 2] -= z; s.rig.tail[:, 2] -= z

    def geo(s, *names):
        _, vt, f, ft, _, _ = base()
        return Geo(s.v, f, s.pt, {'uv0': vt[ft]}).keep(group(*names))


def snap(b, path, n=20):
    """A path in base coordinates, resampled and laid onto the skin points b."""
    from scipy.spatial import cKDTree
    path = np.asarray(path, float)
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    p = np.stack([np.interp(np.linspace(0, t[-1], n), t, path[:, i]) for i in range(3)], 1)
    q = b[cKDTree(b).query(p)[1]]
    q[1:-1] = (q[:-2] + 2 * q[1:-1] + q[2:]) / 4
    return q


def ridge(g, path, r, h, both=True, ends=.15):
    """Raise (h > 0) or groove the surface along a path in base coordinates. r = half width. Metres."""
    n, out = g.normals(), 0
    skin = g.pt['b'][g.pt['mask'][:, 5] < .3]                      # not the inside of the mouth
    for m in ((1, -1) if both else (1,)):
        d, t = to_path(g.pt['b'], snap(skin, np.asarray(path) * [m, 1, 1]))
        out = out + h * np.exp(-(d / r) ** 2 * 1.6) * smooth(t, -.01, ends) * smooth(1 - t, -.01, ends)
    g.v += n * out[:, None]


def dent(g, at, r, h, both=True):
    """Push a soft round area in or out along the normals. r may be per axis."""
    n, out = g.normals(), 0
    for m in ((1, -1) if both else (1,)):
        d = np.linalg.norm((g.pt['b'] - np.asarray(at) * [m, 1, 1]) / r, axis=1)
        out = out + h * np.exp(-d ** 2 * 1.6)
    g.v += n * out[:, None]


def cached(name, fn):
    """Slow steps are kept in $CHAR_CACHE while working on a figure. Delete the file to redo one."""
    import pickle
    d = os.environ.get('CHAR_CACHE')
    if d and os.path.exists(f'{d}/{name}.pkl'):
        return pickle.load(open(f'{d}/{name}.pkl', 'rb'))
    x = fn()
    if d:
        os.makedirs(d, exist_ok=True)
        pickle.dump(x, open(f'{d}/{name}.pkl', 'wb'))
    return x
