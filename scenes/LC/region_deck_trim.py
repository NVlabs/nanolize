"""Local wear at the E-8 socket, in the coordinate systems of the pressings.
Each plate has its own packed surface measurements. R deposit, G exposed
undercoat, B relief about .5. These are never used as visible textures.
"""
import bpy
import math, random
import numpy as np
from math import pi, tau, cos, sin, radians
from mathutils import Vector
import base as b
import region_deck_skin as skin

def sat(x):return np.clip(x,0.,1.)
def scale(x,a,c):return sat((x-a)/(c-a))
def gauss(x):return np.exp(-x*x)

class Pressing:
    def __init__(self,seed,extent,center,n):
        self.rng=random.Random(seed)
        self.field=np.random.default_rng(seed)
        self.center=center
        self.n=n
        self.extent=extent
        u=((np.arange(n,dtype='f')+.5)/n-.5)*extent
        self.x,self.z=u[None,:]+center[0],u[:,None]+center[1]
        self.dust=np.zeros((n,n),'f')
        self.wear=self.dust.copy()
        self.height=self.dust.copy()
        self.fleck=self.noise(.008,.010)+.65*self.noise(.018,.023)+.65*self.noise(.042,.049)
        self.run=self.noise(.013,.31)+.58*self.noise(.031,.23)
        self.bloom=self.noise(.093,.16)+.75*self.noise(.19,.18)
    def noise(self,dx,dz):
        # Interpolate zero-mean irregularities measured in metres.
        n=self.n
        m,h=max(2,int(self.extent/dx)),max(2,int(self.extent/dz))
        a=self.field.uniform(-1,1,(h+1,m+1)).astype('f')
        u=np.linspace(0,1,n,endpoint=False,dtype='f')
        s,t=u*m,u*h
        x,z=s.astype('i'),t.astype('i')
        sx,sz=s-x.astype('f'),t-z.astype('f')
        rows=a[:,x]*(1.-sx)+a[:,x+1]*sx
        return rows[z]*(1.-sz[:,None])+rows[z+1]*sz[:,None]
    def run_from(self,x,z,length,width,load,lean=.01):
        # Local rather than uniform dirt. A dark start directly below a
        # fastening, then a split tail following previous water flow.
        a=self.rng
        ix=np.searchsorted(self.x[0],(x-4*width-abs(lean)-.03,x+4*width+abs(lean)+.03))
        iz=np.searchsorted(self.z[:,0],(z-length-.04,z+.08))
        sl=np.s_[iz[0]:iz[1],ix[0]:ix[1]]
        t=(z-self.z[iz[0]:iz[1]])/length
        u=self.x[:,ix[0]:ix[1]]-x-lean*t
        edge=sat(t+.05)
        u=u+.003*self.bloom[sl]+.002*self.fleck[sl]+.004*np.sin(12*t+a.uniform(.2,5))*edge
        span=width*(1.03-.45*edge)
        f=gauss(u/span)*.54+gauss((u+.33*width)/(.29*span))*.52
        f*=scale(t,-.17,.03)*scale(t+.085*self.fleck[sl],1.,.15)
        self.dust[sl]+=load*f*(1.+.23*self.run[sl])
        self.wear[sl]+=scale(f,.71,1.1)*.16
    def chip(self,amount):
        a=amount+.29*self.fleck+.11*self.bloom
        self.dust+=amount*.45
        self.wear+=scale(a,.76,1.04)*scale(amount,.14,.54)
    def ding(self,x,z,rx,rz,angle,depth):
        u=(self.x-x)*cos(angle)+(self.z-z)*sin(angle)
        v=(self.z-z)*cos(angle)-(self.x-x)*sin(angle)
        r=np.hypot(u/rx,v/rz)+.06*self.bloom+.018*self.fleck
        self.height+=depth*(.36*gauss((r-.98)/.31)-gauss(r*1.25))
        self.wear+=sat((.73+.38*self.fleck)*gauss((r-1.03)/.16)-.55)
        self.dust+=sat(1.-r)*.25
    def drag(self,p,q,r,amount):
        x0,z0=p
        dx,dz=q[0]-x0,q[1]-z0
        a=self.x-x0
        t=self.z-z0
        v=sat((a*dx+t*dz)/(dx*dx+dz*dz))
        l=np.hypot(a-v*dx,t-v*dz)
        self.wear+=scale(l,r*1.5,.24*r)*sat(amount+self.fleck*.27)
    def bearing(self,r,slump,sign):
        x,z=self.x,self.z
        radial=np.hypot(x,z)
        path=np.arctan2(z,x)
        edge=radial-r+.004*self.fleck+.007*self.bloom
        self.dust+=.73*scale(edge,.079,.003)+.49*gauss((edge-.056)/.009)*sat(.56+self.bloom)
        # A discontinuous contact track left by the hinged guard.
        self.wear+=.46*gauss((radial-r-.027)/.004)*sat(.55+self.fleck)
        self.wear+=.32*gauss((radial-r-.041)/.0029)*scale(path,-.1,1.24)
        self.run_from(.42*r,-.83*r,slump,.027,.85,sign*.029)
        self.run_from(.61*r,-.82*r,slump*.68,.011,.95,sign*.013)
        self.run_from(-.23*r,-.92*r,slump*.57,.047,.61,sign*.026)
    def image(self,title):
        if hasattr(self,"packed"):return self.packed
        arr=np.ones((self.n,self.n,4),'f')
        patina=sat(self.dust*(1.+self.fleck*.18+self.run*.156))
        chip=sat(self.wear)
        arr[:,:,0]=patina
        arr[:,:,1]=chip
        arr[:,:,2]=sat(.5+.46*self.height-.055*chip+.007*self.fleck+.032*self.bloom)
        im=bpy.data.images.new('DECK_Contact '+title,width=self.n,height=self.n,alpha=False,float_buffer=False)
        im.colorspace_settings.name='Non-Color'
        im.pixels.foreach_set(arr.ravel())
        im.update()
        im.pack()
        self.packed=im
        return im
    def finish(self,objects,label,transform,tint=(1.,1.,1.,1.),luster=.25,oil=False,slot=0):
        # Keep the roughness and oxidised paint of the parent ML. The light
        # side gets old primer at chips, dark steel gets burnished edges.
        g=skin.Skin(objects[0].material_slots[slot].material,label)
        c=g.new('SeparateXYZ')
        g.link(g.local,c.inputs[0])
        u,v=transform(g,*c.outputs)
        pack=g.new('CombineXYZ')
        for i,p in enumerate((u,v)):
            g.link(g.add(.5,g.mul(g.add(p,-self.center[i]),1/self.extent)),pack.inputs[i])
        split=g.new('SeparateXYZ')
        g.link(g.pic(self.image(label),pack.outputs[0],'FLAT'),split.inputs[0])
        dirt,marks,profile=split.outputs
        base=g.mix(1.,g.get('Base Color'),tint,'MULTIPLY')
        base=g.mix(dirt,base,(.166,.101,.061,1.) if oil else (.29,.215,.146,1.),'MULTIPLY')
        bare=(.285,.247,.199,1.) if oil else (.107,.083,.055,1.)
        g.link(g.mix(marks,base,bare),g.bs['Base Color'])
        rough=g.add(g.get('Roughness'),g.mul(dirt,-.145 if oil else .036))
        rough=g.add(rough,g.mul(marks,-luster))
        g.link(g.scalar('MAXIMUM',.14,rough),g.bs['Roughness'])
        g.link(g.bump(profile,.88,.015,g.get('Normal')),g.bs['Normal'])
        for ob in objects:
            ob.material_slots[slot].link='OBJECT'
            ob.material_slots[slot].material=g.mat
        return g

