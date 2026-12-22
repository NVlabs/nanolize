"""LIFE • The First Weighing. All lengths in m, local frame numbers at 24 fps.
Call build() on the common set. No handlers, caches, prior-frame dependence or external data.
The top-level build calls runoff, gulls, insects and plume in turn.
Reels.get reuses meshes and objects between non-overlapping water events.
Keep the independent random seeds when tuning one kind of movement.
The two generated images, for interference and curling steam, are packed here.
"""
from math import sin, cos, pi, tau, sqrt, exp, atan2
from random import Random
import bpy
from mathutils import Vector
import base as B

WATER_SEED, POOL_SEED, MOTH_SEED, PLUME_SEED = 1797, 886, 5437, 552
# Quieter pulses interleaved with the seven hard pings in the soundtrack
SOFT_HITS = (-8, -3, 1.4, 4.1, 9.4, 15.7, 18.1, 24.4, 29.8, 36.2, 39.7, 45.1,
             50.7, 57.65, 59.35, 62.55, 68.1, 73.3, 81.3, 84.2, 86.9, 90.4,
             96.3, 98.15, 100.4, 106.15, 109.7, 116.2, 119.7, 123, 126, 131)
WEIR_COUNTS = (15, 24, 18)
LEAK_COUNTS = (28, 17, 21)
POOL_HITS = (-21,-16,-12,-9,-6,-2, 2,7,10,15,18,22,27,30,32,36,38,41,44,46,50,54,57,60,65,
             70,77,81,85,89,93,96,98,101,104,108,110,115,118)
MOTHS, PRIMARIES = 9, 7
FLOCK = ((0,0,0),(2.26,-1.4,.94),(-1.43,2.08,-.125),(-2.52,-.56,1.013))
FPS = 24
WIND = Vector(B.WIND)
Z = Vector((0,0,1))


# Rinse, runoff and gravel splash geometry
THREAD_SEED, CROWN_SEED = 1274, 197
PAIL_AZIMUTH = 88
PAIL_SPRAY, TAIL_DROPS = (8, 16), (3, 5)
FLOOR_SPRAY, POOL_SPRAY = 6, 5
CROWN_VARIANTS = 4
SKIRT_VARIANTS = 3
FOAM_COUNTS = (6,13)
SPRAY_SEED = 2424
# Valve pressure and discharge durations in frames. The strongest releases
# coincide with the seven pail beats, quieter ones are subframe-timed.
PULSE_WIDTHS = (1.88, 1.99)
PULSE_LENGTHS = ((.96,1.94), (2.02,2.82))
TAP_SEGMENTS = 56
TAP_AZIMUTH = 12
TAP_SUBSTEPS = 2
DROPLET_VARIANTS = 6
STAIN_SEED = 608
GUTTER_FINGERS = (2,1,1)
SPECKLE_COUNTS = (32,48,42)
MELT_MERGE_DIVISOR = 3
SURGE_SEED = 16117
SURGE_SPRAY = (9,5,6)
SURGE_LAGS = (-6.4,-2.8,2.1)
SURGE_TIMES = (1.58,.96,1.18)

# Moving optical film above the existing puddle, no replacement water.
POOL_FILM_Z = .00169  # shallow crest, clears the 1.5 mm blockout water too
POOL_DEPTH = .0092
POOL_SLOPE = .283
SLOPE_LUT = (512,160)
POOL_LIFETIME = 31

# Flapping frequency and anatomy
BEAT_PHASES = 18
BEAT_PERIODS = (8.46,9.07,7.64,9.86)
WING_FEATHER_ROWS = 7

# Vapour. PLUME_EMISSION controls the contribution from the backlit layers.
PLUME_W,PLUME_H = 312, 368
PLUME_RECT = (-.312,.094,.478)
PLUME_EMISSION = .159
PLUME_SCATTER = .118
SEEDS_PER_FRAME = 1216
EDDY_FRAMES = tuple(range(-42,122,9))

GONE = (.000001,)*3


def gust(f):
    return sum(exp(-((f-a)/8.)**2) for a in B.GUSTS)


def obj(name, data=None, at=(0,0,0), parent=None):
    o = bpy.data.objects.new('LIFE_'+name, data)
    COL.objects.link(o)
    o.parent = parent
    o.location = at
    return o


def mesh(name, verts, faces, mat, smooth=True):
    me = bpy.data.meshes.new('LIFE_'+name)
    me.from_pydata(verts, [], faces)
    if smooth:
        me.polygons.foreach_set('use_smooth',[True]*len(faces))
    me.materials.append(mat)
    me.update()
    return me


def material(name, rgb, rough=.38, metal=0., light=0.):
    m = bpy.data.materials.new(('LIFE_EMIT_' if light else 'LIFE_')+name)
    m.use_nodes = True
    bs = m.node_tree.nodes.get('Principled BSDF')
    for key, val in [('Base Color',(*rgb,1)),('Roughness',rough),('Metallic',metal)]:
        bs.inputs[key].default_value = val
    if light:
        bs.inputs['Emission Color'].default_value=(*rgb,1)
        bs.inputs['Emission Strength'].default_value=light
        m.cycles.emission_sampling = 'NONE'
    return m


def water():
    """Clear, low-roughness water with a split glint at grazing incidence.
    The narrow warm and broad cool reflected strips simulate sources too small
    to sample on fast 3-5 pixel facets. There are no additional light objects.
    """
    m=material('Prism',(.62,.79,.84),.042,.062,1)
    nt=m.node_tree
    s=nt.nodes.get('Principled BSDF')
    s.location=(100,0)
    nt.nodes.get('Material Output').location=(450,0)
    s.inputs['IOR'].default_value=1.333
    s.inputs['Transmission Weight'].default_value=.965
    def node(kind,x,y):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    link=nt.links.new
    tc=node('TexCoord',-1330,20)
    camera=node('LightPath',-400,-395)
    def glint(d,exponent,colour,y):
        proj=node('VectorMath',-1090,y)
        proj.operation='DOT_PRODUCT'
        link(tc.outputs['Reflection'],proj.inputs[0])
        proj.inputs[1].default_value=Vector(d).normalized()
        limit=node('Math',-900,y)
        limit.operation='MAXIMUM'
        link(proj.outputs['Value'],limit.inputs[0])
        limit.inputs[1].default_value=0.
        power=node('Math',-720,y)
        power.operation='POWER'
        link(limit.outputs[0],power.inputs[0])
        power.inputs[1].default_value=exponent
        scale=node('VectorMath',-530,y)
        scale.operation='SCALE'
        link(power.outputs[0],scale.inputs['Scale'])
        scale.inputs[0].default_value=colour
        return scale.outputs[0]
    lines=[glint((1,.52,.065),9,(.61,.95,1.49),355),
           glint((-.86,-.26,.38),32,(2.29,1.72,1.17),107),
           glint((-.29,.44,.90),47,(4.0,3.19,2.11),-155),
           glint((.92,-.28,-.41),17,(1.22,1.74,2.07),-432),
           glint((-.86,.36,-.35),36,(1.98,1.46,.86),-673)]
    # Strip reflection of the stall opening and a much narrower tube.
    # These hold for a moment on a rounded tip even in a blurred exposure.
    lines.extend((glint((-.47,-.48,.75),34,(1.93,1.48,1.04),-950),
                  glint((.30,-.91,.26),41,(.92,1.31,1.74),-1190)))
    total=lines[0]
    for k,line in enumerate(lines[1:]):
        add=node('VectorMath',-324+k*165,240-k*142)
        add.operation='ADD'
        link(total,add.inputs[0])
        link(line,add.inputs[1])
        total=add.outputs[0]
    link(total,s.inputs['Emission Color'])
    # A different fraction of each fragment catches the strip reflected
    # along its edge. Keep its glint out of secondary and shadow rays.
    info=node('ObjectInfo',-870,-1460)
    strength=node('MapRange',-606,-1280)
    link(info.outputs['Random'],strength.inputs['Value'])
    strength.inputs['To Min'].default_value=.625
    strength.inputs['To Max'].default_value=1.086
    visible=node('Math',-210,-418)
    visible.operation='MULTIPLY'
    link(camera.outputs['Is Camera Ray'],visible.inputs[0])
    link(strength.outputs[0],visible.inputs[1])
    link(visible.outputs[0],s.inputs['Emission Strength'])
    return m


def key(o,f,p=None,s=None,r=None):
    for path,value in [('location',p), ('scale',s), ('rotation_euler',r)]:
        if value is not None:
            setattr(o,path,value)
            o.keyframe_insert(path,frame=float(f))


def stitch(n, rows, reverse=False):
    faces=[]
    for j in range(rows-1):
        for i in range(n):
            a,b = j*n+i, j*n+(i+1)%n
            faces.append((a,a+n,b+n,b) if reverse else (a,b,b+n,a+n))
    return faces


def lathe(name, profile, mat, n=12, bend=0, phase=0):
    verts=[]
    for j,(z,r) in enumerate(profile):
        u = j/(len(profile)-1)
        for i in range(n):
            a=tau*i/n
            d=r*(1+.052*cos(3*a+u*3+phase))
            verts.append((d*cos(a)+bend*sin(7*u+phase),d*sin(a)+bend*.66*sin(10*u),z))
    faces=stitch(n,len(profile))
    faces.extend([tuple(reversed(range(n))),tuple(range(len(verts)-n,len(verts)))])
    return mesh(name,verts,faces,mat)


def pearl(name,mat,n=9,m=7):
    profile=[(-cos(.06+(pi-.12)*j/m),sin(.06+(pi-.12)*j/m)) for j in range(m+1)]
    return lathe(name,profile,mat,n)


class Reels:
    """Allocate another object only if every previous one is still in shot."""
    def __init__(self,name,data):
        self.name,self.data,self.slots=name,data,[]
    def get(self,start,end):
        for slot in self.slots:
            if all((b<start-1 or a>end+1) for a,b in slot[1]):
                slot[1].append((start,end))
                return slot[0]
        data=self.data() if callable(self.data) else self.data
        o=obj('%s_%02d'%(self.name,len(self.slots)),data)
        o.visible_shadow=False
        self.slots.append((o,[(start,end)]))
        return o


# Pail: the lip of a rising water sheet is thickened and irregular.
# Pavement: a much flatter skirt breaks up into disjoint fingers.


def crown_mesh(i,ground=False):
    rng=Random(CROWN_SEED+i+193*ground)
    n=46 if ground else 88
    teeth=rng.randint(6,11)
    ridges=[(tau*(j+rng.uniform(-.26,.26))/teeth,rng.uniform(.06,.19),rng.uniform(.19,.92))
            for j in range(teeth)]
    v=[]
    profile=([(1.24,-.21),(1.02,.19),(1.15,.74),(1.23,.97),(1.08,.88),(.82,.21),(.38,-.12)]
        if ground else [(1.43,-.032),(1.01,.054),(.834,.22),(.93,.63),(1.12,.91),
                        (1.14,.994),(1.064,1),(.981,.88),(.786,.43),(.705,.213),(.49,-.041)])
    for radius,h in profile:
        for k in range(n):
            a=tau*k/n
            ridge=max(w*exp(-(((a-theta+pi)%tau-pi)/sd)**2) for theta,sd,w in ridges)
            sheet=.235+.12*sin(3*a+1.58*i)+.108*cos(5*a+i)
            z=h*(sheet+.944*ridge)
            d=(radius+.082*cos(5*a)+(.36 if ground else .124)*h*ridge)*(1+.108*sin(3*a+i))
            if ground:
                z-=.2*max(0,sin(3*a+i))**2
                d*=.8+.203*cos(5*a+i)+.13*sin(8*a)+.061*cos(16*a)
            v.append((d*cos(a)+.25*z,d*sin(a)-.11*z,z))
    name='Skirt' if ground else 'CrownSheet'
    return mesh(name+str(i),v,stitch(n,len(profile)),WATER)


