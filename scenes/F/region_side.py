"""Aberdeen. One inclined photometer at the dark end of the row of windows.

All points below are in metres relative to (ABER, 0, 0). In the optical frame
't' measures *back* from the pane and 'h' is normal to the photometer's lid.
The aft cloth face (+X) and the narrow end of the cup read in the first shot.
"""
import math
from math import sin, cos, pi, radians, sqrt
import random
import numpy as np
import bpy
from mathutils import Matrix, Vector
import base
import shared
import craft
import assets
import region_side_folds as folds

SEED = 37627
LATCH_SEED = SEED + 15
TILT = radians(25)
AIM = Vector(base.AIM_SIDE) - Vector((base.ABER, 0, 0))
BACK = Vector((0, cos(TILT), -sin(TILT)))
UP = Vector((0, sin(TILT), cos(TILT)))
AX = Vector((1, 0, 0))
Z = Vector((0, 0, 1))
DECK = base.FLOOR
TRACK = base.TRACKS[0]
PIVOT = AIM + .550 * BACK - .196 * UP
SIDES = (-1, 1)
FEET = (-.290, .290)
SHOES = (-.355, -.227, .227, .355)
PROTRACTORS = 2
DIVISIONS = 46
CUP_N = 80
FLUTES = 36
FASTENERS = 14
LATCH_HOLES = ((.205,.1735),(.236,.1705))  # t, absolute X at keeper face
LEADS = ((.089,.005),(.054,.006))
SEAM_PITCH = (148,194)
FERRULES = 3
HEMS = 2
TIES = 2
PRESS = (.167, .411, .656)
MENDS = ((.044, .102, 8), (.608, .690, 6))
NX, NY = folds.NX, folds.NY
# Refine the camera side to ~4 mm spacing for the smaller tension folds.
FACE_START, SPLITS = 52, 3
# Stage motion in local time, including lead-in and handles to f216.
AIR = ((-11,.55),(0,.05),(4,.095),(14,.99),(19,.83),(29,.05),(35,.17),
       (41,.11),(54,.70),(59,.63),(70,.20),(82,.49),(97,.12),(106,.86),
       (117,.32),(134,.05),(147,.51),(153,.38),(165,.94),(178,.21),
       (194,.55),(209,.10),(222,.69),(236,.20))


def point(x, t, h=0.):
    return AIM + x*AX + t*BACK + h*UP


class Station(shared._Build):
    def __init__(self):
        self.collection = bpy.data.collections.new("SIDE")
        bpy.context.scene.collection.children.link(self.collection)
        self.rng = random.Random(SEED)
        super().__init__('SIDE_27', (base.ABER,0,0), (0,0,0), 'Aberdeen', lights=False)

    def _add(self, name, data, parent):
        ob = bpy.data.objects.new('SIDE_' + name, data)
        self.collection.objects.link(ob)
        ob.parent = self.root if parent is None else parent
        return ob

    def prism(self, name, path, along, mat='rack', edge=.0012):
        """A prism with a CCW base as seen from the extruded end."""
        p = [Vector(a) for a in path]
        k = len(p)
        faces = [tuple(reversed(range(k))),tuple(range(k,2*k))]
        faces.extend((i,(i+1)%k,(i+1)%k+k,i+k) for i in range(k))
        return self.mesh(name, p + [a+Vector(along) for a in p], faces, mat, bevel=edge)

    def instrument(self, name, t0, t1, w, h0, h1, material, edge=.002, x=0):
        o = self.box(name, point(x,(t1+t0)/2,(h0+h1)/2),
                     (w,t1-t0,h1-h0), material, edge)
        o.rotation_euler.x = -TILT
        return o

    def bar(self, name, a, b, width, depth, mat='rack', edge=.0012):
        d = Vector(b)-Vector(a)
        ob = self.box(name, Vector(a)+.5*d, (width,depth,d.length), mat, edge)
        ob.rotation_euler = d.to_track_quat('Z','X').to_euler()
        return ob

    def edge(self, ob, amount=.0005, seg=2):
        b = ob.modifiers.new('SIDE_rolled', 'BEVEL')
        b.width, b.segments, b.harden_normals = amount, seg, True
        b.limit_method = 'ANGLE'
        return ob


def finishes(s):
    for key in ('rack','steel','alloy','rubber','loom','ink','gasket'):
        craft.vary(s.mat(key), hue=.009, value=.11, rough=.10, scale=9, seed=SEED%17)
    for tag, color, metal, rough in [
          ('Parkerized','#565754',.67,.44), ('Webbing','#C3B79A',0,.72),
          ('Cord','#675746',0,.69), ('Binding','#ADA590',0,.83),
          ('ClothTape','#D9CEB4',0,.46), ('HardRubber','#33312D',.03,.59),
          ('Nickel','#BAB6A6',.70,.32), ('BlueBlack','#495056',.51,.4),
          ('Drawn','#AAA9A1',.50,.4), ('Foam','#767167',0,.42),
          ('Waxed','#D2C59F',0,.59), ('Satin','#D1CDC2',.59,.28), ('FlexGrey','#BFBBA9',.02,.36),
          ('Pickled','#D5D4C8',.32,.40), ('IvoryPVC','#DAD4BA',.0,.42),
          ('Index','#AC9C71',.69,.4), ('Seal','#6D3024',.08,.48)]:
        m = base._mat('SIDE_'+tag,color,metal,rough)
        s.materials[tag] = craft.vary(m,hue=.011,value=.145,rough=.15,scale=18,seed=4)
    for key in ('Webbing','ClothTape','Binding'):
        surface_grain(s.mat(key),.00079,530,.51)
    surface_grain(s.mat('Foam'),.00054,385,.42)
    sleeve_finish(s)


