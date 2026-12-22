"""Still open | eastbound rod-brake roadster, resting on the near prop stand.

Edit the named constants for tread, lacing, wet beads and wind timing.
The wheel, frame, drive and carrier are separate. Details and animation
are added after the main structure. Hardware batches close last.
Shop coordinates set the parent transform and the basket midpoint. In bike space the front contact
patch is (0,0,0), +X forward, -Y chain side. Distances in metres except the
turned profiles (mm). All curves are static with a modest round section.
"""
import random
from math import pi, tau, sin, cos, atan2, radians, sqrt, exp
import bpy
from mathutils import Vector as V
import base
import shared as s

SEED = 19860918
SPOKES = 36
TREADS = 76
LEAN = radians(6.0)
BASKET_WIRES = 42
GUARD_BEADS = 88
CAPE_BEADS = 108
RIM_BEADS, BELL_BEADS, BASKET_BEADS = 29, 18, 37
GRIP_BEADS, HEAD_BEADS, LAMP_BEADS = 20, 18, 12
SHOULDER_LINES = 218
MUD_CLUSTERS = ((.42,32),(1.445,22),(2.62,33))
GRIP_RIBS = 17
SADDLE_BEADS = 22
SADDLE_SEED = SEED+804
RUST_NIPPLES = (1,2,6,10)
BENT_SPOKES = (2,6)
# The release times are in frames. Both series run on the front mudguard.
FRONT_FLOW_FRAMES = (17,31,43,61,79,95,111,145)
BACK_FLOW_FRAMES = (9,55,88,124)
WATER_SEED, DIRT_SEED, SCUFF_SEED = SEED+45, SEED+311, SEED+27
TIE_SEED, OILSKIN_SEED = SEED+530, SEED+621
CAPE_ROWS = 68
CAPE_COLS = 79
GUSTS = [(-20,.17),(-5,.02),(4,.10),(12,.51),(18,1.),(23,.70),(30,.16),(34,.36),
       (44,.06),(59,.27),(70,.1),(81,.62),(92,.21),(104,.17),(116,.38),(128,.11),(142,.16)]


R = base.WHEEL_R
BACK = -(V(base.FRONT_AXLE)-V(base.REAR_AXLE)).length
HUBS = ((0,0,R),(BACK,0,R))
BOTTOM = (-.625,0,.29)
SEAT = (-.77,0,.885)
NECK = (-.212,0,.904)
CROWN = (-.16,0,.737)
X,Y,Z = V((1,0,0)), V((0,1,0)), V((0,0,1))
ORIGIN = (0,0,0)
SIDES = (-1,1)

def build():
    """Create BIKE once. The local axes follow the surveyed wheelbase, and
    the carrier centre is transformed back from its separate world anchor.
    All motion is stored as shape keys and object keys on this collection.
    """
    global root, col, rng, M, basket_center, hardware
    with base.package('BIKE') as col:
        hardware={}
        rng=random.Random(SEED)
        axis=V(base.FRONT_AXLE)-V(base.REAR_AXLE)
        rot=(LEAN,0,atan2(axis.y,axis.x))
        root=s._obj('BIKE_roadster',None,ORIGIN,rot,None,col)
        mat=root.rotation_euler.to_matrix()
        root.location=V(base.FRONT_AXLE)-mat @ V(HUBS[0])
        basket_center=mat.transposed() @ (V(base.BIKE_BASKET)-root.location)
        M=materials()
        for front,c in zip((True,False),HUBS):
            wheel(front,c)
            guard(front,c)
        road_wear(HUBS[0])
        guard_detail()
        wheel_accents()
        shoulder_finish()
        spoke_reflector()
        wheel_fittings()
        splash_band()
        frame()
        handlebars()
        basket()
        drive()
        saddle()
        headlight()
        brakes()
        parcel()
        cape()
        rain()
        sliding_beads()
        pump()
        plated_details()
        finish_hardware()


# Materials and wet surface finish


def materials():
    bank={}
    def m(k,h,rough,metal,grain,depth,wear=None,coat=0.,stretch=(1,1,1),var=.44):
        bank[k]=s._mat('BIKE_'+k,h,rough,metal,grain,depth,stretch,wear,coat,var)
    m('black japan','282C2E',.28,.28,32,.000155,'745339',.54)
    m('green black','253B38',.29,.28,17,.00009,'63452E',.55)
    m('brushed tin','C6C5B6',.25,.66,33,.00008,'86583D',.25,stretch=(1,.8,2.6))
    m('pinstripe','DCB469',.32,.42,82,.000056,'412D24',.44)
    m('hard rubber','252427',.49,0,76,.00021,'554236',.16)
    m('tyre','494642',.38,0,68,.00031,'90795A',.31)
    m('gum','DEC79C',.45,0,32,.000365,'42342A',.22,stretch=(.76,1.1,.89),var=.56)
    m('dried splash','C09761',.6,0,72,.0005,'906E46',.13)
    m('bare brass','EAC784',.247,.68,50,.00013,'83562E',.36)
    m('tarnish','BC6836',.47,.18,64,.00032,'592E1A',.21)
    m('worn sidewall','928269',.47,0,44,.00035,'302D28',.27)
    m('tread','201F1E',.39,0,67,.00022,'6F5F4B',.32)
    m('nickel','C2C2B7',.23,.9,40,.000055,'815734',.21)
    m('plated','D6D7D1',.147,.94,62,.000023,'775443',.19)
    m('zinc','939491',.32,.82,36,.00012,'71442D',.24)
    m('amber acrylic','F18F28',.196,.17,46,.000055,'8E4121',.77)
    m('aged resin','C9641D',.285,.18,68,.000082,'562B21',.64)
    m('white rind','DDD7BE',.38,.07,39,.00016,'7D6245',.32)
    m('bronze','B38750',.27,.76,42,.000085,'5C3D32',.34)
    m('oxide','894A2A',.55,.41,103,.00035,'432717',.15)
    m('grease','433B2D',.32,.35,80,.00018,'282623',.32)
    m('oiled hide','734331',.38,0,47,.00033,'835A3B',.31)
    m('tan leather','AF7045',.39,0,46,.00034,'6A452E',.37)
    m('cane','DCA95B',.48,.04,53,.00027,'875A37',.33,stretch=(.55,1.5,1.5))
    m('basket','665D50',.32,.68,48,.00019,'995230',.25)
    m('wrap','DDB376',.54,0,17,.00034,'854927',.2,var=.67)
    m('soaked kraft','A56738',.36,0,17,.00028,'5D3E28',.45,var=.62)
    m('rice paper','F3DEAF',.57,0,39,.00033,'B08152',.25,var=.31)
    m('chive tip','80A53E',.34,0,53,.00011,'ADB943',.47)
    m('chive','458041',.32,0,52,.00014,'8D9D39',.51)
    m('stem','C7D470',.36,0,44,.00017,'849739',.39)
    m('bulb','E7E1B5',.33,0,38,.00012,'AC8C60',.38)
    m('cape','AD954F',.34,0,12,.00014,'67492D',.49,var=.44)
    m('oiled patch','78827B',.47,0,47,.00024,'917A55',.34)
    m('bag film','C6CFAC',.24,0,53,.00014,'738778',.51,var=.24)
    m('bag seam','DEDBC0',.38,0,56,.00012,'A6B5AA',.3)
    # Reuse bag. Thin, milky polyethylene, no nested refraction.
    for name,alpha in (('bag film',.38),('bag seam',.72)):
        nt=bank[name].node_tree
        mix=nt.nodes.new('ShaderNodeMixShader')
        mix.inputs[0].default_value=alpha
        clear=nt.nodes.new('ShaderNodeBsdfTransparent')
        p=nt.nodes['Principled BSDF']
        nt.links.new(clear.outputs[0],mix.inputs[1])
        nt.links.new(p.outputs[0],mix.inputs[2])
        nt.links.new(mix.outputs[0],nt.nodes['Material Output'].inputs[0])
        clear.location=(250,530)
        mix.location=(470,300)
        nt.nodes['Material Output'].location=(710,310)
    m('hem','B9A772',.45,0,44,.00017,'77643C',.28)
    m('binding','303732',.41,0,69,.00024,'935437',.26)
    m('cotton','BB9A73',.59,0,52,.00028,'715339',.05)
    m('red cotton','D76242',.44,0,85,.00023,'703829',.22)
    m('dark cord','B68752',.48,0,112,.00014,'623930',.24)
    m('paper edge','CDAF7F',.56,0,73,.00023,'926444',.29)
    m('twine','E4C396',.49,0,112,.00022,'AE8460',.12)
    m('cloth tape','9DAB92',.51,0,129,.00028,'413D36',.21)
    m('tape edge','E9CA92',.47,0,92,.00017,'453729',.17)
    m('pump brass','97856D',.28,.68,23,.000116,'5A412C',.41,stretch=(.6,2,1))
    m('red','802C1E',.34,.24,36,.00015,'432D20',.45)
    m('clay','A18157',.62,0,112,.00058,'4D4031',.14)
    m('surface water','BECBD5',.057,.06,16,.000012,None,.22,var=.06)
    p=bank['surface water'].node_tree.nodes['Principled BSDF']
    p.inputs['Transmission Weight'].default_value=.81
    p.inputs['IOR'].default_value=1.336
    m('rain','F6FBFF',.035,0,80,.000003,None,.0,var=.034)
    p=bank['rain'].node_tree.nodes['Principled BSDF']
    p.inputs['Transmission Weight'].default_value=.99
    p.inputs['IOR'].default_value=1.333
    finish_surfaces(bank)
    # Small highlights in rainwater alone. This shader can't light
    # the set. The headlight, bulb, prisms and lenses all remain passive.
    for key,gain in [('running water',.64),('surface water',.23)]:
        if key=='running water':
            bank[key]=bank['surface water'].copy()
        mat=bank[key]
        mat.name='BIKE_EMIT_'+key
        mat.cycles.emission_sampling='NONE'
        sky_in_water(mat,gain)
    return bank

