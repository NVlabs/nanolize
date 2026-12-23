"""Eagle  •  the flight instruments on panels 1, 2 and 3.
The seed provides the panel poses, backing, enclosure, lenses and card datum.
Panel coordinates used below are millimetres, x right, z up, d out of panel.
All keys are G. The package context tags them for base.setup_shot().

To revise the S2 timing, see feed / wind for the physical tape path and
readout for stepped segments. For optical returns begin with glass and
dome. Panel 3's low rim and its six groups of rubs reach into S4. Keep
the rake on the back to leave the head of the computer clear.
"""
from math import sin, cos, pi, tau, radians, exp, sqrt, atan2, hypot
from random import Random
import bpy
import numpy as np
import base, shared

SEED = 26071969
DOI_MASS_KG = 15151.
TANK_KG = 18184.*.45359237
LUNAR_G = 1.62
BRAKE_N = 43900.
PANEL_IDS = (1,2,3)
CAUTION_GRID = (4,5)
# Actual counts including the extra banks from the panel drawings.
MAIN_TAPES = 4
ANCILLARY = 12
SWITCHES = 60
ROTARIES = 10
COLLARS = 9
TALKBACKS = 12
MILLED_HEADS = 43
CAPTIVE_HEADS = 112
GROUP_RULES = 15
PAD_COUNT = 12
FLAT_GLASSES = 21
PAGES = 4
TAB_COUNT = 2
TRACK_FIRST = base.START['S2']
TRACK_LAST = TRACK_FIRST+base.FRAMES['S2']-1
CONTACTS = {1:(-5,74),3:(339,62)}
ATTITUDES = {1:(-45,-59),2:(45,-59)}
CROSSES = {1:(-110,63),2:(110,63)}
# Computer readings agree with the little display below. The last (unseen)
# part interpolates the later log, before altitude correction is enabled.
ALT = [(f,int(r[2])) for f,v,n,r,a in base.PASSAGE]+[(168,37672),(179,35706),(183,34430),(422,33200)]
SINK = [(f,-int(r[1])*.1) for f,v,n,r,a in base.PASSAGE]+[(168,104.3),(179,113.6),(183,118.4),(422,123.)]
G_KEYS = (1,*range(base.PDI-2,base.EARTH_BEAT+3),212,300,353,422)
M = .001

def xyz(x,z,d):
    return (x*M,-d*M,z*M)

def pivot(p,name,x,z,d=0,angle=0):
    return k.empty(name,xyz(x,z,d),(0,angle,0),p)

def box(p,name,x,z,d,w,h,t,m,b=0,a=0):
    return k.box(name,xyz(x,z,d),xyz(w,h,-t),m,p,(0,a,0),b*M)

def disk(p,name,x,z,d,r,t,m,b=0,n=24):
    return k.cyl(name,xyz(x,z,d),r*M,t*M,m,p,(pi/2,0,0),n=n,bevel=b*M)

def shake(g,rate=1.36,loss=.26,lag=0):
    y=0
    for t in (base.PDI,base.FULL,*base.CORRECTIONS):
        dt=g-t-lag
        if 0<=dt<32:
            y+= (1. if t==base.FULL else .32 if t==base.PDI else .21)*sin(dt*rate)*exp(-loss*dt)
    return y

def keyaxis(o,path,ax,fun):
    v=getattr(o,path)
    for g in G_KEYS:
        v[ax]=fun(g)
        o.keyframe_insert(path,index=ax,frame=g)
    base._linear(o)

def turn(o):
    keyaxis(o,'rotation_euler',1,lambda g:radians(base.roll(g)+.25*shake(g)))

def deflect(o,ax,amount,delay=0):
    home=o.location[ax]
    keyaxis(o,'location',ax,lambda g:home+M*amount*(
        .85*shake(g,1.32 if ax else 1.05,.21,delay)+.06*sin(.155*g)
        +.32*base.smooth((g-base.FULL)/15)-.45*base.smooth((g-120)/20)))

def lamp_ink(name,energy,substrate='D6D8CF',pale=False):
    m=k.mat(name,substrate,0,.5)
    pr=m.node_tree.nodes.get('Principled BSDF')
    if pale:
        pr.inputs['Emission Color'].default_value=shared._rgba('D0E4C1')
    else:
        bb=m.node_tree.nodes.new('ShaderNodeBlackbody')
        bb.inputs[0].default_value=4800
        bb.location=(-220,-420)
        m.node_tree.links.new(bb.outputs[0],pr.inputs['Emission Color'])
    pr.inputs['Emission Strength'].default_value=energy
    # These tiny marks contribute practically nothing to indirect light.
    m.cycles.emission_sampling='NONE'
    return m

def glass(name,rgb,rough=.085,ior=1.53,transmission=.99,stop=None):
    """Thin cover, straight through at the two parallel interfaces.
    The cool return is reflected cabin and windows. There is no emitter.
    """
    m=k.mat(name,rgb)
    nt=m.node_tree
    n=nt.nodes
    link=nt.links.new
    n.remove(n.get('Principled BSDF'))
    a=n.new('ShaderNodeBsdfTransparent')
    a.inputs[0].default_value=(transmission*.992,transmission,transmission*1.004,1)
    b=n.new('ShaderNodeBsdfAnisotropic')
    b.inputs['Color'].default_value=shared._rgba(rgb)
    b.inputs['Roughness'].default_value=rough
    # Schlick at both air-side angles. The transparent path exits the
    # parallel plate undeviated. An in-glass critical angle on the rear
    # interface would black out the markings at the edge of the dome.
    geo=n.new('ShaderNodeNewGeometry')
    dot=n.new('ShaderNodeVectorMath')
    dot.operation='DOT_PRODUCT'
    link(geo.outputs['Incoming'],dot.inputs[0])
    link(geo.outputs['Normal'],dot.inputs[1])
    def calc(op,arg,value=0.):
        o=n.new('ShaderNodeMath')
        o.operation=op
        link(arg,o.inputs[0])
        o.inputs[1].default_value=value
        return o
    mag=calc('ABSOLUTE',dot.outputs['Value'])
    angle=calc('MULTIPLY_ADD',mag.outputs[0],-1.)
    angle.inputs[2].default_value=1
    fifth=calc('POWER',angle.outputs[0],5.)
    r0=((ior-1)/(ior+1))**2
    fr=calc('MULTIPLY_ADD',fifth.outputs[0],1.-r0)
    fr.inputs[2].default_value=r0
    for j,nd in enumerate((geo,dot,mag,angle,fifth)):nd.location=(-1610+210*j,300)
    mix=n.new('ShaderNodeMixShader')
    link(fr.outputs[0],mix.inputs[0])
    link(a.outputs[0],mix.inputs[1])
    link(b.outputs[0],mix.inputs[2])
    link(mix.outputs[0],n['Material Output'].inputs[0])
    fr.location=(-540,240)
    a.location=(-530,85)
    b.location=(-535,-135)
    mix.location=(-185,140)
    # Non-uniform polish left by wiping the optical coating. Use local
    # coordinates throughout, so the glass carries its own scuffs and
    # returns moving cabin light as the vehicle starts its turn.
    co=n.new('ShaderNodeTexCoord')
    co.location=(-2010,-290)
    tex=n.new('ShaderNodeTexNoise')
    tex.location=(-1760,-245)
    tex.inputs['Scale'].default_value=76.
    tex.inputs['Detail'].default_value=3.5
    link(co.outputs['Object'],tex.inputs['Vector'])
    pol=calc('MULTIPLY_ADD',tex.outputs['Fac'],.19)
    pol.location=(-1020,-244)
    pol.inputs[2].default_value=rough-.091
    link(pol.outputs[0],b.inputs['Roughness'])
    if stop:
        # Graduated smoke at the edge of the cover, over the two returns.
        # A wider margin on the cross pointer hides the wall of the box.
        cx,cz,rx,rz,attenuation=stop
        shift=n.new('ShaderNodeVectorMath')
        shift.operation='MULTIPLY_ADD'
        shift.location=(-1735,-720)
        shift.inputs[1].default_value=(1000./rx,0.,1000./rz)
        shift.inputs[2].default_value=(-cx/rx,0.,-cz/rz)
        link(co.outputs['Object'],shift.inputs[0])
        split=n.new('ShaderNodeSeparateXYZ')
        split.location=(-1510,-712)
        link(shift.outputs[0],split.inputs[0])
        h=calc('ABSOLUTE',split.outputs['X'])
        v=calc('ABSOLUTE',split.outputs['Z'])
        h.location=(-1292,-582)
        v.location=(-1292,-781)
        mx=calc('MAXIMUM',h.outputs[0])
        mx.location=(-1083,-699)
        link(v.outputs[0],mx.inputs[1])
        mask=n.new('ShaderNodeMapRange')
        mask.location=(-866,-655)
        mask.interpolation_type='SMOOTHSTEP'
        link(mx.outputs[0],mask.inputs[0])
        for index,value in enumerate((.765,1.046,1.,1.-attenuation)):
            mask.inputs[index+1].default_value=value
        density=n.new('ShaderNodeVectorMath')
        density.operation='SCALE'
        density.location=(-617,-605)
        density.inputs[0].default_value=tuple(a.inputs[0].default_value[:3])
        link(mask.outputs[0],density.inputs['Scale'])
        link(density.outputs[0],a.inputs[0])
    return m

def deposit(name,colour,density,rough):
    # A local deposit only. Use very little opaque coverage and leave
    # the light path through the glass unaltered elsewhere.
    m=k.mat(name,colour,.08,rough)
    tree=m.node_tree
    n=tree.nodes
    a=n.new('ShaderNodeBsdfTransparent')
    a.location=(-510,155)
    n['Principled BSDF'].location=(-510,-55)
    mix=n.new('ShaderNodeMixShader')
    mix.location=(-140,170)
    mix.inputs[0].default_value=density
    tree.links.new(a.outputs[0],mix.inputs[1])
    tree.links.new(n['Principled BSDF'].outputs[0],mix.inputs[2])
    tree.links.new(mix.outputs[0],n['Material Output'].inputs[0])
    return m

def palette():
    mat.update({
        'print':lamp_ink('Nomenclature',.18,'95978F'),
        'scale':lamp_ink('Photometric white',.32,shared.PORCELAIN),
        'minor':lamp_ink('Etched ticks',.232,'CCCCC3'),
        'counter':lamp_ink('Counter segments',.71,'ADB89E',True),
        'ink':k.mat('Soot',shared.CARBON,.065,.57),
        'black':k.mat('Baffle','0E1216',.14,.41,noise=93),
        'gum':k.mat('Neoprene','202323',.01,.65,noise=465,bump=.000029),
        'chalk':k.mat('Sunken zinc primer','9A9682',.32,.55),
        'repair':k.mat('Lacquer second batch','757E7E',.23,.518),
        'timer':k.mat('Dull timer console','737E82',.16,.558),
        'oxide':k.mat('Heat blued washer','615D5C',.69,.308),
        'alloy':k.mat('Struck dural','B9B6A9',.64,.424),
        'used':k.mat('Insulator ambering','C7BB99',.05,.39),
        'cool':k.mat('Replacement','86929A',.28,.408),
        'old':k.mat('Undercoat','6D7477',.26,.53),
        'loop':k.mat('Hook patches','967E61',0,.76,noise=334,bump=.000118),
        'hook':k.mat('Fuzzy nap','A9997C',.02,.81,noise=370,bump=.00006),
        'hookB':k.mat('Compressed nap','79684E',.03,.82),
        'pen':k.mat('Phenolic','23252A',.24,.289,noise=114,bump=.000009),
        'sleeve':k.mat('Marker collar','C6BB9D',.19,.44),
        'cap':k.mat('Clip cap','181D24',.095,.408,noise=402,bump=.000013),
        'carbonized':k.mat('Wiped enamel','595F65',.33,.32,noise=175,bump=.000034),
        'case':k.mat('Dove','808C92',.285,.486,noise=147,bump=.000039),
        'light':k.mat('Ledge','9DA4A4',.38,.44,noise=103,bump=.000034),
        'edge':k.mat('Edge','63696E',.35,.4,noise=215,bump=.000037),
        'enamel':k.mat('Switch plate','6F7A83',.28,.452,noise=89,bump=.000046),
        'metal':k.mat('Chromate',shared.DURAL,.79,.29,noise=205,bump=.000018),
        'dull':k.mat('Oxidized','97958D',.62,.41,noise=307,bump=.000027),
        'nickel':k.mat('Nickel','CFCECA',.90,.22,noise=80,bump=.000013),
        'shell':k.mat('Black oxide','353838',.57,.34,noise=99),
        'shade':k.mat('Reeded diffusers','4B504E',.06,.42,noise=281,bump=.000013),
        'blank':k.mat('Blank filler','424442',.13,.45,noise=252,bump=.000019),
        'green':k.mat('Moulded nylon','C9D3B8',.036,.357,noise=168,bump=.000035),
        'sage':k.mat('Sage nylon','BAC6AE',.044,.308,noise=257,bump=.000022),
        'greykey':k.mat('Faded nylon','CBCDB8',.052,.328,noise=153,bump=.000023),
        'polish':k.mat('Rubbed key','C1CFB3',.086,.228,noise=186,bump=.000017),
        'tipedge':k.mat('Mould line','959F8B',.18,.39,noise=257,bump=.000022),
        'seal':k.mat('Boot recess','723523',.073,.46,noise=271,bump=.000029),
        'guard':k.mat('Guard enamel','AA8759',.18,.54,noise=300,bump=.000052),
        'ivory':k.mat('Silkscreen','E3E1D3',.03,.51,noise=369),
        'flock':k.mat('Velvet','1E1F25',.06,.79,noise=704,bump=.000061),
        'manila':k.mat('Index','BDAD8F',.025,.67,noise=510,bump=.000029),
        'fiber':k.mat('Fibreboard','654534',.04,.65,noise=300,bump=.000031),
        'type':k.mat('Typewriter','363A39',0,.62),
        'pencil':k.mat('Graphite','595A53',.37,.33),
        'pulp':k.mat('Copy paper','D7D0C4',.01,.69,noise=190,bump=.000024),
        'endgrain':k.mat('Worn paper','B0A488',.01,.81,noise=510,bump=.000025),
        'linen':k.mat('Linen tape','D4C29E',0,.56,noise=529,bump=.000059),
        'patch':k.mat('Keeper repair','968870',.27,.32,noise=349,bump=.000047),
        'paper':k.mat('Bond','C8C2AE',0,.76,noise=730,bump=.000044),
        'tape':k.mat('Black web','191D22',.06,.56,noise=290,bump=.000016),
        'carbon':k.mat('Rate lettering','11141A',.02,.66),
        'web':k.mat('Winding stock','111820',.047,.62,noise=852,bump=.000014),
        'cross':lamp_ink('Pointer field',.18,'A0ADA4'),
        'white':lamp_ink('Rate web',.215,'C7CDC1'),
        # Lower return on the commander's instrument. The bright brow sleeve
        # otherwise obscures the top of the pitch scale when it rolls.
        'glass':glass('Fluoride coating','5E54A9',.209,1.57,.962),
        'cyan':glass('Director crown','59A0D2',.191,1.61,.952),
        'blue':glass('Cyan coating','72B1D3',.164,1.58,.803),
        'smoke':glass('Cross pointer cover','92ACCA',.151,1.52,.72,(4,3,43,39.25,.21)),
        'smokeB':glass('Cross pointer second cover','9CAACC',.167,1.57,.677,(3,4,42,39,.18)),
        'clear':glass('Sight glass','BECAE1',.138,1.48,.891),
        'crown':glass('Tape cover A','64B4F2',.155,1.645,.994,(0,-2,40.6,48.3,.315)),
        'crownB':glass('Tape cover B','92A3F8',.142,1.59,.984,(0,-2,40.8,48.6,.283)),
        'smear':deposit('Wiped grease','5E5545',.21,.245),
        'dust':deposit('Glass lint','B6B298',.33,.617),
        'haze':deposit('Dry print','756E62',.12,.31),
        'oil':k.mat('Oil crescent','262421',.22,.19,noise=480,bump=.000008),
        'flag':k.mat('Lacquer','BD422C',.16,.31,noise=270,bump=.000014),
        'witness':k.mat('Insulator','823A30',.095,.52,noise=220,bump=.000023)
    })

def fonts(bold=False):
    """Tessellate once per glyph, for legends that follow curved parts."""
    test={}
    for c in ('0123456789FPS' if bold else 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789/:+-.(),%'):
        o=k.text('Type',c,(0,0,0),.71,mat['ink'],None)
        o.data.resolution_u=4
        # Compensate for ink spread in reverse print. On the pale half of
        # the tape an equal stroke loses much more weight to the open shutter.
        if bold:o.data.offset=.03
        test[c]=o
    dg=bpy.context.evaluated_depsgraph_get()
    glyphs={}
    for c,o in test.items():
        ev=o.evaluated_get(dg)
        me=ev.to_mesh()
        v=[(a.co.x,a.co.y) for a in me.vertices]
        faces=[tuple(q.vertices) for q in me.polygons]
        l=min(x for x,y in v)
        width=max(x for x,y in v)-l
        glyphs[c]=([(x-l,y) for x,y in v],faces,width)
        ev.to_mesh_clear()
    cleanup(test.values())
    return glyphs

def contour(w,h,r=1,n=3):
    r=min(r,w/2-.001,h/2-.001)
    return [(sx*(w/2-r)+r*cos(i*pi/2+pi*j/(2*n)),
             sy*(h/2-r)+r*sin(i*pi/2+pi*j/(2*n)))
            for i,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))) for j in range(n+1)]

