"""ELM | east kitchen, September 1986. All dimensions in metres.

build() sets up the two shared assemblies. dress() at the end is the prop list.
S1 adjustments usually start in towel(), scallions(), joinery() or shelf_goods().
S2 sees the south end, drawer_remnants() and citrus(). Look along the plank
join in S3 with patina(), grain() and eased_plank(). Detail maps are generated
in memory and embedded, with no external paths. Batch is a small sweep builder
for clustered geometry. Shape motions live on the mesh or the cord pivot.
"""
import bpy, random, math
from math import sin, cos, pi, tau, sqrt, exp
from mathutils import Vector, Euler
import base as b
import shared as s

SEED=19860918
ONIONS, GARLIC, GINGER=19,12,3
ROOT_BASKETS, OIL_TINS, PLATES, PARCELS=4,5,9,7
TILE_COLS, TILE_ROWS, HOOKS, SUPPLIES=8,4,9,14
HALOS, SPLITS, FLECKS, FIBRES=9,4,73,42
PEEL_COUNTS=(8,6)
THREADS,ROOTLETS,DEW=105,6,32
TARO_PER_BASKET, CHILLI_PODS, GARLIC_PAPER=11,27,19
BRISTLES,SLIPS,HONING_TRACKS=90,3,63
CLOTH_GRID=(86,66)
DRAWER_GAP=.044
P='ELM_'
Z=b.BENCH_TOP
X=b.BENCH_X[0]
Y=b.BENCH_Y[0]
W=b.HALF_ROOM
O=(0,0,0)
SIDE=(0,-pi/2,0)

def group(label,pos=O,rot=O,parent=None):
    return s._obj(P+label,None,pos,rot,parent,C)

def mat(label,h,*args,**kw):
    return s._mat(P+label,h,*args,**kw)

def box(label,m,pos,size,bev=.001,rot=O,parent=None):
    obj=s._box(P+label,parent or ROOT,m,pos,size,bev,rot)
    if bev: obj.modifiers[0].segments=2 if bev>.0012 else 1
    return obj

def disc(label,m,pos,r,h,rot=O,n=16,parent=None):
    return s._disc(P+label,parent or ROOT,m,pos,r,h,rot,n)

def turn(label,ms,pos,profile,n=28,rot=O,parent=None,warp=None):
    return s._turn(P+label,profile,ms,pos,rot,parent or ROOT,N=n,warp=warp)

def mesh(label,m,vs,fs,parent=None,smooth=True,slots=None):
    ob=s._mesh(P+label,vs,fs,m if slots is None else m[0],parent=parent or ROOT,col=C,smooth=smooth)
    if slots is not None:
        for extra in m[1:]: ob.data.materials.append(extra)
        ob.data.polygons.foreach_set('material_index',slots)
    return ob

def wire(label,m,pts,r,parent=None,loop=False):
    ob=s._wire(P+label,parent or ROOT,m,pts,r,loop)
    ob.data.bevel_resolution=1 if r>.002 else 0
    return ob

def foundation():
    bench=s.bench(b.BENCH_POS,prefix=P,collection=C)
    lamp=s.task_light(b.TUBE_POS,prefix=P,collection=C)
    return bench,lamp

def build():
    global C, ROOT
    C=bpy.data.collections.new('ELM')
    bpy.context.scene.collection.children.link(C)
    ROOT=group('kitchen')
    bench,lamp=foundation()
    dress(bench,lamp)

# Small parts are swept into one mesh per family, including lengths of varying radius.
class Batch:
    def __init__(self):
        self.v=[];self.f=[];self.i=[]
    def poly(self,indices,slot=0):
        self.f.append(indices);self.i.append(slot)
    def sweep(self,pts,rad,slot=0,n=5,closed=False,cap=True,aspect=1,reference=None):
        p=list(map(Vector,pts))
        prev=None
        k=len(self.v)
        for j,pt in enumerate(p):
            d=(p[(j+1)%len(p) if closed else min(j+1,len(p)-1)]-p[j-1 if closed or j else 0]).normalized()
            if prev is None:
                prev=Vector(reference or ((0,0,1) if abs(d.z)<.95 else (1,0,0)))
            a=(prev-d*prev.dot(d)).normalized()
            bb=d.cross(a)
            prev=a
            r=rad if isinstance(rad,(float,int)) else rad[j]
            for u in range(n):
                th=u*tau/n
                self.v.append(tuple(pt+r*(a*(cos(th)*aspect)+bb*sin(th))))
            if j or closed:
                h=k+n*((j-1)%len(p));g=k+n*j
                for u in range(n):
                    t=(u+1)%n
                    self.poly((h+u,h+t,g+t,g+u),slot if isinstance(slot,int) else slot[j-1])
        if not closed and cap:
            self.poly(tuple(range(k+n-1,k-1,-1)),slot if isinstance(slot,int) else slot[0])
            self.poly(tuple(range(len(self.v)-n,len(self.v))),slot if isinstance(slot,int) else slot[-1])
    def finish(self,n,ms,parent=None,smooth=True):
        return mesh(n,ms,self.v,self.f,parent,smooth,self.i)

def palette():
    global oak,brass,iron,ivory,jute,flame,tin,blue,tar,skin,weather,cane,earth,slate,green,rag,coal,umber
    oak=mat('dark waxed teak','6C4027',.42,0,19,.00035,(4,.26,3),'3E2C23',.1,.46)
    brass=mat('viridian brass','AA773E',.35,.78,56,.00023,wear='395343',var=.59)
    iron=mat('stove black','393535',.46,.58,35,.00043,wear='854729')
    tin=mat('tinned iron','A09B89',.32,.75,24,.00019,wear='5F4531',var=.35)
    ivory=mat('old enamel','E2D8BF',.255,.04,37,.00015,wear='A59278',coat=.43,var=.17)
    jute=mat('fibre','C4A66E',.78,0,72,.00085,var=.48)
    flame=mat('lac red','9A3020',.47,.14,51,.00031,wear='AB7D46')
    tar=mat('vulcanite','2B2121',.38,.03,42,.00022,coat=.26)
    blue=mat('bleached indigo','31415B',.36,.02,55,.00026,wear='3C3533')
    skin=mat('straw paper','C49258',.73,0,45,.00042,wear='97693E')
    weather=mat('grey putty','584C3B',.81,0,26,.0013,var=.68)
    cane=[mat('split cane',h,.61,0,41,.00051,(1,1,6),var=.61,wear='775332') for h in ['B8854F','9D6134','C39959','956438','71401F']]
    earth=mat('black glaze','512A1B',.26,0,22,.00018,wear='78452D',coat=.47,var=.54)
    slate=mat('worn slate','5B5B57',.52,0,90,.00036,var=.48)
    green=mat('enamel green','306452',.31,.12,26,.00034,wear='643925',coat=.46)
    rag=mat('used hessian','BEB598',.78,0,19,.0011,wear='8A7256',var=.38)
    coal=mat('crease','31231B',.8)
    umber=mat('rush','896034',.67,0,59,.0005,var=.65)

def animated(ob,label,coords,frames):
    """Paired signed wind modes. Anchor weights are built into each vertex delta."""
    ob.shape_key_add(name=P+'Rest',from_mix=False)
    keys=ob.data.shape_keys
    keys.name=P+label
    for mode,array in enumerate(coords):
        key=ob.shape_key_add(name=P+label+str(mode),from_mix=False)
        key.slider_min=-1.3;key.slider_max=1.3
        key.data.foreach_set('co',[x for row in array for x in row])
        for frame,vals in frames:
            key.value=vals[mode]
            key.keyframe_insert(data_path='value',frame=frame)
    keys.animation_data.action.name=P+label+' breeze'

def towel_material():
    # Warp/weft in actual cloth space so the dye and soil follow every gust.
    import craft
    material=mat('steam bleached cotton','C5BCA5',.73)
    nt=material.node_tree;bs=craft.principled(material)
    link=nt.links.new
    def node(kind): return nt.nodes.new('ShaderNode'+kind)
    uv=node('TexCoord').outputs['UV']
    split=node('SeparateXYZ');link(uv,split.inputs[0])
    u,v=split.outputs[:2]
    op=lambda kind,a,b=None:craft._math(nt,kind,a,b)
    def ramp(sock,keys):
        r=node('ValToRGB');link(sock,r.inputs[0])
        el=r.color_ramp.elements
        for i,(t,c) in enumerate(keys):
            e=el[i] if i<2 else el.new(t)
            e.position=t
            e.color=(*s.linear(c),1) if isinstance(c,str) else (c,c,c,1)
        return r.outputs[0]
    # Narrow pairs of indigo selvedges and a washed brick check.
    dist=op('MINIMUM',u,op('SUBTRACT',1.,u))
    band=ramp(dist,[(0,0),(.021,0),(.023,.92),(.029,.92),(.031,0),(.041,0),(.043,1),(.074,1),(.076,0),(.087,0),(.09,1),(.094,1),(.096,0),(.117,0),(.118,.72),(.121,.72),(.123,0)])
    hem=ramp(v,[(0,0),(.81,0),(.812,.83),(.816,.83),(.818,0),(.835,0),(.837,.9),(.873,.9),(.875,0),(.886,0),(.888,.85),(.891,.85),(.893,0),(.928,0),(.930,.65),(.939,.65),(.941,0)])
    def weave(t,freq):
        return op('SINE',op('MULTIPLY',t,freq*tau))
    check=op('MAXIMUM',op('GREATER_THAN',weave(u,8),.981),op('GREATER_THAN',weave(v,12),.989))
    cross=ramp(v,[(0,0),(.185,0),(.19,.75),(.199,.75),(.202,0),(.206,0),(.21,.76),(.214,.76),(.217,0)])
    dye=op('MAXIMUM',cross,op('MAXIMUM',band,hem))
    dye=op('MAXIMUM',dye,op('MULTIPLY',check,.39))
    plain=craft._mix_color(nt,dye,s.linear('CAC1AB'),s.linear('233752'))
    thin=ramp(v,[(0,0),(.028,0),(.03,.91),(.036,.91),(.038,0),(.047,0),(.049,.87),(.052,.87),(.054,0),(.782,0),(.784,.88),(.792,.88),(.794,0),(.903,0),(.905,1),(.913,1),(.915,0)])
    plain=craft._mix_color(nt,thin,plain,s.linear('95382A'))
    cloud=craft._noise(nt,7,6,seed=2.13,coords=uv,rough=.61).outputs['Fac']
    grit=craft._noise(nt,82,4,coords=uv,rough=.68).outputs['Fac']
    grain=craft._noise(nt,163,3,coords=uv).outputs['Fac']
    stained=ramp(op('ADD',cloud,op('MULTIPLY',grain,.105)),[(.25,.99),(.399,.86),(.453,.69),(.471,.41),(.536,.12),(.61,0)])
    spatters=ramp(op('ADD',grit,op('MULTIPLY',cloud,.6)),[(.21,1),(.47,.92),(.53,.11),(.6,0)])
    stained=op('MAXIMUM',stained,spatters)
    # Gravy soaks up the warp, with a tide line where it dried on the cloth.
    for cx,cy,rx,ry,d in ((.122,.412,.088,.076,.81),(.32,.107,.106,.054,.87),(.687,.643,.079,.117,.69),(.845,.16,.12,.045,.63)):
        a=op('MULTIPLY',op('SUBTRACT',u,cx),1/rx)
        c=op('MULTIPLY',op('SUBTRACT',v,cy),1/ry)
        rr=op('ADD',op('MULTIPLY',a,a),op('MULTIPLY',c,c))
        bleed=op('ADD',op('MULTIPLY',rr,.375),op('ADD',op('MULTIPLY',cloud,.69),op('MULTIPLY',grit,.31)))
        edge=ramp(bleed,[(.18,d),(.57,d*.69),(.702,d*.73),(.736,d),(.796,d*.43),(.855,.087),(.966,0)])
        stained=op('MAXIMUM',stained,edge)
    dirty=craft._mix_color(nt,stained,plain,s.linear('61462A'))
    fuzz=op('MULTIPLY',weave(u,420),weave(v,625))
    link(craft._mix_color(nt,op('MULTIPLY',grain,.25),dirty,s.linear('7D715B')),bs.inputs['Base Color'])
    bump=node('Bump')
    bump.inputs['Strength'].default_value=.41
    bump.inputs['Distance'].default_value=.00067
    link(op('ADD',grain,op('MULTIPLY',fuzz,.36)),bump.inputs['Height'])
    link(bump.outputs[0],bs.inputs['Normal'])
    bs.inputs['Sheen Weight'].default_value=.23
    link(op('SUBTRACT',.83,op('MULTIPLY',stained,.54)),bs.inputs['Roughness'])
    return material

