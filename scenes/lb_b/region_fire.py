"""One more portion | coal range. Metres, world XYZ except where parented.
One entry point, build(). Keyed animation at 24 fps, no callbacks.
Sections below follow the physical assemblies. Local RNG streams select wear.
The main controls for the action are VENTS, SLIP, power() and palm_fan().
B.POT_POS is also the hob centre at its contact with the pot. The horizontal
surface is 22 mm lower. The shared ironwork, ear positions and brick courses
are the datum for the absolute metre values used for attached hardware.
"""
from math import pi,tau,sin,cos,exp,sqrt,atan2
import random
import numpy as np
import bpy
from mathutils import Vector, Euler
import base as B
import shared as S
import craft

PREFIX='FIRE_'
SEED=19860918
COALS,FUEL,ASH=38,23,18
BUBBLES,EYES,FLECKS,FOAM=35,23,31,9
SEGMENTS,RINGS=192,53
X,Y,Z=B.POT_POS
F=B.FLOOR
LEVEL=B.STOCK_Z
WEST=-B.HALF_ROOM
O=S.ZERO
# Per-device counts for inexpensive details. Art-directed fixed locations
# are defined with the corresponding builder (hook, lug, burner, etc).
PALM_PLEATS,BRISTLES,FRINGE=37,43,29
PACK_X,PACK_Y=36,54
CONDENSATE,CINDER_GRAINS=173,313
BUBBLE_CLUSTER,SPRAY=4,3
COAL_WATTS,SOFT_RADIUS=5.,.092
SHEET_PAIRS=7
# Sheet junctions and firebox height in world metres.
FLUE_LEVELS=(.681,.892,1.271,1.597,1.937,2.249,2.542)
# Vents are angle, radius, initial burst frame, repeat frames.
VENTS=[(2.04,.184,12,17),(2.32,.165,4,24),(1.55,.190,20,27),
       (-1.95,.189,21,19),(-2.37,.178,9,23),(-1.45,.188,2,16)]

# Unrolled pot, two pixels per vertical mm. Oil runs are angle in radians,
# starting height in mm from pot floor, length and width.
MAP_W,MAP_H=2560,1024
RUNS=[(-1.66,387,255,8.7),(-1.54,390,61,3.2),(-.9,386,143,2.4),
      (-.309,290,211,6.1),(.307,286,158,6.5),(.87,389,104,4),
      (1.62,390,223,7.3),(1.74,385,142,2.1),(2.81,292,113,5),(-2.835,285,237,4.5)]

# Motion of a runback bead as (frame offset, progress, width, elongation).
SLIP=[(-20,0,.02,.4),(-8,.004,.59,.69),(0,.011,.84,1),(6,.102,1,1.52),
                   (12,.172,.96,.9),(16,.18,.89,.81),(21,.368,.81,1.62),
                   (25,.663,.73,2.28),(28,.904,.68,1.63),(33,1,.54,1.23),(46,1.003,.001,.1)]


# Assembly ---------------------------------------------------------------


def build():
    """One shared stove and vessel, one light. LIFE supplies the vapour."""
    global C,root,strands
    strands={}
    C=bpy.data.collections.new('FIRE')
    bpy.context.scene.collection.children.link(C)
    root=S._obj(PREFIX+'hardware',None,O,O,None,C)
    stove=S.stove(position=B.RANGE_POS,prefix=PREFIX+'kiln_',collection=C)
    pot=S.pot(position=B.POT_POS,prefix=PREFIX+'pot_',collection=C)
    firelight()
    pot_form(pot)
    simmer(stock(pot))
    palette()
    brazier(stove)
    dampers()
    hanging_tools()
    flue()
    scuttle()
    kettle()
    pot_finish(pot)
    heat_pad()
    masonry(stove)
    rim_details(pot)
    hob_scars(stove)
    palm_fan()
    wall_history()
    damper()
    matches()
    debris()
    charge_detail()
    hob_collar(stove)
    combine_fasteners()


# Geometry and finishes --------------------------------------------------


def material(n,h,*args,**kw):
    return S._mat(PREFIX+n,h,*args,**kw)


def box(n,m,p,size,b=.002,rot=O,parent=None):
    o=S._box(PREFIX+n,parent or root,m,p,size,b,rot)
    if b: o.modifiers[0].segments=2
    return o


def turn(n,m,p,profile,N=36,rot=O,parent=None,warp=None):
    return S._turn(PREFIX+n,profile,m if isinstance(m,list) else [m],p,rot,parent or root,N=N,warp=warp)


def disc(n,m,p,r,h,rot=O,N=16,parent=None):
    return S._disc(PREFIX+n,parent or root,m,p,r,h,rot,N)


def wire(n,m,pts,r,loop=False,parent=None):
    # Bundle repeated leaves, ties, bristles and hairlines, retaining each
    # strand's own thickness. The parent remains the animation pivot.
    resolution=1 if r>.002 else 0
    key=(n,m,parent or root,resolution)
    if key in strands:
        o=strands[key]
        spline=o.data.splines.new('POLY')
        spline.points.add(len(pts)-1)
        for a,b in zip(spline.points,pts):
            a.co=(*b,1)
            a.radius=r/o.data.bevel_depth
        spline.use_cyclic_u=loop
        return o
    o=S._wire(PREFIX+n,parent or root,m,pts,r,loop)
    o.data.bevel_resolution=resolution
    strands[key]=o
    return o


def bar(n,m,p,q,r,N=12):
    d=Vector(q)-Vector(p)
    return disc(n,m,Vector(p)+d/2,r,d.length,d.to_track_quat('Z','Y').to_euler(),N)


def ring(n,m,p,r,w,rot=O,N=20):
    a=w*.75
    return turn(n,m,p,[(r-w,0),(r-a,-a),(r,-w),(r+a,-a),(r+w,0),(r+a,a),
             (r,w),(r-a,a),(r-w,0)],N,rot)


def bolt(p,rot=O,r=.006,metal=None):
    # Washer, octagonal peened head.
    return turn('bolts',[iron,metal or steel],p,[(0,-r*.3),(r*1.45,-r*.3),(r*1.45,r*.19),
            (r*1.36,r*.3),(r*1.01,r*.3,1),(r,r*.75,1),(r*.81,r*.91,1),(0,r*.95)],8,rot)


class Batch:
    """Join small, static islands by material. Optional low-facet mineral chips."""
    def __init__(self):
        self.v,self.f=[],[]
    def blob(self,p,rad,n=7,l=4,rot=O,noise=0,rng=None):
        matrix=Euler(rot).to_matrix() if rot!=O else None
        def point(x,y,z):
            d=1+rng.uniform(-noise,noise) if noise else 1
            q=(rad[0]*x*d,rad[1]*y*d,rad[2]*z*d)
            if matrix: q=matrix@Vector(q)
            self.v.append((p[0]+q[0],p[1]+q[1],p[2]+q[2]))
        b=len(self.v)
        point(0,0,-1)
        for j in range(1,l):
            t=pi*(j/l-.5)
            for i in range(n):
                a=tau*(i+.16*(j%2))/n
                point(cos(a)*cos(t),sin(a)*cos(t),sin(t))
                k=b+1+(j-1)*n
                h=(i+1)%n
                self.f.append((b,k+h,k+i) if j==1 else (k+i-n,k+h-n,k+h,k+i))
        k=len(self.v)
        point(0,0,1)
        for i in range(n): self.f.append((k-n+i,k-n+(i+1)%n,k))
    def mesh(self,n,m,smooth=False,parent=None):
        return S._mesh(PREFIX+n,self.v,self.f,m,parent=parent or root,col=C,smooth=smooth)


def palette():
    global iron,scale,steel,rust,wood,brass,soot,clinker,ash,tar,coal,baked
    iron=material('pitted iron','#424243',.48,.77,29,.0011,wear='#916040',var=.62)
    steel=material('hand polished steel','#A19F97',.32,.84,44,.00041,(1,1,5),wear='#614331')
    rust=material('flake rust','#884328',.66,.38,22,.0012,wear='#403530',var=.73)
    scale=material('mineral','#C7B69B',.63,.08,81,.0006,wear='#8A7761',var=.46)
    wood=material('scorched handle','#864729',.49,.0,52,.00069,(1,1,.087),wear='#35271F',coat=.17,var=.53)
    brass=material('tarnish','#B18046',.33,.82,17,.00033,wear='#48574C')
    soot=material('oily cinder','#242225',.61,.19,32,.0012,wear='#5C4B41',var=.56)
    clinker=material('slag','#52423D',.77,.22,62,.0018,wear='#989085',var=.63)
    ash=material('ash dust','#968D7E',.91,0,83,.0017,wear='#5B4D45',var=.68)
    tar=material('char','#322D28',.74,.31,23,.002,wear='#5F5040')
    coal=material('anthracite','#2D3036',.37,.52,35,.0015,(1,1,2.5),wear='#4B4F57',var=.53)
    baked=material('fire clay','#995E41',.85,.03,14,.004,wear='#503A34',var=.43)


def combine_fasteners():
    """Collapse the largest homogeneous groups; retain local space under
    the correct parent. No selection or update operators on the rest of the set."""
    batches={}
    kinds={'bolts','hot rivet washer','grip winding','bead','wall hook plate',
           'corner strap','iron trivet tie','sheet bead','last charge','grip band','rail bracket',
           'lash','tool eye','tool crook','lash band','support','catch','hinge pin'}
    for ob in list(C.objects):
        kind=ob.name[len(PREFIX):].split('.')[0]
        if kind not in kinds or ob.type!='MESH' or ob.animation_data:continue
        if ob.modifiers and ob.modifiers[0].type!='BEVEL':continue
        bevel=ob.modifiers[0].width if ob.modifiers else 0
        key=(kind,ob.parent,tuple(ob.data.materials),bevel)
        batches.setdefault(key,[]).append(ob)
    for (name,parent,mats,bevel),obs in batches.items():
        if len(obs)<3: continue
        v,f,ids,smooth=[],[],[],[]
        for ob in obs:
            n=len(v)
            mat=ob.matrix_basis.copy()
            v.extend(mat@p.co for p in ob.data.vertices)
            for p in ob.data.polygons:
                f.append(tuple(n+j for j in p.vertices))
                ids.append(p.material_index)
                smooth.append(p.use_smooth)
            dat=ob.data
            bpy.data.objects.remove(ob,do_unlink=True)
            if not dat.users:bpy.data.meshes.remove(dat)
        ob=S._mesh(PREFIX+name,v,f,mats[0],parent=parent,col=C)
        for mat in mats[1:]:ob.data.materials.append(mat)
        ob.data.polygons.foreach_set('material_index',ids)
        ob.data.polygons.foreach_set('use_smooth',smooth)
        if bevel:
            S._bevel(ob,bevel)
            ob.modifiers[0].segments=2


# Stock and floating food ------------------------------------------------


def stock(vessel):
    m=S.stock(prefix=PREFIX+'golden_')
    # A very small diffuse return from suspended protein, keeping the shared
    # absorption colour and animated oil/ripple shader intact.
    p=craft.principled(m)
    p.inputs['Transmission Weight'].default_value=.905
    p.inputs['Roughness'].default_value=.034
    nt=m.node_tree
    tint=craft._mix_color(nt,.32,craft._source(nt,p.inputs['Base Color']),(.98,.724,.251))
    nt.links.new(tint,p.inputs['Base Color'])
    liquid=craft.liquid(PREFIX+'rolling stock',vessel,LEVEL,m,rise=.0026,reach=.004,
                        segments=SEGMENTS,rings=RINGS,center=(X,Y),collection=C)
    return liquid


def simmer(liquid):
    waves(liquid)
    items=[]
    domes(items)
    aromatics(items)
    fat_and_bones(items)
    froth(items)
    marrow_and_scallion(items)
    foam_banks(items)
    carried(items)


def swell(x,y,t):
    """The same height field displaces the liquid and supports everything on it."""
    sn=np.sin
    rho=np.sqrt(x*x+y*y)
    z=(.00146*sn(46*x+21*y+t*.318)+.0009*sn(109*y-42*x-t*.46+.8*sn(39*x))+
       .00064*sn(137*x+82*y+t*.66)+.00048*sn(187*y+t*.73-48*x)+
       .00055*sn(133*x-55*y-t*.62+.24*sn(t*.3)))
    for a,r,f,period in VENTS:
        dt=(t-f+6)%period-6
        d=np.sqrt((x-r*cos(a))**2+(y-r*sin(a))**2)
        z+=.0138*np.exp(-((dt+1)/3.4)**2-(d/.023)**2)
        z+=.00495*sn((d-.009*dt)*179)*np.exp(-((d-.009*dt)/.018)**2-(d/.061)**2)
    # Broad circulation displaces the whole surface between collapses.
    z+=.00234*sn(54*x-27*y-.258*t+sn(y*21+t*.12))+.00125*sn(103*x+35*y+t*.32)
    return z*np.clip((.216-rho)*108,0,1)


def waves(ob):
    n=1+SEGMENTS*RINGS
    co=np.empty(3*len(ob.data.vertices),dtype='f')
    ob.data.vertices.foreach_get('co',co)
    x,y=co[:3*n:3],co[1:3*n:3]
    ob.shape_key_add(name='rest')
    ob.data.shape_keys.name=PREFIX+'convection'
    for f in range(-1,124,2):
        a=co.copy()
        a[2:3*n:3]+=swell(x,y,f)
        k=ob.shape_key_add(name='swell %03d'%f,from_mix=False)
        k.data.foreach_set('co',a)
        for dt,v in [(-2,0),(0,1),(2,0)]:
            k.value=v
            k.keyframe_insert('value',frame=f+dt)


def carried(items):
    # Vectorise the height field once for all the globs in a frame.
    for f in range(-1,124,2):
        xy=[path(f) for _,path in items]
        xx,yy=np.array(xy).T
        z=swell(xx,yy,f)+LEVEL
        for i,(o,path) in enumerate(items):
            o.location=(X+xx[i],Y+yy[i],z[i])
            o.keyframe_insert('location',frame=f)


def orbit(a,r,rate=.00097,phase=0,da=0,join=70):
    def path(f):
        phi=a+rate*f+.012*sin(f*.13+phase)+da*max(0,1-f/join)
        rad=r+.0036*sin(f*.135+phase)+.0014*sin(.386*f)
        return rad*cos(phi),rad*sin(phi)
    return path


def domes(items):
    rng=random.Random(SEED+20)
    bubble=material('film on bubble','#F0E6D2',.051,.178,coat=.88)
    p=craft.principled(bubble)
    p.inputs['Transmission Weight'].default_value=.59
    p.inputs['IOR'].default_value=1.343
    snap_burst(items,bubble)
    for i in range(BUBBLES):
        a,r,start,period=VENTS[i%len(VENTS)]
        if i<6:
            size=rng.uniform(.0144,.0188)
            path=orbit(a,r,0,i)
        else:
            size=rng.uniform(.0037,.0122)
            period=rng.randint(12,36)
            start=rng.randint(0,period)
            path=orbit(a+rng.uniform(-.25,.25),rng.uniform(.145,.202),.0005,i)
        o=turn('simmer',bubble,O,[(0,-.34),(.84,-.28),(1.1,-.03),(.97,.09),
            (.91,.41),(.72,.71),(.47,.9),(.24,.98),(0,1)],14 if i<6 else 9)
        items.append((o,path))
        for t in range(start-period,145,period):
            s=size*rng.uniform(.74,1.13)
            for dt,v,h in [(-10,.001,.001),(-7,.27,.18),(-3,.74,.61),(0,1,.9),(1,1.13,.13),(2,.001,.001)]:
                o.scale=(s*v,s*v*.92,s*h)
                o.keyframe_insert('scale',frame=t+dt)


def snap_burst(items,bubble):
    """Small domes against a larger boil. An occasional collapse throws a
    satellite drop a few cm into the pot, below LIFE's steam origin."""
    rng=random.Random(SEED+23)
    u=rng.uniform
    for i,(a,r,start,period) in enumerate(VENTS):
        for j in range(BUBBLE_CLUSTER):
            b=Batch()
            b.blob((0,0,-.18),(1,.8,1),10,5,(.05,.14,0),.076,rng)
            o=b.mesh('companion dome',bubble,True)
            phase=start+rng.randint(-3,4)
            path=orbit(a+.081*(-1 if j%2 else 1),r+u(-.009,.003),0,i+j)
            items.append((o,path))
            for f in range(phase-period,141,period):
                s=u(.005,.0096)
                for dt,v,h in [(-7,.001,.001),(-2,.82,.74),(0,1,.96),(1,1,.09),(2,.001,.001)]:
                    o.scale=(s*v,s*v,s*h)
                    o.keyframe_insert('scale',frame=f+dt)
        # v_z (m/s) and gravity integrated in seconds.
        for k in range(SPRAY):
            b=Batch()
            b.blob(O,(1,1,1.36),7,4)
            o=b.mesh('burst droplet',bubble,True)
            for t in range(start,123,period):
                if k>0 and u(0,1)<.41: continue
                ang=a+pi+u(-1.31,1.31)
                x,y=orbit(a,r,0,i)(t)
                speed=u(.043,.222)
                up=u(.47,.84)
                size=u(.00136,.00305)
                for f in range(8):
                    dt=f/24
                    h=.011+up*dt-4.905*dt*dt
                    o.location=(X+x+speed*dt*cos(ang),Y+y+speed*dt*sin(ang),LEVEL+h)
                    width=size if h>0 and f else .000002
                    o.scale=(width,width,width*(.77+abs(up-9.81*dt)))
                    o.keyframe_insert('scale',frame=t+f)
                    o.keyframe_insert('location',frame=t+f)
                    if h<0:break


