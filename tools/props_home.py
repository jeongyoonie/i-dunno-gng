"""Home props (docs/assets.md, "home"): a British council flat, furnished 1974, lived in until recently.

    python tools/props_home.py                   every prop -> assets/props_home.glb, checked against the contract
    python tools/props_home.py look.glb sofa tv  just those, into a scratch file

Z-up, front facing -Y. Front-on shapes are drawn on paper instead (x right, y up, z towards the viewer) and stood up with FRONT.
"""
import json, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit
from kit import *
from mathutils import noise

pi, sin, cos, exp, V = math.pi, math.sin, math.cos, math.exp, Vector
FRONT, BACK = (pi / 2, 0, 0), (-pi / 2, 0, 0)
WOOD, GLOSSED, ENAMEL, DARK = 'wood_dark', 'wood_door', 'plastic_white', 'plastic_dark'
SHEET, VELOUR, WOOL = 'fabric_sheet', 'fabric_sofa', 'fabric_dark'
STEEL, PAINT, RUST = 'metal_brushed', 'metal_paint', 'metal_rust'
BRASS, INK, PAPER, GLASS, CREAM = 'metal_7a6538', 'flat_17161a', 'flat_b3a98f', 'gloss_0c0f10', 'gloss_a89f86'
SPINES = ['flat_4a2a22', 'flat_2d3a33', 'flat_6b5b3e', 'flat_33343a', 'flat_8c8370']
R = random.Random()                       # own generator: kit reseeds the global one for preview colours
BUILD = {}


def home(f):
    BUILD[f.__name__] = f
    return f


# ---- shapes -------------------------------------------------------------------------------------------------------

def cut(bm, ax, at):
    """Slices everything at each coordinate along one axis."""
    no = V([float(i == ax) for i in range(3)])
    for t in at:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=no * t, plane_no=no)


def crisp(o):
    """Bevels take the shading (and in uv(), the projection) of the big face beside them: rounder than facets, for a quarter of the vertices."""
    me, best = o.data, {}
    for f in me.polygons:
        for v in f.vertices:
            if f.area > best.get(v, (0,))[0]:
                best[v] = f.area, tuple(f.normal)
    me.normals_split_custom_set_from_vertices([best[v][1] for v in range(len(me.vertices))])
    o['crisp'] = 1
    return o


def block(p, size, loc, mat, bevel=.003, rot=(0, 0, 0), drop=''):
    """A box. drop: faces nobody will see, any of l r f b d u."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    side = lambda n: 'lr'[n.x > 0] if abs(n.x) > .5 else 'fb'[n.y > 0] if abs(n.y) > .5 else 'du'[n.z > 0]
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if side(f.normal) in drop], context='FACES')
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bevel = min(bevel, min(size) * .45)
    o = mesh(p, bm, loc, mat, rot, smooth=bevel > 0, bevel=bevel)
    return crisp(o) if bevel else o


def pad(p, size, loc, mat, n=(4, 4, 2), puff=.35, f=None, rot=(0, 0, 0), lump=0):
    """Upholstery: a box of n cells puffed towards an ellipsoid, then pushed about by f(v) -> v, in metres from its middle."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2)
    for ax in range(3):
        cut(bm, ax, [2 * i / n[ax] - 1 for i in range(1, n[ax])])
    seed = V((R.random() * 99, 0, 0))
    for v in bm.verts:
        x, y, z = v.co
        ball = V((x * math.sqrt(1 - y * y / 2 - z * z / 2 + y * y * z * z / 3), y * math.sqrt(1 - z * z / 2 - x * x / 2 + z * z * x * x / 3),
                  z * math.sqrt(1 - x * x / 2 - y * y / 2 + x * x * y * y / 3)))
        c = v.co.lerp(ball, puff)
        c = V([c[i] * size[i] / 2 for i in range(3)])
        c = f(c) if f else c
        v.co = c + noise.noise_vector(c * 7 + seed) * lump
    return mesh(p, bm, loc, mat, rot, smooth=True)


def dent(x, y, r, d):
    """For pad(): somebody sat here."""
    return lambda v: v - V((0, 0, d * exp(-((v.x - x) ** 2 + (v.y - y) ** 2) / r ** 2))) if v.z > 0 else v


def ring(rx, ry, z=0, n=12, x=0, y=0, sq=2.):
    """Points round an oval; sq above 2 squares it off."""
    out = []
    for k in range(n):
        c, s = cos(2 * pi * (k + .5) / n), sin(2 * pi * (k + .5) / n)
        out.append((x + rx * math.copysign(abs(c) ** (2 / sq), c), y + ry * math.copysign(abs(s) ** (2 / sq), s), z))
    return out


def rrect(w, d, r, z=0, k=3, x=0, y=0):
    """Rounded rectangle, k points to a corner: skins to a ring() of 4k."""
    out = []
    for q, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        for i in range(k):
            a = pi / 2 * (q + (i / (k - 1) if k > 1 else .5))
            out.append((x + sx * (w / 2 - r) + r * cos(a), y + sy * (d / 2 - r) + r * sin(a), z))
    return out


def skin(p, rows, mat, loc=(0, 0, 0), rot=(0, 0, 0), wrap=True, cap=(1, 1), thick=0, hard=.75):
    """Quads across rows of points. wrap: each row is a ring, the end ones capped (one ring and cap=(0, 1) is a flat plate).
    thick: gives an open sheet its other side."""
    bm = bmesh.new()
    vs = [[bm.verts.new(q) for q in r] for r in rows]
    n = len(rows[0])
    for a, b in zip(vs, vs[1:]):
        for k in range(n if wrap else n - 1):
            bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    for on, r in zip(cap, (vs[0][::-1], vs[-1])):
        if wrap and on and (r[0].co - r[1].co).length > 1e-4:
            bm.faces.new(r)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    if thick:
        bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=thick)
    if wrap and len(rows) > 1 or thick:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    for e in bm.edges:
        e.smooth = e.calc_face_angle(0) < hard
    return mesh(p, bm, loc, mat, rot, smooth=True)


def turn(p, profile, mat, loc=(0, 0, 0), rot=(0, 0, 0), seg=12, hard=.75, cap=(0, 1)):
    """Lathe: profile [(radius, z)...] from the base up. The base is left open: it stands on something."""
    return skin(p, [ring(r, r, z, seg) for r, z in profile], mat, loc, rot, cap=cap, hard=hard)


def tube(p, pts, r, mat, seg=6, cap=(0, 0)):
    """kit.tube, but open-ended (ends are nearly always buried in something) and r may be a list: legs, spouts, sleeves."""
    pts, rows, a = [V(q) for q in pts], [], None
    for i, c in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        a = a or V((0, 1, 0) if abs(d.y) < .9 else (1, 0, 0))
        a = (a - d * a.dot(d)).normalized()
        rows.append([c + (a * cos(t) + d.cross(a) * sin(t)) * (r[i] if isinstance(r, (list, tuple)) else r) for t in (2 * pi * (k + .5) / seg for k in range(seg))])
    o = skin(p, rows, mat, cap=cap, hard=1.3)
    o['thin'] = 1
    return o


def pose(p, loc, rot):
    """Somewhere to build at an angle. Not a node: flatten() hands its contents to the node above."""
    e = part(p, 'pose', loc, rot)
    e['pose'] = 1
    return e


def flatten():
    for e in [o for o in bpy.data.objects if o.get('pose')]:
        for c in e.children:
            m = e.matrix_basis @ c.matrix_basis
            c.parent, c.matrix_basis = e.parent, m
        bpy.data.objects.remove(e)


def evenly(loop, n):
    """n points spaced evenly round a closed loop."""
    L = [V(c) for c in loop]
    L.append(L[0])
    at = [0]
    for a, b in zip(L, L[1:]):
        at.append(at[-1] + (b - a).length)
    out, i = [], 0
    for k in range(n):
        s = at[-1] * k / n
        while at[i + 1] < s:
            i += 1
        out.append(L[i].lerp(L[i + 1], (s - at[i]) / max(at[i + 1] - at[i], 1e-9)))
    return out


def curve(pts, n=4):
    """Catmull-Rom through pts, n steps to a span."""
    P = [V(q) for q in pts]
    P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    out = []
    for a, b, c, d in zip(P, P[1:], P[2:], P[3:]):
        out += [(b * 2 + (c - a) * t + (a * 2 - b * 5 + c * 4 - d) * t * t + (b * 3 - a - c * 3 + d) * t ** 3) / 2 for t in (i / n for i in range(n))]
    return out + [P[-2]]


def hoop(p, path, r, mat, seg=5, loc=(0, 0, 0), rot=(0, 0, 0), flat=1.):
    """A closed tube round a loop drawn in XY: links, key rings, seats, porthole rims. flat squashes it."""
    P, rows = [V(q) for q in path], []
    for i, c in enumerate(P):
        d = (P[(i + 1) % len(P)] - P[i - 1]).normalized()
        rows.append([c + V((d.y * r * cos(t), -d.x * r * cos(t), r * flat * sin(t))) for t in (2 * pi * k / seg for k in range(seg))])
    o = skin(p, rows + rows[:1], mat, loc, rot, cap=(0, 0), hard=1.3)
    o['thin'] = 1
    return o


def coil(path, r, turns, per=5):
    """Points winding round a path: telephone cord."""
    P, out, a, i = curve(path, 8), [], V((0, 0, 1)), 0
    at = [0]
    for q, w in zip(P, P[1:]):
        at.append(at[-1] + (w - q).length)
    for k in range(turns * per + 1):
        s = at[-1] * k / (turns * per)
        while i < len(P) - 2 and at[i + 1] < s:
            i += 1
        d = P[i + 1] - P[i]
        c = P[i] + d * ((s - at[i]) / (at[i + 1] - at[i]))
        d.normalize()
        a = (a - d * a.dot(d)).normalized()
        out.append(c + (a * cos(2 * pi * k / per) + d.cross(a) * sin(2 * pi * k / per)) * r)
    return out


def cowl(p, w, d, h, a0, a1, mat, loc, rot=(0, 0, 0), nu=6, nv=8, thick=.008, ribs=0, box=.55):
    """Cloth swept between two side pivots, from angle a0 (behind) over the top to a1 (the brow): pram hoods, coat hoods. Opens to -Y."""
    rows = []
    for i in range(nu + 1):
        a = math.radians(a0 + (a1 - a0) * i / nu)
        g = 1 - .05 * ribs * (i % 2)
        rows.append([(w * sin(b), d * g * cos(b) ** box * cos(a), h * g * cos(b) ** box * sin(a)) for b in (pi * .49 * (2 * j / nv - 1) for j in range(nv + 1))])
    return skin(p, rows, mat, loc, rot, wrap=False, thick=thick, hard=1.2)


def hang(p, x0, x1, z0, z1, mat, folds, depth, nz=4, y=0, dips=(), thick=.006, seed=0.):
    """Hanging cloth gathered along the top. dips: (u, half width, drop) where it has come off its hook."""
    rows, nx = [], folds * 4
    for j in range(nz + 1):
        v, row = j / nz, []
        for i in range(nx + 1):
            u = i / nx
            t = 2 * pi * folds * u + .7 * sin(2.6 * v + seed) + .5 * sin(5 * u + seed * 2)
            a = depth * (.5 + .5 * v) * (.8 + .35 * sin(9 * u + seed))
            fall = sum(d * max(0, 1 - abs(u - c) / hw) for c, hw, d in dips) * (1 - v) ** .5
            row.append((x0 + (x1 - x0) * u + depth * .35 * sin(t * .5 + 3 * v) * v, y + a * sin(t), z0 + (z1 - z0) * v - fall + .008 * sin(t * .5 + seed) * v))
        rows.append(row)
    return skin(p, rows, mat, wrap=False, thick=thick, hard=1.4)


GLYPH = {'0': '00 20 24 04 00', '1': '03 14 10|00 20', '2': '04 24 22 02 00 20', '3': '04 24 20 00|02 22', '4': '04 02 22|24 20',
         '5': '24 04 02 22 20 00', '6': '24 04 00 20 22 02', '7': '04 24 10', '8': '00 20 24 04 00|02 22', '9': '22 02 04 24 20 00',
         'B': '00 04 14 23 12 02|12 21 10 00', 'I': '10 14', 'S': '24 04 02 22 20 00', 'C': '24 04 00 20', 'U': '04 00 20 24', 'T': '04 24|14 10'}


def write(p, text, at, w, h, line, mat, gap=.4):
    """Stroke lettering on a surface: at(x, y) -> point; x runs along the text from its middle, y up from its centre line."""
    bm = bmesh.new()
    for i, ch in enumerate(text):
        x = (i - (len(text) - 1) / 2) * w * (1 + gap) - w / 2
        for poly in GLYPH[ch].split('|'):
            q = [V((x + int(c[0]) * w / 2, int(c[1]) * h / 4 - h / 2)) for c in poly.split()]
            for a, b in zip(q, q[1:]):
                u = (b - a).normalized() * line / 2
                n = V((u.y, -u.x))
                bm.faces.new([bm.verts.new(at(*c)) for c in (a - u + n, b + u + n, b + u - n, a - u - n)])
    return mesh(p, bm, mat=mat)


