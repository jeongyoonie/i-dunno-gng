"""City props, chapters 2-5. Contract: docs/assets.md. Z-up, fronts face -Y.
    python tools/props_city.py [contact_sheet.png]
The engine draws front faces only, so whatever can be seen from both sides is built with two."""
import re
from contextlib import contextmanager
from math import cos, copysign, pi, sin

import numpy as np

import kit
from mathutils import Euler
from kit import *

CITY = {}


def city(f):
    CITY[f.__name__.strip('_')] = f
    return f


# ── Shading ───────────────────────────────────────────────────────────────────────────────────────────────

def soft(o):
    """For bevelled things: each vertex takes the normal of the big face it belongs to. Rounder, and half the size."""
    me = o.data
    n = [Vector() for _ in me.vertices]
    for f in me.polygons:
        f.use_smooth = True
        for v in f.vertices:
            n[v] += f.normal * f.area
    me.normals_split_custom_set_from_vertices([v.normalized() for v in n])
    return o


def crisp(o, angle=.7):
    """For curved things: smooth along the curve, hard at the edges."""
    for f in o.data.polygons:
        f.use_smooth = True
    o.data.set_sharp_from_angle(angle=angle)
    return o


def box(p, size, loc=(0, 0, 0), mat='metal_paint', bevel=0, rot=(0, 0, 0)):
    o = kit.box(p, size, loc, mat, bevel, rot)
    return soft(o) if bevel else o


def cyl(*a, **k): return crisp(kit.cyl(*a, **k), 1.2)
def tube(*a, **k): return crisp(kit.tube(*a, **k), 1.2)
def lathe(*a, **k): return crisp(kit.lathe(*a, **k))


PLAIN = re.compile('(flat|gloss|metal|emit)_[0-9a-f]{6}$')
_uv, _ao = kit._box_uv, kit._ao


def _uvs(o):
    me, mw = o.data, o.matrix_world
    if 'screen' in me:
        return                                   # already 0-1
    _uv(o)
    uv = me.uv_layers[0].data
    plain = [PLAIN.match(m.name) for m in me.materials]
    for f in me.polygons:
        if plain[f.material_index]:              # nothing is mapped on these, so leave out the seams: a third fewer vertices
            for i in f.loop_indices:
                c = mw @ me.vertices[me.loops[i].vertex_index].co
                uv[i].uv = c.x + c.y, c.z


def _aos(objs):
    _ao(objs)
    for o in objs:
        top = o
        while top.parent:
            top = top.parent
        if 'screen' in o.data:
            for c in o.data.color_attributes['COLOR_0'].data:
                c.color = 1, 1, 1, 1
        elif 'dirt' in top:                      # road dirt, thickest at the ground
            h, k = top['dirt']
            for l, c in zip(o.data.loops, o.data.color_attributes['COLOR_0'].data):
                a = c.color[0] * (1 - k * max(0, 1 - (o.matrix_world @ o.data.vertices[l.vertex_index].co).z / h))
                c.color = a, a * .97, a * .92, 1


kit._box_uv, kit._ao = _uvs, _aos


# ── Shapes ────────────────────────────────────────────────────────────────────────────────────────────────

def adopt(p, bm, mats, smooth=False):
    o = kit.mesh(p, bm, mat=mats[0], smooth=smooth)
    for m in mats[1:]:
        o.data.materials.append(material(m))
    return o


def skin(p, rows, mat, sharp=.6, ring=False, inside=None, flip=False):
    """A sheet through rows of points, looking away from `inside`. mat: a name, or f(row, col) -> name, or None for a hole."""
    bm, mats, n = bmesh.new(), [], len(rows[0])
    vs = [[bm.verts.new(c) for c in r] for r in rows]
    for i in range(len(rows) - 1):
        for j in range(n if ring else n - 1):
            m = mat(i, j) if callable(mat) else mat
            if m:
                f = bm.faces.new((vs[i][j], vs[i][(j + 1) % n], vs[i + 1][(j + 1) % n], vs[i + 1][j]))
                if m not in mats:
                    mats.append(m)
                f.material_index = mats.index(m)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    return crisp(adopt(p, face_out(bm, inside, flip), mats), sharp)


def face_out(bm, inside=None, flip=False):
    bm.normal_update()
    c = Vector(inside) if inside else sum((v.co for v in bm.verts), Vector()) / len(bm.verts)
    if (sum((f.calc_center_median() - c).dot(f.normal) * f.calc_area() for f in bm.faces) < 0) != flip:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    return bm


def sweep(p, path, profile, mat, ring=False, **k):
    """profile [(out, z)] carried along a path [(x, y)] on the ground: bumpers, fascias, trays."""
    P, n = [Vector((x, y, 0)) for x, y in path], len(path)
    out = []
    for i in range(n):
        a, b = (P[i - 1], P[(i + 1) % n]) if ring else (P[max(i - 1, 0)], P[min(i + 1, n - 1)])
        out.append((b - a).cross((0, 0, 1)).normalized())
    return skin(p, [[P[i] + out[i] * o + Vector((0, 0, z)) for i in range(n)] for o, z in profile], mat, ring=ring, **k)


