"""AS-506 at 39A • B • booster surfaces in exit-plane coordinates (metres).

Shared builds the stack, including the marks, the three tank masks and the
flight curve. Here we finish the hardware, especially the stretch between
fin D and position I. The moving shoe and disconnected tail carrier are in
other departments. Fasteners are batched by run. The paired pins and
the shoe move with the shared stack. The tank masks inherit its clock.
Thin runs of water on the skirt are native shape keys in clinging_film().

For another detail pass, adjust the finish in paint(), formed_enamel()
and shield_finish(). The two pins run in fixed dies for the first
15 cm. Keep the surfaces aft of the heel within the swept radius of
5.081 m in front of the four tables. Fixed tables begin at 5.0845 m.
All positions and curve samples for this pass live in the same set.
"""
import math
from math import sin, cos, pi, tau, radians, sqrt
import random
import bpy
from mathutils import Vector
import base
import shared as s
import assets

SEED = 506213
N_RIB = 224
LAPS = 4
CLIP_PAIRS = 24
PANEL_ENDS = 18
TOUCHUPS = 7
LAP_GAPS = ((2,9),(4,11),(6,13),(3,10))
LOWER_GAPS = (-10,-1,0,1,8)
FRESH_STRAPS = ((0,-1),(1,1),(2,-1))
RUNS = 8
SHIELD_SCUFFS = 4
CAULK = 9
CHIPS = 6
FROST_BREAKS = 12
RUNOFF = 3
N_SHIELD_LEAVES = 9
N_DISK_PANELS = 18
N_CENTRE_PANELS = 20
N_FIN_FIXINGS = 22
FASTENER_ARC = 32
LOW_HEADS_PER_TABLE = 6
RING_STEPS = 80
BACK_X = 4.10
UNDER = 5.0775
# The shared thrust structure sits 2 mm inside the tank radius.
R = base.VEHICLE_D*.5 - .002
PITCH = tau/N_RIB
FOOT, TOP = base.SIC_SKIRT
Z_BAND = 6.79
Z_RING = FOOT + .21
M = s.SV_F1_RING
WIPE_MAP = 'acg_surfaceimperfections003'


def polar(t, r, z=0):
    return Vector((r*cos(t), r*sin(t), z))


def local(t, r, y, z):
    return Vector((r*cos(t)-y*sin(t), r*sin(t)+y*cos(t), z))


class Kit(s._Kit):
    def __init__(self, collection):
        super().__init__('STACK_')
        self.collection = collection
        self.rng = random.Random(SEED)
        self.sic = bpy.data.objects[base.STACK['stack_prefix']+'.SIC.Datum']
        self.p = {}
        self.plates = [bpy.data.objects[base.STACK['stack_prefix']+'.Fairing.'+c]
                       for c in 'ABCD']

    def _name(self, label):
        return self.prefix+label


class Set:
    """Small pressed and turned parts. Points in a section are CCW as
    seen from the *end* of a sweep. No smooth normals across end caps."""
    def __init__(self, kit, label, parent=None):
        self.k = kit
        self.label = label
        self.parent = kit.sic if parent is None else parent
        self.v, self.f, self.idx, self.smooth = [], [], [], []
        self.slots = {}

    def face(self, vs, mat, smooth=False):
        self.f.append(tuple(vs))
        self.idx.append(self.slots.setdefault(mat, len(self.slots)))
        self.smooth.append(smooth)

    def loft(self, sections, mat, *, smooth=False, front=True, back=True, close=True):
        prior = None
        for row, pts in enumerate(sections):
            start = len(self.v)
            self.v.extend(pts)
            n = len(self.v)-start
            if prior is None:
                if back:
                    self.face(reversed(range(start,start+n)), mat[0] if type(mat)==list else mat)
            else:
                paint = mat[row-1] if type(mat)==list else mat
                for j in range(n if close else n-1):
                    h = (j+1)%n
                    self.face((prior+j,prior+h,start+h,start+j), paint, smooth)
            prior = start
        if front:
            self.face(range(start,start+n), mat[-1] if type(mat)==list else mat)

    def plate(self, pos, t, width, height, depth, bevel, mat, corner=None):
        """Chamfered face with a flat bedding side."""
        r,y,z = pos
        h,w = height/2,width/2
        c = corner if corner is not None else min(.122*min(h,w),.005)
        def loop(x,d):
            a,b = w-d,h-d
            return [local(t,x,y+u,z+v) for u,v in
                   ((-a+c,-b),(a-c,-b),(a,-b+c),(a,b-c),(a-c,b),(-a+c,b),(-a,b-c),(-a,-b+c))]
        self.loft((loop(r-depth,0),loop(r-bevel,0),loop(r,bevel)),mat)

    def arc(self, t0,t1, profile, mat, segments):
        self.loft(([polar(t0+(t1-t0)*i/segments,r,z) for r,z in profile]
                   for i in range(segments,-1,-1)),mat)

    def turn(self, pt, axis, profile, n, mat, twist=0., smooth=False):
        x = Vector(axis).normalized()
        y = Vector((0,0,1)).cross(x)
        if y.length < .01:
            y = Vector((1,0,0))
        y.normalize()
        z = x.cross(y)
        rays = [y*cos(twist+tau*j/n)+z*sin(twist+tau*j/n) for j in range(n)]
        self.loft(([pt+x*h+v*r for v in rays] for h,r in profile),mat,
                  front=True,back=False,smooth=smooth)

    def stud(self, pt, axis, radius=.009, mat='cap', *, bolt=False, light=False):
        """Phosphate seat, turned washer and painted swage or locknut."""
        r = radius
        t = self.k.rng.uniform(-pi,pi)
        if light:
            # Low, closed cones where the head is smaller than two pixels.
            # Retain the radiused seat on the east side of cowl A.
            if self.parent.name.endswith('Fairing.A'):
                self.turn(pt,axis,[(-.002,r),(.0017,r),(.003,.66*r)],7,mat,t)
            else:
                self.turn(pt,axis,[(-.002,r),(.0028,.81*r)],7,mat,t)
        elif bolt:
            self.turn(pt,axis,[(-.003,1.55*r),(.11*r,1.50*r),(.24*r,1.35*r)],
                      12,['gasket','edge'],t,True)
            self.turn(pt,axis,[(.17*r,r),(.75*r,r),(.89*r,.83*r)],6,mat,t)
            self.turn(pt,axis,[(.84*r,.61*r),(.95*r,.52*r)],9,'turned',t)
        else:
            # No painted fillet at the bare hot-side swages.
            seat={'black':['gasket','satin'], 'satin':['turned','bearing'],
                  'bearing':['gasket','bearing'], 'turned':['gasket','alloy'],
                  'alloy':['gasket','turned']}.get(
                mat,['primer','fillet'])
            self.turn(pt,axis,[(-.002,1.36*r),(.0006,1.24*r),(.001,1.00*r),
                              (.29*r,.91*r),(.40*r,.55*r)],10,
                      seat+[mat,mat],t,True)

    def finish(self):
        if not self.v:
            return None
        keys = list(self.slots)
        o = self.k.mesh(self.label,self.v,self.f,self.k.p[keys[0]],self.parent)
        for mat in keys[1:]:
            o.data.materials.append(self.k.p[mat])
        o.data.polygons.foreach_set('material_index',self.idx)
        o.data.polygons.foreach_set('use_smooth',self.smooth)
        return o


def wiped(mat, amount, span, dim, seed=9):
    """Fine vertical wipe traces. Physical object coordinates keep them
    registered to the moving metal. Leave other departments' maps alone."""
    existing = set(bpy.data.images)
    assets.imperfect(mat,WIPE_MAP,amount=amount,scale_m=span,darken=dim,seed=seed)
    for im in set(bpy.data.images)-existing:
        im.name = 'STACK_Cleaning tracks'
    return mat


def paint(k):
    # Labels here are local material slots. Keep the shared palette on the
    # upper body, use different clears on roll paint, rub surfaces and rings.
    for name, label, hx, metal, rough, grain, depth in [
        ('white','S-IC warm alkyd',s.PORCELAIN,.075,.362,54,.00017),
        ('black','S-IC flat carbon',s.CARBON,.036,.456,68,.00017),
        ('lap','Aft seam • flexible enamel','D5D3C8',.112,.439,26,.00019),
        ('upset','Peened and spot primed','B6B5A7',.19,.536,65,.00028),
        ('putty','Swage filler','C9C5B5',.139,.562,95,.00029),
        ('bed','Squeezed sealant','797367',.054,.57,53,.00032),
        ('rivetLip','Coined lip','9C998B',.494,.369,72,.00031),
        ('cap','Overpainted fastener','D3D1C6',.232,.361,38,.00023),
        ('patch','Dull brush-in','BFBCB5',.051,.621,120,.00011),
        ('primer','Returned edge • undercoat','948975',.241,.53,67,.00026),
        ('fillet','Fillet cement','BFB8A6',.03,.61,43,.00033),
        ('gasket','Bedded joint','474541',.091,.657,60,.00018),
        ('bearing','Ground washers','A5A49D',.81,.302,92,.00020),
        ('pinend','Stud ends','716F67',.754,.364,75,.00025),
        ('shim','Chromate shim','918772',.602,.431,57,.00035),
        ('root','Seat reinforcement','C1BFB4',.484,.344,17,.00033),
        ('ring','Aft circumferential ring','B0B5B3',.77,.334,22,.00025),
        ('fresh','Replaced keepers','CFD0CB',.808,.257,36,.00014),
        ('alloy','Formed strap','A29F96',.76,.356,41,.00018),
        ('edge','Dressed steel','B1B1A8',.852,.284,63,.00011),
        ('turned','Turned ends','6E6D68',.819,.344,48,.00019),
        ('inconel','Shroud basal sections','736D66',.718,.398,31,.00049),
        ('heat','Steel honeycomb','625C54',.641,.464,10,.00069),
        ('satin','Chromated fastener','888273',.65,.338,87,.00016),
        ('water','Bleached run','D2CFC2',.113,.53,25,.00038),
        ('end','Deposited edge','A8A18B',.151,.59,45,.00011),
        ('scuff','Burnished return','8E826F',.817,.28,48,.00028),
        ('smokeplate','Fold • smokeplate','56524D',.599,.455,32,.00029),
        ('carbonlap','Fold • carbonlap','232326',.06,.43,32,.00029),
    ]:
        k.p[name] = k.mat(label,hx,metal,rough,noise=grain,bump=depth)
    # Tighter specular width on the ground land. A broad roughness
    # distribution here looked like flaking along the whole polished edge.
    for node in k.p['edge'].node_tree.nodes:
        if node.type=='MAP_RANGE':
            node.inputs[3].default_value=.224
            node.inputs[4].default_value=.344
    for slot,f,span,d in (('white',.23,1.76,.39),('black',.18,1.52,.14),
                       ('ring',.295,1.08,.44),('root',.31,.72,.47),
                       ('inconel',.32,1.42,.47),('heat',.25,1.56,.39)):
        wiped(k.p[slot],f,span,d)
    wiped(k.p['smokeplate'],.27,1.23,.41,seed=17)


def near_skin(k):
    """Radius the creases of the 224 formed ribs, retain exact sector
    boundaries and rib pitch from saturn()."""
    for o in k.collection.objects:
        sh = o.get('shared_name','')
        if sh.endswith('.Thrust skirt'):
            o.data.materials[0] = k.p['black']
            o.data.materials[1] = k.p['white']
            b = o.modifiers.new('STACK_Fold radius','BEVEL')
            b.width=.0042
            b.segments=4
            b.limit_method='ANGLE'
            b.angle_limit=.51
            b.harden_normals=True
        if sh.endswith('.Strake'):
            o.data.materials[0] = k.p['ring']
            for edge in o.data.edges:
                i,j=edge.vertices
                if abs(o.data.vertices[i].co.z-o.data.vertices[j].co.z)<.0001:
                    edge.use_edge_sharp=True
        if sh.endswith('.Thrust plate'):
            o.data.materials[0] = k.p['heat']
            k._bevel(o,.006)
        if '.Engine cowl' in sh and len(o.data.materials)==1:
            if o.bound_box[6][2] > 5.51 and o.bound_box[0][2] < 4.2:
                o.data.materials[0]=k.p['inconel']
            elif o.bound_box[6][2]<4.19:
                o.data.materials[0]=k.p['alloy']
        if '.Side plate' in sh:
            o.data.materials[0]=k.p['heat']


def lap_joints(k):
    # One longitudinal join per quadrant. Seat it in the flat between
    # long stringers. The horizontal tie at 6.79 runs over these flanges.
    sheet = Set(k,'Pressed splice lands • four quadrants')
    bolts = Set(k,'Interrupted lap rivets')
    rng=k.rng
    for q in range(LAPS):
        t = q*pi/2 - 5.268*PITCH
        sheet.plate((R+.0020,0,6.16),t,.066,1.247,.0047,.0006,'fillet')
        sheet.plate((R+.0042,-.002,6.168),t,.058,1.216,.004,.0011,'lap')
        sheet.plate((R+.0061,.015,6.158),t,.024,1.224,.003,.0008,'white')
        for i in range(16):
            if i in LAP_GAPS[q]:
                continue
            z=5.593+i*.076+rng.uniform(-.00126,.00126)
            y=(-.015 if i%2 else .0149)+rng.uniform(-.00110,.00110)
            pt=local(t,R+(.0042 if i%2 else .0061),y,z)
            if q==0:
                rivet(bolts,pt,polar(t,1),.0076,'cap',index=i)
            else:
                bolts.stud(pt,polar(t,1),.0077,light=True)
    # Fifth interrupted run just under the crown of the lower band.
    for i in range(-13,13):
        if i in LOWER_GAPS:
            continue
        t=PITCH*(i+.224)
        rivet(bolts,polar(t,R+.028,5.614),polar(t,1),.0084,
              'cap' if i<0 else 'black',index=i+28)
    sheet.finish()
    bolts.finish()