def shade_hood(d,mast,i):
    c=d.child(mast,'Mast hood')
    obj=next(o for o in c.children if o.name.startswith('Pad.M.Hood wall') and o.data.vertices[0].co.y<0)
    front=i==1
    p=Pressing(3359+i,1.69,(0.,0.),608 if front else 480)
    x,z=p.x,p.z
    r=np.hypot(x,z)
    rim=np.where(z>=0,.808-r,np.minimum(z+.675,.79-x))
    p.chip(.73*gauss((rim-.013+.007*p.fleck)/.032)*sat(.56+.59*p.bloom))
    p.dust+=sat(.2-p.run*.08+p.bloom*.12)*scale(r,.18,.78)
    p.bearing(.186,.405 if front else .346,1 if front else -1)
    for j in range(6):
        a=radians(-21+j*20.6)
        p.run_from(.749*sin(a),.749*cos(a),p.rng.uniform(.106,.412),
                   p.rng.uniform(.011,.034),p.rng.uniform(.32,.64),p.rng.uniform(-.014,.014))
    # Heat-softened enamel beside the folded return and locally pressed-in
    # skin. Both housings carry their own dents, arcs and run paths.
    if front:
        p.ding(.51,-.46,.118,.064,-.42,.84)
        p.ding(.638,-.525,.056,.027,-.65,.44)
        p.drag((.626,-.482),(.462,-.433),.005,.62)
        p.drag((.664,-.456),(.493,-.425),.0039,.81)
        p.ding(.414,.284,.056,.088,-.39,.47)
    else:
        p.ding(.334,-.32,.082,.038,.2,.72)
        p.ding(.634,.197,.066,.109,-1.,.53)
        p.drag((.556,.283),(.709,.168),.006,.86)
    for a in ((-.59,-.6),(.54,.48)) if front else ((.53,-.48),(.21,.705)):
        patch=gauss((x-a[0])/.141)*gauss((z-a[1])/.146)
        p.chip(.94*patch*sat(.75+p.bloom*.42))
    p.finish([obj],'Beam guard '+str(i),lambda g,x,y,z:(x,z),
             (.98,.97,.947,1.) if front else (1.18,1.16,1.123,1.))

def shade_north(d,anchor):
    hinge=b.ML['Cover2']
    carrier=d.child(hinge,'Cover datum')
    cheek=next(o for o in carrier.children if o.name.startswith('Pad.M.Shield cheek') and o.data.vertices[0].co.y>0)
    p=Pressing(192,2.36,(0.,.70),832)
    x,z=p.x,p.z
    r=np.hypot(x,z)
    p.bearing(.182,.37,-1)
    p.dust+=scale(r,.21,1.68)*(.235+.128*p.bloom+.116*p.run)
    p.dust+=.375*gauss((r-1.597)/.042)
    p.chip(.81*gauss((r-1.660+.009*p.fleck)/.037)*sat(.78+.62*p.bloom))
    # Wear in the recessed edge of each pressed stiffener.
    for a in (-37.4,35.1):
        q=radians(a)
        t=x*cos(q)-z*sin(q)
        s=scale(r,.31,.47)*scale(r,1.56,1.47)
        p.dust+=.55*gauss((t-.024)/.018)*s
        p.chip(gauss((abs(t)-.026)/.018)*s*sat(.33+.55*p.bloom))
    for j in range(10):
        q=radians(-36+8*j)
        x0,z0=1.562*sin(q),1.562*cos(q)
        p.run_from(x0,z0,p.rng.uniform(.106,.53),p.rng.uniform(.012,.031),p.rng.uniform(.25,.66))
    p.ding(-.302,1.353,.084,.047,.17,.75)
    p.drag((-.361,1.383),(-.217,1.40),.005,.64)
    p.drag((-.358,1.365),(-.244,1.38),.003,.89)
    p.ding(.397,.909,.092,.039,-.71,.49)
    p.chip(.9*gauss((x-.63)/.22)*gauss((z-1.468)/.131)*sat(.77+.51*p.bloom))
    # Closed cover at -76 degrees. Weather follows the cheek in its own
    # coordinates, including at subframes and on either side of the cut.
    def posed(g,x,y,z):
        x,z=g.add(x,-7.22),g.add(z,-2.43)
        a=radians(-76)
        return g.add(g.mul(x,cos(a)),g.mul(z,sin(a))),g.add(g.mul(x,-sin(a)),g.mul(z,cos(a)))
    p.finish([cheek],'North shield',posed,(.86,.858,.851,1.))
    # The unpainted iron on this side receives oil from two spindle seals.
    p=Pressing(1484,4.,(7.35,1.43),896)
    x,z=p.x,p.z
    for ax,h,r in ((6.565,2.05,.347),(7.22,2.43,.18)):
        edge=np.hypot(x-ax,z-h)-r
        p.dust+=scale(edge+.016*p.bloom,.095,-.005)*.81
        p.wear+=gauss((edge-.021)/.008)*sat(.22+p.bloom)
        for offset,length,width in ((-.044,.40,.023),(.027,.58,.038),(.136,.26,.016)):
            p.run_from(ax+offset,h-r+.04,length,width,.92,-.027)
    p.dust+=scale(z,.71,.28)*sat(.55+.23*p.fleck+.39*p.bloom)
    p.dust+=.3*sat(.53+p.run*.51+p.bloom*.49)
    p.chip(.7*gauss((z-.364)/.087)*sat(.69+.55*p.bloom))
    # Load ribs differ from the darker iron. Do not collapse their finishes.
    for name in ('Reinforcement','Load path','Hinge seat','Casting cheek'):
        ob=next(o for o in anchor.children if o.name.startswith('Pad.M.'+name) and o.data.vertices[0].co.y>0)
        g=p.finish([ob],'Cast '+name,lambda g,x,y,z:(x,z),(.97,.95,.91,1.),.08,True)
        sand=g.noise(g.local,57.,3,.6)
        g.link(g.bump(sand,.68,.0021,g.get('Normal')),g.bs['Normal'])