def plate(p, outline, d, loc=(0, 0, 0), mat='metal_paint', rot=(0, 0, 0), bevel=0):
    """A shape cut from sheet: outline in (x, z), d thick along y."""
    bm = bmesh.new()
    a, b = [[bm.verts.new((x, y, z)) for x, z in outline] for y in (-d / 2, d / 2)]
    bm.faces.new(a); bm.faces.new(b[::-1])
    for i in range(len(a)):
        bm.faces.new((a[i - 1], b[i - 1], b[i], a[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = kit.mesh(p, bm, loc, mat, rot, bevel=bevel)
    return soft(o) if bevel else o


def frame(p, o, h, d, loc=(0, 0, 0), mat='metal_paint', rot=(0, 0, 0)):
    """A panel o = (x0, z0, x1, z1) with a hole h, d thick along y. A hole that reaches the bottom has no sill."""
    bm = bmesh.new()
    cs = [(0, 1), (2, 1), (2, 3), (0, 3)]
    v = {(k, y): [bm.verts.new((r[a], y, r[b])) for a, b in cs] for k, r in (('o', o), ('h', h)) for y in (-d / 2, d / 2)}
    f, b = -d / 2, d / 2
    for i in range(1 if o[1] == h[1] else 0, 4):
        j = (i + 1) % 4
        for q in ((v['o', f], i, j, v['h', f]), (v['o', b], j, i, v['h', b])):
            bm.faces.new((q[0][q[1]], q[0][q[2]], q[3][q[2]], q[3][q[1]]))
        bm.faces.new((v['o', b][i], v['o', b][j], v['o', f][j], v['o', f][i]))
        bm.faces.new((v['h', f][i], v['h', f][j], v['h', b][j], v['h', b][i]))
    return kit.mesh(p, bm, loc, mat, rot)


def poly(p, pts, mat, both=False, inside=None):
    """One flat face, wound so that it looks at you when its points run anticlockwise."""
    bm = bmesh.new()
    bm.faces.new([bm.verts.new(c) for c in pts])
    if both:
        bm.faces.new([bm.verts.new(c) for c in reversed(pts)])
    return kit.mesh(p, face_out(bm, inside) if inside else bm, mat=mat)


def card(p, w, h, loc, mat, rot=(0, 0, 0), both=False):
    """A sheet of paper, a pane, a label: w by h, facing -Y."""
    o = poly(p, [(-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2)], mat, both)
    o.location, o.rotation_euler = loc, rot
    return o


def rods(p, paths, r, mat, seg=4, square=False):
    """Bars, wires, pipes, twigs, open ended: the ends are always buried in something. r: a radius, or (start, end)."""
    bm = bmesh.new()
    r0, r1 = r if isinstance(r, tuple) else (r, r)
    for pts in paths:
        P, u, old = [Vector(q) for q in pts], None, None
        for i, c in enumerate(P):
            d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
            u = u or d.cross((0, 0, 1) if abs(d.z) < .9 else (0, 1, 0))
            u = (u - d * u.dot(d)).normalized()
            w, k = d.cross(u), r0 + (r1 - r0) * i / (len(P) - 1)
            new = [bm.verts.new(c + (u * cos(t) + w * sin(t)) * k) for t in (2 * pi * (j + .5) / seg for j in range(seg))]
            if old:
                for j in range(seg):
                    bm.faces.new((old[j], old[(j + 1) % seg], new[(j + 1) % seg], new[j]))
            old = new
    return kit.mesh(p, bm, mat=mat, smooth=not square)


def studs(p, at, w, h, mat, d=.006, k=.8):
    """Keys, buttons, vents, small doors: raised blocks on the XZ plane facing -Y, eight vertices each. k: size of the top."""
    bm = bmesh.new()
    for x, y, z in at:
        a, b = [[bm.verts.new((x + sx * w / 2 * q, y - e, z + sz * h / 2 * q)) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for q, e in ((1, 0), (k, d))]
        bm.faces.new(b)
        for i in range(4):
            bm.faces.new((a[i - 1], a[i], b[i], b[i - 1]))
    return soft(kit.mesh(p, bm, mat=mat))


def dent(o, at, r, push):
    """Somebody kicked it."""
    for v in o.data.vertices:
        v.co += Vector(push) * math.exp(-((v.co - Vector(at)).length / r) ** 2)
    return o


def chain(p, pts, mat='metal_4a4038', link=.075):
    """Diamonds, every other one turned a quarter: at any distance that is a chain."""
    P, bm = [Vector(q) for q in pts], bmesh.new()
    at = np.cumsum([0] + [(b - a).length for a, b in zip(P, P[1:])])
    n = max(2, round(at[-1] / link))
    q = [Vector([np.interp(at[-1] * i / n, at, [c[k] for c in P]) for k in range(3)]) for i in range(n + 1)]
    for i, (a, b) in enumerate(zip(q, q[1:])):
        d = b - a
        u = d.cross((0, 0, 1) if abs(d.normalized().z) < .9 else (0, 1, 0)).normalized()
        w = d.cross(u).normalized()
        u, w = (u * .017, w * .006) if i % 2 else (u * .006, w * .017)
        c = (a + b) / 2
        lo, hi = bm.verts.new(a - d * .14), bm.verts.new(b + d * .14)
        r = [bm.verts.new(c + e) for e in (u, w, -u, -w)]
        for k in range(4):
            bm.faces.new((lo, r[(k + 1) % 4], r[k])); bm.faces.new((hi, r[k], r[(k + 1) % 4]))
    return kit.mesh(p, bm, mat=mat, smooth=True)


def curve(pts, n=4):
    """Catmull-Rom through the points: cables, cords, bent pipe."""
    P = [Vector(q) for q in pts]
    P = [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]
    out = []
    for a, b, c, d in zip(P, P[1:], P[2:], P[3:]):
        for t in (k / n for k in range(n)):
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - 3 * c + d - a) * t ** 3))
    return out + [P[-2]]


def taper(o, pts, radii, seg):
    """Scales each ring of a tube made with r=1."""
    for i, (c, r) in enumerate(zip(pts, radii)):
        for v in o.data.vertices[i * seg:(i + 1) * seg]:
            v.co = Vector(c) + (v.co - Vector(c)) * r
    o.data.update()
    return o


def spike(p, pts, radii, mat, seg=6):
    """A tube that changes thickness along its length."""
    return taper(kit.tube(p, pts, 1, mat, seg), pts, radii, seg)


def thick(o, t, inner):
    """Gives a sheet a back: t thick, the far side in another material."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    n0 = len(bm.faces)
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=t)
    o.data.materials.append(material(inner))
    bm.faces.ensure_lookup_table()
    for f in bm.faces[n0:]:
        f.material_index = len(o.data.materials) - 1
    bm.to_mesh(o.data); bm.free()
    return crisp(o)


def screen(p, name, w, h, loc, rot=(0, 0, 0), mat='emit_101418'):
    """A live picture: child node, one quad facing -Y, UV 0-1."""
    q = part(p, name, loc, rot)
    o = card(q, w, h, (0, 0, 0), mat)
    uv = o.data.uv_layers.new(name='UVMap').data
    for i, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv[i].uv = c
    o.data['screen'] = 1
    return q


@contextmanager
def moved(p, loc=(0, 0, 0), rot=(0, 0, 0), about=(0, 0, 0)):
    """Whatever is added to p inside the block is turned about a point, then shifted, as one piece."""
    old = set(p.children)
    yield
    m = Matrix.Translation(Vector(loc) + Vector(about)) @ Euler(rot).to_matrix().to_4x4() @ Matrix.Translation(-Vector(about))
    for o in p.children:
        if o not in old:
            o.matrix_basis = m @ o.matrix_basis


# ── Vehicles ──────────────────────────────────────────────────────────────────────────────────────────────
# s = metres back from the front bumper. The driver sits on the right, which is -X.

GLASS, BLACK, TYRE, TRIM = 'gloss_0a0c0e', 'flat_0b0b0c', 'flat_161615', 'flat_1d1d1e'


def wheel(p, x, y, r=.285, w=.17, flat=1., hub='metal_6b6a64', cap='metal_6b6a64'):
    """flat: how far the tyre has gone down, in units of 6 cm."""
    s, N, zc = copysign(1, x), 13, r - .06 * flat
    prof = [(-.5, .9, TYRE), (-.36, 1, TYRE), (.36, 1, TYRE), (.5, .92, TYRE), (.45, .69, hub), (.33, .62, BLACK), (.2, .5, cap), (.32, .26, cap), (.34, 0, cap)]

    def at(o, k, t):
        z = zc + r * k * sin(t)
        bulge = flat * .045 * max(0, 1 - z / .1) * (k > .7)       # let down, the walls spread where they meet the ground
        return x + s * (o * w + copysign(bulge, o)), y + r * k * cos(t), max(z, .002)
    skin(p, [[at(o, k, 2 * pi * i / N) for i in range(N)] for o, k, _ in prof], lambda i, j: prof[i][2], ring=True, sharp=.9)


def pane(p, quads, rim, trim, glass=GLASS, deep=.014, inside=(0, 0, .9)):
    """A window of one or more quads. The rim slopes in to the glass, so the pillars catch the light."""
    bm = bmesh.new()
    for q in quads:
        bm.faces.new([bm.verts.new(c) for c in q])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    face_out(bm, inside)
    for f in bmesh.ops.inset_region(bm, faces=bm.faces[:], thickness=rim, depth=-deep, use_even_offset=True, use_boundary=True)['faces']:
        f.material_index = 1
    return crisp(adopt(p, bm, [glass, trim]), .5)


def bow(c, y, dz):
    """Five points across the car through the corner c and its mirror image, bowed to y and up by dz in the middle."""
    return [(q * c[0], y + (c[1] - y) * q * q, c[2] + dz * (1 - q * q)) for q in (-1, -.8, 0, .8, 1)]


class Coach:
    """A car body from its side view.
    belt [(s, height of the shoulder)] · plan [(s, share of the full width)] · screen (foot, head) and hatch (head, foot): s of the glass on the centre line
    bays: pillars front to back, (s_foot, s_head, z_head, what follows: 'glass', 'paint' or '') · low: heights of sill, sill top, rubbing strip
    doors: how many bays are doors · side(s, row): a material instead of paint, or None · ajar [(side, bay, angle)]: these stand open."""
    crown, arch, zc, low, roof, rise, pillar = .035, .33, .25, (.19, .30, .44, .50), .72, .045, .04
    strip, grille, lamp, tail, hatch, doors, ajar, cuts, inner = BLACK, BLACK, 'gloss_a9aca4', 'gloss_4f1614', None, 1, (), (), 'flat_242425'
    side = staticmethod(lambda s, r: None)

    def __init__(self, p, **k):
        self.p = p
        self.__dict__.update(k)
        self.w, self.y0, self.s0, self.s1 = self.W / 2, -self.L / 2, self.belt[0][0], self.belt[-1][0]
        self.foot = [(self.width(s) * .87, self.y0 + s, self.at(self.belt, s) + .004) for s, *_ in self.bays]
        self.head = [(self.w * self.roof, self.y0 + s, z) for _, s, z, _ in self.bays]
        self.shell(); self.cabin()

    def at(self, t, s): return float(np.interp(s, *zip(*t)))
    def width(self, s): return self.at(self.plan, s) * self.w
    def over(self, s): return any(abs(s - a) < self.arch - 1e-6 for a in self.axles)
    def glazed(self, s): return self.screen[0] < s < (self.hatch[1] if self.hatch else 99)

    def section(self, s):
        """Fifteen points across the body, sill to sill over the top."""
        b, k, end = self.at(self.belt, s), self.width(s), (s == self.s1) - (s == self.s0)
        up = max([0] + [self.zc + (self.arch ** 2 - (s - a) ** 2) ** .5 for a in self.axles if abs(s - a) < self.arch - 1e-6])
        z = [max(h, up and up + e) for h, e in zip((*self.low[:2], min(self.low[2], b - .24), min(self.low[3], b - .20), b - .07, b), (0, .022, .05, .08, .1, .13))]
        half = [(k * q + (.01 if up and i < 4 else 0), h) for i, (q, h) in enumerate(zip((.93, .97, 1, 1, .985, .945), z))]
        half += [(k * .85, b + .006), (0, b + .006)] if self.glazed(s) else [(k * .6, b + self.crown * .8), (0, b + self.crown)]
        nose = .06 * max(0, 1 - (s - self.s0) / .5) - (.04 * max(0, 1 - (self.s1 - s) / .4) if self.hatch else 0)
        half = [(x, self.y0 + s + end * min(.03, .1 * (b - h)) - (nose * (1 - (x / k / .945) ** 2) if i > 5 else 0), h) for i, (x, h) in enumerate(half)]
        return [(-x, y, h) for x, y, h in half] + half[-2::-1]

    def shell(self):
        p, y0 = self.p, self.y0
        seams = [b[0] for b in self.bays[:self.doors + 1]]
        cut = {self.s0, self.s0 + .09, self.s0 + .3, self.s1, self.screen[0], self.screen[0] + .012, *self.cuts} | {s for t in (self.belt, self.plan) for s, _ in t}
        cut |= {s + e for s in seams for e in (0, .014)} | {a + self.arch * cos(pi * k / 8) for a in self.axles for k in range(9)}
        if self.hatch:
            cut |= {self.hatch[1], self.hatch[1] - .012, self.s1 - .09}
        cut = sorted(s for s in cut if self.s0 <= s <= self.s1)
        cut = [a for a, b in zip(cut, cut[1:] + [99]) if b - a > .005]
        self.rows = rows = [self.section(s) for s in cut]
        mid = [(a + b) / 2 for a, b in zip(cut, cut[1:])]

        def body(i, j):
            s, r = mid[i], min(j, 13 - j)
            if r > 4:
                return None if r == 6 and self.glazed(s) else self.paint
            if r and any(0 < s - e < .014 for e in seams):
                return BLACK
            if r == 0 and self.over(s):
                return BLACK
            if r == 3 and s < self.s0 + .09:
                return 'gloss_7d4a22'
            if r == 3 and self.hatch and s > self.s1 - .09:
                return self.tail
            return self.side(s, r) or (self.dirt if r < 2 else self.strip if r == 2 and not self.over(s) else self.paint)

        def leaf(i, j, d):
            sx, bay, _ = d
            return (j > 6) == (sx > 0) and 0 < min(j, 13 - j) < 5 and self.bays[bay][0] + .013 < mid[i] < self.bays[bay + 1][0]
        core = (0, 0, .6)
        skin(p, rows, lambda i, j: None if any(leaf(i, j, d) for d in self.ajar) else body(i, j), inside=core, sharp=.5)
        for d in self.ajar:
            with self.swung(d):
                thick(skin(p, rows, lambda i, j: body(i, j) if leaf(i, j, d) else None, inside=core, sharp=.5), .05, self.inner)
        under = [[(x, y0 + s, self.low[0] + .01) for x in (-self.w * .8, self.w * .8)] for s in (self.s0 + .05, self.s1 - .02)]
        skin(p, under, BLACK, inside=(0, 0, 9))
        for a in self.axles:
            arc = [(a + self.arch * cos(pi * k / 8), self.low[0] if k in (0, 8) else self.zc + self.arch * sin(pi * k / 8)) for k in range(9)]
            for x in (-1, 1):
                skin(p, [[(x * self.width(s) * .935, y0 + s, z), (x * (self.w - .27), y0 + s, z), (x * (self.w - .27), y0 + a, self.low[0])] for s, z in arc], BLACK, inside=(x * self.w, y0 + a, .3), flip=True)
        self.end(rows[0], self.lamp, self.grille)
        if self.hatch:
            self.end(rows[-1], self.tail, self.paint)

    def end(self, sec, lens, middle):
        """The flat of the nose or the tail, down to the bumper."""
        top = sec[5:10]
        rows = [top] + [[(sec[j][0] * q, y + sec[j][1] - top[0][1], sec[j][2]) for q, (_, y, _) in zip((1, .635, 0, -.635, -1), top)] for j in (4, 3, 2)]
        skin(self.p, rows, lambda i, j: self.paint if i == 0 else BLACK if i == 2 else lens if j in (0, 3) else middle, inside=(0, 0, .6))

    def cabin(self):
        p, y0, foot, head = self.p, self.y0, self.foot, self.head
        feet, brow = bow(foot[0], y0 + self.screen[0], self.crown), bow(head[0], y0 + self.screen[1], self.rise)
        back = bow(head[-1], y0 + self.hatch[0], self.rise) if self.hatch else bow(head[-1], head[-1][1], self.rise)
        roof = [brow] + [bow(h, h[1], self.rise) for h in head[1:-1]] + [back]
        quads = lambda a, b: [[a[i], a[i + 1], b[i + 1], b[i]] for i in range(len(a) - 1)]
        pane(p, quads(feet, brow), self.pillar, self.paint)
        skin(p, roof, self.paint, inside=(0, 0, .5))
        gaps = [(feet, self.screen[0], BLACK)]
        if self.hatch:
            tail = bow(foot[-1], y0 + self.hatch[1], .03)
            pane(p, quads(tail, back), self.pillar + .01, self.paint)
            gaps.append((tail, self.hatch[1], self.paint))
        for line, s, m in gaps:                                           # between the straight edge of the bonnet and the bowed glass
            e = self.section(s)
            skin(p, [line, [(copysign(self.width(s) * .85, e[5][0]), e[5][1], e[5][2] + .006), *e[6:9], (copysign(self.width(s) * .85, e[9][0]), e[9][1], e[9][2] + .006)]], m, inside=(0, 0, 0))
        for i, (_, _, _, kind) in enumerate(self.bays[:-1]):
            for sx in (-1, 1):
                q = [(sx * x, y, z) for x, y, z in (foot[i], foot[i + 1], head[i + 1], head[i])]
                if kind == 'paint':
                    poly(p, q, self.paint, inside=(0, 0, .9))
                    continue
                d = next((d for d in self.ajar if d[:2] == (sx, i)), None)
                if d:
                    with self.swung(d):
                        thick(pane(p, [q], self.pillar, self.paint), .025, self.inner)
                else:
                    pane(p, [q], self.pillar, self.paint)

    def swung(self, d):
        return moved(self.p, rot=(0, 0, -d[0] * d[2]), about=(d[0] * self.w * .97, self.y0 + self.bays[d[1]][0], 0))

    def bumper(self, rear=False, mat=BLACK, prof=((0, .19), (.012, .30), (.05, .315), (.056, .46), (0, .50)), wrap=.35, plate_='flat_9c9a8c'):
        e, s0 = self.rows[-1 if rear else 0], self.s1 if rear else self.s0
        ss = [s0 + (-1 if rear else 1) * d for d in (wrap, .2, .08)]
        a, b = [[(sx * self.width(s), self.y0 + s) for s in ss] for sx in (-1, 1)]
        k, (_, yc, _), (_, ym, _) = self.width(s0), e[6], e[7]
        face = [(-k, self.y0 + s0), (-k * .635, yc), (0, ym), (k * .635, yc), (k, self.y0 + s0)]
        path = a + face + b[::-1]
        sweep(self.p, path[::-1] if rear else path, [(o + .02, z) for o, z in prof], mat)
        if plate_:
            z, y = (prof[-2][1] + prof[-3][1]) / 2, ym + (prof[-2][0] + .034) * (1 if rear else -1)
            box(self.p, (.5, .012, .11), (.012, y, z), plate_)


    def trim(self, handles=(), slats=3, mirror=True):
        """Mirrors, wipers, handles, grille: the small dark things that make it a car and not a bar of soap."""
        p, y0, (x, y, z), nose = self.p, self.y0, self.foot[0], self.rows[0]
        if mirror:
            for sx in (-1, 1):
                box(p, (.17, .07, .11), (sx * (x + .13), y + .09, z + .075), BLACK, .02, rot=(.1, 0, sx * .2))
        a, b = Vector((0, y0 + self.screen[0], self.at(self.belt, self.screen[0]) + self.crown)), Vector((0, y0 + self.screen[1], self.head[0][2] + self.rise))
        for x0, x1 in ((-.52, -.1), (.02, .44)):
            rods(p, [(a.lerp(b, .02) + Vector((x1, .02, .008)), a.lerp(b, .16) + Vector((x0, .02, .008)))], .008, BLACK, 4)
        for s in handles:
            for sx in (-1, 1):
                box(p, (.03, .15, .028), (sx * self.width(s) * .99, y0 + s, self.at(self.belt, s) - .095), BLACK)
        lo, hi = nose[3], nose[4]
        for i in range(slats):
            z = lo[2] + (hi[2] - lo[2]) * (i + .6) / slats
            box(p, (self.width(self.s0) * 1.15, .03, .012), (0, nose[7][1] - .012, z), 'flat_3a3a3a')


def seat(p, x, y, z, w=.48, mat='fabric_dark', lean=-.22):
    box(p, (w, .5, .15), (x, y, z), mat, .035, rot=(.08, 0, 0))
    with moved(p, rot=(lean, 0, 0), about=(x, y + .24, z)):
        box(p, (w * .96, .12, .58), (x, y + .27, z + .32), mat, .035)
        box(p, (w * .55, .08, .15), (x, y + .27, z + .70), mat, .03)


def helm(p, x, y, z, r=.19, lean=.5):
    """Steering wheel, column and binnacle."""
    ring = [(r * cos(t), 0, r * sin(t)) for t in (2 * pi * k / 11 for k in range(12))]
    with moved(p, loc=(x, y, z), rot=(-lean, 0, 0)):
        tube(p, ring, .014, BLACK, 4)
        box(p, (.13, .03, .1), (0, .01, -.01), BLACK, .012)
        rods(p, [((-r, 0, 0), (r, 0, 0)), ((0, 0, 0), (0, 0, -r)), ((0, 0, 0), (0, -.35, 0))], .015, BLACK, 4)


def tub(p, x, y0, y1, z0, z1, mat=TRIM):
    """The inside of a cabin: floor and four low walls, facing in."""
    ring = [(-x, y0), (x, y0), (x, y1), (-x, y1)]
    skin(p, [[(a, b, z1) for a, b in ring], [(a, b, z0) for a, b in ring], [(0, (y0 + y1) / 2, z0)] * 4], mat, ring=True, flip=True, inside=(0, (y0 + y1) / 2, (z0 + z1) / 2))


def check(a, b, w, blue='gloss_1b3a6b', rows=(2, 3)):
    """Two rows of blue squares from s = a to b, nobody's livery."""
    return lambda s, r: blue if r in rows and a < s < b and (int((s - a) / w) + r) % 2 else None


@city
def car_a(p):
    p['dirt'] = .9, .5
    with moved(p, rot=(-.006, .012, 0)):
        c = Coach(p, L=3.9, W=1.64, paint='gloss_4a211c', dirt='flat_2e221b', axles=(.78, 3.22), screen=(1.0, 1.58), hatch=(3.36, 3.72),
                  belt=[(.07, .73), (.35, .785), (1.0, .875), (3.4, .925), (3.84, .90)], plan=[(.07, .87), (.16, .94), (.42, .985), (.8, 1), (3.1, 1), (3.55, .97), (3.76, .93), (3.84, .88)],
                  bays=[(1.1, 1.66, 1.315, 'glass'), (2.28, 2.32, 1.345, 'glass'), (2.98, 2.90, 1.335, 'paint'), (3.66, 3.30, 1.305, '')])
        c.bumper(); c.bumper(rear=True); c.trim(handles=(2.1,))
    for x, s, f in ((-.73, .78, 1.3), (.73, .78, .9), (-.73, 3.22, 1), (.73, 3.22, 1.4)):
        wheel(p, x, s - 1.95, flat=f, cap='metal_6b6a64' if s > 1 or x > 0 else BLACK)


@city
def car_b(p):
    p['dirt'] = 1, .55
    with moved(p, rot=(.008, -.014, 0)):
        c = Coach(p, L=4.35, W=1.68, paint='gloss_77786a', dirt='flat_3b352a', axles=(.84, 3.42), screen=(1.08, 1.68), hatch=(4.0, 4.16), doors=2, roof=.74,
                  belt=[(.07, .75), (.35, .81), (1.08, .90), (3.9, .945), (4.28, .93)], plan=[(.07, .88), (.16, .95), (.42, .99), (.85, 1), (3.6, 1), (4.1, .975), (4.2, .95), (4.28, .9)],
                  bays=[(1.18, 1.76, 1.35, 'glass'), (2.12, 2.16, 1.38, 'glass'), (3.0, 2.98, 1.385, 'glass'), (4.10, 3.94, 1.35, '')])
        c.bumper(); c.bumper(rear=True); c.trim(handles=(1.98, 2.85))
        for y in (.3, 1.25):
            rods(p, [((-.6, y, 1.47), (.6, y, 1.47))], .016, 'metal_5a5a58')
        rods(p, [((x, y, 1.36), (x, y, 1.47)) for x in (-.56, .56) for y in (.3, 1.25)], .014, BLACK, 4)
    for x, s, f in ((-.75, .84, 1.1), (.75, .84, 1.4), (.75, 3.42, 1)):
        wheel(p, x, s - 2.175, flat=f)
    y = 3.42 - 2.175                                                       # the fourth wheel went first
    cyl(p, .13, .1, (-.68, y, .27), 'metal_rust', rot=(0, pi / 2, 0), seg=10)
    for i, a in enumerate((.1, -.25, .3)):
        box(p, (.215, .1, .065), (-.62, y - .33, .034 + i * .066), 'brick', .006, rot=(0, 0, a))


@city
def patrol_car(p):
    p['dirt'] = .6, .3
    white = 'gloss_a9adb0'
    c = Coach(p, L=4.3, W=1.76, paint=white, dirt=white, strip=white, axles=(.86, 3.46), screen=(1.0, 1.82), hatch=(3.62, 4.0), doors=2, roof=.70, rise=.05, crown=.06, arch=.345, zc=.29,
              low=(.19, .30, .54, .72), cuts=[1.35 + .36 * i for i in range(6)], side=check(.45, 3.9, .36), ajar=[(-1, 0, 1.15)], pillar=.045,
              belt=[(.06, .74), (.3, .83), (1.0, .955), (3.4, 1.02), (4.22, .99)], plan=[(.06, .80), (.16, .90), (.42, .97), (.86, 1), (3.3, 1), (3.8, .965), (4.1, .92), (4.22, .84)],
              bays=[(1.14, 1.92, 1.385, 'glass'), (2.2, 2.28, 1.43, 'glass'), (3.12, 3.02, 1.415, 'paint'), (3.92, 3.54, 1.36, '')])
    prof = ((0, .19), (.02, .24), (.035, .42), (.03, .52), (0, .56))
    c.bumper(mat=white, prof=prof); c.bumper(rear=True, mat=white, prof=prof); c.trim(handles=(3.0,), slats=0)
    for x in (-.78, .78):
        for s in (.86, 3.46):
            wheel(p, x, s - 2.15, r=.31, w=.2, flat=0, hub='metal_5c5e60', cap='metal_5c5e60')
    tub(p, .82, -1.15, 1.35, .3, .93)
    for x in (-.37, .37):
        seat(p, x, .02, .46)
    box(p, (1.3, .5, .15), (0, .92, .46), 'fabric_dark', .03); box(p, (1.3, .12, .55), (0, 1.2, .76), 'fabric_dark', .03, rot=(-.25, 0, 0))
    box(p, (1.6, .42, .22), (0, -.82, .84), TRIM, .04, rot=(.12, 0, 0))
    helm(p, -.37, -.5, .86, r=.18, lean=.45)
    box(p, (.2, .16, .3), (0, -.42, .52), TRIM, .02)                       # radio stack; its handset is off the hook
    tube(p, curve([(.03, -.45, .62), (.12, -.38, .42), (-.05, -.28, .36), (-.2, -.2, .4)]), .006, BLACK, 4)
    box(p, (1.15, .24, .035), (0, -.02, 1.485), BLACK, .01)
    box(part(p, 'beacon', (0, -.02, 1.55)), (1.12, .2, .09), (0, 0, 0), 'emit_2a5bd0', .025)


@city
def ambulance(p):
    """6.0 x 2.1 x 2.5: just under a 2.6 m car-park ceiling. Cab doors: driver's (-X) wide, the other ajar. Both rear doors open."""
    p['dirt'] = .8, .4
    white, blue, wall, L = 'gloss_a4a69f', 'gloss_1b3a6b', 'flat_8f918a', 6.
    y = lambda s: s - L / 2
    c = Coach(p, L=L, W=1.98, paint=white, dirt=white, strip=white, axles=(.98,), screen=(.74, 1.42), doors=1, roof=.84, rise=.05, crown=.05, arch=.42, zc=.35, pillar=.05,
              low=(.30, .46, .80, .86), side=check(.3, 2.1, .36), ajar=[(-1, 0, 1.2), (1, 0, .55)],
              belt=[(.06, .97), (.3, 1.07), (.74, 1.22), (2.06, 1.27)], plan=[(.06, .84), (.16, .92), (.45, .98), (.9, 1), (2.06, 1)],
              bays=[(.98, 1.56, 1.98, 'glass'), (1.94, 1.92, 2.02, 'paint'), (2.06, 2.05, 2.02, '')])
    c.bumper(prof=((0, .30), (.02, .36), (.06, .40), (.065, .60), (0, .66)), wrap=.44); c.trim(slats=4)
    for x, s in ((-.86, .98), (.86, .98), (-.9, 4.6), (.9, 4.6)):
        wheel(p, x, y(s), r=.345, w=.22, flat=0, hub='metal_5c5e60', cap='metal_5c5e60')

    # the box
    s0, s1, n, ax, R = 2.04, 5.96, 11, 4.6, .43
    w = (s1 - s0) / n
    cut = sorted({s0, s0 + .09} | {s0 + w * i for i in range(1, n + 1)} | {ax + R * cos(pi * k / 8) for k in range(9)})
    up = lambda s: .36 + (R * R - (s - ax) ** 2) ** .5 if abs(s - ax) < R - 1e-6 else 0
    def ring(s):
        k, d = (.965, .07) if s == s0 else (1, 0)
        half = [(1.05 * k, max(.44, up(s))), (1.05 * k, .92), (1.05 * k, 1.2), (1.05 * k, 1.48), (1.05 * k, 2.4 - d), (.96 * k, 2.49 - d), (0, 2.51 - d)]
        return [(-x, y(s), z) for x, z in half] + [(x, y(s), z) for x, z in half[-2::-1]]
    rows, chk = [ring(s) for s in cut], check(s0, s1, w, rows=(1, 2))
    core = (0, y(4), 1.4)
    skin(p, rows, lambda i, j: chk((cut[i] + cut[i + 1]) / 2, min(j, 11 - j)) or white, inside=core, sharp=.4)
    poly(p, rows[0], white, inside=core)
    skin(p, [[(x, y(s), .46) for x in (-1, 1)] for s in (s0, ax - R, ax + R, s1)], lambda i, j: None if i == 1 else BLACK, inside=(0, 0, 9))
    for x in (-1, 1):
        arc = [(ax + R * cos(pi * k / 8), .44 if k in (0, 8) else .36 + R * sin(pi * k / 8)) for k in range(9)]
        skin(p, [[(x * 1.04, y(s), z), (x * .72, y(s), z), (x * .72, y(ax), .4)] for s, z in arc], BLACK, inside=(x, y(ax), .3), flip=True)
    hole = [(min(.8, max(-.8, a)), y(s1), min(2.32, max(.74, b))) for a, _, b in rows[-1]]
    skin(p, [rows[-1], hole], white, ring=True, inside=core)

    # inside: what the player comes to search
    room = [(-.97, .74), (.97, .74), (.97, 2.36), (-.97, 2.36)]
    skin(p, [[(x * .825, y(s1), .74 if z < 1 else 2.32) for x, z in room], [(x * .825, y(s1 - .06), .74 if z < 1 else 2.32) for x, z in room], [(x, y(s1 - .06), z) for x, z in room], [(x, y(s0 + .12), z) for x, z in room], [(0, y(s0 + .12), 1.5)] * 4],
         lambda i, j: 'flat_3f4342' if j == 0 and i else wall, ring=True, flip=True, inside=core)
    box(part(p, 'lamp', (0, y(4.2), 2.33)), (.24, 1.9, .05), (0, 0, 0), 'emit_d8e4e2', .015)
    for i, (z, h, d) in enumerate(((.95, .4, .42), (1.62, .85, .3))):          # lockers down the kerb side, one left open
        box(p, (d, 2.5, h), (.97 - d / 2, y(3.6), z + .02), wall, .012)
        for k in range(4):
            a = i == 1 and k == 2
            with moved(p, rot=(0, 0, 1.9 if a else 0), about=(.97 - d, y(2.66 + k * .62), 0)):
                box(p, (.016, .58, h - .06), (.96 - d, y(2.67 + k * .62), z + .02), 'flat_a2a49c', .004)
                box(p, (.02, .02, .1), (.945 - d, y(2.44 + k * .62), z + .02), BLACK)
        if i:
            box(p, (.012, .54, h - .1), (.968 - d, y(3.9), z + .02), BLACK)
    box(p, (.45, 1.5, .1), (-.73, y(3.2), 1.16), 'fabric_dark', .03); box(p, (.42, 1.46, .36), (-.75, y(3.2), .92), wall, .01)
    box(p, (.1, 1.5, .4), (-.92, y(3.2), 1.55), 'fabric_dark', .03)
    stretcher(p, -.1, y(4.55), .74)
    rods(p, [((-.35, y(2.4), 2.25), (-.35, y(5.7), 2.25))], .014, 'metal_7d7f80', 5)
    box(p, (.42, .3, .26), (-.55, y(5.45), .88), 'flat_24382e', .05, rot=(0, 0, .35))             # the kit bag, dropped in the doorway
    box(p, (.34, .22, .02), (-.55, y(5.42), 1.05), 'flat_24382e', .008, rot=(.9, 0, .35))

    # rear doors, step, lamps
    for sx, a in ((-1, 2.05), (1, 1.7)):
        with moved(p, rot=(0, 0, -sx * a), about=(sx * .8, y(s1), 0)):
            grid = [[(sx * (.8 - u * .79), y(s1), z) for u in (.02, .5, 1)] for z in (.75, .92, 1.2, 1.48, 2.31)]
            thick(skin(p, grid, lambda i, j: blue if i in (1, 2) and (i + j) % 2 else white, inside=core), .045, wall)
            for q in (.004, -.049):
                box(p, (.5, .006, .52), (sx * .41, y(s1) + q, 1.86), GLASS, .002)
            box(p, (.03, .05, .3), (sx * .08, y(s1) - .06, 1.3), BLACK, .008)
        for z, m in ((1.62, 'gloss_4f1614'), (1.78, 'gloss_7d4a22')):
            box(p, (.13, .03, .13), (sx * .92, y(s1) + .008, z), m, .008)
    box(p, (1.7, .26, .06), (0, y(s1) + .11, .45), TRIM, .015); box(p, (.5, .012, .11), (.55, y(s1) + .245, .46), 'flat_9c9a8c')
    for s in (2.46, 3.42):                                                   # kerb-side door
        box(p, (.006, .016, 1.75), (1.05, y(s), 1.45), BLACK)
    box(p, (.008, .6, .42), (1.05, y(2.94), 1.9), GLASS, .003); box(p, (.03, .16, .04), (1.05, y(3.28), 1.32), BLACK, .008)

    # cab
    tub(p, .9, y(.82), y(2.03), .62, 1.2)
    skin(p, [[(x, y(2.0), z) for x in (-.9, .9)] for z in (1.2, 2.0)], TRIM, inside=(0, 9, 1.5))
    for x in (-.52, .52):
        seat(p, x, y(1.62), .92, w=.5, lean=-.12)
    dash = [(-.2, .3), (.12, .3), (.2, .02), (.1, -.24), (-.2, -.24)]
    plate(p, dash, 1.78, (0, y(1.02), 1.14), TRIM, rot=(0, 0, pi / 2), bevel=.02)
    helm(p, -.52, y(1.3), 1.34, r=.21, lean=1.0)
    with moved(p, loc=(-.06, y(1.2), 1.52), rot=(-.18, 0, pi - .35)):          # the terminal, turned to the driver
        box(p, (.27, .05, .2), (0, 0, 0), BLACK, .012)
        rods(p, [((0, .02, -.08), (0, .06, -.22))], .014, BLACK, 4)
        screen(p, 'screen', .225, .15, (0, -.027, .008))
    tube(p, curve([(.2, y(1.18), 1.3), (.3, y(1.35), 1.05), (.1, y(1.5), .8), (-.15, y(1.45), .7)]), .008, BLACK, 4)   # radio handset, off its hook
    box(p, (.05, .13, .06), (-.16, y(1.5), .67), BLACK, .015)
    box(p, (1.36, .28, .05), (0, y(1.72), 2.08), BLACK, .012)
    box(part(p, 'beacon', (0, y(1.72), 2.16)), (1.32, .24, .11), (0, 0, 0), 'emit_2a5bd0', .03)


def stretcher(p, x, y, z):
    steel = 'metal_7d7f80'
    with moved(p, loc=(x, y, z), rot=(0, 0, .06)):
        rods(p, [((sx * .24, -.85, .34), (sx * .24, .9, .34)) for sx in (-1, 1)] + [((-.24, q, .34), (.24, q, .34)) for q in (-.85, .9)]
             + [((sx * .24, a, .34), (sx * .24, b, .06)) for sx in (-1, 1) for a, b in ((-.7, .55), (.6, -.65))], .016, steel)
        for sx in (-1, 1):
            for q in (-.65, .55):
                cyl(p, .05, .03, (sx * .24, q, .05), TYRE, rot=(0, pi / 2, 0), seg=8)
        box(p, (.52, 1.3, .08), (0, -.2, .41), 'fabric_dark', .025)
        with moved(p, rot=(.6, 0, 0), about=(0, .45, .4)):
            box(p, (.52, .62, .08), (0, .76, .41), 'fabric_dark', .025)
            box(p, (.4, .26, .08), (.02, .86, .49), 'fabric_sheet', .03, rot=(0, 0, .15))
        rug = [(-.34, .02), (-.3, .34), (-.25, .46), (-.1, .475), (.08, .485), (.26, .47), (.31, .36), (.33, .2)]    # blanket, thrown back
        rows = [[(a + .03 * sin(q * 9 + i), q + .05 * sin(i * 1.7), max(.02, b + .012 * sin(q * 23 + i * 2) + (.07 if q > .28 and 1 < i < 7 else 0))) for i, (a, b) in enumerate(rug)] for q in (-.86, -.6, -.35, -.1, .1, .24, .34)]
        thick(skin(p, rows, 'fabric_sheet', inside=(0, -.3, -.5), sharp=1.5), .012, 'fabric_sheet')


# ── Tower ─────────────────────────────────────────────────────────────────────────────────────────────────

STEEL, GALV = 'metal_brushed', 'metal_paint'


@city
def strip_light(p):
    white = 'flat_a5a192'
    plate(p, [(-.036, 0), (-.036, -.03), (-.018, -.055), (.018, -.055), (.036, -.03), (.036, 0)], 1.26, mat=white, rot=(0, 0, pi / 2))
    for x in (-.606, .606):
        box(p, (.034, .04, .055), (x, 0, -.078), white, .008)
    cyl(part(p, 'tube', (0, 0, -.088)), .0135, 1.18, mat='emit_dfe9e2', rot=(0, pi / 2, 0), seg=8)


@city
def bulkhead_light(p):
    face = (pi / 2, 0, 0)                                                   # lathes on the wall: their axis comes out of it
    lathe(p, [(.13, 0), (.137, .012), (.126, .04), (.1, .044)], mat=GALV, seg=14, rot=face)
    lathe(part(p, 'lamp', (0, -.042, 0)), [(.108, 0), (.1, .034), (.064, .058), (0, .068)], mat='emit_ffe2ad', seg=12, rot=face)
    arc = [(-.128, -.03), (-.095, -.095), (0, -.124), (.095, -.095), (.128, -.03)]
    rods(p, [[(a, b, 0) for a, b in arc], [(0, b, a) for a, b in arc], [(.066 * cos(t), -.115, .066 * sin(t)) for t in (pi * k / 4 for k in range(9))]], .0045, 'metal_3a3a38')


@city
def bare_bulb(p):
    lathe(p, [(.044, 0), (.044, -.012), (.02, -.028), (.005, -.032)], mat='flat_a5a192', seg=10)
    rods(p, [[(0, 0, -.03), (.006, .002, -.2), (0, 0, -.4)]], .0035, 'flat_8a8574')
    lathe(p, [(.006, -.385), (.02, -.4), (.021, -.44), (.016, -.447)], mat='flat_2a1a12', seg=8)
    lathe(part(p, 'bulb', (0, 0, -.445)), [(.013, 0), (.015, -.02), (.03, -.05), (.033, -.073), (.027, -.097), (.013, -.109), (0, -.112)], mat='emit_ffd9a0', seg=10)


@city
def fire_door(p):
    x0, z0, x1, z1 = win = .25, 1.0, .69, 1.78
    frame(p, (0, .006, .92, 2.05), win, .044, mat='wood_door')
    card(p, x1 - x0, z1 - z0, ((x0 + x1) / 2, 0, (z0 + z1) / 2), 'wired_glass')
    for y in (-.026, .026):
        frame(p, (x0 - .022, z0 - .022, x1 + .022, z1 + .022), (x0 + .012, z0 + .012, x1 - .012, z1 - .012), .012, (0, y, 0), 'wood_dark')
        card(p, .84, .2, (.46, y * .93, .12), STEEL, rot=(0, 0, 0 if y < 0 else pi))
    tube(p, [(.84, -.02, .93), (.84, -.065, .95), (.84, -.065, 1.24), (.84, -.02, 1.26)], .011, STEEL, 6)
    card(p, .085, .3, (.84, .0235, 1.1), STEEL, rot=(0, 0, pi))
    box(p, (.24, .05, .065), (.17, .048, 1.955), 'metal_5a574e', .01)
    rods(p, [((.2, .08, 1.995), (.47, .085, 1.998), (.24, .09, 2.002))], .008, 'metal_5a574e', square=True)


@city
def lift_doors(p):
    """Opening 1.1 x 2.1. The leaves start at x = 0; slide them by -/+ .55."""
    frame(p, (-.68, 0, .68, 2.25), (-.55, 0, .55, 2.1), .14, mat=STEEL)
    box(p, (1.1, .13, .012), (0, 0, .004), 'metal_4a4a48')
    for sx, n in ((-1, 'l'), (1, 'r')):
        d = part(p, n, (0, .03, 0))
        win = sorted((sx * .13, sx * .22))
        frame(d, (min(0, sx * .55), .012, max(0, sx * .55), 2.1), (win[0], 1.25, win[1], 1.78), .034, mat=STEEL)
        card(d, .09, .53, (sx * .175, 0, 1.515), 'wired_glass')
        box(d, (.012, .044, 2.07), (sx * .006, 0, 1.05), BLACK)
    box(p, (.07, .012, .17), (.615, -.074, 1.1), 'metal_4a4a48', .004)
    studs(p, [(.615, -.08, 1.115)], .034, .034, 'gloss_7a2018', .008)
    box(p, (.3, .012, .085), (0, -.074, 2.175), GLASS, .004)


@city
def lift_car(p):
    """Outside 1.4 x 1.5 x 2.2; inside 1.33 wide, 1.42 deep, 2.12 high, floor at .015. Panel on the +X wall near the doors."""
    wall = [((1.4, .03, 2.2), (0, .735, 1.1)), ((.03, 1.47, 2.2), (-.685, -.015, 1.1)), ((.03, 1.47, 2.2), (.685, -.015, 1.1)), ((1.36, 1.46, .03), (0, 0, 2.165))]
    for size, at in wall:
        box(p, size, at, STEEL)
    box(p, (1.36, 1.5, .015), (0, 0, .0075), 'flat_24211f')
    for x in (-.445, 0, .445):
        box(p, (.425, .012, 1.86), (x, .717, 1.12), STEEL, .005)
    for x, y in ((sx, y) for sx in (-1, 1) for y in (-.49, -.015, .46)):
        if (x, y) != (1, -.49):
            box(p, (.012, .455, 1.86), (x * .667, y, 1.12), STEEL, .005)
    for sx in (-1, 1):
        box(p, (.02, 1.46, .14), (sx * .66, -.01, .085), 'metal_3b3b3a')
        box(p, (.05, .05, 2.14), (sx * .655, -.725, 1.085), STEEL, .008)
    box(p, (1.33, .02, .14), (0, .71, .085), 'metal_3b3b3a')
    rods(p, [[(-.61, -.6, .95), (-.61, .62, .95), (-.57, .665, .95), (.57, .665, .95), (.61, .62, .95), (.61, -.05, .95)]], .017, STEEL, 6)
    rods(p, [((sx * .61, y, .95), (sx * .67, y, .93)) for sx, y in ((-1, -.5), (-1, .5), (1, .5), (1, .0))] + [((x, .665, .95), (x, .72, .93)) for x in (-.4, .4)], .009, STEEL)
    for x, z in ((-.3, 1.86), (.31, 1.85), (-.3, 1.22), (.3, 1.2), (.02, 1.5)):     # where the mirror was
        studs(p, [(x, .711, z)], .05, .07, 'flat_6d6148', .004, .6)
    with moved(p, loc=(.661, -.49, 1.3), rot=(0, 0, -pi / 2)):
        box(p, (.24, .014, .72), (0, 0, 0), 'metal_5b5c5a', .005)
        card(p, .12, .06, (0, -.008, .29), GLASS)
        at = [(x, -.007, .2 - .062 * k) for k in range(6) for x in (-.045, .045)]
        studs(p, at[:7] + at[8:], .034, .034, 'metal_8d8c84', .008)
        studs(p, at[7:8], .034, .034, BLACK, .003, .6)                         # one burnt out
        studs(p, [(-.045, -.007, -.21)], .04, .04, 'gloss_7a2018', .012)
        studs(p, [(.045, -.007, -.21), (0, -.007, -.29)], .026, .026, 'metal_3b3b3a', .004)
    box(part(p, 'lamp', (0, 0, 2.145)), (.8, .5, .016), (0, 0, 0), 'emit_dfe9e2', .004)


@city
def handrail(p):
    """Balustrade, 1 m, .98 high; repeats along X."""
    rods(p, [((x / 8 - .4375, 0, .1), (x / 8 - .4375, 0, .94)) for x in range(8)], .011, GALV, square=True)
    box(p, (1, .036, .012), (0, 0, .1), GALV); box(p, (1, .036, .01), (0, 0, .94), GALV)
    rods(p, [((-.5, 0, .958), (.5, 0, .958))], .027, 'gloss_1c1614', 7)


@city
def letterboxes(p):
    nx, nz, w, h, D = 6, 5, .29, .165, .15
    box(p, (nx * w + .05, D, nz * h + .05), (0, -D / 2, 0), GALV, .006)
    card(p, nx * w, nz * h, (0, -D - .001, 0), BLACK)
    odd = {(1, 3): 'gone', (4, 1): 'open', (2, 0): 'bent', (5, 4): 'gone'}
    for i in range(nx):
        for k in range(nz):
            x, z, y = (i - (nx - 1) / 2) * w, (k - (nz - 1) / 2) * h, -D - .002
            kind = odd.get((i, k))
            if kind == 'gone':
                continue
            with moved(p, rot=(0, 0, {'open': -1.9, 'bent': -.16}.get(kind, 0)), about=(x - w / 2 + .01, y, 0)):
                if kind:
                    box(p, (w - .018, .008, h - .018), (x, y - .006, z), GALV)
                else:
                    studs(p, [(x, y, z)], w - .012, h - .012, GALV, .01, .97)
                card(p, .15, .02, (x, y - .0115, z + .035), BLACK)
                studs(p, [(x + .11, y - .01, z - .01)], .022, .022, 'metal_8d8c84', .004)
                if (i * 7 + k * 5) % 3:
                    card(p, .06, .022, (x - .08, y - .0115, z - .035), 'flat_a39c84')
    for x, z, a in ((-.42, .2, .2), (.13, -.11, -.15), (.44, .055, .3), (-.13, .055, .1)):     # post nobody is collecting
        with moved(p, loc=(x, -D - .03, z), rot=(.5, a, 0)):
            box(p, (.13, .004, .08), (0, 0, 0), 'flat_a39c84')


@city
def bin_(p):
    ribs = [(.2, 0), (.212, .02), (.21, .16), (.222, .175), (.216, .19), (.222, .36), (.234, .375), (.228, .39), (.235, .56), (.248, .575), (.24, .6), (.225, .59), (.2, .1), (0, .1)]
    metal = 'metal_5d6062'
    dent(lathe(p, ribs, mat=metal, seg=16), (.12, -.2, .3), .16, (-.05, .085, 0))
    for sx in (-1, 1):
        tube(p, [(sx * .225, -.05, .47), (sx * .262, -.04, .455), (sx * .262, .04, .455), (sx * .225, .05, .47)], .008, metal, 5)
    box(p, (.3, .28, .1), (.01, .02, .56), 'plastic_dark', .04, rot=(.2, .1, .3))
    with moved(p, loc=(.07, .03, .655), rot=(.1, .3, 0)):                      # the lid, never quite on
        dent(lathe(p, [(.255, -.025), (.262, -.02), (.255, .0), (.17, .05), (0, .062)], mat=metal, seg=16), (-.1, -.1, .04), .1, (0, 0, -.03))
        tube(p, [(-.05, 0, .055), (-.045, 0, .09), (.045, 0, .09), (.05, 0, .055)], .008, metal, 5)


@city
def gate_grille(p):
    """1.6 x 2.2, hinge at x = 0. The lock is at (1.47, 1.05)."""
    for x in (.03, 1.57):
        box(p, (.05, .05, 2.14), (x, 0, 1.13), GALV, .006)
    for z in (.09, 1.0, 2.17):
        box(p, (1.5, .045, .05), (.8, 0, z), GALV, .006)
    rods(p, [((.055 + .1145 * i, 0, .1), (.055 + .1145 * i, 0, 2.16)) for i in range(1, 13)], .013, 'metal_rust', square=True)
    box(p, (.46, .006, .62), (1.32, 0, 1.06), GALV)
    for y in (-1, 1):
        box(p, (.17, .05, .28), (1.46, y * .03, 1.05), 'metal_33322f', .012)
        studs(p, [(1.47, -.055, 1.0)], .03, .05, BLACK, -.004, .6)
    tube(p, [(1.44, -.05, 1.1), (1.44, -.1, 1.1), (1.34, -.1, 1.1)], .011, 'metal_8d8c84', 6)
    for z in (.35, 1.85):
        cyl(p, .022, .12, (0, -.02, z), 'metal_33322f', seg=8)


@city
def intercom(p):
    box(p, (.22, .03, .4), (0, -.015, 0), STEEL, .006)
    box(p, (.24, .06, .012), (0, -.03, .206), STEEL, .004)
    for z in (.165, .15, .135, .12):
        card(p, .1, .005, (0, -.0305, z), BLACK)
    card(p, .13, .035, (0, -.0305, .08), GLASS)
    studs(p, [(x, -.03, .025 - .04 * k) for k in range(4) for x in (-.045, 0, .045)], .03, .028, 'metal_8d8c84', .006)
    studs(p, [(0, -.03, -.155)], .05, .035, 'metal_33322f', .008)
    lathe(p, [(.014, 0), (.012, .006), (0, .007)], (.075, -.03, .15), GLASS, 8, rot=(pi / 2, 0, 0))


# ── Estate ────────────────────────────────────────────────────────────────────────────────────────────────

@city
def lamp_post(p):
    """The post stands on the origin; the arm reaches 1.6 m out over the front."""
    with moved(p, rot=(.008, .014, 0)):
        lathe(p, [(.1, 0), (.1, 1.15), (.088, 1.2), (.062, 1.3), (.048, 5.2), (.04, 5.3)], mat=GALV, seg=9)
        rods(p, [curve([(0, 0, 5.25), (0, -.04, 5.6), (0, -.3, 5.86), (0, -.95, 5.95)], 3)], .03, GALV, 6)
        box(p, (.012, .13, .5), (.1, 0, .75), GALV, .003); box(p, (.13, .012, .5), (0, -.099, .7), 'metal_33322f', .003)
        head = [(-.09, 5.95), (.09, 5.95), (.12, 6.0), (.09, 6.06), (-.09, 6.06), (-.12, 6.0)]
        skin(p, [[(x * k, y, 6. + (z - 6) * k) for x, z in head] for y, k in ((-.85, .02), (-.85, .7), (-1.0, 1), (-1.5, .95), (-1.62, .6), (-1.62, .02))], GALV, ring=True)
        d = part(p, 'lamp', (0, -1.25, 5.95))
        bowl = [(-.085, .002), (-.075, -.05), (-.04, -.085), (.04, -.085), (.075, -.05), (.085, .002)]
        skin(d, [[(x * k, y, z * k) for x, z in bowl] for y, k in ((-.27, .1), (-.25, .85), (0, 1), (.25, .85), (.27, .1))], 'emit_ff9a3c', sharp=1.4, inside=(0, 0, .1))


@city
def bench(p):
    for x in (-.62, .62):
        plate(p, [(-.24, 0), (.2, 0), (.24, .1), (.32, .82), (.26, .83), (.17, .42), (-.24, .42), (-.26, .34), (-.1, .28), (-.12, .08), (-.24, .06)], .08, (x, 0, 0), 'concrete', rot=(0, 0, pi / 2), bevel=.008)
    wood, R = 'flat_40372b', random.Random(4)
    for k, y in enumerate((-.19, -.09, .01, .11)):
        if k != 2:                                                            # this one is somebody's fence now
            box(p, (1.62, .085, .032), (R.uniform(-.02, .02), y, .435), wood, .006, rot=(0, R.uniform(-.006, .006), R.uniform(-.01, .01)))
    studs(p, [(x, 0, 0) for x in ()], .02, .02, STEEL)
    for k, (y, z) in enumerate(((.185, .53), (.21, .65), (.235, .77))):
        box(p, (1.62 if k != 1 else 1.05, .03, .09), (0 if k != 1 else -.28, y, z), wood, .006, rot=(-.2, .004 * k, 0))
    box(p, (.3, .03, .09), (.6, .205, .62), wood, .006, rot=(-.2, .35, 0))


@city
def swing_set(p):
    """2.15 high, 3 wide, legs 1.5 apart. Seats hang from pivots at x = -/+ .62 on the bar. The right one has one chain left."""
    top = 2.15
    for sx in (-1, 1):
        rods(p, [((sx * 1.42, 0, top), (sx * 1.5, sy * .75, -.02)) for sy in (-1, 1)] + [((sx * 1.465, -.42, .94), (sx * 1.465, .42, .94))], .028, GALV, 6)
        for sy in (-1, 1):
            cyl(p, .085, .04, (sx * 1.5, sy * .75, .012), 'concrete', r2=.06, seg=8)
        cyl(p, .042, .1, (sx * 1.42, 0, top), 'metal_rust', rot=(0, pi / 2, 0), seg=8)
    rods(p, [((-1.45, 0, top), (0, 0, top - .012), (1.45, 0, top))], .032, GALV, 7)
    rubber, half = 'flat_1b1a19', .225
    def seat_(q, m):
        with moved(q, *m):
            skin(q, [[(x, y, .02 * (x / half) ** 2 + e) for x in (-half, -half / 2, 0, half / 2, half)] for y, e in ((-.075, .008), (-.075, -.014), (.075, -.014), (.075, .008), (-.075, .008))], rubber, sharp=.9)
    l = part(p, 'swing_l', (-.62, 0, top))
    for x in (-half, half):
        chain(l, [(x * .98, 0, -.03), (x, 0, .5 - top)], 'metal_rust')
    seat_(l, ((0, 0, .47 - top), (0, .03, 0)))
    r = part(p, 'swing_r', (.62, 0, top))
    end = .475 - top
    chain(r, [(-half, 0, -.03), (-half, 0, end)], 'metal_rust')
    seat_(r, ((-half + .01, 0, end - half), (0, pi / 2 - .1, .5)))
    low = end - 2 * half
    chain(r, [(-half + .04, .0, low + .02), (-half + .1, -.03, low - .003), (-.05, -.09, low - .01), (.1, .0, low - .01), (.2, -.12, low - .01)], 'metal_rust')
    chain(r, [(half, 0, -.03), (half + .01, 0, -.42)], 'metal_rust')
    for d in (l, r):
        rods(d, [((x, 0, .035), (x, 0, -.06)) for x in (-half, half)], .02, 'metal_33322f', square=True)


@city
def roundabout(p):
    cyl(p, .3, .06, (0, 0, .03), 'concrete', seg=12); cyl(p, .1, .2, (0, 0, .1), 'metal_33322f', seg=10)
    t = part(p, 'top', (0, 0, 0))
    lathe(t, [(.12, .17), (1.05, .19), (1.1, .2), (1.12, .235), (1.1, .27), (1.06, .275), (.0, .285)], mat=GALV, seg=24)
    for k in range(6):
        with moved(t, rot=(0, 0, pi * k / 3 + .26)):
            box(t, (.92, .035, .014), (.59, 0, .287), 'metal_rust')
    lathe(t, [(.13, .28), (.12, .9), (.09, .96), (0, .98)], mat='flat_4d2621', seg=10)
    for k in range(5):
        with moved(t, rot=(0, 0, 2 * pi * k / 5)):
            out = 1.0 if k != 3 else 1.1                                     # one bar bent outwards
            tube(t, [(out - .04, 0, .27), (out, 0, .5), (out + .01, 0, .86), (.93, 0, .95), (.8, 0, .96), (.1, 0, .9)], .019, 'flat_4d2621', 6)


@city
def climbing_frame(p):
    """An igloo of bent pipe, 3 m across, 1.55 high: a rib cage big enough to stand in. One rib is missing."""
    R, H, n = 1.5, 1.55, 10
    at = lambda a, t: (R * cos(t) * cos(a), R * cos(t) * sin(a), H * sin(t))
    ribs = [[at(2 * pi * k / n, t) for t in (-.02, .22, .45, .7, .95, 1.2, 1.33)] for k in range(n) if k != 7]
    ring = lambda t: [at(2 * pi * k / 20 + .3, t) for k in range(21)]
    rods(p, ribs, .021, GALV, 5)
    rods(p, [ring(.33), ring(.72), ring(1.33)], .019, 'metal_rust', 5)
    rods(p, [[at(2 * pi * 7 / n, t) for t in (.72, .98, 1.33)]], .021, GALV, 5)


@city
def fence_panel(p):
    """Palisade, 2.4 x 1.8, see-through; repeats along X. Two pales have gone and one is loose."""
    n, R = 16, random.Random(3)
    shape = [(-.034, 0), (-.013, -.014), (.013, -.014), (.034, 0)]
    for k in range(n):
        if k in (5, 11):
            continue
        with moved(p, rot=(R.uniform(-.01, .01), .17 if k == 6 else R.uniform(-.006, .006), 0), about=(-1.125 + .15 * k, 0, .4)):
            for back in (0, 1):
                rows = [[(-1.125 + .15 * k + x * (1 if z < 1.7 else 1.25), y + .002 * back - (.02 if z > 1.7 else 0), z - (abs(abs(x) - .013) > .01) * .1 * (z > 1.7)) for x, y in shape] for z in (.05, 1.62, 1.8)]
                skin(p, rows, GALV, sharp=1.2, inside=(-1.125 + .15 * k, .5 if back == 0 else -.5, 1))
    for z in (.4, 1.45):
        box(p, (2.4, .035, .045), (0, .02, z), GALV)
    for x in (-.6, .6):
        box(p, (.045, .1, 1.74), (x, .085, .87), 'metal_rust')


@city
def bollard(p):
    with moved(p, rot=(.05, -.03, 0)):
        dent(lathe(p, [(.115, -.02), (.11, .8), (.095, .88), (.05, .93), (0, .935)], mat='concrete', seg=10), (-.09, -.06, .86), .07, (.05, .035, -.02))
    lathe(p, [(.19, 0), (.15, .02), (.1, .025)], mat='concrete', seg=9)


@city
def wheelie_bin(p):
    body, green = 'plastic_dark', 'plastic_dark'
    def ring(z, w, y0, y1): return [(-w + .03, y0, z), (w - .03, y0, z), (w, y0 + .04, z), (w, y1 - .04, z), (w - .03, y1, z), (-w + .03, y1, z), (-w, y1 - .04, z), (-w, y0 + .04, z)]
    rows = [ring(.05, .21, -.24, .2), ring(.3, .235, -.285, .25), ring(.94, .275, -.37, .33), ring(.945, .295, -.39, .345), ring(.985, .295, -.39, .345)]
    o = skin(p, rows, body, ring=True, sharp=.8)
    dent(o, (.29, -.37, .95), .2, (-.03, .06, -.1))                            # somebody set light to this corner
    poly(p, rows[0][::-1], body)
    poly(p, [(x * .97, y * .97, .93) for x, y, _ in rows[3]], BLACK)
    for x in (-.12, .12):
        box(p, (.03, .012, .5), (x, -.315, .55), body, .005, rot=(-.13, 0, 0))
    with moved(p, rot=(.16, 0, 0), about=(0, .36, 1.0)):                       # lid, propped up by the last bag
        lid = [ring(z, w, a, b) for z, w, a, b in ((.985, .305, -.42, .36), (1.02, .305, -.42, .36), (1.055, .27, -.36, .34))]
        skin(p, lid, body, ring=True, sharp=.8, inside=(0, 0, .9)); poly(p, lid[-1], body); poly(p, lid[0][::-1], BLACK)
        box(p, (.2, .04, .03), (0, -.43, 1.0), body, .01)
    box(p, (.4, .3, .16), (.02, -.17, .97), 'flat_1a1b1d', .06, rot=(.1, 0, .1))
    rods(p, [((-.24, .4, .98), (.24, .4, .98))], .016, body, 6)
    for sx in (-1, 1):
        box(p, (.04, .09, .05), (sx * .22, .365, .97), body, .01)
        cyl(p, .1, .05, (sx * .235, .24, .1), TYRE, rot=(0, pi / 2, 0), seg=12)
    card(p, .17, .11, (0, -.331, .72), 'flat_8d897a', rot=(-.13, 0, .02))


@city
def trolley(p):
    """Nose to the front."""
    wire = 'metal_7d7f80'
    def hoop(t):                                                              # the basket's section, t = 0 at the handle, 1 at the nose
        w, z0, y = .27 - .06 * t, .47 + .12 * t, .42 - .86 * t
        return (-w, y, .94 - .02 * t), (-w * .9, y, z0), (w * .9, y, z0), (w, y, .94 - .02 * t)
    ts = [k / 9 for k in range(10)]
    rods(p, [hoop(t) for t in ts], .0045, wire, 3)
    mix = lambda a, b, k: tuple(u + (v - u) * k for u, v in zip(a, b))
    long = [(mix(hoop(0)[i], hoop(0)[j], k), mix(hoop(1)[i], hoop(1)[j], k)) for i, j, ks in ((0, 1, (.3, .6, .9)), (3, 2, (.3, .6, .9)), (1, 2, (.2, .4, .6, .8))) for k in ks]
    ends = [(mix(hoop(t)[1], hoop(t)[2], k), mix(hoop(t)[0], hoop(t)[3], k)) for t in (0, 1) for k in (.17, .34, .5, .66, .83)] + [(mix(hoop(t)[0], hoop(t)[1], k), mix(hoop(t)[3], hoop(t)[2], k)) for t in (0, 1) for k in (.33, .66)]
    rods(p, long + ends, .0045, wire, 3)
    rim = [hoop(0)[0], hoop(1)[0], hoop(1)[3], hoop(0)[3]]
    rods(p, [rim + rim[:1]], .009, wire, 5)
    for sx in (-1, 1):
        rods(p, [[(sx * .27, .42, .94), (sx * .275, .5, 1.03)], [(sx * .25, .4, .92), (sx * .26, .4, .2), (sx * .23, .3, .15), (sx * .17, -.42, .15)], [(sx * .235, .05, .53), (sx * .25, .36, .2)]], .012, wire, 5)
        for y, x in ((.37, .245), (-.4, .17)):
            box(p, (.035, .05, .07), (sx * x, y, .125), 'metal_33322f')
            cyl(p, .055, .025, (sx * x, y + .02, .055), TYRE, rot=(0, pi / 2, .5 if y < 0 and sx < 0 else 0), seg=9)
    rods(p, [((-.29, .5, 1.03), (.29, .5, 1.03))], .017, 'flat_5a1f1b', 6)


def handset(p, mat='gloss_141414', length=.21):
    """Lying along X, earpiece at -X, both ends facing down (-Z)."""
    h = length / 2
    skin(p, [[(x, y * w, z + e) for y, e in ((-1, .4 * t), (-.7, t), (.7, t), (1, .4 * t), (.8, 0), (-.8, 0))] for x, w, z, t in ((-h, .012, -.012, .012), (-h + .01, .026, -.014, .034), (-h + .05, .025, .004, .024), (-.03, .014, .016, .018), (.03, .014, .016, .018), (h - .05, .025, .004, .024), (h - .01, .026, -.014, .034), (h, .012, -.012, .012))], mat, ring=True, sharp=1.)
    for x in (-h + .032, h - .032):
        cyl(p, .024, .018, (x, 0, -.014), mat, r2=.02, seg=9)


@city
def phone_box(p):
    """Steel-and-glass kiosk, .92 square, 2.32 high, open at the front (.72 clear). The payphone is on the back wall; earpiece at 1.4."""
    frame_, k, z1 = 'metal_5c5f5e', .43, 2.06
    with moved(p, rot=(0, .012, 0)):
        box(p, (.98, .98, .07), (0, 0, .035), 'concrete', .012)
        for x in (-k, k):
            for y in (-k, k):
                box(p, (.055, .055, z1), (x, y, .05 + z1 / 2), frame_, .009)
        sides = [((-k, 0), pi / 2), ((k, 0), -pi / 2), ((0, k), 0)]
        for i, ((x, y), a) in enumerate(sides):
            with moved(p, loc=(x, y, 0), rot=(0, 0, a)):
                for z in (.24, 1.0, 2.04):
                    box(p, (.81, .035, .05), (0, 0, z), frame_, .006)
                for lo, hi in ((.265, .975), (1.025, 2.015)):
                    if (i, lo) != (1, .265):                                  # one pane went long ago
                        card(p, .81, hi - lo, (0, 0, (lo + hi) / 2), 'wired_glass')
        box(p, (.81, .035, .05), (0, -k, 2.04), frame_, .006)
        for x, h in ((-.4, .22), (-.2, .09), (.05, .06), (.24, .16), (.4, .3)):
            pass
        roof = lambda e, z: [(sx * (.49 + e) - (sx * .09 if c else 0), sy * (.49 + e) - (0 if c else sy * .09), z) for sx, sy, c in ((-1, -1, 0), (-1, -1, 1), (1, -1, 1), (1, -1, 0), (1, 1, 0), (1, 1, 1), (-1, 1, 1), (-1, 1, 0))]
        skin(p, [roof(-.03, 2.07), roof(0, 2.075), roof(0, 2.1), roof(-.012, 2.105), roof(-.012, 2.235), roof(0, 2.24), roof(0, 2.27), roof(-.07, 2.32)],
             lambda i, j: 'flat_8d9088' if i == 3 else 'metal_33322f', ring=True, inside=(0, 0, 2.2))
        poly(p, roof(-.07, 2.32), 'metal_33322f', inside=(0, 0, 0)); poly(p, roof(-.03, 2.07), 'flat_8d9088', inside=(0, 0, 9))
        box(part(p, 'lamp', (0, .02, 2.055)), (.46, .46, .03), (0, 0, 0), 'emit_e8f0dc', .008)

        # the telephone
        box(p, (.6, .03, 1.06), (0, k - .035, 1.38), STEEL, .006)
        y = k - .05
        case = [(0, -.23), (-.1, -.23), (-.15, -.17), (-.15, .08), (-.1, .2), (0, .24)]
        plate(p, [(-b, z) for b, z in case][::-1], .3, (.05, y, 1.3), 'metal_4b4e50', rot=(0, 0, -pi / 2), bevel=.012)
        studs(p, [(.05 + dx * .042, y - .149, 1.3 - .035 * r) for r in range(4) for dx in (-1, 0, 1)], .032, .026, 'metal_8d8c84', .007)
        card(p, .17, .035, (.05, y - .131, 1.424), GLASS, rot=(-.4, 0, 0))
        card(p, .05, .012, (.13, y - .1515, 1.355), BLACK); studs(p, [(.05, y - .143, 1.125)], .11, .05, BLACK, -.02, .8)
        box(p, (.07, .06, .3), (-.165, y - .03, 1.36), 'metal_4b4e50', .01)
        box(p, (.06, .05, .025), (-.165, y - .075, 1.46), BLACK, .006); box(p, (.06, .04, .02), (-.165, y - .07, 1.26), BLACK, .006)
        with moved(h := part(p, 'handset', (-.165, y - .085, 1.36)), rot=(0, 0, 0)):
            with moved(h, rot=(0, pi / 2, pi / 2)):
                handset(h, length=.23)
        rods(p, [curve([(-.165, y - .09, 1.24), (-.16, y - .13, 1.0), (-.08, y - .15, .84), (.02, y - .1, .92), (.02, y - .04, 1.08)], 4)], .008, 'metal_7d7f80', 5)
        box(p, (.34, .16, .016), (.1, y - .08, .93), STEEL, .004)
        box(p, (.2, .15, .035), (.12, y - .08, .957), 'flat_8d897a', .006, rot=(0, 0, .2))       # what is left of the directory
        card(p, .24, .17, (.12, y - .0165 + .001, 1.72), 'flat_9a978a'); card(p, .16, .1, (-.17, y - .0155, 1.68), 'flat_7d7a70', rot=(0, .08, 0))


@city
def garage_door(p):
    """Up-and-over, 2.2 x 2 clear. __panel turns about its top edge."""
    frame(p, (-1.18, 0, 1.18, 2.1), (-1.1, 0, 1.1, 2.0), .12, (0, .02, 0), 'wood_door')
    d = part(p, 'panel', (0, 0, 1.99))
    n = 13
    xs, rows = [], []
    for i in range(n):
        a = -1.09 + 2.18 * i / n
        xs += [(a, 0), (a + .028, -.022), (a + 2.18 / n - .036, -.022), (a + 2.18 / n - .008, 0)]
    xs.append((1.09, 0))
    o = skin(d, [[(x, y, z) for x, y in xs] for z in (0, -.55, -1.1, -1.45, -1.75, -1.97)], GALV, sharp=1.2, inside=(0, 1, -1))
    dent(o, (.35, 0, -1.45), .3, (0, .09, 0))
    poly(d, [(-1.09, .02, 0), (1.09, .02, 0), (1.09, .02, -1.97), (-1.09, .02, -1.97)], 'metal_rust', inside=(0, -1, -1))
    for z in (-.02, -1.955):
        box(d, (2.18, .05, .035), (0, .005, z), GALV, .004)
    for x in (-1.075, 1.075):
        box(d, (.03, .05, 1.95), (x, .005, -.99), GALV, .004)
    box(d, (.1, .016, .1), (0, -.03, -1.08), 'metal_33322f', .004)
    tube(d, [(-.06, -.07, -1.08), (.06, -.07, -1.08)], .011, 'metal_8d8c84', 6); rods(d, [((0, -.03, -1.08), (0, -.07, -1.08))], .009, 'metal_8d8c84')


@city
def tree_bare(p):
    """A pollarded plane, 5 m: every limb was cut back to a fist, and the fists have grown fingers."""
    R, bark = random.Random(17), 'flat_2b2721'
    trunk = curve([(0, 0, -.05), (.04, .02, .7), (-.05, .06, 1.6), (.03, 0, 2.5)], 2)
    spike(p, trunk, [.27, .2, .175, .165, .16, .165, .19], bark, 8)
    whips = []
    for k in range(6):
        a, up = 2 * pi * k / 6 + R.uniform(-.3, .3), R.uniform(2.9, 3.5)
        reach = R.uniform(.7, 1.15) if k else .15
        d = Vector((cos(a), sin(a), 0))
        fist = d * reach + Vector((0, 0, up))
        side = d.cross((0, 0, 1)) * R.uniform(-.18, .18)
        arm = [Vector((.02, 0, 2.2 + .05 * k)), d * reach * .45 + side + Vector((0, 0, 2.55 + .3 * (up - 2.9))), d * reach * .85 + side + Vector((0, 0, up - .3)), fist, fist + Vector((0, 0, .12)) + d * .03]
        spike(p, arm, [.13, .085, .07, .125, .05], bark, 6)
        for _ in range(8):
            b = R.uniform(0, 2 * pi)
            v = (Vector((cos(b), sin(b), 0)) * R.uniform(.25, .75) + d * .35 + Vector((0, 0, R.uniform(.7, 1.3)))).normalized()
            l = R.uniform(.7, 1.6)
            q = fist + v * .06
            whips.append([q, q + v * l * .45 + Vector((R.uniform(-.06, .06), R.uniform(-.06, .06), 0)), q + v * l * .85 + Vector((R.uniform(-.1, .1), R.uniform(-.1, .1), l * .2))])
    rods(p, whips, (.015, .003), bark, 3)


# ── Car park ──────────────────────────────────────────────────────────────────────────────────────────────

@city
def pillar(p):
    k, c = .3, .035
    ring = lambda z, e=0: [(sx * (k + e - (c if q else 0)), sy * (k + e - (0 if q else c)), z) for sx, sy, q in ((-1, -1, 0), (-1, -1, 1), (1, -1, 1), (1, -1, 0), (1, 1, 0), (1, 1, 1), (-1, 1, 1), (-1, 1, 0))]
    zs = [0, .3, .52, .6, .7, 1.1, 1.16, 1.6, 2.3, 2.6]
    o = skin(p, [ring(z) for z in zs], lambda i, j: 'flat_878479' if i < 5 else BLACK if i == 5 else 'concrete', ring=True, sharp=.5)
    dent(o, (.3, -.3, .6), .09, (-.045, .045, 0)); dent(o, (-.3, -.3, .52), .07, (.03, .03, 0))          # wing mirrors, bumpers
    for sx in (-1, 1):
        box(p, (.012, .07, .9), (sx * .302, -.262, .55), TYRE, .003)


@city
def ticket_machine(p):
    grey = 'metal_4b4e50'
    box(p, (.46, .4, .06), (0, 0, .03), 'concrete', .008)
    case = [(-.17, 0), (.17, 0), (.17, 1.55), (-.02, 1.55), (-.15, 1.28), (-.17, 1.24)]
    plate(p, case, .42, (0, 0, .06), grey, rot=(0, 0, pi / 2), bevel=.014)
    with moved(p, rot=(-.45, 0, 0), about=(0, -.085, 1.475)):
        card(p, .26, .11, (0, -.09, 1.5), GLASS)
    y = -.171
    studs(p, [(x, y, 1.21) for x in (-.12, -.04, .04, .12)], .05, .035, 'metal_8d8c84', .008)
    studs(p, [(-.12, y, 1.07)], .06, .1, 'metal_8d8c84', .012); card(p, .006, .05, (-.12, y - .0125, 1.075), BLACK)
    studs(p, [(.07, y, 1.07)], .15, .02, BLACK, -.006, .9); studs(p, [(0, y, .87)], .2, .11, BLACK, -.03, .85)
    card(p, .06, .09, (.07, y - .012, 1.045), 'flat_a39c84', rot=(-.35, 0, .05), both=True)                # a ticket, never taken
    card(p, .26, .14, (0, y - .001, .62), 'flat_8d897a')
    rods(p, [((0, .1, 1.55), (0, .1, 2.0))], .02, grey, 6); box(p, (.42, .02, .42), (0, .1, 2.18), 'metal_33322f', .01, rot=(0, .03, 0)); card(p, .34, .34, (0, .0885, 2.18), 'flat_8d9088', rot=(0, .03, 0))


@city
def barrier(p):
    """The cabinet stands on the origin; __arm turns about Y at (0, -.2, .95) and reaches 2.9 m along +X."""
    box(p, (.4, .44, .05), (0, 0, .025), 'concrete', .008)
    box(p, (.32, .34, .98), (0, 0, .53), 'metal_4b4e50', .02); box(p, (.36, .38, .05), (0, 0, 1.03), 'metal_33322f', .015)
    card(p, .2, .26, (0, -.171, .55), 'metal_33322f'); studs(p, [(.07, -.171, .62)], .02, .03, 'metal_8d8c84')
    cyl(p, .06, .05, (0, -.18, .95), 'metal_33322f', rot=(pi / 2, 0, 0), seg=10)
    a = part(p, 'arm', (0, -.2, .95))
    cut = [-.32, .05, .5, .95, 1.4, 1.85, 2.3, 2.75, 2.9]
    bar = lambda x: [(x, y, z - .012 * max(0, x) ** 1.5 + (.03 if x > 2.8 else 0)) for y, z in ((-.045, -.045), (-.015, -.045), (-.015, .045), (-.045, .045))]
    skin(a, [bar(x) for x in cut], lambda i, j: 'metal_33322f' if i == 0 else 'flat_8f8c80' if i % 2 else 'flat_5a1f1b', ring=True, sharp=.5)
    for x, f in ((cut[0], 9), (cut[-1], -9)):
        poly(a, bar(x), 'metal_33322f', inside=(f, 0, 0))
    box(a, (.3, .09, .16), (-.33, -.03, -.01), 'metal_33322f', .012)


@city
def cone(p):
    rubber = 'flat_8a3d1c'
    dent(lathe(p, [(.15, .03), (.133, .05), (.1, .26)], mat=rubber, seg=12), (-.12, -.05, .1), .1, (.025, .01, 0))
    lathe(p, [(.1, .26), (.071, .44)], mat='gloss_9a9c96', seg=12); lathe(p, [(.071, .44), (.03, .71), (.02, .72), (.017, .6)], mat=rubber, seg=12)
    k = .2
    ring = lambda z, e: [(sx * (k - e - (.05 if q else 0)), sy * (k - e - (0 if q else .05)), z) for sx, sy, q in ((-1, -1, 0), (-1, -1, 1), (1, -1, 1), (1, -1, 0), (1, 1, 0), (1, 1, 1), (-1, 1, 1), (-1, 1, 0))]
    skin(p, [ring(0, 0), ring(.028, .004), [(x * .5, y * .5, .034) for x, y, _ in ring(0, 0)]], 'flat_1f1c1a', ring=True, sharp=.5)


def crt(p, name='screen', w=.42, mat='plastic_white'):
    """An old monitor looking at -Y, standing on z = 0. Its picture is .81 of its width, 4:3, .43 w behind the middle."""
    k = w / .42
    q = lambda *v: tuple(c * k for c in v)
    frame(p, q(-.21, .045, .21, .405), q(-.17, .1, .17, .355), .05 * k, q(0, -.18, 0), mat)
    ring = lambda y, a, z0, z1: [q(-a, y, z0), q(a, y, z0), q(a, y, z1), q(-a, y, z1)]
    back = [ring(-.155, .21, .045, .405), ring(.02, .2, .055, .4), ring(.2, .125, .1, .33)]
    skin(p, back + [[q(0, .2, .2)] * 4], mat, ring=True, sharp=.35)
    lathe(p, [(a * k, z * k) for a, z in ((.13, 0), (.125, .015), (.06, .025), (.06, .07))], (0, 0, 0), mat, 10)
    studs(p, [q(.12, -.205, .07), q(.09, -.205, .07), q(.15, -.205, .07)], .014 * k, .012 * k, BLACK, .003)
    screen(p, name, .34 * k, .255 * k, q(0, -.172, .2275))


@city
def booth_desk(p):
    """1.9 x .8. Six pictures in two rows: 1 2 3 over 4 5 6, left to right as you sit."""
    top, wood = .74, 'flat_57534a'
    box(p, (1.9, .8, .035), (0, 0, top - .018), wood, .008)
    for x in (-.9, .9):
        box(p, (.035, .72, .7), (x, 0, .355), wood, .006)
    box(p, (1.76, .02, .45), (0, .33, .48), wood)
    for z, d in ((1.155, .36), (.758, .1)):
        box(p, (1.5, d, .022), (0, .19, z) if d > .2 else (0, .3, z), 'metal_33322f', .004)
    for x in (-.74, .74):
        box(p, (.03, .34, .42), (x, .2, .95), 'metal_33322f', .004)
    for i in range(6):
        x, up = (i % 3 - 1) * .47, i < 3
        with moved(p, loc=(x + (.012, -.01, .004, .0, .015, -.012)[i], .17 if up else .13, 1.166 if up else top), rot=(.1 if up else -.09, 0, (1 - i % 3) * -.12)):
            crt(p, f'screen{i + 1}', .4, 'plastic_dark')
    with moved(p, loc=(.06, -.24, top), rot=(.07, 0, .04)):                    # camera desk: keys and a stick
        box(p, (.42, .2, .04), (0, 0, .022), 'plastic_dark', .01)
    with moved(p, loc=(-.03, -.25, top + .049), rot=(-pi / 2 + .07, 0, .04)):
        studs(p, [(-.1 + .034 * c, 0, .05 - .034 * r) for r in range(4) for c in range(4)], .027, .027, 'flat_8d897a', .008)
        studs(p, [(-.1 + .034 * c, 0, .05 - .034 * r) for r in range(2) for c in (5.4, 6.4, 7.4)], .027, .027, 'flat_5a1f1b', .008)
    lathe(p, [(.03, .04), (.028, .055), (.008, .065), (.01, .12), (.018, .13), (.012, .145), (0, .15)], (.21, -.255, top + .005), BLACK, 8)
    with moved(p, loc=(.62, -.2, top), rot=(0, 0, -.2)):                       # door release
        box(p, (.14, .19, .045), (0, 0, .022), 'metal_4b4e50', .008)
    with moved(p, loc=(.62, -.2, top + .046), rot=(-pi / 2, 0, -.2)):
        studs(p, [(-.038 + .038 * c, 0, .05 - .036 * r) for r in range(4) for c in range(3)], .028, .026, 'metal_8d8c84', .007)
    box(p, (.21, .29, .012), (-.58, -.2, top + .006), 'flat_9a978a', .002, rot=(0, 0, .25)); box(p, (.22, .3, .02), (-.6, -.19, top + .01), 'flat_2f3a35', .004, rot=(0, 0, .12))
    mug(p, -.36, -.27, top)
    for x in (-.5, -.2, .1, .42):
        rods(p, [curve([(x, .36, 1.2), (x + .03, .41, .95), (x - .05, .4, .6), (x * .7, .37, .12), (x * .4, .36, .02)], 3)], .007, BLACK, 4)


def mug(p, x, y, z, mat='flat_8d897a'):
    lathe(p, [(.034, 0), (.039, .004), (.04, .092), (.036, .092), (.035, .06), (0, .058)], (x, y, z), mat, 10)
    rods(p, [[(x + .037, y, z + .075), (x + .066, y, z + .07), (x + .066, y, z + .032), (x + .037, y, z + .022)]], .006, mat)


# ── Control room ──────────────────────────────────────────────────────────────────────────────────────────

FELT, CAP = 'panel_fabric', 'plastic_dark'


def felt(p, w, h, z=.04):
    """A run of partition along X, on the ground."""
    box(p, (w, .042, h - z - .015), (0, 0, z + (h - z - .015) / 2), FELT, .008)
    box(p, (w, .056, .026), (0, 0, h - .013), CAP, .008)


def cubicle(p, tidy):
    """1.5 x 1.4, open at the front, walls 1.35 high. Desk top .73, 1.42 wide, from the back wall to y = -.04."""
    top, wood, R = .73, 'flat_7c776a', random.Random(6)
    with moved(p, loc=(0, .672, 0), rot=(0 if tidy else .008, 0, 0)):
        felt(p, 1.5, 1.35)
    for sx in (-1, 1):
        with moved(p, loc=(sx * .73, -.02, 0), rot=(0, 0 if tidy else sx * .012, pi / 2)):
            felt(p, 1.36, 1.35)
        box(p, (.06, .05, 1.35), (sx * .73, -.7, .675), CAP, .01)
        box(p, (.026, .62, .7), (sx * .69, .32, .35), wood, .004)
    box(p, (1.42, .7, .03), (0, .3, top - .015), wood, .007)
    box(p, (.38, .56, .58), (.47, .3, .32), 'metal_4b4e50', .01)                 # drawers
    for z in (.2, .38, .54):
        box(p, (.36, .012, .004 if z > .5 else .15), (.47, .016, z), 'metal_5c5f5e', .003); box(p, (.1, .014, .012), (.47, .008, z + .05), BLACK)
    box(p, (.19, .42, .42), (-.52, .36, .22), 'plastic_white', .01); card(p, .14, .035, (-.52, .149, .37), BLACK); card(p, .14, .02, (-.52, .149, .32), BLACK)

    a = (0, 0, 0, 0) if tidy else (.14, -.07, .1, -.25)
    with moved(p, loc=(-.08, .34, top), rot=(0, 0, a[0])):
        crt(p, w=.46)
    with moved(p, loc=(-.08, .04, top), rot=(.05, 0, a[1])):
        keyboard(p)
    with moved(p, loc=(.42, .1, top), rot=(0, 0, a[2])):
        turret(p, tidy)
    for k, x in enumerate((-.2, .12) if tidy else (-.35, -.2, .05, .3)):          # cables off the back of the desk
        rods(p, [curve([(x, .5, .8), (x + R.uniform(-.1, .1), .62, .74), (x * .8, .63, .4), (x * .6 - .1, .55, .06), (-.4, .52, .1)], 3)], .006, BLACK, 4)
    if tidy:
        mug(p, .62, .08, top, 'gloss_8d8a80')
        with moved(p, loc=(-.52, .42, top)):
            anglepoise(p)
        box(p, (.21, .297, .02), (-.5, .12, top + .01), 'flat_9a978a', .002)       # forms, squared off
        for k in range(3):
            box(p, (.008, .14, .008), (-.35 + .02 * k, .12, top + .004), ('flat_1b1c1f', 'flat_1b2a4a', 'flat_5a1f1b')[k])
        card(p, .15, .1, (.42, .648, 1.12), 'flat_9a978a')
        box(p, (.66, .56, .006), (-.06, -.33, .003), 'gloss_1f1e1d', .003)          # the mat where a chair would stand
        rods(p, [curve([(-.3, .2, .02), (-.36, .1, .02), (-.3, .0, .02), (-.22, .1, .02), (-.3, .2, .03)], 4)], .006, BLACK, 4)
        return
    for x, y, z, w, h, r in ((-.4, .65, 1.1, .21, .297, .05), (-.15, .65, 1.17, .15, .1, -.1), (.35, .648, 1.08, .21, .28, -.06), (.52, .65, 1.2, .08, .08, .15), (-.6, .65, 1.02, .08, .08, -.2)):
        card(p, w, h, (x, y - .004, z), R.choice(['flat_9a978a', 'flat_8d897a', 'flat_a39c84']), rot=(.03, r, 0))
    for k in range(6):
        box(p, (.21, .297, .003), (-.5 + R.uniform(-.05, .05), .12 + R.uniform(-.06, .06), top + .003 + .004 * k), 'flat_9a978a', rot=(0, 0, R.uniform(-.5, .5)))
    mug(p, .2, .0, top); mug(p, -.27, .55, top, 'flat_5a4a3a')
    for k in range(3):
        q = [(R.uniform(-.35, .1), R.uniform(.05, .5), R.choice([.008, .02])) for _ in range(4)]
        rods(p, [curve([(-.42, .5, .1), *q, (.2, .62, .03)], 3)], .006, BLACK, 4)
    box(p, (.3, .055, .04), (-.1, .5, .025), 'flat_8d897a', .008, rot=(0, 0, .3))          # an extension lead with too much in it


def keyboard(p):
    case = 'plastic_white'
    plate(p, [(-.075, 0), (.08, 0), (.08, .03), (-.075, .014)], .45, mat=case, rot=(0, 0, pi / 2), bevel=.004)
    with moved(p, loc=(0, .002, .0235), rot=(-pi / 2 + .1, 0, 0)):
        for r, (n, x0) in enumerate(((13, -.2), (13, -.198), (12, -.193), (11, -.186))):
            studs(p, [(x0 + .0205 * c, 0, .048 - .02 * r) for c in range(n)], .019, .018, 'flat_8d897a', .006)
        studs(p, [(-.06, 0, -.034)], .13, .017, 'flat_8d897a', .006)
        studs(p, [(.115 + .022 * c, 0, .048 - .02 * r) for r in range(4) for c in range(4)], .019, .018, 'flat_8d897a', .006)


def turret(p, tidy=True):
    """A dealer-board telephone: handset on the left, a wall of line buttons on the right."""
    plate(p, [(-.12, 0), (.12, 0), (.12, .09), (-.12, .025)], .34, mat=BLACK, rot=(0, 0, pi / 2), bevel=.006)
    with moved(p, loc=(0, 0, .0585), rot=(-pi / 2 + .265, 0, 0)):
        studs(p, [(-.03 + .034 * c, 0, .095 - .03 * r) for r in range(4) for c in range(6)], .029, .022, 'flat_8d897a', .005)
        studs(p, [(-.01 + .03 * c, 0, -.035 - .026 * r) for r in range(3) for c in range(3)], .025, .02, 'flat_a39c84', .006)
        studs(p, [(.105, 0, -.05)], .05, .06, 'gloss_5a1512', .008)
        for z in (.075, -.075):
            studs(p, [(-.115, 0, z)], .062, .05, BLACK, .012, .85)
    with moved(p, loc=(-.115, 0, .083) if tidy else (-.115, .01, .09), rot=(.265, 0, 0)):
        with moved(p, rot=(0, 0, pi / 2 if tidy else pi / 2 + .16)):
            handset(p, 'gloss_141414', .21)
    rods(p, [curve([(-.115, -.11, .06), (-.16, -.17, .012), (-.22, -.12, .01), (-.2, -.04, .012), (-.165, .02, .02)], 4)], .009, BLACK, 4)


def anglepoise(p):
    m = 'metal_3a3f3d'
    lathe(p, [(.085, 0), (.085, .015), (.03, .035), (.012, .04)], mat=m, seg=12)
    a, b, c = Vector((0, 0, .035)), Vector((-.07, .06, .33)), Vector((.17, -.06, .56))
    rods(p, [(a, b), (a + Vector((.022, 0, 0)), b + Vector((.022, 0, .01))), (b, c), (b + Vector((0, 0, .026)), c + Vector((0, 0, .026)))], .0055, m)
    for q in (b, c):
        box(p, (.03, .022, .045), q + Vector((0, 0, .01)), m, .005)
    with moved(p, loc=c, rot=(-.5, .75, 0)):
        lathe(p, [(.018, .05), (.028, .045), (.032, 0), (.075, -.075), (.078, -.09), (.072, -.09), (.03, -.015), (0, -.01)], mat=m, seg=12)
        lathe(part(p, 'lamp', (0, 0, -.02)), [(0, -.055), (.02, -.045), (.027, -.025), (.014, .005), (0, .005)], mat='emit_ffdfae', seg=8)


@city
def desk_call(p): cubicle(p, False)


@city
def desk_player(p): cubicle(p, True)


@city
def headset(p):
    """Lying on its back, boom towards you."""
    band = [(.082 * cos(t) * (1.02 if abs(cos(t)) > .5 else 1), .095 * sin(t) + .03, .032 + .012 * sin(t)) for t in (pi * k / 10 for k in range(11))]
    band = [(.082, -.02, .03)] + band + [(-.082, -.02, .03)]
    skin(p, [[Vector(c) + Vector((0, 0, e)) + Vector((c[0], c[1] - .03, 0)).normalized() * o for c in band] for o, e in ((0, -.008), (.004, -.008), (.004, .008), (0, .008), (0, -.008))], BLACK, sharp=1.)
    for sx in (-1, 1):
        with moved(p, loc=(sx * .074, -.045, .033), rot=(0, -sx * (pi / 2 - .1), 0)):
            lathe(p, [(.028, -.012), (.034, -.006), (.034, .004), (.024, .012), (0, .013)], mat=BLACK, seg=12)
            lathe(p, [(.0, -.014), (.016, -.016), (.032, -.022), (.036, -.014), (.03, -.006)], mat='fabric_dark', seg=12)
    rods(p, [curve([(-.078, -.06, .036), (-.075, -.11, .03), (-.035, -.145, .022), (.005, -.15, .02)], 3)], .003, BLACK, 5)
    box(p, (.026, .013, .013), (.012, -.151, .02), BLACK, .005)
    rods(p, [curve([(.075, -.075, .03), (.09, -.12, .006), (.15, -.1, .005), (.14, -.01, .005), (.1, .06, .005), (.15, .11, .005), (.2, .07, .005)], 4)], .0028, BLACK, 4)
    box(p, (.045, .016, .012), (.215, .052, .006), BLACK, .004, rot=(0, 0, -.8))


@city
def office_chair(p):
    cloth_, m = 'fabric_dark', 'plastic_dark'
    for k in range(5):
        a = 2 * pi * k / 5 + .3
        d = Vector((cos(a), sin(a), 0))
        rods(p, [(d * .02 + Vector((0, 0, .115)), d * .3 + Vector((0, 0, .075)))], (.028, .017), m, square=True)
        with moved(p, loc=d * .295 + Vector((0, 0, .028)), rot=(0, 0, a * 2.3)):
            cyl(p, .028, .045, mat=TYRE, rot=(0, pi / 2, 0), seg=8)
    cyl(p, .026, .32, (0, 0, .27), 'metal_33322f', seg=8); cyl(p, .045, .06, (0, 0, .11), m, seg=8)
    with moved(p, rot=(0, .025, .35)):
        box(p, (.3, .28, .03), (0, 0, .425), m, .008)
        box(p, (.49, .47, .085), (0, -.01, .475), cloth_, .032)
        with moved(p, rot=(-.14, 0, 0), about=(0, .22, .5)):
            box(p, (.43, .075, .46), (0, .25, .82), cloth_, .03)
            box(p, (.06, .02, .42), (0, .295, .62), m, .006)
        for sx in (-1, 1):
            rods(p, [[(sx * .2, 0, .43), (sx * .29, 0, .45), (sx * .29, .01, .66)]], .015, m, square=True)
            box(p, (.055, .25, .028), (sx * .29, -.01, .675), m, .01)
    card(p, .12, .02, (.05, -.2, .5185), 'flat_8a7a4e', rot=(-pi / 2, 0, .7))                                   # split seam, foam


@city
def locker_bank(p):
    """Six, 1.8 x .48 x 1.9. __door is the fourth from the left: hinged on its left, handle right, name card at 1.55. Its shelf is not empty."""
    n, w, D, z0, z1, own = 6, .3, .48, .1, 1.8, 3
    m = GALV
    x = lambda i: (i - (n - 1) / 2) * w
    left, right = (own - n / 2) * w, (own + 1 - n / 2) * w
    for a, b in ((-n * w / 2, left), (right, n * w / 2)):
        box(p, (b - a, D - .02, z1 - z0), ((a + b) / 2, .01, (z0 + z1) / 2), m, .004)
    box(p, (n * w, D - .06, z0), (0, .02, z0 / 2), BLACK)
    plate(p, [(-D / 2 - .01, 0), (D / 2, 0), (D / 2, .11), (-D / 2 - .01, .02)], n * w + .02, (0, 0, z1), m, rot=(0, 0, pi / 2), bevel=.004)
    q = [(left, z0), (right, z0), (right, z1), (left, z1)]
    skin(p, [[(a, -D / 2 + .02, b) for a, b in q], [(a, D / 2 - .02, b) for a, b in q], [(x(own), D / 2 - .02, 1)] * 4], 'metal_4b4e50', ring=True, flip=True)
    poly(p, [(-n * w / 2, D / 2, z1), (n * w / 2, D / 2, z1), (n * w / 2, D / 2, z0), (-n * w / 2, D / 2, z0)], m, inside=(0, 0, 1))
    box(p, (w - .01, D - .08, .012), (x(own), .02, 1.42), m)
    mug(p, x(own) - .06, -.02, 1.426, 'gloss_8d8a80'); box(p, (.11, .2, .008), (x(own) + .06, .03, 1.43), 'flat_9a978a', rot=(0, 0, .3))
    rods(p, [curve([(x(own), .12, 1.41), (x(own) - .03, .1, 1.2), (x(own) - .02, .09, 1.02), (x(own) + .02, .09, 1.02), (x(own) + .03, .1, 1.2), (x(own) + .01, .12, 1.41)], 2)], .004, 'flat_1b2a4a')
    card(p, .055, .085, (x(own), .085, .975), 'flat_9a978a', rot=(0, .1, 0))
    for i in range(n):
        if i == own:
            d, at, a = part(p, 'door', (left + .008, -D / 2, 0)), w / 2 - .008, 0
        else:
            d, at, a = p, x(i), {1: -.12, 4: 0}.get(i, 0)
        y = 0 if i == own else -D / 2
        with moved(d, rot=(0, 0, a), about=(at - w / 2 + .01, y, 0)):
            o = box(d, (w - .016, .02, z1 - z0 - .02), (at, y, (z0 + z1) / 2), m, .005)
            for z in (1.7, 1.675, 1.65, .3, .275, .25):
                card(d, .13, .009, (at, y - .0105, z), BLACK)
            box(d, (.022, .02, .1), (at + .1, y - .018, 1.1), 'metal_33322f', .005)
            card(d, .09, .045, (at, y - .0112, 1.55), 'flat_9a978a')
            if i in (0, 2, 5):
                box(d, (.035, .018, .04), (at + .1, y - .03, 1.02), 'metal_8d8c84', .006)


@city
def water_cooler(p):
    white = 'plastic_white'
    box(p, (.32, .33, .94), (0, 0, .47), white, .02)
    studs(p, [(0, -.165, .72)], .24, .24, 'flat_3a3b3b', -.05, .9)
    for x, m in ((-.05, 'gloss_1b2a4a'), (.05, 'gloss_5a1512')):
        box(p, (.028, .05, .028), (x, -.165, .8), 'flat_9a978a', .006); box(p, (.026, .02, .03), (x, -.185, .828), m, .005)
    box(p, (.22, .06, .02), (0, -.16, .6), BLACK, .005)
    lathe(p, [(.06, .93), (.13, .945), (.15, .965), (.05, .97)], mat=white, seg=14)
    glass = 'gloss_4d6268'
    lathe(p, [(.05, .95), (.06, 1.0), (.13, 1.06), (.136, 1.12), (.128, 1.14), (.136, 1.16)], mat='gloss_33464c', seg=14)
    lathe(p, [(.136, 1.16), (.136, 1.24), (.128, 1.26), (.136, 1.28), (.136, 1.36), (.115, 1.395), (0, 1.4)], mat=glass, seg=14)
    lathe(p, [(.03, .55), (.034, .56), (.034, .86), (.028, .87)], (.195, .02, 0), 'flat_9a978a', 8)


@city
def noticeboard(p):
    frame(p, (-.61, -.46, .61, .46), (-.585, -.435, .585, .435), .03, (0, -.015, 0), 'metal_7d7f80')
    card(p, 1.17, .87, (0, -.012, 0), 'flat_5b4632')
    R = random.Random(8)
    for x, z, w, h in ((-.42, .2, .21, .297), (-.14, .22, .21, .297), (.14, .17, .297, .21), (.42, .22, .15, .21), (-.4, -.17, .297, .21), (-.08, -.12, .21, .297), (.18, -.2, .15, .1), (.42, -.16, .21, .297)):
        a = R.uniform(-.07, .07) if x != .42 or z > 0 else .5                      # one hangs by a single pin
        with moved(p, loc=(x, -.016 - R.uniform(0, .004), z), rot=(0, a, 0), about=(-w / 2, 0, h / 2) if a == .5 else (0, 0, 0)):
            card(p, w, h, (0, 0, 0), R.choice(['flat_9a978a', 'flat_8d897a', 'flat_a39c84', 'flat_7d8a86']), rot=(-.03, 0, 0))
            studs(p, [(0 if a != .5 else -w / 2 + .01, -.006, h / 2 - .015)], .012, .012, 'gloss_5a1512', .006)


@city
def status_board(p):
    """Its picture is 2.3 x .9."""
    frame(p, (-1.2, -.5, 1.2, .5), (-1.15, -.45, 1.15, .45), .07, (0, -.055, 0), BLACK)
    screen(p, 'screen', 2.3, .9, (0, -.076, 0))
    poly(p, [(-1.2, -.02, .5), (1.2, -.02, .5), (1.2, -.02, -.5), (-1.2, -.02, -.5)], BLACK, inside=(0, -1, 0))
    for x in (-.7, .7):
        box(p, (.12, .03, .5), (x, -.01, 0), 'metal_33322f')
    rods(p, [curve([(.3, -.03, -.5), (.32, -.02, -.62), (.3, -.012, -.8)], 3)], .008, BLACK)


@city
def partition(p):
    felt(p, 1.44, 1.6)
    for sx in (-1, 1):
        box(p, (.04, .056, 1.6), (sx * .735, 0, .8), CAP, .01); box(p, (.04, .4, .03), (sx * .735, 0, .015), CAP, .008)


@city
def monitor(p): crt(p, w=.46)


@city
def printer(p):
    """Dot matrix. It has been printing for some time."""
    case = 'plastic_white'
    plate(p, [(-.17, 0), (.17, 0), (.17, .13), (.02, .15), (-.13, .095), (-.17, .06)], .46, mat=case, rot=(0, 0, pi / 2), bevel=.008)
    with moved(p, loc=(0, -.05, .128), rot=(-pi / 2 + .36, 0, 0)):
        card(p, .36, .13, (0, 0, 0), GLASS)
    cyl(p, .02, .035, (.245, .06, .1), BLACK, rot=(0, pi / 2, 0), seg=10)
    studs(p, [(.12 + .035 * k, -.17, .04) for k in range(3)], .024, .014, 'flat_5a5a55', .004)
    fan = [(.05, .15), (.09, .27), (.04, .36), (-.05, .37), (-.13, .28), (-.2, .13), (-.24, .03), (-.3, .012)]
    thick(skin(p, [[(x, y, z + .008 * sin(i * 2 + x * 9)) for x in (-.13, 0, .13)] for i, (y, z) in enumerate(fan)], 'flat_9a978a', sharp=1.5), .002, 'flat_9a978a')
    for k in range(4):
        box(p, (.26, .15, .006), (.01 * (k % 2), -.33 - .006 * (k % 3), .004 + .007 * k), 'flat_9a978a', rot=(.03 * (-1) ** k, 0, .03 * k))


@city
def queue_post(p):
    """__belt runs 1.5 m along +X; scale it in X to reach the next post, or hide it."""
    m = 'metal_4b4e50'
    lathe(p, [(.165, 0), (.168, .012), (.15, .024), (.05, .045), (.03, .06), (.028, .88), (.038, .89), (.038, .985), (.028, 1.0), (0, 1.003)], mat=m, seg=14)
    b = part(p, 'belt', (0, 0, .935))
    pts = [(x, -.1 * (1 - (2 * x / 1.5 - 1) ** 2)) for x in (.0, .25, .5, .75, 1., 1.25, 1.5)]
    skin(b, [[(x, y, z + e) for x, z in pts] for y, e in ((-.003, -.025), (-.003, .025), (.003, .025), (.003, -.025), (-.003, -.025))], 'flat_4a1a18', sharp=.8)


@city
def cutters(p):
    """Bolt cutters, .76 long, lying open; jaws to +X."""
    steel, z = 'metal_4b4e50', .022
    for s in (-1, 1):
        rods(p, [[(.13, s * .022, z), (.0, s * .05, z), (-.38, s * .115, z)]], (.012, .0105), 'flat_5a1f1b', 6)
        spike(p, [(-.2, s * .084, z), (-.21, s * .086, z), (-.37, s * .114, z), (-.385, s * .116, z)], [.012, .0165, .0165, .01], BLACK, 7)
        with moved(p, rot=(-pi / 2, 0, 0), loc=(0, 0, z)):
            plate(p, [(.12, -s * .008), (.13, -s * .036), (.2, -s * .04), (.27, -s * .03), (.36, -s * .006), (.36, -s * .001), (.27, -s * .004), (.2, -s * .004)][::s], .016, mat=steel, bevel=.003)
    for x, y in ((.15, -.02), (.15, .02), (.225, -.016), (.225, .016)):
        cyl(p, .008, .03, (x, y, z), 'metal_8d8c84', seg=7)
    box(p, (.1, .03, .006), (.19, 0, z + .011), steel, .002)


@city
def pass_(p):
    with moved(p, rot=(0, 0, .3), loc=(.02, -.07, 0)):
        box(p, (.058, .09, .004), (0, 0, .003), 'gloss_9a9c96', .0015)
        q = (-pi / 2, 0, 0)
        card(p, .024, .03, (-.013, .008, .0055), 'flat_4a4038', rot=q); card(p, .058, .014, (0, .032, .0055), 'flat_1b2a4a', rot=q)
        for k in range(3):
            card(p, .022, .003, (.014, .016 - .008 * k, .0055), BLACK, rot=q)
        box(p, (.014, .02, .006), (0, .052, .004), 'metal_8d8c84', .002)
    loop = curve([(.0, -.012, .006), (-.03, .05, .003), (-.09, .1, .003), (-.07, .17, .003), (.02, .19, .003), (.1, .15, .003), (.08, .07, .003), (.045, .06, .008), (.02, .03, .003), (.004, -.01, .006)], 4)
    side = [(loop[min(i + 1, len(loop) - 1)] - loop[max(i - 1, 0)]).cross((0, 0, 1)).normalized() * .0065 for i in range(len(loop))]
    skin(p, [[c - s for c, s in zip(loop, side)], [c + Vector((0, 0, .003)) for c in loop], [c + s for c, s in zip(loop, side)]], 'flat_1b2a4a', sharp=1.5, inside=(0, .1, -9))


@city
def torch(p):
    """Lying along Y, shining to the front."""
    m, z = 'metal_1d1e20', .027
    lathe(p, [(.0, 0), (.014, .002), (.0165, .012), (.0165, .17), (.018, .175), (.018, .2), (.026, .225), (.027, .262), (.024, .264), (.02, .25)], (0, .14, z), m, 12, rot=(pi / 2 + .035, 0, 0))
    box(p, (.012, .03, .008), (0, -.03, z + .018), 'flat_3a3a3a', .003)
    lathe(part(p, 'lamp', (0, -.112, z - .004)), [(.0215, 0), (.012, .004), (0, .005)], mat='emit_f4f2e6', seg=10, rot=(pi / 2, 0, 0))


@city
def coat_empty(p):
    """The yellow coat, with nobody in it, where he stood. Collar to the back."""
    yellow, band = 'flat_aab41c', 'gloss_b4b8b4'
    def fold(x, y, k=1):
        return .018 + k * (.034 * abs(sin(x * 13 + y * 5)) + .03 * abs(sin(y * 17 - x * 7)) + .016 * sin(x * 31 + y * 23) ** 2)
    def lying(rows, taper):
        """rows: [(centre x, centre y, half width)], a flattened tube of cloth from end to end."""
        out = []
        for i, (cx, cy, w) in enumerate(rows):
            edge = taper[i]
            out.append([(cx + w * t, cy + .02 * sin(t * 5 + i), .004 + fold(cx + w * t, cy) * edge * (1 - abs(t) ** 5)) for t in [k / 7 - 1 for k in range(15)]])
        return out
    n = 24
    body = [(.03 * sin(i * .5), .52 - 1.16 * i / n, .25 + .13 * i / n + .02 * sin(i * 1.7)) for i in range(n + 1)]
    skin(p, lying(body, [.6 + 1.5 * math.exp(-((i - 3) / 3) ** 2) + .7 * math.exp(-((i - 15) / 4) ** 2) for i in range(n + 1)]), lambda i, j: band if i in (13, 14, 18) else yellow, sharp=1.2, inside=(0, 0, -9))
    for s in (-1, 1):
        arm = [(s * (.2 + .5 * t), .42 - (.5 if s > 0 else .16) * t + .1 * sin(t * 3) * s, .1 - .025 * t) for t in [k / 10 for k in range(11)]]
        rows = []
        for i, (cx, cy, w) in enumerate(arm):
            rows.append([(cx - .3 * w * t * s, cy + w * t, .004 + fold(cx, cy + w * t, .9) * (1 - abs(t) ** 4)) for t in [k / 4 - 1 for k in range(9)]])
        skin(p, rows, lambda i, j: band if i == 7 else yellow, sharp=1.2, inside=(0, 0, -9))
    tube(p, [(-.13, .47, .05), (-.08, .56, .085), (.02, .585, .095), (.11, .55, .08), (.15, .46, .05)], .035, yellow, 7)


if __name__ == '__main__':
    for n, f in CITY.items():
        random.seed(n)
        f(prop(n))
    finish('assets/props_city.glb')
    if len(sys.argv) > 1:
        kit.sheet(sys.argv[1], names=sys.argv[2:] or None, cols=7, size=260)
