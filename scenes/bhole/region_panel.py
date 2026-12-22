"""Sounding • Tern's two local instrument stations and hatch-mounted correlator.
Coordinates in this file are millimetres in a panel basis (right, up, out).
Meshes are in metres. The unit vector called s points toward the window
in panel coordinates, +1 on the reel side, -1 on the phase side.

The camera sees roughly x=15..195 on port01 and x=-195..15 on port02.
The display laminate starts at d=16. Graphics live between 16.05 and
16.4, under a common optical coat at 17.32. The selector legends and
decimal wheels switch behind the opaque backplane without using drivers.
All animation goes into F-curves or keyed absolute shape sequences.
S4 uses the hatch display. Only S5 sees the fronts of the other two.
"""
import math, random
from math import sin, cos, pi, exp, radians
import bpy
from mathutils import Vector, Matrix
import base, craft

SEED = 19179
LOCK = 103
FRONT_D = 16.0
# Counts and layouts. Heights on the vertical bezel are fractions of
# the spacing of the upper and lower bosses, mirrored on the two sides.
BEZEL_BOSSES = (-1,0,1)
SPREADER_FINS = 12
BELLOWS_FOLDS = 4
SAMPLE_HISTORY = 8
TALLY_TEXT = (('IN','OUT','ARM'), ('XY','REF','LCK'))
PANEL_YAW_TRIM = (.9,1.)
RAIL_STATION = .77
SPILL_WATTS = .35
FRONT_FRAMES = base.FRAMES['S5']
BASELINE_M = (Vector(base.HEAD_B)-Vector(base.HEAD_A)).length
KEY_LABELS = [('TRM','SET','HLD','A','B','C'), ('RST','FIT','REF','A','B','C')]
POWER_AND_DATA = ('120 V','BUS')
SAMPLE_STEP = 3
P = 'PANEL_'
M = {}

def surface(name, rgb, metal=0., rough=.4, emit=0., vary=False):
    m = bpy.data.materials.new(P+('EMIT_' if emit else '')+name)
    m.use_nodes = True
    p = craft.principled(m)
    if name in ('minor','telemetry','value','quiet','watch','peak','stuck','ruling',
                'lock','trace','ochre','silver','cyan','copper'):
        nt=m.node_tree
        nt.nodes.remove(p)
        phosphor=nt.nodes.new('ShaderNodeEmission')
        phosphor.inputs['Color'].default_value=(*rgb,1)
        phosphor.inputs['Strength'].default_value=emit
        nt.links.new(phosphor.outputs[0],nt.nodes.get('Material Output').inputs[0])
        m.cycles.emission_sampling='NONE'
        M[name]=m
        return m
    p.inputs['Base Color'].default_value = (*rgb,1.) if not emit else (.005,.007,.008,1)
    p.inputs['Metallic'].default_value = metal
    p.inputs['Roughness'].default_value = rough
    if emit:
        p.inputs['Emission Color'].default_value = (*rgb,1.)
        p.inputs['Emission Strength'].default_value = emit
        p.inputs['Specular IOR Level'].default_value = .08
        m.cycles.emission_sampling = 'NONE'
    elif vary:
        craft.vary(m, hue=.008, value=.10, rough=.083, scale=15.,seed=.07*len(M))
    M[name] = m
    return m

def palette():
    M.clear()
    surface('gun',(.087,.092,.102),.34,.41,vary=True)
    surface('jacket',(.043,.046,.055),.12,.48,vary=True)
    surface('pad',(.022,.026,.03),.01,.57,vary=True)
    surface('trim',(.22,.245,.257),.65,.34,vary=True)
    surface('nickel',(.53,.504,.446),.78,.265,vary=True)
    surface('zinc',(.418,.387,.326),.52,.42,vary=True)
    surface('ink',(.009,.011,.013),.05,.6)
    surface('label',(.684,.662,.558),.02,.42,vary=True)
    surface('aged',(.29,.282,.244),.02,.44,vary=True)
    surface('blue',(.031,.113,.265),.22,.3,vary=True)
    surface('brass',(.49,.296,.102),.65,.29,vary=True)
    surface('tape',(.476,.196,.039),0,.39,vary=True)
    surface('guard',(.43,.415,.395),.86,.236,vary=True)
    surface('grip',(.061,.082,.113),.08,.51,vary=True)
    surface('sensor',(.012,.026,.036),.26,.146)
    surface('ceramic',(.514,.494,.432),.21,.48,vary=True)
    surface('cloth',(.35,.277,.169),.01,.67,vary=True)
    surface('rule',(.223,.148,.061),.0,.66)
    surface('pulp',(.448,.292,.12),0,.75,vary=True)
    surface('indigo',(.023,.016,.038),.01,.44)
    surface('paper',(.365,.222,.058),0,.66,vary=True)
    surface('charcoal',(.024,.024,.027),.1,.29,vary=True)
    surface('rubber',(.099,.104,.112),.04,.42,vary=True)
    surface('lcd',(.047,.096,.113),rough=.32,emit=.104)
    surface('field',(.069,.136,.147),emit=.118)
    surface('hatch',(.06,.10,.115),emit=.067)
    surface('ruling',(.23,.39,.42),emit=.15)
    surface('minor',(.40,.64,.59),emit=.24)
    surface('script',(.53,.79,.71),emit=.40)
    surface('silver',(.694,.821,.76),emit=.686)
    surface('trace',(.366,.861,.692),emit=1.27)
    surface('ochre',(.99,.625,.237),emit=.94)
    surface('peak',(.984,.856,.508),emit=1.57)
    surface('lock',(.35,.99,.49),emit=1.50)
    surface('glasskey',(.058,.67,.175),rough=.23,emit=.69)
    surface('lamp',(.085,.856,.246),rough=.18,emit=2.32)

    surface('stain',(.143,.136,.113),.035,.49,vary=True)
    surface('worn',(.282,.263,.246),.02,.4,vary=True)
    surface('graphite',(.113,.108,.091),.08,.38)
    surface('print',(.042,.043,.045),.06,.31)
    surface('cyan',(.25,.67,.72),emit=.48)
    surface('copper',(.66,.394,.181),emit=.49)
    surface('dimkey',(.031,.142,.063),emit=.78)
    surface('warmglow',(.376,.628,.287),emit=.87)
    surface('keyedge',(.038,.16,.082),emit=.87)
    # Milky diffusers over the bright LED dies leave a small clear pilot slit.
    surface('lit_pad',(.109,.677,.233),rough=.26,emit=1.37)
    surface('smoke',(.029,.097,.047),rough=.39,emit=.62)
    surface('tally_paint',(.009,.012,.014),rough=.5)
    surface('seal',(.058,.072,.075),.23,.295)
    surface('telemetry',(.342,.561,.543),emit=.177)
    surface('value',(.4,.609,.571),emit=.293)
    surface('watch',(.783,.494,.222),emit=.40)
    surface('quiet',(.146,.262,.289),emit=.143)
    surface('lint',(.325,.301,.26),rough=.63)
    surface('stuck',(.551,.819,.582),emit=.64)
    surface('primed',(.135,.132,.123),.45,.46)
    surface('thumb',(.097,.101,.106),.34,.308)
    surface('replace',(.164,.16,.144),.085,.48)
    surface('bleached',(.18,.163,.137),.06,.53)
    surface('oldbulb',(.42,.502,.22),rough=.31,emit=.804)
    surface('diode',(.295,.714,.318),rough=.22,emit=.96)
    surface('torque',(.627,.214,.094),.04,.43)
    surface('alum',(.514,.508,.465),.89,.191)
    contact_print()
    finish_grain()
    polarizer()
    polarizer(True)
    polarizer(front=True)
    for m in ('lcd','field','hatch'):
        pigment(M[m])

def finish_grain():
    """Microtexture of powder coat, rolled metal and porous rubber, in metres."""
    for idx,(name,freq,h,aspect) in enumerate([
        ('gun', 1180., .000083, 1.),
        ('rubber', 1500., .000093, 1.),
        ('grip', 1380., .000133, 1.),
        ('guard', 760., .000044, .41),
        ('trim', 1150., .000066, .19),
        ('zinc', 865., .000072, .32),
        ('cloth', 1530., .000103, 1.),
        ('paper', 910., .000077, .84),
    ]):
        m=M[name]
        p=craft.principled(m)
        tree=m.node_tree
        uv=tree.nodes.new('ShaderNodeTexCoord').outputs['Object']
        if aspect!=1.:
            stretch=tree.nodes.new('ShaderNodeVectorMath')
            stretch.operation='MULTIPLY'
            tree.links.new(uv,stretch.inputs[0])
            stretch.inputs[1].default_value=(aspect,1,1)
            uv=stretch.outputs[0]
        a=craft._noise(tree,freq,2.,.16*idx,uv).outputs['Fac']
        bump=tree.nodes.new('ShaderNodeBump')
        bump.inputs['Distance'].default_value=h
        bump.inputs['Strength'].default_value=.52
        tree.links.new(a,bump.inputs['Height'])
        tree.links.new(bump.outputs[0],p.inputs['Normal'])
    for name in ['lamp','dimkey','warmglow','glasskey','lit_pad']:
        m=M[name]
        tree=m.node_tree
        power=craft.principled(m).inputs['Emission Strength']
        glow=craft._noise(tree,354.,1.4,.49).outputs['Fac']
        scale=craft._math(tree,'ADD',.842,craft._math(tree,'MULTIPLY',glow,.316))
        tree.links.new(craft._math(tree,'MULTIPLY',scale,power.default_value),power)

def contact_print():
    # A partial transfer, with the ridges of the pad broken up by a wipe.
    # Vector attributes are in mm, with z storing contact pressure. The film
    # is confined to ten tiny patches, clear of the working graphics.
    mat=bpy.data.materials.new(P+'oil')
    mat.use_nodes=True
    M['oil']=mat
    nt=mat.node_tree
    bs=craft.principled(mat)
    bs.inputs['Roughness'].default_value=.318
    bs.inputs['Base Color'].default_value=(.179,.161,.141,1)
    def op(*args):return craft._math(nt,*args)
    attr=nt.nodes.new('ShaderNodeAttribute')
    attr.attribute_name=P+'contact'
    xyz=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(attr.outputs['Vector'],xyz.inputs[0])
    x,y,z=xyz.outputs
    rr=op('ADD',op('MULTIPLY',x,x),op('MULTIPLY',y,y))
    warp=craft._noise(nt,.147,2.,.15,attr.outputs['Vector']).outputs['Fac']
    ring=op('ADD',op('SQRT',rr),op('MULTIPLY',warp,1.74))
    ridges=op('ADD',.68,op('MULTIPLY',.315,op('SINE',op('MULTIPLY',ring,9.85))))
    dirty=craft._noise(nt,246.,3.,1.58).outputs['Fac']
    mix=op('ADD',op('MULTIPLY',dirty,1.4),warp)
    broken=op('SUBTRACT',mix,.80,True)
    amount=op('MULTIPLY',op('MULTIPLY',broken,ridges),z)
    blend=nt.nodes.new('ShaderNodeMixShader')
    clear=nt.nodes.new('ShaderNodeBsdfTransparent')
    nt.links.new(amount,blend.inputs[0])
    nt.links.new(clear.outputs[0],blend.inputs[1])
    nt.links.new(bs.outputs[0],blend.inputs[2])
    nt.links.new(blend.outputs[0],nt.nodes.get('Material Output').inputs[0])

def transfers(pl,s):
    # Four pressure remnants, one dragged edge. Contact is strongest close
    # to the switches and the lower optical seal.
    g=Parts(pl,'thumbprints')
    masks=[]
    coords=([(173,-104,9,13,-26,.23),(157,-93,7,11,-22,.105),
             (68,-104,13,9,39,.141),(185,9,8,16,3,.13),(95,97,9,13,54,.053)]
            if s>0 else
            [(-175,-96,10,9,51,.085),(-182,-70,6,13,31,.091),
             (-128,-105,9,12,2,.079),(-179,29,9,13,32,.091),(-83,93,11,9,16,.065)])
    for j,(x,y,rx,ry,tilt,pressure) in enumerate(coords):
        a=radians(tilt)
        for row in range(13):
            for col in range(13):
                u,v=(col-6)/6,(row-6)/6
                f=max(0,1-u*u-v*v)
                xx=u*rx*(.91+.09*v)
                yy=v*ry
                ix,iy=x+xx*cos(a)-yy*sin(a),y+yy*cos(a)+xx*sin(a)
                k=g.verts([(ix,iy,17.346+j*.006)])
                masks.append((xx+sin(j*3)*3+.019*yy*yy,yy*.76+4*cos(j*5),pressure*f**.76))
                if row and col:g.face((k-14,k-13,k,k-1),'oil')
    o=g.finish()
    o.visible_shadow=False
    o.visible_diffuse=False
    a=o.data.attributes.new(P+'contact', 'FLOAT_VECTOR','POINT')
    a.data.foreach_set('vector',[c for xyz in masks for c in xyz])

