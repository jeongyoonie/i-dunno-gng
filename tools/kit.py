"""Shared Blender helpers for the prop scripts. Blender is Z-up: build props facing -Y, floor at z=0.
The glTF exporter turns that into the game's Y-up, front = +Z.

    from kit import *
    p = prop('table')                       # top-level empty, named exactly as in docs/assets.md
    box(p, (1.2, .7, .03), (0, 0, .73), 'wood_dark', bevel=.006)
    leg = cyl(p, .02, .72, (.5, .3, .36), 'metal_333333')
    d = part(p, 'door', (-.4, -.3, 0))      # child node 'table__door' with its pivot there
    box(d, (.8, .02, 1.9), (.4, 0, .95), 'wood_door')   # positions are relative to the pivot
    finish('assets/props_x.glb')            # UVs, AO, join per node, export
    sheet('/path/preview.png')              # contact sheet, lit like the game
"""
import math, os, random, sys
import bpy, bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
bpy.ops.wm.read_factory_settings(use_empty=True)
_props = []


def material(name):
    """A texture name from docs/assets.md, or flat_/gloss_/metal_/emit_RRGGBB."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    bsdf = next(x for x in n if x.type == 'BSDF_PRINCIPLED')
    kind, _, hexa = name.partition('_')
    if kind in ('flat', 'gloss', 'metal', 'emit') and len(hexa) == 6 and all(c in '0123456789abcdefABCDEF' for c in hexa):
        rgb = [((int(hexa[i:i + 2], 16) / 255 + .055) / 1.055) ** 2.4 for i in (0, 2, 4)] + [1]
        bsdf.inputs['Base Color'].default_value = rgb
        bsdf.inputs['Roughness'].default_value = {'flat': .7, 'gloss': .25, 'metal': .4, 'emit': 1}[kind]
        bsdf.inputs['Metallic'].default_value = float(kind == 'metal')
        if kind == 'emit':
            bsdf.inputs['Emission Color'].default_value = rgb
            bsdf.inputs['Emission Strength'].default_value = 3
        return m
    path = f'{ROOT}/assets/tex/{name}.webp'   # preview only; textures are stripped on export
    if os.path.exists(path):
        img = n.new('ShaderNodeTexImage')
        img.image = bpy.data.images.load(path, check_existing=True)
        l.new(img.outputs['Color'], bsdf.inputs['Base Color'])
        import json
        size = json.load(open(f'{ROOT}/assets/tex/meta.json')).get(name, {}).get('size', [1, 1])
        mp, uv = n.new('ShaderNodeMapping'), n.new('ShaderNodeUVMap')
        mp.inputs['Scale'].default_value = (1 / size[0], 1 / size[1], 1)
        l.new(uv.outputs[0], mp.inputs[0]); l.new(mp.outputs[0], img.inputs[0])
    else:
        random.seed(name)
        bsdf.inputs['Base Color'].default_value = [random.uniform(.12, .4) for _ in range(3)] + [1]
    bsdf.inputs['Roughness'].default_value = .65
    return m


def prop(name):
    e = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(e)
    _props.append(e)
    return e


def part(parent, name, pivot, rot=(0, 0, 0)):
    """A moving child node, '<prop>__<name>'. Geometry added to it is relative to the pivot."""
    top = parent
    while top.parent:
        top = top.parent
    e = bpy.data.objects.new(f'{top.name}__{name}', None)
    e.location, e.rotation_euler = pivot, rot
    e.parent = parent
    bpy.context.collection.objects.link(e)
    return e


def mesh(parent, bm, loc=(0, 0, 0), mat='wood_dark', rot=(0, 0, 0), smooth=False, bevel=0, seg=1):
    """Adopts a bmesh. Everything below goes through here."""
    if bevel:
        edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > .6]
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=seg, affect='EDGES', profile=.6, clamp_overlap=True)
    if smooth:                                                    # caps and right angles keep their edge
        for e in bm.edges:
            e.smooth = e.smooth and e.calc_face_angle(0) < 1.3
    me = bpy.data.meshes.new('m')
    bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = smooth
    me.materials.append(material(mat))
    o = bpy.data.objects.new('m', me)
    o.location, o.rotation_euler, o.parent = loc, rot, parent
    bpy.context.collection.objects.link(o)
    return o


def box(parent, size, loc=(0, 0, 0), mat='wood_dark', bevel=.004, rot=(0, 0, 0), seg=1):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    return mesh(parent, bm, loc, mat, rot, bevel=min(bevel, min(size) * .45), seg=seg)


def cyl(parent, r, h, loc=(0, 0, 0), mat='metal_paint', r2=None, seg=12, rot=(0, 0, 0), bevel=0, caps=True):
    """Along Z, centred. rot=(pi/2,0,0) lays it along Y."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=caps, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h)
    return mesh(parent, bm, loc, mat, rot, smooth=seg > 8, bevel=bevel)