def detail(d,k,top):
    for i in (1,2):
        mast=d.child(top,'Mast'+d.s.ML_TSM_NAMES[i])
        shade_hood(d,mast,i)
        if i==1:hood_roll(d,k,mast)
        bearing_detail(d,k,d.child(mast,'Mast hood'),i)
        frame_fittings(d,k,mast,i)
        strain_relief(d,k,mast,i)
        stain_feet(d,mast,i)
        cabinet(d,k,mast,i)
        shake(d,k,mast,i)
    jaw_hardware(d,k,d.child(top,'Anchor2'))
    shade_north(d,d.child(top,'Anchor2'))
    gussets(d,k,d.child(top,'Anchor2'))
    casting_wash(d,d.child(top,'Anchor2'))
    liner_scars(d,k,d.child(top,'Anchor2'),True)
    liner_scars(d,k,d.child(top,'Anchor3'),False)

# Cold-formed channels on the two nearest lattices. Keep every axis, flange
# envelope, washer and bore of the shared steel. The C sections face out.
def channels(d,mast):
    for ob in mast.children:
        if not ob.name.startswith('Pad.M.Mast iron.'):continue
        me=ob.data
        if me.materials[0] not in (d.STEEL,d.CAST,d.WEB):continue
        vertices=[]
        faces=[]
        caps=iter(me.polygons)
        for cap in caps:
            n=len(cap.vertices)
            # Shared _Steel.member stores two consecutive rings with their
            # caps first, then n side faces.
            top=next(caps)
            wall=[next(caps) for j in range(n)]
            start=min(cap.vertices)
            shape=[me.vertices[j].co.copy() for j in range(start,start+n*2)]
            a=sum(shape[:n],Vector())/n
            q=sum(shape[n:],Vector())/n
            off=len(vertices)
            w=(q-a).length
            if n==4 and w>.69 and (min(a.z,q.z)>=1.536) and abs(a.x)+abs(q.x)>.3:
                half=(shape[1]-shape[0]).length*.5
                vx=(shape[1]-shape[0]).normalized()
                vy=(shape[3]-shape[0]).normalized()
                if abs(vy.y)>abs(vx.y):vx,vy=vy,-vx
                if vx.y<-.01:vx,vy=-vx,-vy
                t=.010/half
                # Cross-section u runs across flange, v in the web.
                if w>2.4 or abs(a.y-q.y)>.5:
                    # Wide face and turned toes for the posts.
                    profile=[(-1,-1),(1,-1),(1,-1+t),(-1+t,-1+t),
                        (-1+t,1-t),(1,1-t),(1,1),(-1,1)]
                    if a.y<0:vx,vy=-vx,-vy
                else:
                    profile=[(-1,-1),(1,-1),(1,-1+t),(-1+t,-1+t),(-1+t,1),(-1,1)]
                    if (a.y<0) != (abs(vx.y)>.01):vx,vy=-vx,-vy
                shape=[origin+(vx*u+vy*v)*half for origin in (a,q) for u,v in profile]
                n=len(profile)
            vertices.extend(shape)
            faces.append(tuple(off+j for j in reversed(range(n))))
            faces.append(tuple(off+n+j for j in range(n)))
            faces.extend((off+j,off+(j+1)%n,off+(j+1)%n+n,off+j+n) for j in range(n))
        me.clear_geometry()
        me.from_pydata(vertices,[],faces)
        me.update()
        # Sharp fillets take a thin sun edge. The bevel weights of the old
        # square stock no longer address the same edges.
        av=me.attributes.get('bevel_weight_edge')
        if av:me.attributes.remove(av)
        for m in list(ob.modifiers):
            if m.name=='DECK_Edge light':ob.modifiers.remove(m)
        me.set_sharp_from_angle(angle=.676)
        me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
        d.chamfer(ob,.00345,.22)

def post(j,side=1):
    return Vector((.296-.074*j+side*(.665-.022*j),-.586+.017*j,1.54+.774*j))

def frame_fittings(d,k,mast,i):
    rand=random.Random(329+i)
    channels(d,mast)
    w=d.Work(mast,'Joint_angles_'+str(i))
    # Hot-riveted angles with irregular triangular doublers. The small
    # saddle on alternate sides already carries one bolt in the shared set.
    for j in range(4):
        for hand in (-1,1):
            p=post(j,hand)
            x,y,z=p
            y-=.062
            if (1 if not j%2 else -1)!=hand:
                w.plate([(x+.048*hand,z-.065),(x+.052*hand,z+.157),
                         (x-.027*hand,z+.168),(x-.197*hand,z+.031),
                         (x-.193*hand,z-.044)],y,.021,d.CAST)
                w.stud((x-.14*hand,y-.010,z+.004),-d.SIDE,.021,d.BUFF,rand.random())
            for offset,h in ((0.,.119),(-.074,.076)):
                c=Vector((x+hand*offset,y-.008,z+h))
                if offset and hand!=(1 if not j%2 else -1):continue
                w.cyl(c+.005*d.SIDE,c-.006*d.SIDE,.028,d.WEB,10)
                w.cyl(c-.006*d.SIDE,c-.023*d.SIDE,.021,d.BUFF if j!=3 else d.STEEL,6,rand.random())
            # Pressure plates sit on 10 mm returns inside the channel.
            w.box((x,y+.024,z+.003),(.108,.042,.129),d.CAST)
    # Seats at the header, round axle trunnion with its keep on the end.
    for hand in (-1,1):
        p=post(4,hand)
        x,y,z=p
        w.plate([(x+hand*.064,z+.057),(x-hand*.21,z+.057),
                 (x-hand*.213,z-.046),(x-hand*.022,z-.185),
                 (x+hand*.064,z-.185)],y-.06,.022,d.CAST)
        for u,h in ((.13,.002),(.009,-.113),(.004,0)):
            w.stud((x-hand*u,y-.071,z+h),-d.SIDE,.024,d.EDGE,rand.random())
        w.box((x,y-.022,z),(.124,.082,.125),d.WEB)
    # The cross rails just behind the near rack are in the mast's shadow.
    # Steel turn-ups on the windward edge bring through a glimpse of sky.
    if i==1:
        for j in range(4):
            p=post(j)
            x,y,z=p
            w.box((x+.041,0,z+.029),(.037,-2*y-.051,.012),d.EDGE)
            for hand in (-1,1):
                yj=hand*(-y-.027)
                w.box((x+.051,yj,z),(.023,.177,.135),d.CAST)
                for j2 in (-.049,.049):
                    c=Vector((x+.061,yj+j2,z))
                    w.cyl(c,c+d.FWD*.014,.019,d.EDGE,6,rand.random())
        # A short splice strapped over the bottom of the nearest post.
        a=post(.53)
        w.box(a+d.FWD*.056,(.014,.119,.292),d.EDGE,d.rot(-.123,'Y'))
        for h in (-1,1):
            q=a+d.FWD*(.061-.012*h)+d.UP*(.092*h)
            w.stud(q,d.FWD,.024,d.BUFF,rand.random())
    w.finish(.0022)

