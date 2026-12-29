"""Flight 376, E. Finishing the lacquer and matching the air over the erg.

All distances are in aircraft or terrain coordinates. Operate on the supplied
BSDF inputs and leave the motion, direct catches and optical stack in place.
"""
import bpy
from collections import defaultdict

_TAG = "Finish | "


def _input(s):
    if s.is_linked:
        return s.links[0].from_socket
    if s.type in ('VECTOR', 'RGBA'):
        return tuple(s.default_value)
    return s.default_value


def _node(tree, kind, *fragments):
    for n in tree.nodes:
        if n.type != kind:
            continue
        tag = (n.name + ' ' + n.label).lower()
        if not fragments or any(f in tag for f in fragments):
            return n


class _Layer:
    """One removable frame per material. Commit downstream links last."""
    def __init__(self, mat, title):
        self.t = mat.node_tree
        self.p = _node(self.t, 'BSDF_PRINCIPLED')
        self.frame = self.t.nodes.new("NodeFrame")
        self.frame.name = self.frame.label = _TAG + title
        y = min(n.location_absolute.y for n in self.t.nodes)
        self.frame.location = (-2960, y - 1160)
        self.rows = defaultdict(int)
        self.todo = []

    def feed(self, s, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, s)
        elif s.type == 'VECTOR' and not isinstance(v, (float, int)):
            s.default_value = v[:3]
        else:
            s.default_value = v

    def make(self, kind, col, *args, op=None, label=''):
        n = self.t.nodes.new('ShaderNode' + kind)
        n.parent = self.frame
        n.location = (col*227, self.rows[col])
        n.label = label
        if op:
            n.operation = op
        self.rows[col] -= 530 if kind.startswith('Tex') else 340
        for i, v in enumerate(args):
            if v is not None:
                self.feed(n.inputs[i], v)
        return n

    def vec(self, op, col, a, b):
        n = self.make('VectorMath', col, a, op=op)
        self.feed(n.inputs[3 if op == 'SCALE' else 1], b)
        return n.outputs['Value' if op == 'DOT_PRODUCT' else 'Vector']

    def math(self, op, col, *args):
        return self.make('Math', col, *args, op=op).outputs[0]

    def mad(self, col, a, b, c):
        return self.math('MULTIPLY_ADD', col, a, b, c)

    def ramp(self, col, v, lo, hi, a=0., b=1., label=''):
        n = self.make('MapRange', col, v, lo, hi, a, b, label=label)
        n.interpolation_type = 'SMOOTHSTEP'
        return n.outputs[0]

    def noise(self, col, v, size, detail, title):
        n = self.make('TexNoise', col, v, label=title)
        n.inputs['Scale'].default_value = 1./size
        n.inputs['Detail'].default_value = detail
        return n.outputs['Fac']

    def split(self, col, v):
        return self.make('SeparateXYZ', col, v).outputs

    def coat(self, name):
        return _input(self.p.inputs[name])

    def put(self, target, source):
        if isinstance(target, str):
            target = self.p.inputs[target]
        self.todo.append((target, source))

    def commit(self):
        for target, source in self.todo:
            self.feed(target, source)


def apply():
    """Improve the materials of the set that is in the scene."""
    users = defaultdict(set)
    for ob in bpy.context.scene.objects:
        if ob.type in {'MESH','CURVE','SURFACE','FONT','VOLUME'}:
            for slot in ob.material_slots:
                if slot.material:
                    users[slot.material].add(ob)
    remaining = set(users)
    for label, recipe in _passes():
        reached = set()
        for mat, objects in users.items():
            try:
                if not (mat.use_nodes and mat.node_tree):
                    continue
                if any(n.name.startswith(_TAG) for n in mat.node_tree.nodes):
                    continue
                if recipe(mat, objects):
                    reached.update(objects)
                    remaining.discard(mat)
            except Exception as err:
                print('Surface skipped', mat.name, str(err))
        print('Surface', label, len(reached), 'objects')
    print('Surface unrecognised materials', ', '.join(sorted(m.name for m in remaining)) or 'none')


