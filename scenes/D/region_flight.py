"""001 • the pilot and copilot's flight instruments.

Each Batch is a serviceable unit. Draw in mm, seen from the seat, positive
x to the right, y up, z towards the pilot. Its mount uses base.side and
the OUTBOARD distance u, so the same clock reads normally on BOTH sides.
The main deck on the right is really open through the full rear casing.
"""
from math import pi, tau, sin, cos, radians, sqrt, hypot, atan2, asin
from mathutils import Matrix, Vector
import random

import bpy
import base
import shared
import craft

SEED = 3760623
SIDES = (-1,1)
BOARD_MM = base.P_WING*1000
FLOOR_MM = base.FLOOR*1000
SILL_MM = base.P_BOTTOM*1000
MACH_UZ = base.MACH_U*1000, base.MACH_Z*1000
MACH_HOLE = tuple(round(x*1000,6) for x in base.MACH_RECT)
IAS_UZ = 117,47
ALT_UZ = 403,46
ALT_FEET = 53150
IAS_KTS = 508
GYRO_UZ = 260,26
HSI_UZ = 260,-126
CLIMB_UZ = 403,-67
FASTENERS = ((9,173),(9,-234),(168,-203),(248,143),(561,101),(560,-233),(330,-235))
SELECTORS = ('VOR','ILS','NAV','HDG','ATT')
LEVER_MARKS = ('TEST','EMER','NORM')
CAUTION_GROUPS = (('HYD','MOT','ELEC'),('1','2','3','4'))
AGED_CAPS = ((1,0,1),(1,1,2),(-1,1,0))
PEDAL_U = (175,362)
CLOCK_AT = 500,78
AUX_UZ = ((190,135),(500,-15))
# On each board one upper scale screw and one annunciator screw stand
# slightly proud of their wells. Only part of the bright shank is exposed.
RAISED_CAPTIVES = {-1:(.246,.196),1:(.198,.264)}
N_SCRATCHES = 7
N_CHIPS = 3
N_SEAL_SPECKS = 59

C = None
M = {}
GLYPHS = {}
RNG = None

def finish(k,col,rough=.42,metal=0.,glow=0,wear=0):
    name='FLIGHT_'+('EMIT_' if glow else '')+k
    m=M[k]=bpy.data.materials.new(name)
    p=craft.principled(m)
    m.diffuse_color=shared._linear(col)
    p.inputs['Base Color'].default_value=m.diffuse_color
    p.inputs['Metallic'].default_value=metal
    p.inputs['Roughness'].default_value=rough
    if glow:
        assert glow <= .070
        p.inputs['Emission Color'].default_value=(1,.64,.36,1)
        p.inputs['Emission Strength'].default_value=glow
        m.cycles.emission_sampling='NONE'
    if wear:
        craft.vary(m,hue=.009,value=.14,rough=.15,scale=wear,seed=1.6)
    return p

def glazing(k,strength,rough):
    """Thin uncoated cover. First reflection only. Avoid double images of
    the small lettering and let shadow rays pass straight through."""
    m=M[k]=bpy.data.materials.new('FLIGHT_'+k)
    m.use_nodes=True
    t=m.node_tree
    n=t.nodes
    L=t.links.new
    n.remove(n.get('Principled BSDF'))
    tr=n.new('ShaderNodeBsdfTransparent')
    tr.inputs['Color'].default_value=(.956,.971,.98,1.)
    gl=n.new('ShaderNodeBsdfAnisotropic')
    # Residual blue from the antireflection coating on the round glasses.
    # The polished scale cover is older, uncoated stock.
    gl.inputs['Color'].default_value={'glass':(.206,.288,.422,1),
        'worn crystal':(.242,.318,.49,1)}.get(k,(.895,.958,1,1))
    gl.inputs['Roughness'].default_value=rough
    mix=n.new('ShaderNodeMixShader')
    mix.inputs[0].default_value=strength
    tr.location=(-280,0)
    gl.location=(-280,-130)
    if k=='scale glass':
        # Grazing reflections soften slightly inside each wipe track, in
        # a broad fan about the outer edge of the case. All scales in metres.
        tex=n.new('ShaderNodeTexCoord')
        mapping=n.new('ShaderNodeVectorMath')
        mapping.operation='MULTIPLY'
        mapping.inputs[1].default_value=(.27,1,1)
        L(tex.outputs['Object'],mapping.inputs[0])
        wave=n.new('ShaderNodeTexNoise')
        wave.inputs['Scale'].default_value=530
        wave.inputs['Detail'].default_value=3.72
        wave.inputs['Distortion'].default_value=.17
        L(mapping.outputs[0],wave.inputs[0])
        smear=n.new('ShaderNodeMapRange')
        smear.inputs[1].default_value=.35
        smear.inputs[2].default_value=.74
        smear.inputs[3].default_value=rough*.66
        smear.inputs[4].default_value=.136
        L(wave.outputs[0],smear.inputs[0])
        L(smear.outputs[0],gl.inputs['Roughness'])
        # The glass has dark edge cement and picks up a very weak
        # diffuse return from surface bloom underneath the brow light.
        haze=n.new('ShaderNodeBsdfDiffuse')
        haze.inputs['Color'].default_value=(.26,.30,.35,1)
        mix2=n.new('ShaderNodeMixShader')
        # Wiping clears the broad centre, but stops short at the inner shoulder.
        axis=n.new('ShaderNodeSeparateXYZ')
        L(tex.outputs['Object'],axis.inputs[0])
        x=craft._math(t,'ABSOLUTE',axis.outputs[0])
        edge=craft._math(t,'MULTIPLY',craft._math(t,'SUBTRACT',x,.008),170,clamp=True)
        dirt=craft._math(t,'MULTIPLY',smear.outputs[0],
                         craft._math(t,'ADD',.36,craft._math(t,'MULTIPLY',edge,.87)))
        L(craft._math(t,'MULTIPLY',dirt,1.33),mix2.inputs[0])
        L(tr.outputs[0],mix2.inputs[1])
        L(haze.outputs[0],mix2.inputs[2])
        L(mix2.outputs[0],mix.inputs[1])
    else:
        # A veil of fine haze retained on the insides of old gauge covers.
        # Clearer in the centre, with a little residual bloom towards the seal.
        # Batch coordinates have their origin at the centre of the instrument.
        axis=n.new('ShaderNodeVectorMath')
        axis.operation='MULTIPLY'
        L(n.new('ShaderNodeTexCoord').outputs['Object'],axis.inputs[0])
        axis.inputs[1].default_value=(1,1,0)
        radius=n.new('ShaderNodeVectorMath')
        radius.operation='LENGTH'
        L(axis.outputs[0],radius.inputs[0])
        rand=n.new('ShaderNodeObjectInfo').outputs['Random']
        dust=n.new('ShaderNodeTexNoise')
        dust.noise_dimensions='4D'
        L(axis.outputs[0],dust.inputs['Vector'])
        L(rand,dust.inputs['W'])
        dust.inputs['Scale'].default_value=74
        dust.inputs['Detail'].default_value=3.2
        haze=craft._math(t,'ADD',craft._math(t,'MULTIPLY',radius.outputs['Value'],.68),
                               craft._math(t,'MULTIPLY',dust.outputs['Fac'],.037))
        # Arcs where the cleaning cloth missed the outer shoulder.
        # A few finger marks break the specular under the setting knob.
        r=radius.outputs['Value']
        def sub(a,b): return craft._math(t,'SUBTRACT',a,b)
        def mul(a,b): return craft._math(t,'MULTIPLY',a,b)
        def add(a,b): return craft._math(t,'ADD',a,b)
        def soften(a): return craft._math(t,'ADD',a,0.,clamp=True)
        stroke=craft._math(t,'SINE',add(mul(r,2620),mul(dust.outputs[0],8.5)))
        outer=soften(mul(sub(r,.028),91))
        smear=mul(mul(add(stroke,1),outer),soften(mul(sub(dust.outputs[0],.397),5.3)))
        stain=soften(mul(sub(dust.outputs[0],.594),8.8))
        L(add(add(rough,mul(haze,.54)),add(mul(smear,.035),mul(stain,.088))),gl.inputs['Roughness'])
        haze=add(mul(haze,.81),add(mul(stain,.025),mul(smear,.017)))
        scatter=n.new('ShaderNodeBsdfDiffuse')
        scatter.inputs['Color'].default_value=(.40,.46,.53,1)
        dim=n.new('ShaderNodeMixShader')
        L(haze,dim.inputs[0])
        L(tr.outputs[0],dim.inputs[1])
        L(scatter.outputs[0],dim.inputs[2])
        L(dim.outputs[0],mix.inputs[1])
    f=n.new('ShaderNodeFresnel')
    f.inputs['IOR'].default_value=1.52
    L(craft._math(t,'ADD',f.outputs[0],strength-.0426,clamp=True),mix.inputs[0])
    L(gl.outputs[0],mix.inputs[2])
    path=n.new('ShaderNodeLightPath')
    shadow=n.new('ShaderNodeMixShader')
    L(path.outputs['Is Shadow Ray'],shadow.inputs[0])
    L(mix.outputs[0],shadow.inputs[1])
    L(tr.outputs[0],shadow.inputs[2])
    L(shadow.outputs[0],n.get('Material Output').inputs[0])

def tooth(name,scale,depth,rough,stretch=None):
    """Milled or stoved finish. Object coordinates are in metres."""
    mat=M[name]
    t=mat.node_tree
    p=craft.principled(mat)
    n=t.nodes
    L=t.links.new
    v=n.new('ShaderNodeTexCoord').outputs['Object']
    if stretch:
        q=n.new('ShaderNodeVectorMath')
        q.operation='MULTIPLY'
        q.inputs[1].default_value=stretch
        L(v,q.inputs[0])
        v=q.outputs[0]
    chips=n.new('ShaderNodeTexNoise')
    chips.inputs['Scale'].default_value=scale
    chips.inputs['Roughness'].default_value=.59
    chips.inputs['Detail'].default_value=2.2
    L(v,chips.inputs['Vector'])
    bump=n.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.31
    bump.inputs['Distance'].default_value=depth*1e-6
    L(chips.outputs['Fac'],bump.inputs['Height'])
    L(bump.outputs['Normal'],p.inputs['Normal'])
    if rough:
        r=p.inputs['Roughness']
        f=craft._math(t,'MULTIPLY',craft._math(t,'SUBTRACT',chips.outputs[0],.5),rough)
        L(craft._math(t,'ADD',craft._source(t,r,'VALUE'),f,clamp=True),r)

def finishes():
    M['stock']=shared.finish('rack',prefix='FLIGHT_stock')
    finish('enamel','#69727b',.41,.11,wear=14)
    finish('mask','#596771',.37,.18,wear=47)
    finish('new','#819198',.36,.16,wear=21)
    finish('edge','#393f44',.45,.33,wear=67)
    finish('boot','#242631',.73,.02,wear=9)
    finish('catch','#80242a',.39,.24,wear=105)
    finish('cord','#523636',.72,.02,wear=68)
    finish('collar','#7a7871',.305,.73,wear=73)
    finish('bake','#1d1c1d',.34,.08,wear=53)
    finish('tyre','#272529',.59,0,wear=34)
    finish('black','#151719',.58,.10).inputs['Specular IOR Level'].default_value=.21
    finish('void','#0d1013',.75).inputs['Specular IOR Level'].default_value=.09
    finish('brass','#a68a53',.33,.83,wear=83)
    finish('steel','#929497',.27,.84,wear=72)
    finish('oxide','#505257',.37,.65,wear=45)
    finish('polish','#7c8182',.205,.78,wear=56)
    finish('jade','#92b6ad',.32,.03,wear=67)
    finish('pearl','#c5c3ab',.46,.08,.032)
    finish('white','#dbd8c0',.39,.06,.060)
    finish('legend','#a5a799',.47,.01,.011)
    finish('tape','#959889',.45,.01,.008)
    finish('dim','#83877c',.56)
    finish('red','#952632',.47,.13)
    finish('drum','#353232',.44,.22,wear=34)
    finish('phenolic','#565453',.37,.20,wear=73)
    finish('ebonite','#383534',.32,.13,wear=70)
    # The drum lighting drops off inside the slot as the print curves away.
    # Measure through the fixed aperture so the turning ink falls off
    # into shadow at both lips, independent of the gear angle.
    paint=finish('alt print','#dbd7c2',.47,.02,.044)
    t=M['alt print'].node_tree
    sep=t.nodes.new('ShaderNodeSeparateXYZ')
    t.links.new(t.nodes.new('ShaderNodeNewGeometry').outputs['Position'],sep.inputs[0])
    port=craft._math(t,'LESS_THAN',sep.outputs['Y'],0.)
    anchor=craft._math(t,'ADD',.001*ALT_UZ[1],
                       craft._math(t,'MULTIPLY',port,.001*(IAS_UZ[1]-ALT_UZ[1])))
    y=craft._math(t,'ABSOLUTE',craft._math(t,'SUBTRACT',sep.outputs['Z'],anchor))
    fade=craft._math(t,'MULTIPLY',craft._math(t,'SUBTRACT',y,.0008),220,clamp=True)
    shade=craft._math(t,'MULTIPLY',fade,fade)
    t.links.new(craft._mix_color(t,shade,(.715,.665,.54,1),(.155,.122,.078,1)),
                paint.inputs['Base Color'])
    t.links.new(craft._math(t,'SUBTRACT',.044,craft._math(t,'MULTIPLY',shade,.038)),
                paint.inputs['Emission Strength'])
    finish('bakelite','#28262a',.36,.18,wear=69)
    finish('pointer','#c78b43',.42,.14,.025)
    finish('sky','#468694',.56,.02,.002,wear=37)
    finish('sky two','#547f90',.58,.02,.002,wear=29)
    finish('refit','#686961',.415,.14,wear=42)
    finish('slate','#495864',.39,.21,wear=39)
    finish('old knob','#819e91',.35,.04,wear=45)
    finish('ivory knob','#a6b09d',.37,.05,wear=72)
    finish('high point','#999992',.32,.43,wear=68)
    finish('earth','#291f1c',.60,wear=41)
    finish('amber','#945027',.23,.13,wear=123)
    finish('honey','#884823',.29,.11,wear=164)
    finish('ruby','#721d1a',.245,.14,wear=122)
    finish('tea','#673823',.355,.09,wear=34)
    finish('claret','#470f17',.371,.19,wear=92)
    finish('rose','#681c21',.295,.18,wear=78)
    finish('rim wine','#773032',.27,.09,wear=65)
    finish('rim honey','#a06636',.28,.09,wear=73)
    finish('tag','#302e2b',.36,.13,wear=103)
    finish('tag ink','#949080',.64,0,wear=86)
    for cap in ('amber','honey','ruby','rose','claret','tea'):
        p=craft.principled(M[cap])
        p.inputs['Coat Weight'].default_value=.46 if cap not in ('tea','claret') else .23
        p.inputs['Coat Roughness'].default_value=.19 if cap not in ('tea','claret') else .31
    glazing('glass',.078,.069)
    glazing('worn crystal',.072,.079)
    glazing('scale glass',.080,.061)
    glazing('clear arm',.047,.072)

    finish('scuff','#535354',.49,.23,wear=109)
    finish('prime','#857e72',.53,.09,wear=155)
    finish('exposed','#a89f95',.34,.63,wear=114)
    finish('wiped','#7a8184',.29,.27,wear=72)
    finish('dust','#60574f',.80,.03)
    finish('blued','#515d63',.33,.74,wear=80)
    finish('grease','#443e38',.25,.27,wear=85)
    finish('seal','#263336',.37,.17,wear=155)
    finish('vane','#b1ad91',.42,.21,.009,wear=81)
    finish('gunmetal','#737980',.32,.69,wear=97)
    tooth('gunmetal',1750,37,.18,(1,.14,1))
    for m,d in (('enamel',121),('mask',109),('new',64),('edge',81),('scuff',76)):
        tooth(m,1870,d,.27)
    for m in ('exposed','oxide','steel','blued'):
        tooth(m,2740,42,.21,(1,.29,1))
    tooth('bake',1510,52,.14)
    tooth('tape',2900,36,.18)
    tooth('prime',1700,65,.16)
    finish('felt','#393431',.78)
    finish('chromate','#847b66',.60,.08,wear=110)
    finish('screw paint','#566475',.38,.14,wear=170)
    finish('pitted','#6c6d6d',.41,.71,wear=194)
    tooth('screw paint',2121,98,.24)
    tooth('pitted',2780,75,.28)
    finish('nickel','#aaa596',.31,.81,wear=89)
    finish('varnish','#752e24',.45,.08,wear=167)
    finish('old lacquer','#683227',.54,.08,wear=114)
    finish('lacquer edge','#9d5740',.45,.07,wear=188)
    finish('rubbed','#777f87',.26,.36,wear=130)
    finish('stamp','#4a525e',.51,.05,wear=218)
    finish('stamp ghost','#5c6671',.47,.08,wear=168)
    tooth('nickel',3080,58,.28,(.28,1,1))
    tooth('varnish',1260,78,.19)
    tooth('chromate',2293,46,.18)
    rail_enamel()