# ---- doors --------------------------------------------------------------------------------------------------------

def levers(p, x):
    """A lever each side on one spindle. The node turns about the door's normal."""
    h = part(p, 'handle', (x, 0, 1))
    for s in (-1, 1):
        block(p, (.042, .007, .17), (x, s * .025, 1), STEEL, .003, drop='b' if s < 0 else 'f')
        tube(h, curve([(0, s * .02, 0), (0, s * .056, 0), (-.02, s * .07, 0), (-.075, s * .07, .002), (-.118, s * .064, -.008)], 2), .0088, STEEL, 6)


@home
def front_door(p):
    """Front = corridor side. Clear for a number: z 1.56-1.9. Chain is drawn fastened; turn its node to let it hang."""
    block(p, (.84, .045, 2.018), (.42, 0, 1.021), GLOSSED, .003)
    block(p, (.78, .003, .16), (.42, -.024, .115), STEEL, 0, drop='b')
    block(p, (.3, .008, .078), (.42, -.0265, .98), BRASS, drop='b')
    block(p, (.245, .007, .046), (.42, -.034, .98), BRASS, .002, (-.17, 0, 0))
    turn(p, [(.025, 0), (.023, .009), (.012, .011), (0, .011)], BRASS, (.775, -.0225, 1.22), FRONT)
    block(p, (.003, .003, .013), (.775, -.0345, 1.22), INK, 0, drop='b')
    for rot, y in ((FRONT, -.0225), (BACK, .0225)):
        turn(p, [(.015, 0), (.013, .005), (.0085, .0055)], BRASS, (.42, y, 1.5), rot, 10)
        turn(p, [(.0085, .0035), (.005, .006), (0, .007)], GLASS, (.42, y, 1.5), rot, 10)
    # flat side: letter flap, night latch, chain track
    block(p, (.28, .007, .07), (.42, .0275, .98), BRASS, .002, (.07, 0, 0), 'f')
    block(p, (.095, .032, .07), (.79, .0385, 1.22), BRASS, .005, drop='f')
    turn(p, [(.02, 0), (.018, .014), (0, .014)], BRASS, (.775, .0545, 1.22), BACK, 8)
    block(p, (.036, .012, .009), (.775, .074, 1.22), BRASS, .002, (0, .35, 0))
    block(p, (.125, .007, .026), (.69, .026, 1.4), BRASS, .002, drop='f')
    block(p, (.1, .002, .007), (.69, .0305, 1.4), INK, 0, drop='f')
    for z in (.25, 1.02, 1.8):
        cyl(p, .007, .09, (0, .026, z), STEEL, seg=6)
    levers(p, .775)
    c, n = part(p, 'chain', (.665, .036, 1.4)), 10
    turn(c, [(.008, -.005), (.008, .004), (0, .005)], BRASS, rot=BACK, seg=6)
    for i in range(n):
        t = (i + .5) / n
        hoop(c, ring(.0115, .0055, n=6), .0021, BRASS, 3, (.006 + .168 * t, .004, -.02 * sin(pi * t)), (pi / 2 * (i % 2) + .5, -.35 * (t - .5), 0))


@home
def door_inner(p):
    w, zs, xs = .76, (.2, .78, .93, 1.52, 1.62, 1.87), (.105, .35, .41, .655)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=(w, .045, 1.97), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(w / 2, 0, .995), verts=bm.verts)
    cut(bm, 0, xs)
    cut(bm, 2, zs)
    inside = lambda t, a: any(a[i] < t < a[i + 1] for i in range(0, len(a), 2))
    panels = [f for f in bm.faces if abs(f.normal.y) > .5 and inside(f.calc_center_median().x, xs) and inside(f.calc_center_median().z, zs)]
    bmesh.ops.inset_individual(bm, faces=panels, thickness=.012, depth=-.01)
    bmesh.ops.inset_individual(bm, faces=panels, thickness=.03, depth=.007)
    bm.normal_update()
    for e in bm.edges:
        e.smooth = e.calc_face_angle(0) < .15
    mesh(p, bm, mat=GLOSSED, smooth=True)
    for z in (.25, 1.75):
        cyl(p, .007, .08, (0, .026, z), STEEL, seg=6)
    levers(p, .7)


@home
def door_frame(p):
    """Opening .846 x 2.036. Wraps a wall .09-.16 thick. The stop is on the front side, so the leaf swings to the back."""
    for s in (-1, 1):
        block(p, (.034, .14, 2.05), (s * .44, 0, 1.025), GLOSSED, .002, drop='d')
        block(p, (.012, .03, 2.036), (s * .417, -.041, 1.018), GLOSSED, .002, drop='d')
        for y in (-.065, .065):
            block(p, (.066, .04, 2.044), (s * .464, y, 1.022), GLOSSED, .007, drop='du')
    block(p, (.846, .14, .034), (0, 0, 2.053), GLOSSED, .002, drop='lr')
    block(p, (.822, .03, .012), (0, -.041, 2.03), GLOSSED, 0, drop='lru')
    for y in (-.065, .065):
        block(p, (.994, .04, .066), (0, y, 2.077), GLOSSED, .007)
    block(p, (.846, .1, .007), (0, 0, .0035), STEEL, .002, drop='dlr')
    block(p, (.02, .036, .066), (.413, .047, 1.22), BRASS, .003, drop='r')
    block(p, (.005, .03, .05), (.4205, .05, 1.4), BRASS, .002, drop='r')


# ---- bedroom ------------------------------------------------------------------------------------------------------

def coat(p, x, mat, face=1, length=1.12, fat=1., seed=0., hooded=False, n=12):
    """Hangs from the rail at z=0: shoulders across the wardrobe, front towards x*face, arms straight down as if still in it."""
    top = -.27 if hooded else -.13                          # hung by its hood, or on a hanger
    rows = []
    for rx, ry, z, slope, crease in ((.045, .06, 0, 0, 0), (.06, .13, -.012, .3, 0), (.075, .185 if hooded else .205, -.03, .62 if hooded else .42, 0),
                                     (.09, .215, -.2, .1, .02), (.082, .2, -.46, 0, .05), (.095, .215, -.7, 0, .09), (.108, .235, -length, 0, .13)):
        row = []
        for cx, cy, _ in ring(rx * fat, ry, n=n, sq=2.5):
            k = 1 + crease * sin(cy * 34 + cx * 19 + seed)
            row.append((x + face * cx * k, cy * (1 + (k - 1) * .4), top + z - slope * abs(cy) + .012 * crease * 9 * sin(cy * 20 + seed)))
        rows.append(row)
    skin(p, rows, mat, hard=1.3)
    for s in (-1, 1):
        sleeve = [(0, .155, -.12, .05), (0, .205, -.17, .062), (.012, .236, -.34, .057), (.03, .243, -.5, .052), (.05, .234, -.7, .05)]
        skin(p, [ring(r * .95, r * .8, top + z, 7, x + face * a, s * y) for a, y, z, r in sleeve], mat, cap=(0, 1), hard=1.2)
    if hooded:                                              # nothing in it. It only looks as if there were
        cowl(p, .085, .115, .21, -25, 118, mat, (x, 0, top - .005), (0, face * .14, face * pi / 2), 5, 6)
        pad(p, (.10, .13, .19), (x - face * .012, 0, top + .09), INK, (2, 2, 2), .9)
        for i in range(4):
            block(p, (.012, .07, .012), (x + face * (.083 + .004 * i), .012, top - .1 - .15 * i), PAPER, .003, (.12 * R.uniform(-1, 1), 0, 0))
    else:
        skin(p, [ring(a, b, top + z, 10, x + face * c) for a, b, z, c in ((.05, .068, .0, 0), (.058, .078, .035, -.004), (.074, .098, .028, .004), (.088, .118, -.028, .012))], mat, cap=(0, 0), hard=1.2)
    tube(p, [(x, -.012, -.004), (x, -.011, .012), (x, .003, .018), (x, .014, .008), (x, .009, -.02), (x, 0, -.035), (x, 0, top - .02 if not hooded else -.07)], .0024, STEEL, 4)


@home
def wardrobe(p):
    """Interior 1.26 w x .56 d, floor at .09, headroom to 1.97; stand in the right half (x 0 to .6), rail at 1.80."""
    for s in (-1, 1):
        block(p, (.018, .575, 1.97), (s * .641, .0105, .985), WOOD, .002, drop='d')
    block(p, (1.3, .6, .026), (0, 0, 1.987), WOOD, .005)
    block(p, (1.264, .57, .018), (0, .01, .079), WOOD, 0, drop='lr')
    block(p, (1.264, .005, 1.9), (0, .294, 1.02), WOOD, 0, drop='lrud')
    block(p, (1.264, .018, .07), (0, -.25, .035), WOOD, 0, drop='lrud')
    tube(p, [(-.632, 0, 1.8), (.632, 0, 1.8)], .0125, STEEL, 8)
    lean = math.radians(35)
    for s, name in ((-1, 'door_l'), (1, 'door_r')):
        d = part(p, name, (s * .649, -.279, 0))
        for a in (.026, .619):
            block(d, (.052, .022, 1.895), (-s * a, -.011, 1.0225), WOOD, .004)
        for z, h in ((.125, .1), (.96, .06), (1.935, .07)):
            block(d, (.541, .018, h), (-s * .3225, -.011, z), WOOD, .003, drop='lr')
        for z0, z1 in ((.175, .93), (.99, 1.9)):
            n = round((z1 - z0) / .046)
            for i in range(n):
                z, a, slip = z0 + (z1 - z0) * (i + .5) / n, lean + R.uniform(-.03, .03), 0
                if s > 0 and z0 > .9 and i == 8:            # one has dropped out of its slot, at eye height
                    slip, a = .02, lean + .25
                e, u = V((0, -cos(a), -sin(a))) * .015, V((0, -sin(a), cos(a))) * .00275
                sec = [e, e * .7 + u, e * -.7 + u, -e, e * -.7 - u, e * .7 - u] if z0 > .9 else [e + u, u - e, -e - u, e - u]
                skin(d, [[c + V((-s * x, -.011, z - k)) for c in sec] for x, k in ((.048, 0), (.597, slip))], WOOD, cap=(0, 0))
        turn(d, [(.007, 0), (.008, .012), (.016, .018), (.014, .027), (0, .03)], WOOD, (-s * .619, -.022, 1.06), FRONT, 8)
    c = part(p, 'coats', (-.32, 0, 1.8))
    for x, mat, kw in ((-.25, WOOL, dict(length=1.02)), (-.14, 'flat_4a4033', dict(length=1.16, seed=2)), (-.03, WOOL, dict(length=.95, face=-1, seed=4)),
                       (.085, 'flat_2b302c', dict(length=1.14, seed=1)), (.215, 'flat_3b2f27', dict(length=1.05, hooded=True, fat=1.1, seed=3, n=14))):
        coat(c, x, mat, **kw)
    block(p, (.32, .24, .12), (-.4, .1, .148), 'flat_7b6246', .003, (0, 0, .1), 'd')


@home
def bed(p):
    """Head at the back. .33 clear underneath."""
    for y, h in ((.97, .98), (-.97, .68)):
        tube(p, curve([(-.45, y, 0), (-.45, y, h - .13), (-.41, y, h - .025), (-.3, y, h), (.3, y, h), (.41, y, h - .025), (.45, y, h - .13), (.45, y, 0)], 2), .017, PAINT, 6)
        tube(p, [(-.45, y, .42), (.45, y, .42)], .011, PAINT, 5)
        for x in (-.27, -.09, .09, .27):
            tube(p, [(x, y, .42), (x + R.uniform(-.008, .008), y, h - .004)], .0085, PAINT, 5)
    for s in (-1, 1):
        block(p, (.028, 1.94, .045), (s * .445, 0, .355), PAINT, 0)
    block(p, (.87, 1.9, .01), (0, 0, .342), RUST, 0)
    pad(p, (.9, 1.9, .17), (0, 0, .447), SHEET, (5, 8, 2), .1, lambda v: v - V((0, 0, .03 * exp(-(v.x / .28) ** 2) * (v.z > 0))), lump=.008)
    pad(p, (.64, .42, .16), (.05, .7, .585), SHEET, (6, 5, 2), .62, dent(.03, -.02, .15, .07), (.08, .03, -.16), .02)
    rows = []
    for j in range(13):
        v, row = j / 12, []
        for i in range(17):
            u = i / 16
            s, y = -.86 + 1.2 * u + .1 * v, -.985 + 1.18 * v + .3 * (u - .45) * v
            over = max(0, -.44 - s)
            ruck = noise.noise(V((s * 4, y * 3, 3))) * .05 + .035 * sin(s * 9 + y * 11) * (.3 + v)
            roll = .07 * exp(-((1 - v) / .12) ** 2)
            if over:                                        # down the side
                row.append((-.47 - .035 * sin(y * 9 + 1) - .02 * min(1, over * 9), y, .555 - over * .92 + ruck * .3))
            else:
                row.append((s, y, .565 + max(ruck, -.02) + roll))
        rows.append(row)
    skin(p, rows, WOOL, wrap=False, thick=-.024, hard=1.4)


