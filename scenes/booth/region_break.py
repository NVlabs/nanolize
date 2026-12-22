"""The last reel • supper and working papers. Metres, Z up.

The table objects are each rooted at a group on BENCH_Z. Adjust the mug and
its partial ring together in coffee_cup(). TURN rotates the whole chair and
both garment sleeves about STOOL. For a different drape see region_break_drape.
The practical stays at CUE_LAMP. LAMP_W controls its one light. The draught and the vibration of
the bench are carried by native shape keys, timed through base.story.
"""
import bpy, base as b, random, math
import numpy as np
from mathutils import Vector as V
from math import sin, cos, pi, tau, exp, sqrt
SEED = 10471978
N_FEET, N_BUTTONS, N_CRUMBS = 4,5,38
N_COILS, N_DIAL = 67,10
N_SNAGS = 226
N_FOLDS = 32
N_VENTS = 13
N_CHIPS = 29
LAMP_W = 35
TURN = .31
P = 'BREAK_'
ZERO = (0,0,0)
FORWARD = (-pi/2,0,0)
X, Y, Z = b.BREAK_X, b.BENCH_FRONT, b.BENCH_Z
BACK = b.BACK
# Row-major meshes and small profile-turned parts. Keep every object in the one collection.

def obj(n, data, p=ZERO, rot=ZERO, par=None):
    o=bpy.data.objects.new(P+n,data)
    COL.objects.link(o)
    o.parent=par
    o.location=p
    o.rotation_euler=rot
    return o

def group(n,p,turn=0,par=None):
    return obj(n,None,p,(0,0,turn),par)

def mesh(n,v,f,m,p=ZERO,rot=ZERO,par=None,smooth=False,uv=None):
    d=bpy.data.meshes.new(P+n)
    d.from_pydata(v,[],f)
    d.materials.append(m)
    if smooth: d.polygons.foreach_set('use_smooth',[True]*len(f))
    if uv is not None:
        layer=d.uv_layers.new()
        idx=np.empty(len(d.loops),np.int32)
        d.loops.foreach_get('vertex_index',idx)
        layer.data.foreach_set('uv',np.asarray(uv,dtype=np.float32)[idx].ravel())
    d.update()
    return obj(n,d,p,rot,par)

def bevel(o,w,k=3):
    if w:
        a=o.modifiers.new('Rolled arris','BEVEL')
        a.width=w; a.segments=k
        a.harden_normals=True
    return o

def solid(o,thick):
    a=o.modifiers.new('Stock gauge','SOLIDIFY')
    a.thickness=thick; a.offset=0
    return o

def box(n,p,s,m,par=None,w=.001,rot=ZERO,k=3):
    v=[(x*s[0]/2,y*s[1]/2,z*s[2]/2) for z in (-1,1) for y in (-1,1) for x in (-1,1)]
    return bevel(mesh(n,v,[(0,2,3,1),(4,5,7,6),(0,1,5,4),(1,3,7,5),(3,2,6,7),(2,0,4,6)],m,p,rot,par),w,k)

def faces(nx,ny,wrap=False):
    return [(i+j*nx,(i+1)%nx+j*nx,(i+1)%nx+(j+1)*nx,i+(j+1)*nx) for j in range(ny-1) for i in range(nx if wrap else nx-1)]

def lathe(n,p,profile,m,par=None,rot=ZERO,N=48,caps=True,deform=None):
    v=[]
    for j,(r,z) in enumerate(profile):
        for i in range(N):
            a=tau*i/N
            rad=deform(r,z,a) if deform else r
            v.append((rad*cos(a),rad*sin(a),z))
    f=faces(N,len(profile),True)
    if caps: f.extend([tuple(reversed(range(N))),tuple(range(len(v)-N,len(v)))])
    o=mesh(n,v,f,m,p,rot,par,True)
    if caps:
        for ix in (-1,-2): o.data.polygons[ix].use_smooth=False
    return o

def cyl(n,p,r,h,m,par=None,rot=ZERO,N=32,w=.0006):
    w=min(w,r*.27,h*.28)
    l=h/2
    seq=[(r-w,-l),(r-.27*w,-l+.27*w),(r,-l+w),(r,l-w),(r-.27*w,l-.27*w),(r-w,l)] if w else [(r,-l),(r,l)]
    return lathe(n,p,seq,m,par,rot,N)

def paths(n,lines,r,m,par=None,seg=0,loop=False):
    d=bpy.data.curves.new(P+n,'CURVE')
    d.dimensions='3D'
    d.bevel_depth=r;d.bevel_resolution=seg; d.use_fill_caps=True
    for line in lines:
        sp=d.splines.new('POLY')
        sp.points.add(len(line)-1)
        sp.points.foreach_set('co',[w for xyz in line for w in (*xyz,1)])
        sp.use_cyclic_u=loop
    d.materials.append(m)
    return obj(n,d,par=par)

def line(n,pts,r,m,par=None,seg=1,loop=False):
    return paths(n,[pts],r,m,par,seg,loop)

def interp(seq,u):
    g=min(len(seq)-1,max(0,u*(len(seq)-1)))
    i=int(g); a=g-i
    p,q,r,s=[V(seq[max(0,min(len(seq)-1,j))]) for j in range(i-1,i+3)]
    return q+.5*a*((r-p)+a*((2*p-5*q+4*r-s)+a*(-p+3*q-3*r+s)))

def bend(pts,num=32):
    return [interp(pts,i/num) for i in range(num+1)]

def mat(name,c,rough=.5,metal=0,noise=0,bump=0,sheen=0):
    m=bpy.data.materials.new(P+name)
    m.use_nodes=True;m.diffuse_color=(*c,1)
    nt=m.node_tree; p=nt.nodes.get('Principled BSDF')
    for a,t in [('Base Color',(*c,1)),('Roughness',rough),('Metallic',metal),('Sheen Weight',sheen)]:
        p.inputs[a].default_value=t
    if noise:
        t=nt.nodes.new('ShaderNodeTexNoise')
        tc=nt.nodes.new('ShaderNodeTexCoord')
        t.inputs['Scale'].default_value=noise
        t.inputs['Detail'].default_value=3
        nt.links.new(tc.outputs['Object'],t.inputs['Vector'])
        for k,lo,hi in [('Roughness',max(.1,rough-.114),min(.99,rough+.144)),('Base Color',np.array(c)*.73,np.array(c)*1.27)]:
            a=nt.nodes.new('ShaderNodeValToRGB')
            for el,h,v in zip(a.color_ramp.elements,(.22,.78),(lo,hi)):
                el.position=h
                el.color=(*(v if k=='Base Color' else (v,v,v)),1)
            nt.links.new(t.outputs[0],a.inputs[0]); nt.links.new(a.outputs[0],p.inputs[k])
        if bump:
            a=nt.nodes.new('ShaderNodeBump')
            a.inputs['Strength'].default_value=.41
            a.inputs['Distance'].default_value=bump
            nt.links.new(t.outputs[0],a.inputs['Height']);nt.links.new(a.outputs[0],p.inputs['Normal'])
    return m

def palette():
    global black,enamel,chrome,steel,brass,paper,ink,red,rubber,clay,knit,rib,leather
    black=mat('Polished phenolic',(.021,.017,.014),.255,.04,59,.000038)
    enamel=mat('Olive stove enamel',(.079,.095,.065),.28,.34,48,.00007)
    chrome=mat('Dulled nickel',(.53,.48,.39),.25,.9,54,.000076)
    steel=mat('Blue steel',(.162,.157,.145),.35,.83,90,.000086)
    brass=mat('Satin brass',(.43,.23,.076),.33,.8,120,.00009)
    paper=mat('Manila',(.49,.425,.303),.76,0,302,.00013)
    ink=mat('Lead',(.055,.049,.046),.57)
    red=mat('Cherry phenolic',(.112,.017,.012),.304,.032,47,.000085)
    rubber=mat('Rubber',(.019,.018,.016),.58,0,99,.00015)
    clay=mat('Pressed fibreboard',(.134,.067,.032),.6,0,83,.00032)
    knit=mat('Tobacco yarn',(.099,.054,.028),.84,0,172,.0018,.23)
    rib=mat('Rib knit',(.072,.035,.018),.83,0,161,.0019,.21)
    leather=mat('Worn saddle vinyl',(.039,.057,.047),.49,0,380,.000185)

def flex_arm(controls):
    # Interlocked metal gooseneck. Transport the winding frame so the coil follows each bend.
    trace=bend(controls,172)
    t=np.r_[0.,np.cumsum([sum((q-p)**2 for q,p in zip(a,c))**.5 for a,c in zip(trace,trace[1:])])]
    steps=math.ceil(t[-1]/.0047)
    axis=[V(p) for p in zip(*[np.interp(np.linspace(0,t[-1],steps*12+1),t,w) for w in zip(*trace)])]
    wire=[]
    prev=V((1,0,0))
    for i,p in enumerate(axis):
        d=(axis[min(i+1,len(axis)-1)]-axis[max(0,i-1)]).normalized()
        e=(prev-d*d.dot(prev)).normalized()
        f=d.cross(e)
        prev=e
        wire.append(p+.009*(e*cos(tau*i/12)+f*sin(tau*i/12)))
    line('Arm liner',trace,.0088,black,seg=2)
    line('Flex casing',wire,.00226,steel,seg=0)
    for i in (0,-1):
        d=(trace[2]-trace[0] if i==0 else trace[-3]-trace[-1]).normalized()
        rot=d.to_track_quat('Z','Y').to_euler()
        cyl('Flex ferrule',trace[i]+d*.014,.0146,.03,chrome,rot=rot,N=24,w=.002)
        cyl('Casing band',trace[i]+d*.027,.01487,.0023,brass,rot=rot,N=24)