def _passes():
    return (("leading joint",_return),("wing lacquer",_wing),("pressure skin",_tube),
            ("outer glass",_windows),("sandstone",_sand),("remote towers",_far),("low banks",_low))


def _matches(mat, objects, words, anchors):
    if not any(x in mat.name.lower() for x in words):
        return False
    if not any(any(q in o.name.lower() for q in anchors) for o in objects):
        return False
    return _node(mat.node_tree, 'BSDF_PRINCIPLED') is not None


def _coords(g):
    import base
    n = g.make('TexCoord', 0)
    n.object = base.jet()
    return n.outputs['Object']


def _cloth():
    import assets
    img = assets.image(assets.path('acg_surfaceimperfections003', 'opacity'), 'Non-Color')
    if not img.packed_file:
        img.pack()
    return img


def _wash(g, coords, img, col, caption):
    n = g.make('TexImage', col, coords, label=caption)
    n.image = img
    n.extension = 'EXTEND'
    return n.outputs['Color']


def _return(mat, objects):
    """The rag turned the corner of the joint before the enamel dried.
    Keep evidence of it outside the raw metal, aligned with the sweep.
    """
    if not _matches(mat, objects, ('rib_', 'countersink'), ('ogive','rib_')):
        return False
    from base import port
    img = _cloth()
    g = _Layer(mat, 'Wiped lip at the pressure joint')
    # Local 0.56 m sample. Its long strands run along the formed sheet.
    pos = g.vec('SUBTRACT', 1, _coords(g), port(5.644, .228))
    u = g.vec('DOT_PRODUCT', 2, pos, (.401,.916,0.))
    v = g.vec('DOT_PRODUCT', 2, pos, (.916,-.401,0.))
    uv = g.make('CombineXYZ', 4, g.mad(3,u,1.7857,.51),g.mad(3,v,1.7857,.5)).outputs[0]
    wipe = _wash(g, uv, img, 5, '560 mm • last pass of the cloth')
    edge = g.math('ABSOLUTE', 3, u)
    sweep = g.math('ABSOLUTE', 3, v)
    across = g.ramp(4, edge, .035,.118,1.,0.)
    along = g.ramp(4, sweep, .12,.265,1.,0.)
    patch = g.math('MULTIPLY', 5, across,along)
    paint = g.ramp(4, g.coat('Metallic'), .085,.43,1.,.04)
    overlap = g.math('MULTIPLY', 6, patch,paint)
    # Preserve the optical slope of the scuff. Lamp catches stay in the
    # existing bare scores. Spent polish reads only on the paint.
    trace = g.math('MULTIPLY', 7, overlap, wipe)
    g.put('Base Color', g.vec('SCALE',9,g.coat('Base Color'),g.mad(8,trace,-.57,1.)))
    g.put('Coat Roughness', g.mad(8,trace,.146,g.coat('Coat Roughness')))
    g.put('Coat Weight',g.math('MAXIMUM',9,.0,g.mad(8,trace,-.46,g.coat('Coat Weight'))))
    g.commit()
    return True


def _pack(name, data):
    import numpy as np
    height,width = data.shape[:2]
    img=bpy.data.images.new(name,width=width,height=height,alpha=True,is_data=True)
    img.alpha_mode='CHANNEL_PACKED'
    img.colorspace_settings.name='Non-Color'
    img.pixels.foreach_set(np.clip(data+128./255.,0.,1.).ravel())
    img.update()
    img.pack()
    return img


