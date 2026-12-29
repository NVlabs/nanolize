"""Insert 1: the navigator's chart. One shot (S1, 112 frames). Everything is built here, in metres.
World = chart: +X east on the map, +Y north, +Z up from the shelf top; origin at 18.9 N, 2.8 E on the print.
The print is the archive map `africa-1972` (1:10,000,000), loaded through the manifest and cropped by UV."""
import bpy, math, random, re, html, sys, os
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
MANIFEST = os.path.join(os.environ['C2V_ASSETS'], 'archive', 'MANIFEST.json')
FRAMES = 112
MAP_W, MAP_H = 13462, 17109
# lon/lat -> pixel of the scan: quadratic fit to the stars of 15 capitals (rms 15 px = 1 mm on the sheet)
CF = np.array([[3.47796899e+03, 1.87000416e+02, 5.03517521e+00, 7.78349713e-03, -1.18382649e+00, 3.92256382e-01],
               [9.72022662e+03, 3.05726691e+00, -1.81014718e+02, 1.73237542e-02, -9.83342297e-02, 1.80767227e-01]])
S = 0.0614e-3            # metres of sheet per pixel of the scan: 181 px per degree = 11.1 mm = 111 km at 1:10,000,000


def _px(lat, lon):
    f = np.array([1.0, lon, lat, lon * lon, lon * lat, lat * lat])
    return float(CF[0] @ f), float(CF[1] @ f)


P0 = _px(18.9, 2.8)


def W(lat, lon):
    x, y = _px(lat, lon)
    return np.array([(x - P0[0]) * S, -(y - P0[1]) * S])


def Wpx(x, y):
    return np.array([(x - P0[0]) * S, -(y - P0[1]) * S])


# printed area (scan pixels) and the sheet around it
PX0, PX1, PY0, PY1 = 700, 7600, 3900, 8000
XW0, XW1 = Wpx(PX0, 0)[0] - 0.022, Wpx(PX1, 0)[0]
YW0, YW1 = Wpx(0, PY1)[1], Wpx(0, PY0)[1] + 0.004
CREASES = (('x', -0.052, 0.0019, 0.011), ('x', 0.088, 0.0014, 0.012), ('y', 0.062, 0.0012, 0.010))


def hpaper(x, y):
    """Height of the sheet above the shelf: cockle, three fold ridges, a dog-eared north-west corner."""
    x = np.asarray(x, float); y = np.asarray(y, float)
    z = 0.00028 * np.sin(x * 23 + 1.3) * np.sin(y * 31 + 0.4) + 0.00012 * np.sin(x * 61 + y * 47) + 0.0004
    for ax, c, hgt, half in CREASES:
        d = np.abs((x if ax == 'x' else y) - c)
        d = np.sqrt(d * d + 0.0005 ** 2) - 0.0005
        z = z + hgt * np.exp(-d / half)
    d = (-(x - XW0) - (YW1 - y) + 0.030) / 1.414          # distance past the dog-ear line
    z = z + np.where(d > 0, 0.55 * d + 14.0 * d * d, 0.0)
    return z + 0.0005


def _mat(name, color, rough=0.5, metal=0.0, alpha=1.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*color, 1); p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal; p.inputs['Alpha'].default_value = alpha
    m.diffuse_color = (*color, 1)
    return m


def _noise_alpha(m, scale, lo, hi, detail=4.0, thresh=None):
    """Tooth: the alpha of a stroke breaks up with a fine noise in world space."""
    nt = m.node_tree; p = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeNewGeometry')
    n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = detail
    nt.links.new(tc.outputs['Position'], n.inputs['Vector'])
    r = nt.nodes.new('ShaderNodeMapRange')
    r.inputs['From Min'].default_value = 0.35 if thresh is None else thresh[0]
    r.inputs['From Max'].default_value = 0.65 if thresh is None else thresh[1]
    r.inputs['To Min'].default_value = lo; r.inputs['To Max'].default_value = hi
    nt.links.new(n.outputs['Fac'], r.inputs['Value']); nt.links.new(r.outputs['Result'], p.inputs['Alpha'])
    return m


def _obj(name, verts, faces, mat=None, smooth=False):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], faces); me.update()
    if smooth:
        for pl in me.polygons: pl.use_smooth = True
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    if mat: me.materials.append(mat)
    return ob


def _box(name, a, b, mat, bevel=0.0006):
    (x0, y0, z0), (x1, y1, z1) = a, b
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    ob = _obj(name, v, f, mat)
    if bevel:
        md = ob.modifiers.new('bevel', 'BEVEL'); md.width = bevel; md.segments = 2; md.limit_method = 'ANGLE'
    return ob


def _tube(name, p0, p1, r0, r1, mat, n=24, smooth=True, caps=True):
    p0 = Vector(p0); p1 = Vector(p1); ax = (p1 - p0).normalized()
    u = ax.orthogonal().normalized(); w = ax.cross(u)
    v = []; f = []
    for i in range(n):
        a = 2 * math.pi * i / n; d = u * math.cos(a) + w * math.sin(a)
        v.append(p0 + d * r0); v.append(p1 + d * r1)
    for i in range(n):
        j = (i + 1) % n; f.append((2 * i, 2 * j, 2 * j + 1, 2 * i + 1))
    if caps:
        f.append(tuple(2 * i for i in range(n))[::-1]); f.append(tuple(2 * i + 1 for i in range(n)))
    ob = _obj(name, v, f, mat, smooth)
    if smooth:
        md = ob.modifiers.new('es', 'EDGE_SPLIT'); md.split_angle = math.radians(50)
    return ob


def _lathe(name, prof, mat, n=64):
    v = []; f = []
    for r, z in prof:
        for i in range(n):
            a = 2 * math.pi * i / n; v.append((r * math.cos(a), r * math.sin(a), z))
    for k in range(len(prof) - 1):
        for i in range(n):
            j = (i + 1) % n; f.append((k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i))
    ob = _obj(name, v, f, mat, True)
    md = ob.modifiers.new('es', 'EDGE_SPLIT'); md.split_angle = math.radians(40)
    return ob


# ------------------------------------------------------------------ strokes on the paper
ZS = 0.18                 # strokes are tubes flattened to this share of their width


def _resample(pts, step):
    pts = np.asarray(pts, float)
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]
    n = max(2, int(d[-1] / step) + 1); t = np.linspace(0, d[-1], n)
    return np.c_[np.interp(t, d, pts[:, 0]), np.interp(t, d, pts[:, 1])]


