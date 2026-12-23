"""Nose to nose | finishes after assembly.

Retain the actual sheet, machining, wipe, cure and crease maps. All measurements
are local to the piece as built, including the two different rotating collars.
Only edit the inputs of opaque or glazed solids. Leave light paths, geometry,
motion and all source terms alone.
"""
import bpy
import re
from collections import defaultdict

_HARDWARE_PACKAGES = frozenset({
    'PROBE', 'DROGUE', 'JET', 'STAGE', 'MOUNTS', 'PANELS',
    'SERVICE', 'MIRROR', 'EAGLE', 'FOIL', 'ARRAY'
})
_PACKAGES = _HARDWARE_PACKAGES | {'EARTH', 'LIFE'}


class _Finish:
    """Small additions at the end of an existing signal chain."""
    def __init__(self, mat, shader):
        self.mat = mat
        self.tree = mat.node_tree
        self.p = shader
        self.offset = min(n.location.y for n in self.tree.nodes) - 540
        self.coord = None
        self.pending = {}

    def node(self, kind, label, col=0, row=0):
        n = self.tree.nodes.new('ShaderNode' + kind)
        n.label = label
        n.location = (self.p.location.x - 1690 + col * 202,
                      self.offset - row * 265)
        return n

    def put(self, val, dst):
        if isinstance(val, bpy.types.NodeSocket):
            self.tree.links.new(val, dst)
        else:
            dst.default_value = val

    def read(self, name):
        s = self.p.inputs[name]
        if name in self.pending:
            return self.pending[name]
        if s.is_linked:
            return s.links[0].from_socket
        v = s.default_value
        return v if isinstance(v, float) else tuple(v[:3])

    def connect(self):
        for k, v in self.pending.items():
            if k == 'Base Color' and isinstance(v, tuple):
                v = (*v, 1)
            self.put(v, self.p.inputs[k])

    def op(self, label, mode, a, b=None, c=None, col=3, row=0, clamp=False):
        n = self.node('Math', label, col, row)
        n.operation = mode
        n.use_clamp = clamp
        for s, v in zip(n.inputs, (a, b, c)):
            if v is not None:
                self.put(v, s)
        return n.outputs[0]

    def mad(self, a, b, c, label, col=4, row=0, clamp=False):
        return self.op(label, 'MULTIPLY_ADD', a, b, c, col, row, clamp)

    def vec(self, label, mode, a, b, col=1, row=0):
        n = self.node('VectorMath', label, col, row)
        n.operation = mode
        self.put(a, n.inputs[0])
        self.put(b, n.inputs['Scale'] if mode == 'SCALE' else n.inputs[1])
        return n.outputs[0]

    def coords(self):
        if self.coord is None:
            self.coord = self.node('TexCoord', 'Stock metres', 0, 1).outputs['Object']
        return self.coord

    def grain(self, pitch, label, detail=1.3, row=1):
        xyz = self.vec('Feed per metre', 'MULTIPLY', self.coords(), pitch, 1, row)
        n = self.node('TexNoise', label, 2, row)
        self.put(xyz, n.inputs['Vector'])
        n.inputs['Scale'].default_value = 1.
        n.inputs['Detail'].default_value = detail
        return n.outputs[0]

    def random(self):
        return self.node('ObjectInfo', 'Stock batch').outputs['Random']

    def tint(self, rgb):
        col = self.read('Base Color')
        self.pending['Base Color'] = (tuple(a*b for a,b in zip(col,rgb))
                 if isinstance(col, tuple) else
                 self.vec('Alloy', 'MULTIPLY', col, rgb, 6, 0))

    def reflectance(self, factor):
        self.pending['Base Color'] = self.vec('Finish reflectance', 'SCALE',
                self.read('Base Color'), factor, 7, 1)

    def adjust(self, name, gain, bias=0.):
        v = self.read(name)
        self.pending[name] = (min(1., max(0., v*gain+bias)) if isinstance(v,float)
            else self.mad(v, gain, bias, name, 6, 3 if name=='Metallic' else 2, True))

    def scatter(self, signal, amount, floor=.09):
        # A variable oxide film slightly broadens or narrows the original lobe.
        base = self.read('Roughness')
        v = self.mad(signal, amount, base, 'Polish', 7, 2)
        self.pending['Roughness'] = self.op('Retain tooth', 'MAXIMUM', v, floor,
                                            col=8, row=2)

    def soften(self, height, distance):
        n = self.node('Bump', 'Tension between fixings', 6, 4)
        self.put(height, n.inputs['Height'])
        n.inputs['Distance'].default_value = distance
        n.inputs['Strength'].default_value = .72
        if self.p.inputs['Normal'].is_linked:
            self.put(self.read('Normal'), n.inputs['Normal'])
        self.pending['Normal'] = n.outputs[0]

    def arris(self):
        # Polished radii of a turned part. Find the short slopes between a
        # transverse face and the wall. Use the actual geometric normal, so no
        # shadow tests and no dependency on the camera or direction of light.
        g = self.node('NewGeometry', 'Cut faces', 0, 4)
        n = self.node('VectorTransform', 'Spindle space', 1, 4)
        n.vector_type = 'NORMAL'
        n.convert_from = 'WORLD'
        n.convert_to = 'OBJECT'
        self.put(g.outputs['True Normal'], n.inputs[0])
        z = self.node('SeparateXYZ', 'Axis', 2, 4)
        self.put(n.outputs[0], z.inputs[0])
        w = self.op('Slope', 'ABSOLUTE', z.outputs['Z'], col=3, row=4)
        c = self.mad(w, -4, 4, 'Face plate', 4, 4)
        return self.op('Hand dressed radii', 'MULTIPLY', w, c, col=5, row=4, clamp=True)