def _sheets():
    """Subtle changes of white at the actual sheet breaks in shared.py.
    Chart in plan. Millimetre details are already on the individual plates.
    """
    import numpy as np
    import base
    name = 'Finish | Batches of enamel'
    if name in bpy.data.images:
        return bpy.data.images[name]
    x = 18.+(np.arange(2800,dtype='f')[None,:]+.5)*.01
    s = 1.+(np.arange(1200,dtype='f')[:,None]+.5)*.01
    edge = np.array([base.LE(float(y)) for y in s[:,0]],'f')[:,None]
    # Soft edges where a replacement sheet was blended into adjacent paint.
    def fade(t):
        a=np.clip(t,0.,1.)
        return a*a*(3.-2.*a)
    beams=(27.50,31.73,35.90,40.05,43.28)
    spans=(2.48,3.95,7.95,8.04,10.75)
    i,j=np.searchsorted(beams,x),np.searchsorted(spans,s)
    rng=np.random.default_rng(73063)
    t=rng.uniform(-1.,1.,(6,6,3)).astype('f')
    t[0,1]=(.48,.55,-.42)
    t[1,1]=(-.31,-.43,.52)
    t[:,3]=t[:,2]
    gain,dye,satin=t[i,j].transpose(2,0,1)
    gain*=.061
    dye*=.048
    satin*=.027
    # Airflow draws a faint tail of oxidised polish from parts of each lap.
    for k,a in enumerate(beams):
        q=slice(round((a-18.2)*100), round((a-16.8)*100))
        d=x[:,q]-a
        drag=.52+.24*np.sin(13.*s+2*k)+.19*np.cos(27.*s-k)
        toe=np.exp(-((d-.012)/.046)**2)
        aft=fade(1.-d/.94)*fade(d/.14)
        gain[:,q]-=drag*(.094*toe+.056*aft)
        satin[:,q]+=drag*(.049*toe+.023*aft)
        dye[:,q]+=.036*drag*aft
    weight=fade((x-edge-base.STRIP)/.20)*fade((44.64-x)/.32)*fade((s-1.42)/.43)
    # Store spectral reflectance offsets and roughness. A centimetre per texel.
    data=np.stack(((gain+.76*dye)*3.,gain*3.,(gain-1.26*dye)*3.,satin*5.),axis=-1)
    data*=weight[:,:,None]
    return _pack(name,data)


def _wing(mat, objects):
    # This layer spans the formed return, main sheet, and its sunk hardware.
    if not _matches(mat, objects, ('skin_','edge_','inspection','tip_enamel','ogive'),
                    ('edge_', 'skin_', 'ogive', '.tip')):
        return False
    g = _Layer(mat, 'Rolled sheet • lacquer and satin')
    # E_Flex changes Z. All three maps sample the same stable plan.
    co = g.vec('MULTIPLY',0,_coords(g),(1.,1.,0.))
    # The first pass follows the flow. The fainter short marks run off
    # axis. Correlate roughness with the sheen of the top film.
    long = g.vec('MULTIPLY',1,co,(.29,1.0,0.))
    drag = g.noise(2,long,.139,3.1,'Long overlap of sprayed coats')
    mottling = g.noise(1,co,.83,2.8,'Abrasion between services')
    open_coat = g.ramp(2,mottling,.29,.70,.16,1.)
    streak = g.mad(3,drag,1.,-.50)
    rub = g.math('MULTIPLY',4,streak,open_coat)
    satin = g.math("MULTIPLY",5,rub,.108)
    depth = g.mad(3,mottling,.21,.894)
    tint = g.mad(6,rub,.26,depth)
    pigment = g.vec('SCALE',7,g.coat('Base Color'),tint)
    gloss = g.math('ADD',6,g.coat('Coat Roughness'),satin)
    local = g.mad(5,rub,-.62,1.)
    if any(word in mat.name.lower() for word in ('skin_', 'ogive', 'inspection')):
        v = g.make('VectorMath',1,co,op='ABSOLUTE').outputs[0]
        plan = g.vec('MULTIPLY',2,v,(1./28.,1./12.,0.))
        uv = g.vec('ADD',3,plan,(-18./28.,-1./12.,0.))
        tex = _wash(g,uv,_sheets(),4,'Colour shift and satin at the sheet joins')
        neutral = 128./255.
        shift = g.vec('SUBTRACT',5,tex,(neutral,)*3)
        factor = g.vec('ADD',7,g.vec('SCALE',6,shift,1./3.),(1.,)*3)
        pigment = g.vec('MULTIPLY',8,pigment,factor)
        wear = g.mad(5,tex.node.outputs['Alpha'],.20,-neutral*.20)
        gloss = g.math('ADD',7,gloss,wear)
        local = g.mad(7,wear,-4.,local)
    g.put('Base Color',pigment)
    g.put('Coat Roughness',g.math('MAXIMUM',8,gloss,.023))
    g.put('Coat Weight',g.math('MULTIPLY',8,g.coat('Coat Weight'),local))
    g.commit()
    return True