def finger_marks(g,s):
    """Tiny catches in the scratch protector along its seating edge.
    The signal area stays clear. Marks track the thumb and the lens cloth."""
    r=random.Random(SEED+71*s)
    for i,(x,y) in enumerate([(s*162,-112),(s*110,-112),(s*191,-79),(s*187,68)]):
        for j in range(6 if i%2==0 else 4):
            a=r.uniform(-.8,.68)+1.46*(i>=2)
            length=r.uniform(.38,4.28)
            u=x+r.uniform(-4,4)
            v=y+r.uniform(-3.1,3.1)
            scuff(g,u,v,17.41+j*.001,s*length*cos(a),length*sin(a),r.uniform(.105,.26),'graphite')
    for i in range(72):
        # Trapped grit at the lower seal, small enough to resolve only very close.
        u=s*r.uniform(30,188)
        v=-116+r.expovariate(.39)
        g.sheet('aged' if i%4==0 else 'graphite',circle(u,v,r.uniform(.064,.23),5),17.39)
    transfers(g.plane,s)
    # Short pale fibres and pinpricks picked up by the cleaning cloth.
    for j in range(43):
        u=s*r.uniform(25,191)
        v=r.uniform(-114,112)
        if j<18:v=r.uniform(-114,-93)
        elif j<30:u=s*r.uniform(173,192)
        radius=r.uniform(.076,.288)
        d=17.416+.0008*j
        if j in (4,9,17,23,37):
            slope=r.uniform(0,5)
            span=r.uniform(1.2,2.94)
            g.line('lint',[(u+span*t*.25*cos(slope+.082*t),v+span*t*.25*sin(slope+.086*t)) for t in range(5)],d,.173)
        else:
            g.sheet('lint' if j%5 else 'aged',circle(u,v,radius,5),d)
    for i,(u,v) in enumerate(((s*143,18),(s*88,-65))):
        g.sheet('stuck' if i==0 else 'ink',rounded(u,v,.46,.46,.052,1),16.423)
    for j in range(3):
        u=s*(190.1-1.76*j)
        v=-103.6+1.44*j
        g.line('print',[(u-s*t,v+.24*t-.007*t*t) for t in range(12-j*2)],17.391+j*.003,.18)

def lenscap(g,x,y):
    """Softly crowned smoked plastic over each luminous switch."""
    seq=[(13.65,14.86,1.87,27.43),(13.61,14.72,1.85,28.77),
         (13.26,14.27,1.78,29.25),(12.57,13.48,1.61,29.56),
         (11.26,12.46,1.46,29.67),(7.4,8.31,.98,29.87)]
    for j,(w,h,r,d) in enumerate(seq):
        p=rounded(x,y,w,h,r,4)
        k=g.verts([(a,b,d) for a,b in p])
        if j:g.bridge('cap',k-len(p),k,len(p),True)
    g.face(range(k,k+len(p)),'cap')

def index_tape(g,x,y):
    # Installed focus stop, its two edges burnished to the bevel.
    g.plate('brass',x+7.1,y+9.25,4.1,5.6,26.6,4,.6,.4)
    # Tape stretched over the captive pin, across the reveal and onto the
    # screen flange. The pen line swells at the lower of the two torn ends.
    for j,(px,py,d) in enumerate([(5,7.45,26.69),(6.4,9.36,26.82),
            (7.7,11.45,26.79),(8.41,12.63,26.43),(9.26,13.46,24.45),
            (10.,14.52,22.94),(10.95,15.98,22.91),(12,17.79,23.14),
            (12.84,19.22,23.1),(13.72,20.68,23.17)]):
        for k in range(13):
            q=(k-6)*.76
            t=rng.uniform(-.79,.67) if j in (0,9) else 0
            wrinkle=.46*exp(-.52*(k-.46*j-1)**2)+.061*sin(k+.3*j)
            drape=.22*max(0,3-k)*(1-min(1,j/3))
            i=g.verts([(x+px+q+t*.55+.16*sin(.7*j),y+py-.47*q+t,d+.09+wrinkle-drape)])
            if k and j:
                ink=k==6 or (k==7 and j<4)
                g.face((i-14,i-13,i,i-1),'ink' if ink else ('cloth' if k==1 else 'tape'),True)
    g.disk('zinc',x+7.54,y+10.27,1.65,27.61,1.01,.19,20)
    g.line('ink',[(x+6.7,y+9.54),(x+8.37,y+11)],27.68,.48)

def pigment(m):
    # Light falls away at the edges of the light-guide. All three screens share
    # local axes and near-identical glass dimensions.
    nt=m.node_tree
    p=craft.principled(m)
    uv=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    v=nt.nodes.new('ShaderNodeVectorMath')
    v.operation='MULTIPLY'
    nt.links.new(uv,v.inputs[0])
    v.inputs[1].default_value=(4.85,8.48,0.)
    l=nt.nodes.new('ShaderNodeVectorMath')
    l.operation='LENGTH'
    nt.links.new(v.outputs[0],l.inputs[0])
    x=l.outputs['Value']
    strength=p.inputs['Emission Strength']
    base=strength.default_value
    # Soft variation in black level along the light guide.
    cloud=craft._noise(nt,9.,3.,3.1,uv).outputs['Fac']
    spot=craft._math(nt,'MULTIPLY',x,x)
    energy=craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',cloud,.57),.99)
    energy=craft._math(nt,'SUBTRACT',energy,craft._math(nt,'MULTIPLY',spot,.29))
    if m==M['lcd']:
        # Light leakage along the bottom edge of the light guide.
        split=nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(uv,split.inputs[0])
        gap=craft._math(nt,'ADD',split.outputs['Y'],.1175)
        edge=craft._math(nt,'EXPONENT',craft._math(nt,'MULTIPLY',gap,-151.))
        energy=craft._math(nt,'ADD',energy,craft._math(nt,'MULTIPLY',edge,.096))
    nt.links.new(craft._math(nt,'MULTIPLY',energy,base),strength)

def polarizer(key=False, front=False):
    # The real highlights go over the symbols too. Thin AR coat over the pixel plane.
    name='cap' if key else ('antireflex' if front else 'cover')
    m=bpy.data.materials.new(P+name)
    M[name]=m
    m.use_nodes=True
    nt=m.node_tree
    nt.nodes.remove(craft.principled(m))
    a=nt.nodes.new('ShaderNodeBsdfTransparent')
    a.inputs[0].default_value=(.949,.969,.967,1)
    b=nt.nodes.new('ShaderNodeBsdfAnisotropic')
    b.inputs['Color'].default_value=(.0051,.0063,.0063,1.) if key else (.0054,.0062,.0073,1.)
    wiped=craft._noise(nt,43.,2.5,1.13).outputs['Fac']
    gloss=craft._math(nt,'ADD',.034,craft._math(nt,'MULTIPLY',wiped,.25))
    if front:
        # A cloth leaves overlapping, slightly curved drag marks. A small
        # amount of skin oil catches the reading lamp at grazing incidence.
        def mathnode(*args): return craft._math(nt,*args)
        uv=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
        v=nt.nodes.new('ShaderNodeVectorMath')
        v.operation='ADD'
        nt.links.new(uv,v.inputs[0])
        v.inputs[1].default_value=(.081,-.356,0)
        l=nt.nodes.new('ShaderNodeVectorMath')
        l.operation='LENGTH'
        nt.links.new(v.outputs[0],l.inputs[0])
        band=mathnode('ADD',l.outputs['Value'],mathnode('MULTIPLY',wiped,.0021))
        streak=craft._noise(nt,313.,1.,0.,band).outputs['Fac']
        mixed=mathnode('ADD',mathnode('MULTIPLY',streak,.65),mathnode('MULTIPLY',wiped,1.42))
        gloss=mathnode('MAXIMUM',.071,mathnode('SUBTRACT',mathnode('MULTIPLY',mixed,.292),.121))
        b.inputs['Color'].default_value=(.0032,.0038,.0049,1.)
        # The high-contrast strip in the payout reflection crosses the time
        # scale. Use the lower return of an anti-reflective front laminate.
        # Subpixel mask in the laminate, over symbols and backlight alike.
        # Pitch falls below the camera sampling limit. A weak row component
        # at the driver bank spacing keeps the return from aliasing.
        xy=nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(uv,xy.inputs[0])
        x,y=xy.outputs[:2]
        def row(q,pitch):
            return mathnode('COSINE',mathnode('MULTIPLY',q,2*pi/pitch))
        dots=mathnode('ADD',row(x,.00015),row(y,.00015))
        level=mathnode('ADD',.915,mathnode('MULTIPLY',dots,.025))
        level=mathnode('ADD',level,mathnode('MULTIPLY',row(y,.0012),.034))
        tint=nt.nodes.new('ShaderNodeVectorMath')
        tint.operation='SCALE'
        tint.inputs[0].default_value=(.977,.996,1.)
        nt.links.new(level,tint.inputs['Scale'])
        nt.links.new(tint.outputs[0],a.inputs[0])
    if key:
        b.inputs['Color'].default_value=(.023,.027,.025,1.)
        gloss=craft._math(nt,'MULTIPLY',gloss,.61)
    nt.links.new(gloss,b.inputs['Roughness'])
    add=nt.nodes.new('ShaderNodeAddShader')
    nt.links.new(a.outputs[0],add.inputs[0])
    nt.links.new(b.outputs[0],add.inputs[1])
    nt.links.new(add.outputs[0],nt.nodes.get('Material Output').inputs[0])


class Plane:
    """Panel to survey vessel."""
    def __init__(self,origin,deg,name):
        a=radians(deg)
        self.angle=deg
        self.o=Vector(origin)
        self.R=Matrix(((cos(a),0,sin(a)),(sin(a),0,-cos(a)),(0,1,0)))
        self.name=name
    def world(self,p):
        return self.o+self.R @ (Vector(p)*.001)
    def local(self,p):
        return self.R.transposed() @ ((Vector(p)-self.o)*1000.)

def circle(x,y,r,n=24,start=0):
    return [(x+r*cos(a), y+r*sin(a)) for a in (start+i*2*pi/n for i in range(n))]

def rounded(x,y,w,h,r,n=4):
    r=max(.001,min(r,w*.4999,h*.4999))
    loop=[]
    for j,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        for i in range(n+1):
            a=(j+i/n)*pi*.5
            loop.append((x+sx*(w*.5-r)+r*cos(a),y+sy*(h*.5-r)+r*sin(a)))
    return loop

