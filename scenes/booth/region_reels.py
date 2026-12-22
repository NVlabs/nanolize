"""House magazines. All machining dimensions below are millimetres in a
right-handed spindle frame, +X at the operator, +Y toward the screen.
Only the machine roots carry booth transforms. No playback code required.
"""
import bpy, base as b
import random, math
from math import pi, sin, cos, atan2, sqrt, hypot, acos, exp, tau
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
import numpy as np

SEED = 761932
SPOKES = 4
WIRE_PITCH = 9
ADVANCE_DIVS = 4
STOCK_PITCHES = 109
ROLLER_R = 12.07
DUST_COUNT = 460
RIM_N = 256
WORK_W, OBS_W = 1.0, 1.2
CASE = b.MAG_R*1000
LINING = b.MAG_ID*500
HUB = b.HUB_R*1000
FULL = b.FULL_R*1000
R = b.REEL_R*1000
STEP = b.PITCH*1000
FW = b.FILM_W*1000
NICK_COUNT = 25
WIND_COUNT = 81
M = {}
parts = {}
Z=(0,0,0)
def mm(p): return tuple(t*.001 for t in p)
def obj(pa,n,loc=Z,data=None,rot=Z):
    o=bpy.data.objects.new(pre+n,data)
    col.objects.link(o)
    o.parent=pa
    o.location=mm(loc)
    o.rotation_euler=rot
    return o

def geo(pa,n,pts,faces,m,loc=Z,rot=Z,bevel=0,smooth=False,indices=None,cache=None):
    me=parts.get(cache)
    if me is None:
        me=bpy.data.meshes.new(pre+n)
        me.from_pydata([mm(v) for v in pts],[],faces)
        for name in ([m] if isinstance(m,str) else m): me.materials.append(M[name])
        if indices is not None: me.polygons.foreach_set('material_index',indices)
        if smooth is True: me.shade_smooth()
        elif smooth is not False: me.polygons.foreach_set('use_smooth',smooth)
        me.update()
        if cache: parts[cache]=me
    o=obj(pa,n,loc,me,rot)
    if bevel:
        be=o.modifiers.new('soft edge','BEVEL')
        be.width=bevel*.001
        be.segments=2
        be.harden_normals=True
        be.use_clamp_overlap=False
    return o

def box(pa,n,loc,dims,m,bevel=.4,rot=Z):
    v=[(x*dims[0]*.5,y*dims[1]*.5,z*dims[2]*.5) for z in (-1,1) for y in (-1,1) for x in (-1,1)]
    f=[(0,2,3,1),(4,5,7,6),(0,1,5,4),(1,3,7,5),(3,2,6,7),(2,0,4,6)]
    return geo(pa,n,v,f,m,loc,rot,bevel,cache=('block',dims,m))

def lathe(pa,n,prof,mat,loc=Z,N=64,rot=Z,arc=None,mi=None):
    # (axial coordinate, radius) from back along outside toward front
    a0,a1=arc or (0,tau)
    count=N+int(bool(arc))
    v=[]; f=[]; s=[]; idx=[]
    for x,r in prof:
        for j in range(count):
            a=a0+(a1-a0)*j/N
            v.append((x,r*cos(a),r*sin(a)))
    for k,(x,r) in enumerate(prof):
        h=(k+1)%len(prof)
        is_round=abs(prof[h][0]-x)>.0001
        for j in range(N):
            l=(j+1)%count
            f.append((k*count+j,k*count+l,h*count+l,h*count+j))
            s.append(is_round)
            if mi: idx.append(mi[k])
    if arc:
        f+=[tuple(reversed(range(0,len(v),count))),tuple(range(count-1,len(v),count))]
        s+=[False]*2
        if mi: idx+=[0,0]
    key=(tuple(prof),tuple(mat),N,arc,tuple(mi or []))
    return geo(pa,n,v,f,mat,loc,rot,smooth=s,indices=idx or None,cache=key)

def drum(pa,n,p,r,d,m,bev=.45,N=32,rot=Z):
    v=[];f=[];s=[]
    e=min(bev,d*.4,r*.4)
    for x,rad in ([(-d*.5,r-e),(-d*.5+e,r),(d*.5-e,r),(d*.5,r-e)] if e else [(-d*.5,r),(d*.5,r)]):
        st=len(v)
        for j in range(N):
            a=tau*j/N
            v.append((x,rad*cos(a),rad*sin(a)))
            if st:
                h=st+(j+1)%N
                f.append((st+j-N,h-N,h,st+j))
                s.append(N>8)
    f+=[tuple(reversed(range(N))),tuple(range(st,st+N))]
    s.extend([False]*2)
    return geo(pa,n,v,f,m,p,rot,smooth=s,cache=('drum',r,d,m,e,N))

def wire(pa,n,paths,r,m,res=1,cyclic=False):
    cu=bpy.data.curves.new(pre+n,'CURVE')
    cu.dimensions='3D'
    cu.resolution_u=1
    cu.bevel_depth=r*.001
    cu.bevel_resolution=res
    cu.use_fill_caps=not cyclic
    cu.materials.append(M[m])
    for line in paths:
        sp=cu.splines.new('POLY')
        sp.points.add(len(line)-1)
        sp.points.foreach_set('co',[t for v in line for t in (*mm(v),1.)])
        sp.use_cyclic_u=cyclic
    return obj(pa,n,data=cu)

def sync(o):
    ad=o.animation_data.action
    ad.name=o.name+'_drive'
    for fc in ad.fcurves:
        for k in fc.keyframe_points: k.interpolation='LINEAR'
    b.story(o)

def spin(o,fn,step=4):
    for g in range(-4,730,step):
        o.rotation_euler.x=fn(g)
        o.keyframe_insert('rotation_euler',index=0,frame=g)
    sync(o)

def surface(name,c,metal,rough,grain=0,emit=0):
    m=M[name]=bpy.data.materials.new('REELS_'+name)
    m.use_nodes=True
    m.diffuse_color=(*c,1)
    nt=m.node_tree
    p=nt.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*c,1)
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    if emit:
        p.inputs['Emission Color'].default_value=(*c,1)
        p.inputs['Emission Strength'].default_value=emit
    if grain:
        N=nt.nodes.new; L=nt.links.new
        co=N('ShaderNodeTexCoord').outputs['Object']
        noise=N('ShaderNodeTexNoise')
        L(co,noise.inputs[0]); noise.inputs['Scale'].default_value=49
        noise.inputs['Detail'].default_value=5
        ramp=N('ShaderNodeValToRGB')
        L(noise.outputs[0],ramp.inputs[0])
        for e,k,d in zip(ramp.color_ramp.elements,(.695,1.19),(.25,.71)):
            e.position=d
            e.color=(*(v*k for v in c),1)
        if name=='eggshell':
            for e,k in zip(ramp.color_ramp.elements,(.916,1.065)):
                e.color=(*(v*k for v in c),1)
        L(ramp.outputs[0],p.inputs['Base Color'])
        r=N('ShaderNodeMapRange')
        L(noise.outputs[0],r.inputs[0])
        r.inputs[3].default_value=rough+.25
        r.inputs[4].default_value=max(.05,rough-.25)
        L(r.outputs[0],p.inputs['Roughness'])
        fine=N('ShaderNodeTexNoise')
        L(co,fine.inputs[0]); fine.inputs['Scale'].default_value=1000
        fine.inputs['Detail'].default_value=2
        bump=N('ShaderNodeBump')
        L(fine.outputs[0],bump.inputs['Height'])
        bump.inputs['Strength'].default_value=.46
        bump.inputs['Distance'].default_value=grain*.001
        L(bump.outputs[0],p.inputs['Normal'])
    return p

