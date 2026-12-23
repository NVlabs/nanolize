"""LM-5, from the deck to the port. All dimensions are in LM.Ascent metres.

The pressure shell, cabin and equipment arms are shared with the other
scenes. Only coverings and hardware are changed here. In particular DOCK,
the target, reflector pivots and all 16 thruster seats stay on the shared rig.

Local +Z points to Columbia. -Y is the hatch, +X the target side.
S4 looks across the forward two +X shoulders to the edge of overhead(),
the hem of guard() and the back of sb_gimbal(). For the overhead S3 specular,
start with roof.height and the 5056 sheets in alloys(). The glare shield
and antenna roots share harness endpoints. Move those together.
"""
import random
from math import sin, cos, pi, tau, exp, sqrt, atan2
from mathutils import Vector as V, Quaternion as Q, Matrix
import bpy
import base
import shared as sh

SEED = 53135403
N_BLANKETS, N_TABS, N_DOUBLES, N_PATCHES = 4, 24, 4, 16
N_HARNESSES, CLAMPS_PER_RUN, N_SPLICES = 6, 2, 4
N_QUADS, BELLS_PER_QUAD, N_RIBS, BELL_SEGMENTS = 4, 4, 8, 28
N_INDEX, N_STADIA_ARMS, DOTS_PER_ARM = 40, 4, 6
N_STITCHES, N_COVER_STATIONS = 27, 4
PINS = (.105,.48,.871)
N_GIMBAL_FINS = 7
OMNI_RISE = .345  # folded rise over its foot, both sides
N_STRESS, N_DENTS, N_MASK_LIFTS, N_LAPS, N_SKEW, N_STAINS = 6, 7, 2, 5, 3, 3
DECK = sh.LM_DECK_Z
ROOF = base.DOCK - .390
CLEAR_RADIUS = .548
RIM = CLEAR_RADIUS + .005
X, Y, Z = V((1,0,0)), V((0,1,0)), V((0,0,1))
O = (0.,0.,0.)

def basis(u,v):
    """Rotation carrying local x to u, with y in plane of u and v."""
    u = V(u).normalized()
    n = u.cross(V(v)).normalized()
    return Matrix((u,n.cross(u),n)).transposed().to_quaternion()

def lathe(k,name,parent,profile,m,n=48,loc=O,rot=O,band=None,closed=False):
    # Radius, axial station. Trace exterior upward, interior downward.
    v=[(r*cos(tau*j/n),r*sin(tau*j/n),z) for r,z in profile for j in range(n)]
    f=[]
    for i in range(len(profile) if closed else len(profile)-1):
        a,b=i*n,((i+1)%len(profile))*n
        for j in range(n):
            jj=(j+1)%n
            f.append((a+j,a+jj,b+jj,b+j))
    obj=k.mesh(name,v,f,m,parent,True)
    obj.location=loc
    k.rotate(obj,rot)
    if band:
        mats=[m]
        indices=[]
        for i in range(len(f)//n):
            mat=band.get(i,m)
            if mat not in mats:
                mats.append(mat)
                obj.data.materials.append(mat)
            indices.extend([mats.index(mat)]*n)
        obj.data.polygons.foreach_set('material_index',indices)
    return obj

def quilt(k,name,fn,nu,nv,m,par,depth=0.,lock=None):
    """Sample a hand formed sheet. A return is folded underneath on four sides."""
    v=[fn(i/nu,j/nv) for j in range(nv+1) for i in range(nu+1)]
    f=[(t,t+1,t+nu+2,t+nu+1) for j in range(nv) for i in range(nu) for t in [j*(nu+1)+i]]
    top=len(f)
    if depth:
        indices=(list(range(nu))+[j*(nu+1)+nu for j in range(nv)]+
                 [nv*(nu+1)+nu-i for i in range(nu)]+[(nv-j)*(nu+1) for j in range(nv)])
        a=len(v)
        v.extend(v[i]-V(lock)*depth for i in indices)
        f.extend((i,a+j,a+(j+1)%len(indices),indices[(j+1)%len(indices)]) for j,i in enumerate(indices))
    if depth:
        idx=(nv//2)*(nu+1)+nu//2
        if (v[idx+1]-v[idx]).cross(v[idx+nu+1]-v[idx]).dot(V(lock))<0.:
            f=[face[::-1] for face in f]
    ob=k.mesh(name,v,f,m,par,True)
    if depth:
        ob.data.polygons.foreach_set('use_smooth',[True]*top+[False]*(len(f)-top))
    return ob

def pressed(ob,nu,nv,phase,draw=1.):
    # Measured foil relief is strongest under the pressure of the brake
    # and where the cover has been worked back around the raised seam.
    values=[]
    for j in range(nv+1):
        v=j/nv
        for i in range(nu+1):
            u=i/nu
            t=min(u,v,1.-u,1.-v)
            field=sin(4*u+3*v+phase)*cos(3*v+phase)+.38*cos(11*u+7*v)
            margin=exp(-10*t)*(.63+.28*sin(15*v+8*u+phase))
            values.append(min(1.,draw*(.106+.13*abs(field)+margin)))
    # The last row of vertices is the return below the exposed face.
    att=ob.data.attributes.new('EAGLE_Pull','FLOAT','POINT')
    att.data.foreach_set('value',values+[.52]*(len(ob.data.vertices)-len(values)))
    return ob

def free_corner(k,ob,nu,nv,normal,amount):
    # The pressure-sensitive tape is in contact except for the last few
    # millimetres of its cut. The return travels with the surface.
    weights=[(i/nu)**2*(j/nv)**5 for j in range(nv+1) for i in range(nu+1)]
    ids=(list(range(nu))+[j*(nu+1)+nu for j in range(nv)]+
         [nv*(nu+1)+nu-i for i in range(nu)]+[(nv-j)*(nu+1) for j in range(nv)])
    weights.extend([weights[i] for i in ids])
    ob.shape_key_add(name='EAGLE_Pressed')
    key=ob.shape_key_add(name='EAGLE_Foil strain')
    ob.data.shape_keys.name='EAGLE_Fold'
    for pt,t in zip(key.data,weights):pt.co+=normal*(t*amount)
    k.free_edges.append(key)

def foil_motion(k):
    @base.on_shot
    def flex(sid):
        for i,key in enumerate(k.free_edges):
            keys=key.id_data
            keys.animation_data_clear()
            # No air motion. Relax the curl with heat from the Sun and
            # allow a small damped displacement at the two impulses.
            state={'S1':.09,'S2':.09,'S3':.25,'S4':.29,'S5':.64,'S6':.72}[sid]
            key.value=state
            if sid in ('S1','S6'):continue
            for f in range(0,218,2):
                t=f-35-.33*(i%3)
                a=state
                if sid in ('S2','S5') and t>0:
                    a+=(.17 if sid=='S2' else .28)*exp(-t/12)*sin((.58+.036*i)*t)
                    a+=(.15 if sid=='S2' else .08)*base.ease(t/61)
                if sid=='S3':a+=.045*base.ease((f+7)/101)
                if sid=='S4':a+=.37*base.ease((f+16-3*i)/91)
                key.value=a
                key.keyframe_insert('value',frame=f)
            base.linear(keys)
            keys.animation_data.action.name='EAGLE_Relaxation'

def contour(w,h,r,n=6):
    """Rounded rectangular opening in the xy plane."""
    return [V((sx*(w*.5-r)+r*cos((i+j/n)*pi*.5),sy*(h*.5-r)+r*sin((i+j/n)*pi*.5),0))
            for i,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))) for j in range(n+1)]

class Flight(sh._Kit):
    def __init__(self):
        super().__init__('EAGLE_Skin')
        self.collection=base.collection('EAGLE')
        self.A=base.part('LM.Ascent')
        self.rng=random.Random(SEED)
        self.free_edges=[]
        self.factory={}
        for o in self.collection.objects:
            tag=o.name.removeprefix('EAGLE_LM.')
            if tag[-3:].isdigit(): tag=tag[:-4]
            self.factory.setdefault(tag,[]).append(o)
        self.finishes()

    def rotate(self,obj,rot):
        if isinstance(rot,Q):
            obj.rotation_mode='QUATERNION'
            obj.rotation_quaternion=rot
        else:
            obj.rotation_mode='XYZ'
            obj.rotation_euler=rot
        return obj

    def omit(self,*names):
        for nm in names:
            for ob in self.factory[nm]:
                ob.hide_render=True
                ob.hide_viewport=True

    def finishes(self):
        # Keep the factory flight foil image and 2024 and 5056 hues.
        def stock(label):return bpy.data.materials['EAGLE_LM.'+label]
        self.nickel=stock('Nickel blanket')
        self.film=stock('Kapton 5mil')
        self.black=stock('Pyromark')
        self.dark=stock('Void')
        self.dural=stock('Skin 2024')
        self.white=stock('White enamel')
        self.rim=stock('Machined lip')
        self.tape=stock('Tape')
        self.straw=self.mat('5056 • chromate','BBBBA3',.46,.42,noise=9,bump=.000085)
        self.haze=self.mat('5056 • light stock','CDCDBB',.48,.41,noise=14,bump=.000094)
        self.silver=self.mat('2024 • fresh sheet','A0A6A3',.675,.355,noise=19,bump=.000079)
        self.edge=self.mat('Returned edge','858579',.58,.4,noise=21)
        self.clip=self.mat('Splice doubler','B2AFA0',.59,.354,noise=61,bump=.000056)
        self.dimple=self.mat('Set rivet','948D7E',.78,.315,noise=63,bump=.000044)
        self.white_alloy=self.mat('Burnished face','C1BCA9',.77,.235,noise=81,bump=.000029)
        self.head=self.mat('Quarter turn','746F65',.73,.29,noise=64,bump=.000021)
        self.band=self.mat('Light Cadmium','D4C7A4',.81,.265,noise=53,bump=.00006)
        self.coal=self.mat('Graphite blanket','25242A',.17,.51,noise=28,bump=.00041)
        self.braid=self.mat('Insulating braid','87776B',.45,.42,noise=160,bump=.00015)
        self.gasket=self.mat('Sealant','2B2828',.08,.53,noise=98,bump=.00015)
        self.satin=self.mat('Dead soft aluminium','9E9B91',.7,.36,noise=78,bump=.00012)
        self.honey=self.mat('Oxide overfoil','997449',.74,.34,noise=47,bump=.00027)
        self.warm=self.mat('5056 • conversion coat','AAA68E',.502,.415,noise=12,bump=.000075)
        self.cool=self.mat('5056 • pale green','B0B3A6',.49,.452,noise=13,bump=.000079)
        self.bronze=self.mat('Bronze film','95502F',.76,.30,noise=41,bump=.00028)

    def stockrod(self,ob,p,q):
        """Keep the original seat, radius and mesh, including shared instances."""
        p,q=V(p),V(q)
        ob.location=(p+q)*.5
        self.rotate(ob,(q-p).to_track_quat('Z','Y'))
        ob.scale.z=(q-p).length/(2*max(x.co.z for x in ob.data.vertices))

    def anchor(self,par,p,n,r=.009,mat=None):
        n=V(n).normalized()
        self.rod('Cup washer',p-n*.001,p+n*.0012,r*1.33,self.clip,par,12)
        self.rod('Lock head',p+n*.001,p+n*.0036,r,mat or self.head,par,8,r*.74)

def roof(k):
    """Four insulating sections tucked beneath the passive ring.
    Keep the last 18 mm open for the separate DROGUE builder."""
    k.prefix='EAGLE_Roof'
    k.omit('Roof seam','Roof lap','Roof flange')
    me=base.part('LM.Pressure core').data
    for pt in me.vertices:
        if pt.co.z > ROOF-.02: pt.co.z=ROOF-.032
    me.update()
    # An opaque blind under the funnel prevents light leaks at the interface.
    k.cyl('Tunnel seat',(0,0,ROOF-.028),.66,.015,k.gasket,k.A,n=128)
    lathe(k,'Insulation curb',k.A,[(.573,6.018),(.573,6.047),(.571,6.05),(.552,6.051),
          (.549,6.047),(.549,6.021),(.5488,6.019)],k.gasket,112,closed=True)
    # The two seam runs visible fore and aft in AS11-36-5313. Each
    # fastener pulls a different little fan into the thin alloy.
    seam=.595
    pitch=.0814
    back,front=1.058,-1.212
    rr=random.Random(SEED+9)
    runs={}
    for side in (-1,1):
        runs[side]=[(j*pitch-1.154+rr.uniform(-.005,.005),
                     rr.uniform(.043,.192),rr.uniform(-.63,.56),rr.uniform(-.0068,.0077),
                     rr.uniform(.012,.027)) for j in range(N_STITCHES)]
    def height(x,y):
        # Broad bends in the alloy. Pull lines spread away from individual
        # fasteners at different angles. Most of the sheet is unstrained.
        w=abs(x)-seam
        dist=abs(w)
        d=max(0.,sqrt(x*x+y*y)-RIM)
        a=atan2(y,x)
        h=(.0041*sin(14*x-11*y)+.0039*cos(19*y+4*x)+.002*sin(41*y+21*x)
           +.0039*(abs(sin(26*y-17*x))-.55)+.0018*cos(31*x-5*y))
        for yy,span,tilt,strain,width in runs[1 if x>0 else -1]:
            if abs(yy-y)>.31 or dist>.4:continue
            lat=y-yy-tilt*w
            h+=strain*exp(-(lat/(width+.13*dist))**2-(dist/span)**2)
            h-=.0029*exp(-(w/.037)**2-((y-yy)/.016)**2)
            h-=.51*strain*exp(-((lat-.036)/.025)**2-(dist/.071)**2)
        h+=.0023*sin(19*a+.34*sin(5*a)+d*8)*exp(-d*6)
        # Restrain the sheen over the broad, gently flexed sections.
        return ROOF+h*(.121+.607*min(1.,d*11))*(.49+.51*min(1.,dist*20))
    # Front and rear covers with true semicircular cut-outs. At the
    # sides, the narrow returns go under the beaded shoulder break.
    for sy in (1,-1)[:N_BLANKETS-2]:
        outer=back if sy==1 else front
        def section(u,v):
            a=(u-.5)*60
            angle=pi*.5*min(1.,max(-1.,a/26.))
            x1=RIM*sin(angle)+(1 if a>0 else -1)*max(0.,abs(a)-26.)*(seam-RIM)*.25
            r0=RIM+.009
            # put the outer end of each tangent outside the binding to
            # prevent the grid doubling back beside the circular opening
            x0=(r0*a/26 if abs(a)<=26 else (1 if a>0 else -1)*(r0+(seam-r0)*(abs(a)-26)/4))
            x=x0*(1-v)+v*x1
            y=outer*(1-v)+sy*v*RIM*cos(angle)
            return V((x,y,height(x,y)))
        pressed(quilt(k,'Tunnel blanket',section,60,37,k.straw if sy<0 else k.warm,k.A,.034,Z),60,37,sy,.86)
        k.tube('Cut binding',[section(t/60,1) for t in range(4,57)],.0026,k.edge,k.A)
        for j in (8,17,26,37,45,52):
            q=section(j/60,1.)
            q.xy=q.xy.normalized()*(RIM+.012)
            q.z=height(q.x,q.y)
            if sy<0 and abs(q.x)<.326:continue
            k.anchor(k.A,q,Z,.0041)
    for s in (1,-1):
        def run(u,v):
            x=(seam+(.763-seam)*u)*s
            y=front+(back-front)*v
            return V((x,y,height(x,y)+.0016*(1-u)**4))
        pressed(quilt(k,'Tunnel blanket',run,10,98,k.haze if s<0 else k.straw,k.A,.034,Z),10,98,s,1.1)
        # Rolled lap leaves a fine self-shadow, farther apart than the
        # alloy below it. All heads, including the splice clips, stay low.
        def lap(u,v):
            p=run(u*.099,v)
            return p+Z*(.00065+.0014*sin(pi*u)+.00064*sin(133*v+3*u))
        quilt(k,'Held overlap',lap,4,106,k.clip,k.A,.0017,Z)
        k.tube('Turned seam',[run(0,v/106) for v in range(107)],.0019,k.edge,k.A,False,0)
        for j in range(len(runs[s])):
            y=runs[s][j][0]
            if s>0 and y<-.88:continue # hidden under window bedding
            p=run(.048,(y-front)/(back-front))
            if j in (1,5,11,18,21,25):
                q=base.rz(7.6*sin(8*j))
                k.box('Splice clip',p+Z*.0026,(.028,.017,.003),k.dural,k.A,q,.0006)
            k.rod('Stitch pin',p-Z*.002,p+Z*.004,.0057 if j%7 else .0076,k.head if j%3 else k.band,k.A,8,.0043)
    k.rod('Rear crimp',(-.762,1.057,6.047),(.762,1.057,6.047),.006,k.edge,k.A)