def _splice_map():
    """Service history shared by the tube and the stripe.

    14 mm per sample along the tube. This is a map of coating properties,
    including the tilt of the finish on either side of the actual joins.
    All channels have a neutral value of 128. No lighting is stored here.
    """
    import numpy as np
    name='Finish | Tube laps'
    if name in bpy.data.images:
        return bpy.data.images[name]
    rng=np.random.default_rng(376052)
    width,height=4096,256
    dx,dz=57./width,3.2/height
    x=dx*(np.arange(width,dtype='f')[None,:]+.5)
    z=dz*(np.arange(height,dtype='f')[:,None]+.5)-1.6
    # gain, polish, slope of the pressed edge in the sheet, warmth
    value, satin, lean, tint = np.zeros((4,height,width),'f')
    def band(x0,x1):
        return slice(max(0,int(x0/dx)),min(width,1+int(x1/dx)))
    def ease(a):
        t=np.clip(a,0.,1.)
        return t*t*(3.-2.*t)
    # Major joints already outlined by shared._loft. Leave the first
    # two metres and final cone alone. Marks collect below the window band.
    joins=(2.16,5.50,8.02,10.97,12.375,15.58,18.78,22.,25.19,28.39,
           31.58,34.79,37.98,41.18,44.38,46.51,48.62,51.,53.27)
    for j,(a,b) in enumerate(zip(joins,joins[1:])):
        k=band(a-.25,b+.24)
        X=x[:,k]
        fade=ease((X-a)/.042)*ease((b-X)/.058)
        top=ease((z-.53)/.73)
        layer=rng.uniform(-.035,.026)
        # Local repairs below the entry and the roll over the fin root.
        if j in (2,8,14): layer=-.058
        value[:,k]+=fade*(layer*(1.-.52*top)+rng.uniform(-.021,.025)*top)
        satin[:,k]+=fade*rng.uniform(-.017,.025)
        tint[:,k]+=fade*rng.uniform(-.019,.024)
        y=(X-a)/rng.uniform(.054,.095)
        w=np.exp(-y*y)
        soft=.52+.24*np.sin(7*z+j)+.21*np.cos(17*z+2*j)
        hold=np.exp(-((z-rng.uniform(-.65,.77))/.67)**2)
        value[:,k]-=w*(.034+.094*soft)
        satin[:,k]+=w*(.064*hold+.021*soft)
        lean[:,k]+=y*w*(.005+.014*soft)
        # Narrow traces of compound drawn aft from a few low parts of a joint.
        if j in (3,7,11,13,14,15):
            for i in range(4):
                span=rng.uniform(.19,.86)
                d=(X-a)/span
                rise=z-rng.uniform(-.73,-.13)+rng.uniform(-.028,.064)*d
                mark=ease(d*16.)*ease(1.-d)*np.exp(-(rise/rng.uniform(.017,.055))**2)
                value[:,k]-=rng.uniform(.046,.154)*mark
                satin[:,k]+=.058*mark
                tint[:,k]+=.055*mark
    # Pressure and hand polish stop at the rubber, on both sides of
    # the doors and at the stowed brake. Distances are to rounded corners.
    for a,h,w,l,r in ((11.5,.234,.95,1.80,.152),(29.342,.031,.54,1.163,.128),
                      (33.073,.031,.54,1.163,.128),(48.50,.052,1.226,.535,.055)):
        k=band(a-w/2-.34,a+w/2+.34)
        u=np.abs(x[:,k]-a)-w/2+r
        v=np.abs(z-h)-l/2+r
        d=np.hypot(np.maximum(u,0.),np.maximum(v,0.))+np.minimum(np.maximum(u,v),0.)-r
        seam=np.exp(-(d/.037)**2)
        soft=np.exp(-(d/.124)**2)
        face=ease(-d/.055)
        pull=np.exp(-((z-h+.12)/.32)**2)
        value[:,k]-=.124*seam+.057*soft+.019*face
        satin[:,k]+=.073*seam-.067*soft*pull+.025*face
        tint[:,k]-=.036*face
        lean[:,k]+=.015*seam*np.sign(x[:,k]-a)
    data=np.stack((value*1.6,satin*2.7,lean*17.,tint*7.),axis=-1)
    return _pack(name,data)