def towel():
    # v=0..1, upper portion gathered on top, eased around a 7 mm turn.
    R=random.Random(SEED+11)
    def cloth(u,v):
        a=tau*u
        q=(v-.247)/.753
        t=max(0,q)
        twist=a+.28*t*cos(1.2*a+1.9)+.14*t*t
        f=sin(3.1*twist+.7+1.2*t)+.62*sin(6.6*twist+.4-2.3*t)+.24*sin(10*twist+.1+t)
        f+=.49*cos(4.2*twist+t*6)*t+.19*sin(11*a-5*t)
        y=b.TOWEL_Y-.045+(u-.5)*.385-.014*sin(a+1)*t+.034*t*t+.009*sin(a*2+v*3)+.031*min(0,q)
        fold=.006*(1+sin(3*a-1+v*3))+.0024*(1+sin(6*a+.5-2*v))+.001*(1+sin(12*a-3*v))
        if q<0:
            x=X-.006-q*(.422+.026*cos(a+.43)+.085*u+.021*sin(2*a-.2))
            q0=-q/.328
            # Compressed valleys against the wood, a bunched ridge feeding the drape
            pinch=sin(a*1.57+8*v+1.9)**6
            crown=.015*exp(-((u-.67-v*.53)/.08)**2)*sin(pi*q0)**2
            z=Z+.00056+fold*(.19+.79*pinch)*(.79+.16*sin(v*30+3*a))+crown
            z+=.005*abs(sin(26*v+a))**5*abs(sin(2*a-1))+.0019*sin(5*a-22*v)**4
            # Slack folds over the planks gather where the cloth was grabbed.
            ridge=exp(-((u-.31-.18*q0)/.049)**2)+.68*exp(-((u-.106-.051*q0)/.036)**2)
            ripple=.0048*sin(10.7*a+7.1*q0)**4+.0034*sin(a*4+q0*11)**2
            z=Z+.00072+(z-Z-.00056)*(.31+.59*min(1,q0*6))+.016*ridge*sin(pi*q0)**2+ripple*sin(pi*q0)**2
            # Weight one corner against the board and let the other one roll up.
            z+=.012*(1-u)**6*q0**3+.015*u**5*q0**5
            y+=.031*q0*(1-u)+.0035*sin(18*v+4*a)+.008*sin(4*a+6*v)*q0
        else:
            k=1-exp(-q*9)
            pull=exp(-((y-1.714)/.077)**2-((q-.35)/.22)**2)
            pleat=.009*sin(twist+1.9*t-.62)+.014*exp(-((u-.126-.09*t)/.082)**2)
            x=X-.006-.019*k+(.002+.011*k)*f-.013*pull-.007*t*t*cos(2*twist+3*t)-k*pleat
            x=1.037+.5*(x-1.037+sqrt((x-1.037)**2+.000021))
            x=min(X-.002,x)
            y+=t*(.011*sin(3*a-.5+4*t)+.014*cos(a+t)+.003*sin(8*twist))
            z=Z+.0013+fold*.34*(1-k)-q*(.399+.038*cos(a-.6)+.012*sin(2*a)+.025*u)
            z+=.012*sin(a*2+1.4*t)*t+.004*sin(19*a)*t**6+.024*sin(a+.66)*t**3+.008*sin(5*twist+1)*t**4
        if q<0:
            settle=exp(-(u/.19)**2)
            z=Z+.00099+(z-Z-.00099)*(1-.89*settle)
        return Vector((x,y,z))
    def modes(point,u,v):
        h=max(0,(v-.242)/.758)
        a=u*tau
        k=h**1.32
        lift=max(0.,1-abs(v-.224)*8.)**2
        uprise=lift*(.003+.002*cos(a*1.35))
        # Hem free to rise at the aisle end of the laid portion in S1.
        curl=max(0.,1-v*9.6)**2*(u**4+.061*(1-u)**6)
        deltas=[point+Vector((-.004*k-uprise*.31-.009*curl,.056*k+lift*.006+.013*curl,.024*k*(.86+.53*cos(a+.4))+uprise+.019*curl)),
                point+Vector((.006*sin(2.6*a-4*h)*h,.017*k*cos(3*h+a),.014*k*sin(2*a-2*h)+lift*.0017*sin(a)+curl*.007)),
                point+Vector((.003*h*cos(3*a+5*h),.004*k,.008*sin(22*h+2*a)*h**2+.005*curl))]
        # Let the pleats travel along the bench, reducing only their
        # transverse movement near the drawer face and clear aisle.
        if v>=.247:
            weight=max(0,min(1,(point.x-1.026)/.016,(1.079-point.x)/.012))
            for p in deltas:p.x=point.x+(p.x-point.x)*weight
        return deltas
    frames=[]
    for time in range(-6,133,3):
        gust=.98*exp(-((time-21)/11)**2)+.60*exp(-((time-55)/8)**2)+.94*exp(-((time-91)/13)**2)+.60*exp(-((time-125)/9)**2)
        frames.append((time,(gust+.083+.075*sin(time*.29),sin(time*.244-1)*(.56+.42*gust),cos(time*.39+1)*(.37+.64*gust))))
    vs=[];fs=[];uv=[]
    nu,nv=CLOTH_GRID
    vv=[.247*i/15 for i in range(16)]+[.247+.753*((i-15)/(nv-15))**1.18 for i in range(16,nv+1)]
    for j,v in enumerate(vv):
        for i in range(nu+1):
            u=i/nu
            vs.append(cloth(u,v));uv.append((u,v))
            k=len(vs)-1
            if i and j:fs.append((k-nu-2,k-nu-1,k,k-1))
    ob=mesh('south towel',towel_material(),vs,fs)
    layer=ob.data.uv_layers.new(name=P+'cotton')
    layer.data.foreach_set('uv',[a for loop in ob.data.loops for a in uv[loop.vertex_index]])
    animated(ob,'cloth',[list(arr) for arr in zip(*(modes(p,*q) for p,q in zip(vs,uv)))],frames)
    mod=ob.modifiers.new('bias binding','SOLIDIFY');mod.thickness=.0011;mod.offset=0
    edge=Batch();coords=[[],[],[]]
    def edge_line(pts,params,width,slot):
        k=len(edge.v)
        edge.sweep(pts,width,slot,n=4)
        for i,point in enumerate(edge.v[k:]):
            for dest,pos in zip(coords,modes(Vector(point),*params[i//4])):dest.append(pos)
    for u in (.003,.997):
        params=[(u,v) for v in vv]
        edge_line([cloth(*p) for p in params],params,.0016,0)
    for v in (.007,.985):
        params=[(i/nu,v) for i in range(nu+1)]
        edge_line([cloth(*p) for p in params],params,.00135,0)
    for i in range(THREADS):
        u=R.uniform(.05,.42) if i<70 else R.random()
        dx=R.uniform(-.003,.005);dy=R.uniform(-.007,.008);length=R.uniform(.004,.023)
        if i in (1,3,17,41,58,61):
            u=.052+i*.002;length+=.021;dx=-.0031;dy=R.uniform(-.023,.018)
        start=cloth(u,1)
        pts=[start+Vector((dx*k*k+.0016*sin(i+6*k),dy*k,-length*k)) for k in (0,.32,.63,.87,1)]
        edge_line(pts,[(u,1)]*len(pts),R.uniform(.00034,.00075),int(i%7==1))
    # Loose running stitches on both selvedges and a short blue repair seam.
    # Keep the roots on the simulation grid to avoid a sliding seam.
    for u in (1/nu,1-1/nu):
        for j,v in enumerate(vv[:-1]):
            if j in (14,15,31,32,59):continue
            v2=vv[j+1]
            vt=v+.73*(v2-v)
            params=[(u,v),(u,.5*(v+vt)),(u,vt)]
            normal=Vector((0,0,.00114) if v<.247 else (-.00114,0,0))
            edge_line([cloth(*p)+(normal if i==1 else normal*.13) for i,p in enumerate(params)],params,.00048,2)
    # Shorts of dark blue thread stitch across a little tear at the visible corner.
    for j in range(16):
        u=(j+2)/nu
        params=[(u,.008),(u+.004,.013+.0018*sin(j)),(u-.001,.025+.0041*cos(j))]
        edge_line([cloth(*p)+Vector((0,0,.002 if i==1 else .00054)) for i,p in enumerate(params)],params,.00093,1)
    for j in range(24):
        u=(j+38)/nu
        v=vv[1]
        params=[(u,v), (u+.004,v+.0014), (u+.008,v)]
        edge_line([cloth(*p)+Vector((0,0,.00133 if i==1 else .00006)) for i,p in enumerate(params)],params,.00049,1)
    animated(edge.finish('broken selvedge',[rag,blue,jute]),'fringe',coords,frames)


def basket(pos,rx,ry,h,angle,hero=False,tray=False,seed=0):
    """Willow skeins, buckled ribs and cut-out light gaps. Low-resolution variant in shadow."""
    root=group('onion sieve' if hero else 'rattan tray' if tray else 'rush basket',pos,(0,0,angle))
    R=random.Random(SEED+seed+36)
    n=48 if hero else (28 if tray else 20)
    m=9 if hero else (4 if tray else 6)
    cords=Batch()
    def point(a,t,dr=0):
        r=.80+.215*sin(1.43*t)+.013*sin(a*4+seed)+.015*t*cos(7*a+1)
        z=h*t*(1+.031*sin(a*3+.2)+.021*cos(5*a+t))+min(1,t*6)*.0018*sin(11*a+2*t)
        return ((r*rx+dr)*cos(a),(r*ry+dr)*sin(a),z)
    for i in range(n):
        a=tau*i/n
        k=len(cords.v)
        broken=(hero and i in (17,23))
        for j in range(m+2):
            t=j/(m+1)
            if broken and j>m-2: break
            for sign in (-1,1):cords.v.append(point(a+sign*2.55/n,t,.002*(-1)**(j+i)))
            l=len(cords.v)-2
            if j:cords.poly((l-2,l-1,l+1,l),i%4)
        if broken:
            cords.sweep([point(a,.68),point(a,.79,.005),point(a+.08,.89,.012)], [.003,.002,.0002],1,n=4)
    for j in range(m):
        k=len(cords.v)
        for i in range(n*2+1):
            a=tau*i/(n*2)
            for side in (-.40,.40):
                t=(j+.63+side)/m
                cords.v.append(point(a,t,.0028*cos(i*pi/2+j*pi)))
            l=len(cords.v)-2
            if i:cords.poly((l-2,l,l+1,l-1),R.choice([0,1,2,2,3]) if hero else j%4)
    if hero:
        reeds=cords.finish('split willow',cane,root)
        gauge=reeds.modifiers.new('willow thickness','SOLIDIFY')
        gauge.thickness=.00131;gauge.offset=0
        cords=Batch()
    # Rolled rim and binding lashings
    for t,r,slot in [(.03,.003,4),(.937,.0026,3),(1,.0046 if hero else .0038,0)]:
        cords.sweep([point(tau*i/n,t) for i in range(n)],r,slot,n=7 if hero else 5,closed=True)
    if hero or tray:
        for i in range(n):
            a=tau*i/n
            for j in range(2 if hero else 1):
                pts=[]
                for l in range(7):
                    t=tau*l/6
                    pts.append(point(a+.014*j+.002*l,.965+.007/h*cos(t),.006*sin(t)))
                cords.sweep(pts,.0014 if hero else .0011,2,n=4,cap=False)
    cords.finish('wrapped cane',cane,root)
    if hero:
        # A reddish repair near the cracked ribs instead of another pale lashing.
        fix=Batch()
        for i in (16,17,18,22,23,31,32,33):
            for j in range(3):
                pts=[]
                for k in range(12):
                    t=tau*k/11
                    pts.append(point(tau*i/n+j*.012-.023+.0021*k,.949+.009/h*cos(t),.0078*sin(t)))
                fix.sweep(pts,.00128,0,4,cap=False)
        for i in (17,23):
            a=i*tau/n
            fix.sweep([point(a-.024,1.02,-.006),point(a+.02,1.026,.006),point(a+.065,.948,.019),point(a+.061,.794,.017)],[.0017,.0019,.0013,.0005],0,4)
        for i in (31,32,33):
            a=tau*i/n
            fix.sweep([point(a,.74,.003),point(a+.025,.849,.006),point(a+.075,.97,.006),point(a+.107,1.064)],[.00136,.0017,.00147,.00085],1,4)
        fix.finish('rebound cane',[flame,rag],root)
        # Tapered remnants of wicker split along its fibres.
        chips=Batch()
        for j in range(58):
            a=R.uniform(1.42,5.28)
            t=(R.randrange(1,m)+.24)/m
            l=R.uniform(.059,.323)
            rr=R.uniform(.00053,.00145)
            line=[point(a+l*u,t+.007*sin(9*u+j)+.038*u*u,.0028+.0036*u*u) for u in (0,.27,.63,1)]
            chips.sweep(line,[rr,rr*.74,rr*.43,.00013],R.choice((0,1,1,2)),3,cap=False)
        chips.finish('torn fibres',[jute,umber,cane[3]],root)
    disc('basket pad',umber,(0,0,.006),.808*rx,.011,n=n,parent=root).scale.y=ry/rx
    if hero:
        weave=Batch()
        for j in range(2):
            for i in range(-10,11):
                x=i*.073
                for step in range(32):
                    y=(step/15.5-1)*sqrt(.81**2-x*x)
                    dz=(-1)**(i+j)*cos(pi*y/.073)
                    for d in (-.032,.032):
                        a,c=(x+d,y) if j else (y,x+d)
                        weave.v.append((a*rx,c*ry,.0125+.001*dz))
                    k=len(weave.v)-2
                    if step: weave.poly((k-2,k,k+1,k-1),abs(i)%4)
        weave.finish('basket floor',cane,root)
    return root


def parings():
    """Waste sorted very imperfectly after trimming the necks of the onions."""
    R=random.Random(SEED+206)
    U=R.uniform
    moss=mat('old rubber','884732',.68,0,57,.00014)
    dregs=mat('sweet onion','B6C85E',.43,0,120,.00021,coat=.16)
    bark=mat('ginger scraping','A67442',.61,0,188,.00021,wear='734826')
    pith=mat('butter pith','E7CE86',.52,0,180,.00014)
    paper=mat('lilac husk','C79993',.54,0,115,.00012,(1,8,3),wear='987367')
    mint=mat('split stem','609144',.42,0,52,.00017,coat=.25)
    rind=Batch()
    poses=[(1.330,1.708,.21),(1.370,1.719,-.6),(1.241,1.336,.12),(1.279,1.775,.87),
           (1.526,1.738,2.54),(1.467,1.815,-1.),(1.372,1.829,1.13),(1.359,1.856,.35),
           (1.207,1.868,1.57),(1.263,1.311,2.8),(1.406,1.798,-.8),(1.36,1.651,.33)]
    for i,(x,y,a) in enumerate(poses):
        w=U(.0035,.0105);l=U(.021,.052)
        lift=U(.003,.013)
        for k in range(9):
            t=k/8
            ww=w*(.28+.75*sin(pi*t)**.51)
            for j in range(4):
                u=(j/1.5-1)
                v=u*ww+.004*sin(4*t+i)
                d=l*(t-.5)+.002*sin(i*3+j*4+k*1.1)
                z=Z+.00029+.0026*u**2+.00059*sin(t*13+u*4+i)+lift*(t-.27)**2*1.51+.002*t*u
                n=len(rind.v)
                rind.v.append((x+d*cos(a)-v*sin(a),y+d*sin(a)+v*cos(a),z))
                if k and j:rind.poly((n-5,n-4,n,n-1),(0 if j!=3 else 1) if i in (3,6,7,8,10) else (2 if i%2 and j!=1 else 3))
    ob=rind.finish('peelings',[bark,pith,paper,rag])
    ob.modifiers.new('papery edge','SOLIDIFY').thickness=.00032
    # Broken hollow sections of chive. Several are cut at a sharp bias.
    bits=Batch()
    for i in range(14):
        x,y=R.choice([(1.299,1.676),(1.355,1.745),(1.260,1.314),(1.398,1.779)])
        x+=U(-.019,.021);y+=U(-.021,.022)
        a=U(0,tau)
        r=U(.0027,.0063);h=U(.0018,.0078)
        for j in range(11):
            t=tau*j/11
            dx=cos(t)+.14*sin(2*t)
            dy=.82*sin(t)
            for dr,dz in [(1,0),(.92,1),(.65,.95),(.7,0)]:
                bits.v.append((x+r*dr*(dx*cos(a)-dy*sin(a)),y+r*dr*(dy*cos(a)+dx*sin(a)),Z+h*dz*(1+.34*dx+.08*sin(4*t))))
            k=len(bits.v)-4
            for v in range(3):
                j0=k-4 if j else k+40
                bits.poly((j0+v,k+v,k+v+1,j0+v+1),int(v==1 or i%5==4))
    bits.finish('green snips',[mint,dregs])
    scraps=Batch()
    for i,(x,y,a) in enumerate([(1.302,1.699,-1.6),(1.235,1.313,.03),(1.526,1.707,-.8)]):
        r=U(.0074,.0109)
        turn('cut basal disc',[ivory,dregs,umber],(x,y,Z+.002),[(0,-.002,2),(r*.61,-.002),(r,0),(r*.88,.006,1),(r*.73,.007),(r*.34,.006,1),(0,.006)],11,(.14,-.09,a))
        for j in range(13):
            dx=U(-.013,.013);l=U(.017,.043)
            pts=[]
            for f in (0,.26,.52,.75,1):
                u=.002*f*sin(j+7*f)+dx*f
                v=l*f
                pts.append((x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a),Z+.00064+.00141*sin(pi*f)**2+.00062*sin(10*f+j)))
            scraps.sweep(pts,[.00098,.00077,.00051,.00032,.00013],int(j%5==1),3,cap=False)
    for i in range(54):
        x,y=R.choice([(1.244,1.308),(1.396,1.779),(1.242,1.799),(1.292,1.687),(1.551,1.708)])
        x+=R.gauss(0,.018);y+=R.gauss(0,.009)
        w=U(.00057,.0026)
        scraps.sweep([(x-w,y,Z+.0001),(x,y,Z+w*.41),(x+w*.91,y+w*.44,Z+w*.13)],[w*.37,w*.83,w*.34],R.choice([0,1,2,3]),4)
    scraps.finish('salt and roots',[rag,jute,coal,bark])
    # Two elastic bands and a loose fluted cap.
    for i,(x,y,angle) in enumerate([(1.389,1.704,.31),(1.460,1.729,-.63)]):
        pts=[]
        for j in range(35):
            a=tau*j/35
            dx=.032*cos(a)+.005*sin(3*a+i)
            dy=.018*sin(a)+.007*cos(2*a+.7)
            pts.append((x+dx*cos(angle)-dy*sin(angle),y+dy*cos(angle)+dx*sin(angle),Z+.00134+.0035*max(0,sin(a*2+i))**8))
        wire('slack band',moss if i==0 else umber,pts,.00142,loop=True)
    turn('crown cap',[flame,tin],(1.598,1.717,Z+.001),[(0,0),(.012,0),(.014,.001),(.015,.007,1),(.0145,.007),(.012,.002),(0,.002)],42,(.033,.01,.31),warp=lambda r,z,a,j:(r+.00086*cos(21*a)*(z/.007)**2,z))

def allium_material():
    import craft
    m=mat('shoot green',s.SHOOT,.46,0,54,.000138,(.46,12,16),var=.61,coat=.094)
    nt=m.node_tree;bs=craft.principled(m)
    n=nt.nodes.new('ShaderNodeAttribute');n.attribute_name=P+'ripening'
    r=nt.nodes.new('ShaderNodeValToRGB')
    nt.links.new(n.outputs[2],r.inputs[0])
    el=r.color_ramp.elements
    for i,(f,h) in enumerate([(0,'996636'),(.036,'DBBB98'),(.068,'E6E0C8'),(.17,'DAE3AD'),(.31,s.SHOOT),(.46,'6C9439'),(.63,'39743F'),(.78,'255C3B'),(.87,'51753A'),(.941,'B5B248'),(1,'B88736')]):
        e=el[i] if i<2 else el.new(f);e.position=f;e.color=(*s.linear(h),1)
    fac=next(j for j in nt.nodes if j.type=='TEX_NOISE').outputs[0]
    mix=nt.nodes.new('ShaderNodeMixRGB');mix.blend_type='MULTIPLY'
    mix.inputs[0].default_value=.79
    nt.links.new(r.outputs[0],mix.inputs[1]);nt.links.new(craft._math(nt,'ADD',fac,.42),mix.inputs[2])
    moss=craft._noise(nt,203,3,coords=next(j for j in nt.nodes if j.type=='TEX_COORD').outputs['Object']).outputs[0]
    darken=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',moss,.604,True),1.3,True)
    nt.links.new(craft._mix_color(nt,darken,mix.outputs[0],s.linear('574126')),bs.inputs['Base Color'])
    bs.inputs['Subsurface Weight'].default_value=.095
    bs.inputs['Subsurface Scale'].default_value=.0012
    return m

def scallions():
    R=random.Random(SEED+60)
    x,y,z=b.ONION_POS
    basket((x,y,z),.163,.15,.082,.19,hero=True)
    shoots=Batch();roots=Batch();jackets=Batch();values=[];modes=[[],[],[]];dew_sites=[]
    U=R.uniform
    # Fan out over the northwest rim. Root tufts are left untrimmed.
    def add_blade(pts,rads,aspect,ripe,t0,t1,phase,loose=False):
        n=8 if t0==0 else 6
        k=len(shoots.v)
        shoots.sweep(pts,rads,0,n,aspect=aspect,reference=(0,0,1))
        for i,pt in enumerate(shoots.v[k:]):
            t=t0+(t1-t0)*(i//n)/(len(pts)-1)
            a=max(0,(t-.51)/.49)**1.99*(.84+.14*cos(phase))
            if loose:a*=.037
            v=Vector(pt)
            sway=sin(phase+t*3)
            modes[0].append(v+Vector((.031,.014,.014+.013*sway))*a)
            modes[1].append(v+Vector((.012*sway,.013*sway,.019*sin(phase+t*5)))*a)
            modes[2].append(v+Vector((.005*cos(phase),.003,.008*cos(phase+8*t)))*a)
            vein=.046*sin(i%n*tau/n+phase)+.036*cos(i%n*2*tau/n+phase)
            values.append(t*ripe+vein+.022*sin(19*t+phase))
            if i%n==0 and phase>=6 and .475<t<.93 and not loose:
                dew_sites.append(k+i)
    for i in range(ONIONS):
        layer=i//7
        offset=(i%7-(3 if layer<2 else 2))*.016+U(-.004,.004)
        angle=1.34+offset*3.1+U(-.12,.12)
        d=Vector((-sin(angle),cos(angle),0))
        side=Vector((cos(angle),sin(angle),0))
        r=U(.0064,.009)
        p=Vector((x,y,z+.026+layer*.017))+side*offset-d*U(.061,.102)
        dz=Vector((0,0,1))
        # white bulb leads into a gathered shank, then splits
        spread=.007*sin(i*4.2)
        lift=(.017 if i in (15,17,18) else .004*cos(i*3.62)) if layer else 0
        pts=[p+d*dx+side*spread*sin(dx*40)+dz*(rise+lift*max(0,1-dx*15)**2) for dx,rise in [(0,0),(.003,0),(.013,0),(.032,-.001),(.060,.003),(.090,.010),(.125,.016),(.145,.026)]]
        if i in (14,16,17,18):
            for u in range(4):
                pts[u]+=dz*(.011*(1-u/4)**2)+side*(.018*sin(4*i)*(1-u/4))
        p=pts[0]
        radii=[r*f for f in (.71,1.13,1.30,1.02,.92,.9,.95,.93)]
        add_blade(pts,radii,.97,U(.75,1.09),0,.34,i)
        if i>=5:
            # Delicate dry edges starting to split away from the moist white bulb.
            for j in range(2):
                for k in range(6):
                    t=k/5
                    a=.41+.46*sin(i+j*3)+j*1.59+.48*t
                    for v in (-1,0,1):
                        radius=radii[k]*(1.044+.87*t**3*abs(sin(i+j)))+.00047*cos(i*5+v*3+k)
                        phi=a+v*.26*(1-.95*t**3)
                        q=pts[k]+radius*(side*cos(phi)+dz*sin(phi))
                        u=len(jackets.v)
                        jackets.v.append(q)
                        if k and v!=-1:jackets.poly((u-4,u-3,u,u-1),0 if j else 1)
        for j in range(ROOTLETS):
            q=p+side*U(-.004,.004)+dz*U(-.003,.003)
            length=U(.014,.029)
            curl=U(-.014,.014)
            high=i in (15,16,17,18)
            roots.sweep([q-d*t*length+side*(t*curl+.0024*sin(9*t+j))+dz*(.0041*sin(6*t+j)+t*(.021 if high else -.008)+.01*t*sin(i+j)-.012*t**4) for t in (0,.25,.56,.78,1)], [.001,.00073,.00058,.00041,.00013],j%2,3,cap=False)
        for j in range(2+int(i%3==0)):
            l=U(.144,.217) if j==0 else U(.095,.212)
            bend=U(-.109,.114)+.013*j
            arch=U(.022,.068)
            fall=U(.017,.081)
            limp=(i,j) in [(10,1),(17,0),(15,1)]
            blunt=(i+5*j)%6==1
            if limp:
                l=.204
                bend=.151 if i!=15 else -.109
                fall=.100
                arch=.031
            pts2=[];rr=[]
            for k in range(17):
                t=k/16
                pts2.append(pts[-1]+d*l*t+side*(bend*t*t+.006*sin(t*pi*2+i)*t+(.005*j-.002)*t)+dz*(arch*sin(2.45*t)+.024*t-fall*t**3))
                rr.append(max(.00031,r*(.82 if j==0 else .67)*(1-t**(2.8 if i%3 else 5.2))*(1+.05*sin(t*13+i))))
                splay=max(0,(t-.61)/.39)
                pts2[-1]+=side*(.020*sin(i*3+j)*sin(t*pi)**2+.006*sin(10*t+i)*t)+dz*(.004*sin(10*t+i+j)*t**2)
                if limp:
                    pts2[-1]+=side*.024*sin(4*splay)+dz*(.019*splay**4)
                    rr[-1]=max(rr[-1],r*.195)
                if blunt:rr[-1]=max(rr[-1],r*.45)
            # Let each leaf ride over the cane lip before its end falls.
            for q in pts2:
                rho=math.hypot((q.x-x)/.163,(q.y-y)/.15)
                guard=z+.021+(.075+.004*layer)*exp(-max(0,abs(rho-1)-.154)**2/.058)
                delta=q.z-guard
                q.z=guard+.5*(delta+sqrt(delta*delta+.000037))
                # From the hatch, keep the drying bowl foot clear on the last pan.
                if q.x<1.32:
                    upper=1.026+max(0,q.x-1.237)*.81
                    q.z-=.5*(q.z-upper+sqrt((q.z-upper)**2+.000018))
            # Smooth the lip constraint at the change of curvature.
            pts2=[pts2[0]]+[(p+2*v+q)*.25 for p,v,q in zip(pts2,pts2[1:],pts2[2:])]+[pts2[-1]]
            tint=U(.565,.826)
            add_blade(pts2,rr,U(.47,.93),1.043 if limp else tint,.34,1,i*.45+j*.71)
    # snapped tops on the bench
    for i,(px,py,ang,length) in enumerate([(1.25,1.303,-.28,.121),(1.39,1.745,.865,.091),(1.255,2.012,-.56,.066),(1.554,1.275,2.35,.072)]):
        pts=[];rr=[]
        for j in range(10):
            t=j/9
            pts.append((px+cos(ang)*t*length,py+sin(ang)*t*length+.012*sin(pi*t),z+.0025+.004*sin(pi*t)**2+.003*t**4))
            rr.append(.005*(1-.58*t**3))
        add_blade(pts,rr,.32,.91,.58,1,i,True)
    greenpart=shoots.finish('spring onions',[allium_material()])
    attr=greenpart.data.attributes.new(P+'ripening','FLOAT','POINT')
    attr.data.foreach_set('value',values)
    roots.finish('white tendrils',[jute,rag])
    peel=mat('onion skin','DDCA90',.62,0,82,.00012,(.6,5,4),wear='9C7053')
    jackets.finish('sheaths',[peel,rag])
    bunch_tie()
    frames=[]
    for f in range(-2,129,3):
        g=.93*exp(-((f-18)/10)**2)+.55*exp(-((f-52)/7)**2)+exp(-((f-88)/12)**2)
        frames.append((f,(g+.14*sin(.33*f),sin(f*.39)*(.38+.48*g),.65*cos(f*.47+.4))))
    animated(greenpart,'shoots',modes,frames)
    leaf_dew(shoots,modes,frames,dew_sites)
    fibres=Batch()
    for j in range(FIBRES):
        x,y=R.choice([(1.433,1.314),(1.638,1.666),(1.362,1.748),(1.266,1.633)])
        x+=U(-.043,.036);y+=U(-.04,.026)
        a=U(0,tau);d=U(.007,.023)
        fibres.sweep([(x+t*d*sin(a),y+t*d*cos(a)+.003*sin(t*5),z+.00044+.0014*sin(t*pi)) for t in (0,.3,.6,1)], [.00035,.0006,.00038,.00012],j%3,3,cap=False)
    fibres.finish('remnants',[jute,rag,umber])

# East wall. The lower return of the backsplash is cut back at the bench.
TILE_BASE=Z-.241
TILE_SPAN=(b.PREP_START-b.FRONT_IN-.03)/TILE_COLS
Y0=b.FRONT_IN+.015
RAIL_Z=1.646
SHELF_Z=1.91
PEGS=(.41,.663,.805,.992,1.176,1.353,1.509,1.686,1.905)
HOOK_X=W-.111


def grease_map():
    """Height dependent oil veil. Dark at the grout and directly behind
    the cruets with runs from the splashes, wiped in two overlapping arcs."""
    import numpy as np
    w,h=1728,960
    seed=np.random.default_rng(8432)
    R=random.Random(7492)
    U=R.uniform
    y=Y0+np.arange(w,dtype='f')[None,:]*2.16/w
    z=TILE_BASE+np.arange(h,dtype='f')[:,None]*1.2/h
    grit=seed.normal(0,1,(h,w)).astype('f')
    veil=np.exp(-((y-1.348)/.273)**2-((z-1.124)/.279)**2)
    veil+=.62*np.exp(-((y-.67)/.24)**2-((z-1.042)/.215)**2)
    spray=np.zeros_like(grit)
    for i in range(392):
        yy=R.gauss(1.319,.165) if i<258 else R.gauss(.792,.21)
        zz=R.gauss(1.188,.107)
        rx=U(.0013,.0084) if i%11 else U(.006,.015)
        rz=rx*U(.74,1.47)
        fall=U(.011,.143) if i%13==1 else 0
        il=max(0,int((yy-Y0-2*rx-.005)*800))
        ir=max(il,int((yy-Y0+2*rx+.005)*800))
        jl=max(0,int((zz-TILE_BASE-fall-2*rz)*800))
        jr=max(jl,int((zz-TILE_BASE+2*rz)*800))
        v=z[jl:jr,:]-zz
        u=y[:,il:ir]-yy
        d=np.hypot(u/rx,v/rz)
        mask=np.clip(2*(1-d)+.42*grit[jl:jr,il:ir],0,1)
        if fall:
            w0=rx*.2+.00066
            melt=np.hypot((u+.0007*np.sin(v*133)+.005*v)/w0,np.maximum(v,-v-fall)/(.0029+rx*.22))
            run=np.where((v<0)&(v>-fall),np.abs((u+.0007*np.sin(v*133)+.005*v)/w0),melt)
            mask=np.maximum(mask,np.clip(1.5-run,0,1))
        spray[jl:jr,il:ir]=np.maximum(spray[jl:jr,il:ir],mask*U(.17,.58))
    for cy,cz,r in ((1.149,.942,.338),(1.281,.967,.365)):
        radius=np.hypot(y-cy,z-cz)
        wipe=np.exp(-((radius-r)/.034)**2)*(.73+.23*np.sin(radius*371))
        spray*=1-.74*wipe
        veil*=1-.68*wipe
    def grout(x):
        return np.exp(-np.minimum(x%TILE_SPAN,(-x)%TILE_SPAN)*122)
    seam=np.maximum(grout(y-Y0),grout(z-TILE_BASE))
    pix=np.ones((h,w,4),dtype='f')
    pix[:,:,0]=np.clip(spray+veil*(.175+.044*grit+.046*np.sin(z*42+y*8)),0,.92)
    pix[:,:,1]=np.clip(seam*(.49+.16*grit+.15*np.sin(z*51+y*49)),0,.74)
    pix[:,:,2]=spray
    tex=bpy.data.images.new(P+'grease',width=w,height=h,alpha=False)
    tex.colorspace_settings.name='Non-Color'
    tex.pixels.foreach_set(pix.ravel());tex.update();tex.pack()
    return tex

def oil_on_glaze(m,tex):
    import craft
    nt=m.node_tree
    p=craft.principled(m)
    link=nt.links.new
    def node(n):
        return nt.nodes.new('ShaderNode'+n)
    geo=node('NewGeometry').outputs['Position']
    axis=node('SeparateXYZ');link(geo,axis.inputs[0])
    uv=node('CombineXYZ')
    for j,(base,size) in enumerate(((Y0,2.16),(TILE_BASE,1.2))):
        a=craft._math(nt,'SUBTRACT',axis.outputs[j+1],base)
        link(craft._math(nt,'MULTIPLY',a,1/size),uv.inputs[j])
    n=node('TexImage');n.image=tex;n.extension='CLIP'
    link(uv.outputs[0],n.inputs[0])
    split=node('SeparateColor');link(n.outputs[0],split.inputs[0])
    stain,edge,run=split.outputs[:3]
    base=craft._source(nt,p.inputs['Base Color'])
    base=craft._mix_color(nt,stain,base,s.linear('906027'))
    link(craft._mix_color(nt,edge,base,s.linear('463425')),p.inputs['Base Color'])
    link(craft._math(nt,'SUBTRACT',.32,craft._math(nt,'MULTIPLY',run,.21)),p.inputs['Coat Roughness'])

def chipped_corner(ob,sy,sz,salt,biscuit):
    # Cut the broken corner through both faces. The glaze stops short of
    # the irregular ochre fracture, exposing the dark grout behind.
    a=(TILE_SPAN-.004)*.5
    d=(TILE_SPAN-.0045)*.5
    w=(.034,.023,.046)[salt]
    h=(.026,.038,.029)[salt]
    profile=[(-a,-d),(a,-d),(a,d-h),(a-w*.26,d-h*.55),(a-w*.43,d-h*.54),
             (a-w*.68,d-h*.17),(a-w*.92,d-h*.12),(a-w,d),(-a,d)]
    v=[]
    for i,x in enumerate((-.0045,.0045)):
        for k,(y,z) in enumerate(profile):
            v.append((x,(y+.002*i*(2<k<7))*sy,(z+.002*i*(2<k<7))*sz))
    n=len(profile)
    faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]
    for i in range(n):
        j=(i+1)%n
        faces.append((i,j,n+j,n+i))
    if sy*sz<0:faces=[tuple(reversed(f)) for f in faces]
    me=ob.data;me.clear_geometry();me.from_pydata(v,[],faces);me.update()
    me.materials.append(biscuit)
    for i in range(4,9):me.polygons[i].material_index=1
    ob.modifiers[0].width=.0011

def tiles():
    import craft
    R=random.Random(SEED+20)
    U=R.uniform
    glazes=[]
    film=grease_map()
    biscuit=mat('bare ceramic','996D4F',.86,0,155,.00041,var=.43)
    chips={(2,1):(1,1,0),(4,2):(-1,-1,1),(5,1):(1,1,2)}
    for i,h in enumerate(['C7C3A6','BABCA6','A7B0A0','839989','D5C8AD']):
        m=mat('crazed celadon',h,.28,.0,12,.00021,wear='A59577' if i!=3 else '5A7263',coat=.29,var=.155)
        craft.vary(m,hue=.01,value=.16,rough=.12,scale=31,seed=3+i)
        craft.grime(m,amount=.91,height=1.66,seed=15+i)
        oil_on_glaze(m,film)
        glazes.append(m)
    end=Y0+TILE_COLS*TILE_SPAN
    for start,stop,level in [(Y0,end,Z),(Y0,Y0+4*TILE_SPAN,TILE_BASE)]:
        top=TILE_BASE+4*TILE_SPAN if level==Z else Z
        box('repointed joints',weather,(W-.005,(start+stop)/2,(top+level)/2),(.0095,stop-start,top-level),.0007)
    # A shorter second backsplash beyond the preparation line.
    width=(b.DRY_END-b.PREP_START-.018)/5
    box('return grout',weather,(W-.005,(b.PREP_START+b.DRY_END)*.5,1.478),(.0095,width*5,.478))
    crack=Batch()
    stain=mat('grease run','996828',.39,.03,71,.00013,var=.55)
    for col in range(TILE_COLS+5):
        extend=col>=TILE_COLS
        rows=2 if extend else TILE_ROWS
        pitch=width if extend else TILE_SPAN
        y=(b.PREP_START+.009+(col-TILE_COLS+.5)*width) if extend else Y0+(col+.5)*pitch
        for row in range(rows):
            if col in (5,6,7) and not row: continue
            z=(1.239+(row+.5)*.239) if extend else TILE_BASE+(row+.5)*TILE_SPAN
            replacement=(col,row) in [(1,2),(3,1),(9,0)]
            tone=3 if replacement else R.choice((0,0,1,2,4))
            d=.015+U(-.0013,.0007)
            tilt=U(-.009,.009)
            length=pitch-.004
            if col==4 and not row:
                length=.125;y=Y0+4*TILE_SPAN+.064
            else:y=(b.PREP_START+.009+(col-TILE_COLS+.5)*width) if extend else Y0+(col+.5)*pitch
            ob=box('tile patch' if replacement else 'backsplash',glazes[tone],(W-d+.0045,y+U(-.0007,.0007),z+U(-.0006,.0006)),(.009,length,(.239 if extend else TILE_SPAN)-.0045),.0029,(tilt,0,0))
            if (col,row) in chips:chipped_corner(ob,*chips[col,row],biscuit)
            if (col,row) in [(1,1),(2,2),(3,3),(6,1),(7,3),(9,0),(10,1),(0,0)]:
                pts=[(W-d-.00017,y-.116+.23*i/12,z+.113-.20*i/12+U(-.012,.012)) for i in range(13)]
                crack.sweep(pts,.00059,0,3,cap=False)
                for i in [3,7]:
                    p=Vector(pts[i])
                    crack.sweep([p+Vector((0,.008*j+U(-.005,.005),.013*j)) for j in range(5)],.00038,0,3,cap=False)
            if (col,row) in [(1,2),(2,2),(4,2),(6,1),(8,0),(11,0)]:
                for j in range(R.randint(3,7)):
                    yy=y+U(-.055,.05)
                    h=U(.035,.17)
                    crack.sweep([(W-d-.00007,yy+.0009*sin(12*t+j)+.003*t,z+.112-h*t) for t in [0,.1,.2,.45,.8,.96,1]], [.0019,.0015,.00099,.00063,.00049,.0013,.00014],1,4,cap=False,reference=(1,0,0),aspect=.25)
    crack.finish('porcelain faults',[weather,stain])
    box('bullnose',glazes[3],(W-.011,(Y0+end)/2,TILE_BASE+4*TILE_SPAN+.009),(.022,end-Y0,.021),.005)
    box('bullnose',glazes[1],(W-.012,(b.PREP_START+b.DRY_END)/2,1.725),(.022,width*5,.021),.004)

def screw(pos,m=None,rot=SIDE,r=.0047,parent=None):
    ob=disc('slotted screw',m or brass,pos,r,.0028,rot,n=10,parent=parent)
    box('slot',coal,(0,0,.00143),(r*1.67,r*.26,.00021),0,(0,0,sin(117*sum(pos))*pi),ob)
    return ob

def electrics(lamp):
    # A plaster conduit, ceramic spacers and fluted Bakelite thumb lever.
    a=W-.033;y=b.FRONT_IN+.124;z=2.024
    conduit=mat('cloth wire','48483F',.55,.31,44,.00021,wear='8B7148')
    wire('conduit',conduit,[(a,y,z),(a,y,2.115),(a+.009,y,2.41),(a+.009,y,b.HIGH_LINE)],.009)
    for zz in (2.179,2.52):
        xx=a+.004 if zz<2.3 else a+.009
        box('strap',tin,(xx-.009,y,zz),(.006,.062,.014),.001)
        for yy in (y-.024,y+.024):
            disc('spacer',ivory,(xx+.009,yy,zz),.009,.017,SIDE,n=10)
            screw((xx-.0125,yy,zz),r=.0036)
    disc('switch plinth',oak,(W-.015,y,z),.079,.028,SIDE,n=24)
    for material,r,offset,h in [(oak,.081,.007,.021),(ivory,.059,.019,.016),(ivory,.048,.03,.02),(tar,.037,.045,.023)]:
        disc('knob switch',material,(a-offset+.009,y,z),r,h,SIDE,n=30)
    box('thumb lever',tar,(a-.060,y,z-.012),(.052,.019,.025),.004,(0,-.43,.04))
    for dy in (-.057,.057):
        screw((a-.011,y+dy,z+.031),r=.005)
    disc('cloth rose',ivory,(W-.023,y,2.405),.057,.043,SIDE,n=24)
    disc('bakelite cap',tar,(W-.050,y,2.405),.04,.021,SIDE,n=24)
    wire('surface wire',conduit,[(W-.017,y,2.411),(W-.015,.328,2.393),(W-.014,1.091,2.356),(W-.014,1.946,2.379),(W-.014,2.406,2.394),(W-.014,2.438,2.427),(W-.014,2.44,b.HIGH_LINE)],.0051)
    for yy,zz in [(.356,2.39),(1.058,2.358),(1.94,2.38),(2.44,2.52)]:
        disc('paired wire saddle',ivory,(W-.011,yy,zz),.019,.021,SIDE,n=16)
        screw((W-.023,yy,zz))
    for i,anchor in enumerate(b.TUBE_ANCHORS):
        xx,yy,zz=anchor
        disc('ceiling rose',ivory,(xx,yy,zz-.008),.044,.018,n=20)
        disc('gland',tar,(xx,yy,zz-.026),.018,.026)
        disc('fixture lock',tin,(xx,yy,b.TUBE_POS[2]+.09),.011,.014)
        disc('socket collar',tin,(0,(-1 if i==0 else 1)*.584,0),.0201,.019,(pi/2,0,0),28,lamp)
        for offs in [-.023,.023]:
            screw((offs,(-1 if i==0 else 1)*.621,0),rot=((pi/2 if not i else -pi/2),0,0),r=.0032,parent=lamp)
    for child in lamp.children:
        if child.type=='CURVE':
            pts=child.data.splines[0].points
            yy=pts[0].co[1]
            pts.add(5)
            for i,p in enumerate(pts):
                t=i/6
                p.co=(.006*sin(t*pi),yy+.014*sin(t*pi)*yy,.084+.726*t,1)

def joinery():
    R=random.Random(SEED+80)
    z=SHELF_Z;y=1.158
    # shadow box with salvaged bottle green lower edging
    box('recess back',oak,(W-.012,y,z+.187),(.023,1.684,.47),.003)
    for i in range(10):
        box('back strip',weather if i in (0,6,7) else oak,(W-.029,y-.75+i*.166,z+.19),(.015,.162,.39),.002)
    box('cup ledge',oak,(W-.127,y,z-.023),(.252,1.704,.046),.003)
    box('hood',oak,(W-.112,y,z+.405),(.224,1.71,.031),.003)
    box('safety edge',green,(W-.25,y,z+.008),(.012,1.704,.039),.003)
    for k in [-1,1]:
        yy=y+k*.823
        box('recess jamb',oak,(W-.116,yy,z+.2),(.216,.031,.405),.0035)
        for zz in (z+.032,z+.369):screw((W-.225,yy,zz))
    for yy in [.357,1.084,1.95]:
        box('shelf bearing',iron,(W-.047,yy,z-.097),(.029,.043,.146),.003)
        wire('iron brace',iron,[(W-.043,yy,z-.16),(W-.072,yy,z-.16),(W-.203,yy,z-.059),(W-.211,yy,z-.039)],.008)
        screw((W-.247,yy,z-.032))
    box('knife rail',oak,(W-.043,y,RAIL_Z),(.049,1.682,.108),.0038)
    box('rail lip',green,(W-.069,y,RAIL_Z+.038),(.013,1.68,.011),.0015)
    for i in range(HOOKS):
        yy=PEGS[i]+R.uniform(-.001,.001)
        metal=iron if i in (0,1,4,7) else brass
        boss=(W-.069,yy+.011*sin(i*3.6),RAIL_Z+.005*sin(i*4))
        if i in (1,5):
            box('new fastening',tin,boss,(.008,.034,.038),.003,(.21 if i==1 else -.12,0,0))
        else:
            disc('boss',metal,boss,.017+.0038*sin(2.1*i),.007,SIDE)
        wire('curled hook',metal,[boss,(W-.085,yy+.004*sin(3.6*i),RAIL_Z-.024),(HOOK_X+.007,yy,RAIL_Z-.031),(HOOK_X-.007,yy,RAIL_Z-.032),(HOOK_X-.018,yy,RAIL_Z-.025),(HOOK_X-.020,yy,RAIL_Z-.005)],.0049)
        disc('stud end',metal,(HOOK_X-.020,yy,RAIL_Z-.004),.006,.008,n=10)
        screw((W-.069,yy+.041+.013*cos(i*2),RAIL_Z-.016+.019*sin(3.91*i)))

def papers():
    global wax,paper,lapis,ochre,taupe,clay,soy,bottles,cap
    wax=mat('vermilion seal','A03722',.61,0,91,.00029,wear='CB8E4B',var=.36)
    paper=mat('tea paper','DED09C',.62,0,32,.00025,wear='AC894B',var=.22)
    lapis=mat('underglaze','243951',.27,0,91,.00012,coat=.43,var=.24)
    ochre=mat('tiger glaze','A86526',.31,0,18,.00021,wear='63351B',coat=.53,var=.43)
    taupe=mat('salt glaze','9A9A79',.35,0,48,.00019,wear='796656',coat=.35)
    clay=mat('fired rim','AB6A42',.79,0,72,.0004,var=.47)
    soy=mat('old soy','23150D',.16,0,42,.00004,coat=.58)
    cap=mat('wood stopper','935932',.72,0,60,.00031,wear='563B2A',var=.35)
    bottles=[]
    for h in ('324637','653A1A'):
        g=mat('recycled glass',h,.16,0,32,.000056,coat=.33,var=.35)
        bs=g.node_tree.nodes.get('Principled BSDF')
        bs.inputs['Transmission Weight'].default_value=.69
        bs.inputs['IOR'].default_value=1.52
        bottles.append(g)


def print_stock(version):
    """Three faded two-colour woodcuts, drawn in the unfolded label's UV.
    No writing. Pigment lifted by drops of oil and rough paper stock."""
    import numpy as np
    import craft
    if version in PRINTS:return PRINTS[version]
    n=288
    gen=np.random.default_rng(815+version)
    y,x=np.mgrid[0:n,0:n].astype('f')/n
    fuzz=gen.uniform(-1,1,size=(n,n)).astype('f')
    x+=.0024*fuzz+.002*np.sin(y*39)
    y+=.0017*fuzz+.0013*np.sin(x*80)
    a=np.zeros((n,n),dtype='i')
    def line(p,q,w,ink):
        u,v=p;du,dv=q[0]-u,q[1]-v
        t=np.clip(((x-u)*du+(y-v)*dv)/(du*du+dv*dv),0,1)
        a[(x-u-t*du)**2+(y-v-t*dv)**2<w*w]=ink
    def dot(cx,cy,r,ink,aspect=1):
        a[(x-cx)**2+((y-cy)/aspect)**2<r*r]=ink
    def leaf(cx,cy,l,w,theta,ink):
        u=x-cx;v=y-cy
        along=(cos(theta)*u+sin(theta)*v)/l
        cross=(-sin(theta)*u+cos(theta)*v)/w
        a[np.abs(along)**1.16+(cross+.28*along**2)**2<1]=ink
    def frame(d,t,ink):
        r=np.maximum(abs(x-.5),abs(y-.5))
        a[abs(r-d)<t]=ink
    if version==0:
        # Flowering plum and a red sun, misregistered second impression.
        palette=('DED09A','A22C1C','2D3529','B57740')
        frame(.444,.008,1);frame(.41,.003,3)
        dot(.385,.568,.215,1)
        dot(.391,.573,.196,0)
        dot(.396,.58,.181,1)
        for path in [[(.07,.18),(.243,.302),(.437,.347),(.534,.471),(.706,.509),(.911,.79)],
                     [(.3,.316),(.334,.54),(.51,.719),(.79,.847)],
                     [(.55,.47),(.736,.314),(.76,.236)]]:
            for j,(p,q) in enumerate(zip(path,path[1:])):
                line(p,q,.016-.0026*j,2)
        for u,v,r in ((.343,.566,.086),(.54,.73,.061),(.51,.407,.081),(.703,.5,.052),(.739,.31,.052)):
            for j in range(5):
                t=tau*j/5
                dot(u+r*.661*cos(t),v+r*.661*sin(t),r*.55,2)
                dot(u+r*.661*cos(t),v+r*.661*sin(t),r*.43,0)
            dot(u,v,r*.37,3)
            dot(u,v,r*.145,2)
        for u,v,t in ((.28,.45,2.17),(.387,.65,1.51),(.614,.786,1.55),(.761,.658,2.28),(.682,.288,1.2),(.37,.291,-.15),(.58,.317,1.02)):
            leaf(u,v,.087,.026,t,2)
        for i in range(3):
            line((.14,.816-.028*i),(.22+.021*sin(i*4),.816-.028*i),.005,2)
    elif version==1:
        palette=('BDA467','243951','844324','D1C19B')
        frame(.434,.019,1)
        a[(y>.723)&(y<.906)&(abs(x-.5)<.404)]=1
        for i in range(7):
            dot(.194+.102*i,.819,.024,0)
        # Bamboo reeds and leaves
        dot(.507,.436,.27,3)
        for i in range(3):
            line((.27+i*.14,.116),(.47+i*.168,.713),.012,1)
            for j in range(3):
                u=.31+.145*i+.054*j;v=.232+.147*j
                line((u-.037,v),(u+.039,v-.012),.006,2)
                leaf(u-.064,v+.056,.104,.022,2.4,1)
                leaf(u+.067,v+.052,.097,.027,.45,1)
        line((.117,.116),(.89,.116),.008,2)
    else:
        palette=('D9BA88','7E3124','48302B','96754D')
        # Remnant of a torn paper seal on a reused jar
        for j in range(4):
            line((.025,.741+j*.037),(.816-.068*j,.774+j*.037),.007,1)
        dot(.592,.35,.215,1)
        dot(.592,.35,.19,0)
        for j in range(8):
            t=tau*j/8
            leaf(.592+.088*cos(t),.35+.088*sin(t),.073,.024,t,2)
        dot(.592,.35,.028,1)
    pix=np.ones((n,n,4),dtype='f')
    cols=np.array([s.linear(h) for h in palette],dtype='f')
    lifted=np.clip(.1+.082*fuzz+.32*np.sin(35*x+9*y)*fuzz**4,0,.57)
    pix[:,:,:3]=cols[a]*(1-lifted[:,:,None])+cols[0]*lifted[:,:,None]
    for i in range(18):
        u,v=gen.uniform(0,1,2)
        r=gen.uniform(.014,.096)
        msk=(x-u)**2+((y-v)*gen.uniform(.47,1.6))**2<r*r
        pix[msk,:3]*=gen.uniform(.38,.91)
    pix[:,:,:3]*=(.982+.16*fuzz)[:,:,None]
    tex=bpy.data.images.new(P+'letterpress',width=n,height=n,alpha=False)
    tex.colorspace_settings.name='Non-Color';tex.pixels.foreach_set(pix.ravel())
    tex.update();tex.pack()
    m=mat('rubbed print','C4AD74',.69,0,174,.00026)
    nt=m.node_tree;ink=nt.nodes.new('ShaderNodeTexImage');ink.image=tex
    nt.links.new(ink.outputs[0],craft.principled(m).inputs['Base Color'])
    PRINTS[version]=m
    return m

def new_label(root,r,z,width,h,kind,seed):
    data=Batch()
    R=random.Random(724+seed)
    uvs=[]
    tilt=R.uniform(-.162,.127)
    for j in range(7):
        for i in range(25):
            u=i/24;v=j/6
            if kind==2:
                u+=max(0,1-u*3)*(.048*sin(9*v+seed)+.32*v+R.uniform(-.05,.06))
                v-=max(0,1-abs(u-.41)*6)*v**4*.26
            a=(u-.5)*width/r
            lift=max(0,(u-.80)*5)**2 * (.009 if kind==2 else .004)*v
            rr=r+.00091+lift+.00031*sin(11*a+v*4)
            k=len(data.v);uvs.append((u,v))
            data.v.append((-rr*cos(a),rr*sin(a),z+(v-.5+tilt*(u-.5)+R.uniform(-.011,.011))*h))
            if i*j:data.poly((k-26,k-1,k,k-25))
    ob=data.finish('curling lithograph',[print_stock(kind)],root)
    layer=ob.data.uv_layers.new(name=P+'ink')
    layer.data.foreach_set('uv',[v for loop in ob.data.loops for v in uvs[loop.vertex_index]])

def label_arc(root,r,z,width,h,m,seed):
    """Printed gummed labels partly lifted at the corners. No brands or lettering."""
    if seed in (1,4,5,9) and r<.0675:
        # One flower print on the oil, ink bamboo on the salt glaze.
        return new_label(root,r,z,width,h,{1:2,4:0,5:1,9:2}[seed],seed)
    R=random.Random(seed+48)
    arc=Batch()
    phase=R.uniform(-.08,.08)
    def pt(u,v,extra=0):
        angle=u*width/r
        rr=r+.00084+extra+.003*max(0,(abs(u)-.42)/.08)**2*max(0,.7+v)
        return (-rr*cos(angle),rr*sin(angle),z+h*v+phase*u*h)
    for j in range(4):
        for i in range(21):
            u=(i-10)/20
            v=(j-1.5)/3+R.uniform(-.011,.011)
            k=len(arc.v)
            arc.v.append(pt(u,v))
            if i*j:arc.poly((k-22,k-1,k,k-21),0)
    for j in [-1,1]:
        for y in [.414,.367]:
            t=j*y
            for i in range(21):
                u=(i-10)*.045
                k=len(arc.v)
                for dv in [-.015,.015]:
                    arc.v.append(pt(u,t+dv,.00022))
                if i:arc.poly((k-2,k-1,k+1,k),1)
    for i in range(1 if seed%2==0 else 3):
        a=(i-1)*.21 if seed%2 else 0
        q=.092 if seed%2 else .16
        for j in range(9):
            du=(j/4-1)*q
            dv=.27*(1-abs(j/4-1))
            k=len(arc.v)
            for side in (-1,1):arc.v.append(pt(a+du,(dv+.001)*side,.00033))
            if j:arc.poly((k-2,k-1,k+1,k),1)
    arc.finish('gummed lozenges',[m,wax if m!=wax else paper],root)

def jar(pos,r,h,m,idx,mode='spice',yaw=0):
    root=group(mode,pos,(0,0,yaw))
    wide=mode=='crock'
    lip=.82 if wide else [.64,.86,.66,.53,.78][idx%5]
    shoulder=.73+sin(idx)*.07
    shape=[(0,.014,2),(.65,.014,2),(.70,0,2),(.82,0,2),(.86,.032),(.994,.126),
           (1,shoulder-.064),(.992,shoulder),(.947,shoulder+.039),(lip-.025,.856),
           (lip-.019,.895,3),(lip+.046,.909,3),(lip+.046,.94,3),(lip,.951,3)]
    if wide:
        shape.extend([(.73,.952),(.705,.913),(.852,.71),(.881,.208),(.738,.097),(0,.096)])
    else: shape.extend([(lip-.07,.94),(.5,.9),(0,.9)])
    mats=[m,taupe,clay,lapis if m in (ivory,taupe) else earth]
    turn('potted body',mats,O,[(a*r,c*h,t[0] if t else 0) for a,c,*t in shape],26 if wide else 22,parent=root,
         warp=lambda r,z,a,j:(r*(1+.005*cos(4*a+idx)+.006*sin(2*a+12*z)),z*(1+.002*cos(5*a))))
    if not wide:
        stopper=[tar,cap,tin,wax,m][idx%5]
        disc('lid',stopper,(.001*sin(idx),0,.973*h),r*(lip+.029),.11*h,(.024*sin(idx*3),.035*cos(idx),0),n=22,parent=root)
        if idx%3 and not (mode=='pickles' and idx in (0,6,11)):
            disc('finial',stopper,(0,0,1.057*h),r*lip*.37,.083*h,parent=root)
        if idx%4!=2 and idx not in (7,11,13):
            label_arc(root,r,h*.402,r*1.66,h*(.30+.06*sin(idx+1)),paper if idx%5 else wax,idx)
        else:
            disc('decor band',mats[3],(0,0,h*.24),r*1.007,.012,n=22,parent=root)
        jar_details(root,r,h,lip,m,idx,mode)
    return root

def bottle(pos,r,h,idx,yaw):
    root=group('oil flask',pos,(0,0,yaw))
    profile=[(0,.03),(.56,.03),(.76,0),(.92,0),(.985,.02),(1,.06),(1,.58),(.99,.646),(.92,.687),(.52,.74),(.415,.77),(.39,.86),(.41,.907),(.478,.916),(.48,.955),(.443,.97),(.334,.97),(.308,.94),(.31,.76),(.8,.66),(.91,.58),(.9,.081),(0,.08)]
    turn('moulded glass',[bottles[idx%2]],O,[(a*r,c*h) for a,c in profile],32,parent=root,
         warp=lambda r,z,a,j:(r*(1+.006*cos(a*2)+.003*sin(7*a+z*20)),z))
    level=(.29 if idx==0 else .56)*h
    disc('remaining oil',soy,(0,0,(h*.08+level)/2),r*.895,level-h*.08,n=28,parent=root)
    disc('stopper',cap,(0,0,h*.977),r*.34,.094*h,n=18,parent=root)
    if idx%2:
        disc('head seal',flame,(0,0,h*.982),r*.51,.076*h,n=24,parent=root)
    else:
        for i in range(3):disc('string',jute,(0,0,.896*h-i*.003),.434*r,.0035,n=24,parent=root)
    label_arc(root,r,h*(.37 if idx==0 else .28),1.91*r,.312*h,paper if idx==0 else skin,4+idx)
    if idx==0:
        wire('loose neck cord',jute,[(-.016,.014,.886*h),(-.021,.016,.895*h),(-.025,.014,.864*h),(-.028,.007,.802*h),(-.039,.014,.729*h),(-.046,.017,.646*h)],.00134,parent=root)
        # Torn price ticket on the loose end of a repurposed bottle tie.
        tag=group('remnant',(-.044,.017,.652*h),(-.074,.09,-.28),root)
        ticket=Batch()
        for k in range(8):
            for u in (-1,0,1):
                i=len(ticket.v)
                z=-.006*k+.004*(k==7)*sin(u*2.84+.8)
                ticket.v.append((-.00094*u**2-.004*(k/7)**2,u*.008+.00042*sin(k*9),z))
                if k and u!=-1:ticket.poly((i-4,i-3,i,i-1),1 if k in (2,6) else 0)
        ob=ticket.finish('oil seal',[skin,wax],tag)
        ob.modifiers.new('edge','SOLIDIFY').thickness=.00051
        disc('cord hole',umber,(-.0006,0,-.0037),.0019,.001,SIDE,n=10,parent=tag)
        for frame in range(-4,132,4):
            tag.rotation_euler.x=.11*sin(frame*.167)+.24*exp(-((frame-58)/11)**2)
            tag.rotation_euler.z=-.31+.25*sin(frame*.24)
            tag.keyframe_insert('rotation_euler',frame=frame)
        tag.animation_data.action.name=P+'loose stamp'
        for j in range(2):
            disc('seal band',wax if j else skin,(0,0,h*(.808+.031*j)),.419*r,h*(.028 if j else .039),n=18,parent=root)
    else:
        for i in range(15):
            a=1.12+i*.21
            wire('creased foil',flame,[(r*.508*cos(a),r*.508*sin(a),h*t) for t in (.952,.996,1.009)],.00092,parent=root)

def packet(pos,w,d,h,yaw,idx,cloth=False):
    R=random.Random(SEED+32+idx*3)
    root=group('flour parcel' if cloth else 'paper packet',pos,(0,0,yaw))
    bag=Batch();n=16 if cloth else 24
    if cloth:
        shape=[(.73,.67,0),(.91,.91,.06),(1.,1.,.27),(.97,.93,.58),(.64,.73,.71),(.22,.23,.81),(.19,.19,.86),(.42,.41,1.0)]
        stock=[rag,skin,jute,rag][idx%4]
    else:
        shape=[(.82,.78,0),(.97,.98,.04),(1.,1.,.17),(.98,.98,.54),(.88,.98,.72),(.35,.98,.81),(.08,.99,.93),(.13,1.,1.)]
        stock=[skin,rag,paper,skin,paper][idx%5]
    def sq(x):return math.copysign(abs(x)**(.68 if cloth else .33),x)
    for j,(sx,sy,z) in enumerate(shape):
        for i in range(n):
            a=tau*i/n+pi/n
            x=w*(sq(cos(a))*sx*.5+sin(idx)*z**3*.127+R.uniform(-.024,.024))
            y=d*(sq(sin(a))*sy*.5+R.uniform(-.02,.02))
            zz=h*(z+R.uniform(-.023,.019)*(1 if j else 0)+sin(a*5+idx)*z**7*(.11 if cloth else .025))
            k=len(bag.v)
            bag.v.append((x,y,zz))
            if j:
                t=k+1 if i<n-1 else k+1-n
                bag.poly((k-n,t-n,t,k))
    bag.poly(tuple(range(n-1,-1,-1)))
    bag.poly(tuple(range(len(bag.v)-n,len(bag.v))),1)
    ob=bag.finish('pleated pouch',[stock,weather if cloth else stock],root,cloth)
    if not cloth:
        bevel=ob.modifiers.new('pressed folds','BEVEL')
        bevel.width=.0017;bevel.segments=1;bevel.angle_limit=.52

    if cloth:
        wire('neck tie',umber,[(w*(.123*cos(a*.44)+.076*sin(idx)),.126*d*sin(a*.44),h*.833+.003*sin(1.9*a)) for a in range(30)],.0025,root)
    else:
        # Folded over top, a paper seal and cord.
        box('hem',stock,(sin(idx)*w*.123-.007,0,h*.966),(.014,d,.019),.002,(0,.23,.018),root)
        stamp=box('stamp',wax if idx%2 else paper if idx==8 else blue,(-w*.491,0,h*.454),(.003,d*(.51 if idx!=8 else .74),h*(.286 if idx!=8 else .195)),.001,(.063*sin(idx),-.048,0),root)
        for side in [-1,1]:
            box('border',skin,(-.00153,side*d*.209,0),(.00033,.00097,h*.25),0,parent=stamp)
            box('border',skin,(-.00155,0,side*.125*h),(.00033,d*.426,.00097),0,parent=stamp)
        disc('pressed wax',green if idx==8 else wax if idx%2==0 else umber,(-.00236,0,.019*h),.106*d,.002,SIDE,n=12,parent=stamp)
        cord=Batch()
        for i in range(3):
            cord.sweep([(-.52*w,d*.36-.006*i,.344*h),(-.56*w,d*.31-.004*i,.361*h),(-.524*w,d*.289,.389*h),(-.521*w,d*.367,.371*h)],.0017,0,4)
        cord.finish('parcel knot',[jute],root)
        wire('tied straw',jute,[(-.50*w,-.475*d,h*.368),(-.5*w,.46*d,h*.345),(-.456*w,.51*d,h*.343),(.43*w,.51*d,h*.36),(.5*w,.45*d,h*.38),(.5*w,-.46*d,h*.4),(.43*w,-.5*d,h*.402),(-.43*w,-.5*d,h*.37)],.0016,root,True)
        wire('short cord',jute,[(-.50*w,-.39*d,h*.364),(-.56*w,-.41*d,h*.30),(-.55*w,-.44*d,h*.15)],.0014,root)


    return root

def sundries():
    z=SHELF_Z
    # Two small nested spice tins. The upper one sits on a dent in the lid.
    for i,(x,y,h,r) in enumerate([(1.599,.635,.077,.037),(1.596,.643,.051,.032)]):
        p=group('pressed tin',(x,y,z+.077*i),(.026*i,.043*i,-.66+.24*i))
        turn('rolled tin',[tin,flame if i else green,skin],O,
            [(0,.001),(r,0),(r,.004,1),(r-.001,.006,1),(r-.001,h*.185,2),
             (r-.001,h*.238,1),(r-.001,h*.708,2),(r-.001,h*.758,1),(r-.001,h-.012),
             (r,h-.01),(r,h-.004),(r-.002,h),(r-.006,h),(r-.007,h-.002),(0,h-.002)],20,parent=p)
    for i,(x,y,h,r) in enumerate([(1.576,.48,.047,.014),(1.601,1.114,.056,.019)]):
        turn('old cork',[cap,umber],(x,y,z),[(0,0),(.74*r,.001,1),(.81*r,h*.39),(r,.91*h),(.88*r,h),(0,h)],15,(0,.062,.52),warp=lambda r,z,a,k:(r*(1+.052*sin(3*a)+.019*cos(7*a)),z+.00083*cos(5*a)))
    for i in range(2):
        root=group('matches',(1.594,1.257,z+.012+.024*i),(0,0,.13-i*.30))
        box('tray',skin,O,(.041,.071,.023),.0018,parent=root)
        box('striker',earth,(-.0208,0,0),(.0018,.066,.018),.00063,parent=root)
        box('sleeve',blue if i else flame,(0,.003,.0115),(.042,.064,.0016),.0006,parent=root)
        for v in (-1,1):
            box('strike border',paper,(-.0218,0,v*.0081),(.00045,.060,.0017),0,parent=root)
    # Short bamboo seasoning scoop, resting handle up at the back.
    p=group('bamboo scoop',(1.732,.971,z+.093),(.126,-.185,-.34))
    turn('scoop shaft',[cane[2],flame],O,[(0,0),(.007,0),(.009,.174,1),(.009,.189),(.009,.207),(.008,.238),(0,.239)],12,parent=p)
    turn('bamboo spoon',[cane[0]],O,[(0,-.09),(.016,-.085),(.023,-.062),(.019,-.026),(.009,.002),(0,.012)],15,parent=p).scale.x=.38
    # Spool of cord spills off the lip of the ledge.
    root=group('twine ball',(1.597,1.042,z+.029))
    turn('coiled fibre',[jute],O,[(0,-.029),(.021,-.026),(.031,-.013),(.032,.009),(.024,.024),(.013,.028),(0,.025)],15,parent=root)
    ropes=Batch()
    for i in range(11):
        R=Euler((i*.53,.83*cos(i),i*.29)).to_matrix()
        ropes.sweep([R@Vector((.032*cos(a),.029*sin(a),.001*sin(a*3))) for a in [tau*k/16 for k in range(16)]],.00147,i%2,3,closed=True)
    ropes.finish('hemp turns',[umber,jute],root)
    leash=group('unravelling end',(1.546,1.037,z+.029))
    wire('tail',jute,[(.046,.007,.027),(.026,.005,.018),(.005,.002,.003),(0,0,0)],.00168,parent=leash)
    slip=group('free end',parent=leash)
    wire('tail',jute,[(0,0,0),(-.004,-.008,-.008),(-.006,-.009,-.068),(-.004,-.004,-.111),(-.006,.01,-.121),(-.005,.014,-.133)],.00156,parent=slip)
    for frame in range(-5,135,5):
        slip.rotation_euler.x=.091+.14*sin(.187*frame+.48)+.12*sin(frame*.063)
        slip.keyframe_insert('rotation_euler',index=0,frame=frame)
    slip.animation_data.action.name=P+'tail in breeze'

def shelf_goods():
    global PRINTS
    PRINTS={}
    R=random.Random(SEED+31)
    # South cubby is most visible, tall bottles frame shorter jars.
    data=[(.414,.046,.192,earth),(.521,.050,.222,ivory),(.627,.043,.136,ochre),
          (.714,.032,.272,None),(.811,.049,.192,None),(.920,.047,.175,taupe),
          (1.043,.052,.23,earth),(1.148,.039,.163,ivory),(1.258,.053,.242,None),
          (1.396,.067,.192,ochre),(1.527,.050,.15,None),(1.640,.046,.245,green),
          (1.742,.043,.124,None),(1.862,.066,.204,earth)]
    for i,(y,r,h,m) in enumerate(data[:SUPPLIES]):
        x=W-R.uniform(.111,.16)
        a=R.uniform(-.52,.38)+.248*cos(i*3.8)-.285
        if m:
            jar((x,y,SHELF_Z),r,h,m,i,'pickles',a)
        else:
            p=packet((x,y,SHELF_Z),r*1.94,r*1.70,h,a*.43,i)
            if i==4:
                p.location=(1.568,y,SHELF_Z+.047)
                p.rotation_euler=(0,pi/2,.028)
    disc('spare stopper',cap,(1.596,.748,SHELF_Z+.012),.023,.024,n=16)
    bottle((1.697,1.281,Z),.045,.298,0,-.56)
    bottle((1.725,1.393,Z),.041,.261,1,-.225)
    for i,(x,y,r,h,m) in enumerate([(1.688,1.486,.045,.126,taupe),(1.719,1.592,.051,.112,ochre),(1.686,1.705,.046,.157,earth)]):
        jar((x,y,Z),r,h,m,i+5,yaw=R.uniform(-1.,.55))
    jar((1.412,1.919,Z),.061,.116,earth,1,'crock')

def suspend(i,length,angle=(0,0,0),kind='tether',swing=0):
    # A real cord across the inside of the hook, pivots at the bend.
    root=group(kind,(HOOK_X,PEGS[i],RAIL_Z-.025),angle)
    wire('hanging cord',jute,[(.004,-.008,-length-.012),(.004,-.01,-length*.36),(.002,-.003,.002),(-.003,0,.005),(-.006,.004,.002),(-.004,.01,-length*.54),(-.003,.008,-length-.013)],.0021,root)
    knot=Batch()
    for j in range(2):
        knot.sweep([(.0062*sin(a),.0105*cos(a),-length+.006+j*.003+.0018*sin(2*a+j)) for a in [tau*k/12 for k in range(12)]],.0017,0,4,True)
    knot.finish('loop serving',[umber if i%3==1 else jute],root)
    if swing:
        for f in range(-5,135,5):
            g=.81*exp(-((f-25)/14)**2)+.67*exp(-((f-56)/9)**2)+exp(-((f-97)/14)**2)
            root.rotation_euler.x=angle[0]+swing*(g+.37*sin(.212*f+i))
            root.rotation_euler.z=angle[2]+swing*(1.69*sin(.155*f+i)+.34*g)
            root.keyframe_insert(data_path='rotation_euler',index=0,frame=f)
            root.keyframe_insert(data_path='rotation_euler',index=2,frame=f)
        root.animation_data.action.name=P+kind+' gust'
    return group(kind+' drop',(0,0,-length),parent=root)

def basin():
    # Rolled blue rim around pale enamel, an old hand-painted flowering branch.
    root=suspend(0,.06,(.127,0,-.043),'wash pan')
    pan=group('basin spindle',(.081,0,-.153),(0,-pi/2,0),root)
    wire('bail',tin,[(.001,-.034,-.015),(.001,-.023,.005),(.001,0,.016),(.001,.023,.005),(.001,.034,-.015)],.003,root)
    turn('enamel basin',[green,lapis,ivory,flame],O,[(0,.003),(.091,.003),(.094,0),(.106,0),(.108,.003),(.109,.008),(.118,.016),(.125,.026),(.147,.074),(.151,.078,1),(.159,.081,1),(.161,.084,1),(.16,.088,1),(.156,.089,1),(.149,.085,2),(.144,.08,2),(.128,.047,3),(.126,.043,2),(.122,.035,2),(.115,.022,2),(.107,.015,2),(.097,.011,2),(0,.011)],54,parent=pan)
    # Small raised spray of splayed petals cut by skin losses.
    art=Batch()
    def petal(cx,cy,phi,r,w,idx):
        for j in range(7):
            k=len(art.v)
            for q in [-1,1]:
                d=r*j/6;off=q*w*(sin(pi*j/6)**.7)+.0019*sin(j)
                art.v.append((cx+cos(phi)*d-sin(phi)*off,cy+sin(phi)*d+cos(phi)*off,.01117+.00004*idx))
            if j:art.poly((k-2,k,k+1,k-1),idx)
    for k in range(2):
        a=-.068+k*.08
        for i in range(5):petal(a+.026,-a*.41,i*tau/5+k,.026-.005*k,.008-k*.002,1)
        for i in range(3):petal(a+.01,-a*.41-.02,i*.72-2.3,.028,.006,2)
    art.sweep([(-.053,-.008,.0113),(-.02,-.038,.0113),(.02,-.03,.0113),(.069,.011,.0113)],.00165,0,n=4)
    art.finish('peony',[earth,flame,green],pan)

def handle_wrap(root,z,r,count,material):
    thread=Batch()
    for i in range(count):
        pts=[]
        for j in range(13):
            a=tau*j/12
            pts.append(((r+.0003)*cos(a),(r+.0007)*sin(a),z-(i+j/12)*.00236+.0013*cos(a+i*.53)))
        thread.sweep(pts,.00146,i%7==2,n=4,cap=False)
    thread.sweep([(-r,0,z-.006),(-r-.003,.0005,z-.017),(-r-.002,.003,z-.024),(-r-.004,.009,z-.034)],.0014,0,4)
    thread.finish('rewound grip',[material,umber],root)

def knives():
    steel=mat('hammered blade','75726C',.315,.83,25,.00017,(1,1,3),wear='4D4135',var=.59)
    bevel=mat('honed bevel','C2BFAC',.24,.85,85,.00008,(1,4,.37),var=.32)
    for cleaver in (True,False):
        root=suspend(3,.05,(-.207,-.027,-.29),'chopper') if cleaver else group('paring knife',(X+.048,Y+.065,Z+.016),(0,-pi/2+.067,-.128))
        length=.134 if cleaver else .092
        r=.018 if cleaver else .0125
        turn('horn grip',[oak if cleaver else tar,brass],O,[(0,-length),(.86*r,-length),(.92*r,-length+.009,1),(.94*r,-length+.02,1),(.95*r,-length+.021),(.87*r,-length+.032),(r,-length*.32),(r,-.011),(r*.92,-.004),(0,0)],20,parent=root)
        handle_wrap(root,-.025,r,9 if cleaver else 6,jute if cleaver else flame)
        for dz in [-.016,-length+.035]:
            disc('rivet',brass,(0,0,dz),.0037,r*2.05,SIDE,n=12,parent=root)
        if cleaver:
            outline=[(-.016,0),(.008,0),(.012,.012),(.079,.012),(.083,.015),(.086,.114),(.085,.16),(.08,.195),(.073,.197),(-.016,.191)]
        else:
            outline=[(-.009,0),(.011,0),(.018,.007),(.016,.062),(.013,.086),(.006,.113),(-.005,.125),(-.009,.086)]
        knife=Batch()
        for side in [-1,1]:
            for y,z in outline:
                knife.v.append((side*(.00195 if cleaver else .0012),y,-length-z))
        n=len(outline)
        knife.poly(tuple(range(n)));knife.poly(tuple(range(2*n-1,n-1,-1)))
        for i in range(n):
            j=(i+1)%n
            knife.poly((i,i+n,j+n,j),1)
        ob=knife.finish('forged blade',[steel,bevel],root,False)
        s._bevel(ob,.00043).modifiers[-1].segments=2
        strip=Batch()
        for side in (-1,1):
            for i,(y,z) in enumerate(outline[3:9] if cleaver else outline[2:7]):
                k=len(strip.v)
                for offset in (0,.006 if cleaver else .003):
                    strip.v.append((side*((.00195 if cleaver else .0012)+.000061),y-offset,-length-z))
                if i:strip.poly((k-2,k,k+1,k-1))
        strip.finish('whetstone edge',[bevel],root)
        if cleaver:
            disc('blade recess',coal,(-.0021,-.002,-length-.178),.0057,.00032,SIDE,n=18,parent=root)
            # many sharpening strokes, interrupted by the worn belly
            scars=Batch();R=random.Random(SEED+61)
            for j in range(75):
                zz=-length-R.uniform(.027,.184)
                yy=R.uniform(-.009,.052)
                scars.sweep([(-.00201,yy,zz),(-.00202,yy+R.uniform(.01,.023),zz+.008)],.00014 if j%3 else .00032,j%2,3,cap=False)
            scars.finish('blade scores',[bevel,iron],root)
        else:
            wear=Batch()
            R=random.Random(87468)
            for i in range(47):
                zz=-length-R.uniform(.018,.084)
                yy=R.uniform(-.008,.009)
                y1=R.uniform(.002,.01)
                wear.sweep([(.00124,yy,zz),(.00125,yy+y1*.44,zz-.003),(.00124,yy+y1,zz-.008)], [.00021,.00041,.00009],i%2,3,cap=False)
            wear.finish('paring tracks',[bevel,iron],root)
    stone=group('grit block',(1.176,1.925,Z),(0,0,-.32))
    box('stone rest',oak,(0,0,.005),(.072,.187,.011),.0025,parent=stone)
    box('honing stone',slate,(0,0,.024),(.062,.168,.031),.004,parent=stone)
    box('whetstone bed',weather,(0,0,.015),(.0624,.169,.009),.001,parent=stone)

def twine():
    root=suspend(1,.035,(.035,0,.12),'hemp',.041)
    R=random.Random(SEED+51)
    skein=Batch()
    for k in range(15):
        dy=R.uniform(-.008,.008)
        x=R.uniform(-.014,.014)
        h=R.uniform(.084,.108)
        skein.sweep([(x+.006*sin(3*a+k),dy+.045*cos(a)+.006*sin(k+4*a),-h+h*sin(a)) for a in [i*tau/22 for i in range(22)]],.0021,k%3,4,closed=True)
    for k in range(4):
        skein.sweep([(.023*sin(a),.062*cos(a),-.079+k*.004) for a in [i*tau/18 for i in range(18)]],.0024,2,4,closed=True)
    skein.finish('line',[jute,rag,umber],root)
    wire('loose tail',jute,[(0,.033,-.18),(-.01,.03,-.21),(-.013,.026,-.24),(-.011,.012,-.28),(-.008,.023,-.31)],.0018,root)

def brush():
    root=suspend(2,.107,(-.064,-.026,-.14),'rice brush',.054)
    R=random.Random(SEED+9)
    bristles=Batch()
    for i in range(BRISTLES):
        a=R.uniform(0,tau)
        r=.019*R.random()**.45
        h=R.uniform(.18,.214)
        bristles.sweep([(r*(1+t**2*.7)*cos(a),r*(1+t**2*1.31)*sin(a)+t**3*.014,-t*h) for t in (0,.32,.63,.81,1)], [.0025,.0029,.0029,.0026,.0013],i%4,4)
    bristles.finish('rice straw',[jute,skin,cane[3],umber],root)
    handle_wrap(root,-.012,.020,7,flame)
    handle_wrap(root,-.088,.023,6,jute)

def chillies():
    root=suspend(4,.051,(.114,.067,-.31),'pepper string',.074)
    R=random.Random(SEED+100)
    fire=mat('dried pepper','913018',.52,0,127,.0011,wear='4D190C',coat=.092,var=.78)
    burgundy=mat('pepper skins','661710',.48,0,138,.00081,wear='AE4A24',var=.74)
    peppers=Batch()
    wire('cord',umber,[(0,0,0),(0,0,-.09),(0,0,-.17),(0,0,-.214),(.008,.006,-.244)],.003,root)
    for i in range(CHILLI_PODS):
        a=2.4*i
        p=Vector((0,0,-.008*i))
        d=Vector((cos(a),sin(a),-.6))
        e=Vector((-sin(a),cos(a),0))
        dz=Vector((0,0,-1))
        h=R.uniform(.056,.103)
        bend=R.uniform(-.023,.023)
        run=R.uniform(.034,.062)
        peppers.sweep([p,p+d*.012,p+d*.019],[.0014,.002,.0068],2,5)
        # Ribs corkscrew along each drying pod. The small kinks retain some highlights.
        scale=R.uniform(.64,1.23)
        phase=R.uniform(0,tau)
        for j in range(17):
            t=j/16
            centre=p+d*(.017+run*t)+dz*h*(.52*t+.48*t*t)+e*(bend*t*t+.0024*sin(8*t+phase)*sin(pi*t))
            axis=(d*run+dz*h*(.52+.96*t)+e*(2*bend*t+.012*cos(8*t+phase))).normalized()
            lateral=e.cross(axis).normalized()
            alt=axis.cross(lateral)
            for u in range(11):
                a=tau*u/11
                rr=(.00024+.0135*(1-t)**.84*(1-.53*exp(-j*.67)))*scale
                rr*=1+.141*sin(3*a+t*3+phase)+.103*sin(5*a-t*4)+.063*cos(j*2.72+a*3)+R.uniform(-.088,.079)
                peppers.v.append(centre+(alt*cos(a)+lateral*.83*sin(a))*rr)
                k=len(peppers.v)-1
                if j:
                    q=k+1 if u<10 else k-10
                    peppers.poly((k-11,k,q,q-11),i%2 if j>1 else 2)
        peppers.poly(tuple(range(len(peppers.v)-11,len(peppers.v))),i%2)
    peppers.finish('drying peppers',[fire,burgundy,umber],root)

def spoon_and_funnel():
    root=suspend(5,.042,(.088,-.037,-.13),'rice paddle',.024)
    turn('bamboo shaft',[cane[1]],O,[(0,-.238),(.011,-.232),(.010,-.203),(.012,-.014),(.014,-.009),(.011,-.003),(0,0)],16,parent=root)
    turn('paddle',[cane[2]],O,[(0,-.33),(.031,-.327),(.041,-.312),(.043,-.283),(.038,-.253),(.024,-.222),(.008,-.199),(0,-.194)],22,parent=root).scale.x=.238
    handle_wrap(root,-.019,.012,7,umber)
    root=suspend(6,.09,(-.09,.008,.205),'funnel',.04)
    wire('tinner loop',tin,[(.003,.013,-.02),(.003,.012,-.004),(0,0,.003),(-.006,-.01,-.014),(.001,-.04,-.024),(.001,-.065,-.049)],.0023,root)
    turn('oil funnel',[tin,iron],(0,0,-.05),[(.011,-.146),(.012,-.088),(.068,-.015),(.071,-.002,1),(.072,.004,1),(.069,.006),(.066,-.012),(.01,-.088),(.009,-.146)],32,parent=root)
    root=suspend(7,.032,(.13,0,-.28),'scissors',.018)
    wire('scissor loop',jute,[(0,-.009,.004),(-.008,-.01,-.018),(-.007,-.004,-.042),(.001,.003,-.048),(.007,.008,-.039),(.003,.008,.002)],.0024,root)
    for j in (-1,1):
        wire('scissor grip',iron,[(0,j*.026+.021*cos(k*tau/22),-.032+.033*sin(k*tau/22)) for k in range(22)],.005,root,True)
        wire('tang',iron,[(0,j*.031,-.06),(0,j*.016,-.074),(j*.002,0,-.105)],.006,root)
        box('scissor blade',tin,(j*.002,-j*.009,-.154),(.004,.013,.117),.0015,(j*-.16,0,0),root)
    disc('shear pivot',brass,(0,0,-.108),.008,.015,SIDE,n=12,parent=root)
    root=suspend(8,.048,(-.075,0,.13),'tea whisk',.032)
    for j in range(16):
        a=j*tau/16
        wire('whisk loops',tin,[(r*cos(a),r*sin(a),-z) for r,z in [(.003,.121),(.019,.151),(.033,.199),(.034,.24),(.023,.258),(0,.266)]],.0012,root)
    disc('handle',oak,(0,0,-.072),.013,.144,parent=root)
    disc('collar',tin,(0,0,-.143),.015,.028,parent=root)

def garlic_tray():
    R=random.Random(SEED+24)
    U=R.uniform
    onion=mat('tunic','E1D1B1',.48,0,47,.00019,(4,4,.43),wear='AF8871',var=.31)
    stripe=mat('veined garlic','D5B594',.56,0,48,.00027,(5,6,.51),wear='8F5E54',var=.54)
    lilac=mat('purple skin','C79886',.45,0,113,.00029,(7,7,.56),wear='6B4631',var=.56)
    # Two offset nested shallow trays leave a gap between their bound rims.
    basket((1.586,1.9,Z),.103,.119,.032,.19,tray=True,seed=2)
    basket((1.582,1.899,Z+.019),.096,.11,.035,-.11,tray=True,seed=1)
    # a basal plate, lobed bulb and pinched stem
    locs=[(-.053,-.03,0),(-.009,-.055,0),(.042,-.044,0),(-.033,.017,0),(.018,.002,0),(.055,.037,0),(.012,.057,0),(-.035,.062,0),(-.024,-.011,.037),(.025,.036,.039),(.03,-.035,.042),(-.045,.038,.037)]
    tow=Batch()
    for i,(x,y,dz) in enumerate(locs[:GARLIC]):
        r=U(.021,.0246)
        h=U(.022,.027)
        n=R.choice((6,7,8,9))
        a=U(0,tau)
        pos=Vector((1.583+x,1.9+y,Z+.03+h*.818+dz))
        rot=Euler((U(-.58,.71),U(-.44,.47),a))
        def lobes(rad,z,t,j):
            u=(1+cos(n*t+.23*z/h))*.5
            return rad*(1-.254*u**3+.069*cos(2*t)+.081*sin(3*t)+.053*sin(2*j+5*t)),z+.0013*cos(n*t+1)+.0015*sin(3*t)
        turn('garlic',[lilac if i in (5,9,11) else onion if i%3 else stripe,cane[3],skin],pos,
             [(0,-h*.8,1),(.32*r,-h*.81,1),(.54*r,-h*.69),(.87*r,-h*.5),(r,-h*.16),(.98*r,h*.17),(.74*r,h*.53),(.37*r,h*.734),(.218*r,h*.93),(.15*r,h*U(1.21,1.81),2),(0,h*1.32)],n*5,rot,warp=lobes)
        for j in range(5):
            start=pos+rot.to_matrix()@Vector((U(-.005,.005),U(-.005,.005),-h*.78))
            d=rot.to_matrix()@Vector((U(-.01,.01),U(-.01,.01),U(-.011,-.004)))
            tow.sweep([start,start+d*.6+Vector((0,.002,0)),start+d],[.0007,.00049,.00018],j%2,3,cap=False)
    tow.finish('basal threads',[jute,umber])
    # Once-peeled garlic and its curled translucent scraps.
    for x,y,a in [(1.337,1.952,.42),(1.304,1.798,1.63),(1.563,1.745,1.88),(1.421,1.736,1.18),(1.403,1.751,-.42),(1.331,1.788,.84)]:
        ob=turn('clove',[onion],(x,y,Z+.007),[(0,-.013),(.005,-.012),(.009,-.008),(.009,.001),(.006,.009),(.002,.015),(0,.017)],14,(pi/2,0,a))
        ob.scale.y=.78
        for v in ob.data.vertices:v.co.y+=v.co.z**2*17
    peel=Batch()
    for j in range(GARLIC_PAPER):
        x,y=R.choice([(1.32,1.852),(1.522,1.776),(1.337,1.983)])
        x+=U(-.042,.033);y+=U(-.03,.045)
        a=U(0,tau)
        width=U(.0016,.005)
        l=U(.008,.028)
        for i in range(6):
            t=i/5
            k=len(peel.v)
            for u in range(3):
                dx=(u-1)*width*(.3+.69*sin(pi*t))
                peel.v.append((x+t*l*cos(a)-dx*sin(a),y+t*l*sin(a)+dx*cos(a),Z+.00045+.004*(t-.32)**2+abs(dx)*.46+U(-.00025,.00033)))
            if i:
                for u in range(2):peel.poly((k+u-3,k+u-2,k+u+1,k+u),j%2)
    peel.finish('garlic paper',[onion,stripe])

def ginger():
    R=random.Random(SEED+52)
    hides=[mat('rhizome',h,.64,0,70,.0014,(1,1,3),wear='58391D',var=.71) for h in ('B88049','AC733E','CF9F5C')]
    tip=mat('fresh cut','EDC772',.52,0,91,.00026,var=.32)
    for i,(x,y,z,a) in enumerate([(1.263,1.838,.021,-.95),(1.321,1.865,.021,.31),(1.281,1.946,.022,.46)][:GINGER]):
        root=group('ginger',(x,y,Z+z),(0,.09,a))
        def knob(pos,rot,r,h):
            turn('knuckle',[hides[i],tip,earth],pos,[(0,-h*.46),(.71*r,-h*.44),(.9*r,-h*.42),(r,-h*.2),(.86*r,-h*.17,2),(.99*r,-h*.105),(.92*r,h*.14),(.74*r,h*.21,2),(.81*r,h*.29),(.75*r,h*.401),(.59*r,h*.433,1),(0,h*.435)],12,rot,root,
                 lambda r,z,a,j:(r*(1+.114*cos(a*3+z*90)+.082*sin(5*a+j)),z+.001*sin(2*a+j)))
        knob(O,(pi/2,0,0),.019,.092)
        for j in range(3):
            side=1 if j==1 else -1
            knob((side*.015,(j-1)*.023,.007),(R.uniform(-.48,.54),side*R.uniform(.62,1.53),.13),R.uniform(.011,.016),R.uniform(.034,.053))

def wet_rag():
    import craft
    m=mat('soaked muslin','6F7970',.41,0,68,.00084,wear='62503A',var=.58,coat=.13)
    bs=craft.principled(m);bs.inputs['Sheen Weight'].default_value=.21
    root=group('wet rag',(1.741,1.91,Z),(0,0,-.043))
    # folded wet stack with uneven leading edge
    folds=Batch()
    for n in range(4):
        for i in range(21):
            t=i/20
            for j in range(10):
                u=j/9
                x=.068*(u-.5)+.002*sin(t*17)+.002*sin(12*t+n*2)
                y=.217*(t-.5)+.009*sin(5*u+2*n)+.007*sin(n)
                z=.0066+n*.006+.0021*sin(13*u+3*t)+.001*sin(12*t+u)+.0035*u*u+.0012*sin(t*21+n)
                folds.v.append((x,y,z))
                k=len(folds.v)-1
                if i and j:folds.poly((k-11,k-10,k,k-1),int((j in (1,8)) and n==3))
    ob=folds.finish('damp folds',[m,blue],root)
    ob.modifiers.new('nap','SOLIDIFY').thickness=.0047

def bench_hardware(bench):
    import craft
    # Shift the central drawer out by half a handbreadth. The bail lies flat on its face.
    gap=DRAWER_GAP
    for ob in list(bench.children):
        if ob.name.startswith(P+'drawer') and abs(ob.location.y)<.1:ob.location.x-=gap
        if ob.name.startswith(P+'escutcheon') and abs(ob.location.y)<.1:ob.location.x-=gap
        if ob.name.startswith(P+'pull'):
            pts=ob.data.splines[0].points
            if abs(pts[1].co.y)<.16:
                for j,v in enumerate(pts):
                    v.co.x=-gap-.353-(.009 if j in (1,2,3,4) else 0)
            elif pts[1].co.y<-.5:
                for j,v in enumerate(pts):
                    v.co.x+=.013 if j in (1,2,3,4) else 0
    for dy in [-.421,.421]:
        box('open mortise',oak,(-.341,dy,.674),(.073,.021,.11),.002,parent=bench)
    box('drawer floor',oak,(-.338,0,.625),(.071,.844,.016),.002,parent=bench)
    for i in range(3):
        yy=b.BENCH_POS[1]+(i-1)*.942
        for j in range(4):
            screw((X+.007-(gap if i==1 else 0), yy+(.406 if j%2 else -.406),Z-(.184 if j<2 else .093)),m=iron if (i,j) in ((1,3),(2,1)) else brass,r=.0057 if j==1 else .0046)
    for x in [1.139,1.729]:
        for z in [.214,.849]:
            screw((x,1.232,z),rot=(pi/2,0,0),r=.0062)
    # Front shoe is propped up by a split of packing case.
    leg=next(ob for ob in bench.children if ob.name.startswith(P+'leg') and ob.location.y<-1 and ob.location.x<0)
    for vert in leg.data.vertices:
        if vert.co.z<0:vert.co.z+=.007
    vs=s._cuboid((1.152,1.271,b.FLOOR+.006),(.096,.119,.012))
    for i in [6,7]:vs[i]=(*vs[i][:2],b.FLOOR+.002)
    wedge=mesh('wedged toe',cane[0],vs,s._FACES,smooth=False)
    s._bevel(wedge,.00076)
    for name in ('uprights','rails'):
        m=bpy.data.materials[P+name]
        craft.vary(m,.019,.19,.11,3,seed=82)
        craft.grime(m,amount=.95,height=.91,seed=14)

def storage():
    R=random.Random(SEED+74)
    h=b.FLOOR+.209
    tinpaint=[mat('pitted can',color,.47,.46,35,.00047,wear='794C2C',var=.49) for color in ['92743E','436056','A69465']]
    for i,(x,y,a) in enumerate([(1.588,1.397,.14),(1.577,1.602,-.18),(1.587,3.819,.27),(1.289,3.968,-.29),(1.328,3.699,.02)][:OIL_TINS]):
        r=.073+.005*sin(i*3)
        length=R.uniform(.216,.302)
        over=i==4
        root=group('fallen oil tin' if over else 'oil tin',(x,y,h+(r if over else 0)),(0,pi/2 if over else 0,a))
        if over: root.location.x=1.248
        profile=[(0,0,1),(r,0,1),(r,.006),(r-.003,.009),(r-.003,length*.21),(r,length*.23),(r-.003,length*.26),(r-.003,length*.81),(r,length*.83),(r-.003,length*.85),(r-.003,length-.012,1),(r,length-.006,1),(r,length,1),(r*.9,length-.002,1),(0,length-.003)]
        def dent(r,z,a,j):
            k=(.32 if over else .071)*exp(-(abs(a-3.01)/.63)**2-((z-.49*length)/.059)**2)
            return r*(1-k),z
        turn('ribbed metal',[tinpaint[i%3],tin],O,profile,18,parent=root,warp=dent)
        disc('tin spout',flame if i%3 else tar,(-.036,0,length+.006),.019,.019,n=12,parent=root)
        wire('bail handle',iron,[(.003,-.027,length),(.018,-.027,length+.018),(.018,.027,length+.018),(.003,.027,length)],.003,root)
        if not over:label_arc(root,r-.003,.49*length,r*1.9,.33*length,paper if i else wax,i)
    tuber=[mat('root skin',h,.76,0,88,.00073,wear='533422',var=.5) for h in ['825235','7E4838','BB8748','BDA97D']]
    for i,(x,y,a) in enumerate([(1.329,1.471,-.23),(1.329,1.875,.11),(1.324,2.28,-.15),(1.334,3.383,.19)][:ROOT_BASKETS]):
        root=basket((x,y,h),.135,.176,.146+.016*sin(i),a,seed=i+17)
        disc('tubers below',tuber[i],(0,0,.066),.119,.103,n=16,parent=root).scale.y=1.14
        for j in range(TARO_PER_BASKET):
            ang=j*2.395
            r=.094*sqrt(j/TARO_PER_BASKET)
            p=(r*cos(ang),r*1.22*sin(ang),.128+.056*(1-r/.095)+R.uniform(-.005,.008))
            size=R.uniform(.028,.043)
            ob=turn('taro',[tuber[i],umber],p,[(0,-size),(.84*size,-.61*size),(size,0),(.76*size,.61*size),(.35*size,.93*size,1),(0,size)],8,(R.random(),R.random(),ang),root)
            ob.scale.z=1.32
    for i in range(PARCELS):
        packet((1.582+R.uniform(-.019,.016),1.854+i*.276,h),R.uniform(.13,.178),.223,R.uniform(.167,.294),R.uniform(-.31,.28),i,True)
    # Faintly off-centre nest, with a discoloured lower plate.
    for i in range(PLATES):
        p=(1.342+R.uniform(-.006,.007),2.933+R.uniform(-.006,.006),h+.0155*i)
        turn('spare plate',[ivory if i%4 else taupe,green if i%2 else blue],p,
             [(0,.006),(.068,0),(.076,0),(.079,.008),(.115,.023),(.126,.028,1),(.126,.032),(.114,.031),(.072,.013),(0,.013)],24)

# A packed, hand-directed patina map in table coordinates. This only controls how the
# planks take polish, oil and dents. Grain and open pores remain procedural in 3D.
MAP_W,MAP_H=1536,4096
MAP_U=b.BENCH_SIZE[0]
MAP_V=1.92

DETAIL=(1.158,2.17,.244,.1536,1952,1228)

def patina(origin_x=X,origin_y=Y,span_x=MAP_U,span_y=MAP_V,res_x=MAP_W,res_y=MAP_H):
    import numpy as np
    R=random.Random(SEED+74)
    U=R.uniform
    seed=np.random.default_rng(SEED+71)
    ns=np.zeros((res_y,res_x,4),dtype=np.float32)
    ns[:,:,3]=1
    def window(x,y,rx,ry,ch):
        a=max(0,math.floor((x-origin_x-rx)*res_x/span_x))
        d=min(res_x,math.ceil((x-origin_x+rx)*res_x/span_x))
        l=max(0,math.floor((y-origin_y-ry)*res_y/span_y))
        h=min(res_y,math.ceil((y-origin_y+ry)*res_y/span_y))
        a=min(res_x,a);l=min(res_y,l)
        d=max(d,0);h=max(h,0)
        u=(np.arange(a,d,dtype='f')+.5)*span_x/res_x+origin_x-x
        v=(np.arange(l,h,dtype='f')+.5)*span_y/res_y+origin_y-y
        return u[None,:],v[:,None],ns[l:h,a:d,ch]
    # R: watered areas, leached circles, raised tide at a drying rim
    def damp(x,y,rx,ry,ch,strength,ring=False):
        dx,dy,buf=window(x,y,rx*1.4,ry*1.4,ch)
        a=R.uniform(-.18,.18)
        t=dx/rx+a*dy/ry
        q=dy/ry
        rad=np.sqrt(t*t+q*q)
        if ring:
            th=np.arctan2(q,t)
            rad+=.014*np.sin(9*th)+.005*np.sin(27*th+1)+.016*np.sin(5*th+rx*30)
            edge=.044+.014*np.sin(5*th+2)
            intensity=np.exp(-np.square((rad-.953)/edge))*(.55+.36*np.cos(2*th+rx*50)+.12*np.sin(9*th))
            intensity+=.125*np.clip(8*(1-rad),0,1)
        else:
            rad+=.09*np.sin(5*q+rx*13)+.08*np.sin(9*t+ry*121)+.033*np.sin(18*q-11*t)
            intensity=np.clip((1-rad)*3.1,0,1)
        buf[:]=np.maximum(buf,intensity*strength)
    bx,by,_=b.RINSED_POS
    for x,y,r in [(1.228,1.284,.046),(1.491,1.31,.036),(1.619,1.628,.059),
                  (1.176,1.871,.039),(1.335,1.982,.036),(bx-.031,by+.059,.041),
                  (1.189,2.295,.033),(1.495,2.715,.069),(1.286,2.84,.038)][:HALOS]:
        damp(x,y,r,r,0,U(.48,.92),True)
    for x,y,rx,ry,sat in [(bx-.018,by+.047,.068,.059,.62),(1.295,2.275,.032,.023,.56),
        (1.182,2.289,.022,.063,.33),(1.659,1.871,.095,.103,.71),(1.422,1.903,.088,.067,.61),
        (1.616,1.391,.142,.068,.74),(1.101,1.519,.153,.286,.44),(1.176,1.968,.067,.119,.34),
        (1.419,1.46,.124,.122,.59),(1.293,2.861,.145,.225,.76)]:
        damp(x,y,rx,ry,0,sat)
    # Burnished arc of a knife wiped off beside the basket, old hot pans.
    for x,y in ((1.371,1.76),(1.305,1.324)):
        damp(x,y,.061,.061,1,.92,True)
    for i in range(120):
        x,y=R.choice([(1.368,1.247),(1.155,1.813),(1.287,2.236),(1.714,1.66),(1.276,2.80),(1.461,1.787)])
        r=U(.0011,.009)
        damp(x+R.gauss(0,.045),y+R.gauss(0,.038),r,r*U(.64,1.9),0,U(.25,.89))
    # knife scoring and the paler rim of a scrape
    def stroke(x,y,a,l,width,ch,amount):
        dx,dy,buf=window(x,y,abs(l*cos(a)*.5)+width*2,abs(l*sin(a)*.5)+width*2,ch)
        along=(dx*cos(a)+dy*sin(a))/(l*.5)
        cross=(-dx*sin(a)+dy*cos(a))/width
        line=np.clip(1.2-np.abs(cross+.087*np.sin(8*along))-.94*along**4,0,1)
        buf[:]=np.maximum(buf,line*amount)
    for px,py,n,ang in [(1.273,2.264,105,-.31),(1.189,1.969,61,.53),(1.39,1.736,73,.88),(1.384,1.274,125,-.36),(1.697,1.521,26,.17),(1.173,2.51,89,.46)]:
        for _ in range(n):
            a=R.gauss(ang,.51)
            x=R.gauss(px,.07);y=R.gauss(py,.059);l=U(.007,.105);w=U(.00019,.00087)
            stroke(x,y,a,l,w,1,U(.21,.81))
            if R.random()<.49:stroke(x-w*sin(a),y+w*cos(a),a,l*.96,w*.67,2,U(.15,.82))
    for j in range(11):
        stroke(1.365+U(-.005,.003),1.721+.002*j,-.23,U(.083,.20),U(.001,.005),0,U(.45,.96))
    for i in range(313):
        x=U(X,W);y=U(Y,2.74)
        stroke(x,y,pi*.5+U(-.029,.029),U(.02,.17),U(.0005,.0023),R.choice((1,2,2)),U(.14,.61))
    for i in range(4):
        edge=X+.18*i
        for x in (edge,edge+.18):
            dx,dy,buf=window(x,2.16,.016,1,1)
            buf[:]=np.maximum(buf,np.exp(-np.abs(dx)/.0036)*(.54+.146*np.sin(25*dy)+.16*np.cos(67*dy)))
    # bleached wear follows hands at the front of the work surface
    for i in range(44):
        x=R.choice([X+.007,1.264,1.309,1.412])
        damp(R.gauss(x,.012),U(Y,2.61),U(.005,.064),U(.036,.184),2,U(.09,.58))
    # The end of a small branch in the surface of the second plank. Growth
    # lines detour around the eye, with short pores in the early wood. mm.
    if origin_x==DETAIL[0]:
        dx,dy,_=window(1.2778,2.275,.2,.2,0)
        xx=1000*dx; yy=1000*dy
        pin=seed.normal(0,1,(res_y,res_x)).astype('f')
        # Irregular bands of fibres that run out before the next score.
        def field(nx,ny):
            grid=seed.normal(0,1,(ny,nx)).astype('f')
            xx=np.linspace(0,nx-1,res_x)
            rows=np.asarray([np.interp(xx,np.arange(nx),row) for row in grid],dtype='f')
            v=np.linspace(0,ny-1.001,res_y,dtype='f')[:,None]
            a=v.astype('i')[:,0]
            return rows[a]+(v-a[:,None].astype('f'))*(rows[a+1]-rows[a])
        bark=field(82,14)
        streak=field(550,27)
        wisp=field(1220,120)
        grain=xx+.045*yy+.48*np.sin(yy*.16+xx*.1)+.084*bark+.024*pin
        eye=np.sqrt(grain**2+(.52*yy)**2)
        drift=grain*(1-6.7/(eye+4.8))+.17*field(25,6)
        scan=np.linspace(-175,152,3300)
        def runs(pitch):
            return np.interp(drift,scan* pitch,seed.uniform(-1,1,len(scan))).astype('f')
        age=runs(1.1)
        thread=runs(2.9)
        cut=np.clip(.45*thread+.29*age+.24*streak+.28*wisp+.15*pin-.29,0,1)
        # Dry patch under a previous bowl, a sharp outer tide line and
        # feathering into wet pores where the foot made incomplete contact.
        dd=np.hypot(xx-39,yy+30)+.26*bark+.19*streak+.079*pin
        arc=np.clip(.68+.19*bark+.22*np.sin(yy*.24+xx*.19),0,1)
        stain=np.exp(-((dd-34)/1.32)**2)*arc
        dark=np.exp(-(eye/2.27)**2)*(.82+.12*pin)+.37*np.exp(-((eye-3.01)/.44)**2)
        seam=np.exp(-np.abs(xx+17.8)*.34)
        active=np.clip(np.minimum(121-np.abs(xx+2),76-np.abs(yy+28.2))*.105,0,1)
        # R is absorption, G is height lost to tools and pores, B sunken
        # pale fibres and powder rubbed into the pores by the board.
        water,score,worn=(ns[:,:,i] for i in range(3))
        water[:]=np.clip(water*(1-active*.31)+active*(.76*stain+.12*bark+.17*age+.1*streak+.18*seam),0,1)
        score[:]=np.clip(score*(1-active*(.27+.12*bark))+active*(.21*age+.14*thread+.78*cut+.042*pin+dark+.19*stain),0,1)
        powder=np.exp(-np.abs(yy-25)*.11)*np.clip(.66+.39*streak+.76*pin+.47*bark,0,1)
        powder+=np.exp(-np.abs(xx+17.8)*.48)*np.clip(.57+.58*field(52,85)+.42*pin,0,1)
        powder+=np.exp(-((xx-3)/12)**2-((yy-13)/6)**2)*np.clip(.43+.55*pin+.2*bark,0,1)
        worn[:]=np.clip(worn*(1-active*.3)+active*(1.24*powder+.12*seam+.105*streak-.113*thread-.08*age),0,1)
        # Hairline checks radiating from the old pin knot.
        for sign in (-1,1):
            for j in range(3):
                a=1.57+U(-.13,.18)
                l=U(.003,.014)
                stroke(1.2778+U(-.0004,.0004)+sign*.47*l*cos(a),2.275+sign*.47*l,a,l,U(.00012,.00043),1,U(.58,1))
        # Isolated shadows below the films, thinner and more diffuse
        # than the water itself. Use the same world coordinates as the china.
        for x,y,rx,ry in [(1.295,2.2631,.0125,.010),(1.3013,2.2702,.008,.008),
                          (1.307,2.2693,.006,.005),(1.273,2.2512,.007,.006),
                          (1.337,2.277,.007,.008),(1.328,2.2811,.005,.005),
                          (1.377,2.257,.009,.008)]:
            damp(x,y,rx,ry,0,U(.77,.97))
        for cx,cy,rad in [(1.221,2.238,.034),(1.380,2.261,.039)]:
            damp(cx,cy,rad,rad,2,.97,True)
        for i in range(45):
            a=R.gauss(1.57,.31) if i<35 else U(.1,pi)
            x=U(1.239,1.366)
            y=U(2.232,2.299)
            l=U(.005,.037)
            w=U(.00012,.00062)
            stroke(x,y,a,l,w,1,U(.32,.89))
            if i%3==0:stroke(x+w,y,a,l*.78,w*.54,2,.75)
    for i in range(0,res_y,128):
        ns[i:i+128,:,:3]*=seed.uniform(.76,1.17,size=(min(res_y-i,128),res_x,1)).astype('f')
    tex=bpy.data.images.new(P+'old hand marks',width=res_x,height=res_y,alpha=False,float_buffer=False)
    tex.colorspace_settings.name='Non-Color'
    tex.pixels.foreach_set(ns.ravel())
    tex.update()
    tex.pack()
    return tex

def grain(m,index,tex,detail):
    import craft
    nt=m.node_tree
    nt.nodes.clear()
    def node(name):return nt.nodes.new('ShaderNode'+name)
    link=nt.links.new
    p=node('BsdfPrincipled')
    link(p.outputs[0],node('OutputMaterial').inputs['Surface'])
    def vm(op,sock,v):
        n=node('VectorMath');n.operation=op
        link(sock,n.inputs[0])
        if hasattr(v,'node'):link(v,n.inputs[1])
        else:n.inputs[1].default_value=v
        return n.outputs[0]
    def scalar(op,a,b=None):return craft._math(nt,op,a,b)
    def mul(a,b):return scalar('MULTIPLY',a,b)
    def add(a,b):return scalar('ADD',a,b)
    def mix(f,a,b):return craft._mix_color(nt,f,a,b)
    def noise(p,s,d=3,rough=.55):
        return craft._noise(nt,s,detail=d,coords=p,rough=rough).outputs[0]
    def levels(sock,start,end,lo,hi):
        n=node('MapRange')
        link(sock,n.inputs[0])
        for k,v in enumerate((start,end,lo,hi)):n.inputs[k+1].default_value=v
        return n.outputs[0]
    world=node('NewGeometry').outputs['Position']
    local=node('TexCoord').outputs['Object']
    # offset from pith, gently buckled grain, then axis-parallel bands.
    phase=vm('ADD',local,((.082,-.073,.039,-.092)[index],.95*index+.12,.093+index*.017))
    n=craft._noise(nt,3.9,4,coords=vm('MULTIPLY',phase,(1.5,.29,1.15)))
    curve=vm('ADD',phase,vm('MULTIPLY',vm('ADD',n.outputs['Color'],(-.5,-.5,-.5)),(.032,.007,.026)))
    ring=node('TexWave');ring.wave_type='RINGS';ring.rings_direction='Y'
    link(curve,ring.inputs['Vector'])
    for slot,val in [('Scale',86.+index*6),('Distortion',3.0),('Detail',3.5),('Detail Scale',.095),('Detail Roughness',.69)]:
        ring.inputs[slot].default_value=val
    summer=levels(ring.outputs[0],.66,1,0,.77)
    strand=vm('MULTIPLY',curve,(1,.091,1))
    band=noise(strand,64,5)
    fibre=noise(strand,478,3,.62)
    pore=noise(vm('MULTIPLY',phase,(1,.188,1)),1370,2)
    split=levels(pore,.535,.752,0,1)
    age=noise(world,6,6,.68)
    rubbed=noise(world,32,4)
    mapnode=node('TexImage')
    mapnode.image=tex;mapnode.extension='CLIP';mapnode.interpolation='Cubic'
    link(vm('MULTIPLY',vm('ADD',world,(-X,-Y,0)),(1/MAP_U,1/MAP_V,1)),mapnode.inputs[0])
    mask=mapnode.outputs[0]
    if index<2:
        x0,y0,sx,sy=DETAIL[:4]
        local=node('TexImage')
        local.image=detail;local.extension='CLIP';local.interpolation='Cubic'
        link(vm('MULTIPLY',vm('ADD',world,(-x0,-y0,0)),(1/sx,1/sy,1)),local.inputs[0])
        mask=mix(local.outputs[1],mask,local.outputs[0])
    attrs=node('SeparateColor');link(mask,attrs.inputs[0])
    water,score,worn=attrs.outputs[:3]
    # The patina map stops at the exact edge of the top.
    xyz=node('SeparateXYZ');link(world,xyz.inputs[0])
    top=levels(xyz.outputs[2],Z-.018,Z,0,1)
    water=mul(top,water);score=mul(top,score)
    # Modulated sheen, muted colour in porous end-grain, old soaked patches.
    wet=levels(add(mul(water,1.17),add(mul(age,.56),mul(rubbed,.43))),.575,1.15,0,1)
    if index==1:
        # A very slow wicking front from the standing film beside the bowl.
        # Shift the leading edge by millimetres without moving the droplets.
        r=vm('MULTIPLY',vm('ADD',world,(-1.296,-2.264,-Z)),(97,51,200))
        ln=node('VectorMath');ln.operation='LENGTH';link(r,ln.inputs[0])
        progress=node('Value').outputs[0]
        for f,radius in ((-2,.55),(27,.78),(68,1.07),(125,1.24)):
            progress.default_value=radius
            progress.keyframe_insert(data_path='default_value',frame=f)
        nt.animation_data.action.name=P+'rinse absorbed by elm'
        front=add(scalar('SUBTRACT',progress,ln.outputs['Value']),mul(score,.47))
        wet=scalar('MAXIMUM',wet,levels(front,-.12,.27,0,.96))
    dry=levels(add(mul(band,.47),add(mul(fibre,.24),mul(age,.29))),.36,.637,0,1)
    base_color=mix(dry,s.linear(['55311F','53321C','452819','4B3121'][index]),s.linear(['BA8D60','B48558','AE855F','A57850'][index]))
    grain=mix(mul(summer,levels(fibre,.29,.70,.65,.17)),base_color,s.linear('492817'))
    grain=mix(mul(split,.49),grain,s.linear('3F2D21'))
    grain=mix(mul(worn,.66),grain,s.linear('B99B74'))
    grain=mix(mul(score,.84),grain,s.linear('33211A'))
    grain=mix(mul(wet,.63),grain,s.linear('4B2917'))
    # Pale old flour hangs on the rubbed fillet beside the board.
    if index<2:
        powder=mul(local.outputs[1],levels(worn,.61,1,0,.68))
        grain=mix(powder,grain,s.linear('DDC9AA'))
    link(grain,p.inputs['Base Color'])
    rough=add(levels(rubbed,.26,.69,.42,.67),mul(wet,-.269))
    if index<2:rough=add(rough,mul(powder,.32))
    link(rough,p.inputs['Roughness'])
    link(mul(.41,wet),p.inputs['Coat Weight'])
    link(levels(age,.34,.62,.104,.266),p.inputs['Coat Roughness'])
    # Open pores and small tool cuts across growth rings. No actual change to Z.
    broad=node('Bump')
    broad.inputs['Strength'].default_value=.51;broad.inputs['Distance'].default_value=.00041
    link(add(add(band,mul(summer,-.19)),mul(score,-.62)),broad.inputs['Height'])
    link(broad.outputs[0],p.inputs['Coat Normal'])
    fine=node('Bump')
    link(broad.outputs[0],fine.inputs['Normal'])
    fine.inputs['Distance'].default_value=.00022
    link(levels(wet,0,1,.59,.21),fine.inputs['Strength'])
    link(add(fibre,mul(split,-.79)),fine.inputs['Height'])
    link(fine.outputs[0],p.inputs['Normal'])


def old_join():
    # Raised shavings on the bruised edges and old pale filler trapped
    # below the bearing plane, in islands held down by little cross fibres.
    R=random.Random(2819)
    U=R.uniform
    putty=mat('dried paste','C9B288',.87,0,1400,.00009,var=.41)
    sap=mat('lifted grain','966238',.63,0,685,.00013,(1,.23,1),var=.48)
    data=Batch()
    for i in range(28):
        y=U(2.228,2.30)
        x=1.26+U(-.00042,.00042)
        z=Z-U(.00049,.00143)
        w=U(.00033,.00086)
        l=U(.0021,.0088)
        pts=[(x+U(-.00018,.00018),y+l*t,z+U(-.00011,.00012)) for t in (0,.26,.5,.82,1)]
        data.sweep(pts,[w*a for a in (.13,.71,1,.83,.16)],R.choice([0,0,1,2]),5,aspect=.48)
    for i in range(52):
        side=R.choice((-1,1))
        x=1.26+side*U(.00086,.00212)
        y=U(2.235,2.305)
        l=U(.00076,.0043)
        z=Z-.00007-max(0,.00195-abs(x-1.26))*.46
        pts=[(x-side*t*t*U(.00028,.00096),y+l*t,z+t*U(.00009,.00044)) for t in (0,.42,.81,1)]
        w=U(.000064,.00021)
        data.sweep(pts,[w,w*.84,w*.46,w*.07],R.choice([0,1,1,1,2]),4,aspect=.54)
    for i in range(53):
        x=1.26+U(-.00072,.00072)
        y=R.choice((2.249,2.271,2.275,2.282,2.294))+U(-.003,.003)
        r=U(.000093,.00039)
        z=Z-U(.00035,.00118)
        data.sweep([(x,y-r,z),(x,y,z+.23*r),(x,y+r,z)],[.52*r,r,.3*r],0 if i%5 else 2,4)
    data.finish('remains in join',[putty,sap,weather])

def plank_finish(bench):
    tex=patina()
    detail=patina(*DETAIL)
    planks=sorted([o for o in bench.children if o.name.startswith(P+'top')],key=lambda o:o.location.x)
    for index,o in enumerate(planks):
        eased_plank(o,index)
        grain(o.active_material,index,tex,detail)
    # Dark compressed fill at the tongue of each plank join
    for i in range(3):
        box('joint',coal,(X+.18*(i+1),b.BENCH_POS[1],Z-.029),(.00074,2.997,.052),0)

def eased_plank(ob,index):
    """Wear the *existing* top along the grain, keeping the bearing face at exactly Z."""
    R=random.Random(SEED+1000+index)
    U=R.uniform
    ys=[-1.5,-1.4995,-1.498,-1.496]
    ys+=[-1.484+i*.056+U(-.006,.006) for i in range(54)]
    if index<2:ys+=[-.504+.00129*i+U(-.00034,.00034) for i in range(92)]
    ys.extend([1.496,1.498,1.4995,1.5])
    ys.sort()
    cuts=[(U(-1.47,1.44),U(.003,.055),U(.0008,.0034),(-1)**i) for i in range(14)]
    cuts.extend([(-.455,.002,.0017,-1),(-.435,.008,.00164,1),(-.419,.003,.00144,1),(-.439,.0021,.0015,-1),(-.4,.005,.0011,1)])
    v=[];f=[]
    for j,y in enumerate(ys):
        edge=max(0,(abs(y)-1.498)/.002)
        rise=.00257*(1-sqrt(max(0,1-edge**2)))
        sides=[]
        for side in (-1,1):
            wear=.00018+.00011*sin(16*y+2*side+index)+.00006*sin(51*y)
            chip=sum(d*exp(-((y-a)/l)**2) for a,l,d,sn in cuts if side==sn)
            if index==0 and side<0: wear+=.00132+.00033*sin(6*y)+.00018*sin(21*y)
            r=.00124+wear+chip*.68+U(-.00015,.00015)
            x=.0897-wear-chip*.28+(.00016*sin(y*404+index)+.000064*sin(y*1093) if -.51<y<-.39 and index<2 else 0)
            top=.03-rise
            sides.append([(side*(x-r-.00073),y,top),(side*(x-r),y,top),
                 (side*(x-.45*r),y,top-.11*r),(side*(x-.14*r),y,top-.44*r),
                 (side*x,y,top-r),(side*x,y,top-r-.0012),
                 (side*.08945,y,-.0288+rise),(side*.0883,y,-.03+rise)])
        row=list(reversed(sides[0]))+sides[1]
        k=len(v);n=len(row);v.extend(row)
        if j:
            for i in range(n):
                nxt=(i+1)%n
                f.append((k-n+i,k-n+nxt,k+nxt,k+i))
    f.extend([tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))])
    ob.modifiers.clear()
    me=ob.data
    me.clear_geometry()
    me.from_pydata(v,[],f);me.update()
    me.polygons.foreach_set('use_smooth',[True]*(len(f)-2)+[False]*2)

