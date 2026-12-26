"""Anatomy, cloth, baking, rigging, clips and export shared by tools/characters.py and tools/people.py.

Everything is numpy; Blender lends its modifiers, cloth and unwrapping. Its axes: Z up, the figure faces -Y, its left hand is +X.
export() turns that into Y up, facing +Z.
Source: MakeHuman hm08 base mesh, targets, rig and weights (CC0), read from $MPFB_DATA (tools/setup.sh), never copied here.
"""
import functools, glob, gzip, json, math, os
import bpy, bmesh
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MPFB = os.environ['MPFB_DATA']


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
    """Cut along the line where the per-point value s is 0. Returns (geo, s) with points on the line and no face across it.
    Points once cut stay on their line ('lock'), so cuts can be made one after another."""
    g, s = g.copy(), np.array(s, float)
    lock = g.pt.setdefault('lock', np.zeros((len(g.v), 1)))[:, 0] > .5
    s[np.abs(s) < 1e-7] = 0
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
        if k < snap and not lock[i] and k < best.get(i, (9,))[0]:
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
    g.pt['lock'][:, 0] = lock
    g.v, g.pt, s = mix(g.v), {k: mix(a) for k, a in g.pt.items()}, np.r_[s, np.zeros(len(x))]
    g.pt['lock'] = np.maximum(g.pt['lock'] > .99, s[:, None] == 0) * 1.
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
    """Scale every island to real size times density (one number, or one per face)."""
    uv, lab = uv.copy(), islands(g.f, uv)
    a3, a2 = _area(g.v[g.f], g.f), _area(uv, g.f)
    k = np.sqrt(np.bincount(lab, a3) / np.maximum(np.bincount(lab, a2), 1e-12)) * np.bincount(lab, np.ones(len(lab)) * density) / np.bincount(lab)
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


def bumped(b, size, height):
    """High normal, bent by an extra height field (metres per texel row)."""
    dv, du = np.gradient(image(b['px'], height, size), 1 / size)
    r, c = b['px'].T
    h = b['hN'] - b['gu'] * du[r, c][:, None] + b['gv'] * dv[r, c][:, None]     # rows run down, v runs up
    return h / np.linalg.norm(h, axis=1, keepdims=True)


def tangent_normals(b, size, height=None):
    """The same in three.js' tangent frame -> (n,3) in 0-1."""
    h = b['hN'] if height is None else bumped(b, size, height)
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
        s.col, s.rough, s.h, s.glow = np.full((n, 3), .5), np.full(n, .7), np.zeros(n), None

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

    def images(s):
        """-> {'c' colour, 'n' normal, 'r' roughness (glTF layout: green), 'e' light of its own, if any was drawn} for export()."""
        px, n = s.b['px'], s.size
        r = image(px, np.clip(s.rough, .04, 1), n)
        ims = {'c': image(px, np.clip(s.col, 0, 1), n), 'n': image(px, tangent_normals(s.b, n, s.h), n), 'r': np.stack([np.ones_like(r), r, np.zeros_like(r)], -1)}
        if s.glow is not None:
            ims['e'] = image(px, np.clip(s.glow, 0, 1), n)
        return {k: (im * 255 + .5).astype('uint8') for k, im in ims.items()}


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


# ── Clips ────────────────────────────────────────────────────────────────────

FPS = 30
unit = lambda x: x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-12)


def turn(axis, deg):
    """Rotation about any axis."""
    from scipy.spatial.transform import Rotation
    return Rotation.from_rotvec(np.radians(float(deg)) * unit(np.asarray(axis, float))).as_matrix()


def between(a, b, k):
    """k of the way from rotation a to b."""
    from scipy.spatial.transform import Rotation
    return a @ Rotation.from_rotvec(Rotation.from_matrix(a.T @ b).as_rotvec() * k).as_matrix() if 0 < k < 1 else b if k else a


def _aim(u0, h0, u, h):
    """The rotation that takes direction u0 and its side h0 to u and h."""
    f = lambda u, h: np.stack([u, unit(h - u * (h @ u)), np.cross(u, unit(h - u * (h @ u)))], 1)
    return f(u, h) @ f(u0, h0).T


def _limb(a, b, l1, l2, pole):
    """Two bones from a to b, the joint pushed towards pole. -> joint, end, hinge"""
    d = b - a; L = np.linalg.norm(d); d = d / L; m = np.clip(L, abs(l1 - l2) + 1e-4, (l1 + l2) * .9998)
    x = (l1 * l1 - l2 * l2 + m * m) / (2 * m); p = unit(pole - d * (pole @ d))
    return a + d * x + p * math.sqrt(max(l1 * l1 - x * x, 0)), a + d * m, np.cross(p, d)