class Parts:
    """Accumulate a related group of solids into one indexed mesh."""
    def __init__(self,plane,name):
        self.plane=plane
        self.name=P+plane.name+'_'+name
        self.v=[]; self.f=[]; self.mi=[]; self.sm=[]; self.slots={}
    def verts(self,seq):
        i=len(self.v)
        self.v.extend(seq)
        return i
    def face(self,f,m,smooth=False):
        self.f.append(tuple(f))
        self.mi.append(self.slots.setdefault(m,len(self.slots)))
        self.sm.append(smooth)
    def sheet(self,m,pts,d):
        i=self.verts([(x,y,d) for x,y in pts])
        self.face(range(i,len(self.v)),m)
    def bridge(self,m,i,j,n,smooth=False):
        for k in range(n):
            u=(k+1)%n
            self.face((i+k,i+u,j+u,j+k),m,smooth)
    def loft(self,m,rows,close=False,smooth=True):
        """Outside wall from back to front, optional return via inside wall."""
        first=len(self.v)
        for j,(loop,d) in enumerate(rows):
            n=len(loop)
            i=self.verts([(x,y,d) for x,y in loop])
            if j: self.bridge(m,i-n,i,n,smooth and abs(d-prev)>.0001)
            prev=d
        if close:self.bridge(m,i,first,n)
        else:
            self.face(reversed(range(first,first+n)),m)
            self.face(range(i,i+n),m)
    def plate(self,m,x,y,w,h,d,t,r=1,b=.4,n=3):
        b=min(b,t*.45,r*.9)
        def loop(a): return rounded(x,y,w-2*a,h-2*a,r-a,n)
        if b<=0:
            self.loft(m,[(loop(0),d-t),(loop(0),d)])
        else:
            self.loft(m,[(loop(b),d-t),(loop(0),d-t+b),(loop(0),d-b),(loop(.3*b),d-.30*b),(loop(b),d)])
    def disk(self,m,x,y,r,d,t,b=.2,n=20,turn=0):
        b=min(b,t*.4,r*.4)
        def edge(a):return circle(x,y,r-a,n,turn)
        rows=[(edge(0),d-t)]
        if b: rows.append((edge(0),d-b))
        self.loft(m,rows+[(edge(b),d)],smooth=n>9)
    def frame(self,m,x,y,w,h,r,wi,hi,ri,d,t,b=1.,n=5):
        oc=lambda a:rounded(x,y,w-a*2,h-a*2,r-a,n)
        ic=lambda a:rounded(x,y,wi+a*2,hi+a*2,ri+a,n)
        self.loft(m,[(oc(0),d-t),(oc(0),d-b),(oc(b*.28),d-b*.27),(oc(b),d),
                     (ic(b),d),(ic(0),d-b),(ic(0),d-t)],True)
    def tube(self,m,path,r,n=12,loop=False):
        path=list(map(Vector,path))
        start=len(self.v)
        side=None
        for j,p in enumerate(path):
            a=path[j-1] if j or loop else p
            b=path[(j+1)%len(path)] if j+1<len(path) or loop else p
            t=((p-a).normalized()+(b-p).normalized()).normalized()
            if side is None:side=t.orthogonal().normalized()
            else:side=(side-t*side.dot(t)).normalized()
            perp=t.cross(side)
            i=self.verts([p+side*x+perp*y for x,y in circle(0,0,r,n)])
            if j:self.bridge(m,i-n,i,n,True)
        if loop:self.bridge(m,i,start,n,True)
        else:
            self.face(reversed(range(start,start+n)),m)
            self.face(range(i,i+n),m)
    def line(self,m,xy,d,w=.5):
        """Mitered flat stroke. Used for plotting under the polarizer."""
        p=list(map(Vector,xy))
        for j,v in enumerate(p):
            a=(v-p[j-1]).normalized() if j else (p[1]-v).normalized()
            b=(p[j+1]-v).normalized() if j<len(p)-1 else a
            t=(a+b).normalized()
            n=Vector((-t.y,t.x))*(.5*w/max(t.dot(a),.45))
            i=self.verts([(v.x-n.x,v.y-n.y,d),(v.x+n.x,v.y+n.y,d)])
            if j:self.face((i-2,i,i+1,i-1),m)
    def finish(self,offset=(0,0,0)):
        me=bpy.data.meshes.new(self.name)
        me.from_pydata([(.001*x,.001*y,.001*z) for x,y,z in self.v],[],self.f)
        for m in self.slots: me.materials.append(M[m])
        me.polygons.foreach_set("material_index", self.mi)
        me.polygons.foreach_set("use_smooth",self.sm)
        me.update()
        ob=bpy.data.objects.new(self.name,me)
        COL.objects.link(ob)
        ob.location=self.plane.world(offset)
        ob.rotation_euler=self.plane.R.to_euler()
        return ob

def label(pl,body,x,y,d,h,m='script',align='LEFT',rot=0,spacing=1.08):
    """A baseline-registered silkscreen or phosphor legend. Heights are caps."""
    name=P+pl.name+'_'+body.replace('/',' ')
    c=bpy.data.curves.new(name,'FONT')
    c.body=body
    c.align_x=align
    c.align_y='CENTER'
    c.size=h*.001/.69
    c.space_character=spacing
    c.resolution_u=9 if h>6 else 5
    c.materials.append(M[m])
    o=bpy.data.objects.new(name,c)
    COL.objects.link(o)
    o.location=pl.world((x,y,d))
    o.rotation_euler=(pl.R @ Matrix.Rotation(radians(rot),3,'Z')).to_euler()
    return o

def interpolate(block,mode='LINEAR'):
    a=block.animation_data.action
    a.name=P+block.name.removeprefix(P)+'_timing'
    for fc in a.fcurves:
        for k in fc.keyframe_points:k.interpolation=mode

def path_object(pl,o,positions,mode='LINEAR'):
    for f,p in positions:
        o.location=pl.world(p)
        o.keyframe_insert('location',frame=f)
    interpolate(o,mode)
    return o

def scuff(g,x,y,d,u,v,w=.44,mat='zinc'):
    """Feather a scratch and expose a narrow, irregular stripe of metal."""
    s=Vector((u,v))
    n=Vector((-v,u)).normalized()
    p=Vector((x,y))
    for j in range(9):
        center=p+s*j/8+n*rng.uniform(-.14,.14)
        half=n*(w*.5)*rng.uniform(.6,1.4)*(.06+sin(j*pi/8))
        k=g.verts([(a.x,a.y,d) for a in [center-half,center+half]])
        if j:g.face((k-2,k,k+1,k-1),mat)

def strip_guard(g,sx,sy,w,h,material='rubber'):
    """Overmoulded L at the exposed upper corners. Layered skin, open driver access."""
    x=w/2+7
    y=h/2+7
    pts=[(x-36,y+10),(x-16,y+10),(x,y+10)]
    for k in range(1,13):
        a=(12-k)*pi/24
        pts.append((x+10*cos(a),y+10*sin(a)))
    pts.extend([(x+10,y-12),(x+10,y-21)])
    # A closed chamfered grip profile wraps the rim onto both sides.
    prof=[(-2.35,-24.6),(2.1,-24.6),(4.4,-22.5),(4.98,-18),
          (4.98,21.5),(4.31,24.27),(2.57,25.5),(-1.86,25.5),(-2.94,24.6),(-2.94,22.4),(-1.43,-22.3)]
    if sx*sy<0:prof.reverse()
    for j,(a,b) in enumerate(pts):
        tx=min(max(a-x,0),10)*.1
        ty=min(max(b-y,0),10)*.1
        k=g.verts([(sx*(a+tx*u),sy*(b+ty*u),d) for u,d in prof])
        if j:g.bridge(material,k-len(prof),k,len(prof),True)
        else:g.face(reversed(range(k,k+len(prof))),material)
    g.face(range(k,k+len(prof)),material)
    for j in range(3):
        x0=sx*(x-32+3*j)
        g.line('pad',[(x0,sy*(y+8.5)),(x0+.26,sy*(y+12.2))],25.62,.73)
    scuff(g,sx*(x-9),sy*(y+9.3),25.605,sx*6,.47,.44,'aged')

def flakes(g,x,y,theta,count,seed,d=23.08):
    """Jagged lacquer loss and tapering cuts in the exposed primer."""
    r=random.Random(seed)
    u=Vector((cos(theta),sin(theta)))
    v=Vector((-u.y,u.x))
    for j in range(count):
        loc=Vector((x,y))+u*r.uniform(-4.8,5.9)+v*r.uniform(-1.39,1.18)
        spread=r.uniform(.51,2.76)
        wid=r.uniform(.22,1.04)
        broken=[]
        for k in range(11):
            a=2*pi*k/11
            broken.append((u*spread*cos(a)+v*wid*sin(a))*r.uniform(.46,1.17))
        for i,m in enumerate(['primed','zinc' if j%2 else 'alum']):
            g.sheet(m,[loc+p*(1.07-.34*i) for p in broken],d+.005*j+.003*i)
        if j%2==0:
            p=loc+u*.66
            q=u*r.uniform(2,9)+v*r.uniform(-1.49,1.52)
            scuff(g,*p,d+.039+j*.003,*q,r.uniform(.129,.48),'trim')

def lip_wear(pl,s):
    g=Parts(pl,'flaked_lacquer')
    for i,(a,b,t) in enumerate([(163,-121.62,.07),(210,-54,1.68),(63,-134,.032),
             (200,18,1.63),(181,121.71,-.09),(s*8+125,-121,.01)]):
        if i==3 and s<0:b+=2
        flakes(g,s*(a if i!=3 else 201.3),b+1.67*sin(s*2*i+3),s*t,5 if i in (0,1) else 3,SEED+88*i+s)
    # Scribe mark and brittle witness paint over the bottom fastener.
    x,y=s*206,-124.5
    for j in range(6):
        p=1.32+j*.116+s*.94
        a=3.3+.44*sin(2*j)
        g.line('zinc',[(x+(a+.9)*cos(p),y+(a+.9)*sin(p)),
                       (x+(a+2.7)*cos(p+.12),y+(a+2.7)*sin(p+.12))],23.14+j*.004,.24)
    if s==1:
        g.line('torque',[(x-5.6,y-1.24),(x-4.4,y-.93),(x-3.69,y-.99)],23.203,1.23)
        g.line('torque',[(x-3.47,y-.94),(x-2.48,y-.67)],23.57,1.38)
    # Rubbed rim where the finger finds the quick adjustment, fanning
    # off into light scratches. Keep a partial groove at the edge.
    x,y=(149,-146.2) if s>0 else (-205,-57)
    r=random.Random(490+s)
    for k in range(19):
        t=r.uniform(-6,5)
        if s>0:
            scuff(g,x+t*.34,y+t*.68,23.065+.003*k,7.1+r.uniform(-3,6),t*.41,.53,'thumb' if k%3 else 'primed')
        else:
            scuff(g,x+t*.83,y,23.065+.003*k,t*.25,-r.uniform(8.,21.),.96,'thumb' if k%3 else 'primed')
    g.finish()

def front_trim(pl,g,w,h,s):
    for sx in [-1,1]:
        strip_guard(g,sx,1,w,h,'grip' if sx==s else 'jacket')
        for sy in (-1,1):
            # Tiny deck seam crossing the die-cast bezel, a witness of the separate side bars.
            x=sx*(w/2+10.9)
            y=sy*(h/2-25)
            g.line('pad',[(x-5.26,y),(x+5.26,y)],23.04,.37)
            g.line('trim',[(x-5.26,y+.39),(x+5.26,y+.39)],23.05,.19)
        g.plate('jacket',sx*205.43,52,10.79,39.9,23.54,.78,1.48,.29)
        g.frame('aged',sx*205.43,52,9.51,38.52,1.,8.91,37.93,.72,23.59,.16,.04,3)
        text='01    REEL' if s==1 else '02    PAIR'
        label(pl,text,sx*205.43,52,23.68,3.92,'label','CENTER',90*sx)
    # Repairs to paint and localized scrapes, concentrated next to the hand controls.
    for side in [-1,1]:
        for j in range(8):
            x=s*rng.uniform(41,175)
            y=side*(h/2+4.97+rng.uniform(-.14,.92))
            scuff(g,x,y,23.09,s*rng.uniform(1.4,9.76),rng.uniform(-.42,.54),rng.uniform(.19,.65))
    for x,y in [(s*201.6,-17),(s*202.7,75),(s*210.1,-102)]:
        for j in range(rng.randint(4,9)):
            scuff(g,x+rng.uniform(-1.6,1.2),y+rng.uniform(-2,2),23.073+j*.001,
                  rng.uniform(-.61,1.44),rng.uniform(1.5,7.75),rng.uniform(.11,.48),
                  'trim' if j%3 else 'zinc')
    # Flat ambient sensor above each gain bank.
    x=s*133
    g.plate('pad',x,127.51,38,7.6,23.31,.66,2,.21)
    for n in range(6):
        g.plate('charcoal',x+s*(-13+n*3.2),127.51,1.38,4.72,23.51,.33,.52,.11,2)
    g.disk('trim',x+s*12,127.51,2.78,23.54,.48,.12,24)
    g.disk('sensor',x+s*12,127.51,2.17,24.22,.96,.43,32)
    # Tactile location rib beside the hand pad.
    for j in range(5):
        x0=s*(79+3*j)
        g.plate('jacket',x0,-128.3,1.27,6.2,23.42,.78,.61,.32)

