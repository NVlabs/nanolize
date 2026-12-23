"""D, tracking telescope. Finishes belong to the moving AS-506 datum in metres.

Layer these *after* the individual shops' textures. Preserve the mask, compaction,
folds, seam attributes, silver brushing, ink outlines and flag pigments upstream.
"""
import re
from collections import defaultdict
import bpy
import craft


def _input(tree, pin, value):
    if isinstance(value, bpy.types.NodeSocket):
        tree.links.new(value, pin)
    else:
        pin.default_value = value[:3] if pin.type == 'VECTOR' else value


def _feed(pin):
    if pin.is_linked:
        return pin.links[0].from_socket
    return pin.default_value[:] if pin.type in ('RGBA', 'VECTOR') else pin.default_value


class _Finish:
    """Only build the fields this finish uses. No added mesh attributes."""
    def __init__(self, mat, shader, root):
        self.tree, self.shader = mat.node_tree, shader
        self.origin = root
        self.heated = any(n.type == 'VALUE' and
                          re.search('heat|hot gas|scorch', n.label.casefold())
                          for n in self.tree.nodes)
        self.reflectance = max(mat.diffuse_color[:3])
        self.coord = self.z = self.h = None
        self.row = defaultdict(int)
        self.top = max(n.location.y for n in self.tree.nodes) + 440

    def node(self, kind, label, col):
        n = self.tree.nodes.new('ShaderNode' + kind)
        n.label = label
        n.location = (self.shader.location.x - 240*col, self.top + self.row[col]*380)
        self.row[col] += 1
        return n

    def get(self, key):
        return _feed(self.shader.inputs[key])

    def set(self, key, value):
        pin = self.shader.inputs.get(key)
        if pin is not None and (isinstance(value, bpy.types.NodeSocket) or not pin.is_linked):
            _input(self.tree, pin, value)

    def op(self, code, label, col, *values):
        n = self.node('Math', label, col)
        n.operation = code
        for pin, v in zip(n.inputs, values):
            _input(self.tree, pin, v)
        return n.outputs[0]

    def vec(self, a, b, label, col=1):
        n = self.node('VectorMath', label, col)
        n.operation = 'MULTIPLY'
        _input(self.tree, n.inputs[0], a)
        _input(self.tree, n.inputs[1], b)
        return n.outputs[0]

    def lerp(self, weight, a, b, label, col=2):
        n = self.node('MixRGB', label, col)
        for pin, v in zip(n.inputs, (weight, a, b)):
            _input(self.tree, pin, v)
        return n.outputs[0]

    def scale(self, value, x0, x1, y0, y1, label, col=3):
        n = self.node('MapRange', label, col)
        n.clamp = True
        n.interpolation_type = 'SMOOTHSTEP'
        for pin, v in zip(n.inputs, (value,x0,x1,y0,y1)):
            _input(self.tree, pin, v)
        return n.outputs[0]

    def position(self):
        if self.coord is None:
            n = self.node('TexCoord', 'Exit plane reference', 8)
            n.object = self.origin
            self.coord = n.outputs['Object']
        return self.coord

    def station(self):
        if self.z is None:
            n = self.node('SeparateXYZ', 'Metres from F-1 lips', 7)
            _input(self.tree, n.inputs[0], self.position())
            self.z = n.outputs[2]
        return self.z

    def grade(self, values, label, col=4):
        """Small variations from one joint to the next, along the vehicle."""
        if self.h is None:
            self.h = self.op('MULTIPLY', 'Station / 112', 6, self.station(), 1./112)
        n = self.node('ValToRGB', label, col)
        n.width = 220
        _input(self.tree, n.inputs[0], self.h)
        ramp = n.color_ramp
        ramp.interpolation = 'EASE'
        stops = ramp.elements
        stops.remove(stops[1])
        for i,(h,rgb) in enumerate(values):
            p = stops.new(h/112.) if i else stops[0]
            p.position = h/112.
            p.color = (*rgb,1.)
        return n.outputs[0]

    def streak(self, across, along, label):
        v = self.vec(self.position(), (across, across, along), 'Axial grain, metres', 7)
        n = self.node('TexNoise', label, 6)
        _input(self.tree, n.inputs['Vector'], v)
        n.inputs['Scale'].default_value = 1.
        n.inputs['Detail'].default_value = 2.
        return n.outputs['Fac']

    def tint(self, gain, label):
        self.set('Base Color',self.vec(self.get('Base Color'),gain,label))

    def tooth(self, factor, bias=0.):
        self.set('Roughness',self.op('MULTIPLY_ADD','Surface roughness',1,
                                    self.get('Roughness'),factor,bias))

    def brush(self, strength):
        # Local Z follows each formed barrel, through pitch and roll.
        if self.shader.inputs['Tangent'].is_linked:
            return
        n = self.node('VectorTransform', 'Longitudinal finish', 1)
        n.convert_from, n.convert_to, n.vector_type = 'OBJECT', 'WORLD', 'VECTOR'
        n.inputs[0].default_value = (0.,0.,1.)
        self.set('Tangent',n.outputs[0])
        self.set('Anisotropic',strength)