def _tube(mat, objects):
    if not _matches(mat, objects, ('lacquer','stripe','finwhite','finnavy'),
                    ('monocoque','cheatline','stabilizer')):
        return False
    import base
    g = _Layer(mat, 'Pressure skin • polished paint across the access seams')
    # Both layers share exactly the same finish, including over the plugs.
    co = _coords(g)
    marks = g.vec('MULTIPLY',1,co,(.34,1.,1.75))
    wear = g.noise(2,marks,.485,2.2,'Feathered polishing along the tube')
    scale = g.ramp(3,wear,.26,.69,.945,1.033)
    gloss = g.ramp(3,wear,.30,.665,.031,-.019)
    colour = g.coat('Base Color')
    if 'fin' not in mat.name.lower():
        p = g.split(1,co)
        uv = g.make('CombineXYZ',3,g.mad(2,p[0],1./57.,0.),g.mad(2,p[2],1./3.2,.5))
        tex = _wash(g,uv.outputs[0],_splice_map(),4,'Sidewall • 14 mm per sample')
        neutral = 128./255.
        gain,finish,roll = g.split(6,g.vec('SUBTRACT',5,tex,(neutral,)*3))
        scale = g.mad(7,gain,.79,scale)
        gloss = g.mad(7,finish,.46,gloss)
        warm = g.mad(5,tex.node.outputs['Alpha'],1./7.,-neutral/7.)
        dye = g.vec('SCALE',6,(.65,.0,-1.04),warm)
        colour = g.vec('MULTIPLY',8,colour,g.vec('ADD',7,dye,(1.,1.,1.)))
        slope = g.vec('SCALE',7,tuple(base.world((1./17.,0.,0.))),roll)
        coat = g.p.inputs['Coat Normal']
        n = _input(coat) if coat.is_linked else g.make('NewGeometry',7).outputs['Normal']
        slant = g.vec('ADD',8,n,slope)
        g.put('Coat Normal',g.make('VectorMath',9,slant,op='NORMALIZE').outputs[0])
    g.put('Base Color',g.vec('SCALE',9,colour,scale))
    rough = g.math('ADD',8,g.coat('Coat Roughness'),gloss)
    g.put('Coat Roughness',g.math('MAXIMUM',9,.035,rough))
    g.commit()
    return True

def _windows(mat, objects):
    if not _matches(mat,objects,('pane','glass'),('windows',)):
        return False
    a = next((n for n in mat.node_tree.nodes if n.type=='ATTRIBUTE'
              and n.attribute_name.lower().endswith('roll')),None)
    e = _node(mat.node_tree,'EMISSION','horizon')
    if not a or not e or not e.inputs['Color'].is_linked:
        return False
    g = _Layer(mat, 'Triplex • uneven rake of the outer sheet')
    u,v,rake = g.split(0,a.outputs['Vector'])
    # Finer catches on the steeper panes. Let the other seats read dark.
    wash = g.ramp(1,rake,.120,.169,1.32,.14,'Reflection in the laminate')
    grey = g.ramp(1,rake,.110,.178,1.,.43)
    gather = g.mad(1,u,.28,v)
    lip = g.ramp(2,gather,-.62,.37,1.41,.45)
    slope = g.math('MULTIPLY',3,wash,lip)
    g.put(e.inputs['Color'],g.vec('SCALE',4,_input(e.inputs['Color']),slope))
    g.put('Base Color',g.vec('SCALE',3,g.coat('Base Color'),grey))
    g.put('Roughness',g.mad(2,grey,.13,.088))
    g.commit()
    return True