def surface_grain(mat,height,scale,strength):
    """Fine relief on the smaller pieces of fabric and the moulded boot."""
    nt=mat.node_tree
    uv=nt.nodes.new('ShaderNodeTexCoord')
    uv.location=(-840,-780)
    grain=nt.nodes.new('ShaderNodeTexNoise')
    grain.location=(-630,-780)
    grain.inputs['Scale'].default_value=scale
    grain.inputs['Detail'].default_value=2.5
    bump=nt.nodes.new('ShaderNodeBump')
    bump.location=(-400,-780)
    bump.inputs['Distance'].default_value=height
    bump.inputs['Strength'].default_value=strength
    nt.links.new(uv.outputs['Object'],grain.inputs['Vector'])
    nt.links.new(grain.outputs['Fac'],bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'],craft.principled(mat).inputs['Normal'])


def sleeve_finish(s):
    """Faint turning marks on the two lands. Use the optical axis in metres
    so the grain follows their circumference right through the highlight.
    """
    m=base._mat('SIDE_Lathe','#ACA99F',.69,.36)
    s.materials['Lathe']=m
    nt=m.node_tree
    p=craft.principled(m)
    def node(kind,x,y):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    link=nt.links.new
    uv=node('TexCoord',-1220,-155)
    project=node('VectorMath',-1000,-280)
    project.operation='PROJECT'
    project.inputs[1].default_value=BACK
    link(uv.outputs['Object'],project.inputs[0])
    along=node('VectorMath',-777,-290)
    along.operation='SCALE'
    along.inputs['Scale'].default_value=17.
    link(project.outputs[0],along.inputs[0])
    vec=node('VectorMath',-560,-215)
    vec.operation='ADD'
    link(uv.outputs['Object'],vec.inputs[0])
    link(along.outputs[0],vec.inputs[1])
    hair=node('TexNoise',-338,-200)
    hair.inputs['Scale'].default_value=31
    hair.inputs['Detail'].default_value=2.2
    link(vec.outputs[0],hair.inputs[0])
    bump=node('Bump',-102,-262)
    bump.inputs['Distance'].default_value=.00013
    bump.inputs['Strength'].default_value=.26
    link(hair.outputs[0],bump.inputs['Height'])
    link(bump.outputs[0],p.inputs['Normal'])
    rough=node('MapRange',-110,180)
    rough.inputs['From Min'].default_value=.21
    rough.inputs['From Max'].default_value=.78
    rough.inputs['To Min'].default_value=.245
    rough.inputs['To Max'].default_value=.454
    link(hair.outputs[0],rough.inputs[0])
    link(rough.outputs[0],p.inputs['Roughness'])
    craft.vary(m,hue=.007,value=.11,rough=.078,scale=24,seed=5)


def fastener(s, p, n, radius=.007):
    p, n = Vector(p), Vector(n).normalized()
    s.edge(s.rod('Washer', p-n*.0008, p+n*.0013, radius*1.38,'steel',18),.00032,1)
    head = s.rod('Bolt', p+n*.0011, p+n*.0068, radius, 'alloy',6)
    for poly in head.data.polygons:
        poly.use_smooth = False
    head.rotation_euler.rotate_axis('Z',s.rng.uniform(0,pi/3))
    s.edge(head,.00062,1)
    s.rod('Stud',p+n*.0065,p+n*.008,radius*.5,'Parkerized',12)


def shoe(s, x, scuffed):
    """T-slot clamp on the one rail inside this bay."""
    s.box('Isolation',(x,TRACK,DECK+.0025),(.069,.061,.005),'rubber',.0017)
    s.box('TrackShoe',(x,TRACK,DECK+.0095),(.067,.059,.011),'Parkerized',.002)
    dx = math.copysign(.016, .290-abs(x)) * math.copysign(1,x)
    s.box('HeelBlock',(x,TRACK,DECK+.021),(.037,.034,.013),'steel',.0013)
    s.box('ClampToe',(x+dx*.77,TRACK,DECK+.033),(.056,.034,.012),'alloy',.0016)
    fastener(s,(x,TRACK,DECK+.039),Z,.009)
    if scuffed:
        for i in range(4):
            u = s.rng.uniform(-.024,.015)
            d = s.rng.uniform(.004,.014)
            s.line('ShoeRub',[(x+u,TRACK-.0294,DECK+.007+i*.0015),
                       (x+u+d,TRACK-.02965,DECK+.008+i*.0013)],
                   s.rng.uniform(.00024,.00065),'alloy')
        # Repeated contact with a spanner has exposed a broader patch on
        # the rolled front edge. A smaller scuff trails off towards the bolt.
        # Keep the exposed metal flush with the parkerized surface.
        vs,ff=[],[]
        for k in range(2):
            length=.030 if k==0 else .015
            offset=s.rng.uniform(-.009,.003)+.009*k
            rake=s.rng.uniform(-.002,.002)
            for i in range(10):
                u=i/9
                z=DECK+.0076+.0034*k+rake*(u-.5)+.00041*sin(18*u+k)
                half=(.00178 if not k else .00110)*(.21+.79*sin(pi*u))*s.rng.uniform(.5,1.25)
                for d in (-1,1):
                    vs.append((x+.03358,TRACK+offset+length*(u-.5),z+half*d))
                if i:
                    q=len(vs)-1
                    ff.append((q-3,q-1,q,q-2))
        s.mesh('ToeScuff',vs,ff,'Drawn')


def trolley(s):
    for i,x in enumerate(SHOES):
        shoe(s,x,i in (1,3))
    # Outriggers, flat webs, turned-up flanges. Leave dark air between them.
    for x in FEET:
        for y in (-.975,-.586):
            s.box('Heel',(x,y,DECK+.0075),(.081,.078,.015),'rubber',.003)
        s.box('CrossFoot',(x,-.782,DECK+.021),(.078,.461,.013),'rack',.0021)
        s.box('Return',(x,-.782,DECK+.043),(.045,.449,.034),'rack',.002)
    for j in SIDES:
        y = -.784 + j*.184
        s.box('LowerAngle', (0,y,DECK+.078), (.610,.006,.039),'rack',.0012)
        s.box('AngleToe', (0,y-j*.016,DECK+.062), (.610,.037,.006),'rack',.0011)
        s.box('UpperWeb',(0,y,-.346),(.520,.007,.052),'rack',.0014)
        s.box('UpperAngle',(0,y-j*.016,-.322),(.520,.038,.006),'rack',.0012)
        for k in SIDES:
            # Narrow face forward. Two feet on each end of the table.
            a = (.289*k,y-j*.017,DECK+.058)
            b = (.235*k,y-j*.017,-.327)
            s.bar('RakedStile',a,b,.034,.032)
            s.box('Cap',(.235*k,y-j*.017,-.315),(.041,.033,.008),'gasket',.0017)
        for z in (DECK+.085,-.344):
            fastener(s,(.284*j if z<-.5 else .237*j,y+j*.0035,z),(0,j,0))
            fastener(s,(-.284*j if z<-.5 else -.237*j,y+j*.0035,z),(0,j,0))
    s.bar('Brace',(-.263,-.591,-.650),(.215,-.591,-.353),.026,.014,'steel')
    for x,z in ((-.254,-.645),(.205,-.359)):
        fastener(s,(x,-.584,z),(0,1,0),.006)
    for j in SIDES:
        s.box('TrunnionSeat',(.217*j,-.784,-.303),(.069,.391,.018),'rack',.0025)


def angle_caps(s):
    """Two rounded shoes on the exposed bottom corners. An angle traps
    the rail under the lower casting. The aft shoe butts up to the lock ring.
    """
    for i,t in enumerate((.252,.554)):
        end=t+(.057 if i==0 else .053)
        s.instrument('RubPlate',t,end,.045,-.141,-.123,'Drawn',.0024,.159)
        s.instrument('Ear',t,end,.010,-.138,-.097,'Pickled',.0028,.178)
        t0=t+.019 if i==0 else end-.018
        p=point(.182,t0,-.114)
        s.edge(s.rod('KeeperBoss',p,p+.004*AX,.0104,'BlueBlack',20),.0009,1)
        s.edge(s.rod('QuarterTurn',p+.0035*AX,p+.006*AX,.0078,'Nickel',16),.0011,2)
        slot=s.box('Recess',p+.006*AX,(.00038,.010,.00175),'ink',.00014)
        slot.rotation_euler.x=.15 if i else -1.29


def flex(s):
    """A loop of grey flex from a bayonet under the filter cell.
    The cable has to reach at both ends of travel. Tuck the return under
    the bench and behind the port flange.
    """
    p=point(.116,.249,-.124)
    s.edge(s.rod('Bushing',p,p-.019*UP,.019,'BlueBlack',16),.0012,1)
    s.edge(s.rod('Jack',p-.017*UP,p-.036*UP,.015,'Pickled',20),.0018,2)
    s.edge(s.rod('GripRing',p-.020*UP,p-.029*UP,.016,'Parkerized',10),.00086,1)
    s.rod('Boot',p-.035*UP,p-.057*UP,.0108,'HardRubber',16,.0073)
    s.edge(s.rod('LockBand',p-.028*UP,p-.032*UP,.0152,'Nickel',24),.00067,2)
    s.rod('FerruleBoot',p-.051*UP,p-.066*UP,.0094,'IvoryPVC',20,.008)
    # Bent off the vertical by the weight of the loose lead.
    s.edge(s.rod('Ferrule',p-.0485*UP,p-.055*UP,.011,'Drawn',16),.00068,1)
    s.rod('CableSleeve',p-.063*UP,p-.085*UP,.0088,'IvoryPVC',16,.0077)
    q=Vector((.158,-.860,-.414))
    s.edge(s.rod('FlexReturn',q,q-Vector((0,.022,0)),.013,'Nickel',16),.0014,1)
    s.rod('StrainBoot',q-Vector((0,.019,0)),q-Vector((0,.049,0)),.010,'rubber',16,.0067)
    path=smooth_path([p-.054*UP,p-.088*UP,(.129,-1.126,-.052),
            (.160,-1.086,-.203),(.186,-1.044,-.297),
            (.185,-1.017,-.375),(.168,-.980,-.407),
            (.158,-.944,-.414),(.158,-.907,-.414)],5)
    wire=s.line('TiltLead',path,.0065,'FlexGrey')
    wire.data.bevel_resolution=1


def enclosure(s):
    """Stepped, light-tight case. The filter bulge supports a short high fold."""
    s.instrument('Case',.208,.615,.332,-.125,.126,'gasket',.009)
    s.instrument('FrontCasting',.197,.218,.340,-.130,.1332,'Parkerized',.004)
    s.instrument('Lid',.222,.610,.334,.122,.1370,'rack',.003)
    s.instrument('Filter',.272,.384,.251,.128,.1742,'gasket',.008,-.020)
    s.instrument('LockRing',.608,.624,.333,-.120,.124,'steel')
    s.instrument('Detector',.619,.744,.279,-.105,.10365,'ink',.009)
    s.instrument('Cap',.741,.756,.276,-.103,.10275,'Parkerized',.003)
    for j in SIDES:
        s.instrument('CornerRail',.235,.604,.014,-.118,-.097,'alloy',.002,.167*j)
    s.instrument('Underplate',.329,.665,.302,-.151,-.124,'steel',.0025)
    latch(s)


def latch(s):
    """Folded spring hasp behind the front casting. Seen beneath the cup."""
    h=-.102
    rng=random.Random(LATCH_SEED)
    for j in SIDES:
        path=[(.168,.194),(.172,.195),(.174,.200),(.174,.216),(.171,.227),
              (.171,.244),(.1685,.244),(.1685,.227),(.1715,.216),(.1715,.201),
              (.170,.197),(.160,.197),(.160,.194)]
        s.prism('Keeper',[point(x*j,t,h-.010) for x,t in path[::j]],
                .020*UP,'Satin',.00085)
        s.instrument('LockFoot',.223,.248,.004,-.115,-.089,'Parkerized',.001,.167*j)
        for t,x in LATCH_HOLES:
            p=point(x*j,t,h)
            a=AX*j
            s.edge(s.rod('LockWasher',p,p+.0016*a,.0078,'BlueBlack',20),.00044,1)
            s.edge(s.rod('LockBolt',p+.001*a,p+.0046*a,.0053,'Nickel',20),.0013)
            slot=s.box('DriverSlot',p+.0046*a,(.0004,.0083,.0014),'ink',.00015)
            slot.rotation_euler.x=rng.uniform(-1.32,1.32)


def optical_band(s,name,t,r,profile,material,n=80):
    """Turned moulding. The (radius, distance) profile runs from pane to bench."""
    vs,ff=[],[]
    for k,(dr,dt) in enumerate(profile):
        for i in range(n):
            a=math.tau*i/n
            vs.append(point((r+dr)*cos(a),t+dt,(r+dr)*sin(a)))
            if k:
                j=(i+1)%n
                b=k*n
                ff.append((b-n+i,b+i,b+j,b-n+j))
    return s.mesh(name,vs,ff,material,True)


def nose(s):
    s.rod('Taper',point(0,.064),point(0,.201),.054,'BlueBlack',64,.107)
    for t,l,r,mat in ((.070,.014,.066,'rubber'),(.093,.012,.072,'Drawn'),
                      (.159,.009,.099,'Drawn'),(.179,.020,.117,'ink')):
        s.edge(s.rod('Collar',point(0,t),point(0,t+l),r,mat,64),.0015)
    optical_band(s,'RetainingBand',.093,.072,
         [(-.0018,.0002),(.0004,.0002),(.0013,.0009),(.0017,.0020),
          (.0017,.0087),(.0012,.0095),(.0003,.010),(-.001,.010)],'Nickel')
    # Slip joint behind the boot. Two short cylindrical lands break up the
    # silhouette of the cone and take grazing reflections from the next pane.
    optical_band(s,'Slide',.108,.078,
         [(-.0083,0),(-.003,0),(-.001,.001),(-.0004,.002),(.0001,.005),
          (.0005,.012),(.0001,.013),(-.0001,.015),(.0005,.016),(.003,.024),
          (.003,.028),(.001,.029)],'Lathe')
    optical_band(s,'TurnedLip',.134,.082,
         [(-.003,-.002),(.001,-.002),(.0044,-.0009),(.005,.002),
          (.005,.007),(.0047,.008),(.003,.009),(-.001,.009)],'Lathe')
    optical_band(s,'WornRim',.134,.087,
         [(-.0012,0),(.0001,.001),(.0003,.002),(.00009,.0034),(-.0003,.004)],'Nickel')
    def mount(angle):
        return (Matrix.Rotation(-TILT,3,'X') @ Matrix.Rotation(-angle,3,'Y')).to_euler()
    # Lock screw for the sliding sleeve and the cut through its head.
    axis = AX*cos(.425) + UP*sin(.425)
    start = point(0,.1165)+axis*.077
    s.edge(s.rod('SlideLock',start,start+axis*.005,.0056,'Parkerized',20),.00074)
    slot=s.box('SawCut',start+axis*.005,(.00032,.009,.00165),'ink',.00009)
    slot.rotation_euler=mount(.425)
    for a in (.19,.30):
        normal = AX*cos(a)+UP*sin(a)
        tangent = -AX*sin(a)+UP*cos(a)
        p=point(0,.097)+normal*.077
        lug=s.box('ClampEar',p,(.010,.012,.004),'Nickel',.0009)
        lug.rotation_euler=mount(a)
        if a<.2:
            s.edge(s.rod('PinchScrew',p-tangent*.008,p+tangent*.015,.0024,'steel',16),.00035)
            s.edge(s.rod('ScrewHead',p-tangent*.009,p-tangent*.005,.0044,'alloy',16),.0005)
    # A paint witness runs over the lens-cell lock but stops at the shoulder.
    s.line('Lacquer',[point(.0988*cos(.42),t,.0988*sin(.42))
           for t in (.160,.164,.167)],.00148,'Seal')


def cup(s):
    """Rolled foam with the upper lip resting on the glass. The rubber
    leaves room to tilt at the bottom. A blind stop shields the detector.
    """
    section = [(.049,.087),(.057,.085),(.061,.079),(.061,.070),(.063,.065),
               (.065,.062),(.065,.045),(.067,.035),(.069,.033),(.070,.030),
               (.069,.028),(.065,.026),(.065,.023),(.069,.021),(.071,.017),
               (.071,.015),(.069,.011),(.064,.008),
               (.060,.001),(.053,.001),(.049,.004),(.047,.015),(.047,.067)]
    def lip(a,r,t):
        # Form the rolling folds at the throat before seating the lip.
        r+=ridge(t-.018,.014)*(.0011*cos(7*a+1.21)+.00074*sin(11*a+.96))
        t+=ridge(t-.029,.016)*(.0017*sin(5*a)+.0011*cos(8*a+.3))
        v = point(r*cos(a),t,r*sin(a))
        # A slight flare at the top of the cup takes up the rebate of
        # the inner pane. Seat the upper arc in the glass by ~0.4 mm.
        opening=fade((sin(a)-.38)/.58)
        v.z+=.00356*opening*ridge(t-.001,.013)
        ywall=max(AIM.y-.0025,-sqrt(base.RAD**2-v.z**2)+.003)
        v.y+=(ywall-AIM.y-UP.y*r*sin(a))*max(0,1-t/.069)**1.3
        seat=max(AIM.y-.00374,-sqrt(base.RAD**2-v.z**2)-.00664)
        v.y+=opening*((seat+.90*max(0,t-.001))-v.y)*ridge(t-.001,.021)
        return v
    vs = [lip(i*math.tau/CUP_N,r,t) for r,t in section for i in range(CUP_N)]
    ff = []
    for j in range(len(section)):
        k = (j+1)%len(section)
        for i in range(CUP_N):
            a = (i+1)%CUP_N
            ff.append((j*CUP_N+i,j*CUP_N+a,k*CUP_N+a,k*CUP_N+i))
    s.mesh('WindowCup',vs,ff,'Foam',True)
    optical_band(s,'BootRoll',.074,.066,
         [(-.002,-.004),(.0006,-.004),(.002,-.003),(.003,-.001),
          (.003,.003),(.002,.005),(-.0008,.006)],'HardRubber')
    s.rod('BlackStop',point(0,.047),point(0,.072),.051,'ink',48)
    # Mould split line on the uncompressed part of the boot.
    s.line('CuffSeam',[lip(i*math.tau/CUP_N,.065,.062)
           for i in range(CUP_N)],.00068,'HardRubber',True)
    tape(s,lip)


def tape(s,lip):
    """Adhesive linen across the mould seam, pressed over the boot roll."""
    n,k = 42,17
    profile=((.031,.070),(.033,.069),(.035,.067),(.045,.065),(.061,.065),(.065,.0637),
             (.068,.065),(.070,.0668),(.071,.068),(.073,.069),
             (.077,.069),(.079,.068),(.080,.0661),(.083,.066),(.084,.065))
    tv,ff = [],[]
    for i in range(n+1):
        u=i/n
        for j in range(k+1):
            v=j/k
            a = -.219+.443*u+.495*v+.005*sin(9*u+v)
            t = .0375+.0437*u-.004*v
            tear = .00092*sin(31*v+cos(v*13))+.00065*cos(71*v)+.0013*ridge(v-.4,.14)
            t += tear*(1-u)**8-.83*tear*u**10
            r = next(r0+(r1-r0)*(t-t0)/(t1-t0) for (t0,r0),(t1,r1)
                     in zip(profile,profile[1:]) if t0<=t<=t1)
            r += .00038+.0009*ridge(v-.114-.21*u,.071)+.00072*ridge(v-.67+.10*u,.086)
            r += .00077*ridge(t-.062,.00191)
            r += .0044*ridge(u,.123)*ridge(v-.862,.239)
            r += .0014*ridge(v-.72+.44*u,.052)*ridge(u-.18,.254)
            t -= .0064*ridge(v-.05,.184)*ridge(1-u,.112)
            # The torn corner of the adhesive has lifted from the foam.
            a += .052*ridge(v-.846,.172)*ridge(u,.11)
            tv.append(lip(a,r,t))
            b = len(tv)-1
            if i and j:
                ff.append((b-k-2,b-1,b,b-k-1))
    patch = s.mesh('CupTape',tv,ff,'ClothTape',True)
    sol = patch.modifiers.new('SIDE_tape','SOLIDIFY')
    sol.thickness,sol.offset=.00058,0


def protractor(s, j):
    _,b,c = PIVOT
    x = .239*j
    def polar(r, degrees, dx=0.):
        u = radians(degrees)
        return (x+j*dx,b+r*sin(u),c-r*cos(u))
    angles = range(-51,12,2)
    outline = [polar(.143,k) for k in angles]
    outline += [polar(.106,k) for k in reversed(angles)]
    s.prism('GraduatedSector',outline[::j],(.0052*j,0,0),'Pickled',.0008)
    ticks, ff = [], []
    for i in range(DIVISIONS):
        a = -i
        v = len(ticks)
        h = .015 if i%10==0 else .011 if i%5==0 else .006
        d = .26 if i%5==0 else .144
        ticks.extend([polar(r,u,.00534) for r,u in
                     ((.138,a-d),(.138,a+d),(.138-h,a+d),(.138-h,a-d))])
        ff.append(tuple(range(v,v+4))[::j])
    s.mesh('Divisions',ticks,ff,'ink')
    s.line('Baseline',[polar(.138,a,.00525) for a in range(-46,2)],.00031,'steel')
    for a in (-37,6):
        p = Vector(polar(.115,a,.005))
        s.edge(s.rod('Rivet',p,p+AX*(j*.002),.0036,'Parkerized',16),.00052)
    s.prism('Pointer',[polar(.024,-42,.0058),polar(.024,-8,.0058),
                       polar(.134,-math.degrees(TILT),.0058)][::-j],
                       (.002*j,0,0),'Index',.0004)


def control(s):
    """Brown-black ebonite lock on the accessible end of the trunnion."""
    # Dished washer between the steel bearing and handwheel. Its spun
    # bevel takes a crescent of window light above the dark cheek.
    profile=[(.247,.033),(.247,.048),(.248,.050),(.250,.050),
             (.2513,.0496),(.254,.047),(.2542,.045),(.2542,.041),
             (.253,.039),(.251,.034)]
    m=44
    vv=[PIVOT+Vector((x,r*cos(a*math.tau/m),r*sin(a*math.tau/m)))
        for x,r in profile for a in range(m)]
    faces=[(k*m+i,k*m+(i+1)%m,l*m+(i+1)%m,l*m+i)
           for k in range(len(profile)) for l in [(k+1)%len(profile)] for i in range(m)]
    washer=s.mesh('ThrustWasher',vv,faces,'Pickled',True)
    washer.data.materials.append(s.mat('Lathe'))
    for face in washer.data.polygons[3*m:6*m]:
        face.material_index=1
    vs,ff=[],[]
    n = FLUTES*4
    # Grip ridges fade out into rolled rims and a rubbed front face.
    profile = [(.247,.027,0),(.249,.0325,0),(.252,.035,0),
               (.254,.0355,.45),(.257,.0356,1),(.282,.0356,1),
               (.285,.0356,.6),(.287,.035,0),(.289,.034,0),
               (.291,.031,0),(.2914,.028,0),(.291,.026,0),(.2885,.024,0)]
    for k,(x,r,amp) in enumerate(profile):
        for i in range(n):
            a = math.tau*i/n
            radius = r-.00158*amp*(.5+.5*cos(a*FLUTES))**1.25
            vs.append(PIVOT+Vector((x,radius*cos(a),radius*sin(a))))
            if k:
                j=(i+1)%n
                b=k*n
                ff.append((b-n+i,b-n+j,b+j,b+i))
    s.mesh('Control',vs,ff,'HardRubber',True)
    s.edge(s.rod('Inset',PIVOT+.285*AX,PIVOT+.2915*AX,.0249,'Satin',48),.0017)
    # Short locking lever. A slight dogleg clears the flutes. The
    # ebonite finger piece stops above the graduated arc.
    centre=PIVOT+.297*AX
    axis=Vector((0.,-.792,-.610)).normalized()
    end=centre+.061*axis+.008*AX
    s.edge(s.rod('Boss',centre-.0065*AX,centre+.006*AX,.015,'Drawn',24),.0012,2)
    s.bar('LockLever',centre+.009*axis,end,.011,.010,'Pickled',.0024)
    s.edge(s.rod('HeelPin',end-.006*AX,end+.009*AX,.010,'Nickel',20),.001,1)
    s.edge(s.rod('Finger',end+.008*AX,end+.043*AX,.012,'HardRubber',24,.016),.003,2)
    s.edge(s.rod('Pin',centre+.005*AX,centre+.008*AX,.0077,'Parkerized',24),.0008)
    slot = s.box('Slot',centre+Vector((.008,0,0)),(.00019,.0106,.00145),'ink',.00006)
    slot.rotation_euler.x=-.4
    v = [PIVOT+Vector((x,-sin(a)*r,cos(a)*r))
         for x,r in ((.2872,.0351),(.2891,.0341),(.2912,.0311),(.2916,.0281))
         for a in (.274,.342)]
    paint = s.mesh('Witness',v,[(i,i+2,i+3,i+1) for i in (0,2,4)],'Index',True)
    sol = paint.modifiers.new('SIDE_ink','SOLIDIFY')
    sol.thickness=.00032
    sol.offset=0


def cradle(s):
    x0,y,z = PIVOT
    s.rod('Spindle',PIVOT-.251*AX,PIVOT+.265*AX,.024,'Parkerized',32)
    for j in SIDES:
        x = .206*j
        contour=[(x,-.959,-.298),(x,-.623,-.298),(x,y+.041,z+.016),
                 (x,y+.020,z+.036),(x,y-.022,z+.036),(x,y-.041,z+.012)]
        s.prism('Cheek',contour[::j],(.034*j,0,0),'rack',.003)
        s.instrument('Saddle',.458,.616,.047,-.221,-.14,'Parkerized',.003,.170*j)
        s.rod('Bearing',PIVOT+j*.192*AX,PIVOT+j*.248*AX,.041,'steel',36)
        protractor(s,j)
    control(s)
    cheek_brace(s)


def cheek_brace(s):
    """Local stiffener from the wheel boss to the bench flange. The
    port-side end of the flange stops short of the strap guide.
    """
    top=Vector((.244,-.805,-.128))
    foot=Vector((.244,-.681,-.279))
    along=(foot-top).normalized()
    width=AX.cross(along)*.018
    edge=[top-.010*along-width,foot+.006*along-width,
          foot+.006*along+width,top-.010*along+width]
    plate=s.prism('WebDoubler',[p-.0044*AX for p in edge],.008*AX,'Pickled',0)
    s.edge(plate,.0015,1)
    flange=s.box('AngleSeat',(.244,-.820,-.276),(.009,.195,.032),'Drawn',0)
    s.edge(flange,.0012,1)
    for i,p in enumerate([top+.010*along,top+.088*along,foot-.015*along,
                          Vector((.245,-.740,-.276)),Vector((.245,-.805,-.276)),
                          Vector((.245,-.891,-.276))]):
        seat=p+.0036*AX
        s.edge(s.rod('ThrustPad',seat-.0004*AX,seat+.002*AX,.013,
                     'Parkerized',12),.00046,1)
        head=s.rod('ClampNut',seat+.0018*AX,seat+.009*AX,.0096,
                   'Satin' if i in (0,3,5) else 'alloy',6)
        head.rotation_euler.rotate_axis('Z',.426+i*1.413)
        for f in head.data.polygons:
            f.use_smooth=False
        s.edge(head,.00082,1)


def smooth_path(control,steps=6):
    p = [Vector(control[0])] + list(map(Vector,control)) + [Vector(control[-1])]
    out = []
    for a,b,c,d in zip(p,p[1:],p[2:],p[3:]):
        # Tangent length bounded by the shorter span. The loop by a plug
        # can be many times longer than the first bit of straight cable.
        span = (b-c).length
        m0 = (c-a).normalized()*min(span, max(.004,(b-a).length))
        m1 = (d-b).normalized()*min(span, max(.004,(c-d).length))
        for i in range(steps):
            t = i/steps
            out.append(b+(c-b)*t*t*(3-2*t)+t*(1-t)*((1-t)*m0-t*m1))
    return out+[p[-1]]


def cable_loop(s,i,a,b,r):
    # Each plug has a straight tail in a sleeve. A continuously tangent U
    # below the tray gives the second lead the larger reserve of slack.
    def P(x,y,z):
        return Vector((x,y,z))
    upper = P(.204+i*.009,-.559+i*.045,-.211-i*.008)
    bend = P(.307+i*.033,-.600+i*.035,-.386-i*.02)
    nadir = P(.285+i*.027,-.686-i*.036,-.479-i*.069)
    tip = b+AX*.044
    t = a-UP*.038
    route=[t, t-UP*.094,upper-P(.082,.02,-.052),upper,
           upper+P(.082,.02,-.052),bend-P(.012,-.048,-.091),bend,
           bend+P(.012,-.048,-.091),nadir+P(.034,.031,0),nadir,nadir-P(.042,.038,0),
           tip+AX*.034,tip]
    path = [a]
    for k in range(0,len(route)-1,3):
        p,q,y,z = route[k:k+4]
        for v in range(14):
            t = v/14
            w = 1.-t
            path.append(w*w*w*p+3*w*t*(w*q+t*y)+t*t*t*z)
    path.extend([tip,b])
    s.line('Sense' if not i else 'Feed',path,r,'rubber' if i else 'loom')


def leads(s):
    s.box('Bridge',(0,-.784,-.330),(.410,.365,.013),'steel',.002)
    s.box('Ballast',(0,-.756,-.414),(.354,.210,.158),'Parkerized',.005)
    s.box('Sockets',(.178,-.756,-.425),(.016,.202,.132),'gasket',.002)
    for i,(x,r) in enumerate(LEADS):
        a = point(x,.707,-.103)
        b = Vector((.183,-.690-i*.044,-.424))
        cable_loop(s,i,a,b,r)
        s.edge(s.rod('Ferrule',b,b+AX*.028,.014,'alloy',20),.001)
        s.rod('Adapter',b+AX*.002,b+AX*.010,.017,'Parkerized',8)
        s.rod('StrainRelief',b+AX*.026,b+AX*.045,.011,'rubber',16,r)
        for k in range(3):
            x=.031+.004*k
            s.rod('Rib',b+AX*x,b+AX*(x+.002),.011-.0009*k,'HardRubber',16)
        if not i:
            s.edge(s.rod('Gland',a,a-UP*.024,.012,'steel',18))
        else:
            s.rod('Grommet',a,a-UP*.014,.013,'rubber',18,.008)


def fade(t):
    t=max(0.,min(t,1.))
    return t*t*(3-2*t)


def ridge(x,w):
    return math.exp(-(x/w)**2)


def cotton(s):
    # Coordinates in metres of fabric, locked to the warp and moving with it.
    mat=base._mat('SIDE_StoneCotton','#C7BDA7',0,.80)
    p=craft.principled(mat)
    p.inputs['Sheen Weight'].default_value=.17
    p.inputs['Sheen Roughness'].default_value=.78
    p.inputs['Specular IOR Level'].default_value=.26
    nt=mat.node_tree
    def node(kind,name,x,y):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        n.label=name
        return n
    def connect(source,target):
        nt.links.new(source,target)
    def mul(a,b,name,x,y):
        n=node('Math',name,x,y)
        n.operation='MULTIPLY'
        connect(a,n.inputs[0])
        if isinstance(b,(float,int)):
            n.inputs[1].default_value=b
        else:
            connect(b,n.inputs[1])
        return n.outputs[0]
    def noise(vec,scale,rough,detail,name,x,y):
        n=node('TexNoise',name,x,y)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=rough
        connect(vec,n.inputs[0])
        return n.outputs[0]
    def soften(sock,low,high,name,x,y):
        n=node('MapRange',name,x,y)
        n.inputs['From Min'].default_value=.18
        n.inputs['From Max'].default_value=.82
        n.inputs['To Min'].default_value=low
        n.inputs['To Max'].default_value=high
        connect(sock,n.inputs[0])
        return n.outputs[0]
    uv=node('TexCoord','Cut length',-1600,40).outputs['UV']
    # A few coarse slubs run with the yarn under the much finer grain.
    coord=node('VectorMath','Warp',-1360,120)
    coord.operation='MULTIPLY'
    coord.inputs[1].default_value=(53.,367.,1.)
    connect(uv,coord.inputs[0])
    slubs=noise(coord.outputs[0],1.,.61,3.2,'Spun cotton',-1110,80)
    warp=soften(slubs,.812,1.19,'Slubs',-880,50)
    # Use only the variation in the threads of the 271 mm photographed
    # swatch. Its dye is discarded, the colour comes from the calico.
    yarn=node('TexImage','Warp and weft',-1070,-902)
    yarn.image=bpy.data.images.load(assets.path('rough_linen','color'),check_existing=False)
    yarn.image.name='SIDE_Slubs'
    yarn.image.colorspace_settings.name='Non-Color'
    scale=node('VectorMath','Woven metres',-1350,-830)
    scale.operation='SCALE'
    scale.inputs['Scale'].default_value=1./assets.info('rough_linen')['size_m']
    connect(uv,scale.inputs[0])
    connect(scale.outputs[0],yarn.inputs[0])
    drift=node('MapRange','Yarn drift',-756,-823)
    drift.inputs['From Min'].default_value=.579
    drift.inputs['From Max'].default_value=.731
    drift.inputs['To Min'].default_value=.41
    drift.inputs['To Max'].default_value=1.59
    connect(yarn.outputs[0],drift.inputs[0])
    thread=mul(warp,drift.outputs[0],'Loom',-640,60)
    uneven=noise(uv,28,.66,5.,'Uneven nap',-1120,450)
    ground=soften(uneven,.87,1.14,'Nap',-880,405)
    body=mul(thread,ground,'Stone',-430,112)
    attr=node('Attribute','Handling',-905,741)
    attr.attribute_name='SIDE_handling'
    mix=node('MixRGB','Old ring',-610,617)
    mix.inputs[1].default_value=mat.diffuse_color
    mix.inputs[2].default_value=shared._linear('#79623C')
    connect(attr.outputs['Fac'],mix.inputs[0])
    dye=node('MixRGB','Undyed calico',-185,525)
    dye.blend_type='MULTIPLY'
    dye.inputs[0].default_value=1.
    use=node('Attribute','Handled edges',-890,1030)
    use.attribute_name='SIDE_wear'
    coal=node('MixRGB','Dry graphite',-410,812)
    coal.inputs[2].default_value=shared._linear('#504E48')
    connect(use.outputs['Fac'],coal.inputs[0])
    connect(mix.outputs[0],coal.inputs[1])
    connect(coal.outputs[0],dye.inputs[1])
    connect(body,dye.inputs[2])
    connect(dye.outputs[0],p.inputs['Base Color'])
    matt = node('Math','Dulled corners',-184,270)
    matt.operation='ADD'
    connect(soften(uneven,.68,.87,'Nap roughness',-440,375),matt.inputs[0])
    connect(mul(attr.outputs['Fac'],.30,'Rubbing',-437,782),matt.inputs[1])
    connect(matt.outputs[0],p.inputs['Roughness'])
    # At the slit distance individual yarns disappear but their clusters catch.
    micro=node('Bump','Underthread',-730,-493)
    micro.inputs['Distance'].default_value=.00038
    micro.inputs['Strength'].default_value=.42
    connect(drift.outputs[0],micro.inputs['Height'])
    bump=node('Bump','Shuttle',-456,-348)
    bump.inputs['Distance'].default_value=.00068
    bump.inputs['Strength'].default_value=.51
    connect(slubs,bump.inputs['Height'])
    connect(micro.outputs[0],bump.inputs['Normal'])
    rumple=node('Bump','Body',-126,-236)
    rumple.inputs['Distance'].default_value=.00135
    rumple.inputs['Strength'].default_value=.59
    connect(uneven,rumple.inputs['Height'])
    connect(bump.outputs[0],rumple.inputs['Normal'])
    connect(rumple.outputs[0],p.inputs['Normal'])
    s.materials['Cotton']=mat
    # Same warp across the turn-under. Keep the original UVs and yarns
    # moving with the binding, including the pressed-out part of the fold.
    edge=mat.copy()
    edge.name='SIDE_Foldback'
    edge.diffuse_color=shared._linear('#A49880')
    edge_dye=next(n for n in edge.node_tree.nodes if n.label=='Old ring')
    edge_dye.inputs[1].default_value=edge.diffuse_color
    s.materials['Foldback']=edge
    patch=mat.copy()
    patch.name='SIDE_Patch'
    patch.diffuse_color=shared._linear('#B2AA98')
    patch_dye=next(n for n in patch.node_tree.nodes if n.label=='Old ring')
    patch_dye.inputs[1].default_value=patch.diffuse_color
    s.materials['Patch']=patch
    # A little of the return from the pane penetrates a single layer of
    # calico. The doubled binding and the patch keep their original density.
    through=node('BsdfTranslucent','Light through cotton',305,-350)
    connect(dye.outputs[0],through.inputs['Color'])
    connect(rumple.outputs[0],through.inputs['Normal'])
    mix=node('MixShader','Single thickness',548,21)
    mix.inputs[0].default_value=.056
    connect(p.outputs[0],mix.inputs[1])
    connect(through.outputs[0],mix.inputs[2])
    out=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL')
    out.location=(780,21)
    connect(mix.outputs[0],out.inputs['Surface'])


def gather(u,v):
    """Creases from the near binding, a second set over the casting and
    a little ease in the cloth trapped at the back of the lid."""
    def gauss(x): return np.exp(-x*x)
    def tuck(across,along,width,span):
        # Unequal shoulders, the steep one falling into a narrow valley.
        a,b=across/width,along/span
        return (gauss(a)-.55*gauss((a-1.16)*1.1))*gauss(b)
    tie=folds.NEAR_TIE/NY
    d=.98-u
    # Warp drawn by the tape. The long fold follows the pull of the
    # tie, curving back towards the line of fall where it loses tension.
    h=.015*tuck(v-tie-.86*d+.35*d**2+.012*np.sin(18*d),d-.153,.030,.165)
    h+=.009*tuck(tie-v-.476*d+.016*np.sin(13*d),d-.115,.021,.122)
    h+=.0048*tuck(v-tie-.12*d-.004*np.sin(21*d),d-.077,.015,.081)
    h+=.0082*tuck(v-.556+.26*(u-.57)-.023*np.cos(15*u),u-.561,.021,.115)
    h+=.009*tuck(.81-v-.68*(u-.43)**2,u-.536,.029,.17)
    h+=.0071*tuck(u-.43-1.7*(v-.10)+.013*np.cos(29*v),v-.13,.034,.097)
    h+=.0078*tuck(.347-u+.67*(v-.292),v-.291,.034,.105)
    h+=.0045*tuck(u-.34+.84*(v-.62),v-.606,.036,.096)
    h+=.0016*gauss((u-.95)/.034)*np.sin(v*139+1.4*np.cos(45*v))
    return h


# Positions and cap heights of the two lid fasteners and the filter adjuster.
# The top corners of the casings also bear on the sheet.
CATCHES = ((.115,.243,.1370,.168,.0095),
           (.061,.339,.1742,.213,.0125),
           (.119,.566,.1370,.173,.0095))


def lid_posts(s):
    for x,t,h,cap,r in CATCHES:
        s.edge(s.rod('Post',point(x,t,h-.001),point(x,t,cap-.004),
                     r*.59,'BlueBlack',12),.0008,1)
        s.edge(s.rod('Grip',point(x,t,cap-.013),point(x,t,cap),
                     r,'Parkerized',16),.003,2)


def tent(pts,u,v):
    """Use the actual turned lands for the high spots. Let the unrestrained
    cloth soften into them over a few centimetres, pulling a little of the
    slack up out of the near curtain on both sides of the tallest post.
    """
    up=np.array(UP)
    optical=pts-np.array(AIM)
    t,h=optical@np.array(BACK),optical@up
    x=pts[:,:,0]
    for i,(xc,tc,_,top,r) in enumerate(CATCHES):
        a,b=x-xc,t-tc
        k=(.95,.88,.91)[i]
        distance=np.sqrt(a*a+(1.05*b)**2)
        # Keep the short edge on the top of the knob. Blend the outer foot
        # of each tension cone into the adjacent plane.
        dh=top+(.00125,.00146,.00355)[i]-h-k*np.maximum(0,distance-r-.006)
        dh=np.where(dh>=.014,dh,np.maximum(dh+.014,0)**2/.056)
        clip=np.clip((.363-abs(u))/.105,0,1)*np.clip((v-.115)/.071,0,1)
        dh*=clip*clip*(3-2*clip)
        h+=dh
        pts+=dh[:,:,None]*up
    return pts


def pull(u,v):
    """Broad diagonal creases from the two hoisted folds and shorter, dying
    ones where the lid and captive screws press into tight cotton.
    Heights in metres, distances and widths in pattern coordinates.
    """
    def vein(height,width,d,w,skew=1.):
        q=d/width
        return height*(np.exp(-q*q)-.52*np.exp(-((q-1.43*skew)*.89)**2))*np.exp(-w*w)
    # The pull of the two ties leaves two broad, slack folds. Keep
    # space between them for the slight twist as the air moves past.
    a=u-.78
    right=.574+.37*a+.165*a*a+.023*np.sin(9*a)
    left=.206+.48*a+.44*a*a-.014*np.sin(13*a)
    x=vein(.014,.039,v-left,(u-.753)/.206)
    x+=vein(.008,.023,v-.133+.30*(u-.72)-.019*np.sin(14*u),(u-.597)/.118,-1)
    x+=vein(.006,.037,v-.299+.22*(.823-u)+.015*np.cos(16*u),(u-.676)/.202,-1)
    x+=vein(.013,.039,v-.403+.82*(u-.744)+.027*np.cos(8*u),(u-.691)/.18)
    x+=vein(.009,.024,v-.38+.32*(u-.744)-.017*np.sin(12*u),(u-.554)/.122,-1)
    x+=vein(.011,.054,v-right,(u-.742)/.226,-1)
    x+=vein(.004,.035,v-.71+.49*a+.84*a*a-.013*np.cos(9*u),(u-.679)/.214)
    x+=vein(.009,.045,v-.803-.24*a+.26*a*a,(u-.721)/.174,-1)
    x+=vein(.009,.033,v-.915+.69*a+.18*a*a,(u-.842)/.118,-1)
    x+=vein(.009,.028,v-.617+.44*a+.016*np.sin(14*u),(u-.881)/.127)
    x+=vein(.009,.027,v-.213-.42*a+.023*np.sin(16*u),(u-.888)/.149)
    # Keep the doubled cloth pinched in the binding. Allow its outside
    # ridge to lie over the deep fold, with a slower change in the fall.
    x*=1.-np.exp(-((v-.438)/.095)**2-((u-.94)/.22)**2)
    x*=1.-np.exp(-((v-.86)/.07)**2-((u-.57)/.25)**2)
    # Breaks at the front casting, one returning around a post. Narrow the
    # ridges as they come over the top of the enclosure.
    y=vein(.008,.031,v-.162+.86*(u-.32),(u-.349)/.096)
    y+=vein(.009,.027,v-.256-.63*(u-.274)+.014*np.cos(21*u),(u-.30)/.12,-1)
    y+=vein(.011,.036,v-.421+.65*(u-.237),(u-.273)/.146)
    y+=vein(.010,.030,v-.500-.84*(u-.253)+.019*np.sin(15*u),(u-.345)/.174)
    y+=vein(.009,.042,v-.65-.35*(u-.281)+.015*np.cos(18*u),(u-.334)/.127,-1)
    y+=vein(.008,.036,v-.741+.67*(u-.386),(u-.433)/.102)
    # Do not press the underside through the case.
    return x, np.maximum(0,y)


def bias_cut(u,v):
    """Bias cut for access to the end of the detector. Keep the first
    and last few courses of the binding at their original spacing.
    """
    reach=np.clip((u-.20)/.76,0,1)
    reach=reach*reach*(3-2*reach)
    length=np.maximum(v-.665,0.)
    # Take up slack at the offset binding and clear the aft adjuster.
    # Shorten the original pattern while keeping the sewn edge continuous.
    takeup=.176*np.exp(-((v-.322)/.134)**2)+.216*np.exp(-((v-.754)/.125)**2)
    return u-reach*(takeup+.29*length*(1-np.exp(-length/.045))+.223*(length/.335)**3)


def trim(grid,u,v):
    # Sample the original fall on the shorter pattern. Cubic interpolation
    # avoids putting a kink across the cloth each time we cross a course.
    a=(bias_cut(u,v)+1)*NX/2
    i=np.minimum(a.astype(int),NX-1)
    t=(a-i)[:,:,None]
    g=np.pad(grid,((0,0),(1,1),(0,0)),mode='reflect',reflect_type='odd')
    p,q,r,s=(g[np.arange(NY+1)[:,None],i+k] for k in range(4))
    return q+.5*t*((r-p)+t*((2*p-5*q+4*r-s)+t*(3*(q-r)+s-p)))


def sculpt():
    """Set in three press lines across the slack and roll the old hem inward.
    Keep the strain diagonal at the two fastenings from the gravity solve.
    """
    pts = folds.settled()
    u, v = np.meshgrid(np.linspace(-1.,1.,NX+1),np.linspace(0.,1.,NY+1))
    pts=trim(pts,u,v)
    def smooth(x):
        x=x.clip(0,1)
        return x*x*(3-2*x)
    def gus(x, width):
        return np.exp(-(x/width)**2)
    # Soften only the fine crumpling on the upper surface.
    wt = (.11+.33*smooth((.64-np.abs(u))/.31))[1:-1,1:-1,None]
    for i in range(2):
        avg=.25*(pts[2:,1:-1]+pts[:-2,1:-1]+pts[1:-1,2:]+pts[1:-1,:-2])
        pts[1:-1,1:-1] += (avg-pts[1:-1,1:-1])*wt
    # The sewn-in weights resist tight reversals along the lower edge.
    stiff = (smooth((abs(u)-.85)/.14)*(.33+.59*gus(v-.44,.092)))[1:-1,:,None]
    for _ in range(4):
        pts[1:-1] += stiff * (.5*(pts[2:]+pts[:-2])-pts[1:-1])
    dv, du = np.gradient(pts,axis=(0,1))
    normal = np.cross(du,dv)
    normal /= np.linalg.norm(normal,axis=2,keepdims=True).clip(1e-7)
    height = np.zeros_like(u)
    for i,at in enumerate(PRESS):
        line = v-at+.026*u-.013*np.sin(3*u+1.76*i)
        height += (.0036*gus(line,.018)-.0019*gus(line+.022,.021))*(.75+.25*np.sin(5*u+4.*i))
    height *= 1.-.87*gus(u,.42)
    height += .00185*gus(abs(u)-.975,.022) - .00135*gus(abs(u)-.946,.019)
    height += .0014*gus(v-.014,.014) - .0013*gus(v-.034,.016)
    height += .0018*gus(v-.976,.014)
    # Keep the doubled pleat flat where it is trapped in the binding.
    height *= (1.-gus(v-.43,.082)*gus(u-1.,.143))
    # The folded-back flap at v=.43 and the cloth under it move together.
    # Match the pull across the two layers so the fold cannot turn inside out.
    pinch = smooth((u-.54)/.20)*gus(v-.43,.088)
    away = normal*(1-pinch[:,:,None])+np.array([1.,0.,0.])*pinch[:,:,None]
    pts += height[:,:,None] * normal + (gather(u,v)*(1-.67*pinch))[:,:,None]*away
    # Clearance over both radii of the front casting.
    pts += (gus(v-.123,.051)*gus(u-.322,.059))[:,:,None]*[.0035, .0008, .0033]
    pts += (gus(v-.16,.046)*gus(u+.38,.048))[:,:,None]*[-.002, .0006, .0018]
    kink = smooth((u-.925)/.075)*gus(v-.173,.024)
    pts += np.stack([.0023*kink,.0011*kink,-.0041*kink],2)
    strain = smooth((u-.50)/.5)*gus(v-folds.NEAR_TIE/NY,.092)
    pts += strain[:,:,None]*[.010,.007,-.011]
    # A loose pleat of the weighted edge falls back on itself next to
    # the tie. Retain the length of the hem by turning it into depth.
    hem = smooth((u-.769)/.23)
    trough = gus(v-.449+.053*(1.-u),.037)
    roll = gus(v-.501+.083*(1.-u),.046)
    pts += (hem*gus(v-.456,.09))[:,:,None]*[0.,.002,-.027]
    pts += (hem**.56*trough)[:,:,None]*[-.015,-.003,-.002]
    pts += (hem**.56*roll)[:,:,None]*[.013,-.007,-.006]
    # The binding draws back a little at the end of the cut. Turn out
    # the flap where it clears the aft radius of the detector.
    pts += (smooth((u-.78)/.22)*gus(v-.934,.069))[:,:,None]*[.012,.004,.002]
    pts += (smooth((u-.71)/.29)*gus(v-.86,.048))[:,:,None]*[-.006,.006,-.003]
    pts += (smooth((u-.65)/.33)*gus(v-.997,.019))[:,:,None]*[.006,.001,.002]
    # Ease left in the bias binding. The repaired spot at the heel pulls
    # against an old press mark where the cover was folded into quarters.
    heel = smooth((u-.68)/.30)
    pts += (heel*gus(v-.805-.14*(1-u),.027))[:,:,None]*[.009,-.003,.004]
    pts += (heel*gus(v-.918+.26*(1-u),.039))[:,:,None]*[.006,.003,-.006]
    pts += (heel*gus(v-.964,.027))[:,:,None]*[-.003,.001,.002]
    # The airflow eases the selvage away from the latch. The near end
    # turns back around the doubled edge. The two corners on the bottom
    # of the casting remain exposed.
    a,b=pull(u,v)
    pts[:,:,0]+=a*smooth((u-.357)/.18)
    pts+=b[:,:,None]*normal
    pullback=smooth((u-.396)/.32)*gus(v-.056,.22)
    pts+=pullback[:,:,None]*[.003,.016,0.]
    pts+=(gus(v-.515,.093)*smooth((u-.75)/.25))[:,:,None]*[.009,-.002,-.012]
    pts+=(smooth((u-.63)/.36)*gus(v-.025,.085))[:,:,None]*[.004,-.011,-.011]
    # The little length of bent chain in the hem is heavier at the
    # middle of the old repair. Keep the turn at its outer end low.
    weight=smooth((u-.80)/.2)
    pts+=(weight*gus(v-.143,.067))[:,:,None]*[.007,-.002,-.017]
    pts+=(weight*gus(v-.188,.028))[:,:,None]*[-.002,.002,.008]
    # Where the warp passes the last hasp it rolls outward. The
    # turned corner doubles under the weight and shows the return.
    push=gus(u-.72,.131)*gus(v-.017,.095)
    turn=gus(u-.898,.09)*gus(v-.017,.085)
    doubled=smooth((u-.915)/.085)*gus(v,.043)
    pts+=push[:,:,None]*[.008,-.008,-.001]
    pts+=turn[:,:,None]*[.012,.005,.002]
    pts+=doubled[:,:,None]*[-.016,-.009,-.012]
    # The webbing draws a diagonal fan between the two stiffer lid
    # edges. Take up short puckers on its taut faces, leaving the loose
    # return and the bunch tucked behind the lashing intact.
    tension = smooth((u-.41)/.155)*smooth((.94-u)/.115)
    pane = gus(v-.266,.121) + .84*gus(v-.568,.179)
    free = (1.-gus(v-.414,.085)*smooth((u-.55)/.18))
    t=(tension*pane*free)[1:-1,1:-1]
    for _ in range(4):
        face=pts[:,:,0]
        mean=.34*(face[1:-1,2:]+face[1:-1,:-2])+.16*(face[:-2,1:-1]+face[2:,1:-1])
        face[1:-1,1:-1]+=.76*t*(mean-face[1:-1,1:-1])
    # The weighted corner turns under the lifted edge, drawing a bias
    # crease up towards the keeper. Leave a short flat across the turn.
    tip=smooth((u-.708)/.285)*gus(v-.028,.108)
    pts+=tip[:,:,None]*[.003,-.007,-.003]
    hook=gus(v-.111+.25*(u-.835),.068)*gus(u-.817,.142)
    pts+=hook[:,:,None]*[-.006,.007,.003]
    # Ease at the other end gathers behind the projecting heel of the
    # clamp, shortening the hem over it and letting down its neighbour.
    bias=smooth((u-.58)/.414)
    pts+=(bias*gus(v-.682,.093))[:,:,None]*[.004,.004,.014]
    pts+=(bias*gus(v-.808,.073))[:,:,None]*[.003,-.006,-.016]
    return tent(pts,u,v)


class Pattern:
    """Locate cords, darns and tabs on the Catmull-Clark limit surface."""
    def __init__(self):
        self.grid = sculpt()
        # Ghost knots let a hem sample land exactly at an open edge.
        p = np.pad(self.grid,((2,2),(2,2),(0,0)),mode='reflect',reflect_type='odd')
        self.pad = p

    def fabric(self):
        """Same spline as point(), with finer samples on the visible drop.
        Fold and binding share the edge through all three air shapes.
        """
        x=np.r_[0:FACE_START, np.linspace(FACE_START,NX,(NX-FACE_START)*SPLITS+1)]
        y=np.linspace(0,NY,NY*SPLITS+1)
        u,v=np.meshgrid(2*x/NX-1,y/NY)
        def sample(g,x):
            i=x.astype(int)
            a=(x-i)[:,None,None]
            b=1.-a
            return (g[i+1]*b**3+g[i+2]*(4-6*a*a+3*a**3)
                    +g[i+3]*(4-6*b*b+3*b**3)+g[i+4]*a**3)/6.
        def surface(p):
            return sample(sample(p,y).transpose(1,0,2),x).transpose(1,0,2)
        p=surface(self.pad)
        dv,du=np.gradient(p,axis=(0,1))
        n=np.cross(du,dv)
        n/=np.linalg.norm(n,axis=2,keepdims=True).clip(1e-8)
        p += n*press_marks(u,v)[:,:,None]
        # Ease the sharp return of the window fold over the weft.
        # Otherwise neighbouring threads bunch at the inside of the bend
        # and a small roll of the edge stretches that course visibly.
        ease=np.exp(-((u-.736)/.106)**2-((v-.152)/.046)**2)
        for i in range(4):
            d=.5*(p[2:]+p[:-2])-p[1:-1]
            p[1:-1]+=.81*ease[1:-1,:,None]*d
        self.fine_air=ripple(p,u,v)
        return p,u,v

    def motion_at(self,u,v,flow):
        # All movement is in the higher-resolution part of the grid.
        if u<=.32 or v>.55:
            return (0.,0.,0.)
        a=(flow.shape[1]-1)-(1.-u)*NX*SPLITS*.5
        b=v*NY*SPLITS
        i,j=min(int(a),flow.shape[1]-2),int(b)
        s,t=a-i,b-j
        return ((1-t)*((1-s)*flow[j,i]+s*flow[j,i+1])+
                  t*((1-s)*flow[j+1,i]+s*flow[j+1,i+1]))

    def point(self,u,v,grid=None):
        grid = self.pad if grid is None else grid
        def basis(t):
            i = int(math.floor(t))
            a = t-i
            b = 1-a
            return slice(i+1,i+5),np.array((b**3,4-6*a*a+3*a**3,4-6*b*b+3*b**3,a**3))/6
        a,x = basis((u+1)*NX/2)
        b,y = basis(v*NY)
        return Vector(np.einsum('i,j,ijc->c',y,x,grid[b,a]))

    def at(self,u,v):
        p = self.point(u,v)
        du = self.point(u+.002,v)-self.point(u-.002,v)
        dv = (self.point(u,v+.002)-self.point(u,v-.002)).normalized()
        n = du.cross(dv).normalized()
        return p,n,dv


def press_marks(u,v):
    """Shorter breaks in the broad folds. Distances across a fold in mm."""
    def smooth(t):
        t=t.clip(0,1)
        return t*t*(3-2*t)
    def fold(d,w,along):
        a=d/w
        return (np.exp(-a*a)-.52*np.exp(-((a-1.45)*.89)**2))*np.exp(-along**2)
    # The webbing pulls on two corners of its sewn patch. A second, softer
    # ridge comes away from the pressed edge that runs over the instrument.
    t=.94-u
    left=.297-.616*t+.017*np.sin(13*t)+.53*t*t
    right=.328+.61*t+.013*np.sin(21*t)-.31*t*t
    h=5.8*fold((left-v)*732,7.8,(t-.11)/.131)
    h+=2.2*fold((left-v+.032+.13*t)*732,5.8,(t-.07)/.065)
    h+=5.1*fold((v-right)*732,8.4,(t-.169)/.181)
    h+=4.3*fold((v-.327-.40*t-.011*np.sin(15*t))*732,6.6+7*t,(t-.218)/.216)
    h+=4.5*fold((.32-.97*t-v+.029*np.sin(10*t))*732,7.2,(t-.154)/.133)
    h+=4.1*fold((v-.277-.16*t+.028*np.sin(t*10))*732,9.9,(t-.116)/.136)
    h+=4.0*fold((v-.539-.29*t-.019*np.sin(12*t))*732,10.9,(t-.212)/.173)
    h+=4.3*fold(481*(u-.350-.26*v-.024*np.sin(v*13)),11.,(v-.346)/.213)
    h+=2.7*fold(481*(u-.710+.64*v-.013*np.sin(29*v)),9.5,(v-.114)/.089)
    h+=2.1*fold((v-.34-.81*t)*732,6.3,(t-.078)/.068)
    h+=3.5*fold(481*(u-.395-.93*(v-.163)-.013*np.sin(v*42)),7.5,(v-.19)/.093)
    h+=3.1*fold(481*(u-.336+.43*(v-.534)-.02*np.sin(17*v)),8.1,(v-.54)/.105)
    h+=3.1*fold(732*(.687-v-.45*(u-.48)**2+.014*np.sin(16*u)),7.6,(u-.54)/.13)
    h+=2.4*fold(481*(u-.785+.88*(v-.76)+.014*np.cos(32*v)),7.2,(v-.75)/.059)
    h+=1.65*fold(481*(u-.739+.69*(v-.845)+.015*np.sin(41*v)),10.,(v-.855)/.069)
    h+=1.3*fold(732*(v-.814-.36*(.887-u)+.011*np.sin(29*u)),8.5,(u-.848)/.064)
    # Small puckers end at the stitched hems. Ease out before the underfold.
    h+=.95*np.sin(256*v+17*u+1.7*np.sin(44*v))*np.exp(-((u-.923)/.025)**2)
    h*=1-.96*smooth((u-.69)/.094)*np.exp(-((v-.43)/.069)**2)
    return .001*h*smooth((u-.257)/.084)*smooth((.93-u)/.042)*smooth((v-.018)/.026)


def wear_map(u,v):
    """Handling follows the grip on the window end, rim of the lid and the
    tug on the two corners. A faded workshop stencil lies in the nap.
    """
    def gauss(t):
        return np.exp(-t*t)
    worn=np.zeros_like(u)
    for i,(x,y,a,b,tilt,depth) in enumerate((
            (.446,.065,.107,.049,.36,.44),
            (.901,.173,.064,.090,-.29,.34),
            (.545,.433,.039,.088,.57,.35),
            (.611,.826,.094,.045,-.60,.38),
            (.930,.735,.041,.101,.15,.41))):
        s=u-x
        t=v-y
        m=(s+tilt*t)/a
        n=(t-tilt*s)/b
        rub=gauss(m)*gauss(n)
        drag=gauss((m-.27)*1.6)*gauss((n+.18)*.65)
        grain=.81+.11*np.sin(33*u-68*v+i)+.085*np.sin(71*u+99*v)
        worn+=depth*(.71*rub+.29*drag)*grain
    # Stock no. 27. Leave the two bridges in the cut-out. Follow the
    # warp through the pull at the hem and let the handling wear through.
    x=(v-.185)*732+36*(u-.52)
    y=(bias_cut(u,v)-.449)*481-53*(v-.19)
    stencil=np.zeros_like(x)
    for line in [[(1,9),(5,2),(14,1),(20,6),(20,12),(13,19)],
                 [(7,24),(1,30),(1,34),(21,34)],[(31,2),(49,2),(44,12)],
                 [(41,18),(34,34)]]:
        for (x0,y0),(x1,y1) in zip(line,line[1:]):
            a,b=x1-x0,y1-y0
            t=np.clip(((x-x0)*a+(y-y0)*b)/(a*a+b*b),0,1)
            r=(x-x0-t*a)**2+(y-y0-t*b)**2
            stencil=np.maximum(stencil,np.clip((24-r)*.056,0,1))
    worn+=stencil*(.357+.091*np.sin(81*u+38*v)+.121*np.sin(112*v-206*u))
    return np.minimum(.78,worn).astype(np.float32)


def repair(s,surface,u,v):
    """One piece of matching fabric turned across the original weave.
    Conform even the stitches to the actual limit mesh including the smaller
    press marks. The doubled edge rises just above the abraded flat.
    """
    # Coordinates on the refined grid. Place the patch on a static
    # panel between the last moving seam and the raised corner.
    sl=np.s_[106:133,-39:-20]
    dv,du=np.gradient(surface,axis=(0,1))
    n=np.cross(du,dv)[sl]
    n/=np.linalg.norm(n,axis=2,keepdims=True).clip(1e-8)
    x,y=u[sl],v[sl]
    ny,nx=x.shape
    b,a=np.indices((ny,nx))
    d=np.minimum(np.minimum(a,nx-1-a),np.minimum(b,ny-1-b))
    lift=.00110+.00061*np.exp(-.91*(d-.41)**2)
    lift+=.00035*np.sin(.62*a+.49*b)*np.cos(.17*a-.89*b)
    p=surface[sl]+lift[:,:,None]*n
    border=[(0,i) for i in range(nx-1)]+[(i,nx-1) for i in range(ny-1)]
    border+=[(ny-1,i) for i in range(nx-1,0,-1)]+[(i,0) for i in range(ny-1,0,-1)]
    # One clipped corner and one rounded corner left by the shears.
    p[0,0]=.52*p[0,1]+.48*p[1,0]
    p[-1,-1]=.48*p[-1,-1]+.25*p[-1,-2]+.27*p[-2,-1]
    ff=[(i,i+1,i+nx+1,i+nx) for j in range(ny-1) for k in range(nx-1)
        for i in (j*nx+k,)]
    ob=s.mesh('Repair',p.reshape(-1,3).tolist(),ff,'Patch',True)
    me=ob.data
    coords=np.stack([(y-.5)*folds.LENGTH,.5*folds.WIDTH*(1-bias_cut(x,y))],2)
    ind=np.empty(len(me.loops),np.int32)
    me.loops.foreach_get('vertex_index',ind)
    gr=me.uv_layers.new(name='SIDE_patchcut')
    gr.data.foreach_set('uv',coords.reshape(-1,2).astype(np.float32)[ind].ravel())
    sol=ob.modifiers.new('SIDE_patch','SOLIDIFY')
    sol.thickness=.0011
    # Flat running stitches catch inside the cut edge.
    vs,ff=[],[]
    def pos(j,i):
        return p[min(ny-2,max(1,j)),min(nx-2,max(1,i))]
    for h,(j,i) in enumerate(border[::2]):
        k,l=border[(2*h+1)%len(border)]
        r=pos(j,i)
        t=pos(k,l)
        if np.linalg.norm(r-t)<.001:
            continue
        side=np.cross(r-t,n[j,i])
        side*=.00062/max(np.linalg.norm(side),1.e-7)
        for j0,pt in enumerate((r,(r+t)*.5,t)):
            off=.00098 if j0==1 else -.00028
            vs.extend([pt+off*n[j,i]+side,pt+off*n[j,i]-side])
            idx=len(vs)-1
            if j0: ff.append((idx-3,idx-2,idx,idx-1))
    stitches=s.mesh('RepairStitch',vs,ff,'Cord',True)
    sol=stitches.modifiers.new('SIDE_thread','SOLIDIFY')
    sol.thickness=.00047
    sol.offset=0.


def worn(u,v):
    # Faded mug stain and a rubbed patch where a corner pushes through.
    r = sqrt(((u-.720)*.47)**2 + ((v-.233)*.73)**2)
    ring = .38*ridge(r-.043-.0015*cos(47*v+33*u),.0065)
    ring *= (.50+.40*cos(41*v-37*u)+.095*sin(124*v+59*u))
    patch = .33*ridge(u-.366,.080)*ridge(v-.156,.082)
    return min(.85,ring+patch+.086*fade((abs(u)-.958)/.042))


def ripple(p,u,v):
    """Give the first pleat a little room to open. Solve the two free
    regions once, limiting change in length along warp and weft.
    The upper tuck opens first. The weight follows, then a neighbouring
    crease takes up the last of the slack.
    """
    def ramp(x):
        x=x.clip(0,1)
        return x*x*(3-2*x)
    free = ramp((u-.38)/.56)*ramp((.29-v)/.12)
    amp = free*np.exp(-((v+.02)/.213)**2)
    def peak(c,w):
        return np.exp(-((v-c+.056*(u-.82))/w)**2)
    belly = np.exp(-((u-.706)/.188)**2)*free**.4
    turn = belly*(peak(.069,.076)-.27*peak(.166,.059))
    gust = np.stack([.015*turn,-.0090*belly*peak(.03,.087),.0032*turn],2)
    sail = free**.85*peak(.028,.065)
    lift = np.stack([.005*amp+.003*sail,-.016*amp,.0105*amp],2)
    crest = free**.6*(peak(.170,.052)-.51*peak(.055,.065))
    after = np.stack([.015*crest,.0035*crest,.004*crest],2)
    fields=[gust,lift,after]
    # Two local solves, with the webbing anchor stationary between them.
    # Do not move the stiff reinforced patch or the covered lock.
    mobility=ramp((u-.37)/.06)*ramp((.29-v)/.042)
    region=np.s_[:int(.31*NY*SPLITS),-int(.34*NX*SPLITS):]
    fit_draft(p,fields,region,mobility)
    # A fraction of the pressure escapes through the second fold. A
    # little roll of that crease, just behind the weight, changes the
    # grazing shadow at a different rate to the lift of the loose end.
    let_go=ramp((v-.35)/.062)*ramp((.544-v)/.056)*ramp((u-.65)/.28)
    puff=let_go*peak(.411,.049)
    turn=let_go*peak(.461,.058)
    lift+=np.stack([.0078*puff,.0024*puff,.0033*puff],2)
    after+=np.stack([.0045*turn,.0081*turn,.0042*turn],2)
    mobility=ramp((u-.636)/.061)*ramp((v-.348)/.041)*ramp((.547-v)/.037)
    region=np.s_[int(.34*NY*SPLITS):int(.56*NY*SPLITS),-int(.20*NX*SPLITS):]
    fit_draft(p,fields,region,mobility)
    return fields


def fit_draft(p,fields,sel,freedom):
    # Constrain both thread directions at five phases of the pressure
    # pulse. Interpolate the solved displacements with three native keys.
    phases = np.array([[.78,.18,.03],[.98,.68,.14],[.88,.99,.58],
                       [.42,.77,.98],[.05,.16,.61]])
    basis = p[sel]
    free = freedom[sel]
    targets = basis+np.einsum('ij,jabc->iabc',phases,[k[sel] for k in fields])
    z = targets.copy()
    lengths = [np.sum(np.diff(basis,axis=i)**2,axis=2) for i in (0,1)]
    velocity=np.zeros_like(z)
    for step in range(372):
        # Prevent creases buckling between adjacent stitches as pressure
        # changes sign. Smooth *displacements*, keeping rest folds intact.
        offset=z-basis
        bend=.007*offset
        move=.000195*(targets-z)
        for i,L in enumerate(lengths):
            d = np.diff(z,axis=i+1)
            error = 1-L/np.einsum('...k,...k->...',d,d).clip(1.e-12)
            correction = (.135*error)[...,None]*d+np.diff(bend,axis=i+1)
            if i==0:
                move[:,:-1]+=correction
                move[:,1:]-=correction
            else:
                move[:,:,:-1]+=correction
                move[:,:,1:]-=correction
        velocity = .845*velocity+move*free[None,:,:,None]
        z += velocity
    solved = np.einsum('ij,jabc->iabc', np.linalg.pinv(phases),z-basis)
    for field,a in zip(fields,solved):
        field[sel]=a


def breathe(o,uv,cut,body=False):
    """The same displacement at a stitch as in the cloth under it."""
    if max(u for u,v in uv)<.42 or min(v for u,v in uv)>.55:
        return
    basis = o.shape_key_add(name='SIDE_rest',from_mix=False)
    keys = o.data.shape_keys
    keys.name = o.name+'_keys'
    xyz = np.empty(3*len(uv),np.float32)
    basis.data.foreach_get('co',xyz)
    for label,delay,flow in zip(('Gather','Lift','Return'),(-4,0,5),cut.fine_air):
        if body:
            shift=flow.reshape(-1,3)
        else:
            shift=np.array([cut.motion_at(u,v,flow) for u,v in uv])
        key = o.shape_key_add(name='SIDE_'+label,from_mix=False)
        key.data.foreach_set('co',(xyz.reshape(-1,3)+shift).astype(np.float32).ravel())
        for f,w in AIR:
            key.value=w
            key.keyframe_insert('value',frame=f+delay)
    keys.animation_data.action.name = o.name+'_air'


def drape(s):
    cotton(s)
    cut = Pattern()
    surface,u,v=cut.fabric()
    ny,nx=u.shape[0]-1,u.shape[1]-1
    uv=list(zip(u.ravel(),v.ravel()))
    pts=surface.reshape(-1,3).tolist()
    ff = [(a,a+1,a+nx+2,a+nx+1) for k in range(ny) for i in range(nx)
          for a in [k*(nx+1)+i]]
    o = s.mesh('Cover',pts,ff,'Cotton',True)
    me = o.data
    rub=me.attributes.new('SIDE_wear','FLOAT','POINT')
    rub.data.foreach_set('value',wear_map(u,v).ravel())
    tint = me.attributes.new('SIDE_handling','FLOAT','POINT')
    tint.data.foreach_set('value',np.array([worn(u,v) for u,v in uv],np.float32))
    coords=np.stack([.5*folds.WIDTH*(bias_cut(u,v)+1),v*folds.LENGTH],2).reshape(-1,2).astype(np.float32)
    uvmap=me.uv_layers.new(name='SIDE_grain')
    indices=np.empty(len(me.loops),np.int32)
    me.loops.foreach_get('vertex_index',indices)
    uvmap.data.foreach_set('uv',coords[indices].ravel())
    me.materials.append(s.mat('Foldback'))
    binding=(abs(u[:,:-1]+u[:,1:])*.5>1-3.6/NX)[:-1,:]
    binding[:SPLITS+1]=binding[-SPLITS:]=True
    me.polygons.foreach_set('material_index',binding.astype(np.int32).ravel())
    breathe(o,uv,cut,body=True)
    solid = o.modifiers.new('SIDE_thickness','SOLIDIFY')
    solid.thickness,solid.offset=.00083,0
    for j in SIDES:
        weighted_hem(s,cut,j)
        lashing(s,cut,j)
    selvage(s,cut)
    repair(s,surface,u,v)
    stitching(s,cut)
    for a,b,count in MENDS:
        mend(s,cut,a,b,count)


def weighted_hem(s,cut,j):
    vs, ff, uv = [],[],[]
    for i in range(NY*2+1):
        v = i/(2*NY)
        p,n,t = cut.at(j,v)
        out = t.cross(n).normalized()
        bend = .0014*ridge(v-.173,.026) if j>0 else 0
        core = .00175*ridge(v-.137,.047) if j>0 else 0.
        for k in range(8):
            a = k*pi/4
            vs.append(p+n*(.00252+core)*cos(a)+out*((.00288+core)*sin(a)+j*(.0005+bend)))
            uv.append((j,v))
            if i:
                k1 = (k+1)%8
                b = 8*i
                ff.append((b-8+k,b-8+k1,b+k1,b+k))
    ff.extend([tuple(range(7,-1,-1)),tuple(range(len(vs)-8,len(vs)))])
    ob=s.mesh('HemCord',vs,ff,'Binding',True)
    breathe(ob,uv,cut)


def selvage(s,cut):
    """Short turned edge where the sheet doubles back at the rubber cup."""
    vs,ff,uv=[],[],[]
    for i in range(2*NX+1):
        u = i/NX-1
        p,n,t = cut.at(u,0)
        for j in range(6):
            a=math.tau*j/6.
            k = len(vs)
            vs.append(p+n*(.00143*cos(a)-.00038)-t*(.00125*sin(a)))
            uv.append((u,0))
            if i:
                m = k+1 if j<5 else k-5
                ff.append((k-6,m-6,m,k))
    o=s.mesh('FoldedEdge',vs,ff,'Binding',True)
    breathe(o,uv,cut)


def stitching(s,cut):
    """Running stitch in two seams facing the camera. One mesh, one motion."""
    vs,ff,uv=[],[],[]
    for cross,count in enumerate(SEAM_PITCH):
        # One seam along the hem, the other turns up towards the cup.
        for i in range(count):
            t0=(i+.25+s.rng.uniform(-.066,.065))/count
            advance=s.rng.uniform(.57,.765)/count
            shift=.00056*sin(27*t0)+.00035*sin(77*t0+.98)
            for k in range(4):
                t=t0+k*advance/3
                u,v=(t*2-1,.013+shift) if cross else (.966+shift*2,t)
                p,n,dv=cut.at(u,v)
                tangent=dv.cross(n).normalized() if cross else dv
                other=tangent.cross(n)
                # Both ends of each thread go through the cloth.
                off=.0006 if 0<k<3 else -.00042
                for j in range(3):
                    a=math.tau*(j+.5)/3.
                    vs.append(p+n*(off+.00039*cos(a))+other*.00056*sin(a))
                    uv.append((u,v))
                    if k:
                        b=len(vs)-1
                        m=b+1 if j<2 else b-2
                        ff.append((b-3,m-3,m,b))
    ob=s.mesh('ChainStitch',vs,ff,'Cord',True)
    breathe(ob,uv,cut)


def tie_tab(s,cut,j,v):
    def face(a,b,offset=0.):
        u=j*(.931+.067*a)
        t=v+.012*(2*b-1)+.0025*(a-1)
        p,n,_=cut.at(u,t)
        crown=.0011+.0013*sin(pi*b)*sin(pi*a)
        return p+n*(crown+offset)
    vs,ff=[],[]
    for i in range(9):
        for k in range(7):
            vs.append(face(i/8,k/6))
            if i*k:
                b=len(vs)-1
                ff.append((b-8,b-1,b,b-7)[::j])
    tab=s.mesh('SewnTab',vs,ff,'Webbing',True)
    sol=tab.modifiers.new('SIDE_foldback','SOLIDIFY')
    sol.thickness=.00121
    for k in (1,6):
        ps=[]
        for i in range(7):
            for shift in (-.022,.022):
                ps.append(face(k/8+shift,.083+.834*i/6,.00028))
        tack=s.mesh('BarTack',ps,[(a,a+1,a+3,a+2)[::j] for a in range(0,12,2)],'Cord',True)
        sol=tack.modifiers.new('SIDE_fine','SOLIDIFY')
        sol.thickness=.00084
    # Load carried diagonally between the two bar tacks.
    for sign in SIDES:
        s.line('CrossTack',[face(.125+.625*i/16,.5+sign*.378*(i/8-1),
                                .00014-.00044*cos(i*pi*.75)) for i in range(17)],
               .00043,'Binding')


def mend(s,cut,a,b,count):
    """Two short repairs worked through the turn of the hem with heavier yarn."""
    vs,ff,uv=[],[],[]
    for i in range(count):
        v = a + (b-a)*i/count + s.rng.uniform(-.0011,.0011)
        skew = s.rng.uniform(-.004,.005)
        if i==count//2: skew-=.008
        u0 = .947+s.rng.uniform(-.019,.008)
        for j in range(7):
            u = u0+(.999-u0)*j/6
            t = v+skew*j/6+.00068*sin(3.5*i+pi*j/6)
            p,n,d = cut.at(u,t)
            p += n*(-.0004+.00157*sin(j*pi/6))
            h = len(vs)
            vs.extend((p-d*.00080,p+d*.00080))
            uv.extend([(u,t)]*2)
            if j:
                ff.append((h-2,h,h+1,h-1))
    ob = s.mesh('Darning',vs,ff,'Cord' if a<.5 else 'Waxed',True)
    breathe(ob,uv,cut)
    sol=ob.modifiers.new('SIDE_thread','SOLIDIFY')
    sol.thickness=.00078
    sol.offset=0


def twill(s,name,ctrl,width,twist,mat='Webbing',steps=6,turned=False):
    """Cotton tape on a parallel-transport frame, with a slight crown to the web."""
    points = smooth_path(ctrl,steps)
    vs,ff=[],[]
    length = 0.
    for i,p in enumerate(points):
        if i: length += (p-points[i-1]).length
        t = (points[min(i+1,len(points)-1)]-points[max(0,i-1)]).normalized()
        w = t.cross(AX).normalized() if i==0 else last_t.rotation_difference(t)@w
        last_t = t
        phi = twist*i/(len(points)-1)
        if turned:
            phi += .94*ridge(length-.086,.052)-.42*ridge(length-.157,.044)
            # The return twists on the way up, leaving a sliver of
            # dark between the two thicknesses below the knot.
            phi -= 1.07*ridge(length-.547,.061)
        a = w*cos(phi)+t.cross(w)*sin(phi)
        b = t.cross(a)
        for k in range(8):
            theta = math.tau*k/8.
            vs.append(p+a*(.5*width*cos(theta))+b*(.00125*sin(theta)))
            if i:
                c,d = 8*i+k,8*i+(k+1)%8
                ff.append((c-8,d-8,d,c))
    ff.extend([tuple(range(7,-1,-1)),tuple(range(len(vs)-8,len(vs)))])
    return s.mesh(name,vs,ff,mat,True)


def high_tie(s,p,n,turn):
    """One visibly offset hitch high up at the hem. The standing part goes
    through the eye on the cheek and comes back beside itself. Keep the
    twist in the much freer upper bight, clear of the knurled handwheel.
    """
    knot=p+Vector((.015,-.013,-.045))
    strap=[p-.001*n+.011*Z,p+.003*AX-.004*Z,knot+Vector((-.002,.002,.008)),
          knot-.007*AX,knot+Vector((-.003,-.001,-.025)),
          (.246,-.941,-.086),(.252,-.928,-.173),turn[0]+.010*Z]
    strap+=turn+[turn[-1]+.012*Z,(.268,-.921,-.152),
                (.265,-.920,-.072),knot+Vector((.009,.011,-.022)),knot+.006*AX]
    twill(s,'Retainer',strap,.0156,.19,steps=5,turned=True)
    # The loop comes back through the bight. Only one end hangs loose.
    loop=[(-6,0,8),(-7,9,2),(0,11,-5),(9,7,-8),(11,-2,-6),(6,-11,-3),
          (-4,-10,-2),(-10,-4,-1),(-8,7,2),(-2,10,8),(8,7,6),(11,-3,1),
          (7,-9,0),(4,-8,3)]
    def path(mm):
        return [knot+.001*Vector(a) for a in mm]
    twill(s,'Knot',path(loop),.013,.97,'Binding',3)
    twill(s,'ShortEnd',path([(7,3,2),(10,9,1),(17,21,8),(22,33,6),
                             (25,39,-2),(25,32,-13),(13,8,-1),(8,1,1)]),
          .012,-.72,steps=4)
    tail=twill(s,'TagEnd',path([(4,-5,2),(10,-13,1),(13,-23,-14),
                    (10,-32,-40),(12,-33,-70),(17,-42,-96),(19,-48,-105)]),
               .015,1.49,steps=5)
    # One short return tails away from the hitch a few frames after the
    # moving edge. The stitched load-bearing strap remains steady.
    tag_motion(tail,knot)


def tag_motion(tail,knot):
    rest=tail.shape_key_add(name='SIDE_twill',from_mix=False)
    keys=tail.data.shape_keys
    keys.name='SIDE_TieKeys'
    for label,delay,gain in [('Flick',1,1.),('Damp',7,-.35)]:
        bend=tail.shape_key_add(name='SIDE_'+label,from_mix=False)
        for i,vert in enumerate(rest.data):
            d=vert.co-knot
            w=fade((-d.z-.006)/.10)
            # Only the loose end arcs in the draft.
            a=-.153*gain*w
            m=Matrix.Rotation(a,3,'X')@Matrix.Rotation(.039*gain*w,3,'Y')
            bend.data[i].co=knot + m@d
        for f,w in AIR:
            bend.value=w
            bend.keyframe_insert('value',frame=f+delay)
    keys.animation_data.action.name='SIDE_TagSlack'


def lashing(s,cut,j):
    v = (folds.NEAR_TIE if j>0 else folds.FAR_TIE)/NY
    p,n,t = cut.at(j,v)
    tie_tab(s,cut,j,v)
    q = Vector((j*.260,-.920 if j>0 else -.710,-.241))
    # Guide loops on the cheeks carry the straps back up to the knots.
    for d in (-.010,.010):
        s.rod('EyeMount',(j*.235,q.y+d,q.z),(j*.244,q.y+d,q.z),.006,'Parkerized',12)
    s.line('Eye',smooth_path([q+Vector((j*x,y,0)) for x,y in
           [(-.02,-.01),(-.005,-.01),(0,-.007),(0,.008),(-.005,.010),(-.02,.010)]],3),
           .00275,'steel')
    # Pass the tape through the eye before turning it back on itself.
    turn = [q+Vector((-j*.0042*cos(a),0,-.00382*sin(a))) for a in
            (0,pi/6,pi/3,pi/2,2*pi/3,5*pi/6,pi)]
    if j>0:
        high_tie(s,p,n,turn)
        return
    knot = q+Vector((.001*j,.002*j,.017))
    way = (p+knot)*.5 + Vector((.006*j,-.006,-.009))
    strap = [p-n*.001,p+AX*.005*j-Z*.011,way,knot-AX*.006*j]
    strap += [turn[0]+Z*.0045]+turn+[turn[-1]+Z*.0045,knot+AX*.006*j]
    twill(s,'Retainer',strap,.0115,.17*j)
    pts = [knot+Vector((j*.009*cos(a),.0093*sin(a),.0023*sin(a)+.0019*cos(a)))
           for a in [i*pi/8 for i in range(-7,8)]]
    twill(s,'Knot',pts,.010,.36,'Binding',3)
    twill(s,'TagEnd',[knot+Vector((j*.006,.006,.002)),knot+Vector((j*.011,.015,-.009)),
            knot+Vector((j*.015,.027,-.027)),knot+Vector((j*.016,.022,-.073))],.011,1.5*j)
    twill(s,'ShortEnd',[knot+Vector((j*.006,-.006,0)),knot+Vector((j*.011,-.012,-.009)),
                         knot+Vector((j*.012,-.013,-.034))],.010,-.73*j)


def build():
    s=Station()
    finishes(s)
    trolley(s)
    enclosure(s)
    lid_posts(s)
    angle_caps(s)
    flex(s)
    nose(s)
    cup(s)
    cradle(s)
    leads(s)
    drape(s)
