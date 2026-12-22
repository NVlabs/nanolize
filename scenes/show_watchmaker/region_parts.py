"""Les pièces. All dimensions below are mm relative to the green insert surface.
Each bench job has a local matrix, and children may have their own matrices.
A Batch bakes small static solids together. Every independent rotor gets a Batch.

Layout is expressed in the survey's nominal XY millimetres. build() registers
the whole patch to the back right corner of base.PARTS_XY and to base.TOP.
The assembled placement list is at the end of this module. T() takes XYZ,
yaw, pitch and roll, in millimetres and radians. Solids start at local z=0.

The main close details live in works(), oscillator(), the three wrist dial
routines and strap(). sorted_parts() contains the four piles of wheels.
To add a bench job use a new Batch and a dedicated random.Random(SEED+n)
so the arrangements timed with the camera are undisturbed. Spinning pieces
and flexible paper are baked during build. The scene has no callbacks.
Round two additions begin at fob(). overflow_stock places parts against the
original tray geometry. castoffs fits the additional straps to the objects
already in the pan. Keep these calls in order after the corresponding supports.
"""
import bpy, base, random, math, sys
from mathutils import Matrix, Vector, Euler
from math import sin,cos,pi,tau,atan2,hypot
import craft

# Layout and main stock counts. Separate pockets of cast-offs and plate
# hardware are inventoried in addition to this sorted stock.
OPEN_CASE=(-198,-174,.32,25,True)
SILVER_CASE=(-316,-187,-.199,27,False)
TRENCH=(-221,-270,.297)
AUTOMATIC=(-161,-289,-.092)
RECTANGULAR=(-303,-253,-1.31)
TRAY=(-318,-74,.101)
ENAMEL_PAN=(-334,-334,-.22)
RAISED_HINGE=-.081
SEED=2649
TRAY_WHEELS=28
SCREWS=74
STEMS=27
PINIONS=18
BLANKS=19
JEWELS=13
FILINGS=39
CHAIN_LINKS=55
DROP_LINKS=4
GLASS_POT_SCREWS=27
PHIAL_PINS=19
REAR_WASHERS=22
STOCK_BEATS=(5.98,4.83,5.13)
STOCK_PHASES=(3,1,2.7)
CELL_X=(-103,-66,-23,18,57,103)
SHOPS=('Vidal','L. Roy','Favre','Noël','Gaston')
P='PARTS_'
U=random.Random(SEED)
u=U.uniform
pick=U.choice
I=Matrix.Identity(4)
mats={}

def pigment(key,rgb,rough=.41,metal=0,texture=0,alpha=1):
    m=bpy.data.materials.new(P+key)
    m.use_nodes=True
    m.diffuse_color=(*rgb,alpha)
    p=craft.principled(m)
    for k,v in [('Base Color',(*rgb,1)),('Metallic',metal),('Roughness',rough),('Alpha',alpha)]:
        p.inputs[k].default_value=v
    if texture: craft.vary(m,hue=.011,value=.22,rough=.21,scale=texture)
    mats[key]=m
    return m

def materials():
    for m,c,r in [
        ('argent',(.69,.704,.66),.245),('steel',(.37,.423,.47),.29),
        ('brass',(.72,.415,.106),.29),('gold',(.94,.622,.225),.218),
        ('rose',(.70,.317,.163),.265),('black',(.095,.086,.077),.32),
        ('blue',(.034,.088,.25),.225),('nickel',(.46,.454,.385),.35),
        ('bronze',(.294,.146,.052),.39),('tin',(.50,.54,.55),.22)]:
        pigment(m,c,r,.93,182)
    for m,c,r in [
        ('ink',(.025,.019,.018),.53),('ruby',(.42,.008,.038),.17),
        ('red',(.53,.055,.022),.33),('ivory',(.818,.767,.62),.28),
        ('linen',(.56,.46,.29),.77),('paper',(.735,.67,.527),.72),
        ('rust',(.195,.076,.037),.66),('cocoa',(.147,.041,.018),.5),
        ('midnight',(.027,.036,.055),.42),('edge',(.362,.168,.057),.58),
        ('walnut',(.14,.058,.023),.49),('honey',(.294,.142,.049),.46),
        ('wash',(.167,.233,.204),.69),('enamel',(.685,.642,.52),.27),
        ('lilac',(.438,.385,.49),.69),('pencil',(.145,.125,.102),.7),
        ('cork',(.39,.21,.077),.68),('tape',(.71,.40,.14),.58)]:
        pigment(m,c,r,0,155 if m not in ('ink','ruby','red','pencil') else 0)
    pigment('tube',(.538,.622,.656),.18,.426,38,.27)
    pigment('mica',(.49,.538,.586),.125,.39,0,.048)
    pigment('crystal',(.83,.911,.912),.104,.38,0,.13)
    pigment('amber',(.355,.10,.014),.175,.27,80,.86)
    pigment('aqua',(.102,.328,.285),.16,.31,98,.64)
    pigment('oil',(.072,.05,.023),.21,.12,180,.59)

def surface(key,scale,dark,light,depth,contrast=3.2,fine=0,metal=0,rough=.49):
    """Two scales of wear. The long axis is local to the grain or to the strap."""
    m=mats.get(key) or pigment(key,dark,rough,metal)
    n=m.node_tree.nodes.new; link=m.node_tree.links.new
    p=craft.principled(m)
    coords=n('ShaderNodeTexCoord').outputs['Object']
    vec=n('ShaderNodeVectorMath'); vec.operation='MULTIPLY'
    vec.inputs[1].default_value=scale; link(coords,vec.inputs[0])
    a=craft._noise(m.node_tree,1,4.5,coords=vec.outputs[0],rough=.66)
    a.inputs['Distortion'].default_value=.47
    def remap(x,c):
        return craft._math(m.node_tree,'MULTIPLY',craft._math(m.node_tree,'SUBTRACT',x,.5- .5/c),c,clamp=True)
    fac=remap(a.outputs['Fac'],contrast)
    if fine:
        grain=craft._noise(m.node_tree,fine,2.4,coords=coords)
        g=remap(grain.outputs[0],3.6)
        fac=craft._math(m.node_tree,'ADD',craft._math(m.node_tree,'MULTIPLY',fac,.79),craft._math(m.node_tree,'MULTIPLY',g,.21))
    link(craft._mix_color(m.node_tree,fac,dark,light),p.inputs['Base Color'])
    val=craft._math(m.node_tree,'ADD',rough+.151,craft._math(m.node_tree,'MULTIPLY',-.30,fac),clamp=True)
    link(val,p.inputs['Roughness'])
    bump=n('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.48
    bump.inputs['Distance'].default_value=.001*depth
    link(fac,bump.inputs['Height']); link(bump.outputs['Normal'],p.inputs['Normal'])
    return m

def finish_surfaces():
    for name,sc in [('walnut',(27,700,602)),('endgrain',(527,27,480)),('honey',(690,48,670)),('cedar',(49,454,615))]:
        mid=name in ('honey','cedar')
        surface(name,sc,(.063,.016,.009) if mid else (.021,.009,.004),
                (.423,.205,.069) if mid else (.212,.061,.021),.088,4,1480,rough=.45)
    surface('cork',(651,731,722),(.096,.035,.011),(.62,.348,.139),.25,5.3,1303,rough=.69)
    surface('cocoa',(471,172,142),(.038,.009,.006),(.239,.061,.021),.173,3.8,1452,rough=.466)
    surface('oxblood',(252,168,92),(.051,.007,.008),(.27,.044,.029),.125,4.3,1265,rough=.417)
    surface('seal',(211,359,888),(.014,.009,.006),(.066,.048,.036),.18,4.1,1055,rough=.4)
    surface('wash',(161,125,152),(.033,.054,.047),(.164,.201,.143),.092,2.9,1664,rough=.78)
    surface('velvet',(72,109,175),(.081,.019,.017),(.238,.067,.052),.056,2.2,1787,rough=.79)
    surface('paper',(109,188,177),(.45,.39,.288),(.741,.707,.586),.077,2.1,1293,rough=.74)
    surface('linen',(69,55,126),(.278,.183,.093),(.613,.515,.353),.091,2.53,1242,rough=.746)
    surface('enamel',(87,61,120),(.338,.317,.243),(.781,.731,.546),.041,1.71,970,rough=.292)
    surface('oldplating',(42,768,272),(.251,.119,.046),(.645,.446,.197),.019,2.56,1730,metal=.85,rough=.37)
    surface('palladium',(654,45,270),(.244,.235,.217),(.654,.661,.63),.019,2.825,1550,metal=.935,rough=.32)
    surface('tarnish',(110,175,217),(.038,.021,.014),(.26,.139,.042),.08,4.2,1325,metal=.64,rough=.418)
    surface('fibre',(288,72,160),(.156,.107,.049),(.596,.364,.153),.135,4.3,1019,rough=.617)
    pigment('ochre',(.67,.344,.05),.54)
    pigment('crimson',(.297,.011,.01),.365)
    pigment('charcoal',(.046,.042,.032),.61)
    pigment('wax',(.281,.117,.031),.36,0,153,.73)
    pigment('hairline',(.91,.936,.861),.283,.49)
    pigment('violet',(.188,.049,.303),.261,.754)
    pigment('script',(.065,.056,.082),.646,0,242)
    # Streaks from cutting and burnishing. Mix with existing variation on alloys.
    for key in ('blue','argent','tin','nickel','steel','gold','rose','bronze','brass'):
        mat=mats[key]; nt=mat.node_tree; p=craft.principled(mat)
        coord=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
        sc=nt.nodes.new('ShaderNodeVectorMath'); sc.operation='MULTIPLY'
        sc.inputs[1].default_value=(121.,1794.,558.)
        nt.links.new(coord,sc.inputs[0])
        tex=craft._noise(nt,1,2,coords=sc.outputs[0])
        bump=nt.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value=.34
        bump.inputs['Distance'].default_value=.000018
        nt.links.new(tex.outputs[0],bump.inputs['Height']); nt.links.new(bump.outputs[0],p.inputs['Normal'])
        p.inputs['Anisotropic'].default_value=.29
        rough=craft._source(nt,p.inputs['Roughness'],'VALUE')
        streak=craft._math(nt,'MULTIPLY',.188,craft._math(nt,'SUBTRACT',tex.outputs[0],.47))
        nt.links.new(craft._math(nt,'ADD',rough,streak,True),p.inputs['Roughness'])
    # Better edge read through the necks, and unobstructed vision through watch crystals.
    for name,rim in [('crystal',.074),('aqua',.373),('amber',.672)]:
        m=mats[name]; nt=m.node_tree; p=craft.principled(m)
        weight=nt.nodes.new('ShaderNodeFresnel')
        weight.inputs[0].default_value=1.484
        alpha=craft._math(nt,'ADD',rim,craft._math(nt,'MULTIPLY',weight.outputs[0],1.28),True)
        nt.links.new(alpha,p.inputs['Alpha'])

def T(x=0,y=0,z=0,a=0,rx=0,ry=0):
    return Matrix.Translation((x,y,z)) @ Euler((rx,ry,a),'XYZ').to_matrix().to_4x4()

def polar(r,t):
    return (r*cos(t),r*sin(t))

def place(o,M):
    col.objects.link(o)
    o.location=origin+M.translation*.001
    o.rotation_mode='XYZ'
    o.rotation_euler=M.to_euler()
    return o

class Batch:
    def __init__(self,name,A=I):
        self.name=P+name
        self.A=A
        self.v=[]; self.f=[]; self.mi=[]; self.sm=[]; self.ids={}
    def mesh(self,M,vs,fs,m,smooth=False):
        start=len(self.v)
        self.v.extend(tuple(M @ Vector(p)) for p in vs)
        a=len(self.f)
        self.f.extend(tuple(start+i for i in q) for q in fs)
        n=len(self.f)-a
        self.mi.extend([self.ids.setdefault(m,len(self.ids))]*n)
        self.sm.extend([smooth]*n if isinstance(smooth,bool) else smooth)
    def end(self):
        if not self.v: return
        me=bpy.data.meshes.new(self.name)
        me.from_pydata([(x*.001,y*.001,z*.001) for x,y,z in self.v],[],self.f)
        for m in self.ids: me.materials.append(mats[m])
        me.polygons.foreach_set('material_index',self.mi)
        me.polygons.foreach_set('use_smooth',self.sm)
        me.update()
        return place(bpy.data.objects.new(self.name,me),self.A)
    def text(self,M,body,size,m='ink',slant=0):
        cr=bpy.data.curves.new(self.name+'_type','FONT')
        cr.body=body; cr.size=size*.001; cr.shear=slant
        cr.align_x='CENTER'; cr.align_y='CENTER'
        cr.resolution_u=3
        cr.materials.append(mats[m])
        return place(bpy.data.objects.new(self.name+'_type',cr),self.A @ M)

def stack(b,M,rows,m,close=False,smooth=False):
    # series of ccw sections running up the outside of a solid
    k=len(rows); n=len(rows[0]); fs=[]; sm=[]
    for j in range(k if close else k-1):
        a=j*n; d=((j+1)%k)*n
        fs.extend((a+i,a+(i+1)%n,d+(i+1)%n,d+i) for i in range(n))
        sm.extend([smooth if isinstance(smooth,bool) else smooth[j]]*n)
    if not close:
        fs += [tuple(reversed(range(n))),tuple(range((k-1)*n,k*n))]
        sm += [False,False]
    b.mesh(M,[p for row in rows for p in row],fs,m,sm)

def turn(b,M,profile,m,n=40,close=False,smooth=True):
    circ=[polar(1,i*tau/n) for i in range(n)]
    stack(b,M,[[(x*r,y*r,z) for x,y in circ] for r,z in profile],m,close,smooth)

def disc(b,M,r,h,m,n=32,f=.08):
    f=0 if r<.591 else min(r*.23,h*.42,f)
    profile=[(r-f,0),(r,f),(r,h-f),(r-f,h)] if f else [(r,0),(r,h)]
    turn(b,M,profile,m,n)

def ring(b,M,r,w,h,m,n=40,f=.09):
    f=min(h*.42,w*.4,f)
    profile=[(r,0),(r,h-f),(r-f,h),(r-w+f,h),(r-w,h-f),(r-w,0)] if f else [(r,0),(r,h),(r-w,h),(r-w,0)]
    turn(b,M,profile,m,n,True,[True,True,False,True,True,False] if f else [True,False,True,False])

def path(b,M,pts,r,m,n=6,loop=False):
    ps=[Vector(v) for v in pts]
    rows=[]; axis=None
    for j,p in enumerate(ps):
        d=(ps[(j+1)%len(ps) if loop else min(j+1,len(ps)-1)]-ps[j-1 if loop else max(0,j-1)]).normalized()
        if axis is None: axis=Vector((0,0,1) if abs(d.z)<.93 else (1,0,0))
        v=d.cross(axis).normalized(); axis=v.cross(d).normalized()
        rows.append([tuple(p+r*(axis*cos(tau*i/n)+v*sin(tau*i/n))) for i in range(n)])
    stack(b,M,rows,m,loop,True)

def rounded(w,d,r,n=4):
    if r<=0: return [(w/2,d/2),(-w/2,d/2),(-w/2,-d/2),(w/2,-d/2)]
    return [(x*(w/2-r)+r*cos((j+i/n)*pi/2),y*(d/2-r)+r*sin((j+i/n)*pi/2))
            for j,(x,y) in enumerate([(1,1),(-1,1),(-1,-1),(1,-1)]) for i in range(n+1)]

def rect(b,M,w,d,h,m,f=0,r=0,n=3):
    f=min(f,w*.38,d*.38,h*.43)
    lev=[(f,0),(0,f),(0,h-f),(f,h)] if f else [(0,0),(0,h)]
    stack(b,M,[[(x,y,z) for x,y in rounded(w-2*l,d-2*l,max(.001,r-l) if r else 0,n)] for l,z in lev],m)

def plate(b,M,pts,h,m):
    if sum(x*pts[(i+1)%len(pts)][1]-y*pts[(i+1)%len(pts)][0] for i,(x,y) in enumerate(pts))<0: pts=pts[::-1]
    stack(b,M,[[(x,y,z) for x,y in pts] for z in (0,h)],m)

def gear(b,M,r,m='brass',teeth=32,arms=5,h=.49):
    # cut steel or gilded brass, pierced with tapered spokes
    inset=min(.14*r,1.78*r/teeth)
    loop=[polar(r-inset*k,(j+off)*tau/teeth) for j in range(teeth) for off,k in [(.12,1),(.32,0),(.62,0),(.84,1)]]
    if arms==0:
        plate(b,M,loop,h,m)
    else:
        ri=r*.765
        k=2 if teeth<26 else 1
        inner=[polar(ri,tau*(j+.03*k)/(teeth*k)) for j in range(teeth*k)]
        N=len(loop); K=len(inner); F=N+K
        vs=[(x,y,z) for z in (0,h) for x,y in loop+inner]
        fs=[(j,(j+1)%N,(j+1)%N+F,j+F) for j in range(N)]
        fs+=[(N+j,N+j+F,N+(j+1)%K+F,N+(j+1)%K) for j in range(K)]
        for j in range(teeth):
            q=[(4*j+i)%N for i in range(5)]+[N+(k*j+i)%K for i in range(k,-1,-1)]
            fs.append(tuple(reversed(q)))
            fs.append(tuple(v+F for v in q))
        b.mesh(M,vs,fs,m)
        for i in range(arms):
            plate(b,M @ T(a=tau*i/arms),[(r*x,r*y) for x,y in [(0,-.093),(.235,-.053),(.72,-.04),(.79,-.08),(.79,.08),(.72,.04),(.235,.053),(0,.093)]],h*.93,m)
        ring(b,M,r*.223,r*.124,h*1.1,m,16,0)

def screw(b,M,r=1.22,m='blue',torn=False):
    # two real cheeks with a recessed, blackened screwdriver slot
    disc(b,M,r,r*.237,m,16,r*.072)
    disc(b,M@T(z=.226*r),r*.966,r*.025,'ink',16,0)
    for side in (0,1):
        pts=[]
        for z,rad in [(.23,1),(.383,1),(.505,.886)]:
            half=.122 if not torn else .15
            a=math.asin(half/rad)
            row=[(*polar(rad*r,a+(pi-2*a)*j/9),r*z) for j in range(10)]
            if torn:
                row.extend([(-r*.468,r*half,r*z),(-r*.21,r*(half+.236),r*z),
                            (.012*r,r*(half+.071),r*z),(.21*r,r*half,r*z)])
            pts.append(row)
        stack(b,M@T(a=side*pi),pts,m,False,[True,False])
    if torn:
        chip(b,M@T(-.29*r,.407*r,.508*r,.564),.633*r,.233*r,'palladium')
        chip(b,M@T(.17*r,-.329*r,.509*r,-.593),.819*r,.134*r,'palladium')

def jewel(b,M,r):
    disc(b,M,r,.36,'gold',18)
    turn(b,M@T(z=.33),[(r*.75,0),(r*.65,.19),(r*.38,.31)],'ruby',14)
    disc(b,M@T(z=.63),r*.17,.07,'tin',10,0)

def spring(b,M,r,loops=4.25,m='steel',h=1.3,n=32):
    rows=[]
    for i in range(int(loops*n)):
        t=tau*i/n
        R=r*(.112+.888*i/(loops*n))
        rows.append([(*polar(R+d,t),z) for d,z in [(0,0),(0,h),(.13,h),(.13,0)]])
    stack(b,M,rows,m,False,[False]*(len(rows)-1))

def rotor(b,mode,beat=5,phase=2,step=.13,offset=0):
    """Spin around the LOCAL staff. Keys extend beyond shutter range."""
    o=b.end()
    pivot=place(bpy.data.objects.new(b.name+'_arbor',None),b.A)
    pivot.empty_display_size=.002
    o.parent=pivot
    o.location=(0,0,0)
    o.rotation_euler=(0,0,0)
    def key(f,a):
        o.rotation_euler.z=offset+a
        o.keyframe_insert('rotation_euler',index=2,frame=f)
    if mode=='balance':
        for f in range(-3,125): key(f,step*sin((f-phase)*pi/beat))
    else:
        for i in range(-4,int(126/beat)+2):
            a=i*step if mode=='index' else (-1)**i*step
            f=i*beat+phase
            key(f+.48,a)
            key(f+beat-.34,a)
    action=o.animation_data.action
    action.name=b.name+'_beat'
    for k in action.fcurves[0].keyframe_points: k.interpolation='LINEAR'

def hand(b,M,r,w,m,kind=0):
    if kind==0:
        pts=[(-.17,-.09),(-.24,.23),(-.45,.61),(0,1),(.45,.61),(.24,.23),(.17,-.09)]
    elif kind==1:
        pts=[(-.17,-.24),(-.16,.64),(-.49,.79),(0,1),(.49,.79),(.16,.64),(.17,-.24)]
    else:
        pts=[(-.66,-.235),(-.27,-.08),(-.19,.93),(0,1),(.19,.93),(.27,-.08),(.66,-.235)]
    plate(b,M,[(x*w,y*r) for x,y in pts],.15,m)
    ring(b,M,w*.48,w*.25,.17,m,12,0)

def hands(b,M,r,minute=44,sec=27,beat=5,phase=0):
    hand(b,M@T(a=-(11+minute/60)*tau/12),r*.58,r*.123,'blue')
    hand(b,M@T(z=.19,a=-minute*tau/60),r*.887,r*.084,'midnight',1)
    if sec is not None:
        h=Batch(b.name[len(P):]+'_seconde',b.A@M@T(z=.415))
        ticking_red_hand(h,r,minute==44)
        rotor(h,'index',beat,phase,-tau*beat/1440,-tau*sec/60)
    disc(b,M@T(z=.39),r*.052,.36,'gold',18)
    disc(b,M@T(z=.75),r*.028,.05,'black',12,0)

# Period dial painting. The three coordinates of each knot are X, Y and pen width.
NUMERALS={
'0':[(0,5,.62),(2.1,4.1,1.24),(2.79,.27,1.84),(2.14,-3.58,1.44),(0,-5,.64),(-2,-3.89,1.39),(-2.73,.22,1.72),(-1.91,4.15,1.29),(0,5,.62)],
'1':[(-2.14,3.1,.58),(-.09,5.05,1.16),(.14,3.9,1.46),(.12,-3.57,1.72),(-.31,-4.73,.88),(-2.09,-4.91,.4),(-.23,-4.81,.65),(2.35,-4.8,.54)],
'2':[(-1.88,2.32,1.96),(-2.4,3.42,.79),(-1.04,4.92,.68),(1.32,4.79,1.033),(2.41,2.99,1.88),(1.45,.24,1.23),(-1.88,-3.23,.67),(-2.5,-4.92,.54),(-1.26,-4.19,1.28),(1.88,-4.64,1.52),(2.97,-3.4,.47)],
'3':[(-2,3.3,1.76),(-1.28,4.63,.66),(.8,4.95,.87),(2.03,3.11,1.76),(1.31,1.18,1.28),(-1.19,.25,.71),(.43,.58,.76),(2.38,-1.26,1.91),(1.39,-4.24,1.18),(-1.14,-4.91,.69),(-2.19,-3.86,.91),(-2.21,-3.08,1.88)],
'4':[(2.97,-1.01,.83),(-2.99,-1.03,.93),(1.14,5.21,.74),(1.11,.24,1.64),(1.12,-4.67,1.88),(2.81,-4.98,.46),(-.68,-4.89,.49)],
'5':[(2.56,5.38,.71),(1.44,4.27,1.43),(-1.75,4.42,1.61),(-1.93,.52,.53),(.01,1.11,.79),(2.42,-.69,1.58),(2.06,-3.66,1.34),(-.45,-4.94,.84),(-2.58,-4.12,.61),(-2.46,-3.16,1.79)],
'6':[(2.18,3.28,1.91),(1.19,4.95,.71),(-1.02,4.28,.96),(-2.65,.36,1.76),(-2.51,-3.26,1.54),(-.22,-4.92,.69),(2.18,-3.36,1.6),(1.97,-.36,1.6),(.45,1.04,.84),(-2.61,-.42,.51)],
'7':[(-2.82,2.59,.47),(-2.43,4.76,.69),(.77,4.47,1.66),(2.82,4.82,1.03),(1.27,1.97,.74),(-.71,-2.28,1.43),(-.71,-5.34,1.63)],
'8':[(-1.4,.01,.59),(-2.73,-2.37,1.21),(-1.65,-4.59,1.18),(.91,-4.86,.63),(2.61,-3.25,.99),(1.87,-1.14,1.77),(-1.64,1.4,1.39),(-2.26,3.49,1.26),(-.55,4.98,.66),(1.66,4.63,.84),(2.46,3.09,1.29),(1.44,1.42,.6),(-1.4,.01,.59)],
}
NUMERALS['9']=[(-x,-y,w) for x,y,w in NUMERALS['6']]

def cardinal(controls,n=4):
    v=[Vector(p) for p in controls]
    v=[v[0]]+v+[v[-1]]
    for p,a,b,q in zip(v,v[1:],v[2:],v[3:]):
        for i in range(n):
            t=i/n
            yield a+.5*t*((b-p)+t*((2*p-5*a+4*b-q)+t*(3*a-3*b+q-p)))
    yield v[-2]

def lettering(b,M,knots,m,f=1,shear=0,steps=4):
    pts=list(cardinal(knots,steps))
    vs=[]; fs=[]
    for i,(x,y,w) in enumerate(pts):
        d=pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]
        d.z=0; d.normalize()
        for s in [-.5,.5]:
            vs.append(((x+shear*y-s*d.y*w)*f,(y+s*d.x*w)*f,0.))
        if i: fs.append((2*i-2,2*i,2*i+1,2*i-1))
    b.mesh(M,vs,fs,m)