def fat_and_bones(items):
    rng=random.Random(SEED+21)
    u=rng.uniform
    fat=material('rendered fat','#DBA23C',.097,.21,coat=.64)
    craft.principled(fat).inputs['Transmission Weight'].default_value=.53
    leaf=material('blanched green','#758D26',.31,0,150,.00016,coat=.55)
    pale=material('onion pith','#DADD7A',.42,0,84,.00021,coat=.32)
    bone=material('cartilage','#C69B72',.33,0,100,.001,wear='#805332',coat=.31)
    # Eleven pairs of flattened lenses meet on shared streamlines.
    for i in range(EYES):
        if i%2==0:
            join=17+(i*17)%93
            a,r,phase=rng.choice((-2.,2.01))+u(-.79,.72),u(.114,.197),i*2.5
        w=u(.006,.013)
        profile=[(0,-.004),(.84*w,-.002),(w,.0001),(.95*w,.0005),(.72*w,.0012),(0,.00146)]
        o=turn('oil lens',fat,O,profile,13)
        o.rotation_euler.z=a+.23
        o.scale.y=u(.59,.92)
        items.append((o,orbit(a,r,.00135,phase,.152 if i%2 else 0,join)))
        for f in range(-1,129,8):
            coalesce=max(.002,min(1,(join+5-f)/15))
            s=coalesce if i%2 else 1+.28*(1-coalesce)
            o.scale.x=s*(1+.096*sin(f*.29+i))
            o.scale.y=s*.81*(1+.14*cos(f*.26+i))
            o.keyframe_insert('scale',frame=f)
    for i in range(FLECKS):
        a,r=rng.choice((-1.93,2.02))+u(-.72,.73),u(.142,.204)
        if i%3:
            w=u(.0039,.0072)
            profile=[(w,-.003),(w,.0027,1),(.92*w,.0034,1),(.72*w,.0032,1),
                     (.69*w,.0026,1),(.72*w,-.003), (w,-.003)]
            o=turn('onion curl',[leaf,pale],O,profile,16,
                   warp=lambda r,z,t,j:(r*(1+.12*cos(3*t)),z+.00083*sin(2*t)))
            o.scale.y=u(.48,.94)
        else:
            o=turn('bone chip',bone,O,[(0,-.01),(.006,-.008),(.007,.002),(.005,.005),(0,.006)],9,
                   warp=lambda r,z,t,j:(r*u(.62,1.24),z+u(-.002,.002)))
            o.scale=(u(.67,1.37),u(.38,.89),u(.67,1.13))
        items.append((o,orbit(a,r,u(.00066,.0024),i)))
        for f in range(-2,128,5):
            o.rotation_euler=(.37*sin(i+.22*f),.28*cos(3*i+f*.237),i+f*.021)
            o.keyframe_insert('rotation_euler',frame=f)


def aromatics(items):
    # A softened length of spring onion with one splayed fibre, thin slices
    # of ginger and a second pale end. Already boiled, no fresh garnish.
    green=material('wilted shoot','#94A846',.27,.02,98,.00025,(.22,1,1),wear='#627537',coat=.59)
    pith=material('shoot heart','#CDCA82',.29,0,113,.00018,(.18,1,1),coat=.34)
    ginger=material('ginger','#E4BB63',.32,0,75,.00027,wear='#B68139',coat=.62)
    for j,(angle,rad,w) in enumerate(((2.46,.174,.027),(-1.59,.161,.032),
              (1.33,.17,.017),(-2.16,.189,.018),(2.24,.202,.019))):
        if j<2:
            v,f=[],[]
            for i in range(13):
                t=i/12
                for side in range(9):
                    a=.32+side*.714-t*.45
                    r=.0049*(.82+.25*sin(3*t)-.2*sin(a*2))
                    v.append(((t-.5)*w+.0017*cos(a)*t,.0024*sin(4*t)+r*cos(a),
                              r*sin(a)+.0031*sin(2.9*t)+.0012*t*sin(4*a)))
                    k=len(v)-1
                    if i*side: f.append((k-10,k-1,k,k-9))
            o=S._mesh(PREFIX+'green fibre',v,f,green if not j else pith,col=C,smooth=True)
            o.data.materials.append(pith)
            for poly in o.data.polygons:
                if poly.index%8==1:poly.material_index=1
            o.modifiers.new('cell wall','SOLIDIFY').thickness=.00078
        else:
            o=turn('ginger shaving',ginger,O,[(0,-.003),(w*.48,-.0023),(w*.5,.0002),
                      (w*.46,.0014),(0,.0019)],16,warp=lambda r,z,t,j:(r*(1+.17*sin(3*t)),z+.001*sin(2*t)))
            o.scale.y=.64
        items.append((o,orbit(angle,rad,.0011+j*.00039,2*j)))
        for t in range(-3,129,4):
            o.rotation_euler=(.33*sin(t*.21+j),.23*cos(t*.37+j),angle+1.27+.014*t+.113*cos(t*.15))
            o.keyframe_insert('rotation_euler',frame=t)


def froth(items):
    rng=random.Random(SEED+22)
    u=rng.uniform
    m=material('broken foam','#EDDBAA',.196,.09,118,.00021,wear='#BD8845',coat=.65)
    craft.principled(m).inputs['Transmission Weight'].default_value=.22
    for j in range(FOAM):
        a=(2.02,1.47,1.7,2.42,2.8,-1.84,-2.32,-1.47,-2.6)[j]
        puffs=Batch()
        for i in range(rng.randint(20,48)):
            r=u(.00085,.0038)
            x,y=rng.gauss(0,.004),rng.gauss(0,.012)
            puffs.blob((x,y,0),(r,r,r*u(.62,1.31)),6,3,noise=.14,rng=rng)
        o=puffs.mesh('froth',m,smooth=True)
        o.rotation_euler.z=a
        items.append((o,orbit(a,.191,.0005,j)))
        for f in range(-2,129,5):
            o.scale=(1+.16*sin(f*.22+j),1+.21*cos(.11*f+j),1+.28*sin(f*.43+j))
            o.keyframe_insert('scale',frame=f)


# Packing original wear maps into the scene ------------------------------


def grain(rows,cols,sx,sy,rng):
    # Wrapped band of interpolated noise. Scale in pixels.
    w,h=int(cols/sx)+1,int(rows/sy)+1
    x=np.arange(cols,dtype='f')*(w-1)/cols
    y=np.arange(rows,dtype='f')*(h-1)/rows
    a=rng.standard_normal((h+1,w+1),dtype='f')
    a[:,w-1]=a[:,0]
    ix=x.astype('i')
    iy=y.astype('i')
    u=x-ix.astype('f')
    v=y-iy.astype('f')
    u=u*u*(3-2*u)
    v=(v*v*(3-2*v))[:,None]
    interp=a[:,ix]*(1-u)+a[:,ix+1]*u
    return interp[iy]*(1-v)+interp[iy+1]*v


def stroke(mask,x,y,w,h,alpha,angle=0):
    # Rotated elliptical brush in texture pixels.
    c,s=cos(angle),sin(angle)
    u=abs(w*c)+abs(h*s)+1
    v=abs(w*s)+abs(h*c)+1
    i,j=max(0,int(x-u)),max(0,int(y-v))
    a,b=min(mask.shape[1],int(x+u+1)),min(mask.shape[0],int(y+v+1))
    if a<=i or b<=j:return
    xx=np.arange(i,a,dtype='f')-x
    yy=np.arange(j,b,dtype='f')[:,None]-y
    d2=((xx*c+yy*s)/w)**2+((yy*c-xx*s)/h)**2
    patch=mask[j:b,i:a]
    np.maximum(patch,alpha*np.maximum(1-d2,0),out=patch)


def packed_image(name,r,g,b):
    height,width=r.shape
    im=bpy.data.images.new(PREFIX+name,width,height,alpha=False,float_buffer=False)
    im.colorspace_settings.name='Non-Color'
    rgba=np.ones((height,width,4),'f')
    for i,c in enumerate((r,g,b)): rgba[:,:,i]=np.clip(c,0,1)
    im.pixels.foreach_set(rgba.ravel())
    im.update()
    im.pack()
    return im


def skin_shader(mat,im,amount=1.,tar_hue='#322820',lime_hue='#D7C8A7',nick_hue='#E1DDD0'):
    nt=mat.node_tree
    p=craft.principled(mat)
    n=nt.nodes.new('ShaderNodeTexImage')
    n.image=im
    n.location=(-1410,-600)
    sep=nt.nodes.new('ShaderNodeSeparateColor')
    sep.location=(-1110,-600)
    nt.links.new(n.outputs[0],sep.inputs[0])
    a,b,c=[craft._math(nt,'MULTIPLY',v,amount) for v in sep.outputs][:3]
    source=craft._source(nt,p.inputs['Base Color'])
    rough=craft._source(nt,p.inputs['Roughness'],'VALUE')
    old=craft._source(nt,p.inputs['Normal'])
    # Film of burnt stock suppresses metal; bright scars cut through both layers.
    def mix(f,x,y):
        return craft._mix_color(nt,f,x,S.linear(y))
    col=mix(c,mix(b,mix(a,source,tar_hue),lime_hue),nick_hue)
    nt.links.new(col,p.inputs['Base Color'])
    def add(x,y):return craft._math(nt,'ADD',x,y)
    def mul(x,y):return craft._math(nt,'MULTIPLY',x,y)
    d=add(a,b)
    nt.links.new(add(rough,add(mul(d,.283),mul(c,-.168))),p.inputs['Roughness'])
    nt.links.new(add(p.inputs['Metallic'].default_value,add(mul(d,-.65),mul(c,.37))),p.inputs['Metallic'])
    bump=nt.nodes.new('ShaderNodeBump')
    nt.links.new(old,bump.inputs['Normal'])
    nt.links.new(add(add(b,mul(a,.55)),mul(c,-.53)),bump.inputs['Height'])
    bump.inputs['Distance'].default_value=.00041
    bump.inputs['Strength'].default_value=.56
    nt.links.new(bump.outputs[0],p.inputs['Normal'])


# The aluminium vessel, its scars and its cooling lip --------------------


def pot_form(vessel):
    # A fall onto one side and shallow dishes at the mounting plates.
    for v in vessel.data.vertices:
        x,y,z=v.co
        # A slightly battered roll. Taper the bend out above the broth.
        a=atan2(y,x)
        weight=min(1,max(0,(z-.353)/.042))
        dr=weight*(.00149*sin(a*7+.1)-.0029*exp(-117*(1-cos(a+.84))))
        v.co.x+=dr*cos(a)
        v.co.y+=dr*sin(a)
        v.co.z+=weight*(.00082*sin(a*5+.11)+.00043*cos(a*13)-.00285*exp(-152*(1-cos(a-1.04)))-.00236*exp(-92*(1-cos(a+1.38))))
        if z<=.042 or z>=.393: continue
        t=atan2(y,x)
        a=.0014*sin(9*t+13*z)*sin(z*12.1)+.00048*sin(17*t+13*z)
        for center,h,depth,w,l in ((.314,.292,.0023,54,.06),(-.314,.29,.0022,44,.07),
                (-.93,.17,.0086,45,.047),(1.26,.119,.0056,117,.067),(-2.13,.353,.0016,100,.046),
                (-.72,.236,.0049,140,.029),(1.42,.233,.0039,74,.044),(.658,.151,.0068,95,.041),(2.95,.205,.0031,78,.046)):
            a-=depth*exp(-w*(1-cos(t-center))-((z-h)/l)**2)
        a*=min(1,(z-.042)/.05,(.393-z)/.055)
        v.co.x+=a*cos(t)
        v.co.y+=a*sin(t)
    vessel.data.update()


def pot_finish(pot):
    """Unroll the 160-lobed shared lathe. First 800 rows outside, top band inside."""
    im=pot_scale_map()
    me=pot.data
    uv=me.uv_layers.new(name=PREFIX+'millimetres')
    for face in me.polygons:
        strip=face.index//160
        for i in face.loop_indices:
            v=me.vertices[me.loops[i].vertex_index].co
            a=(atan2(v.y,v.x)/tau)%1
            if a<.001 and face.index%160==159: a=1.
            z=v.z*2000
            if strip>=27: z=max(810,z+204)
            uv.data[i].uv=(a,z/MAP_H)
    silver,patina,carbon,lip=me.materials
    # Retain the original spun grain but suppress the broad regular banding.
    for n in silver.node_tree.nodes:
        if n.type=='VECT_MATH': n.inputs[1].default_value=(1,1,8.8)
        if n.type=='MAP_RANGE':
            n.inputs['To Min'].default_value=.174
            n.inputs['To Max'].default_value=.48
        if n.type=='BUMP': n.inputs['Strength'].default_value=.23
    skin_shader(silver,im,1.,'#281B14','#D9BF8D','#E6DFCE')
    skin_shader(patina,im,.65)
    skin_shader(carbon,im,.38,'#241F1D','#7A665A','#AC987A')
    rolled_metal(silver)
    # The spun edge also receives knocks and baked-on flecks. The mount
    # shares its old sheen, so give the roll a separate UV material.
    roll=lip.copy()
    roll.name=PREFIX+"rolled bead"
    me.materials[3]=roll
    skin_shader(roll,im,.38)


def pot_scale_map():
    """Channel 1 is burned oil, 2 chalk and minerals, 3 abrasions."""
    W,H=MAP_W,MAP_H
    rng=random.Random(SEED+6)
    u=rng.uniform
    rand=np.random.default_rng(SEED+7)
    def cloud(w,h):
        return grain(H,W,w,h,rand)
    def px(angle): return (angle%tau)*W/tau
    z=np.arange(H,dtype='f')[:,None]*.5
    course=cloud(137,97)
    medium=cloud(42,29)
    fine=cloud(6,7)
    grit=rand.standard_normal((H,W),dtype='f')
    tex=medium*.5+fine*.33+grit*.31
    # Stovetop has burned a scalloped tide under the bottom third. The broad
    # stain at the lip is the spot the cleaning cloth misses.
    height=92+course*24+medium*13+fine*5+grit*2
    burnt=.54*np.clip((height-z+34)/44,0,1)+.38*np.clip((height-z+5)/7,0,1)
    burnt+=.54*np.clip((z+tex*7-341)/39,0,1)
    burnt+=.21*np.clip(.51*course+.55*tex+.71*cloud(9,92),0,1)
    burnt+=.22*np.clip((z-364+tex*5)/5,0,1)
    grime=np.zeros_like(burnt)
    chalk=np.zeros_like(burnt)
    scrape=np.zeros_like(burnt)
    # Tails of boiled starch follow gravity. Deposits are heaviest along
    # the outside edges and in old drops at the ends.
    for angle,start,length,width in RUNS:
        x=px(angle)
        stroke(grime,x,start*2,49,37,.71)
        for k in range(7):
            x0=x+u(-23,23) if k else x
            wide=(u(.45,.82) if k else 1)*width
            tail=length*(u(.09,.84) if k else 1)
            drift=u(-9,9)
            slosh=u(0,6)
            for j in range(0,int(tail*2),3):
                f=j/(tail*2)
                xx=x0+drift*f+1.9*sin(.041*j+slosh)+.57*sin(.127*j)
                yy=start*2-j
                r=max(.8,wide*(1.16-.6*f)*(.94+u(-.18,.2)))
                stroke(grime,xx,yy,r*2.7,6,u(.29,.63))
                if k==0 or rng.random()<.41:
                    stroke(chalk,xx+r,yy,u(.6,2.7),u(2,8),u(.34,.82))
                    stroke(chalk,xx-r,yy,u(.71,1.8),4,u(.24,.59))
            stroke(chalk,xx,yy,r*1.48,2*r,.75)
            stroke(grime,xx,yy,r*2,2*r,.72)
        for _ in range(68):
            y=u(2*(start-length),start*2)
            rad=u(.43,3.2)
            stroke(rng.choice([chalk,grime]),rng.gauss(x,23),y,rad,rad*u(.72,1.7),u(.26,.82))
    # Heat shadows around both iron grips and fingerprints from wet thumbs.
    for a in (.313,-.313,pi-.313,pi+.313):
        for h in (558,606,656):
            stroke(grime,px(a),h,73,75,.91)
            for k in range(15):
                stroke(chalk,px(a)+u(-51,51),h+u(-52,52),u(.8,3.1),u(1,4.8),u(.39,.78))
    for a,z0,d in [(.59,690,.26),(.715,680,.32),(.82,679,.41),(-.51,653,-.75),
                   (-.666,652,-.5),(-1.88,698,-.8),(2.18,686,.3)]:
        stroke(grime,px(a),z0,28,61,.53,d)
        for k in range(17):
            stroke(grime,px(a)+u(-18,18),z0+u(-21,21),u(.8,3),u(8,35),u(.32,.75),d)
    # Abrasions: intersecting scrub arcs, steel wool, heavy scars below the lugs.
    for a,z0 in ((.33,483),(-.395,501),(2.85,531)):
        for k in range(7):
            l=u(42,96)
            stroke(scrape,px(a)+u(-29,22),z0+u(-12,12),l,u(.68,2.8),u(.5,1.2),u(-.29,-.14))
    for _ in range(112):
        x,y=u(0,W),u(121,730)
        slope=u(-.78,.68)
        l=u(17,139)
        for k in range(rng.randint(2,13)):
            stroke(scrape,x+u(-18,18),y+u(-15,15),l*u(.52,1),u(.52,1.63),u(.23,.87),slope+u(-.043,.043))
    for _ in range(34):
        cx,cy=u(0,W),u(160,740)
        d=u(-.8,.8)
        c,s=cos(d),sin(d)
        for k in range(6):
            dt=u(-14,14)
            r=u(120,420)
            for j in range(-9,10):
                x=j*10
                y=dt+x*x/(r*2)
                stroke(scrape,cx+x*c-y*s,cy+x*s+y*c,u(7,15),u(.63,1.83),u(.21,.69),d+x/r)
    # Black flakes around the burned band. Scrubbing crosses several layers
    # of old tar and leaves bright skips against the lower rolled edge.
    black=cloud(4,3)
    bristle=cloud(94,1.6)
    ring=np.clip((151-z)*.016,0,1)
    burnt+=ring*np.clip(.34*black+.27*fine+grit*.17+.067*bristle,-.85,.74)
    chalk+=ring*np.clip(.27*black+.32*fine+.26*grit-.52,0,.57)
    scrape*=np.clip(1-1.34*ring,.37,1)
    for _ in range(56):
        x,y=u(0,W),u(24,238)
        slope=u(-.061,.061)
        for i in range(rng.randint(2,6)):
            stroke(scrape,x+u(-28,28),y+u(-4,4),u(37,177),u(.49,1.8),u(.22,.62),slope)
    scrubbed_wall(grime,chalk,scrape,tex,course,medium)
    # Old water line inside the pot. Above level are several dry rings.
    inner=810
    burnt[inner:]=.15*np.clip(.8+course[inner:]+tex[inner:],0,1)
    grime[inner:]=0
    chalk[inner:]=0
    scrape[inner:]=0
    for h in (881,899,902,924):
        r=np.abs(np.arange(inner,H,dtype='f')[:,None]-h+2.2*course[inner:]+1.5*tex[inner:])
        chalk[inner:]+=.56*np.clip(1-r*.223,0,1)
        burnt[inner:]+=.51*np.clip(1-r*.081,0,1)
    scum(chalk,burnt,grime)
    for _ in range(3300):
        r=u(.41,3.62)
        stroke(rng.choice((chalk,grime)),u(0,W),u(99,H),r,r*u(.67,1.27),u(.18,.94))
    burnt=np.maximum(burnt,grime*(1.17+.26*tex))+.46*np.clip((grit+fine*.41-1.43)*.75,0,1)
    chalk*=np.clip(.78+.41*tex+.26*medium+.22*course,.09,1.19)
    scrape*=np.clip(.74+.32*tex,.10,1.13)
    return packed_image('stockpot surface history',burnt,chalk,scrape)


