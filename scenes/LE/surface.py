"""E • Sunlit metal against the Atlantic.

Keep the production materials, including their time-dependent inputs and
measured fields. Finish in the part's coordinates, before lighting. Each
treatment commits its links only after it has successfully built.
"""
from collections import defaultdict
from math import tau
from os.path import realpath
import re
import bpy


def _read(socket):
    if socket.is_linked:
        return socket.links[0].from_socket
    value = socket.default_value
    if hasattr(value, '__len__'):
        return tuple(value[:3])
    return value


def _put(tree, value, socket):
    if isinstance(value, bpy.types.NodeSocket):
        tree.links.new(value, socket)
    else:
        if socket.type == 'RGBA' and len(value) == 3:
            value = (*value, 1.)
        socket.default_value = value


class _Layer:
    """Add a labelled subgraph alongside an existing shader."""
    def __init__(self, material, shader, label, maps):
        self.t = material.node_tree
        self.p = shader
        self.maps = maps
        self.label = label
        self.patch = {}
        self.new = []
        self.depth = {}
        self.rows = defaultdict(int)
        self.y = min(n.location.y for n in self.t.nodes)-560.
        self.x = shader.location.x-1700.
        self._local = self._lot = None

    def node(self, kind, *values, label=''):
        n = self.t.nodes.new('ShaderNode'+kind)
        self.new.append(n)
        col = 1+max((self.depth.get(v.node, -1) for v in values
                     if isinstance(v, bpy.types.NodeSocket)), default=-1)
        self.depth[n] = col
        n.location = self.x+col*210, self.y-self.rows[col]
        self.rows[col] += 460 if kind in ('TexNoise','TexImage','MapRange') else 250
        n.name = 'SF • '+(label or self.label)
        n.label = label or self.label
        return n

    def get(self, key):
        return _read(self.p.inputs[key])

    def set(self, key, value):
        self.patch[self.p.inputs[key]] = value

    def commit(self):
        before = {s: _read(s) for s in self.patch}
        try:
            for socket, value in self.patch.items():
                _put(self.t, value, socket)
        except Exception:
            self.discard()
            for socket, old in before.items():
                _put(self.t, old, socket)
            raise

    def discard(self):
        while self.new:
            self.t.nodes.remove(self.new.pop())

    def op(self, mode, *values, clamp=False):
        n = self.node('Math', *values)
        n.operation = mode
        n.use_clamp = clamp
        for s, v in zip(n.inputs, values):
            _put(self.t, v, s)
        return n.outputs[0]

    def mad(self, a, b, c, clamp=False):
        return self.op('MULTIPLY_ADD', a, b, c, clamp=clamp)

    def vec(self, mode, a, b):
        n = self.node('VectorMath', a, b)
        n.operation = mode
        _put(self.t, a, n.inputs[0])
        _put(self.t, b, n.inputs['Scale' if mode=='SCALE' else 1])
        return n.outputs[0]

    def split(self, xyz):
        n = self.node('SeparateXYZ', xyz)
        _put(self.t, xyz, n.inputs[0])
        return n.outputs

    def blend(self, mask, a, b):
        n = self.node('MixRGB', mask, a, b)
        for s,v in zip(n.inputs, (mask, a, b)):
            _put(self.t, v, s)
        return n.outputs[0]

    def remap(self, a, lo, hi, first=0., last=1.):
        n = self.node('MapRange', a)
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        for s,v in zip(n.inputs, (a,lo,hi,first,last)):
            _put(self.t, v, s)
        return n.outputs[0]

    @property
    def local(self):
        if self._local is None:
            self._local = self.node('TexCoord').outputs['Object']
        return self._local

    @property
    def lot(self):
        if self._lot is None:
            self._lot = self.node('ObjectInfo').outputs['Random']
        return self._lot

    def noise(self, scale, detail=2., lot=False):
        uv = self.vec('MULTIPLY', self.local, scale)
        if lot:
            uv = self.vec('ADD', uv, self.vec('SCALE', (7.1,.8,14.2), self.lot))
        n = self.node('TexNoise', uv)
        _put(self.t, uv, n.inputs[0])
        n.inputs['Detail'].default_value = detail
        n.inputs['Scale'].default_value = 1.
        return n.outputs['Fac']

    def photo(self, asset, channel, uv):
        key = (asset,channel)
        if key not in self.maps:
            import assets
            path = realpath(assets.path(*key))
            image = next((i for i in bpy.data.images if i.filepath and
                          i.colorspace_settings.name=='Non-Color' and i.packed_file and
                          realpath(bpy.path.abspath(i.filepath))==path),None)
            if image is None:
                image = bpy.data.images.load(path,check_existing=False)
                image.name = 'SF • '+asset+' '+channel
                image.colorspace_settings.name = 'Non-Color'
                image.pack()
            self.maps[key] = image
        n = self.node('TexImage', uv, label=asset+' • '+channel)
        n.image = self.maps[key]
        _put(self.t, uv, n.inputs[0])
        return n.outputs[0]

    def cylinder(self, turns, length):
        x,y,z = self.split(self.local)
        angle = self.op('ARCTAN2',y,x)
        u = self.mad(angle, turns/tau, self.lot)
        v = self.mad(z, 1./length, self.lot)
        n = self.node('CombineXYZ', u,v)
        _put(self.t, u, n.inputs[0])
        _put(self.t, v, n.inputs[1])
        return n.outputs[0]

    def finish(self, tint, rough=None, gain=None):
        c = self.vec('MULTIPLY',self.get('Base Color'),tint)
        if gain is not None:
            c = self.vec('SCALE',c,gain)
        self.set('Base Color',c)
        if rough is not None:
            self.set('Roughness',self.op('ADD',self.get('Roughness'),rough,clamp=True))