def striations(mat,roll=False):
    """Local radius, avoiding X so the grooving follows the cut edge.
    Noise in the original winding becomes travelling specular streaks.
    """
    m=M[mat]
    nt=m.node_tree; N=nt.nodes.new; L=nt.links.new
    p=nt.nodes.get('Principled BSDF')
    co=N('ShaderNodeTexCoord').outputs['Object']
    def mul(a,f):
        n=N('ShaderNodeMath'); n.operation='MULTIPLY';L(a,n.inputs[0]);n.inputs[1].default_value=f
        return n.outputs[0]
    def add(a,u):
        n=N('ShaderNodeMath');n.operation='ADD';L(a,n.inputs[0])
        if isinstance(u,float): n.inputs[1].default_value=u
        else: L(u,n.inputs[1])
        return n.outputs[0]
    def noise(r,s):
        n=N('ShaderNodeTexNoise'); n.noise_dimensions='1D'
        n.inputs['Scale'].default_value=s
        n.inputs['Detail'].default_value=1.7
        L(r,n.inputs['W'])
        return n.outputs[0]
    v=N('ShaderNodeVectorMath'); v.operation='MULTIPLY'
    L(co,v.inputs[0]); v.inputs[1].default_value=(0,1,1)
    r=N('ShaderNodeVectorMath');r.operation='LENGTH';L(v.outputs[0],r.inputs[0])
    wob=N('ShaderNodeTexNoise'); L(co,wob.inputs[0]); wob.inputs['Detail'].default_value=2;wob.inputs['Scale'].default_value=27
    rad=add(r.outputs[1],mul(wob.outputs[0],.0011 if roll else .00015))
    fine=noise(rad,2150 if roll else 3500)
    broad=noise(rad,389 if roll else 880)
    combined=add(mul(fine,.62),mul(broad,.38))
    ramp=N('ShaderNodeValToRGB');L(combined,ramp.inputs[0])
    for t,u,c in zip(ramp.color_ramp.elements,(.27,.76),((.005,.004,.003),(.043,.025,.018)) if roll else ((.128,.132,.122),(.318,.347,.361))):
        t.position=u;t.color=(*c,1)
    if roll:
        L(ramp.outputs[0],p.inputs['Base Color'])
        L(add(add(mul(wob.outputs[0],.30),mul(broad,-.327)),.356),p.inputs['Roughness'])
    else:
        blend=N('ShaderNodeMixRGB')
        blend.inputs[0].default_value=.334
        L(p.inputs['Base Color'].links[0].from_socket,blend.inputs[1]);L(ramp.outputs[0],blend.inputs[2])
        L(blend.outputs[0],p.inputs['Base Color'])
    bump=N('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.57 if roll else .38
    bump.inputs['Distance'].default_value=.00048 if roll else .000083
    L(combined,bump.inputs['Height'])
    if p.inputs['Normal'].links: L(p.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
    L(bump.outputs[0],p.inputs['Normal'])

def edge_winds(roll,r):
    """Occasional proud wraps catch the key on their shoulder."""
    vs=[];fs=[];idx=[]
    for j in range(WIND_COUNT):
        start=rng.uniform(0,tau)
        length=rng.uniform(.49,2.72)
        pos=rng.uniform(HUB+3.,r-1.2)
        n=int(length*37)
        w=rng.uniform(.06,.245)
        h=rng.uniform(.035,.19)
        for k in range(n+1):
            a=start+length*k/n
            c,s=cos(a),sin(a)
            u=pos+.21*sin(4*a+j*2.18)+.06*cos(7*a)
            z=h*max(0,sin(k*pi/n))**.5
            base=len(vs)
            for dx,dr in ((-.02,-w),(z,0),(-.02,w*.87)):
                vs.append((FW/2+dx,(u+dr)*c,(u+dr)*s))
            if k:
                fs.extend([(base-3,base-2,base+1,base),(base-2,base-1,base+2,base+1)])
                idx.extend([int(bool(j%7)),1])
    geo(roll,'raised_wraps',vs,fs,['sound','burr'],indices=idx,smooth=True)

def lamp_hardware(pa,low,pos,target):
    # A bent tube fixed to the back carries a frosted pea bulb.
    # Adapter and shade sit behind the small source. The source itself
    # lights the reel from the open mouth of this fitting.
    direction=(Vector(target)-Vector(pos)).normalized()
    axis=direction.to_track_quat('X','Z')
    p=obj(pa,'light_hood',pos,rot=axis.to_euler())
    r=24 if low else 18
    lathe(p,'shade',[(-35,10),(-31,13),(-11,r-2),(-6,r),(-3,r),(-3,r-1.6),(-10,r-3.4),(-30,11),(-34,8)],['enamel','cream','nickel'],N=56,mi=[0,0,0,0,2,1,1,1,0])
    drum(p,'bulb',(-10,0,0),r-5,9,'EMIT_wick',4,48)
    drum(p,'socket',(-37,0,0),10.5,16,'black')
    drum(p,'ferrule',(-42,0,0),11,5,'gold')
    end=Vector(pos)-direction*46
    # Anchor on the near face of the neck, clear of the open door.
    if low:
        pts=[(28,-130,163),(42,-134,166),(57,-139,171),(70,-144,177)]
        box(pa,'mount',(25,-131.6,167.95),(19,29,13.4),'strap',2,(.667,0,0))
    else:
        pts=[(23,-85,188),(32,-85,188),(47,-85,191)]
        box(pa,'mount',(21,-85,188),(13,17,18),'strap',2)
    # Socket preserving a tangent along the connection.
    v0=Vector(pts[-1]);v1=v0+Vector((48,0,0));v2=end-direction*22
    for j in range(1,13):
        u=j/12
        pts.append(tuple((1-u)**3*v0+3*u*(1-u)**2*v1+3*u*u*(1-u)*v2+u**3*end))
    wire(pa,'elbow',[pts],4.2,'strap',2)
    wire(pa,'cord',[[tuple(Vector(v)+Vector((.6,3.85,-1.3))) for v in pts]],1.58,'black',1)

def palette():
    surface('enamel',(.032,.045,.044),.32,.34,.19)
    surface('strap',(.087,.098,.083),.55,.32,.12)
    surface('cream',(.53,.444,.316),.14,.33,.135)
    surface('eggshell',(.159,.163,.147),.16,.448,.108)
    surface('rim_wash',(.099,.089,.067),.17,.43,.133)
    surface('felt',(.028,.018,.013),.07,.76,.26)
    surface('replacement',(.045,.053,.056),.39,.34,.107)
    surface('pewter',(.21,.227,.241),.826,.358,.121)
    surface('rim',(.487,.502,.493),.85,.288,.056)
    surface('zinc',(.19,.213,.207),.72,.36,.097)
    surface('nickel',(.53,.505,.447),.88,.23,.04)
    surface('gold',(.411,.227,.073),.77,.268,.122)
    surface('black',(.017,.012,.01),.09,.53)
    surface('scale',(.035,.032,.026),.42,.47)
    surface('grease',(.034,.021,.009),.18,.249,.087)
    surface('splice_edge',(.141,.093,.054),.22,.37,.026)
    surface('tarnish',(.117,.101,.068),.53,.51,.1)
    surface('dust',(.07,.045,.027),.17,.67)
    stock=surface('roll',(.023,.017,.015),.16,.30)
    stock.inputs['Specular IOR Level'].default_value=.216
    surface('burr',(.055,.033,.022),.19,.255)
    striations('roll',True)
    striations('pewter')
    surface('parked_print',(.104,.069,.041),.17,.29)
    surface('print',(.08,.036,.022),.17,.23)
    surface('leader',(.85,.826,.69),.03,.265,.095)
    surface('edge',(.813,.689,.428),.09,.24)
    surface('sound',(.296,.203,.092),.33,.26)
    surface('edge_stain',(.204,.302,.223),.13,.25,.063)
    surface('splice',(.542,.374,.17),.14,.32,.092)
    surface('old_tape',(.303,.198,.099),.1,.59,.185)
    surface('label',(.67,.53,.31),.0,.64,.15)
    p=surface('glass',(.024,.04,.032),.25,.135)
    nt=M['glass'].node_tree
    transparent=nt.nodes.new('ShaderNodeBsdfTransparent')
    transparent.inputs[0].default_value=(.81,.89,.86,1.)
    mix=nt.nodes.new('ShaderNodeMixShader')
    mix.inputs[0].default_value=.58
    nt.links.new(p.outputs[0],mix.inputs[1])
    nt.links.new(transparent.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])
    surface('EMIT_wick',(1,.48,.19),0,.31,0,5)

def circle(y,z,r,N):
    return [(y+cos(j*tau/N)*r,z+sin(j*tau/N)*r) for j in range(N)]

def roundrect(cy,cz,w,h,r,N=5):
    v=[]
    for j in range(4):
        y=cy+(w/2-r)*(1 if j in (0,3) else -1)
        z=cz+(h/2-r)*(1 if j<2 else -1)
        v.extend((y+r*cos((j+k/N)*pi/2),z+r*sin((j+k/N)*pi/2)) for k in range(N+1))
    return v

def punched(pa,n,loops,x0,x1,m,bevel,cache):
    # First contour CCW, voids reversed. Fillets cut in the mesh so the
    # faces stay dead flat even where two bores pass close together.
    if cache in parts: return obj(pa,n,data=parts[cache])
    edges=[loops[0]]+[p[::-1] for p in loops[1:]]
    f=[]; s=[]; idx=[]; v=[]; pts=[]
    for loop in edges:
        base=len(v)
        path=[Vector(q) for q in loop]
        pts.append([])
        for j,p in enumerate(path):
            u=(p-path[j-1]).normalized()
            w=(path[(j+1)%len(path)]-p).normalized()
            offset=Vector((-u.y-w.y,u.x+w.x))/(1+u.dot(w))
            pts[-1].append(p+offset*bevel)
            for x,d in ((x0,1),(x0+bevel*.32,.31),(x0+bevel,0),(x1-bevel,0),(x1-bevel*.32,.31),(x1,1)):
                v.append((x,*(p+offset*(bevel*d))))
            for k in range(5):
                a=base+6*j+k
                b1=base+6*((j+1)%len(path))+k
                f.append((a,b1,b1+1,a+1)); s.append(True)
                idx.append(1 if k in (0,4) else 0)
    tris=tessellate_polygon(pts)
    for a,c,d in tris:
        a*=6;c*=6;d*=6
        if (v[c][1]-v[a][1])*(v[d][2]-v[a][2])<(v[c][2]-v[a][2])*(v[d][1]-v[a][1]): c,d=d,c
        f.extend([(a,d,c),(a+5,c+5,d+5)])
        idx.extend([0,0]); s.extend([False,False])
    return geo(pa,n,v,f,m,smooth=s,indices=idx,cache=cache)

def wheel(pa,near):
    key=('flange',near)
    if key in parts: return obj(pa,'cast_flange',data=parts[key])
    loops=[circle(0,0,R,RIM_N if near else 128),circle(0,0,20,56)]
    for j in range(SPOKES):
        a=tau*j/SPOKES
        def rot(v):return [(y*cos(a)-z*sin(a),y*sin(a)+z*cos(a)) for y,z in v]
        loops.append(rot(circle(86.5,86.5,57.8,132 if near else 56)))
        loops.append(rot(circle(31,31,12.9,32)))
        slot=[(167+8*cos(k*pi/16),8*sin(k*pi/16)) for k in range(-8,9)]
        slot.extend([(77+14*cos(k*pi/20),14*sin(k*pi/20)) for k in range(10,31)])
        loops.append(rot(slot))
        # Relief between the diagonal ring and the long measuring spoke
        p=[(111,25.8),(113,24.5),(171,18),(175,18.8),(177.3,21.4),(177.95,24.5)]
        p+=[(sqrt(179.65**2-z*z),z) for z in range(28,76,4)]
        p+=[(162,75),(159,77),(156,77),(153,74),(151,70)]
        p+=[(86.5+sqrt(66.6**2-(z-86.5)**2),z) for z in range(66,26,-3)]
        p+=[(113,27.6)]
        if near:
            # A worn casting radius on the roots of the small reliefs.
            for _ in range(2):
                sm=[]
                for (y,z),(u,v) in zip(p,p[1:]+p[:1]):
                    f=min(.23,1.47/hypot(y-u,z-v))
                    sm.extend([(y+f*(u-y),z+f*(v-z)),(u+f*(y-u),v+f*(z-v))])
                p=sm
        loops.extend([rot(p),rot([(z,y) for y,z in p[::-1]])])
    return punched(pa,'cast_flange',loops,18.08,23.8,['pewter','rim'],.93,key)

# Narrow, rounded punch dies, in local reading coordinates. The two sides
# of the long tapered hole are stamped in alternating hundreds of feet.
DIES={'N':'00076067','º':'2535464757463534','0':'175766615010010617',
      '1':'153730 1050',
      '2':'051747565442100060',
      '3':'0617576654345362511001',
      '4':'50570262',
      '5':'57070434455251401001',
      '6':'56472716040110405152432303',
      '7':'07672320',
      '8':'132343545647170614130110405143',
      '9':'1040525647270614234354',
      'M':'0007346760','F':'000767 0444','T':'0767 3730',' ':'','•':'3334'}
def die_text(lines,x,y,z,s,size,angle=0):
    c,d=cos(angle),sin(angle)
    for l,char in enumerate(s):
        pieces=DIES.get(char,'')
        for part in pieces.split():
            line=[]
            for j in range(0,len(part),2):
                a=(float(part[j])*.70+(l-len(s)*.5)*6.21+1)*size/7
                u=(float(part[j+1])-3.5)*size/7
                line.append((x,y+a*c-u*d,z+a*d+u*c))
            lines.append(line)

def inscribe(pa,name,paths,width,mat,depth=.065):
    # Dark stroke with one broken light-catching shoulder. These are
    # *very* shallow, the bevel picks up the lamp at glancing angles.
    v=[];f=[];idx=[]
    for path in paths:
        for p,q in zip(path,path[1:]):
            x,y,z=p; _,h,k=q
            a=atan2(k-z,h-y)
            c,d=cos(a)*width*.5,sin(a)*width*.5
            j=len(v)
            v.extend([(x,y-d-.24*c,z+c-.24*d),(x,h-d+.24*c,k+c+.24*d),
                      (x,h+d+.24*c,k-c+.24*d),(x,y+d-.24*c,z-c-.24*d),
                      (x+depth,y+1.47*d,z-1.47*c),(x+depth,h+1.47*d,k-1.47*c)])
            f.extend([(j,j+3,j+2,j+1),(j+3,j+4,j+5,j+2)])
            idx.extend([0,1])
    geo(pa,name,v,f,[mat,'rim'],indices=idx)

def markings(pa,low):
    lines=[]
    for i in range(1,21):
        r=sqrt(HUB**2+(R**2-HUB**2)*i/20.)
        # The last line sits at the turn of the rim.
        r=63+(r-63)*.956
        w=14-(r-77)/15
        side=1 if i%2 else -1
        z=side*(w+5.22)
        lines.append([(23.835,r,z-3.62),(23.835,r,z+3.62)])
        die_text(lines,23.841,r+1.72,z,str(i*100),2.30,-pi/2)
    inscribe(pa,'footage',lines,.261,'scale' if low else 'zinc')
    lines=[]
    text='35 MM   •   2000 FT'
    for j,c in enumerate(text):
        a=pi/2+(.5*(len(text)-1)-j)*.119
        die_text(lines,23.849,27.42*cos(a),27.42*sin(a),c,2.84,a-pi/2)
    inscribe(pa,'type_size',lines,.465,'scale',.112)

def inked_number(a,ink,mult,low):
    # Flat marker dye. Make each line taper where the nib is lifted.
    brush=random.Random(713)
    v=[];f=[];ids=[]
    for j,line in enumerate(ink):
        path=[]
        for i in range(len(line)-1):
            p0=Vector(line[max(0,i-1)])
            p1=Vector(line[i]);p2=Vector(line[i+1]);p3=Vector(line[min(i+2,len(line)-1)])
            for k in range(4):
                t=k/4.
                path.append(.5*(p1*2+(p2-p0)*t+(2*p0-5*p1+4*p2-p3)*t*t+(p3-p0+3*p1-3*p2)*t**3))
        path.append(Vector(line[-1]))
        for i,u in enumerate(path):
            tangent=(path[min(i+1,len(path)-1)]-path[max(0,i-1)]).normalized()
            r=(.55+.41*abs(tangent.y))*(1.04 if j else 1)
            r*=min(1,.07+.45*min(i,len(path)-i-1))
            r*=brush.uniform(.87,1.09)
            off=Vector((-tangent.y,tangent.x))*r
            k=len(v)
            for s in (-1.,-.63,.47,1.):
                y,z=(u+s*off)*mult
                v.append((.274+i*.0003,y,z))
            if i:
                for m in range(3):
                    f.append((k-4+m,k-3+m,k+1+m,k+m))
                    ids.append(int(brush.uniform(0,1)<(.04 if m==1 else .33)))
    geo(a,'china_marker',v,f,['black','dust'],indices=ids)
    specks=([],[],[])
    for j in range(32):
        y=rng.uniform(-17,13)
        z=rng.uniform(-7.5,7.5)
        flakes(specks,.268,y,z,rng.uniform(.066,.53),rng.uniform(.07,.23),rng.uniform(0,tau),j%2)
    geo(a,'tape_flecks',specks[0],specks[1],['tarnish','label'],indices=specks[2])

def hardware_detail(pa,q,t,h,baseh,a,sign):
    """Fork retainer, shoulder chips and grease around the fire rollers."""
    # Pair of thrust faces visible behind the screw head.
    lathe(q,'retainer',[(25.4,7.2),(26,7.3),(27.1,7.2),(27.4,6.8),(27.4,4.2),(25.4,4.2)],'tarnish',N=28)
    lathe(q,'oil_ring',[(29.37,5.31),(29.78,5.31),(29.9,4.9),(29.76,4.42),(29.36,4.45)],'nickel',N=36)
    drum(q,'cutout',(29.66,0,0),4.16,.19,'black',.05,32)
    # Axle sits in the fork instead of floating past the edge.
    lathe(pa,'socket_boss',[(20.2,10.44),(25.9,10.44),(27,9.41),(27,7.43),(20.2,7.5)],'strap',(0,t+sign*12.3,a*baseh),N=36)
    # Scarred split web and captive spring on the fixed side
    if sign<0:
        p=obj(pa,'release',(29,t-30,a*baseh))
        box(p,'leaf',(0,-3,7*a),(1.7,5.7,22),'zinc',.53,(.21*a,0,0))
        screw(p,(1,-4,14*a),2.4,'nickel')
        wire(p,'wire_lock',[[(-1,-2,-4*a),(-2,-3,-8*a),(-1,4,-11*a),(2,13,-11*a),(2,15,-10*a),(1,18,-9.3*a)]],.65,'nickel',1)
    bits=([],[],[])
    for j in range(41):
        y=t+sign*(29+rng.choice([-.88,.97,-.59]))
        z=h-a*rng.uniform(2.4,abs(h)-baseh)
        flakes(bits,29.044,y,z,rng.uniform(.082,.27),rng.uniform(.10,.72),0,j%3)
    geo(pa,'flame_trap_wear',bits[0],bits[1],['zinc','dust','rim'],indices=bits[2])

def iron_fit(pa,t,h,a):
    # Saddle bolts on the exposed plate behind the film.
    for sign in (-1,1):
        y=t+31.8*sign
        z=h-54*a
        drum(pa,'lock_washer',(-24.68,y,z),6.1,1,'tarnish',.24,24)
        drum(pa,'stud_head',(-23,y,z),4.52,3.5,'zinc',.38,6)
        drum(pa,'tap_centre',(-21.16,y,z),1.68,.27,'strap',.11,16)
    box(pa,'foot_gasket',(-61,t,h-10.5*a),(76.1,102,1.6),'black',.4)
    box(pa,'shoe_flute',(-25,t-36,h-39*a),(5,4.6,54),'enamel',1.67)
    bits=([],[],[])
    for j in range(69):
        y=t-36.1+rng.uniform(-.6,.97)
        z=h-a*rng.uniform(16,61)
        flakes(bits,-22.43,y,z,rng.uniform(.09,.51),rng.uniform(.12,1.11),0,j%3)
    geo(pa,'bracket_polish',bits[0],bits[1],['strap','zinc','scale'],indices=bits[2])

def identity(pa,low,i):
    # Tape crosses both rails of the slot. One torn, foxed tail label.
    side=-1 if low else 1
    angle=pi/2*side+(.041 if i else -.027)
    r=110 if low else 101
    a=obj(pa,'number_tape',(23.83,0,r*side),rot=(angle-pi/2,0,0))
    w,h=(42,18) if low else (44,25)
    mat='old_tape' if low else 'label'
    v=[];f=[]
    for j in range(17):
        z=h*(j/16-.5)
        x0=-w/2+rng.uniform(-.36,.65)-.032*z
        x1=w/2+rng.uniform(-1.45,.6)+.08*z
        if low and 9<j<15:x1-=rng.uniform(2.1,5.5)
        k=len(v)
        for y in (x0,x0+2,-11.,9.,x1-2,x1):
            curl=max(0,abs(y)-w/2+2)**2
            snag=max(0.,min(1.,(-y-w/2+6.3+.35*z)/7.4))
            x=.18+(.128 if low else .08)*curl+.06*cos(z*.73+y*.48)
            x+=snag**2*(3.2 if low else 1.3)
            v.append((x,y,z+rng.uniform(-.08,.08)))
        if j:
            f.extend([(l-6,l-5,l+1,l) for l in range(k,k+5)])
    tape=geo(a,'torn_r6' if not i else 'fresh_r1',v,f,mat,smooth=True)
    so=tape.modifiers.new('paper','SOLIDIFY');so.thickness=.00019
    if low and not i:
        tape.shape_key_add(name='Gummed')
        tape.data.shape_keys.name=tape.name+'_paper'
        flap=tape.shape_key_add(name='Frayed edge')
        for pt in flap.data:
            amt=max(0.,pt.co.x-.00038)
            pt.co.x+=amt*.67
            pt.co.y+=amt*.17
        flap.slider_min=-1
        for g in range(-2,723):
            v=b.takeup_turns(g)
            flap.value=.19*sin(g*1.203)+.102*sin(.641*g+.8)+.3*sin(v*tau-.3)
            flap.keyframe_insert('value',frame=g)
        sync(tape.data.shape_keys)
    if not i:
        ink=[[ (5.1,6.6),(3.3,7.4),(.1,6.2),(-3.5,3.1),(-5.2,-.4),(-5.5,-4.1),(-4.1,-6.3),(-1.2,-7.1),(1.5,-6.1),(3.8,-3.6),(3.2,-1.6),(1.6,-.8),(-.7,-.7),(-4.2,-2.4),(-5.6,-3.8)]]
        ink.append([(-8.3,-8.98),(-2.6,-8.90),(4.7,-8.49),(8.4,-8.55)])
    else:
        ink=[[(-3,4.4),(2,7),(1.4,3),(-1,-6.3)],[(-5,-6),(4,-6)]]
    mult=.83 if low else 1.
    inked_number(a,ink,mult,low)
    if not i:
        for j in range(3):
            y=9+j*1.37
            wire(a,'pen_test',[[(.255,y-.8,-6),(.255,y,-5.6),(.255,y+.6,-4.2)]],.179,'dust',0)

def bore_grime(pa,low):
    # A loaded reel rests on two fingers in one hole. The other openings
    # keep a line of ingrained dust where sand casting meets the turned lip.
    prev=rng.getstate()
    rng.seed(4113+low)
    batch=([],[],[])
    for j in range(4):
        turn=j*pi*.5
        y=86.5*(cos(turn)-sin(turn))
        z=86.5*(sin(turn)+cos(turn))
        for i in range(5):
            pole=rng.uniform(0,tau)
            for k in range(rng.randrange(9,28)):
                a=pole+rng.gauss(0,.082)
                r=58.96+rng.expovariate(1.55)
                loud=0 if j==(2 if low else 3) else rng.choice([1,1,2,3])
                flakes(batch,23.839+rng.uniform(.002,.026),y+r*cos(a),z+r*sin(a),
                       rng.uniform(.17,1.24),rng.uniform(.10,.46),a+1.52,loud)
        # A few uneven streaks left by a rag drawn around the lip.
        for k in range(7):
            a=rng.uniform(-pi,pi)
            r=rng.uniform(58.93,60.97)
            da=rng.uniform(.16,.68)
            path=[]
            for l in range(19):
                t=a+l*da/18
                d=r+sin(l*.23+k)*.085+rng.uniform(-.026,.026)
                path.append((23.847+k*.001,y+d*cos(t),z+d*sin(t)))
            scar(batch,path,rng.uniform(.094,.275),k%4)
    geo(pa,'fillet_rubs',batch[0],batch[1],['rim','tarnish','rim_wash','scale'],indices=batch[2])
    rng.setstate(prev)

def spindle_wear(pa,low):
    """Oil reservoir and plunger seat inside the cast bore. Axial seating
    marks stop at the bushing. The stamped batch number follows the die."""
    lathe(pa,'oiled_socket',[(20.8,19.95),(21.8,19.95),(22.15,19.31),
          (22.15,18.92),(21.73,18.5),(21.65,13.67),(22.17,13.14),
          (22.17,11),(20.8,11)],['grease','zinc','nickel','strap'],
          N=86,mi=[0,1,2,1,3,0,0,0,0])
    lathe(pa,'collet',[(25.57,11),(26,11.6),(26.46,11.6),(26.63,11.4),
          (26.63,10.89),(25.57,10.89)],'tarnish',N=62)
    lathe(pa,'pressure_seal',[(26.69,11.1),(27.02,11.2),(27.51,10.7),(27.51,9.6),
          (26.69,9.6)],'grease',N=62)
    lathe(pa,'lock_washer',[(30,8.97),(30.28,9.04),(30.48,8.88),(30.48,7),
          (30,7)],'rim',arc=(.12,tau+.04),N=48)
    for j in range(4):
        a=j*pi*.5
        offset=(0,40*cos(a),40*sin(a))
        lathe(pa,'rivet_seat',[(23.7,4.33),(23.91,4.25),(24.1,3.78),
              (24.12,3.09),(23.7,3.04)],['scale','zinc','grease'],
              offset,N=24,mi=[0,1,2,0,0])
        if j in (0,3):
            lathe(pa,'punch_burr',[(24.57,1.18),(24.78,.94),(24.79,.76),
                  (24.5,.7)],'nickel',offset,N=16)
    lines=[]
    text='Nº  7 1 6 3' if low else 'Nº  1 4 6 0'
    for j,c in enumerate(text):
        a=-pi/2+(.5*(len(text)-1)-j)*.102
        die_text(lines,23.869,27.26*cos(a),27.26*sin(a),c,2.76,a-pi/2)
    inscribe(pa,'casting_no',lines,.40,'scale',.099)
    old=rng.getstate()
    rng.seed(773+low*7)
    trace=([],[],[])
    for i in range(54):
        # Circular tool slips around the bore, mostly on the raised metal.
        r=rng.uniform(21.7,23.65) if i<20 else rng.uniform(25.05,29.15)
        a=rng.uniform(-pi,pi)
        da=rng.uniform(.042,.67)
        points=[]
        for j in range(11):
            t=a+da*j/10
            d=r+.07*cos(j*.33)+rng.uniform(-.04,.04)
            points.append((24.04 if r<24 else 23.836,d*cos(t),d*sin(t)))
        scar(trace,points,rng.uniform(.115,.32),rng.choice([0,1,1,2,3]))
    for j in range(4):
        a=j*pi*.5
        for k in range(34):
            phi=rng.gauss(a+.15,.74)
            r=4.13+rng.expovariate(.68)
            flakes(trace,23.862,40*cos(a)+r*cos(phi),40*sin(a)+r*sin(phi),
                  rng.uniform(.09,.86),rng.uniform(.06,.38),phi+1.3,k%4)
    geo(pa,'dry_lube',trace[0],trace[1],['rim','scale','tarnish','grease'],indices=trace[2])
    rng.setstate(old)

def film_edges(roll,r):
    """A handful of raised courses. The edge steps are lower than the
    running clearance. Pair of lighter bands where splice tape was wound."""
    g=random.Random(4193)
    v=[];f=[];idx=[]
    for j in range(13):
        start=g.uniform(0,tau)
        length=g.uniform(1.47,4.33)
        pos=g.uniform(HUB+8.,r-2.)
        n=int(42*length)
        h=g.uniform(.24,.375)
        w=g.uniform(.12,.24)
        if j<2:
            pos=(120,157)[j]
            w=.33
        for k in range(n+1):
            a=start+length*k/n
            c,s=cos(a),sin(a)
            u=pos+.24*sin(2*a+j*2.18)+.075*cos(8*a+.25*j)
            p=h*max(0,sin(k*pi/n))**.38*(.82+.17*sin(7*a))
            old=len(v)
            for dx,dr in ((-.07,-w*1.34),(p*.88,-w*.53),(p,w*.53),(-.04,w*1.36)):
                v.append((FW/2+dx,(u+dr)*c,(u+dr)*s))
            if k:
                for l in range(3):
                    f.append((old+l-4,old+l-3,old+l+1,old+l))
                    idx.append(2 if j<2 and l==1 else int(l!=1))
    geo(roll,'uneven_packing',v,f,['roll','burr','splice_edge'],indices=idx,smooth=True)

def spindle(pa,low,i):
    # Cast webs connect the cheeks. The four ports go through the core.
    bores=[circle(0,0,HUB,100),circle(0,0,8,24)]
    for j in range(4):
        a=pi/4+j*pi/2
        y,z=43.84*cos(a),43.84*sin(a)
        bores.append(circle(y,z,12.88,32))
        drum(pa,'rivet',(24,40*cos(j*pi/2),40*sin(j*pi/2)),3.6,1.3,'nickel' if j==2 else 'rim',.63,24)
        if not i:
            lathe(pa,'port_lip',[(23,14.9),(24,14.9),(24.58,14.5),(24.7,13.6),(24.12,12.9),(23,12.9)],'pewter',(0,y,z),N=48)
            if j%3==0:
                drum(pa,'punch_dot',(24.68,40*cos(j*pi/2),40*sin(j*pi/2)),.85,.13,'scale',.01,12)
    punched(pa,'core',bores,-18.75,18.16,['zinc','rim'],.71,'core')
    lathe(pa,'boss',[(17,25),(23,25),(24,24),(24,21),(21,20),(21,11),(27,11),(28,10),(28,6),(17,6)],'pewter',N=72)
    drum(pa,'pin',(9,0,0),6,53,'nickel')
    drum(pa,'collar',(28.7,0,0),9.86,2.7,'nickel',.31,40)
    drum(pa,'flats',(31.85,0,0),8,4.6,'gold' if low else 'zinc',.5,6)
    drum(pa,'crosspin',(34.5,0,0),1.52,12.4,'zinc',.27,16,(0,pi/2,0))
    # A replacement loop made from bent brass rod only on the hot take-up.
    tip=[(35.4,-5.,.2),(36.3,2.5,.7),(36.3,24.2,1.1),(36.7,27.4,1.5)]
    for j in range(37):
        a=-pi/2+j*tau/37
        tip.append((41.3+5.3*sin(a),28.6+6.1*cos(a),6.2+4.45*sin(a)))
    wire(pa,'keeper',[tip],1.88,'gold' if low and not i else 'nickel',2)
    if not i:
        bore_grime(pa,low)
        spindle_wear(pa,low)
        markings(pa,low)
        rim_damage(pa,low)
    identity(pa,low,i)

def pack(pa,low,i):
    r=(FULL if low!=i else HUB+1.45) if i else b.pack_radius(1,not low)*1000
    roll=lathe(pa,'wind',[(-FW/2,r-.09),(-FW/2+.16,r),(FW/2-.19,r),(FW/2,r-.14),(FW/2,HUB-.25),(-FW/2,HUB-.25)],'roll',N=320 if low and not i else 128)
    if not i:
        for g in sorted(set(range(0,532,8))|{450,529}):
            d=(b.pack_radius(g,not low)*1000-(.17 if not low and g>=450 else 0))/r
            roll.scale=(1,d,d)
            roll.keyframe_insert('scale',frame=g)
        sync(roll)
    if low and not i:
        edge_winds(roll,r)
        film_edges(roll,r)
    return roll

def shell(pa,low,i):
    N=RIM_N if not i else 128
    drum(pa,'pressed_back',(-42,0,0),209,12,'enamel',2.4,N)
    drum(pa,'lining',(-36,0,0),204,4,'cream',1.1,N)
    drum(pa,'bearing',(-30,0,0),58,12,'strap',1,64)
    a0,a1=(.747,1.089) if low else (4.44,4.80)
    lathe(pa,'steel_skirt',[(-44,208),(-42,CASE),(-35,CASE),(-32,209),(22,209),(24,211),(28,211),(29,210),(29,207),(25,LINING),(-30,LINING),(-34,199),(-42,199)],['enamel','cream','zinc'],N=N,arc=(a1,a0+tau),mi=[0,0,0,0,0,0,0,2,0,1,1,1,0])
    if low:
        # A darkened rubbing strip in front of the cream drum gives the
        # whipping white end a different value from its background.
        lathe(pa,'rub_strip',[(-30,203.28),(25,203.28),(24,203.08),(-30,203.08)],'black',N=N,arc=(a1,a0+tau))
    # continuous back and open-front flange outside the transport
    lathe(pa,'seam',[(26.5,211),(29.3,211),(30,210),(30,208),(28,207),(26.5,207)],'strap',N=N)
    lathe(pa,'bridge',[(-41,209),(-25,209),(-25,203),(-41,203)],'enamel',arc=(a0,a1),N=12)
    lathe(pa,'bridge',[(22,209),(28,209),(28,207),(22,203)],'enamel',arc=(a0,a1),N=12)

def scar(batch,pts,width,idx):
    """A chisel or scratch-shaped patch, not a round wire. Work in the
    face plane so even deep scuffs are a fraction of a millimetre proud.
    """
    v,f,ids=batch
    for j,(x,y,z) in enumerate(pts):
        u,h=pts[min(j+1,len(pts)-1)][1:]
        a,c=pts[max(j-1,0)][1:]
        angle=atan2(h-c,u-a)
        r=width*(.12+.88*max(0.,sin(pi*j/(len(pts)-1)))**.33)*rng.uniform(.56,1.31)*.5
        k=len(v)
        v.extend([(x,y-sin(angle)*r,z+cos(angle)*r),(x,y+sin(angle)*r,z-cos(angle)*r)])
        if j:
            f.append((k-2,k-1,k+1,k))
            ids.append(idx)

def flakes(batch,x,y,z,w,h,angle,id):
    v,f,ids=batch
    k=len(v);vr=7
    c,d=cos(angle),sin(angle)
    for a in range(vr):
        u=a*tau/vr
        j=cos(u)*w*rng.uniform(.52,1.3)
        l=sin(u)*h*rng.uniform(.6,1.2)
        v.append((x,y+j*c-l*d,z+l*c+j*d))
    f.append(tuple(range(k,k+vr)))
    ids.append(id)

def rim_damage(pa,low):
    # Radial drag from winding by hand, chips at the protruding edge
    batch=([],[],[])
    for j in range(3):
        start=rng.uniform(-pi,pi)
        for k in range(6):
            arc=rng.uniform(.07,1.05); a=start+rng.uniform(-.28,.28)
            r=rng.uniform(182.,187.55)
            line=[]
            for t in range(19):
                l=a+arc*t/18
                e=r+.025*sin(l*38)+.06*sin(4*l+.9*k)
                line.append((23.852+j*.003,e*cos(l),e*sin(l)))
            scar(batch,line,rng.uniform(.068,.39),rng.choice([0,0,1,1,2]))
    for j in range(NICK_COUNT):
        a=rng.uniform(0,tau)
        r=rng.uniform(184,187.35)
        for k in range(rng.randint(1,5)):
            e=r+rng.uniform(-.65,.65); l=a+rng.uniform(-.02,.02)
            flakes(batch,23.846+k*.008,e*cos(l),e*sin(l),rng.uniform(.11,1.65),rng.uniform(.11,.53),l+1.5,rng.choice((0,1,2)))
    # Short tool marks concentration on the locking flange and the central boss.
    for j in range(108):
        a=rng.uniform(0,tau)
        r=rng.uniform(24.8,28.1) if j<53 else rng.uniform(33,58)
        if r>33 and abs(cos(2*a))<.68:continue
        if r>33 and abs(sin(2*a))<.22 and 35<r<45:continue
        y,z=r*cos(a),r*sin(a)
        angle=a+rng.uniform(-1.4,1.4)
        length=rng.uniform(.37,2.85)
        w=rng.uniform(.06,.32)
        pts=[(23.855,y+length*cos(angle)*u,z+length*sin(angle)*u+rng.uniform(-.04,.04)) for u in (-1,-.6,0,.65,1)]
        scar(batch,pts,w,rng.choice([0,1,1,2]))
    for j in range(4):
        phase=pi/2*j
        # Rubbed shoulders of the cast bores, shallow cuts and isolated oxides
        for k in range(13):
            start=rng.uniform(.06,tau); length=rng.uniform(.12,1.)
            r=59.02+rng.uniform(.1,1.35)
            line=[]
            for u in range(12):
                dy=86.5+r*cos(start+length*u/11);dz=86.5+r*sin(start+length*u/11)
                line.append((23.845,dy*cos(phase)-dz*sin(phase),dy*sin(phase)+dz*cos(phase)))
            scar(batch,line,rng.uniform(.075,.33),rng.choice([0,1,0,2]))
    v,f,ids=batch
    geo(pa,'tool_marks',v,f,['rim','scale','tarnish'],indices=ids)

def folded_edge(me):
    # Dings are dents in the silhouette, not a dark painted dot.
    for vert in list(me.vertices)[:6*RIM_N]:
        co=vert.co
        a=atan2(co.z,co.y)
        amt=0.
        for where,w in ((.335,.035),(2.18,.038),(-1.91,.024),(-.852,.046)):
            if abs(a-where)<w: amt+=((1-abs(a-where)/w)**1.14)
        co.y*=1-.0101*amt; co.z*=1-.0101*amt; co.x+=.00029*amt
    me.update()

def settled_dust(pa,low,i):
    # Downward gravity trails and debris where the two layers of the
    # pressings meet. A few older, deeper chips on the sill behind.
    batch=([],[],[])
    num=DUST_COUNT if not i else 75
    for j in range(num):
        a=rng.gauss(-1.59,.58) if j<num*.82 else rng.uniform(0,tau)
        r=199.0-min(55,rng.expovariate(.091))
        size=rng.uniform(.19,1.33) if j%19 else rng.uniform(1.4,3.15)
        flakes(batch,-33.91+rng.uniform(0,.08),r*cos(a),r*sin(a),size,size*.58,a+pi/2,rng.choice((0,0,1,2)))
    for j in range(45 if not i else 7):
        a=rng.gauss(-1.47,.71)
        r=rng.uniform(172,197)
        length=rng.uniform(.025,.165)
        line=[]
        for k in range(9):
            l=a+length*k/8
            q=r+rng.uniform(-.3,.3)
            line.append((-33.84,q*cos(l),q*sin(l)))
        scar(batch,line,rng.uniform(.17,1.4),rng.choice([0,1,2]))
    v,f,ids=batch
    geo(pa,'sill_dirt',v,f,['tarnish','dust','old_tape'],indices=ids)
    # Two thin traces on the lower edge where oily fingers levered a
    # heavy reel out. Do not brighten untouched lengths of the rim.
    rim=([],[],[])
    for j in range(num//2):
        a=rng.gauss(-1.55,.47) if j%4 else rng.choice([.32,-.32,pi])+rng.gauss(0,.148)
        r=rng.uniform(208.33,209.83)
        size=rng.uniform(.22,2.9)
        flakes(rim,30.06+(.011*(j%3)),r*cos(a),r*sin(a),size,rng.uniform(.118,.68),a+pi/2,rng.choice([0,1,1,1,2]))
    if low:
        for j in range(9):
            a=rng.gauss(-1.82,.31)
            r=rng.uniform(208.5,209.7)
            arc=rng.uniform(.05,.31)
            scar(rim,[(30.09,r*cos(a+arc*k/17),r*sin(a+arc*k/17)) for k in range(18)],rng.uniform(.24,.96),0)
    v,f,ids=rim
    geo(pa,'heel_rubs',v,f,['dust','zinc','nickel'],indices=ids)
    if not i:
        # Rear edge of exposed throat, dust caught in the channel.
        v=[];f=[];ids=[]
        for j in range(116):
            a=rng.uniform(.37,2.67) if low else rng.gauss(-1.5,.58)
            r=rng.uniform(190.6,198.8)
            w=rng.uniform(.08,.69)
            y,z=cos(a)*r,sin(a)*r
            k=len(v)
            # Irregular flattened bits of coating, lengthwise against the sill.
            length=w*(.61+.45*sin(j*4.81))
            for l in range(6):
                u=l*pi/3
                h=length*cos(u);d=w*sin(u)*(.47+.14*cos(8.4*j+l))
                v.append((-34.012,y-h*sin(a)+d*cos(a),z+h*cos(a)+d*sin(a)))
            v.append((-33.97+.42*w,y+.18*length,z-.09*w))
            for l in range(6):
                f.append((k+l,k+(l+1)%6,k+6))
                ids.append(j%3)
        geo(pa,'filings',v,f,['dust','zinc','tarnish'],indices=ids)

def door_patina(p,low):
    marks=([],[],[])
    for j in range(80):
        h=rng.choice((-1,1))
        y=rng.gauss(161,5.5)
        z=h*66+rng.gauss(0,8)
        flakes(marks,-4.04,y,z,rng.uniform(.15,1.8),rng.uniform(.13,.67),rng.gauss(.17,.54),j%3)
    for j in range(115):
        a=rng.gauss(-1.67,.45) if j%4 else rng.uniform(-pi,pi)
        r=198-rng.uniform(1,18)
        flakes(marks,-4.04,r*cos(a),r*sin(a),rng.uniform(.33,2.9),rng.uniform(.19,.88),a+pi/2,j%3)
    for j in range(9):
        a=rng.uniform(0,tau); r=rng.uniform(177,187); length=rng.uniform(.02,.42)
        scar(marks,[(-4.062,r*cos(a+length*k/24),r*sin(a+length*k/24)) for k in range(25)],rng.uniform(.16,.83),1)
    v,f,ids=marks
    geo(p,'door_edge_chips',v,f,['tarnish','old_tape','scale'],indices=ids)

def screw(pa,p,r=3.1,material='nickel',angle=None,inward=False):
    o=obj(pa,'fixing',p,rot=(0,0,pi if inward else 0))
    drum(o,'screw_head',(.24,0,0),r,1.5,material,.41,16)
    box(o,'slot',(1.012,0,0),(.08,r*1.56,.61),'black',0,(rng.random()*pi if angle is None else angle,0,0))
    return o

def used_door(pa,p,low):
    """A compressed felt seal, the back of the drawn bead, oil around
    the spring pins and two runs of dirt on the heel of the pressing."""
    original=rng.getstate()
    rng.seed(73109+low)
    start=4.17 if low else 5.12
    lathe(p,'felt', [(-3.8,204.7),(-7.64,204.7),(-8.1,203.9),
         (-8.1,200.71),(-7.42,199.92),(-4,199.64),(-4,203.3)],
         ['felt','tarnish'],N=168,arc=(start,start+tau-.017),
         mi=[0,0,0,0,1,1,1])
    # Pressed dish. A shallow rolled profile is all that survives the
    # enamel coats on this side, aiming for a broken line of reflection.
    lathe(p,'inside_press',[(-3.89,164.5),(-4.21,164.1),(-4.82,163.34),
          (-5.03,162.56),(-4.93,160.49),(-4.13,159.12),(-3.89,158.51)],
          ['eggshell','rim_wash'],N=172,mi=[1,0,0,0,0,1,0])
    scuffs=([],[],[])
    for k in range(28):
        a=rng.choice([-.55,-.37,-1.2,.4,.76,2.61])+rng.gauss(-.1,.17)
        da=rng.uniform(.14,.74)
        radius=rng.choice([173.3,182.5,152.0,192.2])+rng.gauss(0,.98)
        pts=[]
        for j in range(27):
            r=radius+.38*cos(3*j/26)+rng.gauss(0,.049)
            t=a+j/26*da
            pts.append((-4.081-.001*k,r*cos(t),r*sin(t)))
        scar(scuffs,pts,rng.uniform(.14,.67),rng.choice([1,1,2,2,3]))
    for k in range(13):
        # A thumbnail-sized chip starting a flurry of lost enamel next to it.
        t0=rng.gauss(-.74,.25) if k<4 else rng.uniform(-pi,pi)
        for j in range(rng.randrange(8,28)):
            t=rng.gauss(t0,.039)
            r=rng.gauss(197.2,1.61)
            flakes(scuffs,-4.16,r*cos(t),r*sin(t),rng.uniform(.3,1.83),
                   rng.uniform(.18,.67),t+1.49,rng.choice((0,1,2,3)))
    geo(p,'rubbed_paint',scuffs[0],scuffs[1],['scale','rim_wash','tarnish','zinc'],indices=scuffs[2])
    # Fresh zinc peeks through old hinge straps, one replacement screw.
    for h in (-67,67):
        for sign in (-1,1):
            drum(pa,'oiled_thrust',(40,205,h+5.57*sign),6.87,.44,
                 'tarnish' if sign<0 else 'black',.09,28,(0,-pi/2,0))
        chips=([],[],[])
        for k in range(42):
            y=rng.uniform(164.6,201.3)
            z=h+rng.choice([-1,1])*rng.gauss(9.13,.46)
            flakes(chips,-9.738,y,z,rng.uniform(.14,1.76),rng.uniform(.1,.43),.16,k%3)
        for k in range(27):
            t=rng.uniform(0,tau)
            r=rng.uniform(3.,5.1)
            flakes(chips,-9.745,185+r*cos(t),h+r*sin(t),.77,.19,t+1.68,k%3)
        geo(p,'strap_wear',chips[0],chips[1],['zinc','nickel','grease'],indices=chips[2])
        lathe(p,'repair_washer',[(-9.55,4.47),(-9.87,4.41),(-9.97,4.27),
              (-9.97,3.01),(-9.57,2.96)],'tarnish' if low else 'zinc',
              (0,185,h),N=28)
    # Deposits on the conical surface at the front of the skirt.
    # The heaviest crescent is low, broken by two short polishing strokes.
    v=[];f=[];ids=[]
    for j in range(220):
        t=rng.gauss(-1.83 if j%3 else -1.19,.185)
        if j<28: t=rng.gauss(pi,.103)
        r=rng.uniform(203.81,206.72)
        size=rng.uniform(.29,2.95)
        k=len(v)
        for h in range(7):
            phi=h*tau/7.
            a=t+cos(phi)*size/205*rng.uniform(.47,1.2)
            u=r+sin(phi)*(.11+size*.103)*rng.uniform(.63,1.15)
            v.append((25.08+(u-203.2)*4/3.8,u*cos(a),u*sin(a)))
        f.append(tuple(range(k,k+7)))
        ids.append(rng.choice((0,0,1,1,2,3)))
    geo(pa,'sill_oil',v,f,['grease','dust','tarnish','zinc'],indices=ids)
    rng.setstate(original)

def throat_detail(pa,low):
    old=rng.getstate()
    rng.seed(5774+low)
    if low:
        # Dark rear apron behind the silver tongue, cut away on the
        # operating side for threading. Scalloped seats straddle the guide.
        box(pa,'apron',(-27.15,131.4,183.2),(4.4,66,82),
            'enamel',2.02,(.352,0,0))
        box(pa,'folded_apron',(-22.5,149.16,188.23),(5.5,4.1,58),
            'strap',1.01,(.352,0,0))
        for y,z in ((122.9,211.4),(145.7,180.6)):
            screw(pa,(-24.94,y,z),2.64,'zinc')
        # The throat bridge is riveted to each cut end of the skirt.
        for a in (.732,1.112):
            y,z=cos(a)*207.79,sin(a)*207.79
            box(pa,'bridge_ear',(29.6,y,z),(2.9,7.4,17),
                'strap',.94,(a,0,0))
            screw(pa,(31.08,y,z),2.49,'tarnish' if a<.8 else 'zinc')
        # A small keeper strap secures the repaired catch.
        box(pa,'catch_splint',(40.11,-215,0),(1.53,4.35,25.5),'tarnish',.62)
        for z in (-7.19,8.48):
            drum(pa,'repair_head',(41.24,-215,z),1.61,1.33,'gold',.39,18)
    # Scrapes in the lower face of the rolled lip at the threading notch.
    a,b=(.747,1.089) if low else (4.44,4.8)
    drags=([],[],[])
    for j in range(71):
        ang=rng.choice((a,b))+rng.gauss(.0,.078)
        r=rng.uniform(208.43,209.75)
        flakes(drags,30.055,cos(ang)*r,sin(ang)*r,rng.uniform(.16,1.7),
            rng.uniform(.085,.53),ang+1.61,rng.choice((0,1,1,2)))
    geo(pa,'rolled_return',drags[0],drags[1],['dust','zinc','nickel'],indices=drags[2])
    rng.setstate(old)

def lid(pa,low,i):
    z=110 if low else -110
    p=obj(pa,'door',(54 if i else b.MAG_DOOR_X*1000,0 if i else b.MAG_HINGE*1000,0),rot=(0,0,0 if i else pi/2))
    punched(p,'panel',[circle(0,0,207,128),roundrect(0,z,38,81,5)],-4,6,['eggshell' if not i else 'enamel','strap'],1.2,('lid',low,i))
    # A pressed radial bead and boss are only on the outside of the lid.
    lathe(p,'bead',[(5,164),(7,164),(9,162),(9,158),(7,157),(5,157)],'enamel',N=112)
    drum(p,'raised_boss',(6,0,0),56,7,'strap',2.8,64)
    lathe(p,'wired_edge',[(-8,205),(-8,210),(-7,212),(4,212),(8,209),(8,200),(5,199),(5,205)],'enamel',N=144)
    if i:
        lathe(p,'gasket',[(-24,207),(-7,207),(-7,200),(-24,200)],'black',N=96)
    box(p,'wired_glass',(1,0,z),(1.8,41,84),'glass',.55)
    win=punched(p,'bezel',[roundrect(0,0,48,91,7,3),roundrect(0,0,35,78,4.5,3)],-6.5,-3.7,['strap','zinc'],.8,'glass_bezel')
    win.location.z=z*.001
    if i:
        front=obj(p,'outer_bezel',(12,0,z),win.data)
    else:
        for h in (-41.8,41.8):
            for hand in (-1,1): screw(p,(-6.45,hand*17,z+h),1.67,'zinc',inward=True)
    # Fine wire mesh is embedded in the glass, not a second refracting pane.
    lines=[]
    for k in range(-55,56,WIRE_PITCH):
        for a in (-1,1):
            lo=max(-17,-38-k); hi=min(17,38-k)
            if hi>lo:lines.append([(0,lo*a,z+k+lo),(0,hi*a,z+k+hi)])
    wire(p,'mesh',lines,.215,'scale',0)
    for h in (-67,67):
        # Bottom leaves are bent around the barrel. Alternating knuckles
        # and the separate pin are visible in the operating position.
        box(pa,'hinge_leaf',(9,202.7,h),(58,8,23),'strap',1.25)
        box(pa,'strap_return',(33,206,h),(13,10,22),'strap',1.8)
        for s in (-1,0,1):
            drum(pa,'knuckle',(40,205,h+s*11.1),6.93 if s else 7.17,10.7,'strap' if s else 'zinc',.76,24,(0,-pi/2,0))
        drum(pa,'hinge_pin',(40,205,h),3.18,37,'nickel',.38,16,(0,-pi/2,0))
        drum(pa,'peened_head',(40,205,h+18.4),4.7,2.1,'rim',.63,16,(0,-pi/2,0))
        new_leaf=low and h<0 and not i
        box(p,'hinge',(-6.7,186,h),(6,48,23),'replacement' if new_leaf else 'strap',1.56)
        for y in (169,185):
            screw(p,(-9.68,y,h),3.18,'gold' if new_leaf and y==185 else 'zinc' if i else 'nickel',inward=True)
        if not i:
            for s in (-1,1):
                wire(p,'burnish',[[(-9.71,166,h+s*9.1),(-9.71,172,h+s*9.5),(-9.66,185,h+s*9.7)]],.29,'zinc',0)
    latch(pa,p,low,i)
    return p

def latch(pa,p,low,i):
    # Catch held on the stationary barrel. The loose hook hangs with the door.
    box(pa,'catch',(11,-211.5,0),(52,9,26),'enamel',1.3)
    box(pa,'pawl',(33,-211.5,0),(13,14,28),'strap',1.1)
    for a in (-1,1):
        screw(pa,(39.5,-211,a*8),2.7,'nickel' if a>0 else 'zinc')
    wire(pa,'lip',[[(41,-217,-10),(42,-219,-7),(42,-219,7),(41,-217,10)]],1.23,'nickel',1)
    box(p,'clasp',(7,-189,0),(9,43,20),'strap',1.35)
    hook=obj(p,'drop_arm',(13,-192,0),rot=(0 if i else 1.19+(.07 if low else -.03),0,0))
    box(hook,'tab',(0,-13,0),(4,48,12),'zinc',1.5)
    drum(hook,'button',(4,0,0),6,5,'nickel',1,16)
    box(hook,'finger',(0,-35,0),(8,12,17),'strap',2.)
    if low and not i:
        # non-matching brass repair plate riveted over old holes
        box(pa,'patch',(5,-216.1,0),(28,1.6,20),'gold',.51)
        for x in (-5,14): drum(pa,'repair_rivet',(x,-217,0),2.26,2.1,'zinc',.6,12,(0,0,-pi/2))
    if not i:
        for f in range(0,221,2):
            hook.rotation_euler.x=1.19+(.07 if low else -.03)+.007*sin(1.49*f)+.003*cos(f*.47)
            hook.keyframe_insert('rotation_euler',index=0,frame=f)

def throat(pa,low,i):
    _,y,z=b.LOWER if low else b.UPPER
    _,v,w=b.EXIT if low else b.ENTRY
    t=(v-y)*1000
    h=(w-z)*1000
    a=1 if low else -1
    baseh=226 if low else 229
    # The roller yoke lands on a long saddle riveted to the backplate.
    rise=123 if low else 75
    box(pa,'shoe',(-50,t,h-a*rise/2),(50,79,rise),'enamel',4.2)
    if not i: iron_fit(pa,t,h,a)
    box(pa,'shoe_web',(-77,t,h-a*rise/2),(7,47,rise-3),'strap',2)
    box(pa,'rear_casting',(-25.3,t,h-a*22),(11,69,44),'strap',1.7)
    # Upper case needs a flange spanning the air back to the head.
    box(pa,'baseplate',(-62,t,h-a*5.5),(75,104,11),'strap',1.3)
    for sign in (-1,1):
        box(pa,'flame_trap',(0,t+sign*18,h-a*5.8),(52,28,11.6),'strap',1.2)
        box(pa,'cap',(0,t+sign*28,h-a*12.3),(49,9,7),'enamel',.87)
        box(pa,'shoe_ear',(24,t+sign*23,h-a*(abs(h)-baseh+5)*.5),(7,22,abs(h)-baseh+4),'enamel',1.4)
        box(pa,'side_rail',(23,t+sign*29,h-a*(abs(h)-baseh+7)*.5),(12,5.4,abs(h)-baseh+6),'strap',1.4)
        mount=screw(pa,(27.5,t+sign*19,h-a*6.3),3.27,
                    'tarnish' if low and not i and sign>0 else 'zinc')
        if low and not i and sign>0:
            mount.rotation_euler.x+=1.12
        # Recessed barrel protects the emulsion and touches only the edges.
        q=obj(pa,'idler',(0,t+sign*12.3,a*baseh))
        lathe(q,'fire_roller',[(-20,11.1),(-19,ROLLER_R),(-15.5,ROLLER_R),(-14.9,11.24),(14.9,11.24),(15.5,ROLLER_R),(19,ROLLER_R),(20,11.1),(20,4),(-20,4)],['nickel','zinc'],N=36,mi=[0,0,0,1,0,0,0,1,1,1])
        drum(q,'rim',(21,0,0),10.48,2.7,'strap',.44,32)
        drum(q,'bronze_bush',(23,0,0),7.7,2.1,'gold',.37,24)
        drum(q,'arbor',(3,0,0),4.6,52,'nickel',.4,20)
        drum(q,'collar',(28.3,0,0),6.34,2.6,'zinc',.46,24)
        screw(q,(29.91,0,0),3.65,'nickel')
        if not i: hardware_detail(pa,q,t,h,baseh,a,sign)
        if not i:
            end=b.PASS_EXIT+2 if low else b.PASS_ENTRY-1
            speed=sign*19/ROLLER_R
            def turn(g):
                lag=max(0,g-end)
                return speed*(min(g,end)+3.4*(1-exp(-lag/3.4)))
            spin(q,turn,2)
    return t,h

def service_details(pa,low):
    # Switched-inspection bulb on the upper unit. The lower accessory
    # clips on and draws its current through the sheathed lead.
    if low:
        q=obj(pa,'clip',(33,-131.6,167.95),rot=(.667,0,0))
        box(q,'clip_foot',(2,0,.66),(4.1,27,10),'enamel',.9)
        for side in (-1,1): screw(q,(4,9*side,1.1),2.17,'zinc')
        wire(q,'spring_clip',[[(-7,-12,-2),(1,-13,-3),(4,-13,-2),(5,-12,0),(5,-6,5),(1,-5,9),(-10,-6,10)]],.96,'nickel',1)
        wire(pa,'supply_lead',[[(-42,-91,162),(-45,-113,183),(-29,-126,187),(-6,-136,175),(18,-139,173),(26,-135,168),(31,-133,164)]],2.05,'black',1)
    else:
        q=obj(pa,'switched_mount',(34,-85,190),rot=(.427,0,0))
        box(q,'switch_housing',(-3,0,0),(11,46,15),'enamel',2.3)
        for side in (-1,1): screw(q,(2.42,18*side,0),2.3,'nickel')
        drum(q,'switch_nut',(4,9,0),5.7,3,'nickel',.26,6)
        drum(q,'toggle_base',(6,9,0),3.5,3.5,'zinc')
        drum(q,'toggle',(11.4,9,2),2.06,13,'nickel',.4,16,(0,-.39,0))
        drum(q,'insulator',(16.1,9,4),3.15,6,'black',1.3,20,(0,-.39,0))
        wire(pa,'obs_flex',[[(-34,-45,194),(-5,-65,204),(15,-70,203),(26,-74,201),(29,-79,196),(32,-85,190)]],1.9,'black',1)
    # Recessed screw heads holding the rear enamel to the steel pressing.
    for k in range(5):
        a=tau*k/5+.21
        y,z=175*cos(a),175*sin(a)
        screw(pa,(-33.77,y,z),3.84,'zinc')
        drum(pa,'escutcheon',(-33.82,y,z),5.2,.48,'eggshell',.18,24)

def transport_skin(stock):
    # The matte edge can be seen during the turn from one face to the
    # other. Centre the 155 micron safety base on the transport line.
    so=stock.modifiers.new('Safety base','SOLIDIFY')
    so.thickness=b.FILM_T
    so.offset=0
    so.use_even_offset=False

def lamp(pa,low):
    pos=(169,-98,225) if low else (132,-76,137)
    ld=bpy.data.lights.new('REELS_LAMP_I_'+('service' if low else 'observation'),'AREA')
    ld.energy=WORK_W if low else OBS_W
    ld.shape='DISK'
    ld.size=.066 if low else .041
    ld.color=(1,.70,.47) if low else (1,.635,.35)
    target=(0,18,48) if low else (-21,-44,-51)
    rot=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    o=obj(pa,'lamp',pos,ld,rot)
    o.name=ld.name
    lamp_hardware(pa,low,pos,target)
    service_details(pa,low)

def belt(pa,rise):
    # Two equal belt sheaves with a tiny bowed slack side. One raised splice
    # tracks the moving leather. Its turns are constant on the clutch input.
    rad=21.5
    total=2*rise+tau*rad
    def curve(d):
        d%=total
        if d<rise: return (-rad-.9*sin(pi*d/rise),d,0.)
        d-=rise
        if d<pi*rad:
            a=d/rad
            return (-rad*cos(a),rise+rad*sin(a),-a)
        d-=pi*rad
        if d<rise: return (rad,rise-d,-pi)
        a=(d-rise)/rad
        return (rad*cos(a),-rad*sin(a),-pi-a)
    v=[];f=[]
    for j in range(164):
        y,z,a=curve(total*j/164)
        for x,w in [(-6,2.1),(-6,-2.1),(6,-2.1),(6,2.1)]:
            v.append((x,y+w*cos(a),z+w*sin(a)))
        k=j*4
        for l in range(4):
            h=(l+1)%4
            f.append((k+l,k+h,(k+4+h)%656,(k+4+l)%656))
    geo(pa,'drive_belt',v,f,'black',smooth=True)
    return curve

def machinery(pa,rotor,low,i):
    if low:
        # Upper pulley just touches the motor shoe at the cut plane.
        x,y,h=b.BELT_SOCKET
        p=obj(pa,'drive',((x-b.FX)*1000,0,0))
        rise=(h-b.LOWER[2])*1000-24
        drum(pa,'jackshaft',(-88,0,0),11,99,'zinc')
        drum(pa,'bearing',(-63,0,0),25,36,'strap',1.4)
        box(p,'motor_bracket',(-14,0,rise+6),(13,42,36),'strap',2.0)
        box(p,'motor_foot',(-4,0,rise+21.5),(40,54,5),'enamel',.8)
        curve=belt(p,rise)
        splice=box(p,'belt_joint',Z,(12.2,4.4,7.4),'dust',.43)
        for z in (0,rise):
            q=obj(p,'sheave',(0,0,z))
            lathe(q,'pulley',[(-10,21.5),(-8,23.5),(-7,23.5),(-6,19.5),(6,19.5),(7,23.5),(8,23.5),(10,21.5),(10,7),(-10,7)],'zinc',N=44)
            drum(q,'arbor',(-3,0,0),7.1,28,'nickel',.65,16)
            drum(q,'cap',(12,0,0),11,4.8,'strap',.6,24)
            drum(q,'key',(15,0,0),5,3,'gold',.43,6)
            for j in range(3):
                a=j*tau/3+.8
                drum(q,'pulley_rivet',(10,16*cos(a),16*sin(a)),2,1.5,'nickel',.5,12)
            if not i: spin(q,lambda g:-g*tau/24)
        if not i:
            for g in range(0,729,1):
                y,z,a=curve(g*tau*21.5/24)
                splice.location=mm((0,y,z))
                if g:
                    a+=tau*round((splice.rotation_euler.x-a)/tau)
                splice.rotation_euler.x=a
                splice.keyframe_insert('location',frame=g)
                splice.keyframe_insert('rotation_euler',index=0,frame=g)
            sync(splice)
        for x,mat,d,r in [(-84,'black',5,24),(-90,'gold',6,21),(-95,'strap',3,24),(-105,'zinc',15,12)]:
            drum(rotor,'slip_clutch',(x,0,0),r,d,mat,.55,32)
    else:
        drum(pa,'brake_support',(-56,0,0),28,21,'enamel')
        drum(rotor,'brake',(-69,0,0),23,7,'gold')
        drum(rotor,'stud',(-88,0,0),6,44,'zinc')
        drum(rotor,'nut',(-108,0,0),11.3,8,'nickel',.7,6)
        v=[(-73-j*.22,12*cos(j*.39),12*sin(j*.39)) for j in range(145)]
        wire(pa,'compression',[v],1.6,'nickel')
        if not i:
            box(pa,'bell_plate',(-54,-19,62),(13,33,70),'enamel',2.7)
            lathe(pa,'end_bell',[(-92,4),(-91,13),(-87,24),(-81,31),(-72,35),(-64,36),(-63,34),(-73,33),(-83,26),(-88,11),(-89,4)],'gold',(-1,-19,68),56)
            drum(pa,'post',(-78,-19,68),4,46,'nickel')
            drum(pa,'striker',(-78,-60,70),5,9,'zinc')
            wire(pa,'arm',[[(-69,-24,14),(-76,-49,37),(-78,-60,69)]],1.86,'strap')

def channel(t,h,low,r):
    """Return the actual two tangencies (including the wrap on a fire roller).
    s increases from the cut plane toward the pack, on both decks.
    """
    direct=1 if low else -1
    a0=0 if low else -pi
    rr=12.3
    v=t+direct*rr
    w=226 if low else -229
    a=atan2(w,v)-acos((r+rr)/hypot(v,w))
    if low and a<0: # II starts on the other roller
        v=t-rr
        a=atan2(w,v)-acos((r-rr)/hypot(v,w))
        rr=-rr
    c,d=cos(a),sin(a)
    start=abs(h-w)
    arc=start+abs(rr*(a-a0))
    end=arc+hypot(v-(r+rr)*c,w-(r+rr)*d)
    def along(s):
        u=a0+np.clip(s-start,0,arc-start)/rr
        y=np.where(s<start,t,v-rr*np.cos(u))
        z=np.where(s<start,h-s*direct,w-rr*np.sin(u))
        y+=np.maximum(0,s-arc)*d
        z-=np.maximum(0,s-arc)*c
        return y,z
    return a,end,along

def perforations(num,active,fine,low):
    # Columns along both outside rails, KS shoulders and the track.
    # Shared vertices at every pitch. Physical openings even when edge-on.
    hw=FW/2
    outer=hw-b.PERF_EDGE*1000
    inner=outer-b.PERF_W*1000
    rad=b.PERF_R*1000
    gap=(STEP-b.PERF_H*1000)/2
    if fine:
        rows=[(gap,rad),(gap+.15,.15),(gap+rad,0),(STEP-gap-rad,0),(STEP-gap-.15,.15),(STEP-gap,rad),(STEP,rad)]
    else: rows=[(gap,.17),(STEP-gap,.17),(STEP,.17)]
    X=[]; Q=[]; faces=[]; mats=[]
    def line(q,w):
        if fine: xs=[-hw,-outer+w,-inner-w,-11,1.2,9.1,10.8,inner+w,outer-w,hw]
        else: xs=[-hw,-outer+w,-inner-w,-10,9.1,inner+w,outer-w,hw]
        X.extend(xs)
        Q.extend([q]*len(xs))
        return len(xs)
    cols=line(0,rad)
    for j in range(num):
        for k,(step,w) in enumerate(rows):
            cur=len(X)-cols
            line(j*STEP+step,w)
            for i in range(cols-1):
                if i in (1,cols-3) and 0<k<len(rows)-1: continue
                f=cur+i
                faces.append((f,f+1,f+1+cols,f+cols))
                if active and j<(54 if low else 49):
                    mat=1
                    if i in (0,cols-2): mat=2
                    if i==cols-4: mat=6
                    if (18<=j<=19): mat=5 if 2<=i<=cols-4 else mat
                    if j==0 and i in (0,cols-2): mat=5
                else:
                    mat=0
                    if i in (0,cols-2): mat=2
                    if i==cols-4: mat=6 if active else 4
                    if j%4==0 and not k and 1<i<cols-4: mat=4
                mats.append(mat)
    x=np.array(X)
    q=np.array(Q)
    if active:
        # Snipped oblique corner, notched right perforations and a crease.
        q+=np.maximum(0,x-10)*.72*np.maximum(0,1-q/19)
        q+=np.maximum(0,1-q/5)*(.21*np.cos(2*x)+.34+.22*np.sin(x*.71))
        x-=(x>17)*np.maximum(0,1-np.abs(q-18)/6)*1.75
        x+=(x<-17)*np.maximum(0,1-np.abs(q-58)/2.8)*1.13
    return x,q,faces,mats

def release_shape(x,q,angle,pulse,whip,tuck,lift=1.,open_tip=1.,rebound=0.):
    """Spring through the 12.6 mm annular slot, then fold over the cheek.
    Integrate angle from the wound end preserving centre line length. Bank
    across the width in the normal plane of the strip, so the holes roll
    into view. q=0 is the cut edge. The belly at 217 mm makes contact.
    """
    u=np.arange(0.,max(q)+2.,.5)
    def step(s):
        s=np.clip(s,0,1)
        return s*s*(3-2*s)
    def at(v):
        return np.interp(q,u,v)
    # First climb clear of the stock and both rims, then slide axially.
    up=step((311-u)/55)
    out=step((249-u)/103)*lift
    free=step((152-u)/143)*open_tip
    contact=np.exp(-((u-217.)/17.5)**2)
    pressure=12.65+6.31*pulse
    radius=(12.9+1.48*np.sin(.086*u+whip)+.62*np.cos(.145*u+tuck))*up
    radius=radius*(1-contact)+pressure*contact
    # Sharp reversal at the old splice and a lingering curl of the tip.
    # Inertia loads the fold just after the advancing shoulder hits.
    # A blow arrives at the shoulder first. The unsupported corner snaps
    # inward on the next sample and straightens with a smaller after-beat.
    reach=47+13.5*sin(whip-.5)+10.7*pulse+rebound
    radius-=free*(reach+3.25*np.sin(.079*u+tuck))
    knee=np.sqrt((u-87.)**2+2.8**2)
    crease=np.exp(-knee/12)*open_tip
    radius-=5.1*crease
    axial=out*(49.2+1.25*np.sin(.067*u+tuck))
    axial+=open_tip*(7.4*crease+free*(4.4*np.cos(.071*u+whip)+2.5*sin(tuck)))
    r=FULL+.188+radius
    # Tangent expressed on the spindle, outward and clockwise axes.
    dx=np.gradient(axial,.5)
    dr=np.gradient(r,.5)
    d=np.sqrt(np.maximum(.032,1-dx*dx-dr*dr))
    a=np.cumsum((.5*d/r)[::-1])[::-1]-.25*d/r
    theta=angle-(u[-1]+.25)/(FULL+.188)+at(a)
    # Constrain both margins during passage over the edge of the casting.
    # No banking until clear. A torsional wave crosses the soft end.
    twist=step((156-u)/73)*open_tip
    bank=(1.055+.285*np.sin(.066*u+tuck)+.19*sin(whip)+.25*pulse)*twist
    bank+=.4*crease-.24*free*np.exp(-(u/15)**2)
    cb,sb=np.cos(bank),np.sin(bank)
    # The bending stiffness of acetate spreads a change in heading
    # over several perforations. Work on the rail directions separately.
    kernel=np.exp(-.5*(np.arange(-38,39)/16)**2)
    def rounded(v):
        return np.convolve(np.pad(v,38,mode='edge'),kernel/kernel.sum(),mode='valid')
    dx=rounded(dx)
    dr=rounded(dr)
    d=np.sqrt(np.maximum(.032,1-dx*dx-dr*dr))
    lag=dx*cb+dr*sb
    bx=cb-dx*lag/(1+d)
    br=sb-dr*lag/(1+d)
    # Limit the radial excursion while under the steel lip.
    limit=np.minimum(radius-7.65,19.30-radius)
    br=np.clip(br,-np.maximum(0,limit)/17.6,np.maximum(0,limit)/17.6)*(1-twist)+br*twist
    # The sprocket pitch cannot bunch up on the inside of a fold.
    # Re-space the two perforation rails by integrated arc length, keeping
    # both the torn edge and the straight section through the slot fixed.
    if open_tip>0:
        axis=angle-(u[-1]+.25)/(FULL+.188)+a
        t=q.copy()
        idx=slice(0,291)
        for sign in (-1,1):
            edge=sign*(FW*.5-3.404)
            rad=r+edge*br
            drift=edge*lag
            rail=np.stack((axial+edge*bx,rad*np.cos(axis)-drift*np.sin(axis),
                           rad*np.sin(axis)+drift*np.cos(axis)),axis=1)[idx]
            interval=np.linalg.norm(np.diff(rail,axis=0),axis=1)
            arc=np.r_[0.,interval.cumsum()]
            arc*=145./arc[-1]
            correction=np.interp(q,arc,u[idx])-np.minimum(q,145.)
            t+=correction*np.clip(sign*x/14.,0,1)*.91*open_tip
        q=t
        theta=at(axis)
    rr=at(r)+x*at(br)
    skew=x*at(lag)
    rr=np.minimum(rr,np.sqrt(202.912**2-skew**2))
    # Corner bent back on itself, most visible during recovery.
    chip=np.maximum(0,1-(q+np.maximum(0,x+10)*.83)/11)**2
    xx=at(axial)+x*at(bx)+chip*3.81*open_tip
    c,s=np.cos(theta),np.sin(theta)
    return np.column_stack((xx,rr*c-skew*s,rr*s+skew*c))

def morph(o,poses,keys):
    o.shape_key_add(name='Ground')
    sk=o.data.shape_keys
    sk.name=o.name+'_stock'
    for name,xyz in poses.items():
        k=o.shape_key_add(name=name,from_mix=False)
        arr=np.ascontiguousarray(xyz*.001,dtype=np.float32)
        k.data.foreach_set('co',arr.ravel())
        for j,(g,which) in enumerate(keys):
            if name not in (which,keys[max(0,j-1)][1],keys[min(len(keys)-1,j+1)][1]): continue
            k.value=float(which==name)
            k.keyframe_insert('value',frame=g)
        k.value=0.
    sync(sk)

def stock_finish(stock,x,q):
    # Stable coordinates under bending. Used for tiny abrasions pulled
    # along the edge of the film, and grains trapped in the emulsion.
    attr=stock.data.attributes.new('REELS_stock','FLOAT_VECTOR','POINT')
    f=np.ascontiguousarray(np.column_stack((x,q,x*0))*.001,dtype=np.float32)
    attr.data.foreach_set('vector',f.ravel())

def worn_leader():
    nt=M['leader'].node_tree; N=nt.nodes.new; L=nt.links.new
    p=nt.nodes.get('Principled BSDF')
    co=N('ShaderNodeAttribute');co.attribute_name='REELS_stock'
    v=N('ShaderNodeVectorMath');v.operation='MULTIPLY'
    L(co.outputs['Vector'],v.inputs[0]);v.inputs[1].default_value=(15,.61,1)
    n=N('ShaderNodeTexNoise');L(v.outputs[0],n.inputs[0]);n.inputs['Scale'].default_value=124
    n.inputs['Detail'].default_value=2.25
    grit=N('ShaderNodeTexNoise');L(co.outputs['Vector'],grit.inputs[0]);grit.inputs['Scale'].default_value=1790
    grit.inputs['Detail'].default_value=2.5
    base=N('ShaderNodeValToRGB')
    base.color_ramp.elements[0].position=.278
    base.color_ramp.elements[0].color=(.467,.397,.287,1)
    base.color_ramp.elements[1].position=.48
    base.color_ramp.elements[1].color=(.810,.788,.733,1)
    L(n.outputs[0],base.inputs[0])
    pat=N('ShaderNodeValToRGB')
    pat.color_ramp.elements[0].position=.286
    pat.color_ramp.elements[0].color=(.062,.038,.022,1)
    pat.color_ramp.elements[1].position=.363
    L(grit.outputs[0],pat.inputs[0])
    dust=N('ShaderNodeMixRGB')
    dust.blend_type='MULTIPLY';dust.inputs[0].default_value=1.
    L(base.outputs[0],dust.inputs[1]);L(pat.outputs[0],dust.inputs[2])
    # A pair of long processing scratches and a peppering of older chalk
    # break across the light at a much larger scale than the emulsion grain.
    sep=N('ShaderNodeSeparateXYZ')
    L(co.outputs['Vector'],sep.inputs[0])
    def mathop(kind,x,y):
        op=N('ShaderNodeMath')
        op.operation=kind
        L(x,op.inputs[0])
        if hasattr(y,'node'): L(y,op.inputs[1])
        else: op.inputs[1].default_value=y
        return op.outputs[0]
    def scratch(pos,width):
        track=mathop('ADD',sep.outputs[0],mathop('MULTIPLY',n.outputs[0],.00025))
        return mathop('LESS_THAN',mathop('ABSOLUTE',mathop('ADD',track,-pos),0),width)
    m=mathop('ADD',scratch(-.0083,.000182),scratch(.00485,.000126))
    spots=N('ShaderNodeTexNoise')
    L(co.outputs['Vector'],spots.inputs[0]);spots.inputs['Scale'].default_value=368
    spots.inputs['Detail'].default_value=2.4
    # Losses concentrate where the tape has lifted and on the cut corner.
    end=mathop('LESS_THAN',sep.outputs[1],.016)
    joint=mathop('LESS_THAN',mathop('ABSOLUTE',mathop('ADD',sep.outputs[1],-.091),0),.011)
    damage=mathop('MULTIPLY',mathop('ADD',end,joint),.075)
    threshold=mathop('ADD',damage,.292)
    dirt=mathop('LESS_THAN',spots.outputs[0],threshold)
    dye=N('ShaderNodeMixRGB')
    L(mathop('ADD',dirt,mathop('MULTIPLY',m,.71)),dye.inputs[0])
    L(dust.outputs[0],dye.inputs[1])
    dye.inputs[2].default_value=(.049,.025,.012,1)
    L(dye.outputs[0],p.inputs['Base Color'])
    bump=N('ShaderNodeBump');bump.inputs['Distance'].default_value=.000037
    bump.inputs['Strength'].default_value=.62
    L(n.outputs[0],bump.inputs['Height']);L(bump.outputs[0],p.inputs['Normal'])
    # Milkiness of a badly scuffed clear base when backlit.
    trans=N('ShaderNodeBsdfTranslucent');L(dye.outputs[0],trans.inputs[0])
    mix=N('ShaderNodeMixShader');mix.inputs[0].default_value=.17
    L(p.outputs[0],mix.inputs[1]);L(trans.outputs[0],mix.inputs[2])
    L(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])

def traveling_print():
    p=M['print'].node_tree.nodes.get('Principled BSDF')
    nt=M['print'].node_tree;N=nt.nodes.new;L=nt.links.new
    co=N('ShaderNodeAttribute');co.attribute_name='REELS_stock'
    v=N('ShaderNodeVectorMath');v.operation='ADD';L(co.outputs['Vector'],v.inputs[0])
    # 4 pitches advance on every frame, no stationary emulsion texture
    for g in [0,421,437,499,508,740]:
        v.inputs[1].default_value[1]=-.019*min(g,501)
        v.inputs[1].keyframe_insert('default_value',index=1,frame=g)
    ad=nt.animation_data.action;ad.name='REELS_I_emulsion'
    for fc in ad.fcurves:
        for k in fc.keyframe_points:k.interpolation='LINEAR'
    b.story(nt)
    noise=N('ShaderNodeTexNoise')
    L(v.outputs[0],noise.inputs[0]);noise.inputs['Scale'].default_value=104
    ramp=N('ShaderNodeValToRGB');L(noise.outputs[0],ramp.inputs[0])
    for e,c,z in zip(ramp.color_ramp.elements,((.009,.007,.005,1),(.171,.077,.038,1)),(.31,.67)):
        e.position=z;e.color=c
    L(ramp.outputs[0],p.inputs['Base Color'])
    mix=N('ShaderNodeMixShader');mix.inputs[0].default_value=.28
    tr=N('ShaderNodeBsdfTranslucent');L(ramp.outputs[0],tr.inputs[0])
    L(p.outputs[0],mix.inputs[1]);L(tr.outputs[0],mix.inputs[2])
    L(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])