def bearing_detail(d,k,crown,i):
    # A lock plate is tied through the flats. On the rear housing there
    # is a clip and cotter instead. Do not cross onto the moving visor.
    w=d.Work(crown,'Hub_collar_'+str(i))
    normal=-d.SIDE
    r=random.Random(7196+i)
    if i==1:
        w.plate([(.155,.065),(.217,.061),(.259,.008),(.248,-.053),(.145,-.083)],
                -.651,.036,d.CAST)
        w.stud((.216,-.67,-.014),normal,.022,d.BUFF,.612)
        w.cyl((0,-.733,0),(0,-.744,0),.041,d.BUFF,16)
        w.cyl((0,-.743,0),(0,-.752,0),.024,d.WEB,6,.21)
        w.box((.105,-.701,.014),(.188,.017,.033),d.STEEL,d.rot(.21,'Y'))
        w.box((.159,-.68,.004),(.071,.051,.04),d.BUFF,d.rot(.21,'Y'))
        for p in ((.069,-.719,.021),(.148,-.712,.008)):
            w.cyl(p,Vector(p)+normal*.012,.014,d.CAST,8)
        # Folded inspection port with two dark recesses at the vent end.
        w.plate([(.687,-.083),(.781,-.086),(.779,-.38),(.747,-.42),(.689,-.409)],
                -.638,.015,d.EDGE)
        for h in (-.347,-.145):
            w.stud((.736,-.646,h),normal,.019,d.BUFF,r.random())
    else:
        # Bolted doubler around the spindle, stop underneath. A worn edge
        # picks up a little amber when the lip is above the lattice.
        w.plate([(.099,-.094),(.247,-.133),(.285,-.06),(.257,.066),
                 (.102,.123)],-.647,.029,d.HEAT)
        for h in (-.083,.026):
            w.stud((.211,-.66,h),normal,.021,d.STEEL,r.random())
        w.cyl((0,-.734,0),(0,-.742,0),.036,d.WEB,16)
        w.cyl((0,-.741,0),(0,-.764,0),.024,d.BOLT,6,.21)
        w.box((.128,-.699,-.022),(.203,.021,.028),d.EDGE,d.rot(.4,'Y'))
        w.box((.21,-.681,-.062),(.036,.042,.032),d.STEEL)
        w.plate([(.48,-.647),(.694,-.643),(.723,-.531),(.65,-.43),(.493,-.452)],
                -.642,.019,d.EDGE)
        for x,z in ((.511,-.483),(.664,-.535),(.539,-.606)):
            w.cyl((x,-.649,z),(x,-.664,z),.016,d.STEEL,6,r.random())
    # Lip and latch clamps on the removable louvre frame. A lighter
    # replacement blade, and touches of metal only along its worked edge.
    for y in (-.555,.049,.555):
        h=-.307+r.uniform(-.002,.002)
        w.box((.848,y,h),(.046,.078,.071),d.EDGE if y!=.049 else d.CAST)
        w.stud((.87,y,h-.004),d.FWD,.017,d.STEEL,r.random())
        w.box((.847,y,-.634),(.038,.073,.052),d.CAST)
    for y in (.049,-.555):
        w.cyl((.854,y,-.536),(.87,y,-.536),.014,d.EDGE,6)
    w.box((.831,-.019,-.659),(.052,1.154,.033),d.PLATE)
    w.box((.851,.294,-.496),(.009,.468,.011),d.STEEL,d.rot(-.005,'X'))
    w.finish(.0026)
    if i==1:
        l=d.line(k,crown,'Safety wire',d.soften_path([(.029,-.743,-.006),(.076,-.755,-.049),
                (.18,-.727,-.065),(.231,-.697,-.043),(.219,-.688,-.012)],.049,3),.0049,d.BOLT)
        l.data.bevel_resolution=0

def jaw_hardware(d,k,anchor):
    # Oil check plugs, retainer over the hinge and locking dogs on the north
    # draw head. Plain cast ribs and alloy locating pads only, no legends.
    w=d.Work(anchor,'Grease_ports')
    axis=Vector((6.565,.553,2.05))
    for a in (.96,4.112):
        p=axis+.116*Vector((cos(a),0,sin(a)))
        p.y=.519
        w.cyl(p-.007*d.SIDE,p+.013*d.SIDE,.022,d.WEB,12)
        w.cyl(p+.011*d.SIDE,p+.021*d.SIDE,.016,d.EDGE,6,.38)
    w.plate([(7.466,1.441),(7.319,1.402),(7.202,.975),(7.308,.936),
             (7.423,1.068),(7.496,1.379)],.648,.019,d.CAST)
    for x,z in ((7.388,1.36),(7.301,1.042)):
        w.cyl((x,.645,z),(x,.67,z),.028,d.EDGE,6,z)
    # Clamp packing at both bends of the hydraulic feed.
    for dx in (0,.077):
        for z in (1.94+dx,):
            x=8.088+dx*.21
            p=Vector((x,.617,z))
            w.cyl(p-d.FWD*.012,p+d.FWD*.013,.028,d.CAST,12)
            w.cyl(p-d.FWD*.011,p+d.FWD*.007,.029,d.EDGE,12)
    # Bent repair strap and a bolt across the return at the connection.
    w.box((8.501,.596,1.504),(.133,.055,.167),d.EDGE,d.rot(.27,'Y'))
    w.stud((8.506,.622,1.512),d.SIDE,.031,d.CAST,.88)
    w.finish(.003)
    w=d.Work(b.ML['Cover2'],'Grease_stop')
    w.cyl((0,.767,0),(0,.775,0),.046,d.CAST,20)
    w.cyl((0,.773,0),(0,.778,0),.031,d.WEB,12)
    w.cyl((0,.777,0),(0,.794,0),.021,d.BUFF,6,.25)
    for a in (58,107):
        v=d.rot(radians(a),'Y')@d.UP
        q=.286*v+.668*d.SIDE
        w.cyl(q,q+.008*d.SIDE,.024,d.BUFF,12)
        w.cyl(q+.007*d.SIDE,q+.023*d.SIDE,.019,d.CAST,6,a)
    # Small tapered gusset, terminating at the boss under its retainer.
    w.plate([(.128,-.025),(.167,-.057),(.314,.024),(.301,.074),(.17,.072)],
            .677,.017,d.HEAT)
    w.finish(.0018)