def _field(mat):
    return next((n.outputs for n in mat.node_tree.nodes
                 if n.type == 'GROUP' and all(k in n.outputs for k in ('Range','Sky','Partial'))), None)


def _sand(mat, objects):
    if 'land_' not in mat.name.lower():
        return False
    t = mat.node_tree
    field = _field(mat)
    grain = _node(t,'MIX_RGB','surface under dust')
    if field is None or not grain or not grain.inputs[2].is_linked:
        return False
    # Pigment alone. In particular the diffuse shadow receiver still sees
    # the same sun through precisely the same column of moving dust.
    g = _Layer(mat, 'Sand • pale deposits in the lee of darker ridges')
    ground = _input(grain.inputs[2])
    mean = grain.inputs[1].default_value[:3]
    width = g.vec('SUBTRACT',0,ground,mean)
    near = g.ramp(0,field['Range'],22000.,73000.,1.,.13)
    light = g.ramp(0,field['Sky'],.09,.87,.34,1.)
    weight = g.math('MULTIPLY',1,near,light)
    # Long colour variations follow the existing geological pigments.
    # Slightly cooler dusty hollows. Pale, less saturated windward sand.
    lift = g.vec('MULTIPLY',1,width,(.145,.228,.291))
    tone = g.vec('ADD',2,lift,(-.004,.006,.016))
    pigment = g.vec('ADD',4,ground,g.vec('SCALE',3,tone,weight))
    g.put(grain.inputs[2],g.vec('MAXIMUM',5,pigment,(.042,.034,.023)))
    g.commit()
    return True


def _far(mat, objects):
    if 'distant_' not in mat.name.lower():
        return False
    t = mat.node_tree
    e = _node(t,'EMISSION','scattered')
    h = next((n for n in t.nodes if n.type == 'ATTRIBUTE' and 'height' in n.attribute_name.lower()),None)
    field = _field(mat)
    if not (e and h and field and e.inputs['Color'].is_linked):
        return False
    g = _Layer(mat, 'Remote towers • mineral haze at the foot')
    low = g.ramp(0,h.outputs['Fac'],.13,.76,1.,0.)
    depth = g.ramp(0,field['Range'],26000.,65000.,.34,1.)
    dusk = g.ramp(0,field['Partial'],.035,.37,0.,1.)
    path = g.math('MULTIPLY',1,depth,dusk)
    path = g.math('MULTIPLY',2,path,low)
    tint = g.make('MixRGB',2,field['Sky'],(.030,.036,.053,1.),(.316,.236,.141,1.))
    weight = g.math('MULTIPLY',3,path,.39)
    out = g.make('MixRGB',4,weight,_input(e.inputs['Color']),tint.outputs[0])
    g.put(e.inputs['Color'],out.outputs[0])
    g.commit()
    return True


def _low(mat, objects):
    if 'banks_' not in mat.name.lower():
        return False
    t = mat.node_tree
    field = _field(mat)
    fill = _node(t,'EMISSION','between lobes')
    h = next((n for n in t.nodes if n.type=='ATTRIBUTE'
              and n.attribute_name.lower().endswith('lift')),None)
    if not (field and h and fill and fill.inputs['Color'].is_linked):
        return False
    # The lowest folds pick up a little of the sand. Use the existing
    # optical path, including its shadow timing and aerial perspective.
    g = _Layer(mat, 'Low banks • sand reflected in droplets')
    low = g.ramp(0,h.outputs['Fac'],.13,.82,1.,0.)
    day = g.ramp(0,field['Partial'],.14,.69)
    east = g.ramp(0,field['Sky'],.12,.87)
    lit = g.math('MULTIPLY',1,east,day)
    warm = g.math('MULTIPLY',2,lit,low)
    bounce = g.vec('SCALE',3,(.061,.043,.019),warm)
    g.put(fill.inputs['Color'],g.vec('ADD',4,_input(fill.inputs['Color']),bounce))
    g.commit()
    return True
