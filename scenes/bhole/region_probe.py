"""P01 • The radius to the tow contact is the datum. Local axes stay parallel
to the ship at zero roll. All polar angles start at the tow pole (-Y).
Lengths are metres, angular station arguments are degrees.
D(0) points along +X. D(90) points along +Z. W points at the launch bay.

P01 carries translation. Its swivel carries all rigid parts including the
axially symmetric tow nose. The jacket is a separate mesh seated at EXIT.
The jacket and its small tape sleeves follow the same travelling mode.
All actions are synced to the S3 clock by timed().
"""
from math import pi, sin, cos, radians as rad, sqrt
from random import Random
import bpy
from mathutils import Vector as V
import base
import craft

SEED = 17153
# Station tables for the two half-shells and their common indexing.
SECTORS = 8
PAIR_STATIONS = (18.6,24.2,30.4,37.1,43.2,56.8,63.1,69.7,75.9,81.2,101,135)
SEAM_PAIRS = len(PAIR_STATIONS)
WAIST_PINS = 32
INDEX_STRIPS = ((47,33,3.9),(52,20,4.1),(46,39,3.7),(43,34,3.6))
LOOP_SPANS = (.105,.118,.111,.113)
LOOPS = len(LOOP_SPANS)
DOGS = (21,141,261)
JAW_WEAR = (16,206)
SHADE_R = .667
SHADE_FEET = 6
SHOES = (51,171,291)
APERTURES = ((33,14,.043),(35,127,.035))
COVERS = ((65,35),(61,276))
RENEWED = {(0,2),(1,4)}
# Pulse timing in S3 frames. The helpers use the same reference clock.
FIRST, LAST = -359, 360
PULSE_ZERO = 26
PULSE_FLOOR, PULSE_PEAK = .13, 12.0
PERIOD = 2.3
BOW = .035
LINE_SIDES, LINE_SPANS = 24,128
# Axial locations on the jacket, measured from the probe back towards EXIT.
REPAIRS = ((1.098,1.214),(4.695,4.784),(4.854,4.905))
R = base.PROBE_R
HALF_D = base.LINE_D/2
W, X, Z = V((0,-1,0)), V((1,0,0)), V((0,0,1))
O = V((0,0,0))
LONG = 74.
CUT = LONG-90.
M = {}
COL = BODY = RNG = None

def D(a):
    return cos(rad(a))*X+sin(rad(a))*Z

def T(a):
    return D(a+90)

def normal(t,a):
    return cos(rad(t))*W+sin(rad(t))*D(a)

def tag(n):
    return 'PROBE_'+n

def part(n,me=None,mount=None):
    ob=bpy.data.objects.new(tag(n),me)
    COL.objects.link(ob)
    if mount is not None: ob.parent=mount
    return ob

def timed(block,n,linear=False):
    ac=block.animation_data.action
    ac.name=tag(n)
    if linear:
        for fc in ac.fcurves:
            for k in fc.keyframe_points: k.interpolation='LINEAR'
            fc.extrapolation='LINEAR'
    base.sync(block,'S3')

def frames(step):
    return [*range(FIRST,LAST,step),LAST]

def make_bus():
    ob=part('P01')
    ob.empty_display_size=.11
    for f in FIRST,LAST:
        ob.location=base.probe_center(f)
        ob.keyframe_insert('location',frame=f)
    timed(ob,'Payout',True)
    carrier=part('Swivel',mount=ob)
    carrier.empty_display_size=.08
    for f in frames(12):
        t=(f-1)/base.FPS
        carrier.rotation_euler.y=rad(10+5*t-0.115*t*t)
        carrier.keyframe_insert('rotation_euler',index=1,frame=f)
    timed(carrier,'Torsion')
    return carrier

def paint(key,color,metal,rough,grain=0):
    m=M[key]=bpy.data.materials.new(tag(key))
    m.use_nodes=True
    m.diffuse_color=(*color,1)
    p=craft.principled(m)
    p.inputs['Base Color'].default_value=(*color,1)
    p.inputs['Metallic'].default_value=metal
    p.inputs['Roughness'].default_value=rough
    if grain: craft.vary(m,hue=.012,value=grain,rough=.13)
    return p

def conductive_finish(name,color,rough):
    """Thermal control paint. Dark primer and scuffing concentrated where
    panels have been off and the tow fitting has been serviced."""
    p=paint(name,color,.085,rough)
    nt=M[name].node_tree
    link=nt.links.new
    pos=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    def op(operation,a,b=None,clip=False):
        return craft._math(nt,operation,a,b,clamp=clip)
    def project(axis):
        dot=nt.nodes.new('ShaderNodeVectorMath')
        dot.operation='DOT_PRODUCT'
        link(pos,dot.inputs[0])
        dot.inputs[1].default_value=axis
        return dot.outputs[1]
    y=project(W)
    edge=op('MINIMUM',op('ABSOLUTE',project(D(CUT))),op('ABSOLUTE',project(T(CUT))))
    edge=op('MINIMUM',edge,op('ABSOLUTE',op('SUBTRACT',y,.011)))
    rim=op('ABSOLUTE',op('SUBTRACT',y,.774))
    near=op('MINIMUM',edge,op('MULTIPLY',rim,2.2))
    mm=craft._noise(nt,151,1,coords=pos).outputs[0]
    mid=craft._noise(nt,22,2,coords=pos).outputs[0]
    broad=craft._noise(nt,5.9,1.5,coords=pos).outputs[0]
    # Fine break-through of the old primer under the cut edge of the
    # enamel. Broader burnishing where release pads rode over the paint.
    scar=op('SUBTRACT',1,op('MULTIPLY',near,17),True)
    primer=op('MULTIPLY',op('MULTIPLY',scar,scar),
              op('ADD',op('MULTIPLY',op('SUBTRACT',mid,.27),1.3,True),
                 op('MULTIPLY',op('SUBTRACT',mm,.51,True),1.9)))
    original=craft._mix_color(nt,broad,tuple(.803*c for c in color),tuple(1.203*c for c in color))
    micro=op('MULTIPLY',op('SUBTRACT',mm,.34,True),.42)
    warm=craft._mix_color(nt,micro,original,(.179,.144,.098))
    edge_color=craft._mix_color(nt,op('MULTIPLY',primer,.94,True),warm,(.068,.045,.03))
    # The circular mark clears the flange by 5 mm. Interrupted where
    # the soft seal lost contact. Old panels have a wider, warmer print.
    path=op('ABSOLUTE',op('SUBTRACT',y,.763))
    track=op('SUBTRACT',1,op('MULTIPLY',path,100 if name=='Aged' else 131),True)
    skip=op('MULTIPLY',op('SUBTRACT',mid,.395),3.3,True)
    ring=op('MULTIPLY',track,skip)
    edge_color=craft._mix_color(nt,op('MULTIPLY',ring,.5),edge_color,(.137,.093,.061))
    # The hot face and the exposed chine take a straw-coloured cast.
    # Former cleaning passes outside the receiver collars have fine
    # tapered tails. In vacuum all wiping follows the panel, not gravity.
    heat=op('MULTIPLY',op('SUBTRACT',.46,y),2.,True)
    heat=op('MULTIPLY',heat,op('ADD',.14,op('MULTIPLY',mid,.21)))
    edge_color=craft._mix_color(nt,heat,edge_color,(.186,.093,.038))
    receiver={'Cool':APERTURES[1],'Porcelain':APERTURES[0]}.get(name)
    if receiver:
        t,a,r=receiver
        forward=project(normal(t+90,a))
        across=project(T(a))
        radial=op('SQRT',op('ADD',op('MULTIPLY',forward,forward),op('MULTIPLY',across,across)))
        throat=op('MULTIPLY',op('SUBTRACT',radial,1.25*r),29,True)
        wash=op('MULTIPLY',op('SUBTRACT',1,throat),.49)
        def streak(offset,slope,span,width):
            coord=op('ADD',op('ADD',offset,across),op('MULTIPLY',slope,forward))
            lateral=op('SUBTRACT',1,op('MULTIPLY',1./width,op('ABSOLUTE',coord)),True)
            run=op('SUBTRACT',1,op('MULTIPLY',1./span,op('ABSOLUTE',forward)),True)
            return op('MULTIPLY',run,lateral)
        for offset,slope,length,width in ((-.025,.19,.241,.022),(-.034,.176,.149,.007),
                                           (.037,.314,.167,.009)):
            wash=op('MAXIMUM',wash,streak(offset,slope,length,width))
        wash=op('MULTIPLY',wash,op('MULTIPLY',op('SUBTRACT',mid,.263),2.7,True))
        wash=op('MULTIPLY',wash,op('MULTIPLY',project(normal(t,a)),1.32,True))
        edge_color=craft._mix_color(nt,op('MULTIPLY',wash,.58),edge_color,(.121,.085,.044))
    link(edge_color,p.inputs['Base Color'])
    rough_base=op('ADD',rough-.12,op('MULTIPLY',.24,mm))
    link(op('SUBTRACT',rough_base,op('MULTIPLY',.16,op('MAXIMUM',primer,ring)),True),
         p.inputs['Roughness'])
    # Low hills on spun metal beneath a finer enamel. Use the same
    # fields for albedo, roughness and relief to keep the crop cheap.
    wave=nt.nodes.new('ShaderNodeBump')
    wave.inputs['Distance'].default_value=.0031
    wave.inputs['Strength'].default_value=.54
    link(broad,wave.inputs['Height'])
    link(wave.outputs[0],p.inputs['Normal'])
    return p