def lamp_hardware(a):
    # Aeration louvres, rolled lower bead burnished where the angle is adjusted.
    lathe('Rolled brass bead',ZERO,[(.1078,-.0304),(.1092,-.0297),(.10955,-.0286),(.1092,-.0271),(.108,-.0268)],brass,a,N=80,caps=False)
    lathe('Swaged shoulder',ZERO,[(.044,.0616),(.045,.0624),(.045,.064),(.0438,.0649)],enamel,a,N=64,caps=False)
    lathe('Socket collar',ZERO,[(.03,.074),(.033,.075),(.034,.08),(.032,.082),(.028,.085)],steel,a,N=48)
    for z in (.091,.096,.102,.136):
        cyl('Socket ribs',(0,0,z),.0299,.003,black,a,N=40,w=.0012)
    cyl('Upper pressing',(0,0,.15),.0244,.0082,steel,a,w=.0022)
    for j in (-1,1):
        cyl('Switch collar',(0,.03*j,.118),.008,.009,brass,a,FORWARD,N=20)
        cyl('Switch push rod',(0,.035*j,.118),.005,.012,black,a,FORWARD,N=16)
    cyl('Finger button',(0,.044,.118),.0067,.012,clay,a,FORWARD,N=16,w=.0016)
    rim=[];vents=[];tops=[]
    for i in range(N_VENTS):
        q=tau*i/N_VENTS
        rim.append([(.04395*cos(u),.04395*sin(u),.068) for u in np.linspace(q-.14,q+.14,9)])
        vents.append([((.04498+.00031*cos(2*q))*cos(u),(.04498+.00031*cos(2*q))*sin(u),.0683) for u in np.linspace(q-.102+.012*sin(3*q),q+.113-.017*cos(q),9)])
        tops.append([(.04422*cos(u),.04422*sin(u),.07016) for u in np.linspace(q-.142,q+.142,9)])
    paths('Cooling louvres',rim,.00202,black,a)
    warm=mat('EMIT_Warm vents',(.32,.084,.016))
    bs=warm.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Emission Color'].default_value=(1,.331,.077,1)
    bs.inputs['Emission Strength'].default_value=.97
    paths('Bulb reflected inside shade',vents,.001085,warm,a)
    paths('Pressed lips',tops,.00142,enamel,a)
    rng=random.Random(SEED-5)
    chips=[]
    for j in range(22):
        q=rng.gauss(-.51,.19) if j<14 else rng.gauss(.65,.24)
        w=rng.uniform(.006,.13)
        z=rng.uniform(-.025,-.021)
        r=.105-.25*(z+.024)
        chips.append([(r*cos(u),r*sin(u),z+rng.uniform(-.0007,.0007)) for u in np.linspace(q,q+w,5)])
    paths('Shade edge loss',chips,.00087,steel,a)
    # The edge is used as a handle, and the enamel has flaked here in islands.
    # Follow the turned shade profile all the way over its crimp.
    rim=mat('Scuffed lip',(.268,.218,.15),.36,.78,229,.000135)
    profile=[(-.029,.109),(-.026,.109),(-.024,.105),(-.008,.101),(.021,.091),(.036,.081)]
    def point(t,z):
        r=.00083+np.interp(z,*zip(*profile))
        return (r*cos(t),r*sin(t),z)
    patches=[[],[]]
    for j in range(16):
        q=rng.gauss(.677,.105) if j<10 else rng.gauss(-.383,.055)
        z=-.024+.006*rng.random()
        width=rng.uniform(.021,.09)
        half=rng.uniform(.00067,.00265)
        block=[]
        for i in range(8):
            f=i/7
            h=half*(.18+sin(pi*f)**.58)*rng.uniform(.64,1.18)
            zz=z+.00117*f+.00041*sin(4*i+q)
            block.extend([point(q+width*f,zz-h),point(q+width*f,zz+h)])
        patches[j%4==0].append(block)
    for group,m in zip(patches,[steel,rim]):
        verts=[];fs=[]
        for vs in group:
            off=len(verts);verts+=vs
            fs.extend(tuple(off+i for i in f) for f in faces(2,8))
        mesh('Enamel nicks',verts,fs,m,par=a,smooth=True)
    scratches=[]
    for q,z,slant in [(.725,-.019,.039),(.743,-.018,.027),(-.228,-.021,.021)]:
        scratches.append([point(q+.099*t+.008*sin(8*t),z+slant*t) for t in np.linspace(0,1,13)])
    paths('Adjusting marks',scratches,.00034,steel,a,0)

def task_lamp():
    x,y,z=b.CUE_LAMP
    a=group('Reading light',b.CUE_LAMP)
    a.rotation_euler.x=-.135
    box('Sconce',(x-.22,BACK+.014,z-.042),(.08,.032,.123),enamel,w=.008)
    for zz in (-.087,.003):
        cyl('Sconce screw',(x-.22,BACK+.03,z+zz),.005,.006,chrome,rot=FORWARD,N=16)
        box('Screw slot',(x-.22,BACK+.033,z+zz),(.007,.001,.001),black,w=.0002,rot=(0,.4+12*zz,0))
    flex_arm([(x-.22,BACK+.021,z-.041),(x-.22,BACK+.123,z-.023),(x-.20,y-.081,z+.093),(x-.14,y-.02,z+.191),(x-.043,y+.02,z+.191),(x,y+.02,z+.144)])
    jacket=mat('Woven cord',(.038,.024,.016),.738,0,469,.00068,.16)
    control=[(x-.22,BACK+.02,z-.081),(x-.215,BACK+.029,1.293),(x-.28,BACK+.036,1.053),(x-.315,BACK+.026,1.011),(x-.326,BACK+.038,1.067)]
    lead=bend(control,36)
    line('Braided flex',lead,.003,jacket)
    # Roughed-out cotton weave, light and dark strands cross in pairs.
    dist=np.r_[0.,np.cumsum([(p-q).length for p,q in zip(lead,lead[1:])])]
    t=np.linspace(0,dist[-1],440)
    points=[V(p) for p in zip(*[np.interp(t,dist,xyz) for xyz in zip(*lead)])]
    turns=[[],[]]
    for i,p in enumerate(points):
        tangent=(points[min(len(points)-1,i+1)]-points[max(0,i-1)]).normalized()
        left=tangent.cross(V((0,1,0))).normalized()
        up=left.cross(tangent).normalized()
        for j in (0,1):
            q=t[i]*tau/.009*(2*j-1)
            turns[j].append(p+.00296*(cos(q)*left+sin(q)*up))
    paths('Cloth braid',turns,.000231,jacket)
    cyl('Cable keeper',(x-.22,BACK+.02,z-.1),.007,.027,rubber,N=14)
    box('Outlet',(x-.326,BACK+.008,1.067),(.056,.018,.103),black,w=.006)
    box('Plug',(x-.326,BACK+.026,1.067),(.034,.023,.03),rubber,w=.009)
    cyl('Socket',(0,0,.106),.029,.092,black,a,w=.004)
    shade=lathe('Drawn metal shade',ZERO,[(.104,-.031),(.109,-.029),(.109,-.026),(.105,-.024),(.101,-.008),(.091,.021),(.081,.036),(.066,.05),(.045,.061),(.043,.071),(.039,.075),(.026,.076)],enamel,a,N=72,caps=False)
    # The top collects dust, the lower lip has been burnished by handling.
    varnish=mat('Green shade',(.062,.083,.059),.29,.35,52,.000061)
    nt=varnish.node_tree
    rough=nt.nodes['Principled BSDF'].inputs['Roughness']
    height=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(nt.nodes.new('ShaderNodeTexCoord').outputs['Object'],height.inputs[0])
    dust=nt.nodes.new('ShaderNodeMapRange')
    for slot,num in [('From Min',-.019),('From Max',.048),('To Min',-.045),('To Max',.119)]:
        dust.inputs[slot].default_value=num
    nt.links.new(height.outputs[2],dust.inputs[0])
    combined=nt.nodes.new('ShaderNodeMath')
    combined.operation='ADD'
    nt.links.new(rough.links[0].from_socket,combined.inputs[0])
    nt.links.new(dust.outputs[0],combined.inputs[1])
    nt.links.new(combined.outputs[0],rough)
    shade.data.materials[0]=varnish
    shade.data.materials.append(paper)
    solid(shade,.0016)
    shade.modifiers[-1].material_offset=1
    lamp_hardware(a)
    hot=mat('EMIT_Milk bulb',(.71,.66,.52))
    bs=hot.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Emission Color'].default_value=(1,.47,.164,1)
    bs.inputs['Emission Strength'].default_value=3
    lathe('Pear',ZERO,[(.004,-.014),(.016,-.01),(.025,0),(.029,.015),(.025,.03),(.014,.049),(.014,.065)],hot,a)
    d=bpy.data.lights.new(P+'LAMP_Cue','AREA')
    d.energy=LAMP_W; d.shape='DISK'; d.size=.105; d.color=(1,.445,.148); d.spread=2.43
    p=V((x,y-.006,z-.045))
    obj('LAMP_Cue',d,p,(V((x-.042,y-.043,Z))-p).to_track_quat('-Z','Y').to_euler())

def lithograph():
    """Four overprinted inks on wrapped tin. Height of repeat is 56 mm."""
    m=mat('Screen printed lacquer',(.205,.013,.009),.306,.23,83,.000064)
    n=1024
    t=np.arange(n,dtype=float)/n
    x,y=np.meshgrid((t*6+.32)%1,(t*2.81+.82)%1)
    rgb=np.zeros((n,n,3),float);rgb[:]=(.174,.019,.011)
    def over(centre,radius,col,opac=1):
        for a in (x,y):
            hit=np.abs((a-centre+.5)%1-.5)<radius
            rgb[hit]=rgb[hit]*(1-opac)+np.asarray(col)*opac
    over(.5,.146,(.016,.015,.012),.62)
    over(.5,.081,(.016,.012,.011),.72)
    for side in [-1,1]:
        over(.5+side*.169,.012,(.013,.01,.008),.9)
        over(.5+side*.208,.009,(.017,.011,.009),.8)
        over(.5+side*.087,.008,(.55,.24,.069),.83)
        over(.5+side*.414,.019,(.051,.016,.012),.86)
        over(.5+side*.444,.009,(.52,.375,.25),.83)
    over(.5,.013,(.54,.448,.32),.89)
    over(0,.011,(.62,.35,.109),.88)
    grain=np.random.default_rng(SEED).normal(1,.055,(n,n,1))
    # A paler, scuffed handhold just below the shoulder. The lower checks
    # have spent their life behind the cover of the lunch pail.
    a,b=np.meshgrid(t,t)
    rub=np.exp(-((b-.713)/.17)**2)*(.44+.24*np.cos(2*tau*a)+.22*np.sin(11*tau*a-2*b))
    wear=(np.sin(159*b+8*a)+np.sin(120*a+21*b)+2)*.012*rub
    rgb=rgb*(1-.26*rub[:,:,None])+np.array([.124,.078,.05])*(rub*.26+wear)[:,:,None]
    rgb*=grain
    # Store sRGB bytes, with explicit alpha for packed image.
    im=bpy.data.images.new(P+'Cherry check',n,n,alpha=False)
    a=np.ones((n,n,4),np.float32)
    a[:,:,:3]=np.clip(1.055*rgb**(1/2.4)-.055,0,1)
    im.pixels.foreach_set(a.ravel());im.pack()
    nt=m.node_tree; p=nt.nodes.get('Principled BSDF')
    pic=nt.nodes.new('ShaderNodeTexImage');pic.image=im
    nt.links.new(pic.outputs['Color'],p.inputs['Base Color'])
    p.inputs['Coat Weight'].default_value=.26;p.inputs['Coat Roughness'].default_value=.225
    return m

