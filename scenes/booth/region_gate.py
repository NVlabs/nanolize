"""The Last Reel | the two threading chambers. All working dimensions in mm.
The camera looks from the lamp end, diagonally down onto the emulsion.
Stations along the web are signed distances downstream of the aperture.
"""
import bpy, math, random
from math import pi,cos,sin,sqrt,atan2,tan,acos,hypot,exp
import numpy as np
from mathutils import Vector
import base as b

SEED=782409
FEED_TEETH,HOLD_TEETH,GENEVA_TEETH,SOUND_TEETH=24,24,16,16
THREAD_WATTS=.25
READER_BRIGHTNESS=4.8
BULB_BRIGHTNESS=12.
TWO=2*pi
X,W,T,P,F=[d*1000 for d in (b.FX,b.FILM_W,b.FILM_T,b.PITCH,b.FRAME_PITCH)]
PW,PH,PR,PE=[d*1000 for d in (b.PERF_W,b.PERF_H,b.PERF_R,b.PERF_EDGE)]
PERF=W/2-PE-PW/2
R=P*FEED_TEETH/TWO
RI=P*GENEVA_TEETH/TWO
RS=P*SOUND_TEETH/TWO
FEED=tuple(1000*d for d in b.FEED[1:])
ENTRY=tuple(1000*d for d in b.ENTRY[1:])
EXIT=tuple(1000*d for d in b.EXIT[1:])
HOLD=(54,-100)
INTER=(-RI,-55)
DRUM=(5,-214)
DR=22.
CONSTANT=(56.18,-241)
LAST=(EXIT[0]+RS,-353)
SPOTS,PERF_TEARS,CHIPS=9,4,3
LINER_SCREWS=[(-57,181),(106,173),(-54,42),(111,-77),(-56,-138),(87,-178),(-54,-277),(-53,-427),(118,-424)]
TRIM_CENTRE=b.GATE_SPLICE+.5

def mm(p):
    return tuple(.001*v for v in p)
def name(s):
    return 'GATE_'+('II_' if idle else 'I_')+s
def obj(s,data,p=(0,0,0),parent=None):
    ob=bpy.data.objects.new(name(s),data)
    col.objects.link(ob)
    ob.parent=parent or root
    ob.location=mm(p)
    return ob

def mesh(s,vs,fs,m,p=(0,0,0),pa=None,bev=0):
    # Identical washers, bolts and collars in each chamber share a mesh.
    sig=None
    if len(vs)<512 and len(fs)<512:
        sig=(idle,s,m,tuple(vs),tuple(fs))
    me=cache.get(sig)
    if me is None:
        me=bpy.data.meshes.new(name(s))
        me.from_pydata([mm(v) for v in vs],[],fs)
        me.materials.append(m)
        if sig is not None:cache[sig]=me
    ob=obj(s,me,p,pa)
    if bev:
        mod=ob.modifiers.new('rolled edges','BEVEL')
        mod.width=.001*bev
        mod.segments=2 if not idle else 1
        mod.harden_normals=True
    return ob

def box(s,p,d,m,bev=.35,rot=0,pa=None):
    v=[(x*d[0]*.5,y*d[1]*.5,z*d[2]*.5) for z in (-1,1) for y in (-1,1) for x in (-1,1)]
    f=[(0,2,3,1),(4,5,7,6),(0,1,5,4),(1,3,7,5),(3,2,6,7),(2,0,4,6)]
    o=mesh(s,v,f,m,p,pa,bev)
    o.rotation_euler.x=rot
    return o

def turned(s,axis,profile,m,pa=None,n=40,by_angle=0):
    # Stations (x, radius), from bottom to top of an axial section. Front cap last.
    if idle:n=min(n,24)
    vs=[]; fs=[]
    for x,r in profile:
        vs.extend((x,r*cos(TWO*j/n),r*sin(TWO*j/n)) for j in range(n))
    for i in range(len(profile)-1):
        for j in range(n):
            a=i*n+j; h=i*n+(j+1)%n
            fs.append((a,h,h+n,a+n))
    fs+=[tuple(reversed(range(n))),tuple(range(len(vs)-n,len(vs)))]
    o=mesh(s,vs,fs,m,(0,*axis),pa)
    for face in o.data.polygons[:-2]:face.use_smooth=True
    for j in range(len(profile)):
        if j==0 or j==len(profile)-1 or abs(profile[j][0]-profile[j-1][0])<.01 or abs(profile[j][0]-profile[j+1][0])<.01:
            for k in range(n):
                edge_ids.add((n*j+k,n*j+(k+1)%n))
    for e in o.data.edges:
        a,h=e.vertices
        if (a,h) in edge_ids or (h,a) in edge_ids:e.use_edge_sharp=True
    edge_ids.clear()
    if by_angle:o.rotation_euler.y=by_angle
    return o
edge_ids=set()
def disk(s,axis,x1,x2,r,m,pa=None,n=40,edge=.25):
    e=min(edge,(x2-x1)*.44,r*.3)
    return turned(s,axis,[(x1,r-e),(x1+e,r),(x2-e,r),(x2,r-e)],m,pa,n)
def add(c,r,t):
    return c[0]+r*cos(t),c[1]+r*sin(t)
def vec(a,b):
    return (b[0]-a[0],b[1]-a[1])
def tangent(c,d,r):
    dy,dz=vec(c,d)
    return atan2(dz,dy)+math.copysign(1,r)*acos(abs(r)/hypot(dy,dz))
def key(owner,attr,items,axis=-1,linear=True):
    for f,v in items:
        if axis<0:setattr(owner,attr,v)
        else:getattr(owner,attr)[axis]=v
        owner.keyframe_insert(attr,index=axis,frame=f)
    ac=owner.id_data.animation_data.action
    if linear:
        for k in ac.fcurves[-1].keyframe_points:k.interpolation='LINEAR'
    b.story(ac)
def mat(s,c,met=0,r=.4,bright=0):
    m=bpy.data.materials.new('GATE_'+('EMIT_' if bright else '')+s)
    m.diffuse_color=(*c,1)
    m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    for inp,v in [('Base Color',(*c,1)),('Roughness',r),('Metallic',met)]:p.inputs[inp].default_value=v
    if bright:
        p.inputs['Emission Color'].default_value=(*c,1)
        p.inputs['Emission Strength'].default_value=bright
        m.cycles.emission_sampling='NONE'
    return m
def finishes():
    global aged_pad,cream,iron,black,nickel,gold,steel,rubber,red,bakelite,nylon,silver,oily,slit,bulb,edge
    cream=mat('porcelain',(.483,.425,.30),.08,.36)
    iron=mat('grey iron',(.082,.092,.091),.56,.36)
    black=mat('blued',(.025,.026,.029),.68,.27)
    nickel=mat('machined',(.48,.485,.445),.86,.245)
    gold=mat('phosphor bronze',(.43,.246,.092),.84,.32)
    steel=mat('ground steel',(.196,.218,.228),.88,.29)
    rubber=mat('phenolic',(.019,.015,.012),0,.39)
    red=mat('index',(.49,.032,.011),.23,.44)
    bakelite=mat('bakelite',(.035,.021,.016),.09,.245)
    aged_pad=mat('amber pressure wheel',(.218,.15,.071),.03,.33)
    nylon=mat('nylon',(.38,.309,.214),0,.30)
    silver=mat('polish',(.58,.52,.45),.89,.185)
    oily=mat('old oil',(.079,.037,.007),.24,.29)
    slit=mat('reader_I',(1,.395,.142),0,.37,READER_BRIGHTNESS)
    bulb=mat('thread_I',(1,.516,.203),0,.38,BULB_BRIGHTNESS)
    edge=mat('cut acetate',(.42,.267,.119),.20,.21)

def path():
    """Construct an arc-length lookup. Returns path in Y,Z, sprocket phases and slit angle."""
    p=[ENTRY]
    phases={}
    def arc(c,r,a,h):
        p.append(add(c,r,a))
        phases[c]=(a,len(p)-1)
        p.extend(add(c,r,t) for t in np.linspace(a,h,201)[1:])
    def curve(b,c,d):
        a=p[-1]
        for t in np.linspace(0,1,201)[1:]:
            u=1-t
            p.append(tuple(u**3*x+3*u*u*t*y+3*u*t*t*z+t**3*w for x,y,z,w in zip(a,b,c,d)))
    arc(FEED,R,0,-pi)
    rr=(FEED[0]-R)/2
    arch=((b.WHITE-b.PASS_ENTRY)*F-ENTRY[1]+2*FEED[1]-pi*(rr+R))/2
    arc((rr,arch),rr,0,pi)
    ig=len(p);p.append((0,0))
    a=-.57
    arc(INTER,RI,0,a)
    y,z=p[-1]
    curve((y-36,z+36/tan(a)),(HOLD[0]-R,-134),(HOLD[0]-R,HOLD[1]))
    phi=tangent(HOLD,DRUM,R+DR)
    arc(HOLD,R,pi,phi)
    beta=tangent(DRUM,CONSTANT,-DR-RS)
    arc(DRUM,DR,pi+phi,TWO+beta)
    a=-.3; end=2.1
    arc(CONSTANT,RS,pi+beta,a)
    y,z=p[-1]; q=add(LAST,RS,end)
    curve((y+12*tan(a),z-12),(q[0]+26,q[1]-26/tan(end)),q)
    arc(LAST,RS,end,pi)
    p.append(EXIT)
    p=np.array(p)
    s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
    s-=s[ig]
    slitangle=pi+phi+((b.READER-b.WHITE)*F-s[phases[DRUM][1]])/DR
    return s,p,{pos:(ang,s[i]) for pos,(ang,i) in phases.items()},slitangle

# Motion sampled around each integer. The optical frame boundary is at half-integers.
# 19 mm has then passed through the mechanism, so the next identical punched cell takes
# over during the shutter closure. This deforms the strip even with short motion blur.
DRAWDOWN=((-0.5,-.5),(-.453,-.19),(-.375,0),(-.25,0),(-.125,0),(0,0),
          (.125,0),(.25,0),(.375,0),(.453,.19),(.5,.5))
def smooth(x):
    x=np.clip(x,0,1)
    return x*x*(3-2*x)
