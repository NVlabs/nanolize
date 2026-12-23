"""Surface shop for the two ferrules, in unrolled millimetres.

A single packed image holds the effects of several operations on reflectivity,
gloss and relief. Keep this register in the part's space. Witnesses left by
one part on another are laid out on the same pitch as the actual fittings.
The fine finish itself is a mix of photographed metal and the turned grain.
"""
import math, random
import numpy as np
import bpy

UV='SEAL_Work'
PX=3.5
WIDTH=1280
HEIGHT=576
PAD=507
LM=246
CM=407
PITCH=512*math.pi/180

class Surface:
    def __init__(self):
        self.rng=random.Random(44521)
        self.g=np.random.default_rng(625)
        self.h,self.w=int(HEIGHT*PX),int(WIDTH*PX)
        self.paint=np.full((self.h,self.w,4),.5,'f')
        self.paint[:,:,3]=1
        self.station=LM
        self.x=np.arange(self.w,dtype='f')/PX-WIDTH/2
        self.y=np.arange(self.h,dtype='f')/PX

    def field(self,sx,sy):
        # Two axes are independent. This can describe long tool passes,
        # orange peel, or a mixture. Linear reconstruction in strips.
        a,b=int(self.w/(sx*PX))+2,int(self.h/(sy*PX))+2
        x=np.arange(self.w,dtype='f')/(sx*PX)
        y=np.arange(self.h,dtype='f')/(sy*PX)
        nx=x.astype('i')
        ny=y.astype('i')
        u=(x-nx).astype('f')
        v=(y-ny).astype('f')[:,None]
        noise=self.g.standard_normal((b,a),dtype='f')
        buf=noise[:,nx]*(1-u)+noise[:,nx+1]*u
        return buf[ny]*(1-v)+buf[ny+1]*v

    def lay(self,view,t,vals):
        for j,q in enumerate(vals):
            if q: view[:,:,j]+=q*t

    def area(self,x,y,w,h):
        y+=self.station
        left=max(0,int((x-w+WIDTH/2)*PX))
        right=max(0,int((x+w+WIDTH/2)*PX)+1)
        top=max(0,int((y-h)*PX))
        end=max(0,int((y+h)*PX)+1)
        return self.paint[top:end,left:right],self.x[None,left:right]-x,self.y[top:end,None]-y

    def patch(self,x,y,w,h,vals,angle=0,hard=1.55):
        c,s=math.cos(angle),math.sin(angle)
        v,dx,dy=self.area(x,y,abs(w*c)+abs(h*s),abs(w*s)+abs(h*c))
        t=np.maximum(0,1-((dx*c+dy*s)/w)**2-((dy*c-dx*s)/h)**2)**hard
        self.lay(v,t,vals)

    def swipe(self,x,y,length,span,tilt,bow,vals):
        # A tapering, swept segment. Width changes as the edge lifts out.
        c,s=math.cos(tilt),math.sin(tilt)
        h=span+abs(bow)+1
        v,dx,dy=self.area(x,y,abs(c)*length*.5+abs(s)*h,abs(s)*length*.5+abs(c)*h)
        u=(dx*c+dy*s)*(2/length)
        d=(dy*c-dx*s)-bow*(u*u-.34)
        f=np.maximum(0,1-u*u)**.52
        t=np.maximum(0,1-np.abs(d)/(span*f+.11))
        t*=np.minimum(f*3,1)
        self.lay(v,t,vals)

    def ring(self,x,y,r,width,vals,a=0,arc=math.pi):
        v,u,w=self.area(x,y,r+width+1,r+width+1)
        t=np.maximum(0,1-np.abs(np.hypot(u,w)-r)/width)
        if arc<math.pi:
            t*=np.clip((np.cos(np.arctan2(w,u)-a)-math.cos(arc))*9,0,1)
        self.lay(v,t,vals)

    def brushed(self):
        # The fast cutter passes were not all at the same pressure. The
        # gauge at the edge of the ferrule is finer than on the extrusion.
        lay=lambda t,v: self.lay(self.paint,t,v)
        lay(self.field(36,24),(.034,.039,0))
        lay(self.field(13,6),(.022,.025,.020))
        lay(self.field(2.4,1.8),(.019,.013,.025))
        lay(self.field(47,1.24),(.014,.012,.012))
        lay(self.field(12,.43),(.012,.024,.019))
        lay(self.g.standard_normal((self.h,self.w),dtype='f'),(.012,.013,.015))

    def contacts(self):
        rng=self.rng
        un=rng.uniform
        # Ground paths along two different faces, offset from the adjacent
        # ring. The short cross marks are on the chamfers, never on a seal.
        for self.station in (LM,CM):
            for k in range(27):
                z=rng.choice([-5.,-22.,-30.,-34.,-40.,-49.,-63.]) if self.station==LM else rng.choice([-6.,-11.,-21.,-29.,-32.,-62.,-89.])
                x=un(-506,440)
                z+=un(-1.9,1.9)
                p=un(.15,.47)
                l=un(27,148)
                a=un(-.016,.014)
                d=un(-.43,.36)
                self.swipe(x,z,l,p,a,d,(-un(.13,.35),un(-.24,.11),-un(.13,.34)))
                self.swipe(x-2,z+.34,l*.87,p*.72,a,d,(.16,-.21,.12))
            for k in range(6):
                x=((-362,-202,-119,-62,43,284) if self.station==LM else (363,203,118,60,-46,-285))[k]
                self.swipe(x,-1,un(6,15),un(.38,1.26),1.53,.18,(-.19,-.21,-.14))
                self.swipe(x+.63,-1,10,.33,1.51,.19,(.15,-.18,.14))
            # Lightly burnished strips inside each ring's turned edge.
            for z in (-1.05,-4,-7.3,-19.4,-21.7,-28.1,-35.8,-53.9,-57.3):
                self.swipe(un(-150,130),z,un(585,1120),un(.19,.61),0,0,(.085,-.13,.036))
        # Polished spot around the two visible spanner holes.
        self.station=LM
        for x in (15*PITCH,-45*PITCH):
            self.ring(x,-33,5.45,1.7,(-.2,.08,-.18))
            self.ring(x,-33,6.9,.65,(.22,-.25,.22),.18,2.1)
            self.ring(x,-33,7.45,.36,(-.25,-.2,-.23),4.,1.9)
        self.station=CM
        for a in (-15,15,45,75):
            for off in (-2.34375,2.34375):
                x=(a+off-30)*PITCH
                self.ring(x,-75.5,7.8,2.9,(-.22,.14,-.21))
                self.ring(x,-75.5,8.8,.63,(.24,-.25,.12),un(0,6),un(1.3,2.4))
                self.ring(x,-75.5,9.68,.35,(-.22,-.12,-.28),un(0,6),un(.35,1.9))

    def sleeve(self):
        self.station=LM
        un=self.rng.uniform
        # Pull-down at the shim, a trace of dark compound next to the foot.
        v,u,w=self.area(0,-144,73,59)
        d=np.hypot(np.maximum(np.abs(u)*.95-47,0),np.maximum(np.abs(w)-34,0))-14.
        self.lay(v,np.clip(1-d*.098,0,1)**2,(-.24,.19,-.24))
        self.lay(v,np.maximum(0,1-np.abs(d-1.21)/.83),(-.16,.13,-.13))
        # The lap, its three slotted screws, and their short driver burns.
        x0=23.5*PITCH
        for z in (-207,-151.3,-104):
            x=x0+512/486*(12+.012*(z+150)+.16*math.sin(.077*z))
            self.patch(x,z,13,12,(-.25,.15,-.14))
            self.ring(x,z,7.18,1.71,(-.26,.08,-.24))
            self.ring(x,z,8.54,.42,(.34,-.34,.14),un(0,6),2.2)
            self.ring(x,z,9.54,.3,(-.31,-.16,-.11),un(0,6),1.3)
        for x in [x0+(a*512/486) for a in (94,269,-95.4,-286.4,-494.4)]:
            self.patch(x,-205,12,11,(-.18,.16,-.11))
            self.ring(x,-205,5.25,1.18,(-.23,.17,-.24))
            self.ring(x,-205,6.13,.35,(.27,-.12,.17),un(-1,1),1.68)
        self.swipe(x0,-152,135,2.11,1.557,.24,(-.26,.24,-.32))
        self.swipe(x0+2,-152,136,1.35,1.56,.26,(.15,-.14,.29))
        # Short groups of radial strokes where the pad was cleaned up
        # around the clamp and spot-drilled lap before the bolts went in.
        for x,z,theta in [(-148,-154,-.38),(79,-134,-.75),(206,-166,1.16),
                          (-76,-189,.85),(118,-197,-.26),(3,-98,.12),
                          (-263,-157,-.05),(188,-106,.24)]:
            self.patch(x,z,un(19,46),un(6,15),(-.092,-.128,-.02),theta)
            for i in range(self.rng.randrange(6,19)):
                shift=un(-5.,5.)
                self.swipe(x-shift*math.sin(theta)+un(-4,4),z+shift*math.cos(theta),un(4,44),
                    un(.08,.35),theta+un(-.09,.09),un(-.4,.9),
                    (un(-.28,.1),un(-.18,.07),un(-.19,.05)))
        for x,z,angle in [(87,-174,-.11),(-110,-158,1.33),(131,-133,.71),(-291,-127,-.17)]:
            for i in range(4):
                self.ring(x,z,22+un(0,4),un(.17,.39),(-.162,-.123,-.172),angle,un(.21,.84))

    def forgings(self):
        # Parts at the front of the tab. Pack these four times larger
        # than the ferrule so the die, wrench flats and seats have their
        # own fine structure. A worn circle sits just outside the sockets.
        self.station=PAD
        un=self.rng.uniform
        for sign in (-1,1):
            x=sign*31.
            y=-3.
            self.patch(x,y,23,22,(-.11,.06,-.1))
            for r,w,q in [(17.98,1.02,-.44),(18.86,.57,.3),(19.73,.32,-.28),(20.13,.12,.21)]:
                self.ring(x,y,r,w,(q,-.13,q*.68))
            for i in range(25):
                self.ring(x,y,un(18.1,24),un(.12,.63),
                          (un(-.36,.21),-.14,un(-.21,.18)),un(0,6.28),un(.24,1.23))
            for i in range(17):
                self.swipe(x+un(-13,14),y+un(-23,22),un(8,22),un(.27,.64),.33*sign+.07*un(-1,1),
                           .16,(un(-.18,.2),un(-.22,.08),-.13))
        for x in (-140,140,305,-305):
            self.patch(x,0,37,36,(-.14,.04,-.06),0,.4)
            for r,w,d in [(4,1.22,-.43),(6.1,.55,.16),(9.66,.38,.18),
                          (24.1,.62,-.31),(26.,.49,.28),(37.6,1.53,-.37),
                          (43,1.03,-.24),(46.3,.81,.31)]:
                self.ring(x,0,r,w,(d,-.15,d*.63))
            for j in range(47):
                self.ring(x,0,un(10,47),un(.2,1.34),(un(-.41,.21),un(-.23,.18),un(-.33,.27)),
                          un(0,6.28),un(.19,1.14))
            for j in range(9):
                a=un(0,math.tau)
                for i in range(5):
                    r=un(15,38)
                    self.swipe(x+r*math.cos(a),r*math.sin(a),un(3,16),un(.24,.82),a+.47,.24,
                               (un(-.4,.17),un(-.23,.19),un(-.34,.17)))

    def elastomers(self):
        # The elastomer is rubbed grey in the groove. Its mould seam has
        # the same high points on opposite sides of the splice.
        un=self.rng.uniform
        for self.station,z,xc in [(LM,-82.83,115),(CM,-48.21,24)]:
            for i in range(22):
                x=un(-447,495)
                self.swipe(x,z+un(-1.35,1.38),un(26,197),un(.17,.62),.001,.11,
                           (un(-.1,.27),un(-.23,.04),.16))
            for x in (xc-4,xc+9,xc+47,-208):
                self.patch(x,z,un(6,22),6,(.21,-.25,-.12),.14)
        self.station=CM
        for y in (-106.7,-96.17):
            self.swipe(0,y,1350,1.44,0,.16,(-.13,.09,.22))
        # Small fan creases in foil. A few pressure lines end at the
        # turned-in edge. Break the reflection across folds, never the lip.
        for x in (-384,-297,-138,-82,-54,38,67,117,181,258,295,382):
            a=un(1,2)
            for i in range(self.rng.randint(2,7)):
                self.swipe(x+un(-4,4),un(-105,-99),un(3,9),un(.29,.73),a+un(-.31,.26),.43,
                           (un(-.15,.099),un(-.21,.24),un(-.38,.4)))

    def wipe(self):
        # Measured wipe texture, taken only through the cleaning passes.
        # The two large ones follow the sleeve diagonally. Crimping, tool
        # and pressure marks remain in register with the real assemblies.
        import assets
        src=bpy.data.images.load(assets.path('acg_surfaceimperfections003','opacity'),check_existing=False)
        src.name='SEAL_Cleaning pass'
        src.colorspace_settings.name='Non-Color'
        p=np.empty(len(src.pixels),'f')
        src.pixels.foreach_get(p)
        im=p[::4].reshape(src.size[1],src.size[0])
        bpy.data.images.remove(src)
        un=self.rng.uniform
        def pass_at(x,y,a,b,angle,strength):
            v,u,w=self.area(x,y,a+b,a+b)
            c,s=math.cos(angle),math.sin(angle)
            i=u*c+w*s
            j=-u*s+w*c
            d=(i/a)**2+(j/b)**2
            mask=np.minimum(1.,np.maximum(0.,1.-d)*2.5)**1.4
            j+=np.sin(.043*i)*2+.012*i
            index=((un(0,2040)+i*4.7).astype('i')%2048,(un(0,2040)+j*5.3).astype('i')%2048)
            f=(im[index]-.134)*strength
            self.lay(v,mask*f,(-.94,.99,.244))
        self.station=LM
        for x,y,a,b,theta,power in ((127,-149,91,39,-.49,1.55),(-212,-168,89,42,-.26,.97),
                                     (68,-129,37,17,.82,1.27),(89,-196,69,15,.12,1.32),
                                     (140,-34,90,14,.006,1.33),(-260,-27,96,16,.019,1.08),
                                     (-390,-33,40,20,.17,1.18)):
            pass_at(x,y,a,b,theta,power)
        # Silver bright where the terminal's insulating coat has been
        # removed, dark on the underside of each lock washer.
        for x,y in ((-29.4*PITCH,-165.4),(-23.87*PITCH,-33.8)):
            self.patch(x,y,19.5,17,(-.25,.1,-.11))
            self.ring(x,y,11.51,1.8,(-.45,.22,-.22))
            self.ring(x,y,12.71,.53,(.22,-.42,.17),1.46,2.48)
            for k in range(8):
                self.ring(x,y,un(12,15.53),un(.19,.48),(-.31,-.21,-.28),un(0,6),un(.29,.89))
        # Sleeve lap has a faint darker streak on the exposed edge.
        self.swipe(211,-156,149,1.67,1.55,.37,(-.32,.29,-.25))
        self.swipe(209.83,-158,122,.67,1.56,.27,(-.43,.19,.12))
        self.station=CM
        pass_at(161,-70,88,19,.083,.82)
        pass_at(-98,-72,78,18,-.12,1.13)
        pass_at(322,-24,140,17,-.032,.98)
        # Shorter strokes running out at the side of the barrels. The
        # brushed direction survives foreshortening into the silhouette.
        for ship,z,x0,side in [(LM,-33,-470,-1),(CM,-26,465,1)]:
            self.station=ship
            pass_at(x0,z,80,10,.045,1.12)
            pass_at(x0+102*side,z-1.7,61,16,-.08,1.12)
            for i in range(17):
                x=x0+side*un(-34,112)
                h=z+un(-6.,6.)
                self.swipe(x,h,un(18,75),un(.23,.61),.005,.27,
                           (un(-.27,.071),un(-.187,.094),un(-.142,.16)))
        # Soft set of the elastomer where the band was tensioned. One
        # pale scuff on the flash, with a narrower polished shoulder.
        self.station=CM
        for x in (-81,116,259,438):
            self.patch(x,-47,un(9,20),6.4,(.18,-.199,-.18))
            self.swipe(x,-48.22,un(31,71),.46,.006,.08,(.33,-.37,.22))
            self.swipe(x-4.3,-44.16,un(32,59),.68,.03,-.33,(-.26,-.29,.33))
        self.station=PAD
        pass_at(-5,8,53,32,.59,.62)

    def bake(self):
        self.brushed()
        self.contacts()
        self.sleeve()
        self.forgings()
        self.elastomers()
        self.wipe()
        # Neutral texels for smaller fittings sharing a material.
        self.paint[[0,-1],:,:3]=.5
        self.paint[:,[0,-1],:3]=.5
        img=bpy.data.images.new('SEAL_Turning and fit',width=self.w,height=self.h,alpha=False)
        img.colorspace_settings.name='Non-Color'
        np.clip(self.paint,0,1,out=self.paint)
        img.pixels.foreach_set(self.paint.ravel())
        img.update()
        img.pack()
        return img