def rail_enamel():
    # Broken gloss at the screwdriver seat, with a burnished high spot down
    # the rolled edge. This batch's origin is the centre of the scale.
    paint=finish('rail','#676f78',.435,.10,wear=41)
    t=M['rail'].node_tree
    tooth('rail',1780,97,.25)
    v=t.nodes.new('ShaderNodeTexCoord').outputs['Object']
    dist=t.nodes.new('ShaderNodeVectorMath')
    dist.operation='DISTANCE'
    t.links.new(v,dist.inputs[0])
    dist.inputs[1].default_value=(.02288,-.10449,.0185)
    x=t.nodes.new('ShaderNodeSeparateXYZ')
    t.links.new(v,x.inputs[0])
    def mul(a,b): return craft._math(t,'MULTIPLY',a,b)
    def sub(a,b): return craft._math(t,'SUBTRACT',a,b)
    def add(a,b): return craft._math(t,'ADD',a,b)
    def sat(a): return craft._math(t,'ADD',a,0.,clamp=True)
    spots=craft._noise(t,213.,4.3,1.3,coords=v).outputs['Fac']
    shoulder=sat(add(mul(sub(x.outputs[0],.02705),735.),mul(sub(spots,.44),2.2)))
    annulus=sat(add(mul(sub(.00557,dist.outputs['Value']),1125.),mul(sub(spots,.51),1.83)))
    rub=sat(add(mul(sub(.012,dist.outputs['Value']),121.),mul(sub(spots,.51),2.3)))
    band=add(mul(rub,.11),mul(shoulder,.156))
    rough=paint.inputs['Roughness']
    basecol=paint.inputs['Base Color']
    t.links.new(add(sub(craft._source(t,rough,'VALUE'),band),mul(.194,annulus)),rough)
    c=craft._mix_color(t,band,craft._source(t,basecol),shared._linear('#889398'))
    c=craft._mix_color(t,mul(annulus,.69),c,shared._linear('#383535'))
    t.links.new(c,basecol)


def axes(s):
    return Matrix(((s*sin(base.CANT),cos(base.CANT),0),(0,0,1),
                   (cos(base.CANT),-s*sin(base.CANT),0))).transposed()

def rotate(x,y,a):
    return x*cos(a)-y*sin(a),x*sin(a)+y*cos(a)

def polar(r,a):
    return r*sin(a),r*cos(a)

def circle(x,y,r,n=48,a=0):
    return [(x+r*cos(a+i*tau/n),y+r*sin(a+i*tau/n)) for i in range(n)]

def rect(x,y,w,h,r=0,n=3,a=0):
    pts=[]
    for i,(dx,dy) in enumerate(((1,-1),(1,1),(-1,1),(-1,-1))):
        for j in range(n+1 if r else 1):
            b=(i-1+j/n)*pi/2
            px=dx*(w/2-r)+r*cos(b)
            py=dy*(h/2-r)+r*sin(b)
            u,v=rotate(px,py,a) if a else (px,py)
            pts.append((x+u,y+v))
    return pts

def glyph(char,res):
    """Triangulate a character from Blender's built-in font once per weight."""
    if (char,res) not in GLYPHS:
        data=bpy.data.curves.new('FLIGHT_type','FONT')
        data.body=char
        data.resolution_u=res
        data.fill_mode='FRONT'
        ob=bpy.data.objects.new('FLIGHT_type',data)
        C.objects.link(ob)
        dg=bpy.context.evaluated_depsgraph_get()
        o=ob.evaluated_get(dg)
        me=o.to_mesh()
        pts=[(p.co.x,p.co.y) for p in me.vertices]
        fs=[p.vertices[:] for p in me.polygons if p.area>1e-10]
        GLYPHS[char,res]=(pts,fs)
        o.to_mesh_clear()
        bpy.data.objects.remove(ob,do_unlink=True)
        bpy.data.curves.remove(data)
    return GLYPHS[char,res]

class Batch:
    def __init__(self,s,name,u=0,h=0,d=0):
        self.s=s
        self.name='FLIGHT_'+('R_' if s>0 else 'L_')+name
        self.loc=base.side(s,u/1000,h/1000,d/1000)
        self.rot=axes(s)
        self.v=[]
        self.f=[]
        self.materials={}
        self.mi=[]
        self.smooth=[]

    def emit(self,parent=None):
        m=bpy.data.meshes.new(self.name)
        m.from_pydata(self.v,[],self.f)
        for k in self.materials: m.materials.append(M[k])
        m.polygons.foreach_set('material_index',self.mi)
        m.polygons.foreach_set('use_smooth',self.smooth)
        m.update()
        o=bpy.data.objects.new(self.name,m)
        C.objects.link(o)
        if parent is None:
            o.location=self.loc
            o.rotation_euler=self.rot.to_euler()
        else:
            o.parent=parent
            o.location=self.rot.transposed()@(self.loc-parent.location)
        return o

    def row(self,points):
        start=len(self.v)
        self.v.extend((x*.001,y*.001,z*.001) for x,y,z in points)
        return list(range(start,len(self.v)))

    def loop(self,xy,z):
        return self.row((x,y,z) for x,y in xy)

    def face(self,idx,k,smooth=False):
        self.f.append(tuple(idx))
        self.mi.append(self.materials.setdefault(k,len(self.materials)))
        self.smooth.append(smooth)

    def bridge(self,A,B,k,smooth=False,closed=True,skip=None):
        assert len(A)==len(B)
        for i in range(0 if closed else 1,len(A)):
            if i!=skip: self.face((A[i-1],A[i],B[i],B[i-1]),k,smooth)

    def ink(self,k,xy,z):
        self.face(self.loop(xy,z),k)

    def solid(self,k,xy,z0,z1,smooth=False):
        a,b=self.loop(xy,z0),self.loop(xy,z1)
        self.bridge(a,b,k,smooth)
        self.face(reversed(a),k)
        self.face(b,k)

    def plate(self,k,x,y,w,h,z0,z1,r=1.5,b=.42,n=3,a=0):
        b=min(b,(z1-z0)*.46,w*.21,h*.21)
        outline=rect(x,y,w,h,r,n,a)
        if not b:
            self.solid(k,outline,z0,z1)
            return
        bot=self.loop(outline,z0)
        mid=self.loop(outline,z1-b)
        top=self.loop(rect(x,y,w-2*b,h-2*b,max(.03,r-b) if r else 0,n,a),z1)
        self.bridge(bot,mid,k,bool(r))
        self.bridge(mid,top,k,bool(r))
        self.face(reversed(bot),k)
        self.face(top,k)

    def turn(self,k,x,y,profile,n=48,caps=True,a=0,smooth=True):
        """Axial section from the outer wall to the inner lip. Optional material per span."""
        prev=None
        for r,z,*tag in profile:
            loop=self.loop(circle(x,y,r,n,a),z)
            if prev is not None:
                self.bridge(prev,loop,tag[0] if tag else k,smooth)
            elif caps:
                self.face(reversed(loop),k)
            prev=loop
        if caps: self.face(prev,k)

    def disc(self,k,x,y,r,z0,z1,n=48,b=.25):
        b=min(b,.48*(z1-z0),r*.4)
        pr=[(r,z0),(r,z1-b)]
        if b: pr.append((r-b,z1))
        self.turn(k,x,y,pr,n)

    def line(self,k,x,y,xx,yy,w,z):
        dx,dy=xx-x,yy-y
        f=w/(2*hypot(dx,dy))
        a,b=-f*dy,f*dx
        self.ink(k,[(x-a,y-b),(xx-a,yy-b),(xx+a,yy+b),(x+a,y+b)],z)

    def text(self,k,body,x,y,h,z,a=0,res=2,aspect=1):
        """Proportional legends, tabular figures, in millimetres of cap height."""
        def width(ch):
            if ch in '.,· ': return .41
            if ch.isdigit(): return .81
            points,_=glyph(ch,res)
            xs=[q[0] for q in points]
            return (max(xs)-min(xs))*1.4+.125
        steps=[width(ch)*h*aspect for ch in body]
        left=-sum(steps)*.5
        for ch,step in zip(body,steps):
            if ch!=' ':
                pts,fs=glyph(ch,res)
                xs=[p[0] for p in pts]
                cx=(min(xs)+max(xs))*.5
                def vertex(u,v):
                    x0=(u-cx)*h*1.4*aspect+left+step/2
                    y0=(v*1.4-.49)*h
                    X,Y=rotate(x0,y0,a)
                    return (x+X,y+Y,z)
                ids=self.row(vertex(*p) for p in pts)
                for f in fs: self.face([ids[i] for i in f],k)
            left+=step

def nick(b,x,y,dx,dy,w,z,k='scuff',lip='exposed',bow=.12,n=16):
    """Tool slip. Vary both edges, thin at each end with one raised burr."""
    nx,ny=-dy/hypot(dx,dy),dx/hypot(dx,dy)
    path=[]
    for i in range(n+1):
        t=i/n
        wave=bow*4*t*(1-t)+w*RNG.uniform(-.124,.124)
        half=w*.5*RNG.uniform(.64,1.24)*sin(.07+3*t)**.68
        path.append((x+dx*t+wave*nx,y+dy*t+wave*ny,half))
    def rail(f,h):
        return b.row((u+f*nx*r,v+f*ny*r,z+h) for u,v,r in path)
    b.bridge(rail(-1,0),rail(.47,.018),k,False,False)
    if lip: b.bridge(rail(.47,.018),rail(1,.013),lip,False,False)

def freckle(b,k,x,y,z,w,h,n=12):
    path=[]
    for i in range(n):
        a=tau*i/n
        s=RNG.uniform(.54,1.)
        path.append((x+w*cos(a)*s,y+h*sin(a)*s))
    b.ink(k,path,z)

# Abrasions along the rolled edge of the right incidence channel.
# Each profile gives (ordinate in mm from centre, distance worn in
# from the corner). Shallow skid, fleck of primer and spanner strike.
LOSSES=(
    (-39.6,27.96,1.,[(-3.25,0),(-2.67,.15),(-1.41,.31),(-1.18,.56),
                      (-.53,.63),(-.36,.37),(.77,.27),(1.54,.21),(2.21,0)]),
    (-81.9,27.59,.65,[(-.61,0),(-.35,.35),(-.09,.39),(.18,.24),(.52,0)]),
    (-96.89,27.81,1.,[(-1.43,0),(-.96,.18),(-.78,.69),(-.45,.77),
                      (-.15,1.21),(.13,1.36),(.57,.92),(.76,.57),(1.1,.61),(1.49,0)]),
)

def worn_rail(b):
    """Real depressions in the paint, continuing over the radius of the lip.
    Replace the long flat span and its three outer fillets on this side."""
    rng=random.Random(SEED+446)
    profile=[(16.5,18.5),(27.4,18.5),(27.69,18.47),(28.06,18.37),
             (28.39,18.06),(28.5,17.7)]
    # A small roll in the stoved paint at the outside corner. The inside
    # and outside mating edges retain their exact section.
    def rolled(u,v,z):
        if u<=26.9 or u>=28.5 or abs(v)>109: return z
        # Elliptical shoulder of the press tool. The baked film builds
        # unevenly around the radius, most noticeably at a grazing angle.
        width=1.09+.075*sin(v*.51)+.13*cos(v*.218)+.021*sin(v*2.137)
        f=max(0.,1.-(28.5-u)/width)
        weight=max(0.,sin(pi*(u-26.9)/1.6))**1.21
        rise=.010*sin(2.12*v+u)+.005*cos(2.83*v-u*2.3)
        return 17.7+.8*sqrt(max(0.,1-f*f))+weight*rise
    def interp(t,pts):
        for (x0,v0),(x1,v1) in zip(pts,pts[1:]):
            if t<=x1: return v0+(t-x0)*(v1-v0)/(x1-x0)
        return pts[-1][1]
    def span(y,centre=0,width=0,depth=0):
        # 50 micron grid in the damaged patches only. Boundary samples
        # stay on the case section so adjacent strips meet without a gap.
        points=[]
        weights=[]
        for u in [16.5,25.62]+[25.72+.06*i for i in range(29)]+[
                27.46,27.52,27.58,27.64,27.69,27.76,27.82,27.88,
                27.94,28.,28.06,28.14,28.22,28.3,28.39,28.439,28.47,28.49,28.5]:
            v=y
            if abs(y)>109:
                v*=min(1,(101.55+(u-16.5)*8.35/10.9)/109.9)
            elif width and 25.62<u<28.39:
                if u not in (27.4,27.69,28.06):
                    u+=rng.uniform(-.021,.021)
                v+=rng.uniform(-.021,.021)
            z=rolled(u,v,interp(u,profile))
            d=min(u-centre+width,centre+min(width*.47,.37)-u)+rng.uniform(-.062,.062)
            wear=0
            if width and d>-.10:
                wear=depth*min(1,max(0,(d+.033)*7.1))
                z+=.011*max(0,1-abs(d+.036)*16)
                z-=wear*(.083+rng.uniform(-.013,.009))
            points.append((u,v,z))
            weights.append(wear)
        return b.row(points), weights

    strips=[span(-109.9)]
    def fill(to_y):
        start=max(-101.55,b.v[strips[-1][0][-1]][1]*1000)
        if start>=-26.: return
        end=min(-26.,to_y)
        n=round((end-start)/.72)
        for j in range(1,n):
            strips.append(span(start+(end-start)*j/n))
    for y0,x0,depth,outline in sorted(LOSSES[:N_CHIPS]):
        start,end=outline[0][0],outline[-1][0]
        fill(y0+start-.12)
        strips.append(span(y0+start-.12))
        n=round((end-start)/.057)
        for j in range(n+1):
            dy=start+(end-start)*j/n
            w=interp(dy,outline) if j and j<n else 0.
            strips.append(span(y0+dy,x0+.070*sin(6*dy)+.038*sin(11*dy),
                               w*rng.uniform(.91,1.09),depth))
        strips.append(span(y0+end+.12))
    fill(109.9)
    strips.append(span(109.9))
    for (A,u),(B,v) in zip(strips,strips[1:]):
        for j in range(1,len(A)):
            depth=.25*(u[j-1]+u[j]+v[j-1]+v[j])
            mat='rail'
            if depth>.10: mat='scuff'
            if depth>.38: mat='chromate'
            if depth>.84: mat='exposed'
            b.face((A[j-1],A[j],B[j],B[j-1]),mat,True)

def socket_wear(b):
    # A couple of fine trails through the wax and below the paint.
    nick(b,19.46,-29.74,5.53,-6.38,.099,18.522,'wiped','scuff',.14)
    nick(b,21.62,-31.93,3.77,-4.3,.046,18.524,'prime',None,.051)
    nick(b,20.13,-58.69,2.73,-2.65,.061,18.494,'wiped','scuff',-.19)
    nick(b,20.49,-59.23,.86,-1.1,.041,18.504,'prime',None,-.03)
    # Fine lines where the driver slipped, fading to a hair at the far end.
    nick(b,25.4,-100.81,-6.28,6.29,.128,18.526,'scuff','prime',-.34)
    nick(b,24.19,-99.19,-2.60,2.70,.084,18.545,'wiped','exposed',-.012)
    nick(b,25.55,-100.83,-2.75,3.22,.053,18.526,'scuff',None,-.22)
    for radius,a0,a1,w in ((5.19,.97,1.86,.136),(5.44,1.50,2.05,.095),
                           (5.69,3.42,4.38,.067),(5.09,4.34,4.68,.082)):
        xx=22.88+radius*cos(a0)
        yy=-104.49+radius*sin(a0)
        ex=22.88+radius*cos(a1)
        ey=-104.49+radius*sin(a1)
        nick(b,xx,yy,ex-xx,ey-yy,w,18.537,'scuff','wiped',-radius*(1-cos((a1-a0)/2)))
    for i in range(31):
        x=RNG.uniform(17.3,26.9)
        y=RNG.uniform(-101.,-21.)
        freckle(b,RNG.choice(('scuff','wiped')),x,y,18.517,RNG.uniform(.04,.11),RNG.uniform(.05,.17),7)
    for x0,y0 in ((26.47,-97.3),(26.91,-40.9)):
        for i in range(11):
            k=RNG.choice(('prime','scuff','wiped','scuff'))
            freckle(b,k,x0-RNG.random()**2*1.4,y0+RNG.gauss(-.4,.63),
                    18.528+i*.001,RNG.uniform(.025,.105),RNG.uniform(.056,.19),8)
    # Dust along the putty line in the lower channel.
    for i in range(63):
        x=RNG.uniform(-15,12)
        y=RNG.gauss(-101.61,.18)
        freckle(b,'dust',x,y,16.43,RNG.uniform(.12,.35),RNG.uniform(.08,.23),6)
    for j in range(4):
        xx=RNG.uniform(-11,6)
        nick(b,xx,-100.96,3.14,.64,.086,16.38,'dust',None,.45)