def add_stock(pa,rotor,low,i,t,h):
    if i:
        r=HUB+1.45 if low else FULL
        angle,end,along=channel(t,h,low,r)
        x,q,faces,mats=perforations(math.ceil(end/STEP),False,False,low)
        yz=along(q.clip(max=end))
        geo(pa,'parked',np.column_stack((x,*yz)),faces,['parked_print','leader','edge','black','sound','splice'],indices=mats)
        return
    active=b.PASS_EXIT if low else b.RELEASE
    tail=obj(pa,'tongue')
    # Build the dangerous part of the motion in co-rotating coordinates.
    # At take-up the reference switches to the clutch, continuously.
    if low: spin(tail,lambda g:-tau*b.takeup_turns(max(b.TAKEUP,g)),1)
    x,q,faces,mats=perforations(STOCK_PITCHES,True,low,low)
    # Fix the pitch phase at the yoke as the pack grows. Most of the
    # adjustment in true path length occurs out at the hub.
    _,reference,_=channel(t,h,low,(FULL if low else HUB)+.10)
    def state(g,delta=0):
        r=b.pack_radius(g,not low)*1000+.10
        a,end,along=channel(t,h,low,r)
        if low:
            s=q+max(-14,g-active)*reference/(b.TAKEUP-active)
        else:
            s=reference-q-min(13,max(-14,g-active))*reference/(b.PASS_ENTRY-active)
        s=s+delta*(1. if low else -1.)
        span=np.clip(s,0,end)
        y,z=along(span)
        xx=x.copy()
        if not low:
            # A brief sideways kick as the hub slot lets go.
            flick=sin((g-active)*2.2)*exp(-((g-active-3)*.24)**2)*4.0
            y+=flick*np.clip((span-50)/80,0,1)*np.clip(1-q/91,0,1)
            # Retract the entire width into the seam after the last pitch.
            xx*=np.clip(1+(b.PASS_ENTRY-g),0,1)
        else:
            # Stock already wound continues round the dark outer layer.
            u=a-np.maximum(0,s-end)/r
            y=np.where(s>end,r*np.cos(u),y)
            z=np.where(s>end,r*np.sin(u),z)
            if g>=524:
                dest=release_shape(x,q,a+(b.TAKEUP-g)*end/(11*r),.13,.8,1.3,lift=0.,open_tip=0.)
                mix=np.clip((g-523)/6,0,1)**.76
                # Preserve radial clearance during hand-off
                dr=np.hypot(y,z)
                da=np.arctan2(z,y)
                rd=np.hypot(dest[:,1],dest[:,2])
                ad=np.arctan2(dest[:,2],dest[:,1])
                rr=dr*(1-mix)+rd*mix
                aa=da*(1-mix)+ad*mix
                xx=xx*(1-mix)+dest[:,0]*mix
                y,z=rr*np.cos(aa),rr*np.sin(aa)
        return np.column_stack((xx,y,z))
    rest=state(1)
    stock=geo(tail,'travelling_stock',rest,faces,['print','leader','edge','black','sound','splice','edge_stain'],indices=mats,smooth=True)
    stock_finish(stock,x,q)
    poses={}; keys=[(1,None)]
    # Bake smaller increments through the fire rollers. Interpolating the
    # whole pitch as a chord would cut into a rim during motion blur.
    step=1/(ADVANCE_DIVS*2)
    times=list(np.arange(active-14,active+2,step))
    if low:
        times.extend(np.arange(active+2,active+4,step))
        times.extend(range(active+4,b.TAKEUP+1))
    else:
        times.extend(np.arange(active+2,b.PASS_ENTRY-2,step))
        times.extend(np.arange(b.PASS_ENTRY-2,b.PASS_ENTRY,step))
        times.extend((b.PASS_ENTRY,b.PASS_ENTRY+1))
    for j,g in enumerate(times):
        name='travel_%03d'%j
        poses[name]=state(g)
        keys.append((g,name))
    if low:
        a=channel(t,h,low,FULL+.10)[0]
        # Lift through the open side without drawing a chord through the
        # flange. Only once the far edge is past it can the tip turn in.
        for j,(dt,lift,curl) in enumerate(((.57,.18,0.),(1.29,.66,0.),
                                           (2.07,1.,0.),(2.68,1.,.22),
                                           (3.41,1.,.66),(4.16,1.,.97))):
            name='lift%d'%j
            poses[name]=release_shape(x,q,a,.13,.8+dt*.22,1.3+dt*.31,lift,curl)
            keys.append((529+dt,name))
        # Peak, recoil, secondary vibrations, and a second curl as it
        # passes the slot. Repeated later at the increased angular speed.
        forms=[(.10,.05,1.9,2.7),(.23,-.23,3.2,4.4),(.32,-.29,4.7,4),(.38,1.,5.9,5.3),(.42,-.58,7,4),(.48,.48,6.4,2.5),(.57,.21,4.6,2),(.71,-.1,3.9,.5),(.81,.65,2.3,-.7),(.88,.47,1.1,-1.8),(.97,.27,.15,.2)]
        g=b.TAKEUP
        for n in range(10):
            for j,(phase,pulse,whip,tuck) in enumerate(forms):
                while g<=740 and b.takeup_turns(g)<n+phase: g+=1
                if g>740:break
                f=g-(b.takeup_turns(g)-n-phase)/(b.takeup_turns(g)-b.takeup_turns(g-1))
                name='strike_%02d_%02d'%(n,j)
                kick=(0.,-2.,-5.,1.,17.,-8.,3.,-1.,0.,0.,0.)[j]
                kick+=3.4*sin(2.35*n+phase*tau)
                poses[name]=release_shape(x,q,a,pulse,whip+.62*sin(n*2.55),
                                          tuck+.68*sin(n*3.93),rebound=kick)
                keys.append((f,name))
    morph(stock,poses,keys)
    # Sample the curve around the small roller at roughly half a pitch.
    # Integer frames land on exactly four perforations of travel. Reset
    # the geometry only between exposures, beyond the open shutter.
    sk=stock.data.shape_keys
    for sign in (-1,1):
        for phase in range(1,ADVANCE_DIVS+1):
            k=stock.shape_key_add(name='advance_%+d'%(sign*phase),from_mix=False)
            swing=state(1,sign*9.36*phase/ADVANCE_DIVS)
            arr=np.ascontiguousarray(swing*.001,dtype=np.float32)
            k.data.foreach_set('co',arr.ravel())
            for g in range(-3,active-14):
                sample_t=g+.493*phase*sign/ADVANCE_DIVS
                for f,v in ((sample_t-(.014 if phase==ADVANCE_DIVS and sign<0 else .493/ADVANCE_DIVS),0),(sample_t,1),(sample_t+(.014 if phase==ADVANCE_DIVS and sign>0 else .493/ADVANCE_DIVS),0)):
                    k.value=v
                    k.keyframe_insert('value',frame=f)
    weave=stock.shape_key_add(name='weave',from_mix=False)
    span=np.clip((np.hypot(rest[:,1],rest[:,2])-118)/60,0,1)
    wave=rest.copy()
    wave[:,1]+=1.42*np.sin(span*pi)
    if low: wave[:,1]=rest[:,1]+1.07*np.sin(np.clip((np.hypot(rest[:,1],rest[:,2])-184)/43,0,1)*pi)
    weave.data.foreach_set('co',np.ascontiguousarray(wave*.001,dtype=np.float32).ravel())
    weave.slider_min=-1
    for g in range(-2,active-14):
        weave.value=.58*sin(.71*g)+.32*cos(2.36*g)
        weave.keyframe_insert('value',frame=g)
    weave.value=0
    weave.keyframe_insert('value',frame=active-14)
    sync(sk)
    transport_skin(stock)