FINGERS = ('index', 'middle', 'ring', 'pinky')


def _foot(rig, s, x=0, y=0, z=0, pitch=0, yaw=0):
    """-> rotation and ankle of a foot that rolls over its ball (pitch > 0) or its heel."""
    A, B = rig.head[rig.i('foot_' + s)], rig.head[rig.i('ball_' + s)]
    pivot = np.array([B[0], B[1], 0] if pitch > 0 else [A[0], A[1] + .22 * abs(B[1] - A[1]), 0])
    R = rot(z=yaw) @ rot(x=pitch)
    return R, pivot + (x, y, z) + R @ (A - pivot)


def _leg(rig, s):
    H = rig.head[[rig.i(b + s) for b in ('thigh_', 'calf_', 'foot_')]]
    return np.linalg.norm(H[1] - H[0]), np.linalg.norm(H[2] - H[1])


def palm(r, s):
    """The big knuckle of a hand at rest, and [thumb side, fingers, out of the palm] as columns."""
    H, i = r.head, r.i
    k = H[i('middle_01_' + s)]; f = unit(k - H[i('hand_' + s)])
    a = H[i('index_01_' + s)] - H[i('pinky_01_' + s)]; a = unit(a - f * (a @ f))
    d = [unit(r.tail[i(f'middle_0{j}_{s}')] - H[i(f'middle_0{j}_{s}')]) for j in (1, 3)]
    n = np.cross(a, f)
    return k, np.stack([a, f, n * np.sign(n @ (d[1] - d[0]))], 1)


def hold(r, s, f, n):
    """The rotation of a hand whose fingers point along f and whose palm looks along n."""
    B = palm(r, s)[1]; f = unit(np.array(f, float)); n = np.array(n, float); n = unit(n - f * (n @ f))
    return np.stack([np.cross(f, n) * np.sign(np.cross(B[:, 1], B[:, 2]) @ B[:, 0]), f, n], 1) @ B.T


