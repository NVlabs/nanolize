"""North Spur 17. External service and winter maintenance kit.
All distances are metres. Geometry is batched by subassembly, in a local frame
for parts which may be moved as a unit. Local -Y is the face of a panel.

For another pass, start at build() at the bottom. piece() opens a named
mesh batch. Inside it, local() transforms geometry and captions together.
Independent detail passes can use sub_seed() to leave the earlier wear
patterns and the ribbon exactly as they were. All motion is baked at build.
The two strips share materials, never geometry spanning the window.
"""
import bpy, base, craft, random
from math import pi,tau,cos,sin,exp,sqrt,atan2
from mathutils import Vector as V, Matrix, Euler
from contextlib import contextmanager

# Art direction, survey offsets, and repeat counts.
SEED=171208
BOWL_SEED=SEED+38
RIBBON_SEED=SEED+39
COIL_SEED=SEED+55
RETURNS_SEED=SEED+109
BRINE_SEED=SEED+121
WEATHER_STEP=131
GLOVE_SEED=SEED+181
SCRAPES_SEED=SEED+222
FEEDERS_SEED=SEED+350
SLEEVES_SEED=SEED+447
GRIT_SEED=SEED+494
BYPASS_SEED=SEED+552
TIES_SEED=SEED+627
GLASS_SEED=SEED+823
LABELS_SEED=SEED+2179
PATCH_SEED=SEED+5521
CAP_SEED=SEED+26

SHOVEL_ORIGIN=V(base.SHOVEL)-V((0,base.FRONT,.012))
SHOVEL_TILT=(-.284,-.055,-.058)
PAIL=(base.SHOVEL[0]-.485,-.875,base.GROUND)
BLADE_COLUMNS=84
BLADE_ROWS=26
SNOW_GRID=138
SCOOP_SCORES=153
SCRAPER_GOUGES=86
SHOVEL_BOLT_PAIRS=3
PAIL_GRIT=132
COARSE_SPILL=105
FINE_SPILL=222
OFFCUTS=3
BRUSH_TUFT_ROWS=13
SLEEVE_COUNT=3
METER_DIVISIONS=40
DIN_COVERS=(5,4)
CABINET_ICICLES=(5,3,4,2)
PANEL_BEADS=49
PANEL_RUNS=14
RIBBON_SECTIONS=28
RIBBON_LENGTH=.279
HOOD_ICICLE_X=(-.392,-.365,-.301,-.153,.102,.133,.338)
TAPED_RUNS={0,1,2,4,5}
CONTROL_LEFT=(.247,.317,.384,.455,.528)
CONTROL_RIGHT=(.229,.286,.341,.399,.458)
CONTROL_RADII=(.012,.009,.011,.014,.009)
CONTROL_JACKETS=('tar','sage','cord','smoke','tar')
RUNS=base.FEED_COUNT
REPLACED_BOOTS={1,4,6}
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
L0,L1=base.FEED_L
R0,R1=base.FEED_R
EX,EY,EZ=base.ENTRY
# x,z,width,height,front depth,lean,enamel
CASES=[(L0+.68,1.688,.702,.92,.252,-.009,'lichen'),
       (L1-.289,1.992,.418,.552,.190,.033,'chalk'),
       (R0+.343,1.294,.491,.59,.177,-.027,'mist'),
       (R1-.309,1.221,.405,.459,.213,.007,'drab')]
R=random.Random(SEED)
u=R.uniform
M={}

# -------- Materials

def finish_material(key,rgb,metal=0,rough=.45,scale=0,dirt=0,relief=.0006):
    m=bpy.data.materials.new('FEED_'+key)
    M[key]=m
    p=craft.principled(m)
    p.inputs['Base Color'].default_value=(*rgb,1)
    p.inputs['Metallic'].default_value=metal
    p.inputs['Roughness'].default_value=rough
    if scale:
        craft.vary(m,hue=.009,value=.33,rough=.33,scale=scale,seed=len(M))
        nt=m.node_tree
        fine=[n for n in nt.nodes if n.type=='TEX_NOISE'][-1]
        b=nt.nodes.new('ShaderNodeBump')
        b.inputs['Distance'].default_value=relief
        b.inputs['Strength'].default_value=.42
        nt.links.new(fine.outputs[0],b.inputs['Height'])
        nt.links.new(b.outputs['Normal'],p.inputs['Normal'])
    if dirt: craft.grime(m,amount=dirt,height=.64,seed=len(M))
    return p

def palette():
    finish_material('lichen',(.21,.245,.206),.28,.34,11,.98)
    finish_material('chalk',(.56,.504,.39),.16,.35,12,.68)
    finish_material('mist',(.31,.376,.397),.23,.29,16,.97)
    finish_material('drab',(.14,.176,.15),.36,.32,10,.84)
    finish_material('zinc',(.385,.427,.459),.76,.31,25,.58)
    finish_material('pewter',(.18,.196,.182),.64,.4,17,.82)
    finish_material('tin',(.57,.59,.613),.81,.22,11)
    finish_material('oxide',(.104,.027,.012),.21,.6,26,.5,.001)
    finish_material('tannin',(.26,.116,.049),.23,.53,19,.62,.001)
    finish_material('gum',(.383,.318,.191),0,.64,24,.53)
    finish_material('rust',(.222,.061,.018),.23,.72,26,.57,.002)
    finish_material('copper',(.42,.179,.067),.67,.28,8,.42)
    finish_material('tar',(.023,.025,.029),.08,.32,7,.44)
    finish_material('cord',(.051,.062,.064),.17,.318,12,.42)
    finish_material('smoke',(.086,.076,.069),.08,.43,12)
    finish_material('oil',(.062,.043,.022),.29,.19,22)
    finish_material('ink',(.014,.016,.018),0,.56)
    finish_material('paper',(.79,.726,.562),0,.54,19)
    finish_material('amber',(.945,.484,.035),.09,.39,12)
    finish_material('red',(.549,.041,.018),.1,.32,15,.45)
    finish_material('sage',(.059,.237,.145),.17,.36,21)
    finish_material('blue',(.013,.114,.566),.01,.307,16,.56)
    finish_material('azure',(.056,.255,.664),.06,.42,23)
    finish_material('hide',(.512,.237,.068),0,.58,24,.47,.001)
    finish_material('knit',(.31,.054,.026),0,.82,33,.53,.002)
    finish_material('ash',(.484,.27,.117),0,.42,11,.55)
    finish_material('snow',base.SNOW_RGB,0,.76,29,0,.0022)
    finish_material('slush',base.CRUST_RGB,0,.32,34,0,.0027)
    p=finish_material('rime',(.443,.623,.699),.04,.154,13)
    p.inputs['IOR'].default_value=base.ICE_IOR
    p.inputs['Transmission Weight'].default_value=.51
    p=finish_material('EMIT_live',(.12,.791,.23),.09,.18)
    p.inputs['Emission Color'].default_value=(.11,.92,.24,1)
    p.inputs['Emission Strength'].default_value=1.5
    M['EMIT_live'].cycles.emission_sampling='NONE'
    s=p.inputs['Emission Strength']
    for f,k in base.POWER_KEYS:
        s.default_value=min(1.5,1.5*k)
        s.keyframe_insert(data_path='default_value',frame=f)
    M['EMIT_live'].node_tree.animation_data.action.name='FEED_Isolator_pulse'

# ---------- Surface history. No ray-query, image texture, or render-time code.
class Layers:
    """Small node vocabulary for masks in metre coordinates."""
    def __init__(self,m):
        self.nt=m.node_tree
        self.bs=craft.principled(m).inputs
        self.pos=self.nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    def set(self,s,v):
        if isinstance(v,(tuple,list)) and len(v)==3 and s.type=='RGBA': s.default_value=(*v,1)
        elif isinstance(v,(tuple,list,int,float)): s.default_value=v
        else: self.nt.links.new(v,s)
    def read(self,k):
        sock=self.bs[k]
        if sock.is_linked: return sock.links[0].from_socket
        if sock.type=='RGBA': return tuple(sock.default_value)
        return sock.default_value
    def op(self,tag,*args,cl=False):
        n=self.nt.nodes.new('ShaderNodeMath')
        n.operation=tag
        n.use_clamp=cl
        for i,v in enumerate(args): self.set(n.inputs[i],v)
        return n.outputs[0]
    def vec(self,tag,a,b):
        n=self.nt.nodes.new('ShaderNodeVectorMath')
        n.operation=tag
        self.set(n.inputs[0],a); self.set(n.inputs[1],b)
        return n.outputs[1 if tag=='DOT_PRODUCT' else 0]
    def noise(self,scale,detail=3,coord=None):
        if coord is None: coord=self.pos
        if isinstance(scale,tuple):
            coord=self.vec('MULTIPLY',coord,scale)
            scale=1
        return craft._noise(self.nt,scale,detail,coords=coord).outputs['Fac']
    def window(self,s,lo,hi):
        return self.op('MULTIPLY_ADD',s,1/(hi-lo),-lo/(hi-lo),cl=True)
    def tint(self,k,mask,color):
        sock=self.bs[k]
        old=self.read(k)
        self.set(sock,craft._mix_color(self.nt,mask,old,color))
    def polish(self,mask,rough):
        old=self.read('Roughness')
        self.set(self.bs['Roughness'],self.op('ADD',old,self.op('MULTIPLY',mask,self.op('SUBTRACT',rough,old))))
    def relief(self,height,mm,strength):
        b=self.nt.nodes.new('ShaderNodeBump')
        b.inputs['Strength'].default_value=strength
        b.inputs['Distance'].default_value=mm*.001
        self.set(b.inputs['Height'],height)
        if self.bs['Normal'].is_linked: self.set(b.inputs['Normal'],self.read('Normal'))
        self.set(self.bs['Normal'],b.outputs[0])

def chipped_enamel(i):
    x,z,w,h,d,a,m=CASES[i]
    name='enamel_'+str(i)
    skin=M[m].copy()
    skin.name='FEED_'+name
    M[name]=skin
    S=Layers(skin)
    point=S.vec('SUBTRACT',S.pos,(x,-d,z))
    def edge(axis,dist):
        p=S.op('ABSOLUTE',S.vec('DOT_PRODUCT',point,axis))
        return S.op('SUBTRACT',p,dist)
    # Wear follows folded edges with a second band of blooming red primer.
    limit=S.op('MAXIMUM',edge((cos(a),0,-sin(a)),w/2),edge((sin(a),0,cos(a)),h/2))
    peel=S.noise(24,4)
    pit=S.noise(161,2)
    attack=S.op('ADD',limit,S.op('MULTIPLY_ADD',peel,.061,-.032))
    attack=S.op('ADD',attack,S.op('MULTIPLY_ADD',pit,.027,-.013))
    rust=S.window(attack,-.006,.001)
    shine=S.window(attack,.005,.009)
    # Rain tracks have narrow glossy cores, stained margins.
    streak=S.noise((43,39,2.3),5)
    dirt=S.window(streak,.513,.779)
    S.tint('Base Color',S.op('MULTIPLY',dirt,.58),(.088,.059,.036))
    S.polish(S.window(streak,.54,.643),.164)
    S.tint('Base Color',rust,craft._mix_color(S.nt,S.window(pit,.32,.67),(.063,.022,.011),(.306,.104,.038)))
    S.polish(rust,.68)
    S.tint('Base Color',shine,(.339,.362,.361))
    S.set(S.bs['Metallic'],S.op('MULTIPLY_ADD',shine,.68,.22))
    S.polish(shine,.29)
    S.relief(S.op('SUBTRACT',peel,rust),.61,.55)

def metal_flakes():
    for m,k,r in [('zinc',116,.72),('pewter',178,.49),('tin',218,.35)]:
        S=Layers(M[m])
        grains=S.nt.nodes.new('ShaderNodeTexVoronoi')
        grains.voronoi_dimensions='3D'
        grains.inputs['Scale'].default_value=k
        S.set(grains.inputs[0],S.pos)
        # Individual spangles in the dipped zinc.
        color=S.window(grains.outputs['Color'],.18,.798)
        S.tint('Base Color',S.op('MULTIPLY',color,r),(.123,.156,.161))
        S.polish(color,.456)
        S.relief(color,.095,.17)
    S=Layers(M['ash'])
    grain=S.noise((138,123,1.46),4)
    S.tint('Base Color',S.window(grain,.41,.79),(.171,.069,.021))
    S.polish(S.window(grain,.28,.57),.253)
    S.relief(grain,.52,.3)
    for key in ['tar','blue','red','sage','cord','amber']:
        S=Layers(M[key])
        haze=S.noise(39,4)
        S.tint('Base Color',S.op('MULTIPLY',S.window(haze,.572,.767),.23),(.3,.31,.303))
        S.polish(S.window(haze,.31,.518),.465 if key!='blue' else .33)
    S=Layers(M['hide'])
    leather=S.noise(44,5)
    S.tint('Base Color',S.window(leather,.419,.69),(.105,.041,.016))
    S.polish(S.window(leather,.429,.611),.3)
    S.relief(leather,1.4,.52)
    for key in ['paper','ink']:
        S=Layers(M[key])
        wipe=S.noise((43,46,17),4)
        S.tint('Base Color',S.op('MULTIPLY',S.window(wipe,.517,.781),.55),(.163,.115,.061))
        S.polish(S.window(wipe,.511,.678),.264)

def weather_glass():
    # A very thin, scarred protective sheet over the external ammeter.
    m=bpy.data.materials.new('FEED_Dial_cover')
    M['cover']=m
    m.use_nodes=True
    nt=m.node_tree
    out=nt.nodes.get('Material Output')
    diff=nt.nodes.new('ShaderNodeBsdfTransparent')
    mirror=nt.nodes.new('ShaderNodeBsdfAnisotropic')
    mirror.inputs['Color'].default_value=(.86,.927,.97,1)
    mirror.inputs['Roughness'].default_value=.187
    mix=nt.nodes.new('ShaderNodeMixShader')
    mix.inputs[0].default_value=.073
    nt.links.new(diff.outputs[0],mix.inputs[1])
    nt.links.new(mirror.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],out.inputs[0])
    S=Layers(m)
    scum=S.noise((92,93,23),3)
    S.set(mirror.inputs['Roughness'],S.op('MULTIPLY_ADD',scum,.37,-.04))
    b=nt.nodes.new('ShaderNodeBump')
    b.inputs['Distance'].default_value=.00073
    b.inputs['Strength'].default_value=.27
    nt.links.new(scum,b.inputs['Height'])
    nt.links.new(b.outputs[0],mirror.inputs['Normal'])


# -------- Mesh and marking tools

class Batch:
    def __init__(self,key):
        self.name='FEED_'+key
        self.v=[]; self.f=[]; self.indices=[]; self.smooth=[]
        self.slots={}
    def add(self,v,f,m,s=False):
        off=len(self.v)
        self.v.extend(T@V(p) for p in v)
        self.f.extend(tuple(i+off for i in face) for face in f)
        self.indices.extend([self.slots.setdefault(m,len(self.slots))]*len(f))
        self.smooth.extend(s if isinstance(s,list) else [s]*len(f))
    def output(self):
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.v,[],self.f)
        for k in self.slots: me.materials.append(M[k])
        me.polygons.foreach_set('material_index',self.indices)
        me.polygons.foreach_set('use_smooth',self.smooth)
        ob=bpy.data.objects.new(self.name,me)
        C.objects.link(ob)
        self.ob=ob
        return ob
@contextmanager
def piece(name):
    global B
    prev=B
    B=Batch(name)
    yield B
    B.output()
    B=prev
@contextmanager
def local(p,rot=(0,0,0)):
    global T
    old=T
    T=T@Matrix.Translation(p)@Euler(rot).to_matrix().to_4x4()
    yield
    T=old

def loft(rows,m,s=True,closed=True,caps=True):
    n=len(rows[0]); h=len(rows)
    fs=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i)
        for j in range(h-1) for i in range(n if closed else n-1)]
    smooth=[s]*len(fs)
    if caps:
        fs.extend([tuple(reversed(range(n))),tuple(range(n*h-n,n*h))])
        smooth.extend([False,False])
    B.add([p for row in rows for p in row],fs,m,smooth)

def box(p,d,m,b=.0015,rot=None):
    if rot:
        with local(p,rot): box((0,0,0),d,m,b)
        return
    a,bh,c=[x*.5 for x in d]
    b=min(b,.72*min(a,bh,c))
    x,y,z=p
    def ring(k,t):
        return [(x+xx,y+yy,z+k) for xx,yy in
            ((-a+b,-bh+t),(a-b,-bh+t),(a-t,-bh+b),(a-t,bh-b),
             (a-b,bh-t),(-a+b,bh-t),(-a+t,bh-b),(-a+t,-bh+b))]
    if b:
        loft([ring(-c,b*.73),ring(-c+b,0),ring(c-b,0),ring(c,b*.73)],m,False)
    else:
        loft([[(x+j*a,y+l*bh,z+t*c) for j,l in [(-1,-1),(1,-1),(1,1),(-1,1)]] for t in (-1,1)],m,False)

def tube(points,r,m,n=10,s=True,caps=True):
    pts=[V(p) for p in points]
    radii=r if isinstance(r,(tuple,list)) else [r]*len(pts)
    rows=[]; a=None
    for i,(p,rad) in enumerate(zip(pts,radii)):
        d=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
        if a is None: a=X if abs(d.x)<.85 else Y
        b=d.cross(a).normalized()
        a=b.cross(d)
        rows.append([p+rad*(cos(j*tau/n)*a+sin(j*tau/n)*b) for j in range(n)])
    loft(rows,m,s,True,caps)

def rod(p,q,r,m,n=10,s=True):
    tube([p,q],r,m,n,s)

def axial(p,axis,r,h,m,n=12,s=True):
    rod(V(p)-axis*h/2,V(p)+axis*h/2,r,m,n,s)

def blob(p,d,m,n=9,k=5,noise=.09,s=True):
    x,y,z=p; a,b,c=d
    rows=[]
    for j in range(k):
        t=2.83*(j/(k-1)-.5)
        row=[]
        for i in range(n):
            ra=cos(t)*u(1-noise,1+noise)
            row.append((x+a*ra*cos(i*tau/n),y+b*ra*sin(i*tau/n),z+c*(sin(t)+u(-noise,noise)*.5)))
        rows.append(row)
    if k in (3,4) and max(d)<.0065:
        # The two end rings lie inside a millimetre. A crystal needs
        # only a pair of offset crowns to keep the same outline on film.
        lo,hi=rows[0],rows[-1]
        rows=[[(a+(b-a)*.855,c+(e-c)*.855,z) for (a,c,z),(b,e,_) in zip(tip,mid)]
              for tip,mid in ((lo,rows[1]),(hi,rows[-2]))]
    loft(rows,m,s)

def smooth(pts,steps=5):
    vs=[V(p) for p in pts]
    vs=[vs[0]]+vs+[vs[-1]]
    a=[]
    for p,q,r,s in zip(vs,vs[1:],vs[2:],vs[3:]):
        for i in range(steps):
            t=i/steps
            a.append(q+t*.5*(r-p+t*(2*p-5*q+4*r-s+t*(3*q-p-3*r+s))))
    return a+[vs[-1]]

def cable(pts,r,m,n=10,steps=5):
    tube(smooth(pts,steps),r,m,n)

def text(p,string,size,m='paper',angle=0):
    key='FEED_'+string
    cu=bpy.data.curves.new(key,'FONT')
    cu.body=string; cu.size=size; cu.resolution_u=4; cu.offset=.00024
    cu.align_x='CENTER'; cu.align_y='CENTER'
    cu.materials.append(M[m])
    ob=bpy.data.objects.new(key,cu); C.objects.link(ob)
    ob.matrix_world=T@Matrix.Translation(p)@Euler((pi/2,angle,0)).to_matrix().to_4x4()
    return ob

# -------- Fasteners and snow

def bolt(x,y,z,r=.008,m='tin'):
    axial((x,y,z),Y,r*1.32,.003,'pewter',10)
    axial((x,y-.003,z),Y,r,.006,m,6,False)
    box((x,y-.0062,z),(1.4*r,.0008,.002),'ink',0,(0,u(-2,2),0))