def arabic(b,M,string,h,m):
    for i,c in enumerate(string):
        lettering(b,M@T((i-.5*(len(string)-1))*.703*h,0),NUMERALS[c],m,h/10,.103,4)

def chapter(b,M,r,style=0,cut=0):
    # styles 0 painted enamel, 1 gilt baton, 2 Roman, 3 radium
    face=['ivory','rail','bone','midnight'][style]
    ink=['ink','gilt','ink','paper'][style]
    if cut:
        ring(b,M,r,r*cut,.39,face,84)
    else: disc(b,M,r,.39,face,84)
    Z=M@T(z=.392)
    for i in range(60):
        t=-i*tau/60
        length=(.052 if i%5 else (.084 if style in (2,0) else .174))*r
        width=(.014 if i%5 else (.027 if style in (0,2) else .067))*r
        D=Z@T(a=t)@T(0,.947*r-length*.5)
        if style==1 and cut and i%15==0:
            D=D@T(0,length*.389,0)
            length*=.211
        rect(b,D,width,length,.046,ink if i%5 or style!=0 else 'crimson')
        if not i%5:
            if style==0:
                disc(b,D@T(0,-.748*length,.005),.331,.038,'ink',10,0)
            if style in [1,3] and not (style==1 and cut and i%15==0):
                rect(b,D@T(z=.043),width,length,.125,'gold' if style==1 else 'argent',.06)
                rect(b,D@T(z=.172),.5*width,.817*length,.069,'linen' if style==3 else 'oldplating')
    ring(b,Z,r*.953,.187,.026,ink,72,0)
    if style in (0,2):
        ring(b,Z,r*.888,.139,.022,ink,64,0)
        for i in range(12):
            t=-i*tau/12
            D=Z @ T(-sin(t)*r*.703,cos(t)*r*.703,.061)
            if style==2:
                number=['XII','I','II','III','IIII','V','VI','VII','VIII','IX','X','XI'][i]
                b.text(D@T(a=t),number,r*.281,ink)
            else:
                arabic(b,D,str(i or 12),r*.193 if i!=6 else r*.167,ink if i else 'crimson')
    if cut:
        ring(b,Z,r*(1-cut)+.37,.46,.13,'gold' if style==1 else 'tin',64)
    else:
        b.text(Z@T(0,r*.423,.02),'ANCRE' if style==0 else '15  RUBIS',r*.141,ink,.175)
        b.text(Z@T(0,r*.304,.021),'•   15 RUBIS   •' if style==0 else '•   •   •',r*.077,ink)
        disc(b,Z,.81,.066,'ink',18)
        ring(b,Z,1.44,.38,.13,'brass',24)
        if not style:
            L=Z@T(0,-.377*r,.01)
            for rad in [.061,.095,.13,.162,.214,.231]:
                ring(b,L,r*rad,.077,.022,'pencil' if rad<.162 else 'ink',36,0)
            for i in range(30):
                rect(b,L@T(a=tau*i/30)@T(0,.193*r,.024),.151,.94 if i%5==0 else .43,.029,'ink')
            for i,c in enumerate(('60','15','30','45')):
                b.text(L@T(*polar(r*.123,pi/2-i*pi/2),.058),c,r*.061,'ink')
            if r>20:
                sub=Batch('Petite_seconde',b.A@L@T(z=.085))
                hand(sub,I,r*.211,.712,'blue',2)
                rotor(sub,'index',4.8,.31,-tau*4.8/1440,-tau*8/60)
                disc(b,L@T(z=.219),.46,.11,'brass',12)
    # worn edges and spots in the baked glaze
    for i in range(14):
        g=u(0,tau)
        chip(b,Z@T(a=g)@T(r*u(.962,.993),0,.002,pi/2),u(.236,.931),u(.064,.283),pick(['tarnish','nickel','pencil']))


def crown(b,M,r,m):
    turn(b,M,[(.42*r,0),(.54*r,r*.46),(r*.92,r*.53),(r,r*.77),(.93*r,r*1.13),(.72*r,r*1.32),(.34*r,r*1.38)],m,24)
    for j in range(20):
        rect(b,M@T(a=j*tau/20)@T(.953*r,0,.612*r),r*.14,r*.125,r*.57,m,.047)
    disc(b,M@T(z=r*1.355),.431*r,.11,'black',18)

def pocketbow(b,M,r,m):
    C=M@T(0,r-.74,4.7,rx=-pi/2)
    turn(b,C,[(2.9,0),(3.9,.46),(3.8,2),(2.95,2.47),(2.86,4),(3.73,4.48),(3.71,4.96),(2.7,5.43)],m,28)
    crown(b,C@T(z=4.79),3.67,m)
    pts=[(x*8.,y*6.36+r+9.8,4.45-y*1.78) for x,y in [polar(1,-1.20+j*(pi+2.40)/32) for j in range(33)]]
    path(b,M,pts,1.15,m,10)

def shell(b,M,r,m,trim):
    turn(b,M,[(r*.62,0),(r*.8,.18),(r-1.5,1.4),(r-.64,2.53),(r,4.5),(r-.4,6.8),(r-1.5,7.72)]+([(r-3.1,7.78),(r-3.4,5.68)] if r>26 else []),m,80)
    for z,d,w,mm in [(2.21,.70,.24,trim),(3.13,.21,.28,'black'),(5.3,-.05,.25,trim),(6.2,.20,.23,'black')]:
        ring(b,M@T(z=z),r-d,.65,w,mm,72)
    if r>26: ring(b,M@T(z=7.64),r-1.47,2.72,.43,'black',64)
    else: disc(b,M@T(z=7.64),r-1.47,.43,'black',64)
    turn(b,M@T(z=7.55),[(r-1.43,0),(r-.84,.44),(r-1,.99),(r-1.94,1.53),(r-2.28,1.49),(r-2.71,.84),(r-2.69,0)],trim,80,True)

def guilloche(b,M,R,n,r0,r1,depth,m,p=2,d=.19):
    # chased line work, sunlit bevel along each incised scallop
    vs=[]; faces=[]
    for j in range(n):
        S=len(vs)
        for i in range(48):
            t=i*tau/48
            t1=tau*j/n+.348*sin(t)+d*sin(t*p)
            r=R*((r1+r0)/2+(r1-r0)*cos(t)/2)
            for sign in [-1,1]:
                vs.append((*polar(r+sign*depth,t1),.0))
            a=S+i*2; c=S+((i+1)%48)*2
            faces.append([a,a+1,c+1,c])
    b.mesh(M,vs,faces,m)

def lid(b,M,r,m,flip=False):
    H=M@T(-r,0,3.)
    for j in [-1,0,1]:
        disc(b,H@T(0,j*3.59-1.74,0,rx=-pi/2),1.47,3.51,m if j else 'bronze',20)
        for s in [-1,1]:
            disc(b,H@T(0,j*3.59+s*1.46-.054,0,rx=-pi/2),1.53,.11,'black',18,0)
        rect(b,H@T(-.58 if j else 1.8,j*3.59,-.6),3.17,3.26,1.28,m,.19)
    L=H@T(ry=.861 if not flip else -.036)@T(-r+.54,0,-1.44)
    a='nickel' if flip else 'bronze'
    if not flip:
        turn(b,L,[(r*.62,0),(r-3,.27),(r-.41,.94),(r,1.58),(r-.41,2.39),(r-1.38,2.51),(r-2,1.59)],m,92)
        ring(b,L@T(z=1.55),r-2.15,.72,.21,a,92)
        # silk-finished gilt cuvette with engine turned edge and a service mark
        disc(b,L@T(z=1.596),r-2.92,.156,'cuvette',84)
        ring(b,L@T(z=1.745),r-3.05,.22,.072,'gold',80,0)
        for j in range(3):
            ring(b,L@T(z=1.751),r*(.852-.024*j),.176,.065,m if j%2 else a,76,0)
        F=L@T(z=1.76,a=.978)
        guilloche(b,F,r,28,.596,.802,.087,'etch',2,.18)
        guilloche(b,F@T(z=.004,a=.094),r,28,.592,.794,.076,'gold',2,-.081)
        ring(b,F,r*.589,.273,.055,'etch',64,0)
        ring(b,F,r*.566,.14,.041,'gold',64,0)
        engraved_lid(b,F,r)
        for i in range(16):
            chip(b,F@T(u(-11,11),u(-12,12),.014,u(-.62,.65)),u(.4,3.6),u(.019,.09),pick(['gold','bronze']))
    else:
        # outer cover flipped up, family initials inside interrupted basket guilloche
        turn(b,L,[(r*.88,0),(r-.35,.47),(r,1.27),(r-.76,1.92),(r-1.89,2.37),(r-3.,2.63)],m,88)
        disc(b,L@T(z=2.62),r-3.03,.115,'palladium',80)
        for j in range(4):
            ring(b,L@T(z=2.734),r*(.88-.023*j),.192,.094,'argent' if j%2 else 'black',80,0)
        F=L@T(z=2.751,a=.532)
        for i in [-1,1]:
            guilloche(b,F@T(z=i*.011),r,38,.36,.803,.083,'black' if i<0 else 'argent',2,.22*i)
        ring(b,F,r*.369,.81,.23,'oldplating',54)
        ring(b,F,r*.337,.31,.16,'black',52)
        b.text(F@T(-2.7,1.67,.046),'J',11.76,'black',.346)
        b.text(F@T(1.86,-1.57,.059),'R',12.27,'black',.353)
        for i in range(19):
            chip(b,F@T(u(-11,11),u(-16,16),.014,u(-.52,.25)),u(.4,4.6),u(.032,.106),pick(['ink','argent']))
    rect(b,L@T(-r+.27,0,1.34),2.76,5.26,.81,m,.16,1)

def milled(b,M,r,z,metal,n=84):
    # Cast flutes around the pendant watch edge, alternating worn tips
    for i in range(n):
        a=tau*i/n
        if abs(cos(a))<.11 and sin(a)>0: continue
        C=M@T(a=a)@T(r-.235,0,z)
        rect(b,C,.478,.485,1.057,metal if i%7 else 'tarnish',.092)

def silver_train(b,M,r):
    # winding work on the dial side, concealed behind the enamel
    disc(b,M,r,.22,'nickel',48)
    gear(b,M@T(2.4,8.3,.289),9.39,'brass',42)
    gear(b,M@T(-7.2,-1.1,.41),5.5,'tin',30)
    gear(b,M@T(0,-9.,.57),4.34,'brass',18)
    plate(b,M@T(z=1.16),[(-11.9,-4.4),(-4,11),(1,11),(10,5.3),(8.7,2),(-4,-2.8)],.33,'oldplating')
    jewel(b,M@T(2.4,8.3,1.49),1.04)


def whip(b,M,R,tag,beat,phase,metal='blue'):
    # Displacement largest part way up the spiral. The terminal hair is pinned.
    h=Batch(tag+'_spiral',b.A@M)
    spring(h,I,R,4.58,metal,.203)
    o=h.end()
    o.shape_key_add(name=P+'neutre')
    key=o.shape_key_add(name=P+'arme')
    key.id_data.name=P+tag+'_ressort'
    key.slider_min=-1
    for j,(x,y,z) in enumerate(h.v):
        d=hypot(x,y)/R
        f=max(0,min(1,(d-.11)/.89))
        q=.105*sin(pi*f)
        key.data[j].co=.001*Vector((x+(x*.97-y*.45)*q,y+(y*.97+x*.45)*q,z))
    for f in range(-3,125):
        key.value=sin((f-phase)*pi/beat)
        key.keyframe_insert('value',frame=f)
    key.id_data.animation_data.action.name=P+tag+'_detente'
    for kp in key.id_data.animation_data.action.fcurves[0].keyframe_points: kp.interpolation='LINEAR'

def oscillator(b,C,R,tag,beat,phase,variant):
    # A split bimetallic rim, different mass screws and tapered arms
    g=Batch(tag+'_balancier',b.A@C)
    rim=['gold','brass','tin','gold'][variant]
    n=[2,3,2,3][variant]
    turn(g,I,[(R*.966,0),(R,.093),(R,.563),(R*.975,.682),(R*.842,.682),(R*.818,.539),(R*.818,.113),(R*.843,0)],rim,60,True,[True,True,True,False,True,True,True,False])
    ring(g,T(z=.235),R+.044,.147,.198,'rose',52,0)
    for j in range(n):
        D=T(a=j*tau/n)
        plate(g,D,[(x*R,y*R) for x,y in [(0,.133),(.29,.09),(.71,.073),(.91,.158),(.91,-.158),(.71,-.073),(.29,-.09),(0,-.133)]],.495,'gold' if variant!=2 else 'argent')
        rect(g,D@T(.513*R,.015*R,.496),.683*R,.064*R,.124,
             'argent' if j else 'brass',.051)
        if not j:
            plate(g,D@T(z=.623),[(.14*R,-.12),(.661*R,-.072*R),(.826*R,0),(.658*R,.072*R),(.14*R,.121)],.045,'gilt')
        else:
            rect(g,D@T(.557*R,0,.619),.552*R,.094*R,.055,'brushed' if variant==2 else 'hairline',.025)
        rect(g,D@T(a=.41)@T(.918*R,0,.682),.161*R,.24,.036,'ink')
    # Replaced segment of the split balance and cut-through scale.
    arc=.764 if variant in (0,2) else .533
    sector(g,T(z=.681),R*.985,R*.836,.172,.172+arc,.059,'blue' if variant!=2 else 'spare',12)
    sector(g,T(z=.681),R*.981,R*.849,pi+.106,pi+.686,.054,'hairline',11)
    for t in [.112,.872,pi+.077]:
        rect(g,T(a=t)@T(.906*R,0,.714),.193*R,.253,.081,'ink')
    # Asymmetric regulator marks allow the eye to follow the oscillation
    for i in range(14):
        A=T(a=(i+.25)*tau/14)
        D=A@T(.922*R,0,.65)
        disc(g,D,.064*R,.13,'blue' if i in (0,8,9) else 'tin',10,.044)
        if i%2:
            disc(g,A@T(.962*R,0,.315,ry=pi/2),.049*R,R*.102,'oldplating',10,.048)
        if i==5:
            rect(g,D@T(z=.13),.084*R,.126,.039,'ink')
    disc(g,I,R*.186,.84,'brass',22)
    rotor(g,'balance',beat,phase,3.49 if variant else 3.77,.47)
    whip(b,C@T(z=.813),R*.611,tag,beat,phase,'blue' if variant in (0,1) else 'tin')
    disc(b,C@T(z=.8),R*.114,.61,'gold',17)
    # raised one-sided balance cock, hand-polished chamfer
    L=C@T(z=1.169,a=[.437,-.524,.863,.15][variant])
    outline=[(-1.333,-.163),(-.97,-.213),(-.26,-.097),(-.071,-.21),(.157,-.158),
             (.226,.03),(.099,.176),(-.132,.193),(-.24,.084),(-.819,.15),(-1.239,.205)]
    plate(b,L,[(x*R,y*R) for x,y in outline],.346,['rose','nickel','brass','argent'][variant])
    path(b,L,[(-1.137*R,.169*R,.344),(-.82*R,.116*R,.344),(-.213*R,.052*R,.344)],.061,'hairline',5)
    jewel(b,C@T(z=1.518),R*.191)
    screw(b,L@T(-1.116*R,0,.353,.825),R*.111,'blue')
    for i in range(7):
        A=L@T(a=.15*(i-3))@T(-.882*R,0,.354)
        rect(b,A,.131*R,.059,.033,'ink')
    rect(b,L@T(-.615*R,-.041*R,.39,.084),R*.61,.181,.12,'steel')

def regulator_scale(b,M,R,bright):
    # Graduated arc beside the stud, fine adjustment lever pointing before zero.
    A=M@T(z=2.212,a=.083)
    sector(b,A,R*.767,R*.547,.389,1.834,.088,'palladium' if bright else 'oldplating',22)
    for j in range(13):
        D=A@T(a=.461+j*.108)@T(.697*R,0,.088)
        rect(b,D,(.096 if not j%3 else .051)*R,.097,.029,'charcoal')
    for t,c in [(.539,'R'),(1.708,'A')]:
        b.text(A@T(*polar(.594*R,t),.093,t-pi/2),c,R*.108,'black')
    D=A@T(a=1.181)@T(R*.563,0,.107)
    disc(b,D,R*.044,.116,'blue',14)
    plate(b,D@T(z=.118),[(-.12*R,-.379),(.051*R,-.23),(.213*R,0),(.021*R,.268),(-.13*R,.37)],.095,'blue')
    disc(b,D@T(z=.212),.289,.108,'hairline',12)
def applied_wear(b,r):
    # The bright chamfer has small flats and crescent-shaped cuts from a penknife.
    R=random.Random(SEED+int(137*r))
    for j in range(11):
        a=R.uniform(-1.93,-.03)
        for k in range(2):
            g=a+.023*k
            pts=[(*polar(r-.14+(.04 if k else 0),g-i*.013),5.849+.239*sin(i*.537)) for i in range(5)]
            path(b,I,pts,.056,'black' if k else 'nickel',4)
    for j in range(6):
        a=R.uniform(-2.01,-.17)
        M=T(a=a)@T(r-.022,0,4.468,pi/2,pi/2)
        chip(b,M,R.uniform(.378,1.385),R.uniform(.089,.297),'black')

def works(b,M,r,variant=0):
    """Exposed train and jewelled cock under skeleton chapter ring."""
    nickel=variant==1
    plate_m=['rose','nickel','brass'][variant]
    gold='brass' if nickel else 'gold'
    tag=['Chaux','Terrain','Calibre'][variant]
    beat=STOCK_BEATS[variant]; phase=STOCK_PHASES[variant]
    disc(b,M,r,.39,'bronze',64)
    ring(b,M@T(z=.37),r,.1*r,.38,plate_m,60)
    disc(b,M@T(z=.39),r*.89,.2,'midnight',56)
    for j,(x,y,size) in enumerate([(.31,.327,.353),(-.32,.437,.282),(.493,-.189,.205)]):
        A=M@T(x*r,y*r,.64+j*.16)
        disc(b,A@T(z=-.063),size*r,.13,'black' if j!=2 else 'nickel',32)
        g=Batch(tag+'_train',b.A@A@T(z=.152))
        gear(g,I,size*r,['tin' if not nickel else 'gold',gold,'argent'][j],[44,32,15][j],5 if j!=2 else 4,.32)
        gear(g,T(z=.329),size*r*.271,'gold' if not j else 'nickel',10,0,.37)
        # One heat-blued tooth and a scuffed witness on the fourth wheel.
        D=T(a=.322*(variant+1))@T(.837*r*size,0,.326)
        rect(g,D,.134*r*size,.761,.043,'blue' if j!=2 else 'bronze')
        if not j:
            rect(g,T(.567*r*size,0,.302),.387*r*size,.292,.076,'radium')
        rotor(g,'index',beat,phase,[-tau*beat/1440,tau*beat/1440*44/32,-pi/15][j])
        disc(b,A@T(z=.47),r*.087,.35,plate_m,16)
        screw(b,A@T(z=.82,a=j*2.83),r*.063)
    B=M@T(z=1.63)
    outlines=[
        [(-.81,.047),(-.66,.42),(-.42,.71),(.12,.79),(.09,.65),(-.073,.574),(-.25,.342),(-.38,.327),(-.51,.264),(-.64,.023)],
        [(.678,.46),(.811,-.25),(.58,-.59),(.353,-.65),(.31,-.44),(.42,-.39),(.61,-.31),(.68,.16),(.56,.37)],
        [(-.67,-.62),(-.44,-.78),(-.26,-.755),(-.18,-.653),(-.23,-.409),(-.31,-.29),(-.406,-.56)]]
    if variant==2:
        outlines[0]=[(-.76,.07),(-.72,.52),(-.187,.75),(.342,.69),(.21,.533),(-.235,.342),(-.417,.367),(-.59,.27)]
    if nickel:
        outlines[1]=[(.012,.794),(.693,.5),(.811,-.3),(.611,-.581),(.414,-.68),(.303,-.474),(.62,-.29),(.588,.27),(.388,.46),(.039,.54)]
    for j,outline in enumerate(outlines):
        border=['gilt','brushed','rose'][j] if not variant else (plate_m if j!=1 else 'spare' if nickel else 'brushed')
        plate(b,B,[(x*r,y*r) for x,y in outline],.51,border)
        path(b,B,[(x*r,y*r,.518) for x,y in outline],.082,'hairline' if nickel else 'gold',6,True)
    for x,y in [(-.51,.48),(.709,.018),(-.387,-.639),(.42,-.556)]:
        ring(b,B@T(x*r,y*r,.509),r*.085,r*.029,.054,'black',16,0)
        screw(b,B@T(x*r,y*r,.52,u(-3,3)),r*.068,'violet' if y<-.6 else 'steel' if x>.62 and variant==2 else 'blue',y<-.6)
    for x,y in [(-.32,.437),(.615,-.381),(-.682,.178)]:
        jewel(b,B@T(x*r,y*r,.51),r*.067)
    # engraver's ray lines and serial in a narrowed bridge
    for j in range(9):
        D=B@T(-r*(.356+j*.023),r*(.522-j*.0117),.515,-.821)
        rect(b,D,.054,r*(.047+.006*j),.025,'bronze')
    b.text(B@T(.011*r,.674*r,.531,.107),['2164','794','605'][variant],.089*r,'black')
    C=M@T(-.157*r,-.218*r,1.01)
    oscillator(b,C,.452*r,tag,beat,phase,variant)
    if variant!=1:
        regulator_scale(b,M,r,variant==2)
    F=Batch(tag+'_ancre',b.A@M@T(r*.305,-r*.255,1.32))
    rect(F,I,r*.265,r*.047,.186,'argent',.04)
    rect(F,T(r*.105,0,0),r*.047,r*.18,.21,'rose')
    for side in [-1,1]:
        rect(F,T(.082*r,side*.077*r,.21,side*.39),r*.083,.487,.196,'ruby',.072)
    rotor(F,'lever',beat,phase,.214)


def lid_knuckle(b,M,r,metal):
    # Saddle and long extensions at the joint project past the pin in perspective
    A=M@T(-r,0,3.1)
    rect(b,A@T(1.073,0,-.955),4.186,13.17,1.75,metal,.29,.621)
    for s in (-1,1):
        F=A@T(0,s*5.19,0,rx=-s*pi/2)
        turn(b,F,[(1.595,-.33),(1.869,.041),(1.87,1.176),(1.691,1.427),(1.691,2.773),(1.337,3.113)],metal,18)
        disc(b,F@T(z=2.924),1.242,.47,'black',16,.1)
        screw(b,F@T(z=3.326,a=s*.53),.824,'palladium')
        D=A@T(1.396,s*6.006,.131)
        rect(b,D,2.87,2.94,2.116,metal,.59,.491)
        screw(b,D@T(z=2.045,a=s*1.13),.722,'black')