def _collar(f, name, active):
    # Warmer passive forging, cool active ring. The stepped radius towards the
    # seal keeps a highlight after the body has turned away from specular.
    if active:
        f.tint((.849, .943, 1.029))
        f.adjust('Metallic', .69, .309)
        f.adjust('Roughness', .865, .029)
    elif re.search('skin|facing|plate|flats|key|head', name):
        f.tint((.78, .754, .706) if re.search('key|head|flats', name) else (.88, .855, .79))
        f.adjust('Metallic', .62, .377)
        f.adjust('Roughness', .96, .016)
    else:
        f.tint((1., .991, .96))
        f.adjust('Metallic', .78, .214)
        f.adjust('Roughness', .94, .006)
    # Narrow, discontinuous lines of lapping along the circumference. Tool
    # passes break over centimetres. Spacing normal to the feed ~1.2 mm.
    cut = f.grain((21, 21, 815), 'Interrupted lathe feed')
    feed = .163 if active else .206
    delta = f.mad(cut, feed, -.5*feed, 'Ground finish', 3, 1)
    if not re.search('head|key|flats|facing', name):
        delta = f.mad(f.arris(), -.071, delta, 'Dress the break', 5, 1)
    f.reflectance(f.mad(delta, -1.42, 1, 'Bared metal', 6, 1))
    f.scatter(delta, .83, .075 if 'roll' in name else .105)


def _probe(f, name):
    # Keep the low-value oxide on the head and the warm bronze stop.
    drawn = bool(re.search('drawn|sliding|piston|chrome|shaft', name))
    if 'bronze' in name:
        f.tint((1.14, 1.045, .91))
    elif re.search('gunmetal|anodise|race|spring|titanium', name):
        f.tint((.785, .82, .89) if 'race' not in name else (.84,.78,.72))
    else:
        f.tint((.926, 1.008, 1.066))
    f.adjust('Metallic', .72, .274)
    f.adjust('Roughness', .862, .003)
    # Let existing anisotropy and tooling survive a package update.
    an = f.p.inputs.get('Anisotropic')
    if an and not an.is_linked and an.default_value < .05 and drawn:
        ax = f.node('Tangent', 'Drawn tube', 7, 4)
        ax.direction_type = 'RADIAL'
        ax.axis = 'Z'
        f.pending['Tangent'] = ax.outputs[0]
        f.pending['Anisotropic'] = .29
        f.pending['Anisotropic Rotation'] = .25
    line = f.grain((1120, 1120, 49) if drawn else (84, 84, 1260),
                   'Draw marks' if drawn else 'Cutting tool')
    width = .145 if 'chrome' in name else .23
    delta = f.mad(line, width, -.5*width, 'Interrupted grain', 4, 1)
    if re.search('ground|lapped|shaft|sliding|drawn|piston|bronze', name):
        delta = f.mad(f.arris(), -.078, delta, 'Contact polish', 5, 1)
    f.reflectance(f.mad(delta, -1.68, 1., 'Residual oxide', 6, 1))
    f.scatter(delta, .76, .10)