def rolled_metal(m):
    """Small dents from use and the much finer, nearly parallel marks
    of the spinning tool. Both break the reflection of the pass."""
    nt=m.node_tree
    p=craft.principled(m)
    tc=nt.nodes.new('ShaderNodeTexCoord')
    coords=tc.outputs['Object']
    w=nt.nodes.new('ShaderNodeVectorMath')
    w.operation='MULTIPLY'
    nt.links.new(coords,w.inputs[0])
    w.inputs[1].default_value=(1,1,27)
    hair=craft._noise(nt,36,2.1,coords=w.outputs[0],rough=.52)
    bruise=craft._noise(nt,11.,2.75,coords=coords,rough=.36)
    add=lambda a,b:craft._math(nt,'ADD',a,b)
    mul=lambda a,b:craft._math(nt,'MULTIPLY',a,b)
    prev=craft._source(nt,p.inputs['Normal'])
    for freq,depth,strength in [(bruise,.0061,.48),(hair,.000054,.36)]:
        b=nt.nodes.new('ShaderNodeBump')
        nt.links.new(prev,b.inputs['Normal'])
        nt.links.new(freq.outputs[0],b.inputs['Height'])
        b.inputs['Distance'].default_value=depth
        b.inputs['Strength'].default_value=strength
        prev=b.outputs[0]
    nt.links.new(prev,p.inputs['Normal'])
    rough=craft._source(nt,p.inputs['Roughness'],'VALUE')
    nt.links.new(add(rough,add(mul(hair.outputs[0],.139),-.087)),p.inputs['Roughness'])
    col=craft._source(nt,p.inputs['Base Color'])
    clean=craft._mix_color(nt,.029,col,S.linear('#C0C6CA'))
    nt.links.new(clean,p.inputs['Base Color'])
    p.inputs['Anisotropic'].default_value=.27
    tangent=nt.nodes.new('ShaderNodeTangent')
    tangent.direction_type='UV_MAP'
    tangent.uv_map=PREFIX+'millimetres'
    nt.links.new(tangent.outputs[0],p.inputs['Tangent'])


def rim_details(vessel):
    # Sample the dented vessel in local polar coordinates to avoid floating residue.
    tree=pan_tree(vessel)
    pot_irons(vessel)
    ear_wrap(vessel)
    pot_deposits(vessel,tree)
    hot_drops(vessel,tree)


def pan_tree(vessel):
    from mathutils.bvhtree import BVHTree
    return BVHTree.FromPolygons([v.co[:] for v in vessel.data.vertices],
        [p.vertices[:] for p in vessel.data.polygons])


def on_pot(tree,a,z,inside=False,bias=0):
    n=Vector((cos(a),sin(a),0))
    d=1 if inside else -1
    v,_,_,_=tree.ray_cast((0,0,z) if inside else (.251*n.x,.251*n.y,z),n*d)
    if v is None: raise ValueError('pot contact failed: %s %s'%(a,z))
    return v-n*(bias*d)


def pot_irons(vessel):
    rng=random.Random(SEED+10)
    u=rng.uniform
    alloy=material('stressed alloy','#8E8575',.37,.663,59,.0005,wear='#564537',var=.53)
    clean=material('bare alloy','#C2B9A4',.214,.807,125,.00014,(1,1,4),wear='#73675B')
    # Old collars and splayed welds; the near lower rivet was replaced.
    for s in (-1,1):
        for j in (-1,1):
            rot=(0,s*pi/2,s*j*.302)
            for h in (.278,.328):
                ring('hot rivet washer',alloy,(s*.2179,j*.0696,h),.009,.0022,rot,18).parent=vessel
                if s==1 and j==-1 and h<.3:
                    disc('repair nut',brass,(.223,-.071,h),.0093,.008,rot,6,vessel)
                    disc('peened tip',iron,(.228,-.072,h),.0046,.004,rot,11,vessel)
            ring('weld',iron,(s*.216,j*.068,.303),.0105,.0031,rot,22).parent=vessel
            b=Batch()
            for i in range(21):
                a=i*2.4
                b.blob((s*.217,j*.068+.012*cos(a),.303+.012*sin(a)),(.003,.0035,.0022),6,3,
                       (u(-1,1),u(-1,1),u(-1,1)),.33,rng)
            b.mesh('brazed fillet',alloy,True,vessel)
    # Across the two shiny sections of the iron handles: scraping and a short
    # twist of softened baling wire at the old split behind the eastern ear.
    for s,j in ((1,-1),(1,1),(-1,1)):
        b=Batch()
        for i in range(19):
            a=u(-.15,1.33)
            y=j*u(.008,.041)
            b.blob((s*(.278+.0088*cos(a)),y,.325+.0088*sin(a)),(.00059,u(.002,.009),.00084),
                   6,3,(u(-.17,.17),-s*a,0),.21,rng)
        b.mesh('grip gouges',clean,True,vessel)
    tie=material('burnt tie','#76513B',.41,.68,66,.00019,wear='#CAB185')
    wire('wire binding',tie,[(.228+.0028*t/tau-.0036*sin(t),-.069+.0097*cos(t),
         .307+.00119*t/tau+.00894*sin(t)) for t in (tau*j/15 for j in range(102))],.00128,parent=vessel)
    for k in (-1,1):
        wire('twisted ends',tie,[(.245+.001*k*cos(i*1.3),-.078+.001*k*sin(i*1.3),
            .318+.001*i) for i in range(12)]+[(.25,-.077+.005*k,.326)],.00115,parent=vessel)


def pot_deposits(vessel,tree):
    rng=random.Random(SEED+11)
    u=rng.uniform
    dark=material('scorched crust','#49362A',.61,.14,105,.00059,wear='#A06E3E',var=.54)
    crust=material('dried albumen','#BEA575',.516,.09,132,.00064,wear='#64543C',coat=.17)
    # Old foam line, bitten lip and the odd charred-on speck.
    b=[Batch(),Batch()]
    for i in range(36):
        inside=i<17
        z0=u(.34,.354) if inside else rng.choice([u(.365,.39),u(.066,.097)])
        phi=u(-pi,pi)
        for j in range(rng.randint(4,14)):
            h=z0+u(-.003,.003)
            t=phi+.035*sin(j*3.77)+u(-.018,.018)
            r=u(.00043,.0025)
            p=on_pot(tree,t,h,inside,-.00019)
            b[rng.randrange(2) if inside or h>.33 else 0].blob(p,(r*.44,r*1.33,r*.85),6,3,(0,0,t),.31,rng)
    for i,mat in enumerate((dark,crust)):
        b[i].mesh('stock deposits',mat,False,vessel)


def hot_drops(vessel,tree):
    rng=random.Random(SEED+12)
    u=rng.uniform
    water=material('stock beads','#E4D8B5',.068,0,coat=.73)
    p=craft.principled(water)
    p.inputs['Transmission Weight'].default_value=.92
    p.inputs['IOR'].default_value=1.346
    b=Batch()
    for i in range(CONDENSATE):
        inside=i<78
        # The air is hottest above liquid; condensation collects under the roll.
        t=u(-pi,pi)
        h=u(.345,.392) if inside else (.389-u(0,1)**2*.033)
        r=.00045+.0024*u(0,1)**2
        b.blob(on_pot(tree,t,h,inside),(r*.66,r,r*u(1.,1.74)),7,4,(0,0,t),.08,rng)
    b.mesh('condensation',water,True,vessel)
    film=material('draining film','#CABFA7',.118,.43,coat=.73)
    craft.principled(film).inputs['IOR'].default_value=1.36
    craft.principled(film).inputs['Transmission Weight'].default_value=.33
    liquor=material('fat runoff','#A96A37',.095,.09,coat=.79)
    craft.principled(liquor).inputs['Transmission Weight'].default_value=.49
    craft.principled(liquor).inputs['IOR'].default_value=1.452
    for i,(angle,height,start,travel,w,inside) in enumerate([
            (-1.198,.387,26,.172,.0048,False),(1.046,.386,46,.138,.0044,False),
            (-1.74,.376,22,.04,.0033,True),(2.42,.388,4,.056,.0036,True),
            (-2.29,.383,81,.05,.0032,True),(-1.69,.387,67,.069,.003,False),
            (-.351,.260,2,.124,.0049,False),(.32,.26,78,.141,.0046,False)]):
        drop=turn('runback',liquor if i>5 else water,O,[(0,-1.61),(.56,-1.49),(.89,-1.22),(1,-.73),
                    (.91,-.14),(.64,.63),(.31,1.46),(0,1.84)],13,parent=vessel)
        # Slowly build surface tension; slip in two stages then dry down.
        if i in (0,1,6,7):
            trail(vessel,tree,angle,height,start,travel,w,liquor if i>5 else film)
        for dt,v,s,l in SLIP:
            t=angle+.014*sin(9*v)+.022*v
            drop.location=on_pot(tree,t,height-travel*v,inside,-.00012)
            drop.scale=(s*w*.73,s*w,w*s*l)
            drop.rotation_euler.z=t
            for prop in ('location','scale','rotation_euler'):
                drop.keyframe_insert(prop,frame=start+dt)


def trail(vessel,tree,angle,height,start,travel,w,mat):
    # Hidden 0.4 mm within the wall until the passing bead leaves a wet
    # film. Each keyed row emerges and then dries. No animated transparency.
    rng=random.Random(SEED+25)
    rows,cols=56,9
    v,f,expanded=[],[],[]
    for i in range(rows):
        t=i/(rows-1)
        phi=angle+.014*sin(9*t)+.022*t
        h=height-travel*t
        width=w*(.82-.22*t)*rng.uniform(.69,1.09)*min(1,.21+i*.37)
        for j in range(cols):
            u=j/(cols-1)*2-1
            a=phi+u*width/.222
            point=on_pot(tree,a,h,False)
            normal=Vector((cos(a),sin(a),0))
            v.append(point-normal*.00042)
            expanded.append(point+normal*(.00056*(1-u*u)-.000076))
            l=len(v)-1
            if i*j: f.append((l-cols-1,l-1,l,l-cols))
    o=S._mesh(PREFIX+'wet trail',v,f,mat,col=C,parent=vessel,smooth=True)
    o.shape_key_add(name='dry')
    o.data.shape_keys.name=PREFIX+'wicking'
    counts,dist,_,_=zip(*SLIP)
    for i in range(rows):
        t=i/(rows-1)
        key=o.shape_key_add(name='film %02d'%i,from_mix=False)
        for j in range(cols):
            k=i*cols+j
            key.data[k].co=expanded[k]
        a=start+float(np.interp(t,dist,counts))
        for dt,value in [(-1.5,0),(0,1),(8,.96),(17+rng.random()*13,0)]:
            key.value=value
            key.keyframe_insert('value',frame=a+dt)


# The firebox ------------------------------------------------------------


def power(f):
    return 1+.192*sin(f*.154-1.24)+.094*sin(f*.284+.63)+.058*sin(f*.652)+.031*cos(f*1.25)


def glow(m,w,lag=0):
    m.name=PREFIX+'EMIT_'+m.name[len(PREFIX):]
    sk=craft.principled(m).inputs['Emission Strength']
    for f in range(-1,124):
        sk.default_value=w*power(f-lag)**2*(1+.19*sin(f*.94+lag))
        sk.keyframe_insert('default_value',frame=f)


def firelight():
    n=PREFIX+'LAMP_grate'
    d=bpy.data.lights.new(n,'POINT')
    S._obj(n,d,B.COAL_LIGHT,O,None,C)
    # 1500 K, linear colour, close to the B.COAL_LIGHT stand-in.
    d.color=(1.,.145,.012)
    d.shadow_soft_size=SOFT_RADIUS
    for f in range(-1,124,2):
        d.energy=COAL_WATTS*power(f)
        d.keyframe_insert('energy',frame=f)
    glow(bpy.data.materials[PREFIX+'kiln_ember'],6.7)


def brazier(stove):
    # Split the ash-black shell of the glowing coals into patches of white clinker.
    rng=random.Random(SEED+1)
    u=rng.uniform
    # A thin forged profile leaves sight to the embers at the low grazing angle.
    for o in stove.children:
        if o.name.startswith(PREFIX+"kiln_grate"):
            o.scale=(.54,.72,1)
            o.location.x=.390
            o.rotation_euler.x=u(-.031,.027)
            o.rotation_euler.z=u(-.22,.22)
    cinders=sorted((o for o in stove.children if 'cinder' in o.name),key=lambda o:o.name)
    live=bpy.data.materials[PREFIX+'EMIT_kiln_ember']
    deep=material('banked','#853D28',.72,0,39,.0021,emit=((1,.054,.003),2.))
    glow(deep,3.7,3)
    for m in (live,deep):
        nt=m.node_tree
        tc=nt.nodes.new('ShaderNodeTexCoord')
        noise=nt.nodes.new('ShaderNodeTexNoise')
        nt.links.new(tc.outputs['Object'],noise.inputs['Vector'])
        noise.inputs['Scale'].default_value=57.
        noise.inputs['Detail'].default_value=4.8
        ramp=nt.nodes.new('ShaderNodeValToRGB')
        nt.links.new(noise.outputs[0],ramp.inputs[0])
        e=ramp.color_ramp.elements
        e[0].color=(.001,0,0,1)
        e[0].position=.424
        e[1].color=(1.,.293,.025,1)
        e[1].position=.683
        e.new(.47).color=(.041,.0007,0,1)
        e.new(.525).color=(.72,.037,.0008,1)
        p=craft.principled(m)
        nt.links.new(ramp.outputs[0],p.inputs['Emission Color'])
        # Oxidation follows the draught at slightly different rates. Let the
        # cooler crust come and go without moving the silhouette of a coal.
        noise.noise_dimensions='4D'
        for t in range(-1,126,4):
            w=noise.inputs['W']
            w.default_value=.0042*t+.067*sin(t*.13) if m==deep else 1.+.0052*t+.055*sin(t*.16-1)
            w.keyframe_insert('default_value',frame=t)
        p.inputs['Specular IOR Level'].default_value=.16
        base=craft._source(nt,p.inputs['Base Color'])
        nt.links.new(craft._mix_color(nt,.62,base,S.linear('#271B1C')),p.inputs['Base Color'])
    for o in cinders:
        for v in o.data.vertices:
            v.co.x*=u(.78,1.17)
            v.co.y*=u(.69,1.43)
            v.co.z*=u(.89,1.45)
        o.modifiers[0].segments=1
        o.modifiers[0].width=u(.002,.005)
        o.location.x+=u(.008,.014)
        if o.active_material!=live: o.active_material=rng.choice([deep,clinker,soot])
    for i in range(COALS-len(cinders)):
        q=Batch()
        r=u(.014,.027)
        q.blob((-.458,.458+i*.024,.39+.003*i+u(-.017,.017)),(.018,r,r*1.09),7,4,
               (u(-1,1),0,u(-.8,.8)),.31,rng)
        q.mesh('last charge',rng.choice([live,deep,soot,coal]))
    # Inner return, lost-motion hinge knuckles, stop and catch in front of the brick.
    for j,y in enumerate((.415,.745)):
        for z in (.282,.543):
            bolt((-.425,y,z),(0,pi/2,0),.008,rust if j else steel)
        for z in (.333,.487):
            if j==0:
                disc('door hinge',iron,(-.412,y-.006,z),.012,.067)
                disc('hinge pin',rust,(-.412,y-.006,z),.006,.078)
                ring('bush',steel,(-.412,y-.006,z+.006),.0118,.0017,N=12)
                box('lug plate',iron,(-.427,y-.023,z),(.012,.048,.051))
            else:
                box('catch',iron,(-.418,y+.01,z),(.021,.056,.026))
                bolt((-.408,y+.026,z),(0,pi/2,0),.007,brass)
    wire('latch',steel,[(-.412,.764,.489),(-.403,.766,.468),(-.397,.79,.435),
             (-.391,.805,.445),(-.392,.818,.456)],.006)
    # Raked tray just under the coal port.
    box('ash pan',iron,(-.412,.58,.211),(.069,.339,.012),.004)
    box('bent pan lip',rust,(-.38,.58,.223),(.006,.341,.023),.002)
    for y in (.414,.747):
        box('pan end',iron,(-.406,y,.227),(.058,.008,.032),.002)
    for y in (.458,.699):
        box('support',iron,(-.416,y,.193),(.037,.03,.033),.004)
        bolt((-.397,y,.194),(0,pi/2,0))
    ash_scatter(rng)
    raked_ash()