def register(o,lm):
    # Project only the cylindrical surfaces under the cutter. The radiused
    # corner next to each land is unfolded onto a short return at its edge.
    mesh=o.data
    coords=np.empty(len(mesh.vertices)*3,'f')
    mesh.vertices.foreach_get('co',coords)
    x,y,z=coords.reshape(-1,3).T*1000.
    a=np.arctan2(y,x)-math.radians(-150 if lm else 30)
    # Keep full resolution for the face-on sector and reduce samples
    # gradually at grazing angles. Carry texture past the silhouette.
    d=np.arctan2(np.sin(a),np.cos(a))*512
    excess=np.maximum(0,np.abs(d)-422)
    u=.5+np.sign(d)*(np.minimum(np.abs(d),422)+np.log1p(excess*.0059)/.0059)/WIDTH
    r=np.hypot(x,y)
    t=np.where((z>-8.2)&(r<=518),np.minimum(32,518-r),0)
    v=np.clip((z+t+(LM if lm else CM))/HEIGHT,0,1)
    v=np.where(z<(-246. if lm else -134.),0,v)
    # Inner bore has its own grain. No transfer of external tool marks.

    inds=np.empty(len(mesh.loops),'i')
    mesh.loops.foreach_get('vertex_index',inds)
    uv=np.column_stack((u,v))[inds]
    # The back meridian falls outside the marked sector. Avoid stretching
    # the texture through that last quad.
    starts=np.empty(len(mesh.polygons),'i')
    mesh.polygons.foreach_get('loop_start',starts)
    wrap=np.abs(uv[:,0]-np.repeat(uv[starts,0],np.diff(starts,append=len(inds))))>.96
    period=2*(422+math.log1p((math.pi*512-422)*.0059)/.0059)/WIDTH
    uv[wrap,0]+=np.where(uv[wrap,0]<0,period,-period)
    inner=np.repeat(np.maximum.reduceat(r[inds],starts)<473.,np.diff(starts,append=len(inds)))
    uv[inner]=0
    mesh.uv_layers.new(name=UV,do_init=False).data.foreach_set('uv',uv.ravel())