def clinch(k,p,n,station,scale=1.):
    """A shallow ring, cup, nick and drawn centre instead of a peg."""
    q=n.to_track_quat('Z','Y')@Q(Z,station*2.17)
    r=scale*.00481*(.97+.05*sin(station*3.62))
    profile=[(1.48,-.43),(1.43,.015),(1.28,.137),(1.05,.14),
             (.97,.06),(.927,.228),(.741,.317),(.49,.351),
             (.323,.242),(.276,.084),(.01,.08)]
    land=k.white_alloy if station in (1,3,6) else k.dimple
    mats={1:k.clip,2:k.edge,3:k.gasket,4:land,5:land,6:k.band,7:land,8:k.head,9:k.coal}
    lathe(k,'Binding clip',k.A,[(x*r,y*r) for x,y in profile],k.head,11,p,q,mats)

def shoulder(k):
    """Pinned and returned 5056 shields. At +X the forward and middle
    ones fill the left hand edge of the S4 profile."""
    k.prefix='EAGLE_Shoulder'
    k.omit('Side cover','Cover pins','Seam strip')
    ys=(-1.212,-.644,-.079,.499,1.058)
    # Seven discrete tool dings plus long, low stress ridges at six loaded ears.
    # Local u,v, radius, flattened aspect, rotation and draw. Each has a
    # shallow stretched lip. Avoid a repeated circular punched pattern.
    dings=[(0,.26,.26,.058,.72,-.36,.0051),(0,.41,.668,.040,.69,.20,.0043),
           (0,.129,.726,.026,.89,.68,.0029),(0,.555,.766,.034,.84,1.08,.0027),
           (1,.334,.581,.046,.75,-.44,.0048),(1,.645,.229,.061,.58,.39,.0063),
           (1,.184,.201,.032,.8,-1.24,.0038)][:N_DENTS]
    # Shallow tension lines running from dissimilar fasteners. Offsets
    # beyond the tangent are expressed in fractions of the rolled sheet.
    draws=[(.09,.04,.53,.047,.29,.0047),(.46,.99,-.63,.056,.27,.0058),
           (.066,.797,-.72,.038,.18,-.0046),(.13,.969,-.27,.034,.30,-.0032),
           (.505,.051,.33,.053,.38,.0063),(.112,.047,.08,.044,.30,-.0044)]
    ties=((.189,.252,.412,.683,.898),(.085,.252,.543,.826))
    for s in (1,-1):
        p=V((s*.763,0,ROOF))
        d=V((s*.499,0,-.565))
        ex=d.normalized()
        normal=ex.cross(Y)*s
        for j in range(N_COVER_STATIONS):
            # Local x is down the facet, y along the long axis of the cabin.
            a,b=ys[j],ys[j+1]
            phase=5.73*j+s*2.14
            def surface(u,v,j=j,s=s,a=a,b=b,phase=phase):
                g=sin(pi*u)*sin(pi*v)
                h=.0021*sin(6*u+4*v+phase)+.0029*sin(8*v-2*u+phase)
                h+=.0013*sin(13*u+6*v+phase)+.0011*cos(8*v-19*u-phase)
                h*=.68+.71*g
                h+=.0012*abs(sin(4.3*u-8*v+phase))+.003*g
                if s==1:
                    for ix,x,y,r,aspect,angle,depth in dings:
                        if j!=ix:continue
                        left=(u-x)*.755/r
                        up=(v-y)*.56/r
                        if abs(up)>3.0 or abs(left)>3.0:continue
                        xt=left*cos(angle)+up*sin(angle)
                        yt=(up*cos(angle)-left*sin(angle)+.104*xt*xt)/aspect
                        dist=xt*xt+yt*yt
                        h-=depth*(exp(-dist*1.72)-.21*exp(-dist*.429)*(1.+.65*yt))
                        # The tight line of a bent lip dies out along the
                        # stretched axis, no uniformly round bowl or emboss.
                        h+=depth*.36*exp(-4.8*(yt+.134*xt-.5)**2-.58*xt*xt)
                    if j<2:
                        for x,y,skew,width,length,depth in draws[j*3:j*3+3]:
                            l=v-y if y<.5 else y-v
                            if x==.066:
                                l=u-x
                                t=v-y
                            else:t=u-x
                            bend=t-l*(skew+.12*l)+.008*sin(19*l)
                            h+=depth*exp(-((l-.086)/length)**2)*(
                                .6*exp(-(bend/width)**2)-.43*exp(-((bend-width)/width)**2)
                                +.53*exp(-abs(bend/width)*4.3))
                            h-=.0014*exp(-((l-.124)/.18)**2-1200*(bend-.28*l+.034)**2)
                        for index,seat in enumerate(ties[j]):
                            # Puckers at the staked edge. A shallow valley reaches
                            # a little way into the face, between flanking ridges.
                            radius=.035+.009*cos(2.41*index+j)
                            dx=u-.01
                            dy=v-seat-(.17+.286*cos(index*4.3))*dx
                            h+=(.0046+.00154*cos(index*1.12+j))*exp(-8*max(0,dx))*(
                                .62*exp(-((dy-radius)/radius)**2)-exp(-(dy/(.49*radius+.17*abs(dx)))**2))
                        h+=.0014*sin(6*u-5.5*v+j)*abs(sin(9.3*u+10*v+phase))*g
                        h+=.0016*sin(6.8*u+phase)*sin(12*v+u)*g
                    if j<N_STRESS//len(PINS):
                        for u0 in PINS:
                            t=u-u0
                            sign=1. if u0<.45 else -1.
                            h+=.0081*(exp(-830*(t-sign*.34*v)**2)-.68*exp(-392*(t+sign*.17*v)**2))*exp(-4.3*v)
                            h-=.0059*exp(-1040*t*t-1035*(v-.035)**2)
                            h+=.0035*cos(29*t-14*v+u0*9)*exp(-98*t*t-6*v)
                    # A few bending lines lie diagonal to the rolling marks.
                    h+=.0012*sin(18*u-6*v+phase)*abs(cos(37*v+24*u))*sin(pi*u)
                h*=.54+.46*min(1,25*max(.0,min(v,1-v,u,1-u)))
                h+=.0016*sin(33*u+5*j+4*v)*exp(-21*abs(1.-v))
                h+=.0027*cos(24*v-3*u+phase)*exp(-13*abs(u))
                h+=.0012*abs(sin(16*u+9*v+phase))*cos(11*v)
                return p+u*d+Y*(a+(b-a)*v+.00136*(1-2*v)+.00075*sin(24*u+phase)*cos(9*v))+normal*h
            m=[k.silver,k.straw,k.cool,k.warm][j] if s>0 else [k.haze,k.warm,k.straw,k.dural][j]
            nu,nv=((68,54) if j<2 else (27,23)) if s>0 else (16,14)
            plate=pressed(quilt(k,'Removable cover',surface,nu,nv,m,k.A,.018,normal),nu,nv,phase,1.11)
            if s>0 and j<2:
                pressure_marks(plate,nu,nv,j)
            # One folded tape over two edges. Anchor both ends to the
            # actual irregular skin, bridging the beaded lap in between.
            if j:
                stations=(((.204,.016,-.202,.058),(.366,.025,.128,.063),(.711,.019,-.081,.079)),
                          ((.262,.022,.161,.063),(.781,.021,-.051,.056)),
                          ((.308,.023,-.12,.062),(.421,.026,.114,.048)))[j-1]
                if s<0:stations=stations[::2]
                for idx,(u0,width,skew,length) in enumerate(stations):
                    amber=(j==1 and idx==0) or (j==2 and idx==1)
                    def patch(x,t):
                        d0=length*(t-.455+.04*idx)+x*.0021*cos(3*phase+idx)+.0006*sin(x*13+phase+t)
                        d0-=.003*abs(2*x-1)**5*t**6
                        u=u0+(width*(x-.5)+skew*d0)/.753
                        lo=prior(u,1+min(-.006,d0)/(a-ys[j-1]))
                        hi=surface(u,max(.01,d0)/(b-a))
                        w=base.ease((d0+.006)/.016)
                        height=.00096+.00041*sin(8*x+13*t+phase)+.00042*abs(cos(4*x-33*t+idx))
                        height+=.004*exp(-((d0+.002)/.011)**2)+.00083*sin(pi*x)*cos(22*t+x+idx)
                        height+=(.0008,.0025,.0018)[idx]*t**6*x**(1+idx)
                        return lo.lerp(hi,w)+normal*height
                    ob=quilt(k,'Closure patch',patch,5,13,k.honey if amber else k.satin,k.A,.00052,normal)
                    pressed(ob,5,13,phase,1.29)
                    if s>0:free_corner(k,ob,5,13,normal,(.0014,.0039,.0023)[idx])
            # A scalloped fold around the knuckle, followed by a dark seam.
            folded=[surface(.0,t/36) for t in range(37)]
            k.tube('Fold',folded,.00285,k.clip,k.A,False,1 if s>0 and j<2 else 0)
            def binder(u,v):
                # A soft roll with a narrow lifted strip towards the small eye.
                w=.028+.0015*sin(18*v+phase)+.0008*sin(37*v+phase*.4)
                pt=surface(u*w,v)
                lift=.001+.00155*sin(pi*u)+.00052*sin(38*v+4*u)
                if s>0 and j<2:
                    lift+=.0014*u**3*exp(-((v-.56-.15*j)/.102)**2)
                return pt+normal*lift
            hero=s>0 and j<2
            cuff=quilt(k,'Fold return',binder,6 if hero else 3,86 if hero else 26,k.edge if j==0 else k.clip,k.A,.00125,normal)
            if s>0:
                for it,t in enumerate(ties[j] if j<2 else (.08,.26,.53,.81)):
                    pos=binder(.48,t)
                    if j<2:
                        low=int(t*86)
                        index=low*7+3
                        verts=cuff.data.vertices
                        p0=verts[index].co
                        p1=verts[index+7].co
                        seat=p0.lerp(p1,t*86-low)
                        n=(verts[index+1].co-verts[index-1].co).cross(p1-p0).normalized()
                        clinch(k,seat+n*.00031,n,j*5+it)
                    elif j==2:clinch(k,pos+.00022*normal,normal,it+9,.89)
                    else:k.rod('Binding clip',pos-.002*normal,pos+.0021*normal,.0048,k.head,k.A,8,.004)
            # Thin sheet metal folded through a round bend, with a cut
            # edge and a wavering shadow. Thin insulation shows at the gap.
            if hero:
                def crease(u,t):
                    v=.016*t
                    h=.0007+(.002+.00053*sin(35*u+phase))*sin(pi*t)
                    h+=t**3*(.00094+.0007*sin(22*u+phase))
                    return surface(u,v)+normal*h
                quilt(k,'Lip',crease,68,4,k.edge if j==0 else k.clip,k.A,.001,normal)
                def lining(u,v):
                    return surface(u,0)+Y*(v*.022-.019)-normal*(.009+.00095*cos(57*u+v))
                quilt(k,'Insulation fold',lining,44,2,k.coal,k.A,.0019,normal)
            else:k.tube('Lip',[surface(t/26,.0) for t in range(27)],.00265,k.edge,k.A,False,0)
            if s>0 and j in (1,2):
                def crimp(u,v):
                    x=.006+.038*u+.0024*v+.003*(1-2*u)**3*abs(2*v-1)**5
                    y=.068*v-.031+.002*u+.003*(1-2*v)**3*abs(2*u-1)**5
                    # Wrap a pressed saddle over the abrupt change of level.
                    toe=prior(x,1+min(-.008,y))
                    heel=surface(x,max(.009,y))
                    pt=toe.lerp(heel,base.ease((y+.012)/.025))
                    roll=.0037*exp(-((y-.003)/.013)**2)
                    h=.00345+.0004*sin(pi*u)+.00061*cos(5*v+2*u)
                    h-=.0018*base.ease((x-.021)/.022)
                    return pt+normal*(h+roll)
                end=quilt(k,'Crimped crossing',crimp,8,16,k.satin if j==1 else k.clip,k.A,.00105,normal)
                pressed(end,8,16,j,1.23)
                for u,v in ((.625,.1875),(.375,.8125)):
                    tangent=crimp(u+.125,v)-crimp(u-.125,v)
                    up=crimp(u,v+.0625)-crimp(u,v-.0625)
                    n=tangent.cross(up).normalized()
                    clinch(k,crimp(u,v)+.00024*n,n,12+j,.724)
            for i,u in enumerate(PINS):
                number=(0 if s>0 else N_TABS//2)+len(PINS)*j+i
                press_tab(k,surface,s,u,.035,normal,number,number in (0,3,4,6)[:N_DOUBLES],
                          previous=prior if j and hero else None)
            prior=surface
            for end,u in enumerate((.059,.947)[:N_PATCHES//(2*N_COVER_STATIONS)]):
                v=.815+(.045 if j in (1,3) else -.021)
                press_tab(k,surface,s,u,v,normal,2*j+end+4,edge=True)
            if j+(N_COVER_STATIONS if s<0 else 0)<N_LAPS:
                v0=.985-.015*k.rng.random()
                def tape(u,v):
                    h=.00117+.00058*sin(61*u+phase+v)+.00056*cos(22*u+5*v)
                    t=.999-v*(1.-v0+.0021*sin(32*u-6*v))
                    if hero and j==0:
                        h+=.00236*(1.-v)**2*exp(-((u-.31)/.12)**2)
                        t+=.0017*abs(sin(13*u+v))
                    return surface(u,t)+normal*h
                quilt(k,'Shifted thermal lap',tape,68 if hero else 34,3,k.clip,k.A,.0014,normal)
        k.rod('Outboard hem',(s*1.26,ys[0],5.485),(s*1.26,ys[-1],5.485),.007,k.edge,k.A)

def guard(k):
    """Tapered black mask with bent-up corners and a return over the brow."""
    k.prefix='EAGLE_Glare'
    k.omit('Glare shield','Glare shield lip','Glare shield rail','Rail tabs','Upper hatch shield')
    shroud=k.mat('Shield facing','211F24',.21,.49,noise=51,bump=.00036)
    nd=shroud.node_tree.nodes
    p=nd.get('Principled BSDF')
    p.inputs['Specular IOR Level'].default_value=.353
    coords=next(i for i in nd if i.type=='TEX_COORD')
    micro=next(i for i in nd if i.type=='BUMP')
    # Sample the foil photograph already loaded by shared.kapton().
    tex=nd.new('ShaderNodeTexImage')
    tex.projection='BOX'
    tex.projection_blend=.23
    tex.image=next(i.image for i in k.nickel.node_tree.nodes if i.type=='TEX_IMAGE')
    tex.location=(-760,-500)
    scale=nd.new('ShaderNodeVectorMath')
    scale.operation='SCALE'
    scale.inputs['Scale'].default_value=1./.79
    scale.location=(-1000,-500)
    shroud.node_tree.links.new(coords.outputs['Object'],scale.inputs[0])
    shroud.node_tree.links.new(scale.outputs[0],tex.inputs[0])
    waves=tex.outputs[0]
    folded=nd.new('ShaderNodeBump')
    folded.inputs['Distance'].default_value=.0048
    folded.inputs['Strength'].default_value=.71
    folded.location=(-378,-460)
    shroud.node_tree.links.new(waves,folded.inputs['Height'])
    shroud.node_tree.links.new(folded.outputs['Normal'],micro.inputs['Normal'])
    rr=random.Random(SEED+6)
    rows=[(.316,-.566,6.161),(.315,-1.043,6.186),(.295,-1.25,6.11),
          (.309,-1.596,5.994),(.247,-1.884,5.869),(.186,-2.045,5.768)]
    for s in (-1,1):
        for j,(u0,u1) in enumerate(zip(rows,rows[1:])):
            x0,y0,z0=u0
            x1,y1,z1=u1
            def span(u,v):
                x=s*u*(x0+v*(x1-x0))
                y=y0+(y1-y0)*v
                z=z0+(z1-z0)*v+.03*(1.-u*u)
                z+=.0016*sin(pi*v)*cos(3*u+v+j)+.0007*sin(9*u+6*v)
                if j==1 and (s>0 or N_MASK_LIFTS==2):
                    z+=.007*exp(-14*(1-u)-15*v)
                return V((x,y,z))
            quilt(k,'Shield',span,14 if s>0 else 10,13 if s>0 else 10,k.coal if j==3 else k.black,k.A,.004,Z)
            side=s*X
            near=(s==1 and j<2)
            rivets=[t+rr.uniform(-.022,.023) for t in (.065,.292,.667,.924)]
            def lip(u,v):
                lift=.0015*sin(pi*u)*sin(3*v+1)
                lift+=.0038*sin(14*u+7*v+j)*sin(u*pi)*sin(v*pi)
                lift+=.0023*sin(4*u-7*v+j)*abs(sin(14*u+7*v))*sin(pi*v)
                for i,t in enumerate(rivets):
                    lift+=(-1)**i*.0025*exp(-((u-t+.16*v)*16)**2-6*v)
                    lift-=.0017*exp(-((u-t)*26)**2-33*(v-.07)**2)
                return span(1,u)-Z*(.18*v+.002)+side*lift
            quilt(k,'Hem',lip,34 if near else 12,10 if near else 4,shroud,k.A,.003,side)
            k.tube('Edge',[span(1,u/18) for u in range(19)],.0037,k.satin if near else k.dural,k.A)
            k.tube('Fold',[span(u/18,0) for u in range(19)],.0035,k.gasket,k.A)
            if near:
                # A folded-over joint visible in the grazing edge of S4.
                def roll(u,v):
                    p=lip(u,v*.116)
                    return p+side*(.0018+.0011*sin(v*pi)+.00066*sin(37*u+4*v+j))
                quilt(k,'Edge binding',roll,34,4,k.coal,k.A,.0024,side)
                for i,t in enumerate(rivets):
                    dzus(k,k.A,roll(t,.54),side,.0052+.00049*sin(5.93*i+j),k.edge,k.clip if i!=1 else k.head,'Binding stud')
                    if i in (1,3) and j==0:
                        p=roll(t,.54)
                        k.rod('Lock lacquer',p+X*.00169+Z*.003-Y*.001,p+X*.00068+Z*.0085-Y*.003,
                              .00086,k.bronze,k.A,7)
                def corner(u,v):
                    p=lip(.064*u,v*.67)
                    return p+side*(.0011+.00096*abs(sin(19*v+3*u))+.0012*sin(u*pi))
                quilt(k,'Skirt joint',corner,4,9,k.coal,k.A,.0028,side)
                k.tube('Piping',[corner(.88,v/14) for v in range(15)],.0018,k.gasket,k.A,False,0)
                if j==1:
                    def lock(u,v):
                        p=corner(u,.17+.156*v)
                        return p+side*(.0011+.00094*sin(9*u-v))-.005*u*Y
                    quilt(k,'Folded ear',lock,6,3,k.edge,k.A,.0018,side)
                if j==0:
                    shield_leads(k,lip)
                    for h0,delta,material in ((.208,-.022,k.satin),(.77,.016,k.coal)):
                        def clincher(x,t):
                            w=.039*(x-.5)+h0+delta*t
                            v=.069+.182*t+.006*cos(9*x)
                            cr=.00065*sin(13*t+x+11*h0)+.00048*cos(9*x-4*t)
                            return lip(w,v)+X*(.00155+cr+.0027*(1.-t)**5+.0036*t**5*x**2)
                        tape=quilt(k,'Mask tape',clincher,4,6,material,k.A,.0006,X)
                        pressed(tape,4,6,h0,1.1)
                        free_corner(k,tape,4,6,X,.00217)
                    # Gusset at the aft end of the glare cutoff.
                    def gusset(u,v):
                        p=lip(.112*u+.006,.117+v*(.206-.14*u))
                        return p+X*(.002+.0012*sin(u*pi)+.00087*cos(5*u+4*v))
                    quilt(k,'Corner doubler',gusset,6,5,k.coal,k.A,.0015,X)
            else:
                for t in rivets:k.anchor(k.A,lip(t,.065),side,.0043,k.clip)
            if j==0:
                def rear(u,v):return span(u,0)-Z*(v*.169)
                quilt(k,'Rear closure',rear,14,2,k.coal,k.A,.003,Y)
            if j==4:
                def front(u,v):return span(u,1)-Z*(v*.103)
                quilt(k,'Forward closure',front,14,2,k.coal,k.A,.002,-Y)

def shield_leads(k,lip):
    """A restrained run behind the cut-off, emerging from the overhead boot.
    A pair of waxed leads sit against the wider overbraid. The sleeve bends
    and compresses where it is held to the mask."""
    root=k.prefix
    k.prefix='EAGLE_Heater'
    ins=k.mat('Graphite sleeve','413D39',.26,.49,noise=145,bump=.00022)
    ivory=k.mat('Lacing cord','A6A18B',.21,.48,noise=172,bump=.00014)
    def loom(t):
        z=.381+.035*sin(6.4*t)-.023*sin(16*t+.4)
        z+=.222*exp(-166*t*t)+.226*exp(-104*(1-t)**2)
        p=lip(.09+.782*t,z)
        return p+X*(.0074+.0022*sin(pi*t)*sin(11*t+3.1)**2)
    for i,m in enumerate((ins,k.braid,k.coal)):
        def strand(t):
            a=3.6*t+i*2.07
            return loom(t)+.00267*(X*cos(a)+Z*sin(a))
        k.tube('Braided line',[strand(j/46) for j in range(47)],.0023,m,k.A,False,0)
    for j,t in enumerate((.114,.337,.614,.875)):
        p=loom(t)
        d=(loom(t+.01)-loom(t-.01)).normalized()
        up=d.cross(-X).normalized()
        # Tape on the cable, folded metal saddle on top and a slotted screw.
        w=.013+.003*sin(j+1)
        k.rod('Wrap',p-d*w,p+d*(w*.77),.00525,k.honey if j in (1,3) else k.edge,k.A,11)
        k.rod('Ferrule',p-d*.0058,p+d*.0058,.00675,k.head if j!=2 else k.satin,k.A,12)
        q=basis(d,up)
        seat=p-X*.006+up*.0076
        k.box('Cable clip',seat,(.012,.023,.0036),k.edge,k.A,q,.0013)
        foot=seat+up*.0074
        k.rod('Mount',foot-X*.009,foot+X*.0015,.0068,k.coal,k.A,10)
        k.rod('Washer',foot+X*.001,foot+X*.00237,.0055,k.head,k.A,12,.00525)
        k.rod('Fastener',foot+X*.002,foot+X*.00375,.0039,k.white_alloy,k.A,8,.00338)
        k.box('Drive slot',foot+X*.00389,(.0052,.00092,.00024),k.gasket,k.A,
              X.to_track_quat('Z','Y')@Q(Z,j*1.47))
        if j in (0,2):
            for offset in (.011,.0132):k.rod('Tie',p+d*offset,p+d*(offset+.00156),.00575,ivory,k.A,9)
    for i in (0,1):
        p=loom(i)
        d=(loom(i)-loom(.028 if i==0 else .972)).normalized()
        k.rod('Terminal',p-d*.013,p+d*.005,.008,k.head,k.A,12)
        k.rod('Seal',p-.017*X,p+.0057*X,.012,k.coal,k.A,16)
        k.rod('Lip',p+.004*X,p+.0078*X,.009,k.edge,k.A,16,.007)
        k.rod('Plug',p+.0077*X,p+.0092*X,.0047,k.gasket,k.A,10)
    k.prefix=root

def harness(k,i,par,a,b,bow,rad=.006):
    """Pre-formed service run. A shallow out-of-plane bend is trapped
    between the saddles. No wire dynamics in zero g."""
    a,b,bow=map(V,(a,b,bow))
    w=(b-a).normalized()
    n=w.cross(bow).normalized()
    def path(u):return a.lerp(b,u)+bow*(sin(u*pi)*(.95+.21*sin(6*u+i)))+n*(.006*sin(8*u+.7*i)*sin(u*pi))
    k.tube('Harness', [path(t/24) for t in range(25)],rad,k.braid if i%3==1 else k.coal,par)
    for t in (.055,.947)[:CLAMPS_PER_RUN]:
        p=path(t)
        q=(path(t+.01)-path(t-.01)).normalized()
        k.rod('P clamp',p-q*.009,p+q*.009,rad+.003,k.dural,par,n=14)
        k.box('Saddle',p-bow.normalized()*(rad+.002),(.017,.032,.009),k.edge,par,basis(q,n),.002)
        if i<N_SPLICES and t<.5:
            k.rod('Binding',p+q*.006,p+q*(.023+.004*i),rad+.002,k.tape,par,n=12)

def cable_runs(k):
    k.prefix='EAGLE_Wiring'
    for j,s in enumerate((1,-1)[:N_HARNESSES//3]):
        harness(k,j,k.A,(s*.896,.635,5.855),(s*1.026,.718,5.921),(.0,-.035,.009))
        lower=V((s*.294,-1.349,5.971))
        upper=V((s*.159,-1.579,sh.LM_RADAR_Z+.024))
        lug=lower.lerp(upper,.254)
        harness(k,2+j,k.A,(s*.29,-1.61,5.956),lug,(.023*s,-.058,.012))
        v=(upper-lower).normalized()
        k.rod('Bond strap',lug-v*.021,lug+v*.015,.024,k.head,k.A,16)
        k.rod('Ferrule',lug,lug+V((s*.006,-.032,-.009)),.012,k.dural,k.A,12)
        # One sheet-metal clamp under the base of each cable.
        point=V((s*.29,-1.61,5.988))
        k.rod('Gland',point-Z*.014,point+Z*.012,.017,k.gasket,k.A,12)
        k.rod('Gland ring',point+Z*.01,point+Z*.014,.018,k.band,k.A,12)
        harness(k,4+j,k.A,(s*.939,1.924,5.098),(s*1.072,1.856,4.876),(.06*s,.046,.03),.008)

def clearances(k):
    k.prefix='EAGLE_Braces'
    # On the supplied folded assembly these ties bisect the downward jets.
    # Move just their mounting shoes to the underside of each insulated arm.
    for ob in k.factory['Low brace']:
        s=1 if ob.location.x>0 else -1
        t=1 if ob.location.y>0 else -1
        z=4.95 if t<0 else 4.785
        a=V((s*1.476,t*1.525,z-.13))
        b=V((s*1.399,t*1.376,DECK+.024))
        k.stockrod(ob,a,b)
        k.cyl('Strut shoe',(b.x,b.y,DECK+.018),.054,.036,k.dural,k.A,n=16,bevel=.003)
        k.rod('Ferrule',a,a.lerp(b,.066),.031,k.head,k.A,n=14)
    for ob in k.factory['Shield tie']:
        s=1 if ob.location.x>0 else -1
        k.stockrod(ob,(s*1.85,0,4.12 if s>0 else 4.49),(s*1.19,.2,DECK+.026))
        k.cyl('Tie foot',(s*1.19,.2,DECK+.018),.058,.036,k.dural,k.A,n=16)

def reflector_tabs(k):
    k.prefix='EAGLE_Trim'
    # Small re-taped corners on the folded high gain dish.
    p=base.part('LM.Steerable S-band')
    for j in range(N_SKEW):
        a=(j+.16)*tau/3
        k.box('Rim pad',(.318*cos(a),.318*sin(a),.064),(.029,.024,.0053),
              k.edge if j!=1 else k.clip,p,(.044,-.38,a+.088*sin(j+1)),.0019)

def overhead(k):
    """The commander's small rectangular docking window. A rebated seal
    catches a little red from the insulation below the two heater bars."""
    k.prefix='EAGLE_Overhead'
    k.omit('Overhead frame','Overhead glass','Docking sight')
    # Use shared frame centre and keep the cover just inside its former height.
    win=base.part('LM.Overhead frame')
    par=k.empty('Sight',win.location,parent=k.A)
    metal=k.mat('Dull anodic','6F6860',.69,.33,noise=25,bump=.00003)
    ox=k.mat('Oxide seal','713825',.46,.32,noise=94,bump=.0001)
    pane=k.mat('AR pane','283651',.56,.103,noise=66)
    p=pane.node_tree.nodes.get('Principled BSDF')
    p.inputs['Coat Weight'].default_value=.39
    p.inputs['Coat Roughness'].default_value=.056
    def gasket(name,rows,mat,mats=None,fill=False):
        loops=[[(p.x,p.y,z) for p in contour(w,h,r,10)] for w,h,r,z in rows]
        n=len(loops[0])
        f=[(a+j,a+(j+1)%n,a+(j+1)%n+n,a+j+n) for a in range(0,n*(len(loops)-1),n) for j in range(n)]
        if fill:f.append(tuple(range(n*(len(loops)-1),n*len(loops))))
        ob=k.mesh(name,[p for loop in loops for p in loop],f,mat,par,True)
        if fill:ob.data.polygons[-1].use_smooth=False
        if mats:
            for i,m in mats.items():
                ob.data.materials.append(m)
                for j in range(i*n,(i+1)*n):ob.data.polygons[j].material_index=len(ob.data.materials)-1
        return ob
    # Flared boot under the pocket. The lower lip lies on the sloping
    # canopy face, so the reveal does not run down to the sheet as a box.
    def boot():
        rings=[]
        for j,(w,h,r,z) in enumerate(((.246,.463,.039,-.009),(.241,.457,.037,-.004),
                (.227,.438,.034,-.002),(.216,.425,.031,-.0047),(.211,.422,.031,-.007))):
            row=[]
            for i,pt in enumerate(contour(w,h,r,11)):
                dy=max(.0, -pt.y-.106)
                under=dy*(.417,.39,.244,.103,.08)[j]
                h=z-under+(.0007*sin(7*i+2*j)+.00075*cos(3*i-j))
                row.append(V((pt.x,pt.y,h)))
            rings.append(row)
        vv=[q for row in rings for q in row]
        m=len(rings[0])
        nr=len(rings)
        ff=[(a+i,a+(i+1)%m,a+(i+1)%m+m,a+i+m) for a in range(0,m*(nr-1),m) for i in range(m)]
        obj=k.mesh('Skirt',vv,ff,k.edge,par,True)
        obj.data.materials.append(k.gasket)
        obj.data.polygons.foreach_set('material_index',[0]*m+[1]*(3*m))
        k.tube('Turned foot',rings[0],.00194,k.dural,par,True,0)
        # Narrow compressed bands across the longer side of the boot.
        for y in (-.152,-.011,.092,.159):
            p=V((.109,y,-.006-max(0.,-y-.106)*.245))
            vec=V((.555,0,.83)).normalized()
            k.rod('Boot rivet',p-.004*vec,p+vec*.0029,.0031,k.head,par,n=9)
    boot()
    # Retaining foil wrapped round the window heel and tucked under the
    # long reveal. The turn follows the cross section of the boot.
    def bridge(x,t):
        dy=.046*t+.186+.0032*x+.00038*cos(11*x+2*t)
        dx=.064+.034*x-.01*t
        h=.0101*(1-base.ease((t-.29)/.46))
        h+=.00074*cos(8*x+4*t)+.00121*sin(pi*x)*cos(13*t)
        h+=.0035*x**3*t**6
        return V((dx,dy,h))
    cuff=quilt(k,'Sight cuff',bridge,6,9,k.satin,par,.00118,Z)
    pressed(cuff,6,9,2.4,1.)
    free_corner(k,cuff,6,9,Z,.00213)
    for a in (.24,.81):
        q=bridge(a,.28)
        k.rod('Boot fastener',q-Z*.0039,q+Z*.0011,.0032,k.head,par,10,.0026)
    for i,seat in enumerate((-.078,.073,.158)):
        def toe(u,v):
            y=seat+(u-.5)*(.012,.017,.022)[i]+(.0056,-.0036,.0015)[i]*v
            x=.093+.038*v
            z=.0192*(1.-v)**3-.0029+.00029*sin(11*u+11*v+i)
            z+=.003*exp(-((v-.28)/.18)**2)
            return V((x,y,z))
        q=quilt(k,'Seal tape',toe,4,7,k.honey if i==1 else k.satin,par,.00067,Z)
        pressed(q,4,7,i,.87)
    gasket('Bedding',[(.216,.423,.033,-.079),(.216,.423,.033,-.006),
        (.215,.422,.033,-.003),(.21,.419,.032,-.001),(.171,.369,.026,.007)],k.coal)
    gasket('Retention lip',[(.198,.412,.031,-.008),(.197,.409,.031,.004),
        (.185,.396,.028,.028),(.184,.395,.027,.029),(.182,.393,.026,.03),
        (.177,.388,.025,.03),(.168,.38,.022,.03),(.163,.375,.021,.0305),
        (.156,.37,.022,.032),(.147,.355,.021,.032),(.144,.352,.021,.030),
        (.143,.351,.021,.019)],metal,{1:k.black,4:k.rim,6:k.gasket,8:k.black})
    gasket('Hot seal',[(.151,.362,.019,.02),(.148,.359,.021,.033),(.147,.358,.021,.034),
                       (.14,.351,.021,.034),(.136,.347,.02,.033),(.132,.344,.02,.025)],ox,{1:k.bronze,3:k.bronze})
    gasket('Glass bead',[(.137,.347,.019,.025),(.136,.346,.02,.029),(.13,.34,.02,.029),(.127,.337,.02,.027)],k.gasket)
    gasket('Eye',[(.133,.343,.02,.017),(.133,.342,.02,.026),(.131,.34,.02,.027)],pane,fill=True)
    gasket('Reveal',[(.203,.417,.032,-.006),(.203,.417,.032,.0005),
          (.201,.415,.031,.003),(.198,.412,.031,.004),(.194,.408,.03,.0036)],k.clip,{0:k.film})
    for s in (-1,1):
        for j,y in enumerate((-.163,-.098,.005,.099,.161)):
            x=.0837*s
            k.cyl('Bezel screw',(x,y,.0307),.0029,.0019,k.head,par,n=10)
            k.box('Recess',(x,y,.03172),(.0037,.00079,.00025),k.gasket,par,(0,0,s*.76+j*1.89))
        k.box('Spacer',(.093*s,-.11,.011),(.006,.032,.025),k.bronze,par,(0,-s*.19,0),.0009)
    hair=k.mat('Sight etch','B6AB91',.56,.24)
    k.box('Reticle',(.0,.0,.0271),(.0015,.331,.00028),hair,par)
    for i,y in enumerate((-.079,0,.079)):
        k.box('Reticle',(.0,y,.02712),(.123 if i==1 else .038,.0015,.00032),hair,par)

def aerials(k):
    """Keep the mast foot positions, stowing each wire toward its tank.
    The drogue and space immediately beyond the lip must be unobstructed."""
    k.prefix='EAGLE_Aerial'
    k.omit('VHF mount','VHF boom','VHF crossed rod','Aerial tip',
           'Omni stem','Omni loop','Omni wire','Omni tip')
    for s in (-1,1):
        q=V((s*.85,.71,5.844))
        v=V((s*.912,.043,.402)).normalized()
        # Build directly in cabin coordinates so the VHF and S-band
        # remain exactly on their original feet.
        tip=q+.653*v
        k.rod('VHF boot',q-v*.036,q+.31*v,.045,k.film,k.A,28,.041)
        k.rod('VHF stem',q+.30*v,tip,.028,k.coal,k.A,24,.017)
        for t,r,h,m in ((.176,.046,.028,k.bronze),(.302,.045,.013,k.rim),(.33,.031,.021,k.black),
                        (.55,.021,.025,k.rim),(.604,.027,.035,k.band),(.64,.034,.028,k.coal)):
            k.rod('Collar',q+t*v,q+(t+h)*v,r,m,k.A,n=20)
        d=v.cross(Y).normalized()
        e=d.cross(v).normalized()
        for a in (.756,.756+pi*.5):
            l=d*cos(a)+e*sin(a)
            k.rod('Cross dipole',tip-l*.347,tip+l*.347,.0046,k.head,k.A,n=10)
            for side in (1,-1):
                k.ball('Dipole button',tip+side*l*.347,.0072,k.band,k.A,n=12)
                k.rod('Root sleeve',tip+side*l*.025,tip+side*l*.068,.008,k.edge,k.A)
        # Characteristic bowed wires above the crossed rods.
        for l in (d,e):
            k.tube('Cage', [tip+v*(.059+.060*cos(tau*j/32))+l*.083*sin(tau*j/32)
                    for j in range(32)],.00165,k.head,k.A,True,0)
        k.rod('Cage pin',tip,tip+v*.125,.005,k.dural,k.A,n=10)
        k.rod('Cap',tip+v*.107,tip+v*.127,.012,k.head,k.A,n=14)
        foot=V((s*.68,.93,5.936))
        # Keep developed length and azimuth when setting the stow angle.
        # The far tip falls behind the ring at the S4-to-S5 cut.
        horiz=V((s*1.005,.311,0))
        shaft=horiz.normalized()*sqrt(horiz.length_squared+.404**2-OMNI_RISE**2)+Z*OMNI_RISE
        tip=foot+shaft
        d=shaft.orthogonal().normalized()*.104
        e=shaft.normalized().cross(d)
        k.rod('Omni stem',foot,tip,.011,k.coal,k.A,14,.007)
        k.rod('Anchor',foot+.104*shaft,foot+.32*shaft,.038,k.nickel,k.A,14,.018)
        k.rod('Feed lug',foot+.305*shaft,foot+.352*shaft,.019,k.head,k.A,14)
        hoop=[tip-shaft*.3+d*cos(i*tau/12)+e*sin(i*tau/12) for i in range(12)]
        k.tube('Omni loop',hoop,.00255,k.head,k.A,True,0)
        for end in hoop[::2]:k.rod('Omni wire',end,tip,.0023,k.head,k.A,n=8)
        k.ball('Tip insulator',tip,.011,k.band,k.A,n=12)


def sheet_finish(mat,scale=1.21,stroke=.42,asset='acg_metal009',angle=0.):
    """Use a real sheet's rolling marks only as a weak modulation of the
    alloy's own absorption and roughness. Coordinates are metal metres."""
    nd=mat.node_tree.nodes
    lk=mat.node_tree.links.new
    p=nd.get('Principled BSDF')
    tex=nd.new('ShaderNodeTexCoord')
    tex.location=(-1370,-500)
    shift=nd.new('ShaderNodeMapping')
    shift.location=(-1150,-500)
    shift.inputs['Rotation'].default_value=(0.,angle,0.)
    lk(tex.outputs['Object'],shift.inputs['Vector'])
    brushed=sh._detail_map(mat,'EAGLE_Mill',asset,'rough.jpg',shift.outputs[0],scale,(-770,-540),True)
    col=nd.new('ShaderNodeMixRGB')
    col.location=(-284,360)
    col.blend_type='MIX'
    col.inputs[1].default_value=tuple(v*(1-stroke) for v in mat.diffuse_color[:3])+(1.,)
    col.inputs[2].default_value=tuple(v*(1+stroke) for v in mat.diffuse_color[:3])+(1.,)
    lk(brushed,col.inputs[0])
    lk(col.outputs[0],p.inputs['Base Color'])
    var=nd.new('ShaderNodeMapRange')
    var.location=(-452,-535)
    var.inputs[1].default_value=.20
    var.inputs[2].default_value=.79
    var.inputs[3].default_value=max(mat.roughness-.129,.188)
    var.inputs[4].default_value=mat.roughness+.168
    lk(brushed,var.inputs[0])
    lk(var.outputs[0],p.inputs['Roughness'])
    # The mill marks are much shallower than the macroscopic warping.
    b=nd.new('ShaderNodeBump')
    b.inputs['Strength'].default_value=.36
    b.inputs['Distance'].default_value=.000072
    b.location=(-170,-461)
    lk(brushed,b.inputs['Height'])
    lk(b.outputs[0],p.inputs['Normal'])

def pressure_marks(ob,nu,nv,j):
    # Interrupted arcs where the close-out sheet was wiped down and the
    # tape shifted. Force is concentrated by the folded returns.
    vals=[]
    marks=(((.124,.10,.074,.136),(.24,.32,.098,.08),(.17,.794,.096,.139),(.48,.86,.23,.17)),
           ((.105,.166,.076,.15),(.306,.58,.127,.074),(.72,.156,.19,.178)))
    for y in range(nv+1):
        v=y/nv
        for x in range(nu+1):
            u=x/nu
            line=min(u,1-u,v,1-v)
            amount=.76*exp(-19*line)
            for a,b,rx,ry in marks[j]:
                amount+=.94*exp(-((u-a)/rx)**2-((v-b)/ry)**2)
            vals.append(min(amount,1.))
    att=ob.data.attributes.new('EAGLE_Wipe','FLOAT','POINT')
    att.data.foreach_set('value',vals+[.3]*(len(ob.data.vertices)-len(vals)))

def wiped(mat,scale):
    nd=mat.node_tree.nodes
    lk=mat.node_tree.links.new
    bs=nd.get('Principled BSDF')
    tex=next(n for n in nd if n.type=='TEX_COORD')
    wear=sh._detail_map(mat,'EAGLE_Mill','acg_surfaceimperfections003','opacity.jpg',
                        tex.outputs['Object'],scale,(-1146,769),True)
    clean=nd.new('ShaderNodeAttribute')
    clean.attribute_name='EAGLE_Wipe'
    clean.location=(-872,970)
    spot=nd.new('ShaderNodeMath')
    spot.operation='MULTIPLY'
    spot.location=(-650,760)
    lk(wear,spot.inputs[0])
    lk(clean.outputs['Fac'],spot.inputs[1])
    # Almost clean in the highlights. The last use of the wiping cloth
    # shows mostly in the width of the lobe where the lap is handled.
    rough=bs.inputs['Roughness']
    response=nd.new('ShaderNodeMath')
    response.operation='MULTIPLY_ADD'
    response.location=(-337,621)
    response.inputs[1].default_value=.39
    lk(spot.outputs[0],response.inputs[0])
    lk(rough.links[0].from_socket,response.inputs[2])
    lk(response.outputs[0],rough)
    c=bs.inputs['Base Color']
    tarnish=nd.new('ShaderNodeMixRGB')
    tarnish.location=(-114,457)
    tarnish.blend_type='MULTIPLY'
    tarnish.inputs[2].default_value=(.47,.425,.39,1.)
    lk(spot.outputs[0],tarnish.inputs[0])
    lk(c.links[0].from_socket,tarnish.inputs[1])
    lk(tarnish.outputs[0],c)

def worked_foil(k,mat,scale,depth):
    # Hand pressure embosses faint angular lines into the soft thin covers.
    # Use the shared relief photograph, no baked-in light or colour.
    nd=mat.node_tree.nodes
    lk=mat.node_tree.links.new
    bs=nd.get('Principled BSDF')
    prior=bs.inputs['Normal'].links[0].from_socket
    coords=next(n for n in nd if n.type=='TEX_COORD')
    shift=nd.new('ShaderNodeVectorMath')
    shift.operation='SCALE'
    shift.inputs['Scale'].default_value=1./scale
    shift.location=(-980,-960)
    lk(coords.outputs['Object'],shift.inputs[0])
    tex=nd.new('ShaderNodeTexImage')
    tex.image=next(n.image for n in k.nickel.node_tree.nodes if n.type=='TEX_IMAGE')
    tex.projection='BOX'
    tex.projection_blend=.19
    tex.location=(-723,-943)
    lk(shift.outputs[0],tex.inputs[0])
    pull=nd.new('ShaderNodeAttribute')
    pull.attribute_name='EAGLE_Pull'
    pull.location=(-460,-825)
    b=nd.new('ShaderNodeBump')
    b.location=(-182,-785)
    b.inputs['Distance'].default_value=depth
    lk(pull.outputs['Fac'],b.inputs['Strength'])
    lk(tex.outputs[0],b.inputs['Height'])
    lk(prior,b.inputs['Normal'])
    lk(b.outputs[0],bs.inputs['Normal'])

def alloys(k):
    for mat,s,a,r in ((k.straw,.53,.15,.84),(k.haze,.48,.168,.786),
                      (k.silver,.58,.157,.847),(k.dural,.44,.18,0.),
                      (k.warm,.66,.174,.31),(k.cool,.59,.15,-.57)):
        sheet_finish(mat,s,a,angle=r)
        worked_foil(k,mat,1.42+s*.43,.0095)
    wiped(k.straw,.487)
    wiped(k.silver,.526)
    for mat in (k.honey,k.satin):
        worked_foil(k,mat,.51,.00465)
    sheet_finish(k.coal,.82,.38,'acg_metal011')
    sheet_finish(k.clip,.56,.35,'acg_metal011')

def dzus(k,par,pos,n,r,seat,mat,tag='Turn screw'):
    """A shallow countersunk slotted head, very little proud metal."""
    # Shared linked head and slot. Pick a fixed turn for live assemblies.
    q=V(n).normalized().to_track_quat('Z','Y')@Q(Z,k.rng.uniform(0,pi))
    segments=10 if k.prefix=='EAGLE_Canopy' or (k.prefix=='EAGLE_Shoulder' and (pos.x<0 or pos.y>0)) else 14
    code=('turn',r,mat,seat,segments)
    if code not in k.cache:
        prof=[(r*1.35,-.0011),(r*1.33,.00009),(r*1.2,.00047),(r*1.03,.0005),
              (r*.945,.00025),(r*.91,.00061),(r*.77,.00121),(r*.37,.00146),(.0001,.00149)]
        o=lathe(k,tag,par,prof,seat,segments,pos,q,{3:k.gasket,4:mat,5:mat,6:mat,7:mat})
        k.cache[code]=o.data
    else:k._obj(tag,k.cache[code],pos,q,par)
    k.box('Drive',pos+V(n)*.00157,(r*1.37,r*.201,.00028),k.dark,par,q)

def press_tab(k,fn,s,u,v,normal,variant,doubled=False,edge=False,previous=None):
    """A stamped ear picks up two thin panels. Carry its turned lip into
    the seam. Cupping is strongest on the stressed leading edge."""
    skew=k.rng.uniform(-.074,.074)
    if not edge and variant in (0,3,4):skew+=(-.159,.183,-.125)[(0,3,4).index(variant)]
    flip=1 if not edge else (-1 if u<.5 else 1)
    wid=(.022+.004*(variant%3)) if not edge else .0265
    off=k.rng.uniform(-.001,.00095)
    # Width along tab, distance from screw and height above local shield.
    if edge:
        stations=[(.006,-.012,.0008),(.012,-.008,.001),(.013,.0,.00155),
                  (.014,.015,.0014),(.015,.035,.001),(.015,.043,.0007)]
    else:
        stations=[(.017,-.033,.0004),(.020,-.030,.00055),(.020,-.024,.0027),
                  (.019,-.021,.0031),(.017,-.018,.0022),(.016,-.012,.0016),
                  (.0125,.003,.0014),(.010,.009,.0013),(.007,.012,.00085)]
    def point(x,y,h):
        if edge:
            return fn(u+flip*(y+x*skew)/.753,v+x/.563)+normal*h
        uu=u+(x+y*skew)/.753
        vv=v+y/.563
        if previous and vv<.022:
            # Pick up the neighbouring lip where it actually lies rather
            # than extending the receiving cover backwards past its edge.
            now=fn(uu,max(vv,.009))
            former=previous(uu,1+min(-.004,vv))
            cross=base.ease((vv+.009)/.021)
            pt=former.lerp(now,cross)
            h+=.00124+.0021*exp(-((vv+.005)/.012)**2)
            h*=1-.19*base.ease(vv/.022)
            return pt+normal*h
        return fn(uu,vv)+normal*h
    pack=.0011 if doubled else 0.
    vv=[]
    for w,y,z in stations:
        for t in (-1.,-.82,0.,.82,1.):
            vv.append(point(w*t*wid/.027,y,z+off*t*.38-.00034*t*t+pack))
    nf=len(stations)*5
    vv.extend([p-normal*.00125 for p in vv])
    ff=[(j,j+1,j+6,j+5) for j in range(nf-5) if j%5!=4]
    ff.extend([tuple(reversed([p+nf for p in face])) for face in ff])
    ids=list(range(5))+list(range(9,nf,5))+[nf-2,nf-3,nf-4]+list(range(nf-5,0,-5))
    for i,j in zip(ids,ids[1:]+ids[:1]):
        ff.append((i,i+nf,j+nf,j))
    mat=(k.haze if variant%5==0 else k.clip) if edge else (k.clip if variant%4 else k.dural)
    ob=k.mesh('Peripheral splice' if edge else 'Retaining tongue',vv,ff,mat,k.A)
    for i in range((len(stations)-1)*4):ob.data.polygons[i].use_smooth=True
    if doubled:
        # Second, slightly askew, flat tab packed UNDER a short one.
        def strip(a,b):
            x=(.038+.006*sin(variant*2.2))*(a-.5)-.003*b+.002*cos(2*variant)
            y=(.033+.003*sin(variant))*b-.017-.005*b**8*abs(2*a-1)**5
            return point(x,y,.00138-.00065*abs(a-.5)+.00035*sin(7*a+2*b+variant))
        quilt(k,'Doubled tongue',strip,6,6,k.silver if variant in (0,4) else k.clip,k.A,.00135,normal)
    side=(point(.003,0,0)-point(-.003,0,0)).cross(point(0,.003,0)-point(0,-.003,0)).normalized()
    if side.dot(normal)<0:side.negate()
    dzus(k,k.A,fn(u,v)+normal*(.00193+pack),side,.0053 if edge else .00576,
         k.edge if variant%3 else k.band,k.head if variant%4 else k.rim)


def flush_run(k,par,pts,n,r=.006,mat=None):
    """One batch of flush rivets or silver over-tape buttons."""
    n=V(n).normalized()
    u=n.orthogonal().normalized()
    v=n.cross(u)
    vv=[]; ff=[]
    for pt in pts:
        start=len(vv)
        rad=r*k.rng.uniform(.77,1.087)
        for R,h in ((1.1,-.25),(.9,.16)):
            vv.extend(V(pt)+rad*(R*(u*cos(j*tau/7)+v*sin(j*tau/7))+n*h) for j in range(7))
        ff.extend((start+j,start+(j+1)%7,start+7+(j+1)%7,start+7+j) for j in range(7))
        ff.append(tuple(range(start+7,start+14)))
    strip=k.mesh('Shield fasteners',vv,ff,mat or k.dural,par)
    if k.prefix=='EAGLE_Tank':
        strip.data.materials.append(k.head)
        strip.data.materials.append(k.satin)
        turn=int(abs(19*pts[0].z+14*pts[0].y))
        for i in range(len(pts)):
            choice=(i+turn)%9
            if choice in (1,3,6,7):
                for f in range(i*8,i*8+8):strip.data.polygons[f].material_index=1 if choice==1 else 2
    return strip

def hood(k):
    """Close the forward corners of the shared pressure shell. The front
    flanks now terminate beneath the 5056 panel return, not through it."""
    k.prefix='EAGLE_Canopy'
    k.omit('Canopy','Face tabs')
    for face in k.factory['Cheek']+k.factory['Front cowl']:
        for pt in face.data.vertices:
            if pt.co.z>5.5 and pt.co.y> -1.19:
                pt.co=V((1.246 if pt.co.x>0 else -1.246,-1.213,5.465))
            if abs(abs(pt.co.x)-.758)<.0001:
                pt.co.y=-1.216
        face.data.update()
    for s in (1,-1):
        a=V((s*.333,-2.13,5.685))
        b=V((s*.939,-1.28,5.788))
        c=V((s*.758,-1.216,6.04))
        d=V((0,-1.207,6.042))
        top=V((0,-2.13,5.685))
        q=a.lerp(b,.766)
        n=(b-a).cross(c-a).normalized()*s
        # The last upward turn of the cabin fairing is the edge in profile.
        def fold(u,v):
            p=a.lerp(b,u).lerp(c,v)
            return p+n*(.0038*sin(pi*u)*sin(pi*v)*sin(u*8+v*19+s))
        # Collapse the final ring just inside the edge to avoid degenerate quads.
        pressed(quilt(k,'Temple',lambda u,v:fold(u,v*.998),18,15,k.silver if s>0 else k.dural,k.A,.003,n),18,15,s,.73)
        up=V((0,-.368,.93))
        def crown(u,v):
            p=top.lerp(a,u).lerp(d.lerp(c,u),v)
            return p+up*(.0039*sin(pi*u)*sin(pi*v)*(sin(5*v-3*u)+.6*sin(16*u+5*v)))
        pressed(quilt(k,'Upper coaming',crown,22,16,k.dural,k.A,.008,up),22,16,s,.7)
        k.rod('Corner piping',a,c,.005,k.edge,k.A,14)
        k.tube('Break fold',[a,b,c],.0033,k.clip,k.A)
        k.rod('Rolled seam',c,d,.006,k.band,k.A)
        # A dark foil gasket compressed under the shoulder's turned edge.
        end=V((s*1.262,-1.212,5.485))
        rear=V((s*.763,-1.212,ROOF))
        def lining(u,v):
            p=rear.lerp(end,u)
            h=.004+(.0009*sin(153*u+v*2)+.0014*sin(55*u+v*3))*sin(v*pi)
            return p-Y*(.0003+.017*v)+V((s*.751,0,.661))*(h-.042*v*v)
        quilt(k,'Closure strip',lining,48,6,k.edge,k.A,.003,-Y)
        k.tube('Shrouded joint',[lining(t/26,.58) for t in range(27)],.0021,k.dural,k.A)
        for j in range(6):
            u=.112+.159*j
            dzus(k,k.A,fold(u,.039),n,.0046,k.silver,k.head)
        k.rod('Cabin seal',a,b,.0036,k.edge,k.A)
        if s>0:
            # Close the mitre of the three turned trims, sprung over the
            # end of the folded binding. One captive locking screw.
            axis=V((.751,0,.661))
            def cap(u,v):
                t=.042*u-.004
                x=t+.0024*v+.0034*abs(2*u-1)**4
                h=.0032+.0018*sin(pi*u)+.0011*sin(6*u+7*v)
                return rear.lerp(end,x)-Y*(.022*v-.009)+axis*(h-.015*v**3)
            mitre=quilt(k,'Mitre tab',cap,6,8,k.satin,k.A,.0028,axis)
            pressed(mitre,6,8,1.21,1.17)
            dzus(k,k.A,cap(.52,.33)+.00048*axis,axis,.0043,k.edge,k.head)
        # Retain the heater bus, give the angled outer film a glassy double edge.
        a,b,c=[V((s*x,y,z)) for x,y,z in sh.LM_WINDOW]
        center=(a+b+c)/3
        normal=(b-a).cross(c-a).normalized()*s
        pts=[]
        for u,v in ((a,b),(b,c),(c,a)):
            pts.extend(center.lerp(u.lerp(v,(j+.5)/6),1.093)+normal*.008 for j in range(6))
        flush_run(k,k.A,pts,normal,.0065,k.head)
        k.tube('Pane foil',[center.lerp(p,.92)+normal*.001 for p in (a,b,c)],.003,k.bronze,k.A,True,0)
    glass=bpy.data.materials.get('EAGLE_LM.UV outer film')
    p=glass.node_tree.nodes['Principled BSDF']
    p.inputs['Coat Weight'].default_value=.58
    p.inputs['Coat Roughness'].default_value=.08
    # At grazing incidence these coated panes darken toward blue.
    nd=glass.node_tree.nodes
    lk=glass.node_tree.links.new
    lw=nd.new('ShaderNodeLayerWeight')
    lw.location=(-610,210)
    mix=nd.new('ShaderNodeMixRGB')
    mix.location=(-344,320)
    mix.inputs[1].default_value=sh._rgba('364468')
    mix.inputs[2].default_value=sh._rgba('0D152D')
    lk(lw.outputs['Facing'],mix.inputs[0])
    coating=nd.new('ShaderNodeTexNoise')
    coating.inputs['Scale'].default_value=3.14
    coating.inputs['Detail'].default_value=2.8
    coating.location=(-937,-106)
    coords=nd.new('ShaderNodeTexCoord')
    coords.location=(-1164,-106)
    lk(coords.outputs['Object'],coating.inputs['Vector'])
    trans=nd.new('ShaderNodeValToRGB')
    trans.location=(-667,-155)
    ramp=trans.color_ramp
    ramp.elements[0].position=.294
    ramp.elements[0].color=(.37,.52,.74,1.)
    ramp.elements[1].position=.725
    ramp.elements[1].color=(1.,.943,.79,1.)
    lk(coating.outputs['Fac'],trans.inputs[0])
    tint=nd.new('ShaderNodeMixRGB')
    tint.location=(-148,280)
    tint.inputs[0].default_value=.74
    tint.blend_type='MULTIPLY'
    lk(mix.outputs[0],tint.inputs[1])
    lk(trans.outputs[0],tint.inputs[2])
    lk(tint.outputs[0],p.inputs['Base Color'])

def target(k):
    """Actual offset sight on its factory truss. Thin concentric lands
    with pale reflex indexes, a raised cruciform and two pairs of feet."""
    k.prefix='EAGLE_Target'
    k.omit('Index','Dock target','Sight bar','Stadia pole','Target studs')
    par=base.part('LM.Docking target')
    ink=k.mat('Anti-flare','121317',.08,.52,noise=57,bump=.000022)
    ivory=k.mat('Reflex','DFE3DE',.14,.37,noise=37,bump=.000024)
    # Keep the rim slender in profile, the black and white coplanar.
    k.cyl('Backing',(0,0,-.002),.266,.008,k.edge,par,n=112)
    lathe(k,'Beaded lip',par,[(.261,-.008),(.266,-.008),(.268,-.0065),(.269,-.005),
          (.269,.005),(.2685,.0068),(.267,.0075),(.262,.0075),(.261,.006),(.261,-.006)],
          k.dural,92,band={1:k.rim,3:k.silver,5:k.rim,6:k.white},closed=True)
    k.cyl('Reflective backing',(0,0,.0035),.263,.0057,ivory,par,n=128)
    lathe(k,'Index annulus',par,[(.181,.0063),(.181,.00661),(.123,.00661),(.123,.0063)],ink,128)
    k.cyl('Hub band',(0,0,.0065),.054,.0004,ink,par,n=80)
    k.cyl('Socket',(0,0,.0101),.028,.0071,k.head,par,n=48,bevel=.0012)
    k.cyl('Fibre bush',(0,0,.0175),.016,.012,k.gasket,par,n=36)
    for j in range(N_INDEX):
        a=tau*j/N_INDEX
        k.cyl('Reflex button',(.156*cos(a),.156*sin(a),.00696),.0077 if j%5 else .0087,
              .00093,ivory,par,n=14)
    k.rod('Stadia stem',(0,0,.018),(0,0,.341),.0091,k.edge,par,n=28,r2=.0074)
    for h in (.024,.038,.316):
        k.cyl('Stem ring',(0,0,h),.0116,.006,k.band,par,n=24)
    k.cyl('Cross hub',(0,0,.331),.014,.019,ink,par,n=32)
    for j in range(N_STADIA_ARMS):
        a=j*tau/N_STADIA_ARMS
        q=V((cos(a),sin(a),0))
        k.box('Cross bar',q*.07+Z*.337,(.133,.0195,.009),ink,par,(0,0,a),.0018)
        for i in range(DOTS_PER_ARM):
            k.cyl('Sight dot',q*(.019+i*.021)+Z*.34195,.0053,.0016,ivory,par,n=10)
    k.cyl('Stadia centre',(0,0,.343),.006,.003,k.white,par,n=18)
    # End plates and a pin where each strut meets the underside of the disc.
    for ob in k.factory['Target truss']:
        q=ob.rotation_quaternion
        # Dimensions may not have been evaluated yet when building headless.
        half=max(v.co.z for v in ob.data.vertices)
        a,b=ob.location-(q@Z)*half,ob.location+(q@Z)*half
        if a.z<b.z:a,b=b,a
        r=(a-b).normalized()
        seat=V((a.x,a.y,-.0128))
        k.box('Corner plate',seat,(.039,.051,.017),k.dural,par,(0,0,atan2(a.y,a.x)),.0028)
        k.rod('Shoulder cap',a-.057*r,a,.0214,k.edge,par,18,.024)
        k.rod('Crimp band',a-.06*r,a-.052*r,.022,k.band,par,18)
        # Intercept actual tilted shoulder. The feet align to its tangent.
        origin=V((.763,0,ROOF))-par.location
        n=V((.565,0,.499)).normalized()
        foot=b+r*((origin-b).dot(n)/r.dot(n))
        k.rod('Clevis boot',foot-.014*n,foot+.011*n,.046,k.coal,par,26,.039)
        # Low rolled flange and turned seat. The first pair crosses
        # the very bottom of S4 at grazing incidence.
        lathe(k,'Truss flange',par,[(.0375,.008),(.041,.009),(.042,.0104),(.042,.0144),
              (.0419,.0154),(.0404,.016),(.038,.0163),(.025,.0163),(.021,.0158)],
              k.dural,28,foot,n.to_track_quat('Z','Y'),{0:k.head,2:k.edge,4:k.rim,7:k.head})
        local=r.to_track_quat('Z','Y')
        lathe(k,'Shoe',par,[(.027,.003),(.028,.013),(.0275,.019),(.0258,.023),
              (.0238,.028),(.0227,.031),(.0227,.035),(.0223,.0362),(.021,.037),
              (.020,.038),(.019,.045)],k.head,24,foot,local,{6:k.band,9:k.gasket})
        lathe(k,'Coupling',par,[(.0213,.039),(.022,.0397),(.022,.043),
              (.021,.044),(.021,.057),(.0204,.061),(.0194,.063),(.017,.063)],
              k.dural,25,foot,local,{1:k.rim,4:k.edge,5:k.band})
        k.rod('Witness stripe',foot+r*.061,foot+r*.069,.0199,k.bronze,par,n=24)
        for sign in (1,-1):
            pt=foot+n*.016+Y*(.0324*sign)
            k.rod('Washer',pt-n*.001,pt+n*.001,.0056,k.edge,par,n=12)
            k.rod('Bolt',pt+n*.0009,pt+n*.004,.0041,k.head,par,n=6,r2=.0038)
        k.stockrod(ob,a,foot)


def edge_tape(k,par,a,b,n,width,m,th=.0018):
    """Narrow foil hem. Roll marks and ripples continue in the cloth's plane."""
    a,b,n=map(V,(a,b,n))
    angle=k.rng.uniform(0,2*pi)
    d=(b-a).normalized()
    u=d.cross(n).normalized()
    def strip(t,y):
        w=width*(y-.5+.035*sin(t*13+angle))
        f=.0008*cos(t*42+angle+y)+.0006*sin(29*t-3*y)
        return a.lerp(b,t)+w*u+n*(th+f*sin(pi*t))
    quilt(k,'Edge tape',strip,max(4,int((b-a).length/.034)),2,m,par,th,n)

def canopy_flanks(k):
    """The transition around each covered sphere. The darker apron runs
    behind the trussed target, tucked under the black tank shroud."""
    k.prefix='EAGLE_Flank'
    for s in (1,-1):
        direction=X*s
        for i,(y1,y2) in enumerate(((-1.214,-.76),(-.757,-.29),(-.29,.77),(.774,1.066))):
            def shield(u,v):
                # Folded back toward the pressure core near the deck.
                x=1.283-.027*v-.12*max(.0,1-6.0*v)
                y=y1+(y2-y1)*u
                z=3.91+1.576*v
                h=sin(u*pi)*sin(v*pi)*(.017*sin(10*v+1.2*i)+.006*cos(6*u+31*v+3*i))
                return V((s*(x+h),y,z))
            pressed(quilt(k,'Wall screen',shield,7,20,[k.warm,k.cool,k.straw,k.haze][i],k.A,.021,direction),7,20,i,.94)
            k.tube('Screen hem',[shield(0,t/18) for t in range(19)],.0047,k.edge,k.A,False,0)
            flush_run(k,k.A,[shield(.047,.085+.113*j) for j in range(9)],direction,.0083,k.head)
            if i in (0,3):
                def apron(u,v):
                    p=shield(u,v*(.31+.17*u))
                    return p+direction*(.014+.005*sin(11*u-6*v)*sin(v*pi))
                quilt(k,'Apron',apron,7,8,k.coal,k.A,.011,direction)
                k.tube('Apron edge',[apron(t/16,1) for t in range(17)],.004,k.dural,k.A,False,0)
                flush_run(k,k.A,[apron(.085+.14*j,.956) for j in range(7)],direction,.0079,k.dural)
            if i in (0,3):
                # Light alloy returns on the two upper corners.
                def return_lap(u,v):
                    return shield((1-u) if i==3 else u,.672+.313*u+.015*v)+direction*.0026
                quilt(k,'Wall lap',return_lap,18,3,k.silver,k.A,.002,direction)
        # Small parallel folded strips along the lower outboard edge.
        for j in range(2):
            a,b=V((s*1.252,-1.191,5.464-j*.029)),V((s*1.252,1.054,5.464-j*.029))
            edge_tape(k,k.A,a,b,direction,.017,k.edge if j else k.silver)
        # A covering between the screened-off cabin and the top of each bay.
        ridge=[(s*1.242,1.063,5.483),(s*.762,1.062,6.031),(s*.399,1.058,5.582),
               (s*1.063,1.09,5.102)]
        k.mesh('Rear return',ridge,[(0,1,2),(0,2,3)],k.coal,k.A)
        edge_tape(k,k.A,ridge[0],ridge[1],Y,.025,k.dural)

def tank_covers(k):
    """Asymmetric micrometeoroid screens round the two tank forms.
    Retain the original shrouds as backings. The covers inherit the same
    name prefix as the contract's S2 visibility target."""
    k.prefix='EAGLE_Tank'
    k.omit('Shroud rim','Seam','Shroud pins','Bolt','Tank flange')
    black_al=k.mat('Black anodic','252527',.27,.46,noise=28,bump=.00019)
    sheet_finish(black_al,1.21,.29,'acg_metal011',angle=1.19)
    worked_foil(k,black_al,1.64,.0097)
    worked_foil(k,k.coal,1.31,.0088)
    rnd=random.Random(SEED+25)
    blue_al=k.mat('Burnished 5056','C1C4B5',.52,.379,noise=14,bump=.00016)
    for ob in k.factory['Tank shroud']:
        s=1 if ob.data.vertices[0].co.x>0 else -1
        # shared loft radii, with independent kinks where the upper folds
        # turn to meet the fittings on opposite sides of the cabin
        c=(1.504 if s>0 else 1.396)
        h=4.564 if s>0 else 4.888
        stations=(c-.777,1.236,c+.174,c+.58)
        shape=[(.80,-.115),(.716,.327),(.298,.74),(-.247,.774),(-.737,.352),
               (-.778,-.205),(-.321,-.731),(.345,-.685)]
        end=[(.495,-.111),(.421,.281),(.165,.48),(-.21,.501),(-.474,.227),
             (-.488,-.152),(-.286,-.417),(.279,-.416)]
        rings=[]
        for j,x in enumerate(stations):
            ring=[]
            for i,(y,z) in enumerate(end if j==3 else shape):
                r=(.335,1.08,1.,1.)[j]
                if s<0:
                    z*=.94
                    y+=.037*sin(i*1.7)
                if j==1 and z>0 and s<0:r=.818
                if j==1 and z>0 and s>0:r=1.12
                if j==2:
                    x=stations[j]+.035*cos(2.93*i)
                ring.append(V((s*x,.021+r*y,h+r*z)))
            rings.append(ring)
        # Slight inset so the actual joins of the stretched external skins
        # cast shadows onto the solid substrate.
        me=ob.data
        backing=rings if s>0 else list(reversed(rings))
        for point,ref in zip(me.vertices,[p for row in backing for p in row]):
            point.co=V((ref.x-s*.018,.021+(ref.y-.021)*.966,h+(ref.z-h)*.959))
        me.update()
        for j in (1,2):
            for i in range(8):
                a,d=rings[j][i],rings[j][(i+1)%8]
                b,c=rings[j+1][i],rings[j+1][(i+1)%8]
                n=(d-a).cross(b-a).normalized()*s
                phase=(i*51.45+j*12.74)*s
                edge_pins=[(.027+rnd.uniform(-.008,.009),(l+.43)/6+rnd.uniform(-.027,.024)) for l in range(6)]
                long_pins=[(.115+.154*l+rnd.uniform(-.021,.019),.032+rnd.uniform(-.009,.014)) for l in range(6)]
                hero=s>0 and i in (1,2,3,4)
                def facet(u,v):
                    p=a.lerp(b,u).lerp(d.lerp(c,u),v)
                    h0=(.0082*sin(6.41*u+4*v+phase)+.0039*cos(17*v+6*u)
                        +.0026*abs(sin(19*u-14*v+phase)))*sin(pi*v)*sin(pi*u)
                    if hero:
                        for l in (2,4):
                            t=long_pins[l][0]
                            w=u-t+(.25+sin(phase+l))*(v-.03)
                            h0+=.0056*(exp(-411*w*w)-.529*exp(-232*(w-.086)**2))*exp(-6*v)
                        h0+=.0048*sin(17*u-15*v+phase)*exp(-5*u)*sin(pi*v)
                        h0+=.013*sin(pi*u)*sin(pi*v)*exp(-451*(v-.62+.29*u)**2)
                        h0+=.0078*exp(-439*(u-.27-.16*v)**2-6*v)
                        h0-=.0053*sin(pi*v)*abs(sin(11*v+6*u-2*phase))*exp(-4*(1-u))
                    return p+n*h0
                m=[black_al,k.coal,k.black,k.coal,black_al,k.black,k.coal,black_al][i]
                if s<0:
                    m=(k.haze if i%2 else k.straw) if i not in (4,5,6) else k.coal
                if s>0 and j==1 and i in (0,1):m=blue_al
                k.prefix='EAGLE_LM'
                nu,nv=(17,15) if hero else (9,8)
                pressed(quilt(k,'Tank shroud • jacket',facet,nu,nv,m,k.A,.008,n),nu,nv,phase,1.05)
                k.prefix='EAGLE_Tank'
                if j==2 or i in (0,3,4):
                    edge_tape(k,k.A,a,d,n,.012 if s>0 else .016,k.dural if i in (0,1,2,3) else k.head)
                if i%3!=0:
                    edge_tape(k,k.A,a,b,n,.008,k.edge if i in (4,5,6) else k.dural)
                if j==2 or i in (1,2,4):
                    # Two staggered runs of bright heads near the front.
                    flush_run(k,k.A,[facet(*point) for point in edge_pins],n,.0066,k.dural)
                    if i in (1,2,3,4):
                        flush_run(k,k.A,[facet(*point) for point in long_pins],n,.0069,k.clip)
                if hero and j==2 and i in (2,3):
                    # Short strips over the head of each loaded seam.
                    for m0 in (1,4):
                        u0=long_pins[m0][0]
                        def tuck(x,y):
                            return facet(u0+(x-.5)*.059+.011*y,y*.105)+n*(.0019+.0015*sin(pi*x)*cos(10*y+5*x))
                        quilt(k,'Retaining strap',tuck,4,5,k.head if m0==1 else k.coal,k.A,.002,n)
                        k.rod('Strap pin',tuck(.484,.319)-n*.003,tuck(.484,.319)+n*.0009,.0067,k.rim,k.A,8)
                if s>0 and i==1 and j==2:
                    # Pale triangular rabbet on the black hood, aft of the sight.
                    def visor(u,v):return facet(u*(.796-.76*v),v)+n*.003
                    quilt(k,'Triangular lap',visor,8,8,k.haze,k.A,.003,n)
                    k.tube('Lap hem',[visor(1,r/12) for r in range(13)],.0037,k.dural,k.A,False,0)
                if s>0 and j==1 and i==4:
                    def gap(u,v):return facet(.12+.063*u,v)+n*.0017
                    quilt(k,'Black tape',gap,2,10,k.bronze,k.A,.002,n)
        # A low, slightly eccentric ridge across the end plate. Two broad
        # facets under a narrow centre binding with an offset second lap.
        ends=rings[-1]
        n=s*X
        def ridge(v):
            return ends[2].lerp(ends[6],v)+n*(.012*sin(v*pi)+.003*sin(13*v)*sin(pi*v))
        for side in (-1,1):
            a,b,c=ends[2+side],ends[2+2*side],ends[(2+3*side)%8]
            def cap(u,v):
                rim=a.lerp(b,v*2) if v<.5 else b.lerp(c,v*2.-1.)
                drape=.0041*sin(11*u+7*v+side)+.0019*sin(24*v-u*4)
                drape+=.0019*sin(12*u-18*v)+.009*exp(-720*(u-.58+.31*v)**2-3*v)
                if s>0:
                    # The eccentric mount pulls into the cap. The far side is
                    # smoother where the doubled lap takes the strain.
                    f=v-.63+side*.069*u
                    drape+=.018*exp(-288*(f-.45*u)**2-4*u)
                    drape-=.012*exp(-620*(f+.208*u)**2-5*u)
                    drape+=.009*exp(-611*(f-.083*u)**2-5*u)
                    drape+=.006*(abs(sin(19*u-13*v+side))-.53)*exp(-52*(u-.126)**2)
                return ridge(v).lerp(rim,u)+n*(sin(pi*u)*sin(pi*v)*drape)
            k.prefix='EAGLE_LM'
            nu,nv=(21,36) if s>0 else (11,18)
            pressed(quilt(k,'Tank shroud • end',cap,nu,nv,(k.coal if side<0 else black_al)
                  if s>0 else k.straw,k.A,.005,n),nu,nv,side*1.76,1.2)
            if s>0:
                for il,(t,w) in enumerate(((.185,.032),(.281,.023),(.756,.026)) if side<0 else ((.108,.021),(.61,.031))):
                    def seal(x,y):
                        v=t+w*y+.017*x
                        return cap(.852+.14*x,v)+n*(.0029+.0016*sin(6*x+9*y))
                    quilt(k,'Seal tab',seal,4,3,k.satin if il!=1 else k.coal,k.A,.0021,n)
            k.prefix='EAGLE_Tank'
            flush_run(k,k.A,[cap(rnd.uniform(.927,.967),.077+.072*j+rnd.uniform(-.013,.012)) for j in range(13)],n,.0079,k.clip)
            flush_run(k,k.A,[cap(rnd.uniform(.036,.062),.067+.102*j+rnd.uniform(-.016,.017)) for j in range(9)],n,.0071,k.head if side>0 else k.dural)
            for r in (.028,.957):
                flush_run(k,k.A,[cap(t,r) for t in (.19,.43,.66,.91)],n,.00795,k.clip)
        for i in range(8):
            edge_tape(k,k.A,ends[i],ends[(i+1)%8],n,.014,k.head if i in (4,5,6) else k.dural)
        def binding(u,v):
            cross=(ends[6]-ends[2]).normalized().cross(n)
            return ridge(v)+cross*((u-.5)*.017)+n*.002
        quilt(k,'Cap seal',binding,3,37,k.edge if s>0 else k.dural,k.A,.002,n)
        if s>0:
            for y0,w in ((.137,.022),(.222,.028),(.71,.019),(.904,.025)):
                def doubler(u,v):
                    return binding((u-.5)*3.3+.5,y0+w*v+.0029*u)+n*(.003+.0009*cos(14*u+3*v))
                quilt(k,'Cap clip',doubler,6,3,k.head if y0>.5 else k.edge,k.A,.0039,n)
        centre=ridge(.63)
        k.rod('Thrust cover eyelet',centre-n*.004,centre+n*.003,.036,k.gasket,k.A,n=18)
        k.rod('Eyelet',centre+n*.002,centre+n*.006,.024,k.head,k.A,n=16)
        k.rod('Dimple',centre+n*.005,centre+n*.0064,.011,k.coal,k.A,n=12)

def bells(k):
    """Cold 100-lbf jets. Eight swaged ribs and a rolled reflective exit edge.
    All marks are fabrication or test temper. No deposition down the ship."""
    k.prefix='EAGLE_RCS'
    k.omit('Jet exit','Jet throat')
    bore=k.mat('Cobalt • inner throat','262327',.58,.39,noise=76,bump=.00006)
    casing=k.mat('Cobalt • turned','ADA9A5',.864,.232,noise=43,bump=.000025)
    heat=k.mat('Anneal','905E47',.835,.253,noise=60,bump=.000051)
    blue=k.mat('Temper blue','6C6075',.82,.234,noise=67)
    lip=k.mat('Rolled bead','E7E4DB',.94,.141,noise=55,bump=.000012)
    flash=k.mat('Lathe lands','C3B7A9',.89,.177,noise=29,bump=.000043)
    warm=k.mat('Anneal • honey','A5794D',.82,.256,noise=37)
    stains=(heat,blue,warm)
    # Indexed by the existing four motor directions on each arm.
    cache={}
    assert len(k.factory['Jet'])==N_QUADS*BELLS_PER_QUAD
    for i,jet in enumerate(k.factory['Jet']):
        colour=(i*13+i//3)%N_STAINS
        roll=stains[colour]
        seg=BELL_SEGMENTS if 8<=i<12 else (22 if i>=12 else 19)
        code=colour,seg
        if code in cache:
            k._obj('Ribbed bell',cache[code],O,O,jet)
            continue
        prof=[(.041,.02),(.043,.055),(.043,.061),(.038,.066),
              (.031,.069),(.030,.073),(.0311,.078)]
        mats={0:k.head,1:flash,2:k.edge,3:k.head,4:heat,5:roll}
        for j in range(N_RIBS):
            z=.084+.0174*j
            r=.0328+.00506*j
            l=len(prof)
            prof.extend([(r,z),(r+.00204,z+.00127),(r+.00228,z+.0031),(r+.00128,z+.0045)])
            mats[l]=flash
            mats[l+1]=roll if j in (2,3) else casing
            mats[l+2]=k.edge
            if j in (colour,colour+1) or (colour!=1 and j==6):
                mats[l+3]=roll
        ex=sh.LM_JET_D*.5
        j=len(prof)
        prof.extend([(ex-.00185,.2167),(ex-.00038,.2183),(ex,.2202),(ex-.00056,.22171),
                     (ex-.002,.222),(ex-.0039,.2213),(ex-.0043,.2191),
                     (.050,.149),(.027,.08),(.02,.068),(.012,.066),(.011,.027)])
        mats.update({j:flash,j+1:lip,j+2:lip,j+3:lip,j+4:lip,j+5:flash,
                     j+6:bore,j+7:bore,j+8:bore,j+9:k.dark,j+10:k.dark})
        ob=lathe(k,'Ribbed bell',jet,prof,casing,seg,band=mats)
        cache[code]=ob.data
    for jet in k.factory['Jet']:
        k.cyl('Dark nozzle seat',(0,0,.053),.025,.019,k.dark,jet,n=18)

def quad_wrap(k):
    """Folded Inconel and Pyromark sleeves. Leave the actual bells open.
    Each thermal mask radiates from a retaining wire at the root of a jet."""
    k.prefix='EAGLE_RCS'
    k.omit('Quad lap','Quad hood')
    soot=k.mat('Pyromark hood','28262A',.18,.535,noise=45,bump=.00139)
    gold=k.mat('Heat tape','BC8B53',.79,.246,noise=35,bump=.00063)
    # Use the same photographic folds as the main shroud, less
    # reflective on this portion directly beneath the engine bells.
    shroud=k.nickel.copy()
    shroud.name='EAGLE_RCS.Nickel around collar'
    m=shroud.node_tree.nodes
    m['Principled BSDF'].inputs['Base Color'].default_value=sh._rgba('9E958D')
    for nd in m:
        if nd.type=='BUMP':
            nd.inputs['Distance'].default_value*=.73
    for ob in k.factory['Thruster blanket']:
        ob.data.materials[0]=shroud
    for arm_id,arm in enumerate(k.factory['RCS quad']):
        sx=1 if arm.location.x>0 else -1
        sy=1 if arm.location.y>0 else -1
        for j,axis in enumerate((Z,-Z,sx*X,sy*Y)):
            top=j<2
            u=X if top or j==3 else Y
            v=axis.cross(u)
            origin=axis*(.146 if top else .124)
            film=shroud if (arm_id+j)%3==0 or j in (1,2) else soot
            if sx>0 and sy<0 and j==2:film=soot
            # Cutout held by a dark metal binding.
            phase=arm_id*2.66+j*3.8
            def wrap(t,s):
                a=t*tau
                d=u*cos(a)+v*sin(a)
                span=min(.124/max(.001,abs(cos(a))),(.123 if top else .146)/max(.001,abs(sin(a))))
                h=(.0025*sin(13*a+2.1*s)+.0033*abs(sin(11*a+phase+s*3))+
                   .0046*sin(5*a-5*s+phase)+.0018*cos(9*a-4*s+phase))*sin(pi*s)
                return origin+axis*(h+.0058+.0016*(1-s))+d*(.047*(1-s)+span*s)
            quilt(k,'Pierced blanket',wrap,40 if sx>0 else 28,7 if sx>0 else 5,film,arm,.012,axis)
            k.tube('Clamp',[wrap(t/26,0) for t in range(26)],.0034,gold if j==2 else k.head,arm,True,0)
            if sx>0 and j==2:
                # Protective foil folded in from the edge around the
                # warm collar. One quadrant stays Pyromark.
                for t0,sz,finish in ((.01,.29,shroud),(.307,.041,gold),(.804,.176,shroud)):
                    def fold_annulus(x,y):
                        t=t0+x*sz+.011*y
                        w=.23+.76*y
                        return wrap(t,w)+axis*(.004+.0017*cos(14*x-18*y))
                    quilt(k,'Throat apron',fold_annulus,11,4,finish,arm,.0046,axis)
            # Tapes pressed over just the outside corners.
            for f in ((.43,.91) if top else (.154,.696)):
                def sealed(t,b):
                    return wrap(f+.022*b+.0016*sin(t*7+phase),t)+axis*.00175
                quilt(k,'Taped splice',sealed,7,2,gold if j in (1,2) else k.dural,arm)
        # An uneven edge of thin overfolded insulation laces the two sides.
        corner=V((sx*.125,sy*.125,0.))
        out=V((sx,sy,0)).normalized()
        def crimp(t,b):
            u=2*b-1.
            p=corner-X*(sx*max(0,u)*.023)-Y*(sy*max(0,-u)*.022)
            return p+out*(.004+.002*sin(t*19-4*b)+.0038*abs(sin(29*t+arm_id+u)))+Z*(.287*t-.143)
        quilt(k,'Corner crimp',crimp,17,4,shroud,arm,.008,out)
        for step in (.043,.257,.742,.909):
            def binding(t,b):return crimp(step+t*.043+.007*b,b)+out*.0021
            quilt(k,'Splice tie',binding,2,4,k.bronze if step>.8 else gold,arm,.002,out)
        # Diagonal gusset and foil covers at the arm root.
        a,b,c,d=[V(p) for p in ((-.485*sx,-.216*sy,.144),(-.107*sx,-.152*sy,.154),
               (-.124*sx,.121*sy,.154),(-.462*sx,.072*sy,.163))]
        def top_lap(u,v):
            p=a.lerp(b,u).lerp(d.lerp(c,u),v)
            return p+Z*(.016*abs(sin(11*u-2*v+arm_id)*sin(8*v+5*u))*sin(u*pi))
        quilt(k,'Arm overwrap',top_lap,15,11,soot if sy<0 else k.nickel,arm,.021,Z)
        for l in (0,1):
            k.tube('Crimp',[top_lap(j/14,l) for j in range(15)],.0045,gold,arm,False,0)
        # Crinkled side return with an overlapping flap and two small tabs.
        # The underlying boom has a 0.25 radian sweep.
        rr=.25*sx*sy
        def flange(t,b):
            x=sx*(.185*t-.169*(1.-t))
            y=sy*(.161+.002*cos(29*t-3*b)+.008*abs(sin(11*t+14*b))+
                  .0071*abs(sin(17*t+2*b+arm_id))*sin(6*b))
            return V((-sx*.272+x*cos(rr)-y*sin(rr),-sy*.067+x*sin(rr)+y*cos(rr),
                      .133-.262*b+.005*sin(25*t+arm_id)*b))
        norm=V((-sy*sin(rr),sy*cos(rr),0))
        quilt(k,'Sleeve',flange,17,11,shroud,arm,.02,norm)
        def tab(t,b):
            return flange(t*.274+.486,b*.78+.02)+norm*(.005+.003*cos(b*13+4*t))
        quilt(k,'Return flap',tab,5,9,k.nickel,arm,.007,norm)
        for h in (.112,.481):
            def band(t,b):return flange(t*.143+.43,h+.08*b-.018*t)+norm*(.012-.003*(t-.77)**2)
            quilt(k,'Return strap',band,4,2,gold,arm,.009,norm)
        # Patches can cross a housing corner but never a nozzle throat.
        for j in range(5):
            t=.09+j*.159+k.rng.uniform(-.03,.03)
            def tab(u,v):return top_lap(t+u*.089,v*.137)+Z*.0025
            quilt(k,'Foil patch',tab,2,2,k.nickel if j!=1 else gold,arm,.002,Z)
        p=V((-.16*sx,-.072*sy,-.149))
        q=V((-.202*sx,-.009*sy,-.152))
        k.rod('Brace yoke',p,q,.022,k.band,arm,n=14)
        k.rod('Bolt',q-X*.028,q+X*.028,.012,k.head,arm,8)
        for h in (-.088,.09):
            p=V((-.11*sx,.103*sy,h))
            q=V((-.574*sx,-.041*sy,h-.037))
            k.rod('Folded binding',p,q,.011,k.bronze,arm,10)

def cabin(k):
    """Keep the forward trapezoid reflective. Close the seams that are
    seen in oblique views between the cabin and the gold return."""
    k.prefix='EAGLE_Cabin'
    for ob in k.factory['Trim']:
        p=ob.location
        r=max(pt.co.x for pt in ob.data.vertices)
        k.cyl('Brow collar',p+Y*.016,r*1.028,.036,k.edge,k.A,(pi/2,0,0),32)
    for pin in k.factory['Beacon pin']:
        pin.location.y+=.0064
        pin.scale.z=1.55
    # Machined ring over the unpowered tracker. Its window stays dark.
    lathe(k,'Tracking glass bead',k.A,[(.101,-.008),(.103,.001),(.101,.004),(.096,.005),
          (.082,.005),(.079,.004),(.078,-.003)],k.haze,64,(0,-2.145,4.974),(pi/2,0,0),
          {2:k.rim,5:k.head})
    for s in (-1,1):
        k.box('Root',(s*.254,-2.105,5.042),(.111,.015,.014),k.edge,k.A,(0,0,s*.024),.002)
        a=V((s*.492,-2.08,4.56))
        b=V((s*.334,-2.132,5.685))
        k.rod('Bright corner',a,b,.0165,k.clip,k.A,14)
        k.rod('End cap',a,a.lerp(b,.084),.0169,k.dural,k.A,12)
        # Thin high temperature splice running down the hatch stile.
        st=V((s*.491,-1.935,3.55))
        k.rod('Stile bead',st,a,.0123,k.bronze,k.A,14)
        k.rod('Handgrip back',st+Z*.07,st+Z*.85,.021,k.dural,k.A,14)
        for f in (.093,.35,.74,.937):
            k.rod('Stile strap',st.lerp(a,f),st.lerp(a,f+.03),.0143,k.edge,k.A,12)
        # The brow handholds sit down in the shadow at the hatch shoulders.
        start=V((s*.443,-1.914,4.285))
        end=start+Z*.147
        k.tube('Grip',[start,start-Y*.045,start-Y*.058+Z*.014,end-Y*.058-Z*.014,
                end-Y*.045,end],.01,k.dural,k.A,False,1)
        for pt in (start,end):
            k.rod('Handle seat',pt+Y*.018,pt-Y*.023,.021,k.head,k.A,n=18)
    k.omit('Handhold')
    for z in (3.595,4.458):
        k.box('Hatch strip',(0,-1.922,z),(.851,.014,.026),k.edge,k.A,bevel=.002)
    for ob in k.factory['Instruction strip']:ob.location.y+=.00055
    for ob in k.factory['Spine']:
        ob.data.materials[0]=k.coal
    # Ribbed underside of the aft bay, the centre bridge breaks the louvers.
    for x in (-1.037,-.018,1.037):
        k.box('Louver frame',(x,1.51,3.97),(.022,1.021,.039),k.dural,k.A,bevel=.0022)

def glazing(k):
    # The anti-reflection layer remains blue against the black cabin.
    # Use the two original window boundaries for thin inset seals.
    k.prefix='EAGLE_Cabin'
    film=bpy.data.materials['EAGLE_LM.UV outer film']
    nd=film.node_tree.nodes
    lk=film.node_tree.links.new
    p=nd.get('Principled BSDF')
    tr=nd.new('ShaderNodeBsdfTransparent')
    tr.location=(50,-402)
    tr.inputs[0].default_value=(.79,.84,1.,1.)
    mix=nd.new('ShaderNodeMixShader')
    mix.location=(373,200)
    mix.inputs[0].default_value=.325
    lk(p.outputs[0],mix.inputs[1]);lk(tr.outputs[0],mix.inputs[2])
    out=nd.get('Material Output');out.location=(600,220)
    lk(mix.outputs[0],out.inputs[0])
    for s in (1,-1):
        name='Armstrong' if s==1 else 'Aldrin'
        pane=base.part('LM.'+name+' glass')
        a,b,c=[V((s*x,y,z)) for x,y,z in sh.LM_WINDOW]
        origin=(a+b+c)/3
        n=(b-a).cross(c-a).normalized()*s
        boundary=[pt.co.copy() for pt in pane.data.vertices]
        # The outer frame stands over the original pressure pane. Keep the
        # height and view cone, close the channel over both glass edges.
        if s>0:
            graphite=k.mat('Window liner','1A191C',.38,.42,noise=78,bump=.00014)
            rolls=[(1.154,-.009),(1.143,.010),(1.115,.018),(1.063,.024),
                   (1.015,.0245),(.977,.023),(.956,.02),(.936,.007),(.934,.003)]
            verts=[origin.lerp(pt,r)+n*h for r,h in rolls for pt in boundary]
            m=len(boundary)
            faces=[(j*m+i,j*m+(i+1)%m,(j+1)*m+(i+1)%m,(j+1)*m+i)
                   for j in range(len(rolls)-1) for i in range(m)]
            frame=k.mesh('Pressure bezel',verts,faces,graphite,k.A,True)
            frame.data.materials.append(k.coal)
            frame.data.materials.append(k.edge)
            frame.data.materials.append(k.bronze)
            frame.data.polygons.foreach_set('material_index',
                [t for t in (0,1,0,1,0,1,0,3) for _ in range(m)])
            for i,(pa,pb) in enumerate(((a,b),(b,c),(c,a))):
                for j in range((5,5,6)[i]):
                    u=.11+.78*j/(4 if i!=2 else 5)+.009*sin(9.65*j+i)
                    q=origin.lerp(pa.lerp(pb,u),1.066)+n*.0231
                    k.rod('Bezel button',q-n*.005,q+n*.0031,.0069,
                          k.silver if (j+i)%3==1 else k.head,k.A,8,.0048)
                # Heater contact and rollover on the black frame.
                p0=origin.lerp(pa.lerp(pb,.12),.956)+n*.019
                p1=origin.lerp(pa.lerp(pb,.19),.956)+n*.019
                k.rod('Window bus',p0,p1,.0039,k.honey if i==2 else k.head,k.A,7)
            # Visible through the pressure pane at grazing angles.
            rim=[origin.lerp(pt,.967)-.017*n for pt in boundary]
            k.tube('Interior stop',rim,.0092,k.braid,k.A,True,0)
            for x,y in ((0,1),(2,0)):
                pa,pb=(a,b,c)[x],(a,b,c)[y]
                p0=origin.lerp(pa.lerp(pb,.103),.942)
                p1=origin.lerp(pa.lerp(pb,.829),.942)
                k.rod('Inner coaming',p0-n*.03,p1-n*.03,.014,k.coal,k.A,10)
        inner=[origin.lerp(pt,1.04)-n*.04 for pt in boundary]
        k.tube('Inner rebate',inner,.018,k.gasket,k.A,True,0)
        k.tube('Heater strip',[origin.lerp(pt,.896)-n*.00084 for pt in boundary],.002,k.clip,k.A,True,0)
        rings=boundary+inner
        m=len(boundary)
        faces=[(j,(j+1)%m,(j+1)%m+m,j+m) for j in range(m)]
        k.mesh('Window channel',rings,faces,k.edge,k.A)
        k.mesh('Dark inner light',inner,[tuple(range(m))],k.dark,k.A)
        eye=V((sh.LM_EYE[0]*s,*sh.LM_EYE[1:]))
        second=[eye.lerp(pt,sh.LM_LPD_PANES[-1]) for pt in boundary]
        k.mesh('Pressure light',second,[tuple(range(m))],film,k.A)
        k.tube('Pressure seat',second,.017,k.gasket,k.A,True,0)
        if s>0:
            # Faint, paired LPD scales behind the coated outer light.
            # The projector and the two-degree graduations use LM eye axes.
            eye=V(sh.LM_EYE)
            mark=k.mat('Etched reticle','79877F',.14,.47)
            for scale in sh.LM_LPD_PANES:
                def strike(h,degrees):
                    d=V((-sin(h*pi/180),-cos(degrees*pi/180),-sin(degrees*pi/180)))
                    return eye+d*(scale*(a-eye).dot(n)/d.dot(n))-n*.0002
                k.rod('Etch',strike(0,-2),strike(0,60),.00054,mark,k.A,6)
                for j in range(0,61,2):
                    width=7. if j in (0,50) else (2. if j%10==0 else 1.06)
                    k.rod('Reticle',strike(-width,j),strike(width,j),.00054,mark,k.A,6)


def sb_gimbal(k):
    """Steerable S-band elevation joint. X out along the yoke, Z along
    the axle. All hardware stowed, bearings at rest, feed coax captured."""
    k.prefix='EAGLE_Elevation'
    reflector=base.part('LM.Steerable S-band')
    k.omit('Steerable joint','S-band elbow','Elbow band')
    for nm in ('Rim','Elbow','Gimbal'):
        for ob in k.factory[nm]:
            if ob.parent==reflector:
                ob.hide_render=True
                ob.hide_viewport=True
    grey=k.mat('Cased drive','3A3936',.63,.368,noise=42,bump=.000083)
    steel=k.mat('Damper sleeve','ABA9A2',.79,.308,noise=75,bump=.000036)
    painted=k.mat('Shielded yoke','29272A',.36,.46,noise=48,bump=.00014)
    brite=k.mat('Burnished fins','7D796F',.78,.384,noise=51,bump=.00006)
    sheet_finish(brite,.206,.28,'acg_metal011')
    spun=k.mat('Lathe cut','78736B',.76,.392,noise=83,bump=.000042)
    d=reflector.rotation_euler.to_quaternion()@Z
    axle=V((.148,-.989,.021)).normalized()
    center=reflector.location-.155*d
    tip=V((-1.672,-.061,6.056))
    x=tip-center
    x=(x-axle*x.dot(axle)).normalized()
    rot=basis(x,axle.cross(x))
    y=rot@Y
    joint=k.empty('S-band pivot',center,rot,k.A)
    # Turned housing with one sleeve and seven fins integral to the drum.
    barrel=[(.034,-.082),(.092,-.082),(.099,-.078),(.101,-.074)]
    assignments={1:steel,2:grey}
    for i in range(N_GIMBAL_FINS):
        z=-.064+i*.0197
        r=.1165 if i in (0,6) else .1145
        j=len(barrel)
        barrel.extend([(.101,z),(.102,z+.0018),(r-.001,z+.003),(r,z+.004),
            (r,z+.006),(r-.001,z+.007),(.102,z+.008),(.101,z+.0097)])
        edge=brite if i in (0,2,3,6) else spun
        assignments.update({j+1:grey,j+2:spun,j+3:edge,j+4:grey if i in (1,4) else edge,j+5:spun if i in (1,3,4,5) else grey})
    j=len(barrel)
    barrel.extend([(.101,.072),(.097,.078),(.093,.082),(.035,.082)])
    assignments.update({j:grey,j+1:steel})
    lathe(k,'Heat fins',joint,barrel,grey,54,band=assignments,closed=True)
    # Root casting spans the foil-wrapped mast and both forks.
    k.rod('Bridge',(.174,0,-.106),(.174,0,.106),.047,painted,joint,n=36)
    k.rod('Boss',(.166,0,0),(.225,0,0),.054,grey,joint,n=32,r2=.072)
    k.rod('Saddle',(.219,0,0),(.251,0,0),.072,k.coal,joint,n=40,r2=.07)
    k.rod('Saddle strap',(.245,0,0),(.257,0,0),.073,k.band,joint,n=36)
    # Fluted sleeves read best when there's a dark inset behind each lip.
    for s in (-1,1):
        section=[(.173,-.043),(.211,-.021),(.211,.021),(.174,.044),
                 (.01,.074),(-.035,.066),(-.065,.035),(-.074,0),(-.065,-.035),(-.036,-.066),(.012,-.074)]
        pts=[(u,v,s*w) for w in (.084,.103) for u,v in section]
        n=len(section)
        faces=[tuple(range(n))[::-1],tuple(range(n,n*2))]
        faces.extend((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))
        if s<0:faces=[f[::-1] for f in faces]
        k.mesh('Yoke',pts,faces,painted,joint,bevel=.0026)
        def disc(label,x,z,r,t,mat,seg=36):
            k.cyl(label,(x,0,s*z),r,t,mat,joint,n=seg)
        disc('Shoulder',0,.084,.077,.011,k.head,48)
        disc('Dust cover',0,.104,.059,.005,grey,48)
        disc('Bezel',0,.108,.039,.006,steel)
        disc('Washer',0,.112,.033,.004,k.gasket)
        disc('Cap',0,.115,.031,.004,k.head,12)
        disc('Recess',0,.117,.014,.001,k.coal,8)
        disc('Locating pin',.17,.108,.023,.008,grey)
        disc('Pin head',.17,.113,.017,.007,steel,6)
        for j in range(6):
            a=(j+.22)*tau/6
            k.cyl('Cover screw',(.049*cos(a),.049*sin(a),s*.108),.005,.005,k.clip,joint,n=8)
        k.box('Web rib',(.107,0,s*.105),(.098,.019,.006),grey,joint,bevel=.0013)
        if s>0:
            for theta in (.23,3.365):
                a,b=(V((.049*cos(t),.049*sin(t),.1093)) for t in (theta,theta+pi/3))
                d=(b-a).normalized()
                u=Z.cross(d)
                for w in (-1,1):
                    line=[a.lerp(b,t/21)+u*(.00053*w*cos(2.5*t))+Z*(.00062*w*sin(2.5*t)+.0013*sin(pi*t/21)) for t in range(22)]
                    k.tube('Lock wire',line,.00061,k.band,joint,False,0)
    # Real cabling is restrained to the inside of the fork, no swinging loop.
    points=[(.283,-.029,.063),(.258,-.041,.082),(.215,-.048,.101),(.181,-.047,.113),
            (.132,-.05,.116),(.083,-.056,.117),(.058,-.053,.116),(.036,-.047,.11)]
    k.tube('Drive lead',points,.0055,k.gasket,joint,False,1)
    for i in (2,4,6):
        p=V(points[i])
        t=(V(points[i+1])-V(points[i-1])).normalized()
        k.rod('Lead binding',p-t*.006,p+t*.006,.008,k.band if i==2 else k.edge,joint,10)
        k.rod('Retainer',p,p-V((0,-.014,.024)),.0055,steel,joint,10)
    p1=V((-.846,-.045,5.763))
    p2=center+x*.229
    k.stockrod(base.part('LM.S-band mast'),p1,p2)
    k.stockrod(base.part('LM.S-band brace'),(-1.087,-.824,5.66),p1.lerp(p2,.918))
    axis=(p2-p1).normalized()
    for t,m in ((.27,k.head),(.345,k.band),(.732,k.head),(.765,k.nickel)):
        p=p1.lerp(p2,t)
        k.rod('Arm strap',p,p+axis*.012,.066,m,k.A,26)
    # The shallow pan has an unpainted rolled edge and a load-spreading pad.
    r=sh.LM_SBAND_D*.5
    lathe(k,'Returned rim',reflector,[(r-.007,.0632),(r-.0017,.064),(r+.001,.0665),
          (r+.001,.069),(r-.0005,.0712),(r-.004,.0716),(r-.005,.070),(r-.005,.068)],
          steel,152,band={1:brite,2:k.dural,4:k.rim,6:grey},closed=True)
    lathe(k,'Load flange',reflector,[(.068,-.081),(.075,-.048),(.087,-.034),(.091,-.028),
          (.092,-.021),(.11,-.011),(.128,-.005),(.132,-.002),(.132,.011),(.128,.0128),
          (.118,.0129),(.111,.0103),(.097,.009),(.031,.004)],painted,72,band={3:grey,6:steel,7:k.coal})
    for j in range(12):
        angle=(j+.35)*tau/12
        p=base.polar(.119,angle*360/tau,-.009)
        k.rod('Pan retainer',p,p+Z*.012,.0053,k.head,reflector,8)
        if j in (0,1,3,4,6,10,11):
            k.rod('Seat washer',p+Z*.0019,p+Z*.008,.0083,k.edge if j!=4 else k.clip,reflector,12)
        if j in (0,5):
            k.rod('Torque seal',p-.001*Z,p+.009*X-.002*Z,.00145,k.bronze,reflector,7)
    # A stamped hat section links each pressed pad to the hub, down the
    # back of the pan. The three ends lie on the existing folded tabs.
    for j in range(3):
        a=(j+.16)*tau/3
        d=X*cos(a)+Y*sin(a)
        tang=Z.cross(d)
        def spine(t,b):
            r=.121+.196*t
            w=(.016-.006*t)*(2.*b-1)
            h=.069*(r/.33)**2-.00154
            h-=.0057*max(.0,1.-abs(2*b-1)*1.58)*(.9+.18*sin(t*pi))
            h-=.0012*(1-t)**7
            return d*r+tang*w+Z*h
        quilt(k,'Radial gusset',spine,12,6,painted,reflector,.00165,-Z)
        for t0 in (.146,.918):
            p=spine(t0,.5)
            n=(d*(.17+t0*.23)-Z).normalized()
            k.rod('Gusset foot',p-.008*n,p+n*.00068,.0082,grey,reflector,12)
            k.rod('Boss screw',p,p+n*.0022,.0041,k.head,reflector,8,.0038)
        def strop(u,v):
            r=.293+.031*v
            w=.015*(2*u-1)+.003*v*sin(j+2)
            h=.069*(r/.33)**2-.0024-.0011*sin(11*u+3*v)
            return d*r+tang*w+Z*(h-.00725*max(0,1-abs(w)*88))
        q=quilt(k,'Skew strap',strop,6,4,k.satin if j!=1 else k.edge,reflector,.00176,-Z)
        pressed(q,6,4,j,1.)
    # The head end of each feed leg is backed by a small pad.
    for j in range(3):
        a=(j+.75)*tau/3
        p=V((.85*r*cos(a),.85*r*sin(a),.05))
        k.rod('Pad',p-Z*.004,p+Z*.007,.012,grey,reflector,n=14)
        k.rod('Boss',p+Z*.007,p-Z*.007,.006,k.head,reflector,n=12)


def forecheeks(k):
    """Lay up thermal shields across the pressure shell. Interpolate through
    the existing glazing, deck and hip stations. A second seam follows the
    compound surface below each eye."""
    k.prefix='EAGLE_Forehead'
    k.omit('Upper arc','Window velvet','Side shield','Face seam')
    eclipse=k.mat('Matte sunshade','171718',.11,.58,noise=45,bump=.00052)
    sheet_finish(eclipse,.93,.27,'acg_metal011')
    eclipse.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.21
    for ob in k.factory['Window velvet']:
        corners=[pt.co.copy() for pt in ob.data.vertices]
        if len(corners)==3:
            ob.data.materials[0]=eclipse
            ob.hide_render=ob.hide_viewport=False
            continue
        a,b,c,d=corners
        n=(b-a).cross(d-a).normalized()
        if n.y>0:n=-n
        def mask(u,v):
            w=.0064*sin(pi*u)*sin(pi*v)*cos(8*u+13*v)+.0024*abs(sin(19*v+6*u))*sin(pi*v)
            return a.lerp(b,u).lerp(d.lerp(c,u),v)+n*w
        quilt(k,'Window surround',mask,11,7,eclipse,k.A,.002,n)
    for arc,side in zip(k.factory['Upper arc'],k.factory['Side shield']):
        u,t,r,q,p=[v.co.copy() for v in arc.data.vertices]
        a,b,c,d=[v.co.copy() for v in side.data.vertices]
        s=1. if u.x>0 else -1.
        n=(t-u).cross(p-u).normalized()*s
        def brow(x,y):
            h=(.0076*sin(10*x+4*y+s)+.0042*cos(17*x-5*y))*sin(x*pi)*sin(y*pi)
            h+=.0047*abs(sin(17*x-2*y+s))*exp(-6*y)
            h-=.0079*exp(-((x-.628-.13*y)/.043)**2-3.43*y)
            return u.lerp(t,x).lerp(p.lerp(q,x),y)+n*h
        pressed(quilt(k,'Sunshade',brow,26,13,k.warm if s>0 else k.cool,k.A,.004,n),26,13,s,1.14)
        cnormal=(r-t).cross(q-t).normalized()*s
        def corner(x,y):
            p0=t.lerp(r,x).lerp(q,.999*y)
            relief=sin(pi*x)*sin(pi*y)*(.0073*sin(6*x+11*y)+.0061*cos(5*y-13*x))
            return p0+cnormal*relief
        pressed(quilt(k,'Sunshade corner',corner,10,10,k.cool,k.A,.007,cnormal),10,10,5.17,.92)
        if s>0:
            # Thin guard lip and an offset reinforcing ear at the
            # junction of the pressed brow and shoulder return.
            def strap(u,v):
                point=corner(.922+.078*u,.994*v)
                return point+cnormal*(.00156+.00121*sin(7*u+18*v))
            quilt(k,'Shroud roll',strap,3,16,k.edge,k.A,.00148,cnormal)
            k.rod('Joint bead',r,q,.0063,k.dural,k.A,9)
            k.rod('Outer radius',r,t,.0059,k.head,k.A,10)
            edge_tape(k,k.A,corner(.914,.083),corner(.978,.27),cnormal,.025,k.satin,.0041)
            edge_tape(k,k.A,brow(.876,.232),brow(.963,.228),n,.032,k.satin,.0035)
            for i in (.133,.207,.474,.694,.826):
                anchor=brow(i,.928)
                k.rod('Shade stud',anchor-n*.005,anchor+n*.005,.0081,k.head,k.A,9,.0069)
            for x0 in (.145,.729):
                def guard_patch(a,b):
                    point=brow(x0+.021*a+.007*b,.858+.138*b)
                    return point+n*(.0027+.0011*sin(9*a+5*b))
                quilt(k,'Folded guard',guard_patch,3,4,k.clip if x0<.5 else k.satin,k.A,.0027,n)
        k.rod('Pressed break',t,q,.004,k.edge,k.A,8)
        k.rod('Under lip',u,t,.009,eclipse,k.A,10)
        flush_run(k,k.A,[brow(x,.062) for x in (.06,.204,.355,.589,.833,.93)],n,.007,k.head)
        k.rod('Shade retainer',brow(.924,.01),brow(.985,.31),.009,k.edge,k.A,10)
        if s>0:
            # Inspection port on the commander's side, above the brow.
            o=brow(.341,.615)
            n=(brow(.351,.615)-o).cross(brow(.341,.625)-o).normalized()
            k.rod('Inspection plug',o-n*.01,o+n*.01,.041,k.head,k.A,28)
            k.rod('Recess',o+n*.008,o+n*.012,.030,k.dark,k.A,28)
            k.rod('Plug centre',o+n*.012,o+n*.014,.021,k.gasket,k.A,12)
        n=(b-a).cross(a-d).normalized()*s
        def knee(x,y):
            h=sin(pi*y)*sin(pi*x)*(.0087*cos(10*x+7*y+2*s)+.009*sin(7*y-s*x*4)+.0042*abs(sin(13*x-17*y)))
            h+=.0051*sin(17*x-3*y)*exp(-45*(y-.54)**2)
            return a.lerp(b,x).lerp(d.lerp(c,x),y)+n*h
        pressed(quilt(k,'Lower cover',knee,16,17,k.straw if s>0 else eclipse,k.A,.004,n),16,17,2*s,1.08)
        def cross(x):return knee(x,.504+.056*x)
        k.tube('Lower seam',[cross(x/17) for x in range(18)],.0052,k.edge,k.A,False,0)
        flush_run(k,k.A,[knee(x,.529+.056*x) for x in (.055,.181,.46,.702,.925)],n,.0076,k.head)
        k.tube('Top seal',[knee(x/15,.004) for x in range(16)],.0054,k.clip,k.A,False,0)
        flush_run(k,k.A,[knee(x,.025) for x in (.032,.157,.294,.561,.735,.884,.967)],n,.0062,k.edge)
        for x in (.104,.585,.862):
            edge_tape(k,k.A,knee(x,.485+.056*x),knee(x+.009,.524+.056*x),n,.025,k.dural,.0039)
        # Set each shield fitting at the sheet's tangent.
        o=knee(.352,.68)
        for name in ('Shield cap','Shield fitting'):
            ob=next(obj for obj in k.factory[name] if obj.location.x*s>0)
            ob.location=o+n*(.041 if name=='Shield cap' else -.008)
            k.rotate(ob,n.to_track_quat('Z','Y'))
        k.rod('Fairlead',o-n*.011,o+n*.009,.052,k.edge,k.A,24)
    # Shield the cabin jamb without closing off the deep orange reveal.
    for s in (-1,1):
        x=.491*s
        def jamb(u,v):
            return V((x+s*(.003+.006*abs(sin(8*u+17*v))*sin(pi*v)),
                 -1.887+.254*u,3.606+.85*v))
        quilt(k,'Jamb insulation',jamb,6,14,k.bronze,k.A,.009,s*X)
        edge_tape(k,k.A,jamb(.08,0),jamb(.08,1),X*s,.028,k.tape)

def hatch_cover(k):
    """Pale door, two unequal fittings. The right-hand cover stops short
    of the hinge seal. The smaller fitting is still predominantly gold."""
    k.prefix='EAGLE_Hatch'
    umber=k.mat('Oxide cover','513834',.58,.39,noise=43,bump=.00013)
    sheet_finish(umber,.42,.31,'acg_metal011')
    for ob in k.factory['Hatch fitting']+k.factory['Hatch hub']:
        if ob.location.x>0:
            ob.data.materials[0]=umber
    for ob in k.factory['Hatch fastener']:
        if ob.location.x>0:
            ob.material_slots[0].link='OBJECT'
            ob.material_slots[0].material=k.head
    for fitting in k.factory['Hatch fitting']:
        o=fitting.location.copy()
        right=o.x>0
        r=.128 if right else .083
        baseplate=k.head if right else k.band
        lathe(k,'Escutcheon',k.A,[(r-.002,-.011),(r+.002,-.007),
              (r+.002,.008),(r-.001,.012),(r-.007,.012),(r-.009,.008)],
              baseplate,36,o,(pi/2,0.,0.),{3:umber if right else k.bronze})
        if right:
            # D-shaped flush plate on the side with the thicker hub.
            def guard(u,v):
                a=1.025+u*(tau-2.05)
                x=r*cos(a)*.942
                return o+V((.06+v*(x-.06),-.026-.004*v*(1-v),v*r*sin(a)*.942))
            outer=[guard(i/33,1) for i in range(34)]
            inner=[p+Y*.019 for p in outer]
            ff=[(i,(i+1)%34,(i+1)%34+34,i+34) for i in range(34)]
            k.mesh('Flashed cover',outer+inner,ff+[tuple(range(34))],umber,k.A)
            k.rod('Tongue',outer[0],outer[-1],.0052,k.bronze,k.A,10)
            flush_run(k,k.A,[outer[j].lerp(o-Y*.026,.18) for j in (2,9,18,26,31)],-Y,.007,k.head)
            p=o-.027*Y-.018*X
            k.rod('Latch socket',p+.004*Y,p-.004*Y,.025,k.dark,k.A,18)
            k.rod('Latch',p-.004*Y,p-.009*Y,.017,k.head,k.A,6)
            k.box('Latch shadow',p-Y*.009,(.02,.0015,.004),k.gasket,k.A,(0,1.36,0))
        else:
            lathe(k,'Dog seat',k.A,[(.028,.008),(.028,.019),(.023,.02),(.019,.021)],
                  k.bronze,24,o,(pi/2,0,0),{1:k.band})
    for hinge in k.factory['Hinge']:
        p=hinge.location-Y*.026
        k.rod('Pintle',p-Z*.071,p+Z*.071,.013,k.head,k.A,12)
        for dz in (-.062,-.018,.03):
            k.rod('Knuckle',p+Z*dz,p+Z*(dz+.033),.017,k.rim,k.A,12)


def radar(k):
    """Rendezvous antenna in stow. Both sloping braces meet on the cabin
    side of the reflector, the azimuth fork carries the drive over the lip."""
    k.prefix='EAGLE_Radar'
    dish=base.part('LM.Rendezvous radar')
    optic=dish.rotation_euler.to_quaternion() @ Z
    axis=dish.location-optic*.096
    alum=k.mat('Stow pins','888376',.75,.315,noise=32,bump=.000059)
    # Shared reflector and feed. The drive stays behind the reflective face.
    for nm in ('Gimbal','Elbow'):
        for o in k.factory[nm]:
            if o.parent==dish:
                o.data.materials[0]=k.black
                if nm=='Gimbal':
                    o.location.z=-.085
                    o.scale.z=.89
    k.stockrod(k.factory['Radar hinge'][0],axis-X*.184,axis+X*.184)
    for s in (-1,1):
        w=X*s
        corner=V((s*.159,-1.579,sh.LM_RADAR_Z+.024))
        p=axis+w*.151
        for nm,foot in (('Radar yoke',(s*.194,-2.014,5.765)),('Radar tripod',(s*.294,-1.349,5.971))):
            obj=next(o for o in k.factory[nm] if o.location.x*s>0)
            shoe=V(foot)
            k.stockrod(obj,shoe,corner)
            obj.scale.x=obj.scale.y=.86
            vec=(corner-shoe).normalized()
            k.rod('Foot',shoe-vec*.02,shoe+vec*.054,.029,k.coal,k.A,12,.026)
            k.rod('Crimp',shoe+vec*.052,shoe+vec*.069,.025,k.head,k.A,12)
            k.rod('Socket',corner-vec*.087,corner,.024,k.coal,k.A,14,.031)
        # Inner forks, thickened where the carrier bears on the axle.
        k.rod('Stow fork',corner,p,.034,k.coal,k.A,18,.043)
        k.rod('Fork sleeve',corner.lerp(p,.178),corner.lerp(p,.24),.037,k.head,k.A,18)
        k.rod('Fork joint',corner-w*.058,corner+w*.047,.042,k.black,k.A,18)
        k.rod('Pivot bolt',corner+w*.04,corner+w*.052,.024,alum,k.A,9)
        k.rod('Pivot cap',corner+w*.051,corner+w*.055,.019,k.gasket,k.A,9)
        k.rod('Spindle',p-w*.021,p+w*.038,.061,k.coal,k.A,24)
        k.rod('Bright collar',p+w*.034,p+w*.042,.056,alum,k.A,24)
        k.rod('Hub',p+w*.041,p+w*.054,.041,k.head,k.A,24,.032)
        k.rod('Trunnion',p+w*.052,p+w*.059,.022,k.dark,k.A,8)
        rr=[p+w*.042+.046*(Z*cos(tau*i/6)+Y*sin(tau*i/6)) for i in range(6)]
        flush_run(k,k.A,rr,w,.0061,k.head)
        if s<0:
            # The drive return is bound to the inboard fork.
            k.tube('Feed line',[corner-Z*.127+X*.026+Y*.042,corner-Z*.079+X*.047,
                    corner-Z*.02+X*.07,corner+Z*.018+X*.059,corner.lerp(p,.38)+Z*.051+X*.028,
                    corner.lerp(p,.79)+Z*.06,p+Z*.044],.009,k.gasket,k.A,False,0)
    k.rod('Bearing bridge',(-.159,corner.y,corner.z),corner,.034,k.black,k.A,16)
    # Shallow spun bead on the motor end. The optical face stays clear.
    lathe(k,'Motor casing',dish,[(.05,-.187),(.08,-.187),(.087,-.182),(.089,-.176),
       (.089,-.17),(.086,-.166),(.086,-.14),(.112,-.125)],k.coal,42,band={2:alum,4:k.head})
    k.cyl('Cover',(0,0,-.186),.052,.01,k.black,dish,n=28)
    for z in (-.131,-.059,-.029):
        k.cyl('Motor band',(0.,0.,z),.118,.006,k.head,dish,n=40)
    for i in range(6):
        phi=(i+.5)*tau/6.
        d=X*cos(phi)+Y*sin(phi)
        def stiff(t):
            r=.113+(.302-.113)*t
            return d*r+Z*(.069*(r/.305)**2-.00596-.02*(1.-t)**3)
        k.tube('Backing rib',[stiff(j/7) for j in range(8)],.006,k.dural,dish,False,0)
        k.rod('Return',stiff(.012),stiff(.23),.011,k.head,dish,10,.008)
        k.cyl('Driver screw',.065*d-.189*Z,.006,.008,k.head,dish,n=8)
    k.cyl('Feed lip',(0.,0.,.231),.044,.009,alum,dish,n=32)
    k.cyl('Horn recess',(0.,0.,.236),.038,.004,k.dark,dish,n=28)


def build():
    k=Flight()
    clearances(k)
    shoulder(k)
    roof(k)
    guard(k)
    cable_runs(k)
    reflector_tabs(k)
    overhead(k)
    aerials(k)
    alloys(k)
    hood(k)
    target(k)
    canopy_flanks(k)
    tank_covers(k)
    bells(k)
    quad_wrap(k)
    cabin(k)
    glazing(k)
    sb_gimbal(k)
    forecheeks(k)
    hatch_cover(k)
    radar(k)
    foil_motion(k)