@home
def bedside(p):
    for sx in (-1, 1):
        for sy in (-1, 1):
            tube(p, ((sx * .16, sy * .13, .13), (sx * .185, sy * .155, 0)), (.017, .010), WOOD)
        block(p, (.016, .35, .41), (sx * .202, 0, .33), WOOD, .002, drop='u')
    block(p, (.45, .38, .02), (0, 0, .545), WOOD, .006)
    for z in (.135, .385):
        block(p, (.39, .34, .014), (0, 0, z), WOOD, 0, drop='lr')
    block(p, (.39, .006, .41), (0, .17, .33), WOOD, 0, drop='lrud')
    block(p, (.384, .33, .13), (.002, -.03, .462), WOOD, .003, (0, 0, .02), 'b')
    turn(p, [(.006, 0), (.006, .012), (.014, .018), (.011, .026), (0, .028)], BRASS, (0, -.198, .465), FRONT, 8)
    for i, (w, d, h) in enumerate(((.21, .28, .012), (.2, .27, .008), (.13, .2, .03))):
        block(p, (w, d, h), (-.05 + .02 * i, -.02, (.148, .158, .177)[i]), SPINES[i * 2 % 5], 0, (0, 0, (.1, -.12, .3)[i]), 'd')


@home
def lamp(p):
    turn(p, [(.058, 0), (.062, .007), (.048, .02), (.074, .07), (.08, .11), (.06, .16), (.024, .2), (.017, .225), (.02, .235)], 'gloss_5b3a26', seg=14, hard=1)
    turn(p, [(.011, 0), (.011, .06), (0, .06)], BRASS, (0, 0, .23), seg=6)
    turn(p, [(.012, 0), (.03, .035), (.024, .06), (0, .07)], CREAM, (.004, 0, .285), (0, .1, 0), 8, 1.4)
    skin(p, [ring(.165, .165, 0, 16), ring(.095, .095, .17, 16)], SHEET, (.008, 0, .235), (.05, .13, 0), cap=(0, 0), thick=.004)
    tube(p, curve([(0, .055, .008), (.03, .1, .005), (-.02, .16, .005), (.02, .22, .005)], 3), .0035, INK, 4)


def drawer(p, x, z, w, h, y, out=0., tilt=0., knobs=(0,), mat=WOOD):
    """A drawer front standing at y, pulled `out`, with its sides behind it if that shows."""
    block(p, (w, .02, h), (x, y - out - .01, z), mat, .004, (0, tilt, 0))
    if out > .02:
        block(p, (w - .04, out + .02, h - .05), (x, y - out / 2 + .01, z - .01), mat, 0, drop='fb')
    for k in knobs:
        turn(p, [(.008, 0), (.008, .012), (.019, .02), (.015, .03), (0, .033)], WOOD, (x + k, y - out - .02, z), FRONT, 7)


@home
def chest_drawers(p):
    for s in (-1, 1):
        block(p, (.02, .41, .86), (s * .385, .005, .45), WOOD, .003, drop='u')
    block(p, (.82, .44, .024), (0, 0, .893), WOOD, .007)
    block(p, (.75, .01, .8), (0, -.165, .48), INK, 0, drop='lrudb')
    block(p, (.75, .02, .07), (0, -.17, .045), WOOD, 0, drop='lrdb')
    block(p, (.75, .006, .84), (0, .205, .46), WOOD, 0, drop='lrudf')
    drawer(p, -.188, .8, .37, .145, -.18, .012, .008)
    drawer(p, .188, .8, .37, .145, -.18, .05, -.012)
    drawer(p, 0, .618, .746, .2, -.18, 0, 0, (-.22, .22))
    drawer(p, 0, .408, .746, .2, -.18, .085, .013, (-.22, .22))
    drawer(p, 0, .195, .746, .205, -.18, .006, -.004, (-.22, .22))
    pad(p, (.66, .1, .06), (0, -.222, .492), SHEET, (6, 2, 2), .4, lump=.025)
    skin(p, [[(x + .02 * sin(j * 2 + x * 30), -.262 - y + .006 * sin(x * 60), z) for x in (.1, .14, .18, .23, .27)] for j, (y, z) in enumerate(((-.03, .515), (.006, .522), (.018, .47), (.016, .38), (.02, .3)))],
         SHEET, wrap=False, thick=.006, hard=1.4)


# ---- living room --------------------------------------------------------------------------------------------------

@home
def sofa(p):
    """Seat height .45 in front, less where he sat."""
    for x in (-.78, .78):
        for y in (-.34, .34):
            block(p, (.06, .06, .07), (x, y, .035), WOOD, 0, drop='du')
    pad(p, (1.6, .8, .27), (0, .01, .2), VELOUR, (4, 2, 2), .06, lambda v: v - V((0, 0, .025 * (1 - (v.x / .8) ** 2) * (v.z < 0))))
    for s in (-1, 1):
        pad(p, (.23, .88, .56), (s * .835, -.005, .35), VELOUR, (3, 5, 4), .3,
            lambda v, s=s: V((v.x * (1 + .5 * max(0, v.z)) + s * .05 * max(0, v.z), v.y, v.z - .04 * exp(-((v.y + .1) / .2) ** 2) * (v.z > .1))), (0, 0, s * .02), .008)
    pad(p, (1.62, .24, .62), (0, .33, .55), VELOUR, (5, 2, 4), .2, lambda v: v + V((0, 0, -.04 * (1 - (v.x / .8) ** 2) * (v.z > .1))), (-.17, 0, 0), .01)
    pad(p, (.76, .7, .19), (-.385, -.09, .405), VELOUR, (6, 5, 2), .32, dent(.02, .02, .22, .075), (.02, .015, .015), .01)
    pad(p, (.76, .7, .19), (.388, -.08, .415), VELOUR, (6, 5, 2), .32, dent(-.03, 0, .3, .03), (.03, -.01, -.03), .01)
    slump = lambda v: V((v.x * (1 - .12 * v.z), v.y * (1 - .5 * v.z), v.z - .05 * exp(-(v.x / .16) ** 2) * (v.z > .05)))
    pad(p, (.74, .22, .46), (-.385, .16, .68), VELOUR, (6, 2, 4), .5, slump, (-.2, .03, .02), .014)
    pad(p, (.74, .22, .45), (.38, .12, .665), VELOUR, (6, 2, 4), .5, slump, (-.33, -.05, -.04), .014)
    pad(p, (.42, .15, .42), (.6, -.06, .62), 'flat_6a5842', (5, 2, 5), .3, lambda v: V((v.x, v.y * (1.25 - 9 * (v.x ** 2 + v.z ** 2)), v.z)), (-.45, .45, -.3), .012)


@home
def armchair(p):
    """High-backed wing chair. Seat height .47."""
    for s in (-1, 1):
        tube(p, ((s * .27, -.27, .18), (s * .29, -.31, 0)), (.024, .014), WOOD, 7)
        tube(p, ((s * .26, .26, .18), (s * .27, .33, 0)), (.024, .014), WOOD, 7)
        pad(p, (.11, .64, .34), (s * .305, -.02, .35), VELOUR, (2, 3, 2), .12)
        pad(p, (.155, .62, .13), (s * .32, -.04, .56), VELOUR, (3, 5, 2), .55, lambda v: v - V((0, 0, .02 * exp(-((v.y + .12) / .12) ** 2) * (v.z > 0))), (.05, 0, s * -.03), .006)
        pad(p, (.085, .34, .5), (s * .3, .2, .84), VELOUR, (2, 4, 5), .22,
            lambda v: V((v.x, v.y + (.17 * (v.z - .06) ** 2 / .1 + .06 * (v.z < -.1)) * (v.y < .1), v.z + .1 * v.y)), (-.14, 0, s * .16))
    pad(p, (.62, .64, .24), (0, 0, .28), VELOUR, (3, 3, 2), .1)
    pad(p, (.62, .17, .8), (0, .31, .72), VELOUR, (4, 2, 6), .2, lambda v: v + V((0, -.02 * sin(v.z * 9), -.35 * v.x * v.x * (v.z > .2))), (-.17, 0, 0))
    pad(p, (.52, .58, .17), (0, -.06, .435), VELOUR, (5, 5, 2), .35, dent(0, 0, .2, .055), (.04, 0, .02), .008)
    lace = [(.215, .8), (.225, .93), (.245, 1.05), (.29, 1.115), (.36, 1.12), (.41, 1.07), (.42, .98)]
    skin(p, [[(x * .42 + .02, y - .012 - .012 * abs(sin(x * 9)), z - .16 * x * x + .012 * sin(i + x * 5)) for x in (-.5, -.3, -.1, .1, .3, .5)] for i, (y, z) in enumerate(lace)],
         SHEET, wrap=False, thick=.006, hard=1.4)


@home
def coffee_table(p):
    """Top at .42. Clear for props right of x = -.1."""
    skin(p, [rrect(1.03, .46, .05, .392), rrect(1.05, .48, .06, .4), rrect(1.05, .48, .06, .414), rrect(1.03, .46, .05, .42)], WOOD)
    for sx in (-1, 1):
        for sy in (-1, 1):
            tube(p, ((sx * .42, sy * .16, .395), (sx * .48, sy * .2, 0)), (.019, .011), WOOD, 7)
        block(p, (.02, .35, .025), (sx * .45, 0, .18), WOOD, .003)
    for y in (-.13, -.045, .045, .13):
        tube(p, [(-.45, y, .18), (.45, y, .18)], .007, WOOD, 5)
    for i, (x, a) in enumerate(((.12, .1), (.16, -.2), (-.2, .05))):
        block(p, (.29, .21, .009), (x, 0, (.193, .203, .193)[i]), SPINES[(4, 1, 3)[i]], 0, (0, 0, a), 'd')
    turn(p, [(.05, 0), (.066, .012), (.07, .03), (.06, .032), (.052, .014), (0, .012)], 'gloss_4d3826', (-.27, .06, .42), seg=12)
    for a, b in ((.3, .035), (2.1, .03), (4, .04), (5.2, .02)):
        x, y = -.27 + b * cos(a), .06 + b * sin(a)
        tube(p, [(x, y, .437), (x + .02 * cos(a * 3), y + .02 * sin(a * 3), .442)], .004, PAPER, 4)
    turn(p, [(.036, 0), (.04, .008), (.04, .092), (.036, .092), (.035, .02), (0, .018)], CREAM, (-.39, -.09, .42), seg=12)
    tube(p, curve([(-.43, -.09, .50), (-.46, -.095, .49), (-.46, -.095, .45), (-.43, -.09, .438)], 2), .006, CREAM, 5)
    block(p, (.052, .17, .02), (-.17, -.12, .43), DARK, .005, (0, 0, .5), 'd')


@home
def tv(p):
    """Screen .46 x .35, centre at (-.075, .74), facing front."""
    for s in (-1, 1):
        block(p, (.018, .4, .46), (s * .352, 0, .25), WOOD, .002, drop='d')
        for y in (-.17, .17):
            turn(p, [(.02, 0), (.02, .02), (0, .02)], INK, (s * .33, y, 0), seg=6)
    block(p, (.74, .42, .022), (0, 0, .491), WOOD, .005)
    for z in (.07, .285):
        block(p, (.686, .38, .015), (0, .005, z), WOOD, 0, drop='lr')
    block(p, (.686, .006, .4), (0, .19, .28), WOOD, 0, drop='lrud')
    block(p, (.42, .3, .085), (-.05, -.03, .336), DARK, .005, (0, 0, .03), 'db')
    block(p, (.19, .004, .022), (-.115, -.183, .352), GLASS, 0, (0, 0, .03), 'b')
    block(p, (.075, .004, .02), (.075, -.177, .352), 'gloss_12241e', 0, (0, 0, .03), 'b')
    for i in range(6):
        block(p, (.19, .105, .025), (-.18 + .008 * (i % 3), -.06, .092 + .0255 * i), (DARK, SPINES[2], DARK, SPINES[0], DARK, SPINES[4])[i], 0, (0, 0, R.uniform(-.07, .07)), 'd')
    for i, h in enumerate((.19, .19, .19)):
        block(p, (.026, .105, h), (.12 + .03 * i, -.05, .078 + h / 2), (DARK, SPINES[1], DARK)[i], 0, (0, .03 * i, 0), 'd')
    # the set: veneered shell, tube housing behind, dark front with the works down the right
    skin(p, [rrect(.36, .28, .02, -.21, y=-.03), rrect(.42, .33, .02, -.09, y=-.03), rrect(.6, .43, .02, -.02), rrect(.66, .47, .014, .01), rrect(.66, .47, .014, .185)], WOOD, (0, 0, .738), FRONT, cap=(1, 0))
    skin(p, [rrect(.66, .47, .014, .185), rrect(.644, .454, .012, .197), rrect(.484, .374, .03, .197, x=-.075), rrect(.448, .338, .035, .178, x=-.075)], DARK, (0, 0, .738), FRONT, cap=(0, 0))
    s = part(p, 'screen', (-.075, -.178, .738))
    g = lambda n: [2 * i / n - 1 for i in range(n + 1)]
    skin(s, [[(x * .232, -.016 * (1 - x * x * .8) * (1 - z * z * .8), z * .177) for x in g(6)] for z in g(4)], 'gloss_0e1312', wrap=False)
    block(p, (.115, .41, .004), (.245, -.198, .738), STEEL, 0, drop='b')
    for z in (.88, .81):
        turn(p, [(.029, 0), (.027, .02), (.014, .022), (.012, .012), (0, .012)], DARK, (.245, -.2, z), FRONT, 12)
    for i in range(4):
        block(p, (.018, .012, .012), (.214 + .021 * i, -.204, .748), CREAM, 0, drop='b')
    for i in range(7):
        block(p, (.08, .003, .007), (.245, -.2015, .7 - .021 * i), INK, 0, drop='b')
    turn(p, [(.05, 0), (.045, .018), (.018, .03), (0, .034)], DARK, (.08, .02, .973), seg=10)
    tube(p, [(.07, .02, 1.0), (-.17, .03, 1.33)], .0035, STEEL, 4)
    tube(p, [(.09, .02, 1.0), (.27, -.02, 1.36)], .0035, STEEL, 4)


