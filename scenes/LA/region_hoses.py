"""A / Arm 2. Slack between the fixed yoke and the quick-disconnect plate.

All dimensions are metres. Work in the Arm2 axes translated to the tip,
so the yoke stays at Y=2.30. Rest shape = retracted, no acceleration.
Each part of the sleeve, hardware and fabric rides the same arclength and
cross-section basis as its host. The meshes are baked to ordinary shape keys.
"""
import math
from math import pi, tau, sin, cos
import numpy as np
import bpy
import base
import shared as s

SEED = 390269
RUNS = ('Lagging','Braid','Conduit','Neoprene','Lagging',
        'Conduit','Neoprene','Braid','Neoprene')
COUNT = len(RUNS)
BOOTS = (0,4,8)
# Corrugation counts, moulded strain-relief flutes and embossed clamp tails
CORRUGATIONS = {2:132, 5:116}
# More sides on the smooth exposed black silhouettes
SIDES = (26,24,20,32,29,22,30,24,40)
FRAY = ((0,1,2,5),(1,4,6),(0,2,3,4,6))
BELLOWS = (.013,.040,.068,.095,.120,.145,.166)
PRESSINGS = ((4,5),(5,6),(3,4),(4,6))
BANDS = ((0,.474),(4,.904),(4,1.792),(8,.673))
TIES = ((0,1,.633,.710),(6,7,.510,.545))
DEW = ((0,.448,-2.52,7),(4,.876,-1.57,11),(8,.648,-1.82,14),(8,.642,-.73,5))
# Hose stations in local bridge X,Y at Z=.415, Z=.74, crown XYZ,
# then down through Z=.807 and .420 on the fixed side. The outside
# hoses swing wide to clear the jumper cages. Ends come from base.
ROUTES = (
    (-.674,.921, -.743,.919, -.757,1.490,1.157, -.784,2.470, -.756,2.383),
    (-.579,.943, -.637,.928, -.556,1.472,1.175, -.403,2.141, -.397,2.268),
    (-.522,1.035,-.547,1.021,-.453,1.551,1.222, -.290,2.198, -.288,2.306),
    (-.428,1.070,-.443,1.055,-.294,1.517,1.158, -.154,2.301, -.148,2.403),
    (-.291,1.040,-.276,.959, -.167,1.530,1.329, -.006,2.132, 0.,2.167),
    (-.156,1.083,-.113,1.067, .039,1.656,1.273,  .144,2.353, .144,2.403),
    (-.043,1.076, .035,1.071, .212,1.626,1.122,  .279,2.232, .286,2.307),
    ( .042,1.019, .103,1.034, .321,1.453,1.253,  .402,2.189, .397,2.279),
    ( .135,1.083, .258,.970,  .558,1.641,1.420,  .788,2.562, .761,2.398),
)
# Only bare necks have to pass through the closer pitch of the manifold.
INLETS = (.036,.022,.034,.035,.045,.038,.031,.022,.036)
OUTLETS = (.040,.022,.034,.035,.052,.038,.032,.022,.040)
# Shape key reference travel at the crown in metres.
SWING = .065
BRAKE = .095

def unit(v):
    return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1.e-10)

def ease(t):
    t=np.clip(t,0.,1.)
    return t*t*(3-2*t)

def spline(p):
    """Natural interpolating cubic. Evaluate nearly uniformly along the hose."""
    p=np.asarray(p)
    n=len(p)
    d=np.linalg.norm(np.diff(p,axis=0),axis=1)
    u=np.r_[0.,np.cumsum(d)]
    a=np.eye(n)
    b=np.zeros((n,3))
    for i in range(1,n-1):
        a[i,i-1:i+2]=d[i-1],2*(d[i-1]+d[i]),d[i]
        b[i]=6*((p[i+1]-p[i])/d[i]-(p[i]-p[i-1])/d[i-1])
    z=np.linalg.solve(a,b)
    t=np.linspace(0.,u[-1],1025)
    k=np.minimum(n-2,u.searchsorted(t,side='right')-1)
    s=(t-u[k])[:,None]/d[k,None]
    h=1.-s
    return h*p[k]+s*p[k+1]+d[k,None]**2/6*((h**3-h)*z[k]+(s**3-s)*z[k+1])

def same_length(raw,arc,weight):
    """Redistribute slack as the carriage moves. Adjust crown height until
    the total centreline has its cut length, then re-sample by arclength.
    Leave the couplers at both ends rigid.
    """
    goal=arc[-1]
    pts=raw.copy()
    for i in range(6):
        lines=np.diff(pts,axis=0)
        current=np.linalg.norm(lines,axis=1)
        error=current.sum()-goal
        if abs(error)<1.e-7:break
        deriv=np.dot(lines[:,2]/current,np.diff(weight))
        if abs(deriv)<.02:break
        pts[:,2]-=weight*np.clip(error/deriv,-.26,.26)
    distances=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]
    t=arc*distances[-1]/goal
    return np.array([np.interp(t,distances,q) for q in pts.T]).T


class Run:
    def __init__(self,j):
        arm=base.lut('Arm2')
        self.j=j
        self.radius=base.LOOP_RADII[j]
        c,s=cos(arm['connected']),sin(arm['connected'])
        f,b=base.loop_ends(j)
        self.rigid=np.array((s,c,0))*base.PULL
        x,y,z=f
        y+=base.PULL
        start=np.array([x*c+y*s,y*c-x*s,z])
        end=np.array([b[0],b[1]+arm['length'],b[2]])
        self.start,self.end=start,end
        a,b,c,d,e,f,g,h,i,k,l=ROUTES[j]
        # Turn inboard clear of the piston ears at each outer gland.
        p=(start+np.array([a,b,.415]))*.5
        p[0]+=(.030 if j==0 else -.037 if j==8 else .014 if j==1 else 0)
        p[1]+=(.017 if j in (2,3,4,5,6) else 0)
        back=np.array([k,l,.420])
        # Wider bights stay flatter longer than the signal conduits.
        flat=(.339,.28,.266,.227,.307,.303,.254,.24,.30)[j]
        mid=np.array([e,f,g])
        steer=unit(np.array([(h-c)*.55,i-d,0.]))
        path=spline([start,p,(a,b,.415),(c,d,.740),
                     mid-steer*flat-(0,0,.066),mid,
                     mid+steer*flat-(0,0,.065),(h,i,.807),back,
                     end+(back-end)*.28,end])
        # Slight local set left by the length of the dress. Nothing changes
        # in the sockets or at the service ties. Stagger the near shoulders.
        bow=np.array([(-.016,.032,-.023),(-.043,-.022,-.057),(.039,-.019,.021),
                      (.014,.039,-.097),(0.,-.024,.0),(.045,.023,-.052),
                      (-.012,-.028,-.052),(.005,-.026,.014),(.033,.016,-.018)])[j]
        fraction=np.linspace(0.,1.,len(path))
        zone=ease((fraction-.31)/.138)*ease((.726-fraction)/.235)
        path+=zone[:,None]*bow
        set_in=(.0,-.027,.036,-.012,.0,.041,.012,-.022,.005)[j]
        path[:,0]+=set_in*ease((fraction-.223)/.108)*ease((.48-fraction)/.142)
        self.arc=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
        self.length=self.arc[-1]
        # Exactly maintain the 490 mm pull in Carrier2 axes. The return
        # leg stays rigid in the rear comb as the bend takes up the slack.
        t=self.arc/self.length
        w=1-ease((t-.125)/.74)
        free=(ease((t-.053)/.39)*ease((.935-t)/.44))[:,None]
        extended=path-w[:,None]*self.rigid
        extended[:,2]-=.119*np.sin(pi*w)
        swing=path+free*np.array([.28,-1.,-.16])*SWING
        brake=path+free*np.array([-1.,.16,-.17])*BRAKE
        # A slight transient change in curvature where boot meets live rubber.
        neck=ease((self.arc-.180)/.20)*ease((.72-self.arc)/.26)
        # The reducing bells stand proud of the crowded manifold.
        # The flex starts beyond the machined neck, and runs out before
        # the first service tie. Different profiles take different loads.
        throat={0:(.012,-.009,.002),4:(.010,.006,.002),8:(.016,-.008,.005)}
        if j in BOOTS:
            lip=.399 if j==0 else .458
            neck=ease((self.arc-lip+.194)/.185)*ease((lip+.195-self.arc)/.167)
        recoil=path+neck[:,None]*np.array(throat.get(j,(.001,-.0022,.0004)))
        # Vertical compliance peaks under the highest point. Keep the
        # rear elbows clear as the service head travels to the vehicle.
        crest=self.arc[path[:,2].argmax()]/self.length
        wt=ease((t-.117)/(crest-.117))*ease((.776-t)/(.776-crest))
        # The forward shoulder opens out as the carrier is extended.
        # Hold both ends in their sockets through the first 0.3 m.
        front=ease((t-.105)/.211)*ease((.695-t)/.353)
        # First and last lead arch over the side goosenecks.
        # Estimate the extra length taken up on withdrawal by straightening
        # the inner shoulder of the curve. End stiffness fades both ways.
        extended[:,1]+=front*.122
        extended[:,2]-=.068*front
        extended[:,0]-=front*.03
        if j==6:extended[:,0]-=.035*ease((t-.082)/.065)*ease((.42-t)/.17)
        if j==7:extended[:,0]+=.029*ease((t-.082)/.065)*ease((.42-t)/.17)
        if j==8:
            # Bring the outer draw screw just inside the connected envelope.
            offset=ease((t-.053)/.105)*ease((.386-t)/.143)
            extended[:,1]+=.085*offset
        pull=ease((t-.081)/.103)*ease((.737-t)/.234)
        chord=extended[97]+(extended[745]-extended[97])*np.clip((t[:,None]-.095)/.633,0.,1.)
        if j==0:
            chord[:,0]=extended[:,0]
            pull=ease((t-.065)/.107)*ease((.616-t)/.164)
        # Relax curvature using the length derivative, then resample.
        for _ in range(8):
            delta=(chord-extended)*pull[:,None]
            segs=np.diff(extended,axis=0)
            e=np.linalg.norm(segs,axis=1).sum()-self.length
            deriv=(np.diff(delta,axis=0)*unit(segs)).sum()
            if abs(e)<1.e-6 or deriv>-.01:break
            extended-=delta*np.clip(e/deriv,-.6,.28)
        extended=same_length(extended,self.arc,wt)
        self.poses=np.array([path,extended]+[same_length(q,self.arc,wt)
                                    for q in (swing,brake,recoil)])
        self.basis()

    def basis(self):
        tangents=unit(np.gradient(self.poses,axis=1))
        v=unit(np.cross(tangents,np.array([1.,0.,0.])))
        self.axes=(unit(np.cross(v,tangents)),v,tangents)

    def sample(self,s):
        """Result [pose, station, xyz] for centre, first radius, second, axis."""
        s=np.atleast_1d(s)
        k=np.clip(self.arc.searchsorted(s)-1,0,len(self.arc)-2)
        u=((s-self.arc[k])/(self.arc[k+1]-self.arc[k]))[None,:,None]
        p,x,y,z=(a[:,k]+u*(a[:,k+1]-a[:,k]) for a in (self.poses,*self.axes))
        # Short buried side-entry nipple. Its face lies tangent to the
        # piston barrel, only 1.36 mm inboard of the first gland centre.
        if self.j==0 and np.min(s)<.070:
            blend=ease((s-.008)/.060)[None,:,None]
            z=unit((1.-blend)*np.array([.957,.296,.013])+blend*z)
            x=unit(np.cross(y,z))
            y=unit(np.cross(z,x))
        return p,x,y,z

    def od_radius(self,s):
        f=INLETS[self.j]
        b=OUTLETS[self.j]
        # The two outer lines use bare steel between gland and crimp.
        if self.j==8:f=.023+.013*ease((s-.065)/.051)
        if self.j==0:f=.011+.025*ease((s-.026)/.042)
        return f+(self.radius-f)*ease((s-.155)/.268)+(b-self.radius)*ease((s-self.length+.512)/.302)