def map_strip(s,p,t,x,wall,advance=0,step=0):
    # Inextensible to first order. Upper and lower half-loops exchange slack.
    lag=F*(advance-step)
    arch=smooth((t+174)/94)
    slack=smooth((t-62)/104)
    station=t+(advance*F-lag*arch*(1-slack))*np.clip(np.minimum(t-s[0],s[-1]-t)/24,0,1)
    y,z=[np.interp(station,s,v) for v in p.T]
    dy,dz=[np.interp(station+.05,s,v)-np.interp(station-.05,s,v) for v in p.T]
    norm=np.hypot(dy,dz)
    dy/=norm; dz/=norm
    up=smooth((t+173)/52)*smooth((-t-52)/62)
    low=smooth((t-62)/54)*smooth((166-t)/51)
    z+=(up+low)*lag*.5
    # Residual curl from storage is released only between guides.
    envelope=smooth((station+173)/52)*smooth((-station-40)/45)
    yr=(x/(W/2))
    relief=wall+envelope*(yr**4*(.39+.117*np.sin(t*.29))+.125*yr*np.cos(t*.151))
    z-=dy*relief
    y+=dz*relief
    return np.stack([x+X,y,z],1)

def advance_web(o,s,p,v,x,t,wall):
    for j,(u,step) in enumerate(DRAWDOWN):
        if u==0:continue
        points=map_strip(s,p,t,x,wall,u,step)
        sk=o.shape_key_add(name='phase %+.3f'%u,from_mix=False)
        sk.data.foreach_set('co',np.asarray(points*.001,dtype='f').ravel())
        # A single repeatable cycle. The subframe ramp is never sampled during picture dwell.
        items=[(1+(du*31/32 if abs(du)==.5 else du),float(k==j))
               for k,(du,w) in enumerate(DRAWDOWN)]
        items.append((1+items[0][0],items[0][1]))
        key(sk,'value',items)
        fc=sk.id_data.animation_data.action.fcurves[-1]
        assert fc.keyframe_points[-1].co.x-fc.keyframe_points[0].co.x==1.0
        fc.modifiers.new('CYCLES')
    # Slightly different tension at each successive dwell. The two bends breathe together.
    amp=np.sin(np.clip((-t-34)/138,0,1)*pi)**1.46
    lower=np.sin(np.clip((t-62)/104,0,1)*pi)**1.41
    for j,(dx,dy,dz) in enumerate(((.14*amp,.49*amp,2.34*amp+2.35*lower),
                                  (.31*amp,(1.34+.32*x/(W/2))*amp+.95*lower,-.43*amp),
                                  (-.12*amp,.58*amp*np.cos(t*.064),.57*amp*np.sin(t*.052)))):
        sk=o.shape_key_add(name=['loop slack','gate flutter','torsion'][j],from_mix=False)
        sk.slider_min=-1
        sk.data.foreach_set('co',np.asarray((v+np.stack([dx,dy,dz],1))*.001,dtype='f').ravel())
        key(sk,'value',((g,.53*sin(g*(1.09+j)+j)+.28*sin(.34*g+.32*j)+.17*sin(2.935*g+j)) for g in range(0,521)),linear=False)

    if not idle:
        span=smooth((t+168)/51)*smooth((-t-39)/46)
        for j in range(2):
            # A low wave comes off the reel edge, out of step with the
            # pull-down. The free arch can move, the bearings stay fixed.
            wave=.252*span*(x/(W/2))**3*np.cos(.175*t+j*pi/2)
            pts=map_strip(s,p,t,x,wall+wave)
            sk=o.shape_key_add(name='edge wave %d'%j,from_mix=False)
            sk.slider_min=-1
            sk.data.foreach_set('co',np.asarray(pts*.001,dtype='f').ravel())
            key(sk,'value',((g,sin(.846*g+.51*cos(.27*g)+j*pi/2)) for g in range(0,521)),linear=False)

def torn_perfs(o,s,p,x,t,wall):
    # Four damaged corners travelling with the taped joint, entering and leaving the macro field.
    damage=[(-.125,1,1,.465),(-.375,1,-1,.193),(.125,-1,1,.38),(.375,1,1,.31)]
    for g in range(b.GATE_SPLICE-10,b.GATE_SPLICE-1):
        d=np.zeros_like(t);w=np.zeros_like(t);u=np.zeros_like(x)
        for delta,side,corner,depth in damage[:PERF_TEARS]:
            pos=F*(g-TRIM_CENTRE-delta)
            # Draw out the load-bearing corner by a few tenths of a millimetre.
            a=np.clip(1-abs(x-side*PERF-corner*1.14)/.67,0,1)
            c=np.clip(1-abs(t-pos+.946)/.30,0,1)
            stretch=a*c*depth
            d-=stretch*1.25;u+=corner*stretch*.245;w+=stretch*.177
        # A 51 micron scrim swells at the butt joint. Curvature stiffens locally
        # so the glint jumps slightly as the repair goes over the arch.
        seam=(g-TRIM_CENTRE)*F
        distance=np.abs(t-seam-.03492*x+.08)
        band=smooth((9.63-distance)*3.34)
        tape=.051*band + .055*np.exp(-(distance/1.12)**2)
        tape+=.035*band*np.sin(.96*x+.31*t)**2
        if -149<seam<-91:
            tape+=.24*band*np.exp(-((seam+116)/18)**2)
        pts=map_strip(s,p,t+d,x+u,wall+w+tape)
        sk=o.shape_key_add(name='split perforation %03d'%g,from_mix=False)
        sk.data.foreach_set('co',np.asarray(pts*.001,dtype='f').ravel())
        key(sk,'value',[(g-.51,0),(g-.49,1),(g+.49,1),(g+.51,0)])

def web(s,p,material):
    # Pierced web, KS rounded rectangular holes with a genuine 0.155 mm die-cut rim.
    rows=[]
    for j in range(math.floor(s[0]/P),1+math.floor(s[-1]/P)):
        t=P*(j+.5)
        level=7 if not idle and -250<t<-39 else (2 if not idle else 1)
        rows.append((j*P,PW/2-PR,0))
        if level>2:rows.append((j*P+.61,PW/2-PR,0))
        for sign in [-1,1]:
            for i in (range(level+1) if sign<0 else reversed(range(level+1))):
                ang=i*pi/(2*level)
                rows.append((t+sign*(PH/2-PR+PR*cos(ang)),PW/2-PR+PR*sin(ang),sign if i==0 else 0))
            if sign<0 and level>2:rows.append((t,PW/2,0))
        if level>2:rows.append(((j+1)*P-.61,PW/2-PR,0))
    rows=[(s[0],PW/2-PR,0)]+[v for v in rows if s[0]+1e-4<v[0]<s[-1]-1e-4]+[(s[-1],PW/2-PR,0)]
    params=[];fs=[];rims=[]
    openhole=False
    for j,(t,w,tog) in enumerate(rows):
        cols=[-W/2,-PERF-w,-PERF+w,-11,-7,-3,1,5,8,10.5,12.1,PERF-w,PERF+w,W/2]
        n=len(cols)
        for x in cols:
            params.append((t,x,-T/2))
        if j:
            h=(j-1)*n
            for i in range(n-1):
                a=h+i
                if openhole and i in (1,n-3):continue
                fs.append((a,a+1,a+n+1,a+n))
            rims.extend([(h,h+n),(h+n-1,h+2*n-1)])
            if openhole:
                for i in (1,2,n-3,n-2):rims.append((h+i,h+i+n))
            if tog:
                for i in (1,n-3):rims.append((h+n+i,h+n+i+1))
        if tog:openhole=tog<0
    mainfaces=len(fs)
    # Wall vertices separate from the gelatin so each gets its own normal.
    rim={}
    for ia,ib in rims:
        for ix in (ia,ib):
            if ix not in rim:
                i0=len(params)
                t,x,_=params[ix]
                # Roll the entry and exit lips of the actual die cut. The
                # punch leaves a narrow bright edge and a darker shear wall.
                if not idle and -248<t<-39:
                    if abs(x)>W/2-.01:
                        dx,dt=math.copysign(1,x),0.
                    else:
                        dx=x-math.copysign(PERF,x)
                        dt=t-P*(.5+math.floor(t/P))
                        dx=np.clip(dx,-PW/2+PR,PW/2-PR)-dx
                        dt=np.clip(dt,-PH/2+PR,PH/2-PR)-dt
                        size=hypot(dx,dt) or 1
                        dx/=size;dt/=size
                    w=.029+.006*sin(18.8*t+4*x)+.004*sin(28*x)
                    params.extend([(t,x,-T/2),(t+w*dt,x+w*dx,-.043),
                                    (t+.89*w*dt,x+.89*w*dx,.047),(t,x,T/2)])
                else:
                    params.extend([(t,x,-T/2),(t,x,T/2)])
                rim[ix]=list(range(i0,len(params)))
        a,h=rim[ia],rim[ib]
        def at(i,n):return i[round(n*(len(i)-1)/steps)]
        steps=max(len(a),len(h))-1
        for j in range(steps):
            fs.append(tuple(dict.fromkeys((at(a,j),at(h,j),at(h,j+1),at(a,j+1)))))
    t,x,wall=np.array(params).T
    vs=map_strip(s,p,t,x,wall)
    uv=np.stack((x/W+.5,-t/F),1)
    o=mesh('positive | KS 1870',vs,fs,material)
    me=o.data
    layer=me.uv_layers.new(name='travel')
    idx=np.empty(len(me.loops),dtype='i')
    me.loops.foreach_get('vertex_index',idx)
    layer.data.foreach_set('uv',np.asarray(uv,dtype='f')[idx].ravel())
    me.polygons.foreach_set('use_smooth',np.arange(len(fs))<mainfaces)
    me.attributes.new('punched','FLOAT','FACE').data.foreach_set('value',np.asarray(np.arange(len(fs))>=mainfaces,dtype='f'))
    if idle:return o
    o.shape_key_add(name='Rest')
    advance_web(o,s,p,vs,x,t,wall)
    torn_perfs(o,s,p,x,t,wall)
    me.shape_keys.name=name('shiver')
    # No keyed hide_render. Keep the web in the dependency graph through
    # shot changes and saved-file reloads. The material trims all ray types
    # at the travelling film end, past the last guide by PASS_EXIT.
    o.hide_render=False
    return o