def wave_shader():
    """Open film on an existing plane. Only show the sloped shoulders of a
    wave. The interior and edges transmit the actual pail/pavement reflection."""
    m=material('Capillary',(.36,.43,.49),.062,.91,.2)
    nt=m.node_tree
    nt.nodes.get('Material Output').location=(600,125)
    body=nt.nodes.get('Principled BSDF')
    body.location=(-10,-70)
    link=nt.links.new
    def node(kind,x,y):
        a=nt.nodes.new('ShaderNode'+kind)
        a.location=x,y
        return a
    ob=node('ObjectInfo',-620,440)
    att=node('Attribute',-620,220)
    att.attribute_name='LIFE_Shoulder'
    opacity=node('Math',-345,350)
    opacity.operation='MULTIPLY'
    link(att.outputs['Fac'],opacity.inputs[0])
    link(ob.outputs['Alpha'],opacity.inputs[1])
    clear=node('BsdfTransparent',20,260)
    mix=node('MixShader',377,180)
    link(opacity.outputs[0],mix.inputs[0])
    link(clear.outputs[0],mix.inputs[1])
    link(body.outputs[0],mix.inputs[2])
    link(mix.outputs[0],nt.nodes.get('Material Output').inputs['Surface'])
    tc=node('TexCoord',-1120,-30)
    split=node('SeparateXYZ',-930,-30)
    link(tc.outputs['Reflection'],split.inputs[0])
    # Shallow light near the horizon, weak tone of the overcast above it.
    ramp=node('ValToRGB',-713,-60)
    ramp.color_ramp.elements[0].color=(.025,.032,.037,1)
    ramp.color_ramp.elements[1].color=(.08,.069,.041,1)
    for d,c in [(.027,(.03,.049,.058,1)),(.083,(.82,1.05,1.31,1)),
                (.156,(.32,.43,.51,1)),(.245,(.015,.022,.029,1)),(.61,(.018,.018,.019,1)),(.69,(.91,.7,.48,1)),(.77,(.038,.034,.031,1))]:
        ramp.color_ramp.elements.new(d).color=c
    link(split.outputs['Z'],ramp.inputs[0])
    link(ramp.outputs[0],body.inputs['Emission Color'])
    # Suppress secondary emission in other water and the ice.
    path=node('LightPath',-726,-414)
    level=node('Math',-369,-417)
    level.operation='MULTIPLY'
    link(path.outputs['Is Camera Ray'],level.inputs[0])
    level.inputs[1].default_value=.61
    link(level.outputs[0],body.inputs['Emission Strength'])
    return m


def ring_mesh(n,i):
    v=[]
    cover=[]
    profile=[(-.076,.00,0),(-.047,.09,.32),(-.020,.66,1),(-.009,.93,.84),
             (.004,1,.14),(.018,.75,.82),(.037,.24,1),(.055,.065,.17),(.074,0.,0)]
    for dr,z,alpha in profile:
        for j in range(n):
            a=tau*j/n
            r=1+dr*(.88+.106*cos(5*a+i))+.013*sin(6*a+i)+.006*sin(9*a-i)
            r+=.023*cos(3*a+i)+.014*sin(4*a-1.28*i)
            height=.79+.17*cos(4*a+i)+.13*sin(9*a)+.089*sin(13*a)
            if i%2: height-=.69*max(0,sin(3*a+i))**2
            v.append((r*cos(a),r*sin(a),max(height,.025)*z))
            cover.append(alpha*min(1,max(0,height*1.31))*(.96+.04*sin(21*a+i)))
    me=mesh('Capillary%d'%i,v,stitch(n,len(profile),True),RIPPLE)
    me.attributes.new('LIFE_Shoulder','FLOAT','POINT').data.foreach_set('value',cover)
    return me


def pail_waves(point,t,rmax,dur,h,rng):
    # Two related, slightly eccentric pulses at different propagation speeds.
    # Smoothly attenuate reflected light too as geometry sinks to plane height.
    for k in range(2):
        start=t+1.26*k
        bank=WAVES[rng.randrange(len(WAVES))]
        o=bank.get(start,start+dur)
        angle=rng.random()*tau
        key(o,start-.14,point,GONE,(0,0,angle))
        squeeze=rng.uniform(.901,1)
        for u,dr,amp,a in [(0,.08,.12,0),(.14,.244,1,.86),(.42,.507,.83,1),
                           (.72,.785,.56,.68),(.88,.92,.29,.3),(1,1,.019,0)]:
            r=rmax*dr*(1-.076*k)
            shift=Vector((cos(angle),sin(angle),0))*(.002+.004*k)*sin(u*pi)
            key(o,start+dur*u,p=point+shift,s=(r,r*squeeze,h*amp*(1-.24*k)))
            o.color=(1.,1.,1.,a*(1-.29*k)*.68)
            o.keyframe_insert('color',index=3,frame=start+dur*u)
        key(o,start+dur+.18,point,GONE,(0,0,angle))


def air_beads(p,t,power):
    # Glinting air brought to the surface by the returning jet. Small groups
    # drift outwards, then sink or break before the side of the pail.
    rng=Random(SPRAY_SEED+int(t*73))
    count=FOAM_COUNTS[int(power>.79)]
    az=rng.random()*tau
    for j in range(count):
        if j%4==0:
            az+=rng.uniform(.96,2.81)
            dist=rng.uniform(.043,.104)
        angle=az+rng.uniform(-.16,.16)
        radius=rng.uniform(.00128,.00347)*sqrt(power)
        start=t+rng.uniform(.7,2.3)
        life=rng.uniform(3.4,12.1)
        a=FROTH.get(start-.12,start+life+.23)
        d=Vector((cos(angle),sin(angle),0))
        q=p+d*(.018*power)+Z*.00028
        key(a,start-.12,q,GONE)
        for u,k in [(0,.29),(.14,1),(.38,.94),(.71,.78),(.91,.69),(1,.015)]:
            pos=q+d*(dist-.02)*sqrt(u)+WIND*(.0031*u)
            r=k*radius
            key(a,start+u*life,pos,(r*1.038,r,r*.94))
        key(a,start+life+.16,pos,GONE)


def burst(point,t,power,rng,pail=False,small=False):
    # A thrown sheet, rebound and individual parabolas. Elongation follows
    # the velocity vector; orientation reverses on the way down.
    ground=not (pail or small)
    bank=SKIRTS if ground else CROWNS
    c=bank[rng.randrange(len(bank))].get(t,t+3.81)
    a=rng.random()*tau
    power*=rng.uniform(.88,1.13)
    key(c,t-.11,point,GONE,(0,0,a))
    speed=1.26 if ground else (1.11 if small else 1)
    profile=[(0,.006,.003),(.7,.022,.047),(1.48,.033,.031),(2.45,.042,.012),(3.24,.048,.002),(3.66,.05,0)]
    for u,r,h in profile:
        sx=r*power*(1.28 if ground else 1)
        zz=h*power*(.48 if ground else (.80 if small else 1))
        loc=point-Z*((.0025 if ground else .001)*max(0,(u-2)/1.66))
        key(c,t+u/speed,loc,(sx,sx*.907,zz))
    key(c,t+3.78/speed,loc,GONE,(0,0,a))
    n=PAIL_SPRAY[int(power>.84)] if pail else (POOL_SPRAY if small else FLOOR_SPRAY)
    for j in range(n):
        angle=a+j*tau/n+rng.uniform(-.35,.35)
        life=rng.uniform(3.52,6.95)*sqrt(power)
        d=min(.095 if ground else .102,life*rng.uniform(.008,.026)*power)
        if ground:
            life*=.88
            # A hard boundary for the outermost eave splash fragments.
            closest=min((point-Vector(plug)).xy.length for plug in B.GUTTER_LEAKS)
            if closest<.22:
                d=min(d,max(.009,(.204-closest-.011*power)/1.30))
        r=rng.uniform(.0015,.00349)*sqrt(power)
        v=Vector((cos(angle),sin(angle),0))
        start=t+rng.uniform(.22,.87)
        hop=(ground and j==0)
        o=SPRAY.get(start,start+life*1.5)
        key(o,start-.17,point,GONE,(0,.34,angle))
        for i in range(7):
            u=i/6
            peak=4.905*(life/FPS)**2
            height=peak*u*(1-u)
            pitch=atan2(d,peak*(1-2*u))
            scale=(r,r,r*(1+.22*d/.1+abs(2*u-1)*1.49))
            key(o,start+u*life,point+v*(.011*power+u*d)+Z*height,scale,(0,pitch,angle))
        if hop:
            for u in (.18,.37):
                foot=point+v*(.011*power+(1+u*.77)*d)
                key(o,start+life*(1+u),foot+Z*(peak*u*(.37-u)),(r*.7,r*.8,r),(0,atan2(d,peak*(.37-2*u)),angle))
        key(o,start+life*(1.37 if hop else 1)+.15,tuple(o.location),GONE,tuple(o.rotation_euler))
    if pail:
        jet=JETS.get(t+1,t+5)
        key(jet,t+1,point,GONE,(0,rng.uniform(-.22,.22),a))
        for dt,r,h in [(1.47,.016,.009),(2.44,.007,.066),(3.22,.005,.048),(4.92,.015,.0001)]:
            key(jet,t+dt,s=(power*r,power*r,power*h))
        key(jet,t+5.08,point,GONE,tuple(jet.rotation_euler))
        air_beads(point,t,power)
        recoil(point,t,power,a)

def recoil(point,t,power,a):
    """A narrow return jet pinches off above the crown. The separated
    heads decelerate towards the top, where a full round glint is visible.
    A pair of tiny, short lived rings traces the returning head."""
    rng=Random(8379+int(79*t))
    for j in range(3 if power>.81 else 2):
        delay=1.91+rng.uniform(-.21,.21)+.28*j
        start=t+delay
        az=a+rng.uniform(-.84,.84)+j*2.39
        reach=rng.uniform(.022,.076)
        d=Vector((cos(az),sin(az),0))
        z=.041*power
        speed=(1.34-.152*j)*sqrt(power)*rng.uniform(.90,1.17)
        life=(speed+sqrt(speed*speed+19.62*z))/9.81*FPS
        radius=(.0047-.00112*j)*power**.58
        bead=SPRAY.get(start-.2,start+life+.22)
        key(bead,start-.16,point+Z*z,GONE,(0,0,az))
        for k in range(12):
            u=k/11
            age=u*life/FPS
            height=max(0,z+age*(speed-4.905*age))
            angle=atan2(reach*FPS/life,speed-9.81*age)
            r=radius*(1-.11*cos(13*u+j))
            h=r*(1.04+.92*abs(speed-9.81*age))
            pos=point+Z*height+d*(reach*u)
            key(bead,start+life*u,pos,(r,r*.96,h),(0,angle,az))
        key(bead,start+life+.17,pos,GONE)
        if j<=1:
            small_wake(pos,start+life,(.041-.006*j)*sqrt(power),.00214,az,6.3)