def solve(rig, c):
    """One frame of channels (see clip) -> global rotation and head position of every bone."""
    H, i = rig.head, rig.i
    c = lambda k, d=(0, 0, 0), c=c: np.asarray(c.get(k, d), float)
    own = {n for n in rig.names if n not in ('pelvis', 'head', 'hand_l', 'hand_r', 'foot_l', 'foot_r')}
    D = {n: rot(*c(n)) for n in own if c(n).any()}
    G = {'pelvis': rot(*c('pelvis')), 'spine_03': rot(*c('chest'))}
    G['spine_01'], G['spine_02'] = (between(G['pelvis'], G['spine_03'], k) for k in (.35, .7))
    D['neck_01'], D['head'] = rot(*c('neck')), rot(*c('head'))
    *a, k = c('face', (0,) * 4)
    if k > 0:                                                                                     # the neck and the head share the way there
        q = G['spine_03'].T @ rot(*a); h = between(np.eye(3), q, .55)
        D['neck_01'], D['head'] = between(D['neck_01'], h, k), between(D['head'], h.T @ q, k)
    for s in 'lr':
        D['clavicle_' + s] = rot(*c('clav_' + s))

    def walk():
        R, P = np.zeros((len(H), 3, 3)), np.zeros((len(H), 3))
        for k, n in enumerate(rig.names):
            p = rig.parent[k]
            up = R[p] if p >= 0 else np.eye(3)
            R[k] = G[n] @ D.get(n, np.eye(3)) if n in G else up @ D[n] if n in D else up
            P[k] = H[k] if p < 0 else P[p] + up @ (H[k] - H[p])
            if n == 'pelvis':
                P[k] = P[k] + c('hips')
        return R, P
    R, P = walk()
    for s, m in (('l', 1), ('r', -1)):
        # legs
        T, K, A = (i(b + s) for b in ('thigh_', 'calf_', 'foot_'))
        _, _, z, pitch, yaw = f = c('foot_' + s, (0,) * 5)
        F, a = _foot(rig, s, *f)
        pole = G['pelvis'] @ rot(z=m * c('knee_' + s, (0,))[0] + yaw * .6) @ np.array([0, -1., 0])
        k, e, h = _limb(P[T], a, *_leg(rig, s), pole)
        X = np.array([1., 0, 0])
        G['thigh_' + s], G['calf_' + s] = _aim(unit(H[K] - H[T]), X, unit(k - P[T]), h), _aim(unit(H[A] - H[K]), X, unit(e - k), h)
        G['foot_' + s] = F
        D['ball_' + s] = rot(x=-np.clip(pitch, 0, 50) * smooth(z, .06, .01))                       # toes stay on the floor
        # arms: hanging straight down is zero
        U, L, W, M = (i(b + s) for b in ('upperarm_', 'lowerarm_', 'hand_', 'middle_01_'))
        u1, u2 = unit(H[L] - H[U]), unit(H[W] - H[L])
        hinge = unit(np.cross(u1, u2))
        flat = between(G['spine_03'], rot(z=c('chest')[2]), c('limp', (1,))[0])                   # gravity's frame, or the chest's
        t = math.radians(22) * m
        back, out, about = c('arm_' + s)
        up = flat @ rot(back, -m * out, m * about) @ _aim(u1, hinge, np.array([0, 0, -1.]), np.array([-math.cos(t), math.sin(t), 0]))
        lo = up @ turn(hinge, c('elbow_' + s, (0,))[0] - math.degrees(math.acos(u1 @ u2)))
        flex, dev, twist = c('hand_' + s)
        across = unit(H[i('index_01_' + s)] - H[i('pinky_01_' + s)]) * m
        wrist = turn(u2, twist * m) @ turn(across, flex) @ turn(np.cross(across, u2), dev * m)
        *aim, k = c('palm_' + s, (0,) * 7)
        held = hold(rig, s, aim[:3], aim[3:]) if k > 0 else None                                  # the hand kept still in the room, whatever the arm does
        bent = lambda lo, k=k, held=held, wrist=wrist: between(wrist, lo.T @ held, k) if k > 0 else wrist
        *to, w = c('reach_' + s, (0,) * 4)
        if w > 0:                                                                                 # the knuckles go to a point in the room
            pole, end = flat @ (c('pole_' + s, (.45, .5, -.8)) * [m, 1, 1]), np.array(to)
            iu, il = up, lo
            for _ in range(5):
                k, e, h = _limb(P[U], end, np.linalg.norm(H[L] - H[U]), np.linalg.norm(H[W] - H[L]), pole)
                iu, il = _aim(u1, hinge, unit(k - P[U]), h), _aim(u2, hinge, unit(e - k), h)
                end = np.array(to) - il @ bent(il) @ (H[M] - H[W])
            up, lo = between(up, iu, w), between(lo, il, w)
        G['upperarm_' + s], G['lowerarm_' + s], D['hand_' + s] = up, lo, bent(lo)
        q = c('fist_' + s, (0,))[0]
        for f in FINGERS + ('thumb',):
            b = [f'{f}_0{j}_{s}' for j in (1, 2, 3)]
            d = [unit(rig.tail[i(n)] - H[i(n)]) for n in b]
            for n, a in zip(b, (74, 88, 55) if f != 'thumb' else (18, 32, 45)):
                D[n] = turn(np.cross(d[0], d[2]), a * q)
    return walk()


def _curve(keys, t, secs, loop):
    """Keys -> a value per frame. Monotone between keys: two equal keys are a dead hold, nothing overshoots."""
    from scipy.interpolate import PchipInterpolator
    T, V = np.array([k for k, _ in keys], float), np.array([np.atleast_1d(v) for _, v in keys], float)
    if len(T) == 1:
        return np.repeat(V, len(t), 0)
    if loop:
        T, V = np.r_[T - secs, T, T + secs], np.concatenate([V] * 3)
    else:
        T, V = np.r_[T[0] - .1, T, T[-1] + .1], np.concatenate([V[:1], V, V[-1:]])
    return PchipInterpolator(T, V, axis=0)(np.clip(t, T[0], T[-1]))


