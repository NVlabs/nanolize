"""North Spur 17 | access sash, melt edge, rear distribution + telemetry.

Profile coordinates u, y: u is the distance OUTWARD from the clear opening.
Side numbering goes CCW from the bottom. t is the absolute x or z on that edge.
All meshes are batched by assembly, and coordinates/dimensions are metres.

Edit the extrusion sections in casing()/retaining_bead(), and the variable
profiles in extrude_seals(). See field_mark(), injuries() and gasket_melt()
for the S3 surface layers. BAYS drives Rear, including the lower DC readout.
Ordering of the patch panels must match the four rows in Rear.harness().
A 'channel' row in the right bay carries two independent RX/TX half-width
modules. The disconnected wear decals are deliberate. All movement is baked
as socket, light data, location or scale keys. No render-time Python.
"""
import random
from math import cos, sin, pi, exp, sqrt, tau
import bpy, bmesh
from mathutils import Vector as V
import base as B
import craft

SEED=17983
FITTINGS_SEED=609
THAW_SEED=8032
RACK_SEED=2564
WET_SEED=173402
FROZEN_CLUSTERS=22
SASH_MICRODROPS=128
CRACK_COUNTS=(24,9,9,24)
EDGE_GRAIN_CLUSTERS=(49,14,14,49)
SILL_GRID=219
HOOD_GRID=177
PILOTS_OUT=(3,27,43,87,99,164,177,209)
LOOSE_LOOPS=(3,10,17)
TORX_REPLACEMENTS=((0,0),(0,7),(1,2),(2,8),(3,0),(3,6))
TORN_TAPE=(('supply',0),('comb',1),('air',0),('channel',2))
PORTS_PER_PATCH=12
CARDS_PER_BANK=8
VENT_BANKS=3
RACK_UNIT=.0444
STRIP_BARS=17
STRIP_WATTS=11.
LED_CHANNELS=28
ANCHORS=(11,9,11,9)
CHIP_COUNT=85
BEAD_COUNT=88
SNOW_CRUMBS=54
PATCH_LEADS=20
# Bottom to top, RU counts in nominal 44.45 mm units.
BAYS=(
    [('air',3),('supply',4),('patch',2),('fibre',2),('open',1),('comb',3),
     ('monitor',4),('patch',2),('air',2),('fibre',2),('channel',3),('clock',2)],
    [('comb',3),('air',3),('channel',2),('channel',2),('patch',2),('clock',3),
     ('supply',4),('open',2),('patch',2),('fibre',2),('monitor',3),('air',2)])
X0,X1=B.CLEAR_X
Z0,Z1=B.CLEAR_Z
XC=(X0+X1)*.5
ZC=(Z0+Z1)*.5
W=X1-X0
H=Z1-Z0
Y0,Y1=B.FRAME_Y
YG=B.GLASS_Y
YR=YG+B.GLASS_T
R=B.AUX_Y
DEPTH=X0-B.WIN_X[0]
WEEP_CENTRES=(X0+.137,XC+.047,X1-.118)
WEEP_HEIGHT=Z0-.035
PREFIX='FRAME_'
M={}
def link(name,data):
    o=bpy.data.objects.new(PREFIX+name,data)
    C.objects.link(o)
    return o

class Batch:
    """Batch closed lofts and wear overlays, applying any edge treatment in build()."""
    def __init__(self,name,edge=0,segments=1):
        self.name=name
        self.v=[]; self.f=[]; self.slots={}; self.mi=[]; self.sm=[]
        self.edge=edge; self.segments=segments
    def face(self,f,m,s=False):
        self.f.append(f)
        self.mi.append(self.slots.setdefault(m,len(self.slots)))
        self.sm.append(s)
    def loft(self,rings,m,s=False,end=True,loop=False):
        """CCW sections viewed from the destination, with optional skin materials."""
        n=len(rings[0]); start=len(self.v)
        for ring in rings: self.v.extend(ring)
        mm=m if isinstance(m,list) else [m]*n
        for i in range(len(rings)-1+int(loop)):
            a=start+i*n; b=start+((i+1)%len(rings))*n
            for j in range(n):
                k=(j+1)%n
                self.face((a+j,a+k,b+k,b+j),mm[j],s)
        if end and not loop:
            self.face(tuple(reversed(range(start,start+n))),mm[0])
            self.face(tuple(range(len(self.v)-n,len(self.v))),mm[0])
    def box(self,p,size,m,a=0):
        x,y,z=p; rx,ry,rz=[i*.5 for i in size]
        c=cos(a); s=sin(a)
        self.loft([[(x+i*c+k*s,y+j,z+k*c-i*s) for i,j in ((-rx,-ry),(rx,-ry),(rx,ry),(-rx,ry))] for k in (-rz,rz)],m)
    def rod(self,a,b,r,m,n=12,r2=None,s=True):
        a,b=V(a),V(b)
        t=(b-a).normalized(); u=t.orthogonal().normalized(); v=t.cross(u)
        ring=[u*cos(tau*i/n)+v*sin(tau*i/n) for i in range(n)]
        self.loft([[a+w*r for w in ring],[b+w*(r if r2 is None else r2) for w in ring]],m,s)
    def disc(self,x,y,z,r,h,m,n=12):
        self.rod((x,y,z),(x,y-h,z),r,m,n)
    def path(self,points,r,m,n=8,s=True):
        pts=list(map(V,points))
        rings=[]
        for i,p in enumerate(pts):
            t=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
            u=t.orthogonal().normalized() if not i else (u-t*t.dot(u)).normalized()
            v=t.cross(u); radius=r[i] if isinstance(r,list) else r
            rings.append([p+(u*cos(tau*j/n)+v*sin(tau*j/n))*radius for j in range(n)])
        self.loft(rings,m,s)
    def ell(self,p,size,m,n=9,k=5,noise=0):
        x,y,z=p; rx,ry,rz=size
        rings=[]
        for j in range(k+1):
            b=(j/k-.5)*3.00
            ring=[]
            for i in range(n):
                a=tau*i/n
                f=1.+noise*sin(31*a+19*b+321*x+sin(4*a+5*b))
                ring.append((x+rx*cos(a)*cos(b)*f,y+ry*sin(a)*cos(b)*f,z+rz*sin(b)*(1+(f-1)*.5)))
            rings.append(ring)
        self.loft(rings,m,True)
    def grain(self,p,size,m,k=4):
        # Small split octahedron. Submillimetre crystalline debris, unsmoothed.
        x,y,z=p; r,q,h=size; start=len(self.v)
        for i in range(k):
            t=i*tau/k+x*869.5+z*116.
            self.v.append((x+r*cos(t),y+q*sin(t),z+h*.29*cos(5*t)))
        self.v.extend([(x-r*.18,y+q*.2,z-h),(x+r*.27,y-q*.05,z+h)])
        for i in range(k):
            a=start+i; b=start+(i+1)%k
            self.face((b,a,start+k),m)
            self.face((a,b,start+k+1),m)
    def finish(self):
        if not self.f:return
        me=bpy.data.meshes.new(PREFIX+self.name)
        me.from_pydata(self.v,[],self.f)
        for m in self.slots: me.materials.append(M[m])
        me.polygons.foreach_set('material_index',self.mi)
        me.polygons.foreach_set('use_smooth',self.sm)
        me.update()
        if self.edge:
            bm=bmesh.new()
            bm.from_mesh(me)
            bmesh.ops.bevel(bm,geom=list(bm.edges),offset=self.edge,segments=self.segments,
                            affect='EDGES',profile=.5,clamp_overlap=True)
            bm.to_mesh(me); bm.free(); me.update()
        return link(self.name,me)

def mat(key,rgb,rough=.46,metal=0,e=0):
    m=M[key]=bpy.data.materials.new(PREFIX+('EMIT_' if e else '')+key)
    m.diffuse_color=(*rgb,1)
    p=craft.principled(m)
    p.inputs['Base Color'].default_value=(*rgb,1)
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    if e:
        p.inputs['Emission Color'].default_value=(*rgb,1)
        p.inputs['Emission Strength'].default_value=e
        m.cycles.emission_sampling='NONE'
    return p

def key(block,prop,keys):
    for f,value in keys:
        setattr(block,prop,value)
        block.keyframe_insert(data_path=prop,frame=f)

def materials():
    for args in [
        ('primer',(.182,.178,.117),.47,.25),('undercoat',(.368,.367,.289),.48,.19),
        ('enamel',(.36,.38,.322),.38,.35),('olive',(.156,.193,.155),.46,.39),
        ('zinc',(.37,.414,.45),.32,.78),('gunmetal',(.092,.106,.11),.39,.7),
        ('breaker',(.034,.041,.043),.54),('rubber',(.028,.032,.032),.47),
        ('putty',(.39,.34,.25),.66),('debris',(.082,.054,.03),.78),
        ('tar',(.021,.018,.016),.7),('oxide',(.22,.070,.023),.63,.26),
        ('brass',(.52,.263,.068),.31,.7),('bright',(.59,.63,.64),.225,.83),
        ('chalk',(.59,.56,.46),.62),('crust',B.CRUST_RGB,.52),('snow',B.SNOW_RGB,.82),
        ('black',(.022,.024,.025),.32),('buff',(.535,.466,.327),.4,.26),
        ('ivory',(.62,.587,.46),.4),('navy',(.046,.081,.125),.48,.35),
        ('aqua',(.078,.206,.191),.42,.34),('blue',(.027,.099,.319),.44),
        ('ochre',(.69,.309,.037),.46),('red',(.495,.051,.021),.35),
        ('slate',(.17,.195,.206),.35,.56),('jade',(.023,.084,.05),.21)]:
        mat(*args)
    for k in ('olive','zinc','putty','crust','snow','oxide','gunmetal','slate','buff'):
        craft.vary(M[k],value=.21,rough=.19,scale=21,seed=SEED%18)
    p=mat('ice',(.64,.785,.83),.14)
    p.inputs['Transmission Weight'].default_value=.75
    p.inputs['IOR'].default_value=B.ICE_IOR
    for j in range(LED_CHANNELS):
        green=j<18
        color=[(.043,.87,.195),(.21,.88,.063),(.075,.91,.383),(.022,.76,.152)][j%4] if green else (1.,.283+.04*(j%4),.024)
        p=mat('bus%02d'%j,color,.21,0,3.4)
        p.inputs['Base Color'].default_value=(*(c*.138 for c in color),1.)
        p.inputs['Coat Weight'].default_value=.38
        p.inputs['Coat Roughness'].default_value=.16
        rng=random.Random(RACK_SEED+j)
        events={}
        power=rng.uniform(2.8,4.85)
        for f in range(-j%4,126,3+j%5):
            v=power if (rng.random()<(.76 if green else .56)) else .024
            if 68<=f<=78:v=.025 if green else power
            events[f]=v
            events[f+1+j%5]=v
        if j%6:
            events={f:v for f,v in events.items() if f<66 or f>85}
            events.update({66:power,68:.016 if green else power,70:.15*power if green else .02,
                           74:.026 if green else power,78:.03 if green else power,
                           80+j%4:power if green else .018})
        key(p.inputs['Emission Strength'],'default_value',sorted(events.items()))
    p=mat('fluorescent',(.81,1.,.793),.29,0,4.1)
    key(p.inputs['Emission Strength'],'default_value',[(f,(.75+.25*v)*4.1) for f,v in B.POWER_KEYS])

def bounds(d):
    return (X0,X1) if d%2==0 else (Z0,Z1)

def at(d,t,u,y):
    return ((t,y,Z0-u),(X1+u,y,t),(t,y,Z1+u),(X0-u,y,t))[d]

def run(batch,d,section,m,gap=.00068):
    lo,hi=bounds(d)
    rings=[ [at(d,lo-u+gap,u,y) for u,y in section],
            [at(d,hi+u-gap,u,y) for u,y in section] ]
    if d>=2:rings.reverse()
    batch.loft(rings,m)


def retaining_bead(b,d):
    profile=[(.018,-.079),(.020,-.09),(.022,Y0+.002),(.025,Y0),(.052,Y0),
             (.054,Y0+.002),(.055,Y0+.004),(.058,-.095),(.059,-.092),
             (.058,-.082),(.053,-.079),(.053,-.057),(.018,-.057)]
    if d:
        run(b,d,profile,'enamel')
        return
    # Split at both ends of each weep. The cutouts and the centre bar share
    # vertices so the small rolled chamfer runs continuously around the holes.
    n=len(profile)
    rings=[[(X0-u+.00068,y,Z0-u) for u,y in profile]]
    for x in WEEP_CENTRES:
        for xx in (x-.036,x+.036):
            rings.append([(xx,y,Z0-u) for u,y in profile])
    rings.append([(X1+u-.00068,y,Z0-u) for u,y in profile])
    first=len(b.f)
    b.loft(rings,'enamel')
    for i in reversed(range(len(WEEP_CENTRES))):
        x=WEEP_CENTRES[i]
        cut=first+(2*i+1)*n+3
        outer=b.f.pop(cut); b.mi.pop(cut); b.sm.pop(cut)
        # Upper left to lower left, then lower right and upper right.
        lip=[(-.022,.006),(-.026,.002),(-.026,-.002),(-.022,-.006),
             (.022,-.006),(.026,-.002),(.026,.002),(.022,.006)]
        inner=len(b.v)
        for depth in (0,.0079):
            b.v.extend((x+dx,Y0+depth,WEEP_HEIGHT+dz) for dx,dz in lip)
        for j in range(4):
            k=inner+2*j
            b.face((outer[j],k+1,k),'enamel')
            b.face((outer[j],outer[(j+1)%4],inner+(2*j+2)%8,k+1),'enamel')
        for j in range(8):
            k=inner+j; l=inner+(j+1)%8
            b.face((k,l,l+8,k+8),'debris' if j==3 else 'gunmetal')
        b.face(tuple(range(inner+8,inner+16)),'tar')

def casing():
    a=Batch('Thermal_break')
    b=Batch('Front_bead',.00056,2)
    g=Batch('Weatherseals')
    for d in range(4):
        # Base extrusion, outer skin and overlapping retaining cap.
        run(a,d,[(.007,YG+.011),(.015,YG-.03),(.027,Y0+.009),(.108,Y0+.014),
                 (DEPTH+.002,-.028),(DEPTH+.002,B.TRIM_STOP-.002),(.014,B.TRIM_STOP-.002)],'breaker',0)
        run(b,d,[(.059,-.080),(.064,-.089),(.101,-.089),(.107,-.085),(.108,-.074),
                 (.111,-.074),(.117,-.058),(.139,-.053),(.148,-.044),(.148,-.009),
                 (.14,-.006),(.059,-.006)],'olive')
        run(a,d,[(.115,-.012),(.15,-.012),(.152,B.FRONT+.002),(.114,B.FRONT+.002)],'rubber',0)
        retaining_bead(b,d)
        run(a,d,[(.054,-.093),(.062,-.093),(.065,-.087),(.06,-.073),(.054,-.073)],'tar',0)
        # Glass recess is built into the seals, including the 4 mm bite.
        extrude_seals(g,d)
        run(g,d,[(B.GLASS_BITE,YG-.001),(.011,YG-.001),(.011,YR+.016),(.002,YR+.015),
                 (0,YR+.003),(0,YR+.0001),(B.GLASS_BITE,YR+.0001)],'breaker',0)
    a.finish(); b.finish(); g.finish()
    l=Batch('Reveals',.0011,2)
    for d in (1,3):
        lo,hi=bounds(d)
        tip=B.RACK_X[0]-.003-X0 if d==3 else X1-B.AUX_X[1]-.011
        sec=[(.002,YR+.004),(.017,YR+.004),(.017,Y1),(-tip,Y1),(-tip,.148),
             (-.007,.043),(0,YR+.021)]
        l.loft([[at(d,t,u,y) for u,y in sec] for t in ((lo,hi) if d==1 else (hi,lo))],'zinc')
        l.box((at(d,ZC,DEPTH*.55,(Y1+.067)/2)),(DEPTH-.011,Y1-.067,H+DEPTH*2),'olive')
    for d in (0,2):
        run(l,d,[(.001,YR+.005),(.022,YR+.005),(.022,B.TRIM_STOP),
                 (.003,B.TRIM_STOP),(.001,YR+.02)],'gunmetal')
    l.finish()

def flashing():
    s=Batch('Drip_folds',.00165,1)
    f=B.SILL_FRONT; z=B.SILL_Z
    for idx,(sec,m) in enumerate([
        ([(f,z-.023),(f+.004,z-.048),(-.008,z-.048),(.005,z-.04),
          (.005,z-.008),(-.098,z),(-.162,z-.005),(f,z-.009)],'zinc'),
        ([(-.157,z-.04),(-.152,z-.064),(-.106,z-.087),(.003,z-.087),
          (.003,z-.04)],'olive'),
        ([(-.199,B.WIN_Z[1]-.015),(-.188,B.WIN_Z[1]-.014),(-.182,B.WIN_Z[1]+.012),
          (.002,B.WIN_Z[1]+.044),(.002,B.WIN_Z[1]+.061),(-.198,B.WIN_Z[1]+.024)],'zinc')]):
        xs=[B.WIN_X[0]-.043,B.WIN_X[1]+.043]
        if idx==0:
            xs[1:1]=[X0+.2+.01*i for i in range(30)]
        s.loft([[(x,y+(.012*lip_dent(x) if idx==0 and y<-.14 else 0),
                    h-(.006*lip_dent(x) if idx==0 and y<-.14 else 0))
                 for y,h in sec] for x in xs],m)
    s.finish()


def worklight_feeder():
    """The caged tube terminates on a small breaker beside the right post.
    Keep this loom out of the working space of the front controls."""
    a=Batch('Workstrip_feeder')
    c=Batch('Clip_blocks',.00092)
    x,y,z=B.CAB_LIGHT
    u=B.AUX_X[1]-.019
    top=B.RACK_Z[1]
    a.rod((x+.694,y-.012,z+.001),(x+.714,y-.012,z+.001),.0103,'gunmetal',12)
    a.rod((x+.706,y-.012,z+.001),(x+.719,y-.012,z+.001),.0081,'brass',6)
    a.path(curve4((x+.717,y-.012,z+.001),(x+.744,y-.01,z+.001),
            (u-.012,R-.153,top-.075),(u,R-.061,top-.059),16),.0051,'black',8)
    c.box((u,R-.032,top-.069),(.024,.042,.082),'breaker')
    c.box((u,R-.053,top-.087),(.017,.019,.027),'red')
    c.box((u,R-.064,top-.083),(.012,.004,.003),'chalk')
    rng=random.Random(RACK_SEED+83)
    # Black boot guards carry the two field inputs down the side channel.
    for j,m in enumerate(('black','ochre','breaker')):
        v=u-.008+j*.0075
        pts=[]
        for k in range(33):
            t=k/32
            pt=(v+.0024*sin(t*29+j),R-.047+.0033*cos(t*47+j)+.034*(k in (0,32)),
                top-.097-t*1.141)
            pts.append(pt)
        a.path(pts,.0046 if j!=1 else .0027,m,7)
    for j in range(7):
        h=top-.14-.177*j+rng.uniform(-.014,.018)
        c.box((u,R-.032,h),(.027,.038,.014),'gunmetal')
        c.box((u,R-.054,h),(.029,.006,.013),'slate')
        a.disc(u+.008,R-.056,h,.00362,.0031,'zinc',8)
        a.disc(u-.008,R-.056,h,.00362,.0031,'zinc',8)
    a.finish();c.finish()

def cabinet_light():
    x,y,z=B.CAB_LIGHT
    a=Batch('Worklight')
    a.box((x,y-.004,z+.026),(1.43,.041,.026),'enamel')
    a.rod((x-.66,y-.012,z+.002),(x+.66,y-.012,z+.002),.013,'fluorescent',24)
    for sign in (-1,1):
        a.box((x+sign*.679,y-.011,z+.01),(.044,.052,.05),'breaker')
    for i in range(STRIP_BARS):
        xx=x-.63+1.26*i/(STRIP_BARS-1)
        a.path([(xx,y-.033,z+.023),(xx,y-.033,z-.007),(xx,y-.026,z-.017),
                (xx,y+.003,z-.017),(xx,y+.009,z-.005),(xx,y+.009,z+.023)],.0017,'gunmetal',6)
    a.rod((x-.66,y-.032,z-.007),(x+.66,y-.032,z-.007),.0018,'zinc')
    a.finish()
    ld=bpy.data.lights.new('FRAME_LAMP_workstrip','AREA')
    o=link('LAMP_workstrip',ld)
    o.location=(x,y+.010,z-.024)
    o.rotation_euler=V((0,.244,-1)).to_track_quat('-Z','Y').to_euler()
    ld.shape='RECTANGLE'; ld.size=1.313; ld.size_y=.048
    ld.color=(.85,1.,.814)
    ld.cycles.max_bounces=1
    key(ld,'energy',[(f,STRIP_WATTS*(.75+.25*k)) for f,k in B.POWER_KEYS])


