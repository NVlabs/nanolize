"""The Last Drops, steel, patched duck, old paint. Builders all use metres.
Batches are grouped by function and bevel radius. Objects have unit scale.

Round two map
    build() is at the end. Assemblies emit their animated parts immediately.
    Remaining static batches stay in D until the last line of build().
    Cloth motion is authored once on the cut pattern and once on its cords.
    Keep attachments in the matching batch so both move together.
    Make artwork changes in GLYPHS, lettering() or stationery(). Image data is
    computed during assembly and packed. No files or render-time Python needed.
    Surface and Marks handle the finishes. Local board edge coordinates and
    undeformed cloth coordinates come from mesh_fields().
    R is local to the package. Independent wear passes use offsets from SEED.
    The seats, pot contents, steam, laundry, lantern, fan,
    hanging implements and main drops are other packages' work.
"""
import random
from math import sin,cos,pi,exp

import numpy as np
import bpy
import base as b
import craft
from mathutils import Vector as V, Euler
from collections import defaultdict
SEED=8647
SCALLOPS=18
PANELS=9
NX=SCALLOPS*22
NY=16
TILES=32
DROPS=95
POST_CLIPS=8
CROSS_CLIPS=6
FRONT_DOORS=8
END_DOORS=2
END_TILES=7
LOUVERS=10
TAR_STREAKS=7
RAIN_PATHS=26
ROOF_LEAVES=26
WET_GUSSETS=23
POST_DEW=47
RAIN_STAINS=46
BENT_NAILS_PER_POST=5
PEAR_WATTS=48
STRIP_WATTS=32
PEAR_GLOW=8.5
STRIP_GLOW=4
P='FRAME_'
X0,X1=b.ROOF_X
Y0,Y1=b.ROOF_Y
Z0,Z1=b.ROOF_Z
RIBS=(X0,b.POST_X[0],-1.37,-.38,b.BULB[0],1.59,b.POST_X[1],X1)
A,B=b.COUNTER_X
F,H=b.COUNTER_Y
T=b.TOP_Z
VALLEYS=(X0,-2.274,-2.061,-1.706,-1.510,b.DRIP_X[0],-1.034,b.DRIP_X[1],-.563,-.377,b.DRIP_X[2],.269,.489,b.DRIP_X[3],1.042,1.249,1.525,b.DRIP_X[4],2.117,X1)
COUNTER_SLIPS = [
    ('\u4e91\u541e\u9762', '\u4e09\u89d2'),  # Wonton noodles, 3 jiao
    ('\u725b\u8089\u9762', '\u4e94\u89d2'),  # Beef noodles, 5 jiao
    ('\u6c64\u7c89', '\u4e8c\u89d2'),  # Rice noodle soup, 2 jiao
    ('\u51c9\u8336', '\u4e94\u5206'),  # Herbal tea, 5 fen
    ('\u52a0\u86cb', '\u4e00\u89d2'),  # Extra egg, 1 jiao
    ('\u767d\u7ca5', '\u4e00\u89d2'),  # Plain congee, 1 jiao
]
RACK_SLIPS = [
    ('\u7c73\u7c89', '\u4e8c\u89d2'),  # Rice vermicelli, 2 jiao
    ('\u6cb3\u7c89', '\u4e8c\u89d2'),  # Flat rice noodles, 2 jiao
    ('\u4e91\u541e', '\u4e8c\u89d2'),  # Wontons, 2 jiao
    ('\u725b\u8089', '\u4e09\u89d2'),  # Beef, 3 jiao
    ('\u6c64\u9762', '\u4e8c\u89d2'),  # Noodle soup, 2 jiao
    ('\u51c9\u8336', '\u4e94\u5206'),  # Herbal tea, 5 fen
    ('\u52a0\u86cb', '\u4e00\u89d2'),  # Extra egg, 1 jiao
    ('\u767d\u7ca5', '\u4e00\u89d2'),  # Plain congee, 1 jiao
]
WET_MARKS=18
SOOT_RUNS=23
SPATTERS=38


# Batch construction and primitive shapes ------------------------------------
def height(y):
    return Z0+(y-Y0)*(Z1-Z0)/(Y1-Y0)


def ob(name,data=None):
    o=bpy.data.objects.new(P+name,data)
    C.objects.link(o)
    return o


def mat(name,rgb,rough=.45,metal=0,glow=0):
    m=M[name]=bpy.data.materials.new(P+('EMIT_' if glow else '')+name)
    s=craft.principled(m)
    s.inputs['Base Color'].default_value=(*rgb,1)
    s.inputs['Metallic'].default_value=metal
    s.inputs['Roughness'].default_value=rough
    if glow:
        s.inputs['Emission Color'].default_value=(*rgb,1)
        s.inputs['Emission Strength'].default_value=glow
        m.cycles.emission_sampling='NONE'
    return m


def palette():
    mat('Teak',(.148,.065,.026))
    mat('Pole',(.098,.057,.033))
    mat('Insulation',(.019,.021,.016))
    mat('Galvanised',(.27,.28,.262),.36,.77)
    mat('Rust',(.15,.058,.023),.57,.47)
    mat('Counter',(.48,.46,.42),.24,.91)
    mat('Ivory',(.78,.665,.452),.23)
    mat('LampGreen',(.036,.143,.091),.27,.19)
    mat('Brass',(.42,.243,.072),.35,.65)
    mat('Opal',(1,.476,.168),.24,0,PEAR_GLOW)
    mat('Fluorescent',(.698,1,.90),.37,0,STRIP_GLOW)
    mat('Pine',(.26,.145,.061))
    mat('Duck',(.034,.148,.102),.62)
    mat('Canvas',(.051,.174,.129),.55)
    mat('Hemp',(.442,.291,.13),.71)
    mat('Salt',(.29,.355,.284),.64)
    mat('Sail',(.249,.322,.204),.59)
    mat('Red',(.39,.049,.021))
    mat('Jade',(.105,.218,.173))
    mat('Black',(.027,.024,.022))
    finishes()


def add(g,m,v,f,bv=0,smooth=False):
    vs,fs,ms,sm=D[(g,bv)]
    j=len(vs)
    vs.extend(v)
    fs.extend([tuple(j+i for i in face) for face in f])
    ms.extend([m]*len(f))
    sm.extend([smooth]*len(f))


def emit(g,bv=0,parent=None):
    vs,fs,ms,sm=D.pop((g,bv))
    me=bpy.data.meshes.new(P+g)
    me.from_pydata(vs,[],fs)
    mesh_fields(me,g,vs)
    idx={}
    for m in ms:
        if m not in idx:
            idx[m]=len(idx)
            me.materials.append(M[m])
    me.polygons.foreach_set('material_index',[idx[m] for m in ms])
    me.polygons.foreach_set('use_smooth',sm)
    me.update()
    o=ob(g,me)
    if bv:
        mod=o.modifiers.new('Roundover','BEVEL')
        mod.width=bv
        mod.segments=3 if bv>=.003 else 2 if bv>=.001 else 1
        mod.harden_normals=True
        mod.use_clamp_overlap=False
    if parent:
        o.parent=parent
        o.location=-parent.location
    return o


def shell(n):
    return [tuple(range(n-1,-1,-1)),tuple(range(n,2*n))]+[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]


