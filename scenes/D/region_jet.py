"""S-IVB restartable J-2.  Local Z starts at the shared exit and increases
toward the stage. All dimensions in m. The fuel passages, tubing routes and
finish of the fired steel are reconstructions. Gas belongs to LIFE.
For a finish pass, adjust COOLING for the S1 fade and UNLOAD for the
settling of the free edge. Both tables use offsets from base.CUTOFF.
The angle and spread of the specular return follow lip() and straps().
Construction follows the shared contour in PROFILE. The exit hardware
is grouped, and each complete strip of tubes is one smooth mesh.
"""
import math
import random
from math import sin, cos, pi, tau, radians, exp
from mathutils import Vector as V
import bpy
import base
import shared

SEED = 5062303
RIM = base.R_BELL
PIVOT = 70.135 - base.J2
SEAT = 70.955 - base.J2
TUBES = 360
SMALL_SECTION = 1.95  # at the waist the passage pitch drops below 5 mm
ROLL_STEPS = 576
BAND_Z = (.06,.19,.37,.57,.78,.98,1.19,1.41,1.62,1.82,1.95)
LIP_BOLTS = 96
CAP_HEIGHT = .0104
MANIFOLD_BOLTS = 20
SAFETIES = 8
FEEDS = 4
COLLAR_STATIONS = (1,4,7,11)  # control point numbers along each line
CLAMP_STATIONS = (2,6,10)
BOOT_STATIONS = ((1,7),(1,7),(7,),(7,))
SPLICE = (1,3)
FORKS = 4
RAM_ANGLES = (90,180)
PUMP_X = .59
TIES = (2.27,2.56,2.86)
BRIGHT = (5,31)
LAPS = ((326,.057),(128,.076),(265,.063))
INJECTOR_ROWS = ((.039,8),(.094,16),(.147,24),(.1965,32))
BELLOWS = 8
BURNISH = {1:16,2:122,3:64,4:103}  # band number from zero, azimuth
SCUFF = ((0,0),(1,2))
CLIP_OFFSETS = {(0,2): .026, (1,1): -.036, (3,0): .019}
HAZ = ((23,.048),(61,.043),(129,.052),(219,.036),(265,.051),(306,.044),(326,.046))
CLOUDS = ((-163,.28,.32,.22),(-124,.83,.25,.42),(-68,.48,.34,.37),
          (-16,.2,.23,.19),(-88,1.23,.28,.22))
PLEATS = ((9,.011),(73,.019),(132,.012),(288,.015))
# Faint straw at the cooler margins, nearly neutral where still hottest.
METAL_COLOURS = ((1.,.635,.373,1.), (1.,.955,.891,1.))
# Local frames relative to guidance cutoff, peak radiance and the
# exponent controlling the retreat of the hot front, then white fraction.
COOLING = ((-37,.258,1.,1.),(-23,.248,1.,.98),(-12,.262,1.,1.),(-2,.252,1.,1.),
           (0,.15,1.05,.93),(2,.132,1.13,.79),(5,.095,1.32,.56),
           (10,.059,1.59,.28),(16,.022,1.85,.09),(21,.0056,2.12,.04),
           (25,.0011,2.35,.02),(29,.000125,2.55,0.),(32,.000016,2.64,0.),
           (34,0.,2.68,0.),(181,0.,2.68,0.))

# Local deflection of the turned return and movement of its rivet heads
# under pressure. Positive is loaded, measured relative to a cold lip.
UNLOAD = ((-37,.89),(-32,.85),(-28,.93),(-21,.82),(-18,.91),(-10,.84),
          (-4,.95),(-1,.88),(0,.87),(1,.64),(2,.28),(3,-.09),(4,.035),
          (6,-.026),(9,.011),(13,0.),(181,0.))
# Extra filler in the grooves of five individually dressed tube groups.
BRAZES = ((184,.035,.237,.0024),(225,.11,.49,.0031),(265,.03,.685,.0028),
          (303,.301,.856,.0024),(326,.031,.363,.0035))

# Elevation, nominal outside radius. Knots retained from shared.saturn().
PROFILE = ((0,RIM),(.24,.943),(.64,.853),(.95,.759),(1.33,.61),(1.63,.464),
           (1.95,.257),(2.08,.183),(2.18,.165),(2.29,.205),(2.42,.244),(2.74,.25))
COURSES = (.014,.095,.24,.44,.64,.79,.95,1.15,1.33,1.48,1.63,1.79,
           1.95,2.08,2.135,2.18,2.23,2.29,2.42,2.74)


def radius(z):
    """Hermite interpolation, flattening at the minimum section."""
    p = PROFILE
    def slope(i):
        if i == 8 or i == len(p)-1: return 0.
        if i == 0: return -.127
        return (p[i+1][1]-p[i-1][1])/(p[i+1][0]-p[i-1][0])
    for i, ((a,r),(b,s)) in enumerate(zip(p,p[1:])):
        if z <= b:
            t=(z-a)/(b-a)
            return r+(s-r)*t*t*(3-2*t)+(b-a)*t*(1-t)*((1-t)*slope(i)-t*slope(i+1))
    return p[-1][1]


def xy(r,a,z):
    return V((r*cos(a),r*sin(a),z))


def ring_faces(n,h):
    return [(j+i,j+(i+1)%n,j+(i+1)%n+n,j+i+n)
            for j in range(0,(h-1)*n,n) for i in range(n)]


def draw_coordinates(obj):
    # Angular grain follows the tubing even as the bore contracts. Avoid
    # a seam and a frequency jump by storing cos, sin and axial distance.
    axes=obj.data.attributes.new('JET_draw', 'FLOAT_VECTOR', 'POINT')
    values=[]
    for v in obj.data.vertices:
        x,y,z=v.co
        r=math.hypot(x,y)
        values.extend((x/r,y/r,.77*z))
    axes.data.foreach_set('vector',values)


def attr(obj, name, values):
    a=obj.data.attributes.new(name, 'FLOAT', 'POINT')
    a.data.foreach_set('value', values)


class Engine(shared._Kit):
    def __init__(self):
        super().__init__('JET_Chamber')
        self.root=base.part('J2.1')
        self.collection=base.collection('JET')
        self.rng=random.Random(SEED)
        self.exit_meshes=[]
        self.peens=[]

    def turn(self, name, section, mat, n=128, *, offset=(0,0,0), wobble=None):
        """Lathe. Trace a section (z,r) up the outer wall, down the bore.
        A material list gives the finish of each surface in succession."""
        vv=[]
        for z,r in section:
            for i in range(n):
                a=tau*i/n
                dz,dr=wobble(a,z,r) if wobble else (0,0)
                vv.append(xy(r+dr,a,z+dz))
        multi=isinstance(mat,list)
        o=self.mesh(name,vv,ring_faces(n,len(section)),mat[0] if multi else mat,self.root,True)
        o.location=offset
        if multi:
            slots=list(dict.fromkeys(mat))
            for m in slots[1:]: o.data.materials.append(m)
            o.data.polygons.foreach_set('material_index',[slots.index(m) for m in mat for _ in range(n)])
        return o

    def collar(self,name,p,d,r,h,m,n=16):
        return self.cyl(name,p,r,h,m,self.root,V(d).to_track_quat('Z','Y'),n=n)

    def spindle(self,name,p,d,section,m,n):
        o=self.turn(name,section,m,n,offset=p)
        o.rotation_mode='QUATERNION'
        o.rotation_quaternion=V(d).to_track_quat('Z','Y')
        return o

    def line(self,name,points,r,m,res=1):
        return self.tube(name,points,r,m,self.root,res=res)