def case_marks(b,r,exposed):
    # Shallow engraved roping at the chamfer and side bruises from the case knife
    D=T(z=8.873)
    if exposed:
        for j in range(84):
            A=D@T(a=j*tau/84)@T(r-1.576,0,.021,.621)
            rect(b,A,.692,.234,.19,'oldplating' if j%9 else 'bronze',.061)
        # Ring of gilt 5-minute indicators with compensating inlaid dots
        for j in range(12):
            A=T(a=-j*tau/12)@T(0,r-6.13,11.191)
            if j%3:
                disc(b,A@T(y=-.52,z=.209),.463,.119,'paper',12,.033)
            else:
                b.text(A@T(0,.862,.068),str(j or 12),3.261,'ivory')
        # clean silver pointers inlaid into the hands
        for t,length,w,z in [(-(11+47/60)*tau/12,.581,.664,11.385),(-47*tau/60,.869,.489,11.574)]:
            A=T(z=z,a=t)
            plate(b,A,[(-w*.414,1.47),(-w*.57,(r-3)*length*.543),(0,(r-3)*length*.914),(w*.236,(r-3)*length*.61)],.023,'palladium')
    else:
        # A hairline travels inward from a chip in the enamel at five o'clock.
        for pts in [[(11.5,-20),(11.13,-18.44),(10.3,-16.8),(10.65,-15.131),(10.15,-13.134),(8.1,-11.047)],
                    [(10.65,-15.131),(12.81,-14.63),(15.268,-14.993)]]:
            path(b,T(z=8.601),[(x,y,0) for x,y in pts],.062,'pencil',4)
        for j in range(3):
            P=T(11.47+j*.294,-20.14,.0)
            chip(b,P@T(z=8.594),.673,.272,'pencil')
    # rubbed patches nipping through the plating and scratches
    R=random.Random(SEED+int(r))
    for i in range(17):
        a=R.uniform(-2.639,.089)
        height=R.choice([2.45,3.67,6.226])
        rad=r-(.655 if height<3 else .224)
        C=T(a=a)@T(rad,0,height,pi/2,pi/2)
        chip(b,C@T(a=R.uniform(-.328,.328)),R.uniform(.92,3.92),R.uniform(.083,.41),'tarnish' if i%2 else 'nickel')
    for j in range(9):
        a=R.uniform(-2.539,-.144)
        P=D@T(a=a)@T(r-1.671,0,.153,R.uniform(.927,2.371))
        chip(b,P,R.uniform(.194,1.034),R.uniform(.067,.173),'black' if j%3==0 else 'brass')

def pocket(x,y,a,r,exposed):
    b=Batch('Savonnette' if exposed else 'Regulateur',T(x,y,0 if exposed else .35,a))
    m,trim=('bronze','gold') if exposed else ('argent','nickel')
    shell(b,I,r,m,trim)
    lid(b,T(a=RAISED_HINGE if exposed else 0),r-.28,trim,not exposed)
    milled(b,I,r,3.742,'oldplating' if exposed else 'argent',104)
    pocketbow(b,I,r,trim)
    lid_knuckle(b,T(a=RAISED_HINGE if exposed else 0),r-.28,trim)
    case_marks(b,r,exposed)
    applied_wear(b,r)
    if exposed:
        works(b,T(z=8.12),r-3)
        chapter(b,T(z=10.78),r-2.36,1,.214)
        time_detail(b,T(z=10.78),r-2.36,0)
        hands(b,T(z=11.23),r-2.52,47,13,5.98,3)
    else:
        silver_train(b,T(z=5.73),r-3.6)
        chapter(b,T(z=8.17),r-2.51,0)
        hands(b,T(z=8.65),r-2.87,44,8,24,.31)
        turn(b,T(z=8.89),[(r-2.67,0),(r-3.11,.69),(.65*r,1.14),(.28*r,1.33)],'mica',74)
    b.end()

def sector(b,M,R,r,t1,t2,h,m,n=36):
    vs=[]; fs=[]
    for i in range(n+1):
        a=t1+(t2-t1)*i/n
        vs.extend([(*polar(d,a),z) for d,z in [(r,0),(r,h),(R,h),(R,0)]])
        if i:
            for j in range(4):
                k=i*4
                fs.append((k+j-4,k+j,k+(j+1)%4,k-4+(j+1)%4))
    fs.extend([(0,3,2,1),(4*n,4*n+1,4*n+2,4*n+3)])
    b.mesh(M,vs,fs,m)

def trench_dial(b,r):
    """Remnant of a chipped luminous dial and cathedral hands."""
    R=r-2.134
    Z=T(z=10.761)
    chapter(b,Z,R,3,.17)
    # fractured upper segment leaves a working lever and balance exposed
    sector(b,Z@T(z=.132),R*.845,R*.492,-.26,pi+.15,.233,'midnight')
    sector(b,Z@T(z=.361),R*.522,R*.493,-.267,pi+.17,.09,'palladium')
    for i in [9,10,11,0,1,2,3]:
        t=i*tau/12.
        arabic(b,Z@T(sin(t)*R*.679,cos(t)*R*.679,.388),str(i or 12),2.787,'paper' if i else 'red')
    for i in range(4):
        A=Z@T(a=i*pi/2)@T(0,R*.911,.551)
        plate(b,A,[(-.784,.721),(0,-.936),(.784,.721)],.095,'linen')
    for j in range(5):
        M=Z@T(a=pi+.146-u(0,.37))@T(R*u(.51,.675),0,.366,u(0,tau))
        chip(b,M,u(.37,.97),.29,'oldplating')
    for t,rad,w in [(-(11+41/60)*tau/12,R*.638,1.397),(-41*tau/60,R*.874,.944)]:
        F=Z@T(z=.704 if w>1 else .935,a=t)
        pts=[(0,0),(-.57,.47),(-1,.69),(-.66,.745),(0,1),(.66,.745),(1,.69),(.57,.47)]
        plate(b,F,[(x*w,y*rad) for x,y in pts],.179,'black')
        plate(b,F@T(z=.175),[(x*w*.653,(.21+y*.66)*rad) for x,y in pts],.078,'paper')
        rect(b,F@T(0,.65*rad,.251),w*1.434,.225,.068,'blue')
    S=Batch('Poignet_seconde',b.A@Z@T(z=1.266))
    hand(S,I,R*.951,1.285,'red',2)
    plate(S,T(z=.154),[(0,R*.949),(-.629,R*.756),(0,R*.66),(.663,R*.756)],.049,'ivory')
    ring(S,T(0,-.173*R,.172),1.009,.33,.111,'red',14,0)
    rotor(S,'index',4.83,1,-tau*4.83/1440,-tau*39/60)
    disc(b,Z@T(z=1.386),.881,.259,'nickel',16)
    screw(b,Z@T(z=1.642,a=.66),.522,'blue')
    # unsigned coin edge and replacement locking screws
    for i in range(60):
        M=T(a=tau*i/60)@T(r-1.37,0,8.627,.31)
        rect(b,M,.766,.394,.324,'palladium',.121)
    for i in range(4):
        screw(b,T(a=tau*i/4+.786)@T(r-1.67,0,9.04),.687,'blue' if i!=3 else 'gold',i==3)

def calendar_dial(b,r):
    R=r-2.42; Z=T(z=10.767)
    ring(b,Z,R,2.495,.419,'palladium',76,.131)
    ring(b,Z@T(z=.399),R-.295,.282,.181,'gold',66,.074)
    ring(b,Z@T(z=.397),R-2.318,.212,.126,'rose',64,.049)
    for i in range(12):
        if i==3: continue
        t=i*tau/12
        C=Z@T(sin(t)*(R-1.38),cos(t)*(R-1.38),.428,-t)
        length=1.754 if i%3 else 2.131
        plate(b,C,[(-.414,length*.5),(.414,length*.5),(.243,-length*.48),(-.231,-length*.48)],.187,'rose')
        rect(b,C@T(z=.184),.38,length*.854,.081,'gold')
        if i==0: rect(b,C@T(x=.853),.38,length,.211,'gold')
    W=Z@T(10.225,0,.407)
    rect(b,W,4.783,3.21,.251,'gold',.137,.502)
    rect(b,W@T(z=.223),4.339,2.92,.137,'charcoal',.039,.396)
    rect(b,W@T(z=.339),3.941,2.608,.086,'ivory',.038,.208)
    b.text(W@T(z=.44),'11',2.793,'crimson')
    # Dauphine hands with a polished ridge
    for j,(t,length,width) in enumerate([(.152,7.731,1.857),(1.879,11.813,1.15)]):
        M=Z@T(z=.878+j*.221,a=t)
        plate(b,M,[(0,-1.194),(-.5*width,.396*length),(0,length),(.5*width,.396*length)],.135,'blue')
        plate(b,M@T(z=.131),[(0,-1.194),(-.5*width,.396*length),(0,length)],.055,'tin')
    S=Batch('Auto_seconde',b.A@Z@T(z=1.362))
    hand(S,I,R*.955,1.27,'midnight',2)
    plate(S,T(z=.155),[(0,R*.949),(-.679,R*.735),(0,R*.599),(.677,R*.735)],.052,'red')
    rect(S,T(0,.367*R,.157),.283,.611*R,.04,'radium')
    rotor(S,'index',5.13,2.7,-tau*5.13/1440,-tau*47/60)
    disc(b,Z@T(z=1.498),.86,.251,'gold',18)
    disc(b,Z@T(z=1.716),.477,.174,'blue',15)
    # raised facets of a facetted bezel
    for i in range(24):
        sector(b,T(z=8.795),r-1.461,r-2.072,tau*(i+.06)/24,tau*(i+.92)/24,.337,
               'gold' if i%3 else 'oldplating',3)

def wrist(x,y,a,r,v):
    b=Batch('Tranchees' if v==1 else 'Etanche',T(x,y,0,a))
    m='palladium' if v==1 else 'rose'
    shell(b,I,r,m,'argent' if v==1 else 'gold')
    applied_wear(b,r)
    for s in (-1,1):
        for side in (-1,1):
            D=T(side*9.2,s*(r-.55),2.69,-s*side*.127)
            if v==2:
                rect(b,D,3.356,10.42,4.61,'oldplating',.56,1.27)
                rect(b,D@T(z=4.532),2.862,8.235,.654,'gold',.184,.651)
                rect(b,D@T(z=5.146),1.777,7.344,.204,'rose',.087,.391)
            else:
                rect(b,D,2.86,10.42,4.61,m,.53,1.27)
                rect(b,D@T(z=4.43),1.454,8.631,.493,'tin',.16,.516)
            screw(b,T(side*10.69,s*(r+2.626),4.543,0,0,side*pi/2),.716,'steel')
        disc(b,T(-10.96,s*(r+2.7),4.65,ry=pi/2),.86,21.95,'tin',14)
    if v==1:
        crown(b,T(r-.76,0,4.35,ry=pi/2),3.23,'steel')
        works(b,T(z=8.18,a=.216),r-2.53,v)
        trench_dial(b,r)
        time_detail(b,T(z=10.761),r-2.134,1)
    else:
        crown(b,T(r-.81,0,4.41,ry=pi/2),2.589,'rose')
        works(b,T(z=8.18,a=-1.916),r-2.53,v)
        calendar_dial(b,r)
        time_detail(b,T(z=10.767),r-2.42,2)
    b.end()

def tank(x,y,a):
    b=Batch('Carre',T(x,y,0,a))
    for w,d,z,h,m in [(24,36,.03,5.3,'rose'),(23,32,5.11,1.42,'gold'),(20.8,29,6.32,.81,'midnight'),(18.6,26.7,7,.32,'ivory')]:
        rect(b,T(z=z),w,d,h,m,min(h*.26,.75),2.3)
    for s in [-1,1]:
        rect(b,T(s*11,0,2),3,41,4.6,'oldplating',.64,1.22)
        rect(b,T(s*11,0,6.32),2.74,38.87,.631,'gold',.231,.776)
        for j in range(3):
            rect(b,T(s*(10.272+.69*j),0,6.886),.265,32,.246,'tin' if j==1 else 'rose',.078)
        for side in [-1,1]:
            screw(b,T(s*11,side*17.624,6.956,u(-pi,pi)),.884,'blue' if side==1 else 'black')
        for i in range(-5,6):
            rect(b,T(s*8.338,i*2.216,7.325),.726 if i%2==0 else .523,.12,.021,'ink')
            rect(b,T(i*1.47,s*12.334,7.325),.141,.577,.021,'ink')
        disc(b,T(-10.5,s*18.74,3.9,ry=pi/2),.81,21,'steel',16)
        rect(b,T(s*5.456,0,7.346),.183,16.352,.018,'black')
        rect(b,T(0,s*8.185,7.346),11.203,.213,.02,'black')
        for j in range(3):
            rect(b,T(0,s*(14.5+j*.661),6.462),19.461,.364,.526,'bronze' if j==0 else 'gold',.145)
    for i,number in enumerate(['XII','I','II','III','IIII','V','VI','VII','VIII','IX','X','XI']):
        t=i*tau/12
        m=max(abs(sin(t)),abs(cos(t)))
        b.text(T(6.971*sin(t)/m,10*cos(t)/m,7.369,-t),number,2.952,'ink' if i else 'red')
    b.text(T(0,5.47,7.366),'17 RUBIS',1.542,'black')
    hands(b,T(z=7.48),9,16,None)
    crown(b,T(12,0,3,ry=pi/2),2.55,'rose')
    turn(b,T(15.48,0,3,ry=pi/2),[(1.31,0),(1.16,.274),(.595,.716)],'blue',16)
    rect(b,T(z=8.317),18.921,26.929,.423,'mica',.159,1.968,5)
    for i in range(11):
        chip(b,T(pick([-1,1])*11,u(-15,15),7.119,u(.4,.9)),u(.29,.97),.14,'tarnish')
    b.end()

# Arrangement. Negative coordinates retain the survey's plan convention.

def on_mat(plan):
    return T(plan[0],plan[1],0,plan[2])

BOX=on_mat(TRAY)
DISH=on_mat(ENAMEL_PAN)
MIL=on_mat(TRENCH)
DECO=on_mat(RECTANGULAR)
FOLD=on_mat(AUTOMATIC)

def chip(b,M,l,w,m):
    pts=[(-l/2,-.19*w),(-.29*l,-.35*w),(-.27*l,-.18*w),(.15*l,-.49*w),
         (.47*l,-.13*w),(.5*l,.37*w),(.25*l,.24*w),(.19*l,.44*w),(-.47*l,.47*w)]
    # Specks under a millimetre are an exposed layer of paint or a scuff.
    if l<2.85 and w<.83:
        b.mesh(M,[(x,y,.03) for x,y in pts],[tuple(range(9))],m)
    else: plate(b,M,pts,.031,m)

def bracket(b,A,width,height,finish):
    # Pressed sheet metal corner patch with offset tacks
    rect(b,A,width,height,.45,finish,.104,.67)
    for s in (-1,1):
        for a in (-1,1):
            M=A@T((width*.5-1.68)*s,(height*.5-1.91)*a,.37)
            disc(b,M,.82,.27,'tarnish',12)
            disc(b,M@T(z=.26),.51,.23,'gold' if s==1 else 'black',12)

def boxtray():
    b=Batch('Casier',BOX)
    rect(b,I,211,109,3.81,'walnut',.72,1.45)
    for s in [-1,1]:
        rect(b,T(0,s*53.27,2.31),213,4.94,16.81,'walnut',.661,.85)
        rect(b,T(s*104.87,0,2.5),4,101.38,16.61,'endgrain',.52,.74)
        # raw edge at the long worn lips
        for j in range(39):
            x=u(-102,102)
            M=T(x,s*u(52,55),19.111,u(-.17,.18))
            chip(b,M,u(1.8,6.1),u(.15,.8),pick(['edge','tarnish','rust','honey']))
        for j in range(17):
            chip(b,T(s*u(103.76,105.93),u(-48,48),19.11,pi/2+u(-.13,.14)),u(1.3,7.),u(.15,.72),pick(['edge','walnut','honey']))
        # Top grain exposed at splits at opposite corners
        M=T(97*s,53.63*s,19.128)
        plate(b,M,[(-7,-.36),(-3,.06),(1.4,-1.13),(3.1,-.71),(8.5,-.65),(3.1,-.26),(1.38,-.54),(-3.43,.58)],.042,'ink')
        for a in [-1,1]:
            S=T(a*103.7,53.22*s,19.124)
            disc(b,S,1.04,.039,'ink',14)
            disc(b,S@T(z=.047),.73,.188,'steel',12)
    for x in CELL_X[1:-1]:
        rect(b,T(x,0,3.68),2.59,101.97,10.92,'honey',.37)
        for j in range(6):
            chip(b,T(x+u(-.57,.55),u(-42,42),14.59,pi/2+.12),u(1,4.2),u(.15,.6),'edge')
    rect(b,T(0,1,3.7),206,2.37,11.6,'cedar',.48)
    for i in range(5):
        for j in range(2):
            M,dx=cell(i,j)
            lining=[('linen','wash'),('velvet','linen'),('wash','velvet'),('linen','wash'),('wash','velvet')][i][j]
            rect(b,M@T(0,0,-.32),dx-2.55,49,.32,lining,.09)
            for a in range(11):
                x=u(-dx*.41,dx*.41); y=pick([-1,1])*u(20.,23.)
                chip(b,M@T(x,y,0,u(-.55,.55)),u(.25,1.9),u(.09,.5),pick(['rust','ink','edge']))
    face=T(0,-55.762,10.57,rx=pi/2)
    right=T(106.89,0,10.3,pi/2,pi/2)
    for M,w in [(face,202),(right,94)]:
        for i in range(58):
            y=u(-6.83,7.57)
            chip(b,M@T(u(-.46,.46)*w,y,u(-.014,.005),u(-.12,.12)),u(1,12.5),u(.042,.44),pick(['edge','ink','tarnish','rust']))
        for s in (-1,1):
            bracket(b,M@T(s*(w*.5-3.46),0,0,u(-.025,.023)),15.2,13.95,'oldplating')
            for z in [-4,1.6,6]:
                rect(b,M@T(s*(w*.5-2.73),z,.442),7.3,.24,.021,'black')
    # split and loose splinter reaching up the front edge
    for s in (-1,1):
        M=face@T(x=s*87.85)
        plate(b,M,[(-5,8.21),(-.83,5.35),(-1.13,4.48),(4.41,1.47),(-.64,4.65),(-.36,5.31),(-3.05,8.21)],.04,'ink')
        plate(b,M,[(-3.55,8.09),(-1.05,5.93),(-2.37,8.51)],.18,'edge')
    # Lost and replaced paper tally behind brass label holder
    M=face@T(2.4,0,.01,-.021)
    rect(b,M,50.61,12.01,1.04,'oldplating',.312,1.15)
    rect(b,M@T(z=1),42,8.8,.22,'black',.079,.6)
    rect(b,M@T(.7,0,1.21,.017),40.92,7.79,.22,'linen',.088)
    b.text(M@T(.8,.04,1.47,.011),'ÉBAUCHES   8½',4.39,'script')
    for s in [-1,1]:
        screw(b,M@T(s*23.35,.63,1.1,u(-2,2)),1.18,'steel',True)
        rect(b,M@T(0,s*4.38,1.18),42,.56,.48,'gold',.119)
    for i in [0,1,4]:
        x=(CELL_X[i]+CELL_X[i+1])*.5
        A=face@T(x+u(-3,3),.75,u(.012,.077),u(-.09,.073))
        rect(b,A,19.46,9.2,.205,['paper','linen','linen','paper','lilac'][i],.083,.3)
        b.text(A@T(z=.22),['2   B','14','C','8','N° 6'][i],5.6,'script',.184)
        for z in (-3.7,3.7):
            rect(b,A@T(0,z,.22),18,.23,.028,'rust')
        chip(b,A@T(-9.12,3.12,.253,-.8),3.15,2.14,'walnut')
    for j in range(3):
        chip(b,face@T(59,-3.+j*1.16,.01,.01),u(9,21),.39,'edge')
    b.end()

def cell(i,j):
    x,x1=CELL_X[i:i+2]
    return (T((x+x1)/2,25.96 if j else -25,4.11),x1-x)

def pan():
    b=Batch('Cuvette',DISH)
    stack(b,I,[[(x,y,z) for x,y in rounded(139+2*d,72+2*d,10+d,10)]
               for d,z in [(-3,0),(0,.26),(2,1.6),(5.82,10.42),(6,11.49),(4.73,11.68),
                           (1.1,3.43),(.1,2.23),(-2,1.47)]],'enamel',False,True)
    path(b,I,[(x,y,11.62) for x,y in rounded(150,83,15.5,10)],1.239,'midnight',9,True)
    path(b,I,[(x,y,11.56) for x,y in rounded(151.92,84.92,16.46,10)],.438,'blue',6,True)
    b.end()

def pan_wear():
    b=Batch('Cuvette_usure',DISH)
    for a,l,r in [(0,57,41.5),(pi/2,24,75),(pi,57,41.5),(-pi/2,24,75)]:
        M=T(a=a)
        for j in range(5 if l>30 else 3):
            x=u(-l+4,l-4)
            for i in range(U.randint(4,12)):
                dx=x+u(-3.8,3.8)
                g=u(.03,1.37)
                D=M@T(dx,-r-1.244*sin(g),11.61+1.244*cos(g),u(-.341,.311),g)
                chip(b,D,u(.478,2.936),u(.193,.756),pick(['rust','tarnish','palladium','steel','enamel']))
            # areas bruised where the metal is showing beneath the glaze
            n=u(-3,3)
            E=M@T(x+n,3.79-r,2.174,rx=1.164)
            for k in range(3):
                D=E@T(u(-1.376,1.478),u(5.71,8.44),.079,u(-.8,.81))
                chip(b,D,u(1.32,5.46),u(.445,1.633),pick(['tarnish','rust','steel']))
        # Remains of the old blue underglaze stripe
        for i in range(2):
            path(b,M,[(-l,3.071-r,4.58+i*.56),(l,3.071-r,4.58+i*.56)],.154,'blue',6)
    # Tangential scores from sliding steel across the bottom, dried oil
    for g in range(11):
        x=u(-55,55); y=u(-25,24)
        for j in range(U.randint(2,6)):
            C=T(x+u(-2,2),y+u(-1,1),1.473,u(-.23,.32))
            chip(b,C,u(1.471,9.145),u(.044,.213),pick(['pencil','linen','palladium']))
    for x,y,r in [(53.6,13.22,3.7),(-53,-12.3,1.37),(-21.4,26.35,2.56),(24.118,-17.4,1.19)]:
        spot(b,T(x,y,1.482),r,'wax',u(.71,1.23))
    # Interior enamel backstamp
    D=T(47.77,-24.22,1.489,.09)
    b.text(D@T(z=.021),'N°  4',3.056,'midnight')
    path(b,D,[(*polar(1.,j*tau/26),0) for j in range(26)],.027,'rust',3,True)
    path(b,D,[(8.44*cos(j*tau/30),3.42*sin(j*tau/30),.016) for j in range(30)],.114,'midnight',4,True)
    # Two glass jewellers' tubes of assorted replacement pins. The open one has spilled.
    for i in range(2):
        A=T(55.86+i*7.24,9.624-i*6.754,4.313 if i==0 else 4.979,.211-i*.249,rx=-pi/2)
        R=2.836 if i==0 else 3.498
        z=15 if i==0 else 12.24
        turn(b,A,[(R*.42,-z),(R-.47,-z+.44),(R,-z+1.514),(R,z-.495),
                  (R+.137,z-.103),(R-.11,z+.226),(R-.451,z+.041),(R-.5,-z+1.54)],'tube',22)
        ring(b,A@T(z=z-1.032),R+.044,.441,.819,'crystal',27,.077)
        for j in range(4):
            disc(b,A@T(*polar(R*.411,j*tau/4),-z+1.15),.39,u(11.41,18.31),pick(['tin','brass','steel']),10)
        ring(b,A@T(z=-z*.497),R+.153,.221,4.319,'lilac' if i else 'linen',23)
        ring(b,A@T(z=-z*.476),R+.184,.061,.538,'blue' if i else 'red',23,0)
        if not i:
            turn(b,A@T(z=z),[(1.953,-2.80),(2.105,0),(R+.179,.36),(R+.274,3.679),(R-.148,4.127)],'cork',16)
    for j in range(5):
        A=T(60+u(-2,2),22.+u(-4,4),1.6,u(.3,1.87))
        stem(b,A,u(6.42,10.34),.613,'blue' if j==1 else 'tin')
    # folded chamois and two cut mainspring strips
    M=T(-26.42,-24.081,1.531,-.057)
    rect(b,M,33.12,19.911,.53,'fibre',.131,1.41)
    rect(b,M@T(1.36,-.32,.49,-.17),29.74,17.26,.54,'linen',.112,1.193)
    spring(b,M@T(-5,-.44,1.028),7.94,3.19,'blue',2.14)
    spring(b,M@T(6.88,1.36,1.028,1.59),5.059,4.53,'nickel',1.748)
    b.end()

def vial_wrap(b,r,h,z,m,angle=.98,skew=0,start=-.016):
    # thin, slightly twisted label with top and bottom rule
    rows=[]
    for j in range(29):
        g=(j/14-1)*angle+start
        Z=z+skew*sin(g)
        rows.append([(R*sin(g),-R*cos(g),Z+k) for R,k in [(r-.084,0),(r+.043,0),(r+.043,h),(r-.084,h)]])
    stack(b,I,rows,m,False,True)