def radiator_case(pl,s):
    """The quiet side facing the crown, machined shallow fins and a field service lid."""
    back=Plane(pl.o,pl.angle+180,pl.name)
    g=Parts(back,'back_casting')
    g.frame('gun',0,0,409,254,11,392,237,8,24.53,2.09,.91,5)
    g.frame('zinc',0,0,404,249,9,401,246,8,24.83,.65,.27,4)
    g.plate('gun',0,27,365,144,25.6,3.51,12,1)
    g.plate('ceramic',0,27,362,141,27.7,2.59,11,1)
    for a in [-1,1]:
        for b in [-1,1]:
            fastener(g,a*171,27+b*61.8,27.7,2.83)
        fastener(g,a*171,27,27.7,2.54)
        for b in [-1,1]:
            fastener(g,a*191,b*110,23.,2.38)
    # The aluminium spreader runs out to both sides of a removable converter lid.
    for k in range(SPREADER_FINS):
        y=78-9.29*k
        x=-s*59
        g.plate('gun',x,y,199,5.44,28.1,1.5,2,.3,3)
        g.plate('zinc',x,y+.33,197,3.11,34.76,.78+6.72,1.55,.55,4)
        if k in [0,6,11]:
            scuff(g,x+56,y+.8,34.83,-17,.35,.38,'nickel')
    x=s*106
    g.plate('pad',x,26,106,114,29.5,2.4,6,.85)
    g.plate('trim',x,26,104,112,32,3.67,6,1.26,5)
    for a in (-1,1):
        for b in (-1,1):fastener(g,x+a*43,26+b*47,32.,2.73)
    # Release lever, service markings, captive serial and double row of louvres.
    g.plate('label',x,47,64,28,32.41,.52,1.71,.12)
    for txt,u,v,z in [('D1   /   P01' if s==1 else 'D2   /   A-B',-24,52,5.34),('120 V   DC',-24,41,3.81)]:
        label(back,txt,x+u,v,32.53,z,'ink')
    serial(g,x+16,41,32.67,20)
    for j in range(7):
        for u in [-1,1]:
            g.plate('pad',x+u*20,22-j*4.3,32,2.45,32.21,.62,1,.16,2)
            g.plate('zinc',x+u*20,22.85-j*4.3,31.8,1.1,33.5,1.7,.47,.29,2)
    g.plate('pad',0,-75,35,22,24.2,1.8,4,.49)
    g.plate('zinc',0,-75,33,20,27,3.3,3,.54)
    g.disk('gun',0,-75,8.9,27.6,1.7,.6)
    g.plate('nickel',0,-75,3.86,13.81,30.23,3.32,1.52,.63)
    for a in [-1,1]:
        fastener(g,a*12,-75,27,1.92)
    g.finish()


def enclosure(pl,rear=False):
    w,h=[v*1000 for v in (base.BACK_WH if rear else base.LCD_WH)]
    g=Parts(pl,'crash_frame')
    if rear:
        g.plate('gun',0,0,w+22,h+22,1,46,13,3,5)
    g.plate('trim',0,0,w+31,h+31,8,31,11,2,5)
    g.plate('pad',0,0,w+33,h+33,10,5,11,.65,5)
    g.plate('gun',0,0,w+40,h+40,15.8,6,13,1,6)
    g.plate('hatch' if rear else 'lcd',0,0,w+.8,h+.8,FRONT_D,1.5,5,.05,4)
    g.sheet('cover' if rear else 'antireflex',rounded(0,0,w+.6,h+.6,5,6),17.32)
    g.frame('pad',0,0,w+15,h+15,8,w,h,5,18,3,.65)
    g.frame('gun',0,0,w+40,h+40,13,w+5,h+5,6,23,8,2,7)
    for sx in [-1,1]:
        for k in BEZEL_BOSSES:
            fastener(g,sx*(w/2+11),k*(h/2+7),23,3.54)
    if not rear:
        sign=1 if pl.o.x<0 else -1
        # Gasket compressed between the hard cover and the recessed wall.
        g.frame('seal',0,0,w+4,h+4,6,w-.7,h-.7,5,18.41,1.35,.27,7)
        g.frame('charcoal',0,0,w+3.5,h+3.5,6,w+1.2,h+1.2,5,18.82,1.67,.45,7)
        for a in (-1,1):
            g.line('trim',[(a*195.74,-103),(a*195.74,102)],18.825,.25)
        front_trim(pl,g,w,h,sign)
        lip_wear(pl,sign)
        finger_marks(g,sign)
        radiator_case(pl,sign)
    g.finish()

def fastener(g,x,y,d,r=2.65,cavity='ink',head='nickel'):
    """Counterbore with a rolled edge and an actual six-sided driver socket."""
    angle=rng.uniform(0,pi)
    # broad recess and narrow plated ring
    g.disk('ink',x,y,r*1.32,d+.045,.24,.024,24)
    g.loft('trim',[(circle(x,y,r*1.23,24),d+.06),
                   (circle(x,y,r*1.11,24),d+.16),
                   (circle(x,y,r*1.02,24),d+.065)],True)
    g.loft(head,[(circle(x,y,r,24),d+.049),
                 (circle(x,y,r,24),d+.17),
                 (circle(x,y,r*.91,24),d+.41),
                 (circle(x,y,r*.79,24),d+.52),
                 (circle(x,y,r*.57,24),d+.52),
                 (circle(x,y,r*.44,24),d+.32)],True)
    g.disk(cavity,x,y,r*.59,d+.351,.24,0,24)
    g.disk('ink',x,y,r*.496,d+.419,.08,0,6,angle)

def selector(pl,g,x,y,s):
    # Edge-coined gain drum, at an angle so the witness mark meets the stop.
    size=1 if s>0 else .77
    d=23
    g.disk('trim',x,y,12*size,d+.63,1.3,.34,44)
    g.disk('ink',x,y,10.77*size,d+.91,.7,.21,44)
    g.disk('pad',x,y,8.43*size,d+3.1,2.83,.33,42)
    g.disk('nickel',x,y,8.96*size,d+4.25,1.88,.32,48)
    g.disk('charcoal',x,y,8.89*size,d+13.6,9.9,.48,48)
    g.disk('jacket',x,y,7.92*size,d+14.45,1.48,.54,48)
    for j in range(28):
        a=j*pi/14
        u,v=x+8.83*size*cos(a),y+8.83*size*sin(a)
        g.tube('rubber',[(u,v,d+4.68),(u,v,d+12.96)],.38*size,6)
    # silk screened radial scale with two larger rake marks
    for j in range(15):
        a=radians(-44+19*j)
        R=11.59*size
        g.line('label' if j in (0,7,14) else 'aged',
               [(x+r*cos(a),y+r*sin(a)) for r in [R-.3*size,R-(1.24 if j%7 else 1.93)*size]],d+.72,.35 if j%7 else .60)
    a=radians(51 if s>0 else 112)
    g.line('label',[(x+r*size*cos(a),y+r*size*sin(a)) for r in (.97,7.36)],d+14.54,1.28*size)
    g.disk('charcoal',x,y,1.87*size,d+14.56,.2,.07,20)
    # Bright edges of the blasted aluminium skirt and recessed centre.
    dedent(g,x,y,8.25*size,d+14.56,'thumb',.392*size)
    dedent(g,x,y,2.04*size,d+14.65,'trim',.223*size,24)
    for i in range(9):
        a=radians(146+14*i)
        g.line('trim' if i%2 else 'zinc',[(x+r*size*cos(a),y+r*size*sin(a)) for r in [6.39,7.62]],d+14.55,.44)
    for j in range(6):
        a0=pi*(.77+j*.041)
        g.line('zinc' if j%2 else 'alum',[(x+8.12*size*cos(a0+i*.036),y+8.12*size*sin(a0+i*.036)) for i in range(3+j%4)],d+14.63+.003*j,.24)
    for i in range(7):
        a=rng.uniform(0,pi*2)
        g.line('trim' if i%3 else 'zinc',
               [(x+size*7.42*cos(a+j*.02),y+size*7.42*sin(a+j*.02)) for j in range(rng.randint(3,10))],d+14.54+i*.002,.22)
    if s>0:
        index_tape(g,x,y)
        label(pl,'FOCUS',x,-128,23.13,3.55,'label','CENTER')
    else:label(pl,'BRT',x,y+13.6,23.24,3.16,'label','CENTER')

def control_lens(pl,g,x,y,txt,k,s):
    # A clear centre in a translucent moulded cap and a rubber dust boot.
    g.plate('trim',x,y,18.35,19.8,24.22,3.3,3.12,.64,4)
    g.plate('pad',x,y,16.92,18.14,25.5,2.3,2.9,.42,4)
    g.frame('jacket',x,y,16.31,17.6,2.3,13.82,15,1.8,26,1.4,.29,3)
    cap_start=len(g.v)
    g.plate('keyedge',x,y,13.43,14.45,28.11,3.2,1.65,.91,5)
    g.plate('glasskey',x,y,12.35,13.45,28.44,1.4,1.61,.61,4)
    m=('dimkey','lit_pad','warmglow')[k] if s>0 else ('oldbulb','diode','dimkey')[k]
    g.plate(m,x,y,11.84,12.96,28.69,.63,1.48,.24,4)
    # Indicator diode wired to the same relay as the display.
    if s<0 and k==2:
        z=Parts(pl,'lock_tally')
        z.sheet('lit_pad',rounded(x,y,11.65,12.79,1.3),0)
        z.sheet('lamp',rounded(x,y+4.24,7.12,1.13,.52),.146)
        switch(pl,z.finish(),(0,0,28.78),[(1,False),(LOCK,True)])
    lenscap(g,x,y)
    legend=label(pl,txt,x,y-1.01,29.15,3.75 if len(txt)==2 else 3.84,'tally_paint','CENTER',spacing=.936)
    g.plate('smoke',x,y+4.24,8.36,1.83,28.85,.29,.7,.074)
    if k==1 or m in ('warmglow','oldbulb'):
        g.sheet('lamp' if k==1 else 'glasskey',rounded(x,y+4.24,7.12,1.13,.52),28.916)
    g.line('charcoal',[(x-4.21,y+2.29),(x+4.21,y+2.29)],28.97,.36)
    # Polished caps rubbed through at thumb height. The clear coat is still
    # continuous, and sits above both ink and exposed diffuser.
    r=random.Random(SEED+s*5+k*19)
    if k==1:
        for j in range(16):
            a=r.uniform(-5,3.1)
            b=r.gauss(-1.87,.66)
            g.line(m,[(x+a,y+b),(x+a+r.uniform(.62,2.38),y+b+r.uniform(-.38,.27))],29.18+.002*j,r.uniform(.14,.51))
    for j in range(4+(k==1)*4):
        a,b=r.uniform(-5.,2.7),r.uniform(-5.1,5)
        scuff(g,x+a,y+b,29.891+j*.002,r.uniform(.5,3.3),r.uniform(-1.49,.92),.125,'aged' if k==1 else 'thumb')
    # Set in the unsprung cap, skewed very slightly within the rubber boot.
    shift=-.54 if s<0 and k==1 else r.uniform(-.15,.062)
    turn=r.uniform(-.026,.026)
    for i in range(cap_start,len(g.v)):
        a,b,c=g.v[i]
        g.v[i]=(a-(b-y)*turn,b+(a-x)*turn,c+shift)
    legend.location=pl.world((x,y-1.01,29.15+shift))
    legend.rotation_euler=(pl.R @ Matrix.Rotation(turn,3,'Z')).to_euler()

def controls(pl,s):
    g=Parts(pl,'key_bank')
    g.plate('pad',s*31,-150,314,39,17,33,6,2)
    g.plate('gun',s*31,-153,309,28,23,8,5,1.2)
    g.frame('trim',s*31,-153,306,26,5,305,25,4.5,23.18,1,.10,4)
    for k,txt in enumerate(KEY_LABELS[int(s<0)]):
        x=s*(-85+25*k+(6 if k>=3 else 0))
        y=-153+rng.uniform(-.25,.25)
        g.plate('ink',x,y,22,18,23.42,1.1,3,.21)
        g.frame('pad',x,y,21.4,17.8,3.6,19.5,16.15,2.9,24.5,1.19,.43,4)
        button='aged' if k==2 else ('bleached' if k==5 and s>0 else 'replace' if k==4 and s<0 else 'rubber')
        g.plate(button,x,y,19.3,15.69,28.93,6.3,3,1.5,4)
        g.plate(button,x,y+.31,17.76,13.99,29.36,.98,3,.36,4)
        label(pl,txt,x,y,29.46,3.72,('print' if s>0 else 'worn') if k==5 else ('ink' if k==2 else 'label'),'CENTER')
        if k in (4,5):
            for j in range(5):
                scuff(g,x-6.2+j*1.31,y+6.27+.27*sin(4*j),29.403+j*.01,3.31,.31,.39,'worn' if j%2 else 'thumb')
        if k==5:
            for j in range(8):
                a=x+rng.uniform(-2,1.6)
                b=y+rng.uniform(-1.75,1.44)
                g.line(button,[(a,b),(a+.54,b+.16)],29.53,.28)
        if k==3:
            g.plate('aged',x,y-4.2,4,.65,29.69,.6,.31,.16,3)
    for k,text in enumerate(TALLY_TEXT[int(s<0)]):
        x=s*((95 if s>0 else 89)+21*k)
        control_lens(pl,g,x+(.14,.48,-.11)[k],-153+s*(.32,-.28,.61)[k],text,k,s)
    selector(pl,g,168 if s>0 else -205,-153 if s>0 else -88,s)
    for x in [-116,77]:fastener(g,x*s,-153,23,1.95)
    g.finish()