def metals(j):
    # Bright turned lips and rolled sheet. Wear is assembly and firing only.
    j.steel=j.mat('Formed steel',shared.DURAL,.81,.31,noise=15,bump=.00026)
    j.turning=j.mat('Turned nickel','DBDACE',.92,.158,noise=22,bump=.00023)
    j.spool=j.mat('Bands','BEBDB6',.82,.28,noise=10,bump=.00044)
    j.land=j.mat('Ground hoop shoulders','E7E5E0',.96,.117,noise=15,bump=.000071)
    j.oxide=j.mat('Braze','81694E',.73,.41,noise=25,bump=.00033)
    j.flats=j.mat('Nut flats','797069',.69,.386,noise=33,bump=.00033)
    j.dark=j.mat('Parkerized','413D3B',.68,.47,noise=25,bump=.00025)
    j.seal=j.mat('Gasket',shared.CARBON,.09,.5,noise=55)
    j.shell=j.mat('Coolant tubes','756F6B',.83,.232,noise=11,bump=.00034)
    fired_tubes(j.shell)
    j.crown=j.mat('Dressed edge','ECEBE0',.95,.115,noise=20,bump=.000084)
    machining(j.crown)
    j.shoulder=j.mat('Swaged face','E0DCCF',.90,.194,noise=22,bump=.000185)
    machining(j.shoulder)
    j.quench=j.mat('Hot junction','5C5045',.78,.35,noise=35,bump=.0004)
    j.wrap=insulation()
    j.weld=j.mat('Sleeve weld','BDA17F',.79,.32,noise=93,bump=.00048)
    j.satin=j.mat('Tube returns','C3C0B7',.91,.185,noise=37,bump=.00018)
    j.lead=j.mat('Harness','695841',.36,.37,noise=61,bump=.0004)
    j.braid=j.mat('Flex','A79D8B',.72,.39,noise=44)
    j.heat=j.mat('Cooled wall','423F3E',.76,.368,noise=12,bump=.00047)
    j.heat.name='JET_EMIT_Thrust chamber'
    heat_nodes(j.heat)


def fired_tubes(m):
    # Pale drawing marks on the crowns, slightly darker material between
    # adjacent tubes and near the hottest part of the wall.
    n=m.node_tree.nodes
    link=m.node_tree.links.new
    a=n.new('ShaderNodeAttribute')
    a.attribute_name='JET_temper'
    a.location=(-950,500)
    tint=n.new('ShaderNodeMixRGB')
    tint.location=(-565,510)
    tint.inputs[1].default_value=shared._rgba('B9B5AF')
    tint.inputs[2].default_value=shared._rgba('5B4B40')
    link(a.outputs['Fac'],tint.inputs[0])
    link(tint.outputs[0],n['Principled BSDF'].inputs['Base Color'])


def insulation():
    # Reuse the common measured foil height map. Keep a private node tree.
    src=next((m for m in bpy.data.materials if m.name.endswith('LM.Nickel blanket')),None)
    m=src.copy() if src else shared.kapton('JET_Head','nickel')
    m.name='JET_Head.Pump jacket'
    for n in m.node_tree.nodes:
        if n.type=='BUMP' and n.inputs['Distance'].default_value>.01:
            # On this tightly bound jacket the deep creases are in the
            # mesh. Keep the small folded facets from going dead black.
            n.inputs['Distance'].default_value=.0085
        if n.type=='MAP_RANGE':
            n.inputs[3].default_value=.235
            n.inputs[4].default_value=.414
    return m


def machining(m):
    """The turned return was hand dressed around each weld. Both tint and
    haze follow those joins, and the burnish varies around the circumference."""
    tree=m.node_tree
    node,link=tree.nodes.new,tree.links.new
    bs=tree.nodes['Principled BSDF']
    a=node('ShaderNodeAttribute')
    a.attribute_name='JET_colour'
    a.location=(-1100,510)
    tint=node('ShaderNodeMixRGB')
    tint.location=(-560,525)
    tint.inputs[1].default_value=shared._rgba('ECEBE0')
    tint.inputs[2].default_value=shared._rgba('A97144')
    link(a.outputs['Fac'],tint.inputs[0])
    link(tint.outputs[0],bs.inputs['Base Color'])
    rub=node('ShaderNodeAttribute')
    rub.attribute_name='JET_rub'
    rub.location=(-830,815)
    haze=node('ShaderNodeMath')
    haze.operation='ADD'
    haze.location=(-330,810)
    link(rub.outputs['Fac'],haze.inputs[0])
    link(bs.inputs['Roughness'].links[0].from_socket,haze.inputs[1])
    haze.use_clamp=True
    link(haze.outputs[0],bs.inputs['Roughness'])


def heat_nodes(m):
    """Single shader for the hollow liner and injector hardware. The glow
    retreats in depth, with no luminous insert or lamp in the bore."""
    tree=m.node_tree
    node,link=tree.nodes.new,tree.links.new
    bs=tree.nodes.get('Principled BSDF')
    def read(s,y):
        a=node('ShaderNodeAttribute')
        a.attribute_name='JET_'+s
        a.location=(-1100,y)
        return a.outputs['Fac']
    grade=read('temper',540)
    tints=node('ShaderNodeMixRGB')
    tints.location=(-525,540)
    tints.inputs[1].default_value=shared._rgba('23242A')
    tints.inputs[2].default_value=shared._rgba('ADAEA7')
    link(grade,tints.inputs[0])
    # Heat blooms and irregular pickling follow the braze. Scattering
    # is stronger there too. Use the same oxide texture in both lobes.
    haze=bs.inputs['Roughness'].links[0].from_node
    haze.inputs[1].default_value=.23
    haze.inputs[2].default_value=.76
    haze.inputs[3].default_value=.184
    haze.inputs[4].default_value=.55
    stain=node('ShaderNodeMixRGB')
    stain.location=(-325,540)
    stain.blend_type='MULTIPLY'
    stain.inputs[0].default_value=.48
    link(tints.outputs[0],stain.inputs[1])
    link(haze.inputs[0].links[0].from_socket,stain.inputs[2])
    link(stain.outputs[0],bs.inputs['Base Color'])
    # Broad ground patches at the tube joints, interrupted by the
    # polished ridges that survive dressing. Values are surface-local.
    scrub=read('polish',1060)
    rub=node('ShaderNodeMath')
    rub.operation='ADD'
    rub.location=(-255,840)
    link(haze.outputs[0],rub.inputs[0])
    link(scrub,rub.inputs[1])
    link(rub.outputs[0],bs.inputs['Roughness'])
    heat=read('heat',-470)
    # The warmer streaks follow the channels. Slight local breakup reflects
    # nonuniform contact with the jacket and variations in the braze.
    coord=node('ShaderNodeAttribute')
    coord.attribute_name='JET_draw'
    coord.location=(-1900,-875)
    grain=node('ShaderNodeTexNoise')
    grain.location=(-1620,-875)
    grain.inputs['Scale'].default_value=21.
    grain.inputs['Detail'].default_value=5.
    grain.inputs['Roughness'].default_value=.64
    link(coord.outputs['Vector'],grain.inputs['Vector'])
    var=node('ShaderNodeMapRange')
    var.location=(-1400,-875)
    var.inputs[1].default_value=.19
    var.inputs[2].default_value=.78
    var.inputs[3].default_value=.49
    var.inputs[4].default_value=1.45
    link(grain.outputs[0],var.inputs[0])
    freckle=node('ShaderNodeMath')
    freckle.location=(-1080,-870)
    freckle.operation='MULTIPLY'
    freckle.use_clamp=True
    link(var.outputs[0],freckle.inputs[0])
    # As the flow dies the strongly heated upstream face darkens before
    # the massive waist. Keep that fast component on the metal surfaces.
    upstream=read('soak',-1380)
    upstream.node.location=(-1860,-1330)
    pulse=node('ShaderNodeMath')
    pulse.operation='MULTIPLY_ADD'
    pulse.location=(-1430,-445)
    link(upstream,pulse.inputs[0])
    input_gain=pulse.inputs[1]
    link(heat,pulse.inputs[2])
    link(pulse.outputs[0],freckle.inputs[1])
    curve=node('ShaderNodeMath')
    curve.operation='POWER'
    curve.location=(-830,-460)
    # The short-lived temperature difference between adjacent drawn
    # crowns dies out before the bulk of the jacket cools. Interpolate
    # toward the local shared temperature across the braze, retaining
    # the grazing reflections and temper of each passage.
    cooling=node('ShaderNodeMixRGB')
    cooling.location=(-990,-235)
    link(freckle.outputs[0],cooling.inputs[1])
    remnant=read('stored',-135)
    remnant.node.location=(-1370,-139)
    link(remnant,cooling.inputs[2])
    equalize=cooling.inputs[0]
    link(cooling.outputs[0],curve.inputs[0])
    shade=node('ShaderNodeVectorMath')
    shade.location=(-520,-460)
    shade.operation='SCALE'
    # Hotter steel near the throat is paler.
    hue=node('ShaderNodeMixRGB')
    hue.location=(-835,-825)
    hue.inputs[1].default_value,hue.inputs[2].default_value=METAL_COLOURS
    # The palest returns are short-lived. At cutoff the azimuths cool
    # at different rates, leaving straw along the last hot passages.
    paleness=node('ShaderNodeMath')
    paleness.operation='MULTIPLY'
    paleness.location=(-1080,-1110)
    link(cooling.outputs[0],paleness.inputs[0])
    white=paleness.inputs[1]
    link(paleness.outputs[0],hue.inputs[0])
    link(hue.outputs[0],shade.inputs[0])
    # Cool patches go below the visible band before the hottest ridges.
    # Apply this rolloff to emitted light only, preserving Earth return.
    toe=node('ShaderNodeMapRange')
    toe.location=(-820,-1130)
    toe.inputs[1].default_value=0.
    toe.inputs[2].default_value=.18
    toe.inputs[3].default_value=.098
    toe.interpolation_type='SMOOTHSTEP'
    link(curve.outputs[0],toe.inputs[0])
    visible=node('ShaderNodeMath')
    visible.operation='MULTIPLY'
    visible.location=(-560,-1040)
    link(curve.outputs[0],visible.inputs[0])
    link(toe.outputs[0],visible.inputs[1])
    link(visible.outputs[0],shade.inputs['Scale'])
    link(shade.outputs[0],bs.inputs['Emission Color'])
    energy=bs.inputs['Emission Strength']
    energy.default_value=0
    m.cycles.emission_sampling='NONE'

    @base.on_shot
    def cycle(sid):
        tree.animation_data_clear()
        if sid!='S1':
            curve.inputs[1].default_value=1.
            energy.default_value=0.
            white.default_value=0.
            input_gain.default_value=0.
            equalize.default_value=0.
            return
        for dt,ratio in ((-37,0.),(0,0.),(6,.066),(12,.26),(18,.61),
                         (23,.78),(30,.89),(181,.89)):
            equalize.default_value=ratio
            equalize.keyframe_insert('default_value',frame=base.CUTOFF+dt)
        for dt,gain in ((-37,.98),(-23,.93),(-12,1.),(-1,.96),(0,.95),(1,.81),
                        (2,.6),(3,.38),(5,.092),(7,.0),(181,.0)):
            input_gain.default_value=gain
            input_gain.keyframe_insert('default_value',frame=base.CUTOFF+dt)
        for dt,w,power,level in COOLING:
            for s,val in ((energy,w),(curve.inputs[1],power),(white,level)):
                s.default_value=val
                s.keyframe_insert('default_value',frame=base.CUTOFF+dt)
        tree.animation_data.action.name='JET_Metal at guidance cutoff'
        base.linear(tree)