def phial(x,y,r,h,m,a,tag):
    b=Batch('Flacon',T(x,y,0,a))
    # pressed-glass heel, slightly pinched neck and annular double lip
    turn(b,I,[(r*.56,.084),(r-.92,0),(r-.3,.41),(r,.97),(r,1.45),(r-.17,2.31),
              (r-.17,h*.67),(r-.32,h*.736),(r-.77,h*.765),(r*.694,h*.825),
              (r*.604,h*.858),(r*.572,h*.89),(r*.61,h*.918),(.718*r,h*.937),
              (.73*r,h*.983),(.71*r,h),(.57*r,h+.246),(.493*r,h-.16),
              (.493*r,h*.85),(.74*r,h*.725),(.89*r,h*.698),(.87*r,2.07)],m,44)
    ring(b,T(z=1.17),r-.077,.808,1.08,m,40)
    ring(b,T(z=h*.688),r+.04,.757,.468,m,40)
    ring(b,T(z=h*.931),r*.744,.761,.556,m,40)
    if m=='amber':
        turn(b,T(z=h-2.75),[(r*.723,0),(r*.812,.46),(r*.812,5.7),(r*.769,6.14),(r*.61,6.42)],'crimson',38)
        disc(b,T(z=h+3.68),r*.51,.081,'rust',28)
        ring(b,T(z=h+3.71),r*.445,.45,.17,'red',32)
        for k in range(34):
            rect(b,T(a=k*tau/34)@T(r*.81,0,h-2.38),.49,.49,4.77,'crimson',.136)
        ring(b,T(z=h-2.62),r*.831,.44,.73,'tarnish',46)
        b.text(T(z=h+3.791),'C',5.32,'linen',.14)
    else:
        # tilted stopper and chipped cork
        M=T(0,0,h-.11,.23,u(-.044,.037))
        turn(b,M,[(r*.47,-6),(r*.49,-.41),(r*.56,.26),(r*.701,4.83),(r*.733,6.611),(r*.65,7.08)],'cork',26)
        for j in range(14):
            v=u(0,tau); d=u(.04,.54)*r
            chip(b,M@T(*polar(d,v),7.073,u(-1.2,1.2)),u(.35,1.74),u(.24,.77),pick(['ink','cocoa','rust']))
        if m=='aqua':
            for j in range(4):
                path(b,I,[(*polar((.58+.033*sin(i*.32))*r,i*tau/29),h*.883+j*.43+.18*cos(i*tau/29)) for i in range(29)],.233,'linen',5,True)
            path(b,I,[(.09*r,-.60*r,h*.89),(.37*r,-.76*r,h*.833),(.53*r,-.96*r,h*.66),(.43*r,-1.08*r,h*.591)],.273,'paper',6)
            disc(b,T(0,-r*.728,h*.879,.17,pi/2),1.809,1.14,'crimson',16,.29)
    if m=='aqua':
        turn(b,I,[(r*.776,2),(r*.871,2.75),(r*.84,h*.526),(r*.72,h*.512)],'wash',38)
    elif m=='crystal':
        # blued and pale polished spindles seen through the glass
        for j in range(PHIAL_PINS):
            g=u(-pi,pi)
            X,Y=polar(u(0,r*.58),g)
            stem(b,T(X,Y,2.68+u(8.03,9.21),g,u(-.17,.17),pi/2+u(-.173,.205)),u(13.61,19.72),u(.39,.78),pick(['steel','gold','brass','blue']))
    else: disc(b,T(z=1.71),r*.87,h*.307,'tarnish',32)
    color=pick(['paper','linen']) if m!='aqua' else 'linen'
    z=h*(.318 if m=='crystal' else .233)
    skew=u(-1.25,1.25)
    d=h*.377
    vial_wrap(b,r,d,z,color,1.326,skew)
    ink='crimson' if m!='crystal' else 'blue'
    for k in [1.11,d-1.12]:
        vial_wrap(b,r+.068,.31,z+k,ink,1.205,skew)
    for j,c in enumerate(tag):
        t=.293*(j-(len(tag)-1)/2)
        b.text(T(a=t)@T(0,-r-.117,z+.554*d+skew*sin(t),0,pi/2),c,5.14,'script',.18)
    txt='AXES' if m=='crystal' else ('HUILE' if m=='aqua' else 'VIS')
    for j,c in enumerate(txt):
        t=.149*(j-(len(txt)-1)/2)
        b.text(T(a=t)@T(0,-r-.113,z+.232*d+skew*sin(t),0,pi/2),c,1.84,ink)
    for q in [-1,1]:
        for k in range(4):
            C=T(a=q*(1.221-.143*k))@T(0,-r-.071,z+d*.757,rx=pi/2)
            rect(b,C,.589,.147*d,.081,ink)
    for j in range(7):
        C=T(a=1.474)@T(0,-r-.034,h*(.211+.054*j),rx=pi/2)
        rect(b,C,1.66 if j%2 else 2.37,.224,.093,'bone')
    b.end()

def pencil(b,M,body,h):
    # individual hand pressure, baseline and slant
    widths=[(.319 if c in '.liI ' else .833 if c in 'WMJ' else .553)*h for c in body]
    x=-sum(widths)/2
    for i,(c,w) in enumerate(zip(body,widths)):
        if c!=' ':
            b.text(M@T(x+w*.5,u(-.046,.046)*h,.002*i,u(-.115,.079)),c,h*u(.92,1.074),'script',u(.19,.398))
        x+=w

def slip(b,M,w,d,m,txt,k=0):
    C=M@T(0,0,.263)
    rect(b,M,w,d,.249,m,.058,.24)
    color='crimson' if k%2==0 else 'blue'
    rect(b,C@T(0,-d*.234),w*.915,.141,.013,color)
    rect(b,C@T(0,d*.343),w*.914,.089,.013,color)
    rect(b,C@T(-w*.301,0),.149,d*.832,.014,color)
    for i in range(5):
        rect(b,C@T(w*(-.29+i*.17),-d*.332),.096,d*.19,.015,color)
    b.text(C@T(-w*.39,.085*d,.029),'Nº',2.19,color)
    arabic(b,C@T(-w*.391,-.105*d,.031),str(14+k),1.547,'script')
    pencil(b,C@T(w*.061,d*.071,.044,u(-.105,.094)),txt,min(d*.537,w*.219))
    b.text(C@T(0,-d*.344,.029),['2     /    12       64','5     11       64','J        2         0','2      /     12','1       4     B'][k],1.73,'pencil')
    for j in range(4):
        chip(b,C@T(-w*.478,u(-.4,.4)*d,.004,u(-.4,.4)),u(.26,1.37),u(.07,.36),'edge')
    # top right corner dog-eared and its crease
    D=C@T(w*.447,d*.347,.012,.230)
    plate(b,D,[(-3,.65),(1.02,-2.12),(-1.19,-1.68)],.063,'pencil')
    plate(b,D@T(z=.079,rx=.13),[(-2.99,.62),(.98,-2.08),(-1.573,-1.817)],.106,'linen')

def tissue(b,M,w,d,m='paper',curl=1):
    # smoothly rising corners, three small rips per sheet and torn fibres
    n=24; a=0
    vs=[]; fs=[]; edge=[]
    def get(x,y):
        X=x*2/w; Y=y*2/d
        r=max(abs(X),abs(Y))
        f=min(1,max(0,(r-.639)/.368))**2
        s=max(0,abs(X*Y)-.431)
        z=.008+curl*(f*(.35+.254*sin(.75*x+1.04*y)+.285*sin(.18*x-.24*y)+.113*cos(x*2.75-y)) + s**2*(7.27+3.71*sin(.165*x)))
        z=max(0,z)
        return (x,y,z)
    for j in range(n+1):
        for i in range(n+1):
            x=w*(i/n-.5); y=d*(j/n-.5)
            if i in (0,n): x+=u(-1,1)
            if j in (0,n): y+=u(-.72,.75)
            if i in (4,17) and j==0: y+=3.69 if i==4 else 2.467
            if j in (6,14) and i==n: x-=3.24 if j==6 else 1.394
            if i in (0,n) or j in (0,n): edge.append(a)
            vs.append(get(x,y))
            if i and j: fs.append((a-n-2,a-n-1,a,a-1))
            a+=1
    vs+=[(x,y,z+.181) for x,y,z in vs]
    faces=[tuple(i+a for i in f) for f in fs]+[f[::-1] for f in fs]
    edge.sort(key=lambda i:atan2(vs[i][1],vs[i][0]))
    for i,k in zip(edge,edge[1:]+[edge[0]]):
        faces.append((i,k,k+a,i+a))
    b.mesh(M,vs,faces,m,True)
    if curl>.3:
        for k in range(26):
            i=pick(edge)
            x,y,z=vs[i]
            path(b,M,[(x,y,z+.07),(x+u(-1.61,1.15),y+u(-1.01,1.56),z+u(.082,.5))],.055,'paper',3)

def folded_pad(i,x,y,w,d,a):
    b=Batch('Papier_'+str(i),T(x,y,.033,a))
    tissue(b,I,w,d,'paper')
    # doubled over on one edge, hidden by dial
    tissue(b,T(-.034*w,.057*d,.18,-.041),.966*w,d*.966,'paper',.62)
    # Existing parts have compressed both tissue layers where they bear on them.
    seats=[ [(-175,-83,19.76),(-172,-85,20.06)], [(-316,-187,26.98)],
            [(-401,-232,17.12),(-400,-236,19.02)], [(-249,-394,17.3),(-234,-395,16.04)] ][i]
    for j,(vx,vy,vz) in enumerate(b.v):
        X,Y,_=b.A@Vector((vx,vy,vz))
        dist=min(hypot(X-x0,Y-y0)-r for x0,y0,r in seats)
        lim=.384+max(0,dist)*.566
        if vz>lim: b.v[j]=(vx,vy,lim-.008+.008*(vz/(1+vz)))
    o=b.end()
    if i in [0,1,3]:
        # A corner stirs in a draught. The supporting centre stays on the bench.
        o.shape_key_add(name=P+'rest')
        key=o.shape_key_add(name=P+'souffle')
        key.id_data.name=P+'plis_'+str(i)
        for j,(vx,vy,vz) in enumerate(b.v):
            X=2*vx/w; Y=2*vy/d
            s=max(0,(-X if i==0 else X)+(-Y if i!=0 else Y)-1.32)
            if s>0 and vz>.44:
                key.data[j].co+=.001*Vector((s*.54,-s*.43,10.806*s*s))
        for f in range(-4,128,3):
            key.value=.435+.167*sin(f*.154+i)+.075*cos(.448*f+i*2)+.312*math.exp(-((f-68-i*3)/11)**2)
            key.keyframe_insert('value',frame=f)
        key.id_data.animation_data.action.name=P+'brise_'+str(i)

def spot(b,M,r,m='wax',squash=1):
    pts=[(x,y*squash) for x,y in [polar(r*u(.74,1.23),tau*i/27) for i in range(27)]]
    plate(b,M,pts,.025,m)
    for j in range(3):
        p,q=polar(r*u(1.22,1.68),u(0,tau))
        disc(b,M@T(p,q*squash),r*u(.071,.138),.027,m,9,0)

def tab(b,M,w,d,m):
    # back-folded stiff card, unglued lip
    profile=[(-.34,.071),(.19,.507),(.31,1.366),(.16,2.04),(-.236,2.316),(-d*.59,2.93),(-d,3.44)]
    def layer(y,z):
        return [(-w/2,y,z),(-w/2,y,z+.136),(w/2,y,z+.18),(w/2,y,z)]
    stack(b,M,[layer(y,z) for y,z in profile],m)

def packet(b,M,w,d,txt,m,k=0):
    rect(b,M,w,d,1.26,m,.251,.52)
    # visible folded triangular flaps with a fragile paper edge
    C=M@T(z=1.238)
    for s in (-1,1):
        plate(b,C,[(s*w*.49,d*.49),(s*w*.14,-d*.142),(s*w*.49,-d*.41)],.16,m)
        rect(b,M@T(s*w*.493,0,.445),.202,d*.969,.181,'pencil')
    plate(b,C@T(z=.112),[(-w*.48,-d*.464),(0,d*.09),(w*.495,-d*.46)],.157,m)
    plate(b,C@T(z=.205),[(-w*.49,d*.47),(w*.491,d*.47),(.169*w,d*.022),(-.19*w,-.012*d)],.21,'linen')
    rect(b,M@T(0,.432*d,1.654),w*.879,.14,.026,'pencil')
    pencil(b,M@T(-.061*w,-d*.207,1.528,-.061),txt,min(6.27,d*.206))
    b.text(M@T(-.213*w,d*.284,1.692),'PIÈCES',2.535,'crimson')
    rect(b,M@T(-.209*w,d*.211,1.671),w*.274,.126,.037,'crimson')
    rect(b,M@T(.08*w,d*.096,1.681,-.118),w*.233,d*.297,.176,'tape',.053)
    if k in (1,3):
        spot(b,M@T(.26*w,.19*d,1.871),4.11,'wax',.75)
        disc(b,M@T(.249*w,.17*d,1.88),2.82,.239,'crimson',23)
        ring(b,M@T(.249*w,.17*d,2.105),2.39,.468,.168,'red',19)
    tab(b,M@T(-.29*w,d*.475,1.371,-.055),.322*w,.222*d,'paper' if k%2 else 'linen')
    if k%2==0:
        side=-1 if k==2 else 1
        tab(b,M@T(side*.452*w,-.081*d,1.276,-side*pi/2),d*.322,5.348,'linen')

def fracture(b,M,r):
    paths=[
        [(16.7,7.6),(13.2,6),(11.7,5.2),(9,5.49),(6.9,4.2),(4.22,4),(1.1,2.04),(-4,-.31),(-11,-5.1),(-13.2,-5.48),(-16.48,-8.1)],
        [(12.1,5.44),(10.43,3.58),(10.13,.78),(8.8,-4.42),(9.16,-6.51),(6,-13.05),(5.27,-17.49)],
        [(11.73,5.11),(10.81,7.31),(7.94,9.74),(4.18,15.52),(3.44,18.1)],
        [(11.55,5.04),(13.45,3.66),(15.03,1.73),(17.5,.67)],
        [(-4.,-.31),(-7.31,-.44),(-9.57,-.59),(-12.28,.64)],
        [(8.8,-4.42),(6.14,-7.52),(4.2,-8.11)],
        [(8.09,5.02),(7.67,7.04),(8.28,9.61)],
        [(8.98,5.62),(9.57,4.35),(11.25,3.29),(12.72,3.77),(13.67,5.88),(11.81,7.31),(10.47,7.48)]
    ]
    for i,nodes in enumerate(paths):
        pts=[(x*r/20,y*r/20,0) for x,y in nodes]
        path(b,M,pts,.185 if i<4 else .104,'ink',4)
        path(b,M@T(.164,.209,.071),pts,.142 if i<4 else .081,'hairline',4)
    for j in range(5):
        chip(b,M@T(11.51+u(-1,1),5.167+u(-1,1),.054,u(0,pi)),u(.215,.94),u(.13,.52),pick(['tin','hairline','paper']))

def bezel(b,M,r,m,i):
    turn(b,M,[(r-.34,0),(r,.21),(r,1.27),(r-.42,1.63),(r-1.15,1.66),(r-1.586,1.07),
              (r-1.41,.424),(r-1.19,.084)],m,64,True)
    ring(b,M@T(z=.544),r+.054,.25,.235,'black' if i!=3 else 'nickel',64,.061)
    ring(b,M@T(z=1.61),r-.455,.189,.06,'gold' if m in ['rose','gold'] else 'tin',62,0)
    if i%2==0:
        disc(b,M@T(z=.69),r-1.,.63,'mica',58)
        if not i: fracture(b,M@T(z=1.346),r)
        # rolled, silvery edge of the loose glass
        for j in range(3):
            a=1.824+j*.443+.6*i
            path(b,M@T(z=1.356),[(*polar(r-2.04,a+k*.025),0.) for k in range(U.randint(6,17))],u(.092,.198),'hairline',5)
    for j in range(17):
        C=M@T(a=u(0,tau))@T(r-.75,0,1.66,u(-.43,.28)+pi/2)
        chip(b,C,u(.28,1.71),u(.118,.331),pick(['tarnish','black','nickel']))

def triage():
    b=Batch('Verres')
    # spare blued hands, stem and a jumped minute wheel
    for i,(x,y,m,r,t) in enumerate([(-147,-68,'blue',13.55,.17),(-142.61,-67.35,'gold',9.52,.28)]):
        M=T(x,y,.058,t)
        hand(b,M,r,1.92,m,i)
    stem(b,T(-165,-52,.07,.214),16,1.03,'tin')
    C=T(-171.46,-53.28,2.807,.229,ry=-pi/2)
    crown(b,C,2.735,'gold')
    gear(b,T(-145,-94,.06,.25),5.76,'brass',23,5)
    screw_spill(b,T(-145.68,-105,.074,-.341),5,5,4,['blue','steel','rose'])
    b.end()

def glassware():
    triage()
    for i,(x,y,r,h,m,a) in enumerate([(-182,-13,12,48,'aqua',.36),(-154,-33,11.4,34,'amber',.76),(-192,-41,9.57,27,'crystal',.46)]):
        phial(x,y,r,h,m,a,['17','C','84'][i])
    b=Batch('Faillures')
    for i,(x,y,r,a) in enumerate([(-175,-83,19.0,.24),(-401,-232,17,-.49),(-249,-394,17.1,-.34)]):
        M=T(x,y,.421,a)
        chapter(b,M,r,[2,1,0][i])
    for i,(x,y,r,z) in enumerate([(-172,-85,20,.92),(-400,-236,19,.96),(-234,-395,16,.945),(-294,-318,14,1.6),(-266,-259,15,.12)]):
        M=DISH@T(37,.5,z) if i==3 else T(x,y,z)
        bezel(b,M,r,['gold','tin','nickel','midnight','rose'][i],i)
    b.end()

def goods():
    b=Batch('Bons')
    for i,(x,y,w,d,a) in enumerate([(-177,-82,48,41,.21),(-311.5,-185,64.5,61,.134),(-397,-229,53,44,-.174),(-238,-390,62,48,-.139)]):
        folded_pad(i,x,y,w,d,a)
    for i,(x,y,w,d,a,t) in enumerate([(-414.6,-186.5,34.1,27,-.19,'Ressort'),(-363,-272,47,24,-.137,'Aiguilles'),(-308,-402,47,27,.112,'16/12'),(-187.6,-239.5,36,24,.073,'Nº 57')]):
        packet(b,T(x,y,.023,a),w,d,t,['linen','paper','lilac','linen'][i],i)
    for i,(x,y,z,w,d,a) in enumerate([(-402,-156,.1,34,15,.307),(-261,-225,.09,37,13,.516),(-201,-242.91,1.962,31,13.8,.016),(-239,-367,.431,43,14.2,-.441),(-414,-262,.053,31,13,-.498)]):
        slip(b,T(x,y,z,a),w,d,'lilac' if i==1 else 'paper',SHOPS[i],i)
    b.end()

# Curves along the centre of each leather offcut are (distance, lateral bend, lift).
LEATHER={
    'calf': (MIL@T(a=pi),16.1,19.73,2.58,'cocoa',
             [(0,0,3.4),(7,0,1.1),(16,.2,.14),(32,.9,4.8),(53,1.8,14.55),
              (66,2.3,12.36),(82,4.6,3.1),(91,6.8,.27),(99,8.55,.24),(110,12.53,1.92),(116,13.65,7.64)]),
    'buckle':(MIL,15.7,19.68,2.42,'cocoa',
             [(0,0,3.32),(9,-.56,.64),(16,-.93,.11),(22,-1.4,1.22),(30,-2.11,4.1),(38,-3.6,2.15),(44,-4.6,1.06)]),
    'tank': (DECO@T(a=pi),17.17,18.74,2.15,'seal',
             [(0,0,2.91),(8,0,.28),(19,1,1.92),(37,1,11.8),(51,.3,13.74),
              (59,1.1,10.87),(73,4.79,2.33),(78,6.21,1.91),(84,7.92,3.93)]),
    'offcut': (DISH@T(50,-58,0,.242),14.27,0,1.97,'oxblood',
             [(0,0,1.96),(6,-1,6.08),(15,-2.21,13.14),(20,-2.96,13.55),(31,-3.8,10.87),(49,-2.,5.17),(66,-4.2,3.71),(80,-3.18,2.244)])
}

def clasp_frame(b,M,w,m):
    frame=rounded(w+3.47,14.11,3.52,5)
    path(b,M,[(x,6.61+y,.92+.093*y) for x,y in frame],1.086,m,9,True)
    disc(b,M@T(-w*.49,-.14,.47,ry=pi/2),1.22,w*.98,'steel',14)
    path(b,M,[(0,-.62,1.82),(.12,1.4,1.67),(.19,4.3,1.52),(.41,9.3,2.52),(.63,13.68,3.23),(.72,14.51,2.97)],.697,m,8)
    for s in (-1,1):
        B=M@T(s*(w*.5+1.81),.027,.61,ry=s*pi/2)
        screw(b,B,.936,'black')

def strap(which):
    A,w,start,H,m,ctrl=LEATHER[which]
    b=Batch('Bracelet_'+which,A)
    L=ctrl[-1][0]
    # s is measured along the Y axis from the spring bar
    def sample(s):
        s=max(0,min(s,L))
        i=0
        while i<len(ctrl)-2 and s>ctrl[i+1][0]: i+=1
        a,x0,z0=ctrl[i]; d,x1,z1=ctrl[i+1]
        p,xp,zp=ctrl[max(0,i-1)]; q,xq,zq=ctrl[min(i+2,len(ctrl)-1)]
        f=(s-a)/(d-a)
        def cr(P,X,Y,Q):
            return (X+(Y-X)*f*f*(3-2*f)+(d-a)*f*(1-f)*((Y-P)*(1-f)/(d-p)-(Q-X)*f/(q-a)))
        x=cr(xp,x0,x1,xq)
        z=max(.061,cr(zp,z0,z1,zq))
        W=w*.5*(1-.174*min(1,s/22) if which!='buckle' else 1-.067*min(1,s/23))
        if which=='calf':
            W*=min(1,(L-s)*.092+.368)+.018*sin(s*.663)
        if which=='tank':
            W*=min(1,(L-s)*.118+.126)
        if which=='offcut':
            W*=min(1,s*.112+.316)
        return x,z,W
    def pt(s,dx,zadd=0):
        x,z,W=sample(s)
        # the subtle crown in the hide, cupping from sweat and blunt tools
        z+=.114*dx/W*sin(.24*s)*min(1,z)+.055*cos(1.86*s)
        return x+dx,s+start,z+zadd
    def top(s,dx):
        W=sample(s)[-1]
        return H-.451*(dx/W)**2
    holes={'calf':[47,54.7,62.61,70.2,78.1,85.92,93.48,101.1],
           'tank':[32,39,46,53,60,67,74],'buckle':[],'offcut':[11.4,18.5,26,33.92,41.62]}[which]
    dims=[(s,u(.886,1.156),u(1.02,1.44) if j!=3 else 1.97,u(-.196,.196)) for j,s in enumerate(holes)]
    grid=[(L*i/math.ceil(L/1.54),0,0.) for i in range(math.ceil(L/1.54)+1) if not any(abs(L*i/math.ceil(L/1.54)-s)<ry+.06 for s,rx,ry,k in dims)]
    for s,rx,ry,k in dims:
        for j in range(9):
            ang=j*pi/8
            grid.append((s-ry*cos(ang),rx*sin(ang),k))
    grid.sort()
    rows=[]
    for s,hole,offset in grid:
        W=sample(s)[-1]; row=[]
        for side in (-1,1):
            # go from the punched hole to the outside edge of one side
            X=offset+side*hole
            outline=[(X,0),(X,H-.09),(X+side*.19,H),(.56*W*side,H-.137),
                     (side*(W-.51),H-.39),(W*side,H-.81),(W*side,.47),(side*(W-.282),0)]
            row.extend([pt(s,xx,z) for xx,z in outline])
        rows.append(row)
    for side in (0,1):
        for c in range(7):
            vs=[]; fs=[]
            for i,row in enumerate(rows):
                a=i*2; k=side*8+c
                vs+=row[k:k+2]
                if i:
                    quad=(a-2,a-1,a+1,a)
                    fs.append(quad if side else quad[::-1])
            b.mesh(I,vs,fs,'fibre' if c==0 or (c==1 and which=='calf') else ('ink' if c==5 else m),True)
        for i in (0,-1):
            b.mesh(I,rows[i][side*8:side*8+8],[tuple(range(8)) if (i==0)==(side==0) else tuple(range(7,-1,-1))],m)
        vs=[p for row in rows for p in (row[side*8],row[side*8+7])]
        fs=[(i,i+2,i+3,i+1) if side else (i+1,i+3,i+2,i) for i in range(0,len(vs)-2,2)]
        b.mesh(I,vs,fs,'fibre')
    for s,rx,ry,k in dims:
        # Slight stretch and lustre at every punched hole
        ps=[]
        for j in range(17):
            t=j*tau/17; a=s+(ry+.16)*sin(t)
            ps.append(pt(a,k+(rx+.16)*cos(t),H-.046))
        path(b,I,ps,.103,'edge' if m!='seal' else 'black',4,True)
    # cut edge paint, pressed stitch groove, thick linen saddle stitching
    for side in [-1,1]:
        ps=[]
        for s,hole,offset in grid:
            dx=side*(sample(s)[-1]-1.27)
            ps.append(pt(s,dx,H-.314))
        path(b,I,ps,.157,'rust' if m=='cocoa' else 'ink',5)
        for i in range(math.floor((L-3.)/2.84)):
            s=1.04+2.84*i
            if which=='calf' and (i+2*side)%11==2: continue
            ps=[]
            for d,v in [(0,-.39),(.28,.02),(1.16,.131),(2.24,.073),(2.52,-.25)]:
                dx=side*(sample(s+d)[-1]-1.27)+u(-.084,.084)
                ps.append(pt(s+d,dx,H-.244+v))
            path(b,I,ps,u(.158,.21),pick(['linen','fibre','linen']) if which!='tank' else 'edge',5)
    if which!='offcut':
        disc(b,T(-w*.497,start,4.68 if which!='tank' else 3.967,ry=pi/2),1.855,w*.994,m,22,.34)
    # transverse creases, raised lips around cracks, rub marks
    for j in range(int(.64*L)):
        s=u(4,L-4.4)
        W=sample(s)[-1]
        dx0=u(-W+.83,.1); dx1=u(dx0+.77,W-.24)
        if any(abs(s-h[0])<2.1 for h in dims): continue
        pts=[]
        for k in range(6):
            dx=dx0+(dx1-dx0)*k/5
            t=s+.43*sin(1.01*dx)+u(-.14,.14)
            pts.append(pt(t,dx,top(t,dx)+.012))
        path(b,I,pts,u(.044,.124),pick(['ink','rust','fibre']) if which!='tank' else 'pencil',4)
    if which=='buckle':
        x,z,W=sample(L)
        clasp_frame(b,T(x,L+start,z+.12,.071),w,'nickel')
        for s in (12.77,19.6):
            x,z,W=sample(s)
            rect(b,T(x,start+s,z+H-.42,.081),2*W+1.8,4.36,1.73,'cocoa',.47,.828)
            for side in [-1,1]:
                rect(b,T(x+side*(W+.215),start+s+side*.61,z),1.32,4.39,3.57,'cocoa',.4)
    if which=='calf':
        # Broken stitch holes, sweat darkening and raised cuts along the creases.
        R=random.Random(SEED+47)
        for t,rx,ry,off in dims:
            C=t+ry
            for side in [-1,1]:
                ps=[]
                for j in range(6):
                    x=(1.17+j*.71)*side
                    y=t+.316*sin(j*1.6)+R.uniform(-.314,.27)
                    ps.append(pt(y,x,top(y,x)+.066))
                path(b,I,ps,.086,'ink' if side==1 else 'edge',4)
            for k in range(5):
                a=R.uniform(-2.34,-.84)
                s=t+(ry+.23)*sin(a)
                x=off+(rx+.111)*cos(a)
                path(b,I,[pt(s,x,H+.028),pt(s-.471,x+.177,H+.033),pt(s-.572,x+.274,H-.158)],.136,'fibre',4)
        for j in range(26):
            s=L-u(.37,3.33)
            x,z,W=sample(s)
            dx=u(-.93,.93)*W
            startpt=pt(s,dx,H-.6)
            path(b,I,[startpt,(x+dx,start+L+.37,z+H+u(.06,.56)),(x+dx+u(-.81,.81),start+L+u(.84,4.81),z+u(1.,4.1))],u(.082,.31),pick(['fibre','edge','cocoa','cocoa']),5)
    b.end()