def box(g,m,p,d,bv=0,rot=None):
    x,y,z=[t*.5 for t in d]
    v=[(i*x,j*y,k*z) for k in [-1,1] for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    if rot:
        q=Euler(rot).to_matrix() if type(rot)==tuple else rot
        v=[q@V(a) for a in v]
    add(g,m,[V(p)+V(a) for a in v],shell(4),bv)


def beam(g,m,p,q,w,d,bv=.0015):
    u=V(q)-V(p)
    box(g,m,(V(p)+V(q))*.5,(w,d,u.length),bv,u.to_track_quat('Z','Y').to_matrix())


def band(n,k):
    return [(i+j*n,(i+1)%n+j*n,(i+1)%n+j*n+n,i+j*n+n) for i in range(n) for j in range(k-1)]


def turn(g,m,p,profile,n=28,axis=(0,0,1),smooth=True):
    q=V((0,0,1)).rotation_difference(V(axis).normalized())
    v=[V(p)+q@V((r*cos(i*2*pi/n),r*sin(i*2*pi/n),z)) for r,z in profile for i in range(n)]
    add(g,m,v,band(n,len(profile)),smooth=smooth)


def rod(g,m,p,q,r,n=12):
    u=V(q)-V(p)
    rot=V((0,0,1)).rotation_difference(u.normalized())
    v=[V(c)+rot@V((r*cos(i*2*pi/n),r*sin(i*2*pi/n),0)) for c in [p,q] for i in range(n)]
    add(g,m,v,shell(n))


def tube(g,m,pts,r,n=7):
    v=[]
    pts=list(map(V,pts))
    for j,c in enumerate(pts):
        u=(pts[min(j+1,len(pts)-1)]-pts[max(j-1,0)]).normalized()
        if not j: a=u.orthogonal().normalized()
        k=u.cross(a).normalized()
        a=k.cross(u)
        v.extend(c+r*(a*cos(i*2*pi/n)+k*sin(i*2*pi/n)) for i in range(n))
    add(g,m,v,band(n,len(pts)),smooth=True)


def ring(g,m,p,r,t,axis=(0,0,1),n=24):
    turn(g,m,p,[(r+t*cos(i*pi/4),t*sin(i*pi/4)) for i in range(9)],n,axis)


def ball(g,m,p,r,h=None,n=12):
    turn(g,m,p,[(r*cos(i*pi/8),(h or r)*sin(i*pi/8)) for i in range(-4,5)],n)


def lamp(name,p,w,c,kind='POINT'):
    data=bpy.data.lights.new(P+'LAMP_'+name,kind)
    data.energy=w
    data.color=c
    o=ob('LAMP_'+name,data)
    o.location=p
    return o


# Working light sources and timber dimensions --------------------------------
def pendant():
    x,y,z=b.BULB
    top=height(y)-.125
    pivot=ob('PorcelainRose')
    pivot.location=(x,y,top)
    rod('Socket','Ivory',(x,y,top-.006),(x,y,top+.06),.034,24)
    rod('Flex','Insulation',(x,y,z+.11),(x,y,top),.0026)
    turn('Opaline','Opal',b.BULB,[(.0001,-.043),(.014,-.041),(.026,-.034),(.036,-.021),(.041,-.007),(.041,.005),(.037,.018),(.031,.028),(.024,.037),(.019,.05),(.018,.064)],40)
    turn('Flex','LampGreen',b.BULB,[(.132,.061),(.134,.064),(.129,.068),(.09,.078),(.063,.091),(.05,.107),(.047,.126),(.028,.13),(.01,.13)],48)
    turn('Flex','Reflection',b.BULB,[(.023,.103),(.05,.094),(.076,.081),(.092,.074),(.131,.061)],48)
    ring('Flex','Galvanised',(x,y,z+.061),.132,.0035,n=48)
    rod('Flex','Black',(x,y,z+.058),(x,y,z+.149),.024,24)
    for i in range(6): ring('Flex','Brass' if i==1 else 'Insulation',(x,y,z+.064+i*.007),.024,.0025)
    for i in range(3): ring('Flex','Ivory',(x,y,z+.129+i*.008),.022,.004)
    pear_detail(pivot,top)
    emit('Flex',parent=pivot)
    emit('Opaline',parent=pivot).visible_shadow=False
    light=lamp('Pear',b.BULB,PEAR_WATTS,(1,.464,.19))
    light.data.shadow_soft_size=.036
    light.parent=pivot
    light.location-=pivot.location
    for f in range(-2,124,3):
        dx=.048*sin(f*.158+2.42)+.007*sin(f*.094-1.67)
        dy=.016*sin(f*.162+.33)
        pivot.rotation_euler=(dy/(top-z),-dx/(top-z),.04*sin(.056*f))
        pivot.keyframe_insert(data_path='rotation_euler',frame=f)


def fluorescent():
    x,y,z=b.TUBE
    h=b.TUBE_LEN*.5
    rod('Phosphor','Fluorescent',(x-h,y,z),(x+h,y,z),.022,32)
    emit('Phosphor').visible_shadow=False
    box('Ballast','Ivory',(x,y,z+.077),(h*2+.1,.114,.057),.004)
    for s in (-1,1):
        u=x+s*(h+.011)
        box('Ballast','Ivory',(u,y,z+.021),(.033,.062,.094),.004)
        rod('Caps','Galvanised',(u,y,z),(u-s*.036,y,z),.023,24)
        rod('Caps','Insulation',(u-s*.13,y,z+.101),(u-s*.13,y,height(y)-.04),.005)
    a=lamp('Strip',(x,y-.024,z-.035),STRIP_WATTS,(.62,1,.829),'AREA')
    a.data.shape='RECTANGLE'
    a.data.size=b.TUBE_LEN
    a.data.size_y=.054
    a.rotation_euler.x=-.30
    socket=craft.principled(M['Fluorescent']).inputs['Emission Strength']
    for f in range(0,122,2):
        k=1+.025*sin(1.11*f)-.205*exp(-((f-46)/2)**2)-.12*exp(-((f-52)/1.4)**2)-.14*exp(-((f-101)/2.3)**2)
        a.data.energy=STRIP_WATTS*k
        a.data.keyframe_insert(data_path='energy',frame=f)
        socket.default_value=STRIP_GLOW*k
        socket.keyframe_insert(data_path='default_value',frame=f)
    M['Fluorescent'].node_tree.animation_data.action.name=P+'PhosphorFlutter'


def skeleton():
    post_finish()
    for x in RIBS[1:-1]:
        beam('Ribs','Pole',(x,Y0+.013,Z0-.048),(x,Y1-.018,Z1-.044),.048,.058)
    for y in (*b.POST_Y,b.BULB[1]):
        beam('Bents','Teak',(X0+.02,y,height(y)-.086),(X1-.02,y,height(y)-.086),.069,.073)
    rod('Rail','Galvanised',b.HOOK_A,b.HOOK_B,.012,24)
    for x,y,z in [b.HOOK_A,b.HOOK_B]:
        rod('Rail','Galvanised',(x,y,z),(x,y,height(y)-.07),.007)
    for z in b.SHELF_Z:
        box('Shelf','Pine',(sum(b.RACK_X)*.5,sum(b.RACK_Y)*.5,z-b.PLANK*.5),(b.RACK_X[1]-b.RACK_X[0],b.RACK_Y[1]-b.RACK_Y[0],b.PLANK),.002)
    for x in (b.RACK_X[0]-.022,b.RACK_X[1]+.022):
        for y in (b.RACK_Y[0]+.025,b.RACK_Y[1]-.025):
            box('Rack','Teak',(x,y,1.135),(.046,.051,2.03),.002)
    box('Steeltop','Counter',((A+B)/2,(F+H)/2,T-.026),(B-A,H-F,.052),.006)
    box('Chest','Teak',((A+B)/2,(F+H)/2,.557),(B-A-.069,H-F-.09,.823),.003)


def finishes():
    mat("DryMix",(.236,.198,.14),.86)
    mat("Rubber",(.183,.082,.036),.38)
    mat('Fawn',(.65,.53,.286),.54)
    mat('Flax',(.46,.307,.133),.61)
    mat('Binding',(.021,.064,.043),.54)
    mat('DarkTape',(.056,.086,.057),.36)
    mat('Bottle',(.024,.116,.079),.57)
    m=mat('Water',(.83,.89,.87),.076)
    s=craft.principled(m)
    s.inputs['Transmission Weight'].default_value=.93
    s.inputs['IOR'].default_value=1.333
    for i,m in enumerate(['Flax','LampGreen','Ivory','Black']):
        craft.vary(M[m],.014,.28,.27,6.5,SEED%8+i)
    mat('Earthen',(.27,.116,.048),.72)
    mat('Grout',(.16,.138,.103),.78)
    mat('Fluted',(.099,.185,.139),.42)
    mat('Coal',(.047,.066,.061),.35,.61)
    mat('Worn',(.38,.221,.103),.5)
    mat('Oxide',(.202,.079,.032),.66)
    mat('Rain',(.036,.044,.037),.19)
    mat('Enamel',(.67,.546,.327),.3)
    mat('Lacquer',(.245,.029,.015),.34)
    mat('Cinnabar',(.482,.048,.022),.43)
    mat('Graphite',(.032,.032,.025),.58)
    for j,c in enumerate([(.613,.571,.455),(.686,.604,.431),(.60,.562,.49),(.56,.49,.374),(.783,.717,.562),(.324,.459,.413),(.401,.251,.103),(.31,.422,.484)]):
        mat('Glaze'+str(j),c,.26)
# Sailcloth. x runs along the scallops and t runs down the skirt.
# All piping, patches and drops are deformed with the same basis.


# Sailcloth and leak ---------------------------------------------------------
def clamp(v): return max(0,min(v,1))


def ease(t):
    t=clamp(t)
    return t*t*(3-2*t)


def mix(a,b,t): return a+(b-a)*t


def grid(g,m,n,k,fn,reverse=False,smooth=True):
    vs=[fn(i/n,j/k) for j in range(k+1) for i in range(n+1)]
    fs=[]
    for j in range(k):
        for i in range(n):
            a=j*(n+1)+i
            f=(a,a+1,a+n+2,a+n+1)
            fs.append(f[::-1] if reverse else f)
    add(g,m,vs,fs,smooth=smooth)


def thick(o,w=.001):
    mod=o.modifiers.new('Folded edge','SOLIDIFY')
    mod.thickness=w
    mod.offset=-1
    return o


def backfold(x):
    return ease((x-b.HEM_GAP[0]+.057)/.057)*ease((b.HEM_GAP[1]-x+.057)/.057)


def lantern_guard(x):
    # Bent willow hoops hold the wet valance forward of the lantern swing.
    left,right=(p[0] for p in b.LANTERN_CLEAR)
    return ease((x-left+.253)/.231)*ease((right+.175-x)/.153)


def roll(x):
    return .007*sin(x*9)+.003*sin(x*12.5)-.009
# Weighted valleys keep the secondary drips registered while the scallops lift.


def drip_weight(x):
    return 1-ease((min(abs(x-p) for p in b.DRIP_X)-.002)/.117)


# Two low points between ribs, and a worn, partly unpicked valance.
BOWLS=((-1.79,-2.836,.193,.176),(.981,-2.635,.237,.215))
SNAGS=(-.275,.479,1.646)

def caught_water():
    # Flat water surfaces clipped into the depressions of the roof.
    m=mat('Pond',(.056,.119,.114),.094,.46)
    s=Surface('Pond')
    n=s.noise(88,2)
    s.done(s.plus(.069,s.mul(n,.078)),n,.0004,.22)
    for x,y,w,d in BOWLS:
        def pool(u,v):
            a=.944*v*cos(2*pi*u)
            c=.944*v*sin(2*pi*u)
            r=a*a+c*c
            return (x+w*a,y+d*c,height(y)-.073-.053*max(0,r-.674)**2+.00094*sin(a*17+c*12))
        grid('Ponded','Pond',31,7,pool,True)
    roof_breath(emit('Ponded'))


def frayed_corner():
    rr=random.Random(SEED+331)
    # Binding has come adrift on the low ripped lobe. A folded tail still
    # connected on one side, and broken weft trailing behind.
    def tab(u,v):
        x=-.587+.037*u
        p=V(frill(x,.945,.005))
        return p+V((-.019*v+.018*sin(v*pi)*v-.027*u*v,
                    -.015*v+.008*sin(10*v+u*2)*v,
                    -(.086-.025*u)*v+.002*sin(u*17)*v))
    grid('Scallops','Salt',7,10,tab,True)
    grid('Scallops','Binding',2,10,lambda u,v:tab(.12+.133*u,v)+V((0,-.002,0)),True)
    for j in range(15):
        p=tab(rr.random(),.986)
        l=rr.uniform(.013,.069)
        tube('Cord','Flax' if j%3 else 'Binding',[p+V((.004*sin(k+j),.003*sin(k*2+j),-l*k/6)) for k in range(7)],rr.uniform(.0005,.0012),4)
    # Hand lacing along the ends of the two replacement sections.
    for i in (1,2,5,6):
        u=mix(X0,X1,i/PANELS)
        for j in range(11):
            t=.078*j+.057
            l=rr.uniform(.008,.014)
            tube('Cord','Flax' if j%4 else 'Worn',[frill(u-l,t,.001),frill(u-.011,t,.006),frill(u+.009,t+.04,.008),frill(u+l,t+.051,.001)],.00174,5)
    # Blown-out eyelets. Black hole, ragged ring of pale torn backing, rust streak.
    for i,x in enumerate(SNAGS):
        p=V(frill(x,.066,.004))
        ring('Cord','Pulp',p,.011,.0024,(0,-1,.14),12)
        rod('Cord','Graphite',p,p+V((0,-.003,0)),.009)
        for j in range(4):
            q=p+V((.009*sin(j*1.5),-.002,.009*cos(j*1.5)))
            tube('Cord','Flax',[q,q+V((.003,-.005,-.005)),q+V((-.002,-.009,-rr.uniform(.011,.039)))],.00098,4)
        v=V((x+.044,Y0+.002,Z0-.015))
        tube('Remainder','Flax',[v+V((.016*sin(j*.5),.017*cos(j*.5),.019*sin(j*.5))) for j in range(12)]+[v+V((-.016,-.018,-.048)),v+V((.013,-.023,-.071))],.0027,7)
    # Two sets of knotted tie-downs from fixed outside corners to posts.
    for x,s in ((X0+.025,1),(X1-.025,-1)):
        q=V((b.POST_X[0 if s==1 else 1],b.POST_Y[0],2.114 if s==1 else 2.032))
        p=V(frill(x,.771,.006))
        d=(q-p).normalized()
        for i in range(2):
            tube('Halyard','Flax' if not i else 'Teak',[p.lerp(q,j/12)+V((s*.048*sin(j*pi/12),-.012*i,-(.084+.041*i)*sin(pi*j/12))) for j in range(13)],.0045-i*.001,7)
        ring('Halyard','Brass',p,.013,.0032,(0,-1,0),16)
        for i,t in enumerate((.043,.856,.938)):
            h=p.lerp(q,t)+V((s*.048*sin(t*pi),-.002,-.084*sin(t*pi)))
            for k in (-1,0,1):
                ring('Halyard','Flax' if k else 'Pine',h+.0058*k*d,.008,.0035,d+V((0,.19*k,.11*k)),12)
        lashing(q.x,q.y,q.z,4,.047,'Flax',.129)


def seam_runs(soot,wet,pixel):
    rr=random.Random(SEED+681)
    for j in (1,2,3,5,6,7,8):
        x=mix(X0,X1,j/PANELS)+rr.choice((-.013,.015))
        sign=rr.choice((-1,1))
        for k in range(3):
            pts=[]
            for i in range(21):
                v=i/20
                t=.031+v*(.927-.12*k)
                u=x+sign*(k*.006+.002*cos(t*9)+.0008*sin(t*36+j)+.004*v)
                pts.append(pixel(u,t,rr.uniform(2.2,4.6)*(1-v*.75)))
            soot.stroke(pts,.78-.18*k,.71)
            wet.stroke([(u,v,r*.58) for u,v,r in pts],.94,.62)


def frill(x,t,d=0):
    gap=backfold(x)
    x=mix(X0+.001,X1-.001,(x-X0)/(X1-X0))
    for j,(a,c) in enumerate(zip(VALLEYS,VALLEYS[1:])):
        if x<c: break
    w=mix(max(0,j-.5),min(SCALLOPS,j+.5),(x-a)/(c-a))
    w+=.034*sin(2*w*pi)*cos(w*1.7)
    k=ease((x-X0)*8)*ease((X1-x)*8)*(1-gap)
    z=Z0+roll(x)-t*(Z0-b.HEM_Z-.009-.004*sin(11*x)-.076*(1-abs(sin(w*pi))**.46))
    z+=gap*t*.066+k*(.0035*sin(x*26+t*1.7)+.002*sin(x*65-t*4))*t
    y=Y0+.08*gap+k*(.006*sin(17*x)+.019*sin(12*x-t*1.2)+.015*sin(31*x+1.2*t+.79*sin(4*x))+.004*sin(x*75+t*4))*(.08+.92*t)+.004*cos(t*13+x*8)*k
    shield=lantern_guard(x)
    y=mix(y,Y0-.119*ease(t*3.72)-.009*sin(17*x-3*t)*t,shield)
    wt=drip_weight(x)*t**2
    y=mix(y,Y0+.001,wt*.98)
    z=mix(z,Z0+roll(x)+(b.HEM_Z+.002-Z0-roll(x))*t,wt*.91)
    # Three pulled fastening points expose the wooden lath. Keep the five
    # weighted crowns and the folded-back gutter notch where they were.
    missing=sum(exp(-((x-u)/.098)**2) for u in SNAGS)
    tear=ease((x+.705)/.142)*ease((-.517-x)/.048)
    short=ease((x-1.855)/.093)*ease((2.134-x)/.084)
    z-=k*(.057*missing*(1-.57*t)+(.114*tear-.071*short)*max(0,t)**2.3)
    z+=k*(1-drip_weight(x))*t*(.013*sin(8*x+1)+.012*cos(3.34*x))
    y+=k*(.014*sin(x*41+5*t+1)*tear*t-.012*missing)
    return (x,y-d,z)


def cloth_motion(o):
    o.shape_key_add(name='Cut')
    keys=o.data.shape_keys
    keys.name=P+'WetHem'
    # Low frequency lift plus two travelling ripples in quadrature.
    for h in range(6):
        key=o.shape_key_add(name='Lift_%s'%h)
        key.slider_min=-1
        for i,v in enumerate(o.data.vertices):
            x,y,z=v.co
            r=clamp((Z0+roll(x)-z)/.24)
            a=(1-.773*lantern_guard(x))*ease((x-X0)/.31)*ease((X1-x)/.29)*(1-backfold(x))*r**1.44
            a*=1-.937*drip_weight(x)*ease((r-.46)/.51)
            # Halyard eyes and upper eyelets stay seated during a gust.
            a*=ease((r-.14)/.27)
            a*=ease((min(x-X0,X1-x)-.037)/.078)
            ph=x*4.9+r*1.3+.51*sin(x*4.1)
            if h==0: u=(.036,-.069,.019)
            elif h==1: u=(.009,.046,.015)
            elif h<=3:
                k=sin(ph+h*pi/2)
                u=(k*.008,k*.047,k*.019)
            else:
                k=sin(2.58*ph+.65*r+h*pi/2)
                u=(k*.003,k*.018,k*.009)
            key.data[i].co=v.co+V(u)*a
        for f in range(-2,126,3):
            wind=exp(-((f-34)/11)**2)+.91*exp(-((f-94)/12)**2)
            if h==0: s=wind
            elif h==1: s=sin(f*.159+.6)*(.75-.19*wind)
            elif h<=3: s=sin(f*.227+h*pi/2)*(.56+.41*wind)
            else: s=sin(f*.354+h*pi/2)*(.54+.42*wind)
            key.value=s
            key.keyframe_insert(data_path='value',frame=f)
    keys.animation_data.action.name=P+'WestWind'


def skirt():
    g='Scallops'
    # Mismatched rolls of waterproofed cloth.
    for i in range(PANELS):
        x1=mix(X0,X1,i/PANELS)
        x2=mix(X0,X1,(i+1)/PANELS)
        tint=['Duck','Hemp','Duck','Canvas','Bottle','Salt','Duck','Bottle','Canvas'][i]
        grid(g,tint,NX//PANELS,NY,lambda u,v: frill(mix(x1,x2,u),v),True)
        for f0,f1,d,m in [(.005,.134,.001,'Binding'),(.876,.925,.0017,'Fawn'),(.943,.999,.002,'Binding')]:
            grid(g,m,NX//PANELS,2,lambda u,v: frill(mix(x1,x2,u),mix(f0,f1,v),d),True)
        if i>0:
            grid(g,'DarkTape',2,NY,lambda u,v: frill(x1+.016*u-.008,v,.003),True)
    # New and old repairs, with narrow stripes salvaged from a grain sack
    for x,w,t1,t2,m in [(-2.15,.134,.03,.87,'Sail'),(-1.12,.19,.04,.993,'Sail'),(-.32,.166,.18,.52,'Bottle'),(.684,.087,.0,1,'Sail'),(1.004,.127,.42,.98,'DarkTape'),(1.474,.19,.09,.79,'Canvas'),(1.94,.131,.29,.72,'Sail')]:
        def patch(u,v,q=.006):
            return frill(x+w*(u-.5)+.021*v+.003*sin(v*16),mix(t1,t2,v)+.018*(u-.5),q)
        grid(g,m,16,12,patch,True)
        if m=='Sail':
            for u in (.138,.747):
                grid(g,'Binding',2,12,lambda a,v:patch(u+a*.063,v,.0077),True)
        for u in (.046,.949):
            for j in range(7):
                rod('Cord','Flax',patch(u,(j+.2)/7,.0085),patch(u,(j+.67)/7,.0085),.001,5)
    # Corded lower edge and narrow double top stitching.
    for t,m,r in [(1,'Fawn',.0033),(.155,'Flax',.0011),(.852,'Flax',.00087)]:
        tube('Cord',m,[frill(mix(X0+.004,X1-.004,i/NX),t,.003) for i in range(NX+1)],r,6)
    for i in range(DROPS):
        x=R.uniform(X0+.03,X1-.03)
        if backfold(x)>.1: x-=.46
        r=R.uniform(.0013,.0042)
        p=V(frill(x,1,.004))
        ball('Cord','Water',p-V((0,0,.64*r)),r,r*R.uniform(1,2.1),7)
    for x in b.DRIP_X:
        p=V(frill(x,1,.003))
        ball('Cord','Water',p-V((0,0,.0038)),.0043,.0077,9)
    # Brass eyelets, edge crimps.
    for i in range(SCALLOPS*2):
        x=mix(X0,X1,(i+.5)/(SCALLOPS*2))+.021*sin(2.294*i)
        if min(abs(x-q) for q in SNAGS)<.078: continue
        p=V(frill(x,.078,.004))
        rod('Seizing','Black',p,p+V((0,-.002,0)),.008)
        ring('Seizing','Brass',p,.009,.0024,(0,-1,0),14)
        if i%2==0:
            tube('Seizing','Flax',[p,p+V((-.002,-.008,.005)),p+V((0,-.007,.025)),p+V((.005,.013,.029)),p+V((.01,.029,-.026))],.0022)
    state=R.getstate()
    frayed_corner()
    R.setstate(state)
    hem_wear()
    stitches()
    cloth_motion(thick(emit(g),.0013))
    cloth_motion(emit('Cord'))


def canopy():
    # Membrane supported by raised ribs, sunken pockets between.
    ribs=RIBS
    def drape(x,y,d=0):
        q=(y-Y0)/(Y1-Y0)
        for j,(a,c) in enumerate(zip(ribs,ribs[1:])):
            if x<=c+.0001: break
        mid=max(0,sin(pi*(x-a)/(c-a)))**.72
        sag=(.084+.014*cos(9*x+3*y)+.01*cos(x*23+y*2.5))*mid*min(1,(c-a)*1.35)
        z=height(y)-sag*abs(sin(pi*q*2))**.76+(.004*sin(x*48+y*3)+.003*sin(x*23+y*5))*sin(q*pi)+roll(x)*(1-q)+d
        # Ease into each timber instead of letting its corners pierce the canvas.
        sx=min(abs(x-r) for r in ribs)
        sy=min(abs(y-r) for r in (*b.POST_Y,b.BULB[1],b.TUBE[1],b.HOOK_A[1]))
        z=max(z,height(y)-.032-.67*max(sy-.088,0)+d)
        z=max(z,height(y)-.011-.63*max(sx-.036,0)+d)
        for u,v,w,h in BOWLS:
            r=((x-u)/w)**2+((y-v)/h)**2
            z=mix(z,height(v)-.12+.064*r+d,ease((2.1-r)/1.29))
        return (mix(X0+.002,X1-.002,(x-X0)/(X1-X0)),y+(.08*backfold(x)+.004*cos(x*8))*max(0,1-q*4),z)
    g='Roof'
    for i in range(PANELS):
        x1=mix(X0,X1,i/PANELS)
        x2=mix(X0,X1,(i+1)/PANELS)
        grid(g,'Duck' if i%3 else 'Canvas',17,36,lambda u,v:drape(mix(x1,x2,u),mix(Y0,Y1-.002,v)))
        if i:
            grid(g,'Sail' if i in (2,6,8) else 'Binding',3,36,lambda u,v:drape(x1+.034*(u-.5),mix(Y0,Y1-.002,v),.005))
    roof_breath(thick(emit(g),.003))
    sail_repairs(drape)
    caught_water()
    for x,s in [(X0,1),(X1,-1)]:
        def end(u,v,d=0):
            y=mix(Y0,Y1-.005,u)
            return (x+s*(.026+.008*sin(y*27+v)+.006*sin(y*9-1.5*v)+d),y,height(y)-.006-v*(.117+.054*abs(sin(12*pi*u))**.6+.014*sin(y*6)))
        grid('Returns','Duck',165,6,end,s<0)
        grid('Returns','Fawn',165,1,lambda u,v:end(u,.89+.06*v,-.003),s<0)
        tube('Selvage','Binding',[end(j/165,1) for j in range(166)],.004)
        tube('Selvage','Binding',[(x+s*.016,y,height(y)-.014) for y in (Y0,Y1-.004)],.01)
    roof_breath(thick(emit('Returns'),.0018),True)
    roof_breath(emit('Selvage'),True)
    for x1,x2,y in [(X0+.03,b.HEM_GAP[0]-.04,Y0+.021),(b.HEM_GAP[1]+.04,X1-.02,Y0+.021)]:
        rod('Lath','Teak',(x1,y,Z0-.026),(x2,y,Z0-.026),.019,12)
    # Tin channel pitches down into the basin's fixed drip.
    x,y,z=b.LEAK
    def trough(u,v):
        return (x+(u-.5)*(.032+v*.084),y+v*.19,z+v*.042+abs(2*u-1)**2*.014*(1+.38*v))
    grid('Spout','Galvanised',12,9,trough)
    thick(emit('Spout'),.0014).modifiers[-1].offset=1.
    seed_state=R.getstate()
    lip_clips(trough)
    R.setstate(seed_state)
    x,y,z=b.LANTERN_HOOK
    for u in (x-.26,x+.249):
        tube('Willow','Teak',[(u,Y0+.035,Z0-.021),(u,Y0+.003,Z0-.031),(u,Y0-.024,Z0-.051),(u,Y0-.073,Z0-.069),(u,Y0-.105,Z0-.084)],.007)
    tube('Willow','Pole',[(u,Y0-.102,Z0-.084) for u in (x-.26,x+.249)],.007)
    rod('LanternEye','Rust',(x,y,z+.044),(x,y,z+.112),.006)
    ring('LanternEye','Galvanised',(x,y,z+.027),.023,.004,(0,1,0))
    for j in range(3):
        ring('LanternEye','Rust',(x,y,z+.042+.007*j),.008,.0024)


def awning():
    canopy()
    skirt()


def sail_repairs(drape):
    """Ponding along seams, bitumen repairs, debris from the vine."""
    rr=random.Random(SEED+71)
    mat('Pitch',(.021,.026,.019),.32)
    mat('Damp',(.036,.088,.052),.134)
    mat('Runoff',(.096,.171,.121),.116,.17)
    mat('Leaf',(.17,.199,.047),.42)
    mat('Ochre',(.274,.138,.03),.49)
    mat('Spent',(.276,.037,.086),.47)
    mat('Bract',(.475,.033,.113),.39)
    for k,(x,y,w,h,skew,c) in enumerate((
        (-2.069,-2.09,.37,.56,-.052,'Sail'),(-1.07,-1.63,.5,.64,.148,'Bottle'),
        (-.77,-3.365,.388,.402,.027,'Hemp'),(-.257,-2.01,.347,.409,-.053,'Salt'),
        (.334,-.974,.397,.591,-.124,'Bottle'),(.67,-2.798,.316,.73,.039,'Salt'),
        (1.37,-3.265,.42,.427,.054,'Bottle'),(1.887,-2.131,.297,.833,.039,'Bottle'),
        (1.876,-3.38,.176,.267,.034,'Sail'))):
        def patch(u,v,f=.008):
            return drape(x+(u-.5)*w+(v-.5)*skew,y+(v-.5)*h+.013*sin(11*u+k),f)
        grid('RoofPatches',c,14,13,lambda u,v:patch(u,v))
        for u in (.053,.94):
            if c=='Sail':
                grid('RoofPatches','Binding',1,14,lambda a,v:patch(u+.045*a,v,.0096))
            for j in range(9):
                a,d=patch(u,(j+.1)/9,.011),patch(u,(j+.55)/9,.011)
                rod('Mending','Flax' if k%3 else 'DarkTape',a,d,.0018,5)
        for v in (.054,.953):
            tube('Mending','DarkTape',[patch(j/14,v,.009) for j in range(15)],.0026,5)
    roof_breath(thick(emit('RoofPatches'),.0015))
    for j in range(TAR_STREAKS):
        x=mix(X0,X1,(j+1)/9)
        y=rr.uniform(Y0+.08,Y1-1.41)
        h=rr.uniform(.44,1.19)
        def line(u,v):
            return drape(x+.025*sin(j*.519)+.017*sin(v*7+j)+.054*(u-.5)*(.65+.35*sin(v*23+j)+.11*sin(v*102)),y+h*v+.025*u,.008)
        grid('Caulk','Pitch',4,26,line)
    for i in range(RAIN_PATHS):
        x=rr.uniform(X0+.11,X1-.13)
        y=rr.uniform(Y0+.083,Y0+.99)
        h=rr.uniform(.84,2.19)
        basin=rr.uniform(.004,.095)
        def trickle(u,v):
            width=(.009+.01*(sin(v*32+x*32)**8)+basin*exp(-((v-.47)/.093)**2))
            return drape(x+.024*sin(13*v+i)+.008*sin(27*v+i)+width*(u-.5),y+h*v,.0043+.0019*(sin(u*pi)))
        grid('Seep','Runoff' if i%4==0 else 'Damp',3,35,trickle)
    # Damp leaves caught against raised bindings
    for i in range(ROOF_LEAVES):
        group=i%3
        x,y=rr.choice([(1.72,-3.236),(.27,-1.902),(1.30,-2.716),(-.704,-3.367)])
        x+=rr.uniform(-.317,.325)
        y+=rr.uniform(-.19,.28)
        a=rr.uniform(-pi,pi)
        length=rr.uniform(.047,.147) if group else rr.uniform(.035,.076)
        width=rr.uniform(.29,.56)*length
        def blade(u,v):
            k=width*(2*u-1)*.5*(sin(pi*v)**.762)+.005*sin(pi*v*2)
            t=(v-.5)*length
            return drape(x+cos(a)*t+sin(a)*k,y+sin(a)*t-cos(a)*k,.006+.009*abs(2*u-1)*sin(v*pi)+.007*v**4)
        grid('Flotsam',rr.choice(['Ochre','Leaf']) if group else rr.choice(['Spent','Bract']),4,7,blade)
        tube('Mending','Worn',[blade(.5,j*.125) for j in range(8)],.00098,4)
    roof_breath(thick(emit('Flotsam'),.0007))
    for g in ('Seep','Mending','Caulk'): roof_breath(emit(g))


def hem_wear():
    rr=random.Random(SEED+631)
    # Released threads and catches, hanging directly off the stitched lower edge
    for j in range(SCALLOPS):
        x=rr.uniform(X0+.041,X1-.044)
        gap=backfold(x)
        if gap>.1: x-=.263
        h=rr.uniform(.012,.056)
        for i in range(rr.randint(2,5)):
            p=V(frill(x+rr.uniform(-.012,.012),.99,.006))
            t=rr.uniform(.39,1.17)
            tube('Cord',rr.choice(['Binding','Sail','Flax']),[p+V((.005*sin(k*1.59+i),.004*sin(k*1.16),-k*h*t/5)) for k in range(6)],rr.uniform(.00057,.0011),4)
    # more glints on the wet lip next to the spout
    for j in range(WET_GUSSETS):
        x=rr.uniform(.817,1.882)
        p=V(frill(x,rr.uniform(.7,.995),.0065))
        r=rr.uniform(.0014,.0036)
        ball('Cord','Water',p,r,r*rr.uniform(.86,1.4),7)


def roof_breath(o,side=False):
    # Same standing and travelling modes on the membrane, wet spots and mends.
    # Pressure response is slower than the flap at the eave. Battens pin the tarp.
    n=len(o.data.vertices)
    rest=np.empty((n,3),np.float32)
    o.data.vertices.foreach_get('co',rest.ravel())
    x,y,z=rest.T
    def soften(d,r):
        w=np.clip(d/r,0,1)
        return w*w*(3-2*w)
    if side:
        depth=np.clip((height(y)-z-.026)/.116,0,1)
        edge=soften(np.minimum(y-Y0,Y1-y),.263)
        amount=depth**1.4*edge
        direction=np.where(x<0,1,-1)
        phase=7.4*y+depth*.81
    else:
        dx=np.min([np.abs(x-u) for u in RIBS],axis=0)
        dy=np.min([np.abs(y-v) for v in (*b.POST_Y,Y0,Y1,b.TUBE[1],b.BULB[1],b.HOOK_A[1])],axis=0)
        amount=soften(dx-.039,.279)*soften(dy-.098,.367)
        phase=4.5*x+1.81*y+.57*np.sin(4.9*y)
    o.shape_key_add(name='Fastened')
    keys=o.data.shape_keys
    keys.name=P+'CanvasGust'
    for i in range(3):
        key=o.shape_key_add(name=('Pressure','RippleA','RippleB')[i])
        key.slider_min=-1.
        k=amount*(1 if i==0 else np.cos(phase+i*pi*.5))
        if side:
            off=np.stack((k*direction*(.043 if i==0 else .006),k*.012,k*.011),axis=1)
        else:
            off=np.stack((k*.007,-k*.004,k*(.035 if i==0 else .011)),axis=1)
        key.data.foreach_set('co',(rest+off).astype(np.float32).ravel())
        for f in range(-3,126,4):
            gust=.97*exp(-((f-38)/11)**2)+.86*exp(-((f-97)/12)**2)
            key.value=gust if i==0 else cos(f*.207+i*pi*.5)*(.462+.514*gust)
            key.keyframe_insert(data_path='value',frame=f)
    keys.animation_data.action.name=P+'Billow'


def lip_clips(trough):
    # The old hem has been drawn back over a saddle. Two folded stays
    # support the V from its shoulders, leaving the centre completely clear.
    x,y,z=b.LEAK
    mat('BrightTin',(.482,.446,.371),.272,.77)
    mat('Solder',(.352,.358,.349),.265,.57)
    mat('Verdigris',(.079,.161,.112),.61,.36)
    craft.vary(M['BrightTin'],.012,.26,.17,47,31)
    craft.vary(M['Verdigris'],.02,.36,.19,25,23)
    def flashing(u,v):
        a=(2*u-1)*(.09+.026*v)
        d=.072+.253*v
        # low backing at the old hem and a shallow V under the lip
        return (x+a,y+d,z+.011+.053*v-.028*(1-v)**3+.016*abs(2*u-1)+.002*sin(23*u+v))
    grid('DrainApron','Verdigris',18,16,flashing)
    thick(emit('DrainApron'),.0022)
    for s in (-1,1):
        # side cleat extends forward from the top of the header board
        u=(s+1)*.5
        a=V(trough(u,.41)); c=V(trough(u,.964))
        p=V((x+.076*s,y+.075,z-.018))
        q=V((x+.106*s,y+.257,z-.014))
        beam('SpoutBail','Rust',p,q,.017,.018,.001)
        beam('SpoutBail','Dull',p,a,.012,.016,.001)
        beam('SpoutBail','Galvanised',q,c,.011,.011,.001)
        # Pendulous overlap folded over the old cord and riveted through.
        u=x+s*.081
        tube('Jacket','Solder',[(u,y+.085,z+.006),(u,y+.061,z+.013),(u,y+.047,z+.013),(u,y+.041,z+.008),(u,y+.044,z-.019),(u+.008*s,y+.053,z-.027)],.006,10)
        screw(u,y+.041,z-.009,.0043,False)
        # two reinforcing curls at the extreme end instead of a razor edge
        tube('Jacket','BrightTin',[trough(0 if s<0 else 1,t/24) for t in range(25)],.00277,8)
        tube('Jacket','Solder',[(u+s*.012,y+.061,z-.023),(u+s*.033,y+.031,z-.013),(u+s*.049,y+.027,z-.007)],.0027,7)
        box('Lap','Tin',(u+s*.051,y+.024,z-.003),(.033,.022,.029),.0015)
        screw(u+s*.051,y+.012,z-.003,.0054)
    tube('Jacket','BrightTin',[V(trough(t/16,0))+V((0,.0016,.0015)) for t in range(17)],.00144,7)
    # Tongue of wet metal under the spout, right to the last crease.
    for u in (.298,.357,.654):
        tube('Jacket','Waterline',[V(trough(u+.018*sin(t),t/15))+V((0,0,-.0013)) for t in range(1,16)],.00114,5)


# Counter and doors ----------------------------------------------------------
def slab(g,m,path,y,depth,bv=0):
    # Outline in XZ, front to back along Y.
    area=sum(x1*z2-z1*x2 for (x1,z1),(x2,z2) in zip(path,path[1:]+path[:1]))
    if area>0: path=path[::-1]
    add(g,m,[(x,w,z) for w in (y,y+depth) for x,z in path],shell(len(path)),bv)


def fastener(x,y,z,r=.005,m='Galvanised',slot=True):
    a=R.uniform(0,pi)
    rod('Pins',m,(x,y+.004,z),(x,y-.0016,z),r,10)
    if slot:
        box('Slots','Black',(x,y-.00175,z),(r*1.68,.00048,r*.26),0,(0,a,0))


def tile_loss(j,x,y,z,w,h,m):
    rr=random.Random(SEED+j*137)
    # Comb scars on old mortar beds. Chipped remains of the old tile trapped
    # by the aluminium channel at one end.
    for k in range(10):
        u=x-w+.007+.0096*k
        v=z-.05+rr.random()*.005
        tube('Cement','DryMix',[(u+.002*sin(l*.76)+.014*l/7,F-.0047+rr.uniform(-.00068,.00068),v+.0131*l) for l in range(8)],rr.uniform(.0023,.0041),5)
    for i in range(17):
        u=x+rr.uniform(-.049,.049)
        v=z+rr.uniform(-.049,.049)
        r=rr.uniform(.0012,.006)
        slab('Crumble',rr.choice(['Grout','Grout','DryMix','Earthen']),[(u+r*cos(i*1.047),v+r*sin(i*1.047)*rr.uniform(.6,1.3)) for i in range(6)],F-.007,.004)
    t=-1 if j==19 else 1
    outline=[(0,0),(.091,0),(.078,.012),(.048,.018),(.035,.037),(.021,.041),(.018,.047),(0,.056)]
    slab('Shards','Earthen',[(x+t*(a-w),z+t*(h-u)) for a,u in outline],y+.001,.009,.00071)
    slab('Shards',m,[(x+t*(a*.91-w),z+t*(h-u*.91)) for a,u in outline],y,.003,.00054)
    path=[(0,0),(.037,0),(.028,.011),(.013,.016),(0,.037)]
    slab('Shards','Glaze2',[(x+t*(w-a),z+t*(u-h)) for a,u in path],y+.001,.011,.00083)


def burst(j,x,y,z,w,h):
    # Forked impact hairlines radiate from a small, dark exposed body.
    rr=random.Random(SEED+118+j)
    u=x+rr.uniform(-.036,.037)
    v=z+rr.uniform(-.031,.032)
    poly=[(u+rr.uniform(.003,.009)*cos(i*pi/6),v+rr.uniform(.003,.009)*sin(i*pi/6)) for i in range(12)]
    slab('Pock','Earthen',poly,y-.00058,.00111)
    for a in range(3):
        angle=a*2*pi/3+rr.random()
        p=[(u,y-.00019,v)]
        for k in range(rr.randint(7,19)):
            angle=a*2*pi/3+rr.uniform(-.23,1.14)
            l=rr.uniform(.0022,.0093)
            ax=p[-1][0]+l*sin(angle)
            az=p[-1][2]+l*cos(angle)
            if abs(ax-x)>w-.0027 or abs(az-z)>h-.003: break
            p.append((ax,y-.00021,az))
        if len(p)<2: continue
        tube('Crack','Grout' if a else 'Graphite',p,rr.uniform(.00051,.00118),4)
        if len(p)>4:
            tube('Rim','Limescale',[(x+.0012,y,z) for x,y,z in p[:4]],.00049,4)


def broth(a):
    rr=random.Random(SEED+49)
    # The heat end has amber grease, the condiment end diluted tea.
    for i,x in enumerate([-1.62,-1.27,-1.19,-1.14,-1.081,-.952,-.91,-.704,-.449,-.335,.039,.492,1.157,1.519]):
        h=rr.uniform(.977,1.01)
        l=rr.uniform(.088,.158) if i not in [2,3,4,5] else rr.uniform(.209,.273)
        r=rr.uniform(.0021,.0057)
        p=[]
        for k in range(23):
            v=k/22
            u=x+.0028*sin(i+v*5.67)+.0014*sin(i*4+v*13)+rr.uniform(-.0008,.0008)
            p.append((u,h-v*l,r*((1-v)**2*.61+rr.uniform(.43,.79))))
        a.streak(0,[(u,z,w*2.32) for u,z,w in p],.26)
        a.streak(0,p,.97)
        a.spot(0,p[-1][0],h-l,r*.89,r*1.64,.92)
        for j in range(11):
            k=rr.randint(0,22)
            u,z,w=p[k]
            a.spot(0,u+rr.gauss(0,.014),z+rr.gauss(0,.004),w*.44,w*.59,rr.uniform(.5,.89))
    # Thin, uneven tidemark at the bottom of the tiles.
    for i in range(144):
        x=rr.uniform(A+.019,B-.031)
        h=.263+.013*sin(x*8)+rr.uniform(-.013,.027)
        w=rr.uniform(.017,.077)
        a.spot(2,x,h,w,w*.72,rr.uniform(.37,.97),.16,.91)


def sign_wear(ink,borders,shadow):
    rr=random.Random(SEED+116)
    # Each board has its own repaint date and surviving paint thickness.
    for j in range(3):
        area=slice(j*640,j*640+640)
        ink[:,area]*=(.82,1.,.916)[j]
        borders[:,area]*=(.65,.979,.739)[j]
        for i in range([87,34,62][j]):
            x=rr.randint(3,626)+j*640
            y=rr.choice((rr.randint(0,71),rr.randint(433,510)))
            l=rr.randint(3,24)
            t=rr.randint(1,8)
            ink[y:y+t,x:x+l]*=.23
            borders[y:y+t,x:x+l]*=.18
            shadow[y:y+t,x:x+l]*=.37


def scuffed_rims(i,pt):
    rr=random.Random(SEED+79*i)
    for s in (-1,1):
        for vertical in (True,False):
            for k in range((12,5,9)[i]):
                a=rr.uniform(.014,.944)
                l=rr.uniform(.011,.062)
                d=rr.uniform(.003,.022)
                p=[]
                for u,v in [(0,.1),(.2,.8),(.6,.65),(.39,1.31),(1,.16),(.62,.05)]:
                    x=.5+s*(.491-v*d)
                    z=a+l*u
                    p.append(pt(x,z) if vertical else pt(z,x))
                slab('SignFlakes',rr.choice(['Teak','Worn','Pine','Earthen']),[(x,z) for x,y,z in p],p[0][1]-.00034,.00089)

def tile_run(a,c,n,high,side):
    dz=.108
    z=.902 if high else .318
    step=(c-a)/n
    box('Mortar','Grout',((a+c)*.5,F+.024,z),(c-a,.055,.118),.001)
    broken=R.sample(range(1,n-1),6 if n>7 else 1)
    recent=R.sample(range(n),5 if n>7 else 1)
    for j in range(n):
        x=a+step*(j+.5)+R.uniform(-.00078,.00078)
        y=F-.012+R.uniform(-.0011,.0011)
        tz=z+R.uniform(-.0024,.0024)
        w=(step-R.uniform(.0032,.0049))*.5
        h=(dz-R.uniform(0,.0018))*.5
        chipped=j in broken
        fresh=j in recent
        m='Glaze'+str(R.randint(4,7) if fresh else R.choice((0,0,1,0,2,2,3)))
        missing=not side and j==(10 if high else 19)
        if not side and j in ((6,13,21,27) if high else (4,17,25)):
            m='Glaze5' if j in (6,21,17) else 'Glaze4'
        if missing: tile_loss(j,x,y,tz,w,h,m)
        elif not side and j in ((3,8,14,16,24,29) if high else (1,9,22,27)):
            burst(j,x,y,tz,w,h)
        # Knocked-off corners expose bisque. A different bevel on split tiles.
        if chipped:
            s=R.choice((-1,1))
            t=R.choice((-1,1))
            r=R.uniform(.014,.041)
            f=R.uniform(.011,.032)
            p=[(-w,-h),(w,-h),(w,h-f),(w-r*.27,h-f*R.uniform(.5,1)),(w-r*.52,h-f*R.uniform(.33,.79)),(w-r*.74,h-f*R.uniform(.21,.61)),(w-r,h),(-w,h)]
            if not missing: slab('Broken',m,[(x+s*u,tz+t*v) for u,v in p],y,.012,.0011)
            if not missing: box('Bisque','Earthen',(x,y+.008,tz),(2*w-.002,.004,h*2-.002),.001)
            u,v=x+s*p[-3][0],tz+t*p[-3][1]
            for k in range(R.randint(3,11)):
                du,dv=s*R.uniform(-.009,.003),-t*R.uniform(.002,.0077)
                if not missing: rod('Crazing','Oxide',(u,y-.00013,v),(u+du,y-.0001,v+dv),.00074-j*.000006,4)
                if R.random()<.22:
                    off=R.uniform(-.008,.007)
                    if not missing: rod('Crazing','Oxide',(u,y-.00015,v),(u-s*.009,y-.00011,v+off),.00043,4)
                u,v=u+du,v+dv
        else:
            rot=R.uniform(-.019,.019)
            if not missing: box('Porcelain',m,(x,y+.006,tz),(2*w,.012,2*h),.0023,(0,rot,0))
        if R.random()<.34:
            fastener(x+step/2,F-.006,z+dz/2,.003,'Rust',False)


def hinge(x,y,z,s):
    m=R.choice(['Galvanised','Rust','Brass','Coal'])
    box('Butt',m,(x+.018*s,y,z),(.054,.006,.037),.00089)
    for i in range(3):
        rod('HingeKnuckle',m,(x,y-.005,z-.023+i*.016),(x,y-.005,z-.009+i*.016),.006,10)
    for dz in [-.009,.009]: fastener(x+.028*s,y-.004,z+dz,.0039,'Rust' if R.random()<.5 else 'Galvanised')


def handle(x,y,z,tilt,idx):
    m='Ivory' if idx in (3,5) else 'Brass' if idx%3==1 else 'Galvanised'
    r=R.uniform(.0058,.0078)
    def point(u,v): return (x+u,y-v,z+tilt*u)
    pts=[point(u,v) for u,v in [(-.066,0),(-.064,.018),(-.056,.026),(-.04,.028),(.04,.028),(.056,.026),(.064,.018),(.066,0)]]
    tube('Handles',m,pts,r,12)
    for s in [-1,1]:
        box('Straps','Coal' if idx%2 else 'Brass',point(s*.071,.002),(.041,.005,.027),.002,(0,-tilt,0))
        fastener(*point(s*.084,.005),.004)
    if idx in (2,6):
        rod('Grips','Teak',point(-.044,.0255),point(.044,.0255),.010,12)


def door(start,end,j,side):
    x=(start+end)/2
    w=end-start-.008
    height=.454
    z=.611+R.uniform(-.0017,.0017)
    m=R.choice(['Jade','Fluted','Jade','Teak']) if j!=6 else 'Red'
    vent=j==0
    box('Doors','Black' if vent else 'Teak',(x,F+.026,z),(w,.041,height),.002)
    for s in [-1,1]:
        box('Stiles',m,(x+s*(w-.036)/2,F+.003,z),(.036,.022,height),.0018)
        box('Stiles',m,(x,F+.003,z+s*(height-.046)*.5),(w-.071,.022,.046),.0018)
        fastener(x+s*(w-.035)/2,F-.008,z+.207)
        fastener(x+s*(w-.035)/2,F-.008,z-.207,.0042,'Rust')
    if vent:
        for i in range(LOUVERS):
            box('Louvers','Coal' if i!=3 else 'Galvanised',(x,F-.002,z-.16+.035*i),(w-.081,.009,.038),.0012,(.39+R.uniform(-.08,.065),R.uniform(-.008,.008),0))
    else:
        strips=max(3,round((w-.072)/.087))
        dx=(w-.072)/strips
        for i in range(strips):
            u=x+(i-(strips-1)*.5)*dx
            tint=R.choice((m,m,m,m,'Worn' if j==6 else 'Fluted'))
            box('Boards',tint,(u,F+.006,z),(dx-.002,.016,.365),.0019)
            if j!=6:
                for s in [-1,1]:
                    box('Reeds',m,(u+s*(dx*.5-.01),F-.002,z),(.007,.006,.36),.002)
            if R.random()>.48:
                fastener(u,F-.002,z-.162,.0034,'Rust')
    s=(-1)**(j+1)
    for h in (-.147,.141): hinge(x+s*(w*.5-.006),F-.011,z+h,-s)
    # Clearance to sign and stools. Visible pull on vent casing and right-hand doors.
    if side or j not in (1,2,3):
        handle(x-s*(w*.5-.13),F+.001,z+.20,[.01,.094,-.1,.07,-.1,.004,.07,.012][j],j)
    else:
        handle(x,F+.001,z-.201,.037 if j==2 else -.012,j)
    if j==6:
        box('Splice','Red',(x,F-.014,z-.023),(w+.018,.018,.116),.0027,(0,-.058,0))
        for u in (-w*.43,-.07,.17):
            for v in (-.036,.036):
                fastener(x+u,F-.023,z-.023+v+.058*u,.004,'Brass')


def kick(a,c):
    w=c-a
    x=(a+c)/2
    box('Kick','Pole',(x,F+.051,.198),(w,.064,.146),.0036)
    box('Kick','Coal',(x,F+.017,.164),(w+.005,.011,.078),.0018)
    box('Kick','Rust',(x,F+.005,.201),(w+.009,.024,.012),.002)
    box('Kick','Teak',(x,F+.002,.233),(w+.01,.035,.052),.0026)
    box('Kick','Galvanised',(x,F-.013,.261),(w+.012,.007,.012),.0013)
    for i in range(round(w/.121)+1):
        u=a+.011+(w-.022)*i/round(w/.121)
        fastener(u,F+.009,.179,.0056,'Rust' if R.random()<.6 else 'Galvanised')
        fastener(u,F-.0155,.23+R.uniform(-.003,.003),.0046,'Rust')
    for z in (.379,.843,.963):
        box('Beading','Galvanised' if z>.38 else 'Brass',(x,F-.003,z),(w+.017,.028,.0085),.00125)


def cabinet_face(side):
    # Build the end return in the same coordinates, then fold it around the corner.
    if side:
        a,c=B+.018,B+H-F-.033
        count=END_DOORS
    else:
        a,c=A+.035,B-.012
        count=FRONT_DOORS
    for high in (False,True):
        tile_run(a,c,END_TILES if side else TILES,high,side)
    kick(a,c)
    for j in range(count):
        door(mix(a,c,j/count),mix(a,c,(j+1)/count),j,side)
    if side:
        # Clockwise across front when looking straight down the lane
        for vs,fs,ms,sm in D.values():
            for i,(x,y,z) in enumerate(vs):
                vs[i]=(B-.033-(y-F),F+(x-B),z)


def cabinetry():
    global D
    old=D
    D=defaultdict(lambda:([],[],[],[]))
    cabinet_face(True)
    for g,bv in list(D): emit(g,bv)
    D=old
    cabinet_face(False)
    for x in (A+.021,B-.014):
        box('Corner','Galvanised',(x,F+.004,.608),(.042,.048,.724),.004)
        for k in range(6): fastener(x,F-.021,.292+.128*k,.005,'Rust')
    for x in (A+.087,-.315,B-.091):
        for y in (F+.086,H-.086):
            box('Feet','Pole',(x,y,b.WALK_Z+.047),(.113,.119,.094),.004)
            box('Feet','Rust',(x,y,b.WALK_Z+.013),(.126,.125,.026),.003)
    # Rolled edge return below the working sheet
    rod('Roll','Galvanised',(A+.012,F+.001,T-.041),(B-.012,F+.001,T-.041),.0035,12)
    for j in range(30):
        fastener(mix(A+.029,B-.029,j/29),F,T-.033,.00365,'Galvanised',False)


def details():
    cabinetry()
    signs()
    posts()
    wiring()
    rack_details()
    menus()
    kick_repair()
    ironwork()
    counter_wet()
# All sign painting is drawn here, including pressure and brush grain.
# Stroke coordinates run left-to-right and top-to-bottom in 100 units.
GLYPHS={
'\u4e91':[
 [(19,16,7),(27,18,10),(57,14,8),(75,10,13),(80,14,6)],
 [(5,42,6),(11,44,12),(49,39,9),(83,34,12),(94,37,9)],
 [(44,42,12),(40,52,14),(29,68,9),(17,79,13),(17,84,13),(34,80,10),(58,76,7),(74,73,4)],
 [(57,55,3),(69,63,9),(82,78,14),(83,87,9),(81,91,5)]],
'\u541e':[
 [(74,6,8),(62,10,12),(43,13,7),(17,16,3)],
 [(6,34,5),(13,36,10),(56,31,8),(85,28,10),(94,31,6)],
 [(47,16,11),(45,28,11),(39,39,10),(31,48,9),(18,57,6),(3,64,1.8)],
 [(54,32,6),(62,40,8),(78,51,11),(87,54,12),(97,54,3)],
 [(25,60,9),(27,65,12),(30,93,9)],
 [(28,62,6),(54,60,8),(70,57,10),(75,60,12),(70,89,11)],
 [(30,86,9),(50,84,8),(71,83,10)]],
'\u9762':[
 [(7,15,6),(16,17,11),(46,13,8),(83,9,11),(94,13,6)],
 [(48,16,11),(44,23,10),(34,33,4)],
 [(12,34,9),(16,41,12),(18,87,10),(16,95,5)],
 [(17,36,7),(48,33,7),(80,30,10),(85,33,11),(83,86,12),(80,93,7)],
 [(36,36,8),(38,46,9),(38,85,8)],
 [(62,34,8),(61,61,8),(60,84,9)],
 [(38,52,6),(60,50,7)],[(37,68,6),(60,65,7)],
 [(18,88,9),(51,85,8),(82,84,10)]],
'\u89d2':[[(30,6),(22,25),(6,40)],[(23,20),(60,15),(47,36)],[(24,34),(23,69),(18,83),(8,95)],[(24,38),(77,32),(79,89),(75,94),(63,87)],[(24,55),(76,51)],[(23,73),(76,70)],[(49,37),(49,91)]],
'\u5206':[[(32,10),(17,35),(6,45)],[(56,9),(77,31),(94,39)],[(20,49),(75,44),(71,80),(66,92),(52,86)],[(42,50),(38,69),(30,82),(12,93)]],
'\u4e00':[[(8,53,6),(15,55,10),(72,48,9),(89,49,11)]],
'\u4e8c':[[(22,29),(79,22)],[(7,76),(91,69)]],
'\u4e09':[[(17,20),(82,14)],[(25,50),(75,44)],[(6,82),(91,77)]],
'\u56db':[[(12,20),(15,89)],[(13,23),(87,18),(85,86)],[(40,23),(37,51),(30,61),(19,69)],[(60,21),(59,55),(66,62),(84,58)],[(14,82),(86,78)]],
'\u4e94':[[(14,17),(84,13)],[(49,16),(32,82)],[(22,47),(73,43),(70,82)],[(6,86),(96,81)]],
'\u516d':[[(43,7),(57,22)],[(6,40),(94,34)],[(37,54),(28,73),(9,90)],[(63,53),(79,69),(89,88)]],
'\u516b':[[(34,29),(27,60),(6,85)],[(56,12),(65,43),(79,67),(95,79)]],
'\u5341':[[(8,45),(92,39)],[(48,7),(49,93)]],
'\u5927':[[(10,41),(88,32)],[(49,6),(47,42),(42,61),(30,77),(8,91)],[(50,41),(66,67),(89,89)]],
'\u5c0f':[[(48,6),(49,90),(36,81)],[(22,37),(16,59),(7,68)],[(68,31),(81,47),(90,62)]],
'\u751f':[[(30,11),(22,31),(10,44)],[(26,30),(80,24)],[(48,5),(49,86)],[(23,56),(78,51)],[(7,88),(91,81)]],
'\u725b':[[(31,7),(23,28),(10,43)],[(26,27),(78,23)],[(6,58),(92,52)],[(49,5),(50,94)]],
'\u8089':[[(12,26),(13,94)],[(12,27),(86,21),(87,90),(74,83)],[(47,6),(44,31),(37,42),(22,51)],[(47,29),(69,45)],[(49,48),(40,65),(23,78)],[(45,58),(69,75)]],
'\u767d':[[(42,7),(30,26)],[(18,23),(21,94)],[(21,27),(79,21),(80,92)],[(22,57),(78,51)],[(20,86),(80,82)]],
'\u6c34':[[(8,40),(33,35),(27,57),(8,78)],[(48,6),(49,87),(45,93),(30,84)],[(82,19),(58,41)],[(50,27),(60,52),(77,72),(94,81)]],
'\u6c64':[[(11,9),(23,18)],[(6,35),(19,44)],[(8,87),(26,58)],[(34,17),(75,10),(35,43),(89,37),(84,72),(77,89),(63,84)],[(52,43),(43,62),(30,72)],[(71,41),(61,68),(51,81),(36,91)]],
'\u53c9':[[(14,16),(81,11),(67,41),(53,59),(32,77),(7,91)],[(21,26),(37,52),(66,76),(93,88)],[(43,27),(55,39)]],
'\u8336':[[(8,20),(90,14)],[(31,6),(32,28)],[(66,4),(63,27)],[(50,26),(27,47),(6,57)],[(50,28),(69,41),(94,50)],[(22,60),(77,55)],[(49,45),(50,92),(42,86)],[(32,68),(12,85)],[(66,67),(85,80)]],
'\u51c9':[[(7,17),(19,29)],[(8,82),(27,48)],[(52,5),(62,15)],[(30,24),(91,19)],[(40,34),(41,58)],[(41,35),(80,31),(78,55)],[(42,55),(78,51)],[(60,56),(60,90),(51,84)],[(43,64),(29,81)],[(75,61),(91,78)]],
'\u7ca5':[[(7,16),(25,13),(23,37),(10,38),(7,56),(25,55),(22,88),(11,89)],[(69,14),(89,11),(87,34),(73,37),(70,53),(90,50),(88,83),(84,92),(73,87)],[(34,17),(42,29)],[(63,13),(55,27)],[(31,46),(63,40)],[(48,6),(49,93)],[(47,45),(39,67),(28,79)],[(49,48),(65,68)]],
'\u86cb':[[(8,12),(86,8),(77,20)],[(49,12),(49,41)],[(49,26),(70,23)],[(30,21),(20,38),(6,48)],[(24,31),(50,41),(92,40)],[(20,54),(21,72)],[(21,55),(79,51),(77,68)],[(21,71),(76,67)],[(49,45),(49,85)],[(10,90),(81,81)],[(72,74),(87,91)]],
'\u52a0':[[(7,33),(42,28),(38,82),(31,92),(21,83)],[(27,7),(22,48),(15,74),(4,91)],[(56,28),(57,83)],[(56,31),(88,27),(87,81)],[(57,76),(87,73)]],
'\u9c9c':[[(21,6),(15,21),(5,30)],[(15,17),(36,13),(24,34)],[(10,34),(12,69),(43,66),(43,31),(11,35)],[(11,52),(41,49)],[(27,33),(27,66)],[(6,88),(45,77)],[(55,9),(64,19)],[(86,5),(75,23)],[(51,29),(92,25)],[(56,47),(88,44)],[(50,66),(94,62)],[(72,28),(72,95)]],
'\u6cb3':[[(11,9),(23,18)],[(6,35),(19,44)],[(8,87),(26,58)],[(28,20),(94,13)],[(81,17),(82,88),(78,94),(63,86)],[(34,37),(36,71)],[(36,39),(63,35),(61,67)],[(36,65),(62,62)]],
'\u7c89':[[(7,15),(15,28)],[(39,11),(30,26)],[(4,43),(39,39)],[(23,6),(23,93)],[(22,44),(13,63),(4,74)],[(23,45),(37,58)],[(59,9),(53,27),(39,41)],[(72,7),(81,26),(96,35)],[(44,47),(86,42),(82,83),(77,91),(66,85)],[(61,47),(55,73),(38,91)]],
'\u7c73':[[(19,16),(33,31)],[(80,12),(62,31)],[(7,49),(92,43)],[(49,6),(50,95)],[(46,48),(26,69),(6,79)],[(52,47),(70,65),(93,77)]],
'\u81ea':[[(43,5),(34,22)],[(21,21),(22,94)],[(22,24),(77,18),(78,91)],[(23,46),(75,42)],[(22,67),(77,62)],[(22,88),(77,84)]],
'\u5236':[[(16,12),(6,34)],[(14,23),(54,18)],[(4,44),(59,39)],[(12,57),(12,84)],[(12,58),(51,53),(50,81),(42,76)],[(32,6),(32,93)],[(66,17),(66,68)],[(86,6),(87,89),(82,93),(69,86)]],
'\u5e73':[[(15,15),(84,11)],[(18,28),(31,46)],[(79,23),(63,43)],[(7,61),(95,55)],[(49,14),(49,94)]],
'\u5b89':[[(43,4),(53,14)],[(15,17),(9,37)],[(16,23),(89,16),(82,32)],[(43,28),(26,62),(53,69),(84,90)],[(71,43),(60,65),(41,82),(10,93)],[(4,51),(94,43)]],
'\u5143':[[(17,20),(81,14)],[(6,48),(93,40)],[(38,47),(32,71),(24,81),(7,92)],[(57,44),(55,80),(60,87),(85,85),(91,66)]]
}


class Brush:
    """Monochrome paint masks. No external typefaces or textures."""
    def __init__(self,w,h,seed):
        self.pix=np.zeros((h,w),np.float32)
        self.r=random.Random(seed)
        self.w,self.h=w,h
        self.aspect=(1.,1.)
    def stroke(self,path,alpha=1,rough=0):
        # Swept chiselled nib. Vary the footprint within each stroke.
        for (x,y,r),(u,v,t) in zip(path,path[1:]):
            ma=max(r,t)*1.55*max(self.aspect)
            a=max(0,int(min(x,u)-ma-2)); c=min(self.w,int(max(x,u)+ma+2))
            i=max(0,int(min(y,v)-ma-2)); j=min(self.h,int(max(y,v)+ma+2))
            if a>=c or i>=j: continue
            Y,X=np.mgrid[i:j,a:c].astype(np.float32)
            X-=x; Y-=y
            du=u-x; dv=v-y
            X/=self.aspect[0]; Y/=self.aspect[1]
            du/=self.aspect[0]; dv/=self.aspect[1]
            q=(X*du+Y*dv)/max(.001,du*du+dv*dv)
            q=np.clip(q,0,1)
            radius=r+q*(t-r)
            X-=q*du; Y-=q*dv
            d=np.sqrt((X+.23*Y)**2+Y*Y)
            if rough:
                d+=rough*(.5*np.sin(X*1.47+Y*3.18)+.68*np.sin(q*11.76+Y*.6)+.37*np.sin(q*53.11))
            tile=self.pix[i:j,a:c]
            np.maximum(tile,np.clip(radius-d+.53,0,1)*alpha,out=tile)
    def text(self,s,x,y,w,h,k=1,vert=False,rough=.36,alpha=1):
        self.aspect=(max(1,(w/h)**.87),max(1,(h/w)**.84))
        for j,ch in enumerate(s):
            if ch==' ': continue
            slant=self.r.uniform(-.045,.053)
            rise=self.r.uniform(-.025,.028)
            for stroke in GLYPHS[ch]:
                uv=[]
                for i,pt in enumerate(stroke):
                    u,v=pt[0]/100,pt[1]/100
                    u+=(.5-v)*slant+self.r.uniform(-.006,.006)
                    v+=(u-.5)*rise+self.r.uniform(-.006,.006)
                    rr=(pt[2] if len(pt)>2 else self.r.uniform(6.2,8.5))*.005*k*min(w,h)
                    uv.append((x+w*u,y+h*v,rr))
                self.stroke(uv,alpha,rough)
            if vert: y+=h*1.08
            else: x+=w*1.08
        self.aspect=(1.,1.)
    def rule(self,xy,r,opacity=1):
        self.stroke([(x,y,r) for x,y in xy],opacity)


def store_map(name,channels):
    h,w=channels[0].shape
    rgba=np.ones((h,w,4),np.float32)
    for i,channel in enumerate(channels): rgba[:,:,i]=channel[::-1,:]
    im=bpy.data.images.new(P+name,width=w,height=h,alpha=False,float_buffer=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(rgba.ravel())
    im.update()
    im.pack()
    return im


def sample_map(mat,im):
    nt=mat.node_tree
    tex=nt.nodes.new('ShaderNodeTexImage')
    tex.image=im
    tex.extension='EXTEND'
    sep=nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(tex.outputs[0],sep.inputs[0])
    return sep.outputs


def scuff(nt,lo,hi,scale,texture=None):
    noise=craft._noise(nt,scale,4,.2,coords=texture).outputs[0]
    return craft._math(nt,'DIVIDE',craft._math(nt,'SUBTRACT',noise,lo),hi-lo,True)


def lettering():
    w,h=1920,512
    lettering=Brush(w,h,SEED+3)
    borders=Brush(w,h,SEED+4)
    for j,ch in enumerate('\u4e91\u541e\u9762'):  # Wonton noodles
        u=j*640
        lettering.text(ch,u+104,40,430,437,1.15,rough=1.6)
        for s in (-1,1):
            for t in (-1,1):

                # Interlocking key border.
                pts=[(k,i) for k,i in [(0,227),(295,227),(295,160),(246,160),(246,203),(269,203),(269,179)]]
                borders.rule([(u+320+s*x,256+t*y) for x,y in pts],3.2)
                borders.rule([(u+320+s*294,256+t*166),(u+320+s*294,256)],2.7)
                borders.rule([(u+320+s*286,256+t*146),(u+320+s*286,256)],1.2)
                borders.rule([(u+320,256+t*217),(u+320+s*229,256+t*217)],1.4)
        for x in (u+62,u+578):
            borders.rule([(x-16,256),(x,231),(x+16,256),(x,281),(x-16,256)],3.7)
            borders.rule([(x,254),(x,258)],6)
    shadow=np.roll(lettering.pix,(10,7),(0,1))
    sign_wear(lettering.pix,borders.pix,shadow)
    im=store_map('ThreeBrushes',[lettering.pix,borders.pix,shadow])
    m=mat('Wonton',(.33,.038,.015),.39)
    nt=m.node_tree
    p=craft.principled(m)
    fill,edge,shade=sample_map(m,im)
    # sun bleached cinnabar, shadowed lettering, then stencil loss and exposed grain
    ground=craft._mix_color(nt,scuff(nt,.28,.71,7),(.215,.015,.012),(.562,.078,.032))
    ink=craft._mix_color(nt,shade,ground,(.074,.023,.016))
    ink=craft._mix_color(nt,edge,ink,(.84,.46,.117))
    ink=craft._mix_color(nt,fill,ink,(.84,.656,.324))
    bare=scuff(nt,.62,.714,45)
    ink=craft._mix_color(nt,bare,ink,ground)
    wear=scuff(nt,.649,.717,78)
    ink=craft._mix_color(nt,wear,ink,(.224,.116,.059))
    # Face wear includes the greasy run from the tile band above.
    s=Surface('Wonton')
    s.col=ink
    grease,cuts,_=map_wear(s)
    s.tint(s.mul(.74,grease),(.11,.037,.015))
    s.tint(s.mul(.66,cuts),(.404,.24,.083))
    s.scale(s.plus(.733,s.mul(s.noise((21,32,5),4),.479)))
    nt.links.new(s.col,p.inputs['Base Color'])
    nt.links.new(craft._math(nt,'ADD',.3,craft._math(nt,'MULTIPLY',scuff(nt,.35,.74,52),.42)),p.inputs['Roughness'])
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.0004
    bump.inputs['Strength'].default_value=.34
    nt.links.new(ink,bump.inputs['Height'])
    nt.links.new(bump.outputs[0],p.inputs['Normal'])


def art(g,m,n,k,point,uv):
    # Front-facing grid, v increases downwards
    grid(g,m,n,k,point,True)
    o=emit(g)
    uvmap=o.data.uv_layers.new(name='Brush')
    coords=[uv((i%(n+1))/n,(i//(n+1))/k) for i in range((n+1)*(k+1))]
    for lp in o.data.loops: uvmap.data[lp.index].uv=coords[lp.vertex_index]
    return o


def signs():
    lettering()
    a,c=A+.035,B-.012
    for i in range(3):
        x=mix(a,c,(i+1.5)/8)
        y=F-.025
        z=.641+R.uniform(-.003,.004)
        w=(c-a)/8-.035
        h=.362
        angle=(.032,-.046,.024)[i]
        z+=(.002,-.006,.004)[i]
        box('Tablets','Lacquer',(x,y+.009,z),(w,.018,h),.0035,(0,angle,0))
        def pt(u,v):
            return (x+(u-.5)*w*cos(angle)+(.5-v)*h*sin(angle),y-.00035,z+(.5-v)*h*cos(angle)-(u-.5)*w*sin(angle))
        art('ShopName','Wonton',1,1,lambda u,v:pt(.007+.986*u,.009+.982*v),lambda u,v:((i+u)/3,1-v))
        scuffed_rims(i,pt)
        for u in (.04,.96):
            for v in (.047,.95):
                k,l,j=pt(u,v)
                rod('Rosettes','Coal',(k,l+.003,j),(k,l-.0017,j),.009,14)
                fastener(k,l-.0023,j,.0058,'Brass' if i!=1 else 'Galvanised')


# Post joints, rack and wiring -----------------------------------------------
def lashing(x,y,z,n=6,r=None,m='Flax',tail=.09):
    r=r or b.POST_R
    t=R.uniform(.0029,.0048)
    theta=R.uniform(-.79,.43)
    slope=R.choice((-.13,.11,-.03,.06))
    def knot(a,h,dr=0):
        return (x+(r+t+dr)*sin(a+theta),y-(r+t+dr)*cos(a+theta),z+h+r*slope*sin(a))
    pts=[]
    for i in range(n*14+1):
        a=2*pi*i/14
        pts.append(knot(a,1.82*t*i/14+.001*sin(1.22*a),.001*sin(a*3.2)))
    tube('Bindings',m,pts,t,7)
    h=1.82*t*n
    tube('Bindings',m,[knot(0,h),knot(-.41,.54*h,.009),knot(.19,.09*h,.008),knot(.48,h*.41,.011),knot(.11,.76*h,.014),knot(-.16,h*.12,.012),knot(-.29,-tail*.4,.011),knot(.01,-tail,.018)],t,7)
    tube('Bindings',m,[knot(-.41,h*.11,.009),knot(.3,h*.65,.012),knot(1.1,h*.16,.007),knot(1.28,h*.11,.001)],t,6)
    for j in range(3):
        tube('Fibres',m,[knot(.01,-tail,.018),knot(.12*j,-tail-.014,.019),knot(.11*j,-tail-.02-R.random()*.017,.015+j*.005)],t*.28,4)


def posts():
    for i,x in enumerate(b.POST_X):
        s=1-2*i
        for j,y in enumerate(b.POST_Y):
            t=1-2*j
            z=height(y)
            # Substitute iron sleeves on the wetted ends and a split clamp above.
            a=b.WALK_Z
            rod('Ferrules','Coal',(x,y,a),(x,y,a+.209+.056*i),.048,20)
            rod('Ferrules','Rust',(x,y,a),(x,y,a+.016),.064,20)
            for k,h in enumerate([.033,.182+.05*i,.715+.122*i,z-a-.193]):
                rod('Ferrules','Galvanised' if k==1 else 'Rust',(x,y,a+h),(x,y,a+h+.022),.051,20)
                box('Tabs','Coal',(x+.016*s,y-.048,a+h+.011),(.046,.016,.022),.001)
                fastener(x+.024*s,y-.056,a+h+.011,.007,'Brass')
            if not i and not j:
                beam('Bracing','Teak',(x,y,z-.135),(x+.38,y,z-.073),.042,.035,.0023)
            else:
                beam('Bracing','Teak',(x,y,z-.47),(x+.40*s,y,z-.106),.042,.052,.0023)
            beam('Bracing','Pole',(x,y,z-.55),(x,y+.54*t,height(y+.54*t)-.051),.042,.052,.0023)
            path=[(x-.039*s,z-.32),(x+.193*s,z-.062),(x-.039*s,z-.062)]
            if not i and not j: path=[(x-.039,z-.241),(x+.051,z-.135),(x+.19,z-.108),(x+.19,z-.061),(x-.039,z-.061)]
            slab('Gussets','Rust',path,y-.05,.007,.0019)
            for u,v in [(0,.127),(0,.221),(.11,.1)]:
                fastener(x+u*s,y-.05,z-v,.009,'Galvanised')
            # Repairs around split poles
            lashing(x,y,z-.554,6)
            lashing(x,y,z-.337,4,m='Insulation',tail=.035)
            lashing(x,y,1.14+.33*j+.09*i,4,m='Flax',tail=.047)
            lashing(x,y,.41+.12*j+.12*i,5,m='DarkTape',tail=.035)
            if j==0:
                lashing(x,y,1.973-.1*i,6,m='Flax',tail=.074)
                lashing(x,y,2.012-.098*i,4,m='Red',tail=.032)
            # a hook left behind, and square headed roofing nails slowly levered out
            for k in range(BENT_NAILS_PER_POST):
                a=R.uniform(-1.17,1.14)
                h=R.uniform(.52,2.32)
                p=V((x+.04*sin(a),y-.04*cos(a),h))
                u=V((sin(a),-cos(a),0))
                q=p+u*R.uniform(.022,.036)
                end=q+V((.007*s,-.005,.018*R.choice([-1,1])))
                rod('Bent','Rust',p,q,.0021,7)
                rod('Bent','Rust',q,end,.0021,7)
                rod('Bent','Galvanised',end,end+(end-q)*.19,.0045,8)
    # Separate outriggers from the leaky channel.
    for x in (-1.37,-.38,b.BULB[0],1.59):
        y=b.POST_Y[0]
        beam('Spurs','Teak',(x,y,height(y)-.091),(x,Y0+.031,Z0-.024),.029,.032)
        for v in (-.019,.018):
            tube('Seizing','Flax',[(x+v,y-.056,height(y)-.037),(x+v,y-.046,height(y)-.119),(x+v,y+.042,height(y)-.13),(x+v,y+.041,height(y)-.025)],.004)


def rack_details():
    for j,x in enumerate((b.RACK_X[0]-.022,b.RACK_X[1]+.022)):
        s=1-2*j
        for y in [b.RACK_Y[0]+.025,b.RACK_Y[1]-.025]:
            rod('RackFoot','Coal',(x,y,b.WALK_Z),(x,y,b.WALK_Z+.052),.034)
        for h in b.SHELF_Z:
            z=h-b.PLANK
            box('Cleats','Teak',(x+.013*s,sum(b.RACK_Y)*.5,z-.018),(.069,b.RACK_Y[1]-b.RACK_Y[0],.038),.002)
            beam('Cleats','Pine',(x,b.RACK_Y[0]+.022,z-.187),(x,b.RACK_Y[0]+.245,z-.032),.033,.033)
            for u in [x,x+.065*s]:
                fastener(u,b.RACK_Y[0]-.003,h-.019,.005)
            # hardwood edge and corner plates just below the stock
            box('Corners','Brass' if h>1 else 'Coal',(x+.05*s,b.RACK_Y[0]-.004,h-.024),(.119,.009,.019),.001)
            for u in [x,x+.096*s]: fastener(u,b.RACK_Y[0]-.009,h-.023,.004)
        beam('Cleats','Galvanised',(x,b.RACK_Y[0]+.021,2.047),(b.POST_X[j],-.44,2.35),.021,.023)
    for i,h in enumerate(b.SHELF_Z):
        x=sum(b.RACK_X)*.5
        box('Nosings','Teak' if i%3 else 'Jade',(x,b.RACK_Y[0],h-.019),(b.RACK_X[1]-b.RACK_X[0],.009,.029),.0019)
        for j in range(14):
            fastener(mix(*b.RACK_X,(j+.51)/14),b.RACK_Y[0]-.0048,h-.02+R.uniform(-.003,.003),.0034,'Rust')
    x,y,z=b.HOOK_A
    # Suspend the cooking bar and the two eyelets of the fluorescent.
    for j,y in enumerate((y,b.TUBE[1])):
        beam('Hangers','Teak',(-2.26,y,height(y)-.076),(-.305,y,height(y)-.076),.04,.058)
    for x,y,z in (b.HOOK_A,b.HOOK_B):
        for h in (z+.023,z+.035,height(y)-.135):
            rod('Hangers','Rust',(x,y,h),(x,y,h+.008),.013,12)
        rod('Hangers','Brass',(x-.012,y,z),(x+.012,y,z),.016,16)
        lashing(x,y,height(y)-.21,5,.007,m='Flax',tail=.045)
    x,y,z=b.TUBE
    for s in (-1,1):
        u=x+s*(b.TUBE_LEN*.5+.011-.13)
        lashing(u,y,height(y)-.175,3,.005,m='Insulation',tail=.03)
        ring('Hangers','Galvanised',(u,y,z+.121),.018,.003,(0,-1,0),12)
        rod('Starter','Coal',(u,y-.054,z+.076),(u,y-.068,z+.076),.015)
        rod('Starter','Galvanised',(u,y-.062,z+.076),(u,y-.07,z+.076),.011)
        fastener(u+s*.135,y-.057,z+.079,.004)
        for j in range(6):
            box('Slots','Black',(u-s*(.058+.013*j),y-.057,z+.075),(.006,.002,.028),.00065)
    box('Mark','Black',(x-.03,y-.057,z+.077),(.133,.001,.028),.0004)
    for j in range(18):
        box('Mark','Ivory',(x-.084+.006*j,y-.058,z+.08),(.0035,.001,R.uniform(.004,.012)))


def sag(g,m,a,c,h,r,n=12):
    u=V(c)-V(a)
    pts=[V(a)+u*(i/n)-V((0,0,h*4*i*(n-i)/n**2)) for i in range(n+1)]
    tube(g,m,pts,r)


def switchbox(x,y,z,s,n):
    global outlet
    # Bakelite rotary breaker, slim porcelain multiples and a patched feed.
    box('Switchboard','Teak',(x,y-.046,z),(.135,.031,n*.081+.058),.004)
    for j in (-1,1):
        fastener(x+.05*j,y-.061,z+j*(.04*n+.011),.0045)
    for i in range(n):
        h=z+(i-(n-1)/2)*.081
        u=x+R.uniform(-.008,.008)
        if i==0:
            rod('Bakelite','Black',(u,y-.058,h),(u,y-.082,h),.038,24)
            ring('Bakelite','Brass',(u,y-.081,h),.033,.003,(0,-1,0))
            rod('Bakelite','Insulation',(u,y-.08,h),(u,y-.093,h),.023,24)
            box('Bakelite','Black',(u,y-.092,h),(.014,.017,.045),.003,(0,s*.61,0))
            box('Bakelite','Ivory',(u+s*.007,y-.101,h+.012),(.004,.001,.008),.00045,(0,s*.61,0))
            for j in range(5):
                a=pi*(j-2)/6
                box('Bakelite','Ivory',(u+.027*sin(a),y-.083,h+.027*cos(a)),(.002,.001,.004),0,(0,a,0))
        else:
            box('Switches','Ivory',(u,y-.073,h),(.071,.031,.073),.006,(0,.026*s,0))
            if i==1:
                rockers.append((u,h,s))
                rod('Switches','Black',(u,y-.085,h),(u,y-.09,h),.023)
                box('Switches','Ivory',(u,y-.093,h),(.021,.019,.037),.002,(.31*s,0,0))
            else:
                outlet=u
                for j in (-1,1):
                    box('Switches','Black',(u+.011*j,y-.0888,h),(.004,.002,.012),.0005)
            for j in (-1,1): fastener(u+.027*j,y-.089,h,.003)


def wiring():
    for i,x in enumerate(b.POST_X):
        s=(-1)**i
        y=b.POST_Y[0]; z=height(y)
        sw=1.437 if i==0 else 1.084
        n=2+i
        switchbox(x,y,sw,s,n)
        # Pair of ceramic cleats and fabric flex, feeding in from the back.
        for j in (-1,1):
            g='KnobWire'
            m='Insulation' if j==-1 else 'Rubber'
            u=x+.021*j
            pt=(u,y-.057,sw+n*.04+.011)
            tube(g,m,[pt,(u-.012*s,y-.077,pt[2]+.037),(u,y-.058,pt[2]+.067),(u+.005,y-.06,sw*.4+z*.6),(u,y-.057,z-.18),(u,y-.063,z-.141),(u,y-.037,z-.103),(u,y+.041,z-.107),(u,y+.097,z-.074)],.004)
            a=(u,y+.097,z-.074)
            for k in range(1,CROSS_CLIPS+1):
                v=mix(y+.097,b.POST_Y[1],k/CROSS_CLIPS)
                q=(u,v,height(v)-.083)
                sag(g,m,a,q,.02+.015*R.random(),.004)
                a=q
            # splices covered with fraying black tape
            h=mix(sw+.14,z-.2,.49+.05*j)
            rod('Splices','Black',(u+.004,y-.06,h-.027),(u+.004,y-.06,h+.038),.0078)
            for k in range(5):
                ring('Splices','Insulation',(u+.004,y-.06,h-.021+.012*k),.0064,.0029,(.13,-.22,1),12)
        for k in range(POST_CLIPS):
            h=mix(sw+n*.04+.092,z-.194,k/(POST_CLIPS-1))
            box('PorcelainCleats','Ivory',(x,y-.052,h),(.071,.025,.019),.003,(0,R.uniform(-.066,.066),0))
            fastener(x,y-.065,h,.004)
        for k in range(1,CROSS_CLIPS+1):
            v=mix(y+.097,b.POST_Y[1],k/CROSS_CLIPS)
            box('PorcelainCleats','Ivory',(x,v,height(v)-.076),(.076,.024,.023),.003)
    x,y,z=b.BULB
    u=b.POST_X[1]
    sag('Cordage','Insulation',(u,y,height(y)-.074),(x,y,height(y)-.124),.078,.006)
    x,y,z=b.TUBE
    u=b.POST_X[0]
    sag('Cordage','Rubber',(u,y,height(y)-.085),(x-.417,y,z+.101),.162,.005)
    # Curled extra length of the back feed
    x,y=b.POST_X[0],b.POST_Y[1]
    tube('Cordage','Insulation',[(x+.092*sin(j*.24),y-.06-.01*j/25,2.51+.151*cos(j*.24)-.006*sin(j*.84)) for j in range(87)],.005)
    tube('Cordage','Insulation',[(x,y-.06,2.66),(x,y-.076,2.75),(x,y-.083,height(y)-.198),(x,y,height(y)-.083)],.005)
    lashing(x,y,2.633,4,.06,'DarkTape')
# The menus correspond to individual papers and folded price chits.


# Ticket artwork and animated paper ------------------------------------------
def stationery():
    w,h=1536,1536
    ink,red,ruling=[Brush(w,h,SEED+v) for v in (8,17,13)]
    block=w//4
    # House herbal tea and a wish for peace
    for i,(goods,cost) in enumerate(COUNTER_SLIPS+RACK_SLIPS+[('\u81ea\u5236','\u51c9\u8336'),('\u5e73\u5b89','')]):
        x=(i%4)*block
        y=(i//4)*block
        if i<6:
            # Broad writing on long papers. Prices brushed with red earth.
            if i%3!=2:
                red.rule([(x+28,y+12),(x+356,y+12),(x+356,y+372),(x+28,y+372),(x+28,y+12)],2.6,.8)
                red.rule([(x+43,y+16),(x+340,y+16),(x+340,y+368),(x+43,y+368),(x+43,y+16)],1,.8)
            if i in (1,4):
                for j in range(12):
                    ruling.rule([(x+5,y+12+30*j),(x+375,y+12+30*j)],1,.49)
            # render into a square then widen the brush horizontally
            ink.text(goods,x+62,y+21,256,67 if len(goods)==3 else 97,k=1.09,vert=True)
            red.rule([(x+66,y+244),(x+322,y+241)],1.5,.76)
            red.text(cost,x+85,y+253,218,51,k=1.15,vert=True)
        elif i<14:
            for j in range(2):
                ruling.rule([(x+15,y+17+j*347),(x+369,y+17+j*347)],4,.9)
            ink.text(goods,x+12,y+83,82,201,k=1.34)
            red.text(cost,x+203,y+88,80,192,k=1.31)
        elif i==14:
            for j in range(2):
                k=j*7
                red.rule([(x+20+k,y+14+k),(x+362-k,y+14+k),(x+362-k,y+369-k),(x+20+k,y+369-k),(x+20+k,y+14+k)],2.8-j)
            ink.text(goods,x+84,y+33,216,68,k=1.25,vert=True)
            red.text(cost,x+51,y+177,282,85,k=1.17,vert=True)
            red.rule([(x+55,y+174),(x+331,y+168)],1.85)
            # Faint square chop on the margin, with a tiny double-ruled border.
            for pad in (0,4):
                a=x+286+pad; c=x+350-pad
                u=y+79+pad*.33; v=y+101-pad*.33
                red.rule([(a,u),(c,u-.6),(c,v),(a,v+.6),(a,u)],1.21,.81)
            red.text('\u5e73',x+294,y+82,48,16,k=1.42,rough=.11,alpha=.87)  # Peace
            for k in range(14):
                ruling.rule([(x+43+k*19,y+179),(x+48+k*19,y+179)],.88,.48)
        else:
            ink.text(goods,x+27,y+30,332,156,k=1.41,vert=True)

    im=store_map('Prices',[ink.pix,red.pix,ruling.pix])
    for name,col in [('Paper',(.761,.686,.478)),('Petal',(.646,.303,.23)),('Maize',(.79,.545,.156)),('News',(.586,.636,.578)),('Lucky',(.553,.047,.022))]:
        m=mat(name,col,.66)
        p=craft.principled(m)
        nt=m.node_tree
        black,ruby,blue=sample_map(m,im)
        rest=nt.nodes.new('ShaderNodeTexCoord').outputs['UV']
        fibers=craft._mix_color(nt,scuff(nt,.37,.67,51,rest),col,tuple(c*.69 for c in col))
        fibers=craft._mix_color(nt,scuff(nt,.623,.706,18,rest),fibers,(.28,.142,.056))
        fibers=craft._mix_color(nt,blue,fibers,(.089,.149,.241))
        fibers=craft._mix_color(nt,black,fibers,(.029,.022,.019))
        fibers=craft._mix_color(nt,ruby,fibers,(.446,.031,.012))
        fibers=craft._mix_color(nt,scuff(nt,.652,.753,284,rest),fibers,(.336,.198,.082))
        freckle=craft._noise(nt,473,2,coords=rest).outputs[0]
        fibers=craft._mix_color(nt,craft._math(nt,'MULTIPLY',freckle,.14),fibers,(.258,.173,.096))
        nt.links.new(fibers,p.inputs['Base Color'])
        b=nt.nodes.new('ShaderNodeBump')
        b.inputs['Distance'].default_value=.00056
        b.inputs['Strength'].default_value=.31
        nt.links.new(freckle,b.inputs['Height'])
        nt.links.new(b.outputs[0],p.inputs['Normal'])


def note(i,name,x,y,z,w,h,angle=0,roll=0,tear=False,lift=.006,motion=0):
    # position specifies the centre of the top edge
    uaxis=V((cos(angle),sin(angle),0))
    vaxis=V((0,0,1))
    normal=V((sin(angle),-cos(angle),0))
    pos=V((x,y,z))
    phase=R.uniform(-pi,pi)
    left=R.choice([True,False])
    rr=R.uniform(.46,1.3)
    def corner(u,v):
        p=(1-u if left else u)
        lost=.095*ease((p-.793)*5.5)+.005*sin(phase+u*69)+.006*sin(phase+42*u)+.003*sin(15*u)
        if i==4:
            # Half the slip soaked off below the price rule.
            return u, v*(.645+.047*sin(u*4)+.029*sin(u*17)+.021*sin(u*53))
        if not tear: return u,v
        return u+(.057 if left else -.057)*ease((v-.88)*9.6)*ease((p-.72)*5.5),v-lost*rr*v**11
    def pt(u,v):
        u,v=corner(u,v)
        a=(u-.5)*w
        b=-v*h
        curl=.0022*(u-.5)**2+lift*(v**2)*(.57+.31*sin(4*u+phase)+.09*sin(v*13))+v*.0018*cos(phase+u*11)
        if i<6:
            # An old fold, varying roll and a soaked bottom curling toward the street.
            curl+=.0013*exp(-abs(v-.65)*88)+(.002+.003*u)*ease((v-.88)*8.6)
            b+=.0037*sin(6*u+phase)*v**9
        if i==14:
            # A central crease where the notice used to be folded in four.
            fold=exp(-abs(v-.497-.013*u)*97)+.46*exp(-abs(u-.481+.024*v)*54)
            curl+=.0051*fold+.0011*sin(28*u+v*13)*v+.00148*sin(34*v+phase+1.67*u)*v
            curl+=.013*ease((u-.73)*3.87)*ease((v-.825)*5.99)
            b+=.0051*v**7*sin(4.1*u+phase)
        return pos+uaxis*(a*cos(roll)-b*sin(roll))+vaxis*(a*sin(roll)+b*cos(roll))+normal*curl
    def uv(u,v):
        u,v=corner(u,v)
        return ((i%4+.008+.984*u)/4,1-(i//4+.008+.984*v)/4)
    nx,ny=(36,64) if i==14 else (16,12)
    o=thick(art('Chit',name,nx,ny,pt,uv),.00057)
    if motion:
        o.shape_key_add(name='Pinned')
        k=o.shape_key_add(name='Draft')
        keys=o.data.shape_keys
        keys.name=P+'Paper'
        k.slider_min=-1
        for j,v in enumerate(o.data.vertices):
            a=(j%(nx+1))/nx
            fraction=(j//(nx+1))/ny
            weight=ease((fraction-.092)/.92) if i<6 else fraction**2
            travel=motion*weight*(.69+.23*sin(a*4+phase))
            if i<6:
                # Reserve a millimetre for the cut edge at full draft.
                travel=min(travel,v.co.y-F+b.RELIEF-.001)
            k.data[j].co=v.co+normal*travel+V((.007*weight if i<6 else 0,0,.5*motion*fraction**3))
        for f in range(-2,125,3):
            k.value=.5+.34*sin(f*.241+phase)+.16*sin(f*.637+phase)
            if i<6:
                gust=exp(-((f-36-i)/10)**2)+exp(-((f-94-i)/11)**2)
                k.value=.31+.36*gust+.21*sin(f*(.261+i*.016)+phase)+.085*sin(f*.639+i)
            k.keyframe_insert(data_path='value',frame=f)
        keys.animation_data.action.name=P+'PaperCurl'
    for u in ([.5] if w<.115 else [.14,.86]):
        c=pt(u,.06 if h>.09 else .24)
        rod('Thumbtack','Brass',c-normal*.012,c+normal*.0027,.0039,10)
        ball('Thumbtack',R.choice(('Red','Black','Brass','Ivory')),c+normal*.0029,.0049,.0046,9)
    return o


def menus():
    stationery()
    # Narrow teak strips over the flutes keep the price papers out of the damp.
    for x,w in ((.139,.394),(.626,.34)):
        box('TicketRail','Worn',(x,F-.009,.744),(w,.011,.046),.002)
        for dx in (-.45,.45): fastener(x+dx*w,F-.014,.744,.004)
    for i,(x,w,z,h,roll) in enumerate([(-.012,.077,.763,.249,-.103),(.075,.073,.75,.291,-.045),(.186,.078,.766,.223,-.116),(.288,.078,.754,.286,.073),(.546,.096,.765,.247,.137),(.697,.095,.75,.242,-.105)]):
        note(i,['Maize','Paper','Petal','Paper','News','Paper'][i],x,F-.015,z,w,h,0,roll,True,.0037,(.013,.012,.014,.013,.016,.012)[i])
    for i,(x,k) in enumerate([(-1.72,3),(-1.37,4),(-.49,4),(-.195,3),(.31,3),(.575,4),(1.35,4),(1.52,3)]):
        note(i+6,'News' if i%3==2 else 'Paper',x,b.RACK_Y[0]-.008,b.SHELF_Z[k]-.003,R.uniform(.127,.176),R.uniform(.038,.065),0,R.uniform(-.086,.074),i%3==1,.005,.015 if i in (4,5,6) else 0)
    x,y=b.POST_X[1],b.POST_Y[0]
    box('TeaNotice','Teak',(x+.027,y-.076,1.569),(.154,.018,.481),.004,(0,0,.266))
    note(14,'Maize',x+.03,y-.088,1.779,.133,.433,.266,-.017,True,.015,.029)
    # A worn tie and remnants of old brass drawing pins in the backing.
    for i in (-1,1):
        for j in (-1,1):
            p=V((x+.027+.059*i,y-.076+.016*i,1.569+j*.231))
            axis=V((sin(.266),-cos(.266),0))
            rod('TeaPin','Brass',p,p+axis*.013,.0049,12)
            rod('TeaPin','Rust',p+axis*.012,p+axis*.014,.0022,8)
            for k in (1,2):
                c=p+V((.008*k*-i,.002*k*-i,-.002*k))
                rod('TeaPin','Black',c+axis*.0085,c+axis*.01,.0019,8)
    x=b.POST_X[0]
    note(15,'Lucky',x,y-.049,1.228,.082,.179,0,.027,True,.007,.014)


class Surface:
    """Compact node tools. 'Loom' stores rest-space positions on the moving cloth.
    'Half' and 'Offset' store board dimensions for local edge wear before bevelling.
    """
    def __init__(self,name,cloth=False):
        self.m=M[name]
        self.p=craft.principled(self.m)
        self.nt=self.m.node_tree
        self.link=self.nt.links.new
        self.xyz=self.attr('Loom') if cloth else self.nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
        self.col=craft._source(self.nt,self.p.inputs['Base Color'])
        self.rand=self.nt.nodes.new('ShaderNodeNewGeometry').outputs['Random Per Island']
    def attr(self,name):
        a=self.nt.nodes.new('ShaderNodeAttribute')
        a.attribute_name=P+name
        return a.outputs['Vector']
    def op(self,k,a,b=None,clamp=False):
        return craft._math(self.nt,k,a,b,clamp)
    def vec(self,k,a,b=None):
        node=self.nt.nodes.new('ShaderNodeVectorMath')
        node.operation=k
        self.link(a,node.inputs[0])
        if b is not None:
            if type(b)==tuple: node.inputs[1].default_value=b
            else: self.link(b,node.inputs[1])
        return node.outputs[0]
    def axis(self,v=None):
        n=self.nt.nodes.new('ShaderNodeSeparateXYZ')
        self.link(self.xyz if v is None else v,n.inputs[0])
        return n.outputs
    def mul(self,x,y): return self.op('MULTIPLY',x,y)
    def sub(self,x,y): return self.op('SUBTRACT',x,y)
    def plus(self,x,y): return self.op('ADD',x,y)
    def remap(self,x,a,c): return self.op('DIVIDE',self.sub(x,a),c-a,True)
    def noise(self,f,detail=3,seed=0):
        v=self.xyz
        if type(f)==tuple:
            v=self.vec('MULTIPLY',v,f)
            f=1
        return craft._noise(self.nt,f,detail,seed,coords=v).outputs['Fac']
    def tint(self,mask,col):
        self.col=craft._mix_color(self.nt,mask,self.col,col)
    def scale(self,mask):
        n=self.nt.nodes.new('ShaderNodeVectorMath')
        n.operation='SCALE'
        self.link(self.col,n.inputs[0])
        self.link(mask,n.inputs['Scale'])
        self.col=n.outputs[0]
    def done(self,rough,ht=None,depth=.00085,strength=.48):
        self.link(self.col,self.p.inputs['Base Color'])
        self.link(rough,self.p.inputs['Roughness'])
        if ht is not None:
            bump=self.nt.nodes.new('ShaderNodeBump')
            bump.inputs['Distance'].default_value=depth
            bump.inputs['Strength'].default_value=strength
            self.link(ht,bump.inputs['Height'])
            self.link(bump.outputs[0],self.p.inputs['Normal'])
    def edge(self,width):
        # Second-smallest distance to a board face.
        half=self.attr('Half')
        xyz=self.vec('SUBTRACT',half,self.vec('ABSOLUTE',self.attr('Offset')))
        x,y,z=self.axis(xyz)
        u=self.op('MINIMUM',x,y)
        a=self.op('MAXIMUM',u,self.op('MINIMUM',self.op('MAXIMUM',x,y),z))
        valid=self.op('GREATER_THAN',self.axis(half)[0],.0001)
        return self.mul(valid,self.remap(a,width,0))


def timber(name):
    s=Surface(name)
    painted=name in ('Jade','Fluted','Red','Lacquer','LampGreen')
    grain=s.noise((134,181,10),3.6)
    cut=s.noise((402,365,28),1.8)
    field=s.noise((26,31,6),4)
    dirt=s.noise(5,4,2)
    s.scale(s.plus(.33,s.plus(s.mul(grain,.82),s.mul(field,.53))))
    s.scale(s.plus(.816,s.mul(.36,s.rand)))
    s.tint(s.mul(s.remap(cut,.57,.68),.26 if painted else .49),(.053,.028,.017))
    wear=s.plus(s.mul(field,.64),s.mul(s.noise(94),.36))
    chip=s.remap(s.plus(wear,s.mul(s.edge(.009),.16)),.643,.723)
    if name=='Pole':
        s.tint(s.remap(field,.584,.69),(.34,.173,.071))
    s.tint(chip,(.44,.232,.093) if painted else (.274,.153,.072))
    stain=s.mul(s.remap(dirt,.513,.71),.61)
    s.tint(stain,(.039,.027,.014))
    low=s.remap(s.axis()[2],.59,.125)
    s.tint(s.mul(.51,low),(.036,.028,.024))
    s.tint(s.mul(s.remap(s.noise((69,63,2.9)),.592,.67),.43),(.031,.022,.016))
    rough=s.plus(.242 if painted else .31,s.mul(s.noise(25),.39))
    ht=s.sub(s.plus(grain,s.mul(.56,cut)),s.mul(.63,chip))
    if name in ('Jade','Red','Teak','Fluted','Pole'):
        oil,cut,mud=map_wear(s)
        s.tint(s.mul(oil,.69),(.043,.018,.011))
        s.tint(s.mul(cut,.87),(.469,.281,.123))
        if name=='Red':
            band=s.mul(s.remap(s.axis()[2],.49,.54),s.remap(field,.67,.434))
            s.tint(s.mul(s.mul(mud,band),s.remap(cut,.649,.398)),(.03,.018,.011))
        else: s.tint(s.mul(mud,.69),(.196,.139,.076))
        rough=s.sub(rough,s.mul(.21,oil))
    s.done(rough,ht,.0014 if not painted else .0012)


def tiles(name):
    s=Surface(name)
    a=s.noise(17)
    b=s.noise(111,3)
    grime=s.plus(s.mul(.61,a),s.mul(.39,b))
    s.scale(s.plus(.85,s.mul(.225,s.rand)))
    s.tint(s.mul(.345,s.remap(a,.49,.697)),(.21,.146,.086))
    chips=s.remap(s.plus(grime,s.mul(s.edge(.013),.216)),.701,.779)
    s.tint(chips,(.245,.127,.063))
    z=s.axis()[2]
    oil=s.mul(s.remap(z,.825,.964),s.remap(s.noise((58,41,7)),.526,.681))
    s.tint(s.mul(.64,oil),(.179,.066,.018))
    mud=s.remap(s.plus(s.mul(grime,.65),s.mul(s.noise(5),.35)),.464,.641)
    s.tint(s.mul(s.mul(.88,mud),s.remap(z,.423,.259)),(.074,.059,.041))
    s.tint(s.remap(s.noise(340,2),.706,.774),(.244,.158,.093))
    rough=s.plus(.122,s.plus(s.mul(grime,.32),s.mul(chips,.5)))
    grease,_,spray=map_wear(s)
    s.tint(s.mul(grease,.925),(.149,.056,.018))
    s.tint(s.mul(spray,.918),(.096,.063,.034))
    s.scale(s.plus(.658,s.mul(.342,s.remap(z,.233,.435))))
    rough=s.sub(rough,s.mul(.16,grease))
    s.done(rough,s.sub(a,s.mul(chips,1.63)),.00081,.47)


def canvas(name):
    s=Surface(name,True)
    fld=s.noise(7,4)
    fuzz=s.noise(268,2.5)
    run=s.noise((56,33,7.9),4)
    speck=s.noise(125,3)
    s.scale(s.plus(.243,s.plus(s.mul(.74,fld),s.mul(.756,fuzz))))
    s.tint(s.mul(s.remap(fld,.5,.74),.39),(.108,.105,.056))
    s.tint(s.mul(s.remap(run,.54,.671),.69),(.026,.035,.018))
    s.tint(s.mul(s.remap(speck,.642,.72),.67),(.248,.222,.139))
    fray=s.remap(s.plus(s.mul(.68,speck),s.mul(.32,fld)),.608,.703)
    s.tint(s.mul(.61,fray),(.04,.037,.023))
    # Water saturates the binding, but leaves a few chalky fold lines.
    x,y,z=s.axis()
    bottom=s.remap(z,2.381,2.266)
    wet=s.op('MAXIMUM',bottom,s.remap(s.plus(fld,s.mul(.19,run)),.56,.715))
    rain=wet_twill(s)
    wet=s.op("MAXIMUM",wet,rain)
    s.scale(s.sub(1.09,s.mul(.43,wet)))
    s.p.inputs['Sheen Weight'].default_value=.083
    rough=s.sub(s.plus(.48,s.mul(fuzz,.39)),s.mul(.243,wet))
    s.done(rough,s.plus(fuzz,s.mul(.41,run)),.0021,.56)


def sheet_metal():
    s=Surface('Counter')
    s.p.inputs['Anisotropic'].default_value=.37
    scratches=s.noise((6,459,557),2)
    blot=s.noise(17,5)
    wipe=s.noise((1.4,61,14),2)
    s.scale(s.plus(.69,s.mul(blot,.51)))
    mask=s.remap(s.plus(s.mul(.52,blot),s.mul(.48,wipe)),.564,.684)
    s.tint(s.mul(mask,.29),(.192,.109,.046))
    s.tint(s.remap(scratches,.672,.78),(.684,.717,.659))
    rough=s.plus(.12,s.plus(s.mul(.175,scratches),s.mul(.16,mask)))
    oils,cuts,_=map_wear(s,True)
    drips,scores,_=map_wear(s)
    face=s.remap(s.axis()[2],T-.003,T-.0003)
    scuffs=s.plus(s.mul(cuts,face),s.mul(scores,s.sub(1,face)))
    grime=s.plus(s.mul(oils,face),s.mul(drips,s.sub(1,face)))
    s.tint(s.mul(scuffs,.73),(.705,.656,.595))
    s.tint(s.mul(grime,.71),(.176,.084,.029))
    rough=s.plus(rough,s.plus(s.mul(.24,scuffs),s.mul(.27,grime)))
    s.done(rough,s.plus(s.mul(.238,scratches),s.mul(.83,blot)),.00037,.32)


def metal(name):
    s=Surface(name)
    a=s.noise(33,4)
    b=s.noise(124,3)
    pits=s.remap(s.plus(s.mul(a,.59),s.mul(.41,b)),.569,.662)
    s.tint(s.mul(pits,.82),(.134,.057,.026))
    s.tint(s.remap(b,.678,.73),(.413,.251,.123))
    s.tint(s.mul(.59,s.remap(a,.405,.253)),(.078,.065,.054))
    s.done(s.plus(.179,s.plus(s.mul(b,.322),s.mul(.339,pits))),s.sub(b,s.mul(pits,.4)),.00086)


def weather():
    for name in ('Jade','Red','Teak','Fluted','Pine','Pole','Lacquer','Worn'):
        timber(name)
    for i in range(8): tiles('Glaze'+str(i))
    for name in ('Binding','DarkTape','Duck','Canvas','Sail','Bottle','Fawn','Salt','Hemp'): canvas(name)
    for name in ('Galvanised','Coal','Rust','Brass'): metal(name)
    for name in ('DryMix','Grout'):
        s=Surface(name)
        n=s.noise(146,4)
        s.scale(s.plus(.218,s.mul(1.32,n)))
        s.tint(s.remap(n,.55,.678),(.122,.093,.059))
        s.done(s.plus(.49,s.mul(.31,n)),n,.0027,.67)
    sheet_metal()


def mesh_fields(me,g,vs):
    def attr(name,data):
        a=me.attributes.new(P+name,'FLOAT_VECTOR','POINT')
        a.data.foreach_set('vector',np.asarray(data,dtype=np.float32).ravel())
    if g in ('Rags','Scallops','Returns','Cord','Roof','RoofPatches','Mending','Selvage','Splices','Bindings','Fibre'):
        attr('Loom',vs)
    if g in ('Stiles','Reeds','Porcelain','Boards','Doors','Kick','Splice','Shelf','Rack','Bents','Ribs','TeaNotice','Switchboard','Louvers','Bracing','Tablets','TicketRail','Nosings','Cleats','Hangers','Spurs','Feet'):
        # Only batches of boxes. Opposite corners after rotation still define
        # an unrotated local edge frame by their three lengths.
        if len(vs)%8: return
        v=np.array(vs).reshape(-1,8,3)
        e=np.stack([v[:,j,:]-v[:,0,:] for j in (1,3,4)],axis=1)
        half=np.linalg.norm(e,axis=2)*.5
        signs=np.array([(i,j,k) for k in (-1,1) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))])
        attr('Half',np.repeat(half,8,axis=0))
        attr('Offset',half[:,None,:]*signs[None,:,:])


# Cabinet hardware and toe trim ----------------------------------------------
def patina():
    # Old plated hardware and copper undercladding.
    for m,col in [('Tin',(.24,.226,.181)),('Dull',(.131,.079,.044)),('Pin',(.365,.339,.267)),('Collar',(.247,.138,.069))]:
        mat(m,col,.38,.71)
        s=Surface(m)
        scale=s.noise(41,4)
        pox=s.noise(212,5)
        plies=s.noise((71,47,854),2)
        scratches=s.noise((5,19,1215),3)
        rust=s.remap(s.plus(s.mul(.57,scale),s.mul(.43,pox)),.523 if m!='Pin' else .606,.652)
        s.tint(s.mul(plies,.36),(.091,.076,.063))
        s.tint(rust,(.143,.044,.012))
        s.tint(s.remap(pox,.64,.734),(.319,.121,.032))
        s.tint(s.mul(.35,s.remap(scratches,.625,.7)),(.511,.468,.396))
        s.tint(s.remap(scale,.37,.235),(.063,.048,.036))
        s.link(s.sub(.84,s.mul(rust,.76)),s.p.inputs['Metallic'])
        rough=s.plus(.211,s.plus(s.mul(pox,.24),s.mul(.33,rust)))
        s.done(rough,s.sub(s.plus(pox,s.mul(plies,.41)),s.mul(rust,.57)),.00089,.61)
    mat('Waterline',(.159,.174,.172),.083,.43)
    mat('Sediment',(.196,.141,.088),.68)
    mat('Limescale',(.369,.311,.211),.63)


def screw(x,y,z,r,washer=True,metal='Pin'):
    """Domed slotted screw heads. Front runs down Y."""
    a=R.uniform(-pi,pi)
    if washer:
        turn('Washers','Collar',(x,y,z),[(r*.61,-r*.14),(r*1.56,-r*.14),(r*1.58,r*.16),(r*1.41,r*.29),(r*.68,r*.3)],16,(0,-1,0))
        y-=r*.22
    profile=[(.89*r,-.27*r),(r,0),(.931*r,.226*r),(.69*r,.381*r),(.39*r,.44*r),(.001*r,.46*r)]
    turn('Domed',metal,(x,y,z),profile,16,(0,-1,0))
    for u in (-1,1):
        tube('Driver','Graphite',[(x+u*r*h*cos(a),y-r*k,z+u*r*h*sin(a)) for h,k in ((0,.45),(.36,.44),(.67,.38),(.9,.23))],r*.113,5)


def toe_patch(x,y,z):
    # A short split batten over the rotten toe of the counter. The lower
    # roll follows the chipped silhouette, with broken fibres at the cuts.
    mat('Driftwood',(.349,.184,.067),.45)
    s=Surface('Driftwood')
    grain=s.noise((19,41,487),4)
    checks=s.noise((11,23,241),3)
    fine=s.noise(492,3)
    age=s.noise(40,3)
    s.scale(s.plus(.14,s.mul(1.52,grain)))
    s.tint(s.remap(checks,.544,.677),(.061,.035,.012))
    s.tint(s.remap(grain,.329,.202),(.531,.346,.121))
    mud=s.remap(s.plus(s.mul(fine,.41),s.mul(age,.59)),.482,.615)
    s.tint(mud,(.102,.136,.033))
    s.tint(s.remap(fine,.627,.703),(.363,.237,.127))
    s.done(s.plus(.153,s.mul(fine,.31)),s.plus(grain,s.mul(mud,.8)),.00165,.64)
    rr=random.Random(SEED+942)
    mat('Sap',(.446,.273,.129),.37)
    mat('Algae',(.096,.131,.039),.43)
    mat('Flare',(.398,.112,.032),.53)
    for m in ('Sap','Algae','Flare'):
        craft.vary(M[m],.018,.36,.22,92,41)
    def bottom(u):
        h=.1302+.001*sin(95*u)+.00046*sin(351*u)
        for a,w,r in [(-.097,.009,.009),(-.064,.004,.005),(-.039,.012,.0047),(-.025,.0025,.003),(.007,.009,.006),(.041,.0035,.004),(.064,.014,.007),(.092,.011,.008)]:
            h+=max(0,1-abs((u-a)/w))*r
        return h
    pts=[]
    profile=[(.013,.003),(.01,.0005),(.004,0),(.002,.00054),(.00059,.00197),(0,.004),(0,.051),(.0007,.054),(.0023,.055),(.012,.055),(.013,.054)]
    n=len(profile)
    for j in range(161):
        u=-.1+j*.00125
        for d,h in profile:
            pts.append((x+u,y+d,(bottom(u) if h<.02 else .132+.001*sin(44*u))+h))
    # Section runs under, up, and over, so the exposed side faces -Y.
    for j in range(160):
        for k in range(n):
            i=j*n+k
            l=j*n+(k+1)%n
            face=(i,i+n,l+n,l)
            matname='Sap' if k in (2,3,4) and sin(.116*j)+.55*sin(.67*j)>.33 else 'Driftwood'
            batch=D[('Patchplate',0)]
            if j==0 and k==0:
                base=len(batch[0])
                batch[0].extend(pts)
            batch[1].append(tuple(base+t for t in face))
            batch[2].append(matname)
            batch[3].append(True)
    for i in (0,160):
        batch[1].append(tuple(base+i*n+k for k in (range(n) if i else reversed(range(n)))))
        batch[2].append('Driftwood')
        batch[3].append(False)
    for i,(u,v,l) in enumerate([(-.097,.151,.051),(-.072,.137,.037),(-.025,.154,.093),(.019,.142,.079)]):
        path=[(x+u+l*j/14,y-.00018,v+.0013*sin(.49*j+i)+rr.uniform(-.00059,.00059)) for j in range(15)]
        tube('ToeCheck','Teak',path,.000619,5)
        tube('ToeCheck','Sap',[(a,b,c+.0012) for a,b,c in path[4:11]],.00026,5)
    # Oxidation descending from washers. The vacant hole holds no screw.
    for u,v in ((-.084,-.014),(-.013,-.013),(.026,-.007)):
        for j in range(14):
            a=u+rr.gauss(0,.00179)
            h=z+v+rr.uniform(-.011,.004)
            r=rr.uniform(.0005,.0022)
            path=[(x+a+r*cos(k*pi/4),h+r*1.78*sin(k*pi/4)) for k in range(8)]
            slab('RustRuns',rr.choice(['Flare','Dull','Oxide']),path,y-rr.uniform(.00018,.00054),.001)
    ring('LostScrew','Rust',(x+.026,y-.00058,z-.007),.00324,.0008,(0,-1,0),15)
    rod('LostScrew','Black',(x+.026,y,z-.007),(x+.026,y-.00083,z-.007),.00294)
    # Waterlogged residue of a leaf caught in the toe. Mud wicks into the fibres.
    for j in range(87):
        u=rr.uniform(-.092,.098)
        h=bottom(u)+rr.uniform(.002,.028)
        r=rr.uniform(.00036,.00141)
        path=[(x+u+r*rr.uniform(.51,1.26)*cos(k*pi/4),h+r*sin(k*pi/4)) for k in range(8)]
        slab('MudScale',rr.choice(['Algae','Teak','Sediment','Pine']),path,y-rr.uniform(.00026,.00079),.001)
    for j,u in enumerate((-.086,-.049,-.034,-.023,.005,.012,.044,.056,.072)):
        r=rr.uniform(.00137,.00296)
        h=bottom(u)-.00035
        if j==4:
            turn('Fall','Water',(0,0,0),[(.00006,-.004),(.0019,-.003),(.0027,-.001),(.0024,.001),(.00077,.004),(.00009,.005)],14)
            o=emit('Fall')
            for f in range(-25,122,49):
                for k,sc,d in ((0,.073,0),(28,.58,0),(43,1,0),(44,1.02,.002),(45,.74,h-.1238),(46,.0001,h-.121)):
                    o.location=(x+u,y+.002,h-d)
                    o.scale=(sc,sc,sc)
                    o.keyframe_insert(data_path='location',frame=f+k)
                    o.keyframe_insert(data_path='scale',frame=f+k)
            o.animation_data.action.name=P+'Shed'
        else:
            ball('Pendulous','Water',(x+u,y+.002,h),r,r*1.46,11)


def toe_debris():
    # A crushed crown cap has been swept up against the trim, cork side up.
    x=1.408
    y=F-.0115
    h=.12016
    n=126
    def cap(u,v):
        a=u*2*pi
        j=round(v*5)
        r=(.0001,.0118,.013,.0132,.0144,.0151)[j]
        r+=.0011*(.5+.5*cos(21*a))*max(0,(j-2)/3)
        r-=.0018*exp(-((u-.356)*17)**2)*v
        z=(.001,.001,.0016,.004,.006,.0071)[j]
        z+=r*(.13*cos(a)+.091*sin(a))*(.19+.81*ease((j-1)*.34))+.00051*sin(a*3)*v
        return x+r*cos(a),y+r*sin(a),h+z
    grid('CrownCap','Tin',n,5,cap,True)
    thick(emit('CrownCap'),.00027)
    tube('CapRim','Collar',[cap(j/n,1) for j in range(n+1)],.00041,5)
    rod('Cork','Pulp',(x,y,h),(x,y,h+.0026),.0119,32)
    ring('Cork','Oxide',(x,y,h+.00255),.0092,.00049,n=32)
    for m,col in [('Wilt',(.227,.126,.028)),('Sour',(.136,.182,.029))]:
        mat(m,col,.29)
        s=Surface(m)
        noise=s.noise(169,4)
        s.tint(s.remap(noise,.472,.62),(.071,.035,.009))
        s.tint(s.remap(s.noise(381),.544,.717),(.389,.301,.086))
        s.done(s.plus(.107,s.mul(noise,.321)),noise,.00058)
    for i,(u,l,m) in enumerate(((1.472,.043,'Wilt'),(1.322,.032,'Sour'))):
        def leaf(a,t):
            w=(2*a-1)*sin(pi*t)**.767*(1-.38*exp(-((t-.39-i*.2)/.053)**2)*a+.057*sin(t*56+a*22))
            return u+l*t,F-.007-.007*t+.012*w+(.02*t-.015 if i else .0),.12083+.006*t**4+.0035*abs(w)+.0021*sin(t*pi*2.77+i)*w
        grid('CaughtLeaf',m,8,22,leaf,True)
        tube('LeafVein','Pine',[leaf(.5,j/15) for j in range(16)],.0006,5)
        for j in range(5):
            for s in (0,1):
                v=.081+.149*j
                tube('LeafVein','Pine',[V(leaf(a,b))+V((0,0,.00018)) for a,b in [(.5,v),(.23+.54*s,v+.079),(.079+.836*s,v+.139)]],.00031,4)
        a=leaf(.5,0)
        tube('LeafVein','Teak',[a,(a[0]-.006,a[1]-.001,.123),(a[0]-.014,a[1]-.004,.125)],.00071,6)
        ball('Bead','Water',leaf(.531,.68),.0018,.00147,9)
    thick(emit('CaughtLeaf'),.00049)
    # Snipped copper wire tangled at the foot of the repair.
    tube('Copper','Collar',[(1.362+.00046*j+.005*sin(j*.42),F-.011-.00015*j+.005*cos(j*.42),.12248+.00156*sin(j*.36+.81)) for j in range(63)],.00092,7)
    rr=random.Random(SEED+18)
    for j in range(41):
        u=rr.uniform(1.29,1.56)
        v=F-rr.uniform(.001,.028)
        r=rr.uniform(.00058,.00245)
        turn('Gravel',rr.choice(('Graphite','Algae','Grout','Sediment')), (u,v,.12036), [(r*.87,-.00034),(r,.0004),(r*.41,r*.84),(.00001,r*.93)],6,smooth=False)


def kick_repair():
    patina()
    x,y,z=b.STOOL[0]+.161,F-.0025,b.WALK_Z+.038
    toe_patch(x,y,z)
    toe_debris()
    for j,(u,v,r) in enumerate([(-.084,-.014,.0043),(-.07,.02,.0045),(-.013,-.013,.0056),(.058,.012,.0049),(.081,-.015,.005)]):
        start={k:len(D[(k,0)][0]) for k in ('Domed','Driver','Washers')}
        screw(x+u,y,z+v,r,j!=1,'Pin' if j!=1 else 'Dull')
        if j==2:
            pivot=V((x+u,y,z+v))
            rot=Euler((.169,.0,-.044)).to_matrix()
            for k,first in start.items():
                vs=D[(k,0)][0]
                for i in range(first,len(vs)): vs[i]=pivot+rot@(V(vs[i])-pivot)
    # Dark flaking ridge where road spray has dried
    rr=random.Random(SEED+83)
    for j in range(54):
        u=rr.uniform(-.089,.091)
        v=rr.uniform(-.024,.024)
        r=rr.uniform(.0004,.002)
        path=[]
        for k in range(9):
            a=2*pi*k/9
            s=rr.uniform(.53,1.65)
            path.append((x+u+s*r*cos(a),z+v+r*s*sin(a)*.68))
        slab('Pitting',rr.choice(['Coal','Dull','Oxide','Sediment']),path,y-.00036,.00063)
    for j in range(19):
        u=rr.uniform(-.083,.06)
        v=rr.uniform(-.024,.024)
        l=rr.uniform(.006,.034)
        rod('Gouge',rr.choice(['Graphite','Pin','Dull']),(x+u,y-.00004,z+v),(x+u+l,y-.00013,z+v+rr.uniform(-.004,.004)),rr.uniform(.00013,.00046),5)
    for j in range(15):
        u=rr.uniform(-.093,.087)
        v=rr.uniform(-.022,.022)
        r=rr.uniform(.00076,.0021)
        ball('KickDew','Water',(x+u,y+.00021,z+v),r,r*rr.uniform(1.16,2.08),9)
    for j in range(80):
        u=rr.uniform(A+.024,B-.014)
        if x-.102<u<x+.10: continue
        a=rr.uniform(.129,.171)
        w=rr.uniform(.004,.057)
        v=rr.uniform(.00029,.0016)
        slab('KickScratch',rr.choice(['Dull','Oxide','Sediment','Tin']),[(u-w*.28,a),(u,a+v),(u+w*.51,a+v),(u+w*.83,a+rr.uniform(-.003,.003)),(u+.003,a-v)],F+.0111,.001)
    # Beaten toe trim, in two lengths.
    for a,c in ((A+.019,.345),(.358,B-.03)):
        l=(c-a)
        box('Shoe','Dull',((a+c)/2,F+.011,.132),(l,.004,.012),.0011)
        for i in range(round(l/.145)):
            u=mix(a,c,(i+.35)/round(l/.145))
            if not (x-.11<u<x+.11): fastener(u,F+.009,.132,.0035,'Pin')


def padlock(x,z):
    # Hand-forged hasp across the pair of doors under the ticket rail.
    y=F-.012
    box('Hasp','Dull',(x-.027,y,z),(.054,.007,.044),.002)
    box('Hasp','Tin',(x+.034,y,z),(.061,.008,.052),.002)
    for u in (-.041,.056):
        for v in (-.015,.014): screw(x+u,y-.004,z+v,.0041,False,'Dull')
    for j in range(3):
        rod('Hasp','Pin',(x-.023,y-.008,z-.023+j*.016),(x-.023,y-.008,z-.008+j*.016),.0058)
    slab('Clasp','Collar',[(x+u,z+v) for u,v in [(-.023,.014),(.037,.014),(.044,.007),(.044,-.007),(.035,-.014),(-.023,-.014)]],y-.011,.005,.0009)
    tube('Clasp','Coal',[(x+.013,y-.011,z),(x+.013,y-.016,z),(x+.019,y-.019,z),(x+.032,y-.016,z),(x+.034,y-.006,z)],.0028)
    # A scuffed brass padlock, rotated around its shackle in the narrow clearance.
    u,v,w=x+.027,F-.024,z-.055
    path=[(u-.017,v,w+.018)]+[(u+.017*cos(pi-j*pi/12),v,w+.041+.017*sin(pi-j*pi/12)) for j in range(13)]+[(u+.017,v,w+.018)]
    tube('Clasp','Pin',path,.0039,10)
    box('Padlock','Brass',(u,v,w),(.057,.016,.048),.004)
    for h in (-.018,.018):
        box('Barrel','Collar',(u,v,w+h),(.059,.017,.004),.001)
    rod('Barrel','Collar',(u,v-.007,w),(u,v-.010,w),.011,18)
    rod('Barrel','Black',(u,v-.009,w+.002),(u,v-.0103,w+.002),.0037,10)
    box('Keyhole','Black',(u,v-.0104,w-.003),(.003,.0005,.009))
    for j in (-1,1): fastener(u+j*.021,v-.008,w,.00245,'Pin',False)


def slide(x,z):
    # Salvaged sliding bolt on the patched door. The socket is packed out to
    # meet the bolt, the grip turned down to clear knees.
    y=F-.023
    box('SlidingBolt','Pole',(x+.032,y+.011,z),(.046,.025,.067),.002)
    box('SlidingBolt','Tin',(x+.032,y-.001,z),(.043,.004,.059),.001)
    box('SlidingBolt','Dull',(x-.077,y-.001,z),(.147,.004,.06),.0013)
    for u in (-.138,-.019,.031):
        for v in (-.022,.021): screw(x+u,y-.003,z+v,.0039,False)
    rod('SlidingBolt','Pin',(x-.143,y-.006,z),(x+.052,y-.006,z),.0048,12)
    for u in (-.129,-.031,.017):
        rod('SlidingBolt','Collar',(x+u,y-.005,z),(x+u+.023,y-.005,z),.0068,16)
    rod('SlidingBolt','Pin',(x-.091,y-.006,z),(x-.091,y-.007,z-.029),.0032)
    ball('SlidingBolt','Pull',(x-.091,y-.006,z-.033),.0056,.009,13)


def keys(x,z):
    # Spare keys on a short length of red cotton threaded through a nail.
    y=F-.019
    rod('Keyhook','Pin',(x,F+.008,z),(x,y-.004,z),.0032,10)
    rod('Keyhook','Collar',(x,y,z),(x,y-.006,z),.0067,12)
    ring('Keys','Brass',(x,y,z-.024),.021,.0023,(0,-1,0),22)
    tube('Keys','Red',[(x-.01,y-.002,z-.042),(x-.014,y-.003,z-.051),(x-.038,y-.005,z-.106),(x-.035,y-.008,z-.139)],.0026)
    for i in range(7):
        a=R.uniform(-1,1)
        tube('KeySilk','Red' if i%4 else 'Flax',[(x-.035,y-.008,z-.138),(x-.035+a*.004,y-.007,z-.148),(x-.031+a*.011,y-.006,z-R.uniform(.155,.182))],.00095,4)
    for i,a in enumerate((-.51,.29,-.21)):
        u=x+sin(a)*.023
        v=y-.0045*i
        w=z-.05+.003*i
        m=('Dull','Brass','Pin')[i]
        def p(t,h): return (u+cos(a)*t+sin(a)*h,w+sin(a)*t-cos(a)*h)
        ring('Keys',m,(u,v,w),.012,.0029,(0,1,0),16)
        k=R.uniform(.032,.064)
        poly=[(-.006,.011),(.006,.011),(.006,k-.011),(.012,k-.011),(.012,k),(.008,k),(.008,k-.006),(.005,k-.006),(.005,k),(-.006,k)]
        slab('Keys',m,[p(t,h) for t,h in poly],v-.0013,.0026,.00038)
        rod('Keycut','Graphite',(p(0,.015)[0],v-.00126,p(0,.015)[1]),(p(0,k-.003)[0],v-.00126,p(0,k-.003)[1]),.00074,4)


def ironwork():
    a,c=A+.035,B-.012
    step=(c-a)/FRONT_DOORS
    padlock(a+step*5,.682)
    slide(a+step*7,.601)
    keys(a+step*7+.113,.744)
    pivot=ob('SpareRing')
    pivot.location=(a+step*7+.113,F-.019,.744)
    for g,bv in (('Keys',0),('Keys',.00038),('Keycut',0),('KeySilk',0)):
        hanging_motion(emit(g,bv),pivot,.138,2.13)
    # Reinforcement plates on split cabinet corners
    for j,s,top in ((0,-1,1),(0,1,-1),(1,-1,-1),(3,-1,-1),(4,-1,-1),(5,1,-1),(6,1,-1),(7,1,1),(7,-1,-1)):
        u=a+step*(j+.5)+s*(step*.5-.016)
        w=.612+top*.206
        h=R.uniform(.044,.086)
        l=R.uniform(.061,.096)
        y=F-.013
        p=[(.009,.012),(.009,-h*.6),(-.012,-h),(-.019,-.029),(-l,-.013),(-l,.006)]
        slab('Fishplates',R.choice(['Galvanised','Tin','Dull','Brass']),[(u+s*x,w+top*z) for x,z in p],y,.005,.001)
        for x,z in [(-.002,-.004),(-l+.013,-.004),(-.004,-h*.6)]: screw(u+s*x,y,w+top*z,.0037,False,'Dull')
    # Copper capillary pipe and shutoff spindle recessed into the hot-side vent.
    u=a+.088
    y=F-.017
    for i in range(3):
        h=.462+.117*i
        box('Pipeclips','Tin',(u,y,h),(.051,.008,.023),.0019)
        for s in (-1,1): fastener(u+s*.019,y-.004,h,.0034)
    rod('Gas','Collar',(u,y-.004,.407),(u,y-.004,.791),.0065,12)
    for h in (.421,.572,.749):
        rod('Gas','Brass',(u,y-.004,h-.012),(u,y-.004,h+.012),.01,8)
    rod('Gas','Brass',(u,y,.572),(u,y-.013,.572),.013,12)
    ring('Gas','Red',(u,y-.013,.572),.031,.0044,(0,1,0),22)
    for i in range(4):
        t=i*.5*pi+.32
        rod('Gas','Red',(u,y-.013,.572),(u+.031*sin(t),y-.013,.572+.031*cos(t)),.00274,6)
    fastener(u,y-.013,.572,.0057,'Tin')
    # Gusseted corner posts on the chest and narrow soldered joins in the skin
    for x in (A+.017,B-.014):
        for z in (.365,.828):
            box('Clip','Tin',(x,F-.022,z),(.044,.006,.051),.0018)
            for s in (-1,1): screw(x,F-.026,z+.014*s,.004)
    for x in (-1.741,-.923,-.32,.814,1.72):
        tube('SoftSolder','Tin',[(x+R.uniform(-.001,.001),F-.001,T-.007-.004*i) for i in range(10)],.00147,7)


# Glass, lamp shade and pull chain -------------------------------------------
def glass_lighting():
    """Milk glass is thinner near the crown. Modulate the emission colour,
    leaving the strength sockets available for the lighting team."""
    s=Surface('Opal')
    geo=s.nt.nodes.new('ShaderNodeNewGeometry')
    facing=s.nt.nodes.new('ShaderNodeVectorMath')
    facing.operation='DOT_PRODUCT'
    s.link(geo.outputs['Normal'],facing.inputs[0])
    s.link(geo.outputs['Incoming'],facing.inputs[1])
    d=s.op('ABSOLUTE',facing.outputs['Value'])
    z=s.axis()[2]
    atten=s.remap(z,b.BULB[2]+.061,b.BULB[2]+.006)
    facing=s.op('POWER',d,1.42)
    a=craft._mix_color(s.nt,s.mul(facing,atten),(.52,.146,.047),(1,.632,.312))
    s.link(a,s.p.inputs['Emission Color'])
    s.p.inputs['Coat Weight'].default_value=.47
    s.p.inputs['Coat Roughness'].default_value=.118
    s.p.inputs['Base Color'].default_value=(.27,.147,.089,1)
    s=Surface('Fluorescent')
    x=s.axis()[0]
    dist=s.op('ABSOLUTE',s.sub(x,b.TUBE[0]))
    end=s.remap(s.plus(dist,s.mul(s.noise(86),.013)),b.TUBE_LEN*.5-.105,b.TUBE_LEN*.5-.035)
    s.link(craft._mix_color(s.nt,end,(.698,1,.902),(.042,.055,.031)),s.p.inputs['Emission Color'])
    s.p.inputs['Base Color'].default_value=(.29,.287,.26,1)
    s=Surface('LampGreen')
    s.col=craft._mix_color(s.nt,s.noise(22),(.046,.155,.079),(.139,.307,.206))
    chip=s.remap(s.plus(s.mul(.52,s.noise(49)),s.mul(.48,s.noise(127))),.598,.678)
    s.tint(chip,(.284,.135,.048))
    s.p.inputs['Coat Weight'].default_value=.246
    s.p.inputs['Coat Roughness'].default_value=.213
    s.done(s.plus(.196,s.mul(.49,chip)),s.sub(s.noise(212),chip),.00042)
    mat('Reflection',(.275,.236,.139),.324,.47)
    mat('Pull',(.198,.057,.022),.21,.16)


def pear_detail(pivot,top):
    x,y,z=b.BULB
    # Worn rolled rim. Old twist flex and three-piece strain relief.
    for r,h,m,w in ((.124,.069,'Ivory',.0019),(.117,.0711,'LampGreen',.0015),(.05,.113,'Brass',.002),(.024,.052,'Black',.0025),(.021,.049,'Galvanised',.002)):
        ring('Flex',m,(x,y,z+h),r,w,n=44 if r>.09 else 26)
    turn('Flex','Reflection',b.BULB,[(.018,.05),(.023,.05),(.026,.053),(.024,.061)],32)
    rr=random.Random(SEED+17)
    for j in range(12):
        a=rr.uniform(0,2*pi)
        l=rr.uniform(.013,.158)
        tube('Flex',rr.choice(('Rust','Galvanised','Coal')),[(x+.132*cos(a+k*l/4),y+.132*sin(a+k*l/4),z+.0629+.0009*sin(k*2.4)) for k in range(5)],.00355,6)
    for j in (0,1):
        tube('Flex','Insulation' if j==0 else 'Rubber',[(x+.0034*sin(pi*(j+i*.19)),y+.0034*cos(pi*(j+i*.19)),mix(z+.143,top,i/151)) for i in range(152)],.0031)
    rod('Flex','Insulation',(x,y,z+.142),(x,y,z+.178),.013,20)
    for j in range(5):
        ring('Flex','Brass' if j==0 else 'Black',(x,y,z+.15+.0057*j),.013,.0016,n=18)
    u,v=x+.089,y-.067
    # Ball chain passes through the edge of the reflector to an old wooden pull.
    ring('Flex','Brass',(u,v,z+.073),.008,.002,n=14)
    rod('Flex','Brass',(u,v,z+.066),(u,v,z+.088),.004)
    p=ob('Pullcord')
    p.parent=pivot
    p.location=V((u,v,z+.065))-pivot.location
    rod('Chain','Coal',(0,0,0),(0,0,-.157),.00098)
    for j in range(25):
        ball('Chain','Brass',(0,0,-j*.0062),.00234,.00235,7)
    turn('Chain','Pull',(0,0,-.156),[(.0001,-.042),(.007,-.042),(.01,-.039),(.011,-.034),(.01,-.024),(.006,-.009),(.006,-.002),(.004,.002),(.0001,.002)],14)
    for h in (-.19,-.163): ring('Chain','Brass',(0,0,h),.009 if h<-.18 else .006,.0012,n=16)
    emit('Chain').parent=p
    for f in range(-2,124,3):
        p.rotation_euler=(.034*sin(f*.213),.069*sin(.181*f+.72)+.044*sin(.253*f+.33),0)
        p.keyframe_insert(data_path='rotation_euler',frame=f)


def tube_detail():
    x,y,z=b.TUBE
    for s in (-1,1):
        u=x+s*(b.TUBE_LEN*.5-.024)
        for j in range(3):
            ring('Caps','Coal' if j==0 else 'Rust',(u+s*.007*j,y,z),.0225,.0011,(1,0,0),n=20)
        box('Caps','Reflection',(u+.026*s,y-.015,z+.027),(.041,.042,.012),.0019)
        fastener(u+.033*s,y-.031,z+.004,.004,'Coal')
    # A seam, rivets, and slots on the ballast cover.
    box('BallastLip','Galvanised',(x,y-.048,z+.046),(b.TUBE_LEN+.109,.022,.007),.0012)
    for j in range(11):
        fastener(x-.571+j*.114,y-.058,z+.056,.0029,'Rust' if j%3==0 else 'Galvanised',False)

# Stains are drawn in metres, landmarked to the griddle, doors and drip lines.
# R = old cooking oil, G = scuffs, B = spray and dried mud.


class Marks:
    def __init__(self,n=900):
        self.n=n
        self.w=round((B-A)*n)
        self.h=round((T-b.WALK_Z)*n)
        self.chans=[Brush(self.w,self.h,SEED) for k in range(3)]
    def spot(self,k,x,z,rx,rz,level,roll=0,soft=.35):
        n=self.n
        x=(x-A)*n
        z=(T-z)*n
        rx*=n
        rz*=n
        ax=abs(rx*cos(roll))+abs(rz*sin(roll))
        az=abs(rz*cos(roll))+abs(rx*sin(roll))
        a,c=max(0,int(x-ax-2)),min(self.w,int(x+ax+2))
        i,j=max(0,int(z-az-2)),min(self.h,int(z+az+2))
        if c<=a or j<=i: return
        V,U=np.mgrid[i:j,a:c].astype(np.float32)
        U-=x; V-=z
        d=1-((U*cos(roll)+V*sin(roll))/rx)**2-((V*cos(roll)-U*sin(roll))/rz)**2
        tile=self.chans[k].pix[i:j,a:c]
        np.maximum(tile,np.clip(d/soft,0,1)*level,out=tile)
    def streak(self,k,path,level):
        self.chans[k].stroke([((x-A)*self.n,(T-z)*self.n,r*self.n) for x,z,r in path],level,.43)
    def save(self,name):
        return store_map(name,[c.pix for c in self.chans])


def staining():
    global WIPE,SPILL
    a=Marks()
    rr=random.Random(SEED+311)
    for i in range(SPATTERS):
        x=rr.uniform(A+.04,B-.053)
        z=rr.uniform(.881,1.0)
        vol=rr.uniform(.5,1.28)*(1.23 if x<-.28 else .73)
        for j in range(rr.randint(8,29)):
            r=rr.uniform(.00049,.0037)*vol
            a.spot(0,x+rr.gauss(0,.027),z+rr.gauss(0,.021),r,r*rr.uniform(.68,2.02),rr.uniform(.4,.97),rr.uniform(-.55,.55))
    for i in range(SOOT_RUNS):
        x=rr.uniform(A+.009,B-.039) if i>12 else rr.uniform(A+.1,-.49)
        l=rr.uniform(.022,.131)
        z=rr.uniform(.953,1.014)
        r=rr.uniform(.0011,.0038)
        a.spot(0,x,z,.042,.023,rr.uniform(.17,.39),0,1.04)
        p=[(x,z,r*1.26)]
        for k in range(1,11):
            p.append((x+.0017*sin(.6*k+i)+rr.uniform(-.0009,.0009),z-l*k*.1,r*rr.uniform(.27,1.12)))
        a.streak(0,p,rr.uniform(.39,.89))
        a.spot(0,p[-1][0],z-l,r*1.16,r*1.64,rr.uniform(.49,.87))
    for z in (.22,.256,.386,.441,.786,.834,.961,.971,T-.011):
        for i in range(25):
            x=rr.uniform(A+.01,B-.01)
            h=z+rr.uniform(-.004,.004)
            w=rr.uniform(.01,.097)
            a.streak(1,[(x+w*j/8,h+.0014*sin(j*.63+i),rr.uniform(.00036,.00174)) for j in range(9)],rr.uniform(.29,1))
    # Shoe scuffs and cleaner islands below polished pulls
    for j in range(FRONT_DOORS):
        x=mix(A+.035,B-.012,(j+.5)/FRONT_DOORS)
        v=(.239-.13)*(-1)**j if j not in (1,2,3) else 0
        z=.809 if j not in (1,2,3) else .405
        a.spot(0,x+v,z,.109,.036,.51,rr.uniform(-.12,.12),.78)
        for i in range(31):
            u=x+v+rr.uniform(-.09,.083)
            w=z+rr.uniform(-.038,.027)
            a.spot(1,u,w,rr.uniform(.0011,.013),rr.uniform(.00038,.0028),rr.uniform(.27,1),rr.uniform(-.6,.6))
    for j in range(WET_MARKS):
        x=rr.uniform(A+.023,B-.033)
        z=rr.uniform(.136,.29)
        a.spot(2,x,z,rr.uniform(.074,.211),rr.uniform(.09,.141),.41,0,1)
        for k in range(rr.randint(29,72)):
            u=x+rr.gauss(0,.056)
            h=z+rr.gauss(0,.051)
            r=rr.uniform(.00064,.0056)
            a.spot(2,u,h,r,r*rr.uniform(.6,1.9),rr.uniform(.46,1),rr.uniform(-.83,.83))
        for k in range(7):
            u=x+rr.uniform(-.081,.05)
            h=z+rr.uniform(-.12,.105)
            a.streak(1,[(u,h,.00073),(u+rr.uniform(.01,.089),h+rr.uniform(-.017,.012),.001)],rr.uniform(.27,.72))
    broth(a)
    stencil(a)
    SPILL=a.save('Apron')
    # A scrubbed steel counter still carries faint cup rings under the seat edge.
    t=Marks(760)
    for j in range(22):
        x=rr.uniform(A+.083,B-.091)
        y=rr.uniform(.203,.439)
        r=rr.uniform(.029,.071)
        k=rr.uniform(.21,.63)
        for v in range(12):
            if rr.random()>.72: continue
            q=v*pi/6
            t.streak(0,[(x+r*cos(q+i*.083),y+r*sin(q+i*.083),rr.uniform(.00035,.0029)) for i in range(8)],k)
        t.spot(0,x,y,r*.99,r,.18)
    for j in range(9):
        x=rr.uniform(A+.06,B-.07)
        y=rr.uniform(.151,.54)
        a=rr.uniform(-.72,.63)
        for i in range(48):
            r=rr.uniform(.013,.17)
            h=y+rr.gauss(0,.029)
            u=x+rr.gauss(0,.046)
            t.streak(1,[(u,h,.00068),(u+.5*r,h+.45*r*a,.00032),(u+r,h+r*a,.00063)],rr.uniform(.28,1))
    WIPE=t.save('Polishing')


def map_wear(s,top=False):
    nt=s.nt
    xyz=s.axis()
    comb=nt.nodes.new('ShaderNodeCombineXYZ')
    s.link(s.mul(s.sub(xyz[0],A),1/(B-A)),comb.inputs[0])
    height=s.plus(s.sub(xyz[1],F),b.WALK_Z) if top else xyz[2]
    s.link(s.mul(s.sub(height,b.WALK_Z),1/(T-b.WALK_Z)),comb.inputs[1])
    tex=nt.nodes.new('ShaderNodeTexImage')
    tex.extension='CLIP'
    tex.image=WIPE if top else SPILL
    sep=nt.nodes.new('ShaderNodeSeparateColor')
    s.link(comb.outputs[0],tex.inputs[0])
    s.link(tex.outputs[0],sep.inputs[0])
    return sep.outputs


def counter_wet():
    rr=random.Random(SEED+247)
    for i in range(6):
        x=rr.uniform(A+.024,B-.038)
        for j in range(11):
            u=x+rr.gauss(0,.031)
            r=rr.uniform(.00063,.0033)
            if A+.024<u<B-.03:
                h=rr.uniform(.978,1.011)
                ball('Sweat','Water',(u,F+.00033,h),r,r*rr.uniform(.93,1.78),7)
    # Underside of the folded metal edge. Do not break the work plane.
    for i in range(19):
        x=rr.uniform(A+.03,B-.04)
        r=rr.uniform(.0014,.00338)
        ball('Sweat','Water',(x,F-.0017,.976),r,r*rr.uniform(1,2),8)


# Post grain, rain and repair traces -----------------------------------------
def timber_post(x,y,z):
    rr=random.Random(SEED+round(100*x-730*y))
    phase=rr.uniform(1,5)
    def shell_point(a,h,relief=0):
        r=b.POST_R+relief+.0008*sin(a*5+h*2.13+phase)+.00061*sin(a*13+h*2.73)+.00033*sin(h*11+a*21+phase)
        return (x+sin(a)*r,y-cos(a)*r,h)
    grid('Pillars','Pole',28,47,lambda u,v:shell_point(2*pi*u,mix(b.WALK_Z,z,v)),False,False)
    g='Splits'
    front=y==b.POST_Y[0]
    # Long checks below the iron collars, splinters levered up from nail holes.
    for i in range(41 if front else 11):
        a=rr.uniform(-1.65,1.52)
        h=rr.uniform(.307,z-.33)
        l=rr.uniform(.032,.257)
        w=rr.uniform(.008,.097)
        def split(u,v):
            b=a+.025*sin(v*6+i)+.021*sin(v*8.13+i*4)+w*(2*u-1)*(.07+.87*sin(pi*v)**.9)*(.61+.49*cos(v*15.6)**2)
            return shell_point(b,h+l*v,.00064+.0007*sin(u*pi)*sin(pi*v))
        grid(g,rr.choice(['Teak','Pine','Black','Worn','Graphite','Dull']),2,9,split)
        if front and i%2:
            tube(g,'Black',[split(.95,j/9) for j in range(10)],.00053,4)
    if not front: return
    # A broken strip of red paper washed away under a flyer. Thin glue and fibres.
    for j,h in enumerate([.667,.768,1.682] if x>0 else [.632,.904,1.609]):
        a=rr.uniform(-.42,.16)
        for k in range(7):
            u=a+rr.uniform(-.82,.66)
            d=rr.uniform(.048,.54)
            w=rr.uniform(.009,.032)
            t=rr.uniform(-.04,.039)
            def remnant(l,v):
                b=u+d*l+.09*v
                c=h+t+.005*sin(9*l+k)+w*v*(.7+.4*sin(17*l+j))
                return shell_point(b,c,.0011+.0002*k+.002*v**5)
            grid('Glue',rr.choice(['Worn','Oxide','Faded','Pulp']),9,3,remnant)
    # Old staples bridge the vertical split. Exposed damp steel catches the sky.
    for j,h in enumerate((.521,.811,1.847)):
        a=rr.uniform(-.88,.13)
        tube('Staples','Pin',[shell_point(a,h,-.004),shell_point(a,h,.003),shell_point(a+.246,h+.002,.004),shell_point(a+.505,h+.004,.003),shell_point(a+.495,h+.004,-.005)],.0014,7)
    for j in range(POST_DEW):
        a=rr.uniform(-1.5,1.51)
        r=rr.uniform(.001,.00289)
        h=rr.choice((rr.uniform(.184,.349),rr.uniform(.45,.911),rr.uniform(1.74,2.06)))
        p=shell_point(a,h,.00046 if h>.392 else .00335)
        ball('PostDrops','Water',p,r,r*rr.uniform(1.01,2.2),7)


def post_finish():
    mat('Faded',(.362,.069,.042),.69)
    mat('Pulp',(.408,.287,.154),.72)
    # Thin fibrous varnish with a damp foot
    for m in ('Pulp','Faded','Flax','Insulation','Rubber'):
        s=Surface(m)
        n=s.noise(396,2)
        s.scale(s.plus(.27,s.mul(n,1.35)))
        s.tint(s.mul(.46,s.remap(s.noise(46),.55,.677)),(.093,.048,.019))
        s.done(s.plus(.23 if m in ('Rubber','Insulation') else .36,s.mul(.42,n)),n,.00106,.49)
    s=Surface('Ivory')
    soil=s.remap(s.noise(27,4),.51,.714)
    s.tint(s.mul(.43,soil),(.192,.086,.03))
    n=s.noise(248,3)
    s.tint(s.remap(n,.655,.748),(.123,.069,.021))
    s.done(s.plus(.176,s.mul(.3,s.noise(63))),n,.00027,.46)
    for x in b.POST_X:
        for y in b.POST_Y:
            timber_post(x,y,height(y)-.045)
    thick(emit('Glue'),.00053)
    # support for the narrow board nailed over the cables
    x,y=b.POST_X[1],b.POST_Y[0]
    for z in (1.357,1.777):
        box('StandOff','Teak',(x+.01,y-.056,z),(.079,.049,.035),.003,(0,0,.26))
    for i,x in enumerate(b.POST_X):
        for j,z in enumerate(([1.396,1.477] if i==0 else [.999,1.084,1.165])):
            # tiny surface radiuses, compressed paper under the switch porcelain
            if j==0:
                rod('Packing','Dull',(x,y-.062,z),(x,y-.065,z),.0413,28)
            else:
                box('Packing','Insulation',(x,y-.062,z),(.078,.006,.075),.002)
            if j==1:
                for v in (-.004,0,.004):
                    box('Bakelite','Grout',(x,y-.1015,z+v),(.013,.001,.001))
        # Tin saddle over the cut ends of the cable.
        h=1.537 if i==0 else 1.221
        for s in (-1,1):
            u=x+s*.021
            tube('Saddle','Dull',[(u-.008,y-.06,h),(u-.008,y-.067,h),(u,y-.073,h),(u+.008,y-.067,h),(u+.008,y-.06,h)],.0026,8)
        h=(1.335 if i==0 else .953)+.0054
        screw(x-.044 if i==1 else x+.046,y-.062,h,.0028,False,'Dull')
    # Parallel winding fibres on the two most visible lashings.
    rr=random.Random(SEED+200)
    for i,x in enumerate(b.POST_X):
        for j,h in enumerate((1.973-.1*i,.41+.12*i)):
            for k in range(3):
                pts=[]
                for m in range(94):
                    a=-1.31+13.66*m/93
                    r=b.POST_R+.0065+.0012*sin(k*2.09+a*17)
                    z=h+.006+.0013*a+.003*cos(a)+.0013*cos(k*2.09+a*17)
                    pts.append((x+r*sin(a),y-r*cos(a),z))
                tube('Fibre',('Flax','Worn','Pine')[k] if j==0 else ('DarkTape','Rust','Teak')[k],pts,.00114,5)
# Rare vertical trails on the skirt are baked in rest coordinates. They follow
# the deformation down to the sags without a second floating film.


def damp_map():
    global DUCK_MAP
    nx,ny=3240,243
    wet,soot,thread=[Brush(nx,ny,SEED+49) for i in range(3)]
    rr=random.Random(SEED+631)
    def pixel(x,t,r):
        x,y,z=frill(x,t)
        return ((x-X0)*nx/(X1-X0),ny*(2.576-z)/.346,r)
    for j in range(RAIN_STAINS):
        x=rr.uniform(X0+.031,X1-.021)
        t0=rr.uniform(.026,.158)
        t1=rr.uniform(.244,1.064)
        width=rr.uniform(.6,3.9)
        dx=rr.uniform(-.008,.009)
        for i in range(3):
            u=x+rr.gauss(0,.0038)
            path=[]
            for k in range(20):
                v=k/19
                path.append(pixel(u+dx*v+.0019*sin(j+v*6.8)+rr.gauss(0,.0006),mix(t0,t1,v),width*(.43+.43*sin(v*17+i)+.14*rr.random())+.54))
            wet.stroke(path,rr.uniform(.309,1),.46)
            soot.stroke([(x,y,r*2.59) for x,y,r in path],rr.uniform(.126,.356),.79)
    for j in range(620):
        x=rr.uniform(X0+.011,X1-.012)
        t=rr.choice([rr.uniform(.037,.244),rr.uniform(.8,.991),rr.uniform(.15,.88)])
        r=rr.uniform(.46,1.89)
        soot.stroke([pixel(x,t,r),pixel(x-.00048,t+.003,r)],rr.uniform(.17,.74),.27)
    for i in range(334):
        x=mix(X0+.008,X1-.008,i/334)
        for h in (.192,.959):
            if rr.uniform(0,1)>.93: continue
            thread.stroke([pixel(x,h,.61),pixel(x+.007,h,.57)],rr.uniform(.48,.97))
    seam_runs(soot,wet,pixel)
    DUCK_MAP=store_map('RainTracks',[wet.pix,soot.pix,thread.pix])


def wet_twill(s):
    x,y,z=s.axis()
    node=s.nt.nodes.new('ShaderNodeCombineXYZ')
    s.link(s.mul(s.sub(x,X0),1/(X1-X0)),node.inputs[0])
    s.link(s.mul(s.sub(z,2.23),1/.346),node.inputs[1])
    tex=s.nt.nodes.new('ShaderNodeTexImage')
    tex.extension='CLIP'
    tex.image=DUCK_MAP
    sep=s.nt.nodes.new('ShaderNodeSeparateColor')
    s.link(node.outputs[0],tex.inputs[0])
    s.link(tex.outputs[0],sep.inputs[0])
    rain,tar,flax=sep.outputs
    s.tint(tar,(.017,.028,.011))
    s.tint(s.mul(.55,rain),(.011,.056,.036))
    s.tint(s.mul(.64,flax),(.481,.364,.185))
    return rain


def stitches():
    rr=random.Random(SEED+420)
    # Double line of darning at the old seams.
    for i in range(1,PANELS):
        x=mix(X0,X1,i/PANELS)
        for j in range(15):
            u=x+rr.uniform(-.0012,.0012)
            if j==6 and i%2==1: continue
            m='Flax' if i in (2,3,7) else 'Sail'
            t=.011+j*.063
            rod('Cord',m,frill(u-.004,t,.0041),frill(u+.003,t+.013,.0041),.00087,5)
    # Brass catches pin the newest mends.
    for i,(x,h) in enumerate([(-1.023,.219),(.97,.543),(1.842,.148),(-.343,.281)]):
        p=V(frill(x,h,.0104))
        a=rr.uniform(-.51,.51)
        def pin(u,v): return p+V((u*cos(a)+v*sin(a),-.001,v*cos(a)-u*sin(a)))
        tube('Cord','Galvanised',[pin(.026,.0),pin(-.013,.002),pin(-.019,.0),pin(-.019,-.005),pin(-.013,-.008),pin(.022,-.005)],.00125,7)
        box('Cord','Brass',pin(.021,-.003),(.011,.005,.009),0,(0,a,0))
    # Split corner seams with a little fluttering fringe.
    for x in (-2.107,-1.05,-.375,1.022,1.951):
        for i in range(7):
            a=x+rr.gauss(0,.008)
            t=.896+rr.uniform(-.07,.09)
            p=V(frill(a,t,.005))
            tube('Cord','Sail' if i%3 else 'Flax',[p,p+V((.004,-.003,-.008)),p+V((rr.uniform(-.009,.011),-.006,-rr.uniform(.012,.032)))],.00078,4)


# Assembly -------------------------------------------------------------------
# Last repairs on the lane end -------------------------------------------------
def spring_paper():
    # An old, upside-down New Year blessing. Gold-bronze border rubbed off the
    # folds, red ink bled through to the white fibres at the torn bottom.
    GLYPHS['\u798f']=[  # Good fortune
        [(16,7,6),(22,12,11),(24,16,6)],
        [(5,28,5),(12,28,9),(31,24,9),(23,39,8),(11,53,6),(3,59,2)],
        [(21,44,9),(20,85,10),(18,92,4)],[(24,43,3),(34,53,8),(35,58,3)],
        [(37,14,6),(45,14,8),(89,9,9),(93,11,5)],
        [(43,26,8),(45,43,8)],[(44,26,6),(83,23,9),(80,42,9)],
        [(45,41,6),(79,39,7)],[(38,53,7),(40,92,9)],
        [(40,53,7),(90,48,9),(89,88,10),(86,93,7)],
        [(64,52,8),(63,86,8)],[(41,70,6),(88,67,7)],[(41,89,7),(87,86,8)]]
    ink,foil=[Brush(320,320,SEED+i) for i in (21,22)]
    ink.text('\u798f',77,76,166,168,1.14,rough=1.13)  # Good fortune
    for i in (-1,1):
        for j in (-1,1):
            for d,t in [(11,2.9),(19,1.2)]:
                foil.rule([(160+i*l,160+j*(159-d-l)) for l in (0,159-d)],t)
            foil.rule([(160+i*u,160+j*v) for u,v in [(0,100),(11,111),(0,122),(-11,111),(0,100)]],1.7)
    im=store_map('Blessing',[ink.pix,foil.pix])
    m=mat('RedPaper',(.54,.054,.023),.58)
    s=Surface('RedPaper')
    text,frame,_=sample_map(m,im)
    rough=s.noise(71,4)
    tooth=s.noise(370,2)
    s.tint(frame,(.892,.51,.147))
    s.tint(text,(.039,.017,.011))
    s.tint(s.remap(s.plus(s.mul(.58,rough),s.mul(.42,tooth)),.55,.68),(.619,.312,.131))
    s.scale(s.plus(.47,s.mul(rough,.87)))
    s.done(s.plus(.32,s.mul(tooth,.51)),tooth,.00041)
    # Angled diamond on the end cupboard, bottom corner lifted by the fan.
    x,z=1.647,.658
    def corner(u,v):
        t=.084*(u+v-1)
        h=.084*(u-v)
        lost=ease((v-.83)*6)*ease((.22-u)*5)
        h+=lost*(.024+.004*sin(v*176+u*63))+.00068*sin(33*u+52*v)
        return t,h
    def pt(u,v):
        a,h=corner(u,v)
        d=.00655+.0014*sin(v*15+u*7)+.0006*cos(u*34-v*4)
        d+=.0022*exp(-abs(a-h*.18)*448)+.009*ease((-h-.023)*22)
        return x+a+.093*h,F-d,z+h-.093*a
    def uv(u,v):
        a,h=corner(u,v)
        return (.5-a/.168,.5-h/.168)
    o=thick(art('Spring', 'RedPaper',24,23,pt,uv),.00054)
    for u,v in [(1,.094),(.14,.018),(.945,.881)]:
        a,q,h=pt(u,v)
        fastener(a,q-.001,h,.0038,'Brass')
    o.shape_key_add(name='Rest')
    k=o.shape_key_add(name='LoosePoint')
    for j,v in enumerate(o.data.vertices):
        w=ease((z-.021-v.co.z)*20)
        k.data[j].co=v.co+V((.003,-.010,.006))*w
    for f in range(-1,124,2):
        k.value=.46+.28*sin(.372*f)+.22*sin(.749*f+.66)
        k.keyframe_insert(data_path='value',frame=f)
    o.data.shape_keys.name=P+'Blessing'
    o.data.shape_keys.animation_data.action.name=P+'LooseCorner'


def crate_repairs():
    # A packing case sawn up for a brace. Old black stencil showing
    # through the wash of vermilion. Use the front wear atlas for the ink.
    rr=random.Random(SEED+717)
    x=mix(A+.035,B-.012,6.5/8)
    # Flattened tin strap over a split on the pale salvaged vertical boards.
    for i,(u,v) in enumerate(((x-.116,.726),(x-.139,.479))):
        tilt=(-.131,.061)[i]
        p=[(-.052,-.007),(.033,-.011),(.044,-.009),(.046,.008),(-.043,.01)]
        slab('Strap','Dull' if i else 'Tin',[(u+a,v+h+tilt*a) for a,h in p],F-.0058,.004,.00072)
        for a in (-.032,.029):
            screw(u+a,F-.0058,v+tilt*a,.0035,False,'Collar')
    for u,h,l in [(x-.111,.782,.114),(x-.135,.536,.101),(x+.062,.705,.061),(x+.148,.542,.065)]:
        p=[(u+rr.uniform(-.002,.002),F-.0022,h-l*j/12) for j in range(13)]
        tube('Cracks','Graphite',p,.00114,5)
        tube('Cracks','Pine',[(u+.0016,y,z) for u,y,z in p[2:8]],.00085,5)
    # Peel and splinters on the lower and upper margins of the splice.
    for j in range(54):
        u=rr.uniform(-.218,.208)
        s=rr.choice([-1,1])
        l=rr.uniform(.006,.037)
        h=rr.uniform(.0011,.006)
        path=[(0,0),(.36,-.43),(.7,-.13),(.4,-.65),(1,-.98),(.16,-.81)]
        pts=[(x+u+a*l,.588+.058*(u+a*l)+s*(.055+k*h)) for a,k in path]
        slab('Peeling',rr.choice(['Earthen','Pine','Worn','Teak']),pts,F-.0234,.0012)
    # Pliers-straightened staples where old price tickets have been removed.
    for j in range(13):
        u=rr.choice([x-.079,x+.019,x+.109,1.489,1.73])+rr.uniform(-.022,.022)
        v=rr.choice([.466,.758,.749])+rr.uniform(-.019,.017)
        t=rr.uniform(-.005,.005)
        tube('TicketStaples',rr.choice(['Pin','Collar','Rust']),
             [(u,F+.003,v),(u,F-.006,v),(u+.008,F-.007,v+t),(u+.013,F-.005,v+t),(u+.014,F+.003,v+t)],.00094,5)
    spring_paper()


def stencil(a):
    # The centre band of channel 2 is unused by mud. Stencil on splice only.
    x=mix(A+.035,B-.012,6.5/8)
    def ink(path,width=.003):
        a.streak(2,[(x+u,.588+h+.058*u,width) for u,h in path],.76)
    for u in [-.169,-.131]:
        ink([(u,-.023),(u,.029)],.005)
        ink([(u-.012,.014),(u,.029),(u+.012,.014)],.004)
    ink([(-.192,-.031),(-.109,-.031)])
    for p in [
        [(1,1),(3,0),(11,0),(14,3),(14,8),(0,19),(0,21),(14,21)],
        [(34,0),(20,0),(20,9),(31,9),(34,12),(34,18),(30,21),(21,21),(19,19)],
        [(44,0),(44,21)],[(56,0),(45,11),(57,21)],
        [(75,5),(72,0),(65,0),(62,4),(62,17),(65,21),(73,21),(76,18),(76,12),(70,12)]]:
        ink([(-.084+u*.0021,.023-v*.0021) for u,v in p],.0032)


def appliance():
    # Brown phenolic two-pin plug, relief moulding and twisted cotton flex.
    # The dark return snakes back up the pole under six saddles.
    x,y=b.POST_X[1],b.POST_Y[0]
    u=outlet
    z=1.165
    mat('BakeliteBrown',(.167,.047,.016),.25)
    metal('BakeliteBrown')
    g='Plug'
    axis=(0,-1,0)
    turn(g,'BakeliteBrown',(u,y-.088,z),[(.021,0),(.023,.003),(.024,.007),(.021,.009),(.0213,.019),(.017,.023),(.009,.025),(.00001,.025)],28,axis)
    for h in (.009,.012,.015):
        ring(g,'Black',(u,y-.088-h,z),.021,.0011,axis,20)
    for side in (-1,1):
        screw(u+side*.011,y-.112,z,.0034,False,'Brass')
    rod(g,'Black',(u,y-.112,z),(u,y-.124,z),.0078)
    for i in range(3):
        ring(g,'Graphite',(u,y-.114-.004*i,z),.007,.0018,axis,16)
    # Catmull-Rom through the clips. Twist in the normal plane of the curve.
    pts=[(u-x,-.119,z),(u-x,-.14,z-.002),(.027,-.166,1.139),(.068,-.159,1.055),(.076,-.152,.971),(.095,-.124,.928),(.102,-.085,.957),(.085,-.061,1.143),(.052,.001,1.302),(.05,.015,1.52),(.044,.021,1.86),(.033,.036,2.145),(.041,.017,2.389),(.013,.015,2.524)]
    a=[V((x+i,y+j,k)) for i,j,k in pts]
    path=[]
    for i in range(len(a)-1):
        p,q,r,s=a[max(0,i-1)],a[i],a[i+1],a[min(i+2,len(a)-1)]
        n=max(4,int((r-q).length/.004))
        for k in range(n):
            t=k/n
            path.append(q+.5*t*((r-p)+t*((2*p-5*q+4*r-s)+t*(3*(q-r)+s-p))))
    tube('Flex','Rubber',path,.00375,6)
    strand=[]
    ax=V((1,0,0))
    l=0
    for j,p in enumerate(path):
        if j: l+=(p-path[j-1]).length
        if p.z>1.34: break
        tang=(path[j+1]-path[max(0,j-1)]).normalized()
        bx=tang.cross(ax).normalized()
        ax=bx.cross(tang)
        strand.append(p+.00284*(ax*sin(l*242)+bx*cos(l*242)))
    tube('Flex','Flax',strand,.00171,5)
    for h in (1.31,1.47,1.62,1.79,2.17,2.37):
        tube('CableTie','Galvanised',[(x+.03,y-.012,h),(x+.058,y-.002,h),(x+.059,y+.03,h),(x+.034,y+.035,h)],.0022,7)
    for j in range(8):
        t=j*.005
        a=min((p for p in path if p.y>y-.106),key=lambda p:abs(p.z-1.013-t))
        rod('Sleeve','Black' if j!=6 else 'Rust',a,a+V((-.0006,.0007,.0067)),.0065,12)
    # Glaze lips, old indicator dots and a slotted rim on the rocker.
    for u,z,s in rockers:
        ring('SwitchRims','Collar',(u,y-.0895,z),.0224,.0015,axis,22)
        for j in range(3):
            h=j*.004-.006
            box('FingerGrip','Grout',(u,y-.102-.31*s*h,z+h),(.014,.002,.0013),.00038,(.31*s,0,0))
        rod('Indicator','Cinnabar',(u,y-.088,z+.028),(u,y-.0895,z+.028),.0027)
        ring('Indicator','Dull',(u,y-.089,z-.028),.0021,.00061,axis,12)


# Things hung at the posts. The posts are in the clear of the stools.
def hanging_motion(o,pivot,swing,phase):
    # The empty has a key on each axis. The local rest vertices are left
    # intact so small objects continue to use their original wood coordinates.
    o.parent=pivot
    o.location=-pivot.location
    if pivot.animation_data: return
    for f in range(-2,125,3):
        t=f*.265+phase
        gust=exp(-((f-37)/10)**2)+.8*exp(-((f-97)/13)**2)
        a=.39*sin(t)+.17*cos(t*1.36)+gust*(.59+.23*sin(t+.7))
        pivot.rotation_euler=(.14*swing*cos(t+.31),-a*swing,swing*.5*sin(.56*t))
        pivot.keyframe_insert(data_path='rotation_euler',frame=f)
    pivot.animation_data.action.name=P+'LooseOnNail'


def opener():
    # A pressed steel bottle opener hung by its small ring below the switch.
    x,y,z=b.POST_X[1]-.005,b.POST_Y[0]-.079,.909
    rod('OpenerNail','Tin',(x,y+.044,z-.007),(x,y-.009,z),.0028)
    rod('OpenerNail','Dull',(x,y-.008,z),(x,y-.013,z),.0059)
    g='Opener'
    r=.0045
    ring(g,'Brass',(x,y,z-r),r,.0016,(0,-1,0),14)
    for s in (-1,1):
        tube(g,'Lacquer' if s==1 else 'Red',[(x+s*.0046,y,z-.005),(x+s*.002,y-.002,z-.022),(x+s*.011,y-.001,z-.073),(x+s*.005,y,z-.134),(x,y+.004*s,z-.145),(x,y,z-.149)],.00198,7)
    for i in range(4):
        ring(g,'Flax',(x,y-.001,z-.013-i*.003),.0039,.00141,(.2,0,1),12)
    # Bottle hook, folded lip, hole punched in the end of the handle.
    h=z-.155
    ring(g,'Pin',(x,y,h),.007,.003,(0,-1,0),18)
    def at(u,v): return (x+u,h+v)
    path=[(-.009,-.004),(-.007,-.038),(-.012,-.063),(-.019,-.074),(-.016,-.080),(.017,-.080),(.021,-.075),(.011,-.062),(.006,-.031),(.009,-.004),(.004,-.006),(-.004,-.006)]
    slab(g,'Pin',[at(*p) for p in path],y-.0019,.0038,.00069)
    slab(g,'Dull',[at(*p) for p in [(-.002,-.016),(-.003,-.06),(.004,-.061),(.002,-.016)]],y-.0024,.00097)
    tube(g,'Pin',[(x+u,y,h+v) for u,v in [(-.016,-.075),(-.021,-.082),(-.02,-.094),(-.016,-.099),(-.009,-.102),(.01,-.102),(.019,-.098),(.022,-.092),(.021,-.082),(.017,-.075)]],.0033,8)
    box(g,'Tin',(x,y-.003,h-.095),(.019,.007,.011),.0014,(.37,0,0))
    pivot=ob('String')
    pivot.location=(x,y,z)
    for bv in [0,.00069,.0014]: hanging_motion(emit(g,bv),pivot,.141,.26)


def wipes():
    # Flour-sack cloth and a thinner knotted strip with a different selvage.
    for m,col in (('Wick',(.496,.408,.236)),('Band',(.38,.069,.044)),('Sprig',(.245,.286,.093)),('BlueInk',(.046,.053,.087))):
        mat(m,col,.77)
        s=Surface(m,True)
        fuzz=s.noise(382,2)
        bled=s.noise(47,4)
        s.scale(s.plus(.31,s.plus(s.mul(fuzz,.81),s.mul(.55,bled))))
        s.tint(s.mul(.73,s.remap(s.noise(18,4),.49,.67)),(.081,.047,.023))
        s.tint(s.remap(fuzz,.647,.739),(.165,.105,.024))
        s.p.inputs['Sheen Weight'].default_value=.19
        s.done(s.plus(.41,s.mul(fuzz,.46)),fuzz,.0014)
    rr=random.Random(SEED+851)
    for i,(x,y,z,l,w) in enumerate(((-2.241,-3.452,1.014,.302,.147),(2.162,-3.396,1.912,.182,.058))):
        g='Rags'
        a=V((x,y,z))
        p=V((b.POST_X[i],b.POST_Y[0],z-.013))
        rod('RagPeg','Galvanised',p,a,.003)
        rod('RagPeg','Brass',a,a+(a-p).normalized()*.004,.007)
        def rag(u,t,depth=0):
            v=(u-.49)
            width=w*(.087+.913*t**.614)*(.94+.06*sin(7.6*t+u))
            b=17*u+1.07*sin(5*t+u*4)+1.26*sin(t*3.1)+i
            dx=v*width-.011*sin(t*5.71)*t
            dy=(.008+.012*t)*sin(b)+.003*sin(2.6*b+.6)-depth
            dz=.039*v*sin(7*u+1.2)+.027*(u-.21)+.009*sin(2.2*u+1.97)
            return (x+dx,y+dy,z+.002-t*l+t**3*dz)
        grid(g,'Wick' if not i else 'Sprig',30,24,rag,True)
        for v,d in [(.802,.024),(.864,.054),(.948,.011)]:
            grid(g,'Band' if not i else 'BlueInk',30,2,lambda u,t:rag(u,v+d*t,.0012),True)
        for i1 in range(47 if not i else 24):
            u=rr.random()
            p=V(rag(u,.994))
            h=rr.uniform(.004,.023)
            tube('Nap','Flax' if i1%5 else 'Pulp',[p,p+V((.002,0,-h*.41)),p+V((rr.uniform(-.006,.003),.002,-h))],.00068,4)
        for j in range(3):
            ring('Nap','Pine' if j%2 else 'Flax',(x,y,z-.007-j*.005),.013,.0026,(.08,.13,.999),14)
        for ob1 in (thick(emit(g),.00085),emit('Nap')):
            ob1.shape_key_add(name='Pinned')
            keys=ob1.data.shape_keys
            keys.name=P+'Wipe'
            for k in range(2):
                key=ob1.shape_key_add(name=('Catch','Twist')[k])
                key.slider_min=-1
                for j,v in enumerate(ob1.data.vertices):
                    c=v.co
                    t=clamp((z-.02-c.z)/l)
                    dx= (.036 if i==0 else .011)*t**1.53
                    a=(c.x-x)*36+3*t
                    key.data[j].co=c+V((dx,-.016*t,.006*t*t) if k==0 else (.008*t*cos(a),.008*t*sin(a),.003*t))
                for f in range(-2,124,3):
                    gust=exp(-((f-36-i*4)/10)**2)+.87*exp(-((f-94-i*3)/13)**2)
                    key.value=.73*gust+.24*cos(f*.217+i) if not k else (.56+.31*gust)*sin(.286*f+i)
                    key.keyframe_insert(data_path='value',frame=f)
            keys.animation_data.action.name=P+'RagFlutter'


def old_tape():
    # Edges of paper tape have collected the dust from the street.
    rr=random.Random(SEED+2604)
    mat('Tape',(.562,.342,.123),.43)
    s=Surface('Tape')
    fine=s.noise(342,2)
    s.scale(s.plus(.43,s.mul(fine,.94)))
    s.tint(s.remap(s.noise(89),.451,.67),(.33,.166,.056))
    s.done(s.plus(.187,s.mul(fine,.31)),fine,.00034)
    for i,(x,h,a,side) in enumerate([(-.012,.763,-.103,1),(.075,.75,-.045,-1),(.288,.754,.073,1),(.546,.765,.137,-1)]):
        w=rr.uniform(.029,.039)
        center=x+side*(.033 if i!=3 else .044)
        z=h-.011+.034*side*a
        tilt=(-.109,.174,.065,.177)[i]
        def tape(u,v):
            dx=w*(u-.5)+.00129*sin(26*v+i)*abs(2*u-1)**7
            dz=.014*(v-.5)
            dot=(u-.5)*side
            t=.01624-.00098*ease(dot*9)+.0012*ease((dot-.286)*6)*v
            return center+dx,F-t,z+dz+dx*tilt
        grid('Tape','Tape',9,8,tape)
        for j in range(9):
            u=rr.uniform(.02,.98)
            a1=tape(u,.018)
            a2=tape(u+.012,.139)
            rod('Dust',rr.choice(['Pine','Oxide','Dull']),a1,a2,.00053,4)
    thick(emit('Tape'),.00028)


def tube_mark():
    # Ink stamp on the phosphor envelope. Follow the actual curvature and
    # keep the ink independent of the keyed glass. Two wire retainers.
    x,y,z=b.TUBE
    mat('Stamp',(.078,.099,.081),.48)
    def sample(u,v):
        a=.36-v/.022
        return x+u,y-.02235*cos(a),z-.02235*sin(a)
    letter=[[(0,9),(5,9),(5,0),(0,0)],[(1,5),(5,5)],
            [(8,9),(13,9),(13,5),(8,4),(8,0),(14,0)],
            [(16,9),(18,0),(20,5),(22,0),(24,9)]]
    for line in letter:
        tube('TubeStamp','Stamp',[sample(.413+.00161*u,.0016*(v-4.5)) for u,v in line],.00108,5)
    for v in (-.0105,.0105):
        tube('TubeStamp','Stamp',[sample(.407,v),sample(.457,v)],.00076,5)
    for i in range(6):
        tube('TubeStamp','Stamp',[sample(.408+i*.009,.014),sample(.413+i*.009,.014)],.00064,4)
    for i,d in enumerate((-.358,.319)):
        u=x+d
        # A bent spring guard from the ballast flange passes under the glass.
        path=[(u,y-.044,z+.052),(u+.002,y-.043,z+.037),(u,y-.032,z+.024)]
        for k in range(17):
            path.append((u+.005*k/16,y-.027*cos(k*pi/16),z-.0269*sin(k*pi/16)))
        path.extend([(u+.006,y+.032,z+.032),(u+.008,y+.035,z+.063)])
        tube('SpringClip','Galvanised' if i else 'Collar',path,.00132,7)
        box('Retainer','Tin',(u,y-.048,z+.05),(.019,.006,.017),.0018,(0,.063*i,0))
        fastener(u,y-.056,z+.05,.00374,'Coal')


def build():
    global C,M,D,R,rockers
    rockers=[]
    R=random.Random(SEED)
    C=bpy.data.collections.new('FRAME')
    bpy.context.scene.collection.children.link(C)
    M={}
    D=defaultdict(lambda:([],[],[],[]))
    palette()
    staining()
    damp_map()
    weather()
    glass_lighting()
    pendant()
    fluorescent()
    tube_detail()
    skeleton()
    awning()
    details()
    crate_repairs()
    appliance()
    wipes()
    opener()
    old_tape()
    tube_mark()
    for g,bv in list(D): emit(g,bv)