def checks_and_screws():
    R=random.Random(SEED+244)
    U=R.uniform
    splinter=Batch()
    for x,y,l in [(1.116,Y+.002,.124),(1.387,Y+.002,.194),(1.212,1.794,.154),(1.641,1.74,.166)][:SPLITS]:
        pts=[]
        for i in range(27):
            a=i/26
            pts.append(Vector((x+.0012*sin(14*a)+.007*sin(2*a)+U(-.00048,.00048),y+l*a,Z+.000019)))
        splinter.sweep(pts,[.00127*(1-i/27)**.8 for i in range(27)],0,4,cap=False,aspect=.079)
        for i in [5,14,17]:
            sign=(-1)**i
            line=[pts[i]+Vector((.000014*sign*t**2,.00321*t,0)) for t in range(13)]
            splinter.sweep(line,[.00046*(1-j/13) for j in range(13)],1,4,cap=False,aspect=.16)
        if y<1.21:
            line=[(x+.0004*sin(t*2.3)-.00014*t,Y-.00001,Z-.002-.004*t) for t in range(12)]
            splinter.sweep(line,[.00139*(1-t/12) for t in range(12)],0,4,cap=False,aspect=.12,reference=(0,1,0))
    for i in range(74):
        side=R.choice([-1,1])
        x=1.26+side*U(.00072,.00163)
        y=U(2.18,2.33)
        start=Vector((x,y,Z-U(.00112,.00223)))
        d=Vector((-side*U(.00032,.00089),U(.00053,.00384),U(-.00006,.00073)))
        splinter.sweep([start,start+d*.4+Vector((.00008,0,.00013)),start+d],[.00016,.000095,.000017],R.choice([0,1,1,2]),4)
    splinter.finish('deep checks and seam fibres',[coal,weather,umber,skin])
    # Bent strap spanning a split across the southern end. Stop below the top surface.
    box('end strap',iron,(1.221,Y-.0018,Z-.031),(.238,.0036,.029),.0027,(0,.021,0))
    for i,x in enumerate([1.122,1.207,1.238,1.31]):
        z=Z-.031+(1.221-x)*.021+.0039*sin(2.61*i+.4)
        if i==1:
            disc('lost screw',coal,(x,Y-.0036,z),.0059,.0018,(pi/2,0,0),n=14)
            continue
        disc('head washer',tin if i!=1 else iron,(x,Y-.0042,z),.009,.0018,(pi/2,0,0),n=14)
        screw((x,Y-.0056,z),rot=(pi/2,0,0),m=brass if i!=1 else tin,r=.0056)
    # Smooth-spun heads set into plugs, along the end-grain.
    disc('peg',umber,(1.15,Y+.072,Z-.00039),.0094,.001,n=22)
    screw((1.15,Y+.072,Z-.00113),rot=O,m=iron,r=.004)