def bracelet():
    # Fold-back stainless bracelet with hollow curved links and pinned clasp
    b=Batch('Gourmette',FOLD)
    def link(y,z,x,a,turn,upper=False):
        M=T(x,y,z,a,turn)
        for side in [-1,1]:
            D=M@T(5.42*side,.027,0)
            band_segment(b,D,4.69,5.03,3.141,'palladium')
            for k in [-1,1]:
                path(b,D,[(k*1.69,d,z) for d,z in [(-1.931,1.419),(-1.246,1.541),(-.11,1.635),(1.331,1.532),(1.971,1.394)]],.087,'argent' if k==side else 'black',4)
            for t in [-1,1]:
                rect(b,D@T(t*1.161,.042,1.527),.273,2.28,.147,'tin',.068)
            disc(b,M@T(7.69*side,-1.27,0,ry=side*pi/2),.727,.088,'black',10,0)
            disc(b,M@T(7.69*side,-1.27,0,ry=side*pi/2),.423,.119,'tin',10,0)
        band_segment(b,M@T(0,1.92,.268),5.94,5.131,3.671,'oldplating' if not upper else 'nickel')
        for side in (-1,1):
            band_segment(b,M@T(2.641*side,1.927,.299),.59,5.136,3.611,'gold' if not upper else 'tin')
        disc(b,M@T(-6.9,-1.04,.0,ry=pi/2),.74,13.87,'nickel',10)
    for i in range(16):
        y=-19.39-5.19*i
        z=1.66+2.94*math.exp(-i*.77)+.05*max(i-12,0)**2
        x=5.56*(1-cos(i*.162))
        link(y,z,x,.165*sin(i*.162),.259*math.exp(-i*.66)-.03*max(i-12,0))
    link(-101.55,4.576,10.31,.07,-.87)
    link(-102.33,9.33,10.48,.043,-1.821)
    link(-98.85,12.51,10.51,.018,-2.68)
    for i in range(5):
        link(-93.96+5.17*i,12.74-.079*i,10.5-.69*i,.111,-pi-.042,True)
    # adjustable clasp bridging the return, sitting on two folded blades
    A=T(4.53,-56.83,6.66,.158,-.122)
    rect(b,A,15.26,33.73,1.31,'steel',.416,2.273)
    rect(b,A@T(z=1.35),17.32,32.83,2.08,'palladium',.415,2.96)
    rect(b,A@T(0,-.31,3.4),13.29,27.76,.37,'steel',.129,1.84)
    rect(b,A@T(0,-.3,3.75),12.44,26.94,.31,'brushed',.126,1.66)
    for side in [-1,1]:
        for j in range(4):
            disc(b,A@T(8.57*side,7.45-j*2.51,1.836,ry=side*pi/2),.652,.229,'black',12)
        rect(b,A@T(side*6.1,.1,4.014),.437,22.66,.16,'tin',.058)
    for j in range(6):
        rect(b,A@T(0,12.2-j*1.2,4.049),9.54,.415,.264,'tin',.079)
    b.text(A@T(0,-4.14,4.1,pi/2),'INOX',2.74,'black')
    for j in range(7):
        link(19.5+j*5.22,1.79+2.62*math.exp(-j*.83)+.25*max(j-4,0)**2,-.13*j*j+.21*j,-.046*j+.034*sin(j*1.722),-.24*math.exp(-j*.7)+.082*max(j-4,0)+.021*sin(j*2.43))
    b.end()

def chain():
    b=Batch('Albert')
    # Centrelines of a graduated chain, resampled by length. Rings alternate
    # inclinations, the flatter ones slouch between their taller neighbours.
    controls=[(-211,-134),(-206,-120),(-194,-118),(-181,-124),(-171,-128),(-155,-125),
              (-143,-137),(-147,-152),(-150,-173),(-142,-194),(-146,-210),(-161,-217),(-179,-209),(-193,-213)]
    line=list(cardinal(controls,14))
    lengths=[(Q-A).length for A,Q in zip(line,line[1:])]
    def sample(t):
        f=sum(lengths)*max(0,min(t,1))
        for i,l in enumerate(lengths):
            if f<=l or i==len(lengths)-1:
                return line[i].lerp(line[i+1],f/l)
            f-=l
    for i in range(CHAIN_LINKS):
        t=i/(CHAIN_LINKS-1)
        x,y=sample(t); x1,y1=sample(t+.008); x0,y0=sample(t-.008)
        f=.969+.081*sin(t*pi)+.024*sin(7*tau*t)
        ang=(.21 if i%2 else 1.51)+u(-.115,.13)+.075*cos(7*tau*t)
        z=(1.256 if i%2 else 2.339)*f+.532*math.exp(-29*t)
        M=T(x,y,z,atan2(y1-y0,x1-x0)+u(-.139,.128),ang,.038*sin(t*tau*7.2))
        metal=pick(['oldplating','gold','brass','gold','gold'])
        pts=[(3.17*f*cos(tau*k/18),1.723*f*sin(tau*k/18),0) for k in range(18)]
        path(b,M,pts,.589*f,metal,7,True)
        if i%8==3:
            # A soldered join
            disc(b,M@T(-.41,1.727*f,0,ry=pi/2),.645,.842,'nickel',9,.048)
    S=T(-195.91,-213.38,1.673,.371,rx=-pi*.5)
    turn(b,S,[(.85,-11.44),(1.51,-11.03),(1.63,-10.15),(1.27,-9.41),(.94,-2.72),
              (1.286,-1.54),(1.326,1.54),(.94,2.72),(1.27,9.41),(1.63,10.15),
              (1.51,11.03),(.85,11.44)],'oldplating',22)
    for k in [-10.56,-8.53,-2.21,2.21,8.53,10.56]:
        disc(b,S@T(z=k-.16),1.47 if abs(k)<10 else 1.67,.31,'gold',17,.08)
    ring(b,T(-192.88,-212.04,.56),2.56,1.11,1.67,'gold',28,.23)
    ring(b,T(-210.58,-134.612,1.22,.83),3.37,.86,1.83,'gold',30,.29)
    # short drop with a tiny swivel and watch key
    for i in range(DROP_LINKS):
        M=T(-163.05-i*.044,-214.19+i*3.35,1.99 if i%2 else 1.32,1.56+.17*sin(i),1.39 if i%2 else .26)
        path(b,M,[(2.881*cos(tau*k/14),1.523*sin(tau*k/14),0) for k in range(14)],.523,'brass',6,True)
    K=T(-162.91,-200.31,2.31,-.103)
    ring(b,K@T(z=-1.16),4.18,1.33,2.24,'oldplating',37,.34)
    B=K@T(0,3.78,0,rx=-pi/2)
    turn(b,B,[(1.238,0),(1.67,.72),(1.67,1.38),(1.34,1.92),(1.83,2.52),
              (2.17,3.84),(1.82,5.24),(1.374,6.14),(1.82,6.55),(1.76,7.15),(1.214,7.64),(1.21,14.09)],'oldplating',23)
    for j in range(5):
        disc(b,B@T(z=1.14+1.31*j),[1.793,1.781,2.29,2.072,1.83][j],.363,'gold',20,.081)
    rect(b,B@T(z=13.71),2.59,2.59,3.56,'steel',.191)
    rect(b,B@T(z=17.26),1.835,1.835,.047,'ink')
    b.end()

def stem(b,M,l,w,m):
    turn(b,M@T(z=w,ry=pi/2),[(w*.32,-l*.5),(w*.34,-l*.28),(w*.54,-l*.28),(w*.54,l*.08),(w*.70,l*.09),(w*.70,l*.29),(w*.38,l*.32),(w*.38,l*.5)],m,10)
    disc(b,M@T(.25*l,0,w,ry=pi/2),w,w*.75,'nickel',10,.07)
    disc(b,M@T(-.34*l,0,w,ry=pi/2),w*.8,w*.84,'brass',10,.05)

def screw_spill(b,M,n,dx,dy,colors):
    used=[]
    for i in range(n):
        r=u(.86,1.61)
        for k in range(80):
            x=u(-dx,dx); y=u(-dy,dy)
            if all(hypot(x-X,y-Y)>r+R+.28 for X,Y,R in used): break
        used.append((x,y,r))
        B=M@T(x,y,.02,u(-pi,pi))
        if i%3:
            screw(b,B,r,pick(colors),i%5==1)
            if i%2:
                disc(b,B@T(z=.47*r),.32*r,r*1.47,'steel',10)
        else:
            S=B@T(0,0,r,ry=pi/2)
            screw(b,S,r,pick(colors),i%4==0)
            disc(b,S@T(z=-r*2),r*.39,r*2,'nickel',10,.12)
            for j in range(3):
                disc(b,S@T(z=r*(-1.92+j*.33)),r*.47,r*.19,'steel',9,0)

def sorted_parts():
    b=Batch('Assortiments',BOX)
    # rear, left to right
    A=cell(0,1)[0]
    for i in range(BLANKS-5):
        M=A@T(u(-12,12),u(-13,7),i*.124+.06,u(-.67,.67))
        hand(b,M,u(8.63,15.1),u(1.2,2.71),pick(['black','blue','rose','gold']),i%3)
    A=cell(1,1)[0]
    spring(b,A@T(1,2,0,.31),17.2,6.25,'steel',3.48)
    spring(b,A@T(-4,-4,3.51,-1.4),12.1,4.38,'blue',2.08)
    A=cell(2,1)[0]
    for i in range(REAR_WASHERS):
        M=A@T(u(-13.9,13.9),u(-3,17),.16*(i%5),u(-pi,pi))
        ring(b,M,u(1.83,4.95),u(.52,1.4),u(.22,.75),pick(['black','steel','argent','brass']),21,0)
    A=cell(3,1)[0]
    tissue(b,A@T(0,0,.03,.013),35,45,curl=.24)
    for j in range(STEMS-11):
        M=A@T(-12+j*1.69,u(-6,2),.31,u(1.35,1.76))
        stem(b,M,u(14.2,26),u(.54,1.13),pick(['tin','steel','nickel']))
    # wheel stacks
    groups=[
        (cell(4,1)[0],[(0,-8,12.6),(-7,10,8.4),(10,9,8.17),(-10,-4,7),(5,3,9.6),(7,-7,6.8)]),
        (cell(1,0)[0],[(0,2,16.3),(-7,-8,10),(9,10,8.2),(-7,9,9.91),(11,-11,6.61),(-1,-10,7.28),(2,2,13.52)]),
        (cell(4,0)[0],[(0,6,14.5),(-5,-11,9.9),(11,-12,7.26),(9,8,7.84),(-6,2,9.88)]),
        (BOX.inverted()@DISH@T(z=1.55),[(-52,9,13),(-34,-5,9.5),(-22,11,10.25),(-50,-13,7.4),(-36,9,11.2),(4,-3,14.41),(11,-18,7.23),(13,7,8.54),(-1,-6,10.32),(2,20,6.98)])]
    remaining=TRAY_WHEELS
    for A,positions in groups:
        used=[]
        positions=positions[:remaining]
        remaining-=len(positions)
        for j,(x,y,r) in enumerate(positions):
            z=max([0]+[Z+.61 for X,Y,R,Z in used if hypot(x-X,y-Y)<R+r])
            used.append((x,y,r,z))
            M=A@T(x,y,z,u(-3,3))
            gear(b,M,r,pick(['brass','gold','brass','gold','tin','rose']),int(3*r+4),pick([4,5,5,6]))
            if j%3==1: disc(b,M,r*.069,2.37,'steel',12,.08)
    A=cell(0,0)[0]
    screw_spill(b,A,SCREWS-44,13,18,['steel','blue','blue','tin'])
    A=cell(2,0)[0]
    for i in range(PINIONS-4):
        M=A@T(u(-8.2,3.4),u(-3.8,9.51),.16*(i%3),u(-pi,pi))
        gear(b,M,u(1.79,3.51),pick(['tin','brass','blue']),U.randint(7,12),0,u(.95,2.78))
        disc(b,M,.57,u(2.81,5.),'nickel',10)
    A=cell(3,0)[0]
    for i in range(JEWELS):
        M=A@T(u(-14,14),u(-17,17),.02)
        jewel(b,M,u(1.5,2.34))
    b.end()

def spillage():
    b=Batch('Renverses')
    for x,y,r in [(-294,-221,3.3),(-181,-255,3.36),(-154,-112,3.28),(-253,-154,4.1)]:
        # diffuse skirt and a darker slightly off-centre pool
        border=[polar(r*u(.78,1.18),i*tau/22) for i in range(22)]
        plate(b,T(x,y,.027),[(a,p*.741) for a,p in border],.024,'oil')
        plate(b,T(x-.371,y+.29,.052),[(a*.564,p*.407) for a,p in border],.024,'oil')
        for j in range(3):
            disc(b,T(x+r*(.876+.26*j),y+r*.411*sin(j*3.991),.031),r*(.218-.06*j),.026,'oil',12,0)
    screw_spill(b,T(-262,-151,.04,.33),13,16,6,['steel','blue','blue','rose'])
    screw_spill(b,T(-179,-268,.1,-.25),9,11,6,['tin','blue','rose','gold'])
    screw_spill(b,T(-194,-343,.02,.29),6,7,11,['gold','tin','steel'])
    screw_spill(b,DISH@T(32,-22,1.57),16,14,6,['steel','blue','rose'])
    for i in range(5):
        hand(b,T(-268+u(-2,2),-263+u(-1,2),i*.191+.057,u(-.267,.237)),u(9,14),u(.97,1.99),pick(['blue','tin','red']),i%3)
    for i in range(4):
        M=T(-232+u(-7,6),-140+u(-3,6),.34*(i%2))
        gear(b,M,u(1.92,3.75),pick(['gold','tin']),10,0,1.05)
        disc(b,M,.68,3.04,'blue',12)
    for i in range(11):
        M=T(-230+i*1.239,-325+u(-7,6),.048,u(.97,1.47))
        stem(b,M,u(12,22.6),u(.58,1.12),pick(['tin','steel','black']))
    spring(b,T(-239,-346.13,.04,-.36),11,3.88,'steel',2.11)
    # Assorted replacement heads from the wrong tray, several stripped by hand
    for j,(x,y) in enumerate([(-199,-321),(-189,-329),(-191,-325),(-200,-314),(-194,-317),(-184,-319),(-195,-314)]):
        M=T(x,y,.045,.72*j)
        screw(b,M,1.581 if j%2 else 1.364,['violet','red','blue','violet','rose','red','gold'][j],j%2==0)
        if j in (1,3):
            disc(b,M@T(z=.564),.454,1.093,'tin',12,.07)
    for i in range(FILINGS):
        x,y=pick([(-226,-132),(-148,-201),(-319,-231),(-275,-292),(-180,-352)])
        M=T(x+u(-8,8),y+u(-5,5),.16,u(-pi,pi))
        path(b,M,[(j*.24,.19*sin(j*.77),.14+.14*cos(j*.76)) for j in range(U.randint(4,13))],u(.094,.163),pick(['brass','steel','rose']),4)
    b.end()

def spring_test():
    """A removed balance on a portable timing fixture, between the two jobs."""
    b=Batch('Porte_balancier',T(-245.7,-303,0,.613))
    # turned miniature timing block with cork base
    disc(b,I,13.4,1.04,'cork',48,.288)
    turn(b,T(z=.96),[(13.5,0),(14.57,.679),(14.8,1.25),(14.8,3.54),(14.28,4.04),
                       (13.6,4.27),(13.6,5.13),(13.85,5.83),(13.6,6.7),(12.36,7.10)],'crimson',52)
    ring(b,T(z=3.47),14.921,.48,.664,'oldplating',48,.17)
    for j in range(45):
        rect(b,T(a=j*tau/45)@T(14.73,0,2.46),.326,.612,1.087,'rust',.11)
    disc(b,T(z=8.039),12.536,.426,'black',52)
    ring(b,T(z=8.427),13.08,1.12,.522,'palladium',48,.092)
    # sprung steel clamp
    for s in [-1,1]:
        B=T(a=pi*.5*s)
        rect(b,B@T(12.87,0,6.24),2.2,6.58,4.74,'steel',.324,.59)
        rect(b,B@T(11.83,0,10.02),2.66,4.11,1.61,'oldplating',.289,.47)
        screw(b,B@T(12.26,0,11.628,u(-pi,pi)),.941,'blue')
        disc(b,B@T(13.42,0,7.464,ry=pi/2),.927,1.574,'steel',16)
        disc(b,B@T(14.83,0,7.464,ry=pi/2),1.957,1.71,'nickel',20,.152)
    ring(b,T(z=8.478),11.876,1.17,.467,'gold',52,.085)
    for j in range(3):
        M=T(a=j*tau/3+.35)@T(11.311,0,8.92)
        disc(b,M,.812,1.763,'steel',14)
    C=T(-.428,.153,9.064,.63)
    disc(b,C@T(z=-.622),1.4,.74,'nickel',22)
    oscillator(b,C,9.31,'Essai',5.6,3.13,3)
    ring(b,T(z=10.433),11.718,.896,.483,'argent',48)
    for j in range(3):
        screw(b,T(a=j*tau/3+.35)@T(11.311,0,10.83),.817,'blue')
    # Escapement under the rim, test train driven by the fixture
    g=Batch('Essai_roue',b.A@T(6.416,-1.353,8.601))
    gear(g,I,3.983,'brass',15,4,.312)
    rotor(g,'index',5.6,3.13,.20944)
    disc(b,T(6.41,-1.353,8.483),.573,.657,'red',14)
    b.end()

def paper_cell(b,M,w,d,h,m='paper'):
    # Flat-fronted pour boat, clipped and folded from bench paper
    y=d*.5
    x=w*.5
    rect(b,M,w,d,.176,m,.052,.223)
    for side in [-1,1]:
        D=M@T(side*x,0,.1,pi/2,rx=pi/2+side*.291)
        plate(b,D,[(-y,.0),(-y*.265,.896*h),(.76*y,h),(y,.677*h),(y,0)],.17,m)
        chip(b,D@T(.23*y,h*.386,.179),.44*w,.364,'linen')
    D=M@T(0,y,.067,rx=1.225)
    plate(b,D,[(-x,0),(-x-.22*h,.63*h),(-x+.09*h,h),(x-.134*h,h),(x+.235*h,.66*h),(x,0)],.182,m)
    # old catalogue rule on the reused stock
    rect(b,D@T(0,.82*h,.188),w*.952,.159,.018,'rust')
    for s in [-1,1]:
        plate(b,D@T(z=.191),[(s*x,0),(s*(x+.295*h),h*.79),(s*(x-.61*h),h*.612)],.174,'linen')

def overflow():
    b=Batch('Godets')
    # Three removable cells, left empty or nearly so with the contents poured forward.
    M=T(-347,-228.43,.031,-.154)
    paper_cell(b,M,23.65,15.11,6.87,'linen')
    b.text(M@T(0,1,.19),'Nº 12',2.51,'script',.28)
    for i in range(13):
        x,y=u(-12,10),u(-17,-7)
        C=M@T(x,y,.21 if y>-9 else .074,u(-pi,pi))
        ring(b,C,u(1.445,2.363),u(.528,.909),.346,pick(['brass','steel','black']),15,0)
    for i in range(3):
        M2=M@T(-4.+u(-5.82,6.77),u(-15,-10.5),.376,u(-.224,.51))
        stem(b,M2,11.38,1.05,'steel')
    M=T(-287,-281,.027,-.791)
    paper_cell(b,M,22,12.33,5.776,'paper')
    # blue cap screws, a turned bearing and wind stem
    screw_spill(b,M@T(.5,-12,.04),7,9,4,['tin','gold','blue','blue'])
    stem(b,M@T(.88,-9,.37,-.17),17.1,.71,'nickel')
    jewel(b,M@T(6,-1,.181),1.164)
    M=T(-261,-175,.036,.136)
    paper_cell(b,M,19.36,23.27,7.54,'paper')
    b.text(M@T(0,7.3,.186,-.12),'BAL.',3.2,'rust')
    screw(b,M@T(-6.3,3,.201,-.379),1.55,'blue')
    for j,(x,y) in enumerate([(-5,-12),(-6,-19),(.5,-15),(5,-11),(1,-5),(-10,-14)]):
        A=M@T(x,y,.191 if y>=-12 else .047,u(-pi,pi))
        gear(b,A,2.682-j*.138,['tin','blue','gold'][j%3],10,0,1.03)
        disc(b,A,.68,2.694,'steel',10,.054)
    gear(b,M@T(-6,-28,.058,.1),7.775,'gold',33,5,.551)
    gear(b,M@T(-9,-21,.621,-.567),5.91,'tin',27,4,.557)
    ring(b,M@T(-6,-28,.613),1.351,.484,.266,'blue',16,0)
    b.end()

def barrel(b,M,r,h,metal):
    disc(b,M,r-.46,h,'oldplating',38,.27)
    gear(b,M@T(z=.311),r+.753,metal,42,0,.56)
    ring(b,M@T(z=h-.31),r-.4,1.051,.553,metal,44,.161)
    ring(b,M@T(z=h-.013),r-1.612,.164,.045,'black',37,0)
    disc(b,M@T(z=h-.082),r*.425,.789,metal,24,.112)
    screw(b,M@T(z=h+.706,a=.347),1.57,'blue')
    for j in range(6):
        disc(b,M@T(a=j*tau/6)@T(r*.65,0,h+.028),r*.076,.071,'tarnish',12,0)