def print_stock(plates):
    import region_gate_print as lab
    m=mat(('II' if idle else 'I')+' positive • acetate and dyed gelatin',(.19,.09,.022),0,.26)
    nt=m.node_tree; N,L=nt.nodes,nt.links
    def setin(socket,v):
        if isinstance(v,(int,float,tuple)):socket.default_value=v
        else:L.new(v,socket)
    def node(kind,*inputs):
        n=N.new('ShaderNode'+kind)
        for i,arg in enumerate(inputs):
            if arg is not None:setin(n.inputs[i],arg)
        return n
    def op(code,a,c=0,cl=False):
        n=node('Math',a,c)
        n.operation=code;n.use_clamp=cl
        return n.outputs[0]
    def add(a,c):return op('ADD',a,c)
    def mul(a,c):return op('MULTIPLY',a,c)
    def sub(a,c):return op('SUBTRACT',a,c)
    def mix(f,a,c):return node('MixRGB',f,a,c).outputs[0]
    def tint(a,c):
        n=node('MixRGB',1,a,c);n.blend_type='MULTIPLY'
        return n.outputs[0]
    def pair(x,y):return node('CombineXYZ',x,y).outputs[0]
    def tex(i,x,y,mode='REPEAT'):
        n=node('TexImage',pair(x,y));n.image=plates[i];n.extension=mode
        n.label=n.image.name
        return n.outputs[0]
    def sep(rgb):return node('SeparateXYZ',rgb).outputs[:]
    def ring(a,h):return op('LESS_THAN',op('ABSOLUTE',a),h)
    x,s,_=sep(node('TexCoord').outputs['UV'])
    clk=node('Value');clk.label='Global 24 fps • four pitches'
    clock=clk.outputs[0]
    clock.default_value=0
    if not idle:
        key(clock,'default_value',[(0,0),(721,721)])
        clock.default_value=1
    q=add(s,op('FLOOR',add(clock,.5)))
    fr=op('FLOOR',add(q,.5))
    v=op('FRACT',add(q,.5))
    emulsion=tex(0,x,mul(add(q,.5),1/lab.LENGTH))
    density,worn,window=sep(emulsion)
    # A 22.2 x 14.94 mm contact print. Leave the framing above and below the 1.85 mask.
    xx=add(mul(sub(x,.5),W),X)
    yy=mul(sub(v,.5),F)
    # Slight loss of register at the repair. The edge printing and sound
    # stay tied to the holes, the picture line jumps just over a quarter mm.
    if not idle:
        newcut=ring(sub(fr,b.GATE_SPLICE+1),.5)
        yy=add(yy,mul(newcut,.294))
        xx=add(xx,mul(newcut,.097))

    u=op('ADD',mul(xx,1/22.45),.50,True)
    h=op('ADD',mul(yy,1/15.12),.5,True)
    if idle:
        picture=tex(2,u,mul(add(h,1),.5),'EXTEND')
    else:
        nx,ny=lab.ATLAS
        cell=op('FLOORED_MODULO',fr,nx*ny)
        ix=op('FLOORED_MODULO',cell,nx)
        iy=op('FLOOR',mul(cell,1/nx))
        picture=tex(1,mul(add(u,ix),1/nx),mul(add(h,iy),1/ny),'EXTEND')
        # Cue sits at lower left, as seen through the lamp side. Silver-white leader at the cut.
        cues=add(ring(sub(fr,b.CUE1+1.5),2),ring(sub(fr,b.CUE2+1.5),2))
        cx=add(xx,9.125);cy=add(yy,3.8)
        cue=mul(cues,ring(sub(add(mul(cx,cx),mul(cy,cy)),1.32),.376))
        picture=mix(cue,picture,(.76,.72,.68,1))
        picture=mix(op('GREATER_THAN',fr,b.PICTURE_END-.5),picture,(.018,.012,.009,1))
        picture=mix(ring(sub(fr,b.END_FLASH),.5),picture,tex(2,u,mul(h,.5),'EXTEND'))
        tail=op('GREATER_THAN',fr,466.5)
        picture=mix(tail,picture,(.82,.69,.56,1))
        density=mix(tail,density,(.85,.87,.91,1))
    # Perforation rebate has only a thin residual amber stain. Dark silver in the track.
    # Slight cyan cast of the redeveloped edge. Dye stain is stronger on the margins.
    clearcoat=mix(ring(sub(xx,12.4),1.435),(.91,.650,.372,1),(.61,.77,.683,1))
    base=mix(window,clearcoat,picture)
    # More dye at an oblique angle. Film stock carries the lamp colour in
    # its thin unexposed edges, and a little retained silver under the dye.
    geo=node('NewGeometry')
    facing=node('LayerWeight').outputs['Facing']
    stockrim=op('GREATER_THAN',op('ABSOLUTE',sub(x,.5)),.362)
    value=tint(base,density)
    value=tint(value,mix(facing,(1.,1.,1.,1),(.68,.53,.404,1)))
    value=mix(worn,value,(1,.953,.70,1))
    # Die edge wall takes light off-axis.
    a=node('Attribute');a.attribute_name='punched'
    wall=a.outputs[2]
    grain,dust,nap=sep(tex(4,x,mul(add(q,.5),.2)))
    die=mix(grain,(.114,.057,.026,1),(.952,.823,.586,1))
    value=mix(wall,value,die)
    tape=foam=scar=0.
    if not idle:
        scar,foam,tape=sep(tex(3,x,add(mul(sub(q,TRIM_CENTRE),1/lab.GLUE_RANGE),.5),'CLIP'))
        value=mix(tape,value,tint(value,(.94,.815,.581,1)))
        value=mix(scar,value,(.096,.051,.016,1))
        value=mix(foam,value,(.95,.823,.627,1))
    # Glossy base toward the lens. Duller gelatin facing the lamp.
    r=add(add(.048,mul(geo.outputs['Backfacing'],.064)),mul(.145,grain))
    r=add(r,mul(worn,.369))
    # Faint silver contact line along the edge of the redeveloped track.
    shoulder=ring(sub(xx,13.70),.141)
    r=add(r,mul(shoulder,-.052))
    value=mix(mul(shoulder,.132),value,(.46,.49,.462,1))
    # Retained dye has a shallow positive relief. Fine road dust smothers
    # the specular even outside the patch of high optical density.
    stria=sub(nap,.5)
    r=op('MAXIMUM',.066,add(r,add(mul(wall,-.034),mul(stria,.29))))
    r=add(r,mul(dust,.46))
    value=tint(value,add(1.,add(mul(stria,.399),mul(sub(grain,.5),.29))))
    value=mix(dust,value,(.013,.006,.003,1))
    relief=add(add(mul(grain,.063),mul(density,-.122)),mul(worn,-.40))
    relief=add(relief,add(mul(stria,.127),mul(dust,.744)))
    if not idle:
        r=add(mix(tape,r,(.089,.089,.089,1)),add(mul(foam,.35),mul(scar,.22)))
        relief=add(relief,add(mul(tape,.95),mul(foam,.74)))
    height=node('Bump');height.inputs['Distance'].default_value=.000047
    height.inputs['Strength'].default_value=.68
    setin(height.inputs['Height'],relief)
    p=N.get('Principled BSDF')
    setin(p.inputs['Roughness'],r)
    setin(p.inputs['Base Color'],tint(value,(.101,.093,.092,1)))
    setin(p.inputs['Normal'],height.outputs[0])
    p.inputs['IOR'].default_value=1.486
    # Two terms of diffuse and directional transmission, no glass ray stack.
    scatter=node('BsdfTranslucent',value)
    clear=node('BsdfTransparent',value)
    direct=add(.451,mul(stockrim,.19))
    direct=add(direct,mul(worn,-.26))
    through=node('MixShader',direct,scatter.outputs[0],clear.outputs[0])
    sheet=node('AddShader',p.outputs[0],through.outputs[0]).outputs[0]
    if not idle:
        trail=op('GREATER_THAN',add(q,mul(sub(x,.5),.021)),b.WHITE-.32)
        sheet=node('MixShader',trail,sheet,node('BsdfTransparent').outputs[0]).outputs[0]
    L.new(sheet,N.get('Material Output').inputs[0])
    layout(nt)
    return m

def layout(nt):
    # Lay out by upstream distance, leaving room for each image and its channels.
    layers={}; ys={}
    def walk(n,d):
        if layers.get(n,-1)>=d:return
        layers[n]=d
        for i in n.inputs:
            if i.is_linked:walk(i.links[0].from_node,d+1)
    walk(nt.nodes.get('Material Output'),0)
    for n,d in layers.items():
        n.location=(-d*265,ys.get(d,0))
        ys[d]=n.location.y-(654 if n.type=='BSDF_PRINCIPLED' else 352)

def metal_grain(m,pitch,amount,colour=False,lathe=False):
    """Variable polish in object coordinates so the finish moves with the shaft."""
    nt=m.node_tree; N,L=nt.nodes,nt.links
    def wire(o,i):L.new(o,i)
    p=N.get('Principled BSDF')
    coord=N.new('ShaderNodeTexCoord').outputs['Object']
    def noise(scale,detail):
        n=N.new('ShaderNodeTexNoise')
        wire(coord,n.inputs[0]);n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        return n.outputs['Fac']
    def calc(code,a,c):
        n=N.new('ShaderNodeMath');n.operation=code
        for i,v in enumerate((a,c)):
            if isinstance(v,(int,float)):n.inputs[i].default_value=v
            else:wire(v,n.inputs[i])
        return n.outputs[0]
    patina=noise(93,4)
    fine=noise(pitch,2.4)
    cut=fine
    if lathe:
        n=N.new('ShaderNodeTexWave')
        n.wave_type='RINGS';n.rings_direction='X';n.inputs['Scale'].default_value=2580.
        n.inputs['Distortion'].default_value=.4
        n.inputs['Detail Scale'].default_value=2.9
        wire(coord,n.inputs[0])
        cut=calc('ADD',fine,calc('MULTIPLY',n.outputs[0],.45))
    r=p.inputs['Roughness']
    wire(calc('ADD',r.default_value-amount,calc('MULTIPLY',amount,calc('ADD',patina,cut))),r)
    if colour:
        n=N.new('ShaderNodeMixRGB');wire(patina,n.inputs[0])
        c=tuple(m.diffuse_color[:3])
        n.inputs[1].default_value=tuple(x*.70 for x in c)+(1,)
        n.inputs[2].default_value=tuple(x*1.24 for x in c)+(1,)
        wire(n.outputs[0],p.inputs[0])
    n=N.new('ShaderNodeBump')
    n.inputs['Strength'].default_value=.28
    n.inputs['Distance'].default_value=.000039 if not lathe else .000011
    wire(cut,n.inputs['Height']);wire(n.outputs[0],p.inputs['Normal'])
    layout(nt)