def cap(x,y,z,w,d,h):
    """Wind-packed horizontal ledge. Rounded rectangular footprint, slumped
    downwind with a torn, scalloped edge at the runout."""
    n=32 if w>.29 else 16
    phase=u(0,6.28)
    skirt=[]
    for j in range(n):
        a=tau*j/n
        def rounded(v): return (1 if v>0 else -1)*abs(v)**.46
        skirt.append((rounded(cos(a)),rounded(sin(a)),u(-1,1)))
    rows=[]
    for r,q in [(.87,-.08),(1,.05),(.99,.43),(.87,.79),(.62,.97),(.25,1.02)]:
        row=[]
        for nx,ny,rand in skirt:
            slip=.094*cos(phase+nx*4+ny*2)+.053*rand
            rx=nx*r
            ry=ny*r
            xx=x+w*(rx*.497*(1+slip*.41)-.097*max(0,q)**2)
            yy=y+d*(ry*.481*(1+slip)+.035*q)
            fall=.74+.33*sin(4*rx+phase+ry)*sin(ry*3+phase)-.26*rx+.094*rand
            zz=z+h*(q*fall+u(-.047,.047))
            if ny<-.72 and q<.2 and w>.2:
                zz-=h*.39*max(0,sin(phase+nx*7))**3
            row.append((xx,yy,zz))
        rows.append(row)
    loft(rows,'snow')
    if w>.2:
        # Windward scallops and grains sticking to the drip edge.
        for _ in range(int(w*19)):
            t=u(-.46,.37)
            l=u(.12,.284)*h
            blob((x+t*w,y-d*(.45+.02*sin(t*10)),z+u(-.043,.31)*h),
                 (l*u(.52,1.7),l*.91,l*u(.7,1.3)),R.choice(['slush','snow','snow']),7,4,.26)

def icicle(x,y,z,h,r):
    points=[]; radii=[]
    phase=u(-.2,.2)
    for i in range(9):
        t=i/8
        points.append((x+phase*r*t**2+u(-.065,.065)*r,y+u(-.1,.1)*r,z-t*h))
        radii.append(r*(1.3-.91*t-.31*sqrt(t))*u(.81,1.06))
    tube(points,radii,'rime',8)
    blob((x,y,z-.002),(1.25*r,r,r*.74),'slush',8,4,.22)
    if h>.092:
        blob(points[-1],(.003,.003,.005),'rime',7,4,.12)

def ring(p,axis,r,t,m,segments=32,n=6):
    a=X if abs(axis.x)<.9 else Y
    b=axis.cross(a)
    tube([V(p)+r*(a*cos(i*tau/segments)+b*sin(i*tau/segments)) for i in range(segments+1)],t,m,n,True,False)


# -------- Electrical enclosures

def badge(x,y,z,w,h,title,size,bg='ink',fg='paper',angle=0,fix=True):
    with local((x,y,z),(0,angle,0)):
        box((0,-.001,0),(w,.003,h),bg,.001)
        text((0,-.0031,0),title,size,fg)
        if fix:
            for k in (-1,1):
                axial(((w*.5-.008)*k,-.003,0),Y,.0036,.002,'tin',7)

def flat(points,m):
    # Printed ink, transfer scratches and surface chips.
    B.add(points,[tuple(range(len(points)))],m)

def corrosion(x,y,z,h,w,m='rust'):
    # Flaked paint spreading from a mounting hole, then ferric salts washed down.
    for k in range(3):
        zz=z+u(0,.004)
        xx=x+u(-.45,.45)*w
        yy=y-.0002*k
        r=w*(.88 if not k else .32)
        length=h*(1 if k==0 else u(.18,.89))
        rs=[]
        for j in range(10):
            t=j/9
            ww=r*u(.24,1.15)*(1-t*.85)
            xx+=u(-.146,.146)*r
            rs.append([(xx-ww,yy,zz-t*length),(xx+ww,yy,zz-t*length)])
        loft(rs,m if not k else R.choice(['tannin','rust','oxide']),False,False,False)
    blob((x,y+.0006,z), (w*1.27,.0018,w*.78),m,10,4,.25,False)

def ghost(x,y,z,w,h,a):
    # Bleached adhesive backing with a torn lower corner.
    with local((x,y,z),(0,a,0)):
        pts=[]
        for k in (-1,1):
            for j in range(13):
                pts.append((k*w*(.5-j/12),0,k*h*(.5-u(0,.13))))
        flat(pts,'gum')
        for _ in range(7):
            q=u(-.48,.48)*w
            box((q,-.0004,R.choice([1,-1])*h*.43),(.006,.0006,u(.004,.012)),'paper',0)

def data_tag(x,y,z,w=.169,h=.073,angle=.02,title='N17 - 033'):
    with local((x,y,z),(0,angle,0)):
        box((0,-.0013,0),(w,.003,h),'zinc',.001)
        box((0,-.003,0),(w-.018,.001,h-.009),'ink',0)
        text((0,-.0039,h*.214),title,min(w*.129,h*.341))
        box((0,-.004,-.002),(w-.02,.001,.002),'tin',0)
        if w>.17:
            text((0,-.0046,-.016),'A   230    /    50 Hz' if 'Q1' in title else 'SEAL   IP 65',.0147,'paper')
        for j in range(3):
            for k in range(2):
                ww=u(.18,.34)*w
                h0=u(.0015,.003)
                if w<=.17 or (j==2 and h>.08): box((w*(k-.5)*.401,-.004,-h*(.13+.119*j)),(ww,.001,h0),'mist',0)
        for side in (-1,1):
            axial(((w*.5-.006)*side,-.003,0),Y,.0037,.003,'tin',8)

def danger(x,y,z,w):
    with local((x,y,z),(0,-.022,0)):
        box((0,-.001,0),(w,.0029,w*1.094),'paper')
        box((0,-.0026,.406*w),(w-.01,.001,.21*w),'red',0)
        text((0,-.00335,.407*w),'DANGER',.21*w)
        for m,r,dy in [('ink',.46,-.003),('amber',.386,-.0034)]:
            flat([(w*r*a,dy,w*(-.047+b*r*.83)) for a,b in ((-.88,-.51),(.88,-.51),(0,.94))],m)
        flat([(w*a,-.004,w*b) for a,b in ((.079,.183),(-.007,.183),(-.108,.01),(-.017,.03),
                (-.045,-.142),(.102,.083),(.009,.067))],'ink')
        text((0,-.0039,-w*.38),'230 V',w*.23,'ink')

def ammeter():
    # Analog moving iron meter under a spun rainproof rim.
    with local((-.118,-.014,.169)):
        ring((0,-.089,0),Y,.112,.006,'pewter',42)
        flat([(.109*cos(tau*j/44),-.101,.109*sin(tau*j/44)) for j in range(44)],'cover')
        ring((0,-.096,0),Y,.11,.006,'tar',42)
        box((0,-.01,0),(.32,.022,.326),'pewter',.009)
        box((0,-.023,0),(.294,.012,.299),'drab',.005)
        for k in (-1,1):
            for j in (-1,1): bolt(.142*k,-.021,.145*j,.006)
        for r,y,h,mat in [(.142,-.036,.04,'tar'),(.134,-.057,.025,'pewter'),(.126,-.068,.012,'zinc'),(.119,-.071,.012,'tar'),(.108,-.078,.008,'porcelain')]:
            axial((0,y,0),Y,r,h,mat,48)
        ring((0,-.079,0),Y,.121,.006,'tin',48)
        ring((0,-.083,0),Y,.11,.004,'oil',48)
        for i in range(METER_DIVISIONS+1):
            a=-1.+i*2/METER_DIVISIONS; t=.014 if i%5==0 else .007
            with local((0,-.083,-.027),(0,a,0)):
                box((0,0,.121-.5*t),(.003 if i%5==0 else .00155,.001,t),'red' if i>=34 else 'ink',0)
                if i>=33: box((0,0,.124),(.0065,.001,.004),'red',0)
            if i%10==0:
                text((sin(a)*.092,-.084,cos(a)*.092-.027),str(i*2),.0195,'ink',a)
        text((0,-.084,.011),'A',.037,'ink')
        text((.002,-.084,-.067),'~   50 Hz',.0145,'ink')
        text((.001,-.084,-.085),'CL   1.5',.01,'ink')
        for j in [-1,1]:
            with sub_seed(2099+j): bolt(.062*j,-.083,-.033,.0043,'copper')
        for j in range(33):
            with local((0,-.083,-.027),(0,j*.05-1.,0)):
                flat([(-.0031,-.0001,.125),(.0031,-.0001,.125),(.0031,-.0001,.127),(-.0031,-.0001,.127)],'ink')
        needle()
        ammeter_frost()
        axial((0,-.088,-.023),Y,.014,.011,'ink',20)
        bolt(0,-.092,-.023,.005,'pewter')
        for j in range(3):
            a=2*pi*j/3
            bolt(.132*sin(a),-.068,.132*cos(a),.005,'copper')
        cap(-.019,-.05,.138,.157,.062,.019)
        # Security seal on lower screw
        cable([(-.14,-.026,-.143),(-.166,-.046,-.211),(-.124,-.045,-.233),(-.136,-.036,-.167),(-.14,-.026,-.144)],.0018,'copper',6)
        axial((-.145,-.04,-.194),Y,.012,.013,'red',12)

def disconnect(i,x,z):
    with local((x,-.014,z)):
        box((0,-.004,0),(.182,.011,.184),'tar',.004)
        box((0,-.016,0),(.176,.019,.178),'amber',.006)
        for k in (-1,1):
            for j in (-1,1): bolt(.073*k,-.026,.073*j,.005)
        axial((0,-.032,0),Y,.072,.022,'ink',32)
        axial((0,-.045,0),Y,.067,.013,'tar',32)
        ring((0,-.05,0),Y,.062,.002,'pewter',32)
        for j in range(8):
            with local((0,-.052,0),(0,pi*(j-4)/14,0)):
                box((0,0,.054),(.002,.001,.006),'paper',0)
        text((-.052,-.052,-.001),'O',.019)
        text((.052,-.052,.001),'I',.019)
        with local((0,-.052,0),(0,(.92,.04,-.84)[i],0)):
            box((0,-.013,0),(.049,.032,.146),'red',.01)
            box((0,-.032,-.008),(.035,.025,.151),'red',.007)
            box((0,-.045,.051),(.006,.001,.023),'paper',0)
            for j in range(5):
                box((0,-.045,-.022-j*.01),(.031,.003,.003),'oxide',.001)
            bolt(0,-.045,.011,.007,'pewter')
        if i==1:
            with local((.143,0,.028)):
                axial((0,-.009,0),Y,.029,.021,'tar',24)
                axial((0,-.02,0),Y,.025,.009,'tin',24)
                axial((0,-.028,0),Y,.019,.011,'sage',20)
                blob((0,-.035,0),(.015,.008,.015),'EMIT_live',16,6,.018)
                badge(0,0,-.052,.078,.023,'LIVE',.018,fix=False)

def outlet(x,z,i):
    with local((x,-.014,z),(0,u(-.017,.017),0)):
        box((0,-.008,0),(.11,.02,.107),'tar',.006)
        m=['drab','mist','chalk','lead','lichen','pewter','mist','lichen'][i]
        box((0,-.02,0),(.103,.019,.104),m,.006)
        axial((0,-.033,0),Y,.044,.013,'ink',16)
        axial((0,-.042,0),Y,.036,.009,'smoke',20)
        for k in (-1,1):
            for j in (-1,1):
                bolt(.043*j,-.03,.042*k,.0038)
            axial((.015*k,-.047,0),Y,.005,.003,'ink')
        axial((0,-.047,-.018),Y,.006,.003,'ink')
        with local((0,-.047,.044),(-[.12,1.24,.07,.213,.03,1.692,.303,.01][i],0,0)):
            axial((0,.004,0),X,.008,.104,'zinc')
            for k in (-1,1): axial((k*.033,.004,0),X,.011,.023,m)
            box((0,-.004,-.048),(.092,.015,.087),m,.006)
            box((0,-.014,-.045),(.072,.005,.058),'pewter' if i<2 else 'smoke',.002)
            box((0,-.015,-.092),(.04,.022,.013),m,.004)
            for j in range(4):
                box((0,-.018,-.031-j*.008),(.055,.005,.003),'zinc',.001)
            if i in (0,2,4,5,7): cap(.003,-.001,.008,.11,.036,.012)

def terminals(x,z,count):
    with local((x,-.014,z)):
        w=count*.037+.028
        box((0,-.009,0),(w+.017,.019,.128),'pewter',.006)
        box((0,-.023,0),(w,.019,.116),'ink',.004)
        box((0,-.037,.061),(w+.011,.062,.011),'zinc',.003)
        for j in range(count):
            with local((.037*(j-(count-1)/2),-.032,0)):
                box((0,0,0),(.034,.027,.096),'chalk' if j!=2 else 'mist',.004)
                box((0,-.016,.001),(.024,.011,.043),'ink')
                box((0,-.026,.009 if j!=1 else -.009),(.022,.019,.021),'red' if not j else 'tar',.003)
                box((0,-.036,.008 if j!=1 else -.011),(.018,.002,.004),'paper',0)
                box((0,-.0145,.031),(.029,.003,.007),'sage' if j!=1 else 'amber',0)
                bolt(0,-.015,-.033,.004)
        cap(-.02,-.049,.066,w*.83,.05,.02)

def catch(i,x,z):
    with local((x,-.014,z)):
        box((0,-.004,0),(.044,.013,.133),'zinc',.004)
        box((0,-.014,.034),(.031,.017,.04),'pewter',.004)
        bolt(0,-.023,.042,.007)
        bolt(0,-.009,-.053,.005)
        axial((0,-.025,.017),X,.007,.053,'tin')
        if i==3:
            with local((0,-.024,.016),(-.85,-.39,0)):
                box((0,0,-.024),(.015,.015,.053),'rust',.003)
                rod((-.016,0,-.018),(-.023,0,-.047),.003,'tin',6)
            return
        box((0,-.029,-.017),(.036,.021,.072),'pewter',.004)
        box((0,-.042,-.019),(.023,.009,.05),'tin',.003)
        box((0,-.05,-.027),(.021,.015,.008),'oil')
        if i==0:
            with local((0,-.05,-.028),(0,.23,0)):
                cable([(-.016,-.014,-.054),(-.016,-.018,0),(0,.001,.006),(.016,-.018,0),(.016,-.016,-.054)],.004,'tin',8)
                box((0,-.012,-.051),(.057,.033,.054),'copper',.005)
                box((0,-.03,-.049),(.037,.004,.022),'oil')
                text((0,-.033,-.049),'17',.023)