def spill(pl):
    # Local proxy for the light reflected from the lower half of the scope.
    name=P+'LAMP_scope_spill'
    l=bpy.data.lights.new(name,'AREA')
    l.shape='RECTANGLE'
    l.size=.247
    l.size_y=.074
    l.energy=SPILL_WATTS
    l.color=(.47,.80,.71)
    l.specular_factor=.0
    l.cycles.max_bounces=1
    o=bpy.data.objects.new(name,l)
    COL.objects.link(o)
    o.location=pl.world((-75,-51,72))
    o.visible_glossy=False
    aim=pl.R @ Vector((-.06,-.25,-1))
    o.rotation_euler=aim.to_track_quat('-Z','Y').to_euler()


def dedent(g,x,y,r,d,material='pad',b=.55,n=44):
    g.loft(material,[(circle(x,y,r,n),d-b),
                      (circle(x,y,r-.15*b,n),d-.48*b),
                      (circle(x,y,r-b,n),d),
                      (circle(x,y,r-1.47*b,n),d-.12*b),
                      (circle(x,y,r-1.95*b,n),d-.62*b)],True)

def serial(g,x,y,d,w=30):
    # Rotary transfer label, paired fine and thick bars.
    g.plate('label',x,y,w,7.6,d,.29,.54,.11)
    start=x-w*.425
    while start<x+w*.406:
        a=rng.choice([.18,.25,.36,.42,.57,.76])
        g.line('ink',[(start,y-2.69),(start,y+2.69)],d+.05,a)
        start+=a/2+rng.uniform(.33,.84)

def handle_wear(g,x,y):
    """Installation wear around the guide shoe, thumb polish on the left."""
    for u,v,start,finish in [(-66,38,-1.81,.18),(66,38,2.74,5.25),(-66,-38,.23,1.9)]:
        for j in range(4):
            radius=rng.uniform(4.49,6.45)
            a=rng.uniform(start,finish-.43)
            p=[(x+u+radius*cos(a+i*.084),y+v+radius*sin(a+i*.084)) for i in range(rng.randint(5,15))]
            g.line('zinc' if j%2 else 'gun',p,18.47+j*.006,rng.uniform(.10,.26))
    for j in range(10):
        scuff(g,x-53+rng.uniform(-1.9,.83),y+rng.uniform(-6.5,6.5),18.432+j*.006,
              rng.uniform(-1,.15),rng.uniform(1.9,10),rng.uniform(.075,.24),
              'nickel' if j%3 else 'gun')
    # Old asset strip left some adhesive either side of the new one.
    g.sheet('stain',[(x-14.65,y-39.25),(x+11.4,y-39.96),
                     (x+11.6,y-32.74),(x-14.4,y-31.94)],18.465)
    for j in range(7):
        a=x+rng.uniform(28,43)
        v=y+36+rng.uniform(0,2)
        scuff(g,a,v,18.46+.004*j,rng.uniform(2,8),rng.uniform(-2,1.7),
              rng.uniform(.08,.24),'nickel' if j%3 else 'gun')


def controller(pl):
    """The guarded two-axis control under the payout display."""
    x,y=100,-216
    g=Parts(pl,'control_housing')
    g.plate('gun',x,y,158,100,8,36,12,3,6)
    g.plate('pad',x,y,157,99,12,6,12,1,6)
    g.plate('zinc',x,y,155,98,14.3,3.8,10,1.4,6)
    g.plate('trim',x,y,153,96,18.4,5,10,1.6,6)
    g.frame('gun',x,y,152,95,9,149,92,8,18.76,1.1,.31)
    for u in [-66,66]:
        for v in [-38,38]:
            fastener(g,x+u,y+v,18.4,3.17,head='zinc' if u==66 and v<0 else 'nickel')
    handle_wear(g,x,y)
    for u in [-42,42]:
        g.plate('zinc',x+u,y,12,47,20.25,2.18,3,.71,5)
        g.plate('trim',x+u,y,10.8,46,20.61,.94,2,.35)
        for v in [-17,17]:fastener(g,x+u,y+v,20.61,1.85)
        g.disk('gun',x+u,y,5.32,22.27,2,.42,28)
        g.disk('nickel',x+u,y,4.72,24.13,2,.47,28)
        g.tube('nickel',[(x+u,y,23.4),(x+u,y,43.8),(x+u*1.31,y,60.12)],3.23,20)
    # A single bent tube, with short tarnished welds at the stays.
    hoop=rounded(x,y,110,84,15,13)
    g.tube('guard',[(a,b,60.4) for a,b in hoop],3.34,20,True)
    for u in [-55,55]:
        g.tube('nickel',[(x+u,y-4.25,60.4),(x+u,y+4.25,60.4)],3.67,22)
        for v in (-4.6,4.6):
            g.tube('zinc',[(x+u,y+v-.44,60.4),(x+u,y+v+.44,60.4)],3.56,22)
    g.plate('jacket',x+64.1,y,9,54,19.15,1.11,1.1,.32)
    label(pl,'FINE   POINT',x+64.1,y,19.23,3.55,'label','CENTER',90,spacing=1.15)
    serial(g,x+1,y-35.44,18.68,27.)
    label(pl,'42C',x+18.1,y-35.5,18.48,2.2,'ink')
    label(pl,'X  /  Y',x-65,y-5,18.5,4,'label','CENTER',90)
    # Short directional ticks cut through the lacquer.
    for j in range(4):
        a=j*pi/2
        for k in range(-2,3):
            b=a+k*.102
            g.line('aged',[(x+r*cos(b),y+r*sin(b)) for r in [28.65,31.17-abs(k)*.64]],18.51,.5)
    g.finish()
    g=Parts(pl,'bellows')
    g.disk('pad',x,y,28,19.15,1.58,.25,48)
    g.disk('nickel',x,y,27.05,20.51,1.7,.65,60)
    g.disk('gun',x,y,25.75,20.85,1.5,.57,60)
    for i in range(4):
        a=pi/4+i*pi/2
        fastener(g,x+25.86*cos(a),y+25.86*sin(a),20.85,1.44)
    rings=[]
    for i in range(BELLOWS_FOLDS):
        for j in range(7):
            t=i+j/7
            rings.append((circle(x-.24*t,y+.12*t,22.72-2.52*t-2.6*cos(t*2*pi),48),20.6+t*5.65))
    g.loft('charcoal',rings)
    g.disk('gun',x-1,y+.45,11.4,46.8,10.3,.85,44)
    g.plate('jacket',x-1,y+.45,37,35,50,6.6,6,2.25,7)
    g.plate('rubber',x-1,y+.45,36.66,34.56,57.1,8.1,6,2.14,7)
    g.frame('jacket',x-1,y+.45,33,31,4.5,31.5,29.5,3.75,57.26,.49,.21,5)
    # Shallow dished cap and the mechanical centre push. Overrun witness paint.
    cx,cy=x-1,y+.45
    for j in range(4):
        scuff(g,cx+7.2+rng.uniform(-1,1),cy-8.2+rng.uniform(-3.1,.9),57.23+j*.012,
              rng.uniform(1.6,3.2),rng.uniform(-1.5,-.4),.24,'trim')
    g.disk('charcoal',cx,cy,7.05,57.42,.64,.2,48)
    dedent(g,cx,cy,7.31,58.01,'trim')
    g.disk('zinc',cx,cy,5.88,58.54,1.35,.65,48)
    g.disk('trim',cx,cy,3.38,58.69,.32,.1,40)
    dedent(g,cx,cy,3.64,58.83,'nickel',.32)
    for k in range(10):
        a=k*.92
        g.line('aged',[(cx+cos(a)*1.86,cy+sin(a)*1.34),
                       (cx+cos(a)*2.17+.92,cy+sin(a)*1.21+.28)],58.72,.12)
    for side in (-1,1):
        for k in range(3):
            u=cx+side*(9.28+1.98*k)
            g.plate('charcoal',u,cy,.7,14.2-2*k,57.31,.43,.31,.16,2)
        g.line('aged',[(cx-1.64,cy+side*9.7),(cx,cy+side*11.56),(cx+1.64,cy+side*9.7)],57.2,.48)
    g.finish()


def umbilical(pl):
    """Short data jumper from the pointing control to the payout station.
    The twin jacket bends under the panel and returns through a strain boot.
    """
    g=Parts(pl,'service_lug')
    g.plate('jacket',-11,-189,71,52,6.8,26,6.3,1.7,5)
    g.plate('gun',-12,-190,68,48,10.1,7,5.4,1.21,5)
    g.frame('trim',-12,-190,66,46,4.8,64,44,3.9,10.38,.68,.23,4)
    for x,y in [(-40,-208),(-40,-172),(15,-172),(15,-208)]:
        fastener(g,x,y,10.1,1.92,head='zinc' if y==-172 else 'nickel')
    x,y=-26,-190
    label(pl,'TEST',x,y+15,10.22,3.,'aged','CENTER')
    label(pl,'D  2',3,y+15,10.22,3.12,'label','CENTER')
    # Rubber cap clicked onto spare socket, retained even when open.
    g.disk('trim',x,y,11.3,12.1,2.6,.42,6,.25)
    g.disk('nickel',x,y,10.1,14.1,2.16,.32,28)
    g.disk('charcoal',x,y,9.63,19.51,6.2,.75,30)
    g.disk('pad',x,y,9.93,21.39,3.32,.84,30)
    g.disk('seal',x,y,8.48,21.75,1.22,.44,28)
    for n in range(4):
        g.plate('rubber',x-6+n*3.28,y,1.24,11.3-abs(n-1.5)*1.53,22.55,1.31,.49,.26,3)
    g.plate('pad',x+8.6,y-1.2,7.1,6.2,21.48,2.38,1.42,.57)
    g.tube('pad',spline([(x+10,y-3,20),(x+12,y-15,24),(x+7.6,y-23,22),
                         (x-4,y-20,17),(x-4,y-9,13)],6),1.35,8)
    g.finish()
    g=Parts(pl,'jumper_bayonet')
    x=3.2
    # Blue replacement shell, safety witness, rolled brass ferrule.
    g.disk('jacket',x,y,11.86,11.2,1.44,.32,24)
    g.disk('nickel',x,y,11.3,14.48,3.64,.54,6,.42)
    g.disk('ink',x,y,9.87,15.26,1.47,.14,32)
    g.disk('blue',x,y,9.65,25.36,10.22,.59,38)
    for i in range(18):
        a=pi*i/9
        u,v=x+9.46*cos(a),y+9.46*sin(a)
        g.tube('blue',[(u,v,16.5),(u,v,24.2)],.55,6)
    g.disk('alum',x,y,8.66,26.72,1.79,.48,32)
    g.disk('blue',x,y,8.1,30.84,4.53,.63,32)
    dedent(g,x,y,7.72,31.16,'blue',.59,36)
    g.disk('brass',x,y,6.71,32.07,1.89,.32,28)
    g.disk('charcoal',x,y,5.9,33.1,1.58,.29,24)
    g.line('label',[(x-3.47,y+6.04),(x-5,y+8.27)],31.19,1.25)
    g.tube('label',[(x-4.78,y+8.039,21),(x-4.78,y+8.039,25)],.6,7)
    g.finish()
    g=Parts(pl,'point_harness')
    # A roomy curve about 4x the diameter of the common sleeve.
    points=spline([(3.2,y,32),(3.2,y-2,44),(1,y-14,56),(-10,y-30,58),
                   (-26,y-40,52),(-45,y-42,43),(-63,y-37,32),
                   (-79,y-21,17),(-84,y,7),(-84,-163,5)],6)
    for k in [0,1]:
        cable=[v+Vector(((k-.5)*4.57*cos(j*.048),2.15*sin(j*.056)*(2*k-1),(k-.5)*2.2*sin(j*.061)))
               for j,v in enumerate(points)]
        g.tube('grip' if k==0 else 'charcoal',cable,2.51 if k==0 else 2.64,12)
    g.tube('jacket',points[:9],5.14,14)
    for k in (1,3,5,7):
        a,b=points[k],points[k+1]
        collar(g,'pad',a,b,5.77-.041*k,.15,16)
    g.tube('jacket',points[-10:],5.21,16)
    collar(g,'trim',(-84,-175,5),(-84,-169,5),7.71,.61,6)
    collar(g,'jacket',(-84,-180,5),(-84,-174,5),6.17,.31,16)
    # Printed heatshrink sleeve, two nylon ties with different tails.
    g.tube('aged',points[21:27],5.45,14)
    for j in (22,23,25):
        a=points[j]
        v=(points[j+1]-a).normalized()
        collar(g,'ink',a,a+v*.62,5.51,.14,12)
    for j in (18,30):
        c=points[j]
        t=(points[j+1]-points[j-1]).normalized()
        m='cloth' if j==18 else 'tape'
        collar(g,m,c-t*1.44,c+t*1.44,5.24,.27,16)
        a=c+Vector((0,-4.75,1.2))
        g.tube(m,[a-t*2,a+t*2],1.79,6)
        g.tube(m,[a,a+Vector((-2.44,-.42,5.26 if j==18 else 3.))],1.14,5)
    g.finish()