def surface_detail():
    for m in (steel,silver,nickel,gold):
        metal_grain(m,2250,.17,True,True)
    for m in (black,iron,bakelite,nylon,aged_pad,cream):
        metal_grain(m,1320,.18,m!=cream)

def arc_mark(title,c,r,a,h,x,width,m,pa=None,breakup=0,n=34):
    """An uneven crescent left by a tool, or a broken lathe reflection."""
    v=[];f=[]
    for j in range(n+1):
        ang=a+(h-a)*j/n
        radius=r+rng.uniform(-.18,.18)*width*breakup
        w=.5*width*(1+(rng.uniform(-.55,.45)-abs(2*j/n-1)**4*.47)*breakup)
        for z in (radius-w,radius+w):
            v.append((x,*add(c,z,ang)))
        if j:
            k=2*j
            f.append((k-2,k-1,k+1,k))
    return mesh(title,v,f,m,pa=pa)

def stain(title,centre,x,size,m,pa=None,tilt=0,n=19):
    v=[(x,*centre)];f=[]
    for i in range(n):
        a=TWO*i/n
        r=rng.uniform(.6,1.23)
        u=cos(a)*size[0]*r;w=sin(a)*size[1]*r
        v.append((x,centre[0]+u*cos(tilt)-w*sin(tilt),centre[1]+u*sin(tilt)+w*cos(tilt)))
        f.append((0,i+1,1+(i+1)%n))
    return mesh(title,v,f,m,pa=pa)

def knurl(c,x,length,r,mt,pa=None,dense=False):
    # Two intersecting diagonal cuts leave low diamonds, wear on their tips.
    n=22 if idle else (42 if dense else 32)
    rows=6 if idle else (13 if dense else 9)
    v=[];f=[]
    for j in range(rows+1):
        xx=x+j*length/rows
        for i in range(n*2):
            a=TWO*i/(2*n)
            rad=r-(.33 if (i+j)%2 else 0)
            v.append((xx,*add(c,rad,a)))
    for j in range(rows):
        for i in range(2*n):
            k=j*n*2+i;h=j*n*2+(i+1)%(2*n)
            off=n*2
            if (i+j)%2:f.extend([(k,h,h+off),(k,h+off,k+off)])
            else:f.extend([(k,h,k+off),(h,h+off,k+off)])
    return mesh('diamond knurl',v,f,mt,pa=pa)

def slotted(title,c,x,r,mt,pa=None,angle=None):
    # Raised slotted heads. A dark trough under the two half faces catches reflections.
    if angle is None:angle=rng.uniform(-pi,pi)
    disk(title+' • seat',c,x-1.03,x-.48,r,black,pa,n=32)
    v=[];f=[]
    n=10 if idle else 17
    for sign in (0,pi):
        a=len(v)
        for depth,rr,bevel in ((-.52,r,.103),(-.175,r,.103),(0,r-.22,.139)):
            for u in range(n+1):
                t=sign+angle+bevel+(pi-2*bevel)*u/n
                v.append((x+depth,*add(c,rr,t)))
        off=n+1
        for j in range(2):
            for u in range(off):
                i=a+off*j+u;h=a+off*j+(u+1)%off
                f.append((i,h,h+off,i+off))
        f.append(tuple(range(a+off*2,a+off*3)))
    return mesh(title,v,f,mt,pa=pa)

def boss(c,r,x,h,m,pa=None):
    return turned('bushed socket',c,[(x,r*.94),(x+.43,r),(x+h*.76,r),(x+h*.94,r*.91),(x+h,r*.81)],m,pa,48)

def head_wear(c,r,rotor,rootang,hero):
    O=(0,0)
    if c==INTER:
        for j in range(4):
            a=pi*j/2-rootang
            box('locator',(22.37,*add(O,r*.716,a)),(.13,r*.24,.86),red,.028,a,rotor)
        return
    if not hero:
        disk('timing dimple',add(O,r*.69,.84),22.27,22.4,1.24,black,rotor,n=18)
        return
    # An old crescent and a single witness nick run once around in six pictures.
    disk('balance recess',add(O,12.23,.337),22.28,22.42,1.41,steel,rotor,n=28)
    disk('balance pocket',add(O,12.23,.337),22.4,22.47,1.11,black,rotor,n=28)
    for z in range(12):
        arc_mark('draw lines',O,9.89+z*.53,rng.uniform(-.1,.08),TWO-.12,22.334,rng.uniform(.036,.122),silver if z%2 else steel,rotor,.48,96)
    arc_mark('flat spot',O,16.86,3.16,3.82,22.575,1.03,iron,rotor,.71)
    for k in range(9):
        arc_mark('flat scrape',O,rng.uniform(16.48,17.15),3.18+k*.03,3.81+rng.uniform(-.06,.09),22.59+.002*k,rng.uniform(.04,.16),silver if k%3 else oily,rotor,.87)
    stain('rub',add(O,12.73,3.71),22.443,(2.5,1.05),oily,rotor,1.85)
    box('witness',(22.46,*add(O,13.44,3.68)),(.1,4.8,1.22),nylon,.037,3.75,rotor)
    for j in range(12):
        stain('corrosion',add(O,rng.uniform(10.,14.9),rng.uniform(3.46,3.92)),22.504+.002*j,(rng.uniform(.08,.28),.22),iron,rotor,.65,n=8)

def cog_teeth(rotor,count,r,hero):
    v=[];f=[]
    for j in range(count):
        a=TWO*j/count
        for u in (-1,1):
            offset=len(v)
            taper=1+(.056*sin(j*83.+u*6.17) if hero else 0)
            for rr,w,h in ((r-.4,1.045,.75),(r+.62,.935,.56),(r+1.18,.69,.32),(r+1.31,.54,.23)):
                if rr>r+.88:
                    w*=taper
                    h*=taper
                for i,k in ((-1,-1),(-1,1),(1,1),(1,-1)):
                    v.append((X+u*PERF+i*w,cos(a)*rr-sin(a)*k*h,sin(a)*rr+cos(a)*k*h))
            for t in range(3):
                for i in range(4):
                    j0=offset+t*4+i; j1=offset+t*4+(i+1)%4
                    f.append((j0,j1,j1+4,j0+4))
            f.append(tuple(range(offset+12,offset+16)))
    return mesh('polished teeth',v,f,nickel,pa=rotor,bev=.063 if hero else 0)

def drive(c,count,s,phase,hero=False):
    r=count*P/TWO
    sense=1 if c==LAST else -1
    rootang=phase[0]+sense*(P/2-phase[1])/r
    rootang=math.remainder(rootang,TWO/count)
    disk('plinth',c,-43,-27,r+4,iron,n=48)
    disk('bearing',c,-29,-21,r+1,gold)
    disk('stub',c,-23,0,7,black)
    rotor=obj(s,None,(0,*c))
    rotor.rotation_euler.x=rootang
    if not idle:
        rate=sense*TWO*4/count
        if c==INTER:
            timing=[(g+u,rootang+rate*(g+off)) for g in range(-1,722) for u,off in ((.375,0),(.453,.19),(.5,.5),(.547,.81),(.625,1))]
        else:timing=[(0,rootang),(722,rootang+rate*722)]
        key(rotor,'rotation_euler',timing,0)
    O=(0,0)
    n=112 if hero else 48
    disk('shaft',O,-22,20,r*.60,steel,rotor,n)
    for x in (X-PERF,X+PERF):
        turned('flanged wheel',O,[(x-3.3,r-.47),(x-2.95,r-T/2),(x+2.96,r-T/2),(x+3.32,r-.46)],steel,rotor,n)
    cog_teeth(rotor,count,r,hero)
    turned('face',O,[(19,r-1.1),(19.45,r-.46),(22.05,r-.46),(22.55,r-1),(22.55,r-1.8),(22.31,r-2.13),(22.31,r*.52),(22.56,r*.49)],nickel,rotor,n)
    disk('oil ring',O,22.5,23.3,r*.46,black,rotor,n)
    disk('hub',O,23,26,r*.38,gold if c!=INTER else nickel,rotor,n)
    disk('cap',O,25.8,27.5,r*.32,steel,rotor,6)
    box('screw slot',(27.51,0,0),(.03,r*.46,.8),black,.009,.58,rotor)
    head_wear(c,r,rotor,rootang,hero)
    if hero:worn_feed(rotor,r)
    return rotor

def free_tire(q,tag,radius,sign,drop,phase):
    # A light pressure wheel follows the stock, then rolls out under
    # bearing drag. Shorter rundown than the massive flywheel on the reader.
    carrier=obj(tag,None,(0,*q))
    def spin(g):
        travel=min(g,drop)+6.91*(1-exp(-max(0,g-drop)/6.91))
        return phase+sign*F/radius*travel
    keys=[0,drop]+[drop+n for n in range(1,38,2)]+[drop+44,drop+60,725]
    key(carrier,'rotation_euler',[(g,spin(g)) for g in keys],0)
    return carrier

