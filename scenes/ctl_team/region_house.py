"""Number 27. Construction batches use world metres, Z up, street on -Y.
The building envelope and glazing come first, then domestic details.
The build entry point is at the end. Batch geometry contains actual bevel
facets. The sockets, shape keys and object keyframes need no Python at render.
Keep the power meters after the electrical material palette, and the rain
film last. The only light object is the 18 W area below the pendant.
"""
import math, random
from math import sin,cos,pi,tau
import bpy, base, craft
from mathutils import Vector as V
from itertools import product

SEED=19860927
L,R=base.HOUSE_X
F=base.FRONT_Y
D=base.HOUSE_DEPTH
G,A,B,_=base.FLOORS
T=base.HOUSE_TOP
W=base.WALK_Z
EDGE=base.HOUSE_UP_Y
STEP=base.HOUSE_Y
# x limits, sill offset, number of lights, interior
BAYS=[
 [(-2.67,-.86,.065,4,'TV'),(-.70,.31,.58,2,'dark'),(.46,1.30,.58,2,'amber'),(1.41,2.12,.76,2,'dark')],
 [(-2.66,-1.78,.55,2,'tea'),(-1.68,-.83,.55,2,'dark'),(-.74,.53,.06,3,'dark'),(.64,1.36,.75,2,'amber'),(1.47,2.13,.75,2,'dark')]]
LEAVES=8
SECTIONS=5
RELIEFS_PER_STOREY=27
TRANSOM_PANELS=6
ROOF_VENTS=6
FERN_STEMS=(23,29,15)
FERN_SEED=SEED+23
LAUNDRY_SEED=SEED+46
KITCHEN_SEED=SEED+117
WEAR_SEED=SEED+501
METERS=((2.143,1.515,'zinc',-.113),(-2.691,1.154,'green',-.115),
        (-.311,3.078,'iron',-.015),(-.585,3.088,'zinc',-.015))
WIND=((1,.13),(12,.05),(21,.25),(32,.84),(39,1.),(48,.56),(60,.10),(68,.33),(80,.13),(89,.68),(98,.95),(108,.47),(120,.21))
VENT_ACROSS=23
STACKS=((-2.908,-.189,.049,W+.012,'iron'),(2.318,-.18,.044,W+.023,'green'),(-.783,-.129,.031,A+.019,'rust'))
# Pot boards are (x centre, deck z, width, pot count).
POT_BOARDS=[(-2.45,A+.653,.714,3),(-.101,A+.758,1.31,5),(1.657,A+.733,1.166,4),
            (-2.24,B+.94,1.153,4),(.885,B+.94,1.677,6)]
HANGING=[(-2.497,-.538,A+1.61,.163),(-.277,-.555,A+1.865,.179),(1.741,-.51,A+1.403,.119)]
FLOOR_POTS=[(-2.583,A),(-.349,A),(.145,A),(1.522,A),(1.934,A),(-1.305,B),(-.61,B),(.932,B),(1.893,B)]
TIN_INDICES=(1,3,6,9,14,15,18,21)
BROKEN=(0,5,11,19)
GREENS=['pine','leaf','moss','olive','wax','pea']
WASH=[(-1.39,.275,.591,'rice','indigo'),(-1.03,.39,.795,'denim','chalk'),
      (-.668,.201,.302,'rice','green'),(-.329,.372,.603,'cream','wine')]
SHELVES=(1.56,1.99,2.42,2.83)
TILES_N=16
BEADS_PER_RAIL=43

rng=random.Random(SEED)
U=rng.uniform
pick=rng.choice
M={}

def paint(key,rgb,rough=.55,metal=0,age=0,glow=0,alpha=1):
    m=M[key]=bpy.data.materials.new('HOUSE_'+('EMIT_' if glow else '')+key)
    p=craft.principled(m)
    s=p.inputs
    s['Base Color'].default_value=(*rgb,1)
    s['Roughness'].default_value=rough
    s['Metallic'].default_value=metal
    s['Alpha'].default_value=alpha
    nt=m.node_tree
    if glow:
        s['Base Color'].default_value=(.046,.04,.03,1)
        s['Emission Color'].default_value=(*rgb,1)
        s['Emission Strength'].default_value=glow
        if key=='TV':
            for f,v in [(1,.84),(6,1.12),(11,.91),(13,1.65),(19,1.39),(26,1.6),(28,.53),(32,.83),(37,.68),(41,.91),(45,.65),(47,1.73),(53,1.52),(61,1.76),(65,1.28),(74,1.42),(75,.72),(80,.92),(85,.63),(90,1.11),(94,.8),(99,.65),(101,1.66),(105,1.26),(109,1.48),(112,1.75),(120,.97)]:
                s['Emission Strength'].default_value=v
                s['Emission Strength'].keyframe_insert('default_value',frame=f)
            nt.animation_data.action.name='HOUSE_EveningNews'
        else: m.cycles.emission_sampling='NONE'
    if age:
        craft.vary(m,hue=.013,value=.26,rough=.22,scale=4.4,seed=len(M))
        if age>=2: craft.grime(m,amount=.70,height=.72,seed=len(M))
        n=craft._noise(nt,85 if age!=3 else 46,3)
        b=nt.nodes.new('ShaderNodeBump')
        b.inputs['Strength'].default_value=.38
        b.inputs['Distance'].default_value=.002 if age<2 else .007
        nt.links.new(n.outputs[0],b.inputs['Height'])
        nt.links.new(b.outputs[0],s['Normal'])
    return m

def palette():
    paint('beam',(.091,.042,.023),.468,0,1)
    paint('lime',(.48,.4,.278),.83,0,3)
    paint('mint',(.188,.38,.29),.57,0,2)
    paint('slab',(.265,.24,.188),.75,0,3)
    paint('chalk',(.61,.54,.405),.72,0,2)
    paint('coal',(.06,.058,.048),.69,0,1)
    paint('wood',(.136,.063,.035),.48,0,2)
    paint('teak',(.274,.139,.056),.48,0,1)
    paint('lac',(.08,.034,.024),.37,0,2)
    paint('malachite',(.032,.168,.111),.38,.32,2)
    paint('green',(.113,.26,.185),.56,.06,2)
    paint('rust',(.184,.061,.026),.69,.18,1)
    paint('tin',(.43,.424,.38),.32,.78,1)
    paint('iron',(.089,.077,.064),.49,.55,2)
    paint('brass',(.42,.235,.066),.38,.58,1)
    paint('dark',(.041,.049,.049),.64)
    paint('TV',(.287,.578,.913),.75,glow=1)
    paint('amber',(.98,.47,.125),.64,glow=.62)
    paint('tea',(.55,.62,.34),.64,glow=.41)
    paint('pane',(.104,.198,.185),.107,.14,1,alpha=.26)
    paint('new',(.221,.312,.33),.065,.28,alpha=.52)
    paint('sheer',(.74,.66,.49),.85,0,1,alpha=.53)
    for k,c in {'rice':(.769,.657,.47),'red':(.486,.046,.026),'indigo':(.031,.089,.176),'wine':(.282,.052,.048),'pot':(.372,.13,.052),'celadon':(.32,.486,.398),'china':(.656,.668,.547),'moss':(.095,.168,.043),'leaf':(.192,.307,.066),'pine':(.034,.118,.052)}.items():
        paint(k,c,.25 if k in ('china','celadon','indigo') else .64,0,1)

# Precomputed clipped cube with flat 45 degree edge facets.
SIG=list(product((-1,1),repeat=3))
def chamfer(bev):
    vs=[(s,j) for s in SIG for j in (range(3) if bev else [-1])]
    coords=[V(tuple(a*(1 if j in (-1,i) else .8) for i,a in enumerate(s))) for s,j in vs]
    fs=[]
    for n in product((-1,0,1),repeat=3):
        if not any(n) or (not bev and sum(map(abs,n))>1): continue
        norm=V(n).normalized()
        dots=[v.dot(norm) for v in coords]
        ids=[i for i,d in enumerate(dots) if d>max(dots)-.001]
        u=norm.orthogonal().normalized()
        v=norm.cross(u)
        fs.append(sorted(ids,key=lambda i: math.atan2(coords[i].dot(v),coords[i].dot(u))))
    return vs,fs
CUBES=[chamfer(False),chamfer(True)]

class Batch:
    def __init__(self,name):
        self.name='HOUSE_'+name
        self.v=[]; self.f=[]; self.ids=[]; self.mats={}; self.s=[]
    def add(self,vs,fs,m,sm=False):
        k=len(self.v)
        self.v.extend(vs)
        self.f.extend(tuple(k+i for i in f) for f in fs)
        self.ids.extend([self.mats.setdefault(m,len(self.mats))]*len(fs))
        self.s.extend([sm]*len(fs))
    def box(self,x,y,z,w,d,h,m,e=0,a=0):
        vs,fs=CUBES[int(e>0)]
        c,s=cos(a),sin(a)
        e=min(e,.4*min(w,d,h))
        points=[]
        for (i,j,k),b in vs:
            u=i*(w*.5-(b!=0)*e); v=j*(d*.5-(b!=1)*e)
            points.append((x+u*c-v*s,y+u*s+v*c,z+k*(h*.5-(b!=2)*e)))
        self.add(points,fs,m)
    def wall(self,x1,x2,y1,y2,z1,z2,m,e=0):
        self.box((x1+x2)/2,(y1+y2)/2,(z1+z2)/2,x2-x1,y2-y1,z2-z1,m,e)
    def tube(self,points,r,m,n=8,cap=True):
        vs=[]; fs=[]
        pp=list(map(V,points))
        u=None
        for j,p in enumerate(pp):
            direction=(pp[min(j+1,len(pp)-1)]-pp[max(0,j-1)]).normalized()
            u=(direction.orthogonal() if u is None else u-direction*u.dot(direction)).normalized()
            v=direction.cross(u)
            rad=r if isinstance(r,(int,float)) else r[j]
            for i in range(n):
                a=tau*i/n
                vs.append(p+(u*cos(a)+v*sin(a))*rad)
                if j:
                    k=(j-1)*n+i; l=(j-1)*n+(i+1)%n
                    fs.append((k,l,l+n,k+n))
        self.add(vs,fs,m,True)
        if cap:
            self.f.extend([tuple(range(len(self.v)-len(vs)+n-1,len(self.v)-len(vs)-1,-1)),tuple(range(len(self.v)-n,len(self.v)))])
            self.ids.extend([self.mats[m]]*2); self.s.extend([False]*2)
    def rod(self,a,b,r,m,n=8):
        self.tube([a,b],r,m,n)
    def turn(self,x,y,z,profile,m,n=16):
        self.tube([(x,y,z+h) for h,r in profile],[r for h,r in profile],m,n)
    def finish(self):
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.v,[],self.f)
        for m in self.mats: me.materials.append(M[m])
        me.polygons.foreach_set('material_index',self.ids)
        me.polygons.foreach_set('use_smooth',self.s)
        me.update()
        ob=bpy.data.objects.new(self.name,me)
        coll.objects.link(ob)
        return ob

def shell():
    q=Batch('Masonry')
    q.wall(L,L+.21,F,D,-.055,T,'lime')
    q.wall(R-.21,R,F,D,-.055,T,'lime')
    q.wall(L+.21,R-.21,D-.22,D,-.055,T,'slab')
    q.wall(L+.21,R-.21,F,D-.22,-.055,G,'slab',.006)
    q.wall(L+.08,R-.08,STEP+.01,F+.09,W-.01,G+.004,'slab',.009)
    q.wall(L+.21,R-.21,F,.30,2.83,A-.18,'lime')
    for x1,x2 in [(L+.21,-2.41),(1.82,R-.21)]:
        q.wall(x1,x2,F,.34,G,2.83,'mint')
    for x in [L+.285,R-.29]:
        q.box(x,-.051,1.67,.558,.115,3.11,'lime',.012)
        q.box(x,-.073,.46,.56,.13,.671,'slab',.008)
        q.box(x,-.06,1.14,.555,.109,.69,'mint',.007)
    for j,z in enumerate([A,B]):
        q.wall(L+.209,R-.209,F,D-.219,z-.18,z,'slab')
        q.wall(L+.014,R-.014,EDGE+.018,F,z-.18,z,'slab',.012)
        q.wall(L+.006,R-.006,EDGE+.031,F,z-.072,z+.006,'chalk',.008)
        q.wall(L+.23,R-.23,.834,1,z,base.FLOORS[j+2]-.18,'dark')
        prev=L+.21
        for a,b,h,n,m in BAYS[j]:
            q.wall(prev,a,F,.235,z,z+2.47,'lime',.005)
            q.wall(a,b,F,.235,z,z+h,'lime',.005)
            q.wall(a,b,F,.235,z+2.30,z+2.47,'lime')
            q.wall(a-.04,b+.04,-.124,.243,z+h-.051,z+h+.018,'chalk',.006)
            prev=b
        q.wall(prev,R-.21,F,.235,z,z+2.47,'lime')
        if j==0:
            q.wall(L+.21,R-.21,F,.235,z+2.646,base.FLOORS[j+2]-.18,'lime')
            for x in (L+.243,R-.243): q.box(x,.113,z+2.552,.084,.229,.241,'lime')
        else: q.wall(L+.21,R-.21,F,.235,z+2.47,base.FLOORS[j+2]-.18,'lime')
    q.wall(L+.21,R-.21,F,D-.22,T-.37,T-.20,'slab')
    q.wall(L+.21,R-.21,F,.24,T-.20,T,'lime')
    q.wall(L+.01,R-.01,-.31,.28,T-.092,T,'slab',.012)
    q.finish()

def sash(q,x,y,z,w,h,a,mat,pane):
    def piece(u,v,k,ww,dd,hh,m,e=.003):
        q.box(x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a),z+k,ww,dd,hh,m,e,a)
    for d in [-1,1]: piece(d*(w-.046)/2,0,h/2,.046,.056,h,mat)
    if h>.35:
        for k in [.033,h*.43,h-.034]: piece(0,0,k,w-.092,.05,.065,mat)
    else:
        for k in [.021,h-.021]: piece(0,0,k,w-.092,.05,.041,mat)
    piece(0,.005,h/2,w-.08,.005,h-.088,pane,0)
    fittings(q,x,y,z,w,h,a,mat)

def windows():
    q=Batch('Casements')
    for j,z in enumerate([A,B]):
        for i,(a,b,h,n,m) in enumerate(BAYS[j]):
            x=(a+b)/2; w=b-a; k=z+h; ht=2.30-h
            mat=['green','lac','wood','malachite'][(i+j)%4]
            q.box(x,.759,k+ht/2,w+.083,.05,ht+.24,m)
            for xx in (a-.031,b+.031): q.box(xx,.494,k+ht/2,.055,.521,ht+.28,mat)
            for xx in (a,b):
                q.box(xx,.074,k+ht/2,.074,.136,ht,mat,.004)
            for zz in (k+.039,z+1.94,z+2.268):
                q.box(x,.074,zz,w,.14,.071,mat,.004)
            cell=(w-.076)/n
            for l in range(n):
                cx=a+.038+(l+.5)*cell
                sash(q,cx,.072,z+1.975,cell-.005,.256,0,mat,'new' if l==0 else 'pane')
                ang=0
                if m=='TV':
                    if l in (1,2): continue
                    ang=-1.39 if l==0 else 1.21
                elif (i+l+j)%3==1: ang=U(.32,1.24)*(-1 if l%2==0 else 1)
                sash(q,cx+math.copysign(cell*(1-cos(ang))/2,ang),.068-cell*abs(sin(ang))/2,k+.075,cell-.005,1.821-h,ang,mat,'pane')
    q.finish()

def railings():
    for level,z in enumerate([A,B]):
        q=Batch('Gallery')
        for t,w in [(z+.102,.031),(z+.75,.03),(z+.913,.068)]:
            q.box(-.30,-.716,t,5.19,w,w,'malachite',.005)
            for x in (L+.133,R-.133):
                q.box(x,-.34,t,w,.76,w,'malachite',.005)
        for i in range(SECTIONS+1):
            x=L+.135+i*1.026
            q.box(x,-.716,z+.46,.046,.048,.923,'green',.003)
            q.box(x,-.716,z+.043,.077,.071,.091,'rust',.003)
            if i==SECTIONS: break
            if level and i in (0,2,3,4): continue
            for k in range(1,8):
                xx=x+k*1.026/8
                q.rod((xx,-.716,z+.1),(xx,-.716,z+.75),.009,'malachite')
        if not level: dent(q,A)
        q.finish()