def small_wake(pos,t,radius,depth,az,life):
    """Concentric arcs break in the rough wet film after drops return."""
    o=RIPPLES.get(t-.2,t+life+.3)
    key(o,t-.13,pos,GONE,(0,0,az))
    for u,amp,alpha in [(0,.11,0),(.16,1,.83),(.49,.75,.63),(.78,.44,.4),(1,.046,0)]:
        r=radius*(.25+.75*u)
        key(o,t+life*u,s=(r,.913*r,depth*amp))
        o.color=(1,1,1,alpha)
        o.keyframe_insert('color',index=3,frame=t+life*u)
    key(o,t+life+.16,pos,GONE,(0,0,az))


# Distinct discharge profiles, with time in frames from leading edge to tail.
# The large packets continue to pour for ~2 frames after the tap ping.


def column(source, target, start, t, v0, offset, width, pulse, seed, name, pool=None):
    """Stretch, neck down, sever and strike. Each slice leaves the same lip
    at a different instant. Endpoints are clipped by the water level during
    impact. No remeshing is required, just a short set of deformation keys.
    """
    n,rows=TAP_AZIMUTH,TAP_SEGMENTS
    rgen=Random(seed)
    phi,theta,psi=[rgen.random()*tau for i in range(3)]
    modes=[rgen.uniform(3.1,5.1)*tau,rgen.uniform(6.1,8.8)*tau,rgen.uniform(10,13)*tau]
    length=source.z-target.z
    end=t+pulse
    hstep=1/TAP_SUBSTEPS
    def draw(f):
        verts=[]
        # Convert leading and trailing time to the section of pulse in air.
        head=max(0,min(1,(f-t)/pulse))
        tail=max(0,min(1,(f-start)/pulse))
        for j in range(rows+1):
            # Spend a few more samples at the two curved tips.
            b=j/rows
            u=head+(tail-head)*(.46*b+.27*(1-cos(pi*b)))
            age=max(0,(f-start-pulse*u)/FPS)
            speed=v0+age*9.81
            depth=min(length,age*(v0+4.905*age))
            frac=depth/length
            # The leading bulb rounds out under surface tension, leaving a
            # thinner neck behind it. The travelling oscillations grow later.
            w=sin(phi+modes[0]*u+5*frac)*.245+cos(theta+modes[1]*u+7*frac)*.17+sin(psi+modes[2]*u-6*frac)*.086
            neck=1.0-(.35+.41*frac)*sin(tau*(u*1.39+.18)+phi)**8
            d=width*(v0/speed)**.28
            spatial=max(.027,min(.215,.009/(speed*pulse/FPS+.021)))
            toe=(.83+.14*cos(phi))*exp(-((u-spatial)/(spatial*1.18))**2)
            headsize=(.34+.185*sin(theta+1.3))*exp(-((u-1+spatial)/(1.68*spatial))**2)
            endcaps=(toe+headsize)*min(1,.57+depth*5.2)
            # Finite bulges pinch down into short, optically distinct lobes.
            chunks=1+.37*sin(17*u+phi+frac*3.4)+.16*cos(34*u+3*phi)
            r=d*max(.073,(.70+w*(.66+.51*frac))*neck*chunks+endcaps)
            r*=min(1,sqrt(min(u,1-u)*1.64/spatial+.006))
            r*=min(1,(tail-head)*9+.001)
            # weak sideways kick as the valve spits
            curl=.00091*sin(8.3*u+3.2*frac+phi)+.00065*cos(19*u+2*frac+theta)
            if pool:
                # Accumulating wind deflection and a fluttering exposed edge.
                x=offset.x*frac**1.31+curl*min(1,depth*19)*2.33+.006*sin(pi*frac)*sin(phi+u*4)
            else:
                x=offset.x*frac+curl*min(1,depth*18)*1.8+.0043*sin(pi*frac)*sin(theta+u*3.)
            y=offset.y*frac+.00191*cos(11*u+frac*3+psi)*min(1,depth*24)
            ease=min(1,(1-frac)*22)
            x=offset.x+(x-offset.x)*ease
            y=offset.y+(y-offset.y)*ease
            for i in range(n):
                a=tau*i/n
                d=r*(1+.086*cos(a*3+u*24+theta)+.026*sin(4*a+u*45+phi))
                verts.append((x+d*cos(a),y+d*sin(a),-depth))
        return verts
    # Store poses only on those frames where this individual discharge exists.
    f0=int((start-.6)*TAP_SUBSTEPS//1)
    f1=int((end+.7)*TAP_SUBSTEPS//1)+1
    # Reuse the topology across all non-overlapping discharges.
    o=(pool or THREADS).get(f0*hstep,f1*hstep)
    if not o.data.shape_keys:
        o.location=source
        o.shape_key_add(name='LIFE_Pinch')
        o.data.shape_keys.name=o.name+'_Fluid'
    for fi in range(f0+1,f1+1):
        f=fi*hstep
        if f<=start: continue
        pose=o.shape_key_add(name='LIFE_%s_%04d'%(name,fi))
        if f>=end:
            # At shutter subframes collapse into the impact point, never
            # retract the last visible slice up the entire length of the fall.
            pose.data.foreach_set('co',[offset.x,offset.y,-length]*(n*(rows+1)))
        else:
            pose.data.foreach_set('co',[c for v in draw(f) for c in v])
        for k,value in ((-1,0.),(0,1.),(1,0.)):
            pose.value=value
            pose.keyframe_insert('value',frame=f+k*hstep)
        if f>=end: break


def thread_pool(name='Sluice'):
    n=TAP_AZIMUTH
    coords=[(0.,0.,0.)]*(n*(TAP_SEGMENTS+1))
    faces=stitch(n,TAP_SEGMENTS+1)
    faces.extend([tuple(reversed(range(n))),tuple(range(len(coords)-n,len(coords)))])
    return Reels(name,lambda: mesh('Filament',coords,faces,WATER))


def follower(p0,gradient,height,release,v0,r,stretch,angle):
    """A bead trailed out of a broken filament. The lower part is streaked
    to hold the specular at the short exposures of the unblurred shots."""
    duration=(sqrt(v0*v0+19.62*height)-v0)*FPS/9.81
    o=DAUGHTERS.get(release-.4,release+duration+.2)
    # The little free beads carry their own streak in the mesh, with
    # rounded ends. A second blur over them makes long parallel scratches.
    o.cycles.use_motion_blur=o.data['LIFE_Shutter']
    rot=(gradient.y/height,-gradient.x/height,0)
    key(o,release-.27,p0,GONE,rot)
    for k in range(11):
        u=k/10
        tm=duration*u/FPS
        z=min(height,tm*(v0+4.905*tm))
        p=p0+gradient*(z/height)-Z*z
        sz=r*(1+.083*sin(angle+u*15))
        half=min(stretch*(.22+.78*u)+r,min(.041,height-z+r))
        key(o,release+u*duration,p,(sz,sz,half))
    key(o,release+duration+.15,p,GONE,rot)


def drops(source, target, hits, rng, style, line):
    origin=Vector(source)
    aiming=Vector(target)
    height=origin.z-aiming.z
    tap,gutter=(style=='Tap'),(style=='Eaves')
    # Free fall from rest with enough initial head for the heavier pulses
    spout=obj(style+'Lip'+str(line),MENISCUS,source)
    for j,t in enumerate(hits):
        strong=t in B.TAP_HITS and tap
        v0=(.24 if tap else .07)+rng.uniform(0,.19)
        duration=(sqrt(v0*v0+19.62*height)-v0)/9.81*FPS
        start=t-duration
        weight=1 if strong else rng.uniform(.45,.72)
        if gutter: weight*=1.23
        if not tap and not gutter: weight*=1.055
        r=(.0052 if tap else (.00528 if gutter else .00547))*sqrt(weight)*rng.uniform(.83,1.04)
        drift=(.072+.051*gust(t)) if gutter else (.011 if tap else .023)
        offset=WIND*(drift*rng.uniform(.46,1.08))+Vector((0,rng.uniform(-.25,.25)*drift,0))
        if not gutter: offset.y-=.005 if tap else .025
        if tap:
            # The main filaments land on the centre of the surveyed circle.
            # Separate daughter drops scatter around this point.
            offset*=0.
        strike=aiming+offset
        motion=Random(WATER_SEED+137*j+line*127+(211 if gutter else 0))
        key(spout,start-1.12,s=(r*1.38,r*1.43,.012*(1.2+weight)))
        key(spout,start+.23,s=(r*.84,r,.004))
        if tap:
            lag=motion.uniform(*PULSE_LENGTHS[strong])
            if not strong and j%5==1:
                lag*=.64
            elif not strong and j%4==2:
                lag*=1.28
            column(origin,aiming,start,t,v0,offset,r*PULSE_WIDTHS[strong],lag,THREAD_SEED+j,'Rinse')
            # The separated drops at the tail have lower initial velocity.
            for k in range(TAIL_DROPS[int(strong)]):
                a=motion.uniform(0,tau)
                spread=Vector((cos(a),sin(a),0))*motion.uniform(.005,.029)
                follower(origin,offset+spread,height,start+lag+motion.uniform(-.38,1.25),
                         v0*motion.uniform(.56,.93),r*motion.uniform(.46,.758),
                         motion.uniform(.007,.024),a)
        else:
            length=motion.uniform(.014,.040)*weight
            if gutter: length*=1.19
            if j%4==1: length*=1.28
            reel=SLUGS[(j+line)%DROPLET_VARIANTS] if (j%3!=2) else BEADS
            o=reel.get(start-1,t+.15)
            rot=(offset.y/height,-offset.x/height,motion.random()*tau)
            if j%3!=2:
                o.cycles.use_motion_blur=False
            key(o,start-.6,origin,GONE,rot)
            for i in range(12):
                u=i/11
                z=v0*duration*u/FPS+4.905*(u*duration/FPS)**2
                p=origin+offset*u**1.69-Z*z
                radius=r*(1.22-.40*sqrt(u)+.08*sin(9*u+j))
                dz=min(.005+length*u**.82,height-z+radius)
                key(o,start+duration*u,p,(radius,radius*.94,dz))
            key(o,t+.21,strike,GONE,rot)
            if j%3!=2:
                for k in range(3 if j%4==1 else 1):
                    a=motion.random()*tau
                    drift=Vector((cos(a),sin(a),0))*motion.uniform(.003,.019)
                    follower(origin,offset+drift,height,start+motion.uniform(.42,1.44),
                             v0*.67,r*motion.uniform(.47,.84),
                             length*motion.uniform(.28,.56),a)
        if tap:
            pail_waves(strike,t,.109,11.5,.0036*weight,rng)
        if gutter and j%3!=1 and abs(offset.x)<.101:
            small_wake(strike,t+.42,.072*sqrt(weight),.0023,t*.62,7.3)
        if not tap and not gutter and j%3!=0:
            small_wake(strike,t+.52,.063*sqrt(weight),.00189,t*.39,6.)
        if t<122 and t>-7:
            burst(strike,t,weight,Random(int(t*1873)+line*35+SPRAY_SEED),tap)


def bubble_wakes():
    """Air trapped by the strongest pail strikes escapes in rafts. A
    few lenses last long enough to move across the reflected skylight.
    The final burst propagates a wave back into the outgoing ripples."""
    rng=Random(4463)
    shape=lathe('AirLens',[(-.064,1.3),(.044,1.1),(.227,1.),(.55,.78),(.74,.47),(.818,.06)],WATER,10)
    lenses=Reels('Fizz',shape)
    p=Vector(B.PAIL_WATER)
    for t in (-11,)+B.TAP_HITS:
        phase=rng.uniform(0,tau)
        for k in range(2):
            a=phase+k*rng.uniform(1.92,3.17)
            radius=rng.uniform(.087,.107)
            t0=t+2.04+rng.uniform(-.71,1.28)
            life=rng.uniform(11.,20.)
            omega=rng.uniform(-.55,.4)
            for i in range(rng.randrange(5,10)):
                size=rng.uniform(.00142,.00356) if i else rng.uniform(.0044,.00542)
                spread=rng.uniform(-.156,.156) if i else 0
                dr=rng.uniform(-.01,.01) if i else 0
                start=t0+rng.uniform(-.36,1.22)
                dur=life*rng.uniform(.67,1.13)
                ob=lenses.get(start-.3,start+dur+.4)
                for u,factor in [(0,0),(.09,.83),(.26,.95),(.49,1),(.71,.87),(.935,.82),(.993,1),(1,0)]:
                    ang=a+omega*u+spread*(.31+u)
                    radial=(.026+(radius-.026)*(1-(1-u)**3)+dr)
                    pos=p+Vector((cos(ang)*radial,sin(ang)*radial,.00044))
                    r=size*factor
                    key(ob,start+u*dur,pos,(r,r*(1+.089*sin(8*u+i)),r) if r else GONE)
                if i==0:
                    small_wake(pos,start+dur,.016,.00126,ang,4.46)


def tap():
    drops(B.TAP_NOSE,B.PAIL_WATER,sorted((*B.TAP_HITS,*SOFT_HITS)),Random(WATER_SEED),'Tap',0)

    # Brief spurts at the side of the nozzle after a pressure drop.
    # No extra heavy impacts between the soundtrack cues.
    rng=Random(17381)
    origin=Vector(B.TAP_NOSE)
    height=origin.z-B.PAIL_WATER[2]
    for t in (3.8,11.7,22.2,34.4,43.7,55.56,64.9,70.72,79.83,92.47,102.64,115.51):
        a=rng.random()*tau
        drift=Vector((cos(a),sin(a),0))
        v=rng.uniform(.13,.4)
        gap=(sqrt(v*v+19.62*height)-v)*FPS/9.81
        for j in range(3):
            follower(origin,drift*(.014+j*.006),height,t-gap+(.0,.256,.835)[j],v,
                     .00435-.00074*j,(.015,.009,.021)[j],a)
        small_wake(Vector(B.PAIL_WATER)+drift*.014,t,.044,.0016,a,5.1)

# Local runoff at the mouths and at the foot of each fall.
# Water leaves each opening independently of the large pavement channels.


def film():
    m=material('Wash',(.065,.079,.083),.112,.46)
    nt=m.node_tree
    bs=nt.nodes.get('Principled BSDF')
    bs.inputs['IOR'].default_value=1.333
    nodes,links=nt.nodes,nt.links
    bs.location=(90,0)
    nt.nodes.get('Material Output').location=(666,120)
    geom=nodes.new('ShaderNodeNewGeometry')
    geom.location=(-900,-200)
    noise=nodes.new('ShaderNodeTexNoise')
    noise.location=(-710,-200)
    noise.inputs['Scale'].default_value=237.
    noise.inputs['Detail'].default_value=2.
    links.new(geom.outputs['Position'],noise.inputs['Vector'])
    bump=nodes.new('ShaderNodeBump')
    bump.location=(-370,-290)
    bump.inputs['Strength'].default_value=.172
    bump.inputs['Distance'].default_value=.00065
    links.new(noise.outputs[0],bump.inputs['Height'])
    links.new(bump.outputs[0],bs.inputs['Normal'])
    att=nodes.new('ShaderNodeAttribute')
    att.attribute_name='LIFE_Wick'
    att.location=(-441,250)
    clear=nodes.new('ShaderNodeBsdfTransparent')
    clear.location=(30,200)
    mix=nodes.new('ShaderNodeMixShader')
    mix.location=(380,110)
    links.new(att.outputs['Fac'],mix.inputs[0])
    links.new(clear.outputs[0],mix.inputs[1])
    links.new(bs.outputs[0],mix.inputs[2])
    links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])
    return m