def lead(d,w,mast,seq,p,q,r,sag,sh,rate):
    """Slack from the strapped end glands. Rotation about the actual
    chord leaves both anchor points seated through each kick."""
    a,c=Vector(p),Vector(q)
    ob=d.sim.hang('DECK_Return_%02d'%seq,a,c,radius=r,sag=sag,
                material=sh,collection=d.COL,kink=.007,seed=960+seq,
                sway_deg=rate,frames_per_swing=b.RATE*(.109+.006*seq))
    ob.parent=mast
    ob.data.bevel_resolution=1
    if ob.animation_data:ob.animation_data.action.name='DECK_Return kick '+str(seq)
    sp=ob.data.splines[0].points
    for p0,j,l in ((a,0,1),(c,-1,-2)):
        v=ob.matrix_basis.to_3x3()@(sp[l].co.xyz-sp[j].co.xyz)
        u=v.normalized()*r
        w.cyl(p0-.3*u,p0+1.29*u,1.84*r,d.CAST,6,.12*seq)
        w.cyl(p0+1.24*u,p0+2.72*u,1.35*r,d.EDGE,10)
        w.cyl(p0+2.44*u,p0+2.95*u,1.41*r,d.STEEL,12)
    return ob

def strain_relief(d,k,mast,i):
    w=d.Work(mast,'Braids_'+str(i))
    # Bolt an adapter behind the pivot studs. This also beds the small
    # grease fittings that formerly projected only a millimetre onto the
    # fillet of the brazed boss.
    az=b.TAIL_RZ[1]-b.DECK_Z-.25
    w.cyl((0,-.611,az),(0,-.644,az),.206,d.CAST,32)
    w.cyl((0,-.642,az),(0,-.65,az),.187,d.EDGE,32)
    # Different looms on 3-2 (near) and 3-4 (far). A braided return
    # strap, strain relief and signal leads. Keep air between the braces.
    if i==1:
        group=[(0,3,.795,-.431,.392,.022,.245,12.8),
               (1,3,.876,-.446,.397,.013,.314,16.5),
               (2,1,.995,-.457,.302,.017,.178,15.1)]
    else:
        group=[(3,3,.808,-.386,.355,.019,.289,9.9)]
    for seq,t,x,a,c,r,sag,kick in group:
        q=post(t)
        for y in (a,c):
            w.box(((q.x+x)/2,y,q.z),(x-q.x+.012,.082,.073),d.WEB)
            w.cyl((x-.021,y,q.z),(x+.029,y,q.z),r*1.75,d.EDGE,8)
        lead(d,w,mast,seq,(x,a,q.z),(x,c,q.z),r,sag,d.RUBBER if seq!=1 else d.FLEX,kick)
    # A short loop in profile on the opposite side of the inspection door.
    if i==1:
        p=post(3,-1)
        w.box((-.225,-.636,p.z+.029),(.496,.154,.117),d.WEB)
        w.box((.309,-.632,p.z+.081),(.35,.146,.112),d.CAST)
        w.box((.427,-.463,p.z+.071),(.091,.275,.108),d.CAST)
        w.box((.42,-.213,p.z+.036),(.132,.38,.096),d.CAST)
        w.box((-.312,-.569,p.z+.018),(.207,.155,.144),d.CAST)
        w.plate([(.23,p.z+.123),(.264,p.z+.231),(.375,p.z+.231),
                 (.419,p.z+.085),(.263,p.z+.074)],-.646,.087,d.CAST)
        w.cyl((.327,-.687,p.z+.186),(.327,-.708,p.z+.186),.054,d.WEB,10)
        for x,z in ((-.323,p.z+.033),(.327,p.z+.186)):
            w.cyl((x,-.669,z),(x,-.76,z),.047,d.BUFF,6,.27)
        lead(d,w,mast,4,(-.323,-.752,p.z+.033),(.327,-.752,p.z+.186),
             .026,.302,d.FLEX,12.8)
    # Age the fixed bundle by sleeving it in a few places. The existing
    # material identifies the rubbed through portions on the free lengths.
    for j in range(3 if i==1 else 2):
        y=-.115+.092*j
        r=(.021,.017,.013)[j]
        for z in (1.835+j*.037,2.856-j*.011):
            q=Vector((.568 if z<2 else .54+(z-2.772)*.176,y,z))
            v=d.UP if z<2 else d.UP+.176*d.FWD
            w.cyl(q-.015*v,q+.015*v,r*1.205,d.EDGE if j==1 else d.BUFF,10)
            if j==0:w.cyl(q+.021*v,q+.029*v,r*1.145,d.STEEL,10)
    w.finish(.0025)