def roller_deposits(x,r,offset,carrier,coating,seed):
    """Scored rolling faces just outside the tooth relief and low grease
    films beside the shoulder. All marks rotate with the tire."""
    rr=random.Random(seed)
    centre=(0.,0.)
    for j in range(2):
        a=rr.uniform(-pi,pi)
        arc_mark('tire witness',centre,r-.78-j*.28,a,a+rr.uniform(1.8,4.71),x+offset+.009+j*.003,
                 .097 if j else .22,coating,carrier,.75,45)
    a=rr.uniform(-pi,pi)
    arc_mark('tire smear',centre,r-1.04,a,a+.67,x+offset+.02,.78,oily,carrier,.97,20)
    for j in range(6):
        t=rr.gauss(a+.36,.46)
        stain('emulsion on shoulder',add(centre,r-rr.uniform(.66,1.73),t),
              x+offset+.027+j*.002,(rr.uniform(.06,.26),rr.uniform(.085,.41)),
              black if j%3 else oily,carrier,t,n=9)

def worn_feed(rotor,r):
    # Sockets for a pin spanner. The first carries more of the load. The
    # outer lip is burnished by contact with the pad during lacing.
    o=(0.,0.)
    for j,ang in enumerate((.337,.337+pi)):
        where=add(o,12.23,ang)
        if j:
            disk('spanner mouth',where,22.295,22.409,1.56,steel,rotor,n=36,edge=.037)
            disk('spanner recess',where,22.394,22.433,1.165,black,rotor,n=36,edge=.012)
        arc_mark('spanner bruise',where,1.411,ang+.63,ang+2.76,22.469,.30,silver,rotor,.9)
        for k in range(13):
            stain('burr',add(where,rng.uniform(1.27,1.96),rng.gauss(ang+1.52,.53)),
                  22.475+k*.002,(rng.uniform(.05,.24),rng.uniform(.15,.37)),
                  oily if k%3 else nickel,rotor,ang+.77,n=8)
    for j in range(16):
        a=rng.gauss(2.29,.63)
        arc_mark('stained track',o,r-rng.uniform(1.36,1.74),a,a+rng.uniform(.14,1.29),
                 22.557+j*.0008,rng.uniform(.072,.249),oily if j%4 else steel,rotor,.9,31)
    # A broken oil crescent around the pressed bronze bush.
    for j in range(3):
        a=.9+j*1.77
        arc_mark('bead of oil',o,9.97,a,a+rng.uniform(.8,1.9),22.352+j*.008,
                 rng.uniform(.44,.77),oily,rotor,.93,52)
    for k in range(28):
        a=rng.gauss(1.14,.32)
        stain('dried lubricant',add(o,10+rng.uniform(.07,1.85),a),22.388+.001*k,
              (rng.uniform(.06,.54),rng.uniform(.13,.41)),iron if k%5 else oily,rotor,a,n=8)
    # Outer chamfer rubbed near the slot. Raked nicks at the wrench flats.
    for j in range(6):
        a=j*pi/3
        for k in range(4):
            stain('tool scar',add(o,rng.uniform(4.75,5.4),a+rng.uniform(-.11,.11)),
                  27.506+k*.002,(rng.uniform(.08,.41),.082),silver if k%3 else black,rotor,a+.38,n=6)
    # A very thin groove on the film side of the hub, with two bright
    # machined shoulders. Catches a highlight close to the peeling strip.
    for x in (X-PERF,X+PERF):
        for sign in (-1,1):
            disk('work ring',o,x+sign*2.54-.13,x+sign*2.54+.13,r-.066,
                 silver if sign==1 else black,rotor,n=96,edge=.047)
    # Chips collect under each tooth, in bands where the pad cannot clean.
    for j in range(FEED_TEETH):
        ang=TWO*j/FEED_TEETH
        for side in (-1,1):
            x0=X+side*PERF
            t=rng.uniform(-.12,.10)+ang
            for z in range(2):
                pt=add(o,r-.073,t+z*.012)
                box('tooth root oil',(x0+rng.choice([-1,1])*rng.uniform(1.16,1.56),*pt),
                    (rng.uniform(.09,.42),.052,rng.uniform(.11,.38)),
                    oily if j%4 else iron,0,t,rotor)

def outlet_residue():
    # Debris stays on the sill after the tail is gone. Keep the spring
    # rollers in REELS free of our geometry.
    rr=random.Random(2472)
    for j in range(36):
        x=rr.uniform(8,33)
        y=rr.choice((rr.uniform(64,85),rr.uniform(104,117)))
        rad=rr.uniform(.16,.68)
        v=[(x+rr.uniform(.61,1.24)*rad*cos(a),y+rad*.68*sin(a),-445.387+rr.uniform(-.05,.12))
           for a in np.linspace(0,TWO,8)[:-1]]
        v.append((x,y,-445.38+rad*.47))
        mesh('shavings in throat',v,[(i,(i+1)%7,7) for i in range(7)],oily if j%3 else iron)

def pad(c,r,a):
    yz=add(c,r+7.03,a)
    disk('pivot',yz,-30,31,3.82,steel)
    parent=None
    if not idle:
        drop={FEED:471,HOLD:490,CONSTANT:506}[c]
        parent=free_tire(yz,'pressure roller',6.8,1,drop,1.26+a)
    # Relief in the pad leaves clearance for the middle of each tooth.
    for x in (X-PERF,X+PERF):
        profile=[(-3.19,6.41),(-2.96,6.80),(-1.66,6.80),(-1.48,6.59),(-1.48,5.20),(1.48,5.2),(1.48,6.59),(1.66,6.80),(2.96,6.80),(3.19,6.41)]
        q=(0,0) if parent else yz
        turned('two film clearance',q,[(x+u,v) for u,v in profile],nylon if a>-.9 else aged_pad,parent,n=64 if c==FEED else 32)
        if parent:
            roller_deposits(x,6.8,3.19,parent,aged_pad if a>-.9 else nylon,int(51*a+x))
            # Fine witness line in the groove left by the loaded film edge.
            disk('pressure track',q,x+2.22,x+2.46,6.809,aged_pad,parent,n=60,edge=.026)
            if c==FEED:
                arc_mark('contact polish',q,5.37,-.77,1.35,x+3.244,.31,nylon,parent,.73,44)
    disk('bush',yz,-25,-17,4.4,black)
    disk('bush',yz,18.6,23.6,4.6,gold)
    disk('keeper',yz,28,31,6.3,black)
    if c==FEED:
        turned('lacing spindle',yz,[(31,5.46),(32.82,5.79),(33.1,4.8),(44.5,4.82),(44.92,4.62)],steel,n=64)
        knurl(yz,33.1,11.25,5.15,bakelite,dense=True)
        disk('button',yz,44.39,45.96,4.64,nickel,n=64)
        slotted('jack',yz,46.26,3.44,steel,angle=a+.052)
    else:
        disk('stud',yz,31,34,4.9,nickel)
        slotted('stud cap',yz,34.57,3.1,steel)
    return yz

def link(s,a,h,x,width,depth,m):
    dy,dz=vec(a,h)
    return box(s,(x,a[0]+dy/2,a[1]+dz/2),(depth,hypot(dy,dz)+width,width),m,min(width,depth)*.27,atan2(dz,dy))

def pad_pairs():
    for c,r,p1,p2,anchor in [(FEED,R,-.83,-2.25,(102,79)),(HOLD,R,1.77,.39,(93,-131)),(CONSTANT,RS,1.48,.21,(100,-229))]:
        a=pad(c,r,p1)
        h=pad(c,r,p2)
        disk('fulcrum',anchor,-43,30,7.3,iron)
        disk('hinge',anchor,27,33,5.6,nickel)
        slotted('pin',anchor,33.41,3.7,steel)
        near=min((a,h), key=lambda z:math.dist(z,anchor))
        for x in (26.65,-24.1):
            link('roller fork',a,h,x,9.5,3.5,iron)
            link('lift',near,anchor,x,10.6,3.6,iron)
        disk('spring bush',anchor,15,24,8.1,steel)
        for k in range(3):
            disk('spring coil',anchor,15.9+k*2,17.55+k*2,9.4,gold)
        disk('tappet mount',anchor,-41,-31,12.6,cream)
        link('finger lever',anchor,(anchor[0]+18,anchor[1]+14),24,6.78,8,steel)
        disk('finger lever end',(anchor[0]+18,anchor[1]+14),18.7,30,5.2,nylon)
    # Fixed registration bracket over the Geneva shaft.
    link('registration bracket',(-42,-59),(-27,-55),24,7,4,iron)
    disk('register stalk',(-42,-59),-42,28,5.4,iron)
    slotted('lock',(-42,-59),28.33,4,nickel)
    box('fixed index',(24,-RI-16,-55),(4.3,7,7),iron,1)
    box('rubbed red',(26.22,-RI-14.6,-55),(.16,2.3,.79),red,.047)
    box('rubbed red',(26.22,-RI-17,-55),(.16,1.5,.61),red,.04)
    if not idle:
        for j in range(6):
            stain('broken paint',(-RI-rng.uniform(14,18),-55+rng.uniform(-.3,.3)),26.32+.003*j,(.17,.15),steel,n=7)

def throat():
    # The cast carrier retains a small focus tube leading into HEAD's barrel at +60.
    case=obj('tube datum',None)
    case.rotation_euler.z=pi/2
    turned('black bell',(0,0),[(15.5,16),(18,17),(29,20),(36,20),(43,23.2),(43.5,24.8),(57,25),(59.98,23)],black,case,80)
    disk('lens keeper',(0,0),37.1,58,26.41,gold,case,80)
    for y in (37,44,51):
        disk('fine focus thread',(0,0),y,y+1.5,26.78,steel,case,64)
    disk('sight',(0,0),15.3,16.4,12.32,iron,case)
    link('trap rib',(7,36),(7,-36),25,11,6,cream)
    for z in (-30,30):
        disk('trap cap',(7,z),26,31,5.06,nickel)
        slotted('trap cap screw',(7,z),31.33,3.57,black)
    # Shoe spring behind the lever. Five engraved tension stops.
    for k in range(5):
        a=.09+k*.398
        box('score',(28.1,*add((8,-23),10.7,a)),(.16,2.13,.56),black,.069,a)
    box('catch guide',(-29.5,-5,2),(25,36,88),iron,4)
    for z in (-28,22):
        disk('hinge pin',(-16,z),-37,-16,6,silver)
    for k in range(2):
        box('spring leaf',(25.87,-12.77-k*3,1),(1.08,2.31,47),steel,.38)
    disk('shoe hinge',(-11,0),23,27,5.4,gold)
    slotted('spring set',(-11,0),27.63,3.7,steel)