def _smooth(pts, per=8):
    """Catmull-Rom through the points."""
    p = np.asarray(pts, float)
    if len(p) < 3: return p
    q = np.vstack([p[0], p, p[-1]]); out = []
    for i in range(1, len(q) - 2):
        for s in np.linspace(0, 1, per, endpoint=False):
            a, b, c, d = q[i - 1], q[i], q[i + 1], q[i + 2]
            out.append(0.5 * ((2 * b) + (-a + c) * s + (2 * a - 5 * b + 4 * c - d) * s * s + (-a + 3 * b - 3 * c + d) * s ** 3))
    out.append(p[-1])
    return np.array(out)


def strokes(name, lines, radius, mat, seed=0, lift=0.00005, wobble=0.25, step=0.0006):
    """A curve object of flat strokes lying on the sheet. lines: list of (N,2) world polylines."""
    rnd = random.Random(seed)
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'
    cu.bevel_depth = radius; cu.bevel_resolution = 1; cu.use_fill_caps = True
    for ln in lines:
        p = _resample(ln, step); z = hpaper(p[:, 0], p[:, 1]) + lift
        sp = cu.splines.new('POLY'); sp.points.add(len(p) - 1)
        ph = rnd.uniform(0, 6.28); k = rnd.uniform(0.6, 1.4)
        for i, pt in enumerate(sp.points):
            pt.co = (p[i, 0], p[i, 1], z[i] / ZS, 1.0)
            pt.radius = 1.0 + wobble * (0.6 * math.sin(i * 0.31 * k + ph) + 0.4 * rnd.uniform(-1, 1))
    ob = bpy.data.objects.new(name, cu); ob.scale = (1, 1, ZS)
    bpy.context.scene.collection.objects.link(ob); cu.materials.append(mat)
    return ob


# the navigator's hand: single-stroke capitals and figures; (points, smooth?) per stroke, cap height 1
G = {
 'S': (0.6, [([(0.52, 0.84), (0.40, 0.98), (0.18, 0.98), (0.06, 0.82), (0.14, 0.60), (0.40, 0.44), (0.52, 0.24), (0.42, 0.04), (0.18, 0.0), (0.04, 0.16)], 1)]),
 'H': (0.62, [([(0.05, 1), (0.05, 0)], 0), ([(0.55, 1), (0.55, 0)], 0), ([(0.05, 0.5), (0.55, 0.5)], 0)]),
 'A': (0.64, [([(0.0, 0), (0.3, 1), (0.6, 0)], 0), ([(0.12, 0.36), (0.48, 0.36)], 0)]),
 'D': (0.62, [([(0.06, 0), (0.06, 1)], 0), ([(0.06, 1), (0.32, 0.97), (0.52, 0.75), (0.55, 0.5), (0.52, 0.25), (0.32, 0.03), (0.06, 0)], 1)]),
 'O': (0.64, [([(0.3, 1), (0.1, 0.88), (0.03, 0.5), (0.1, 0.12), (0.3, 0), (0.5, 0.12), (0.57, 0.5), (0.5, 0.88), (0.32, 1.0)], 1)]),
 'W': (0.76, [([(0.0, 1), (0.16, 0), (0.34, 0.72), (0.52, 0), (0.68, 1)], 0)]),
 'k': (0.5, [([(0.06, 1.0), (0.06, 0)], 0), ([(0.42, 0.62), (0.06, 0.26)], 0), ([(0.2, 0.4), (0.46, 0)], 0)]),
 'm': (0.72, [([(0.05, 0.62), (0.05, 0)], 0), ([(0.05, 0.45), (0.15, 0.6), (0.27, 0.6), (0.33, 0.45), (0.33, 0)], 1),
              ([(0.33, 0.45), (0.43, 0.6), (0.55, 0.6), (0.61, 0.45), (0.61, 0)], 1)]),
 'h': (0.5, [([(0.06, 1), (0.06, 0)], 0), ([(0.06, 0.42), (0.18, 0.6), (0.32, 0.6), (0.4, 0.44), (0.4, 0)], 1)]),
 '/': (0.46, [([(0.0, -0.1), (0.4, 1.05)], 0)]),
 '0': (0.6, [([(0.28, 1), (0.1, 0.86), (0.04, 0.5), (0.1, 0.14), (0.28, 0), (0.46, 0.14), (0.52, 0.5), (0.46, 0.86), (0.3, 1.0)], 1)]),
 '1': (0.46, [([(0.1, 0.78), (0.3, 1), (0.3, 0)], 0)]),
 '2': (0.6, [([(0.06, 0.78), (0.16, 0.96), (0.34, 1.0), (0.5, 0.86), (0.48, 0.62), (0.3, 0.36), (0.05, 0.0)], 1), ([(0.05, 0), (0.54, 0)], 0)]),
 '3': (0.6, [([(0.06, 0.86), (0.22, 1.0), (0.42, 0.96), (0.5, 0.78), (0.4, 0.58), (0.22, 0.52)], 1),
             ([(0.22, 0.52), (0.44, 0.44), (0.53, 0.24), (0.42, 0.05), (0.2, 0.0), (0.04, 0.14)], 1)]),
 '4': (0.62, [([(0.4, 0), (0.4, 1), (0.02, 0.32), (0.56, 0.32)], 0)]),
 '5': (0.6, [([(0.5, 1), (0.12, 1), (0.08, 0.56)], 0), ([(0.08, 0.56), (0.26, 0.64), (0.44, 0.56), (0.52, 0.34), (0.44, 0.1), (0.24, 0.0), (0.05, 0.12)], 1)]),
 '6': (0.6, [([(0.48, 0.94), (0.3, 1.0), (0.14, 0.82), (0.06, 0.5), (0.08, 0.2), (0.24, 0.02), (0.42, 0.08), (0.5, 0.3), (0.42, 0.52), (0.24, 0.56), (0.08, 0.38)], 1)]),
 '7': (0.6, [([(0.04, 1), (0.54, 1), (0.2, 0)], 0)]),
 ',': (0.28, [([(0.1, 0.08), (0.12, -0.02), (0.04, -0.2)], 0)]),
 '-': (0.6, [([(0.04, 0.42), (0.5, 0.42)], 0)]),
 '%': (0.80, [([(0.05, 1.04), (0.05, 0.60)], 0), ([(0.08, 0.16), (0.50, 1.0)], 0),
              ([(0.42, 0.40), (0.50, 0.50), (0.61, 0.46), (0.61, 0.32), (0.43, 0.0)], 1), ([(0.43, 0), (0.68, 0)], 0)]),   # the half
 ' ': (0.42, []),
}