def _atlantic(g):
    # The chart already contains the current, suspended sediment and shore.
    # Strengthen blue absorption in deep water only. Leave the land,
    # atmosphere, gust field and reflected Sun alone.
    mix = g.get('Base Color').node
    if mix.type != 'MIX' or mix.data_type != 'RGBA' or 'ocean' not in mix.label.lower():
        return
    water = mix.inputs[6]
    c = _read(water)
    green = g.split(c)[1]
    shelf = g.remap(green, .008, .044)
    gain = g.blend(shelf,(.40,.41,.49),(.84,.94,.85))
    g.patch[water] = g.vec('MULTIPLY',c,gain)


def _caps(g):
    # Condensate in sunlit cores. Separation from the cooler translucent
    # skirts and slightly more extinction in the corresponding cast shadows.
    mixes = [n for n in g.t.nodes if n.type=='MIX_SHADER' and
             n.inputs[2].is_linked and n.inputs[2].links[0].from_node==g.p]
    if len(mixes)!=1:
        return
    f = mixes[0].inputs[0]
    a = _read(f)
    body = g.remap(a,.16,.68)
    g.patch[f] = g.op('MULTIPLY',a,g.mad(body,.19,1.),clamp=True)
    g.set('Color', g.vec('MULTIPLY',g.get('Color'),
                         g.blend(body,(.92,.96,1.),(1.19,1.15,1.08))))


def _lip(g):
    # Conversion coat on the outer roll, still reflecting the real Sun.
    # The adjacent Alclad land remains satin.
    # Leave the bare edges and the hand-rubbed exposed patches silver.
    margin = next((n.outputs[0] for n in g.t.nodes if n.type=='MAP_RANGE'
                   and 'exposed margin' in n.label.lower()),None)
    dye = (1.165,1.055,.705)
    if margin is not None:
        dye = g.blend(margin,dye,(1.03,1.02,1.))
    film = g.vec('MULTIPLY',g.get('Base Color'),dye)
    g.set('Base Color',g.vec('MINIMUM',film,(.97,.97,.97)))
    g.set('Roughness',g.op('MULTIPLY',g.get('Roughness'),1.22))
    g.set('Anisotropic',g.mad(g.get('Anisotropic'),1.11,.08,clamp=True))


def _seat(g):
    # Planar bearing face in metres. Pick up only the strong dragged
    # scratches and scuffs. Do not disturb the actual bolt contact fields.
    if any(n.type=='MAP_RANGE' and 'hairline' in n.label.lower() for n in g.t.nodes):
        # Newer joint shaders carry continuous scores across both faces.
        g.finish((.815,.76,.69),.045)
        return
    uv = g.vec('MULTIPLY',g.local,(1.37,1.37,1.))
    scores = g.remap(g.photo('acg_metal007','rough',uv),.126,.284)
    g.finish((.79,.74,.64),g.mad(scores,-.119,.059),g.mad(scores,.39,1.))