def stain(origin,line,gutter):
    """An uneven rim, wet fingers and small satellite marks. Coordinates
    refer to the drain mouths, immediately above the ground contact point."""
    rng=Random(STAIN_SEED+line+7*gutter)
    towards=Vector(B.DRAIN)-origin
    angle=atan2(towards.y,towards.x)
    lead=Vector((cos(angle),sin(angle),0))
    foot=origin+(.056*WIND if gutter else Vector((-.013,-.024,0)))
    v=[]
    f=[]
    weights=[]
    def mark(x,y,sx,sy,a,n,rough,main):
        pivot=len(v)
        rim=[]
        z0=(.00131 if main else .00107)+rng.uniform(-.00015,.00015)
        v.append((x,y,z0))
        weights.append(.52 if main else .55)
        seed=rng.uniform(0,tau)
        for j in range(n):
            q=tau*j/n
            d=(1+.068*sin(5*q+seed)+.124*cos(7*q+seed)+.082*cos(13*q+seed)+rng.uniform(-rough,rough))
            if main: d+=.51*max(0,cos(q))**13
            xx,yy=cos(q)*d*sx,sin(q)*d*sy
            rim.append((xx*cos(a)-yy*sin(a),xx*sin(a)+yy*cos(a)))
        for fac,level,alpha in ((.58,.00014,.65),(.85,.00022,.43),(1.,-.00015,0)):
            for j,(xx,yy) in enumerate(rim):
                v.append((x+xx*fac,y+yy*fac,z0+level+rng.uniform(-.00007,.00007)))
                weights.append(alpha*rng.uniform(.6,1))
        for j in range(n):
            k=pivot+1+j
            l=pivot+1+(j+1)%n
            f.extend([(pivot,k,l),(k,k+n,l+n,l),(k+n,k+2*n,l+2*n,l+n)])
    mark(0,0,.06 if gutter else .072,.045 if gutter else .049,angle,68,.091,True)
    # A short group of flowing lobes picks out the direction of the drain.
    for i in range(4):
        off=lead*(.044+i*.012)+Vector((rng.uniform(-.007,.007),rng.uniform(-.013,.013),0))
        mark(off.x,off.y,.016-i*.002,.009-i*.0016,angle+.37*i,13,.15,False)
    for j in range(SPECKLE_COUNTS[line]):
        a=rng.random()*tau
        d=rng.uniform(.036,.114)
        radius=rng.uniform(.00133,.0058)
        mark(d*cos(a),d*sin(a),radius*1.52,radius,a,7,.12,False)
    name='ImpactFilm_%s%d'%('Gutter' if gutter else 'Drain',line)
    me=mesh(name,v,f,STAIN)
    me.attributes.new('LIFE_Wick','FLOAT','POINT').data.foreach_set('value',weights)
    o=obj(name,me,(foot.x,foot.y,B.FLOOR_Z))
    o.visible_shadow=False
    return o


def trickles(origin,hits,line,gutter):
    """A torn thread that hangs from the opening between drops.
    Pulses propagate through it, with short fingers fed by a side bead."""
    rng=Random(STAIN_SEED+10*line+gutter)
    fingers=GUTTER_FINGERS[line] if gutter else 1
    for idx in range(fingers):
        if gutter:
            reach=(.248,.113,.158)[line]*(1 if idx==0 else .32)
        else:
            reach=(.118,.174,.109)[line]
        n,m=9,23
        profile=[]
        for k in range(m+1):
            u=k/m
            r=(.43+.14*sin(17*u+line)+.12*cos(22*u+line)+.63*exp(-((u-.062)/.062)**2))
            r+=1.22*u**8
            r*=min(1,sqrt(29*u+.01))
            profile.append((u-1,r))
        name='Drainage_%s%d_%d'%('SlippedJoint' if gutter else 'Weep',line,idx)
        data=lathe(name,profile,WATER,n,.52,line)
        origin2=origin+Vector((.006*idx,-.0035*idx,0))
        o=obj(name,data,origin2)
        o.visible_shadow=False
        o.shape_key_add(name='LIFE_Hang')
        data.shape_keys.name='LIFE_'+name
        phases=[]
        for k in range(6):
            sk=o.shape_key_add(name='LIFE_Flow%d'%k)
            phase=tau*k/6
            xyz=[]
            for vtx in data.vertices:
                x,y,z=vtx.co
                factor=.79+.39*sin(27*z+phase)+.23*sin(10*z+phase)
                x=x*factor+.54*sin(10*z+phase)*z
                y=y*factor+.33*sin(22*z+phase)*z
                xyz.extend([x,y,z])
            sk.data.foreach_set('co',xyz)
            phases.append(sk)
        radius=(.00464 if gutter else .00437)*rng.uniform(.81,1.06)*(1 if idx==0 else .73)
        duration=sqrt(2*(origin.z-B.FLOOR_Z)/9.81)*FPS
        for f in range(-1,123):
            p=(f*(1.38+idx*.192)+.43*sin(f*.76+line))%6
            for j,sk in enumerate(phases):
                value=max(0,1-abs((p-j+3)%6-3))
                sk.value=value
                sk.keyframe_insert('value',frame=f)
            # Match the pulse of the feed to the outgoing string of drops.
            g=max(exp(-((f+duration-.65-t)/1.39)**2) for t in hits)
            pull=.10+.83*g**1.55
            stem=.0078+reach*pull*(.79+.29*sin(.32*f+line)+.18*gust(f))
            r=radius*(.77+.196*cos(f*.57+idx+line)+.18*pull)
            key(o,f,s=(r,.87*r,stem),r=(-.031+.018*sin(.59*f+idx),.029+.016*cos(.3*f+line),0))
    # Water on the lip draws together before breaking free.
    if not gutter:
        for j,t in enumerate(hits):
            if j%MELT_MERGE_DIVISOR!=line: continue
            start=t-duration
            side=(-1 if j%2 else 1)
            bead=FUSION.get(start-3.8,start+1.)
            for dt,dx,dz,w,h in [(-3.48,.009,.001,0,0),(-2.7,.008,.002,.002,.0026),
                                 (-1.5,.006,.005,.0034,.0067),(-.36,.002,.006,.0047,.0088),
                                 (.42,0,.011,.0016,.008),(.89,0,.014,0,0)]:
                p=origin+Vector((side*dx,-.0021,-dz))
                key(bead,start+dt,p,(w*1.24,w*1.17,h*1.21) if w else GONE,(0,-side*.18,0))

# Each little weir runs harder as melt collects and breaks through.
# Strike times at floor level rather than release times.
WEIR_SPILLS=((4.29,25.05,46.8,58.97,85.22,107.5),
             (10.71,23.45,38.17,50.2,63.04,78.1,96.34,111.66,124.75),
             (2.57,18.16,40.4,54.24,67.55,91.12,117.88))