def finishes():
    conductive_finish('Porcelain',(.743,.68,.54),.435)
    conductive_finish('Cool',(.591,.616,.603),.392)
    conductive_finish('Aged',(.331,.304,.237),.55)
    paint('Primer',(.236,.178,.115),.23,.53)
    paint('Abraded',(.42,.368,.27),.155,.42,.23)
    paint('Tape print',(.332,.269,.19),.17,.56)
    paint('Adhesive',(.407,.393,.359),.09,.51,.28)
    paint('Seal',(.027,.03,.038),.1,.51)
    paint('Index',(.024,.028,.032),.13,.42,.15)
    # Burnished metal and dry film at the load point. The capture
    # flange has no specular clear coat compared with the black stripes.
    p=paint('Dry film',(.021,.022,.024),.12,.619,.21)
    p.inputs['Specular IOR Level'].default_value=.23
    paint('Fretting',(.15,.116,.078),.52,.411)
    paint('Contact',(.517,.491,.423),.727,.382)
    paint('Carbon',(.075,.08,.083),.4,.55,.17)
    paint('Cinder',(.237,.167,.099),.37,.56,.17)
    paint('Alloy',(.494,.528,.525),.705,.31,.14)
    paint('Chrome',(.69,.69,.66),.85,.21,.09)
    paint('Titanium',(.208,.195,.18),.66,.33,.17)
    paint('Foil',(.47,.429,.476),.69,.346,.16)
    paint('Polyimide',(.54,.216,.048),.48,.36,.13)
    paint('Oxide',(.43,.433,.401),.16,.42)
    paint('Alumina',(.83,.795,.689),.04,.351)
    paint('Mica',(.382,.307,.202),.54,.43)
    paint('Glass',(.019,.047,.068),.18,.096)
    paint('Ink',(.065,.067,.069),.09,.46,.26)
    paint('Lacquer',(.677,.081,.025),.18,.33)
    p=paint('EMIT_Telemetry',(.77,.154,.035),.12,.17)
    p.inputs['Emission Color'].default_value=(1,.158,.024,1)
    e=p.inputs['Emission Strength']
    period=PERIOD*base.FPS
    # Sample at fixed phase intervals so the apex always reaches 12.
    events=[PULSE_ZERO+i*period/24
            for i in range(int((FIRST-PULSE_ZERO)*24/period)-1,
                           int((LAST-PULSE_ZERO)*24/period)+2)]
    for f in [FIRST]+[f for f in events if FIRST<f<LAST]+[LAST]:
        phase=2*pi*(f-PULSE_ZERO)/period
        e.default_value=PULSE_FLOOR+(PULSE_PEAK-PULSE_FLOOR)*(.5+.5*cos(phase))**5
        e.keyframe_insert('default_value',frame=f)
    timed(M['EMIT_Telemetry'].node_tree,'Pilot')
    paint('Binding',(.82,.329,.044),.17,.339)
    paint('Ferrule',(.716,.579,.338),.66,.279)
    jacket()

def jacket():
    """UV.y is fractional length from the swage. Multiplication by the live
    deployment keeps the helical tracer on the material as it pays out."""
    p=paint('Aramid',(.8,.69,.51),.105,.39)
    p.inputs['Anisotropic'].default_value=.4
    p.inputs['Sheen Weight'].default_value=.38
    p.inputs['Sheen Roughness'].default_value=.31
    nt=M['Aramid'].node_tree
    def op(operation,a,b=None):
        return craft._math(nt,operation,a,b)
    uv=nt.nodes.new('ShaderNodeTexCoord')
    sep=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(uv.outputs['UV'],sep.inputs[0])
    length=nt.nodes.new('ShaderNodeValue')
    length.name='Length from termination'
    value=length.outputs[0]
    for f in FIRST,LAST:
        value.default_value=base.free_length(f)
        value.keyframe_insert('default_value',frame=f)
    timed(nt,'Braid feed',True)
    d=op('MULTIPLY',sep.outputs[1],value)
    turns=op('MULTIPLY',sep.outputs[0],2*pi)
    ribs=op('MULTIPLY',turns,4)
    lift=op('MULTIPLY',d,2*pi/.025)
    weave=op('MAXIMUM',op('SINE',op('ADD',ribs,lift)),op('SINE',op('SUBTRACT',ribs,lift)))
    lay=op('ADD',turns,op('MULTIPLY',d,2*pi/.116))
    tracer=op('MAXIMUM',op('SINE',lay),.29)
    pale=craft._mix_color(nt,tracer,(.327,.234,.148),(.838,.806,.75))
    # Two-metre inspection intervals in the jacket dye. Unlike the
    # splices these are flush, with no step at the eye or bump in tension.
    mark=op('ABSOLUTE',op('SUBTRACT',op('MODULO',d,2.),.473))
    ink=op('LESS_THAN',mark,.024)
    hit=op('LESS_THAN',mark,.012)
    band=craft._mix_color(nt,hit,(.164,.13,.078),(.64,.404,.108))
    pale=craft._mix_color(nt,ink,pale,band)
    nt.links.new(pale,p.inputs['Base Color'])
    # The outer tracer is a polished off-white strand. Its partner is a
    # little more absorbent. Both travel with the weave under the collars.
    polish=op('ADD',.404,op('MULTIPLY',-.121,op('COSINE',lay)))
    nt.links.new(polish,p.inputs['Roughness'])
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.31
    bump.inputs['Distance'].default_value=.0001
    nt.links.new(weave,bump.inputs['Height'])
    nt.links.new(bump.outputs[0],p.inputs['Normal'])
    tr=nt.nodes.new('ShaderNodeBsdfTranslucent')
    nt.links.new(pale,tr.inputs['Color'])
    mix=nt.nodes.new('ShaderNodeMixShader')
    mix.inputs[0].default_value=.31
    nt.links.new(p.outputs[0],mix.inputs[1])
    nt.links.new(tr.outputs[0],mix.inputs[2])
    # A close-packed cylindrical braid has two skins. A transmitted ray
    # must be able to leave the second skin in the sun's direction.
    back=nt.nodes.new('ShaderNodeBsdfTransparent')
    back.inputs[0].default_value=(.8,.756,.69,1)
    incoming=nt.nodes.new('ShaderNodeLightPath')
    enc=nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(incoming.outputs['Is Shadow Ray'],enc.inputs[0])
    nt.links.new(mix.outputs[0],enc.inputs[1])
    nt.links.new(back.outputs[0],enc.inputs[2])
    nt.links.new(enc.outputs[0],nt.nodes['Material Output'].inputs['Surface'])

class Batch:
    """Small mesh writer. One material table and one object per assembly."""
    def __init__(self):
        self.v=[]; self.f=[]; self.s=[]; self.slots={}; self.idx=[]

    def face(self,f,m,s=False):
        self.f.append(f)
        self.idx.append(self.slots.setdefault(m,len(self.slots)))
        self.s.append(s)

    def mesh(self,n):
        me=bpy.data.meshes.new(tag(n))
        me.from_pydata(self.v,[],self.f)
        for m in self.slots: me.materials.append(M[m])
        me.polygons.foreach_set('material_index',self.idx)
        me.polygons.foreach_set('use_smooth',self.s)
        me.update()
        return me

    def done(self,n):
        return part(n,self.mesh(n),BODY)

    def lathe(self,c,w,profile,m,n=32,caps=True,u=None,start=0,sweep=360,soft=True):
        """Profile travels along axis w, pairs (height,radius)."""
        w=w.normalized()
        if u is None: u=w.orthogonal().normalized()
        v=w.cross(u)
        whole=sweep==360
        stride=n if whole else n+1
        angles=[rad(start+sweep*i/n) for i in range(stride)]
        spokes=[u*cos(t)+v*sin(t) for t in angles]
        h=len(self.v)
        for j,(z,r) in enumerate(profile):
            self.v.extend(c+w*z+d*r for d in spokes)
            if j:
                for i in range(n):
                    p=h+(j-1)*stride+i
                    q=h+(j-1)*stride+(i+1)%stride
                    self.face((p,q,q+stride,p+stride),m if isinstance(m,str) else m[j-1],soft)
        if caps:
            self.face(tuple(range(h+n-1,h-1,-1)),m if isinstance(m,str) else m[0])
            self.face(tuple(range(len(self.v)-n,len(self.v))),m if isinstance(m,str) else m[-1])

    def rod(self,p,q,r,m,n=16,r2=None,b=0):
        w=q-p; l=w.length
        r2=r if r2 is None else r2
        prof=[(0,r),(l,r2)]
        if b: prof=[(0,r-b),(b,r),(l-b,r2),(l,r2-b)]
        self.lathe(p,w,prof,m,n)

    def patch(self,t0,t1,a0,a1,r,m,nt=6,na=18):
        h=len(self.v)
        for i in range(nt+1):
            t=t0+(t1-t0)*i/nt
            for j in range(na+1):
                a=a0+(a1-a0)*j/na
                self.v.append(normal(t,a)*(r(t,a) if callable(r) else r))
                if i*j:
                    p=h+(i-1)*(na+1)+j-1
                    self.face((p,p+na+1,p+na+2,p+1),m,True)

    def wire(self,points,r,m,n=9):
        h=len(self.v)
        for i,p in enumerate(points):
            w=(points[min(len(points)-1,i+1)]-points[max(i-1,0)]).normalized()
            u=(u-w*w.dot(u)).normalized() if i else w.orthogonal().normalized()
            v=w.cross(u)
            for j in range(n):
                a=2*pi*j/n
                self.v.append(p+r*(cos(a)*u+sin(a)*v))
                if i:
                    s=h+(i-1)*n+j; t=h+(i-1)*n+(j+1)%n
                    self.face((s,t,t+n,s+n),m,True)

    def plate(self,c,u,v,x,y,h,m,r=.003,b=.001,arcs=4):
        """Radius-corner plate. c is centre, u,v span the face."""
        w=u.cross(v).normalized()
        b=min(b,.8*r,h*.4)
        r=min(r,x*.49,y*.49)
        corners=[(1,1),(-1,1),(-1,-1),(1,-1)]
        size=4*(arcs+1)
        rings=[(-h/2,b),(-h/2+b,0),(h/2-b,0),(h/2,b)] if b else [(-h/2,0),(h/2,0)]
        first=len(self.v)
        for j,(z,offset) in enumerate(rings):
            for k,(sx,sy) in enumerate(corners):
                for i in range(arcs+1):
                    a=.5*pi*(k+i/arcs)
                    p=c+w*z+u*(sx*(x/2-r)+cos(a)*(r-offset))+v*(sy*(y/2-r)+sin(a)*(r-offset))
                    self.v.append(p)
            if j:
                for k in range(size):
                    p=first+size*(j-1)+k
                    q=first+size*(j-1)+(k+1)%size
                    self.face((p,q,q+size,p+size),m,True)
        self.face(tuple(range(first+size-1,first-1,-1)),m)
        self.face(tuple(range(len(self.v)-size,len(self.v))),m)

    def fast(self,c,w,r=.006,metal='Alloy',n=10):
        """c on the seating face, with an oxidised drive recess."""
        self.lathe(c,w,[(-.34*r,r),(.2*r,r),(.39*r,.8*r),(.4*r,.43*r)],
                   metal,n,False)
        self.rod(c+.26*r*w,c+.36*r*w,.48*r,'Seal',6)

    def hose(self,p,q,r,s,width,m,n=10,steps=22):
        self.wire([p*(1-t)**3+3*q*(1-t)**2*t+3*r*(1-t)*t*t+s*t**3
                   for t in (i/steps for i in range(steps+1))],width,m,n)