def _liner(g):
    # Elongated rubs in the resin at the inside of the shell, across
    # two to three bays. Use the actual burn map if the part has one.
    wash = g.photo('acg_surfaceimperfections003','opacity',g.cylinder(15,2.67))
    rub = g.remap(wash,.034,.40)
    hot = next((n.outputs['Fac'] for n in g.t.nodes if
                n.type=='ATTRIBUTE' and 'heat' in n.attribute_name.lower()),None)
    if hot is not None:
        rub = g.op('MULTIPLY',rub,g.mad(hot,-.83,1.))
    g.finish(g.blend(rub,(.73,.61,.51),(1.45,1.28,1.11)),g.mad(rub,-.205,.054))


def _hoop(g):
    # Use the existing folded edges as witnesses of the bright base metal.
    wear = next((n.outputs['Fac'] for n in g.t.nodes if n.type=='ATTRIBUTE'
                 and re.search('abraded|bent',n.attribute_name,re.I)),None)
    if wear is None:
        return
    g.finish(g.blend(wear,(.89,.79,.66),(1.52,1.44,1.26)),g.mad(wear,-.127,.038))
    c = g.p.inputs['Base Color']
    g.patch[c] = g.vec('MINIMUM',g.patch[c],(.94,.94,.94))


def _cut(g):
    # Narrow turned face adjoining the anodised lip. Different depths
    # of last pass expose slightly different amounts of clean Alclad.
    buff = g.remap(g.noise((1.69,1.69,14.)),.34,.65)
    g.finish(g.blend(buff,(.89,.81,.64),(1.64,1.39,1.)),g.mad(buff,-.16,-.047))


def _cover(g):
    # Landings of the dies on the outer face of cable covers. Pick up
    # sparse scuffs from the bearing stock on this developed plane too.
    _,y,z = g.split(g.local)
    n = g.node('CombineXYZ',y,z)
    _put(g.t,y,n.inputs[0])
    _put(g.t,z,n.inputs[1])
    uv = g.vec('ADD',g.vec('MULTIPLY',n.outputs[0],(2.,2.,1.)),
               g.vec('SCALE',(.67,1.58,0.),g.lot))
    polish = g.remap(g.photo('acg_metal007','rough',uv),.12,.29)
    g.finish(g.blend(polish,(.82,.78,.69),(1.35,1.32,1.3)),g.mad(polish,-.107,.029))


def _tubes(g):
    # Brushing and braze are already modelled individually. Only vary the
    # sheen between runs of cleaned tubes. A copy spans about 770 mm at
    # the exit of a 1.96 m chamber. Keep the blue reflection between wipes.
    wash = g.photo('acg_surfaceimperfections003','opacity',g.cylinder(8,.78))
    rub = g.remap(wash,.034,.33)
    g.finish(g.blend(rub,(.60,.59,.57),(1.16,1.11,1.04)),g.mad(rub,-.121,.047))


def _bands(g):
    # Edges are nickel. A little rub between rolls of the same stock
    # selectively breaks up the reflected line. Axial extent ~30 mm.
    rubbed = g.remap(g.noise((8.,8.,63.),2.,lot=True),.346,.652)
    g.finish(g.blend(rubbed,(.58,.57,.53),(1.28,1.21,1.15)),g.mad(rubbed,-.124,.071))


def _fasteners(g):
    # Separate lots of plated heads. In particular these must never read
    # as a perfectly even dotted line all the way round the cut.
    g.finish(g.blend(g.lot,(.66,.62,.57),(1.24,1.21,1.18)),g.mad(g.lot,-.129,.084))


def _white(g):
    # Same finish specification at each factory. The original pigments
    # differentiate glass cloth, enamel and hotter, dustier skirts.
    # Long spray passes have an open time measured in metres. Fine grain
    # is below the resolution of these lenses.
    thin = g.remap(g.noise((1.58,1.58,.31)),.255,.73)
    g.finish(g.blend(thin,(1.063,1.067,1.058),(.917,.906,.895)),
             g.mad(thin,.15,-.114))
    g.set('Coat Weight',g.mad(thin,-.28,.40))
    g.set('Coat Roughness',g.mad(thin,.174,.21))
    g.set('Diffuse Roughness',.16)


def _lagging(g):
    # Seal coat on the insulated drums, a softer return than enamel.
    # Where the builder supplies a registration map, keep the lower
    # sheen precisely over the porous cloth laps and the pad runnels.
    layers = next((n for n in g.t.nodes if n.type=='SEPARATE_COLOR'
                   and 'laps' in n.label.lower()),None)
    if layers:
        lap = g.mad(layers.outputs[1],1.25,layers.outputs[2],clamp=True)
        coat = g.remap(lap,.3,.76)
    else:
        coat = g.remap(g.noise((1.4,1.4,.5)),.29,.74)
    g.finish(g.blend(coat,(1.044,1.034,1.033),(.91,.916,.93)),g.mad(coat,.105,-.065))
    g.set('Coat Weight',g.mad(coat,-.16,.198))
    g.set('Coat Roughness',g.mad(coat,.21,.234))