def vacuum_flask():
    a=group('Vacuum flask',(X+.272,Y-.246,Z),-.21)
    lathe('Foot',ZERO,[(.048,0),(.052,.0007),(.0545,.003),(.055,.006),(.055,.016),(.054,.02),(.05,.021)],red,a,N=64)
    cyl('Skirt',(0,0,.0207),.0545,.0058,chrome,a,N=64,w=.0012)
    cyl('Base shadow',(0,0,.0131),.05515,.0013,black,a,N=64)
    # A cold seam (one backed edge of the tin overlaps the other).
    check=lithograph()
    N=80
    uv=[];v=[]
    for z in (.0229,.179):
        for i in range(N+1):
            ang=tau*i/N+2.21
            v.append((.053*cos(ang),.053*sin(ang),z));uv.append((i/N,(z-.023)/.156))
    mesh('Plaid vacuum jacket',v,faces(N+1,2),check,par=a,smooth=True,uv=uv)
    line('Solder seam',[v[0],v[N+1]],.00068,steel,a)
    def dent(r,z,theta):
        return r-.0067*exp(-((z-.191)/.008)**2-((cos(theta-.498)-1)/.039)**2)
    shoulder=[(.052,.176),(.054,.177),(.055,.179),(.055,.184),(.054,.187)]
    shoulder.extend([(.054-.020*(j/12),.187+.022*(j/12)) for j in range(1,13)])
    shoulder.extend([(.032,.212),(.032,.219),(.028,.22)])
    dulled=mat('Scuffed aluminium',(.28,.265,.245),.379,.86,69,.000132)
    lathe('Dented shoulder',ZERO,shoulder,dulled,a,N=80,deform=dent)
    cyl('Neck',(0,0,.2145),.034,.006,steel,a,N=56)
    bone=mat('Stained ivory Bakelite',(.208,.147,.088),.397,.012,113,.000069)
    lathe('Insulator',ZERO,[(.032,.217),(.032,.221),(.029,.223),(.027,.225),(.027,.23),(.028,.232)],bone,a,N=56)
    cyl('Stopper seat',(0,0,.229),.0286,.0035,red,a,w=.0008)
    stopper=mat('Dark cap',(.031,.0076,.0061),.362,.01,64,.000129)
    stopper.node_tree.nodes.get('Principled BSDF').inputs['Specular IOR Level'].default_value=.29
    lathe('Fluted stopper',ZERO,[(.026,.232),(.029,.233),(.03,.235),(.03,.246),(.029,.248),(.026,.2498),(.021,.25),(.019,.249),(.016,.2472),(.009,.247),(.001,.247)],stopper,a,N=128,
          deform=lambda r,z,q:r-.00088*(.5+.5*cos(32*q))*(.235<=z<=.246))
    # Double moulded lip. A thumb has ground the gloss off the central well.
    rub=mat('Lid thumb polish',(.049,.019,.012),.448,.01,133,.000091)
    cyl('Stopper recess',(0,0,.24733),.0157,.00064,rub,a,N=48)
    lathe('Mould line',ZERO,[(.017,.2475),(.0176,.2488),(.0184,.2489),(.0188,.24835)],stopper,a,N=60,caps=False)
    worn=mat('Cap rub',(.134,.070,.041),.46,0,128)
    for j,(q,l) in enumerate([(-.72,.35),(-.29,.094),(1.5,.21),(2.88,.41)]):
        line('Lid scuff',[(.026*cos(i),.026*sin(i),.24972+.00011*sin(i*19)) for i in np.linspace(q,q+l,11)],.00046,worn,a,0)

    # Rubbed-through screen ink and a few longitudinal hairlines at the crimp
    rng=random.Random(SEED+8); chips=[]
    for j in range(N_CHIPS):
        q=rng.uniform(-1.24,1.05); z=.1769-rng.expovariate(251) if j<20 else .023+rng.expovariate(176)
        w=rng.uniform(.012,.141)
        chips.append([(.05308*cos(q+w*i/4),.05308*sin(q+w*i/4),z+rng.uniform(-.00048,.00048)) for i in range(5)])
    paths('Rubbed tin',chips,.00047,chrome,a)
    # Three longer scratches into the colour above the foot where the lunch pail snags.
    scuffs=[]
    for q,z,d in [(-.26,.043,.02),(-.308,.051,.012),(.82,.165,.026)]:
        scuffs.append([(.05308*cos(q+.095*t),.05308*sin(q+.095*t),z-d*t+rng.uniform(-.0004,.0004)) for t in np.linspace(0,1,8)])
    paths('Scraped lacquer',scuffs,.00044,dulled,a)
    coffee_cup()

def coffee_surface(a):
    # Reflected light on the cooling cup shivers from the machine through the bench.
    # Low amplitude standing modes, nearly still under the meniscus.
    coffee=mat('Coffee',(.021,.008,.0035),.106)
    prof=[(.0384,.040),(.03824,.0465),(.0379,.04687),(.0372,.04573),(.0363,.04516)]
    o=lathe('Half drunk',ZERO,prof+[(r,.045) for r in np.linspace(.035,.001,15)],coffee,a,N=48)
    o.shape_key_add(name='Basis')
    for i in range(2):
        key=o.shape_key_add(name=['Cabinet hum','Return wave'][i])
        key.slider_min=-1
        for pt in key.data:
            x,y,z=pt.co
            r=math.hypot(x,y)
            falloff=max(0,1-(r/.0363)**6)
            pt.co.z+=falloff*(.00024*cos(277*x+172*y) if not i else .00017*sin(216*x-319*y))
        for t in range(-4,b.TOTAL+6,2):
            key.value=(.58+.24*sin(.18*t+.9*i)+.13*cos(.096*t))*sin((.92+.25*i)*t+.26*sin(.13*t))
            key.keyframe_insert(data_path='value',frame=t)
    sk=o.data.shape_keys
    sk.name=P+'Surface tremor'
    sk.animation_data.action.name=P+'Tremor carried by the bench'
    b.story(sk)
    # The last few bubbles have collected against one side of the curved film.
    froth=mat('Coffee froth',(.155,.068,.024),.184,0,102)
    rng=random.Random(SEED+617)
    for i in range(19):
        q=.79+.061*i if i<14 else 2.54+.044*(i-14)
        r=rng.uniform(.00046,.00125)
        d=.0374-r*.7
        lathe('Rim bubble',(d*cos(q),d*sin(q),.04548-r*.22),
              [(r,-r*.42),(r,.00007),(.72*r,.56*r),(.28*r,.78*r)],froth if i%5 else coffee,a,N=7)

def coffee_cup():
    a=group('Drinking cup',(X+.132,Y-.091,Z),1.13)
    lathe('Cup lid',ZERO,[(.031,0),(.033,.0001),(.036,.0008),(.037,.004),(.038,.014),(.042,.054),(.043,.061),(.043,.064),(.042,.065),(.040,.065),(.039,.063),(.039,.055),(.035,.009),(.034,.006),(.001,.006)],red,a,N=64)
    lathe('Pressed step',ZERO,[(.041,.055),(.0427,.0553),(.0428,.0567),(.042,.057)],red,a,N=64,caps=False)
    # Real open rim and rectangular moulded handle
    ear=bend([(.036,0,.01),(.053,0,.01),(.062,0,.013),(.064,0,.023),(.064,0,.042),(.061,0,.05),(.054,0,.053),(.04,0,.053)],34)
    line('Cup ear',ear,.0042,red,a,2).scale.y=1.44
    for z in (.010,.053):box('Ear gusset',(.04,0,z),(.01,.013,.009),red,a,.003)
    coffee_surface(a)
    st=mat('Coffee tide',(.139,.036,.012),.43)
    line('Tide line',[(.03815*cos(t),.03815*sin(t),.049+.00057*cos(7*t)) for t in np.linspace(-.3,4.5,46)],.0004,st,a)
    # An older ring, just perceptible above the present water level.
    line('High water mark',[(.03893*cos(t),.03893*sin(t),.059+.00056*sin(7*t)) for t in np.linspace(.08,2.92,39)],.00056,st,a,0)
    # Liquid dries in runs that are wider where it pooled beneath the lip.
    drip=mat('Coffee run',(.075,.018,.006),.237,0,180,.00008)
    for q,d,w in [(-1.78,.036,.00123),(-1.61,.017,.00076)]:
        run=[]
        for z in np.linspace(.064,.064-d,29):
            u=(.064-z)/d
            r=.0419+.10*(z-.054)+.00069*exp(-((z-.0558)/.0015)**2)
            t=q+.016*sin(6*u)+.047*u
            run.append((r*cos(t),r*sin(t),z))
        o=line('Rim dribble',run,w,drip,a,0)
        for i,p in enumerate(o.data.splines[0].points):
            p.radius=.74+.42*cos(i*.31)+.83*exp(-((i-27)/1.31)**2)
    ring=group('Cup ring',(X+.229,Y-.089,Z+.0002))
    stain=mat('Dried coffee',(.046,.018,.006),.46,0,98)
    p=stain.node_tree.nodes.get('Principled BSDF'); p.inputs['Alpha'].default_value=.59
    for low,high in [(.15,.9),(1.,3.97),(4.23,5.27)]:
        v=[]
        for s in (-1,1):
            for t in np.linspace(low,high,56):
                r=.034+.00035*sin(8*t)+s*(.00125+.00048*sin(18*t)+.00032*sin(44*t))
                v.append((r*cos(t),r*sin(t),0))
        mesh('Partial coffee stain',v,faces(56,2),stain,par=ring)

    # The mug had been set back a little to the left and was lifted again.
    old=mat('Faded ring',(.058,.021,.007),.62)
    old.node_tree.nodes.get('Principled BSDF').inputs['Alpha'].default_value=.38
    for lo,hi in [(2.2,3.74),(4.32,6.26)]:
        v=[]
        for side in (-1,1):
            for t in np.linspace(lo,hi,35):
                r=.034+.00046*sin(11*t)+side*(.001+.00051*sin(13*t)+.00032*cos(47*t))
                v.append((r*cos(t)-.007,r*sin(t)-.015,-.00006))
        mesh('Ghost cup ring',v,faces(35,2),old,par=ring)
    # Small companions to the tide mark, dark where the drops dried last.
    drops=[(-.048,.009,.0032),(-.054,.006,.0013),(-.045,.016,.0015),(.031,-.012,.0026),(.033,-.017,.00115),(.042,-.029,.0018)]
    for j,(x,y,r) in enumerate(drops):
        o=lathe('Dried spatter',(x,y,0),[(r,-.00014),(.9*r,.00008),(.66*r,.00018)],stain,ring,N=10,
            deform=lambda r,z,q:r*(1+.079*sin(4*q+j)))
        o.scale.y=1+.3*sin(4*j)

def vertex_color(o,colors):
    ca=o.data.color_attributes.new(name='Stains',type='FLOAT_COLOR',domain='POINT')
    ca.data.foreach_set('color',np.asarray(colors,dtype=np.float32).ravel())

def read_color(m):
    nt=m.node_tree;p=nt.nodes.get('Principled BSDF')
    a=nt.nodes.new('ShaderNodeVertexColor'); a.layer_name='Stains'
    nt.links.new(a.outputs[0],p.inputs['Base Color'])
    return a.outputs[0]

def draught(o,xyz,unfolded):
    # The wrapper is free at the far torn point. The sandwich clamps its centre.
    # Carry the same fold through the fine edge curve. The kink is a diagonal.
    o.shape_key_add(name='Basis')
    key=o.shape_key_add(name='Free corner')
    for p,(x,y,z),(u,v) in zip(key.data,xyz,unfolded):
        # Weight in the flat cut, then turn the standing flap about its crease.
        # Its top projects almost directly above the fold on the bench.
        w=min(1,max(0,(v-u-.139)/.082))
        angle=.35*w*w*(3-2*w)
        r=(y-x-.143)/sqrt(2)
        h=z-.009
        inward=(r*(1-cos(angle))+h*sin(angle))/sqrt(2)
        p.co=(x+inward,y-inward,z+h*(cos(angle)-1)+r*sin(angle))
    for t in range(-12,b.TOTAL+16,3):
        breeze=(.5+.5*sin(.068*t+.6*sin(.16*t)))**4
        key.value=.164+.065*sin(.346*t+.34)+breeze*(.584+.146*sin(.61*t))
        key.keyframe_insert(data_path='value',frame=t)
    sk=o.data.shape_keys
    sk.name=o.name+' lift'
    sk.animation_data.action.name=o.name+' in the draught'
    b.story(sk)