def books(p, x, x1, y, z, h, d=.17):
    """Spines at y. The last one or two lean into the gap."""
    while x < x1 - .02:
        w, t = R.uniform(.016, .044), h * R.uniform(.66, 1)
        lean = R.uniform(.12, .22) if x + w > x1 - .06 else R.uniform(-.01, .02)
        block(p, (w * .95, d * R.uniform(.85, 1), t), (x + w / 2 + t / 2 * sin(lean), y + d / 2 + R.uniform(0, .02), z + t / 2 - .002), R.choice(SPINES), 0, (0, lean, 0), 'bd')
        x += w + (.03 if lean > .1 else 0)


def lady(p, loc, mat=CREAM, s=1.):
    """A china lady in a crinoline. No face: they never had much of one."""
    turn(p, [(r * s, z * s) for r, z in ((.05, 0), (.052, .012), (.043, .05), (.024, .082), (.011, .097), (.018, .122), (.015, .134), (.006, .142), (.013, .155), (.011, .17), (0, .176))], mat, loc, seg=9, hard=1.3)


@home
def shelves(p):
    zs = (.06, .41, .76, 1.09, 1.4)
    for s in (-1, 1):
        block(p, (.02, .28, 1.74), (s * .42, 0, .87), WOOD, .002, drop='du')
    block(p, (.88, .3, .024), (0, 0, 1.75), WOOD, .005)
    block(p, (.82, .006, 1.7), (0, .137, .89), WOOD, 0, drop='lrud')
    block(p, (.82, .02, .05), (0, -.11, .025), WOOD, 0, drop='lrudb')
    for i, z in enumerate(zs):
        block(p, (.82, .272, .018), (0, 0, z), WOOD, 0, (0, .004 * (i % 2), 0), 'lrb')
    z = [a + .009 for a in zs]
    books(p, -.405, -.02, -.09, z[0], .31, .2)
    block(p, (.33, .25, .14), (.2, .0, z[0] + .07), 'flat_7b6246', .003, (0, 0, -.06), 'd')
    block(p, (.26, .2, .03), (.19, -.01, z[0] + .155), SPINES[3], 0, (0, 0, .2), 'd')
    books(p, -.03, .37, -.08, z[1], .24)
    for i in range(5):
        block(p, (.19, .105, .025), (-.28 + .006 * (i % 2), -.05, z[1] + .0125 + .0255 * i), (DARK, SPINES[4], DARK, DARK, SPINES[2])[i], 0, (0, 0, R.uniform(-.09, .09)), 'd')
    books(p, -.4, .08, -.08, z[2], .22)
    lady(p, (.27, -.03, z[2]), s=1.2)
    books(p, -.12, .24, -.075, z[3], .2, .14)
    turn(p, [(.03, 0), (.05, .03), (.055, .07), (.035, .12), (.02, .15), (.028, .165), (.022, .165), (0, .13)], 'gloss_4a5648', (-.29, -.02, z[3]), seg=10, hard=1.2)
    for x, w, h, a in ((-.2, .15, .2, .25), (.02, .11, .14, -.15)):       # photographs, faces to the wall now
        block(p, (w, .014, h), (x, .0, z[4] + h / 2 - .004), BRASS, .003, (-.2, 0, a))
        block(p, (w - .03, .004, h - .03), (x + .009 * sin(a), -.009, z[4] + h / 2 - .004), PAPER, 0, (-.2, 0, a), 'b')
    lady(p, (.28, -.02, z[4]), 'gloss_6f6a5c')
    # a spider plant nobody has watered
    turn(p, [(.05, 0), (.07, .1), (.074, .1), (.074, .12), (.062, .12), (.06, .105), (0, .1)], 'gloss_6b4433', (.24, .02, 1.762), seg=10)
    for i in range(9):
        a, l = i * 2.4 + .3, R.uniform(.16, .25)
        rows = [[(.24 + cos(a) * l * t - sin(a) * w * s, .02 + sin(a) * l * t * .7 + cos(a) * w * s, max(1.768, 1.865 + h * l)) for s in (-1, 1)]
                for t, h, w in ((.1, 0, .006), (.4, .5, .009), (.75, .45, .008), (1, -.35, .001))]
        skin(p, rows, 'flat_6e6243', wrap=False, thick=.0015, hard=2)


@home
def gas_fire(p):
    """Not in the contract, free to use: a panel gas fire in a wood-effect case."""
    for s in (-1, 1):
        block(p, (.05, .19, .56), (s * .33, 0, .29), WOOD, .006, drop='d')
    block(p, (.74, .23, .03), (0, -.01, .585), WOOD, .007)
    block(p, (.61, .15, .5), (0, .01, .28), 'metal_5a4a36', 0, drop='udb')
    block(p, (.61, .03, .1), (0, -.075, .515), 'metal_5a4a36', .006, drop='lrb')
    for i in range(12):
        block(p, (.03, .006, .05), (-.264 + .048 * i, -.091, .515), INK, 0, drop='b')
    block(p, (.61, .05, .07), (0, -.075, .04), 'metal_5a4a36', .01, (-.3, 0, 0), 'lrd')
    for i in range(4):                                      # four radiants, one cracked
        x = -.21 + .14 * i
        skin(p, [rrect(.115, .3, .012, 0, x=x), rrect(.105, .29, .012, .022, x=x), rrect(.085, .27, .012, .006, x=x)], PAPER, (0, -.066, .28), FRONT, cap=(0, 1))
        for j in range(4):
            block(p, (.075, .008, .012), (x, -.074, .18 + .067 * j), 'flat_5e4b38', 0, (0, .25 if (i, j) == (2, 1) else 0, 0), 'b')
    for z in (.17, .24, .31, .38):
        tube(p, [(-.3, -.1, z), (.3, -.1, z)], .004, STEEL, 4)
    turn(p, [(.02, 0), (.018, .018), (0, .018)], DARK, (.33, -.095, .47), FRONT, 8)


# ---- kitchen ------------------------------------------------------------------------------------------------------

def tap(p, loc, yaw=0., reach=.085, turned=0.):
    """A pillar tap, spout to the front unless yawed."""
    j = pose(p, loc, (0, 0, yaw))
    turn(j, [(.019, 0), (.016, .008), (.013, .012), (.013, .05), (.009, .056), (.009, .07), (0, .07)], STEEL, seg=8)
    tube(j, curve([(0, 0, .035), (0, -reach * .55, .05), (0, -reach, .03)], 2), .0095, STEEL, 6)
    for a in (turned, turned + pi / 2):
        block(j, (.056, .012, .012), (0, 0, .076), STEEL, .004, (0, 0, a))


def cupboard(p, x0, x1, z0, z1, y, ajar=0., droop=0., bar=True):
    """A cream melamine door or drawer front with a wooden pull along the top (or the bottom, on wall units). ajar < 0 swings it about its left edge."""
    w, h = x1 - x0 - .006, z1 - z0 - .006
    j = pose(p, (x0 + .003, y, (z0 + z1) / 2), (0, droop, ajar))
    block(j, (w, .019, h), (w / 2, -.0095, 0), ENAMEL, .003, drop='' if ajar else 'b')
    block(j, (w, .026, .024), (w / 2, -.013, (h / 2 - .012) * (1 if bar else -1)), WOOD, .004, drop='' if ajar else 'b')


@home
def kitchen_run(p):
    """Worktop at .91, clear from x = -1.2 to -.25. Sink bowl centred on x = .55. Wall cupboards (depth .3, from z 1.44) over the left metre."""
    block(p, (2.37, .55, .76), (0, .015, .49), INK, 0, drop='udb')
    for x in (-1.191, 1.191):
        block(p, (.018, .57, .87), (x, .012, .435), ENAMEL, .002, drop='udb')
    block(p, (2.36, .02, .1), (0, -.22, .05), 'flat_2a2019', 0, drop='udb')
    y = -.262
    cupboard(p, -1.2, -.7, .72, .865, y), cupboard(p, -1.2, -.7, .105, .72, y, 0, .004)
    for i, z in enumerate((.72, .565, .335, .105)):
        cupboard(p, -.7, -.2, z, (.865, .72, .565, .335)[i], y - (0, .045, 0, .008)[i], 0, (0, .012, 0, -.006)[i])
    cupboard(p, -.2, .3, .105, .865, y, -.32), cupboard(p, .3, .8, .105, .865, y, 0, .009), cupboard(p, .8, 1.2, .105, .865, y)
    top = [(-.296, .872), (-.305, .884), (-.302, .902), (-.288, .91), (.272, .91), (.284, .917), (.287, .944), (.3, .944), (.3, .872)]
    for a, b in ((-1.2, -.2), (.8, 1.2)):
        skin(p, [[(x, u, v) for u, v in top] for x in (a, b)], 'flat_6f6656')
    skin(p, [rrect(1, .6, .01, .87, 4, .3), rrect(1, .6, .01, .905, 4, .3), rrect(.985, .585, .01, .912, 4, .3), rrect(.43, .37, .06, .909, 4, .55, -.03),
             rrect(.41, .35, .06, .895, 4, .55, -.03), rrect(.38, .32, .06, .76, 4, .55, -.03), rrect(.3, .24, .05, .75, 4, .55, -.03)], STEEL, cap=(0, 1))
    block(p, (1, .014, .045), (.3, .292, .93), STEEL, 0, drop='bd')
    for i in range(6):
        block(p, (.38, .014, .006), (.08, -.2 + .066 * i, .913), STEEL, 0, drop='d')
    turn(p, [(.022, 0), (.02, .003), (0, .003)], INK, (.55, -.03, .751), seg=8)
    block(p, (.2, .045, .03), (.55, .215, .925), STEEL, .008, drop='d')
    tube(p, curve([(.55, .215, .935), (.55, .215, 1.09), (.55, .17, 1.165), (.55, .09, 1.165), (.55, .05, 1.11)], 3), .0105, STEEL, 7)
    for x in (.475, .625):
        turn(p, [(.012, 0), (.012, .025), (.021, .03), (.019, .055), (0, .058)], STEEL, (x, .215, .938), seg=7)
    block(p, (2.4, .008, .5), (0, .296, 1.19), 'tile_white', 0, drop='bdlr')
    # what is left of the washing up
    for i in range(3):
        turn(p, [(.07, 0), (.122, .014), (.12, .018), (.075, .006), (0, .006)], CREAM, (.02 + .006 * i, .03, .919 + .009 * i), (.02 * i, 0, 0), 12)
    turn(p, [(.04, 0), (.041, .08), (.036, .092), (0, .092)], CREAM, (.215, .1, .916), seg=10)
    turn(p, [(.033, 0), (.036, .01), (.036, .13), (.03, .16), (.012, .175), (.012, .2), (0, .2)], ENAMEL, (.31, .235, .911), seg=9)
    # wall cupboards, one door never shut
    block(p, (1, .28, .66), (-.7, .16, 1.77), ENAMEL, .003, drop='b')
    block(p, (.96, .002, .62), (-.7, .0185, 1.77), INK, 0, drop='b')
    cupboard(p, -1.2, -.7, 1.44, 2.1, .02, 0, -.006, False), cupboard(p, -.7, -.2, 1.44, 2.1, .02, -.5, .01, False)


def knob(p, x, z, y, a=0., r=.021, mat=DARK):
    turn(p, [(r * 1.15, 0), (r, .008), (r * .9, .02), (0, .02)], mat, (x, y, z), FRONT, 9)
    block(p, (.007, .008, r * 1.8), (x, y - .023, z), mat, .002, (0, a, 0), 'b')


