"""Tranquility Base / PRESS. In metres and J time. No live simulation.

The pad sweeps a compressible profile through the actual prelanding terrain.
The soil left in its wake sticks. The loose, torn edge rolls a little further.
All reservoirs of material are local to the affected foot. The surface outside
the disturbed area belongs to the continuous site mesh.
"""
import bpy
import base as B
import region_press_surface as surface
import region_press_skin as skin
from mathutils import Vector,Euler
from math import pi,tau,cos,sin
import numpy as np
from region_press_grit import Pieces, stone_material
from region_press_bed import Site, mesh_object, key, read, attribute

SEED = 19690720317
SPALLS, CLODS, GRAINS = 34, 120, 3100
STREAKS, GROOVES = 17, 9
NICKS, DRAGGED, SPLITS = 6, 9, 5
EXPOSED, CUTS, UNDERCUTS, TONGUES, TILTED = 7, 3, 8, 5, 11
RIM_SECTIONS = 268                     # fixed by shared.tranquility
RIM_CHIPS = {'Right':153,'Front':35,'Left':35,'Aft':35}
SENSOR_CRUMBS = ((270,-1,8),(279,1,4),(289,-1,7),(297,-1,13),(304,1,4),
                 (308,1,7),(313,-1,13),(315,1,6),(324,1,11),(328,-1,8),(331,1,9),
                 (317,-1,7),(321,-1,5),(326,-1,4))
CONTACT = {'Right': B.PADS, 'Front':B.FRONT, 'Left':329, 'Aft':326}
SENSOR = {'Right':B.BLUE, 'Aft':253, 'Left':255}
# The old dimples directly below the northern leg vary in age and aspect.
# Position, size, depth, transverse aspect and break angle.
PITS=((-1.966,5.11,.086,.012,.91,1.4),(-1.195,5.774,.146,.017,.73,.55),
      (-1.035,6.361,.048,.009,.93,3.8),(-1.83,6.505,.072,.0084,.71,2.9),
      (-.536,4.81,.056,.0077,.88,4.4),(-2.31,4.32,.16,.012,.89,1.95))

def clamp(x):
    return np.clip(x,0.,1.)

def ease(x):
    t=clamp(x)
    return t*t*(3.-2.*t)

def bell(x):
    return np.exp(-x*x)

def mottling(x,y,period,seed=0):
    """Signed interpolated lattice. Same sample in the ground, grit and lip."""
    u=x/period+.011*seed+.137
    v=y/period+.052*seed+.718
    i,j=np.floor(u),np.floor(v)
    a,b=ease(u-i),ease(v-j)
    def h(x,y):
        w=np.sin(47.12381*x+11.881*y+seed*33.1034)*13531.7382
        return 2*(w-np.floor(w))-1
    return (1-b)*((1-a)*h(i,j)+a*h(i+1,j))+b*((1-a)*h(i,j+1)+a*h(i+1,j+1))


def sole(side,j):
    p,r=B.pose(j)
    R=Euler(r).to_matrix()
    i=B.LEGS.index(side)
    point=Vector(p)+R@Vector((B.LM_PAD_R*sin(.5*pi*i),-B.LM_PAD_R*cos(.5*pi*i),0))
    if side=='Right' and j==B.PADS:assert (point-Vector(B.RIGHT_LOAD)).length<.001
    if side=='Front' and j==B.FRONT:assert (point-Vector(B.FRONT_LOAD)).length<.001
    return tuple(point),tuple(R@Vector((0,0,1)))


def stroke(side):
    a,b,_=sole(side,CONTACT[side])[0]
    x,y,_=B.PAD_CENTRES[side]
    return a,b,x,y


def line(x,y,start,end):
    u,v=start
    dx,dy=end[0]-u,end[1]-v
    t=clamp(((x-u)*dx+(y-v)*dy)/max(1.e-10,dx*dx+dy*dy))
    return np.hypot(x-u-dx*t,y-v-dy*t),t


def pad_distance(side,x,y):
    a,b,c,d=stroke(side)
    return line(x,y,(a,b),(c,d))[0]


def profile(side,j,x,y):
    (cx,cy,cz),(nx,ny,nz)=sole(side,j)
    dx,dy=x-cx,y-cy
    r=np.hypot(dx,dy)
    h=np.interp(r,[0,.274,.278,.339,.384,.417,.438,.456,.466,.59],
                  [-.0006,-.0006,0,.011,.027,.051,.072,.095,.14,.21])
    return cz+(h-dx*nx-dy*ny)/nz,r


def trace(side):
    return np.asarray([tuple(B.probe_tip(side,j)) for j in range(SENSOR[side],334)])


def resolution(site,side,path):
    x,y=site.x,site.y
    d=pad_distance(side,x,y)
    detail=np.where(d<.65,4,0)
    if side=='Right':
        detail=np.where(d<.675,8,detail)
        detail=np.maximum(detail,np.where((x>-2.88)&(x<-.22)&(y>3.7)&(y<6.98),2,0))
        # Across the long thin shadow, the undulations of the old bed
        # are in silhouette. Continue the finer mesh across that shoulder.
        lip,_=line(x,y,(-2.31,3.92),(-3.08,5.11))
        detail=np.maximum(detail,np.where(lip<.335,4,0))
        for cx,cy,r,*_ in PITS:
            detail=np.maximum(detail,np.where(np.hypot(x-cx,y-cy)<r*1.65+.05,8,0))
    if side=='Left':
        radial=np.hypot(x,y)
        detail=np.maximum(detail,np.where(radial<1.92,2,0))
        detail=np.maximum(detail,np.where(radial<1.605,4,0))
        detail=np.maximum(detail,np.where(line(x,y,(.24,-.47),(.43,-1.32))[0]<.18,8,0))
    if len(path):
        r=np.full_like(x,100.)
        for a,b in zip(path[:-1],path[1:]):
            r=np.minimum(r,line(x,y,a[:2],b[:2])[0])
        # Spend the finest spacing on the photographed return scrape.
        # Aft and port scratches are centimetres wide at wide-shot scale.
        detail=np.maximum(detail,np.where(r<.116,8 if side=='Right' else 4,0))
        if side=='Left':
            detail=np.maximum(detail,np.where((r<.12)&(np.hypot(x,y)<1.83),8,0))
        if side=='Right':
            detail=np.maximum(detail,np.where(r<.107,16,0))
            wake=(x>-1.47)&(x<-.83)&(y>4.49)&(y<4.8)
            detail=np.maximum(detail,np.where(wake,16,0))
            detail=np.maximum(detail,np.where(line(x,y,(-1.297,5.46),(-1.05,4.4))[0]<.16,8,0))
    return detail