def _checks(g):
    # The carbon lacquer is softer than the white paint. Lift the broad
    # return from the binder at grazing incidence without lifting the ink.
    dry = g.remap(g.noise((1.83,1.83,.36)),.285,.703)
    g.finish((1.,.983,.967),g.mad(dry,.058,-.037))
    g.set('Sheen Weight',g.mad(dry,.064,.049))
    g.set('Sheen Roughness',.48)
    g.set('Sheen Tint',(.58,.64,.69))
    g.set('Coat Weight',g.mad(dry,-.083,.185))
    g.set('Coat Roughness',g.mad(dry,.087,.306))


def _flutes(g):
    # Existing paint batches and press tooling run continuously over
    # the joint. More varnish on the tops of the 224 flutes. At their
    # roots primer shows through, especially aft toward the alloy seat.
    radial = g.vec('MULTIPLY',g.local,(1.,1.,0.))
    length = g.node('VectorMath',radial)
    length.operation='LENGTH'
    _put(g.t,radial,length.inputs[0])
    crest = g.remap(length.outputs[1],5.034,5.060)
    z = g.split(g.local)[2]
    edge = g.remap(z,42.703,43.63,1.,0.)
    passmark = g.remap(g.noise((2.6,2.6,.33)),.33,.69)
    root = g.mad(crest,-.77,1.)
    dry = g.op('MULTIPLY',root,g.mad(edge,.46,g.mad(passmark,.52,.02)))
    g.finish(g.blend(dry,(1.034,1.033,1.025),(.69,.656,.606)),g.mad(dry,.16,-.07))
    g.set('Coat Weight',g.mad(crest,.245,.082))
    g.set('Coat Roughness',g.mad(dry,.199,.248))
    g.set('Sheen Weight',g.mad(crest,.062,.018))
    g.set('Sheen Tint',(.73,.81,.88))


def _rime(g):
    # Where the adhesion field exists, let the weak, thin edges become
    # glassier as they break up. The high, opaque frost still scatters a
    # broad white return. All transmission and cutaway masks are original.
    bond = next((n.outputs['Fac'] for n in g.t.nodes if n.type=='ATTRIBUTE'
                 and n.attribute_name.lower().endswith('_bond')),None)
    if bond is not None:
        thick = g.remap(bond,.483,.756)
        g.finish(g.blend(thick,(.858,.926,.96),(1.13,1.09,1.04)),g.mad(thick,.24,-.226))
        g.set('Diffuse Roughness',g.mad(thick,.395,.094))
        g.set('Sheen Weight',g.mad(thick,.253,.045))
        g.set('Sheen Tint',(.86,.954,1.))
        g.set('Coat Weight',g.mad(thick,-.234,.241))
        g.set('Coat IOR',1.31)
        g.set('Coat Roughness',.228)
    else:
        g.finish((1.053,1.01,.995))
        g.set('Diffuse Roughness',.38)
        g.set('Sheen Weight',.16)
    g.set('Sheen Roughness',.53)


def _foil(g):
    # A sharper sky reflection at the packed end of the blanket. Keep
    # carbon at the exit and every individual stain and wrinkle.
    along = g.remap(g.split(g.local)[2],.60,2.27)
    g.finish(g.blend(along,(.74,.73,.74),(1.13,1.12,1.09)),
             g.mad(along,-.118,.042))


def _sheet(g):
    # Stock drawn out towards the fin tip. Wide reflections pick out
    # the grain. The structural heat stain is still the builder's.
    rub = g.remap(g.noise((.69,3.0,4.7),lot=True),.31,.68)
    g.finish(g.blend(rub,(.86,.84,.82),(1.07,1.07,1.06)),g.mad(rub,-.08,.032))
    g.set('Anisotropic',.34)
    tangent = g.node('VectorTransform',label='Stock direction')
    tangent.vector_type='VECTOR'
    tangent.convert_from='OBJECT'
    tangent.convert_to='WORLD'
    tangent.inputs[0].default_value=(1.,0.,0.)
    g.set('Tangent',tangent.outputs[0])