@home
def cooker(p):
    """Hob at .91; eye-level grill to 1.43."""
    block(p, (.55, .56, .8), (0, .02, .475), ENAMEL, .006, drop='db')
    block(p, (.52, .5, .08), (0, .03, .04), INK, 0, drop='udb')
    block(p, (.56, .6, .028), (0, 0, .888), ENAMEL, .009)
    block(p, (.545, .035, .095), (0, -.272, .815), ENAMEL, .006, (-.12, 0, 0), 'b')
    for i in range(5):
        knob(p, -.2 + .1 * i, .815, -.29, (0, .9, 0, 0, -.5)[i])
    # oven door, the glass gone brown
    skin(p, [rrect(.51, .5, .02, 0), rrect(.51, .5, .02, .022), rrect(.495, .485, .02, .03), rrect(.35, .24, .03, .03, y=-.02), rrect(.335, .225, .03, .022, y=-.02)], ENAMEL, (0, -.262, .5), FRONT, cap=(0, 0))
    skin(p, [rrect(.34, .23, .03, .0225, y=-.02)], 'gloss_1c130c', (0, -.262, .5), FRONT, cap=(0, 1))
    tube(p, curve([(-.2, -.292, .715), (-.19, -.33, .715), (0, -.335, .713), (.19, -.33, .715), (.2, -.292, .715)], 2), .009, STEEL, 6)
    block(p, (.51, .025, .13), (0, -.27, .165), ENAMEL, .005, (0, .006, 0), 'b')
    for x in (-.13, .13):
        for y in (-.14, .1):
            turn(p, [(.06, 0), (.055, .006), (.036, .01), (.036, .02), (.03, .026), (0, .026)], INK, (x, y, .902), seg=9)
            for a in (.785, 2.356):
                block(p, (.21, .009, .014), (x, y, .936), INK, 0, (0, 0, a), 'd')
    # splashback and grill
    for s in (-1, 1):
        block(p, (.022, .12, .42), (s * .262, .225, 1.11), ENAMEL, .004, drop='du')
    block(p, (.51, .012, .42), (0, .27, 1.11), ENAMEL, 0, drop='udlr')
    skin(p, [rrect(.55, .13, .012, -.21), rrect(.55, .13, .012, .12), rrect(.54, .12, .012, .13), rrect(.49, .07, .008, .13, y=-.012), rrect(.47, .055, .008, -.02, y=-.012)], ENAMEL, (0, .09, 1.365), FRONT, hard=.6)
    block(p, (.45, .2, .012), (.0, .02, 1.335), INK, 0, (0, .01, 0))
    tube(p, curve([(-.05, -.07, 1.337), (-.045, -.17, 1.338), (.045, -.17, 1.338), (.05, -.07, 1.337)], 2), .008, INK, 5)
    # last night's pan
    turn(p, [(.085, 0), (.092, .006), (.094, .085), (.098, .088), (.09, .088), (.086, .02), (0, .018)], STEEL, (.13, -.14, .944), seg=14)
    tube(p, [(.2, -.2, 1.018), (.25, -.245, 1.024), (.33, -.315, 1.03)], .011, INK, 6)


@home
def fridge(p):
    """Doors flat at y = -.29, 1.10-1.40 clear for paper; the round magnet at x = .08, z = 1.31 is for the photograph."""
    block(p, (.55, .5, 1.42), (0, .04, .75), ENAMEL, .006, drop='db')
    block(p, (.5, .4, .05), (0, .05, .025), INK, 0, drop='udb')
    for z, h in ((.335, .55), (1.033, .83)):
        block(p, (.548, .008, h - .02), (0, -.213, z), INK, 0, drop='fb')
        block(p, (.552, .072, h), (0, -.253, z), ENAMEL, .014, (0, .003 * (z < .5), 0), 'b')
    for z in (.5, .76):
        block(p, (.026, .03, .2), (-.235, -.302, z), STEEL, .007, drop='b')
    block(p, (.08, .004, .018), (.2, -.291, 1.4), STEEL, 0, drop='b')
    turn(p, [(.017, 0), (.015, .008), (0, .009)], 'gloss_5c1f1a', (.08, -.289, 1.31), FRONT, 9)
    for x, z, w, h, mat, a in ((-.12, 1.36, .035, .035, 'gloss_2f4a34', .2), (-.05, 1.22, .05, .03, SPINES[2], -.1), (.17, 1.05, .04, .055, 'gloss_5c1f1a', .1),
                               (-.16, 1.14, .02, .045, SPINES[3], .3), (-.02, .98, .06, .04, PAPER, -.05)):
        block(p, (w, .008, h), (x, -.292, z), mat, .002, (0, a, 0), 'b')
    block(p, (.11, .002, .16), (.14, -.2905, .92), PAPER, 0, (0, .06, 0), 'b')
    block(p, (.045, .008, .02), (.14, -.294, .992), DARK, .002, drop='b')
    # tins and a cereal box pushed to the back
    block(p, (.19, .06, .28), (-.13, .16, 1.6), 'flat_6b5b3e', .002, (0, 0, .15), 'd')
    turn(p, [(.1, 0), (.1, .09), (.104, .09), (.104, .11), (0, .115)], 'metal_4d3a2c', (.12, .1, 1.46), seg=14)


@home
def kettle(p):
    turn(p, [(.088, 0), (.092, .006), (.092, .02)], INK, seg=14)
    turn(p, [(.092, .02), (.1, .03), (.103, .06), (.097, .1), (.078, .135), (.05, .155), (.047, .152), (.044, .16), (.02, .168), (0, .169)], STEEL, seg=16, hard=1)
    turn(p, [(.008, 0), (.008, .008), (.016, .014), (.013, .026), (0, .028)], INK, (0, 0, .167), seg=8)
    tube(p, [(-.08, 0, .08), (-.115, 0, .1), (-.14, 0, .135), (-.158, 0, .148)], (.026, .019, .014, .0125), STEEL, 8)
    tube(p, curve([(-.07, 0, .135), (-.085, 0, .2), (-.05, 0, .245), (.03, 0, .25), (.085, 0, .215), (.1, 0, .15), (.096, 0, .1)], 2), .0095, INK, 7)
    block(p, (.03, .04, .04), (.1, 0, .05), INK, .006)


@home
def table(p):
    """Top at .75."""
    skin(p, [rrect(1.1, .69, .05, .722, 4), rrect(1.12, .71, .06, .726, 4), rrect(1.12, .71, .06, .745, 4)], STEEL, cap=(0, 0))
    skin(p, [rrect(1.12, .71, .06, .745, 4), rrect(1.112, .702, .056, .75, 4)], ENAMEL, cap=(0, 1))
    for s in (-1, 1):
        block(p, (.9, .018, .075), (0, s * .27, .686), WOOD, 0, drop='ulr')
        block(p, (.018, .54, .075), (s * .45, 0, .686), WOOD, 0, drop='ufb')
        for t in (-1, 1):
            tube(p, ((s * .45, t * .27, .723), (s * .505, t * .315, 0)), (.024, .013), WOOD, 7)
            turn(p, [(.016, 0), (.015, .03)], INK, (s * .504, t * .314, 0), seg=7)
    # the leaf at one end hangs a little: its stay has gone
    block(p, (.004, .69, .002), (.3, 0, .7508), INK, 0, drop='d')


@home
def chair(p):
    """Tube and vinyl. Seat .47, front towards the sitter's knees."""
    for s in (-1, 1):
        tube(p, curve([(s * .165, .225, .8), (s * .178, .2, .62), (s * .182, .15, .45), (s * .19, .215, .0)], 3), .0115, STEEL, 6)
        tube(p, curve([(s * .18, .155, .43), (s * .18, -.13, .432), (s * .183, -.175, .4), (s * .195, -.215, 0)], 3), .0115, STEEL, 6)
        for y in (.213, -.213):
            turn(p, [(.016, 0), (.0145, .032), (0, .033)], INK, (s * .1935, y, 0), seg=6)
    tube(p, [(-.18, -.13, .43), (.18, -.13, .43)], .009, STEEL, 5)
    pad(p, (.41, .4, .058), (0, -.02, .462), 'gloss_40291d', (4, 4, 2), .28, dent(0, .02, .14, .012), (.02, 0, .02), .003)
    pad(p, (.39, .04, .21), (0, .2, .705), 'gloss_40291d', (4, 2, 3), .3, lambda v: v + V((0, -.45 * v.x * v.x, 0)), (-.13, .02, 0), .002)
    block(p, (.012, .07, .002), (.09, -.13, .4915), 'flat_9c8a66', 0, (0, .02, .4), 'd')     # the split, and its foam


@home
def washing_machine(p):
    """Door hinges on its left. Opening .3 across, centred on z = .42."""
    k, z = 4, .425
    skin(p, [rrect(.595, .85, .012, -.275, k), rrect(.595, .85, .012, .262, k), rrect(.58, .835, .012, .27, k), ring(.172, .172, .27, 16), ring(.16, .16, .262, 16), ring(.15, .15, .2, 16)], ENAMEL, (0, 0, z), FRONT, cap=(1, 0), hard=.6)
    skin(p, [ring(.15, .15, .2, 16), ring(.215, .215, .17, 16), ring(.215, .215, -.12, 16)], STEEL, (0, 0, z), FRONT, cap=(0, 1))
    block(p, (.58, .02, .105), (0, -.277, .785), DARK, .005, drop='b')
    block(p, (.17, .012, .075), (-.19, -.288, .785), ENAMEL, .004, (0, .012, 0), 'b')
    block(p, (.09, .008, .012), (-.19, -.296, .762), INK, 0, drop='b')
    knob(p, .2, .785, -.287, .7, .032, ENAMEL)
    knob(p, .09, .785, -.287, -.4, .018, ENAMEL)
    for i in range(3):
        block(p, (.018, .008, .012), (-.065 + .032 * i, -.289, .785), ENAMEL, 0, drop='b')
    block(p, (.56, .008, .075), (0, -.272, .05), DARK, .003, drop='b')
    d = part(p, 'door', (-.178, -.27, .425))
    turn(d, [(.13, .004), (.168, .002), (.181, .01), (.172, .032), (.14, .036), (.13, .024), (.13, .004)], ENAMEL, (.178, 0, 0), FRONT, 20, 1, (0, 0))
    turn(d, [(0, -.028), (.06, -.022), (.11, -.002), (.131, .016), (.131, .004), (.11, -.03), (.06, -.05), (0, -.056)], GLASS, (.178, 0, 0), FRONT, 14, 1.2)
    pad(d, (.2, .05, .13), (.18, -.002, -.05), SHEET, (5, 2, 4), .7, lump=.02)              # left in wet
    block(d, (.028, .03, .085), (.335, -.03, 0), DARK, .006)


@home
def ironing_board(p):
    """Board at .87."""
    half = [(-.62, .1), (-.595, .15), (-.55, .165), (0, .165), (.25, .148), (.44, .105), (.56, .055), (.615, .018)]
    out = half + [(x, -y) for x, y in half[::-1]]
    skin(p, [[(x * k, y * k, z) for x, y in out] for k, z in ((.975, .832), (1, .84), (1, .858), (.985, .868))], SHEET, hard=1)
    for s in (-1, 1):
        tube(p, [(-.4, s * .1, .02), (.26, s * .1, .835)], .0105, STEEL, 6)
        tube(p, [(.42, s * .075, .02), (-.24, s * .075, .835)], .0105, STEEL, 6)
    for x, w in ((-.41, .17), (.43, .14)):
        tube(p, [(x, -w, .016), (x, w, .016)], .0125, STEEL, 6)
        for s in (-1, 1):
            turn(p, [(.017, -.02), (.017, .02), (0, .021)], INK, (x, s * w, .017), (pi / 2 * -s, 0, 0), 6)
    sole = [(0, .052), (.1, .054), (.165, .042), (.215, .02), (.235, 0)]
    sole = sole + [(z, -y) for z, y in sole[-2::-1]]
    mark = lambda k, x: [(x, y * k, .872 + .115 + (z - .115) * k) for z, y in sole]
    skin(p, [mark(1, -.47), mark(1, -.462), mark(.94, -.455), mark(.86, -.425), mark(.55, -.405)], ENAMEL, hard=.6)
    skin(p, [mark(1.01, -.472), mark(1.01, -.4695)], STEEL, hard=.6)
    tube(p, curve([(-.41, 0, .93), (-.36, 0, .945), (-.35, 0, 1.0), (-.365, 0, 1.05), (-.41, 0, 1.06)], 2), .013, DARK, 6)
    tube(p, curve([(-.41, .02, .9), (-.38, .09, .885), (-.36, .17, .876), (-.35, .19, .8), (-.33, .185, .62), (-.35, .2, .45)], 3), .0045, INK, 4)
    # its own outline, burnt into the cover
    skin(p, [[(-z, y, 0) for z, y in sole]], 'flat_2f2015', (.16, -.02, .8695), (0, 0, -.5), cap=(0, 1))


@home
def cat_bowl(p):
    """Letters lean back on the sloping side to be read from above."""
    turn(p, [(.092, 0), (.095, .005), (.074, .058), (.069, .061), (.064, .057), (.057, .022), (0, .02)], CREAM, seg=20)
    def at(x, y):                                           # round the cone, a hair proud of it
        r, a = .0857 - .368 * y, x / .0845
        return r * sin(a), -r * cos(a), .0315 + .93 * y
    write(p, 'BISCUIT', at, .0165, .032, .0052, 'flat_3a2114')
    pad(p, (.098, .09, .016), (.003, .004, .027), 'flat_4a3222', (4, 4, 2), .8, lump=.006)