def _enamel(f):
    # Pressed sheets, insulating finish on S-II, S-IVB and the white SLA.
    # Small variations in pigment remain within the common enamel.
    buff = (.992,.912,.766)
    white = (1.,.989,.947)
    trim = (.892,.893,.885)
    cone = (.726,.733,.737)
    fairing = (.842,.841,.777)
    intertank = (.937,.894,.784)
    cuff = (.93, .884, .808) if f.heated else (.665, .566, .448)
    batches = f.grade([(4.,cuff),(6.,(.957,.92,.86)),(11.,white),
                       (18.66,white),(18.78,intertank),(25.23,intertank),
                       (25.4,white),(39.,white),(39.16,trim),(42.59,trim),
                       (42.73,white),(49.12,white),(49.33,buff),(64.54,buff),
                       (64.75,white),(66.83,white),(67.,cone),(72.62,cone),
                       (72.8,(.94,.963,1.)),(84.78,(.94,.963,1.)),
                       (85.68,white),(87.67,white),(87.87,fairing),
                       (94.1,fairing),(94.3,white)],'Enamel by assembly')
    # At the high side of each structural lap the spray stays smooth.
    # A narrow, uneven strip under the edge holds residue from the rollout.
    # Leave the flush barrel welds alone.
    clear = (1., 1., 1.)
    land = (.755, .725, .696)
    joints = []
    for z, length in ((11.98,.28), (25.345,.38), (39.14,.21),
                      (42.656,.27), (47.634,.31), (49.12,.155), (66.86,.27),
                      (72.69,.22), (87.767,.25)):
        joints.extend(((z-length,clear), (z-.073,land), (z+.01, clear)))
    reach = f.grade(joints, 'Sheltered joint returns')
    runs = f.streak(1.65,.326,'Interrupted wash')
    mix = f.scale(runs,.339,.676,.09,.99,'Runoff')
    soil = f.lerp(mix, (1.,1.,1.,1.), reach, 'Residue under lap', 3)
    f.tint(f.vec(batches, soil, 'Enamel at the joint', 2), 'Factory coats')
    f.set('Specular IOR Level', .572)
    f.brush(.737)
    # Insulation, smooth skins and folded interstages take the same paint
    # differently. Retain the package's broad strokes and fluted returns.
    satin, flat, smooth = (.78,)*3, (.96,)*3, (.712,)*3
    gloss = f.grade([(11.89,satin),(12.,smooth),(18.65,smooth),(18.88,flat),
                     (25.25,flat),(25.4,satin),(66.83,satin),(67.,flat),
                     (72.62,flat),(72.8,satin),(87.67,satin),(87.87,smooth),
                     (94.1,smooth),(94.3,satin)],'Sheen by assembly')
    f.tooth(gloss)


def _checks(f):
    # Opaque carbon black absorbs most of the very broad sky reflection.
    f.set('Specular IOR Level', .066)
    f.brush(.44)
    f.tooth(.736, .055)
    f.tint((.924,.924,.924), 'Flat tracking paint')


def _trim(f):
    # Duller hand-fitted caps, raceways and clamping lands.
    f.set('Metallic',.028)
    f.set('Specular IOR Level',.29)
    r = f.node('ObjectInfo','Spray batch',4).outputs['Random']
    f.tint(f.lerp(r,(.745,.733,.714,1.),(1.04,1.045,1.04,1.),'Individual trim paint'),
           'Band finish')
    f.tooth(.88,f.scale(r,0.,1.,.18,.035,'Touch-up finish'))


def _ink(f):
    f.set('Specular IOR Level',.135)
    f.tooth(.93,.143)
    f.tint((.867,.853,.869),'Dense red transfer')


def _wall(f):
    # Exposed patches of the cold wall carry a compressed, wet layer.
    wet = f.streak(2.5,.39,'Water left between plates')
    width = f.scale(wet,.36,.65,0.,1.,'Wet and dry margins')
    f.tint(f.lerp(width,(.916,.941,.952,1.),(1.,.997,.978,1.),'Optical contact'),
           'Compacted ice')
    f.tooth(.862,f.scale(wet,.36,.66,.013,.053,'Damp varnish'))
    f.set('Specular IOR Level',.52)