def _select(m, owners, p):
    names = m.name.lower()
    has = lambda text: re.search(text,names)
    attrs = {n.attribute_name.lower() for n in m.node_tree.nodes if n.type=='ATTRIBUTE'}
    layers = {n.layer_name.lower() for n in m.node_tree.nodes if n.type=='VERTEX_COLOR'}
    package = m.name.partition('_')[0].upper()
    if package not in owners and len(owners)==1:
        package = next(iter(owners))
    if package=='OCEAN' and p and p.type=='BSDF_PRINCIPLED' and has('water|sea|globe'):
        return 'Atlantic water',_atlantic
    if package=='LIFE' and p and p.type=='BSDF_DIFFUSE' and any(
            n.type=='ATTRIBUTE' and 'condensation' in n.attribute_name.lower()
            for n in m.node_tree.nodes):
        return 'Cumulus heads',_caps
    if not p or p.type!='BSDF_PRINCIPLED':
        return None
    if package=='RING':
        if has('rolled lip|conversion coat|polished lip'):
            return 'Rolled lip',_lip
        if has('alclad|bearing face'):
            return 'Joint lands',_seat
        if has('cut chamfer'):
            return 'Turned returns',_cut
        if has('cable cover|stamped lid'):
            return 'Pressed covers',_cover
        if has('phenolic|thermal liner') or 'ring_heat' in attrs:
            return 'Phenolic liner',_liner
        if has('folded edging|pressing') or attrs.intersection({'ring_bent','ring_abraded'}):
            return 'Ribs and hoops',_hoop
        if has('cadmium|rubbed head'):
            return 'Plated heads',_fasteners
    if package=='BELLS':
        if has('drawn stainless|temper|cooling tube') or 'bells_temper' in layers:
            return 'J-2 tubes',_tubes
        if has('turned nickel|rolled stainless|shrunk band|honed shoulder|cold rolled land'):
            return 'J-2 straps',_bands
        if has('cadmium|latch screw|annealed plat'):
            return 'Plated heads',_fasteners
    if package=='SHELL' and (has('on sheet|fluted paint') or {'shell_value','shell_dull'}<=attrs):
        return 'Interstage flutes',_flutes
    if package=='BOOST':
        if has('f.?1 blanket|quilted foil'):
            return 'F-1 blankets',_foil
        if has('clad titanium|fin skin'):
            return 'Titanium fins',_sheet
    if package in {'STACK','BOOST'}:
        if has('rime|frost') and not has('broken|edge'):
            return 'Rime',_rime
        if has('(tank|ivb) insulation|lagging coat'):
            return 'Tank seal coat',_lagging
        if has('roll|skirt carbon|iu black'):
            return 'Carbon checks',_checks
        if has('enamel|porcelain|cream topcoat|glass cloth|pressed flange'):
            return 'Porcelain enamel',_white
    return None


def apply():
    """Improve the materials of the set that is in the scene."""
    users = defaultdict(set)
    reached = defaultdict(set)
    skipped = []
    maps = {}
    for ob in bpy.context.scene.objects:
        if ob.type not in {'MESH','CURVE','FONT','SURFACE'}:
            continue
        for slot in ob.material_slots:
            if slot.material:
                users[slot.material].add(ob)
    for m, obs in users.items():
        kind = m.name
        layer = None
        try:
            if not m.use_nodes or not m.node_tree:
                skipped.append(m.name)
                continue
            nodes = m.node_tree.nodes
            if any(n.name.startswith('SF •') for n in nodes):
                continue
            if '_EMIT_' in m.name or any(n.type in ('VOLUME_PRINCIPLED','PRINCIPLED_VOLUME') for n in nodes):
                continue
            shader = next((n for n in nodes if n.type in ('BSDF_PRINCIPLED','BSDF_DIFFUSE')),None)
            owners = {ob.name.partition('_')[0].upper() for ob in obs}
            choice = _select(m,owners,shader)
            if not choice:
                skipped.append(m.name)
                continue
            kind, treatment = choice
            layer = _Layer(m,shader,kind,maps)
            treatment(layer)
            if not layer.patch:
                layer.discard()
                skipped.append(m.name)
                continue
            layer.commit()
            reached[kind].update(obs)
        except Exception as exc:
            if layer is not None:
                try:
                    layer.discard()
                except Exception:
                    pass
            print('SURFACE skipped',kind,m.name,str(exc))
    for kind, obs in sorted(reached.items()):
        print('SURFACE',kind,len(obs),'objects')
    print('SURFACE unrecognised or left in original finish',', '.join(sorted(skipped)) or 'none')