def splashes():
    # Thin droplets sitting on the darker absorbed shadows on the onion bench.
    R=random.Random(SEED+28)
    U=R.uniform
    gloss=mat('surface tension','8F6541',.097,0,97,.000024,coat=.66)
    bs=gloss.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Transmission Weight'].default_value=.82;bs.inputs['IOR'].default_value=1.333
    bs.inputs['Coat IOR'].default_value=1.333
    gloss2=mat('rubbed oil','6B3C19',.21,0,25,.00006,coat=.54,var=.45)
    drops=Batch()
    for j in range(FLECKS):
        x,y=R.choice([(1.354,1.278),(1.553,1.271),(1.388,1.799),(1.235,1.951),(1.124,1.781),(1.264,1.343),(1.341,1.852)])
        x+=R.gauss(0,.025)
        y+=R.gauss(0,.021)
        r=.00039+.00341*R.random()**2.6
        a=U(.91,1.78)
        z=U(.17,.41)*r
        start=len(drops.v)
        n=10 if r>.0015 else 7
        for k,(rad,h) in enumerate([(1,-.00009),(.938,z*.52),(.67,z*.882),(.21,z)]):
            for i in range(n):
                phi=tau*i/n
                rr=r*rad*(1+.09*sin(phi*3+j)+.056*sin(phi*2+1))
                drops.v.append((x+rr*cos(phi),y+a*rr*sin(phi),Z+h))
                if k:
                    p=start+n*k
                    u=(i+1)%n
                    drops.poly((p+i-n,p+u-n,p+u,p+i),int(j%8==4))
        drops.poly(tuple(range(len(drops.v)-n,len(drops.v))),int(j%8==4))
    drops.finish('damp beads',[gloss,gloss2])
