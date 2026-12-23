"""Exterior of the AS-506 S-IC/S-II interstage, including the four ullage units.

Keep all of shared.saturn's object roots, shell target name and pivots. Absolute
vehicle stations on the Ring datum. Motor components are in each original
10-degree motor frame (+Z forward, +X away from skin, +Y round circumference).
The exposed section and the specular return inboard of the paint are RING's.
"""
import math
from math import sin, cos, pi, tau, radians
import random

import bpy
from mathutils import Vector
import base as b
import shared as s

SEED = 506192
MOTOR_LENGTH = 89 * .0254
CASE_R = 12.5 * .0254 / 2
CANT = radians(b.MOTOR_CANT)
EXIT_T = (b.SOLID_EXIT_Z-b.MOTOR_Z)*cos(CANT) - (b.SOLID_EXIT_R-b.MOTOR_R)*sin(CANT)
EXIT_X = (b.SOLID_EXIT_R-b.MOTOR_R)*cos(CANT) + (b.SOLID_EXIT_Z-b.MOTOR_Z)*sin(CANT)
CAP_T = EXIT_T + MOTOR_LENGTH
CLAMPS = (-.82, .79)
STRAPS_R = .177
LEAD_R = .009
LEAD_STEPS, LEAD_SIDES = 21, 12
N_CASE = 48
CAP_NUTS = 4
BRACKET_SIDES = 26
N_BAND = b.STUDS*4
# Nominal drawn band segments, indexed like the internal liner splices.
BAND_PIECES = 16
# Bend about the supplied trapezoid corners at .00, .12, .33 and .45 pitch.
FLUTE_SECTION = ((0.,0.),(.021,.025),(.042,.156),(.104,.80),
                 (.13,.96),(.155,1.),(.295,1.),(.32,.96),
                 (.346,.80),(.408,.156),(.429,.025),(.45,0.))

# Choices specific to this flight, indexed from the +X meridian.
DULL_CASES = {1:('B9B6A9',.57),3:('D6D6D3',.50)}
OXIDATION = (('6A5E55',.56),('625950',.61),('5C5650',.65),('706B62',.53))
WRAP_A = tuple(map(radians,(-24,-16,-58,19)))
WARM_CLAMP = (1, 1)
BUFFED = ((4, 18, 181, 193), (60, 61, 126, 155))
STAINED = ((0, 0), (1, 0), (2, 1))
RUBBED = ((0, -1), (1, -1), (3, 1))
# (azimuth, half length along forward band, reach of abrasion)
SCUFFS = ((radians(174.7),.086,.82),(radians(214.),.063,.69))
# Lifting-tool nicks in the outside of the forward roll. Cluster around
# the two drag marks and at the segment joins. Degrees from the +X meridian.
NICKS = (36.4,66.1,83.8,100.22,101.03,128.7,145.55,153.6,167.89,
         173.2,173.54,174.21,175.6,179.33,187.82,203.,213.8,215.17,
         215.6,251.2,276.2,326.7)
MIST = (55, 83, 195, 223)
PANEL_SHIFT = ((34, 46), (201, 210))
# Segment overlap in the flat between drawn ribs. Fraction of pitch,
# extra height in metres, openness of paint over the edge of the lap.
LAP = ((.505,.0000,.97),(.556,.0015,1.0),(.62,.0029,1.04),
       (.767,.0029,1.06),(.79,.0026,.91),(.812,.0003,.26),
       (.889,.0000,.38),(.944,.0000,.88))
MOTOR_PITCH = b.FLUTES//4


def discharge(phi,z):
    """Small area of the aft skirt exposed to the separation flash. The
    nozzles are canted *away* from the skin, already almost level with CUT.
    Keep the strongest marks on the shoes and the rim, not up the tank.
    """
    h=z-b.CUT
    if h>1.1:
        return 0.
    q=phi/(pi*.5)
    i=round(q)%4
    u=(q-round(q))*(pi*.5*b.SKIN_R)
    reach=(.66,.43,.55,.78)[i]
    width=(.46,.39,.53,.49)[i]
    local=u+(.12,-.13,.14,-.18)[i]*h
    w=width*(1.-.46*min(1.,h/reach))
    t=max(0.,1.-(local/w)**2)
    return (.79,.72,.64,.83)[i]*t*max(0.,1.-h/reach)**.95


class Shop(s._Kit):
    def __init__(self):
        super().__init__('SHELL')
        self.collection = b.collection('SHELL')
        self.datum = b.anchor('Ring')

    def _name(self, name):
        return 'SHELL_' + name

    def _bevel(self,o,width):
        # One facet holds the narrow highlight on screw heads and washers.
        # A second is useful on castings, but subpixel on these chamfers.
        super()._bevel(o,width)
        if 0.<width<.002:
            o.modifiers[-1].segments=1
        return o

    def turn(self, name, rings, mats, n=N_CASE, *, loop=False, caps=False):
        """Lathe. Rows are (station, radius, material of next face, smooth).
        Traverse aft to forward on the outside and return on the inside.
        """
        key = name, tuple(rings), tuple(mats), n, loop, caps
        if key in self.cache:
            return self.cache[key]
        v, f, slots, smooth = [], [], [], []
        for z, r, *_ in rings:
            v.extend((r*cos(i*tau/n), r*sin(i*tau/n), z) for i in range(n))
        for row in range(len(rings) if loop else len(rings)-1):
            i, j = row*n, ((row+1) % len(rings))*n
            slot, soft = rings[row][2:]
            for a in range(n):
                c = (a+1) % n
                f.append((i+a, i+c, j+c, j+a))
            slots.extend([slot]*n)
            smooth.extend([soft]*n)
        if caps:
            f.extend((tuple(reversed(range(n))), tuple(range(len(v)-n, len(v)))))
            slots.extend((rings[0][2], rings[-1][2]))
            smooth.extend((False, False))
        me = self._geo(name, v, f, mats[0], False)
        for m in mats[1:]:
            me.materials.append(m)
        me.polygons.foreach_set('material_index', slots)
        me.polygons.foreach_set('use_smooth', smooth)
        self.cache[key] = me
        return me


def reshape(obj, data, loc=(0,0,0)):
    """Re-use the actual supplied object and its parent."""
    obj.modifiers.clear()
    obj.data = data
    obj.location = loc
    return obj