def trap():
    for y,depth,mt in [(-10.7,20.8,iron),(7.9,15.3,cream)]:
        for sign in (-1,1):
            box('trap cheek',(X+sign*19,y,2),(10,depth,78),mt,1.9)
            box('bridge',(X,y,sign*24),(30,depth,28),mt,1.4)
            box('pressure rail',(X+sign*16.4,math.copysign(.44,y),0),(1.85,.67,79),nickel,.2)
    for sign in [-1,1]:
        box('aperture rail',(sign*(b.APERTURE[0]*500+1.9),-.74,0),(3.8,1.11,25),black,.09)
        box('mask',(0,-.74,sign*(b.APERTURE[1]*500+3.45)),(21,1.11,6.90),black,.09)
        c=(-11,sign*30)
        disk('lock',c,24,34,5.3,steel)
        disk('rim',c,31,32.7,7.33,silver)
        disk('thumb',c,32,41,6.98,steel)
        knurl(c,32.4,8.4,7.36,nickel)
        disk('thumb face',c,40.7,41.53,7.07,nickel)
        slotted('thumb lock',c,41.98,3.7,iron)
    link('tension',(9,-23),(33,-50),34,5.8,5.8,nickel)
    turned('throw',(33,-50),[(29,4.4),(31,6.8),(36,7.7),(42,7.4),(44,6),(45,4),(45.6,2.3)],bakelite)
    arc_mark('thumb polish',(33,-50),4.91,2.4,4.4,44.9,.87,gold,breakup=.93)
    disk('cam',(9,-23),21,38,6,steel)
    slotted('tension lock',(9,-23),38.4,4.6,nickel)
    throat()
    if not idle:
        for j in range(SPOTS):
            x=rng.choice([-14.9,17.52]);z=rng.uniform(-36,37)
            box('emulsion chip',(x,-.29,z),(.22,.18,rng.uniform(.21,.73)),oily,.044,rng.uniform(-.21,.21))
        # A loose curved hair at the aperture edge. Fine enough to be soft in projection.
        cd=bpy.data.curves.new(name('hair at aperture'),'CURVE')
        cd.dimensions='3D';cd.bevel_depth=.000027;cd.bevel_resolution=2
        spline=cd.splines.new('BEZIER')
        points=[(-11,-1.4,6.7),(-9.95,-1.32,5.35),(-9.5,-1.26,5.17),(-9.3,-1.26,5.36)]
        spline.bezier_points.add(len(points)-1)
        for p,c in zip(spline.bezier_points,points):
            p.co=mm(c);p.handle_left_type='AUTO';p.handle_right_type='AUTO'
        cd.materials.append(rubber);obj('trapped hair',cd)

def service_wear():
    # Grease collects just inside the bottom return and around the removable shoe.
    # Break its boundary up in the same enamel, using actual millimetres on the casting.
    enamel=cream.copy();enamel.name='GATE_fired liner • lower return'
    nt=enamel.node_tree; N,L=nt.nodes,nt.links
    p=N.get('Principled BSDF')
    coord=N.new('ShaderNodeTexCoord')
    xyz=N.new('ShaderNodeSeparateXYZ')
    L.new(coord.outputs['Object'],xyz.inputs[0])
    def fun(code,a,c,cl=False):
        n=N.new('ShaderNodeMath');n.operation=code;n.use_clamp=cl
        for i,src in enumerate((a,c)):
            if isinstance(src,(int,float)):n.inputs[i].default_value=src
            else:L.new(src,n.inputs[i])
        return n.outputs[0]
    y=xyz.outputs[1];z=xyz.outputs[2]
    def noise(scale):
        n=N.new('ShaderNodeTexNoise')
        L.new(coord.outputs['Object'],n.inputs[0])
        n.inputs['Scale'].default_value=scale;n.inputs['Detail'].default_value=3.5
        return n.outputs[0]
    blot=noise(112)
    soot=noise(872)
    pigment=fun('ADD',blot,soot)
    pigment=fun('SUBTRACT',fun('MULTIPLY',pigment,1.4),.81,True)
    sill=fun('SUBTRACT',-.127,z)
    dist=fun('SUBTRACT',y,.065)
    guide=fun('SUBTRACT',1,fun('MULTIPLY',fun('ABSOLUTE',dist,0),38),True)
    fall=fun('ADD',fun('MULTIPLY',sill,53),fun('MULTIPLY',guide,.68),True)
    mix=N.new('ShaderNodeMixRGB')
    L.new(fun('MULTIPLY',pigment,fall),mix.inputs[0])
    mix.inputs[1].default_value=cream.diffuse_color
    mix.inputs[2].default_value=(.067,.037,.008,1)
    L.new(mix.outputs[0],p.inputs[0]);layout(nt)
    return enamel

def chute_wear():
    if idle:return
    # Chipped front lip, scattered flakes, and polished tool marks about the lip screws.
    for j in (7,8):
        c=LINER_SCREWS[j]
        for k in range(3):
            arc_mark('driver skid',c,rng.uniform(6.6,8.1),2.21+.35*k,4.26+.1*k,
                     -40.109+.005*k,rng.uniform(.071,.239),steel if k==2 else nylon,breakup=1.)
    for j in range(24):
        x=rng.choices([71,-61,110,44],[4,3,2,1])[0]+rng.gauss(0,4.9)
        n=stain('burnished lip',(x,-447.56-rng.random()*3.57),34.015+.0011*j,(rng.uniform(.53,2.53),rng.uniform(.09,.44)),iron if j%5==0 else nylon,tilt=rng.uniform(-.34,.41))
    v=[];f=[]
    for j in range(162):
        uy=rng.choice([75,72,66,-56,-43,109,121])+rng.gauss(0,6)
        if 83<uy<104:continue
        zz=-445.093
        xx=rng.uniform(-37,29)
        r=rng.uniform(.12,.48)
        n=len(v)
        v.extend([(xx,uy,zz+r*.38),(xx-r,uy-r*.19,zz-.03),(xx+.8*r,uy-r,zz-.04),(xx+.42*r,uy+.86*r,zz-.03)])
        f.extend([(n,n+1,n+2),(n,n+2,n+3),(n,n+3,n+1)])
    mesh('flaked emulsion in shoe',v,f,rubber)
    # Slotted screws on a folded-over stainless lip. A small area of newer metal.
    for y in (75,113):
        box('lip facing',(34.46,y,-450.32),(1.47,19,8.87),steel,.75)
        turn=rng.uniform(-pi,pi)
        slotted('shoe retainer',(y,-450.32),35.96,3.25,nickel if y==75 else steel,angle=turn if y==75 else 1.14)
        arc_mark('skid',(y,-450.32),3.8,.8,1.85,35.21,.29,iron,breakup=.92,n=13)

def panel():
    chute_wear()
    # Raised split pressure casting. Recess extends under both moving sprocket arms.
    for l,h in [(-159,199),(-454,-161)]:
        box('enamel',(-42.49,32,(l+h)/2),(4.58,211,h-l),service_wear() if l<-200 and not idle else cream,2.4)
        for y in (-69,134):
            box('rolled edge',(-38,y,(l+h)/2),(12,9,h-l-1),cream,3.7)
        for z in (l+4,h-4):
            box('rolled edge',(-37,32,z),(13,204,8),cream,3.6)
    # Bearing bosses and reinforcing webs.
    for c,r in [(FEED,29),(HOLD,28),(INTER,22),(DRUM,34),(CONSTANT,22),(LAST,21)]:
        boss(c,r,-43,10.3,cream)
        disk('oil seal',c,-35,-32,r*.834,black)
        for a in (-1.11,1.02,pi):
            q=add(c,r-.1,a)
            disk('boss lug',q,-41,-33,6.83,cream,n=24)
            disk('blind washer',q,-34,-32.27,4.39,iron,n=24)
            slotted('stud',q,-31.55,3.18,steel)
    for c,d in [(LAST,(130,-306)),(HOLD,(81,-153)),(DRUM,(11,-166)),(FEED,(111,113))]:
        link('rib',c,d,-37.6,14,9,cream)
    for j,(y,z) in enumerate(LINER_SCREWS):
        disk('countersink',(y,z),-41,-39.6,5.66,iron,n=28)
        slotted('flathead',(y,z),-38.71,4.38,steel if j%3 else nickel)
        if not idle and j in (1,6,7)[:CHIPS]:
            arc_mark('chipped enamel',(y,z),5.87,3.22,4.83,-40.156,1.67,iron,breakup=1,n=18)
            for u in range(5):
                stain('chip',add((y,z),rng.uniform(6.2,7.37),rng.uniform(3.1,5.44)),-40.148+u*.002,(.39,.72),black,n=6)
    for c in (INTER,LAST):
        if not idle:
            y,z=c
            for j in range(27):
                fall=rng.uniform(19,39)
                stain('grease',(y+rng.gauss(0,2.4),z-fall),-40.165+j*.002,(rng.uniform(.06,.63),rng.uniform(.12,2.67)),oily if j%9==0 else nylon,tilt=-.037)
    # Slotted bridge at the head joint, outgoing and return guides.
    for y,half in ((-29,40),(89,49)):
        box('joint flange',(-5.35,y,-160),(78.7,half*2,7),cream,2.6)
    for x in (28,-33):
        box('web', (x,26,-160),(11,37,6),cream,1.35)
    for y in (4,62):
        box('clamp', (29,y,-160),(13,14,18),steel,1.26)
        slotted('bridge clamp',(y,-160),36,4.11,nickel)
    for y,width in ((8,154),(121,36)):
        box('chute flange',(-4,y,-450),(76,width,9.8),cream,1.66)
    for x in (27,-29):
        box('chute wear strip',(x,94,-450),(7,36,7.8),steel,1.2)
    for z,y in ((ENTRY[1]-9,ENTRY[0]),(EXIT[1]+15,EXIT[0])):
        for sign in (-1,1):
            q=(y+sign*6.96,z)
            disk('guide stud',q,-41,24,3.74,steel)
            carrier=None
            if not idle:carrier=free_tire(q,'throat spool',6.72,sign,517 if z<0 else 463,z*.1)
            c0=(0,0) if carrier else q
            for x in (X-14.48,X+14.48):
                disk('guide',c0,x-3.55,x+3.55,6.72,bakelite if sign<0 else rubber,carrier,n=48)
                if carrier:
                    roller_deposits(x,6.72,3.55,carrier,steel,int(x+z))
                    disk('roller wear',c0,x-1.31,x+1.43,6.73,black,carrier,n=48,edge=.063)
                    arc_mark('roller plating',c0,6.21,.36,2.63,x+3.57,.38,nickel,carrier,.63)
            if carrier:
                arc_mark('oil in recess',q,4.45,3.64,5.43,25.019,.74,oily,breakup=.91)
            disk('cap washer',q,22,25,5.6,nickel,n=32)
            slotted('axis',q,25.65,3.5,steel)
        link('guide bridge',(y-7,z),(y+7,z),21,12,3,iron)