def overspill(source,line):
    origin=Vector(source)
    base=Vector((origin.x,origin.y,B.FLOOR_Z+.0014))
    length=origin.z-base.z
    pool=thread_pool('Thaw%d'%line)
    rng=Random(5033+line*79)
    side=(-1,1,-1)[line]
    # The folded hem downslope of the rolled stainless lip. Cast the
    # meniscus as a succession of oval sections ending in a forked bead.
    n=10
    profile=[(-.0015,.017,.003),(.0004,.016,.0046),(.0038,.014,.0045),
             (.006,.011,.0036),(.009,.0065,.0038),(.014,.0048,.0041),
             (.021,.0032,.0036),(.034,.0026,.0024),(.044,.0032,.0034),
             (.048,.001,.001)]
    def pose(phase):
        vv=[]
        for h,w,b in profile:
            frac=(h+.0015)/.0495
            for k in range(n):
                a=tau*k/n
                x=w*cos(a)*(1+.12*sin(4*a+phase+21*h))
                y=b*sin(a)-.0026-.004*frac
                z=-h+.021*(1-sqrt(1-min(.99,(x/.024)**2)))+.0012*sin(3*a+phase+145*h)
                x+=side*.002*cos(phase+6*frac)*frac
                y+=.001*sin(phase+10*frac)
                vv.append((x,y,z))
        return vv
    name='Runover%d'%line
    me=mesh(name,pose(0),stitch(n,len(profile),True),WATER)
    hem=obj(name,me,origin)
    hem.visible_shadow=False
    hem.shape_key_add(name='LIFE_Waterline')
    me.shape_keys.name='LIFE_'+name
    for k in range(1,6):
        sk=hem.shape_key_add(name='LIFE_Pinch%d'%k)
        sk.data.foreach_set('co',[c for v in pose(tau*k/6) for c in v])
        for f in range(-3,125):
            sk.value=max(0,1-abs((.88*f+line+.47*sin(.39*f)-k+3)%6-3))
            sk.keyframe_insert('value',frame=f)
    shots=[]
    for i,t in enumerate(WEIR_SPILLS[line]):
        v0=rng.uniform(.30,.53)
        flight=(sqrt(v0*v0+19.62*length)-v0)/9.81*FPS
        release=t-flight
        shots.append(release)
        lag=rng.uniform(.78,2.18)
        off=Vector((rng.uniform(-.034,.003),rng.uniform(-.055,-.025),0))
        width=rng.uniform(.00537,.0077)
        column(origin,base,release,t,v0,off,width,lag,6320+line*27+i,'Melt',pool)
        for j in range(4):
            a=rng.uniform(0,tau)
            lateral=Vector((cos(a),sin(a),0))*rng.uniform(.004,.022)
            follower(origin,off+lateral,length,release+rng.uniform(-.18,lag+1.67),
                     v0*rng.uniform(.5,.92),width*rng.uniform(.27,.53),
                     rng.uniform(.008,.021),a)
        burst(base+off,t,.84,rng)
        small_wake(base+off,t+.3,.065,.0023,rng.uniform(0,tau),6.4)
    for f in range(-1,123):
        fullness=max(exp(-((f-r-.77)/1.91)**2) for r in shots)
        key(hem,f,s=(.69+.26*fullness+.111*sin(.32*f+line),
                     .85+.14*sin(.56*f-line),.32+.81*fullness+.09*sin(.71*f+line)))


# A little water held behind the joints is released during each gust.
# The joins throw different amounts of water, each breaking into a handful
# of strongly stretched globules. Keep terminal paths inside the gear gaps.


def joint_surge(source,line):
    p=Vector(source)
    base=Vector((p.x,p.y,B.FLOOR_Z+.0014))
    height=p.z-base.z
    pool=thread_pool('Breach%d'%line)
    rng=Random(SURGE_SEED+line*7)
    for k,f in enumerate(B.GUSTS):
        release=f+SURGE_LAGS[line]+rng.uniform(-1.11,1.23)
        v0=rng.uniform(.29,.52)
        span=(sqrt(v0*v0+19.62*height)-v0)/9.81*FPS
        stream=SURGE_TIMES[line]*rng.uniform(.84,1.21)
        drift=WIND*rng.uniform(.075,.104)
        drift.y+=rng.uniform(-.034,.02)
        column(p,base,release,release+span,v0,drift,.0057,stream,
               SURGE_SEED+k+line*3,'Eave',pool)
        burst(base+drift,release+span,.91,rng)
        for j in range(SURGE_SPRAY[line]):
            a=rng.uniform(0,tau)
            off=drift+Vector((cos(a),sin(a),0))*rng.uniform(.008,.066)
            onset=release+stream*rng.uniform(.35,2.16)
            vel=rng.uniform(.08,.46)
            fall=(sqrt(vel*vel+19.62*height)-vel)/9.81*FPS
            follower(p,off,height,onset,vel,rng.uniform(.00145,.0033),rng.uniform(.025,.074),a)
            if j%3==1:
                burst(base+off,onset+fall,rng.uniform(.31,.48),rng)


def leaks(sources,counts,style,seed):
    rng=Random(seed)
    for i,(p,count) in enumerate(zip(sources,counts)):
        hits=[]
        f=-7
        while f<=141:
            hits.append(f)
            f+=rng.uniform(.56,1.32)*120/count/(1+gust(f)*.44)
        target=(*p[:2],B.FLOOR_Z+.0014)
        stain(Vector(target),i,style=='Eaves')
        trickles(Vector(p),hits,i,style=='Eaves')
        drops(p,target,hits,rng,style,i)
        if style=='Eaves': joint_surge(p,i)
        else: overspill(p,i)

# Radial gravity-capillary impulse response. Summing surface slopes before
# shading gives both destructive interference and travelling bright crossings.
# Store the signed slope in R-G of a compact radius / age look-up table.


def ripple_atlas():
    import numpy as np
    width,height=SLOPE_LUT
    t=np.linspace(0,1.146,height)[:,None]
    k=np.arange(3.,1100.,3.)
    r=np.linspace(0,.33,width)
    # Angular average for the first-order cylindrical Bessel function.
    x=np.linspace(0,.33*1100,12000)
    mu=np.cos(np.linspace(0,pi,384,endpoint=False)+pi/768)
    jtheta=np.mean(np.sin(x[:,None]*mu)*mu,axis=1)
    J1=np.interp(k[:,None]*r,x,jtheta)
    omega=np.sqrt((9.81*k+.000073*k**3)*np.tanh(k*POOL_DEPTH))
    kernel=np.exp(-.5*(k*.0038)**2)*k**2/omega*np.sin(t*omega)*np.exp(-.000012*t*k*k)
    pulse=np.einsum('ij,jk->ik',kernel,J1,optimize=False)
    response=pulse.copy()
    response[13:]+=.49*pulse[:-13]
    response[26:]+=.17*pulse[:-26]
    slope=np.tanh(response/5520)*np.minimum(1,(1.146-t)*3.4)
    slope*=np.minimum(1,(.33-r)*31)[None,:]
    data=np.zeros((height,width,4),dtype='f')
    data[:,:,0],data[:,:,1],data[:,:,3]=np.maximum(0,slope),np.maximum(0,-slope),1
    img=bpy.data.images.new('LIFE_CapillaryResponse',width,height,alpha=False,float_buffer=False)
    img.colorspace_settings.name='Non-Color'
    img.pixels.foreach_set(data.ravel())
    img.update()
    img.pack()
    return img


def water_nodes(tree):
    """Socket-by-value wiring for the small repeated ripple field."""
    def make(kind,x,y,op=None):
        n=tree.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        if op: n.operation=op
        return n
    def wire(node,**params):
        for key,val in params.items():
            sock=node.inputs[int(key[1:]) if key.startswith('_') else key]
            if isinstance(val,bpy.types.NodeSocket): tree.links.new(val,sock)
            else: sock.default_value=val
        return node
    return make,wire


def wave_packet():
    tree=bpy.data.node_groups.new('LIFE_CylindricalImpulse','ShaderNodeTree')
    for name,kind in [('Position','Vector'),('Origin','Vector'),('Aspect','Vector'),('Age','Float'),('Energy','Float')]:
        tree.interface.new_socket(name=name,in_out='INPUT',socket_type='NodeSocket'+kind)
    tree.interface.new_socket(name='Slope',in_out='OUTPUT',socket_type='NodeSocketVector')
    make,wire=water_nodes(tree)
    enter=tree.nodes.new('NodeGroupInput')
    enter.location=(-1100,0)
    exit=tree.nodes.new('NodeGroupOutput')
    exit.location=(1080,0)
    u=enter.outputs
    dv=wire(make('VectorMath',-890,0,'SUBTRACT'),_0=u['Position'],_1=u['Origin']).outputs[0]
    xy=wire(make('VectorMath',-687,0,'MULTIPLY'),_0=dv,_1=u['Aspect']).outputs[0]
    length=wire(make('VectorMath',-475,-35,'LENGTH'),_0=xy).outputs['Value']
    direction=wire(make('VectorMath',-255,240,'NORMALIZE'),_0=xy).outputs[0]
    uv=wire(make('CombineXYZ',-250,-37),X=length,Y=u['Age']).outputs[0]
    sample=wire(make('TexImage',-61,-44),Vector=uv)
    sample.image=ripple_atlas()
    sample.extension='CLIP'
    rgb=wire(make('SeparateColor',227,-53),_0=sample.outputs[0])
    s=wire(make('Math',414,-96,'SUBTRACT'),_0=rgb.outputs[0],_1=rgb.outputs[1])
    factor=wire(make('Math',615,-74,'MULTIPLY'),_0=s.outputs[0],_1=u['Energy'])
    out=wire(make('VectorMath',843,81,'SCALE'),_0=direction,Scale=factor.outputs[0]).outputs[0]
    tree.links.new(out,exit.inputs[0])
    return tree