def crease(b,rng,k,path,w):
    """Tapered scraps and dry fibres. The ends bend back into the seal."""
    v0,v1=[],[]
    for i,(x,y,z) in enumerate(path):
        x0,y0,_=path[max(i-1,0)]
        x1,y1,_=path[min(i+1,len(path)-1)]
        weight=(.1+.9*max(0.,sin(pi*i/(len(path)-1)))**.41)*rng.uniform(.71,1.17)
        f=.5*w*weight/max(.00001,hypot(x1-x0,y1-y0))
        dx,dy=f*(y1-y0),-f*(x1-x0)
        v0.append((x+dx,y+dy,z))
        v1.append((x-dx,y-dy,z+w*.27))
    b.bridge(b.row(v0),b.row(v1),k,False,False)

def seat_edge(b):
    """Wool packing at the back of the incidence bezel. Stay well inside
    the 63 mm socket boundary, including the few bits of trapped lint."""
    rng=random.Random(SEED+671)
    roll=[]
    n=182
    for i in range(n+1):
        y=-110+88*i/n
        fold=.09*sin(.57*y)+.044*sin(1.67*y)+rng.uniform(-.05,.05)
        x=29.41+fold
        z=16.99-.16*cos(.32*y)+rng.uniform(-.064,.055)
        loop=b.row([(28.37,y,z-.4),(28.69,y,z+.04),(x-.2,y,z+.12),
                    (x,y,z),(x+.14,y,z-.47),(x+.17,y,7.1)])
        if roll:
            for j in range(1,len(loop)):
                b.face((roll[j-1],roll[j],loop[j],loop[j-1]),'felt' if j<4 else 'seal',True)
        roll=loop
    for start,end in ((-107,-104.3),(-99.5,-90.3),(-88.4,-86.7),(-73,-71.5),
                      (-66.3,-60.2),(-51.3,-43.1),(-38.4,-34)):
        for i in range(round((end-start)*4)):
            y=rng.uniform(start,end)
            x=28.61+rng.random()**2*.69
            z=17.15-.16*cos(.32*y)+rng.uniform(-.02,.055)
            path=[(x+rng.uniform(-.082,.077),y+j*.073,z-.04*j*j) for j in (-2,-1,0,1,2)]
            crease(b,rng,rng.choice(('scuff','dust','edge','felt')),path,rng.uniform(.042,.147))
        y=rng.uniform(start,end)
        path=[]
        stretch=rng.uniform(.4,1.8)
        phase=rng.uniform(.15,2.94)
        for i in range(17):
            t=i/16
            x=28.48+sin(t*pi)*(.57+.36*sin(phase+7*t))+.061*sin(t*10)
            v=y+t*1.59*stretch+.14*cos(6*t+phase)
            path.append((x,v,17.08-.16*cos(.32*y)+sin(pi*t)*.45))
        crease(b,rng,rng.choice(('prime','dust','scuff')),path,rng.uniform(.029,.056))
    # Last few hairs of the polishing scratches stop short of the big chip.
    for x,y,dx,dy,w in ((19.72,-58.56,2.26,-2.32,.046),
                        (20.51,-59.43,2.64,-2.17,.050),
                        (21.86,-60.52,1.39,-1.06,.032),
                        (25.97,-91.25,.82,-2.84,.066),
                        (26.18,-91.85,.43,-1.37,.036)):
        path=[(x+dx*t+.11*sin(3*t),y+dy*t-.05*sin(6*t)+rng.uniform(-.018,.018),
               18.511+rng.uniform(-.012,.014)) for t in (i/20 for i in range(21))]
        crease(b,rng,'rubbed',path,w)
    # Nicks in small groups, most only a few tenths of a millimetre.
    # The pale core is exposed metal below the ochre primer.
    for x0,y0,n in ((26.94,-96.23,5),(27.25,-81.95,2),(27.23,-39.9,4),
                    (20.38,-99.7,3),(26.13,-100.78,3)):
        for j in range(n):
            x=x0-rng.random()**1.76*1.4
            y=y0+rng.gauss(0,.91)
            w=rng.uniform(.039,.166)
            h=rng.uniform(.079,.316)
            path=[(x+w*rng.uniform(.53,1.29)*cos(tau*i/11),
                   y+h*rng.uniform(.44,1.34)*sin(tau*i/11)) for i in range(11)]
            bed=b.loop(path,18.501)
            upper=b.loop([(x+(a-x)*.80,y+(c-y)*.82) for a,c in path],18.538)
            b.bridge(bed,upper,'scuff')
            b.face(upper,'chromate' if j%2==0 else 'wiped')
            if j==0:
                b.ink('exposed',[(x+(a-x)*.38,y+.031+(c-y)*.55) for a,c in path],18.545)
    # A worn round inspection mark on the scale case, with only part of
    # the number left. Deliberately just a trace of old violet stamping ink.
    cx,cy=20.57,-72.64
    for r,w in ((2.32,.186),(1.98,.075)):
        prev=None
        for i in range(181):
            a=i*tau/180
            tint=sin(3*a)+.47*cos(4*a)+rng.uniform(-.23,.52)
            rr=r+.025*sin(a*6)+rng.uniform(-.027,.028)
            weight=w*rng.uniform(.47,1.17)*min(1,max(.05,tint+.91))
            row=b.loop([(cx+rad*cos(a),cy+rad*sin(a)*.944) for rad in (rr,rr+weight)],18.508)
            if prev and tint>-.7:
                b.bridge(prev,row,'stamp' if tint>.9 else 'stamp ghost',False,False)
            prev=row
    for path in (((-1.3,.23),(-.72,.66),(-.49,-.88)),((.025,.87),(1.08,.99),(.62,-.74))):
        for (x1,y1),(x2,y2) in zip(path,path[1:]):
            for j in range(18):
                a=j/18
                if rng.random()<.24: continue
                x,y=cx+x1+a*(x2-x1),cy+y1+a*(y2-y1)
                b.line('stamp ghost',x,y,x+(x2-x1)/18,y+(y2-y1)/18,rng.uniform(.075,.20),18.511)

def lacquer(b,x,y,z,angle):
    """Dull witness lacquer follows both sides of a broken meniscus across
    the joint. Its torn ends are raised, as on a screw that has been reset."""
    rng=random.Random(SEED+round(x*133))
    # radial distance, height on the washer, half width of the brush stroke
    dried=x>100
    shade='old lacquer' if dried else 'varnish'
    for patch in (((2.77,1.284,.083),(2.84,1.275,.196),(2.99,1.229,.354),
                   (3.15,1.164,.456),(3.31,1.082,.429),(3.415,.941,.468),
                   (3.455,.834,.356),(3.49,.692,.227),(3.56,.632,.19)),
                  ((3.65,.347,.187),(3.79,.388,.286),(3.88,.471,.527),
                   (3.97,.539,.538),(4.12,.515,.486),(4.23,.417,.575),
                   (4.38,.203,.556),(4.45,.155,.584),(4.69,.049,.482),
                   (4.78,.007,.507),(5.0,.003,.475),(5.16,.004,.312),(5.24,.002,.16))):
        prev=None
        for j,(radius,h,w) in enumerate(patch):
            points=[]
            for i in range(-6,7):
                r=radius+rng.uniform(-.022,.022)
                if j in (0,len(patch)-1): r+=rng.uniform(-.067,.067)
                u=i/6
                # Brush ridges and a dry fork at the thin end.
                if j==0: r+=.104*sin(i*1.87)
                ww=w*(.75 if dried else .94)
                a=angle+(u*ww+.09*(r-4)+rng.uniform(-.049,.049))/r
                lift=(.035+.022*cos(4*r)+.021*sin(7.7*u+3*r))*sqrt(1-u*u)
                d=h+lift+rng.uniform(.011,.042) if abs(i)<6 else h-.026
                points.append((x+cos(a)*r,y+sin(a)*r,z+d))
            loop=b.row(points)
            if prev:
                for i in range(12):
                    if j==1 and i in (0,1,7,8): continue
                    if j==len(patch)-1 and i in (0,4,10,11): continue
                    k=shade if i or j%3 else 'lacquer edge'
                    b.face((loop[i],loop[i+1],prev[i+1],prev[i]),k,True)
            prev=loop
    for i in range(23):
        a=angle+rng.uniform(-.24,.16)
        r=rng.uniform(4.26,5.55)
        b.ink('old lacquer',circle(x+r*cos(a),y+r*sin(a),rng.uniform(.017,.092),7),
              z+max(.009,(4.76-r)*.75))

def head_scuffs(b,x,y,z,a):
    # Scrubbed metal arcs and tool lines, seated on the two cheeks.
    rng=random.Random(SEED+round(x))
    def point(t,r):
        d=1.459-.015*(r-.51)**2-.066*max(0,r-1.8)**2
        return x+r*cos(a+t),y+r*sin(a+t),z+d
    for group in range(6):
        start=rng.uniform(.42,2.28)+pi*(group%2)
        r0=rng.uniform(1.79,2.51)
        for j in range(3):
            path=[]
            radius=r0+rng.uniform(-.13,.19)
            span=rng.uniform(.17,.61)
            for i in range(25):
                t=i/24
                u,v,d=point(start+t*span,radius-.11*sin(t*3)+rng.uniform(-.014,.014))
                path.append((u,v,d+rng.uniform(-.016,.011)))
            crease(b,rng,rng.choice(('edge','polish','pitted','pitted')),path,rng.uniform(.024,.065))
    for j in range(57):
        theta=rng.uniform(.52,2.51)+pi*(j%2)
        u,v,d=point(theta,rng.uniform(1.36,2.49))
        b.ink(rng.choice(('pitted','grease','scuff','blued')),circle(u,v,rng.uniform(.019,.077),7),d)

def captive(b,x,y,z):
    """Rolled washer around a slotted captive head. Two segments cut to
    the bottom of the driver slot so that a real highlight crosses it."""
    n=72
    a=RNG.uniform(.12,pi-.1)
    restored=x>100 and y<-60
    head='nickel' if restored else 'oxide'
    worn=b.s>0 and x<60
    if worn or restored:
        lacquer(b,x,y,z,2.06 if worn else 2.72)
        head_scuffs(b,x,y,z,a)
    if worn:
        rng=random.Random(SEED+279)
        # The overspray dies into separate droplets at the boundary.
        for i in range(73):
            r=rng.uniform(1.38,3.04)
            t=a+rng.uniform(.96,2.37)
            u,v=x+r*cos(t),y+r*sin(t)
            h=1.459-.015*(r-.51)**2-.066*max(0,r-1.8)**2
            b.ink('screw paint' if i%3 else 'pitted',circle(u,v,rng.uniform(.016,.096),6),z+h+.018)
        # Traces of greyed sealant held in the outer rim after handling.
        for j in range(47):
            t=rng.uniform(.38,2.9)
            r=rng.uniform(4.33,4.63)
            u,v=x+r*cos(t),y+r*sin(t)
            b.ink('grease' if j%3==1 else 'dust',circle(u,v,rng.uniform(.012,.082),6),
                  z+.076+.356*(4.69-r))
    b.turn('void',x,y,[(4.69,z-.3),(4.69,z+.045),(4.48,z+.145),(3.83,z+.21)],n)
    b.turn('oxide',x,y,[(4.36,z+.01),(4.36,z+.24),(4.23,z+.42),(4.12,z+.5,'steel'),
                         (3.95,z+.53,'steel'),(3.88,z+.45),(3.71,z+.23),(3.68,z+.12,'black')],n,False)
    b.turn('black',x,y,[(3.52,z+.07),(3.52,z+.61,'oxide'),(3.44,z+.86,'oxide')],n)
    # Each cheek of the screw has a dent at the corner loaded by the
    # screwdriver. The shoulders of the slot have lost some of their blueing.
    for sign in (-1,1):
        prev=None
        lip=[[],[]]
        for rad,h in ((3.451,.85),(3.39,.974),(3.32,1.055),(3.16,1.16),
                      (2.96,1.23),(2.78,1.28),(2.56,1.321),(2.3,1.353),
                      (2.11,1.38),(1.98,1.394),(1.87,1.401),(1.77,1.412),
                      (1.64,1.42),(1.47,1.43),(1.14,1.446),(.88,1.454)):
            seat=2.26+.32*sign
            wear=max(0,1-abs(rad-seat)*1.42)
            w1=.386+.238*wear**.68+.022*sin(rad*29)
            w2=.401+.038*sin(rad*4.1)+.092*max(0,1-abs(rad-2.74)*6.1)
            xy=[]
            for i in range(41):
                theta=asin(w1/rad)+(pi-asin(w1/rad)-asin(w2/rad))*i/40
                u,v=rotate(rad*cos(theta)*sign,rad*sin(theta)*sign,a)
                ridge=(.085+.033*cos(22*rad))*wear if i==0 else 0.
                if i==1: ridge=-.019*wear
                xy.append((x+u,y+v,z+h+ridge))
            loop=b.row(xy)
            if prev is not None:
                for j in range(40):
                    k='steel' if rad==3.32 else head
                    if worn and sign==1 and j>22+3*sin(16*rad) and rad<3.32:
                        k='screw paint'
                    if j==0 and wear>.27: k='nickel' if wear>.51 else 'blued'
                    if j==1 and wear>.81: k='pitted'
                    if j==39 and w2>.464: k='steel'
                    b.face((prev[j],prev[j+1],loop[j+1],loop[j]),k,True)
            lip[0].append(loop[0])
            lip[1].append(loop[-1])
            prev=loop
        b.face(loop,head)
        top=lip[1]+lip[0][::-1]
        def ledge(w,h):
            row=[]
            for i in top:
                u,v,d=b.v[i]
                dx,dy=rotate(1000*u-x,1000*v-y,-a)
                du,dv=rotate(dx,sign*w,a)
                row.append((x+du,y+dv,z+h if h else 1000*d-.088))
            return b.row(row)
        mid=ledge(.32,None)
        b.bridge(mid,top,'pitted' if worn else 'blued',False,False)
        b.bridge(ledge(.30,.81),mid,'edge',False,False)
    b.ink('black',rect(x,y,6.88,.718,.19,6,a),z+.865)

def seat_rub(b,x,y,z,r,seed):
    """Spanner-shaped burnish with skips and a small exposed edge.
    Contact wear stays by the screw, on the instrument being removed."""
    rng=random.Random(SEED+seed)
    unit=b.name.rsplit('_',1)[-1]
    def bedded(u,v):
        if unit in ('Airspeed','Altitude'):
            # Stop before the corner cut and the polished rim.
            half=(53 if unit=='Airspeed' else 52)-2.61
            return max(abs(u),abs(v))<half and abs(u)+abs(v)<2*half-16 and hypot(u,v)>49.23
        if unit=='Incidence':
            return abs(u)<27.4 and (abs(u+2.1*b.s)>18.6 or abs(v)>103.8)
        return True
    a=rng.uniform(-pi,pi)
    for g in range(3):
        wide=(.75,.45,.23)[g]
        a0=a+(.0,.11,3.1)[g]
        span=rng.uniform(.84,2.24) if g==0 else rng.uniform(.24,.83)
        prev=None
        for j in range(19):
            t=j/18
            ang=a0+span*t
            rr=r+.05+rng.uniform(-.107,.12)
            thickness=wide*(max(0.,sin(t*pi))**.44)*rng.uniform(.43,1.68)
            path=[(x+h*cos(ang),y+h*sin(ang)) for h in (rr,rr+thickness)]
            row=b.loop(path,z+.022+.009*g) if all(bedded(*p) for p in path) else None
            if prev and row and rng.random()>.086:
                b.bridge(prev,row,('wiped','exposed','scuff')[g],False,False)
            prev=row