def finish_surfaces(bank):
    """Keep texture scale in metres across the little turned parts. Weather
    gets through damaged lacquer to the nickel, and to rust in deep pits.
    On moving cloth choose undeformed coordinates to keep the weave fixed."""
    for name,mat in bank.items():
        if name in ('rain','surface water'):continue
        nt=mat.node_tree
        nodes=nt.nodes
        link=nt.links.new
        bs=nodes.get('Principled BSDF')
        tc=next(n for n in nodes if n.type=='TEX_COORD')
        tc.object=root
        pos=tc.outputs['Object']
        def node(kind,x,y):
            n=nodes.new('ShaderNode'+kind)
            n.location=(x,y)
            return n
        def mapped(signal,x,y,a,b,lo,hi):
            m=node('MapRange',x,y)
            m.clamp=True
            link(signal,m.inputs[0])
            for i,value in enumerate((a,b,lo,hi)):
                m.inputs[i+1].default_value=value
            return m.outputs[0]
        def noise(coord,x,y,scale,detail=3,rough=.64):
            n=node('TexNoise',x,y)
            link(coord,n.inputs['Vector'])
            n.inputs['Scale'].default_value=scale
            n.inputs['Detail'].default_value=detail
            n.inputs['Roughness'].default_value=rough
            return n.outputs['Fac']
        def ramp(signal,x,y,table):
            n=node('ValToRGB',x,y)
            link(signal,n.inputs[0])
            pts=n.color_ramp.elements
            pts.remove(pts[1])
            for i,(v,col) in enumerate(table):
                el=pts.new(v) if i else pts[0]
                el.position=v
                el.color=(*s.linear(col),1)
            return n.outputs[0]
        if name in ('cape','hem','binding','oiled patch','bag film','bag seam'):
            # Generated is fixed to the original cloth as shape keys change.
            target=[l.to_socket for l in pos.links]
            n=node('VectorMath',-1010,210)
            n.operation='MULTIPLY'
            link(tc.outputs['Generated'],n.inputs[0])
            n.inputs[1].default_value=(.35,.23,.36)
            pos=n.outputs[0]
            for input_socket in target:link(pos,input_socket)
        if name in ('black japan','green black','plated','nickel','zinc','basket','bronze','tyre','gum','hard rubber','cape','oiled hide','wrap'):
            # A continuous film varies from satiny to polished. The coat only
            # inherits the broad ripples, so the sky breaks in long glints.
            wet=noise(pos,-1120,-570,29,3,.59)
            waterlevel=mapped(wet,-830,-580,.32,.65,.075,.77)
            if name in ('plated','nickel','zinc','bronze'):
                waterlevel=mapped(wet,-830,-820,.32,.65,.06,.50)
            link(waterlevel,bs.inputs['Coat Weight'])
            bs.inputs['Coat IOR'].default_value=1.345
            link(mapped(wet,-570,-660,.32,.65,.223,.043),bs.inputs['Coat Roughness'])
            n=node('Bump',-250,-610)
            link(wet,n.inputs['Height'])
            n.inputs['Strength'].default_value=.26
            n.inputs['Distance'].default_value=.00027
            link(n.outputs[0],bs.inputs['Coat Normal'])
        if name in ('black japan','green black','plated','nickel','zinc','basket','bronze'):
            color=next(n for n in nodes if n.type=='VALTORGB')
            cloud=color.inputs[0].links[0].from_socket
            # Corrosion advances around inclusions of several sizes, with pin
            # holes in the otherwise intact plate. Vary metal fraction with it.
            pit=noise(pos,-1380,910,218,2,.59)
            pitting=node('Math',-1080,830)
            pitting.operation='MULTIPLY_ADD'
            link(pit,pitting.inputs[0])
            pitting.inputs[1].default_value=.54
            pitting.inputs[2].default_value=-.27
            scar=node('Math',-810,820)
            scar.operation='ADD'
            link(cloud,scar.inputs[0])
            link(pitting.outputs[0],scar.inputs[1])
            mark=scar.outputs[0]
            if name in ('black japan','green black'):
                shade=('18191C','292D30','3C4143') if name=='black japan' else ('152321','2A3E39','41534A')
                table=[(.19,'563929'),(.263,'97572F'),(.279,'563521'),(.295,'ABA28C'),
                       (.313,'736750'),(.327,shade[0]),(.49,shade[1]),(.81,shade[2])]
                # A fresh chip is far more specular than old baked enamel.
                fraction=ramp(mark,-480,973,[(.24,'65382C'),(.286,'F6F6F6'),(.315,'ECECEC'),(.33,'626262'),(.76,'747474')])
                link(fraction,bs.inputs['Metallic'])
            else:
                bright={'plated':('AFB2B1','E1E1DC','E4E5DC',.263),
                        'nickel':('8C8A84','BBBCB7','D0CFC4',.292),
                        'zinc':('71675F','939594','B1ABA2',.313),
                        'bronze':('755331','B78949','C99B64',.337),
                        'basket':('554433','796650','948877',.361)}[name]
                v=bright[-1]
                table=[(.14,'39211B'),(v-.052,'6D3423'),(v-.01,'A26740'),(v,'57321F'),
                       (v+.024,bright[0]),(.47,bright[1]),(.78,bright[2])]
                link(mapped(mark,-480,904,v-.031,v+.028,.18,.91),bs.inputs['Metallic'])
                lo,hi={'plated':(.088,.196),'nickel':(.137,.257),'zinc':(.22,.4),
                       'bronze':(.17,.35),'basket':(.224,.44)}[name]
                link(mapped(mark,-487,683,.30,.64,hi,lo),bs.inputs['Roughness'])
            link(ramp(mark,-200,680,table),bs.inputs['Base Color'])
        if name=='cape':
            # Coarse diagonals in a light rubberised weave.
            n=node('TexWave',-1060,890)
            link(pos,n.inputs['Vector'])
            n.bands_direction='DIAGONAL'
            n.inputs['Scale'].default_value=211
            n.inputs['Distortion'].default_value=.49
            bump=node('Bump',-537,910)
            bump.inputs['Strength'].default_value=.13
            bump.inputs['Distance'].default_value=.00014
            link(n.outputs['Fac'],bump.inputs['Height'])
            link(bs.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
            link(bump.outputs[0],bs.inputs['Normal'])
            bs.inputs['Sheen Weight'].default_value=.16
            bs.inputs['Sheen Tint'].default_value=(*s.linear('9F8354'),1)


# Geometry helpers and batched fittings


def surface(n,vs,fs,k,sm=True,extra=(),ids=None):
    o=s._mesh('BIKE_'+n,vs,fs,M[k],parent=root,col=col,smooth=sm)
    for m in extra: o.data.materials.append(M[m])
    if ids is not None:o.data.polygons.foreach_set('material_index',ids)
    return o

def wire(n,k,paths,r,loop=False,res=0):
    """Batch drawn steel, rolled beads and other round stock of the same gauge."""
    d=bpy.data.curves.new('BIKE_'+n,'CURVE')
    d.dimensions='3D'
    d.bevel_depth=r
    d.bevel_resolution=res
    d.use_fill_caps=True
    d.twist_mode='MINIMUM'
    d.materials.append(M[k])
    for pts in paths:
        sp=d.splines.new('POLY')
        sp.points.add(len(pts)-1)
        sp.points.foreach_set('co',[v for pt in pts for v in (*pt,1)])
        sp.use_cyclic_u=loop
        sp.use_smooth=True
    return s._obj('BIKE_'+n,d,ORIGIN,ORIGIN,root,col)

def rod(n,k,pts,r,loop=False,res=1):
    return wire(n,k,[pts],r,loop,res)

def box(n,k,pos,size,b=.001,rot=ORIGIN):
    ob=s._box('BIKE_'+n,root,M[k],pos,size,b,rot)
    if b:ob.modifiers[0].segments=2
    return ob

def rot_to(axis):
    return Z.rotation_difference(V(axis).normalized()).to_euler()

# Repeated small turned parts, batched by function, finish and location. No
# Blender operators or data-block deletion. Same section as shared._disc.
BATCH_HARDWARE = {
    'nipple','swage','spoke seat','lug ring','grip rib','rust bloom',
    'wing rivet','hide rivet','fender stud','cap fixing','pump clip',
    'clip roll','scored collar','eyelet','punch','plunger ribs',
    'carrier join','sleeve','generator rib','hose end','hose socket',
    'exposed axle','cup','washer','screw','end plug',
}

def add_hardware(n,k,pos,axis,r,h,N):
    suffix=''
    if n in {'nipple','swage','spoke seat','exposed axle','cup','washer','rust bloom'}:
        suffix=' rear' if pos[0]<BACK*.5 else ' front'
    vs,fs=hardware.setdefault((n+suffix,k),([],[]))
    p=V(pos)
    d=V(axis).normalized()
    turn=Z.rotation_difference(d)
    u,v=turn@X,turn@Y
    a=h*.5
    f=min(a*.22,r*.16,.0018)
    start=len(vs)
    vs.append(p-d*a)
    for radius,z in ((r-f,-a),(r,-a+f),(r,a-f),(r-f,a)):
        c=p+z*d
        for i in range(N):
            angle=tau*i/N
            vs.append(c+radius*(u*cos(angle)+v*sin(angle)))
    end=len(vs)
    vs.append(p+d*a)
    for j in range(N):
        first=start+1+j
        second=start+1+(j+1)%N
        fs.append((start,second,first))
        for i in range(3):
            fs.append((first,second,second+N,first+N))
            first+=N;second+=N
        fs.append((first,second,end))

def finish_hardware():
    for (name,key),(vs,fs) in hardware.items():
        surface(name,vs,fs,key)
    hardware.clear()

def cylinder(n,k,pos,axis,r,h,N=14):
    if n in BATCH_HARDWARE or n.endswith(' washer'):
        add_hardware(n,k,pos,axis,r,h,N)
        return None
    return s._disc('BIKE_'+n,root,M[k],pos,r,h,rot_to(axis),N)

def tube(n,k,a,b,r,N=16):
    ab=V(b)-V(a)
    return cylinder(n,k,(V(a)+V(b))*.5,ab,r,ab.length,N)

def lathe(n,mats,pos,axis,pr,N=32,warp=None):
    return s._turn('BIKE_'+n,[(r*.001,z*.001,*idx) for r,z,*idx in pr],
                   [M[k] for k in mats],pos,rot_to(axis),root,N=N,warp=warp)

def sample(a,b,n):
    return [a+(b-a)*i/n for i in range(n+1)]

def radial(c,a,r,y=0):
    return V(c)+V((r*cos(a),y,r*sin(a)))

def fair(path,steps=5):
    """Catmull-Rom through bend stations. Keep all sharp bends in formed sheet."""
    pts=list(map(V,path))
    grid=[pts[0],*pts,pts[-1]]
    out=[]
    for a,b,c,d in zip(grid,grid[1:],grid[2:],grid[3:]):
        for u in sample(0,1,steps)[:-1]:
            out.append(b+.5*u*(c-a+u*(2*a-5*b+4*c-d+u*(-a+3*b-3*c+d))))
    return out+[pts[-1]]

def pearl(vs,fs,p,u,v,w,n=8,m=5):
    """Batched ellipsoids u, v, w are semi-axes. Poles kept single."""
    p=V(p)
    start=len(vs)
    vs.append(p-w)
    for i in range(1,m):
        b=-pi*.5+i*pi/m
        for j in range(n):
            a=j*tau/n
            vs.append(p+w*sin(b)+(u*cos(a)+v*sin(a))*cos(b))
    end=len(vs)
    vs.append(p+w)
    for j in range(n):
        k=start+1+j
        l=start+1+(j+1)%n
        fs.append((start,l,k))
        for i in range(m-2):
            fs.append((k,l,l+n,k+n))
            k+=n
            l+=n
        fs.append((k,l,end))

def ribbon(n,k,path,width,axis,thickness=.0012,b=.00035):
    vs=[];fs=[]
    for i,p in enumerate(path):
        d=axis[i] if isinstance(axis,list) else axis
        vs.extend([V(p)-V(d)*width*.5,V(p)+V(d)*width*.5])
        j=i*2
        if i:fs.append((j-2,j-1,j+1,j))
    ob=surface(n,vs,fs,k)
    m=ob.modifiers.new('strapping','SOLIDIFY')
    m.thickness=thickness
    m.offset=0
    if b:s._bevel(ob,b).modifiers[-1].segments=2
    return ob

def strapmetal(n,k,a,b,w,t=.005):
    p=V(b)-V(a)
    return box(n,k,(V(a)+V(b))*.5,(w,t,p.length),min(.001,t*.24),rot_to(p))

def screw(n,centre,axis,r=.004,k='nickel',slot=True):
    q=V(axis).normalized()
    cylinder(n+' washer','grease',V(centre)-q*r*.22,q,r*1.33,r*.36,12)
    cylinder(n,k,V(centre)+q*r*.16,q,r,r*.61,12 if slot else 6)
    if slot:
        o=box('straight slot','grease',V(centre)+q*r*.463,(r*1.51,r*.225,.00035),.0001)
        o.rotation_euler=rot_to(q)
        o.rotation_euler.rotate_axis('Z',rng.uniform(-1.2,1.2))


# Wheel assemblies, tyre shoulders, mudguards and deposits


def wheel(front,c):
    # Hook bead, twin mould lines on the wall, crowned and channelled tread.
    half=[(314,12),(316,15),(319,17.1),(320,17.1),(320.6,18.1),(321.4,18.15),
          (322,17.9),(325,19.15),(329,19.6),(331,19.7),(331.4,20.2),(332.2,20.1),
          (332.7,19.65),(336,19.35),(340,18),(345,15),(347.8,12),(349.8,9),
          (350.4,7.7),(349.4,7.2),(349.8,5.7),(351.25,5.4),(351.9,2.6)]
    def slot(r):
        if front and 322<r<331.4:return 3
        return 1 if r>=340 else (2 if 320.5<r<322 or 331<r<332 else 0)
    section=[(r,-w,slot(r)) for r,w in half]+[(352,0,1)]+[(r,w,slot(r)) for r,w in reversed(half)]
    def floor(r,w,a,j):
        if sin(a)<-.96:
            r+=.0035*max(0,(r-.326)/.026)*max(0,(-sin(a)-.96)/.04)**2
            r=min(r,(c[2]+.0032+w*.105)/-sin(a))
        return r,w
    lathe('wire bead tyre',['tyre','tread','worn sidewall','gum'],c,-Y,section,208 if front else 128,floor)
    rim=[(316.8,-16),(314,-16),(312,-15.3),(311,-13),(311,-8,1),(311.8,-7,1),
         (312,-5,1),(310,-3,1),(309.5,0,1),(310,3,1),(312,5,1),(311.8,7),
         (311,8),(311,13),(312,15.3),(314,16),(316.8,16),(317.5,15),(318,11),(318,-14),(316.8,-16)]
    lathe('Westwood channel',['plated','zinc'],c,-Y,rim,192 if front else 112)
    lathe('oil port barrel',['nickel','grease'],c,-Y,[(0,-48),(12,-48),(14,-43,1),(13,-34),
         (10,-26),(8.5,-16),(8.5,16),(10,26),(13,34,1),(14,43),(12,48),(0,48)],24)
    for side in SIDES:
        q=side*Y
        lathe('flange',['zinc','nickel'],c,q,[(11,29),(16,31),(23,31,1),(24,32),(24,34),(23,35),(12,35)],32)
        cylinder('cup','grease',V(c)+q*.048,q,.013,.006)
        cylinder('washer','nickel',V(c)+q*.059,q,.014,.003,20)
        cylinder('locknut','bronze' if front else 'oxide',V(c)+q*.065,q,.011,.011,6)
        cylinder('exposed axle','zinc',V(c)+q*.072,q,.005,.006,10)
    spokes(c,front)
    tread(c,front)

def spokes(c,front):
    phase=.17 if front else 2.35
    leads=[]
    for i in range(SPOKES):
        side=1 if i%2 else -1
        direction=1 if i%4<2 else -1
        a=tau*i/SPOKES+phase
        u=a+direction*6*tau/SPOKES
        foot=radial(c,u,.019,side*(.033+.0027*direction))
        tip=radial(c,a,.312,side*.0025)
        path=[radial(c,u,.019,side*(.033-.003*direction)),foot,tip]
        if front and i in BENT_SPOKES:
            path.insert(2,foot.lerp(tip,.67)+V((-.007,-.004,.003)))
        leads.append(path)
        rust=(i in RUST_NIPPLES and front)
        metal='oxide' if rust else ('bronze' if i%5==0 else 'nickel')
        tube('nipple',metal,foot.lerp(tip,.95),tip,.00245,7)
        if rust: tube('rust bloom','oxide',foot.lerp(tip,.979),tip,.005,10)
        cylinder('swage','nickel',foot,-Y,.0022,.0018,7)
    wire('three cross lacing','plated',leads,.00134 if front else .00118,res=1)
    a=phase+pi/SPOKES
    p=radial(c,a,.31)
    lathe('Woods valve',['bronze','hard rubber','nickel'],p,V(c)-p,
          [(4,0),(4.5,3),(3,4),(3,14,2),(5,14,2),(5,20,1),(3,20,1),(3,27,1),(0,28)],12)

def tread(c,front):
    paths=[]
    for i in range(TREADS):
        a=i*tau/TREADS
        for sign in SIDES:
            paths.append([radial(c,a+.009*sign+t,r,sign*w) for t,r,w in
                          [(0,.351,.004),(.019,.349,.009),(.023,.345,.015),(.03,.340,.018)]])
    wire('chevron sipes','hard rubber',paths,.00115)

def road_wear(c):
    """Front shoulder blocks wrap into the sidewall. Imprint seam at the
    splice, tyre mud and limestone caught in the two circumferential cuts."""
    rand=random.Random(DIRT_SEED)
    vs=[];fs=[];ids=[]
    for side in SIDES:
        for i in range(TREADS):
            a=i*tau/TREADS+.009*side
            wear=rand.uniform(.00122,.00222)
            # Taper the outside edge toward the crown and stagger opposite lobes.
            base=len(vs)
            for j,(offset,r,y,w) in enumerate([(.003,.351,.0045,.006),(.012,.3495,.0095,.007),(.021,.345,.015,.008),
                                               (.025,.34,.018,.009),(.029,.336,.0193,.006)]):
                for sgn,h in [(-1,-.00064),(-.81,wear),(.81,wear),(1,-.00064)]:
                    u=a+offset+sgn*w
                    rr=r+h*(1-.223*j)
                    vs.append(radial(c,u,rr,side*(y+h*.25*j)))
                idx=1 if i%11 in (0,7) else (2 if side==-1 and rand.random()<.13 else 0)
                k=base+4*j
                if not j:
                    fs.append((k+3,k+2,k+1,k));ids.append(idx)
                else:
                    for t in range(3):
                        f=(k+t-4,k+t-3,k+t+1,k+t)
                        fs.append(f if side==1 else f[::-1]);ids.append(idx)
            fs.append((k,k+1,k+2,k+3));ids.append(idx)
    surface('shoulder blocks',vs,fs,'tyre',False,['tread','clay'],ids)
    # Short strakes and a raised line at the hot splice, over the worn cloth.
    seams=[]
    for a in (.302,.316,2.38,2.39):
        seams.append([radial(c,a+t,r,-y) for t,r,y in
            ((0,.316,.015),(.001,.322,.018),(.007,.33,.0199),(.009,.336,.0194),
             (.016,.34,.018),(.026,.345,.015),(.029,.3498,.009),(.031,.351,.0054))])
    wire('vulcanized joins','worn sidewall',seams,.00108)
    paths=[]
    for j in range(SHOULDER_LINES):
        a=tau*j/SHOULDER_LINES
        if 4.18<a<5.39 or j%59 in (2,3,4,5,6,7):continue
        paths.append([radial(c,a,.325,-.019),radial(c,a+.007,.329,-.0196),
                      radial(c,a+.007,.330,-.01969)])
    wire('raised hatching','hard rubber',paths,.00059)
    # Small, irregular build-up. Scale and distribution change around tyre.
    vs=[];fs=[];ids=[]
    for centre,count in MUD_CLUSTERS:
        for j in range(count):
            a=centre+rand.gauss(0,.026)
            d=rand.uniform(.322,.345)
            thickness=sqrt(max(.00001,.020**2-(d-.332)**2))
            size=rand.uniform(.00094,.00378)
            p=radial(c,a,d,-thickness+.0001)
            tangent=V((-sin(a),0,cos(a)))
            index=len(fs)
            pearl(vs,fs,p,tangent*size*rand.uniform(.91,1.66),Y*size*.66,V((-cos(a),0,-sin(a)))*size*.92,5,3)
            ids.extend([rand.choice([0,0,1,2])]*(len(fs)-index))
    for j in range(78):
        a=rand.uniform(-.47,3.24)
        size=rand.uniform(.00067,.00194)
        d=rand.uniform(.315,.341)
        thickness=sqrt(max(.00001,.020**2-(d-.332)**2)) if d>.321 else (.016+(d-.316)*.4)
        p=radial(c,a,d,-thickness)
        index=len(fs)
        pearl(vs,fs,p,X*size*.85,Y*size*.54,Z*size,5,3)
        ids.extend([rand.choice([0,0,1,2])]*(len(fs)-index))
    for i in range(0,len(vs),2):
        vs[i]+=V((rand.uniform(-.00028,.00028),rand.uniform(-.00026,.00026),rand.uniform(-.0002,.00022)))
    surface('road grit',vs,fs,'clay',False,['grease','dried splash'],ids)
    # Threaded valve pin, barrel ridges and pressed nipple shoulders.
    a=.17+pi/SPOKES
    q=radial(c,a,.31)
    d=(V(c)-q).normalized()
    paths=[]
    paths.append([q+d*(.004+.00016*t)+Y*.0031*sin(t)+d.cross(Y)*.0031*cos(t) for t in sample(0,pi*18,88)])
    for v in sample(0,tau,12)[:-1]:
        paths.append([q+d*t+Y*.005*cos(v)+d.cross(Y)*.005*sin(v) for t in (.015,.019)])
    wire('lock sleeve','bronze',paths,.00043)
    for i in range(SPOKES):
        a=.17+i*tau/SPOKES
        p=radial(c,a,.3096,.0025 if i%2 else -.0025)
        cylinder('spoke seat','oxide' if i in RUST_NIPPLES else 'nickel',p,p-V(c),.00486,.0024,10)
    # Axle threads and a spring washer outside the near dropout.
    curve=[V(c)+V((.0051*cos(t),-.0705-.000162*t,.0051*sin(t))) for t in sample(0,tau*4,64)]
    rod('axle thread','nickel',curve,.00039)
    for i in range(6):
        a=.25+i*tau/6
        p=radial(c,a,.008,-.07053)
        box('nut scar','grease',p,(.0024,.00038,.00056),.00014,(0,-a,0))

def wheel_accents():
    # A narrow, dark, irregular trace from the rim brake and pale exposed
    # edges where plating has gone on the leading side of the rim.
    rand=random.Random(SCUFF_SEED+3)
    c=HUBS[0]
    scuffs=[]; oxide=[]
    for i in range(33):
        a=rand.uniform(-.45,3.08)
        length=rand.uniform(.026,.13)
        r=rand.uniform(.31385,.31605)
        path=[]
        for j,u in enumerate(sample(a,a+length,9)):
            drift=rand.uniform(-.00024,.00024)
            path.append(radial(c,u,r+drift,-.01598))
        (oxide if i%4==0 else scuffs).append(path)
    wire('scarred rim','zinc',scuffs,.00044)
    wire('rim corrosion','oxide',oxide,.00062)
    # Occasional small running beads on the forward-facing spokes, more
    # gathering at the nipples.
    vs=[];fs=[]
    for i in range(SPOKES):
        if i%2 and rand.random()<.64:continue
        a=.17+tau*i/SPOKES
        side=1 if i%2 else -1
        direction=1 if i%4<2 else -1
        u=a+direction*6*tau/SPOKES
        foot=radial(c,u,.019,side*(.033+.0027*direction))
        tip=radial(c,a,.312,side*.0025)
        for j in range(3):
            t=rand.uniform(.921,.976) if j==0 else rand.uniform(.39,.912)
            p=foot.lerp(tip,t)
            if i in BENT_SPOKES:
                p+=V((-.007,-.004,.003))*min(t/.67,(1-t)/.33)
            r=rand.uniform(.00108,.00224)
            pearl(vs,fs,p-Y*.0007,X*r,Y*r,Z*r*rand.uniform(1,1.88),7,4)
    o=surface('wet spokes',vs,fs,'surface water')
    o.visible_shadow=False

def guard_point(c,u,t,front=True):
    dent=.007*exp(-((u-1.22)*19)**2)*max(0,-t) if front else 0
    return radial(c,u,.37-.014*t*t-dent,t*.028)

def guard(front,c):
    a,b=(.82,3.42) if front else (-.23,3.26)
    angles=sample(a,b,98 if front else 82)
    def point(u,t):
        return guard_point(c,u,t,front)
    vs=[];fs=[]
    for u in angles:
        for t in sample(-1,1,10):
            i=len(vs)
            vs.append(point(u,t))
            if i>=11 and i%11:fs.append((i-12,i-11,i,i-1))
    ob=surface('pressed steel wing',vs,fs,'black japan')
    ob.modifiers.new('sheet','SOLIDIFY').thickness=.0011
    for side in SIDES:
        rod('rolled edge','nickel',[point(u,side) for u in angles],.0016)
        rod('coachline','bare brass',[point(u,side*.86) for u in angles],.00118)
        for u in ([3.04] if front else [2.45,3.08]):
            p=point(u,side)
            rod('wing stay','nickel',[V(c)+side*.057*Y,p+side*.004*Y,p],.00263)
            cylinder('wing rivet','oxide',p+side*.004*Y,Y,.005,.007,10)

def guard_detail():
    c=HUBS[0]
    def wing(a,t,lift=.00039):
        p=guard_point(c,a,t)
        return p+V((cos(a),t,sin(a))).normalized()*lift
    # Rolled plated end cap, mitred just short of the bent wing edge.
    pts=sample(-1,1,16)
    vs=[];fs=[]
    for j,(u,shift) in enumerate(((.85,.00052),(.846,.0014),(.842,.00076),(.827,.0011),(.82,.0012),(.818,-.00045))):
        for i,t in enumerate(pts):
            a=u+.009*t*t
            k=len(vs)
            vs.append(wing(a,t,shift))
            if i and j:fs.append((k-18,k-1,k,k-17))
    nose=surface('plated tip',vs,fs,'nickel')
    nose.modifiers.new('stamping','SOLIDIFY').thickness=.00074
    rod('seam','bronze',[wing(.85+.009*t*t,t,.0011) for t in pts],.00081)
    # Exposed nickel on a torn edge, orange at the older fringes, dull on both ends.
    rand=random.Random(SCUFF_SEED)
    def scratch(a,length,t,w,k,offset):
        vs=[];fs=[]
        for j,r in enumerate(sample(0,1,24)):
            u=a+length*r
            dt=t+rand.uniform(-.012,.012)+.022*sin(r*4.1)
            width=w*(.61+rand.random()*.68)*sin(r*pi)**.5
            vs.extend([wing(u,dt-width,offset),wing(u,dt+width,offset)])
            if j:fs.append((2*j-2,2*j-1,2*j+1,2*j))
        surface('scraped japan',vs,fs,k)
    for a,d,t,w in [(.91,.126,-.74,.085),(1.32,.177,-.66,.095),(1.36,.068,-.5,.022),
                     (1.543,.127,-.82,.019),(1.34,.084,-.9,.021),(1.709,.173,-.81,.021),
                     (2.043,.097,-.58,.038),(2.052,.066,-.75,.023),(2.634,.114,-.64,.04)]:
        scratch(a,d,t,w*1.38,'tarnish',.00052)
        scratch(a+d*.18,d*.69,t,w*.80,'plated',.00073)
    # Water-darkened replacement rubber flap with edge rivets.
    vs=[];fs=[]
    for j,u in enumerate(sample(0,1,7)):
        for i,t in enumerate(sample(-1,1,8)):
            p=guard_point(c,3.37,t)
            p+=V((-.022*u-.023*u*u,.015*u*t,-.142*u+.011*u**4*t*t))
            k=len(vs);vs.append(p)
            if j and i:fs.append((k-10,k-9,k,k-1))
    flap=surface('trailing mud flap',vs,fs,'hard rubber')
    flap.modifiers.new('skirt','SOLIDIFY').thickness=.0034
    for side in SIDES:
        screw('flap rivet',guard_point(c,3.397,.61*side),-X,.005,'bronze')
        for a in (1.088,1.626,2.842):
            p=guard_point(c,a,.75*side)
            screw('fender stud',p,V((cos(a),.84*side,sin(a))),.00375,'zinc')
    # Flecks caught where the stay meets cold steel.
    vs=[];fs=[]
    for j in range(56):
        a=rand.choice((1.24,2.91,2.27,.94))+rand.gauss(0,.039)
        p=guard_point(c,a,rand.uniform(-1,-.57))
        r=rand.uniform(.00099,.00217)
        pearl(vs,fs,p,X*r*1.14,Y*r,Z*r*.82,5,3)
    surface('silt under lip',vs,fs,'dried splash',False)


# Frame, steering and brake linkage


def frame():
    for a,b,r in [(CROWN,NECK,.018),(BOTTOM,CROWN,.0165),(SEAT,BOTTOM,.0146),(SEAT,NECK,.013)]:
        tube('drawn tube','black japan',a,b,r,24)
        for u,v in ((a,b),(b,a)):
            d=(V(v)-V(u)).normalized()
            if u in (CROWN,NECK,SEAT):lug_point(u,d,r)
            tube('brazed lug','green black',u,V(u)+d*.052,r+.002)
            for pos,th,colr in ((.048,.0017,'pinstripe'),(.055,.003,'pinstripe'),(.062,.001,'pinstripe'),(.075,.0009,'red')):
                cylinder('lug ring',colr,V(u)+d*pos,d,r+(.00216 if pos<.052 else .00024),th,18)
    for side in SIDES:
        q=side*Y
        for b in (SEAT,BOTTOM):
            start=V(HUBS[1])
            end=V(b)
            u=.372/(end-start).length
            rod('rear triangle','black japan',fair([start+q*.054,
                start.lerp(end,u*.68)+q*.044,start.lerp(end,u)+q*.039,
                start.lerp(end,u+(1-u)*.46)+q*.032,end+q*.011]),.0088)
        box('axle plate','zinc',V(HUBS[1])+q*.053,(.052,.006,.027),.003)
    fork()
    tube('seat pin','nickel',SEAT,(-.79,0,.967),.012)
    d=V(SEAT)-V(BOTTOM)
    cylinder('seat collar','zinc',V(SEAT)+d*.018,d,.018,.017)
    cylinder('pinch bolt','bronze',V(SEAT)-X*.019,Y,.0065,.041,6)
    # Steel prop, rubber ferrule pressed into the stones. Lean pivot is at axle.
    foot=V((-.804,-.239,(base.ROAD_Z-base.FRONT_AXLE[2]+.003+.239*sin(LEAN))/cos(LEAN)+R))
    tube('prop','zinc',(-.69,-.041,.306),foot,.008)
    tube('stand ferrule','hard rubber',foot,foot+V((.008,.014,.023)),.011)
    box('heel','hard rubber',foot,(.039,.026,.008),.003,(-LEAN,0,0))
    box('return socket','black japan',(-.692,-.023,.304),(.055,.05,.026),.004)
    cylinder('prop pivot','bronze',(-.692,-.044,.304),Y,.01,.019,6)
    rod('stand spring','zinc',[(-.754+.052*u,-.046+.006*cos(72*u),.301+.006*sin(72*u)) for u in sample(0,1,75)],.0014)

def lug_point(start,d,r):
    """Tapered side tongues on a brazed lug. Thickness decreases toward
    the filed point and the fine gold line follows the curved edge."""
    vs=[];fs=[];ids=[]
    n=d.cross(Y)
    for side in SIDES:
        for j,t in enumerate(sample(0,1,14)):
            u=.050+.028*t
            centre=V(start)+d*u
            half_angle=.526*(1-t)**1.36+.022+.042*sin(t*tau)
            radius=r+.00108+.00092*(1-t)**2
            for i,g in enumerate((-1,-.79,-.52,0,.52,.79,1)):
                a=g*half_angle
                rr=radius-.00017*abs(g)**2
                k=len(vs)
                vs.append(centre+rr*side*(Y*cos(a)+n*sin(a)))
                if i and j:
                    fs.append((k-8,k-7,k,k-1))
                    ids.append(int(i in (1,6) and t<.72))
    ob=surface('filed lug points',vs,fs,'green black',True,['pinstripe'],ids)
    ob.modifiers.new('brazing','SOLIDIFY').thickness=.00126

def fork():
    axis=(V(NECK)-V(CROWN)).normalized()
    for end,d in ((NECK,axis),(CROWN,-axis)):
        lathe('threaded headset',['nickel','grease','plated'],end,d,
              [(18,-8),(22,-7),(23,-5),(23,1),(20,3,1),(19,5,1),(21,5,2),(21,9,2),(19,11),(14,12)],28)
    cylinder('headset jam','zinc',V(NECK)+axis*.015,axis,.019,.008,8)
    box('fork crown','nickel',(-.145,0,.724),(.045,.099,.023),.010,(0,-.31,0))
    for side in SIDES:
        q=Y*side
        # Oval swaging into a forged, forward-raked heel.
        path=[(0,.053*side,R),(-.023,.052*side,.376),(-.045,.05*side,.407),
              (-.061,.048*side,.445),(-.086,.045*side,.526),(-.118,.04*side,.635),(-.143,.038*side,.717)]
        points=fair(path,5)
        vs=[]; fs=[]
        n=16
        for j,p in enumerate(points):
            u=j/(len(points)-1)
            tangent=(points[min(j+1,len(points)-1)]-points[max(0,j-1)]).normalized()
            across=Y.cross(tangent).normalized()
            fore=.008+.009*u
            for i in range(n):
                a=tau*i/n
                vs.append(p+across*(fore*cos(a))+Y*((.005+.005*u)*sin(a)))
                if j:
                    h=(j-1)*n+i
                    l=(j-1)*n+(i+1)%n
                    fs.append((h,l,l+n,h+n))
        surface('cold drawn blade',vs,fs,'black japan')
        # Thin lining interrupted by the generator bracket.
        for sg in SIDES:
            rod('spear line','bare brass',[p+q*(.005+.005*j/(len(points)-1)) + sg*X*(.002+.002*j/len(points))
                                          for j,p in enumerate(points) if 6<=j<=27],.00094)
        p=V(path[-1])
        u=(p-V(path[-2])).normalized()
        for dep,r,ht,k in [(.014,.0175,.037,'green black'),(.034,.017,.004,'bronze'),(.002,.019,.009,'plated')]:
            o=cylinder('crown socket',k,p-u*dep,u,r,ht,20)
            o.scale.y=.74
        p=V(HUBS[0])+q*.054
        strapmetal('slotted dropout','zinc',p+.009*X-Z*.005,V(path[1]),.022,.006)
        cylinder('fork eye','black japan',p,Y,.016,.006)
        screw('keeper',p+V((-.022,.005*side,.023)),q,.004,'bronze',False)
    # Brass escutcheon and raised stamped diamond on the steering head, no lettering.
    p=V(NECK).lerp(V(CROWN),.48)+V((.0177,0,.006))
    box('head badge','bronze',p,(.004,.019,.047),.0016,(0,-.335,0))
    box('lozenge','red',p+.002*X,(.002,.012,.021),.0008,(.28,-.335,0))

def handlebars():
    stem_top=V((-.252,0,1.023))
    tube('quill','plated',NECK,stem_top,.0122,28)
    cylinder('stem cap','nickel',stem_top,Z,.016,.016,20)
    screw('expander',stem_top+.009*Z,Z,.0073,'bronze',False)
    rod('swan neck','nickel',fair([(-.252,0,1.017),(-.238,0,1.027),(-.18,0,1.036)]),.013,res=4)
    cylinder('bar clamp','plated',(-.18,0,1.036),Y,.018,.047,28)
    cylinder('carrier collar','zinc',(-.23,0,.957),(-.33,0,1),.016,.022,22)
    tube('carrier lug','zinc',(-.218,-.019,.957),(-.218,.019,.957),.009)
    screw('carrier bolt',(-.218,-.02,.957),-Y,.006,'bronze',False)
    cylinder('binder bolt','grease',(-.18,0,1.018),Y,.0068,.055,6)
    for sign in SIDES:
        def h(x,y,z):return V((x,y*sign,z))
        pts=[h(-.18,0,1.036),h(-.18,.077,1.036),h(-.182,.112,1.04),h(-.191,.147,1.063),
             h(-.199,.18,1.091),h(-.216,.218,1.104),h(-.239,.241,1.109),h(-.272,.252,1.11),h(-.40,.267,1.116)]
        rod('swept bar','plated',fair(pts),.011,res=6)
        p=pts[-2]
        d=(pts[-1]-p).normalized()
        lathe('ribbed grips',['hard rubber','zinc','worn sidewall'],p,d,
              [(11,-7,1),(15,-6,1),(15,-4),(19,-3),(19,2),(17,4),(16,12),(15.6,99),
               (16.8,115),(19,120),(19,124,2),(18,129),(16,131,1),(11,132),(0,132)],28)
        for i in range(GRIP_RIBS):
            if sign<0 and 8<=i<14: continue
            cylinder('grip rib','tyre',p+d*(.009+.0065*i),d,.017,.0023,18)
        if sign<0:
            tape_repair(p,d)
        screw('end plug',p+d*.133,d,.007,'bronze')
    bell()
    bell_patina()

def tape_repair(p,d):
    # Friction tape with chalky edges and a loose end winds around the grip.
    side=d.cross(Z).normalized()
    up=side.cross(d)
    def layer(t,u):
        a=t*tau+.48
        radius=.01705+.000318*t+.00017*cos(13*a+u)
        axial=.054+.0108*t+u*.0077+.00082*sin(a*2)+.0003*sin(9*a)
        return p+d*axial+(-side*cos(a)+up*sin(a))*(radius+.00054*u)
    vs=[];fs=[];ids=[]
    phases=sample(0,4.04,140)
    for j,t in enumerate(phases):
        for i,u in enumerate((-1,-.89,-.73,.69,.9,1)):
            k=len(vs)
            vs.append(layer(t,u))
            if i and j:
                fs.append((k-7,k-6,k,k-1))
                ids.append(1 if i in (1,2,5) else 0)
    obj=surface('overlapping tape',vs,fs,'cloth tape',True,['tape edge'],ids)
    obj.modifiers.new('cloth','SOLIDIFY').thickness=.00062
    # Small exposed tab on the near side.
    path=[layer(3.93,0),p+.096*d-.019*side+.003*Z,p+.095*d-.021*side-.007*Z,p+.093*d-.026*side-.014*Z]
    ribbon('torn end','cloth tape',path,.014,d,.00083,.00024)
    paths=[]
    for j in range(8):
        q=path[-1]+d*rng.uniform(-.007,.007)
        paths.append([q,q-.003*Z-.003*side,q+V((.002,-.005,-rng.uniform(.004,.012)))])
    wire('tears','tape edge',paths,.00035)

def bell():
    p=V((-.202,-.188,1.125))
    axis=V((.08,-.18,1)).normalized()
    cylinder('bell band','zinc',p-.032*Z,Y,.013,.014,22)
    cylinder('pedestal','grease',p-.018*Z,Z,.009,.022)
    lathe('striker base',['black japan','bronze'],p,axis,
          [(0,-12),(20,-12),(28,-10),(32,-6),(32,-4,1),(31,-2),(23,-2),(0,-2)],36)
    lathe('bell dome',['plated','nickel','bronze'],p,axis,
          [(16,0,1),(34,0,1),(36,1,1),(36,3),(34,4),(33.5,9),(31,15),(28,19),
           (23,23),(17,26),(10,27.5),(6,27.9,2),(5,28),(0,28)],48)
    screw('bell finial',p+axis*.028,axis,.005,'bronze')
    rod('thumb lever','bronze',fair([p-.007*Z,p+V((-.026,-.016,-.006)),p+V((-.046,-.019,-.001)),p+V((-.052,-.021,.014))]),.0032)
    box('ringer','hard rubber',p+V((-.053,-.021,.016)),(.013,.024,.018),.005,(0,-.41,.25))
    for j in range(4):
        box('thumb ridge','tyre',p+V((-.061+.0016*j,-.021,.020-.003*j)),(.003,.019,.0017),.0006,(0,-.41,.25))

def brakes():
    # Rod levers below both grips. Front stirrup lifts up onto the underside
    # of a Westwood rim. Rear bellcrank is tucked under the bottom bracket.
    for side in SIDES:
        def p(x,y,z):return V((x,y*side,z))
        pivot=p(-.207,.2,1.086)
        lever=p(-.221,.208,1.052)
        cylinder('bar ferrule','zinc',pivot+Z*.011,p(-.15,1,.29),.013,.012)
        strapmetal('lever bracket','zinc',pivot+Z*.008,lever,.015)
        screw('pivot pin',lever+Y*side*.005,Y*side,.005,'bronze')
        rod('brake lever','nickel',fair([p(-.387,.242,1.064),p(-.362,.243,1.059),p(-.248,.224,1.051),
           lever,p(-.185,.189,1.046),p(-.171,.16,1.024),p(-.167,.113,1.006),p(-.16,.043,1.004)]),.0046,res=2)
        cylinder('lever tip','plated',p(-.388,.242,1.064),X,.0065,.012)
        cylinder('pull block','bronze',p(-.16,.043,1.004),Y,.007,.016,8)
        rod('carrier bracket','zinc',[p(-.218,.014,.957),p(-.164,.086,.953),p(-.087,.073,.962)],.0051)
        # Each shoe runs beside the spokes.
        u=2.022
        tip=radial(HUBS[0],u,.300,.012*side)
        box('brake lining','hard rubber',tip,(.048,.009,.014),.002,(0,pi/2-u,0))
        box('brake shoe','bronze',tip+Y*side*.006,(.052,.005,.015),.0014,(0,pi/2-u,0))
        cylinder('shoe post','nickel',tip+Y*side*.024,Y,.004,.038)
        screw('brake bolt',tip+Y*side*.043,Y*side,.006,'zinc',False)
        rod('stirrup','plated',fair([tip+Y*side*.033,p(-.139,.044,.661),p(-.148,.049,.703),
             p(-.149,.048,.737),p(-.139,.034,.745),p(-.134,0,.755)]),.0032)
        cylinder('stirrup guide','grease',p(-.144,.049,.681),V((-.26,0,1)),.006,.021)
    rod('front rod','plated',[(-.16,-.043,1.004),(-.16,-.043,.965),(-.142,-.03,.86),(-.127,-.02,.772),(-.134,0,.755)],.0027)
    cylinder('adjuster','bronze',(-.149,-.035,.9),V((-.18,-.12,1)),.005,.036,8)
    # Rear control changes direction on a bolted bellcrank at the lower
    # head lug, leaving a finger-width of space beside the angled tube.
    rod('rear pullrod','nickel',[(-.16,.043,1.004),(-.189,.039,.902),(-.212,.036,.801)],.0024)
    strapmetal('rear link pivot','green black',(-.171,.022,.776),(-.215,.022,.763),.017,.009)
    rod('bellcrank','zinc',[(-.212,.036,.801),(-.215,.033,.763),(-.249,.032,.749)],.0052)
    cylinder('pivot','grease',(-.215,.028,.763),Y,.008,.026)
    screw('bellcrank bolt',(-.215,.041,.763),Y,.005,'bronze',False)
    rod('push rod','nickel',[(-.249,.032,.749),(-.631,.031,.346)],.0029)
    tube('threaded sleeve','bronze',(-.273,.032,.724),(-.302,.032,.693),.0055,8)
    strapmetal('lower bracket','black japan',(-.62,.035,.29),(-.65,.034,.324),.018,.008)
    cylinder('cotter pin','zinc',(-.647,.036,.321),Y,.005,.016,10)
    screw('lower pivot',(-.647,.044,.321),Y,.006,'zinc',False)
    rod('rocker','bronze',[(-.631,.031,.346),(-.647,.031,.321),(-.653,.031,.346)],.005)
    rod('rear actuating rod','nickel',[(-.653,.031,.346),(-.702,.032,.366)],.0025)
    cylinder('rear balance arm','grease',(-.702,0,.366),Y,.006,.099)
    for side in SIDES:
        rod('rear shoe carrier','zinc',[(-.702,side*.047,.366),(-.796,side*.047,.372),(-.796,side*.016,.369)],.0042)
        box('rear pad','hard rubber',(-.796,side*.012,.368),(.012,.010,.042),.002)

def plated_details():
    # Chrome carried over onto the lever, spring housing and bell skirt.
    p=V((-.202,-.188,1.125))
    d=V((.08,-.18,1)).normalized()
    lathe('rolled bell edge',['nickel','bronze'],p,d,
          [(32.4,5),(34.35,5,1),(34.52,5.8),(34.32,6.7),(33.6,6.95),(33,7.6)],40)
    lathe('bell centre',['zinc','bronze'],p,d,
          [(5.4,27),(11,27),(11,27.8,1),(9,28.6,1),(6,29.1),(4,29.1)],32)
    for j in range(8):
        a=tau*j/8
        q=p+Z.rotation_difference(d)@V((.03*cos(a),.03*sin(a),-.0067))
        box('rim slots','grease',q,(.003,.008,.002),.0007,(0,0,a))
    # Straight spring and clevis details in front of the steering head.
    body=V((-.149,-.035,.9))
    axis=V((-.18,-.12,1)).normalized()
    for end in (-.019,.019):
        cylinder('clamp nut','zinc',body+axis*end,axis,.0067,.0052,6)
    axis=V((-.015,-.01,.088)).normalized()
    q=V((-.127,-.02,.772))
    n=Y.cross(axis).normalized()
    rod('brake return spring','nickel',[q+axis*(.019+.000674*t)+.0046*(n*cos(t)+Y*sin(t)) for t in sample(0,tau*10,98)],.00094)
    cylinder('rod abutment','bronze',q+axis*.017,axis,.006,.004,14)
    cylinder('lower ferrule','grease',q+axis*.061,axis,.0065,.006,14)
    # U-shaped wire guide clamp on the steering head.
    path=[(-.127,-.022,.832),(-.14,-.026,.832),(-.175,-.025,.83),
          (-.198,-.013,.824),(-.20,0,.824),(-.195,.018,.825)]
    rod('return arm clip','zinc',fair(path),.0026)
    screw('return arm pin',(-.144,-.027,.831),-Y,.004,'bronze')
    # Hand-shaped sleeves on the wing stays and old solder around the lead.
    for side in SIDES:
        a=V((.028,side*.053,R+.043))
        b=V((.161,side*.061,basket_center.z-base.BIKE_BASKET_SIZE[2]*.5-.038))
        d=(b-a).normalized()
        for t in (.091,.81):
            q=a.lerp(b,t)
            cylinder('carrier join','zinc',q,d,.0052,.008,14)
            cylinder('sleeve','grease',q+d*.006,d,.0051,.003,14)
        p=V((-.122,.041*side,.648))
        cylinder('blade band','zinc',p,(-.27,0,1),.016,.011,18).scale.y=.78
        screw('band fixing',p+.013*side*Y,Y*side,.0039,'bronze')
    generator=V((-.194,-.052,.604))
    d=V((-.51,.205,.835)).normalized()
    # Knurl the roller and crimp the bottom contact.
    ribs=[]
    for a in sample(0,tau,18)[:-1]:
        ribs.append([generator+Z.rotation_difference(d) @ V((.011*cos(a),.011*sin(a),h)) for h in (.035,.051)])
    wire('knurled cap','nickel',ribs,.00067)
    cylinder('power stud','bronze',generator-d*.051,d,.005,.008,8)
    for t in (-.035,-.031,.002):
        cylinder('generator rib','nickel',generator+d*t,d,.0215,.0016,20)
    # A worn band of lacquer peeled away at the pump mount.
    a=V(BOTTOM).lerp(V(CROWN),.657)
    d=(V(CROWN)-V(BOTTOM)).normalized()
    n=d.cross(Y)
    for i,k in enumerate(('oxide','zinc')):
        vs=[]; fs=[]
        for j,t in enumerate(sample(0,1,32)):
            center=a+d*t*.052
            for sign in SIDES:
                v=.31+.093*sin(3*t)+sign*(.21-.068*i)*sin(pi*t)**.6*rng.uniform(.7,1.24)
                vs.append(center+(.01668+.0001*i)*(n*sin(v)-Y*cos(v)))
            if j:
                h=j*2
                fs.append((h-2,h,h+1,h-1))
        surface('bare steel',vs,fs,k)


# Dynamo and unpowered headlamp


def headlight():
    # Dynamolamp. No emitters. The rolled bezel and fluted lens reflect the sky.
    p=V((.262,0,.689))
    d=V((1,-.06,-.094)).normalized()
    lathe('bullet shell',['green black','plated','black japan'],p,d,
          [(0,-71),(12,-69),(23,-63),(33,-53),(41,-39),(46,-22),(48,-8),(48,7),
           (47.5,9,2),(47,11,1),(49,12,1),(50,14,1),(50,23,1),(49,25,1),(46,27,1),(42,26,1),(41,24,1),(41,12)],44)
    lathe('reflector',['plated','nickel'],p,d,[(44,23),(38,15),(25,5),(12,-2,1),(0,-7)],36)
    cylinder('bulb cup','bronze',p,d,.009,.018)
    lathe('cold lens',['rain'],p,d,[(0,23),(42,22),(43,25),(40,27),(30,30),(16,32),(0,32.5)],36)
    # Orient prisms in local lens frame.
    tr=Z.rotation_difference(d)
    ribs=[]
    for i in range(-8,9):
        offset=i*.0047
        half=sqrt(.041**2-offset**2)
        ribs.append([p+tr @ V((h,offset,.0324-3.75*(h*h+offset*offset))) for h in sample(-half,half,10)])
    wire('lens prisms','rain',ribs,.00093)
    lamp_finish(p,d,tr)
    lamp_hardware(p,d)
    for sign in SIDES:
        screw('shell screw',p+V((.007,.048*sign,0)),Y*sign,.0048,'zinc')
        strapmetal('lamp hanger','brushed tin',(.212,sign*.062,.748),(.252,sign*.05,.688),.019)
        cylinder('lamp hinge','zinc',(.252,sign*.048,.688),Y,.008,.011,18)
    box('switch board','black japan',p+V((-.026,0,.046)),(.04,.021,.006),.002)
    box('toggle','hard rubber',p+V((-.032,0,.051)),(.014,.014,.009),.003)
    generator=V((-.194,-.052,.604))
    axis=V((-.51,.205,.835)).normalized()
    lathe('bottle dynamo',['zinc','grease','black japan','nickel'],generator,axis,
          [(0,-50),(15,-50),(20,-47),(21,-41,2),(21,6),(20,11,3),(13,16),(9,20),
           (9,30,1),(6,30,1),(6,34),(11,35),(11,51),(9,53),(0,53)],24)
    strapmetal('dynamo clip','black japan',(-.12,-.05,.613),generator,.019,.008)
    screw('tension',(-.145,-.056,.608),-Y,.005,'bronze')
    rod('insulated flex','hard rubber',fair([generator-axis*.049,(-.18,-.07,.54),(-.134,-.063,.555),
           (-.12,-.059,.612),(-.145,-.056,.704),(-.093,-.038,.729),(.025,-.045,.727),
           (.111,-.053,.704),(.166,-.048,.679),(.204,-.012,.684)]),.0021)

def lamp_finish(p,d,projector):
    # Turned retaining ring, snap seam, rubber lens gasket.
    lathe('rolled bezel',['plated','grease','nickel'],p,d,
          [(48,11.5),(49.6,12.2),(50.4,13.1,2),(50.8,14),(50.5,15.3),(49.5,15.8),
           (49.5,21),(50.6,21.6),(50.8,22.4),(50.45,23.2),(48,24.6)],48)
    lathe('rubber seal',['hard rubber','zinc'],p,d,[(42,24),(43.2,26),(42,27.2,1),(41.2,26.4),(41,25)],42)
    lathe('rolled band',['nickel','bronze'],p,d,[(47,5),(48.5,5.6),(49.1,6.9,1),(48.8,7.8),(47,8.2)],42)
    # Frosted dimples on the lower half of the lens. A little asymmetry
    # at the joint and in the clips gives the lamp a hand-serviced look.
    grid=[]
    for i in range(2,8):
        x=i*.0053
        a=sqrt(.040**2-x*x)
        grid.append([p+projector @ V((x,v,.0325-3.76*(x*x+v*v))) for v in sample(-a,a,12)])
    wire('cross prisms','rain',grid,.00074)
    lathe('small bulb',['rain'],p,d,[(0,6),(6.5,7),(7,10),(6.5,14),(4,16),(0,17)],14)
    rod('dead filament','bronze',[p+d*.007+V((0,-.0024,0)),p+d*.013+V((0,-.0024,0)),
        p+d*.013+V((0,.0024,0)),p+d*.007+V((0,.0024,0))],.00039)
    # Two tiny ventilation punches on each side, driver switch knurl.
    for side in SIDES:
        for i in range(3):
            a=.62+.11*i
            q=p+V((-.024,.045*side*sin(a),-.045*cos(a)+.002))
            box('air slit','grease',q,(.013,.002,.002),.00072,(a*side,.25,-.2*side))
        q=V((.252,.055*side,.688))
        cylinder('trunnion','zinc',q,side*Y,.009,.005,20)
        cylinder('pivot nut','bare brass',q+Y*.004*side,side*Y,.006,.006,6)
        screw('pivot bolt',q+Y*.007*side,Y*side,.0039,'plated')
        screw('hanger rivet',(.214,.064*side,.741),Y*side,.0046,'nickel')
    for t in (-.004,-.001,.002,.005):
        box('slider knurl','zinc',p+V((-.032+t,0,.055)),(.001,.012,.0016),.00038)
    socket=V((.197,-.016,.682))
    axis=V((-.861,-.469,-.181))
    lathe('rubber gland',['hard rubber','zinc','bronze'],socket,axis,
          [(2,-5),(8,-4),(8,0,1),(7,2,1),(6,3,2),(5,4),(3,8),(2,9)],14)
    # Tie the insulated lead to the steel leg and over the crown.
    rod('wire tie','dark cord',[(.160+.007*cos(t),-.055+.011*sin(t),.679+.00042*t) for t in sample(0,tau*4,47)],.00089)
    rod('wire end','dark cord',[(.166,-.054,.689),(.171,-.069,.682),(.166,-.072,.677)],.001)
    for c in [(-.144,-.054,.703),(-.123,-.055,.611)]:
        x,y,z=c
        points=[(x+.014*cos(t),y+.013+.016*sin(t),z+.00057*t) for t in sample(0,3*tau,44)]
        rod('cable clips','binding',points,.00163)
    vs=[];fs=[]
    for i in range(5):
        a=-.32+.09*i
        p0=p+projector @ V((sin(a)*.05,-cos(a)*.05,.021))
        pearl(vs,fs,p0,X*.0018,Y*.0012,Z*.0021,7,4)
    water=surface('condensation',vs,fs,'rain')
    water.visible_shadow=False


# Front carrier, repairs and cargo


def basket_point(t,u,off=0):
    """t winds around four sides. u runs bottom to top. Abuse concentrated
    on the forward kerb-side corner. All wires share the same buckling field."""
    w,d,h=base.BIKE_BASKET_SIZE
    a=4*(t%1)
    side=int(a)
    v=a-side
    half=.5*(.78+.22*u)
    bend=.108
    b=.80
    if v<b:
        x,y=(-1+2*v/b)*(half-bend),-half
    else:
        angle=(v-b)/(1-b)*pi*.5
        x,y=half-bend+bend*sin(angle),-half+bend-bend*cos(angle)
    x,y=((x,y),(-y,x),(-x,-y),(y,-x))[side]
    x*=w
    y*=d
    near=exp(-((x-.145)/.059)**2-((y+.154)/.074)**2)*u**2
    ripple=.00125*sin(23*t+4*u)+.0009*cos(39*tau/6+3*u)
    swell=1+(off+ripple+.0029*sin(pi*u))/.17
    return basket_center+V((x*swell-.017*near+.004*(u-.5),
                          y*swell+.032*near,
                          h*(u-.50)-.02*near+.0024*sin(tau*(t*3+u*.5))+.003*x))

def basket():
    # A brazed open diamond cage with doubled lip and pressed lower runners.
    # Slightly smaller pitch at the reinforced bottom, repaired wire near corner.
    def hoop(u):return [basket_point(t,u) for t in sample(0,1,128)[:-1]]
    wire('basket rim','zinc',[hoop(1),hoop(.009)],.00325,True,1)
    wire('basket rails','basket',[hoop(u) for u in (.042,.338,.68,.96)],.0016,True,1)
    for rev in SIDES:
        wires={}
        welds=[]
        crooked=({5,7,9,11,13} if rev==-1 else {0,2,4,41})
        for i in range(BASKET_WIRES):
            t=i/BASKET_WIRES+rng.uniform(-.001,.001)
            pts=[]
            dent=(.39+.076*((i+rev)%6))
            for u in sample(0,1,26):
                warp=.00053*rev+.00023*sin(14*u+7*i)
                slip=.00084*sin(17*u+4*i)*sin(pi*u)
                if i in crooked:
                    # Local kinks stay between hoops. Let the bent
                    # wires run in and out of plane on either side.
                    pinch=exp(-((u-dent)*10)**2)
                    slip+=rev*pinch*(.0053+.0011*(i%4))
                    warp+=pinch*(.005+.002*(i%3))*(-1 if i%3 else 1)
                pts.append(basket_point(t+rev*.148*u+slip,u,warp))
            k='basket' if rev<0 else 'zinc'
            if (i*3+rev)%7==1:k='bronze'
            if rev<0 and i in (7,10,11):k='brushed tin'
            if (i-2*rev)%11==2:k='nickel'
            r=.00115 if i in crooked else .00094
            wires.setdefault((k,r),[]).append(pts)
            for j in range(1,26):
                # Corrosion on spot welds, clustered at the horizontal bars.
                if not -.025<(t+rev*.148*j/26+.025)%1-.025<.37:continue
                if j%2 or (j*7+i*19+rev)%10>=3:continue
                welds.append([pts[j].lerp(pts[j-1],.39),pts[j],pts[j].lerp(pts[j+1],.28)])
        for (material,r),paths in wires.items():
            wire('bias wire',material,paths,r)
        if welds:wire('weld scale','tarnish',welds,.00151)
    posts=[]
    for i in range(4):
        for v in (.021,.783,.92):
            posts.append([basket_point((i+v)/4,u,.0018) for u in sample(0,1,12)])
    wire('cage ribs','basket',posts,.00192,res=1)
    floor=[]
    for i in range(2):
        for j in range(11):
            u=(j+.5)/11
            a=basket_point((i+u*.84)/4,.01)
            b=basket_point((i+2+.84*(1-u))/4,.01)
            floor.append([a,(a+b)*.5-Z*.003,b])
    wire('woven pan','zinc',floor,.00155)
    # Open loop at the rear edge and old twists of wire around the failed welds.
    for i,t in enumerate((.018,.178,.208,.229,.37,.77,.945)):
        paths=[]
        for j in range(3+i%3):
            a=t+j*.00165
            paths.append([basket_point(a+.001*r,.981+.030*cos(r*tau),.0045*sin(tau*r)) for r in sample(0,1,10)])
        wire('twisted lashing','bronze' if i%2 else 'oxide',paths,.00091)
        if i==2: rod('snipped tie','zinc',[paths[-1][-1],paths[-1][-1]+V((.009,-.007,-.007)),paths[-1][-1]+V((.013,-.004,-.017))],.001)
    # Rolled base perimeter and two brackets connect to lamp and wheel.
    for sign in SIDES:
        z=basket_center.z-base.BIKE_BASKET_SIZE[2]*.5
        y=.061*sign
        strapmetal('floor reinforcement','green black',(-.058,y,z-.003),(.221,y,z-.003),.015,.009)
        path=[V((0,sign*.055,R)),V((.028,sign*.053,R+.043)),V((.161,y,z-.038)),V((.166,y,z-.009)),V((.158,y,z))]
        rod('carrier leg','black japan',fair(path),.0044,res=2)
        screw('carrier eye',(.162,y,z+.002),Z,.006,'bronze',False)
        box('saddle clip','zinc',(.163,y,z-.011),(.029,.015,.009),.002)
        box('clamp','bronze',(-.084,.073*sign,.959),(.026,.021,.031),.0035)
        screw('bracket fastener',(-.087,.084*sign,.962),sign*Y,.005,'zinc')
    box('back bar','green black',(-.087,0,.96),(.014,.178,.019),.003)
    box('brace under lamp','zinc',(.211,0,.747),(.017,.186,.008),.003)
    straps()
    corner_binding()
    cane_mend()
    bag_tie()

def straps():
    # Leather straps pass through the mesh, with harness buckles
    # and cracked, unravelling tails. One by the head, one round the base.
    back=[(-.066,-.049,1.054),(-.083,-.056,1.064),(-.099,-.06,1.062),(-.108,-.064,1.048),
          (-.108,-.072,1.018),(-.102,-.081,.966),(-.102,-.085,.938),(-.093,-.091,.906),
          (-.088,-.096,.884),(-.074,-.101,.859),(-.079,-.106,.838)]
    front=[(.116,-.060,.746),(.116,-.077,.74),(.118,-.088,.746),(.118,-.095,.773),
           (.118,-.102,.816),(.118,-.11,.849),(.118,-.109,.86),(.118,-.096,.868),(.118,-.088,.861),
           (.118,-.089,.847),(.118,-.082,.802),(.116,-.062,.75)]
    for a,b in [(back[0],(-.068,-.033,.942)),((-.068,-.033,.942),back[5])]:
        strapmetal('strap return','oiled hide',a,b,.018,.003)
    tail=[(.123,-.11,.844),(.123,-.119,.818),(.124,-.118,.783),(.126,-.131,.758),(.131,-.132,.734)]
    for i,(p,q,l) in enumerate([(back,V((-.103,-.085,.938)),V((.45,-.893,0))),(front,V((.119,-.114,.82)),X)]):
        field=V((l.y,-l.x,0))
        t=V(p[-1])
        strap_finish(tail if i else back[4:],l,field)
        ribbon('carrying belt','tan leather' if i else 'oiled hide',fair(p),.022,l,.003)
        if i:
            ribbon('loose end','tan leather',fair(tail),.021,l,.0029)
            t=V(tail[-1])
        if i: q+=field*.007
        rim=[q+field*.002+l*x+Z*z for x,z in ((-.013,-.011),(.013,-.011),(.013,.011),(-.013,.011))]
        rod('roller buckle','brushed tin' if i else 'bronze',rim,.00244,True)
        for side in SIDES:
            tube('buckle shoulder','bare brass' if i else 'tarnish',q+field*.002+l*.013*side-.008*Z,
                 q+field*.002+l*.013*side+.006*Z,.00314,10)
        rod('keeper','tan leather' if i else 'binding',
            [q+field*.002+x*l+.021*Z for x in (-.012,.012)],.00355)
        tube('buckle barrel','plated' if i else 'oxide',rim[0],rim[1],.00326,12)
        rod('buckle tongue','nickel',[q+field*.003-Z*.011,q+field*.005+Z*.004,q+field*.003+Z*.013],.0012)
        tube('buckle pin','bronze',q-field*.009,q+field*.004,.00172,8)
        for j in range(10):
            e=t+l*rng.uniform(-.011,.011)
            d=e+V((rng.uniform(-.007,.007),rng.uniform(-.006,.006),-rng.uniform(.006,.024)))
            rod('strap fray',rng.choice(['cotton','oiled hide','binding']),
                [e+Z*.002,e.lerp(d,.6)+.002*field,d],rng.uniform(.00051,.00119))
        for j in range(3):
            v=(tail if i else back)[-2-j]
            cylinder('eyelet','bare brass' if i else 'tarnish',V(v)+field*.002,field,.00395,.0014,10)
            cylinder('punch','grease',V(v)+field*.0028,field,.0023,.0006,9)

def strap_finish(path,axis,normal):
    # Piping impressed beside the punched holes and a row of broken stitches.
    pts=fair(path,12)
    edges=[];stitches=[]
    for side in SIDES:
        line=[v+side*.0094*axis+normal*.00154 for v in pts]
        edges.append(line)
        for i in range(2,len(line)-2,3):
            if (side+i)%13<3:continue
            stitches.append([line[j]-side*axis*.0011+normal*.00038 for j in (i,i+1,i+2)])
    wire('tooled edge','cane',edges,.00098)
    wire('belt stitches','white rind',stitches,.00076)
    for side in SIDES:
        end=pts[-1]+side*.006*axis
        rod('torn corner','oiled hide',[end+.002*Z,end-.003*Z+side*.001*X,end-.008*Z+side*.0017*X],.00245)

def corner_binding():
    # Old cotton tape stops a fractured joint from rattling.
    # Both free ends turn east in a puff, slightly ahead of the heavier cape.
    path=[]
    for a in sample(0,9*pi,122):
        t=.169+.000837*a
        path.append(basket_point(t,.981+.031*cos(a),.0048*sin(a)))
    ribbon('joint wrap','red cotton',path,.0101,X,.001,.00011)
    p=basket_point(.187,.976,.008)
    loops=[]
    for j in SIDES:
        loops.append([p+V((.007*cos(t)+j*.003,.007*sin(t),.004*sin(t+.91*j))) for t in sample(0,tau,20)[:-1]])
    wire('joint knot','dark cord',loops,.0023,True,1)
    for i in range(2):
        length=(.067,.094)[i]
        width=(.015,.021)[i]
        rand=random.Random(TIE_SEED+i)
        def cloth(u,t,a,b,c):
            x=t*(.013+.012*i+.006*sin(5*t))+.003*sin(11*t+i)*t
            y=-.012*t-.005*sin(6*t+i)*t
            z=-t*length+.003*sin(4*t+i)*t
            # No movement at the knot.
            x+=a*t*t*(.026+i*.015)+b*t*.007
            y+=t*t*(.012*c-.009*b)
            z+=t*t*(a*.026+.008*b)
            angle=.65*sin(6*t+i)+t*(1.37*a+.83*c-.55*b)
            return p+V((x+width*u*cos(angle),y+width*u*sin(angle),
                    z+.0029*u*sin(12*t)+.002*sin(u*13)*t**7))
        uv=[];fs=[];ids=[]
        for j,t in enumerate(sample(0,1,22)):
            for k,u in enumerate(sample(-.5,.5,8)):
                h=len(uv)
                uv.append((u,t))
                if j and k:
                    fs.append((h-10,h-9,h,h-1))
                    ids.append(1 if k in (1,8) else 0)
        for j in range(9):
            u=rand.uniform(-.48,.46)
            h=len(uv)
            v=u+rand.uniform(-.29,.31)
            t=rand.uniform(1.04,1.19)
            uv.extend([(u,.991),(u+.07,.991),(v+.04,t),(v,t)])
            fs.append((h,h+1,h+2,h+3))
            ids.append(rand.randrange(2))
        def rest(*coefs):
            return [cloth(u,t,*coefs) for u,t in uv]
        ob=surface('frayed tie',rest(0,0,0),fs,'red cotton',True,['cane'],ids)
        ob.modifiers.new('tape','SOLIDIFY').thickness=.00072
        ob.shape_key_add(name='Rest')
        for k,mode in enumerate(('Pull','Twist','Relax')):
            key=ob.shape_key_add(name=mode)
            key.slider_min=-1.
            points=rest(*[int(x==k) for x in range(3)])
            key.data.foreach_set('co',[x for v in points for x in v])
            for f in range(-12,139,4):
                w=.22+.54*exp(-((f-14)/7)**2)+.28*exp(-((f-52)/11)**2)+.49*exp(-((f-84)/10)**2)
                key.value=[w+.15*sin(.35*f+i),w*sin(.47*f+.7*i),.73*sin(.57*f+.3*i+.5)][k]
                key.keyframe_insert('value',frame=f+k-.6*i)

def parcel():
    # Waxed paper envelope with tucked triangular gussets, weighted down by
    # the contents. No printed marks. Threads run all the way under the fold.
    centre=basket_center+V((-.004,-.013,-.102))
    theta=.17
    ex=V((cos(theta),sin(theta),0))
    ey=V((-sin(theta),cos(theta),0))
    def p(x,y,z):return centre+ex*x+ey*y+Z*z
    w,d,h=.103,.096,.048
    # Softened paper around a lumpy rectangle. Perturb the rounded folds
    # with a few fine corrugations and an extra deep crease on one end.
    vs=[];fs=[]
    a,b=92,21
    def outline(t):
        t=t%1*4
        frac=t%1
        if frac<.80:
            x=-w+.012+(w-.012)*2*frac/.8
            y=-d
        else:
            f=pi/2*(frac-.8)/.2
            x=w-.012+.012*sin(f)
            y=-d+.012-.012*cos(f)
        return [(x,y),(-y*w/d,x*d/w),(-x,-y),(y*w/d,-x*d/w)][int(t)]
    for j,u in enumerate(sample(-1,1,b)):
        for i in range(a):
            t=i/a
            x,y=outline(t)
            r=1-.057*abs(u)**8+.018*sin(54*t+u*2)+.009*sin(236*t+5*u)+rng.uniform(-.009,.009)
            z=h*u+.0018*cos(44*t+u)+rng.uniform(-.0009,.0009)
            vs.append(p(x*r,y*r,z))
            if j:
                k=(j-1)*a+i
                l=(j-1)*a+(i+1)%a
                fs.append((k,l,l+a,k+a))
    fs.append(tuple(reversed(range(a))))
    fs.append(tuple(range(a*b,a*(b+1))))
    surface('rumpled parcel',vs,fs,'wrap')
    parcel_details(p,ex,ey)
    scallions(p,ex,ey)
    # Tuck-over flaps and split at the visible end.
    for side in SIDES:
        def face(seq):
            obj=surface('waxed fold',[p(x,side*(d+dy),z) for x,z,dy in seq],[tuple(range(len(seq)))],'wrap',False)
            obj.modifiers.new('paper','SOLIDIFY').thickness=.0008
            s._bevel(obj,.00038)
        face([(-.094,-.042,.002),(-.042,.004,.006),(.047,.002,.007),(.094,-.044,.002)])
        face([(-.096,.044,.003),(-.045,-.012,.007),(.013,-.016,.01),(.027,.012,.008),(.029,-.018,.021),(.043,-.014,.01),(.091,.046,.003)])
        rod('tucked seam','cotton',[p(x,side*(d+.002),z) for x,z in ((-.091,-.043),(-.045,.002),(-.091,.043))],.001)
        rod('corner crease','wrap',[p(x,side*(d+.004),z) for x,z in ((.096,-.044),(.045,.001),(.096,.046))],.0015)
    for side in SIDES:
        path=[p(x,.013*side,.049+.0016*cos(72*x)) for x in sample(-.101,.101,30)]
        ribbon('lap joint','wrap',path,.030,ey,.001)
    # Crossed parcel string pulled into the corners.
    for along,offset in [(True,.014),(False,-.021)]:
        r=w if along else d
        path=[]
        for x,z in [(-r-.002,-h+.004),(-r-.003,0),(-r-.002,h-.002),(-r+.004,h+.003),
                    (0,h+.003),(r-.004,h+.003),(r+.003,h-.003),(r+.003,0),(r+.002,-h+.001),
                    (r-.005,-h-.001),(0,-h-.002),(-r+.005,-h-.001)]:
            # Lift the string over both paper flaps.
            if not along and abs(x)>.082:
                x+=(1 if x>0 else -1)*(.001+.008*(1-abs(z)/h))
            if not along and x<-.08:
                # Cross the raised blank label on the outside.
                x=-.114 if abs(z)<.014 else -.106
            path.append(p(x,offset,z) if along else p(offset,x,z))
        if not along:
            path.insert(1,p(-.024,-.113,-.029))
            path.insert(3,p(-.019,-.114,.026))
            path.insert(5,p(-.021,-.099,.052))
        rod('string','twine',path,.00214,True)
        if not along:
            rod('second tie','red cotton',[v+ex*(.017+.005*sin(v.y*45))-.0024*ey for v in path],.00187,True)
            for dx in (-.002,.002):
                rod('twisted binder','dark cord',[v+dx*ex for v in path],.00066,True)
    # Fibrous torn lip, with the second waxed layer showing behind it.
    fray=[]
    for j in range(14):
        v=j/14
        q=p(.013+.014*v,-d-.01+.002*v,-.016+.028*v)
        fray.append([q,q+V((.002,-.001,-rng.uniform(.001,.006)))])
    wire('split fibres','paper edge',fray,.00052)
    lip=[p(x,-d-shift,z) for x,z,shift in ((-.045,-.012,.007),(.013,-.016,.01),(.027,.012,.008))]
    rod('paper edge','rice paper',lip,.00144)
    q=p(-.021,.014,.053)
    for v in (-.002,.002):
        rod('knot','twine',[q+V((v,.004*cos(f),.004*sin(f))) for f in sample(0,tau,16)[:-1]],.00138,True)
    for ang in (.4,3.2):
        t=V((cos(ang),sin(ang),0))
        m=Z.cross(t)
        rod('loop','twine',[q+t*.016*(1-cos(u))+m*.009*sin(u)+Z*.005*sin(.5*u) for u in sample(0,tau,18)],.0014)
        rod('string end','twine',[q,q+.014*m+.003*Z,q+.04*m-.027*t],.0012)


# Drive, accessories and saddle


def drive():
    centre=V(BOTTOM)
    axle=V(HUBS[1])
    cylinder('crank shell','black japan',centre,Y,.024,.077,24)
    cylinder('spindle','grease',centre,Y,.013,.173)
    # Closed oil bath chain case, swaged over an asymmetric tangent outline.
    # Two pressed beads follow its edge.
    pts=[radial(centre,t,.109,-.057) for t in sample(-1.55,1.59,34)]
    pts+=[radial(axle,t,.051,-.057) for t in sample(1.59,4.28,20)]
    vs=[]; fs=[]
    l=len(pts)
    for j,(delta,y) in enumerate(((.004,.012),(.001,.011),(0,.009),(0,-.008),(.002,-.011),(.008,-.012),(.01,-.014),(.011,-.014))):
        for i,p in enumerate(pts):
            n=(pts[(i+1)%l]-pts[i-1]).normalized()
            vs.append(p+Y*y+V((-n.z,0,n.x))*delta)
            if j:
                k=(j-1)*l+i
                m=(j-1)*l+(i+1)%l
                fs.append((k,m,m+l,k+l))
    fs.append(tuple(reversed(range(l))))
    fs.append(tuple(range(7*l,8*l)))
    surface('chain oiler',vs,fs,'green black')
    rod('case seam','zinc',[p-Y*.007 for p in pts],.0014,True)
    rod('case lining','pinstripe',[p-Y*.0006 for p in vs[-l:]],.001,True)
    for p,r in ((centre,.081),(axle,.032)):
        lathe('inspection cap',['black japan','bronze'],p,-Y,
              [(r*1000,68),(r*1000,72,1),(r*1000-4,73),(r*1000-10,74),(15,75),(0,75)],36)
        for a in (.5,2.7,4.5):screw('cap fixing',radial(p,a,r-.008,-.0735),-Y,.0035,'zinc')
    for side in SIDES:
        end=centre+side*V((.112,.086,.135))
        strapmetal('cottered crank','nickel',centre+side*.086*Y,end,.023,.013)
        cylinder('cotter','zinc',centre+side*.086*Y,Y,.016,.016)
        screw('crank nut',centre+side*.096*Y,side*Y,.007,'bronze',False)
        cylinder('pedal thread','zinc',end,Y,.011,.024)
        p=end+side*.061*Y
        cylinder('pedal axle','grease',p,Y,.008,.12)
        for k in SIDES:
            box('cage','zinc',p+k*Y*.049,(.081,.005,.02),.0015)
            box('pedal block','hard rubber',p+k*X*.027,(.024,.095,.028),.004)
            for dx in (-.006,0,.006):
                rod('tread','tyre',[p+k*X*.027+dx*X+u*Y+.014*Z for u in (-.045,.045)],.0012)
        screw('pedal dust cap',p+side*.058*Y,side*Y,.008,'nickel')
    rack()

def pump():
    """Small nickel-plated frame pump seated in two strap clips. The hose
    is stowed alongside the pressure barrel with a red cloth binding."""
    direction=(V(CROWN)-V(BOTTOM)).normalized()
    across=direction.cross(Y)
    centre=V(BOTTOM).lerp(V(CROWN),.455)-.039*Y
    lathe('pump barrel',['pump brass','black japan','nickel','grease'],centre,direction,[
        (0,-213,1),(11,-212,1),(13,-210,1),(13,-202,2),(14,-200,2),(14,-196,2),
        (12.5,-195),(12.5,98,2),(14,99,2),(14,107,1),(13,109,1),(11,112,3),
        (6,112,3),(6,123,1),(13,123,1),(14,126,1),(14,180,1),(15,181,1),(15,188,2),(12,190,2),(0,190)],24)
    for t in (-.152,.071):
        p=centre+direction*t
        cylinder('pump clip','green black',p,direction,.0155,.014,20)
        for offset in (-.006,.006):
            cylinder('clip roll','zinc',p+direction*offset,direction,.016,.0019)
        cylinder('band clamp','zinc',p+.039*Y,direction,.0188,.012,20)
        tube('clip bridge','black japan',p+.011*Y,p+.027*Y,.008,10)
        screw('clip rivet',p-.0154*Y,-Y,.0035,'bronze')
    for t in sample(.132,.176,6):
        cylinder('plunger ribs','hard rubber',centre+direction*t,direction,.0146,.0034,16)
    for t in (-.186,-.181,.086,.089):
        cylinder('scored collar','bronze',centre+direction*t,direction,.0129,.0015,18)
    hose=centre+across*.0185
    tube('pump hose','hard rubber',hose-.17*direction,hose+.093*direction,.004,10)
    for t in (-.151,.072):
        cylinder('hose socket','red',hose+direction*t,direction,.006,.015,12)
        tube('hose clip','zinc',centre+direction*t,hose+direction*t,.003,8)
    for t in (-.166,.089):
        cylinder('hose end','bronze',hose+direction*t,direction,.005,.016,8)

def rack():
    p=V((BACK-.053,0,.768))
    outline=[(-.228,.07,0),(-.245,.058,0),(-.245,-.057,0),(-.224,-.07,0),
             (.212,-.07,0),(.221,-.049,0),(.221,.049,0),(.212,.07,0)]
    rod('carrier rail','black japan',[p+V(v) for v in outline],.006,True)
    for i in range(7):
        box('platform','green black',p+V((-.21+.066*i,0,0)),(.021,.14,.009),.002)
    for side in SIDES:
        for x in (-.205,.121):
            tube('pannier stays','black japan',V(HUBS[1])+Y*side*.058,p+V((x,.066*side,0)),.0058,10)
        tube('bridge','zinc',p+V((.212,.069*side,0)),(-.744,.017*side,.793),.0045,10)
        rod('clamp spring','zinc',[p+V((.093+.019*sin(a),side*(.039+.00079*a),.011+.018*cos(a))) for a in sample(0,tau*5,55)],.002)
    rod('luggage clamp','zinc',[p+V(k) for k in ((.093,-.04,.024),(-.154,-.042,.01),(-.184,-.036,.032),
        (-.184,.042,.032),(-.151,.042,.01),(.093,.04,.024))],.004)
    cylinder('reflector collar','zinc',(BACK-.365,0,.465),-X,.027,.02)
    cylinder('rear reflector','red',(BACK-.377,0,.465),-X,.023,.009,24)

def saddle():
    # Leather sprung saddle. Shaped shell with a hanging skirt, rolled seam
    # and brass rivets at the steel cantle and the nose.
    paths=[(-.939,.027,1.033),(-.926,.072,1.027),(-.9,.091,1.022),(-.863,.097,1.015),
           (-.814,.087,1.007),(-.756,.052,1.001),(-.689,.036,1.003),(-.65,.032,1.006),
           (-.635,.021,1.004),(-.63,.006,.999)]
    pts=fair(paths,4)
    vs=[]; fs=[]
    n=22
    for j,(x,w,z) in enumerate(pts):
        for i,a in enumerate(sample(-1,1,n-1)):
            vs.append(V((x,w*a,z-.017*a*a-.031*a**10+.0007*sin(x*89+4*a))))
            k=j*n+i
            if j and i:fs.append((k-n-1,k-1,k,k-n))
    ob=surface('leather saddle',vs,fs,'oiled hide')
    ob.modifiers.new('hide','SOLIDIFY').thickness=.0045
    for side in SIDES:
        edge=0 if side<0 else n-1
        rod('welt','worn sidewall',[vs[i*n+edge] for i in range(len(pts))],.0022)
        tube('saddle rail','zinc',(-.686,.017*side,.979),(-.896,.066*side,.913),.005)
        tube('nose bridge','grease',(-.686,.017*side,.979),(-.662,.02*side,.991),.005)
        rod('seat spring','nickel',[(-.894+.024*cos(u),side*.065+.024*sin(u),.913+.0027*u) for u in sample(0,tau*5,66)],.0033)
        cylinder('spring foot','zinc',(-.894,.065*side,.912),Z,.017,.009,12)
        for i in (3,8,22,26,30):
            k=i*n+(1 if side<0 else n-2)
            normal=(vs[k+n]-vs[k-n]).cross(vs[k+1]-vs[k-1]).normalized()
            lathe('hide rivet',['bronze','grease'],vs[k],normal,
                [(0,-3),(3.5,-3),(3.5,-.6,1),(4.8,-.3),(4.8,.35),(3.4,1.17),(0,1.6)],12)
        # Oiled linen saddle stitch, a little lighter where the thighs rub.
        seam=[]
        for j in range(len(pts)):
            p=vs[j*n+edge]
            seam.append(p+Z*.0076)
        stitches=[]
        for x,y in zip(seam,seam[1:]):
            divisions=max(1,int((x-y).length/.0046))
            for j in range(divisions):
                stitches.append([x.lerp(y,(j+t)/divisions) for t in (.13,.79)])
        wire('saddle stitches','dark cord',stitches,.00068)
        # The tensioning rail is visible through the gap below the saddle.
        strapmetal('saddle iron','grease',(-.63,side*.004,.961),(-.685,side*.015,.976),.01,.005)
    cylinder('tension adjuster','zinc',(-.651,0,.958),X,.004,.049,12)
    cylinder('nose nut','bronze',(-.633,0,.958),X,.006,.007,6)
    cylinder('tension collar','grease',(-.672,0,.958),X,.007,.012,12)
    tube('adjuster bracket','black japan',(-.674,0,.958),(-.674,0,.986),.006,10)
    cylinder('rail yoke','zinc',(-.68,0,.98),Y,.007,.042)
    # Draw the leather down over the nose. Hide end-on cut edges.
    nose=[vs[(len(pts)-1)*n+i] for i in range(n)]
    strip=[p-V((.002,.0,.004)) for p in nose]
    cap=surface('nose hide',nose+strip,
        [(i,i+1,n+i+1,n+i) for i in range(n-1)]+[tuple(range(n))],'oiled hide',False)
    s._bevel(cap,.0008)
    rod('nose welt','worn sidewall',[nose[0],nose[-1]],.0022)
    # A few drops where the nose sits outside the cape.
    vs=[];fs=[]
    rand=random.Random(SADDLE_SEED)
    for j in range(SADDLE_BEADS):
        x,w,z=rand.choice(pts[18:31])
        u=rand.uniform(-.9,.34)
        p=V((x,w*u,z-.017*u*u-.031*u**10+.0007*sin(x*89+4*u)))
        r=rand.uniform(.00079,.0018)
        pearl(vs,fs,p,X*r,Y*r,Z*r*.82,7,4)
    surface('saddle beads',vs,fs,'rain').visible_shadow=False
    cylinder('saddle clamp','grease',(-.79,0,.951),Y,.019,.076)
    screw('clamp nut',(-.79,-.04,.951),-Y,.009,'bronze',False)
    strapmetal('rear bridge','zinc',(-.894,-.066,.994),(-.894,.066,.994),.022,.01)


# Cape, gusts, toggle and attached rain beads


def cloth_point(u,v,stretch=0,curl=0,flutter=0):
    """u runs rear to front, v crosses the bar at zero. A turn of cloth
    wraps the top tube before breaking into folds below the tangent."""
    t=max(v,0)
    far=max(-v,0)
    phase=u+.059*sin(4*t+u*2.6)+.033*v+.018*sin(9*u-6*v)
    x=-.655+.302*u+.053*t+.015*sin(6*v+2*u)*v-.033*far
    x+=.006*cos(7*v+13*u)+.0012*sin(27*u+39*v)
    drop=max(0,t-.1)*(.21+.136*u+.014*cos(u*9+.4))+max(0,far-.1)*.224
    a=min(pi*.5,max(-pi*.5,v*pi*5))
    r=max(.01385,.0201+.0051*sin(25*u+.6)+.0035*sin(42*u+2))
    z=.885+.019*(x+.77)/.558+r*cos(a)-drop
    fan=1-exp(-(v/.154)**2)
    y=-r*sin(a)+(-.079*t+.097*far)
    y+=fan*(.017*sin(25*phase+.7)+.008*sin(40*phase+4*v)+.004*sin(73*phase-6*v))
    y+=fan*(.0038*sin(26*v+15*u)*sin(13*u+3*v)+.0016*cos(85*v-14*u))
    z+=.009*sin(22*phase+.4)*abs(v)+fan*(.0015*sin(35*phase-22*v)+.0008*sin(72*phase+46*v))
    # Last crumple in the binding.
    y-=.007*t**6*cos(7*u-8*t)
    # A puff pulls east, lifts the front corner. Curl lags across the free edge.
    field=t*t*(.18+.82*u**2)
    x+=field*(.058*stretch+.011*curl*cos(5*u+13*t))
    y+=field*(.023*stretch+.02*curl*sin(5*u-4*t)+.013*flutter*cos(9*u+8*t))
    z+=field*(.041*stretch+.012*curl+.009*flutter*cos(12*u-3*t))
    return V((x,y,z))

def wind_keys(k,j):
    k.slider_min=-1
    k.slider_max=1.5
    for f,w in GUSTS:
        k.value=(w,w*cos(.29*f),sin(.45*f)*(.18+w))[j]
        k.keyframe_insert('value',frame=f+(0,3,5)[j])

def wave_keys(o,fn):
    o.shape_key_add(name='Cut')
    for j,n in enumerate(('Lift','Billow','Trailing edge')):
        k=o.shape_key_add(name=n)
        coeffs=[0,0,0]
        coeffs[j]=1
        k.data.foreach_set('co',[q for p in fn(*coeffs) for q in p])
        wind_keys(k,j)

def cloth_sheet(n,mat,us,vs,fn,hem=True):
    fs=[];ids=[]
    for j in range(len(vs)-1):
        for i in range(len(us)-1):
            k=j*len(us)+i
            fs.append((k,k+len(us),k+1+len(us),k+1))
            edge=min(i,len(us)-i-2,j,len(vs)-j-2)
            ids.append(1 if edge==0 else (2 if hem and edge==2 else 0))
    def surface_points(*params):
        return [fn(u,v,*params) for v in vs for u in us]
    ob=surface(n,surface_points(),fs,mat,True,['binding','hem'],ids)
    ob.modifiers.new('rubber backing','SOLIDIFY').thickness=.0014
    wave_keys(ob,surface_points)
    return ob

def cape():
    # Rain cape, storm flap and sewn edges all use the same animation basis.
    us=sample(0,1,CAPE_COLS)
    vs=sample(-.61,0,22)[:-1]+sample(0,1,CAPE_ROWS-22)
    cloth_sheet('oilskin cape','cape',us,vs,cloth_point)
    def flap(u,v,*params):
        w=.1+u*.82
        t=.094+v*(.23+.10*sin(u*pi))+.024*sin(u*5)
        pt=cloth_point(w,t,*params)
        pt.y-=.004+.01*v**3+.0025*sin(11*u)*v
        pt.z+=.0024*sin(u*17+v*8)
        return pt
    cloth_sheet('storm flap','cape',sample(0,1,55),sample(0,1,16),flap,False)
    # Sew the four press studs directly onto the cloth. Geometry is generated
    # in the tangent frame at the stud, in bike space, also for the key shapes.
    for i,v in enumerate((.21,.434,.68,.91)):
        u=.946
        def snap(a=0,b=0,c=0):
            pt=cloth_point(u,v,a,b,c)
            x=(cloth_point(u+.009,v,a,b,c)-cloth_point(u-.009,v,a,b,c)).normalized()
            d=(cloth_point(u,v+.011,a,b,c)-cloth_point(u,v-.011,a,b,c)).normalized()
            n=d.cross(x).normalized()
            e=n.cross(x)
            return [pt+n*h+(x*cos(f)+e*sin(f))*r for r,h in
                    ((.005,-.003),(.0065,.0007),(.0061,.0025),(.003,.0033),(.0027,.002),(.0001,.0016))
                    for f in sample(0,tau,16)[:-1]]
        fs=[]; ids=[]
        for k in range(5):
            for j in range(16):
                l=k*16+j
                m=k*16+(j+1)%16
                fs.append((l,m,m+16,l+16))
                ids.append(int(k>=3))
        o=surface('snap fastener',snap(),fs,'bare brass' if i!=2 else 'tarnish',True,['grease'],ids)
        wave_keys(o,snap)
    # Cotton repair thread follows the fold, with an irregular stitch pitch.
    vs_uv=[]; fs=[]
    for j in range(43):
        u=.018+j*.0223
        v=.952+rng.uniform(-.003,.003)
        i=len(vs_uv)
        vs_uv.extend([(u,v),(u+.013,v),(u+.013,v+.005),(u,v+.005)])
        fs.append((i,i+1,i+2,i+3))
    def thread(*params):
        return [cloth_point(u,v,*params)-Y*.002 for u,v in vs_uv]
    o=surface('basting stitches',thread(),fs,'cotton')
    o.modifiers.new('thread','SOLIDIFY').thickness=.00056
    wave_keys(o,thread)
    # Cotton drawcord and toggle hang against the flap.
    path=[cloth_point(.275,v)+V((0,-.005*sin(v*15),.0025)) for v in sample(-.28,.09,24)]
    tip=flap(.231,.46)-.017*Y
    path.extend([path[-1]-.013*Y,tip])
    rod('hood drawcord','cotton',path,.0018)
    for j in SIDES:
        drawcord(tip,j)
    cape_wet(flap)
    mended_corner()
    lathe('boxwood toggle',['oiled hide','bronze'],tip,X,[(0,-19),(6,-18),(8,-12),(9,-3,1),(9,3),(8,12),(6,18),(0,19)],14)

def drawcord(tip,side):
    # Toggle end stays fixed, the last centimetres lag behind the gust.
    end=tip+V((.029*side,-.059,-.112-.022*side))
    path=fair([tip,tip+V((.015*side,-.022,-.014)),tip+V((.018*side,-.05,-.06)),end],6)
    vs=[];fs=[]
    for j,p in enumerate(path):
        d=(path[min(j+1,len(path)-1)]-path[max(j-1,0)]).normalized()
        x=d.cross(Y).normalized()
        y=d.cross(x)
        for i,angle in enumerate(sample(0,tau,8)[:-1]):
            vs.append(p+.00184*(x*sin(angle)+y*cos(angle)))
            if j:
                k=(j-1)*8+i
                l=(j-1)*8+(i+1)%8
                fs.append((k,k+8,l+8,l))
    ob=surface('drawcord',vs,fs,'cotton')
    ob.shape_key_add(name='Slack')
    key=ob.shape_key_add(name='Flick')
    def displace(t):
        return V((.022*t+.005*t*t*side,.004*t*t,.005*t))
    key.data.foreach_set('co',[x for i,p in enumerate(vs) for x in p+displace((i//8)/(len(path)-1))])
    key.slider_min=-.4
    cap=lathe('drawcord tip',['bronze','zinc'],end,-Z,[(1,-7),(2.8,-7),(2.8,3,1),(3,4),(3,6),(2,7),(0,7)],12)
    for f in range(-10,141,4):
        wind=.66*exp(-((f-18)/7)**2)+.38*exp(-((f-84)/8)**2)+.16
        value=wind+.17*sin(.39*f+side)+.095*sin(.19*f)
        key.value=value
        key.keyframe_insert('value',frame=f+side+2)
        cap.location=end+value*displace(1)
        cap.keyframe_insert('location',frame=f+side+2)

def cape_wet(flapprofile):
    """Droplets adhering to coated cloth. Use shape keys on the entire batch
    with centres evaluated from the same material coordinates as the cape."""
    rand=random.Random(OILSKIN_SEED)
    drops=[]
    for i in range(CAPE_BEADS):
        u=rand.uniform(.02,.98)
        if i%4==0:
            f=flapprofile
            v=rand.uniform(.31,1)
        else:
            f=cloth_point
            v=rand.choice((rand.uniform(.43,.96),rand.uniform(-.02,.07),rand.uniform(.93,1)))
        r=rand.uniform(.00074,.00221)
        drops.append((f,u,v,r,rand.uniform(.76,1.69)))
    def form(a,b,c,faces=False):
        vs=[];fs=[]
        for fn,u,v,r,h in drops:
            p=fn(u,v,a,b,c)
            # Drops near the upper roll sit above it, others cling to the
            # vertical hanging cloth and stretch slightly under gravity.
            if v<.07:
                offset=Z*.0004
            else:
                offset=-Y*.00041
            pearl(vs,fs,p+offset,X*r,Y*r*.82,Z*(r*h),7,4)
        return (vs,fs) if faces else vs
    vs,fs=form(0,0,0,True)
    wet=surface('beads on cape',vs,fs,'surface water')
    wet.visible_shadow=False
    wave_keys(wet,form)
    # Broken stitching on the turned edge of the flap.
    vs_uv=[];fs=[]
    for i in range(38):
        if i in (6,7,24):continue
        u=.026+i*.025
        t=.895+rand.uniform(-.012,.012)
        k=len(vs_uv)
        vs_uv.extend([(u,t),(u+.017,t),(u+.017,t+.017),(u,t+.017)])
        fs.append((k,k+1,k+2,k+3))
    def stitched(*params):
        return [flapprofile(u,v,*params)-Y*.0011 for u,v in vs_uv]
    o=surface('stitched flap',stitched(),fs,'dark cord')
    o.modifiers.new('thread','SOLIDIFY').thickness=.00098
    wave_keys(o,stitched)


# Rain on metal and keyframed runoff


def rain():
    randoms=random.Random(WATER_SEED)
    rand=randoms.uniform
    vs=[];fs=[]
    def drop(c,size,ratio=1.,rise=1.):
        pearl(vs,fs,c,X*size,Y*(size*ratio),Z*(size*rise),7,4)
    # Arcs of water left by the last gust and the edge beads on the steelwork.
    for j in range(GUARD_BEADS):
        t=rand(-1,-.61) if j%3 else rand(-.6,.55)
        a=rand(.84,2.67)
        r=rand(.00122,.00275)
        drop(guard_point(HUBS[0],a,t),r,rand(.68,1.12),rand(.96,1.5))
    for j in range(BASKET_BEADS):
        t=rand(0,.26) if j%3 else rand(.72,1)
        u=1 if j%4 else .01
        p=basket_point(t,u)
        r=rand(.00102,.00264)
        drop(p+Z*(.0027 if j%3 else -.003),r,.93,rand(.78,1.7))
    for j in range(RIM_BEADS):
        a=rand(.23,2.6)
        r=rand(.00104,.00245)
        drop(radial(HUBS[0],a,.314,-.016),r,.78,rand(.91,1.9))
    for j in range(BELL_BEADS):
        a=rand(0,pi)
        d=V((.08,-.18,1)).normalized()
        q=V((-.202,-.188,1.125))
        f=rand(.02,1.45)
        p=V((cos(a)*.034*cos(f),-sin(a)*.034*cos(f),.007+.0205*sin(f)))
        drop(q+Z.rotation_difference(d) @ p,rand(.00096,.0024),1,.79)
    for j in range(GRIP_BEADS):
        u=rand(.008,.126)
        a=rand(-1.35,1.55)
        p=V((-.272,-.252,1.11))+V((-1,-.117,.047))*u
        drop(p+V((0,.0163*sin(a),.0165*cos(a))),rand(.00073,.00204),.89,.84)
    for j in range(HEAD_BEADS):
        u=rand(.012,.161)
        p=V(NECK)+(V(CROWN)-V(NECK)).normalized()*u-.018*Y
        drop(p,rand(.00071,.0021),1.,rand(1,1.68))
    for j in range(LAMP_BEADS):
        u=rand(-.036,.013)
        a=rand(-1.55,.01)
        r=.049 if u>-.01 else .048+.23*(u+.01)
        p=V((.262,0,.689))+V((u,r*sin(a),r*cos(a)-.094*u))
        drop(p,rand(.00116,.00242),.86,.97)
    beads=surface('edge beading',vs,fs,'surface water')
    beads.visible_shadow=False
    # Staggered flows. A few gather on the rolled lip, others are shed
    # from the bent basket, the lever tip and the bottom of the lamp bezel.
    for end in FRONT_FLOW_FRAMES:
        runner(end,.00314+rng.uniform(0,.00043),False)
    for end in BACK_FLOW_FRAMES:
        runner(end,.00276,True)
    contacts=[(V((.28,-.015,.639)),(7,36,65,103,137)),
              (V((-.387,-.242,1.058)),(12,47,91,128)),
              (basket_point(.195,1)-.004*Z-.002*Y,(22,48,68,107,141)),
              (basket_point(.02,0)-.003*Z,(5,31,49,92,126))]
    for p,ends in contacts:
        for end in ends:release('lip droplet',end,p,rng.uniform(.0021,.00299))

def water_object(n):
    vs=[];fs=[]
    pearl(vs,fs,V(ORIGIN),X,Y,Z,8,6)
    o=surface(n,vs,fs,'running water')
    o.visible_shadow=False
    return o

def key_drop(o,f,p,r,axis=Z,stretch=1):
    o.location=p
    o.rotation_mode='QUATERNION'
    o.rotation_quaternion=Z.rotation_difference(V(axis).normalized())
    r=max(r,.0000002)
    o.scale=(r,r*.94,r*stretch)
    for path in ('location','rotation_quaternion','scale'):o.keyframe_insert(path,frame=f)

def release(name,end,p,r,obj=None):
    """Pin, neck down, then ballistic fall with short highlight tail.
    Local -Z is tilted, so convert world gravity before keying."""
    o=obj if obj is not None else water_object(name)
    g=root.rotation_euler.to_matrix().transposed() @ -Z
    if obj is None:
        key_drop(o,end-16,p,0)
        key_drop(o,end-9,p+g*r*.31,r*.55)
        key_drop(o,end-4,p+g*r*.65,r*.91,Z,1.1)
    key_drop(o,end-1,p+g*r*.87,r,Z,1.5)
    key_drop(o,end,p+g*r*1.25,r*.88,Z,2.22)
    drift=V((rng.uniform(.004,.029),-.007,0))
    altitude=(root.location+root.rotation_euler.to_matrix() @ p).z-base.ROAD_Z
    hit=24*sqrt(2*altitude/9.81)
    for j in range(1,int(hit)+1):
        t=j/24
        pos=p+drift*t+g*(r+4.905*t*t)
        key_drop(o,end+j,pos,r*.89,Z,1.36+.44*j)
    key_drop(o,end+hit,p+g*(altitude-.003)+drift*hit/24,0)
    for fc in o.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            if k.co[0]>=end:k.interpolation='LINEAR'

def runner(end,r,rear):
    # Travels down the front wheel's rolled edge. A thinner thread
    # gathers just behind the drop and dwindles as it is shed.
    a,b=(2.88,3.42) if rear else (1.33,.82)
    o=water_object('spilling off wing')
    tail=water_object('wet trace')
    for i,t in enumerate(sample(0,1,17)):
        u=a+(b-a)*t**1.62
        w=-.90-.102*t
        p=guard_point(HUBS[0],u,w)-Y*.0015
        tangent=V((-sin(u),0,cos(u)))
        f=end-19+i
        rr=r*min(1,t*3)
        key_drop(o,f,p,rr,tangent,1.13+t*.9)
        key_drop(tail,f,p+tangent*(.011 if not rear else -.011),rr*.46,tangent,4+t*5)
    key_drop(tail,end-1,p,r*.32,tangent,1.5)
    key_drop(tail,end,p,0)
    release('runoff',end,p,r,o)


def shoulder_finish():
    # Rubber bleed and flaking along a faded gum sidewall. Keep the ribs
    # slightly proud so they cut the light even in front of the focal plane.
    c=HUBS[0]
    rand=random.Random(DIRT_SEED+42)
    def pt(a,r,dr=.0004):
        y=.0198-.000019*(r-330)**2
        return radial(c,a,r*.001,-y-dr)
    wire('bead trim','worn sidewall',[[pt(t,r,.00014) for t in sample(-.38,3.21,146)]
         for r in (323,330.6)],.00076,res=1)
    vs=[];fs=[];ids=[]
    for j in range(74):
        a=rand.uniform(-.39,3.19)
        length=rand.uniform(.013,.093)
        centre=rand.choice([324,325,329,331])
        spread=rand.uniform(.6,3.5)
        slot=rand.choice([0,0,1,2])
        for i,t in enumerate(sample(0,1,8)):
            l=spread*sin(t*pi)**.5
            k=len(vs)
            vs.extend(pt(a+length*t,centre+side*l*rand.uniform(.61,1.34),.00061) for side in SIDES)
            if i:fs.append((k-2,k-1,k+1,k));ids.append(slot)
    surface('rubber bloom',vs,fs,'tyre',True,['clay','dried splash'],ids)
    # Painted mould marks, a patch of pale dust caught in the shoulder grooves.
    runs=[];wash=[]
    for i in range(-5,38):
        a=i*tau/TREADS-.009
        if rand.random()<.25:continue
        pts=[radial(c,a+dt,r,-y) for dt,r,y in
           ((.008,.350,.009),(.017,.346,.0145),(.021,.344,.0166),(.026,.340,.0189),(.029,.336,.0202))]
        if rand.random()<.22:wash.append(pts[1:])
        else:runs.append(pts[rand.randint(0,2):])
    wire('dry shoulder','worn sidewall',runs,.00124)
    wire('dust streaks','dried splash',wash,.00158)
    # Oxidation creeps down the individual spokes and eats into the rim.
    for i in RUST_NIPPLES:
        a=.17+i*tau/SPOKES
        y=.0025 if i%2 else -.0025
        tip=radial(c,a,.312,y)
        u=a+(-1 if i%4>1 else 1)*6*tau/SPOKES
        foot=radial(c,u,.019,.033*(1 if i%2 else -1))
        tube('rusted shoulder','tarnish',tip.lerp(foot,.036),tip.lerp(foot,.065),.00304,7)
        lines=[]
        for j in range(5):
            r=.314+rand.uniform(-.001,.002)
            start=a-rand.uniform(.002,.025)
            lines.append([radial(c,t,r+rand.uniform(-.00042,.00042),-.0161)
                         for t in sample(start,a+rand.uniform(.006,.033),6)])
        wire('rusted rim seat','tarnish',lines,.00097)
    # Perished yellow hose on the valve neck, ribbed dust cap.
    a=.17+pi/SPOKES
    p=radial(c,a,.31)
    d=(V(c)-p).normalized()
    cylinder('valve sleeve','bare brass',p+d*.008,d,.0039,.009,12)
    for j in range(3):
        cylinder('dust cap lip','worn sidewall' if j==2 else 'tyre',p+d*(.021+j*.0031),d,.0038,.00157,10)
    # Hand-fitted cable clips on the near carrier leg and a rubbed paint strip.
    q=V((.028,-.053,R+.043))
    end=V((.161,-.061,basket_center.z-base.BIKE_BASKET_SIZE[2]*.5-.038))
    d=(end-q).normalized()
    # The interpolating spline has a small bow between stations.
    path=fair([(0,-.055,R),q,end,(.166,-.061,end.z+.029),(.158,-.061,end.z+.038)],5)
    def leg(t):
        t*=5
        j=int(t)+5
        return path[j].lerp(path[j+1],t%1)
    for t,r in ((.17,.0061),(.741,.0059)):
        p=leg(t)
        cylinder('leg ferrule','nickel',p,d,r,.008,12)
        cylinder('ferrule oxidation','oxide',p+.0048*d,d,r,.0022,10)
    rod('stay rub','nickel',[leg(t)-Y*.0039+X*.0012*sin(t*19)
                             for t in sample(.36,.61,12)],.00102)


def lamp_hardware(p,d):
    # The plated half-visor slips over the gasket. Its uneven lip throws
    # the warm reflection into relief against the unlit glass underneath.
    n=-Y+d*d.y
    n.normalize()
    up=n.cross(d)
    def axis(a):return n*sin(a)+up*cos(a)
    def pt(a,u):
        r=.051+.00145*u+.00039*cos(4*a)-.00165*u**2*exp(-((a-.78)*8)**2)
        return p+axis(a)*r+d*(.016+u*(.011+.019*cos(a)**2))
    vs=[];fs=[];ids=[]
    angles=sample(-1.53,1.53,35)
    for j,t in enumerate((0,.08,.45,.84,.95,1)):
        for i,a in enumerate(angles):
            k=len(vs);vs.append(pt(a,t))
            if i and j:
                fs.append((k-37,k-1,k,k-36));ids.append(1 if j in (1,5) else 0)
    hood=surface('pressed visor',vs,fs,'brushed tin',True,['plated'],ids)
    hood.modifiers.new('return','SOLIDIFY').thickness=.00082
    rod('visor bead','plated',[pt(a,1) for a in angles],.00134)
    rod('visor crimp','bronze',[pt(a,.11) for a in angles],.0008)
    for a in (-1.36,1.36):
        screw('visor fastener',pt(a,.58),axis(a),.0033,'bare brass')
    # Two stepped shell strakes, set back from the stamped arm, and a
    # slotted strap with rolled sides and a toothed knuckle.
    path=[(-.058,.027),(-.052,.0345),(-.039,.041),(-.022,.046),(-.008,.048),(.005,.048)]
    for j,a in enumerate((1.35,1.89)):
        pts=[p+d*x+axis(a)*r for x,r in path]
        rod('pressed flute','brushed tin',fair(pts,3),.00181)
        rod('flute crease','grease',[p+d*x+axis(a+.067)*r for x,r in path],.0013)
    for i in range(3):
        a=2.04+.135*i
        pts=[p+d*x+axis(a)*r for x,r in path[1:4]]
        rod('vent shadow','hard rubber',pts,.0023)
        rod('louver','nickel',[q+axis(a)*.0012+up*.0022 for q in pts],.00124)
    q=V((.212,-.062,.748));b=V((.252,-.05,.688))
    u=(b-q).normalized()
    side=u.cross(Y).normalized()
    out=u.cross(side)
    for j in SIDES:
        rod('pressed return','plated',[q.lerp(b,t)+side*j*.0083+out*.0026 for t in (.12,.58,.86)],.00117)
    tube('hanger slot','black japan',q.lerp(b,.3)+out*.00251,q.lerp(b,.73)+out*.00251,.00315,10)
    tube('hanger wear','bare brass',q.lerp(b,.28)+out*.00346-side*.0039,q.lerp(b,.55)+out*.00346-side*.0039,.00097,8)
    q=b-Y*.004
    lathe('locking wheel',['brushed tin','tarnish','plated'],q,-Y,
           [(6,-2),(11,-2),(11,.4,1),(10,1,1),(9,1.7,2),(9,2.8),(6,2.8)],20)
    for j in range(7):
        a=.42+.53*j
        rod('ratchet','bare brass',[radial(q,a,r,-.0017) for r in (.008,.011)],.00087,res=0)
    # Small latch and split pin below the demountable bezel.
    q=p+axis(2.45)*.05+d*.014
    ob=box('snap latch','brushed tin',q,(.026,.006,.012),.0016)
    ob.rotation_euler=rot_to(up*cos(.88)+Y*sin(.88))
    screw('latch thumb screw',q+axis(2.45)*.003,axis(2.45),.0043,'bare brass')
    rod('hinge wire','nickel',[q+axis(2.45)*.003+d*.008+V((.004*cos(t),.004*sin(t),-.006*sin(t))) for t in sample(0,tau,13)],.00122,True)


def spoke_reflector():
    # Yellow acrylic pressed between two clips. The clips span successive
    # spokes on opposite flanges, one packed out to meet a dished wire.
    anchors=[]
    for i in (1,2):
        a=.17+tau*i/SPOKES
        side,direction=(1,1) if i==1 else (-1,-1)
        foot=radial(HUBS[0],a+direction*pi/3,.019,side*(.033+.0027*direction))
        tip=radial(HUBS[0],a,.312,side*.0025)
        q=foot.lerp(tip,.766)
        if i==2:q+=V((-.007,-.004,.003))*(1-.766)/.33
        anchors.append(q)
    p=(anchors[0]+anchors[1])*.5
    p.y=-.019
    x=anchors[1]-anchors[0];x.y=0;x.normalize()
    z=x.cross(Y)
    def pt(t,h,r):
        return p+x*t+z*(h+t*t*2.07)-Y*r
    # Shallow bow follows the wheel. Riveted ends with rounded corners.
    vs=[];fs=[];ids=[]
    for j,(r,w,h) in enumerate(((-.004,.044,.014),(-.002,.046,.015),(.002,.046,.015),
                                (.003,.044,.013),(.004,.042,.012),(.005,.040,.0115))):
        for i in range(32):
            a=tau*i/32
            t=w*cos(a)
            b=h*sin(a)
            vs.append(pt(t,b,r))
            if j:
                k=j*32+i;l=j*32+(i+1)%32
                fs.append((k-32,l-32,l,k));ids.append((0,1,2,0,3)[j-1])
    fs.extend([tuple(reversed(range(32))),tuple(range(160,192))]);ids.extend([0,3])
    surface('reflector rim',vs,fs,'white rind',True,['brushed tin','plated','aged resin'],ids)
    vs=[];fs=[];ids=[]
    for i in range(-9,10):
        for j in range(-2,3):
            a=.004*i;b=.004*j
            if (a/.037)**2+(b/.011)**2>1:continue
            k=len(vs)
            vs.extend([pt(a+t*.002,b+h*.002,.0051) for t,h in ((-1,-1),(1,-1),(1,1),(-1,1))])
            vs.append(pt(a,b,.00642))
            for v in range(4):
                fs.append((k+v,k+(v+1)%4,k+4))
                ids.append(int((v+i*3+j)%5==1))
    surface('pressed facets',vs,fs,'amber acrylic',False,['aged resin'],ids)
    for i,q in enumerate(anchors):
        q0=pt((q-p).dot(x),0,.005)
        tube('reflector clamp','grease',q0,q+Y*.003,.0054,10)
        screw('clip screw',q0,-Y,.00374,'nickel' if i else 'bronze')

def splash_band():
    # Mud driven up from the road collects inside the flange. Widen
    # two interrupted rust scales where impacts broke the rolled edge.
    c=HUBS[0]
    rand=random.Random(SEED+125)
    for a,span,t in ((.961,.092,-.878),(1.174,.137,-.84)):
        vs=[];fs=[];ids=[]
        for j,u in enumerate(sample(0,1,19)):
            width=(.09+rand.uniform(.0,.18))*sin(u*pi)**.37
            for i,y in enumerate((-1,-.63,.25,.73,1)):
                v=max(-1.04,t+y*width+.028*cos(u*19))
                ang=a+u*span
                q=guard_point(c,ang,v)
                q+=V((cos(ang),v,sin(ang)))*rand.uniform(.00095,.00195)
                k=len(vs)
                vs.append(q)
                if i and j:
                    fs.append((k-6,k-5,k,k-1))
                    ids.append(rand.choice([0,0,1,2]) if i in (2,3) else rand.randrange(2))
        ob=surface('chipped wing',vs,fs,'tarnish',False,['oxide','brushed tin'],ids)
        ob.modifiers.new('lifted edge','SOLIDIFY').thickness=.0017
    vs=[];fs=[];ids=[]
    for j in range(94):
        a=rand.choice([.893,1.04,1.30,1.78,2.19,2.92,3.23])+rand.gauss(0,.067)
        a=max(.826,min(a,3.38))
        r=rand.uniform(.00086,.00321)
        v=rand.uniform(-1,-.69)
        pt=guard_point(c,a,v)
        index=len(fs)
        pearl(vs,fs,pt,V((cos(a),0,sin(a)))*r*.85,Y*r*.81,
              V((-sin(a),0,cos(a)))*r*rand.uniform(1,2.83),5,3)
        ids.extend([rand.choice([0,0,1,2])]*(len(fs)-index))
    surface('splash freckles',vs,fs,'clay',False,['dried splash','grease'],ids)
    # Broken, streaked arcs of dirty water on the shoulder, radiating
    # outward into little fans as the tyre spins.
    vs=[];fs=[];ids=[]
    for j in range(128):
        a=rand.choice([-.23,.11,.384,.71,1.478,1.93,2.61,3.17])+rand.gauss(0,.128)
        lo=rand.uniform(.317,.333)
        hi=min(.348,lo+rand.uniform(.004,.029))
        thickness=rand.uniform(.0019,.0096)
        sweep=rand.uniform(.010,.032)
        idx=rand.choice([0,0,0,1,2])
        for i,t in enumerate(sample(0,1,4)):
            r=lo+t*(hi-lo)
            y=sqrt(max(.00001,.0202**2-(r-.332)**2))
            k=len(vs)
            for side in SIDES:
                u=a+side*thickness*rand.uniform(.4,1.4)*(1-t*.91)+t*sweep
                vs.append(radial(c,u,r,-y-.00041))
            if i:
                fs.append((k-2,k-1,k+1,k));ids.append(idx)
    surface('spun silt',vs,fs,'clay',True,['grease','dried splash'],ids)


def cane_mend():
    # On the camera side, a short bamboo splint stops a loose weld from
    # snagging sleeves. Split ends are trapped under the last turn of jute.
    def point(t,u,offset):return basket_point(t,u,offset)
    path=[point(t,.98+.003*sin(t*139),.0049) for t in sample(.072,.139,23)]
    ribbon('splint','cane',path,.009,Z,.0023,.00068)
    rod('cane fibre','dark cord',[q-Y*.001+Z*.0024 for q in path],.00081)
    for j,(t,n) in enumerate(((.078,4),(.122,7),(.219,5))):
        pts=[]
        for a in sample(0,n*tau,n*13):
            v=t+.00036*a+.00086*sin(a+.7*j)
            pts.append(point(v,.981+.034*cos(a),.0073*sin(a)+.0012))
        rod('hemp hitch','twine' if j!=1 else 'cane',pts,.00162)
        q=pts[-1]
        if j==1:
            rod('jammed loop','dark cord',fair([q,q+V((.012,-.005,-.005)),
                 q+V((.019,-.009,-.023)),q+V((.009,-.01,-.031)),q+V((-.007,-.009,-.017)),pts[-28]]),.00194)
            frag=[]
            for i in range(5):
                frag.append([q,q+V((.007,-.004,-.005)),q+V((.022+i*.002,-.012+i*.001,-.011+.003*sin(i*3)))])
            wire('hemp ends','twine',frag,.00078)
    # Three old copper repairs on the lower braces, ends twisted back on themselves.
    for i,(t,u) in enumerate(((.152,.338),(.208,.68),(.236,.042))):
        path=[point(t+.00042*a,u+.017*cos(a),.0044*sin(a)) for a in sample(0,tau*(3+i),40+i*11)]
        rod('solder wrap','bare brass' if i else 'oxide',path,.00135)
        q=path[-1]
        rod('solder stub','bronze',[q,q+V((.005,-.005,-.005)),q+V((.003,-.006,-.015))],.00124)


def parcel_details(p,ex,ey):
    # A plain scrap of rag paper trapped under both turns of the cord.
    # The lower corner has soaked free and the back of the fold is dark.
    rand=random.Random(757)
    vs=[];fs=[];ids=[]
    for j,v in enumerate(sample(0,1,17)):
        for i,u in enumerate(sample(0,1,14)):
            x=-.088+u*.082+v*.007
            z=.043-v*.078+.007*u
            if j==17:z+=rand.uniform(-.003,.002)+.011*u**8
            y=-.107-.003*sin(u*15+v*4)*cos(6*v)-.009*(1-u)**4*v**4-.004*sin(v*pi)
            k=len(vs)
            vs.append(p(x,y,z))
            if i and j:
                fs.append((k-16,k-15,k,k-1))
                ids.append(int(j>13+rand.uniform(-1,2)+cos(u*21)))
    ob=surface('blank parcel slip',vs,fs,'rice paper',True,['paper edge'],ids)
    ob.modifiers.new('fibrous edge','SOLIDIFY').thickness=.0007
    # Curl back the torn flap, brighten the exposed paper core and
    # leave the waterlogged corner a little darker than the main sheet.
    for i,coords in enumerate((
        ((.013,-.104,-.018),(.027,-.105,.012),(.041,-.105,-.013)),
        ((.027,-.105,.012),(.03,-.118,-.018),(.042,-.114,-.021),(.059,-.108,.015)),
        ((.048,-.106,-.006),(.092,-.099,-.047),(.099,-.099,.008),(.091,-.101,.039)),
        ((.103,-.089,.041),(.106,-.03,-.007),(.105,.04,-.014),(.101,.087,.043)))):
        pts=[p(*co) for co in coords]
        ob=surface('sodden fold',pts,[tuple(range(len(pts)))],'soaked kraft' if i!=1 else 'paper edge',False)
        ob.modifiers.new('pleat','SOLIDIFY').thickness=.00081
        rod('fold line','rice paper' if i in (1,3) else 'dark cord',pts[:3],.00121)
    # The top is pinched low under the cords. Loose edges stand up in two waves.
    for j,y in enumerate((-.079,-.036)):
        vs=[];fs=[];path=[]
        for i,u in enumerate(sample(-1,1,27)):
            x=u*.105
            h=(.008+.011*abs(u)**2)*min(1,abs(u+.15)*1.71)
            z=.047+h+.003*sin(9*u+j)+.0018*cos(22*u+1.6*j)
            pt=p(x,y+.004*cos(6*u),z)
            path.append(pt)
            k=len(vs)
            vs.extend((p(x*.94,y-.023,.046),pt,p(x*.98,y+.017,.048)))
            if i:fs.extend([(k-3,k,k+1,k-2),(k-2,k+1,k+2,k-1)])
        ob=surface('crushed parcel lid',vs,fs,'wrap' if j else 'paper edge',False)
        ob.modifiers.new('kraft','SOLIDIFY').thickness=.00066
        rod('deckle','rice paper',path,.00126)
    # A folded dog-ear has soaked loose. The darker impression of
    # the adhesive below it remains inside the edge of the label.
    for k,mat in enumerate(('soaked kraft','white rind')):
        pts=[p(-.082,-.11,.015),p(-.063,-.112,.041),p(-.087+.021*k,-.111-.019*k,.044-.022*k)]
        ob=surface('lifted corner',pts,[(0,1,2)],mat,False)
        ob.modifiers.new('lifting label','SOLIDIFY').thickness=.0009
    rod('paper curl','rice paper',[pts[0],pts[2],pts[1]],.0015)
    # A cord round the end flap, just beside the tear.
    pts=[p(x,y,z) for x,y,z in [(.058,-.061,-.049),(.059,-.098,-.048),(.061,-.109,-.023),
         (.065,-.112,.005),(.067,-.105,.041),(.068,-.079,.062),
         (.063,-.026,.062),(.062,.01,.053),(.060,.097,.046),(.056,.102,-.046),(.057,.021,-.049)]]
    rod('end twine','white rind',pts,.00219,True)
    rod('end strand','dark cord',[q+.0023*ex for q in pts],.00107,True)

def scallions(p,ex,ey):
    # Market scallions across the wrapping. The pale bases are gathered
    # together with cotton, and the leaves bend over one another to the west.
    rand=random.Random(6239)
    q=p(.049,-.05,.071)
    along=(ex-.36*ey).normalized()
    side=Z.cross(along)
    roots=[]
    for i,(y,h) in enumerate(((-.011,.002),(.002,-.006),(.012,-.003),(-.003,.009),(.009,.01))):
        length=rand.uniform(.159,.202)
        end=rand.uniform(.041,.061)
        bend=rand.uniform(.013,.069)
        tilt=rand.uniform(-.038,.057)
        start=q+y*side+h*Z
        def stem(t):
            v=max(0,t)
            height=.004*sin(5.9*t)+v*v*(bend+.013*sin(t*6+i))
            return start-t*(length if t>0 else end)*along+side*(tilt*v*v+.002*cos(5*t+i))+Z*height
        grid=[-1,-.96,-.89,-.8,-.61,-.49,-.21,0,.1,.27,.36,.44,.56,.69,.8,.9,.96,1]
        vs=[];fs=[];ids=[]
        for j,t in enumerate(grid):
            r=.0051+.0028*exp(-((t+.89)*9)**2)-.0012*max(t,0)
            if t>.79:r*=1-.73*((t-.79)/.21)**2
            for k in range(9):
                a=tau*k/9+.43*t+i
                vs.append(stem(t)+r*(side*cos(a)+Z*sin(a)*(.93-.37*max(0,t)**3)))
                if j:
                    a0=(j-1)*9+k
                    a1=(j-1)*9+(k+1)%9
                    fs.append((a0,a0+9,a1+9,a1))
                    ids.append(0 if t<-.17 else 1 if t<.27 else 2 if t<.65 else 3)
        fs.extend([tuple(range(9)),tuple(reversed(range(len(vs)-9,len(vs))))]);ids.extend((0,2))
        stem_ob=surface('spring onion',vs,fs,'bulb',True,['stem','chive tip' if i%2 else 'chive','chive'],ids)
        leaf_twitch(stem_ob,q,along,i)
        for j in range(8):
            foot=stem(-1)+side*rand.uniform(-.0035,.0035)+Z*rand.uniform(-.0035,.0035)
            reach=rand.uniform(.009,.029)
            vec=reach*along+side*rand.uniform(-.014,.017)-Z*rand.uniform(.001,.023)
            roots.append([foot+vec*t+Z*.0018*sin(13*t+j)+side*.0015*cos(9*t+i) for t in sample(0,1,7)])
        if i in (0,2,3,4):
            pts=[stem(.24+t*.67)+side*t**1.8*(-.019+.014*i)+Z*(.022*t+.012*sin(6*t))
                 for t in sample(0,1,15)]
            torn=ribbon('split blade','chive tip' if i==0 else 'chive',pts,.008,(side+Z*.83).normalized(),.0017,.00042)
            leaf_twitch(torn,q,along,i)
    wire('root fibres','twine',roots,.00066)
    cord=[q+along*(.00053*t-.006)+side*.0175*cos(t)+Z*.0164*sin(t) for t in sample(0,6*pi,51)]
    rod('bunch binding','red cotton',cord,.00191)
    q-=side*.018
    for i in SIDES:
        rod('bunch knot','red cotton',fair([q,q+Z*.005+i*along*.005,
            q-Z*.004-side*.007+i*.008*along,q-Z*.018-side*.012+i*.012*along]),.00157)


def sky_in_water(mat,gain):
    # Approximate the bright slit of sky refracted through tiny drops,
    # as in the wet eaves treatment. Camera rays only. Surface normals
    # give the highlight two bands as the water turns on a curve.
    nt=mat.node_tree
    bs=nt.nodes.get('Principled BSDF')
    link=nt.links.new
    def node(kind,x,y):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    n=node('NewGeometry',-1220,-540)
    xyz=node('SeparateXYZ',-1030,-540)
    link(n.outputs['Normal'],xyz.inputs[0])
    ramp=node('ValToRGB',-835,-527)
    def op(name,a,b,x,y):
        nn=node('Math',x,y)
        nn.operation=name
        link(a,nn.inputs[0])
        if isinstance(b,(float,int)):nn.inputs[1].default_value=b
        else:link(b,nn.inputs[1])
        return nn.outputs[0]
    z=op('MULTIPLY',xyz.outputs[2],.5,-1040,-773)
    link(op('ADD',z,.5,-842,-779),ramp.inputs[0])
    stops=ramp.color_ramp.elements
    stops.remove(stops[1])
    for i,(u,value) in enumerate(((0,.055),(.225,.028),(.284,.84),(.342,.014),(.625,.02),(.816,.37),(.91,1.),(.953,.25),(1,.16))):
        el=stops.new(u) if i else stops[0]
        el.position=u
        el.color=(value,value,value,1)
    path=node('LightPath',-600,-873)
    camera=op('MULTIPLY',ramp.outputs[0],path.outputs['Is Camera Ray'],-363,-768)
    link(op('MULTIPLY',camera,gain,-150,-693),bs.inputs['Emission Strength'])
    bs.inputs['Emission Color'].default_value=(.67,.82,.94,1)

def sliding_beads():
    # Run directly along the deformed basket wires. Creeping at the
    # start, caught briefly in the crossing, then leave the junction.
    paths=[]
    for o in col.objects:
        if not o.name.startswith('BIKE_bias wire'):continue
        for spline in o.data.splines:
            pts=[V(v.co[:3]) for v in spline.points]
            if pts[16].y<-.082 and -.01<pts[16].x<.187:
                paths.append(pts)
    paths.sort(key=lambda row:row[16].x)
    for i,(t,end) in enumerate(((.11,9),(.76,18),(.49,37),(.97,47),(.61,62),(.84,82),(.5,110))):
        if not paths:break
        pts=paths[int((len(paths)-1)*t)]
        o=water_object('catch on mesh')
        top=25-i%4
        bottom=9 if i%3 else 17
        size=.00244+.00019*(i%3)
        for j,u in enumerate(sample(0,1,16)):
            a=top-(top-bottom)*u**1.83
            n=int(a)
            q=pts[n].lerp(pts[n+1],a-n)-Y*.0011
            d=(pts[n+1]-pts[n]).normalized()
            key_drop(o,end-19+j,q,size*min(1,u*3.5),d,1.26+u*.98)
        release('fallen condensation',end,q,size,o)
    # Tiny bright tracks below the valve and towards the hub.
    for i,end in ((0,33),(3,22),(5,60),(7,72),(4,95)):
        a=.17+tau*i/SPOKES
        side=1 if i%2 else -1
        direction=1 if i%4<2 else -1
        foot=radial(HUBS[0],a+direction*pi/3,.019,side*(.033+.0027*direction))
        tip=radial(HUBS[0],a,.312,side*.0025)
        o=water_object('slip along spoke')
        d=tip-foot
        for j,t in enumerate(sample(0,1,14)):
            q=foot.lerp(tip,.945-.39*t**1.55)-Z*.0015
            key_drop(o,end-17+j,q,.00234*min(1,t*4),d,1.25+t*.86)
        release('shed off spoke',end,q,.00236,o)


def bag_tie():
    # One small, well-used bag slipped over the rim by its twisted
    # handles. The lower gusset catches a little air after the gust.
    q=basket_point(.045,.996,.002)
    for side in SIDES:
        path=[q+V((.0045*side+.002*sin(3*t),.0104*cos(t),.009*sin(t))) for t in sample(0,tau,20)]
        rod('poly loop','bag seam',path,.0037)
    q-=Y*.011
    path=[q+V((.008*sin(t),.005*cos(t),.006*sin(2*t))) for t in sample(0,tau,21)]
    rod('bag knot','bag film',path,.0043)
    for side in SIDES:
        pts=fair([q,q+V((side*.009,-.003,.006)),q+V((side*.018,-.006,.014)),q+V((side*.022,-.003,.001))])
        ribbon('knot end','bag seam',pts,.009,Y,.00074,.00015)
    vs=[];uv=[];fs=[];ids=[]
    cols=24
    for j,v in enumerate(sample(0,1,30)):
        for i in range(cols):
            u=tau*i/cols
            uv.append((u,v))
            if j:
                k=(j-1)*cols+i
                m=(j-1)*cols+(i+1)%cols
                fs.append((m,k,k+cols,m+cols))
                ids.append(int(j>=29 or i in (5,18,21) or (i==15 and j<23) or (i==1 and j>18)))
    def shape(wind,twist,ruffle):
        pts=[]
        for u,v in uv:
            t=u+.67*v+.28*sin(7*v)+twist*v*.65
            f=sin(pi*v*.91)**.6
            r=.004+f*(.016+.006*cos(5*u+v*6)+.003*sin(13*u-7*v)+.002*sin(17*u+23*v)+.0019*cos(30*v+3*u))
            x=.006*v+cos(t)*r+.004*sin(8*v)+v*v*(.021*wind+.009*ruffle)
            y=-.009*v-.004*sin(6*v)+sin(t)*r*(.45+.16*twist)+v*v*.005*ruffle
            z=-.113*v+.006*sin(3*t+15*v)*v**2-.012*cos(t*2)*v**6+.006*v*v*wind
            z+=.003*v*sin(20*v+3*u+.4*ruffle)
            pts.append(q+V((x,y,z)))
        return pts
    fs.append(tuple(reversed(range(len(uv)-cols,len(uv)))));ids.append(1)
    bag=surface('spare bag',shape(0,0,0),fs,'bag film',True,['bag seam'],ids)
    bag.shape_key_add(name='Slack')
    for i,name in enumerate(('Lift','Turn','Twitch')):
        k=bag.shape_key_add(name=name)
        k.slider_min=-1.
        coords=shape(int(i==0),int(i==1),int(i==2))
        k.data.foreach_set('co',[v for pt in coords for v in pt])
        for f in range(-9,135,3):
            puff=.22+sum(amp*exp(-((f-peak)/width)**2) for peak,width,amp in
                         [(14,7,.63),(34,4,.28),(49,7,.49),(82,8,.68),(105,11,.23)])
            k.value=(puff+.1*sin(.36*f),puff*sin(.39*f+.38),.72*sin(.47*f+.54)*(.44+puff))[i]
            k.keyframe_insert('value',frame=f+1.5*i)

def mended_corner():
    # Worn fold and a patch from another cape. Dense stitch spacing
    # follows the same material coordinates as the animated lower corner.
    def uv(u,v):return (.681+.192*u-.024*v,.729+.164*v+.049*u)
    coords=[];fs=[];ids=[]
    for j,v in enumerate(sample(0,1,12)):
        for i,u in enumerate(sample(0,1,14)):
            k=len(coords);coords.append(uv(u,v))
            if i and j:
                fs.append((k-16,k-1,k,k-15))
                ids.append(int(i in (1,14) or j in (1,12)))
    def points(a,b,c):
        return [cloth_point(u,v,a,b,c)-Y*(.003+.00088*sin(u*92+4*v)) for u,v in coords]
    o=surface('oilskin repair',points(0,0,0),fs,'oiled patch',True,['binding'],ids)
    o.modifiers.new('wax cloth','SOLIDIFY').thickness=.00082
    wave_keys(o,points)
    coords=[];fs=[]
    for j in range(4):
        for t in sample(.068,.86,10):
            if j==3 and .48<t<.67:continue
            k=len(coords)
            for x,y in ((t,.064),(t+.046,.061),(t+.049,.095),(t,.095)):
                coords.append(uv(*((x,y),(1-y,x),(1-x,1-y),(y,1-x))[j]))
            fs.append((k,k+3,k+2,k+1))
    def seam(a,b,c):return [cloth_point(u,v,a,b,c)-Y*.0044 for u,v in coords]
    thread=surface('hand darn',seam(0,0,0),fs,'twine')
    thread.modifiers.new('thread','SOLIDIFY').thickness=.0007
    wave_keys(thread,seam)
    # A paler line along the turned hem follows the arc of the gust.
    uvlist=[];fs=[]
    for j in range(80):
        u=j/79
        k=len(uvlist)
        uvlist.extend([(u,.967),(u,.974)])
        if j:fs.append((k-2,k-1,k+1,k))
    def fold(a,b,c):return [cloth_point(u,v,a,b,c)-Y*.0018 for u,v in uvlist]
    trim=surface('rubbed hem',fold(0,0,0),fs,'cane')
    trim.modifiers.new('rubbed piping','SOLIDIFY').thickness=.0008
    wave_keys(trim,fold)

def bell_patina():
    axis=V((.08,-.18,1)).normalized()
    p=V((-.202,-.188,1.125))
    rot=Z.rotation_difference(axis)
    def pt(a,r,z):return p+rot@V((r*cos(a),r*sin(a),z))
    for i,(a,b) in enumerate(((-2.12,-1.72),(-1.49,-1.28),(-1.13,-.64))):
        path=[pt(t,.0344,.006+.00061*sin(40*t)) for t in sample(a,b,11)]
        rod('rust on bell','tarnish',path,.00192)
        path=[pt(t,.0315,.0146+.0006*sin(t*24)) for t in sample(a+.04,b-.035,10)]
        rod('bell scuff','brushed tin',path,.00109)
    rod('striker spring','nickel',[p+V((-.036+.00034*t,-.017+.005*cos(t),-.002+.005*sin(t)))
                                 for t in sample(-tau*3,tau*3,54)],.00116)


def leaf_twitch(ob,p,d,i):
    # Only the tips, clear of the knot, respond to the small currents
    # that pass through the lower mesh. Split leaves follow their stem.
    ob.shape_key_add(name='Damp')
    key=ob.shape_key_add(name='Flicker')
    key.slider_min=-1.
    vs=[]
    for vert in ob.data.vertices:
        pt=vert.co
        t=min(1.,max(0.,(p-pt).dot(d)/.184))**2.7
        vs.append(pt+t*V((.0033,.0041+.001*i,.0061+.00064*i)))
    key.data.foreach_set('co',[a for pt in vs for a in pt])
    for f in range(-10,135,4):
        pulse=.59*exp(-((f-15)/7)**2)+.36*exp(-((f-53)/12)**2)+.51*exp(-((f-81)/9)**2)
        key.value=.08+pulse+.11*sin(.35*f+i)+.13*sin(.49*f+.5*i)
        key.keyframe_insert('value',frame=f+i*.61)

def wheel_fittings():
    # The pressed retainer bends over the axle flat, with one bright
    # hex corner and rusty safety tab. The crossed stays are clamped
    # just above the dropout by a curved steel strap.
    p=V(HUBS[0])
    lathe('retaining plate',['brushed tin','tarnish','nickel'],p,-Y,
          [(9,59),(15,59),(16,60,1),(15.6,61,1),(14,61.5,2),(10,62)],24)
    rod('spring tab','bare brass',[p+V((-.013,-.061,.003)),p+V((-.012,-.067,.003)),p+V((-.009,-.071,.004))],.00255)
    lathe('nut cap',['nickel','grease','brushed tin'],p,-Y,
          [(4,69),(8,69),(8,71,1),(7,71.5,2),(6,73,2),(5,74),(4,74)],16)
    rod('cotter','brushed tin',[p+V((.005*cos(t),-.075,.0055+.004*sin(t))) for t in sample(0,tau,16)],.00122,True)
    rod('split pin','zinc',[p+V((0,-.074,.002)),p+V((0,-.075,-.006)),p+V((.005,-.078,-.012))],.00169)
    # Wear runs lengthwise on the near blade. Follow its varying taper.
    path=fair([(0,-.053,R),(-.023,-.052,.376),(-.045,-.05,.407),
             (-.061,-.048,.445),(-.086,-.045,.526),(-.118,-.04,.635),(-.143,-.038,.717)],5)
    pts=[q-Y*(.005+.005*i/30) for i,q in enumerate(path)]
    rod('blade trim','brushed tin',[q-X*.007+Y*.0014 for q in pts[9:25]],.00136)
    for j in (7,18,25):
        d=(path[j+1]-path[j-1]).normalized()
        x=Y.cross(d).normalized()
        c=path[j]
        r=.009+.009*j/30
        ring=[c+x*r*cos(a)+Y*(.006+.005*j/30)*sin(a) for a in sample(0,tau,16)[:-1]]
        rod('fork band','brushed tin' if j!=7 else 'bare brass',ring,.00197,True)
    # Braided sleeve where the lead crosses the mudguard.
    q=V((.025,-.045,.727));q2=V((.111,-.053,.704))
    d=(q2-q).normalized()
    for i in (.09,.32,.37,.78,.81):
        cylinder('flex clip','bronze' if i>.5 else 'zinc',q.lerp(q2,i),d,.00354,.005,10)