def local(o,center,scale):
    mesh=o.data
    if mesh.uv_layers.get(UV):
        return
    co=np.empty(len(mesh.vertices)*3,'f')
    mesh.vertices.foreach_get('co',co)
    x,y,z=co.reshape(-1,3).T*(1000.*scale)
    uv=np.column_stack((.5+(x+center)/WIDTH,(y+PAD)/HEIGHT))
    idx=np.empty(len(mesh.loops),'i')
    mesh.loops.foreach_get('vertex_index',idx)
    mesh.uv_layers.new(name=UV,do_init=False).data.foreach_set('uv',uv[idx].ravel())


def finish(s):
    import base
    img=Surface().bake()
    for name in ('LM_Tunnel sleeve','LM_Ring lip','LM_Dock rim','LM_Tunnel seal',
                 'CSM_Docking collar','CSM_Tunnel seal.001','CSM_Tunnel seal.002'):
        register(base.obj('SEAL_'+name),name.startswith('LM'))
    local(base.obj('SEAL_LM_Tunnel tab'),0,1)
    for i,x in enumerate((140,-140,305,-305)):
        local(base.obj('SEAL_LM_Latch.%03d'%(4+i)),x,3.)
    for key in ('rosin','honey','rub','alloy','bolt','ring','die','shine','neck','rim','cm','edge','shoulder','boot','seal','copper','amber','dull','land'):
        mat=s[key]
        nt=mat.node_tree
        bs=nt.nodes['Principled BSDF']
        link=nt.links.new
        def add(name,x,y):
            n=nt.nodes.new('ShaderNode'+name)
            n.location=x,y
            return n
        uv=add('UVMap',-1520,1390)
        uv.uv_map=UV
        im=add('TexImage',-1260,1420)
        im.image=img
        im.extension='EXTEND'
        link(uv.outputs[0],im.inputs[0])
        sep=add('SeparateXYZ',-910,1400)
        link(im.outputs[0],sep.inputs[0])
        def deviation(i,gain,y,bias=0):
            n=add('Math',-698,y)
            n.operation='MULTIPLY_ADD'
            link(sep.outputs[i],n.inputs[0])
            n.inputs[1].default_value=gain
            n.inputs[2].default_value=bias-.5*gain
            return n.outputs[0]
        def adjust(dest,source,op='ADD',x=-406,y=1140):
            func=add('Math',x,y)
            func.operation=op
            if dest.is_linked:
                link(dest.links[0].from_socket,func.inputs[0])
            else:
                func.inputs[0].default_value=dest.default_value
            link(source,func.inputs[1])
            link(func.outputs[0],dest)
        col=bs.inputs['Base Color']
        mul=add('VectorMath',-389,1490)
        mul.operation='SCALE'
        mul.inputs[0].default_value=col.default_value[:3]
        gain=1.85 if key in ('copper','amber','cm','neck','boot','seal') else 1.55
        link(deviation(0,gain,1530,1),mul.inputs['Scale'])
        link(mul.outputs[0],col)
        adjust(bs.inputs['Roughness'],deviation(1,.69,1240))
        # Keep a single bump evaluation. Attenuate existing grain where
        # the high pressure polish has removed it.
        bump=next((n for n in nt.nodes if n.type=='BUMP'),None)
        if bump:
            adjust(bump.inputs['Height'],deviation(2,3.4 if key in ('seal','boot') else 5.1,978),x=-420,y=910)
        else:
            bump=add('Bump',-281,413)
            bump.inputs['Distance'].default_value=.000071 if key=='alloy' else .000029
            bump.inputs['Strength'].default_value=.73
            link(sep.outputs[2],bump.inputs['Height'])
            link(bump.outputs[0],bs.inputs['Normal'])