def _mirror(f):
    # Bare SiO over Al. Cut diffuse contamination on the dark side, retaining
    # the reel-dependent changes and the raised, cloudy areas at the splices.
    f.tint((.818, .954, 1.036))
    f.adjust('Metallic', 1.03, -.015)
    f.adjust('Roughness', .87, .006)


def _skin(f, name):
    # Thin pale chromate and fresh aluminium fastened side-by-side.
    pale = bool(re.search('5056|chromate|light stock',name))
    f.tint((.875,.902,.89) if pale else (.899,.938,.97))
    f.adjust('Metallic', .77, .226)
    f.adjust('Roughness', .93)
    # Where the builder has already mapped the hand pressure, burnish the
    # returns slightly, leaving the stock in the middle at its satin finish.
    pull = next((n for n in f.tree.nodes if n.type == 'ATTRIBUTE' and
                 n.attribute_name.lower().endswith('_pull')), None)
    if pull:
        f.scatter(pull.outputs['Fac'], -.052, .228)
        return
    # A fallback for plainer versions of the roof. Use the blanket scan at
    # a much longer wavelength and smaller slope than loose insulation.
    photo = _data_image('acg_foil002', 'disp')
    if photo:
        uvw = f.vec('Sheet metres', 'MULTIPLY', f.coords(), (.29,.35,.39))
        tex = f.node('TexImage', 'Shallow buckling', 3, 1)
        tex.image = photo
        tex.projection = 'BOX'
        tex.projection_blend = .24
        f.put(uvw, tex.inputs[0])
        f.soften(tex.outputs[0], .0038 if pale else .0025)


def _service(f, name):
    f.tint((.807, .884, .964))
    f.adjust('Metallic', .71, .285)
    f.adjust('Roughness', .89, .044)
    # Draw out the streak along the stock. The tangents in the service
    # builder are already aligned with the long axis of the hull.
    a = f.p.inputs.get('Anisotropic')
    if a and f.p.inputs['Tangent'].is_linked and not a.is_linked and a.default_value > .1:
        f.pending['Anisotropic'] = .59 + .30*a.default_value
    # Alternate cooler and warmer heats of rolled stock even in plain sections.
    k = f.mad(f.random(), .135, .94, 'Clad lots', 4, 1)
    f.reflectance(k)


def _paint(f, name):
    # The launcher and adapter were coated together. Keep a slightly cooler
    # porcelain on the separate, much finer radiator extrusions.
    rad = 'radiator' in name
    if rad:
        f.tint((.89, .913, .924))
        f.adjust('Roughness', 1., .056)
        g = f.grain((5,5,24), 'Enamel flow', 2.)
    else:
        f.tint((.806, .811, .823))
        f.adjust('Roughness', 1., .035)
        g = f.grain((2.6,2.6,.77), 'Spray overlap', 2.7)
    gain = .215 if rad else .288
    lot = f.mad(f.random(), .092, .954-.5*gain, 'Coating lot', 3, 0)
    return_ = f.mad(g, gain, lot, 'Spray coverage', 4, 1)
    f.reflectance(return_)
    f.scatter(f.mad(g, .32, -.16, 'Bake variation', 4, 2), .79)


def _blanket(f, name):
    if re.search('black|graphite|carbon',name):
        f.tint((.82,.845,.865))
        f.adjust('Roughness', .82, .056)
    elif re.search('nickel|shield',name):
        f.tint((.9,.904,.93))
        f.adjust('Roughness', 1., .024)
    else:
        f.tint((.981,1.125,1.07))
        f.adjust('Roughness', .936, .012)
    # Creases, weave and tape have their own contours already.
    f.reflectance(f.mad(f.random(), .17, .912, 'Film thickness', 4, 1))