def reader(angle):
    rotor=obj('scanner',None,(0,*DRUM))
    disk('collar',DRUM,-43,-25,28,iron)
    disk('tire',(0,0),-26,11.03,DR-T/2,steel,rotor,64)
    disk('fly',(0,0),11,22,DR-6,black,rotor,60)
    disk('cap',(0,0),12,24,8,nickel,rotor)
    disk('grub',(8,5),22,23,2,gold,rotor)
    if not idle:
        def coast(g):
            release=b.READER+2
            return min(g,release)+28*(1-exp(-max(0,g-release)/28))
        key(rotor,'rotation_euler',[(g,F/DR*coast(g)) for g in [0]+list(range(503,725,4))],0)
    box('exciter',(-2,*add(DRUM,48,angle)),(62,32,39),iron,4,angle)
    box('pickup',(13,*add(DRUM,28,angle)),(10,10,9),black,.6,angle)
    box('slit',(12.4,*add(DRUM,22.91,angle)),(3,.3,.08),black if idle else slit,.02,angle)
    disk('window',add(DRUM,45,angle),28,30,6,black)
    disk('telltale',add(DRUM,45,angle),30,30.4,4,nylon if idle else slit)
def lamp_shield(c):
    """Shallow, open, rolled brass spill shield on the socket. Keep light off the rear baffle."""
    v=[];f=[]
    n=48
    for x,r in [(-38,9.8),(-33,10.7),(-24,12.05),(-23.42,12.43),(-23.38,12.94),(-23.93,13.32),(-24.65,12.95),(-33,11.5),(-38,10.6)]:
        for i in range(n+1):
            a=1.83+2.33*i/n
            v.append((x,*add(c,r,a)))
    for j in range(8):
        for i in range(n):
            h=j*(n+1)+i
            f.append((h,h+1,h+n+2,h+n+1))
    o=mesh('rolled deflector',v,f,steel)
    for face in o.data.polygons:face.use_smooth=True

def pipe(title,points,r,mt):
    cd=bpy.data.curves.new(name(title),'CURVE')
    cd.dimensions='3D';cd.bevel_depth=r*.001;cd.bevel_resolution=2
    cd.resolution_u=8
    spline=cd.splines.new('BEZIER')
    spline.bezier_points.add(len(points)-1)
    for p,c in zip(spline.bezier_points,points):
        p.co=mm(c);p.handle_left_type='AUTO';p.handle_right_type='AUTO'
    cd.materials.append(mt)
    return obj(title,cd)

def cast_block(title,outline,x1,x2,mt,bevel):
    # Closed, contoured foundry section in the backplate.
    if sum((b[0]-a[0])*(b[1]+a[1]) for a,b in zip(outline,outline[1:]+outline[:1]))>0:outline=outline[::-1]
    n=len(outline)
    v=[(x,y,z) for x in (x1,x2) for y,z in outline]
    f=[tuple(reversed(range(n))),tuple(range(n,2*n))]
    for i in range(n):
        k=(i+1)%n
        f.append((i,k,k+n,i+n))
    return mesh(title,v,f,mt,bev=bevel)

def lower_carriage():
    """The exciter lamp sits on a removable cast support with the feed through its base."""
    outline=[(-65,-187),(-37,-183),(-23,-194),(-35,-216),(-18,-242),
             (18,-248),(32,-271),(91,-272),(96,-303),(86,-313),(50,-312),
             (24,-341),(-20,-340),(-37,-324),(-63,-318)]
    cast_block('soundhead foot',outline,-43,-31,cream,4.53)
    box('service hatch',(-29,-.6,-298),(8,97,50),iron,3.7)
    box('socket board',(-24.5,-.7,-298),(3,91,44),black,1.43)
    for j in range(4):
        c=(-40 if j%2 else 39,-282 if j<2 else -314)
        slotted('service',c,-22,3.32,nickel)
    # Two pin connections and drooping rubber cable below the lamp.
    for j in range(2):
        c=(-23+j*28,-298)
        disk('ceramic bushing',c,-24,-15,11.4,nylon)
        disk('locknut',c,-16,-10.3,8.93,gold,n=6)
        disk('binding post',c,-11,1,6.46,bakelite)
        disk('cord grip',c,-2,3.2,4.66,steel)
    pipe('lamp cord',[(0,-23,-298),(13,-23,-298),(18,-26,-315),(15,-36,-326),(9,-50,-316),(5,-53,-283),(5,-45,-241)],2.63,rubber)
    pipe('cell lead',[(2,5,-298),(14,6,-298),(19,12,-283),(20,11,-257),(19,2,-248),(9,-13,-241),(10,-19,-227)],2.2,bakelite)
    box('lead cleat',(4,-54,-283),(11,8,14),steel,1.19)
    box('alignment shelf',(-14,-46,-260),(48,32,10),cream,3)
    disk('lock pin',(-48,-260),9,14,5.4,gold)
    for j in (-1,1):
        box('chassis foot',(-31,-44+j*9,-247),(21,8,37),iron,3.32)
    # Lower speed sprocket has two independent keeper pins, outside the image track.
    for ang in (2.37,3.12):
        q=add(LAST,RS+5.36,ang)
        disk('runner',q,-38,23,2.65,steel,n=24)
        for x in (X-16.41,X+16.41):
            disk('keeper collar',q,x-.84,x+.84,5.02,nylon,n=24)
        disk('keeper spindle',q,20,26,4.16,black,n=24)
        slotted('keeper spindle end',q,26.56,3.16,nickel)
    link('shoe',add(LAST,RS+5.36,2.37),add(LAST,RS+5.36,3.12),21,7.9,2.62,steel)
    # Cast tension quadrant, tension adjuster and throttle stops.
    outline=[(-53,-348),(29,-348),(38,-359),(35,-385),(18,-410),(-28,-412),(-55,-394)]
    cast_block('take-up regulator',outline,-42,-30,iron,4.55)
    boss((-10,-372),24,-36,16,steel)
    disk('thrust washer',(-10,-372),-22,-16,19.31,gold)
    disk('tension screw',(-10,-372),-18,-4,13.77,black)
    knurl((-10,-372),-16,10.8,14.17,black)
    disk('thrust cap',(-10,-372),-6,-3,12.42,steel)
    slotted('key',(-10,-372),-2.2,5.6,nickel)
    for j in range(7):
        a=.61+j*.336
        q=add((-10,-372),21.34,a)
        box('stroke',(-19.86,*q),(.39,2.7,.831),nylon if j!=4 else red,.15,a)
    for c in ((24,-359),(-44,-352),(-35,-395),(9,-402)):
        disk('seat',c,-32,-29,4.63,black)
        slotted('chassis nut',c,-28.42,3.61,nickel)
    # Retaining clips and a sprung lateral guide at scanner entry.
    q=add(DRUM,30.3,2.473)
    disk('guide shaft',q,-42,29,3.8,steel)
    for x in (X-15.96,X+15.96):
        disk('edge tire',q,x-1.52,x+1.52,8.09,nylon)
    disk('guide cap',q,27,32,6.89,steel)
    slotted('guide screw',q,32.6,4.8,nickel)
    link('guide lever',q,(-37,-176),26,9.1,3.2,steel)
    disk('guide trunnion',(-37,-176),-41,29,7,iron)
    slotted('trunnion',(-37,-176),29.77,4.21,gold)

def upper_carriage():
    # Dark crescent relief to the rear of the wall, raised edge flanges and stand-offs.
    cast_block('rear seal',[(-68,182),(-54,182),(-48,151),(-45,77),(-37,56),(-20,50),
                        (-23,-29),(-31,-60),(-47,-73),(-62,-82),(-68,-67)],-42,-31,iron,4.74)
    box('fire shield',(-20,-55,3),(43,31,95),black,5.6)
    box('shield outer',(-3,-55,3),(14,29,87),iron,3.86)
    for z in (-36,43):
        slotted('baffle pin',(-55,z),4.43,4.3,nickel)
    # Lens throat's back support, relieved for the opening of the shoe.
    cast_block('focus seat',[(25,30),(33,47),(53,44),(59,32),(59,-30),
        (39,-51),(31,-41),(25,-31)],-43,-20.2,cream,3.35)
    for z in (-31,32):
        disk('focus boss',(41,z),-28,1,8.07,cream)
        disk('focus lock',(41,z),.34,6,5,steel,n=6)
    disk('axial spring',(-42,-113),-42,-32,25,cream)
    disk('bearing blind',(-42,-113),-33,-29,17.2,iron)
    disk('oil cap',(-42,-113),-30,-25,12.4,black)
    slotted('oil plug',(-42,-113),-24.44,8.4,gold)
    # Brushed hard stops for the aperture housing. Keep the lacing path laterally open.
    for z in (-24,24):
        disk('stop',(-30,z),-33,-9,8.6,steel)
        slotted('stop dog',(-30,z),-8.4,5.36,nickel)
    # True-size bulged chamber at the entrance with a replaceable dark wear shoe.
    for y in (ENTRY[0]-21,ENTRY[0]+21):
        box('entry shoe',(-28,y,181),(26,12.88,32),cream,4.4)
        disk('hinged shoe',(y,181),-25,-11,7.45,iron)
        slotted('hinge stud',(y,181),-10,4.13,nickel)
    box('crown',(-24,ENTRY[0],173),(15,42,8.2),iron,2.13)
    pipe('lamp earth',[(-35,27,106),(-37,24,130),(-34,26,159),(-32,23,172),(-36,14,174)],1.7,rubber)
    disk('lamp gland',(14,174),-43,-35,5.2,iron)
    disk('lamp lug',(14,174),-36,-34.6,3.2,gold)