# From outside the pass the short north return is seen almost edge-on, against
# the bright ceramic squares next to the calendar. Keep this small and earthy.

def citrus():
    R=random.Random(SEED+26)
    U=R.uniform
    skin1=mat('sun-dried peel','81431E',.62,0,111,.00081,wear='462515',var=.86)
    skin2=mat('pomelo','A15D2A',.58,0,185,.00072,wear='512918',var=.58)
    pith=mat('pith','C99157',.8,0,153,.00113,wear='835428',var=.51)
    x=W-.084
    box('drying rail',oak,(W-.031,2.593,1.795),(.049,.887,.069),.004,(.009,0,0))
    for y in (2.193,2.968):
        screw((W-.056,y,1.791))
    for row,count in enumerate(PEEL_COUNTS):
        y=(2.779,2.464)[row]
        disc('drying peg',oak,(W-.076,y,1.812),.013,.082,(0,-1.36,0),n=14)
        disc('end stop',tin,(W-.113,y,1.819),.017,.009,(0,-1.36,0),n=16)
        root=group('peel braid',(x+.003,y,1.829))
        wire('hemp loop',umber,[(.002,-.016,-.13),(.001,-.013,-.019),(0,-.009,-.005),(0,0,0),(0,.008,-.006),(0,.014,-.017),(.002,.014,-.13),(.004,0,-.135)],.0021,root)
        for i in range(4):
            wire('reed knot',jute,[(.008*sin(a),.018*cos(a),-.119+i*.004+.003*cos(a)) for a in [j*tau/12 for j in range(12)]],.0018,root,True)
        citrus=Batch()
        strand=[(.004,0,-.135)]
        for i in range(count):
            # Three lobes pressed inward as they dry, torn edges curling away from the pith.
            ox,oy,oz=.005,U(-.007,.007),-.146-i*.043+U(-.009,.009)
            strand.append((ox,oy,oz))
            tilt=U(-.61,.61)
            rot=Euler((U(-.8,.8),tilt,U(-pi,pi))).to_matrix()
            for arm in range(3):
                a=tau*arm/3+U(-.23,.23)
                r=U(.036,.053)
                curl=U(.32,1.28)
                hue=R.choice([0,0,1])
                for j in range(7):
                    t=j/6
                    for u in range(6):
                        w=(u/5-.5)*2
                        d=(.002+r*t)*(1+.085*sin(8*w+i)*t)
                        spread=w*(.004+.015*sin(pi*t)**.6)
                        p=Vector((cos(a)*d-sin(a)*spread,sin(a)*d+cos(a)*spread,-t*t*curl*.037+.004*w*w+.0011*sin(5*t+5*w)))
                        pt=rot@p+Vector((ox,oy,oz))
                        pt.x=max(-.048,min(.047,pt.x))
                        k=len(citrus.v)
                        citrus.v.append(pt)
                        if j and u:citrus.poly((k-7,k-6,k,k-1),hue)
        strand.extend([(.005,0,oz-.014),(-.004,-.008,oz-.019),(.002,-.013,oz-.009),(.009,-.003,oz-.014),(.006,.003,oz-.023),(.009,.002,oz-.039)])
        wire('hanging spine',umber,strand,.0026,root)
        ob=citrus.finish('sun-dried citrus',[skin1,skin2,pith],root)
        sol=ob.modifiers.new('pith','SOLIDIFY');sol.thickness=.0029;sol.material_offset=2;sol.material_offset_rim=2
        for f in range(-8,137,4):
            wind=exp(-((f-21-row*3)/11)**2)+.59*exp(-((f-56-row*3)/9)**2)+.81*exp(-((f-92-row*3)/13)**2)
            root.rotation_euler=(.064*wind+.033*sin(f*.182-row),.008+.026*wind+.022*sin(f*.16+row),.24*sin(f*.127+row)+.15*wind)
            root.keyframe_insert(data_path='rotation_euler',frame=f)
        root.animation_data.action.name=P+'peel turns'