def _alloy(f, name):
    # On small pieces vary the finish by part, never per face or frame.
    scale = f.mad(f.random(), .192, .904, 'Etch time', 4, 1)
    f.reflectance(scale)
    if not f.p.inputs['Roughness'].is_linked:
        f.scatter(f.mad(scale, -.38, .373, 'Buffing', 5, 2), 1., .085)


def _data_image(asset, key):
    # Reuse unaltered Non-Color images from the builder only. No loading,
    # mutations of shared images, additional packed data or file dependencies.
    return next((im for im in bpy.data.images if asset in im.filepath and
                 key in im.filepath and im.colorspace_settings.name == 'Non-Color'), None)


def _glazing(f, name):
    # Fused silica. A trace of solvent at the outside of the clear aperture,
    # left by wiping before installation. Local X,Z are the glass face.
    marks = _data_image('acg_surfaceimperfections003','opacity')
    if marks is None:
        return
    uv = f.node('VectorRotate', 'Plane of pane', 1, 1)
    uv.rotation_type = 'X_AXIS'
    uv.inputs['Angle'].default_value = -1.570796327
    f.put(f.coords(),uv.inputs[0])
    point = f.vec('420 mm wipe', 'SCALE', uv.outputs[0], 1/.42, 2, 1)
    x = f.node('TexImage', 'Cleaned silica', 3, 1)
    x.image = marks
    f.put(point, x.inputs[0])
    r = f.node('VectorMath','Distance from centre',2,3)
    r.operation = 'LENGTH'
    f.put(f.coords(),r.inputs[0])
    rim = f.mad(r.outputs['Value'], 7.5, -.26, 'Outer edge', 3, 3, True)
    spots = f.op('Residue', 'MULTIPLY', rim, x.outputs[0], col=5, row=2)
    f.scatter(spots, .205, .039)
    f.pending['Transmission Weight'] = f.mad(spots, -.046, .996, 'Surface scatter', 7, 3, True)


def _engine(f, name):
    # The hot liner, its cooling animation and the plume are separate. The
    # rim should carry a silver line at the blue edge even as firing ends.
    if re.search('swaged|dressed|return|hoop|band',name):
        f.tint((1., 1.038, 1.093))
        f.adjust('Roughness', .81, .028)
        f.adjust('Metallic', .64, .356)
    elif 'cloth' in name or 'carrier' in name:
        f.tint((.968, .974, 1.025))
        f.adjust('Roughness', .908, .013)
    else:
        f.tint((1.054, 1.114, 1.14))
        f.adjust('Roughness', .892, .007)
    _alloy(f, name)