def threadlamp():
    # Recessed pilot just above and behind the descending leg, in an open socket
    # drilled through the upper round boss. No reflector overhang on the film side.
    c=(31,102)
    lamp_shield(c)
    disk('socket',c,-43,-33,8.75,bakelite)
    disk('bayonet',c,-34,-30.9,6.6,gold)
    disk('bayonet lip',c,-32,-30.66,7.6,steel)
    pear=[(-31.6,4.3),(-30.5,4.39),(-29.9,4.64),(-29,5.1)]
    pear.extend([(-25.85+6.205*sin(a),5.69*cos(a)) for a in np.linspace(-.42,1.54,27)])
    ob=turned('thread lamp',c,pear,nylon if idle else bulb,n=80)
    ob.visible_shadow=False
    ob.visible_diffuse=False
    if not idle:
        s='GATE_LAMP_thread_I'
        d=bpy.data.lights.new(s,'POINT')
        d.energy=THREAD_WATTS;d.color=(1,.467,.216);d.shadow_soft_size=.0056
        d.cycles.max_bounces=2
        light=obj('lamp',d,(-25,*c));light.name=s

def inspection():
    """Oiler cover set into the liner, just beyond the free bend.
    Matt enamel around the oil ports, worn zinc and a yellowed gasket.
    """
    if idle:return
    # Shallow cast lid with its original rounded corners and a gasket seam.
    stamp=mat('dull brass plate',(.282,.207,.119),.53,.424)
    gasket=mat('compressed fibre',(.139,.098,.062),.01,.56)
    old=mat('sunken enamel',(.365,.318,.245),.052,.48)
    grime=mat('oil and emulsion dust',(.135,.093,.051),.05,.57)
    metal_grain(old,1127,.11,True)
    metal_grain(stamp,2203,.152,True)
    rr=random.Random(516)
    def lid(y0,z0,y1,z1,r,a,h,mt):
        shape=[]
        for j,(y,z) in enumerate(((y1-r,z1-r),(y0+r,z1-r),(y0+r,z0+r),(y1-r,z0+r))):
            for k in range(10):
                shape.append(add((y,z),r,pi*.5*(j+k/9)))
        return cast_block('inspection cover',shape,a,h,mt,.31)
    lid(-37.92,56.68,13.92,126.91,7.04,-40.43,-39.84,gasket)
    lid(-37.28,57.29,13.26,126.28,6.38,-40.06,-38.26,old)
    # Five screws. Three greyed by years of oil and two newer replacements.
    for j,c in enumerate(((-31,63.4),(-31.3,119.9),(-11.7,121.08),(7.31,119.97),(6.71,63.51))):
        disk('sealing washer',c,-38.65,-38.04,3.28 if j!=3 else 3.61,gasket,n=36,edge=.13)
        slot=rng.uniform(-pi,pi)
        if j==3:slot=-.671
        slotted('oil cover screw',c,-37.16,2.24+rr.uniform(-.13,.22),nickel if j in (1,4) else steel,angle=slot)
        arc_mark('screw lip',c,3.25,3.46,5.65,-38.022,.4,steel,breakup=.78,n=21)
        if j>1:
            for k in range(6):
                ang=rr.uniform(2.82,5.78)
                stain('driver chip',add(c,rr.uniform(3.32,4.29),ang),-38.241+k*.001,
                      (rr.uniform(.21,1.24),rr.uniform(.16,.51)),iron if k%2 else steel,
                      tilt=ang+rr.uniform(.71,1.92),n=10)
    # The brass lubrication tag sits low on two peened rivets. Its lettering
    # is cut as strokes, with no dependence on a typeface on the farm.
    tag=obj('oil tag',None,(-38.25,-11.68,72.47))
    tag.rotation_euler.x=.02618
    box('brass instruction tag',(.28,0,0),(.714,30.06,11.96),stamp,.325,pa=tag)
    box('old black ink',(.645,-.18,0),(.041,20,8.18),gasket,.013,pa=tag)
    for y in (-12.5,12.31):
        turned('rivet',(y,0),[(.43,1.42),(.86,1.54),(1.13,1.13),(1.24,.74)],nickel,tag,24)
    for z in (-2.51,2.51):
        box('stamp rule',(.684,0,z),(.049,16.24,.14),stamp,.01,pa=tag)
    for y in (-4.63,-2.,1.,4.1):
        box('imprint',(.686,y,0),(.052,.54,3.61),nylon,.011,pa=tag)
    for y,z,w in ((-3.33,-1.66,2.53),(-3.33,1.66,2.53),(1.,-1.66,1.41),(1.,1.66,1.41),(5.11,-1.66,2.52)):
        box('imprint',(.686,y,z),(.052,w,.42),nylon,.011,pa=tag)
    # Old oil wicks down from the lower screw. No even noise over the plate.
    for k in range(32):
        z=rr.uniform(6,32)
        stain('residue under lamp',(18.8+rr.gauss(0,1.27),94-z),-40.18+.001*k,
              (rr.uniform(.065,.54),rr.uniform(.16,1.66)*(1.-z/42)),
              grime if k%3 else old,tilt=-.052,n=10)
    for j in range(2):
        c=(7.55,119.72)
        arc_mark('screwdriver skid',c,rr.uniform(4.7,7.49),3.87,5.93,-38.23+.002*j,
                 .161,stamp,breakup=.84,n=28)
    # Faint oil freckles on the service cover, most just above the tag
    # or in a short streak beneath the grease-darkened upper screw.
    for k in range(44):
        y,z=rr.choice([(7.7,111.4),(-2.8,81.9),(-10.,115.5)])
        stain('spent oil',(rr.gauss(y,1.44),rr.gauss(z,1.73)),-38.241+.00034*k,
              (rr.uniform(.039,.24),rr.uniform(.087,.54)),stamp if k%6 else grime,
              tilt=rr.uniform(-.54,.27),n=8)
    for k in range(28):
        y=rr.choice((64,82,110,120))+rr.gauss(0,1.72)
        z=rr.choice((-453.3,-447.13))+rr.uniform(-.41,.52)
        stain('nick at chute',(y,z),34.05+k*.001,
              (rr.uniform(.12,1.36),rr.uniform(.06,.44)),iron if k%5 else stamp,
              tilt=rr.uniform(-.33,.63),n=10)
    # Piled yellow dust on the inner sill and the fold of the aperture lever.
    v=[];f=[]
    for j in range(208):
        y=rr.choice([-4.,16.,-28.,5.,74.])+rr.gauss(0,5.5)
        x=rr.uniform(-33.,31.)
        z=-156.53
        if -5<y<41 and x>20:continue
        rad=.061+rr.random()**2*.361
        idx=len(v)
        v.extend([(x,y,z+rad*.83),(x-rad,y-.61*rad,z-.04),
                  (x+.71*rad,y-.43*rad,z-.033),(x+rad*.31,y+rad,z-.05)])
        f.extend([(idx,idx+1,idx+2),(idx,idx+2,idx+3),(idx,idx+3,idx+1)])
    mesh('silt under gate',v,f,grime)
    # Enamel has worn through on both lever pads, leaving a flattened,
    # polished arc facing the operator.
    for c in ((120,93),(111,-117)):
        arc_mark('thumb gloss',c,4.16,.7,3.29,30.013,1.17,stamp,breakup=.84,n=40)
        for j in range(6):
            arc_mark('polished lever',c,rr.uniform(3.96,4.53),1.02+j*.066,rr.uniform(2.1,3.6),
                     30.031+j*.004,rr.uniform(.071,.171),silver if j%3==0 else nickel,breakup=.71,n=20)

def opal_pilot():
    # A warm opal pilot diffuses the filament. The upper glass is
    # browned from use. Keep the practical behind the film.
    n=bulb.node_tree.nodes;l=bulb.node_tree.links
    xyz=n.new('ShaderNodeSeparateXYZ')
    l.new(n.new('ShaderNodeTexCoord').outputs['Generated'],xyz.inputs[0])
    browning=n.new('ShaderNodeValToRGB')
    cr=browning.color_ramp
    cr.elements[0].color=(.85,.327,.11,1)
    cr.elements[1].color=(.681,.193,.061,1)
    cr.elements.new(.48).color=(1,.539,.212,1)
    cr.elements.new(.78).color=(1,.46,.151,1)
    l.new(xyz.outputs['Z'],browning.inputs['Fac'])
    l.new(browning.outputs[0],n.get('Principled BSDF').inputs['Emission Color'])
    layout(bulb.node_tree)

def build():
    global root,idle,col,rng,cache
    cache={}
    rng=random.Random(SEED)
    col=bpy.data.collections.new('GATE')
    bpy.context.scene.collection.children.link(col)
    finishes()
    opal_pilot()
    surface_detail()
    import region_gate_print as lab
    plates=lab.plates()
    s,p,phases,slitangle=path()
    print('GATE thread (mm)',s[0],s[-1],phases,slitangle*180/pi)
    for idle in (False,True):
        root=None
        root=obj('datum',None)
        root.matrix_world=b.MATS[int(idle)]
        panel()
        if not idle:outlet_residue()
        upper_carriage()
        lower_carriage()
        web(s,p,print_stock(plates))
        for c,n,t in [(FEED,FEED_TEETH,'feed'),(HOLD,HOLD_TEETH,'holdback'),(INTER,GENEVA_TEETH,'intermittent'),(CONSTANT,SOUND_TEETH,'pilot'),(LAST,SOUND_TEETH,'tail')]:
            drive(c,n,t,phases[c],not idle and c==FEED)
        pad_pairs()
        trap()
        reader(slitangle)
        threadlamp()
        inspection()
    cache.clear()