def tray_job():
    b=Batch('Reserve',BOX)
    numbered_packets()
    # Two tiny spring drums, elevated tilted wheel and partially dismantled lever
    barrel(b,cell(0,1)[0]@T(-7,-9,1.046,.34,.037),8.69,5.49,'nickel')
    A=cell(4,1)[0]
    barrel(b,A@T(-3,4,3.15,.34,.11),10.178,6.45,'brass')
    gear(b,A@T(1,3,10.08,-.084,.096),13.62,'tin',51,5,.71)
    disc(b,A@T(1,3,10.376),1.063,2.627,'blue',18)
    A=cell(1,0)[0]@T(.81,3,6.539,-.298,.195)
    gear(b,A,13.529,'oldplating',52,4,.68)
    ring(b,A@T(z=.658),2.278,1.207,.635,'nickel',21,.116)
    # A 19th c. spare lever cock, with a jewel and pierced pivot
    A=cell(3,0)[0]@T(-4.1,1,.88,.321)
    plate(b,A,[(-3,-11),(-1.4,4),(-5,11),(-1.07,13),(5.1,13),(4.81,8),(2.3,4),(2.5,-11)],1.427,'brass')
    disc(b,A@T(0,-10.88),2.72,1.425,'brass',20,.21)
    jewel(b,A@T(0,-10.88,1.442),2.237)
    screw(b,A@T(.24,10.1,1.441),1.67,'blue')
    for j in range(7): rect(b,A@T(.2,j*.94-4.34,1.414,.411),2.71,.141,.076,'tarnish')
    # A glass screw pot in one of the cells
    A=cell(2,0)[0]@T(-3.1,3.68,.03)
    ring(b,A,14.41,1.986,9.786,'tube',46,.471)
    ring(b,A@T(z=9.364),14.613,1.514,1.22,'crystal',42,.211)
    ring(b,A@T(z=.17),14.71,1.109,1.336,'steel',46,.241)
    for j in range(GLASS_POT_SCREWS):
        t=u(0,tau);g=u(1.21,9.882)
        M=A@T(*polar(g,t),u(.371,2.483),u(0,pi),u(-.18,.29))
        screw(b,M,u(1.038,1.681),pick(['tin','blue','blue','brass']),j%4==1)
        disc(b,M@T(z=.586),.47,1.84,'steel',10,.075)
    # crumpled pink repair ticket curled up the middle divider
    A=cell(2,1)[0]@T(.514,-11.31,.315,-.138)
    for M,x0,x1 in [(A,-14,12.56),(A@T(12.54,0,0,ry=-1.1),0,12.)]:
        rect(b,M@T((x0+x1)*.5,0),x1-x0,11,.213,'lilac',.072)
    b.text(A@T(-1,0,.226,-.13),'13  /  04',4.311,'script',.229)
    b.end()


def date_ring(b,M,r):
    # With a date wheel already under repair, calendar ring has been set to one side
    ring(b,M,r,3.165,.577,'ivory',80,.104)
    ring(b,M@T(z=.552),r-.14,.211,.054,'tarnish',80,0)
    ring(b,M@T(z=.547),r-2.796,.193,.063,'oldplating',80,0)
    for j in range(31):
        D=M@T(a=tau*j/31)@T(0,r-1.53,.589)
        c='crimson' if j%2==0 else 'ink'
        b.text(D,str(j+1),2.3,c)
        plate(b,D@T(0,-1.53,-.56),[(-.846,0),(.713,0),(.538,-.462),(-.714,-.873)],.249,'nickel')

def luggage():
    # Pencil tag tied back to the silver bow. An old knot and fraying cord.
    b=Batch('Ficelle',T(z=.103))
    M=T(-402,-156,.1,.307)@T(14.11,-.33,.251)
    ring(b,M,1.752,.739,.256,'oldplating',16)
    disc(b,M,.966,.097,'ink',14)
    path(b,M,[(1.483*cos(j*tau/18),.315*sin(j*tau/18),1.08+1.091*sin(j*tau/18)) for j in range(18)],.338,'red',6,True)
    knots=[(-388.45,-152.03,2.21),(-389.14,-151.44,1.46),(-387.16,-146.48,.35),
        (-376.6,-143.56,.33),(-361.3,-143.8,.44),(-350,-147.48,.52),
        (-338.59,-149.64,.32),(-323.77,-148.36,.37),(-317.65,-151.51,.91),
        (-312.58,-149.22,2.95),(-311.6,-146.74,3.31),(-310.1,-144.78,3.74)]
    pts=list(cardinal(knots,5))
    path(b,I,pts,.278,'crimson',6)
    # Thread fibres along the length of the twisted cord
    for i in [0,1]:
        q=[]
        for j,v in enumerate(pts):
            a=j*1.571+pi*i
            q.append((v.x,v.y+.253*sin(a),v.z+.259*cos(a)))
        path(b,I,q,.076,'red' if not i else 'fibre',4)
    for a in [0,1.1,2.1]:
        M=T(-310.56,-144.837,3.576,a)
        path(b,M,[(1.27*cos(j*tau/18),.636*sin(j*tau/18),1.469*sin(j*tau/18)) for j in range(18)],.352,'crimson',5,True)
    path(b,I,list(cardinal([(-311.3,-144.8,3.19),(-313.42,-140.34,2.33),(-317.442,-138.73,.45),(-321.374,-138.61,.5)],5)),.257,'red',5)
    for i in range(8):
        path(b,I,[(-321.1,-138.61,.51),(-322.1,-138.61+u(-.4,.4),.57),(-323.1+u(-.8,.5),-138.31+u(-1,1),u(.24,.85))],.068,'crimson' if i%2 else 'fibre',4)
    b.end()

def paperclip(b,M):
    pts=[(-1.126,1.866,0),(-1.116,-4.379,0),(-.966,-6.346,.054),(.368,-6.993,.074),
         (1.39,-6.13,.049),(1.671,-3.926,0),(1.684,5.624,-.021),(.611,7.716,-.176),
         (-1.51,7.458,-.358),(-2.251,5.04,-.436),(-2.171,-4.835,-.441),(-1.683,-7.474,-.441),
         (.159,-8.361,-.441),(2.458,-7.076,-.445),(2.71,-3.62,-.444),(2.586,3.564,-.43)]
    path(b,M,list(cardinal(pts,4)),.296,'nickel',7)

def near_job():
    b=Batch('Quantieme')
    # Battered clips and date stamp on packet
    paperclip(b,T(-192.69,-239.51,2.66,.102))
    paperclip(b,T(-410.18,-187.8,2.176,-.412))
    date_ring(b,T(-280.16,-407.53,1.785,.378,.021,.052),15.22)
    # brass spring keeper, tension screw and sheared-off teeth
    M=T(-279.44,-387.77,.09,-.73)
    plate(b,M,[(0,.118),(-2.5,1.73),(-3.88,1.175),(-8.052,-1.335),
               (-2.24,-.53),(0,-2.18),(1.59,-.884),(6.765,-1.45),(8.58,.26),(6.267,-.516),(2.11,-.03)],.494,'steel')
    screw(b,M@T(-.413,-.43,.476),.965,'blue',True)
    for j in range(5):
        path(b,T(-278+u(-4,3),-421+u(-3,4),.385,u(-1,1)),
             [(0,0,0),(.71,.164,.11),(1.17,.044,.12)],.218,'oldplating',5)
    # Spare winding wheels tipped out near the chamois
    A=T(-349.45,-382.54,.049,.471)
    gear(b,A,9.467,'brass',43,6)
    gear(b,A@T(-10,-7,.553,-.566),6.276,'steel',23,4)
    screw_spill(b,T(-355.75,-392.66,.048,-.113),12,13,6,['steel','blue','gold'])
    for j in range(4):
        stem(b,T(-341+j*1.38,-403+u(-6,7),.046,u(1.351,1.687)),u(12.,19.),u(.562,.874),'tin')
    # Broken spring bars abandoned when the leather tore
    A=T(-188.146,-413.58,.053,-.195)
    stem(b,A,18.733,.87,'palladium')
    stem(b,A@T(-5.61,-4.289,0,.247),10.03,.794,'nickel')
    for j in range(7):
        C=A@T(-2.56+j*.608,-4.06+.238*j,.725,.281,ry=pi/2)
        ring(b,C,.66,.16,.284,'gold',10,0)
    for j in range(17):
        A=T(-190+u(-7,8),-415+u(-8,9),.083,u(-pi,pi))
        path(b,A,[(0,0,.041),(.6,u(-.286,.221),.373),(u(1.21,2.46),.117,.18)],.086,'fibre',4)
    b.end()

def numbered_packets():
    # Folded heads rest against the rear fence, held under the loose steel parts.
    for i,(j,w,d,a,rx,m,txt) in enumerate([(0,27.27,29,.14,1.164,'linen','Aiguilles'),(3,32.5,24,-.041,1.163,'paper','Tiges')]):
        A=BOX@cell(j,1)[0]@T(0,12.87 if i==0 else 14.3,.044,a,rx)
        b=Batch('Reserve_'+txt,A)
        rect(b,T(y=d*.5),w,d,.818,m,.19,.565)
        plate(b,T(z=.84),[(-.49*w,.979*d),(.494*w,.977*d),(.184*w,.691*d),(-.29*w,.69*d)],.232,'linen')
        rect(b,T(0,d*.589,.823),w*.898,.199,.041,'crimson')
        rect(b,T(0,d*.209,.823),w*.861,.116,.031,'crimson')
        for s in [-1,1]:
            rect(b,T(s*w*.406,d*.911,1.077),1.166,.506,.198,'black',.068)
            rect(b,T(s*w*.474,d*.44,.818),.123,d*.72,.064,'rust')
            rect(b,T(s*w*.506,d*.511,.041),.311,d*.89,.356,'edge',.074)
        # pencil strokes of a crossed-out lot number, corner smudge
        for k in range(5):
            chip(b,T(-.382*w+k*.871,.628*d,.821,.191-.04*k),1.41,.173,'script')
        rect(b,T(-.316*w,.635*d,.862,-.061),6.86,.133,.045,'crimson')
        chip(b,T(.39*w,.201*d,.846,.476),3.68,1.16,'linen')
        o=b.end()
        for L,body,sz,ink,sl in [(T(.31,d*.409,.892,-.083),txt,4.69,'script',.162),(T(0,d*.816,1.086),'8  ¼' if not i else '116',3.71,'crimson',0)]:
            t=b.text(I,body,sz,ink,sl)
            t.parent=o; t.location=L.translation*.001; t.rotation_euler=L.to_euler()
        if not i:
            # Thin empty stock paper lifts a little from the rim in the draught.
            for f in range(-4,129,2):
                q=math.exp(-((f-62)/13)**2)
                o.rotation_euler.x=rx+.011+.007*sin(f*.29)+q*(.081+.034*sin(f*.786))
                o.keyframe_insert('rotation_euler',index=0,frame=f)
            o.animation_data.action.name=P+'papier_brise'

def bench_scars():
    # A few of the small things that survive wiping the mat with a rag.
    R=random.Random(SEED+411)
    b=Batch('Etau')
    for x,y,count in [(-246,-135,19),(-174,-263,18),(-203,-89,8),
                      (-284,-231,17),(-306,-269,11),(-231,-338,18),(-149,-373,6)]:
        for j in range(count):
            A=T(x+R.gauss(0,3.62),y+R.gauss(0,2.04),.049,R.uniform(0,pi))
            chip(b,A,R.uniform(.195,1.271),R.uniform(.133,.421),R.choice(['rust','brass','oldplating','charcoal','nickel']))
    for j in range(23):
        x,y=R.choice([(-339,-228),(-233,-328),(-180,-309),(-164,-115),(-418,-313),(-304,-227)])
        A=T(x+R.uniform(-5,5),y+R.uniform(-4,5),.089,R.uniform(-pi,pi))
        path(b,A,[(k*.237,.327*sin(.62*k),.058*(1+cos(k*.56))) for k in range(R.randint(5,19))],.079,R.choice(['linen','edge','oldplating','steel']),4)
    b.end()

def repaired_rim():
    b=Batch('Reprises',BOX)
    R=random.Random(SEED+1211)
    # Two cracks mended with staples hammered over the split.
    for side in (-1,1):
        A=T(89.12*side,-53.08,19.07,.183*side)
        for j in [-1,1]:
            B=A@T(.54*j,.877*j,.0,.115*j)
            path(b,B,[(-3.61,0,-1.57),(-3.53,0,.26),(-3.196,0,.586),
                       (2.893,0,.414),(3.447,0,.212),(3.44,0,-1.491)],.229,'nickel',6)
            for s in (-1,1):
                disc(b,B@T(s*3.421,0,.001),.503,.066,'black',10,0)
    # A replacement latch with older screw holes beside it
    B=T(106.91,2,10.12,pi/2,pi/2)
    rect(b,B,24.881,10.173,.678,'tarnish',.169,1.018)
    rect(b,B@T(z=.661),24.333,9.371,.396,'oldplating',.121,.719)
    for s in (-1,1):
        screw(b,B@T(s*9.754,-.501,1.111,.569*s),1.17,'black',True)
        disc(b,B@T(s*15.392,.419,.00),1.04,.066,'ink',10)
        disc(b,B@T(s*15.422,.371,.057),.592,.134,'rust',12)
    rect(b,B@T(0,1.446,.961),13.22,3.22,1.831,'bronze',.38,.654)
    path(b,B,list(cardinal([(-4.47,1.531,1.722),(-6.08,-1.024,3.96),(-4.19,-4.194,4.5),
                           (.25,-5.223,4.51),(4.908,-3.917,4.175),(6.124,-.73,3.904),(4.413,1.441,1.79)],4)),.621,'gold',7)
    # tack heads, old trowel cuts and splinters scattered along the interior edges
    for i in range(5):
        for side in (-1,1):
            M,dx=cell(i,side>0)
            for j in range(9):
                X=R.uniform(-.392,.392)*dx
                C=M@T(X,side*R.uniform(20.52,23.14),.116,R.uniform(-.19,.11))
                chip(b,C,R.uniform(.592,3.485),R.uniform(.16,.559),R.choice(['rust','edge','nickel','tarnish']))
        x=.5*(CELL_X[i]+CELL_X[i+1])
        for j in (-1,1):
            A=T(x+j*4.24,52.78,19.139,R.uniform(-1,1))
            disc(b,A,.627,.111,'tarnish',12,.025)
            disc(b,A@T(z=.091),.432,.174,'nickel',12,.052)
        # cabinet numbers, faded from being wiped
        M=T(x,50.733,14.71,R.uniform(-.046,.039),pi/2)
        rect(b,M,13.763,6.051,.231,'linen',.074,.182)
        b.text(M@T(0,.14,.24,-.054),['1','2','2 bis','4','5'][i],3.67,'pencil')
    b.end()

def winding_spares():
    """Keyless work, winding ratchets and a small packet of loose winding buttons."""
    b=Batch('Remontoirs',BOX)
    # Edge of the front-right wheel pile. A cut barrel cover with the winding
    # click, a pair of negative-set winding stems and one replacement button.
    A=cell(4,0)[0]@T(-5.81,3.51,2.624,-.632,.057)
    R=9.014
    turn(b,A,[(R-.691,0),(R,.24),(R,.786),(R-.41,1.067),(R-1.23,1.211),
              (R-1.79,.619),(R-2.022,.602)],'oldplating',46)
    ring(b,A@T(z=.581),R-2.066,.126,.084,'tarnish',48,0)
    for j in range(5):
        M=A@T(a=tau*j/5)@T(R*.584,0,.613)
        disc(b,M,.946,.05,'ink',16,0)
        ring(b,M@T(z=.047),1.03,.125,.082,'tin',14,.031)
    gear(b,A@T(z=.621),3.503,'steel',19,0,.659)
    screw(b,A@T(z=1.28,a=-.591),1.33,'blue')
    A=cell(0,0)[0]@T(7.214,13.161,1.043,-.274)
    for i in range(2):
        M=A@T(-5.742*i,-6.641*i,2.556,u(-.196,.191),ry=pi/2)
        crown(b,M,2.878 if not i else 2.46,'gold' if i else 'argent')
        disc(b,M@T(z=-9.744),.477,10.19,'steel',12)
        disc(b,M@T(z=-5.184),1.476,2.23,'blue',16)
    A=cell(2,1)[0]@T(0,9.477,1.03,-.171,.104)
    plate(b,A,[(-12.114,-2.593),(-1.631,-1.044),(3.478,-3.64),(11.827,-1.516),
               (12.26,1.758),(4.273,1.128),(2.72,3.642),(-.074,4.012),(-3.643,1.699),(-12.046,1.227)],.852,'nickel')
    jewel(b,A@T(z=.85),1.99)
    for i in [-1,1]: screw(b,A@T(9.44*i,0,.858,-1.421*i),1.34,'blue')
    b.end()
    # A minute, dismantled keyless yoke on the enamel tray
    b=Batch('Bascule',DISH)
    A=T(-1.021,-25.39,1.491,-.127)
    plate(b,A,[(-7.37,-1.34),(-2.8,-.94),(.04,-3.47),(3.741,-2.45),
               (8.459,-4.071),(5.621,-.619),(3.916,-.143),(.977,2.04),
               (-.67,1.48),(-4.643,.271),(-7.138,1.649)],.577,'palladium')
    gear(b,A@T(1.612,-.664,.632),2.685,'gold',12,0,.53)
    screw(b,A@T(1.612,-.664,1.163,.472),1.063,'blue')
    screw(b,A@T(-5.91,0,.574,1.476),.944,'black')
    # Two dropped links, one still carrying a split bar
    for i in range(2):
        D=T(-52.944+i*11.99,-25.712+i*1.638,1.518,-.478+i*.967)
        rect(b,D,8.989,4.728,2.33,'palladium',.418,.67)
        rect(b,D@T(z=2.101),3.477,5.655,.661,'oldplating',.191,.468)
        if not i: disc(b,D@T(-9.952,.983,1.119,ry=pi/2),.495,16.17,'nickel',12,.063)
    b.end()