def shake(d,k,mast,i):
    """Seat the upright on the plinth. Only the free height deflects.
    The two-axis turbulent response peaks at 9 mm at the cap."""
    if b.SID!='S1':return
    import tremble
    parents=('Pad.M.Mast iron','Pad.M.Umbilical','Pad.M.TSM pivot','Pad.M.TSM cap',
             'Pad.M.Tail','Pad.M.Mast hood','DECK_Crown_','DECK_Post_seats_',
             'DECK_Mast_rear_lines_','DECK_ML.Instrument loom','DECK_ML.Insulated service',
             'DECK_Flex_','DECK_Hose_terminals_','DECK_Joint_angles_','DECK_Braids_','DECK_Return_')
    key=k.empty('Upright '+str(i),(0,0,1.54),parent=mast)
    datum=k.empty('Upright origin '+str(i),(0,0,-1.54),parent=key)
    for ob in list(mast.children):
        if ob.name.startswith(parents):ob.parent=datum
    options=dict(frames=b.N+1,fps=b.RATE,slow=.13,slow_hz=2.3,fast=1.,fast_hz=(9.,17.),
                 gusts=.28,calm=.37,bumps=.31,bump_every=.42,substeps=4)
    x=tremble.series(seed=15487+i,**options)
    y=tremble.series(seed=527+i,avoid=(x,),**options)
    factor=.009/4.56/max(math.hypot(u,v) for u,v in zip(x,y))
    for l,(u,v) in enumerate(zip(x,y)):
        f=l/4.
        load=.69+.31*min(1.,max(0.,(b.time_at(f)-2.08)*1.59))
        key.rotation_euler=(factor*u*load,factor*v*load,0)
        for axis in (0,1):key.keyframe_insert('rotation_euler',index=axis,frame=f)
    key.animation_data.action.name='DECK_Mast response '+str(i)
    for fc in key.animation_data.action.fcurves:
        for p in fc.keyframe_points:p.interpolation='LINEAR'

def stain_feet(d,mast,i):
    foot=d.child(mast,'Mast footing')
    p=Pressing(16386+i,1.72,(.344,.937),576 if i==1 else 352)
    x,z=p.x,p.z
    # Chalk left after the previous flow dried. It does not respect the
    # joint between the pressed cover, the jamb and the cabinet.
    tide=z+.053*p.fleck+.045*p.run+.073*p.bloom
    p.dust+=scale(tide,.598,.14)*.99
    p.dust+=.34*gauss((tide-.397)/.11)
    p.chip(.73*scale(tide,.436,.187)*sat(.85+.36*p.bloom))
    s=np.maximum(abs(x-.365)-.312,abs(z-.908)-.359)
    p.dust+=.65*gauss((s+.006)/.027)
    p.chip(.69*gauss((s+.013)/.022)*sat(.63+p.bloom*.58))
    p.dust+=.129*sat(.57+p.bloom*.566+p.run*.44)
    for x0,z0,radius,h,weight in (
            (.116,.649,.026,.112,.50),(.614,1.163,.018,.148,.63),
            (.614,.649,.013,.254,.72),(.059,.72,.029,.263,.7),
            (.044,1.076,.036,.212,.49),(.62,.89,.031,.173,.53)):
        p.run_from(x0,z0,h,radius,weight,p.rng.uniform(-.011,.016))
    for j in range(3):
        u=-.087+j*.226
        p.run_from(.36+.996*u-.092*(.47-.092*u),.93+.47,
                   p.rng.uniform(.24,.68),p.rng.uniform(.019,.044),p.rng.uniform(.45,.92))
    # Arc beneath the handle, some bare metal just inside the sweep.
    r=np.hypot(x-.598,z-.91)
    along=scale(x,.51,.453)*scale(z,.71,.817)*scale(z,1.038,.979)
    p.wear+=gauss((r-.125+.002*p.fleck)/.013)*along*sat(.48+.54*p.fleck)
    p.dust+=gauss((r-.145)/.036)*along*.46
    p.ding(.29,.727,.047,.026,-.227,.41)
    p.drag((.273,.745),(.351,.718),.004,.92)
    p.drag((.325,.677),(.231,.733),.0032,.84)
    # The X axis is tipped back by 0.092 rad on the common footing.
    def wall(g,x,y,z):
        # Continue around the corner of the cambered plinth instead of
        # stretching one column of the mask across the entire end face.
        folded=g.mul(g.remap(x,.564,.632),g.remap(y,-.571,.57,0.,-1.13))
        return (g.add(folded,g.add(.36,g.add(g.mul(x,.99577),g.mul(z,-.09187)))),
                g.add(.93,g.add(g.mul(z,.99577),g.mul(x,.09187))))
    p.finish([foot],'Salt sill '+str(i),wall,(.93,.901,.883,1.),.19)
    for ob in mast.children:
        if ob.name.startswith('Pad.M.Cabinet') and ob.location.y<0:
            p.finish([ob],'Bay access '+str(i),lambda g,x,y,z:(g.add(x,.365),g.add(z,.908)),
                      (.861,.856,.826,1.))
    if i!=1:return
    vent=bpy.data.objects['DECK_Vent_cover_1']
    m=next(j for j,s in enumerate(vent.material_slots) if s.material.name.startswith('DECK_Drain panel'))
    p=Pressing(4919,1.4,(0.,0.),496)
    y,z=p.x,p.z
    s=np.maximum(abs(y)-.425,abs(z-.015)-.506)
    p.dust+=.73*gauss(s/.03)+.39*gauss((z+.034)/.04)*scale(abs(y),.343,.299)
    p.dust+=sat(.24-.38*p.bloom)*scale(z,.46,-.49)
    p.chip(.85*gauss((abs(y)-.314)/.036)*scale(z,-.08,.21)*sat(.53+.73*p.bloom))
    for sign in (-1,1):
        for j in range(3):
            p.run_from(sign*.386,.471-.456*j,p.rng.uniform(.093,.256),.017,p.rng.uniform(.38,.72))
        p.run_from(sign*.298,.001,.371 if sign==1 else .296,.034,.84)
    for y0,h in ((-.179,.21),(-.233,.166),(-.137,.245)):
        p.run_from(y0,-.26,h,.021,.94)
    p.dust+=gauss((np.hypot(y+.188,z+.273)-.062)/.062)*.47
    p.finish([vent],'Sluice panel',lambda g,x,y,z:(y,z),slot=m)

def gasket(d,k,par,title,pts):
    """Packing squeeze varies between the pressure points of a bolted seal."""
    rnd=random.Random(13782+len(title))
    path=[]
    for p,q in zip(pts,pts[1:]+pts[:1]):
        p,q=Vector(p),Vector(q)
        for j in range(7):
            v=p.lerp(q,j/7.)
            v+=Vector((rnd.uniform(-.0024,.0024),rnd.uniform(-.002,.002),rnd.uniform(-.003,.003)))
            path.append(v)
    ob=d.line(k,par,title,path,.009,d.SEAL,True)
    ob.data.bevel_resolution=0
    ob.data.splines[0].points.foreach_set('radius',[rnd.uniform(.69,1.41) for v in path])
    return ob