def _sort(mat, pkg, n, shader):
    """Recognize finishes by stock, package and shader. Keep specialist
    optics, paint masks, insulation, alloys and emissions separate."""
    re_ = lambda pattern: re.search(pattern, n) is not None
    if (pkg in ('EARTH','LIFE') or '_EMIT_' in mat.name.upper()
            or mat.animation_data or (mat.node_tree and mat.node_tree.animation_data)):
        return 'preserve · atmosphere, effects and light'
    if not shader:
        return None
    if re_('flag|insignia|screen |legend|letter|sight|reticle|anti-flare|reflex|marking|stencil'):
        return 'preserve · marks and targets'
    transmission = shader.inputs['Transmission Weight']
    if transmission.is_linked or transmission.default_value > .05:
        if (pkg == 'MIRROR' and re_('pane|glaz|glass') and
                transmission.default_value > .98 and not transmission.is_linked):
            return 'outer glazing'
        return 'preserve · optics and mesh'
    if pkg == 'JET' and re_('swaged|dressed|return|hoop|band|formed steel|turned nickel|coolant|sleeve weld'):
        return 'bell fittings'
    if pkg == 'STAGE' and re_('aft .*cloth|aft carrier|aft folded'):
        return 'bell fittings'
    if pkg == 'MIRROR' and (re_('alumini[sz]ed film|mirror tape|sio over') or
            any(a.type=='ATTRIBUTE' and 'mirror_coverage' in a.attribute_name.lower()
                for a in mat.node_tree.nodes)):
        return 'silver tape'
    if pkg == 'DROGUE' and re_('skin|facing|plate|flats|key|head|lead|roll|band|satin|arris|cut|funnel|nickel|gunmetal|inner'):
        return 'passive collar'
    if pkg == 'PROBE':
        if re_('barrel|spun alloy|collar finish'):
            return 'active collar'
        if re_('drawn|ground|sliding|shaft|lapped|rod eye|race|gunmetal|piston|chrome|titanium|forged|cold worked|bronze|spring steel|running land|cadmium'):
            return 'probe mechanism'
    if pkg == 'EAGLE' and re_('5056|fresh sheet|light stock|skin 2024'):
        return 'Eagle shield sheets'
    if pkg == 'SERVICE' and re_('cladding|clad wafer|brushed shell|tapered overlay|reflective lap'):
        return 'satin drum'
    if pkg in ('EAGLE','FOIL','JET') and re_('kapton|blanket|nickel around|crimped thin|drawn film|pressed black|tensioned two|formed shield|exposed nickel|pump jacket'):
        return 'blankets'
    if pkg in ('PANELS','MOUNTS','SERVICE','STAGE') and re_('radiator|white pressings|barrel lacquer|porcelain|enamel|repainted|fairing lacquer|white paint') and max(mat.diffuse_color[:3])>.3:
        return 'porcelain'
    if pkg == 'PANELS' and re_('alclad|liner sheet'):
        return 'panel lining'
    if re_('glass|pane|lens|outer film|light trap|aperture|woven metal|cut on bias|tracking light'):
        return 'preserve · optics and mesh'
    if pkg in _HARDWARE_PACKAGES:
        if mat.metallic > .56 and len(mat.node_tree.nodes) < 12:
            return 'hardware'
        if mat.metallic <= .56:
            return 'preserve · insulation, coatings and seals'
        if len(mat.node_tree.nodes) >= 12:
            return 'preserve · patterned stock'
    return None


def apply():
    """Improve the materials of the set that is in the scene."""
    edits = {
        'passive collar': lambda f,n: _collar(f,n,False),
        'active collar': lambda f,n: _collar(f,n,True),
        'probe mechanism': _probe,
        'silver tape': lambda f,n: _mirror(f),
        'Eagle shield sheets': _skin,
        'satin drum': _service,
        'porcelain': _paint,
        'panel lining': lambda f,n: f.tint((.955,1.,1.065)),
        'blankets': _blanket,
        'bell fittings': _engine,
        'outer glazing': _glazing,
        'hardware': _alloy
    }
    users = defaultdict(set)
    for ob in bpy.context.scene.objects:
        if ob.type in {'MESH','CURVE','FONT','SURFACE'} and not ob.hide_render:
            for slot in ob.material_slots:
                if slot.material:
                    users[slot.material].add(ob)
    groups, unknown = defaultdict(list), []
    for mat, objects in users.items():
        try:
            p = next((n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED'
                      and n.outputs[0].is_linked),None) if mat.use_nodes else None
            pkg, sep, name = mat.name.partition('_')
            if not sep or pkg.upper() not in _PACKAGES:
                # Some builders label a finish by stock alone. Only infer
                # its owner when all users belong to the same package.
                owners = {ob.name.partition('_')[0].upper() for ob in objects}
                pkg = owners.pop() if len(owners) == 1 else ''
                name = mat.name
            kind = _sort(mat, pkg.upper(), name.lower(), p)
            if kind:
                groups[kind].append((mat, p, objects))
            else:
                unknown.append(mat.name)
        except Exception as e:
            print('SURFACE classify', mat.name, str(e))
            unknown.append(mat.name)
    for kind, work in sorted(groups.items()):
        reached = set()
        for mat, p, obs in work:
            try:
                if kind in edits and not mat.get('SF1_finished'):
                    f = _Finish(mat, p)
                    edits[kind](f, mat.name.lower())
                    f.connect()
                    mat['SF1_finished'] = True
                reached.update(obs)
            except Exception as e:
                print('SURFACE skipped', kind, mat.name, str(e))
        print('SURFACE', kind, len(reached), 'objects')
    print('SURFACE unrecognized', ', '.join(sorted(unknown)) or 'none')