def reminder(pl):
    """A piece of a yellow watch card. Coordinates u right, v DOWN the page."""
    g=Parts(pl,'shutter_reminder')
    pencil=random.Random(SEED+77)
    w,h=48,77
    def paper(u,v):
        # A pre-existing diagonal crease, then the dog ear. No gravity in here.
        df=max(0.,v-34-.23*u)
        lift=.03*v+.25*(1.-cos(v*.18))+df*.207+.05*max(0.,v-14)
        lift+=.59*sin(.113*u+.045*v)*sin(.054*v)+.31*cos(.27*u)*min(1.,v/35)
        crease=v-37+.12*u
        lift+=.51*exp(-.56*(v-34-.23*u)**2)+.24*exp(-.38*crease**2)
        lift+=min(1,max(0,v/24))*(.81*cos(u*.252+.031*v)+.91*sin(v*.149-.093*u))
        lift+=max(0.,v-54.)*.12+.178*max(0.,v-23-u*3.2)
        # Bend the last few millimetres back into the preceding crease.
        lift-=.33*max(0.,v-69+u*.18)
        fold=max(0,u+v-110)
        u-=.967*fold
        v-=.967*fold
        lift+=.31*fold
        return Vector((-206.+.995*u+.092*v,-130+.092*u-.995*v,23.63+lift))
    torn=[pencil.uniform(.25,1.19)+(pencil.uniform(.22,4.07) if 1<k<18 else 0)
          for k in range(w+1)]
    rows=[]
    for j in range(h+1):
        z=max(0.,1-((j-29.)/6.)**2)**.5
        bite=4.42*z+pencil.uniform(-.15,.26)*(1.+2.7*z)
        row=[]
        for i in range(w+1):
            u=i+bite*max(0.,1-i/8)
            v=j-torn[i]*max(0.,1-(h-j)/4.)
            point=paper(u,v)
            row.append(point)
        rows.append(row)
    # Duplicate the skin along its own normal on the folded edge.
    for b in [0,1]:
        for j,row in enumerate(rows):
            for i,point in enumerate(row):
                u=row[min(w,i+1)]-row[max(0,i-1)]
                v=rows[min(h,j+1)][i]-rows[max(0,j-1)][i]
                k=g.verts([point+b*.238*u.cross(v).normalized()])
                if i and j:
                    f=(k-1,k,k-w-1,k-w-2)
                    m='paper' if i+j<111 else 'pulp'
                    g.face(f[::-1] if b else f,m,True)
    boundary=list(range(w+1))+[j*(w+1)+w for j in range(1,h+1)]
    boundary.extend([h*(w+1)+i for i in reversed(range(w))])
    boundary.extend([j*(w+1) for j in reversed(range(1,h))])
    back=(w+1)*(h+1)
    for a,b in zip(boundary,boundary[1:]+boundary[:1]):
        g.face((a,b,b+back,a+back),'pulp')
    def stroke(pts,width=.77,m='ink',lift=.107):
        path=[]
        for a,b in zip(pts,pts[1:]):
            n=max(1,math.ceil((Vector(a)-Vector(b)).length/.77))
            for j in range(n):
                path.append(Vector(a).lerp(Vector(b),j/n))
        path.append(Vector(pts[-1]))
        for j,p in enumerate(path):
            d=path[min(len(path)-1,j+1)]-path[max(0,j-1)]
            n=Vector((d.y,-d.x)).normalized()*width*pencil.uniform(.4,.64)
            delta=Vector((0,0,lift))
            k=g.verts((paper(*(p-n))+delta,paper(*(p+n))+delta))
            if j:g.face((k-2,k-1,k+1,k),m)
    for v in range(17,71,12):
        stroke([(6 if v==29 else 2,v),(46 if v<53 else 38,v)],.17,'rule',.042)
    # Felt-tip handwriting in independent strokes, in cap units.
    glyphs={
      'S':[[(.8,.08),(.54,-.02),(.06,.14),(0,.35),(.23,.5),(.58,.57),(.69,.72),(.51,.93),(.16,1),(-.09,.89)]],
      'T':[[(-.15,.02),(.86,-.03)],[(.39,.02),(.33,1.03)]],
      'O':[[(.58,.03),(.33,.02),(.09,.21),(0,.62),(.12,.92),(.39,1),(.62,.82),(.75,.4),(.62,.11),(.49,.0),(.34,.0)]],
      'W':[[(-.12,-.03),(.06,.93),(.42,.32),(.61,.99),(1.05,-.06)]],
      'V':[[(-.1,0),(.21,1),(.77,-.05)]],
      'I':[[(.16,.02),(.11,1)]],
      'R':[[(0,1.04),(.06,.04),(.45,.01),(.74,.14),(.64,.42),(.24,.56),(.04,.56),(.68,1)]],
      '7':[[(-.1,.03),(.8,0),(.34,.71),(.15,1.06)],[(.09,.56),(.71,.51)]]}
    for word,u,v,size in [('O7',15,8,8.3),('STOW',7.4,28,8.25),('VISOR',4,41.5,8.9)]:
        for ch in word:
            h0=size*pencil.uniform(.92,1.1)
            baseline=v+sin(.13*u)*.95+pencil.uniform(-.54,.66)
            slant=pencil.uniform(.034,.226)
            ratio=pencil.uniform(.819,1.06)
            weight=pencil.uniform(.64,.94)
            for line in glyphs[ch]:
                if ch in 'OS':line=spline(line,4)
                stroke([(u+(ratio*a-slant*b)*h0,baseline+b*h0-.38*a) for a,b in line],weight,'indigo')
            u+=size*(.53 if ch=='I' else .97)
    stroke([(24+12*cos(k*.181),12.2+7.8*sin(k*.181)) for k in range(37)],.57,'indigo')
    stroke([(6,54),(12,54.8),(40,54.3),(29,55.45)],.62,'indigo')
    # Torn cloth tape runs off the top edge onto the cold aluminium.
    for j in range(13):
        v=j-7.35
        for i in range(27):
            u=10.5+i+.31*v
            vv=v+i*.052+pencil.uniform(-.69,.65)*(j in (0,12))
            q=paper(u,vv)
            q.z=(23.11 if vv<-.5 else q.z+.23)+.09*sin(1.52*i-.31*j)
            q.z+=.58*exp(-.61*(i-5-.36*j)**2)+.37*exp(-.82*(i-22+.17*j)**2)
            q.z+=1.83*max(0,(i-23)*.286-j*.12)
            k=g.verts([q])
            if i and j:g.face((k-1,k,k-27,k-28),'cloth',True)
    # A little curl under ventilation. All ink, paper thickness and the dog
    # ear travel in the same deformation. The tape and its seat stay fixed.
    note=g.finish()
    basis=note.shape_key_add(name=P+'pin',from_mix=False)
    soft=note.shape_key_add(name=P+'free_edge',from_mix=False)
    keys=note.data.shape_keys
    keys.name=P+'port02_card_bend'
    for i,v in enumerate(basis.data):
        x,y,z=v.co
        t=max(0.,(-y-.138)/.069)
        twist=(x+.18)/.023
        soft.data[i].co=v.co+Vector((.00021*t*t,.00155*t**3,
                         (.00367-.00188*twist)*t*t))
    for f,value in [(-22,.5),(5,.08),(29,.71),(48,.14),(73,.93),(105,.21),
                    (123,.58),(143,.033),(162,.46),(199,.27)]:
        soft.value=value
        soft.keyframe_insert('value',frame=f)
    interpolate(keys,'BEZIER')


def spline(points,steps=6):
    p=list(map(Vector,points))
    q=[p[0]]+p+[p[-1]]
    out=[]
    for a,b,c,d in zip(q,q[1:],q[2:],q[3:]):
        for i in range(steps):
            t=i/steps
            out.append(b+t*.5*((c-a)+t*((2*a-5*b+4*c-d)+t*(-a+3*b-3*c+d))))
    return out+[p[-1]]

def collar(g,m,a,b,r,bevel=.53,n=24):
    """Small turned parts along an arbitrary spindle, with edge breaks."""
    a,b=Vector(a),Vector(b)
    axis=(b-a).normalized()
    w=min(r*.23,bevel,(b-a).length*.38)
    u=axis.orthogonal().normalized()
    v=axis.cross(u)
    for j,(p,rad) in enumerate([(a,r-w),(a+w*axis,r),(b-w*axis,r),(b,r-w)]):
        k=g.verts([p+u*x+v*y for x,y in circle(0,0,rad,n)])
        if j:g.bridge(m,k-n,k,n,n>9)
        else:g.face(reversed(range(k,k+n)),m)
    g.face(range(k,k+n),m)

def shoe(pl,s):
    """Flat shoe parallel to the oblong section, with feed-throughs to its outboard side."""
    seat_z=base.RAIL_Z+base.GRIP[1]/2-.002
    seat=Plane((-s*RAIL_STATION,base.RAIL_Y,seat_z),0,pl.name)
    g=Parts(seat,'rail_clamp')
    g.plate('pad',0,3,85,6,18,36,2,.89)
    g.plate('gun',0,14,83,20,20.5,41,4,1)
    g.plate('trim',0,16.3,81,12.44,21.9,3.5,3,.53)
    for x in [-33,33]:
        fastener(g,x,16.3,21.9,3)
    g.plate('pad',-s*25,15,29,14.2,-19.3,7,1.8,.63)
    for x in [-s*18,-s*32]:
        collar(g,'zinc',(x,15,-23.8),(x,15,-29),6.2,.51,8)
        collar(g,'charcoal',(x,15,-29),(x,15,-37),5.4,.4,16)
    # A vertical swivel carrying the horizontal joint.
    x=s*8
    collar(g,'nickel',(x,23,0),(x,27,0),17.4,.65,28)
    collar(g,'pad',(x,26.5,0),(x,30.5,0),16,.44,28)
    collar(g,'gun',(x,29.9,0),(x,36,0),14.5,.6,28)
    g.finish()
    def to_screen(p):
        return pl.local(seat.world(p))
    return to_screen((x,38,0)),[to_screen((-s*a,15,-37)) for a in (18,32)]

def hinge(g,pos,r):
    arm=Vector((1,0,0))
    def part(m,a,b,ratio,n=22):
        collar(g,m,pos+a*arm,pos+b*arm,r*ratio,.59,n)
    part('gun',-17,17,1,32)
    for s in [-1,1]:
        part('nickel',s*15,s*17.1,1.06)
        part('pad',s*17,s*19,.86)
        part('trim',s*18.8,s*21,.9)
        part('zinc',s*20.9,s*23,.56,8)
        part('ink',s*23,s*23.1,.26,6)