def hand(text, origin, angle, cap, seed=0):
    """World polylines of TEXT in the navigator's hand, baseline from ORIGIN along ANGLE (radians)."""
    rnd = random.Random(seed); out = []; x = 0.0
    ca, sa = math.cos(angle), math.sin(angle)
    for ch in text:
        w, strokes_ = G[ch]
        sl = 0.14 + rnd.uniform(-0.05, 0.05); sc = 1 + rnd.uniform(-0.07, 0.07); by = rnd.uniform(-0.05, 0.05)
        for pts, sm in strokes_:
            p = np.array(pts, float) + np.array([[rnd.uniform(-0.03, 0.03), rnd.uniform(-0.03, 0.03)] for _ in pts])
            p = _smooth(p) if sm else p
            lx = (x + p[:, 0] * sc + p[:, 1] * sl) * cap; ly = (by + p[:, 1] * sc) * cap
            out.append(np.c_[origin[0] + lx * ca - ly * sa, origin[1] + lx * sa + ly * ca])
        x += w * sc + rnd.uniform(0.04, 0.12)
    return out


def gsfc_rows():
    import archive
    t = open(archive.path_of(MANIFEST, "gsfc-path"), encoding='latin-1').read()
    t = html.unescape(re.sub(r'<[^>]+>', '', t))
    pat = re.compile(r'^\s*(\d\d):(\d\d)\s+' + r'\s+'.join([r'(\d\d) (\d\d\.\d)([NS]) (\d\d\d) (\d\d\.\d)([EW])'] * 3), re.M)
    rows = []
    for m in pat.finditer(t):
        g = m.groups(); v = []
        for k in range(3):
            a = g[2 + 6 * k: 8 + 6 * k]
            lat = (int(a[0]) + float(a[1]) / 60) * (1 if a[2] == 'N' else -1)
            lon = (int(a[3]) + float(a[4]) / 60) * (1 if a[5] == 'E' else -1)
            v += [lat, lon]
        rows.append([int(g[0]) * 60 + int(g[1])] + v)
    return np.array(rows)        # minute, N lat, N lon, S lat, S lon, C lat, C lon


def _keys_linear(idb):
    ad = idb.animation_data
    if ad and ad.action:
        for fc in ad.action.fcurves:
            for k in fc.keyframe_points: k.interpolation = 'LINEAR'