class Sheet:
    """Batch the little stationary parts by assembly. Right handed (x,z,d)."""
    def __init__(self):
        self.v,self.f,self.slots,self.indices,self.smooth=[],[],{},[],[]
    def points(self,vs):
        j=len(self.v)
        self.v.extend(vs)
        return j
    def face(self,ids,m,soft=False):
        self.f.append(tuple(ids))
        self.indices.append(self.slots.setdefault(m,len(self.slots)))
        self.smooth.append(soft)
    def patch(self,xy,d,m):
        j=self.points([(x,z,d) for x,z in xy])
        self.face(range(j,j+len(xy)),m)
    def band(self,x,z,d,w,h,m,a=0):
        c,s=cos(a),sin(a)
        self.patch([(x+c*u+s*v,z-s*u+c*v) for u,v in
                    ((-w/2,-h/2),(w/2,-h/2),(w/2,h/2),(-w/2,h/2))],d,m)
    def stroke(self,x,z,X,Z,d,t,m):
        self.band((x+X)/2,(z+Z)/2,d,hypot(X-x,Z-z)+.1,t,m,atan2(z-Z,X-x))
    def path(self,points,d,t,m):
        for a,b in zip(points,points[1:]):
            self.stroke(*a,*b,d,t,m)
    def string(self,s,x,z,d,h=3.5,m='print',w=None,align=0,a=0,space=.20):
        # align -1 = left, 0 = centre, 1 = right
        face=WEBDIGITS if m=='carbon' else LETTERS
        glyphs=[face.get(c,([],[],.23)) for c in s]
        unit=h/.698
        sep=space*.698
        length=sum(g[2]+sep for g in glyphs)-sep
        horiz=min(w/length,unit*1.13) if w else unit
        cursor=-(align+1)*length/2
        C,S=cos(a),sin(a)
        for vertices,faces,adv in glyphs:
            j=self.points([(x+C*(u+cursor)*horiz+S*v*unit,
                            z-S*(u+cursor)*horiz+C*v*unit,d) for u,v in vertices])
            for poly in faces:self.face((i+j for i in poly),m)
            cursor+=adv+sep
    def join(self,loops,materials,soft=False,caps=False,closed=True):
        start=None
        for j,points in enumerate(loops):
            a=self.points(points)
            n=len(points)
            if start is not None:
                m=materials[j-1] if isinstance(materials,(list,tuple)) else materials
                smooth=soft[j-1] if isinstance(soft,(list,tuple)) else soft
                for i in range(n if closed else n-1):
                    ni=(i+1)%n
                    self.face([start+i,start+ni,a+ni,a+i],m,smooth)
            elif caps:self.face(reversed(range(a,a+n)),materials if isinstance(materials,str) else materials[0])
            start=a
        if caps:self.face(range(start,start+n),materials if isinstance(materials,str) else materials[-1])
    def lathe(self,x,z,rd,m,n=24,soft=True,caps=False,phase=0):
        trig=[(cos(j*tau/n+phase),sin(j*tau/n+phase)) for j in range(n)]
        self.join([[(x+r*c,z+r*s,d) for c,s in trig] for r,d in rd],m,soft,caps)
    def frame(self,x,z,whrd,m,n=2,soft=False,caps=False):
        self.join([[(x+u,z+v,d) for u,v in contour(w,h,r,n)] for w,h,r,d in whrd],m,soft,caps)
    def object(self,p,name,bevel=0):
        # Reuse assemblies, especially the guard ears, chrome toggles and
        # optical covers. Exclude panels with independent deformation keys.
        key=None
        if name not in ('Range web','Rate web','Cue paper'):
            key=(tuple(self.v),tuple(self.f),tuple(self.slots),bytes(self.indices),bytes(self.smooth))
            if key in parts_cache:
                ob=k._obj(name,parts_cache[key],(0,0,0),(0,0,0),p)
                return k._bevel(ob,bevel*M)
        ob=k.mesh(name,[xyz(*v) for v in self.v],self.f,None,p,bevel=bevel*M)
        if key is not None:parts_cache[key]=ob.data
        for m in self.slots:ob.data.materials.append(mat[m])
        ob.data.polygons.foreach_set('material_index',self.indices)
        ob.data.polygons.foreach_set('use_smooth',self.smooth)
        return ob

def cleanup(obs):
    if not obs:return
    data={o.data for o in obs if o.data}
    bpy.data.batch_remove(ids=tuple(obs))
    bpy.data.batch_remove(ids=tuple(d for d in data if not d.users))

def part(o):
    return o.name.split('.')[1]

# -------- The range / rate recorder --------------------------------------
# The moving material is a web of mesh, including every scale tick and glyph.
# Store a small table of folded states. Only two states are active between
# stops. In particular the wrap under the upper/lower shades gets motion blur.
WEB_R = 8.35
WEB_D = 20.
WEB_Z = 40.58
WEB_W = 39.
STEP = 2.8
PITCH = 2.36
def tape_stock(rate):
    s=Sheet()
    if rate:
        # Tape white on the negative half, black above zero (as on Panel 1).
        up,down=66,362
    else:
        up,down=66,310
    w=WEB_W*.5
    for i in range(-down,up+1):
        a=s.points([(-w,i,0.),(w,i,0.)])
        if i>-down:s.face([a-2,a-1,a+1,a],'white' if rate and i<=7 else 'web',True)
    for i in range(-int(up/STEP),int(down/STEP)+1):
        z=-i*STEP
        val=i if rate else 50000-i*200
        m=('carbon' if i>=-2 else 'scale') if rate else 'scale'
        length=10.1 if i%10==0 else 7.15 if i%5==0 else 4.66
        end=16.27 if rate else 18.7
        # Reading down, the rate increases. Altitude decreases.
        s.band(end-.5*length,z,.12,length,1.68 if i%10==0 else 1.18 if not i%5 else .87,m)
        if i%10==0:
            digits=str(abs(val)) if rate else f'{val:,}'
            s.string(digits,-5.08 if rate else -4.89,z+.32,.19,8.44 if rate else 6.65,m,
                     w=(min(19.12,len(digits)*6.99) if rate else 22.85),space=.146 if rate else .182)
            s.string('FPS' if rate else 'FT',-5.08 if rate else -4.89,z-7.26,.17,
                     3.26 if rate else 3.01,m,space=.22)
        elif i%5==0 and rate:
            s.string(str(abs(val)),-5.08,z,.18,4.53,m,space=.177)
    return wrap_letters(s)