def raked_ash():
    rng=random.Random(SEED+24)
    u=rng.uniform
    # Most of the spent coal is sitting behind the folded lip; back raked in
    # two fans. Flakes of clinker catch the light over a core of powder.
    bed=material('cinder dust','#483E36',.927,.025,113,.0027,wear='#726555',var=.43)
    def mound(x,y):
        # millimetres
        a=16.2*exp(-((y-.503)/.066)**2-((x+.411)/.019)**2)
        b=18.1*exp(-((y-.69)/.042)**2-((x+.402)/.016)**2)
        return .219+(a+b)*.001+.0016*sin(y*340-16*x)*sin(x*118)
    m=Batch()
    for i in range(47):
        y=.42+.007*i
        for j in range(9):
            x=-.43+.006*j
            z=mound(x,y)+u(-.0015,.0015)
            k=len(m.v)
            m.v.append((x,y,z if i>0 and i<46 and j>0 and j<8 else .216))
            if i*j:m.f.append((k-10,k-9,k,k-1))
    m.mesh('raked powder',bed)
    specks=[Batch() for _ in range(4)]
    for j in range(CINDER_GRAINS):
        x,y=u(-.426,-.388),u(.43,.733)
        z=mound(x,y)
        r=.0007+.0042*(u(0,1)**1.6)
        if j%22==0:r*=1.93
        specks[rng.choice((0,1,1,2,2,2,3,3,3))].blob((x,y,z-.0003),
           (r,r*u(.63,1.34),r*u(.4,.97)),5,3,(u(-.5,.5),u(-.5,.5),u(-3,3)),.32,rng)
    for b,m in zip(specks,(ash,clinker,coal,soot)):
        b.mesh('raked coals',m)
    # Flecks flaking from the grate in two little cascades. All travel is
    # confined to the tray. Accelerate under gravity; one short bounce.
    for j,(frame,y,h) in enumerate(((28,.604,.37),(84,.517,.399))):
        core=material('EMIT_flake','#4F372C',.77,.15,108,.00091,emit=((1,.114,.004),3.1))
        st=craft.principled(core).inputs['Emission Strength']
        for dt,strength in ((-4,.2),(0,1.8),(3,6.7),(6,4.5),(8,1.72),(16,.39),(29,.03),(37,0)):
            st.default_value=strength
            st.keyframe_insert('default_value',frame=frame+dt)
        for k in range(5):
            r=.0048 if not k else u(.0012,.0033)
            q=Batch()
            q.blob(O,(r*.86,r,r*1.2),7,4,noise=.34,rng=rng)
            o=q.mesh('falling clinker',core if k<2 else clinker)
            yy=y+u(-.005,.005)
            x1,y1=-.405+u(-.007,.007),yy+u(-.019,.019)
            z1=mound(x1,y1)+r*.66
            elapsed=sqrt(2*(h-z1)/9.81)*24
            t=frame+u(-.44,1.71)
            samples=[(-2,-.456,yy,h-.002,.001),(-1,-.448,yy,h,.71),(0,-.431,yy,h,1)]
            for i in range(1,6):
                elapsed_i=elapsed*i/5
                samples.append((elapsed_i,-.431+(x1+.431)*i/5,yy+(y1-yy)*i/5,h-4.905*(elapsed_i/24)**2,1))
            samples.extend([(elapsed+1,x1+.003,y1+.004,z1+.006,1),
                            (elapsed+2,x1+.004,y1+.006,mound(x1+.004,y1+.006)+r*.56,1)])
            for dt,x0,y0,z0,s in samples:
                o.scale=(s,)*3
                o.location=(x0,y0,z0)
                o.rotation_euler=(.69*dt,j+.21*dt,k*1.91)
                for prop in ('location','rotation_euler','scale'):o.keyframe_insert(prop,frame=t+dt)


def ash_scatter(rng):
    u=rng.uniform
    batches=[Batch() for _ in range(4)]
    for j in range(ASH):
        if j<7:
            x,y,z=-.405,u(.361,.924),F+.0003
        else:
            x,y,z=u(-.56,-.46),u(.269,.764),Z-.022
        for k in range(rng.randint(8,17)):
            r=u(.0008,.0064)
            q=rng.randrange(4)
            batches[q].blob((x+u(-.015,.013),y+u(-.032,.032),z+.25*r),
                (r,r*u(.39,1.5),r*.77),5,3,noise=.26,rng=rng)
    for b,m in zip(batches,(ash,clinker,tar,coal)):
        b.v=[(x,y,max(F,z)) for x,y,z in b.v]
        b.mesh('rake leavings',m)


def dampers():
    # Trivet around the single hearth. No decoration across the grate.
    z=Z-.022
    ring('stove ring',iron,(X,Y,z+.003),.261,.006,N=92)
    ring('riveted rim',steel,(X,Y,Z-.0032),.237,.0026,N=92)
    for i in range(6):
        t=tau*i/6+.24
        box('iron trivet tie',iron,(X+.261*cos(t),Y+.261*sin(t),z+.006),(.052,.038,.012),.003,(0,0,t))
        bolt((X+.274*cos(t),Y+.274*sin(t),z+.012),r=.006)
    for x in (-.457,-1.157):
        for y in (.26,.899):
            bolt((x,y,z),r=.009,metal=rust)
    # Reinforce the vulnerable exposed brick corner with old angle iron.
    for y in (.941,.224):
        box('corner shoe',iron,(-.427,y,.454),(.009,.034,.64),.002)
        face=.952 if y>.5 else .210
        box('corner strap',iron,(-.452,face,.455),(.057,.006,.64),.002)
        for i in range(4):
            h=.161+.162*i
            bolt((-.453,face+(.003 if y>.5 else -.003),h),(-pi/2 if y>.5 else pi/2,0,0),.007,rust if i%2 else steel)
            bolt((-.423,y,h),(0,pi/2,0),.006,rust if i%2 else iron)


def hob_scars(stove):
    # Rubbed crescent from twisting the heavy pot into its seat. Lose baked
    # starch in patches close to the grate opening. Rake dust along the edge.
    ob=next(o for o in stove.children if o.name.endswith('kiln_cap'))
    m=ob.active_material.copy()
    m.name=PREFIX+'stove top'
    ob.active_material=m
    W,H=1170,1110
    rng=random.Random(SEED+13)
    rand=np.random.default_rng(SEED+13)
    u=rng.uniform
    x=np.linspace(-390,390,W,dtype='f')
    y=np.linspace(-370,370,H,dtype='f')[:,None]
    d=np.sqrt(x*x+y*y)
    large=grain(H,W,99,125,rand)
    fine=grain(H,W,9,11,rand)
    powder=rand.standard_normal((H,W),dtype='f')
    t=large*.61+fine*.51+powder*.41
    crust=np.clip((283+16*t-d)/30,0,1)
    pale=.27*np.clip((x-254)/144,0,1)*np.clip(.41+.5*t,0,1)
    pale+=np.clip(.48*t-.37,0,.8)*np.clip((d-200)/161,0,1)
    scratch=np.zeros_like(d)
    for h in range(27):
        a=u(0,tau)
        r0=u(243,342)*1.5
        l=u(.06,.66)
        drift=u(-13,13)
        for j in range(32):
            theta=a+l*j/32
            r=r0+drift*j/32
            xx,yy=W/2+r*cos(theta),H/2+r*sin(theta)
            stroke(scratch,xx,yy,u(3,10),u(.66,2.2),u(.29,.55),theta+pi/2)
    for k in range(137):
        xx,yy=u(0,W),u(0,H)
        stroke(scratch,xx,yy,u(7,79),u(.45,1.55),u(.3,.79),u(-1.58,1.58))
    for _ in range(13):
        a=u(0,tau)
        r=u(338,548)
        px,py=W/2+r*cos(a),H/2+r*sin(a)
        for j in range(rng.randint(27,118)):
            size=.72+u(0,1)**3*6
            xx,yy=rng.gauss(px,34),rng.gauss(py,24)
            stroke(crust,xx,yy,size*1.5,size,u(.35,.89))
            if rng.random()<.58: stroke(pale,xx+size*.95,yy,.8*size,.66*size,u(.28,.71))
    rim=np.maximum(abs(x)-377,abs(y)-357)
    scratch+=np.clip((rim+3*t-7)*.14,0,1)*np.clip(t,.1,1)
    im=packed_image('baked iron',crust,pale,scratch)
    uv=ob.data.uv_layers.new(name=PREFIX+'hearth')
    for face in ob.data.polygons:
        for i in face.loop_indices:
            v=ob.data.vertices[ob.data.loops[i].vertex_index].co
            x,y=v.x,v.y
            if abs(face.normal.x)>.5: x-=face.normal.x*(.02-v.z)
            if abs(face.normal.y)>.5: y-=face.normal.y*(.02-v.z)
            uv.data[i].uv=(.5+x/B.RANGE[0],.5+y/B.RANGE[1])
    skin_shader(m,im,.75)
    # Spatter clinging to steel. Small, dark with an occasional bare glint.
    wet=material('grease spatter','#82603F',.145,.13,coat=.56)
    craft.principled(wet).inputs['Transmission Weight'].default_value=.43
    chunks=[Batch(),Batch(),Batch()]
    for cx,cy in ((.341,.107),(.302,-.168),(.194,.241),(-.188,.275),(-.298,-.214),(-.227,.231)):
        for i in range(rng.randint(15,26)):
            x0,y0=rng.gauss(cx,.027),rng.gauss(cy,.023)
            if x0>.169 and y0>.202: continue
            if abs(x0)>.371 or abs(y0)>.353 or x0*x0+y0*y0<.268**2: continue
            r=u(.0006,.0041)
            chunks[rng.choice([0,0,0,1,2])].blob((X+x0,Y+y0,Z-.022), (r*1.17,r,r*u(.21,.61)),7,3,noise=.19,rng=rng)
    for b,m in zip(chunks,(wet,clinker,scale)):b.mesh('burnt spatter',m,True)


# Courses, worn mortar and brick -----------------------------------------


def masonry(stove):
    rng=random.Random(SEED+9)
    u=rng.uniform
    mortar=material('repointed lime','#877F72',.93,.03,59,.00293,wear='#463A35',var=.57)
    crack=material('fracture','#211D19',.94)
    changed=set()
    blocks=sorted(stove.children,key=lambda o:o.name)
    for o in blocks:
        if not o.name.startswith(('FIRE_kiln_course','FIRE_kiln_jamb','FIRE_kiln_end')):continue
        if o.active_material not in changed:
            changed.add(o.active_material)
            brick_shader(o.active_material)
        east='course' not in o.name
        if (o.location.x if east else o.location.y)<0: continue
        rough_brick(o,east,rng,rng.choice([0,0,.010,.014,.018,.021]))
    # Real, recessed pointing with holes that expose the darker heart.
    voids=[(-.517,4),(-.867,2),(-.76,6),(-.473,1),(-.627,5)]
    n=Batch()
    def joint(a,b,east,z):
        v,f=n.v,n.f
        steps=int((b-a)/.008)
        for j in range(steps+1):
            x=a+(b-a)*j/steps
            k=len(v)
            missing=0
            if not east:
                for cx,l in voids:
                    missing+=.021*exp(-((x-cx)/.019)**2-((z-(.2025+l*.081))/.008)**2)
            off=-missing+u(-.002,.0018)
            for h,d in [(-.009,-.006),(-.003,.0002),(.002,-.0009),(.009,-.004)]:
                y=d+off+u(-.001,.001)
                zz=z+h+u(-.0015,.0015)
                v.append((-.435+y,x,zz) if east else (x,.945+y,zz))
            if j:
                for i in range(3):
                    face=(k-4+i,k+i,k+i+1,k-3+i)
                    f.append(face if east else face[::-1])
    for j in range(8):
        z=.162+.081*j
        if j<7:
            joint(-1.202,-.436,False,z+.0405)
            if 1<=j<=4:
                joint(.219,.423,True,z+.0405)
                joint(.739,.945,True,z+.0405)
            else: joint(.217,.945,True,z+.0405)
        for dx in ((-.13,.13) if j%2 else (-.26,0,.26)):
            box('lime joint',mortar,(X+dx,.94,z),(.013,.013,.08),.003,(0,u(-.029,.029),0))
        for y in (.28,.43,.73,.88):
            box('lime joint',mortar,(-.441,y,z),(.012,.013,.081),.0023)
    n.mesh('fired joints',mortar)
    firing_stains(stove,mortar)
    # Split across a corner and fork through the glaze.
    for x,y,z,east in [(-.57,.951,.486,False),(-.737,.951,.322,False),
                  (-.429,.814,.565,True),(-.698,.951,.57,False),(-.429,.623,.647,True)]:
        v=[]
        sign=rng.choice((-1,1))
        for j in range(14):
            dx=(j-7)*.0037*sign+u(-.005,.005)
            h=.037-j*.0057
            v.append((x,y+dx,z+h) if east else (x+dx,y,z+h))
        wire('hairline',crack,v,.00141)
        d=Vector(v[6])
        wire('hairline branch',crack,[d,d+Vector((0,-.011,.009) if east else (-.011,0,.009)),
            d+Vector((0,-.019,.01) if east else (-.019,0,.01))],.00091)


def rough_brick(ob,east,rng,chip):
    # Broken arrises on the two camera-facing sides of the shared stove.
    u=rng.uniform
    w=max(v.co.y if east else v.co.x for v in ob.data.vertices)
    d=max(v.co.x if east else v.co.y for v in ob.data.vertices)
    h=.0375
    perimeter=[]
    k=int(w*120)
    for n in range(4):
        count=(k if n%2==0 else 5)
        for j in range(count):
            a=j/count
            x,z=((-w+2*w*a,-h),(w,-h+2*h*a),(w-2*w*a,h),(-w,h-2*h*a))[n]
            loss=0
            if j==0: loss=u(.001,.006)
            if chip and n==2 and j<4:
                loss+=chip*max(0,(3.35-j)*.25)
            if chip and n==1 and j>count-3:
                loss+=chip*(1-(count-j)*.29)
            perimeter.append((x,z,loss))
    v,f=[],[]
    N=len(perimeter)
    def xyz(x,z,y):return (y,x,z) if east else (-x,y,z)
    for i,(dep,b) in enumerate(((-d,.0008),(d-.009,0),(d-.002,.0022),(d,.0063),(d,.013))):
        for j,(x,z,loss) in enumerate(perimeter):
            trim=b+loss*(.19 if i<2 else 1)+u(-.001,.001)
            xx=x*(1-trim/w)
            zz=z*(1-trim/h)
            yy=dep-(loss*.53 if i in (1,2) else 0)+u(-.001,.001)
            v.append(xyz(xx,zz,yy))
            if i:
                p=i*N+j
                q=i*N+(j+1)%N
                f.append((p-N,q-N,q,p))
    a=4*N
    v.append(xyz(u(-.015,.015),u(-.006,.006),d+u(-.001,.0015)))
    for j in range(N):
        f.append((a+j,a+(j+1)%N,len(v)-1))
    f.append(tuple(reversed(range(N))))
    ob.modifiers.clear()
    me=ob.data
    me.clear_geometry()
    me.from_pydata(v,[],f)
    me.update()
    ob.rotation_euler.y+=u(-.0065,.0065)
    ob.rotation_euler.z+=u(-.012,.012)
    ob.location.z+=u(-.0016,.0016)


def brick_shader(m):
    nt=m.node_tree
    p=craft.principled(m)
    geo=nt.nodes.new('ShaderNodeNewGeometry')
    pos=geo.outputs['Position']
    n=craft._noise(nt,19,4,coords=pos,rough=.74).outputs[0]
    fine=craft._noise(nt,248,3,coords=pos,rough=.72).outputs[0]
    a=craft._math(nt,'ADD',n,craft._math(nt,'MULTIPLY',fine,.52))
    light=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',a,.815),4.8,True)
    dark=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',.713,a),4.3,True)
    col=craft._source(nt,p.inputs['Base Color'])
    c=craft._mix_color(nt,dark,col,S.linear('#332A26'))
    c=craft._mix_color(nt,light,c,S.linear('#987F68'))
    nt.links.new(c,p.inputs['Base Color'])
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.69
    bump.inputs['Distance'].default_value=.00237
    nt.links.new(fine,bump.inputs['Height'])
    nt.links.new(craft._source(nt,p.inputs['Normal']),bump.inputs['Normal'])
    nt.links.new(bump.outputs[0],p.inputs['Normal'])


# Tools and insulating cloth ----------------------------------------------