def sector(b,a0,lo,hi,mat,fore,i):
    # Explicit return on all four sides. The gasket gap has constant
    # physical width even as the longitude lines crowd near the poles.
    rows,cols=(48,54) if fore else (32,32)
    bias=(.00017,-.00031,.00009,-.00006)[i]
    def edge(k,n,span,gap):
        if k==0: return gap-.00005,-.0096
        if k==1: return gap,-.0024
        if k==2: return gap+.0012,-.0004
        if k>=n+3:
            x,drop=edge(n+5-k,n,span,gap)
            return span-x,drop
        return gap+.0033+(k-3)*(span-2*gap-.0066)/(n-1),0.
    stride=cols+6
    h=len(b.v)
    for row in range(rows+6):
        along,off=edge(row,rows,rad(hi-lo)*R,.0001)
        t=lo+along*180/(pi*R)
        ring=R*sin(rad(t))
        for col in range(cols+6):
            width,dip=edge(col,cols,pi*ring/2,.0018)
            a=a0+width*180/(pi*ring)
            oilcan=.00038*sin(rad(13*t+2*a))*cos(rad(5*t-11*a))
            b.v.append(normal(t,a)*(R+bias+min(off,dip)+oilcan))
            if row*col:
                p=h+(row-1)*stride+col-1
                b.face((p,p+stride,p+stride+1,p+1),
                       'Titanium' if row in (1,rows+5) or col in (1,cols+5) else mat,True)

def brake_code(b,a,t,wide,span,torn):
    # Deliberate gap at every meridian. A peeled end has a short irregular
    # edge with just some adhesive visible beyond it.
    delta=.006*180/(pi*R*sin(rad(t)))
    a+=delta
    if not torn:
        b.patch(t,t+wide,a,a+span,R+.0011,'Index',5,34)
        return
    h=len(b.v)
    steps=28
    for i in range(steps+1):
        theta=t+wide*i/steps
        av=a+span-.67*(i/steps)+RNG.uniform(-.63,.19)
        if i in (6,7,8,22): av-=1.2
        for j in range(29):
            b.v.append(normal(theta,a+(av-a)*j/28)*(R+.0012))
            if i and j:
                p=h+(i-1)*29+j-1
                b.face((p,p+29,p+30,p+1),'Index',True)
    b.patch(t+.04,t+wide-.04,a+span-2.8,a+span+13,R+.00082,'Tape print',6,14)
    for j in range(22):
        x=t+RNG.random()*(wide-.35)
        y=a+span+RNG.uniform(.15,4.9)
        b.patch(x,x+RNG.uniform(.05,.25),y,y+RNG.uniform(.09,.91),R+.0014,'Titanium',1,1)

def latch_traces(b):
    """Brake pads on the launch cage have wiped the edges of the indexing
    bands. Thin fragments of the topcoat are gone at the edges of two shoes."""
    rng=Random(SEED+35)
    def scuff(t,a,length,width,material,drift,radius):
        # A swept arc on the hull. Stroke tapers at either end.
        k=len(b.v)
        for i in range(10):
            f=i/9
            y=a+length*f
            x=t+drift*f+rng.uniform(-.042,.042)
            half=width*(.125+.37*sin(pi*f))*rng.uniform(.62,1.24)
            for sign in (-1,1):
                b.v.append(normal(x+sign*half,y)*radius)
            if i:
                p=k+2*(i-1)
                b.face((p,p+1,p+3,p+2),material,True)
    for t,a in [(47,10),(43,277),(46,168)]:
        for j in range(9):
            x=t+rng.uniform(-.3,.95)
            y=a+rng.uniform(-2.5,0)
            scuff(x,y,rng.uniform(1.7,6.2),rng.uniform(.11,.38),
                  'Titanium' if j%3 else 'Seal',-.47,R+.00136+.00002*j)
    # Faint cut marks by the two release jaws on the flange.
    for a in (22,213):
        for k in range(13):
            scuff(rng.uniform(15.2,16.8),a+rng.uniform(-3,7),rng.uniform(1,12),
                  rng.uniform(.08,.31),'Adhesive' if k%4 else 'Titanium',-.3,
                  R+.00094+.00002*k)
    # The indexing shoes chip small scallops from the stoved finish.
    for t,a,wide,sign in [(47,10,3.9,1),(52,77,4.1,-1),(46,184,3.7,-1),
                           (43,279,3.6,1),(46,196,3.7,1)]:
        edge=t if sign>0 else t+wide
        length=rng.uniform(3.3,7.1)
        for k in range(29):
            pos=a+length*k/29
            sz=rng.uniform(.048,.71)*sin(pi*(k+.1)/29)**.5
            if k%5==0: continue
            p=len(b.v)
            for j in range(4):
                u=pos+.12*j
                b.v.append(normal(edge-.085*sign,u)*(R+.00163))
                b.v.append(normal(edge+sz*sign*rng.uniform(.4,1.31),u)*(R+.00163))
                if j:
                    n=p+2*(j-1)
                    face=(n,n+1,n+3,n+2)
                    b.face(face if sign>0 else face[::-1],'Primer' if k%3 else 'Abraded',True)
        for _ in range(4):
            scuff(edge+sign*rng.uniform(.3,1.4),a+rng.uniform(-.32,2.3),
                  rng.uniform(1.7,4.2),rng.uniform(.07,.3),
                  'Fretting' if rng.random()>.42 else 'Abraded',-.24*sign,R+.00172)
    for a in SHOES[:2]:
        for k in range(11):
            scuff(78.5+rng.uniform(-2,1),a+rng.uniform(-4,1),
                  rng.uniform(.8,4.3),rng.uniform(.08,.33),
                  'Adhesive' if k%3 else 'Titanium',-.32,R+.00088+.000024*k)

