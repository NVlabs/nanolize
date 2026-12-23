"""E. Fixed thumb turn on Columbia's side hatch.

Work in mm about the factory Thumb turn pivot. In the bearing sections d
increases towards the cabin, along -Y. All construction is static.
The lathe and marks live under Thumb turn. The grip mesh itself uses
factory Keeper axes, with hairlines in its rolled surface coordinates.
Set PRINT_WEIGHT to zero for a version without the supplied opacity map.
"""
from math import cos, sin, pi, tau, sqrt, hypot, exp, atan2
import random
import bpy
from mathutils import Vector
import assets
import base
import shared

SEED = 19690716
MM = .001
REV = 240
FLANGE_CLEARANCE = .55
WITNESS_WIDTH = 4.30
WITNESS_LENGTH = 18.0

# Table lengths control counts. Arc entries give radius, start/end
# angles in radians and width. Hairlines also give the x and crown height
# of the apex, measured in the grip's own frame.
# Seven long sweeps in the original footprint plus short interrupted
# slivers of primer on either side of the track. All end short of the rim.
SWEEP_LINES = (
    (33.73,.49,1.03,.145),(34.26,.30,.914,.143),(36.8,.31,1.208,.312),
    (37.18,.67,1.137,.239),(37.82,.268,1.318,.376),
    (38.1,.77,1.294,.172),(39.34,.813,1.205,.168),
    (34.01,.668,.878,.142),(35.37,.728,1.201,.235),
    (35.74,.522,.981,.122),(36.13,.238,1.164,.406),
    (36.44,.262,.711,.192),(37.41,.826,1.38,.227),
    (38.61,.452,1.067,.42),(39.03,.898,1.313,.146),
    (39.84,1.054,1.294,.144),(34.93,.42,.923,.167),
    (35.005,1.092,1.207,.244),(38.73,1.135,1.319,.32),
    (36.448,.816,1.154,.173))
PRESS_MARKS = ((20.12,.865,1.28,1.97),(19.835,1.342,1.869,1.63))
HAIRLINES = ((-12.74,8.96,26,1.444,1.85,.165),(-10.75,7.4,18.2,1.456,1.825,.152),
             (-11.86,8.36,22.8,1.56,1.82,.106))
PRINT_SCALE = 116.0
PRINT_WEIGHT = .35
FLAT_ANGLES = (2.02,2.02+pi)
COLLAR_STEPS = 704
PIN_STEPS = 168
BURRS = ((1.32,.188),(3.714,.132))
DOOR = (base.TURN_POS[1] - base.DOOR_Y) / MM
CENTRE = (base.TURN_POS[1] - base.TURN_CENTER[1]) / MM
BACK = CENTRE - base.TURN_SIZE[1] / (2 * MM)
FRONT = CENTRE + base.TURN_SIZE[1] / (2 * MM)


HALF = tuple(q/(2*MM) for q in base.TURN_SIZE)
N_LONG, N_SHORT, N_CORNER, N_ROLL = 172,32,16,20
N_STRIPE = 28,152
ROLL = 2.94
# Blows on the rounded margins, specified on the front projection. The
# widths in the two directions differ where the edge was struck obliquely.
# These shape the existing metal, including the normal of the rolled edge.
EDGE_NICKS = (
    (-37.7,7.95,.76,.39,.093),(-35.3,9.46,1.29,.46,.145),
    (-33.6,9.16,.57,.26,.077),(-29.25,8.08,.7,.42,.063),
    (-25.5,9.69,.49,.366,.08),(-20.36,8.64,1.17,.35,.069),
    (-38.32,2.46,.42,1.12,.17),(-38.76,.64,.24,.65,.076),
    (-37.06,-8.42,.85,.81,.145),(-20.7,-9.02,1.13,.37,.073),
    (12.44,9.16,.75,.35,.089),(30.63,8.88,1.61,.56,.13),
    (32.48,8.57,.46,.31,.065),(37.13,8.97,.75,.53,.102),
    (38.15,4.94,.44,1.08,.137),(38.72,-6.14,.34,.62,.088),
    (34.16,-8.99,1.04,.42,.119))



def smooth(a,b,x):
    t = min(1,max(0,(x-a)/(b-a)))
    return t*t*(3-2*t)


def soft_min(a,b,blend):
    return min(a,b) - max(0.,blend-abs(a-b))**2/(4*blend)


class Finish:
    """Small node vocabulary for the four manufactured finishes below.
    Noise scales use object coordinates in metres, including the grip's
    rotated local axes. The only map is packed during construction.
    """
    def __init__(self, mat):
        self.mat = mat
        self.nt = mat.node_tree
        self.bs = self.nt.nodes['Principled BSDF']
        self.obj = self.new('TexCoord').outputs['Object']

    def new(self, kind, label=''):
        n = self.nt.nodes.new('ShaderNode'+kind)
        if label:
            n.label = label
        return n

    def feed(self, socket, val):
        if isinstance(val,bpy.types.NodeSocket):
            self.nt.links.new(val,socket)
        else:
            socket.default_value=val

    def bind(self, name, val):
        self.feed(self.bs.inputs[name],val)

    def value(self, name):
        a=self.new('Attribute',name)
        a.attribute_name='TURN_'+name
        return a.outputs['Fac']

    def scaled(self, scale, source=None):
        n=self.new('VectorMath')
        n.operation='MULTIPLY'
        self.feed(n.inputs[0],self.obj if source is None else source)
        self.feed(n.inputs[1],scale)
        return n.outputs[0]

    def noise(self, scale, detail=2.5, vector=None, label=''):
        n=self.new('TexNoise',label)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.59
        self.feed(n.inputs['Vector'], self.obj if vector is None else vector)
        return n.outputs['Fac']

    def calc(self, op, a, b, c=None):
        n=self.new('Math')
        n.operation=op
        for i,val in enumerate((a,b,c)):
            if val is not None:
                self.feed(n.inputs[i],val)
        return n.outputs[0]

    def mul(self, *args):
        val=args[0]
        for b in args[1:]: val=self.calc('MULTIPLY',val,b)
        return val

    def plus(self,*args):
        val=args[0]
        for b in args[1:]: val=self.calc('ADD',val,b)
        return val

    def remap(self, a, lo, hi, x=0., y=1., label=''):
        n=self.new('MapRange',label)
        n.clamp=True
        for i,val in enumerate((a,lo,hi,x,y)):
            self.feed(n.inputs[i],val)
        return n.outputs['Result']

    def tint(self, fac, left, right, label=''):
        n=self.new('MixRGB',label)
        for i,val in enumerate((fac,left,right)):
            self.feed(n.inputs[i],shared._rgba(val) if isinstance(val,str) else val)
        return n.outputs[0]

    def bump(self, height, microns, amount, prev=None):
        n=self.new('Bump')
        n.invert=microns<0
        n.inputs['Distance'].default_value=abs(microns)*1e-6
        self.feed(n.inputs['Strength'],amount)
        self.feed(n.inputs['Height'],height)
        if prev is not None: self.feed(n.inputs['Normal'],prev)
        return n.outputs['Normal']

    def done(self):
        # Spread by dependency so a later shader pass can inspect the graph.
        cols={}
        def walk(n,depth):
            if n in cols and cols[n]>=depth: return
            cols[n]=depth
            for sock in n.inputs:
                for l in sock.links:
                    walk(l.from_node,depth+1)
        walk(self.nt.nodes.get('Material Output'),0)
        y={}
        for node,level in cols.items():
            node.location=((1-level)*254, y.get(level,400))
            y[level]=node.location.y-(620 if node.type in {'TEX_NOISE','TEX_COORD'} else 388)
        return self.mat