def response(j):
    """Integrate a damped bending mode under the kingpin acceleration.
    Lower resonant frequency for the conditioning duct. The two outboard
    pairs share their first bending mode up through the service ties.
    """
    arm=base.lut('Arm2')
    t0=s.LUT_START[1]
    t1=s.LUT_DURATION[1]
    frame=np.arange(-76,base.FRAMES['S2']+29)
    elapsed=(base.T0['S2']-t0)+(frame-1)/base.FPS
    step=1./(8*base.FPS)
    time=elapsed[0]+np.arange(len(frame)*8)*step
    u=ease((time-.08)/(t1-.08))
    yaw=(arm['parked']-arm['connected'])*(u+.36*u*(1-u))
    rate=np.gradient(yaw,step)
    acc=np.gradient(rate,step)
    k=(.83,.83,1.08,.92,.61,.84,1.02,1.47,.80)[j]*tau
    damp=(.32,.32,.24,.34,.39,.33,.28,.19,.32)[j]
    x=v=0.
    a=b=0.
    # Local bending of the short corrugated strain reliefs. The rate
    # of the short mode peaks just after the shared kingpin stops. Keep
    # the broad bow and the velocity of the crest as separate responses.
    boot_rate,loss={0:(3.12,.325),4:(2.32,.389),8:(2.91,.337)}.get(j,(0.,0.))
    kb=tau*boot_rate
    bend=speed=0.
    result=[]
    for n,tm in enumerate(time):
        # A loose end vibrates in its own plane at the stop.
        if n%8==0:
            torsion=b
            if kb:
                free=ease((tm-1.23)/1.55)
                torsion+=(speed/kb-b)*free
            result.append((1.-ease(tm/.135),a,x,torsion))
        radial=(arm['length']-1.6)*rate[n]**2
        tangent=(arm['length']-1.6)*acc[n]
        v+=step*(k*k*(tangent-x)-2*damp*k*v)
        x+=step*v
        a+=step*(radial-a)*4.
        b=.94*b+.06*v/k
        if kb:
            speed+=step*(kb*kb*(tangent-bend)-2.*loss*kb*speed)
            bend+=step*speed
    # The quick initial draw is much harsher than braking. On that side
    # the bundle bears against itself and the cinches take the load. Limit
    # the deflection softly until the lines unload into the free part of
    # the swing. The free response is already restored before S2 frame 1.
    result=np.array(result)
    free=ease((elapsed-1.23)/1.55)
    limiter=np.hypot(1.,result[:,2]/.336)
    result[:,2:]*=(free+(1.-free)/limiter)[:,None]
    # Let residual ringing decay in the extra tail frames beyond the shutter.
    since=np.maximum(0.,frame-(base.FRAMES['S2']+1))
    result[:,1:]*=np.exp(-(since[:,None]/5.6)**2)
    return frame,result



def tail_angles(frame,coef,anchor,distance,idx):
    """Small-angle response of a restrained webbing end. Resolve the
    measured acceleration of its keeper and the relative wind into the
    strap plane. The short cut ends are stiffer than the long return.
    The damping here includes the creases where the web turns back.
    """
    weight=np.column_stack([1.-coef.sum(axis=1),coef])
    p,u,_,normal=anchor
    local=weight@p
    arm=base.lut('Arm2')
    local[:,1]-=arm['length']
    elapsed=base.T0['S2']-s.LUT_START[1]+(frame-1)/base.FPS
    k=ease((elapsed-.08)/(s.LUT_DURATION[1]-.08))
    yaw=arm['connected']+(arm['parked']-arm['connected'])*(k+.36*k*(1.-k))
    sn,cs=np.sin(yaw),np.cos(yaw)
    def world(x):
        return np.stack([x[:,0]*cs-x[:,1]*sn,x[:,1]*cs+x[:,0]*sn,x[:,2]],axis=1)
    rate=base.FPS*np.gradient(world(local),axis=0)
    acceleration=base.FPS*np.gradient(rate,axis=0)
    # Low passed, seeded fluctuations of the breeze over the open truss.
    rng=np.random.default_rng(SEED+350+idx)
    wind=np.array([-.287,3.277,0.])
    noise=rng.normal(size=(len(frame),3))
    kernel=np.hanning(11)
    gusts=np.array([np.convolve(g,kernel,'same') for g in noise.T]).T*.26
    rel=wind+gusts-rate
    drag=rel*np.linalg.norm(rel,axis=1,keepdims=True)*(.19,.27,.16)[idx]
    force=(drag-acceleration)
    drive=np.sum(force*world(weight@u),axis=1)
    drive+=.175*np.sum(force*world(weight@normal),axis=1)
    target=.375*np.tanh(drive/5.7)
    omega=math.sqrt(9.81/(.67*distance))*(1.245,1.318,1.38)[idx]
    x,v=target[0],0.
    d=(.235,.267,.215)[idx]
    step=1./(8*base.FPS)
    result=[]
    for f,q in enumerate(target):
        result.append(x)
        for h in range(8):
            value=q+(target[min(f+1,len(target)-1)]-q)*h/8.
            v+=step*(omega*omega*(value-x)-2.*d*omega*v)
            x+=v*step
    return np.asarray(result)


def shader(label,color,metal,rough,relief):
    mat=bpy.data.materials.new('HOSES_'+label)
    mat.use_nodes=True
    rgb=tuple((int(color[q:q+2],16)/255.)**2.2 for q in (0,2,4))
    mat.diffuse_color=(*rgb,1)
    tree=mat.node_tree
    def node(typ,x,y):
        n=tree.nodes.new('ShaderNode'+typ)
        n.location=x,y
        return n
    link=tree.links.new
    bs=tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*rgb,1.)
    bs.inputs['Metallic'].default_value=metal
    bs.inputs['Roughness'].default_value=rough
    coords=node('Attribute',-1250,225)
    coords.attribute_name="HOSES_rest"
    for i,size in enumerate((12.,246.)):
        grain=node('TexNoise',-1040,405-325*i)
        grain.inputs['Scale'].default_value=size
        grain.inputs['Detail'].default_value=4.
        grain.inputs['Roughness'].default_value=.66
        link(coords.outputs['Vector'],grain.inputs['Vector'])
        if i==0:
            ramp=node('ValToRGB',-795,420)
            for pt,x,m in zip(ramp.color_ramp.elements,(.268,.739),(.55,1.24)):
                pt.position=x
                pt.color=tuple(t*m for t in rgb)+(1.,)
            link(grain.outputs[0],ramp.inputs[0])
            link(ramp.outputs[0],bs.inputs['Base Color'])
            r=node('MapRange',-510,159)
            r.inputs[1].default_value=.28
            r.inputs[2].default_value=.69
            r.inputs[3].default_value=rough+.14
            r.inputs[4].default_value=rough-.11
            link(grain.outputs[0],r.inputs[0])
            link(r.outputs[0],bs.inputs['Roughness'])
        else:
            bmp=node('Bump',-370,-121)
            bmp.inputs['Distance'].default_value=relief
            bmp.inputs['Strength'].default_value=.54
            link(grain.outputs[0],bmp.inputs['Height'])
            link(bmp.outputs[0],bs.inputs['Normal'])
    return mat

# Contact patches, in metres up the hose and radians round the core.
# Fields are line, station, azimuth, half-length and half-width (radians).
RUBS=((0,.606,-.52,.132,.58),(1,.676,-2.75,.110,.91),
      (2,.590,-.49,.172,.98),(3,.681,-2.46,.183,.83),
      (4,.734,-2.85,.194,.55),(5,.621,-2.57,.184,.79),
      (6,.567,-.79,.172,.70))
OIL=((0,.506,-2.31,.071,.92),(3,.529,-1.81,.106,.97),
     (4,.887,-1.22,.089,.63),(8,.724,-1.93,.120,.94))

def use_masks(r,s,theta):
    # Oil against the nuts, pale abrasion tracks where the jackets drag.
    s,theta=np.broadcast_arrays(s,theta)
    x=np.zeros((*s.shape,3))
    for i,locations in enumerate((RUBS,OIL)):
        for j,t,a,length,w in locations:
            if j!=r.j:continue
            l=(s-t)/length
            width=(theta-a+.19*l+pi)%tau-pi
            patch=np.exp(-1.5*l*l-1.3*(width/w)**2)
            if i==0:
                # Several parallel streaks at the edge of the contact patch.
                streaks=.5+.5*np.cos(21.*(theta+.44*l)+np.sin(11.*l))
                patch*=.73+.65*streaks
            x[...,i]+=patch
    for i,(j,t) in enumerate(BANDS):
        if r.j!=j:continue
        # Evaporation ring down the sleeve from a band edge.
        x[...,2]+=np.exp(-((s-t+.022)/.020)**2)*(.60+.4*np.cos(theta*3.0-1.8*i))
    uv=np.stack([((theta+1.5*pi)/tau)%1.,s*.25],axis=-1)
    return x.reshape(-1,3),uv.reshape(-1,2)