def clip(rig, secs, keys={}, loop=False, speed=0., morphs={}, **add):
    """A clip from keyed channels. keys: {seconds: {channel: value}}, each channel eased through its own keys only.
    add: channel=f(t), summed on top (gait(), breath). speed: m/s it covers on the ground. morphs: {name: {seconds: value}}.

    Axes: +x its left, -y ahead, +z up. Angles are rot(x, y, z) in degrees: + bends forward, tilts left, turns left.
    hips    metres from the rest place          foot_l/r  x, y, z, pitch, yaw from the rest place; pitch + lifts the heel, - the toes
    pelvis, chest   in the room                 knee_l/r  knee out, degrees
    neck, head, clav_l/r   on their parent      face  x, y, z, k: the head, held in the room whatever the body does      arm_l/r   back, out, twisted out, 0 = hanging straight; elbow_l/r bend; hand_l/r palmwards, thumbwards, twist
    fist_l/r  0-1, < 0 spreads                  reach_l/r x, y, z, k: the big knuckle goes there; pole_l/r  where the elbow points
    palm_l/r  fingers x, y, z, palm x, y, z, k: the way the fingers point and the way the palm looks, in the room
    limp    1: arms hang by gravity, 0: carried by the chest             any bone's name: extra rotation
    The hips sink by themselves when a foot would not reach the floor."""
    from types import SimpleNamespace
    from scipy.ndimage import gaussian_filter1d, maximum_filter1d
    n = round(secs * FPS)
    assert abs(n - secs * FPS) < 1e-6, f'{secs} s is not a whole number of frames'
    t = np.arange(n + 1) / FPS
    c = {}
    for k in {k for p in keys.values() for k in p} | set(add):
        own = sorted((a, p[k]) for a, p in keys.items() if k in p)
        if own and own[0][0] > 0:                                                                 # nothing said at the start: it comes from rest
            v = own[0][1]; own.insert(0, (0, (*v[:3], 0) if len(v) == 4 else [0] * len(v)))
        c[k] = _curve(own, t, secs, loop) if own else 0.
        if k in add:
            c[k] = c[k] + np.array([add[k](x) for x in t], float).reshape(len(t), -1)
    row = lambda j: {k: v[j] for k, v in c.items()}
    c.setdefault('hips', np.zeros((len(t), 3)))
    drop, pel = np.zeros(len(t)), rig.head[rig.i('pelvis')]
    for j in range(len(t)):                                                                       # how far the hips must sink
        q = row(j)
        for s in 'lr':
            hip = pel + q['hips'] + rot(*q.get('pelvis', (0, 0, 0))) @ (rig.head[rig.i('thigh_' + s)] - pel)
            d = hip - _foot(rig, s, *q.get('foot_' + s, ()))[1]
            drop[j] = max(drop[j], d[2] - math.sqrt(max((sum(_leg(rig, s)) * .998) ** 2 - d[0] ** 2 - d[1] ** 2, 0)))
    if drop.max() > 0:
        m = 'wrap' if loop else 'nearest'
        k = drop[:-1] if loop else drop
        k = gaussian_filter1d(maximum_filter1d(k, 5, mode=m), 1.3, mode=m)
        c['hips'] = c['hips'] - np.outer(np.r_[k, k[0]] if loop else k, [0, 0, 1])
    G, P = map(np.array, zip(*[solve(rig, row(j)) for j in range(len(t))]))
    w = {k: _curve(sorted(v.items()), t, secs, loop)[:, 0] for k, v in morphs.items()}
    return SimpleNamespace(secs=secs, loop=loop, speed=speed, t=t, G=G, P=P, w=w)


def gait(secs, speed, duty=.62, lift=.07, strike=14, off=38, wide=0., out=4):
    """foot_l and foot_r of a walk on the spot: left foot lands at 0, right at half time. A planted foot goes back at exactly `speed`."""
    L = speed * secs

    def foot(t, m):
        f = (t / secs + (m < 0) * .5) % 1
        if f < duty:
            y, z = L * (f - duty / 2), 0
            pitch = -strike * (1 - smooth(f, 0, .11)) + off * smooth(f, duty - .27, duty + .03) ** 1.4
        else:                                                                                     # Hermite: leaves and lands at the floor's speed
            u = (f - duty) / (1 - duty); a = L * duty / 2; v = L * (1 - duty)
            y = a * (2 * u ** 3 - 3 * u ** 2 + 1) + v * (u ** 3 - 2 * u ** 2 + u) - a * (3 * u ** 2 - 2 * u ** 3) + v * (u ** 3 - u ** 2)
            z = lift * math.sin(math.pi * u) ** 1.2
            e = off * smooth(duty, duty - .27, duty + .03) ** 1.4
            pitch = e + (-strike - e) * smooth(u, .0, .85)
        return m * wide, y, z, pitch, m * out
    return {'foot_l': lambda t: foot(t, 1), 'foot_r': lambda t: foot(t, -1)}


def wave(secs, amp, times=1, at=0.):
    """amp * cos, `times` per loop, highest at `at` (0-1). amp may be a vector."""
    return lambda t: np.asarray(amp, float) * math.cos(2 * math.pi * times * (t / secs - at))