# ---- bathroom -----------------------------------------------------------------------------------------------------

@home
def bath(p):
    """Rim .55, standing depth inside: floor at z .16, 1.2 x .38."""
    k = 5
    skin(p, [rrect(1.65, .67, .02, 0, k), rrect(1.65, .67, .02, .47, k), rrect(1.7, .72, .045, .478, k), rrect(1.7, .72, .045, .53, k), rrect(1.68, .7, .045, .547, k), rrect(1.53, .55, .15, .545, k),
             rrect(1.5, .52, .17, .51, k), rrect(1.4, .46, .18, .3, k, .02), rrect(1.24, .39, .17, .18, k, .02), rrect(1.05, .28, .12, .16, k, .02)], ENAMEL, cap=(0, 1), hard=.95)
    skin(p, [rrect(1.443, .487, .176, .39, k, .012), rrect(1.43, .479, .177, .36, k, .013)], 'flat_655537', cap=(0, 0))      # tide mark
    for s in (-1, 1):
        tap(p, (.79, s * .1, .546), -pi / 2, .1, s * .3)
    turn(p, [(.024, 0), (.02, .004), (0, .004)], STEEL, (.725, 0, .44), (0, -1.35, 0), 9)
    turn(p, [(.024, 0), (.02, .003), (0, .001)], INK, (.48, 0, .1605), seg=9)
    turn(p, [(.028, 0), (.03, .01), (.03, .13), (.013, .15), (.013, .175), (0, .175)], 'gloss_3c4a3d', (-.77, .26, .546), seg=8)
    # a towel over the side
    path = [(-.29, .43), (-.31, .52), (-.335, .561), (-.36, .56), (-.374, .52), (-.378, .4), (-.372, .28), (-.38, .17)]
    skin(p, [[(-.3 + .42 * u + .02 * sin(i + u * 4), y - .010 * sin(u * 17 + i * .5) * (i > 4) - .004, z - .05 * u * (i in (0, 7)) + .004 * sin(u * 9 + i)) for u in (j / 8 for j in range(9))]
             for i, (y, z) in enumerate(path)], SHEET, wrap=False, thick=.012, hard=1.4)


@home
def shower_curtain(p):
    """Rail at 1.9. The curtain's node is at the rail's left end: scale its x to draw it back."""
    tube(p, [(-.8, 0, 1.9), (.8, 0, 1.9)], .0125, STEEL, 7)
    for s in (-1, 1):
        turn(p, [(.032, 0), (.03, .008), (.016, .012), (.013, .03)], STEEL, (s * .8, 0, 1.9), (0, -s * pi / 2, 0), 9)
    c, off = part(p, 'curtain', (-.8, 0, 1.9)), (3, 7)
    hang(c, .02, 1.58, -.045, -1.86, ENAMEL, 9, .05, 5, dips=((.29, .11, .09), (.69, .1, .06)), seed=1.7)
    for i in range(12):
        if i not in off:
            hoop(c, ring(.02, .025, n=7), .0028, INK, 3, (.03 + 1.54 * i / 11, 0, -.02), (pi / 2, 0, pi / 2 + R.uniform(-.3, .3)))


@home
def toilet(p):
    """Seat .42, cistern .8."""
    n = 14
    skin(p, [ring(a, b, z, n, 0, y, q) for a, b, z, y, q in (
        (.105, .2, 0, .05, 2.6), (.1, .195, .03, .05, 2.6), (.092, .18, .1, .04, 2.4), (.1, .185, .2, .02, 2.2), (.155, .23, .32, -.05, 2.2), (.18, .252, .385, -.075, 2.2), (.18, .252, .404, -.075, 2.2),
        (.14, .2, .404, -.085, 2.2), (.135, .195, .36, -.085, 2), (.085, .12, .25, -.05, 2), (.05, .06, .2, -.02, 2))], ENAMEL, hard=.9)
    skin(p, [ring(.0, .0, .262, 10, 0, -.055), ring(.095, .135, .262, 10, 0, -.055)], GLASS, cap=(0, 0))
    hoop(p, ring(.158, .222, n=16, sq=2.2), .027, DARK, 5, (.004, -.078, .418), (0, 0, .03), .42)
    skin(p, [ring(.178, .22, z, 14, sq=2.3) for z in (0, .012)], DARK, (.003, .128, .635), (FRONT[0] - .17, 0, .015))
    block(p, (.2, .22, .06), (0, .2, .388), ENAMEL, .01, drop='d')
    skin(p, [rrect(.36, .15, .03, .415, y=.262), rrect(.385, .165, .03, .52, y=.255), rrect(.395, .17, .03, .765, y=.252)], ENAMEL, cap=(0, 0))
    skin(p, [rrect(.405, .182, .03, .762, y=.249), rrect(.415, .19, .035, .772, y=.247), rrect(.41, .185, .035, .79, y=.248), rrect(.38, .155, .03, .8, y=.25)], ENAMEL, rot=(0, 0, .012), hard=1)
    tube(p, curve([(-.15, .165, .72), (-.15, .145, .72), (-.13, .14, .718), (-.075, .143, .706)], 2), .0075, STEEL, 5)
    tube(p, [(0, .18, .17), (0, .35, .17)], .052, ENAMEL, 9)
    turn(p, [(.018, 0), (.054, 0), (.054, .1), (.02, .1), (.02, .06)], PAPER, (.11, .25, .8), seg=11)


@home
def basin(p):
    """Rim .82."""
    skin(p, [ring(a, b, z, 14, 0, y, 2.5) for a, b, z, y in ((.12, .1, 0, .06), (.115, .096, .03, .06), (.08, .07, .1, .06), (.074, .066, .42, .06), (.1, .085, .62, .05), (.12, .1, .68, .04))], ENAMEL, cap=(0, 0), hard=1)
    skin(p, [ring(a, b, z, 18, 0, y, q) for a, b, z, y, q in ((.09, .08, .62, .04, 2.4), (.18, .15, .69, .01, 2.6), (.262, .205, .775, 0, 3), (.275, .215, .8, 0, 3.2), (.268, .208, .822, 0, 3.2),
        (.215, .135, .822, -.045, 2.6), (.205, .125, .805, -.045, 2.6), (.15, .09, .73, -.04, 2.3), (.05, .035, .695, -.03, 2))], ENAMEL, cap=(0, 1), hard=1)
    for s in (-1, 1):
        tap(p, (s * .15, .145, .822), turned=s * .4)
    turn(p, [(.02, 0), (.016, .003), (0, .001)], INK, (0, -.03, .695), seg=8)
    pad(p, (.075, .05, .024), (.03, .15, .834), 'gloss_8d7f63', (3, 3, 2), .6, dent(0, 0, .02, .005), (0, 0, .3))


@home
def mirror_cabinet(p):
    """The glass is the door's face; the door stands a finger open."""
    block(p, (.46, .11, .56), (0, -.055, .02), ENAMEL, .004, drop='b')
    block(p, (.43, .002, .53), (0, -.1115, .02), INK, 0, drop='b')
    j = pose(p, (-.23, -.113, .02), (0, 0, -.1))
    block(j, (.46, .016, .56), (.23, -.009, 0), ENAMEL, .003)
    block(j, (.43, .003, .53), (.23, -.0185, 0), 'gloss_39413f', 0, drop='b')
    block(p, (.46, .1, .012), (0, -.05, -.3), ENAMEL, .003)
    turn(p, [(.032, 0), (.034, .085), (.03, .085), (.03, .02), (0, .02)], 'gloss_4a5648', (.13, -.055, -.294), seg=10)
    for a, b, mat in ((.2, .1, CREAM), (-.25, .05, 'gloss_5c1f1a')):
        tube(p, [(.13 + a * .08, -.055 - b * .1, -.27), (.13 - a * .13, -.055 + b * .1, -.13)], .0045, mat, 4)
        block(p, (.012, .012, .028), (.13 - a * .14, -.055 + b * .1, -.122), PAPER, 0, (0, -a, 0))
    turn(p, [(.02, 0), (.021, .01), (.021, .07), (.012, .078), (.012, .095), (0, .095)], ENAMEL, (-.12, -.05, -.294), seg=8)


# ---- on the walls -------------------------------------------------------------------------------------------------

@home
def radiator(p):
    """Hang with its middle .46 off the floor: the pipes reach down .46."""
    n, rows = 22, []
    for z in (-.275, .275):
        rows.append([(-.48 + .96 * i / (n * 4), -.092 + .016 * (.5 - .5 * cos(pi / 2 * i)) ** .8, z) for i in range(n * 4 + 1)])
    skin(p, rows, ENAMEL, wrap=False, hard=1.3)
    block(p, (.96, .02, .55), (0, -.06, 0), ENAMEL, 0, drop='fud')
    for s in (-1, 1):
        block(p, (1, .05, .034), (0, -.071, s * .285), ENAMEL, .008)
        block(p, (.022, .044, .56), (s * .489, -.071, 0), ENAMEL, .006, drop='ud')
        block(p, (.05, .05, .03), (s * .3, -.025, .2), PAINT, 0, drop='b')
        tube(p, curve([(s * .49, -.07, -.27), (s * .515, -.07, -.275), (s * .52, -.07, -.31), (s * .52, -.07, -.46)], 2), .0085, 'metal_6a4a34', 6)
    turn(p, [(.014, 0), (.017, .02), (.024, .026), (.024, .07), (.018, .078), (0, .078)], ENAMEL, (.52, -.07, -.27), seg=9)
    skin(p, [[(x, y - .004 * sin(x * 50), z + .006 * sin(x * 21)) for x in (-.33, -.27, -.2, -.13, -.07)] for y, z in ((-.035, .02), (-.03, .24), (-.05, .312), (-.092, .312), (-.106, .25), (-.108, .05), (-.112, -.06))],
         SHEET, wrap=False, thick=.007, hard=1.4)                                               # a tea towel, dried stiff


@home
def clock(p):
    """Dial (for the clock_face decal) at z = .02 in game space, .30 across; hands at .027 and .031."""
    turn(p, [(.152, 0), (.163, .012), (.163, .03), (.155, .042), (.149, .04), (.149, .02)], DARK, rot=FRONT, seg=28, hard=1)
    turn(p, [(.15, .02), (0, .02)], 'flat_c4bba3', rot=FRONT, seg=20)
    for name, y, w, a, b in (('hour', -.027, .012, -.02, .078), ('minute', -.031, .008, -.026, .122)):
        h = part(p, name, (0, y, 0))
        skin(h, [[(-w / 2, 0, a), (w / 2, 0, a)], [(-w / 2, 0, b - .02), (w / 2, 0, b - .02)], [(-.001, 0, b), (.001, 0, b)]], INK, wrap=False)
        turn(h, [(.009, -.001), (.009, .002), (0, .002)], INK, rot=FRONT, seg=8)


@home
def picture(p):
    """A print of somewhere they went once. Hung not quite straight."""
    a = pose(p, (0, 0, 0), (0, .035, 0))
    skin(a, [rrect(.55, .43, 0, 0, 1), rrect(.56, .44, 0, .012, 1), rrect(.545, .425, 0, .026, 1), rrect(.5, .38, 0, .022, 1), rrect(.48, .36, 0, .01, 1)], 'metal_5e4c30', rot=FRONT, cap=(0, 0), hard=.4)
    flat = lambda pts, z, mat: skin(a, [[(x * .24, y * .18, z) for x, y in q] for q in pts], mat, rot=FRONT, wrap=False)
    flat([[(-1, -1), (1, -1)], [(-1, 1), (1, 1)]], .0102, 'flat_7d7a68')
    flat([[(-1, -1), (-.4, -1), (.2, -1), (1, -1)], [(-1, .1), (-.4, .32), (.2, .02), (1, .22)]], .011, 'flat_4c5247')
    flat([[(-1, -1), (-.2, -1), (1, -1)], [(-1, -.25), (-.2, -.05), (1, -.3)]], .0118, 'flat_5e553a')
    flat([[(-.1, -1), (.25, -1)], [(.12, -.45), (.3, -.45)], [(.0, -.2), (.06, -.2)]], .0126, 'flat_8a8573')
    flat([[(.52, -.5), (.58, -.5)], [(.3, .1), (.85, .05)], [(.36, .5), (.8, .55)], [(.5, .75), (.65, .75)]], .0134, 'flat_262a21')
    flat([[(-.75, -.3), (-.45, -.3)], [(-.75, -.05), (-.45, -.05)], [(-.66, .1), (-.54, .1)]], .0134, 'flat_8c8370')