# -- The back line of communications equipment --------------------------------
# Keep each batch discrete so the bezels, wiring or lettering can be adjusted
# without touching any of the survey geometry.
MODULE_FINISH={
 'air':('gunmetal','slate','olive','breaker'),
 'patch':('navy','black','black','slate'),
 'supply':('ivory','olive'),
 'comb':('slate','gunmetal'),
 'fibre':('aqua','navy','navy'),
 'channel':('slate','buff','slate'),
 'monitor':('breaker','buff'),
 'clock':('enamel','slate')}
MODULE_NAME={'air':'HX','patch':'DATA','supply':'DC','comb':'FEED','fibre':'LINK',
             'channel':'RX','monitor':'CTRL','clock':'REF'}

def label(text,x,y,z,h,m,a=0,scale=1.):
    data=bpy.data.curves.new(PREFIX+'Type_'+text,'FONT')
    data.body=text
    data.align_x='CENTER'; data.align_y='CENTER'
    data.size=h*1.41
    data.space_character=1.08
    data.resolution_u=5 if x<1.15 and z<1.46 else 2
    data.materials.append(M[m])
    ob=link('Legend_'+text,data)
    ob.location=(x,y,z)
    ob.rotation_euler=(pi*.5,a,0)
    ob.scale.x=scale
    return ob

def tag(a,x,y,z,code,width=.065,torn=False,ang=0):
    h=.0092
    if torn:
        # Die-cut paper tape with the torn right edge lifted from the base.
        left=width*-.5; right=-left
        rng=random.Random(RACK_SEED+int(z*1000))
        edge=[(right-.007,-h)]
        for j in range(22):
            v=-h+j*2*h/21
            u=right-.00172-.00109*sin(j*.617+z*72)-rng.uniform(-.00072,.00161)
            edge.append((u,v))
        edge.append((right-.007,h))
        def loc(u,v,w):
            return (x+u*cos(ang)+v*sin(ang),y-w-.0025*max(0,(u-right+.007)/.007),z+v*cos(ang)-u*sin(ang))
        a.box(loc(-.00345,0,0),(width-.0069,.00135,2*h),'chalk',ang)
        a.loft([[loc(u,v,offset) for u,v in edge] for offset in [-.0004,.00063]],'chalk')
        for u,v in edge[2:-2:2]:
            a.path([loc(u-.0005,v,.00041),loc(u+.00051,v+.00011,.00042),
                    loc(u+rng.uniform(.00094,.00181),v+.00053,.00015)],.00012,'ivory',4)
    else:
        a.box((x,y,z),(width,.0015,2*h),'ivory',ang)
    label(code,x-.001,y-.00104,z,.0103,'black',ang,.91)

# The auxiliary voltmeters sample more slowly than the moving-coil instrument.
# Each segment shares a keyed emission channel with others with the same history.
BUS_READINGS=((1,'482'),(28,'483'),(45,'482'),(67,'471'),(71,'394'),
              (77,'419'),(83,'466'),(89,'485'),(98,'482'),(120,'482'))
SEGMENTS=['abcdef','bc','abdeg','abcdg','bcfg','acdfg','acdefg','abc','abcdefg','abcdfg']
def digit_light(pos,index,lit):
    ch='abcdefg'[index]
    active=[ch in SEGMENTS[int(digits[pos])] for frame,digits in BUS_READINGS]
    if all(active):return lit
    if not any(active):return 'unlit'
    name='readback_'+lit+'_'+''.join(str(int(b)) for b in active)
    if name not in M:
        rgb=(.236,.76,.457) if lit=='phosphor' else (1.,.277,.031)
        p=mat(name,rgb,.33,0,2.12)
        p.inputs['Base Color'].default_value=(.028,.044,.037,1)
        values=[]
        for i,(f,_) in enumerate(BUS_READINGS):
            if i:values.append((f-1,2.17 if active[i-1] else 0.))
            values.append((f,2.17 if active[i] else 0.))
        key(p.inputs['Emission Strength'],'default_value',values)
    return name

def seven_segment(a,x,y,z,digits,size,lit,live=False):
    length=len(digits.replace('.',''))
    pos=x-(length-1)*.412*size
    number=0
    for digit in digits:
        if digit=='.':
            a.disc(pos-size*.425,y,z-size*.467,size*.057,.00029,lit,16)
            continue
        for ix,(dx,dz,ver) in enumerate(((0,.5,0),(.27,.25,1),(.27,-.25,1),
                              (0,-.5,0),(-.27,-.25,1),(-.27,.25,1),(0,0,0))):
            if live:m=digit_light(number,ix,lit)
            else:m=lit if 'abcdefg'[ix] in SEGMENTS[int(digit)] else 'unlit'
            # 7-degree slant, diamond cut ends and a narrow insulating gap.
            edge=[(-.24 if ver else -.263,0),(-.182,-.046),(.182,-.046),
                  (.24 if ver else .263,0),(.182,.046),(-.182,.046)]
            def coord(u,v,depth):
                if ver:u,v=-v,u
                return pos+size*(u+dx+.106*(dz+v)),y-depth,z+size*(dz+v)
            a.loft([[coord(u,v,d) for u,v in edge] for d in (-.00018,.00028)],m)
        number+=1
        pos+=.824*size

def fuse_cap(a,x,z,angle,code):
    lathe(a,x,R,z,[(.015,-.0004),(.015,.0024),(.0144,.0032),(.0131,.0037),(.0129,.0031)],
        ['breaker','gunmetal','bright','slate','tar'],28)
    # Phenolic knurling, turned nose, recessed coin slot and a fine witness line.
    profile=lambda i: .01223 if i%2 else .01162
    lathe(a,x,R,z,[(.0115,.002),(profile,.005),(profile,.0124),(.0113,.0135),(.0102,.0141),(.0097,.01367)],
          ['black','breaker','gunmetal','breaker','gunmetal','breaker'],64)
    a.box((x,R-.01374,z),(.016,.00033,.0038),'tar',angle)
    a.box((x+.00071*sin(angle),R-.014,z+.00071*cos(angle)),(.015,.00021,.0015),'slate',angle)
    a.box((x-.007*cos(angle),R-.01412,z+.007*sin(angle)),(.0037,.00039,.0022),'chalk',angle)
    pts=[(x+.0175*cos(1.18+j*.119),R-.00051,z+.0175*sin(1.18+j*.119)) for j in range(17)]
    a.path(pts,.00047,'black',4)
    a.box((x-.017,R-.0006,z),(.003,.00032,.0014),'black',-.807)
    label(code,x+.026,R-.00047,z-.009,.00442,'black',0,.83)

def lens(a,x,y,z,m,r):
    rings=[(1.55,-.0006),(1.55,.0014),(1.47,.0023),(1.28,.0026),(1.15,.0022),
           (1.12,.0034),(.985,.0041),(.929,.0037),(.912,.0054),(.843,.0062),(.646,.0074),(.366,.00794)]
    lathe(a,x,y,z,[(k*r,v) for k,v in rings],['black','zinc','bright','gunmetal','breaker',
         'gunmetal','black',m,m,m,m,m],24)

def front_vent(a,u,v,h,y):
    # Raised perforated metal screen inside the lower return, rolled leading edges.
    for k in range(30):
        xx=u-.0406+k*.0028
        a.box((xx,y-.00321,v),(.00062,.00086,h*.93),'slate')
    for k in range(23):
        zz=v-.041+k*.0036
        a.box((u,y-.00346,zz),(.082,.00068,.00068),'gunmetal')
    for row in range(5):
        zz=v-h*.37+row*h*.74/4
        sec=[(y-.011,zz+.0018),(y-.0092,zz+.00087),(y-.003,zz+.0059),
             (y+.001,zz+.0062),(y+.001,zz+.008),(y-.004,zz+.0077),(y-.0107,zz+.0023)]
        a.loft([[(x,yy,z) for yy,z in sec] for x in (u-.041,u+.041)],'gunmetal')
        a.rod((u-.041,y-.0103,zz+.0016),(u+.041,y-.0103,zz+.0016),.00069,'slate',6)
    for dx in (-.041,.041):
        for dz in (-.041,.041):
            a.disc(u+dx,y-.005,v+dz,.00282,.0023,'zinc',14)
            a.box((u+dx,y-.00749,v+dz),(.0036,.0005,.00071),'black',dx*231+dz*17)

def status_module(a,x,z):
    # Lightly abraded smoked acrylic border, four corner clips and a faded legend.
    a.box((x,R-.0135,z+.020),(.077,.002,.0017),'slate')
    a.box((x,R-.0134,z-.020),(.077,.002,.0017),'gunmetal')
    for sign in (-1,1):
        xx=x+.0395*sign
        a.box((xx,R-.0134,z),(.0022,.002,.041),'gunmetal')
        for side in (-1,1):
            a.disc(xx,R-.0143,z+.017*side,.00158,.00081,'bright',12)
    label('BAT',x-.032,R-.01354,z+.011,.0036,'chalk')
    label('DC',x-.032,R-.01354,z+.0051,.0036,'chalk')
    label('V',x+.032,R-.0129,z-.008,.0069,'chalk')

def curve4(p0,p1,p2,p3,n):
    a,b,c,d=map(V,(p0,p1,p2,p3))
    pts=[]
    for i in range(n+1):
        t=i/n; s=1-t
        pts.append(tuple(a*(s**3)+b*(3*s*s*t)+c*(3*t*t*s)+d*t**3))
    return pts

# Additional slack in m at the centre of each lead. These offsets separate the
# crossing loops in depth without changing the outlet pattern.
LOOP_DEPTH=(0,0,.010,-.026,-.010,0,0,0,0,-.015,0,0,0,0,-.015,.003,.01,0,0,.015)
def strain_relief(a,x,y,z,m):
    # Press tab, mould seam and the annular concertina at the jacket transition.
    a.box((x,y-.017,z+.0091),(.0069,.021,.00168),'ivory')
    a.box((x,y-.026,z+.0101),(.008,.005,.003),m)
    a.box((x,y-.018,z-.0079),(.0162,.014,.0021),'breaker')
    for sign in (-1,1):
        a.box((x+sign*.00896,y-.021,z+.0004),(.00085,.014,.0019),'slate')
        for h in range(4):
            a.box((x+sign*.0092,y-.015-.003*h,z),(.00086,.0013,.0147),m)
    for k in range(5):
        d=.029+k*.0031
        a.disc(x,y-d,z,.0085-k*.00059,.00168,m,10)
    a.disc(x,y-.043,z,.00582,.00146,'breaker',16)
    a.disc(x,y-.044,z,.00571,.00121,m,16)