def mounting(pl,s):
    foot,ports=shoe(pl,s)
    top=Vector((-s*59,-88,-43))
    elbow=Vector((-s*72,-227 if s==1 else -187,-46))
    g=Parts(pl,'elbow')
    g.plate('gun',top.x,top.y,68,60,-21,13,6,1.4)
    for sign in (-1,1):
        g.plate('trim',top.x+sign*16,top.y,7,31,-32,18,3,1.1)
    for a,b in [(foot,elbow),(elbow,top)]:
        # Separate cheeks around a relieved centre, open space through the link.
        for sign in (-1,1):
            u=Vector((9.4*sign,0,0))
            collar(g,'trim',a+u,b+u,6.08,.91,8)
            for t in (.15,.84):
                collar(g,'gun',a.lerp(b,t)+u,a.lerp(b,t+.025)+u,6.83,.31,8)
        collar(g,'charcoal',a.lerp(b,.04),a.lerp(b,.49),5.46,.4,14)
        collar(g,'nickel',a.lerp(b,.48),b,3.89,.33,14)
    for p,r in [(top,14),(elbow,13),(foot,13)]:hinge(g,p,r)
    g.finish()
    wiring(pl,s,ports)

def coupling(g,x,y,tint):
    def fitting(m,a,b,r,n=24):
        collar(g,m,(x,y,-a),(x,y,-b),r,.41,n)
    fitting('gun',22,24,13.6)
    fitting('nickel',23.9,27,12.1,6)
    fitting('pad',27,28,10.63)
    fitting(tint,27.91,36,10.28)
    for angle in range(22):
        a=angle*pi/11
        u=x+10.06*cos(a)
        v=y+10.06*sin(a)
        g.tube(tint,[(u,v,-29),(u,v,-35)],.57,5)
    fitting('nickel',35.8,37.5,9.8)
    fitting('jacket',37.1,43,8.55)
    for i in range(4):
        fitting('pad',43+2.4*i,44.99+2.4*i,7.61-.68*i,16)
    fitting('charcoal',42,53,5.28,16)

def wiring(pl,s,ports):
    g=Parts(pl,'power_data')
    paths=[]
    for i,port in enumerate(ports):
        x=-s*(122+37*i)
        y=-98-i*5
        coupling(g,x,y,'blue' if i and s<0 else ('zinc' if i else 'trim'))
        # Short relaxed dog legs. Both ends captured in rubber strain relief.
        q=spline([(x,y,-50),(x,y-3,-70-i*4),
                  (x-s*3,y-19,-87-i*4),
                  (-s*(154+11*i),-167 if s==1 else -146,-84-5*i),
                  (port.x-s*11,port.y+12,port.z-77),
                  port+Vector((-s*7,2,-19)),port],8)
        paths.append(q)
        g.tube('charcoal' if i==0 else 'aged',q,3.96 if i==0 else 3.54,12)
        g.tube('pad',q[-5:],4.48,12)
        # Strain relief and short identification sleeves, offset by the field repair.
        g.tube('label',q[10+i*3:14+i*3],4.22,14)
        for j in [11+i*3,12+i*3]:
            v=(q[j]-q[j-1]).normalized()
            collar(g,'ink',q[j],q[j]+v*.5,4.34,.11,12)
    # One saddle per loom. Nylon keeper lies across both, cut end intact.
    k=27 if s==1 else 29
    ends=[p[k] for p in paths]
    across=(ends[0]-ends[1]).normalized()
    normal=(paths[0][k+1]-paths[0][k-1]).cross(across).normalized()
    loop=[]
    for j in [0,1]:
        for i in range(9):
            a=i*pi/8+j*pi
            loop.append(ends[j]+4.41*(across*sin(a)+normal*cos(a)))
    g.tube('tape',loop,1.21,7,True)
    g.tube('tape',[loop[8]-across*2,loop[8]+across*5],1.63,6)
    g.finish()
    back=Plane(pl.o,pl.angle+180,pl.name)
    g=Parts(back,'port_markers')
    for i,labeltext in enumerate(POWER_AND_DATA):
        x=s*(122+37*i)
        y=-79-i*5
        g.plate('label',x,y,25,8,23.35,.6,.78,.17,3)
        label(back,labeltext,x,y,23.41,4.24,'ink','CENTER')
    # Dust cap on the unused maintenance jack.
    if s==1:
        x,y=-99,-82
        g.disk('trim',x,y,12.6,26.21,4,.6,6)
        g.disk('pad',x,y,11.62,30.42,5,.41,32)
        g.disk('charcoal',x,y,10.5,31,2,.52,32)
        g.plate('pad',x,y,20,4,32.6,2.71,1.44,.51)
        g.tube('pad',spline([(x-6,y+9,27),(x-14,y+16,32),(x-20,y+7,32),(x-18,y-4,23)]),1.49,8)
    g.finish()

def live_trace(pl,name,points,colour='trace',width=.86,end=FRONT_FRAMES,depth=16.22,step=SAMPLE_STEP):
    """Fixed topology ribbon, absolute shape keys. No frame or load callbacks."""
    frames=list(range(1,end+step,step))
    for i,f in enumerate(frames):
        g=Parts(pl,name)
        g.line(colour,points(f),depth,width)
        if not i:
            o=g.finish()
            key=o.shape_key_add(name=P+name+'_reference',from_mix=False)
            keys=o.data.shape_keys
            keys.name=P+pl.name+'_'+name
            keys.use_relative=False
        else:
            key=o.shape_key_add(name=P+name+str(f),from_mix=False)
            key.data.foreach_set('co',[v*.001 for p in g.v for v in p])
        key.interpolation='KEY_LINEAR'
    for f,t in [(frames[0],0),(frames[-1],key.frame)]:
        keys.eval_time=t
        keys.keyframe_insert('eval_time',frame=f)
    interpolate(keys)
    return o

def switch(pl,obj,where,states):
    x,y,d=where
    # Digital scan-out happens BETWEEN shutter intervals. If placed at
    # integer frames Cycles renders both SEARCH and LOCK during the switch
    # and doubles the last range digit on one frame in six.
    obj.cycles.use_motion_blur=False
    return path_object(pl,obj,[(f-.5,(x,y,d if active else FRONT_D-.21)) for f,active in states],'CONSTANT')

def numerals(pl,ch):
    """Tabular stroke numerals on a 12 by 20 mm grid, rounded counters."""
    g=Parts(pl,'range_'+ch)
    def stroke(seq,w=2.55):
        g.line('silver',[(x-6,y-10) for x,y in seq],0,w)
    def bez(a,b,c,d,n=12):
        a,b,c,d=map(Vector,(a,b,c,d))
        return [(1-t)**3*a+3*(1-t)**2*t*b+3*(1-t)*t**2*c+t**3*d for t in (i/n for i in range(n+1))]
    def oval(x,y,w,h):
        g.line('silver',[(x+w*cos(i*pi/24)-6,y+h*sin(i*pi/24)-10) for i in range(49)],0,2.55)
    if ch=='0':
        path=rounded(0,0,12,20,5.94,12)
        g.line('silver',path+path[:1],0,2.55)
    elif ch=='1':
        stroke([(1.15,16.1),(6.7,20),(7,20),(7,.18)])
        stroke([(1.93,0),(12.11,0)],2.46)
    elif ch=='2':
        stroke(bez((.15,14.65),(.6,22.7),(12.1,21.45),(11.72,15.14))+
               bez((11.72,15.14),(11.6,11.28),(7.1,8.5),(.4,.6))[1:]+[(.4,0),(12.9,0)])
    elif ch=='3':
        stroke([(.25,20),(11.4,20),(11.4,19.72),(5.4,12)]+
               bez((5.4,12),(10.28,12.8),(12.1,9.7),(12,6))[1:]+
               bez((12,6),(12,-1.1),(1.03,-2.34),(0,4.1))[1:])
    elif ch=='4':
        stroke([(8,20.65),(-.45,5.8),(-.45,5),(13.8,5)])
        stroke([(9.63,12.3),(9.63,-1.2)])
    elif ch=='5':
        stroke([(11.95,20),(.93,20),(.72,10.77)]+
               bez((.72,10.77),(4.18,14.78),(12.1,14.57),(12,6.9))[1:]+
               bez((12,6.9),(12,-.94),(3.3,-2.62),(.22,3.37))[1:])
    elif ch=='6':
        oval(6,6,5.83,6)
        stroke(bez((.18,6),(.18,11.69),(5.21,17.5),(7.49,20.6)))
    elif ch=='7':
        stroke([(.35,16.18),(.35,20),(11.96,20),(11.96,19.25),(3.78,-.74)])
    elif ch=='8':
        oval(6,15.23,5.26,4.77)
        oval(6,5.27,5.99,5.27)
    elif ch=='9':
        oval(6,14,5.83,6)
        stroke(bez((11.82,14),(11.82,8.3),(6.79,2.5),(4.51,-.6)))
    elif ch=='.':g.sheet('silver',circle(0,-9.46,1.83,20),0.)
    return g.finish()


def length_meter(pl):
    # Keep digit positions fixed even when a thin one changes into an eight.
    values=[]
    for f in range(1,base.FRAMES['S5']+1):
        a=f"{base.range_m('S5',f)+1e-8:04.1f}"
        if not values or a!=values[-1][1]:values.append((f,a))
    for col,x in enumerate((76,96,110,124)):
        for char in sorted({v[col] for f,v in values}):
            pos=(x,56,16.29)
            o=numerals(pl,char)
            o.location=pl.world(pos)
            o.name=P+'range_'+str(col)+'_'+char
            states=[(f,v[col]==char) for f,v in values]
            if not all(v for f,v in states):switch(pl,o,pos,states)
    label(pl,'m',140,51,16.29,11.5,'script')
    label(pl,'P01   OUT',69,89,16.29,8.4,'script')
    label(pl,f'+{base.PAYOUT:.2f} m/s',69,25,16.28,8.4,'script')

def tension(t):
    drive=.165*sin(2*t+.52)+.057*sin(6*t-.73)
    pulse=sum(.58*exp(-.5*((t-k)/.27)**2)-.23*exp(-.5*((t-k-.49)/.27)**2)
              for k in (-2.3,2.35,5.92))
    # Load cell in newtons. The visible page records about .53 N at
    # elapsed 15 and 18 seconds, inside the ten-second history at the cut.
    return .52+.10*(drive+pulse+.042*sin(24.3*t+sin(4*t))+.033*sin(37*t+sin(13*t))+.019*cos(51*t+cos(3*t))+.026*sin(73*t+sin(21*t)))

def receiver(pl,left):
    # Short columns of slow housekeeping data beside the fast solutions.
    # Keep a dark interval around both primary instruments.
    g=Parts(pl,'drive_monitor' if left else 'receiver_monitor')
    x=-30 if left else -34
    top=64 if left else 57
    unit='DRV   01' if left else 'RX    02'
    readings=([
        ('SHAFT',f'{base.PAYOUT/base.DRUM_R*30/pi:.1f}  rpm'),
        ('CASE','21.6   C'),('DC  1','119.8   V'),
        ('FEED','AUTO'),('BRAKE','REG'),('CELL','T 03')
    ] if left else [
        ('IF  A','32  MHz'),('IF  B','32  MHz'),('LAG','64  ch'),
        ('INT','125  ms'),('CLOCK','EXT'),('PPS','SYNC')
    ])
    label(pl,unit,x,top+9,16.215,3.69,'minor')
    label(pl,'REV' if left else 'GAIN',x+73,top+9,16.215,3.24,'telemetry','RIGHT')
    g.line('ruling',[(x,top+4.3),(x+73,top+4.3)],16.1,.32)
    g.line('quiet',[(x+56,top),(x+56,top-47)],16.1,.4)
    for k,(parameter,reading) in enumerate(readings):
        y=top-2-k*8.5
        label(pl,parameter,x,y,16.23,3.11,'telemetry')
        label(pl,reading,x+50,y,16.23,3.58,'value' if k in (0,3,5) else 'minor','RIGHT')
    for j in range(13):
        y=top-45+j*3.52
        if left:
            g.sheet('minor' if j<8 else 'ruling',rounded(x+67.4,y,9.3,1.9,.24,1),16.19)
        else:
            for k in (0,1):
                g.sheet(('minor' if k==0 else 'telemetry') if j<(8+k) else 'ruling',
                        rounded(x+63.15+6.86*k,y,5.17,1.86,.29,1),16.19)
    if left:
        # Synchronise elapsed whole seconds with the paper log. This little
        # amber send lamp pulses on the one-second telemetry strobe.
        label(pl,'T +',x,89,16.22,4.23,'telemetry')
        times=[(f,int(base.seconds('S5',f))) for f in range(1,FRONT_FRAMES+1)
               if f==1 or (base.START['S5']+f-1)%base.FPS==0]
        pos=(x+14,89,16.26)
        for _,n in times:
            o=label(pl,f'00 : {n:02d}',*pos,4.35,'value',spacing=1.05)
            switch(pl,o,pos,[(f,t==n) for f,t in times])
        label(pl,'TX',x+60,89,16.225,3.53,'telemetry')
        g.sheet('ruling',rounded(x+71,89,4.06,3.52,.54),16.19)
        fire=Parts(pl,'TX_pulse')
        fire.sheet('watch',rounded(x+71,89,3.87,3.42,.52),0)
        states=[(f,(base.START['S5']+f-1)%base.FPS<7) for f in range(1,FRONT_FRAMES+1)
                if f==1 or (base.START['S5']+f-1)%base.FPS in (0,7)]
        switch(pl,fire.finish(),(0,0,16.29),states)
    else:
        label(pl,'IF    A / B',x+57,top-52,16.225,2.88,'telemetry')
        label(pl,'SNR',x,-20,16.23,3.67,'minor')
        label(pl,'dB',x+69,-20,16.23,3.49,'telemetry')
        for i in range(13):
            u=x+16+i*3.7
            g.line('ruling',[(u,-22),(u,-18)],16.12,2.7)
        for i in range(4):
            label(pl,str(i*5),x+16+i*14.8,-28,16.215,2.94,'telemetry','CENTER')
        # More usable signal as the two receivers come into phase.
        for idx in range(3,12):
            bar=Parts(pl,'snr_step')
            for i in range(idx):
                u=x+16+i*3.7
                bar.line('minor' if i<9 else 'value',[(u,-22),(u,-18)],0,2.62)
            sts=[]
            for f in range(1,FRONT_FRAMES+1,3):
                a,b=residual(f)
                passed=(idx==int(max(3,min(11,11.65-.149*math.hypot(a,b)+.45*sin(f*.28)))))
                if not sts or sts[-1][1]!=passed:sts.append((f,passed))
            switch(pl,bar.finish(),(0,0,16.22),sts)
        label(pl,'PAIR   01',x,-47,16.23,3.79,'telemetry')
        label(pl,'TRACK',x+68,-47,16.23,3.79,'minor','RIGHT')
        g.line('ruling',[(x,-54),(x+69,-54)],16.13,.37)
    g.finish()