def hanging_tools():
    # North face, with just over 12 cm before the next bench.
    for x in (-.479,-.804,-1.145):
        box('rail bracket',iron,(x,.954,.71),(.046,.014,.096),.004)
        bar('rail stay',rust,(x,.954,.724),(x,.995,.724),.01)
        for dz in (-.029,.029):
            bolt((x,.962,.71+dz),(-pi/2,0,0),.007)
    bar('tool rail',steel,(-1.172,.992,.724),(-.454,.992,.724),.009)
    for x in (-.88,-.695,-.598):
        wire('tool crook',iron,[(x,1.02,.667),(x,1.013,.654),(x,.999,.654),
             (x,.992,.67),(x,.98,.71),(x,.981,.729),(x,.99,.738),
             (x,1.001,.733),(x,1.004,.718)],.0037)
        ring('tool eye',steel,(x,1.008,.642),.016,.0036,(pi/2,0,0),16)
    # Iron fire shovel, its square blade turned and the grip dulled with use.
    axis=(-.599,1.007,.63)
    lean=-.104
    g=S._obj(PREFIX+'shovel',None,axis,(.041,lean,.285),None,C)
    disc('shovel shaft',iron,(0,0,-.15),.006,.313,parent=g)
    turn('shovel grip',wood,O,[(0,-.138),(.010,-.138),(.014,-.126),(.014,-.11),(.011,-.081),(.013,-.041),
               (.016,-.019),(.015,-.01),(.009,-.004),(0,0)],20,parent=g)
    for z in (-.129,-.012): disc('grip band',brass,(0,0,z),.014,.011,parent=g)
    blade=material('heat checked shovel','#635953',.66,.39,54,.00093,(1,1,.49),wear='#241F1D')
    box('ash shovel blade',blade,(0,0,-.358),(.113,.005,.151),.002,(-.065,0,0),g)
    for side in (-1,1):
        box('turned shovel edges',rust,(side*.055,.01,-.353),(.005,.022,.14),.002,(-.064,0,-side*.14),g)
    box('flat shovel lip',steel,(0,-.004,-.433),(.115,.007,.009),.002,parent=g)
    for z in (-.308,-.326):
        disc('tang bolt',steel,(0,.007,z),.005,.011,(pi/2,0,0),10,g)
    shovel_finish(g)
    settle(g,.27,.021,26.8)
    # Long bent poker and bound grip.
    # The poker was returned crookedly by its working end.
    hook=S._obj(PREFIX+'inverted poker',None,(-.695,1.008,.641),(-.015,.093,1.18),None,C)
    settle(hook,1.92,.028,29.3)
    g=S._obj(PREFIX+'poker',None,(.023,0,-.442),(0,pi,0),hook,C)
    wire('poker rod',iron,[(0,0,0),(0,0,-.409),(.007,0,-.433),(.018,0,-.44),(.061,0,-.448)],.0059,parent=g)
    disc('poker grip',wood,(0,0,-.085),.013,.145,parent=g)
    for z in (-.023,-.121,-.153):
        ring('poker collar',brass,(0,0,z),.0132,.0021,N=16).parent=g
    # Burnished point from raking out the grate.
    wire('poker tip',steel,[(.044,0,-.445),(.059,0,-.448),(.063,0,-.447)],.0062,parent=g)
    for i in range(6):
        ring('grip winding',rust,(0,0,-.147+i*.0045),.013,.0023,N=14).parent=g
    # Scissor tongs with actual hinge & punched jaws.
    g=S._obj(PREFIX+'tongs',None,(-.877,1.01,.632),(.043,.119,-.266),None,C)
    settle(g,2.54,.018,25.2)
    for s in (-1,1):
        v=s*.004
        wire('tong arm',iron,[(.004*s,v,0),(.033*s,v,-.03),(.035*s,v,-.065),(.016*s,v,-.184),
           (0,v,-.253),(-.049*s,v,-.371),(-.044*s,v,-.391),(-.022*s,v,-.422)],.005,parent=g)
        box('tong jaw',steel,(-.028*s,v,-.416),(.014,.021,.035),.003,(0,-.51*s,0),g)
    disc('tong pivot',brass,(0,0,-.254),.012,.024,(pi/2,0,0),14,g)
    broom()



def shovel_finish(g):
    """Mended tang and scrape marks where it drags along the firebed."""
    rng=random.Random(SEED+27)
    u=rng.uniform
    bright=material('abraded iron','#897D6F',.456,.49,82,.00057,(1,1,.19),wear='#413834')
    box('beaten tang',bright,(0,.005,-.319),(.017,.006,.072),.0024,(-.065,0,0),g)
    for side in (-1,1):
        wire('pressed rib',bright,[(side*.029,.006,-.301),(side*.033,.003,-.34),
             (side*.034,-.001,-.408)],.0029,parent=g)
    chips=Batch()
    for i in range(43):
        x=u(-.052,.052)
        z=u(-.431,-.376)
        chips.blob((x,.0025+.065*(z+.358),z),(.00092,.00045,min(u(.002,.019),z+.434)),
                  6,3,(-.065,u(-.14,.14),0),.16,rng)
    chips.mesh('blade wear',bright,False,g)
    # Singed string where a split has reopened on the wooden handle.
    wire('shovel lashing',scale,[(.0119*cos(t),.0119*sin(t),-.086+t*.00049+.002*cos(t+.11))
              for t in (i*tau/12 for i in range(77))],.00182,parent=g)
    wire('shovel split',soot,[(.004,.014,-.023),(.004,.012,-.042),(.008,.009,-.066),
           (.005,.0106,-.088),(.005,.0124,-.107)],.00104,parent=g)
    for z in (-.136,-.116,-.023):
        ring('ferrule',bright,(0,0,z),.0138,.00179,N=18).parent=g
    wire('tang binding',brass,[(.0071*cos(t),.0071*sin(t),-.156+t*.00032)
                              for t in (i*tau/12 for i in range(73))],.00116,parent=g)


def broom():
    rng=random.Random(SEED+2)
    u=rng.uniform
    straw=material('split bamboo bristles','#B5915F',.71,0,75,.0004,(1,1,.18),var=.56)
    g=S._obj(PREFIX+'hearth brush',None,(-1.015,1.005,.727),(.031,.09,-.09),None,C)
    wire('brush loop',wood,[(-.008,0,-.059),(-.018,-.01,0),(0,-.016,.016),(.018,-.01,0),(.008,0,-.059)],.0024,parent=g)
    turn('brush handle',wood,O,[(0,-.248),(.024,-.248),(.019,-.208),(.012,-.17),
        (.012,-.092),(.016,-.072),(.014,-.04),(0,-.04)],16,parent=g)
    for i in range(BRISTLES):
        a=i*2.4
        r=u(.008,.046)
        wire('brush splint',straw,[(r*.29*cos(a),r*.33*sin(a),-.204),
               (r*.53*cos(a),r*.48*sin(a),-.26),(r*cos(a)*1.49,r*.83*sin(a),u(-.38,-.347))],u(.002,.005),parent=g)
    for z in (-.227,-.239,-.25):
        ring('lashed fibre',tar,(0,0,z),.024,.005,N=15).parent=g