def gauge_change(k):
    """The upper lip of the thicker bottom sheet meets the top edge of
    the heel bed. A joggled lap is pressed around the crowns and down in
    the gutters. Leave the broad fields on either side of the seat plain.
    """
    run=Set(k,'Skirt • joggled lap at heel')
    fast=Set(k,'Skirt • staggered blind fasteners')
    seal=Set(k,'Skirt • squeezed fillets')
    rng=random.Random(SEED+220)
    Z=6.321
    # Each pair of points spans one tiny fillet on the pressed sheet.
    # Powerhead side laps enter the bedding of the doubler at each end.
    form=((-0.02,.0),(.016,.0034),(.104,.0246),(.14,.028),
          (.31,.028),(.346,.0246),(.434,.0034),(.47,.0))
    for i in range(-13,0):
        def section(q):
            u,h=q
            a=(i+u)*PITCH
            z=Z+(.00155 if i<-5 else 0)+rng.uniform(-.00025,.00025)*(-.25<u<.66)
            lip=.00257 if h>.003 else .0019
            return [polar(a,R+h+r,z+dz) for r,dz in
                ((-.0036,-.0038),(.00083,-.0034),(lip,-.0016),
                 (lip+.00046,.0001),(lip+.00010,.020),
                 (lip-.0008,.0218),(-.0032,.023))]
        # Along most of the crest the same continuous sheet crosses the
        # valley. Break only at the upright, where the halves tuck under.
        samples=[(-.061 if i==-5 else -.29,0)]+list(form)+[(.507 if i==-6 else .71,0)]
        run.loft(map(section,reversed(samples)),'lap',front=i in (-13,-5),back=i in (-6,-1))
        # Folded shade under the overlap. It is wider in the recesses.
        # The flat sheet itself remains unbroken underneath.
        for v in range(1,len(samples)):
            a,b=samples[v-1:v+1]
            j=len(run.v)
            for u,h in (a,b):
                z=Z+(.00155 if i<-5 else 0)
                run.v.extend([polar((i+u)*PITCH,R+h+.00076,z+dz)
                              for dz in (-.0056,-.0023)])
            run.face((j,j+2,j+3,j+1),'primer')
        if i in (-10,-3):
            continue
        t=(i+rng.uniform(.211,.239))*PITCH
        center=polar(t,R+.03065,Z+.010+rng.uniform(-.00115,.00115))
        rivet(fast,center,polar(t,1),rng.uniform(.0051,.0058),'cap',i+13)
        if i in (-9,-8,-5,-4):
            a=(i+.719)*PITCH
            p=polar(a,R+.00192,Z+.0098)
            axis=polar(a,1)
            # Two shallower recesses run into the vertical splice.
            fast.turn(p,axis,[(-.003,.008),(.00043,.0078),(.00086,.0061),
                (.00121,.0054),(.00133,.0033),(.00062,.0025)],14,
                ['bed','fillet','cap','putty','rivetLip'],rng.random(),True)

    # The nine visible squeezes sit proud of the narrow backing flange.
    # Each starts at a tooled-in end and feathers back into the long joint.
    a=-5.268*PITCH
    for j,(sgn,lo,hi) in enumerate(((-1,5.57,5.72),(-1,5.731,5.978),(-1,5.983,6.259),
            (-1,6.283,6.51),(-1,6.51,6.749),(1,5.56,5.87),(1,5.87,6.182),
            (1,6.194,6.372),(1,6.377,6.726))):
        w=rng.uniform(.0025,.005)
        y0=-.031 if sgn<0 else .027
        def squeezed(i):
            z=lo+(hi-lo)*i/15
            draw=(.7 if i in (0,15) else 1)*rng.uniform(.8,1.16)
            outside=y0+sgn*w*draw
            high=rng.uniform(.0019,.00256)
            pts=[local(a,R+r,y,z) for r,y in (
                (-.0013,y0-sgn*.0005),(-.0013,outside+sgn*.00043),
                (high*.40,outside),(high,y0+sgn*w*.53),(high+.0006,y0-sgn*.00052))]
            return pts if sgn>0 else pts[::-1]
        seal.loft(map(squeezed,range(16)),'fillet' if j%4 else 'primer',smooth=True)
    run.finish()
    fast.finish()
    seal.finish()


def heel_reinforcements(k):
    """Skin doubler behind each shoe. Stops at x=5.062 m, well inside
    the heel. Keep both die bores and the light path through them clear."""
    flanges = Set(k,'Foot • clipped reinforcement lands')
    fix = Set(k,'Foot • locking nuts')
    for deg in base.HOLD_ANGLES:
        a = radians(deg)
        z = base.CONTACT_Z+.202
        for x,w,h,d,bev,mat,c in ((5.055,.88,.655,.073,.003,'fillet',.081),
                                  (5.062,.862,.637,.016,.003,'root',.074)):
            flanges.plate((x,0,z),a,w,h,d,bev,mat,c)
        for sign in (-1,1):
            for dz in (-.192,-.101,.099,.191):
                pt=local(a,5.062,sign*.395,z+dz)
                if not deg:
                    seat_nut(fix,pt,polar(a,1),.0142)
                else:
                    fix.stud(pt,polar(a,1),.0142,'alloy',light=True)
            for y in (.088,.277):
                pt=local(a,5.062,sign*y,z+.286)
                if not deg:
                    seat_nut(fix,pt,polar(a,1),.0119)
                else:
                    fix.stud(pt,polar(a,1),.0119,'alloy',light=True)
    flanges.finish()
    fix.finish()