def fob():
    """Brass pocket compass on a subsidiary swivel. One chipped cardinal."""
    A=T(-164.23,-151.55,.025,-.274)
    b=Batch('Boussole',A)
    # Back, dark ground, gilded bezel, warm reflected bands inside the glass
    turn(b,I,[(8.71,0),(10.94,.47),(11.46,1.09),(11.54,2.76),(11.35,3.34),
              (10.7,3.52),(10.16,3.4),(9.87,3.1),(9.87,1.68)],'oldplating',54)
    for z,r,w,h,m in [(1.36,11.65,.61,.291,'gold'),(1.76,11.62,.68,.21,'bronze'),
                      (3.482,10.76,.36,.168,'gold'),(1.773,9.62,.16,.06,'linen'),(1.77,5.18,.21,.081,'gold')]:
        ring(b,T(z=z),r,w,h,m,48,0)
    disc(b,T(z=1.648),9.9,.124,'marine',54,.025)
    for j in range(48):
        M=T(a=j*tau/48)
        if j%12:
            rect(b,M@T(0,9.02,1.781),.164,.904 if j%3==0 else .463,.054,'linen')
        else:
            b.text(M@T(0,8.004,1.801),['N','O','S','E'][j//12],3.284,'red' if not j else 'ivory')
        if not j%3:
            length=6.58 if j%12==0 else 5.613 if j%6==0 else 3.68
            for side in [-1,1]:
                plate(b,M@T(z=1.86 if j%6==0 else 1.825),[(0,0),(.92*side,1.73),(0,length)],
                    .028,'paper' if side==1 else 'oldplating')
        if j%3==2:
            chip(b,M@T(10.97,0,3.451,.863),.827,.289,'tarnish')
    # Bearing and a blued cap. Needle shivers and settles under its own inertia.
    disc(b,T(z=1.885),.72,1.016,'gold',16)
    g=Batch('Aiguille_aimantee',A@T(z=2.27))
    for s in [-1,1]:
        M=T(a=0 if s==1 else pi)
        plate(g,M,[(-1.18,0),(0,8.77),(1.18,0)],.13,'crimson' if s==1 else 'tin')
        plate(g,M@T(z=.123),[(0,0),(0,8.77),(1.18,0)],.036,'red' if s==1 else 'paper')
    ring(g,I,1.319,.585,.38,'gold',21)
    o=g.end()
    for f in range(-4,127,2):
        o.rotation_euler.z=-.96+.437*math.exp(-f/37)*sin(.238*f+.638)
        o.keyframe_insert('rotation_euler',index=2,frame=f)
    o.animation_data.action.name=P+'Nord'
    disc(b,T(z=2.677),.797,.284,'blue',14)
    disc(b,T(z=3.008),9.948,.127,'mica',48,.041)
    M=T(0,10.65,2.216,rx=-pi/2)
    turn(b,M,[(1.636,0),(2.22,1.031),(1.77,1.519),(1.207,1.866),
              (1.713,2.737),(1.86,3.151),(1.54,3.6)],'brass',18)
    path(b,T(0,16.7,1.57,.31,.18),[(*polar(3.36,k*tau/23),0) for k in range(23)],.665,'gold',7,True)
    for j in range(2):
        C=T(.09-.317*j,20.656+j*3.6,2.302 if not j else 1.467,-.088+.291*j,ry=1.421 if not j else .239)
        path(b,C,[(1.614*cos(tau*k/16),3.233*sin(tau*k/16),0) for k in range(16)],.521,'brass',6,True)
    b.end()

def awaiting_service():
    """Springs, collets and part-spent wax. Stock for a broken staff."""
    R=random.Random(SEED+1587)
    b=Batch('Fournitures',BOX)
    # The high end of an uncoiled mainspring, caught in disassembly
    M=cell(1,1)[0]@T(1,2,0,.31)
    pts=[(16.7,-3.4,1.97),(15.7,-8.75,2.28),(13.06,-12.5,2.8),
         (8.24,-16.61,4.7),(7.24,-19.35,8.12),(7.46,-21.6,11.1),
         (6.09,-22.706,13.93),(2.97,-22.71,14.96),(-2.13,-22.812,14.1),(-6.368,-23.98,12.44)]
    ps=list(cardinal(pts,4))
    # Flat ribbon cross section kept upright until it curls over
    rows=[]
    for j,p in enumerate(ps):
        tangent=(ps[min(len(ps)-1,j+1)]-ps[max(j-1,0)]).normalized()
        lat=tangent.cross(Vector((0,0,1))).normalized()
        vert=lat.cross(tangent)
        rows.append([tuple(p+lat*x+vert*z) for x,z in [(-.091,-1.68),(.091,-1.68),(.091,1.68),(-.091,1.68)]])
    stack(b,M,rows,'steel',False,True)
    path(b,M,[r[2] for r in rows],.096,'tin',4)
    # Spare spoked balance, worn rivets, abandoned next to a jewelled bridge
    Q=cell(3,0)[0]@T(8.76,5.37,1.554,.383,-.137,.116)
    ring(b,Q,7.677,1.028,.776,'gold',36,.117)
    for j in range(3):
        L=Q@T(a=tau*j/3)
        plate(b,L,[(0,-.827),(5.87,-.456),(7.01,-1.049),(7.01,1.049),(5.87,.456),(0,.827)],.547,'brass')
    for j in range(10):
        disc(b,Q@T(*polar(7.17,j*tau/10),.752),.395,.231,'blue' if j==6 else 'tin',8,0)
    disc(b,Q,1.178,1.333,'black',16)
    spring(b,Q@T(z=.912),5.69,3.63,'blue',.32)
    disc(b,Q@T(z=1.258),.44,1.779,'tin',10)
    # Loose collets and split steel retaining clips sheltering by dividers.
    for i,j,x,y,l in [(3,0,-13,13,3.93),(3,0,-9.8,7.3,3.07),(4,1,-15.3,14,4.28),
                       (4,0,14,13.1,5.5),(0,0,-10.66,15.74,4.15),(2,0,13.57,8.06,3.55)]:
        C=cell(i,j)[0]@T(x,y,.099,R.uniform(0,tau))
        sector(b,C,l,l*.763,.424,tau-.406,.485,R.choice(['steel','blue','brass']),22)
        for side in [-1,1]:
            D=C@T(a=.451*side)@T(l*.784,0,0)
            disc(b,D,.964,.527,'nickel',10)
            disc(b,D@T(z=.523),.435,.032,'ink',8,0)
    # Second winding arbor across the stem tissue, a freshly blued crown
    M=cell(3,1)[0]@T(3,1,4.468,.487,ry=pi/2)
    crown(b,M,3.81,'blue')
    disc(b,M@T(z=-14.86),.687,15.09,'steel',14,.096)
    gear(b,M@T(z=-8.31),2.481,'brass',11,0,1.95)
    disc(b,M@T(z=-6.4),1.432,1.854,'palladium',16)
    b.end()

    b=Batch('Tourillons',DISH)
    # Split wheel disassembled on the enamel, winding ratchet and a cock
    Q=T(25.58,19.83,1.56,.376)
    gear(b,Q,7.236,'steel',26,6,.63)
    gear(b,Q@T(z=.676),3.131,'gold',12,0,1.43)
    screw(b,Q@T(z=2.119,a=.428),1.68,'blue',True)
    A=T(6.123,20.978,3.11,.647,.072)
    plate(b,A,[(-11,-1.5),(-9,-3),(-4,-1.4),(.2,-2.7),(4.62,-1.82),(8.861,-4.29),
               (9.61,.41),(6.54,2.44),(.581,1.06),(-6.347,3.01),(-10.6,2.28)],.874,'oldplating')
    path(b,A,[(-10.44,2,.86),(-6.42,2.639,.86),(.36,.749,.86),(6.71,2.032,.86),(9.53,.227,.86)],.124,'gold',4)
    jewel(b,A@T(-.411,-.754,.875),1.57)
    for x in [-8.33,7.44]:
        screw(b,A@T(x,-.116,.891,.84*x),1.279,'blue' if x>0 else 'tin')
    for i in range(3):
        stem(b,T(37.32+i*1.526,20.4-i*2.41,1.499,.729-.291*i),12.27+.4*i,.84,'tin')
    b.end()

    b=Batch('Jetons')
    # Poured lots. One overlooked part inside each boat and a few on the mat.
    C=T(-347,-228.43,.031,-.154)
    ring(b,C@T(-7.29,3.74,.182),3.036,.67,.492,'blue',24)
    ring(b,C@T(-5.81,2.34,.681),2.25,.706,.41,'nickel',20)
    b.text(C@T(0,7.555,.067,rx=1.225)@T(.2,3.437,.209),'0,8',3.94,'crimson',.181)
    C=T(-287,-281,.027,-.791)
    gear(b,C@T(-5.157,1.259,.186),3.11,'gold',15,0,.778)
    screw(b,C@T(-5.157,1.259,.966,a=-.747),1.881,'blue',True)
    rect(b,C@T(0,-3.897,.18),20.66,.32,.03,'rust')
    C=T(-261,-175,.036,.136)
    screw(b,C@T(-1.323,1.712,.211,a=.924),1.86,'violet',True)
    # Retaining nuts and remnants of blue sealing compound
    for x,y,m in [(-292,-224,'steel'),(-283,-222,'brass'),(-284,-228,'blue'),(-337,-229,'gold'),
                  (-224,-312,'blue'),(-203,-318,'tin'),(-182,-314,'rose'),(-180,-322,'gold')]:
        C=T(x,y,.04,R.uniform(0,pi))
        ring(b,C,2.062,1.193,.925,m,8,.167)
        ring(b,C@T(z=.918),1.504,.249,.165,'palladium',12,0)
    b.end()


def overflow_stock():
    """Old matching stock, carried in handfuls. Settle against the actual tray contents."""
    from mathutils.bvhtree import BVHTree
    R=random.Random(SEED+392)
    choose=R.choice; uniform=R.uniform
    # Use tray coordinates in mm. Include the paperwork and existing high stacks.
    vs=[]; fs=[]
    for o in col.objects:
        if o.type!='MESH' or o.name.startswith(P+'Bracelet'): continue
        if (o.location-origin).y<-.14: continue
        M=BOX.inverted()@Matrix.Translation((o.location-origin)*1000)@o.rotation_euler.to_matrix().to_4x4()
        offset=len(vs)
        vs.extend([M@(v.co*1000) for v in o.data.vertices])
        fs.extend([tuple(offset+i for i in q.vertices) for q in o.data.polygons])
    pile=BVHTree.FromPolygons(vs,fs)
    def level(x,y):
        p=pile.ray_cast((x,y,39),(0,0,-1))[0]
        return p.z if p else 4.11
    b=Batch('Lots',BOX)
    placed=[]
    def put(x,y,r,h,rot,zmax=15.76):
        # Find three point support. For each gentle tilt the upper envelope
        # sets Z. Gravity wants the lowest possible centre of mass.
        sample=[(0.,0.)]+[polar(r*.906,i*tau/8) for i in range(8)]
        heights=[]
        for dx,dy in sample:
            c=x+dx; d=y+dy
            heights.append((dx,dy,max([level(c,d)]+[Z+h0+a*(c-X)+e*(d-Y) for X,Y,r0,Z,a,e,h0 in placed if (c-X)**2+(d-Y)**2<r0*r0])))
        choices=[(0.,0.)]+[polar(t,s*tau/9) for t in (.125,.265,.449) for s in range(9)]
        z,a,e=min((max((H-dx*a-dy*e) for dx,dy,H in heights),a,e) for a,e in choices)
        if z>zmax: return None
        placed.append((x,y,r*.925,z,a,e,h))
        return T(x,y,z-.019,0,math.atan(e),-math.atan(a))@T(a=rot)
    def piece(i,j,cx,cy,maxr,kind,lots):
        C,w=cell(i,j)
        count=0
        for trial in range(6*lots):
            if count>=lots: break
            r=uniform(.56,1.02)*maxr
            h={'caps':1.42,'hands':.243,'wheels':.476,'hubs':1.98,'stones':.85,
               'coils':2.62,'rings':.558,'springs':1.162,'stems':1.232}[kind]
            if kind in ('hands','stems'): t=uniform(-1.31,1.45)
            else: t=uniform(-pi,pi)
            dx=R.gauss(cx,6.66); dy=R.gauss(cy,7.47)
            if abs(dx)+r>w*.5-1.63 or abs(dy)+r>21.916: continue
            if j and i in (0,3) and dy+r>11.44: continue
            if not j and i==2 and hypot(dx+3.1,dy-3.68)<r+14.83: continue
            A=put(C.translation.x+dx,C.translation.y+dy,r,h,t)
            if A is None: continue
            metal=choose(['tin','nickel','gold','black','brass'])
            if kind=='wheels':
                # Thin pinion wheels. A toothed outline, four openings and a centre hole
                colr=choose(['oldplating','spare','spare','rose','brushed'])
                gear(b,A,r,colr,int(3*r+3),choose([4,5,6]),h)
                if count%4==0: disc(b,A@T(z=.412),.537,1.77,'blue',9)
            elif kind=='caps':
                # countersunk cap heads, some have been fitted with no screw
                disc(b,A,r,h,choose(['blue','blue','tin','steel']),11,.249)
                rect(b,A@T(z=h-.007),1.775*r,.346,.028,'ink')
                if not count%3:
                    rect(b,A@T(0,.292,h-.01,.041),1.39*r,.126,.037,'argent')
            elif kind=='hands':
                hand(b,A@T(y=-r*.52),r*1.498,r*.373,metal,count%3)
            elif kind=='hubs':
                gear(b,A,r,metal,9,0,h)
                disc(b,A@T(z=h-.044),r*.387,1.627,choose(['steel','blue']),10,.126)
            elif kind=='stones':
                disc(b,A,r,.434,choose(['tin','gold','rose']),12,.083)
                turn(b,A@T(z=.426),[(.739*r,0),(.689*r,.248),(.445*r,.423)],choose(['ruby','ruby','garnet']),10)
                disc(b,A@T(z=.852),.249,.038,'ink',8,0)
            elif kind in ('coils','springs'):
                spring(b,A,r,uniform(1.41,2.67),choose(['black','steel','blue','nickel']),h,16)
            elif kind=='rings':
                ring(b,A,r,r*uniform(.132,.41),h,metal,14,0)
            elif kind=='stems':
                C1=A@T(0,0,.622,rx=pi/2)
                turn(b,C1,[(.316,-r),(.346,-.576*r),(.65,-.52*r),(.64,.44*r),
                           (1.16,.45*r),(1.16,.61*r),(.41,.66*r),(.385,r)],metal,8)
            count+=1
    piece(0,0,-9,6,2.25,'caps',10)
    piece(1,0,-9,-4,5.44,'wheels',10)
    piece(2,0,11.8,-13,2.317,'hubs',7)
    piece(3,0,-9,12,2.38,'stones',16)
    piece(4,0,9,6,5.62,'wheels',13)
    piece(0,1,6,4,6.13,'hands',9)
    piece(1,1,-7,6,6.67,'coils',14)
    piece(2,1,-7,4,3.616,'rings',13)
    piece(3,1,-8,4,6.827,'stems',8)
    piece(4,1,12,-4,4.37,'wheels',10)
    # Eight pieces canted on divider lips, coming over into the next job.
    for x,y,r,h,typ,t in [(-66,-13,5.48,.568,'ring',.137),(-83,1,7.74,.21,'hand',-.381),
                           (-23,9,6.49,1.922,'spring',.783),(-10,1,4.831,.564,'ring',.247),
                           (18,-1,5.66,.536,'wheel',.74),(43,1,11.89,1.446,'stem',-.632),
                           (57,18.13,8.394,1.239,'stem',-.167),(82,1,8.319,.47,'wheel',.414)]:
        C=put(x+.86,y-.338,r,h,t,24)
        if C is None: continue
        if typ=='wheel':
            gear(b,C,r,choose(['gold','brass']),int(r*3.3),5,h)
            disc(b,C@T(z=.34),.619,2.56,'blue',10)
        elif typ=='ring':
            ring(b,C,r,.818,h,'tin',25,.117)
        elif typ=='stem': stem(b,C,r*2,1.13,'steel')
        elif typ=='hand': hand(b,C@T(y=-r*.69),r*1.611,2.191,'blue',1)
        else: spring(b,C,r,3.01,'blue',h,19)
    b.end()


def stacked_cases():
    """Two cannibalised cases, with a small waterproof watch laid back-up across them."""
    b=Batch('Boites')
    for i,(x,y,z,a,r,m) in enumerate([(-376.64,-218.33,.481,-.56,14.36,'palladium'),
                                   (-378.3,-216.18,4.819,.452,13.76,'rose'),
                                   (-373.9,-211.74,9.434,-.84,12.154,'steel')]):
        A=T(x,y,z,a,.018 if i!=1 else .039,.025 if i!=2 else -.101)
        turn(b,A,[(r-.91,0),(r-.22,.662),(r,1.87),(r-.18,3.72),(r-1.05,4.483),
                  (r-1.872,4.49),(r-2.33,3.85),(r-2.34,1.198),(r-1.433,0)],m,49,True)
        ring(b,A@T(z=2.608),r,.289,.373,'tarnish',44,0)
        ring(b,A@T(z=4.466),r-1.117,.441,.223,'gold' if i==1 else 'tin',44,0)
        for s in (-1,1):
            for k in (-1,1):
                F=A@T(s*r*.657,k*(r-.238),1.281,-s*k*.237)
                rect(b,F,2.102,6.86,2.32,m,.396,.527,2)
                disc(b,F@T(s*1.019,k*2.075,1.062,ry=s*pi/2),.533,.1,'ink',9,0)
        if i!=1:
            disc(b,A@T(-9.34,-r-2.126,2.484,ry=pi/2),.708,r*1.393,'brass',11)
        if i<2:
            ring(b,A@T(z=1.412),r-2.174,.674,.61,'black',36,0)
        else:
            crown(b,A@T(-r+.36,0,2.161,ry=-pi/2),2.126,'nickel')
            turn(b,A@T(z=4.28),[(r-2.05,0),(r-1.276,.589),(r-1.97,1.226),(r-3.34,1.608)],'brushed',52)
            for k in range(6):
                rect(b,A@T(a=tau*k/6)@T(r-2.11,0,5.447,ry=.42),1.216,1.97,.123,'black',.043,.206,2)
            D=A@T(z=5.902,a=.61)
            ring(b,D,7.691,.142,.041,'black',40,0)
            ring(b,D,7.14,.141,.046,'tin',40,0)
            b.text(D@T(y=2.09),'ÉTANCHE',2.32,'ink')
            b.text(D@T(y=-1.871),'309 24',2.133,'ink')
            rect(b,D,9.3,.113,.051,'bronze')
            for k in range(6): chip(b,D@T(3.+sin(k)*2.6,-4.7+k*.397,.047,.473),3.71-k*.426,.14,'tin' if k%2 else 'tarnish')
    b.end()

def support(names):
    """Return the upper surface in mm, for draping the loose straps over each other."""
    from mathutils.bvhtree import BVHTree
    vs=[]; fs=[]
    for ob in col.objects:
        if ob.type!='MESH' or not any(ob.name.startswith(P+n) for n in names): continue
        M=Matrix.Translation((ob.location-origin)*1000)@ob.rotation_euler.to_matrix().to_4x4()
        offset=len(vs)
        vs.extend([M@(v.co*1000) for v in ob.data.vertices])
        fs.extend([tuple(offset+i for i in q.vertices) for q in ob.data.polygons])
    tree=BVHTree.FromPolygons(vs,fs)
    def Z(x,y):
        p=tree.ray_cast((x,y,79),(0,0,-1))[0]
        return p.z if p else 0.
    return Z

def castoffs():
    """Old band ends, supple webbing and a stiff split hide across the back of the pan."""
    R=random.Random(SEED+463)
    u=R.uniform
    for q,(x,y,X,Y,w,h,finish) in enumerate([
            (-357.42,-269.1,-308.66,-313.8,14.78,2.08,'seal'),
            (-351.26,-314.41,-292.07,-271.33,13.481,1.46,'web'),
            (-327.36,-276.41,-282.31,-300.09,12.64,2.146,'pine'),
            (-337.4,-324.07,-323.94,-266.43,15.82,2.38,'chamois')]):
        names=['Cuvette','Bracelet','Bons','Carre','Tourillons','Godets','Rebuts','Assortiments']
        Z=support(names)
        A=T(x,y,0,atan2(x-X,Y-y))
        b=Batch('Rebuts_'+str(q),A)
        L=hypot(X-x,Y-y)
        def centre(s): return (-1)**q*2.36*sin(pi*s/L)
        def half(s):
            F=.5*w*(1-.107*s/L)
            if q in (0,3) and s>L-6.5: F*=.192+.808*(L-s)/6.5
            return F
        n=math.ceil(L/1.119)
        raw=[]; tilts=[]
        for j in range(n+1):
            s=L*j/n
            line=[]
            for i in range(11):
                t=half(s)*(i*.198-.99)
                X0,Y0,_=A@Vector((centre(s)+t,s,0))
                line.append((t,Z(X0,Y0)))
            z,tilt=min((max(H-a*t for t,H in line),a) for a in [i*.067 for i in range(-5,6)])
            raw.append(z)
            tilts.append(tilt)
        def avg(v,j,d):
            return sum(v[max(0,min(n,j+i))] for i in range(-d,d+1))/(2*d+1)
        slope=[avg(tilts,j,7) for j in range(n+1)]
        # Minimum bending radius for the laminated hide, adjusted where it bridges a step.
        z=[raw[j]+abs(slope[j]-tilts[j])*half(L*j/n) for j in range(n+1)]
        z=[max(z[i]-.038*(j-i)**2 for i in range(n+1)) for j in range(n+1)]
        z=[.032+.76*z[j]+.24*avg(z,j,2) for j in range(n+1)]
        def point(s,t,e=0):
            j=max(0,min(n-.0001,n*s/L))
            f=j-int(j); j=int(j)
            def mix(v): return v[j]*(1-f)+v[j+1]*f
            return (centre(s)+t,s,mix(z)+mix(slope)*t+e)
        def row(j):
            s=L*j/n; W=half(s)
            return [point(s,t,e) for t,e in [(-W+.19,.041),(-W,.33),(-W,h-.29),
                    (-W+.31,h-.057),(0,h+.09),(W-.26,h-.057),(W,h-.31),(W,.317),(W-.23,.031)]]
        # Through crack in the black one. The last little flap is held on by loose thread.
        parts=[(0,n)] if q else [(0,n-14),(n-12,n)]
        for j0,j1 in parts:
            rows=[row(j) for j in range(j0,j1+1)]
            if not q:
                a=rows[-1] if not j0 else rows[0]
                for i,(v,t,e) in enumerate(a): a[i]=(v,t+.426*sin(v*1.18)+.516*sin(v*.74),e)
            stack(b,I,rows,finish,False,True)
            if not q:
                for j in range(17):
                    t=u(-5.43,5.43); s=L*(n-14)/n
                    path(b,I,[point(s-.58,t,1.38),point(s+1.27,t+.416,u(1.45,2.61)),
                              point(s+u(1.46,3.52),t-.367,u(.73,2.55))],u(.09,.212),'fibre',4)
            for side in [-1,1]:
                pts=[point(L*j/n,side*(half(L*j/n)-.46),h-.064) for j in range(j0,j1+1)]
                path(b,I,pts,.146,'fibre' if q!=1 else 'paper',4)
                for j in range(j0+1,j1-2,3):
                    if R.random()<.067: continue
                    s=L*j/n
                    pts=[point(s+t,side*(half(s+t)-1.19)+u(-.11,.09),e+h) for t,e in [(0,-.19),(.34,.088),(2.23,.096),(2.63,-.122)]]
                    path(b,I,pts,.171,'linen' if q!=2 else 'wash',4)
        if q==1:
            for side in [-1,1]:
                for k,m in [(1.929,'midnight'),(2.95,'crimson'),(3.37,'linen')]:
                    path(b,I,[point(L*j/n,side*k,h+.036) for j in range(n+1)],.371 if k<2.1 else .199,m,5)
            for j in range(23):
                v=u(-6.5,6.5)
                path(b,I,[point(L-.25,v,.66),point(L+.91,v+.199,1.15),point(L+u(1.47,4.51),v+u(-.65,.71),u(.1,1.256))],.123,R.choice(['linen','paper','web','midnight']),4)
        if q in [0,3]:
            for i in range(6 if q==3 else 5):
                s=L-8.92-i*7.081
                if q==0 and i==1: continue
                pts=[point(s+1.536*sin(k*tau/16),1.054*cos(k*tau/16)+.087*i,h+.138) for k in range(16)]
                path(b,I,pts,.136,'fibre',4,True)
                b.mesh(I,pts,[tuple(range(16))],'ink')
        if q==2:
            # Pair of flattened keepers, creased where the tang turned
            for s in [9.13,16.37]:
                rows=[]
                for k in range(4):
                    t=s+1.107*k
                    W=half(t)
                    rows.append([point(t,x,e) for x,e in [(-W-.73,.147),(-W-.62,h+.79),(-W+.11,h+1.071),(.1,h+1.43),
                                  (W+.11,h+.931),(W+.546,h+.5),(W+.53,.167)]])
                stack(b,I,rows,'pine',False,True)
                for x in [-1,1]:
                    path(b,I,[point(s+1.53,(half(s)-.938)*x,h+.992),point(s+1.89,(half(s)-2.76)*x,h+1.275)],.167,'linen',4)
            # Empty buckle sleeve, exposed spring bar and pressed edge
            path(b,I,[point(L-.04,t,1.163) for t in (-7.224,7.226)],.485,'tin',9)
            path(b,I,[point(L-1.297,t,1.521) for t in (-5.26,-.896)],1.669,'pine',10)
            path(b,I,[point(L-1.297,t,1.521) for t in (.833,5.26)],1.669,'pine',10)
            for t in (-5.7,5.7): path(b,I,[point(L-.089,t,1.23),point(L-.054,t*1.146,1.24)],.75,'tarnish',8)
        if q==3:
            for j in range(26):
                s=u(1.86,L-4.66); t=u(-6.,1.6); l=u(1,4.91)
                path(b,I,[point(s+u(-.39,.34),t+l*k/4,h+.114-.015*abs(t+l*k/4)) for k in range(5)],u(.063,.098),R.choice(['rust','linen','fibre']),3)
            # old keep loop collapsed where the tang rubbed through
            s=4.249
            W=half(s)
            rows=[]
            for i in range(6):
                t=s+i*.847
                rows.append([point(t,x,e) for x,e in [(-W-.38,.23),(-W-.53,h+.63),(-W+.29,h+1.04),(.1,h+1.48),
                                  (W-.07,h+.96),(W+.57,h+.521),(W+.521,.174)]])
            stack(b,I,rows,'chamois',False,True)
        b.end()

def day_cards():
    """Three handwritten chits poking out from under open work."""
    b=Batch('Atelier')
    for i,(x,y,r,w,d,c,txt) in enumerate([(-301,-214,-.426,37.52,15.84,'paper','Verre'),
                             (-292.31,-265.37,.374,36.57,14.42,'linen','23  fr.'),
                             (-174.6,-282.624,-.407,40.62,16.9,'bluepaper','Vérif.')]):
        A=T(x,y,.016,r)
        rect(b,A,w,d,.16,c,.05,.27)
        for side in [-1,1]:
            rect(b,A@T(x=side*(w*.5-1.93),z=.173),.18,d*.844,.016,'crimson')
        for j in range(2):
            rect(b,A@T(y=-d*.331+j*.617,z=.171),w*.962,.139 if j else .247,.018,'crimson')
        pencil(b,A@T(-.21*w if i==2 else .207*w,-d*.051,.196,-.04),txt,4.641)
        b.text(A@T(-.26*w if i==2 else .163*w,d*.284,.195),['164   /   8','12  XI','3 . 64'][i],2.58,'rust')
        for j in range(4):
            chip(b,A@T(-.393*w+j*.653,-5.77,.227,-.634),2.563,.516,'linen')
        # corners coming up from the mat
        s=-1 if i==2 else 1
        D=A@T(s*(w*.5-1.99),-d*.5+.28,.18)
        plate(b,D@T(rx=.352),[(-s*1.59,0),(s*1.707,0),(s*1.742,4.418)],.137,'linen')
    b.end()


def oxidation():
    """Cold silver sulphide in patches and warm spots where the gilt wears off."""
    surface('cuvette',(175,52,188),(.397,.209,.064),(.761,.533,.274),.014,2.23,1453,metal=.781,rough=.366)
    pigment('etch',(.053,.024,.014),.577,.176,81)
    pigment('bone',(.682,.572,.386),.438,0,91)
    pigment('gilt',(.816,.566,.234),.316,.718,86)
    pigment('radium',(.72,.627,.374),.562,0,216)
    pigment('rail',(.022,.034,.047),.512,.09,78)
    for m,c in [('argent',(.077,.067,.059)),('steel',(.097,.075,.05)),('palladium',(.085,.072,.049)),
                ('oldplating',(.134,.061,.021)),('rose',(.121,.046,.016)),('gold',(.246,.104,.02)),
                ('nickel',(.126,.091,.061)),('bronze',(.068,.027,.011)),('brass',(.118,.063,.018))]:
        mat=mats[m]; nt=mat.node_tree
        p=craft.principled(mat); base=p.inputs['Base Color']; rough=p.inputs['Roughness']
        # roll the metal out of the shadowed seam gradually, with a pitted boundary
        vec=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
        bloom=craft._noise(nt,81.8,5.2,coords=vec,rough=.641)
        bloom.inputs['Distortion'].default_value=.433
        f=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',bloom.outputs[0],.522),15.8,True)
        value=craft._math(nt,'MULTIPLY',f,.782 if m not in ('gold','brass') else .618)
        nt.links.new(craft._mix_color(nt,value,craft._source(nt,base),c),base)
        nt.links.new(craft._math(nt,'ADD',craft._source(nt,rough,'VALUE'),craft._math(nt,'MULTIPLY',value,.237),True),rough)
    for m in ['spare','brushed','gilt']:
        p=craft.principled(mats[m])
        p.inputs['Anisotropic'].default_value=.54

def engraved_lid(b,F,r):
    # A darkened inscription in a cartouche. One lip of each line catches the lamp.
    A=F@T(z=.077)
    for i,(s,y,size) in enumerate([('N° 26149',-6.14,3.24),('15 RUBIS',2.57,4.68),('ANCRE',-1.817,2.694)]):
        b.text(A@T(.008,y-.162),s,size,'gilt',.108)
        b.text(A@T(0,y,.012),s,size,'etch',.108)
    for side in [-1,1]:
        D=F@T(0,0,.057,a=pi if side<0 else 0)
        # pair of burnished laurel sprigs
        for k in range(2):
            for j in range(6):
                M=D@T(a=(1 if k else -1)*(.532+j*.198))@T(0,12.554,.0,(-.73 if k else .736)*(-1)**j)
                pts=[(0,-1.127),(.399,-.373),(.452,.42),(0,1.393),(-.526,.315),(-.396,-.378)]
                plate(b,M,pts,.038,'etch')
                plate(b,M@T(z=.039),[(0,-.991),(.37,.18),(0,1.02)],.027,'gold')
            path(b,D,[(*polar(12.413,pi/2+(.36+j*.078)*(1 if k else -1)),.019) for j in range(15)],.086,'bronze',4)
        for k in range(4):
            c=D@T(0,9.626,.026,k*pi/2)
            plate(b,c,[(-.513,0),(0,1.898),(.512,0)],.061,'etch')
            disc(b,D@T((k-1.5)*2.152,11.834,.08),.316,.091,'gilt',8,0)
        for y in [-4.05,6.142]:
            x=10.4 if y<0 else 9.4
            D=F@T(0,0,.057)
            plate(b,D,[(2.2*side,y),(x*side,y+.113),(x*side,y-.157)],.057,'etch')
            disc(b,D@T(side*1.614,y),.226,.047,'etch',8,0)
    for j in range(10):
        C=F@T(a=tau*j/10)@T(r*.828,0,.093)
        plate(b,C,[(0,-.95),(.328,.03),(0,.95),(-.318,0)],.036,'etch')

def band_segment(b,M,w,d,h,m):
    # Folded links have a cambered pressing, rolled lips and soft shoulders.
    A=M@T(ry=pi/2)
    profile=[(-.05,-.49),(.38,-.427),(.5,-.29),(.5,.29),(.433,.426),(.321,.471),
             (0,.516),(-.321,.471),(-.433,.426),(-.5,.29),(-.5,-.25),(-.393,-.409)]
    rows=[]
    for x,k in [(-w/2,.839),(-w/2+.232,1),(w/2-.232,1),(w/2,.839)]:
        rows.append([(-z*h*k,y*d*k,x) for y,z in profile])
    stack(b,A,rows,m,False,[False,True,False])

def glazing_scars():
    b=Batch('Rayures')
    R=random.Random(SEED+4594)
    # A group of long thinning cuts, with shorter glints off parallel ridges.
    def scuff(M,r,bulge=lambda f:0.,n=8):
        for j in range(n):
            D=M@T(a=R.choice([.48,.71,2.97,4.13])+R.uniform(-.312,.391))
            y=R.uniform(.41,.84)*r; x=R.uniform(-.18,.23)*r
            l=r*R.uniform(.118,.511)
            for s in [0,1]:
                vs=[]; fs=[]
                for i in range(5):
                    f=i*.25
                    X=x+(f-.5)*l; Y=y+.38*f*f+.096*s
                    w=(.021+.068*sin(f*pi))*(1. if not j%3 else .718)
                    z=bulge(hypot(X,Y)/r)+.018*s
                    vs.extend([(X,Y-w,z),(X,Y+w,z)])
                    if i: fs.append((2*i-2,2*i,2*i+1,2*i-1))
                b.mesh(D,vs,fs,'hairline' if s else 'pencil')
    def dome(f):
        t=f*(27-2.87)
        if t<7.56: return 1.332
        if t<17.55: return 1.332-.19*(t-7.56)/9.99
        return 1.142-.45*(t-17.55)/6.34
    scuff(on_mat(SILVER_CASE)@T(z=8.943),24.13,dome)
    scuff(DECO@T(z=8.764),10.25,n=6)
    for x,y,z,r in [(-172,-85,.92,20),(-234,-395,.945,16),(-266,-259,.12,15)]:
        scuff(T(x,y,z+1.356),r-1.76,n=7)
    scuff(T(-164.23,-151.55,3.186),9.709,n=5)
    # A scalloped shell break with radial cracks and chipped glazing
    A=T(-172,-85,2.352)
    for j in range(11):
        t=tau*j/11+.071
        p=R.uniform(.67,1.12)
        D=A@T(11.6,5.136,.015,t)
        plate(b,D,[(.36,.037),(p,.461),(1.64*p,-.14),(.804,-.321)],.067,'hairline' if j%3 else 'tin')
    for k in range(4):
        path(b,A,[(*polar(18.196,j*.029+1.53+.528*k),.021) for j in range(12-k)],.191,'hairline',5)
    b.end()


def tray_repairs():
    """The old splits run under the repair plates. Rough edge and a strip of grubby tape."""
    b=Batch('Fentes',BOX)
    R=random.Random(SEED+606)
    face=T(0,-55.788,10.57,rx=pi/2)
    for s in [-1,1]:
        A=face@T(86.137*s,.167,0)
        # Raw edge inside an open cut. An old ledge of glue below a lifted splinter
        crack=[(1.5*s,8.32),(.1,6.36),(.567*s,5.28),(-1.868*s,3.47),(-1.65*s,2.67),(-2.26*s,2.3)]
        plate(b,A,crack+[(-1.244*s,2.886),(-1.423*s,3.486),(1.271*s,5.291),(.836*s,6.383),(3.27*s,8.226)],.032,'ink')
        plate(b,A@T(z=.347),[(2.18*s,8.31),(.843*s,6.364),(1.782*s,8.152)],.183,'honey')
        for k in range(3):
            D=A@T(1.54*s-k*.362,4.36+k*.766,.018,.378*s)
            chip(b,D,6.38-1.347*k,.246,'edge' if k!=1 else 'ink')
        C=T(s*87.76,-53.24,19.143)
        plate(b,C,[(-.179,-2.279),(-2.778,.497),(-8.71,-1.27),(-2.92,.997),(-1.773,.701),
                   (1.388,1.672),(.172,.246),(1.537,-2.257)],.021,'ink')
        plate(b,C@T(z=.029,ry=s*.119),[(-.12,-1.853),(-1.06,.66),(1.473,1.62),(.48,.077)],.176,'honey')
        for k in range(3):
            D=face@T(s*(92.343+2.741*k),-4.39,.523,.367)
            chip(b,D,1.911,.349,'tarnish')
        for p in (-1,1):
            for q in (-1,1):
                D=face@T(s*97.54+p*5.92,q*5.04,.923,.97*(s+q)+.542)
                rect(b,D,.844,.191,.033,'ink')
    # A discoloured strip wrapped over the front edge, broken corner and scribbled lot
    A=face@T(42.199,0,.026,-.076)
    plate(b,A,[(-10,8.043),(-9.23,-2.488),(-7.51,-3.672),(-6.691,-3.207),(-5.86,-4.294),
               (-2.425,-3.52),(-.31,-5.01),(2.19,-3.494),(5.86,-3.841),(7.62,-2.884),(7.76,7.918)],.182,'oldgum')
    for i in range(11):
        D=A@T(R.uniform(-8.6,6.2),R.uniform(-3.55,5.07),.182,R.uniform(-.8,.8))
        chip(b,D,R.uniform(.517,2.66),R.uniform(.1,.742),'honey' if i%2 else 'pencil')
    b.text(A@T(-.45,1.722,.214,.142),'27 b',5.28,'ink',.279)
    rect(b,A@T(-.45,1.46,.247,.383),14.24,.392,.032,'crimson')
    plate(b,T(42.81,-53.513,19.143,-.017),[(-9.12,-2.016),(-9.61,1.67),
                    (-7.34,2.081),(7.784,2.13),(7.71,-2.147)],.126,'oldgum')
    # yellow shellac smears, powder lodged in the angle of each divider
    for i in range(5):
        A,w=cell(i,0)
        for side in (-1,1):
            for k in range(9):
                C=A@T(side*(w*.5-R.uniform(1.76,4.871)),R.uniform(-18.66,21.661),.012,R.uniform(0,pi))
                chip(b,C,R.uniform(.34,2.36),R.uniform(.147,.961),R.choice(['edge','rust','black','spare']))
    for k in range(66):
        x=R.choice([-64.13,14.416,52.632,91.611,-98.92])
        D=T(x+R.uniform(-6.7,7.2),-55.116+R.uniform(-.07,.71),19.124,R.uniform(-.193,.29))
        chip(b,D,R.uniform(.627,6.094),R.uniform(.197,.749),R.choice(['honey','honey','walnut','ink','oldgum']))
    # Surface cracks extending down the divider. Empty nail holes and oxidation.
    for x,y in [(-66,-48),(18,37),(57,-22),(-23,7)]:
        C=T(x,y,14.619,pi/2)
        plate(b,C,[(-2,.921),(3,.28),(6,-.44),(.46,-.23),(-1.785,.165),(-3.87,-.37)],.051,'walnut')
        D=C@T(x=1.382,z=.049)
        disc(b,D,.773,.102,'tarnish',12)
        disc(b,D@T(z=.104),.423,.057,'ink',10)
    b.end()

def buffed_edges():
    R=random.Random(SEED+2111)
    b=Batch('Accrocs',FOLD)
    A=T(4.53,-56.83,6.66,.158,-.122)
    # Raised press mark on the slider, cut through the plated steel
    for s in [-1,1]:
        path(b,A,[(3.531*s,-8.87,4.058),(4.476*s,-10.131,4.058),
                  (4.46*s,-11.622,4.063),(3.642*s,-12.486,4.06),(.027,-12.487,4.061)],.151,'tin',5)
        path(b,A,[(3.173*s,-8.79,4.069),(4.16*s,-10.019,4.069),
                  (4.12*s,-11.556,4.068),(3.541*s,-12.178,4.067),(.029,-12.18,4.071)],.096,'black',4)
    for i in range(5):
        rect(b,A@T(0,-9.2-.413*i,4.089),3.93-.322*i,.194,.089,'steel',.04)
    for _ in range(38):
        C=A@T(R.uniform(-5.1,5.11),R.uniform(-11.9,4.27),4.052,R.uniform(-2.21,-.761))
        chip(b,C,R.uniform(.219,2.94),R.uniform(.063,.188),R.choice(['black','tin','brushed','tarnish']))
    b.end()

    # Stamped sealing wax, escaped drops and frayed packet corners
    b=Batch('Cire')
    for x,y,w,d,a,i in [(-363,-272,47,24,-.137,1),(-187.6,-239.5,36,24,.073,3)]:
        A=T(x,y,.023,a)
        M=A@T(.249*w,.17*d,2.129,-.492)
        b.text(M@T(z=.013),'B' if i==1 else 'R',3.78,'rust',.1)
        for j in range(9):
            D=M@T(a=R.uniform(-1.877,.37))@T(R.uniform(2.46,4.09),0,-.447)
            disc(b,D,R.uniform(.246,.813),R.uniform(.216,.531),'crimson' if j%2 else 'red',9)
        for j in range(7):
            C=A@T(.316*w-1.073*j,d*.393,1.67,R.uniform(-.42,.433))
            chip(b,C,1.846,.357,'wax')
    # Scraped crescents where the screwdriver slipped.
    for j,(x,y) in enumerate([(-199,-321),(-189,-329),(-191,-325),(-200,-314),(-194,-317),(-184,-319),(-195,-314)]):
        r=1.581 if j%2 else 1.364
        M=T(x,y,.045+.505*r,.72*j)
        if j in (0,2,4,5,6):
            plate(b,M,[(-1.22,.166),(-.629,.706),(-.36,.661),(-.323,.05)],.079,'ink')
            chip(b,M@T(-.986,.547,.091,-.61),1.089,.292,'tin')
    b.end()

def spalled_glass():
    """Splinters beside the loose, badly cracked glass; the lost blued hand is bent."""
    b=Batch('Eclats')
    R=random.Random(SEED+5221)
    for i in range(8):
        a=R.uniform(-1.44,-.48); d=R.uniform(21.3,26.68)
        A=T(-172,-85,.039,a)@T(d,0,.0,R.uniform(0,pi))
        pts=[(-.76,-.453),(2.341,.25),(.013,.937),(-1.18,.003)]
        if i%2: pts=[(x*.416,y*.574) for x,y in pts[:-1]]
        plate(b,A,pts,.481,'tube')
        path(b,A,[(x,y,.473) for x,y in pts[:3]],.098,'hairline',4)
    # Residual oil on the mat, where a cylindrical vial sat undisturbed
    for x,y,r,t in [(-278.45,-143.416,10.163,.627),(-160,-113.726,6.937,2.948),(-181.161,-307.979,7.763,.573),(-312.691,-224.36,6.075,1.714)]:
        for k in range(3):
            M=T(x,y,.033,t+k*1.75)
            sector(b,M,r+.31,r-R.uniform(.076,.44),.0,R.uniform(.7,1.767),.017,'oil',19)
            for j in range(5):
                D=M@T(a=R.uniform(.01,.9))@T(r+R.uniform(-.97,.67),0,.01,pi/2)
                chip(b,D,R.uniform(.46,1.662),R.uniform(.136,.561),'oil')
    b.end()


def ticking_red_hand(h,r,white):
    # White watch has a centre dead-seconds hand in red lacquer with a pierced counterpoise.
    # The black dial wears a contrasting bone-white lozenge with a red tip.
    hand(h,I,r*.933,r*(.047 if white else .058),'red' if white else 'ivory',2)
    ring(h,T(0,-.168*r,.147),.062*r,.021*r,.068,'crimson' if white else 'gold',18,0)
    D=T(z=.144)
    if not white:
        plate(h,D,[(-.286,r*.581),(-.773,r*.773),(0,r*.948),(.732,r*.77),(.211,r*.583)],.049,'red')
    else:
        plate(h,D,[(-.574,r*.776),(0,r*.963),(.586,r*.776)],.047,'crimson')

def tray_flight():
    """A tally pinned to the front of the box. The free paper lifts, then drops."""
    A=BOX@T(-31.34,-56.639,14.387,-.093)
    b=Batch('Bordereau',A)
    # Bent down around the lip on a slight diagonal
    profile=[(.021,1.3),(-.041,.151),(-.33,-.881),(-.866,-2.47),(-1.691,-3.923),
             (-2.637,-5.47),(-4.401,-7.072),(-5.972,-8.332),(-8.16,-9.384),(-12.231,-10.633),
             (-15.64,-11.337),(-18.567,-11.628),(-21.516,-11.73)]
    def P1(x,i,dz):
        y,z=profile[i]; f=i/12
        return (x+.488*sin(f*pi),y+.273*cos(x*2.04)*f**5-dz*(1-f),z+(.314*cos(x*.531)-.102*x)*f*f+dz*f)
    def row(k):
        return [P1(x,k,0) for x in [-7.27,-3,0,3.813,7.33]]+[P1(x,k,.149) for x in [7.33,3.813,0,-3,-7.27]]
    stack(b,I,[row(i) for i in range(len(profile))],'lilac')
    for i in [4,6,9,11]:
        path(b,I,[P1(x,i,.243) for x in [-6.5,-3,0,3.8,6.53]],.096,'crimson',4)
    for x in [-5.41,4.844]:
        path(b,I,[P1(x,i,.217) for i in range(3,12)],.083,'pencil',4)
    for i in range(5):
        x=i*1.611-4.017
        path(b,I,[P1(x,8,.274),P1(x+1.101,7,.257)],.167,'script',5)
    path(b,I,[P1(-5.263,7,.291),P1(3.327,8,.262)],.153,'crimson',5)
    o=b.end()
    o.shape_key_add(name=P+'fiche')
    key=o.shape_key_add(name=P+'pli')
    key.id_data.name=P+'bordereau'
    for i,(x,y,z) in enumerate(b.v):
        f=max(0,min(1.,(-y-1.)/20.))
        key.data[i].co+=.001*Vector((.476*f*f, -1.968*f*f+1.453*f**4, (6.132+x*.243)*f*f))
    for f in range(-7,131,2):
        key.value=.196+.098*sin(f*.198+.336)+.061*sin(.47*f)+.573*math.exp(-((f-65)/9.5)**2)*(.89+.18*cos(f*.744))
        key.keyframe_insert('value',frame=f)
    key.id_data.animation_data.action.name=P+'coup_air'
    b=Batch('Punaise',A)
    C=T(0,-.237,.152,rx=pi/2)
    disc(b,C@T(z=-1.296),.336,1.429,'black',10)
    disc(b,C,1.094,.239,'tarnish',16,.06)
    disc(b,C@T(z=.22),.876,.431,'tin',14,.09)
    b.end()

def time_detail(b,Z,r,v):
    # Arched burnished sectors and a pair of heat-coloured wedges at each dial edge.
    steel=v==1
    for j in range(12):
        D=Z@T(a=-tau*j/12)
        M=D@T(0,r*.976,.4)
        if v!=2:
            plate(b,M,[(-.623,-.211),(0,.311),(.623,-.211)],.109,'radium' if steel else 'ivory')
        for k in [-1,1]:
            a=pi/2+.153*k
            sector(b,D@T(z=.403),r*.989,r*.976,a-.065,a+.065,.096,
                   'brass' if j%4!=0 else 'rose',4)
    if v==0:
        for j in range(24):
            a=tau*(j+.133)/24
            M=Z@T(*polar(r*1.02,a),.027,a)
            rect(b,M,1.392,.549,.412,'gold' if j%3 else 'oldplating',.096)
        ring(b,Z@T(z=.074),r*1.047,.528,.37,'oldplating',68,.134)
    elif v==2:
        for j in range(60):
            if j%5==0 or 13<=j<=17: continue
            M=Z@T(a=-tau*j/60)@T(0,r-.812,.428)
            rect(b,M,.157,.581,.035,'ink')
    else:
        sector(b,Z@T(z=.395),r*.734,r*.701,-.267,.447,.114,'oldplating',12)



def hand_oiler():
    """A fine oiler abandoned beside the folded bracelet. The wire just clears the mat."""
    A=T(-140.14,-282.14,3.367,.125,-pi/2-.02963)
    b=Batch('Pique_huile',A)
    R=random.Random(SEED+518)
    # Worn yellowed handle with rolled ends and coloured grades on the butt
    turn(b,I,[(1.34,.01),(2.34,.18),(2.93,.861),(3.2,2.573),(3.2,3.785),(3.094,4.52),
              (2.887,7.18),(2.542,18.643),(2.063,29.212),(1.861,36.83),(1.54,40.4)],'celluloid',32)
    for z,r,h,m in [(4.11,3.216,.564,'brass'),(4.71,3.141,.419,'black'),
                 (5.59,3.074,1.815,'crimson'),(7.64,2.937,.331,'red'),(8.568,2.918,.519,'brass'),
                 (29.12,2.137,.422,'bronze'),(31.573,2.097,.591,'tin'),(32.277,2.078,1.876,'blue')]:
        ring(b,T(z=z),r,.389,h,m,27,.079)
    # Silver ferrule with two rows of diagonally cut knurling and brass collet
    turn(b,T(z=35.933),[(1.99,0),(2.167,.326),(2.166,.771),(1.931,.951),(1.992,5.247),(1.837,6.245),
             (1.733,6.41),(1.717,9.54),(1.011,10.79),(.594,11.17)],'brushed',28)
    for i in range(22):
        for s in (-1,1):
            pts=[(*polar(1.998,tau*i/22+s*(j-1)*.296),37.243+j*1.239) for j in range(4)]
            path(b,I,pts,.089,'tin' if s==1 else 'black',4)
    ring(b,T(z=41.06),2.123,.359,.488,'brass',22)
    for z in [42.61,43.188,44.108]:
        ring(b,T(z=z),1.786,.263,.214,'black' if z<44 else 'blue',21,0)
    turn(b,T(z=46.74),[(.628,0),(.681,1.951),(.432,4.312),(.277,6.638),
                         (.173,14.087),(.318,15.216),(.117,15.951)],'steel',14)
    turn(b,T(z=61.704),[(.273,0),(.442,.357),(.377,.706),(.087,1.053)],'wax',12)
    # pencil sizing, stains clinging in cap grooves
    for j in range(14):
        t=R.uniform(-2.89,-.224)
        z=R.uniform(9.17,26.904)
        r=(2.884-(z-7.18)*.031) if z<18.643 else 2.544-(z-18.643)*.0453
        D=T(a=t)@T(r+.018,0,z,.04,ry=pi/2-.038)
        chip(b,D,R.uniform(.711,3.14),R.uniform(.118,.409),R.choice(['edge','paper','pencil','bone']))
    b.text(T(.355,-2.562,18.513,-1.433,ry=pi/2-.04),'N° 2',2.249,'ink',.11)
    b.end()

def fraying():
    """Split stitches and lifted fibres where the buckle wore out one hole."""
    R=random.Random(SEED+316)
    b=Batch('Fils')
    # A snagged thread droops over the edge of the raised calf strap.
    for s in [-1,1]:
        M=LEATHER['calf'][0]
        # coordinates on the side of the arched band
        if s==1:
            pts=[(7.3,65.19,13.787),(8.97,65.87,13.872),(10.844,67.04,11.623),
                 (11.26,69.34,7.103),(11.38,71.469,4.27),(10.687,73.806,7.761),
                 (10.22,74.61,11.82),(9.377,75.14,15.77),(7.831,76.3,16.32)]
        else:
            pts=[(-3.17,83.37,15.118),(-5.276,84.79,14.19),(-6.477,85.69,9.792),
                 (-7.532,87.511,5.77),(-7.05,89.66,3.72),(-6.34,93.73,4.524)]
        path(b,M,list(cardinal(pts,4)),.201,'fibre',5)
        for k in range(7):
            p=Vector(pts[-1 if s<0 else 3])
            path(b,M,[p,p+Vector((R.uniform(-.475,.533),.91,-.64)),
                      p+Vector((R.uniform(-1.261,.693),R.uniform(1.32,4.41),R.uniform(-2.4,.27)))],.089,'linen' if k%3==0 else 'fibre',4)
    # Old narrow thread, brass buckle pin, a couple of lost offcut corners
    M=T(-239.53,-359.42,.223,.269)
    path(b,M,list(cardinal([(-5.18,.043,.161),(-6.42,1.044,.128),(-7.41,3.37,.024),
                         (-5.111,4.386,.072),(-2.78,2.443,.163),(.731,.083,.04),
                         (3.83,.644,.095),(6.61,1.418,.113),(8.14,.34,.117)],4)),.148,'fibre',5)
    for j in range(6):
        M=T(-187.91+R.uniform(-4,6),-373.47+R.uniform(-7,7),.047,R.uniform(-pi,pi))
        plate(b,M,[(-.786,-.32),(.553,-.491),(1.682,.006),(-.08,.536)],.263,'fibre' if j%2 else 'cocoa')
    b.end()


def lint():
    # Short fibre shadows around the most worked areas of baize.
    b=Batch('Bourre')
    R=random.Random(SEED+1964)
    for j,(x,y,sx,sy) in enumerate([(-238,-136,12,5),(-209,-233,8,6),(-178,-305,4,12),
                                    (-267,-233,11,3),(-282,-225,11,6),(-143,-250,3,7),
                                    (-242,-339,9,6),(-156,-113,10,4),(-188,-351,6,12)]):
        for i in range(12):
            C=T(x+R.uniform(-sx,sx),y+R.uniform(-sy,sy),.032,R.uniform(-pi,pi))
            chip(b,C,R.uniform(.329,1.933),R.uniform(.083,.563),R.choice(['spare','edge','ink','honey','fibre']))
        for i in range(3):
            C=T(x+R.uniform(-sx,sx),y+R.uniform(-sy,sy),.174,R.uniform(-pi,pi))
            r=R.uniform(.371,1.181)
            pts=[(r*(.513*k),r*(cos(.784*k)+.067*k),.119+.134*sin(k*.691)) for k in range(R.randrange(4,10))]
            path(b,C,pts,.094,R.choice(['fibre','blue','brass','cocoa','linen']),4)
    b.end()

def build():
    global col,origin
    _,x1,_,y1=base.PARTS_XY
    origin=Vector((x1+.135,y1-.005,base.TOP))
    U.seed(SEED)
    col=bpy.data.collections.new('PARTS')
    bpy.context.scene.collection.children.link(col)
    materials(); finish_surfaces()
    pigment('marine',(.019,.059,.099),.337,.11,177)
    pigment('garnet',(.164,.006,.044),.127,.06)
    surface('web',(375,1208,287),(.089,.094,.103),(.388,.41,.412),.09,3.67,3126,rough=.816)
    surface('pine',(189,117,85),(.007,.016,.016),(.062,.127,.081),.142,3.68,1126,rough=.461)
    surface('chamois',(193,372,187),(.175,.067,.021),(.592,.34,.116),.117,3.17,1571,rough=.58)
    pigment('bluepaper',(.322,.444,.51),.611,0,178)
    pigment('brushed',(.417,.433,.447),.36,.878,126)
    pigment('spare',(.483,.299,.096),.428,.851,158)
    oxidation()
    surface("celluloid",(118,278,26),(.327,.173,.054),(.716,.628,.436),.027,2.686,941,rough=.417)
    surface("oldgum",(118,267,96),(.189,.088,.026),(.484,.31,.132),.073,3.044,1313,rough=.524)
    fob(); awaiting_service()
    U.seed(SEED)
    boxtray(); pan()
    pocket(*OPEN_CASE)
    pocket(*SILVER_CASE)
    wrist(*TRENCH,17.2,1)
    wrist(*AUTOMATIC,15.33,2)
    tank(*RECTANGULAR)
    for kind in LEATHER:
        strap(kind)
    chain(); goods(); bracelet(); glassware()
    sorted_parts(); spillage(); spring_test()
    overflow(); tray_job(); pan_wear()
    luggage(); near_job()
    repaired_rim(); bench_scars(); winding_spares()
    overflow_stock()
    stacked_cases(); castoffs(); day_cards(); glazing_scars()
    tray_repairs(); buffed_edges(); spalled_glass(); tray_flight()
    hand_oiler(); fraying(); lint()