def contact_map():
    """Bake the small, directional signs of use once, in hose coordinates.
    9 cylindrical charts. Red is transfer from the adjacent jacket, green
    is wet or oily drag, blue is the dried line at a meniscus or old clamp.
    Keep each mark in the same bit of fabric throughout the retraction.
    """
    w,h=256,1856
    im=np.zeros((h,w*COUNT,4),np.float32)
    im[:,:,3]=1.
    rng=np.random.default_rng(SEED+165)
    def field(ny,nx):
        # Irregular loss of the rubber streak at two different scales.
        g=rng.normal(size=(ny+1,nx+1))
        t,u=np.mgrid[0:h,0:w]
        t,u=t*(ny/h),u*(nx/w)
        y,x=t.astype(int),u.astype(int)
        u,t=ease(u-x),ease(t-y)
        return ((g[y,x]*(1-u)+g[y,x+1]*u)*(1-t)
                +(g[y+1,x]*(1-u)+g[y+1,x+1]*u)*t)
    # The main score, a few finer tracks left in it by the braid, and the
    # fresh high spots at the leading and trailing edges of contact.
    tracks=(
        # channel, arclength, angle, half-length, half-width, angle of drag, strength
        [(0,1.025,-2.28,.092,.021,-.73,.51),(0,.591,-1.24,.051,.014,.86,.47),
         (0,1.795,2.75,.063,.019,-.61,.55),(1,.519,-2.016,.047,.023,-.83,.47)],
        [(0,.817,-2.566,.086,.014,-.21,.68)],
        [(0,.885,-1.80,.083,.014,.17,.57),(0,.638,-2.48,.042,.013,.24,.44)],
        [(0,.820,-1.45,.116,.018,-.18,.79),(1,.616,-1.974,.091,.019,.53,.73)],
        [(0,.745,-2.38,.074,.024,.72,.53),(0,1.32,-1.24,.103,.028,-.41,.41),
         (0,.532,-1.38,.053,.013,-.91,.46),(1,.856,-1.987,.051,.035,-.12,.56)],
        [(0,.866,-2.61,.088,.017,-.52,.64),(1,.44,-1.259,.066,.027,.82,.60)],
        [(0,.657,-1.088,.102,.013,.38,.67),(0,1.033,-2.52,.042,.014,-.22,.63)],
        [(1,.592,-2.24,.045,.01,.34,.61)],
        [(0,1.108,-2.038,.098,.022,.235,.61),(0,.819,-2.67,.077,.017,-.14,.75),
         (1,.729,-2.23,.069,.022,-.59,.78)])
    for j,radius in enumerate(base.LOOP_RADII):
        pane=im[:,w*j:w*(j+1),:3]
        s,theta=np.mgrid[0:h,0:w]
        s=(s+.5)*(4./h)
        theta=(theta+.5)*(tau/w)-1.5*pi
        spall=field(495,71)
        broken=field(153,28)
        grain=np.clip(.67+.253*spall+.267*broken+rng.normal(size=s.shape)*.156,.0,1.4)
        for ch,at,az,span,width,turn,strength in tracks[j]:
            lo,hi=int(max(0.,at-span*1.6)*h*.25),int((at+span*1.6)*h*.25)
            ix=slice(lo,hi)
            x=radius*(theta[ix]-az)
            y=s[ix]-at
            ax=x*cos(turn)-y*sin(turn)
            long=(y*cos(turn)+x*sin(turn))/span
            ax+=.0021*spall[ix]+.0020*broken[ix]+.004*long**2
            stroke=.625*np.exp(-1.45*(ax/width)**2-1.83*long**2)
            for k in range(11):
                z=rng.uniform(-1.,1.)*width
                t=rng.uniform(.001,.0036)
                l=rng.uniform(.52,1.15)
                u=rng.uniform(-.32,.32)
                v=rng.uniform(.25,.76)
                line=(ax-z+rng.normal(0,.0017)*long)/t
                stroke+=v*np.exp(-2*line**2-3*((long-u)/l)**4)
            pane[ix,:,ch]+=strength*grain[ix]*stroke
        for k,(idx,t) in enumerate(BANDS):
            if j!=idx:continue
            # Uneven damp edge retained on removal of a former keeper,
            # a little seepage and the pale solids left behind where it dried.
            ix=slice(round((t-.166)*h/4),round((t+.089)*h/4))
            for side in (-1,1):
                y=s[ix]-t-side*(.023 if side==1 else .029)
                y+=.0031*broken[ix]+.0013*spall[ix]
                ring=.57+.25*np.cos(theta[ix]*3.8+k)
                pane[ix,:,2]+=ring*np.exp(-(y/.0055)**2)*grain[ix]
                pane[ix,:,1]+=.46*np.exp(-(y/.016)**2)*grain[ix]
            for _ in range(7):
                az=rng.uniform(-2.89,-.815)
                y=(t-s[ix]-.015)/rng.uniform(.027,.127)
                x=(theta[ix]-az)*radius+.0015*broken[ix]+.00285*y
                width=rng.uniform(.0016,.0066)
                run=ease(y*6.)*(1-ease(y))
                pane[ix,:,1]+=rng.uniform(.52,1.12)*np.exp(-(x/width)**2)*run*(.67+.46*grain[ix])
        if j in (3,6,8):
            # Sun-dulled top of the black jackets and a rubbed ghost
            # of the old strain-relief position on the largest line.
            a=(1.24,1.31,1.59)[(3,6,8).index(j)]
            pane[:,:,2]+=.115*np.exp(-((s-a)/.314)**2)*np.maximum(0.,-.96*np.sin(theta))*(1.+.45*broken)
            if j==8:
                a=.936+.012*np.sin(theta-.2)+.0013*spall
                pane[:,:,2]+=.468*grain*ease((.023-abs(s-a))/.009)
                pane[:,:,1]+=.49*grain*np.exp(-((abs(s-a)-.023)/.004)**2)
        pane[:]*=ease((pi-abs(theta+pi/2))/.285)[:,:,None]
    np.clip(im,0.,1.,out=im)
    image=bpy.data.images.new('HOSES_Chafe and seepage',w*COUNT,h,alpha=False,float_buffer=False)
    image.colorspace_settings.name='Non-Color'
    image.pixels.foreach_set(im.ravel())
    image.update()
    image.pack()
    return image


def wear_nodes(mat,maps,key,wear):
    tree=mat.node_tree
    link=tree.links.new
    bs=tree.nodes.get('Principled BSDF')
    def make(typ,x,y):
        n=tree.nodes.new('ShaderNode'+typ)
        n.location=x,y
        return n
    def op(typ,a,b,x,y,clamp=False):
        node=make('Math',x,y)
        node.operation=typ
        node.use_clamp=clamp
        link(a,node.inputs[0])
        if isinstance(b,(int,float)):node.inputs[1].default_value=b
        else:link(b,node.inputs[1])
        return node.outputs[0]
    def mix(a,b,v,x,y,blend='MIX'):
        n=make('MixRGB',x,y)
        n.blend_type=blend
        link(v,n.inputs[0])
        link(a,n.inputs[1])
        n.inputs[2].default_value=(*b,1)
        return n.outputs[0]
    uv=make('UVMap',-1820,-1380)
    uv.uv_map='HOSES_seam'
    coord=make('VectorMath',-1600,-1380)
    coord.operation='MULTIPLY'
    coord.inputs[1].default_value=(3.77,2.37,1)
    link(uv.outputs[0],coord.inputs[0])
    smear=make('TexImage',-1390,-1380)
    smear.image=maps
    link(coord.outputs[0],smear.inputs[0])
    attr=make('Attribute',-1600,-890)
    attr.attribute_name='HOSES_work'
    comp=make('SeparateXYZ',-1390,-890)
    link(attr.outputs['Vector'],comp.inputs[0])
    n=op('MULTIPLY',smear.outputs[0],3.99,-1060,-1410)
    n=op('ADD',n,.315,-845,-1450)
    wax=op('MULTIPLY',comp.outputs[0],n,-770,-850,True)
    oil=op('MULTIPLY',comp.outputs[1],n,-770,-1050,True)
    salts=op('MULTIPLY',comp.outputs[2],n,-770,-1250,True)
    tone=bs.inputs['Base Color'].links[0].from_socket
    dark=key in ('Neoprene','Conduit','Wound','Boot','Wrapped','Reinforced')
    glaze=(.22,.18,.141) if dark else (.095,.084,.071)
    tone=mix(tone,glaze,op('MULTIPLY',wax,.68,-540,-835),-348,-821)
    tone=mix(tone,(.336,.292,.262),oil,-142,-814,'MULTIPLY')
    tone=mix(tone,(.52,.46,.337),op('MULTIPLY',salts,.65,-550,-1247),83,-810)
    if dark:
        # Faint chalk from the yard, concentrated where the cloth wipe
        # missed the sheltered rings. Lighter streaks break up the glints.
        residue=op('SUBTRACT',smear.outputs[0],.095,-362,-1628,True)
        dust=op('MULTIPLY',residue,1.27 if key=='Conduit' else .66,-134,-1628,True)
        tone=mix(tone,(.195,.143,.117),dust,294,-810)
    elif key in ('Lagging','LaggingOld'):
        # Fine grime retained in the pocket immediately under the rolled
        # edge. The seam UV follows the tape even on the reverse winding.
        t=make('SeparateXYZ',-1390,-1860)
        link(uv.outputs[0],t.inputs[0])
        lip=op('MULTIPLY',t.outputs[1],-55.,-1140,-1860)
        depth=op('ADD',lip,.71,-937,-1840,True)
        soil=op('MULTIPLY',depth,n,-680,-1815,True)
        tone=mix(tone,(.32,.255,.19),soil,294,-810,'MULTIPLY')
    # Soft broad polish under sharply defined, directional witness marks.
    chart=make('UVMap',-1520,-2240)
    chart.uv_map='HOSES_dress'
    marks=make('TexImage',-1306,-2240)
    marks.image=wear
    link(chart.outputs[0],marks.inputs[0])
    ch=make('SeparateXYZ',-1023,-2240)
    link(marks.outputs[0],ch.inputs[0])
    scuff,wet,residue=ch.outputs
    if dark:
        # Ground-in grey on the black rubber, black rubber transferred
        # to the lighter spiral-armoured cable.
        lighter=(.173,.15,.123) if key!='Wound' else (.073,.063,.06)
        tone=mix(tone,lighter,op('MULTIPLY',scuff,.76,-720,-2180),510,-864)
    else:
        tone=mix(tone,(.101,.092,.082),op('MULTIPLY',scuff,.768,-720,-2180),510,-864,'MULTIPLY')
    tone=mix(tone,(.276,.224,.156),op('MULTIPLY',wet,.927,-720,-2330),724,-864,'MULTIPLY')
    tint=(.182,.167,.14) if dark else (.725,.673,.526)
    tone=mix(tone,tint,op('MULTIPLY',residue,.665,-720,-2490),958,-864)
    link(tone,bs.inputs['Base Color'])
    rough=bs.inputs['Roughness'].links[0].from_socket
    rough=op('SUBTRACT',rough,op('MULTIPLY',wax,.185,-348,-1128),-146,-1128)
    rough=op('SUBTRACT',rough,op('MULTIPLY',oil,.36,-348,-1368),43,-1128)
    rough=op('MAXIMUM',rough,.137,242,-1128)
    rough=op('ADD',rough,op('MULTIPLY',salts,.17,42,-1368),435,-1128)
    if dark:
        rough=op('ADD',rough,op('MULTIPLY',dust,.68,280,-1628),648,-1128)
    rough=op('SUBTRACT',rough,op('MULTIPLY',wet,.365,-476,-2350),882,-1410)
    rough=op('ADD',rough,op('MULTIPLY',residue,.28,-476,-2545),1082,-1410)
    rough=op('MAXIMUM',rough,.097,1286,-1410)
    link(rough,bs.inputs['Roughness'])


def weave_tile():
    """Periodic braid profile. Two sets of five-wire tapes cross on the bias.
    Bake a tiny relief tile for pixel filtering. No run-time script or cache.
    """
    n=256
    y,x=np.mgrid[:n,:n]/n
    a,b=x+y,x-y
    def strand(u,v):
        # high at one crossing, low at the next
        f=2*(u-np.rint(u))
        over=.5+.5*np.cos(pi*(v+np.rint(u)))
        crown=np.sqrt(np.clip(1.-f**6,0.,1.))
        wires=np.sqrt(np.clip(1.-(2*((u*5)-np.rint(u*5)))**2,0.,1.))
        return (.18+over*.59+wires*.19)*crown
    h=np.maximum(strand(a,b),strand(b,a+1.))
    image=bpy.data.images.new('HOSES_Five wire braid',n,n,alpha=False,float_buffer=False)
    image.colorspace_settings.name='Non-Color'
    image.pixels.foreach_set(np.stack((h,h,h,np.ones_like(h)),axis=-1).astype(np.float32).ravel())
    image.update()
    image.pack()
    return image