@home
def key_safe(p):
    """Wheels: digit n faces out at rotation.x = -36n degrees. Door hinges on its left. Blank paint below the wheels."""
    block(p, (.24, .005, .3), (0, -.0025, 0), PAINT, 0)
    for s in (-1, 1):
        block(p, (.006, .11, .3), (s * .117, -.06, 0), PAINT, 0)
        block(p, (.228, .11, .006), (0, -.06, s * .147), PAINT, 0, drop='lr')
    for x in (-.06, 0, .06):
        tube(p, [(x, -.004, -.05), (x, -.02, -.052), (x, -.03, -.045)], .002, BRASS, 4)
    d = part(p, 'door', (-.122, -.1155, 0))
    hole = lambda w, h, z: rrect(w, h, .004, z, 2, .122, .045)
    skin(d, [rrect(.244, .304, .006, 0, 2, .122), rrect(.244, .304, .006, .008, 2, .122), rrect(.24, .3, .005, .011, 2, .122), hole(.146, .046, .011), hole(.138, .04, .008), hole(.138, .04, 0)], PAINT, rot=FRONT, cap=(0, 0), hard=.6)
    block(d, (.244, .002, .304), (.122, .0015, 0), PAINT, 0, drop='f')
    block(d, (.15, .076, .092), (.122, .04, .045), 'flat_26272a', 0, drop='f')
    for i in range(3):
        w = part(d, f'w{i + 1}', (.122 + .044 * (i - 1), .0265, .045))
        rim = [18 + 36 * k for k in range(10)]
        skin(w, [[(x, -r * cos(math.radians(a)), r * sin(math.radians(a))) for a in rim] for x, r in ((-.0175, .040), (-.0155, .04206), (.0155, .04206), (.0175, .040))], 'flat_c4bba3', hard=.3)
        for k in range(10):
            a = math.radians(36 * k)
            write(w, str(k), lambda x, y: (x, -.0407 * cos(a) - y * sin(a), -.0407 * sin(a) + y * cos(a)), .0115, .0175, .0032, INK)
    turn(d, [(.016, 0), (.014, .01), (0, .011)], BRASS, (.207, -.011, -.045), FRONT, 9)
    block(d, (.008, .016, .04), (.207, -.028, -.045), BRASS, .003, (0, .5, 0))
    for z in (-.1, .1):
        cyl(p, .006, .05, (-.124, -.114, z), PAINT, seg=6)


@home
def curtains(p):
    """Drawn, not quite meeting. A person fits behind: cloth hangs .03-.12 off the wall."""
    tube(p, [(-.8, -.07, 1.02), (.8, -.07, 1.02)], .011, BRASS, 7)
    for s in (-1, 1):
        turn(p, [(.012, 0), (.02, .012), (.018, .03), (0, .038)], BRASS, (s * .78, -.07, 1.02), (0, s * pi / 2, 0), 7)
        block(p, (.02, .07, .02), (s * .72, -.035, 1.02), BRASS, 0, drop='b')
    hang(p, -.79, -.035, 1.0, -1.03, VELOUR, 6, .045, 4, -.07, seed=.4)
    hang(p, .02, .79, 1.0, -1.05, VELOUR, 6, .045, 4, -.07, dips=((.06, .24, .13),), seed=2.9)


# ---- hall ---------------------------------------------------------------------------------------------------------

@home
def hall_table(p):
    """Top at .74, clear right of x = -.12: the telephone's place."""
    block(p, (.74, .33, .022), (0, 0, .729), WOOD, .006)
    for sx in (-1, 1):
        for sy in (-1, 1):
            tube(p, ((sx * .32, sy * .12, .72), (sx * .335, sy * .135, 0)), (.019, .012), WOOD, 6)
        block(p, (.016, .25, .1), (sx * .322, 0, .668), WOOD, 0, drop='u')
    block(p, (.63, .014, .1), (0, .128, .668), WOOD, 0, drop='u')
    drawer(p, 0, .668, .62, .092, -.118, .024, .01, (-.16, .16))
    block(p, (.66, .27, .014), (0, 0, .2), WOOD, .002, (.0, .008, 0))
    for i, (h, m) in enumerate(((.05, SPINES[2]), (.042, SPINES[4]), (.03, SPINES[3]))):
        block(p, (.215, .29, h), (.12 + .012 * i, -.012, (.232, .279, .315)[i]), m, .003, (0, .008, (.06, -.05, .12)[i]))
    for i, (x, y, a) in enumerate(((-.25, .01, .1), (-.262, .0, -.12), (-.24, .02, .32), (-.255, -.02, .05))):
        block(p, (.22, .11, .0035), (x, y, .7425 + .0036 * i), (PAPER, CREAM, SPINES[2], PAPER)[i], 0, (0, 0, a), 'd')


@home
def landline(p):
    """Keypad to the front. The cord is part of the base and stays put when the handset goes."""
    low = [(-.11, 0), (-.114, .016), (-.105, .03), (.016, .064), (.03, .062), (.092, .056), (.108, .046), (.112, 0)]
    high = [(-.11, 0), (-.114, .016), (-.105, .03), (.016, .068), (.03, .082), (.092, .082), (.108, .066), (.112, 0)]
    skin(p, [[(x, y * k, z * k) for y, z in q] for x, k, q in ((-.105, .95, low), (-.099, 1, low), (-.063, 1, low), (-.057, 1, high), (.057, 1, high), (.063, 1, low), (.099, 1, low), (.105, .95, low))], ENAMEL, hard=.6)
    t = math.atan2(.036, .121)
    on = lambda u, h: (-.044 + u * cos(t) - h * sin(t), .0475 + u * sin(t) + h * cos(t))
    y, z = on(0, .001)
    block(p, (.074, .082, .003), (-.012, y, z), DARK, 0, (t, 0, 0), 'd')
    for r in range(4):
        for c in range(3):
            y, z = on(.0285 - .019 * r, .0055)
            block(p, (.0165, .0135, .007), (-.012 + .0225 * (c - 1), y, z), CREAM, 0, (t, 0, 0), 'd')
    y, z = on(.012, .001)
    block(p, (.03, .05, .002), (.06, y, z), PAPER, 0, (t, 0, 0), 'd')
    for x in (-.05, .05):
        for y in (.026, .096):
            block(p, (.016, .009, .022), (x, y, .088), ENAMEL, .003, drop='d')
    h = part(p, 'handset', (0, .061, .1), (0, 0, 0))
    skin(h, [[(x, a + .1 * x * .25, b + z) for a, b, _ in ring(ry, rz, n=8, sq=2.6)] for x, ry, rz, z in ((-.112, .014, .008, -.003), (-.105, .023, .014, -.001), (-.072, .024, .014, .003), (-.045, .0165, .0115, .009),
         (0, .0155, .011, .012), (.045, .0165, .0115, .009), (.072, .024, .014, .003), (.105, .023, .014, -.001), (.112, .014, .008, -.003))], ENAMEL, hard=1)
    for s in (-1, 1):
        turn(h, [(0, -.034), (.022, -.034), (.0275, -.028), (.0255, -.012), (.02, .002)], ENAMEL, (s * .084, s * .0021, 0), (0, s * .1, 0), 11, hard=.8)
    cord = [(-.06, .118, .012), (-.13, .13, .013), (-.2, .09, .013), (-.205, .01, .013), (-.17, -.06, .013), (-.135, -.03, .015), (-.12, .03, .045), (-.112, .058, .085)]
    tube(p, coil(cord, .0078, 26), .0025, INK, 3)


@home
def pushchair(p):
    """Child faces front. From the end of a corridor there is somebody in it."""
    for x, y, r in ((.2, -.32, .085), (.225, .31, .1)):
        for s in (-1, 1):
            turn(p, [(0, -.018), (r * .86, -.018), (r, -.011), (r, .011), (r * .86, .018), (r * .8, .012), (r * .3, .01), (r * .22, .02), (0, .02)], INK, (s * x, y, r), (0, s * pi / 2, 0), 12)
    tube(p, [(-.22, .31, .1), (.22, .31, .1)], .008, STEEL, 5)
    tube(p, [(-.2, -.32, .085), (.2, -.32, .085)], .008, STEEL, 5)
    for s in (-1, 1):
        x = s * .185
        tube(p, curve([(s * .19, -.32, .085), (x, -.24, .27), (x, -.03, .5), (x, .24, .8), (x, .37, .955), (x, .45, .99), (x, .51, .95)], 2), .011, STEEL, 6)
        tube(p, [(x, .39, .97), (x, .45, .99), (x, .515, .945)], .0165, INK, 7)
        tube(p, [(s * .2, .31, .1), (x, .18, .33), (x, -.03, .5)], .01, STEEL, 6)
        tube(p, [(x, .24, .8), (x * 1.02, .12, .7), (x * 1.02, -.14, .62), (x, -.2, .55), (x, -.13, .42)], .009, STEEL, 5)
        path = [(.215, .8), (.17, .66), (.12, .52), (.07, .42), (-.04, .38), (-.17, .4)]
        rail = [(.215, .81), (.17, .74), (.12, .68), (.05, .665), (-.06, .64), (-.16, .56)]
        skin(p, [[(s * .172, *a), (s * .178, *b)] for a, b in zip(path, rail)], WOOL, wrap=False, thick=.006, hard=1.3)
    seat = [(.23, .84), (.215, .8), (.17, .66), (.12, .52), (.07, .42), (-.04, .38), (-.17, .4), (-.215, .38), (-.24, .27), (-.27, .15), (-.31, .135)]
    skin(p, [[(x * .345, y + .03 * (1 - 4 * x * x) * (z > .5), z - .025 * (1 - 4 * x * x) * (z < .5)) for x in (-.5, -.25, 0, .25, .5)] for y, z in seat], WOOL, wrap=False, thick=.01, hard=1.3)
    # hood: ribs, a deep brow, a frill gone limp
    cowl(p, .19, .33, .4, 12, 142, WOOL, (0, .1, .665), nu=8, nv=8, ribs=1, box=.4)
    a = math.radians(142)
    brow = [(.192 * sin(b), .1 + .33 * cos(b) ** .4 * cos(a), .665 + .4 * cos(b) ** .4 * sin(a)) for b in (pi * .46 * (2 * j / 14 - 1) for j in range(15))]
    skin(p, [[(x, y - .004, z + .006) for x, y, z in brow], [(x * 1.03, y - .022 - .012 * (j % 2), z - .038 - .008 * (j % 3)) for j, (x, y, z) in enumerate(brow)]], SHEET, wrap=False, thick=.003, hard=1.3)
    # a blanket, bundled. It holds the shape of a head because of how it was put down
    pad(p, (.29, .2, .36), (.005, .06, .55), SHEET, (5, 3, 6), .5, lambda v: V((v.x * (1 - .5 * max(0, v.z)), v.y - .3 * v.z * v.z, v.z)), (-.42, .03, .04), .022)
    cowl(p, .078, .1, .155, -30, 128, SHEET, (.012, .1, .735), (-.05, .16, .12), 5, 6, .012, box=.6)
    pad(p, (.125, .1, .15), (.014, .118, .79), INK, (2, 2, 3), .9)
    pad(p, (.27, .3, .13), (0, -.09, .455), SHEET, (4, 5, 2), .5, lump=.02)
    # shopping, still on the handles
    pad(p, (.27, .13, .27), (.03, .43, .67), 'flat_8c8370', (4, 3, 4), .45, lambda v: V((v.x * (1 - 1.1 * max(0, v.z)), v.y * (1 - 2 * max(0, v.z)), v.z)), lump=.025)
    for s in (-1, 1):
        tube(p, [(.03 + s * .05, .43, .79), (s * .14, .44, .9), (s * .185, .44, 1.0)], .004, 'flat_8c8370', 3)


# ---- lying about --------------------------------------------------------------------------------------------------

@home
def laundry_basket(p):
    a, b = (.4, .28, .07), (.54, .38, .09)
    skin(p, [rrect(*a, 0, 4), rrect(.41, .29, .07, .035, 4)], CREAM, cap=(1, 0))
    skin(p, [rrect(.525, .365, .09, .255, 4), rrect(.53, .37, .09, .29, 4), rrect(.56, .4, .1, .295, 4), rrect(.565, .405, .1, .275, 4)], CREAM, cap=(0, 0), thick=.004)
    n = 28
    lo, hi = evenly(rrect(.408, .288, .07, .03, 5), n), evenly(rrect(.526, .366, .09, .258, 5), n)
    for i in range(n):
        side = (lo[(i + 1) % n] - lo[i - 1]).normalized() * .0085
        out = V((side.y, -side.x, 0)) * .35
        skin(p, [[c - side - out, c + side - out, c + side + out, c - side + out] for c in (lo[i], hi[i])], CREAM, cap=(0, 0), hard=1)
    hoop(p, rrect(.472, .332, .083, .14, 4), .007, CREAM, 4)
    pad(p, (.49, .33, .3), (0, 0, .225), SHEET, (7, 5, 3), .55, lambda v: V((v.x * (1 + .5 * min(0, v.z)), v.y * (1 + .5 * min(0, v.z)), v.z)), lump=.05)
    pad(p, (.3, .2, .16), (.06, -.02, .345), WOOL, (5, 4, 2), .6, lump=.04, rot=(.1, .1, .5))
    skin(p, [[(x + .012 * sin(i * 1.7), y - .008 * sin(x * 60 + i), z) for x in (-.17, -.135, -.1, -.065, -.03)] for i, (y, z) in enumerate(((-.05, .36), (-.14, .34), (-.2, .315), (-.216, .27), (-.214, .18), (-.21, .09)))],
         SHEET, wrap=False, thick=.01, hard=1.4)