def puddle():
    main_rng=Random(POOL_SEED)
    cx,cy,cz=B.PUDDLE
    rx,ry=B.PUDDLE_RADII
    impulse=wave_packet()
    m=material('WindRipple',(.315,.37,.405),.065,.88,1.)
    nt=m.node_tree
    make,wire=water_nodes(nt)
    geom=make('NewGeometry',-2350,0)
    # Break the circles with a few millimetres of wind shear.
    tex=wire(make('TexNoise',-2140,0),Vector=geom.outputs['Position'],Scale=10.6,Detail=2.4)
    shade=wire(make('VectorMath',-1940,0,'SUBTRACT'),_0=tex.outputs['Color'],_1=(.5,.5,.5))
    delta=wire(make('VectorMath',-1750,0,'SCALE'),_0=shade.outputs[0],Scale=.0224)
    pt=wire(make('VectorMath',-1550,0,'ADD'),_0=geom.outputs['Position'],_1=delta.outputs[0]).outputs[0]
    # Slivers of the reflection are lost as travelling wave fronts
    # enter rough shallows. A gust draws the rough areas downwind.
    tex.name='LIFE_SurfaceDrift'
    tex.noise_dimensions='4D'
    for f in (0,24,43,62,82,97,120):
        tex.inputs['W'].default_value=.017*f+.052*gust(f)
        tex.inputs['W'].keyframe_insert('default_value',frame=f)
    slots=[]
    # A handful of slighter, quicker events in the outer shoal. Give
    # these their own seed so that the main beats remain independent.
    shoal=(5,17,26,34,43,48,52,59,69,75,90,95,103,114)
    rings_rng=Random(9108)
    for i,f in enumerate(sorted(POOL_HITS+shoal)):
        rng=rings_rng if f in shoal else main_rng
        a=tau*rng.random()
        dist=sqrt(rng.uniform(.042,.511))
        if f in shoal:
            dist=rng.uniform(.68,.813)
            a=rng.uniform(.23,2.78) if f%3 else rng.uniform(-1.77,-.56)
        # As the gust carries water along the quay, the later strikes
        # favour the north half, still in view during the track.
        if f>66 and i%4!=0: a=.13+abs((a%pi)-.1)
        if f>98 and i%2==0: a=rng.uniform(.16,1.25)
        p=Vector(B.PUDDLE)+Vector((cos(a)*dist*rx,sin(a)*dist*ry,POOL_FILM_Z))
        reach=min(.581*(1-dist),rng.uniform(.221,.365))
        shape=(1/reach,rng.uniform(.981,1.124)/reach,0)
        power=rng.uniform(.58,1.22)*(.78 if f in shoal else 1.)
        span=POOL_LIFETIME*sqrt(reach/.322)
        burst(p,f,.64*power,Random(SPRAY_SEED+f),small=True)
        # Short recoil after collapse of the central cavity.
        if f%3!=0 or f in shoal:
            jet=JETS.get(f+.8,f+4.1)
            key(jet,f+.8,p,GONE,(0,.29*sin(a),a))
            for dt,r,h in [(1.14,.011,.013),(1.98,.0048,.048),(2.49,.004,.027),(3.87,.012,.0002)]:
                key(jet,f+dt,s=(power*r,power*r,power*h))
            key(jet,f+4.1,p,GONE)
        if f in shoal:
            small_wake(p,f+.7,.069,.00172,a,7.3)
        slot=next((s for s in slots if s[0]<f-.25),None)
        if slot is None:
            n=make('Group',-1260,982-251*len(slots))
            n.node_tree=impulse
            n.label='Strike group %02d'%len(slots)
            wire(n,Position=pt)
            slot=[f,n]
            slots.append(slot)
        slot[0]=f+span
        n=slot[1]
        for name,value in [('Origin',tuple(p)),('Aspect',shape),('Energy',power*POOL_SLOPE)]:
            sock=n.inputs[name]
            sock.default_value=value
            sock.keyframe_insert('default_value',frame=f)
            sock.keyframe_insert('default_value',frame=f+span)
        for time,age in [(f,0),(f+span,1)]:
            n.inputs['Age'].default_value=age
            n.inputs['Age'].keyframe_insert('default_value',frame=time)
    act=nt.animation_data.action
    act.name='LIFE_CapillaryTrains'
    for fc in act.fcurves:
        # Ease only individual impacts. Between impacts the texture is at
        # rest, so it can change origin with no spurious reverse wave.
        for i,kp in enumerate(fc.keyframe_points):
            kp.interpolation='LINEAR' if 'LIFE_SurfaceDrift' in fc.data_path or i%2==0 else 'CONSTANT'
    slope=slots[0][1].outputs[0]
    for k,(_,n) in enumerate(slots[1:]):
        slope=wire(make('VectorMath',-1030+145*(k%3),772-k*190,'ADD'),_0=slope,_1=n.outputs[0]).outputs[0]
    mottling=wire(make('MapRange',-916,-1523),Value=tex.outputs['Fac'],
                  **{'From Min':.29,'From Max':.70,'To Min':.36,'To Max':1.42})
    slope=wire(make('VectorMath',-628,11,'SCALE'),_0=slope,Scale=mottling.outputs[0]).outputs[0]
    norm=wire(make('VectorMath',-419,90,'ADD'),_0=slope,_1=(0,0,1))
    normal=wire(make('VectorMath',-240,74,'NORMALIZE'),_0=norm.outputs[0]).outputs[0]
    magnitude=wire(make('VectorMath',-440,473,'LENGTH'),_0=slope).outputs['Value']
    amount=wire(make('Math',-240,482,'MULTIPLY'),_0=magnitude,_1=7.85)
    amount.use_clamp=True
    clear=make('BsdfTransparent',360,254)
    # Incidence-dependent cool strip from the open quay and a softer tungsten
    # return. Real, moving specular and reflections come from the BSDF.
    view=wire(make('VectorMath',-420,-413,'SCALE'),_0=geom.outputs['Incoming'],Scale=-1)
    refl=wire(make('VectorMath',-244,-238,'REFLECT'),_0=view.outputs[0],_1=normal)
    split=wire(make('SeparateXYZ',-55,-244),_0=refl.outputs[0])
    shade=wire(make('ValToRGB',127,-272),_0=split.outputs['Z'])
    cr=shade.color_ramp
    cr.elements[0].color=(.018,.025,.03,1)
    cr.elements[1].color=(.022,.022,.017,1)
    for v,rgb in [(.085,(.20,.268,.344)),(.175,(.036,.045,.071)),(.3,(.004,.008,.012)),
                  (.455,(.004,.008,.008)),(.558,(.286,.211,.14)),(.643,(.022,.019,.015))]:
        cr.elements.new(v).color=(*rgb,1)
    body=nt.nodes.get('Principled BSDF')
    body.location=(511,-50)
    wire(body,Normal=normal)
    nt.links.new(shade.outputs[0],body.inputs['Emission Color'])
    mix=wire(make('MixShader',885,153),_0=amount.outputs[0],_1=clear.outputs[0],_2=body.outputs[0])
    out=nt.nodes.get('Material Output')
    out.location=(1100,89)
    nt.links.new(mix.outputs[0],out.inputs['Surface'])
    # Reflection skin, fully transparent at rest.
    verts=[(rx*cos(tau*i/96),ry*sin(tau*i/96),0) for i in range(96)]
    o=obj('Interference',mesh('Interference',verts,[tuple(range(96))],m,False),(cx,cy,cz+POOL_FILM_Z))
    o.visible_shadow=False
    o.visible_diffuse=False
    o.visible_transmission=False


def runoff():
    global THREADS, DAUGHTERS, WATER,RIPPLE,MENISCUS,SLUGS,BEADS,WAVES,SPRAY,JETS,CROWNS
    global STAIN,FUSION,SKIRTS,FROTH,RIPPLES
    WATER=water()
    STAIN=film()
    FUSION=Reels('Coalesce',pearl('MergingLip',WATER,10,7))
    THREADS=thread_pool()
    # Keep the leading end blunt, thin waists where a thread is about
    # to divide. Distort and twist each variant through its length.
    tips=[]
    for i in range(7):
        profile=[(-1,.13),(-.91,.63),(-.72,1),(-.31,.88),(-.02,.68),
                 (.22,.55),(.51,.56),(.85,.44),(1,.07)]
        profile=[(z,r*(1+.26*cos(2.6*i+z*(3+i)))) for z,r in profile]
        tips.append(lathe('Spritz%d'%i,profile,WATER,8,.14+.05*i,i*1.78))
        tips[-1]['LIFE_Shutter']=i in (2,4)
    tiprng=Random(3655)
    DAUGHTERS=Reels('Tip',lambda:tiprng.choice(tips))
    RIPPLE=wave_shader()
    MENISCUS=lathe('Pendant',[(-1,.15),(-.88,.82),(-.69,1),(-.4,.7),(-.23,.62),(.05,1.33)],WATER)
    SPRAY=Reels('Spatter',pearl('Spatter',WATER,7,5))
    BEADS=Reels('Leak',pearl('Needle',WATER))
    SLUGS=[]
    for i in range(DROPLET_VARIANTS):
        profile=[(-1,.09),(-.98,.72),(-.88,1),(-.72,1.04),(-.4,.66),(-.24,.68),
                 (-.06,.91),(.18,.59),(.43,.39),(.76,.68),(.87,.87),(.97,.52),(1,.06)]
        profile=[(z,r*(1+.42*cos(i*1.7+z*(3+i)))) for z,r in profile]
        SLUGS.append(Reels('Pulse%d'%i,lathe('Drop%d'%i,profile,WATER,10,.31,.9*i)))
    JETS=Reels('Recoil',lathe('Jet',[(-.005,2),(.05,1.52),(.32,.7),(.62,.43),(.82,.55),(.95,.41),(1,.05)],WATER))
    CROWNS=[Reels('Crown%d'%i,crown_mesh(i)) for i in range(CROWN_VARIANTS)]
    SKIRTS=[Reels('Sheet%d'%i,crown_mesh(i,True)) for i in range(SKIRT_VARIANTS)]
    FROTH=Reels('Entrained',pearl('Bubble',WATER,8,5))
    WAVES=[Reels('Breaker%d'%i,ring_mesh(PAIL_AZIMUTH,i)) for i in range(2)]
    RIPPLES=Reels('Echo',ring_mesh(26,3))
    tap()
    bubble_wakes()
    leaks(B.WEEPS,WEIR_COUNTS,'Ice',WATER_SEED+1)
    leaks(B.GUTTER_LEAKS,LEAK_COUNTS,'Eaves',WATER_SEED+2)
    puddle()


def hull(name,parent,material,profile,n=12):
    # cross-sections measured along local X, facing forward
    v=[]
    for x,y,z,w,h in profile:
        for i in range(n):
            a=tau*i/n
            v.append((x,y+w*cos(a),z+h*sin(a)))
    faces=stitch(n,len(profile))
    faces.extend([tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))])
    return obj(name,mesh(name,v,faces,material),parent=parent)

# Herring gull • metres, beak pointing along local X. Flight poses are stored
# on each wing as a cyclic library blended with the extended soaring pose.


def wingbeat(f,index):
    # The body rises slightly on each power stroke. Each gull eases through
    # the glide under its own inertia, with a small correction in each gust.
    phase=f/BEAT_PERIODS[index]+(.126,.608,.352,.758)[index]+.089*sin(.146*f+index)
    effort=.57+.93*sin(.101*f+index*2.21+.35)+.31*gust(f)+.14*cos(.25*f+index)
    if index==3:
        # Fourth bird holds a long banking glide while the others work.
        effort-=1.74*exp(-((f-61)/16)**2)
    return phase%1,min(1,max(.055,effort))