def build():
    global pre,col,rng
    rng=random.Random(SEED)
    M.clear(); parts.clear()
    col=bpy.data.collections.new('REELS')
    bpy.context.scene.collection.children.link(col)
    palette()
    worn_leader()
    traveling_print()
    for i in (0,1):
        prefix='REELS_'+('II_' if i else 'I_')
        pre=prefix
        unit=obj(None,'unit')
        unit.matrix_world=b.MATS[i]
        for low,hub in enumerate((b.UPPER,b.LOWER)):
            pre=prefix+('lower_' if low else 'upper_')
            pa=obj(unit,'case',[x*1000 for x in hub])
            shell(pa,low,i)
            door=lid(pa,low,i)
            settled_dust(pa,low,i)
            if not i:
                door_patina(door,low)
                used_door(pa,door,low)
                throat_detail(pa,low)
            rotor=obj(pa,'reel')
            phase=(-.568 if low and not i else .10 if low else -.3)+i*.6
            rotor.rotation_euler.x=phase
            if not i:
                spin(rotor,lambda g:phase+tau*(-b.takeup_turns(g) if low else b.supply_turns(g)),1)
            # A small out-of-square fit produces up to 1.2 mm rim runout.
            # The tilt travels with the carrier, leaving the winding round.
            carrier=rotor
            if not i:
                carrier=obj(rotor,'flange_seat',(.32,0,0),
                            rot=(0,.00217 if low else -.00284,.00113))
            first=wheel(carrier,not i)
            if not low and not i: folded_edge(first.data)
            rear=wheel(rotor,False)
            rear.rotation_euler.y=pi
            spindle(carrier,low,i)
            roll=pack(rotor,low,i)
            t,h=throat(pa,low,i)
            add_stock(pa,rotor,low,i,t,h)
            machinery(pa,rotor,low,i)
            if not i: lamp(pa,low)