def _frost(f):
    # Matte white, scattering, only a trace of sheen on the powder.
    # Keep the original compaction field. A crust stands more matt than
    # a torn shear face. Temper the darkest blue-grey granules toward white.
    f.set('Base Color', f.lerp(.21, f.get('Base Color'), (.895,.915,.921,1.),
                               'Multiple scattering in powder'))
    f.set('Sheen Weight',.123)
    f.set('Sheen Roughness',.64)


def _jackets(f):
    # The first band of the silver cloth is turned back against a hot lip.
    # Work across the quilt in one coordinate space. Leave the silver flanks
    # bright. The stain falls off before the upper fastening strap.
    seam = f.streak(2.56,.95,'Carbon between folds')
    edge = f.op('MULTIPLY_ADD','Uneven mouth',5,seam,1.21,f.station())
    soot = f.scale(edge,.54,1.32,1.,0.,'Turbine gas at the hem',4)
    hem = (.72,.585,.479,1.) if f.heated else (.42,.286,.195,1.)
    f.tint(f.lerp(soot,(.965,.958,.964,1.),hem,'Hot folded hem'),
           'Silver under soot')
    f.tooth(.78,f.op('MULTIPLY_ADD','Oxide tooth',2,soot,.173,.032))
    f.set('Metallic',.856)


def _return(f):
    # Narrow burnished steel catches a bright arc against the absorbent hem.
    f.tooth(.8)
    f.set('Metallic',.88)
    f.tint((1.03,.981,.899),'Bright alloy')


def _shield(f):
    # A sheltered brown metal mosaic inside each annular opening. Avoid
    # multiplying the response of the narrow folded edges by the same amount.
    if f.reflectance < .162 or f.heated:
        # Darkened shields and boots deserve to keep some hot bounce.
        f.tooth(.89,.012)
        f.tint((1.01,.988,.95), 'Heat-darkened shield')
        return
    patina = f.streak(1.37,2.5,'Shield tide marks')
    f.tint(f.lerp(f.scale(patina,.31,.71,0.,1.,'Deposits'),
                  (.357,.297,.232,1.),(.896,.84,.762,1.),'Warm face'),
           'Engine bay shield')
    f.tooth(.91,.042)


def _fins(f):
    # The exposed heels discolour first, trailing off up the cladding.
    # Keep the fin IDs, small pins and slim leading edges clean.
    axial = f.streak(2.85,.57,'Hot streaks')
    height = f.op('MULTIPLY_ADD','Heel return',5,axial,1.78,f.station())
    stain = f.scale(height,5.71,7.74,1.,0.,'Titanium oxide',4)
    lower = (.883,.807,.729,1.) if f.heated else (.51,.404,.331,1.)
    f.tint(f.lerp(stain,(.966,.978,1.,1.),lower,'Annealed edge'),
           'Tempered metal')
    f.tooth(.8,f.op('MULTIPLY_ADD','Heel tooth',2,stain,.132,.025))
    if f.reflectance > .16:
        f.set('Metallic',.79)


def _drum(f):
    # The satin drum has a finer polish than the foil. It has one highlight
    # broken by the existing axial sectors. No new seams around the cylinder.
    batch = f.node('ObjectInfo','Mill finish',4).outputs['Random']
    f.tooth(.77,f.scale(batch,.12,.87,-.013,.044,'Direction of burnishing'))
    f.tint(f.lerp(batch,(.9,.892,.882,1.),(1.13,1.124,1.093,1.),'Panels'),
           'Dural finish')


def _cover(f):
    # White glass cloth over the cone. Avoid a hard reflection on the resin.
    f.set('Sheen Weight',.093)
    f.set('Specular IOR Level',.28)
    f.tooth(.85,.182)
    f.tint((.954,.938,.898),'Warm resin')


def _hardware(f):
    # Same alloy, different mill and tool finishes. All smaller than
    # the painted panels. Use an object field so texture cannot crawl.
    variation = f.node('ObjectInfo','Individual fittings',4).outputs['Random']
    f.tooth(.95,f.scale(variation,.04,.96,-.047,.098,'Machining'))
    f.tint(f.lerp(variation,(.714,.701,.673,1.),(1.077,1.081,1.09,1.),'Cut and rolled'),
           'Alloy variation')


def _passive(mat, objs):
    # Ignore layout stand-ins, volumetric effects, the high ice veil and
    # specialty parts for which the shared factory already owns the finish.
    family = mat.name.partition('_')[0].upper()
    if family in {'LOW','LIFE','VEIL','RIM','JET','CORE','BAND','WAKE','COLLAR','FAN'}:
        return 'Air and exhaust'
    if any(n.type == 'OUTPUT_MATERIAL' and n.inputs['Volume'].is_linked
           for n in mat.node_tree.nodes):
        return 'Air and exhaust'
    if all(o.name.startswith('PROXY_') for o in objs):
        return 'Layout proxies'
    if re.search(r'probe|fractured ice|compression boot|fin marking|nozzle|throat|inboard|'
                 r'\.seals|seal tape|\.base$|lox dome|'
                 r'\.csm\.(aluminized|tape|mesh|coated|titanium|radiator|ceramic|sealant|'
                 r'shielding|niobium|thermal)',mat.name.casefold()):
        return 'Specialty finishes'