def skirt(rig, g, top, hem, vent=0., n=8):
    """Bones for whatever hangs from the waist: n chains of two round the pelvis, and their weights on g (its 'w' grows).
    vent: up to this height the front is open, and its two edges move apart."""
    c = np.array([0, g.v[np.abs(g.v[:, 2] - top) < .05][:, 1].mean()])
    a = np.arctan2(g.v[:, 0] - c[0], c[1] - g.v[:, 1])                                             # 0 ahead, + to its left
    for k in range(n):
        th = (k + .5) * 2 * np.pi / n
        near = np.abs(np.angle(np.exp(1j * (a - th)))) < np.pi / n
        ring = lambda z: np.array([*(g.v[near & (np.abs(g.v[:, 2] - z) < .06)][:, :2].mean(0)), z])
        j = [ring(z) for z in (top, (top + hem) / 2, hem)]
        rig.add(f'skirt_{k}_0', 'pelvis', j[0], j[1]); rig.add(f'skirt_{k}_1', f'skirt_{k}_0', j[1], j[2])
    w = np.c_[g.pt['w'], np.zeros((len(g.v), 2 * n))]
    x = (a / (2 * np.pi) * n - .5) % n; k0, f = np.floor(x).astype(int) % n, x % 1
    ahead = np.abs(a) < np.pi / n                                                                 # no blending across the opening
    own = np.where(a >= 0, 0, n - 1); far = np.where(a >= 0, n - 1, 0); s = .5 * (1 - np.abs(a) / (np.pi / n)) * smooth(g.v[:, 2], vent - .02, vent + .12)
    z = g.v[:, 2]; hang_, tip = smooth(z, top + .07, top - .12), smooth(z, (top + hem) / 2 + .09, (top + hem) / 2 - .09)
    w *= 1 - hang_[:, None]
    r = np.arange(len(g.v))
    for k, q in ((np.where(ahead, own, k0), np.where(ahead, 1 - s, 1 - f)), (np.where(ahead, far, (k0 + 1) % n), np.where(ahead, s, f))):
        b = len(rig.names) - 2 * n + 2 * k
        w[r, b] += hang_ * q * (1 - tip); w[r, b + 1] += hang_ * q * tip
    g.pt['w'] = w
    return n