@home
def box(p):
    """A removals box, packed by somebody else."""
    card = 'flat_7b6246'
    for s in (-1, 1):
        block(p, (.44, .005, .32), (0, s * .165, .16), card, 0, (s * -.02, 0, 0), 'd')
        block(p, (.005, .33, .32), (s * .22, 0, .16), card, 0, (0, s * .015, 0), 'd')
    j = pose(p, (0, -.168, .32), (.9, 0, 0))
    block(j, (.43, .16, .004), (0, -.08, 0), card, 0)
    j = pose(p, (0, .168, .32), (.55, .02, 0))
    block(j, (.43, .16, .004), (0, .08, 0), card, 0)
    j = pose(p, (.222, 0, .32), (0, .75, 0))
    block(j, (.16, .32, .004), (.08, 0, 0), card, 0)
    j = pose(p, (-.222, 0, .32), (0, .5, .02))
    block(j, (.16, .32, .004), (.078, 0, .0), card, 0)
    block(p, (.442, .002, .05), (0, -.1705, .2), 'gloss_8a7550', 0, (-.0, .01, 0), 'bd')
    pad(p, (.4, .31, .14), (0, 0, .22), PAPER, (5, 4, 2), .3, lump=.04)
    turn(p, [(.05, 0), (.06, .06), (.045, .11), (.02, .13), (.02, .16), (.028, .17), (0, .17)], 'gloss_4a5648', (.09, .04, .24), (.3, .4, 0), 9, 1.2)
    block(p, (.15, .02, .19), (-.09, -.03, .3), BRASS, .003, (-.35, .2, .3))


@home
def toolbox(p):
    end = lambda x, k=1.: [(x, y * k, z) for y, z in ((-.09, .0), (-.095, .008), (-.095, .1), (-.045, .152), (.045, .152), (.095, .1), (.095, .008), (.09, 0))]
    skin(p, [end(-.205, .97), end(-.2), end(.2), end(.205, .97)], PAINT, hard=.5)
    for s in (-1, 1):
        block(p, (.41, .004, .012), (0, s * .0965, .096), PAINT, .001, drop='b' if s < 0 else 'f')
        block(p, (.004, .14, .012), (s * .2055, 0, .096), PAINT, 0, drop='r' if s < 0 else 'l')
        block(p, (.03, .008, .045), (s * .12, -.097, .088), STEEL, .002, (.1, .0, s * .02), 'b')
        block(p, (.018, .03, .02), (s * .085, 0, .158), PAINT, .002, drop='d')
    block(p, (.402, .003, .003), (0, 0, .1525), INK, 0, drop='d')
    tube(p, curve([(-.085, 0, .158), (-.09, -.02, .19), (-.07, -.035, .2), (.07, -.035, .2), (.09, -.02, .19), (.085, 0, .158)], 2), .0075, STEEL, 6)


@home
def hammer(p):
    """On its side: .33 long, head to the right."""
    skin(p, [[(x, a, b + .0145) for a, b, _ in ring(ry, rz, n=8, sq=2.5)] for x, ry, rz in ((-.17, .011, .009), (-.162, .017, .013), (-.11, .0165, .0128), (-.05, .013, .0105), (.06, .0105, .009), (.125, .0115, .0095))], WOOD, hard=1)
    skin(p, [[(.135 + a, y, b + .0145) for a, b, _ in ring(rx, rz, n=8, sq=q)] for y, rx, rz, q in ((-.06, .012, .012, 2), (-.057, .0142, .0142, 2), (-.042, .0142, .0142, 2), (-.036, .0095, .0095, 2), (-.02, .0105, .0105, 2.5),
         (-.013, .0145, .0128, 4), (.014, .0145, .0128, 4), (.022, .011, .0125, 4))], STEEL, hard=.6)
    for s in (-1, 1):
        rows = []
        for t in (0, .3, .6, .85, 1):
            y, x, h = .02 + .07 * t, .135 - .034 * t * t, .0085 * (1 - t) + .0012
            z0, z1 = .0145 + s * (.0002 + .0055 * t), .0145 + s * (.0122 + .001 * t)
            rows.append([(x - h, y, z0), (x + h, y + .006 * t, z0), (x + h, y + .006 * t, z1), (x - h, y, z1)])
        skin(p, rows, STEEL, hard=.6)
    block(p, (.012, .021, .017), (.146, 0, .0145), WOOD, .002)


@home
def pills(p):
    turn(p, [(.019, 0), (.021, .003), (.021, .05), (.017, .056)], 'gloss_4a2a14', (-.03, .008, 0), seg=12)
    skin(p, [ring(.0216, .0216, z, 12) for z in (.012, .042)], PAPER, (-.03, .008, 0), cap=(0, 0))
    turn(p, [(.0185, 0), (.0195, .002), (.0195, .015), (.017, .018), (0, .018)], ENAMEL, (-.03, .008, .056), seg=12)
    j = pose(p, (.03, -.012, .001), (0, 0, .35))
    block(j, (.045, .09, .0016), (0, 0, .0008), STEEL, 0, drop='d')
    for i in range(5):
        for s in (-1, 1):
            if (i, s) != (4, 1):
                turn(j, [(.0062, 0), (.0048, .0042), (0, .0046)], ENAMEL, (s * .0105, -.034 + .017 * i, .0016), seg=6, hard=1.4)
    for x, y in ((.0, .04), (-.008, -.03)):
        turn(p, [(.0045, 0), (.0045, .003), (0, .0035)], PAPER, (x, y, 0), seg=7)


@home
def keys(p):
    """A gaoler's mortice key, two Yales and a tag."""
    hoop(p, ring(.019, .019, n=12), .0013, STEEL, 4, (0, .028, .004), (.1, .05, 0))
    def key(a, length, big, z):
        j = pose(p, (.019 * sin(a), .028 - .019 * cos(a), z), (0, .0, a))
        if big:
            hoop(j, ring(.012, .0095, n=8), .0026, RUST, 4, (0, -.01, 0))
            tube(j, [(0, -.018, 0), (0, -length, 0)], .0031, RUST, 6)
            for y, w in ((.004, .015), (.011, .011)):
                block(j, (w, .005, .003), (w / 2, -length + y, 0), RUST, 0)
            hoop(j, ring(.0036, .0036, n=6), .0012, RUST, 3, (0, -.024, 0), (pi / 2, 0, 0))
        else:
            skin(j, [ring(.0115, .0105, h, 10, 0, -.01, 2.6) for h in (-.001, .001)], BRASS)
            skin(j, [[(x, -y, h) for x, y in ((-.004, .019), (.004, .019), (.004, length - .004), (.0, length), (-.002, length - .003), (-.004, length - .009), (-.0015, length - .012), (-.004, length - .017), (-.0015, length - .021), (-.004, .026))] for h in (-.001, .001)], BRASS)
    key(.05, .088, True, .004), key(-.75, .052, False, .003), key(-.4, .05, False, .0062)
    j = pose(p, (.016, .02, .0035), (0, .05, .95))
    skin(j, [rrect(.024, .05, .005, h, 3, 0, -.03) for h in (-.0015, .0015)], 'gloss_5c1f1a')
    block(j, (.017, .03, .001), (0, -.033, .002), PAPER, 0, drop='d')


@home
def bin_bag(p):
    """Tied off, slumped."""
    rows, n = [], 16
    for r, z in ((.06, .0), (.2, .004), (.25, .06), (.262, .15), (.24, .26), (.185, .36), (.11, .43), (.045, .475), (.028, .49), (.05, .52), (.085, .56)):
        row = []
        for k in range(n):
            a = 2 * pi * k / n
            pleat = (.10 if z < .3 else .24) * (1 if k % 2 else -1) * min(1, z * 4) * R.uniform(.3, 1)
            lump = .22 * noise.noise(V((cos(a) * 1.3, sin(a) * 1.3, z * 5 + 7)))
            q = r * (1 + pleat * .5 + lump)
            row.append((q * cos(a) * 1.05 + z * .06, q * sin(a) * .95, z + (.02 * R.uniform(-1, 1) if z > .05 else 0)))
        rows.append(row)
    skin(p, rows, 'gloss_141416', cap=(0, 1), hard=.6)


@home
def shoes(p):
    """Hers: canvas pumps, kicked off."""
    prof = ((.128, .018, .05, 0), (.118, .031, .074, 0), (.08, .035, .073, 0), (.035, .036, .066, .001), (-.015, .04, .056, .003), (-.065, .045, .043, .004), (-.105, .037, .032, .001), (-.13, .015, .022, -.003))
    def shoe(loc, rot, s):
        j = pose(p, loc, rot)
        outline = [(s * m + w + .004, y) for y, w, h, m in prof] + [(s * m - w - .004, y) for y, w, h, m in prof[::-1]]
        skin(j, [[(x, y, z) for x, y in outline] for z in (0, .019)], PAPER, hard=.9)
        skin(j, [[(s * m + w * cos(a), y, .012 + (h - .012) * sin(a) ** .8) for a in (pi * i / 6 for i in range(7))] for y, w, h, m in prof], WOOL, wrap=False, hard=1.3)
        j2 = pose(j, (0, .062, .071), (.1, 0, 0))
        hoop(j2, ring(.0275, .05, n=10), .0055, WOOL, 4)
        skin(j2, [ring(.026, .048, -.001, 10), ring(0, 0, -.004, 10)], INK, cap=(0, 0))
        for i in range(3):
            block(j, (.045, .006, .003), (0, .0 - .02 * i, .0665 - .0068 * i), PAPER, 0, (.3, 0, (.25, -.3, .2)[i]), 'd')
    shoe((-.07, .02, 0), (0, 0, .12), 1)
    shoe((.075, -.02, .046), (0, 1.35, -.5), -1)


# ---- build, then hold it to the contract --------------------------------------------------------------------------

HOME = '''front_door door_inner door_frame wardrobe bed bedside lamp chest_drawers sofa armchair coffee_table tv shelves kitchen_run cooker fridge
kettle table chair bath shower_curtain toilet basin mirror_cabinet washing_machine ironing_board radiator clock picture hall_table landline
pushchair cat_bowl laundry_basket box toolbox hammer pills keys key_safe curtains bin_bag shoes'''.split()
CHILDREN = {'front_door': 'chain handle', 'door_inner': 'handle', 'wardrobe': 'door_l door_r coats', 'tv': 'screen', 'shower_curtain': 'curtain',
            'washing_machine': 'door', 'clock': 'hour minute', 'landline': 'handset', 'key_safe': 'w1 w2 w3 door'}
OUT = f'{ROOT}/assets/props_home.glb'


def check(path):
    """Raises unless every contracted name is there once, at the top, with its children, untextured and within budget."""
    b = open(path, 'rb').read()
    g = json.loads(b[20:20 + struct.unpack('<I', b[12:16])[0]])
    names, tops = [n['name'] for n in g['nodes']], [g['nodes'][i]['name'] for i in g['scenes'][0]['nodes']]
    want = HOME + ['gas_fire']
    bad = [n for n in want if tops.count(n) != 1] + [n for n in tops if n not in want]
    bad += [f'{k}__{c}' for k, v in CHILDREN.items() for c in v.split() if names.count(f'{k}__{c}') != 1]
    if bad or 'images' in g or len(b) > 2.3e6:
        raise SystemExit(f'props_home.glb breaks the contract: {bad or len(b)} {"images" in g}')


def ao(objs, bake=kit._ao):
    """Digits round the back of a key-safe wheel would be baked black and stay black when they come to the front."""
    bake(objs)
    for o in objs:
        if o.parent.name.startswith('key_safe__w'):
            for c in o.data.color_attributes['COLOR_0'].data:
                c.color = .9, .9, .9, 1


def uv(o, project=kit._box_uv):
    """Every UV seam is a row of extra vertices, so: bevels borrow their neighbour's projection, and rods, small bits and untextured
    colours get a single one. Nobody can see the stretch."""
    project(o)
    co, layer = [o.matrix_world @ v.co for v in o.data.vertices], o.data.uv_layers[0].data
    span = [max(c[i] for c in co) - min(c[i] for c in co) for i in range(3)]
    big = sorted(range(3), key=lambda i: -span[i])
    if o.get('thin') or span[big[1]] < .06 or o.data.materials[0].name[:5] in ('flat_', 'gloss'):
        axis = lambda n: big[2]
    elif o.get('crisp'):
        nm = o.matrix_world.to_3x3().inverted().transposed()
        axis = lambda n: max(range(3), key=lambda i: abs((nm @ n)[i]))
    else:
        return
    for l, t, n in zip(o.data.loops, layer, o.data.corner_normals):
        i, j = [k for k in range(3) if k != axis(n.vector)]
        t.uv = co[l.vertex_index][i], co[l.vertex_index][j]


if __name__ == '__main__':
    kit._ao, kit._box_uv = ao, uv
    out, names = (sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else (OUT, list(BUILD))
    for n in names:
        R.seed(n)
        BUILD[n](prop(n))
    flatten()
    print(finish(os.path.abspath(out)))
    if out == OUT:
        check(out)