def skins():
    b=Batch()
    b.patch(14,168,0,360,R-.008,'Seal',52,128)
    for i in range(SECTORS//2):
        a=CUT+90*i
        for j,(lo,hi) in enumerate([(14.5,88.5),(89.9,166)]):
            mat='Aged' if (i,j)==(2,0) else 'Cool' if (i+j)%2 else 'Porcelain'
            sector(b,a,lo,hi,mat,not j,i)
            t,span,wide=INDEX_STRIPS[i]
            brake_code(b,a,t if not j else 130,wide,span,i==1 and not j)
    b.patch(88.64,89.76,0,360,R-.0003,'Titanium',2,224)
    b.patch(88.78,88.98,0,360,R+.0004,'Alloy',1,224)
    for i in range(WAIST_PINS):
        u=normal(89.4,(i+.5)*360/WAIST_PINS)
        b.fast((R-.0003)*u,u,.0047,'Seal')
    latch_traces(b)
    inspection_seats()
    impacts()
    b.done('Segmented pressure skin')
    fasteners()

def impacts():
    """An old oblique shower has left a few small pits. The lips are
    asymmetric flakes, with the high side away from the direction of travel."""
    b=Batch()
    rng=Random(SEED+175)
    for count,t0,a0,scale in [(93,61,59,14),(46,55,205,8),(29,64,123,9),(19,41,301,6)]:
        for i in range(count):
            t=min(86,max(26,rng.gauss(t0,scale*.79)))
            a=rng.gauss(a0,scale*1.16)
            w=normal(t,a)
            u=normal(t+90,a)
            v=T(a)
            # Most cores 1 to 4 mm across. A few larger flakes of coating
            # lift at the far shoulder and expose oxidised metal.
            r=rng.uniform(.00115,.0034)*(.95 if i%16 else 1.73)
            c=w*(R+.00072)
            h=len(b.v)
            for j in range(7):
                phi=2*pi*j/7
                p=r*rng.uniform(.73,1.26)*(cos(phi)*u+sin(phi)*v*.74)
                b.v.extend([c+p+w*.0001,c+.6*p+w*.00042,c+.43*p-w*.0008])
            for j in range(7):
                s=h+3*j
                e=h+3*((j+1)%7)
                b.face((s,e,e+1,s+1),'Abraded' if j>2 else 'Contact')
                b.face((s+1,e+1,e+2,s+2),'Primer')
            b.face(tuple(h+2+j*3 for j in range(7)),'Fretting')
    b.done('Impact lips')

def inspection_seats():
    """The end of each removable panel falls under its brake track.
    Quarter-turn latches show where a technician can lift the cover."""
    for i in (0,2):
        b=Batch()
        theta,span,width=INDEX_STRIPS[i]
        a=CUT+i*90+span-3.2
        t0=theta+width-.15
        t1=76.2 if not i else 65.8
        # Recessed joint with a thin light return. The access cover shares
        # the original panel's colour. The flange is visible only at the cut.
        b.patch(t0,t1-.9,a-.168,a+.136,R+.00093,'Primer',28,2)
        b.patch(t0,t1-.9,a+.133,a+.31,R+.00085,'Adhesive',28,1)
        b.patch(t1-.17,t1+.12,a-13.2,a-.82,R+.00092,'Primer',2,14)
        b.patch(t1-.9,t1,a-.82,a+.13,R+.00086,'Abraded',2,2)
        t=t1-2.9
        for j in range(2 if not i else 1):
            q=a-2.72-j*7.37
            w=normal(t,q)
            p=w*R
            u=(T(q)+normal(t+90,q)*(.19-.27*j)).normalized()
            v=w.cross(u)
            b.lathe(p,w,[(-.003,.016),(.001,.016),(.0012,.013),
                         (.0014,.010),(.002,.009)],['Abraded','Primer','Titanium','Alloy'],20)
            b.plate(p+w*.0021,u,v,.015,.004,.0015,'Seal',.001,.0003)
        b.done('Brake lining access %d'%(i+1))

def fasteners():
    from mathutils import Matrix
    for renewed in (False,True):
        b=Batch()
        for sign in (-1,1):
            p=X*(sign*.015)
            if renewed:
                # A new oversize cup washer covers only part of the old
                # zinc seat. A dab of torque seal laps onto the paint.
                b.rod(p-.003*Z,p+.0008*Z,.0132,'Primer',16)
                b.rod(p+.0006*Z,p+.0022*Z,.011,'Chrome',16,b=.00062)
                end=(sign*X+.42*W).normalized()
                b.rod(p+Z*.003+end*.004,p+Z*.0016+end*.021,.00235,'Lacquer',7)
            else:
                b.rod(p-.003*Z,p+.001*Z,.0073,'Primer',12)
            b.fast(p+Z*(.002 if renewed else .001),Z,.0072 if renewed else .0053,'Titanium' if renewed else 'Seal')
        me=b.mesh('Replacement' if renewed else 'Joint')
        for i in range(SECTORS//2):
            a=CUT+90*i
            for j in range(SEAM_PAIRS):
                if ((i,j) in RENEWED)!=renewed: continue
                t=PAIR_STATIONS[j]+.165*sin(1.8*j+i*2.3)
                ob=part('Seam %d %d'%(i,j),me,BODY)
                ob.location=normal(t,a)*R+RNG.uniform(-.0007,.0007)*T(a)
                ob.rotation_euler=Matrix((T(a),-normal(t+90,a),normal(t,a))).transposed().to_euler()
                ob.rotation_euler.rotate_axis('Z',rad(4.7*sin(j+1.2*i) if renewed else 1.7*cos(j*4+i)))
                if not renewed:
                    factor=.968+.089*cos(j*3+i*7)
                    ob.scale=(1+.035*sin(i+j),factor,1.)

def termination():
    # The disc seats on the cut edge at 14.5 degrees. Close the recess with
    # the back of the load cell, rather than running the orb through it.
    b=Batch()
    b.rod(.701*W,.737*W,.204,'Seal',80)
    # Separate support rings give a crisp step in the material and
    # keep the contact face flat. Dark dry lubricant inside the recess.
    b.lathe(O,W,[(.733,.191),(.768,.21),(.774,.21),(.778,.207),(.779,.204),
                 (.779,.199),(.779,.185),(.7785,.182),(.776,.18),(.776,.176),
                 (.7785,.174),(.779,.171),(.779,.108),(.779,.104),(.778,.1),
                 (.774,.097),(.774,.092),(.771,.089),(.731,.089)],
            ['Seal','Titanium','Dry film','Dry film','Dry film','Dry film',
             'Dry film','Titanium','Seal','Dry film','Dry film','Dry film',
             'Dry film','Seal','Dry film','Seal','Titanium','Seal'],128,False)
    # The index tab sits on a keyed flat. A spring catch slides down
    # this track when P01 is retrieved.
    b.lathe(O,W,[(.7789,.137),(.7798,.134),(.78,.128),(.779,.125)],
            ['Ink','Fretting','Seal'],24,False,X,186,57)
    # One long orientation tab, black on bone. It meets the detent in the hoop.
    a=96
    b.patch(14.8,23.3,a-7.8,a+7.8,R+.001,'Dry film',12,12)
    b.patch(15.75,19.2,a-2.3,a+2.3,R+.0016,'Fretting',6,4)
    b.patch(16.78,19.2,a-1,a+1,R+.002,'Titanium',5,2)
    b.patch(22.0,22.6,a-2.4,a+2.4,R+.0016,'Abraded',2,4)
    for side in (-1,1):
        d=normal(21.4,a+side*4.4)
        b.fast(d*(R+.001),d,.006,'Titanium')
    for a in [11,51,99,141,187,232,278,323]:
        p=.779*W+.157*D(a)
        b.lathe(p,W,[(-.001,.0125),(.001,.0125),(.0016,.0098),(.0016,.0081)],
                ['Seal','Titanium','Seal'],18)
        b.fast(p+.0015*W,W,.0078,'Contact' if a in (141,187) else 'Titanium')
    for a in [CUT+i*90 for i in range(4)]:
        for s in [-1,1]:
            b.fast(.779*W+.191*D(a)+T(a)*.016*s,W,.006,'Titanium')
    # Exposed aluminium only where the capture jaws have rubbed the finish.
    for a in JAW_WEAR:
        wear=Random(SEED+int(a))
        # A jaw wipes through the outer oxide first. A compact silver
        # leading edge breaks into faint streaks on the adjacent shoulder.
        for offset,span,metal in ((-2,6,'Fretting'),(3,9,'Contact'),(11,2,'Alloy'),
                                  (13,5,'Titanium'),(19,4,'Fretting')):
            b.lathe(O,W,[(.775,.2101),(.778,.2076),(.7794,.204)],
                    metal,11,False,X,a+offset,span*(.79 if a>100 else 1.))
        for k in range(35):
            width=wear.uniform(.0008,.0042)
            r=wear.uniform(.184,.205)
            start=wear.uniform(-4,19)
            b.lathe(O,W,[(.7791+k*.000011,r),(.77913+k*.000011,r-width)],
                    wear.choice(['Contact','Titanium','Fretting','Fretting']),7,False,
                    X,a+start,wear.uniform(1,11))
        # A sprung pawl and its two captive pins, staggered from the rub.
        d=D(a-9); t=T(a-9)
        q=.128*d+.779*W
        b.plate(q,d,t,.036,.068,.004,'Seal',.009,.001)
        b.plate(q+W*.003,d,t,.029,.054,.006,'Titanium',.005,.0012)
        b.plate(q+W*.0065,d,t,.017,.023,.003,'Fretting',.003,.0008)
        for side in (-1,1):
            b.fast(q+W*.006+t*.019*side,W,.0058,'Contact',8)
    b.done('Termination flange')
    throat()
    connector()

def throat():
    b=Batch()
    # Profile support rows keep the narrow chamfers separate from the faces.
    b.lathe(O,W,[(.734,.087),(.772,.087),(.777,.083),(.778,.081),
                 (.778,.076),(.778,.057),(.778,.053),(.777,.051),(.772,.045),(.77,.044),(.734,.044)],
             ['Titanium','Alloy','Contact','Contact','Contact','Alloy',
              'Contact','Titanium','Alloy','Seal'],88,False)
    b.lathe(O,W,[(.768,.044),(.769,.042),(.766,.039),(.763,.039)],'Fretting',56,False)
    b.lathe(O,W,[(.748,.0441),(.756,.042),(.757,.035),(.752,.032),(.731,.032)],'Titanium',48,False)
    b.rod(W*.737,W*.763,.026,'Titanium',6,b=.002)
    b.rod(W*.762,W*.775,.023,'Chrome',32,b=.003)
    b.rod(W*.773,W*.782,.016,'Polyimide',24,b=.001)
    b.lathe(O,W,[(.78,.013),(.786,.014),(.791,.011),(.796,.009),(R,.008),(R,HALF_D-.0002)],'Seal',24,False)
    for h,r in ((.787,.0145),(.792,.012),(.796,.010)):
        b.rod(W*h,W*(h+.0016),r,'Titanium',24,b=.0005)
    # Three offset bayonet ways with sprung dogs. Unequal width keys orientation.
    for k,a in enumerate(DOGS):
        u,v=D(a),T(a)
        width=.022 if k else .031
        b.plate(.064*u+.7785*W,u,v,.038,width+.004,.002,'Dry film',.004,.0006)
        b.plate(.055*u+.782*W,u,v,.027,width-.004,.009,'Titanium',.003,.0016)
        b.rod(.059*u-.53*width*v+.786*W,.059*u+.53*width*v+.786*W,.005,'Chrome',12)
        b.plate(.049*u+.786*W,u,v,.014,width-.01,.007,'Fretting',.002,.001)
        b.plate(.051*u+.790*W,u,v,.009,width-.014,.002,'Contact',.002,.00065)
        for d in [30,86]:
            b.fast(.068*D(a+d)+.778*W,W,.0048,'Titanium')
    # Hand paint crosses the two mating faces, lining up only on lock.
    u=D(-39); v=T(-39)
    # Two dabs made with one drag of a lacquer pen. Colour laps the
    # bevel but skips the gap. Neither part is a free-standing wire.
    for path in (((.063,.778,0,.003),(.067,.778,-.0006,.006),(.077,.778,.0004,.0048),
                  (.081,.778,.001,.0058),(.085,.775,.0017,.004),(.086,.7735,.002,.0027)),
                 ((.094,.774,.001,.004),(.097,.774,.0007,.0053),(.1,.778,.001,.0058),
                  (.105,.779,.0008,.005),(.119,.779,.003,.006),(.129,.779,.005,.0044),
                  (.133,.779,.005,.0013))):
        start=len(b.v)
        for i,(x,y,z,r) in enumerate(path):
            for j in range(3):
                b.v.append(x*u+(y+(.00145 if j==1 else .00023))*W+(z+(j-1)*r)*v)
            if i:
                n=start+3*(i-1)
                for j in range(2): b.face((n+j,n+3+j,n+4+j,n+1+j),'Lacquer',True)
    b.done('Keyed throat ferrule and strain boot')

def connector():
    b=Batch()
    u=D(106); v=T(106)
    p=.131*u
    b.plate(p+.78*W,u,v,.052,.075,.006,'Titanium',.007,.0015)
    b.rod(p+.782*W,p+.787*W,.024,'Chrome',12,b=.001)
    b.rod(p+.787*W,p+.793*W,.017,'Seal',20,b=.001)
    b.rod(p+.793*W,p+.799*W,.011,'Polyimide',12,b=.0015)
    for side in [-1,1]:
        b.fast(p+.029*side*v+.783*W,W,.005)
    # A short loop allows electrical separation without loading the signal pin.
    b.hose(.131*u+.795*W,.117*u-.073*v+.795*W,.04*u-.035*v+.794*W,
           .009*u+.779*W,.0045,'Polyimide')
    b.hose(.13*u+.794*W,.116*u-.052*v+.796*W,.045*u-.019*v+.794*W,
           .011*u+.78*W,.0031,'Seal')
    # Small keyed ferrules, warm copper peeking out below the sleeve.
    b.lathe(p,W,[(.791,.0175),(.794,.0175),(.795,.0145),(.795,.011)],
            ['Fretting','Contact','Ferrule'],12,False)
    b.lathe(O,W,[(.794,.011),(.796,.012),(.799,.0105),(.8,.009)],
            ['Fretting','Ferrule','Titanium'],18,False)
    b.done('Signal pin and pigtails')

def instruments():
    # Slightly dissimilar field stops for the two acceptance angles.
    for j,(t,a,r) in enumerate(APERTURES):
        b=Batch()
        w=normal(t,a)
        u=normal(t+90,a)
        v=T(a)
        c=w*R
        b.lathe(c,w,[(-.008,r*1.24),(.0001,r*1.24),(.001,r*1.2),
                     (.001,r),(.0,r*.96)],'Titanium' if not j else 'Adhesive',48,False)
        b.lathe(c,w,[(-.004,r),(.006,r),(.008,r-.002),(.008,r*.74),
                     (.006,r*.69),(.001,r*.69)],'Alloy',48,False)
        b.lathe(c,w,[(.0005,r*.74),(.009,r*.72),(.017,r*.68),(.018,r*.65),
                     (.018,r*.59),(.015,r*.56),(.0001,r*.56)],'Seal',40,False)
        b.lathe(c,w,[(.011,r*.707),(.0125,r*.69)],'Chrome',40,False)
        b.lathe(c,w,[(-.002,r*.57),(.002,r*.56),(.005,r*.43),
                     (.0066,r*.26),(.007,r*.14)],'Glass',40)
        for k in range(0,360,60):
            ang=rad(k+10*j)
            d=cos(ang)*u+sin(ang)*v
            b.fast(c+d*r*1.11+w*.0009,w,.0039,'Seal',8)
        # Two small opposing spanner slots and an opening index.
        for k in [0,180]:
            b.lathe(c,w,[(.0083,r*.93),(.0084,r*.81)],'Titanium',5,False,u,k+16,12)
        if j:
            # A crescent baffle with a light lip outside the acceptance cone.
            prof=[(.006,r*.83),(.03,r*.84),(.032,r*.79),(.032,r*.73),(.014,r*.7)]
            b.lathe(c,w,prof,['Titanium','Alloy','Chrome','Seal'],36,False,u,-68,140)
            for k in [-68,72]:
                d=rad(k)
                e=u*cos(d)+v*sin(d)
                b.rod(c+w*.007+e*r*.773,c+w*.031+e*r*.78,.0023,'Titanium',8)
        else:
            b.plate(c-u*.061-w*.0016,u,v,.017,.006,.003,'Polyimide',.001,.0004)
        b.done('Occultation receiver %02d'%(j+1))
    pilot()
    stencil()
    service_covers()
    fittings()

def pilot():
    b=Batch()
    w=normal(53,-49)
    u,v=normal(143,-49),T(-49)
    p=w*R
    b.plate(p+w*.001,u,v,.056,.083,.009,'Titanium',.012,.002)
    for s in (-1,1):
        b.fast(p+w*.005+v*.033*s,w,.004,'Alloy')
    b.rod(p+.005*w,p+.015*w,.025,'Seal',12,b=.002)
    b.lathe(p,w,[(.013,.023),(.019,.021),(.021,.018),(.021,.014),(.018,.013)],'Chrome',32,False)
    b.lathe(p,w,[(.017,.014),(.025,.014),(.03,.012),(.033,.007),(.034,.004)],
            ['Polyimide','EMIT_Telemetry','EMIT_Telemetry','EMIT_Telemetry'],32)
    b.lathe(p,w,[(.021,.017),(.025,.016),(.026,.014)],'Polyimide',32,False)
    b.done('Amber pilot')

def stencil():
    """Paint passes projected on the spherical panel, gaps hold the counters."""
    b=Batch()
    w=normal(33,46)
    u=(D(18)-w.dot(D(18))*w).normalized()
    v=w.cross(u)
    def station(x,y):
        return (R*w+.00555*((x-11)*u+(y-5)*v)).normalized()*(R+.00108)
    def line(a,c,width=1.74,m='Ink'):
        x,y=a; dx,dy=c[0]-x,c[1]-y
        L=sqrt(dx*dx+dy*dy)
        steps=max(1,round(L*.6))
        h=len(b.v)
        for i in range(steps+1):
            for side in (-.5,.5):
                b.v.append(station(x+dx*i/steps-side*width*dy/L,
                                   y+dy*i/steps+side*width*dx/L))
            if i:
                p=h+2*(i-1)
                b.face((p,p+2,p+3,p+1),m,True)
    # Stencil face, hand-cut bridges and clipped corners.
    for p,q in [((0,0),(0,10)),((-.2,9.2),(3.9,9.2)),((4.7,8.9),(5.3,8.3)),
                ((5.3,8.45),(5.3,5.4)),((5.5,5.6),(4.3,4.5)),((4.6,4.6),(1.7,4.6)),
                ((9,1.5),(9,8.6)),((14.4,1.5),(14.4,8.6)),((10,9.2),(13.6,9.2)),
                ((10,.8),(13.6,.8)),((17.9,7.5),(20.5,9.3)),((20.2,10),(20.2,0))]:
        line(p,q)
    # An optically read check strip under the ID, milled through the
    # same mask. Two unprinted gaps separate the three check groups.
    for j,width in enumerate((.5,1.2,.48,.78,0,.52,.91,.48,0,.65,1.3,.44,.64)):
        x=.12+1.56*j
        if width: line((x,-3.64),(x,-1.91 if j not in (0,12) else -1.38),width,'Primer')
    line((-.45,-5.1),(20.8,-5.1),.46,'Primer')
    b.done('Stencilled P01')

def service_covers():
    """Puckered multilayer covers secured with tape and a centre latch.
    The second, more compressed one is farther round towards the waist."""
    for index,(t,a) in enumerate(COVERS):
        u,v,w=normal(t+90,a),T(a),normal(t,a)
        b=Batch()
        length=.205 if not index else .165
        width=.154 if not index else .134
        def seat(x,y,h):
            return (R*w+x*u+y*v).normalized()*(R+h)
        def pad(x,y):
            edge=max(abs(x),abs(y))
            ridge=(.002*sin(19*x+8*y)+.0014*sin(27*y-3*x)+.0014*sin(9*x-8*y))
            shrink=abs(sin(12*x*y+4*x))**6
            fold=max(0,1-abs(x-.21-.48*y)*6)
            return (.004+.003*fold+.0014*x*sin(11*y-x)
                    +max(0,1-edge)**.5*(.01+ridge)+.003*shrink*(1-edge))
        def cloth(xs,ys,dh,m,nx,ny):
            h=len(b.v)
            for i in range(nx+1):
                x=xs[0]+(xs[1]-xs[0])*i/nx
                for j in range(ny+1):
                    y=ys[0]+(ys[1]-ys[0])*j/ny
                    # Tape under tension at the latch, tucked at the corners.
                    corner=max(0.,abs(x)+abs(y)-1.61)
                    px=x*length*.5-.017*corner*x+.0021*y*sin(7*x+y)
                    py=y*width*.5-.015*corner*y+.0028*x*sin(6*y-2*x)
                    z=pad(x,y)+dh
                    if max(abs(x),abs(y))>=1.025: z=-.003
                    b.v.append(seat(px,py,z))
                    if i*j:
                        s=h+(i-1)*(ny+1)+j-1
                        b.face((s,s+ny+1,s+ny+2,s+1),m,True)
        cloth((-1.1,1.1),(-1.1,1.1),0,'Foil' if not index else 'Adhesive',48,40)
        for side in (-1,1):
            limits=(.84,1.057) if side==1 else (-1.057,-.84)
            cloth(limits,(-1,1),.0014,'Adhesive' if side>0 else 'Cool',5,24)
            cloth((-.89,.89),limits,.00162,'Adhesive',24,5)
            for sy in (-1,1):
                p=seat(.446*length*side,.44*width*sy,.0083)
                b.fast(p,p.normalized(),.006,'Alloy')
        # Latch plinth and its turned over-centre toggle.
        p=seat(-.012,0,.015)
        b.plate(p,u,v,.054,.098,.01,'Titanium',.008,.002)
        b.plate(p+w*.006,u,v,.031,.081,.005,'Seal',.005,.001)
        for s in (-1,1):
            b.plate(p+w*.009+s*v*.031,u,v,.021,.014,.012,'Alloy',.003,.001)
        b.rod(p+w*.015-v*.032,p+w*.015+v*.032,.0055,'Chrome',14)
        b.plate(p+w*.018+u*.011,u,v,.028,.039,.005,'Alloy',.005,.001)
        b.plate(p+w*.021+u*.017,u,v,.008,.031,.001,'Polyimide',.001,.0003)
        if not index:
            # Bonding braid added after installation, bolted through the tape.
            p1=seat(.052,-.068,.008)
            p2=seat(-.011,-.146,.006)
            for p in [p1,p2]:
                b.rod(p-.014*w,p+.003*w,.016,'Titanium',20,b=.001)
                b.rod(p+.002*w,p+.005*w,.013,'Ferrule',18,b=.0007)
                b.fast(p+.005*w,w,.0086,'Chrome')
            for j in range(-4,5):
                d=(u*.78-v*.61)*j*.0024
                b.hose(p1+d,p1+d+.055*w-.021*v,p2+d+.032*w+.011*v,p2+d,
                       .0018,'Contact' if j%2 else 'Binding',6,18)
        b.done('Service blanket %02d'%(index+1))

def fittings():
    """Telemetry patches, an externally repaired receiver loom and
    fold-flat handling bails. Most of this work is on one removable panel."""
    for i,(t,a,slant) in enumerate(((52,53,-.18),(56,146,.41))):
        b=Batch()
        w=normal(t,a)
        u=(normal(t+90,a)+T(a)*slant).normalized()
        v=w.cross(u)
        p=w*R
        # The two planar ceramics sit on shimmed feet. Gaskets bury into
        # the skin under the outside corners as well as at centre.
        b.plate(p-w*.001,u,v,.098,.079,.009,'Titanium',.011,.0015)
        b.plate(p+w*.004,u,v,.089,.073,.004,'Seal',.009,.001)
        b.plate(p+w*.009,u,v,.072,.055,.009,'Abraded' if i else 'Adhesive',.005,.0016)
        b.plate(p+w*.013,u,v,.062,.046,.003,'Contact' if i else 'Fretting',.006,.0008)
        b.plate(p+w*.0146,u,v,.046 if i else .052,.035 if i else .039,
                .0012,'Mica' if i else 'Adhesive',.0016,.0003)
        for x in (-1,1):
            for y in (-1,1):
                b.fast(p+w*.006+u*.039*x+v*.029*y,w,.0046,'Contact' if i else 'Titanium',8)
        # Short printed feed at the corner of the upper face.
        b.plate(p+w*.015+u*.016-v*.009,u,v,.031,.005,.001,'Ferrule' if i else 'Fretting',.0008,.0003)
        b.done('Patch antenna %d'%(1+i))

    # Run the paired leads from a small flange just clear of the receiver
    # to the flex boot under the service blanket. Clips turn with the
    # tangent of the path. The wire retains a small set between saddles.
    b=Batch()
    stops=(0,.069,.205,.412,.547,.74,.911,1)
    def station(x):
        t=34.2+22.9*x
        a=23.2+11.8*x+1.43*sin(2*pi*x)
        return normal(t,a)
    def basis(f):
        w=station(f)
        u=(station(f+.001)-station(f-.001)).normalized()
        v=w.cross(u).normalized()
        return w*R,u,v,w
    for i,x in enumerate(stops):
        p,u,v,w=basis(x)
        if i in (0,len(stops)-1):
            b.plate(p+.003*w,u,v,.039,.045,.011,'Titanium',.006,.001)
            b.plate(p+.01*w,u,v,.026,.032,.011,'Alloy',.004,.001)
            b.plate(p+.016*w,u,v,.018,.028,.002,'Seal',.002,.0006)
            for k in (-1,1):
                b.fast(p+.008*w+.017*k*v,w,.0044,'Contact',8)
        else:
            side=1 if i in (1,4,5) else -1
            b.plate(p+.001*w+.006*side*v,u,v,.016,.035,.005,'Titanium',.004,.0007)
            b.fast(p+.004*w+.017*side*v,w,.0052,'Alloy',8)
            b.plate(p+.009*w,u,v,.011,.022,.01,'Contact' if i!=3 else 'Polyimide',.004,.001)
        if not i: continue
        for j in (0,1):
            pts=[]
            for k in range(13):
                h=k/12
                q,du,dv,dw=basis(stops[i-1]*(1-h)+x*h)
                lift=(.002+.0018*sin(i*1.7+j))*sin(pi*h)
                bow=(.0038 if j else -.001)*sin(pi*h)
                pts.append(q+dw*(.008+lift)+dv*((.004 if j else -.004)+bow))
            b.wire(pts,.0036 if j else .0048,'Seal' if j else 'Polyimide',9)
    b.done('Receiver jumper and saddles')

    for j,(t,a,slant) in enumerate(((65,104,.31),(34.8,198,-.23))):
        b=Batch()
        w=normal(t,a)
        v=(T(a)+slant*normal(t+90,a)).normalized()
        u=v.cross(w)
        p=R*w
        b.plate(p+.001*w,u,v,.067,.124,.008,'Abraded',.014,.001)
        for s in (-1,1):
            q=p+v*(.042*s)
            b.plate(q+.007*w,u,v,.057,.033,.01,'Titanium',.006,.0015)
            for k in (-1,1):
                b.fast(q+w*.012+u*.019*k,w,.0055,'Contact',8)
            b.rod(q+.01*w,q+.022*w,.012,'Alloy',14,b=.0015)
            b.rod(q+.021*w-.01*v,q+.021*w+.01*v,.009,'Fretting',14,b=.001)
        r=(u*(.034 if j else .029)+w*(.015 if j else .029))
        mid=p+w*.021
        pts=[mid-v*.042,mid-v*.042+r*.64,mid-v*.04+r*.91,mid-v*.033+r,
             mid+v*.033+r,mid+v*.04+r*.91,mid+v*.042+r*.64,mid+v*.042]
        b.wire(pts,.0059,'Alloy',12)
        b.rod(mid+r-.023*v,mid+r+.018*v,.0064,'Chrome',12,b=.0006)
        # Hoist arrow points to the hinge. The foot plate takes the
        # concentrated load and the painted edge has been polished off.
        tip=t-3.82
        b.patch(tip-2.6,tip-.58,a-.38,a+.38,R+.00098,'Primer',5,2)
        for k in range(7):
            d=(7-k)*.205
            b.patch(tip-.99+.14*k,tip-.84+.14*k,a-d,a+d,R+.00099,'Primer',1,3)
        b.done('Handling bail %d'%(1+j))

def launch_shoes():
    """The three retractors have released these passive strike pins.
    All stay behind the ring once deployment starts."""
    for j,a in enumerate(SHOES):
        b=Batch()
        angle=83
        w=normal(angle,a)
        u=normal(angle+90,a)
        v=T(a)
        p=R*w
        b.plate(p-w*.003,u,v,.117,.142,.013,'Titanium',.014,.002)
        b.plate(p+w*.005,u,v,.108,.123,.008,'Alloy',.012,.0018)
        b.plate(p+w*.009,u,v,.06,.062,.002,'Seal',.009,.0007)
        for s in [-1,1]:
            for k in [-1,1]:
                b.fast(p+u*.041*k+w*.009+v*.05*s,w,.005,'Titanium')
            # Each cheek narrows down to a circular bearing boss.
            q=p+v*(s*.038)
            b.plate(q+w*.013,u,v,.072,.015,.011,'Titanium',.004,.0014)
            b.plate(q+w*.023,u,v,.045,.012,.028,'Titanium',.005,.002)
            z=q+w*.036
            b.rod(z-v*.009,z+v*.009,.021,'Alloy',18,b=.002)
            b.fast(z+s*v*.009,v*s,.011)
        b.rod(p+w*.036-v*.038,p+w*.036+v*.038,.009,'Titanium',16,b=.001)
        b.rod(p+w*.036-v*.026,p+w*.036+v*.026,.01,'Chrome',16,b=.0015)
        if not j:
            b.plate(p+u*.036+w*.009,u,v,.012,.056,.002,'Polyimide',.002,.0005)
        b.done('Launch catch %d'%(j+1))

def shade():
    """A narrow-gap thermal break and sandwich shield on six hard points."""
    b=Batch()
    y=-W
    r=SHADE_R
    # Cover the polar cut-out with the stand-off for the sunward sensor.
    b.rod(y*.728,y*.792,.223,'Titanium',72,.204,.005)
    b.rod(y*.786,y*.811,.178,'Seal',48,b=.003)
    b.rod(y*.806,y*.84,.083,'Foil',24,b=.004)
    for i in range(SHADE_FEET):
        a=i*360/SHADE_FEET+22
        u=D(a); v=T(a)
        p=.304*u+.739*y
        b.rod(p-.022*y,p+.018*y,.041,'Titanium',20,b=.002)
        q=.448*u+.865*y
        b.rod(q-.016*y,q+.006*y,.036,'Alloy',20,b=.004)
        for side in (-1,1):
            end=q+side*.079*v
            b.rod(end-.02*y,end+.004*y,.03,'Titanium',20,b=.003)
            b.rod(p+side*.019*v+.006*y,end-.013*y,.009,'Alloy',12,b=.001)
        b.rod(q-.007*y,.164*u+.792*y,.009,'Titanium',10)
    z=.875
    b.lathe(O,y,[(.857,r-.021),(.861,r-.008),(.864,r-.004),(.878,r-.004),
                 (.882,r-.006),(.899,r-.006),(.91,r-.028)],
            ['Seal','Titanium','Carbon','Alloy','Carbon','Carbon'],144,True,X)
    b.rod(.909*y,.917*y,r-.034,'Carbon',144,b=.003)
    b.lathe(O,y,[(.882,r-.009),(.885,r),(.889,r),(.89,r-.008)],
            ['Titanium','Alloy','Carbon'],144,False,X)
    b.lathe(O,y,[(.856,r-.018),(.857,r-.036)],'Seal',144,False,X)
    for i in range(SHADE_FEET):
        a=i*360/SHADE_FEET+22
        u=D(a); v=T(a)
        p=z*y+(r-.007)*u
        b.plate(p,y,v,.049,.038,.018,'Titanium',.004,.002)
        b.fast(p+.009*u,u,.005,'Alloy')
        b.fast((r-.059)*u+.917*y,y,.009,'Titanium')
        b.rod((r-.033)*u+.917*y,.086*u+.917*y,.0017,'Seal',8)
    # An unevenly annealed patch above a hot stand-off.
    b.lathe(O,y,[(.865,r-.0039),(.879,r-.0032),(.884,r+.0004),(.889,r+.0004),(.897,r-.0054),(.91,r-.0268)],
            'Cinder',24,False,X,-64,47)
    b.lathe(O,y,[(.9174,r-.041),(.9176,r-.187)],'Cinder',24,False,X,-64,47)
    b.done('Flux shade')

def boom_foot(b,u,v,long):
    """Two different generations of boots on the same cast mounting."""
    b.plate(u*.793,v,W,.171,.212,.025,'Titanium',.029,.004)
    b.plate(u*.805,v,W,.165,.206,.012,'Alloy',.026,.002)
    for sy in (-1,1):
        for sx in (-1,1):
            b.fast(.811*u+.063*v*sx+.08*W*sy,u,.009,'Chrome')
    b.rod(.806*u,.828*u,.081,'Seal',32,.069,.003)
    b.rod(.823*u,.841*u,.069,'Chrome',32,b=.003)
    b.rod(.839*u,.909*u,.053,'Titanium',24,.043)
    if long:
        for j in range(4):
            h=.841+.015*j
            r=.063-.003*j
            b.lathe(O,u,[(h,r-.008),(h+.005,r),(h+.009,r),(h+.016,r-.009)],'Seal',28)
        b.rod(.899*u,.93*u,.051,'Titanium',24,.04,.003)
    else:
        b.lathe(O,u,[(.839,.059),(.845,.063),(.852,.064),(.893,.055),
                    (.898,.05),(.909,.041)],'Polyimide',28)
        b.rod(.856*u,.864*u,.064,'Oxide',28,b=.001)
        b.rod(.863*u,.869*u,.062,'Titanium',28)
        b.rod(.901*u,.919*u,.049,'Chrome',24,b=.002)
    # The two splayed cheeks carry the launch side-load.
    for s in [-1,1]:
        d=v*s
        q=.83*u+d*.074
        b.plate(q,v,W,.022,.077,.044,'Alloy',.004,.0018)
        b.rod(q-.04*W,q+.042*W,.012,'Titanium',14,b=.002)
        b.fast(q+.042*W,W,.007)
        b.rod(q+d*.004,(.986 if long else .934)*u+d*.029,.009,'Alloy',12,b=.001)
    p=u*.785+W*.147+v*.032
    b.rod(p-u*.01,p+u*.024,.024,'Titanium',20,b=.002)
    b.rod(p+u*.022,p+u*.035,.016,'Chrome',8,b=.002)
    b.rod(p+u*.033,p+u*.05,.011,'Seal',16,b=.0015)
    q=u*(1.017 if long else .931)+W*.027
    b.hose(p+u*.048,p+u*.115-v*.021,q+W*.071-v*.02,q,
           .0065,'Polyimide' if long else 'Seal')
    b.hose(p+u*.045+v*.006,p+u*.14+v*.01,q+W*.046+v*.012,q+v*.01,
           .0037,'Seal' if long else 'Alloy')

def sleeve(b,u,v,start,end,r,m,seed):
    """A split insulating sleeve with a compressed hem at each collar."""
    rng=Random(seed)
    columns=28
    rows=34
    h=len(b.v)
    for j in range(rows+1):
        x=j/rows
        neck=min(1,8*x,8*(1-x))
        for k in range(columns):
            a=2*pi*k/columns
            d=cos(a)*v+sin(a)*W
            fold=.035*sin(3*a+57*x)+.059*abs(sin(7*a-34*x))+.031*sin(6*a+14*x)
            rho=r*(.94+neck*(.06+fold+rng.uniform(-.043,.043)))
            b.v.append(u*(start+(end-start)*x)+rho*d)
            if j:
                p=h+(j-1)*columns+k; q=h+(j-1)*columns+(k+1)%columns
                b.face((p,q,q+columns,p+columns),m,False)
    for a in [start,end]:
        b.rod((a-.009)*u,(a+.009)*u,r*1.08,'Alloy',28,b=.002)
    p=W*(r+.002)
    b.rod(p+u*start,p+u*end,.0029,'Adhesive',8)

def long_pickup():
    b=Batch()
    u=D(LONG); v=T(LONG)
    boom_foot(b,u,v,True)
    b.rod(u*.9,u*1.36,.031,'Titanium',24,.024)
    b.rod(u*.96,u*1.014,.038,'Alloy',24,b=.003)
    b.rod(u*1.015,u*1.041,.037,'Polyimide',24,b=.002)
    sleeve(b,u,v,1.043,1.352,.032,'Foil',SEED+18)
    # Crimped close-out tapes compress the foil, with one dark
    # and one replacement binding. Bypass lead carried above the join.
    for x,r,m in ((1.075,.012,'Adhesive'),(1.295,.009,'Mica')):
        b.rod((x-r)*u,(x+r)*u,.0371,m,28,b=.001)
        b.rod((x-r-.002)*u,(x-r+.001)*u,.0376,'Titanium',28)
        b.plate(x*u+W*.037,u,v,1.68*r,.024,.006,'Titanium',.002,.001)
        b.fast(x*u+W*.04,W,.005,'Alloy')
    b.hose(1.062*u+.032*W-.005*v,1.105*u+.054*W-.021*v,
           1.238*u+.039*W-.019*v,1.327*u+.031*W+.008*v,.0034,'Fretting')
    b.rod(1.166*u,1.18*u,.0363,'Titanium',24,b=.0015)
    # A signal cable remains visible outside the break in insulation.
    b.rod(1.33*u,1.658*u,.019,'Alloy',20,.014)
    b.rod(1.353*u,1.399*u,.028,'Titanium',16,b=.003)
    b.rod(1.383*u,1.397*u,.029,'Chrome',24,b=.0015)
    b.hose(1.326*u+.031*v,1.428*u+.033*v,1.543*u+.019*v,
           1.658*u+.019*v,.0043,'Seal')
    b.rod(1.494*u,1.51*u,.027,'Adhesive',20,b=.001)
    b.rod(1.412*u,1.431*u,.0196,'Ink',20,b=.001)
    b.rod(1.444*u,1.453*u,.0193,'Fretting',20,b=.001)
    b.rod(1.51*u,1.53*u,.021,'Titanium',18,b=.001)
    b.rod(1.598*u,1.675*u,.022,'Titanium',20,b=.001)
    b.rod(1.616*u,1.638*u,.024,'Polyimide',20,b=.002)
    # Orthogonal electrodes at the free end. Ceramic standoffs, a pair
    # of wafer pickups on nickel arms and one axial collector.
    b.rod(1.652*u,1.662*u,.045,'Alloy',20,b=.0015)
    b.rod(1.661*u,1.73*u,.026,'Alloy',12,b=.004)
    b.plate(1.696*u,v,W,.069,.055,.035,'Titanium',.009,.005)
    b.rod(1.729*u,1.752*u,.036,'Titanium',24,.022,.004)
    for sign in [-1,1]:
        d=(.958*v+.287*W).normalized()*sign
        p=u*1.695
        b.rod(p+.03*d,p+.062*d,.011,'Adhesive',16,.009,.002)
        b.rod(p+.059*d,p+.14*d,.0056,'Titanium',10)
        b.rod(p+.137*d,p+.148*d,.018,'Fretting',16,b=.0024)
        b.rod(p+.148*d,p+.154*d,.011,'Seal',16,b=.001)
        b.fast(p+W*.027+sign*.02*v,W,.005)
    b.rod(1.751*u,1.779*u,.017,'Adhesive',16,.011,.001)
    b.rod(1.772*u,1.827*u,.0057,'Titanium',12)
    b.rod(1.816*u,1.847*u,.012,'Glass',16,b=.0055)
    ob=b.done('Extending field pickup')
    # Elastic set at the insulating sleeve. A small damped motion rides
    # the slow torsion. All wires, clamps and electrodes bend together.
    ob.shape_key_add(name=tag('Straight spar'))
    keys=ob.data.shape_keys
    keys.name=tag('Whip')
    key=ob.shape_key_add(name=tag('Coast flex'),from_mix=False)
    key.slider_min=-1
    for pt in key.data:
        d=max(0.,pt.co.dot(u)-.949)
        f=min(1.,d/.90)
        mode=f*f*(1.5-.5*f)
        slope=f*(3.-1.5*f)/.90
        axis=.946*v-.324*W
        pt.co+=.0185*(axis*mode-u*(slope*pt.co.dot(axis)))
    for f in frames(3):
        t=(f-1)/base.FPS
        envelope=.79-.42*t/(4.+abs(t))
        key.value=min(.99,envelope)*sin(2*pi*.58*t-.42)
        key.keyframe_insert('value',frame=f)
    timed(keys,'Elastic coast')

def short_pickup():
    b=Batch()
    u=-D(LONG); v=-T(LONG)
    boom_foot(b,u,v,False)
    b.rod(u*.91,u*1.107,.031,'Oxide',24,.028,b=.003)
    b.rod(u*.966,u*1.047,.032,'Alumina',24,.031,b=.0018)
    b.rod(u*1.049,u*1.061,.031,'Mica',20,b=.001)
    b.rod(u*1.067,u*1.072,.030,'Chrome',20)
    b.fast(u*1.018+W*.031,W,.006,'Titanium',8)
    b.rod(u*.918,u*.946,.038,'Seal',24,b=.001)
    b.rod(u*1.076,u*1.099,.045,'Titanium',20,b=.003)
    b.rod(u*1.096,u*1.16,.041,'Foil',24,b=.003)
    b.rod(u*1.151,u*1.172,.044,'Alloy',20,b=.002)
    p=1.132*u
    for i in range(3):
        a=rad(134+120*i)
        d=v*cos(a)+W*sin(a)
        b.rod(p+.033*d,p+.057*d,.013,'Titanium',14,.009,b=.002)
        b.rod(p+.056*d,p+.109*d,.0044,'Alloy',10)
        b.rod(p+.104*d,p+.121*d,.007,'Polyimide',12,b=.002)
    b.rod(u*1.169,u*1.192,.023,'Seal',20,b=.003)
    b.rod(u*1.189,u*1.254,.006,'Alloy',12)
    b.rod(u*1.249,u*1.27,.012,'Chrome',12,b=.003)
    # Folded sample loops emerge from a short feedthrough strip. Different
    # spring-back on each pair of tails gives them a slight fan.
    b.plate(u*1.007+v*.033,u,-W,.16,.041,.019,'Titanium',.006,.002)
    for k in range(LOOPS):
        c=u*(.951+.037*k)
        span=LOOP_SPANS[k]
        d=(v+W*(.16-k*.055)+u*(k-1.5)*.027).normalized()
        r=.0132
        pts=[c-u*r+v*.044,c-u*r+d*(span-.029)]
        for j in range(15):
            a=j*pi/14
            pts.append(c-u*r*cos(a)+d*(span+r*sin(a)))
        pts.extend([c+u*r+d*(span-.03),c+u*r+v*.044])
        b.wire(pts,.00465,'Alumina',10)
        for s in (-1,1):
            p=c+s*r*u
            b.rod(p+.038*v,p+.055*v,.006,'Polyimide',12,b=.001)
    b.done('Sampler and stub aerial')

def booms():
    long_pickup()
    short_pickup()

def bow_mode(u,k):
    a=2.5*u-k*pi/2
    return BOW*sin(pi*u)*(sin(a)*Z+.49*cos(a)*X)

def travelling_bow(f):
    t=(base.free_length(f)-base.free_length(1))/base.PAYOUT
    ph=1.28*t+.09*sin(t*.9)
    scale=min(1.,sqrt(base.free_length(f)/6))
    return scale*cos(ph),scale*sin(ph)

def bands():
    """Sleeves follow the actual deformed centreline. The jacket moves
    through the fixed eye, so each sleeve comes into view end first."""
    def at(f,d):
        length=base.free_length(f)
        u=max(0.,1-d/length)
        c,s=travelling_bow(f)
        return V(base.EXIT)-W*(u*length)+bow_mode(u,0)*c+bow_mode(u,1)*s
    for i,(a,b) in enumerate(REPAIRS+((0.,.169),)):
        m=Batch()
        l=b-a
        if not a:
            # Tapered spring guard lapping the load ferrule. The free
            # braid itself still runs all the way to the face of the pin.
            m.lathe(O,-W,[(0,.0059),(.005,.007),(.067,.0094),(.084,.011),
                          (.105,.011),(.114,.012),(.151,.012),(.16,.014),
                          (.166,.013),(.169,.009)],
                    ['Seal','Titanium','Contact','Seal','Alloy','Fretting',
                     'Ferrule','Contact','Alloy'],20,False,X)
            for j in range(6):
                h=.011+j*.012
                r=.0074+j*.00047
                m.lathe(O,-W,[(h,r-.001),(h+.001,r+.0008),(h+.005,r+.0008),
                              (h+.006,r-.001)],'Contact' if j%2 else 'Titanium',16,False,X)
            m.rod(.119*(-W),.14*(-W),.0127,'Chrome',18,b=.00065)
        else:
            # One overwrap feathered into the lay, a woven reinforcement,
            # then an offset keeper placed by hand.
            r=HALF_D+(.00145 if i!=2 else .0011)
            m.lathe(O,-W,[(0,HALF_D-.00014),(.003,r),(.012,r),(.015,r-.00035),
                          (l-.013,r-.00036),(l-.011,r),(l-.004,r),(l,HALF_D-.00018)],
                    ['Titanium','Ferrule','Titanium','Binding' if i!=2 else 'Adhesive',
                     'Primer','Titanium','Alloy'],18,False,X)
            for j in range(2 if i!=2 else 1):
                h=(.016+.016*j) if not i else .019+.031*j
                m.lathe(O,-W,[(h,r-.00053),(h+.001,r+.0002),
                              (h+.0076,r+.00034),(h+.01,r-.00055)],
                        'Seal' if i!=2 else 'Binding',16,False,X)
        ob=part('Jacket binding %d'%(i+1),m.mesh('Splice %d'%(i+1)))
        ob.rotation_mode='QUATERNION'
        start=1+base.FPS*(a-base.free_length(1))/base.PAYOUT
        stop=start+l*base.FPS/base.PAYOUT
        # A clamp to EXIT is only needed during the far wide shot.
        times=set(frames(2))
        times.update(t for t in (start,stop) if FIRST<t<LAST)
        for f in sorted(times):
            p=at(f,b)
            v=at(f,a)-p
            active=v.length>1e-6
            ob.location=p
            ob.rotation_quaternion=(-W).rotation_difference(v.normalized() if active else -W)
            # The loose end grows out of the eye. Keep the cross-section
            # full from first emergence and avoid singular matrices.
            ob.scale=(1.,max(.00001,v.length/l),1.) if active else (.00001,.00001,.00001)
            ob.keyframe_insert('location',frame=f)
            ob.keyframe_insert('rotation_quaternion',frame=f)
            ob.keyframe_insert('scale',frame=f)
        timed(ob,'Bound jacket %d'%(i+1),True)

def free_line():
    """The two transverse modes are a quadrature pair with a pinned
    envelope. The crest travels from the fixed guide towards the payload."""
    n,steps=LINE_SIDES,LINE_SPANS
    b=Batch()
    short=base.free_length(FIRST)
    long=base.free_length(LAST)
    b.lathe(O,-W,[(short*i/steps,HALF_D) for i in range(steps+1)],'Aramid',n,False,X)
    me=b.mesh('Jacket')
    uv=me.uv_layers.new(name=tag('Laid length'))
    for i,poly in enumerate(me.polygons):
        u=(i%n)/n; v=1-(i//n)/steps
        for k,offset in zip(poly.loop_indices,[(0,0),(1,0),(1,-1),(0,-1)]):
            uv.data[k].uv=(u+offset[0]/n,v+offset[1]/steps)
    ob=part('Free braid',me)
    ob.location=base.EXIT
    ob.shape_key_add(name=tag('Short'))
    keys=ob.data.shape_keys
    keys.name=tag('Bow')
    for k,name in enumerate(['Length','Cosine','Sine']):
        key=ob.shape_key_add(name=tag(name),from_mix=False)
        key.slider_min=-1
        for i,pt in enumerate(key.data):
            u=(i//n)/steps
            if k==0:
                pt.co.y=long*u
            else:
                pt.co+=bow_mode(u,k-1)
        for f in ([FIRST,LAST] if k==0 else frames(4)):
            # Use paid length as a clock for the running bow. No gravity in
            # the hanging line. Length itself stays linear through every cut.
            if not k:
                key.value=(base.free_length(f)-short)/(long-short)
            else:
                key.value=travelling_bow(f)[k-1]
            key.keyframe_insert('value',frame=f)
    timed(keys,'Deployment')
    for fc in keys.animation_data.action.fcurves:
        if 'Length' in fc.data_path:
            for kp in fc.keyframe_points: kp.interpolation='LINEAR'

def build():
    global COL,BODY,RNG
    M.clear()
    RNG=Random(SEED)
    COL=bpy.data.collections.new('PROBE')
    bpy.context.scene.collection.children.link(COL)
    BODY=make_bus()
    finishes()
    skins()
    termination()
    instruments()
    shade()
    launch_shoes()
    booms()
    free_line()
    bands()