def _kind(mat, objs, p, vehicle):
    name = mat.name.casefold()
    preserved = _passive(mat, objs)
    if preserved:
        return preserved
    if not p or not any(o.type in ('MESH','FONT','CURVE') for o in objs):
        return None
    if vehicle.isdisjoint(objs):
        return None
    part = ' '.join(o.name.casefold() for o in objs)
    pigment = tuple(mat.diffuse_color[:3])
    if 'flag' in name or 'national colors' in part:
        return 'Flags'
    if re.search('rime|frost|ice blanket', name) or ('.ice' in part and p.inputs['Subsurface Weight'].default_value > 0):
        return 'Frost'
    if ('oxygen' in part or 'lox enamel' in name) and min(pigment)>.44:
        return 'Exposed wall'
    if ('legend' in name or '.ink' in part) and pigment[0]>4*pigment[1]:
        return 'Red legends'
    if ('roll' in name or 'crossbelt' in part or 'check' in name) and max(pigment)<.1:
        return 'Carbon'
    if ('enamel' in name or '.rp-1' in part) and min(pigment)>.46:
        return 'Enamel'
    if re.search(r'stringer|raceway|clamp paint', name) and min(pigment)>.4:
        return 'Trim'
    if 'glass cloth' in name or 'boost protection' in part:
        return 'Boost cover'
    if p.inputs['Metallic'].default_value>.398:
        if (re.search(r'thrust chamber wrap|thermal cloth|jacket foil',name)
                or ('.quilt' in part and '.csm.' not in part)):
            return 'F-1 jackets'
        if re.search(r'hot rim|bright binding|lip return',name):
            return 'Turned rims'
        if re.search(r'base shield|base gusset|shield seam|folded edge|heat tile',name):
            return 'Base screens'
        if re.search(r'ti cladding|fin doubler|titanium fin',name):
            return 'Fin metal'
        if re.search(r'brushed shell|anodized sheet|satin drum',name):
            return 'Dural sectors'
        if re.search(r'seam|titanium|brightmetal|alclad|bright fasteners|dull tooling|'
                     r'joint facing|silicate seal|plate|blanket|heatshield',name):
            return 'Small hardware'
    return None


def apply():
    """Improve the materials of the set that is in the scene."""
    users = defaultdict(set)
    root = None
    for obj in bpy.context.scene.objects:
        if 'stack_prefix' in obj and obj.type == 'EMPTY':
            root = obj
        for slot in obj.material_slots:
            if slot.material:
                users[slot.material].add(obj)
    # The shared stack owns its fittings even if the package prefix changes.
    vehicle = set(root.children_recursive) if root is not None else set()
    treatments = {'Enamel':_enamel, 'Carbon':_checks, 'Trim':_trim, 'Red legends':_ink,
                  'Exposed wall':_wall, 'Frost':_frost, 'F-1 jackets':_jackets,
                  'Turned rims':_return, 'Base screens':_shield, 'Fin metal':_fins,
                  'Dural sectors':_drum, 'Boost cover':_cover, 'Small hardware':_hardware}
    counts, unknown, preserved = defaultdict(set), [], defaultdict(set)
    for mat, objs in users.items():
        try:
            if not mat.use_nodes or not mat.node_tree:
                unknown.append(mat.name)
                continue
            p = next((n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED'
                      and n.outputs[0].is_linked),None)
            kind = _kind(mat,objs,p,vehicle)
            if kind in treatments and root is not None:
                # A revised package may put a fade or a time ramp directly
                # on a shader input. Keep those inputs as the builder keyed them.
                tree = mat.node_tree
                shader_path = p.path_from_id() + '.'
                if tree.animation_data and any(
                        curve.data_path.startswith(shader_path)
                        for curve in [*craft.curves(tree), *tree.animation_data.drivers]):
                    preserved['Keyed materials'].update(objs)
                    continue
                if not mat.get('SF1_finish'):
                    treatments[kind](_Finish(mat,p,root))
                    mat['SF1_finish'] = kind
                counts[kind].update(objs)
            elif kind:
                preserved[kind].update(objs)
            else:
                unknown.append(mat.name)
        except Exception as exc:
            print('SF1 ERROR',mat.name,str(exc))
    for kind in treatments:
        print('SF1',kind,len(counts[kind]),'objects')
    for kind, objects in sorted(preserved.items()):
        print('SF1',kind,len(objects),'objects retained')
    print('SF1 unrecognised:',', '.join(sorted(unknown)) or 'none')