def sway(rig, c, n=8, thick=(.125, .105, .10), swing=1.5, damp=.4, sub=8):
    """Let the skirt hang through a clip: gravity, the legs pushing it out, its own swing, the air of walking. Baked into c.
    thick: how far it keeps from the hip, knee and ankle. It goes round both legs as one shape, never between them."""
    i = rig.i; pel = i('pelvis'); b0 = [i(f'skirt_{k}_0') for k in range(n)]; b1 = [b + 1 for b in b0]
    a0, m0, e0 = rig.head[b0], rig.head[b1], rig.tail[b1]
    leg = [[i(b + s) for b in ('thigh_', 'calf_', 'foot_')] for s in 'lr']
    F = len(c.t) - 1 if c.loop else len(c.t)

    def clear(p, J, home):
        """Points moved out of the legs, sideways only."""
        x = [np.stack([np.interp(p[:, 2], L[::-1, 2], w) for w in (L[::-1, 0], L[::-1, 1], thick[::-1])], -1) for L in J]      # both legs at that height
        o, e = x[0][:, :2], x[1][:, :2] - x[0][:, :2]
        t = np.clip(((p[:, :2] - o) * e).sum(-1) / np.maximum((e * e).sum(-1), 1e-9), 0, 1)[:, None]
        r = x[0][:, 2:] * (1 - t) + x[1][:, 2:] * t; d = p[:, :2] - o - t * e
        return p[:, :2] + home * np.maximum(-(d * home).sum(-1, keepdims=True) + np.sqrt(np.maximum(r * r - (d * d).sum(-1, keepdims=True) + (d * home).sum(-1, keepdims=True) ** 2, 0)), 0) * (np.linalg.norm(d, axis=-1, keepdims=True) < r)

    def hang_(f, off):
        """Two offsets in plan per chain -> joints below the waist, the cloth keeps its length."""
        a = (a0 - rig.head[pel]) @ c.G[f, pel].T + c.P[f, pel]
        home = unit(((a0 - a0.mean(0)) @ c.G[f, pel].T)[:, :2]); p, out = a, []
        for r, q in zip((m0 - a0, e0 - m0), off):
            l = np.linalg.norm(r, axis=1, keepdims=True)
            for _ in range(3):
                h = np.linalg.norm(q, axis=1, keepdims=True); q = q * np.minimum(1, .9 * l / np.maximum(h, 1e-9))
                x = np.c_[p[:, :2] + q, p[:, 2:] - np.sqrt(l * l - (q * q).sum(1, keepdims=True))]
                q = clear(x, c.P[f, leg], home) - p[:, :2]
            h = np.linalg.norm(q, axis=1, keepdims=True); q = q * np.minimum(1, .9 * l / np.maximum(h, 1e-9))
            p = np.c_[p[:, :2] + q, p[:, 2:] - np.sqrt(l * l - (q * q).sum(1, keepdims=True))]; out.append((p, q))
        return a, out

    still = []
    for f in range(F):                                                                            # where it would hang if he stopped there
        G = c.G[f, pel]; y = math.degrees(math.atan2(G[1, 0], G[0, 0])); R = between(rot(z=y), G, .25)
        flat = [(r @ R.T)[:, :2] + [0, .06 * c.speed ** 1.2 * np.linalg.norm(r, axis=1).mean()] for r in (m0 - a0, e0 - m0)]
        still.append([q for _, q in hang_(f, flat)[1]])
    still, top = np.array(still), c.P[:F, pel, :2]                                                # frame, joint, chain, xy
    acc = (np.roll(top, -1, 0) - 2 * top + np.roll(top, 1, 0)) * FPS ** 2 if c.loop else np.pad(np.diff(top, 2, axis=0), ((1, 1), (0, 0))) * FPS ** 2
    w, dt = 2 * np.pi * swing, 1 / FPS / sub
    q, v, got = still[0].copy(), 0 * still[0], []
    for f in list(range(F)) * (4 if c.loop else 1):
        got.append(q.copy())
        for _ in range(sub):
            v = v + dt * (w * w * (still[f] - q) - 2 * damp * w * v - np.clip(acc[f], -12, 12) * .5); q = q + dt * v
    got = got[-F:] + ([got[-F]] if c.loop else [])
    for f, q in enumerate(got):
        a, ((m, _), (e, _)) = hang_(f, q)
        for k in range(n):
            R = c.G[f, pel]
            for b, x, y, r0 in ((b0[k], a[k], m[k], m0[k] - a0[k]), (b1[k], m[k], e[k], e0[k] - m0[k])):
                u, z = unit(R @ r0), unit(y - x)
                R = turn(np.cross(u, z), np.degrees(np.arccos(np.clip(u @ z, -1, 1)))) @ R if u @ z < 1 - 1e-9 else R
                c.G[f, b], c.P[f, b] = R, x
    return c


# ── Export ───────────────────────────────────────────────────────────────────