def heat_pad():
    rng=random.Random(SEED+8)
    u=rng.uniform
    m=ticking()
    hem=material('threadbare piping','#867B61',.78,0,72,.0005,wear='#474039')
    thread=material('walking stitch','#C3B698',.79)
    nx,ny=PACK_X,PACK_Y
    def point(x,y,k,h=0):
        # Curl over the near edge, three thicknesses slightly skewed.
        a=pi*x
        b=pi*y
        dx=(x-.5)*.136 +.0022*sin(8*b+k)+.004*sin(2*b)+(.011-.011*k)*y+.0048*k+.0047*sin(a+.7*k+b)
        d=.208*y-.139-.011*(x-.5)+.003*sin(4*a+1)+k*(.0024*sin(2*a+b*3)+.002)+.012*(k%2)*(.5-x)
        wrinkle=.0012*sin(7*a+b*3)+.0017*sin(3*a+b*5)+.0006*sin(a*17-b*9)
        seam=.00157*(sin(4*a+sin(2*b)*.35)*sin(6*b+.31*cos(2*a)))**2
        lift=.00321+.00696*k+wrinkle*(.22+.47*k)+seam*(.21+.49*k)+h
        if k==2: lift+=.0088*exp(-((x-.64+.049*sin(b))/.152)**2)*(.64+.36*sin(3*b))
        r=.016
        theta=max(0,min(1.26,d/r))
        rem=max(0,d-1.26*r)
        yy=.936+min(d,0)+(r+lift)*sin(theta)+rem*cos(theta)
        zz=Z-.022-r+(r+lift)*cos(theta)-rem*sin(theta)
        return (-.569+dx,yy,zz)
    for k in range(3):
        v,f,uv=[],[],[]
        for i in range(ny+1):
            for j in range(nx+1):
                x,y=j/nx,i/ny
                v.append(point(x,y,k))
                uv.append((x,y))
                l=len(v)-1
                if i*j: f.append((l-nx-2,l-nx-1,l,l-1))
        o=S._mesh(PREFIX+'hot pad fold',v,f,m,col=C,smooth=True)
        tex=o.data.uv_layers.new(name=PREFIX+'ticking')
        for loop in o.data.loops: tex.data[loop.index].uv=uv[loop.vertex_index]
        a=o.modifiers.new('cotton batting','SOLIDIFY')
        a.thickness=.0067
        a.offset=0
        for x in (0,1):
            wire('piping',hem,[point(x,i/ny,k) for i in range(ny+1)],.00371)
        for y in (0,1):
            wire('selvage',hem,[point(i/nx,y,k) for i in range(nx+1)],.00362)
    # Sparse running stitch, loose threads from one battered corner.
    for j in (1,2,3):
        wire('stitched channels',hem,[point(j/4-.014*sin(i*.38),i/ny,2,.00342) for i in range(ny+1)],.00059)
    loose=Batch()
    for i in range(FRINGE):
        x=u(.585,.992)
        p=Vector(point(x,1,2))
        d=u(.005,.017)
        wire('fray',thread if i%3 else hem,[p,p+Vector((u(-.003,.003),.004,-d*.38)),
            p+Vector((u(-.01,.012),u(.002,.008),-d))],u(.00042,.00085))
    for i in range(69):
        x=(i%23+.4)/23
        y=(.023,.97,.989)[i//23]
        loose.blob(point(x,y,2,.00338),(.00187,.00061,.00069),5,3,(0,0,-.23),.1,rng)
    loose.mesh('running stitches',thread,True)
    for ob in (o for o in C.objects if o.name.startswith(PREFIX+'fray')):
        ob.shape_key_add(name='hanging')
        ob.data.shape_keys.name=PREFIX+'loose ends'
        for k in range(2):
            key=ob.shape_key_add(name='wind %d'%k,from_mix=False)
            for i,p in enumerate(key.data):
                q=(i%3)**2*.25
                p.co.x+=q*(.0056 if k==0 else -.0047)*(.7+.29*cos(i*.27))
                p.co.y+=q*.0041*sin(i*.39+k)
                p.co.z+=q*.0014
            for f in range(-2,128,3):
                key.value=max(0,(-1)**k*(.64*sin(f*.23)+.23*cos(.47*f+.22)+.11*sin(.11*f)))
                key.keyframe_insert('value',frame=f)
    # An old scorch near the iron and a hasty repair in a darker
    # thread. Sample the same padded surface, including its folded lip.
    scorch=material('singed cotton','#69452E',.86,.0,143,.00038,wear='#A1865D',var=.53)
    darning=material('darn','#7D4A33',.76,.02,73,.0002,wear='#4A312A')
    patch=material('substitute cloth','#7E846F',.83,0,137,.00047,wear='#5F604F',var=.52)
    rag=random.Random(SEED+61)
    v,f=[],[]
    for j in range(10):
        for i in range(8):
            x=.183+.033*i+.019*sin(j*.42)+rag.uniform(-.009,.009)
            y=.632+.026*j+.009*cos(i*.72)+rag.uniform(-.005,.005)
            v.append(point(x,y,2,.00488))
            k=len(v)-1
            if i*j:f.append((k-9,k-8,k,k-1))
    o=S._mesh(PREFIX+'square mend',v,f,patch,col=C,smooth=True)
    o.modifiers.new('scrap','SOLIDIFY').thickness=.00184
    for k in range(7):
        x=.185+.036*k
        for y in (.636,.863):
            wire('overcast',thread,[point(x+.004,y-.018,2,.00341),point(x,y,2,.00576),
                 point(x-.016,y+.018,2,.00388)],.00087)
        y=.639+.034*k
        for x in (.19,.42):
            wire('herringbone',darning,[point(x-.026,y,2,.00365),point(x,y+.007,2,.00569),
                 point(x+.025,y+.027,2,.00342)],.00086)
    b=Batch()
    for j in range(23):
        x,y=rag.gauss(.57,.025),rag.gauss(.397,.04)
        r=rag.uniform(.0011,.0031)
        b.blob(point(x,y,2,.0035),(r,r*1.42,.00067),6,3,(0,.12,-.7),.28,rag)
    b.mesh('burnt fibres',scorch,False)
    # Bound cotton loop at the outside corner.
    wire('cloth loop',hem,[point(.09,1,2),(-.606, .984,.741),(-.616,.977,.73),
                        (-.628,.971,.738),point(.016,1,2)],.0034)


def ticking():
    # UV-controlled bands like a well washed scrap of indigo ticking.
    m=material('padded cotton','#AAA082',.83,0,35,.0008,wear='#695548',var=.4)
    nt=m.node_tree
    p=craft.principled(m)
    p.inputs['Sheen Weight'].default_value=.27
    uv=nt.nodes.new('ShaderNodeTexCoord').outputs['UV']
    s=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(uv,s.inputs[0])
    def calc(method,a,b=None):
        return craft._math(nt,method,a,b)
    def stripes(q,width):
        delta=calc('ABSOLUTE',calc('SUBTRACT',q,.5))
        pos=calc('ABSOLUTE',calc('SUBTRACT',delta,.388))
        main=calc('LESS_THAN',pos,width)
        fine=calc('LESS_THAN',calc('ABSOLUTE',calc('SUBTRACT',pos,1.75*width)),.005)
        return calc('MAXIMUM',main,fine)
    a,b=s.outputs[0],s.outputs[1]
    ink=calc('MAXIMUM',stripes(a,.024),stripes(b,.016))
    col=craft._mix_color(nt,calc('MULTIPLY',ink,.89),craft._source(nt,p.inputs['Base Color']),S.linear('#3A4B60'))
    nt.links.new(col,p.inputs['Base Color'])
    # Raised weave with a slightly skewed weft
    x=calc('SINE',calc('MULTIPLY',a,1090))
    y=calc('SINE',calc('MULTIPLY',b,1850))
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.38
    bump.inputs['Distance'].default_value=.00015
    nt.links.new(calc('MULTIPLY',x,y),bump.inputs['Height'])
    nt.links.new(craft._source(nt,p.inputs['Normal']),bump.inputs['Normal'])
    nt.links.new(bump.outputs[0],p.inputs['Normal'])
    return m


def scuttle():
    rng=random.Random(SEED+4)
    u=rng.uniform
    p=(-1.42,.832,F)
    chipped=material('scuttle enamel','#465651',.47,.35,11,.00081,wear='#8B4E32',coat=.21)
    g=turn('coal scuttle',[chipped,iron,tar],p,[(0,0,1),(.151,0,1),(.156,.008),
            (.144,.019),(.165,.303,1),(.167,.315,1),(.165,.321,1),(.161,.322,1),
            (.158,.316,2),(.159,.299,2),(.142,.01,2),(0,.009)],40,(0,0,-.21),
            warp=lambda r,z,a,j:(r+.004*sin(3*a),z+.051*cos(a) if j in range(4,10) else z))
    disc('coal fill',soot,(0,0,.239),.154,.028,N=28,parent=g)
    for s in (-1,1):
        bolt((p[0]+s*.032,p[1]+s*.159,F+.244),(-s*pi/2,0,-.21),.011)
    wire('scuttle bail',iron,[(.172*sin(pi*i/22),.175*cos(pi*i/22),.249-.104*sin(pi*i/22)) for i in range(23)],.004,parent=g)
    for m in (coal,soot,clinker):
        b=Batch()
        for i in range((FUEL+2-(coal,soot,clinker).index(m))//3):
            k=3*i+(coal,soot,clinker).index(m)
            a=k*2.4
            r=.112*sqrt(k/FUEL)
            w=u(.035,.054)
            b.blob((r*cos(a),r*sin(a),.319-.065*(r/.122)**2+.023*cos(a)),
                   (w,w*.91,w*.96),8,4,(u(-1,1),u(-1,1),a),.39,rng)
        b.v=[(x*min(1,.154/max(.001,sqrt(x*x+y*y))),y*min(1,.154/max(.001,sqrt(x*x+y*y))),z)
             for x,y,z in b.v]
        b.mesh('cracked fuel',m,parent=g)
    for i in range(5):
        a=i*2.4
        wire('fresh cleavage',steel,[(.063*cos(a),.063*sin(a),.316),
            (.075*cos(a+.2),.075*sin(a+.2),.357),(.089*cos(a),.089*sin(a),.327)],.0018,parent=g)
    for i,(x,y,a) in enumerate([(-1.612,.317,-.19),(-1.496,.322,.11),(-1.543,.315,.98),(-1.584,.485,.36)]):
        # Half bricks, split with a bolster, top one set across the joint.
        b=box('broken firebrick',baked,(x,y,F+.0345+(.068 if i==2 else 0)),
              (.089,.145,.069),.004,(0,0,a))
        for v in b.data.vertices:
            if v.co.y>0:v.co.y-=u(0,.031)
            v.co.x+=u(-.002,.002)


# West wall --------------------------------------------------------------


def flue():
    rng=random.Random(SEED+3)
    # Rolled, sleeved sections linked to an exhaust thimble through the wall.
    x,y=WEST+.15,.64
    metal=material('smokepipe','#615D58',.47,.62,7,.00081,(1,1,.39),wear='#875136',var=.6)
    heights=FLUE_LEVELS
    bar('breeching',tar,(x,y,.674),(-1.197,y,.674),.086,28)
    for xx in (-1.559,-1.417,-1.235):
        disc('joint',iron,(xx,y,.674),.095,.028,(0,pi/2,0),28)
    box('cleanout base',iron,(x,y,.677),(.202,.212,.182),.012)
    for i,(l,h) in enumerate(zip(heights,heights[1:])):
        r=.087+rng.uniform(-.002,.002)
        turn('smoke flue',metal,(x,y,0),[(r-.003,l-.005),(r,l-.005),(r,l+.012),(r+.0009,h),
             (r+.001,h+.005),(r-.004,h+.005)],32,warp=lambda r,z,a,j:(r+.002*sin(a*4+z*3),z))
        t=.85+rng.random()*.98
        wire('lock seam',iron,[(x+r*cos(t),y+r*sin(t),h),(x+(r-.002)*cos(t),y+(r-.002)*sin(t),l)],.003)
        if i:
            disc('collar',iron,(x,y,l),.097,.044,N=36)
            for z in (l-.017,l+.017): ring('bead',rust if i%2 else steel,(x,y,z),.096,.0036,N=32)
            for a in (-.49,.26,1.27,2.09):
                bolt((x+.096*cos(a),y+.096*sin(a),l),(0,pi/2,a),.0054,iron if i%2 else steel)
        if i in (1,4):
            box('standoff',iron,(WEST+.037,y,l),(.072,.037,.039))
            box('strap backer',rust,(WEST+.024,y,l),(.015,.335,.054))
            for s in (-1,1):
                bolt((WEST+.032,y+s*.132,l),(0,pi/2,0),.009)
    box('flue return',iron,(WEST+.125,y,2.54),(.248,.208,.2),.017)
    box('chimney sleeve',rust,(WEST+.016,y,2.515),(.028,.342,.262),.011)
    for z in (.665,2.54):
        box('hinged cleanout',metal,(x,y+.106,z),(.151,.012,.137),.007)
        bar('hinged tab',rust,(x-.084,y+.118,z+.062),(x+.05,y+.118,z+.062),.009)
        box('catch plate',iron,(x+.015,y+.119,z-.049),(.027,.014,.057))
        bolt((x+.015,y+.128,z-.05),(-pi/2,0,0),.008)
    for i,(z,t) in enumerate(((1.121,.535),(1.792,1.42))):
        # Form each repair around the pipe. Rivets on its four corners.
        v,f=[],[]
        for k in range(11):
            a=t-.58+k*.116
            for j in (-1,1):
                v.append((x+.092*cos(a),y+.092*sin(a),z+j*.074+k*.0016))
            if k: f.append((2*k-2,2*k,2*k+1,2*k-1))
        ob=S._mesh(PREFIX+'flue repair',v,f,rust if i else steel,col=C,smooth=True)
        mod=ob.modifiers.new('gauge','SOLIDIFY')
        mod.thickness=.004
        S._bevel(ob,.0011)
        for a in (t-.46,t+.46):
            for h in (-.052,.057):
                bolt((x+.092*cos(a),y+.092*sin(a),z+h),(0,pi/2,a),.005,rust)
    splash(rng)


def splash(rng):
    u=rng.uniform
    m=material('blackened zinc','#494441',.55,.43,9,.0008,(1,1,.31),wear='#2E2927',var=.64)
    box('splash guard',tar,(WEST+.0055,.642,1.319),(.011,.846,1.69),.003)
    tile=material('scorched tile','#9D9077',.49,.04,14,.0012,(1,1,.49),wear='#514038',coat=.13,var=.58)
    for j in range(SHEET_PAIRS):
        h=.591+j*.232
        for k in range(2):
            y=.438+k*.402
            use=tile if j<2 or j==3 and k else (iron if j==4 and not k else m)
            box('splash lap',use,(WEST+u(.012,.015),y+u(-.002,.002),h),(.012,.399,.227),
                 .003,(u(-.011,.011),0,0))
            for side in (-1,1):
                bolt((WEST+.021,y+side*.158,h+.087),(0,pi/2,0),.0066,rust if j%2 else iron)
    for y in (.235,1.049): bar('sheet bead',iron,(WEST+.022,y,.484),(WEST+.022,y,2.168),.008)
    for y,z in ((.301,1.869),(.948,1.528),(.35,1.667)):
        box('wall hook plate',rust,(WEST+.022,y,z),(.013,.038,.083),.004)
        for dz in (.03,-.03): bolt((WEST+.031,y,z+dz),(0,pi/2,0),.005)
        wire('pot hook',iron,[(WEST+.027,y,z),(WEST+.071,y,z-.058),(WEST+.095,y,z-.06),
                              (WEST+.105,y,z-.049),(WEST+.107,y,z-.02)],.006)


def wall_history():
    # Pack one continuous rain-of-condensate texture across the whole guard.
    plates=[o for o in C.objects if o.name.startswith(PREFIX+'splash lap')]
    bolts=[(x*1000-220,(.678+.232*i-.47)*1000) for i in range(SHEET_PAIRS) for x in (.28,.596,.682,.998)]
    sheet=oxide_tracks(850,1740,bolts,15)
    variants={}
    for o in plates:
        old=o.active_material
        if old not in variants:
            mat=old.copy()
            mat.name=PREFIX+'scorched '+old.name[5:]
            skin_shader(mat,sheet,.83,'#271F1B','#A6532A','#B2AEA0')
            variants[old]=mat
        o.active_material=variants[old]
        uv=o.data.uv_layers.new(name=PREFIX+'guard')
        for loop in o.data.loops:
            v=o.data.vertices[loop.vertex_index].co
            uv.data[loop.index].uv=((o.location.y+v.y-.22)/.85,(o.location.z+v.z-.47)/1.74)
    bolts=[(x,(h-.63)*1000) for h in (.907,1.288,1.612,1.954,2.262) for x in (23,112,169,511)]
    pipe=oxide_tracks(552,1960,bolts,16,True)
    sections=[o for o in C.objects if o.name.startswith(PREFIX+'smoke flue')]
    skin_shader(sections[0].active_material,pipe,.94,'#211D1C','#B96539','#B4A894')
    for ob in sections:
        uv=ob.data.uv_layers.new(name=PREFIX+'rolled zinc')
        for p in ob.data.polygons:
            for j in p.loop_indices:
                x,y,z=ob.data.vertices[ob.data.loops[j].vertex_index].co
                a=(atan2(y,x)/tau)%1
                if p.index%32==31 and a<.05:a=1.
                uv.data[j].uv=(a,(z-.63)/1.96)
    # Narrow casting left hanging on a hook. The worn insert has a filed notch
    # and three lugs for the smaller kettle.
    g=S._obj(PREFIX+'reducer',None,(WEST+.077,.948,1.362),(-.067,.024,-.157),None,C)
    rings=[(.085,-.004),(.098,-.004),(.104,-.002),(.105,.003),(.102,.006),
           (.091,.006),(.085,.004),(.083,.001),(.085,-.004)]
    turn('kettle insert',iron,O,rings,48,(0,pi/2,0),g,
        lambda r,z,a,j:(r-.004*exp(-220*(1-cos(a+1.22))),z))
    for a in (.48,2.574,4.669):
        box('trivet lug',rust,(.002,.083*cos(a),.083*sin(a)),(.013,.034,.023),.002,(a,0,0),g)
        disc('rest',steel,(.009,.09*cos(a),.09*sin(a)),.006,.004,(0,pi/2,0),10,g)


def oxide_tracks(width,height,bolts,seed,is_pipe=False):
    rand=np.random.default_rng(SEED+seed)
    rng=random.Random(SEED+seed)
    u=rng.uniform
    def mist(x,y):return grain(height,width,x,y,rand)
    pepper=rand.standard_normal((height,width),dtype='f')
    bloom=mist(74,230)*.65+mist(33,44)*.58+mist(9,11)*.29+pepper*.25
    rain=mist(18,142)*.53+mist(4,67)*.34+mist(3,5)*.33
    dark=np.clip(.3+.41*bloom+.19*rain,0,1)
    oxide=np.clip((.41*bloom+rain*.52-.31)*.45,0,1)
    glint=np.clip((pepper*.5-bloom*.4-.97)*.58,0,1)
    rust=np.zeros_like(dark)
    for x,y in bolts:
        w=u(6,21)
        stroke(dark,x,y,w*2.6,w*2.6,.86)
        stroke(rust,x,y,w*1.25,w*1.38,.97)
        l=u(45,239)
        for i in range(rng.randint(2,5)):
            start=x+u(-w,w)
            slope=u(-.05,.05)
            for j in range(0,int(l*u(.14,1)),6):
                xx=start+j*slope+sin(j*.076)
                a=1-j/l
                stroke(rust,xx,y-j,u(2.,7.8)*sqrt(a),u(5,19),u(.47,.96)*sqrt(a))
                stroke(dark,xx-3,y-j,u(4.,19.)*sqrt(a),u(14,35),u(.46,.86)*sqrt(a))
        for j in range(48):
            r=u(.61,4)
            stroke(rust,rng.gauss(x,16),rng.gauss(y,19),r,r*u(.56,1.4),u(.22,.81))
    for i in range(134):
        xx,yy=u(0,width),u(0,height)
        a=u(-1.29,1.24)
        for j in range(3):
            stroke(glint,xx+u(-7,7),yy+u(-7,7),u(9,42),u(.44,1.26),u(.17,.62),a+u(-.09,.09))
    oxide+=rust*np.clip(1.24+.34*bloom+pepper*.36,.05,1.52)
    return packed_image('flue oxides' if is_pipe else 'guard oxide',dark,oxide,glint)


def palm_fan():
    # Palm-leaf coal fan drying on the high hook. There is only a narrow
    # pocket between the splash shield, the flue and the top of the kettle.
    leaf=material('fan palm','#A88A56',.71,.0,27,.00062,(1,1,.34),wear='#715534',var=.48)
    edge=material('bound edge','#735136',.67,.04,86,.00048,wear='#382C29')
    sun=material('split rib','#CAAF7B',.59,.04,56,.00056,(1,1,.3),wear='#836A45')
    old=material('old ribs','#987341',.71,.0,46,.00045,(1,1,.26),wear='#765130')
    g=S._obj(PREFIX+'coal fan',None,(WEST+.096,.35,1.609),O,None,C)
    rng=random.Random(SEED+14)
    u=rng.uniform
    # Slight response to the draught with the loop as pivot.
    for f,roll,yaw in [(-5,-.044,.464),(11,-.059,.445),(36,.019,.34),(48,.032,.418),
            (59,.009,.484),(78,-.036,.51),(101,-.062,.423),(123,-.018,.372)]:
        g.rotation_euler=(roll,-.067+.012*cos(f*.125),yaw+.094)
        g.keyframe_insert('rotation_euler',frame=f)
    wire('fan lanyard',edge,[(.005*sin(a),.0115*sin(a),-.021+.032*cos(a)) for a in (tau*j/22 for j in range(22))],.0027,True,g)
    turn('bamboo shank',[old,sun],O,[(0,-.251),(.004,-.243),(.009,-.18,1),(.009,-.151),
           (.008,-.095),(.0086,-.067),(.0095,-.064,1),(.0095,-.06),(.008,-.058),(.007,-.042),(0,-.039)],16,parent=g)
    for h in (-.156,-.052):
        wire('rattan lash',edge,[(.0095*cos(t),.0095*sin(t),h+t*.00041) for t in (j*tau/13 for j in range(57))],.00139,parent=g)
    pleats=PALM_PLEATS
    def point(a,t):
        theta=a*2.85
        r=t*(1+.035*sin(5*theta)+.014*cos(11*theta))
        rad=.122*r
        y=rad*sin(theta)
        z=-.173-rad*(.745+1.064*cos(theta))-.015*r*abs(sin(theta))
        x=.016*(1-cos(theta*1.6))*t*t+.0036*t*cos(a*pi*pleats)+.0037*t*sin(theta*5)
        return x,y,z
    v,f=[],[]
    for i in range(pleats*2+1):
        a=(i-pleats)/pleats
        for j in range(11):
            t=.031+.969*j/10
            v.append(point(a,t))
            k=len(v)-1
            if i and j: f.append((k-12,k-1,k,k-11))
    obj=S._mesh(PREFIX+'pleated palm',v,f,leaf,col=C,parent=g)
    obj.data.materials.append(old)
    for p in obj.data.polygons:
        if p.index//10 in (5,9,10,22,24,25,31,46,52,58,67): p.material_index=1
    obj.modifiers.new('leaf','SOLIDIFY').thickness=.00081
    for s in (-1,1):
        wire('trim',edge,[point(s,t/10) for t in range(11)],.0023,parent=g)
    wire('reed binding',edge,[point((i-pleats)/pleats,1) for i in range(2*pleats+1)],.003,parent=g)
    for i in range(1,2*pleats,2):
        a=(i-pleats)/pleats
        wire('palm rib',sun if i%3 else old,[point(a,t/10) for t in range(1,11)],u(.00081,.00148),parent=g)
        if i%4==1: continue
        p=Vector(point(a,1))
        q=Vector(point(a,.96))
        n=Vector((.004,0,0))
        wire('edge ties',sun,[q+n,p*1.005+n,p*1.005-n,q-n],.00128,parent=g)
    for j in range(9):
        p=Vector(point(u(-.74,-.59),1))
        wire('palm split',old,[p,p+Vector((.004,-.007,-.002)),p+Vector((.007,u(-.021,-.009),-.008))],.00089,parent=g)


def kettle():
    # Perched on a bridge on the old range, tight to wall.
    box('kettle shelf',iron,(-1.485,.379,.816),(.583,.311,.023),.006)
    for y in (.273,.484):
        bar('shelf support',rust,(-1.749,y,.803),(-1.208,y,.549),.012)
    p=(-1.439,.377,.8275)
    m=material('boiled enamel','#56766B',.365,.34,18,.00071,wear='#45342D',coat=.36,var=.56)
    lid=material('kettle lid','#848079',.33,.74,34,.00037,(1,1,4),wear='#544033')
    def dent(r,z,a,j):
        return r+.0017*sin(4*a+z*21)+.00074*sin(9*a)-.009*exp(-38*(1-cos(a-1.23))-((z-.101)/.032)**2),z
    g=turn('enamel kettle',[m,tar,steel],p,[(0,0,1),(.098,0,1),(.119,.004,1),(.127,.013,1),(.132,.032),
        (.133,.061),(.131,.098),(.126,.131),(.114,.149),(.092,.166),(.078,.169),(.078,.183,2),
        (.082,.185,2),(.081,.19,2),(.076,.191),(0,.19)],64,(0,0,.52),warp=dent)
    turn('kettle cover',[lid,iron],(0,0,.19),[(0,0),(.074,0),(.077,.003),(.077,.007),(.069,.009),
         (.043,.018),(.025,.02),(.017,.022,1),(.014,.031,1),(.021,.037,1),(.02,.044,1),(0,.046)],44,parent=g)
    for s in (-1,1):
        box('kettle ear',iron,(s*.112,0,.149),(.021,.024,.049),.005,parent=g)
        disc('handle pin',brass,(s*.115,0,.17),.011,.038,(0,pi/2,0),14,g)
    wire('kettle hoist',iron,[(.119*cos(t*pi/32),.028*sin(t*pi/32),.166+.158*sin(t*pi/32)) for t in range(33)],.006,parent=g)
    wire('ebonised handle',tar,[(.119*cos(t*pi/32),.028*sin(t*pi/32),.166+.158*sin(t*pi/32)) for t in range(10,23)],.014,parent=g)
    # Draw the rising spout in decreasing sections; leave a dark opening.
    v,f=[],[]
    route=[(.094,.063,.045),(.135,.069,.042),(.154,.082,.036),(.168,.103,.031),
         (.177,.133,.026),(.195,.166,.022),(.217,.184,.020),(.22,.186,.022),(.223,.189,.02),(.221,.187,.017),(.206,.173,.016)]
    for i,(y,z,r) in enumerate(route):
        a=.16+(min(i,5)/5)*.88 if i<6 else .682
        for j in range(24):
            t=j*tau/24
            v.append((r*cos(t),y-r*sin(t)*sin(a),z+r*sin(t)*cos(a)))
            if i:
                k=i*24+j
                l=i*24+(j+1)%24
                f.append((k-24,k,l,l-24))
    sp=S._mesh(PREFIX+'spout',v,f,m,parent=g,col=C,smooth=True)
    sp.data.materials.append(steel)
    sp.data.materials.append(soot)
    for face in sp.data.polygons:
        if face.index>=24*6: face.material_index=1 if face.index<24*9 else 2
    # Dark iron inside the cream ground coat where the green has gone.
    # Find the actual wall after denting so the edge is flush to the enamel.
    tree=pan_tree(g)
    rng=random.Random(SEED+62)
    for j,(a,z,r) in enumerate(((1.31,.126,.006),(-1.05,.062,.0042),(.21,.101,.0057),
                                 (.86,.049,.0049),(-.21,.067,.0032),(.77,.14,.0026))):
        b,c=Batch(),Batch()
        for k in range(8):
            t=a+.023*k
            h=z+r*(.53*sin(k*1.53)+rng.uniform(-.39,.42))
            w=r*rng.uniform(.44,1.11)
            p=on_pot(tree,t,h)
            b.blob(p,(.00087,w,w*.95),7,3,(0,0,t),.28,rng)
            q=p+Vector((.00068*cos(t),.00068*sin(t),0))
            c.blob(q,(.00084,w*.87,w*.73),7,3,(0,0,t),.31,rng)
        b.mesh('exposed ground',scale,parent=g)
        c.mesh('enamel loss',rust if j%3 else iron,parent=g)
        if j in (2,3,4):
            wire('stained chip',rust,[on_pot(tree,a+.068+.006*sin(l*1.1),z-l*.003)
                 for l in range(6+j%3)],.00086,parent=g)
    kettle_detail(g,dent)


def kettle_detail(g,dent):
    # Battered enamel with two worn painted pinstripes below shoulder.
    ivory=material('old kettle pinline','#BCB69C',.41,.17,38,.00027,wear='#444C38',coat=.31)
    willow=material('wrapped willow','#956239',.514,.07,81,.00036,wear='#493124',var=.54)
    for h,r,w in ((.135,.1236,.00135),(.129,.1264,.00061)):
        # Follow the same dent function as the body; set a little into the side.
        pts=[]
        for i in range(80):
            t=i*tau/80
            rr,z=dent(r,h,t,0)
            pts.append((rr*cos(t),rr*sin(t),z))
        wire('pinstripe',ivory,pts,w,True,g)
    # The old bail was insulated with split cane. Outside faces wear faster.
    pts=[]
    for j in range(362):
        phi=j*tau/12
        t=pi*(10.1+11.8*j/361)/32
        r=.0142+.00072*sin(3.47*phi)
        pts.append(((.119+r*cos(phi))*cos(t),.028*sin(t)+r*sin(phi),.166+(.158+r*cos(phi))*sin(t)))
    wire('insulation',willow,pts,.00243,parent=g)
    for j in (10.25,21.75):
        a=j*pi/32
        pts=[((.119+.016*cos(t))*cos(a),.028*sin(a)+.016*sin(t),
            .166+(.158+.016*cos(t))*sin(a)) for t in (tau*j/13 for j in range(13))]
        wire('insulation tie',tar,pts,.0023,True,g)
    for s in (-1,1):
        disc('pivot washer',iron,(s*.134,0,.17),.012,.003,(0,pi/2,0),18,g)
        disc('pivot screw',steel,(s*.137,0,.17),.0075,.006,(0,pi/2,0),16,g)
        box('screw slot',tar,(s*.1402,0,.17),(.0006,.012,.0018),.0002,(s*.513,0,0),g)
    ring('cover welt',steel,(0,0,.196),.075,.002,N=48).parent=g
    for j in range(3):
        phi=.41+j*.178
        disc('steam hole',soot,(.053*cos(phi),.053*sin(phi),.2049),.0034,.0014,
             (0,.32,phi),10,g)
    disc('kettle knob cap',brass,(0,0,.236),.0076,.0016,N=16,parent=g)
    ring('foot welt',iron,(0,0,.009),.123,.004,N=42).parent=g
    # Floury carbonate deposits on the lip of the spout.
    b=Batch()
    rng=random.Random(SEED+26)
    for j in range(25):
        a=rng.uniform(-2.66,-.94)
        b.blob((.021*cos(a),.222-.013*sin(a),.188+.016*sin(a)),
               (.0014,.0015,.0018),5,3,noise=.32,rng=rng)
    b.mesh('kettle chalk',scale,False,g)

def ear_wrap(vessel):
    """Short replacement wrap, slipped back far enough to expose the weld.
    Riven cane flattened on the hot iron, two bindings and a lifted fibre."""
    rng=random.Random(SEED+40)
    u=rng.uniform
    brown=material('singed rattan','#875023',.48,.04,91,.00032,(1,5,1),wear='#533516',var=.62,coat=.12)
    straw=material('split cane','#BB864D',.49,.025,71,.00026,(1,5,1),wear='#895325',var=.52)
    cord=material('tarred whipping','#463429',.67,.12,129,.00054,wear='#927042',var=.65)
    braid=material('binding wire','#AD6940',.38,.78,69,.00028,wear='#4F644D')
    g=S._obj(PREFIX+'handle repair',None,(.278,0,.325),O,vessel,C)
    # A dark cotton foundation exposed by a broken winding. Keep each
    # winding's edge rounded. Ribs run along the grain and thin near the tail.
    disc('scorched underwrap',cord,(0,-.005,0),.0108,.070,(pi/2,0,0),20,g)
    for j in range(14):
        wide=u(.00204,.00257)
        y=-.0396+j*.00486+(.002 if j>=9 else 0)
        r=u(.0116,.0127)
        v,f=[],[]
        for i in range(19):
            a=tau*i/18
            for dh,dr in ((-1,-.0016),(-1,-.00049),(-.83,.0001),(.07,.00037),
                      (.82,0),(1,-.00058),(.96,-.0016),(-1,-.0016)):
                d=r+dr+.00048*sin(2*a+1.3*j)+.00021*cos(5*a-j)
                v.append((d*cos(a),y+dh*wide+.00486*i/18+.00064*sin(a+.56*j),d*sin(a)))
                l=len(v)-1
                if i and l%8: f.append((l-9,l-8,l,l-1))
        ob=S._mesh(PREFIX+'cane lap',v,f,straw if j in (1,6,9,10,12) else brown,parent=g,col=C,smooth=True)
        for k in range(2):
            a0=u(-2,2)
            pts=[]
            for i in range(9):
                a=a0+i*.43
                d=r+.00031+.00048*sin(2*a+1.3*j)+.00021*cos(5*a-j)
                pts.append((d*cos(a),y+(.0009 if k else -.00066)+.00486*a/tau+.00064*sin(a+.56*j),d*sin(a)))
            wire('cane splits',straw if k else cord,pts,.00024,parent=g)
    for j,y in enumerate((-.0408,-.0386,.0313,.0336,.0357)):
        wire('bound ends',cord if j<2 else braid,
             [(.01246*cos(a),y+.00061*sin(a+.5*j),.01264*sin(a))
                for a in (tau*i/17 for i in range(17))],.00148,True,g)
    for q in (-1,1):
        pts=[(.011,.032+.002*q,.006),(.014,.033+.001*q,.008)]
        for i in range(8):
            pts.append((.014+.00054*i,.033+.0011*q*cos(i*1.6),.009+.0011*q*sin(i*1.6)+.00068*i))
        pts.extend([(.018,.034+.003*q,.014),(.016,.039+.005*q,.009)])
        wire('clipped wire',braid,pts,.00108,parent=g)
    # Two ends lifting on the camera side of the handle.
    for i in range(3):
        pts=[(.012,-.031-i*.001,0),(.013,-.031-i*.001,.007),(.011,-.032-i*.002,.014),
             (.005,-.035-i*.0027,.017),(-.002,-.039-i*.003,.018+i*.00165)]
        wire('cane peel',straw if i!=2 else brown,pts,.00074,parent=g)


def scrubbed_wall(grime,chalk,scrape,tex,course,medium):
    """Large readable grease and salt shapes, broken up at three finer
    scales, kept in the existing packed image. Heights in map pixels."""
    rng=random.Random(SEED+41)
    u=rng.uniform
    def px(a):return a%tau*MAP_W/tau
    # Spatter in constellations with little rims left round the larger ones.
    for a,h,s,n in ((-.6,544,1.1,56),(-1.47,361,.95,38),(-1.8,689,.91,33),
                     (-1.08,196,1.35,34),(.76,587,1.32,58),(1.72,297,1.16,51),
                     (1.21,711,1.06,36),(-.46,228,1.22,39),(2.25,528,.76,24)):
        for k in range(n):
            x,y=rng.gauss(px(a),52*s),rng.gauss(h,37*s)
            if not 95<y<772:continue
            r=(1.2+u(0,1)**3*7)*s
            stroke(grime,x,y,r*1.55,r*1.8,u(.56,1.32))
            if k%3:
                stroke(chalk,x-r*.49,y-r*.55,r*.81,r*.61,u(.36,1.32),u(-.55,.45))
    # Darkened trails beneath the rolled seam and rivets with beaded shoulders.
    for a,y0,h,w in ((-.346,539,296,22),(-1.672,779,502,9),(-.86,779,132,10),
                     (.311,534,315,16),(1.645,779,329,13),(1.49,778,103,6),(.879,775,165,7)):
        ax=px(a)
        for branch in range(4):
            l=int(h*(1 if branch==0 else u(.25,.89)))
            x0=ax+branch*w*.79+u(-5,4)
            drift=u(-11,12)
            for j in range(0,l,3):
                t=j/l
                x=x0+drift*t+3.7*sin(j*.028+a)+.98*cos(j*.086)
                r=w*(.61+.13*sin(j*.089))*(1-.66*t)*(1 if branch==0 else u(.25,.63))
                stroke(grime,x,y0-j,r*1.54,9,u(.84,1.22) if not branch else u(.38,.74))
                if j%12 and branch!=2:
                    stroke(chalk,x+.99*r,y0-j,u(1,3.3),u(3,10),u(.44,1.11))
            stroke(grime,x,y0-j,r*1.62,2*r,1.24)
            stroke(chalk,x-.7,y0-j-r,r*.95,r*.74,1.17)
    # Dry patches left by a pot scourer. Group scratches on a single broad
    # elliptical path with a second, softer pressure mark under each.
    for a,y,s,tilt in ((-.84,273,.62,.96),(-1.58,475,.65,-.51),(.72,359,.93,-.42),
                       (1.49,407,.67,.07),(-.49,506,.56,-.18),(1.84,234,.73,.25)):
        for i in range(8):
            r=u(117,156)*s
            start=u(-.46,.55)
            end=u(1.31,2.49)
            w=u(.48,2.6)
            c,sn=cos(tilt),sin(tilt)
            for phi in np.arange(start,end,.081):
                xx,yy=r*cos(phi),.58*r*sin(phi)
                x=px(a)+xx*c-yy*sn
                z=y+xx*sn+yy*c
                ang=atan2(.58*cos(phi),-sin(phi))+tilt
                stroke(scrape,x,z,11,w,u(.23,.68),ang)
                if i%3==0:stroke(scrape,x,z,17,w*5,.097,ang)
    # Old palm smuts on each side of the bracket offset from the bright
    # heel of the last wet wipe. Keep the pad pattern broken at the tips.
    for a,y,d in ((-.516,624,-.49),(-.64,614,-.54),(-.731,608,-.51),
                 (.56,694,.63),(.68,679,.55),(.805,652,.62),(-1.86,723,-.51)):
        x=px(a)
        stroke(grime,x,y,24,55,.65,d)
        for j in range(18):
            dx=u(-19,19)
            dy=u(-34,28)
            stroke(grime,x+dx*cos(d)-dy*sin(d),y+dx*sin(d)+dy*cos(d),
                   u(.8,4),u(16,33),u(.35,.81),d+u(-.06,.06))
        stroke(scrape,x+16,y-20,9,43,.41,d)
    # Lower carbon bloom advances unevenly into the silver. The coating
    # flakes in islands on the two wiped sides, exposing charcoal below.
    y=np.arange(MAP_H,dtype='f')[:,None]
    border=185+course*49+medium*23+tex*11
    for a,h,w in ((.65,72,25),(.841,51,9),(1.609,104,24),(1.47,71,12),
                  (-1.86,46,29),(-1.2,98,31),(-.41,67,23),(-.79,55,13)):
        x=px(a)
        for j in range(0,h,4):
            u0=x+.123*j+3*sin(j*.13)
            stroke(grime,u0,146+j,w*(1-.69*j/h),17,u(.57,1.24))
            for i in range(3):
                stroke(grime,rng.gauss(u0,w*.62),147+j,u(2,9),u(3,11),u(.6,1.12))
    grime+=np.clip((border-y)*.107,0,1)*np.clip(.65+.36*tex+.21*course,.04,1)
    chalk+=np.clip(1-abs(y-border)/19,0,1)*np.clip(.26*tex+.12,.0,.51)



def firing_stains(stove,mortar):
    """Continuous fan over brick and pointing. Unfold both visible faces
    at the angle iron, using mm from the south edge as the horizontal axis."""
    rng=random.Random(SEED+44)
    rand=np.random.default_rng(SEED+44)
    u=rng.uniform
    w,h=1540,674
    x=np.arange(w,dtype='f')
    z=np.arange(h,dtype='f')[:,None]
    dust=grain(h,w,26,43,rand)
    chips=grain(h,w,7,8,rand)
    fine=rand.standard_normal((h,w),dtype='f')
    wear=.58*dust+.44*chips+.35*fine
    # The cool door jamb is a different colour from the smoke stain
    # which opens out toward the front edge of the hotplate.
    offset=x-376+.22*(z-440)+24*wear
    fan=np.clip((z-268+wear*39)/158,0,1)*np.clip((232-abs(offset)+.26*(z-461))/135,0,1)
    leak=np.clip((z-415+63*wear)/268,0,1)
    sootmask=np.clip(fan*(.96+.15*wear)+.61*leak,0,1)
    sootmask+=.57*np.clip((89-z+wear*30)/65,0,1)
    chipsmask=.43*np.clip(wear-.84,0,1)
    # Leached lime around mortar at the weak corner. Dark runs track the
    # corners of the pan, pale crusts on the side of the hearth.
    lime=np.clip((np.cos((z-1+2*chips+fine)*tau/81)-.83)*4,0,1)
    lime*=np.clip(.42+.31*dust+.26*wear,.0,.72)
    for x0,y0,length in ((175,196,127),(548,248,192),(701,638,314),(812,647,281),
                         (857,648,166),(1072,607,192),(1201,653,133),(529,489,68)):
        for k in range(5):
            top=x0+u(-19,19)
            l=length*(1 if not k else u(.18,.84))
            for j in range(0,int(l),5):
                a=1-j/l
                xx=top+2.3*sin(.052*j)+.016*j+u(-2.,2.)
                stroke(sootmask,xx,y0-j,6+u(5,19)*a,14,u(.53,1))
                stroke(lime,xx+9,y0-j,u(2,6)*sqrt(a),9,u(.2,.75)*sqrt(a))
    mask=packed_image('drawer smoke',sootmask,lime,chipsmask)
    blocks=[o for o in stove.children if o.name.startswith((PREFIX+'kiln_course',PREFIX+'kiln_jamb',PREFIX+'kiln_end'))]
    pointing=[o for o in C.objects if o.name.startswith((PREFIX+'lime joint',PREFIX+'fired joints'))]
    targets=[(-.55,.915,.567),(-.82,.915,.405),(-.465,.805,.325)]
    for point,hue in zip(targets,('#AB7658','#AC8A62','#9C6954')):
        o=min(blocks,key=lambda b:(b.location+stove.location-Vector(point)).length)
        rep=material('salvaged brick',hue,.82,.02,29,.0033,(1,1,1.5),wear='#704936',var=.42)
        brick_shader(rep)
        o.active_material=rep
    for m in {o.active_material for o in blocks+pointing}:
        skin_shader(m,mask,.93,'#1C1918','#B59D7B','#CD9161')
    for o in blocks+pointing:
        me=o.data
        uv=me.uv_layers.new(name=PREFIX+'kiln face')
        mat=o.parent.matrix_basis@o.matrix_basis
        for l in me.loops:
            p=mat@me.vertices[l.vertex_index].co
            # When both faces share a corner, the second term stays small.
            t=(p.y-.21) if p.x+.43>p.y-.95 else .74-(p.x+.43)
            uv.data[l.index].uv=((t+.009)/1.54,(p.z-.12)/.674)


def charge_detail():
    rng=random.Random(SEED+46)
    u=rng.uniform
    # The fractured faces of an almost spent layer project just between
    # the bars. Keep them dark enough to silhouette against the live bed.
    grey=material('spent ash','#A79D8F',.84,.037,98,.0014,wear='#3C3330',var=.64)
    live=bpy.data.materials[PREFIX+'EMIT_kiln_ember']
    deep=bpy.data.materials[PREFIX+'EMIT_banked']
    for i in range(17):
        y=.58+(.5+rng.randrange(-3,3))*.041+u(-.005,.005)
        z=u(.312,.435)
        b=Batch()
        r=u(.007,.016)
        b.blob((-.435,y,z),(.011,r*.94,r*1.21),7,4,(u(-1,1),u(-1,1),0),.34,rng)
        o=b.mesh('split ember',[soot,clinker,coal][i%3])
        for mat in (grey,deep,live):o.data.materials.append(mat)
        for poly in o.data.polygons:
            poly.material_index=rng.choice([0,0,0,1,1,2,3] if poly.normal.z>.15 else [0,0,2,0])
    # Four brief red sparks entrained in the updraught, then cooling on
    # the firebox. Fine enough to disappear before crossing the range edge.
    for j,t in enumerate((9,41,69,104)):
        m=material('EMIT_char speck','#753F2F',.67,emit=((1,.208,.021),2.3))
        strength=craft.principled(m).inputs['Emission Strength']
        b=Batch()
        b.blob(O,(.00145,.00168,.0036),6,3,noise=.25,rng=rng)
        o=b.mesh('lifted char',m)
        y=.58+(j-1.5)*.041
        z=u(.373,.45)
        for i in range(-1,13):
            d=i/24
            o.location=(-.433+.048*(1-exp(-7*d)),y+.082*d+.004*sin(i*.84),z+.72*d-.51*d*d)
            o.rotation_euler=(d*3,d*.42,j+i*.68)
            o.scale=(max(.001,min(1.,(12-i)/6,(i+1)*.84)),)*3
            for p in ('location','scale','rotation_euler'):o.keyframe_insert(p,frame=t+i)
            strength.default_value=max(.01,7.4-.084*i*i)
            strength.keyframe_insert('default_value',frame=t+i)
    # A scuffed floor spill. Keep the very thin tail out of the aisle.
    bed=material('cinder heap','#827462',.93,0,92,.0016,wear='#433C35',var=.77)
    v,f=[],[]
    def depth(x,y):
        return .017*exp(-((x+.419)/.025)**2-((y-.719)/.066)**2)+.007*exp(-((x+.413)/.02)**2-((y-.563)/.044)**2)
    for i in range(32):
        for j in range(8):
            x=-.441+.0092*j+u(-.002,.002)
            y=.486+i*.011+u(-.0027,.0027)
            h=depth(x,y)
            v.append((x,y,F+h+u(-.002,.0016) if i not in (0,31) and j not in (0,7) else F-.001))
            k=len(v)-1
            if i*j:f.append((k-9,k-8,k,k-1))
    S._mesh(PREFIX+'ash kickout',v,f,bed,col=C)
    for i in range(28):
        r=u(.004,.011) if i>6 else u(.011,.018)
        x,y=u(-.423,-.398),u(.522,.82)
        b=Batch()
        b.blob((x,y,F+depth(x,y)+.24*r),(r*.87,r,r*.62),6,3,(u(-.36,.36),0,u(-3,3)),.33,rng)
        b.v=[(x,y,max(z,F-.0003)) for x,y,z in b.v]
        o=b.mesh('fallen coal',rng.choice([coal,clinker,tar]))
        o.data.materials.append(grey)
        for poly in o.data.polygons:
            if poly.normal.z>u(.62,1.54): poly.material_index=1


def hob_collar(stove):
    """A part-polished annulus showing the foot's witness marks and
    the three long scuffs made by turning the stockpot on iron."""
    ob=next(o for o in stove.children if o.name.endswith('kiln_hob'))
    m=material('browned ring','#6B5746',.44,.68,54,.00123,wear='#332825',var=.59)
    ob.active_material=m
    w,h=1584,126
    rng=random.Random(SEED+47)
    u=rng.uniform
    rand=np.random.default_rng(SEED+47)
    y=np.arange(h,dtype='f')[:,None]
    t=grain(h,w,8,5,rand)*.49+grain(h,w,29,7,rand)*.4+rand.standard_normal((h,w),dtype='f')*.29
    a=.5+.28*t+.47*np.clip((y-66)/27,0,1)
    b=np.clip(.57*t-.36,0,.81)
    c=np.zeros_like(a)
    for _ in range(166):
        stroke(c,u(0,w),u(11,86),u(4,84),u(1,4),u(.28,1.11),u(-.06,.06))
    skin_shader(m,packed_image('foot polish',a,b,c),.97,'#281C13','#BF9360','#C8C1A9')
    uv=ob.data.uv_layers.new(name=PREFIX+'ring')
    for p in ob.data.polygons:
        for l in p.loop_indices:
            x,y,z=ob.data.vertices[ob.data.loops[l].vertex_index].co
            s=atan2(y,x)%tau/tau
            if p.index%96==95 and s<.01:s=1.
            uv.data[l].uv=(s,(.245-sqrt(x*x+y*y)+.011+z)/.064)
    # Burnt salt and clinker collect in the ledge, mostly where the runs end.
    crumbs=[Batch() for i in range(3)]
    for a in (.39,1.61,1.8,1.12,-.31,-1.67,-1.73):
        for i in range(13):
            phi=rng.gauss(a,.062)
            r=u(.220,.24)
            w=u(.00091,.0047)
            crumbs[rng.choice([0,0,1,2])].blob((X+r*cos(phi),Y+r*sin(phi),Z+.17*w),
                (w,w*u(.54,1.54),w*.47),5,3,(0,0,phi),.31,rng)
    for b,m in zip(crumbs,(tar,rust,scale)):b.mesh('carbonised flakes',m)


def marrow_and_scallion(items):
    """A few leftovers rise on the return current while the fine particles
    cling to the edge. Work on both of the narrow visible crescents."""
    rng=random.Random(SEED+49)
    u=rng.uniform
    marrow=material('marrow','#875034',.23,.02,143,.00041,wear='#573320',coat=.76)
    rib=material('bone end','#D2AF82',.4,.0,170,.00039,wear='#936842',coat=.65)
    meat=material('stewed pork','#95634B',.38,.02,120,.00091,(1,.47,1),wear='#613925',coat=.58)
    spring=material('cooked scallion','#809933',.26,0,93,.00022,(.16,1,1),wear='#435623',coat=.57)
    white=material('scallion white','#C7C478',.39,0,109,.00027,(.13,1,1),coat=.67)
    for j,(a,r) in enumerate(((2.33,.136),(-2.48,.155),(-1.57,.122))):
        def ragged(rr,h,t,i):
            q=1+.108*sin(t*3+.82*j)+.076*cos(t*2+.72)+u(-.076,.066)
            return rr*q,h+.00147*sin(2*t+j)+.0016*cos(3*t)+u(-.0014,.0012)
        o=turn('rib end',[meat,rib,marrow],O,[(0,-.032),(.013,-.029),(.019,-.006),
            (.016,.003),(.016,.008,1),(.012,.008,1),(.011,.013,1),(.009,.015,1),
            (.005,.014,2),(.005,.011,2),(0,.01)],16,warp=ragged)
        o.scale=(.88+.18*j,.86,.84)
        b=Batch()
        for i in range(10):
            a0=i*.68
            b.blob((.014*cos(a0),.014*sin(a0),u(-.006,.004)),(.006,.0045,u(.005,.011)),6,3,
                   (.03,u(-.35,.35),a0),.24,rng)
        b.mesh('tendons',meat,True,o)
        items.append((o,orbit(a,r,.0025,j)))
        for f in range(-4,129,4):
            o.rotation_euler=(.26*sin(f*.146+j)-.24,.28*cos(f*.192+j)-.21,a+.008*f)
            o.keyframe_insert('rotation_euler',frame=f)
    # Knot tied from a long length of onion. Thin folded outer leaf,
    # loosely wound stem, and one curving blanched green tail.
    for j,(a,r) in enumerate(((1.68,.139),(-2.05,.135))):
        o=S._obj(PREFIX+'soup knot',None,O,O,None,C)
        for k in range(3):
            v,f=[],[]
            for i in range(24):
                t=i/23
                if k<2:
                    theta=t*7.46+.65*k
                    xx=.0147*cos(theta)+.004*k
                    yy=.009*sin(theta)-.008*k+.005*t
                    zz=.0032+.006*cos(2*theta+.21*j)+.005*t
                    nx,ny=cos(theta),sin(theta)
                else:
                    xx=.05*t-.022
                    yy=.006*cos(7.4*t+j)+.006*t
                    zz=-.002+.015*sin(3.2*t)+.005*t
                    nx,ny=0,1
                for p in range(5):
                    s=p*.61-1.13+1.25*t-.5*k
                    w=.005*sin(s)*(.77+.3*sin(4*t))
                    v.append((xx+w*nx,yy+w*ny,zz+.004*cos(s)+.0018*sin(t*9+s)))
                    q=len(v)-1
                    if i*p: f.append((q-6,q-1,q,q-5))
            leaf=S._mesh(PREFIX+'folded onion',v,f,spring if k!=1 else white,parent=o,col=C,smooth=True)
            leaf.data.materials.append(white if k!=1 else spring)
            for p in leaf.data.polygons:
                if p.index%4==0: p.material_index=1
            leaf.modifiers.new('peel','SOLIDIFY').thickness=.00081
        items.append((o,orbit(a,r,.0022,3+j)))
        for f in range(-2,129,4):
            o.rotation_euler=(.22*cos(f*.203+j),.28*sin(f*.181+j),a+1.41+.012*f+.28*sin(f*.139))
            o.keyframe_insert('rotation_euler',frame=f)


def foam_banks(items):
    """The curd on the far edge gathers into fans and opens as the
    escaping bubbles pass. The banks are ragged, with broken outer cells."""
    rng=random.Random(SEED+51)
    u=rng.uniform
    foam=material('gold froth','#CFA261',.22,.11,211,.00054,wear='#E8D8AD',coat=.77)
    shine=material('skimmed oil','#EDC353',.089,.17,101,.00014,coat=.72)
    craft.principled(shine).inputs['Transmission Weight'].default_value=.36
    for j,(a,r) in enumerate(((2.67,.173),(1.89,.192),(1.29,.158),(-2.64,.161),(-1.78,.183),(-1.33,.164))):
        g=S._obj(PREFIX+'foam raft',None,O,O,None,C)
        b=Batch()
        for k in range(32):
            x,y=u(-.012,.012),rng.gauss(0,.014)
            w=u(.0014,.0057)
            y=max(-.037,min(.037,y))
            b.blob((x-y*y*2.3,y,.0012*sin(y*142)),(w,w*1.15,w*u(.49,1.16)),6,3,noise=.18,rng=rng)
        b.mesh('foam beard',foam,True,g)
        # A warm oily wake follows one side of each raft.
        wake=turn('raft wetting',shine,(-.009,0,0),[(0,-.006),(.011,-.004),(.014,.0002),(.012,.0017),(0,.0023)],
              16,parent=g,warp=lambda r,z,t,i:(r*(1+.13*cos(3*t)+.14*sin(5*t)),z+.0006*sin(t)))
        wake.scale.y=1.18
        items.append((g,orbit(a,r,.00132,6*j)))
        for t in range(-3,129,4):
            g.rotation_euler=(.102*cos(.28*t+j),.1*sin(.33*t-j),a+.08*sin(.16*t+j)+t*.0021)
            g.scale=(.88+.28*sin(t*.24+j),.92+.18*sin(t*.19-j),1.1+.28*cos(t*.34+j))
            g.keyframe_insert('rotation_euler',frame=t)
            g.keyframe_insert('scale',frame=t)


def scum(im_chalk,burnt,grime):
    # The higher mark in the pot has dried onto the wall after skimming.
    # Use interrupted islands as the top and base of this accretion.
    rng=random.Random(SEED+48)
    u=rng.uniform
    for h,phi in ((937,.35),(887,.61)):
        for i in range(317):
            x=i*MAP_W/317
            thickness=4+5*sin(.072*x)+3*cos(.013*x+phi)
            if thickness<1:continue
            y=h+2*cos(x*.0125)+1.2*sin(x*.07+1.2)
            stroke(burnt,x,y,22,thickness+6,.84)
            for k in range(7):
                xx=x+u(-13,13)
                stroke(im_chalk,xx,y+u(-thickness,thickness),u(1,8),u(.9,4),u(.56,1.14))
                if k<2:
                    stroke(grime,xx,y+u(6,17),u(1,4),u(.7,5),u(.57,.92))


def settle(g,phase,amp,period):
    """Residue of the last contact with the rail, decaying in the draft."""
    x,y,z=g.rotation_euler
    for f in range(-3,129,3):
        t=phase+f*tau/period
        a=amp*(.34+.66*exp(-f/60))
        g.rotation_euler=(x+.49*a*sin(t+.62),y+a*cos(t),z+1.6*a*sin(.64*t))
        g.keyframe_insert('rotation_euler',frame=f)


def damper():
    """Rotary draught control at the accessible side of the pipe,
    split keeper and bent spring grip on the end of the shaft."""
    theta=.46
    g=S._obj(PREFIX+'flue control',None,(WEST+.15,.64,1.432),(0,0,theta),None,C)
    tin=material('wiped zinc','#AC9E85',.46,.72,88,.00043,wear='#665145',var=.51)
    ferrule=material('burnt brass','#AC7441',.41,.67,43,.00086,wear='#4D3527',var=.51)
    for x,r,w,m in ((.088,.039,.008,rust),(.093,.032,.006,tin),
                   (.098,.018,.009,iron),(.109,.012,.027,brass),(.128,.007,.019,steel)):
        disc('register hub',m,(x,0,0),r,w,(0,pi/2,0),20,g)
    for a in (.79,2.74,5.11):
        disc('register pin',iron,(.097,.024*cos(a),.024*sin(a)),.004,.006,(0,pi/2,a),7,g)
    # Stops on an arch of worn metal. Dark hole punches and the keeper.
    v,f=[],[]
    for i in range(21):
        a=-1.29+.103*i
        for d in (.056,.071):
            v.append((.108,d*cos(a),d*sin(a)))
        if i:f.append((2*i-2,2*i-1,2*i+1,2*i))
    plate=S._mesh(PREFIX+'register arc',v,f,ferrule,col=C,parent=g)
    plate.modifiers.new('cut plate','SOLIDIFY').thickness=.0036
    S._bevel(plate,.00081)
    for i in range(7):
        a=-1.21+.298*i
        disc('stop notch',soot,(.108,.064*cos(a),.064*sin(a)),.0035,.001,(0,pi/2,0),8,g)
    for a in (-1.28,.73):
        wire('stay',iron,[(.083,.022*cos(a),.022*sin(a)),(.101,.036*cos(a),.036*sin(a)),
                          (.106,.068*cos(a),.068*sin(a))],.0047,parent=g)
    a=-.91
    box('damper arm',steel,(.114,.041*cos(a),.041*sin(a)),(.008,.102,.015),.0023,(a,0,0),g)
    disc('damper catch',iron,(.119,.063*cos(a),.063*sin(a)),.004,.021,(0,pi/2,0),11,g)
    wire('control',iron,[(.114,.055,-.071),(.151,.063,-.081),(.182,.063,-.081)],.0042,parent=g)
    wire('spring handle',tin,[(.133+.00074*t,.063+.008*cos(t),-.081+.008*sin(t))
                 for t in (i*tau/11 for i in range(120))],.00181,parent=g)
    disc('handle end',rust,(.185,.063,-.081),.009,.007,(0,pi/2,0),10,g)
    # Folded edges and short welds on the riveted repairs.
    for i,(h,a) in enumerate(((1.121,.535),(1.792,1.42))):
        for side in (-1,1):
            wire('weld seam',tin if i else iron,
              [(WEST+.15+.092*cos(t),.64+.092*sin(t),h+.073*side+.0016*k+.0012*sin(k*1.77))
                  for k,t in enumerate(a-.58+j*.116 for j in range(11))],.00194)
        for k in range(3):
            t=a-.46+.46*k
            z=h-.052+.004*k
            wire('riveted weep',rust,[(WEST+.15+.092*cos(t+.009*sin(j)),.64+.092*sin(t+.009*sin(j)),
                   z-.005*j) for j in range(4 if k!=1 else 2)],.00134)


def matches():
    """Spent sticks and ash in an old cut-down tin. A strip of paper
    has been left on it, marked by the heat, with a lifted corner."""
    rng=random.Random(SEED+54)
    u=rng.uniform
    paper=material('buttermilk wrapper','#D4B579',.66,.02,91,.00037,wear='#954F2A',var=.53)
    faded=material('band ink','#51688A',.52,.06,126,.00042,wear='#BB9770',var=.54)
    straw=material('pine spills','#DFC090',.71,0,108,.00016,(1,1,.51),wear='#AA7843')
    dull=material('tin plate','#A0957C',.38,.76,71,.00037,(1,1,7),wear='#845431',var=.55)
    g=S._obj(PREFIX+'stick tin',None,(-.515,.31,Z-.022),(0,0,-.392),None,C)
    def wrinkle(r,z,a,j):
        return r-.0031*exp(-26*(1-cos(a-1.14)))+.00069*cos(4*a),z+(u(-.001,.001) if z>.024 else 0)
    turn('ash catcher',[dull,iron],O,[(0,0),(.033,0),(.035,.00091),(.035,.0026),
         (.033,.0033),(.033,.029),(.034,.03),(.034,.032),(.032,.032,1),(.032,.003,1),(0,.002)],36,parent=g,warp=wrinkle)
    v,f=[],[]
    for i in range(33):
        a=-2.55+i*.165
        lo=.006+.00103*cos(a*11)+u(-.001,.00051)
        hi=.028-u(.001,.005)-.014*(i/32)**19
        for t in (lo,lo+.0021,lo+.00345,(hi+lo)*.5,hi):
            r,_=wrinkle(.03339,t,a,0)
            r+=.009*(i/32)**20
            v.append((r*cos(a),r*sin(a),t))
            k=len(v)-1
            if i and k%5:f.append((k-6,k-1,k,k-5))
    ob=S._mesh(PREFIX+'ragged label',v,f,paper,parent=g,col=C,smooth=True)
    ob.data.materials.append(faded)
    for p in ob.data.polygons:
        if p.index%4 in (1,3):p.material_index=1
    ob.modifiers.new('paper','SOLIDIFY').thickness=.00027
    disc('match ash',ash,(0,0,.008),.031,.014,N=24,parent=g)
    b=Batch()
    for i in range(33):
        t,r=u(-pi,pi),u(.001,.026)
        w=u(.001,.0041)
        b.blob((r*cos(t),r*sin(t),.015),(w,w*.73,w*.88),5,3,noise=.34,rng=rng)
    b.mesh('spent powder',clinker,False,g)
    for i in range(8):
        a=u(-1,2)
        ob=S._obj(PREFIX+'used stick',None,(u(-.009,.009),u(-.006,.009),.017+u(0,.008)),
                   (0,u(-.67,.35),a),g,C)
        box('wood splint',straw,(-.004,0,0),(.028,.0027,.0024),.00031,parent=ob)
        wire('used end',soot,[(.009,0,0),(.017,0,.00061),(.021,.0006,.002)],.00172,parent=ob)
    for i,(x,y,a) in enumerate(((-.514,.385,.475),(-.497,.399,2.73),(-.473,.349,1.62),(-.466,.765,-.63))):
        g=S._obj(PREFIX+'spent match',None,(x,y,Z-.0209+(i==1)*.0016),(0,.035,a),None,C)
        box('burnt stem',straw,(-.006,0,0),(.029,.0026,.0026),.00049,parent=g)
        wire('charred tip',tar,[(.005,0,0),(.012,.0003,.0003),(.017,.001,.0012),(.021,.001,.0025)],.00163,parent=g)
        b=Batch()
        b.blob((.021,.001,.0025),(.003,.0021,.0025),6,3,noise=.26,rng=rng)
        b.mesh('spent head',soot if i%2 else ash,False,g)


def debris():
    rng=random.Random(SEED+55)
    u=rng.uniform
    bare=material('coal cleave','#5B5653',.29,.49,89,.0012,(1,1,2.4),wear='#373035')
    oil=material('tallow','#7B5725',.194,.18,115,.00023,wear='#4E4336',coat=.81)
    # Small chips split on the corner and tumbled against the collar.
    for i,(x,y) in enumerate(((-.490,.494),(-.486,.511),(-.502,.485),(-.473,.519),(-.491,.54),
                            (-.463,.69),(-.488,.703),(-.479,.724),(-.721,.914),(-.748,.899))):
        b=Batch()
        r=u(.006,.013) if i!=2 else .021
        b.blob((x,y,Z-.022+.38*r),(r,r*u(.54,1.04),r*.78),7,4,(u(-.3,.3),u(-.7,.7),u(-3,3)),.34,rng)
        o=b.mesh('loose coke',coal)
        o.data.materials.append(bare)
        for p in o.data.polygons:
            if p.normal.z>u(.5,1.02):p.material_index=1
    # Uneven small slicks of fat, with an oily raised meniscus and tiny
    # crumbs trapped along the cooler edges.
    b=Batch()
    for x,y,r in ((-.834,.884,.021),(-.863,.891,.010),(-.948,.852,.015),
                  (-.578,.366,.012),(-.514,.668,.019),(-.685,.906,.011)):
        angle=u(-3,3)
        def shape(d,z,a,j):
            return d*(1+.26*sin(3*a)+.11*sin(5*a+.58)+.071*cos(9*a+1.03)),z
        o=turn('grease pool',oil,(x,y,Z-.022),[(0,-.002),(r,-.0008),(r,.00024),
             (r*.89,.00069),(r*.73,.00042),(0,.00041)],24,(0,0,angle),warp=shape)
        o.scale.y=u(.47,.92)
        for i in range(6):
            w=u(.00091,.0031)
            b.blob((x+u(-1,1)*r,y+u(-.009,.009),Z-.0217),(w,w*1.5,w*.82),5,3,noise=.27,rng=rng)
    b.mesh('pot grit',clinker)