class Turn:
    def __init__(self):
        col = base.group('TURN')
        root = base.insert('TURN', col)
        self.pivot = next(o for o in root.children if o.name == 'TURN_Port.Thumb turn')
        self.pivot.location = base.TURN_POS
        parts = {o.name:o for o in self.pivot.children}
        self.bar = parts['TURN_Port.Keeper']
        self.mark = parts['TURN_Port.Witness']
        self.kit = shared._Kit('TURN_Port')
        self.kit.collection = col
        self.rng = random.Random(SEED)
        for ob in list(self.pivot.children):
            if ob not in (self.mark, self.bar):
                data = ob.data
                bpy.data.objects.remove(ob, do_unlink=True)
                if data.users == 0:
                    (bpy.data.curves if isinstance(data,bpy.types.Curve)
                     else bpy.data.meshes).remove(data)
        self.finishes()

    def finishes(self):
        m = self.kit.mat
        self.foot = m('Backing','43484A',.35,.44,noise=410,bump=.000052)
        land = ('AEB4B7',.766,.40,.195,9,.40)
        self.metal = self.turned_finish('Satin collar',*land,seat=True)
        self.lip = self.turned_finish('Bright edge',shared.DURAL,.90,.246,.192,8,.19)
        self.steel = self.turned_finish('Blued steel','626969',.83,.30,.285,11,.16)
        self.nickel = self.turned_finish('Upset head','A2A7A3',.83,.348,.236,12,.22,peened=True)
        self.scuff = m('Polished enamel','ACB3AE',.47,.27,noise=1020,bump=.000013)
        self.transfer = self.turned_finish('Rubber on collar',*land,seat=True,transfer=True)
        self.shear = m('Sheared ends','ACACA2',.63,.331,noise=1840,bump=.000016)
        self.track = m('Swept enamel','9A9F97',.30,.37,noise=860,bump=.000022)
        self.skid = m('Bared substrate','CFCCC1',.55,.33,noise=1350,bump=.000017)
        self.dim = m('Satin contact','4B504F',.22,.49,noise=910,bump=.000016)

    def turned_finish(self, label, tone, metallic, rough, pitch, height, aniso,
                      seat=False, transfer=False, peened=False):
        """A fine tool feed across the faces and around the outside diameter.
        Distinct roughness for the turned stock, cut edges and upset metal.
        """
        s=Finish(self.kit.mat(label,tone,metallic,rough))
        radius=s.new('VectorMath','From shaft')
        radius.operation='LENGTH'
        s.feed(radius.inputs[0],s.scaled((1,0,1)))
        y=s.new('SeparateXYZ')
        s.feed(y.inputs[0],s.obj)
        section=s.new('CombineXYZ','Across lathe section')
        s.feed(section.inputs[0],radius.outputs[1])
        s.feed(section.inputs[1],y.outputs['Y'])
        field=s.noise(430,3.1,label='Surface variation')
        grain=s.noise(2750,2.0,label='Alloy grain')
        s.feed(section.inputs[2],s.mul(field,.00049 if seat else .0011))
        cut=s.noise(1000/pitch,1.4,section.outputs[0],'Tool drag')
        if seat:
            across=s.plus(s.remap(field,.23,.76,-.024,.024),
                          s.remap(cut,.24,.75,-.063,.056),
                          s.remap(grain,.28,.76,-.042,.043))
        else:
            across = s.plus(s.remap(field,.23,.76,-.042,.051),
                            s.remap(cut,.24,.75,-.078,.073))
        color = s.tint(s.mul(.26,cut),tone,shared.DURAL)
        if transfer:
            # Start with the same lathe feed and let the collar show
            # through the feathered edges of each print.
            weight=s.mul(s.value('Deposit'),s.remap(field,.27,.67,.46,1.03))
            color=s.tint(weight,color,'211E1C')
            rough=s.plus(rough,s.mul(weight,.141))
            s.bind('Metallic',s.plus(metallic,s.mul(weight,-.28)))
        elif seat:
            bite=s.mul(s.value('Jaw'),s.remap(grain,.21,.73,.25,1.))
            color=s.tint(bite,color,shared.DURAL)
            rough=s.plus(rough,s.mul(-.148,bite))
            s.bind('Metallic',s.plus(metallic,s.mul(.16,bite)))
        elif peened:
            # Matte face inside the polished impression of the heading die.
            # Only the raised rim and the lip of the punch mark are bright.
            stamp=s.value('Strike')
            bright=s.mul(stamp,s.remap(grain,.27,.68,.64,1.))
            tarnish=s.remap(s.plus(field,s.mul(grain,.38)),.53,.89,0.,.61)
            color=s.tint(tarnish,color,'675842','Mottled die stain')
            rough=s.plus(rough,.089,s.mul(-.231,bright))
            color=s.tint(bright,color,'D2D4D2')
            s.bind('Metallic',s.plus(.727,s.mul(.252,bright)))
        if seat:
            # An irregular meniscus just outside the washer. Radius measured
            # in the frame of the lathe, so stamp and seat meet continuously.
            rr=radius.outputs[1]
            distance=s.plus(rr,s.mul(.00131,field))
            gum=s.remap(distance,.0193,.02145,.81,0.,'Grease under seal')
            color=s.tint(gum,color,'25201B')
            # Thin scoured margin on the outside of the compression line.
            edge=s.mul(s.remap(rr,.02058,.021),s.remap(rr,.0225,.0213),
                       s.remap(field,.295,.665,.07,.91))
            color=s.tint(edge,color,'D3D2C9')
            rough=s.plus(rough,s.mul(gum,.05),s.mul(edge,-.086))
        s.bind('Roughness',s.plus(rough,across))
        # Derive the true circumference from the same shaft origin even on
        # the tiny arcs of deposited rubber. Generated bounds differ there.
        t=s.new('VectorMath','Direction of cutting')
        t.operation='CROSS_PRODUCT'
        s.feed(t.inputs[0],s.obj)
        s.feed(t.inputs[1],(0.,1.,0.))
        tangent=s.new('VectorMath')
        tangent.operation='NORMALIZE'
        s.feed(tangent.inputs[0],t.outputs[0])
        s.bind('Tangent',tangent.outputs[0])
        s.bind('Anisotropic',aniso)
        s.bind('Normal',s.bump(s.plus(cut,s.mul(.83 if seat else .43,grain)),height,.67))
        s.bind('Base Color',color)
        return s.done()

    def mesh(self, name, points, faces, mat, parent=None):
        return self.kit.mesh(name, [tuple(q*MM for q in p) for p in points],
                             faces, mat, parent or self.pivot, smooth=True)

    def lathe(self, label, profile, mat, shape=None, steps=REV, split=None, parent=None):
        """Section, door to viewer. Optional open split for a lock washer."""
        pts, faces = [], []
        n = steps if split is None else steps+1
        for r, d in profile:
            for i in range(n):
                t=i/steps
                a=t*tau
                rad,depth = (r,d) if shape is None else shape(a,r,d)
                if split is not None:
                    # Deburr the cut. Concentrate three samples at each end.
                    f=min(i,steps-i)
                    if f<=3:
                        end_dist=(0.,.023,.091,.165)[f]
                        setback=(.144,.068,.016,0.)[f]
                        t=end_dist/(16*(tau-split[1]))
                        rad -= (rad-15.72)*setback/1.72
                        depth -= (depth-31.8)*setback/.6
                    else:
                        t=(f-3)/(steps-6)
                    if 2*i>steps: t=1-t
                    a=split[0]+t*(tau-split[1])
                    a += .019*(depth-31.8) + .0145*(rad-15.)
                    depth += (.043*(2*t-1))*(1-.5*smooth(31.25,32.4,d))
                    # A little set remains at the outside corner of the cut.
                    depth += .113*(2*t-1)*smooth(15.34,17.4,rad)*exp(-(f/6.8)**2)
                pts.append((rad*cos(a),-depth,rad*sin(a)))
        for j in range(len(profile)-1 + int(split is not None)):
            b,c=j*n,(j+1)*n%len(pts)
            for i in range(steps):
                k=(i+1)%n
                faces.append((b+i,b+k,c+k,c+i))
        if split is None:
            faces.extend((tuple(reversed(range(n))), tuple(range(len(pts)-n,len(pts)))))
        else:
            faces.extend((tuple(range(0,len(pts),n)),tuple(range(len(pts)-1,-1,-n))))
        ob = self.mesh(label, pts, faces, mat, parent)
        ob.data.polygons[-1].use_smooth = ob.data.polygons[-2].use_smooth = False
        return ob

    def mounting_foot(self):
        # Circular relief for the pressure ring on the inboard side.
        px,_,pz = (p/MM for p in base.TURN_POS)
        r_min = base.FLANGE_R / MM + FLANGE_CLEARANCE
        def relieved(a,r,d):
            b = -px*cos(a)-pz*sin(a)
            disc = b*b-(px*px+pz*pz-r_min*r_min)
            if b>0 and disc>0:
                lim = b-sqrt(disc)
                r *= soft_min(31.,lim,1.9)/31
            return r,d
        self.lathe('Pivot.01 foot', [(29.8,DOOR-.10),(30.35,DOOR-.10),
            (30.79,DOOR+.11),(31,DOOR+.47),(31,DOOR+1.85),(30.91,DOOR+2.16),
            (30.52,DOOR+2.55),(30.4,DOOR+2.93),(30.4,15.87),
            (30.32,16.41),(30.1,16.96),(29.79,17.36),(29.28,17.68),
            (28.72,17.79),(28.1,17.8),(26.94,17.8),(26.69,17.98),
            (26.55,18.48),(26.38,18.55),(25.97,18.55)], self.foot, relieved)

    def turned_collar(self):
        # Mill the flats after turning. Only the OD and the chamfers
        # intersect the cutter. A circular rebate survives inside the flats.
        marks=[]
        def flats(a,r,d):
            v=max(cos(a-az) for az in FLAT_ANGLES)
            mark=0.
            if v>.90:
                plane = 24.85 - .175*smooth(26.97,27.2,d)
                plane -= .32*(1.-smooth(18.52,19.07,d))
                r=soft_min(r,plane/v,.276)
                # The jaws bore against the leading corners when the collar
                # was set. Leave a tiny lip on the unloaded side of each bite.
                j=0 if a<pi else 1
                slide=25*sin(a-FLAT_ANGLES[j])+6.54-.09*(d-25.)-.16*j
                mark=exp(-((d-25.16+.95*j)/2.45)**4)*smooth(24.9,25.32,r)
                mark*=exp(-(slide/.65)**2)
                r+=mark*(.033*exp(-((slide+.38)/.19)**2)
                         -.073*exp(-(slide/.29)**2))
            marks.append(mark)
            return r,d
        collar=self.lathe('Pivot.02 collar', [(24.3,18.52),(24.84,18.52),
            (25.35,18.8),(25.87,19.3),(26,19.61),(26,20.10),
            (26,22.52),(25.98,22.74),(25.77,22.86),(25.68,23.02),
            (25.74,23.16),(25.95,23.28),(26,23.38),(26,24.15),
            (26,24.80),(26,25.36),(26,25.82),
            (25.98,26.06),(25.935,26.24),(25.85,26.46),(25.73,26.66),
            (25.56,26.84),(25.35,26.99),(25.12,27.1),(24.87,27.18),
            (24.55,27.2),(24.15,27.2),(23.9,27.2),(23.80,27.185),
            (23.73,27.135),(23.66,27.112),(23.54,27.112),
            (23.44,27.145),(23.39,27.188),(23.31,27.20),
            (23.12,27.20),(22.64,27.2),(20.4,27.2),(19.6,27.2)],
            self.metal, flats, steps=COLLAR_STEPS)
        collar.data.attributes.new('TURN_Jaw','FLOAT','POINT').data.foreach_set('value',marks)
        collar.data.materials.append(self.lip)
        for p in collar.data.polygons:
            if 19 <= p.index//COLLAR_STEPS < 23:
                p.material_index=1
        for i,(r,a,b,w) in enumerate(PRESS_MARKS):
            self.arc('Seat print %02d'%(i+1),r,a,b,w,27.2,self.transfer,press=True)

    def friction_washer(self):
        s=Finish(self.kit.mat('Friction washer','2B2A2C',.025,.49))
        rub=s.value('Compression')
        grain=s.noise(2050.,2.4,label='Mould finish')
        roll=s.noise(405.,3,label='Compression')
        s.bind('Base Color',s.tint(rub,'19191A','53514B'))
        s.bind('Roughness',s.plus(s.remap(roll,.23,.79,.454,.65),s.mul(-.28,rub)))
        s.bind('Normal',s.bump(grain,46,s.remap(rub,0.,1.,.79,.23)))
        # At the high spots the rubber extrudes further, rolling out above
        # its footprint. The ends stay constrained by the two bearing faces.
        compression=[]
        def squeeze(a,r,d):
            bias=.45*cos(a-.36)+.37*cos(3*a+1.14)+.18*sin(6*a+.44)
            wall=smooth(27.1,28.5,d)*(1-smooth(29.56,31.28,d))
            flash=exp(-((d-29.16)/.131)**2)
            seat = smooth(30.02,30.87,d)*(1.-smooth(31.05,31.32,d))
            # Two pressure points below the die split. At each print
            # the rubber mushrooms a little above the old footprint and
            # turns slick against the spring. It is duller in the valleys.
            load = sum(exp(-((a-(lo+hi)*.5)/((hi-lo)*.36))**2)
                       for _,lo,hi,_ in PRESS_MARKS)
            compression.append(min(1.,(.24+.21*bias)*wall+.53*flash+
                                   seat*(.36+.48*load)+.12*smooth(30.8,31.26,d)))
            rad = r + (.238+.24*wall)*bias + .054*sin(11*a)
            rad += load*(.32*wall+.15*seat)
            rad += flash*(.053*cos(4*a+.21)+.021*sin(22*a))
            return rad, d+wall*(.262*bias+.056*cos(7*a+.32))+.085*seat*load
        section = [(17.7,27.14),(18.35,27.14),(18.57,27.19),
            (18.79,27.27),(19.005,27.48),(19.11,27.84),(19.17,28.27),
            (19.21,28.62),(19.22,28.97),(19.23,29.06),(19.281,29.104),
            (19.3,29.144),(19.27,29.185),(19.21,29.232),(19.2,29.365),
            (19.175,29.61),(19.095,29.98),(18.92,30.48),(18.78,30.73),
            (18.57,31.02),(18.38,31.19),(18.19,31.27),(17.95,31.3),
            (17.6,31.3),(17.45,31.27),(17.31,31.25),(16.9,31.25)]
        rubber=self.lathe('Pivot.03 washer',section,s.done(),squeeze)
        rubber.data.attributes.new('TURN_Compression','FLOAT','POINT').data.foreach_set(
            'value',compression)

    def spring_edge(self):
        # Compressed split spring, with a slight set left at its sheared ends.
        section=[(16.89,31.2),(17.26,31.2),(17.39,31.26),(17.44,31.36),
            (17.44,32.23),(17.41,32.31),(17.34,32.38),(17.26,32.4),
            (17.05,32.4),(14.24,32.4),(14.08,32.37),(14,32.28),
            (14,31.36),(14.16,31.2)]
        spring=self.lathe('Split lock washer',section,self.steel,split=(1.665,.051))
        spring.data.materials.append(self.shear)
        for p in spring.data.polygons:
            if p.index>=REV*len(section) or p.index%REV in (0,1,REV-2,REV-1):
                p.material_index=1

    def hub(self):
        self.lathe('Pivot.04 hub', [(13.24,31.18),(13.51,31.18),
            (13.79,31.45),(13.79,32.24),(13.82,32.31),(13.89,32.36),
            (14.0,32.36),(14.55,32.36),(14.92,32.57),
            (15,32.8),(15,35.81),(14.95,36.05),(14.78,36.34),(14.42,36.57),
            (14,36.65),(13.58,36.65),(11.0,36.65),(10.68,36.76),
            (10.54,BACK+.03),(10,BACK+.03)],self.lip)

    def stop_pin(self):
        """Split steel stop pressed into the collar. A line of contact
        just forward of the parting line arrests the long inboard arm.
        The pin cannot travel with the handle. Its slot faces away from
        the point of contact to leave full stock at the bearing surface.
        """
        section=[(1.70,27.02),(1.775,27.08),(1.82,27.22),
                 (1.82,29.84),(1.82,39.42),(1.82,42.52),(1.812,42.64),
                 (1.763,42.74),(1.612,42.96),(1.544,43.014),
                 (1.43,43.028),(1.26,43.028),(1.16,43.011),
                 (1.09,42.951),(1.05,42.854),(1.036,42.72),
                 (1.036,38.21),(1.036,27.11),(1.12,27.02)]
        steps=80
        verts,faces=[],[]
        for r,d in section:
            for i in range(steps+1):
                a=.72+(tau-.225)*i/steps
                # Deburr the two edges of the open slot and leave the
                # short flat where the die upset the steel at the top.
                rim=max(0.,1.-min(i,steps-i)/1.5)
                rad=r-rim**2*(r-1.42)*.16
                h=d+smooth(42.,43.,d)*(.023*cos(3*a+.28)-.042*rim)
                verts.append((rad*cos(a),-h,rad*sin(a)))
        for j in range(len(section)):
            lo,hi=j*(steps+1),((j+1)*(steps+1))%len(verts)
            for i in range(steps):
                faces.append((lo+i,lo+i+1,hi+i+1,hi+i))
        faces.append(tuple(range(0,len(verts),steps+1)))
        faces.append(tuple(range(len(verts)-1,-1,-steps-1)))
        pin=self.mesh('Closed stop',verts,faces,self.steel)
        pin.rotation_euler=base.TURN_ROT
        pin.location=pin.rotation_euler.to_matrix() @ Vector((-.01819,0.,.012309))
        pin.data.materials.append(self.shear)
        pin.data.materials.append(self.lip)
        for face in pin.data.polygons:
            j=face.index//steps
            if j>=len(section):
                face.use_smooth=False
                face.material_index=1
            elif 6<=j<=8 or j==12:
                face.material_index=2
            elif j in (9,10,11): face.material_index=1

    def fit_mesh(self, ob, points, faces, mat):
        """Keep the factory object and local frame while replacing its topology."""
        prev = ob.data
        ob.modifiers.clear()
        ob.scale = (1,1,1)
        ob.data = self.kit._geo(ob.name.split('.',1)[1]+' profile',
                [tuple(v*MM for v in p) for p in points], faces, mat, True)
        if prev is not None and prev.users == 0:
            bpy.data.meshes.remove(prev)
        return ob.data

    def keeper(self):
        bar = self.bar
        bar.location = Vector(base.TURN_CENTER)-Vector(base.TURN_POS)
        bar.rotation_euler = base.TURN_ROT
        hx,hy,hz = HALF
        corner = 3.92
        # The loop is CCW looking at the keeper. Resample the straight runs
        # too, for the polish around the pad and the finish of the casting.
        def outline(radius, y):
            pts=[]
            for j,(sx,sz) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
                cx,cz = sx*(hx-corner), sz*(hz-corner)
                for k in range(N_CORNER):
                    a = (j+k/N_CORNER)*pi/2
                    pts.append((cx+radius*cos(a),y,cz+radius*sin(a)))
                if j%2==0:
                    pts.extend((cx*(1-2*k/N_LONG),y,cz+radius*sz) for k in range(N_LONG))
                else:
                    pts.extend((cx+radius*sx,y,cz*(1-2*k/N_SHORT)) for k in range(N_SHORT))
            return pts

        # Rear roll, recessed parting line, finger land and fuller front roll.
        points,faces=[],[]
        for i in range(13):
            a = i/12*pi/2
            points.extend(outline(corner-2.65+2.65*sin(a),hy-2.65+2.65*cos(a)))
        for y,inset in ((6.03,0),(5.84,0),(5.76,.035),(5.68,.115),(5.605,.14),
                        (5.51,.107),(5.405,.016),(5.315,0),(5.15,0),(4.6,0),
                        (3.6,0),(1.7,0),(.15,0),(-2,0),(-3.6,0),(-4.8,0),(-5.7,0)):
            points.extend(outline(corner-inset, y))
        for i in range(N_ROLL+1):
            a = i/N_ROLL*pi/2
            points.extend(outline(corner-ROLL+ROLL*cos(a),-hy+ROLL-ROLL*sin(a)))
        ring = outline(corner-ROLL-.34, -hy)
        size = len(ring)
        points.extend(ring)
        # Circles near the bore share vertices with the rounded rectangle via
        # interpolated loops in the flat crown. A real counterbore holds the pin.
        angles = []
        for x,_,z in ring:
            a=atan2(z,x)
            while angles and a<angles[-1]: a+=tau
            angles.append(a)
        angles = [(a*.68 + (tau*i/size+.158)*.32) for i,a in enumerate(angles)]
        def circle(r,depth):
            return [(r*cos(a), -hy+depth, r*sin(a)) for a in angles]
        bore=circle(5.87,0)
        for i in range(1,18):
            t=i/17
            points.extend(((1-t)*x+t*u, y, (1-t)*z+t*w)
                          for (x,y,z),(u,v,w) in zip(ring,bore))
        for r,dep in ((5.74,0),(5.64,.018),(5.55,.078),(5.345,.285),
                      (5.29,.358),(5.265,.422),(5.26,.65),(5.26,.835),
                      (5.227,.94),(5.131,1.0),(5.02,1.01),(4.6,1.01)):
            points.extend(circle(r,dep))
        for start in range(0,len(points)-size,size):
            for i in range(size):
                j=(i+1)%size
                faces.append((start+i,start+j,start+j+size,start+i+size))
        faces.extend((tuple(reversed(range(size))),tuple(range(len(points)-size,len(points)))))
        # A very slight loss of crown, where the thumb crosses the exposed
        # shoulder. Leave the adhesive seat flat.
        touch, satin, edge, under, buff, seat = [],[],[],[],[],[]
        marks, rub, grooves = [], [], []
        for i,(x,y,z) in enumerate(points):
            right = exp(-((x-29.6)/12.6)**2 - ((z-2.1-.21*(x-28))/8.1)**2
                        - ((y+7.9)/10.8)**2)
            left = exp(-((x+26.7)/12.1)**2 - ((z-4.35+.28*(x+24))/8.6)**2
                       - ((y+6.1)/10.4)**2)
            touch.append(right)
            satin.append(left)
            under.append(smooth(4.58,5.58,y))
            shoulder = min(hypot(max(0,abs(z)-hz+ROLL),max(0,abs(x)-hx+corner)),
                           max(0, -y-hy+ROLL))
            edge.append(min(1.,shoulder/1.32))
            # Buffing on the fingertips' path along the crest. A much
            # finer witness of the countersink on the edge of the bore.
            crest = 9.11-.053*(x+24.)+.079*cos(.67*x)+.044*sin(1.52*x)
            opposing = left*exp(-((z-crest)/.7)**2)
            # On the other end the polished shoulder runs out into the
            # corner. It stops short of the witness and tapers down the roll.
            ridge = 9.42 - .064*(x-32) + .086*cos(x*1.25)
            tip = right*exp(-((z-ridge)/.69)**2)*smooth(27.64,31.2,x)
            buff.append((opposing+tip)*smooth(7.5,8.3,-y))
            seat.append(exp(-((hypot(x,z)-5.538)/.16)**2)*smooth(8.4,8.95,-y))
            flat = right*smooth(27.72,30.5,x)*smooth(8.,9.65,z)*smooth(6.2,8.,-y)
            loss = opposing*smooth(7.5,8.4,-y)*(.038+.006*sin(x*2.01))
            # High shoulders are rubbed to primer, then to aluminium.
            # Treat the rolled ends separately from the two long edges.
            side = abs(x) - hx + ROLL
            top = abs(z) - hz + ROLL
            front = -y - hy + ROLL
            high = max(side,top)
            away = smooth(.4,1.96,front)
            high_pad = .98*exp(-((x+29)/16.)**2)+.98*exp(-((x-34)/11.8)**2)
            low_pad = .73*exp(-((x+32)/9.)**2)+.94*exp(-((x-29)/10.)**2)
            lengthwise = (high_pad if z>0 else low_pad)
            endwise = .82-.17*cos(.51*z+.61*x)
            pad = max(smooth(-.3,1.,top)*lengthwise, smooth(-.3,1.,side)*endwise)
            peak = 1.41+.27*cos(.43*x+.32*z)+.11*sin(1.77*x-.34*z)
            band = exp(-((high-peak)/1.27)**2)
            # The intact patches between the grooves break up their glint.
            intact = (.19*exp(-((x+31.1)/1.23)**2)+.112*exp(-((x+25.58)/.95)**2))
            rub.append(away*pad*(.335+.72*band)*(1.-intact*smooth(7.5,8.9,z)))
            # Small milled finger flutes run out in the roll. On a clockwise
            # grip, the opposing fingers meet different edges of the bar.
            cut=0.
            if (x<0 and z>0) or (x>0 and z<0):
                dist = abs(x)-(24.36 if x<0 else 29.32)
                tool = dist-2.48*min(4 if x<0 else 2,max(0,round(dist/2.48)))
                cut = exp(-(tool/.65)**2)*smooth(-.65,1.91,top)*(1-smooth(2.8,5.3,y))
            grooves.append(cut)
            hit = depth = 0.
            if high>-.8 and front>0:
                for cx,cz,rx,rz,amount in EDGE_NICKS:
                    if abs(x-cx)>2.4*rx or abs(z-cz)>2.4*rz: continue
                    u,v = (x-cx)/rx,(z-cz)/rz
                    w = exp(-((u+.32*v)**2+v*v))*away
                    hit=max(hit,w)
                    depth+=amount*w
            marks.append(hit)
            drop = depth + .206*cut
            nx = max(0,side)/ROLL * (1 if x>0 else -1)
            nz = max(0,top)/ROLL * (1 if z>0 else -1)
            ny = max(0,front)/ROLL
            points[i] = (x-nx*drop,y+flat*.068+loss+ny*drop,z-flat*.068-loss-nz*drop)
        me = self.fit_mesh(bar,points,faces,self.grip_finish())
        me.polygons[-2].use_smooth = me.polygons[-1].use_smooth = False
        for name, data in [('Thumb',touch),('Finger',satin),('Shoulder',edge),('Underside',under),
                           ('Crest',buff),('Seat',seat),('Nick',marks),('Rub',rub),('Flute',grooves)]:
            me.attributes.new('TURN_'+name,'FLOAT','POINT').data.foreach_set('value',data)

        # Unroll the crown over the shoulder, carrying only a partial
        # pressure print through the highlight. No box seams or repetition.
        a = -.29
        uv = []
        for x,y,z in points:
            dz=z-hz+ROLL
            dy=-y-hy+ROLL
            if dz>0 and dy>0:
                h=hz-ROLL+ROLL*atan2(dz,dy)
            elif dz>0:
                h=hz-ROLL+ROLL*pi/2-dy
            else:
                h=z
            dx=(x-31.55)/PRINT_SCALE
            dh=(h-3.9)/PRINT_SCALE
            uv.extend((.149+dx*cos(a)-dh*sin(a),.902+dx*sin(a)+dh*cos(a),0.0))
        me.attributes.new('TURN_ContactUV','FLOAT_VECTOR','POINT').data.foreach_set('vector',uv)

    def hand_oil(self, s, polish):
        # One CC0 mask used as a localized change of finish. Own a separate
        # image datablock even if another package uses this source.
        if PRINT_WEIGHT<=0.0: return 0.0
        tex=s.new('TexImage','Contact transfer')
        tex.image=bpy.data.images.load(assets.path('acg_fingerprints009','opacity'),
                                       check_existing=False)
        tex.image.name='TURN_Thumb transfer'
        tex.image.colorspace_settings.name='Non-Color'
        tex.image.pack()
        tex.extension='CLIP'
        uv=s.new('Attribute','Grip unrolled')
        uv.attribute_name='TURN_ContactUV'
        s.feed(tex.inputs['Vector'],uv.outputs['Vector'])
        mask=s.remap(tex.outputs['Color'],.055,.42)
        # The oils have been smeared along the crown by later handling.
        trace=s.remap(s.noise(530,2.2,s.scaled((.63,1.1,1.3))),.31,.62,.11,1.)
        return s.mul(mask,polish,trace,PRINT_WEIGHT)

    def grip_finish(self):
        s=Finish(self.kit.mat('Grip enamel','73868A',.065,.4))
        thumb = s.value('Thumb')
        finger = s.value('Finger')
        under = s.value('Underside')
        field=s.noise(113,3,label='Baked finish')
        tooth=s.noise(2180,2,label='Fine orange peel')
        wiped=s.noise(1630,2,s.scaled((.18,1.1,1.84)),'Along grip')
        # Differently shaped finger and thumb contact areas. Keep the
        # centre of the crown quiet. The oil print only affects one end.
        polish=s.remap(s.plus(thumb,s.mul(field,.24),s.mul(wiped,.12)),.395,1.01)
        satin=s.remap(s.plus(finger,s.mul(field,.32)),.4,1.06)
        crest=s.value('Crest')
        flute=s.value('Flute')
        strike=s.value('Nick')
        bore=s.mul(s.value('Seat'),s.remap(tooth,.29,.72,.19,.94))
        # Long strokes reveal primer on the edges of the bald spots.
        drag=s.noise(1010,2.3,s.scaled((.142,.49,1.46)),'Fingertip drag')
        scar=s.plus(s.value('Rub'),s.mul(strike,1.11),s.mul(crest,.24),
                    s.mul(flute,-.47),s.mul(.47,drag),s.mul(.475,tooth),
                    s.mul(.52,field),s.mul(.41,wiped))
        primer=s.remap(scar,1.34,1.645,label='Enamel abraded')
        alloy=s.remap(scar,1.684,1.871,label='Bare alloy')
        # An incomplete dark witness at the rim of the setting die.
        # Radius in the plane of the keeper, not the door behind it.
        rad=s.new('VectorMath','Pin seat')
        rad.operation='LENGTH'
        s.feed(rad.inputs[0],s.scaled((1.,0.,1.)))
        stain=s.mul(s.remap(rad.outputs[1],.00572,.00595),
                    s.remap(s.plus(rad.outputs[1],s.mul(.00081,drag)),.00712,.00622),
                    s.remap(field,.36,.67,.14,.83))
        paint=s.tint(s.remap(field,.25,.72),'586A70','788D8E')
        paint=s.tint(stain,paint,'242728','Around the cup')
        paint=s.tint(s.mul(.73,under),paint,'3D4545','Shadowed underside')
        paint=s.tint(s.mul(.72,polish),paint,'374547','Flattened by the thumb')
        paint=s.tint(s.mul(.57,satin),paint,'A2B0B1','Satin pad')
        paint=s.tint(s.mul(.32,flute),paint,'263234','Protected in cuts')
        paint=s.tint(s.mul(.648,primer),paint,'A7A89A','Thin undercoat')
        paint=s.tint(alloy,paint,shared.DURAL,'Polished to aluminium')
        paint=s.tint(bore,paint,shared.DURAL,'Socket edge')
        oil=self.hand_oil(s,polish)
        s.bind('Base Color',s.tint(s.mul(oil,.49),paint,'959E99'))
        s.bind('Tangent',tuple(self.bar.rotation_euler.to_matrix() @ Vector((1.,0.,0.))))
        s.bind('Anisotropic',s.mul(.5,alloy))
        metal=s.plus(.067,s.mul(.431,alloy),s.mul(.185,primer),s.mul(.72,bore))
        s.bind('Metallic',s.calc('MINIMUM',.95,metal))
        rough=s.plus(s.remap(field,.26,.72,.345,.527),s.mul(.165,under),
                     s.remap(wiped,.27,.76,-.067,.062),s.mul(-.179,polish),
                     s.mul(-.062,satin),s.mul(-.098,bore),s.mul(.108,flute),s.mul(.068,stain))
        shine=s.remap(drag,.28,.69,.275,.424)
        rough=s.plus(rough,s.mul(alloy,s.calc('SUBTRACT',shine,rough)),s.mul(.55,oil))
        s.bind('Roughness',s.remap(rough,.18,.68,.18,.68))
        s.bind('Coat Weight',s.remap(primer,0.,1.,.33,.007))
        s.bind('Coat Roughness',s.plus(oil,s.remap(wiped,.25,.75,.24,.38),s.mul(-.099,polish)))
        lev=s.remap(s.calc('MAXIMUM',polish,s.mul(.64,satin)),0.,1.,.78,.14)
        norm=s.bump(s.plus(tooth,s.mul(.32,wiped)),57,lev)
        s.bind('Normal',s.bump(s.plus(alloy,s.mul(.54,primer)),-48,.74,norm))
        s.bind('Coat Normal',norm)
        return s.done()

    def pin(self):
        # The split of the spring is at the back of the lever. Here the pin
        # is peened down into a shallow machined seat on its front.
        cup=self.lathe('Pin cup', [(4.8,FRONT-1.03),(5.08,FRONT-1.03),
            (5.14,FRONT-.93),(5.14,FRONT-.47),(5.13,FRONT-.355),
            (5.08,FRONT-.286),(5.,FRONT-.246),(4.92,FRONT-.239),
            (4.72,FRONT-.239),(4.63,FRONT-.25),(4.56,FRONT-.31),
            (4.50,FRONT-.43),(4.41,FRONT-.53),(4.29,FRONT-.55),
            (4.19,FRONT-.55),(4.07,FRONT-.57)],self.steel,steps=PIN_STEPS)
        cup.data.materials.append(self.metal)
        for p in cup.data.polygons:
            if 4 <= p.index//PIN_STEPS <= 9:
                p.material_index=1
        strike=[]
        def peen(a,r,d):
            # The die was set just eccentric to the shank. Leave the centre
            # of its dimple off axis and a faint, incomplete arc at the heel.
            edge = exp(-((r-3.35-.08*cos(a+.71))/.31)**2)
            lip = exp(-((r-.81)/.25)**2)
            jaw = exp(-((r-2.96+.48*cos(3*a-.5))/.51)**2) * max(0.,cos(a-1.4))**6
            polish=.79*edge+.65*lip+.87*jaw+.74*exp(-((r-3.81)/.22)**2)
            d += .02*edge*cos(3*a+.34) - .047*edge*(.69+.31*sin(2*a))
            d -= jaw*.091
            d += .009*sin(5*a+1.8)*smooth(2.4,3.6,r)+.005*cos(9*a)*smooth(2.85,3.8,r)
            r += (.042*sin(a-.28) + .017*cos(4*a)+.005*sin(19*a))*min(1.,r*.6)
            # Two local displacements under the lip of the setting punch.
            for az,width in BURRS:
                spot = exp((cos(a-az)-1)*2/width**2)
                peak=3.67+.46*sin(a-az)
                cut=exp(-((r-peak+.54)/.37)**2)
                burr=exp(-((r-peak)/.255)**2)
                d += spot*(.196*burr-.162*cut)
                r += spot*.082*exp(-((r-3.63)/.42)**2)
                polish+=spot*(1.21*burr-.6*cut)
            strike.append(max(0.,min(1.,polish)))
            return r,d
        prof = ((3.72,-.6),(3.96,-.6),(4.12,-.48),(4.21,-.32),(4.24,-.14),
                (4.22,.022),(4.15,.169),(4.04,.277),(3.91,.36),(3.80,.413),
                (3.72,.448),(3.63,.476),(3.54,.481),(3.45,.48),(3.36,.476),
                (3.27,.495),(3.19,.529),(3.1,.553),(3.,.568),(2.83,.58),
                (2.63,.591),(2.46,.608),(2.25,.617),(1.95,.62),(1.42,.629),(1.18,.63),(1.,.64),
                (.927,.676),(.836,.683),(.729,.642),(.655,.577),(.56,.464),
                (.449,.345),(.34,.273),(.22,.224),(.1,.212))
        head=self.lathe('Peened pin',[(r,FRONT+d) for r,d in prof],
                        self.nickel,peen,steps=PIN_STEPS)
        for v in head.data.vertices:
            off=1.-smooth(1.,2.65,hypot(v.co.x,v.co.z)/MM)
            v.co.x+=.316*MM*off
            v.co.z-=.171*MM*off
        head.data.attributes.new('TURN_Strike','FLOAT','POINT').data.foreach_set('value',strike)

    def witness_finish(self):
        """Porcelain paint, thinned where the thumb crosses the shoulder."""
        s=Finish(self.kit.mat('Witness white',shared.PORCELAIN,.022,.39))
        grain=s.noise(2820,2.3,label='Enamel tooth')
        strokes=s.noise(1820,2.2,s.scaled((1.,1.,.15)),'Brush')
        thin=s.value('Thin')
        veil=s.remap(s.plus(thin,s.mul(.57,grain),s.mul(.51,strokes)),.685,1.454,0.,.96)
        white=s.tint(s.remap(strokes,.28,.74,.04,.615),shared.PORCELAIN,'DBD3BD')
        s.bind('Base Color',s.tint(veil,white,'7A715D','Trace of old adhesive'))
        s.bind('Roughness',s.plus(s.remap(strokes,.29,.69,.33,.51),s.mul(-.089,thin)))
        s.bind('Normal',s.bump(s.plus(grain,s.mul(.27,strokes)),23,.62))
        return s.done()

    def witness(self):
        # The factory mark is on the face, 24.94 mm from the pivot. Keep that
        # register. s measures distance along the rounded face, not projected Z.
        mat = self.witness_finish()
        resin = self.kit.mat('Old gum','706955',.075,.46,noise=1943,bump=.000009)
        obs = (self.kit._obj('Witness residue',bpy.data.meshes.new('TURN_Gum'),(0,0,0),base.TURN_ROT,self.pivot),
               self.mark)
        offset = (self.bar.rotation_euler.to_matrix().transposed()
                @ (self.mark.location-self.bar.location))/MM
        for paint,ob in enumerate(obs):
            ob.location = self.mark.location.copy()
            ob.rotation_euler = base.TURN_ROT
            pts,back,faces,thin=[],[],[],[]
            n,m = N_STRIPE
            for j in range(m+1):
                t=j/m
                # Short runs of residue on the long edges. The chipped
                # high corner exposes the original adhesive footprint.
                length = WITNESS_LENGTH + (0 if paint else .19)
                s = (t-.5)*length
                # A brush pulled alongside a masking strip. Follow the bow
                # of the mask, with a smaller run along its trailing edge.
                bow = .102*cos(9*t-.2)+.063*sin(29*t)
                left = -WITNESS_WIDTH/2+bow+.048*sin(49*t)+.026*cos(187*t)
                right = WITNESS_WIDTH/2+bow+.071*cos(31*t)+.034*sin(94*t)
                if paint:
                    left += .29*exp(-((t-.201)/.017)**2)+.139*exp(-((t-.226)/.012)**2)
                    right -= .21*exp(-((t-.735)/.04)**2)
                    right -= .32*exp(-((t-.704)/.014)**2)
                    left += smooth(.841,.884,t)*.51 + smooth(.894,.92,t)*.44
                    left += smooth(.918,.934,t)*.71 + smooth(.966,1,t)*.38
                    left += smooth(.81,.892,t)*(.031*sin(218*t)+.076*cos(119*t+.81))
                    right -= .31*(1-smooth(.001,.054,t))
                else:
                    # Narrow line of discoloured gum where the masking
                    # edge stood proud, most visible under the lost corner.
                    left -= .103+.133*sin(30*t)+.046*cos(110*t)+.031*sin(391*t)
                    left += .59*smooth(.86,1.,t)+.107*cos(189*t)*smooth(.8,.88,t)
                    right += .121+.149*sin(32*t+.86)+.076*cos(147*t)
                for i in range(n+1):
                    u=i/n
                    x = left+u*(right-left)
                    # Give the two transverse edges their own taper.
                    # A constant row pitch through the chipped shoulder
                    # keeps the paint skin from doubling back on itself.
                    end = (2*t-1)**15
                    ds = s+end*(.12*cos(2.65*u+1)+.029*sin(14*u)+.022*cos(36*u))
                    ds -= .158*(u**5+(1-u)**5)*end
                    if not paint:
                        ds-=.12*smooth(.94,1.,t)*exp(-5*u)
                        ds+=end*(.013*sin(25*u)+.006*cos(47*u))
                    dist = min((right-left)*min(u,1-u),length*min(t,1-t))
                    x -= .0235*ds
                    if paint:
                        rubbed = exp(-((ds-8.65+1.2*u)/.83)**2)
                        loss = (.64-.25*sin(5.7*ds+9*u))*(1-smooth(.02,.29,dist))
                        loss += rubbed*(.442+.24*u+.205*cos(21*u))+.26*u**4
                        loss += .31*exp(-((ds+8.7+.86*u)/1.03)**2)
                        # Thin drag across the grain of the stroke. The
                        # upper end wears down fastest, under the thumb.
                        loss += .43*exp(-((ds-5.44+1.23*u)/.25)**2)*u
                        loss += .225*exp(-((ds-2.6-.51*u)/2.48)**2)*(.63+.37*sin(20*u))
                        loss += .67*exp(-((ds-4.18)/.64)**2-((u-.99)/.27)**2)
                        thin.append(min(1.,loss))
                        # Brush ridges end in a much thinner film where the
                        # mask was lifted. Keep paint above the adhesive.
                        crown = .023+.002*cos(9*u+ds*.39)+.0018*sin(18*u-ds*1.34)
                        h = .009+(crown-.009-.004*rubbed)*smooth(0,.34,dist)
                    else:
                        h = .0049+.001*cos(45*u+ds*.8) - .002*(1-smooth(0,.18,dist))
                    a = max(0,abs(ds)-HALF[2]+ROLL)/ROLL
                    for surface,lift in ((pts,h),(back,-.004 if paint else -.014)):
                        z=HALF[2]-ROLL+(ROLL+lift)*sin(a)
                        z=z*(1 if ds>0 else -1) if a else ds
                        d=(ROLL+lift)*cos(a)-ROLL
                        surface.append((x,-d,z-offset.z))
                    k=len(pts)-1
                    if i and j:
                        faces.append((k-n-2,k-n-1,k,k-1))
            # Separate curved backs, with the gum keyed 14 microns into
            # the enamel and the paint bedded 4 microns into the same face.
            idx = [*range(n),*(i*(n+1)+n for i in range(m)),
                   *(m*(n+1)+i for i in range(n,0,-1)),
                   *(i*(n+1) for i in range(m,0,-1))]
            size = len(pts)
            pts.extend(back)
            faces.extend([tuple(k+size for k in reversed(f)) for f in faces])
            for i,k in enumerate(idx):
                k2=idx[(i+1)%len(idx)]
                faces.append((k,size+k,size+k2,k2))
            data=self.fit_mesh(ob,pts,faces,mat if paint else resin)
            if paint:
                data.attributes.new('TURN_Thin','FLOAT','POINT').data.foreach_set(
                    'value',thin+thin)
            # Don't average the vertical cut into the top of the adhesive.
            # At film scale a rounded normal there reads as a black gap.
            for p in list(data.polygons)[n*m:]:
                p.use_smooth=False
            rim=set(idx)
            for e in data.edges:
                if all(v in rim for v in e.vertices): e.use_edge_sharp=True
            data.update()

    def arc(self, name, r, a, b, width, d, mat, parent=None, centre=(0,0), press=False):
        """Closed sections bedded into the substrate. Each burnished line
        has a faint ridge on one side, a valley and short breaks in contact.
        Arc angles are around the pivot axis in the plane of the surface.
        """
        pts,faces=[],[]
        n = max(22,int((b-a)*r*(3.45 if d==DOOR else 6)))
        p,q = self.rng.random()*tau,self.rng.random()*tau
        shape = ((-.55,-.024),(-.38,.009),(-.25,.018),(.04,.006),
                 (.31,.012),(.49,-.017),(.31,-.037),(-.32,-.037))
        if press:
            # A deposited film, with no raised bead to catch the lamp.
            shape=((-.50,-.010),(-.50,.005),(-.29,.005),(-.04,.005),
                   (.25,.005),(.47,.005),(.47,-.010))
            deposit=[]
        nc=len(shape)
        for i in range(n+1):
            t = i/n
            angle=a+(b-a)*t
            taper=.075+.91*sin(pi*t)**.52
            run=.79+.137*sin(21*t+p)+.101*sin(51*t+q)+.093*cos(68*t+p)
            if press: run=.96+.08*cos(16*t+p)+.04*sin(33*t+q)
            reach = min(1,taper*.72+.36) * run
            h = .004*(1+cos(16*t+q))**2
            if d==DOOR:
                h+=.013*smooth(.63,.99,cos(23*t+p))*smooth(.3,.8,cos(19*t+q))
                h+=.013*smooth(.72+.15*sin(q),1.,t)*(.58+.36*cos(p+3*t))
            drift = width*(.062*sin(11*t+p)+.045*cos(35*t+q)+.03*sin(66*t+p))
            drift += width*(.02 if press else .039)*self.rng.uniform(-1.,1.)
            for delta,rise in shape:
                rad = r + drift + width*delta*reach*taper
                x = centre[0]+rad*cos(angle)
                z = centre[1]+rad*sin(angle)
                lift = rise-h-.016*(1-taper)**3
                if press:
                    lift=rise
                    deposit.append(taper**.56*(1-smooth(.1,.49,abs(delta))))
                if parent == self.bar and z > HALF[2]-ROLL:
                    phi=(z-HALF[2]+ROLL)/ROLL
                    z=HALF[2]-ROLL+(ROLL+lift)*sin(phi)
                    lift=(ROLL+lift)*cos(phi)-ROLL
                pts.append((x,-d-lift,z))
            if i:
                for j in range(nc):
                    k=i*nc+j
                    other=i*nc+(j+1)%nc
                    faces.append((k-nc,other-nc,other,k))
        faces.extend((tuple(reversed(range(nc))),tuple(range(len(pts)-nc,len(pts)))))
        ob=self.mesh(name,pts,faces,mat,parent)
        if press:
            ob.data.polygons.foreach_set('use_smooth',[False]*len(faces))
            ob.data.attributes.new('TURN_Deposit','FLOAT','POINT').data.foreach_set(
                'value',deposit)
        return ob

    def hairlines(self):
        for i,(x,z,r,a,b,w) in enumerate(HAIRLINES):
            self.arc('Shoulder hairline %02d'%(i+1),r,a,b,w,HALF[1],
                     self.scuff if i!=1 else self.dim,self.bar,(x,z-r))

    def sweeps(self):
        for i,(r,a,b,w) in enumerate(SWEEP_LINES):
            mat = self.track
            if i in (0,3,6,7,9,12,15,17,19): mat = self.dim
            if i in (4,10,14): mat = self.skid
            if i in (2,8,13,16): w*=.77
            self.arc('Fine wear %02d'%(i+1),r,a,b,w,DOOR,mat)


def build():
    turn=Turn()
    turn.mounting_foot()
    turn.turned_collar()
    turn.friction_washer()
    turn.spring_edge()
    turn.hub()
    turn.keeper()
    turn.stop_pin()
    turn.witness()
    turn.hairlines()
    turn.pin()
    turn.sweeps()
    # The six proxy finishes in our own factory subset lost their last
    # references when the profiles were rebuilt.
    for mat in list(bpy.data.materials):
        if mat.name.startswith('TURN_Port.') and mat.users == 0:
            bpy.data.materials.remove(mat)