def cabinet(i):
    x,z,w,h,d,a,m=CASES[i]
    with piece('Panel_'+str(i)),local((x,-d,z),(0,a,0)):
        for j in [-1,1]:
            box((j*w*.39,d-.014,0),(.056,.049,h+.078),'pewter',.004)
            for k in (-1,1): bolt(j*w*.39,d-.0385,k*(h*.5+.023),.009)
        box((0,d*.5,0),(w-.02,d-.04,h-.018),m,.01)
        box((0,.018,0),(w-.012,.018,h-.014),'tar',.005)
        box((0,0,0),(w,.027,h),'enamel_'+str(i),.006)
        box((0,d*.36,h*.5+.009),(w+.036,d+.034,.016),'zinc',.004)
        box((0,-.014-d*.14,h*.5+.002),(w+.039,.01,.023),'pewter',.003)
        cap(0,d*.36,h*.5+.017,w+.032,d+.019,u(.029,.059)*.61)
        cornice(i,w+.031,d+.029,-.018-d*.14,h*.5+.017)
        for k in range(CABINET_ICICLES[i]):
            t=[(-.442,-.396,-.172,.231,.267),(-.34,-.105,.273),
               (-.398,-.279,.134,.393),(-.229,.371)][i][k]
            icicle(t*w,-.014-d*.14,h*.5+.012,u(.018,.147),u(.004,.013))
        for j in (-1,1):
            for k in (-1,1):
                bx=j*(w/2-.023); bz=k*(h/2-.024)
                if k>0: corrosion(bx,-.0138,bz,u(.056,.171),u(.007,.016),'tannin')
                bolt(bx,-.014,bz,.0078,R.choice(['tin','rust','pewter']))
            with local((-w*.5,.004,j*h*.32)):
                box((.012,-.022,0),(.041,.012,.073),'pewter',.002)
                axial((-.002,0,0),Z,.013,.103,'zinc')
                for side in (-1,1):
                    axial((-.002,0,.031*side),Z,.015,.024,'smoke')
                    bolt(.023,-.029,.024*side,.005)
        catch(i,w*.5-.023,-.036 if i!=0 else .072)
        if i==0:
            ammeter()
            ghost(.146,-.01385,.248,.176,.194,.08)
            danger(.148,-.014,.257,.172)
            badge(.129,-.014,.086,.188,.051,'MAINS',.041,'ink')
            disconnect(i,.137,-.093)
            for q in range(2): outlet(-.219+.137*q,-.116,q)
            terminals(-.159,-.299,DIN_COVERS[0])
            data_tag(.125,-.014,-.287,.201,.09,-.028,'NS 17 / Q1')
            for k in range(7):
                box((-.118,-.022,.395-k*.008),(.203,.021,.005),'drab',.0015)
        elif i==1:
            ghost(-.026,-.0138,.191,.29,.069,.06)
            badge(-.023,-.014,.194,.28,.061,'ISOLATOR',.042,'red')
            disconnect(i,-.019,.033)
            for q in range(2): outlet(-.104+q*.148,-.16,q+2)
            data_tag(.123,-.014,.137,.101,.038,.02,'DC 48')
        elif i==2:
            ghost(0,-.0138,.205,.316,.074,-.048)
            badge(-.018,-.014,.21,.34,.074,'TX   01 - 04',.049)
            disconnect(i,-.109,.037)
            data_tag(.069,-.014,.064,.128,.078,.018,'A-01')
            terminals(.05,-.151,DIN_COVERS[1])
            badge(-.143,-.014,-.157,.121,.067,'48 V',.035,'amber','ink',-.053,False)
        else:
            for j in range(4): outlet(-.092+j%2*.139,.084-(j//2)*.133,j+4)
            ghost(-.054,-.0139,-.158,.21,.067,.064)
            data_tag(-.043,-.014,-.164,.213,.063,-.02,'LINK   05 - 08')


# -------- Rain hood, boots and RF cables

def gland(x,y,z,r,up=False,m='zinc',stain=False):
    """Compression fitting. Origin on an enclosure surface."""
    with local((x,y,z),(pi if up else 0,0,0)):
        if stain:
            blob((0,.001,.0004),(r*2.21,r*1.96,.006),'oil',11,4,.15)
        axial((0,0,0),Z,1.61*r,.016,'oil' if stain else 'tar')
        axial((0,0,-.012),Z,1.66*r,.018,m,6,False)
        axial((0,0,-.026),Z,1.32*r,.012,'pewter')
        axial((0,0,-.034),Z,1.41*r,.012,m,8,False)
        axial((0,0,-.044),Z,1.21*r,.013,'oil' if stain else 'tar')

def braid(pts,w=.019):
    path=smooth(pts,5)
    tube(path,w*.39,'sage',7)
    # Alternating lay of raised copper and tinned strands.
    for j in range(5):
        cords=[]
        for k,p in enumerate(path):
            d=(path[min(k+1,len(path)-1)]-path[max(0,k-1)]).normalized()
            a=d.cross(Y).normalized()
            cords.append(p+w*(a*(.19*(j-2)+.08*sin(k*2.3+j))-
                              Y*(.33+.093*cos(k*2.3+j))))
        tube(cords,w*.13,'copper' if j%2 else 'zinc',5)
    for i in [0,-1]:
        axial(path[i],Y,w*.93,.009,'copper')
        bolt(path[i].x,path[i].y-.01,path[i].z,.008)

def earthbar(x,y,z,w):
    box((x,y,z),(w,.016,.041),'copper',.002)
    for side in (-1,1):
        axial((x+side*(w*.5-.02),y*.5,z),Y,.018,abs(y)+.017,'tar')
    for i in range(6):
        bx=x+(w-.04)*(i/5-.5)
        bolt(bx,y-.008,z,.008,'pewter' if i%3 else 'tin')

def band(p,axis,r,h,m):
    # Rolled ends of a collar.
    ts=[-.5,-.38,.38,.5]
    tube([V(p)+axis*(t*h) for t in ts],[r*.91,r,r,r*.91],m,12)

def fray(p,r,m='tar'):
    with local(p,(0,.055,u(-.4,.4))):
        axial((0,0,0),Z,r+.002,.062,m)
        for j in range(4):
            with local((0,0,.021-j*.014),(.074,.09,0)):
                axial((0,0,0),Z,r+.0026,.01,'cord' if j!=1 else m)
        for j in range(3):
            a=u(.018,.092)
            tape=smooth([(0,-r,.01),(.009,-r-.007,0),(.018,-r-.006,-a*.51),(.016+u(-.01,.02),-r-.015,-a)],3)
            loft([[(p.x+s*.006,p.y,p.z+s*.0026) for s in (-1,1)] for p in tape],m,True,False,False)

def flag(x,y,z,i,r):
    m=['amber','paper','paper','amber','gum','amber','paper','mist'][i%8]
    if i<8:
        z-= (.006,.024,.004,.014,.019,.008,.032,.005)[i]
    with local((x,y,z),(0,u(-.208,.167),u(-.42,.26))):
        axial((0,0,0),Z,r+.0014,.035,m)
        box((.01,-r,0),(.046,.004,.033),m)
        text((.01,-r-.0027,0),'%02d'%(i+1),.029,'ink')
        axial((0,0,-.02),Z,r+.002,.005,'tar')
        box((-.009,-r-.001,-.02),(.008,.009,.008),'tar',0)
        rod((-.009,-r,-.021),(-.021,-r-.011,-.035),.0016,'tar',5)

def boot(i,x,y,z):
    with local((x,y,z)):
        m={1:'red',4:'oldwrap',6:'sage'}.get(i,'tar')
        L=u(.088,.123) * (.94 if i==4 else 1.)
        gland(0,0,0,.022,m='tin' if i in REPLACED_BOOTS else 'zinc',stain=i in (0,2,3,4,7))
        tube([(0,0,-f*L) for f in [.22,.35,.72,.89,1]],
             [.031,.032,.023,.019,.017],m,16)
        for j in range(5):
            r=.036-j*.0036
            t=(-.39-.13*j)*L
            axial((0,0,t),Z,r,.007,m,14)
        axial((0,0,-L),Z,.019,.011,'zinc' if i in REPLACED_BOOTS else 'pewter')
        box((.007,-.019,-L),(.018,.008,.01),'tin')
        if i in (0,1,5):
            icicle(-.008,-.027,-L*.36,u(.043,.091),.006)

def rainhood():
    with piece('Entry'),local((EX,EY,EZ)):
        for side in (-1,1):
            box((.35*side,.083,.104),(.081,.061,.369),'pewter',.004)
            bolt(.35*side,.05,-.059,.013)
        box((0,.03,.092),(.811,.18,.242),'drab',.008)
        box((0,-.059,.089),(.82,.02,.236),'tar',.005)
        box((0,-.074,.092),(.831,.032,.226),'pewter',.006)
        box((0,-.078,.22),(.872,.336,.023),'zinc',.005)
        box((0,-.244,.206),(.876,.009,.037),'pewter',.003)
        for k in (-1,1):
            v=.428*k
            box((v,-.078,.146),(.015,.326,.146),'zinc',.003)
            box((v,-.235,.144),(.021,.018,.141),'pewter')
            for jj in range(2): bolt(v,-.243,.102+jj*.07,.007)
        cap(0,-.078,.231,.88,.348,.046)
        cornice(4,.865,.342,-.247,.231)
        for dx in HOOD_ICICLE_X:
            icicle(dx,-.247,.228,u(.055,.181),u(.006,.014))
        for j in range(9):
            dx=-.361+j*.088
            if j in [0,2,6]:
                corrosion(dx,-.0903,.015,.031,.009,'oil')
            bolt(dx,-.09,.014,.006,'tin')
        earthbar(.154,-.116,.111,.318)
        braid([(.297,-.128,.113),(.342,-.176,.072),(.375,-.204,.071),(.392,-.251,.196)],.018)
        badge(-.219,-.091,.113,.324,.083,'RF   ENTRY',.052)
        data_tag(.142,-.091,.054,.155,.046,.014,'17 / A8')
        for i in range(3):
            box((.313,-.095,.146+i*.012),(.103,.018,.009),'drab')
        for i in range(RUNS): boot(i,-.342+.087*i,-.028,-.029)

def cubic(a,b,c,d,n):
    a,b,c,d=map(V,(a,b,c,d))
    return [(1-t)**3*a+3*(1-t)**2*t*b+3*t*t*(1-t)*c+t**3*d for t in [i/n for i in range(1,n+1)]]

@contextmanager
def sub_seed(seed):
    state=R.getstate()
    R.seed(seed)
    yield
    R.setstate(state)

def cable_rime(path,r,a,b,amount=.61):
    # Not a second sheath. Thin windward build-up on just the exposed arc.
    pts=[]; radii=[]
    for j in range(a,b):
        for s in [0,.25,.5,.75]:
            p=path[j].lerp(path[j+1],s)
            c=min(1,(j-a+s)*.84,(b-j-s)*.74)
            p=p+V((-.18,-.44,.76))*r
            p+=V((0,u(-.12,.12),u(-.12,.12)))*r
            pts.append(p)
            radii.append(r*amount*(.21+.85*c)*u(.56,1.24))
    tube(pts,radii,'slush' if b%3==1 else 'snow',7)
    for j in range(2,len(pts),3):
        p=pts[j]
        size=radii[j]*u(.74,1.16)
        blob(p+V((0,-.002,.001)),(size,size,size),'snow',6,3,.26)
    if b%2:
        p=pts[int(len(pts)*.79)]
        icicle(p.x,p.y,p.z-r*.38,u(.031,.061),u(.003,.005))

def weep(path,r,a,b):
    for j in range(a,b,2):
        p=path[j].lerp(path[j+1],u(.05,.95))
        p.y-=r*.59; p.z-=r*.72
        rad=u(.0013,.0043)
        blob(p,(rad,rad*.81,1.61*rad),'rime',6,4,.113)

def slack_coil():
    # Older low loss control pair lashed high on a standoff beside the entry.
    with piece('Reserve_loop'),sub_seed(COIL_SEED),local((R0+.123,-.176,1.938)):
        box((0,.169,.177),(.135,.034,.101),'pewter',.006)
        box((0,.092,.165),(.043,.192,.037),'zinc',.004)
        axial((0,.034,.175),Y,.027,.127,'pewter')
        axial((0,-.034,.175),Y,.043,.019,'zinc',14)
        bolt(0,-.046,.175,.011)
        for k in (-1,1): bolt(.048*k,.148,.182)
        cap(-.008,.076,.208,.051,.164,.016)
        pts=[]
        for k in range(173):
            t=k/43
            a=t*tau+.96
            d=.082+.005*cos(t*1.72)
            pts.append(V((d*sin(a)+.009*cos(a),.037-.011*t+.012*sin(a),.214*cos(a)-.007*t-.003*sin(3*a))))
        pts=cubic((.103,.066,.344),(.117,.024,.194),(.081,.043,.154),pts[0],11)[:-1]+pts
        pts+=cubic(pts[-1],(.096,-.033,.054),(.076,-.046,-.123),(.089,-.036,-.204),11)
        tube(pts,.0054,'tannin',7)
        for t in (.049,.48):
            a=t*tau+.96
            p=V((.082*sin(a)+.009*cos(a),.016+.012*sin(a),.214*cos(a)-.014-.003*sin(3*a)))
            band(p,V((.082*cos(a),0,-.214*sin(a))).normalized(),.031,.02,'tar')
        # Service coupler into the junction box.
        q=pts[-1]
        band(q,Z,.012,.048,'tin')
        for k in range(3):
            axial(q+Z*(.012*k-.016),Z,.013,.005,'oil')
        cable([q,(.094,-.029,-.231),(.097,.01,-.261),(.102,.034,-.326)],.007,'cord')
        gland(.102,.034,-.328,.01,True)
        p=pts[0]
        band(p,X,.011,.021,'tar')

def bypass():
    # Conduit to ground just beyond the bottom box. A battered pull elbow
    # and flake-stained cable armour visible in both wide shots.
    with piece('Downlead'),sub_seed(BYPASS_SEED):
        x=R1-.052
        y=-.069
        r=.017
        pts=[V((x,y,-.012)),V((x,y,.963))]
        pts+=cubic(pts[-1],(x,y,1.014),(x-.032,y,1.063),(x-.094,y,1.063),8)
        tube(pts,r,'pewter',11)
        for z in [.336,.716,.909]:
            saddle(x,y,z,r,z>.89)
        ferrule(x,y,.829,r,'zinc')
        band((x,y,.469),Z,.022,.054,'red')
        axial((x,y,.468),Z,.023,.011,'paper',10)
        box((x-.012,y,1.038),(.087,.054,.146),'pewter',.013)
        box((x-.012,y-.032,1.038),(.08,.014,.139),'zinc',.005)
        for z in [.989,1.085]: bolt(x-.013,y-.04,z,.008)
        cap(x-.01,y,1.114,.084,.052,.018)
        icicle(x+.004,y-.038,1.118,.087,.007)
        pipe=smooth([(x,-.083,.449),(x-.037,-.071,.385),(x-.097,-.036,.337),
                     (x-.127,-.027,.171),(x-.122,-.023,-.031)],7)
        tube(pipe,.007,'sage',8)
        saddle(x-.127,-.027,.171,.008)


def entry():
    rainhood()
    # Drip loops have a common exit plane. The outer loop is in front of
    # its neighbours along the rise. Last segment is exactly +X at the tray.
    for i,(px,py,pz) in enumerate(base.TRAY_PORTS):
        with piece('Coax_%02d'%(i+1)):
            x=EX-.342+.087*i
            y=EY-.028
            radius=base.FEED_D*.5
            low=EZ-.616+.042*i+u(-.005,.005)
            e=px-.105
            r=min((e-x)*.467,.137)
            fl=low+r
            start=EZ-.119
            dy=-.205+.012*i if i<6 else y
            path=[V((x,y,start+.018)),V((x,y,start-.068))]
            gap=start-.068-fl
            path+=cubic(path[-1],(x,y,start-.068-.351*gap),(x,dy,fl+.32*gap),(x,dy,fl),7)
            path+=cubic(path[-1],(x,dy,low+.44*r),(x+r*.44,dy,low),(x+r,dy,low),8)
            path+=cubic(path[-1],(x+r+(e-x-2*r)*.25,dy,low-.004),(e-r-(e-x-2*r)*.25,py,low-.006),(e-r,py,low),7)
            path+=cubic(path[-1],(e-.44*r,py,low),(e,py,low+.44*r),(e,py,fl),8)
            path.append(V((e,py,pz-.09)))
            path+=cubic(path[-1],(e,py,pz-.04),(e+.04,py,pz),(px-.015,py,pz),9)
            path.append(V((px,py,pz)))
            if i>=5:
                # The three short returns follow half ellipses. Seat the
                # innermost bend closer to the wall to clear the next jacket.
                for k in range(8,32):
                    angle=pi*(k-8)/23
                    t=.5-.5*cos(angle)
                    shift=(1-(1-t)**2.38) if i==7 else t
                    path[k]=V((x+(e-x)*t,dy+(py-dy)*shift,fl-r*sin(angle)))
            coax_bows(path,i)
            # Preserve the surveyed mating diameter under every union
            # and at the tray. The newer RF lead has a thicker jacket.
            profile=[radius+(.0016 if i==5 and 3<j<31 else 0) for j in range(len(path))]
            rendered=path
            if i in (1,3,6):
                rendered=path[:8]+smooth(path[7:25],3)[1:-3]+path[24:]
                profile=[radius]*len(rendered)
            tube(rendered,profile,('tar','faded','lead','tar','lead','ebon','cord','tar')[i],12)
            zip_tie(path,i,radius,False)
            with sub_seed(FEEDERS_SEED+i):
                if i in (0,2,3,6):
                    cable_rime(path,radius,[15,0,19,17,0,0,14,0][i],[20,0,27,22,0,0,18,0][i],.52)
                weep(path,radius,13,25)
            flag(x,y,start-.039-u(0,.009),i,radius)
            with sub_seed(7210+i):
                comb_seat(path,i)
            if i in TAPED_RUNS:
                j=3
                with local(path[j+1],(-atan2(path[j+2].y-path[j].y,path[j].z-path[j+2].z)*-1,0,0)):
                    fray((0,0,0),radius,{0:'lead',1:'oldwrap',2:'tar',4:'tar',5:'oldwrap'}[i])
            for j in [18,27]:
                tangent=(path[j+1]-path[j-1]).normalized()
                axial(path[j],tangent,radius+.0018,.011,'zinc' if j==27 else 'tar')
            if i in [0,1,3]:
                j=12
                p=path[j]
                band(p,(path[j+1]-path[j-1]).normalized(),radius+.002,.042,'amber' if i==1 else 'smoke')
    with piece('Strain_rail'):
        # Wall bracket immediately inside the tray seam.
        x=base.TRAY_START[0]-.119
        box((x,-.163,EZ-.154),(.019,.343,.032),'pewter',.003)
        box((x,.002,EZ-.155),(.081,.031,.186),'zinc')
        for j in (-1,1):
            bolt(x,-.017,EZ-.157+j*.073,.009)
        for i,(_,y,_) in enumerate(base.TRAY_PORTS):
            axial((x+.014,y,EZ-.155),Z,.016,.031,'tin')
        box((x+.029,-.163,EZ-.154),(.009,.314,.023),'zinc')
        box((x,-.332,EZ-.154),(.052,.023,.034),'pewter')
        bolt(x,-.344,EZ-.154)
        cap(x,-.332,EZ-.137,.051,.04,.014)


# -------- Snow shovel and shaft

def blade(x,t):
    """W curved scoop in the shaft frame. Top returns forward to shed snow."""
    f=abs(x)/.207
    z=.006+t*(.396+.021*(1-f*f)-.036*f**13)
    y=-.055+.115*sin(pi*t*.92)-.046*t*t
    y-=.06*f**9*min(1,t*3)
    # Shallow moulded flutes crowning in the working part of the bowl.
    flutes=(.5+.5*cos(pi*2*x/.066))**4
    y-=.011*flutes*max(0,min(1,(t-.107)*7,(.96-t)*5))
    return V((x,y,z))

def blade_panel():
    n,h=BLADE_COLUMNS,BLADE_ROWS
    rows=[[blade(.207*(i*2/n-1),j/h) for i in range(n+1)] for j in range(h+1)]
    loft(rows,'blue',True,False,False)
    back=[[p+Y*.008 for p in row] for row in rows]
    loft(back[::-1],'blue',True,False,False)
    for s in [0,-1]:
        loft([rows[s],back[s]],'azure',False,False,False)
        loft([[row[s] for row in rows],[row[s] for row in back]],'blue',False,False,False)
        edge=[row[s]+Y*.003 for row in rows]
        tube(edge,[.004+.003*sin(pi*i/h) for i in range(h+1)],'azure',8)
    tube([p+Y*.002 for p in rows[-1]],.006,'azure',9)
    for q in [-2,-1,0,1,2]:
        x=q*.066
        spine=[blade(x,j/22) for j in range(3,21)]
        tube(spine,[.002+.003*sin(pi*i/17) for i in range(18)],'blue',8)

def toe():
    # Bent stainless scraper follows the scoop, rolled under at the edge.
    rows=[]
    for i in range(52):
        x=.206*(2*i/51-1)
        t=u(-.014,-.002)
        a,b,c=[blade(x,t0)-Y*.004 for t0 in (t,.05,.102)]
        rows.append([a,b,c,c+Y*.014,b+Y*.015,a+Y*.013])
    loft(rows,'zinc',True)
    for i in range(-SHOVEL_BOLT_PAIRS,SHOVEL_BOLT_PAIRS+1):
        v=blade(i*.059,.069)-Y*.004
        bolt(*v,.0057,'pewter' if i in [-3,2] else 'tin')
    for i in range(SCRAPER_GOUGES):
        x=u(-.203,.203)
        start=u(.002,.086)
        h=u(.003,.026)
        w=u(.00038,.002)
        k=u(-.005,.004)
        flat([blade(x-w,start)-Y*.0055,blade(x+w,start)-Y*.0055,blade(x+k,start+h)-Y*.0056],
            R.choice(['pewter','tin','oxide','chalk']))

def repair():
    # Split propagating from the top edge, crudely drilled and laced.
    path=[(.123,1),(.114,.962),(.116,.916),(.107,.881),(.111,.84),
          (.103,.806),(.109,.774),(.101,.712),(.093,.691),(.099,.655)]
    tube([blade(x,t)-Y*.0008 for x,t in path],.0027,'ink',7)
    for i,(x,t) in enumerate(path[1::2][:-1]):
        a=blade(x-.013,t-.018)-Y*.003
        b=blade(x+.012,t+.017)-Y*.003
        for p in (a,b):
            axial(p,Y,.0046,.005,'ink',8)
        tube([a+Y*.009,a-Y*.002,(a+b)/2-Y*.009,b-Y*.002,b+Y*.01],.00255,'porcelain',7)
        for v in (a,b): axial(v+Y*.0018,Y,.0064,.0025,'oldwrap',9)
        if i==1:
            tube([b,b+V((.013,-.005,-.004)),b+V((.016,-.009,-.014))],.0018,'tin',6)

def scoop_snow():
    """A sparse height field on the actual bowl. Layer a crust over slush
    retained in the flutes, and clip the edges to expose loose grains."""
    import numpy as np
    rng=np.random.default_rng(BOWL_SEED)
    n=SNOW_GRID
    a,b=np.meshgrid(np.linspace(-.207,.207,n+1),np.linspace(.001,1,n+1))
    h=np.zeros_like(a)
    for x,t,dx,dt,thick in [
            (-.182,.816,.032,.154,.019),(-.151,.611,.027,.172,.024),
            (-.187,.429,.031,.11,.021),(-.124,.387,.018,.069,.011),
            (-.117,.834,.025,.103,.01),(-.193,.654,.031,.105,.019),
            (-.092,.905,.045,.056,.012),(-.034,.85,.024,.065,.016),
            (-.101,.166,.039,.043,.012),(-.137,.203,.05,.054,.023),
            (.042,.126,.08,.045,.012),(.091,.172,.042,.032,.017),
            (.132,.253,.022,.086,.013),(.16,.227,.039,.08,.024),
            (.195,.286,.026,.095,.024),(.189,.635,.021,.123,.009),
            (.029,.49,.012,.079,.008),(-.102,.671,.011,.064,.009)]:
        field=((a-x+.008*np.sin(b*29+x*4))/dx)**2+((b-t)/dt)**2
        h=np.maximum(h,thick*np.exp(-field*.61))
    h+=.004*(np.sin(a*95)**2)*np.exp(-((b-.34)/.34)**2)
    # Multi-octave breakup, progressively reducing the size of each inclusion.
    for size,level in [(9,.0028),(22,.003),(47,.0027),(81,.0023),(139,.00155)]:
        coarse=rng.normal(0,level,(size,size))
        q=np.linspace(0,size-1,n+1)
        temp=np.stack([np.interp(q,np.arange(size),row) for row in coarse])
        field=np.stack([np.interp(q,np.arange(size),row) for row in temp.T])
        h+=field
    h-=.008
    h=np.clip(h,-.004,.037)
    h[[0,-1],:]=-.003
    h[:,[0,-1]]=-.003
    keep=np.maximum.reduce([h[:-1,:-1],h[1:,:-1],h[1:,1:],h[:-1,1:]])>.0009
    v=[]; ids={}
    snow=[]; slush=[]
    for j,i in zip(*np.nonzero(keep)):
        face=[]
        for ii,jj in [(i,j),(i+1,j),(i+1,j+1),(i,j+1)]:
            key=ii,jj
            if key not in ids:
                ids[key]=len(v)
                height=h[jj,ii]*1.38
                v.append(blade(a[jj,ii],b[jj,ii])-Y*height-Z*max(0,height*.14))
            face.append(ids[key])
        (snow if h[j,i]>.0015 else slush).append(face)
    off=len(B.v)
    B.add(v,snow,'snow',True)
    B.f.extend(tuple(idx+off for idx in face) for face in slush)
    B.indices.extend([B.slots.setdefault('slush',len(B.slots))]*len(slush))
    B.smooth.extend([True]*len(slush))
    for start,end in [(-.207,-.09),(-.116,-.057),(.012,.07),(.157,.206)]:
        path=[blade(start+(end-start)*j/24,1)-Y*.00092+Z*u(.001,.004) for j in range(25)]
        tube(path,[(.002+.011*sin(j*pi/24)**.61)*u(.64,1.24) for j in range(25)],'snow',9)
    for _ in range(33):
        x=u(-.201,.206)
        r=u(.0012,.0034)
        blob(blade(x,u(.12,.931))-Y*r,(r,r,r*1.25),'slush',6,3,.19)

def scoring():
    for i in range(SCOOP_SCORES):
        x=u(-.183,.18)
        t=u(.11,.841)
        d=u(.012,.126)
        k=u(-.018,.014)
        w=u(.00031,.00161)
        rows=[]
        for j in range(5):
            s=j/4
            p=blade(x+k*s,t+d*s)-Y*.00136
            rows.append([p-X*w*(1-s*.87),p+X*w*(1-s*.87)])
        loft(rows,R.choice(['azure','blue','azure','mist','cord']),False,False,False)

def grip_tape(z,length,m,tear):
    with local((0,0,z)):
        axial((0,0,0),Z,.0206,length,m,18)
        turns=round(length/.0196)
        # Overlapping, crooked layers of self amalgamating tape.
        for j in range(turns):
            with local((0,0,length*((j+.5)/turns-.5)),(.092,u(.142,.238),u(-.29,.289))):
                axial((0,0,0),Z,u(.021,.022),u(.014,.018),m if j%3 else 'smoke',16)
        start=V((.01,-.019,length*-.42))
        path=smooth([start,start+V((.014,-.005,-.022)),start+V((.017,-.008,-.051)),
                     start+V((tear,-.018,-.066)),start+V((tear+.011,-.021,-.105))],4)
        if z<1:
            path=[start+(p-start)*.711+Y*.001 for p in path]
        tag_ends(path,m,z)

def needle():
    with piece('AC_needle') as bat:
        rod((-.015,-.087,-.041),(.069,-.087,.063),.0025,'ink',7)
        rod((.045,-.087,.033),(.069,-.087,.063),.0027,'red',7)
        axial((-.012,-.087,-.038),Y,.006,.003,'pewter',8)
    pivot=T@V((0,-.087,-.023))
    ob=bat.ob
    ob.data.transform(Matrix.Translation(-pivot))
    ob.location=pivot
    a,b,c,d=base.SAG
    # A moving-iron movement lags the interruption in the lamp circuit.
    keys=[(-1,.01),(10,.027),(16,.013),(26,-.036),(37,.014),(48,.002),(55,-.034),
          (61,0),(a-2,-.04),(a,-.382),(b,-.79),(c-2,-.597),(c,-.31),(c+2,-.52),
          (d,-.26),(d+4,.084),(d+8,-.034),(d+12,.02),(99,-.016),(107,-.047),(121,.011)]
    for f,v in keys:
        ob.rotation_euler.y=v
        ob.keyframe_insert(data_path='rotation_euler',index=1,frame=f)
    ob.animation_data.action.name='FEED_Load_dip'

def tag_ends(path,m,z):
    with piece('Grip_tear') as bat:
        rows=[]
        for i,p in enumerate(path):
            a=.89*sin(.52*i+z)
            w=.0081*(1-i*.024)
            v=V((cos(a),sin(a),.19))*w
            rows.append([p-v,p+v,p+v-Y*.0013,p-v-Y*.0013])
        loft(rows,m,True)
        q=path[-1]
        for j in range(3):
            rod(q+X*(j-1)*.002,q+V((.015+j*.002,-.004*j,-.021+j*.007)),.0013,m,4)
    top=(T@path[0]).z
    phase=z*8
    def billow(v):
        t=min(1,max(0,(top-v.z-.007)/.11))
        return v+V((.044*t**1.2,.009*t,.026*t*t))
    def curl(v):
        t=min(1,max(0,(top-v.z-.006)/.109))
        return v+V((.016*t**1.8,.042*t,-.01*t))
    samples=range(-2,125,2)
    motion_basis(bat.ob,'Gust',billow,
        [(f,.232*sin(.51*f+phase)+.81*gust(f-z)+.125*cos(.211*f)) for f in samples])
    motion_basis(bat.ob,'Curl',curl,
        [(f,.35*sin(f*.43+phase)+.23*sin(f*.69+z)+.26*gust(f-2)) for f in samples])

def leash():
    with piece('Wrist_loop') as bat:
        pts=smooth([(-.074,-.011,1.59),(-.102,-.01,1.541),(-.121,-.042,1.397),(-.106,-.038,1.351),
                    (-.077,-.015,1.399),(-.082,-.019,1.527),(-.074,-.011,1.59)],8)
        tube(pts,.0043,'red',7)
        for i in range(2,47,3):
            band(pts[i],(pts[i+1]-pts[i-1]).normalized(),.0046,.005,'ink')
        band((-.087,-.017,1.532),Z,.013,.023,'tar')
    upper=(T@V((-.074,-.011,1.59))).z
    def sway(v):
        t=min(1,max(0,(upper-v.z-.006)/.233))
        return v+V((.059*t,-.015*t,.016*t*t))
    def flutter(v):
        t=min(1,max(0,(upper-v.z-.006)/.233))
        return v+V((.014*t,.06*t,.007*t*t))
    samples=range(-2,125,2)
    motion_basis(bat.ob,'Crosswind',sway,
        [(f,.074+.288*sin(.32*f)+.17*cos(.158*f)+.64*gust(f-2)) for f in samples])
    motion_basis(bat.ob,'Peel',flutter,
        [(f,.34*sin(f*.31+2)+.18*sin(f*.49+1)+.29*gust(f-2)) for f in samples])

def shovel_handle():
    # Shaft rests behind the bowl, with a keyed bolt through the raised socket.
    rod((0,.006,.332),(0,.006,1.46),.0189,'ash',20)
    tube([(0,.006,.305),(0,.006,.39),(0,.006,.423),(0,.006,.469),(0,.006,.482)],
         [.04,.033,.029,.029,.026],'blue',18)
    for k in [-1,1]:
        tube([(0,0,.435),(.022*k,.003,.341),(.052*k,.028,.302)],[.016,.012,.003],'azure',8)
        bolt(k*.037,-.009,.328,.006,'zinc')
    band((0,.006,.465),Z,.031,.021,'zinc')
    bolt(0,-.025,.46,.006)
    with local((0,.006,0)):
        grip_tape(.77,.178,'lead',.031)
        grip_tape(1.303,.128,'oldwrap',.041)
        for j in range(44):
            a=u(-pi,0); h=u(.502,1.38)
            x=.0188*cos(a); y=.0188*sin(a)
            flat([(x-.00069,y,h),(x+.00083,y,h+.011),(x+.0012,y,h+u(.015,.115))],R.choice(['tannin','gum','ash']))
        axial((0,0,1.092),Z,.0197,.051,'paper',16)
        text((0,-.02,1.1),'17',.022,'ink')
        axial((0,0,1.081),Z,.0202,.006,'red',16)
        tube([(0,0,z) for z in (1.372,1.382,1.456,1.471,1.487)],
             [.022,.026,.028,.026,.017],'blue',18)
        band((0,0,1.392),Z,.0264,.019,'zinc')
        bolt(0,-.027,1.421,.005)
        for k in (-1,1):
            path=smooth([(k*.009,0,1.448),(k*.036,0,1.484),(k*.071,0,1.537),
                         (k*.079,0,1.574),(k*.075,0,1.609),(k*.059,0,1.62)],4)
            tube(path,[.015+.005*cos(j*.23) for j in range(len(path))],'blue',12)
            axial((.073*k,0,1.62),X,.022,.019,'azure',14)
            bolt(k*.076,-.014,1.61,.004)
        axial((0,0,1.62),X,.018,.138,'tar',18)
        for k in range(12):
            axial((.012*k-.066,0,1.62),X,.0198,.006,'cord',12)
        cap(.016,0,1.635,.12,.027,.011)
        leash()

def shovel():
    with local(SHOVEL_ORIGIN,SHOVEL_TILT):
        with piece('Scoop'):
            blade_panel()
            toe()
            scoring()
            repair()
        with piece('Caked_powder'):
            scoop_snow()
        with piece('Shaft'):
            shovel_handle()


# -------- Cable supports and wind animation

def saddle(x,y,z,r,broken=False,m='zinc'):
    # Two-hole stamped half saddle with spacer reaching the wall.
    with local((x,y,z)):
        box((0,-y*.5+r*.43,0),(r*3.27,-y-r*.71+.008,.032),'pewter',.002)
        for k in (-1,1):
            if broken and k==1: continue
            box((1.4*r*k,r*.68,0),(r*1.09,.009,.024),m)
            bolt(1.43*r*k,r*.68-.006,0,min(r*.31,.005))
        rows=[]
        for j in range(13 if not broken else 11):
            a=pi*(.84+1.31*j/12)
            v=V((cos(a),sin(a),0))*(r+.001)
            if broken and j>8: v+=V((.008,-.006,0))*(j-8)
            rows.append([v-Z*.012,v+Z*.012,v+Z*.012+v.normalized()*.003,v-Z*.012+v.normalized()*.003])
        loft(rows,m,False)

def gust(t):
    return sum(a*exp(-.5*((t-peak)/5.7)**2) for a,peak in zip((.76,1.,.83),base.GUSTS))

def motion_basis(ob,name,deform,keys):
    if not ob.data.shape_keys:
        ob.shape_key_add(name='Rest')
        ob.data.shape_keys.name=ob.name+'_Keys'
    key=ob.shape_key_add(name=name,from_mix=False)
    key.slider_min=-2
    key.slider_max=2
    for vert,point in zip(ob.data.vertices,key.data):
        point.co=deform(vert.co.copy())
    for f,value in keys:
        key.value=value
        key.keyframe_insert(data_path='value',frame=f)
    ob.data.shape_keys.animation_data.action.name=ob.name+'_Action'

def loose_line(start,end):
    y=-.125
    a,b=start,end
    mid=(a+b)/2
    low=.368
    with piece('Pendulum') as assembly:
        path=smooth([(a,y,1.014),(a,y,.919),(a+.002,-.189,.705),
                     (a+.034,-.203,.514),(a+.164,-.21,.416),
                     (mid,-.219,low),(b-.145,-.198,.424),
                     (b-.041,-.186,.519),(b,-.181,.743),(b,y,.941),(b,y,1.015)],6)
        tube(path,.017,'lead',12)
        # Two faded diagonal caution wraps catch the grazing winter fill.
        for k in (15,35):
            for j in range(7):
                p=path[k].lerp(path[k+1],.14*j)
                axis=(path[k+1]-path[k]).normalized()
                axial(p,axis,.0189,.009,'paper' if j in (0,1,4) else 'amber' if k==15 else 'tar',9)
        # Chalk labelling by the field splice, facing outwards.
        for j in range(18):
            p=path[26].lerp(path[28],j/18)-Y*.017
            box(p,(.002 if j%4 else .005,.0016,.009 if j%3 else .004),'gum',0,(0,.12,0))
        for j,k in enumerate([13,14,21,24,25,34,43,48,49]):
            axis=(path[k+1]-path[k-1]).normalized()
            band(path[k],axis,.0195,.017,['amber','amber','tar','red','red','smoke','tin','paper','paper'][j])
        p=path[29]
        band(p,(path[30]-path[28]).normalized(),.021,.064,'red')
        for j in [-1,1]:
            axial(p+X*.026*j,X,.022,.006,'tar')
    def weight(v): return min(1,max(0,(.912-v.z)/(.912-low)))
    def sideways(v):
        w=weight(v)
        return v+V((.119*w**1.35,0,w*(.012+.021*(v.x-mid))))
    def wall(v):
        w=weight(v)
        return v+V((.006*w,.1895*w**1.77,.009*w))
    def wobble(v):
        w=weight(v)
        return v+V((.024*w*(v.x-mid),.126*w*(v.x-mid),.066*w*(v.x-mid)))
    # Clamp both ends. Solve one scalar sag correction at each frame so
    # that large swings don't stretch the cable. Only shape keys are saved.
    import numpy as np
    times=range(-2,125)
    modes=[('Downwind',sideways,lambda f:.066+.43*sin(.221*f-.93)+.14*sin(.124*f)+.584*gust(f-3)),
           ('Contact',wall,lambda f:min(.998,.19+.233*sin(f*.239+1)+.084*cos(f*.42)+.85*gust(f-1.75))),
           ('Return twist',wobble,lambda f:.49*sin(f*.241)+.205*cos(f*.312)+.192*sin(f*.527))]
    rest=np.array(path)
    offset=np.array([[fn(p)-p for p in path] for _,fn,_ in modes])
    delta=np.array([[0.,0.,.02*weight(p)] for p in path])
    def arclen(a): return np.linalg.norm(np.diff(a,axis=0),axis=1).sum()
    goal=arclen(rest)
    keys=[]
    for f in times:
        moved=rest+sum(s*fn(f) for (_,_,fn),s in zip(modes,offset))
        lo,hi=-1.94,1.94
        for _ in range(13):
            k=(lo+hi)/2
            if arclen(moved+delta*k)>goal: lo=k
            else: hi=k
        keys.append((f,k))
    for name,fn,coeff in modes:
        motion_basis(assembly.ob,name,fn,[(f,coeff(f)) for f in times])
    motion_basis(assembly.ob,'Slack',lambda p:p+Z*.02*weight(p),keys)

def ribbon():
    # Inextensible cloth strips. Bake upstream-to-tip travelling waves in
    # material coordinates. High wind straightens the creases, lifts both tails.
    x=EX-.342
    p=V((x,-.193,EZ-.352))
    with piece('Tag_clip'):
        axial(p+Y*.011,Z,.019,.022,'red')
        box(p-Y*.022,(.024,.035,.027),'tin')
        bolt(p.x,p.y-.04,p.z,.005)
    length=RIBBON_LENGTH; sections=RIBBON_SECTIONS
    with piece('Fractured_marker') as marker,sub_seed(RIBBON_SEED):
        selvedge=[(u(-.0016,.0014),u(-.0012,.0019)) for _ in range(sections+1)]
        for part in range(2):
            steps=sections-part*4
            for j in range(steps):
                ends=[]
                for k in [j,j+1]:
                    a=p+X*(k*length/sections)-Y*.039
                    gap=.002*max(0,(k-14)/12)
                    dz=(-.026+selvedge[k][0],-gap-.0003) if not part else (gap+.0003,.026+selvedge[k][1])
                    lo,hi=dz
                    if k==steps: a-=X*(.007 if part else .002); hi-=.006
                    ends.append([a+Z*lo,a+Z*hi,a+Z*hi-Y*.001,a+Z*lo-Y*.001])
                loft(ends,'ink' if j in (3,4,7,8) else 'amber' if j<11 else 'paper' if j in (15,16,22) else 'signal',False,True,False)
            for j in range(5):
                basepoint=p+X*((steps-1)*length/sections)-Y*.039+Z*((.003+j*.0037)*(1 if part else -1))
                tube([basepoint,basepoint+V((.009,.002,u(-.002,.002))),
                      basepoint+V((u(.015,.034),.004,u(-.002,.003)))],[.0016,.0011,.0007],
                     'rust' if j%2 else 'red',5)
    origin=p-Y*.039
    def pose(f):
        rails=[]
        for part in [0,1]:
            pts=[origin.copy()]
            for i in range(sections):
                t=(i+.5)/sections
                wind=gust(f-t*2)
                split=max(0,t-.47)*1.89*part
                phase=12*t-.415*f-.65*sin(f*.23)+split*1.61
                bend=-.42+.53*wind+.28*sin(.24*f-3*t)+(.32-.14*wind)*sin(phase)+split*.69
                yaw=-.33+.19*sin(phase*.55)+.29*wind
                d=V((cos(bend)*cos(yaw),cos(bend)*sin(yaw),sin(bend)))
                pts.append(pts[-1]+d*length/sections)
            rails.append(pts)
        def deform(v):
            delta=v-origin
            t=max(0,delta.x/length)
            sect=min(sections-1,int(t*sections))
            part=int(delta.z>0)
            pts=rails[part]
            a=(.91*sin(8*t-.374*f)+.36*cos(5*t-f*.24))*t
            tan=(pts[sect+1]-pts[sect]).normalized()
            side=tan.cross(V((0,sin(a),cos(a)))).normalized()
            return pts[sect].lerp(pts[sect+1],t*sections-sect)+side.cross(tan)*delta.z-side*delta.y
        return deform
    for f in range(-2,125,3):
        motion_basis(marker.ob,'Wave_%03d'%f,pose(f),[(f-3,0),(f,1),(f+3,0)])

def returns():
    with piece('Control_loops'):
        for i in range(len(CONTROL_LEFT)):
            x=R0+CONTROL_LEFT[i]
            g=R1-CONTROL_RIGHT[i]
            r=CONTROL_RADII[i]
            y=-.067-(i%2)*.015
            z=.506+i*.059+u(-.012,.012)
            gland(x,y,1.+(x-CASES[2][0])*.027,r,stain=i<3)
            gland(g,y,.993,r,stain=i in (0,3))
            half=(g-x)/2
            # Freehand radii and staggered lows. Vertical tangents at the clips.
            a=min(.158,.87*half)
            m=CONTROL_JACKETS[i]
            sag=V((x+half+u(-.031,.031),-.119+u(-.009,.029),z))
            p=V((x,y,.839)); q=V((g,y,.848))
            path=[V((x,y,1.012)),p]
            shoulder1=V((x+a*.158,y-.009,z+.55*a))
            shoulder2=V((g-a*.168,y-.009,z+.49*a))
            path+=cubic(p,p-Z*(p.z-shoulder1.z)*.45,shoulder1+V((-.015,.004,.033)),shoulder1,8)
            path+=cubic(shoulder1,shoulder1+V((.038,-.009,-.071)),sag-X*half*.47,sag,10)
            path+=cubic(sag,sag+X*half*.511,shoulder2+V((-.036,-.011,-.058)),shoulder2,10)
            path+=cubic(shoulder2,shoulder2+V((.014,.003,.026)),q-Z*(q.z-shoulder2.z)*.43,q,8)
            if i==4:
                path=path[:2]
                path+=cubic(p,p-Z*.065,sag-X*.053,sag,16)
                path+=cubic(sag,sag+X*.064,q-Z*.087,q,16)
            path.append(V((g,y,1.006)))
            return_bows(path,i)
            tube(path,r,m,10)
            zip_tie(path,i,r,True)
            if i<3:
                with sub_seed(RETURNS_SEED+i):
                    cable_rime(path,r,[14,17,22][i],[25,22,28][i],.48)
                    weep(path,r,14,26)
            flag(x,y,.909+u(-.016,.01)+(.019,-.013,0,.013,0)[i],i+8,r)
            saddle(x,y,.852,r,i==3)
            saddle(g,y,.892,r,i==1)
            k=R.choice((12,15,22,24,27))
            band(path[k],(path[k+1]-path[k-1]).normalized(),r+.002,.026,'ink' if i%2 else 'zinc')
            with sub_seed(571+i):
                if i in (1,3,4):
                    cable_rime(path,r,11,16 if i!=4 else 20,.68)
                k=(23,26,12,12,24)[i]
                axis=(path[k+1]-path[k-1]).normalized()
                axial(path[k],axis,r+.0024,.03,['faded','paper','oldwrap','red','amber'][i],9)
        a=R0+.163; b=R1-.169
        gland(a,-.125,.994,.017,stain=True)
        gland(b,-.125,.993,.017)
        flag(b,-.136,.912,13,.018)
    loose_line(a,b)
    ribbon()


# -------- Pail, glove and spillage

def bucket_point(a,z,extra=0):
    # Buckled zinc sheet and rolled rim, dented toward the seam.
    delta=atan2(sin(a+.85),cos(a+.85))
    d=exp(-((delta/.254)**2))
    q=(z/.338)**4
    r=.131+.126*z+extra+q*(.003*cos(7*a)-.034*d)+.001*sin(16*a+z*13)
    return V((r*sin(a),-r*cos(a),z-q*(.019*d+.0026*cos(6*a))))

def iron_pail():
    with piece('Dented_zinc'),local(PAIL,(0,0,.213)):
        rows=[]
        for z,r in [(-.012,0),(.032,0),(.062,0),(.071,.004),(.084,.004),(.088,0),
                    (.178,.001),(.224,0),(.232,.003),(.238,.004),(.242,.001),
                    (.257,0),(.302,0),(.338,0),(.338,-.003),(.299,-.003),(.19,-.004)]:
            rows.append([bucket_point(i*tau/64,z,r) for i in range(64)])
        loft(rows,'zinc',True,True,False)
        for z,r,m in [(.013,.005,'pewter'),(.041,.003,'zinc'),(.078,.003,'tin'),(.239,.003,'tin'),(.338,.0058,'tin')]:
            tube([bucket_point(j*tau/64,z,.003) for j in range(65)],r,m,7,True,False)
        # Leaf of repaired sheet, overlapping the left edge.
        strip=[[bucket_point(a,z,.002) for a in [-1.19,-1.14,-1.09,-1.04]]
               for z in [.009,.072,.134,.165,.218,.271,.335]]
        loft(strip,'pewter',False,False,False)
        for j in range(7):
            a=-1.102
            p=bucket_point(a,.032+.043*j,.003)
            axial(p,V((sin(a),-cos(a),0)),.005,.009,'tin',8,False)
        for j in range(34):
            a=u(-1.55,1.62)
            z=u(.022,.29)
            h=u(.005,.049)
            w=u(.004,.028)
            flat([bucket_point(a-w,z,.003),bucket_point(a+w,z,.003),bucket_point(a+u(-.03,.094),z+h,.003)],
                 R.choice(['rust','pewter','tin','zinc','tin']))
        for j in range(27):
            a=u(-1.42,.46)
            z=u(.273,.337)
            p=bucket_point(a,z,.001)
            r=u(.002,.008)
            blob(p,(r,r,r*1.29),'slush' if j%4 else 'rust',6,4,.31,False)
        for k in (-1,1):
            with local((.166*k,0,.268),(0,0,pi/2*k)):
                box((0,0,0),(.056,.009,.076),'pewter',.004)
                bolt(0,-.005,-.021,.006)
                bolt(0,-.005,.021,.006)
                axial((0,-.012,.001),Y,.015,.021,'tar',16)
                axial((0,-.022,.001),Y,.012,.01,'zinc',12)
        cable([(-.192,0,.269),(-.195,-.051,.203),(-.171,-.133,.135),(-.111,-.16,.112),(-.05,-.172,.107),
               (.061,-.171,.111),(.123,-.149,.116),(.172,-.111,.162),(.19,-.048,.212),(.191,0,.269)],.0037,'tin',8)
        band((.008,-.172,.109),V((1,.018,.027)).normalized(),.013,.122,'tar')
        for i in range(8): axial((-.04+.014*i,-.172,.109+.00027*i),X,.014,.005,'cord',9)
        with local((-.058,-.155,.242),(0,.04,-.376)):
            badge(0,0,0,.141,.061,'GRIT',.042,'amber','ink',-.06)
        # A crescent of wind-drift on the uphill rim.
        for j in range(20):
            a=u(-1.55,-.86)
            p=bucket_point(a,.339)
            r=u(.005,.015)
            blob(p,(r,r*.9,r),'snow',7,5,.24)

def glove():
    with piece('Left_gauntlet'),local(PAIL,(0,0,.738)):
        # Cross-section at the palm around a rolled rim. Cuff falls into the salt.
        profile=[(-.032,.292,.058,.024),(-.069,.328,.056,.022),
                 (-.113,.352,.048,.021),(-.148,.354,.046,.021),
                 (-.172,.348,.049,.02),(-.193,.334,.053,.019),
                 (-.199,.311,.056,.018),(-.196,.282,.054,.016),
                 (-.187,.267,.048,.013)]
        rows=[]
        for j,(y,z,w,d) in enumerate(profile):
            dy=profile[min(j+1,8)][0]-profile[max(j-1,0)][0]
            dz=profile[min(j+1,8)][1]-profile[max(j-1,0)][1]
            b=V((0,dz,-dy)).normalized()
            rows.append([V((.008*sin(.61*j),y,z))+X*(w*cos(tau*i/20))+b*(d*sin(tau*i/20)*u(.8,1.15)) for i in range(20)])
        loft(rows[:4],'knit')
        loft(rows[3:],'hide')
        glove_wear(rows)
        for k in (0,10): tube([row[k] for row in rows[1:]],.0021,'tannin',6)
        for j in range(10):
            v=rows[2][j].lerp(rows[3][j],.49)
            rod(v,v.lerp(rows[3][j],.26),.001,'paper',5)
        for j in range(4):
            x=(j-1.5)*.0243-.006
            t=(.064,.085,.076,.052)[j]
            r=(.012,.013,.012,.0105)[j]
            q=(-.003,.008,.011,.019)[j]
            pts=smooth([(x,-.19,.279),(x,-.187,.26),(x+.002,-.191,.251-t*.23),
                        (x+q*.53,-.188,.259-t*.69),(x+q,-.175,.259-t)],3)
            tube(pts,[r*(1+.13*cos(k*1.6)-.13*k/len(pts)) for k in range(len(pts))],'hide',10)
            tube(pts[-5:],[r*.93,r*1.09,r*1.04,r*.92,r*.63],'smoke',10)
            blob(pts[-1],(r*.78,r*.8,r*.79),'smoke',9,4,.091)
            tube([p+X*r*.88 for p in pts[1:-3]],.00115,'gum',5)
            for k in (3,6):
                v=pts[k]-Y*r*.93
                rod(v-X*.006,v+X*.006+Z*.001,.0011,'tannin',5)
        cable([(-.033,-.181,.332),(-.058,-.186,.308),(-.067,-.18,.291),(-.071,-.178,.264)],.016,'hide')
        tube([(-.071,-.178,.279),(-.073,-.171,.267),(-.069,-.159,.257)],[.0163,.016,.01],'smoke',10)
        with local((-.002,-.215,.309),(-.041,.08,0)):
            box((0,.002,0),(.077,.009,.024),'rust',.004)
            box((0,-.003,0),(.052,.004,.016),'gum')
            for k in range(6): box((-.021+k*.008,-.005,0),(.005,.001,.002),'paper',0)
        for _ in range(25):
            r=u(.001,.005)
            blob((u(-.044,.041),u(-.168,-.083),u(.368,.373)),(r,r*.8,r*.73),'snow',6,4,.217)

def brine():
    # Dried salt is streaked under the rim, waxed zinc is left exposed on
    # the convex ribs. Scuffs follow each rolling seam.
    with piece('Salt_bloom'),local(PAIL,(0,0,.213)),sub_seed(BRINE_SEED):
        for a in [-1.42,-1.17,-.829,-.71,-.594,-.413,.074,.248,1.118]:
            for k in range(4):
                length=u(.032,.146) if k==0 else u(.01,.063)
                da=a+u(-.047,.047)
                rows=[]
                for b in range(13):
                    t=b/12
                    z=.336-t*length
                    da+=u(-.012,.013)
                    ww=u(.006,.042)*(1-.85*t)
                    rows.append([bucket_point(da-w,z,.002) for w in (-ww,ww)])
                loft(rows,R.choice(['gum','slush','pewter','tannin']),False,False,False)
        for z in [.043,.094,.224,.258]:
            for i in range(12):
                a=u(-1.54,1.14)
                t=u(.03,.23)
                dz=u(.001,.008)
                loft([[bucket_point(a+t*f,z+i*dz*(1-f)*u(.69,1.39),.002) for i in [-1,1]] for f in [0,.33,.66,1]],R.choice(['pewter','tin','rust']),False,False,False)
        # Thin remnants of a painted stripe worn by the swinging handle.
        for i in range(41):
            a=u(-1.35,1.23)
            d=u(.018,.17)
            zz=u(.045,.056)
            loft([[bucket_point(a+d*j/4,zz-u(-.004,.003),.0017),
                   bucket_point(a+d*j/4,.069-u(-.002,.004),.0017)] for j in range(5)],R.choice(['red','knit','rust']),False,False,False)
        # Snow wedged in the recesses of the footring.
        for i in range(49):
            a=u(-1.351,1.049)
            p=bucket_point(a,.012,.005)
            r=u(.004,.014)*max(.27,.66+.42*sin(9*a))
            blob(p,(r*1.32,r,r*.88),'snow' if i%4 else 'slush',6,3,.21)
        for i in range(12):
            a=u(-.92,.06)
            p=bucket_point(a,.336,.006)
            if i%3==0: icicle(*p,u(.016,.044),u(.002,.004))
            blob(p,(.008,.005,.003),'slush',7,3,.23)
        for a in [-.64,.137]:
            p=bucket_point(a,.19,.005)
            axial(p,V((sin(a),-cos(a),0)),.006,.036,'pewter',8,False)

def glove_wear(rows):
    # Raised stitching and overlapping leather around the knuckles.
    with sub_seed(GLOVE_SEED):
        for a in [1,3,6,8]:
            path=[rows[j][a]+V((.0008,-.0012,.0012)) for j in range(3,9)]
            tube(path,.0017,'tannin',6)
            for p,q in zip(path,path[1:]):
                for i in [0,1]:
                    v=p.lerp(q,i*.51)
                    rod(v+V((0,-.0017,.0005)),v.lerp(q,.32)+V((0,-.0017,.0005)),.0009,'paper',5)
        for k in [0,1,2]:
            p=V((-.034+.025*k,-.209,.28))
            a=p+V((-.005,-.003,-.011))
            b=p+V((.008,-.003,.012))
            tube([a,p-Y*.004,b],[.001,.0023,.0008],'tannin',6)
        for j in range(34):
            x=u(-.034,.031)
            p=V((x,-.217,.312+u(-.009,.008)))
            blob(p,(u(.001,.004),.0019,.0018),'oil' if j%3 else 'gum',5,3,.31)
        for x in [-.032,.033]:
            for t in [-1,0,1]:
                box((x,-.221,.308+.005*t),(.006,.001,.0016),'paper',0)
        for i in range(9):
            q=u(.002,.004)
            blob((u(-.03,.039),-.215,u(.315,.327)),(q,q*.9,q),'slush',6,4,.29)

def grit_extra():
    with piece('Crushed_grit'),local(PAIL),sub_seed(GRIT_SEED):
        for j in range(FINE_SPILL):
            ang=u(-1.51,.88)
            rr=u(.156,.43)
            dx=rr*cos(ang)
            dy=max(-.191,rr*sin(ang))
            if dy<-.19: dy+=u(0,.131)
            if abs(dy)<.117 and dx<.156: dx=.167+u(0,.144)
            r=u(.0015,.0061)
            dy=-.028+.121*((dy+.191)/.534)
            dx=min(.427,dx)
            blob((dx,dy,apron_height(dx,dy)+r*.33),(r,r*u(.6,1.3),r*u(.61,1.05)),
                 R.choice(['gum','paper','slush','tannin','smoke']),5,3,.32,False)
        # Three short lengths dropped on the drift. Survey the local
        # profile at 16 stations so both cut ends stay in the snow.
        waste=[
            ([(.161,-.175),(.213,-.193),(.242,-.183),(.275,-.171)],
             [158,158,158,157,155,154,151,149,148,145,142,138,134,130,127,125]),
            ([(.319,-.167),(.357,-.145),(.409,-.144),(.458,-.171)],
             [112,109,105,99,93,88,78,68,57,47,40,40,44,52,62,66]),
            ([(.436,-.11),(.469,-.127),(.511,-.114),(.547,-.081)],
             [32,32,33,34,35,39,45,49,51,51,49,44,37,35,36,38])]
        for i in range(OFFCUTS):
            plan,heights=waste[i]
            path=smooth([(x,y,0) for x,y in plan],5)
            for j,p in enumerate(path):
                p.z=heights[j]*.001+.0038+.002*sin(j*.61)
            for j in range(1,15):
                p=path[j]
                if i!=1 or j<8:
                    for k in range(3):
                        q=p+V((u(-.008,.008),u(-.013,.024),u(-.005,.001)))
                        q.y=max(q.y,-.196)
                        r=u(.002,.006)
                        blob(q,(r,r,r),R.choice(['paper','gum','slush','tannin']),5,3,.29,False)
            tube(path,.0071,['red','tar','sage'][i],8)
            for j in [0,-1]:
                p=path[j]
                v=(p-path[1 if j==0 else -2]).normalized()
                rod(p,p+v*.005,.004,'paper',8)
                for k in range(3):
                    q=p+v*u(.008,.025)+Y*u(-.007,.007)+Z*u(-.001,.005)
                    rod(p+v*.002,q,.00091,'copper',5)

def grit():
    with piece('Salt'),local(PAIL):
        blob((0,0,.252),(.152,.148,.063),'gum',32,9,.085)
        for j in range(PAIL_GRIT):
            r=u(.003,.014)
            a=u(0,tau); q=.139*sqrt(R.random())
            v=V((q*cos(a),q*sin(a),.315-.031*(q/.139)**2+u(-.004,.009)))
            blob(v,(r,r*.92,r*.92),R.choice(['gum','ash','paper','gum','tannin','slush']),6,3,.35,False)
        for j in range(COARSE_SPILL):
            x=u(.13,.414); y=u(-.029,.089)
            if x<.164 and abs(y)<.098: x+=.044
            r=u(.002,.011)
            blob((x,y,apron_height(x,y)+r*.51),(r,r*.78,r*.83),R.choice(['paper','gum','tannin','ash','slush','gum']),6,3,.28,False)

    grit_extra()
    brine()


# -------- Wall conduits and tool storage

def clamp_rail(x,y,z,w):
    box((x,y/2+.006,z),(w,-y+.015,.041),'pewter',.003)
    box((x,y-.005,z),(w-.019,.012,.024),'tar')
    for j in range(round(w/.065)):
        box((x-w*.5+.032+j*.065,y-.012,z),(.033,.005,.012),'zinc',.002)
    for j in (-1,1):
        bolt(x+(w*.5-.017)*j,y-.009,z,.007)
    cap(x,y*.5,z+.021,w,-y+.009,.018)

def ferrule(x,y,z,r,m):
    with local((x,y,z)):
        axial((0,0,0),Z,r*1.16,.051,m,12)
        axial((0,0,.009),Z,r*1.29,.017,'pewter',8,False)
        for j in [-1,1]:
            band((0,0,j*.021),Z,r*1.21,.009,'zinc')
        bolt(0,-r*1.16,-.011,.0046,'rust' if r>.02 else 'tin')

def upstand():
    # Six different generations of armour, each dog-legs from the incoming
    # duct to the cabinet glands. Evidence of a missing support under Q1.
    specs=[(-.276,.024,'zinc',-.128),(-.168,.021,'pewter',-.107),
           (-.081,.015,'sage',-.087),(.009,.028,'smoke',-.143),
           (.119,.017,'cord',-.091),(.234,.022,'zinc',-.074)]
    cx=CASES[0][0]
    with piece('Risers'):
        clamp_rail(cx-.042,-.038,1.061,.686)
        clamp_rail(cx-.082,-.039,.413,.716)
        for i,(off,r,m,y) in enumerate(specs):
            x=cx+off
            bottom=1.228+off*.009
            pg=x-.082+.007*i
            z=.613+i*.021
            path=[(pg,y,-.024),(pg,y,z-.06)]
            path+=cubic(path[-1],(pg,y,z+.037),(x,y,z+.058),(x,y,z+.134),9)
            path.append((x,y,bottom+.023))
            tube(path,r,m,12)
            gland(x,y,bottom,r,stain=i in [0,2,3,5])
            for t in ((1.061,x),(.411,pg)):
                saddle(t[1],y,t[0],r,i in [2,4] and t[0]==1.061)
            ferrule(x,y,u(.871,.997),r,'copper' if i in (1,4) else 'zinc')
            if i in [1,2,4]:
                band((pg,y,.516+i*.012),Z,r+.002,.041,'amber' if i==4 else 'red')
                axial((pg,y,.512+i*.012),Z,r+.0023,.006,'ink')
            if i==3:
                for k in range(22):
                    q=k/21
                    v=V((pg,y,.468+q*.178))
                    axial(v,Z,r+.002,.004,'cord',10)
        # Smaller, patched external ground run and bus.
        earthbar(cx-.039,-.195,.826,.553)
        for j in (-1,1):
            x=cx-.039+j*.248
            box((x,-.093,.827),(.029,.198,.024),'pewter')
        braid([(cx-.299,-.203,.826),(cx-.372,-.229,.858),
               (cx-.399,-.21,1.068),(cx-.358,-.174,1.185),(cx-.283,-.214,1.228)],.022)
        braid([(cx+.171,-.205,.826),(cx+.078,-.217,.768),(cx+.061,-.146,.629),
               (cx+.127,-.123,.418),(cx+.125,-.12,.308)],.018)
        rod((cx+.125,-.118,.32),(cx+.125,-.13,-.022),.015,'copper')
        cap(cx-.112,-.191,.844,.267,.024,.018)
        for i in range(3): icicle(cx-.203+i*.032,-.199,.844,u(.048,.093),u(.004,.009))

def overhead():
    with piece('Head_conduits'):
        # Independent service elbows disappearing through backplate.
        for i in range(SLEEVE_COUNT):
            x=CASES[0][0]-.272+.085*i
            y=-.096
            z=2.689+.098*i
            r=[.022,.021,.015][i]
            path=[(x,y,2.151),(x,y,z-.075)]
            path+=cubic(path[-1],(x,y,z-.025),(x,y*.51,z),(x,.014,z),8)
            tube(path,r,['pewter','zinc','smoke'][i],12)
            axial((x,-.011,z),Y,r*1.97,.031,'pewter')
            axial((x,-.029,z),Y,r*1.41,.015,'zinc',8,False)
            gland(x,y,2.168,r,True)
            saddle(x,y,2.363,r,i==1)
            saddle(x,y,2.567,r)
            ferrule(x,y,2.46+i*.015,r,'zinc' if i else 'rust')
        # Feed-throughs from the old incoming breaker to the newer isolator.
        for i in range(3):
            x=CASES[0][0]+.033+i*.089
            g=CASES[1][0]+.124-i*.115
            r=[.021,.012,.017][i]
            y=-.078-.032*(i%2)
            h=2.744-.131*i
            pts=[(x,y,2.14),(x,y,h-.093)]
            pts+=cubic(pts[-1],(x,y,h-.03),(x+.041,y,h),(x+.101,y,h),7)
            pts+=[(g-.103,y,h)]
            pts+=cubic(pts[-1],(g-.047,y,h),(g,y,h-.035),(g,y,h-.101),7)
            pts+=[(g,y,2.26)]
            tube(pts,r,['zinc','smoke','pewter'][i],11)
            gland(x,y,2.165,r,True)
            gland(g,y,2.282,r,True)
            saddle(x,y,2.321,r,i==0)
            saddle(g,y,2.371,r)
            ferrule(x,y,2.249,r,'zinc')
            mid=(x+g)/2
            with local((mid,0,h),(0,pi/2,0)):
                saddle(0,y,0,r,i==1)
            if i!=2:
                for k in [-1,1]:
                    band((mid+.105*k,y,h),X,r*1.21,.062,'pewter')
                cap(mid-.043,y,h+r,g-x-.184,.045,.029)
                for j in range(2):
                    icicle(mid+.049+j*.019,y-r,h+.01,u(.043,.094),u(.005,.01))
        # Perished, corrugated auxiliary signal conduit over the isolator.
        p=smooth([(-1.989,-.089,2.253),(-1.952,-.147,2.393),(-1.976,-.171,2.514),
                  (-2.179,-.153,2.542),(-2.388,-.191,2.467),(-2.482,-.176,2.291),(-2.48,-.16,2.159)],10)
        tube(p,.012,'cord',10)
        for j in range(2,len(p)-1):
            axial(p[j],(p[j+1]-p[j-1]).normalized(),.0143,.007,'tar',9)
        gland(-2.48,-.16,2.17,.012,True)
        gland(-1.989,-.089,2.278,.012,True)
        box((-2.27,-.146,2.514),(.021,.071,.028),'pewter',.003)
        bolt(-2.27,-.183,2.514,.006)
        for q in [-.019,.022]: axial((-2.273+q,-.162,2.52),X,.0161,.013,'paper')
    # Isolator return runs around the LH side of the shovel yoke.
    with piece('Control_drop'):
        for i in range(2):
            x=-2.268+.061*i; z=1.633-.054*i
            m='pewter' if i else 'tar'
            r=.012+i*.002
            p=[(x,-.104,1.745),(x,-.104,z+.047)]
            p+=cubic(p[-1],(x,-.104,z+.017),(x-.019,-.104,z),(x-.046,-.104,z),6)
            p.append((-2.467,-.104,z))
            tube(p,r,m)
            gland(x,-.104,1.716,r)
            axial((-2.431,-.104,z),X,r*1.47,.037,'zinc',8,False)
            with local((-2.351,0,z),(0,pi/2,0)): saddle(0,-.104,0,r)

def crossover():
    # Signal drop behind entry boot bank, grounded to both junction boxes.
    with piece('Telemetry'):
        clamp_rail(2.628,-.018,1.841,.889)
        for i in range(5):
            x=[2.239,2.305,2.522,2.584,2.951][i]
            z=[1.61,1.607,1.61,1.61,1.469][i]
            y=-.053
            r=[.0135,.018,.012,.015,.017][i]
            end=x+(.097 if i<2 else -.022 if i==4 else .071)
            path=[(x,y,z-.03),(x,y,1.824)]
            path+=cubic(path[-1],(x,y,1.923),(end,y,1.962),(end,y,2.086),9)
            path+=[(end,y,2.314)]
            tube(path,r,['zinc','cord','smoke','zinc','pewter'][i])
            saddle(x,y,1.845,r)
            saddle(end,y,2.169,r)
            gland(x,y,z,r,True)
            gland(end,y,2.284,r)
            ferrule(x,y,1.717-i*.008,r,'pewter')
        # Unistrut and thin horizontal crossfeeds behind the inner return.
        for j in range(2):
            x=2.939+j*.074
            r=.017-j*.004
            z=1.48-.009*j
            path=smooth([(2.643,-.088,1.487-.054*j),(2.72,-.088,1.491-.054*j),
                         (2.761,-.084,1.547-.05*j),(2.848,-.089,1.578-.012*j),
                         (x,-.122,1.574-.02*j),(x,-.124,z-.038)],5)
            tube(path,r,'tar' if j else 'smoke')
            gland(x,-.123,z,r,True)
        cap(2.562,-.028,1.859,.54,.03,.012)

def spanner():
    # Ring end hung on peg, polished open jaw with one scarred cheek.
    ring((0,0,0),Y,.024,.0072,'tin',24,9)
    ring((0,-.004,0),Y,.021,.002,'pewter',24,6)
    box((0,0,-.126),(.026,.014,.21),'zinc',.006)
    box((0,-.007,-.132),(.013,.002,.162),'pewter',.001)
    box((0,0,-.106),(.031,.018,.115),'red',.006)
    for i in range(9):
        box((0,-.009,-.064-.0101*i),(.026,.004,.003),'oxide',.001)
    with local((0,0,-.229),(0,.28,0)):
        tube([(0,0,.014),(0,0,-.011)],[.018,.024],'zinc',10)
        for k in [-1,1]:
            cable([(0,0,.002),(.02*k,0,-.011),(.026*k,0,-.028),(.023*k,0,-.046)],.009,'tin',9)
        box((0,-.02,-.008),(.025,.004,.008),'pewter')
    for k in range(16):
        x=u(-.012,.011)
        box((x,-.01,u(-.154,-.07)),(.003,.001,u(.004,.017)),'rust',0,(0,u(-1,.4),0))

def brush():
    ring((0,0,-.003),Y,.023,.005,'copper',22)
    axial((0,0,-.042),Z,.008,.04,'pewter',9)
    tube([(0,0,-z) for z in [.04,.055,.088,.174,.203,.221]],
         [.011,.022,.018,.017,.024,.027],'ash',14)
    for j in range(4): axial((0,0,-.063-.013*j),Z,.022,.005,'rust')
    box((0,0,-.283),(.059,.038,.174),'ash',.009)
    box((.031,0,-.286),(.023,.049,.162),'drab',.007)
    box((-.003,-.02,-.285),(.021,.004,.112),'gum',.002)
    for k in [-1,1]: bolt(.014,-.024,-.283+.063*k,.005)
    for j in range(BRUSH_TUFT_ROWS):
        with local((.037,0,-.217-.0117*j),(0,(j-6)*.034,0)):
            root=u(.037,.056)
            for k in range(5):
                y=-.018+.009*k
                v=V((0,y,0))
                tail=V((root,y*1.4,u(-.005,.005)))
                tube([v,v.lerp(tail,.69),tail],[.006,.0068,.0048],R.choice(['tannin','gum','smoke','ash']),6)
                for q in range(4):
                    t=tail+V((u(.001,.017),u(-.006,.006),u(-.006,.005)))
                    rod(v,t,.00135,R.choice(['tannin','gum','ash','paper','ink']),4)
    for j in range(13):
        r=u(.003,.01)
        blob((u(-.014,.085),u(-.019,.018),-.202),(r,r,r),'snow',6,4,.231)

def tool_hooks():
    x=base.SHOVEL[0]-.285
    y=-.133
    z=1.092
    with piece('Tool_rack'),local((x,0,z)):
        box((.021,-.012,0),(.281,.042,.103),'rust',.004)
        box((.024,-.034,-.006),(.266,.014,.071),'pewter',.003)
        for k in [-1,1]:
            bolt(.025+k*.117,-.041,.014,.008)
            bolt(.025+k*.117,-.041,-.021,.007,'rust')
            q=k*.072-.012
            axial((q,-.042,-.009),Y,.026,.024,'rust',8,False)
            cable([(q,-.039,-.01),(q,-.082,-.009),(q,-.129,-.012),
                   (q-.003,-.156,0),(q-.006,-.167,.027)],.008,'pewter',9)
            blob((q-.006,-.167,.027),(.011,.011,.012),'rust',8,4,.091)
        cap(-.041,-.023,.051,.139,.044,.023)
        icicle(-.099,-.037,.046,.083,.009)
    for j,(name,make) in enumerate([('Ring_spanner',spanner),('Bench_brush',brush)]):
        p=V((x+(.060 if j else -.084),y,z-.026))
        with piece(name) as batch,local(p,(-.018,0,.12 if j else -.17)):
            make()
        ob=batch.ob
        ob.data.transform(Matrix.Translation(-p))
        ob.location=p
        for f in range(-3,127,3):
            t=f-2*j
            ob.rotation_euler.y=-(.043+.032*sin(t*.278)+.102*gust(t-3))*(.51+.44*j)
            ob.rotation_euler.z=(.13+.166*j)*sin(.216*t+1.3)*(.49+.48*gust(t))
            ob.keyframe_insert(data_path='rotation_euler',frame=f)
        ob.animation_data.action.name='FEED_Hook_'+name


# -------- Maintenance, field repairs and glaze

def jumper():
    # A weather plug runs down to the replacement pull elbow, in front of
    # the chipped clasp. Flex is open at the bottom for a drip loop.
    x,z,w,h,d,a,m=CASES[3]
    s=V((x+.047,-d-.081,z+.084))
    with piece('Patch_lead'),sub_seed(PATCH_SEED):
        with local(s):
            tube([(0,y,0) for y in [.026,.006,-.009,-.049,-.064,-.069]],
                 [.029,.035,.036,.032,.023,.016],'red',20)
            for j in range(3):
                band((0,-.009-.013*j,0),Y,.037-.001*j,.007,'knit')
            axial((0,.002,0),Y,.037,.009,'tin',20)
            for k in [-1,1]:
                box((.029*k,-.021,.005),(.011,.042,.013),'oxide',.003)
            axial((0,-.067,0),Y,.022,.018,'zinc',8,False)
            axial((0,-.078,0),Y,.016,.015,'tar')
            for j in range(4):
                axial((0,-.083-.005*j,0),Y,.015-.001*j,.003,'smoke')
        x=R1-.064
        q=V((x,-.119,1.04))
        path=[s-Y*.083,s-Y*.099]
        path+=cubic(path[-1],s-Y*.142,s+V((.038,-.136,-.066)),s+V((.062,-.127,-.108)),12)
        path+=cubic(path[-1],(3.139,-.375,1.071),(3.157,-.299,.954),(x,-.259,.963),15)
        path+=cubic(path[-1],(x+.044,-.221,.975),(x,-.202,1.04),q,13)
        tube(path,.0096,'cord',10)
        for j in (6,8,11,26):
            band(path[j],(path[j+1]-path[j-1]).normalized(),.0116,.009,'tar' if j!=26 else 'paper')
        axial(q,Y,.023,.043,'pewter',8,False)
        band(q-Y*.023,Y,.019,.012,'tin')
        axial(q-Y*.036,Y,.014,.022,'oil')
        weep(path,.01,19,30)

def field_stamps():
    with sub_seed(LABELS_SEED):
        for i,(x,z,w,h,d,a,m) in enumerate(CASES):
            with piece("Commissioning_"+str(i)),local((x,-d-.014,z),(0,a,0)):
                if i==0:
                    with local((-.16,0,-.407),(0,.026,0)):
                        box((0,0,0),(.26,.002,.043),'gum',.0005)
                        box((-.074,-.0012,0),(.097,.001,.038),'knit',0)
                        text((-.074,-.002,0),'FUSES',.021)
                        for k in range(5):
                            p=-.012+k*.029
                            box((p,-.002,0),(.026,.001,.031),'paper',0)
                        text((.047,-.0027,0),'1    2    3    4    5',.021,'ink')
                    badge(.118,0,-.392,.192,.032,'50 Hz   |   80 A',.019,'paper','ink',.036)
                    # Overlapping annual punch seals, the top punched through.
                    for dx,dz,m in [(.238,.337,'gum'),(.259,.361,'sage')]:
                        axial((dx,-.001 if m=="gum" else -.002,dz),Y,.044,.0014,m,28)
                    with local((.26,-.0032,.361),(0,-.19,0)):
                        ring((0,0,0),Y,.036,.0011,'paper',24,4)
                        text((0,-.001,.008),'24',.028)
                        text((0,-.001,-.011),'TEST',.015)
                        for k in range(12):
                            axial((.03*sin(k*pi/6),-.001,.03*cos(k*pi/6)),Y,.003 if k!=3 else .005,.0018,'ink' if k==3 else 'paper',8)
                    # Scuffed emergency stop direction stencil.
                    for j in range(3):
                        with local((.268,0,-.131+.032*j)):
                            flat([(-.016,0,-.008),(0,0,.008),(.016,0,-.008),(.016,0,.002),(0,0,.018),(-.016,0,.002)],'gum')
                elif i==1:
                    with local((-.156,-.00039,.041),(0,.063,0)):
                        box((0,0,0),(.057,.002,.129),'paper')
                        text((.009,-.002,0),'N17 - 2',.018,'ink',-pi/2)
                        for k in range(19):
                            box((-.014,-.0015,-.05+.0053*k),(.018,.001,u(.001,.004)),'ink',0)
                    badge(-.076,-.001,-.241,.191,.026,'BATT    48 V',.018,'ink','paper',-.026,False)
                elif i==2:
                    # Kinked, field-applied circuit diagram.
                    with local((.073,0,-.025),(0,.041,0)):
                        box((0,0,0),(.15,.002,.076),'gum')
                        for k in range(4):
                            u0=-.051+.032*k
                            box((u0,-.002,.006),(.002,.001,.026),'ink',0)
                            box((u0,-.002,-.018),(.018,.001,.011),'ink',0)
                            rod((u0,-.002,-.014),(u0+.01,-.002,-.003),.0016,'ink',5)
                        box((0,-.002,.021),(.116,.001,.003),'ink',0)
                        box((.055,-.002,.005),(.004,.001,.034),'red',0)
                    badge(.049,0,-.239,.19,.032,'A   B   C   D',.023,'paper','ink')
                else:
                    badge(-.038,0,.18,.21,.039,'RETURN',.024,'pewter','paper',.016)
        # Earth point clearly visible on the lower copper rail.
        with piece("Earth_mark"),local((CASES[0][0]-.047,-.2051,.805),(0,.025,0)):
            axial((0,0,0),Y,.039,.005,'sage',20)
            axial((0,-.003,0),Y,.033,.003,'amber',20)
            box((0,-.005,.011),(.004,.001,.025),'tar',0)
            for k in range(3):
                box((0,-.005,-.001-.008*k),(.047-.013*k,.001,.004),'tar',0)

def wet_panel(i):
    x,z,w,h,d,a,m=CASES[i]
    with piece('Ice_margins_'+str(i)),sub_seed(SEED+WEATHER_STEP*i),local((x,-d,z),(0,a,0)):
        face=-.01384
        for side in (-1,1):
            # Impact pocks and chips confined to the exposed edges.
            for j in range(31):
                px=side*(w*.5-u(.007,.017))
                pz=u(-h*.47,h*.48)
                r=u(.0009,.006)
                flat([(px-r,face,pz),(px+r,face,pz-r),(px+u(-2,2)*r,face,pz-u(.004,.029))],
                     R.choice(['tin','oxide','zinc','pewter','rust']))
        for j in range(7):
            px=u(-w*.414,w*.433)
            pz=-h*.5+.004
            for k in range(R.randint(3,7)):
                r=u(.001,.0054)
                blob((px+u(-.009,.009),face+.0017,pz+u(-.005,.012)),(r,.0023,1.22*r),
                     R.choice(['oxide','rust','zinc','tannin']),6,3,.25,False)
        for j in range(PANEL_RUNS):
            px=u(-w*.43,w*.43)
            pz=h*.5-.012
            # Water tails beneath the overhang, still unthawed at the ends.
            rad=u(.0014,.0043)
            length=R.choice([u(.043,.177),u(.01,.04)])
            path=[V((px+u(-.002,.002),face+.001,pz-length*k/6)) for k in range(7)]
            tube(path,[rad*.46,rad*.47,rad*.38,rad*.81,rad*.52,rad*.53,rad],'rime',6)
            blob(path[-1],(rad,rad*.94,rad*1.38),'rime',7,4,.07)
        # Scattered melt beads only on flat painted sections.
        for j in range(PANEL_BEADS):
            px=u(-w*.47,w*.47)
            pz=u(-h*.47,h*.47)
            rad=u(.0007,.0038)
            blob((px,face+.0004,pz),(rad,.73*rad,rad*u(.92,1.83)),'rime',6,3,.085)
        # Icy dross along the upwind seam.
        for j in range(20):
            pz=h*.5-.048-u(0,h*.63)
            r=u(.0017,.0073)
            blob((-w*.5,-.004,pz),(r,r*1.43,r*1.99),'slush',6,4,.29)

def ammeter_frost():
    with sub_seed(GLASS_SEED):
        for i in range(43):
            a=u(2.51,4.63) if i<27 else u(-.86,.12)
            q=u(.094,.107)
            r=u(.0018,.0057)
            blob((q*sin(a),-.102,q*cos(a)),(r,.003,r*u(.65,1.21)),'slush' if i%4==0 else 'rime',6,4,.33)
        for k in range(25):
            v=V((u(-.07,.07),-.102,u(-.068,.065)))
            r=u(.001,.0028)
            blob(v,(r,r*.76,r*u(1,2.1)),'rime',6,3,.09)
        for j in range(3):
            p=V((-.089+.006*j,-.103,.015))
            tube([p,p+V((.029,0,-.013)),p+V((.034,0,-.038))],[.0011,.0007,.0001],'slush',4)

def sleeves():
    """Repaired insulating bushes above the service panel and early conduit ID."""
    with piece('Ceramic_bushings'),sub_seed(SLEEVES_SEED):
        for i in range(SLEEVE_COUNT):
            x=CASES[0][0]-.272+.085*i
            y=-.096
            z=2.268+u(-.012,.014)+(.019 if i==1 else 0)
            r=(.022,.021,.015)[i]
            with local((x,y,z)):
                band((0,0,0),Z,r+.005,.092,'chalk' if i!=2 else 'smoke')
                for k in range(4):
                    band((0,0,.005+k*.011),Z,r+.01,.0101,'paper' if i!=2 else 'tannin')
                band((0,0,-.02),Z,r+.006,.029,['red','ink','sage'][i])
                box((0,-r-.006,-.019),(.043,.004,.027),'paper')
                text((0,-r-.0086,-.019),('L1','L2','N')[i],.022,'ink',.041)
            for k in range(7):
                h=2.59+.009*k
                axial((x,y,h),Z,r+.0018,.003,'pewter' if i else 'rust',12)
            cap(x-.005,y,2.579,.058,.028,.011)
            for k in range(24):
                dz=u(2.38,2.635)
                a=u(-pi*.7,.032)
                p=V((x+r*sin(a),y-r*cos(a),dz))
                t=.0025*u(.54,1.8)
                blob(p,(t,t,1.42*t),'tannin' if i==0 else 'slush',6,3,.31)
        for q in [-1,1]:
            x=-2.383+.14*q
            band((x,-.078,2.744),X,.025,.016,'copper')
        # A short hanging boot bond.
        braid_pts=[(-2.523,-.101,2.739),(-2.46,-.12,2.683),(-2.365,-.088,2.659),
                   (-2.285,-.091,2.689),(-2.244,-.102,2.744)]
        cable(braid_pts,.004,'sage',7)
        for b in [0,-1]: bolt(*braid_pts[b],.005)
        for k in range(18):
            p=V((-2.489+.013*k,-.1,2.733))
            s=u(.0014,.0037)
            if k%4==0:
                blob(p,(s,s,s*1.73),'rime',6,4,.18)
        cap(-2.657,-.086,2.755,.092,.046,.021)

def outlet_leash():
    # Socket blank on a chain. The broken cover spring will no longer latch.
    x,z,w,h,d,a,m=CASES[0]
    with piece('Socket_blank'),sub_seed(CAP_SEED),local((x,-d,z),(0,a,0)):
        pts=smooth([(-.039,-.046,-.158),(-.033,-.084,-.175),(-.014,-.06,-.209),
                    (.001,-.043,-.236),(.006,-.033,-.265)],4)
        tube(pts,.0011,'tar',6)
        for i,p in enumerate(pts[1:]):
            if not i%2: ring(p,Y,.0042,.0013,'zinc',8,4)
            else: ring(p,X,.0042,.0011,'tin',8,4)
        with local((.006,-.046,-.254),(.217,.347,-.052)):
            axial((0,0,0),Y,.032,.022,'tar',24)
            axial((0,-.013,0),Y,.031,.012,'ink',24)
            axial((0,-.017,0),Y,.026,.009,'smoke',24)
            ring((0,-.021,0),Y,.022,.002,'tar',20)
            for j in range(13):
                a=tau*j/13
                axial((.032*sin(a),0,.032*cos(a)),Y,.002,.019,'pewter',6)
            box((0,-.024,0),(.037,.007,.008),'pewter')
            box((0,.002,.031),(.016,.009,.023),'tar')

def wire_ties():
    # Two generations of tie material. Cut tails catch blown ice.
    with piece('Bundle_ties'),sub_seed(TIES_SEED):
        for j,x in enumerate((2.848,2.842,2.911)):
            # The geometry follows the actual jacket rather than a flat rack.
            me=bpy.data.objects['FEED_Coax_%02d'%(j+1)].data
            ids=[n if j!=1 else 7+(n-7)*3 for n in range(15,24)]
            centers=[sum((me.vertices[n*12+i].co for i in range(12)),V())/12 for n in ids]
            n=min(range(1,len(centers)-1),key=lambda k:abs(centers[k].x-x))
            axis=(centers[n+1]-centers[n-1]).normalized()
            p=centers[n]
            m='smoke' if j==1 else 'pewter'
            band(p,axis,.0157,.013,m)
            box(p-Y*.016,(.014,.007,.01),'tin')
            bolt(p.x,p.y-.02,p.z,.0037,'zinc')
            cord=[p-Y*.016,p-Y*.026-Z*.02,p+V((u(.011,.038),-.024,-.045))]
            tube(cord,.0019,m,5)
        # Windward edge of the cable comb and jumper strap.
        for i in range(13):
            v=V((3.122,-.312,EZ-.158))+Z*u(-.016,.02)
            blob(v,(.003,.004,.004),'rime',6,3,.17)
        icicle(3.129,-.336,EZ-.16,.089,.006)

def scrape_marks():
    with piece('Shovel_repairs'),local(SHOVEL_ORIGIN,SHOVEL_TILT),sub_seed(SCRAPES_SEED):
        # Slushy scratches caught under the rivets of the blade.
        for j in range(-3,4):
            for k in range(5):
                x=j*.059+u(-.012,.012)
                p=blade(x,u(.066,.101))-Y*.004
                q=u(.001,.0034)
                blob(p,(q,.002,q*1.67),R.choice(['rust','tannin','slush','slush']),6,3,.174)
        # Run marks in the bowl, from the still-warm water under the eave.
        for j in range(24):
            x=u(-.134,.165)
            t=u(.21,.91)
            r=u(.0011,.0036)
            p=blade(x,t)-Y*.0007
            blob(p,(r,.002,r*1.35),'rime',6,4,.061)
            if j%3==0:
                pts=[blade(x+u(-.001,.001),t+.027*k)-Y*.00063 for k in range(4)]
                tube(pts,[.0015,.0013,.001,.0005],'rime',5)
        for k in range(16):
            p=blade(u(-.203,.19),.993)
            if -.087<p.x<.042:
                s=u(.0015,.005)
                blob(p-Y*.004,(s,s,s),'rime',6,4,.12)


# -------- The later amplifier installation, carried off the old entry
def field_palette():
    finish_material('faded',(.081,.056,.047),.06,.32,26,.35)
    finish_material('lead',(.118,.153,.169),.18,.28,19,.23)
    finish_material('oldwrap',(.348,.235,.102),.07,.49,28,.25)
    finish_material('signal',(.818,.095,.018),.09,.32,21,.25)
    finish_material('verdigris',(.077,.234,.183),.32,.56,34)
    finish_material('ebon',(.016,.022,.024),.09,.205,21)
    finish_material('porcelain',(.81,.795,.674),.07,.31,33)
    s=Layers(M['snow'])
    ridge=s.noise((63,47,96),4)
    s.tint('Base Color',s.op('MULTIPLY',s.window(ridge,.468,.73),.56),base.CRUST_RGB)
    s.relief(ridge,2.64,.68)
    for key in ('lead','faded','oldwrap','signal','cord'):
        s=Layers(M[key])
        grain=s.noise(94,3)
        p=s.window(grain,.528,.686)
        s.polish(p,.173)
        s.tint('Base Color',s.op('MULTIPLY',p,.39),(.074,.069,.052))
        s.relief(grain,.48,.48)

def comb_seat(path,i):
    # An inclined hanger steps inwards with the drip loops. Small saddles
    # clamp around rubber spacers. One has lifted and one has torn out.
    if i<6:
        xx=3.019-i*.004
        k=next(j for j in range(12,30) if path[j+1].x>xx)
        p=path[k].lerp(path[k+1],(xx-path[k].x)/(path[k+1].x-path[k].x))
        direction=(path[k+1]-path[k]).normalized()
        axial(p,direction,.017,.037,'smoke' if i!=4 else 'gum',11)
        q=V((xx,-.262+.85*(p.z-1.692),p.z))
        box(q,(.031,.022,.035),'pewter',.002,(-.53,.05,0))
        if i!=2:
            axial(p,direction,.019,.023,'zinc' if i%2==0 else 'pewter',12)
            with local(p,(0,-.04 if i!=4 else .46,0)):
                box((0,-.018,.002),(.022,.007,.026),'tannin' if i==4 else 'zinc',.001)
                bolt(0,-.021,.006,.0048)
                if i==4: rod((.005,-.021,0),(.015,-.043,-.03),.003,'tin',5)
        else:
            tube([q,p-Y*.017,p-Y*.025+Z*.009,p+V((-.028,-.053,.023))],
                 [.007,.005,.004,.0025],'copper',6)
        if i in (0,3):
            icicle(p.x-.009,p.y-.017,p.z+.003,.038+.047*(not i),.0052)
    # Stencilled witness lines on the loom before it enters the cold tray.
    if i in (0,2,4,5,7):
        k=(16,0,13,0,15,21,0,14)[i]
        axis=(path[k+1]-path[k-1]).normalized()
        mat=('paper','tar','red','tar','gum','sage','tar','paper')[i]
        for j in range(2 if i%2==0 else 1):
            axial(path[k]+axis*.011*j,axis,.0149,.0063,mat,10)
    if i in (1,4,5,7):
        cable_rime(path,.0135,17,21 if i!=4 else 24,.76 if i!=1 else .45)

def bond_and_comb():
    with piece('Inclined_support'):
        a=V((3.021,-.289,1.66))
        b=V((2.99,-.038,1.958))
        with local((a+b)/2,(-.701,-.079,0)):
            box((0,0,0),(.027,.015,(b-a).length),'drab',.002)
            for i in (-1,1):
                box((.014*i,.002,0),(.003,.022,(b-a).length),'zinc',.0008)
        box((2.99,-.026,1.948),(.071,.058,.084),'zinc',.004)
        bolt(2.965,-.055,1.973)
        bolt(2.992,-.055,1.92,.007,'rust')
        bolt(*a,.006)
        # Hanger has been safety-wired to the bottom clamp.
        cable([a,(3.035,-.317,1.648),(3.028,-.314,1.601),(3.014,-.322,1.627),a],.0024,'copper',5,3)
    with piece('Protective_earth'),local((EX,EY,EZ)):
        # Green/yellow bond to the copper bus. Tarnish blooms under the lugs.
        pts=smooth([(-.273,-.098,.015),(-.229,-.132,.003),(-.121,-.147,-.008),
                    (-.034,-.162,.012),(.001,-.159,.072),(.015,-.136,.111)],5)
        tube(pts,.0079,'sage',9)
        tube([p+V((.002,-.0069,.001)) for p in pts],.0028,'amber',5)
        for j in (0,-1):
            p=pts[j]
            axial(p,Y,.016,.009,'verdigris',14)
            bolt(p.x,p.y-.005,p.z,.008,'tin')
        for j in (2,3,19,22):
            axial(pts[j],(pts[j+1]-pts[j-1]).normalized(),.0098,.013,'tar' if j in (3,19) else 'copper',10)
        for j in range(7):
            x=-.334+j*.095
            corrosion(x,-.0905,.006,u(.008,.021),u(.002,.005),'oil')
        for j in (1,3,5,6):
            x=-.342+j*.087
            axial((x,-.028,-.041),Z,.035,.006,'oxide' if j!=6 else 'verdigris',10)
            tube([(x-.008,-.059,-.04),(x-.007,-.066,-.067),(x-.006,-.063,-.081)],
                 [.005,.003,.001],'oil',6)
        with local((-.121,-.09,.039),(0,-.071,0)):
            badge(0,0,0,.142,.032,'BOND   E2',.020,'gum','tar',.0,False)
    with piece('Flex_tails'):
        # Dry adhesive breaks into separate thin curls at the trailing edge.
        for i in (0,1,2,4,5):
            me=bpy.data.objects['FEED_Coax_%02d'%(i+1)].data
            v=sum((me.vertices[48+k].co for k in range(12)),V())/12
            p=v-Y*.016
            ends=[p,p+V((.006,-.006,-.011)),p+V((.018,-.018,-.024)),
                  p+V((u(.022,.044),-.02,u(-.069,-.046)))]
            tube(ends,[.0055,.0051,.004,.0017],'gum' if i in (1,4) else 'lead',5)
            axial(v+Z*.007,Z,.0178,.006,'oxide' if i%2 else 'pewter',10)

def swing_card(assembly,p,letters,phase):
    # Rotate the plate and every piece of print about the grommet.
    ob=assembly.ob
    ob.data.transform(Matrix.Translation(-p))
    ob.location=p
    for mark in letters:
        mark.parent=ob
        mark.matrix_basis=Matrix.Translation(-p)@mark.matrix_basis
    for f in range(-4,127,2):
        t=f+phase
        g=gust(f-1.8)
        ob.rotation_euler=(-.195-.062*sin(.39*t)-.075*g,
            -.128-.207*sin(t*.254)-.083*sin(t*.381)-.42*g,
            -.18+.327*sin(.26*t)*(.56+.42*g)+.145*cos(.345*t))
        ob.keyframe_insert(data_path='rotation_euler',frame=f)
    ob.animation_data.action.name=ob.name+'_Swing'

def spare_tag():
    p=V((R0+.123,-.242,2.027))
    with piece('Tie_wire'):
        cable([(p.x,-.217,2.115),(p.x-.028,-.24,2.071),p,
               (p.x+.016,-.236,2.078),(p.x,-.217,2.115)],.0023,'tin',6,4)
        axial((p.x,-.226,2.114),Y,.009,.012,'copper',9)
        bolt(p.x,-.232,2.114,.005)
    marks=[]
    with piece('Spare_ID') as bat,local(p):
        contour=[(-.04,-.016),(-.026,.014),(.018,.014),(.039,-.006),(.039,-.122),
                 (.032,-.127),(-.037,-.126),(-.04,-.119)]
        loft([[(x,y,z) for x,z in contour] for y in (-.0016,.0016)],'gum',False)
        axial((0,-.002,0),Y,.011,.003,'copper',14)
        axial((0,-.003,0),Y,.006,.003,'tar',12)
        box((0,-.002,-.036),(.078,.001,.028),'knit',0)
        for value,z,size,ink in [('SPARE',-.036,.019,'paper'),('B',-.079,.053,'tar'),('7 / 21',-.109,.016,'tar')]:
            marks.append(text((0,-.0031,z),value,size,ink,.017))
        for j in range(15):
            x=R.choice([-.037,.037])
            q=u(-.118,-.018)
            flat([(x,-.0027,q),(x,-.0027,q+.006),(x*.71,-.0027,q+u(-.008,.009))],R.choice(['tannin','paper','smoke']))
    swing_card(bat,p,marks,4)


def coax_bows(path,i):
    """Let two slack feeds cross the bottom two runs on opposite
    sides of the loom. Return to their original seats at the hanger."""
    for j in range(5,23):
        t=(j-5)/18
        a=sin(pi*t)**2
        v=path[j]
        if i==1:
            # Advance the jacket first, then let it settle across 01.
            b=max(0,sin(pi*max(0,(t-.22)/.78)))**2
            v.y-=.152*a**.74*(1+.62*(t-.48))
            v.z-=.078*b**1.65
        elif i==3:
            b=sin(pi*max(0,(t-.115)/.885))**2
            v.z-=.063*b
            v.y+=.081*a
        elif i==0:
            v.z+=.008*a
            v.x-=.019*a
        elif i==2:
            v.x+=.011*a
            v.z+=.014*a
            v.y-=.029*a
        elif i==4:
            v.z+=.009*a
            v.y-=.027*a
        elif i==5:
            v.z+=.017*a
            v.y-=.018*a
        elif i==6:
            v.z+=.022*a
            v.y-=.058*a
        elif i==7:
            v.z+=.011*a

def return_bows(path,i):
    for j in range(2,len(path)-2):
        t=(j-1)/(len(path)-3)
        a=sin(pi*t)**2
        v=path[j]
        if i==0:
            v.z+=.023*a*sin(1.9*pi*t)
            v.y+=.031*a
        elif i==1:
            v.y-=.040*a**.8
            v.z-=.096*a*(1.09+.39*cos(pi*t))
        elif i==2:
            v.y-=.025*a
            v.z+=.032*a*sin(6*t-1.9)
            v.x-=.056*a
        elif i==3:
            v.z-=.021*a
            v.y+=.037*a
            v.x+=.017*a
        else:
            v.z-=.019*a
            v.x-=.017*a

def zip_tie(path,i,r,low):
    # Wrap, locking block, cut end. Split lengths of electrical tape
    # flex below the two looms while their attachment vertices stay put.
    if low and i==4:return
    k=((11,15,27,17)[i] if low else (10,14,20,16,12,18,21,13)[i])
    n=i+8*low
    axis=(path[k+1]-path[k-1]).normalized()
    v=path[k]
    m=['zinc','smoke','paper','gum','knit','tar','oldwrap','zinc','smoke','amber','pewter','paper'][n]
    axial(v,axis,r+.0019,.009 if i%3 else .014,m,10)
    p=v-Y*(r+.003)
    box(p,(.014,.009,.012),m,.001)
    box(p-Y*.005,(.007,.001,.005),'ink',0)
    if n not in (1,5,8,10):
        q=p+V((.009,-.005,-.009))
        tube([p,q,q+V((.012-.021*(n%2),-.004,-.016-.007*(n%4)))],[.0036,.0032,.0024],m,5)
        return
    with piece('Peel_%02d'%n) as tab:
        L=(.112 if n in (5,10) else .087)
        rows=[]
        for j in range(11):
            t=j/10
            a=p+L*V((.48*t+.063*sin(7*t),-.17*t-.122*sin(pi*t),-.76*t+.026*sin(6*t)))
            w=V((cos(4*t),sin(4*t),.2))*((.0098 if n in (1,8) else .0063)*(1-.36*t))
            rows.append([a-w,a+w,a+w-Y*.001,a-w-Y*.001])
        loft(rows,['signal','oldwrap','paper','red'][(1,5,8,10).index(n)],True)
        for j in (-1,1):
            q=rows[-1][(j+1)//2]
            rod(q,q+V((.006*j+.005,-.004,-.009+j*.006)),.0016,m,4)
    angle=n*.92
    def lift(q):
        t=max(0,min(1,(p.z-q.z)/(.76*L)))
        return q+L*t**1.41*V((.425,-.18,.424*t))
    def flutter(q):
        t=max(0,min(1,(p.z-q.z)/(.76*L)))
        return q+L*t**1.85*V((.135,.39,.183))
    motion_basis(tab.ob,'Peel',lift,[(f,.18+.41*sin(.415*f+angle)+.49*gust(f-1.5)) for f in range(-3,126,2)])
    motion_basis(tab.ob,'Flick',flutter,[(f,.34*sin(.57*f+angle)+.31*cos(.43*f)) for f in range(-3,126,2)])


# -------- Windward cornices and hanging slush
def cornice(i,w,d,y,z):
    """The old compressed snow is still lodged against the drip edge.
    A new wind slab has scoured scallops and overhangs it on the left."""
    with sub_seed(3197+i):
        n=int(16+24*w)
        phi=u(0,6.2)
        sections=[]
        front=[]
        for j in range(n+1):
            t=j/n
            x=w*(t-.5)
            b=.96+.18*sin(12*t+phi)+.074*sin(26*t-.56)+u(-.09,.09)
            shoulder=(1-.73*t+.39*exp(-((t-.18)/.234)**2))
            if i==3: shoulder=.44+.35*t+.47*exp(-((t-.81)/.15)**2)
            bite=exp(-((t-(.32 if i==1 else .58))/.108)**2) if i in (1,2) else 0.
            skirt=.32+.68*min(1,(1-t)*9,t*14)
            h=(.071,.089,.051,.056,.086)[i]*b*shoulder*skirt*(1-.82*bite)
            over=(.008+.037*shoulder*(.69+.28*sin(14*t+phi))+u(-.007,.007))*skirt-.055*bite
            drip=max(0,sin(16*t+phi)+u(-.26,.27))**3
            lip=y-over
            r=z-.005-.017*drip*skirt
            # Point order runs round the section. Keep the buried face in
            # the original lid and let the broken margin fold back under.
            cross=[(y+.078,-.006),(y+.004,-.004),(lip+.008,r-z),
                   (lip,r-z+.013),(lip+.004,.37*h),
                   (y+.023,.82*h),(y+d*.31,h),(y+d*.59,h*.57),
                   (y+d*.76,h*.23),(y+d*.8,-.004)]
            sections.append([(x+u(-.004,.004)-h*.092,
                              a+u(-.003,.003),z+c+u(-.003,.003)) for a,c in cross])
            front.append(V((x,lip,r+.012)))
        loft(sections,'snow')
        for j in range(2,n-1):
            p=front[j]+Y*.004
            if R.random()<.39:
                r=u(.004,.013)
                blob(p,(r*1.61,r*.79,r),R.choice(['slush','snow','snow']),6,3,.39)
        count=[3,2,4,2,3][i]
        for k in range(count):
            j=R.randint(2,n-2)
            p=front[j]+Y*.005
            small_thaw(p,u(.018,.111),u(.003,.009))
        # The sheltered bottom seam has a handful of thawed spots.
        if i<4:
            dh=CASES[i][3]
            for j in range((4,3,5,3)[i]):
                v=V((w*u(-.41,.395),-.009,-dh*.5+.005))
                small_thaw(v,u(.027,.121),u(.004,.01))

def small_thaw(v,h,r):
    a=u(-.17,.14)
    pts=[v+V((a*r*t*t+u(-.001,.001),u(-.001,.001),-h*t)) for t in (0,.12,.29,.62,.96,1)]
    tube(pts,[r*k*u(.78,1.18) for k in (1.25,1,.75,.49,.31,.16)],'rime',6)
    blob(v,(r*1.5,r*1.31,r*.73),'slush',5,3,.31)

def ice_pockets():
    with piece('Pipe_ice'),sub_seed(9632):
        for i,(x,z,w,h,d,a,m) in enumerate(CASES):
            with piece('Hinge_ice_%d'%i),local((x,-d,z),(0,a,0)):
                for k in (-1,1):
                    # Broken crust compressed into the exposed hinge side.
                    for j in range(6):
                        p=(-w*.5+u(-.008,.012),-.012+u(-.005,.002),k*h*.32+.05-u(0,.03))
                        r=u(.004,.012)
                        blob(p,(r,r*1.1,r*1.5),'snow' if j<2 else 'slush',5,3,.27)
                if i!=1:
                    v=V((w*.5-.024,-.035,.121 if i==0 else .003))
                    blob(v,(.022,.015,.007),'snow',7,4,.28)
                    small_thaw(v-X*.009,u(.026,.065),.005)
        # Broken powder on the exposed outer knee of the older supply pipe.
        for x,y,z in [(-2.702,-.078,2.758),(-2.098,-.077,2.753),(-3.064,-.063,2.704),
                      (-2.245,-.149,2.544),(-2.471,-.173,2.408),(-2.345,-.104,1.643)]:
            for j in range(9):
                r=u(.004,.012)
                p=(x+j*.005,y-u(.006,.018),z+u(-.004,.012))
                blob(p,(r,r,r*.91),'slush' if j%4==0 else 'snow',6,3,.34)


# -------- Left behind on the scraped apron
def apron_height(x,y):
    # Local millimetre survey of the strip where salt has been flung
    # out of the pail. Keep the chips inside the level part of the cut.
    grid=((26,26,26,26,30,29,29,24,24,23,24,26),
          (22,22,22,22,23,22,21,21,20,20,20,21),
          (19,18,18,18,19,19,19,19,17,16,17,17),
          (17,15,15,15,15,15,15,16,14,13,14,13),
          (24,12,12,13,22,19,12,13,14,15,13,11))
    a=max(0,min(10.999,(x+.12)/.035))
    b=max(0,min(3.999,(y+.030)/.034))
    i=int(a);j=int(b)
    vals=[row[i]*(1-a+i)+row[i+1]*(a-i) for row in grid[j:j+2]]
    return .001*(vals[0]*(1-b+j)+vals[1]*(b-j))

def winter_tools():
    with sub_seed(17933):
        # Local scrape lines follow the bowl, not the camera.
        s=Layers(M['blue'])
        z=s.vec('DOT_PRODUCT',s.vec('SUBTRACT',s.pos,tuple(SHOVEL_ORIGIN)),tuple(Euler(SHOVEL_TILT).to_matrix()@Z))
        rand=s.noise((135.,38.,18.),4)
        scars=s.window(s.op('ADD',z,s.op('MULTIPLY_ADD',rand,.107,-.05)),.106,.041)
        s.tint('Base Color',s.op('MULTIPLY',scars,.80),(.244,.285,.339))
        s.tint('Base Color',s.op('MULTIPLY',s.window(rand,.52,.74),.37),(.239,.311,.472))
        s.polish(scars,.54)
        s.relief(rand,.81,.49)
        with piece('Edge_damage'),local(SHOVEL_ORIGIN,SHOVEL_TILT):
            for j in range(19):
                x=u(-.197,.201)
                t=u(.067,.124)
                w=u(.0016,.0041)
                dx=u(-.016,.012)
                b=u(.057,.153)
                p=[blade(x+dx*k/5,t+b*k/5)-Y*.0052 for k in range(6)]
                loft([[v-X*w*(1-i*.185),v+X*w*(1-i*.185)] for i,v in enumerate(p)],
                     R.choice(['mist','slush','pewter','cord','azure']),False,False,False)
            for j in range(58):
                x,t=R.choice([(-.173,.753),(-.141,.441),(-.115,.143),(.076,.164),(.177,.269)])
                x=max(-.2,min(.202,x+u(-.032,.054)))
                p=blade(x,t+u(-.071,.079))
                r=u(.004,.013)
                blob(p-Y*r*.66,(1.18*r,r,r*u(.64,1.7)),R.choice(['snow','snow','slush']),6,3,.34)
            for j in (-1,1):
                for k in range(12):
                    p=blade(j*(.206+u(-.002,.002)),u(.08,.98))-Y*.006
                    flat([p-X*.003,p+X*.004,p+Z*.014+X*.002],'slush')
            # Rubber end stops on the cracked grip, one missing.
            band((0,.006,.694),Z,.0238,.012,'oldwrap')
            band((0,.006,1.353),Z,.0228,.017,'cord')
        road_salt()
        ice_scraper()
        coil_remnant()
        thaw_can()

def saltwall(a,t):
    # Rolled, pinched woven sack with a twist above the fill line.
    w=.168+.021*sin(pi*t)-.097*t**4+.052*t**16
    d=.096+.015*sin(4*t)-.085*t**4+.034*t**18
    warp=.011*sin(15*a+t*4)+.009*cos(9*a-t*6)
    crush=t*.035*sin(a*3+1.23*t)+.007*cos(4*a-.7*t)
    return V(((w+warp)*sin(a)+.073*t**2,
             -(d+warp)*cos(a)+.044*t-.014*sin(21*t+2*a),
             .46*t+crush))

def road_salt():
    sack_print()
    with piece('Refill_sack') as bat,local((-3.019,-.414,.018),(-.103,-.168,.189)):
        n=51
        heights=[0,.083,.185,.215,.274,.32,.4,.46,.551,.603,.672,.698,.758,.821,.889,.93,.969,1.]
        rows=[[saltwall((j/n-.5)*tau,t) for j in range(n+1)] for t in heights]
        loft(rows,'canvas',True,False,False)
        seam=[saltwall(a,1) for a in [j*tau/n for j in range(n+1)]]
        tube(seam,.005,'paper',6)
        tube([saltwall(-1.21,t) for t in heights],.0055,'gum',5)
        for j in range(26):
            p=saltwall((j-12)*.107,.971)
            rod(p-Y*.002,p+Z*.008-Y*.003,.0015,'tannin',4)
        for j in range(16):
            a=u(-1.65,.53)
            p=saltwall(a,u(.84,1.01))
            r=u(.006,.018)
            blob(p,(1.44*r,r,r),'snow',6,3,.25)
        # One corner held down with stiff baling wire.
        path=[saltwall(t,.929) for t in (1.04,1.32,1.62,1.89,2.27)]
        tube(path,.0045,'copper',6)
        v=path[2]
        tube([v,v+V((.037,-.013,.023)),v+V((.046,-.036,-.061))],.0021,'copper',5)

    mesh=bat.ob.data
    uv=mesh.attributes.new('FEED_Cloth_uv','FLOAT_VECTOR','POINT')
    for i,t in enumerate(heights):
        for j in range(n+1):
            uv.data[(n+1)*i+j].vector=(j/n,t,0)

def ice_scraper():
    # A second tool wedged between the switchgear and spanner. The
    # chipped polymer blade is partly buried in the scraped-out snow.
    with piece('Ice_scraper'),local((-2.443,-.361,.006),(-.462,-.143,.043)):
        rows=[]
        for z,w,d in [(0,.094,.006),(.019,.093,.009),(.05,.08,.013),
                      (.112,.031,.013),(.129,.019,.016)]:
            rows.append([(-w,-d,z),(w,-d,z),(w,d,z),(-w,d,z)])
        loft(rows,'oldwrap',False)
        box((0,0,.018),(.19,.018,.025),'drab',.004)
        for j in (-1,0,1):
            rod((.063*j,-.009,.024),(.009*j,-.014,.109),.0045,'gum',6)
            bolt(.065*j,-.008,.016,.0045)
        axial((0,0,.283),Z,.014,.352,'tin',12)
        band((0,0,.125),Z,.019,.056,'tannin')
        band((0,0,.484),Z,.021,.201,'tar')
        for i in range(11):
            axial((0,0,.404+i*.0151),Z,.022,.007,'cord' if i<7 else 'lead',9)
        band((0,0,.565),Z,.022,.034,'knit')
        band((0,0,.454),Z,.023,.038,'amber')
        for j in range(14):
            x=u(-.089,.018)
            r=u(.004,.012)
            blob((x,-.012,.033+u(-.011,.004)),(r*1.5,r,r),'snow',6,3,.31)

def thaw_can():
    with piece('De_icer'),local((-2.323,-.584,.008),(-.056,.091,.233)):
        axial((0,0,.1),Z,.042,.198,'tin',26)
        axial((0,0,.104),Z,.0426,.164,'mist',25)
        for h,d,m in [(.006,.008,'pewter'),(.041,.027,'knit'),(.073,.021,'drab'),
                      (.161,.037,'knit'),(.188,.006,'gum'),(.194,.007,'tin')]:
            axial((0,0,h),Z,.0436,d,m,24)
        tube([(0,0,h) for h in (.197,.204,.213,.217)],[.041,.038,.026,.016],'tin',16)
        axial((0,0,.218),Z,.021,.007,'pewter',16)
        axial((0,0,.229),Z,.012,.024,'signal',14)
        axial((0,-.012,.233),Y,.004,.004,'tar',8)
        for j in range(7):
            p=V((u(-.031,.002),u(-.011,.008),.214))
            r=u(.004,.009)
            blob(p,(1.43*r,r,r),'snow',6,3,.32)
        for i,letter in enumerate('THAW'):
            with local((0,0,0),(0,0,(i-1.5)*.399)):
                text((0,-.044,.113),letter,.021,'ink')
        text((0,-.044,.073),'- 40',.015,'paper')
        for j in range(16):
            a=u(-1.57,1.57)
            p=V((.0438*sin(a),-.0438*cos(a),u(.009,.181)))
            flat([p-X*.002,p+X*.001,p+Z*u(.009,.036)],R.choice(['rust','zinc','paper']))

def coil_remnant():
    with piece('Repair_coil') as bat:
        p=V((CASES[0][0]+.168,-.231,.621))
        pts=[]
        for i in range(103):
            a=.27+tau*i/36
            pts.append(p+V((.092*sin(a)+.013*sin(2*a),.019-.00038*i+.021*sin(a+.65),.172*cos(a)-.00024*i)))
        tube(pts,.0074,'oldwrap',7)
        for i in (6,43,79):
            axial(pts[i],(pts[i+1]-pts[i-1]).normalized(),.0087,.026,'tar',9)
        # A bent hook over the bonding rail, with a single stop.
        cable([(p.x,-.192,.841),(p.x,-.238,.845),(p.x,-.278,.801),(p.x,-.26,.767),
               (p.x,-.213,.765),(p.x,-.196,.829)],.005,'zinc',6,3)
        q=pts[-1]
        tail=len(B.v)
        cable([q,q+V((-.061,-.012,.013)),q+V((-.087,-.016,-.087)),q+V((-.084,-.027,-.176))],.007,'oldwrap',7,3)
        band(q+V((-.084,-.027,-.176)),Z,.011,.049,'tar')
        axial(q+V((-.084,-.027,-.172)),Z,.0115,.012,'signal')
        axial(q+V((-.084,-.027,-.194)),Z,.0114,.005,'paper')
        with local(p+V((-.086,-.023,-.077)),(0,.51,0)):
            box((0,0,0),(.038,.053,.029),'knit',.004)
            box((0,-.026,0),(.035,.003,.009),'paper',0)
        axial(q+V((-.084,-.027,-.208)),Z,.009,.018,'copper')
    # The lead flexes from its last tie while the rest stays on the hook.
    ob=bat.ob
    key=ob.shape_key_add(name='Rest')
    ob.data.shape_keys.name='FEED_Free_lead_keys'
    key=ob.shape_key_add(name='Tip',from_mix=False)
    key.slider_min=-1
    for k in range(tail,len(key.data)):
        v=key.data[k].co
        if v.x<q.x-.04 and v.z>q.z-.241:
            t=max(0,min(1,(q.z-v.z)/.2))
            v.x+=.042*t*t
            v.y-=.031*t*t
    for f in range(-3,127,2):
        key.value=.36*sin(.324*f+1.27)+.14*sin(.137*f)+.57*gust(f-3)
        key.keyframe_insert(data_path='value',frame=f)
    ob.data.shape_keys.animation_data.action.name='FEED_Free_lead'


def sack_print():
    """Generate a single-channel packing stencil in the sack's cloth
    coordinates so the printing follows the wrinkles and the torn lip."""
    import numpy as np
    size=512
    z,a=np.mgrid[0:size,0:size]/size
    a=tau*(a-.5)
    ink=np.zeros_like(z)
    for lo,hi in ((.228,.247),(.27,.305),(.677,.739),(.765,.777)):
        ink[(z>=lo)&(z<hi)]=.9
    shapes=[[(1,.89),(.85,1),(.19,1),(0,.85),(0,.67),(.14,.55),(.88,.48),(1,.34),(1,.15),(.86,0),(.11,0),(0,.12)],
            [(0,0),(.39,1),(.61,1),(1,0),(.86,.36),(.14,.36)],
            [(0,1),(0,0),(1,0)],[(.5,0),(.5,1),(0,1),(1,1)]]
    for j,path in enumerate(shapes):
        x=(a-(j-2)*.344)/.227
        y=(z-.431)/.138
        for (p,q),(s,t) in zip(path,path[1:]):
            k=np.clip(((x-p)*(s-p)+(y-q)*(t-q))/((s-p)**2+(t-q)**2),0,1)
            d=((x-p-k*(s-p))*.67)**2+(y-q-k*(t-q))**2
            ink[d<.0058]=1
    # Broken batch lines below the larger stencil.
    for j in range(2):
        for i in range(9):
            ink[(abs(a-.139*(i-4))<u(.028,.066))&(abs(z-.367+.019*j)<.006)]=.65
    rng=np.random.default_rng(767)
    img=bpy.data.images.new('FEED_Sack_stencil',width=size,height=size,alpha=False)
    img.colorspace_settings.name='Non-Color'
    rgba=np.ones((size,size,4),np.float32)
    rgba[:,:,:3]=(ink*rng.uniform(.72,1.08,(size,size)))[:,:,None]
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    finish_material('canvas',(.602,.507,.338),0,.85,56,.8,.0018)
    s=Layers(M['canvas'])
    tex=s.nt.nodes.new('ShaderNodeTexImage')
    tex.image=img
    attr=s.nt.nodes.new('ShaderNodeAttribute')
    attr.attribute_name='FEED_Cloth_uv'
    s.set(tex.inputs[0],attr.outputs['Vector'])
    s.tint('Base Color',s.op('MULTIPLY',tex.outputs[0],s.window(s.noise(119,3),.31,.484)),(.024,.112,.061))
    s.relief(s.noise((192,154,86),2),.87,.48)


# -------- Maintenance marks on the older switchgear
def smudges(i):
    x,z,w,h,d,a,m=CASES[i]
    s=Layers(M['enamel_'+str(i)])
    # Oil film at the turning radius of the handle. The lower finger
    # marks are heavier and fresher than the upper chalked scuffs.
    dx,dz=[(.137,-.093),(-.019,.033),(-.109,.037),(.051,.087)][i]
    p=s.vec('SUBTRACT',s.pos,(x+dx*cos(a)+dz*sin(a),-d-.0135,z+dz*cos(a)-dx*sin(a)))
    r=s.op('SQRT',s.vec('DOT_PRODUCT',p,p))
    grit=s.noise((63,43,79),3)
    pressed=s.noise((16,33,21),4)
    edge=s.op('ADD',r,s.op('MULTIPLY_ADD',grit,.095,-.049))
    oil=s.op('MULTIPLY',s.window(edge,.168 if i!=3 else .124,.097),s.window(pressed,.391,.624))
    s.tint('Base Color',s.op('MULTIPLY',oil,.82),(.045,.027,.017))
    s.polish(oil,.146)
    s.relief(grit,.33,.27)

def sharpie(x,z,word,tilt):
    # Handwritten cloth tape, two overlapping ends with a peeled edge.
    alphabet={
        'G':[[(.84,.88),(.66,1),(.21,.9),(-.02,.24),(.14,.04),(.62,0),(.79,.47),(.36,.49)]],
        'E':[[(.81,1),(.06,.94),(.02,.02),(.84,.05)],[(.04,.49),(.58,.55)]],
        'N':[[(0,0),(.01,1),(.79,.03),(.85,1.08)]],
        'B':[[(.01,0),(.06,1),(.48,1),(.75,.82),(.59,.61),(.11,.54),(.65,.49),(.78,.24),(.53,.03),(.01,0)]],
        'A':[[(0,-.04),(.28,.96),(.49,1),(.81,-.01)],[(.1,.36),(.72,.42)]],
        'T':[[(0,.94),(.94,.98)],[(.47,.93),(.48,-.04)]],
        '2':[[(0,.8),(.17,.95),(.59,1),(.79,.71),(.09,0),(.82,.06)]],
        '4':[[(.42,1),(-.07,.34),(.91,.4)],[(.64,.84),(.53,-.07)]]}
    with local((x,-.0144,z),(0,tilt,0)):
        width=.025*len(word)+.024
        ghost(0,0,.002,width*1.083,.038,.048)
        box((0,-.0014,0),(width,.0017,.037),'paper',.0004)
        for k in (-1,1):
            for j in range(7):
                v=width*.5*k
                z=-.018+j*.0052
                flat([(v,-.0024,z),(v,-.0024,z+.0052),(v+u(-.007,.009),-.0024,z+.002)],'gum')
        for j,ch in enumerate(word):
            angle=u(-.17,.11)
            with local((.025*(j-.5*len(word)),-.0028,u(-.013,-.01)),(0,angle,0)):
                for points in alphabet.get(ch,[]):
                    path=[V(((a+.16*b)*.021,0,.024*b)) for a,b in points]
                    for p,q in zip(path,path[1:]):
                        v=(p-q).cross(Y).normalized()*u(.001,.00175)
                        flat([p-v,p+v,q+v,q-v],'ink')

def service_wear():
    with sub_seed(15904):
        for i,(x,z,w,h,d,a,m) in enumerate(CASES):
            smudges(i)
            with piece('Field_wear_'+str(i)),local((x,-d,z),(0,a,0)):
                if i==0:
                    sharpie(.108,.402,'GEN 2',-.071)
                    # Rivulets below the heads of the two support screws.
                    corrosion(.296,-.0141,.421,.216,.007,'rust')
                    corrosion(-.305,-.0141,.281,.192,.006,'oxide')
                    corrosion(.223,-.0141,.063,.111,.004,'tannin')
                    # Corner of the high-voltage sticker delaminating.
                    with local((.148,-.014,.257),(0,-.022,0)):
                        for j in range(27):
                            t=u(-.094,.091)
                            v=.084*R.choice([-1,1])
                            flat([(v,-.0038,t),(v,-.0038,t+.004),(v*u(.75,.97),-.0038,t+.003)],R.choice(['gum','smoke','tannin']))
                        loft([[(.054,-.002,-.094),(.087,-.002,-.069)],
                              [(.062,-.007,-.092),(.086,-.009,-.075)],
                              [(.067,-.011,-.086),(.081,-.013,-.079)]],'gum',False,False,False)
                if i==1:
                    corrosion(-.166,-.0141,.224,.195,.007,'oxide')
                    corrosion(.157,-.0141,.226,.116,.005,'rust')
                    corrosion(-.17,-.0141,-.089,.123,.005,'tannin')
                if i==2:
                    sharpie(.061,.138,'BATT 4',.039)
                    corrosion(-.189,-.0141,.249,.151,.0065,'tannin')
                    corrosion(.218,-.0141,.019,.183,.006,'oxide')
                    # A former label. Corner remains and brittle paper.
                    ghost(-.153,-.01405,-.161,.139,.083,.074)
                    for j in range(18):
                        xj=u(-.197,-.093)
                        flat([(xj,-.017,-.179),(xj+.004,-.017,-.183),(xj-.003,-.017,-.187)],'gum')
                if i==3:
                    corrosion(.146,-.0141,.211,.17,.008)
                    corrosion(-.166,-.0141,.126,.155,.005,'tannin')
                    # The hasp is broken. A copper tie now holds the door.
                    p=V((w*.5-.024,-.046,-.034))
                    cable([p,p+V((.009,-.027,-.071)),p+V((.039,-.019,-.123)),
                           p+V((.042,.051,-.112)),p+V((.039,.09,-.065))],.0027,'copper',6,3)
                    with local(p+V((.041,-.028,-.105)),(0,-.34,0)):
                        box((0,0,0),(.03,.009,.043),'knit')
                        text((0,-.0056,.001),'7',.024)
                # Frost on a subset of the dark plates. Not all stencils
                # are exposed to the same ice blowing across the wall.
                dx,dy,dz=[(.042,-.017,.111),(-.151,-.017,.222),
                          (-.181,-.017,.242),(-.138,-.017,.198)][i]
                for j in range((6,11,14,7)[i]):
                    r=u(.002,.0086)
                    blob((dx+u(-.004,.04),dy,dz-u(-.003,.028)),(r,r*.61,1.34*r),'slush' if j%3 else 'snow',5,3,.29)
                if i>=3:continue
                dx,dz=[(.137,-.093),(-.019,.033),(-.109,.037)][i]
                with local((dx,-.014,dz)):
                    # Grime swept through an arc and chipped yellow enamel
                    # at the ends of the rotary handle.
                    for j in range(37):
                        a0=u(0,tau)
                        r=u(.072,.11)
                        da=u(.026,.354)
                        v=-.0258
                        if r*max(abs(cos(a0)),abs(sin(a0)))>.084:continue
                        flat([(r*cos(a0),v,r*sin(a0)),((r+.003)*cos(a0),v,(r+.003)*sin(a0)),
                              (r*cos(a0+da),v,r*sin(a0+da))], R.choice(['oil','zinc','oldwrap','rust']))
                    with local((0,-.052,0),(0,(.92,.04,-.84)[i],0)):
                        for j in range(14):
                            x0=R.choice([-.014,.014])
                            z0=u(-.069,.056)
                            flat([(x0,-.0451,z0),(x0*.82,-.0451,z0+.001),
                                  (x0*.85,-.0451,z0+u(.004,.019))],R.choice(['oxide','oldwrap','smoke']))
        # Five stained socket bases below the older plate. The marks spread
        # out at the nuts and narrow on the conduit beneath.
        with piece('Packing_leaks'):
            for off,y,r in ((-.276,-.128,.024),(-.168,-.107,.021),(-.081,-.087,.015),(.009,-.143,.028),(.234,-.074,.022)):
                x=CASES[0][0]+off
                pts=[(x+u(-.004,.004),y-r*dy,1.225-z) for dy,z in
                     ((1.61,.008),(1.46,.029),(1.24,.043),(1.04,.057),(.984,u(.126,.21)))]
                tube(pts,[.005,.007,.006,.004,.0017],R.choice(['rust','oil','oxide']),5)


# -------- Old service line alterations
def old_service():
    with piece('Service_patch'),sub_seed(74487):
        # Dead penetration left beside the live pipes. A domed rubber
        # bung held by a retaining ring, including the remains of a seal.
        p=V((-2.837,-.045,2.475))
        with local(p,(0,-.11,.07)):
            axial((0,.025,0),Y,.065,.057,'drab',18)
            axial((0,-.009,0),Y,.06,.017,'pewter',20)
            axial((0,-.019,0),Y,.048,.015,'tar',22)
            axial((0,-.028,0),Y,.038,.012,'smoke',18)
            ring((0,-.034,0),Y,.033,.003,'zinc',18,5)
            for j in range(4):
                v=V((.054*sin(pi*.5*j),-.02,.054*cos(pi*.5*j)))
                bolt(*v,.005,'tannin' if not j else 'zinc')
            text((0,-.035,0),'NC',.024,'gum')
            for j in range(11):
                r=u(.004,.013)
                blob((u(-.049,.013),-.012,.053+u(-.006,.006)),(r,r,r),'snow',5,3,.31)
            small_thaw(V((-.028,-.024,.043)),.087,.007)
        # Tinned messenger loop and copper clips on the feed-through.
        q=(-2.747,-.079,2.46)
        cable([(-2.837,-.055,2.419),(-2.876,-.095,2.297),
               (-2.82,-.143,2.246),(-2.75,-.132,2.306),q],.0063,'faded',6,4)
        axial(q,Z,.024,.043,'copper',12)
        axial(q,Z,.025,.017,'lead',10)
        bolt(-2.747,-.104,2.461,.006)
        # Abandoned mounting feet below the re-routed pipe.
        for x,z in ((-2.622,2.541),(-2.412,2.418),(-2.142,2.663)):
            with local((x,-.015,z),(0,u(-.39,.42),0)):
                box((0,0,0),(.044,.033,.071),'oxide',.003)
                bolt(0,-.016,.017,.006)
                box((0,-.019,-.014),(.037,.017,.031),'rust',.002,(.31,.11,.21))
        # Bent service guards and an obsolete phase marker on old risers.
        for x,y,r,z,m in [(-3.052,-.096,.022,2.382,'oldwrap'),
                          (-2.967,-.096,.021,2.513,'sage'),
                          (-2.878,-.096,.015,2.424,'red')]:
            with local((x,y,z),(.03,u(-.188,.113),0)):
                axial((0,0,0),Z,r+.002,.019,m,10)
                axial((0,0,.006),Z,r+.0028,.003,'paper',10)
                tube([(0,-r,0),(.015,-r-.005,-.011),(.021,-r-.018,-.032)],
                     [.006,.004,.0015],m,4)
        # Snow held between partly open shutters and the case.
        for i,dx,dz in [(3,-.092,-.049),(1,.044,-.16)]:
            x,z,w,h,d,a,m=CASES[i]
            with piece('Shutter_ice_%d'%i),local((x,-d,z),(0,a,0)):
                for j in range(8):
                    r=u(.003,.009)
                    blob((dx+u(-.042,.039),-.064,dz-.034+u(-.009,.004)),(r,r,r),'slush',6,3,.29)
        # Sparing white paint indices where the lower pipes were tested.
        for x,y,h,t in [(-3.05,-.153,.961,'L1'),(-2.948,-.13,1.163,'L2'),
                        (-2.657,-.109,1.14,'N')]:
            with local((x,y,h),(0,u(-.2,.2),0)):
                box((0,0,0),(.049,.009,.029),'gum',.001)
                text((0,-.005,0),t,.022,'ink')
                box((-.017,-.006,0),(.006,.003,.027),'knit',0)
    # Perished tape on the blind plug hangs free of the messenger.
    with piece('Seal_strip') as tape,sub_seed(5148):
        p=V((-2.837,-.067,2.422))
        rows=[]
        for j in range(16):
            t=j/15
            v=p+V((.066*t*t+.008*sin(8*t),-.113*t+.017*sin(6*t),-.138*t))
            w=V((.009*cos(t*4),.008*sin(t*4),.003))
            rows.append([v-w,v+w,v+w-Y*.0018,v-w-Y*.0018])
        loft(rows,'oldwrap')
        for side in [-1,1]:
            v=rows[-1][(side+1)//2]
            tube([v,v+V((.016,-.003,-.014)),v+V((.021,u(-.024,0),-.035))],[.004,.002,.001],'tannin',5)
    def ripple(v):
        t=max(0,min(1,(p.z-v.z)/.143))
        return v+V((.074*t*t,-.024*t,.065*t*t))
    motion_basis(tape.ob,'Lift',ripple,[(f,.085+.24*sin(.537*f)+.23*cos(.47*f)+.54*gust(f-2)) for f in range(-4,128,2)])


# -------- Assembly

def service():
    upstand()
    overhead()
    crossover()
    iron_pail()
    glove()
    grit()
    returns()

def build():
    global C,T,B
    C=bpy.data.collections.new('FEED')
    bpy.context.scene.collection.children.link(C)
    T=Matrix.Translation((0,base.FRONT,0)); B=None
    R.seed(SEED)
    M.clear()
    palette()
    metal_flakes()
    field_palette()
    weather_glass()
    for i in range(len(CASES)): chipped_enamel(i)
    for i in range(len(CASES)): cabinet(i)
    entry()
    service()
    shovel()
    tool_hooks()
    slack_coil()
    bypass()
    field_stamps()
    jumper()
    sleeves()
    outlet_leash()
    wire_ties()
    scrape_marks()
    for i in range(len(CASES)): wet_panel(i)
    with sub_seed(SEED+713):
        bond_and_comb()
        spare_tag()
        ice_pockets()
        winter_tools()
        service_wear()
        old_service()