def weave():
    """Wrapped conductors laid on a flattened former in opposite helices.
    Choose the high bundle at each crossing. The individual filaments are
    finer than a pixel, the envelope of each bundle is visible."""
    import base
    n,m=1280,256
    x=np.arange(n,dtype='f')[None,:]/n
    y=np.arange(m,dtype='f')[:,None]/m
    a=8*y+36*x+.13*np.sin(41*x)
    b=8*y-36*x+.21*np.sin(30*x+.46)+.37
    def bundle(u,v):
        # A flattened pair, four strands per bundle, passing over or
        # under its neighbour at a half-pitch offset.
        c=np.cos(np.pi*u)
        q=np.sqrt(abs(c))
        h=.65*q+.35*c*np.cos(np.pi*v)
        ridge=.055*q*np.sin(8*np.pi*u)
        return h+ridge
    z=np.maximum(bundle(a,b),bundle(b,a+1))
    gleam=.32+.61*z+.023*np.sin(np.pi*2*a)*np.cos(np.pi*2*b)
    mat=base.kit('SEAL').mat('Flexible tin braid','9F9F99',.76,.35)
    rgb=np.ones((m,n,4),'f')
    rgb[:,:,0]=np.clip(gleam,0,1)
    rgb[:,:,1]=np.clip(gleam*.96,0,1)
    rgb[:,:,2]=np.clip(gleam*.87,0,1)
    im=bpy.data.images.new('SEAL_Braid crossings',width=n,height=m,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(rgb.ravel())
    im.update()
    im.pack()
    nt=mat.node_tree
    sample=nt.nodes.new('ShaderNodeTexImage')
    sample.location=-895,83
    sample.image=im
    bump=nt.nodes.new('ShaderNodeBump')
    bump.location=-315,-181
    bump.inputs['Strength'].default_value=.8
    bump.inputs['Distance'].default_value=.00044
    mult=nt.nodes.new('ShaderNodeMixRGB')
    mult.location=-373,212
    mult.blend_type='MULTIPLY'
    mult.inputs[0].default_value=1
    mult.inputs[2].default_value=(.52,.54,.55,1)
    shader=nt.nodes['Principled BSDF']
    link=nt.links.new
    link(sample.outputs[0],mult.inputs[1])
    link(sample.outputs[0],bump.inputs['Height'])
    link(mult.outputs[0],shader.inputs['Base Color'])
    link(bump.outputs[0],shader.inputs['Normal'])
    return mat