def anise_crock():
    """Old soy and a little red oil at the crock neck, two whole stars and broken cloves."""
    R=random.Random(SEED+66)
    U=R.uniform
    root=group('five spice',(1.412,1.919,Z))
    pitch=mat('red oil','641F0B',.18,0,33,.00009,coat=.5,var=.39)
    star=mat('star anise','884727',.52,0,126,.00031,wear='502512',var=.56)
    turn('brine',[soy],O,[(0,.018),(.042,.018),(.048,.075),(.046,.088),(.043,.093),(.041,.0935),(.038,.092),(0,.092)],44,parent=root)
    pods=Batch()
    for px,py,size in [(0,-.023,.015),(.012,.012,.016),(-.023,.008,.013)]:
        for i in range(8 if px>=0 else 4):
            a=i*tau/8+sin(px*200)
            d=Vector((sin(a),cos(a),0))*size*U(.81,1.04)
            p=Vector((px,py,.0937))
            for side in [-1,1]:
                pods.sweep([p+Vector((d.y*side*.13*sin(pi*t),-d.x*side*.13*sin(pi*t),.003*t*t+.002*sin(t*pi)))+d*t for t in (0,.22,.53,.71,1)], [.00094,.0021,.0016,.0011,.0003],0,5,aspect=1.95,reference=(0,0,1))
            pods.sweep([p+d*t+Vector((0,0,.0027)) for t in (.21,.5,.72)], [.00086,.002,.001],1,5)
    for i in range(43):
        a=U(0,tau);r=U(.012,.039)
        p=Vector((r*cos(a),r*sin(a),.0924))
        pods.sweep([p,p+Vector((.001,.0004,.00018))],U(.00055,.00179),2,6,aspect=.49,reference=(0,0,1))
    pods.finish('anise pods',[star,earth,pitch],root)
    # old cloth stopper threads clinging to the collar
    for i in range(2):
        wire('rim twine',jute,[(.049*cos(a),.049*sin(a),.101-.0035*i+.0012*sin(a+1.6)) for a in [k*tau/40 for k in range(40)]],.00168,root,True)
    wire('cord end',jute,[(-.041,.027,.101),(-.05,.031,.099),(-.052,.034,.089),(-.053,.038,.064),(-.054,.036,.048)],.00185,root)