def finishes(k):
    m = {a.name[6:]:a for o in b.owned('SHELL') if o.data for a in o.data.materials}
    for name, pigment, metal, rough, scale in [
        ('Fold', '887F72', .68,.52,18),
        ('Seat', '514940', .49,.55,11), ('Zinc', '999894', .64,.36,22),
        ('Strap alloy', 'ACA99E', .59,.46,12), ('New strap', 'CCAE82', .63,.39,16),
        ('Buff', 'C9CDCC', .84,.33,14), ('Pad', '4C4844', .32,.58,9),
        ('Jacket', 'A8A69D', .24,.52,6), ('Dull alloy', 'A09E93', .49,.48,6),
        ('Seat enamel', 'B1AFA3', .24,.49,9), ('Boot', '343434', .19,.55,16),
        ('Carbon liner', '1C1A18', .10,.76,31),
        ('Phosphate', '635F5A', .51,.57,15), ('Grip', '8A8277', .66,.46,20),
        ('Case tape', 'C6C3B8', .13,.52,9), ('Lap edge', '8D877A', .24,.46,17),
        ('Binding', '928A79', .15,.61,11),
        ('Igniter', '807B70', .57,.46,14), ('Potting', '302A26', .08,.71,32),
        ('Insulator', '56524A', .11,.68,22), ('Braid', '302E29', .23,.55,28),
        ('Cast lug', '837C71', .42,.55,23),
    ]:
        m[name] = k.mat(name, pigment, metal, rough, noise=scale, bump=.00023)
    # Cast ears are rougher than the straps. The pair nearest the exit
    # loses its plated finish during the four-second burn.
    m['Aft lug']=k.mat('Aft lug','837C71',.39,.59,noise=19,bump=.00023)
    g=Surface(m['Aft lug'])
    heat=g.noise(17,2.7,-1090,760,'Break in oxide')
    tint=g.madd(exposure(g),.66,g.madd(heat,.36,-.10,-899,703),-699,641)
    finish=g.ramp(tint,[(0,'857E74'),(.26,'777064'),(.61,'5D5144'),
                        (.88,'433C35')],-472,729,'Tempered lug')
    g.connect(finish,g.bsdf.inputs['Base Color'])
    for i, (hue, intensity) in enumerate(OXIDATION):
        m['Collar '+str(i)] = collar_paint(k,i,hue,intensity)
    return m


def _field(me, name, values):
    a = me.attributes.new('SHELL_'+name,'FLOAT','POINT')
    a.data.foreach_set("value", values)


class Surface:
    """Small material graphs. All fields live in the object's frame."""
    def __init__(self, mat):
        self.tree = mat.node_tree
        self.bsdf = self.tree.nodes.get('Principled BSDF')
        coord=next((n for n in self.tree.nodes if n.type=='TEX_COORD'),None)
        self.object = (coord or self.add('TexCoord',-1700,380)).outputs['Object']

    def add(self, kind, x, y, label=None):
        node = self.tree.nodes.new('ShaderNode'+kind)
        node.location = (x,y)
        if label:
            node.label = label
        return node

    def connect(self,value,socket):
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value,socket)
        else:
            socket.default_value=value

    def attr(self, name, x, y):
        node = self.add('Attribute',x,y,name)
        node.attribute_name = 'SHELL_'+name
        return node.outputs['Fac']

    def noise(self, scale, detail, x, y, label, uv=None):
        node = self.add('TexNoise',x,y,label)
        self.connect(uv if uv is not None else self.object,node.inputs[0])
        node.inputs['Scale'].default_value = scale
        node.inputs['Detail'].default_value = detail
        node.inputs['Roughness'].default_value = .59
        return node.outputs['Fac']

    def madd(self, a, gain, bias, x, y):
        node = self.add('Math',x,y)
        node.operation='MULTIPLY_ADD'
        for sock, val in zip(node.inputs,(a,gain,bias)):
            self.connect(val,sock)
        return node.outputs[0]

    def ramp(self,fac,stops,x,y,label):
        node=self.add('ValToRGB',x,y,label)
        self.connect(fac,node.inputs[0])
        r=node.color_ramp
        r.elements.remove(r.elements[1])
        for i,(t,hexcode) in enumerate(stops):
            el=r.elements.new(t) if i else r.elements[0]
            el.position=t
            el.color=s._rgba(hexcode)
        return node.outputs[0]

    def residue(self,color,pattern,ash):
        """In the grain of the painted surface. No gas or radiance."""
        contact=self.attr('Trace',-1280,1100)
        broken=self.madd(pattern,1.63,.19,-1040,1150)
        deposit=self.madd(broken,contact,0.,-860,1040)
        amount=self.madd(exposure(self),deposit,0.,-660,935)
        amount.node.use_clamp=True
        layer=self.add('MixRGB',-19,928,'After ignition')
        self.connect(amount,layer.inputs[0])
        self.connect(color,layer.inputs[1])
        self.connect(s._rgba(ash),layer.inputs[2])
        return layer.outputs[0]

    def bump(self,value,depth,strength,x,y):
        node=self.add('Bump',x,y)
        self.connect(value,node.inputs['Height'])
        node.inputs['Strength'].default_value = strength
        node.inputs['Distance'].default_value = depth
        self.connect(node.outputs[0],self.bsdf.inputs['Normal'])


def edge_paint(k):
    """Contact with a rolled edge scrubs enamel off in circumferential flecks.
    No highlight here should fight the narrower sun reflection on the liner.
    """
    mat=k.mat('Return paint',s.PORCELAIN,.21,.46)
    g=Surface(mat)
    coord=g.add('Attribute',-1660,-80,'Turning direction')
    coord.attribute_name='SHELL_Turning'
    draw=coord.outputs['Vector']
    pressure=g.attr('Pressure',-1380,700)
    slow=g.noise(6.3,3,-1420,450,'Handling')
    batch=g.attr('Batch',-800,855)
    brush=g.add('VectorMath',-1650,-520,'Drawn aluminium')
    brush.operation='MULTIPLY'
    g.connect(draw,brush.inputs[0])
    brush.inputs[1].default_value=(.31,.31,.92)
    score=g.noise(420,1.5,-1410,-700,'Burnishing lines',brush.outputs[0])
    rub=g.noise(98,3.1,-1420,70,'Squeezed enamel',draw)
    fleck=g.noise(340,2.3,-1420,-330,'Check on paint')
    wear=g.madd(slow,.92,pressure,-1190,640)
    wear=g.madd(rub,.71,wear,-1020,550)
    wear=g.madd(fleck,.28,wear,-858,495)
    wear=g.madd(score,.65,wear,-695,423)
    wear=g.madd(wear,.94,-1.254,-535,385)
    coat=g.ramp(wear,[(0,'E7E5DB'),(.16,'D5D1C5'),(.30,'BCB8A9'),
                 (.41,'A39A89'),(.49,'706454'),(.54,'574D41'),(.63,'5A5750'),
                 (.72,'908878'),(.81,'ACA89D'),(.92,'776E60'),(1,'463D36')],
                -303,535,'Enamel to primer and exposed alloy')
    p=g.bsdf.inputs
    # Batch shifts respect the boundary of each physical segment.
    pigment=g.add('VectorMath',-60,600,'Batch value')
    pigment.operation='SCALE'
    g.connect(coat,pigment.inputs[0])
    g.connect(batch,pigment.inputs['Scale'])
    g.connect(g.residue(pigment.outputs[0],slow,'493D31'),p['Base Color'])
    metal=g.madd(wear,.78,.14,-310,235)
    metal.node.use_clamp=True
    g.connect(metal,p['Metallic'])
    polish=g.madd(score,-.28,.51,-825,-58)
    g.connect(g.madd(rub,.19,polish,-500,-42),p['Roughness'])
    relief=g.madd(fleck,.28,rub,-960,-270)
    relief=g.madd(score,.62,relief,-702,-300)
    relief=g.madd(wear,-.90,relief,-525,-350)
    g.bump(relief,.00062,.48,-305,-260)
    return mat