def cabinet(d,k,mast,i):
    # Dark pressure seals squeezed past the corners and a bent stainless
    # lifting bail with swivel pins. The seal sits on the existing flange.
    gasket(d,k,mast,'Door packing '+str(i),[(.047,-.604,.546),(.683,-.604,.546),
           (.683,-.604,1.27),(.047,-.604,1.27)])
    if i!=1:return
    foot=d.child(mast,'Mast footing')
    gasket(d,k,foot,'Air gasket',[(.651,-.43,-.497),(.651,.43,-.497),
           (.651,.43,.524),(.651,-.43,.524)])
    w=d.Work(mast,'Lock_and_bail')
    # Bail seats, standoffs, pins. Leading edge sits proud by 38 mm.
    for x in (.196,.433):
        w.box((x,-.628,1.152),(.061,.019,.102),d.CAST)
        w.box((x,-.65,1.154),(.038,.042,.050),d.EDGE)
        w.cyl((x-.031,-.665,1.156),(x+.031,-.665,1.156),.018,d.BUFF,12)
        for h in (-.036,.036):
            w.cyl((x,-.636,1.152+h),(x,-.648,1.152+h),.012,d.EDGE,6,x+h)
    path=[(.196,-.665,1.156),(.196,-.687,1.102),(.213,-.691,1.066),
           (.397,-.691,1.064),(.429,-.687,1.085),(.433,-.665,1.156)]
    d.line(k,mast,'Bail',d.soften_path(path,.06,3),.0125,d.BUFF)
    # Safety tab hangs vertically, split ring goes through lug and handle.
    w.plate([(.458,.936),(.471,.941),(.484,.934),(.494,.86),(.479,.835),
             (.455,.84),(.448,.857)],-.678,.015,d.STEEL)
    w.box((.474,-.651,.861),(.052,.064,.042),d.CAST)
    w.cyl((.471,-.676,.861),(.471,-.703,.861),.015,d.BOLT,10)
    path=[(.471+.009*cos(a*tau/14),-.697+.034*cos(a*tau/14),.823+.038*sin(a*tau/14))
          for a in range(14)]
    d.line(k,mast,'Latch ring',path,.0055,d.BUFF,True)
    # A shed lip with an offset end catches the backlight. Keep it well
    # below the route of the braided lead, with room to lift the panel.
    for x in (.057,.607):
        w.plate([(x-.017,1.279),(x-.012,1.332),(x+.032,1.342),(x+.047,1.275)],
                -.631,.024,d.EDGE)
        w.stud((x+.01,-.641,1.309),-d.SIDE,.013,d.STEEL,.66)
    w.box((.671,-.656,.901),(.022,.036,.084),d.EDGE)
    # Reinforced edge bedded on the old plate, one part newer.
    w.box((.336,-.619,.559),(.462,.022,.025),d.HEAT)
    for x in (.122,.534):
        w.cyl((x,-.628,.557),(x,-.639,.557),.015,d.BUFF,6,x)
    w.finish(.0021)
    w=d.Work(foot,'Screen_hardware')
    # Alternate zinc cap in the upper row, dark milled socket in its end.
    q=Vector((.139,-.61,.47-.139*.092))
    w.cyl(q,q-.015*d.SIDE,.056,d.EDGE,12)
    w.cyl(q-.012*d.SIDE,q-.029*d.SIDE,.047,d.BUFF,6,.23)
    w.cyl(q-.027*d.SIDE,q-.032*d.SIDE,.021,d.SEAL,6,.23)
    for sign in (-1,1):
        for z in (-.008,.385):
            p=Vector((.739,.317*sign,z))
            w.cyl(p,p+.009*d.FWD,.014,d.STEEL,6,.16+z)
        w.box((.711,.291*sign,-.017),(.062,.05,.03),d.CAST)
    w.box((.72,.006,.412),(.068,.685,.018),d.EDGE,d.rot(.06,'Y'))
    # Lower breather is clipped differently from the large vent above.
    # Small slotted screw, shim and clip across two bent slat ends.
    w.box((.747,.263,.098),(.021,.036,.166),d.EDGE,d.rot(.04,'X'))
    for h in (.034,.159):
        w.cyl((.753,.263,h),(.765,.263,h),.011,d.BUFF,8)
    w.box((.745,-.096,.145),(.009,.427,.009),d.EDGE,d.rot(-.008,'X'))
    # Split keeper across the drain plug and heel fitting on the vent box.
    for y in (-.299,-.069):
        w.box((.706,y,-.189),(.071,.018,.052),d.CAST)
        w.cyl((.733,y,-.2),(.757,y,-.2),.015,d.BUFF,6)
    w.box((.698,.248,-.437),(.043,.149,.079),d.CAST)
    for y in (.206,.285):
        w.cyl((.714,y,-.435),(.732,y,-.435),.021,d.EDGE,6,y*2)
    w.finish(.0024)

def gussets(d,k,anchor):
    """Two lapped ribs on the outboard end of the pressure chest. Returns
    on the diagonal meet the vertical wall and the block at the heel."""
    w=d.Work(anchor,'Heel_clips')
    rand=random.Random(1804)
    axis=Vector((.769,0,-1.049))
    face=Vector((-axis.z,0,axis.x)).normalized()
    rot=d.rot(math.atan2(-axis.z,axis.x),'Y')
    for hand in (-1,1):
        a=Vector((8.721,hand*.417,1.491))
        for t in (.132,.66,.827):
            p=a+axis*t
            w.cyl(p-.005*face,p+.007*face,.037,d.WEB,12)
            w.cyl(p+.006*face,p+.026*face,.026,d.CAST if t==.66 else d.EDGE,6,rand.random())
        # Plugs at the heel and a rough weld on the cap at the high end.
        for t in (-1,1):
            y=hand*.417+t*.09
            strip=d.bead(k,anchor,'Chest joint',(8.749,y,1.375),(8.75,y,1.451),
                         .011,d.EDGE,.018)
            strip.data.bevel_resolution=0
        p=a+axis*.063
        w.box(p,(.068,.192,.012),d.PLATE,rot)
        w.box((9.471,hand*.419,.345),(.047,.221,.037),d.EDGE)
    # A blocked inspection port and a spring through the keeper of the
    # hatch. Shoulder and handle from the main casting are unchanged.
    w.cyl((8.314,.818,1.038),(8.314,.829,1.038),.022,d.EDGE,10)
    w.box((8.315,.829,1.038),(.01,.003,.032),d.SEAL,d.rot(-.2,'Y'))
    w.box((8.119,.741,1.003),(.06,.071,.089),d.CAST)
    w.cyl((8.122,.757,.994),(8.122,.79,.994),.026,d.EDGE,10)
    w.cyl((8.122,.79,.994),(8.122,.799,.994),.015,d.WEB,10)
    q=[(8.12+.034*cos(tau*j/15),.798+.009*cos(tau*j/15),.95+.045*sin(tau*j/15)) for j in range(15)]
    ring=d.line(k,anchor,'Spring catch',q,.005,d.BUFF,True)
    ring.data.bevel_resolution=0
    for x in (7.874,8.186):
        w.cyl((x,.727,1.226),(x,.732,1.226),.017,d.EDGE,8)
        w.box((x,.732,1.226),(.019,.002,.005),d.WEB,d.rot(9*x,'Y'))
    for j,x in enumerate(d.STUD_X):
        q=Vector((x,.795,.446))
        h=(.009,.025,.002,.004,.014,.018,.004)[j]
        w.cyl(q-.005*d.UP,q+h*d.UP,.0371,d.BUFF if j==4 else d.STEEL,14)
        if h>.01:
            w.cyl(q+.005*d.UP,q+.009*d.UP,.0387,d.EDGE,14)
        # Wrench bruises and a little scale alongside the stud.
        if j in (0,2,4):
            w.cyl(q+h*d.UP,q+(h+.002)*d.UP,.012,d.OIL,10)
        p=q-.135*d.UP
        w.cyl(p,p+.006*d.UP,.073,d.RUST if j in (0,3,5) else d.CAST,12)
    w.finish(.0026)