def payout(pl):
    length_meter(pl)
    receiver(pl,True)
    g=Parts(pl,'tensile_scale')
    g.sheet('field',[(-177,-74),(164,-74),(164,-10),(-177,-10)],16.05)
    for i in range(5):
        y=-74+i*16
        g.line('ruling',[(-177,y),(164,y)],16.11,.34)
        g.line('minor',[(164,y),(167,y)],16.16,.48)
        if i%2==0:label(pl,f'{.4+i*.05:.1f}',169,y,16.26,4.71,'script')
    for i in range(11):
        x=164-i*34
        g.line('ruling',[(x,-74),(x,-10)],16.12,.34)
        if i<10 and i%2==0:label(pl,str(-i),x,-84,16.25,5.06,'script','CENTER')
    for k in range(51):
        x=164-6.8*k
        g.line('minor' if k%5==0 else 'ruling',[(x,-74.3),(x,-72.3 if k%5 else -70)],16.19,.41)
    for k in range(21):
        y=-74+3.2*k
        g.line('minor',[(162.25,y),(164,y)],16.185,.37)
    g.line('ruling',[(-176,80.15),(174,80.15)],16.12,.37)
    g.line('minor',[(68.7,80),(118.4,80)],16.13,.76)
    # Feed underway indication.
    g.sheet('trace',[(131,86),(135.7,89),(131,92)],16.31)
    for j in range(9):
        g.line('ruling',[(69+j*12.5,-98),(78+j*12.5,-98)],16.1,.46)
    label(pl,'LOAD',68,-104,16.26,4.36,'value')
    label(pl,'HIST',109,-104,16.26,4.25,'ruling')
    label(pl,'RAW',151,-104,16.26,4.25,'ruling')
    label(pl,'N',169,2,16.25,6,'script')
    label(pl,'s',173,-84,16.25,5,'script')
    label(pl,'TENSION',164,1.7,16.25,6,'minor','RIGHT')
    label(pl,'GUIDE   01',-174,90,16.25,6.4,'minor')
    label(pl,'RATE    AUTO',-174,72,16.25,5,'minor')
    g.finish()
    def trace(f):
        t=(f-1)/base.FPS
        return [(164-i*.68,-74+(tension(t-i*.02)-.40)*320) for i in range(500,-1,-1)]
    live_trace(pl,'load_cell',trace,width=.89,step=1)
    g=Parts(pl,'instant_tension')
    g.sheet('ochre',circle(0,0,1.9,16),16.32)
    path_object(pl,g.finish(),[(f,(164,-74+(tension((f-1)/base.FPS)-.40)*320,0))
                                for f in range(1,FRONT_FRAMES+1)])

def residual(f):
    """100 mm/ns and 1 mm per 3 degrees. Loop acquisition damps, then holds."""
    # Capture is late in the move across the window. The last correction
    # crosses zero delay, turns back and stays inside the lock tolerance.
    t=min(1,max(0,(LOCK-f)/46))
    u=t*t*(3-2*t)
    phase=.101*f-.599
    a=36.6*cos(.051*(f-1))+10.6*cos(.104*f)
    b=32.1*sin(phase)+4.2*cos(.157*f)
    return (u*(a+1.67*sin(.381*f))+.71*sin(.321*f)+.34*cos(.589*f),
            u*(b+2.3*sin(.271*f))+.92*cos(.356*f)+.41*sin(.657*f))

def tracker(pl):
    x,y=-111,1
    receiver(pl,False)
    g=Parts(pl,'delay_axes')
    label(pl,f'A / B     {BASELINE_M:.0f} m',-177,97,16.25,7.5,'script')
    g.line('ruling',[(-179,86),(176,86)],16.12,.37)
    g.line('minor',[(-177,86.1),(-111,86.1)],16.16,.72)
    for txt,m,post in [('SEARCH','ochre',False),('LOCK','lock',True)]:
        p=(-122,73,16.32)
        switch(pl,label(pl,txt,*p,7.45,m),p,[(1,not post),(LOCK,post)])
    label(pl,'FRINGE',-177,73,16.28,7.45,'script')
    label(pl,'PHASE   deg',-178,55,16.25,4.7,'minor')
    label(pl,'DELAY   ns',-89,-54,16.25,4.7,'minor')
    for k in range(4):
        a=k*pi*.5
        def p(i,j):return x+i*cos(a)-j*sin(a),y+i*sin(a)+j*cos(a)
        g.line('script',[p(6,0),p(57,0)],16.18,.62)
        for i in range(1,6):
            h=1.6 if i%2 else 2.81
            g.line('minor',[p(i*10,-h),p(i*10,h)],16.17,.56)
        for r in (7.2,41):
            g.line('minor' if r<8 else 'ruling',[p(r*cos(t*.05),r*sin(t*.05)) for t in range(2,30)],16.16,.67 if r<8 else .39)
        for i in range(1,8):
            a0=i*pi/16
            g.line('ruling',[p(r*cos(a0),r*sin(a0)) for r in (42,44.1 if i==4 else 43.2)],16.2,.51)
    for text,tx,ty in [('+0.5',51,-8.4),('-0.5',-51,-8.4),('150',-11,50),('-150',-12,-50)]:
        label(pl,text,x+tx,y+ty,16.24,3.96,'minor','CENTER')
    # Horizontal sweep strip. Time division marks and zero reference.
    g.line('ruling',[(-177,-63.5),(174,-63.5)],16.1,.4)
    for i in range(41):
        u=-169+8.47*i
        g.line('ruling',[(u,-83-1.9*(i%5==0)),(u,-81.45)],16.12,.46)
    g.line('cyan',[(-173,-105),(-165,-105)],16.11,.91)
    g.line('script',[(-125,-105),(-117,-105)],16.11,.91)
    label(pl,'LO 1',-162,-105,16.24,4.72,'minor')
    label(pl,'LO 2',-114,-105,16.24,4.72,'minor')
    # The loop setting and integration time appear in the wider setups.
    label(pl,'COHERENT',172,97,16.25,5,'minor','RIGHT')
    label(pl,'INT    125 ms',172,72,16.25,5,'minor','RIGHT')
    g.finish()
    # Eight past solutions as dim sample points on the same plot.
    for j in range(SAMPLE_HISTORY,-1,-1):
        g=Parts(pl,'phase_cursor' if j==0 else 'phase_sample')
        if not j:
            g.sheet('ochre',circle(0,0,3.38,36),16.35)
            g.sheet('peak',circle(0,0,1.94,22),16.4)
        else:
            g.sheet(('copper' if j<3 else 'minor' if j<6 else 'telemetry'),
                    circle(0,0,1.92-.129*j,16),16.34-.015*j)
        samples=[]
        for f in range(1,FRONT_FRAMES+3,2):
            a,b=residual(f-3*j)
            samples.append((f,(x+a,y+b,0)))
        path_object(pl,g.finish(),samples)
    # The same relay that lights the key switches the four pickup marks.
    capture=Parts(pl,'phase_capture')
    for j in range(4):
        a=pi*(.25+.5*j)
        capture.line('lock',[(x+7.24*cos(a+t*.061), y+7.24*sin(a+t*.061))
                             for t in range(-6,7)],0,.86)
    switch(pl,capture.finish(),(0,0,16.285),[(1,False),(LOCK,True)])
    def waveform(f,baseline_b):
        phi=radians(3*residual(f)[1]) if baseline_b else 0
        samples=[]
        for i in range(286):
            phase=i*.144-.056*f+phi+.045*sin(i*.296-f*.073)
            # Amplitude ripple and pickup noise, referenced to the same clock.
            amp=10.55+1.11*sin(i*.093+f*.082)+.44*sin(i*.516+f*.12)+.31*sin(i+f*.37)
            sample=amp*sin(phase)+.356*cos(i*1.536+f*.28)+.24*sin(i*2.49+.84*f+phi)
            samples.append((-171+i*1.2,-83+sample))
        return samples
    live_trace(pl,'reference',lambda f:waveform(f,False),'cyan',.64)
    live_trace(pl,'phase',lambda f:waveform(f,True),'script',.79,depth=16.27)

def rear_scope(pl):
    g=Parts(pl,'correlation_axes')
    label(pl,'A / B     CROSS CORRELATION',-186,93,16.27,8.65,'minor')
    label(pl,'DELAY   ns',183,-95,16.27,8,'minor','RIGHT')
    g.line('ruling',[(-186,79),(188,79)],16.09,.72)
    g.line('minor',[(-186,79.1),(-145,79.1)],16.13,1.16)
    for j in range(5):
        y=-58+j*30
        g.line('ruling',[(-187,y),(187,y)],16.08,.75)
        if j%2==0:label(pl,'%.1f'%(j*.25),191,y,16.25,5,'minor')
    for i in range(-5,6):
        x=i*37
        g.line('minor' if i==0 else 'ruling',[(x,-64),(x,62)],16.12,.87)
        label(pl,str(i),x,-75,16.25,6,'minor','CENTER')
    for j in range(50):
        x=-185+7.4*j
        g.line('minor',[(x,-59),(x,-56 if j%5 else -53)],16.13,.72)
    g.finish()
    def trace(f):
        # The last S4 delay solution hands off to the first observation in S5.
        peak=90-.747*f+1.6*sin(f*.13)
        out=[]
        for i in range(-185,186):
            a=(i-peak)*.159
            envelope=(abs(sin(a)/a) if abs(a)>1e-5 else 1)
            out.append((i,-52+(85+f*.22)*envelope+2*sin(i*.63+f*.32)+sin(i*.95-f*.37)))
        return out
    live_trace(pl,'cross_power',trace,'script',1.76,base.FRAMES['S4'])

def build():
    global COL,rng
    rng=random.Random(SEED)
    COL=bpy.data.collections.new('PANEL')
    bpy.context.scene.collection.children.link(COL)
    palette()
    left=Plane(base.LCD_L,base.LCD_YAW+PANEL_YAW_TRIM[0],'port01')
    right=Plane(base.LCD_R,-base.LCD_YAW+PANEL_YAW_TRIM[1],'port02')
    rear=Plane(base.BACK_LCD,180,'hatch')
    for s,pl in [(1,left),(-1,right)]:
        enclosure(pl)
        controls(pl,s)
        mounting(pl,s)
    spill(right)
    controller(left)
    umbilical(left)
    reminder(right)
    payout(left)
    tracker(right)
    enclosure(rear,True)
    rear_scope(rear)