def join_courses(faces,a,b):
    """Course indices increase around the circumference, even in the bore.
    At the waist, join each pair of wide tube shoulders to a single crest."""
    i,n=a
    k,m=b
    if n==m:
        for h in range(n):
            t=(h+1)%n
            faces.append((i+h,i+t,k+t,k+h))
        return
    reverse=n<m
    if reverse:
        i,k,n,m=k,i,m,n
    assert n==2*m
    for h in range(m):
        t=(h+1)%m
        tri=(i+2*h,i+2*h+1,k+h)
        quad=(i+2*h+1,i+2*t,k+t,k+h)
        faces.extend((tri[::-1],quad[::-1]) if reverse else (tri,quad))


def passage_angle(i,z):
    """One drawing for the passage and the braze under its return."""
    a=tau*(i//4+(.00,.145,.5,.855)[i%4])/TUBES
    return a+.00042*sin(31*a+6*z)+.00067*sin(18*a-3*z)


def wall(j,inner):
    """Regeneratively cooled passage crowns. Broaden the contact lands
    around the waist and keep the little converging channels on axis."""
    rng=random.Random(SEED+1)
    count=4*TUBES
    vv=[]; temp=[]; finish=[]; polish=[]; soak=[]; bulk=[]; faces=[]; last=None
    tinfo=[(rng.uniform(.805,1.19),rng.uniform(.85,1.15),rng.uniform(-.07,.07)) for _ in range(TUBES)]
    # Clusters of slightly different braze penetration and thermal contact.
    # Keep this stationary in passage coordinates through the fade.
    t=0
    contact=[]
    while t<TUBES:
        n=rng.choice((2,2,3,4,6,9))
        contact.extend([(rng.uniform(.59,1.42),rng.uniform(.60,1.61),rng.uniform(.16,.43))]*n)
        t+=n
    # Burnished runs wick heat into the braze in short unequal lengths.
    conditioning=[(rng.uniform(.08,.93),rng.uniform(.35,1.78),
                   rng.uniform(.10,.41),rng.uniform(.72,1.48)) for _ in range(TUBES)]
    # Runs were dressed in groups. A few retain the satin texture of
    # the draw die, some are almost mirror-bright under the heat tint.
    groups=[]
    while len(groups)<TUBES:
        group=(rng.uniform(-.058,.098),rng.uniform(.056,.92),rng.uniform(.11,.49),
               rng.uniform(-.105,.18),rng.uniform(-.33,.55))
        groups.extend([group]*rng.choice((1,2,3,3,5,7,13,20)))
    for z in (reversed(COURSES) if inner else COURSES):
        r=radius(z)
        stride=2 if z>=SMALL_SECTION else 1
        here=len(vv),count//stride
        if last: join_courses(faces,last,here)
        last=here
        for i in range(0,count,stride):
            row,t=i//4,i%4
            a=passage_angle(i,z)
            tint,curv,w=tinfo[row]
            crown=(0.,.62,1.,.62)[t]
            # Scallops smooth into a broader land where filler has wicked
            # between the tubes. A few seams stand particularly proud.
            if inner:
                loss,k,width,stripe=conditioning[row]
                patch=exp(-((z-k)/width)**2)
                satin,center,span,haze,gloss=groups[row]
                scour=exp(-((z-center)/span)**2)
                depth=.64+.43*loss+patch*(stripe-1)+scour*gloss
                dev=(curv*crown-1.)*.00187*r*max(.24,depth)
            else:
                dev=(curv*crown-1.)*.0025*r
            rr=r-(.027+dev) if inner else r+dev
            vv.append(xy(rr,a,z))
            rel,mid,spread=contact[row]
            local=1+(rel-1)*exp(-((z-mid)/spread)**2)
            if inner:
                clouds=sum(exp(-((1-cos(a-radians(deg)))*2/ang**2+((z-k)/width)**2))
                    for deg,k,ang,width in CLOUDS)
                # The lathe marks cross the tubing where each hoop
                # restrains the jacket. Unequal seats darken in patches.
                h=min(BAND_Z, key=lambda p: abs(z-p))
                seat=exp(-((z-h+.012*sin(9*a+13*h))/.048)**2)
                seat*=.5+.38*sin(4*a-11*h)+.12*cos(13*a+7*h)
                polish.append(max(-.098,min(.21,satin+.071*(1-crown)+.75*haze*scour-
                              .142*clouds+.061*seat+.049*cos(11*a+5*z))))
                base_tone=.032+.116*crown+w+.103*seat+.098*patch*loss
                finish.append(max(.015,min(.99,base_tone+.465*clouds+.42*scour*gloss+
                              .047*sin(7*a-6*z)+.01*cos(37*a))))
                # Acceleration and expansion cool the downstream wall.
                # Keep a small hot zone behind the waist. The cold injector
                # and its surrounds must have a visible fall-off in depth.
                grad=min(1.,max(0.,(z-.072)/1.905))**3.88
                relief=exp(-((z-2.13)/.21)**2)
                if z>2.18: grad*=.19+.81*exp(-((z-2.18)/.229)**2)
                # A broad, interrupted crescent on the far side. Follow the
                # patchy braze up the wall, losing the drawing at the neck.
                transfer=1-.38*exp(-((z-1.15+.038*sin(a*4))/.097)**2)-.24*seat
                far=exp(-2*(1-cos(a+1.17+.36*sin(3.7*z)))/1.44)
                pocket=.33+.47*clouds+.74*far+.11*cos(7*a-4*z)+.075*sin(13*a+11*z)
                trough=.23+.43*loss+.24*patch
                channel=trough+(1.-trough)*crown
                flow=tint*channel*local*transfer*(1+(stripe-1)*patch)
                net=flow*pocket
                soak.append(min(.49,max(0.,(z-2.17)*2.27))*(.92+.077*cos(7*a)))
                bulk.append(.048+grad*(.58+.23*far+.029*cos(5*a-2*z)))
                temp.append(min(1.,grad*((1-.85*relief)*net+.83*relief)))
            else:
                base_tone=.18+.35*exp(-((z-2.05)/.72)**2)
                finish.append(base_tone+.23*(1-crown)+w+.37*(1-local)+.05*sin(5*a-z*8))
        if inner:
            # Heat spreads to the two brazed neighbors. Work around the
            # circle so that the heat pattern is continuous at the datum.
            begin,n=here
            sample=temp[begin:]
            step=4//stride
            temp[begin:]=[v*.81+.095*(sample[(u-step)%n]+sample[(u+step)%n])
                          for u,v in enumerate(sample)]
    o=j.mesh('Liner' if inner else 'Wall',vv,faces,
             j.heat if inner else j.shell,j.root,True)
    attr(o,'JET_temper',finish)
    if inner:
        attr(o,'JET_heat',temp)
        attr(o,'JET_polish',polish)
        attr(o,'JET_soak',soak)
        attr(o,'JET_stored',bulk)
        draw_coordinates(o)
        braze(j,o)


def braze(j,liner):
    """Five tapering traces of filler. Work in the linear spans of the
    actual liner mesh to avoid hovering even at its most curved points."""
    vv=[]; ff=[]; tint=[]
    rings=[]
    start=0
    for z in reversed(COURSES):
        if z<SMALL_SECTION: rings.append((z,start))
        start+=TUBES*(2 if z>=SMALL_SECTION else 4)
    rings.reverse()
    rng=random.Random(SEED+5)
    for row,low,high,half in BRAZES:
        index=row*4
        n=29
        for k in range(n):
            frac=k/(n-1)
            z=low+frac*(high-low)
            for (a,ia),(b,ib) in zip(rings,rings[1:]):
                if a<=z<=b: break
            p=liner.data.vertices[ia+index].co.lerp(liner.data.vertices[ib+index].co,(z-a)/(b-a))
            out=V((p.x,p.y,0)).normalized()
            tangent=V((-out.y,out.x,0))
            fillet=half*(.51+.34*sin(frac*pi)+rng.uniform(-.12,.18))
            press=.77+.26*sin(k*.77+row)+rng.uniform(-.08,.09)
            for h,(side,bow) in enumerate(((-1.32,-.9),(-.78,.37),(-.18,.64),(.68,.43),(1.27,-.9))):
                if k in (0,n-1): bow=-.8
                vv.append(p+tangent*(side*fillet)-out*(bow*half*press))
                tint.append((.16,.36,.68,.32,.12)[h]+.165*sin(row+k*.51))
                if k and h:
                    c=len(vv)-1
                    ff.append((c-6,c-1,c,c-5))
    o=j.mesh('Hand dressed seams',vv,ff,j.heat,j.root,True)
    attr(o,'JET_temper',tint)
    attr(o,'JET_polish',[-.133*t for t in tint])
    attr(o,'JET_heat',[.005]*len(tint))
    attr(o,'JET_stored',[.04]*len(tint))
    draw_coordinates(o)


def throat(j):
    # Inboard return at the feed station. A narrow unlit join and a
    # break in the heat gradient give a second arc behind the exit.
    z=BAND_Z[6]
    shape=((.022,.002),(.020,-.001),(.017,-.002),(.013,-.0025),
           (.002,-.0028),(.0,-.0038),(-.003,-.0032),(-.005,.002))
    n=288
    def fillet(a,h,r):
        # A thin peened ridge: longer wetted edges at the lap starts.
        lap=sum(exp(-2*(1-cos(a-radians(deg)))/w**2) for deg,w in LAPS)
        fillet=.39*sin(3*a)+.21*cos(13*a)+.17*cos(35*a)+.23*lap
        return (.00084*sin(15*a)+.00049*sin(56*a)+(h-z)*fillet,
                .00063*cos(13*a+h*96)+.00027*cos(73*a)-.00061*lap)
    o=j.turn('Regenerative return',[(z+u*.53,radius(z+u*.53)-.027+v) for u,v in shape],
             j.heat,n,wobble=fillet)
    draw_coordinates(o)
    temper=(.12,.23,.49,.32,.74,.53,.21,.115)
    attr(o,'JET_stored',[.12]*len(o.data.vertices))
    residual=(.071,.094,.064,.101,.09,.117,.058,.071)
    attr(o,'JET_temper',[t*(1+.23*cos(i*tau*17/n)+.15*sin(i*tau*7/n))
                         for t in temper for i in range(n)])
    attr(o,'JET_heat',[t*(1+.18*cos(i*tau*16/n)+.31*sin(i*tau*8/n+1.35)+.19*sin(i*tau*47/n))
                       for t in residual for i in range(n)])


def lip(j):
    def ripple(a,z,r):
        # The skirt was rolled, locally pinched under the first hoop
        # and dressed along the outboard bevel after joining.
        roll=.00026*sin(13*a)+.00012*sin(39*a+1)+.000069*cos(93*a+200*r)
        squeeze=.00019*cos(LIP_BOLTS*a)*(.65+.29*sin(11*a+.67))
        edge=exp(-((r-.979)/.006)**2)
        # Two rolls with unequal tool pressure. Face slope and the
        # little vise marks modulate the moving limb at grazing angles.
        land=.00034*cos(14*a+1.1)+.00043*sin(31*a)+.00018*cos(55*a-1)
        turn=.00075*sin(21*a+.34*sin(3*a))+.00045*cos(43*a)
        shoulder=exp(-((r-.975)/.0064)**2)
        patch=exp(-((r-.962)/.0044)**2)
        inner=exp(-((r-.957)/.010)**4)
        form=.00102*sin(13*a)+.00038*cos(36*a)+.00017*sin(76*a)
        return (roll+inner*form+(r-.966)*(.026*cos(12*a)+.019*sin(48*a))+
                turn*(shoulder-.61*patch)+edge*(land+squeeze),
                .00031*cos(7*a+.9)+.00012*sin(33*a)+edge*(squeeze-.35*land))
    # Rolled return, two narrow turned lands and the outer radius.
    # The lands carry different angles, so the image of the limb travels
    # across the metal instead of disappearing at once.
    profile=[(.041,.956),(.033,.947),(.025,.946),(.016,.946),(.009,.947),
             (.002,.947),(-.00054,.948),(-.00208,.9499),(-.00392,.9524),(-.00446,.9574),
             (-.00449,.9584),(-.00397,.960),(-.00156,.9629),(-.0004,.964),(.0019,.965),(.0012,.9665),
             (.0007,.9678),(.00066,.9685),(.00070,.972),(.00084,.973),(.00106,.974),
             (.00142,.975),(.00294,.9779),(.00573,.9811),(.00758,.983),(.00907,.9841),(.0105,.9845),
             (.016,.9845),(.022,.9825),(.026,.980),(.03,.9705)]
    s,t,c,b,d=j.steel,j.turning,j.crown,j.oxide,j.dark
    p=j.shoulder
    profile_m=[b,b,s,t,t,c,c,c,c,p,p,p,b,d,s,c,c,c,c,p,c,p,p,p,p,p,t,s,s,d]
    o=j.turn('Rolled lip',profile,profile_m,ROLL_STEPS,wobble=ripple)
    colour=[]; rub=[]
    for z,r in profile:
        for i in range(ROLL_STEPS):
            a=tau*i/ROLL_STEPS
            halo=sum(exp(-(1-cos(a-radians(deg)))*2/(width**2)) for deg,width in HAZ)
            stain=halo*exp(-((r-.969+sin(4*a)*.006)/.019)**2)
            colour.append(stain*.9+.064*(1+sin(6*a)))
            drag=.061*sin(11*a+1.9*cos(4*a))+.039*sin(27*a-85*r)
            rub.append(max(-.035,.026+.18*stain+drag+.037*cos(a*67+83*r)))
    attr(o,'JET_colour',colour)
    attr(o,'JET_rub',rub)
    j.exit_meshes.append(o)


def straps(j):
    for i,z in enumerate(BAND_Z):
        n=288 if i==0 else 256 if z<.8 else 160 if z<1.4 else 96
        w=.022 if i==0 else .018
        h=.019 if i<6 else .016
        if i<6:
            # Flat rolled field. A narrow ground shoulder frames the field
            # on each side, the forward shoulder dressed to a taper.
            rim=[(-w,-.005),(-w,h-.012),(-w+.00023,h-.0067),(-w+.001,h-.0038),
                 (-w+.0035,h-.00025),(-w+.005,h),(-w+.010,h),
                 (w-.012,h),(w-.010,h-.00014),(w-.003,h-.00066),
                 (w-.002,h-.00085),(w-.0007,h-.002),(w,h-.005),(w,-.006)]
            m=[j.turning,j.spool,j.land,j.turning,j.steel,j.land,j.spool,
               j.turning,j.land,j.land,j.steel,j.turning,j.dark]
        else:
            rim=[(-w,-.005),(-w,h-.006),(-w+.002,h-.002),(-w+.006,h),
                 (w-.006,h),(w-.002,h-.002),(w,h-.007),(w,-.006)]
            m=[j.spool,j.turning,j.turning,j.spool,j.steel,j.turning,j.dark]
        def draw(a,zz,r):
            q=zz-z
            return (.00042*sin(a*4+i)+.00029*sin(a*16-2*i)+.00021*sin(39*a-3*i),
                    .00025*sin(a*7-2*i)+.00013*cos(a*24+3*i)+q*(.017*sin(13*a+3*i)+.009*cos(18*a-i)))
        j.turn('Hoop %02d'%(i+1),[(z+u,radius(z+u)+v) for u,v in rim],m,n,wobble=draw)


def fasteners(j):
    # Group small hardware. Give each washer a compressed seat and a
    # narrow turned crown, then vary the clocking of the wrench flats.
    vv=[]; ff=[]; codes=[]; smooth=[]
    mats=[j.dark,j.spool,j.steel,j.turning,j.flats,j.land]
    def piece(n,shape,mat,rot,shade):
        first=len(vv)
        for h,r in shape:
            for k in range(n):
                ang=rot+tau*k/n
                vv.append(pos+normal*h+u*(r*cos(ang))+v*(r*sin(ang)))
        ff.extend(tuple(first+t for t in f) for f in ring_faces(n,len(shape)))
        ff.append(tuple(first+len(shape)*n-n+k for k in range(n)))
        codes.extend([m for m in mat[:-1] for _ in range(n)]+mat[-1:])
        smooth.extend([shade]*((len(shape)-1)*n)+[False])
    heads=[]
    for i in range(LIP_BOLTS):
        a=tau*(i+.5)/LIP_BOLTS
        normal=xy(1,a,.137).normalized()
        u=xy(1,a+pi/2,0)
        v=normal.cross(u)
        z=.061+j.rng.uniform(-.00042,.00042)
        pos=xy(radius(z)+.0185,a,z)
        twist=j.rng.uniform(-pi/6,pi/6)
        h=CAP_HEIGHT+j.rng.uniform(-.00055,.00055)
        heads.append((pos+normal*(h-.0023),u,v,normal))
        piece(12,[(-.002,.0168),(.0014,.0168),(.0030,.0156),(.0034,.0147)],
              [0,2,5,1],0,True)
        cap=3 if i in BRIGHT else j.rng.choice([1,4,4,4,1,4])
        piece(6,[(.0027,.0133),(.0042,.0133),(h-.00245,.0129),(h,.0105),
                 (h,.0052),(h-.0015,.0039)],[4,cap,3 if cap==3 else 1,2,0,0],twist+.185,False)
    o=j.mesh('Exit hardware',vv,ff,mats[0],j.root)
    for m in mats[1:]: o.data.materials.append(m)
    o.data.polygons.foreach_set('material_index',codes)
    o.data.polygons.foreach_set('use_smooth',smooth)
    # Paired lock wire on the dressed ends. Leave the nut recesses open.
    # The first and last turns dive into the opposing drilled flats.
    for i,rise in ((90,.0036),(95,.0019),(5,.0023)):
        p,u,v,d=heads[i]
        q,U,W,D=heads[(i+1)%LIP_BOLTS]
        p+=u*.008-v*.004
        q-=U*.008-W*.004
        for sign in (-1,1):
            wire=[]
            for t in range(15):
                frac=t/14.
                normal=d.lerp(D,frac)
                cross=v.lerp(W,frac)
                twist=frac*tau*2.8
                wire.append(p.lerp(q,frac)+normal*(rise*sin(pi*frac)+sign*.00093*cos(twist))
                            +cross*(sign*.00093*sin(twist)))
            j.line('Lock wire',wire,.00092,j.turning if sign>0 else j.steel,0)


def laps(j):
    # Shallow folded overlaps on the return. Extend the two ends back
    # into the rolled metal so the cut edge has thickness at grazing angles.
    for deg,width in LAPS:
        face=((.0034,.9668),(-.0004,.9674),(-.0019,.9688),(-.0018,.9736),
              (-.0004,.9757),(.0027,.9807),(.0055,.9836),(.0098,.9865),(.019,.9857),
              (.028,.9812),(.038,.9807),(.043,.976))
        n=10
        vv=[]; ff=[]
        for k,(z,r) in enumerate(face):
            for l in range(n):
                t=l/(n-1)
                a=radians(deg)+(t-.5)*width/r+.05*z+.00029*sin(175*z+4*t)
                fall=-.0042 if l in (0,n-1) else .00028*sin(16*t+231*z)
                vv.append(xy(r+fall*min(1.,max(0.,(z+.002)*92)),a,
                             z-fall*max(0,1.-z*105)))
                if l and k:
                    i=k*n+l
                    ff.append((i-n-1,i-n,i,i-1))
        o=j.mesh('Lip lap',vv,ff,j.steel,j.root,True)
        j.exit_meshes.append(o)
        for m in (j.turning,j.oxide,j.land): o.data.materials.append(m)
        o.data.polygons.foreach_set('material_index',
            [(2 if x==0 else 1 if x==n-2 else 3 if y in (2,5) else 0)
             for y in range(len(face)-1) for x in range(n-1)])
        for u in (-1,1):
            a=radians(deg)+u*width*.306
            j.peens.append(j.collar('Peened tab',xy(.986,a,.015),xy(1,a,0),.0056,.004,j.turning,10))
    for i,deg in BURNISH.items():
        z=BAND_Z[i]; a=radians(deg)
        j.box('End tab',xy(radius(z)+.019,a,z),(.012,.082,.032),j.turning,j.root,
              (0,-.32,a),bevel=.002)


def tube_returns(j):
    # The rolled band covers the turnaround at the end of each pair of
    # passages. A few millimetres of the scalloped braze remain exposed.
    rng=random.Random(SEED+2)
    vv=[]; seams=[]
    # Filler wicks between adjacent ends. Where an extra fillet fills a
    # trough it also shortens the visible part of the scallop.
    for i in range(TUBES):
        high=rng.random()<.13
        seams.append((rng.uniform(.42,.77) if high else rng.uniform(.84,1.18),
                      rng.uniform(-.00044,.00044),high))
    for z,r,q in ((.030,.947,0),(.016,.94465,1),(.007,.9454,1),(.0036,.9483,.6),(.004,.951,0)):
        for i in range(TUBES*4):
            a=passage_angle(i,z)
            depth,dz,_=seams[i//4]
            d=depth*(.00232,.00064,0,.00059)[i%4]
            runout=.00019*sin(22*a)+.00012*sin(14*a)
            vv.append(xy(r+q*(d+.00032*cos(28*a)+.45*dz)+.00031*cos(7*a+.9),a,
                         z+runout+q*(.00017*sin(97*a)+.32*d+dz)))
    o=j.mesh('Return crowns',vv,ring_faces(TUBES*4,5),j.satin,j.root,True)
    j.exit_meshes.append(o)
    for m in (j.weld,j.spool,j.oxide,j.turning): o.data.materials.append(m)
    # Uneven braze penetration and the file burnish left on the
    # shoulders of adjacent returns. Keep these in short groups.
    code=[]
    group=[]
    while len(group)<TUBES:
        group.extend([rng.choice([0,0,0,0,2,2,4])]*rng.choice([2,3,4,7,13]))
    for k in range(4):
        for i,(depth,dz,high) in enumerate(seams):
            for t in range(4):
                if t==3 or (high and t==0 and k<3): code.append(3 if dz<-.00024 else 1)
                else: code.append(group[i] if k<3 else 2)
    o.data.polygons.foreach_set('material_index',code)


def injector(j):
    # Give the recessed face the same radiance law as the bore, with
    # the largest temperature drop behind the turned nickel margins.
    def cast(o, exposure, stain):
        attr(o,'JET_heat',exposure)
        attr(o,'JET_soak',[.365+.14*t for t in stain])
        attr(o,'JET_stored',[.64*t for t in exposure])
        attr(o,'JET_temper',stain)
        axis=o.data.attributes.new('JET_draw', 'FLOAT_VECTOR', 'POINT')
        axis.data.foreach_set('vector',[k*2.2 for v in o.data.vertices for k in v.co])
    def ring(name,section,n,tint,heat):
        o=j.turn(name,section,j.heat,n)
        cast(o, [h*(.88+.15*sin(5*i*tau/n)+.11*cos(19*i*tau/n))
                 for h in heat for i in range(n)], [t for t in tint for i in range(n)])
    ring('Injector rim',[(2.72,.196),(2.709,.203),(2.706,.214),(2.714,.23),(2.744,.237)],
         88,(.19,.37,.49,.23,.08),(.11,.35,.46,.22,.08))
    plate=j.cyl('Injector plate',(0,0,2.751),.248,.035,j.heat,j.root,n=80)
    cast(plate,[.345+.108*cos(i*tau*3/80)+.035*sin(i*tau*11/80) for i in range(160)],
         [.13]*160)
    for r in (.066,.123,.177):
        ring('Injector channel',[(2.735,r-.005),(2.728,r-.004),(2.727,r+.004),(2.735,r+.006)],
             64,(.12,.43,.56,.19),(.15,.26,.45,.21))
    # Raised injector ferrules. The mouths see the hot chamber. Keep
    # individual bores cold, with the shadows thrown by their actual lips.
    vv=[]; ff=[]; codes=[]; heat=[]; finish=[]
    rng=random.Random(SEED+4)
    for r,count in INJECTOR_ROWS:
        for i in range(count):
            p=xy(r,tau*(i+.5)/count,0)
            n=8
            first=len(vv)
            gain=rng.uniform(.78,1.17)
            for (z,d),h,t in zip(((2.735,.0047),(2.725,.0056),(2.725,.009),(2.735,.010)),
                                 (.06,.32,.58,.205),(.07,.28,.58,.09)):
                vv.extend(p+xy(d,tau*j0/n,z) for j0 in range(n))
                heat.extend([gain*h]*n)
                finish.extend([t]*n)
            ff.extend(tuple(first+t for t in f) for f in ring_faces(n,4))
            codes.extend([0]*n+[1]*n+[1]*n)
    o=j.mesh('Injector ferrules',vv,ff,j.seal,j.root,True)
    o.data.materials.append(j.heat)
    o.data.polygons.foreach_set('material_index',codes)
    cast(o,heat,finish)


def manifold(j):
    z=2.561
    j.turn('Annular manifold',[(2.414,.231),(2.401,.270),(2.413,.304),(2.454,.331),
        (2.498,.342),(2.71,.342),(2.74,.349),(2.79,.348),(2.84,.325),(2.876,.245),(2.87,.205)],
        j.steel,96)
    j.turn('Head flange',[(z-.026,.33),(z-.025,.364),(z-.022,.369),
                          (z+.02,.369),(z+.026,.36),(z+.026,.339)],j.spool,96)
    for i in range(MANIFOLD_BOLTS):
        a=tau*(i+.5)/MANIFOLD_BOLTS
        j.collar('Manifold nut',xy(.374,a,z),xy(1,a,0),.016,.017,j.turning,6)
    for i in range(SAFETIES):
        a=tau*(i*2+.5)/MANIFOLD_BOLTS
        for sign in (-1,1):
            j.line('Safety', [xy(.378+.004*sin(k*pi/14)+sign*.00178*sin(k*pi/2),
                    a+k*tau/(14*MANIFOLD_BOLTS),z+sign*.00178*cos(k*pi/2))
                    for k in range(15)],.00124,j.steel,0)


def tangent(pts,k):
    if k == len(pts)-1: return (pts[-1]-pts[-2]).normalized()
    if k == 0: return (pts[1]-pts[0]).normalized()
    return ((pts[k+1]-pts[k]).normalized()+(pts[k]-pts[k-1]).normalized()).normalized()


def curved(pts,steps=4):
    """Smooth through the hard points, matching the normals of the cuffs."""
    pts=list(map(V,pts))
    out=[]
    for i,(p,q) in enumerate(zip(pts,pts[1:])):
        d=(q-p).length
        u=tangent(pts,i)*d
        v=tangent(pts,i+1)*d
        for h in range(steps):
            t=h/steps
            out.append(p.lerp(q,t*t*(3-2*t))+(u*(1-t)-v*t)*t*(1-t))
    return out+[pts[-1]]


def gimbal(j):
    # The joint is on datum 70.135. The opposite end is a close-fitting
    # thrust plate entering the 624 mm radius stage receiver at 70.955.
    j.ball('Universal joint',(0,0,PIVOT),.24,j.dark,j.root,scale=(1,1,.84),n=32)
    j.turn('Gimbal block',[(PIVOT,.206),(3.10,.275),(3.21,.316),(3.39,.318),
        (3.69,.419),(3.71,.442),(3.74,.564),(SEAT+.024,.571)],j.spool,80)
    j.cyl('Bearing foot',(0,0,SEAT-.01),.621,.065,j.steel,j.root,n=96,bevel=.006)
    j.turn('Retainer',[(3.074,.241),(3.078,.302),(3.096,.314),(3.13,.311),(3.14,.275)],
           [j.dark,j.steel,j.turning,j.dark],64)
    for i in range(FORKS):
        a=pi/4+i*pi/2
        x=xy(1,a,0); y=xy(1,a+pi/2,0)
        head=xy(.513,a,SEAT-.026)
        pivot=xy(.437,a,PIVOT)
        axis=head-pivot
        # Cheeks of a forged fork, spanning the bearing on its tangential pin.
        for sign in (-1,1):
            section=((.32,2.648),(.371,2.663),(.499,2.926),(.494,2.98),
                     (.456,3.020),(.404,3.003),(.313,2.747))
            verts=[xy(r,a,z)+y*(.079*sign+t) for t in (-.020,.020) for r,z in section]
            n=len(section)
            faces=[tuple(range(n)),tuple(reversed(range(n,2*n)))]
            faces.extend((k,k+n,n+(k+1)%n,(k+1)%n) for k in range(n))
            j.mesh('Fork cheek',verts,faces,j.spool,j.root,bevel=.004)
        j.collar('Cross pin',pivot,y,.031,.232,j.turning)
        for sign in (-1,1):
            j.collar('Pin head',pivot+y*(sign*.112),y,.04,.016,j.dark,8)
        j.collar('Fork bearing',pivot,y,.071,.124,j.dark)
        j.rod('Socket',pivot,head,.048,j.turning,j.root,n=18)
        j.rod('Socket case',pivot+axis*.19,head,.073,j.dark,j.root,n=18)
        for t,r,h in ((.195,.086,.058),(.281,.077,.022),(.936,.086,.097)):
            j.collar('Keeper',pivot+axis*t,axis,r,h,j.steel,18)


def pump(j):
    # Four deep pinches taper out at the cinches. Between them, the cover
    # stands off the drum in short broken flutes under the pressure of the ties.
    x=PUMP_X
    center=V((x,0,0))
    def folds(a,z,r):
        t=z-2.60
        pinch=min(1.,min(abs(z-k) for k in TIES)/.117)
        gather=sum(h*exp(-123*(1-cos(a-radians(deg)+.51*t+.037*sin(z*28))))
                   for deg,h in PLEATS)
        slack=.004*sin(13*a+8*z)+.003*cos(7*a+41*z)+.004*sin(23*a+sin(4*a+20*t)*1.4)
        return .004*sin(5*a+z)+.002*sin(17*a),(.12+.88*pinch)*(gather+slack)
    stations=[(2.18,.072),(2.186,.116),(2.219,.168),(2.235,.183)]
    for z in TIES:
        stations.extend([(z-.029,.184),(z-.016,.177),(z,.174),(z+.018,.177),(z+.038,.184)])
        if z!=TIES[-1]: stations.extend([(z+.115,.187),(z+.202,.186)])
    stations.extend([(2.956,.18),(3.,.144),(3.018,.118),(3.024,.071)])
    j.turn('Pump wrap',stations,j.wrap,72,offset=center,wobble=folds)
    for i,z in enumerate(TIES):
        j.cyl('Binding',center+V((0,0,z)),.181,.029,j.spool,j.root,n=48,bevel=.0025)
        a=radians(53+6*i)
        j.box('Cinch',center+xy(.182,a,z),(.015,.056,.032),j.dark,j.root,(0,0,a),.003)
        j.collar('Clamp screw',center+xy(.187,a,z),xy(1,a,0),.01,.018,j.turning,6)
    # Stainless covers leave only the ends of the underlying pump visible.
    for z in (2.20,2.99):
        j.cyl('Hub',(x,0,z),.123,.094,j.dark,j.root,n=28,bevel=.006)
        j.cyl('Hub ring',(x,0,z+(-.042 if z<2.4 else .042)),.133,.025,j.steel,j.root,n=32)
    j.rod('Pump riser',(.327,0,2.734),(x,0,2.734),.073,j.spool,j.root,n=24)
    j.collar('Boss',(.353,0,2.734),(1,0,0),.096,.035,j.turning,24)


def feedlines(j):
    # The four branches run between the diagonals of the trunnion support,
    # clearing the ram cylinders. Terminate in the external jacket at hoop 7.
    for i in range(FEEDS):
        a=radians(26+90*i)
        z0=BAND_Z[6]
        pts=[xy(r,a+radians(s),z) for r,s,z in
             ((.492,0,SEAT+.027),(.527,0,3.56),(.566,0,3.275),(.584,-1,3.051),
              (.552,0,2.83),(.501,2,2.66),(.437,4,2.483),(.396,5,2.285),
              (.424,4,2.076),(.551,2,1.82),(.691,0,1.564),(.767,-2,1.371),
              (.768,-3,1.258),(.726,-3,z0+.024),(.689,-3,z0+.008))]
        j.line('Feed',curved(pts,4),.041,j.steel if i==1 else j.turning,4)
        d=xy(1,a-radians(3),.405).normalized()
        end=xy(radius(z0),a-radians(3),z0)
        j.spindle('Inlet weld',end,d,[(-.006,.060),(.009,.066),(.019,.066),
                  (.028,.052),(.039,.04)],[j.dark,j.quench,j.spool,j.turning],20)
        for k in COLLAR_STATIONS:
            u=tangent(pts,k)
            p=pts[k]
            j.spindle('Duct flange',p,u,[(-.030,.039),(-.024,.053),(-.019,.056),
                      (.017,.056),(.022,.052),(.029,.039)],
                      [j.oxide,j.turning,j.spool,j.steel,j.dark],16)
            j.collar('Part line',p-u*.004,u,.057,.005,j.dark)
        # The clip at each bridge doubles over the pipe. Two seats
        # show a polished arc where they have been pulled along the line.
        for ix,k in enumerate(CLAMP_STATIONS):
            u=tangent(pts,k)
            p=pts[k]+u*CLIP_OFFSETS.get((i,ix),0.)
            j.collar('Saddle',p,u,.049,.031,j.steel)
            if (i,ix) in SCUFF: j.collar('Rubbed seat',p+u*.028,u,.0419,.026,j.turning)
            r=(.312,.333,radius(p.z)+.003)[ix]
            dst=xy(r,math.atan2(p.y,p.x),p.z)
            j.rod('Bridge',p,dst,.017,j.dark,j.root,n=10)
            axis=(p-dst).normalized()
            if ix==2:
                axis.z=.525
                axis.normalize()
            j.collar('Anchor',dst+.01*axis,axis,.032,.039,j.spool,12)
            y=xy(1,a+pi/2,0)
            j.collar('Clamp screw',p+y*.045,y,.013,.018,j.turning,6)


def supply(j):
    # One insulated feed from the plate, via the wrapped pump, into the
    # side of the jacket. Form the elbow in a slow sweep, with swaged ends.
    x=PUMP_X
    pts=list(map(V,[(.488,0,SEAT+.017),(.52,0,3.572),(x,0,3.30),
                    (x,0,2.99),(x,0,2.197),(x+.026,0,2.040),
                    (.692,0,1.845),(.809,0,1.638),(.851,0,1.446),
                    (.817,0,1.281),(.763,0,1.23),(.702,0,1.204)]))
    j.line('Supply',curved(pts,7),.092,j.steel,10)
    # Corrugations absorb expansion of the supply. The sleeve is
    # centered on its own short straight between the two elbows.
    d=tangent(pts,6)
    section=[]; skins=[]
    for i in range(BELLOWS):
        at=(i-BELLOWS*.5)*.017
        section.extend((at+u,r) for u,r in ((0,.091),(.004,.099),(.009,.102),(.013,.099)))
        skins.extend((j.quench,j.steel,j.turning,j.spool))
    section.append((.017*BELLOWS*.5,.09))
    j.spindle('Supply bellows',pts[6],d,section,skins,32)
    for k in (1,5,7):
        p=pts[k]; u=tangent(pts,k)
        j.spindle('Expansion joint',p,u,[(-.048,.09),(-.041,.108),(-.037,.115),
                  (.037,.115),(.043,.108),(.049,.09)],
                  [j.quench,j.turning,j.spool,j.steel,j.oxide],22)
        for w in (-.016,.006,.028):
            j.collar('Swage',p+u*w,u,.118,.01,j.steel,22)
    j.spindle('Elbow foot',(.713,0,1.209),(1,0,.415),[(-.056,.096),(-.038,.117),
              (-.018,.119),(-.006,.119),(.014,.09)],[j.dark,j.steel,j.turning,j.spool],28)


def sensing_lines(j):
    # A paired instrument run leaves the supply inlet, bends around the
    # bellows and lands at the hub below the blanket. Tie to the existing
    # ferrules, with a little free length around the expansion sleeve.
    pts=list(map(V,[(.725,.083,1.212),(.803,.123,1.247),(.867,.126,1.327),
          (.86,.124,1.449),(.815,.142,1.636),(.764,.134,1.756),
          (.694,.118,1.860),(.618,.142,2.04),(.595,.126,2.132),(.591,.103,2.180)]))
    for sign in (-1,1):
        points=[p+tangent(pts,k).cross(V((0,1,0))).normalized()*(sign*.0104)
                for k,p in enumerate(pts)]
        j.line('Sense',curved(points,4),.0073,j.steel if sign<0 else j.lead)
        for k in (1,8):
            j.collar('Ferrule',points[k],tangent(points,k),.0099,.028,j.turning,8)
    for k in (4,7):
        p=V(pts[k])
        j.rod('Tie foot',p,p-V((.008,.065,0)),.012,j.spool,j.root,n=10)
        j.collar('Tie',p,tangent(pts,k),.020,.015,j.dark,12)


def braid_nodes(m):
    # Interlaced counter-wound bundles. Coordinates measure developed
    # distance around and along each hose in pitches of the braid.
    n=m.node_tree.nodes
    link=m.node_tree.links.new
    uv=n.new('ShaderNodeTexCoord'); uv.location=(-2180,0)
    sep=n.new('ShaderNodeSeparateXYZ'); sep.location=(-2000,0)
    link(uv.outputs['UV'],sep.inputs[0])
    def op(kind,a,b,x,y):
        e=n.new('ShaderNodeMath'); e.operation=kind; e.location=(x,y)
        link(a,e.inputs[0])
        if isinstance(b,(float,int)): e.inputs[1].default_value=b
        elif b is not None: link(b,e.inputs[1])
        return e.outputs[0]
    def strand(side,y):
        run=op(side,sep.outputs[0],sep.outputs[1],-1800,y)
        return op('SINE',op('MULTIPLY',run,tau,-1610,y),None,-1430,y)
    crown=op('MAXIMUM',strand('ADD',560),strand('SUBTRACT',320),-1240,500)
    bump=n.new('ShaderNodeBump')
    bump.location=(-450,480)
    bump.inputs['Strength'].default_value=.6
    bump.inputs['Distance'].default_value=.00061
    link(crown,bump.inputs['Height'])
    link(bump.outputs['Normal'],n['Principled BSDF'].inputs['Normal'])


def flexible(j):
    braid_nodes(j.braid)
    for i in range(FEEDS):
        a=radians(61+90*i)
        pts=[xy(r,a+radians(da),z) for r,da,z in
             ((.473,0,3.753),(.52,0,3.603),(.609,1,3.458),
              (.662,-2,3.167),(.632,-5,2.935),(.554,-4,2.629),
              (.448,1,2.475),(.381,2,2.464),(.302,2,2.475))]
        path=curved(pts)
        rx=tangent(path,0).orthogonal().normalized()
        vv=[]; dist=[0.]; n=10; r=.017
        for k,p in enumerate(path):
            w=tangent(path,k)
            if k: dist.append(dist[-1]+(p-path[k-1]).length)
            rx=(rx-w*rx.dot(w)).normalized()
            ry=w.cross(rx)
            vv.extend(p+(rx*cos(tau*h/n)+ry*sin(tau*h/n))*r for h in range(n))
        o=j.mesh('Flex hose',vv,ring_faces(n,len(path)),j.braid,j.root,True)
        uv=o.data.uv_layers.new(name='JET_Weave')
        for k in range(len(path)-1):
            for h in range(n):
                for l,(q,t) in enumerate(((0,0),(1,0),(1,1),(0,1))):
                    uv.data[4*(k*n+h)+l].uv=(14*(h+q)/n,dist[k+t]*14/(tau*r))
        for k in BOOT_STATIONS[i]:
            d=tangent(pts,k)
            j.spindle('Boot',pts[k],d,[(-.049,.016),(-.040,.026),(.025,.028),(.045,.026),(.052,.016)],
                      [j.dark,j.seal,j.spool,j.turning],12)
        if i==SPLICE[0]:
            k=SPLICE[1]
            j.collar('Field splice',pts[k],tangent(pts,k),.021,.071,j.dark)


def actuators(j):
    for deg in RAM_ANGLES:
        a=radians(deg)
        z=BAND_Z[8]
        lo=xy(radius(z)+.071,a,z)
        hi=xy(.536,a,SEAT-.004)
        d=hi-lo
        j.rod('Pushrod',lo,lo.lerp(hi,.4),.043,j.turning,j.root,n=20)
        j.rod('Actuator',lo.lerp(hi,.34),hi,.081,j.spool,j.root,n=24)
        for k in (.34,.37,.72,.954):
            j.collar('Barrel end',lo.lerp(hi,k),d,.091,.049,j.steel,24)
        j.ball('Bearing',lo,.077,j.dark,j.root,n=16)
        y=xy(1,a+pi/2,0)
        j.collar('Bearing pin',lo,y,.032,.213,j.turning)
        for sign in (-1,1):
            j.box('Lug',lo-xy(.013,a,0)+y*(sign*.071),(.114,.033,.092),
                  j.steel,j.root,(0,-.51,a),bevel=.012)
            path=[lo+d*t+y*(sign*dy) for t,dy in
                  ((.413,.072),(.44,.104),(.474,.124),(.801,.124),(.86,.107),(.878,.07))]
            j.line('Oil line',curved(path,3),.011,j.oxide)
            for k in (1,4):
                j.collar('Union',path[k],tangent(path,k),.019,.031,j.turning,6)


def unload(j):
    """Let the free edge spring back by up to about 1.2 mm as
    pressure goes away. Leave the hoop, shell and thrust bearing rigid.
    An elastic reconstruction. It is the glint that registers the motion."""
    def movement(p):
        a=math.atan2(p.y,p.x)
        free=max(0.,min(1.,(.033-p.z)/.031))
        swing=.00034*sin(4*a+.86)+.00017*sin(9*a-.27)
        flare=.00027+.00036*cos(2*a-.28)
        tilt=(math.hypot(p.x,p.y)-.966)*(.023*sin(7*a+1.38)+.013*cos(14*a))
        return xy(flare,a,swing+tilt)*free
    keys=[]
    for obj in j.exit_meshes:
        obj.shape_key_add(name='JET_Cold',from_mix=False)
        load=obj.shape_key_add(name='JET_Loaded',from_mix=False)
        load.slider_min=-.2
        data=obj.data.shape_keys
        data.name=obj.name+'.Deflection'
        for v in load.data:
            v.co+=movement(v.co)
        keys.append((data,load))
    heads=[(o,o.location.copy(),movement(o.location)) for o in j.peens]
    @base.on_shot
    def cycle(sid):
        for owner,key in keys:
            owner.animation_data_clear()
            key.value=0.
            if sid=='S1':
                for frame,value in UNLOAD:
                    key.value=value
                    key.keyframe_insert('value',frame=base.CUTOFF+frame)
                owner.animation_data.action.name=owner.name
                base.linear(owner)
        for ob,p,d in heads:
            ob.animation_data_clear()
            ob.location=p
            if sid=='S1':
                for frame,value in UNLOAD:
                    ob.location=p+d*value
                    ob.keyframe_insert('location',frame=base.CUTOFF+frame)
                ob.animation_data.action.name=ob.name+'.Deflection'
                base.linear(ob)


def build():
    j=Engine()
    initial=list(j.root.children)
    metals(j)
    wall(j,False)
    wall(j,True)
    throat(j)
    lip(j)
    tube_returns(j)
    straps(j)
    fasteners(j)
    laps(j)
    unload(j)
    injector(j)
    j.prefix='JET_Head'
    manifold(j)
    gimbal(j)
    pump(j)
    feedlines(j)
    supply(j)
    sensing_lines(j)
    flexible(j)
    actuators(j)
    # Replace only this J-2's shared solids, leaving its pivot in service.
    for o in initial:
        if o.type in {'MESH','CURVE'} and o.name.startswith('JET_'):
            o.hide_render=True
            o.hide_viewport=True