def retainers(k):
    shelf = Set(k,'Return tabs • eighteen panel ends')
    clips = Set(k,'Clips • formed strap pairs')
    pins = Set(k,'Clip pins')
    # Eighteen termination tabs on the lee faces, six per accessible arc.
    for i in range(PANEL_ENDS):
        a = ((i//6)+1)*pi/2+((i%6-3)*3+.225)*PITCH
        shelf.plate((R+.031,0,5.61),a,.052,.14,.024,.0026,'lap' if i%6<3 else 'black')
    for i in range(CLIP_PAIRS):
        q,slot=divmod(i,6)
        a=q*pi/2+((-9,-6,-3,3,6,9)[slot]+.21)*PITCH
        strap_pair(clips,pins,a,i)
    shelf.finish()
    clips.finish()
    pins.finish()


def boundary(k):
    laps = Set(k,'Aft ring • two rolled returns')
    # Ends folded into the plate. Cover the small offset between the
    # honeycomb base and the thrust skirt, without lowering the plate.
    for profile,mat in (
        ([(5.005,5.078),(5.036,5.078),(5.068,5.094),(5.072,5.112),
          (5.070,5.131),(5.012,5.133)],'inconel'),
        ([(5.067,5.126),(5.077,5.126),(5.081,5.130),(5.081,5.157),
          (5.078,5.161),(5.07,5.161)],'edge'),
        ([(5.02,5.521),(5.079,5.521),(5.081,5.534),(5.078,5.549),
          (5.064,5.558),(5.02,5.558)],'alloy')):
        for q in range(4):
            a=q*pi/2
            laps.arc(a-.368,a+.368,profile,mat,64 if q==0 else 36)
    laps.finish()
    seal = Set(k,'Aft ring • scarf joints')
    for i in range(CAULK):
        a = (i//3)*pi/2+(-.213,-.047,.187)[i%3]
        if i<3:
            # The narrow joint covers go between the bolted pads. Keep
            # both edges clear of the washer even on the table side.
            a=(-8,-2,7)[i]*PITCH-.023/5.078
        w = k.rng.uniform(.00053,.00125)
        seal.arc(a-w,a+w,[(5.07,5.151),(5.076,5.151),(5.076,5.536),
                           (5.071,5.536)],'gasket',1)
        seal.plate((5.078,.023,5.342),a,.033,.372,.006,.001,'alloy')
    seal.finish()


def traces(k):
    """Uneven touch-ups and capillary tracks in the flats. These sit
    on the parent finish like paint, never bridged across a rib."""
    f=Set(k,'Laps • capillary tracks and wash lines')
    chip=Set(k,'Primer nicks and enamel dabs')
    polish=Set(k,'Contact scuffs • heatshield')
    rng=k.rng
    def brush(batch,a,r,z,dy,dz,mat,off=0.,lean=0.,dr=0.):
        n=13
        p=len(batch.v)
        for i in range(n+1):
            u=i/n
            w=(sin(pi*u)**.5+.12)*dy*.5*rng.uniform(.39,1.)
            y=lean*u+off+dy*rng.uniform(-.056,.056)
            for sign in (-1,1):
                batch.v.append(local(a,r+dr*u,y+w*sign,z+dz*u))
            if i:
                j=p+i*2
                face=(j-2,j-1,j+1,j)
                batch.face(face if dz>0 else reversed(face),mat)
    for i in range(RUNS):
        a=(-8.286,-7.302,-6.17,-4.285,-3.27,-2.296,-1.285,-5.32)[i]*PITCH
        h=rng.uniform(.135,.288) if i%2 else rng.uniform(.085,.156)
        z=6.755 if i%2 else 5.736
        r=R+.0001 if i<7 else R+.0046
        brush(f,a,r,z,rng.uniform(.003,.007),-h,'water',lean=rng.uniform(-.004,.003))
        if i<RUNOFF:
            brush(f,a,r+.00025,z-h+.003,.004,-.011,'end',off=.001)
    for i in range(TOUCHUPS):
        a=(-8,-8,-7,-6,-5,-4,-3)[i]*PITCH+.225*PITCH
        z=(6.683,5.579,5.594,6.695,5.571,6.476,5.625)[i]
        brush(chip,a,R+.02838,z,.019,rng.uniform(.017,.04),'patch',lean=.003)
    for i in range(CHIPS):
        a=(-8.1,-7.8,-6.7,-4.9,-3.2,-2.4)[i]*PITCH
        brush(chip,a,5.080,rng.uniform(5.529,5.532),
              rng.uniform(.004,.007),rng.uniform(.005,.012),'primer',
              lean=rng.uniform(-.013,.018),dr=.0018)
    for i in range(SHIELD_SCUFFS):
        a=(-.205,-.172,-.04,.058)[i]
        for j in range(2+i%3):
            brush(polish,a,5.08125,5.134+i*.004+rng.uniform(-.003,.003),
                  rng.uniform(.008,.037),rng.uniform(.001,.003),'scuff',
                  lean=rng.uniform(.008,.028),off=j*.004,dr=.00015)
    # Thin surface changes. Geometry casts light onto them but they must
    # not throw a separate, hard-edged shadow onto the substrate.
    for layer in (f,chip,polish):
        obj=layer.finish()
        if obj:
            obj.visible_shadow=False


def broken_edges(k):
    """Retain shared adhesion and every shedding key. Pick four weak spots
    at each collar to give their crumbling edges a scalloped thickness."""
    rng=k.rng
    for name,n,rows,*_ in s.ICE_BELTS:
        o=bpy.data.objects[base.STACK['stack_prefix']+'.'+name+'.Ice']
        v=o.data.vertices
        for j in range(FROST_BREAKS//len(s.ICE_BELTS)):
            offset=0 if j%2==0 else n*rows
            center=min(range(int(-n*.24+j*n*.09),int(-n*.16+j*n*.09)),
                       key=lambda x:v[offset+x%n].groups[0].weight)
            w=rng.randrange(4,10)
            for i in range(-w,w+1):
                pt=v[offset+(center+i)%n]
                f=1-abs(i)/(w+1)
                dy=1 if not offset else -1
                inward=v[offset+dy*n+(center+i)%n]
                limit=max((inward.co.z-pt.co.z)*dy*.65,0.)
                pt.co.z += dy*min(limit,f*rng.uniform(.015,.053))
                swell=1.+f*rng.uniform(.0005,.0021)
                pt.co.x *= swell
                pt.co.y *= swell
        o.data.update()


def bonded_rime(k):
    """Fine ice remains on the cold tank where an outer plate lets go.
    One continuous coat on the entire tank, independent of the paintwork
    below. Its base is translucent and smoother than the loose outer crust.
    No change to the adhesion bins or the moving masks."""
    m=k.mat('Bonded rime below fractured crust','D7D6CF',.018,.552,noise=12,bump=.0027)
    tree=m.node_tree
    bs=tree.nodes.get('Principled BSDF')
    tr=tree.nodes.new('ShaderNodeBsdfTransparent')
    tr.location=(30,-540)
    mx=tree.nodes.new('ShaderNodeMixShader')
    mx.location=(354,75)
    mx.inputs[0].default_value=.175
    tree.links.new(bs.outputs[0],mx.inputs[1])
    tree.links.new(tr.outputs[0],mx.inputs[2])
    out=tree.nodes.get('Material Output')
    out.location=(565,100)
    tree.links.new(mx.outputs[0],out.inputs[0])
    v,f=[],[]
    n=288
    for z in base.ICE_BELT:
        for j in range(n):
            v.append(polar(tau*j/n,base.VEHICLE_D/2+.0135,z))
    for j in range(n):
        nxt=(j+1)%n
        f.append((j,nxt,nxt+n,j+n))
    k.mesh('S-IC • thin adherent rime',v,f,m,k.sic,smooth=True)


def station_patches(k):
    """White patches under the dark numerals lie on the tank itself. Keep their axial
    position and angular centre even beside the raised cable fairings."""
    seen=set()
    rad=base.VEHICLE_D/2+.00125
    for o in k.collection.objects:
        if '.Station pad' not in o.get('shared_name',''):
            continue
        o.visible_shadow=False
        me=o.data
        if me in seen:
            continue
        seen.add(me)
        r=o.location.xy.length
        width=2*max(p.co.y for p in me.vertices)
        h=max(p.co.z for p in me.vertices)
        n=12
        coords=[]
        for j in range(n+1):
            t=width*(j/n-.5)/rad
            coords.extend([(rad*cos(t)-r,rad*sin(t),z) for z in (-h,h)])
        faces=[(j,j+2,j+3,j+1) for j in range(0,2*n,2)]
        me.clear_geometry()
        me.from_pydata(coords,[],faces)
        me.polygons.foreach_set('use_smooth',[True]*n)
        me.update()


def raceway_straps(k):
    """Dress both existing S-IC cable fairings. Lightly profiled end
    cheeks and inset fasteners at the splice covers in the long lens."""
    rng=random.Random(SEED+311)
    covers=[o for o in k.collection.objects if '.Fairing' in o.get('shared_name','')
            and o.parent.parent==k.sic and '.Conduit' in o.parent.name]
    for i,o in enumerate(covers):
        par=o.parent
        h=max(p.co.y for p in o.data.vertices)
        bottom=min(p.co.z for p in o.data.vertices)
        end=Set(k,'Conduit '+str(i+1)+' • foot seam and fasteners',par)
        for sign in (-1,1):
            # A shallow rebate running around the raked lower end.
            def section(dz):
                x=.010+min(.5,dz)*.26
                profile=[(-.022,h-.024),(.0017,h-.024),(.0054,h-.019),
                         (.0054,h-.010),(.0011,h+.001),(-.018,h+.001)]
                loop=[Vector((x+u,sign*y,bottom+dz)) for u,y in profile]
                return loop if sign>0 else list(reversed(loop))
            end.loft(map(section,(.011,.484,.516,.89)),'cap')
            for piece in par.children:
                if '.Splice' not in piece.get('shared_name','') or piece.location.z>22:
                    continue
                x=piece.location.x+max(v.co.x for v in piece.data.vertices)
                z=piece.location.z
                p=Vector((x,sign*(h-.031),z))
                end.turn(p,Vector((1,0,0)),[(-.004,.015),(.003,.014),(.006,.010)],
                         8,['alloy','satin'],rng.random())
        for z in (.116,.504):
            end.plate((.019+z*.26,0,bottom+z),0,2*h+.018,.039,.046,.0034,'cap')
        end.finish()


def lettering(k):
    """Conform the supplied glyph outlines to the cylinder and its welds.
    A transfer must not cast the shadows of a freestanding letter. Avoid
    operators changing selection, mode or the active layer in other packages.
    """
    import bmesh
    objs=[o for o in k.collection.objects if o.type=='FONT' and
          o.get('shared_name','').startswith(('STACK_SV.Ink','STACK_SV.Station'))]
    for o in objs:
        o['letter']=o.data.body
        o.data.resolution_u=9
    # L10 and L23 show substantial strokes in the upright lettering.
    # Keep the same outlines, transfer height, column width and pitch.
    # Even a tenth of a metre of red is barely one pixel in the wide.
    bpy.context.view_layer.update()
    native={o:((o.bound_box[0][1]+o.bound_box[6][1])/2,o.dimensions.y) for o in objs}
    widths={p:max(o.dimensions.x for o in objs if o.parent==p) for p in {o.parent for o in objs}}
    for o in objs:
        if '.Ink' in o.name:
            o.data.offset=(.0187 if o.parent==k.sic else .021)*o.data.size
    # Preserve shared objects in place, including parents, names and slots.
    bpy.context.view_layer.update()
    with bpy.context.temp_override(active_object=objs[0],object=objs[0],
             selected_objects=objs,selected_editable_objects=objs):
        bpy.ops.object.convert(target='MESH')
    for o in objs:
        o.data.name=o.name
        o.visible_shadow=False
        b=bmesh.new()
        b.from_mesh(o.data)
        lo,hi=min(v.co.y for v in b.verts),max(v.co.y for v in b.verts)
        width=max(v.co.x for v in b.verts)-min(v.co.x for v in b.verts)
        mid,h=native[o]
        squash=min(1.,widths[o.parent]/(width*o.scale.x))
        for v in b.verts:
            v.co.x*=squash
            v.co.y=mid+h*(v.co.y-(hi+lo)*.5)/(hi-lo)
        rad=base.VEHICLE_D/2
        seams=(13.56,16.89) if o.parent==k.sic else tuple(50.38+1.65*i for i in range(9))
        zbase=o.location.z
        bounds=[(min(v.co[axis] for v in b.verts),max(v.co[axis] for v in b.verts))
                for axis in (0,1)]
        def divide(axis,value):
            if bounds[axis][0]+.00001<value<bounds[axis][1]-.00001:
                p=Vector((0,0,0))
                p[axis]=value
                d=Vector((0,0,0))
                d[axis]=1
                bmesh.ops.bisect_plane(b,geom=list(b.verts)+list(b.edges)+list(b.faces),
                                      plane_co=p, plane_no=d, dist=.000004)
        dx=.125 if o.parent==k.sic else .15
        for j in range(-6,7):
            divide(0, j*dx)
        near=[z-zbase for z in seams if abs(z-zbase)<.78]
        for z in near:
            for h in (-.016,-.006,.006,.016):
                divide(1,z+h)
        paint_depth=.003 if '.Station' in o.name else .00145
        for v in b.verts:
            h=min((abs(z-v.co.y) for z in near),default=1)
            radius=rad+paint_depth+.0089*max(0,min(1,(.016-h)/.010))
            t=v.co.x*o.scale.x/rad
            v.co.z=radius*cos(t)-o.location.xy.length
            v.co.x=radius*sin(t)/o.scale.x
        b.normal_update()
        b.to_mesh(o.data)
        b.free()
        o.data.update()
        # A long, thin triangle in a glyph can smooth a weld glint across
        # the entire stem. Supply the local normals of the rolled substrate
        # and split the highlight at each rim of a raised girth weld.
        me=o.data
        nx=o.scale.x
        normals=[]
        for p in me.polygons:
            p.use_smooth=True
            delta=min((p.center.y-joint for joint in near),key=abs,default=1.)
            slope=math.copysign(.61,delta) if .006<abs(delta)<.016 else 0.
            for j in p.vertices:
                x,_,z=me.vertices[j].co
                a=math.atan2(x*nx,z+o.location.xy.length)
                normals.append(Vector((nx*sin(a),slope,cos(a))).normalized())
        me.normals_split_custom_set(normals)
        me.update()


def fin_marks(k):
    """A thin rolled border and lettering laid down on the tapered fin.
    Pitch the patch with the local titanium sheet to eliminate the air gap.
    Both fin faces have their own taper. Use the original station and size.
    """
    for parent in k.plates:
        border=Set(k,'Fin '+parent.name[-1]+' • transfer border',parent)
        for side in (-1,1):
            patch,letter=[next(o for o in parent.children if o.get('shared_name','').startswith('STACK_SV.'+label)
                              and o.location.y*side>0) for label in ('ID patch','Letter')]
            # Fit a plane to the two triangles across the 0.72 x 0.86 m field.
            x,_,z=patch.location
            if side<0:
                slope_x,slope_z=.0197,.0207
                h=.114-(x-6.26)*slope_x-(z-4.89)*slope_z
            else:
                slope_x,slope_z=.0184,.0254
                h=.0594
            rot=Vector((0,side,0)).rotation_difference(Vector((slope_x,side,slope_z)).normalized())
            center=Vector((x,side*(h+.0030),z))
            patch.rotation_euler=rot.to_euler()
            patch.location=center+rot@Vector((0,-side*.011,0))
            letter.rotation_euler=(rot@letter.rotation_euler.to_quaternion()).to_euler()
            letter.location=center+rot@Vector((0,side*.001,0))
            letter.data.resolution_u=8
            patch.visible_shadow=letter.visible_shadow=False
            # Thin printed return present on all faces, as on fin D.
            loops=[]
            for w,h in ((.357,.427),(.343,.413)):
                loops.append([center+rot@Vector((i*w,side*.00045,j*h))
                             for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))])
            border.loft(loops,'gasket',front=False,back=False)
        border.finish().visible_shadow=False


# Fairing coordinates local to a fin datum. The shroud is two cones about
# the outboard engine axis. Its back edge meets the honeycomb at 5.078 m.
def radius(z,upper=False):
    if upper:
        return 2.117-.867*(z-5.50)/3.82
    return 2.44-.316*max(z-4.18,0)/1.34


def point(a,z,dr=0.,upper=False):
    return Vector((M,0,0))+polar(a,radius(z,upper)+dr,z)


def root_angle(z):
    return math.acos((BACK_X-M)/radius(z))


def inner_angle(f,z):
    a=root_angle(z)
    return a+(tau-2*a)*f


def stitch(rail,angle,levels,w,thick,mat,upper=False):
    """Fold a narrow strip over a conical joint."""
    def section(z):
        a=angle(z)
        u=point(a,z,upper=upper)
        x=polar(a,1)
        y=polar(a+pi/2,1)
        return [u+x*r+y*d for r,d in [(-.003,-w),(thick*.68,-w),
                (thick,-w+.0017),(thick,w-.0017),(thick*.68,w),(-.003,w)]]
    rail.loft(map(section,levels),mat)


def skirt_closure(k,parent,id):
    """Close the open backs of the stock half fairings. Ribbed triangular
    end panels return to the shield above the engine discs. Keep the
    moving gimbal clear throughout, entirely outside R=2.2 about each F-1.
    """
    leaves=Set(k,'Heatshield '+id+' • aft returns',parent)
    edge=Set(k,'Heatshield '+id+' • sockets and ferrules',parent)
    screws=Set(k,'Heatshield '+id+' • swaged fixes',parent)
    side_plates=[o for o in parent.children if '.Side plate' in o.get('shared_name','')]
    for o in side_plates:
        sign=1 if o.data.vertices[0].co.y>0 else -1
        for p in o.data.vertices:
            x,_,z=p.co
            if z<4.14:
                z=4.115
            p.co=(x,sign*sqrt(radius(z)**2-(M-x)**2),z)
        if sign==-1:
            o.data.flip_normals()
        o.data.update()
        o.modifiers.new('STACK_Pressed sides','SOLIDIFY').thickness=.007

    n=N_SHIELD_LEAVES
    for i in range(n):
        material=('heat','inconel','heat','smokeplate','heat','inconel','smokeplate','heat','inconel')[i]
        def section(z):
            return [point(inner_angle((i+j/8)/n,z),z)
                    for j in range(9)]
        leaves.loft((section(z) for z in (4.114,4.18,4.63,UNDER+.018)),
                    material,smooth=True,close=False,front=False,back=False)
    # Narrow face seams, anti-chafe strip on each. Step down at the aft lap.
    for i in range(n+1):
        def a(z):
            return inner_angle(i/n,z)
        stitch(edge,a,(4.126,4.18,4.66,5.092),.021,.0042,'gasket')
        stitch(edge,a,(4.139,4.18,4.66,5.084),.0175,.0092,'inconel')
        for j in range(6):
            z=4.205+j*.153
            t=a(z)
            if id=='A' and i>=5:
                hot_fastener(screws,point(t,z,.009),polar(t,1,.236),i,j)
            else:
                screws.stud(point(t,z,.009),polar(t,1,.236),.0108,'satin',light=True)
    # Turned continuous lower edge, joining the ends of the shared front
    # and bridging onto the existing thermal disc. Leave no bright slit.
    profile=[(2.41,4.126),(2.443,4.101),(2.460,4.107),(2.442,4.163),
             (2.418,4.173),(2.41,4.173)]
    def ring(t):
        return [Vector((M,0,0))+polar(t,r,z) for r,z in profile]
    edge.loft((ring(pi/2+pi*j/RING_STEPS) for j in range(RING_STEPS,-1,-1)),'alloy')
    # Compression band completes the outboard seam at the top of the return.
    for sign in (-1,1):
        a=sign*pi/2
        stitch(edge,lambda z:a,(4.128,4.18,4.77,5.09,5.41),.028,.012,'inconel')
        for i in range(9):
            z=4.216+i*.142
            screws.stud(point(a,z,.012),polar(a,1,.22),.012,'satin',
                        light=id!='A' or sign==1)
    leaves.finish()
    edge.finish()
    screws.finish()


def shell_trim(k,parent,id):
    """Metal below, an exposed flange, then a quiet painted cowl.
    Alternating flush and countersunk hardware along the thermal seam."""
    ret=Set(k,'Shroud '+id+' • joints',parent)
    swages=Set(k,'Shroud '+id+' • fasteners',parent)
    slots=Set(k,'Shroud '+id+' • clamp lands',parent)
    for sign in (-1,1):
        for j in (10,24,34):
            phi=j*pi/RING_STEPS*sign
            accent='heat' if sign==-1 else 'smokeplate'
            stitch(ret,lambda z:phi,(4.146,4.18,5.455),.025,.0038,'gasket')
            stitch(ret,lambda z:phi,(4.151,4.18,5.45),.021,.0075,accent)
            for step in range(8):
                z=4.223+step*.162
                swages.stud(point(phi,z,.00745),polar(phi,1,.236),.010,
                            'satin',light=id!='A' or sign==1)
            # Rolled colours continue over the upper seams.
            enamel='lap' if sign>0 else 'carbonlap'
            stitch(ret,lambda z:phi,(5.495,9.17),.017,.0035,enamel,True)
            for step in range(17):
                z=5.629+step*.212
                swages.stud(point(phi,z,.0035,True),polar(phi,1,.222),.0093,
                            'black' if sign<0 else 'cap', light=True)
    # Three etched joints below the stiffening ring.
    for j,z in enumerate((4.202,5.365,5.568)):
        upper=j==2
        starts=range(-40,41,2) if j<2 else range(-39,40,2)
        for i in starts:
            if abs(i) <= 1 or abs(i) in (10,24,34):
                continue
            t=i*pi/RING_STEPS
            deep=id=='A' and i<-14
            mat=('satin' if not upper else 'cap' if i>=0 else 'black')
            r=.009 if upper else .012
            if id=='A' and not upper and i<0:
                # A few swaps on the hot flange. The dull seats break
                # the line of continuous reflections during the rise.
                mat=('bearing','satin','turned','satin','alloy','bearing','satin')[(i//2+j)%7]
                r*=1+.012*((3*i+j)%11-5)
            swages.stud(point(t,z,.0001,upper),polar(t,1,.228),r,mat,light=not deep)
    # Continuity strip at the joint of the two shells. Match both tapers.
    for i in range(-40,40,10):
        def loop(j):
            a=pi*j/RING_STEPS
            return [point(a,z,dr,top) for z,dr,top in
                    [(5.485,-.003,False),(5.486,.005,False),(5.517,.006,False),
                     (5.526,.007,True),(5.534,.003,True),(5.534,-.005,True)]]
        slots.loft((loop(j) for j in range(i+10,i-1,-1)),'turned')
    ret.finish()
    swages.finish()
    slots.finish()


def floor_shields(k):
    """Tie the flat lower plate to the four outboard heatshields.
    Small oblique splits at load transfer, broad bare expanses elsewhere."""
    rails=Set(k,'Underside • channel returns')
    join=Set(k,'Underside • lock rings')
    for h in range(4):
        a=h*pi/2
        for r,w,id in ((4.871,.041,'turned'),(4.487,.023,'smokeplate'),
                       (3.079,.029,'inconel')):
            rails.arc(a-.276,a+.276,[(r-w,UNDER+.006),(r-w,UNDER-.012),
                      (r-w+.004,UNDER-.016),(r+w-.003,UNDER-.016),
                      (r+w,UNDER-.012),(r+w,UNDER+.006)],id,38)
        for t in (-.225,-.065,.097,.229):
            angle=a+t
            rails.plate((4.997,0,UNDER-.0038),angle,.046,.019,1.938,.005,
                        'heat' if t>0 else 'smokeplate',.006)
            for r in (3.255,3.8,4.258,4.635):
                join.stud(polar(angle,r,UNDER-.0127),Vector((0,0,-1)),.016,
                          'satin',light=h!=0)
        for j in range(-11,12):
            t=a+j*.024
            join.stud(polar(t,4.871,UNDER-.016),Vector((0,0,-1)),.014,
                      'alloy',bolt=True,light=h!=0)
    rails.finish()
    join.finish()


def heatshield(k):
    for i,parent in enumerate(k.plates):
        id='ABCD'[i]
        skirt_closure(k,parent,id)
        shell_trim(k,parent,id)
    floor_shields(k)


class Finish:
    """Small node helpers. Distances in metres, local to the moving part."""
    def __init__(self,mat):
        self.tree=mat.node_tree
        self.bs=self.tree.nodes.get('Principled BSDF')
        self.coords=self.node('TexCoord',-2450,-1620).outputs['Object']
        self.next_y={}

    def node(self,kind,x,y):
        o=self.tree.nodes.new('ShaderNode'+kind)
        o.location=(x,y)
        return o

    def feed(self,socket,x):
        if isinstance(x,(int,float,tuple)):
            socket.default_value=x
        else:
            self.tree.links.new(x,socket)

    def math(self,op,*args,level=0,clamp=False):
        y=self.next_y.get(level,-1550)
        self.next_y[level]=y-208
        n=self.node('Math',-2040+168*level,y)
        n.operation=op
        n.use_clamp=clamp
        for i,v in enumerate(args):
            self.feed(n.inputs[i],v)
        return n.outputs[0]

    def streaks(self,scale,offset=0,detail=3.2):
        v=self.node('VectorMath',-2180,-2910-offset)
        v.operation='MULTIPLY'
        self.feed(v.inputs[0],self.coords)
        self.feed(v.inputs[1],scale)
        n=self.node('TexNoise',-1960,-2910-offset)
        n.inputs['Scale'].default_value=1.
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.62
        self.feed(n.inputs[0],v.outputs[0])
        return n.outputs[0]

    def falloff(self,h,center,half_width,level):
        d=self.math('SUBTRACT',h,center,level=level)
        a=self.math('ABSOLUTE',d,level=level+1)
        return self.math('MULTIPLY_ADD',a,-1/half_width,1,level=level+2,clamp=True)

    def bump(self,field,scale,x=-490,y=-2770):
        socket=self.bs.inputs['Normal']
        b=self.node('Bump',x,y)
        b.inputs['Strength'].default_value=.42
        b.inputs['Distance'].default_value=scale
        self.feed(b.inputs['Height'],field)
        if socket.is_linked:
            self.feed(b.inputs['Normal'],socket.links[0].from_socket)
        self.feed(socket,b.outputs[0])

    def rough(self,delta):
        r=self.bs.inputs['Roughness']
        src=r.links[0].from_socket if r.is_linked else r.default_value
        self.feed(r,self.math('ADD',src,delta,level=12,clamp=True))

    def tint(self,field,colour):
        inp=self.bs.inputs['Base Color']
        m=self.node('MixRGB',70,-1400)
        m.blend_type='MULTIPLY'
        self.feed(m.inputs[0],field)
        self.feed(m.inputs[1],inp.links[0].from_socket if inp.is_linked else tuple(inp.default_value))
        self.feed(m.inputs[2],colour)
        self.feed(inp,m.outputs[0])


def formed_enamel(k):
    """A thin spray coat over a press-braked sheet. More material and
    dull, streaked wash at inside radii, especially above the lower seal.
    The shape of the fold drives this, not ambient occlusion."""
    # Keep the fold shader local to these ribs.
    o=bpy.data.objects['STACK_SV.Thrust skirt']
    for idx,slot in enumerate(('black','white')):
        mat=k.p[slot].copy()
        mat.name=k._name('Pressed rib • '+slot)
        o.data.materials[idx]=mat
        g=Finish(mat)
        n=g.node('SeparateXYZ',-2260,-1550)
        g.feed(n.inputs[0],g.coords)
        x,y,z=n.outputs
        theta=g.math('ARCTAN2',y,x)
        cycles=g.math('MULTIPLY_ADD',theta,1/PITCH,.275,level=1)
        u=g.math('FRACT',cycles,level=2)
        e=g.math('SUBTRACT',u,.5,level=3)
        crest=g.math('ABSOLUTE',e,level=4)
        # Pressed channels. The wide valleys shelter the paint from the
        # final wipe. Most of the film drains into the two inside radii.
        fold=g.falloff(crest,.233,.124,5)
        rolled=g.falloff(crest,.104,.057,5)
        apron=g.falloff(z,5.553,.194,1)
        upper=g.falloff(z,Z_BAND-.031,.246,1)
        both=g.math('ADD',upper,apron,level=4)
        track=g.streaks((53.,53.,3.2),detail=3.8)
        grain=g.streaks((13.,13.,7.1),offset=446,detail=3.3)
        film=g.streaks((168.,168.,11.7),offset=915,detail=2.6)
        # Differences in the draw of adjacent sheets, and in the width of
        # the streaks running out from under the top fasteners.
        broad=g.math('MULTIPLY_ADD',grain,1.91,-.50,level=4,clamp=True)
        strand=g.math('MULTIPLY_ADD',film,2.25,-.72,level=5,clamp=True)
        worn=g.math('MULTIPLY_ADD',track,3.85,-1.438,level=6,clamp=True)
        dirt=g.math('MULTIPLY_ADD',worn,.69,.25,level=7)
        lay=g.math('MULTIPLY_ADD',both,.53,.092,level=6)
        weight=g.math('MULTIPLY_ADD',fold,.71,lay,level=8)
        sediment=g.math('MULTIPLY',dirt,weight,level=9)
        fine=g.math('MULTIPLY',strand,.165,level=6)
        pigment=g.math('MULTIPLY_ADD',broad,.21,fine,level=7)
        rag=g.math('MULTIPLY_ADD',rolled,.25,sediment,level=10)
        variable=g.math('ADD',pigment,rag,level=11,clamp=True)
        g.tint(variable,(.354,.333,.30,1) if idx else (.57,.53,.47,1))
        g.rough(g.math('MULTIPLY_ADD',worn,.188,-.062,level=8))
        # Slow creasing between fastenings and orange peel in the spray.
        g.bump(grain,.00235)
        g.bump(g.streaks((294.,294.,246.),1340,1.4),.000145,x=-230,y=-2770)
        g.bs.inputs['Coat Weight'].default_value=.085 if idx else .047
        g.bs.inputs['Coat Roughness'].default_value=.337 if idx else .365


def disc_segments(k):
    """Bottoms seen edge lit between the dark bells. Keep new pieces
    outside the feed and gimbal envelope. The small radial splits align
    with the shared expansion seams and stay quiet in the well."""
    for parent in k.plates:
        disk=next(o for o in parent.children if '.Engine seal' in o.name)
        segments=Set(k,'Seal '+parent.name[-1]+' • radial inserts',disk)
        locks=Set(k,'Seal '+parent.name[-1]+' • radial ties',disk)
        for j in range(N_DISK_PANELS):
            t=tau*j/N_DISK_PANELS
            w=pi/N_DISK_PANELS-.011
            mat=('smokeplate','heat','inconel','heat')[j%4]
            segments.arc(t-w,t+w,[(1.452,.017),(1.452,.009),(1.469,.005),
                   (2.284,.005),(2.299,.01),(2.299,.017)],mat,4)
            # Recess each head into the insert just inside the return.
            # The shared return already runs down to the Z4.10 boundary.
            locks.turn(polar(t,2.246,.005),Vector((0,0,-1)),
                       [(-.004,.028),(.009,.026),(.014,.022)],6,'satin',k.rng.random())
        segments.finish()
        locks.finish()
    # Centre engine access ring, filleted faces breaking up the flat plate.
    band=Set(k,'Central thrust shield • ring sections')
    for j in range(N_CENTRE_PANELS):
        t=tau*j/N_CENTRE_PANELS
        w=pi/N_CENTRE_PANELS-.0015
        band.arc(t-w,t+w,[(1.681,UNDER+.004),(1.681,UNDER-.017),
              (1.708,UNDER-.045),(1.897,UNDER-.045),(1.922,UNDER-.018),
              (1.922,UNDER+.004)],'smokeplate' if j%3==0 else 'inconel',5)
        for d in (-.082,.082):
            band.stud(polar(t+d,1.804,UNDER-.044),Vector((0,0,-1)),.031,'alloy',light=True)
        band.plate((2.203,0,UNDER-.0065),t+w,.045,.02,.29,.002,'heat')
    band.finish()


def fin_finish(k):
    """Blue sky on lightly wiped, rolled titanium with a rubbed trailing
    strip. Fine grain in the metal changes specular width at a grazing angle."""
    fin=k.p['sheet']=k.mat('Titanium cladding','ADB1AE',.758,.343,noise=6.0,bump=.0013)
    wiped(fin,.238,2.43,.28,seed=46)
    g=Finish(fin)
    g.bump(g.streaks((5.,18.,280.),detail=2.1),.00014)
    grain=g.streaks((3.6,15.,23.),offset=465,detail=3.1)
    shade=g.math('MULTIPLY_ADD',grain,.61,-.189,clamp=True)
    g.tint(shade,(.52,.486,.452,1))
    k.p['finEdge']=k.mat('Chisel edge','B0B3AD',.735,.312,noise=35,bump=.00059)
    k.p['finSeam']=k.mat('Fin • clean lap','858886',.67,.39,noise=74,bump=.00031)
    k.p['rivet']=k.mat('Flush countersinks','929491',.659,.334,noise=23,bump=.00029)
    for parent in k.plates:
        for o in parent.children:
            if o.type!='MESH':
                continue
            name=o.get('shared_name','')
            if '.Fin.' in name:
                o.data.materials[0]=fin
            if '.Spar' in name:
                o.data.materials[0]=k.p['finEdge']
            if '.Trailing strip' in name:
                o.data.materials[0]=k.p['inconel']


def fin_laps(k):
    """The A fin is the pale ground at right after lift. Fit flush joints
    on both real wedge faces, projecting the strips onto the local taper."""
    bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get()
    for parent in k.plates:
        letter=parent.name[-1]
        blade=next(o for o in parent.children if '.Fin.' in o.get('shared_name',''))
        body=blade.evaluated_get(dg)
        joins=Set(k,'Fin '+letter+' • scarfed joins',parent)
        countersinks=Set(k,'Fin '+letter+' • flush fixings',parent)
        for sign in (-1,1):
            high=letter=='A' and sign<0
            axis=Vector((0,sign,0))
            def land(x,z,h):
                flag,loc,_,_=body.ray_cast((x,sign,z),-axis)
                if not flag:
                    raise ValueError('Off titanium face at %.3f, %.3f'%(x,z))
                return loc+axis*h
            def strip(x1,z1,x2,z2,w,mat,h=.0021,n=8):
                d=Vector((x2-x1,z2-z1)).normalized()
                for i in range(n+1):
                    x,z=x1+(x2-x1)*i/n,z1+(z2-z1)*i/n
                    for sgn in (-1,1):
                        joins.v.append(land(x+sgn*w*d.y,z-sgn*w*d.x,h))
                    if i:
                        m=len(joins.v)
                        vs=(m-4,m-3,m-1,m-2)
                        joins.face(vs if sign<0 else reversed(vs),mat)
            def flush(x,z,r=.012):
                p=land(x,z,.00135)
                countersinks.turn(p,axis,[(-.002,r),(.001,.9*r)],7,'rivet',k.rng.random())
            # Forward cap strip exactly parallel to the leading spar.
            def top(x):
                return 8.62-(x-6.04)*2.27/3.56
            u,v=6.40,9.54
            strip(u,top(u)-.105,v,top(v)-.105,.054,'finEdge',n=20)
            strip(u,top(u)-.171,v,top(v)-.171,.0041,'finSeam',.0031,n=20)
            strip(6.67,5.47,9.55,5.47,.005,'finSeam')
            for x in (7.23,7.765,8.854,9.462):
                strip(x,5.474,x,top(x)-.17,.0032,'finSeam')
                if high:
                    z=5.563
                    while z<top(x)-.254:
                        flush(x+.024,z,.01)
                        z+=.139
            if high:
                for i in range(N_FIN_FIXINGS):
                    x=6.61+(9.50-6.61)*i/(N_FIN_FIXINGS-1)
                    flush(x,top(x)-.093)
                    if x>6.89:
                        flush(x,5.504,.0105)
                for i in range(19):
                    x=6.913+i*.140
                    countersinks.stud(Vector((x,.1045*sign,5.031)),axis,
                                      .013,'satin',light=True)
        joins.finish()
        countersinks.finish()


def retro_saddles(k):
    """Seat each original retro pod on its shroud. Match both roll
    colours. These solid motors are dormant during launch."""
    for parent in k.plates:
        caps=Set(k,'Retro • tapered saddles '+parent.name[-1],parent)
        for side in (-1,1):
            p=Vector((6.26,.32*side,7.86))
            d=Vector((-.62,0,2.31)).normalized()
            x=Vector((d.z,0,-d.x))
            y=Vector((0,1,0))
            enamel='carbonlap' if side<0 else 'lap'
            def bead(t,r):
                center=p+t*d
                return [center+r*(x*cos(tau*i/18)+y*sin(tau*i/18)) for i in range(18)]
            for t in (.038,.443,1.954,2.28):
                caps.loft((bead(t+h,r) for h,r in ((-.036,.172),(-.027,.184),
                            (.027,.184),(.036,.172))),enamel,smooth=True,front=False,back=False)
            spines=[]
            for t,w in ((-.229,.041),(-.183,.11),(-.07,.159),(.087,.179),(.58,.167),(2.01,.136)):
                center=p+d*t
                spines.append([center+x*h+y*sw*w for h,sw in
                              ((-.265,-1),(.035,-1),(.116,-.59),(.133,.06),
                               (.109,.66),(.035,1),(-.265,1))])
            caps.loft(spines,enamel)
        caps.finish()


# Fasteners at the base ring have 0.7 to 1.3 mm of steel per 4K pixel.
# The rest of the stacked vehicle keeps the lighter shared fasteners.
def seat_nut(batch,point,axis,r):
    """Reamed, chamfered washer with hexagonal locknut over a drawn stud."""
    rng=batch.k.rng
    orient=rng.uniform(0,tau)
    depth=rng.uniform(.965,1.045)
    batch.turn(point,axis,[(-.003,1.63*r),(.044*r,1.60*r),(.078*r,1.49*r),
                    (.187*r,1.47*r),(.233*r,1.398*r)],24,
               ['gasket','turned','bearing','edge'],orient,True)
    batch.turn(point,axis,[(.186*r,.94*r),(.285*r,1.02*r),(.734*r,1.02*r),
                    (.853*r,.901*r),(.864*r,.859*r)],6,
               ['turned','alloy','bearing','edge'],orient)
    batch.turn(point,axis,[(.811*r,.752*r),(.892*r,.713*r),(.903*r,.634*r),
                    (.900*r,.572*r)],18,['alloy','edge','turned'],orient)
    batch.turn(point,axis,[(.857*r,.563*r),(r*depth,.563*r),((depth+.047)*r,.51*r),
                    ((depth+.047)*r,.191*r),((depth-.005)*r,.111*r)],
                    16,['turned','edge','pinend','turned'],orient)


def ring_bolts(k):
    """Retain the original annular bolt pitch and hexes. Observe the
    slight differences in lock-up, washer temper and thread projection."""
    o=next(o for o in k.collection.objects if o.get('shared_name','')=='STACK_SV.Studs')
    mesh=o.data
    part=Set(k,'Aft • dished washers and milled flats')
    assert len(mesh.vertices)==12*N_RIB
    rng=random.Random(SEED+110)
    # Leave 4+ mm even where the table lip sweeps very close. Carry
    # shallow hexes through all four clearance slots on the rising rim.
    half=LOW_HEADS_PER_TABLE//2
    sites=list(range(-FASTENER_ARC//2,FASTENER_ARC//2))
    for q in range(1,len(base.HOLD_ANGLES)):
        mid=q*(N_RIB//4)
        sites.extend(range(mid-half,mid+half))
    for i in sites:
        # Width and position copied from the shared studs at Z=5.35.
        t=(i+.5)*PITCH
        twist=rng.random()*(pi/3)
        low=(i+half)%(N_RIB//4)<LOW_HEADS_PER_TABLE
        body=5.07625 if low else 5.079
        z=Z_RING+.020
        r=.013
        h=.00265 if low else .45*r
        index=12*(i%N_RIB)
        for d in range(2):
            for j in range(6):
                a=twist+j*tau/6
                mesh.vertices[index+6*d+j].co=local(t,body+(1 if d else -1)*h,
                                                    r*cos(a),z+r*sin(a))
        x=polar(t,1)
        if low:
            if i>=FASTENER_ARC//2:
                continue
            # Use the same shallow collar across the table sweep.
            p=polar(t,5.075,z)
            seat=.00028
            part.turn(p,x,[(-.002,.0187),(seat,.0184),(seat+.00057,.0178),
                           (seat+.00058,.0132)],16,
                         ['gasket','turned','bearing'],twist,True)
            part.turn(p,x,[(.00351,.01305),(.00491,.0115),(.00503,.01085),
                     (.00503,.0068),(.00449,.0057),(.00412,.0057)],6,
                     ['bearing','edge','alloy','pinend','gasket'],twist)
            continue
        p=polar(t,body,z)
        temper='bearing' if i not in (-8,-5,9) else 'satin'
        part.turn(p,x,[(-.0068,.0198),(-.0033,.0195),(-.0025,.0186),
                       (-.0012,.0185),(-.0008,.0176)],16,
                      ['gasket','turned',temper,'edge'],twist,True)
        part.turn(p,x,[(h-.0004,r+.00006),(h+.00094,r*.899),(h+.00138,r*.803)],
                  6,['edge',temper],twist)
        step=rng.uniform(.00191,.0033)
        part.turn(p,x,[(h+.00079,.0086),(h+.00153,.00835),
                 (h+.00176,.00734),(h+step,.0072),(h+step+.0006,.00641)],
                 14,[temper,'turned','edge','pinend'],twist,True)
    mesh.materials[0]=k.p['turned']
    mesh.update()
    part.finish()


def caulking(k):
    # A compressed backing line and edge burr at the east attachment. Small
    # step differences show where the shims were ground in assembly.
    part=Set(k,'Foot • seat shims')
    z=base.CONTACT_Z+.202
    for x,w,h,d,b,m,c in ((5.048,.884,.659,.0135,.00165,'shim',.082),
                           (5.056,.877,.651,.0018,.00065,'bearing',.081),
                           (5.057,.875,.648,.00118,.00033,'gasket',.079)):
        part.plate((x,0,z),0,w,h,d,b,m,c)
    part.finish()


def rivet(batch,p,x,r,coat,index=0):
    """Compressed fillet, a narrow rolled rim and a low painted upset.
    The machining dimple survives where the last coat is thin. The same
    three random draws as the other runs keep all downstream seeds stable.
    """
    rng=batch.k.rng
    r*=rng.uniform(.912,1.089)
    h=rng.uniform(.85,1.13)*r
    t=rng.random()
    if coat=='black':
        lip,bedding,top='carbonlap','gasket','black'
    else:
        bedding='bed' if index%5 in (0,2) else 'rivetLip'
        lip='rivetLip' if index in (4,7,13,21,23,26) else 'fillet'
        top=('cap','putty','lap','upset','putty','lap','cap')[index%7]
    # Profile drawn from the surface out, in units of head radius.
    profile=[(-.002,r*1.38),(.037*h,r*1.35),(.056*h,r*1.09),
             (.183*h,r*.977),(.260*h,r*.79),(.272*h,r*.26)]
    if index in (4,7,13,21,23,26):
        profile.extend([(.25*h,r*.175),(.138*h,r*.13)])
        mats=[bedding,bedding,lip,top,top,top,lip]
    else:
        mats=[bedding,bedding,lip,top,top]
    batch.turn(p,x,profile,14,mats,t,smooth=True)


def strap_pair(clips,pins,a,i):
    """Two spring tabs from one pierced strip either side of the seam.
    The ends sit right down on the metal. Different draw on each bend."""
    for sign in (-1,1):
        rng=clips.k.rng
        t=a+sign*.00488
        z0=5.449+rng.uniform(-.0016,.0016)
        r0=5.075
        w=.00246
        mat='fresh' if (i,sign) in FRESH_STRAPS else ('bearing' if i%3==1 else 'alloy')
        if i<6:
            # The blank curves out on the first form and in on the return.
            def profile(j):
                d=abs(j)
                q=t+j*w
                lip=(.0063 if d<1 else .00533)+.00033*((i+sign)%3)
                cutoff=.0029 if d==1 else 0
                return [polar(q,r0+dr,z0+dz) for dr,dz in (
                    (-.001,-.047+cutoff),(.001,-.047+cutoff),(.0019,-.044+cutoff),
                    (lip-.00045,-.023),(lip,-.020),(lip,.018),
                    (lip-.00045,.022),(.00175,.041-cutoff),(.00074,.043-cutoff),
                    (-.001,.043-cutoff),(-.0008,.018),(.003,.014),
                    (.003,-.015),(-.001,-.020))]
            clips.loft(map(profile,(1,.889,0,-.889,-1)),mat)
            p=polar(t,r0+.0067,z0)
            pins.turn(p,polar(t,1),[(-.004,.0085),(.0008,.008),(.0017,.007),
                     (.0019,.0041),(.0008,.0031)],14,['gasket','bearing','alloy','pinend'],rng.random())
        else:
            clips.arc(t-w,t+w,[(5.071,5.397),(5.078,5.397),
               (5.083,5.422),(5.083,5.478),(5.078,5.493),(5.070,5.493)],mat,2)
            pins.stud(polar(t,5.083,z0),polar(t,1),.0072,'satin',light=True)


def transverse_tie(k):
    """Pressed flanges behind the roll paint at 6.79 m. Their steep
    returns seat against the valleys. Preserve the sector boundaries,
    stock diameter, axial height and tie object."""
    band=bpy.data.objects['STACK_SV.Strake.001']
    me=band.data
    n=len(me.vertices)//4
    assert n==192 and abs(me.vertices[0].co.z-Z_BAND+.039)<.0001
    # Reuse the exact angular break of the shared black/white stripe.
    mats=[p.material_index for p in me.polygons[:n]]
    profile=((-.039,5.026),(-.0375,5.052),(-.0360,5.0584),
             (-.0331,5.060),(-.0270,5.060),(-.0260,5.0595),
             (.0326,5.0595),(.0368,5.058),(.039,5.026))
    verts=[polar(tau*j/n,r,Z_BAND+h) for h,r in profile for j in range(n)]
    faces=[]
    for i in range(len(profile)-1):
        for j in range(n):
            a=i*n+j
            b=i*n+(j+1)%n
            faces.append((a,b,b+n,a+n))
    me.clear_geometry()
    me.from_pydata(verts,[],faces)
    me.polygons.foreach_set('material_index',mats*(len(profile)-1))
    for p in me.polygons:
        p.use_smooth=True
    for e in me.edges:
        u,v=e.vertices
        if u//n==v//n and u//n in (1,3,4,5,6):
            e.use_edge_sharp=True
    me.materials[0]=k.p['black']
    me.materials[1]=k.p['white']
    me.update()
    join=Set(k,'Skirt • fillets and overlap of hoop')
    for q in range(LAPS):
        a=q*pi/2 - 5.268*PITCH
        join.plate((5.05965,0,Z_BAND),a,.071,.069,.0043,.00038,'fillet')
        join.plate((5.0609,-.002,Z_BAND+.00065),a,.062,.066,.00285,.00082,'lap')
        join.plate((5.0625,.016,Z_BAND+.001),a,.026,.063,.0025,.00072,'white')
    join.finish()

    ties=Set(k,'Skirt • countersunk hoop rivets')
    # Two low peens at the splice and shallow coined heads on the outer
    # lands. One fastener for each loaded pad, colour carried across.
    rng=random.Random(SEED+123)
    for i in range(-14,12):
        a=(i+.224)*PITCH
        coat='white' if i<0 else 'black'
        seal='lap' if i<0 else 'carbonlap'
        # Allow for the chord of the band at the center of the seat.
        u=(a*n/tau)%1
        r=5.0595*cos(pi/n)/cos((2*u-1)*pi/n)
        z=Z_BAND+rng.uniform(-.00086,.00086)
        p=polar(a,r,z)
        ties.turn(p,polar(a,1),[(-.0011,.0090),(.00028,.00855),
                   (.00056,.00755),(.00105,.00686),(.00144,.00327)],
                   14,[seal,seal,coat,coat],rng.random(),True)
    for d,y in ((.016,.012),(-.013,-.014)):
        a=-5.268*PITCH
        rivet(ties,local(a,5.0625 if y>0 else 5.0609,y,Z_BAND+d),polar(a,1),.0062,'cap')
    ties.finish()


def root_flashing(k):
    """Rail at the intersection of the conical shroud and fluted barrel.
    Roll it under the edge at the wider foot, across all the valleys.
    Two radii completely determine each point of the compound curve.
    """
    # No projection onto engine hardware. Each sweep stays between the
    # barrel and its own cowl, terminating underneath the RP-1 joint.
    def cowl(z):
        if z<=9.32:
            return radius(z,True)
        if z<=11.77:
            return 1.25-.595*(z-9.32)/2.45
        return .655-.125*(z-11.77)/.23

    def at(r,d,z,sign):
        b=cowl(z)
        a=sign*math.acos((r*r-b*b-M*M)/(2*b*M))
        return Vector((M,0,0))+polar(a,b+d,z),polar(a,1,.222)

    heights=[5.486,5.525,5.75,5.98,6.25,6.54,6.75,6.83,7.2,7.75,8.34,
             8.87,9.18,9.32,9.82,10.30,10.64,10.93,11.19,11.42,11.58,
             11.69,11.77,11.815,11.864,TOP-.024]
    # Return from the base behind the heel of the flutes to a shallow lip.
    profile=((5.010,-.009),(5.093,-.009),(5.093,.0038),
             (5.089,.0079),(5.053,.0087),(5.027,.017),(5.010,.018))
    for parent in k.plates:
        let=parent.name[-1]
        boot=Set(k,'Shroud '+let+' • shaped root flashing',parent)
        for sign in (-1,1):
            enamel='carbonlap' if sign<0 else 'lap'
            def sweep(z):
                ps=[at(r,d,z,sign)[0] for r,d in profile]
                return ps if sign>0 else ps[::-1]
            boot.loft(map(sweep,heights),enamel)
            # Flush upset ends, darker at the junction to the ribbed wall.
            for j in range(16):
                z=5.652+j*.399
                p,x=at(5.073,.0081,z,sign)
                boot.stud(p,x,.0102,'cap' if sign>0 else 'black',light=True)
        boot.finish()


def cowl_coats(k):
    # The same two enamel colours as the skirt. Faint longitudinal set in
    # the sheet and moisture settled along the lip of the thermal break.
    for paint in ('white','black'):
        mat=k.p[paint].copy()
        mat.name=k._name('Formed cowling • '+paint)
        k.p['cowl'+paint]=mat
        g=Finish(mat)
        xyz=g.node('SeparateXYZ',-2270,-1540)
        g.feed(xyz.inputs[0],g.coords)
        z=xyz.outputs[2]
        base_edge=g.falloff(z,5.493,.227,1)
        step=g.falloff(z,9.19,.094,1)
        edges=g.math('ADD',base_edge,step,level=4)
        marks=g.streaks((41.,41.,4.4))
        runs=g.math('MULTIPLY_ADD',marks,1.54,-.37,clamp=True,level=4)
        fade=g.math('MULTIPLY_ADD',edges,.49,.045,level=5)
        g.tint(g.math('MULTIPLY',runs,fade,level=6),(.48,.423,.37,1))
        g.bump(g.streaks((7.1,7.1,2.3),offset=480,detail=2.),.0023)
        g.bump(g.streaks((217.,217.,171.),offset=945,detail=1.7),.000096,x=-270)
        g.bs.inputs['Coat Weight'].default_value=.093 if paint=='white' else .04
        g.bs.inputs['Coat Roughness'].default_value=.315
    for o in k.collection.objects:
        name=o.get('shared_name','')
        if '.Engine cowl' not in name:
            continue
        if len(o.data.materials)==2:
            o.data.materials[0]=k.p['cowlblack']
            o.data.materials[1]=k.p['cowlwhite']
        else:
            h=o.bound_box[6][2]-o.bound_box[0][2]
            if h<.095:
                # Flatter facets of folded bands at the cowl transitions.
                o.data.materials[0]=k.p['alloy']
                for e in o.data.edges:
                    a,b=e.vertices
                    if abs(o.data.vertices[a].co.z-o.data.vertices[b].co.z)<.0001:
                        e.use_edge_sharp=True


def hot_fastener(screws,p,x,i,j):
    """Flat swaged flange on the hot edge. A tiny tool socket splits the
    highlight. Retain assembly marks on a few of the seated washers."""
    twist=screws.k.rng.random()*pi/3
    mat=('turned','alloy','turned','bearing','satin','bearing','turned')[(i+2*j)%7]
    screws.turn(p,x,[(-.003,.0137),(.00015,.01335),(.0011,.0122),
                 (.00152,.0112)],13,['gasket',mat,'bearing'],twist,True)
    screws.turn(p,x,[(.0013,.0103),(.0029,.0103),(.0039,.0093),
                 (.0043,.0066),(.0044,.0055),(.0030,.0048)],
                 9,['turned',mat if (i+j)%3 else 'edge',mat,mat,'pinend'],twist)


def shield_finish(k):
    """Hot side of the brazed steel. Subtle telegraphing from beneath
    the face sheet, slightly different draw across individual panels.
    The backing is never open to view."""
    plate=bpy.data.objects['STACK_SV.Thrust plate']
    core=k.p['heat'].copy()
    core.name=k._name('Brazed steel • face sheet')
    plate.data.materials[0]=core
    g=Finish(core)
    cell=g.node('TexVoronoi',-1420,-2900)
    cell.voronoi_dimensions='2D'
    cell.feature='DISTANCE_TO_EDGE'
    cell.inputs['Scale'].default_value=39.
    cell.inputs['Randomness'].default_value=.57
    g.feed(cell.inputs['Vector'],g.coords)
    g.bump(cell.outputs[0],.00024,x=-720)
    g.bump(g.streaks((11.5,8.2,4.),detail=3.2),.0049)
    g.bump(g.streaks((225.,115.,210.),offset=498,detail=1.8),.00024,x=-240)
    marks=g.streaks((12.2,22.6,2.2),offset=960,detail=2.4)
    g.tint(g.math('MULTIPLY_ADD',marks,1.52,-.48,clamp=True),(.46,.395,.332,1))
    # Brushing across the returns. Taper into a duller band where their
    # folded edges meet the mating ring and thermal disc.
    for slot in ('heat','inconel','smokeplate'):
        g=Finish(k.p[slot])
        v=g.node('SeparateXYZ',-2240,-1460)
        g.feed(v.inputs[0],g.coords)
        z=v.outputs['Z']
        low=g.falloff(z,4.132,.107,0)
        top=g.falloff(z,5.492,.193,0)
        both=g.math('ADD',low,top,level=3)
        s=g.streaks((44.,44.,5.3),detail=3.)
        f=g.math('MULTIPLY_ADD',s,1.87,-.67,clamp=True,level=4)
        strength=g.math('MULTIPLY_ADD',both,.45,.136,level=4)
        g.tint(g.math('MULTIPLY',f,strength,level=5),(.45,.38,.35,1))
        g.bump(g.streaks((7.5,8.,3.6),offset=490,detail=2.7),.0049,x=-550)
        g.bump(g.streaks((12.,11.,410.),offset=990,detail=1.9),.000096,x=-258)


def edge_feet(k):
    """Tie the channel ends into the turn of the heel plate.
    Stay within the existing outside dimension of the heat shield."""
    feet=Set(k,'Underside • feet of the radial channels')
    for h in range(4):
        for t in (-.225,-.065,.097,.229):
            a=h*pi/2+t
            feet.plate((5.023,0,UNDER-.0055),a,.077,.021,.108,.0032,'smokeplate')
            feet.plate((5.019,0,UNDER-.0115),a,.072,.014,.092,.0038,'inconel')
            feet.stud(polar(a,4.97,UNDER-.018),Vector((0,0,-1)),.012,'satin',
                      light=h!=0)
    feet.finish()


def skirt_deposits(k):
    """Build a local three-channel material field on the developed length
    of the east sheets. A millimetre per sample. Deposit follows the shape
    of each washer, water runs down from the hoop, solvent clears narrower
    paths inside the runs. Red is residue, green polish, blue chalk bloom.
    """
    import numpy as np
    rng=np.random.default_rng(506882)
    u=rng.uniform
    size=2048
    # In millimetres along an arc at the nominal skin radius, from datum I.
    sheet=np.zeros((size,size,4),np.float32)
    sheet[:,:,3]=1.
    def lay(p,h,w,b,f):
        x,y=int(p)+1570,int(h)-5000
        i,j=max(0,int(x-w)),min(size,int(x+w)+2)
        a,c=max(0,int(y-b)),min(size,int(y+b)+2)
        if i>=j or a>=c:
            return
        X=np.arange(i,j,dtype='f')[None,:]-p-1570.
        Y=np.arange(a,c,dtype='f')[:,None]-h+5000.
        for index,field in enumerate(f(X,Y)):
            if field is not None:
                sheet[a:c,i:j,index]+=field

    def spot(p,h,w,b,amount,polish=0.,chalk=0.,slant=0.):
        def marks(x,y):
            r=((x-y*slant)/w)**2+(y/b)**2
            q=np.maximum(0,1-r)
            return q*amount,q*polish,q*chalk
        lay(p,h,w+abs(b*slant),b,marks)

    def print_ring(p,h,r,amount):
        # Slightly offset lower edge where the paint accumulated. Wipe
        # arcs are almost tangent to the heads left by the riveting die.
        dy=u(.3,2.9)
        bias=u(-.5,.5)
        def ring(x,y):
            d=np.sqrt((x-bias)**2+(y+dy)**2)
            falloff=np.maximum(0,1-np.abs(d-r)/(.68*r))
            scuff=np.maximum(0,1-np.abs(d-1.36*r)/1.37)
            hit=(.61-.29*y/r)
            return amount*hit*falloff,scuff*.21+falloff*.12,scuff*.18
        lay(p,h,2*r,2*r,ring)
        for _ in range(rng.integers(3,10)):
            d=u(1.14,1.64)*r
            t=u(0,tau)
            spot(p+d*cos(t),h+d*sin(t),u(.45,1.92),u(.55,1.52),u(.09,.46),.27)

    def rinse(p,h,length,w,amount,clean=False):
        # Gravity track with a wandering contact line. The centre is
        # washed back out and leaves a darker tide line on either side.
        n=int(length)+1
        def walk(stride):
            nodes=np.arange(0,n+stride,stride)
            return np.interp(np.arange(n),nodes,rng.standard_normal(len(nodes)))
        drift=walk(24)*1.04+walk(5)*.31+np.linspace(0,u(-2,2),n)
        wid=w*np.maximum(.24,1+walk(26)*.24+walk(4)*.087)
        wet=np.clip(.73+walk(36)*.25+walk(3)*.058,.06,1)
        def wash(x,y):
            t=(-y/length)
            idx=np.clip(-y.astype(int),0,n-1)
            slope=(.65+.35*np.cos(np.pi*t*.9))
            a=np.abs((x-drift[idx])/wid[idx])
            run=(t>=0)*(t<1)*np.minimum(1,(1-t)*12)*slope*wet[idx]
            tide=np.maximum(0.,1-2.7*np.abs(a-.88))
            middle=np.exp(-a*a*1.32)
            stain=run*(.56*tide+.37*middle+.30*np.exp(-.12*a*a))*amount
            return stain,run*middle*.5,(run*middle*.63 if clean else None)
        lay(p,h-length*.5,max(14,w*4),length*.51,
            lambda x,y:wash(x,y-length*.5))
    pitch=R*PITCH*1000
    for rib in range(-11,2):
        v=(rib+.224)*pitch
        for z in (6790,6331,5614):
            if ((z==5614 and rib in LOWER_GAPS) or
                (z==6331 and rib in (-10,-3,0,1))):
                continue
            print_ring(v,z,10.5 if z==5614 else 7.6,u(.25,.71))
        for edge in (rib+.44,rib+1.007):
            # Local dirt and rub at the two rolled corners.
            spot(edge*pitch,5561,u(6,17),u(22,77),u(.16,.32))
        if rib<0:
            print_ring((rib+.5)*pitch,5350,18.9,u(.37,.65))
            rinse((rib+.5)*pitch,5334,u(28,153),u(3.5,9.2),u(.24,.49))
        if rib in (-9,-6,-3):
            for shift in (-.174,.174):
                p=(rib+.21+shift)*pitch
                spot(p,5448,21.4,51.2,.29,.1)
                rinse(p+u(-8,8),5412,u(26,115),u(1.6,6.7),u(.18,.45))
    # The long pressed splice. Darker streaks are confined to its lower
    # and thinnest edge, short tool scrubs where the washer was pressed.
    joint=-5.268*pitch
    for side,d in ((-1,-31),(1,27)):
        for _ in range(22):
            spot(joint+d+side*u(0,4),u(5557,6751),u(3,9),u(8,68),u(.02,.17),u(0,.35))
    for i in range(16):
        if i in LAP_GAPS[0]:
            continue
        p=joint+(-15 if i%2 else 14.9)
        z=5593+i*76
        print_ring(p,z,10.3,u(.28,.62))
        if i in (3,4,7,11,12,15):
            rinse(p+u(-5,4),z-8,u(28,96),u(1.6,4.1),u(.35,.66))
    # Intermittent washing from the two upper laps, no general weathering
    # or frost on the warm thrust structure.
    for i in range(25):
        rib=rng.choice([-9,-8,-7,-6,-4,-3])
        frac=rng.choice([.044,.438,.68,.94])
        p=(rib+frac)*pitch+u(-4,4)
        h=6755 if i%3 else 6325
        rinse(p,h,u(102,538),u(1.7,9.6),u(.22,.62),i%3==1)
    for i in range(8):
        p=u(-1238,-412)
        h=u(5620,6693)
        for j in range(int(u(9,38))):
            spot(p+rng.normal(0,8),h+rng.normal(0,21),u(.47,1.75),u(.58,2.35),u(.08,.47))
    # Wiped arcs and nicks near the torqued seats and the skirt edge.
    for i in range(43):
        p=u(-1270,337)
        h=u(5110,5529)
        spot(p,h,u(2,17),u(1,3),u(.06,.35),u(.22,.75),u(.03,.27),u(-5,6))
    # Rub at the cropped heel. Oil migrates farther than the washer
    # contact. Stay shy of the dark well behind the pins.
    for side in (-1,1):
        for dz in (-192,-101,99,191):
            p=side*R*1000*math.atan2(.395,5.062)
            print_ring(p,6012+dz,24,u(.37,.71))
        for off in (.088,.277):
            p=side*R*1000*math.atan2(off,5.062)
            print_ring(p,6298,20,u(.25,.56))
        for _ in range(12):
            p=side*u(419,447)
            spot(p,u(5800,6241),u(6,21),u(13,68),u(.035,.15),u(.09,.25))
    for j in range(3):
        c=sheet[:,:,j]
        c*=rng.uniform(.73,1.28,size=c.shape).astype('f')
        np.clip(c,0,1,out=c)
    im=bpy.data.images.new(k._name('Assembly • wipe and deposit masks'),width=size,
                     height=size,alpha=False,float_buffer=False,is_data=True)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(sheet.ravel())
    im.update()
    im.pack()
    wall=bpy.data.objects['STACK_SV.Thrust skirt'].data.materials[1]
    for mat in [wall]+[k.p[slot] for slot in ('ring','lap','white','alloy','edge','root')]:
        g=Finish(mat)
        # Local polar coordinates, so the masks travel with the hardware.
        sep=g.node('SeparateXYZ',-1880,-4480)
        g.feed(sep.inputs[0],g.coords)
        a=g.math('ARCTAN2',sep.outputs[1],sep.outputs[0])
        coord=g.node('CombineXYZ',-1520,-4480)
        g.feed(coord.inputs[0],g.math('MULTIPLY_ADD',a,R/2.048,1570/size,level=1))
        g.feed(coord.inputs[1],g.math('MULTIPLY_ADD',sep.outputs[2],1/2.048,-5000/size,level=1))
        tex=g.node('TexImage',-1290,-4480)
        tex.image=im
        tex.extension='CLIP'
        g.feed(tex.inputs[0],coord.outputs[0])
        channels=g.node('SeparateXYZ',-916,-4480)
        g.feed(channels.inputs[0],tex.outputs[0])
        d,w,b=channels.outputs
        g.tint(d,(.138,.122,.108,1))
        g.tint(b,(1.36,1.35,1.32,1))
        g.rough(g.math('MULTIPLY_ADD',w,-.19,g.math('MULTIPLY',d,.125,level=9),level=10))
        g.bump(w,.000192,x=-480,y=-4490)


def bare_lands(k):
    """Scotch-bright wear where the aft splice rubs the rolled return.
    Hardware below the shoe must fit a very close sweep past the die."""
    mat=k.p['ring']
    g=Finish(mat)
    sep=g.node('SeparateXYZ',-2200,-5200)
    g.feed(sep.inputs[0],g.coords)
    z=sep.outputs[2]
    upper=g.falloff(z,5.524,.062,1)
    lower=g.falloff(z,5.158,.042,1)
    land=g.math('ADD',lower,upper,level=4)
    wiped=g.streaks((16.,16.,212.),offset=2410,detail=2.2)
    spread=g.streaks((13.4,12.,4.2),offset=2850,detail=3.25)
    wear=g.math('MULTIPLY_ADD',spread,2.2,-.555,level=5,clamp=True)
    weight=g.math('MULTIPLY_ADD',land,.69,.18,level=6)
    g.tint(g.math('MULTIPLY',weight,wear,level=7),(.29,.266,.224,1.))
    g.rough(g.math('MULTIPLY_ADD',wiped,.206,-.082,level=8))
    g.bump(wiped,.00031,x=-389,y=-5350)
    # A dull root below a bright rolled lip, flat seats let into the
    # gasket behind the six nearest pairs of clips.
    seat=Set(k,'Hoop • clamp beds and rubbed edge')
    for i in range(-3,3):
        a=.108*i
        seat.arc(a+.000092,a+.107908,[(5.071,5.5136),(5.0754,5.5136),(5.0766,5.516),
                 (5.0772,5.525),(5.071,5.525)],'shim' if i in (-3,0,1) else 'turned',16)
    for i in (-9,-6,-3,3,6,9):
        a=(i+.21)*PITCH
        for sign in (-1,1):
            ang=a+sign*.00488
            seat.plate((5.07552,0,5.449),ang,.0226,.080,.004,.00045,'shim',.0042)
    seat.finish()


def clinging_film(k):
    """Small runs of water retained on the rib faces. Under pressure
    and then during release the contact line overcomes its pinning.
    A wet tail and a convex advancing front are a single surface. No
    airborne drops here. The same shape keys evaluate on every farm node.
    """
    m=k.p['wetcrown']=k.mat('Residual wetting • meniscus','B9B7AB',.042,.122)
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Coat Weight'].default_value=.88
    bs.inputs['Coat Roughness'].default_value=.055
    bs.inputs['Coat IOR'].default_value=1.336
    rng=random.Random(SEED+79)
    # tangential index, origin and span on the sheet, width and timing.
    # Keep off the crests and lap. Draw the channel at its true chord.
    for i,(idx,top,span,half,t0,travel) in enumerate((
        (-7.345,6.292,.159,.0032,-.49,1.57),(-6.199,5.989,.142,.0026,.125,1.04),
        (-4.252,6.718,.217,.0034,-.96,1.34),(-4.354,5.981,.117,.00215,.33,.97),
        (-8.401,6.502,.091,.0028,-1.82,1.76),(-7.291,5.911,.209,.0021,-.48,1.92))):
        a=(math.floor(idx)+.725)*PITCH
        y0=(idx-math.floor(idx)-.725)*PITCH*R
        r=R*cos(.275*PITCH)
        # The leading bulb keeps its size, thinning slightly as the
        # trailing contact film consumes its volume.
        profile=[(0,.08,.015),(.072,.46,.049),(.179,.49,.065),(.274,.45,.077),
                 (.46,.63,.084),(.64,.53,.096),(.74,.49,.105),(.813,.58,.122),
                 (.911,.53,.168),(1.,.51,.20)]
        bend=[rng.uniform(-.22,.22)*half for _ in profile]
        shift=rng.uniform(-.62,.62)*half
        def surface(u):
            row=[(top-t*(.015+u*span),y0+shift*u*t+dy,w,d)
                for (t,w,d),dy in zip(profile,bend)]
            z,y,*_=row[-1]
            row.extend([(z-t*half,y,w*(1.-.2*u),d*(1.-.31*u)) for t,w,d in
                ((.71,.73,.36),(1.57,.986,.59),(2.43,1.09,.74),(3.02,.88,.54),
                 (3.47,.60,.38),(3.69,.28,.155),(3.737,.13,.046))])
            # Slight burial binds the wet edge to its coating.
            return [local(a,r+half*d*(1.-v*v)-.000025,y+half*w*v,z)
                    for z,y,w,d in row for v in (-1.08,-.74,-.38,.0,.38,.74,1.08)]
        v=surface(0.)
        f=[(j,j+7,j+8,j+1) for j in range(len(v)-7) if j%7!=6]
        ob=k.mesh('Film • adhering run %02d'%(i+1),v,f,m,k.sic,smooth=True)
        ob.visible_shadow=False
        ob.shape_key_add(name='STACK_Pinned')
        slide=ob.shape_key_add(name='STACK_Creep')
        for p,co in zip(slide.data,surface(1.)):
            p.co=co
        ob.data.shape_keys.name=ob.name
        for f,t in base.samples(0,base.N+2):
            def ease(v):
                v=max(0.,min(1.,v))
                return v*v*(3.-2.*v)
            u=(t-t0)/travel
            slide.value=.31*ease(u*2.9)+.17*ease((u-.28)*5.7)+.52*ease((u-.486)*1.94)
            slide.keyframe_insert('value',frame=f)


def rolled_panels(k):
    """Conical developed coordinates for the curved black and steel
    shroud. The flow off the seam runs down a generator, not through the
    cone. Alternate edge preparation where sheets share a joint.
    """
    # Only three base alloys carry the run marks on the aft section.
    # Make a local slot so the other hot fittings stay clean.
    lower={}
    for ob in k.collection.objects:
        orig=ob.get('shared_name','')
        if not ('.Engine cowl' in orig and len(ob.data.materials)==1 and
                ob.bound_box[6][2]-ob.bound_box[0][2]>1.2 or
                '.Side plate' in orig or '• aft returns' in ob.name):
            continue
        for j,src in enumerate(ob.data.materials):
            if src not in lower:
                mat=lower[src]=src.copy()
                mat.name=k._name('Outboard cladding • '+src.name[6:])
            ob.data.materials[j]=lower[src]
    for mat in [k.p['cowlblack'],k.p['cowlwhite']]+list(lower.values()):
        dark=mat==k.p['cowlblack']
        bare=mat in lower.values()
        g=Finish(mat)
        separate=g.node('SeparateXYZ',-2170,-4780)
        g.feed(separate.inputs[0],g.coords)
        x,y,z=separate.outputs
        phi=g.math('ARCTAN2',y,g.math('SUBTRACT',x,M),level=1)
        a=g.math('ABSOLUTE',phi,level=2)
        # Developed coordinates in metres at the basal radius.
        mapnode=g.node('CombineXYZ',-2110,-5180)
        g.feed(mapnode.inputs[0],g.math('MULTIPLY',phi,2.14,level=2))
        g.feed(mapnode.inputs[1],z)
        g.coords=mapnode.outputs[0]
        glaze=g.streaks((18.1,2.8,1.),offset=2665,detail=3.35)
        coat=g.streaks((59.,6.1,1.),offset=3010,detail=2.4)
        streaks=g.math('MULTIPLY_ADD',glaze,3.15,-1.13,level=3,clamp=True)
        bands=g.math('MULTIPLY_ADD',coat,3.76,-1.33,level=4,clamp=True)
        # Lower panel contact from the actual two nested joint tapers.
        s1=g.falloff(a,24*pi/RING_STEPS,.043,3)
        s2=g.falloff(a,34*pi/RING_STEPS,.063,3)
        scuff=g.math('ADD',s1,s2,level=6)
        root=g.falloff(z,5.489,.25,2)
        if bare:
            conv=g.falloff(z,4.147,.164,2)
            root=g.math('ADD',root,conv,level=5)
        # Shallow sheet to sheet variation, with a patch of rubbed
        # thinner paint near the foot where the technicians rested hands.
        mid=g.math('GREATER_THAN',a,24*pi/RING_STEPS,level=3)
        near=g.math('GREATER_THAN',a,34*pi/RING_STEPS,level=3)
        step=g.math('SUBTRACT',mid,near,level=4)
        dull=g.math('MULTIPLY_ADD',step,.141,.012,level=6)
        shade=g.math('MULTIPLY_ADD',root,.41,dull,level=7)
        val=g.math('MULTIPLY_ADD',scuff,.59,shade,level=8)
        tone=g.math('MULTIPLY_ADD',streaks,.67,.36,level=9)
        worn=g.math('MULTIPLY',val,tone,level=10)
        g.tint(worn,(.28,.205,.153,1.) if bare else (.54,.493,.471,1.))
        spread=g.math('MULTIPLY_ADD',bands,.162,-.072,level=7)
        bias=g.math('MULTIPLY_ADD',streaks,.089,spread,level=8)
        g.rough(g.math('MULTIPLY_ADD',val,.085,bias,level=9))
        # Long, minute ripples in raised sheet, tapering into
        # the narrow flange. Do not texture the painted checks heavily.
        g.bump(g.streaks((7.2,2.4,1.),offset=3430,detail=2.1),.0054 if bare else .0039,x=-480,y=-5220)
        if dark:
            g.bs.inputs['Coat Roughness'].default_value=.283
            g.bs.inputs['Coat Weight'].default_value=.056

    # The actual metal hoop is skived on the bottom and polished on the
    # raised land. The long bright patch is a reflection of the plume.
    band=k.p['alloy'].copy()
    band.name=k._name('Rolled band • turned lip')
    g=Finish(band)
    banding=g.streaks((21.,21.,161.),offset=2600,detail=2.4)
    g.bump(banding,.00029,x=-395,y=-4900)
    polish=g.math('MULTIPLY_ADD',banding,.958,-.32,clamp=True)
    g.rough(g.math('MULTIPLY_ADD',polish,.34,-.027,level=3))
    g.tint(polish,(.30,.258,.211,1))
    for ob in k.collection.objects:
        if '.Engine cowl' in ob.get('shared_name','') and ob.data.materials[0]==k.p['alloy']:
            ob.data.materials[0]=band


def hot_joints(k):
    """Hardware on the last face in the gate, the inboard quarter of
    the A heatshield. Doubler at the split between the half-discs,
    backing strip along the lip and recessed milled fasteners.
    """
    par=k.plates[0]
    seam=Set(k,'Heatshield A • formed corner seats',par)
    locks=Set(k,'Heatshield A • retaining plates',par)
    rng=random.Random(SEED+159)
    def radial(a,z,r,y=0):
        return point(a,z,r)+polar(a+pi/2,y)
    def pad(a,z,w,h,r):
        # Small recessed seat. The conical slope is built into point().
        def section(d):
            width=w*(.79 if abs(d)==1 else 1.)
            pts=[radial(a,z+h*d,r+u,v) for u,v in
                  ((-.005,-width),(.001,-width),(.0033,-width+.0042),
                   (.0033,width-.0042),(.001,width),(-.005,width))]
            return pts
        locks.loft(map(section,(-1,-.74,.74,1.)),'smokeplate')
    # Narrow folded flange with occasional raised keepers. Each buried
    # bottom edge lies inside the existing A panel, clear of the bell.
    for a,b in ((-2.747,-2.394),(-2.39,-2.09),(-2.086,-1.81),(-1.806,-1.575),
                (-1.57,-1.343),(-1.339,-.948),(-.943,-.561)):
        def angle(t):
            return [point(t,z,dr) for z,dr in
               ((4.143,-.008),(4.144,.0027),(4.157,.0049),(4.172,.0055),
                (4.183,.0032),(4.184,-.004))]
        n=15
        seam.loft((angle(a+(b-a)*i/n) for i in range(n,-1,-1)),'turned')
        for i in range(3):
            t=a+(.172+i*.332)*(b-a)
            p=point(t,4.164,.0051)
            locks.turn(p,polar(t,1),[(-.003,.014),(.0012,.0133),
                (.0017,.0112),(.0027,.0077)],9,['gasket','satin','turned'],rng.random())
    for j,a in enumerate((-2.413,-2.105,-1.801,-1.572,-1.335,-.943)):
        z=4.894 if j<3 else (4.855 if j==3 else 4.952)
        if j<3:
            a=inner_angle((6+j)/9,z)
        seat=(.0101 if j<3 else .01285 if j==3 else .0085)
        pad(a,z,.035,.048,seat)
        for dz in (-.027,.026):
            locks.turn(point(a,z+dz,seat+.003),polar(a,1,.236),
                       [(-.004,.011),(.002,.0108),(.0034,.0088),(.002,.0034)],
                       9,['gasket','bearing','satin'],rng.random())
    seam.finish()
    locks.finish()


def gimbal_rings(k):
    """Rolled compression lands on either edge of the four disc inserts.
    Recess the swages into the existing return, Z4.10 minimum, so no
    metal enters the free space around the insulated ducts.
    """
    steel=k.mat('Seal • heat tinted steel','9A9690',.703,.355,noise=23,bump=.0011)
    wiped(steel,.273,1.07,.67,seed=6)
    g=Finish(steel)
    grain=g.streaks((11.,9.,2.),detail=2.3)
    g.tint(g.math('MULTIPLY_ADD',grain,2.6,-.89,clamp=True),(.24,.197,.154,1))
    g.bump(grain,.009)
    # The alternating temper occurs at actual panel boundaries.
    g=Finish(k.p['smokeplate'])
    g.tint(g.math('MULTIPLY_ADD',g.streaks((5.,8.,8.),2400),1.173,-.37,clamp=True),
           (.51,.486,.467,1))
    rng=random.Random(SEED+553)
    n=96
    for parent in k.plates:
        hub=next(o for o in parent.children if '.Engine seal' in o.name)
        fix=Set(k,'Seal '+parent.name[-1]+' • embedded studs',hub)
        for o in hub.children:
            if '.Channel' not in o.get('shared_name',''):
                continue
            me=o.data
            inside=min(v.co.xy.length for v in me.vertices)
            outside=max(v.co.xy.length for v in me.vertices)
            profile=((inside,-.011),(inside+.012,-.0025),(outside-.011,-.0025),
                     (outside,-.011),(outside,.021),(inside,.021))
            pts=[polar(i*tau/n,r,z) for r,z in profile for i in range(n)]
            faces=[]
            for j in range(len(profile)):
                a,b=j*n,(j+1)%len(profile)*n
                for i in range(n):
                    m=(i+1)%n
                    faces.append((a+i,b+i,b+m,a+m))
            me.clear_geometry()
            me.from_pydata(pts,[],faces)
            me.materials[0]=steel
            me.materials.append(k.p['turned'])
            me.materials.append(k.p['bearing'])
            for j in range(n):
                me.polygons[j].material_index=2
                me.polygons[2*n+j].material_index=1
            me.update()
            for j in range(18):
                t=(j+.5)*tau/18
                p=polar(t,(inside+outside)*.5,-.0025)
                mat='satin' if j%5==1 else 'turned'
                fix.turn(p,Vector((0,0,-1)),[(-.002,.022),(.0055,.0189)],
                         7,mat,rng.random())
        fix.finish()


def first_barrel(k):
    """Vary only the paint on the fuel tank and between the two fluted
    sections. The circumferential welds and lettering are the existing
    survey geometry. Keep the launch vehicle new, especially above the
    hardware where there are no drips from servicing."""
    wall=bpy.data.objects['STACK_SV.RP-1']
    for idx in range(2):
        m=wall.data.materials[idx].copy()
        m.name=k._name('Fuel tank • '+('check','enamel')[idx])
        wall.data.materials[idx]=m
        g=Finish(m)
        sep=g.node('SeparateXYZ',-2310,-1950)
        g.feed(sep.inputs[0],g.coords)
        x,y,z=sep.outputs
        # Subtle ridges from preparing the girths for paint. Keep the
        # long offset axial joins out from under the upright red letters.
        hi=g.falloff(z,16.89,.072,1)
        lo=g.falloff(z,13.56,.089,1)
        seam=g.math('ADD',lo,hi,level=5)
        a=g.math('ARCTAN2',y,x)
        p=g.math('MULTIPLY_ADD',a,8./tau,.256,level=1)
        phase=g.math('FRACT',p,level=2)
        wave=g.math('SUBTRACT',phase,.5,level=3)
        ax=g.falloff(wave,0.,.016,4)
        score=g.falloff(wave,0.,.004,4)
        top=g.falloff(z,18.7,.36,1)
        foot=g.falloff(z,11.99,.36,1)
        sill=g.math('ADD',top,foot,level=5)
        weight=g.math('MULTIPLY_ADD',score,.185,.052,level=7)
        edge=g.math('MULTIPLY_ADD',sill,.59,weight,level=8)
        gap=g.math('MULTIPLY_ADD',seam,.31,edge,level=9)
        geo=g.math('MULTIPLY_ADD',ax,.179,gap,level=10)
        draw=g.streaks((2.6,2.6,1.17),detail=3.6)
        flags=g.streaks((11.4,11.4,1.8),offset=483,detail=2.8)
        body=g.math('MULTIPLY_ADD',draw,.605,-.194,level=5,clamp=True)
        broke=g.math('MULTIPLY_ADD',flags,2.51,-.539,level=6,clamp=True)
        spots=g.math('MULTIPLY_ADD',geo,broke,body,level=11,clamp=True)
        g.tint(spots,(.45,.426,.373,1.) if idx else (.538,.529,.509,1.))
        g.rough(g.math('MULTIPLY_ADD',draw,.37,-.178,level=7))
        g.bump(score,.0064)
        g.bump(draw,.013,x=-260)
    # Retain the transfer pigment. Slight changes in clear and pigment
    # density on the decal itself, with the two raised seams underneath.
    printmat=k.mat('Applied ink • first stage',s.LEGEND,.068,.404,noise=6.9,bump=.00061)
    g=Finish(printmat)
    soak=g.streaks((4.,8.,3.7),detail=2.7)
    g.tint(g.math('MULTIPLY_ADD',soak,.74,-.215,clamp=True),(.491,.424,.361,1.))
    for ob in k.collection.objects:
        if ob.get('shared_name','').startswith('STACK_SV.Ink') and ob.parent==k.sic:
            ob.data.materials[0]=printmat
    # Lock collars at the upper and lower intertank joints. The original
    # studs stay at their factory pitch. L10 catches the pale lock heads
    # against the black quadrant just above the engine fairings.
    collars=Set(k,'Intertank • keeper seats')
    rng=random.Random(SEED+597)
    for n,z,r in ((1,11.92,5.079),(2,18.694,5.075)):
        studs=bpy.data.objects['STACK_SV.Studs.%03d'%n]
        if abs(studs.data.vertices[0].co.z-z)>.02:
            continue
        for j in range(-62,31):
            t=(j+.5)*PITCH
            tone='root' if (j+n)%7 in (0,3) else 'bearing'
            collars.turn(polar(t,r,z),polar(t,1),
                        [(-.006,.0228),(.0021,.0216)],8,tone,rng.random())
    collars.finish()


def fractured_margins(k):
    """Differences in scattering between damp, adhering ice and porous
    outer plates. Use the original material masks on every cold stage,
    including sections nowhere near the flag positions."""
    names=[bpy.data.objects[base.STACK['stack_prefix']+'.'+belt[0]+'.Ice']
           for belt in s.ICE_BELTS]
    for mat in {o.data.materials[0] for o in names}:
        g=Finish(mat)
        crust=g.streaks((2.9,2.9,3.8),detail=2.74)
        p=g.math('MULTIPLY_ADD',crust,1.35,-.391,clamp=True)
        g.tint(p,(.854,.854,.846,1.))
        g.bump(crust,.017)
    # Groom the 12 existing edge notches, nearest the end collars, to
    # read as a few sharper flakes at the distance of the metric station.
    # No change in the adhesion field, topology, or mask modifier.
    for o in names:
        me=o.data
        z0=min(p.co.z for p in me.vertices)
        z1=max(p.co.z for p in me.vertices)
        for v in me.vertices:
            h=min(v.co.z-z0,z1-v.co.z)
            if h>.205:
                continue
            w=v.groups[0].weight
            if w<.26:
                lift=.013*min(1.,(.26-w)/.12)*(1.-h/.205)
                v.co.xy*=1.+lift/v.co.xy.length
        me.update()


def build():
    k=Kit(base.package('STACK'))
    paint(k)
    near_skin(k)
    formed_enamel(k)
    # East-facing frame of the hold-down and the lower band.
    lap_joints(k)
    gauge_change(k)
    heel_reinforcements(k)
    caulking(k)
    ring_bolts(k)
    retainers(k)
    boundary(k)
    traces(k)

    # Station marks, conformal paint and the cryogenic tanks.
    broken_edges(k)
    bonded_rime(k)
    fin_marks(k)
    station_patches(k)
    raceway_straps(k)
    lettering(k)

    # Keep the fairing surfaces local to their four shared datums.
    heatshield(k)
    transverse_tie(k)
    root_flashing(k)
    cowl_coats(k)
    shield_finish(k)
    edge_feet(k)
    disc_segments(k)
    fin_finish(k)
    fin_laps(k)
    retro_saddles(k)
    skirt_deposits(k)
    bare_lands(k)
    rolled_panels(k)
    hot_joints(k)
    gimbal_rings(k)
    first_barrel(k)
    fractured_margins(k)
    clinging_film(k)