def waxpaper(a):
    """Pressed into a flatter oval beneath the toast, edges remember the old folds."""
    wax=mat('Paraffin paper',(.378,.329,.243),.51,0,340,.00039)
    nt=wax.node_tree;p=nt.nodes.get('Principled BSDF')
    p.inputs['Alpha'].default_value=.82
    p.inputs['Coat Weight'].default_value=.14
    p.inputs['Coat Roughness'].default_value=.254
    color=read_color(wax)
    # Paraffin goes clearer, darker and smoother where butter has soaked in.
    wet=nt.nodes.new('ShaderNodeMapRange')
    wet.inputs['From Min'].default_value=.063
    wet.inputs['From Max'].default_value=.237
    wet.inputs['To Min'].default_value=.21
    wet.inputs['To Max'].default_value=.54
    wet.clamp=True
    nt.links.new(color,wet.inputs[0])
    nt.links.new(wet.outputs[0],p.inputs['Roughness'])
    nt.links.new(color.node.outputs['Alpha'],p.inputs['Alpha'])
    clear=nt.nodes.new('ShaderNodeBsdfTranslucent')
    nt.links.new(color,clear.inputs[0])
    mix=nt.nodes.new('ShaderNodeMixShader');mix.inputs[0].default_value=.23
    nt.links.new(p.outputs[0],mix.inputs[1]);nt.links.new(clear.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])
    rng=random.Random(SEED+12)
    lines=[]
    for j in range(N_FOLDS):
        q=rng.uniform(0,tau)
        lines.append((cos(q),sin(q),rng.uniform(-.121,.113),rng.uniform(.002,.008),rng.uniform(.00084,.004)))
    lines.extend([(1,.112,.074,.007,.010),(-.16,1,.079,.008,.013),(-.4,1,-.069,.006,.009),(-.75,-1,.091,.009,.011)])
    def pt(x,y):
        # space from old fold to centre, envelope under sandwich
        e=min(1,max(0,(sqrt(((x+.013)/.064)**2+(y/.074)**2)-.91)*1.2))
        ridge=sum(h*max(0,1-abs(x*p+y*q+r)/w) for p,q,r,w,h in lines)
        up=.194*max(0,abs(y+.008)-.084)+.10*max(0,abs(x)-.083)
        up+=max(0,-x-.075)**1.22*(.65+.48*cos(61*y-1.8))
        up+=max(0,-y-.085)**1.1*(.41+.25*sin(74*x))
        up+=.004*(sin(146*x+22*y)*cos(35*y)+1)*.5
        crumple=.00132*(.5+.5*sin(633*x+cos(82*y))*sin(283*y-24*x))
        # A heel of the hand has pressed the front flap nearly flat.
        palm=.16+.84/(1+exp((x-.026+.43*y)*68))
        # The opening on the right has kept the last diagonal tuck.
        tuck=max(0,(y-x-.146))
        up+=.54*tuck**1.13+.009*exp(-((y-x-.173)/.006)**2)*min(1,tuck*50)
        tip=max(0,abs(x+.73*y)-.174)**1.11
        corner=.55*tip if y<0 else .31*tip
        z=.00031+e*(up*palm+ridge*(.56+.44*palm)+crumple*.71+corner)
        # the sheet kinks inward wherever it turns up
        return (x-.64*z*e*sin(16*x)+.24*max(0,y-.06)*e, y-.49*z*e*sin(17*y), z)
    v=[];cs=[]
    unfolded=[]
    nx,ny=96,82
    for j in range(ny):
        for i in range(nx):
            x=(i/(nx-1)-.5)*.267
            y=(j/(ny-1)-.5)*.224
            x+=rng.uniform(-.00081,.00081); y+=rng.uniform(-.00083,.00083)
            unfolded.append((x,y))
            xx,yy,z=pt(x,y)
            v.append((xx,yy,z))
            # grease wicked through the two torn fold lines and around the heel
            d=sin(435*x+79*y)*sin(285*y)*.19+1
            st=1-exp(-((x+.016)/.072)**4-(y/.069)**4)
            st*=1-.88*exp(-((x+.112*y+.073)/.007)**2-((y-.023)/.063)**4)
            st*=1-.89*exp(-((y-.16*x+.078)/.006)**2-((x-.005)/.081)**4)
            # Thin butter stain at the missing portion and two translucent finger marks.
            st*=1-.79*exp(-((x-.038+.26*y)/.015)**2-((y-.015)/.035)**4)
            st*=1-.71*exp(-((x+.086+.29*y)/.011)**2-((y-.052)/.02)**2)
            st*=1-.61*exp(-((x+.062-.24*y)/.021)**2-((y-.079)/.008)**2)
            st=min(1,st*d)
            tint=.98+rng.uniform(-.044,.03)
            cs.append(((.065+st*.212)*tint,(.045+st*.203)*tint,(.025+st*.191)*tint,.47+.368*st))
    o=mesh('Unfolded wax paper',v,faces(nx,ny),wax,par=a,smooth=True)
    vertex_color(o,cs)
    # A fine torn edge follows the four warped boundaries of the thin sheet.
    order=list(range(nx))+list(range(2*nx-1,nx*ny,nx))+list(range(nx*ny-2,nx*(ny-1)-1,-1))+list(range(nx*(ny-2),0,-nx))
    edge=line('Feathered edge',[v[i] for i in order],.00028,paper,a,0,True)
    draught(o,v,unfolded)
    draught(edge,[v[i] for i in order],[unfolded[i] for i in order])
    # The folds are not perfectly planar. Locate each crumb against the actual sheet.
    from mathutils.bvhtree import BVHTree
    surface=BVHTree.FromPolygons(v,faces(nx,ny))
    def contact(x,y):
        xx,yy,zz=pt(x,y)
        hit=surface.ray_cast(V((xx,yy,.16)),V((0,0,-1)))[0]
        return tuple(hit) if hit is not None else (xx,yy,zz)
    return contact

def foodmat(n,c,rough,scale,bump,sss=.12):
    m=mat(n,c,rough,0,scale,bump)
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Subsurface Weight'].default_value=sss
    p.inputs['Subsurface Radius'].default_value=(1,.63,.38)
    p.inputs['Subsurface Scale'].default_value=.0018
    return m

def breadmat():
    m=foodmat('Crumb and toast',(.66,.45,.26),.79,532,.00115,.25)
    nt=m.node_tree;p=nt.nodes.get('Principled BSDF')
    base=read_color(m)
    coord=nt.nodes.new('ShaderNodeTexCoord')
    air=nt.nodes.new('ShaderNodeTexVoronoi')
    air.inputs['Scale'].default_value=317
    nt.links.new(coord.outputs['Object'],air.inputs['Vector'])
    ramp=nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position=.104
    ramp.color_ramp.elements[0].color=(.16,.105,.071,1)
    ramp.color_ramp.elements[1].position=.388
    nt.links.new(air.outputs['Distance'],ramp.inputs[0])
    tint=nt.nodes.new('ShaderNodeMixRGB');tint.blend_type='MULTIPLY';tint.inputs[0].default_value=.871
    nt.links.new(base,tint.inputs[1]);nt.links.new(ramp.outputs[0],tint.inputs[2])
    nt.links.new(tint.outputs[0],p.inputs['Base Color'])
    a=nt.nodes.new('ShaderNodeBump'); a.inputs['Strength'].default_value=.71;a.inputs['Distance'].default_value=.0014
    nt.links.new(p.inputs['Normal'].links[0].from_socket,a.inputs['Normal'])
    nt.links.new(ramp.outputs[0],a.inputs['Height']); nt.links.new(a.outputs[0],p.inputs['Normal'])
    return m

def eaten(y):
    # Two scalloped bites with the separate incisors tearing through at different depths.
    return max(.0,sqrt(max(.0,.040**2-(y-.022)**2))-.001,sqrt(max(0,.0274**2-(y+.037)**2))-.003)+.0026*(.6*sin(482*y)+.25*sin(918*y+1.73))

def torn_crust(y):
    # Keep an unbitten crust at the far side, pinched between finger and thumb.
    return .0038*exp(-((y-.026)/.014)**2)+.0005*sin(y*227)

def last_bite(x,y):
    if y<=0:return y
    d=max(0,sqrt(max(0,.024**2-(x-.022)**2))-.0037)
    return y-(y/.061)**2*d*(1+.062*sin(727*x))

def outline(u,t):
    # Cut through the whole sandwich in one pass. The small crimp along the
    # two *uncut* edges is the shoulder of the loaf, compressed on the paper.
    y=.119*(t-.5)
    x=-.052+u*(.105-eaten(y))+(1-u)*torn_crust(y)
    x+=.002*sin(y*82-.8)+.002*sin(y*37)
    heel=max(0,1-u*4)
    y=last_bite(x,y)*(1-.102*heel**2)
    x+=.005*(2*t-1)**8*(1-2*u)
    x+=.0027*exp(-((y+.031)/.008)**2)*(1-u)**7
    y+=.0014*sin(112*x+.5)+.001*cos(208*x)
    return x,y