# ------------------------------------------------------------------ the scene
def build_base():
    import shared, craft, filmlook, archive, cuda_setup
    sc = bpy.context.scene
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
    r = sc.render
    r.engine = 'CYCLES'; r.resolution_x, r.resolution_y = 3840, 2160; r.resolution_percentage = 100; r.fps = 24
    sc.frame_start, sc.frame_end = 1, FRAMES
    c = sc.cycles
    c.samples = 448; c.use_adaptive_sampling = True; c.adaptive_threshold = 0.012; c.use_denoising = True
    c.time_limit = 90; c.max_bounces = 6; c.transparent_max_bounces = 16; c.glossy_bounces = 4
    c.caustics_reflective = False; c.caustics_refractive = False
    try: cuda_setup.enable_cuda(sc)
    except Exception as e: print('CUDA', e)
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.view_settings.exposure = 0.0
    r.compositor_device = 'CPU'
    wd = bpy.data.worlds.new('Dusk'); sc.world = wd; wd.use_nodes = True
    bg = wd.node_tree.nodes['Background']
    bg.inputs[0].default_value = (0.042, 0.055, 0.087, 1); bg.inputs[1].default_value = 0.08

    # ---------------- materials
    rack = shared.finish('rack', 'Nav'); steel = shared.finish('steel', 'Nav'); chrome = shared.finish('chrome', 'Nav')
    dark = shared.finish('dark', 'Nav'); enamel = shared.finish('white', 'NavDial'); red = shared.finish('red', 'NavPencil')
    for m, s in ((rack, 1.0), (steel, 2.0)):
        try: craft.vary(m, seed=s); craft.grime(m, amount=0.35, seed=s)
        except Exception as e: print('craft', e)
    brass = _mat('Nav.brass', (0.72, 0.50, 0.19), 0.24, 1.0)
    try: craft.vary(brass, value=0.2, rough=0.14, scale=60.0, seed=3.0)
    except Exception as e: print('craft', e)
    graphite = _noise_alpha(_mat('Nav.graphite', (0.045, 0.045, 0.05), 0.33, 0.35), 2600.0, 0.25, 0.96)
    graphite_soft = _noise_alpha(_mat('Nav.graphite.hatch', (0.06, 0.06, 0.065), 0.4, 0.3), 2200.0, 0.03, 0.5)
    ink = _noise_alpha(_mat('Nav.ink', (0.010, 0.014, 0.040), 0.3), 900.0, 0.8, 1.0)
    wood = _mat('Nav.wood', (0.62, 0.42, 0.24), 0.7)
    lead = _mat('Nav.lead', (0.05, 0.05, 0.055), 0.3, 0.4)
    dialblack = _mat('Nav.dial', (0.012, 0.013, 0.016), 0.28)
    rubber = _mat('Nav.eraser', (0.50, 0.36, 0.33), 0.85)
    typed = _noise_alpha(_mat('Nav.typed', (0.03, 0.03, 0.04), 0.6), 5000.0, 0.45, 1.0, thresh=(0.3, 0.55))
    labelpaper = _mat('Nav.label', (0.78, 0.72, 0.58), 0.62)
    smoke = bpy.data.materials.new('Nav.celluloid'); smoke.use_nodes = True
    nt = smoke.node_tree; nt.nodes.remove(nt.nodes['Principled BSDF'])
    tr = nt.nodes.new('ShaderNodeBsdfTransparent'); tr.inputs[0].default_value = (0.16, 0.13, 0.10, 1)
    nt.links.new(tr.outputs[0], nt.nodes['Material Output'].inputs[0])
    glass = bpy.data.materials.new('Nav.crystal'); glass.use_nodes = True
    nt = glass.node_tree; pg = nt.nodes['Principled BSDF']
    pg.inputs['Roughness'].default_value = 0.03; pg.inputs['Transmission Weight'].default_value = 1.0
    lp = nt.nodes.new('ShaderNodeLightPath'); tr2 = nt.nodes.new('ShaderNodeBsdfTransparent'); mx = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(lp.outputs['Is Shadow Ray'], mx.inputs[0]); nt.links.new(pg.outputs[0], mx.inputs[1]); nt.links.new(tr2.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], nt.nodes['Material Output'].inputs[0])

    # ---------------- the sheet
    step = 0.0008
    nx = int((XW1 - XW0) / step) + 1; ny = int((YW1 - YW0) / step) + 1
    xs = np.linspace(XW0, XW1, nx); ys = np.linspace(YW0, YW1, ny)
    X, Y = np.meshgrid(xs, ys); Z = hpaper(X, Y)
    me = bpy.data.meshes.new('Chart')
    me.vertices.add(nx * ny); me.vertices.foreach_set('co', np.c_[X.ravel(), Y.ravel(), Z.ravel()].ravel())
    idx = np.arange(nx * ny).reshape(ny, nx)
    quads = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
    me.loops.add(quads.size); me.polygons.add(len(quads))
    me.loops.foreach_set('vertex_index', quads.ravel())
    me.polygons.foreach_set('loop_start', np.arange(0, quads.size, 4)); me.polygons.foreach_set('loop_total', np.full(len(quads), 4))
    me.polygons.foreach_set('use_smooth', np.ones(len(quads), bool)); me.update()
    U = (X / S + P0[0]) / MAP_W; V = 1.0 - (-Y / S + P0[1]) / MAP_H
    uv = me.uv_layers.new(name='UVMap'); lv = quads.ravel()
    uv.data.foreach_set('uv', np.c_[U.ravel()[lv], V.ravel()[lv]].ravel())
    wear = np.zeros_like(X)
    for ax, cc, hgt, half in CREASES:
        wear = np.maximum(wear, np.exp(-np.abs((X if ax == 'x' else Y) - cc) / 0.0011))
    at = me.attributes.new('wear', 'FLOAT', 'POINT'); at.data.foreach_set('value', wear.ravel())
    chart = bpy.data.objects.new('Chart', me); sc.collection.objects.link(chart)
    sol = chart.modifiers.new('thick', 'SOLIDIFY'); sol.thickness = 0.00016; sol.offset = -1

    pm = bpy.data.materials.new('Nav.chart'); pm.use_nodes = True; me.materials.append(pm)
    nt = pm.node_tree; p = nt.nodes['Principled BSDF']; N = nt.nodes.new; L = nt.links.new
    img = bpy.data.images.load(archive.path_of(MANIFEST, 'africa-1972'), check_existing=True)
    tex = N('ShaderNodeTexImage'); tex.image = img; tex.extension = 'CLIP'; tex.interpolation = 'Cubic'
    uvn = N('ShaderNodeUVMap'); uvn.uv_map = 'UVMap'; L(uvn.outputs[0], tex.inputs[0])
    hs = N('ShaderNodeHueSaturation'); hs.inputs['Saturation'].default_value = 0.36; hs.inputs['Value'].default_value = 0.92
    L(tex.outputs[0], hs.inputs['Color'])
    paper_col = (0.74, 0.69, 0.57, 1)
    m1 = N('ShaderNodeMix'); m1.data_type = 'RGBA'; m1.inputs[0].default_value = 0.30
    L(hs.outputs[0], m1.inputs[6]); m1.inputs[7].default_value = paper_col
    sx = N('ShaderNodeSeparateXYZ'); L(uvn.outputs[0], sx.inputs[0])

    def cmp(sock, op, val):
        n = N('ShaderNodeMath'); n.operation = op; L(sock, n.inputs[0]); n.inputs[1].default_value = val; return n.outputs[0]

    def mul(a, b):
        n = N('ShaderNodeMath'); n.operation = 'MULTIPLY'; L(a, n.inputs[0]); L(b, n.inputs[1]); return n.outputs[0]
    u0, u1, v0, v1 = PX0 / MAP_W, PX1 / MAP_W, 1 - PY1 / MAP_H, 1 - PY0 / MAP_H
    inside = mul(mul(cmp(sx.outputs[0], 'GREATER_THAN', u0), cmp(sx.outputs[0], 'LESS_THAN', u1)),
                 mul(cmp(sx.outputs[1], 'GREATER_THAN', v0), cmp(sx.outputs[1], 'LESS_THAN', v1)))
    m2 = N('ShaderNodeMix'); m2.data_type = 'RGBA'; L(inside, m2.inputs[0]); m2.inputs[6].default_value = paper_col; L(m1.outputs[2], m2.inputs[7])
    # neat line of the print, 0.25 mm
    nl = N('ShaderNodeMath'); nl.operation = 'COMPARE'; L(sx.outputs[0], nl.inputs[0]); nl.inputs[1].default_value = u0 + 3 / MAP_W; nl.inputs[2].default_value = 2.2 / MAP_W
    m3 = N('ShaderNodeMix'); m3.data_type = 'RGBA'; L(mul(nl.outputs[0], cmp(sx.outputs[1], 'GREATER_THAN', v0)), m3.inputs[0])
    L(m2.outputs[2], m3.inputs[6]); m3.inputs[7].default_value = (0.05, 0.05, 0.06, 1)
    # soiling, and the print rubbed off along the folds
    geo = N('ShaderNodeNewGeometry')
    n1 = N('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = 14.0; n1.inputs['Detail'].default_value = 6.0; L(geo.outputs['Position'], n1.inputs['Vector'])
    r1 = N('ShaderNodeMapRange'); r1.inputs['From Min'].default_value = 0.3; r1.inputs['From Max'].default_value = 0.8
    r1.inputs['To Min'].default_value = 1.0; r1.inputs['To Max'].default_value = 0.80; L(n1.outputs['Fac'], r1.inputs['Value'])
    m4 = N('ShaderNodeMix'); m4.data_type = 'RGBA'; m4.blend_type = 'MULTIPLY'; m4.inputs[0].default_value = 1.0
    L(m3.outputs[2], m4.inputs[6]); L(r1.outputs[0], m4.inputs[7])
    wa = N('ShaderNodeAttribute'); wa.attribute_name = 'wear'
    n2 = N('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 1500.0; n2.inputs['Detail'].default_value = 3.0; L(geo.outputs['Position'], n2.inputs['Vector'])
    wf = mul(wa.outputs['Fac'], n2.outputs['Fac'])
    m5 = N('ShaderNodeMix'); m5.data_type = 'RGBA'; L(wf, m5.inputs[0]); L(m4.outputs[2], m5.inputs[6]); m5.inputs[7].default_value = (0.80, 0.76, 0.66, 1)
    L(m5.outputs[2], p.inputs['Base Color'])
    # sheen of calendered chart paper, broken by the tooth
    n3 = N('ShaderNodeTexNoise'); n3.inputs['Scale'].default_value = 5200.0; n3.inputs['Detail'].default_value = 5.0; L(geo.outputs['Position'], n3.inputs['Vector'])
    r3 = N('ShaderNodeMapRange'); r3.inputs['To Min'].default_value = 0.30; r3.inputs['To Max'].default_value = 0.50; L(n3.outputs['Fac'], r3.inputs['Value'])
    L(r3.outputs[0], p.inputs['Roughness'])
    bp = N('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.35; bp.inputs['Distance'].default_value = 0.00006
    L(n3.outputs['Fac'], bp.inputs['Height']); L(bp.outputs[0], p.inputs['Normal'])
    p.inputs['Specular IOR Level'].default_value = 0.62

    # the panel folded under, seen at the edges
    under = _box('Chart.under', (XW0 + 0.004, YW0 - 0.005, 0.0001), (XW1 + 0.006, YW1 - 0.003, 0.00042), _mat('Nav.paper.back', (0.70, 0.66, 0.56), 0.6), 0)
    under.rotation_euler[2] = math.radians(0.5)

    # ---------------- what the navigator drew
    rows = gsfc_rows()
    rows = rows[(rows[:, 6] > -17.0) & (rows[:, 6] < 20.6)]
    north = np.array([W(a, b) for a, b in rows[:, 1:3]]); south = np.array([W(a, b) for a, b in rows[:, 3:5]])
    centre = np.array([W(a, b) for a, b in rows[:, 5:7]])
    north, south, centre = _smooth(north, 4), _smooth(south, 4), _smooth(centre, 4)
    strokes('Ink.band', [north, south], 0.00017, ink, seed=1, wobble=0.12)
    rnd = random.Random(7); hat = []
    nN = len(north); u = 0.0
    while u < nN - 9:
        i = int(u); f = u - i
        a = north[i] * (1 - f) + north[i + 1] * f
        j = min(u + 5.5 + rnd.uniform(-0.4, 0.4), nN - 1.001); k = int(j); g = j - k
        b = south[k] * (1 - g) + south[k + 1] * g
        t0, t1 = rnd.uniform(0.02, 0.10), rnd.uniform(0.90, 1.03)
        hat.append(np.array([a + (b - a) * t0, a + (b - a) * t1]))
        u += rnd.uniform(1.5, 2.3)
    strokes('Pencil.hatch', hat, 0.00013, graphite_soft, seed=2, wobble=0.3)

    E = W(20.4, -9.0); X_ = W(16.3, 14.7); LP = W(27.933, -15.383); FL = Wpx(6190, 7562)
    leg_a = _smooth(np.array([LP, W(25.6, -16.4), W(23.6, -16.9), W(21.9, -16.5), W(21.0, -14.6), W(20.6, -11.1), E]), 12)
    leg_b = _smooth(np.array([E] + [W(a, b) for a, b in ((20.2, -6.9), (19.8, -3.6), (19.3, -0.4), (18.8, 2.8), (18.2, 6.0), (17.5, 9.2), (16.8, 12.3))] + [X_]), 12)
    leg_c = _smooth(np.array([X_, W(16.05, 15.85), W(15.3, 16.45), W(13.8, 16.0), FL]), 12)
    strokes('Pencil.track.a', [leg_a], 0.00024, graphite, seed=3)
    tb = strokes('Pencil.track.b', [leg_b], 0.00036, graphite, seed=4)
    tc = strokes('Pencil.track.c', [leg_c], 0.00024, graphite, seed=5)
    F0, F1, F2 = 12, 98, 112                      # the line starts, reaches the exit tick, has turned south
    for cu, fa, fb, v0_ in ((tb.data, F0, F1, 0.012), (tc.data, F1, F2, 0.0)):
        cu.bevel_factor_mapping_end = 'SPLINE'
        cu.bevel_factor_end = v0_; cu.keyframe_insert('bevel_factor_end', frame=fa)
        cu.bevel_factor_end = 1.0 if cu is tb.data else 0.62; cu.keyframe_insert('bevel_factor_end', frame=fb)
        _keys_linear(cu)

    def tick(pt, d, ln=0.0045):
        nrm = np.array([-d[1], d[0]]) / np.hypot(*d)
        return np.array([pt - nrm * ln, pt + nrm * ln * 1.1])
    bdir = (leg_b[12] - leg_b[0]); bdir /= np.hypot(*bdir); xdir = (leg_b[-1] - leg_b[-12]); xdir /= np.hypot(*xdir)
    ang_e = math.atan2(bdir[1], bdir[0]); ang_x = math.atan2(xdir[1], xdir[0])
    letter = [tick(E, bdir), tick(X_, xdir)]
    nE = np.array([-bdir[1], bdir[0]]); nX = np.array([-xdir[1], xdir[0]])
    letter += hand('10 53%', E + nE * 0.0165 - bdir * 0.012, ang_e, 0.0050, seed=11)
    letter += hand('12 07%', X_ + nX * 0.0105 - bdir * 0.010, ang_x, 0.0050, seed=12)
    mid = W(17.85, -2.6); am = math.atan2(*(W(17.55, 3.0) - W(18.35, -1.6))[::-1])
    nm = np.array([-math.sin(am), math.cos(am)])
    letter += hand('SHADOW 2,165 - 2,550 km/h', mid, am, 0.0062, seed=13)
    letter += hand('001  2,041 km/h', mid - nm * 0.0104 + np.array([math.cos(am), math.sin(am)]) * 0.0284, am, 0.0062, seed=14)
    strokes('Pencil.lettering', letter, 0.00025, graphite, seed=6, wobble=0.2, step=0.0003)

    # the gummed label, typed
    lab = _box('Label', (-0.031, -0.0068, 0), (0.031, 0.0068, 0.00012), labelpaper, 0)
    lc = np.array([XW0 + 0.042, E[1] - 0.036]); la = math.radians(-3.5)
    lab.location = (lc[0], lc[1], float(hpaper(lc[0], lc[1])) + 0.00012); lab.rotation_euler = (0.006, -0.004, la)
    fnt = bpy.data.fonts.load(archive.path_of(MANIFEST, 'ofl-courierprime-bold'), check_existing=True)
    tcu = bpy.data.curves.new('Label.type', 'FONT'); tcu.body = 'TOTAL ECLIPSE 30 JUNE 1973'; tcu.font = fnt
    tcu.size = 0.0034; tcu.align_x = 'CENTER'; tcu.align_y = 'CENTER'; tcu.space_character = 1.02
    tob = bpy.data.objects.new('Label.type', tcu); sc.collection.objects.link(tob); tcu.materials.append(typed)
    tob.parent = lab; tob.location = (0.0003, 0.0002, 0.00015); tob.rotation_euler[2] = math.radians(0.6)

    # ---------------- the shelf (2 degrees askew under the chart)
    sh = bpy.data.objects.new('Shelf', None); sc.collection.objects.link(sh); sh.rotation_euler[2] = math.radians(-2.0)
    gy0, gy1 = YW0 - 0.040, YW0 - 0.014                    # the pencil groove, along the near side of the sheet
    wx = XW0 - 0.050
    parts = [_box('Shelf.top', (wx, gy1, -0.018), (0.34, 0.20, 0.0), rack, 0.0012),
             _box('Shelf.groove', (wx, gy0, -0.018), (0.34, gy1, -0.0065), rack, 0.0008),
             _box('Shelf.front', (wx, -0.30, -0.018), (0.34, gy0, 0.0), rack, 0.0012),
             _box('Shelf.lip', (wx - 0.016, -0.30, -0.018), (wx, 0.20, 0.0035), rack, 0.0012),
             _box('Shelf.back', (wx - 0.016, 0.20, -0.018), (0.34, 0.212, 0.034), rack, 0.0012),
             _box('Shelf.clip', (-0.19, YW1 - 0.016, 0.0012), (0.17, YW1 + 0.012, 0.0032), steel, 0.0005),
             _box('Shelf.clip.spring', (-0.19, YW1 + 0.004, 0.0032), (0.17, YW1 + 0.012, 0.0075), steel, 0.0008),
             _box('Floor', (-1.2, -1.2, -0.30), (1.2, 1.2, -0.29), dark, 0)]
    for i in range(6):
        parts.append(_lathe('Shelf.clip.screw.%d' % i, [(0, 0.0046), (0.0022, 0.0046), (0.0032, 0.0040), (0.0034, 0.0032)], chrome, 20))
        parts[-1].location = (-0.17 + i * 0.064, YW1 + 0.008, 0.0044)
    py_ = (gy0 + gy1) / 2 + 0.004; pz = -0.0065 + 0.0034; qx = -0.035
    parts += [_tube('Pencil.body', (qx + 0.175, py_ - 0.006, pz), (qx + 0.025, py_, pz), 0.0037, 0.0037, red, 6, False),
              _tube('Pencil.cone', (qx + 0.025, py_, pz), (qx + 0.006, py_ + 0.00076, pz), 0.0036, 0.0011, wood, 24, True, False),
              _tube('Pencil.lead', (qx + 0.006, py_ + 0.00076, pz), (qx, py_ + 0.001, pz), 0.0011, 0.0002, lead, 16),
              _tube('Pencil.band', (qx + 0.175, py_ - 0.006, pz), (qx + 0.183, py_ - 0.00632, pz), 0.0039, 0.0039, brass, 20)]
    er = _box('Eraser', (-0.014, -0.0075, 0), (0.014, 0.0075, 0.0085), rubber, 0.0016)
    er.location = (qx - 0.052, py_ - 0.001, -0.0065); er.rotation_euler[2] = math.radians(7)
    parts.append(er)
    for o in parts: o.parent = sh
    rule = bpy.data.objects.new('Scale', None); sc.collection.objects.link(rule)
    rb = _box('Scale.steel', (0, -0.008, 0), (0.152, 0.008, 0.0007), steel, 0.00015); rb.parent = rule
    tv2 = []; tf2 = []
    for i in range(1, 151):
        ln = 0.0052 if i % 10 == 0 else 0.0038 if i % 5 == 0 else 0.0024; x_ = i * 0.001; n0 = len(tv2)
        tv2 += [(x_ - 0.00006, 0.008 - ln, 0.00072), (x_ + 0.00006, 0.008 - ln, 0.00072), (x_ + 0.00006, 0.0079, 0.00072), (x_ - 0.00006, 0.0079, 0.00072)]
        tf2.append((n0, n0 + 1, n0 + 2, n0 + 3))
    rt_ = _obj('Scale.ticks', tv2, tf2, dark); rt_.parent = rule
    rule.location = (0.000, -0.079, float(hpaper(0.10, -0.075)) + 0.0002); rule.rotation_euler[2] = math.radians(-16.0)

    # eraser crumbs where he has worked, and a wire clip on the folded edge
    rc = random.Random(31); cv = []; cf = []
    crumb = _mat('Nav.crumb', (0.46, 0.39, 0.37), 0.9)
    for cx_, cy_, sd, cnt in ((-0.034, -0.064, 0.011, 22), (0.082, -0.044, 0.008, 12), (-0.128, -0.022, 0.007, 9), (qx - 0.045, py_ + 0.002, 0.012, 22)):
        for _ in range(cnt):
            x_ = rc.gauss(cx_, sd); y_ = rc.gauss(cy_, sd * 0.7)
            on = (XW0 < x_ < XW1 and YW0 < y_ < YW1)
            z_ = float(hpaper(x_, y_)) + 0.00004 if on else (-0.0065 if gy0 < y_ < gy1 else 0.0)
            l_, w_, h_ = rc.uniform(0.0002, 0.0007), rc.uniform(0.0001, 0.00024), rc.uniform(0.0001, 0.0002)
            a_ = rc.uniform(0, math.pi); ca_, sa_ = math.cos(a_), math.sin(a_); n0 = len(cv)
            for dx, dy, dz in ((-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0), (-0.6, -0.6, 1), (0.6, -0.6, 1), (0.6, 0.6, 1), (-0.6, 0.6, 1)):
                cv.append((x_ + dx * l_ * ca_ - dy * w_ * sa_, y_ + dx * l_ * sa_ + dy * w_ * ca_, z_ + dz * h_))
            cf += [(n0 + 4, n0 + 5, n0 + 6, n0 + 7), (n0, n0 + 1, n0 + 5, n0 + 4), (n0 + 1, n0 + 2, n0 + 6, n0 + 5), (n0 + 2, n0 + 3, n0 + 7, n0 + 6), (n0 + 3, n0, n0 + 4, n0 + 7)]
    _obj('Crumbs', cv, cf, crumb, True)
    pc = [(1.5, 6.0), (1.5, 22.0)]
    pc += [(3.75 - 2.25 * math.cos(t_), 22.0 + 2.25 * math.sin(t_)) for t_ in np.linspace(0, math.pi, 12)[1:]]
    pc += [(6.0, 3.0)] + [(3.0 + 3.0 * math.cos(t_), 3.0 - 3.0 * math.sin(t_)) for t_ in np.linspace(0, math.pi, 14)[1:]]
    pc += [(0.0, 26.0)] + [(3.9 - 3.9 * math.cos(t_), 26.0 + 3.9 * math.sin(t_)) for t_ in np.linspace(0, math.pi, 16)[1:]] + [(7.8, 8.0)]
    ccu = bpy.data.curves.new('Clip.wire', 'CURVE'); ccu.dimensions = '3D'; ccu.bevel_depth = 0.00042; ccu.bevel_resolution = 3; ccu.use_fill_caps = True
    csp = ccu.splines.new('POLY'); csp.points.add(len(pc) - 1)
    for i_, (x_, y_) in enumerate(pc): csp.points[i_].co = (x_ * 0.001, y_ * 0.001, 0, 1)
    cob = bpy.data.objects.new('Clip.wire', ccu); sc.collection.objects.link(cob); ccu.materials.append(chrome)
    cob.location = (-0.048, YW0 - 0.006, float(hpaper(-0.048, YW0 + 0.01)) + 0.0006); cob.rotation_euler = (0.0, 0.0, math.radians(-12))

    # ---------------- the dividers, open across the band
    Hh = np.array([0.078, 0.052]); T1 = np.array([0.036, -0.052]); T2 = np.array([0.104, -0.058]); zd = 0.0052
    hub = bpy.data.objects.new('Dividers', None); sc.collection.objects.link(hub); hub.location = (Hh[0], Hh[1], zd)
    for k, T in enumerate((T1, T2)):
        d = T - Hh; ln = float(np.hypot(*d)); a = math.atan2(d[1], d[0])
        leg = bpy.data.objects.new('Dividers.leg.%d' % k, None); sc.collection.objects.link(leg); leg.parent = hub
        leg.rotation_euler[2] = a
        zt = float(hpaper(T[0], T[1])) + 0.0004 - zd
        b = _tube('Dividers.brass.%d' % k, (0.004, 0, 0.0008 * (1 - 2 * k)), (ln * 0.74, 0, zt * 0.72), 0.0031, 0.0019, brass, 28)
        s_ = _tube('Dividers.point.%d' % k, (ln * 0.74, 0, zt * 0.72), (ln, 0, zt), 0.0012, 0.00012, chrome, 16)
        cl = _tube('Dividers.collar.%d' % k, (ln * 0.70, 0, zt * 0.68), (ln * 0.745, 0, zt * 0.725), 0.0024, 0.0024, steel, 20)
        for o in (b, s_, cl): o.parent = leg
        if k == 1:
            craft.sway(leg, path='rotation_euler', index=2, amplitude=0.0035, frames_per_swing=3.1, seed=5)
    for o in (_lathe('Dividers.hinge', [(0, -0.0042), (0.0066, -0.0042), (0.0072, -0.0036), (0.0072, 0.0036), (0.0066, 0.0042), (0, 0.0042)], brass, 40),
              _lathe('Dividers.screw', [(0, 0.0052), (0.0030, 0.0052), (0.0036, 0.0046), (0.0036, 0.0042)], steel, 24)):
        o.parent = hub
    hd = Hh - (T1 + T2) / 2; hd = hd / np.hypot(*hd)
    kn = _tube('Dividers.grip', (hd[0] * 0.006, hd[1] * 0.006, 0), (hd[0] * 0.026, hd[1] * 0.026, 0), 0.0026, 0.0022, steel, 20); kn.parent = hub

    # ---------------- the stopwatch
    sw = bpy.data.objects.new('Stopwatch', None); sc.collection.objects.link(sw)
    R = 0.0265
    case = _lathe('Stopwatch.case', [(0, 0), (R * 0.82, 0), (R * 0.97, 0.002), (R, 0.0055), (R * 0.985, 0.0092), (R * 0.93, 0.0118), (R * 0.90, 0.0122), (R * 0.885, 0.0108)], chrome, 96)
    dial = _lathe('Stopwatch.dial', [(0, 0.0102), (R * 0.885, 0.0102)], dialblack, 96)
    tv = []; tf = []
    for i in range(150):
        a = 2 * math.pi * i / 150; big = (i % 25 == 0); med = (i % 5 == 0)
        r0 = R * (0.70 if big else 0.76 if med else 0.80); r1 = R * 0.85; wdt = 0.00032 if big else 0.00018 if med else 0.00010
        ca, sa = math.cos(a), math.sin(a); n0 = len(tv)
        for rr, ww in ((r0, -wdt), (r0, wdt), (r1, wdt), (r1, -wdt)):
            tv.append((rr * sa + ww * ca, rr * ca - ww * sa, 0.01025))
        tf.append((n0, n0 + 1, n0 + 2, n0 + 3))
    ticks = _obj('Stopwatch.ticks', tv, tf, enamel)
    handv = [(-0.0004, -0.006, 0.0108), (0.0004, -0.006, 0.0108), (0.00012, R * 0.80, 0.0108), (-0.00012, R * 0.80, 0.0108)]
    hnd = _obj('Stopwatch.hand', handv, [(0, 1, 2, 3)], enamel)
    hnd.rotation_euler[2] = 0.9; hnd.keyframe_insert('rotation_euler', index=2, frame=0)
    hnd.rotation_euler[2] = 0.9 - math.radians(12.0) * 114 / 24; hnd.keyframe_insert('rotation_euler', index=2, frame=114)
    _keys_linear(hnd)
    boss = _lathe('Stopwatch.boss', [(0, 0.0114), (0.0011, 0.0114), (0.0013, 0.0106)], chrome, 20)
    cry = _lathe('Stopwatch.crystal', [(0, 0.0131), (R * 0.5, 0.0128), (R * 0.80, 0.0120), (R * 0.90, 0.0110)], glass, 64)
    stem = _tube('Stopwatch.stem', (0, R * 0.98, 0.006), (0, R + 0.006, 0.006), 0.0024, 0.0024, chrome, 20)
    crown = _tube('Stopwatch.crown', (0, R + 0.006, 0.006), (0, R + 0.0115, 0.006), 0.0042, 0.0040, chrome, 28)
    bow = bpy.data.curves.new('Stopwatch.bow', 'CURVE'); bow.dimensions = '3D'; bow.bevel_depth = 0.0009; bow.bevel_resolution = 3
    sp = bow.splines.new('POLY'); sp.points.add(24)
    for i, pt in enumerate(sp.points):
        a = -0.6 + (math.pi + 1.2) * i / 24
        pt.co = (0.0085 * math.cos(a), R + 0.0125 + 0.0085 * math.sin(a), 0.006, 1)
    bowo = bpy.data.objects.new('Stopwatch.bow', bow); sc.collection.objects.link(bowo); bow.materials.append(chrome)
    bpy.data.objects.remove(cry, do_unlink=True)
    nums = []
    for n in (5, 10, 15, 20, 25, 30):
        ncu = bpy.data.curves.new('Stopwatch.num.%d' % n, 'FONT'); ncu.body = str(n); ncu.size = 0.0036
        ncu.align_x = 'CENTER'; ncu.align_y = 'CENTER'; ncu.materials.append(enamel)
        nob = bpy.data.objects.new('Stopwatch.num.%d' % n, ncu); sc.collection.objects.link(nob)
        a_ = 2 * math.pi * n / 30.0; nob.location = (R * 0.58 * math.sin(a_), R * 0.58 * math.cos(a_), 0.01026)
        nums.append(nob)
    ring = _lathe('Stopwatch.subdial', [(R * 0.17, 0.01024), (R * 0.185, 0.01024)], enamel, 48); ring.location = (0, -R * 0.30, 0)
    nums.append(ring)
    for o in nums: o.parent = sw
    for o in (case, dial, ticks, hnd, boss, stem, crown, bowo): o.parent = sw
    sw.location = (-0.112, -0.068, 0.0012); sw.rotation_euler = (0.0, 0.0, math.radians(-38))

    # ---------------- camera, focus, light
    az = math.radians(35.0)
    v = np.array([math.cos(az), math.sin(az)]); rr = np.array([math.sin(az), -math.cos(az)])
    Ab = np.array([-0.112, 0.016]); A0 = Ab + rr * 0.010 - v * 0.012; A1 = Ab + rr * 0.108 + v * 0.084
    Dh, Hc = 0.375, 0.176
    cam_d = bpy.data.cameras.new('CAM_S1'); cam = bpy.data.objects.new('CAM_S1', cam_d); sc.collection.objects.link(cam)
    cam_d.lens = 60.0; cam_d.sensor_width = 36.0; cam_d.clip_start = 0.02; cam_d.clip_end = 20.0
    look = Vector((v[0] * Dh, v[1] * Dh, -Hc)).normalized()
    cam.rotation_euler = look.to_track_quat('-Z', 'Y').to_euler()
    for f, A in ((-2, A0 - (A1 - A0) * 3 / 111.0), (FRAMES + 3, A1 + (A1 - A0) * 3 / 111.0)):
        cam.location = (A[0] - v[0] * Dh, A[1] - v[1] * Dh, Hc); cam.keyframe_insert('location', frame=f)
    _keys_linear(cam)
    foc = bpy.data.objects.new('Focus', None); sc.collection.objects.link(foc)

    def tip(f):
        t = min(max((f - F0) / float(F1 - F0), 0.0), 1.0) * 0.988 + 0.012
        i = t * (len(leg_b) - 1); k = min(int(i), len(leg_b) - 2); g = i - k
        return leg_b[k] * (1 - g) + leg_b[k + 1] * g
    lab_pt = lc + np.array([0.012, 0.0])
    for f in range(-2, FRAMES + 4, 4):
        pt = tip(f)
        if f < 22:
            w_ = min(max((f - 6) / 16.0, 0.0), 1.0); w_ = w_ * w_ * (3 - 2 * w_); pt = lab_pt * (1 - w_) + pt * w_
        foc.location = (pt[0], pt[1], 0.001); foc.keyframe_insert('location', frame=f)
    cam_d.dof.use_dof = True; cam_d.dof.focus_object = foc; cam_d.dof.aperture_fstop = 10.0; cam_d.dof.aperture_blades = 8
    sc.camera = cam

    # the shelf lamp, low, from the back of the shelf (upper left of the frame)
    Lp = Vector((-0.30, 0.15, 0.24)); Lt = Vector((0.090, -0.045, 0.0))
    ld = bpy.data.lights.new('Lamp', 'SPOT'); lamp = bpy.data.objects.new('Lamp', ld); sc.collection.objects.link(lamp)
    lamp.location = Lp; lamp.rotation_euler = (Lt - Lp).to_track_quat('-Z', 'Y').to_euler()
    ld.color = (1.0, 0.70, 0.40); ld.energy = 8.5; ld.spot_size = math.radians(21.5); ld.spot_blend = 1.0; ld.shadow_soft_size = 0.0025
    # the disc of smoked celluloid on the lamp's arm: its round shadow is the Moon's
    disc = _lathe('Celluloid', [(0, 0), (0.0062, 0)], smoke, 48); disc.visible_camera = False
    arm = _tube('Celluloid.arm', (0.0062, 0, 0), (0.05, 0.02, 0.05), 0.0005, 0.0005, dark, 8); arm.parent = disc; arm.visible_camera = False
    crow = rows[:, 5:7]

    def on_centre(lon):
        lat = np.interp(lon, crow[:, 1], crow[:, 0]); return W(lat, lon)
    lon_tip = lambda f: np.interp(tip(f)[0], [W(19.0, l)[0] for l in np.linspace(-12, 18, 31)], np.linspace(-12, 18, 31))
    for f in range(-2, FRAMES + 4, 4):
        s_ = min(max((f - 1) / 111.0, -0.05), 1.05)
        ct = on_centre(lon_tip(min(f, F1)) + (-1.15 + 2.55 * s_) + max(f - F1, 0) * 0.07)
        T = Vector((ct[0], ct[1], float(hpaper(ct[0], ct[1]))))
        disc.location = Lp + (T - Lp) * 0.5; disc.keyframe_insert('location', frame=f)
    _keys_linear(disc)
    # the windows: dusk blue, and the copper rim of the horizon that slides as the aircraft flies
    def area(name, loc, aim, size, col, watts, diffuse=1.0):
        d = bpy.data.lights.new(name, 'AREA'); o = bpy.data.objects.new(name, d); sc.collection.objects.link(o)
        d.shape = 'RECTANGLE'; d.size, d.size_y = size; d.color = col; d.energy = watts; d.diffuse_factor = diffuse
        o.location = loc; o.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        return o
    far = Vector((v[0], v[1], 0)); rt = Vector((rr[0], rr[1], 0)); A3 = Vector((A0[0], A0[1], 0)) + rt * 0.05 + far * 0.03
    area('Window.blue', A3 + far * 0.85 + rt * 0.25 + Vector((0, 0, 0.62)), A3, (0.9, 0.34), (0.07, 0.33, 1.0), 2.6, 0.9)
    area('Window.side', A3 - far * 0.5 + rt * 0.7 + Vector((0, 0, 0.5)), A3, (0.5, 0.5), (0.07, 0.33, 1.0), 1.0, 1.0)
    rim = area('Horizon.rim', A3 + far * 0.85 - rt * 0.06 + Vector((0, 0, 0.405)), A3, (0.42, 0.014), (1.0, 0.36, 0.13), 0.55, 0.0)
    rim.keyframe_insert('location', frame=-2)
    rim.location = rim.location + rt * 0.30 + Vector((0, 0, 0.055)); rim.keyframe_insert('location', frame=FRAMES + 3)
    _keys_linear(rim)

    # ---------------- the film's lens and stock
    try:
        filmlook.motion_blur(sc, 0.5)
        filmlook.lens(sc, grain=0.05, grain_size=1.5, halation=0.2, vignette=0.26)
    except Exception as e:
        print('filmlook', e)
    r.compositor_device = 'CPU'
    return sc


def setup_shot(shot_id):
    sc = bpy.context.scene
    cam = bpy.data.objects.get('CAM_' + shot_id)
    if cam is None: raise ValueError('no camera for ' + shot_id)
    sc.camera = cam; sc.frame_start = 1; sc.frame_end = FRAMES; sc.frame_set(1)