def loop_marker(a,path,j,loose):
    sleeve='chalk' if not loose else 'ochre'
    a.path(path[2:5],.00555,sleeve,8)
    # Hang the numbered tab from the upper tangent of its crimp.
    if not j%4:
        x,y,z=path[3]
        rot=(-.28,.27,-.11,.34,-.13)[j//4]
        dx=-.0091
        dz=-dx*sin(rot)
        a.box((x+dx,y-.0038,z+dz),(.0228,.0011,.0126),'ivory',rot)
        a.box((x+dx-.005,y-.00451,z+dz+.005*sin(rot)),(.001,.00047,.012),'blue' if j!=8 else 'red',rot)
        label('P'+str(j+1),x+dx-.00021,y-.00462,z+dz,.0051,'tar',rot,.84)

def fibre_socket(a,x,z,side):
    # Dust shutters over a pair of recessed optical jacks.
    y=R-.022
    a.box((x,y,z),(.023,.014,.022),'jade' if side<0 else 'blue')
    a.box((x,y-.007,z),(.019,.004,.017),'black')
    a.box((x,y-.009,z-.0005),(.013,.0013,.012),'breaker')
    a.box((x,y-.0102,z-.002),(.009,.0015,.0012),'slate')
    a.rod((x-.009,y-.0101,z+.0064),(x+.009,y-.0101,z+.0064),.00124,'slate',10)
    for sign in (-1,1):
        a.box((x+sign*.0095,y-.009,z),(.0017,.003,.016),'gunmetal')
        a.disc(x+sign*.0075,y-.011,z+.0063,.00153,.00152,'bright',10)
    a.path([(x-.008,y-.005,z-.008),(x-.008,y-.012,z-.012),
            (x-.006,y-.014,z-.0145),(x+.006,y-.014,z-.0145),
            (x+.008,y-.012,z-.012),(x+.008,y-.005,z-.008)],.00085,'zinc',6)

def patch_trim(a,path,j):
    """Spiral tape, write-on sleeves and old wire ties on service loops."""
    if j not in (1,3,5,6,7,10,11,12,13,16,17,19):return
    idx=(8,15,6,17)[j%4]
    v=V(path[idx]); u=V(path[idx+1])
    d=(u-v).normalized()
    m=['ochre','ivory','black','aqua','red'][j%5]
    for h,w,colour in [(-.006,.0038,'black'),(.002,.011,m),(.009,.0024,'ivory')]:
        a.rod(v+d*(h-w*.5),v+d*(h+w*.5),.00591,colour,8)
    if j in (5,10,13,16):
        x,y,z=v
        ang=(.207,-.22,.12,-.15)[(5,10,13,16).index(j)]
        a.box((x-.008,y-.0048,z),(.032,.0015,.015),'ochre_paper' if j==10 else 'ivory',ang)
        a.box((x-.021,y-.00561,z+.013*sin(ang)),(.003,.00057,.014),'red',ang)
        label(('TX','B4','3','01')[(5,10,13,16).index(j)],x-.008,y-.00581,z,.0081,'graphite',ang,.92)


def optical_loop(a,x,z,idx):
    # A short optical loopback and two replacement jumpers on the LINK modules.
    z-=.011
    j,k=((0,1),(4,7),(1,6))[idx]
    dx=lambda i:x-.129+.087*(i//2)+(.015 if i%2 else -.015)
    u,v=dx(j),dx(k)
    col=('ochre','aqua','ivory')[idx]
    for i,xx in enumerate((u,v)):
        a.box((xx,R-.036,z),(.0129,.018,.0115),'blue' if idx!=1 else 'jade')
        a.disc(xx,R-.042,z,.0057,.0113,'black',10)
        for h in (.044,.047,.05):
            a.disc(xx,R-h,z,.00612,.00141,col,9)
    depth=(.076,.092,.089)[idx]
    h=(.027,.056,.069)[idx]
    m=(u+v)*.5+.009*idx
    mid=(m,R-depth,z-h)
    path=curve4((u,R-.053,z),(u,R-depth+.003,z-.001),(u-.01,R-depth,z-h),mid,11)
    path+=curve4(mid,(v+.013,R-depth-.004,z-h),(v,R-depth,z-.007),(v,R-.053,z),11)[1:]
    a.path(path,.00282 if not idx else .00382,col,7)
    a.path(path[4:7],.00434 if not idx else .0052,'chalk' if idx<2 else 'ochre',8)
    if idx==0:
        x0,y0,z0=path[12]
        a.path(path[11:14],.00347,'black',8)
        a.box((x0,y0-.0036,z0),(.0015,.0023,.003),'gunmetal',.09)


def return_test(a,x,z):
    # One hand-written replacement fuse legend taped on diagonally beside F1.
    u=x-.134; v=z-.059
    ang=-.152
    a.box((u,R-.00081,v),(.033,.00122,.014),'ochre_paper',ang)
    a.box((u-.0137,R-.0015,v-.0021),(.00275,.00034,.014),'oxide',ang)
    for seq in [ [(-3,4),(-8,3),(-8,-.6),(-5,.35),(-4,-2),(-6,-3.45),(-9,-3.1)],
                 [(1,-3.4),(3,2),(4.5,3.7),(7,-3.38)],[(2,-1.2),(5.8,-1)],
                 [(8,-3.5),(11,3.1)]]:
        a.path([(u+.001*(dx+dy*ang),R-.00158,v+.001*(dy-dx*ang)) for dx,dy in seq],
               .00048,'graphite',4)
    # Rubber rings on the painted handle. Tarnished collars under its feet.
    for k in (-1,1):
        xx=x-.162
        a.disc(xx,R,z+.037*k,.0091,.00422,'gunmetal',14)
        a.disc(xx,R-.004,z+.037*k,.00719,.0037,'zinc',14)
        for i in range(3):
            d=(.024-.00251*i)*k
            a.rod((xx,R-.042,z+d),(xx,R-.042,z+d-.00168),.0071,
                  'brass' if i==1 else 'slate',12)


def field_test_tag(a,x,z):
    # Paper folded over a tie in the larger service bay. A thin card fills
    # one edge of the otherwise empty slot without masking its dark interior.
    u=x+.158; v=z+.036
    a.disc(u,R+.069,v,.011,.076,'black',9)
    a.disc(u,R-.004,v,.008,.009,'zinc',9)
    a.path([(u-.003,R-.012,v),(u-.013,R-.027,v-.007),
        (u-.022,R-.033,v-.032),(u-.007,R-.035,v-.041),
        (u+.004,R-.028,v-.018),(u+.004,R-.012,v)],.00161,'chalk',5)
    xx=u-.014; zz=v-.083; y=R-.031; rot=.119
    a.box((xx,y,zz),(.056,.002,.098),'test_paper',rot)
    a.box((xx-.004,y-.0017,zz-.036),(.054,.001,.014),'oxide',rot)
    a.disc(xx+.0046,y-.001,zz+.036,.0065,.0013,'brass',9)
    a.disc(xx+.0046,y-.002,zz+.036,.0036,.001,'breaker',9)
    label('RX 2',xx+.002,y-.00142,zz+.016,.012,'graphite',rot,.88)
    for j in range(3):
        a.box((xx-.0009*j,y-.00131,zz-.002-j*.007),(.041-.007*(j==1),.00033,.002),'stamp',rot)


def maintenance_check(a,x,z):
    # Two panel-mount pilots on the upper clock. The service counter gives
    # one pulse per second even through the supply dip.
    p=mat('tick',(.092,.774,.375),.22,0,3.4)
    p.inputs['Base Color'].default_value=(.012,.092,.062,1.)
    key(p.inputs['Emission Strength'],'default_value',[(k+d,w) for k in range(-11,121,24)
                    for d,w in ((0,.04),(1,4.4),(7,4.2),(8,.03))])
    for j,m in enumerate(('tick','bus21')):
        xx=x-.04+j*.029
        a.disc(xx,R-.0003,z,.0125,.0052,'zinc' if j==0 else 'brass',10)
        a.disc(xx,R-.0054,z,.00954,.003,'black',12)
        a.rod((xx,R-.007,z),(xx,R-.013,z),.0078,m,12,.006)
    label('1 PPS',x+.019,R-.00086,z,.009,'chalk',0,.92)


def dust_lip(a,u,v,h,y):
    rng=random.Random(RACK_SEED+447)
    for i in range(21):
        z=v-h*.37+h*.74*rng.randint(0,4)/4
        x=u+rng.uniform(-.039,.029)
        dz=rng.uniform(-.006,.001)
        a.path([(x+k*.002,y-.01022+.00121*cos(k*.81),z+.002+dz*k/5+.00069*sin(k*1.41+i))
                for k in range(6)],[.00014,.00032,.00054,.000318,.00027,.00006],
                rng.choice(['buff','undercoat','primer','debris','slate']),3)


class Rear:
    """Panel face at R. All service loops bend out into the access space."""
    def __init__(self):
        self.rand=random.Random(RACK_SEED)
        self.count={}
        self.led=0
        self.sockets=[]
        self.b=Batch('Rack_shells',.00145)
        self.a=Batch('Rack_fittings')
        self.c=Batch('Rack_inserts',.00083)
        self.d=Batch('Rack_beacons')
        self.e=Batch('Cable_plant')
        self.f=Batch('Port_markings')
    def bay(self,i):
        a,b=self.a,self.b
        x=B.AUX_X[i]+(.215 if i==0 else -.215)
        h=B.RACK_Z[1]-B.RACK_Z[0]
        z=B.RACK_Z[0]+h*.5
        b.box((x,R+.429,z),(.427,.311,h),'breaker')
        for dz in (-1,1):
            b.box((x,R+.145,z+dz*(h/2-.012)),(.421,.305,.022),'gunmetal')
        for sign in (-1,1):
            xx=x+sign*.203
            b.box((xx,R+.166,z),(.021,.364,h),'gunmetal')
            b.box((xx-sign*.008,R-.009,z),(.021,.013,h-.012),'zinc')
            b.box((xx+sign*.009,R-.014,z),(.006,.008,h-.002),'slate')
            for j in range(30):
                a.box((xx-sign*.006,R-.016,B.RACK_Z[0]+.048+j*RACK_UNIT),(.008,.002,.013),'black')
        low=B.RACK_Z[0]+.026
        for j,(typ,units) in enumerate(BAYS[i]):
            ht=units*RACK_UNIT; z=low+ht*.5; low+=ht
            if typ=='open':
                self.vacancy(x,z,ht)
                continue
            self.module(x,z+self.rand.uniform(-.0007,.0007),ht,typ)
    def vacancy(self,x,z,ht):
        a=self.a
        a.box((x,R+.16,z),(.386,.108,ht-.012),'gunmetal')
        if ht>.052:field_test_tag(a,x,z)
        for i in range(7):
            dx=self.rand.uniform(-.167,.132)
            a.path(curve4((x+dx,R+.053,z+ht*.5),(x+dx+.01,R+.012,z-ht*.55),
                (x+dx+.032,R+.02,z-ht*.53),(x+dx+.04,R+.046,z-ht*.5),7),
                .0037,self.rand.choice(['red','black','ochre','breaker']),6)
    def module(self,x,z,ht,typ):
        i=self.count.get(typ,0)
        self.count[typ]=i+1
        m=MODULE_FINISH[typ][i]
        a,b=self.a,self.b
        if typ=='channel' and i>0:
            # Two independent half-width receiver/transmitter plug-ins with
            # dissimilar faceplates, fastened to a shared centre mounting strip.
            for sign in (-1,1):
                u=x+sign*.0975
                face=m if sign<0 else ('navy' if i==1 else 'aqua')
                b.box((u,R+.154,z),(.179,.287,ht-.008),'breaker')
                b.box((u,R+.006,z),(.188,.0125,ht-.004),face)
                for j in range(2):
                    xx=x+sign*(.023+j*.018)
                    a.disc(xx,R-.00004,z+ht*.5-.013,.0049,.004,'gunmetal',10)
                    a.disc(xx,R-.003,z+ht*.5-.013,.0031,.003,'brass',8)
            b.box((x,R+.024,z),(.006,.063,ht-.006),'slate')
            for sign in (-1,1):
                a.disc(x,R-.006,z+sign*(ht*.5-.012),.0041,.005,'bright',8)
                a.box((x,R-.011,z+sign*(ht*.5-.012)),(.006,.0006,.0014),'black',i*.71)
            tag(self.f,x+.117,R-.00093,z+ht*.5-.0155,'TX '+str(i+1),.064,False,.014*i)
        else:
            b.box((x,R+.154,z),(.372,.287,ht-.008),'breaker')
            b.box((x,R+.006,z),(.383,.0125,ht-.004),m)
        for sign in (-1,1):
            xx=x+sign*.184
            a.box((xx,R-.001,z),(.016,.006,ht-.006),'slate' if i%3 else 'zinc')
            for side in (-1,1):
                zz=z+side*(ht/2-.015)
                a.disc(xx,R-.003,zz,.0068,.0031,'black',10)
                a.disc(xx,R-.005,zz,.0055,.0038,'bright' if self.rand.random()<.15 else 'gunmetal',8)
                a.box((xx,R-.00885,zz),(.007,.0006,.0015),'black',self.rand.uniform(-pi,pi))
            if ht>.118 and typ not in ('comb','channel'):
                u=x+sign*.162
                a.path([(u,R+.002,z-.037),(u,R-.032,z-.037),(u,R-.042,z-.031),
                        (u,R-.042,z+.031),(u,R-.032,z+.037),(u,R+.002,z+.037)],.0055,'zinc',8)
                a.rod((u,R-.042,z-.026),(u,R-.042,z+.026),.0066,'breaker',8)
        if typ!='patch':
            tag(self.f,x-.118,R-.00093,z+ht*.5-.0155,MODULE_NAME[typ]+' '+str(i+1),.064,
                (typ,i) in TORN_TAPE,self.rand.uniform(-.039,.034))
        getattr(self,typ)(x,z,ht,i)
    def pilot(self,x,z,r=.0065,y=R-.003,idx=None,square=False):
        j=self.led; self.led+=1
        channel=(j*5+j//5)%LED_CHANNELS if idx is None else idx%LED_CHANNELS
        m='jade' if j in PILOTS_OUT else 'bus%02d'%channel
        if j in (9,31,83,132,183,202):square=False
        if j%8==3:r*=1.19
        if j%9==2:r*=.86
        a=self.d
        if z<1.28 and x<1.14 and not square:
            lens(a,x,R,z,m,r)
        elif square and x<1.18 and z<1.45:
            squared_pilot(a,x,y,z,r,m)
        elif square:
            a.box((x,y-.002,z),(r*2.68,.008,r*2.6),'black')
            a.box((x,y-.006,z),(r*1.97,.003,r*1.85),m)
        else:
            a.disc(x,y+.001,z,r*1.38,.005,'gunmetal',9)
            a.rod((x,y-.0038,z),(x,y-.008,z),r,m,10,r*.83)
    def air(self,x,z,ht,i):
        a=self.a
        # Slotted, bent-out ventilation fins over a black fibre pad.
        y=R-.002
        for bank in range(VENT_BANKS):
            u=x-.099+bank*.1
            v=z-.006 if bank==0 else z
            h=ht-(.046 if bank==0 else .03)
            self.c.box((u,y,v),(.091,.006,h),'breaker')
            near=i==0 and bank==0
            if near:
                front_vent(a,u,v,h,y)
                dust_lip(a,u,v,h,y)
            rows=(6 if i==2 else 5) if ht>.10 else (3 if i==3 else 4)
            if not near:
                for col in range(10):
                    a.box((u-.039+col*.00854,y-.0035,v),(.00091,.0009,h*.89),'gunmetal')
                for row in range(rows):
                    zz=v-h*.37+row*h*.74/(rows-1)
                    # A bent louvre over a strip of the recessed filter mat.
                    lip=[(y-.010,zz+.0004),(y-.0082,zz-.0004),(y-.002,zz+.0048),
                         (y-.002,zz+.0069),(y-.004,zz+.0064),(y-.010,zz+.0021)]
                    a.loft([[(xx,yy,hh) for yy,hh in lip] for xx in
                         (u-.042,u+.042)],'slate' if i else 'gunmetal')
                a.box((u+.042,y-.006,v),(.002,.008,h),'gunmetal')
            a.box((u-.042,y-.005,v),(.002,.004,h),'zinc')
    def patch(self,x,z,ht,i):
        a=self.a
        row=[]
        self.c.box((x,R-.002,z-.009),(.337,.006,.036),'breaker')
        for k in range(PORTS_PER_PATCH):
            xx=x-.145+.025*k+.0075*(k//4)
            v=z-.009
            a.box((xx,R-.006,v),(.021,.006,.024),'zinc' if i<3 else 'navy')
            a.box((xx,R-.009,v),(.016,.002,.017),'tar')
            a.box((xx,R-.01,v-.005),(.013,.002,.0027),'brass')
            row.append((xx,R-.01,v))
            self.pilot(xx,z+.016,.00398,R-.001,(k+i*7)%26,True)
        self.sockets.append(row)
        for j,group in enumerate(['01-04','05-08','09-12']):
            tag(self.f,x-.1075+j*.1075,R-.001,z+.0305,group,.074,(i,j) in ((0,0),(3,1)),.039*sin(3*i+j+.4))
    def cable(self,start,end,m,j):
        a=self.e
        s,t=V(start),V(end)
        for k in (s,t):
            x,y,z=k
            if j<7 and x<1.2:strain_relief(a,x,y,z,m)
            a.box((x,y-.006,z),(.015,.018,.014),'ivory' if j%3 else 'slate')
            (self.c if j<7 and x<1.2 else a).box((x,y-.021,z),(.018,.018,.017),m)
            a.rod((x,y-.029,z),(x,y-.046,z),.0075,m,8,.0048)
            a.box((x,y-.013,z+.007),(.008,.018,.004),'chalk')
            for dy in (.035,.039):
                a.disc(x,y-dy,z,.0062,.002,'breaker' if j%3==0 else m,8)
        s.y-=.045; t.y-=.045
        # A hanging U bend, with longer service slack on three field replacements.
        loose=j in LOOSE_LOOPS
        sign=1 if t.x>s.x else -1
        dy=self.rand.uniform(.065,.135)+.041*loose
        dz=self.rand.uniform(.047,.104)+.111*loose
        low=V(((s.x+t.x)*.5+self.rand.uniform(-.047,.037),s.y-dy,min(s.z,t.z)-dz))
        ctl=V((sign*max(.032,abs(t.x-s.x)*.37),-.006,-.003))
        path=curve4(s,s+V((0,-dy*.61,-.002)),low-ctl,low,11)[:-1]
        path+=curve4(low,low+ctl,t+V((.002,-dy*.63,-.003)),t,12)
        for i,(x,y,z) in enumerate(path):
            k=sin(pi*i/(len(path)-1))
            path[i]=(x-.022*k if j==3 else x,y+LOOP_DEPTH[j]*k**1.3,z)
        a.path(path,.0045 if j%5 else .0036,m,9 if j<6 else 7)
        patch_trim(a,path,j)
        if j%2==0 or loose:
            loop_marker(a,path,j,loose)
    def harness(self):
        # Two local fields and several inter-bay links. Each plug has a unique socket.
        pairs=[(0,0,0,4),(0,2,0,6),(0,1,0,7),(0,5,0,9),(0,3,1,0),
               (0,10,1,4),(0,11,2,0),(1,1,1,5),(1,2,1,6),(1,3,1,7),
               (1,9,3,0),(1,8,2,2),(1,11,3,1),(2,1,2,5),(2,3,2,8),
               (2,6,2,10),(2,7,3,8),(3,2,3,10),(3,4,3,7),(3,5,3,9)]
        colors=['blue','aqua','blue','ochre','breaker','blue','ochre','red','red','black',
                'ivory','blue','blue','black','aqua','aqua','ochre','blue','black','black']
        for j,(u,i,v,k) in enumerate(pairs[:PATCH_LEADS]):
            self.cable(self.sockets[u][i],self.sockets[v][k],colors[j],j)
    def toggle(self,x,z,m,up=True):
        self.c.box((x,R-.003,z),(.027,.011,.048),'breaker')
        self.a.box((x,R-.012,z+.004*(1 if up else -1)),(.019,.011,.031),m)
        self.a.box((x,R-.018,z+.009*(1 if up else -1)),(.014,.002,.004),'ivory')
    def comb(self,x,z,ht,i):
        for j in range(8):
            xx=x-.14+.04*j
            if j in (2,6):
                self.a.box((xx,R-.0074,z-.035),(.034,.004,.009),'ochre' if i else 'oxide',.12)
            self.c.box((xx,R-.005,z-.014),(.038,.017,.078),'buff' if i else 'ivory')
            self.a.box((xx,R-.013,z-.01),(.026,.004,.025),'tar')
            self.a.box((xx,R-.023,z-.01-.008*(j==5)),(.023,.022,.017),'red' if j==0 else 'ivory' if j==5 and i else 'gunmetal')
            self.a.disc(xx,R-.013,z-.038,.005,.003,'brass',8)
            self.pilot(xx,z+.011,.0049,R-.014,j+i*3,True)
        self.a.box((x+.057,R-.005,z+.039),(.201,.012,.012),'breaker')
        for j in range(4):self.pilot(x+.004+j*.043,z+.039,.0047,R-.012,18+j*2)
    def fibre(self,x,z,ht,i):
        a=self.a
        for j in range(4):
            xx=x-.129+j*.087
            self.c.box((xx,R-.003,z-.009),(.074,.009,.047),'gunmetal')
            for side in (-1,1):
                u=xx+side*.015
                a.box((u,R-.011,z-.011),(.026,.018,.023),'zinc')
                if i==0 and j<2:
                    fibre_socket(a,u,z-.011,side)
                else:
                    a.box((u,R-.021,z-.011),(.022,.013,.018),'blue' if j%3 else 'jade')
                    a.box((u,R-.028,z-.011),(.014,.003,.009),'black')
                self.pilot(u,z+.008,.0037,R-.008,4*j+i+(side>0),True)
            self.pilot(xx+.041,z+.028,.0057,R-.002,18+j+i)
        a.box((x+.079,R-.003,z+.028),(.047,.007,.012),'black')
        optical_loop(self.e,x,z,i)
    def channel(self,x,z,ht,i):
        a=self.a
        for j in range(CARDS_PER_BANK):
            tx=i>0 and j>=4
            xx=x-.143+j*.041+((.005 if tx else -.006) if i else 0)
            finish={(1,5):'aqua',(1,1):'navy',(2,2):'slate',(0,6):'buff'}.get((i,j),'gunmetal' if tx else 'breaker')
            self.c.box((xx,R-.003,z-.007),(.038,.008,ht-.032),finish)
            for k in range(3):
                self.pilot(xx-.008,z+ht*.5-.032-k*.0125,.0047,R-.008,
                           j+2*i if k==0 else (j+k*7+i+int(tx)*4)%LED_CHANNELS,True)
            a.box((xx+.009,R-.012,z-.012),(.008,.013,ht-.048),'zinc' if (i+j)%5 else 'brass')
            a.box((xx+.01,R-.017,z+ht*.5-.033),(.012,.009,.017),'red' if j==4 else ('ivory' if tx else 'blue'))
    def display(self,x,z,digits,h,m):
        w=h*len(digits.replace('.',''))*.82+.03
        self.c.box((x,R-.004,z),(w,.014,h+.032),'breaker')
        self.a.box((x,R-.011,z),(w-.011,.003,h+.019),'black')
        seven_segment(self.a,x,R-.01271,z,digits,h,m,digits in ('48.2','48.5','48.6'))
        if digits=='48.2':
            status_module(self.a,x,z)
            readable_details(self.a,x,z)
    def monitor(self,x,z,ht,i):
        self.display(x-.053,z-.006,'48.6' if not i else '13.2',.038,'phosphor')
        for j in range(4):
            for k in range(3):
                self.pilot(x+.047+.026*j,z+.024-k*.027,.0071,R-.002,(4*j+2*k+i*11)%28,True)
        for j in range(3):
            self.a.box((x-.087+j*.038,R-.003,z-.048),(.027,.011,.012),'slate')
        label('DC BUS' if not i else 'LOAD',x+.078,R-.001,z+ht*.5-.016,.013,'chalk' if not i else 'tar')
    def clock(self,x,z,ht,i):
        self.display(x+.014,z-.007,'10.00' if not i else '12.80',.023,'orange')
        if i:maintenance_check(self.a,x-.072,z+.020)
        for k in range(2):
            xx=x-.133+k*.05
            self.a.disc(xx,R+.001,z-.012,.017,.008,'gunmetal',6)
            self.a.disc(xx,R-.007,z-.012,.013,.017,'bright',12)
            self.a.disc(xx,R-.024,z-.012,.009,.001,'black',10)
            self.a.disc(xx,R-.024,z-.012,.003,.007,'brass',7)
            for row in range(3):
                self.pilot(x+.098+k*.032,z-.024+row*.024,.0064,R-.003,row+14*k+2*i)
    def supply(self,x,z,ht,i):
        a=self.a
        # This is the sliver at the extreme right of S3.
        self.display(x-.078,z+.022,'48.2' if i==0 else '48.5',.0243,'orange' if i else 'phosphor')
        label('V',x-.018,R-.0005,z+.014,.014,'black')
        if not i:
            calibration(a,x-.071,z+.0664)
            return_test(a,x,z)
        for j in range(4):
            xx=x-.114+j*.031
            self.pilot(xx,z-.029,.0059,R-.002,[6,4,19,2][j]+i)
        for j in range(3):
            self.toggle(x+.036+.038*j,z+.023,['red','black','gunmetal'][j],j!=2 or i==1)
        for j in range(6):
            a.box((x+.078,R-.001,z-.024-.008*j),(.115,.003,.0043),'tar')
        for j in range(2):
            xx=x-.097+j*.055
            if i==0:
                fuse_cap(a,xx,z-.059,self.rand.uniform(0,pi),'F'+str(j+1))
                pitting(a,xx,z-.059)
                continue
            a.disc(xx,R+.0002,z-.059,.015,.007,'gunmetal',16)
            a.disc(xx,R-.007,z-.059,.012,.006,'breaker',16)
            a.box((xx,R-.013,z-.059),(.015,.002,.0028),'zinc',self.rand.uniform(0,pi))
        label('48 V   /   6 A',x+.072,R-.001,z+.063,.013,'tar')
        for j,text in enumerate(('OUT','LIM','RES','ON')):
            label(text,x-.114+j*.031,R-.0004,z-.01475,.00635,'tar',scale=.93)
    def finish(self):
        for a in (self.a,self.b,self.c,self.d,self.e,self.f):
            a.finish()

def auxiliary():
    mat('unlit',(.024,.05,.042),.35)
    mat('phosphor',(.27,.87,.54),.23,0,2.04)
    mat('orange',(1.,.265,.035),.23,0,2.46)
    rear=Rear()
    for i in range(len(BAYS)):
        rear.bay(i)
    rear.harness()
    rear.finish()

def lathe(a,x,y,z,sections,m,n=16,angle=0):
    """Profile is pairs (radius, projection), moving up the outer wall
    and down the inside of a socket. Last entry takes the bottom material."""
    rings=[]
    for r,h in sections:
        ring=[]
        for i in range(n):
            theta=i*tau/n+angle
            radius=r(i) if callable(r) else r
            ring.append((x+radius*cos(theta),y-h,z+radius*sin(theta)))
        rings.append(ring)
    start=len(a.v)
    a.face(tuple(reversed(range(start,start+n))),m[0])
    for i,(r0,r1) in enumerate(zip(rings,rings[1:])):
        a.v.extend(r0)
        for j in range(n):
            k=(j+1)%n
            a.face((start+j,start+k,start+k+n,start+j+n),m[i],i not in (0,len(m)-2))
        start+=n
    a.v.extend(rings[-1])
    a.face(tuple(range(start,start+n)),m[-1])


def washer_wear(a,x,y,z,new):
    # Oxide follows the pressure ring instead of the whole diameter.
    rng=random.Random(FITTINGS_SEED+int(z*10000))
    for j in range(3):
        theta=rng.uniform(-2.95,-.14)
        step=rng.uniform(.027,.073)
        pts=[]; radii=[]
        for i in range(10):
            angle=theta+step*i
            r=.00972+rng.uniform(-.000118,.00017)
            pts.append((x+r*cos(angle),y-.00024,z+r*sin(angle)))
            radii.append((.08+sin(i*pi/9))*rng.uniform(.00016,.00061))
        a.path(pts,radii,'debris' if j==1 else ('oxide' if new else 'primer'),5)
        for i in (1,4,6):
            xx,yy,zz=pts[i]
            a.ell((xx-.00025,yy,zz-.00038),(.00057,.00037,.00056),
                  rng.choice(['primer','oxide','debris','zinc']),6,3,.433)
    for j in range(9):
        angle=rng.uniform(0,tau)
        r=rng.uniform(.0066,.0081)
        a.ell((x+r*cos(angle),y-.00235,z+r*sin(angle)),(.00023,.000122,.00029),
               rng.choice(['tar','primer','oxide']),5,2,.231)

def fixing(a,x,y,z,rng,new=False,hero=False):
    mat='bright' if new else 'gunmetal'
    theta=rng.random()*pi
    if not hero:
        a.disc(x,y+.0005,z,.009,.002,'breaker',9)
        corroded=(int(100*x+300*z)%10)<3 and not new
        if corroded:mat='oxide'
        a.disc(x,y-.0014,z,.0075,.0012,'brass' if corroded else 'zinc',9)
        if corroded:
            a.disc(x-.001,y+.00015,z-.0021,.01062,.00059,'oxide',11)
        elif new:
            a.disc(x,y-.0017,z,.00995,.00051,'undercoat',12)
        a.rod((x,y-.002,z),(x,y-.0059,z),.0059,mat,8,.0051,False)
        a.box((x,y-.00592,z),(.007,.0003,.0015),'tar',theta)
        return
    if x<X0 and z<Z0+.31:washer_wear(a,x,y,z,new)
    if x<X0 and z<Z0+.035:
        mat='brass'
    if x<X0 and Z0+.196<z<Z0+.265:
        mat='oxide'
    # Cut recesses are actually hollow. Capture a highlight on the rolled edge,
    # and a tapered dark crescent under the washer.
    lathe(a,x,y,z,[(.010,-.0003),(.0097,.00064),(.0092,.0011),(.0071,.0011)],
          ['breaker','rubber','debris','debris'],32)
    lathe(a,x,y,z,[(.0089,.00095),(.0089,.00183),(.00864,.00218),(.00798,.00229),
         (.00648,.0024),(.0057,.0022)],['gunmetal',mat,'bright','zinc' if mat!='oxide' else 'oxide','gunmetal','tar'],32)
    if new:
        shape=lambda i:.00234-.00039*cos(i*tau/6)
        nn=36
    else:
        lugs=[.0036,.00364,.00214,.00115,.00098,.00084,.00082,.00084,.00098,.00115,.00214,.00364]
        shape=lambda i:lugs[i%12]
        nn=48
    lathe(a,x,y,z,[(.00601,.00178),(.00634,.00268),(.00618,.0042),(.00583,.00476),
          (.00532,.0052),(.00445,.00548),(lambda i:shape(i)+.00019,.0056),(shape,.00535),
          (lambda i:shape(i)*.81,.00265)],
          ['tar','gunmetal',mat,mat,mat,'zinc' if mat=='gunmetal' else mat,mat,'gunmetal','tar'],nn,theta)
    # scored washer, migrated copper stain, torque witness chipped off one side
    for i in range(19):
        t=rng.uniform(0,6.28)
        r=rng.uniform(.00644,.0081)
        a.path([(x+r*cos(t+j*.028),y-.00234,z+r*sin(t+j*.028)) for j in range(rng.randrange(2,6))],
               rng.uniform(.000025,.00011),rng.choice(['bright','tar','oxide']),4)
    for i in range(7):
        t=rng.uniform(-2.6,-.82); r=rng.uniform(.0098,.011)
        a.ell((x+cos(t)*r,y-.00004,z+sin(t)*r),(.0004,.00019,.00063),'oxide' if i%2 else 'debris',5,2,.34)
    if new:
        t=theta+1.2
        for i,(lo,hi,p0,p1) in enumerate([(.004,.0054,.00565,.00529),(.0054,.00618,.00531,.00419),
                                      (.00624,.00648,.00421,.00241),(.00649,.00853,.00246,.00232),
                                      (.00863,.0098,.00226,.00058),(.00995,.0131,.00014,.00008)]):
            a.path([(x+lo*cos(t),y-p0,z+lo*sin(t)),(x+hi*cos(t),y-p1,z+hi*sin(t))],
                   .00056 if i<5 else .00043,'ochre',5)

def latches():
    a=Batch('Clamp_castings',.00155,1)
    b=Batch('Clamp_pivots')
    for i,z in enumerate((Z0+.332,Z1-.354)):
        x=X1+.089
        a.box((x,-.094,z),(.044,.014,.147),'gunmetal')
        a.box((x,-.101,z),(.039,.009,.142),'zinc')
        for sign in (-1,1):
            zz=z+sign*.059
            b.disc(x,-.105,zz,.0065,.005,'gunmetal',8)
            for dx in (-.013,.013):
                a.box((x+dx,-.115,z+sign*.027),(.009,.031,.032),'zinc')
        b.rod((x-.021,-.124,z+.028),(x+.021,-.124,z+.028),.007,'gunmetal')
        a.box((x-.018,-.121,z+.007),(.043,.013,.024),'gunmetal')
        a.box((x-.042,-.11,z+.007),(.019,.022,.024),'bright')
        first=len(a.v)
        a.box((x,-.136,z-.017),(.027,.016,.109),'zinc' if i else 'slate')
        a.box((x,-.142,z-.04),(.031,.018,.073),'zinc' if i else 'olive')
        for j in range(6):a.box((x,-.151,z-.017-j*.009),(.03,.003,.004),'gunmetal')
        if i:
            # Release the upper cam. Its pivot and the backing stay fixed.
            angle=-.309
            for j in range(first,len(a.v)):
                u,v,h=a.v[j]; dz=h-z-.028; dy=v+.124
                a.v[j]=(u,-.124+dy*cos(angle)-dz*sin(angle),z+.028+dy*sin(angle)+dz*cos(angle))
            b.disc(x,-.106,z-.023,.0129,.005,'brass',12)
            b.box((x,-.111,z-.032),(.015,.004,.019),'breaker')
        b.path([(x-.022,-.125,z+.03),(x-.025,-.125,z+.016),(x-.052,-.113,z+.016),
                (x-.061,-.111,z+.01),(x-.061,-.111,z-.005),(x-.052,-.113,z-.01),
                (x-.02,-.124,z-.01)],.0029,'bright')
    a.finish(); b.finish()


def hinge_pair():
    # Fixed half lands on the olive extrusion, moving half seats against the
    # projecting service bead. A replaceable bronze bush takes the thrust.
    a=Batch('Hinge_castings',.00134,2)
    b=Batch('Hinge_pins')
    rng=random.Random(FITTINGS_SEED+41)
    for idx,z in enumerate((Z0+.451,Z1-.282)):
        x=X0-.061
        mat='gunmetal' if idx else 'slate'
        a.box((x-.025,-.096,z),(.037,.021,.107),'breaker')
        a.box((x-.025,-.105,z),(.036,.01,.103),mat)
        a.box((x+.024,-.103,z),(.032,.011,.094),mat)
        for sign in (-1,1):
            a.box((x-.008,-.112,z+sign*.034),(.031,.013,.03),mat)
            a.box((x+.012,-.111,z+sign*.011),(.027,.012,.022),mat)
            for off in (-.032,.026):
                xx=x+off;zz=z+.031*sign
                b.disc(xx,-.108,zz,.0076,.0035,'gunmetal')
                b.disc(xx,-.111,zz,.006,.004,'bright' if idx else 'zinc',6)
                b.disc(xx,-.114,zz,.003,.0016,'black',6)
        for lo,hi,metal in ((-.061,-.054,'gunmetal'),(-.054,-.025,mat),(-.025,-.022,'brass'),
                   (-.022,.022,mat),(.022,.025,'brass'),(.025,.054,mat),(.054,.061,'zinc')):
            b.rod((x,-.121,z+lo),(x,-.121,z+hi),.0124 if metal==mat else .01152,metal,18)
        for j in range(6):
            r=rng.uniform(.007,.014)
            xx=x+rng.uniform(-.029,.013)
            b.ell((xx,-.114+rng.uniform(-.007,.009),z+.053),(r*1.44,r,r*.83),
                  'snow' if j%3 else 'crust',8,4,.33)
        b.rod((x,-.121,z-.067),(x,-.121,z-.059),.0061,'zinc',10)
        b.ell((x-.003,-.124,z-.063),(.006,.006,.008),'ice',8,4,.18)
    a.finish(); b.finish()

def latch_wire():
    # Tamper loop through the fixed backplate and punched tab of the lower latch.
    a=Batch('Lock_off')
    b=Batch('Seal_slug',.00086,2)
    x=X1+.089; z=Z0+.332
    for dz in (0,.011):
        a.disc(x+.015,-.103,z-.067+dz,.0048,.011,'bright',12)
    a.path([(x+.015,-.113,z-.056),(x+.021,-.126,z-.056),(x+.019,-.152,z-.068),
            (x+.012,-.158,z-.082),(x+.006,-.161,z-.101),(x+.002,-.16,z-.115),
            (x-.003,-.159,z-.128)],.00143,'zinc',6)
    a.path([(x-.015,-.142,z-.048),(x-.019,-.151,z-.06),(x-.014,-.164,z-.085),
            (x-.001,-.164,z-.104),(x+.003,-.162,z-.115),(x+.008,-.157,z-.141)],
            .0014,'bright',6)
    b.box((x+.001,-.162,z-.113),(.023,.011,.029),'red',.121)
    b.box((x+.0003,-.168,z-.116),(.018,.002,.015),'oxide',.121)
    label(B.SITE_NO,x,-.1693,z-.116,.009,'chalk',.121)
    a.finish(); b.finish()

def drip_return():
    a=Batch('Folded_returns',.00105)
    b=Batch('Endplate_studs')
    rng=random.Random(SEED+775)
    for sign in (-1,1):
        x=XC+sign*(W*.5+DEPTH+.044)
        for y,z,length,h in ((-.09,B.SILL_Z-.044,.159,.078),(-.097,B.WIN_Z[1]+.025,.2,.065)):
            # Behind the edge trim, against the wall on the step of the flashing.
            a.box((x,y,z),(.0045,length,h),'gunmetal')
            a.box((x,y-.5*length,z),(.015,.009,h+.004),'zinc')
            a.box((x-sign*.021,y-.5*length,z-.011),(.041,.006,.021),'slate')
            for j in (-1,1):
                xx=x-sign*(.019+j*.009)
                b.disc(xx,y-.5*length-.003,z-.011,.00371,.003,'bright',8)
            for j in range(4):
                r=rng.uniform(.004,.009)
                b.ell((x-.001,y-length*.45+j*.021,z+.5*h),(r,1.93*r,.92*r),
                      'crust' if j%3==0 else 'snow',7,3,.34)
        x=XC+sign*(W*.5+.071)
        # Small underside stiffener supporting the bent sill.
        a.loft([[(xx,-.149,B.SILL_Z-.057),(xx,-.031,B.SILL_Z-.141),
                 (xx,-.012,B.SILL_Z-.14),(xx,-.012,B.SILL_Z-.052)]
                 for xx in (x-.009,x+.009)],'slate')
        a.box((x,-.009,B.SILL_Z-.103),(.054,.021,.122),'olive')
        b.disc(x,-.018,B.SILL_Z-.15,.008,.008,'gunmetal',6)
        b.disc(x,-.024,B.SILL_Z-.15,.005,.004,'zinc',6)
    a.finish();b.finish()


def hardware():
    rng=random.Random(FITTINGS_SEED)
    a=Batch('Pan_heads')
    c=Batch('Repaired_corners',.00061,1)
    for d,count in enumerate(ANCHORS):
        lo,hi=bounds(d)
        for i in range(count):
            t=lo+.052+(hi-lo-.104)*i/(count-1)+rng.uniform(-.0016,.0016)
            if d==3 and i in (1,2):t+=.019
            x,y,z=at(d,t,.036+rng.uniform(-.00059,.00059),Y0)
            if d==3 and i==0:x+=.00168
            if d==3 and i==1:x-=.0013
            hero=(d==3 and i<2) or (d==0 and i<4)
            fixing(a,x,y,z,rng,(d,i) in TORX_REPLACEMENTS,hero)
        for t in (lo+.012,hi-.012):
            x,y,z=at(d,t,.080,-.09)
            # Spacer ears hold the repaired trim off the backing.
            c.box((x,y,z),(.042,.003,.022) if d%2==0 else (.023,.003,.042),rng.choice(['zinc','brass','gunmetal']),rng.uniform(-.024,.024))
            fixing(a,x,y-.0012,z,rng)
    for x,z,sgn in [(X0,Z0,1),(X1,Z1,-1)]:
        for i in (0,1):
            c.box((x+sgn*(.001 if i else -.036),Y0-.0014,z+sgn*(-.039 if i else -.005)),
                  (.083,.0031,.023) if i else (.023,.003,.086),'slate' if i else 'zinc',.012*sgn)
            fixing(a,x+sgn*(.021 if i else -.035),Y0-.0027,z+sgn*(-.039 if i else .02),rng,False,x==X0)
    a.finish(); c.finish()
    latches()
    hinge_pair()
    latch_wire()
    drip_return()

def weeps():
    a=Batch('Drain_scuppers',.00078,1)
    b=Batch('Sediment')
    rng=random.Random(THAW_SEED+127)
    for i,x in enumerate(WEEP_CENTRES):
        z=WEEP_HEIGHT
        a.box((x,Y0-.003,z+.007),(.062,.011,.003),'zinc')
        for s in (-1,1):
            a.box((x+s*.029,Y0-.002,z+.001),(.003,.007,.014),'zinc')
        a.box((x,Y0-.002,z-.007),(.055,.004,.002),'oxide')
        for j in range(13):
            r=rng.uniform(.0007,.0031)
            b.ell((x+rng.gauss(.012*(-1)**i,.0061),Y0-.002,z-.006+rng.uniform(-.002,.001)),
                  (r,r*.81,r*1.45),rng.choice(['oxide','crust','debris','ice']),7,3,.23)
    a.finish(); b.finish()


# -- Edge deposits. Wind skims the centre of the sill, leaving two drift tongues.
# Use one height function both to shape the cap and to seat the loose granules.
def lip_dent(x):
    return exp(-((x-X0-.322)/.036)**2)+.43*exp(-((x-X0-.361)/.021)**2)

def ridge(x):
    return (.49*sin(29*x+.3)+.28*cos(67*x)+.136*cos(151*x+.85)
            +.061*sin(295*x)+.033*cos(789*x))

def snow_shape(hood,x,v):
    """Across the drift, v = 0 at the outward, down-curled edge, 1 at the sash."""
    f=B.SILL_FRONT
    if hood:
        front=-.204+.013*ridge(x)+.005*ridge(2*x)
        back=-.002-.004*(ridge(x+.6)+1)
    else:
        front=f+.006+.009*ridge(x)+.012*lip_dent(x)+.014*sin(6*x-1)
        back=Y0-.0004
    y=front+v*(back-front)
    if hood:
        base=B.WIN_Z[1]+.024+.185*(y+.198)
        height=.028+.009*ridge(x-.5)+.0073*sin(6.7*x-.19)+.003*ridge(2.3*x)
        height+=.019*exp(-((x-X1+.574)/.155)**2)
        height+=.023*exp(-((x-X0-.037)/.247)**2)
        height-=.015*exp(-((x-X1+.216)/.148)**2)
        height+=.0074*cos(19*v-17*x)*exp(-((v-.32)/.32)**2)
    else:
        base=B.SILL_Z-.003+.076*(y+.135)-.004*lip_dent(x)
        height=.019+.009*ridge(x)+.006*cos(7*x-1)+.005*ridge(2*x+.45)
        height+=.043*exp(-((x-X0+.084)/.097)**2)+.025*exp(-((x-X1+.241)/.131)**2)
        height+=.018*exp(-((x-XC+.055)/.166)**2)-.016*exp(-((x-X1+.48)/.13)**2)
        height+=.0086*cos(11*v-14*x)*exp(-((v-.39)/.35)**2)
        height*=1.-thaw_gap(x)
    end=min(1,max(.01,(x-B.WIN_X[0]+.042)/.038),max(.01,(B.WIN_X[1]+.042-x)/.048))
    form=(sin(pi*v)**.37)*(.86+.32*v)
    grain=.0020*sin(132*x+19*v)*cos(57*x-12*v)+.0014*sin(363*x-27*v)
    z=base+end*form*(max(.0015,height)+grain)
    if not hood:z-=.017*thaw_gap(x)
    return y,min(2.655 if hood else Z0-.004+.022*exp(-((x-X0+.084)/.078)**2),z)

def snow_caps():
    rng=random.Random(THAW_SEED)
    start=B.WIN_X[0]-.04; stop=B.WIN_X[1]+.04
    for hood in (True,False):
        a=Batch('Hood_snow' if hood else 'Thaw_bank')
        b=Batch('Frozen_powder' if hood else 'Sill_grains')
        rings=[]
        count=HOOD_GRID if hood else SILL_GRID
        for i in range(count+1):
            x=start+(stop-start)*i/count
            ring=[]
            for j in range(13):
                v=1.-j/12
                xx=x+(rng.uniform(-.002,.002) if i not in (0,count) else 0)
                y,z=snow_shape(hood,xx,v)
                ring.append((xx,y+rng.uniform(-.001,.001),z+rng.uniform(-.0013,.0013)))
            ring.extend([(x,ring[-1][1]+.004,ring[-1][2]-.009),
                         (x,ring[0][1]-.002,ring[0][2]-.011)])
            rings.append(ring)
        a.loft(rings,['snow']*11+['crust']*4,True)
        for i in range(SNOW_CRUMBS):
            x=rng.uniform(start+.018,stop-.018)
            if not hood and thaw_gap(x)>.61:continue
            v=rng.choice([.02,.05,.08,.16,.23,.81,.93])
            y,z=snow_shape(hood,x,v)
            r=rng.uniform(.0025,.009)
            b.ell((x,y,z-.0018),(1.86*r,.98*r,.88*r),rng.choice(['snow','snow','crust']),6,3,.33)
            if i%2:
                b.ell((x+.91*r,y-.49*r,z-.002),(r,.89*r,.62*r),'crust',5,2,.27)
        a.finish(); b.finish()

def thaw_gap(x):
    return exp(-((x-X0-.331)/.176)**6)

def icicles():
    a=Batch('Re_freeze')
    rng=random.Random(THAW_SEED+5)
    # Wind has stripped the central drain. The deepest fringe is at the edge
    # of the thawed patch. Dimensions in mm, measured from the metal fold.
    groups=[(X0+.147, [(-32,29,8),(-18,63,9),(-7,47,6),(2,162,11),
                        (18,98,9),(34,32,7),(45,51,6)]),
            (X1-.287, [(-38,41,7),(-18,119,13),(-1,65,11),(12,81,9),(34,26,6)]),
            (X0+.022, [(-38,81,7),(-23,33,8),(9,58,7),(22,28,7),(31,48,10)]),
            (X1-.182, [(-31,36,6),(-16,71,11),(-3,91,8),(18,26,7),(29,31,5)]),
            (XC-.291,[(-18,29,9),(-1,47,6)])]
    for i,(x0,lengths) in enumerate(groups):
        hood=i>=2
        y=-.193 if hood else B.SILL_FRONT+.008
        top=B.WIN_Z[1]-.011 if hood else B.SILL_Z-.039
        for k,(dx,height,radius) in enumerate(lengths):
            x=x0+dx*.001
            r=radius*.001
            h=height*.001
            yy=y+rng.uniform(-.0051,.004)
            n=12 if h>.076 else 8
            rings=[]
            lean=rng.uniform(.011,.097)
            for j in range(n+1):
                t=j/n
                u=x+lean*t*h+.00132*sin(11*t+i)*t
                d=yy-.0015*sin(8*t+k)
                z=top-h*t
                w=r*(.13+1.13*(1-t)**1.36)*rng.uniform(.91,1.17)
                rings.append([(u+w*cos(-p*tau/8)*rng.uniform(.72,1.23),d+w*sin(-p*tau/8)*rng.uniform(.79,1.15),
                               z+rng.uniform(-.0009,.0009)) for p in range(8)])
            a.loft(rings,'ice',True)
            a.ell((x,yy,top+.003),(r*1.94,r*1.41,r*1.69),'firn' if k%3 else 'crust',7,3,.36)
            a.ell((u,d,z),(.00164,.0017,.00242),'ice',6,3,.06)
            if h>.083:
                # Lines of frozen bubbles down one face.
                a.path([(p[2][0],p[2][1]+.00037,p[2][2]) for p in rings[1:-2]],
                    [.00061+.00038*cos(j*16) for j in range(n-2)],'bubbles',4)
    for j in range(BEAD_COUNT):
        x=rng.uniform(B.WIN_X[0]-.03,B.WIN_X[1]+.03)
        y=B.SILL_FRONT
        z=B.SILL_Z-.009-rng.uniform(.001,.016)
        r=rng.uniform(.0014,.0053)
        if lip_dent(x)>.18:continue
        a.ell((x,y+.0006,z),(1.2*r,r*.71,r*1.6),'ice',6,3,.13)
    a.finish()


def spill_surface():
    # The thaw exposes dark zinc and the crushed lip. A fan of mineral crust
    # catches along the sides of a shallow melt lens.
    a=Batch('Thaw_line')
    rng=random.Random(THAW_SEED+733)
    rings=[]
    for j in range(55):
        t=j/54
        x=X0+.19+.273*t
        w=.033*(sin(pi*t)**.44)*(.93+.14*sin(x*67)+.06*sin(x*174))
        ring=[]
        for v in (-1,-.94,-.69,-.44,.04,.42,.77,.93,1):
            y=-.134+w*v
            z=B.SILL_Z-.00281+.081*(y+.134)-.0055*lip_dent(x)*(.6-.4*v)
            z+=.0016-.0023*v**8+.00028*sin(277*x+5*v)
            ring.append((x,y,z))
        rings.append(ring+[(x,ring[-1][1],B.SILL_Z-.019),(x,ring[0][1],B.SILL_Z-.019)])
    a.loft(rings[::-1],'wash',True)
    for i in range(2):
        for j in range(9):
            x=X0+(.203 if i==0 else .461)+rng.uniform(-.025,.025)
            y=-.124+rng.uniform(-.024,.019)
            z=B.SILL_Z-.003+.071*(y+.135)
            r=rng.uniform(.0013,.005)
            a.ell((x,y,z),(r*1.34,r,.79*r),rng.choice(['firn','ice','snow','thaw']),6,3,.29)
    # Broken stains wrap around the vertical folds. Keep off the wall finish.
    for j in range(37):
        x=rng.choice((X0+.103,X0+.44,XC+.037,X1-.274,X1+.008))+rng.uniform(-.061,.061)
        z=B.SILL_Z-rng.uniform(.007,.016)
        length=rng.uniform(.013,.034)
        w=rng.uniform(.00055,.0039)
        pts=[]
        for k in range(6):
            v=k/5
            h=z-length*v
            y=B.SILL_FRONT+max(0,B.SILL_Z-.023-h)*.16+.012*lip_dent(x)
            pts.append((x+.00135*sin(k+j),y+w*.65,h))
        a.path(pts,[w*1.08,w,w*.82,w*.91,w*.73,w*.46],
               rng.choice(['oxide','primer','undercoat','wash','debris','thaw']),5)
    a.finish()


def latch_ticket():
    # A punched service tab tied to the upper catch. Its knot stays fixed while
    # the tag twists in the gusts. The last few millimetres have split.
    a=Batch('Witness_tie')
    x=X1+.091; z=Z1-.354-.082
    y=-.186
    a.path([(x-.012,-.159,z+.017),(x-.021,-.179,z+.009),(x-.005,y,z),
            (x+.014,-.182,z+.012),(x+.013,-.158,z+.017)],.0015,'black',6)
    a.disc(x-.005,y+.003,z,.006,.007,'brass',10)
    a.finish()
    b=Batch('Witness_tab')
    outline=[(-.018,-.071),(-.014,-.075),(-.012,-.072),(-.008,-.077),
             (-.003,-.074),(0,-.078),(.001,-.061),(.003,-.076),(.019,-.076),
             (.019,-.005),(.012,.006),(-.011,.006),(-.018,-.007)]
    b.loft([[(u,v,w) for u,w in outline] for v in (.001,-.001)],'ochre_paper')
    for i in range(3):
        b.box((.0006,-.00132,-.028-i*.0072),(.023+.006*(i!=1),.00084,.002),'stamp',-.037)
    b.box((0,-.00136,-.055),(.037,.00091,.011),'oxide')
    b.box((0,-.00129,-.065),(.023,.00074,.003),'debris')
    b.disc(0,-.00076,0,.00441,.00192,'zinc',10)
    b.disc(0,-.00238,0,.00291,.00063,'breaker',9)
    obj=b.finish()
    obj.location=(x-.005,y-.003,z)
    txt=label('TEST',0,-.00156,-.015,.0086,'graphite',.014,.91)
    txt.parent=obj
    for frame in range(0,125,4):
        g=sum(exp(-((frame-j)/6.6)**2) for j in B.GUSTS)
        obj.rotation_euler=(.172+.113*sin(frame*.21)+.167*g,
            -.188-.135*sin(frame*.329)-.428*g,.252*sin(frame*.236)+.163*cos(.585*frame)+.49*g)
        obj.keyframe_insert(data_path='rotation_euler',frame=frame)


def windward_ice():
    """Rime grows into the west wind on the step between masonry and flashing."""
    a=Batch('West_lip')
    rng=random.Random(THAW_SEED+347)
    x=X0-.145
    for k,(t,h) in enumerate(((.011,.14),(.171,.042),(.448,.063),(.715,.092),(.823,.028),
                               (1.019,.145),(1.196,.079),(1.302,.17))):
        z=Z0+t
        rings=[]
        for i in range(15):
            v=i/14
            r=max(.00019,sin(pi*v)**.59*rng.uniform(.0036,.0127))
            xx=x+.00082*sin(v*10+k)
            yy=-.046+.00122*sin(v*17)
            rings.append([(xx+r*cos(j*tau/7)*rng.uniform(.61,1.12),yy+r*sin(j*tau/7),z+h*v)
                          for j in range(7)])
        a.loft(rings,'crust' if k%3 else 'snow',True)
        for j in range(6):
            r=rng.uniform(.002,.0071)
            a.ell((x-r*.79,-.048,z+rng.uniform(.16,.82)*h),
                  (r*1.09,r*.9,r*1.33),rng.choice(['bubbles','snow','crust']),6,2,.34)
    # The lips of the catches hold a few icy clods at the sheltered side.
    for z in (Z0+.332,Z1-.354):
        for j in range(6):
            r=rng.uniform(.0025,.0062)
            a.ell((X1+.077+.004*j,-.129+rng.uniform(-.005,.004),z+.035),
                  (r*1.53,r*1.37,r*.8),rng.choice(['ice','snow','crust']),7,3,.3)
    a.finish()


def exposure():
    snow_caps()
    icicles()
    windward_ice()
    spill_surface()


# -- Finishes. Position in metres, so orange peel and metallic grain keep their
# scale through changes of shot size. The seal and coating each age differently.
class Finish:
    """A compact vocabulary for procedural material networks in real units."""
    def __init__(self,key):
        self.m=M[key]
        self.nt=self.m.node_tree
        self.p=craft.principled(self.m)
        self.node=self.nt.nodes.new
        self.connect=self.nt.links.new
        self.pos=self.node('ShaderNodeNewGeometry').outputs['Position']
    def noise(self,scale,detail=3,stretch=None):
        q=self.pos
        if stretch:
            n=self.node('ShaderNodeVectorMath'); n.operation='MULTIPLY'
            self.connect(q,n.inputs[0]); n.inputs[1].default_value=stretch
            q=n.outputs[0]
        return craft._noise(self.nt,scale,detail,coords=q,rough=.57).outputs[0]
    def math(self,op,a,b=None,clip=False):
        return craft._math(self.nt,op,a,b,clamp=clip)
    def add(self,a,b):
        return self.math('ADD',a,b)
    def mul(self,a,b):
        return self.math('MULTIPLY',a,b)
    def bounds(self,a,lo,hi):
        return self.math('MULTIPLY',self.add(a,-lo),1/(hi-lo),True)
    def mix(self,f,a,b):
        return craft._mix_color(self.nt,f,a,b)
    def feed(self,k,s):
        self.connect(s,self.p.inputs[k])
    def normal(self,height,dist,weight):
        bump=self.node('ShaderNodeBump')
        bump.inputs['Distance'].default_value=dist
        bump.inputs['Strength'].default_value=weight
        self.connect(height,bump.inputs['Height'])
        self.feed('Normal',bump.outputs['Normal'])
    def pane_edge(self):
        n=self.node('ShaderNodeSeparateXYZ'); self.connect(self.pos,n.inputs[0])
        dx=self.add(self.math('ABSOLUTE',self.add(n.outputs[0],-XC)),-W*.5)
        dz=self.add(self.math('ABSOLUTE',self.add(n.outputs[2],-ZC)),-H*.5)
        return self.math('MAXIMUM',dx,dz),n.outputs['Z']

def worn_enamel():
    # Deep green primer, chalky topcoat, pinholes with red oxide around the edges.
    f=Finish('enamel')
    u,z=f.pane_edge()
    d=f.math('ABSOLUTE',f.add(u,-.038))
    edge=f.bounds(d,.008,.016)
    grit=f.noise(1163,2)
    scales=f.noise(326,4)
    large=f.noise(36,5)
    streak=f.noise(97,4,(1.67,.54,.087))
    bottom=f.bounds(z,Z0+.31,Z0-.018)
    scar=f.add(f.add(f.mul(scales,.54),f.mul(large,.305)),f.add(f.mul(grit,.155),f.mul(edge,.128)))
    broken=f.bounds(scar,.738,.758)
    halo=f.bounds(scar,.66,.745)
    freckle=f.bounds(f.add(grit,f.mul(large,.19)),.859,.909)
    stain=f.mul(f.bounds(streak,.478,.707),f.add(.12,f.mul(bottom,.66)))
    dry=f.mix(f.bounds(large,.24,.73),(.186,.213,.191),(.495,.501,.4))
    dry=f.mix(stain,dry,(.167,.095,.041))
    oxide=f.mix(f.bounds(scales,.468,.735),(.055,.042,.023),(.352,.112,.03))
    substrate=f.mix(f.bounds(large,.42,.612),(.094,.104,.103),oxide)
    coat=f.mix(halo,dry,(.168,.176,.127))
    coat=f.mix(f.math('MAXIMUM',broken,freckle),coat,substrate)
    damp=f.bounds(f.add(z,f.mul(.0061,large)),Z0+.021,Z0-.003)
    salt=f.bounds(f.add(f.mul(grit,.61),f.mul(scales,.39)),.609,.727)
    coat=f.mix(f.mul(.76,salt),coat,(.115,.074,.034))
    f.feed('Base Color',f.mix(f.mul(.73,damp),coat,(.045,.036,.023)))
    f.feed('Metallic',f.add(.147,f.mul(.49,broken)))
    f.feed('Roughness',f.add(f.add(.157,f.mul(.41,scales)),f.add(f.mul(.213,halo),f.mul(-.151,damp))))
    f.normal(f.add(f.add(f.mul(grit,.335),f.mul(scales,.288)),f.mul(-.71,broken)),.00057,.78)

def seal_finish():
    f=Finish('putty')
    u,z=f.pane_edge()
    shoulder=f.bounds(f.math('ABSOLUTE',f.add(u,-.0157)),.0018,.004)
    dirt=f.noise(119,4)
    granules=f.noise(830,3)
    cap=f.noise(19,6)
    loose=f.add(f.add(f.mul(cap,.376),f.mul(dirt,.389)),f.mul(granules,.235))
    aged=f.mix(f.bounds(loose,.37,.625),(.121,.086,.05),(.59,.53,.401))
    pores=f.bounds(f.add(f.mul(granules,.8),f.mul(cap,.2)),.688,.758)
    seam=f.math('MAXIMUM',pores,f.mul(shoulder,f.bounds(dirt,.226,.665)))
    f.feed('Base Color',f.mix(seam,aged,(.044,.029,.019)))
    f.normal(f.add(f.add(f.mul(dirt,.51),f.mul(granules,.37)),f.mul(pores,-.26)),.00105,.79)
    f=Finish('rubber')
    broad=f.noise(43,4)
    fleck=f.noise(574,3)
    water=f.bounds(f.add(f.mul(broad,.79),f.mul(fleck,.21)),.498,.644)
    pepper=f.bounds(f.add(f.mul(broad,.23),f.mul(fleck,.77)),.586,.703)
    vulcanite=f.mix(water,(.073,.079,.072),(.013,.015,.016))
    f.feed('Base Color',f.mix(pepper,vulcanite,(.19,.167,.114)))
    f.feed('Roughness',f.add(.678,f.mul(water,-.486)))
    f.normal(f.add(fleck,f.mul(broad,1.81)),.00067,.66)
    f.p.inputs['Coat Weight'].default_value=.115
    f.p.inputs['Coat Roughness'].default_value=.29

def grain_finish():
    worn_enamel()
    seal_finish()
    f=Finish('olive')
    u,z=f.pane_edge()
    paint=craft._source(f.nt,f.p.inputs['Base Color'])
    erosion=f.noise(132,4)
    sun=f.noise(13,5)
    stripe=f.noise(62,3,(1.6,1.,.125))
    lip=f.math('MINIMUM',f.math('ABSOLUTE',f.add(u,-.064)),f.math('ABSOLUTE',f.add(u,-.101)))
    wear=f.add(f.add(f.mul(.41,sun),f.mul(.31,erosion)),f.mul(.28,stripe))
    peels=f.bounds(f.add(wear,f.mul(.143,f.bounds(lip,.007,.001))),.682,.743)
    rust=f.mix(f.bounds(erosion,.395,.597),(.062,.028,.011),(.418,.111,.027))
    paint=f.mix(f.bounds(wear,.57,.77),paint,(.142,.078,.032))
    f.feed('Base Color',f.mix(peels,paint,rust))
    f.feed('Roughness',f.add(.182,f.mul(.556,wear)))
    for k in ('zinc','gunmetal','bright','brass','slate'):
        f=Finish(k)
        cross=f.noise(657,2,(1.6,.6,.099))
        island=f.noise(61,5)
        ripple=f.noise(1137,1)
        base=craft._source(f.nt,f.p.inputs['Base Color'])
        tarnish=f.bounds(f.add(f.mul(cross,.44),f.mul(island,.56)),.531,.696)
        f.feed('Base Color',f.mix(f.mul(tarnish,.756),base,(.064,.052,.042)))
        f.feed('Roughness',f.add(f.add(.123 if k!='slate' else .21,f.mul(cross,.312)),f.mul(.253,tarnish)))
        f.normal(f.add(cross,f.mul(ripple,.55)),.00021,.46)
    for k,scale,dist in [('crust',182,.0034),('snow',276,.0027),('oxide',542,.00086),
                         ('ice',161,.00023),('olive',376,.00087),('debris',792,.00063),
                         ('chalk',890,.00029),('ivory',903,.00023),('undercoat',683,.00048)]:
        f=Finish(k)
        grain=f.noise(scale,4)
        bits=f.noise(scale*.106,3)
        f.normal(f.add(grain,f.mul(bits,1.22)),dist,.58)
        if k=='oxide':
            # A little surviving plating on the rusted head, powder in the pits.
            mottling=f.add(f.mul(grain,.69),f.mul(bits,.31))
            good=f.bounds(mottling,.582,.72)
            corrosion=f.mix(f.bounds(mottling,.302,.554),(.049,.028,.018),(.354,.105,.026))
            f.feed('Base Color',f.mix(good,corrosion,(.317,.356,.335)))
            f.feed('Metallic',f.add(.141,f.mul(.64,good)))
            f.feed('Roughness',f.add(.66,f.mul(-.464,good)))
        if k=='ice':
            f.feed('Roughness',f.add(.041,f.mul(.186,bits)))
        if k in ('snow','crust'):
            f.p.inputs['Subsurface Weight'].default_value=.125
            f.p.inputs['Subsurface Scale'].default_value=.0032
            f.p.inputs['Subsurface Radius'].default_value=(.64,.84,1.)
        if k=='undercoat':
            f.feed('Base Color',f.mix(f.bounds(f.add(bits,f.mul(grain,.36)),.398,.892),
                (.139,.111,.067),(.477,.45,.318)))
        if k in ('chalk','ivory'):
            f.feed('Base Color',f.mix(f.bounds(f.add(bits,f.mul(grain,.23)),.32,.87),
                    (.275,.219,.143),(.746,.717,.577)))



# -- Seal profiles and the hand-tooled bed. Absolute distance along an edge
# lets the individual cracks, detaching lips and beads share the very same skin.
def stations(d):
    lo,hi=bounds(d)
    if d in (0,3):
        n=130 if d==0 else 111
        end=lo+(.607 if d==0 else .38)
        return [lo+(end-lo)*i/n for i in range(n)]+[end+(hi-end)*i/21 for i in range(22)]
    return [lo+(hi-lo)*i/19 for i in range(20)]

def creep(d,t):
    lift=0
    for side,centre,width,height in ((3,Z0+.001,.010,.0034),(0,X0+.001,.015,.0034),(3,Z0+.18,.012,.0023),(3,Z0+.063,.008,.00147),
                                     (0,X0+.201,.017,.00193),(0,X0+.046,.016,.00102),
                                     (2,XC+.141,.046,.00171)):
        if side==d:lift+=height*exp(-((t-centre)/width)**2)
    return lift

def rough_bead(t):
    return .00043*sin(t*163.)+.00021*sin(t*389.)+.000125*sin(t*1121.)+.000063*sin(726*t)

def putty_point(d,t,v):
    """v in [0,1] from rubber to metal. Putty is pressed proud toward the outside."""
    h=rough_bead(t+.013*d)
    u=.01045+v*.01042+h*(1.4-v)+.00025*sin(91*t+3*v)
    y=-.0665-.0159*(1.-(1.-v)**2.8)+rough_bead(t+.009*v+.051)*1.8
    y-=.00041*sin(52*t+v*5)+.00019*cos(421*t+v*9)
    v0=crumbled(d,t,v)
    if v0>-.519:
        u+=.000313*sin(2172*t+47*v)+.000201*cos(3650*t+22*v)
        y+=.00028*cos(2368*t-27*v)
    if v0>-.21:
        y+=.00186*min(1,max(0,(v0+.07)*2.16))-.00028*max(0,1-abs(v0)*4.37)
    return u,y

def profiled(batch,d,rings,mat,gap):
    lo,hi=bounds(d)
    result=[]
    for t,section in rings:
        ring=[]
        for u,y in section:
            coord=lo-u+gap if abs(t-lo)<1e-7 else hi+u-gap if abs(t-hi)<1e-7 else t
            ring.append(at(d,coord,u,y))
        result.append(ring)
    if d>1:result.reverse()
    batch.loft(result,mat,True)

def extrude_seals(a,d):
    runs=[]
    for t in stations(d):
        lift=creep(d,t)
        wobble=.00021*sin(t*159)+.00011*cos(t*302)
        q=wobble+.5*lift
        sec=[(0,YG-.0017),(.00041,YG-.0065),(.0011,YG-.00842-wobble),(.00241,YG-.01024-q),
             (.00368,YG-.01071-q),(.00424,YG-.01188-q),(.00482+wobble,YG-.0175-lift),
             (.00542+wobble,YG-.0209-lift),(.00627+wobble,YG-.02236-lift),
             (.00742+wobble,YG-.02283-lift),(.00828+wobble,YG-.02222-lift),
             (.00868+wobble,YG-.02124-lift),(.00921+wobble,YG-.02173-lift),
             (.01021,YG-.02223-q),(.01241,YG-.02123-q),(.014,YG-.018),
             (.014,YG+.001),(B.GLASS_BITE,YG+.001),(B.GLASS_BITE,YG-.0001),(.00031,YG-.0001)]
        runs.append((t,sec))

    profiled(a,d,runs,['rubber']*11+['tar']+['rubber']*8,.000027)
    seal_bed(a,d)

def bed_stations(d):
    """Include the ragged shoulders of failed sealant in the extrusion itself."""
    ts=stations(d)
    for side,dt,length,v,width in FAILURES:
        if side==d:
            ts.extend(bounds(d)[0]+dt+length*k for k in (-1.21,-1,-.88,-.69,-.49,-.2,.13,.43,.74,.85,.92,1.14))
    return sorted(ts)

FAILURES=((3,.084,.00481,.52,.308),(3,.197,.00346,.411,.323),
          (0,.118,.00433,.39,.31),(0,.378,.00523,.54,.27))

def crumbled(d,t,v):
    for side,dt,length,centre,width in FAILURES:
        if side!=d:continue
        tt=(t-bounds(d)[0]-dt)/length
        if abs(tt)>1.33:continue
        vv=(v-centre-.047*sin(6*tt)-.052*tt)/width
        return 1.-sqrt(tt*tt+vv*vv)+.093*sin(13*tt+5*vv)-.082*cos(13*vv-4*tt)
    return -2

def seal_bed(a,d):
    ts=bed_stations(d)
    section=[(t,[putty_point(d,t,j/10) for j in range(11)]+[(.021,-.056),(.011,-.054)]) for t in ts]
    offset=len(a.f)
    profiled(a,d,section,'putty',.000032)
    # Dephase neighbouring cross-sections along the longitudinal axis.
    start=len(a.v)-len(ts)*13
    if d>=2:ts.reverse()
    for i,t in enumerate(ts):
        if i in (0,len(ts)-1):continue
        for j in range(1,10):
            if crumbled(d,t,j*.1)<-.64:continue
            p=list(a.v[start+13*i+j])
            delta=min(.00077,abs(t-ts[i-1]),abs(t-ts[i+1]))
            p[0 if d==0 else 2]+=delta*.43*cos(i*17.2+j*16.93)
            a.v[start+13*i+j]=tuple(p)
    for i,(lo,hi) in enumerate(zip(ts,ts[1:])):
        for j in range(10):
            v=crumbled(d,(lo+hi)/2,(j+.5)/10)
            if v>-.109:
                m='debris' if v>.33 else 'putty' if v>.051 else 'undercoat'
                a.mi[offset+i*13+j]=a.slots.setdefault(m,len(a.slots))

def bed_sample(d,t,v,ts):
    # Sample the actual faceted moulding rather than the continuous profile.
    from bisect import bisect_right
    i=max(1,min(len(ts)-1,bisect_right(ts,t)))
    a,b=ts[i-1],ts[i]
    s=(t-a)/(b-a)
    j=min(9,max(0,int(v*10)))
    q=v*10-j
    u=y=0.
    for tt,w in ((a,1-s),(b,s)):
        for h,k in ((j,1-q),(j+1,q)):
            ru,ry=putty_point(d,tt,h/10)
            u+=ru*k*w; y+=ry*k*w
    return u,y

def cracks():
    rng=random.Random(SEED+304)
    a=Batch('Forked_checks')
    for d in range(4):
        lo,hi=bounds(d)
        ts=bed_stations(d)
        near=d in (0,3)
        length=.55 if d==0 else .348
        def fissure(t,v,dt,dv,width,steps,join=False):
            pts=[]; start=len(a.v)
            bend=rng.uniform(-.00134,.00112)
            ripple=rng.uniform(-.08,.121)
            for j in range(steps+1):
                s=j/steps
                noise=sin(pi*s)**.44
                h=max(lo+.001,min(hi-.001,t+dt*s+noise*(bend+rng.uniform(-.00042,.00052))))
                w=max(.065,min(.837,v+dv*s+noise*(ripple+rng.uniform(-.043,.047))))
                r=width*rng.uniform(.37,1.42)*(.071+.91*noise)
                if join and j==0:r=width*.72
                pts.append((h,w,r))
            # Lift a sliver of chalk on one bank and let the opposite bank
            # fall into a broader dirt-filled depression at the thickest part.
            for i,(t,v,r) in enumerate(pts):
                t1,v1,_=pts[max(0,i-1)]
                t2,v2,_=pts[min(i+1,len(pts)-1)]
                dt=t2-t1; dv=.012*(v2-v1)
                k=1./max(.00001,sqrt(dt*dt+dv*dv))
                for shift,lift in ((-1.49,.000018),(-.84,.000105),(.57,.000091),(1.08,.000223),(1.74,.000019)):
                    tt=t+dv*k*r*shift
                    vv=v-dt*k*r*shift/.012
                    u,y=bed_sample(d,tt,vv,ts)
                    a.v.append(at(d,tt,u-lift*.69,y-lift))
                if i:
                    k=start+5*i
                    for j,m in enumerate(('debris','tar','primer','undercoat')):
                        if j==3 and rng.random()<.41:m='putty'
                        a.face((k+j-5,k+j-4,k+j+1,k+j),m)
            return pts
        for i in range(CRACK_COUNTS[d]):
            small=not near or i>=16
            t=lo+rng.uniform(.009,length) if not small else rng.uniform(lo+.022,hi-.022)
            v=rng.uniform(.11,.47)
            dt=rng.uniform(.002,.018)*rng.choice((1,-1))
            dv=rng.uniform(.14,.665)
            n=rng.randint(6,16) if not small else 6
            w=rng.uniform(.000071,.000203)
            pts=fissure(t,v,dt,dv,w,n)
            if i%3!=1:
                tt,vv,r=pts[n//2]
                fissure(tt,vv,dt*rng.uniform(.28,.64),rng.uniform(-.31,-.155),w*.48,5,True)
            if not small and i%4 in (0,2):
                tt,vv,r=pts[n*2//3]
                fissure(tt,vv,rng.uniform(-.006,-.0024),.202,w*.59,7,True)
    a.finish()


def seal_repairs():
    rng=random.Random(SEED+323)
    a=Batch('Squeeze_out')
    for d,dt,length,c,width in FAILURES:
        ts=bed_stations(d)
        for j in range(40):
            th=rng.uniform(0,tau)
            radius=rng.uniform(.54,1.21)
            t=bounds(d)[0]+dt+radius*length*cos(th)
            v=c+radius*width*sin(th)
            u,y=bed_sample(d,t,v,ts)
            h=rng.uniform(.00018,.00088)
            a.grain(at(d,t,u-.00007,y-.00008),(h,.95*h,h*rng.uniform(.44,1.23)),
                    rng.choice(['putty','undercoat','debris','primer','putty']),4)
    # Different generations of filler pressed out onto the inner bevel.
    for i,(d,dt,length) in enumerate(((3,.125,.028),(3,.036,.012),(0,.068,.030),(0,.321,.046))):
        rings=[]
        for j in range(25):
            s=j/24; t=bounds(d)[0]+dt+s*length
            r=.00015+.00184*sin(pi*s)**.59*rng.uniform(.87,1.12)
            u=.02021+.00028*sin(7*s+i)+rng.uniform(-.00017,.00016)
            rings.append([at(d,t,u+r*cos(h*tau/8),paint_y(u+.75*r*cos(h*tau/8))+r*1.68*sin(h*tau/8)) for h in range(8)])
        a.loft(rings[::-1] if d==3 else rings,'undercoat' if i else 'putty',True)
    a.finish()
    # A hardened and torn outer ridge. Thin pale lips and a recessed dark core.
    b=Batch('Perished_EPDM')
    for i,(d,dt,length,drift) in enumerate(((3,.008,.019,.0014),(3,.108,.016,-.00092),
                    (3,.221,.012,.00164),(3,.264,.007,-.00121),(0,.275,.02,-.00092))):
        rings=[]
        for j in range(18):
            s=j/17; t=bounds(d)[0]+dt+s*length
            r=.000014+.000685*sin(pi*s)**.75*rng.uniform(.6,1.33)
            h=.00021*sin(159*t)+.00011*cos(302*t)
            u=.00714+h+drift*(s-.5)+.00021*sin(11*s+i)+rng.uniform(-.00012,.00012)
            y=YG-.02283-creep(d,t)+.00016*abs((u-.00742-h)/.001)
            rings.append([at(d,t,u+r*w,y+r*v) for w,v in
                ((-1.8,.35),(-.89,-.41),(-.68,-.18),(.54,-.23),(.98,-1.56),(1.6,-.79),(1.65,.53))])
        b.loft(rings[::-1] if d==3 else rings,['rubber','breaker','bore','bore','breaker','rubber','rubber'],True)
    for j in range(25):
        start=Z0+rng.uniform(.004,.289)
        depth=rng.uniform(.00092,.0028)
        length=rng.uniform(.0017,.0096)
        d0=rng.uniform(-.00074,.00081)
        line=[]
        for i in range(6):
            t=start+length*i/5
            u=max(.00059,depth+i/5*d0+rng.uniform(-.00018,.00016))
            y=YG-.00842-(u-.0011)*1.36 if u<.00241 else YG-.01024-(u-.00241)*.37
            y-=.55*creep(3,t)+.000124*sin(159*t)+.000068
            line.append(at(3,t,u,y))
        b.path(line,[.000042,.00011,.000154,.000131,.000109,.000044],
               rng.choice(['debris','bore','primer','tar']),4)
    b.finish()


def ice_margin():
    """Broken, wind-packed grains and salty ice in the deep rubber trough."""
    rng=random.Random(SEED+693)
    a=Batch('Salt_rind')
    mat('firn',(.388,.454,.484),.46)
    f=Finish('firn')
    n=f.noise(501,3)
    g=f.noise(127,5)
    f.feed('Base Color',f.mix(f.bounds(f.add(n,f.mul(g,.6)),.499,1.083),
                                (.08,.075,.067),(.72,.767,.78)))
    f.feed('Roughness',f.add(.149,f.mul(.518,g)))
    f.normal(f.add(n,g),.0015,.87)
    for d,patches in [(3,[(.0005,.018),(.024,.006),(.046,.039),(.091,.013),(.138,.048),(.19,.011),(.205,.026),(.261,.04)]),
                      (0,[(.001,.025),(.052,.042),(.255,.021),(.329,.047),(.426,.051),(.514,.052)])]:
        for j,(start,length) in enumerate(patches):
            n=int(length/.002)+5
            rings=[]
            for i in range(n+1):
                q=i/n
                t=bounds(d)[0]+start+length*q
                r=(.000147+.00128*max(0,sin(pi*q))**.65)*(1+.43*sin(t*277)+.29*sin(t*739))
                r*=rng.uniform(.61,1.22)
                u=.00168+.00054*cos(218*t)+rng.uniform(-.00042,.00052)
                y=YG-.00914-.42*creep(d,t)-.91*(u-.00168)
                rings.append([at(d,t,max(.00027,u+w*r),y+r*h*rng.uniform(.84,1.26)) for w,h in
                        [(-1.09,.37),(-.76,-.59),(-.24,-1.22),(.32,-1.61),(.78,-1.3),(.98,.51)]])
                if i%3!=0:
                    r0=min(.000811,r*rng.uniform(.18,.66))
                    p=at(d,t,max(r0+.00005,u+.48*r),y-1.12*r)
                    a.grain(p,(r0,1.33*r0,1.11*r0),rng.choice(['firn','crust','bubbles','ice','ice']))
            a.loft(rings[::-1] if d==3 else rings,['ice','firn','firn' if j%3 else 'bubbles','ice','ice','ice'],True)
    # Broken frost and the dust it has scavenged. Stop short of GLASS by
    # sinking the innermost tips into the sloping return of the rubber.
    for j in range(134):
        t=Z0+rng.choice([.003,.027,.074,.094,.125,.16,.193,.205,.266,.276])+rng.uniform(-.012,.014)
        if t<Z0+.001:continue
        u=rng.uniform(.00049,.00417)
        if u<.0011:y=YG-.00651-(u-.00041)*2.78
        elif u<.00241:y=YG-.00842-(u-.0011)*1.36
        else:y=YG-.01024-(u-.00241)*.37
        y-=.46*creep(3,t)+.00014*sin(159*t)
        r=rng.uniform(.000119,.000612)
        p=at(3,t,max(u,r+.000046),y-.000017)
        a.ell(p,(r,r*1.13,1.47*r),rng.choice(['bubbles','thaw','firn','ice','primer']),5,2,.31)
    a.finish()


def seam_dirt():
    a=Batch('Trapped_silt')
    rng=random.Random(SEED+181)
    for d in (0,3,2,1):
        lo,hi=bounds(d)
        for i in range(EDGE_GRAIN_CLUSTERS[d]):
            t=lo+rng.uniform(.001,.369) if i<36 else rng.uniform(lo,hi)
            v=rng.choice((.063,.15,.71,.81))
            for j in range(rng.randint(2,6) if d in (0,3) else 2):
                tt=t+rng.uniform(-.0041,.0041)
                u,y=putty_point(d,tt,v+rng.uniform(-.047,.054))
                r=rng.uniform(.00014,.000543)
                x,y,z=at(d,tt,u-.00013,y-.000062)
                a.grain((x,y,z),(r,r*.66,r*rng.uniform(.56,1.72)),
                      rng.choice(['tar','debris','oxide','putty','crust']),3 if r<.00032 else 4)
    a.finish()

def lifted_edges():
    a=Batch('Unseated_weatherstrip')
    for d,start,length,pull in ((3,Z0+.167,.032,.0027),(0,X0+.032,.037,.0016),
                                 (3,Z0+.051,.017,.0019),(0,X0+.183,.038,.0035)):
        rings=[]
        for i in range(21):
            k=i/20
            t=start+k*length
            lift=pull*sin(k*pi)**1.44*(.9+.16*sin(14*k))
            u=.0049+.0002*sin(176*t)+.00057*(1-sin(pi*k))
            y=YG-.017-creep(d,t)+.0054*(1.-sin(pi*k)**.61)
            sec=[(u-.00045-lift*.5,y-.0006-lift),(u,y-.003),
                 (u+.001,y-.003),(u+.00086,y+.003),
                 (u-.00022-lift*.53,y+.002-lift*.6)]
            rings.append((t,sec))
        profiled(a,d,rings,['rubber','rubber','breaker','tar','rubber'],0)
    a.finish()

def seal_details():
    cracks()
    lifted_edges()
    seam_dirt()



# -- Damage beneath the old paint ------------------------------------------
def paint_y(u):
    if u<.022:return Y0+.002+(.022-u)*3.5
    if u<.025:return Y0+(.025-u)*2/3
    if u>.052:return Y0+u-.052
    return Y0

def chip(a,d,t,u,rt,ru,rng,body='gunmetal'):
    # Jagged exposed patch with curling primer around it. Its outer skin ducks
    # below the enamel so small pointed flakes have no floating outline.
    rot=rng.uniform(-.56,.56)
    N=rng.choice((9,11,15))
    start=len(a.v)
    rays=[]
    for i in range(N):
        theta=(i+rng.uniform(-.23,.23))*tau/N
        r=rng.uniform(.61,1.25)
        rays.append((rt*r*cos(theta),ru*r*sin(theta)))
    for j,(scale,h) in enumerate(((1.23,-.00009),(1.02,.000142),(.79,.000108))):
        for v,w in rays:
            dt=(v*cos(rot)-w*sin(rot))*scale
            du=(w*cos(rot)+v*sin(rot))*scale
            a.v.append(at(d,t+dt,u+du,paint_y(u+du)-h*rng.uniform(.53,1.5)))
    for j in range(2):
        for i in range(N):
            u0=start+j*N+i; v0=start+j*N+(i+1)%N
            a.face((u0,v0,v0+N,u0+N),('undercoat','primer')[j])
    a.v.append(at(d,t,u,paint_y(u)-.000102))
    for i in range(N):
        a.face((start+2*N+i,start+2*N+(i+1)%N,start+3*N),body if rng.random()>.11 else 'debris')

def enamel_flakes():
    a=Batch('Exfoliation')
    rng=random.Random(SEED+433)
    for i in range(CHIP_COUNT):
        if i<35:
            d=3
            t=Z0+rng.uniform(.032,.365)
        elif i<53:
            d=0
            t=X0+rng.uniform(.002,.541)
        else:
            d=i%4;lo,hi=bounds(d);t=rng.uniform(lo,hi)
        u=rng.uniform(.025,.03) if i%3 else rng.uniform(.03,.049)
        r=rng.uniform(.00045,.00248)*(.55 if i%5==1 else 1)
        m=rng.choice(['zinc','oxide','gunmetal','gunmetal','debris'])
        chip(a,d,t,u,r,r*rng.uniform(.35,.891),rng,m)
        if i%3==0:
            chip(a,d,t+rng.uniform(-.003,.003),u+.0021,r*.37,r*.29,rng,'oxide')
    # Wrench slips near the replacement heads, one ragged scrape down the bead.
    for t,u in [(Z0+.052,.036),(Z0+.225,.036),(Z0+.13,.027)]:
        for j in range(10):
            theta=rng.uniform(-1.84,5.1)
            radius=rng.uniform(.0095,.014)
            pts=[]
            for k in range(6):
                ang=theta+k*.071
                q=u+radius*cos(ang)+rng.uniform(-.000058,.000058)
                pts.append(at(3,t+radius*sin(ang),q,paint_y(q)-.000033))
            a.path(pts,[.000032,.000073,.000129,.000087,.000054,.000032],
                rng.choice(['zinc','primer','bright','gunmetal']),4)
    for j in range(15):
        t=Z0+.124+.00484*j
        u=.025+.002*sin(j*.213)+rng.uniform(-.001,.001)
        chip(a,3,t,u,rng.uniform(.002,.004),rng.uniform(.00037,.0013),rng,'gunmetal')
    a.finish()

def staining():
    # Rust runs have soft, translucent margins and a dense precipitate line.
    mat('tea_stain',(.192,.055,.012),.42)
    a=Batch('Mineral_runs')
    rng=random.Random(SEED+519)
    strength=[]
    def streak(x,y,z,length,width,power):
        idx=len(a.v)
        direction=rng.uniform(-.07,.07)
        for j in range(18):
            k=j/17.
            dx=width*(.56*sin(k*7.12)+.18*sin(k*19.5))*.44
            r=(1.22-.83*k)*width*rng.uniform(.78,1.22)
            for i,(m,b) in enumerate(((-1.5,0),(-.59,.39),(-.37,.85),(.18,.62),(.69,.24),(1.5,0))):
                a.v.append((x+dx+m*r+length*k*direction,y-.000048-.000057*(1-m*m),z-length*k))
                strength.append(power*b*max(0.,sin(k*pi))**.46*rng.uniform(.81,1.15))
                if j>0 and i>0:
                    v=idx+j*6+i
                    a.face((v-1,v,v-6,v-7),'tea_stain')
    for i in range(13):
        x=X0-.036+rng.uniform(-.007,.011)
        h=rng.uniform(.015,.069)
        z=Z0+(.219 if i<6 else .049 if i<10 else .164)
        streak(x,Y0,z,h,rng.uniform(.00073,.0034),rng.uniform(.31,.93))
    for i in range(12):
        x=(X1+.036 if i%2 else X0-.036)+rng.uniform(-.005,.005)
        streak(x,Y0,Z0+.214+.154*(i//2),rng.uniform(.048,.133),rng.uniform(.002,.008),.68)
    for t,u,h in ((.073,.0421,.02),(.1508,.0426,.031),(.23,.038,.054),(.051,.035,.03)):
        for j in range(3):
            streak(X0-u+rng.uniform(-.002,.002),Y0,Z0+t-.002,h*rng.uniform(.7,1.1),
                   rng.uniform(.0006,.0023),rng.uniform(.5,.87))
    for x in WEEP_CENTRES:
        streak(x,Y0,WEEP_HEIGHT-.005,.024,.0062,.86)
    o=a.finish()
    attr=o.data.attributes.new('FRAME_oxide_depth','FLOAT','POINT')
    attr.data.foreach_set('value',strength)
    f=Finish('tea_stain')
    n=f.node('ShaderNodeAttribute'); n.attribute_name='FRAME_oxide_depth'
    d=f.noise(317,4)
    f.feed('Base Color',f.mix(f.bounds(d,.247,.706),(.064,.026,.011),(.315,.106,.023)))
    f.feed('Alpha',f.mul(n.outputs['Fac'],f.bounds(f.add(d,f.mul(.47,f.noise(846,3))),.407,.953)))
    f.normal(d,.00061,.71)

def injuries():
    enamel_flakes()
    staining()


# -- Moisture on the sash ONLY. The pane itself and its runnels belong to GLASS.

def dew_material():
    p=mat('water',(.925,.973,.995),.057)
    p.inputs['IOR'].default_value=1.333
    p.inputs['Transmission Weight'].default_value=.995
    p.inputs['Coat Weight'].default_value=.73
    p.inputs['Coat Roughness'].default_value=.065
    p.inputs['Coat IOR'].default_value=1.42
    # In Cycles, disabling refractive caustics otherwise produces a black
    # silhouette under a transparent bead. Transmit just the shadow rays.
    for k in ('water','ice'):
        f=Finish(k)
        transparent=f.node('ShaderNodeBsdfTransparent')
        transparent.inputs[0].default_value=(.821,.843,.88,1)
        mix=f.node('ShaderNodeMixShader')
        f.connect(f.node('ShaderNodeLightPath').outputs['Is Shadow Ray'],mix.inputs[0])
        if k=='water':
            # Dominant straight-through component on very shallow deposits,
            # leaving the meniscus with its full reflection and refraction.
            thin=f.node('ShaderNodeBsdfTransparent')
            thin.inputs[0].default_value=(.979,.985,.987,1.)
            weight=f.node('ShaderNodeFresnel')
            weight.inputs[0].default_value=1.333
            shell=f.node('ShaderNodeMixShader')
            f.connect(f.add(.18,f.mul(6.,weight.outputs[0])),shell.inputs[0])
            f.connect(thin.outputs[0],shell.inputs[1])
            f.connect(f.p.outputs[0],shell.inputs[2])
            f.connect(shell.outputs[0],mix.inputs[1])
        else:
            f.connect(f.p.outputs[0],mix.inputs[1])
        f.connect(transparent.outputs[0],mix.inputs[2])
        f.connect(mix.outputs[0],f.nt.nodes.get('Material Output').inputs['Surface'])
    p=mat('oiled',(.012,.014,.014),.118)
    p.inputs['IOR'].default_value=1.34
    p=mat('bubbles',(.51,.597,.646),.29)
    p.inputs['IOR'].default_value=B.ICE_IOR
    p.inputs['Transmission Weight'].default_value=.36

def on_seal(d,t):
    return at(d,t,.00739+.00021*sin(t*159)+.00011*cos(t*302),YG-.02277-creep(d,t))

def bead(a,x,y,z,r,stretch,m,n=9,k=5):
    # Rings bulge at the lower end, slightly flatter contact patch toward the wall.
    rings=[]
    for j in range(k+1):
        phi=(j/k-.5)*2.97
        w=cos(phi)*(1-.22*sin(phi))
        rings.append([(x+r*w*cos(tau*i/n)+r*.06*sin(phi*2),
                      y+.79*r*w*sin(tau*i/n)+.075*r*sin(phi),
                      z+stretch*r*sin(phi)) for i in range(n)])
    a.loft(rings,m,True)

def wet_lip():
    a=Batch('Seal_meniscus')
    rng=random.Random(WET_SEED)
    # Long reflective crescents collect between the seating ribs at the bottom.
    for j,(t,length) in enumerate(((.004,.085),(.116,.032),(.169,.093),(.299,.021),
                                   (.384,.035),(.463,.093),(.583,.022))):
        pts=[]; sizes=[]
        for i in range(19):
            v=i/18
            x,y,z=on_seal(0,X0+t+length*v)
            pts.append((x,y+.0001*sin(v*7.64),z+.00057*cos(v*6.78+j)))
            sizes.append((sin(v*pi)**.4+.022)*(.00091+.00029*sin(16*v+j)))
        a.path(pts,sizes,'water' if j%3 else 'ice',8)
    for i in range(47):
        t=X0+rng.uniform(.006,.584)
        x,y,z=on_seal(0,t)
        r=rng.uniform(.00043,.00192)
        a.ell((x,y+.00022,z+rng.uniform(-.0011,.00026)),
            (r*rng.uniform(1.24,2.46),r*.88,r*.83),rng.choice(['ice','water']),9,4,.098)
    # A dark old trail in the groove and beads on the other side of the raised lip.
    pts=[]; sizes=[]
    for i in range(91):
        t=Z0+.002+.00382*i
        x,y,z=on_seal(3,t)
        pts.append((x+.00032+.00024*cos(87*t),y+.00024,z))
        sizes.append((.00055+.00017*sin(114*t)+.000093*cos(335*t))*min(1,(i+.23)/4,(90.26-i)/5))
    a.path(pts,sizes,'oiled',6)
    for j in range(13):
        t=Z0+rng.uniform(.004,.344)
        x,y,z=on_seal(3,t)
        r=rng.uniform(.00035,.00124)
        bead(a,x-.00062,y+.00017,z,r,rng.uniform(1.,1.49),'water')
    a.finish()

def cold_spray():
    a=Batch('Thaw_spray')
    rng=random.Random(WET_SEED+43)
    for i in range(SASH_MICRODROPS):
        t=Z0+rng.choice((.038,.062,.081,.137,.176,.26,.308))+rng.gauss(0,.0068)
        u=rng.uniform(.0256,.051)
        if (.025<t-Z0<.042 and u<.042) or min(abs(t-Z0-.052),abs(t-Z0-.225))<.009 and abs(u-.036)<.01:
            continue
        r=.000126+rng.random()**3*.00124
        x,y,z=at(3,t,u,paint_y(u))
        bead(a,x,y-.05*r,z,r,1.09+r*329,'water',8 if r>.0006 else 6,4 if r>.0006 else 3)
    for t,u,r in ((.065,.027,.00137),(.113,.034,.0018),(.126,.0349,.00096),(.212,.038,.00186),
                  (.119,.026,.00088),(.249,.027,.00208),(.319,.041,.00131)):
        bead(a,X0-u,Y0-.0001,Z0+t,r,1.39,'water',14,9)
    a.finish()

def rim_frost():
    """Tiny colonies of white rime and trapped air on the black rubber, separate
    from the much larger optical patterns on the heated pane."""
    a=Batch('Gasket_rime')
    rng=random.Random(THAW_SEED+49)
    # Nuclei on the sharp shoulder of the strip and on the lower caulk lip.
    for i in range(FROZEN_CLUSTERS):
        d=0 if i<14 else 3
        if d==0:
            t=X0+rng.choice([.009,.031,.146,.232,.397,.549])+rng.uniform(-.008,.008)
        else:
            t=Z0+rng.choice([.031,.045,.149,.202,.313])+rng.uniform(-.008,.008)
        r=rng.uniform(.00061,.00194)
        centre=.00284+rng.uniform(-.00026,.00052)
        for j in range(14):
            tt=t+rng.gauss(0,.0041)
            u=max(.00146,min(.00383,centre+rng.gauss(0,.00056)))
            y=YG-.0103-(u-.00243)*.41-.46*creep(d,tt)
            x,y,z=at(d,tt,u,y)
            w=min(.00087,r*rng.uniform(.146,.782))
            size=(1.7*w,.93*w,w) if d==0 else (w,.87*w,1.51*w)
            a.grain((x,y,z),size,rng.choice(['bubbles','crust','ice','snow','ice']),4)
    a.finish()

def thawing_drop(name,keys,radius):
    # A little globule runs down the *outer* gasket rib. Bake the trajectory
    # every two frames against the undulating surface, no driver or time handler.
    a=Batch(name)
    bead(a,0,0,0,radius,1.,'thaw',16,11)
    for t,h in ((.39,.32),(-.12,-.47),(-.58,.11)):
        a.ell((t*radius,-.48*radius,h*radius),(.07*radius,)*3,'bubbles',6,3)
    ob=a.finish()
    for (f0,t0,h0),(f1,t1,h1) in zip(keys,keys[1:]):
        for f in list(range(f0,f1,2))+[f1]:
            v=(f-f0)/(f1-f0)
            s=v*v*(3-2*v)
            t=Z0+t0+(t1-t0)*s
            stretch=h0+(h1-h0)*s
            x,y,z=on_seal(3,t)
            ob.location=(x+.00027+.00048*sin(113*t),y-.00046,z)
            ob.scale=(1/sqrt(stretch),1/sqrt(stretch),stretch)
            ob.keyframe_insert(data_path='location',frame=f)
            ob.keyframe_insert(data_path='scale',frame=f)


def refrozen_pool(a,b,x1,x2,index,rng):
    """A shallow tongue of ice following the rubber trough. Even the little
    inclusions stay below the clear aperture and outside pane thickness."""
    def wall(x,v):
        h=sin(pi*min(1,max(0,(x-x1)/(x2-x1))))**.45
        w=(.0051+.00201*sin(x*275)+.00081*cos(x*731)+.0011*cos(x*56))*h
        y=YG-.00922-w*v-.00027*sin(x*674+v*4)
        thick=(.00392+.00051*sin(x*134+index)+.00042*cos(x*592+v))*h
        u=.00507+.00184*v-thick*(1-v*.18)+.00016*cos(x*617-v*6)
        return y,Z0-max(.00051,u)
    rings=[]
    segments=37
    for j in range(segments+1):
        x=x1+(x2-x1)*j/segments
        ring=[(x,YG-.008,Z0-.0068)]
        for v in (0,.07,.22,.52,.81,.95,1):
            y,z=wall(x,v)
            ring.append((x,y,z-.00059*(v==0)-.00094*(v==1)))
        ring.append((x,ring[-1][1]-.0002,Z0-.0071))
        rings.append(ring)
    a.loft(rings,'ice',True)
    for i in range(19):
        x=rng.uniform(x1+.001,x2-.001)
        v=rng.choice((.09,.17,.71,.92))
        y,z=wall(x,v)
        r=rng.uniform(.000135,.000536)
        a.ell((x,y,z-.00019),(.99*r,1.45*r,r),'bubbles' if i%3 else 'crust',5,2,.27)
        if i%3==0:
            # Fine pale stress fracture partially buried in the clear portion.
            pts=[]
            for j in range(6):
                v=.06+.16*j
                xx=x+.00048*sin(151*x+j)+j*.00026
                y,z=wall(xx,v)
                pts.append((xx,y,z-.000026))
            b.path(pts,[.000037,.000114,.000082,.000096,.000073,.000032],'bubbles',4)
    # A few fractured protrusions curl over the outer ridge.
    for i in range(4):
        x=rng.uniform(x1+.005,x2-.004)
        y,z=wall(x,.92)
        w=rng.uniform(.00059,.0012)
        b.path([(x,y+.00071,z-.00098),(x,y-.00054,z-.00059),
                (x+.0003,y-.0016,z-.00121),(x+.00061,y-.0021,z-.0023)],
               [w,w*.84,w*.63,w*.28],'ice',6)

def frozen_fillets():
    a=Batch('Trapped_ice')
    b=Batch('Stress_fissures')
    rng=random.Random(THAW_SEED+676)
    for i,(x1,x2) in enumerate(((X0+.0017,X0+.056),(X0+.067,X0+.086),
                       (B.RUNOFF_X[0]-.018,B.RUNOFF_X[0]+.027),
                       (B.RUNOFF_X[0]+.051,B.RUNOFF_X[0]+.064),
                       (B.RUNOFF_X[1]-.009,B.RUNOFF_X[1]+.041))):
        refrozen_pool(a,b,x1,x2,i,rng)
    a.finish();b.finish()

def gasket_melt():
    dew_material()
    p=mat('thaw',(.295,.342,.337),.072,.09)
    p.inputs['Transmission Weight'].default_value=.61
    p.inputs['IOR'].default_value=1.333
    p.inputs['Coat Weight'].default_value=.96
    p.inputs['Coat Roughness'].default_value=.049
    wet_lip()
    frozen_fillets()
    cold_spray()
    rim_frost()
    thawing_drop('Thaw_on_rib',[(1,.243,1.18),(17,.24,1.33),(22,.239,1.59),
        (36,.178,1.82),(39,.175,1.29),(53,.173,1.19),(65,.166,1.5),(76,.124,1.86),
        (85,.088,1.32),(97,.087,1.18),(112,.081,1.51),(120,.053,1.6)],.00204)
    thawing_drop('Small_thaw',[(1,.069,1.25),(23,.066,1.29),(34,.051,1.48),
        (61,.048,1.24),(86,.046,1.47),(96,.014,1.66),(104,.007,1.09),(120,.006,.99)],.00149)


def baked_paint(k,amount):
    f=Finish(k)
    # Hammered powder coat under hand oil and a bloom of dust.
    peel=f.noise(630,3)
    haze=f.noise(34,4)
    grime=f.noise(121,4,(1.41,.74,.49))
    colour=craft._source(f.nt,f.p.inputs['Base Color'])
    mix=f.add(f.mul(.503,peel),f.mul(.497,grime))
    tarnish=f.bounds(f.add(f.mul(haze,.42),f.mul(mix,.58)),.455,.673)
    blend=f.mix(f.mul(tarnish,amount),colour,(.077,.064,.039))
    speck=f.bounds(f.add(f.mul(haze,.27),f.mul(peel,.73)),.668,.721)
    f.feed('Base Color',f.mix(f.mul(.76,speck),blend,(.238,.221,.177)))
    f.feed('Roughness',f.add(f.add(.181,f.mul(grime,.347)),f.mul(.164,tarnish)))
    f.normal(f.add(peel,f.mul(.49,haze)),.000346,.61)

def glass_face():
    # Thin scratch shield over the seven-segment display. Mostly transmission,
    # with an angle-dependent reflection from the sky outside the hut.
    p=mat('polycarbonate',(.033,.041,.048),.207,.09)
    f=Finish('polycarbonate')
    v=f.node('ShaderNodeBsdfTransparent')
    v.inputs[0].default_value=(.96,.981,.986,1.)
    a=f.node('ShaderNodeMixShader')
    weight=f.node('ShaderNodeFresnel')
    weight.inputs[0].default_value=1.48
    f.connect(f.add(.032,f.mul(1.35,weight.outputs[0])),a.inputs[0])
    f.connect(v.outputs[0],a.inputs[1])
    f.connect(p.outputs[0],a.inputs[2])
    f.connect(a.outputs[0],f.nt.nodes.get('Material Output').inputs['Surface'])
    f.normal(f.noise(870,2,(.135,.9,1.2)),.000063,.4)

def cabinet_patina():
    for k,w in [('buff',.427),('blue',.29),('aqua',.32),('navy',.21),('ochre',.307),
                ('black',.257),('breaker',.34),('red',.25),('jade',.11)]:
        baked_paint(k,w)
    for j in range(LED_CHANNELS):
        f=Finish('bus%02d'%j)
        v=f.node('ShaderNodeLayerWeight')
        v.inputs['Blend'].default_value=.37
        color=craft._source(f.nt,f.p.inputs['Emission Color'])
        f.feed('Emission Color',f.mix(f.mul(v.outputs['Facing'],.86),color,(.008,.013,.003)))
    mat('adhesive',(.228,.174,.089),.54,.016)
    mat('test_paper',(.652,.437,.18),.53)
    mat('stamp',(.064,.076,.088),.56)
    glass_face()

def calibration(a,x,z):
    # Dated self-adhesive test spot, a mark in ballpoint and a little glue left by
    # the previous one. The code is generic and local to this instrument.
    rng=random.Random(RACK_SEED+810)
    y=R-.00035
    a.disc(x+.0017,y,z-.0008,.0104,.00019,'adhesive',25)
    a.disc(x,y-.00018,z,.0101,.00048,'test_paper',32)
    a.disc(x,y-.00064,z,.00843,.00013,'stamp',32)
    a.disc(x,y-.00076,z,.00797,.00016,'test_paper',32)
    label('24',x,y-.001,z-.0018,.0058,'stamp',-.08,1.02)
    label('TEST',x,y-.001,z+.00336,.00252,'stamp',-.08,.92)
    for j in range(5):
        theta=rng.uniform(-2.2,.46)
        a.disc(x+.00837*cos(theta),y-.00087,z+.00837*sin(theta),.00046,.00026,'buff',6)
    a.path([(x-.011,y-.00136,z-.003),(x-.006,y-.00136,z-.006),
        (x-.002,y-.00133,z-.0029),(x+.009,y-.00124,z+.0006)],.00028,'navy',4)

def pitting(a,x,z):
    rng=random.Random(RACK_SEED+112)
    for i in range(46):
        t=rng.uniform(-pi,pi)
        r=rng.uniform(.0152,.019)
        w=rng.uniform(.00012,.00053)
        a.ell((x+cos(t)*r,R-.00025,z+sin(t)*r),(w,.00014,w*.694),
              rng.choice(['adhesive','debris','slate','gunmetal','buff']),5,2,.25)
    for j in range(15):
        t=rng.uniform(-2.8,1.8)
        r=rng.uniform(.0152,.0164)
        pts=[(x+r*cos(t+i*.045),R-.00032,z+r*sin(t+i*.045)) for i in range(7)]
        a.path(pts,[.000041,.00012,.00023,.000155,.000142,.000084,.000053],
               rng.choice(['brass','zinc','slate','debris']),4)

def squared_pilot(a,x,y,z,r,m):
    # Small chamfered jewel retained by a proud, rounded black plastic lip.
    ring=[(-1,-.76),(-.76,-1),(.76,-1),(1,-.76),(1,.76),(.76,1),(-.76,1),(-1,.76)]
    def shell(depth,scale):
        return [(x+dx*r*scale,y-depth,z+dz*r*scale) for dx,dz in ring]
    a.loft([shell(-.002,1.49),shell(.0032,1.49),shell(.0041,1.37),shell(.0043,1.16)],'breaker')
    a.loft([shell(.00427,1.037),shell(.00561,1.014),shell(.00647,.861),shell(.00669,.67)],m,True)

def readable_details(a,x,z):
    rng=random.Random(RACK_SEED+66)
    # Thin wipe traces on shield, outer bezel fasteners and trapped lint.
    a.box((x,R-.01424,z),(.077,.0006,.039),'polycarbonate')
    for i in range(14):
        t=rng.uniform(-.032,.03)
        v=rng.uniform(-.016,.016)
        a.path([(x+t+k*.00063,R-.01455,z+v+.00084*sin(k*.21+i)) for k in range(5)],
               [.000026,.000056,.000098,.000047,.000022],'gunmetal',3)
    for side in (-1,1):
        for j in range(17):
            r=rng.uniform(.000137,.00037)
            a.ell((x+rng.uniform(-.037,.037),R-.0144,z+side*.0195+rng.uniform(-.0004,.0004)),
                  (r,.00021,r*.83),rng.choice(['zinc','buff','debris']),5,2,.147)



def field_mark():
    """Remnant of an aluminium inspection tab above the older screw."""
    a=Batch('Stripped_foil')
    rng=random.Random(FITTINGS_SEED+361)
    mat('tag_stock',(.236,.251,.213),.453,.47)
    f=Finish('tag_stock')
    n=f.noise(332,4)
    f.feed('Base Color',f.mix(f.bounds(n,.337,.68),(.163,.174,.145),(.363,.387,.312)))
    f.normal(f.add(n,f.mul(.4,f.noise(1149,2))),.00031,.56)
    mat('worn_ink',(.042,.059,.074),.57,.13)
    f=Finish('worn_ink')
    f.feed('Alpha',f.bounds(f.noise(724,3),.32,.57))
    x=X0-.0393; z=Z0+.271
    lean=.038
    # Slightly lifting corner at the right. One regular edge from the stamp,
    # the other split along the direction of the backing fibres.
    def pnt(u,v,d):
        h=max(0,(v+.33*u-.0102)*151)**2*.00134
        return (x+u+lean*v,Y0-d-h,z+v-lean*u)
    rows=[]
    for i in range(31):
        u=(i/30-.5)*.0175
        low=-.0125+rng.uniform(-.00039,.00029)+.0026*(u<-.0061)
        high=.0127+.00058*sin(i*.43)+rng.uniform(-.00054,.00045)-.0025*exp(-((i-5)/4.2)**2)
        high+=.0021*exp(-((i-27)/5.3)**2)
        rows.append([pnt(u,v,d) for v,d in ((low,.000144),(low,.00051),(-.0081,.00051),
                 (.0053,.00051),(.009,.00051),(high,.00051),(high,.000153),(.006,.000153),(-.008,.000153))])
    a.loft(rows[::-1],'tag_stock')
    mat('old_resin',(.256,.19,.114),.53)
    f=Finish('old_resin')
    f.feed('Alpha',f.bounds(f.noise(241,4),.392,.668))
    a.box((x-.00019,Y0-.000074,z+.0012),(.0192,.00021,.029),'old_resin',lean)
    label(B.SITE_NO,x+.00014,Y0-.00059,z-.0017,.00683,'worn_ink',lean,.92)
    for k in (-1,1):
        a.box(pnt(.00005,.0061*k-.0016,.000559),(.0141,.000085,.00053),'worn_ink',lean)
    for i in range(7):
        a.box(pnt(-.006+.002*i,.0061,.000559),(.00033,.000089,.00158),'worn_ink',lean)
    for i in range(27):
        u=rng.uniform(-.0087,.0087)
        v=rng.uniform(-.012,.009)
        r=rng.uniform(.000097,.00036)
        a.ell(pnt(u,v,.00055),(r,.000139,1.4*r),rng.choice(['zinc','primer','tag_stock','oxide']),5,2,.29)
    a.finish()


# -- Marks left by two generations of heated glazing -----------------------
def service_history():
    rng=random.Random(SEED+820)
    a=Batch('Obsolete_pilots')
    b=Batch('Heat_strip_ID')
    # The abandoned pilot holes have a sliver of turned steel inside a flange
    # of swollen rust. An approximately elliptical collar follows chipped paint.
    mat('bore',(.009,.007,.006),.78)
    mat('cuprous',(.093,.25,.182),.69,.27)
    mat('bloom',(.41,.153,.036),.78,.17)
    mat('graphite',(.049,.042,.038),.56,.12)
    mat('old_plate',(.056,.075,.071),.39,.46)
    mat('gilt',(.66,.547,.285),.37,.39)
    for k in ('cuprous','bloom','graphite','old_plate','gilt'):
        f=Finish(k)
        n=f.noise(794,3)
        s=f.noise(136,4)
        base=craft._source(f.nt,f.p.inputs['Base Color'])
        f.feed('Base Color',f.mix(f.bounds(f.add(n,f.mul(s,.43)),.671,.944),base,(.09,.047,.019)))
        f.feed('Roughness',f.add(f.mul(.48,n),.239))
        f.normal(f.add(n,s),.00052,.68)
    for t,u in ((.073,.0421),(.1508,.0426)):
        x=X0-u; z=Z0+t
        r=[rng.uniform(.865,1.13)+.097*sin(i*3*tau/45+t*655)+.064*sin(i*8*tau/45) for i in range(45)]
        lathe(a,x,Y0,z,[(lambda i:.0042*r[i],-.00018),(lambda i:.00331*r[i],.00031),
              (.00232,.00046),(.00194,.00041),(.00162,.000026)],
              ['primer','oxide','gunmetal','brass','bore'],45)
        for i in range(47):
            th=rng.uniform(0,tau)
            r=rng.uniform(.0022,.0043)
            rr=rng.uniform(.00014,.00054)
            a.grain((x+cos(th)*r,Y0-.00019,z+sin(th)*r),(rr,.56*rr,1.18*rr),
                rng.choice(['oxide','bloom','debris','primer']))
        for j in range(3):
            th=rng.uniform(-2.8,1.05)
            r=rng.uniform(.0038,.0049)
            a.path([(x+r*cos(th+.12*k),Y0-.000047,z+r*sin(th+.12*k)) for k in range(6)],
                   [.00002,.000123,.000092,.000072,.000051,.000024],rng.choice(['debris','zinc','oxide']),3)
    a.finish()
    # Black anodised heater plate. Chipped screen printing, edge dents and an
    # oversize pop rivet where the old zinc one pulled through.
    x=X0-.0367; z=Z0+.1115; tilt=-pi*.5+.036
    def q(l,h,w):
        return (x+l*cos(tilt)+h*sin(tilt),Y0-w,z+h*cos(tilt)-l*sin(tilt))
    def strip(l,h,w,length,ht,thick,m):
        b.box(q(l,h,w),(length,thick,ht),m,tilt)
    def plate_outline(L,H,r,d):
        return [q(l,h,d) for l,h in ((-L,-H+r),(-L+r,-H),(L-r,-H),(L,-H+r),
                   (L,H-r),(L-r,H),(-L+r,H),(-L,H-r))]
    b.loft([plate_outline(.0251,.00845,.00169,-.0001),plate_outline(.0253,.0086,.0017,.00071),
            plate_outline(.0251,.00844,.00163,.00101)],'zinc')
    b.loft([plate_outline(.02497,.00839,.00156,.00097),plate_outline(.0249,.00833,.0015,.00108)],'old_plate')
    for sign in (-1,1):
        strip(0,sign*.00699,.001114,.0462,.00023,.000094,'gilt')
        strip(sign*.02328,0,.001114,.00022,.01383,.000094,'gilt')
        strip(sign*.01562,0,.001114,.00021,.01384,.000094,'gilt')
        xx,yy,zz=q(sign*.01952,.00038*sign,.00104)
        s=1 if sign==1 else 1.21
        lathe(b,xx,yy,zz,[(.00269*s,-.00032),(.00267*s,.00032),(.00227*s,.00068),
                (.00133*s,.00096),(.00086*s,.00093),(.00074*s,.00012)],
                 ['oxide','zinc' if sign==1 else 'brass','bright','zinc','gunmetal','bore'],16)
        for k in range(10):
            ang=rng.uniform(-3.14,.13); rad=.00264*s
            r=rng.uniform(.00013,.00048)
            b.grain((xx+rad*cos(ang),yy-.00011,zz+rad*sin(ang)),(r,.67*r,r*.83),
                    rng.choice(['oxide','debris','cuprous','bloom']))
    strip(0,-.00045,.001124,.0311,.00028,.000084,'gilt')
    label('HTR  48 V',*q(-.0003,.00304,.001198),.00378,'chalk',tilt,.905)
    label('S/N  1073',*q(.00022,-.00373,.001195),.00321,'gilt',tilt,.93)
    for i in range(37):
        l=rng.uniform(-.023,.023)
        h=rng.choice((.00823,-.00822))+rng.uniform(-.00036,.00032)
        b.grain(q(l,h,.001076),(rng.uniform(.00019,.00055),.000093,rng.uniform(.00018,.00112)),
                rng.choice(['debris','old_plate','oxide','zinc']))
    for j in range(19):
        l=rng.uniform(-.02,.016)
        h=rng.uniform(-.0073,.007)
        b.path([q(l,h,.00121),q(l+.0018,h+.00044,.00122),q(l+.0033,h+.00083,.00118)],
            [.00002,rng.uniform(.000063,.000148),.00003],rng.choice(['graphite','slate','zinc']),3)
    b.finish()
    inspection_tape(rng)
    heater_stub(rng)
    seal_repairs()
    ice_margin()


def inspection_tape(rng):
    # The upper corner of the checked inspection tape has come unstuck. The
    # torn fibers, retained print and paper all deform with the gust.
    mat('ochre_paper',(.617,.388,.112),.55)
    f=Finish('ochre_paper')
    n=f.noise(895,3,(.55,1.,1.63))
    h=f.noise(136,4)
    tone=f.bounds(f.add(h,f.mul(.49,n)),.42,1.01)
    f.feed('Base Color',f.mix(tone,(.471,.244,.087),(.816,.735,.479)))
    f.normal(f.add(n,h),.00026,.48)
    a=Batch('Check_tape')
    x=X0-.03635; z=Z0+.182
    lean=.097
    def p(u,v,d):
        return (x+u+v*lean,Y0-d,z+v-u*lean)
    a.box(p(-.00027,.001,.000061),(.0202,.000174,.036),'old_resin',lean)
    rows=[]
    for i in range(23):
        u=(i/22-.5)*.0193
        low=-.0142+.0011*cos(i*.49)+rng.uniform(-.00126,.00131)
        high=.01543+.00062*sin(i*.72)+rng.uniform(-.00067,.00051)
        rows.append([p(u,v,d) for v,d in [(low,.00011),(low,.000448),(-.0093,.000438),
            (.0059,.00044),(.008,.000454),(.011,.000476),(.0131,.000462),(high,.000456),
            (high,.000118),(.012,.000113),(.007,.000109),(-.008,.000114)]])
    a.loft(rows[::-1],'ochre_paper')
    for u in (-.00768,.00768):
        a.box(p(u,-.001,.000473),(.00038,.000088,.021),'oxide',lean)
    for v in (-.0095,.002,.0093):
        a.box(p(0,v,.000483),(.01575,.000085,.00039),'oxide',lean)
    # Grease pencil. The pressure trails off at either end of the mark.
    strokes=[ [(-5.4,-1),(-3.6,-.3),(-1.9,-.9),(-2.3,-2.4),(-3.86,-3.22),
                (-2.45,-3.2),(-2.26,-4.91),(-3.32,-6.29),(-5.06,-6.5),(-5.64,-5.67)],
              [(-1.1,-7.61),(-.27,-4.84),(1.53,-.52),(1.8,.35)],
              [(2.2,-1.92),(2.97,-.63),(4.4,-.47),(5.06,-1.16),(4.81,-2.89),
              (2.16,-5.94),(3.03,-6.32),(5.52,-5.97)],
              [(-4.8,5.4),(-2.36,3.68),(1.92,7.76),(5.48,11.82)] ]
    for j,stroke in enumerate(strokes):
        k=len(stroke)
        a.path([p(u*.001,v*.001,.000637) for u,v in stroke],
               [rng.uniform(.00032,.00044)*(.36 if i in (0,k-1) else 1.) for i in range(k)],
               'graphite' if j<3 else 'navy',4)
    for i in range(14):
        xx,yy,zz=rows[i+2][7]
        a.path([(xx,yy+.00012,zz-.0002),(xx+.0002,yy+.00005,zz+rng.uniform(.0004,.00162))],
                [.00012,.000044],rng.choice(['buff','chalk','ochre_paper']),3)
    for j in range(25):
        u=rng.uniform(-.0094,.0094)
        v=rng.choice([rng.uniform(-.012,.012),rng.uniform(-.013,-.009)])
        r=rng.uniform(.00013,.00049)
        a.grain(p(u,v,.00047),(r,.00013,1.17*r),rng.choice(['debris','bloom','buff','graphite']),3)
    ob=a.finish()
    # Curl around a diagonal crease retaining contact at all times.
    weights=[]
    for v in ob.data.vertices:
        u=v.co.x-x
        s=min(1.45,max(0,(v.co.z-z-.00865+u*.36)/.0085))
        if v.index<8:s=0.
        weights.append(s*s)
        v.co.y-=.00152*s*s
        v.co.z-=.00054*s*s
    ob.shape_key_add(name='FRAME_Glued')
    ob.data.shape_keys.name='FRAME_Loose_tape'
    k=ob.shape_key_add(name='FRAME_Lift')
    for v,w in zip(k.data,weights):
        v.co.y-=.0044*w
        v.co.z-=.0029*w
        v.co.x-=.00124*w
    keys=[]
    for i in range(1,123,3):
        g=sum(exp(-((i-j)/7.)**2) for j in B.GUSTS)
        keys.append((i,min(1,(.22+.81*g)*rng.uniform(.25,1.18))))
    key(k,'value',keys)


def heater_stub(rng):
    # Clipped remains of the old heater return, captured by a folded lug.
    a=Batch('Bonding_lug')
    x=X0-.035; z=Z0+.02; y=Y0-.003
    def pt(u,v,w):
        return (x+.001*u,y-.001*w,z+.001*v)
    # Back edge of lug lies beneath the patch screw's rubber washer.
    runs=[(-5.,.22),(-10.,.38),(-11.,1.2),(-12.,3.38),(-13.3,4.1),
          (-15.8,4.18),(-16.9,3.12),(-17.4,.73),(-18.6,.27),(-20.,.24)]
    a.loft([[pt(u,v,w+offset) for u,offset in ((-3.6,-.56),(3.6,-.56),(3.6,.48),(-3.6,.48))]
            for v,w in runs],'brass')
    for k in (-1,1):
        a.path([pt(k*3.41,v,w+.44) for v,w in runs],.000128,'cuprous',4)
    a.path([pt(-10,-18.9,2),pt(-8,-16,2),pt(-5,-14.6,2),pt(4,-14.35,2),
            pt(7,-13.77,2.2),pt(11,-10.9,2.4),pt(12,-7.1,2.8)],
            [.00188,.002,.00212,.00219,.00211,.002,.00192],'red',9)
    a.rod(pt(11.72,-7.82,2.76),pt(12.24,-6.3,2.9),.00184,'breaker',9)
    for i in range(6):
        h=i*tau/6
        a.path([pt(12+.82*cos(h),-7,2.87+.82*sin(h)),pt(12.6+.89*cos(h),-5.1,3.1+.78*sin(h)),
                pt(12.6+rng.uniform(-1.42,1.24),rng.uniform(-4.9,-2),rng.uniform(2.23,4.36))],
              .00032,'cuprous' if i in (1,3) else 'brass',5)
    a.finish()


def broken_washers():
    a=Batch('Rusted_flange')
    rng=random.Random(FITTINGS_SEED+234)
    # Weather runs on the narrow upper and east faces; broad rusty halos at
    # the two old latch holes. Keep repairs clear of the glazing.
    for side in (1,2,3):
        lo,hi=bounds(side)
        for i in range(ANCHORS[side]):
            if side==3 and i<3:continue
            t=lo+.052+(hi-lo-.104)*i/(ANCHORS[side]-1)
            x,y,z=at(side,t,.036,Y0)
            if int(x*100+300*z)%10>=4:continue
            for j in range(2):
                length=rng.uniform(.016,.053) if side!=2 else rng.uniform(.008,.012)
                w=rng.uniform(.00117,.00314)
                points=[]
                for k in range(9):
                    v=k/8
                    points.append((x+.005*(j-.5)+.00133*sin(k*1.1+j),Y0+w*.82,z-.005-length*v))
                a.path(points,[w*(1.-v*.087)*rng.uniform(.91,1.22) for v in range(9)],
                       'oxide' if j==0 else 'debris',5)
            chip(a,side,t+.004,.0255,.00721,.00275,rng,'oxide')
    a.finish()


def sump():
    """Water caught in the trough below the pane, spilling down the outside
    of the sash at its low point. The pulse travels out from that point."""
    rng=random.Random(THAW_SEED+390)
    a=Batch('Melt_lens')
    b=Batch('Stranded_sediment')
    p=mat('wash',(.092,.134,.116),.082,.18)
    p.inputs['IOR'].default_value=1.333
    p.inputs['Transmission Weight'].default_value=.56
    p.inputs['Coat Weight'].default_value=.94
    p.inputs['Coat Roughness'].default_value=.061
    start=X0+.226; end=X0+.394; low=X0+.321
    rings=[]; masks=[]
    def contour(x,v):
        k=(x-start)/(end-start)
        amplitude=max(0,sin(pi*k))**.36
        y0=YG-.0094+.00119*cos(x*141)+.00028*sin(x*402)
        y1=YG-.0105-(.01061+.0015*sin(116*x)+.00043*sin(x*343)+.00024*sin(x*744))*amplitude
        z=Z0-.00412+amplitude*.00308-.00024*sin(pi*v)-.00282*v**7
        z+=.000143*sin(235*x+v*4)+.00011*sin(x*412+v*9)+.000053*cos(x*981-v*6)
        return y0+v*(y1-y0),z
    for i in range(115):
        x=start+(end-start)*i/114
        ring=[(x,YG-.0088,Z0-.008)]
        masks.append(0.)
        for v in (0,.11,.28,.56,.74,.85,.91,.963,1.):
            y,z=contour(x,v)
            ring.append((x,y,z))
            masks.append(max(0,sin(pi*v))**.38)
        ring.append((x,ring[-1][1]+.00048,Z0-.00716))
        masks.append(0.)
        rings.append(ring)
    a.loft(rings,'wash',True)
    ob=a.finish()
    ob.shape_key_add(name='FRAME_Still')
    spills=(21,62,108)
    for i in range(7):
        k=ob.shape_key_add(name='FRAME_Ripple_%d'%i,from_mix=False)
        for v,mask in zip(k.data,masks):
            r=sqrt((v.co.x-low)**2+(v.co.y-YG+.021)**2)
            w=(r-i*.007)*212
            v.co.z+=mask*.00058*cos(w*1.82)*exp(-.39*w*w-i*.25)
        keys=[]
        for frame in spills:
            t=frame+i
            keys.extend([(t-1,0.),(t,1.),(t+1,0.)])
        key(k,'value',keys)
    ob.data.shape_keys.name='FRAME_Capillary_wave'
    # Broken mineral shore lines following the water level and dammed by sand.
    for j,(off,length) in enumerate([(.094,.035),(.138,.013),(.173,.052),(.235,.037),
                                      (.283,.032),(.323,.061),(.415,.042),(.524,.021)]):
        ps=[]; rs=[]
        for i in range(18):
            v=i/17
            x=X0+off+length*v
            x,y,z=on_seal(0,x)
            y+=.00026*sin(v*6+j)
            z+=.00064+.00061*sin(v*7.3+j)+.00014*sin(v*23)+rng.uniform(-.00022,.00022)
            ps.append((x,y,z))
            rs.append(.000036+.00031*max(0,sin(pi*v))**.55*rng.uniform(.4,1.32))
        b.path(ps,rs,['undercoat','primer','debris','firn'][j%4],4)
    for i in range(23):
        x=start+rng.choice([.012,.041,.117,.161])+rng.uniform(-.009,.007)
        v=rng.choice([.041,.123,.91,.978])
        y,z=contour(x,v)
        r=rng.uniform(.00046,.00181)
        m=rng.choice(['oxide','putty','debris','firn','bubbles','primer','gunmetal','ice'])
        b.ell((x,y,z-.00018),(1.43*r,r*.86,min(.00081,r*.67)),m,6,2,.47)
        for j in range(3):
            xx=x+rng.uniform(-.0026,.0026)
            y,z=contour(xx,v)
            b.grain((xx,y,z-.00012),(r*.43,r*.33,.00032),m)
    for j in range(14):
        x=rng.uniform(start+.007,end-.006)
        y,z=contour(x,rng.uniform(.26,.78))
        r=rng.uniform(.00014,.00057)
        b.ell((x,y,z-.00025),(r,.91*r,r*.85),'bubbles' if j%3 else 'thaw',6,3)
    # Windblown fibres trapped where the old seal bends around the corner.
    for j in range(9):
        x=X0+rng.choice([.028,.051,.152,.228,.409,.475])+rng.uniform(-.011,.007)
        dist=rng.uniform(.005,.013)
        marks=[]
        for i in range(9):
            xx=x+dist*i/8
            y=YG-.0177+.0036*sin(i*.464+j)
            z=Z0-.00456+.00056*sin(i*.84+j)+.09*(y-YG+.0177)
            marks.append((xx,y,z))
        b.path(marks,[.000052,.00015,.00013,.000158,.00011,.00012,.000085,.000071,.00003],
               rng.choice(['debris','oxide','primer','chalk']),3)
    b.finish()
    # A trickle turns down, follows the putty and rolls off into the dent in
    # the sill. Re-key each event with different durations rather than looping.
    a=Batch('Overrun')
    bead(a,0,0,0,.00248,1.,'thaw',14,9)
    drop=a.finish()
    for j,t in enumerate(spills):
        for dt,u,depth,w,h in ((-18,.0028,.012,.13,.16),(-9,.0029,.0154,.64,.58),
                (-3,.0034,.0178,.98,.74),(0,.00436,.02129,1.24,1.06),
                (2,.00671,.02374,1.1,1.27),(4,.01015,.0241,.88,1.31),
                (6,.01327,.0329,.82,1.05),(7,.0156,.03693,.95,1.21),
                (8,.01727,.03931,.86,1.37),(9,.02,.0468,.77,1.31),
                (10,.023,.05313,.78,1.71),(11,.0295,.05469,.69,2.21),
                (12,.038,.0551,.68,2.44),(13,.05,.0556,.76,2.31),
                (14,.056,.056,1.38,.51),(16,.057,.059,.02,.03)):
            drop.location=(low+.00065*sin(j*3+dt*.4),YG-depth,Z0-u)
            drop.scale=(w,w*.92,h)
            drop.keyframe_insert(data_path='location',frame=t+dt)
            drop.keyframe_insert(data_path='scale',frame=t+dt)
        for dt,d,u in ((17,.059,.057),(-19,.012,.0028)):
            drop.location=(low,YG-d,Z0-u)
            drop.scale=(.00001,)*3
            drop.keyframe_insert(data_path='location',frame=t+dt)
            drop.keyframe_insert(data_path='scale',frame=t+dt)
    for fc in drop.animation_data.action.fcurves:
        for p in fc.keyframe_points:p.interpolation='LINEAR'


def build():
    """Add one FRAME collection without changing global scene settings."""
    global C
    C=bpy.data.collections.new('FRAME')
    bpy.context.scene.collection.children.link(C)
    M.clear()
    materials()
    grain_finish()
    cabinet_patina()
    casing()
    seal_details()
    gasket_melt()
    flashing()
    injuries()
    hardware()
    field_mark()
    service_history()
    latch_ticket()
    sump()
    broken_washers()
    weeps()
    exposure()
    cabinet_light()
    worklight_feeder()
    auxiliary()