def bands(k, m, bands):
    """Overlap the drawn flute ends. Fold stock back inside the aft cut
    (the nominal blank overhangs 10 mm). Fastener centres stay on LIPS_Z.
    """
    coat = edge_paint(k)
    rng = random.Random(SEED)
    for j, (o, z) in enumerate(zip(bands,b.LIPS_Z)):
        sign = 1 if j else -1
        hi = min(b.BAND_H/2, (b.SEAM-z if j else z-b.CUT)-.001)
        lo = -b.BAND_H/2
        r = b.BAND_R
        # (axial, radial, finish, smooth, contact). Return stops inside the
        # perimeter of the RING web by .002. No shared coplanar surfaces.
        section = [
            (lo,        b.SKIN_R, 2,False,.06),
            (lo,        r-.021,   1,False,.44),
            (lo+.004,   r-.010,   0,True, .38),
            (lo+.010,   r-.002,   0,True, .22),
            (lo+.014,   r,        0,True, .10),
            (hi-.013,   r,        0,True, .07),
            (hi-.008,   r-.001,   0,True, .16),
            (hi-.003,   r-.005,   0,True, .26),
            (hi-.001,   r-.010,   0,True, .37),
            (hi-.00018, r-.015,   0,True, .43),
            (hi,        r-.020,   0,True, .48),
            (hi-.00014, r-.022,   0,True, .58),
            (hi-.00045, r-.024,   0,True, .51),
            (hi-.00092, r-.025,   0,True, .76),
            (hi-.0011,  r-.026,   0,True, .86),
            (hi-.00090, r-.0275,  0,True, .56),
            (hi-.001,   r-.030,   0,True, .69),
            (hi-.0015,  r-.033,   0,True, .79),
            (hi-.003,   r-.036,   2,False,.71),
            (hi-.004,   r-.041,   1,True, .77),
            # Return the metal into its seat with a small drawn radius.
            # The vertical back rests against RING's outermost channel.
            (hi-.0056,  r-.0440,  0,True, .36),
            (hi-.0090,  r-.0468,  0,True, .57),
            (hi-.014,   b.SKIN_R, 2,False,.82),
        ]
        # Each returned end seats into a narrow line of recessed compound.
        samples=[]
        for a in range(N_BAND):
            phi=a*tau/N_BAND
            if (a+N_BAND//(2*BAND_PIECES)) % (N_BAND//BAND_PIECES) == 0:
                width=rng.uniform(.0036,.0055)
                for t,press,groove in ((-.023,.06,0.),(-width-.002,.25,0.),
                                     (-width,.58,.0028),(width,.58,.0028),
                                     (width+.002,.35,0.),(.017,.09,0.)):
                    samples.append((phi+t/r,press,groove))
            else:
                samples.append((phi,rng.uniform(-.07,.07),0.))
        bruises={}
        if j:
            for position in NICKS:
                phi=radians(position)
                size=rng.uniform(.0032,.0093)
                # No narrow slivers where the edge of a chip nearly meets a
                # regular subdivision. Leave the compound in its own groove.
                if any(abs(a-phi)*r<size+.009 and d for a,_,d in samples):
                    phi+=.033/r
                samples=[t for t in samples if abs(t[0]-phi)*r>size+.002]
                samples.extend(((phi-size/r,.015,0.),(phi,.02,0.),(phi+size/r,.035,0.)))
                bruises[phi]=(rng.uniform(6.7,10.8),rng.uniform(.00037,.00123),
                               rng.uniform(.26,.69),rng.uniform(.32,.67),rng.uniform(-.61,.61))
            samples.sort()
        batches=[rng.uniform(.865,1.035) for _ in range(BAND_PIECES)]
        batches[7],batches[8],batches[9]=.808,1.034,.908
        # Slight imprints where the fasteners clamped the substrate.
        crush=[rng.uniform(-.065,.182) for _ in range(b.STUDS)]
        for p in rng.sample(range(b.STUDS),23):
            crush[p]=rng.uniform(.235,.47)
        v,f,indices,shaded,contact,grain,batch,trace=[],[],[],[],[],[],[],[]
        n=len(samples)
        for h,(d,rad,slot,soft,load) in enumerate(section):
            for a,(phi,extra,dent) in enumerate(samples):
                # Forming tolerance, submillimetre, at the turn only.
                phase=phi*b.STUDS/tau
                pressing=crush[int(phase)%b.STUDS]*max(0.,1.-2.7*abs(phase%1.-.5))
                wear=rng.uniform(-.00023,.00023)*load
                radius=rad-dent*max(0.,(rad-b.SKIN_R)/(r-b.SKIN_R))
                depth=d+wear-dent*max(0.,(d-lo)/(hi-lo))-.0015*load*pressing
                if phi in bruises:
                    centre,depth_loss,bite,taper,tilt=bruises[phi]
                    weight=max(0.,1.-abs(h-centre)*taper)
                    depth-=weight*depth_loss
                    radius-=weight*depth_loss*.52
                    extra+=weight*bite
                    # Let a narrow scrape run obliquely across the shoulder.
                    phi+=tilt*.0038*max(-1.,min(1.,(h-centre)*.6))/r
                x,y=radius*cos(phi),radius*sin(phi)
                extra+=pressing*max(0.,1.-abs(h-7)*.128)
                v.append((x,y,z+sign*depth))
                # Two short drag marks left by the lifting gear on the outside turn.
                if j and 6<=h<=14:
                    for az,length,strength in SCUFFS:
                        u=(phi-az)*r/length
                        local=max(0.,1.-u*u)
                        extra+=strength*local*max(0.,1.-abs(h-9.45-u*3.5)*.245)
                contact.append(load*.84+extra)
                batch.append(batches[round(phi*BAND_PIECES/tau)%BAND_PIECES])
                trace.append(discharge(phi,z+sign*depth))
                grain.extend((x*.124,y*.124,(rad-r)*1.37+depth*.36))
                i, l = h*n, ((h+1)%len(section))*n
                c=(a+1)%n
                face=(i+a,i+c,l+c,l+a)
                f.append(face if j else face[::-1])
                indices.append(2 if dent and samples[c][2] else slot)
                shaded.append(soft)
        me=k._geo('Strake return',v,f,coat,False)
        for mat in (m['Fold'],m['Seat']):
            me.materials.append(mat)
        me.polygons.foreach_set('material_index',indices)
        me.polygons.foreach_set('use_smooth',shaded)
        _field(me,'Pressure',contact)
        _field(me,'Batch',batch)
        _field(me,'Trace',trace)
        attr=me.attributes.new('SHELL_Turning','FLOAT_VECTOR','POINT')
        attr.data.foreach_set('vector',grain)
        reshape(o,me)


def bridge(k,m,label,angle,z):
    """Clipped-corner splice key captured under two existing washers.
    The stock is flat and its buried back overlaps the curved bed by 1 mm.
    """
    if label not in k.cache:
        outline=[(-.091,-.015),(-.076,-.031),(.076,-.031),(.091,-.015),
                 (.091,.015),(.076,.031),(-.076,.031),(-.091,.015)]
        v=[(x,y,t) for x in (-.002,.0037) for y,t in outline]
        f=[tuple(reversed(range(8))),tuple(range(8,16))]
        for i in range(8):
            c=(i+1)%8
            f.append((i,c,c+8,i+8))
        k.cache[label]=k._geo('Splice key',v,f,m[label],False)
    p=(b.BAND_R*cos(angle),b.BAND_R*sin(angle),z)
    k._bevel(k._obj('Splice key',k.cache[label],p,(0,0,angle),k.datum),.0011)


def fasteners(k,m,studs):
    """Fastener centres stay on gauge. At joints a captured key takes two
    higher heads. Eight heads show spanner polish. Elsewhere the finish
    changes in batches as a run of older plated stock is used up.
    """
    rng=random.Random(SEED+23)
    pitch=b.STUDS//BAND_PIECES
    for j,(o,z) in enumerate(zip(studs,b.LIPS_Z)):
        v,f,idx,smooth=[],[],[],[]
        def make(profile,n,phase,material,soft):
            start=len(v)
            f.append(tuple(start+i for i in reversed(range(n))))
            idx.append(material)
            smooth.append(False)
            for row,(dr,rad) in enumerate(profile):
                base=len(v)
                for i in range(n):
                    phi=i*tau/n+phase
                    x,y=b.BAND_R+dr+seat,rad*cos(phi)
                    v.append((x*ca-y*sa,x*sa+y*ca,z+rad*sin(phi)))
                    if row:
                        a=base+i
                        c=base+(i+1)%n
                        f.append((a-n,c-n,c,a))
                        idx.append(material)
                        smooth.append(soft and row==1)
            f.append(tuple(range(len(v)-n,len(v))))
            idx.append(material)
            smooth.append(False)
        for i in range(BAND_PIECES):
            grip='Grip' if (i+j*5)%7 in (0,1) else 'Dull alloy'
            bridge(k,m,grip,(i+.5)*tau/BAND_PIECES,z)
        for p in range(b.STUDS):
            a=(p+.5)*tau/b.STUDS
            ca,sa=cos(a),sin(a)
            splice=p%pitch in (pitch//2-1,pitch//2)
            old=(p//5+3*j)%11 in (0,4,7) or rng.random()<.095
            seat=.00325 if splice else 0.
            size=.024 if splice else (.0208 if old else .0225)
            make(((-.0019,size),(.0019,size),(.0036,size-.002)),12,0,0,True)
            finish=3 if p in BUFFED[j] else (4 if old else (2 if rng.random()<.25 else 1))
            height=(.0146 if splice else (.0093 if old else .0114))+rng.uniform(-.0005,.0005)
            head=.0178 if splice else .0167
            make(((.0032,head),(height-.002,head),(height,head-.0024)),6,
                 rng.uniform(0,pi/3),finish,False)
        me=k._geo('Pitch circle',v,f,m['Seat'],False)
        for mat in (m['Zinc'],m['Dull alloy'],m['Buff'],m['Phosphate']):
            me.materials.append(mat)
        me.polygons.foreach_set('material_index',idx)
        me.polygons.foreach_set('use_smooth',smooth)
        reshape(o,me)


def panel_paint(mat,carbon=False):
    """Keep the original pigments and their object-space spray finish.
    Shade the flute roots and the trapped dust where sheet goes under a band.
    """
    mat=mat.copy()
    mat.name=mat.name.split('.')[0]+' on sheet'
    g=Surface(mat)
    p=g.bsdf
    gain=g.attr('Value',-885,695)
    rough=g.attr('Dull',-685,452)
    stretch=g.add('VectorMath',-1540,420,'Along drawn ribs')
    stretch.operation='MULTIPLY'
    g.connect(g.object,stretch.inputs[0])
    g.connect((1.,1.,.34),stretch.inputs[1])
    flow=g.noise(5.4,3.4,-1240,532,'Spray texture',stretch.outputs[0])
    # Very little all-over variation. The largest shift is at the seams.
    variability=.52 if carbon else .25
    local=g.madd(flow,variability,1.-.5*variability,-943,519)
    value=g.madd(gain,local,0.,-657,733)
    tone=g.add('VectorMath',-350,640,'Overspray and edge contact')
    tone.operation='SCALE'
    tone.inputs[0].default_value=mat.diffuse_color[:3]
    g.connect(value,tone.inputs['Scale'])
    g.connect(g.residue(tone.outputs[0],flow,'51463D' if carbon else '463A31'),
              p.inputs['Base Color'])
    stock=p.inputs['Roughness'].links[0].from_socket
    g.connect(g.madd(rough,1.,stock,-315,335),p.inputs['Roughness'])
    return mat


def sheet(k,m,obj):
    """Corrugations finish beneath the two bands. No end faces exposed.
    RING closes the inner wall. The original roll sectors stay on 28 pitches.
    """
    rng=random.Random(SEED+193)
    per=b.FLUTES//BAND_PIECES
    # Keep all 224 original crowns and the angular paint boundaries.
    profile=[[(x,y,0.,1.) for x,y in FLUTE_SECTION] for _ in range(b.FLUTES)]
    for fl in range(per//2-1,b.FLUTES,per):
        profile[fl].extend((x,0.,extra,shade) for x,extra,shade in LAP)
    n=sum(map(len,profile))
    lo,hi=b.LIPS_Z[0]+b.BAND_H/2,b.LIPS_Z[1]-b.BAND_H/2
    # station, fraction of full draw, dirt retention at the toe
    cuts=[
        (lo-.021,.20,.42),(lo,.53,.36),(lo+.025,.88,.18),(lo+.105,1.,.064),
        (lo+.247,1.,.022),(b.MOTOR_Z-.78,1.,0.),(b.MOTOR_Z-.41,1.,0.),(b.MOTOR_Z+.34,1.,0.),
        (b.MOTOR_Z+.81,1.,0.),(b.MOTOR_Z+1.02,1.,0.),(b.RING_MID+.96,1.,0.),
        (hi-.122,1.,.024),(hi-.025,.88,.137),(hi,.53,.36),(hi+.021,.20,.41),
    ]
    draw=[rng.uniform(-.00042,.00008) for _ in range(b.FLUTES)]
    shade=[rng.uniform(-.044,.042) for _ in range(b.FLUTES)]
    panel=[rng.uniform(-.078,.098) for _ in range(BAND_PIECES)]
    # Slightly different curl from die to die. Keep the centre, pitch,
    # full-depth datum and footprint of each roll fixed.
    tool=random.Random(SEED+229)
    roll=[tool.uniform(-.007,.007) for _ in range(b.FLUTES)]
    # Two close pairs of handling marks and two near the opposite shoes.
    # Axial centre, runout and flattening on a ridge, in metres.
    flats={38:(45.76,.91,.0022),39:(45.64,.82,.0036),
           48:(44.27,.68,.0031),49:(44.19,.83,.0016),
           109:(44.58,.75,.0024),172:(43.93,.72,.0032)}
    ring_marks,glaze,trace,v,f,idx=[],[],[],[],[],[]
    for row,(z,amount,dirt) in enumerate(cuts):
        for fl in range(b.FLUTES):
            black=(fl//(b.FLUTES//8))%2==0
            # Different open time on two adjacent spray passes.
            shift=(.087 if PANEL_SHIFT[0][0]<=fl<PANEL_SHIFT[0][1] else
                   -.076 if PANEL_SHIFT[1][0]<=fl<PANEL_SHIFT[1][1] else 0.)
            shift+=panel[((fl+per//2)//per)%BAND_PIECES]*(1. if black else .32)
            h=(b.FLUTE_D+draw[fl]+rng.uniform(-.00018,.00018))*amount
            # A few pressings have a shallow draw near a shoe or a lifting
            # point. Never displace the root or the masking line itself.
            pull=0.
            if fl in (49,58,73,126,171,199,214):
                pull=max(0.,1.-abs(z-b.MOTOR_Z-(fl%4)*.89)*1.31)
                h-=.0022*pull
            # Trapped dirt and paint loss on the low shoulder of the lap.
            lap=(fl+per//2)%per
            joint=.175 if lap==per-1 else (.059 if lap==0 else 0.)
            flat=0.
            if fl in flats:
                at,length,loss=flats[fl]
                flat=max(0.,1.-((z-at)/length)**2)
                h-=loss*flat
            for x,y,lip,edge in profile[fl]:
                neck=roll[fl]*(1.-2.*x/.45)+.024*flat
                az=(fl+x+(.017*pull+neck)*y)*tau/b.FLUTES
                r=b.SKIN_R+h*y+.0013*(1.-amount)+lip*amount
                v.append((r*cos(az),r*sin(az),z))
                # A small variation in how much enamel reached the last rib
                # under the mask. Avoid a white outline on the roll marks.
                mist=0.
                if fl in MIST:
                    mist=(.12+.56*y)*rng.uniform(.5,1.3)
                    if black:
                        mist*=-2.8
                    else:
                        mist*=.31
                underfoot=min((fl+x)%MOTOR_PITCH,-(fl+x)%MOTOR_PITCH)
                toe=max(0.,1.-underfoot/2.85) if abs(z-b.MOTOR_Z)<.96 else 0.
                pigment=(1.47+.46*y-2.4*shift if black else 1.02-.904*shift)
                drag=flat*y*y
                held=joint*(.93-.37*y)+.55*drag
                ring_marks.append((pigment+1.55*shade[fl]-.089*(1.-y)-mist)*edge*
                                  (1.-dirt-.39*toe)*(1.-held))
                glaze.append(.043*(1.-y)+.22*dirt+shift+.084*toe+.42*held)
                trace.append(discharge(az,z)*(1.-.22*y))
                if row:
                    i=len(v)-1
                    c=row*n+(i+1)%n
                    f.append((i-n,c-n,c,i))
                    idx.append(0 if black else 1)
    # Bury the terminal edges in the strakes. RING is the actual inside
    # of this assembly. A second 1 mm backing immediately under these
    # faces makes dark interference marks in the 90 km tracking lenses.
    me=k._geo('Split skirt',v,f,panel_paint(m['Roll'],True),True)
    me.materials.append(panel_paint(m['Enamel']))
    me.polygons.foreach_set('material_index',idx)
    _field(me,'Value',ring_marks)
    _field(me,'Dull',glaze)
    _field(me,'Trace',trace)
    reshape(obj,me)


def exposure(g):
    """Cumulative exposure during the four-second solid burn, on the shared
    clock. Before ignition the hardware still has its assembly finish.
    """
    hot = g.add('Value',-1400,710,'Exhaust exposure').outputs[0]
    started, spent = b.ULLAGE, b.ULLAGE_OUT
    keys = ((started,0.), (started+.36,.30), (started+1.02,.64), (spent,1.))
    if b.T(b.N+1)<started or b.T0>spent:
        hot.default_value = float(b.T0>spent)
    else:
        for t, level in keys:
            hot.default_value=level
            hot.keyframe_insert('default_value',frame=b.frame_at(t))
    return hot


def collar_paint(k, i, hue, intensity):
    """A baked-on deposit at the discharge end, thinner towards the neck."""
    mat = k.mat('Heated steel '+str(i),hue,.67,.45)
    g = Surface(mat)
    hot=exposure(g)
    offset=g.add('VectorMath',-1500,360)
    offset.operation='ADD'
    g.connect(g.object,offset.inputs[0])
    offset.inputs[1].default_value=(.263*i,.713*i,1.579*i)
    ash=g.noise(13,3.4,-1300,310,'Boundary of deposit',offset.outputs[0])
    pitting=g.noise(78,2.6,-1300,-60,'Fired finish',offset.outputs[0])
    base=g.madd(ash,.46,-.30,-1090,260)
    mottling=g.madd(pitting,.38,base,-910,275)
    z=g.add('SeparateXYZ',-1100,-360,'Nozzle axis')
    g.connect(g.object,z.inputs[0])
    # Z is negative here. Measure forward from the exit, leaving a band
    # of oxidised steel visible between the carbon lip and the throat.
    soot=g.madd(z.outputs['Z'],-5.6,5.6*EXIT_T+1.09,-864,-254)
    soot.node.use_clamp=True
    dose=g.madd(soot,.49,intensity-.11,-776,161)
    level=g.madd(hot,dose,mottling,-735,435)
    rgb=g.ramp(level,[(0,'AAA99E'),(.24,'928F85'),(.45,'7A736B'),(.57,hue),
                     (.71,'403D3A'),(.80,'312E2D'),(1,'221F1C')],-450,535,'Heat tint')
    p = g.bsdf.inputs
    g.connect(rgb,p['Base Color'])
    g.connect(g.madd(level,.30,.31,-335,265),p['Roughness'])
    g.connect(g.madd(level,-.58,.73,-335,85),p['Metallic'])
    g.bump(pitting,.00027,.22,-345,-180)
    return mat


def saddle_paint(k, i, side):
    """Light chafing on a shoe where the torque tool touched the finish.
    Local dimensions in metres. This material goes on just three shoes.
    """
    mat=k.mat('Shoe rub '+str(i),'B1AFA3',.24,.48)
    g=Surface(mat)
    offset=g.add('VectorMath',-1390,710)
    offset.operation='SUBTRACT'
    g.connect(g.object,offset.inputs[0])
    offset.inputs[1].default_value=(.013,side*(.034+.004*i),(-.10,.129,0.,.067)[i])
    axis=g.add('VectorMath',-1190,740)
    axis.operation='MULTIPLY'
    g.connect(offset.outputs[0],axis.inputs[0])
    axis.inputs[1].default_value=(45.,42.,9.)
    distance=g.add('VectorMath',-990,720)
    distance.operation='LENGTH'
    g.connect(axis.outputs[0],distance.inputs[0])
    n=g.noise(137.,3.,-1280,160,'Dragged over edge')
    mask=g.madd(n,1.09,.58,-835,365)
    wear=g.madd(distance.outputs['Value'],-.95,mask,-630,550)
    wear.node.use_clamp=True
    colour=g.ramp(wear,[(0,'B1AFA3'),(.19,'A7A599'),(.33,'766C5C'),(.38,'574D3D'),
                      (.59,'868583'),(.96,'BBBAB1')],-405,515,'Exposed metal')
    g.connect(colour,g.bsdf.inputs['Base Color'])
    polish=g.madd(wear,-.22,.48,-480,145)
    polish.node.use_clamp=True
    g.connect(polish,g.bsdf.inputs['Roughness'])
    g.bump(n,.0001,.26,-370,-110)
    return mat


def case_paint(k, i):
    """Different matte batches on two cases. The exposed gasket imprints
    are confined to the warm side of three clamp stations.
    """
    hue,rough=DULL_CASES.get(i,(s.PORCELAIN,.39))
    mat=k.mat('Motor enamel '+str(i),hue,.12,rough)
    g=Surface(mat)
    pressure=g.attr('Imprint',-1160,700)
    stain=g.attr('Discharge',-1170,930)
    marks=g.noise(6.5,3.3,-1350,350,'Paint drags')
    orange=g.noise(79,3.,-1350,-30,'Enamel stipple')
    glaze=g.madd(marks,.62,-.225,-1070,360)
    glaze=g.madd(orange,.27,glaze,-880,305)
    oxide=g.madd(exposure(g),stain,glaze,-915,601)
    weight=g.madd(pressure,.79,oxide,-680,425)
    panel=g.ramp(weight,[(0,hue),(.19,hue),(.36,'A6A399'),(.45,'938C7D'),
                        (.59,'786751'),(.75,'4F443B'),(.96,'332F2B')],-455,525,
                 'Clamp transfer and scorched aft end')
    g.connect(panel,g.bsdf.inputs['Base Color'])
    g.connect(g.madd(weight,.23,rough-.06,-307,202),g.bsdf.inputs['Roughness'])
    g.bump(orange,.00015,.22,-350,-85)
    return mat


def cases(k, m, i, parts):
    paint = case_paint(k,i)
    r = CASE_R
    rows = [
        (-.990,.086,1,False),(-.975,.126,0,True),(-.958,.144,0,True),
        (-.929,.156,0,True),(-.900,r,0,True),(-.879,r,1,False),
        (-.876,r+.002,1,True),(-.86,r+.002,0,False),(-.857,r,0,True),
        (-.783,r,0,True),(-.772,r,0,True),(-.757,r,0,True),(-.727,r,0,True),
        (-.674,r,0,True),(-.584,r,0,True),(.606,r,0,True),
        (.671,r,0,True),(.719,r,0,True),(.737,r,0,True),(.751,r,0,True),
        (.830,r,0,True),(.851,r,0,True),(.867,r,0,True),
        (.877,r-.001,1,False),(.891,r-.003,1,False),
    ]
    me=k.turn('Case',rows,[paint,m['Dull alloy']],caps=True)
    rng=random.Random(SEED+i)
    impressions,staining=[],[]
    for z,*_ in rows:
        for a in range(N_CASE):
            stain=0.
            for j,t in enumerate(CLAMPS):
                dist=max(0.,abs(z-t)-.042)
                stain+=.35*math.exp(-dist/.015)
                if (i,j) in STAINED:
                    angle=a*tau/N_CASE-(-.83,.45,-.59)[i]
                    local=(.5+.5*cos(angle))**4
                    stain+=local*rng.uniform(.49,.96)*math.exp(-dist/(.107+.016*i))
            impressions.append(stain)
            # Discolour the shoulder behind the retaining band. A short
            # skirt of material on the case catches the returning heat.
            heat=max(0.,min(1.,(-z-.584)/.318))
            staining.append(heat*(.69+.10*cos(a*tau/N_CASE-i*.7))*
                            rng.uniform(.82,1.14))
    _field(me,'Imprint',impressions)
    _field(me,'Discharge',staining)
    reshape(parts['Motor'],me)


def wrap(k,m,motor,i):
    """A single lapped insulating jacket between clamps. The thin overlap,
    tucked under the retaining straps, gives the grazing light a broken edge.
    """
    name='Jacket overlap'
    if name not in k.cache:
        # Tangential distance and height of each fold, finish on next strip.
        section=[(-.021,-.002,0),(-.021,.0007,1),(-.017,.002,0),
                 (.004,.002,0),(.006,.004,0),(.009,.004,1),(.014,.0016,1),
                 (.018,-.002,1)]
        v,f,idx=[],[],[]
        rng=random.Random(SEED+513)
        n=len(section)
        for row in range(19):
            z=-.80+row*1.573/18
            hand=rng.uniform(-.0017,.0017)
            for q,(d,h,material) in enumerate(section):
                angle=(d+hand)/CASE_R
                radius=CASE_R+h
                v.append((radius*cos(angle),radius*sin(angle),z))
                if row:
                    a=row*n+q
                    c=row*n+(q+1)%n
                    f.append((a-n,c-n,c,a))
                    idx.append(material)
        f.extend((tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))))
        idx.extend((1,1))
        me=k._geo(name,v,f,m['Case tape'],False)
        me.materials.append(m['Lap edge'])
        me.polygons.foreach_set('material_index',idx)
        k.cache[name]=me
    k._obj(name,k.cache[name],(0,0,0),(0,0,WRAP_A[i]),motor)
    # One binding turn secures the lap on the hot half of the jacket.
    # Run it up and over the fold without interrupting the clamps.
    name='Jacket binding'
    if name not in k.cache:
        v,f,idx=[],[],[]
        section=[(-.036,-.001,0),(-.035,.002,1),(-.030,.003,0),
                 (.029,.003,0),(.032,.002,1),(.033,-.001,1)]
        n=len(section)
        angles=sorted([a*tau/N_CASE-pi for a in range(N_CASE)]+[-.161,-.12,.053,.108])
        for j,a in enumerate(angles):
            rise=.0038*min(1.,max(0.,(.20-abs(a+.025))/.088))
            for h,(z,dr,slot) in enumerate(section):
                r=CASE_R+rise+dr
                v.append((r*cos(a),r*sin(a),z+.005*sin(a)))
                p=j*n+h
                q=j*n+(h+1)%n
                f.append((p,(p+n)%(n*len(angles)),(q+n)%(n*len(angles)),q))
                idx.append(slot)
        me=k._geo(name,v,f,m['Binding'],True)
        me.materials.append(m['Lap edge'])
        me.polygons.foreach_set('material_index',idx)
        k.cache[name]=me
    k._obj(name,k.cache[name],(0,0,(-.365,-.410,-.328,-.396)[i]),(0,0,WRAP_A[i]),motor)


def caps(k, m, motor, parts):
    # Shallow domed closure, lock ring, concentric boss, capped igniter socket.
    r = CASE_R
    rows = [
        (.885,r-.002,1,False),(.891,r+.001,1,True),(.906,r+.001,1,False),
        (.908,r-.004,2,True),(.915,r-.004,0,True),(.935,.149,0,True),
        (.961,.133,0,True),(.980,.109,0,True),(.987,.095,0,True),
        (.990,.090,2,False),(.991,.078,2,True),(.996,.077,1,True),
        (.999,.074,4,False),(.999,.046,2,False),(1.002,.043,1,True),
        (1.010,.042,1,False),(1.010,.034,2,True),(1.019,.034,2,False),
        (1.021,.029,3,True),(CAP_T-.005,.029,1,False),(CAP_T,.024,2,False),
    ]
    reshape(parts['Cap'],k.turn('Closure',rows,
            [m['Igniter'],m['Zinc'],m['Potting'],m['Grip'],m['Boot']],caps=True))
    # The igniter boss is accessible between the retaining screws. Low heads
    # and the bent lead stay within the nominal 89-inch assembly length.
    for j in range(CAP_NUTS):
        a=tau*(j+.5)/CAP_NUTS
        x,y=.059*cos(a),.059*sin(a)
        k.cyl('Boss seat',(x,y,1.000),.013,.003,m['Pad'],motor,n=12)
        k.cyl('Closure screw',(x,y,1.005),.010,.009,m['Buff'],motor,
              rot=(0,0,a+.26),n=6,bevel=.0012)


def exits(k, m, i, parts):
    # The socket is hollow to the throat. Centre of the lip meets the
    # BURST source exactly, including the rounding of its metre stations.
    u = EXIT_T
    rows = [
        (u,.167,0,True),(u+.002,.171,0,True),(u+.006,.173,0,True),
        (u+.022,.173,1,False),(u+.026,.165,0,True),
        (-1.112,.108,0,True),(-1.065,.084,0,True),
        (-1.044,.078,1,False),(-1.040,.088,1,True),
        (-1.012,.088,1,False),(-1.010,.104,1,True),
        (-.988,.104,1,False),(-.975,.112,1,False),
        (-.975,.048,2,True),(-1.031,.048,2,True),
        (-1.054,.051,2,True),(-1.094,.071,2,True),
        (u+.012,.148,2,True),(u+.004,.150,2,False),(u,.152,0,False),
    ]
    reshape(parts['Exit'],k.turn('Divergent',rows,[m['Collar '+str(i)],m['Seat'],m['Carbon liner']],loop=True),(EXIT_X,0,0))
    throat = [(-1.009,.051,0,True),(-1.000,.051,0,False)]
    reshape(parts['ExitBlack'],k.turn('Throat plug',throat,[m['Carbon liner']],24,caps=True),(EXIT_X,0,0))


def clamps(k, m, motor, i, straps):
    r = STRAPS_R
    for j, a in enumerate(CLAMPS):
        paint = m['New strap'] if (i,j)==WARM_CLAMP else m['Strap alloy']
        rows = [
            (-.042,.158,1,False),(-.042,r-.011,1,True),(-.035,r-.010,0,False),
            (-.035,r-.003,0,True),(-.032,r,0,True),(.032,r,0,True),
            (.035,r-.003,0,False),(.035,r-.010,1,True),
            (.042,r-.011,1,False),(.042,.158,1,False)
        ]
        reshape(straps[j],k.turn('Band clamp',rows,[paint,m['Pad']],loop=True),(0,0,a))
        # Radiused bolt ears at the strap split. The two washers are captured.
        lug=[(.167,a-.032),(.194,a-.025)]
        for step in range(1,9):
            theta=-pi/2+step*pi/8
            lug.append((.194+.023*cos(theta),a+.025*sin(theta)))
        lug.append((.167,a+.032))
        for side in (-1,1):
            ear=m['Cast lug'] if j else m['Aft lug']
            extrusion(k,'Strap ear',motor,lug,.0185*side,.026,ear,.002)
            k.cyl('Pin washer',(.194,.0325*side,a),.017,.004,m['Pad'],motor,(pi/2,0,0),n=14)
            k.cyl('Pin hex',(.194,.0405*side,a),.014,.014,m['Zinc'],motor,(pi/2,0,0),n=6,bevel=.001)
        k.cyl('Clamp pin',(.194,0,a),.0075,.106,m['Grip'],motor,(pi/2,0,0),n=12)


def extrusion(k,name,parent,profile,y,width,paint,radius):
    """A closed, chamfered web from an X,Z outline."""
    key=name,tuple(profile),width,paint
    if key not in k.cache:
        n=len(profile)
        v=[(x,h,z) for h in (-.5*width,.5*width) for x,z in profile]
        f=[tuple(range(n)),tuple(reversed(range(n,n*2)))]
        for p in range(n):
            q=(p+1)%n
            f.append((q,p,p+n,q+n))
        k.cache[key]=k._geo(name,v,f,paint,False)
    return k._bevel(k._obj(name,k.cache[key],(0,y,0),(0,0,0),parent),radius)


def bearing(k,m,motor,u):
    """Cast half-shoe bearing on the inside of each retaining band."""
    name='Saddle liner'
    if name not in k.cache:
        v,f=[],[]
        n=BRACKET_SIDES
        for j in range(n+1):
            a=pi+radians(111.)*(j/n-.5)
            for rad,t in ((.176,-.03),(.196,-.03),(.196,.03),(.176,.03)):
                v.append((rad*cos(a),rad*sin(a),t))
            if j:
                for i in range(4):
                    a=j*4+i
                    c=j*4+(i+1)%4
                    f.append((a-4,a,c,c-4))
        f.extend(((0,1,2,3),tuple(reversed(range(4*n,4*n+4)))))
        k.cache[name]=k._geo(name,v,f,m['Dull alloy'],False)
    k._bevel(k._obj(name,k.cache[name],(0,0,u),(0,0,0),motor),.002)


def bedding(k,m,p):
    """The fairing plate bears on the drawn crowns. A bed of dark compound
    fills the flats below, showing just beyond the ends of the plate.
    """
    name='Bedding'
    if name not in k.cache:
        half=.178
        v,f=[],[]
        n=10
        for t in range(n+1):
            y=half*(2*t/n-1.)
            x=math.sqrt((b.SKIN_R-.0004)**2-y*y)
            for u,w in ((x,-.958), (x+.015,-.958),(x+.020,-.954),
                        (x+.020,.955),(x+.014,.961),(x,.961)):
                v.append((u,y,w))
            if t:
                for j in range(6):
                    a=t*6+j
                    c=t*6+(j+1)%6
                    f.append((c-6,a-6,a,c))
        f.extend((tuple(range(6)),tuple(reversed(range(n*6,n*6+6)))))
        k.cache[name]=k._geo(name,v,f,m['Insulator'],False)
    k._obj(name,k.cache[name],(0,0,b.MOTOR_Z),(0,0,0),p)


def saddles(k, m, motor, saddle, i):
    """Tapered pressed bed following the motor cant. A pair of wide feet
    carries each end. Aft gussets sweep up to the trunnions under the band.
    """
    a = b.MOTOR_A[i]
    p = k.empty('Bed',rot=(0,0,a),parent=k.datum)
    xr = b.SKIN_R + b.FLUTE_D
    cx = xr+.007
    # Local heights with respect to MOTOR_Z. Bed clear of both joint bands.
    profile=[(.0,-.919),(.064,-.919),(.274,-.879),(.286,-.839),
             (.269,-.73),(.023,.658),(.014,.733),(.0,.756)]
    v=[(x,y,z) for y in (-.096,.096) for x,z in profile]
    n=len(profile)
    f=[tuple(range(n)),tuple(reversed(range(n,n*2)))]
    for h in range(n):
        l=(h+1)%n
        f.append((l,h,h+n,l+n))
    if 'Body' not in k.cache:
        k.cache['Body']=k._geo('Saddle web',v,f,m['Seat enamel'],False)
    reshape(saddle,k.cache['Body'],(cx*cos(a),cx*sin(a),b.MOTOR_Z))
    k._bevel(saddle,.009)
    bedding(k,m,p)
    plate=k.box('Doubler',(xr+.002,0,b.MOTOR_Z),(.024,.363,1.897),m['Jacket'],p,bevel=.005)
    # Cut end, bare under the paint and darker in the narrow saddle gap.
    if len(plate.data.materials)==1:
        plate.data.materials.append(m['Grip'])
        plate.data.polygons[1].material_index=1
    for side in (-1,1):
        # Short folded flanges along the otherwise unbraced middle of the
        # plate. The saddle buries the inner end of each one.
        k.box('Saddle flange',(xr+.018,side*.107,b.MOTOR_Z-.041),
              (.014,.069,1.23),m['Dull alloy'],p,bevel=.004)
        for t in (-.56,.45):
            k.cyl('Flange seat',(xr+.026,side*.120,b.MOTOR_Z+t),.019,.005,
                  m['Seat'],p,(0,pi/2,0),n=12)
            k.cyl('Flange screw',(xr+.031,side*.120,b.MOTOR_Z+t),.014,.008,
                  m['Zinc'],p,(0,pi/2,0),n=8,bevel=.001)
    for j,u in enumerate(CLAMPS):
        bearing(k,m,motor,u)
        z = b.MOTOR_Z + u*cos(CANT)
        x = b.MOTOR_R - u*sin(CANT)
        root=xr+.024
        end=x-.122*cos(CANT)
        h=z-.122*sin(CANT)
        mid=root+(end-root)*.71
        section=[(root,z-.138),(mid,h-.073),(end,h-.026),(end,h+.026),
                 (mid,h+.062),(root,z+.128)]
        for side in (-1,1):
            k.box('Shoe seat',(xr-.0075,.198*side,z-.005),(.043,.132,.307),m['Pad'],p,bevel=.009)
            finish=m['Seat enamel']
            if (i,side) in RUBBED and j==i%2:
                finish=saddle_paint(k,i,side)
            k.box('Shoe',(xr+.020,.194*side,z-.005),(.032,.122,.292),finish,p,bevel=.007)
            extrusion(k,'Clevis',p,section,.137*side,.036,m['Seat enamel'],.005)
            k.cyl('Cross bolt',(end-.021,side*.156,h),.019,.013,m['Dull alloy'],p,(pi/2,0,0),n=12,bevel=.002)
            k.cyl('Cross bolt head',(end-.021,side*.166,h),.014,.010,m['Zinc'],p,(pi/2,0,0),n=6,bevel=.0015)
            for d in (-.092,.082):
                k.cyl('Foot washer',(xr+.037,.215*side,z+d),.023,.005,m['Pad'],p,(0,pi/2,0),n=16,bevel=.001)
                k.cyl('Foot nut',(xr+.046,.215*side,z+d),.017,.017,m['Zinc'],p,
                      (0,pi/2,0),n=6,bevel=.0016)
    return p


def lead(k,m,motor,control):
    # Parallel-transport the cross section around the formed elbow.
    # One linked mesh, with both ends closed inside their compression nuts.
    name='Captive lead'
    if name not in k.cache:
        start,c1,c2,end=control
        v,f=[],[]
        last=None
        n=LEAD_SIDES
        for j in range(LEAD_STEPS+1):
            u=j/LEAD_STEPS
            a=1.-u
            p=start*a**3+c1*(3*u*a*a)+c2*(3*u*u*a)+end*u**3
            tangent=((c1-start)*a*a+(c2-c1)*2.*a*u+(end-c2)*u*u).normalized()
            if last is None:
                x=tangent.orthogonal().normalized()
            else:
                x=last.rotation_difference(tangent)@x
            y=tangent.cross(x).normalized()
            last=tangent
            for h in range(n):
                theta=h*tau/n
                v.append(tuple(p+(x*cos(theta)+y*sin(theta))*LEAD_R))
                if j:
                    i=j*n+h
                    c=j*n+(h+1)%n
                    f.append((i-n,c-n,c,i))
        f.extend((tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))))
        me=k._geo(name,v,f,m['Braid'],True)
        me.polygons[-1].use_smooth=me.polygons[-2].use_smooth=False
        k.cache[name]=me
    k._obj(name,k.cache[name],(0,0,0),(0,0,0),motor)


def terminations(k,m,bed,motor):
    """Preformed firing lead, tight to the closure. Captive at both ends."""
    z = b.MOTOR_Z+.941
    xr=b.SKIN_R+b.FLUTE_D
    y=.199
    k.box('Conduit lug',(xr+.030,y,z),(.058,.120,.091),m['Grip'],bed,bevel=.007)
    # The two captured screw heads are visible from the fixed aft bracket.
    for side in (-1,1):
        k.cyl('Gland washer',(xr+.030,y+.036*side,z+.046),
              .016,.003,m['Pad'],bed,n=12)
        k.cyl('Gland head',(xr+.030,y+.036*side,z+.051),
              .011,.009,m['Zinc'],bed,n=6,bevel=.001)
    k.cyl('Line seat',(xr+.061,y,z),.036,.009,m['Pad'],bed,(0,pi/2,0),n=24,bevel=.002)
    k.cyl('Firing line gland',(xr+.074,y,z),.030,.022,m['Zinc'],bed,(0,pi/2,0),n=8,bevel=.002)
    k.cyl('Insulated end',(xr+.094,y,z),.021,.024,m['Boot'],bed,(0,pi/2,0),n=16,bevel=.002)
    t=CAP_T-.016
    k.cyl('Flats on cap',(0,.037,t),.016,.032,m['Dull alloy'],motor,(pi/2,0,0),n=6,bevel=.001)
    k.cyl('Compression nut',(0,.055,t),.014,.023,m['Boot'],motor,(pi/2,0,0),n=12,bevel=.001)
    dx=xr+.102-b.MOTOR_R
    dz=z-b.MOTOR_Z
    end=Vector((dx*cos(CANT)+dz*sin(CANT),y,-dx*sin(CANT)+dz*cos(CANT)))
    start=Vector((0,.060,t))
    c1=Vector((0,.134,t))
    c2=end+Vector((.069,0,.069*math.tan(CANT)))
    lead(k,m,motor,(start,c1,c2,end))


def motors(k,m,allparts):
    units = [o for o in allparts if o.name.startswith('SHELL_Ullage')]
    beds = [o for o in allparts if o.name.startswith('SHELL_Saddle')]
    for i, a in enumerate(b.MOTOR_A):
        d = Vector((cos(a),sin(a),0))
        p = max(units,key=lambda ob: ob.location.dot(d))
        saddle = max(beds,key=lambda ob: ob.location.dot(d))
        parts = {o.name[6:].split('.')[0]:o for o in p.children}
        straps = sorted((o for o in p.children if o.name.startswith('SHELL_Clamp')),key=lambda o:o.location.z)
        cases(k,m,i,parts)
        wrap(k,m,p,i)
        caps(k,m,p,parts)
        exits(k,m,i,parts)
        clamps(k,m,p,i,straps)
        bed = saddles(k,m,p,saddle,i)
        terminations(k,m,bed,p)


def build():
    k = Shop()
    owned = b.owned('SHELL')
    m = finishes(k)

    def by_z(name):
        return sorted((o for o in owned if o.name.startswith('SHELL_'+name)),
                      key=lambda ob:ob.data.vertices[0].co.z)

    sheet(k,m,by_z('Split skirt')[0])
    fasteners(k,m,by_z('Studs'))
    bands(k,m,by_z('Strake'))
    motors(k,m,owned)