def winding_tile():
    """Imprint of bias-wound strip on the rubber jacket after curing.
    A short overlapping lip, two sets of fine warp impressions, uneven
    tension through a revolution. No displacement of the sealed bore.
    """
    n=512
    v,u=np.mgrid[0:n,0:n]/n
    wave=.024*np.sin(9*tau*u+2.17*np.sin(tau*v))+.043*np.sin(tau*(u+v))
    lay=u+6.*v+.62*wave
    seam=lay-np.floor(lay)
    welt=.228*np.exp(-((seam-.09)/.069)**2)-.157*np.exp(-((seam-.191)/.055)**2)
    yarn=.036*np.sin(tau*(62*u+45*v+1.2*wave))+.032*np.cos(tau*(45*u-73*v+.69*wave))
    h=.46+welt+.121*np.sin(tau*lay)+yarn*(.7+.28*np.cos(tau*(2*v+u)))+.063*np.sin(tau*(u+v))
    image=bpy.data.images.new('HOSES_Vulcanized cloth impression',n,n,alpha=False,float_buffer=False)
    image.colorspace_settings.name='Non-Color'
    image.pixels.foreach_set(np.stack((h,h,h,np.ones_like(h)),axis=-1).astype(np.float32).ravel())
    image.update()
    image.pack()
    return image


def mapped_detail(mat,image,scale,bump,shade):
    """Height, grain and shadow in a seam-following UV chart."""
    tree=mat.node_tree
    link=tree.links.new
    bs=tree.nodes.get('Principled BSDF')
    def node(kind,x,y):
        q=tree.nodes.new('ShaderNode'+kind)
        q.location=x,y
        return q
    uv=node('UVMap',-1360,-520)
    uv.uv_map='HOSES_seam'
    v=node('VectorMath',-1150,-520)
    v.operation='MULTIPLY'
    v.inputs[1].default_value=(*scale,1.)
    link(uv.outputs[0],v.inputs[0])
    tex=node('TexImage',-920,-500)
    tex.image=image
    link(v.outputs[0],tex.inputs['Vector'])
    f=node('Bump',-518,-422)
    f.inputs['Distance'].default_value=bump
    f.inputs['Strength'].default_value=.84
    link(bs.inputs['Normal'].links[0].from_socket,f.inputs['Normal'])
    link(tex.outputs[0],f.inputs['Height'])
    link(f.outputs[0],bs.inputs['Normal'])
    mix=node('MixRGB',-226,-594)
    mix.blend_type='MULTIPLY'
    mix.inputs[0].default_value=shade
    link(bs.inputs['Base Color'].links[0].from_socket,mix.inputs[1])
    link(tex.outputs[0],mix.inputs[2])
    link(mix.outputs[0],bs.inputs['Base Color'])


def detail(mats):
    import assets
    tile=weave_tile()
    rubber=winding_tile()
    mapped_detail(mats['Wrapped'],rubber,(1./(tau*base.LOOP_RADII[8]),5.43),.00108,.34)
    mapped_detail(mats['Reinforced'],rubber,(1./(tau*base.LOOP_RADII[3]),7.88),.00132,.29)
    for j,key in ((1,'Braid'),(7,'BraidFine')):
        mapped_detail(mats[key],tile,((13 if j==1 else 17)/(tau*base.LOOP_RADII[j]),109. if j==1 else 121.),.00114,.97)
    linen=bpy.data.images.load(assets.path('rough_linen','disp'),check_existing=False)
    linen.name='HOSES_Coated weave'
    linen.colorspace_settings.name='Non-Color'
    linen.pack()
    for key in ('Webbing','Lacing','Canvas'):
        mapped_detail(mats[key],linen,(1.15,1.85),.00177,.27)
    for key in ('Lagging','LaggingOld','Binding','Patch'):
        mapped_detail(mats[key],linen,(1.36,1.45),.00113,.24)
    for key in ('Duck','Graphite','Gum','Friction'):
        mapped_detail(mats[key],linen,(.94,1.17),.00219,.42)
    smears=bpy.data.images.load(assets.path('acg_surfaceimperfections003','opacity'),check_existing=False)
    smears.name='HOSES_Wipe'
    smears.colorspace_settings.name='Non-Color'
    smears.pack()
    wear=contact_map()
    brine=mats['Brine'].node_tree.nodes.get('Principled BSDF')
    brine.inputs['Transmission Weight'].default_value=.922
    brine.inputs['Roughness'].default_value=.048
    # A still bead has no underlying rubber texture on its free surface.
    for socket in ('Base Color','Roughness','Normal'):
        for link in list(brine.inputs[socket].links):
            mats['Brine'].node_tree.links.remove(link)
    brine.inputs['Base Color'].default_value=(.917,.957,.979,1)
    brine.inputs['IOR'].default_value=1.334
    for key in ('Lagging','LaggingOld','Neoprene','Conduit','Wound','Braid','BraidFine','Boot','Wrapped','Reinforced'):
        wear_nodes(mats[key],smears,key,wear)
    brushed(mats['Steel'],smears)
    brushed(mats['Edge'],smears)