def stopper_cloth(root,r,h,lip,idx,material):
    # Pleating flattens into the binding, fans back open below the cord.
    R=random.Random(SEED+idx*9)
    n=54
    a0=R.uniform(1.73,3.17)
    folded=Batch()
    for j,(mult,z,crease) in enumerate([(.01,1.050,.00),(.65,1.048,.042),(.97,1.045,.22),
                 (1.027,1.029,.29),(1.04,.988,.53),(1.04,.936,.22),(1.039,.901,.09),
                 (1.08,.882,.44),(1.16,.839,.86),(1.23,.789,1.5)]):
        for i in range(n):
            a=tau*i/n
            fold=sin(a*11+.13*sin(a*5)+idx)+.53*sin(18*a+idx+j*.24)+.25*sin(a*26-.7*j)
            outer=(lip+.047)*r
            rr=max(.0001,mult*outer+crease*.0028*fold)
            if j>=8:rr=max(rr,(.848 if j==8 else 1.04)*r+.0014*fold)
            height=z*h+(.0017*sin(6*a+j*.16)+.0012*cos(9*a)+.0024*sin(a*3))*min(.75,crease+.05)
            if j==9:height+=.016*sin(3*a+.3)+.005*cos(a*6)+.003*sin(a*13)
            k=len(folded.v)
            folded.v.append((rr*cos(a),rr*sin(a),height))
            if j:
                t=k+1 if i<n-1 else k+1-n
                folded.poly((k-n,k,t,t-n))
    ob=folded.finish('creased cover',[material],root)
    ob.modifiers.new('cover hem','SOLIDIFY').thickness=.00048
    binding=Batch()
    points=[]
    for i in range(87):
        a=a0+tau*i/26
        rr=(lip+.047)*r*1.043+.0012
        points.append((rr*cos(a),rr*sin(a),h*.901+i*.000097+.0015*sin(a*3+i/100)))
    binding.sweep(points,.00166,0,4)
    for sign in [-1,1]:
        binding.sweep([Vector(points[0])+Vector((-.018*t-.016*t*t,sign*.019*t+.004*sin(t*8),-.056*t*t+.002*sin(t*9))) for t in [j/9 for j in range(10)]],.00158,0,5)
    binding.finish('bast string',[umber],root)