def export(name, parts, mats, rig=None, clips={}, quality=(86, 90, 82)):
    """-> assets/char/<name>.glb, written by hand: smaller than Blender's, and no surprises in the axes.
    parts  {mesh name: Geo}, with 'uv', with 'w' (n, bones) if there is a rig, and 'm_x' for every morph x. Geo.mat indexes mats.
    mats   [(name, images)]: Paint.images(), or the same dict again for a second material on the same sheet.
    clips  {name: clip(...)}. Every bone is a node with no rest rotation; a walking clip carries extras.speed. clip.size = {bone: scale} for all of it."""
    import io, struct
    from PIL import Image
    from scipy.spatial.transform import Rotation
    J = dict(asset=dict(version='2.0', generator='tools/body.py'), scene=0, scenes=[dict(nodes=[])], nodes=[], meshes=[], materials=[], accessors=[], bufferViews=[],
             textures=[], images=[], samplers=[{}], extensionsUsed=['EXT_texture_webp'], extensionsRequired=['EXT_texture_webp'])
    blob, seen = bytearray(), {}
    yup = lambda a: np.stack([a[..., 0], a[..., 2], -a[..., 1]], -1)

    def view(b, **kw):
        blob.extend(b'\0' * (-len(blob) % 4))
        J['bufferViews'].append(dict(buffer=0, byteOffset=len(blob), byteLength=len(b), **kw)); blob.extend(b)
        return len(J['bufferViews']) - 1

    def acc(a, kind, dtype='<f4', target=None, box=False):
        """Equal arrays are stored once."""
        a = np.asarray(a)
        b = (a if dtype[1] == 'f' or kind == 'SCALAR' or dtype == '|u1' and a.dtype.kind in 'iu' else np.round(a * np.iinfo(dtype).max)).astype(dtype).tobytes()
        if (k := (b, kind)) not in seen:
            d = dict(bufferView=view(b, **({'target': target} if target else {})), componentType={'<f4': 5126, '<u2': 5123, '<i2': 5122, '|u1': 5121}[dtype], count=len(a), type=kind)
            if a.dtype.kind == 'f' and dtype[1] != 'f':
                d['normalized'] = True
            if box:
                f = a.astype('<f4').reshape(len(a), -1); d.update(min=f.min(0).tolist(), max=f.max(0).tolist())
            J['accessors'].append(d); seen[k] = len(J['accessors']) - 1
        return seen[k]

    sheets = {}
    for mn, im in mats:
        if id(im) not in sheets:
            for (k, a), q in zip(im.items(), (*quality, quality[0])):
                f = io.BytesIO(); Image.fromarray(a).save(f, 'WEBP', quality=q, method=6)
                J['images'].append(dict(bufferView=view(f.getvalue()), mimeType='image/webp'))
                J['textures'].append(dict(sampler=0, extensions=dict(EXT_texture_webp=dict(source=len(J['images']) - 1))))
            sheets[id(im)] = len(J['textures']) - len(im)
        s = sheets[id(im)]
        J['materials'].append(dict(name=mn, doubleSided=True, normalTexture=dict(index=s + 1),
                                   pbrMetallicRoughness=dict(baseColorTexture=dict(index=s), metallicRoughnessTexture=dict(index=s + 2), metallicFactor=0), **(dict(emissiveTexture=dict(index=s + 3), emissiveFactor=[1, 1, 1]) if 'e' in im else {})))
    if rig:
        kids = [[j for j, p in enumerate(rig.parent) if p == i] for i in range(len(rig.names))]
        off = yup(np.array([h - (rig.head[p] if p >= 0 else 0) for h, p in zip(rig.head, rig.parent)]))
        for n, o, k in zip(rig.names, off, kids):
            J['nodes'].append(dict(name=n, translation=np.round(o, 5).tolist(), **({'children': k} if k else {})))
        J['scenes'][0]['nodes'] = [i for i, p in enumerate(rig.parent) if p < 0]
        ibm = np.repeat(np.eye(4)[None], len(rig.names), 0); ibm[:, 3, :3] = -yup(rig.head)
        J['skins'] = [dict(joints=list(range(len(rig.names))), inverseBindMatrices=acc(ibm.reshape(-1, 16), 'MAT4'))]
    tris, face = 0, None
    for pn, g in parts.items():
        t, m = g.tris(), np.r_[g.mat, g.mat[g.f[:, 3] != g.f[:, 2]]]
        q = g.f[:, 3] != g.f[:, 2]
        uv = np.concatenate([g.uv['uv'][:, [0, 1, 2]], g.uv['uv'][q][:, [0, 2, 3]]])
        N, mo = g.normals(), sorted(k for k in g.pt if k.startswith('m_'))
        prims = []
        for k in np.unique(m):
            f, u = t[m == k], uv[m == k]
            key, one, inv = np.unique(np.c_[f.ravel(), np.round(u.reshape(-1, 2) * 65535)].astype(int), axis=0, return_index=True, return_inverse=True)
            i = key[:, 0]; tris += len(f)
            a = dict(POSITION=acc(yup(g.v[i]), 'VEC3', target=34962, box=True), NORMAL=acc(yup(N[i]), 'VEC3', target=34962), TEXCOORD_0=acc(np.c_[key[:, 1], 65535 - key[:, 2]] / 65535, 'VEC2', '<u2', 34962))
            if rig:
                w = np.c_[g.pt['w'][i], np.zeros((len(i), len(rig.names) - g.pt['w'].shape[1]))]; j = np.argsort(-w, 1)[:, :4]; w = np.take_along_axis(w, j, 1)
                w = np.round(w / w.sum(1, keepdims=True) * 255).astype(int); w[:, 0] += 255 - w.sum(1)
                a.update(JOINTS_0=acc(np.where(w > 0, j, 0), 'VEC4', '|u1', 34962), WEIGHTS_0=acc(w / 255, 'VEC4', '|u1', 34962))
            p = dict(attributes=a, indices=acc(inv.ravel(), 'SCALAR', '<u2', 34963), material=int(k))
            if mo:
                p['targets'] = [dict(POSITION=acc(yup(g.pt[x][i]), 'VEC3', target=34962, box=True), NORMAL=acc(yup((g.normals(g.v + g.pt[x]) - N)[i]), 'VEC3', target=34962)) for x in mo]
            prims.append(p)
        J['meshes'].append(dict(name=pn, primitives=prims, **(dict(extras=dict(targetNames=[x[2:] for x in mo]), weights=[0.] * len(mo)) if mo else {})))
        J['nodes'].append(dict(name=pn, mesh=len(J['meshes']) - 1, **(dict(skin=0) if rig else {})))
        J['scenes'][0]['nodes'].append(len(J['nodes']) - 1)
        if mo:
            face = len(J['nodes']) - 1, [x[2:] for x in mo]
    J['animations'] = []
    for cn, c in clips.items():
        up = np.array([rig.parent[i] for i in range(len(rig.names))])
        loc = np.where((up < 0)[None, :, None, None], c.G, np.swapaxes(c.G[:, up], -1, -2) @ c.G)
        A = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]])
        Q = Rotation.from_matrix((A @ loc @ A.T).reshape(-1, 3, 3)).as_quat().reshape(loc.shape[:2] + (4,))
        for f in range(1, len(Q)):
            Q[f] *= np.where((Q[f] * Q[f - 1]).sum(-1, keepdims=True) < 0, -1, 1)
        pel = rig.i('pelvis'); T = yup(c.P[:, pel] - rig.head[up[pel]])
        W = np.stack([c.w.get(x, np.zeros(len(T))) for x in face[1]], 1) if c.w else np.zeros((len(T), 1))
        X = np.concatenate([Q.reshape(len(Q), -1) / .0013, T / .0006, W / .01], 1)              # the least keys whose straight lines stay this close
        keep = [0]
        while keep[-1] < len(X) - 1:
            a = keep[-1]; b = a + 1
            while b + 1 < len(X) and b - a < 15:
                k = (np.arange(a + 1, b + 1) - a)[:, None] / (b + 1 - a)
                if np.abs(X[a] * (1 - k) + X[b + 1] * k - X[a + 1:b + 1]).max() > 1:
                    break
                b += 1
            keep.append(b)
        an = dict(name=cn, channels=[], samplers=[], **({'extras': dict(speed=c.speed)} if c.speed else {}))

        def track(node, path, v, kind, dtype='<f4'):
            k = [0] if np.abs(v - v[0]).max() < 1e-4 and path != 'translation' else keep              # the hips tell how long the clip is
            an['samplers'].append(dict(input=acc(c.t[k], 'SCALAR', box=True), output=acc(v[k] if path != 'weights' else v[k].ravel(), kind, dtype)))
            an['channels'].append(dict(sampler=len(an['samplers']) - 1, target=dict(node=node, path=path)))
        track(pel, 'translation', T, 'VEC3')
        for b in range(len(rig.names)):
            if np.abs(Q[:, b, :3]).max() > 1e-4:
                track(b, 'rotation', Q[:, b], 'VEC4', '<i2')
        for b, k in getattr(c, 'size', {}).items():
            track(rig.i(b), 'scale', np.full((len(T), 3), k), 'VEC3')
        if c.w:
            track(face[0], 'weights', W, 'SCALAR')
        J['animations'].append(an)
    J = {k: v for k, v in J.items() if v != []}
    J['buffers'] = [dict(byteLength=len(blob))]
    js = json.dumps(J, separators=(',', ':')).encode(); js += b' ' * (-len(js) % 4); blob.extend(b'\0' * (-len(blob) % 4))
    out = f'{ROOT}/assets/char/{name}.glb'
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, 'wb') as f:
        f.write(struct.pack('<4sII', b'glTF', 2, 28 + len(js) + len(blob)) + struct.pack('<I4s', len(js), b'JSON') + js + struct.pack('<I4s', len(blob), b'BIN\0') + blob)
    print(f'{name}.glb: {tris} tris, {len(clips)} clips, {os.path.getsize(out) / 1e3:.0f} kB (json {len(js) / 1e3:.0f})')


if __name__ == '__main__':                                        # the clip kit keeps its promises
    r = Person(macro()).rig
    c = clip(r, 1.2, {0: dict(reach_r=(-.2, -.4, 1.4, 1))}, loop=True, speed=1.2, **gait(1.2, 1.2))
    y = c.P[:, r.i('ball_l'), 1] - 1.2 * c.t
    assert np.ptp(y[5:12]) < .001, 'a planted foot slides'                 # flat on the floor; after that it rolls over the ball
    assert np.linalg.norm(c.P[:, r.i('middle_01_r')] - (-.2, -.4, 1.4), axis=1).max() < .003, 'the knuckle misses'
    assert np.abs(c.G[0] - c.G[-1]).max() < 1e-6 and np.abs(c.P[0] - c.P[-1]).max() < 1e-6, 'the loop has a seam'
    print('clips ok')