def kitchen():
    q=Batch('Scullery')
    q.wall(L+.21,R-.21,2.52,2.67,G,1.51,'mint')
    q.wall(L+.21,R-.21,2.52,2.67,1.51,A-.18,'lime')
    for x in (L+.21,R-.21):
        q.box(x,1.47,.849,.043,2.1,1.34,'mint',.006)
    for x,sgn in [(-2.4,1),(1.81,-1)]:
        q.box(x,.062,1.48,.117,.184,2.6,'lac',.007)
        for j in range(LEAVES//2):
            a=sgn*(1.37 if j%2==0 else -1.38)
            q.box(x+sgn*(j+.5)*.111,.37,1.35,.552,.062,2.313,'lac' if j%2 else 'wood',.004,a)
    q.box(-.3,.073,2.58,4.14,.14,.126,'beam',.004)
    for i in range(TRANSOM_PANELS):
        x=-2.056+i*.681
        q.box(x,.065,2.74,.646,.036,.201,'pane')
        q.box(x-.338,.065,2.74,.033,.078,.204,'wood',.004)
    for z in SHELVES:
        q.box(-.5,2.315,z,3.64,.398,.046,'teak',.004)
    q.wall(-2.38,.04,1.78,2.51,G,1.01,'mint',.007)
    q.finish()
    light=bpy.data.lights.new('HOUSE_LAMP_Kitchen','AREA')
    light.energy=18; light.color=(1,.563,.265); light.shape='DISK'; light.size=.43
    ob=bpy.data.objects.new(light.name,light); coll.objects.link(ob)
    ob.location=(-.96,1.03,2.58)


# A sheet of gauze, a rag doorway and drying cotton use different warps.
# The free edge lags a gust. Relative keys hold only two nonzero poses at a time.

def breathe(ob,pose,steps,phase):
    ob.shape_key_add(name='Rest')
    ks=ob.data.shape_keys
    ks.name=ob.name+'Keys'
    for i,(f,wind) in enumerate(steps):
        k=ob.shape_key_add(name='gust%03d'%f,from_mix=False)
        vv=pose(wind,f)
        k.data.foreach_set('co',[a for p in vv for a in p])
        for j,val in [(i-1,0),(i,1),(i+1,0)]:
            if 0<=j<len(steps):
                k.value=val
                k.keyframe_insert('value',frame=steps[j][0]+phase)
    ks.animation_data.action.name=ob.name+'Breeze'
    for fc in ks.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.handle_left_type='AUTO_CLAMPED'
            k.handle_right_type='AUTO_CLAMPED'

def curtain(name,x,y,z,width,length,mat,trim,folds=6,push=.12,sweep=.075,phase=0,hero=False,motion=True):
    q=Batch(name)
    nx=folds*(16 if hero else 6)
    nz=117 if hero else 21
    def pose(wind,f):
        vs=[]
        for j in range(nz+1):
            v=j/nz
            for i in range(nx+1):
                u=i/nx
                p=(f*.129-4*v+4.9*u+phase)
                t=tau*folds*u+.42*sin(15*u+.2*phase)+v*(.64*sin(p)+.8*sin(9*u+3*v))
                d=(.24+.76*wind)*v**1.45
                hem=sin(pi*v)
                dx=sweep*(d+.16*v*sin(p)+.23*hem*wind)
                if hero:
                    # Wind across the street compresses the loose edge on the return.
                    arc=sin(pi*.789*v)**1.16
                    dx=(.549*(wind-.413)*arc+.105*wind*v**2+.043*v*sin(p))*(.103+.897*u)
                    dx+=.058*wind*hem-.055*u*wind*hem
                xx=x+u*width+dx+.006*sin(t*1.9)*v-.018*v*u*sin(6*v+phase)
                if hero: xx=min(-1.135,xx)
                vol=push*(.56*hem+.63*v)*(.19+.81*wind+.13*sin(5*u+f*.121-2*v))
                yy=y-vol+width/folds*(.21+.13*v)*(.8*sin(t)+.19*sin(2*t+.4)+.24*sin(6*u-6*v+phase))
                zz=z-length*v+v*v*(.02*sin(t+7*u+v)+.022*sin(7*u+phase+f*.061)+.14*abs(push)*wind+.13*sweep*wind)+.006*cos(t*1.2)*(1-v)
                vs.append((xx,yy,zz))
        return vs
    q.v=pose(0,0)
    for j in range(nz):
        for i in range(nx):
            a=j*(nx+1)+i
            c=mat
            if i in (0,nx-1) or j in (0,nz-1,nz-4) or (hero and j in (nz-2,nz-7) and i%4==0): c=trim
            if hero:
                # Single woven spindles, then open diamonds at the hem
                u=abs(i%16-8); v=abs((j+(i//16%2)*6)%12-6)
                if (u+v==2 and u!=0) or (j>nz-16 and u+v==6): c='thread'
                if i==nx-4 or j==nz-17: c='hem'
                # Crocheted border and a scatter of embroidered star flowers
                if i>=nx-12 and (u+v in (4,5) or i==nx-11): c='hem'
                if j in (5,8) or (j==11 and i%4<2): c='thread'
                if (i//16+j//12)%3==0 and (u+v<3 or u==v==2): c='thread'
            q.f.append((a,a+nx+1,a+nx+2,a+1))
            q.ids.append(q.mats.setdefault(c,len(q.mats)))
            q.s.append(True)
    ob=q.finish()
    if motion: breathe(ob,pose,WIND,phase)
    return ob

def pool_of_light(key,focus,size,shade):
    m=M[key]; nt=m.node_tree; p=craft.principled(m)
    v=nt.nodes.new('ShaderNodeVectorMath')
    v.operation='DISTANCE'
    nt.links.new(nt.nodes.new('ShaderNodeNewGeometry').outputs['Position'],v.inputs[0])
    v.inputs[1].default_value=focus
    weight=craft._math(nt,'DIVIDE',v.outputs[1],size,True)
    weight=craft._math(nt,'MULTIPLY',weight,weight)
    weight=craft._math(nt,'SUBTRACT',1,weight,True)
    if key=="TV": weight=craft._math(nt,"POWER",weight,2.17)
    tint=tuple(p.inputs['Emission Color'].default_value)
    col=craft._mix_color(nt,weight,shade,tint)
    nt.links.new(col,p.inputs['Emission Color'])
    if key=='TV': broadcasts(col.node.inputs[7],v.inputs[1])

def tv_room():
    pool_of_light('TV',(-1.44,.736,A+.85),1.219,(.016,.027,.045))
    pool_of_light('amber',(1.03,.733,A+1.69),1.08,(.119,.052,.017))
    pool_of_light('tea',(-2.29,.74,B+1.24),1.04,(.04,.038,.03))
    paint('hem',(.58,.47,.29),.74,0,1,alpha=.78)
    curtain('Voile',-2.54,.182,A+1.956,1.064,1.761,'sheer','hem',7,.508,.366,0,True)
    curtain('VoileReturn',-1.199,.21,A+1.958,.255,1.80,'sheer','hem',4,.146,.046,4)
    curtain('Tobacco',.514,.218,A+1.97,.261,1.31,'hem','wine',4,.085,.044,1)
    curtain('Hemp',-2.61,.238,B+2.17,.608,1.58,'sheer','green',5,.091,.043,5)
    curtain('Drying',-.62,.25,B+2.2,.792,1.92,'wine','teak',6,.15,.107,2)
    curtain('Scrim',1.529,.237,A+2.17,.53,1.31,'celadon','malachite',4,.05,.035,3)
    q=Batch('Home')
    q.rod((-2.7,.19,A+1.98),(-.834,.19,A+1.98),.015,'iron')
    for i in range(14):
        x=-2.513+.078*i
        q.tube([(x,.184+.025*cos(tau*j/10),A+1.97+.035*sin(tau*j/10)) for j in range(11)],.004,'brass',5,False)
    for x in [-2.65,-.875]:
        q.box(x,.379,A+1.18,.081,.67,2.36,'wood',.004)
    # Sideboard in the opening, with a thermos, narrow books and lamp.
    q.box(-1.28,.55,A+.332,.741,.332,.664,'lac',.012)
    q.box(-1.28,.534,A+.669,.763,.372,.04,'teak',.005)
    for i in range(3):
        q.box(-1.285,.372,A+.12+.21*i,.7,.036,.186,'wood',.006)
        for x in [-1.47,-1.1]:
            q.box(x,.348,A+.127+.21*i,.08,.025,.022,'brass',.003)
    q.turn(-1.115,.49,A+.689,[(0,.074),(.022,.079),(.28,.076),(.321,.05),(.348,.047)],'wine')
    q.turn(-1.115,.49,A+1.015,[(0,.056),(.074,.053)],'tin')
    q.tube([(-1.17,.49,A+.757),(-1.226,.49,A+.782),(-1.223,.49,A+.95),(-1.17,.49,A+.961)],.014,'coal')
    for j in range(4):
        q.box(-1.466+U(-.03,.03),.544,A+.704+j*.032,.231,.172,.031,pick(['indigo','teak','moss','wine']),.003,U(-.2,.2))
    q.box(-2.27,.586,A+.513,.57,.262,.397,'wood',.027)
    q.box(-2.325,.442,A+.513,.38,.046,.312,'dark',.018)
    for j in range(2):
        q.rod((-2.044,.397,A+.633-.073*j),(-2.044,.443,A+.633-.073*j),.028,'tin',12)
        q.rod((-2.237,.574,A+.704),(-2.338+.38*j,.584,A+1.236-.124*j),.006,'iron')
    for j in range(7):
        q.box(-2.04,.443,A+.382+.017*j,.078,.012,.008,'coal')
    q.box(-2.27,.57,A+.16,.672,.313,.318,'wood',.009)
    # sill objects in stacks, mismatched china and two frames on the return
    for x,y,z in [(-.49,.181,A+.596),(.69,.185,A+.596),(1.669,.177,A+.777),(-2.37,.182,B+.567),(1.697,.181,B+.767)]:
        for i in range(4):
            r=U(.032,.052)
            ht=U(.112,.213)
            u=x+.123*i-.064; v=y+U(-.011,.011)
            q.turn(u,v,z,[(0,.72*r),(.032,r),(.64*ht,.99*r),(.853*ht,.51*r),(ht,.49*r)],pick(['rice','wine','celadon','wood','indigo']),12)
            q.turn(u,v,z+ht-.005,[(0,.562*r),(.011,.576*r)],'brass' if i==0 else 'china',12)
            if i in (1,3):
                q.turn(u,v,z+ht*.472,[(0,r*1.01),(.013,r*1.014)],'wine' if i==1 else 'indigo',12)
    for x in [.685,1.253]:
        q.box(x,.65,A+1.682,.18,.026,.302,'wood',.004)
        q.box(x,.63,A+1.68,.135,.024,.254,'chalk',.003)
    q.finish()

# Cast concrete orchid openings, fired porcelain plaques and forged steel.

def orchid(q,x,y,z,w,d,mat='chalk',n=24):
    vs=[]; fs=[]
    # Four polygon loops, from square front through rolled inner lip to rear.
    for j in range(6):
        for i in range(n):
            a=i*tau/n
            r=.5/max(abs(cos(a)),abs(sin(a))) if j in (0,5) else .334-.095*cos(4*a)
            if j in (1,4): r+=.037
            yy=y+(-.5,-.51,-.39,.39,.5,.5)[j]*d
            vs.append((x+cos(a)*r*w,yy,z+sin(a)*r*w))
    for j in range(6):
        for i in range(n):
            a=j*n+i; b=j*n+(i+1)%n
            fs.append((a,b,(b+n)%(6*n),(a+n)%(6*n)))
    q.add(vs,fs,mat)

def vents():
    q=Batch('FlowerBricks')
    for i in range(VENT_ACROSS):
        x=-.30+(i-11)*.21
        orchid(q,x,.043,A+2.535,.208,.133,pick(['chalk','chalk','chalk','lime','slab']))
    for h,d,c in [(2.366,.191,'slab'),(2.4,.273,'chalk'),(2.684,.21,'lime'),(2.742,.249,'chalk')]:
        q.box(-.30,.002,A+h,4.91,d,.055,c,.006)
    for k in (0,3,4):
        x=L+.135+(k+.5)*1.026
        for h in (.126,.728):
            q.box(x,-.713,B+h,.992,.125,.043,'slab',.006)
        for i in range(5):
            for j in range(3):
                screen(q,x+.191*(i-2),B+.428+(j-1)*.191,k,i,j,pick(['chalk','lime','chalk','chalk']))
    q.finish()

def ring(q,x,y,z,r,t,c,n=18,s=1):
    q.tube([(x+r*cos(tau*i/n),y,z+r*sin(tau*i/n)*s) for i in range(n+1)],t,c,5,False)
def gallery_details():
    q=Batch('WroughtIron')
    for j,z in enumerate([A,B]):
        for x in (L+.135,R-.135):
            for k in range(1,6):
                y=-.716+.116*k
                q.rod((x,y,z+.1),(x,y,z+.757),.011,'green',6)
            for h in (.102,.75,.916): q.box(x,-.014,z+h,.105,.049,.121,'rust',.005)
        for i in range(SECTIONS):
            x=L+.135+(i+.5)*1.026
            for k in range(5):
                u=x+(k-2)*.193
                if (j,i,k)==(0,1,3):
                    # Hammered-in repair in place of a missing ring
                    for d in (-1,1):
                        q.rod((u-.068,-.721,z+.826+.061*d),(u+.068,-.721,z+.826-.061*d),.009,'iron',6)
                    q.rod((u,-.739,z+.826),(u,-.711,z+.826),.016,'rust',7)
                else:
                    skew=.036*sin(i*19+j*5+k*3)
                    ring(q,u,-.716,z+.826,.061,.009,'green' if (j+i*3+k)%11 else 'rust',14,1+skew)
                for d in (-1,1):
                    q.box(u+d*.082,-.716,z+.825,.013,.028,.131,'malachite')
            if j and i==2:
                welds(q,x,z)
                # Consume the four colour choices for this former panel.
                for _ in range(4): rng.random()
                continue
            if j and i in (0,3,4): continue
            for k in range(4):
                xx=x+(k-1.5)*.2565
                # paired, folded iron chevrons
                for d in (-1,1):
                    q.tube([(xx,-.719,z+.11),(xx,-.72,z+.197),(xx+d*.117,-.72,z+.422),(xx,-.72,z+.655),(xx,-.721,z+.748)],.011,'malachite',6)
                ring(q,xx,-.723,z+.422,.079,.011,'green',16,1.33+.052*sin(11*i+7*k+j))
                q.box(xx,-.72,z+.197,.034,.035,.048,'rust' if rng.random()<.29 else 'green',.004)
                q.box(xx,-.72,z+.655,.034,.036,.048,'green',.004)
            for k in range(1,8,2):
                xx=x+(k-4)*1.026/8
                if (j,i,k) in ((0,1,1),(1,2,5)):
                    q.rod((xx,-.72,z+.423),(xx,-.742,z+.423),.015,'rust',6)
                    continue
                q.rod((xx,-.726,z+.423),(xx,-.748,z+.423),.034,'brass' if (i+k)%5 else 'green',8)
                q.rod((xx,-.746,z+.423),(xx,-.756,z+.423),.017,'rust',8)
        for i in range(SECTIONS+1):
            x=L+.135+i*1.026
            q.box(x,-.716,z+.061,.093,.087,.028,'iron',.005)
            q.box(x,-.716,z+.722,.066,.066,.06,'green',.005)
            if (j,i)==(0,2): continue
            q.turn(x,-.716,z+.944,[(0,.039),(.017,.033),(.029,.02),(.052,.033),(.074,.019),(.079,.011)],'malachite',8)
    dent(q,A)
    q.finish()
    q=Batch('Porcelain')
    for z in [A,B]:
        for i in range(RELIEFS_PER_STOREY):
            x=-.3+(i-13)*.1958
            c=pick(['celadon','green','green','malachite','green'])
            if (z==A and i in (4,11,23)) or (z==B and i in (3,11,12)):
                broken_tile(q,x,z,i)
                continue
            skew=.006*cos(i*5.73+z)
            if i in ((8,19) if z==A else (6,)):
                q.box(x,-.852,z-.121,.193,.018,.089,'china' if i==8 else 'indigo',.004,skew)
                for k in range(21):
                    u=x+.085*sin(i*3.21+k*1.77)
                    v=z-.122+.034*cos(k*11)
                    q.add([(u-.006,-.862,v),(u+.003,-.862,v+.003),(u+.009,-.862,v-.002)],[(0,1,2)],'slab' if k%4==0 else 'chalk')
                continue
            q.box(x,-.852,z-.121,.193,.018,.089,c,.004,skew)
            if i in ((1,6,9,13,22) if z==A else (4,14,20,25)):
                tile_scars(q,x,z,i)
            for d in (-1,1):
                u=x+.049*d
                pts=[(u+.044*cos(tau*k/4),-.863,z-.121+.033*sin(tau*k/4)) for k in range(5)]
                q.tube(pts,.0055,'chalk',4,False)
                q.rod((u,-.855,z-.121),(u,-.865,z-.121),.013,'pot' if i%5 else 'chalk',6)
        for x in [L+.229,-.768,R-.226]:
            q.box(x,-.355,z-.213,.179,.711,.071,'slab',.009)
            q.box(x,-.116 if z==A else -.238,z-.292,.164,.244 if z==A else .483,.088,'lime',.007)
            q.box(x,-.112,z-.445,.145,.258,.217,'slab',.009)
        for x in (L+.125,R-.136):
            q.box(x,-.027,z+1.345,.214,.122,2.698,'slab',.009)
            q.box(x,-.095,z+1.334,.16,.041,2.397,'lime',.004)
            for h in (.093,.241,2.43,2.52):
                q.box(x,-.059,z+h,.24,.198,.087,'chalk',.009)
    q.finish()

def roof():
    q=Batch('Roofline')
    for i,x in enumerate((L+.886,R-.918)):
        y=1.13+i*1.64
        q.box(x,y,T-.084,1.33,1.36,.247,'slab',.019)
        q.turn(x,y,T+.032,[(0,.51),(.035,.555),(.73,.566),(.788,.54),(.885,.23),(.916,.216)],'tin' if i else 'slab',32)
        for h in (.054,.398,.756,.933):
            q.turn(x,y,T+h,[(0,.58 if h<.9 else .243),(.032,.58 if h<.9 else .243)],'iron',32)
        q.tube([(x,y-.516,T+.184),(x,y-.72,T+.184),(x,y-.793,T+.096),(x,y-.79,T-.261)],.042,'iron')
        x+=.671*(-1)**i; y+=.572
        q.rod((x,y,T-.221),(x,y,T+1.892),.026,'iron')
        for k in range(3):
            a=tau*k/3
            q.rod((x,y,T+1.15),(x+.94*cos(a),y+.94*sin(a),T-.213),.005,'tin',5)
        a=.29+1.2*i
        q.rod((x-.747*cos(a),y-.747*sin(a),T+1.74),(x+.747*cos(a),y+.747*sin(a),T+1.74),.019,'tin')
        for k in range(8):
            l=.56-k*.042
            u=x+(k-3.5)*.21*cos(a); v=y+(k-3.5)*.21*sin(a)
            q.rod((u-l*sin(a),v+l*cos(a),T+1.76),(u+l*sin(a),v-l*cos(a),T+1.76),.012,'tin')
    for i in range(ROOF_VENTS):
        x=U(-2.62,2.1); y=U(4.8,8.63)
        q.turn(x,y,T-.22,[(0,.143),(.088,.131),(.12,.073),(.56,.069),(.60,.15),(.69,.045)],'slab' if i%2 else 'pot')
    q.finish()

# Water and power were both retrofits. The little middle stack drains only the roof.

def service():
    paint('zinc',(.263,.288,.28),.4,.56,2)
    paint('biscuit',(.49,.424,.29),.46,.05,1)
    paint('rubber',(.034,.03,.026),.56,0,1)
    paint('vermilion',(.634,.113,.022),.53,0,1)
    paint('porcelain',(.67,.692,.576),.19,.04,1)
    q=Batch('Scuppers')
    for j,(x,y,r,low,m) in enumerate(STACKS):
        q.rod((x,y,low),(x,y,T-.18),r,m,14)
        q.turn(x,y,T-.33,[(0,r+.004),(.043,r+.01),(.139,r*1.75),(.164,r*1.75)],'zinc')
        q.turn(x,y,low,[(0,r+.008),(.052,r+.007),(.07,r)],'rust')
        for k in range(6):
            z=low+(T-low)*(k+.41)/6+U(-.094,.009)
            q.turn(x,y,z,[(-.02,r+.001),(-.011,r+.009),(.047,r+.009),(.054,r+.012),(.061,r+.01),(.067,r)],pick([m,m,'rust','zinc']))
            q.turn(x,y,z+.117,[(0,r+.004),(.021,r+.005)],'iron' if k%3 else 'tin')
            q.box(x,y*.69,z+.128,2*r+.057,abs(y*.74),.025,'rust' if k%2 else 'zinc',.003)
            for d in (-1,1): q.rod((x+(r+.016)*d,y-.006,z+.128),(x+(r+.016)*d,y+.052,z+.128),.008,'iron',6)
        for z in (A,B):
            if low>=z: continue
            dx=.18 if j==0 else -.18
            q.tube([(x,y,z+.18),(x+dx*.53,y,z+.091),(x+dx,y,z+.082),(x+dx,-.364,z+.072),(x+dx,-.39,z+.038),(x+dx,-.391,z-.006)],r*.65,'zinc')
    q.finish()

def meter(q,x,z,mat,bg=-.108):
    # protrusion 131 mm, timber stand-off, Bakelite case and inspection disc
    y=bg-.021
    q.box(x,bg-.008,z,.217,.036,.308,'wood',.005)
    q.box(x,y-.026,z,.186,.08,.274,mat,.007)
    q.box(x,y-.063,z+.026,.172,.028,.197,mat,.009)
    q.rod((x,y-.077,z+.038),(x,y-.087,z+.038),.072,'coal',20)
    q.rod((x,y-.088,z+.038),(x,y-.093,z+.038),.061,'biscuit',20)
    q.box(x,y-.094,z+.052,.091,.006,.033,'rubber',.001)
    for i in range(5):
        q.box(x+(i-2)*.016,y-.098,z+.051,.012,.003,.019,'rice' if i<4 else 'red')
        num=('20578' if x>0 else '04712')[i]
        script(q,x+(i-2)*.016,y-.1,z+.051,num,.010,.017,'rubber' if i<4 else 'rice',.00165)
    for i in range(11):
        a=pi*i/10
        q.box(x+.046*cos(a),y-.099,z+.041+.043*sin(a),.003,.002,.007,'iron')
    for i in range(4):
        q.box(x+U(-.009,.009),y-.097,z+.014-.006*i,U(.032,.067),.002,.003,'iron')
    q.rod((x,y-.101,z+.038),(x,y-.104,z+.038),.062,'pane',24)
    q.rod((x,y-.097,z+.032),(x,y-.100,z+.032),.005,'iron',8)
    q.rod((x-.038,y-.1,z+.036),(x+.039,y-.1,z+.036),.0017,'red',4)
    ring(q,x,y-.094,z+.038,.064,.0027,'zinc',24)
    q.box(x,y-.074,z-.099,.159,.036,.068,'rubber',.004)
    for d in (-1,1):
        q.box(x+.054*d,y-.094,z-.092,.02,.006,.026,mat,.002)
        for h in (-.137,.135,-.095):
            xx=x+d*(.055 if h==-.095 else .092)
            yy=y-.103 if h==-.095 else y
            q.rod((xx,yy,z+h),(xx,yy+.012,z+h),.007,'brass',7)
        q.tube([(x+d*.029,y-.064,z-.129),(x+d*.031,y-.05,z-.186),(x+d*.086,y-.019,z-.207),(x+d*.13,y+.009,z-.18),(x+d*.134,y+.009,z-.142),(x+d*.133,y+.009,z+.214),(x+d*.126,y+.03,z+.251)],.007,'rubber',7)
    q.box(x,y-.057,z+.144,.245,.098,.013,'zinc',.002)
    q.box(x,y-.108,z+.136,.24,.009,.016,'rust',.002)

def electric():
    q=Batch('Meters')
    for loc in METERS: meter(q,*loc)
    q.finish()
    q=Batch('Power')
    # Bundles with slack, tie-offs to ceramic spool insulators
    for j,(z0,drop,start,stop) in enumerate([(2.99,.163,-2.944,1.965),(3.05,.10,-2.951,2.325),
                (A+2.82,.325,-2.919,2.187),(A+2.831,.188,-2.716,-.365),(A+2.803,.276,-.365,2.248),
                (B+2.28,.213,-2.811,2.349),(A+2.85,.418,-2.913,-.19)]):
        y=-.154 if j<2 else -.324-j*.017
        pts=[]
        for k in range(27):
            t=k/26
            pts.append((start+(stop-start)*t,y-.067*sin(t*pi)+.013*sin(10*t+j),z0+.046*t-.93*drop*4*t*(1-t)+.009*sin(17*t+j)))
        q.tube(pts,.007 if j%2 else .011,'rubber' if j!=4 else 'rust',7)
        for x,yy,z in (pts[0],pts[-1]):
            q.rod((x,yy-.01,z),(x,.022,z),.014,'rust')
            q.rod((x,yy-.017,z),(x,yy+.016,z),.035,'biscuit',10)
            for h in (-.004,.034):
                q.rod((x,yy+h-.01,z),(x,yy+h,z),.044,'porcelain',10)
            q.box(x,-.072,z,.051,.16,.121,'iron',.005)
    for k,(x,b,t,y) in enumerate([(-2.85,.5,3.05,-.144),(-2.818,1.018,3.092,-.14),
            (-2.49,.248,2.914,-.139),(1.903,.562,3.25,-.142),(1.939,.282,3.03,-.154),
            (1.986,1.29,2.993,-.14),(2.27,.842,2.938,-.127),(-2.794,A+.23,T-.331,-.166),
            (2.174,A+.214,T-.18,-.147)]):
        rad=.009 if k%2 else .013
        q.tube([(x,y+.08,b),(x+.011,y+.029,b+.076),(x,y,b+.112),(x,y,t-.22),(x-.014,y-.022,t-.112),(x+.003,y-.043,t-.074),(x-.009,y-.038,t),(x-.045,y+.114,t+.075)],rad,['rubber','biscuit','zinc','iron'][k%4],8)
        n=6 if k<7 else 9
        for j in range(n):
            z=b+.202+(t-b-.492)*j/(n-1)+U(-.038,.038)
            q.box(x,y+.012,z,.045,.041,.018,['zinc','iron','rust'][j%3],.002)
            q.box(x,y-.01,z,.027,.018,.021,'zinc',.003)
            q.rod((x+.017,y-.011,z),(x+.017,y+.019,z),.005,'iron',6)
    q.tube([(-.313,-.135,3.201),(-.44,-.165,3.238),(-.75,-.213,3.269),(-.816,-.206,A+2.324),(-.792,-.203,A+2.417),(-.462,-.322,A+2.744),(-.312,-.379,A+2.82)],.012,'rubber')
    q.finish()

# All strokes hand drawn on a ten by ten square, X right and Y down.
INK={
 '0':('31517183976838171231',),
 '1':('235159','3979'),
 '2':('132231617283746546281989',),
 '3':('1121718364557687983918',),
 '4':('7179','71521696'),
 '5':('812125456486782918',),
 '6':('7141231618296987745326',),
 '7':('122282725539',),
 '8':('31517183745526182969877655352331',),
 '9':('78598371512113255574837759',),
 '\u751f':('312314','2383','255585','5059','095999'),
 '\u5174':('1224','4153','8164','055595','372819','677889'),
 '\u51fa':('212484','8184','5059','161999','9699'),
 '\u5165':('314256788999','543719'),
 '\u5e73':('125282','2334','8374','055595','5259'),
 '\u5b89':('4051','1214','129283','534637','055595','75674819','376889'),
 '\u53f7':('2124','218284','2484','055595','353777786949'),
 '\u4e8c':('235373','185798'),
 '\u4e03':('15356494','414748588994'),
 '\u798f':('1122','0212321506','2429','2435','415191','4345','438385','4585','4649','469699','4898','4999','6669'),
}
# Custom brush paths for denser characters.
HAN={
 '\u51fa':[
 [(1.78,1.44),(1.94,4.17),(4.71,4.02),(8.01,3.69)],[(8.35,1.26),(8.16,2.8),(7.92,4.13)],
 [(4.63,.21),(5,.64),(4.94,3.98),(5.03,8.58)],[(1.06,5.91),(1.34,8.95),(5,8.62),(8.56,8.32)],
 [(8.85,5.61),(8.74,7.47),(8.44,9.01)]],
 '\u5165':[
 [(3.33,1.04),(4.33,.84),(5.52,3.63),(6.78,5.99),(8.34,7.68),(9.81,8.43)],
 [(4.91,2.98),(4.16,5.33),(2.73,7.31),(.5,9.01)]],
 '\u5e73':[
 [(1.48,1.39),(5.09,1.17),(8.21,.94)],[(1.68,2.46),(2.63,3.31),(2.98,4.27)],
 [(8.2,2.07),(7.45,3.24),(6.36,4.24)],[(.33,5.53),(4.83,5.16),(9.52,4.94)],
 [(4.83,1.41),(5,2.44),(4.93,8.35),(4.86,9.74)]],
 '\u5b89':[
 [(4.26,.02),(5.24,1.31)],[(1.18,1.72),(1.08,2.89),(.62,3.57)],
 [(1.23,1.98),(5,1.71),(8.82,1.58),(8.11,2.95)],
 [(4.54,2.57),(4.18,3.66),(2.58,6.43),(4.89,7.07),(7.31,8.22),(8.61,9.49)],
 [(.36,4.87),(4.8,4.63),(9.54,4.41)],[(7.13,4.63),(6.34,6.18),(5.18,7.64),(3.27,8.77),(.56,9.59)]],
 '\u65b0':[
 [(2,.5),(3,1.4)],[(.6,2),(4.9,1.81)],[(1.53,2.44),(2.03,3.64)],[(4,2.41),(3.31,3.76)],
 [(.32,4.21),(5,3.98)],[(.68,5.77),(4.76,5.55)],[(2.79,4.23),(2.73,9.07),(1.94,8.67)],
 [(1.59,6.57),(.87,7.68),(.2,8.17)],[(3.52,6.57),(4.3,7.38)],[(9,.73),(7.57,1.49),(5.8,1.89)],
 [(5.82,1.65),(5.83,4.46),(5.6,6.62),(5.21,7.81),(4.27,9.06)],[(5.85,4.36),(9.82,4.08)],
 [(7.92,4.34),(7.94,9.61)]],
 '\u8857':[
 [(2.43,.61),(1.52,1.58),(.39,2.47)],[(2.46,2.98),(1.51,4.22),(.17,5.54)],[(1.56,4.19),(1.55,9.43)],
 [(3.02,2.01),(6.44,1.89)],[(4.65,.35),(4.65,3.88)],[(2.57,4.02),(6.75,3.79)],[(3.05,5.92),(6.21,5.72)],
 [(4.62,4.63),(4.57,8.19)],[(2.52,8.65),(6.61,7.62)],[(7.22,1.19),(9.53,1.06)],[(6.95,3.96),(9.76,3.78)],
 [(8.43,4.01),(8.39,9.12),(7.19,8.66)]],
 '\u610f':[
 [(4.64,.08),(5.37,.78)],[(1.76,1.22),(8.54,1.04)],[(3.29,1.49),(3.92,2.53)],[(6.8,1.29),(6.22,2.41)],
 [(.64,2.87),(9.29,2.62)],[(2.31,3.51),(2.38,6.55)],[(2.27,3.55),(7.68,3.35),(7.55,6.33)],
 [(2.49,4.86),(7.37,4.68)],[(2.46,6.17),(7.53,6.02)],[(2.02,7.39),(1.42,8.38),(.64,8.87)],
 [(3.33,7.01),(3.36,8.45),(3.64,9.04),(4.57,9.16),(6.84,9.04),(7.19,8.31)],[(4.79,6.91),(5.84,7.91)],
 [(7.67,7.03),(8.71,7.7),(9.31,8.48)]],
 '\u9686':[
 [(.72,1.08),(.79,9.46)],[(.63,1.14),(3.19,.96),(2.09,3.94),(3.08,5.21),(3.23,6.17),(2.79,6.84),(1.72,6.54)],
 [(5.77,.37),(5.01,1.57),(3.53,2.8)],[(5.23,1.41),(8.08,1.26),(6.77,2.83),(5.21,3.85),(3.25,4.51)],
 [(4.77,2.21),(6.42,3.07),(7.96,3.8),(9.73,4.11)],[(4.92,4.56),(8.29,4.4)],[(4.76,5.14),(4.07,6.32),(3.46,6.96)],
 [(4.43,5.99),(9.08,5.8)],[(6.39,5.07),(6.35,9.14)],[(4.51,7.57),(8.57,7.35)],[(3.02,9.29),(9.67,9.02)]],
}

def script(q,cx,y,cz,code,w,h,mat,weight=.01,lean=0):
    # Each stroke is a continuous tapered strip with the tip of a dry brush.
    brush=not code.isdigit()
    density=.786 if code in '\u798f\u9686\u610f\u65b0\u8857' else 1  # Stroke density for the blessing and street name
    if code in '\u65b0\u8857': density=.475  # New Street
    if code in '\u610f\u9686': density=.638  # Detail in the prosperity inscription
    for stroke in HAN[code] if code in HAN else INK[code]:
        path=[(int(stroke[i]),int(stroke[i+1])) for i in range(0,len(stroke),2)] if isinstance(stroke,str) else stroke
        points=[V((cx+w*(a-5)/10+h*lean*(5-b)/10,y,cz+h*(5-b)/10)) for a,b in path]
        yy=U(-.00049,-.0001) if brush else -.00017
        for j,(a,b) in enumerate(zip(points,points[1:])):
            if (a-b).length<.0001: continue
            t=(b-a).normalized(); s=V((t.z,0,-t.x))
            d=density*weight*.5
            p=a-d*.47*t+V((0,yy,0)); v=b+d*.53*t+V((0,yy,0))
            head=U(.651,1.32) if brush else 1
            tail=U(.288,.731) if j==len(points)-2 and brush else 1
            m=p.lerp(v,.571)+s*d*U(-.214,.135) if brush else p.lerp(v,.5)
            q.add([p+s*d*head,m+s*d*1.08,v+s*d*tail,v-s*d*tail,m-s*d,p-s*d*head],[(0,1,4,5),(1,2,3,4)],mat)

def plate(q,x,y,z,w,h,letters='27',mat='indigo'):
    q.box(x,y,z,w,.016,h,mat,.004)
    for s in [-1,1]:
        q.box(x,y-.008,z+s*(h*.5-.011),w-.021,.002,.004,'porcelain')
        q.box(x+s*(w*.5-.011),y-.008,z,.004,.002,h-.021,'porcelain')
        for d in (-1,1):
            u=x+s*(w*.5-.022); v=z+d*(h*.5-.021)
            q.rod((u,y-.013,v),(u,y-.007,v),.006,'tin',7)
    for i,c in enumerate(letters):
        script(q,x+(.5+i-len(letters)/2)*w*.76/len(letters),y-.01,z,c,w*.72/len(letters),h*.82,'porcelain',h*.064)

def notice(q,x,y,z,w,h,index,c='paper',torn=False,tilt=0):
    def pt(u,v,dy=0):
        return (x+u+v*tilt,y+dy,z+v-tilt*u)
    def quad(u,v,a,b,m,dy):
        q.add([pt(u-a/2,v-b/2,dy),pt(u+a/2,v-b/2,dy),pt(u+a/2,v+b/2,dy),pt(u-a/2,v+b/2,dy)],[(0,1,2,3)],m)
    n=13
    for j in range(n):
        a=w*(j/n-.5); b=a+w/n
        if index<0: h1=h2=0
        else:
            h1,h2=([U(.065,.28)*h,U(.01,.23)*h] if torn else [U(0,.003),U(0,.003)])
        q.add([pt(a,-h/2+h1),pt(b,-h/2+h2),pt(b,h/2),pt(a,h/2)],[(0,1,2,3)],c)
    for d in (-1,1):
        quad(d*w*.367,h*.438,.027,.038,'tape',-.0012)
    if index<0: return
    quad(0,h*.317,w*.85,h*.011,'wine',-.0006)
    for i in range(0 if index in (3,4,5) else 5):
        quad((i-2)*w*.118,h*.386,w*.06,U(.038,.072)*h,'wine',-.0007)
        quad((i-2)*w*.118,h*.386,w*.096,h*.023,'wine',-.00076)
    for i in range(10):
        ht=.23-i*.054
        for k in range(3):
            off=(k-1)*.274
            quad(w*off,h*ht,w*U(.084,.27),h*U(.006,.021),'wood' if k or i%4 else 'red',-.0006)
    ring(q,x+.26*w,y-.0024,z-.186*h,w*.115,.0021,'red',13)
    ring(q,x+.26*w,y-.0024,z-.186*h,w*.083,.00081,'red',12)
    for j in range(3):
        quad(.252*w,j*h*.026-.202*h,.087*w,.011*h,'red',-.0016)
    if index in (3,4,5):
        # Receipt number and wicket date, plus broken type along the rows.
        for j,k in enumerate(('1986','0407','2716')[index-3]):
            script(q,x+w*(j-1.5)*.119,y-.002,z+h*.383,k,w*.082,h*.089,'seal',.002)
        for i in range(9):
            for j in range(3):
                quad((j-1)*w*.274+U(-.011,.011),h*(.241-.054*i),.0029,U(.004,.008),'wood',-.001)
    if index%3==0:
        for j in range(7):
            quad(-w*.43+.131*w*j,h*.034,w*.003,h*.491,'teak',-.0011)
    if torn:
        # triangular return of a curled paper edge
        q.add([pt(-.50*w,-.265*h),pt(-.486*w,-.319*h,-.011),
               pt(-.314*w,-.367*h,-.009),pt(-.323*w,-.414*h)],
               [(0,1,2),(0,2,3)],'paper')

def postings():
    rng.seed(SEED+78)
    paint('paper',(.674,.556,.355),.86,0,1)
    paint('tape',(.454,.324,.17),.53,.1,1,alpha=.82)
    paint('lacquerRed',(.56,.039,.021),.65,0,1)
    paint('seal',(.035,.022,.018),.7,0,1)
    craft.principled(M['lacquerRed']).inputs['Sheen Weight'].default_value=.088
    q=Batch('NewYear')
    # Prosperity in business and safety on every journey
    for x,z,y,phrase,ang in [(-2.668,1.966,-.114,'\u751f\u610f\u5174\u9686',-.014),(2.122,2.089,-.112,'\u51fa\u5165\u5e73\u5b89',.024)]:
        fixed=q
        if x>0:
            q=Batch('LooseCouplet')
            # Split the backing along the same fold as the ink.
            for j in range(21):
                u=(j/21-.5)*.202
                a=U(-.389,-.383)
                b=U(-.389,-.383)
                for v,v2,c,d in [(a,b,-.172,-.172),(-.172,-.172,.388,.388)]:
                    q.add([(x+k+ang*t,y,z+t) for k,t in [(u,v),(u+.202/21,v2),(u+.202/21,d),(u,c)]],[(0,1,2,3)],'lacquerRed')
            for d in (-1,1): q.box(x+.008+.076*d,y-.0017,z+.35,.026,.0016,.049,'tape')
        else: notice(q,x,y,z,.202,.777,-1,'lacquerRed',False,ang)
        for j,c in enumerate(phrase):
            off=(1.5-j)*.173
            xx=x+off*ang+U(-.006,.006); zz=z+off+U(-.004,.004)
            script(q,xx,y-.0013,zz,c,.151,.153,'seal',.0141,ang+.045)
            for k in range(4):
                a=k*pi*.5
                q.rod((xx+.084*cos(a),y-.0014,zz+.083*sin(a)),(xx+.084*cos(a+pi/2),y-.0014,zz+.083*sin(a+pi/2)),.0016,'teak',4)
        paper_edges(q,x,y,z,ang)
        if x>0:
            peel(q,x,y,z)
            q=fixed
    plate(q,-2.68,-.119,2.512,.244,.143)
    plate(q,2.137,-.117,2.628,.248,.139,'\u65b0\u8857')  # New Street
    plate(q,-.789,-.008,A+1.55,.116,.098,'\u4e03','malachite')  # Seven
    plate(q,-.275,-.008,3.296,.206,.079,'\u4e8c\u4e03\u53f7')  # No. 27
    q.finish()
    q=Batch('Postings')
    for j,(x,y,z,w,h) in enumerate([
        (-2.71,-.12,1.452,.182,.213),(-2.592,-.118,.947,.124,.185),(-2.65,-.144,.679,.236,.189),
        (2.127,-.118,1.183,.172,.214),(2.07,-.124,.991,.145,.159),(2.193,-.142,.641,.12,.251),
        (-2.607,-.114,2.737,.15,.226),(-2.685,-.116,2.813,.15,.123),
        (-.021,.058,A+1.317,.181,.267),(1.135,.058,A+1.345,.15,.16),
        (-2.318,.082,2.198,.095,.177),(.269,2.511,1.795,.202,.29),
        (.498,2.512,1.792,.2,.25),(-.93,2.51,2.242,.166,.257)]):
        notice(q,x,y,z,w,h,j,pick(['paper','paper','rice','chalk','pot','celadon']),j%2,U(-.095,.126))
    q.finish()

# Clover, sword fern and old enamel tins. Shelf tuples are x, elevation, length, count.


def leaf_materials():
    paint('earth',(.044,.029,.021),.91,0,1)
    paint('olive',(.226,.285,.071),.49,0,1)
    paint('wax',(.058,.208,.091),.29,0,1)
    paint('pea',(.291,.421,.105),.4,0,1)
    paint('dead',(.291,.165,.056),.64,0,1)
    paint('yellow',(.81,.459,.054),.37,0,1)
    paint('flame',(.623,.065,.042),.52,0,1)
    paint('barrel',(.087,.205,.26),.44,.19,1)
    for key in GREENS:
        nt=M[key].node_tree
        p=craft.principled(M[key])
        out=nt.nodes.get('Material Output')
        trans=nt.nodes.new('ShaderNodeBsdfTranslucent')
        nt.links.new(p.inputs['Base Color'].links[0].from_socket,trans.inputs[0])
        mix=nt.nodes.new('ShaderNodeMixShader'); mix.inputs[0].default_value=.24
        nt.links.new(p.outputs[0],mix.inputs[1]); nt.links.new(trans.outputs[0],mix.inputs[2])
        nt.links.new(mix.outputs[0],out.inputs[0])

def holder(q,x,y,z,r,idx,tin=False,broken=False):
    h=r*U(1.21,2.02) if tin else r*U(1.14,1.73)
    mat=pick(['barrel','yellow','zinc','vermilion','rice','green']) if tin else pick(['pot','pot','pot','pot','celadon','wood','slab','teak'])
    if tin:
        q.turn(x,y,z,[(0,r*.97),(.007,r),(.031,r*.994),(h-.01,r*.991),(h,r)],mat)
        for t in [0,.21,.81,.962]:
            q.turn(x,y,z+h*t,[(0,r*1.015),(.008,r*1.02)],'tin' if t else 'rust')
        q.box(x,y-r,z+h*.5,r,.006,h*.376,pick(['rice','paper','wine','leaf']),.002)
        for i in range(3):
            q.box(x,y-r-.003,z+h*(.423+i*.072),r*U(.22,.785),.003,h*.034,'red' if idx%2 else 'indigo')
    else:
        q.turn(x,y,z,[(0,r*.594),(.018,r*.673),(h*.716,r*.886),(h*.834,r*.977),(h,r*.94)],mat)
        q.turn(x,y,z,[(h*.737,.965*r),(h*.774,1.024*r)],'rust' if idx%3 else 'lime')
        if broken:
            # A V knocked through a section of the lip
            a=U(-2.04,-.84)
            q.tube([(x+r*.976*cos(a+.36+j*(tau-.67)/20),y+r*.976*sin(a+.36+j*(tau-.67)/20),z+h-.011+U(-.002,.002)) for j in range(21)],.015,mat,6)
            q.tube([(x+r*.986*cos(a+.268),y+r*.986*sin(a+.268),z+h-.01),(x+r*.98*cos(a),y+r*.98*sin(a),z+h*.82),(x+r*.98*cos(a-.28),y+r*.98*sin(a-.28),z+h-.01)],.006,'teak',5)
            q.tube([(x+r*.981*cos(a),y+r*.981*sin(a),z+h*.84),(x+.934*r*cos(a-.116),y+.934*r*sin(a-.116),z+h*.74),(x+.88*r*cos(a-.04),y+.88*r*sin(a-.04),z+h*.68),(x+.834*r*cos(a-.158),y+.834*r*sin(a-.158),z+h*.56)],.0035,'coal',4)
        else: q.turn(x,y,z,[(h-.028,r),(h-.016,r*1.028),(h-.004,r*1.017),(h+.002,r)],mat)
    q.turn(x,y,z,[(h-.005,r*.868),(h+.005,r*.839)],'earth',14)
    return (x,y,z+h+.001)

def animate_plant(q,root,wind,phase):
    # Progressive tip displacement. The root stays fixed and the wave travels down the leaves.
    q.v=[(min(R-.012,max(L+.01,x)),max(EDGE+.009,y),z) for x,y,z in q.v]
    ob=q.finish()
    x0,y0,z0=root
    data=[]
    for x,y,z in q.v:
        d=min(1.,(((x-x0)**2+2*(y-y0)**2+(z-z0)**2)**.5)/.53)
        amp=wind*d**1.47
        data.append((x,y,z,amp,16*(x-x0)-7*d+phase))
    def pose(w,f):
        out=[]
        for x,y,z,amp,p in data:
            t=p+f*.175
            dx=amp*((w-.23)+.194*sin(t)+.127*cos(2.63*t))
            dy=-amp*(.157*w+.071*cos(t))
            dz=amp*(.233*sin(t*.77)+.082*cos(t*1.49)+.148*w)
            out.append((min(R-.012,max(L+.01,x+dx)),max(EDGE+.009,y+dy),z+dz))
        return out
    breathe(ob,pose,WIND,phase)

def fern(root,r,idx,variant):
    q=Batch('SwordFern')
    x,y,z=root
    for leaf in range(FERN_STEMS[variant%len(FERN_STEMS)]):
        a=leaf*2.399+U(-.31,.31)
        length=U(2.69,4.96)*r
        drop=U(.7,1.35) if leaf%4 else U(-.61,.397)
        tint=pick(GREENS)
        phase=U(-2.5,2.5)
        count=pick([14,15,15,17,19])
        curl=U(-.3,.23)
        stem=[]
        for i in range(count+1):
            u=i/count
            reach=length*(u*.955-u**2*.321)
            xx=x+cos(a+u*.283*sin(phase+u*3.3))*reach
            yy=y+.53*sin(a+curl*u)*reach
            zz=z+length*(1.078*u-(drop+1.0)*u*u+.041*sin(8*u)*u)
            stem.append(V((xx,yy,zz)))
        q.tube(stem,[.0054*(1-.69*i/count) for i in range(count+1)],'olive',4,False)
        side=V((-sin(a),cos(a)*.65,.173*cos(a))).normalized()
        for i in range(2,count):
            u=i/count
            wid=length*.162*U(.72,1.182)*sin(pi*(.104+.886*u))**.686
            t=(stem[i+1]-stem[i-1]).normalized()
            for d in (-1,1):
                p=stem[i]+t*U(-.002,.006)
                v=side*wid*d+t*wid*U(.359,.759)
                bend=V((0,0,U(.006,.025)))
                tip=p+v-bend*(1.03+.37*sin(leaf*23+i*.76))
                mid=p+v*.528
                off=t*U(.091,.191)*wid
                half=mid+V((0,0,.005))
                wide=p+v*.247
                slim=p+v*.79-bend*.43
                twist=V((0,-.004,.005*sin(phase+u*5)))
                mat=('dead' if leaf==12 and i>9 else tint if i<count-2 else pick(['pea',tint]))
                if (leaf*7+i)%21==11 and i>count-5: mat='dead'
                q.add([p,wide+off*.791,mid+off+twist,slim+off*.592,tip,slim-off*.523,mid-off-twist,wide-off*.695,half,slim+twist*.55],
                      [(0,1,8),(1,2,8),(8,2,3,9),(9,3,4),(4,5,9),(8,9,5,6),(6,7,8),(7,0,8)],mat,True)
                if i%3==0:
                    q.add([p,half+off*.084,slim,half-off*.087],[(0,1,2,3)],'olive')
    animate_plant(q,root,.165,idx%8)

def rosette(root,r,idx,high=False):
    q=Batch('Swords')
    x,y,z=root
    for i in range(15 if high else 11):
        a=i*2.399+U(-.38,.38); c=cos(a); s=sin(a)
        ht=r*U(1.88,4.1)*(1.544 if high else 1.)
        reach=r*U(.65,2.19)
        fold=U(.16,1.17) if idx%3 else U(.15,.44)
        w=r*U(.178,.64) if idx%2 else r*U(.108,.322)
        mat=pick(GREENS+[('dead' if i%3 else 'pea')])
        vs=[]; fs=[]
        for j in range(7):
            u=j/6
            p=V((x+reach*c*u**1.39,y+reach*s*u**1.38*.74,z+ht*(u-fold*u*u)))
            width=w*(.14+.86*sin(u*pi)**.753)
            l=V((-s,c,.26*cos(a+u*4)))*width
            vs.extend([p-l,p+V((0,0,width*.384)),p+l])
            if j:
                k=j*3
                fs.extend([(k-3,k-2,k+1,k),(k-2,k-1,k+2,k+1)])
        q.add(vs,fs,mat,True)
    if idx%3==2:
        for i in range(6):
            u=x+U(-r,r)
            v=y+U(-r,r)*.7
            h=z+U(r*2.44,r*3.42)
            q.rod((x,y,z),(u,v,h),.003,'moss',4)
            for j in range(5):
                a=tau*j/5
                dx=cos(a)*.019; dz=sin(a)*.021
                q.add([(u,v,h),(u+dx-dz*.563,v-.006,h+dz+dx*.56),(u+dx*1.43,v-.011,h+dz*1.43),(u+dx+dz*.52,v-.004,h+dz-dx*.51)],[(0,1,2,3)],'flame' if idx%2 else 'yellow')
            q.rod((u,v-.013,h),(u,v,h),.007,'yellow',6)
    animate_plant(q,root,.098 if high else .062,idx%7)

def moneyplant(root,idx):
    q=Batch('Pothos')
    x,y,z=root
    for l in range(4):
        size=U(.431,.94)
        drift=U(-.27,.32)
        phase=U(0,tau)
        stem=[]
        for i in range(14):
            t=i/13
            p=V((x+drift*t+.047*sin(t*7+phase)*t,y-(.26+.037*sin(t*8))*(1-(1-t)**9),z+.074*sin(t*6)*math.exp(-4*t)-size*t**1.4))
            stem.append(p)
            if not i: continue
            d=-1 if i%2 else 1
            size2=U(.05,.108)*(1.14-.53*t)
            mid=p+V((size2*d*.62,0,-size2*.41))
            tip=mid+V((size2*d*.517,.007,-size2*.72))
            side=V((size2*.35,U(-.026,.028),size2*.39))
            q.add([p,mid+side,tip,mid-side,mid-V((0,.022,0)),p+.82*side,p-.82*side],
                [(0,5,1,4),(1,2,4),(2,3,4),(4,3,6,0)],pick(GREENS),True)
        q.tube(stem,.0047,'moss',4)
    animate_plant(q,root,.106,idx%7)

def garden():
    rng.seed(FERN_SEED)
    leaf_materials()
    q=Batch('WindowBoxes')
    idx=0
    for x,z,w,n in POT_BOARDS:
        q.box(x,-.532,z-.018,w,.29,.036,'teak' if n%2 else 'green',.004)
        q.box(x,-.665,z+.046,w,.021,.116,'green' if n in (3,5) else 'wood',.004)
        for d in (-1,1):
            xx=x+(w/2-.068)*d
            q.tube([(xx,-.716,z+.031),(xx,-.715,z-.073),(xx,-.449,z-.062),(xx,-.393,z-.022),(xx,-.398,z+.042)],.012,'iron',6)
            q.box(xx,-.67,z+.032,.026,.024,.173,'rust',.002)
        for i in range(n):
            u=x+(i+.5-n/2)*w/n+U(-.021,.021)
            r=w/n*U(.312,.438)
            root=holder(q,u,-.525+U(-.02,.02),z-.001,r,idx,idx in TIN_INDICES,idx in BROKEN)
            rosette(root,r,idx,idx in (0,4,7,10,13,17,19))
            if idx in (2,5,12,16,20): moneyplant(root,idx)
            idx+=1
    for i,(x,z) in enumerate(FLOOR_POTS):
        r=U(.116,.193)
        root=holder(q,x,-.374,z+.004,r,idx)
        rosette(root,r,idx,True)
        idx+=1
    for i,(x,y,z,r) in enumerate(HANGING):
        root=holder(q,x,y,z,r,idx)
        for k in range(3):
            a=tau*k/3+.541
            q.tube([(x+.01,y,B-.221),(x+r*cos(a),y+r*sin(a),root[2]+.021),(x+r*.76*cos(a),y+r*.76*sin(a),z+.03),(x,y,z-.018)],.005,'teak',5)
        q.rod((x,y,B-.291),(x,y,B-.16),.015,'iron')
        q.rod((x,y,B-.211),(x,y,B-.176),.042,'rust')
        fern(root,r,idx,i)
        idx+=1
    q.finish()

# Split bamboo rail, clothespins fashioned from wood, double folded towels.


def pin(q,x,y,z):
    c=pick(['teak','teak','teak','red','green','chalk'])
    a=U(-.11,.117)
    for d in (-1,1):
        q.box(x,y+d*.019,z,.017,.016,.091,c,.002,a)
    q.rod((x-.013,y,z+.011),(x+.013,y,z+.011),.012,'tin',8)
    q.rod((x-.014,y,z+.011),(x+.014,y,z+.011),.006,'rubber',6)

def draped(q,x,y,z,w,h,mat,trim,idx):
    nx=40
    n=43
    phase=idx*1.431
    twist=[.16,-.064,.39,-.224,.176,-.19][idx]
    def pose(wind,f):
        vs=[]
        for j in range(n+1):
            # return, half cylinder over pole, blowing front
            v=(j-9)/34
            for i in range(nx+1):
                u=i/nx
                p=tau*(u*(3.92+.46*cos(phase))+.129*sin(10*u+v)+.081*sin(f*.113+v*2.9+u*3))
                if j<4: yy=.041; zz=-(4-j)*.041
                elif j<10:
                    yy=.041*cos((j-4)*pi/5)
                    zz=.041*sin((j-4)*pi/5)
                else: yy=-.042; zz=-v*h
                k=max(0,v)
                wav=sin(6*u+phase-f*.137+v*5.6)
                a=wind*k**1.38
                xx=x+w*(u-.5)+(.163 if idx<4 else .102)*a+.009*k*sin(p+phase)+.019*v*wav
                yy-=.039*a+.008*k*wav+(k+.096)*(.016*sin(p)+.004*cos(p*2.09))
                zz+=.052*a+.012*(u-.5)+k*k*(.017*wav+.009*sin(p)+twist*w*(u-.5))
                if idx==4:
                    xx+=.029*k*wav+.018*k*k*sin(4*u+phase)
                    zz+=k*k*(.062*(u-.5)+.039*(u-.33)**2)
                if idx==2:
                    xx-=k*.072*(u-.5)
                    zz+=.072*k*k*abs(u-.402)
                if idx==3:
                    yy+=.014*sin(9*v+phase)*k
                    zz+=.078*k*k*(1-u)**2
                vs.append((xx,y+yy,z+zz))
        return vs
    q.v=pose(0,0)
    for j in range(n):
        for i in range(nx):
            k=j*(nx+1)+i
            c=mat
            if i==0 or i==nx-1 or (j in (38,41,42) if idx%2 else j in (39,40,36)): c=trim
            if idx==1:
                if i%7 in (1,2): c=trim
                if j in (24,26,28): c='barrel'
            if idx==2:
                if (i%10 in (3,4)) != (j%6==1): c='green'
            if idx==3:
                # faded flower print
                a=i%10-5; b=(j+(i//10%2)*3)%8-4
                if (a*a/1.4+b*b*1.59)<8: c='wine' if abs(a)+abs(b)>1 else 'cream'
                elif a==3 and b in (1,2): c='moss'
            if idx==4 and (i in (4,33,36) or j==19): c=trim
            if idx==4:
                if 5<i<14 and 25<j<33: c='cream' if i not in (6,13) and j not in (26,32) else 'biscuit'
                if i==12 and j in (27,29,31): c='wine'
                if i%4 in (0,1) and j==34: c='wine'
            if j==42 and idx in (0,3,4) and i%2 and (i*11)%7!=3: continue
            q.f.append((k,k+nx+1,k+nx+2,k+1)); q.s.append(True)
            q.ids.append(q.mats.setdefault(c,len(q.mats)))
    ob=q.finish()
    breathe(ob,pose,WIND,idx)

def socks(q,x,y,z):
    for j in range(2):
        q1=Batch('Sock')
        u=x+(j-.5)*.112
        mat='denim' if j==0 else 'indigo'
        # The bend of a small woollen sock
        q1.tube([(u,y,z),(u,y,z-.028),(u-.014,y,z-.122),(u-.012,y,z-.151),
                 (u+.019,y-.002,z-.182),(u+.073,y-.008,z-.218),(u+.089,y-.006,z-.215)],
                [.036,.041,.037,.043,.039,.032,.008],mat,10)
        for k in range(2):
            q1.rod((u,y,z-.014*k-.018),(u,y,z-.014*k-.011),.042,'rice',10)
        q1.v=[(a-u,b-y,c-z) for a,b,c in q1.v]
        ob=q1.finish(); ob.location=(u,y,z)
        for f,w in WIND:
            ob.rotation_euler=(.052*sin(f*.185+j)-w*.055,-.338*w+.067*sin(f*.19+j),j*.31+.11*sin(f*.241+j))
            ob.keyframe_insert('rotation_euler',frame=f+j+1)
        ob.animation_data.action.name='HOUSE_SockGust'
        pin(q,u,y,z+.031)

def laundry():
    rng.seed(LAUNDRY_SEED)
    paint('denim',(.042,.126,.178),.82,0,1)
    paint('cream',(.591,.418,.241),.84,0,1)
    paint('bamboo',(.439,.291,.091),.57,0,1)
    q=Batch('Bamboo')
    y=-.746
    z=B+1.277
    for x in [-1.812,.159]:
        q.rod((x,-.705,B+.288),(x,-.702,z+.085),.025,'bamboo')
        for h in [.568,.845,.911,1.142]:
            q.rod((x,-.703,B+h),(x,-.703,B+h+.029),.029,'teak')
        for h in (.741,.91,1.271):
            for j in range(3):
                ring(q,x,-.715,B+h+.008*j,.034,.006,'rubber',10,.41)
    q.rod((-1.985,y,z),(.27,y,z),.021,'bamboo')
    for i in range(7):
        x=-1.831+i*.319
        q.rod((x,y,z),(x+.018,y,z),.024,'teak')
    for i,(x,w,h,c,d) in enumerate(WASH):
        draped(Batch('DryingCotton'),x,y,z,w,h,c,d,i)
        for s in (-1,1): pin(q,x+s*(w*.5-U(.023,.064)),y,z+.031)
    for i,(x,w,h,c,d) in enumerate([(-.917,.332,.473,'rice','wine'),(1.39,.265,.36,'denim','rice')]):
        draped(Batch('TeaTowel'),x,-.73,A+.919,w,h,c,d,4+i)
        for s in (-1,1): pin(q,x+s*(w*.5-U(.016,.058)),-.719,A+.954)
    socks(q,-1.697,y,z)
    for x in [-1.924,-1.882,.083,.197]:
        pin(q,x,y,z+.028)
    q.finish()


def lathe(q,x,y,z,profile,mat,n=18):
    # Ordered section can return down the inside of a bowl, unlike tube().
    vv=[]; fs=[]
    for j,(r,h) in enumerate(profile):
        for k in range(n):
            a=tau*k/n
            vv.append((x+r*cos(a),y+r*sin(a),z+h))
            if j:
                u=(j-1)*n+k; v=(j-1)*n+(k+1)%n
                fs.append((u,v,v+n,u+n))
    q.add(vv,fs,mat,True)

def crockery(q,x,y,z,r,kind):
    mat=pick(['china','china','celadon','rice','porcelain'])
    band=pick(['barrel','vermilion','indigo','indigo','green'])
    h=r*U(.52,.78) if kind==0 else r*.212
    count=pick([2,3,3,4,5,6,7])
    for j in range(count):
        xx=x+U(-.008,.008)
        yy=y+U(-.009,.009)
        k=z+j*.022
        a=r*U(.96,1.03)
        lathe(q,xx,yy,k,[(a*.44,0),(a*.45,.007),(a*.682,h*.23),(a*.88,h*.632),(a,h),(a-.004,h),(a*.839,h*.67),(a*.58,h*.345),(.001,.012)],mat,14)
        lathe(q,xx,yy,k,[(a*.978,h*.865),(a*.998,h*.951)],band,14)

def bottle(q,x,y,z,r,h,kind):
    m=pick(['teaGlass','soy','amberGlass','jadeGlass','china'])
    cap=pick(['red','tin','brass','red','rice'])
    if kind==0:
        profile=[(0,.891),(.042,1),(.618,1),(.688,.909),(.74,.56),(.82,.396),(.931,.375),(.952,.433)]
        scale=.441
    elif kind==1:
        profile=[(0,.742),(.056,.96),(.264,1.01),(.748,.995),(.779,.935),(.816,.55),(.875,.48),(.96,.517)]
        scale=.56
    else:
        profile=[(0,.871),(.045,1),(.735,1),(.818,.922),(.864,.84),(.91,.857)]
        scale=.928
    q.turn(x,y,z,[(h*k,r*a) for k,a in profile],m,14)
    q.turn(x,y,z+h*.894,[(0,r*scale),(.007,r*scale*1.054),(h*.102,r*scale),(h*.112,r*scale*.905)],cap,12)
    if rng.random()<.16: return
    # partial wrap labels, radial rotation and blind overlap
    top=h*U(.47,.619); bot=h*U(.114,.269)
    a=U(-.68,.44)
    c=pick(['paper','red','yellow','rice','paper'])
    ink='wine' if c!='red' else 'rice'
    def wrap(lo,hi,w,rad,mat):
        pts=[]
        n=9
        for j in range(n):
            u=a+w*(j/4-1)
            pts.extend([(x+r*rad*sin(u),y-r*rad*cos(u),z+k) for k in (lo,hi)])
        q.add(pts,[(j,j+2,j+3,j+1) for j in range(0,2*n-2,2)],mat,True)
    wrap(bot,top,1.396,1.036,c)
    wrap(top-.012,top-.005,1.344,1.054,ink)
    for j in range(3):
        b=bot+(top-bot)*(.159+.183*j)
        wrap(b,b+.005,U(.36,.94),1.06,ink)

def jar(q,x,y,z,r,h,kind):
    if kind==0:
        mat=pick(['pot','soy','lac','barrel','celadon'])
        q.turn(x,y,z,[(.0,.69*r),(.025,.78*r),(h*.47,r),(h*.76,.97*r),(h*.868,.825*r),(h*.901,.65*r),(h*.972,.703*r)],mat,18)
        q.turn(x,y,z+h*.884,[(0,.858*r),(.012,.905*r),(.036,.58*r),(.05,.47*r)],pick(['paper','vermilion','rice','soy']),14)
        q.turn(x,y,z+h*.893,[(0,.928*r),(.007,.924*r)],'bamboo',16)
        if rng.random()<.7:
            # small red diamond
            q.add([(x-r*.49,y-r,z+h*.576),(x,y-r*1.04,z+h*.296),(x+r*.49,y-r,z+h*.576),(x,y-r*1.02,z+h*.847)],[(0,1,2,3)],'red')
            script(q,x,y-r*1.06,z+h*.58,'\u798f',r*.63,r*.63,'seal',.005)  # Good fortune
    else:
        c=pick(['tin','vermilion','celadon','porcelain','indigo','green','rust'])
        q.turn(x,y,z,[(0,.908*r),(.014,r),(h*.99,r),(h,r*.94)],c)
        for k in (0.,.831,.943):
            q.turn(x,y,z+h*k,[(0,r*1.018),(.008,r*1.023)],'tin')
        if kind==1:
            q.box(x,y-r,z+h*.5,1.18*r,.004,h*.435,'paper',.001)
            for j in range(4):
                q.box(x,y-r-.003,z+h*(.374+j*.073),U(.53,.998)*r,.004,h*.039,'red' if j>1 else 'indigo')
        else:
            q.turn(x,y,z+h-.008,[(0,r*1.01),(.016,r*1.06),(.028,.925*r),(.045,.486*r),(.052,.241*r)],'tin')
            q.turn(x,y,z+h+.04,[(0,.18*r),(.026,r*.26),(.036,r*.226)],'coal',12)
            for d in (-1,1):
                q.tube([(x+d*r*.91,y-.04,z+h*.72),(x+d*r*1.19,y-.048,z+h*.75),(x+d*r*1.254,y,z+h*.77),(x+d*r*1.189,y+.043,z+h*.75),(x+d*r*.91,y+.042,z+h*.73)],.009,'rubber')

def mug(q,x,y,z,r,h,mat):
    rim=pick(['red','indigo','wine','green'])
    lathe(q,x,y,z,[(r*.78,0),(r,.008),(r,h),(r-.004,h),(r-.004,.014),(0,.014)],mat,14)
    q.turn(x,y,z+h-.006,[(0,r*1.056),(.006,r*1.09)],rim,14)
    # open the rim again, no disc
    for _ in range(2):
        q.f.pop(); q.ids.pop(); q.s.pop()
    q.tube([(x+r*(.881+.785*sin(j*pi/8)),y,z+h*(.523+.318*cos(j*pi/8))) for j in range(9)],.006,mat,6)
    q.rod((x,y-r-.002,z+h*.53),(x,y-r+.003,z+h*.53),r*.324,rim,10)

def kettle(q,x,y,z,r,c):
    q.turn(x,y,z,[(0,r*.755),(.017,.871*r),(.056,r),(r*.963,r*.93),(r*1.188,.67*r),(r*1.201,.627*r)],c,20)
    q.turn(x,y,z+r*1.179,[(0,r*.643),(.013,r*.713),(.039,r*.332),(.041,r*.196)],'tin')
    q.turn(x,y,z+r*1.401,[(0,r*.154),(.024,r*.23),(.033,r*.198)],'rubber')
    q.tube([(x+r*.82,y,z+r*.44),(x+r*1.29,y,z+r*.683),(x+r*1.454,y,z+r*1.309),(x+r*1.79,y,z+r*1.384)],[.042,.03,.018,.021],c,10)
    q.tube([(x+.88*r*cos(j*pi/14),y,z+r*(1.014+1.13*sin(j*pi/14))) for j in range(15)],.013,'rubber',8)
    q.tube([(x+.883*r*cos(j*pi/14),y,z+r*(1.014+1.134*sin(j*pi/14))) for j in range(4,11)],.018,'teak',8)

def pantry():
    rng.seed(KITCHEN_SEED)
    q=Batch('ShelfContents')
    paint('jadeGlass',(.028,.114,.075),.134,.26,1)
    paint('teaGlass',(.106,.142,.084),.102,.11,1)
    paint('soy',(.063,.026,.017),.17,.07,1)
    paint('amberGlass',(.239,.081,.023),.128,.14,1)
    for j,z in enumerate(SHELVES):
        for x in (-2.175,-.824,.219,1.26):
            q.box(x,2.49,z-.137,.045,.049,.287,'wood',.003)
            q.box(x,2.335,z-.043,.054,.35,.056,'teak',.003)
            q.rod((x,2.475,z-.25),(x,2.186,z-.042),.016,'iron')
        h=z+.022
        kinds=('KK cc bb   cbb jjj Bm',
               'bbbbb ccb kcc J bbbb',
               'ccjBB j jbcjj K  mb',
               'jBBj  K c BBkk ccj')[j].replace(' ','')
        slots={'c':.26,'b':.124,'B':.17,'k':.31,'K':.395,'j':.234,'m':.17,'J':.307}
        sc=3.585/sum(slots[i] for i in kinds)
        x=-2.291
        for i,key in enumerate(kinds):
            w=slots[key]*sc
            cx=x+w*U(.466,.533); x+=w
            y=U(2.238,2.306)
            r=w*U(.351,.452)
            if key=='K': kettle(q,cx-w*.105,y,h,w*.334,pick(['tin','zinc','rice']))
            elif key=='k': jar(q,cx,y,h,w*.36,U(.145,.235),2)
            elif key in 'bB': bottle(q,cx,y,h,r,U(.206,.352) if key=='b' else U(.143,.251),pick([0,1]) if key=='b' else 2)
            elif key in 'jJ': jar(q,cx,y,h,r,U(.128,.25),pick([0,1,0]) if key=='j' else 0)
            elif key=='m': mug(q,cx,y,h,.052,.113,'porcelain')
            else: crockery(q,cx,y,h,r,pick([0,0,1]))
        # rear row of stores and family thermos
        for k in range(10):
            u=-2.235+k*.346+U(-.055,.044)
            if k%4:
                bottle(q,u,2.436,h,U(.033,.056),U(.227,.348),pick([0,1,2]))
            else:
                q.box(u,2.434,h+.13,.169,.111,.264,pick(['paper','wine','rice','bamboo','green']),.009,U(-.14,.14))
                q.box(u,2.435,h+.243,.18,.122,.031,'teak',.003)
    q.finish()

def scullery():
    rng.seed(SEED+818)
    q=Batch('Sink')
    paint('chalkTile',(.594,.627,.517),.24,.03,1)
    paint('creamTile',(.531,.464,.31),.257,.03,1)
    paint('tileGrey',(.433,.499,.464),.31,.02,1)
    for i in range(TILES_N):
        x=-2.366+.15*(i+.5)
        for j in range(4):
            q.box(x,2.512,1.11+j*.15,.147,.026,.147,pick(['chalkTile','chalkTile','chalkTile','creamTile','tileGrey']),.002,U(-.012,.012))
        for j in range(2):
            q.box(x,1.775,.809+j*.15,.147,.041,.147,pick(['celadon','chalkTile','creamTile','chalkTile']),.003)
    for x1,x2,y1,y2 in [(-2.42,-1.624,1.754,2.501),(-.799,.06,1.754,2.501),(-1.624,-.799,1.754,1.891),(-1.624,-.799,2.34,2.501)]:
        q.wall(x1,x2,y1,y2,1.01,1.059,'chalkTile',.008)
    q.wall(-1.623,-.799,1.891,2.346,.987,1.015,'tileGrey')
    q.rod((-1.31,2.135,1.014),(-1.31,2.135,1.018),.048,'tin',16)
    q.rod((-1.31,2.135,1.018),(-1.31,2.135,1.02),.029,'iron',16)
    for x in (-1.611,-.811):
        q.box(x,2.114,.994,.035,.466,.087,'tileGrey',.005)
    q.tube([(-1.228,2.429,1.031),(-1.228,2.429,1.321),(-1.228,2.405,1.368),(-1.228,2.355,1.389),(-1.228,2.25,1.389),(-1.228,2.188,1.353),(-1.228,2.176,1.294)],.019,'tin',12)
    q.turn(-1.228,2.43,1.046,[(0,.044),(.026,.041),(.055,.026),(.158,.028),(.19,.021)],'zinc')
    q.rod((-1.228,2.43,1.169),(-1.228,2.335,1.169),.022,'brass')
    q.rod((-1.294,2.335,1.169),(-1.162,2.335,1.169),.012,'tin')
    q.turn(-1.228,2.178,1.288,[(0,.019),(.024,.024)],'zinc')
    kettle(q,-.403,2.008,1.058,.151,'tin')
    mug(q,-.693,2.18,1.058,.064,.139,'china')
    mug(q,-.465,2.319,1.058,.062,.118,'barrel')
    crockery(q,-2.23,1.978,1.058,.113,1)
    crockery(q,-1.918,1.98,1.058,.137,0)
    for i in range(4):
        bottle(q,-2.287+.177*i,2.371,1.058,.055,U(.191,.312),1)
    # bundle of bamboo chopsticks
    q.turn(-.104,2.299,1.057,[(0,.068),(.168,.081)],'wine')
    for j in range(18):
        dx=U(-.043,.043); dy=U(-.035,.035)
        q.rod((-.104+dx,2.299+dy,1.217),(-.104+dx*1.72,2.299+dy*1.84,U(1.35,1.424)),.0045,pick(['teak','wood','bamboo']),5)
    q.finish()

# Cut paint with a high-frequency threshold riding on broad damp runs.
# World mapping keeps water stains lined up over mortar joints.
def layers(key,colour,scale,freq,threshold,contrast,depth,roughness,tint=1):
    m=M[key]; nt=m.node_tree; p=craft.principled(m)
    geo=nt.nodes.new('ShaderNodeNewGeometry')
    v=nt.nodes.new('ShaderNodeVectorMath'); v.operation='MULTIPLY'
    nt.links.new(geo.outputs['Position'],v.inputs[0])
    v.inputs[1].default_value=scale
    big=craft._noise(nt,1.,6,0,v.outputs[0],rough=.668)
    fine=craft._noise(nt,freq,4,3,geo.outputs['Position'],rough=.708)
    factor=craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',big.outputs[0],.744),craft._math(nt,'MULTIPLY',fine.outputs[0],.256))
    mask=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',factor,threshold),contrast,True)
    fg=craft._source(nt,p.inputs['Base Color'])
    nt.links.new(craft._mix_color(nt,craft._math(nt,'MULTIPLY',mask,tint),fg,colour),p.inputs['Base Color'])
    rg=craft._source(nt,p.inputs['Roughness'],'VALUE')
    nt.links.new(craft._math(nt,'ADD',rg,craft._math(nt,'MULTIPLY',mask,roughness),True),p.inputs['Roughness'])
    n=nt.nodes.new('ShaderNodeBump')
    n.invert=True; n.inputs['Strength'].default_value=.54
    n.inputs['Distance'].default_value=depth
    nt.links.new(mask,n.inputs['Height'])
    if p.inputs['Normal'].is_linked: nt.links.new(p.inputs['Normal'].links[0].from_socket,n.inputs['Normal'])
    nt.links.new(n.outputs[0],p.inputs['Normal'])

def patina():
    paint('vintage',(.239,.085,.026),.57,0,1)
    paint('mud',(.121,.095,.061),.85,0,1)
    paint('cinder',(.093,.089,.07),.827,0,1)
    paint('sand',(.288,.236,.167),.898,0,1)
    paint('salt',(.591,.53,.422),.96,0,1)
    paint('blister',(.36,.321,.226),.76,0,1)
    paint('bleach',(.307,.475,.376),.69,0,1)
    paint('umber',(.178,.106,.052),.74,0,1)
    for k in ('lime','slab','chalk','mint'):
        col=(.084,.078,.057) if k!='mint' else (.061,.106,.083)
        layers(k,col,(1.75,1.75,.98),16,.433,6.48,.006,-.209,.692)
        layers(k,(.052,.049,.028),(21.,19.,1.885),76,.539,13,.004,.16,.662)
        layers(k,(.633,.543,.417) if k!='mint' else (.446,.474,.299),(7,5,4),62,.581,42,.002,.105,.784)
    for k in ('malachite','green','iron','zinc','rust'):
        layers(k,(.217,.064,.019),(9,7,6),91,.545,20,.002,.291,.778)
        layers(k,(.054,.046,.032),(19,13,7),83,.542,28,.0013,.08,.681)
    for k in ('wood','lac','teak','beam'):
        layers(k,(.321,.161,.069),(1.73,28,53) if k=='beam' else (41,27,1.97),104,.431,5,.0013,.129,.591)
        layers(k,(.052,.028,.014),(4,76,139) if k=='beam' else (111,149,5),71,.512,9,.0016,-.128,.842)
    for k in ('paper','tape','lacquerRed','indigo','vermilion','pot','bamboo'):
        layers(k,(.417,.283,.131) if k!='indigo' else (.294,.291,.211),(16,12,16),83,.546,19,.00084,.19,.716)
    for k in ('rice','denim','cream','wine','sheer','hem'):
        layers(k,(.283,.213,.126) if k not in ('denim','wine') else (.133,.076,.042),(4,4,11),61,.48,4.6,.0009,.184,.464)

def patch(q,x,y,z,w,h,mat,second=None,n=21):
    # visible meniscus of old paint around a patch of exposed render
    p=[(x,y,z)]
    drift=U(-.26,.254)
    for i in range(n):
        a=tau*i/n
        r=U(.58,1.11)
        p.append((x+w*r*(cos(a)+drift*sin(a)),y+U(-.00018,.00018),z+h*r*sin(a)))
    faces=[(0,i+1,1+(i+1)%n) for i in range(n)]
    q.add(p,faces,mat)
    if second:
        q.add([(x+(u-x)*U(.713,.934),v-.00075,z+(t-z)*U(.661,.954)) for u,v,t in p],faces,second)
        for k in range(n//2):
            a=U(0,tau)
            xx=x+w*.682*cos(a); zz=z+h*.684*sin(a)
            r=U(.002,.009)
            q.add([(xx-r,y-.001,zz),(xx-r*.32,y-.001,zz-r*.721),(xx+r,y-.001,zz+r*.32),(xx+r*.5,y-.001,zz+r)],[(0,1,2,3)],pick([mat,second,'mud','chalk']))
def streak(q,x,y,z,h,w,c,n=9):
    vs=[]
    t=U(0,tau)
    for j in range(n+1):
        v=j/n; u=x+w*sin(v*4+t)*.49+U(-.29,.21)*w
        r=(.096+.92*(1-v))*w*U(.44,1.19)
        vs.extend([(u-r,y,z-v*h),(u+r,y,z-v*h)])
    q.add(vs,[(i,i+1,i+3,i+2) for i in range(0,n*2,2)],c)
def fracture(q,x,y,z,w,d,depth=0):
    pts=[]
    for k in range(12):
        x+=w*U(.019,.149)
        z-=d*U(-.012,.156)
        pts.append((x,y,z))
        if k in (4,8) and depth==0: fracture(q,x,y-.00019,z,-w*.437,d*.433,1)
    q.tube(pts,[.00266*(1-.88*j/12)/(1+depth) for j in range(12)],'cinder',4,False)

def erosion():
    rng.seed(WEAR_SEED)
    q=Batch('Salts')
    for j,x in enumerate([L+.285,R-.29]):
        for k in range(9):
            # flaking chalk around old notices
            u=x+pick([-1,1])*U(.098,.197)
            z=U(1.49,2.961)
            patch(q,u,-.1096,z,U(.018,.043),U(.044,.111),'blister',pick(['slab','sand','mud']),31)
            for i in range(7):
                patch(q,u+U(-.033,.032),-.1106,z+U(-.114,.084),U(.001,.007),U(.004,.014),pick(['sand','cinder','blister','salt']),n=9)
        for k in range(7):
            x1=x+U(-.189,.191)
            patch(q,x1,-.1154,U(.846,1.455),U(.024,.061),U(.041,.082),'bleach',pick(['lime','slab','mud']))
            streak(q,x1,-.1107,1.502,U(.027,.182),U(.003,.012),'mint')
        for k in range(14):
            x1=x+U(-.219,.21)
            z=U(.214,.794)
            patch(q,x1,-.1402,z,U(.017,.056),U(.019,.071),'salt' if k%2 else 'mud',pick(['sand','slab','mint']))
        for k in range(14):
            # plugs, scarred anchors, occasional bent shank
            u=x+U(-.207,.208); z=U(1.556,2.982)
            if j and 1.678<z<2.493 and u>1.997:
                u=1.951+U(-.072,.036)
            patch(q,u,-.1101,z,.014,.017,'lime','cinder',12)
            q.rod((u,-.115,z),(u,-.108,z),.0052,'rust',6)
            if k%3==1: q.tube([(u,-.115,z),(u,-.139,z-.003),(u+.011,-.155,z-.018)],.0026,'iron',5)
        fracture(q,x+.195,-.1094,2.891,-.088,.318)
        fracture(q,x-.201,-.1096,1.898,.118,.258)
        for i in range(62):
            u=x+U(-.243,.25)
            streak(q,u,-.1102,1.49+U(-.005,.008),U(.013,.052),U(.002,.01),pick(['mint','bleach','mint']))
    for j,(x,y,r,low,m) in enumerate(STACKS):
        for k in range(6):
            z=low+(T-low)*(k+.41)/6
            for i in range(5):
                xx=x+U(-r*.712,r*.712)
                yy=y-(r*r-(xx-x)**2)**.5-.0008
                streak(q,xx,yy,z+.084,U(.073,.288),U(.002,.011),pick(['rust','mud','umber','sand']))
    for z in (A,B):
        for k in range(41):
            x=U(-2.84,2.237)
            if z==B and -.07<x<1.37 or z==A and -1.3<x<.1: continue
            if min(abs(x-u) for u in (-2.431,-1.551,-.27,.362,1.872))<.108: continue
            patch(q,x,EDGE+.006,z-U(.017,.056),U(.009,.056),U(.004,.016),'sand',pick(['cinder','mud','slab']),16)
            if k%4==0:
                patch(q,x,EDGE+.008,z-.088,U(.012,.041),U(.004,.011),'slab','sand',14)
        for i in range(SECTIONS+1):
            x=L+.135+i*1.026
            for j in range(11):
                xx=x+U(-.047,.049)
                streak(q,xx,EDGE+.002,z-.008,U(.021,.156),U(.001,.012),'rust' if j%4 else 'umber',6)
            for j in range(6):
                streak(q,x+U(-.018,.018),-.741,z+U(.203,.386),U(.119,.233),U(.002,.007),'rust')
        for i in range(21):
            x=U(-2.781,2.11)
            if any(a-.081<x<b+.081 and h<.43 for a,b,h,_,_ in BAYS[int(z==B)]):continue
            patch(q,x,-.0013,z+U(.132,.387),.075,.104,'slab',pick(['sand','cinder','blister']))
        for x in (L+.133,R-.136):
            for j in range(8):
                patch(q,x+U(-.043,.031),-.1164,z+U(.28,2.341),U(.014,.041),U(.049,.119),'sand','slab')
        for x in ((-.783,.39,1.352) if z==A else (-1.73,-.784,.588,1.414)):
            for k in range(7):
                streak(q,x+U(-.02,.02),-.0019,z+U(2.206,2.34),U(.094,.431),U(.003,.019),pick(['mud','blister','slab']))
    q.finish()

# Eight folded planks, their bolted straps and six transom screens.
def doors():
    rng.seed(SEED+400)
    q=Batch('Joinery')
    for x,sign in [(-2.40,1),(1.81,-1)]:
        for j in range(LEAVES//2):
            a=sign*(1.37 if j%2==0 else -1.38)
            cx=x+sign*(j+.5)*.111
            def pos(u,v,k):
                return (cx+u*cos(a)-v*sin(a),.37+u*sin(a)+v*cos(a),k)
            def piece(u,v,z,w,d,h,m,e=.002):
                q.box(*pos(u,v,z),w,d,h,m,e,a)
            side=-1 if j%2==0 else 1
            for u in (-.248,.248):
                piece(u,side*.039,1.353,.061,.024,2.273,'lac')
            for z in [.259,.963,1.827,2.401]:
                piece(0,.037*side,z,.448,.025,.112,'wood')
            for z,h in [(.603,.589),(1.392,.741),(2.112,.467)]:
                for k in (-1,0,1):
                    piece(.142*k,.034*side,z,.138,.015,h,pick(['wood','wood','teak','lac']))
            # straps, patched rail, hinge pin
            for z in (.449,1.713,2.304):
                piece(.19,.052*side,z,.167,.011,.051,'iron',.001)
                q.rod(pos(.271,.035*side,z-.058),pos(.271,.035*side,z+.058),.016,'brass')
                for u in (.139,.211,.235):
                    q.rod(pos(u,side*.055,z),pos(u,side*.063,z),.006,'zinc',6)
            if j in (1,3):
                piece(-.042,side*.053,1.215,.419,.02,.056,'teak')
                for u in (-.201,-.103,.095):
                    q.rod(pos(u,side*.055,1.214),pos(u,side*.067,1.214),.006,'iron')
            if j==3:
                q.tube([pos(.147,side*v,k) for v,k in [(.048,1.064),(.094,1.079),(.098,1.223),(.047,1.231)]],.012,'brass')
                piece(.155,.044*side,1.146,.097,.012,.295,'iron')
    for i in range(TRANSOM_PANELS):
        x=-2.056+i*.681
        for h in (2.661,2.807):
            q.box(x,.032,h,.668,.054,.023,'malachite',.002)
        for j in range(4):
            u=x+(j-1.5)*.163
            ring(q,u,.019,2.733,.068,.009,'malachite',12,.95)
            q.box(u,.017,2.734,.018,.015,.156,'brass',.001)
            q.rod((u,.005,2.734),(u,-.004,2.734),.021,'green',8)
        for h in (2.531,2.632):
            q.box(x,-.003,h,.682,.023,.018,'wood',.002)
    for j in range(17):
        x=-2.262+j*.244; z=2.581+U(-.018,.018)
        q.rod((x,-.009,z),(x,.011,z),.009,'iron',7)
        q.rod((x,-.011,z),(x,-.008,z),.004,'rust',6)
    for x in (-2.245,-1.711,.523,1.04,1.544):
        q.box(x,-.014,2.583,.051,.021,.129,'iron',.003)
        for z in (2.538,2.628): q.rod((x,-.029,z),(x,-.014,z),.007,'tin',6)
    q.finish()
    # Knotted cotton strips screen the back entrance next to the sink.
    q=Batch('RearDoor')
    q.wall(.188,1.531,2.486,2.516,G,2.369,'dark')
    for x in (.17,1.56):
        q.box(x,2.437,1.315,.107,.164,2.276,'green',.006)
    q.box(.861,2.457,2.419,1.528,.161,.122,'beam',.005)
    q.rod((.227,1.824,2.473),(1.927,1.824,2.473),.021,'bamboo')
    for x in (.255,1.893):
        q.rod((x,1.824,2.47),(x,1.824,A-.17),.007,'rubber')
    for j in range(5):
        x=.243+j*.305
        curtain('DoorRag',x,1.827,2.453,.292,U(1.449,1.962),
            ['denim','rice','sheer','wine','cream'][j],['chalk','wine','hem','rice','wood'][j],3,.146,.121,j)
        for k in (.033,.146,.259):
            q.tube([(x+k,1.825+.033*cos(tau*l/9),2.457+.047*sin(tau*l/9)) for l in range(10)],.006,'teak',5,False)
    q.finish()

def kitchen_fixture():
    q=Batch('Pendant')
    x,y,z=-.96,1.03,2.58
    q.rod((x,y,z+.108),(x,y,A-.17),.009,'rubber')
    q.turn(x,y,A-.225,[(0,.032),(.051,.092),(.061,.089)],'porcelain')
    q.turn(x,y,z+.049,[(0,.049),(.104,.049),(.154,.026)],'rubber',14)
    lathe(q,x,y,z,[(.251,.012),(.256,.021),(.12,.09),(.093,.126),(.046,.132)],'green',32)
    lathe(q,x,y,z,[(.052,.118),(.091,.109),(.108,.083),(.248,.012)],'rice',32)
    paint('kitchenPearl',(1,.568,.27),.29,glow=1.58)
    q.turn(x,y,z+.011,[(0,.018),(.031,.051),(.068,.045),(.092,.025)],'kitchenPearl')
    q.finish()

def backfloor():
    q=Batch('RedFloor')
    paint('grey',(.183,.173,.133),.54,0,2)
    for j in range(6):
        for i in range(14):
            m=pick(['brick','brick','brick','grey']) if (i+j)%2 else 'slab'
            q.box(-2.611+i*.354,.208+j*.374,G-.009,.351,.369,.028,m,.004,U(-.006,.006))
    q.box(-.291,.044,G+.017,4.327,.072,.042,'iron',.004)
    for x in (-2.42,1.811):
        for j in range(4):
            q.box(x+.108*j*(1 if x<0 else -1),.047,G+.039,.068,.081,.009,'zinc',.002)
    q.box(-1.184,1.755,.451,2.289,.067,.497,'wood',.005)
    for j in range(4):
        x=-2.032+j*.565
        q.box(x,1.705,.459,.551,.052,.448,'green' if j!=2 else 'teak',.005)
        q.box(x,1.672,.463,.427,.028,.307,'wood',.006)
        q.box(x+.19*(-1)**j,1.651,.574,.058,.037,.029,'brass',.003)
        for h in (.281,.633):
            q.box(x-.24*(-1)**j,1.666,h,.041,.021,.045,'rust',.003)
    # Galvanised pail on the floor, ceramic pickling crock and a worn board.
    lathe(q,-2.588,1.33,G+.005,[(.126,0),(.18,.317),(.174,.321),(.12,.012),(.001,.012)],'zinc')
    q.tube([(-2.59+.18*cos(pi*k/14),1.33-.184*sin(pi*k/14),.483-.084*sin(pi*k/14)) for k in range(15)],.006,'iron')
    jar(q,-2.553,.906,G+.005,.174,.293,0)
    q.box(-1.866,.932,G+.018,.662,.373,.028,'wood',.006,.154)
    q.finish()

def sheer_threads():
    # Grazing angles see more threads. The ripple is carried by the actual folds.
    nt=M['sheer'].node_tree
    p=craft.principled(M['sheer'])
    geo=nt.nodes.new('ShaderNodeNewGeometry')
    d=nt.nodes.new('ShaderNodeVectorMath')
    d.operation='DOT_PRODUCT'
    nt.links.new(geo.outputs['Normal'],d.inputs[0])
    nt.links.new(geo.outputs['Incoming'],d.inputs[1])
    w=craft._math(nt,'MULTIPLY',d.outputs[1],d.outputs[1],True)
    nt.links.new(craft._math(nt,'SUBTRACT',.843,craft._math(nt,'MULTIPLY',w,.531)),p.inputs['Alpha'])
    p.inputs['Sheen Weight'].default_value=.215
    paint('thread',(.411,.385,.272),.835,0,1,alpha=.899)

def broadcasts(socket,focus):
    # Gentle residual colour from consecutive television cuts.
    for f,(c,u,z) in [
        (1,((.345,.491,.814),-.04,0)),
        (6,((.402,.566,.681),-.053,.016)),
        (10,((.317,.599,.913),.08,-.088)),
        (14,((.291,.519,.768),-.088,.105)),
        (20,((.431,.528,.752),-.112,.091)),
        (26,((.376,.634,.884),-.141,.113)),
        (30,((.337,.385,.482),-.064,-.096)),
        (38,((.441,.395,.407),-.125,-.026)),
        (45,((.358,.441,.528),-.017,-.064)),
        (48,((.249,.544,.826),.16,.161)),
        (55,((.386,.553,.761),.095,.108)),
        (61,((.328,.637,.907),.062,.196)),
        (72,((.315,.602,.861),.014,.118)),
        (77,((.451,.449,.499),-.147,-.156)),
        (85,((.332,.455,.622),.042,-.005)),
        (95,((.34,.444,.602),.08,-.096)),
        (101,((.291,.59,.846),.079,.164)),
        (111,((.376,.511,.684),.11,.096)),
        (120,((.366,.489,.733),-.016,.073))]:
        socket.default_value=(*c,1)
        socket.keyframe_insert('default_value',frame=f)
        focus.default_value=(-1.698+u,.736,A+.943+z)
        focus.keyframe_insert('default_value',frame=f)

def fittings(q,x,y,z,w,h,a,mat):
    # Window catch, two hinges, mismatched corner repairs and glazing putty.
    def p(u,v,k):
        return (x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a),z+k)
    def block(u,v,k,ww,dd,hh,m,e=.002):
        q.box(*p(u,v,k),ww,dd,hh,m,e,a)
    s=(-1 if a<0 else 1) if a else (-1 if x<-.215 else 1)
    transom=h<.35
    for d in [-1,1]:
        block(d*(w*.5-.048),-.019,h*.49,.011,.014,h-.068,'teak' if d==1 else mat)
    if transom:
        block(0,-.032,.033,.068,.028,.019,'brass')
        for d in (-1,1):
            block(d*w*.339,-.028,h-.022,.062,.022,.032,'iron')
        return
    for k in (.17,h-.179):
        u=s*(w*.5-.012)
        block(u,-.038,k,.078,.014,.067,'iron')
        q.rod(p(u+.018*s,-.041,k-.049),p(u+.018*s,-.041,k+.049),.012,'rust',8)
        for v in (-.021,.021):
            q.rod(p(u-s*.021,-.051,k+v),p(u-s*.021,-.041,k+v),.005,'tin',6)
    u=-s*(w*.5-.035)
    block(u,-.033,h*.437,.041,.014,.148,'iron')
    q.tube([p(u,v,h*.437+k) for v,k in [(-.039,.051),(-.068,.044),(-.074,.025),(-.073,-.038),(-.061,-.05),(-.038,-.055)]],.009,'brass',7)
    if int(abs(x)*100)%3:
        d=-s
        for k in (.036,h-.036):
            block(d*(w*.5-.057),-.031,k,.098,.008,.026,'teak')
            for off in (.027,.079):
                q.rod(p(d*(w*.5-off),-.041,k),p(d*(w*.5-off),-.034,k),.005,'iron',6)

def shades():
    q=Batch('Blinds')
    # Old reed screen above the narrow room. Lashings show through the gaps.
    for x,z,w,y,n,skew in [( .909,A+2.293,.832,-.171,22,.046),(-1.24,B+2.34,.872,-.135,53,-.061)]:
        q.rod((x-.5*w-.043,y,z),(x+.5*w+.043,y,z),.029,'bamboo',12)
        for s in (-1,1):
            u=x+s*w*.47
            q.box(u,y*.49,z,.042,abs(y)+.023,.051,'iron',.003)
        for k in range(n):
            h=z-k*.019-.017
            yaw=skew*(k/n)
            q.tube([(x-.5*w+U(-.015,.003),y,h-yaw*.5),(x,y-.008,h-.008),(x+.5*w+U(-.003,.012),y,h+yaw*.5)],.0085,pick(['bamboo','bamboo','teak','teak','teak','vintage']),6)
        h=z-n*.019-.022
        q.rod((x-w*.52,y,h-skew*.5),(x+w*.52,y,h+skew*.5),.029,'teak',12)
        for s in (-.384,-.144,.128,.391):
            u=x+s*w
            q.tube([(u,y+.025,z+.024),(u,y-.014,z+.025),(u,y-.028,z-.064),(u,y-.031,h+s*skew-.019),(u,y+.008,h+s*skew-.033),(u,y+.021,z)],.0045,'rubber',5)
            for k in range(0,n,4):
                q.box(u,y-.023,z-.015-.019*k+skew*(k/n)*s,.018,.023,.013,'wood',.001)
        u=x+.425*w
        q.tube([(u,y-.046,z),(u+.01,y-.043,h-.176),(u+.019,y-.047,h-.216),(u+.035,y-.044,h-.208),(u+.049,y-.04,z-.041)],.004,'biscuit',5)
        q.turn(u+.018,y-.043,h-.241,[(0,.013),(.022,.018),(.031,.013)],'wine',8)
    q.finish()

def bell():
    rng.seed(SEED+33)
    x,y,z=-1.392,-.602,B-.18
    q=Batch('BellHook')
    q.box(x,y,z-.016,.066,.066,.036,'rust',.002)
    ring(q,x,y,z-.042,.029,.006,'iron',12)
    q.finish()
    q=Batch('Chime')
    q.tube([(0,0,0),(-.006,.014,-.487),(0,0,-.927)],.0039,'wine',6)
    q.turn(0,0,-.966,[(0,.009),(.012,.022),(.029,.021),(.043,.009)],'vermilion',12)
    # Interleaved red cord around a brass bead
    for s in (-1,1):
        pts=[]
        for i in range(49):
            a=tau*i/48
            pts.append((.059*sin(2*a+s*.47),s*.006*cos(2*a),-.994+.064*sin(3*a)))
        q.tube(pts,.0056,'red',6,False)
    q.turn(0,0,-1.033,[(0,.008),(.023,.021),(.044,.021),(.058,.009)],'brass',12)
    q.rod((0,0,-1.035),(0,0,-1.094),.008,'red')
    lathe(q,0,0,-1.198,[(.065,0),(.064,.016),(.051,.031),(.043,.091),(.034,.105),(.011,.116),(.005,.117)],'brass',24)
    q.turn(0,0,-1.204,[(0,.064),(.008,.069),(.014,.063)],'malachite')
    q.turn(0,0,-1.235,[(0,.009),(.019,.019),(.027,.012),(.062,.007)],'teak',12)
    q.rod((0,0,-1.224),(0,0,-1.274),.005,'wine')
    q.turn(0,0,-1.308,[(0,.025),(.023,.021),(.031,.011),(.039,.006)],'vermilion',12)
    for i in range(29):
        a=tau*i/29
        r=U(.011,.041)
        q.tube([(.018*cos(a),.017*sin(a),-1.297),(.018*cos(a),.018*sin(a),-1.338),(r*cos(a),r*sin(a),-U(1.403,1.473))],.0027,pick(['wine','lacquerRed','red','red','vermilion']),4,False)
    q.v=[(a,b,c-.114 if c<-.82 else c) for a,b,c in q.v]
    ob=q.finish()
    ob.location=(x,y,z-.061)
    for f,w in WIND:
        ob.rotation_euler=(.033*cos(f*.115)-.038*w,-.146*w+.043+.041*sin(f*.154),.7*sin(f*.063))
        ob.keyframe_insert('rotation_euler',frame=f+3)
    ob.animation_data.action.name='HOUSE_BrassBell'

def bedside():
    # Foreground shelf in the amber opening and the edge of a hanging calendar.
    q=Batch('Trinkets')
    q.box(.941,.463,A+.981,.698,.256,.037,'wood',.004)
    for x in (.646,1.214):
        q.box(x,.462,A+.561,.045,.061,.816,'wood',.003)
    for i in range(7):
        x=.633+.045*i
        h=U(.179,.292)
        q.box(x,.459,A+1+h*.5,.044,.157,h,pick(['indigo','lac','green','wine','rice']),.002,U(-.044,.047))
        for u in (.032,.044):
            q.box(x,.378,A+1+h-u,.043,.007,.006,'brass')
    # Small ceramic jug and climbing slips in the catchlight
    x=1.139; y=.541
    q.turn(x,y,A+1,[(0,.046),(.062,.074),(.114,.071),(.159,.023),(.181,.025),(.19,.037)],'celadon')
    for i in range(5):
        a=U(0,tau)
        p=V((x,y,A+1.154))
        tip=p+V((.142*cos(a),.132*sin(a),U(.173,.461)))
        q.rod(p,tip,.003,'moss',4)
        for j in range(3):
            d=(-1)**(i+j)
            u=p.lerp(tip,.4+.198*j)
            q.add([u,u+V((d*.052,.011,.044)),u+V((d*.113,.024,.065)),u+V((d*.059,.026,.006)),u+V((d*.052,-.022,.028))],[(0,1,4),(1,2,4),(2,3,4),(3,0,4)],pick(GREENS),True)
    first=len(q.v)
    # high souvenir calendar in narrow room
    q.box(-1.993,.724,A+1.636,.373,.014,.532,'paper',.005)
    q.box(-1.993,.699,A+1.706,.307,.043,.254,'wine',.004)
    q.box(-1.993,.719,A+1.916,.413,.036,.029,'wood',.002)
    q.tube([(-2.168,.715,A+1.916),(-2.018,.733,A+2.12),(-1.816,.715,A+1.916)],.004,'coal',5)
    for i in range(7):
        for j in range(4):
            q.box(-2.128+.046*i,.715,A+1.415+.034*j,.021,.015,.017,'red' if i==6 else 'dark')
    for i in range(first,len(q.v)):
        u,v,k=q.v[i]
        q.v[i]=(u+1.696,v,k+.071)
    q.finish()

# A family washstand. Keep the middle of the gauze clear.
def fruitbasket(q,x,y,z,r,h):
    m=pick(['teak','bamboo'])
    for i in range(27):
        a=tau*i/27
        q.rod((x+.73*r*cos(a),y+.73*r*sin(a),z),(x+r*cos(a),y+r*sin(a),z+h),.005,'wood',4)
    for i in range(17):
        u=i/16
        points=[]
        for j in range(55):
            a=tau*j/54
            rad=r*(.733+.261*u)+.004*cos(a*13.5+i*pi)
            points.append((x+rad*cos(a),y+rad*sin(a),z+u*h))
        q.tube(points,.0065 if i not in (0,16) else .012,'teak' if i%3==0 else m,4,False)
    q.turn(x,y,z,[(.002,r*.724),(.01,r*.74)],'wood',16)

def washbasin(q,x,y,z,r,body,rim):
    profile=[(0,.004),(.602,.004),(.681,.051),(.942,.399),(1.,.406),(1.,.465),(.932,.477),(.661,.121),(.61,.085),(0,.085)]
    lathe(q,x,y,z,[(a*r,b*r) for a,b in profile],body,24)
    q.tube([(x+r*cos(tau*j/28),y+r*sin(tau*j/28),z+.435*r) for j in range(29)],.013,rim,8,False)
    lathe(q,x,y,z,[(r*.841,r*.23),(r*.886,r*.293)],rim,24)
    for j in range(13):
        a=tau*j/13
        q.rod((x+r*.754*cos(a),y+r*.754*sin(a),z+r*.177),(x+r*.797*cos(a),y+r*.797*sin(a),z+r*.177),.011,'red',7)

def scrubboard(q,x,y,z,a):
    for s in (-1,1):
        q.box(x+s*.15*cos(a),y+s*.15*sin(a),z+.294,.031,.056,.594,'teak',.004,a)
    for j in range(21):
        k=z+.038+.023*j
        q.box(x,y,k,.295,.022,.022,'wood',.002,a)
        q.box(x+.016*sin(a),y-.016*cos(a),k,.27,.013,.013,'bamboo',.002,a)
    for t in [.036,.512,.572]:
        q.box(x,y,z+t,.289,.05,.041,'teak',.003,a)

def chair(q,x,y,z):
    a=.125
    def p(u,v,h):return (x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a),z+h)
    for d in (-1,1):
        for s in (-1,1):
            q.rod(p(.168*d,.164*s,0),p(.129*d,.127*s,.319),.021,'teak',8)
        q.rod(p(.153*d,-.151,.135),p(.153*d,.151,.135),.018,'wood')
        q.rod(p(-.152,d*.142,.166),p(.152,d*.142,.166),.015,'teak')
    for k in range(5):
        q.box(*p(0,(k-2)*.079,.314),.412,.075,.036,pick(['wood','teak','green']),.004,a)
    for d in (-1,1): q.box(*p(.146*d,0,.272),.041,.359,.051,'wood',.005,a)

def washing():
    rng.seed(SEED+847)
    q=Batch('Washday')
    chair(q,-2.079,-.391,A+.005)
    washbasin(q,-2.095,-.386,A+.336,.206,'rice','barrel')
    mug(q,-1.984,-.314,A+.351,.045,.098,'celadon')
    fruitbasket(q,-.924,-.394,A+.009,.211,.191)
    for i in range(6):
        x=-.936+U(-.111,.124); y=-.414+U(-.087,.075)
        q.turn(x,y,A+.087,[(0,.032),(.095,.046),(.156,.039),(.194,.021)],pick(['leaf','yellow','pot','moss']),8)
    scrubboard(q,-.937,-.139,A+.012,.123)
    jar(q,-1.431,-.391,A+.006,.129,.261,0)
    q.box(.351,-.284,B+.025,.502,.45,.046,'wood',.003)
    for x in (.123,.579):
        q.box(x,-.281,B+.15,.026,.43,.287,'teak',.004)
    for k in range(3): q.box(.353,-.489,B+.068+k*.091,.511,.035,.076,'wood',.002)
    washbasin(q,.349,-.317,B+.276,.211,'barrel','porcelain')
    washbasin(q,.365,-.305,B+.334,.156,'rice','red')
    fruitbasket(q,-2.346,-.406,B+.008,.231,.211)
    # Watering tin, flared spout and bail
    x=.794; y=-.362; z=A+.008
    q.turn(x,y,z,[(0,.159),(.021,.167),(.233,.164),(.246,.148)],'zinc')
    q.turn(x,y,z+.227,[(0,.174),(.011,.178)],'tin')
    q.tube([(x+.126,y,z+.071),(x+.218,y,z+.109),(x+.433,y,z+.352),(x+.477,y,z+.356)],[.041,.031,.019,.049],'zinc',10)
    q.tube([(x+.153*cos(j*pi/14),y,z+.226+.194*sin(j*pi/14)) for j in range(15)],.011,'iron')
    q.finish()

def hangers():
    q=Batch('Hangers')
    x=1.853
    q.rod((1.402,-.395,A+2.174),(2.23,-.395,A+2.174),.021,'bamboo')
    for u in (1.442,2.203):
        q.tube([(u,-.394,A+2.181),(u,-.408,A+2.246),(u,-.398,B-.158)],.006,'rubber',5)
    for i,(x,a) in enumerate([(1.689,.701),(1.808,.944),(1.876,.912),(2.112,.589)]):
        y=-.395; z=A+2.178
        c=pick(['tin','zinc','wine','green'])
        q.tube([(x,y+.033,z-.025),(x,y+.032,z+.02),(x,y+.014,z+.039),(x,y-.017,z+.036),(x,y-.034,z+.009),(x,y-.026,z-.034),(x,y,z-.067),(x,y,z-.105)],.005,c,6)
        q.tube([(x+u*cos(a),y+u*sin(a),z-k) for u,k in
            [(0,.098),(-.043,.129),(-.147,.15),(-.186,.174),(-.196,.204),(-.174,.216),(.173,.217),(.194,.201),(.186,.17),(.141,.154),(.043,.126),(0,.098)]],.0075 if i==0 else .0058,c,6)
    # Little twisted iron binding wires and zip repairs on the rails
    for x,z in [(-2.741,A),(-1.967,A),(-.824,A),(.221,A),(.863,B),(-1.837,B)]:
        for h in (.772,.932):
            r=.055 if h>.8 else .033
            q.tube([(x+(i-22)*.00167,-.715+r*cos(tau*i/11),z+h+r*sin(tau*i/11)) for i in range(44)],.004,'rust' if h>.8 else 'tin',5)
        q.tube([(x+.032,-.664,z+.918),(x+.044,-.758,z+.871),(x+.076,-.774,z+.729),(x+.093,-.751,z+.702)],.005,'iron',5)
    q.finish()

def nibbling():
    # Uneven concrete lip with a recessed backing, arced chips and an exposed rusty core
    rng.seed(SEED+903)
    q=Batch('Spalls')
    for z in (A,B):
        missing=[(u,U(.037,.109)) for u in (-2.431,-1.551,-.27,.362,1.872)]
        last=L+.014
        for x,w in missing+[(R-.014,0)]:
            q.wall(last,x-w,EDGE+.007,EDGE+.031,z-.073,z+.006,'chalk',.004)
            if w==0: break
            last=x+w
            q.wall(x-w,x+w,EDGE+.023,EDGE+.049,z-.073,z+.006,'slab',.002)
            q.rod((x-w,EDGE+.02,z-.048),(x+w,EDGE+.021,z-.052),.005,'rust',6)
            vs=[]; fs=[]
            for i in range(15):
                f=i/14
                u=x+w*(2*f-1)
                height=z-.068+sin(pi*f)*U(.021,.065)
                vs.extend([(u,EDGE+.007,z+.004),(u,EDGE+.007,height),
                           (u,EDGE+.025,height-U(.003,.018)),(u,EDGE+.028,z+.004)])
                if i:
                    k=4*i
                    fs.extend([(k-4,k-3,k+1,k),(k-3,k-2,k+2,k+1),(k-4,k,k+3,k-1)])
            q.add(vs,fs,'chalk')
            for k in range(12):
                p=x+U(-.8,.8)*w
                q.box(p,EDGE+.019,z+U(-.071,-.021),U(.004,.018),.011,U(.004,.013),pick(['mud','sand','slab','blister']),0,U(-.3,.3))
    q.finish()

def kitchen_clock():
    # A small pendulum wall clock reads quarter to seven. Built face-on then
    # rotated once into the left-hand return.
    q=Batch('Clock')
    x,y,z=-2.778,1.602,2.241
    q.box(0,-.032,0,.434,.089,.519,'lac',.012)
    q.box(0,-.044,-.366,.298,.078,.279,'wood',.008)
    q.box(0,-.093,-.374,.186,.025,.223,'dark',.006)
    q.box(0,-.067,-.503,.342,.106,.043,'teak',.004)
    for h in (-.227,.221):
        q.box(0,-.054,h,.463,.135,.049,'wood',.009)
    q.rod((0,-.109,0),(0,-.071,0),.195,'brass',36)
    q.rod((0,-.114,0),(0,-.109,0),.184,'rice',40)
    for i in range(60):
        a=tau*i/60
        pt=lambda r:(r*cos(a),-.117,r*sin(a))
        q.rod(pt(.174),pt(.148 if i%5==0 else .167),.006 if i%5==0 else .002,'rubber',5)
    q.tube([(-.009,-.119,.01),(-.135,-.119,.004)],.007,'seal')
    q.tube([(.012,-.124,.016),(-.041,-.124,-.094)],.011,'seal')
    q.rod((0,-.128,0),(0,-.115,0),.012,'red')
    q.rod((0,-.13,0),(0,-.129,0),.18,'pane',32)
    q.rod((0,-.118,-.248),(0,-.118,-.402),.006,'brass')
    q.rod((0,-.129,-.404),(0,-.113,-.404),.049,'brass',18)
    q.v=[(x-v,y+u,z+k) for u,v,k in q.v]
    q.finish()

def kitchen_tools():
    q=Batch('OnTheWall')
    y=-.161
    q.box(0,-.031,.068,1.689,.069,.128,'wood',.006)
    q.rod((-.884,y,.065),(.89,y,.065),.014,'tin')
    for x in (-.827,0,.821):
        q.rod((x,-.054,.071),(x,y-.021,.071),.017,'iron')
    for j,x in enumerate([-.652,-.409,-.208,.028,.294,.629]):
        q.tube([(x,y+.033,.028),(x,y+.027,.084),(x,y,.095),(x,y-.027,.078),
                (x,y-.026,.034),(x,y+.018,.006),(x,y+.036,.009),(x,y+.04,.033)],.006,'iron',6)
        if j<4:
            h=U(.212,.305)
            q.rod((x,y,.017),(x,y,-h),.009,'tin')
            q.rod((x,y,-.013),(x,y,-h*.54),.021,pick(['wood','teak','red','rubber']))
            if j%2==0:
                q.box(x,y,-h-.068,.082,.029,.144,'tin',.009)
                q.box(x,y,-h-.13,.113,.011,.04,'tin',.005)
            else:
                q.tube([(x,y,-h+.024),(x,y,-h-.054),(x,y,-h-.107),(x,y,-h-.121)],[.012,.053,.039,.022],'wood')
        elif j==4:
            # a bamboo and wire skimmer
            q.rod((x,y,.009),(x,y,-.258),.017,'bamboo')
            ring(q,x,y,-.366,.124,.008,'tin',28)
            for i in range(1,10):
                ring(q,x,y-.004,-.366,i*.012,.0024,'zinc',18)
            for i in range(8):
                a=pi*i/8
                q.rod((x+.123*cos(a),y-.006,-.366+.123*sin(a)),(x-.123*cos(a),y-.006,-.366-.123*sin(a)),.002,'tin',4)
        else:
            # convex rear of the wok
            q.rod((x,y,.009),(x,y,-.215),.019,'iron')
            q.rod((x,y,.011),(x,y,-.117),.029,'teak')
            q.tube([(x,y,-.391),(x,y-.035,-.391),(x,y-.074,-.391),(x,y-.081,-.391)],[.189,.167,.085,.06],'iron',26)
            ring(q,x,y,-.391,.187,.0063,'tin',26)
    q.v=[(-2.784-v,1.566+u,1.693+k) for u,v,k in q.v]
    q.finish()

def peppers():
    rng.seed(SEED+980)
    q=Batch('DryingChillies')
    paint('capsicum',(.316,.022,.009),.394,0,1)
    paint('clove',(.658,.521,.347),.631,0,1)
    for i,(x,y,z,n) in enumerate([(-1.616,.261,2.536,23),(-1.438,.225,2.533,9),(.954,.239,2.537,17)]):
        q.rod((x,.128,z),(x,y+.012,z),.009,'rust')
        end=.45 if i==0 else .37
        for d in (-1,1):
            q.tube([(x+.012*d,y,z),(x+.006*d,y,z-.132),(x+.012*d,y+.011,z-.27),(x,y,z-end)],.0045,'bamboo',4)
        for j in range(n):
            a=2.398*j+i
            d=V((cos(a),sin(a),0))
            droop=V((0,0,-1))
            basep=V((x,y,z-.14-(end-.144)*(j/n)))
            root=basep+d*U(.033,.073)
            q.rod(basep,root,.004,'moss' if j%2 else 'wood',4)
            if i!=1:
                r=U(.009,.018)
                h=U(.076,.152)
                q.tube([root,root+d*.008+droop*.014,root+d*.031+droop*h*.59,root+d*.034+droop*h*.89,root+d*.022+droop*h],[r*.46,r,r*.743,r*.454,.002],pick(['capsicum','capsicum','wine','red','vermilion']),7)
            else:
                q.tube([basep,root+droop*.012,root+droop*.037],[.009,.006,.008],'teak',6)
                for j2 in range(7):
                    b=tau*j2/7
                    c=root+V((.021*cos(b),.021*sin(b),-.034))
                    q.tube([c+droop*.034,c+droop*.023,c,c-droop*.021,c-droop*.041],[.006,.016,.015,.01,.003],'clove',6)
    q.finish()

def rinsing():
    rng.seed(SEED+539)
    q=Batch('Draining')
    # rack of wet plates
    x=-.26; y=2.328; z=1.06
    for d in (-1,1):
        q.rod((x-.084,y+.073*d,z),(x+.054,y+.073*d,z),.0063,'tin')
        for j in range(6):
            u=x-.075+.026*j
            q.tube([(u,y+.073*d,z),(u+.019,y+.076*d,z+.068),(u+.022,y+.063*d,z+.077)],.004,'zinc')
    for j in range(5):
        u=x-.064+.026*j
        c=pick(['celadon','china','creamTile','chalkTile'])
        h=z+.091+U(-.004,.004)
        q.tube([(u-.01,y,h),(u+.009,y,h+.004),(u+.014,y,h+.005)],[.048,.101,.099],c,18)
    # washcloth hung from sink lip
    q.rod((-1.31,1.734,.96),(-.802,1.734,.96),.018,'zinc')
    for x in (-1.278,-.846):
        q.rod((x,1.727,.962),(x,1.8,.962),.022,'iron')
    draped(Batch('WetCloth'),-1.071,1.733,.961,.279,.403,'celadon','wine',2)
    # brass plumbing, floor drain and catch-bowl
    q.tube([(-2.636,2.312,G),(-2.633,2.312,.93),(-2.594,2.312,1.066),(-2.366,2.311,1.116)],.018,'zinc')
    for h in (.344,.914):
        q.turn(-2.636,2.312,h,[(0,.028),(.028,.028)],'rust',10)
    washbasin(q,.539,2.022,G+.005,.22,'celadon','wine')
    q.box(-.319,1.231,G+.006,.217,.178,.004,'iron')
    for j in range(9): q.box(-.411+j*.023,1.233,G+.008,.009,.169,.006,'zinc')
    q.finish()

# Rain stopped minutes ago. A mask for the water film plus sparse beads on the
# underside of pipes, on projecting lips and by the rusty brackets.

def damp():
    rng.seed(SEED+990)
    for key in ('malachite','green','iron','rust','zinc','slab','chalk','celadon','leaf','moss','pine','pea','wax'):
        m=M[key]
        nt=m.node_tree
        p=craft.principled(m)
        stony=key in ('slab','chalk')
        geo=nt.nodes.new('ShaderNodeNewGeometry')
        np=craft._noise(nt,4.93,4.2,1,geo.outputs['Position'])
        sep=nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(geo.outputs['Normal'],sep.inputs[0])
        up=craft._math(nt,'MAXIMUM',sep.outputs[2],0)
        wet=craft._math(nt,'ADD',np.outputs[0],craft._math(nt,'MULTIPLY',up,.294))
        film=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',wet,.451 if stony else .372),3.19,True)
        rg=craft._source(nt,p.inputs['Roughness'],'VALUE')
        nt.links.new(craft._math(nt,'MULTIPLY',rg,craft._math(nt,'SUBTRACT',1,craft._math(nt,'MULTIPLY',film,.64))),p.inputs['Roughness'])
        nt.links.new(craft._math(nt,'MULTIPLY',film,.413 if stony else .71),p.inputs['Coat Weight'])
        p.inputs['Coat Roughness'].default_value=.174 if stony else .092
        p.inputs['Coat IOR'].default_value=1.335
    q=Batch('Remnants')
    m=paint('dew',(.195,.224,.211),.047,.08)
    p=craft.principled(m)
    p.inputs['IOR'].default_value=1.334
    p.inputs['Transmission Weight'].default_value=.73
    def bead(x,y,z,r):
        h=U(1.13,2.27)*r
        q.turn(x,y,z,[(-h,.487*r),(-h*.688,r),(-h*.293,r*.919),(.001,r*.663)],'dew',7)
    for z in (A,B):
        for i in range(BEADS_PER_RAIL):
            bead(U(L+.16,R-.15),-.746,z+.881,U(.002,.0054))
        for i in range(61):
            bead(U(L+.161,R-.16),-.845,z-.18,U(.002,.0063))
        for i in range(26):
            x=U(L+.185,R-.184)
            bead(x,-.727,z+.087,U(.002,.004))
        for i in range(30):
            x=U(L+.186,R-.189)
            bead(x,-.841,z-.179,U(.0015,.0039))
    for x,y,r,h,m in STACKS[:2]:
        for k in range(6):
            z=h+(T-h)*(k+.41)/6
            for j in range(11):
                a=U(pi,tau)
                bead(x+cos(a)*r,y+sin(a)*r,z+U(-.119,.088),U(.001,.004))
    q.finish()

def accessories():
    rng.seed(SEED+701)
    q=Batch('Junctions')
    for x,z,y in [(1.922,1.243,-.115),(-2.541,.462,-.139)]:
        q.box(x,y-.02,z,.109,.051,.161,'wood',.003)
        q.box(x,y-.049,z,.092,.036,.139,'biscuit',.006)
        for t in (.035,-.027):
            q.rod((x,y-.063,z+t),(x,y-.078,z+t),.028,'rubber',14)
            q.rod((x,y-.078,z+t),(x,y-.089,z+t),.023,'porcelain',14)
            q.box(x,y-.094,z+t,.015,.016,.039,'biscuit',.003,.25)
        for d in (-1,1):
            q.rod((x+.031*d,y-.073,z-.05*d),(x+.031*d,y-.064,z-.05*d),.005,'iron',6)
    # Old counters tied off with lead seals, glass fuse cassettes and looped wire.
    for x,z in [(2.143,1.515),(-2.691,1.154)]:
        q.tube([(x-.054,-.234,z-.095),(x-.017,-.241,z-.146),(x+.051,-.229,z-.098)],.0025,'tin',5)
        q.rod((x-.018,-.241,z-.145),(x-.018,-.222,z-.145),.011,'zinc',10)
        q.box(x,-.225,z-.092,.056,.027,.033,'coal',.003)
        for u in (-.015,0,.015):
            q.rod((x+u,-.24,z-.099),(x+u,-.24,z-.086),.002,'tin',5)
    # Extra slack from a disconnected branch, beside the panel
    for x,z in [(-2.498,1.458),(1.905,2.173)]:
        for k in range(3):
            ring(q,x,-.167-.009*k,z,.048+.004*k,.0043,'rubber',18,1.601)
        q.tube([(x-.038,-.177,z+.047),(x-.016,-.157,z+.095),(x,-.16,z+.177),(x+.029,-.124,z+.241)],.004,'rubber',6)
        q.box(x,-.183,z+.087,.033,.041,.026,'rust',.002)
    for u,v,h in [(2.016,-.172,1.47),(-2.493,-.16,1.636),(-2.816,-.154,2.538)]:
        q.tube([(u-.015,v,h),(u+.014,v,h+.016),(u-.014,v,h+.033),(u+.013,v,h+.049)],.003,'tape',6)
    q.finish()


def watcher():
    # A young shorthair on the iron rail. Local +X runs from the rump to
    # the nose. The ears turn first as the sound of the motorbike arrives.
    rng.seed(SEED+671)
    paint('sable',(.038,.025,.023),.81)
    paint('smoke',(.051,.036,.031),.74)
    paint('bib',(.455,.381,.264),.82)
    paint('ear',(.187,.065,.053),.76)
    paint('iris',(.53,.427,.103),.17)
    for m in ('sable','smoke','bib'):
        p=craft.principled(M[m])
        p.inputs['Sheen Weight'].default_value=.22
        p.inputs['Sheen Roughness'].default_value=.53
    basept=V((-1.662,-.717,A+.946))
    def rings(q,levels,mat,side=0,n=22):
        # z, centre X, X radius, Y radius. Small changes to the
        # backwards slope keep the shoulder and scruff distinct.
        v=[]; fs=[]
        for j,(z,x,r,s) in enumerate(levels):
            for i in range(n):
                a=tau*i/n
                v.append((x+r*cos(a),side+s*sin(a),z))
                k=(j-1)*n+i
                l=(j-1)*n+(i+1)%n
                if j: fs.append((k,l,l+n,k+n))
        q.add(v,fs,mat,True)
    def oval(q,x,y,z,r,s,h,m,n=12):
        rings(q,[(z+h*sin(b),x,r*cos(b),s*cos(b)) for b in [-1.569,-.998,-.48,0,.48,.998,1.569]],m,y,n)
    q=Batch('Lookout')
    rings(q,[(-.003,-.037,.045,.032),(.013,-.039,.07,.051),(.042,-.04,.083,.064),
        (.077,-.036,.085,.062),(.119,-.027,.078,.06),(.15,-.008,.074,.056),
        (.195,.013,.073,.057),(.232,.031,.078,.063),(.269,.047,.066,.057),
        (.291,.061,.05,.049),(.327,.074,.041,.039),(.34,.079,.027,.024)],'sable')
    for d in (-1,1):
        oval(q,-.024,d*.042,.076,.068,.035,.074,'smoke',18)
        oval(q,.019,d*.025,.017,.056,.021,.018,'sable')
        x=.088+.009*d
        rings(q,[(.008,x,.014,.011),(.043,x,.017,.014),(.111,x-.006,.016,.015),
               (.143,x-.016,.021,.015),(.216,x-.029,.033,.026),(.248,x-.039,.019,.02)],'sable',d*.02,14)
        oval(q,x+.01,.018*d,.012,.026,.016,.014,'bib')
    rings(q,[(.154,.066,.005,.005),(.189,.083,.008,.02),(.221,.094,.016,.022),
             (.248,.098,.019,.031),(.288,.091,.022,.024),(.301,.082,.01,.013)],'bib')
    body=q.finish(); body.location=basept
    for f,v in [(1,.998),(26,1.008),(51,.999),(76,1.012),(100,1.),(120,1.009)]:
        body.scale.z=v;body.keyframe_insert('scale',index=2,frame=f)
    body.animation_data.action.name='HOUSE_Breath'
    q=Batch('Whiskers')
    rings(q,[(-.05,.007,.019,.026),(-.036,.01,.04,.047),(-.019,.007,.055,.059),
             (.002,.002,.056,.058),(.021,-.001,.053,.054),(.039,-.003,.045,.046),
             (.051,-.006,.031,.036),(.057,-.006,.012,.016),(.058,-.006,.001,.001)],'sable')
    oval(q,.048,0,-.025,.021,.029,.019,'bib')
    for d in (-1,1):
        oval(q,.057,d*.012,-.018,.016,.016,.012,'bib')
        oval(q,.048,d*.027,.006,.009,.011,.009,'iris')
        oval(q,.055,d*.031,.006,.004,.005,.008,'seal')
        for i in range(4):
            q.tube([(.061,.019*d,-.021),(.072,.05*d,-.027+i*.004),
                    (.068+U(-.015,.023),d*U(.078,.108),-.044+i*.011)],[.0014,.00091,.00029],'rice',4,False)
    oval(q,.07,0,-.01,.006,.01,.005,'smoke')
    head=q.finish(); head.parent=body;head.scale=(1.096,1.104,1.077);head.location=(.08,0,.322)
    for f,yaw,pitch,roll in [(1,-.42,.14,.02),(14,-.37,.12,.01),(22,-.33,.1,0),
        (31,-1.11,.295,-.065),(36,-1.19,.35,-.074),(48,-1.27,.324,-.04),
        (58,-1.53,.23,.021),(68,-1.68,.167,.064),(74,-1.69,.196,.047),
        (84,-.86,.011,-.076),(89,-.72,-.086,-.101),(108,-.65,-.07,-.109),(120,-.501,.028,-.011)]:
        head.rotation_euler=(roll,pitch,yaw);head.keyframe_insert('rotation_euler',frame=f)
    head.animation_data.action.name='HOUSE_WatchingTheStreet'
    for d in (-1,1):
        q=Batch('Twitch')
        rings(q,[(-.011,0,.021,.021),(.007,-.004,.018,.022),(.024,-.009,.012,.017),
                 (.052,-.012,.004,.004),(.055,-.012,.001,.001)],'sable',0,12)
        q.add([(.015,-.017,.004),(.016,.017,.004),(-.008,0,.051),(.009,0,.023)],[(0,1,3),(1,2,3),(2,0,3)],'ear',True)
        ear=q.finish();ear.parent=head;ear.location=(-.014,.036*d,.034)
        for f,a in [(1,.03),(17,.01),(21,.49),(26,.04),(60,.09),(70,.04),(75,.56),(79,.051),(115,.02)]:
            ear.rotation_euler=(-d*(.259+a),.12,d*(.39+2*a))
            ear.keyframe_insert('rotation_euler',frame=f+d*2)
        ear.animation_data.action.name='HOUSE_Listen'
    # Curved tail spills over the front. Integrate angles for a constant
    # length, with most of the travelling bend in the final third.
    def tail(f):
        q=Batch('Tail')
        pts=[(-.099,-.021,.056),(-.131,-.041,.049),(-.143,-.064,.034),(-.151,-.08,.001)]
        radii=[.018,.018,.018,.0175]
        for i in range(28):
            t=(i+1)/28
            a=-.102+.78*t*sin(.102*f-3*t)+1.22*t**3*sin(.146*f-2*t)
            x,y,z=pts[-1]
            pts.append((x+.013*sin(a),-.08-.011*t+.01*sin(3*t+f*.101)*t,z-.013*cos(a)))
            radii.append(.0175-.004*t-.012*t**26)
        q.tube(pts,radii,'sable',12)
        return q
    q=tail(1)
    ob=q.finish();ob.parent=body
    breathe(ob,lambda w,f:tail(f).v,[(i,1) for i in range(1,123,6)],0)



def puncture(q,x,z,side,mat):
    # A shell is missing including the outer corner. Close both jagged
    # exposed cross sections where there would be rough aggregate.
    old=len(q.v)
    orchid(q,x,-.709,z,.19,.092,mat)
    del q.f[-144:];del q.ids[-144:];del q.s[-144:]
    start=(side*6+2)%24
    end=(start+6)%24
    for k in range(6):
        def at(k,i): return old+24*(k%6)+i%24
        for i in range(24):
            if (i-start)%24<6: continue
            q.f.append((at(k,i),at(k,i+1),at(k+1,i+1),at(k+1,i)))
            q.ids.append(q.mats[mat]); q.s.append(False)
        for i in (start,end):
            a,b,c=q.v[at(k,i)]
            q.v[at(k,i)]=(a+.01*cos(k*13+i),b,c+.012*sin(k*7+i))
    for i in (start,end):
        q.f.append(tuple(at(k,i) for k in range(6)))
        q.ids.append(q.mats.setdefault('slab',len(q.mats)));q.s.append(False)

def screen(q,x,z,k,i,j,mat):
    tag=(k,i,j)
    if tag in ((0,2,1),(3,1,0),(3,2,0),(4,4,2)):
        puncture(q,x,z,(k+2*i-j)%4,mat)
    elif tag in ((0,4,0),(4,1,1)):
        q.box(x,-.695,z,.191,.088,.191,'slab',.006)
        for t,c in enumerate(('pot','rust','brick')):
            q.box(x+.002*sin(t),-.712,z+.061*(t-1),.183,.085,.055,c,.005,.042*sin(i+t))
    elif tag==(3,3,2):
        q.box(x,-.733,z,.185,.029,.19,'wood',.003)
        q.box(x,-.762,z,.207,.022,.06,'teak',.003,.054)
        for d in (-1,1):
            q.rod((x+d*.074,-.781,z),(x+d*.074,-.764,z),.007,'iron',6)
    else: orchid(q,x,-.709,z,.19,.092,mat)

def dent(q,z):
    # A bent kick rail, centre displaced four centimetres outwards.
    for i,(x,y,h) in enumerate(q.v):
        if -.813<x<.213 and -.79<y<-.67 and z+.09<h<z+.748:
            f=sin(pi*(x+.813)/1.026)**1.8
            g=max(0,1-((h-z-.301)/.468)**2)
            q.v[i]=(x+.017*f*g,y-.041*f*g,h-.032*f*g)

def welds(q,x,z):
    for d in (-1,1):
        q.box(x,-.716,z+.418+.292*d,.987,.032,.022,'iron',.002)
    for j in range(5):
        u=x+(j-2)*.171
        q.box(u,-.716,z+.429,.023,.026,.655,'bottlePaint',.002)
        for h in [.128,.709]:
            q.box(u,-.731,z+h,.037,.011,.032,'rust',.003)
            q.rod((u-.019,-.738,z+h-.014),(u+.017,-.738,z+h-.011),.0046,'tin',5)
    q.tube([(x-.478,-.7,z+.142),(x+.02,-.689,z+.42),(x+.472,-.698,z+.702)],.009,'iron')

def broken_tile(q,x,z,i):
    # Raked bed exposed under the missing tile. Grit is embedded in the bed.
    r=random.Random(SEED+i)
    q.box(x,-.846,z-.121,.194,.018,.087,'slab',.005)
    for j in range(6):
        h=z-.153+j*.0121
        q.tube([(x-.087,-.855,h),(x+r.uniform(-.03,.03),-.856,h+.002),
                (x+r.uniform(.032,.087),-.855,h+(.009 if i%2 else -.007))],.00276,'lime',4)
    for k in range(12):
        u=x+r.uniform(-.082,.082)
        h=z+r.uniform(-.151,-.097)
        q.add([(u-.011,-.858,h-.005),(u+.009,-.858,h-.003),
            (u+.005,-.858,h+.01),(u,-.862,h)],[(0,1,3),(1,2,3),(2,0,3)],r.choice(['coal','lime','chalk','slab']))
    d=1 if i in (4,23,12) else -1
    q.add([(x+d*.094,-.861,z-.078),(x+d*.035,-.861,z-.078),
           (x+d*.07,-.862,z-.092),(x+d*.081,-.861,z-.108),
           (x+d*.094,-.861,z-.116),(x+d*.078,-.855,z-.087)],
           [(0,1,2),(0,2,3,4),(1,5,2),(2,5,3),(3,5,4)],'green')

def tile_scars(q,x,z,i):
    r=random.Random(i+1256)
    pts=[]
    for j in range(11):
        t=j*.1
        u=x-.051+t*.072+r.uniform(-.008,.008)
        pts.append((u,-.8617,z-.079-.084*t))
    q.tube(pts,[.0029-.00014*j for j in range(11)],'coal',4,False)
    u,y,h=pts[5]
    q.tube([(u,y,h),(u+.006,y,h-.012),(u+.023,y,h-.016),(u+.041,y,h-.031)],.0013,'coal',4,False)
    for k in (0,5,9):
        u,y,h=pts[k]
        q.add([(u-.005,y,h),(u+.009,y,h-.006),(u+.006,y,h+.002)],[(0,1,2)],'slab')



def palm():
    # A trimmed palmetto leaf for fanning the stove. Cotton bound rim,
    # pleated radial veins and two places where the sewing gave out.
    rng.seed(SEED+201)
    for i,c in enumerate([(.53,.331,.181),(.625,.438,.224),(.606,.39,.178),(.458,.288,.113)]):
        paint('fanStraw'+str(i),c,.746,0,1)
        layers('fanStraw'+str(i),(.195,.087,.031),(19,17,3),103,.48,5,.00094,.127,.55)
    hook=V((1.635,-.122,2.569))
    q=Batch('Peg')
    q.tube([(1.635,-.009,2.581),(1.635,-.091,2.57),(1.635,-.137,2.563),(1.635,-.143,2.582)],.0062,'iron')
    q.rod((1.635,-.007,2.58),(1.635,-.021,2.58),.014,'brass',10)
    q.finish()
    q=Batch('PalmFan')
    q.tube([(-.009,-.004,-.062),(-.009,.004,-.009),(-.002,.002,.002),(.006,.001,.002),(.009,0,-.051)],.0026,'wine',5)
    q.turn(0,0,-.245,[(0,.007),(.071,.012),(.169,.009),(.19,.013),(.196,.009)],'bamboo',12)
    for h in [-.074,-.079,-.086,-.127,-.14,-.189,-.195]:
        q.turn(0,0,h,[(0,.012),(.003,.0125)],'wine' if h<-.175 else 'teak',9)
    outside=[]
    ribs=38
    for j in range(2*ribs+1):
        t=j/(2*ribs)
        a=t*tau
        x=-.151*sin(a)*(.887+.13*cos(a))
        z=-.141+.157*cos(a)+.014*cos(2*a)-.017
        x+=.009*sin(3*a)
        z+=.003*cos(11*a)
        p=V((x,.015*sin(2.1*a)+.004*sin(7*a),z-.201))
        outside.append(p)
    def pleat(j,k):
        u=k/9
        p=V((0,0,-.2)).lerp(outside[j],u)
        p.y+=.008*sin(u*pi)+(.0034 if j%2 else -.0034)*u
        return p
    for j in range(2*ribs):
        m=pick([0,1,1,2,2,2,3])
        for k in range(9):
            if k>=6 and j in [23,57]: continue
            v=[pleat(j,k),pleat(j+1,k),pleat(j+1,k+1),pleat(j,k+1)]
            if k==0: q.add(v,[(0,2,3)],'fanStraw'+str(m),True)
            else: q.add(v,[(0,1,2,3)],'fanStraw'+str(m),True)
        if j%2==0:
            q.tube([pleat(j,k)-V((0,.001,0)) for k in (1,4,7,9)],[.0018,.00149,.0011,.00076],'cream',4,False)
        if 20<=j<=25:
            q.tube([pleat(j,9),pleat(j,9)+V((.005,-.012,-.009)),pleat(j,9)+V((.003,-.01,U(-.029,-.016)))],.00114,'bamboo',4)
        else:
            p1=outside[j];p2=outside[j+1]
            q.rod(p1,p2,.0043,'wine',7)
            q.rod(p1+V((0,-.0045,0)),pleat(j+1,8)+V((0,-.0044,0)),.00095,'paper',4)
    q.tube([(0,-.006,-.188),(.002,-.007,-.248),(.003,-.006,-.389),(.004,-.008,-.469)],
           [.011,.007,.004,.0025],'teak',8)
    ob=q.finish();ob.location=hook
    for f,w in WIND:
        ob.rotation_euler=(-.032-.04*w+.048*cos(f*.186),-.108*w+.083*sin(.214*f+.7),-.188-.115*w+.108*sin(.135*f))
        ob.keyframe_insert('rotation_euler',frame=f)
    ob.animation_data.action.name='HOUSE_StokingFan'

def paper_edges(q,x,y,z,ang):
    # Fibre flecks, gold dust and a small printer's seal over the top border.
    for d in (-1,1):
        for j in range(25):
            h=-.366+j*.03
            u=x+d*(.094+U(-.001,.001))+ang*h
            q.add([(u,y-.00081,z+h),(u+.002,y-.00081,z+h),
                   (u+.002,y-.00081,z+h+.031),(u,y-.00081,z+h+.031)],[(0,1,2,3)],'brass')
        for j in range(9):
            h=U(-.374,.382)
            u=x+d*.098+ang*h
            q.add([(u-.005,y-.00099,z+h),(u+.003,y-.001,z+h-.004),
                   (u+.003,y-.001,z+h+.009),(u-.002,y-.001,z+h+.005)],[(0,1,2,3)],'pot')
    for j in range(167):
        h=U(-.38,.38)
        u=x+U(-.097,.097)+ang*h
        t=U(.00088,.0036)
        q.add([(u-t,y-.001,z+h),(u+.7*t,y-.001,z+h+t),
               (u+.36*t,y-.001,z+h-1.34*t)],[(0,1,2)],pick(['vermilion','teak','brass','pot']))
    u=x+.051
    q.box(u,y-.0014,z+.357,.039,.001,.036,'brass')
    script(q,u,y-.002,z+.357,'\u798f',.036,.032,'wine',.0026)  # Good fortune

def peel(q,x,y,z):
    # Crease between the third and fourth characters. A single transform
    # carries the paint, lettering and the paper so they stay registered.
    o=q.finish()
    def pose(wind,f):
        verts=[]
        for a,b,c in q.v:
            free=max(0,z-.172-c)
            ang=.256+.182*wind+.096*sin(.23*f)-.17*(a-x)
            verts.append((a+.014*wind*free,b-free*sin(ang),c+free*(1-cos(ang))))
        return verts
    breathe(o,pose,WIND,3)

def wall_scraps():
    rng.seed(SEED+442)
    q=Batch('Receipts')
    # Long oxidised trails continue in sections past the projecting dado.
    for x in (2.053,2.223):
        for j in range(6):
            u=x+U(-.012,.008)
            streak(q,u,-.1094,1.545,U(.062,.127),U(.002,.007),'rust',8)
            streak(q,u,-.1156,1.474,U(.32,.446),U(.001,.009),pick(['umber','mud','rust','rust']),16)
    for j,(x,y,z) in enumerate([(2.046,-.11,2.491),(2.213,-.11,2.462),
            (2.081,-.11,1.764),(2.083,-.117,1.256),(2.184,-.117,.877),(2.006,-.14,.689)]):
        c=pick(['paper','pot','rice','slab'])
        # Old glue islands around the newer notices.
        patch(q,x,y,z,.041,.068,'sand',c,24)
        for k in range(4):
            patch(q,x+U(-.048,.031),y-.0014,z+U(-.067,.053),U(.003,.011),U(.004,.018),c,n=8)
        for i in range(6):
            w=U(.013,.036)
            q.box(x-.027+w*.5,y-.0019,z+.016-.007*i,w,.001,.002,'wine' if j%2 else 'coal')
        q.box(x-.021,y-.0022,z+.051,.014,.001,.036,'tape')
    # Survey tags, old enamel and an inspection stamp.
    for x,bg,z in [(2.143,-.113,1.515),(-2.691,-.115,1.154)]:
        d=bg-.021
        ring(q,x,d-.105,z+.038,.062,.0024,'tin',32)
        ring(q,x,d-.096,z+.038,.068,.0029,'brass',28)
        for k in range(4):
            u=x+.069*(-1)**k
            v=z+.027+.078*(1 if k<2 else -1)
            q.rod((u,d-.078,v),(u,d-.083,v),.0066,'zinc',9)
            q.box(u,d-.083,v,.009,.0015,.0017,'seal')
        q.box(x+.056,d-.081,z-.052,.039,.002,.033,'paper',.0006)
        ring(q,x+.056,d-.083,z-.052,.012,.0014,'red',16)
        for j,dig in enumerate('86'):
            script(q,x+.05+j*.011,d-.084,z-.051,dig,.008,.014,'red',.0019)
        for k in range(15):
            u=x+U(-.104,.11)
            h=z+U(.131,.141)
            patch(q,u,d-.1131,h,U(.001,.008),U(.001,.004),pick(['tin','mud','biscuit']),n=7)
    # Old pegs visible in the narrow strips around the couplet.
    for x,z in ((1.981,2.435),(1.967,2.292),(2.181,2.521),(2.006,1.834),(2.164,1.674),(2.258,2.252),(2.182,2.752)):
        patch(q,x,-.1099,z,.012,.016,'sand','coal',11)
        q.rod((x,-.117,z),(x,-.108,z),.0047,'rust',6)
        streak(q,x,-.1103,z-.003,U(.027,.116),.0035,'rust')
    q.finish()



def runoffs():
    rng.seed(SEED+889)
    paint('verdigris',(.075,.136,.074),.747,0,1)
    paint('oxide',(.36,.098,.029),.677,0,1)
    paint('enamel',(.318,.435,.43),.354,.146,2)
    layers('enamel',(.156,.079,.035),(4,12,9),125,.54,25,.001,.3)
    q=Batch('UnderEaves')
    # Telco junction served by the same painted conduit as the upper
    # flats. The conduit skirts the beam and ducks in by the meter.
    for k,z in enumerate((A,B)):
        x=-1.841 if k==0 else .457
        h=z-.210
        y=-.618 if k==0 else -.497
        q.box(x,y,h,.223,.134,.068,'iron',.005)
        q.box(x,y-.071,h,.219,.017,.064,'enamel',.005)
        q.box(x,y-.082,h,.117,.009,.031,'coal',.004)
        for j,v in enumerate('271'):
            script(q,x-.024+j*.024,y-.089,h,v,.017,.023,'biscuit',.0037)
        for u in (-.093,.093):
            q.rod((x+u,y-.08,h),(x+u,y-.089,h),.008,'brass',7)
        for d in (-1,1):
            a=x+d*.098;b=-2.79 if d<0 else (2.218 if k==0 else 2.091)
            q.tube([(a,y,h),(b-.065*d,y-.015,h+.004),(b,y+.015,h),
                    (b,y+.052,h-.01),(b,-.159,h-.013),(b,-.141,h-.064)],.0163,'enamel',10)
            for v in (.156,.187):
                q.rod((x+v*d,y,h),(x+(v+.026)*d,y,h),.0221,'rust',9)
        for j,u in enumerate([-2.49,-2.072,-1.224,-.914,-.29,.87,1.921]):
            q.box(u,y-.006,h+.015,.031,.069,.045,'rust',.002)
            q.box(u,y-.006,h+.029,.068,.089,.012,'zinc',.002)
            q.rod((u,y-.041,h+.002),(u,y-.049,h+.002),.007,'biscuit',6)
            if j in (0,3,5):
                q.box(u,y-.046,h-.018,.099,.021,.029,'rust',.003)
                for dx in (-.027,.026):
                    q.rod((u+dx,y-.058,h-.019),(u+dx,y-.069,h-.019),.009,'zinc',6)
        for j in range(3):
            pivots=sorted([-2.748,-2.489,x,-1.224,-.912,-.281,.87,1.92,2.162])
            cable=[]
            for a,b in zip(pivots,pivots[1:]):
                drop=U(.009,.021) if k==0 else U(.039,.089)
                for i in range(11):
                    t=i/11
                    u=a+(b-a)*t
                    cable.append((u,y-.03-.013*j-.041*sin(pi*t+j*.67),h-.006-.003*j-drop*4*t*(1-t)))
            if k==0: cable.extend([(2.204,y-.011,h-.031),(2.213,-.531,h-.032),(2.189,-.14,h-.03)])
            else: cable.extend([(2.102,y+.003,h-.036),(2.086,-.395,h-.056),(2.084,-.15,h-.04)])
            q.tube(cable,.0065 if j==0 else .0048,['rubber','pot','rubber'][j],6)
        for j in range(6):
            # streaks on the slab return continue over the remnant tile
            a=L+.135+j*1.026
            for d in range(5):
                u=a+U(-.058,.046)
                w=U(.003,.017)
                mat=pick(['rust','verdigris','verdigris','oxide','mud'])
                streak(q,u,-.8645,z-.001,U(.054,.074),w,mat)
                streak(q,u,-.8625,z-.078,U(.034,.084),w*.717,mat)
            # underside carries a different wash, following the slope
            for d in range(3):
                u=a+U(-.041,.047)
                h0=z-.1806-U(0,.0003)
                dim=U(.186,.714)
                pts=[]
                for i in range(15):
                    t=i/14
                    r=U(.002,.014)*(1.1-t)
                    xx=u+U(-.006,.006)+.054*t*sin(6*t+a)
                    pts.extend([(xx-r,-.833+dim*t,h0),(xx+r,-.833+dim*t,h0)])
                q.add(pts,[(i,i+1,i+3,i+2) for i in range(0,28,2)],pick(['verdigris','coal','rust','mud']))
        for side in [-2.876,2.262]:
            for _ in range(8):
                u=side+U(-.048,.048)
                streak(q,u,-.1168 if k else -.1093,z-.424,U(.198,.593),U(.002,.015),'verdigris' if _%3 else 'mud',15)
    q.finish()

def last_rain():
    # The balcony above drains onto the sill below. Drops between rails
    # clear the projecting washing and the bell. On the lower course the
    # short fall is caught by the exterior conduit.
    rng.seed(SEED+2032)
    q=Batch('WeepingEdge')
    for j,x in enumerate([-2.788,-2.688,-2.138,-.654,-.493,.036,.614,1.09,1.88,2.167,
                          -2.317,-1.368,-1.322,-.49,.804]):
        top=j<10
        z=(B if top else A)-.18
        y=-.841 if top else -.621
        height=z-(A+.008) if top else .022
        span=19 if top else 2
        period=rng.randint(27,46) if top else rng.randint(18,37)
        shift=rng.randint(-period,0)
        r=U(.0034,.0052)
        q.turn(x,y,z,[(-.003,r*.87),(0,r*1.42),(.003,r*1.87)],'dew',8)
        d=Batch('RainBead')
        d.turn(0,0,0,[(-.006,.0008),(-.004,r*.86),(-.001,r),(.002,r*.771),(.006,r*.273)],'dew',9)
        ob=d.finish()
        keys=[(0,0,.015,.015),(period-span-6,0,.85,.73),(period-span-1,.002,.94,1.17)]
        for i in range(span):
            t=i/span
            keys.append((period-span+i,.005+(height-.005)*t*t,1-.34*t,1+(4.66 if top else .61)*t))
        keys.append((period,height,.015,.015))
        for f,h,w,s in keys:
            ob.location=(x+.018*h,y-.002*h,z-h-.002)
            ob.scale=(w,w,s)
            ob.keyframe_insert('location',frame=f+shift)
            ob.keyframe_insert('scale',frame=f+shift)
        ob.animation_data.action.name='HOUSE_Drain'
        for fc in ob.animation_data.action.fcurves:
            for p in fc.keyframe_points: p.interpolation='LINEAR'
            fc.modifiers.new('CYCLES')
    q.finish()


def apron():
    # The cloth falls from a doubled neck loop. Very little breeze reaches
    # the apron under the canvas, only the skirts and long ties lift.
    paint('workshirt',(.199,.303,.412),.776,0,1)
    paint('twill',(.697,.645,.52),.735,0,1)
    paint('darn',(.323,.169,.139),.82,0,1)
    for s in ('workshirt','twill','darn'):
        layers(s,(.128,.079,.042),(6,8,12),78,.497,6,.0017,.078,.75)
    q=Batch('SmockHook')
    x=1.523
    q.tube([(x,.141,1.908),(x,-.014,1.908),(x,-.033,1.921),(x,-.033,1.954)],.0065,'brass',9)
    q.rod((x,.114,1.908),(x,.064,1.908),.017,'iron',12)
    q.turn(x,-.033,1.944,[(0,.005),(.009,.011),(.018,.009),(.02,.005)],'brass',10)
    q.tube([(x-.064,-.011,1.744),(x-.018,-.021,1.902),
            (x,-.017,1.915),(x+.016,-.017,1.909),(x+.058,-.011,1.745)],.0084,'twill',7)
    q.finish()
    nx=40;nz=57
    q=Batch('Apron')
    data=[]
    def point(u,v,t=0,side=0):
        data.append((u,v,t,side))
        return len(data)-1
    for j in range(nz+1):
        for i in range(nx+1): point(i/nx,j/nz)
    for j in range(nz):
        for i in range(nx):
            k=j*(nx+1)+i
            m='workshirt'
            if i%7==0: m='twill'
            if i%7 in (1,6): m='denim'
            if j in (0,19,20,51,54,55): m='twill'
            if j in (21,53,56) or i in (0,39): m='darn'
            q.f.append((k,k+nx+1,k+nx+2,k+1));q.s.append(True)
            q.ids.append(q.mats.setdefault(m,len(q.mats)))
    # Darning at an angle in the patched pocket.
    for j in range(15):
        for i in range(17):
            a,b=i+14,j+26
            pill=.011*sin(pi*i/16)*(1-j/16)
            k=point(a/nx,(b+.101*i)/nz,.004+pill)
            if i and j:
                q.f.append((k-18,k-1,k,k-17));q.s.append(True)
                m='denim' if j>1 else 'darn'
                if j==2 or ((i==1 or i==16 or j==14) and (j+i)%2): m='twill'
                if 8<i<15 and 5<j<11: m='darn'
                q.ids.append(q.mats.setdefault(m,len(q.mats)))
    for side in (-1,1):
        for j in range(25):
            for i in range(2):
                k=point(i,.35,j/24,side)
                if j and i:
                    q.f.append((k-3,k-1,k,k-2));q.s.append(True)
                    q.ids.append(q.mats.setdefault('twill' if j<23 else 'darn',len(q.mats)))
    def pose(w,f):
        vs=[]
        for u,v,t,side in data:
            if side:
                a=.341+(1.29 if side>0 else 1.08)*t*.48
                p=4.6*t+f*.107
                xx=x+side*(.149+.015*u+.022*sin(5*t)+.034*t*sin(p))+.063*w*t
                yy=-.023-.053*t+.024*sin(p)*t
                zz=1.744-.917*a
            else:
                wave=sin(v*9.73+u*4.22-f*.129)
                width=.13+.16*min(1.,v*2.88)+.028*v
                fold=tau*4.3*u+.69*sin(12*v+u*5)*v+.42*wave*v
                xx=x+width*(u-.5)+v**1.6*(.096*w+.022*wave)-.009*sin(v*5+u*2)
                yy=-.011-(.009+v*.036)*sin(fold)-.013*v*(1+cos(fold*1.871))-t
                yy-=v**2*(.04*w+.024*sin(f*.119+3*u))
                zz=1.744-.917*v+.009*sin(4*u)+v**3*(.061*(u-.6)+.013*wave+.015*sin(fold)+.033*w)
            vs.append((min(1.739,xx),yy,zz))
        return vs
    q.v=pose(0,0)
    ob=q.finish();breathe(ob,pose,WIND,3)

def door_keys():
    # Old brass padlock keys hanging from one of the cable clips.
    q=Batch('KeyHook')
    q.tube([(1.898,-.109,2.038),(1.891,-.193,2.031),(1.89,-.212,2.025),
        (1.881,-.222,2.03),(1.881,-.223,2.049)],.0049,'rust',8)
    q.rod((1.892,-.169,2.034),(1.892,-.158,2.034),.012,'biscuit',9)
    q.finish()
    q=Batch('Keys')
    ring(q,0,0,-.022,.023,.0021,'tin',23)
    ring(q,0,.003,-.022,.022,.0014,'iron',19)
    for k,a in enumerate([-.47,-.21,.313]):
        m=['tin','brass','brass'][k]
        start=len(q.v)
        u=(k-1)*.01;v=(k-1)*.007
        ring(q,0,0,-.012,.012,.0036,m,16)
        h=.041+k*.008
        q.box(0,0,-.024-h*.5,.009,.004,h,m,.001)
        for i in range(4):
            q.box(.005,0,-.021-h+.005*i,.011 if i!=k else .004,.004,.0038,m,.0006)
        q.box(-.002,-.002,-.025-h*.5,.0015,.002,h*.896,'iron')
        for j in range(start,len(q.v)):
            b,c,d=q.v[j]
            q.v[j]=(u+b*cos(a)-d*sin(a),v+c,-.042+b*sin(a)+d*cos(a))
    q.tube([(.014,0,-.038),(.027,.011,-.056),(.034,.006,-.082)],.0029,'wine',6)
    q.box(.034,.006,-.092,.034,.006,.049,'vermilion',.0023,.226)
    q.box(.034,.001,-.092,.026,.003,.038,'paper',.001)
    for i,c in enumerate('27'):
        script(q,.029+i*.01,-.002,-.092,c,.009,.018,'seal',.0025)
    ob=q.finish();ob.location=(1.889,-.211,2.031)
    for f,w in WIND:
        ob.rotation_euler=(.047*sin(f*.239),-.11*w+.053*sin(.215*f),.29*sin(.132*f)-.041)
        ob.keyframe_insert('rotation_euler',frame=f)
    ob.animation_data.action.name='HOUSE_DoorKeys'



def housekeeping():
    rng.seed(SEED+718)
    paint('cyanGas',(.036,.239,.264),.4,.39,2)
    paint('yellowEnamel',(.584,.337,.07),.358,.18,1)
    paint('hearth',(.386,.205,.132),.708,0,1)
    for m in ('cyanGas','yellowEnamel'):
        layers(m,(.184,.059,.019),(14,6,13),66,.523,22,.0017,.131,.848)
    q=Batch('Washstand')
    # Returnable gas cylinder, knuckle protector, worn foot and valve.
    x,y,z=-1.697,-.526,A+.005
    q.turn(x,y,z,[(0,.118),(.017,.114),(.048,.111),(.079,.133),(.109,.137),(.372,.137),
                   (.408,.13),(.435,.112),(.461,.078),(.469,.024)],'cyanGas',22)
    q.turn(x,y,z,[(.217,.137),(.223,.139),(.227,.137)],'rust',22)
    q.turn(x,y,z+.462,[(0,.019),(.049,.021),(.056,.03)],'brass',10)
    q.turn(x,y,z+.516,[(0,.038),(.016,.038)],'red',9)
    for j in range(4):
        a=j*pi*.5+.24
        q.tube([(x+.073*cos(a),y+.073*sin(a),z+.456),
                (x+.087*cos(a),y+.087*sin(a),z+.509),(x+.089*cos(a),y+.089*sin(a),z+.555)],.012,'cyanGas',6)
    q.tube([(x+.091*cos(tau*j/20),y+.091*sin(tau*j/20),z+.554) for j in range(21)],.012,'cyanGas',8,False)
    for i,c in enumerate('042'):script(q,x+(i-1)*.025,y-.1375,z+.335,c,.023,.041,'chalk',.0052)
    # Two mismatched buckets with the bail left at different angles.
    for i,(x,y,z,r,m) in enumerate([(-.265,-.465,B+.004,.132,'yellowEnamel'),(.459,-.414,A+.004,.134,'indigo')]):
        lathe(q,x,y,z,[(.001,.0),(.77*r,.0),(.84*r,.012),(r,.237),(1.03*r,.249),
              (.97*r,.249),(.96*r,.231),(.77*r,.014),(.001,.014)],m,21)
        for h,f in ((.014,.861),(.185,.979),(.242,1.046)):
            q.turn(x,y,z+h,[(0,r*f),(.007,r*f)],'tin' if i else 'rice',20)
        a=.93 if i else -.19
        pts=[(x+.14*cos(pi*j/20),y-.149*sin(pi*j/20)*cos(a),z+.202+.149*sin(pi*j/20)*sin(a)) for j in range(21)]
        q.tube(pts,.0045,'zinc',6)
        q.tube(pts[7:14],.01,'rubber',8)
        for d in [-1,1]:
            q.rod((x+d*.124,y,z+.201),(x+d*.144,y,z+.201),.013,'iron',9)
    # Pots and bamboo plant markers. The small terracotta pot has tipped,
    # mouth against the grille.
    for i,(x,y,z,r) in enumerate([(-.014,-.498,B+.006,.097),(-.208,-.264,B+.006,.085),(-1.035,-.48,B+.006,.099)]):
        k=len(q.v)
        lathe(q,x,y,z,[(.001,0),(.61*r,0),(.91*r,r*1.22),(r,r*1.26),
            (r,r*1.503),(.88*r,r*1.49),(.816*r,r*1.26),(.537*r,.014),(.001,.014)],
            ['hearth','celadon','pot'][i],17)
        if i==2:
            for j in range(k,len(q.v)):
                u,v,h=q.v[j]
                q.v[j]=(u,y-h+z,z+r-.251*(z+r*1.5-h)+v-y)
        else:
            q.turn(x,y,z+.101,[(0,.064),(.014,.067)],'earth')
            q.rod((x+.017,y,z+.085),(x+U(.037,.073),y+.04,z+.412),.008,'bamboo')
            q.box(x+.047,y+.032,z+.303,.073,.016,.044,'paper',.0015,.19)
    # A mop hangs head-up, looped to the window jamb, rag ends separate.
    x,y,z=.331,-.282,A+1.647
    q.tube([(x-.037,y-.066,z-1.367),(x-.026,y-.036,z-.867),(x,y,z)],.017,'bamboo')
    q.tube([(x-.009,y,z-.043),(x,-.155,z+.032),(.37,-.136,z+.117),(.37,.013,z+.109)],.009,'rust')
    q.rod((x-.122,y,z),(x+.108,y,z),.028,'wood',9)
    for i in range(4):
        q.tube([(x-.121,y-.047,z-.02-i*.009),(x-.023,y-.075,z-.035-i*.008),
                (x+.089,y-.053,z-.007-i*.011)],.004,'wine' if i<2 else 'teak',6)
    for j in range(73):
        u=x+U(-.107,.093);v=y+U(-.024,.022)
        length=U(.201,.413)
        a=U(-.083,.046)
        q.tube([(u,v,z+.016),(u,v-.035,z-.02),(u+a*.44,v-.058,z-.176),
               (u+a*.72,v-.068,z-length*.83),(u+a,v-U(.018,.081),z-length)],[.009,.011,.009,.007,.003],
               pick(['cream','rice','blister','chalk','twill','sand','mud']),5)
    for j in range(4):
        q.rod((x-.109+j*.058,y-.051,z-.011),(x-.112+j*.058,y+.03,z+.018),.007,'wine',6)
    # Spare feather duster and the split cane it leans against.
    x,y,z=-.566,-.402,A
    q.rod((x-.025,y,z),(x-.072,y+.239,z+1.877),.015,'bamboo')
    q.rod((x-.101,y+.012,z+.007),(x-.061,y+.081,z+1.52),.013,'vintage')
    q.tube([(x-.068,y+.087,z+1.078),(x-.087,y+.179,z+1.101),(x-.059,.087,z+1.115)],.006,'iron',6)
    for j in range(24):
        a=2.399*j
        r=U(.043,.104);h=U(1.28,1.546)
        u=x-.066;v=y+.073
        q.tube([(u,v,z+h),(u+r*.63*cos(a),v+r*.55*sin(a),z+h+.081),
                (u+r*cos(a),v+r*.72*sin(a),z+h+U(.121,.21))],[.008,.023,.003],
                pick(['coal','rust','hearth','teak','wood']),5,False)
    # The top storey has an old bamboo folding rack and two soft slippers
    # drying on the plain replacement bars. Slats left partly open.
    x,y,z=-1.809,-.425,B+.004
    for d in [-1,1]:
        u=x+d*.123
        q.rod((u,y-.14,z),(u+.077,y+.123,z+.619),.014,'teak',7)
        q.rod((u,y+.121,z),(u+.074,y-.117,z+.615),.014,'teak',7)
        q.rod((u-.009,y,z+.317),(u+.064,y,z+.317),.019,'brass',9)
    for w in [-.122,.122]:
        q.rod((x-.071,y+w,z+.612),(x+.217,y+w,z+.616),.015,'bamboo',8)
    for j in range(5):
        q.box(x+.079,y+j*.046-.09,z+.603-.01*sin(pi*j/4),.231,.044,.014,'teak',.002)
    for i in range(2):
        x=-.216+i*.118; y=-.762; z=B+.671-.003*i
        k=len(q.v)
        pts=[(-.043,.043),(-.034,.064),(-.009,.075),(.024,.071),(.044,.05),
             (.041,-.04),(.032,-.13),(.014,-.154),(-.017,-.15),(-.03,-.129),(-.036,-.043)]
        n=len(pts)
        q.add([(x+u,y+a,z+v) for a in [-.009,.008] for u,v in pts],
            [tuple(range(n)),tuple(range(n,2*n))]+[(j,(j+1)%n,(j+1)%n+n,j+n) for j in range(n)],'wine' if i else 'indigo')
        q.tube([(x-.038,y-.005,z-.024),(x,y-.037,z+.024),(x+.037,y-.007,z-.024)],.008,'twill')
        q.tube([(x,y-.021,z+.038),(x,y-.012,z+.093),(x,y+.041,z+.104),(x,y+.071,z+.052)],.004,'teak',5)
        a=(-.102 if i else .141)
        for l in range(k,len(q.v)):
            b,c,h=q.v[l]; q.v[l]=(b+(h-z)*a,c,h-(b-x)*a)
    q.finish()

def blossom_litter():
    rng.seed(SEED+3147)
    paint('blush',(.58,.057,.144),.522,0,1)
    paint('mulberry',(.306,.018,.094),.42,0,1)
    paint('petal',(.697,.061,.253),.462,0,1)
    q=Batch('Bracts')
    for i in range(231):
        x=2.24-4.96*rng.random()**1.92
        if i<66:
            # wet petals caught along the lip
            x=pick([1.683,2.132,.227,-.551,-1.612])+U(-.137,.139)
            y=U(-.860,-.841)
        else: y=U(-.842,-.628)
        p=V((x,y,A+.006))
        a=U(0,tau)
        r=U(.011,.024)
        u=V((r*cos(a),r*sin(a),0))
        v=V((-r*sin(a)*.78,r*cos(a)*.78,0))
        tilt=U(-.97,.79) if i<66 else U(.01,.48)
        h=V((0,0,tilt*r))
        vs=[p,p+u+h*.411,p+u*.55+v+h*.183,p-u-v*.351+h,p-v+h*.74]
        q.add([(a,max(-.869,b),c) for a,b,c in vs],[(0,1,2),(0,2,3),(0,3,4),(0,4,1)],pick(['blush','mulberry','petal','mulberry','dead']),True)
    q.finish()


def room_layers():
    # Leaves in a reused syrup bottle on the sideboard. Their silhouette
    # reaches across the uncovered strip of the TV room.
    rng.seed(SEED+774)
    q=Batch('Cuttings')
    x,y,z=-1.477,.535,A+.813
    q.turn(x,y,z,[(0,.043),(.008,.051),(.146,.053),(.177,.023),(.237,.018),(.244,.025),(.252,.023)],'jadeGlass',18)
    q.turn(x,y,z+.031,[(0,.054),(.072,.054)],'paper')
    start=V((x,y,z+.21))
    for i in range(6):
        u=i/5
        height=.269+.197*sin(pi*u)+U(-.051,.018)
        tip=V((x+(u-.551)*.375,y+U(-.098,.094),z+.211+height))
        mid=start.lerp(tip,.48)+V((U(-.044,.016),0,.025))
        q.tube([start,mid,tip],[.0044,.0035,.0019],'olive',5)
        for j in range(6):
            d=(-1)**(i+j)
            t=j*.145+.222
            a=start.lerp(mid,t*2) if t<.5 else mid.lerp(tip,2*t-1)
            l=V((d*U(.034,.097),U(-.04,.04),U(.034,.081)))
            n=V((l.z,0,-l.x))*.196
            verts=[];faces=[]
            for k in range(7):
                r=k/6
                b=a+l*r+V((.003*sin(r*pi),-.009*r,.021*sin(pi*r)-r*r*.016))
                w=n*(.011+sin(pi*r)**.81*(1-.323*r))
                verts.extend([b+w,b+V((0,-.005*sin(pi*r),0)),b-w])
                if k:
                    e=k*3
                    faces.extend([(e-3,e-2,e+1,e),(e-2,e-1,e+2,e+1)])
            q.add(verts,faces,pick(['wax','leaf','pine','olive']),True)
    # In the narrow amber room a pleated shade hangs over the books.
    x,y,z=1.035,.444,A+1.644
    q.rod((x,y,z+.126),(x,y,A+2.35),.004,'wood',5)
    q.turn(x,y,z+.112,[(0,.019),(.051,.023),(.059,.011)],'brass',9)
    for j in range(32):
        v=[]
        for k in [j,j+1]:
            a=k*tau/32
            for r,h in ((.117,0),(.054,.126)):
                r+=.009*(k%2)
                v.append((x+r*cos(a),y+r*sin(a),z+h))
        q.add(v,[(0,1,3,2)],'hem' if j%2 else 'sheer')
    for r,h in [(.122,0),(.058,.126)]:
        q.tube([(x+r*cos(tau*j/20),y+r*sin(tau*j/20),z+h) for j in range(21)],.0051,'wine',5,False)
    q.rod((x-.077,y-.063,z+.041),(x-.077,y-.063,z-.117),.002,'brass',4)
    q.turn(x-.077,y-.063,z-.144,[(0,.009),(.018,.014),(.032,.006)],'lac',9)
    q.finish()


def build():
    """Add HOUSE to the current set and leave the world, frame and cameras unchanged."""
    global coll
    coll=bpy.data.collections.new('HOUSE')
    bpy.context.scene.collection.children.link(coll)
    M.clear()
    rng.seed(SEED)
    # Architecture and apertures.
    palette()
    shell()
    windows()
    railings()
    kitchen()
    sheer_threads()
    tv_room()
    paint("bottlePaint",(.061,.32,.238),.42,.25,1)
    paint('brick',(.233,.094,.061),.53,.07,2)
    vents()
    gallery_details()
    roof()
    service()
    electric()
    postings()
    # Wind, cloth and domestic fittings.
    garden()
    laundry()
    pantry()
    scullery()
    patina()
    erosion()
    doors()
    kitchen_fixture()
    backfloor()
    shades()
    bell()
    bedside()
    washing()
    hangers()
    nibbling()
    kitchen_clock()
    kitchen_tools()
    peppers()
    rinsing()
    # Rain film is applied only after all paint nodes exist.
    damp()
    accessories()
    watcher()
    palm()
    wall_scraps()
    runoffs()
    last_rain()
    apron()
    door_keys()
    housekeeping()
    blossom_litter()
    room_layers()