def wing(root,sign,index,feathers):
    verts,faces,indices=[],[],[]
    sections=[(.026,-.097,.096,.021),(.074,-.126,.083,.028),(.14,-.153,.065,.024),
              (.19,-.151,.053,.023),(.25,-.137,.076,.022),(.31,-.112,.110,.018),
              (.378,-.080,.135,.014),(.416,-.079,.129,.012),(.47,-.081,.110,.009),
              (.535,-.091,.074,.006),(.585,-.092,.024,.004),(.631,-.074,-.017,.002),
              (.682,-.067,-.061,.001)]
    def quills(rows,mats):
        off=len(verts)
        for d,l,r,h in rows:
            for k in range(8):
                a=tau*k/8
                x=l+(r-l)*(.5+.5*cos(a))
                # Shared camber keeps feather roots inside their sockets.
                arch=.012+.046*x-.24*x*x
                verts.append((x,d,h*sin(a)+arch))
        faces.extend(tuple(i+off for i in q) for q in stitch(8,len(rows),sign>0))
        for mat in mats:
            indices.extend([mat]*8)
    # White underwing, grey mantle, fine dark leading edge on the hand.
    quills(sections,[0]*8+[1]*4)
    for i in range(8):
        indices[i*8+4:i*8+8]=[2]*4
    for i in range(PRIMARIES):
        u=i/(PRIMARIES-1)
        rows=[]
        for k,w in zip((0,.28,.60,.82,.916,.974,1.),(.009,.026,.027,.022,.016,.010,.00048)):
            d=.39-.012*u+(.345-.203*u**1.56)*k
            tip=-.108-.065*u
            base=.09-.139*u
            x=base*(1-k)+tip*k+.041*sin(pi*k)
            rows.append((d,x-w,x+w,.0032-.00215*k))
        quills(rows,[0,1,1,1,2 if i<2 else 1,2])
    # Scalloped secondaries tucked under the inner forewing.
    for j in range(WING_FEATHER_ROWS):
        u=j/(WING_FEATHER_ROWS-1)
        d=.116+.277*u
        back=-.146+.057*u*u-.029*sin(2.45*u)
        quills([(d-.05,back+.032,back+.117,.004),(d-.009,back-.004,back+.062,.006),
                (d+.027,back-.015,back+.021,.003),(d+.038,back+.003,back+.017,.001)],[0,2,2])
    def pose(phase=None):
        if phase is None:
            angles=(.265,.142,-.12,-.278)
            fold=.0
            twist=0.
        else:
            # Extended on downstroke and flexed on recovery. Wrist and fingers
            # follow the humerus with increasing delay towards the wing tip.
            fold=max(0.,cos(phase))**1.4
            angles=(.26+.74*sin(phase),.14+.69*sin(phase-.38)-.23*fold,
                    -.052+1.04*sin(phase-.68)-.29*fold,-.21+1.02*sin(phase-.94))
            twist=-.189*cos(phase-.67)
        vv=[]
        for x,d,h in verts:
            y=.025
            z=h+.019
            for a,span in zip(angles,(min(.161,d-.025),max(0,min(.199,d-.186)),
                                      max(0,min(.143,d-.385)),max(0,d-.528))):
                y+=span*cos(a)
                z+=span*sin(a)
            sweep=max(0.,d-.20)
            x-=fold*(.041*min(d,.18)/.18+.19*sweep)
            z+=twist*(x+.05)*min(d/.39,1.)
            vv.append((x,sign*y,z))
        return vv
    name='Pinion%d_%s'%(index,'R' if sign>0 else 'L')
    me=mesh(name,pose(),faces,feathers[0])
    for mat in feathers[1:]:
        me.materials.append(mat)
    me.polygons.foreach_set('material_index',indices)
    o=obj(name,me,parent=root)
    o.shape_key_add(name='LIFE_Glide')
    me.shape_keys.name='LIFE_'+name+'_Pose'
    keys=[]
    for j in range(BEAT_PHASES):
        sk=o.shape_key_add(name='LIFE_Beat%d'%j)
        sk.data.foreach_set('co',[c for v in pose(tau*j/BEAT_PHASES) for c in v])
        keys.append(sk)
    previous=set()
    for f in range(-1,123):
        p,amp=wingbeat(f,index)
        p*=BEAT_PHASES
        a=int(p)
        weights={a:(1-p+a)*amp,(a+1)%BEAT_PHASES:(p-a)*amp}
        for j in set(weights)|previous:
            sk=keys[j]
            if j not in previous:
                sk.value=0
                sk.keyframe_insert('value',frame=f-1)
            sk.value=weights.get(j,0)
            sk.keyframe_insert('value',frame=f)
        previous=set(weights)


def gulls():
    chest=material('Salt',(.64,.663,.655),.59,0,.063)
    juvenile=material('Piebald',(.44,.41,.364),.63,0,.044)
    grey=material('Mantle',(.23,.277,.32),.5,0,.029)
    ink=material('OuterQuill',(.027,.034,.048),.42)
    beak=material('Ochre',(.58,.287,.042),.41)
    feet=material('Web',(.30,.13,.084),.56)
    eye=pearl('Pupil',ink,8,6)
    p,q=map(Vector,B.GULL_PATH)
    delta=q-p
    for i,d in enumerate(FLOCK):
        white=juvenile if i==2 else chest
        root=obj('HerringGull%d'%i)
        root.scale=((1.,.968,.909,.847)[i],)*3
        hull('Breast',root,white,[(-.222,0,.013,.009,.011),(-.165,0,-.003,.058,.035),
             (-.082,0,-.009,.074,.060),(.011,0,-.005,.083,.079),(.068,0,-.001,.074,.074),
             (.115,0,.009,.058,.062),(.149,0,.021,.046,.046),(.176,0,.036,.042,.043),
             (.199,0,.044,.051,.051),(.224,0,.045,.055,.052),(.243,0,.044,.049,.047),
             (.264,0,.043,.036,.033),(.271,0,.045,.021,.016)],14)
        hull('Saddle',root,grey,[(-.209,0,.021,.012,.008),(-.147,0,.027,.051,.022),
                                 (-.031,0,.04,.081,.041),(.049,0,.046,.058,.031),(.122,0,.051,.012,.006)])
        hull('Bill',root,beak,[(.25,0,.044,.021,.016),(.294,0,.041,.016,.011),
                              (.322,0,.038,.011,.013),(.334,0,.029,.006,.009),(.335,0,.021,.002,.003)],8)
        tail=hull('Tail',root,white,[(-.19,0,.006,.094,.003),(-.172,0,.004,.105,.007),
                               (-.117,0,.004,.084,.014),(-.032,0,.005,.061,.02),(.02,0,.008,.043,.008)],12)
        tail.location=(-.145,0,.008)
        for sign in (-1,1):
            # Splayed rectrices, opening with the bank rather than
            # travelling as a rigid triangular fan.
            for jj in range(3):
                u=jj/2
                outer=sign*(.036+.072*u)
                aft=-.207+.028*u*u
                hull('Fan',tail,white if i!=2 or jj==0 else grey,
                    [(aft-.006,outer,.005,.009,.002),
                     (aft+.009,outer,.005,.026,.003),
                     (-.12,outer*.67,.006,.032,.004),
                     (-.054,outer*.29,.011,.022,.005)],7)
            wing(root,sign,i,(grey,ink,white))
            obj('Eye',eye,(.24,sign*.046,.056),root).scale=(.009,.008,.008)
            hull('TrailingWeb',root,feet,[(-.264,sign*.034,-.024,.012,.003),(-.242,sign*.034,-.023,.019,.004),
                         (-.206,sign*.036,-.028,.006,.005),(-.177,sign*.035,-.032,.007,.006),(-.088,sign*.036,-.035,.008,.011)],7)
        for f in range(-1,123):
            u=(f-1)/119
            phase,amp=wingbeat(f,i)
            cushion=sin(pi*u)
            sweep=6.3*u+i
            dz=(.47,.34,.29,.304)[i]*sin(6.8*u+2.21*i)-.035*amp*sin(phase*tau-.47)
            offset=Vector(d)+cushion*Vector((.435*sin(4*u+i),.52*sin(sweep),dz))
            if i==3:
                offset+=Vector((1.079,-.14,.841))*cushion**3
            # Bank through the glide and into each gust, trailing the tail fan.
            roll=(.46*sin(8*u+i*2.37)+.19*gust(f)+.13*cos(5.2*u+i))*(1.21-.24*amp)
            yaw=atan2(delta.y,delta.x)-.162*cos(sweep)*cushion
            if i==3:
                roll-=.58*exp(-((f-63)/13.)**2)
                yaw-=.15*sin(sweep)*cushion
            key(root,f,p.lerp(q,u)+offset,r=(roll,.049*sin(6*u+i)+.032*amp*cos(phase*tau),yaw))
            key(tail,f,s=(1,1.+.115*amp+.109*gust(f)+.17*abs(roll),1),
                r=(.09*cos(sweep),.044*cos(phase*tau)+.1*gust(f),.082*sin(sweep+i)))


def moth_wing(index,sign,coats):
    """Folded pair of thin scales. The wing edge reads a pixel or two at 4K."""
    vertices,faces,bands=[],[],[]
    for lobe in range(2):
        if lobe==0:
            rows=[(.0003,-.0025,.003,.00053),(.003,-.0037,.0051,.00054),(.008,-.0038,.0057,.00043),
                  (.011,-.0027,.0055,.00028),(.0123,-.001,.0047,.00019),(.013,.0021,.0028,.00014)]
        else:
            rows=[(.0006,-.004,.001,.00045),(.004,-.007,.0003,.0004),(.0068,-.0079,-.0017,.0003),
                  (.0084,-.0072,-.0031,.0002),(.009,-.0057,-.005,.00012)]
        off=len(vertices)
        for span,x1,x2,z in rows:
            for i in range(8):
                a=tau*i/8
                x=x1+(.5+.5*cos(a))*(x2-x1)
                y=span*(1-.032*index)
                vertices.append((x,sign*y,z*sin(a)+y*.12-.00074*lobe+.00055*cos(a)))
        faces.extend(tuple(idx+off for idx in q) for q in stitch(8,len(rows),sign>0))
        bands.extend([(i==len(rows)-3 or lobe==1 or i==1)*1 for i in range(len(rows)-1) for j in range(8)])
    me=mesh('Forewing',vertices,faces,coats[0])
    me.materials.append(coats[1])
    me.polygons.foreach_set('material_index',bands)
    return me


def insects():
    rng=Random(MOTH_SEED)
    chitin=material('Chitin',(.16,.071,.032),.41)
    straw=material('Satin',(.67,.50,.32),.48,0,.151)
    dun=material('Dun',(.264,.148,.073),.59)
    lilac=material('Spangle',(.402,.362,.34),.41,0,.061)
    ash=material('AshScale',(.65,.58,.44),.54,0,.181)
    bee=pearl('Midge',chitin,8,6)
    for i in range(MOTHS):
        parent=obj('Moth%d'%i)
        size=rng.uniform(.86,1.24)
        if i>=7: size*=1.83
        elif i%2==0: size*=1.19
        parent.scale=(size,)*3
        obj('Thorax',bee,parent=parent).scale=(.0052,.00177,.00199)
        obj('Head',bee,(.00425,0,.00047),parent).scale=(.00158,.00176,.00176)
        fans=[]
        for sign in (-1,1):
            coats=(straw,dun) if i%3 else (lilac,straw)
            if i>=7: coats=(ash,straw) if i==7 else (dun,ash)
            fans.append(obj('WingDust',moth_wing(i,sign,coats),parent=parent))
        a0=rng.random()*tau
        speed=rng.uniform(.084,.196)*rng.choice([-1,1])
        for f in range(-1,123):
            a=a0+f*speed+.35*sin(.26*f+i)+.068*cos(.56*f+.66*i)
            dist=.245+.079*sin(.13*f+1.45*i)+.044*cos(.33*f+i)
            excursion=exp(-((f-(27+i*9))/10.)**2)
            if i in (1,4): dist+=excursion*.189
            if i>=7:
                dist+=.063*sin(.222*f+i)+.12*excursion
            p=Vector((dist*cos(a),dist*sin(a),-.153+.117*cos(.188*f+i)+.044*sin(.31*f+i)))
            if i in (0,5,7,8): p.z-=.081+.045*cos(.18*f+i)
            p+=WIND*.097*gust(f)
            p.z+=.017*cos(.552*f+i)
            # Allow for the full swing of the nearest glass and reflector.
            dx=max(0,abs(p.x)-.143)
            p.z=min(p.z,-.024-sqrt(max(0,.139**2-dx*dx-p.y*p.y)))
            key(parent,f,Vector(B.BULBS[0])+p,
                r=(.49*sin(a)+.15*cos(.29*f+i),.56*cos(.3*f+i),a+pi*(.5 if speed>0 else -.5)))
            for sign,fan in zip((-1,1),fans):
                key(fan,f,r=(sign*(.28+.88*sin((2.33+i*.07)*f+a0+.61*sin(f*.26+i))),0,
                             sign*(.24+.14*cos(f*.59+i))))


# Tea • Lagrangian wisps carried by rising vortices. Each depth slice has its
# own extinction field, stored in one channel of one packed 12 x 10 atlas.
# Baking it from scratch here avoids volume marching and any farm cache.