def liner_scars(d,k,par,north):
    # The discolouration runs through the whole thickness of the lap.
    # Its position distinguishes five joins in the plates in the near
    # quarter of the opening. Three have a repair at the outboard toe.
    w=d.Work(par,'Liner_repairs_'+str(int(north)))
    rand=random.Random(622+north)
    for a,length,patch in ([(2.25,.11,True),(3.169,.087,False),(5.526,.185,True)] if north
                            else [(-4.365,.155,True),(-5.853,.101,False)]):
        p=Vector((d.H+.240,a,.0323))
        w.box(p,(.134,length,.004),d.PLATE,d.rot(rand.uniform(-.05,.05)))
        # Butt joint, two bevels pressed right up to each other with a
        # dark line of oxide where they have started to separate.
        w.box(p+.003*d.UP,(.159,.018,.007),d.SEAL)
        w.box(p+.004*d.UP+.015*d.SIDE,(.155,.014,.009),d.EDGE)
        w.box(p+.004*d.UP-.016*d.SIDE,(.154,.016,.008),d.CAST)
        if patch:
            d.bead(k,par,'Dark inlay',(d.H+.318,a-.115,.014),
                   (d.H+.326,a+.152,.014),.016,d.SEAL,.021)
            d.bead(k,par,'Relapped weld',(d.H+.331,a-.084,.007),
                   (d.H+.337,a+.112,.006),.008,d.EDGE,.024)
            for s in (-1,1):
                q=p+s*d.SIDE*(length*.5-.002)
                w.cyl(q,q+d.UP*.009,.024,d.CAST,10)
                w.cyl(q+.008*d.UP,q+.025*d.UP,.018,d.BUFF,6,rand.random())
    w.finish(.0017)

def hood_roll(d,k,mast):
    """Contact beneath the clamping bands and the hot folded margin of the
    nearer drum. Develop the arched sheet at its physical bend radius."""
    crown=d.child(mast,'Mast hood')
    roll=d.child(crown,'Hood crown')
    p=Pressing(5271,2.31,(0,.515),688)
    y,arc=p.x,p.z
    tool=np.abs(y)
    p.dust+=.18*sat(arc+.45)*sat(.68+.54*p.bloom+.54*p.run)
    p.dust+=.48*gauss((arc-1.542+.008*p.fleck)/.035)
    p.dust+=.53*gauss((tool-.578+.004*p.fleck)/.029)
    p.chip(.75*gauss((tool-.577)/.047)*sat(.61+.53*p.bloom))
    p.chip(.68*gauss((arc-1.505)/.086)*sat(.61+.45*p.bloom))
    for sign in (-1,1):
        for a in (38,61,84):
            # Dirt deposited on the band and carried over the nose.
            p.run_from(.575*sign,.832*radians(a),p.rng.uniform(.09,.19),.022,.53)
        p.chip(.66*gauss((y-.418*sign)/.137)*gauss((arc-1.49)/.145)*sat(.81+.38*p.bloom))
    p.ding(-.413,1.339,.088,.031,-.15,.53)
    p.ding(.276,1.213,.137,.063,.36,.74)
    p.drag((-.508,1.34),(-.397,1.31),.005,.69)
    p.drag((.256,1.176),(.305,1.215),.004,.7)
    p.finish([roll],'Folded lid',lambda g,x,y,z:(y,g.mul(g.scalar('ARCTAN2',x,z),.832)),
             (.974,.973,.961,1.),.13)
    # Turn under the tab at the lower end of the band. The folded tongue
    # has a slightly different set on each side of the crown.
    w=d.Work(crown,'Band_tongues')
    for side in (-1,1):
        h=-.057+.009*side
        w.box((.83,.58*side,h),(.026,.055,.116),d.EDGE,d.rot(.11,'Y'))
        p0=Vector((.846,.58*side,h+.017))
        w.cyl(p0-.009*d.FWD,p0+.01*d.FWD,.017,d.CAST,6,.27+.41*side)
    w.finish(.002)

def casting_wash(d,anchor):
    # Dry rubbed trough on the pressure chest where the broad land takes
    # sky. Leave the original machined area at the top of the anvil alone.
    block=d.child(anchor,'Anvil')
    g=skin.Skin(block.material_slots[0].material,'Cast land')
    c=g.new('SeparateXYZ')
    g.link(g.local,c.inputs[0])
    x,y,z=c.outputs
    band=g.mul(g.remap(x,7.55,7.98),g.remap(z,1.26,1.84))
    edge=g.remap(g.scalar('ABSOLUTE',y),.11,.32,.15,.94)
    stroke=g.noise(g.vec('MULTIPLY',g.local,(4.,21.,2.)),1.7,3,.55)
    small=g.noise(g.local,36.,4,.6)
    color=g.get('Base Color')
    dark=g.mul(g.mul(g.remap(stroke,.23,.64,.98,.15),edge),band)
    g.link(g.mix(dark,color,(.48,.34,.26,1),'MULTIPLY'),g.bs['Base Color'])
    g.link(g.add(g.get('Roughness'),g.mul(dark,.135)),g.bs['Roughness'])
    g.link(g.bump(small,g.mul(band,.57),.0018,g.get('Normal')),g.bs['Normal'])
    g.bind(block)