def jar_details(root,r,h,lip,m,idx,mode):
    # A broken band of brushwork and the hand-drawn sprays from local china.
    R=random.Random(SEED+12*idx)
    strokes=Batch()
    def pos(a,z,offset=.00026):
        rr=r*(1+.005*cos(4*a+idx)+.006*sin(2*a+12*z)+.001)+offset
        return (rr*cos(a),rr*sin(a),z)
    if idx in (1,5,7,11,13):
        for z,d in [(.166,.00071),(.191,.0014),(.583,.00126)]:
            strokes.sweep([pos(a,h*z+.001*sin(a*5+idx)) for a in [tau*i/32 for i in range(32)]],d,0,4,True)
        if idx in (7,11,13):
            for j in range(3):
                a=1.45+j*1.02
                for theta in [-.5,.13,.48]:
                    th=theta+R.uniform(-.11,.11)
                    for i in range(8):
                        t=i/7
                        k=len(strokes.v)
                        for side in (-1,1):
                            angle=a+t*th+.14*sin(pi*t)+side*.076*sin(pi*t)**.61
                            strokes.v.append(pos(angle,h*(.29+.22*t),.00066))
                        if i:strokes.poly((k-2,k-1,k+1,k),0)
            strokes.finish('rush motif',[lapis if idx==7 else skin],root)
        else:
            strokes.finish('kiln bands',[lapis],root)
    if (mode=='pickles' and idx in (0,6,11)) or (mode=='spice' and idx==6):
        stopper_cloth(root,r,h,lip,idx,(rag if idx==0 else skin if idx==11 else paper))
    elif idx in (2,5,9):
        grooves=Batch()
        for k in range(34):
            a=k*tau/34
            rr=r*(lip+.027)
            xx,yy=rr*cos(a)+.001*sin(idx),rr*sin(a)
            grooves.sweep([(xx,yy,h*t) for t in [.942,.963,1.008]],.001,0,4,cap=False)
        grooves.finish('thumb grooves',[tin if idx==2 else tar if idx==5 else m],root)
    if idx in (2,5,6,9):
        fleck=Batch()
        for k in range(8):
            a=R.uniform(1.7,3.93)
            z=R.uniform(.47,.63)*h
            length=R.uniform(.01,.044)
            fleck.sweep([pos(a+.009*sin(j),z-j*length/6,.00021) for j in range(7)],
                        [.0008,.0011,.00068,.00052,.00064,.00111,.00056],0,4)
        fleck.finish('soy drips',[earth],root)

def shelf_repairs():
    # Folded rusted corner clamps at the front lip and a scored timber face.
    R=random.Random(SEED+107)
    U=R.uniform
    for y in (.371,1.091,1.949):
        box('folded patch',iron,(W-.258,y,SHELF_Z-.014),(.003,.026,.061),.001)
        box('folded return',iron,(W-.221,y,SHELF_Z-.047),(.077,.026,.003),.001)
        for z in [-.029,.001]:screw((W-.261,y,SHELF_Z+z),m=brass if y==1.091 else tin,r=.0042)
    scars=Batch()
    for i in range(87):
        x=W-.25604
        y=U(.333,1.943)
        z=SHELF_Z+U(-.008,.026)
        w=U(.002,.054)
        r=U(.00036,.00117)
        pts=[(x,y+w*t,z+.00048*sin(11*t+i)+.00078*t) for t in [0,.2,.52,.79,1]]
        scars.sweep(pts,[r*.25,r,r*.84,r*.48,r*.06],i%3,3,aspect=.16,reference=(1,0,0),cap=False)
    for i in range(48):
        y=U(.33,1.98)
        z=RAIL_Z+U(-.044,.028)
        w=U(.006,.035)
        x=W-.06762
        scars.sweep([(x,y,z),(x,y+w*.78,z+.001),(x,y+w,z+.0002)],[.00091,.00048,.00012],i%3,3,cap=False)
    scars.finish('scored rails',[cap,weather,umber])
    # A sprung corner repair holds two pieces of splintering cabinet cheek together.
    for z in (SHELF_Z+.062,SHELF_Z+.34):
        box('corner plate',iron,(1.628,1.9975,z),(.107,.003,.026),.001,(0,.037,0))
        box('return lip',iron,(1.5745,1.983,z),(.003,.03,.026),.001)
        for xx in (1.589,1.648):
            screw((xx,1.9997,z),rot=(-pi/2,0,0))
    for y in (.659,.88,1.349,1.653):
        screw((1.544,y,SHELF_Z+.012),r=.0033)

def bunch_tie():
    x,y,z=b.ONION_POS
    pos=Vector((x+.022,y-.008,z+.05))
    horizontal=Vector((sin(.31),cos(.31),0))
    axis=Vector((-cos(.31),sin(.31),0))
    loop=Batch()
    path=[]
    for j in range(107):
        t=j/106
        a=tau*t*2.62+.85
        path.append(pos+horizontal*(.057*cos(a)) + Vector((0,0,.026*sin(a)+.002*cos(3*a)-.0012*sin(7*a)))+axis*((t-.5)*.011+.002*sin(a*2+.6)))
    loop.sweep(path,.00147,0,5)
    for i in (0,1):
        loop.sweep([path[0]+Vector((-.026*t+.007*sin(6*t),.011*t+.015*i*t,.006*sin(7*t)-.037*t*t)) for t in (0,.17,.28,.37,.55,.74,.86,1)],.00142,0,4)
    loop.finish('vegetable tie',[umber])

def wet_stone():
    # Worn whetting tracks with steel slurry clinging to their edges.
    R=random.Random(SEED+199)
    U=R.uniform
    whet=mat('whetstone sludge','42433F',.31,.23,99,.00026,var=.41,coat=.18)
    old=mat('chamfer','928673',.58,.09,128,.00022,var=.29)
    marks=Batch()
    for i in range(HONING_TRACKS):
        x=U(-.021,.023);y=U(-.069,.026);z=.039522
        l=min(.072-y,U(.019,.133))
        dx=U(-.014,.012);r=U(.00031,.00144)
        if abs(x+dx)>.026:dx*=-.45
        pts=[(x+dx*t+.00035*sin(13*t+i),y+l*t,z) for t in (0,.27,.64,1)]
        marks.sweep(pts,[r*.13,r,r*.83,r*.14],int(i%5==1),4,aspect=.087,cap=False)
    marks.finish('honing slurry',[whet,old],C.objects[P+'grit block'])
    # A few dust pips and mottling across hardware used by hand.
    import craft
    for material in (tin,green,oak,iron,ivory,clay,jute):
        craft.vary(material,hue=.009,value=.18,rough=.14,scale=9.2,seed=6)
    for material in (brass,tin,green):
        craft.grime(material,amount=.57,height=.75,seed=19)


def end_post():
    # An old wall-mounted cap lifter on the near leg. Dark throat,
    # worn lower lip and side cheeks, a mismatched bright replacement screw.
    root=group('bottle opener',(1.148,1.232,.786),(0,.072,0))
    alloy=mat('cast nickel','8C816A',.43,.73,68,.00041,wear='513A29',var=.81)
    hoop=Batch()
    path=[(-.016,0,.017),(-.025,-.009,.013),(-.027,-.018,.002),(-.021,-.023,-.008),
          (-.012,-.026,-.012),(.013,-.026,-.012),(.021,-.023,-.008),(.028,-.017,.002),
          (.026,-.008,.012),(.015,0,.017)]
    hoop.sweep(path,[.006,.0058,.005,.005,.004,.004,.005,.005,.006,.006],0,7)
    hoop.finish('lifter',[alloy],root)
    for k,sign in enumerate((1,-1)):
        plate=disc('mount',alloy,(0,-.002,.026*sign),.021,.005,(pi/2,0,0),18,root)
        plate.scale.y=.81
        screw((.001,-.006,.031*sign),m=brass if k else tin,rot=(pi/2,0,0),r=.0056,parent=root)
    box('fulcrum',alloy,(0,-.008,.013),(.043,.013,.011),.0026,(.22,0,0),root)
    box('worn catch',tin,(0,-.015,.009),(.023,.011,.004),.0015,(-.41,0,0),root)
    box('backing',iron,(0,-.002,0),(.038,.004,.031),.0018,parent=root)
    for d in (-1,1):
        box('return',alloy,(d*.014,-.014,-.02),(.007,.026,.006),.0014,(-.75,0,0),root)
    # A loose fan of split cane, hung by a lark's head under the counter.
    wire('apron hook',brass,[(1.249,1.234,.799),(1.249,1.201,.786),(1.249,1.19,.791),(1.249,1.19,.802)],.0037)
    fan=group('cane ends',(1.249,1.199,.787))
    wire('long bight',jute,[(.007,.001,-.084),(.003,-.005,-.015),(.004,-.003,.005),(.001,0,.007),(-.005,.002,.002),(-.008,.003,-.059),(-.009,.004,-.081)],.0022,fan)
    strands=Batch()
    R=random.Random(1763)
    U=R.uniform
    for i in range(33):
        x=U(-.013,.013);y=U(-.009,.007)
        length=U(.176,.254)
        bend=U(-.035,.039)
        for j in range(9):
            t=j/8
            xx=x+t*t*bend+.007*sin(t*6+i)*t
            yy=y+.006*sin(t*5+i)*t
            width=.0023-.0013*t**6
            k=len(strands.v)
            z=-.059-t*length
            for d in (-1,1):
                a=i*.71+2.7*t
                strands.v.append((xx+width*d*cos(a),yy+width*d*sin(a),z+.0007*d))
            if j:strands.poly((k-2,k-1,k+1,k),i%4)
    strands.finish('bamboo ties',[cane[2],cane[3],jute,umber],fan)
    coil=Batch()
    coil.sweep([(.015*cos(t*.49),.012*sin(t*.49),-.074-.00029*t+.0014*sin(t*.46)) for t in range(58)],.00165,0,n=4)
    coil.finish('cord wrap',[flame],fan)
    for f in range(-4,132,4):
        fan.rotation_euler.y=-.17+.083*sin(.117*f)+.057*cos(f*.17)
        fan.rotation_euler.x=-.037+.035*sin(.174*f+.2)
        fan.keyframe_insert('rotation_euler',frame=f)
    fan.animation_data.action.name=P+'rustle'
    # Cross-checks, oxidised fastenings and old halos on the leg.
    grain=Batch()
    for j in range(67):
        x=U(1.12,1.179)
        z=U(.495,.88)
        length=U(.009,.068)
        w=U(.00032,.00139)
        line=[(x+.0016*sin(6*t+j)+.003*t,1.23285,z-t*length) for t in (0,.13,.36,.71,1)]
        grain.sweep(line,[w*.4,w,w*.72,w*.51,w*.046],j%3,3,cap=False,aspect=.14,reference=(0,1,0))
    for j in range(39):
        x=U(1.109,1.313);z=.908+(1.221-x)*.021+U(-.008,.009);w=U(.00031,.00128)
        grain.sweep([(x+.024*t,1.1963,z+.002*t+.001*sin(j+5*t)) for t in (0,.5,1)],[w*.12,w,w*.22],3+j%2,4,cap=False,aspect=.14,reference=(0,1,0))
    grain.finish('checked post',[weather,oak,cap,weather,earth])
    # Fallen syrup can with a crushed rim, on top of the taro.
    root=group('dented syrup can',(1.292,1.399,.561),(pi/2,.11,-.117))
    def rim(r,z,a,j):
        return r*(1-.28*exp(-((a-2.16)/.64)**2-((z-.034)/.03)**2)+.023*sin(3*a+z*33)),z
    turn('old syrup tin',[tin,green,skin],O,[(0,-.046),(.051,-.046),(.052,-.042,1),
         (.049,-.039,1),(.049,-.032,2),(.049,-.026,1),(.049,.032,2),(.049,.036),(.052,.042),(.052,.046),(.048,.046),(.046,.042),(.046,-.039),(0,-.039)],23,parent=root,warp=rim)
    disc('rusty bottom',earth,(0,0,-.039),.045,.002,n=18,parent=root)

def drawer_remnants():
    # Old order slips caught in the open front, slightly lifted in the cross draught.
    R=random.Random(SEED+404)
    U=R.uniform
    stock=mat('old receipts','C9B788',.83,0,129,.00021,wear='967851',var=.19)
    for i in range(SLIPS):
        s0=b.BENCH_POS[1]-.357+.019*i
        vs=[];fs=[];idx=[];sway=[]
        for j in range(19):
            t=j/18
            for k in range(9):
                u=k/8
                fold=.002*sin(u*7+i)+.00081*sin(u*17+1.3*t)
                if t<.34:
                    x=1.105-.028*t/.34
                    z=.805+.064*sin(.5*pi*t/.34)
                elif t<.66:
                    x=1.077-.037*(t-.34)/.32
                    z=.868+.003*cos(12*(t-.5))
                else:
                    q=(t-.66)/.34
                    x=1.04-.003*q
                    z=.867-q*(.042+.015*i)
                y=s0+u*.086+t*(.032*i-.031)
                v=Vector((x+fold-.002*i,y,z+.0021*sin(u*4+t*7)+.0018*i+.00086*cos(21*u+i)))
                vs.append(v)
                sway.append(v+Vector((-.0034,.008,.005*sin(6*u+1.7*i)))*max(0,(t-.6)/.4)**1.7)
                a=len(vs)-1
                if k*j:
                    fs.append((a-10,a-9,a,a-1))
                    idx.append(1 if j==16 and i!=1 else 0)
        ob=mesh('trapped chit',[stock if i else skin,wax],vs,fs,slots=idx)
        ob.modifiers.new('paper','SOLIDIFY').thickness=.00029
        animated(ob,'slip '+str(i),[sway],[(f,(.31+.34*sin(.38*f+i*.53)+.28*sin(.16*f),)) for f in range(-6,133,4)])
    # Exposed end joints, a dovetail repaired by driving a wedge from the side.
    for i in range(3):
        center=b.BENCH_POS[1]+.942*(i-1)
        x=X+.021-(DRAWER_GAP if i==1 else 0)
        for j in (-1,1):
            y=center+.465*j
            for n in range(3):
                base=.745+n*.043
                size=U(.018,.026)
                vs=s._cuboid((x,y,base),(.018,.002,size))
                for k in (1,2,5,6):
                    a,c,d=vs[k]
                    vs[k]=(a,c,d+(-.0033 if k<4 else .0033))
                ob=mesh('dovetail',cap if i!=2 else umber,vs,s._FACES,smooth=False)
                s._bevel(ob,.00043).modifiers[-1].segments=1
    # Overlapping staple repairs to the south apron
    for xx in (1.242,1.603):
        tilt=U(-.06,.06)
        box('leg cleat',iron,(xx,Y+.031,.791),(.133,.005,.044),.001,(0,tilt,0))
        for d in (-.045,0,.045):
            screw((xx+d,Y+.027,.791-d*tilt),m=brass if d else tin,rot=(pi/2,0,0))
    # The lower rail is set back from the end post by 3 mm.
    box('chipped shim',cap,(1.236,Y+.034,.791),(.109,.006,.039),.0012)
    box('chipped shim',cap,(1.603,Y+.034,.791),(.109,.006,.039),.0012)

def leaf_dew(shoots,modes,frames,sites):
    # Tiny convex beads ride the same vertex offsets as the blade underneath.
    R=random.Random(SEED+121)
    dew=mat('sprinkled water','CDD492',.073,coat=.34)
    p=dew.node_tree.nodes.get('Principled BSDF')
    p.inputs['Transmission Weight'].default_value=.81
    p.inputs['IOR'].default_value=1.333
    data=Batch()
    disp=[[],[],[]]
    for i in R.sample(sites,min(DEW,len(sites))):
        anchor=Vector(shoots.v[i])
        r=R.uniform(.00049,.00154)
        k=len(data.v)
        for z,fac in ((-.36,.71),(.15,1),(.68,.81),(.956,.37)):
            for u in range(7):
                a=tau*u/7
                p=anchor+Vector((1.18*r*fac*cos(a),r*fac*sin(a),z*r))
                data.v.append(p)
                for dest,src in zip(disp,modes):dest.append(p+src[i]-anchor)
                if z>0:
                    g=len(data.v)-1
                    t=g+1 if u<6 else g-6
                    data.poly((g-7,t-7,t,g))
        data.poly(tuple(range(k+21,k+28)))
    if data.v:
        ob=data.finish('pearls on onion',[dew])
        animated(ob,'dew',disp,frames)

def organize_shaders():
    # Separate procedural nodes into columns in the saved Shader Editor.
    for m in bpy.data.materials:
        if not m.name.startswith(P) or not m.use_nodes:continue
        nodes=m.node_tree.nodes
        links={}
        for link in m.node_tree.links:
            links.setdefault(link.to_node,[]).append(link.from_node)
        depth={}
        def walk(node,d):
            if depth.get(node,-1)>=d:return
            depth[node]=d
            for source in links.get(node,[]):walk(source,d+1)
        for node in nodes:
            if node.type=='OUTPUT_MATERIAL':walk(node,0)
        lanes={}
        for node,d in depth.items():
            lanes.setdefault(d,[]).append(node)
        for d,column in lanes.items():
            for j,node in enumerate(column):
                node.location=(370-354*d,(len(column)*.5-j)*473)
def dress(bench,lamp):
    palette()
    towel()
    scallions()
    tiles()
    electrics(lamp)
    joinery()
    papers()
    shelf_goods()
    sundries()
    basin()
    knives()
    twine()
    brush()
    chillies()
    spoon_and_funnel()
    garlic_tray()
    ginger()
    parings()
    wet_rag()
    bench_hardware(bench)
    storage()
    plank_finish(bench)
    checks_and_screws()
    old_join()
    splashes()
    citrus()
    anise_crock()
    shelf_repairs()
    wet_stone()
    drawer_remnants()
    end_post()
    organize_shaders()