def wrap_letters(s):
    # Long strokes on the numbers can chord through the curved tape as
    # they leave the window. Divide just those faces into short sections,
    # welding intersections on shared type edges before rolling the web.
    printed=Sheet()
    printed.v=list(s.v)
    cache={}
    inks=list(s.slots)
    def cut(poly,z):
        lo,hi=[],[]
        i=poly[-1]
        for j in poly:
            x1,z1,d=printed.v[i]
            x2,z2,_=printed.v[j]
            if (z1-z)*(z2-z)<0:
                x=x1+(x2-x1)*(z-z1)/(z2-z1)
                key=round(x,7),round(z,7),d
                if key not in cache:
                    cache[key]=printed.points([(x,z,d)])
                lo.append(cache[key])
                hi.append(cache[key])
            if z2<=z:lo.append(j)
            if z2>=z:hi.append(j)
            i=j
        return lo,hi
    for poly,slot,soft in zip(s.f,s.indices,s.smooth):
        zs=[s.v[i][1] for i in poly]
        a,b=min(zs),max(zs)
        if b-a>2.64:
            for k0 in range(int(a//2.46)+1,int(b//2.46)+1):
                line=k0*2.46
                if a+.003<line<b-.003:
                    strip,poly=cut(poly,line)
                    printed.face(strip,inks[slot],soft)
        printed.face(poly,inks[slot],soft)
    return printed

def fold(vertices,delta):
    # At WEB_Z the web runs onto the idler under the mask.
    vv=np.asarray(vertices,dtype=np.float64)
    x,z,d=vv.T
    z=z+delta
    arc=np.maximum(0.,abs(z)-WEB_Z)
    theta=arc/WEB_R
    r=WEB_R+d-.046*theta
    v=np.stack([x,-(WEB_D-WEB_R+r*np.cos(theta)),
                np.clip(z,-WEB_Z,WEB_Z)+np.sign(z)*r*np.sin(theta)],axis=1)
    return (M*v).astype(np.float32).reshape(-1)

def sweep(g,keys):
    """Monotonic cubic tape travel through the sample readings. This keeps
    the velocity continuous as the editorial time scale changes near FULL.
    """
    if g<=keys[0][0]:return keys[0][1]
    if g>=keys[-1][0]:return keys[-1][1]
    def slope(j):
        t0,v0=keys[j]
        if j==0 or j==len(keys)-1:return 0.
        a,lo=keys[j-1]
        b,hi=keys[j+1]
        l=(v0-lo)/(t0-a)
        r=(hi-v0)/(b-t0)
        return 2*l*r/(l+r) if l*r>0 else 0.
    for j,((a,lo),(b,hi)) in enumerate(zip(keys,keys[1:])):
        if g<=b:
            u=(g-a)/(b-a)
            u2=u*u
            return (lo+(hi-lo)*u2*(3-2*u) +
                    (b-a)*((u-2*u2+u*u2)*slope(j)+(u*u2-u2)*slope(j+1)))

def feed(g,rate):
    position=sweep(g,SINK)*STEP if rate else (50000-sweep(g,ALT))*STEP/200.
    return position+.17*shake(g,1.9,.34)

def wind(p,rate):
    name='Rate web' if rate else 'Range web'
    if name in web_cache:
        ob=web_cache[name].copy()
        k.collection.objects.link(ob)
        ob.parent=p
        return ob
    s=tape_stock(rate)
    v=np.asarray(s.v,dtype=np.float64)
    values=[(g,feed(g,rate)) for g in G_KEYS]
    stops=[values[0]]
    for (a,u),(b,w) in zip(values,values[1:]):
        count=max(1,int(abs(w-u)/PITCH+.999))
        if count==1 and not TRACK_FIRST<=b<=TRACK_LAST and b not in (36,183,422) and abs(w-stops[-1][1])<1.3:
            continue
        stops.extend((a+(b-a)*j/count,u+(w-u)*j/count) for j in range(1,count+1))
    s.v=[(0.,0.,0.)]*len(s.v)
    ob=s.object(p,name)
    ob.data.vertices.foreach_set('co',fold(v,stops[0][1]))
    ob.data.update()
    ob.shape_key_add(name='Datum')
    for i,(g,offset) in enumerate(stops[1:],1):
        key=ob.shape_key_add(name='Spool %03d'%i,from_mix=False)
        key.data.foreach_set('co',fold(v,offset))
        for j in range(i-1,min(len(stops),i+2)):
            key.value=float(i==j)
            key.keyframe_insert('value',frame=stops[j][0])
    base._linear(ob.data.shape_keys)
    web_cache[name]=ob
    return ob

def roller(p,rate,z):
    q=pivot(p,'Idler',0,z,WEB_D-WEB_R)
    k.cyl('Shaft',(0,0,0),.0034,.042,mat['shell'],q,(0,pi/2,0),n=16)
    for side in (-1,1):
        k.cyl('Reel',(side*.01971,0,0),WEB_R*M-.00012,.00028,mat['dull'],q,(0,pi/2,0),n=32)
    keyaxis(q,'rotation_euler',0,lambda g:-feed(g,rate)/WEB_R)

def window(p,w,h,d,material='blue',thick=1.95,r=2.2,n=3):
    gl=Sheet()
    if h>=66:
        # Rolled bevel just inside the retaining lip. Shoulder reflections
        # disappear into the black seal. Centre remains plane parallel.
        width=2.87 if h>100 else 1.94
        shoulder=width*.24
        edges=[(w-.55,h-.55,r,d-thick),(w,h,r+.15,d-thick+.18),(w,h,r+.15,d-shoulder)]
        # Outer radius tapers to the small radius of the unground face.
        for j in range(1,6):
            u=j/5
            inset=width*u
            edges.append((w-2*inset,h-2*inset,max(.55,r-inset*.87),d-shoulder*(1-u)**2))
        gl.frame(0,0,edges,material,n=4,soft=[False,False,True,True,True,True,True],caps=True)
    else:
        gl.frame(0,0,[(w-.6,h-.6,r, d-thick),(w,h,r+.15,d-thick+.35),
                      (w,h,r+.15,d-.35),(w-.65,h-.65,r,d)],material,n=n,caps=True)
    return gl.object(p,'Ground cover glass')

def small_screw(s,x,z,d,r=2.3,metal='dull',n=12,stream=None):
    # Small captive fasteners. The ones closest to S4 have actual milled slots.
    a=(stream or rng).uniform(-pi/2,pi/2)
    s.lathe(x,z,[(r*1.19,d-.22),(r*1.19,d+.18),(r,d+.3),(r*.91,d+.66),(r*.72,d+.84)],
            ['shell','ink',metal,metal],n=n,soft=[True,False,True,True],caps=True)
    s.band(x,z,d+.86,r*1.43,r*.295,'ink',a)
    s.band(x,z,d+.88,r*1.35,r*.14,'black',a)

def recorder_gate(q,i):
    # The web bends away before disappearing under two folded masks. A
    # narrow nickel lip at the return and black guide rails at the outsides
    # keep the reels themselves out of sight even off the instrument axis.
    s=Sheet()
    for up in (-1,1):
        z0=45.18 if up>0 else 46.20
        row=[(z0-.51,18.15),(z0-.49,20.51),(z0-.35,21.2),
             (z0,21.49),(58.45,21.49),(58.45,19.3)]
        s.join([[(x,up*z,d) for z,d in row] for x in (-41.05*up,41.05*up)],
               ['black','shell','edge','web','black'],caps=True)
    for side in (-1,1):
        # Fixed shoe inside the gasket. The creased flanges shadow the
        # edge of the ribbon. Index the screws against the same datum.
        profile=[(40.82,16.77),(40.6,21.8),(39.37,21.8),
                 (38.3,21.48),(38.26,21.12),(39.,20.79),(40.28,20.76)]
        s.join([[(side*x,z,d) for x,d in profile] for z in (46.9*side,-47.2*side)],
               ['black','shell','edge','ink','gum','black','ink'],caps=True)
        s.band(20.08*side,-51.11,21.57,31.16,.44,'shell')
        s.lathe(side*35.15,-51.17,[(1.99,21.52),(1.74,21.89),(1.4,22.01),
                  (.94,22.01),(.79,21.93),(.49,21.65)],['ink','shell','edge','shell','black'],16,True,True)
        at=side*(1.36 if i==1 else .64)
        s.band(side*35.15,-51.17,22.035,2.51,.41,'black',at)
        s.band(1.36*side,-51.11,21.58,.56,7.82,'edge')
    s.object(q,'Web guides and lips')

def main_tapes(p,i):
    # Main recorder at the centre of the shot. Narrow, paired wells behind
    # a common glass, vivid enamel bugs on the fixed central bridge.
    q=pivot(p,'Range and altitude recorder',75 if i==1 else -75,-54,
            angle=radians(-.22 if i==1 else .35))
    s=Sheet()
    s.frame(0,1,[(95,129,6,.2),(95,129,6,9),(93,127,5,11),(91,125,5,11.4)],
            ['edge','light','case'],caps=False)
    s.frame(0,1,[(91.2,125.2,4.9,11.3),(91.2,125.2,4.9,24.6),
                  (89,123,4,26.2),(85,118,3,26.2),(84,117,3,25.7),(83,116,3,24.1),
                  (82,115,3,24.1),(82,115,3,23.2)],
                 ['shell','edge','black','edge','ink','gum','black'],n=4)
    s.frame(0,1,[(84,117,3,21.5),(81,114,3,21.5),(80,113,3,20.2),(80,113,3,3)],
            ['ink','shell','black'])
    s.band(0,1,3,82,117,'black')
    bridge(q)
    recorder_gate(q,i)
    s.band(0,50.97,21.59,.93,11.62,'minor')
    s.band(0,45.4,21.59,80,.68,'minor')
    s.band(0,-46.3,21.6,80,.46,'edge')
    for j,x in enumerate((-20.4,20.4)):
        t=pivot(q,'Rate tape' if j else 'Range tape',x,0)
        wind(t,j)
        if i==2:
            # A little compliance in the second, separate pair of idlers.
            keyaxis(t,'location',2,lambda g:M*(.31*shake(g,1.71,.28,.3)+
                    .061*(feed(g-1,j)-feed(g,j))))
        for sign in (-1,1):roller(t,j,sign*WEB_Z)
        s.string(('RANGE','RANGE RATE')[j],x,54.2,21.65,4.44,'scale',w=26 if not j else 33)
        s.string(('ALT','ALT RATE')[j],x,48.7,21.65,3.99,'scale',w=13 if not j else 25)
        for z in (-60.5,62.5):small_screw(s,x,z,11.35,1.9)
    s.object(q,'Tape reader and fixed cursors')
    window(q,83.5,117.3,24.13,'crown' if i==1 else 'crownB',1.32,3.2).location.z=.001
    dial_residue(q,i)
    # The little flag lives outside the cover glass.
    box(q,'Flag frame',0,61,26.31,11,7.2,1.25,mat['edge'],.48)
    box(q,'Flag',0,61,26.97,8.3,5.3,.44,mat['ink'],.18)


# -------- Flight director attitude indicators -------------------------------
R_BALL=54.
AXIS_D=-20.
def globe(p,i):
    q=pivot(p,'Attitude',0,0,AXIS_D)
    turn(q)
    keyaxis(q,'rotation_euler',0,lambda g:radians(
        base.pitch(g)+.34*shake(g,1.62,.21)+(.23 if i==1 else -.16)))
    # Parallels and numerals are laid on the sphere, not on the cover glass.
    # Develop the artwork in degrees, then transfer to the two shells.
    surface=Sheet()
    lon=[tau*j/72 for j in range(72)]
    def position(u,v,r):
        return (r*cos(v)*sin(u),r*sin(v),r*cos(v)*cos(u))
    for side in (1,-1):
        tone='ivory' if side==1 else 'tape'
        ink='ink' if side==1 else 'minor'
        # The reverse half of the ball sits inside the instrument casing.
        lats=[side*radians(v) for v in range(0,92,4)]
        if side<0:lats.reverse()
        surface.join([[position(u,v,R_BALL) for u in lon] for v in lats],tone,True)
        g=Sheet()
        # As on the panel elevation, each 30 degree yaw meridian is
        # broken at the two labelled parallels. 330 is to the left,
        # 030 to the right. Pitch repeats in the two centre columns.
        for x in (-60,-30,0,30,60):
            for z in range(0,85,5):
                if x and z in (10,15):continue
                g.band(x,side*(z+2.5),.138,1.19 if not x else .87,5.06,ink)
                if not x:
                    g.band(x,side*z,.159,6.73 if z%10 else 9.44,.84 if z%10 else 1.13,ink)
            if x:
                g.string(str((x//10)%36),x,side*15,.238,5.14,ink,space=.17)
        for j in range(-14,15):
            if j%6==0:continue
            g.band(5*j,side*15,.146,.91,3.2 if j%3 else 4.99,ink)
        for z in range(30,86,30):
            for x in range(-70,70,5):
                if abs(x+2.5) in (12.5,17.5):continue
                g.band(x+2.5,side*z,.139,5.02,1.07,ink)
            for x in (-15,15):
                g.string(str(z//10 if side>0 else 36-z//10),x,side*(z-.28),.23,5.88,ink,space=.133)
        for x in (-15,15):
            for z in (5,10,15,20,25,35,45):
                g.band(x,side*z,.15,3.65 if z!=15 else 5.23,.92,ink)
            if side>0:
                g.band(x,0,.249,5.61,6.74,'ivory')
                g.string('0',x,0,.281,4.91,'ink')
        g.v=[position(radians(x),radians(z),R_BALL+d) for x,z,d in g.v]
        g.object(q,'Director graduation')
    surface.object(q,'Hemispheres')

def octagon(r,c,d):
    return [(x,z,d) for x,z in ((r,c),(c,r),(-c,r),(-r,c),(-r,-c),(-c,-r),(c,-r),(r,-c))]

def director_case(p):
    s=Sheet()
    s.join([octagon(*spec) for spec in (
        (72,39,3.3),(72,39,10.5),(71.5,38.7,11.3),(70,38.3,11.3),(69.7,38,13.5),
        (69,37.5,14.2),(62,34,14.2),(61,33,15),(60,32,28.5),(59,31,29.8),
        (58,31,30.25),(56.8,30.6,31.0),(56.5,30.4,38.0),(55.9,30.3,38.5),(55,30,38.5),
        (54,29.5,37.8),(54,29.5,35.8))],
        ['edge','light','gum','edge','light','case','edge','shell','edge','black','edge','ink','shell','gum','black','ink'])
    # Annular ramp and a clear aperture for the recessed moving sphere.
    def oct(r,c,d):
        a=octagon(r,c,d)
        return [tuple((1-u/12)*v+u/12*w for v,w in zip(a[j],a[(j+1)%8]))
                for j in range(8) for u in range(12)]
    def circ(r,d):
        return [(r*cos(a*tau/96),r*sin(a*tau/96),d) for a in range(8,104)]
    s.join([oct(55,30,35.85),circ(46,35.85),circ(45.6,35.4),circ(44.9,30.),
            circ(44.4,29.6),circ(41.3,29.6),circ(40.9,29),circ(40.2,21.6),circ(39.6,20.9),circ(39.6,17.2)],
           ['black','edge','ink','shell','ink','dull','black','gum','black'])
    for i in range(8):
        a=tau*i/8
        r=65.65 if not i%2 else 71.8
        small_screw(s,r*cos(a),r*sin(a),14.3,2.86,'metal',16)
    s.object(p,'Attitude bezel',.14)

def dome(p,i):
    # Slumped optical cover. Different radii and different multilayer coatings.
    # Both interfaces reflect the actual cabin. Thin flat side wings enclose
    # the adjacent rate bugs. The glass seats 1.6 mm into the retaining lip.
    s=Sheet()
    treatment='glass' if i==1 else 'cyan'
    def surface(r):
        return 37.63+(10.4 if i==1 else 11.6)*(1.-(r/48)**2)
    s.lathe(0,0,[(r,surface(r)) for r in range(48,2,-3)],treatment,n=80)
    s.face(range(15*80,16*80),treatment,True)
    s.lathe(0,0,[(r,surface(r)-1.04) for r in range(3,49,3)],treatment,n=80)
    s.face(reversed(range(16*80,17*80)),treatment,True)

    def oct_side(d):
        a=octagon(54.46,29.61,d)
        return [tuple((1-u/10)*v+u/10*w for v,w in zip(a[j],a[(j+1)%8]))
                for j in range(8) for u in range(10)]
    def rim(d):
        return [(48*cos((j+6.3)*tau/80),48*sin((j+6.3)*tau/80),d) for j in range(80)]
    s.join((oct_side(37.65),rim(37.65)),'clear')
    s.join((rim(36.67),oct_side(36.67)),'clear')
    s.object(p,'Convex flight glass')

def director_scales(p,station):
    s=Sheet()
    for j in range(72):
        a=radians(5*j)
        length=4.9 if not j%6 else 3.25 if not j%2 else 1.55
        s.band((46-length*.5)*sin(a),(46-length*.5)*cos(a),35.99,
               1.46 if not j%6 else .88,length,'scale' if not j%6 else 'minor',a)
        if j%18==0:
            u,v=sin(a),cos(a)
            s.patch([(u*w+v*l,v*w-u*l) for w,l in ((39.1,0),(43,3.2),(46.1,0),(43,-3.2))],36.09,'ivory')
    # White strips read ROLL, PITCH and YAW rate. Floating black bugs deflect
    # momentarily as the hull takes a load.
    for axis,(x,z,ang,text) in enumerate(((0,48.62,0,'ROLL RATE'),(48.62,0,pi/2,'PITCH RATE'),(0,-48.62,pi,'YAW RATE'))):
        r=pivot(p,text,x,z,0,ang)
        marks=Sheet()
        marks.band(0,-.22,36.05,48.1,3.51,'minor')
        if axis==1:
            for j,c in enumerate(text):
                if c!=' ':marks.string(c,(j-4.5)*4.68,3.83,36.05,3.01,'minor',2.4,a=-pi/2)
        else:marks.string(text,0,3.89,36.05,2.41,'minor',a=pi if axis==2 else 0)
        for j in range(-10,11):
            if j%5==0:
                marks.band(2.31*j,-.48,36.12,.91,2.83,'ink')
            else:marks.band(2.31*j,-1.32,36.12,.62,1.57,'ink')
        marks.object(r,'Rate band')
        bug=Sheet()
        bug.patch([(-2.55,2.05),(0,-2.05),(2.55,2.05)],36.36,'ink')
        bug.band(0,1.2,36.45,1.26,1.16,'witness')
        ptr=bug.object(r,'Rate delta')
        keyaxis(ptr,'location',0,lambda g:.001*(shake(g,1.15+axis*.19,.235,axis*.24)*(5.6+axis)+
            (18.5*(base.roll(g+1)-base.roll(g-1))/9.15 if axis==0 else
            2.4*sin(.073*g+axis)+base.smooth((g-88)/18)*2.9)))
    # Command bars at different depths and a fixed aircraft reference.
    for ax in (0,1):
        a=pivot(p,'Error bar',0,0,0,ax*pi/2)
        t=Sheet()
        t.band(0,0,34.8+ax*.6,2.25,79,'ink')
        t.band(0,-19,34.86+ax*.6,1.12,37,'ivory')
        for side in (-1,1):
            t.band(0,37*side,34.92+ax*.6,2.14,5.6,'witness')
        o=t.object(a,'Deviation')
        deflect(o,0,3.25 if ax else -2.85,ax*.37)
    for side in (-1,1):
        s.frame(42.85*side,0,[(3.51,15.94,.71,35.94),(3.51,15.94,.71,36.18),
                                   (3.04,15.49,.64,36.38)],['shell','flag'],caps=True)
        s.band(42.85*side,0,36.41,2.66,.48,'ink')
        s.band(27*side,0,36.17,26,2.8,'ink')
        s.band(27*side,.11,36.22,26,1.02,'scale')
        s.band(12*side,0,36.16,3.4,3.1,'ink')
        s.band(12*side,.12,36.25,1.6,1.5,'ivory')
    s.lathe(0,0,[(4.3,36.19),(2.8,36.19)],'black',n=24)
    s.lathe(0,0,[(4,36.31),(3.1,36.31)],'ivory',n=24)
    s.object(p,'Roll ring')

def attitude(p,i):
    q=pivot(p,'Flight director',*ATTITUDES[i])
    director_case(q)
    globe(q,i)
    director_scales(q,i)
    dome(q,i)

def cross_pointer(p,i):
    q=pivot(p,'Cross pointer',*CROSSES[i])
    s=Sheet()
    s.frame(0,0,[(105,96,5,4),(105,96,5,11),(103,94,4,12.4),
                 (100,91,3,12.4),(99,90,3,16),(98,89,3,16.88),(94,85,3,16.88),
                 (92,83,3,16.15),(92,83,3,14)],['edge','light','case','shell','dull','ink','shell','gum'],n=3)
    s.frame(0,0,[(93,84,2,13.98),(90,81,2,13.98),(88,79,2,7.7)],
            ['black','ink'])
    s.band(0,0,7.36,91,82,'ink')
    s.band(4,3.85,7.58,79.75,71.5,'cross')
    s.band(5.69,5.08,7.61,76.61,.49,'edge')
    s.band(5.69,5.08,7.61,.49,68.84,'edge')
    s.object(q,'Recessed pointer dial')
    for j in range(2):blade(q,j,i)
    axis_mask(q)
    window(q,93,84,16.09,'smoke' if i==1 else 'smokeB',1.74,2.8)
    wiped_glass(q,43.41,39.82,16.131,Random(SEED+i*117),-1 if i==1 else 1,9 if i==2 else 6)


# -------- Auxiliary meters and the detachable castings ---------------------
def plate(s,x,z,w,h,d=5.65,m='case',r=3.4,base_d=-.21):
    s.frame(x,z,[(w,h,r,base_d),(w,h,r,d-1.04),(w-.72,h-.72,r-.33,d-.36),
                 (w-2.12,h-2.12,max(1,r-1),d)],['edge',m,m],soft=[False,True,True],n=3,caps=True)

def fairing(p,i):
    hand=-1 if i==1 else 1
    s=Sheet()
    # A forward lip over the backing and the pressure shell gusset.
    plate(s,hand*94.8,-6.5,169.4,251,5.7,'enamel')
    plate(s,-hand*37.6,-55.25,94,153.5,5.72,'case')
    plate(s,-hand*132.3,-55.2,94,153.4,5.82,'cool' if i==1 else 'enamel')
    plate(s,-hand*90.45,71.4,178.5,97.3,5.59,'case' if i==1 else 'timer')
    plate(s,0,71.37,21.6,97.6,5.75,'enamel',1.95)
    s.object(p,'Instrument decks')
    upper_wear(p,i)
    # In the black point all knees still have a metal return.
    s=Sheet()
    s.band(-hand*92,114,5.78,162,.8,'edge')
    for x,t in enumerate(('THRUST','TEMP','PRESS') if i==1 else ('TEMP','PRESS','QTY')):
        x=-hand*(35+x*46)
        s.band(x,114,5.92,33,9,'case' if i==1 else 'timer')
        s.string(t,x,114,6.12,4.16,'print')
    s.frame(110*hand,111,[(35,12,4,5.66),(35,12,4,7.25),(33,10,3,7.94)],['edge','case'],caps=True)
    s.band(110*hand,112,8.08,8.3,6,'ink')
    for dx in (-11.5,11.5):small_screw(s,110*hand+dx,112,8.16)
    s.object(p,'Senders')
    # A narrow shade in the gap between the paired tapes and the six senders.
    box(p,'Shade',-hand*91,19.05,9.2,155,2.35,13.2,mat['edge'],.69)
    trim=Sheet()
    sr=Random(SEED+81*i)
    for xx in (19.,159.8):
        x=-hand*xx
        trim.frame(x,18.2,[(10.24,7.1,1.5,5.4),(10.24,7.1,1.5,8.1),
                            (8.78,6.56,1.14,9.4)],['edge','enamel'],n=2,caps=True)
        small_screw(trim,x,16.51,9.46,1.52,'oxide',10,sr)
    for j in range(12):
        streak(trim,-hand*sr.uniform(16,163),sr.uniform(18.8,19.3),15.82+j*.004,
               sr.uniform(1.38,8.18),sr.uniform(.18,.54),sr.uniform(-.038,.081),
               sr.choice(('alloy','old','carbonized','light')),sr)
    trim.object(p,'Hood clamps')

def depletion(t):
    """Estimated percentage points drawn from the descent tanks. Consumption
    changes at +26 seconds and stays at full braking for the rest of G.
    """
    return min(t,26.)*.022+max(0.,t-26.)*.164

def gauge_motion(g,index,side):
    if index==0:
        # Two needles. Command leads the chamber indication by a short beat.
        u=base.smooth((g-base.FULL+(1.23 if side>0 else -.18))/(4.39 if side>0 else 5.38))
        return .13*base.smooth((g-base.PDI)/3)+u*(.87 if side>0 else .812)+shake(g,1.5,.235,.47)*.033
    if index==6:
        # T/W expressed in lunar g on the 0..6 scale. Use the same fuel-flow
        # estimate as the two indicators. Post-DOI wet mass is from table A-I.
        remaining_kg=DOI_MASS_KG-TANK_KG*depletion(elapsed(g))*.01
        demand=.13*base.smooth((g-base.PDI)/3.8)+.87*base.smooth((g-base.FULL-.24)/6.26)
        tw=demand*BRAKE_N/(LUNAR_G*remaining_kg)
        return max(0.,tw/6.+.011*shake(g,1.5,.201,.36))
    # Ancillary positions are interpolations. Thermal senders are sluggish,
    # pressure channels carry more of the correction pulses.
    nominal,delta,loss,ripple,lag={
        1:(.512,.043,.017,.006,1.64),  2:(.652,.016,.057,.026,.17),
        3:(.406,-.046,-.032,.005,1.14),4:(.613,.027,.025,.042,.03),
        5:(.743,-.031,.019,.022,.88),  7:(.724,-.042,.031,.036,.52),
        8:(.586,.013,-.041,.009,1.74),9:(.482,.053,.024,.027,.04),
        10:(.836,-.052,.009,.013,.38)}[index]
    response=shake(g,1.18+.056*index-.04*side,.21+.033*side,lag+.093*side)
    return nominal+delta*side+ripple*(response+.25*sin(g*(.036+.005*side)+index*1.74+side))-loss*base.smooth((g-87)/78)

def slider(s,profile,finish='ink',base=4.11):
    # Thin, folded metal. The exposed cut runs along the outside edge.
    s.join([[(x,z,d) for x,z in profile] for d in (base,4.66,4.82)],
           ['shell',finish],caps=True)

def pressure_marks(s,w,h):
    # The switch selects the monitored tanks. DES and ASC are painted
    # on the two flanges of the pressure instrument, clear of the vanes.
    for side,body in ((-1,'DES'),(1,'ASC')):
        x=side*(w/2-2.92)
        s.frame(x,h/2-15.29,[(4.16,17.96,.83,7.25),(3.83,17.71,.83,8.68),
                            (3.65,17.38,.73,8.86)],['edge','shell'],caps=True)
        for j,c in enumerate(body):
            s.string(c,x,h/2-10.85-j*4.32,8.94,2.83,'minor',2.46)

def strip_gauge(p,x,z,index,stem,values,w=43,h=84,shoulder=5.8):
    q=pivot(p,'Strip '+stem,x,z,shoulder)
    s=Sheet()
    # Each meter has a screen-printed reveal below its window, polished edge,
    # rubber seat and two slide vanes just proud of the scale.
    s.frame(0,0,[(w,h,3,-.27),(w,h,3,4.4),(w-1.3,h-1.3,2.4,5.45),
                 (w-2.95,h-2.95,2.1,5.68),(w-3.4,h-3.4,2,7.72),
                 (w-4.5,h-4.5,1.72,8.36),(w-7.6,h-7.6,1.53,8.36),
                 (w-8.8,h-8.8,1.53,7.8),(w-8.8,h-8.8,1.53,6.05),
                 (w-9.22,h-9.2,1.3,6.01),(w-10.2,h-10.2,1.1,2.05)],
                 ['edge','light','case','edge','shell','ink','gum','ink','gum','black'])
    s.band(0,0,1.98,w-9,h-9,'black')
    if index in (0,1,4,6,7,9):
        # Small wipes and chips confined to the reachable edge of these
        # replaceable meters. The upper screws are protected by the visor.
        rimwear=Random(SEED+100*index+4)
        sign=1 if index in (0,6,9) else -1
        for j in range(7):
            streak(s,sign*(w*.5-3.08+rimwear.uniform(-.42,.37)),
                   -h*.26+rimwear.uniform(-8.68,6.11),8.401+.004*j,
                   rimwear.uniform(1.33,5.82),rimwear.uniform(.21,.68),
                   pi*.5+rimwear.uniform(-.14,.17),rimwear.choice(('edge','shell','oil','oxide')),rimwear)
        for j in range(4):
            streak(s,rimwear.uniform(-w*.256,w*.286),3.13-h*.5,8.402+.004*j,
                   rimwear.uniform(1.11,4.66),rimwear.uniform(.17,.63),
                   rimwear.uniform(-.09,.07),rimwear.choice(('edge','shell','oxide')),rimwear)
    if w<40:
        single_meter(q,w,h,s,index,values)
        return
    left,right,unit=stem.split('/')
    span=h-25.
    z0=-3.35-span/2
    span_label=w-12.65
    rim=w/2-5.65
    well=rim-5.94
    for side,caption in [(-1,left),(1,right)]:
        s.band(side*(rim+well)*.5,-3.35,2.28,rim-well,span+2,'white' if index<=2 else 'ivory')
        s.band(side*(well+.74),-3.35,2.34,.71,span+2.2,'dull')
        s.string(caption,side*span_label*.342,h/2-9.15,2.33,3.15,'minor',min(w*.211,len(caption)*2.55))
    if unit:s.string(unit,0,h/2-9.15,2.33,2.88,'minor',min(w*.186,len(unit)*2.12))
    divs=(len(values)-1)*5
    for j in range(divs+1):
        y=z0+span*j/divs
        size=min(well-5.85,4.18) if j%5==0 else 1.83
        for sign in (-1,1):s.band((well-size/2)*sign,y,2.44,size,.82 if not j%5 else .5,'minor')
        if j%5==0:s.string(str(values[j//5]),0,y,2.49,3.72,'minor',min(8.65,len(str(values[j//5]))*3.26))
    if index==2:pressure_marks(s,w,h)
    s.object(q,'Strip scale')
    for side in (-1,1):
        vane=Sheet()
        tip=side*(well-2.25)
        points=[(tip,0),(tip+side*4.85,-2.43),(tip+side*4.85,-1.04),(rim*side+side*2.7,-1.04),
                (rim*side+side*2.7,1.02),(tip+side*4.85,1.02),(tip+side*4.85,2.42)]
        slider(vane,points if side>0 else points[::-1])
        inlay=[(tip-.29*side,0),(tip+3.06*side,-1.71),(tip+3.06*side,1.71)]
        vane.patch(inlay if side>0 else inlay[::-1],4.9,'scale')
        vane.lathe(side*(rim-1.58),0,[(.64,4.79),(.59,5.04),(.46,5.11)],
                   ['shell','dull'],10,True,True)
        ptr=vane.object(q,'Sender')
        keyaxis(ptr,'location',2,lambda g:.001*(z0+span*gauge_motion(g,index,side)))
    window(q,w-7.7,h-7.7,7.82,'blue' if index%3 or index>6 else 'clear',1.55)
    if index in (0,2,3,4,7):
        wiped_glass(q,w*.5-6,h*.5-6,7.863,Random(SEED+index*55),1 if index%2 else -1)

def single_meter(q,w,h,s,index,values):
    span=h-28.
    z0=-span/2-3.18
    s.string('T/W' if index==6 else ('TEMP' if index==8 else 'QTY'),0,h/2-9.25,2.27,3.78,'minor')
    s.band(-1.53,-3.18,2.35,w-16,span+6.33,'white')
    divisions=(len(values)-1)*5
    right=(w-16)*.5-1.53
    for j in range(divisions+1):
        length=(3.3 if w<30 else 4.62) if not j%5 else 2.08
        z=z0+span*j/divisions
        s.band(right-length/2,z,2.58,length,.77 if j%5 else 1.22,'ink')
        if not j%5:s.string(str(values[j//5]),-3.32,z,2.74,4.2,'ink')
    s.object(q,'Single strip')
    t=Sheet()
    slider(t,[(right-2.41,0),(right+3.14,-3.55),(right+6.,-3.55),
              (right+6.,3.55),(right+3.14,3.55)],'tape')
    t.patch([(right+1.22,0),(right+5.5,-3.24),(right+5.5,3.24)],4.94,'scale')
    ptr=t.object(q,'Single vane')
    keyaxis(ptr,'location',2,lambda g:.001*(z0+span*gauge_motion(g,index,1)))
    window(q,w-7.7,h-7.7,7.82,'clear',1.55)

def gauges(p,i):
    hand=1 if i==1 else -1
    data=[
        ('ENG/CMD/',range(0,101,20)),('FUEL/OXID/F',range(40,101,10)),
        ('FUEL/OXID/PSIA',range(0,301,50)),('A/B/F',range(20,141,20)),
        ('A/B/PSIA',range(0,301,50)),('A/B/%',range(0,101,20)),
        ('T/W/',range(0,7)),('A/B/PSIA',range(0,401,100)),
        ('A/B/F',range(20,121,20)),('A/B/AMP',range(0,101,20)),
        ('DES/ASC/%',range(0,101,20))]
    for j in range(3):
        idx=j+(i-1)*3
        strip_gauge(p,hand*(35+46*j),65,idx,*data[idx])
    if i==1:
        strip_gauge(p,138,-50,6,*data[6],w=27.45,h=116)
    else:
        s=Sheet()
        plate(s,22,157,302,72,5.7,'case')
        s.string('REACTION CONTROL',-55,198,0.14,4.37,'print')
        s.string('ELECTRICAL',49,198,.14,4.37,'print')
        s.string('WATER',141,198,.14,4.37,'print')
        s.object(p,'Systems section')
        for j,x in enumerate((-87,-26,49,141)):
            strip_gauge(p,x,157,7+j,*data[7+j],w=45 if j!=3 else 36,h=68,shoulder=5.57)


# -------- The commander’s event timer, powerplant meters and dark lamps ---
# Elapsed-burn time follows the compressed epochs. Quantity estimates use
# indicated tank percentages, a small trim load, then fixed maximum braking.
def elapsed(g):
    return max(0.,base.interp(g,base.EPOCHS))

def readout(tag,g):
    t=elapsed(g)
    used=depletion(t)
    if tag=='EVENT TIMER':return f'{int(t)//60:02d}{int(t)%60:02d}'
    if tag=='OXIDIZER':return f'{round(min(95,97.15-used+.36*sin(t*.16))):02d}'
    if tag=='FUEL':return f'{round(94.47-used+.18*cos(t*.232)):02d}'
    if tag=='HELIUM':return '    '
    return '       '  # Indistinct behind smoked glass. No invented failure time.

def segment(s,x,z,d,h,c,m):
    # Sloping faces and individual diagonal ends, as in the equipment drawing.
    pos={'a':(0,.439,.529,0),'d':(0,-.439,.529,0),'g':(0,0,.529,0),
         'b':(.275,.22,.41,pi/2),'c':(.275,-.22,.41,pi/2),
         'e':(-.275,-.22,.41,pi/2),'f':(-.275,.22,.41,pi/2)}
    x0,z0,l,a=pos[c]
    u=l/2
    v=.059
    pts=[]
    for a1,b1 in ((-u,0),(-u+v,-v),(u-v,-v),(u,0),(u-v,v),(-u+v,v)):
        uu=x0+a1*cos(a)-b1*sin(a)
        vv=z0+b1*cos(a)+a1*sin(a)
        pts.append((x+(uu+.145*vv)*h,z+vv*h))
    s.patch(pts,d,m)

def counter(p,tag,x,z,width,n,h):
    q=pivot(p,tag,x,z)
    s=Sheet()
    r=3.4
    H=h+10.4
    s.frame(0,0,[(width+3,H+2.7,r+1,5.55),(width+3,H+2.7,r+1,8.1),
                 (width+1,H+.7,r,9.56),(width-1,H-.8,r,9.56),
                 (width-2,H-1.8,r,9.08),(width-3,H-2,r,8.7),(width-4.3,H-3.3,r,6.28)],
            ['edge','light','case','shell','ink','black'],n=4)
    s.band(0,0,6.14,width-2.8,H-2.45,'black')
    offsets={7:(-3.2,-2.2,-1.2,0,1,2.2,3.2),4:(-1.64,-.64,.64,1.64),2:(-.5,.5)}
    for j,t in enumerate(offsets[n]):
        cx=t*h*.931
        for letter in 'abcdefg':
            segment(s,cx,0,6.31,h,letter,'tape')
            states=[]
            for g in range(1,424):
                on=letter in shared._SEGS[readout(tag,g)[j]]
                if not states or states[-1][1]!=on:states.append((g,on))
            if not any(st[1] for st in states):continue
            live=Sheet()
            segment(live,cx,0,6.52,h,letter,'counter')
            o=live.object(q,tag+' %d'%j+letter)
            if len(states)>1:
                for g,on in states:
                    o.hide_render=o.hide_viewport=not on
                    o.keyframe_insert('hide_render',frame=g)
                    o.keyframe_insert('hide_viewport',frame=g)
    if tag=='EVENT TIMER':
        for j,u in enumerate((-1,1)):
            s.string(('MIN','SEC')[j],u*14.5,H*.5+5.3,5.87,3.76,'print')
            for v in (-1,1):
                s.path([(u*14.5+v*7.1,H*.5+5.3),(u*14.5+v*11.45,H*.5+5.3),
                        (u*14.5+v*12.86,H*.5+3.97)],5.84,.76,'print')
    if tag=='MISSION TIMER':
        for label0,u in (('HOURS',-26.5),('MIN',6.1),('SEC',32)):
            s.string(label0,u,H*.5+4.7,5.89,3.42,'print')
    s.object(q,'Shielded counter')
    window(q,width-1.55,H-1.12,9.19,'clear' if tag!='MISSION TIMER' else 'glass',1.65,r)

def timers(p):
    s=Sheet()
    plate(s,-113.8,160.9,126.2,79.2,5.66,'enamel')
    plate(s,64.1,160.9,227.2,79.2,5.66,'timer')
    s.string('MISSION TIMER',-108,186.8,5.84,4.36,'print')
    s.string('EVENT TIMER',-10,186.8,5.85,4.36,'print')
    s.string('HELIUM',125,175.9,5.84,4.23,'print')
    s.string('MAIN PROPULSION',132,193.6,5.85,4.35,'print',71)
    s.string('QUANTITY',57,193.65,5.84,4.13,'print',31)
    s.string('OXIDIZER',57,184.9,5.86,3.78,'print')
    s.string('FUEL',57,151,5.86,3.76,'print')
    s.path([(30,196),(30,127),(33,124),(80,124),(83,127),(83,196)],5.83,.93,'print')
    s.path([(-169,181),(-167,179),(-57,179)],5.84,.91,'print')
    for x,z in ((-170,191),(-170,130),(-57,191),(-43,190),(-42,128),(23,128),
                (24,190),(89,185),(171,185),(171,129)):
        small_screw(s,x,z,5.8,2.82,'metal',16)
    s.object(p,'Propulsion and timing')
    counter(p,'MISSION TIMER',-109,154,107,7,12.5)
    counter(p,'EVENT TIMER',-10,154,63,4,13.7)
    counter(p,'OXIDIZER',57,169.5,42,2,12.6)
    counter(p,'FUEL',57,136,42,2,12.6)
    counter(p,'HELIUM',126,154,69,4,13.3)

def contact(p,i):
    x,z=CONTACTS[i]
    # Retain both 25 mm pressings and all their individual moulded facets.
    # The contact sockets have no current anywhere in this sequence.
    d=7.63 if i==1 else 3.55
    for o in p.children:
        if part(o) in ('Socket','Shadow','LUNAR CONTACT','Lens cut'):
            o.location.y-=d*M
            if part(o)=='LUNAR CONTACT':
                o.active_material.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value=0
    s=Sheet()
    s.lathe(x,z,[(17,d-.8),(17,d+.49),(16.2,d+1.17),(15.1,d+1.17),(14.8,d+1.05)],
            ['edge','light','dull','shell'],n=36)
    if i==1:
        s.string('LUNAR CONTACT',x-7,z+23,d+.17,3.79,'print',41.2)
    else:
        s.string('LUNAR CONTACT',x,z+21,d+.19,3.79,'print',44.7)
    s.object(p,'Lamp retainer')

BANKS=(
    (('','ASC PRESS','DES REG','DES QTY',''),('CES AC','CES DC','AGS','LGC','ISS'),
     ('RCS TCA','RCS A REG','RCS B REG','DC BUS',''),('CABIN','SUIT/FAN','','','')),
    (('GLYCOL','SUIT','WATER QTY','O2 QTY',''),('ECS','RCS A','RCS B','INVERTER',''),
     ('BATTERY','BAT TEMP','AC BUS','DC BUS',''),('ASC HE','RCS A QTY','RCS B QTY','','')))
def annunciators(p,i):
    s=Sheet()
    for half in (-1,1):
        x=half*44.65+12.
        s.frame(x,244,[(88.6,68.7,4,0),(88.6,68.7,4,5.5),(87.4,67.6,3.5,6.45),(84.6,64.4,2,6.45),
                       (83.5,64.1,2,5.9)],['edge','case','light','shell'],caps=True)
        for side in (-1,1):small_screw(s,x+side*25.45,206.37,.9,3.13)
    cols,rows=CAUTION_GRID
    for j in range(cols):
        xx=(j-1.5)*41.7+12+(-3.13 if j<=1 else 3.13)
        for l in range(rows):
            z=244+(2-l)*12.61
            text=BANKS[i-1][j][l]
            # Dark grey diffusers. In particular no red DES QTY.
            s.frame(xx,z,[(41.08,12.31,1.5,5.79),(41.08,12.31,1.5,7.4),
                          (39.92,11.15,1.14,8.0),(39.52,10.68,1.04,8.13)],
                    ['black','ink','shade' if text else 'blank'],n=2,caps=True)
            if text:s.string(text,xx,z,8.23,3.88,'ink',min(len(text)*3.3,34))
            if text=='DES QTY':
                tag=pivot(p,'DES QTY',xx,z,8.13)
                tag['state']='OFF'
    s.object(p,'Strip lights')
    num_x=145 if i==1 else -147
    s=Sheet()
    s.band(num_x,245,.14,16.8,23.7,'ink')
    s.string(str(i),num_x,245,.25,16.1,'ivory')
    s.object(p,'Locator')



# -------- Hardware seen by S4 across the top of the computer ---------------
# Styles 'pad' and 'round' are the square-ended and bat toggles. 'lock'
# adds a knurled slide lock. Lever travel is set during assembly.
def screw(s,x,z,d,r=3.45,fine=False):
    n=32 if fine else 16
    a=rng.uniform(-pi/2,pi/2)
    t=rng.choice(('dull','metal','metal','metal','edge'))
    m=rng.choice(('metal','metal','dull','metal','nickel'))
    # Different captive rings fitted to the projecting lip. Two have
    # been disturbed again since painting.
    tool=Random(SEED+int(x*173)+int(z*.09))
    if fine:
        t={-199:'dull',-141:'oxide',-70:'metal',-23:'alloy',4:'shell',
           73:'nickel',124:'edge',181:'old'}.get(x,t)
        m={-141:'dull',-70:'alloy',-23:'metal',4:'dull',
           73:'metal',124:'alloy'}.get(x,m)
    # Rolled retainer and a dark counterbore.
    s.lathe(x,z,[(r*1.36,d-.24),(r*1.36,d+.1),(r*1.30,d+.31),(r*1.16,d+.31),
                 (r*1.06,d+.105),(r,d+.06)],['shell',t,t,'edge','gum'],n=n,soft=False)
    s.lathe(x,z,[(r*.97,d+.026),(r,d+.46),(r*.986,d+.61)],['shell','shell'],n,True,True)
    # The screwdriver recess has a real floor and chamfered walls.
    w=.145+rng.random()*.019
    if fine:w*=tool.uniform(.83,1.16)
    for theta in (a,a+pi):
        loops=[]
        for rr,hh,ww in ((.989,.57,w),(.987,.86,w),(.944,1.17,w),(.873,1.36,w+.022),(.726,1.51,w+.053)):
            half=atan2(ww,sqrt(rr*rr-ww*ww))
            loops.append([(x+r*rr*cos(theta+half+(pi-2*half)*2*j/n),
                           z+r*rr*sin(theta+half+(pi-2*half)*2*j/n),d+hh) for j in range(n//2+1)])
        s.join(loops,[m,m,m,m],soft=False)
        j=len(s.v)-len(loops[-1])
        s.face(range(j,j+len(loops[-1])),m)
    s.band(x,z,d+.625,1.89*r,w*r*1.98,'ink',-a)
    if fine:
        # Burrs on opposite lips of the driver recess. One flake of the
        # plating is kicked out to the side on the more-used screws.
        for side in (-1,1):
            u0=side*r*tool.uniform(.23,.43)
            v0=side*((w+.053)*r+.055)
            streak(s,x+cos(a)*u0-sin(a)*v0,z+sin(a)*u0+cos(a)*v0,d+1.564,
                   r*tool.uniform(.22,.46),tool.uniform(.087,.203),a,
                   'alloy' if side==1 else 'dull',tool)
            if tool.random()<.46:
                streak(s,x+cos(a)*u0-sin(a)*v0,z+sin(a)*u0+cos(a)*v0,d+1.566,
                       tool.uniform(.28,.67),tool.uniform(.15,.34),a+.85,'oxide',tool)
        # Wrench drift from the edge of the rotating retainer, and the
        # two tiny traces of a broken paint witness on its outer land.
        a0=tool.uniform(0.,270.)
        arc(s,x,z,1.29*r,a0,a0+tool.uniform(34.,94.),.22,d+.337,'oxide',tool)
        if x in (-70,73):
            a0=radians(-36.7 if x<0 else 77.1)
            for rr,d0 in ((1.219*r,d+.35),(r*1.455,d+.081)):
                streak(s,x+cos(a0)*rr,z+sin(a0)*rr,d0,.81,.62,a0,'repair',tool)
        # One screwdriver scuff, confined to the metal.
        for sign in (-1,1):
            t0=a+sign*.063
            s.band(x+sign*.385*r*cos(t0)-.26*r*sin(a),z+sign*.385*r*sin(t0)+.26*r*cos(a),
                   d+1.524,r*.43,.068,'dull',-t0)

def lug(q,hand,md):
    # Ears cast into the guard. The switch handle moves between them.
    r=Sheet()
    points=[(-3.62,3.04),(3.62,3.04),(3.38,6.24),(1.91,9.96),(-1.98,9.96),(-3.53,6.18)]
    # A short loft across x. z,d is a right-handed cross-section.
    r.join([[(u,z,d) for z,d in points] for u in sorted((hand*6.13,hand*7.44))],md,False,True)
    r.object(q,'Guard ear',.29)

def switch(p,x,z,d,title,throw=1,cap='pad',up='',down='',polished=False,close=False):
    # Retain the selected detent. Differences in clocking of the threaded
    # barrels, cap twist and the stops survive the locked-down nut.
    r=Random(SEED+int((x+475)*721+z*19+len(title)*76))
    q=pivot(p,'Toggle '+title,x+r.uniform(-.42,.44),z+r.uniform(-.39,.41),d,rng.uniform(-.024,.024))
    yellowed=(x,z) in ((-52,-161),(-143,-264),(-82,-258),(115,-177),(-161,-58))
    polished=polished or ((x,z) in ((165,-56),(-143,-161),(-41,-258)))
    s=Sheet()
    n=28 if close else 16
    t='nickel' if polished else r.choice(('metal','metal','dull','alloy','metal'))
    washer=r.choice(('metal','oxide','dull','edge','shell','alloy'))
    # Wear around stud holes runs with the rotation of the nut and
    # breaks up as it leaves the footprint of the washer.
    if r.random()<.41 or yellowed or polished:
        seat_marks(s,r,10.79)
        if r.random()<.28:
            a=r.uniform(-2.6,2.6)
            s.band(9.81*cos(a),9.81*sin(a),.91,1.71,.62,'seal',-a)
    # Engraved face, cup washer, asymmetric hex, stop ring and split red boot.
    s.lathe(0,0,[(10.79,-.29),(10.79,.3),(10.36,.68),(9.14,.86),(8.76,.74)],
            ['shell',washer,t,'ink'],n,False)
    s.lathe(0,0,[(8.86,.3),(9.48,1.04),(9.48,4.25),(8.38,4.94),(7.17,4.98)],
            ['edge',t,t,'dull'],6,False,False,phase=rng.uniform(-.39,.39))
    s.lathe(0,0,[(7.32,4.71),(7.14,5.26),(6.52,5.94),(5.91,6.15),(5.12,6.04)],
            ['edge',t,t,'shell'],n,True)
    s.lathe(0,0,[(5.53,5.62),(5.52,6.71),(5.16,6.98),(4.86,7.05),
                 (4.86,7.82),(4.39,8.07),(4.28,8.37),(3.4,9.24),(2.02,9.82)],
            ['witness','witness','seal','seal','witness','seal','witness','witness'],n,True,True)
    if close:
        for i in range(2):
            s.lathe(0,0,[(5.5-i*.48,6.19+i*1.2),(5.62-i*.48,6.34+i*1.2),(5.47-i*.48,6.51+i*1.2)],
                    'seal',n,True)
    if polished or yellowed or title in ('AC BUS','RATE MON','RCS B','ENG ARM','RADAR'):
        # Split witness on the bayonet cup. One narrow cheek rubs back to
        # bright alloy, while the waxed seal gathers in the opposite recess.
        tool=Random(SEED+int(x*11+z*7))
        az=tool.uniform(-166,154)
        arc(s,0,0,9.79,az,az+tool.uniform(35,79),.66,.886,'nickel' if polished else 'alloy',tool)
        t0=radians(az+130)
        for j in range(3):
            a0=t0+tool.uniform(-.096,.09)
            streak(s,9.88*cos(a0),9.88*sin(a0),.891+.008*j,tool.uniform(.75,1.32),
                   tool.uniform(.24,.65),a0+.33,tool.choice(('oxide','seal','chalk')),tool)
    s.object(q,'Hex and dust seal')
    for sign in (-1,1):lug(q,sign,t)
    a=radians((26.2 if cap!='lock' else 22.5)*throw+rng.uniform(-.78,.78))
    # positive local X turns the -Y handle down
    handle=pivot(q,'Lever',0,0,7.58)
    handle.rotation_euler.x=-a+r.uniform(-.029,.031)
    handle.rotation_euler.y=r.uniform(-.078,.078)
    handle.rotation_euler.z=r.uniform(-.042,.042)
    s=Sheet()
    s.lathe(0,0,[(2.32,.51),(2.35,8.12),(2.69,8.66),(3.38,8.95),
                 (3.72,9.55),(3.67,10.6),(3.26,11.42)],['metal',t,'shell',t,t,'dull'],n,True,True)
    if cap=='lock':
        s.lathe(0,0,[(3.8,4),(5.51,4.68),(5.61,10.56),(5.36,11.1),(4.04,11.49)],
                ['light','ivory','dull','metal'],n,True)
        for j in range(4):
            d0=5.42+j*1.22
            s.lathe(0,0,[(5.56,d0),(5.77,d0+.22),(5.52,d0+.38)],'light',n)
    s.object(handle,'Chrome shoulder')
    # The insulating fin slips over the shoulder, a mould seam around its root.
    s=Sheet()
    length=23.9+rng.uniform(-.94,.69)+r.uniform(-.43,.76)
    key=rng.choice(('green','green','green','sage','greykey'))
    if yellowed:key='used'
    if cap=='pad':
        s.frame(0,0,[(6.55,8.6,1.46,9.6),(7.26,9.35,1.73,10.26),(7.42,9.47,1.77,11.6),
                     (7.12,9.13,1.62,11.84),(7.21,9.17,1.75,12.02),
                     (7.75,10.8,2.11,length-1.26),(7.44,10.53,2.14,length-.45),
                     (6.45,9.28,2.03,length+.09)],
                [key,key,'tipedge',key,key,key,'polish' if polished else key],n=3,soft=[True,True,False,False,False,True,True],caps=True)
        # Slot along the broad face. The grey edge survives a glancing view.
        s.frame(0,0,[(2,8,.68,length+.08),(1.37,7.4,.53,length+.27)],'tipedge',n=2,caps=True)
    else:
        s.lathe(0,0,[(3.4,9.6),(4.01,10.7),(4.12,11.2),(4.01,11.5),(4.17,12.5),
                     (4.71,length-4.1),(4.58,length-2.9),(4.03,length-1.77),(3.13,length-.85),
                     (2.12,length-.32),(.72,length)],
                [key,key,'tipedge',key,key,key,key,key,key,'polish' if polished else key],n,True,True)
    if polished or yellowed:
        if cap=='pad':
            z0=r.uniform(-1.68,1.96)
            for j in range(4):
                streak(s,r.choice((-1,1))*r.uniform(1.15,2.47),z0+r.uniform(-1.1,1.1),
                       length+.109+j*.003,r.uniform(.55,2.51),r.uniform(.14,.41),
                       pi/2+r.uniform(-.62,.23),r.choice(('polish','tipedge','greykey')),r)
        else:
            # The smooth spot on top of the rounded cap.
            for j in range(len(s.indices)-2*n-1,len(s.indices)):
                if j>=0:s.indices[j]=s.slots.setdefault('polish',len(s.slots))
    s.object(handle,'Insulator')
    g=Sheet()
    # Lift the cross-pointer caption above the general bank. A locking
    # handle needs a few more millimetres for its OFF engraving.
    lift=2.92 if title=='X-POINTER' else 0
    if title:g.string(title,0,21.1+lift,.175,3.68,'print',min(34,len(title)*3.56))
    if up:g.string(up,0,14.85+lift,.176,3.12,'print')
    if down:
        drop=15.76
        if close and cap=='lock':drop=22.51
        elif close and not throw:drop=17.73
        elif down=='CLOSE' and throw<0:drop=21.44
        g.string(down,0,-drop,.175,3.45,'print')
    if g.f:g.object(q,'Detents')
    return q

def seat_marks(s,r,radius):
    # Broken crescents of burnished enamel and primer, strongest at the
    # washer, then little tool slips. Lie under the stencilled legend.
    angle=r.uniform(-95,200)
    arc(s,0,0,radius+.67,angle,angle+r.uniform(92,227),1.46,.031,'carbonized',r)
    angle+=r.uniform(35,101)
    arc(s,0,0,radius+1.48,angle,angle+r.uniform(31,74),.63,.044,'old',r)
    for j in range(r.randrange(2,6)):
        a=r.uniform(-3.12,3.13)
        rr=radius+r.uniform(.3,2.81)
        streak(s,cos(a)*rr,sin(a)*rr,.064+j*.007,r.uniform(.66,3.82),
               r.uniform(.17,.66),a+r.uniform(.9,1.85),r.choice(('old','light','carbonized','dull')),r)

def selector(p,x,z,d,title,angle=0,r=20,worn=False,stops=(),near=False):
    q=pivot(p,'Selector '+title,x,z,d)
    n=52 if near else 32
    s=Sheet()
    s.lathe(0,0,[(r+1.34,-.22),(r+1.34,.43),(r+.94,1.23),(r+.48,1.32),(r-.41,1.22)],
            ['shell','metal','edge','gum'],n,True,True)
    s.lathe(0,0,[(r-2.,1.25),(r-2.,2.28),(r-1.4,2.91),(r-.2,3.56),(r,4.53),(r-.12,10.3),
                  (r-.79,11.74),(r-2.29,12.94),(r-3.2,13.24)],
            ['black','shell','edge','case','case','case','light','case'],n,True,True)
    if worn or title in ('BATTERY MON','HELIUM MON'):
        seat_marks(s,Random(SEED+int(x)*7),r+1.12)
    # Indexing cuts round the moulding. Keep the raised grip clear.
    for j in range(21):
        a=tau*j/21.
        s.band((r-4.6)*sin(a),(r-4.6)*cos(a),13.265,.43,2.12,'edge',a)
    s.object(q,'Selector drum')
    grip=pivot(q,'Fin',0,0,12.94,radians(angle))
    s=Sheet()
    # A short wide root and a tapered casting. Flat faces, eased edges.
    s.join([[(x0*width,z0*length,t) for x0,z0 in
             ((-.38,-.99),(.38,-.99),(.56,-.68),(.21,.69),(0,1.),(-.21,.69),(-.56,-.68))]
            for width,length,t in ((18.4,r-.45,.04),(16.8,r-.9,1.65),
                                   (10.6,r-2.45,11.7),(9.13,r-3.2,12.52))],
            ['case','light','case'],False,True)
    s.object(grip,'Selector fin',.49)
    s=Sheet()
    s.band(0,r*.386,12.59,1.59,r*.53,'ivory')
    if worn:
        # Shallow silver patches follow both tapers of the actual casting.
        # Keep the paint inside its eased edge, even at the narrow end.
        def edge(z):
            v=z/(r-3.2)
            return 9.13*(.56+min(.18*(v+.68)/.31,-.35*(v+.68)/1.37))
        for j in range(13):
            z0=r*rng.uniform(-.70,.48)
            inset=rng.uniform(.42,1.12)
            h=rng.uniform(.88,3.39)
            profile=[(edge(z0+v*h)-inset+dx,z0+v*h) for dx,v in
                     ((-.11,-.53),(.18,-.3),(.24,.13),(.07,.56),(-.48,.17),(-.28,-.14))]
            s.patch(profile,12.577+j*.0032,rng.choice(('dull','metal','light')))
        # Two bare facets where the glove pinches the broader foot of
        # the fin. Stagger their ends with the direction of the scrape.
        r0=Random(SEED+int(39*x+z))
        for side in (-1,1):
            for j in range(4):
                z0=r0.uniform(-r*.68,-r*.28)
                streak(s,side*(edge(z0)-r0.uniform(.86,1.3)),z0,12.629+j*.003,
                       r0.uniform(.75,3.73),r0.uniform(.33,1.04),
                       pi/2+side*.22,r0.choice(('metal','dull','chalk','carbonized')),r0)
    if title in ('HELIUM MON','BATTERY MON','O2 QTY') or near:
        # The glove rides on the two long arrises of the fin. Follow the
        # actual profile of the casting as it narrows towards the index.
        rr=Random(SEED+int(x*4+z))
        for side in (-1,1):
            for j in range(4):
                u=rr.uniform(.11,.82)
                length=rr.uniform(.082,.213)
                a,b=[],[]
                for h in range(8):
                    v=h/7.
                    t=u+(v-.5)*length
                    edge0=side*9.13*(.56-.35*t)
                    width=sin(v*pi)*rr.uniform(.47,1.16)
                    z0=(r-3.2)*(-.68+t*1.37)
                    a.append((edge0-.39*side,z0,12.556+.005*j))
                    b.append((edge0-(.46+width)*side,z0+.05,12.556+.005*j))
                s.join([a,b] if side<0 else [b,a],rr.choice(('metal','alloy','dull','old','light')),closed=False)
        # Occasional paint loss along the foot, not through the white index.
        for j in range(6):
            streak(s,rr.uniform(-2.6,2.77),-r*.772+rr.uniform(-.26,.61),12.605+j*.003,
                   rr.uniform(.98,2.49),rr.uniform(.24,.76),rr.uniform(-.18,.15),
                   rr.choice(('carbonized','alloy','dull','edge')),rr)
    s.object(grip,'Index paint')
    disk(grip,'Pivot screw',0,-r*.32,12.62,1.96,1.06,mat['metal'],b=.28,n=16)
    box(grip,'Pivot slot',0,-r*.32,13.17,2.77,.49,.085,mat['ink'],.031,rng.uniform(0,pi))
    g=Sheet()
    if title:g.string(title,0,r+15.,.139,3.94,'print',min(63,len(title)*3.6))
    for a,label0 in stops:
        s0,c0=sin(radians(a)),cos(radians(a))
        g.band(s0*(r+3.7),c0*(r+3.7),.14,.94,3.75,'print',radians(a))
        g.string(label0,(r+7)*s0,(r+8.8)*c0,.16,3.11,'print',min(21,len(label0)*2.78),
                 align=-1 if s0>.52 else 1 if s0<-.52 else 0)
    if g.f:g.object(q,'Selector nomenclature')

def rule(s,x,z,w,h,d,title='',ends=0,shade='print',size=3.94,t=.98):
    # Rounded EL boundary. Break the line across each identifying heading.
    gap=min(w*.8,len(title)*size*.84+6) if title else -.11
    if title:s.string(title,x,z,d,size,shade,gap-6)
    for hand in (-1,1):
        def f(a,b):return (x+hand*a,z-b)
        pts=[f(gap*.5,0),f(w/2-4.6,0)]
        pts.extend([f(w/2-4.6+4.6*sin(j*pi/12),4.6-4.6*cos(j*pi/12)) for j in range(1,7)])
        pts.append(f(w/2,h))
        if ends:pts.extend([f(w/2-2.4,h+2.4),f(w/2-ends,h+2.4)])
        s.path(pts,d,t,shade)

def collar(p,x,z,d,cap=True):
    s=Sheet()
    s.lathe(x,z,[(8.61,d-.05),(8.61,d+.94),(8.17,d+1.62),(7.38,d+1.83),
                 (7.21,d+2.36),(6.96,d+3.18),(5.73,d+3.18),(5.06,d+2.75),(5.04,d+.76)],
            ['edge','metal','dull','ink','metal','metal','nickel','shell'],24,True)
    if cap:
        s.lathe(x,z,[(5.13,d+2.71),(5.46,d+7.23),(5.22,d+7.93),(4.77,d+8.4)],
                ['light','light','case'],24,True,True)
    else:
        s.lathe(x,z,[(5.27,d+.46),(5.28,d+1.06)],'black',20,True,True)
        for j in range(4):
            u=x+cos(pi*j*.5)*3.
            v=z+sin(pi*j*.5)*3.
            s.lathe(u,v,[(.61,d+1.01),(.58,d+2.42)],'dull',8,False,True)
    s.object(p,'Connector collar')



# -------- The sloped shared panel ------------------------------------------
P3_D=3.45
def panel_three(p):
    d=P3_D
    s=Sheet()
    plate(s,-298.8,.2,175.1,194.2,d,'timer')
    plate(s,-112.35,.2,195.9,194.2,d,'case')
    plate(s,90,-.03,206.7,194.53,d,'enamel')
    plate(s,290.1,.1,191.86,194.2,d,'cool')
    # A folded lip and the dark join with the projecting control panel.
    s.frame(0,-96.81,[(767,3.74,1.72,-.62),(767,3.74,1.72,1.28),(766.1,2.78,1.11,2.03)],
            ['edge','dull'],caps=True,n=3)
    s.object(p,'Rolled overhang')
    s=Sheet()
    for j,x in enumerate((-374,-321,-278,-224,-199,-141,-70,-23,4,73,124,181,207,249,301,376)):
        screw(s,x,-89.9+rng.uniform(-.65,.37),d+.01,rng.uniform(3.29,3.58),abs(x)<205)
    for x in (-374,-227,-148,9,188,224,377):
        screw(s,x,89.45,d+.05,3.14)
    s.object(p,'Panel 3 captive screws')
    # Ground rules run around groups, with a break in the header.
    s=Sheet()
    rule(s,-133,-25.1,126,56.5,d+.16,'MODE CONTROL',6)
    rule(s,-112,35.6,173,50.7,d+.16,'ATTITUDE CONTROL',13)
    rule(s,-112,82.55,173,38,d+.16,'GUIDANCE',13)
    rule(s,-270,27.4,104,25.88,d+.16,'RENDEZVOUS RADAR')
    rule(s,33,-13.2,87,43.6,d+.16,'TEMP MONITOR',8)
    rule(s,132,84,111,46,d+.16,'RCS',6)
    rule(s,137,31.45,84,50,d+.16,'QUAD',7)
    rule(s,137,-24.4,84,49.2,d+.16,'QUAD',7)
    rule(s,344,34,66,45,d+.16,'EXTERIOR LTG',14)
    s.band(82,10.5,d+.19,15.2,19.1,'ink')
    s.string('3',82,10.5,d+.25,13.2,'ivory')
    # White off labels below the three switches are the last part still
    # visible in S4. Keep the lower trim clear of guidance and its sight line.
    for x in (-134.,-83.7):s.string('ATT HOLD',x,-58.82,d+.17,3.13,'print',16.35)
    for x in (-145,-87,-34.4):s.string('PULSE',x,3.5,d+.17,3.14,'print',13.34)
    s.string('NO TRACK',-276,12,d+.19,4.0,'print')
    s.string('SIGNAL STRENGTH',-350,77,d+.17,3.34,'print',45)
    s.object(p,'Panel 3 grouping rules')
    # Flight modes are held throughout these shots. The toggle position is
    # deliberately independent of any alarms or of the computer key strokes.
    for x,t,a,cap in ((-161,'PGNS',1,'pad'),(-106,'AGS',0,'pad'),(-46,'IMU CAGE',-1,'lock')):
        switch(p,x,-58,d,t,a,cap,'ON' if x==-46 else 'AUTO','OFF',close=True,polished=x!=-106)
    for x,t in ((-168,'ROLL'),(-110,'PITCH'),(-54,'YAW')):
        switch(p,x,3.84,d,t,1,'pad','MODE CONT','DIR')
    for x,t in ((-168,'GUID CONT'),(-110,'RADAR'),(-54,'DEADBAND')):
        switch(p,x,55,d,t,1 if x!=-54 else -1,'round')
    switch(p,-355,-4,d,'RADAR TEST',-1,'round','RNDZ','OFF')
    switch(p,-311,-55,d,'SLEW RATE',-1,'pad','HI','LO')
    collar(p,-276,-3,d)
    selector(p,-253,-54,d,'SLEW',-42,18.75,True,((-52,'AUTO'),(0,'SLEW'),(60,'LGC')))
    selector(p,-348,-61,d,'TEST',34,14.,False,())
    for j in range(4):
        switch(p,90.4+28.2*j,55.9,d,str(j+1),1 if j in (0,3) else 0,'round','','OPEN')
    for i in range(2):
        for j in range(2):
            switch(p,119+j*35.5,4-i*57.3,d,'MAIN '+('A' if j==0 else 'B'),1,'pad','OPEN','CLOSE')
    strip_gauge(p,27,41.2,8,'T/W/',(-100,-50,0,50,100),34,91,d)
    selector(p,31,-55,d,'',-34,19.2,True,((-61,'RDR'),(-29,'LGC'),(9,'RCS'),(56,'Q1')),True)
    selector(p,267,37,d,'CABIN FLOOD',2,23,False,((-83,'DIM'),(82,'BRIGHT')))
    selector(p,269,-50,d,'LIGHTING',-55,19.2,False,((-71,'FIXED'),(0,'OFF'),(63,'OVHD')))
    switch(p,343,3,d,'TRACK',-1,'round','ON','OFF')
    switch(p,343,-55,d,'ANTENNA',0,'pad','S-BAND','VHF')
    switch(p,211,8,d,'CABIN',1,'lock','ON','OFF')
    for j,z in enumerate((-71,-28,29)):collar(p,-376,z,d,j>0)
    # Black signal gauge. A raised ring catches the rail lamp briefly.
    disk(p,'Receiver seat',-342,45,d+1.82,25.5,4.46,mat['edge'],.61,n=40)
    disk(p,'Receiver',-342,45,d+4.6,23.84,2.08,mat['ink'],.82,n=48)
    s=Sheet()
    for j in range(41):
        a=radians(-118+j*5.9)
        length=3.26 if j%10 else 9.
        s.band(-342+sin(a)*(10+length*.5),45+cos(a)*(10+length*.5),d+5.9,.74,length,'print',a)
    s.string('RADAR',-342,33,d+5.9,3.21,'print')
    s.object(p,'Arc legend')
    box(p,'Follower',-348,48,d+6.24,1.92,19.44,.86,mat['ivory'],.32,-.92)



# -------- Panel 1 and 2 banks ---------------------------------------------
def abort_guard(p):
    # Unarmed. The diagonal stripes are paint on a projecting guard.
    q=pivot(p,'Abort switches',123,-154,5.75)
    s=Sheet()
    s.frame(0,0,[(104,47,5,-.21),(104,47,5,5.6),(102.4,45.4,4,6.46)],['edge','case'],caps=True)
    s.frame(22,0,[(57,46,3.5,6.38),(57,46,3.5,19.05),(56,45,3,19.84),
                  (44.5,35,1.97,19.84),(43.3,33.8,1.97,19.14),(43.3,33.8,1.97,7.31)],
                 ['edge','light','guard','edge','shell'])
    # Paint lies entirely on the flat land between the two bevels.
    r=Random(SEED+154)
    for sign in (-1,1):
        for j in range(5):
            x=1.72+j*10.12
            tilt=r.uniform(.524,.586)
            s.patch([(x+u+v*tilt,sign*20+v) for u,v in
                     ((-2.4,-2.43),(2.4,-2.43),(2.4,2.43),(-2.4,2.43))],19.89,'ink')
        for j in range(4):
            z=-14.+j*9.27
            s.patch([(22+sign*25.14+u,z+u*.62+v) for u,v in
                     ((-2.79,-2.4),(2.79,-2.4),(2.79,2.4),(-2.79,2.4))],19.89,'ink')
        for x in (-47.,-10.7):
            small_screw(s,x,sign*18.76,6.48,2.24,'dull',14,r)
        for z in (-18.9,18.9):
            s.lathe(22+sign*25.5,z,[(1.66,19.84),(1.44,20.11),(.64,20.23)],
                    ['ink','dull'],12,True,True)
            s.band(22+sign*25.5,z,20.27,1.79,.47,'shell',r.uniform(-1.4,1.39))
        for j in range(6):
            streak(s,22+25.21*sign+r.uniform(-1.92,1.85),r.uniform(-18,18),19.92+j*.007,
                   r.uniform(.73,3.54),r.uniform(.31,.94),r.uniform(1.04,1.91),
                   r.choice(('old','alloy','chalk','oxide')),r)
    for x in (1,28,45):
        for j in range(5):
            streak(s,x+r.uniform(-2.3,2.02),r.uniform(-22.3,-20.77),19.97+j*.003,
                   r.uniform(.75,4.),r.uniform(.26,.91),r.uniform(-.18,.22),
                   r.choice(('chalk','edge','metal','old')),r)
    # Laminated ends of the spring hinge on the stage button.
    for z in (-12.,2.2):
        k.rod('Guard hinge',xyz(50.81,z,12.9),xyz(50.81,z+10.12,12.9),.00231,mat['edge'],q,n=14)
    k.rod('Guard axle',xyz(50.81,-13.19,12.9),xyz(50.81,13.19,12.9),.00103,mat['metal'],q,n=12)
    s.lathe(-27,0,[(18.36,6.45),(18.36,13.85),(17.61,14.78),(15.86,14.78),
                    (15.14,14.06),(15.14,10.5)],['ink','light','dull','shell','gum'],36,False)
    s.lathe(-27,0,[(14.9,6.38),(14.9,12.82),(14.38,13.52)],['shell','black'],32,True,True)
    s.frame(22,0,[(40,31,2,6.39),(40,31,2,13.51),(39,30,1.43,14.32)],['shell','black'],caps=True)
    s.string('ABORT',-27,0,13.6,4.33,'ivory',21.18)
    s.string('ABORT',22,3.48,14.43,4.61,'ivory',22.45)
    s.string('STAGE',22,-3.48,14.43,4.61,'ivory',22.45)
    for start in (11,126,265):
        arc(s,-27,0,16.63,start,start+r.uniform(16,73),.73,14.82,'carbonized',r)
    s.object(q,'Abort stage guard')

def alarm_cover(p,i):
    # The two white reset caps are not active red alarms in this scene.
    x=-151.65 if i==1 else 151.65
    s=Sheet()
    s.frame(x,-4,[(39,38,4,5.62),(39,38,4,15.7),(37.9,36.9,3.51,16.36),(32.6,31.4,2.8,16.36),
                  (31.8,30.7,2.3,13.79)],['edge','shell','black','ink'],caps=True)
    s.frame(x,-4,[(30.6,30,1.89,13.7),(30.6,30,1.89,14.78),(29,28.7,1.51,15.43)],
            ['dull','shade'],caps=True)
    s.string('MASTER',x,-.5,15.51,4.24,'ink',22.8)
    s.string('ALARM',x,-7.5,15.51,4.24,'ink',19.78)
    s.object(p,'Dark reset')

def monitor_fascia(p,i):
    # The small quadrant is separately removable. Its upper edge abuts
    # the projecting lower tongue of the timer housing on the left.
    s=Sheet()
    h=-1 if i==1 else 1
    r=Random(SEED+391*i)
    d=7.28
    x=h*29
    s.frame(x,36.27,[(53.66,50.38,3.42,5.62),(53.66,50.38,3.42,6.55),
                      (52.81,49.73,3.19,7.02),(51.69,48.68,2.78,d)],
            ['edge','case','enamel'],caps=True)
    for dx,z in ((-20.45,53.31),(21.55,17.05)):
        small_screw(s,x+dx*h,z,d+.005,2.46,'metal',14,stream=r)
    if i==1:
        # One folded cheek carries the lens and the silk-screened legend.
        # Curved fillet on both front edges, with a rebate for the bezel.
        s.frame(-22.52,91.01,[(69.18,60.14,4.24,5.58),(69.18,60.14,4.24,6.65),
                               (68.23,59.32,4.03,7.36),(67.07,58.19,3.56,7.58)],
                 ['edge','light','enamel'],caps=True,n=4)
        for dx in (-49.01,4.96):
            small_screw(s,dx,113.94,7.63,2.46,'metal',14,stream=r)
    else:
        s.frame(28.92,90.75,[(53.9,58.74,3.42,5.6),(53.9,58.74,3.42,6.58),
                             (52.9,57.65,3.04,7.09),(51.64,56.57,2.74,d)],
                ['edge','case','enamel'],caps=True)
        small_screw(s,7.93,113.67,d+.008,2.46,'dull',14,stream=r)
    s.object(p,'Pointer scale mount')
    return d

def bank_top(p,i):
    d=5.7
    s=Sheet()
    hand=-1 if i==1 else 1
    alarm_cover(p,i)
    switch(p,hand*150,-53,d,'RATE MON',1,'pad','RNDZ','LDG')
    switch(p,hand*150,-104,d,'ATT MON',1,'pad','PGNS','AGS')
    rule(s,hand*150,-28,50,92,5.91,ends=7)
    shoulder=monitor_fascia(p,i)
    switch(p,hand*31.14,33,shoulder,'X-POINTER',1,'pad','HI MULT','LO MULT')
    if i==1:
        for z,title,a in ((-11,'GUID',1),(-56,'MODE',0),(-101,'ALT',-1)):
            switch(p,165,z,5.8,title,a,'round')
    else:
        # Outboard monitor selector and two talkbacks, in the vertical chase.
        for j,z in enumerate((-23,-89)):
            switch(p,-150,z,5.8,'RCS '+('A' if j==0 else 'B'),1,'lock','MAIN','OFF')
        switch(p,32,82,shoulder,'DISPLAY',1,'round','','TEST')
        collar(p,-151,155,5.8,False)
    s.object(p,'Radar monitor section')

def bank_foot(p,i):
    s=Sheet()
    for a in (-1,1):
        for x in (-172,-91,3,88,172):
            # The upper bank and the lower crew rail use different washers.
            screw(s,x+rng.uniform(-1.2,.8),a*288,.015 if a==1 else 5.77,3.24)
    for x in (-170,170):
        for z in (157,-179,-275):
            if z>0 and (i==1 or x>0):continue
            small_screw(s,x,z,5.85 if z<0 else .12,2.69)
    s.object(p,'Panel anchors')

def talkback(s,x,z,d,lit=False):
    s.frame(x,z,[(27,11,1.5,d-.01),(27,11,1.5,d+1.2),(25.5,9.8,1.2,d+1.84)],
            ['edge','light'],caps=True)
    s.band(x,z,d+1.92,13.84,9.1,'ink')
    s.band(x,z,d+2,11.8,7.55,'edge' if not lit else 'dull')
    if lit:
        for j in range(3):s.band(x+(j-1)*3.69,z,d+2.06,1.92,7.8,'gum',.42)
    for sign in (-1,1):small_screw(s,x+sign*10.11,z,d+1.96,1.55,'shell',8)

def commanders_controls(p):
    d=5.76
    s=Sheet()
    plate(s,-73,-213,211,162.32,d,'case')
    plate(s,106,-213,145.6,162.39,d,'repair')
    rule(s,-73,-188,88,45,d+.12,'ENGINE THRUST CONT',6, size=3.47)
    rule(s,20,-136.5,87.,51.65,d+.12,'ASCENT HE',7)
    rule(s,20,-209.1,87.,64.,d+.12,'DESCENT HE',11)
    for j,x in enumerate((0,41)):
        for row,z in enumerate((-172,-248)):
            talkback(s,x,z+19.6,d,j==1 and row==1)
            switch(p,x,z,d,'',1 if row else -1,'pad','','CLOSE')
            s.string('REG '+str(j+1),x,z+28.65,d+.18,3.16,'print')
    for x,title,a in ((-143,'SHFT/TRUN',-1),(-96,'RATE SCALE',0),(-52,'ACA PROP',1)):
        switch(p,x,-161,d,title,a,'pad','','ENABLE' if x==-52 else '')
    switch(p,-97,-217,d,'THR CONT',1,'lock','','',polished=True)
    switch(p,-54,-217,d,'MAN THROT',1,'pad','','')
    switch(p,-143,-264,d,'ENG ARM',-1,'round','ASC','DES')
    switch(p,-97,-264,d,'ATT/TRANSL',0,'pad','4 JETS','2 JETS')
    switch(p,-54,-264,d,'BAL CPL',1,'round','ON','OFF')
    # A few small differences in the masks are visible between the two rows.
    selector(p,91,-215,d,'PRPLNT QTY MON',0,11.6,False,((-72,'OFF'),(0,'DES 1'),(64,'2')))
    selector(p,148,-221,d,'HELIUM MON',-43,18.13,False,((-32,'PRESS'),(22,'TEMP')))
    switch(p,104,-263,d,'TEMP/PRESS',0,'pad','ASC','DES 2')
    collar(p,153,-258,d,True)
    collar(p,-148,-207,d,False)
    s.object(p,'Main propulsion banks')
    abort_guard(p)

def pilots_controls(p):
    d=5.76
    s=Sheet()
    plate(s,-88,-213,181.2,162.4,d,'enamel')
    plate(s,91.3,-213,174.82,162.4,d,'timer')
    rule(s,-87,-138.24,165,77,d+.1,'REACTION CONTROL',7)
    for j,t in enumerate(('A','B','C','D')):
        x=-146.5+j*39.8
        for row,z in enumerate((-167,-198)):
            talkback(s,x,z+15.4,d,(j+row)==3)
            switch(p,x,z,d,'',1 if j!=2 or not row else -1,'round')
        s.string(t,x,-143.1,d+.14,3.57,'print')
    selector(p,-134,-253,d,'SYS MON',-22,15.7,False,((-51,'A'),(0,'B')))
    switch(p,-82,-258,d,'AC BUS',1,'pad','','OFF')
    switch(p,-41,-258,d,'DC BUS',1,'pad','','OFF')
    switch(p,24,-177,d,'INVERTER',1,'lock','1','2')
    switch(p,69,-177,d,'ECS',1,'pad','AUTO','OFF')
    switch(p,115,-177,d,'WATER',-1,'pad','ASC','DES')
    selector(p,41,-249,d,'BATTERY MON',-71,19.45,False,((-67,'1'),(0,'2'),(60,'3')))
    selector(p,126,-240,d,'O2 QTY',17,19.87,True,((-62,'DES'),(7,'ASC'),(71,'OFF')))
    collar(p,155,-166,d,True)
    collar(p,84,-247,d,True)
    s.object(p,'Pilot systems banks')
    stowed_marker(p)


# -------- Velvet glare shields, cue pages and stowage clip -----------------
def stowed_marker(p):
    # Capped writing implement below the right FDAI as in LOOK 27.
    # Two halves of the black fastening patch meet in compression. The
    # free end of its cloth keeper folds back on itself below the barrel.
    q=pivot(p,'Marker keeper',78.56,-140.86,5.76,.0352)
    box(q,'Keeper bedding',-1.,.44,.26,38.1,15.68,.94,mat['shell'],.42,-.052)
    box(q,'Fastening patch',-1.,.52,.99,37.,14.4,.98,mat['flock'],.39,-.016)
    s=Sheet()
    r=Random(SEED+179)
    for j in range(26):
        streak(s,r.uniform(-17.6,16.),(7 if j%3 else -6.57)+r.uniform(-.74,.67),
               1.51+j*.0037,r.uniform(.68,2.6),r.uniform(.21,.55),r.uniform(-2,2),
               r.choice(('ink','shell','gum','black')),r)
    s.object(q,'Frayed backing')
    pen=pivot(q,'Felt pen',.2,.22,6.44,-.012)
    # A single turned profile through a thin end plug, barrel and cap.
    s=Sheet()
    profile=[(-64,2.31),(-63.59,3.11),(-62.87,3.54),(-61.86,3.61),(-61.81,3.93),
             (-60.79,4.38),(-58,4.44),(-57.69,4.38),(-55.72,4.38),(-55.42,4.34),
             (-48.16,4.33),(-47.9,4.33),(-47.6,4.33),(16.,4.42),(16.3,4.74),(18.91,4.77),
             (19.34,4.48),(19.5,4.92),(20.42,5.26),(22.29,5.26),(22.46,5.04),
             (58.7,5.01),(59.18,4.86),(59.86,4.42),(60.1,4.42),(60.18,3.61),
             (62.26,3.56),(62.73,2.94),(62.77,1.87)]
    s.lathe(0.,0.,[(radius,x) for x,radius in profile],
            ['shell','cap','edge','shell','cap','pen','shell','dull','oxide',
             'sleeve','pen','metal','pen','gum','alloy','shell','black','cap','cap','pen',
             'cap','pen','cap','shell','dull','cap','pen','shell'],n=24,caps=True)
    for j in range(5):
        d=21.29+j*1.76
        s.lathe(0,0,[(5.,d),(5.19,d+.21),(5.17,d+.48),(5.,d+.69)],'pen',n=16)
    s.v=[(d,z,-x) for x,z,d in s.v]
    # Curved clip pressed from blue-black steel, polished along the bend.
    sections=[(19.45,1.24,5.03),(20.87,1.77,5.45),(22.09,1.88,5.81),
              (25.8,1.92,5.47),(27.63,1.92,5.41),(31.6,1.79,6.32),
              (53.85,1.83,6.48),(56.18,2.01,6.24),(57.15,2.13,5.77),(57.82,2.31,4.34)]
    s.join([[(x,1.77+w*z,d+h) for z,h in
             ((-.87,-.45),(.87,-.45),(1,-.08),(.87,.16),(-.87,.16),(-1,-.06))]
           for x,w,d in sections],'shell',soft=True,caps=True)
    for z in (1.02,2.43):
        streak(s,44,z,6.64,r.uniform(4.99,12.29),.32,.015,'dull',r)
    s.object(pen,'Capped barrel')
    # Velcro loop tape sewn to a short stretch of nylon. Open only at
    # the free tip. The pen rocks in the compressible pad under acceleration.
    s=Sheet()
    profile=[(6.57,1.42),(5.89,3.91),(5.13,6.44)]
    profile.extend([(5.13*cos(j*pi/19),6.44+5.14*sin(j*pi/19)) for j in range(1,20)])
    profile.extend([(-5.07,4.4),(-5.46,2.74),(-6.61,1.74),(-8.28,1.62),(-9.47,2.39)])
    def hoop(x):
        return [(x+.17*sin(.84*j+x),z,d+.11*cos(.7*j+x)) for j,(z,d) in enumerate(profile)]
    s.join([hoop(x) for x in range(-9,10,2)],'flock',soft=True,closed=False)
    for edge in (-9,9):
        s.join([hoop(edge),[(x,z*.91,d*.9) for x,z,d in hoop(edge)]],'ink',closed=False)
        s.join([hoop(edge),hoop(edge+.57)],'gum',closed=False)
    for j in range(28):
        streak(s,r.uniform(-8,8),r.uniform(-1.98,2),11.72+j*.003,r.uniform(.5,1.29),
               r.uniform(.19,.49),r.uniform(-2.48,1.65),r.choice(('ink','shell','gum','black')),r)
    s.object(q,'Keeper loop')
    keyaxis(pen,'rotation_euler',1,lambda g:-.012+.0132*shake(g,1.54,.24,.35))
    keyaxis(pen,'rotation_euler',2,lambda g:.0096*shake(g,1.33,.179,.15))

def fence(p,i):
    sign=-1 if i==1 else 1
    q=pivot(p,'Glare fence',(base.PANEL[i][2]*500+2.9)*sign,0)
    s=Sheet()
    # Taper below the hanging card, with a floating return on the light side.
    path=[(-290,-4),(290,-4),(290,61),(286,67),(238,72),(177,78),(146,91),
          (109,109),(35,128),(-135,133),(-191,125),(-274,102),(-290,91)]
    s.join([[(u,z,d) for z,d in path] for u in (-2.54,2.54)],'flock',caps=True)
    s.object(q,'Riveted blind',.88)
    # Rolled shadow edge around the visible contour. On the inner side, the
    # rivets are pitch-black, with occasional touched-up washers.
    k.tube('Folded binding',[xyz(-1.12*sign,z,d) for z,d in path[2:]],.00178,mat['gum'],q,res=1)
    s=Sheet()
    space=263.
    for j in range(12):
        z=-space+2*space*j/11+rng.uniform(-1.,1.)
        small_screw(s,13.,z,2.54,rng.uniform(2.2,2.56),'shell')
    s.frame(12,0,[(18,557,3,2.3),(18,557,3,2.75)],'gum',caps=True)
    # Put the milled heads on the inside face.
    s.v=[(-sign*d,z,x) for x,z,d in s.v]
    if sign<0:s.f=[tuple(reversed(a)) for a in s.f]
    s.object(q,'Blind studs')
    bound_edge(q,i,path)
    for z in (-215,9,207):
        box(q,'Flange',-sign*4.17,z,2.81,11,21.5,4.29,mat['ink'],.86)
        disk(q,'Corner bolt',-sign*6.37,z,5.26,2.83,1.47,mat['shell'],.24,n=12)

def bound_edge(q,i,path):
    # Only the +X face of each screen faces a camera. Crew-left sees
    # the inside of its bind. S3 sees the outside of the other, close
    # and soft along the edge of the image. No reflective strip here.
    r=Random(SEED+173*i)
    s=Sheet()
    profile=[(20.24,2.49),(20.84,3.16),(21.66,3.59),(22.81,3.75),
             (31.29,3.65),(32.45,3.39),(33.06,2.49)]
    s.join([[(d+.22*sin(.034*z)+.48*sin(.061*z),z+.38*sin(.74*d),u+.08*cos(.026*z))
             for d,u in profile] for z in range(-277,230,8)],
           'gum',soft=True,closed=False)
    for j,z in enumerate((-254.,-187.,-113.,-45.,22.,94.,156.,208.)):
        z+=r.uniform(-1.85,1.4)
        x=r.uniform(25.71,27.84)
        # Dark blind rivets with a little exposed oxide on two shoulders.
        s.lathe(x,z,[(3.63,3.51),(3.61,4.1),(3.43,4.33),(2.91,4.36),
                     (2.69,4.76),(2.12,4.97),(1.17,5.04),(.73,4.71)],
                ['ink','shell' if j in (1,4) else 'tape','gum','shell','ink','tape','black'],
                n=14,soft=True,caps=True)
    # Worn runs in the flock where the laminate folds down.
    for x,z in ((43,-205),(39,-118),(47,-39),(44,23),(48,105)):
        for j in range(8):
            streak(s,x+r.uniform(-6.31,6.14),z+r.uniform(-12.1,8.15),2.62+j*.005,
                   r.uniform(2.36,13.2),r.uniform(.38,1.86),r.uniform(1.29,1.76),
                   r.choice(('ink','gum','flock','tape')),r)
    # The binding and its wear lie in the y-z plane.
    s.v=[(d,z,x) for x,z,d in s.v]
    s.f=[tuple(reversed(a)) for a in s.f]
    s.object(q,'Felt binding')
    if i==1:
        # Catch the camera-side edge of the commander’s anti-glare hood.
        edge=[xyz(2.01,z,d-.73) for z,d in path[3:-1]]
        k.tube('Turned welt',edge,.00123,mat['ink'],q,res=1)

def cue_fittings(p):
    # Two stand-offs transfer the jaw load to the top flange of panel 1.
    for x in (-21,24):
        k.rod('Bracket pin',xyz(x,66,-127),xyz(x,66,-6),.00317,mat['shell'],p)
        for d,r,h in ((-116,6.,12.),(-11.,5.83,7.8)):
            disk(p,'Bracket collar',x,66,d,r,h,mat['edge'],.72,n=16)
    box(p,'Card head rail',0,65,-6,118,16,5,mat['edge'],.83)
    box(p,'Paxolin',.4,-.37,-3.85,122,130,1.87,mat['fiber'],.65,.014)
    clip=pivot(p,'Spring clip',2.9,63,0,-.103)
    box(clip,'Spring jaw',0,3.4,1.63,27,16.82,2.36,mat['metal'],.67)
    box(clip,'Felt',0,-5.61,1.05,27,4.3,1.65,mat['gum'],.54)
    box(clip,'Pressure shoe',0,-4.7,2.89,28.9,5.2,2.38,mat['light'],.51)
    s=Sheet()
    for side in (-1,1):
        small_screw(s,side*9,6,2.8,2.0,'edge')
        k.rod('Barrel',xyz(7.11*side,.7,4.04),xyz(14.48*side,.7,4.04),.00252,mat['nickel'],clip,n=16)
    k.rod('Pin',xyz(-16,.7,4.04),xyz(16,.7,4.04),.00136,mat['edge'],clip,n=12)
    wire=[xyz(-6.9+13.8*j/112,.7+2.11*cos(tau*j/14),4.04+2.11*sin(tau*j/14)) for j in range(113)]
    k.tube('Jaw spring',wire,.00049,mat['metal'],clip,res=1)
    s.object(clip,'Jaw fasteners')

def ruled_page(s):
    def line(x,z,x1,z1,t=.28,m='type'):
        n=max(1,int(hypot(x1-x,z1-z)/3.1))
        s.path([(x+(x1-x)*j/n,z+(z1-z)*j/n) for j in range(n+1)],.172,t,m)
    def text(st,x,z,h=2.9,align=-1,m='type',w=None):
        s.string(st,x,z,.198,h,m,w if w else min(len(st)*h*.86,97),align,space=.16)
    text('LUNAR LANDING',-52,44.22,4.8,w=58.)
    text('LM',26,45.4,4.0,1)
    line(-53,40,53,40,.81)
    for z in (37,-24,-53):line(-52,z,52,z,.56)
    for x in (-52,-34,52):line(x,37,x,-53,.44)
    line(19,37,19,-24,.37)
    rows=[
        ('P63','POWERED DESCENT',''),
        ('','ENG ARM','DES'),
        ('','THR CONT','AUTO'),
        ('','EVENT TIMER','START'),
        ('','ROLL RIGHT',''),
        ('','LDG RADAR',''),
        ('P64','APPROACH',''),
        ('','ATT HOLD',''),
        ('P66','RATE OF DESCENT','')]
    for j,row in enumerate(rows):
        z=33.5-j*6.73
        for u,t in enumerate(row):
            if t:text(t,(-49,-30.7,22.4)[u],z,2.87 if not row[0] else 3.01,m='type')
        line(-52 if j in (5,7) else -34,z-3.17,52,z-3.17,.39 if j in (5,7) else .18)
    for j,t in enumerate(('CONTACT LIGHT','ENGINE STOP','ENG ARM     OFF')):
        text(t,-30.7,-29.7-8.8*j,3.18)
        line(-33,-33.9-8.8*j,52,-33.9-8.8*j,.24)
    text('LDG',-49,-29.7,3.)
    text('CHECK',51,-59,2.65,1,m='pencil')
    # Small pencil ticks and one double underline on the approach line.
    for j in (1,2,3):
        z=33.5-j*6.73+rng.uniform(-.7,.1)
        line(41.4,z,43.7,z-1.65,.54,'pencil')
        line(43.7,z-1.65,48.38+rng.random(),z+2.35,.44,'pencil')
    line(-31,-10.28,-5.15,-10.14,.51,'pencil')
    line(-29,-10.84,-4.52,-10.65,.26,'pencil')

def leaf(p,j):
    x,z,a,thickness,colour=((-3.4,-2.7,.022,.81,'manila'),(2.21,-1.4,-.021,.51,'pulp'),
                          (1.17,-2.25,.012,.38,'pulp'),(0.,0.,0.,.36,'paper'))[j]
    q=pivot(p,'Leaf',x,z,(-2.02,-1.24,-.6,0)[j],a)
    s=Sheet()
    nx=26
    nz=30
    for b in (0.,-thickness):
        rows=[[(121.*(u/nx-.5),130*(v/nz-.5),b) for u in range(nx+1)] for v in range(nz+1)]
        if b:rows=rows[::-1]
        s.join(rows,colour,soft=True,closed=False)
    for start,end in (((-60.5,65),(-60.5,-65)),((-60.5,-65),(60.5,-65)),((60.5,-65),(60.5,65)),((60.5,65),(-60.5,65))):
        n=nz if start[0]==end[0] else nx
        s.join([[(start[0]+(end[0]-start[0])*u/n,start[1]+(end[1]-start[1])*u/n,b)
                 for u in range(n+1)] for b in (-thickness,0)],'endgrain',closed=False)
    if j==3:
        ruled_page(s)
        # Smudged graphite in the thumbed margin and broken pencil line.
        rt=Random(SEED+631)
        for i in range(16):
            x0,z0=rt.uniform(54.92,59.4),rt.uniform(-60.44,-38.19)
            streak(s,x0,z0,.154+i*.003,rt.uniform(.62,3.44),rt.uniform(.21,.59),
                   rt.uniform(.93,1.81),'endgrain' if i%4 else 'manila',rt)
        for i in range(7):
            x0=rt.uniform(-38.,-15.)
            streak(s,x0,-62+rt.uniform(-.29,.29),.155+i*.004,rt.uniform(.67,4.07),
                   rt.uniform(.15,.43),rt.uniform(-.27,.27),'manila',rt)
    if j<3:
        # Offset index tabs with clipped corners. They continue under the leaf.
        tx=(-42,10,32)[j]
        steps=[(-71,8.61),(-69.57,10),(-68.,10),(-66.,10),(-64.,10)]
        for depth in (-.041,-thickness+.031):
            s.join([[(tx+u*w/5,z,depth) for u in range(-5,6)] for z,w in steps],
                    ('manila','endgrain','pulp')[j],True,closed=False)
        s.join([[(tx+u*8.61/5,-71,d) for u in range(-5,6)] for d in (-thickness+.031,-.041)],
                'endgrain',closed=False)
        s.string(('P63','P64','P66')[j],(-42,10,32)[j],-68.45,.073,2.49,'type')
    def bend(v,shock=0.):
        x,z,d=v
        u=x/121+.5
        w=.5-z/130
        warp=(.45*sin(5*u+1.4*w)+.58*cos(8*w-2*u)-.36*sin(7*u+7*w))*w
        lift=u**5*w**5
        offset=(.46*j*w+w*warp+(0.,1.25,5.6,12.4)[j]*lift+
                (.36*j+.15)*w**4*(1-u)**2)
        # Soft rolled fore edge, and a narrow dog-ear where it has
        # been turned most often. The printing bends with the stock.
        wear=max(0.,u+w-1.83)
        offset+=shock*(w**2*.195+1.23*lift)+(0.,.6,1.15,2.43)[j]*(wear/.17)**1.4
        v=(w**5*max(0.,-cos(14*u+.32*j)))*.46
        return (x-.114*offset*lift+.087*w*sin(.116*z+j),
                z+.268*offset*lift+v,d+offset+.34*v)
    flat=s.v
    s.v=[bend(v) for v in flat]
    leaf=s.object(q,'Cue paper')
    if j>1:
        leaf.shape_key_add(name='Rest')
        a=leaf.shape_key_add(name='Corner')
        a.slider_min=-1.
        a.data.foreach_set('co',np.asarray([xyz(*bend(v,3.48 if j==2 else 7.29))
                                            for v in flat],dtype=np.float32).reshape(-1))
        for g in G_KEYS:
            # The two loose corners have different stiffnesses. Sustained
            # vibration during braking is weak next to the initial kick.
            resonance=base.smooth((g-base.FULL)/3.2)*(.049*sin(1.88*g+j)+.024*cos(2.31*g-j))
            a.value=shake(g,1.27-.07*j,.159,.41*(3-j))+.019*sin(.58*g)+resonance
            a.keyframe_insert('value',frame=g)
        base._linear(leaf.data.shape_keys)

def adhesive(p,j):
    q=pivot(p,'Tape tab',(-41.8,40.8)[j],(64.,64.4)[j],0,(-.093,.138)[j])
    s=Sheet()
    # Tear the edge unevenly and bridge the actual thickness of the rail.
    xs=[-10+j for j in range(21)]
    edge=[rng.uniform(-1.07,.86) for u in xs]
    crest=[rng.uniform(-.51,1.04) for u in xs]
    rows=[(-18.3,.36),(-14,.41),(-9,.37),(-3,.38),(1.6,.45),
          (2.35,.41),(4,-.14),(6.1,-1.38),(8.82,-3.37),(9.72,-5.2),(10.1,-8.8)]
    s.join([[(x,z+(edge[k] if not i else crest[k] if i==len(rows)-1 else 0.),
              d+.048*sin(.8*x+z*.4)+.05*cos(.56*x)) for k,x in enumerate(xs)]
              for i,(z,d) in enumerate(rows)],'linen' if j==1 else 'manila',soft=True,closed=False)
    if j==0:
        s.patch([(-11,-12),(6,-13),(10.4,-12.3),(11,-6.47),(-11.6,-5.3)],.65,'patch')
        s.band(-9.6,-9.1,.69,.45,5.09,'endgrain',.05)
    s.object(q,'Patched keeper' if j==0 else 'Linen keeper')

def card(p):
    p.location=base.CARD
    cleanup(list(p.children))
    cue_fittings(p)
    for i in range(PAGES):leaf(p,i)
    for i in range(TAB_COUNT):adhesive(p,i)


# -------- Finish: mostly clean aeroplane paint ------------------------------
# Two fine-scale textures. Factory colour variation stays attached to the
# part and tooling/handling wear is placed explicitly at the working edge.
def finish_coat(m,strength=.22,texture=1100,rough_span=.21,relief=.000033):
    nt=m.node_tree
    n=nt.nodes
    link=nt.links.new
    p=n.get('Principled BSDF')
    for nd in list(n):
        if nd.type not in ('BSDF_PRINCIPLED','OUTPUT_MATERIAL','BLACKBODY'):n.remove(nd)
    co=n.new('ShaderNodeTexCoord')
    co.location=(-1310,240)
    def noise(scale,x,y,detail):
        tex=n.new('ShaderNodeTexNoise')
        tex.location=(x,y)
        tex.inputs['Scale'].default_value=scale
        tex.inputs['Detail'].default_value=detail
        tex.inputs['Roughness'].default_value=.63
        link(co.outputs['Object'],tex.inputs[0])
        return tex.outputs['Fac']
    broad=noise(78,-1070,610,3.5)
    tooth=noise(texture,-1070,-140,2.)
    geo=n.new('ShaderNodeNewGeometry')
    geo.location=(-1070,205)
    def combine(a,b,x,y,factor):
        mix=n.new('ShaderNodeMixRGB')
        mix.location=(x,y)
        mix.inputs[0].default_value=factor
        link(a,mix.inputs[1])
        link(b,mix.inputs[2])
        return mix.outputs['Color']
    varied=combine(broad,geo.outputs['Random Per Island'],-831,480,.2)
    dye=combine(varied,tooth,-630,480,.51)
    ramp=n.new('ShaderNodeValToRGB')
    ramp.location=(-403,450)
    low,high=ramp.color_ramp.elements
    low.position=.24
    high.position=.76
    color=tuple(m.diffuse_color)
    low.color=tuple(color[j]*(1-strength*(.99+.061*j)) for j in range(3))+(1,)
    high.color=tuple(min(.9,color[j]*(1+strength*(.96+.039*j))) for j in range(3))+(1,)
    link(dye,ramp.inputs[0])
    link(ramp.outputs['Color'],p.inputs['Base Color'])
    roughness=n.new('ShaderNodeMapRange')
    roughness.location=(-340,100)
    for i,v in enumerate((.214,.794,max(.11,m.roughness-rough_span),min(.89,m.roughness+rough_span))):
        roughness.inputs[i+1].default_value=v
    link(combine(varied,tooth,-681,50,.3),roughness.inputs[0])
    link(roughness.outputs[0],p.inputs['Roughness'])
    bump=n.new('ShaderNodeBump')
    bump.location=(-286,-232)
    bump.inputs['Strength'].default_value=.36
    bump.inputs['Distance'].default_value=relief
    link(tooth,bump.inputs['Height'])
    link(bump.outputs[0],p.inputs['Normal'])

def weather():
    for tag in ('case','enamel','light','edge','cool','old','timer','repair'):
        finish_coat(mat[tag])
    for tag in ('green','sage','greykey','polish','used'):
        finish_coat(mat[tag],.093,538,.19,.000027)
    for tag in ('dull','metal','nickel','oxide','alloy'):
        finish_coat(mat[tag],.14,952,.18,.000024)
    for tag in ('shade','blank'):
        finish_coat(mat[tag],.093,736,.123,.000018)
    finish_coat(mat['loop'],.485,2897,.17,.00012)
    finish_coat(mat['flock'],.21,715,.18,.00012)
    finish_coat(mat['paper'],.098,731,.1,.000037)
    finish_coat(mat['white'],.106,690,.109,.000009)
    finish_coat(mat['cross'],.077,385,.073,.000017)

def streak(s,x,z,d,length,width,angle,m,r):
    # A tiny taper at either end with an irregular side.
    c,a=cos(angle),sin(angle)
    lo=[]
    hi=[]
    n=max(4,min(24,int(length/.46)))
    for j in range(n+1):
        t=j/n
        u=length*(t-.5)
        w=width*.5*(sin(t*pi)**.64+.015)
        bias=r.uniform(-.13,.13)*width
        for out,v in ((lo,bias-w*r.uniform(.42,1.09)),(hi,bias+w*r.uniform(.48,1.04))):
            out.append((x+c*u-a*v,z+a*u+c*v,d))
    s.join([lo,hi],m,closed=False)

def arc(s,x,z,radius,start,end,w,d,m,r):
    inn=[]
    out=[]
    n=max(7,int(abs(end-start)/3.2))
    for j in range(n+1):
        u=j/n
        a=radians(start+u*(end-start))
        width=w*(.02+sin(pi*u)**.48)*r.uniform(.72,1.12)
        for row,v in ((inn,radius-width*.5),(out,radius+width*.5)):
            row.append((x+cos(a)*v,z+sin(a)*v,d))
    s.join([out,inn],m,closed=False)

def lip(p):
    # Only the bottom return of panel 3 is within the S4 frame. The thin
    # rubs concentrate where a hand slides up to the mode switches.
    r=Random(SEED+7)
    s=Sheet()
    for x,z,run in [(-148,-95.71,28.7),(-104,-95.5,17.78),(-72,-95.48,19.7),
                    (-52,-95.58,13.14),(24,-95.61,21.12),(128,-95.66,7.3)]:
        for j in range(8):
            u=x+r.uniform(-.5,.5)*run
            length=r.uniform(.68,6.74)
            w=r.uniform(.058,.46)
            angle=r.uniform(-.03,.03)
            # The face starts to roll over here. The exposed metal fragments.
            v=z+r.uniform(.02,.55)
            streak(s,u,v,P3_D+.043+j*.0023,length,w*1.78,angle,'old',r)
            if j%3:streak(s,u-.09,v-.08,P3_D+.077+j*.002,length*.7,w,angle,'dull',r)
    for x,z in [(-141,-89.9),(-70,-90),(-23,-89.6),(4,-90),(73,-89.8),(124,-89.9)]:
        for j in range(4):
            a=r.uniform(0,tau)
            l=r.uniform(.65,2.53)
            rr=r.uniform(4.4,5.2)+l*.4
            streak(s,x+rr*cos(a),z+rr*sin(a),P3_D+.042+j*.004,l,r.uniform(.071,.224),a+.29,'light',r)
        a=r.uniform(-67,49)
        arc(s,x,z,4.94,a,a+r.uniform(38,97),.24,P3_D+.069,'old',r)
        if x!=-70:
            a+=r.uniform(95,245)
            arc(s,x,z,5.27,a,a+r.uniform(26,84),r.uniform(.16,.36),P3_D+.072,'carbonized',r)
    for x,z in [(-161,-58),(-106,-58),(-46,-58)]:
        for j in range(11):
            a=r.uniform(-pi+.61,-.31)
            rr=r.uniform(10.9,16.)
            streak(s,x+rr*cos(a),z+rr*sin(a),P3_D+.066+j*.002,
                   r.uniform(.39,2.42),r.uniform(.09,.29),a+.5,
                   r.choice(('old','light','cool')),r)
        arc(s,x,z,11.05,206,294,.74,P3_D+.053,'carbonized',r)
    for j in range(11):
        # Local, almost invisible grazing brush marks near the selector.
        streak(s,r.uniform(-138,-89),r.uniform(-89,-74),P3_D+.021+j*.002,
               r.uniform(.43,4.73),r.uniform(.04,.12),.42+r.uniform(-.11,.052),r.choice(('old','light')),r)
    # A few broad glancing scuffs below the seam. All on the flat
    # part of the overhang, they break up at the rolled lower edge.
    for j,(x,z,ang) in enumerate(((-157,-95,.053),(-132,-94.57,.12),(-94,-94.76,-.029),
                                 (-63,-95.15,-.081),(13,-94.79,.005),(59,-95.37,.036),
                                 (87,-94.49,.093),(113,-94.75,.041))):
        streak(s,x,z,P3_D+.031+j*.003,r.uniform(5.27,14.3),r.uniform(.126,.29),ang,
               'carbonized' if j%2 else 'old',r)
        for k in range(r.randint(1,3)):
            u=x+r.uniform(-3.8,3.35)
            v=z+r.uniform(-.29,.24)
            streak(s,u,v,P3_D+.105+k*.003,r.uniform(.55,3.12),r.uniform(.19,.59),
                   ang+r.uniform(-.034,.059),r.choice(('old','light','alloy','dull')),r)
    s.object(p,'Lower rail wear')

def handprints(s,r,x,z,d,radius,a):
    # Irregular crescents, faded into the surrounding paint by broken
    # coverage. Only where the cuff brushes, at the edge of the knobs.
    for j in range(5):
        start=a+r.uniform(-17,6)+j*r.uniform(6,18)
        arc(s,x,z,radius+r.uniform(1.36,4.22),start,start+r.uniform(16,55),
            r.uniform(1.15,3.44),d+.012+j*.003,'smear' if j==0 else 'haze',r)
    for j in range(9):
        ang=radians(a+r.uniform(-5,63))
        rr=radius+r.uniform(1.55,7.58)
        streak(s,x+rr*cos(ang),z+rr*sin(ang),d+.05+.002*j,
               r.uniform(1.58,5.46),r.uniform(.22,.91),ang+pi*.5+r.uniform(-.4,.26),
               r.choice(('haze','carbonized','old','smear','haze')),r)

def upper_wear(p,i):
    # Most of the lacquer is intact after four days in flight. Wear is
    # confined to the rolled edges, screw holes and places a tool slides
    # between removable covers. Widths in mm.
    r=Random(SEED+91*i)
    s=Sheet()
    shade=('old','carbonized','old','chalk','old')
    bright=('light','alloy','dull','metal','edge')
    sign=1 if i==1 else -1
    edges=[(sign*59.2,24.62,5.59,.024,17),
           (sign*150.,24.47,5.59,.031,11),
           (sign*85.05,-119.9,5.82,pi/2,10),
           (-sign*173.,-130.27,5.7,-.018,6),
           (-sign*173.,-18.2,5.7,pi/2,17),
           (-sign*101.,-291.9,5.76,.061,26),
           (sign*18.,-291.5,5.76,-.07,19)]
    if i==1:
        edges.extend([(31.9,-218.,5.76,pi/2,22),(-25.2,122.92,5.66,.029,22),
                      (-47.31,164.2,5.66,pi/2,18),(117.,-134.39,5.76,-.023,14)])
    else:
        edges.extend([(2.37,-166.,5.76,pi/2,18),(-56,122.99,5.7,.007,19),
                      (71.,-134.6,5.76,.038,15),(42.,122.8,5.7,.006,17)])
    for x,z,d,a,run in edges:
        for j in range(r.randint(3,5)):
            w=r.uniform(.33,1.04)
            length=r.uniform(1.21,5.52)
            u=r.uniform(-.5,.5)*run
            v=r.uniform(-.65,.62)
            x0=x+u*cos(a)-v*sin(a)
            z0=z+u*sin(a)+v*cos(a)
            theta=a+r.uniform(-.157,.176)
            streak(s,x0,z0,d+.026+.003*j,length,w,theta,r.choice(shade),r)
            if r.random()<.78:
                streak(s,x0-.11,z0+.07,d+.052+.003*j,length*.77,w*.67,theta,r.choice(bright),r)
    # Subtle traces from removing the covers at the corners of the senders.
    for x,z,d in ((157,26,5.59),(14,31,5.59),(123,-126,5.82)):
        for j in range(7):
            streak(s,sign*(x+r.uniform(-2,2)),z+r.uniform(-1,2),
                   d+.024+.002*j,r.uniform(.59,4.72),r.uniform(.11,.43),r.uniform(-.67,.07),
                   r.choice(('old','edge','light')),r)
    # Two operational clusters with wear from handling during tests.
    high_contact=(
        ((148,-221,18.1,206),(91,-215,11.6,263),(-97,-217,10.4,102),
         (-143,-264,10.4,177),(-143,-161,10.4,256),(41,-172,10.4,288)),
        ((41,-249,19.5,177),(126,-240,19.8,245),(-134,-253,16.3,242),
         (-82,-258,10.5,110),(-41,-258,10.5,332),(69,-177,10.5,246)))
    for x,z,radius,a in high_contact[i-1]:
        handprints(s,r,x,z,5.76,radius,a)
    s.object(p,'Access edge abrasions')

def selector_wipes(p,i):
    s=Sheet()
    r=Random(SEED+i*33)
    for x,z,rad,d,angle in {1:((148,-221,18.13,5.76,58),(91,-215,11.6,5.76,175)),
                            2:((41,-249,19.45,5.76,137),(126,-240,19.87,5.76,284)),
                            3:((31,-55,19.2,3.45,251),(269,-50,19.2,3.45,32))}[i]:
        for j in range(5):
            a=angle+j*17+r.uniform(-12,15)
            b=a+r.uniform(7,44)
            arc(s,x,z,rad+r.uniform(1.76,3.73),a,b,r.uniform(.16,.67),d+.057+j*.003,
                r.choice(('carbonized','light','old')),r)
    s.object(p,'Selector rubs')

def wiped_glass(p,half_x,half_z,d,r,side,print_size=0):
    # Lint trapped in the gasket, a tiny dragged crescent of oil and
    # a few interrupted ridges of a partial print just inside the border.
    s=Sheet()
    for j in range(3):
        us=side if j!=1 else -side
        vs=1 if not j else -1
        for n in range(r.randint(4,10)):
            u=us*(half_x-r.uniform(.88,5.37))
            v=vs*(half_z-r.uniform(.88,6.7))
            if n%3==0:v*=r.uniform(.45,.92)
            streak(s,u,v,d+n*.0023,r.uniform(.38,1.66),r.uniform(.26,.82),
                   r.uniform(-2.4,1.5),r.choice(('dust','smear','haze')),r)
    if print_size:
        x=side*(half_x-6.32)
        z=-half_z+5.36
        for j in range(4):
            t0=230 if side>0 else 195
            arc(s,x,z,5.-j*.54,t0+r.uniform(-7,12),t0+r.uniform(58,95),
                r.uniform(.32,.95),d+.032+.0023*j,'smear' if j<2 else 'haze',r)
        x=side*(half_x-10.7)
        z=half_z*r.uniform(.39,.63)
        for j in range(print_size):
            a=(138 if side>0 else -45)+r.uniform(-13,17)
            arc(s,x,z,2.56+j*.488,a,a+r.uniform(25,86),r.uniform(.16,.38),d+.041+j*.002,
                'haze' if j%5 else 'smear',r)
        for j in range(4):
            streak(s,side*(half_x-r.uniform(.88,4.1)),half_z*r.uniform(-.74,-.21),
                   d+.063+j*.003,r.uniform(4.5,12.7),r.uniform(.21,.44),1.71+r.uniform(-.17,.28),
                   'dust' if j==0 else 'smear',r)
    s.object(p,'Lens wipe')

def dial_residue(p,i):
    r=Random(SEED+19*i)
    s=Sheet()
    # Broken grease arcs bedded into the land of the retainer. Each
    # follows the actual rounded corner, clear of the open aperture.
    for x,z,angle in ((40.5,58.5,0),(-40.5,-56.5,180),(40.5,-56.5,270)):
        for k0 in range(3):
            a=angle-11+r.uniform(-9,10)
            arc(s,x,z,3.56-k0*.57,a,a+108.1,r.uniform(.43,.89),26.233+.006*k0,'oil',r)
        for k0 in range(3):
            a=radians(angle+r.uniform(-18,93))
            streak(s,x+cos(a)*3.36,z+sin(a)*3.36,26.29+.007*k0,
                   r.uniform(.7,3.21),r.uniform(.17,.57),a+pi*.5,r.choice(('oxide','dull','edge')),r)
    for x,z in ((43.4,5),(-43.4,25),(39,-59.2),(-28,61.58)):
        for j in range(4):
            a=pi/2 if abs(z)<40 else .02
            streak(s,x+r.uniform(-.44,.35),z+r.uniform(-.44,.25),
                   26.27+j*.005,r.uniform(1.24,4.82),r.uniform(.31,.86),a,
                   r.choice(('shell','oil','edge','dull')),r)
    s.object(p,'Corner deposits')
    wiped_glass(p,38.72,54.1,24.17,r,1 if i==1 else -1,12 if i==1 else 6)

def pads(p,i):
    # Sparse square hook-and-loop pads visible on the flight panels.
    r=Random(SEED+31*i)
    padcoords={
        1:((-163,-227,5.76),(-23,-281,5.76),(134,-280,5.76)),
        2:((161,-199,5.76),(-112,-281,5.76),(85,-273,5.76)),
        3:((-229,68,3.45),(196,23,3.45),(196,-16,3.45),(196,-62,3.45),(96,-74,3.45),(370,-78,3.45))}
    for j,(x,z,d) in enumerate(padcoords[i]):
        w=r.uniform(10.3,13.2)
        v=r.uniform(9.8,12.3)
        a=r.uniform(-.109,.138)
        pad=pivot(p,'Stowage pad',x+(1.32 if i==3 and x==96 else 0),z,d,a)
        s=Sheet()
        s.frame(.11,-.16,[(w+1.18,v+.86,.71,-.09),(w+.46,v+.52,.53,.26),
                           (w+.16,v+.32,.49,.47)],['old','fiber'],n=2,caps=True)
        s.frame(0,.0,[(w,v,.61,.35),(w-.12,v-.12,.61,.74),
                       (w-.51,v-.5,.59,1.26)],['patch','loop'],n=2,caps=True)
        near=i==3 and x==96
        rf=Random(SEED+46*j+i)
        for _ in range(14 if not near else 58):
            u=rf.uniform(-.48,.48)*w
            z0=rf.choice((-1,1))*(v*.5-.3+rf.uniform(-.39,.11))
            streak(s,u,z0,1.29+rf.uniform(0,.07),rf.uniform(.41,1.59),rf.uniform(.096,.33),
                   rf.uniform(0,pi),rf.choice(('endgrain','hook','hookB','loop')),rf)
        if near:
            # The little patch above the computer fills about a hundred
            # pixels. Short felt loops are brushed flat down one side.
            for row in range(27):
                for col in range(29):
                    u=(col-14)*((w-.91)/28)+rf.uniform(-.087,.087)
                    z0=(row-13)*((v-.78)/26)+rf.uniform(-.121,.121)
                    fade=abs(u*.52-z0*.31-1.)<1.4
                    if rf.random() < (.39 if fade else .06):continue
                    lean=rf.uniform(-.098,.21)
                    raised=rf.uniform(.07,.23) if not fade else .042
                    z1=rf.uniform(.083,.19)
                    spec='hook' if rf.random()<.52 else 'hookB' if rf.random()<.46 else 'loop'
                    s.join([[(u+t,z0+offset,1.23+h) for t,offset,h in
                             ((-.128,0,0),(lean*.75,.111,raised+.073),(.13+lean,.19,0))]
                            for z0 in (z0,z0+z1)],spec,soft=True,closed=False)
        else:
            for j1 in range(11):
                streak(s,rf.uniform(-.41,.41)*w,rf.uniform(-.41,.41)*v,
                       1.3+.003*j1,rf.uniform(.69,2.62),rf.uniform(.21,.73),
                       rf.uniform(-.61,.28),rf.choice(('hook','hookB','loop')),rf)
        s.object(pad,'Stowage pads')



# -------- Stamped indexes and raised cross-pointer blades ------------------
def bridge(p):
    # Both tapes read against the stationary blade at their right edge.
    # Black points on the negative scale, white on charcoal for altitude.
    q=pivot(p,'Cursor carriage',0,0)
    s=Sheet()
    s.frame(0,-.14,[(3.68,96,.63,20.38),(3.68,96,.63,21.19),
                    (3.19,95.5,.62,21.53)],['shell','ink'],caps=True)
    for z in (-24.92,24.13):
        s.band(0,z,21.58,1.49,43.02,'minor')
    s.frame(38.66,0,[(3.94,94,.41,20.31),(3.94,94,.41,21.47),
                        (3.62,94,.33,21.71)],['shell','ink'],caps=True)
    for rate,x in enumerate((.86,39.88)):
        # Folded blade, pinned through the small heel. A contrasting key
        # works on both sides of zero at the beginning of the take.
        def arrow(t):
            v=[(-1.,-3.32-t),(4.2,-3.32-t),(11.9+t,0),
               (4.2,3.32+t),(-1.,3.32+t)]
            return [(x-u,z) for u,z in v[::-1]]
        s.join([[(u,z,d) for u,z in arrow(extra)]
                for d,extra in ((21.48,.39),(21.91,.39),(22.12,.22),(22.24,.04))],
               ['black','edge','ink' if not rate else 'ivory'],caps=True)
        s.patch(arrow(-.58),22.295,'carbon' if rate else 'scale')
        s.band(x-3.22,0,22.35,6.76,.87,'ivory' if rate else 'ink')
        s.lathe(x-1.04,0,[(1.28,22.37),(1.,22.52),(.74,22.64),(.28,22.67)],
                ['shell','metal','oxide'],14,False,True)
    s.object(q,'Bridge and cursor arrows')

def blade(q,axis,i):
    s=Sheet()
    # Each crossed leaf has a narrow burnished edge. A deliberate shallow
    # camber clears the other blade as they pass one another in depth.
    def ring(v):
        d=10.29+axis*1.94
        offset=.00192*v*v
        return [(5.69+v if axis else 5.69+offset+w,
                 5.08+offset-w if axis else 5.08+v,
                 d+t) for w,t in ((-.73,-.24),(-.73,.19),(-.61,.32),
                                     (.61,.32),(.73,.18),(.73,-.24))]
    # Round over the long edges to break the reflected line.
    loops=[ring(v) for v in (range(-48,43,2) if axis else range(-44,37,2))]
    s.join(loops,'black',False,True)
    # Pick up the cabin light on the bevels alone. The face remains
    # matte for legibility against the diffuser.
    edges=('ink','oxide','black','shell','ink','ink')
    for j in range(1,len(s.indices)-1):
        s.indices[j]=s.slots.setdefault(edges[(j-1)%6],len(s.slots))
    pt=s.object(q,'Y pointer' if axis else 'X pointer')
    pt.location[2 if axis else 0]=-.00415 if axis else .00074
    # Separate damped meter movements, their mechanical travel limited
    # to half the scale. The large throttle transient rings for two cycles.
    direction=2 if axis else 0
    rest=pt.location[direction]
    throw=-16.35 if axis else 19.1
    lag=axis*.41+(i-1)*.27
    def displacement(g):
        load=.99*shake(g,.99 if axis else .872,.172,lag)
        trim=.034*sin(.145*g+.17*i)+.19*base.smooth((g-89)/14)-.32*base.smooth((g-120)/20)
        return rest+M*throw*(load+trim)
    keyaxis(pt,'location',direction,displacement)

def axis_mask(q):
    s=Sheet()
    # Both electroluminescent legends are printed on a folded L-shaped mask
    # above the two blades. A dark return shows through the small air gap.
    s.band(-39.22,0,12.92,12,81,'tape')
    s.band(5.03,-34.91,12.92,78.73,11.03,'tape')
    s.patch([(-45,-40.5),(-25,-40.5),(-45,-22.34)],12.98,'black')
    for u in range(-20,21):
        l=3.52 if not u%5 else 1.88
        s.band(5.69+u*1.81,-29.55-l/2,13.1,.62 if u%5 else .82,l,'minor')
        s.band(-33.23-l/2,5.08+u*1.6,13.1,l,.59 if u%5 else .85,'minor')
        if u%5==0:
            s.string(str(abs(u)),5.69+u*1.81,-34.56,13.19,2.59,'minor')
            s.string(str(abs(u)),-39.12,5.08+u*1.6,13.21,2.57,'minor',4.41)
    s.string('AZ RT X 10 LAT VEL',5.69,-37.74,13.2,2.27,'minor',37.6,space=.32)
    for j,c in enumerate('ELEV  X10  FWD VEL'):
        if c!=' ':s.string(c,-42.54,32.28-3.14*j,13.2,2.26,'minor',1.97)
    s.join([[(-33.21,39.66,d),(-33.21,-29.36,d),(43.98,-29.36,d)]
            for d in (12.91,12.73)],'shell',closed=False)
    s.lathe(-39,-35.4,[(1.48,13.01),(1.31,13.29),(.98,13.41)],['shell','edge'],12,True,True)
    s.object(q,'Cross pointer mask')


def relieve_back(o):
    # The two sloped panels meet at different angles. The stock rectangular
    # back of panel 3 intersects the hardware at the head of panel 4 and the
    # top of the guidance computer chassis. Give the bottom a half-in-one
    # rake, preserving the complete front lip, the face datum and the bevel.
    for v in o.data.vertices:
        if v.co.z<0 and v.co.y>0:
            v.co.z+=v.co.y
    o.data.update()

def panel_frame(p,i):
    xyz0,tilt,_,_=base.PANEL[i]
    p.location=xyz0
    p.rotation_euler=(-tilt,0,pi)
    trash=[]
    for o in p.children:
        name=part(o)
        if name=='Enclosure':o.active_material=mat['case']
        if name=='Backplate':
            o.active_material=mat['edge']
            if i==3:relieve_back(o)
        if name not in ('Socket','Shadow','LUNAR CONTACT','Lens cut','Backplate','Enclosure'):
            trash.extend([o,*o.children_recursive])
    cleanup(trash)
    if i in CONTACTS: contact(p,i)
    pads(p,i)
    selector_wipes(p,i)
    if i==3:
        panel_three(p)
        lip(p)
    else:
        annunciators(p,i)
        if i==1: timers(p)
        fairing(p,i)
        gauges(p,i)
        main_tapes(p,i)
        attitude(p,i)
        cross_pointer(p,i)
        bank_top(p,i)
        if i==1:commanders_controls(p)
        else:pilots_controls(p)
        bank_foot(p,i)
        fence(p,i)

def build():
    global k, mat, rng, LETTERS, WEBDIGITS, web_cache, parts_cache
    with base.package('DIALS') as col:
        previous=set(bpy.data.materials)
        root=base.seed('DIALS')
        k=shared._Kit('DIALS_LM')
        k.collection=col
        mat={}
        web_cache={}
        parts_cache={}
        rng=Random(SEED)
        palette()
        weather()
        LETTERS=fonts()
        WEBDIGITS=fonts(True)
        panels={part(o):o for o in root.children}
        for i in PANEL_IDS: panel_frame(panels['Panel'+str(i)],i)
        card(panels['Cue card'])
        parts_cache.clear()
        # The stand-in factory made spare timer and lamp materials. Keep
        # only the physical coatings and intentional, limited emitters.
        bpy.data.batch_remove(ids=tuple(m for m in set(bpy.data.materials)-previous if not m.users))