def pits_and_grooves(x,y):
    z=np.zeros_like(x)
    for cx,cy,r,depth,aspect,w in PITS:
        dx=x-cx
        dy=(y-cy)/aspect
        a=np.arctan2(dy,dx)
        t=np.hypot(dx,dy)/r*(1+.05*np.sin(3*a+w)+.042*np.cos(5*a-w)+.029*np.sin(11*a+3*w))
        z+=depth*(.215*bell((t-1.05)/.265)*(1+.49*np.cos(a*2-w)+.24*np.sin(6*a+w))-clamp(1.-t*t)**1.4)
    rng=np.random.default_rng(SEED+41)
    for i in range(GROOVES):
        a,b=((-2.165,5.34),(-1.235,6.415),(-.848,5.437))[i//3]
        a+=rng.uniform(-.054,.047)+.039*(i%3)
        b+=rng.uniform(-.083,.065)
        length=rng.uniform(.103,.352)
        width=rng.uniform(.007,.014)
        dx,dy=a+.41*length,b-.91*length
        d,t=line(x,y,(a,b),(dx,dy))
        z-=rng.uniform(.0021,.0052)*bell(d/width)*ease(t*7)*ease((1.-t)*6)
    return z


def delta(ob,patch,name,dz,times):
    xyz,faces,bound=patch
    out=xyz.copy()
    out[:,2]+=np.where(bound,0.,dz)
    key(ob,name,out,times)


def drag_marks(x,y,narrow,wide):
    """Oblique channels left by grains caught under the north lip. The sole
    leaves them behind as it skids. Only the trailing crescent is exposed."""
    a,b,_,_=stroke('Right')
    # Not a tread. Each streak starts at a different radius and runs out
    # at a different time, in the direction of the pad's changing velocity.
    relief=np.zeros_like(x)
    arrival=np.zeros_like(x)
    mask=(y>4.36)&(y<4.86)&(x>-1.57)&(x<-.68)
    u,v=x[mask]-a,y[mask]-b
    wind=.0026*wide[mask]+.0016*narrow[mask]
    score=np.zeros_like(u)
    pickup=np.zeros_like(u)
    for i,(offset,reach,length,width,h) in enumerate((
        (-.202,.265,.16,.007,.0038),(-.136,.306,.193,.009,.0063),
        (-.104,.294,.143,.005,.0026),(-.027,.343,.215,.012,.0074),
        (.019,.309,.172,.006,.0035),(.096,.365,.229,.011,.0085),
        (.124,.346,.132,.006,.0037),(.201,.313,.188,.009,.0046))):
        t=clamp((reach-v)/length)
        # The drag hooks east as the last of the lateral drift comes off.
        across=u-offset-length*t*(.31+.36*t)-wind
        r=across/width
        cut=ease(t*10.)*ease((1.-t)*8.)*(.87+.18*wide[mask]+.22*narrow[mask])
        shear=(.64*bell((r-1.52)/1.28)+.22*bell((r+1.63)/.82)-bell(r))
        score+=h*shear*cut
        pickup=np.where(abs(r)<3.8,t,pickup)
    relief[mask]=score
    arrival[mask]=pickup
    return relief,arrival


def impression(ob,patch,side):
    """Sample the moving dish, keeping only the deepest point thus far."""
    start=CONTACT[side]
    x,y,z=patch[0].T
    narrow=mottling(x,y,.016,9)
    wide=mottling(x,y,.035,14)
    prev=np.zeros_like(z)
    trampled=np.zeros_like(z)
    bank=np.zeros_like(z)
    fringe=np.zeros_like(z)
    # The short skid leaves broken low fins, mostly at the sides of the
    # track. Give each a shoulder and a dark inner edge on the lee side.
    cx,cy,ex,ey=stroke(side)
    length=np.hypot(ex-cx,ey-cy)
    across=((x-cx)*(cy-ey)+(y-cy)*(ex-cx))/length
    ribs=np.maximum(0.,mottling(x,y,.067,103)+.35*narrow)
    rake=.54*np.sin(186*across+1.6*wide)+.46*narrow
    last=start
    if side=='Right':
        drag,when=drag_marks(x,y,narrow,wide)
        # A thin collar of soil stalls against the undisturbed layer and
        # breaks into tongues under compression, well below the high ridge.
        loose=ease(.55+.51*mottling(x,y,.041,233)+.31*wide+.23*narrow)
        loose*=.013+.0031*narrow+.0073*wide
        lip=np.zeros_like(x)
    for j in range(start+1,354):
        sole_z,r=profile(side,j,x,y)
        push=np.maximum(0.,z-sole_z)
        compact=.89 if side!='Front' else .75+.14*ease((j-start-6.)/3.)
        trampled=np.maximum(trampled,compact*push)
        # Silt first buckles in two low, torn strips. In the skid, the
        # material which has passed under the dish cannot rise a second time.
        cx,cy,_=sole(side,j)[0]
        a=np.arctan2(y-cy,x-cx)
        f=ease((j-max(start,328 if side=='Aft' else 0))/8.)
        loading=np.maximum(0.,.64*np.cos(a)-.79*np.sin(a))
        band=.367+.035*f+.013*wide
        shoulder=(.0035+.009*loading+.0027*narrow+.003*wide)*f*bell((r-band)/.06)
        available=np.maximum(0.,sole_z-z-.001)
        bank=np.minimum(np.maximum(bank*.94,shoulder),available)
        if side=='Right':
            swept=ease((j-start)/5.)*ease((334-j)/4.)
            outer=bell((r-.409-.024*wide-.009*narrow)/.044)
            torn=.0093*ribs*outer*bell((abs(across)-.341)/.132)
            fringe=np.minimum(np.maximum(fringe,swept*torn),available)
            alive=ease((j-start-1)/7.)*ease((335-j)/4.)
            ring=r-.467-.028*wide-.008*narrow
            bunch=bell(ring/.04)*np.maximum(0.,np.cos(a-.48))**2
            lip=np.minimum(np.maximum(lip,alive*bunch*loose),available)
            fringe=np.maximum(fringe,lip)
        change=np.maximum(bank,fringe)-trampled
        change+=.0019*rake*ease(trampled/.006)
        if side=='Right':
            # Overlapping cuts have a compressed bed and a brighter, torn
            # sunward wall. Leave the contact point untouched at first load.
            scratch=drag*ease((j-start-1-when*8.)/3.)
            change+=np.minimum(scratch,np.maximum(0.,available-change))
        if ((j-start)%3==0 and j<=start+15) or j in (start+1,start+2,333,341,353) or (side=='Front' and j<start+10):
            delta(ob,patch,'Seat %d'%j,change-prev,[(last,0),(j,1)])
            last=j
            prev=change


def crest(side,t,noise):
    """Azimuth-dependent pressure and six tears through the exposed arc.
    The shelf on the lee side is much smaller than the bank ahead."""
    idx=B.LEGS.index(side)
    front=np.maximum(0.,.49*np.cos(t)-.87*np.sin(t))
    flank=np.maximum(0.,np.cos(t-.215))**4
    if side=='Right':
        # A ridge of displaced material is largest at the toe. A torn
        # shoulder turns towards the camera, then dies out into the skid.
        bias=.142+.66*front+.70*flank+.389*bell((t-.82)/.43)
        bias+=.145*bell((t-1.34)/.20)+.10*bell((t-2.28)/.19)
    else:
        bias=.15+.52*front+.21*flank
    rip=1.
    if side=='Right':
        for angle,w in zip((.183,.54,1.17,1.72,-.29,.973)[:NICKS],(.04,.062,.043,.088,.072,.034)):
            rip*=1.-.83*bell((np.sin((t-angle)*.5)*2/w))
    var=1.+.231*np.sin(5*t+.63*idx)+.138*np.cos(13*t-idx)+.073*np.sin(29*t+idx)+.10*noise
    strength=.044 if side=='Right' else .037
    return np.clip(strength*bias*var*rip,0,.054)


def pushed_edge(site,side):
    """Preserve the shared shape keys and action. The original 268 radial
    sections become a rolling edge. Extra keys store only slide residuals."""
    o=B.ob('SITE_Core.'+side+' soil')
    keys=o.data.shape_keys
    base,loaded=keys.key_blocks[:2]
    idx=B.LEGS.index(side)
    rng=np.random.default_rng(SEED+idx)
    n=RIM_SECTIONS
    theta=(np.arange(n)+rng.uniform(-.203,.203,n))*tau/n
    a=np.repeat(theta,10)+rng.uniform(-.0038,.0038,10*n)
    relief=rng.uniform(-1.,1.,n*10)
    r=np.tile([.294,.345,.389,.411,.428,.441,.463,.48,.508,.534],n)
    h=np.tile([-.018,-.002,.43,.82,1.,.83,.42,.19,.02,-.01],n)
    # Broader, more broken on the loaded side. Desynchronise the fractures
    # from the foil pleats and from one another through the depth of the sill.
    r+=.0073*np.sin(7*a+.3+idx)+.0041*np.sin(17*a+idx)+.003*np.sin(34*a)+.002*relief
    if side=='Right':
        # The material folds and breaks obliquely. Offset the fault lines
        # downhill from the high point, keeping the basal skirt continuous.
        widths=1.+.26*np.sin(8*a+.4)+.19*np.sin(19*a)
        r+=widths*(r-.428)*.20+.0028*relief
        r+=.006*np.cos(a-.8)*np.clip(h,0.,1.)
        r+=.014*bell((r-.478)/.029)*ease(np.cos(a-.6))
        faults=a+.72*(r-.428)+.019*np.sin(14*a+38*r)+.011*relief
        high=crest(side,faults,relief)
        # Give some portions a steep, broken wall and others a flatter runout.
        taper=np.maximum(0.,np.sin(8*a+1.1)+.25*np.sin(25*a))
        h=h*(1.-.24*taper*bell((r-.478)/.025))
    else:
        high=crest(side,a,relief)
    start=CONTACT[side]
    def form(j,amount,flat=False):
        (cx,cy,cz),_=sole(side,j)
        if side=='Aft':
            amount*=float(ease((j-328)/4.5))
        if side=='Front':
            amount*=.35+.65*float(ease((j-321)/10.))
        radius=r-(1.-amount)*(.052 if side!='Front' else .097)
        x=cx+radius*np.cos(a)
        y=cy+radius*np.sin(a)
        z=site.height(x,y)
        if flat:
            z-=.005
        else:
            cut=.0035*mottling(x,y,.023,31)+.0019*relief
            if side=='Right':
                cut+=.0022*relief+.0038*mottling(x,y,.012,32)
                # The thin trailing film remains in the wake. Do not drag
                # a rigid ring underneath the unloading side of the foot.
                cut*=.52+.67*np.maximum(0.,np.cos(a-.14))
                amount=amount*(1.+.44*ease((j-start)/2.5)*(1.-amount))
            rise=(high*np.maximum(0.,h)+cut)*amount-.0015
            # Cap the inner slope just inside the moving blanket. A new
            # crescent of material appears only once it clears the curved sole.
            envelope=profile(side,j,x,y)[0]-z+.007
            z+=np.where(h<0.,-.023,np.minimum(rise,envelope))
        return np.column_stack((x,y,z))
    first=form(start,0,True)
    final=form(353,1)
    for data,V in ((o.data.vertices,first),(base.data,first),(loaded.data,final)):
        data.foreach_set('co',V.astype('f').ravel())
    o.data.update()
    o.data.materials[0]=site.moved
    surface.record(o.data,final)
    curve=keys.animation_data.action.fcurves[0]
    frames=sorted(set([start,start+2,start+4,start+7,start+10,start+12,start+16,341,346,353]))
    if side=='Right':
        # Resolve the first few frames of occlusion under the tilted sole.
        frames=sorted(set(frames+[318,320,322,323,326,331,336]))
    poses={start:first}
    for a0,j,a2 in zip(frames,frames[1:],frames[2:]):
        f=curve.evaluate(j)
        desired=form(j,f)
        poses[j]=desired
        correction=desired-(first+(final-first)*f)
        sk=o.shape_key_add(name='PRESS_Skid '+str(j),from_mix=False)
        sk.data.foreach_set('co',(first+correction).astype('f').ravel())
        for t,value in ((a0,0.),(j,1.),(a2,0.)):
            sk.value=value
            sk.keyframe_insert('value',frame=t)
        for pt in keys.animation_data.action.fcurves[-1].keyframe_points:
            pt.interpolation='LINEAR'
    poses[353]=final
    B.on_J(keys)
    site.banks[side]=poses


def probe_bed(ob,patch,jitter,mantle):
    """The north rod lies down from the ferrule inward. It scores one side
    of the bank as it slips south-east. The distal wrapping stays exposed."""
    x,y,z=patch[0].T
    local=(y>4.29)&(y<5.94)&(x>-1.8)&(x<-.91)
    u,v,w=x[local],y[local],z[local]
    grain=jitter[local]
    weight=mantle[local]
    old=np.zeros(len(x))
    scrape=np.zeros(len(u))
    bank=np.zeros(len(u))
    last=307
    for j in (311,314,316,317,319,321,323,325,327,329,331,333,337,341):
        tip=B.probe_tip('Right',j)
        # Gear space after the right leg's -90 degree turn.
        p,r=B.pose(j)
        hinge=Vector(p)+Euler(r).to_matrix()@Vector((-B.LM_PAD_R+B.PROBE_HINGE[1],0.,B.JOINT[2]+B.PROBE_HINGE[2]))
        d,t=line(u,v,tip[:2],hinge[:2])
        side=np.where((u-tip.x)*(hinge.y-tip.y)-(v-tip.y)*(hinge.x-tip.x)<0,1.,-1.)
        # Tube contact is gentle. Specks of glitter appear near the last
        # collar, disappear again and are replaced by the brighter end wrap.
        gap=tip.z+t*(hinge.z-tip.z)-w
        force=ease((.016-gap)/.024)*ease((.71-t)/.14)*ease(t*18.)
        d+=grain*.0024
        scrape=np.maximum(scrape,force*.0048*bell(d/.027))
        outside=(.0022+.004*side)*bell((d-.044)/.019)
        bank=np.maximum(bank*.87,weight*force*outside)
        closing=ease((j-322)/12.)
        hood=closing*bell(d/.042)*ease((t-.069)*17.)*(.003+.008*weight+.002*grain)
        final=force*hood+bank-scrape
        # Soil falls back along the last part of the ferrule. Keep the
        # bright wrapped head uncovered. A short length of the silver collar
        # appears through a tear as the end comes to rest.
        buried=ease((t-.103)*28.)*ease((.60-t)*8.)*ease((.027-gap)/.014)
        fold=bell((d+.003*side)/.038)*buried*ease((j-323)/12.)
        crown=np.clip(gap+.020+.0037*grain+.0055*(weight-.7),0.,.027)
        final+=fold*np.maximum(0.,crown-final)
        change=np.zeros_like(x)
        change[local]=final
        delta(ob,patch,'Shank %d'%j,change-old,[(last,0.),(j,1.)])
        old=change
        last=j
    end=B.probe_tip('Right',353)
    window,_=line(x,y,end[:2],end.lerp(Vector(B.PAD_CENTRES['Right']),.085)[:2])
    opening=-(.0101+.0035*mantle)*bell(window/.037)
    delta(ob,patch,'Wrap',opening,[(327,0.),(329,.52),(333,1.)])


def furrow(ob,patch,side,path):
    """A probe crosses its own track as its hinge tips back. Resolve the
    clumps separately on either wall and keep soil behind the tip still."""
    x,y,z=patch[0].T
    i0=SENSOR[side]
    previous=np.zeros_like(x)
    before=i0
    distance=np.full_like(x,10.)
    nearest=np.zeros_like(x)
    cross=np.zeros_like(x)
    jitter=mottling(x,y,.014,31)
    mantle=.78+.21*mottling(x,y,.067,12)+.21*jitter
    bearing=mottling(x,y,.099,128)
    course=mottling(x,y,.032,117)
    pocked=clamp(.61+.72*bearing+.41*course+.27*jitter)
    for i,(a,b) in enumerate(zip(path[:-1],path[1:]),1):
        j=i0+i
        d,t=line(x,y,a[:2],b[:2])
        take=d<distance
        nearest[take]=(j-1)+t[take]
        cross[take]=np.sign((x[take]-a[0])*(b[1]-a[1])-(y[take]-a[1])*(b[0]-a[0]))
        distance=np.minimum(distance,d)
        interval=2 if side=='Right' and j>=278 else 5
        if j<333 and i>2 and (j-before)<interval:continue
        # At first the microswitch skims. On reversal the collar digs in.
        if side=='Right':
            load=.27+.44*ease((nearest-268.)/17.)+.25*ease((nearest-293.)/19.)
            load*=1.-.58*bell((nearest-288)/3.7)
            load*=1.-.75*bell((nearest-302.6)/1.87)-.26*bell((nearest-313.)/2.)
            # The last centimetres of the bend climb a slight rise. The
            # collar grazes it twice, leaving fine gaps in the cast shadow.
            load*=1.-.66*bell((nearest-297.8)/1.89)-.56*bell((nearest-309.1)/1.31)
        elif side=='Left':
            load=.19+.53*ease((nearest-272.)/18.)
        else:
            # The eastward tip comes to rest nearly flush with the surface.
            # A crack opens intermittently through a dustier stretch.
            load=(.54+.27*course+.13*bearing)*(.98-.71*ease((nearest-321.)/11.))
            load*=1.-.86*bell((nearest-306.)/2.4)-.62*bell((nearest-316.)/1.1)
        width=.032+.005*course+.002*bearing
        r=distance+.0031*jitter+.0025*course
        edge=mantle*bell((r-width)/.014)*(.001+.007*pocked)*(.89+.22*cross)
        trough=bell(r/(.019+.003*jitter))*(.0031+.0044*pocked)
        if side=='Right':
            # The two sides are different. The tangential force picks up
            # the near wall in slivers and combs the far wall almost flat.
            skew=.46*course+.22*jitter
            edge*=1.17+.36*cross+skew
            # A few short collapses in the back wall of the channel leave
            # the deepest patches in shade. Keep the line of the scrape.
            fault=nearest+.50*course+.33*jitter
            torn=.72*bell((fault-315.7)/.90)+.80*bell((fault-320.8)/.86)
            torn+=.64*bell((fault-325.3)/.65)
            edge*=1.-torn*(.60+.38*cross)
            trough*=1.33+.27*course
            rubble=bell((r-width-.018-.005*course)/.014)
            edge+=.0058*rubble*ease(1.4*course+.4*jitter+.34*cross+.24)
            # A little of the broken wall has fallen toward the cut.
            edge+=.0039*torn*bell((r-width*.67)/.010)*pocked
        shape=(edge-trough)*load
        delta(ob,patch,'Tip %d'%j,shape-previous,[(before,0),(j,1)])
        previous=shape
        before=j
    if side=='Right':
        probe_bed(ob,patch,jitter,mantle)
    elif side=='Left':
        d,t=line(x,y,(.22,-.50),path[18,:2])
        w=.024+.013*t+.0055*jitter+.0041*bearing
        tear=np.ones_like(y)
        for a in (.13,.52,.74)[:CUTS]:
            tear*=1.-.90*bell((t-a+.023*course)/.058)
        rise=(.0087+.004*course)*bell((d-w*1.35)/.022)
        shape=(rise-.017*bell(d/w))*tear*mantle*ease(t*8.)*ease((1.-t)*7.)
        delta(ob,patch,'Under skirt',shape,[(255,0.),(265,.5),(276,1.)])


def scour(ob,patch):
    """Material loss in broken rays. A few mm of fines, no exhaust pit."""
    x,y,z=patch[0].T
    r=np.hypot(x,y)
    k=mottling(x,y,.076,15)
    wind=ease((1.76-r+.084*k)/.47)
    stripped=-.0025*wind*(.84+.25*k)
    clump=mottling(x,y,.045,113)
    rng=np.random.default_rng(SEED+31)
    directions=(.27,1.69,2.184,3.55,4.913,5.377)
    for i in range(STREAKS):
        a=directions[i%len(directions)]+rng.uniform(-.216,.216)
        u=x*cos(a)+y*sin(a)
        v=y*cos(a)-x*sin(a)
        half=rng.uniform(.021,.058)
        gain=rng.uniform(.0026,.0072)
        show=ease((u-rng.uniform(.18,.65))/.14)*ease((rng.uniform(1.25,1.81)-u)/.24)
        broken=ease((k+.5)*1.7)
        thread=bell((v+.008*k+.004*clump)/(half*(.61+.4*r)))
        stripped-=gain*show*broken*thread*(1.15+.23*clump)
    delta(ob,patch,'Stripped',stripped,[(217,0.),(255,.13),(289,.42),(317,.79),(341,.96),(353,1.)])


def relief(site,side,material):
    path=trace(side) if side in SENSOR else ()
    patch=site.patch(resolution(site,side,path))
    V,faces,bound=patch
    x,y,z=V.T
    if side=='Right':
        z+=np.where(bound,0.,close_soil(x,y))
    elif side=='Left':
        # Shallow relief persists between the gently scoured rays. A low
        # sun grazes the lips of only the larger relic pits.
        r=np.hypot(x,y)
        relic=.0038*mottling(x,y,.079,95)+.0024*mottling(x,y,.038,99)
        for px,py,size in ((1.18,-.78,.101),(.88,-1.17,.069),(.63,-.88,.044),
                           (.97,.51,.077),(1.12,-.18,.059),(.03,-1.43,.113),(.25,-1.33,.049)):
            d=np.hypot(x-px,1.12*(y-py))/size
            relic+=size*(.025*bell((d-1.)/.25)-.122*clamp(1.-d*d)**1.24)
        z+=np.where(bound,0.,relic*ease((1.71-r)/.33))
    ob=site.piece(side+' bed',patch,material)
    # Suppress an even pebbled look on swept and unbroken patches.
    shade=mottling(x,y,.185,55)
    powder=clamp(.79+.53*shade+.38*mottling(x,y,.084,43))
    age=.015+.139*mottling(x,y,.083,15)+.119*mottling(x,y,.241,4)
    if side=='Right':
        fade=ease((x+3.36)/.33)*ease((-.35-x)/.25)*ease((y-3.65)/.4)*ease((6.85-y)/.37)
    elif side=='Left':
        fade=ease((1.79-np.hypot(x,y))/.37)
    else:
        fade=ease((.595-pad_distance(side,x,y))/.18)
    fade[bound]=0.
    attribute(ob.data,'PRESS_Powder',powder*fade,dtype='FLOAT')
    attribute(ob.data,'PRESS_Initial height',z[read(ob.data.loops,'vertex_index',kind='i')],
              domain='CORNER',dtype='FLOAT')
    attribute(ob.data,'PRESS_Patina',age*fade,dtype='FLOAT')
    if len(path):
        furrow(ob,patch,side,path)
    if side=='Left':scour(ob,patch)
    impression(ob,patch,side)
    pushed_edge(site,side)



def close_soil(x,y):
    """The upper few mm clump under grazing light. Leave the exact original
    contact beds smooth until struck and taper to the surrounding grid."""
    t=ease((x+3.39)/.26)*ease((-.28-x)/.25)*ease((y-3.70)/.22)*ease((6.92-y)/.25)
    t*=ease((pad_distance('Right',x,y)-.28)/.17)
    active=.77+.36*mottling(x,y,.16,11)
    light=.0033*mottling(x,y,.077,13)+.0024*mottling(x,y,.041,2)+.0014*mottling(x,y,.0147,6)
    # Isolated pockets of untouched powder and scoured, coarser material.
    patches=ease(.32+.91*mottling(x,y,.21,212)+.33*mottling(x,y,.037,545))
    light+=patches*(.0033*mottling(x,y,.022,201)+.0015*mottling(x,y,.014,18))
    bush,_=line(x,y,(-2.31,3.92),(-3.08,5.11))
    light+=ease((.336-bush)/.22)*(.0056*mottling(x,y,.051,75)+.003*mottling(x,y,.026,67))
    return t*active*light+pits_and_grooves(x,y)


def scatter_clearance(x,y,r):
    inside=np.minimum.reduce([pad_distance(side,x,y) for side in CONTACT])<.434+r
    for side in SENSOR:
        path=trace(side)
        use=(x>path[:,0].min()-.26)&(x<path[:,0].max()+.26)&(y>path[:,1].min()-.26)&(y<path[:,1].max()+.26)
        d=np.full_like(x[use],9.)
        for a,b in zip(path[:-1],path[1:]):
            d=np.minimum(d,line(x[use],y[use],a[:2],b[:2])[0])
        inside[use]|=d<.033+r[use]
    return inside


def spall_sites(site):
    """Prune isolated sharp points and seat the shared spalls. The larger
    ones nearest the camera get additional planes and a fractured underside.
    The rest stay in their original XY, in a range of depths of burial."""
    rng=np.random.default_rng(SEED+73)
    new=[]
    for name in (B.LAND_GRIT,B.LAND_ROCKS):
        me=B.ob(name).data
        vv=read(me.vertices,'co',3)
        ids=np.arange(len(vv),dtype='i')
        reach=ids.copy()
        ed=read(me.edges,'vertices',2,'i')
        np.maximum.at(reach,ed.min(1),ed.max(1))
        end=np.flatnonzero(np.maximum.accumulate(reach)==ids)+1
        start=np.r_[0,end[:-1]]
        count=end-start
        mn=np.minimum.reduceat(vv,start,axis=0)
        mx=np.maximum.reduceat(vv,start,axis=0)
        ctr=.5*(mn+mx)
        size=(mx-mn).astype('d')
        x,y,z=ctr.astype('d').T
        depth=site.seat(x,y)
        # Reseating only in the landing circle. Bed changes affect the
        # old small contacts in the sprayed foreground most strongly.
        w=np.max(size[:,:2],axis=1)
        active=(np.hypot(x,y)+w*.86<B.LAND_RAD-.001)
        danger=scatter_clearance(x,y,.73*w)
        local=(x>-3.4)&(x<.55)&(y>2.69)
        near=local&active&~danger
        moves=danger&active
        if name==B.LAND_ROCKS:
            priority=w*(1.+1.54*local+.445*(y>4.85))/np.maximum(1.1,np.hypot(x+1.7,y-8.67))
            priority[~near]=0.
            which=np.argsort(priority)[-SPALLS:][::-1]
            site.cores=[slice(start[i],end[i]) for i in which]
            for i in which:
                new.append((x[i],y[i],w[i],size[i,2]))
            moves[which]=True
            squeeze=np.where(local,rng.uniform(.44,.95,len(x)),rng.uniform(.75,1.02,len(x)))
            bury=rng.uniform(.06,.29,len(x))
        else:
            squeeze=np.where(local,rng.uniform(.25,.79,len(x)),rng.uniform(.65,1.02,len(x)))
            bury=rng.uniform(.08,.32,len(x))
        # Old splinters around the ladder foot protrude less from this
        # patch of powder. In particular no tall point can bridge its gap.
        shoulder=np.hypot(x+4.18,y+2.12)
        squeeze*=1.-.58*ease((.69-shoulder)/.45)
        squeeze*=1.-.61*ease((.29-np.hypot(x+3.76,y+.24))/.21)
        # Buried, tilted fracture planes along the far edge of the skid.
        # Wear down tall points across the visible apron, away from the sole.
        apron=active&(x>-4.97)&(x<-2.36)&(y>-.77)&(y<4.82)&(~moves)
        squeeze[apron]*=np.clip(.72*w[apron]/np.maximum(.0001,size[apron,2]),.42,.89)
        if apron.any():
            stone='Shoulder' if name==B.LAND_ROCKS else 'Shoulder gravel'
            tone=stone_material(me.materials[0],stone,.62,1.21,.46)
            me.materials.append(tone)
            first=read(me.polygons,'loop_start',kind='i')
            idx=read(me.loops,'vertex_index',kind='i')[first]
            faces=np.repeat(apron,count)[idx]
            slot=read(me.polygons,'material_index',kind='i')
            slot[faces]=len(me.materials)-1
            me.polygons.foreach_set('material_index',slot)
            smooth=read(me.polygons,'use_smooth',kind='?')
            smooth[faces]=True
            me.polygons.foreach_set('use_smooth',smooth)
        # Fragments on the density boundary retain their entire original form.
        vert=np.repeat(active,count)
        low=depth-.00014-size[:,2]*(.51+bury)*squeeze
        newz=np.repeat(low,count)+(vv[:,2]-np.repeat(mn[:,2],count))*np.repeat(squeeze,count)
        vv[vert,2]=newz[vert]
        vv[:,2]-=np.repeat((size[:,2]+.04)*moves,count)
        me.vertices.foreach_set('co',vv.ravel())
        me.update()
    return new


def spalls(site,spots,rock):
    frag=Pieces(SEED+9)
    rng=frag.rng
    for i,(x,y,width,h) in enumerate(spots):
        z=B.height(x,y)+float(close_soil(x,y))
        angle=rng.uniform(-pi,pi)
        fraction=rng.uniform(.26,.58)
        if i==0:
            # One dark shelf at screen right. Break its profile, keep the
            # value below the pad. The lower edge sits deep in the silt.
            angle=.46
            fraction=.52
        width*=rng.uniform(.81,1.06)
        level=4 if i==0 else 3 if i<4 else 2 if i<15 else 1
        height=min(width*.54,max(width*.21,h*.44))
        if y>6.65:height*=.58+(.32 if x> -1.4 else 0.)
        if x<-2.55 and 3.25<y<5.75:height*=.66
        if i==0:height*=1.16
        frag.chip((x,y,z+height*(fraction-.55)),width,width*rng.uniform(.54,.94),height,
                  angle,level,lean=rng.uniform(-.19,.43),cleft=(i%3!=1),undercut=i<UNDERCUTS)
        if i==0:frag.break_shoulder()
    frag.finish(site.coll,'Breccia spalls',rock)
    # Put the coarse parent stones inside the hewn shells. Their actual
    # silhouette belongs in the height sample used by the blowing fines.
    # The detailed chip is the outer surface at every point.
    mesh=B.ob(B.LAND_ROCKS).data
    orig=read(mesh.vertices,'co',3)
    from mathutils.bvhtree import BVHTree
    from region_press_grit import sphere
    for section,v in zip(site.cores,frag.verts):
        body=orig[section]
        w=(body.min(axis=0)+body.max(axis=0))*.5
        q=(body-w)/np.maximum(np.ptp(body,axis=0),.00001)
        center=v.mean(axis=0)
        rays=q*np.ptp(v,axis=0)
        n=next(n for n in range(5) if len(sphere(n)[0])==len(v))
        hull=BVHTree.FromPolygons(v.tolist(),sphere(n)[1].tolist(),all_triangles=True)
        for i,ray in enumerate(rays):
            hit=hull.ray_cast(center,ray)[0]
            body[i]=center+.86*(np.asarray(hit)-center) if hit else center+.2*ray
    mesh.vertices.foreach_set('co',orig.ravel())
    mesh.update()


def aggregates(site,friable):
    """Five short gravel tongues. Split clods settle at their shallow ends."""
    chunks=Pieces(SEED+11)
    rng=chunks.rng
    sources=np.array([(-1.885,5.188),(-1.181,5.822),(-2.28,5.947),(-.506,4.37),(-1.681,6.635)])[:TONGUES]
    count=CLODS-DRAGGED
    i=np.arange(count)
    x,y=sources[i%len(sources)].T
    x=x+rng.normal(0,.061,count)
    y=y+rng.normal(0,.102,count)
    w=rng.uniform(.007,.024,count)
    x[:TILTED]=rng.uniform(-.56,-.453,TILTED)
    y[:TILTED]=rng.uniform(4.061,4.54,TILTED)
    for k in range(7):
        bad=scatter_clearance(x,y,w*.55)
        x[bad]+=.041
        y[bad]+=.027
    z=site.seat(x,y)
    # The near tongue thins towards the old dimple. In the trough itself
    # poking through the last drift of powder are just a few inclined flakes.
    weather=np.random.default_rng(SEED+47)
    packed=weather.uniform(.08,.44,count)
    broken=weather.uniform(.52,1.05,count)
    for k in range(count):
        angle=rng.uniform(-pi,pi)
        lean=rng.uniform(-.31,.45)
        if k<TILTED:
            angle=rng.uniform(-1.2,-.35)
            lean=rng.uniform(.47,.93)
        height=w[k]*rng.uniform(.21,.57)
        base=.16
        if y[k]>6.4:
            height*=broken[k]
            base=packed[k]
            lean+=.47*np.sin((y[k]-6.4)*51.)
        if k<SPLITS:
            # Two complementary jagged halves, broken in the same direction.
            for side in (-1,1):
                d=w[k]*side*.246
                p=(x[k]+d*cos(angle),y[k]+d*sin(angle),z[k]-.07*height)
                chunks.chip(p,w[k]*.51,w[k]*.63,height*(.93+side*.09),angle,1,lean=lean*.42,cleft=True)
        else:
            chunks.chip((x[k],y[k],z[k]-base*height),w[k],w[k]*rng.uniform(.44,.93),height,
                        angle,1 if w[k]>.012 else 0,lean=lean,cleft=(y[k]>6.4 and k%3==0))
    chunks.finish(site.coll,'Cohesive clods',friable)
    return sources


def carry(site,side,pieces,mat,label,anchors,heights,first,tumble=False):
    """Follow the same material points on the animated soil. Keep the insides
    of the fragments below the crest during translation and during the hold."""
    poses=site.banks[side]
    anchors=np.array(anchors,dtype='i')
    sizes=np.array([len(p) for p in pieces.verts])
    depth=np.array(heights)
    xyz=np.concatenate(pieces.verts)
    if tumble:
        # A loose crust can pivot on its embedded edge. Use local rotational
        # poses, then interpolate on the very same clock as its parent bank.
        rng=pieces.rng
        spin=rng.uniform(.38,1.22,len(depth))
        follow=rng.uniform(-.16,.22,len(depth))
        phase=rng.uniform(0.,.42,len(depth))
        yaw=anchors//10*(tau/RIM_SECTIONS)+follow
        co=np.repeat(np.cos(yaw),sizes)
        si=np.repeat(np.sin(yaw),sizes)
        normal=xyz[:,0]*co+xyz[:,1]*si
        along=-xyz[:,0]*si+xyz[:,1]*co
    def align(j):
        new=poses[j][anchors].copy()
        if j==first:
            # These pieces are part of the undisturbed bed until this
            # section of the moving bank actually reaches them.
            new[:,2]=site.seat(*new[:,:2].T)-depth*1.04-.0015
        else:
            new[:,2]-=depth*(.2+.55*clamp((first+6-j)/6.))
        if tumble:
            roll=ease(((j-first)/10.-phase)/.76)
            bend=spin*(roll-.42-.16*ease((j-331.)/6.))
            ang=np.repeat(bend,sizes)
            radial=np.cos(ang)*normal+np.sin(ang)*xyz[:,2]
            rise=np.cos(ang)*xyz[:,2]-np.sin(ang)*normal
            piece=np.column_stack((co*radial-si*along,si*radial+co*along,rise))
            # The resting phase drives the lower corner back into the bank.
            new[:,2]-=depth*(.19+.25*ease((j-329.)/6.))
        else:
            piece=xyz
        return piece+np.repeat(new,sizes,axis=0)
    V=align(first)
    ob=mesh_object(site.coll,label,V.tolist(),pieces.faces,mat,True)
    surface.record(ob.data,V)
    last=first
    prev=V
    for j in sorted(poses):
        if j<=first:continue
        desired=align(j)
        key(ob,'Roll %d'%j,V+(desired-prev),[(last,0.),(j,1.)])
        prev=desired
        last=j


def dragged_crumbs(site,mat):
    """Larger torn clods and finer crumbly margins. Shear follows the pad
    for only the last few inches, rolling over the lower leading edge."""
    side='Right'
    drag=Pieces(SEED+26)
    rng=drag.rng
    anchors,heights=[],[]
    for k,a in enumerate((-.65,-.404,-.295,-.16,.123,.213,.386,.727,.83)[:DRAGGED]):
        row=int(np.round(a*RIM_SECTIONS/tau))%RIM_SECTIONS
        depth=rng.choice((4,5,6))
        w=rng.uniform(.019,.038)
        h=w*rng.uniform(.32,.48)
        drag.chip((0,0,0),w,.71*w,h,a+.81,2,lean=.34,cleft=k%2==0)
        anchors.append(row*10+depth)
        heights.append(h)
    carry(site,side,drag,mat,'Sliding aggregates',anchors,heights,321,True)
    # Break off small irregular plates of crust on six ledges. They are
    # tucked into the wall, not deposited on top of a finished mound.
    plates=Pieces(SEED+139)
    rng=plates.rng
    anchors,heights=[],[]
    sites=((-0.23,.15,5),(.028,.081,9),(.36,.142,12),(.794,.058,8),
           (1.052,.09,5),(1.38,.14,7))
    for center,scatter,count in sites:
        for i in range(count):
            theta=rng.normal(center,scatter)
            row=int(np.round(theta*RIM_SECTIONS/tau))%RIM_SECTIONS
            radial=int(rng.choice((4,5,5,6,6,7)))
            w=(.011+.033*rng.random()**1.51)*(1.05 if i<2 else .90)
            h=w*rng.uniform(.242,.461)
            a=theta+rng.uniform(.81,2.16)
            plates.chip((0.,0.,0.),w,w*rng.uniform(.43,.94),h,a,1,
                        lean=rng.uniform(-.6,.37),cleft=(i%3==1),undercut=(i%4==0))
            anchors.append(10*row+radial)
            heights.append(h)
    carry(site,side,plates,mat,'Crushed crust',anchors,heights,319,True)
    for side in CONTACT:
        rim=Pieces(SEED+39+B.LEGS.index(side))
        r=rim.rng
        anchors,heights=[],[]
        count=RIM_CHIPS[side]
        start=CONTACT[side]+(7 if side=='Right' else 4)
        for k in range(count):
            theta=r.uniform(-1.412,2.182) if side=='Right' else r.uniform(-pi,.46)
            row=int(np.round(theta*RIM_SECTIONS/tau))%RIM_SECTIONS
            radial=r.choice((4,5,6,7))
            w=r.uniform(.005,.019)
            h=w*r.uniform(.24,.6)
            rim.chip((0,0,0),w,.8*w,h,theta+1.52,1 if w>.016 else 0,lean=.12)
            anchors.append(row*10+radial)
            heights.append(h)
        carry(site,side,rim,mat,side+' shear fragments',anchors,heights,start)


def grains(site,sources,spots,material):
    """Older crater ejecta and fine crumbs caught in sheltered pockets.
    Partly expose seven groups amongst the radial streamer remnants."""
    batch=Pieces(SEED+14)
    rng=batch.rng
    pairs=[]
    for i in range(EXPOSED):
        a=rng.uniform(0,tau)
        r=rng.uniform(.68,1.49)
        pairs.append([r*cos(a),r*sin(a)])
    centers=np.vstack((sources,np.array(spots)[:,:2],pairs,
             np.column_stack((rng.uniform(-2.49,-.43,47),rng.uniform(3.98,6.59,47)))))
    idx=rng.integers(0,len(centers),GRAINS)
    x,y=centers[idx].T
    scale=rng.uniform(.011,.121,GRAINS)
    x=x+rng.normal(size=GRAINS)*scale
    y=y+rng.normal(size=GRAINS)*scale*1.19
    # Scatter on the bright rim, with breaks through it. Preserve pockets of
    # bare silt between sprays and keep the crest from looking outlined.
    n=371
    a=rng.uniform(-1.481,1.919,n)
    d=rng.uniform(.429,.552,n)
    x[:n]=B.PAD_CENTRES['Right'][0]+d*np.cos(a)
    y[:n]=B.PAD_CENTRES['Right'][1]+d*np.sin(a)
    size=.0021+.0081*rng.random(GRAINS)**2.83
    for k in range(7):
        bad=scatter_clearance(x,y,.6*size)|(np.hypot(x,y)>B.LAND_RAD-.022)
        m=np.count_nonzero(bad)
        if not m:break
        x[bad]=rng.uniform(-2.64,-.4,m)
        y[bad]=rng.uniform(4.,6.42,m)
    z=site.seat(x,y)-size*rng.uniform(.0,.157,GRAINS)
    under=np.hypot(x,y)<1.72
    z[under]-=.00007
    size[under]*=1.72
    batch.granules(np.column_stack((x,y,z)),size)
    batch.finish(site.coll,'Anchored grit',material)
    # Small angular chips settle in discontinuous pockets where moving
    # powder is screened by a stone. Others lie just beyond the swept toe.
    chips=Pieces(SEED+112)
    r=chips.rng
    centers=np.array([(-.445,4.18),(-.584,4.668),(-.617,4.681),(-.908,4.886),
                      (-.973,4.876),(-1.615,5.165),(-1.45,5.606),(-1.774,5.794),
                      (-2.157,6.052),(-2.57,5.33),(-2.41,6.039)])
    ids=r.choice(len(centers),size=385,p=np.array([1,3,5,3,2,4,2,3,4,3,3])/33.)
    shift=.012+.115*r.random(len(ids))**1.59
    a,b=(centers[ids]+r.normal(0.,1.,(len(ids),2))*shift[:,None]).T
    w=np.r_[r.uniform(.003,.005,159),r.uniform(.005,.009,131),
            r.uniform(.009,.015,78),r.uniform(.015,.026,17)]
    for _ in range(5):
        bad=scatter_clearance(a,b,w*.62)
        a[bad],b[bad]=(centers[ids[bad]]+r.normal(0.,.041,(sum(bad),2))).T
    ok=~scatter_clearance(a,b,w*.62)
    a,b,w=a[ok],b[ok],w[ok]
    h=site.seat(a,b)-w*r.uniform(.042,.205,len(w))
    chips.granules(np.column_stack((a,b,h)),w,flakes=True)
    chips.finish(site.coll,'Sheltered flakes',material)
    # Shoulders around the granular islands are part of the same powder.
    # The map is generated once in site space and packed with the shot.
    runs=list(zip(x,y,size))+list(zip(a,b,w))+[(u,v,w) for u,v,w,_ in spots]
    skin.assign(site.fresh,skin.relief(runs))


def probe_margin(site,mat):
    """Small crumbs loosened in the two passages of the north probe. Each
    is embedded in a particular vertex of the scratch. Transfer the vertical
    component of that vertex's keys, preserving physical contact in between."""
    rng=np.random.default_rng(SEED+61)
    bed=B.ob('PRESS_Right bed')
    xyz=read(bed.data.vertices,'co',3)
    x,y,z=xyz.T
    ids=np.flatnonzero((x>-1.86)&(x<-1.06)&(y>5.21)&(y<6.59))
    path=trace('Right')
    chips=Pieces(SEED+62)
    # Small, unconnected fragments caught under the folded rod, and a few
    # groups along only one wall of the returning scrape.
    anchors=[]
    for j,sign,n in SENSOR_CRUMBS:
        k=j-SENSOR['Right']
        tangent=path[k+1,:2]-path[k-1,:2]
        tangent/=max(.0001,np.linalg.norm(tangent))
        perp=np.array([-tangent[1],tangent[0]])*sign
        for i in range(n):
            center=path[k,:2]+tangent*rng.normal(0,.028)+perp*rng.uniform(.019,.049)
            dist=((x[ids]-center[0])**2+(y[ids]-center[1])**2)
            idx=ids[np.argmin(dist)]
            if idx in anchors:continue
            anchors.append(idx)
            w=rng.uniform(.003,.014) if i>0 else rng.uniform(.014,.021)
            h=w*rng.uniform(.19,.51)
            chips.chip((x[idx],y[idx],z[idx]-h*rng.uniform(.20,.51)),w,
                       w*rng.uniform(.52,1.03),h,rng.uniform(0.,tau),int(i<2),
                       lean=rng.uniform(-.32,.49),cleft=i==0)
    sizes=np.array([len(v) for v in chips.verts])
    verts=np.concatenate(chips.verts)
    ob=mesh_object(site.coll,'Probe margin',verts.tolist(),chips.faces,mat,True)
    surface.record(ob.data,verts)
    sk=bed.data.shape_keys
    for action,pose in zip(sk.animation_data.action.fcurves,sk.key_blocks[1:]):
        offsets=read(pose.data,'co',3)[anchors,2]-z[anchors]
        if np.max(abs(offsets))<1.e-6:continue
        coords=verts.copy()
        coords[:,2]+=np.repeat(offsets,sizes)
        key(ob,pose.name.replace('PRESS_',''),coords,[tuple(p.co) for p in action.keyframe_points])


def deposits(site):
    rock=B.ob(B.LAND_ROCKS).data.materials[0]
    basalt=stone_material(rock,'Impact faces',.73,1.24,.41)
    crumbs=stone_material(B.ob(B.GROUND).data.materials[0],'Agglutinates',.46,1.10,.53)
    grit=stone_material(rock,'Specks',.52,1.52,.28)
    spots=spall_sites(site)
    spalls(site,spots,basalt)
    sources=aggregates(site,crumbs)
    grains(site,sources,spots,grit)
    torn=crumbs.copy()
    torn.name='PRESS_Loosened silt'
    surface.fixed_texture(torn)
    dragged_crumbs(site,torn)
    probe_margin(site,torn)
    from region_press_roll import loosened
    loosened(site,torn,sole,SEED+311)


def build():
    coll=bpy.data.collections.new('PRESS')
    bpy.context.scene.collection.children.link(coll)
    site=Site(coll)
    parent=B.ob(B.GROUND).data.materials[0]
    mat=surface.bed_material(parent)
    site.fresh=mat
    site.moved=surface.moving_material(parent)
    site.banks={}
    for side in CONTACT:
        relief(site,side,mat)
    site.lowest_surface()
    deposits(site)
    site.commit()