def steam_atlas():
    import numpy as np
    rng=np.random.default_rng(PLUME_SEED)
    width,height=PLUME_W,PLUME_H
    left,right,top=PLUME_RECT
    n=SEEDS_PER_FRAME//2
    ttl=60
    num=2*n*ttl
    x=np.zeros(num,dtype='f')
    z=np.zeros_like(x)-1.
    weight=np.zeros_like(x)
    depth=np.zeros_like(x)
    data=np.zeros((height*10,width*12,4),dtype='f')
    data[:,:,3]=1.
    eddies=[]
    for k,start in enumerate(EDDY_FRAMES):
        sign=1 if k%5 in (0,2) else -1
        eddies.append((start+rng.uniform(-2.1,3.1),sign,rng.uniform(.013,.038),rng.uniform(.132,.241),
                       rng.uniform(.008,.054),rng.uniform(.182,.26)))
    # Gaussian-like diffusion in optical density space. The three projections
    # are shaded on slightly bowed layers with different paths through depth.
    def diffuse(a):
        for axis in (1,0):
            a=(6*a + 4*(np.roll(a,1,axis)+np.roll(a,-1,axis))+
                       np.roll(a,2,axis)+np.roll(a,-2,axis))*.0625
        return a
    fade=np.sin(np.linspace(0,pi,height))[:,None]
    X=np.arange(width)[None,:]
    # A thin veil at the tea surface. Condensation becomes visible
    # several millimetres above it, peaks in the rolling part of the plume.
    height_m=np.linspace(0,top,height)[:,None]
    fade=np.minimum(1,np.sqrt(fade)*3.8)*np.minimum(1,np.minimum(X,width-1-X)/22.)
    fade*=.35+.75*(1.-np.exp(-height_m*11.5))
    fade*=np.power(1-np.arange(height)[:,None]/height,.67)
    # Softer parcels live alongside the little filaments. Each Gaussian
    # follows a group of hot tracers, so it deforms with the actual eddies
    # instead of growing concentrically from the centreline.
    parcel_rng=Random(8279)
    parcels=[]
    for start in range(-46,121,2):
        parcels.append((start*2+parcel_rng.randrange(3),parcel_rng.randrange(7),
                        parcel_rng.uniform(.8,1.22),parcel_rng.uniform(-.64,.49),
                        parcel_rng.uniform(.17,.29)))
    gridx=np.linspace(left,right,width,dtype='f')[None,:]
    gridz=np.linspace(0,top,height,dtype='f')[:,None]
    def haze(tick):
        mist=np.zeros((height,width),dtype='f')
        for start,bid,k,shear,density in parcels:
            age=(tick-start)/96
            if not 0<age<1: continue
            a=start*n%num
            sample=slice(a+bid,a+n,7)
            xc,zc=float(x[sample].mean()),float(z[sample].mean())
            sx=(.010+.039*age)*k
            sz=(.013+.017*age)/k
            dx=gridx-xc
            dz=gridz-zc
            # Bound the kernel rows and columns for a short CPU bake.
            c=np.flatnonzero(abs(dx)<3.9*sx+sz)
            r=np.flatnonzero(abs(dz)<3.5*sz)
            if not len(c) or not len(r): continue
            xs,ys=slice(c[0],c[-1]+1),slice(r[0],r[-1]+1)
            dz=dz[ys]
            amplitude=density*min(1,age*12,(1-age)*3)
            curve=shear-.4*gust(tick*.5)
            m=((dx[:,xs]-dz*curve)/sx)**2+(dz/sz)**2
            mist[ys,xs]+=amplitude*np.exp(-.5*m)
        return mist
    for tick in range(-ttl*2,241):
        t=tick*.5
        slot=slice(tick*n%num,tick*n%num+n)
        # Intermittent tongues lift out of a diffuse boundary layer.
        # Some are thin tracer ribbons which stretch out into curls.
        batch=np.arange(n)%7
        phase=2.17*batch+.163*t
        stream=.028*np.sin(2.9*batch+1.35)+.006*np.sin(phase)+.003*np.cos(.48*t+batch)
        x[slot]=np.clip(stream+rng.normal(0,np.where(batch<3,.00195,.0077),n),-.040,.040)
        depth[slot]=rng.uniform(-1,1,n)
        z[slot]=rng.random(n)*.004
        weight[slot]=(.85+.41*np.sin(.36*t+2*batch)+.25*np.cos(.096*t+batch))
        weight[slot]*=np.where(batch<3,1.20,.79)
        # Convected vortices alternate sign, making lobes which roll back
        # into the column before being carried inland by the cross wind.
        v=.267+.028*np.sin(14*x+26*z-.12*t)+.016*depth-.029*(depth**2)
        u=B.WIND[0]*(.045+.118*gust(t))*(1-np.exp(-np.maximum(0,z)*16))
        u+=.031*np.sin(28*z-.19*t)+.018*np.sin(71*z-.45*t+depth)
        u+=.019*np.cos(163*z-1.69*t+13.3*x)+.015*np.sin(137*z-1.08*t+42*x)
        v+=.022*np.sin(152*x+24*z+.13*t)+.016*np.sin(184*x+73*z-.67*t+depth)
        u+=.013*np.sin(92*z+.61*depth-1.13*t+10*x)
        # Fine opposing shear inside the wisp, stronger on its cold side.
        u+=.024*np.cos(208*z-2.1*t+48*x+depth*1.82)*np.minimum(1,np.maximum(0,z)*10)
        v+=.019*np.sin(229*x-52*z+.63*t+depth*1.4)
        for start,sign,radius,speed,dx,rise in eddies:
            life=(t-start)/FPS
            if not 0<life<2.23: continue
            cz=life*rise+.024
            cx=dx*sign+B.WIND[0]*cz*(.21+.36*gust(t-life*10))
            rx=(x-cx)/radius
            rz=(z-cz)/radius
            omega=sign*speed*min(1,life*5)*np.exp(-.47*(rx*rx+rz*rz))
            u-=omega*rz
            v+=omega*rx
        x+=u/(FPS*2)
        z+=v/(FPS*2)
        if t<1 or tick%2: continue
        # Sub-pixel cloud-in-cell deposition, then diffusion.
        px=(x-left)*((width-1)/(right-left))
        pz=z*((height-1)/top)
        valid=(px>=0)&(px<width-1)&(pz>=0)&(pz<height-1)
        xx,zz=px[valid],pz[valid]
        ix,iz=xx.astype('i'),zz.astype('i')
        idx=(iz*width+ix)*3+((depth[valid]+1)*1.498).astype('i')
        dx,dz=xx-ix,zz-iz
        vals=weight[valid]
        cloud=np.zeros(width*height*3,dtype='f')
        for offset,kern in [(0,(1-dx)*(1-dz)),(3,dx*(1-dz)),(3*width,(1-dx)*dz),(3*width+3,dx*dz)]:
            cloud+=np.bincount(idx+offset,weights=vals*kern,minlength=len(cloud))
        rho=diffuse(cloud.reshape(height,width,3))
        # Two diffusion lengths. Keep the folded ridges in the core
        # and give the perimeter a fainter dissipating halo.
        halo=diffuse(diffuse(rho))
        rho=.80*rho+.20*diffuse(halo)
        rho=1.-np.exp(-rho*.341-haze(tick)[:,:,None]*.436)
        row,col=divmod(int(t)-1,12)
        data[row*height:(row+1)*height,col*width:(col+1)*width,:3]=rho*fade[:,:,None]
    img=bpy.data.images.new('LIFE_SuspendedTea',width*12,height*10,alpha=False,float_buffer=False)
    img.colorspace_settings.name='Non-Color'
    img.pixels.foreach_set(data.ravel())
    img.update()
    img.pack()
    return img


def vapour_mat(atlas,layer):
    m=material('Mist%d'%layer,(.66,.65,.61),light=1)
    nt=m.node_tree
    nt.nodes.clear()
    def node(kind,x,y):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    link=nt.links.new
    coord=node('TexCoord',-1200,0)
    mp=node('Mapping',-990,0)
    mp.inputs['Scale'].default_value=(1/12,1/10,1.)
    # Correct the Z axis to Y before mapping; use generated coords only from
    # this mesh's own local bounds, independent of origin or mug rotation.
    split=node('SeparateXYZ',-1200,-300)
    join=node('CombineXYZ',-990,-410)
    link(coord.outputs['Generated'],split.inputs[0])
    link(split.outputs['X'],join.inputs['X'])
    link(split.outputs['Z'],join.inputs['Y'])
    link(join.outputs[0],mp.inputs['Vector'])
    for f in range(1,121):
        row,col=divmod(f-1,12)
        sock=mp.inputs['Location']
        sock.default_value=(col/12,row/10,0)
        sock.keyframe_insert('default_value',frame=f)
    a=nt.animation_data.action
    a.name='LIFE_Convection_%d'%layer
    for fc in a.fcurves:
        for k in fc.keyframe_points: k.interpolation='CONSTANT'
    tex=node('TexImage',-750,0)
    tex.image=atlas
    tex.interpolation='Linear'
    link(mp.outputs[0],tex.inputs['Vector'])
    pick=node('SeparateColor',-450,0)
    link(tex.outputs[0],pick.inputs[0])
    dens=pick.outputs[layer]
    def mul(value,y):
        n=node('Math',-250,y)
        n.operation='MULTIPLY'
        link(dens,n.inputs[0])
        n.inputs[1].default_value=value
        return n.outputs[0]
    # Light scattered towards camera by steam in grazing backlight.
    # Weak diffuse component responds to the actual changing practicals.
    tr=node('BsdfTransparent',-45,225)
    warm=node('Emission',-45,-175)
    warm.inputs[0].default_value=((.78,.886,1.,1),(.99,.886,.745,1),(1.,.917,.80,1))[layer]
    link(mul(PLUME_EMISSION,-170),warm.inputs['Strength'])
    dust=node('BsdfDiffuse',-45,40)
    dust.inputs['Color'].default_value=(.72,.765,.84,1)
    mix=node('MixShader',160,150)
    link(mul(PLUME_SCATTER,90),mix.inputs[0])
    link(tr.outputs[0],mix.inputs[1])
    link(dust.outputs[0],mix.inputs[2])
    combined=node('AddShader',370,0)
    link(mix.outputs[0],combined.inputs[0])
    link(warm.outputs[0],combined.inputs[1])
    link(combined.outputs[0],node('OutputMaterial',590,0).inputs['Surface'])
    return m


def plume():
    atlas=steam_atlas()
    left,right,top=PLUME_RECT
    for layer in range(3):
        name='Condensation%d'%layer
        v=[]
        faces=[]
        nx,nz=10,15
        for j in range(nz+1):
            u=j/nz
            for i in range(nx+1):
                x=left+(right-left)*i/nx
                y=x*B.WIND[1]/B.WIND[0]+(layer-1)*(.016+u*.033)+.008*sin(19*x+6*u+layer)
                v.append((x,y,u*top))
                if i<nx and j<nz:
                    a=j*(nx+1)+i
                    faces.append((a,a+1,a+nx+2,a+nx+1))
        o=obj(name,mesh(name,v,faces,vapour_mat(atlas,layer)),B.MUG_RIM)
        o.visible_shadow=False
        o.visible_diffuse=False


def build():
    global COL
    COL=bpy.data.collections.new('LIFE')
    bpy.context.scene.collection.children.link(COL)
    runoff()
    gulls()
    insects()
    plume()
    for o in COL.objects:
        for owner in (o,getattr(o.data,'shape_keys',None)):
            if owner and owner.animation_data and owner.animation_data.action:
                action=owner.animation_data.action
                action.name=owner.name+'_Flight'
                for fc in action.fcurves:
                    for p in fc.keyframe_points:
                        p.interpolation='LINEAR'