def screw(b,x,y,z,r=2.8,bright=False,lift=0):
    """Slotted Japy head with a rebated rim and two independent ground
    cheeks. The black at the bottom of the slot is half a mm deep.
    """
    a=RNG.uniform(0,pi)
    n=24 if r>2.5 else 16
    m='steel' if bright else RNG.choice(('oxide','blued','oxide','edge'))
    # Annular shadow line and chamfer into the well.
    b.turn('void',x,y,[(1.24*r,z-.24),(1.24*r,z+.046),(1.17*r,z+.16,'edge'),
                       (1.04*r,z+.13,'oxide'),(.974*r,z+.05,'black')],n)
    if lift:
        b.turn('pitted',x,y,[(r*.951,z+.068),(r*.975,z+lift+.08),(r*.938,z+lift+.16,'steel')],n,False)
    base_z=z+.09+lift
    b.turn('void',x,y,[(r*.98,z+.048),(r*.98,base_z+.28,m),(r*.965,base_z+.34,m)],n)
    # Continuous, unpainted bottom to the slotted cut.
    b.ink('black',rect(x,y,1.86*r,.26*r,.16,2,a),base_z+.362)
    for side in (-1,1):
        arc_rows=[]
        for radius,width,h in ((.969,.131,.33),(.893,.131,.61),(.749,.155,.764)):
            rr=r*radius
            theta=asin(width/radius)
            pts=[]
            for j in range(n//2):
                u=theta+(pi-2*theta)*j/(n//2-1)
                dx,dy=rotate(side*rr*cos(u),side*rr*sin(u),a)
                pts.append((x+dx,y+dy))
            loop=b.loop(pts,base_z+h)
            if arc_rows:
                b.bridge(arc_rows[-1],loop,m,True,False)
            arc_rows.append(loop)
        bottom,fillet,top=arc_rows
        b.face(top,m)
        b.face((bottom[-1],bottom[0],fillet[0],fillet[-1]),'edge')
        b.face((fillet[-1],fillet[0],top[0],top[-1]),'polish' if bright else m)

def board(s):
    b=Batch(s,'Structure')
    def outer(inset):
        w=BOARD_MM-inset
        return [(s*inset,SILL_MM+inset),(s*w,SILL_MM+inset),
                (s*w,base.side_top(w/1000)*1000-inset),
                (s*inset,base.side_top(inset/1000)*1000-inset)][::s]
    back=b.loop(outer(0),-113)
    edge=b.loop(outer(0),-.6)
    front=b.loop(outer(.6),0)
    b.bridge(back,edge,'edge')
    b.bridge(edge,front,'enamel')
    if s==1:
        u,v,l,t=MACH_HOLE
        def inner(margin,z):
            return b.loop([(u-margin,l-margin),(v+margin,l-margin),
                           (v+margin,t+margin),(u-margin,t+margin)],z)
        ring=inner(.48,0)
        cut=inner(0,-.48)
        rear=inner(0,-113)
        b.bridge(front,ring,'enamel')
        b.bridge(ring,cut,'mask')
        b.bridge(cut,rear,'void')
        b.bridge(rear,back,'edge')
    else:
        b.face(front,'enamel')
        b.face(reversed(back),'edge')
    b.plate('edge',s*BOARD_MM/2,SILL_MM+1,BOARD_MM-1,8,-24,6,1.7,1)
    for i,(u,h) in enumerate(FASTENERS):
        # These four shallower wells used a separate depth draw. Retain
        # that tolerance, independent of the lift of the scale fasteners.
        offset=RNG.uniform(-.036,.021) if i in ((1,5) if s<0 else (0,2)) else 0
        screw(b,s*u,h,offset,4.1)
    b.emit()

def supports(s):
    """Inboard flanges of the horizon and heading instrument cradles."""
    b=Batch(s,'GimbalBrackets')
    for idx,(top,bottom,outboard) in enumerate(((91,-43,190.18),(-60,-150,193.18))):
        x=s*(173.8+outboard)*.5
        y=.5*(top+bottom)
        w=outboard-173.8
        h=top-bottom
        b.plate('tyre',x,y,w+1.5,h+1.1,-.45,2,3.7,.38,6)
        b.plate('edge',x,y,w,h,1.5,6.36,3.7,.27,6)
        b.plate(('screw paint' if s==1 else 'mask') if idx else 'enamel',x,y,w-.64,h-.69,6.0,12.3,3.52,.76,7)
        for j in (-1,1):
            xx,yy=s*(181.3+3.47*idx),y+j*(h/2-10)
            if s==1 and -122<yy<0:
                captive(b,xx,yy,12.3)
            else: screw(b,xx,yy,12.30,3.54)
        if s==1 and idx==1:
            nick(b,175.96,-82.4,3.65,-6.11,.212,12.313,'scuff','prime',.064)
            nick(b,176.24,-83.7,1.95,-3.72,.123,12.319,'scuff','prime',.01)
            # Scrubbing where the plate slipped out of the driver.
            # Long thin flakes by the roll. Almost none on the flat.
            rng=random.Random(2205)
            for j in range(18):
                px=175.05+rng.random()**2*1.22
                py=rng.gauss(-65.43,1.25)
                w=rng.uniform(.044,.133)
                h=rng.uniform(.10,.39) if j else .99
                xy=[]
                for i in range(14):
                    a=i*tau/14
                    t=h*sin(a)*rng.uniform(.62,1.2)
                    xy.append((px+w*cos(a)*rng.uniform(.52,1.44)-.18*t,py+t))
                b.ink(('prime','scuff','scuff','pitted')[j%4],xy,12.309+.001*j)
    b.emit()

def pedal(b,x,index):
    # Link bars terminate in the shadow of the recess. Toe brake and heel
    # stop are raked as one assembly, with slight fore/aft trim difference.
    b.plate('tyre',x,-488,73,356,-28,-16,13,1.9,5)
    b.plate('edge',x,-497,47,319,-18,-10,11,3.4,5)
    b.plate('bake',x,-494,28,309,-11,-7,10,2.3)
    b.plate('oxide',x,-542,24.5,287,-9,6,5,2.3)
    for j in (-1,1):
        b.plate('edge',x+15.27*j,-502,11.7,161,-17,18.2,3.5,2.4)
        b.plate('blued',x+23.5*j,-548,9.8,35.6,-12,21.7,4.33,1.23)
    b.plate('edge',x,-538,89.39,43,6,26.5,9,2.8,6)
    b.plate('oxide',x,-653,108.13,26.66,-8,22.2,8,3.14)
    b.plate('tyre',x,-655.1,119.2,23.6,19.5,36.61,7.2,3.5)
    for j in (-1,1):
        screw(b,x+j*48,-654,36.61,3.1)
        b.plate('scuff',x+j*24,-681,28,57,-16,3.85,8,2.4)
    if index==0:
        # Toe brake rod and nut inside the shallow pressed channel.
        b.turn('collar',x,-362,[(15,-13),(15,-6),(13,-4.5),(11.1,-4,'polish')],32)
        b.turn('oxide',x,-362,[(10.2,-5.1),(10.2,-.8),(8.2,-.2)],6,True,.18,False)
        b.disc('edge',x,-362,5.4,-1,1.36,20)
        b.disc('collar',x,-362,3.8,1.20,1.7,20)
        for i in (-1,1):
            xx=x+i*24.2
            b.plate('oxide',xx,-395,5.76,113.2,-15,-8.8,1.81,.56)
            b.plate('edge',xx,-396,3.61,105.5,-10,-8.33,1.66,.34)
            b.disc('steel',xx,-346,2.19,-9,-6.53,18)
            b.disc('steel',xx,-414,2.03,-9,-6.77,18)
    start=len(b.v)
    b.plate('blued',x,-532,120,158,10,24,13,3.41,5)
    b.plate('edge',x,-532,116.8,156.5,20,26,11.3,2.37,5)
    b.plate('tyre',x,-532,108,144,24,32,9,2.2,5)
    for i in range(9):
        h=-532+(i-4)*14.67
        w=86 if abs(i)==4 else 96
        b.plate('bake',x,h,w,6.47,31.5,36.41,3,1.21,4)
        if index==0 and i<6:
            for _ in range(3):
                t=x+RNG.uniform(-34,13)
                q=RNG.uniform(-1.19,1.19)
                nick(b,t,h+q,RNG.uniform(8,20),RNG.uniform(-1,1),RNG.uniform(.33,.81),
                     36.44,'edge','scuff',.26,6)
    for i in (-1,1):
        for j in (-1,1):
            screw(b,x+47.93*i,-532+j*65.26,32,2.93)
    # Small bottom lip, dents down the side where boots enter.
    b.plate('tyre',x,-603.13,94,11,31.5,44,3.52,1.64,4)
    for i in range(4):
        freckle(b,'wiped',x+b.s*55.96,-515+RNG.uniform(-36,36),26.04,1.18,3.1)
    pivot=Vector((x,-532,23))*.001
    q=Matrix.Rotation(radians(-9.3+index*.76+b.s*.27),3,'X')
    for j in range(start,len(b.v)):
        b.v[j]=tuple(pivot+q@(Vector(b.v[j])-pivot))

def lower_fittings():
    """The louvres and the small dark red fitting under the right instruments.
    Keep the tread and both foot paths free. No added light under the deck."""
    b=Batch(-1,'UnderPanelAir',60,-320)
    b.plate('tyre',0,0,87.6,62.6,-20,-11,5,1.1)
    b.plate('mask',0,0,84,60,-15,-8,4,.88)
    b.plate('void',0,0,65,43,-9,-6.8,2.87,.61)
    for x in (-35.9,35.9):
        for y in (-24,24):
            b.disc('collar',x,y,2.53,-8.42,-6.56,18)
            b.line('bake',x-1.36,y-.7,x+1.36,y+.7,.74,-6.51)
    for j in range(5):
        y=j*7.61-15
        b.plate('edge',0,y,62,3.19,-7.11,.71,1.2,.48)
        b.plate('blued' if j!=3 else 'collar',0,y+1.,60,1.79,.6,1.94,.72,.35)
        b.plate('black',-.71,y-.78,57,1.6,.37,1.86,.55,.63)
    b.plate('oxide',17,-.16,5.69,19.9,-.8,3.1,1.17,.53)
    b.plate('bake',16.85,-.67,5.43,16.76,2.9,6.91,1.14,.64)
    b.line('wiped',16.82,-5.4,16.82,4.12,1.83,6.98)
    b.emit()
    b=Batch(1,'UnderPanelCatch',57,-322)
    b.plate('tyre',0,0,91,72,-20,-11,6,1.23)
    b.plate('mask',0,0,88,70,-16,-6,5,1.24)
    b.plate('enamel',0,0,85,67,-7.1,-4,4,.73)
    for x in (-35,35):
        for y in (-26.6,26.6):
            b.disc('blued',x,y,3.41,-4.1,-2.4,24)
            b.disc('steel',x,y,2.78,-2.61,-2.08,24)
            b.line('edge',x-1.97,y+.51,x+1.97,y-.51,.87,-2)
    b.turn('edge',3,1,[(25.94,-4.27),(25.94,-2.44),(24.94,-1.72),
                        (23.82,-1.24,'collar'),(22.51,-1.51),(21.96,-2.3)],48)
    b.turn('bake',3,1,[(20.45,-3),(20.45,1.8),(18.7,2.77),(14.28,3.09),
                        (12.91,5.26,'steel'),(12.24,7.17,'oxide')],48)
    for j in (-1,1):
        a=.62+j*pi*.5
        b.line('wiped',3+16*cos(a),1+16*sin(a),3+22*cos(a),1+22*sin(a),1.27,3.14)
    b.plate('oxide',3,1,62,17,6.71,10.87,4,1.34,4,.62)
    b.plate('catch',3,1,60.64,16.11,10.53,18.31,3.35,1.75,5,.62)
    b.plate('catch',2.66,1.61,59.01,14.63,17.61,20.13,3.81,.84,4,.62)
    b.turn('oxide',3,1,[(8.32,19.16),(8.32,21),(7.2,21.6,'steel'),
                       (6.85,21.7),(5.99,20.12)],32)
    b.turn('collar',3,1,[(5.85,19),(5.85,22.63),(5.1,23.3)],6,True,.31,False)
    b.disc('pitted',3,1,3.68,23.1,23.83,24)
    b.line('edge',.68,-.47,5.52,2.53,1.07,23.92)
    for j in (-1,1):
        xx=3+j*17.91
        yy=1+j*12.78
        b.turn('oxide',xx,yy,[(4.26,19.6),(4.2,20.6),(3.77,21.45,'collar'),
                              (2.99,21.64),(2.46,21.41),(2.18,20.02,'void')],24)
        b.disc('black',xx,yy,2.64,20.12,20.44,20)
    b.turn('oxide',-34,-13,[(6,-5),(6,1.2),(5.3,2.44,'collar'),(3.33,2.5),
                            (2.4,.2,'void')],24)
    # A little retaining lanyard caught in the lower eye of the handle.
    # The two ends remain pinned while the bottom of the loop settles.
    anchor=b.emit()
    c=Batch(1,'Keeper',57,-322)
    pts=((-14.91,-11.78,20.21),(-14.28,-11.82,24.8),(-13.74,-14.66,26.62),
         (-13.98,-27.,26.29),(-13.91,-46.,23.38),(-14.82,-68.9,20.42),
         (-16.96,-76.11,18.83),(-21.09,-80.79,16.95),(-26.73,-81.38,14.7),
         (-31.92,-77.8,13.2),(-34.22,-71.61,11.93),(-34.75,-52.67,9.1),
         (-34.41,-31,7.89),(-33.92,-16.71,7.36),(-34,-13.5,5.23),(-34,-13,1.15))
    prev=None
    # Interpolating cubic through the ferrules and lower bend.
    p=[Vector(v) for v in (pts[0],*pts,pts[-1])]
    for i in range(1,len(p)-2):
        a,d=p[i],p[i+1]
        u=(d-p[i-1])*.19
        v=(p[i+2]-a)*.19
        for j in range(7 if i==len(p)-3 else 6):
            t=j/6
            h=1-t
            mid=h**3*a+3*h*h*t*(a+u)+3*h*t*t*(d-v)+t**3*d
            tangent=(h*h*u+2*h*t*(d-v-a-u)+t*t*v).normalized()
            side=(Vector((1,0,0))-tangent*tangent.x).normalized()
            up=tangent.cross(side)
            rad=1.89 if i in (3,13) else 1.31
            loop=c.row(mid+rad*(side*cos(jj*tau/9)+up*sin(jj*tau/9)) for jj in range(9))
            if prev: c.bridge(prev,loop,'collar' if i in (3,13) else 'cord',True)
            prev=loop
    cord=c.emit(anchor)
    cord.shape_key_add(name='FLIGHT_Seated')
    slide=cord.shape_key_add(name='FLIGHT_Swing')
    slide.id_data.name='FLIGHT_KeeperKeys'
    slide.slider_min=-1
    for pt in slide.data:
        sag=min(1.,max(0.,(-pt.co.y-.020)/.061))
        pt.co.x+=.0033*sag
        pt.co.z+=.0014*sag*sag
        pt.co.y+=.00016*sag
    for f,w in ((-10,-.28),(3,.72),(16,-.83),(30,.46),(43,-.29),
                (56,.16),(69,-.061),(84,.026),(104,0.)):
        slide.value=w
        slide.keyframe_insert('value',frame=f)
    slide.id_data.animation_data.action.name='FLIGHT_KeeperSwing'

def footwell(s):
    b=Batch(s,'Footwell')
    y=(SILL_MM+FLOOR_MM)/2
    b.plate('boot',s*BOARD_MM/2,y,BOARD_MM,SILL_MM-FLOOR_MM,-110,-18,1.2,1)
    b.plate('edge',s*BOARD_MM/2,SILL_MM-18,BOARD_MM-2,32,-40,-1,3,2)
    b.plate('tyre',s*BOARD_MM/2,SILL_MM-6,BOARD_MM-3,11,-2,4,3,1.06,5)
    for u in (12.43,292.14,552.62):
        screw(b,s*u,SILL_MM-21,-1,3.28)
    for index,u in enumerate(PEDAL_U):
        pedal(b,s*u,index)
    b.emit()
    # Flat inboard return between centre pedestal and the angled section.
    join=Batch(s,'InboardReturn')
    join.rot=axes(1)@Matrix.Rotation(base.CANT,3,'Y')
    w=(base.HALF-base.PED_Y)*1000
    join.plate('boot',-s*(w/2-1.5),y,w+3,SILL_MM-FLOOR_MM,-108,-17,1,1)
    join.plate('edge',-s*(w/2-1.5),SILL_MM-17,w+3,33,-38,-.55,1.9)
    join.emit()

def arc(b,k,r,w,a1,a2,z,x=0,y=0,n=20):
    def path(d):
        return b.loop([(x+d*sin(radians(a1+(a2-a1)*i/n)),y+d*cos(radians(a1+(a2-a1)*i/n))) for i in range(n+1)],z)
    b.bridge(path(r),path(r+w),k,False,False)

def crystal(b,r,z,n,bow,k='glass'):
    # Gently dished crystal and a short ground shoulder at the gasket.
    # The rolled edge can pick up light well off the axis of the camera.
    prev=None
    # Formed mineral glass with a soft shoulder. The sloping portion
    # looks up into the side pane when the centre reflects dark cloth.
    kind=b.name.rsplit('_',1)[-1]
    slope={'Altitude':.038,'Repeat':.025,'Airspeed':.053,'Horizon':.044,
           'Compass':.052}.get(kind,.022)
    roll=slope*r
    if kind=='Horizon': bow*=.57
    power={'Repeat':17,'Altitude':19,'Horizon':12.8}.get(kind,16)
    def rise_at(t): return bow*(1-t*t)+roll*(1-t**power)
    for radial in (.08,.18,.29,.41,.53,.64,.72,.79,.84,.881,.91,.934,.953,.97,.986,1.):
        rise=rise_at(radial)
        loop=b.loop(circle(0,0,r*radial,n),z+rise)
        if prev is None: b.face(loop,k,True)
        else: b.bridge(loop,prev,k,True)
        prev=loop
    if r<43: return
    # Small clusters of grit low on the inside of the gasket. Hairlines
    # follow the curvature, breaking up as they approach the clear centre.
    rng=random.Random(1827+sum(ord(c)*i for i,c in enumerate(b.name)))
    for j in range(29):
        t=rng.uniform(2.25,4.08)
        fr=rng.uniform(.929,.986)
        d=z+rise_at(fr)+.024
        x,y=polar(r*fr,t)
        b.ink(rng.choice(('scuff','dust','edge','prime','edge')),
              circle(x,y,rng.uniform(.065,.238),6),d)
    start=2.24+rng.uniform(-.7,.91)
    for j in range(4):
        a=start+rng.uniform(-.76,.46)
        span=rng.uniform(.10,.29)
        fr=rng.uniform(.68,.90)
        path=[]
        for i in range(16):
            t=i/15
            radial=fr-.037*sin(3*t)
            u,v=polar(r*radial,a+span*t)
            path.append((u,v,z+rise_at(radial)+.015))
        crease(b,rng,'edge' if j%2 else 'scuff',path,rng.uniform(.061,.14))

def octagonal_frame(b,r,half,Z,colour):
    # Flat cover with cut-off corners and a fine witness line beneath.
    def pts(ext,cut,z):
        p=[]
        for i in range(4):
            a=i*pi/2
            p.extend(rotate(*v,a) for v in ((ext,ext-cut),(ext-cut,ext)))
        return b.loop(p,z)
    def cover(x,k,top):
        a=pts(x,16.3,6.95)
        d=pts(x,16.3,top-.55)
        e=pts(x-.61,16.0,top)
        b.bridge(a,d,k)
        b.bridge(d,e,k)
        # The inner edge lands under the retaining ring.
        inner=b.loop([(r+2.06)*Vector((cos(atan2(b.v[i][1],b.v[i][0])),
                                        sin(atan2(b.v[i][1],b.v[i][0])))) for i in e],top)
        # Cap around a round opening. Subdivide the ring at the corners
        # of the exterior profile to avoid long triangles across the face.
        for j in range(len(e)):
            a0=atan2(b.v[e[j-1]][1],b.v[e[j-1]][0])
            a1=atan2(b.v[e[j]][1],b.v[e[j]][0])
            if a1<a0: a1+=tau
            path=b.loop([((r+2.06)*cos(a0+(a1-a0)*t/10),(r+2.06)*sin(a0+(a1-a0)*t/10)) for t in range(1,10)],top)
            b.face([e[j-1],e[j],inner[j],*reversed(path),inner[j-1]],k)
    cover(half-1.18,'edge',Z-.8)
    cover(half-1.98,colour,Z)
    for i in range(8):
        x,y=(half*.35,half-5.13) if i%2==0 else (-half*.35,half-5.13)
        u,v=rotate(x,y,(i//2)*pi/2)
        screw(b,u,v,Z,1.81)
        if ((b.name.endswith('Altitude') and b.s<0) or
            (b.name.endswith('Airspeed') and b.s>0)) and i in (1,2,4,7):
            # Two masks wear along the inboard side of the recessed heads.
            seat_rub(b,u,v,Z,2.12,274+i+13*b.s)
            dx,dy=rotate(-.12,-.064,(i//2)*pi/2)
            path=[(u+j*dx,v+j*dy,Z+.048) for j in range(27) if
                  max(abs(u+j*dx),abs(v+j*dy))<half-2.64]
            crease(b,random.Random(75+i),'pitted',path,.37)

def ring_case(s,name,mount,r,half,colour='mask',n=72,glass=19):
    if s>0: colour={'Airspeed':'refit','Horizon':'slate'}.get(name,colour)
    b=Batch(s,name,*mount)
    w=half*2
    b.plate('tyre',0,0,w,w,-.35,2.5,4.7)
    b.plate(colour,0,0,w-.9,w-.9,2,7,4.3,.85)
    if name in ('Repeat','Airspeed','Altitude'):
        octagonal_frame(b,r,half,glass-2.05,colour)
    else:
        b.turn('bake',0,0,[(r+5.64,6.9),(r+5.6,8.4),(r+5.2,8.9,'edge'),
                    (r+3.88,9.2,colour)],n,False)
    b.turn('edge',0,0,[(r+4.09,7.0),(r+4.07,glass-4.3),
        (r+3.86,glass-3.91,'oxide'),(r+3.85,glass-3.4,'bake'),
        (r+4.12,glass-3,colour),(r+4.12,glass-1.67,colour),(r+3.42,glass-.27,colour),
        (r+2.81,glass+.33,colour),(r+2.02,glass+.49,'edge'),
        (r+.7,glass+.48,'edge'),(r+.13,glass+.32,'oxide'),(r-.06,glass+.08,'bake'),
        (r-.25,glass-.44,'bake'),(r-.64,glass-1.27,'tyre'),
        (r-.84,glass-2,'black'),(r-1.74,8,'black')],n,False)
    b.disc('black',0,0,r-.5,7.1,9,n)
    bow=r*RNG.uniform(.023,.049)
    if name=='Horizon': bow+=.93
    if name=='Airspeed': bow*=1.11
    if name=='Altitude': bow*=.93
    crystal(b,r,glass-.45,n,bow,'worn crystal' if name=='Airspeed' else 'glass')
    if r>=42:
        # The spun retainer is darkened metal. Only its crest is polished.
        b.turn('edge',0,0,[(r+2.17,glass+.37),(r+2.06,glass+.56),
                         (r+1.82,glass+.66,'oxide'),(r+1.54,glass+.68,'blued'),
                         (r+1.29,glass+.60),(r+1.12,glass+.42)],n,False)
        # Opposed pin-wrench seats in the lock ring. Each case was re-seated
        # at a slightly different angle at overhaul.
        a0=radians({'Horizon':61,'Altitude':18,'Repeat':121,'Airspeed':47,
                    'Vario':36,'Compass':116}[name]+11*s)
        for a in (a0,a0+pi):
            u,v=polar(r+1.65,a)
            b.turn('oxide',u,v,[(.717,glass+.39),(.68,glass+.68),(.48,glass+.73),
                                (.42,glass+.705,'black')],20,False)
            b.ink('void',circle(u,v,.45,20),glass+.712)
    for i in (-1,1):
        for j in (-1,1):
            bolt=half-(5.5 if r>36 else 5.12)
            screw(b,i*bolt,j*bolt,7,2.97 if r>36 else 2.48,bright=RNG.random()<.12)
    return b

def ticks(b,r,n,a0,a1,major=5,z=9.1,ink='pearl',w=.63,length=4):
    for j in range(n+int(a1-a0<359.999)):
        a=radians(a0+(a1-a0)*j/n)
        big=j%major==0
        b.line(ink,*polar(r-length*(1 if big else .51),a),*polar(r,a),
               w*(1.52 if big else 1),z)

def needle(b,angle,length,z=12,k='white',w=1.9,tail=9):
    xy=[(-w*.47,-tail),(w*.47,-tail),(w*.61,length*.60),(w*.36,length*.91),
        (0,length),(-w*.36,length*.91),(-w*.61,length*.60)]
    b.solid(k,[rotate(x,y,-angle) for x,y in xy],z,z+.58)
    b.disc('bake',0,0,w*2.1,z-.25,z+1.4,32)
    b.disc('oxide',0,0,w*.76,z+1.35,z+1.66,20)

def knob(b,x,y,z,r=6,k='jade',angle=0):
    if k!='bake':
        seat_rub(b,x,y,z,r+2,round(x*43+y+b.s))
    b.turn('bake',x,y,[(r+2,z-.2),(r+2,z+1.95),(r+1.81,z+2.43),(r+.8,z+3.6),
                       (r+.8,z+7.9),(r+.4,z+8.5)],48)
    b.turn('polish',x,y,[(r+.7,z+7),(r+1,z+7.5),(r+1,z+9.05),(r+.5,z+9.62)],48)
    # Moulded, fluted adjustment cap, with worn crests and a screwdriver slot.
    n=84
    P=None
    for rr,d,fac in ((r-.55,9.25,0),(r+.3,9.99,1),(r+.3,16.97,1),
                     (r,17.67,.72),(r-.7,18.1,.15),(r-1.3,18.15,0)):
        path=[]
        for j in range(n):
            a=tau*j/n+angle
            m=rr+(.28 if j%3==1 else -.16)*fac
            path.append((x+m*cos(a),y+m*sin(a)))
        row=b.loop(path,z+d)
        if P is not None:
            for j in range(n):
                mat=k
                if k!='bake' and j%3==0 and d>16:
                    if j<38 or j>70: mat='high point' if d>17 else 'scuff'
                elif k!='bake' and d>18 and 21*b.s<j<37: mat='old knob'
                b.face((P[j-1],P[j],row[j],row[j-1]),mat,True)
        P=row
    b.face(P,k)
    if k!='bake':
        b.turn(k,x,y,[(4.96,z+18.025),(4.59,z+18.31),(4.17,z+18.35),
                       (3.91,z+18.10,'old knob')],36,False)
    screw(b,x,y,z+18.14,1.54,bright=True)
    if k=='bake':
        u,v=polar(r-1.41,angle)
        b.ink('dim',rect(x+u,y+v,1.4,2.51,.23,3,-angle),z+18.21)

def counter(b,body,x,y,h,z):
    w=h*(len(body)*.86+.3)
    b.plate('edge',x,y,w+1,h*1.46,z-.3,z+.4,.6,.2)
    b.plate('void',x,y,w,h*1.34,z+.37,z+.6,.45,.1)
    b.text('white',body,x,y,h,z+.66,res=5)

def scale_digit(b,digit,x,y,h,z,ink='pearl',weight=.143):
    """An instrument stencil with even line weight around the entire arc."""
    for j,path in enumerate(stencil_paths(digit)):
        drawn(b,[(x+u*h,y+v*h) for u,v in path],h*weight,z+.01*j,ink)

def ias_angle(kts):
    # Expanded approach portion. The hundreds read round to 5 near the
    # lower right and 6 on the left of six o'clock.
    knots=(0,100,200,300,400,500,600,700,800)
    theta=(-66,-8,37,74,109,147,190,229,267)
    j=max(0,min(7,int(kts//100)))
    return radians(theta[j]+(kts-knots[j])/100*(theta[j+1]-theta[j]))

def airspeed(s):
    b=ring_case(s,'Airspeed',IAS_UZ if s>0 else ALT_UZ,45,53,'mask',96)
    for kts in range(0,801,10):
        a=ias_angle(kts)
        big=kts%100==0
        mid=kts%20==0
        r=36.94 if big else (39.1 if mid else 40.55)
        b.line('pearl' if big else 'legend',*polar(r,a),*polar(42.13,a),1.25 if big else .69,9.15)
        if big:
            scale_digit(b,kts//100,*polar(30.85,a),6.5,9.13)
        elif mid:
            b.text('legend',str(kts%100),*polar(36.08,a),2.57,9.12,aspect=.94,res=4)
    b.text('legend','KNOTS',-5.52,-12.7,3.71,9.11,res=5)
    b.text('dim','x 100',-5.52,-19.6,2.88,9.12)
    # Red sliding bug attached to the inside of a rubbed setting ring.
    a=ias_angle(535 if s>0 else 541)
    b.solid('red',[rotate(x,y,-a) for x,y in ((0,32),(3.4,42.44),(-3.4,42.44))],10.96,11.46)
    arc(b,'red',41.8,1.08,153,177,10.74)
    arc(b,'legend',41.93,.61,44,110,10.57)
    case=b
    b=Batch(s,'AirspeedPointer',*(IAS_UZ if s>0 else ALT_UZ))
    a=ias_angle(IAS_KTS if s==1 else IAS_KTS-3)
    needle(b,a,39.8,z=12.6,w=2.37,tail=2)
    # The slightly displaced weights are riveted to the dark blade root.
    def pt(x,y): return rotate(x,y,-a)
    d=.42 if s>0 else -.59
    b.solid('bake',[pt(x,y) for x,y in ((-1.67+d,-15),(1.67+d,-15),(1.47,0),(-1.47,0))],12.25,13.11)
    b.plate('oxide',*pt(d,-12.77),4.56,4.71,13,13.42,.78,.16,a=-a)
    b.disc('brass',*pt(d,-12.52),.91,13.36,13.96,18)
    b.disc('prime',*pt(d,-12.52),.73,13.91,14.03,14,.042)
    pointer=b
    b=case
    b.turn('polish',0,0,[(49.18,16.7),(49.18,17.42),(48.82,18.31)],96,False)
    # A broad area handled by the pilot on the knurled setting collar.
    # Its quiet gloss is split by very fine tool lines.
    rng=random.Random(4436+s)
    prev=None
    for i in range(73):
        t=i/72
        ang=radians((108 if s==1 else 114)+53*t)
        f=max(0.,sin(pi*t))**.67
        r0=1.54-f*rng.uniform(.27,.61)
        r1=1.55+f*rng.uniform(.23,.62)
        path=[]
        for rr in (r0,1.54,r1):
            rise=.710-.68*(rr-1.58)**2
            path.append((*polar(rr+45,ang),19+rise+rng.uniform(-.023,.024)))
        row=b.row(path)
        if prev: b.bridge(row,prev,'polish' if i%7 else 'rubbed',True,False)
        prev=row
    # Irregular bright scuff arcs at the thumb and fingernail travel.
    angle=136.4 if s>0 else 138.1
    for j in range(15):
        rr=RNG.uniform(46.22,46.81)
        aa=angle+RNG.uniform(-13,10)
        k=RNG.choice(('polish','wiped','exposed','prime'))
        span=RNG.uniform(.087,.26)
        length=RNG.uniform(2.1,9)
        # Scar follows the crown, not a plane above the lock ring.
        z=19.718-.65*(rr+.5*span-46.58)**2+.001*j
        arc(b,k,rr,span,aa,aa+length,z,n=9)
    knob(b,41.47,-40.16,16.95,6,'ivory knob' if s>0 else 'old knob')
    for j in range(4 if s==1 else N_SCRATCHES-4):
        x=RNG.uniform(29.3,31.13)
        y=-45.2+RNG.uniform(-1,1)
        nick(b,x,y,RNG.uniform(2.01,4.03),RNG.uniform(-3.41,-2.43),
             RNG.uniform(.275,.47),16.981,'scuff','exposed',RNG.uniform(.11,.4),7)
    p=pointer.emit(b.emit())
    # A little play at cruise, different inertia in the two mechanisms.
    for f,v in ((-13,-.1),(4,.13),(13,-.21),(22,-.33),(34,.16),
                (43,-.04),(57,.28),(66,.14),(80,-.23),(119,-.17),(224,.17)):
        p.rotation_euler.z=radians(v*(1.12 if s>0 else .89))
        p.keyframe_insert('rotation_euler',index=2,frame=f+(2 if s>0 else 0))
    craft._noise_mod(p.animation_data.action.fcurves[0],radians(.24),3.2+.37*s,49+s)

def climb(s):
    b=ring_case(s,'Vario',CLIMB_UZ,42,50,'enamel')
    ticks(b,39,60,-240,60)
    for i in range(-6,7):
        b.text('pearl',str(abs(i)),*polar(30,radians(-90+i*25)),4,9.1)
    b.text('legend','FT / MIN',7,11,3.5,9.1)
    b.text('legend','x 1000',7,-12,2.8,9.1)
    needle(b,radians(-84),36,w=2.25)
    b.emit()

def height_change(f,s):
    # 240 ft/min, matching the rate hand. A small static tolerance in the
    # starboard pressure instrument. The ten-foot wheels have a mild detent.
    return (f-46)*4/base.FPS+(.79 if s>0 else 0.)

def altitude_counter(b):
    """Split window, bevelled tunnel and thin metal flanges on the drums."""
    for j,fig in enumerate(str(ALT_FEET)):
        x=(-21.6,-11.2,.58,10.28,19.98)[j]
        width=(10.05,10.08,9.35,9.34,9.36)[j]
        offset=(.12,-.16,.03,-.18,.11)[j]
        height=10.72 if j<2 else 10.11
        face=('ebonite','phenolic','ebonite','drum','ebonite')[j]
        if j==3:
            # The last zero is fixed. Only the tens wheel has to index
            # during this climb, while the needle moves continuously.
            u,h=ALT_UZ if b.s>0 else IAS_UZ
            tens=Batch(b.s,'AltitudeTens',u+b.s*x,h+offset,-9.32)
            wheel(tens,0,0,0,20,width,face,int(fig),height,'alt print')
        else:
            wheel(b,x,offset,-9.32,20,width,face,int(fig),height,'alt print')
        for sign in (-1,1):
            # Fine turned lip. Pick up just the narrow arc inside the slot.
            d=x+sign*(width*.5-.22)
            prev=None
            for u,r in ((-.14,19.95),(-.09,20.06),(.08,20.083),(.14,19.94)):
                row=b.row((d+u,offset+r*sin(.023*i),-9.32+r*cos(.023*i)) for i in range(-16,17))
                if prev: b.bridge(row,prev,'oxide' if u<0 else 'edge',True,False)
                prev=row
    # Shallow faceted reveal with a deeper centre stile after thousands.
    for x,w in ((-16.4,20.73),(10.28,29.23)):
        prev=None
        for grow,z,k in ((.41,9.21,'void'),(0,11.24,'black'),(.27,11.59,'oxide'),
                         (.48,11.77,'edge'),(.73,11.77,'black')):
            row=b.loop(rect(x,0,w+2*grow,11.57+grow*2,.35+grow,5),z)
            if prev: b.bridge(row,prev,k)
            prev=row
    for sign in (-1,1):
        b.plate('black',-.88,sign*8.34,53.87,3.72,8.77,11.44,.64,.21)
    b.plate('edge',-5.415,0,1.19,13.15,8.88,11.71,.24,.12)
    b.plate('black',-5.39,0,.80,11.92,11.61,11.86,.21,.09)
    b.line('pearl',-25.87,-7.81,14.8,-7.81,.82,11.56)
    return tens

def altimeter(s):
    # On the port board the altitude window sits to the right of the horizon,
    # as in the original panel photograph. Same clockwise dial and all lettering.
    b=ring_case(s,'Altitude',ALT_UZ if s>0 else IAS_UZ,45,52,'enamel',96)
    ticks(b,42.35,20,0,360,2,w=.87,length=5.35)
    for i in range(10):
        scale_digit(b,i,*polar(32.16,radians(36*i)),6.35,9.13,weight=.151)
    b.text('pearl','Ft',-.3,-13.16,5.36,9.11,res=6,aspect=1.2)
    tens=altitude_counter(b)
    counter(b,'1013.2',0,-22.48,4.39,9.1)
    b.text('dim','mb',14.7,-22.47,2.35,9.12,res=5)
    # A clear pointer carrier passes over the counter. Only a blackened
    # spine and the cream tip are opaque. Read hundreds around the outside.
    case=b
    b=Batch(s,'AltitudePointer',*(ALT_UZ if s>0 else IAS_UZ))
    a=tau*(ALT_FEET%1000)/1000
    def ptr(x,r): return rotate(x,r,-a)
    b.plate('clear arm',*ptr(0,12.8),4.23,31.03,12.38,12.97,1.71,.23,6,-a)
    b.turn('clear arm',0,0,[(3.5,12.23),(3.56,13.13),(3.31,13.46),(2.94,13.53),
                             (2.72,13.25),(2.66,12.28)],56,False)
    for side in (-1,1):
        b.line('blued',*ptr(side*1.90,3.1),*ptr(side*1.90,28),.18,13.02)
    b.solid('oxide',[ptr(x,y) for x,y in ((-1.67,12),(1.67,12),(1.90,29),(-1.90,29))],12.92,13.21)
    b.line('bake',*ptr(0,13.5),*ptr(0,28),1.75,13.24)
    b.disc('polish',*ptr(0,14.4),.65,13.18,13.42,24,.09)
    b.solid('white',[ptr(x,y) for x,y in ((-2.2,26.7),(2.2,26.7),(2.01,32),(.66,34.2),(.42,42),
                                          (-.42,42),(-.66,34.2),(-2.01,32))],13.12,13.67)
    knob(case,-40.93*s,-40.57,16.95,6.14,'old knob' if s>0 else 'jade')
    seat=case.emit()
    p=b.emit(seat)
    q=tens.emit(seat)
    for f in range(-5,223,3):
        gain=height_change(f,s)
        # A slightly stiffer detent than the steady motion of the hand.
        tenths=gain*.1
        phase=tenths%1
        throw=max(0.,min(1.,(phase-.42)/.48))
        q.rotation_euler.x=(tenths-phase+throw*throw*(3.-2.*throw))*tau*.1
        q.keyframe_insert('rotation_euler',index=0,frame=f)
    for f in (-8,224):
        p.rotation_euler.z=-height_change(f,s)*tau/1000
        p.keyframe_insert('rotation_euler',index=2,frame=f)
    fc=p.animation_data.action.fcurves[0]
    for key in fc.keyframe_points: key.interpolation='LINEAR'
    craft._noise_mod(fc,radians(.17),4.26+.4*s,27+s)

def gyro_index(b):
    """Fixed miniature aircraft, on two trunnions across the front of the ball."""
    for sign in (-1,1):
        b.plate('bake',sign*53.1,0,10.6,9.7,18.7,30.3,1.9,.53)
        b.plate('edge',sign*52.74,0,11.2,7.8,27.43,30.56,1.23,.24)
        b.plate('bake',sign*45,0,21.8,4.35,28.7,31.01,.85)
        b.disc('blued',sign*51.48,0,2.24,30.46,31.42,28)
        b.disc('steel',sign*51.48,0,1.37,31.4,31.95,24)
        b.line('black',sign*51.48-.95,-.6,sign*51.48+.95,.6,.53,32.01)
        b.plate('black',sign*20,0,37.2,4.2,30.12,31.44,.78)
        b.plate('pointer',sign*20,0,33.44,2.87,31.36,32.08,.41,.18)
        b.line('legend',sign*5.67,1.03,sign*35.78,1.03,.42,32.115)
        b.disc('oxide',sign*37.68,0,2.12,30.97,32.22,24)
        b.disc('brass',sign*37.68,0,.88,32.13,32.39,20)
    # Recessed ochre chevron and the two paler wing roots.
    b.solid('bake',[(-10,-9.16),(10,-9.16),(1.35,1.9),(-1.35,1.9)],30.79,31.83)
    b.solid('pointer',[(-8.83,-8.07),(8.83,-8.07),(.83,1.49),(-.83,1.49)],31.76,32.21)
    for i in (-1,1):
        b.ink('pearl',[(i*u,v) for u,v in ((5.23,-8),(9.38,-8),(2.88,-.4),(1,-.4))][::i],32.25)
    b.solid('brass',[(-1.36,-8.34),(1.36,-8.34),(.85,-1.65),(-.85,-1.65)],32.19,32.54)
    b.turn('oxide',0,0,[(5.12,30.96),(5.18,32.33),(4.78,32.83,'blued'),
                        (4.12,33.13,'steel'),(3.66,33.11),(3.12,32.65,'bake')],56,False)
    b.disc('bake',0,0,3.25,32.43,32.94,40)
    b.disc('oxide',0,0,2.27,32.85,33.22,32)
    b.disc('pearl',0,0,1.17,33.18,33.43,28,.11)
    # Slightly different trim on the copilot's director vanes. Their
    # bearing and bind at the lower end remain behind the front ring.
    trim_start=len(b.v)
    # Off-centre director cue vanes viewed against the spherical card.
    b.plate('bake',-6.41,5.62,1.24,95.3,29.87,30.1,.36,.1,3,-.119)
    b.plate('blued',-6.41,5.62,1.02,95.1,30.04,30.41,.27,.12,3,-.119)
    for j in range(13):
        h=6.5*j-36.57
        b.line('scuff',-7.08+h*.1196,h,-6.78+h*.1196,h+2.54,.55,30.43)
    b.plate('bake',-.64,53.15,6.14,6.01,24,30.64,1.36,.36)
    b.disc('oxide',-.64,53.26,1.79,30.37,30.97,28)
    b.disc('steel',-.64,53.26,.66,30.82,31.12,20,.1)
    b.solid('bake',[(-19.45,-44.9),(-8.31,-47.27),(-8.31,-38.01)],29.84,30.58)
    b.solid('pointer',[(-18.15,-44.62),(-8.96,-46.35),(-8.96,-38.93)],30.49,30.85)
    if b.s==1:
        for j in range(trim_start,len(b.v)):
            x,y,z=b.v[j]
            b.v[j]=(x+(.053-y)*.033,y,z)
    b.plate('pointer',34.47,-16.18,32.6,1.42,29.12,29.47,.49,.11,3,-.48)
    b.plate('oxide',48.05,-23.41,9.8,4,19,29.71,.8,.21,3,-.48)

def inclinometer(b):
    """The short spirit level sits across the bottom lip, in front of the glass."""
    b.plate('bake',0,-62,42,11.41,7,35.39,5,.72,7)
    b.plate('oxide',0,-62,40.37,9.8,35.2,35.78,4.74,.24,7)
    b.plate('black',0,-62,39.6,8.9,35.61,36.07,4.36,.15,7)
    b.plate('dim',0,-62,35.7,6.24,36.04,36.38,3.06,.12,7)
    for i in (-1,1):
        b.line('black',4.61*i,-65.4,4.61*i,-58.7,1.15,36.42)
    b.turn('bake',-.54,-61.95,[(3.02,36.13),(3.06,36.56),(2.84,37.29),
                          (2.1,37.78),(.86,37.94)],32)
    b.plate('glass',0,-62,37.6,7.7,35.98,38.32,3.82,.99,7)

def attitude(s):
    housing=ring_case(s,'Horizon',GYRO_UZ,60.6,70,'mask',96,34.1)
    # Shallow spherical section with the expanded 5, 10, 15 degree ladder
    # seen in the prototype's altitude close-up.
    R=144.
    b=Batch(s,'PitchCard',*GYRO_UZ,29.5-R)
    pitch=radians(base.TRIM)
    bank=radians(-.21 if s<0 else .17)
    radius=51.3
    def ball(x,y,lift=0):
        u,v=rotate(x,y,bank)
        return (u,v,lift+sqrt(R*R-x*x-y*y))
    rows=[]
    for i in range(65):
        x=radius*sin(pi*(i/64-.5))
        limit=sqrt(max(0,radius**2-x*x))
        horizon=max(-limit,-sqrt(R**2-x*x)*sin(pitch))
        rows.append(b.row(ball(x,horizon+(limit-horizon)*j/12 if j>=0 else
                               horizon+(limit+horizon)*j/12) for j in range(-12,13)))
    for A,B in zip(rows,rows[1:]):
        for j in range(24):
            b.face((A[j],B[j],B[j+1],A[j+1]),('sky' if s<0 else 'sky two') if j>=12 else 'earth',True)
    sphere=b
    b=housing
    b.turn('black',0,0,[(59,10),(58.63,23.3),(58.21,23.85,'edge'),(57.71,24.13),
                         (52,24.13),(50.54,23.77,'oxide'),(50,22.72),(49.8,15.1)],112,False)
    b.solid('bake',[(-3.55,58.36),(0,50.67),(3.55,58.36)],30.50,31.23)
    b.ink('pearl',[(-3.15,58.1),(0,51.12),(3.15,58.1)],31.27)
    for side in (-1,1):
        for deg in (10,20,30,45,60):
            a=radians(side*deg)
            if deg in (30,60):
                b.ink('pearl',[rotate(x,y,-a) for x,y in ((-1.88,57.4),(0,51.2),(1.88,57.4))],24.3)
            else:
                b.line('pearl',*polar(53.8 if deg!=45 else 51.6,a),*polar(57.71,a),1.09,24.3)
        for j in range(4):
            a=radians(side*(65+5*j))
            b.line('dim',*polar(55.5,a),*polar(57.91,a),.75,24.32)
    b=sphere
    def ladder(deg,extent,w,mat):
        l=radians(deg)-pitch
        def pt(i,t):
            x=extent*(i/16-1)
            return ball(x,sqrt(R*R-x*x)*sin(l)+t*w*.5,.21)
        low=b.row(pt(i,-1) for i in range(33))
        high=b.row(pt(i,1) for i in range(33))
        b.bridge(low,high,mat,False,False)
    ladder(0,49.2,1.68,'white')
    for sign in (-1,1):
        for j in range(1,4):
            deg=sign*j*5
            extent=(38.07,32.16,19.05)[j-1]-(4.9 if deg==-15 else 0)
            ladder(deg,extent,1.07 if j%2 else 1.34,'pearl')
            for side in (-1,1):
                if side<0 and deg==-15: continue
                x=side*(extent-(1.9 if j==1 else 3.84))
                y=sqrt(R*R-x*x)*sin(radians(deg)-pitch)+3.45
                start=len(b.v)
                b.text('legend',str(abs(deg)),x,y,4.38,0,res=5)
                for n in range(start,len(b.v)):
                    u,v,d=b.v[n]
                    b.v[n]=tuple(k*.001 for k in ball(u*1000,v*1000,.28))
    b=housing
    gyro_index(b)
    inclinometer(b)
    # Small retaining lugs sit below the equator. Their inner ends meet
    # the lower shoulder of the ring, clear of the setting knob.
    for sign in (-1,1):
        b.plate('mask',sign*62.14,-30.83,14.03,15.7,6.94,30.23,3.2,.73,6)
        b.turn('edge',sign*63.16,-31.44,[(4.17,30.07),(4.17,31.18),
                         (3.88,31.65,'blued'),(3.56,31.83,'steel')],36)
        b.disc('oxide',sign*63.16,-31.44,3.24,31.71,32.29,32,.26)
        a=1.29+sign*.25*s
        for j,angle in enumerate((a,a+pi/2)):
            b.plate('black',sign*63.16,-31.44,4.88,.86,32.24,32.35+.019*j,.32,.03,3,angle)
    knob(b,-53.64*s,-53.1,7,7,'old knob' if s<0 else 'jade')
    # A small lever adjusts the standby reference. Separate colour and
    # shadow gap on the toggle below the instrument brow.
    b.turn('bake',-58.8*s,53.6,[(5.81,6.8),(5.81,10.5),(4.68,11.3)],32)
    b.disc('steel',-58.8*s,53.6,3.72,11.13,13.41,24)
    b.plate('jade',-58.1*s,50.1,6.33,14.58,13.14,18.7,2.19,.82,5,.19*s)
    b.plate('legend',-58.1*s,50.1,1.07,9.16,18.63,18.82,.32,.065,4,.19*s)
    card=sphere.emit(b.emit())
    # Bank and pitch are common to the two gyros, their bearings take up
    # at slightly different times. No motion of the reticle with the card.
    for f,pitch,roll in ((-24,.028,-.13),(1,.052,-.18),(18,.014,-.113),
                         (31,-.066,.031),(49,-.049,.138),(61,.011,.193),
                         (82,.041,.119),(128,-.061,-.13),(220,.021,.07)):
        card.rotation_euler.x=radians(pitch)
        card.rotation_euler.z=radians(roll)
        for i in (0,2): card.keyframe_insert('rotation_euler',index=i,frame=f+s)

def compass(s):
    b=ring_case(s,'Compass',HSI_UZ,59,67,'mask',96,21)
    # Directional gyro set to the track. The pilot sees the selected course
    # at twelve o'clock, N on the left and the 090 mark just left of top.
    track=base.TRACK
    b.turn('edge',0,0,[(56.93,9),(56.92,10.7),(56.61,11.2,'black'),
                   (38.61,11.28,'black'),(38.12,10.81),(38.07,9.3)],96,False)
    ticks(b,55,72,-track,360-track,2,11.53,'pearl',.74,4.8)
    for i,k in enumerate(('N','3','6','E','12','15','S','21','24','W','30','33')):
        a=radians(i*30-track)
        b.text('pearl',k,*polar(44.44,a),5.87,11.44,-a)
    for i in range(8):
        a=radians(i*45)
        b.line('dim',*polar(54.61,a),*polar(58.3,a),1.26,17.86)
    arc(b,'oxide',37.41,.68,0,360,10.5,n=80)
    b.solid('pointer',[(-3.35,58.13),(0,51.3),(3.35,58.13)],17.5,18.2)
    # Radio needle, deviation bar, fixed aeroplane and steering arrow.
    a=radians(39.3 if s>0 else -66.9)
    b.line('legend',*polar(-46,a),*polar(46,a),1.04,12.4)
    b.ink('legend',[rotate(x,y,-a) for x,y in ((-3,39),(0,49),(3,39))],12.49)
    for side in (-1,1):
        for j in range(1,4):
            b.disc('dim',side*(j*7.7+4),0,1.34,12.42,12.74,16,.05)
        # Fixed aircraft symbol.
        b.plate('pointer',side*8,-1.7,14.4,2.21,15.92,16.48,.45,.17,a=-.145*side)
        b.plate('pointer',side*3.35,-12.65,7,1.62,15.94,16.42,.48,.19,a=-.08*side)
    b.plate('red',0,-31.6,2.68,13.7,12.23,13.7,.45)
    b.plate('red',0,30.17,2.68,13.16,12.23,13.7,.45)
    b.solid('red',[(-5.41,32.41),(5.41,32.41),(0,41.69)],13.11,13.88)
    b.plate('red',-.69,0,2.13,42.3,13.69,14.74,.72)
    b.plate('pointer',0,-.9,2.66,28.9,15.74,16.86,1.23,.21)
    b.ink('dim',[(15,12),(23,12),(19,17.46)],12.62)
    b.text('legend','TO',19,19.91,3.1,12.62)
    # Command heading and selected course readouts live outside the moving rose.
    b.plate('bake',0,-62.22,37.53,8.1,7,22.42,1.34)
    b.text('legend','CRS',-8,-62.2,3.6,22.5)
    counter(b,'%03d'%track,7.86,-62.2,4.83,22.39)
    knob(b,-52.2,-51.5,7,k='bake',angle=.72)
    b.emit()

# Centre lines of the drum stencils, in units of one cap height. The bends
# are cubic splines. Straight sides get subdivisions too, so the ink never
# cuts a chord through the underlying wheel. All ten digits are on each drum.
STENCILS={
    '1': [((-.165,.306),(.018,.419),(.018,-.497))],
    '2': [((-.261,.196),(-.243,.507,.231,.513,.246,.221),
           (.256,.017,-.122,-.202,-.264,-.418),(.319,-.418))],
    '3': [((-.252,.261),(-.184,.510,.230,.466,.232,.225),
           (.236,.085,.10,.014,-.070,.016)),
          ((-.057,.016),(.146,.018,.271,-.064,.268,-.214),
           (.264,-.472,-.214,-.508,-.265,-.234))],
    '4': [((.158,-.5),(.158,.413),(.116,.413),(-.287,-.151),(.326,-.151))],
    '5': [((.258,.411),(-.190,.411),(-.215,.053),
            (.015,.154,.261,.072,.262,-.171),
            (.261,-.474,-.166,-.517,-.271,-.279))],
    '6': [((.195,.412),(-.023,.349,-.267,.043,-.265,-.177),
           (-.264,-.506,.259,-.509,.260,-.171),
           (.260,.107,-.115,.147,-.256,-.075))],
    '7': [((-.300,.412),(.222,.412),(.222,.351),
           (.073,.124,-.093,-.171,-.119,-.494))],
}

def stencil_paths(i):
    if i in (0,8):
        for y,rx,ry in ([(0,.260,.421)] if i==0 else [(.214,.225,.207),(-.206,.26,.215)]):
            yield [(rx*cos(tau*j/36),y+ry*sin(tau*j/36)) for j in range(37)]
        return
    for path in STENCILS[str(6 if i==9 else i)]:
        pts=[path[0]]
        for v in path[1:]:
            x,y=pts[-1]
            if len(v)==2:
                n=1+int(abs(v[1]-y)*10)
                pts.extend((x+(v[0]-x)*j/n,y+(v[1]-y)*j/n) for j in range(1,n+1))
            else:
                for j in range(1,15):
                    t=j/14
                    u=1-t
                    pts.append(tuple(u**3*r+3*u*u*t*v[k]+3*t*t*u*v[k+2]+t**3*v[k+4]
                                     for k,r in enumerate((x,y))))
        yield [(-x,-y) for x,y in pts] if i==9 else pts

def wheel(b,x,y,centre,r,width,k,offset=0,digit_h=7.15,ink='white'):
    """Ten printed numerals wrapped around a counter barrel, axis along X."""
    def pt(a,dx,rr):
        return (x+dx,y+rr*sin(a),centre+rr*cos(a))
    prev=None
    for dx,rr in ((-width/2,r-.21),(.18-width/2,r),(width/2-.18,r),(width/2,r-.21)):
        ring=b.row(pt(i*tau/96,dx,rr) for i in range(96))
        if prev is None: b.face(ring,'void')
        else: b.bridge(ring,prev,k,True)
        prev=ring
    b.face(reversed(prev),'void')
    for i in range(10):
        a=tau*(i-offset)/10
        for j,path in enumerate(stencil_paths(i)):
            start=len(b.v)
            drawn(b,[(u*digit_h,v*digit_h) for u,v in path],digit_h*.161,0,ink)
            for idx in range(start,len(b.v)):
                u,v,_=b.v[idx]
                b.v[idx]=tuple(s*.001 for s in pt(a+v*1000/r,u*1000,r+.048+.008*j))

def repeat_mach():
    s=-1
    b=ring_case(s,'Repeat',MACH_UZ,44,52)
    for i in range(46):
        a=base.mach_angle(.25+i*.05)
        b.line('pearl',*polar(36.8 if not i%5 else 39,a),*polar(41.5,a),.68,9.12)
    for v in (.5,1.,1.5,2.):
        x,y=polar(31.6,base.mach_angle(v))
        b.text('pearl','%g'%v,x+(1.46 if v==2 else 0),y,5.2,9.12,res=5)
    b.text('pearl','Mach',6,-16,5.2,9.12,res=4)
    # Split aperture: two seated barrels and the advancing hundredths drum.
    zc=-.95
    rd=14.95
    wheel(b,-27.83,8,zc,rd,7.4,'bakelite',2)
    wheel(b,-18.84,8,zc,rd,7.2,'drum',0)
    b.disc('white',-23.33,7.34,.83,13.2,14,24)
    for sign in (-1,1):
        b.plate('black',-19.3,8+sign*8.5,26.2,8.5,8.94,14.43,.37,.2)
        b.plate('oxide',-19.3,8+sign*4.58,25.9,.64,14.36,14.82,.24,.22)
        b.plate('black',-19.3+sign*12.81,8,1.04,8.97,9.1,14.49,.24,.17)
    b.turn('bake',0,0,[(4.7,10.9),(4.7,14.15),(3.85,14.9)],48)
    b.disc('oxide',0,0,1.34,14.8,15.2,32)
    parent=b.emit()
    n=Batch(s,'RepeatPointer',*MACH_UZ)
    # Blade tapers in height to meet the scale at its end.
    A=[]
    for r,w in ((-10,1.48),(0,1.18),(29,.72),(36,.41),(39,.08)):
        z=12.7-3.34*(r/39)
        A.append(n.row((x,r,z+off) for x,off in ((-w,0),(w,0),(w,.48),(-w,.48))))
    for j in range(len(A)-1): n.bridge(A[j+1],A[j],'white' if j else 'bake')
    n.face(A[0],'bake')
    n.face(reversed(A[-1]),'white')
    p=n.emit(parent)
    for f,v in base.MACH_VALUES:
        p.rotation_euler.z=-base.mach_angle(v)
        p.keyframe_insert('rotation_euler',index=2,frame=f)
    base.s3_action(p)
    rotor=Batch(s,'Hundredths',MACH_UZ[0]+11.28,MACH_UZ[1]+8,zc)
    wheel(rotor,0,0,0,rd,7.4,'bakelite',5)
    q=rotor.emit(parent)
    # The drum detent is a function of the eased shaft angle. Sample
    # that curve during assembly and store independent ordinary keys.
    shaft=p.animation_data.action.fcurves[0]
    zero=base.mach_angle(0.)
    slope=base.mach_angle(1.)-zero
    for f in range(base.MACH_VALUES[0][0],base.MACH_VALUES[-1][0]+1):
        v=(-shaft.evaluate(f)-zero)/slope
        q.rotation_euler.x=(base.drum_reading(v)-2.05)*tau*10
        q.keyframe_insert('rotation_euler',index=0,frame=f)
    base.s3_action(q)

def machined_rail(b,x,y,w,h,r,sections,n=8,worn=False):
    # Successive wall, shoulder and rolled edge sections followed by a return.
    prev=None
    for dw,dh,z,col in sections:
        path=rect(x,y,w-2*dw,h-2*dh,max(.1,r-(dw+dh)*.5),n)
        loop=b.loop(path,z)
        if prev is not None: b.bridge(prev,loop,col,skip=n+1 if worn and z>17.7 else None)
        prev=loop

def drawn(b,xy,thickness,depth,k):
    """A connected, constant-width pad-printed stroke, with mitred corners."""
    l,r=[],[]
    closed=hypot(xy[0][0]-xy[-1][0],xy[0][1]-xy[-1][1])<1e-6
    if closed: xy=xy[:-1]
    for i,(x,y) in enumerate(xy):
        def normal(u,v):
            dx,dy=v[0]-u[0],v[1]-u[1]
            return -dy/hypot(dx,dy),dx/hypot(dx,dy)
        a=normal(xy[i-1],xy[i]) if i or closed else normal(xy[i],xy[i+1])
        c=normal(xy[i],xy[0]) if closed and i==len(xy)-1 else (
            normal(xy[i],xy[i+1]) if i+1<len(xy) else a)
        dist=thickness*.5/max(.26,1+a[0]*c[0]+a[1]*c[1])
        dx,dy=(a[0]+c[0])*dist,(a[1]+c[1])*dist
        l.append((x+dx,y+dy))
        r.append((x-dx,y-dy))
    b.bridge(b.loop(r,depth),b.loop(l,depth),k,False,closed)

def scale_figures(b,word,x,y,h,z):
    # Rotund military numerals on this unit, distinct from the other card stock.
    for j,char in enumerate(word):
        xx=x+(j-(len(word)-1)*.5)*h*.81
        if char=='0':
            w=h*.662
            outside=rect(xx,y,w,h,w*.481,12)
            inside=rect(xx,y,w-h*.268,h*.738,w*.481-h*.134,12)
            b.bridge(b.loop(outside,z),b.loop(inside,z),'tape')
        elif char=='5':
            p=[(.253,.420),(-.217,.420),(-.239,.025)]
            def bez(q,r,t):
                a=p[-1]
                for f in range(1,13):
                    v=f/12
                    p.append(tuple(a[k]*(1-v)**3+3*q[k]*(1-v)**2*v+
                                    3*r[k]*(1-v)*v**2+t[k]*v**3 for k in (0,1)))
            bez((-.136,.109),(.018,.137),(.143,.068))
            bez((.347,-.03),(.294,-.439),(.014,-.439))
            bez((-.133,-.439),(-.235,-.366),(-.264,-.244))
            drawn(b,[(xx+u*h,y+v*h) for u,v in p],h*.132,z,'tape')
        elif char=='1':
            drawn(b,[(xx-h*.22,y+h*.266),(xx+.035*h,y+.43*h),(xx+.035*h,y-h*.48)],.135*h,z,'tape')
        else:
            b.text('tape',char,xx,y,h,z,res=6)

def scale_cover(b,x0):
    """Narrow bent lip of the glass immediately inside a rubber glazing bead."""
    prev=None
    # Width and height are half dimensions. The clamp overlaps the glazing
    # on the outside of its round. Keep the last flat face out of the fillet.
    for w,h,r,z,k in (
            (16.65,101.92,1.49,16.38,'seal'),(16.54,101.83,1.42,16.74,'tyre'),
            (16.38,101.67,1.26,16.93,'oxide'),(16.23,101.52,1.11,16.98,'gunmetal'),
            (16.10,101.39,.98,16.89,'oxide'),(16.02,101.31,.90,16.71,'tyre'),
            (15.78,101.07,.78,16.55,'seal'),(15.65,100.94,.74,16.34,'black'),
            (15.59,100.88,.72,16.46,'scale glass'),(15.51,100.80,.71,16.59,'scale glass'),
            (15.37,100.66,.69,16.74,'scale glass'),(15.07,100.36,.66,16.94,'scale glass'),
            (14.76,100.05,.63,17.08,'scale glass'),(14.23,99.52,.59,17.19,'scale glass'),
            (13.68,98.97,.56,17.22,'scale glass'),(12.98,98.27,.53,17.22,'scale glass')):
        row=b.loop(rect(x0,0,2*w,2*h,r,12),z)
        if prev: b.bridge(prev,row,k,True)
        prev=row
    b.face(prev,'scale glass')
    # With dry cotton the last fraction of a millimetre next to the seal
    # stays cloudy. A few grit particles follow it down to the corner.
    rng=random.Random(SEED+27*b.s)
    for i in range(N_SEAL_SPECKS):
        u=rng.uniform(14.79,15.49)
        v=rng.uniform(-100,-90) if i%3==0 else rng.uniform(-100,-28)
        size=rng.uniform(.028,.097)
        b.ink(rng.choice(('scuff','dust','prime','edge')),
              circle(x0+u,v,size,6),17.14-.55*(u-14.79))

def incidence_carriage(b,x0,y):
    """A folded metal flag on a captive slider. Index held at cruise."""
    # Back of the slot, turned guide and oil-darkened corners.
    x=x0+14.15
    b.plate('void',x+.47,0,2.77,201.8,12.61,12.91,.42,.1)
    b.plate('edge',x+.63,0,2.10,199,12.83,13.13,.37,.09)
    b.plate('black',x+.53,0,1.56,198,13.04,13.26,.32,.07)
    prev=None
    for i in range(21):
        a=tau*i/20
        row=b.row((x+.36*cos(a),v,13.51+.36*sin(a)) for v in (-99.6,99.6))
        if prev: b.bridge(prev,row,'gunmetal',True,False)
        prev=row
    for h in (-98.48,98.48):
        b.plate('oxide',x+.27,h,2.42,3.37,12.92,14.22,.42,.19)
        b.disc('blued',x+.05,h,.68,14.17,14.54,28,.13)
        b.ink('black',rect(x+.05,h,.84,.19,.082,3,.26),14.56)
    b.plate('bake',x+.24,y,2.12,7.02,13.,14.56,.68,.31,6)
    b.plate('oxide',x+.12,y,1.89,6.69,14.35,15.19,.47,.28,6)
    def layer(l,r,w,h,z):
        return b.loop([(x0+l,y-w),(x0+r,y-h),(x0+r,y+h),(x0+l,y+w)],z)
    back=layer(8.24,14.72,.27,3.08,14.35)
    mid=layer(8.24,14.72,.27,3.08,14.96)
    tip=layer(8.31,14.59,.17,2.87,15.13)
    b.face(reversed(back),'edge')
    b.bridge(back,mid,'oxide')
    b.bridge(mid,tip,'gunmetal')
    b.face(tip,'vane')
    b.plate('edge',x+.35,y,1.59,6.47,15.04,15.36,.43,.17,5)
    for sign in (-1,1):
        b.disc('polish',x+.22,y+sign*2.38,.53,15.33,15.61,24,.12)
        b.disc('bake',x+.22,y+sign*2.38,.19,15.59,15.63,20,.01)
    # Fine index aligned to the graduation, with a small unsilvered border.
    b.ink('scuff',[(x0+8.34,y-.115),(x0+13.50,y-.17),(x0+13.50,y+.17),
                    (x0+8.34,y+.115)],15.148)

def tape(s):
    # Two independent scales under a single glass. Co-ordinates measured from
    # the hinge of the case rather than the opening, which is offset inboard.
    b=Batch(s,'Incidence',33,-8)
    x0=-2.1*s
    b.plate('tyre',0,0,57.7,228,-.43,4.1,3.7,.75,6)
    b.plate('edge',0,0,56.9,227.4,3.2,11.8,3.58,.52,5)
    b.plate('black',x0,0,38.6,211,11.6,12.7,2.25,.46,8)
    # Front annulus and actual reveal into the recess. Long strips are flat,
    # with a few tenths of a millimetre of softening on the arrises.
    machined_rail(b,0,0,57,227,3.6,[
        (.41,.41,6.4,'void'),(.41,.41,9.7,'edge'),(.24,.24,10.21,'mask'),
        (.19,.19,10.56,'enamel'),(.19,.19,11.87,'enamel'),(.43,.43,12.08,'edge'),
        (.43,.43,12.46,'bake'),(.12,.12,12.83,'mask'),(0,0,13.43,'enamel'),
        (0,0,17.7,'enamel'),(.11,.11,18.06,'mask'),
        (.44,.44,18.37,'mask'),(.81,.81,18.47,'enamel'),
        (1.1,1.1,18.5,'enamel')],worn=s==1)
    outer=b.loop(rect(0,0,54.8,224.8,2.5,8),18.5)
    inner=b.loop(rect(x0,0,37.2,207.6,2.25,8),18.5)
    b.bridge(outer,inner,'enamel',skip=9 if s==1 else None)
    if s==1: worn_rail(b)
    machined_rail(b,x0,0,37.2,207.6,2.25,[
        (0,0,18.5,'enamel'),(.42,.42,18.4,'enamel'),(.86,.86,18.05,'mask'),
        (1.35,1.35,17.27,'mask'),(1.68,1.68,17.03,'edge'),
        (1.76,1.76,16.75,'oxide'),(2.06,2.06,16.69,'tyre'),
        (2.22,2.22,16.55,'bake'),(2.3,2.3,16.2,'black'),(2.22,2.22,12.45,'void')])
    # Edge blacking, ruled centre line, recessed index carrier.
    b.plate('void',x0,0,3.1,200,12.67,12.90,.52,.1,4)
    b.plate('tape',x0,0,1.06,196,12.86,13.17,.42,.105,4)
    # Right column angles every degree, left column in half-units.
    y0=-54
    mm=4.53
    for j in range(-8,34):
        y=y0+j*mm
        major=j%5==0
        length=4.02 if major else (2.63 if j%2==0 else 2.22)
        x=x0+12.62
        b.ink('tape',rect(x-length/2,y,length,.65 if major else .445,.117),12.753)
        if major: scale_figures(b,str(abs(j)),x0+5.2,y,4.58,12.754)
    for j in range(-3,14):
        y=y0+j*2.5*mm
        x=x0-14.61
        b.line('tape',x,y,x+(5.6 if j%2==0 else 3.61),y,.8,12.764)
        if not j%2: scale_figures(b,str(abs(j//2)),x0-5.15,y,5.76,12.754)
    # Moving vanes are at their cruise detents. No secondary animation in S3.
    incidence_carriage(b,x0,y0+4*mm)
    b.plate('legend',x0-14.98,y0-5.4,1.53,56.1,13.5,14.59,.53,.25)
    scale_cover(b,x0)
    for i in (-1,1):
        for j in (-1,1):
            if i==s and j<0:
                captive(b,i*22.88,j*104.49,18.5)
                if s==1:
                    socket_wear(b)
                    seat_edge(b)
            else:
                lift=RAISED_CAPTIVES[s][0] if i==-s and j>0 else 0
                screw(b,i*22.88,j*104.49,18.5,3.16,lift=lift)
                if j>0: seat_rub(b,i*22.88,j*104.49,18.5,3.81,252+s+7*i)
    b.emit()

def test_cover():
    """The little hinged flap across the foot of the right-hand scale."""
    b=Batch(1,'TestGuard',18.93,-100.7)
    b.plate('edge',0,0,21.93,36.51,18.15,20.36,2.98,.71,6)
    # Well and retaining ring under the closed cover.
    b.disc('bake',0,.74,8.115,20.26,23.14,40)
    b.turn('oxide',0,.74,[(7.95,20.63),(7.92,22.61),(7.43,23.64),(6.82,23.81)],40,False)
    b.disc('tyre',0,.74,6.91,23.09,24.23,40)
    b.plate('tyre',0,.27,21.58,32.84,23.86,25.81,2.31,.72,6)
    b.plate('mask',0,.51,21.18,32.21,25.71,27.31,2.13,.52,6)
    b.plate('edge',0,.13,18.44,27.1,27.22,27.71,1.2,.15,4)
    b.plate('mask',0,.13,17.71,26.28,27.57,27.79,.93,.08,4)
    for j,body in enumerate(('GEAR','LOCK','TEST')):
        b.text('dim',body,0,6.62-6.01*j,3.34,27.84,aspect=.919)
    b.plate('steel',0,-14.85,12.93,1.55,27.11,28.41,.61,.22)
    # Centre hinge pin captured by side knuckles.
    start=len(b.v)
    b.disc('polish',0,0,1.34,-11.88,11.88,24)
    for x in (-7.2,0,7.2):
        b.disc('edge' if x else 'mask',0,0,2.24,x-3.41,x+3.41,28,.23)
    for j in range(start,len(b.v)):
        x,y,z=b.v[j]
        b.v[j]=(z,.0162+y,.0239-x)
    b.plate('edge',0,16.33,15.62,3.3,19.45,24.11,.61,.23)
    b.plate('oxide',0,-16.28,8.32,2.2,20.1,27.94,1.01)
    for i in range(6):
        freckle(b,'prime',RNG.uniform(-8,8),RNG.uniform(-15.29,-14.11),28.44,.24,.15,8)
    b.emit()

def toggle(b,x,y,z,tilt,k='bake',small=False,bank=0):
    # Pivot ball and two spanner faces. Bend only the parts above the bearing.
    r=4.31 if small else 6.16
    h=12.4 if small else 19.62
    b.turn('edge',x,y,[(r*1.46,z-.2),(r*1.46,z+.39),(r*1.26,z+.88)],24)
    b.turn('brass' if small else 'oxide',x,y,[(r*1.26,z+.7),(r*1.26,z+2.87),
            (r*1.09,z+3.13)],6,True,bank+.3,False)
    b.turn('brass' if small else 'polish',x,y,[(r*.99,z+3),(r*.85,z+3.63),(r*.74,z+4.01),
           (r*.55,z+4.09,'edge')],32)
    b.turn('bake',x,y,[(r*.61,z+3.71),(r*.56,z+4.37),(r*.35,z+5.52),(r*.21,z+5.86)],28)
    iz=z+3.86
    first=len(b.v)
    b.turn('steel',x,y,[(r*.31,iz),(r*.31,iz+h*.73),(r*.37,iz+h*.79)],24)
    b.turn(k,x,y,[(r*.35,iz+h*.52),(r*.47,iz+h*.56),(r*.51,iz+h*.91),
           (r*.46,iz+h),(r*.32,iz+h+.66)],32)
    b.disc('oxide',x,y,r*.18,iz+h+.54,iz+h+.79,16,.07)
    q=Matrix.Rotation(radians(tilt),3,'X')@Matrix.Rotation(radians(bank),3,'Y')
    pivot=Vector((x,y,iz))*.001
    for j in range(first,len(b.v)):
        b.v[j]=tuple(pivot+q@(Vector(b.v[j])-pivot))

def button(b,x,y,z,w,h,shade,legend):
    b.plate('edge',x,y,w+2.11,h+2.02,z-.24,z+.93,1.62,.28)
    b.plate('void',x,y,w+1.08,h+1.07,z+.84,z+1.27,1.13,.23)
    b.plate('tyre',x,y,w+.6,h+.6,z+1.11,z+2.12,.94,.22)
    # Injection-moulded caps with a darker rim and a rolled catchlight.
    # Use a nearly flat face so the black stamp stays bedded in the lens.
    rng=random.Random(round(x*78+y*25+b.s*152))
    amber=shade in ('amber','tea','honey')
    edge='rim honey' if amber else 'rim wine'
    a=rng.uniform(-.026,.02)
    top=z+3.78+rng.uniform(-.31,.51)
    x+=rng.uniform(-.173,.196)
    y+=rng.uniform(-.218,.21)
    prev=None
    for inset,d,m in ((0,z+1.68,'bake'),(.02,top-.62,shade),(.25,top-.27,edge),
                      (.61,top-.10,shade),(1.14,top,shade)):
        row=b.loop(rect(x,y,w-2*inset,h-2*inset,1.13-.54*inset,4,a),d)
        if prev: b.bridge(prev,row,m,True)
        prev=row
    b.face(prev,shade)
    b.text('black',legend,x,y+.2,3.17 if amber else 3.54,top+.054,a)
    if amber:
        b.line('grease',x-w*.35,y-h*.29,x+w*.35,y-h*.29,.42,top+.035)
    if shade in ('tea','claret'):
        for j in range(5):
            xx=x+rng.uniform(-.29,.27)*w
            path=[(xx-.33*i,y+4.08-.24*i,top+.018+.002*j) for i in range(6)]
            crease(b,rng,edge,path,rng.uniform(.14,.38))

def cautions(s):
    u=90 if s==1 else 86.6
    b=Batch(s,'Cautions',u,-163)
    b.plate('tyre',0,0,125,72,-.46,1.18,5.91,.42)
    b.plate('mask' if s==1 else 'enamel',0,0,123,71,1,6,5.68,.92)
    # Aged amber resin and replacement red caps in otherwise unlit indicators.
    for i,words in enumerate(CAUTION_GROUPS):
        for j,word in enumerate(words):
            x=(j-.5*(len(words)-1))*(22.3 if i==0 else 18.81)
            y=21-18.38*i
            w=19.34 if not i else 15.83
            mat=(('amber','ruby') if (s+j)%3 else ('honey','rose'))[i]
            if (s,i,j) in AGED_CAPS:
                mat='tea' if not i else 'claret'
            button(b,x,y,6,w,13.17,mat,word)
            if i:
                if s>0:
                    b.ink('bake',[(x-2.91,-9.5),(x-2.91,-17.7),(x-6,-17.7),(x,-25.92),
                                  (x+6,-17.7),(x+2.91,-17.7),(x+2.91,-9.5)],6.06)
                else:
                    b.plate('edge',x,-17.83,15.8,12,5.9,6.62,1.22,.24)
                    b.plate('bake',x,-17.83,13.71,9.96,6.47,7.81,1.14,.42)
                    b.plate('dim',x,-15.84+j%2,10.12,2.09,7.74,8.83,.82,.35)
    for i in (-1,1):
        for j in (-1,1):
            lift=RAISED_CAPTIVES[s][1] if i==s and j>0 else 0
            screw(b,53.81*i,27*j,6,3.27,lift=lift)
            seat_rub(b,53.81*i,27*j,6,3.96,578+12*s+3*i+j)
        seat_rub(b,48*i,.83,6,6.26,176+i+15*s)
        toggle(b,48*i,.83,6,-19*i,'stock' if i>0 else 'oxide',True,4)
        b.text('legend','TEST' if i>0 else 'DIM',48*i,-12.64*i,3.31,6.12)
    nick(b,42.1,-9.73,-6.14,-4.37,.25,6.068,bow=.11)
    b.emit()
    # Annunciator beside the gear arrows, clear of the lower MACH corner.
    b=Batch(s,'Rudder',171,-177)
    b.plate('edge',0,0,32.38,20.16,-.4,3,1.86,.35)
    b.plate('bake',0,0,30.3,18.07,2.91,5.32,1.53,.49)
    b.plate('legend' if s>0 else 'scuff',0,0,26.14,13.21,5.26,6.71,1.02,.36)
    b.text('black','AUTO',0,2.68,3.06,6.753)
    b.text('black','RUDDER',0,-2.29,3.06,6.753)
    b.emit()

def selectors(s):
    b=Batch(s,'Modes',321,119)
    b.plate('edge',0,0,172,25,-.5,2.63,4)
    b.plate('bake',0,0,169,23,2.4,5.24,3.81)
    for j,word in enumerate(SELECTORS):
        x=(j-2)*32
        y=RNG.uniform(-.31,.24)
        cap=RNG.choice(('dim','dim','scuff','dim'))
        height=11+RNG.uniform(-.24,.31) if j!=2 else 9.72
        b.plate('edge',x,0,31,20,5,6.74,2.04)
        b.plate('bake',x,0,29,18.51,6.56,7.94,1.74)
        b.plate(cap,x,y,26.71,14.57,7.84,height,1.61,.83)
        b.text('void',word,x,y+.76,4.03,height+.05)
        b.line('grease',x-9.6,y-4.51,x+9.6,y-4.51,.5,height+.055)
        if j==2: b.line('legend',x-6.1,y-4.51,x+6.1,y-4.51,.58,height+.093)
    b.emit()

def switches(s):
    b=Batch(s,'Switches',96 if s>0 else 85,-223)
    b.plate('tyre',0,0,127.53,43,-.32,1.13,4.38)
    b.plate('mask',0,0,126,42,1,4,4,.83)
    b.line('edge',-51.5,6.86,51.5,6.86,.54,4.08)
    for i in (-1,1):
        for j in (-1,1):
            screw(b,55.61*i,j*14.27,4,2.53,bright=(s>0 and i==j==-1))
    for j,k in enumerate(LEVER_MARKS):
        x=(j-1)*36
        b.text('legend' if s>0 else 'dim',k,x,12.68,3.82,4.1)
        tilt=((22,15,-24) if s>0 else (20,-17,21))[j]
        seat_rub(b,x,-3.2,4,8.92,100+j+4*s)
        toggle(b,x,-3.2,4,tilt,('stock','bake','oxide')[j],False,.8*(j-1))
        if j<2: b.line('edge',x+18,6.2,x+18,-13.51,.53,4.1)
        for i in (-1,1):
            nick(b,x-3.39,-13+i*1.1,6.48,-2.31,.28,4.06,bow=RNG.uniform(.1,.36))
    # Protective rail around the centre lever.
    for sign in (-1,1):
        b.plate('edge',sign*11.17,-3.23,2.61,24.87,4,14.9,1.06,.86)
        b.plate('oxide',sign*11.17,-3.23,2.69,21.21,14.7,18.3,1.1,.75)
    b.emit()

def plate_id(s):
    b=Batch(s,'Registration',88,138)
    b.plate('tyre',0,0,110.5,41.4,-.37,1.18,3.16)
    b.plate('new' if s>0 else 'enamel',0,0,110,41,1,3.4,3)
    b.plate('edge',0,4.52,75,16.5,3.26,5,1.8)
    b.text('legend' if s>0 else 'dim','F-WTSS',0,4.53,7.31,5.08)
    for i in (-1,1):
        screw(b,47*i,0,3.4,bright=s>0)
        screw(b,32*i,4.5,5,1.39)
    # Small test-ship placard. Duller replacement paint on the port copy.
    # Embossed service tapes. The right label is newer and still black.
    skew=radians(-1.87 if s>0 else .72)
    b.plate('tag' if s>0 else 'mask',0,-10.86,48.42,9.23,3.29,4.48,1.36,.32,a=skew)
    b.text('tag ink' if s>0 else 'dim','PITOT   '+('2' if s>0 else '1'),0,-10.76,3.76,4.55,skew)
    b.emit()

def accelerometer(s):
    b=ring_case(s,'Accel',AUX_UZ[0],23,31,'enamel',56,17)
    ticks(b,20.16,30,-135,135,5,w=.48,length=3.9)
    for i in range(-2,5):
        b.text('legend',str(abs(i)),*polar(13.61,radians((i-1)*45)),3.1,9.14)
    arc(b,'red',18.5,1.55,80,131,9.26)
    arc(b,'red',18.5,1.55,-133,-106,9.27)
    b.text('pearl','G',0,-10.6,3.21,9.26)
    # Mechanical maximum and minimum follow-up hands.
    for j,a in enumerate((25,-17)):
        b.line('red',0,0,*polar(17,radians(a)),1.02,11.12+j*.22)
    needle(b,radians(.17*s),18.36,w=1.39,tail=6.4)
    b.emit()

def distance_meter(s):
    b=ring_case(s,'Distance',AUX_UZ[1],34,42,'mask',64,17.4)
    ticks(b,31,50,-135,135,w=.59,length=3.71)
    for i in range(11):
        b.text('legend',str(i*10),*polar(23.61,radians(-135+i*27)),3.45,9.14)
    b.text('legend','NM',0,10.05,3.25,9.15)
    counter(b,'055',0,-12.83,5.45,9.12)
    needle(b,radians(13.56),30.11,w=1.58,tail=6.4)
    b.emit()

def clock(s):
    b=ring_case(s,'Clock',CLOCK_AT,30,38,'edge',64,18)
    h,m,sec=base.UT
    ticks(b,27.35,60,0,360,5,9.14,'legend',.57,3.23)
    for i in range(12):
        b.text('legend',str(i or 12),*polar(20.93,radians(30*i)),4.04,9.17)
    b.text('dim','TU',0,9.86,2.88,9.15)
    # Inset elapsed-minutes scale above the winding stem.
    for i in range(30):
        a=radians(i*12)
        x0,y0=polar(6.51 if i%5 else 5.48,a)
        x1,y1=polar(7.61,a)
        b.line('dim',x0,y0-10.84,x1,y1-10.84,.42,9.16)
    b.line('legend',0,-10.84,-5.66,-9.1,.93,9.3)
    needle(b,radians((h+m/60+sec/3600)*30),16,10,w=2.32,tail=4.5)
    needle(b,radians((m+sec/60)*6),24,12,w=1.48,tail=5.7)
    for sign in (-1,1):
        b.turn('bake',sign*28,-27,[(5.25,6),(5.25,14),(4.7,16),(4.7,20),(4,20.4)],24)
        b.disc('oxide',sign*28,-27,2.75,20.2,20.66,20)
    face=b.emit()
    sweep=Batch(s,'ClockSweep',*CLOCK_AT)
    sweep.plate('red',0,8.56,.84,35.29,14.32,14.73,.36,.05)
    sweep.disc('red',0,-8.33,1.74,14.31,14.82,24)
    sweep.disc('brass',0,0,1.44,14.52,15.11,28)
    o=sweep.emit(face)
    for f in (1,216):
        o.rotation_euler.z=-radians(6*(sec+(f-1)/base.FPS))
        o.keyframe_insert('rotation_euler',index=2,frame=f)
    for k in o.animation_data.action.fcurves[0].keyframe_points:
        k.interpolation='LINEAR'

def auxiliaries(s):
    accelerometer(s)
    distance_meter(s)
    clock(s)

def build():
    global C,RNG
    RNG=random.Random(SEED)
    GLYPHS.clear()
    M.clear()
    C=bpy.data.collections.new('FLIGHT')
    bpy.context.scene.collection.children.link(C)
    finishes()
    for s in SIDES:
        board(s)
        footwell(s)
        supports(s)
        tape(s)
        airspeed(s)
        attitude(s)
        compass(s)
        altimeter(s)
        climb(s)
        auxiliaries(s)
        cautions(s)
        switches(s)
        selectors(s)
        plate_id(s)
    repeat_mach()
    test_cover()
    lower_fittings()