def brushed(mat,smears):
    """Sheet finish interrupted by fine swarf lines and a few greasy prints."""
    tree=mat.node_tree
    bs=tree.nodes.get('Principled BSDF')
    link=tree.links.new
    def node(kind,x,y):
        q=tree.nodes.new('ShaderNode'+kind)
        q.location=x,y
        return q
    attr=node('Attribute',-1560,-1010)
    attr.attribute_name='HOSES_rest'
    mapping=node('Mapping',-1290,-1050)
    mapping.inputs['Scale'].default_value=(5.1,3.4,4.7)
    mapping.inputs['Rotation'].default_value=(.75,-.16,.41)
    link(attr.outputs['Vector'],mapping.inputs[0])
    a=node('TexImage',-1040,-1180)
    a.image=smears
    link(mapping.outputs[0],a.inputs[0])
    uv=node('UVMap',-1460,-463)
    uv.uv_map='HOSES_seam'
    v=node('VectorMath',-1210,-463)
    v.operation='MULTIPLY'
    v.inputs[1].default_value=(32.,1060.,1.)
    link(uv.outputs[0],v.inputs[0])
    grain=node('TexNoise',-971,-475)
    grain.inputs['Scale'].default_value=1.
    grain.inputs['Detail'].default_value=1.4
    link(v.outputs[0],grain.inputs[0])
    def mad(value,coeff,shift,x,y):
        n=node('Math',x,y)
        n.operation='MULTIPLY_ADD'
        link(value,n.inputs[0])
        n.inputs[1].default_value=coeff
        if isinstance(shift,float):n.inputs[2].default_value=shift
        else:link(shift,n.inputs[2])
        return n.outputs[0]
    # Tiny scores parallel to the major circumference on the rolled band.
    r=bs.inputs['Roughness'].links[0].from_socket
    marks=mad(a.outputs[0],.63,-.187,-683,-1042)
    bias=mad(grain.outputs[0],.274,marks,-467,-846)
    final=mad(bias,1.,r,-253,-732)
    link(final,bs.inputs['Roughness'])
    bump=node('Bump',-224,-449)
    bump.inputs['Distance'].default_value=.000108
    bump.inputs['Strength'].default_value=.52
    link(bs.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
    link(grain.outputs[0],bump.inputs['Height'])
    link(bump.outputs[0],bs.inputs['Normal'])
    darken=node('MixRGB',-136,-1059)
    darken.blend_type='MULTIPLY'
    link(a.outputs[0],darken.inputs[0])
    link(bs.inputs['Base Color'].links[0].from_socket,darken.inputs[1])
    darken.inputs[2].default_value=(.36,.27,.19,1)
    link(darken.outputs[0],bs.inputs['Base Color'])


def finishes():
    return {p[0]:shader(*p) for p in (
        ('Lagging','D5D2C4',.025,.635,.0017),
        ('LaggingOld','BAB29C',.025,.625,.0017),
        ('Binding','B59A70',.03,.433,.0011),
        ('Patch','EEE9D7',.036,.488,.0018),
        ('Neoprene','39393A',.01,.55,.00078),
        ('Wrapped','444346',.004,.514,.00061),
        ('Reinforced','4D4A46',.018,.479,.00073),
        ('Brine','E0E1DA',0.,.143,.00001),
        ('Boot','29292A',.035,.526,.00048),
        ('Webbing','AC855C',.056,.57,.00077),
        ('Lacing','6A523B',.05,.57,.0007),
        ('Canvas','BB9D74',.03,.56,.0012),
        ('Conduit','535254',.09,.482,.00084),
        ('Wound','8A8782',.70,.357,.00044),
        ('Braid','9A9EA0',.85,.318,.00042),
        ('BraidFine','C6C4BF',.88,.286,.00039),
        ('Steel','ABAFAF',.87,.32,.00020),
        ('Edge','C4C5BC',.91,.221,.00012),
        ('Zinc','787773',.69,.44,.00068),
        ('Gunmetal','464849',.55,.41,.00027),
        ('Duck','876144',.02,.67,.0012),
        ('Graphite','5E5950',.02,.645,.0013),
        ('Friction','302F2F',.03,.414,.001),
        ('Gum','96563B',.025,.58,.001),
        ('Salt','BFB69C',.23,.59,.001),
    )}


class Part:
    """One batch per hose. Quads with a continuous metric UV chart on the jacket."""
    def __init__(self,mats,r=None):
        self.mats=mats
        self.r=r
        self.xyz=[]
        self.faces=[]
        self.indices=[]
        self.smooth=[]
        self.uv=[]
        self.masks=[]
        self.dress=[]
        self.names=[]
        self.n=0
        self.tails=[]

    def grid(self,g,mat,smooth=True,s=None,circ=1.,closed=True,chart=None,mask=None):
        # [shape, latitude, longitude, xyz]. First ring t=0, U cross V outward.
        m,h,w,_=g.shape
        self.masks.append(mask[0] if mask is not None else np.zeros((h*w,3)))
        self.xyz.append(g.reshape(m,h*w,3))
        n=np.arange(self.n,self.n+h*w).reshape(h,w)[:-1].ravel()
        p=np.roll(n.reshape(h-1,w),-1,axis=1).ravel()
        if not closed:
            n=n.reshape(h-1,w)[:,:-1].ravel()
            p=n+1
        faces=np.stack([n,p,p+w,n+w],1)
        self.faces.append(faces)
        if mask is not None:
            chart2=mask[1][faces-self.n]
            x=chart2[:,:,0]
            # Collapse UV faces across the rear seam into the blank margin.
            x[np.ptp(x,axis=1)>.5]=.007
            x[:]=(self.r.j+x)/COUNT
            self.dress.append(chart2.reshape(-1,8))
        else:
            self.dress.append(np.zeros((len(n),8)))
        if mat not in self.names:
            self.names.append(mat)
        self.indices.append(np.full(len(n),self.names.index(mat),dtype=np.int32))
        self.smooth.append(np.full(len(n),smooth,dtype=bool))
        if chart is not None:
            self.uv.append(chart.reshape(-1,2)[faces-self.n].reshape(-1,8))
        elif s is not None:
            a=np.tile(np.arange(w)*(circ/w),h-1)
            b=np.repeat(s[:-1],w)
            c=np.repeat(s[1:],w)
            self.uv.append(np.stack([a,b,a+circ/w,b,a+circ/w,c,a,c],axis=1))
        else:
            self.uv.append(np.zeros((len(n),8)))
        self.n+=h*w

    def tube(self,s,rad,mat,w=24,angle=0.,smooth=True,oval=1.,worn=False):
        """Variable diameter sweep, including crimps and flexible boots."""
        s=np.array(s)
        theta=np.arange(w)*tau/w+angle
        r=np.asarray(rad)
        if r.ndim==1:r=r[:,None]
        p,u,v,d=self.r.sample(s)
        g=p[:,:,None]+(r*np.cos(theta)*oval)[...,None]*u[:,:,None]+(r*np.sin(theta))[...,None]*v[:,:,None]
        mask=use_masks(self.r,s[:,None],theta) if worn else None
        self.grid(g,mat,smooth,s,tau*self.r.radius,mask=mask)

    def ring(self,s,t,r,mat,w=24,bevel=.0016,angle=0.,smooth=True,depth=.004):
        a=min(.36*(t-s),bevel,depth*.44)
        self.tube([s,s,s+a,t-a,t,t],
                  [r-depth,r-a,r,r,r-a,r-depth],mat,w,angle,smooth)

    def object(self,name,coll,parent,at):
        tag='HOSES_'+name
        m=bpy.data.meshes.new(tag)
        o=bpy.data.objects.new(tag,m)
        coll.objects.link(o)
        o.parent=parent
        o.location=at
        xyz=np.concatenate(self.xyz,axis=1).astype(np.float32)
        quads=np.concatenate(self.faces).astype(np.int32)
        m.from_pydata(xyz[0].tolist(),[],quads.tolist())
        for label in self.names:m.materials.append(self.mats[label])
        m.polygons.foreach_set('material_index',np.concatenate(self.indices))
        m.polygons.foreach_set('use_smooth',np.concatenate(self.smooth))
        m.attributes.new('HOSES_rest','FLOAT_VECTOR','POINT').data.foreach_set('vector',xyz[0].ravel())
        m.attributes.new('HOSES_work','FLOAT_VECTOR','POINT').data.foreach_set(
            'vector',np.concatenate(self.masks).astype(np.float32).ravel())
        uv=m.uv_layers.new(name='HOSES_seam')
        uv.data.foreach_set('uv',np.concatenate(self.uv).astype(np.float32).ravel())
        uv2=m.uv_layers.new(name='HOSES_dress',do_init=False)
        uv2.data.foreach_set('uv',np.concatenate(self.dress).astype(np.float32).ravel())
        m.uv_layers.active_index=0
        m.update()
        if self.r is not None:
            o['line_index']=self.r.j
            o['centreline_m']=self.r.length
            if hasattr(self,'ends'):o['anchor_vertices']=self.ends
            self.motion(o,xyz,tag)
        return o

    def motion(self,o,xyz,tag):
        """Coefficient curves in the file. Only the second shot sees unloading."""
        o.shape_key_add(name='HOSES_Rest',from_mix=False)
        keys=o.data.shape_keys
        keys.name=tag+'_Flex'
        active=(base.shot_id()=='S2')
        def add(name,points,values):
            k=o.shape_key_add(name='HOSES_'+name,from_mix=False)
            k.data.foreach_set('co',points.ravel())
            k.slider_min=-2.
            k.slider_max=2.
            if active:
                for frame,y in zip(frames,values):
                    k.value=y
                    k.keyframe_insert('value',frame=int(frame))
            else:k.value=1.
        if active:
            frames,coef=response(self.r.j)
            for i,label in enumerate(('Extension','Swing','Brake','Recoil')):
                add(label,xyz[i+1],coef[:,i])
            # The right braided signal lead recoils faster than its neighbour.
            # Drive a small section IN the strap with the neighbouring motion
            # so its buckle, pad and the two hose skins cannot drift apart.
            partner,lead,_,station=TIES[1]
            if self.r.j==lead:
                _,host=response(partner)
                q=self.r.sample(station)[0][0,0]
                distance=np.linalg.norm(xyz[0]-q,axis=1)
                lock=ease((.387-distance)/.294).astype(np.float32)[:,None]
                for i,label in ((2,'Cinch'),(3,'Cinch return')):
                    add(label,xyz[0]+lock*(xyz[i+1]-xyz[0]),host[:,i]-coef[:,i])
            # The free tips move about each buckle, not with the entire tie.
            # Sine and cosine channels rotate the cloth without stretching it.
            for i,j,anchor,length,idx in self.tails:
                a=tail_angles(frames,coef,anchor,length,idx)
                tag2='Tip %02d'%(idx+1)
                q=xyz[0,i:j]-anchor[0][0]
                axis=anchor[3][0]
                turn=np.cross(axis,q)
                follow=ease((np.linalg.norm(q,axis=1)/length-.082)/.558)[:,None]
                swing=xyz[0].copy()
                swing[i:j]+=follow*turn
                add(tag2+' sway',swing,np.sin(a))
                lift=xyz[0].copy()
                lift[i:j]+=follow**2*np.cross(axis,turn)
                add(tag2+' lift',lift,1.-np.cos(a))
            keys.animation_data.action.name=tag+'_Motion'
        else:
            add('Extension',xyz[1],None)


def flatten(r,s):
    """Loss of roundness in the bending plane. Let the
    compressed sheath take a modest set between the fittings."""
    if r.j not in BOOTS:return np.ones_like(s)
    j=BOOTS.index(r.j)
    return 1.-(.072,.093,.079)[j]*np.exp(-((s/r.length-(.44,.447,.41)[j])/(.118,.137,.115)[j])**2)


def surface(r,s,theta,thick):
    """Skin points in the same material coordinates as the core."""
    p,u,v,_=r.sample(s.ravel())
    rad=r.od_radius(s)+thick
    x=rad*np.cos(theta)*flatten(r,s)
    y=rad*np.sin(theta)
    b=p+u*x.ravel()[None,:,None]+v*y.ravel()[None,:,None]
    return b.reshape(len(b),*s.shape,3)


def lagging(part,r):
    """Spiral-wound coated fabric. Each course laps the preceding course.
    A thicker folded edge catches light. Pinch this down under the steel.
    """
    j=r.j
    pitch,steps,skew=(.056,32,1.) if j==0 else (.071,39,-1.)
    loops=int((r.length-.65)/pitch)
    t=np.arange(loops*steps+1)[:,None]/steps
    # Uneven take-up in the field dressing and one small tuck on each line.
    angle=t*tau+.47
    n=np.array([1.068,1.023,.997,.969,.863,.53,.102,.006,-.021])
    s=.304+pitch*(t+n)
    theta=np.broadcast_to(angle*skew,s.shape)
    u=angle+tau*n
    s+=.0066*np.sin(.072*u+j)+.0061*np.sin(.281*u)+.0014*np.cos(1.72*angle)
    # Skew in the courses and drag at the places where the installer
    # squeezed the tape sideways. Match the phase at the two selvages.
    s+=.003*np.sin(.13*u+2*angle)+.0016*np.cos(.69*u-3.*angle)
    s+=.0068*np.sin(.103*u-j)*np.cos(angle-j)
    # Folded lip buckles on the inner side of the bend.
    fold_at=(.875 if j==0 else 1.19)
    facing=np.maximum(0,np.cos(theta+1.99))
    crease=np.exp(-((s-fold_at)/.067)**2)*facing**5
    kink=.789 if j==4 else 1.02
    pinch=np.exp(-((s-kink)/.047)**2)*np.maximum(0,np.cos(theta+1.44))**5
    s+=crease*.015*np.maximum(0.,np.sin(theta*5.+3.))**2
    s-=pinch*.012*np.maximum(0.,np.sin(theta*6.-2.))**2
    height=np.array([-1.6,1.4,2.68,2.31,1.58,1.61,1.37,.89,-1.8])*.001
    h=height+.00076*np.sin(1.63*angle+2.*np.cos(.78*u))+.00068*np.cos(.454*u-3.11*angle)
    h+=.0004*np.cos(4.5*angle)+crease*.0024*np.cos(7.*theta)
    # Puckering in the elastomer-coated cloth. Long diagonal ridges
    # end at the lip. The inner radius gathers and the edges stand proud.
    ridge=1.37*angle+.26*u+1.62*np.sin(.165*u+1.8*angle)
    h+=.00117*np.cos(ridge)+.00062*np.sin(4*angle-.091*u)
    inner=ease((s-.714)/.5)*ease((2.14-s)/.5)*(.5+.5*np.sin(theta))
    h+=.0023*inner*np.cos(7*n+1.13*np.sin(angle*3-.16*u))
    h+=.00113*np.sin(4.64*angle-.47*u)*np.sin(2.7*n)
    h+=.0026*pinch*np.sin(7.*theta+.45)
    fold=np.exp(-((s-(1.28 if j==4 else 1.078))/.149)**2)
    crown=fold*np.maximum(0.,np.cos(theta+(1.95 if j==4 else 2.73)))**3
    drag=np.sin(theta*5.5+2.37*n+1.47*np.sin(.125*u))
    h+=crown*(.00299*np.maximum(drag,0.)**2-.0011*np.maximum(-drag,0.))
    s+=crown*.0039*np.sin(theta*3.68+.4*u)
    h+=np.exp(-((n-.997)/.066)**2)*(.00125+.00045*np.cos(6.*angle))
    fade=ease((s-(.383 if j==0 else .449))/.072)*ease((r.length-.312-s)/.108)
    for k,a in BANDS:
        if k==j:fade*=.29+.71*ease((abs(s-a)-.014)/.019)
    if j==0:fade*=.43+.57*ease((abs(s-TIES[0][2])-.01)/.014)
    repair_at=.787 if j==0 else .645
    fade*=.53+.47*ease((abs(s-repair_at)-.032)/.019)
    # Dress the side toward the braid down tight.
    if j==0:fade*=1.-.76*ease((np.cos(theta)-.38)/.59)*ease((1.08-s)/.35)
    h=np.maximum(-.00123,(h+.00088)*fade-.00088)
    g=surface(r,s,theta,h)
    # The cloth grain follows the wrap, even as the bight loads.
    chart=np.stack([theta*r.radius,(n+0.*s)*pitch],axis=-1)
    if skew<0:
        g=g[:,:,::-1]
        chart=chart[:,::-1]
        s=s[:,::-1]
    part.grid(g,'Lagging' if j==4 else 'LaggingOld',True,closed=False,
              chart=chart,mask=use_masks(r,s,theta))
    repair(part,r)


def repair(part,r):
    """Ragged ends of a short strip over a rubbed spot, folded under at one end."""
    a,w,az=(.787,.053,-2.69) if r.j==0 else (.645,.078,-2.31)
    # One edge folds across the camera-facing quarter, the rest is
    # pressed down on the back. Both torn ends have a small thickness.
    a0=np.linspace(-1.49,1.13,45)[None,:]
    n=np.array([-.59,-.518,-.485,-.443,-.31,-.182,-.11,.08,.174,.275,.401,.468,.49,.511,.542])[:,None]
    s=a+n*w+(.016 if r.j else -.023)*a0+.0032*np.sin(4*a0)+.00175*np.cos(7.5*a0+3*n)
    s+=.0017*np.sin(22.4*a0+r.j)*np.abs(n)**.6
    phi=az+a0+.048*np.sin(17*n)+.023*np.sin(47*n)+.075*n
    corner=ease((a0-.87)/.21)*ease((n+.04)/.42)
    phi-=corner*.117
    pressure=np.minimum(ease((.54-abs(n))/.064),ease((1.13-abs(a0+.18))/.133))
    diagonal=np.sin(4.23*phi+7.*n+1.4*np.sin(5.*phi-1.1*n))
    h=(.00585+.00125*diagonal+.00086*np.cos(14*phi-4*n))*pressure-.00055
    h+=.004*corner+.0022*np.exp(-((a0-.93+.18*n)/.075)**2)*ease((n+.24)/.40)
    g=surface(r,s,phi,h)
    part.grid(g,'Patch' if r.j==4 else 'Binding',True,closed=False,
              chart=np.stack([phi*r.radius,s],axis=-1))


def jacket(part,r):
    j=r.j
    s=np.linspace(0,r.length,129 if j!=8 else 151)
    if j in (0,8):s=np.r_[np.linspace(0.,s[6],19)[:-1],s[6:]]
    rad=r.od_radius(s)
    n=SIDES[j]
    if j in CORRUGATIONS:
        # Slightly varying pitch. The heavier armour has broad flats and
        # a fast return into a narrow valley. Smooth out at the ferrules.
        count=CORRUGATIONS[j]
        steps=np.arange(count*6+1)
        phase=steps%6
        if j==2:
            pitch,profile=[0.,.147,.292,.48,.652,.788],[.833,.863,.961,1.,.981,.899]
        else:
            pitch,profile=[0.,.058,.113,.283,.809,.913],[.874,.914,1.,.98,.964,.993]
        t=(steps//6+np.array(pitch)[phase])/count
        s=t*r.length
        m=ease((s-.18)/.076)*ease((r.length-.222-s)/.085)
        s+=m*(.0033*np.sin(24.*s+j)+.0021*np.cos(36.*s))
        # Small compressed region at the lower rub point and broader
        # stretching over the crown of the heavier one.
        relief=m*(.94+.065*np.sin(16.*s)-.31*np.exp(-((s-.655)/.124)**2))
        rad=r.od_radius(s)*(1.+relief*(np.array(profile)[phase]-1.))
    oval=flatten(r,s)
    if RUNS[j]=='Lagging':rad-=.00125
    part.ends=(part.n,part.n+(len(s)-1)*n,n)
    finish={7:'BraidFine',5:'Wound',8:'Wrapped',3:'Reinforced'}.get(j,RUNS[j])
    if j==5:
        # Rolled armour. The flange of one turn locks the next.
        # Lean each lap a few degrees. The projecting edge is one lip.
        theta=np.arange(n)[None,:]*tau/n
        shift=.0029*m[:,None]*np.sin(theta+.91*t[:,None])
        station=s[:,None]+shift
        grid=surface(r,station,theta,rad[:,None]-r.od_radius(station))
        part.grid(grid,finish,True,s,tau*r.radius,mask=use_masks(r,station,theta))
    else:
        part.tube(s,rad,finish,n,oval=oval[:,None],worn=True)
    if RUNS[j]=='Lagging':lagging(part,r)


def extrusion(part,r):
    """Parting line on the outside of the moulded rubber cover."""
    start=.452 if r.j==8 else .308
    s=np.linspace(start,r.length-.356,116)[:,None]
    seam={3:-1.58,6:-2.15,8:-2.01}[r.j]
    angle=seam+.32*np.sin(s*2.44+.7*r.j)+.16*np.sin(4.1*s)
    offset=np.array([-.0034,-.0022,-.0012,.0004,.0021,.0028])
    theta=angle+offset/r.radius
    s=np.broadcast_to(s,theta.shape)
    height=np.array([-.0009,.00034,.001,.00122,.00055,-.0006])
    height=height*(.85+.19*np.sin(13.21*s)+.13*np.cos(36.1*s))
    height*=ease((s-start)/.069)*ease((r.length-.356-s)/.046)
    part.grid(surface(r,s,theta,height),'Neoprene',True,closed=False,
              chart=np.stack([theta*r.radius,s],axis=-1),mask=use_masks(r,s,theta))


def condensation(part,r):
    """Small drops still adhering to the lower side of the clamp.
    These ride the hose. Detached drops belong to LIFE.
    """
    rng=np.random.default_rng(SEED+77*r.j)
    for line,at,theta,count in DEW:
        if line!=r.j:continue
        for i in range(count):
            # Cluster in the meniscus just downhill of the pad.
            ang=theta+rng.normal(0.,.33)
            rad=rng.uniform(.0010,.0027) if i>1 else rng.uniform(.0030,.0045)
            t=at-rng.exponential(.009)-rad
            h=r.od_radius(t)
            p,u,v,d=mount(r,t,ang)
            f=h*math.hypot(flatten(r,t)*cos(ang),sin(ang))
            centre=p+d*(f+.00038 if r.j!=8 else f-.0001)
            y=np.linspace(-.40,pi*.498,6)
            x=np.arange(10)*tau/10.
            stretch=rng.uniform(1.,1.54)
            loop=[]
            for a in y:
                z=rad*sin(a)
                rr=rad*cos(a)
                drop=d[:,None]*z+rr*(u[:,None]*np.cos(x)[:,None]+v[:,None]*np.sin(x)[:,None]*stretch)
                loop.append(centre[:,None]+drop-v[:,None]*z*.33)
            part.grid(np.stack(loop,axis=1),'Brine')



def meniscus(part,r):
    """Where water collects under rolled stock. Shape the neck into the
    steel and let the bottom of each bead hang in gravity, irrespective of
    the tilt of the clamp. A meniscus follows a small fraction of the
    angular recoil at the stop. All detached drops are in LIFE.
    """
    drops={
        0:((.474,-2.85,.00345,.0084),),
        4:((.904,-2.61,.00386,.0112),(.904,-2.49,.00235,.0068)),
        8:((.673,-2.976,.00396,.0114),(.673,-1.025,.00313,.0084),
           (.673,-.618,.00263,.0068))}
    for at,theta,rad,deep in drops.get(r.j,()):
        p,u,v,d=mount(r,at-.019,theta)
        p+=d*(r.od_radius(at)+.00352)
        # A wet crescent below the gasket stretches into the bead.
        stations=np.array([-.135,.0,.187,.38,.56,.72,.86,.968,1.])
        rr=rad*np.array([.74,.634,.604,.81,.978,1.,.829,.438,.018])
        az=tau*np.arange(13)/13.
        ring=np.column_stack((np.cos(az),-np.sin(az),np.zeros_like(az)))
        g=[]
        for t,w in zip(stations,rr):
            centre=p+np.array([0.,0.,-deep*t])+d*(.0016*t)
            centre[-1]+=np.array([.0038,.0011,-.0013])*t*t
            g.append(centre[:,None]+w*ring)
        part.grid(np.stack(g,1),'Brine')


def lockwire(part,seat,style):
    """Captive wire between the two screw heads on a bridge.
    Two strands, with the clipped tail turned down against the housing.
    """
    p,u,v,d=seat
    # Dimensions here in mm.
    for sign in (-1,1):
        t=np.linspace(0,1,28)
        w=tau*3.25*t+.6*style
        middle=np.stack((27*t-13.5,sign*.782*np.cos(w)-1.15*np.sin(pi*t),
                         21.8+sign*.782*np.sin(w)+1.08*np.sin(pi*t)),axis=1)
        cable=np.concatenate([middle,np.array([[16.2,.91*sign,20.8],
                          [17.6,1.42*sign,18.1],[17.6,1.26*sign,15.6],
                          [16.2,.64*sign,12.9]])])
        direction=unit(np.gradient(cable,axis=0))
        out=unit(np.cross(direction,(0.,1.,0.)))
        across=unit(np.cross(out,direction))
        theta=np.arange(6)*tau/6
        samples=cable[:,None]+.724*(across[:,None]*np.cos(theta)[:,None]+out[:,None]*np.sin(theta)[:,None])
        wire=(p[:,None,None]+.001*np.einsum('qij,tjk->tqik',samples,np.stack((u,v,d),axis=1)))
        part.grid(wire,'Edge' if sign==1 else 'Zinc')


def ferrules(part,r):
    j=r.j
    a=INLETS[j]
    b=OUTLETS[j]
    # Shrunk and swaged neck plus the shoulder disappearing into the plate.
    t=(.107 if j==0 else .094 if j in (3,6) else .160)
    rot=(.01,.23,.33,.20,.4,-.22,.18,.39,.12)[j]
    part.ring(t-.041,t+.009,a+.006,'Gunmetal',16)
    part.ring(t-.027,t+.008,a+.010,'Steel',6,angle=rot,smooth=False,depth=.012)
    part.ring(t+.011,t+.024,a+.007,'Edge',16,depth=.009)
    part.ring(t+.024,t+.105,a+.005,'Zinc' if j in (2,6) else 'Steel',18,depth=.008)
    for phase in (.030,.085,.098):
        part.ring(t+phase,t+phase+.005,a+.006,'Edge',16,bevel=.0008)
    part.ring(r.length-.248,r.length-.160,b+.009,'Zinc',16,depth=.011)
    part.ring(r.length-.189,r.length-.169,b+.014,'Steel',8,angle=-rot,smooth=False,depth=.01)
    part.ring(r.length-.259,r.length-.244,b+.01,'Gunmetal',16,depth=.011)


def boot(part,r):
    # Radial flutes across the softer reducing bell.
    t=.195 if r.j==0 else .254
    s=np.linspace(t,t+.204,17)
    h=r.od_radius(s)+np.linspace(.009,.005,17)
    part.tube(s,h,'Boot',28)
    R=r.od_radius(s[-1])
    part.tube(s[-1]+np.array([-.007,-.005,-.002,.007,.010,.010]),
              R+np.array([.002,.006,.007,.007,.005,-.004]),'Boot',36)
    style=BOOTS.index(r.j)
    flutes=(BELLOWS,(.011,.039,.075,.115,.151,.173),(.012,.034,.056,.079,.103,.131,.155,.17))[style]
    for j,d in enumerate(flutes):
        a=t+d
        w=(.013,.017,.011)[style]-j*.00053
        p=r.od_radius(a)+(.014,.017,.015)[style]-j*.00085
        # Compressed flank of the boot gathers toward the crimp. The
        # thicker ridge follows the section through all five flex poses.
        theta=np.arange(30)[None,:]*tau/30
        buckle=np.cos(theta+1.74+.72*style)*np.sin((d-.013)*17)
        at=a+.0046*buckle
        stations=at+np.array([-.012,.102,.274,.777,.943,1.])[:,None]*w
        radii=p+np.array([-.010,-.002,-.00026,.0,-.002,-.01])[:,None]
        radii=radii+.0012*buckle+.00034*np.sin(3*theta+.6*j)
        part.grid(surface(r,stations,theta,radii-r.od_radius(stations)),'Neoprene',
                  s=stations.mean(axis=1),circ=tau*r.radius,mask=use_masks(r,stations,theta))


def band_clamps(part,r):
    for i,(j,s) in enumerate(BANDS):
        if j!=r.j:continue
        R=r.od_radius(s)
        clasp(part,r,s,i)
        part.ring(s-.025,s+.020,R+.0023,'Salt',40)
        part.ring(s-.021,s+.018,R+.0034,'Gunmetal',40)
        part.ring(s-.017,s+.016,R+.0049,'Steel',40)
        for z in (-.017,.012):
            part.ring(s+z,s+z+.004,R+.0059,'Edge',40,bevel=.0008)


def upright(point):
    x,y,z=np.eye(3)[None].transpose(1,0,2)
    return np.array(point)[None],x,y,z

def shift(frame,x=0.,y=0.,z=0.):
    p,u,v,d=frame
    return p+x*u+y*v+z*d,u,v,d

def turning(part,frame,sections,mat,n=16,phi=0.,smooth=True):
    p,u,v,d=frame
    theta=phi+np.arange(n)*tau/n
    xy=u[:,None,:]*np.cos(theta)[:,None]+v[:,None,:]*np.sin(theta)[:,None]
    z,rad=np.asarray(sections,dtype=float).T
    g=p[:,None,None]+d[:,None,None]*z[None,:,None,None]+xy[:,None]*rad[None,:,None,None]
    part.grid(g,mat,smooth)

def block(part,frame,dims,mat,bevel=.002):
    """Chamfers on all twelve edges of a solid billet."""
    p,u,v,d=frame
    a,b,c=.5*np.array(dims)
    w=min(bevel,a*.37,b*.37,c*.37)
    shape=[]
    for z,i in [(-c,w),(-c+w,0),(c-w,0),(c,w)]:
        x=a-i
        y=b-i
        dx=x-w
        dy=y-w
        xy=np.array([(x,dy),(dx,y),(-dx,y),(-x,dy),(-x,-dy),(-dx,-y),(dx,-y),(x,-dy)])
        shape.append(p[:,None]+u[:,None]*xy[:,0:1]+v[:,None]*xy[:,1:]+d[:,None]*z)
    part.grid(np.stack([p[:,None]-c*d[:,None]+(shape[0]-p[:,None]+c*d[:,None])*.0003,
                        *shape,p[:,None]+c*d[:,None]+(shape[-1]-p[:,None]-c*d[:,None])*.0003],axis=1),mat,False)

def bolt(part,frame,r=.009,phi=0.,finish='Steel'):
    turning(part,frame,[(-.002,r*.75),(-.002,r*1.32),(.0018,r*1.32),(.0025,r*1.18),
                       (.0025,r*.70)],'Zinc',12)
    turning(part,frame,[(.002,r*.93),(.0028,r),(.002+r*.62,r),(.002+r*.76,.88*r),
                       (.002+r*.76,r*.0002)],finish,6,phi,False)

def manifold(mats,runs,coll,arm,rest):
    """Low channel bed and fixed comb between existing red and primer rails.
    The end seats are within the rail, the lock nuts above the rail.
    """
    carrier=base.lut('Carrier2')
    for rear in (False,True):
        part=Part(mats)
        cy=(2.30 if rear else base.BRACKET_Y)
        wide=(1.422 if rear else .806)
        block(part,upright([0,cy,.225]),(wide,.146 if rear else .160,.015),'Gunmetal',.0028)
        block(part,upright([0,cy+.043,.234]),(wide-.005,.054,.012),'Zinc',.002)
        for k in (-1.,1.):
            x=k*(wide*.5-.02)
            bolt(part,upright([x,cy+.049,.239]),.013,k*.19)
        for j,r in enumerate(runs):
            # Axis at the shoulder crossing of the canted hoses.
            t=(np.arange(601,1024) if rear else np.arange(360))
            pos=r.poses[0,t[np.argmin(abs(r.poses[0,t,2]-.233))]].copy()
            if not rear:
                a=arm['connected']
                x,y,z=pos
                pos=np.array([x*cos(a)-y*sin(a),x*sin(a)+y*cos(a)-base.PULL,z])
            pos[2]=.232
            x,y,z=pos
            w=(OUTLETS if rear else INLETS)[j]+.009
            if not rear and j in (0,1,7,8):
                tab=np.clip(x,-.376,.376)
                block(part,upright([tab,.597,.224]),(.064,.115,.017),'Gunmetal')
            if not rear and j==0:
                pos[0]+=.006
                w=.031
            turning(part,upright(pos),[(-.009,w*.76),(-.009,w),(.002,w),(.005,w*.98),
                   (.008,w*.91),(.008,w*.69)],'Gunmetal' if j%3 else 'Zinc')
        if rear:
            part.object('Comb',coll,arm,rest)
        else:
            part.object('Manifold',coll,carrier,(0,0,0))


def mount(r,s,theta):
    """Right handed mounting plane, z radial out, x follows the band."""
    p,u,v,d=(a[:,0] for a in r.sample(s))
    n=u*cos(theta)+v*sin(theta)
    t=v*cos(theta)-u*sin(theta)
    return p,t,d,n

def clasp(part,r,s,i):
    # A folded two-ear bridge retains the draw screw, washers and backing pad.
    theta=(-2.36,-1.18,1.54,-2.08)[i]
    R=r.od_radius(s)
    seat=shift(mount(r,s,theta),z=R+.003)
    block(part,shift(seat,z=.002),(.044,.034,.011),'Zinc')
    for k in (-1,1):
        lug=shift(seat,x=.012*k,z=.011)
        block(part,lug,(.007,.031,.014),'Steel',.0015)
        bolt(part,shift(lug,z=.0064),.005,.31*k+i*.4,'Edge')
    p,u,v,d=shift(seat,x=-.031,z=.012)
    screw=(p,v,d,u)
    turning(part,screw,[(.0,.004),(.001,.0049),(.049,.0049),
                        (.054,.0042),(.054,.00001)],'Edge',12)
    bolt(part,shift(screw,z=.047),.007,.17*i+.25,'Steel')
    for w in (0.,.002,.004,.006,.008,.010):
        turning(part,screw,[(w,.0048),(w+.0002,.0056),(w+.001,.0056),
                           (w+.0015,.0048)],'Gunmetal',10)
    if i in (0,1,3):lockwire(part,seat,i)
    for k,count in zip((-1,1),PRESSINGS[i]):
        strap_tail(part,seat,R,i,k,count)


def strap_tail(part,seat,R,index,k,count):
    """Rolled returns bent out slightly from the pad. A short series of
    impressed lands on the free end. Each has a swaged heel and rounded tip.
    """
    p,u,v,d=seat
    length=.047+.011*(k==1)
    # Distances in mm from the heel, height of tooling.
    along=[(.0,0.),(6.,0.),(12.,0.)]
    for a in np.linspace(17.,length*1000.-5.,count):
        along.extend([(a-1.6,0.),(a-1.1,-.86),(a+.6,-.85),(a+1.35,.14)])
    along.extend([(length*1000.-2.1,0.),(length*1000.,0.)])
    # Section clockwise from the front lip. Returned underneath.
    y=np.array([5.,4.44,3.48,2.36,-2.36,-3.48,-4.44,-5.,-4.87,4.87])
    z=np.array([.43,1.,1.,1.,1.,1.,1.,.43,-1.,-1.])
    recess=np.array([0.,0.,0.,1.,1.,0.,0.,0.,0.,0.])
    path=[]
    for l,h in along:
        t=l/(1000*length)
        a=k*(.010+l*.001)/R
        N=d*cos(a)+u*sin(a)
        centre=p-R*d+(R+.003+t**3*(.004+index*.0016))*N
        yy=y*(1.-.25*t**54)
        path.append(centre[:,None]+.001*((z+h*recess)[:,None]*N[:,None]+yy[:,None]*v[:,None]))
    path.append(.015*path[-1]+.985*path[-1].mean(axis=1,keepdims=True))
    g=np.stack(path,1)
    if k<0:g=g[:,:,::-1]
    part.grid(g,'Steel',False)



def keeper_band(part,r,at,wide,stock,lab,rise=.0,lean=.003):
    """Thin rolled stock, with the turned edge just under the packing."""
    phi=np.arange(36)[None,:]*(tau/36)
    t=np.array([-.5,-.5,-.455,.451,.5,.5])[:,None]
    s=at+t*wide+lean*np.sin(phi+.35)+.00041*np.cos(3.*phi+1.12*r.j)
    h=rise+stock*np.array([-.64,.41,1.,1.,.54,-.33])[:,None]
    part.grid(surface(r,s,phi,h),lab,True,chart=np.stack(
        [np.broadcast_to(phi*r.radius,s.shape),s],axis=-1))


def friction(part,r,at,pitch,turns,lab):
    """A few turns of friction tape, finishing with an oblique thumb tear."""
    dim=29
    t=np.arange(int(turns*dim)+1)[:,None]/dim
    n=np.array([-.27,-.161,-.057,.42,.86,.947,1.055,1.25])
    edge=ease((t-turns+.276)/.264)
    phi=t*tau-1.02+edge*(n*.16+.048*np.sin(12*n))
    # Offset from radial centre follows the seam, including ovalisation.
    z=at+pitch*(t+n-turns*.5)+.004*np.sin(.24*tau*(t+n)+phi)+.00135*np.sin(3*phi)
    h=np.array([-.0017,.0011,.00175,.00184,.00215,.00253,.00192,-.0003])
    h=h+.00051*np.cos(phi*3.6+3.4*n)+edge*.00076
    h*=.85+.15*np.sin(phi*.53)
    h-=.0028*(1.-ease(t/.06))
    h-=.00395*ease((t-turns+.076)/.048)
    part.grid(surface(r,z,phi,h),lab,closed=False,
              chart=np.stack([phi*r.radius,n*pitch+0.*t],axis=-1))


def guard(part,r):
    """Replaceable double hemmed covers. The return flap is lap-stitched
    under tension on the outboard one. Flat plating under the crimp.
    """
    outer=r.j==8
    t,span,az,colour=(1.113,.148,-1.88,'Duck') if outer else (.535,.131,-2.10,'Graphite')
    n=np.array([-.517,-.508,-.498,-.483,-.464,-.441,-.415,-.371,
                -.312,-.248,-.189,-.146,-.062,.036,.118,.21,.305,.349,
                .386,.433,.457,.475,.493,.502,.518])[:,None]
    u=np.linspace(-tau-.239,.052,54 if outer else 38)[None,:]
    # Rolled selvage and battered finish on the older black sleeve.
    theta=az+u+n*(.17 if outer else -.21)+.018*np.sin(n*10+u*3.)
    z=t+span*n+.0049*np.sin(theta+.46)+.0013*np.sin(5.*theta+2*n)
    a=abs(n)
    edge=np.exp(-((a-.478)/.035)**2)
    h=.0036+.00168*edge+.0027*ease((u+.24)/.13)-.002*ease((u-.012)/.038)
    h=h+.00082*np.sin(5.*theta+2.*n)+.00145*np.cos(3.2*theta-16*n)*(.55+7*n*n)
    h+=.0010*np.sin(3.*theta+14.*n+1.1*np.sin(4*theta-3.*n))
    # Compress under the retaining band. Turn both ends into the jacket.
    if outer:
        h=h*(1.-.56*ease((.121-abs(n+.324))/.063))
    h=np.maximum(.0016,h)
    h=(h+.002)*ease((.517-a)/.025)-.002
    h[:,0]=-.0014
    part.grid(surface(r,z,theta,h),colour,True,closed=False,
              chart=np.stack([theta*r.radius,z],axis=-1))
    # Machine seam follows the rolled edge. Each stitch has a rounded
    # back and two legs. The material of the old repair threads differs.
    if outer:
        for k,along in enumerate(np.linspace(-.206,.405,11)):
            width=.039 if k!=7 else .035
            left=-.044+(.014 if k==3 else .0)
            a=along+width*np.array([-.53,-.39,.0,.39,.53])[:,None]
            theta0=az+left+a*.17+.018*np.sin(a*10+left*3)
            # Interpolate to the actual folded flap for a stitch laid over it.
            col=theta.shape[1]-1
            fraction=(.052-left)/(u[0,-1]-u[0,-2])
            data=lambda f:np.interp(a,n.ravel(),(1-fraction)*f[:,col]+fraction*f[:,col-1])
            phi=theta0+np.array([0,-.016,0,.016])
            off=np.array([0.,0.,1.,0.,0.])[:,None]
            height=data(h)+np.array([.0016,.00056,-.001,.00068])+.00024*off
            height[[0,-1]]-=.0029
            part.grid(surface(r,data(z)+np.zeros_like(phi),phi,height),'Lacing' if k!=8 else 'Canvas')
        # Stainless strap and the folded tab retainer. Bed the tab on a
        # dull backing pad and turn the return over the top.
        a=t-.323*span
        keeper_band(part,r,a,.017,.00187,'Steel',.0038,.0049)
        theta=-2.445
        m=mount(r,a+.0049*sin(theta+.35),theta)
        rad=r.od_radius(a)*math.hypot(flatten(r,a)*cos(theta),sin(theta))
        seat=shift(m,z=rad+.0051)
        block(part,seat,(.029,.025,.005),'Gunmetal',.001)
        for direction in (-1,1):
            block(part,shift(seat,y=direction*.0105,z=.003),(.019,.004,.007),'Zinc',.001)
        block(part,shift(seat,z=.005),(.0184,.022,.003),'Edge',.0012)
        block(part,shift(seat,x=.010,z=.0071),(.032,.012,.00195),'Steel',.0008)
        for k in (-.001,.0065,.014):
            block(part,shift(seat,x=k,z=.00815),(.00184,.008,.0006),'Gunmetal',.00025)
    else:
        keeper_band(part,r,t+.047,.017,.00225,'Gunmetal',.0051,-.004)
        keeper_band(part,r,t-.039,.022,.00245,'Gunmetal',.0043,.004)


def dressing(part,r):
    if r.j in (3,8):guard(part,r)
    if r.j==1:
        friction(part,r,.932,.013,3.84,'Friction')
        keeper_band(part,r,.923,.012,.0017,'Zinc',.0021,-.0041)
    if r.j==2:
        # Older terracotta cloth packing on the flexible armoured cable.
        friction(part,r,.68,.015,2.78,'Gum')
    if r.j==7:
        # A very short wrapped bed below the neck of the return.
        friction(part,r,.817,.011,3.11,'Friction')
        keeper_band(part,r,.81,.016,.00178,'Steel',.00255,.0026)
        keeper_band(part,r,.845,.005,.00154,'Gunmetal',.0002,.0032)


def bind(a,b,s,t):
    """Constrain two short contact patches before generating the tubes.
    Small free clearance is left for the cloth under the cinch.
    """
    p=a.sample(s)[0][:,0]
    q=b.sample(t)[0][:,0]
    gap=a.radius+b.radius+(.009 if a.j==0 else .006)
    delta=p+unit(q-p)*gap-q
    amp=ease((.295-np.abs(b.arc-t))/.244)
    b.poses+=amp[None,:,None]*delta[:,None,:]
    # On full extension the light lead dresses against the flank of the
    # reinforced hose. Maintain their common tangent through the cinch.
    station=np.clip(b.arc-t+s,0.,a.length)
    plane=a.sample(station)
    normal=plane[1][1] if a.j==0 else unit(plane[1][1]-.34*plane[2][1])
    target=plane[0][1]+normal*gap
    ramp=ease((.361-abs(t-b.arc))/.242)
    b.poses[1]+=ramp[:,None]*(target-b.poses[1])
    wt=ease((b.arc-t-.18)/.64)*ease((b.length-.53-b.arc)/.78)
    b.poses[1]=same_length(b.poses[1],b.arc,wt)
    b.basis()


def keeper(part,frame,wide):
    # Pressed metal fold and a crosspin for the keeper.
    block(part,frame,(wide,.004,.006),'Zinc',.0008)
    p,u,v,n=shift(frame,x=-wide*.52,z=.002)
    turning(part,(p,v,n,u),[(0.,.0027),(wide*1.05,.0027)],'Edge',10)


def unpicked(part,tip,prior,idx):
    """A few short broken warp ends, all flexing with the hem."""
    rng=np.random.default_rng(SEED+202+idx)
    for i in FRAY[idx]:
        axis=unit(tip[:,i]-prior[:,i])
        d=unit(np.cross(axis,tip[:,6]-tip[:,0]))
        w=unit(np.cross(d,axis))
        length=rng.uniform(.0061,.0132)
        side=rng.uniform(-.54,.54)
        curl=rng.uniform(-.68,.68)
        centre=.79*tip[:,i]+.21*prior[:,i]-.00034*d
        radial=np.stack((w,d,-w,-d),axis=1)
        line=[]
        for t in (0.,.38,.68,.93,1.):
            p=centre+axis*(t*length)+length*t*t*(side*w+curl*d)
            line.append(p[:,None]+radial*.00083*(1.-.958*t**4))
        part.grid(np.stack(line,axis=1),'Canvas' if i%2 else 'Lacing')


def ribbon(part,frame,distance,width,angle,idx):
    # A webbing tail laid back against the dressed pair. Gravity takes
    # over from the short turn at the buckle. The cut runs slightly askew.
    p,u,v,n=frame
    start=part.n
    h=[]
    uv=[]
    # Rounded hem and slight crown through the width.
    profile=((-1.,.34),(-.86,1.),(-.68,.84),(.05,.68),(.75,.9),(.91,1.),
             (1.,.44),(.95,-.85),(-.94,-.85))
    for t in np.linspace(0.,1.,19):
        root=distance*t
        x=angle*root*(1.22-.47*t)
        z=root*(.92-.70*t)+.0034*math.sin(5.44*t)*t
        basepoint=p+x*u+z*n-root*(.22+.68*t)*v
        basepoint[-1]+=t*t*distance*(.09*u[-1]+.058*n[-1])
        basepoint+=distance*t**3*(.043 if idx==1 else .015 if idx==2 else -.051)*u
        basepoint+=distance*t*t*(.06 if idx==2 else .026)*n
        twist=(.66 if idx==1 else -.48 if idx==2 else .43)*t*t
        w=unit(u+(twist-angle*(.89-.55*t))*n+angle*(1.1-1.2*t)*v)
        d=unit(np.cross(w,-v+(.99-1.39*t)*n))
        row=[]
        for i,(a,b) in enumerate(profile):
            wear=.0057*(a*.65+.47*math.sin(i*2.3))*(t**9)
            row.append(basepoint+w*(width*.5*a)+d*.0015*b+wear*v)
        h.append(np.stack(row,1))
        uv.append([(a*width*.5,root) for a,b in profile])
    # Stitched selvage. The second, badly cut return has
    # only one intact thread. Keep the last few millimetres of cut bare.
    for side in ((-1.,) if idx==1 else (-1.,1.)):
        i=1 if side<0 else 5
        j=i+1 if side<0 else i-1
        tape=np.array(h)[:18]
        a=unit(tape[:,:,i]-tape[:,:,j])
        y=unit(np.gradient(tape[:,:,i],axis=0))
        normal=unit(np.cross(y,a))*side
        line=.77*tape[:,:,i]+.23*tape[:,:,j]
        ribbon_axis=np.stack((a,normal,-a,-normal),axis=2)
        chord=(1.+.18*np.cos(np.arange(18)*2.3))[:,None,None,None]
        line+=normal*.00006
        w=line[:,:,None]+.00064*ribbon_axis*chord
        if side<0:w=w[:,:,::-1]
        part.grid(np.swapaxes(w,0,1),'Lacing' if idx!=1 else 'Canvas')
    unpicked(part,h[-1],h[-2],idx)
    h.append(h[-1]*.04+.96*h[-1].mean(axis=1,keepdims=True))
    uv.append(uv[-1])
    part.grid(np.stack(h,1),'Webbing',True,chart=np.array(uv))
    part.tails.append((start,part.n,frame,distance,idx))


def paired_tie(mats,a,b,s,t,coll,arm,rest):
    """Parallel tangents of two unequal sheaths, with a pressed buckle."""
    part=Part(mats,a)
    p,_,_,d=(q[:,0] for q in a.sample(s))
    q,_,_,e=(q[:,0] for q in b.sample(t))
    U=unit(q-p)
    V=unit(np.cross(d+e,U))
    Z=unit(np.cross(U,V))
    side=np.arccos((a.radius-b.radius)/np.linalg.norm(q-p,axis=1))
    w=.012 if a.j==0 else .009
    for width,rad,lab in ((w,.0028,'Lacing'),(.003,.0035,'Canvas')):
        g=[]
        heights=[]
        for height,wall in [(-width,-.001),(-width,rad-.001),(-width+.0009,rad),(width-.0009,rad),
                            (width,rad-.001),(width,-.001),(-width,-.001)]:
            ring=[]
            for c,r,angle in ((q,b.radius,np.linspace(-side,side,17)),
                               (p,a.radius,np.linspace(side,tau-side,24))):
                for an in angle:
                    normal=U*np.cos(an)[:,None]+V*np.sin(an)[:,None]
                    ring.append(c+(r+wall)*normal+height*Z)
            g.append(np.stack(ring+[ring[0]],1))
            heights.append(height)
        sleeve=np.stack(g,1)
        steps=np.linalg.norm(np.diff(sleeve[0,3],axis=0),axis=1)
        uv=np.stack(np.meshgrid(np.r_[0.,np.cumsum(steps)],heights),axis=-1)
        part.grid(sleeve,lab,closed=False,chart=uv)
    front=np.cos(side)[:,None]*U-np.sin(side)[:,None]*V
    tangent=unit(np.cross(Z,front))
    # Small butterfly pad packed between the lines, a flat rubbing
    # surface under the strap so the braid cannot saw into the rubber.
    pad=(p+q)*.5+U*(a.radius-b.radius)*.5
    block(part,(pad,U,V,Z),(.011 if a.j==0 else .008,.029,.047),'Boot',.003)
    # Web around the near side with a dark folded lip.
    c=(q+p)/2.+front*(.003+(a.radius+b.radius)*.5)
    frame=c,tangent,Z,front
    block(part,shift(frame,z=.001),(.026,.032,.008),'Gunmetal')
    for k in (-1,1):
        keeper(part,shift(frame,y=k*.009,z=.006),.028)
    # Return keeper clips the fold on the back side of each cinch.
    back=np.cos(side)[:,None]*U+np.sin(side)[:,None]*V
    rear=(p+q)/2.+back*(.004+(a.radius+b.radius)*.5)
    keeper(part,(rear,unit(np.cross(Z,back)),Z,back),.024)
    ribbon(part,shift(frame,x=-.004,y=-.004,z=.005),.130 if a.j==0 else .088,.018,-.53 if a.j==0 else -.31,0 if a.j==0 else 2)
    if a.j==0:
        ribbon(part,shift(frame,x=.008,y=.003,z=.005),.074,.012,.57,1)
    part.object('Tie_%02d'%(a.j+1),coll,arm,rest)


def build():
    coll=base.collection('HOSES')
    arm=base.lut('Arm2')
    rest=(0.,-arm['length'],0.)
    mat=finishes()
    detail(mat)
    runs=[Run(j) for j in range(COUNT)]
    for j,k,s,t in TIES:
        bind(runs[j],runs[k],s,t)
        paired_tie(mat,runs[j],runs[k],s,t,coll,arm,rest)
    manifold(mat,runs,coll,arm,rest)
    for r in runs:
        p=Part(mat,r)
        jacket(p,r)
        if RUNS[r.j]=='Neoprene':extrusion(p,r)
        dressing(p,r)
        condensation(p,r)
        meniscus(p,r)
        ferrules(p,r)
        if r.j in BOOTS:boot(p,r)
        band_clamps(p,r)
        p.object('Jumper_%02d_%s'%(r.j+1,RUNS[r.j]),coll,arm,rest)
    # The shared datum remains keyed, discoverable and untouched by the replacement.
    datum=base.lut('Loops2')
    datum.hide_render=True
    datum.hide_set(True)