def toast_slice(a,m,top):
    rng=random.Random(SEED+819*top)
    nx,ny=34,57
    pts=[];f=[];colors=[]
    def point(i,j,h):
        u=i/(nx-1); t=j/(ny-1)
        x,y=outline(u,t)
        rnd=rng.uniform(-1,1)
        # Compression of the crust and torn edge.
        x+=rnd*(.00054+.00208*u**9+.00044*(y>.006)*(1-u)**6)
        y+=rng.uniform(-.00081,.00081)
        bevel=(2*h-1)**4
        x+=bevel*.002*(1-2*u)**9
        y+=bevel*.002*(1-2*t)**9
        thickness=(.0149+.002*cos(67*y)-.0012*sin(42*x))*(1-.38*u**6)
        z=.00069+h*thickness if not top else .0261+h*thickness
        if top:
            z+=.0025*cos(37*y)+.001*math.sin(47*x)+.00185*exp(-((x+.006)/.04)**2-(y/.057)**2)
            # At the bitten edge the slices almost meet. A shallow thumb
            # depression runs just inside the edge the operator was holding.
            z-=.0038*u**7+.0041*h*exp(-((x+.031+.35*y)/.011)**2-((y+.008)/.019)**2)
            z+=.00067*h*cos(166*x-71*y)*sin(182*y+9*x)
            x-=.0016;y+=.0012
        z+=rng.uniform(-.00065,.00065)*(.32+max(u**7,h*top))
        pts.append((x,y,z))
        crust=max(0,1-min(u*.097,t*.118,(1-t)*.118)/(.0096+.00183*sin(319*x+73*y)))
        crust=min(1,crust*(1.12+.15*rnd)) if not (t>.75 and x>-.003) else 0
        # Warm toasted ridges, floury spots, slightly greyer along the thumbprint.
        toast=(.91+.068*sin(x*92+cos(115*y))+.066*cos(136*y-23*x)+.04*sin(204*x+85*y))
        white=np.array((.397,.309,.222))*(1-.14*h*top)*toast
        brown=np.array((.109,.037,.013))*(1+.37*rnd)
        if u>.9:white*=1.16
        col=(white*(1-crust)+brown*crust)*rng.uniform(.77,1.15)
        colors.append((*col,1))
    for layer in (0,1):
        for j in range(ny):
            for i in range(nx):point(i,j,layer)
    f.extend(tuple(reversed(q)) for q in faces(nx,ny))
    f.extend(tuple(idx+nx*ny for idx in q) for q in faces(nx,ny))
    edge=list(range(nx))+list(range(2*nx-1,nx*ny,nx))+list(range(nx*ny-2,nx*(ny-1)-1,-1))+list(range(nx*(ny-2),0,-nx))
    prev=edge
    for h in (.13,.29,.44,.59,.74,.89,1):
        if h==1: nxt=[idx+nx*ny for idx in edge]
        else:
            nxt=list(range(len(pts),len(pts)+len(edge)))
            for idx in edge: point(idx%nx,idx//nx,h)
        f.extend((prev[i-1],prev[i],nxt[i],nxt[i-1]) for i in range(len(edge)))
        prev=nxt
    vertex_color(mesh('Torn sandwich bread',pts,f,m,par=a,smooth=True),colors)

def filling(a,n,m,z,h,span,tilt,phase):
    nx,ny=15,43;v=[]
    rng=random.Random(SEED+int(phase*181))
    for j in range(ny):
        t=j/(ny-1)
        for i in range(nx):
            u=i/(nx-1)
            x,y=outline(u,t)
            edge=(2*t-1)**8
            # Thin fillings can buckle, but all follow the teeth marks.
            xx=x+tilt*y*.53+.00165*sin(198*y+phase)+rng.uniform(-.00095,.00095)
            yy=y-tilt*x*.59+(t-.5)*(span-.119)+.0018*sin(134*x+phase)+.00083*cos(341*x)
            zz=z+.0013*sin(95*x+phase)*sin(73*y)
            zz+=.0025*(sin(173*y+phase)+.72*sin(127*x+phase))*(u**5+.76*edge)
            zz-=.0034*u**6+.00271*edge
            if n=='Lettuce':
                zz+=.0022*sin(435*y-93*x)*cos(191*x)*(u**4+.84*edge)
                xx+=.0021*exp(-((y+.029)/.014)**2)*u
            if n=='Cheddar':
                zz-=.00257*max(0,2*t-1)**6
            v.append((xx,yy,zz))
    o=mesh(n,v,faces(nx,ny),m,par=a,smooth=True)
    solid(o,h)

def crumbs(a,pt):
    rng=random.Random(SEED)
    crust=mat('Bread crust',(.273,.1,.022),.8,0,731,.00076)
    inside=mat('Crumbs',(.433,.286,.141),.8,0,570,.00061)
    for i in range(N_CRUMBS):
        x,y,r=[(-.066,.028,2.2),(-.076,.018,1.72),(-.083,.021,1.17),(.07,.041,1.77),(.061,.029,2.18),(.069,.021,1.15),(.088,.029,1.08),(.062,-.029,1.79),(.074,-.036,1.38),(.07,-.039,1.03),(-.09,.031,2.04),
            (-.084,.056,2.53),(-.082,.062,1.38),(-.091,.054,.86),(-.079,.049,.94),
            (-.044,.071,1.38),(-.042,.075,1.11),(-.052,.071,2.05),(-.039,.07,.65),
            (.032,-.068,2.45),(.039,-.074,1.33),(.042,-.071,.82),(.044,-.065,.92),
            (.035,-.074,1.05),(.074,-.013,2.25),(.077,-.008,.98),
            (-.070,.062,1.74),(-.068,.057,.9),(-.072,.055,1.47),
            (-.021,.079,1.9),(-.016,.081,1.05),(-.014,.082,.86),(-.012,.077,.67),
            (.025,.066,1.91),(.019,.059,1.3),(.021,.063,.95),(.029,.061,.84),(.031,.061,.71)][i]
        r*=.00148
        xx,yy,zz=pt(x,y)
        p=[(r*rr,r*h) for rr,h in ((.58,-.69),(1,-.23),(.91,.42),(.34,.81))]
        o=lathe('Shed crumb',(xx,yy,zz+.53*r),p,crust if i%3 else inside,a,(0,0,rng.random()*tau),7,deform=lambda r,z,q:r*rng.uniform(.65,1.3))
        o.scale.y=rng.uniform(.72,1.61)
        o.scale.z=.65 if i>10 else 1.
        if i>10:o.location.z-=.2*r

def supper():
    a=group('Lunch',(X+.487,Y-.149,Z),-.087)
    pt=waxpaper(a)
    stack=group('Ham and cheese',(-.011,.001,0),-.373,a)
    bread=breadmat()
    toast_slice(stack,bread,False)
    filling(stack,'Cheddar',foodmat('Sharp cheese',(.298,.208,.113),.505,376,.00026,.19),.0166,.0035,.122,.071,.1)
    ham=foodmat('Cured ham',(.257,.122,.105),.504,145,.00034,.33)
    filling(stack,'Ham fold',ham,.0202,.0042,.118,-.051,1.6)
    filling(stack,'Ham curl',ham,.023,.0038,.116,.069,3.15)
    filling(stack,'Lettuce',foodmat('Wilted lettuce',(.105,.131,.044),.4,382,.00069,.26),.0254,.0024,.127,-.071,4.34)
    toast_slice(stack,bread,True)
    crumbs(a,pt)

def handwriting(tag):
    import region_break_notes
    m=mat(tag,(.518,.447,.33),.754,0,257,.000076)
    nt=m.node_tree;p=nt.nodes.get('Principled BSDF')
    tx=nt.nodes.new('ShaderNodeTexImage')
    tx.image=region_break_notes.ink_sheet(tag,SEED);tx.extension='EXTEND'
    tone=tx.outputs[0]
    if tag=='House cues':
        # The re-used buff stock turns directly into the low work light.
        fade=nt.nodes.new('ShaderNodeMixRGB');fade.blend_type='MULTIPLY'
        fade.inputs[0].default_value=1
        fade.inputs[2].default_value=(.394,.361,.314,1)
        nt.links.new(tone,fade.inputs[1])
        tone=fade.outputs[0]
    nt.links.new(tone,p.inputs['Base Color'])
    return m

def stationery(n,a,m,size,animated=False):
    v=[];uv=[];second=[]
    nx,ny=(25,35) if animated else (9,16)
    for j in range(ny):
        for i in range(nx):
            u=i/(nx-1);w=j/(ny-1)
            x=(.5-u)*size[0];z=(w-.5)*size[1]
            h=.00046+.0006*(1-w)*(.96+sin(21*u+5*w))+.0023*(1-w)**4
            if animated:
                # The sheet was once folded to fit a pocket. A long soft dog-ear
                # stands proud of the clip board. Bend its first 31 mm on an arc,
                # then let the tip stir on the tangent, with no stretching.
                slope=.486
                length=sqrt(1+slope*slope)
                d=max(0,(.134-slope*u*size[0]-w*size[1])/length)
                def curl(theta):
                    r=.031/theta
                    phi=min(theta,d/r)
                    over=max(0,d-.031)
                    rise=r*(1-cos(phi))+over*sin(phi)+.00128*sin(22*u+2*theta)*over/.1
                    short=(d-r*sin(phi)-over*cos(phi))/length
                    return (x-slope*short,h+rise,z+short)
                v.append(curl(.878))
                second.append(curl(1.242))
            else:
                f=max(0,1-u*2.7-w*3.6)**2
                v.append((x-.0025*f,h*.5+.003*f,z+.005*f))
            uv.append((u,w))
    o=mesh(n,v,faces(nx,ny),m,par=a,smooth=True,uv=uv)
    if animated:
        o.shape_key_add(name='Basis')
        k=o.shape_key_add(name='Air')
        for pt,co in zip(k.data,second):pt.co=co
        for t in range(-8,b.TOTAL+13,3):
            gust=(.5+.5*sin(.068*t+.6*sin(.16*t)))**4
            k.value=.22+.05*sin(.51*t)+.12*sin(.203*t+.93)+gust*(.38+.114*sin(.64*t-.6))
            k.keyframe_insert(data_path='value',frame=t)
        sk=o.data.shape_keys;sk.name=P+'Exhaust draught'
        sk.animation_data.action.name=P+'Cue corner lifts'
        b.story(sk)
    return solid(o,.0002)

def board_clip(a):
    for s in (-1,1):
        cyl('Clip rivet',(.031*s,.008,.14),.004,.009,chrome,a,FORWARD,N=16)
    box('Steel clip base',(0,.0067,.139),(.085,.003,.038),steel,a,.0013)
    box('Press lever',(0,.019,.149),(.087,.0038,.045),chrome,a,.0014,(-.41,0,0))
    box('Jaw',(0,.0093,.128),(.089,.005,.005),steel,a,.002)
    cyl('Hinge pin',(0,.0142,.141),.0045,.101,black,a,(0,pi/2,0),N=20)
    for x in (-.034,0,.034):
        cyl('Clip barrel',(x,.0142,.141),.006,.026,chrome,a,(0,pi/2,0),N=18)
    for i in (-1,0,1):
        line('Pressing',[(.019*i,.021,.147),(.019*i,.0299,.166)],.0014,steel,a,0)
    line('Hanger',bend([(-.015,.004,.157),(-.015,.002,.178),(0,.002,.185),(.015,.002,.178),(.015,.004,.157)],20),.002,steel,a)
    cyl('Peg',(0,-.001,.18),.0037,.017,steel,a,FORWARD,N=16)
    cyl('Peg head',(0,.007,.18),.006,.0026,brass,a,FORWARD,N=16)

def short_pencil():
    a=group('Short pencil',(X+.67,Y-.164,Z+.00348))
    a.rotation_euler=(0,pi/2,-1.032)
    ochre=mat('Stripped ochre',(.351,.104,.016),.35,0,101,.000093)
    cedar=mat('Cut cedar',(.493,.28,.133),.68,0,163,.00016)
    eraser=mat('Hard eraser',(.221,.078,.054),.83,0,233,.00027)
    # use hexagonal flats aligned to the table
    p=lathe('Carpenter yellow',ZERO,[(.00383,-.041),(.00394,-.038),(.00394,.047),(.0038,.049)],ochre,a,N=6,rot=(0,0,pi/6))
    for poly in p.data.polygons:poly.use_smooth=False
    p=lathe('Shavings',ZERO,[(.001,-.053),(.00384,-.041),(.00386,-.04)],cedar,a,N=6,rot=(0,0,pi/6))
    for poly in p.data.polygons: poly.use_smooth=False
    lathe('Graphite',ZERO,[(.0004,-.0562),(.00112,-.052)],ink,a,N=12)
    cyl('Aluminium ferrule',(0,0,.051),.004,.014,chrome,a,N=16)
    for h in (.045,.0468,.054,.0558):cyl('Ferrule bead',(0,0,h),.00423,.00067,steel,a,N=16)
    lathe('Eraser',ZERO,[(.00353,.057),(.00356,.061),(.00312,.0622),(.0023,.0629)],eraser,a,ZERO,N=14)
    for i in range(4):
        line('Tooth mark',[(.003155,-.0013,.025+i*.003),(.0035,.00027,.024+i*.003)],.00029,cedar,a,0)

def paperwork():
    x=b.CUE_LAMP[0]
    a=group('Evening show',(x,BACK+.0084,1.244))
    a.rotation_euler.y=.028
    box('Hardboard',ZERO,(.233,.009,.333),clay,a,w=.003)
    box('Lost sheet',(0,.005,-.007),(.206,.00042,.286),paper,a,w=.0001,rot=(0,.021,0))
    cue=group('Under clip',(0,.0056,-.006),par=a)
    cue.rotation_euler.y=-.016
    stationery('Cue list',cue,handwriting('House cues'),(.211,.286),True)
    board_clip(a)
    log=group('Log',(x-.289,BACK+.0008,1.352))
    log.rotation_euler.y=-.039
    stationery('Carbon log',log,handwriting('Carbons'),(.142,.202))
    cyl('Log tack',(0,.002,.093),.004,.005,brass,log,FORWARD,N=16)
    short_pencil()

def dial(a):
    # Operator side (+Y). A rubbed dark wheel above a numbers plate with true open finger holes.
    b0=group('Dial assembly',(0,.089,-.004),par=a)
    lathe('Dial base',ZERO,[(.056,0),(.057,.012),(.058,.014),(.058,.021),(.056,.023),(.052,.028),(.051,.03)],black,b0,FORWARD,N=64)
    numbers=mat('Ivory dial',(.506,.437,.317),.48,0,86,.000071)
    cyl('Number plate',(0,.030,0),.054,.003,numbers,b0,FORWARD,N=64)
    cyl('Dark stop seat',(0,.032,0),.024,.005,steel,b0,FORWARD,N=48)
    v=[];f=[]; digits=[]
    glyphs=['133039','021050620969','00602455675909','4006665069','6010044456684909','50301205194967654415','006029','305153150729596634032030','642505021040626638','2410030719496762503024']
    step=tau/12
    # Sectors connect each hole to a whole wedge, with a two-sector gap for the finger stop.
    def pt(q,r,y):return (-cos(q)*r,y,sin(q)*r)
    for j in range(12):
        q=.96+j*step
        boundary=[pt(q+step*(i/8-.5),.045,.039) for i in range(8)]
        boundary.extend(pt(q+step*.5,.045-.022*i/4,.039) for i in range(4))
        boundary.extend(pt(q+step*(.5-i/8),.023,.039) for i in range(8))
        boundary.extend(pt(q-step*.5,.023+.022*i/4,.039) for i in range(4))
        off=len(v); v.extend(boundary)
        if j>=N_DIAL:
            for h in range(8):f.append((off+h,off+h+1,off+19-h,off+20-h))
            continue
        c=V(pt(q,.0346,.039))
        for i,vec in enumerate(boundary):
            v.append(tuple(c+(V(vec)-c).normalized()*.0081))
            f.append((off+i,off+(i+1)%24,off+24+(i+1)%24,off+24+i))
        X0,_,Z0=pt(q,.0497,.032)
        g=glyphs[j]
        digits.append([(X0-.000763*(float(x)-3),.03179,Z0-.000734*(float(z)-4)) for x,z in zip(g[::2],g[1::2])])
    wheel=mesh('Finger wheel',v,f,black,par=b0)
    weld=wheel.modifiers.new('Cast','WELD');weld.merge_threshold=.000025
    solid(wheel,.0046);bevel(wheel,.00046,2)
    paths('Numerals',digits,.00054,ink,b0)
    cyl('Card cup',(0,.038,0),.0238,.007,chrome,b0,FORWARD,N=48)
    cyl('Card bezel',(0,.041,0),.0215,.003,black,b0,FORWARD,N=48)
    m=handwriting('Exchange')
    rim=[(-cos(t),sin(t)) for t in np.linspace(0,tau,40,endpoint=False)]
    mesh('Operator extension',[(x*.019,.043,z*.019) for x,z in rim],[tuple(range(len(rim)))],m,par=b0,uv=[(.5-.5*x,.5+.5*z) for x,z in rim])
    line('Return stop',[(-.049,.026,-.027),(-.049,.047,-.027),(-.033,.047,-.017),(-.029,.046,-.015)],.0028,chrome,b0,2)

def receiver(a):
    # moulded bakelite strap bowing out between two cylindrical ends
    v=[];f=[]
    sections=32; sides=16
    for i in range(sections+1):
        t=2*i/sections-1
        z=t*.099
        for j in range(sides):
            q=tau*j/sides
            x=.092+.003*sin(3*t)+(.013+.01*t**4)*math.copysign(abs(cos(q))**.635,cos(q))
            y=.119-.023*t**2+(.011+.013*t**4)*math.copysign(abs(sin(q))**.61,sin(q))
            v.append((x,y,z))
    mesh('Hanging receiver',v,faces(sides,sections+1,True),black,par=a,smooth=True)
    for s in (-1,1):
        p=group('Transducer',(.092+.002*s,.046,.094*s),par=a)
        p.rotation_euler.x=.123*s
        lathe('Handset cap',ZERO,[(.021,0),(.03,.002),(.031,.005),(.031,.012),(.03,.015),(.028,.0165),(.0285,.018),(.03,.020),(.029,.036),(.026,.051),(.019,.066),(.012,.071),(.003,.072)],black,p,FORWARD,N=40)
        cyl('Mould seam',(0,.017,0),.029,.00146,rubber,p,FORWARD,N=40)
        for i in range(6):
            cyl('Sound port',(.009*cos(tau*i/6),-.0001,.009*sin(tau*i/6)),.002,.0005,rubber,p,FORWARD,N=10,w=0)
    for y in (.065,.093):
        box('Hook switch',(.077,y,.055),(.063,.013,.014),chrome,a,.005)
    box('Fork',(.089,.076,.051),(.029,.059,.013),chrome,a,.004)

def phone_cord(a):
    axis=[(.091,.09,-.121),(.096,.102,-.16),(.1,.104,-.21),(.094,.091,-.278),(.103,.081,-.36),(.093,.065,-.416),(.064,.047,-.43),(.035,.037,-.405),(.025,.037,-.354),(.03,.046,-.284),(.025,.049,-.211),(.025,.053,-.164),(.015,.049,-.122)]
    wire=[]
    for i in range(N_COILS*12+1):
        t=i/(N_COILS*12)
        p=interp(axis,t)
        d=(interp(axis,t+.0005)-interp(axis,t-.0005)).normalized()
        e=d.cross(V((0,1,0))).normalized()
        f=d.cross(e)
        r=min(1,26*t,26*(1-t))*.0061
        wire.append(p+r*(sin(t*tau*N_COILS)*e+cos(t*tau*N_COILS)*f))
    line('Retractile telephone lead',wire,.00187,black,a,1)
    tape=mat('Worn electrical tape',(.046,.041,.029),.368,0,340,.000174)
    for j in range(4):
        cyl('Black tape repair',interp(axis,.018+j*.009),.00828,.00734,tape,a,(.25,.08-.05*j,0),N=16)
    for p in (axis[0],axis[-1]): cyl('Cord relief',p,.0063,.023,rubber,a,N=16)

def wall_phone():
    a=group('Wall phone',(b.BENCH_MAX-.133,BACK,1.452))
    box('Back plate',(0,.007,0),(.126,.016,.241),steel,a,w=.005)
    box('Casing',(0,.05,0),(.133,.091,.254),black,a,w=.018,k=7)
    box('Base rim',(0,.012,0),(.132,.014,.249),black,a,w=.005)
    box('Number plate block',(0,.089,-.001),(.116,.017,.152),black,a,w=.008)
    for z in (-.076,.076):
        cyl('Set screw',(0,.098,z),.0035,.003,steel,a,FORWARD,N=14)
        box('Slot',(0,.0996,z),(.0052,.00051,.0006),rubber,a,.0002,(0,.4,0))
    dial(a);receiver(a);phone_cord(a)

def cushion(a):
    seam=mat('Vinyl welting',(.027,.036,.029),.333,0,280,.00016)
    def pad_radius(r,z,q):
        bunch=.00134*max(0,sin(31*q+.3)+.52*sin(14*q+.2))**1.7*exp(-((z-.714)/.013)**2)
        return r-bunch-.0012*exp(-((q-5.01)/.18)**2)
    lathe('Pad',ZERO,[(.177,.679),(.189,.68),(.196,.684),(.201,.689),(.202,.696),(.203,.71),(.202,.717),(.2,.724),(.197,.729),(.192,.732),(.184,.734),(.16,.7353),(.127,.7346),(.078,.7325),(.026,.732)],leather,a,N=160,deform=pad_radius)
    def track(q,z):
        r=pad_radius(.2005,z,q)+.00038*sin(q*5)
        return (r*cos(q),r*sin(q),z+.0006*sin(8*q+.5))
    line('Welt',[track(i*tau/136,.7237) for i in range(136)],.00213,seam,a,1,True)
    line('Staple line',[track(i*tau/120,.689) for i in range(120)],.00162,seam,a,1,True)
    # A small split at the stressed lip, with the canvas backing peeping through.
    tear=[track(q,.724+.00056*sin(93*q)) for q in np.linspace(4.53,4.68,16)]
    line('Split vinyl',tear,.00229,rubber,a)
    backing=mat('Backing',(.138,.115,.084),.91)
    line('Exposed seat backing',[(p[0],p[1]-.00168,p[2]-.0006) for p in tear[4:14]],.00128,backing,a)
    box('Padded back',(0,.21,.946),(.358,.068,.176),leather,a,w=.028,k=6)
    loop=[]
    for q in range(4):
        for angle in np.linspace(q*pi/2,(q+1)*pi/2,10):
            loop.append(((1 if q in (0,3) else -1)*.151+.0247*cos(angle),.190,.946+(.06 if q<2 else -.06)+.0247*sin(angle)))
    line('Back welt',loop,.0027,seam,a,1,True)

def stool():
    a=group('Stool',b.STOOL,TURN)
    for i in range(N_FEET):
        u=(i+.5)*tau/N_FEET
        leg=group('Leg',ZERO,u,a)
        # Splayed cold rolled tube swaged into a rubber shoe
        line('Tubing',bend([(.284,0,.009),(.249,0,.207),(.171,0,.609),(.147,0,.667),(.072,0,.674)]),.012,steel,leg,2)
        lathe('Ferrule',(.284,0,0),[(.016,0),(.018,.001),(.018,.006),(.016,.01),(.015,.029),(.016,.033),(.016,.036),(.014,.037)],rubber,leg,N=20)
        cyl('Bright leg tip',(.278,0,.04),.0127,.008,chrome,leg,(0,-.173,0),N=16)
        cyl('Weld button',(.258,0,.207),.006,.008,steel,leg,(0,pi/2,0),N=16)
        box('Seat lug',(.143,0,.654),(.047,.052,.014),enamel,leg,w=.004)
        cyl('Locknut',(.137,0,.645),.01,.008,steel,leg,N=6)
    line('Foot rail',[(.244*cos(tau*j/72),.244*sin(tau*j/72),.207) for j in range(72)],.009,chrome,a,2,True)
    cyl('Seat shell',(0,0,.673),.19,.027,enamel,a,w=.007,N=64)
    for s in (-1,1):
        line('Stanchion',bend([(.105*s,.056,.66),(.105*s,.153,.662),(.105*s,.194,.721),(.105*s,.214,.958)]),.012,chrome,a,2)
        cyl('Stay lock',(.105*s,.198,.743),.014,.03,steel,a,(-.083,0,0),N=20)
        cyl('Clamp bolt',(.105*s,.181,.743),.006,.01,brass,a,FORWARD,N=8)
    cushion(a)
    return a

def wale_image(ribbing):
    # A row of knit Vs is staggered from the heel of the previous row. Softer, wider ribs along the edges.
    N=512
    u=np.arange(N)/N
    x,y=np.meshgrid(u,u)
    j=17 if not ribbing else 14
    t=x*j+.038*np.sin(tau*(3*y+2*x))+.025*np.sin(tau*(11*y-7*x))
    fibre=2*np.abs((t+.5)%1-.5)
    phase=23*y-.57*fibre+.042*np.sin(tau*(3*x+2*y))
    stitch=np.sin(phase*tau)*.5+.5
    column=(.5-.5*np.cos(tau*(fibre+.03*stitch)))**.4
    ht=(.44+.56*stitch)*column
    if ribbing:
        ht=.8*(.5+.5*np.cos(tau*t))**.65+.2*ht
    else:
        val=(.5+.5*np.cos(tau*t))**.35
        ht=.52*ht+.32*val+.16*(.5+.5*np.cos(tau*5*x))
    ht=np.clip(ht+np.random.default_rng(SEED+4).normal(0,.058,(N,N)),0,1)
    im=bpy.data.images.new(P+('Rib' if ribbing else 'Stockinette'),N,N,alpha=False)
    im.colorspace_settings.name='Non-Color'
    pix=np.ones((N,N,4),np.float32);pix[:,:,:3]=ht[:,:,None]
    im.pixels.foreach_set(pix.ravel());im.pack()
    return im

def warm_wool():
    """Dye photographed fibre, combine its relief with loops in the heavier knit."""
    import assets
    maps=[]
    for role in ('color','disp'):
        im=bpy.data.images.load(assets.path('cotton_jersey',role),check_existing=False)
        im.name=P+'jersey_'+role
        im.colorspace_settings.name='sRGB' if role=='color' else 'Non-Color'
        maps.append(im)
    for i,m in enumerate((knit,rib)):
        nt=m.node_tree; p=nt.nodes.get('Principled BSDF')
        tc=nt.nodes.new('ShaderNodeTexCoord')
        def texture(im,scale):
            sz=nt.nodes.new('ShaderNodeVectorMath');sz.operation='MULTIPLY'
            sz.inputs[1].default_value=(scale,scale,1.)
            nt.links.new(tc.outputs['UV'],sz.inputs[0])
            a=nt.nodes.new('ShaderNodeTexImage');a.image=im
            nt.links.new(sz.outputs[0],a.inputs[0]);return a.outputs[0]
        def mix(mode,x,y,f):
            a=nt.nodes.new('ShaderNodeMixRGB');a.blend_type=mode
            a.inputs[0].default_value=f
            nt.links.new(x,a.inputs[1])
            if isinstance(y,tuple):a.inputs[2].default_value=y
            else:nt.links.new(y,a.inputs[2])
            return a.outputs[0]
        dye=(.157,.142,.139,1) if not i else (.132,.113,.099,1)
        body=mix('MULTIPLY',texture(maps[0],1.62),dye,1)
        wales=texture(wale_image(i),11.5)
        h=mix('MIX',texture(maps[1],1.62),wales,.81)
        # Heathered two-ply wool. Dye wears first on raised wales, on elbows
        # and where the operator has rubbed the cuff against the bench.
        yarn=mix('MULTIPLY',body,wales,.69)
        fleck=nt.nodes.new('ShaderNodeTexNoise')
        fleck.inputs['Scale'].default_value=287
        fleck.inputs['Detail'].default_value=1.8
        nt.links.new(tc.outputs['Object'],fleck.inputs[0])
        wool=nt.nodes.new('ShaderNodeValToRGB')
        wool.color_ramp.elements[0].color=(.51,.48,.44,1)
        wool.color_ramp.elements[0].position=.35
        wool.color_ramp.elements[1].position=.66
        wool.color_ramp.elements[1].color=(1.43,1.52,1.57,1)
        nt.links.new(fleck.outputs[0],wool.inputs[0])
        yarn=mix('MULTIPLY',yarn,wool.outputs[0],.75)
        worn=nt.nodes.new('ShaderNodeAttribute')
        worn.attribute_name=P+'Fade'
        mottle=mix('MULTIPLY',yarn,(1.33,1.45,1.59,1),.5)
        nt.links.new(worn.outputs['Fac'],mottle.node.inputs[0])
        nt.links.new(mottle,p.inputs['Base Color'])
        bump=nt.nodes.new('ShaderNodeBump');bump.inputs['Distance'].default_value=.00194
        bump.inputs['Strength'].default_value=.91
        nt.links.new(h,bump.inputs['Height']);nt.links.new(bump.outputs[0],p.inputs['Normal'])
        p.inputs['Sheen Weight'].default_value=.222
        p.inputs['Sheen Tint'].default_value=(.435,.348,.285,1)

def rubbed_thin(src,sleeves,idx):
    # Dye loss follows the pattern rather than a world-space height.
    weight=np.zeros(len(src.data.vertices),np.float32)
    for s in sleeves:
        for j in range(43):
            for i in range(20):
                e=.56*exp(-((j-16)/5.3)**2)*(.78+.22*cos((i-4)*pi*.1))
                c=.51*exp(-((j-41)/4.1)**2)
                shoulder=.32*exp(-((j-3)/3.8)**2)
                weight[s+j*20+i]=(e+c+shoulder)*(.9+.16*sin(3*i+.6*j))
    for (i,j),k in idx.items():
        weight[k]=.27*exp(-((j-45)/3.4)**2)+.22*exp(-((j-82)/4.5)**2)
    attr=src.data.attributes.new(P+'Fade','FLOAT','POINT')
    attr.data.foreach_set('value',weight)

def cloth_point(grid,u,v,wrap=False):
    # Smooth limit point and normal of a regular patch of the knitted panel.
    # Threadwork follows this surface even round a crease.
    def basis(t):
        k=math.floor(t)
        f=t-k
        return k-1,((1-f)**3/6,(4-6*f*f+3*f**3)/6,(1+3*f+3*f*f-3*f**3)/6,f**3/6),(-.5*(1-f)**2,1.5*f*f-2*f,.5+f-1.5*f*f,.5*f*f)
    i,ax,dx=basis(u)
    j,ay,dy=basis(v)
    p=V();a=V();b=V()
    for r in range(4):
        row=grid[max(0,min(len(grid)-1,j+r))]
        for c in range(4):
            pt=row[(i+c)%len(row) if wrap else max(0,min(len(row)-1,i+c))]
            p+=pt*(ax[c]*ay[r]);a+=pt*(dx[c]*ay[r]);b+=pt*(ax[c]*dy[r])
    return p,a.cross(b).normalized()

def bound_slits(a,vtx):
    recess=mat('Inset slit',(.009,.006,.004),.964)
    seam=mat('Buttonhole stitch',(.106,.059,.032),.84,0,211,.00051,.21)
    grid=[vtx[i:i+8] for i in range(0,len(vtx),8)]
    inner=[];outer=[]
    for h in range(N_BUTTONS):
        def xy(u,v,z):
            p,n=cloth_point(grid,3.32+u,16+h*7+v+.022*u)
            return p+n*z
        for side in (-1,1):
            inner.append([xy(u,0,.00214*side) for u in np.linspace(-1.33,1.33,8)])
            outer.append([xy(1.52*cos(t),.193*sin(t),.00287*side) for t in np.linspace(0,tau,23)])
    paths('Buttonhole',inner,.00174,recess,a,0)
    paths('Whipstitched slit',outer,.00099,seam,a,0)

def horn_buttons(a,button_locs):
    horn=mat('Marbled horn',(.085,.039,.017),.272,.01,236,.000133)
    thread=mat('Flax thread',(.261,.146,.07),.71)
    for i,(p,nor) in enumerate(button_locs):
        t=group('Sewn button',p,0,a)
        t.rotation_euler=nor.to_track_quat('Z','Y').to_euler()
        t.rotation_euler.rotate_axis('Z',i*.62)
        if i==2:
            # The fastening was lost near the waist, leaving the four tacks.
            paths('Broken button thread',[
                [(-.002,-.002,-.004),(-.002,-.002,.001),(.002,.002,.0018),(.002,.002,-.004)],
                [(.002,-.002,-.004),(.002,-.002,0),(-.002,.002,.002),(-.006,.003,.003),(-.009,.002,.001)],
                [(-.002,.002,-.004),(-.002,.002,0),(.003,.005,.003),(.004,.009,.001),(.007,.012,-.001)]
            ],.00088,thread,t,1)
            continue
        t.rotation_euler.rotate_axis('Y',.13*cos(1.84*i))
        lathe('Rimmed horn button',ZERO,[(.0087,-.0025),(.0104,-.0018),(.01096,.0002),(.0107,.0015),(.0101,.0024),(.008,.0026),(.007,.0015),(.0065,.00065),(.005,.0003)],horn,t,N=24)
        dots=[]
        for d in (-.002,.002):
            for y in (-.002,.002):cyl('Eyelet',(d,y,.00042),.0012,.00038,black,t,N=8,w=0)
            dots.append([(d,-.002,.00064),(d,0,.00159),(d,.002,.00064)])
        paths('Thread crosses',dots,.00063,thread,t)

def neckband(a,v,idx,src):
    """Extra double layer of ribbing with a turned binding along the V."""
    buttons=[]
    for side in (1,-1):
        row=[]
        for j in range(41,88):
            centre=5-min(1,(j-40)/27)*4
            first=round(centre)
            def sample(d):
                u=max(0,int(d))
                lo=idx[18+side*(first+u),j]
                hi=idx[18+side*(first+u+1),j]
                p=V(v[lo]).lerp(V(v[hi]),d-u)
                normal=src.data.vertices[lo].normal.lerp(src.data.vertices[hi].normal,d-u).normalized()
                return p+normal*.0037
            row.append([sample(centre-first+.57*i-.59) for i in range(8)])
        def smooth_row(i,j):
            return row[j][i]*.54+.23*(row[max(0,j-1)][i]+row[min(len(row)-1,j+1)][i])
        vtx=[smooth_row(i,j) for j in range(len(row)) for i in range(8)]
        uv=[(.00785*i,j*.0154) for j in range(len(row)) for i in range(8)]
        f=faces(8,len(row))
        if side==1:f=[tuple(reversed(q)) for q in f]
        o=mesh('Ribbed placket',vtx,f,rib,par=a,smooth=True,uv=uv)
        sub=o.modifiers.new('Ease','SUBSURF');sub.levels=1;sub.render_levels=1
        solid(o,.0042)
        piping=mat('Bound seam '+str(side),(.049,.026,.015),.74,0,402,.00091,.16)
        for i in (0,7):
            line('Bound seam',bend([vtx[k] for k in range(i,len(vtx),8)],72),.00214,piping,a,1)
        for j in range(N_BUTTONS):
            k=(16+j*7)*8+3
            norm=o.data.vertices[k].normal.copy()
            pos=(vtx[k+8]+vtx[k-8]+vtx[k+1]+vtx[k-1]+6*vtx[k])*.1
            if side==1:
                buttons.append((pos+norm*(.00586 if j in (1,2) else .00475),norm))
        if side==-1:bound_slits(a,vtx)
    horn_buttons(a,buttons)

def sleeve_repairs(a,v,sleeves,src):
    # The right sleeve has slipped over the back; left forearm was mended in mismatched yarn.
    repair=mat('Darning wool',(.097,.064,.043),.84,0,172,.00088,.16)
    piping=mat('Cuff binding',(.057,.028,.014),.87,0,340,.00053,.18)
    for start in sleeves:
        for j in (38,42):
            p=[V(v[start+j*20+i]) for i in range(20)]
            line('Turned cuff',p,.00242,piping,a,1,True)
        p=[V(v[start+j*20+9]) for j in range(5,40)]
        line('Underarm seam',bend(p,48),.0027,piping,a,1)
    # One loose strand caught on the outside edge of the cuff, quite clear
    # of the seat. The free half quivers in the same draught as the sheet.
    v0=V(v[sleeves[-1]+42*20+16])
    strand=mat('Frayed wool',(.164,.094,.049),.81,0,167,.00066,.29)
    points=bend([v0+V(d) for d in [(0,0,0),(-.007,-.009,-.002),(-.011,-.015,-.008),
        (-.007,-.012,-.012),(-.005,-.008,-.007),(-.013,-.011,-.011),
        (-.019,-.013,-.026),(-.021,-.017,-.042),(-.024,-.021,-.048),(-.027,-.022,-.046)]],36)
    o=line('Loose end',points,.00113,strand,a,1)
    for j,pt in enumerate(o.data.splines[0].points):
        pt.radius=1.0-.52*(j/36)**4
    o.shape_key_add(name='Basis')
    k=o.shape_key_add(name='Loose ply')
    for j,p in enumerate(k.data):
        p.co=points[j]+V((-.008,-.005,.002))*(j/36)**2.4
    for t in range(-9,b.TOTAL+12,3):
        k.value=.37+.132*sin(t*.282+.34)+.21*sin(.13*t+.82*sin(t*.073))+.11*cos(.506*t)
        k.keyframe_insert(data_path='value',frame=t)
    sk=o.data.shape_keys;sk.name=P+'Cuff end'
    sk.animation_data.action.name=P+'Stray yarn'
    b.story(sk)
    # The darn was worked over a worn patch with slightly paler stock.
    start=sleeves[1]
    grid=[[V(v[start+j*20+i]) for i in range(20)] for j in range(43)]
    def sample(x,y,h=.00324):
        p,n=cloth_point(grid,3.82+1.14*x*(1-.205*y*y)-.27*y,15.74+1.38*y+.152*x,True)
        return p+n*h
    under=[];over=[];stitches=[]
    for j in range(15):
        y=2*j/14-1+.031*sin(3.5*j)
        under.append([sample(1.79*(2*i/13-1)+.058*sin(2*j),y+.059*sin(i*.92+j)+.025*sin(2*i),.00326+.00034*(-1)**(i+j)) for i in range(14)])
    for i in range(12):
        x=(2*i/11-1)*1.72+.055*sin(14.72*i)
        over.append([sample(x+.069*sin(1.63*j+.72*i),2*j/14-1+.063*sin(2*i),.00324-.00036*(-1)**(i+j)) for j in range(15)])
    for j in (0,2,3,6,9,11,13):
        for s in (-1,1):
            stitches.append([sample(s*x,2*j/14-1+.055*sin(x*4),h) for x,h in [(1.4,.0033),(1.8,.0045),(2.17,.0013)]])
    pale=mat('Unmatched darning wool',(.136,.092,.067),.91,0,239,.00087,.21)
    darn=paths('Darned elbow',under,.00136,repair,a)
    cross=paths('Crossed yarn',over,.00118,pale,a)
    for work in (darn,cross):
        for j,st in enumerate(work.data.splines):
            for i,pt in enumerate(st.points):
                pt.radius=1+.17*sin(1.83*j+i*.4)+.14*cos(i*1.15+j)
    paths('Loose stitches',stitches,.00085,pale,a)

def seams(a,v,idx,sleeves):
    # Close the side of the garment beneath each arm. Keep the seat visible in the open V.
    for s,start in zip((1,-1),sleeves):
        row=[];uv=[]
        for j in range(32):
            low=V(v[idx[18+s*18,j]])
            high=V(v[idx[18+s*18,87-j]])
            for k in range(10):
                t=k/9
                p=low.lerp(high,t)
                drape=sin(t*pi)
                p.x+=s*drape*(.023+.011*sin(t*5*pi+.12*j)+.008*sin(.31*j+10*t))
                p.z-=drape*(.063-.00163*j+.008*sin(1.87+.38*j+11*t))
                if p.z<.734 and abs(p.y)<.202:
                    p.x=s*max(s*p.x,sqrt(.205**2-p.y**2))
                row.append(tuple(p));uv.append((.021*k,.0154*j))
        o=mesh('Soft return',row,faces(10,32),knit,par=a,smooth=True,uv=uv)
        sub=o.modifiers.new('Seam ease','SUBSURF');sub.levels=1;sub.render_levels=1
        solid(o,.003)
        # Rib welt where sleeve meets shoulder
        p=[V(v[start+3*20+i]) for i in range(20)]
        line('Sleeve join',p,.0033,knit,a,1,True)

def wear_at_cuffs(a,src,v,idx,sleeves):
    # Loops snag most at the outer forearm, collar and tips of the cuffs.
    rng=random.Random(SEED+341)
    light=[];dark=[]
    for j in range(N_SNAGS):
        if j%3:
            start=rng.choice(sleeves)
            k=start+rng.randint(1,18)+20*rng.choice((rng.randint(17,23),rng.randint(38,41),rng.randint(1,8)))
            adjacent=k+20
            prev=k-20
        else:
            i=rng.choice((5,9,26,30))
            row=rng.randint(39,74)
            k=idx[i,row]
            adjacent=idx[i,row+1];prev=idx[i,row-1]
        n=src.data.vertices[k].normal
        axis=V(v[adjacent]-v[prev]).normalized()
        across=axis.cross(n).normalized()
        p=V((v[k]*8+v[k-1]+v[k+1]+v[adjacent]+v[prev])/12)+n*.00165
        p+=axis*rng.uniform(-.006,.006)+across*rng.uniform(-.005,.005)
        run=axis*rng.uniform(-.003,.003)+across*rng.uniform(-.005,.005)
        h=rng.uniform(.0011,.0037)
        strand=[p-run,p-run*.4+n*h,p+.63*run+n*(h*1.13),p+run*1.23+n*.0004]
        (light if j%5==0 else dark).append(strand)
    hairs=mat('Pale fibre',(.167,.103,.066),.91,0,0,0,.29)
    nep=mat('Short pile',(.087,.047,.023),.78,0,0,0,.26)
    paths('Snagged loops',light,.000365,hairs,a)
    paths('Raised nap',dark,.000422,nep,a)
    # Pills collect in groups along the rubbing surfaces of the forearms and
    # the turned cuff. Fine curled ends interrupt the silhouette in grazing light.
    grids=[[[V(v[start+j*20+i]) for i in range(20)] for j in range(43)] for start in sleeves]
    lint=mat('Sun bleached ply',(.198,.144,.093),.91,0,0,0,.352)
    fluffy=mat('Tobacco marl',(.116,.076,.048),.93,0,0,0,.32)
    vertices=[];polys=[];slots=[]
    def append(face,slot):
        polys.append(face)
        slots.append(slot)
    # Uneven distribution, clustered on the outer section of the bent arm,
    # also sparse on the other shoulder and the underside of the seam.
    for cluster in range(85):
        seated=cluster%4!=0
        x,y=rng.choice([(4,8),(8.95,12),(6,16),(9,20),(7,34),(11,39),(16,41)]) if seated else rng.choice([(5,4),(9,9),(5,12),(3,19)])
        x+=rng.gauss(0,1.68)
        y+=rng.gauss(0,1.7)
        for j in range(12):
            q=x+rng.gauss(0,.86)
            t=min(41.91,max(.27,y+rng.gauss(0,1.49)))
            g=grids[int(seated)]
            p,n=cloth_point(g,q,t,True)
            dr=V((rng.uniform(-1,1),rng.uniform(-1,1),rng.uniform(-1,1)))
            u=n.cross(dr).normalized()
            w=n.cross(u)
            p+=n*.002
            k=len(vertices)
            col=rng.choices((0,1,2),weights=(.5,.35,.15))[0]
            if j<3:
                r=rng.uniform(.00071,.00199)
                # Non-circular tangle of short yarn.
                vertices.extend([p+r*1.48*n,p+r*u,p+.83*r*w,p-r*u*1.28,p-r*.87*w,p-.7*r*n])
                for m in range(4):
                    i=k+m+1;l=k+1+(m+1)%4
                    append((i,l,k),col)
                    append((l,i,k+5),col)
            else:
                # Two tapered bends per loose fibre.
                width=rng.uniform(.00015,.00046)
                height=rng.uniform(.0022,.0051)
                reach=rng.uniform(.0012,.0062)
                f=p+n*height*.81+u*reach*.31
                end=p+n*height+u*reach+w*rng.uniform(-.002,.002)
                vertices.extend([p-w*width,p+w*width,f+w*width*.68,f-w*width*.68,end])
                append((k,k+1,k+2,k+3),col)
                append((k+3,k+2,k+4),col)
    pills=mesh('Pilling and loose fibres',vertices,polys,nep,par=a,smooth=True)
    pills.data.materials.append(fluffy)
    pills.data.materials.append(lint)
    pills.data.polygons.foreach_set('material_index',np.array(slots,dtype=np.int32))

def cardigan(a):
    """Back up over the rail, notch at the neck, two fronts left open. Sleeve on left drops on seat."""
    import region_break_drape
    warm_wool()
    v=region_break_drape.points()
    uv=[]; f=[]; idx={}; ribbed=[]
    for j in range(88):
        w=max(0,round(5-min(1,(j-40)/27)*4)) if j>40 else 0
        for i in range(37):
            if abs(i-18)<w:continue
            idx[i,j]=len(uv); uv.append((i*.0138,j*.0157))
    for j in range(87):
        for i in range(36):
            face=[idx[x,y] for x,y in [(i,j),(i,j+1),(i+1,j+1),(i+1,j)] if (x,y) in idx]
            if len(face)>=3:
                if j<4 or j>=83:ribbed.append(len(f))
                f.append(tuple(face))
    sleeves=[]
    for s in [1,-1]:
        start=len(uv);sleeves.append(start)
        for j in range(43):
            for i in range(20):
                uv.append((.305*i/20,j*.71/42))
        for face in faces(20,43,True):
            if face[0]>=20*38:ribbed.append(len(f))
            f.append(tuple(k+start for k in face))
    # The loose arm swings over the outside edge of the seated fronts.
    # Preserve the flattened sleeve cross-sections and their folds from the gravity pass.
    axis=[(.19,.2,1.04),(.246,.186,.953),(.294,.134,.87),(.32,.106,.772),(.321,.073,.672),(.30,.03,.589),(.277,-.014,.48),(.263,-.017,.383)]
    for j in range(43):
        off=sleeves[0]+20*j
        slab=v[off:off+20]
        swing=min(1,j/11)
        swing=swing*swing*(3-2*swing)
        slab+=swing*(np.asarray(interp(axis,j/42))-slab.mean(axis=0))
    # Ease the sharp fold left by the shoulder pins after draping.
    for (i,j),k in idx.items():
        if 36<=j<=53:
            h=max(0,v[k,2]-1.049)
            v[k,2]-=h*(.294+.179*exp(-((i-2)/4)**2))
    o=mesh('Cardigan',v,f,knit,par=a,smooth=True,uv=uv)
    rubbed_thin(o,sleeves,idx)
    o.data.materials.append(rib)
    for i in ribbed:o.data.polygons[i].material_index=1
    sub=o.modifiers.new('Loft','SUBSURF');sub.levels=1;sub.render_levels=1
    solid(o,.005)
    seams(a,v,idx,sleeves)
    neckband(a,v,idx,o)
    sleeve_repairs(a,v,sleeves,o)
    wear_at_cuffs(a,o,v,idx,sleeves)


def build():
    global COL
    COL=bpy.data.collections.new('BREAK')
    bpy.context.scene.collection.children.link(COL)
    palette()
    task_lamp()
    vacuum_flask()
    supper()
    paperwork()
    wall_phone()
    cardigan(stool())