def tube(parent, pts, r, mat='metal_paint', seg=8):
    """A pipe through points: rails, cords, legs, handles."""
    bm = bmesh.new()
    pts = [Vector(p) for p in pts]
    rings, a = [], None
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        a = a or Vector((0, 0, 1) if abs(d.z) < .9 else (1, 0, 0))
        a = (a - d * a.dot(d)).normalized()                       # carry the frame along: no twist at bends
        b = d.cross(a)
        rings.append([bm.verts.new(p + (a * math.cos(t) + b * math.sin(t)) * r) for t in (2 * math.pi * k / seg for k in range(seg))])
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(seg):
            bm.faces.new((r0[k], r0[(k + 1) % seg], r1[(k + 1) % seg], r1[k]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh(parent, bm, mat=mat, smooth=True)


def lathe(parent, profile, loc=(0, 0, 0), mat='plastic_white', seg=16, rot=(0, 0, 0)):
    """profile: [(radius, z), ...] bottom to top: kettles, bowls, lamps, toilets."""
    bm = bmesh.new()
    rings = [[bm.verts.new((r * math.cos(t), r * math.sin(t), z)) for t in (2 * math.pi * k / seg for k in range(seg))] for r, z in profile]
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(seg):
            bm.faces.new((r0[k], r0[(k + 1) % seg], r1[(k + 1) % seg], r1[k]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh(parent, bm, loc, mat, rot, smooth=True)


def cloth(parent, w, h, loc=(0, 0, 0), mat='fabric_sheet', nx=16, ny=10, fold=.03, sag=0, rot=(0, 0, 0), seed=1, flat=False):
    """A two-sided rumpled sheet in XZ (hanging) or XY (flat=True). fold = depth of the folds."""
    random.seed(seed)
    ph = [random.uniform(0, 6.28) for _ in range(6)]
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=nx, y_segments=ny, size=.5)
    for v in bm.verts:
        x, y = v.co.x, v.co.y
        d = fold * (math.sin(x * 21 + ph[0] + y * 2) * .5 + math.sin(x * 47 + ph[1] - y * 5) * .25 + math.sin(y * 13 + ph[2] + x * 9) * .25)
        z = -sag * (1 - (2 * x) ** 2)
        v.co = Vector((x * w, y * h, d + z)) if flat else Vector((x * w, d, y * h + z))
    bm.normal_update()
    o = mesh(parent, bm, loc, mat, rot, smooth=True)
    o.data.materials[0].use_backface_culling = False
    return o


def _box_uv(o):
    """UV0 in metres, projected along each face's dominant world axis."""
    me, mw = o.data, o.matrix_world
    uv = me.uv_layers.new(name='UVMap').data if not me.uv_layers else me.uv_layers[0].data
    nm = mw.to_3x3().inverted().transposed()
    for p in me.polygons:
        n = nm @ p.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for li in p.loop_indices:
            c = mw @ me.vertices[me.loops[li].vertex_index].co
            uv[li].uv = [(c.y, c.z), (c.x, c.z), (c.x, c.y)][ax]


def _ao(objs, rays=48, dist=.7):
    """Ambient occlusion into COLOR_0. Own raycaster: quick, and no bake setup."""
    vs, fs = [], []
    for o in objs:
        b = len(vs)
        vs += [o.matrix_world @ v.co for v in o.data.vertices]
        fs += [[b + i for i in p.vertices] for p in o.data.polygons]
    b = len(vs)
    if min(v.z for v in vs) > -.02:                               # the floor occludes too, unless this hangs on a wall or ceiling
        vs += [Vector((x, y, -.002)) for x, y in ((-9, -9), (9, -9), (9, 9), (-9, 9))]
        fs.append([b, b + 1, b + 2, b + 3])
    tree = BVHTree.FromPolygons(vs, fs)
    rnd = random.Random(7)
    dirs = [Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized() for _ in range(rays)]
    for o in objs:
        me, nm = o.data, o.matrix_world.to_3x3().inverted().transposed()
        col = me.color_attributes.new('COLOR_0', 'FLOAT_COLOR', 'CORNER')
        memo = {}
        for p in me.polygons:
            for li in p.loop_indices:
                n = (nm @ (me.corner_normals[li].vector)).normalized()
                vi = me.loops[li].vertex_index
                key = (vi, round(n.x, 1), round(n.y, 1), round(n.z, 1))
                if key not in memo:
                    c = o.matrix_world @ me.vertices[vi].co + n * .004
                    hit = tot = 0.
                    for d in dirs:
                        w = d.dot(n)
                        if w <= .05:
                            continue
                        tot += w
                        r = tree.ray_cast(c, d, dist)
                        if r[0]:
                            hit += w * (1 - r[3] / dist)
                    memo[key] = max(.12, 1 - 1.15 * hit / max(tot, 1e-6))
                a = memo[key]
                col.data[li].color = (a, a, a, 1)


def _join(e):
    """All meshes directly under a node become that node's one mesh."""
    ms = [c for c in e.children if c.type == 'MESH']
    for c in e.children:
        if c.type == 'EMPTY':
            _join(c)
    if not ms:
        return
    with bpy.context.temp_override(active_object=ms[0], selected_editable_objects=ms, selected_objects=ms, object=ms[0]):
        bpy.ops.object.join()
    ms[0].name = e.name + '_mesh'


def finish(out):
    bpy.context.view_layer.update()
    tris = {}
    for p in _props:
        ms = [o for o in p.children_recursive if o.type == 'MESH']
        for o in ms:
            _box_uv(o)
        _ao(ms)
        _join(p)
        tris[p.name] = sum(sum(len(f.vertices) - 2 for f in o.data.polygons) for o in p.children_recursive if o.type == 'MESH')
    out = out if os.path.isabs(out) else f'{ROOT}/{out}'
    links = [(m, l.from_socket, l.to_socket) for m in bpy.data.materials for l in m.node_tree.links if l.from_node.type == 'TEX_IMAGE']
    for m, a, b in links:
        for l in [l for l in m.node_tree.links if l.to_socket == b]:
            m.node_tree.links.remove(l)
    bpy.ops.preferences.addon_enable(module='io_scene_gltf2')
    bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', export_yup=True, export_apply=True, export_animations=False,
                              export_vertex_color='ACTIVE', export_image_format='NONE', export_materials='EXPORT')
    for m, a, b in links:
        m.node_tree.links.new(a, b)
    print(f'{out}: {len(_props)} props, {sum(tris.values())} tris, {os.path.getsize(out) / 1e3:.0f} kB')
    return tris


def sheet(png, names=None, cols=5, size=300, samples=12, threads=2):
    """Contact sheet, three-quarter view, small hard light by the camera. Call after finish()."""
    sc = bpy.context.scene
    sc.render.engine, sc.cycles.samples, sc.cycles.device = 'CYCLES', samples, 'CPU'
    sc.cycles.use_denoising = True
    sc.render.threads_mode, sc.render.threads = 'FIXED', threads
    sc.render.resolution_x = sc.render.resolution_y = size
    sc.world = sc.world or bpy.data.worlds.new('w')
    sc.world.use_nodes = True
    sc.world.node_tree.nodes['Background'].inputs[0].default_value = (.05, .055, .06, 1)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.lens = 45
    lamp = bpy.data.objects.new('lamp', bpy.data.lights.new('lamp', 'AREA')); sc.collection.objects.link(lamp); lamp.data.size = .05
    todo = [p for p in _props if not names or p.name in names]
    from PIL import Image, ImageDraw
    rows = math.ceil(len(todo) / cols)
    out = Image.new('RGB', (cols * size, rows * size))
    for i, p in enumerate(todo):
        for q in _props:
            for o in q.children_recursive:
                o.hide_render = q is not p
        cs = [o.matrix_world @ Vector(c) for o in p.children_recursive if o.type == 'MESH' for c in o.bound_box]
        lo, hi = [Vector([f(c[k] for c in cs) for k in range(3)]) for f in (min, max)]
        mid, rad = (lo + hi) / 2, max((hi - lo).length / 2, .03)
        cam.location = mid + Vector((.62, -1, .5)).normalized() * rad * 3
        cam.rotation_euler = (mid - cam.location).to_track_quat('-Z', 'Y').to_euler()
        cam.data.clip_start = rad * .02
        lamp.location = cam.location + Vector((-rad * .9, 0, rad * .5))
        lamp.rotation_euler = (mid - lamp.location).to_track_quat('-Z', 'Y').to_euler()
        lamp.data.energy = 95 * rad * rad * 3
        sc.render.filepath = png + '.tmp.png'
        bpy.ops.render.render(write_still=True)
        im = Image.open(sc.render.filepath).convert('RGB')
        ImageDraw.Draw(im).text((6, 4), p.name, fill=(255, 230, 90))
        out.paste(im, (i % cols * size, i // cols * size))
    out.save(png)
    os.remove(png + '.tmp.png')
    print('sheet', png)
