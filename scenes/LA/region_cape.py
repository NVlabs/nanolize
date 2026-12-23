"""The empty camera line at 39A. All distances in metres from the stack.

BASE_C is the survey.  Keep its objects and the Merritt grid intact.  Only the
eastern lawns need a high resolution cover map.  Its origin is in world XY so
moving the camera or changing the aperture never changes the marks in the grass.
"""
import math
from math import sin, cos, pi, tau, radians, sqrt, hypot
import random
import bpy
from mathutils import Vector
import numpy as np
import base
import shared as s

SEED = 19690716
FIELD_SEED = 71539
RUSH_SEED = 60671
BREEZE_BANDS = 6
BUNCHES_PER_STAND = 6
RUSH_LEAVES = 11
VERGE_PATCHES = 110
PAVEMENT_BAYS = 179
WALK_SLABS = 39
TURNOUT_BAYS = 90
SILT_PATCHES = 635
FRINGE_PATCHES = 820
MOWING_WIDTH = 3.52
MOWING_AGES = (.20,-.15,.09,.09,.26,-.15,.07)
HATCH_STEPS = 36
# station, bank, number of clumps. Narrowest portion seen in S2.
RUSH_BEDS = (((65.,-1,6),(82.,1,4),(97.,-1,9),(108.,-1,2),(121.,1,3)),
           ((42.,1,4),(56.,-1,6),(74.,-1,7),(108.,1,5),(128.,-1,3),(168.,1,4)),
           ((12.,1,4),(24.,-1,9),(39.,-1,3),(57.,1,7),(82.,-1,4),(94.,1,3),
            (122.,1,3),(151.,1,3),(215.,1,4)))
WEST_SEED = 27651
NW_PATCHES = ((-315.,498.,13.,3.19),(-285.,509.,15.,3.71),(-266.,504.,9.,2.62),
            (-238.,512.,13.,3.86),(-228.,506.,9.,2.3),(-221.,517.,11.,3.3))
N_VARIANTS = 11
DUNE_SEED = 39506
G = base.GRADE
S = base.SEA
R = base.SITE_R
Q = R * (sqrt(2)-1)
A = (88.,17.)
B = (409.,-237.)
# Axis, asphalt width, level of the running surface
DRIVES = ((A,B,7.2,.145), ((R,Q),(R,-Q),9.,.1395), ((R,-Q),(Q,-R),9.,.1395))
# The longitudinal run uses the shared dark channel. Others are grassed swales.
DRAINS = (((111.,-160.),(111.,73.),3.4), ((116.,12.),(447.,12.),2.6),
          ((116.,-51.),(375.,-256.5),2.2))
PUDDLES = ((192,23,16,5,-.22), (171,-61,11,5,-.84), (247,-139,11,6,-.38),
           (286,-41,16,5,.25), (360,-110,17,8,-.35), (140,-87,9,5,.24),
           (178,-126,7,3,.37), (291,18,29,6,.07), (127,-19,12,2,1.5))
# Branches on either side of a culvert, joining the service lane.
TRACKS = ((((181.,59.),(180.,31.),(181.,12.),(181.,-25.),(179.,-42.),
          (176.,-48.),(170.,-51.)),.78),
        (((173.,-49.), (164.,-63.),(151.9,-79.55),(137.,-98.),(129.,-100.),(115.,-101.)),.69),
        (((404.,17.),(371.,16.),(361.,12.),(353.,-6.),(345.,-27.),(341.,-41.)),.52),
        (((263.,-195.),(265.,-167.),(267.,-154.),(280.,-138.),(290.,-135.),(297.,-136.)),.85),
        (((398.,-215.),(358.,-193.),(337.,-181.),(304.,-175.),(258.,-169.)),.57))
# chainage, side of road, length / width
RUTS = ((45.,118.,5.9),(121.,180.,-6.3),(206.,285.,5.9),(306.,361.,-6.8))
PATCHES = ((81,1,15.,2.8), (146,-1,12.,3.1), (231,-1,21.,2.5))
# swale, station, hand downstream
CULVERTS = ((1,65,1),(1,244,-1),(2,46,1),(2,163,-1))
# Low thickets return where the mower skirts a pipe or a low spot.
# The eleventh lies under the new bypass. Keep the old soil mark but clear
# its plants as part of the Paved clearance pass.
INCIDENTS = ((192,23,14,6), (171,-61,7,4), (241,-140,9,5), (290,-43,11,7),
             (348,-142,12,8), (132,-69,8,5), (152,-116,8,4),
             (271,20,11,5), (218,-11,18,7), (327,-226,8,4), (370,-197,7,3))
FIELD_BOX = (60., -286., 470., 84.)
METRES_PER_TEXEL = .20
# Notches in the western flank of the barrier island
WASHOUTS = ((-1440,86),(-1245,55),(-1115,36),(-963,49),(-743,89),(-595,55),
            (-469,34),(-321,60),(-124,36),(55,72))
RIDGES = 5
# Old windrows between the washouts. Each tuple gives centre along beach,
# half-length, elevation gain over the underlying low crest and canopy density.
COPSES = ((-1200.,31.,1.6,.80),(-1064.,58.,1.86,.92),(-912.,32.,1.4,.35),
          (-849.,64.,2.25,.82),(-688.,44.,1.58,.63),(-647.,26.,.89,.52),
          (-518.,34.,1.76,.7))
WIND = Vector(base.WIND).normalized()

def vec(a,b):
    length = hypot(b[0]-a[0],b[1]-a[1])
    return (b[0]-a[0])/length,(b[1]-a[1])/length,length

def along(a,b):
    u,v,length = vec(a,b)
    def at(t,d=0,z=0):
        return (a[0]+t*u-d*v, a[1]+t*v+d*u, G+z)
    return at,length

def crop_colour(v):
    return np.clip(v,0.,1.)

def _cloud(rng,xt,yt,radius,xstretch=1.):
    """Random field in the XY survey. A different bandwidth per process."""
    def basis(p):
        i = p.astype(np.int32)
        d = p-i.astype('f')
        return i,d*d*(3.-2.*d)
    i,u=basis(xt / (radius*xstretch))
    j,v=basis(yt / radius)
    z=rng.standard_normal((int(j[-1])+2,int(i[-1])+2),dtype=np.float32)
    a = z[:,i]*(1.-u)+z[:,i+1]*u
    return a[j,:]*(1.-v[:,None])+a[j+1,:]*v[:,None]

def easements(x,y,ragged,fine):
    """The crossings predate the last cut. Paired tyres flattened the runners
    where linemen turned off a service drive to work below the marker posts."""
    worn=np.zeros_like(ragged)
    p=METRES_PER_TEXEL
    x0,y0,_,_=FIELD_BOX
    nx,ny=x.shape[1],y.shape[0]
    for route,weight in TRACKS:
        for a,b in zip(route,route[1:]):
            sx=slice(max(0,int((min(a[0],b[0])-5-x0)/p)),min(nx,int((max(a[0],b[0])+5-x0)/p)))
            sy=slice(max(0,int((min(a[1],b[1])-5-y0)/p)),min(ny,int((max(a[1],b[1])+5-y0)/p)))
            xx=x[:,sx]-a[0]
            yy=y[sy,:]-a[1]
            h,k,l=vec(a,b)
            u=h*xx+k*yy
            v=h*yy-k*xx
            t=np.maximum(0., np.maximum(-u,u-l))
            f=ragged[sy,sx]
            z=fine[sy,sx]
            r=np.hypot(t,v)+.075*f
            rim=crop_colour((2.2-r+.37*f)*1.45)
            tyre=crop_colour(1.-abs(r-.91)*2.5)
            worn[sy,sx]=np.maximum(worn[sy,sx],weight*(.24*rim+.79*tyre)*crop_colour(1.08-.36*z+.21*f))
    return worn

def root_zone(ny,nx,clumps):
    """Older stands leave a patch of sheltered, unmown grass around
    their roots. Accumulate coverage on a coarse survey of the clumps
    that passed the pavement clearance test. Sample back on the turf."""
    p=METRES_PER_TEXEL
    x0,y0,_,_=FIELD_BOX
    step=4
    grid=np.zeros((ny//step+3,nx//step+3),dtype='f')
    x,y,z,r,h,theta=np.asarray(clumps,dtype='f').T
    u=np.rint((x-x0)/(p*step)).astype('i')
    v=np.rint((y-y0)/(p*step)).astype('i')
    np.add.at(grid,(v,u),r*r+.26*h)
    def spread(a):
        # Compact triangular filter, supported a little farther along X
        # where the low grass follows the old service grading.
        b=np.pad(a,((2,2),(3,3)))
        c=sum((w*b[:,j:j+a.shape[1]] for j,w in enumerate((1,2,3,4,3,2,1))))
        return sum(w*c[j:j+a.shape[0],:] for j,w in enumerate((1,2,3,2,1)))/144.
    narrow=spread(grid)
    broad=spread(spread(narrow))
    fill=1.-np.exp(-1.45*narrow-.82*broad)
    ux=(np.arange(nx,dtype='f')+.5)/step
    vy=(np.arange(ny,dtype='f')+.5)/step
    i,j=ux.astype('i'),vy.astype('i')
    fx,fy=ux-i.astype('f'),(vy-j.astype('f'))[:,None]
    rows=fill[:,i]*(1.-fx)+fill[:,i+1]*fx
    return rows[j,:]*(1.-fy)+rows[j+1,:]*fy


def lawn_image(im,clumps):
    """Generate a single packed negative of the eastern fields. 0.20 m/texel.
    Vary the length of the crop, the colour of old cuttings and the amount
    of exposed fill separately. Keep the mown margins on the correct side
    of the asphalt. No projected photography."""
    x0,y0,x1,y1=FIELD_BOX
    p=METRES_PER_TEXEL
    nx,ny=round((x1-x0)/p),round((y1-y0)/p)
    rng=np.random.default_rng(FIELD_SEED)
    u=(np.arange(nx,dtype='f')+.5)*p
    v=(np.arange(ny,dtype='f')+.5)*p
    x=u[None,:]+x0
    y=v[:,None]+y0
    def cloud(r,a=1.):return _cloud(rng,u,v,r,a)
    wide=cloud(74.)
    flow=cloud(23.,1.25)
    tufts=cloud(6.6,1.4)
    fine=cloud(1.7)
    litter=cloud(.54)
    fleck=rng.standard_normal((ny,nx),dtype=np.float32)
    ragged=.52*tufts+.47*fine+.30*litter+.14*fleck
    # Orthogonal service swales intersect diagonal easements in L01/03.
    # Each interior gets its own mowing pass, stopping just short of a ditch.
    a,b,L=vec(A,B)
    cross=(y-A[1])*a-(x-A[0])*b
    run=(x-A[0])*a+(y-A[1])*b
    bounds=cross+.32*ragged
    sides=y+.24*ragged
    turn=x+.42*ragged
    idx=np.select([sides>12, bounds>9, bounds>-39, sides< -166, turn<116, turn<214],
                  [0,1,2,3,4,5],default=6)
    ages=np.array(MOWING_AGES,dtype='f')
    age=ages[idx]
    axis=np.choose(idx,[y*1.02,x*.49+y*.87,cross,y,x,y,cross])
    # Side by side mower passes. Weathering blurs most of the edges.
    phase=(axis+.119*tufts+.41*flow+.064*fine+.043*litter)/MOWING_WIDTH
    marks=rng.uniform(-1,1,600).astype('f')
    lane=np.floor(phase).astype(np.int32)
    passes=marks[lane%len(marks)]
    # Undulating edges where the cutter bounces and wheels overlap.
    frac=phase-lane.astype('f')
    passes+=(marks[(lane-1)%len(marks)]-passes)*crop_colour(1.-frac*5.1)
    del lane,frac
    wear=crop_colour(1.-np.abs(phase-np.rint(phase))*11.)
    # A swath of new cut carries the mower's wheel overlap. Where the
    # regrowth is longest the straight edges are lost under the seed heads.
    field=.416+.102*wide+.128*flow+.072*tufts+.054*fine+.043*litter+.038*fleck
    swath=crop_colour(.76+.24*flow+.15*tufts)
    field+=age+swath*(.185*passes-.184*wear)
    # Long, irregular runs of different ages are more visible from the
    # tower than the rotation of individual mower passes.
    rib=np.floor((phase+.1*ragged)*.24).astype('i')
    field+=.094*marks[(rib+66)%len(marks)]*swath
    del rib,swath
    verge=np.minimum.reduce((np.abs(cross)-3.6,np.abs(y-12.)+x*0.-2.,
                             np.abs(x-111.)+y*0.-3.,np.abs(cross+38.)-1.9))
    skirt=crop_colour(1.-np.abs(verge-3.3+.45*ragged)/3.75)
    field+=.192*skirt+.06*crop_colour(1.-abs(cross-8+.32*ragged))
    # Continuous headlands show the last short cut round both drains.
    # The deck is turned back on the old service road, not over the scarp.
    headland=np.minimum(np.abs(y-12)+0.*x,abs(cross+38.))
    verge_pass=crop_colour((6.5-headland+ragged*.45)*1.4)
    field+=verge_pass*(.13-.18*passes)
    field-=.142*crop_colour(1.24-abs(headland-6.7+.28*tufts)*2.5)
    del headland,verge_pass
    pale=crop_colour((.27*flow+.23*tufts+.25*fine+.16*litter+.10*fleck-.92)*1.62)
    # Intrusions of shell sand where the topsoil runs out.
    pale+=.31*crop_colour((1.1+ragged+.38*flow-np.maximum(verge,0.))*.69)
    wet=crop_colour((-.42*wide-.39*flow-.23*ragged-.64)*.73)
    for cx,cy,rx,ry,t in PUDDLES:
        sx=slice(max(0,int((cx-x0-rx*2)/p)),min(nx,int((cx-x0+rx*2)/p)))
        sy=slice(max(0,int((cy-y0-rx*2)/p)),min(ny,int((cy-y0+rx*2)/p)))
        tx=x[:,sx]-cx
        ty=y[sy,:]-cy
        d=((tx*cos(t)+ty*sin(t))/rx)**2+((ty*cos(t)-tx*sin(t))/ry)**2
        f=d+.44*ragged[sy,sx]+.17*litter[sy,sx]
        wet[sy,sx]+=.84*crop_colour(1.27-f)
        pale[sy,sx]+=.29*crop_colour(1.-abs(f-1.65)*2.3)
    # Dense brush rarely stops abruptly on short grass. A low green skirt
    # and thatch bind the isolated stands to the old silty field drains.
    long_grass=np.zeros_like(ragged)
    for cx,cy,rx,ry in INCIDENTS:
        sx=slice(max(0,int((cx-x0-rx*2)/p)),min(nx,int((cx-x0+rx*2)/p)))
        sy=slice(max(0,int((cy-y0-ry*2)/p)),min(ny,int((cy-y0+ry*2)/p)))
        radius=((x[:,sx]-cx)/rx)**2+((y[sy,:]-cy)/ry)**2
        lip=crop_colour(.94-radius*.56+ragged[sy,sx]*.29)
        field[sy,sx]-=.29*lip
        wet[sy,sx]+=.17*lip
        pale[sy,sx]*=1.-lip*.51
        # An uneven skirt of taller, uncut runners. The root system
        # sprawls sideways from the tufts towards the wetter side of
        # the low spot. Retain the soft variations in soil inside.
        ry0=(y[sy,:]-cy)/ry
        rx0=(x[:,sx]-cx)/rx
        r0=rx0+.24*ry0+.12*tufts[sy,sx]
        r1=ry0-.32*rx0+.18*flow[sy,sx]
        sod=crop_colour(1.34-.98*r0*r0-.76*r1*r1+.37*ragged[sy,sx])
        high=crop_colour(.59+.29*fine[sy,sx]+.26*litter[sy,sx])
        long_grass[sy,sx]+=sod*high
    # Moisture follows the ditches. The bare streak above each comes and goes.
    sediment=np.zeros_like(ragged)
    scour=np.zeros_like(ragged)
    thatch=np.zeros_like(ragged)
    for ix,(start,end,w) in enumerate(DRAINS):
        h,k,l=vec(start,end)
        dx=x-start[0]
        dy=y-start[1]
        t=h*dx+k*dy
        side=-k*dx+h*dy
        d=np.abs(side+.34*ragged+.32*flow)
        edge=np.maximum(-t,t-l)
        wet+=.761*crop_colour((w+.7-d-.38*edge.clip(min=0))*.56)
        pale+=.43*crop_colour(1.05-np.abs(d-w-.3+fine*.21)-edge.clip(min=0))*crop_colour(.52+.34*flow+.52*tufts)
        if ix:
            # An interrupted iron-stained seam edged by a ragged belt of
            # uncut rushes. The shell sand is only exposed on the outer lip.
            ch=abs(side+.26*tufts+.24*flow+.124*fine+.062*litter)
            downstream=crop_colour(.69+.47*tufts+.31*flow+.28*fine)
            scour+=crop_colour((.74+.62*downstream-ch)*2.46)*crop_colour(1.-edge)
            thatch+=crop_colour((2.01+.41*tufts+.61*ragged-ch)*1.13)*crop_colour(1.-edge)
            del ch,downstream
        # Silt scours, narrow exposed sand and a dark, intermittent runnel.
        deposited=crop_colour(w*.79-d+.39*fine+.41*tufts+.19*flow-.22)
        wet_sand=crop_colour(.58+.32*flow+.22*tufts+.18*fine+.14*litter)
        sediment+=deposited*wet_sand*crop_colour(1.-edge)*(.36 if ix else 1.)
        if ix==2:
            # A broad mowing lane along the south side of the ditch.
            side=k*dx-h*dy
            field+=.185*crop_colour((3.-np.abs(side-w-3.2+.29*ragged))*.77)
            pale+=.39*crop_colour(.3+flow*.3+fine*.32)*crop_colour(1.1-abs(np.abs(side-6.5)-.88)*2.4)
    tracks=easements(x,y,ragged,fine)
    # Scuffed vehicle turns at the two approaches. Bare shell-grit from
    # the shoulder fans out where turning tyres have dragged it inland.
    for t0,hand,skew in ((111.,1.,-.37),(248.,-1.,.27)):
        away=cross*hand-3.48
        u0=run-t0-skew*away-.22*fine
        r=crop_colour((3.2+3.6*crop_colour(1.-away*.17)-abs(u0)+.44*ragged)*.64)
        tracks+=r*crop_colour((10.-away)*.18)*crop_colour(.69+.15*tufts+.16*litter)*crop_colour(away+.67)
    del r,u0,away
    # Several metres around a track are kept cut, especially at pipe crossings.
    # The service pair crossed the wide island at the north and the thinner
    # tongue inside the drive in different seasons.
    for axis,along_t,k,l in ((x-181.,y,-31.,65.),(y-1.35*(x-152.)+79.6,x,132.,170.)):
        inside=crop_colour(np.minimum(along_t-k,l-along_t)*.17)
        strip=crop_colour((4.32-abs(axis+.23*ragged))*1.51)
        field+=.156*strip*inside
    # A warmer feathered collar of roadbase. Mower and truck turn marks
    # partly overlap it, some still hidden by the raised gravel shoulder.
    d=np.abs(cross)-3.6
    shell_d=d+.35*ragged+.27*tufts-.27*np.sign(cross)
    pale+=crop_colour((1.82-shell_d)*.76)*1.22
    pale+=crop_colour((2.9-shell_d)*.29)*crop_colour(.33+.29*fine+.29*litter)
    for i,(t0,t1,side) in enumerate(RUTS):
        w=run-t0
        h=t1-t0
        dist=cross-side+(.23+.004*w)*tufts*.48
        rut=crop_colour(.88-abs(abs(dist)-.815)*2.85+.06*litter)
        tracks+=rut*crop_colour(.63+.34*tufts+.19*fine)*crop_colour(np.minimum(w,h-w)*.125)
    # Small flecks of yellow flowers in islands within the mown field (L11).
    wild=crop_colour(.58*cloud(13.)+.28*cloud(3.3)+.19*fine+.14*litter-.586)
    # The yellow low bloom in L11 persists in the parcels not mown last week.
    wild*=crop_colour((.74-field)*1.98+.22)
    wild*=crop_colour(.61+.29*fleck+.31*litter+.16*fine)*crop_colour(verge*.46)

    # Wide windblown strip at the perimeter drive.
    r=np.maximum(np.abs(x), np.maximum(np.abs(y), (x+np.abs(y))*.70710678))
    pale+=.85*crop_colour((r-448.+ragged)*.65)
    field=crop_colour(field)
    wet=crop_colour(wet+.061*fine+sediment*.52)
    pale=crop_colour(pale*(1.-wet)+tracks*.946+sediment*.58)
    grain=.021*tufts+.043*fine+.10*litter+.071*fleck
    scour*=crop_colour(.54+.35*flow+.31*tufts+.17*fine+.09*litter)
    thatch*=crop_colour(.65+.28*fine+.12*litter)
    # Darker peat keeps fragments of high grass visually joined. The
    # channel fines vary from a dry pale bank to almost black in the dip.
    wilt=crop_colour(.42+.41*flow+.19*fine+.14*litter)
    spill=crop_colour(.14+.43*flow+.29*tufts+.31*litter)
    # The same mowers pick up stubble along the hard seams of old
    # fill. Let most swaths wear back into the grass on either side.
    straw=cloud(1.52,9.3)
    thread=crop_colour((straw-.55+.32*flow+.48*ragged)*.81)
    field=crop_colour(field+.14*thread-.064)
    rooted=root_zone(ny,nx,clumps)
    rooted*=crop_colour(.64+.23*ragged+.18*litter)*(1.-.63*thatch)*(1.-tracks.clip(0,1))
    long_grass=crop_colour(long_grass*.85)*(1.-pale.clip(0,1))*(1.-wet*.46)
    rgba=np.ones((ny,nx,4),dtype='f')
    for j,(deep,cut,mud,dry) in enumerate(zip((39,59,38),(91,81,48),(50,50,36),(135,122,94))):
        c=deep+(cut-deep)*field
        c+=(mud-c)*wet
        c+=(dry-c)*pale
        c+=((169.,116.,31.)[j]-c)*wild*(1.-wet)*.66
        c+=((44,53,31)[j]+(28,19,9)[j]*wilt-c)*thatch
        c+=((21,26,22)[j]+(28,19,15)[j]*spill-c)*scour
        c+=((21,43,22)[j]+(16,12,7)[j]*wilt-c)*long_grass
        c+=((37,48,28)[j]+(11,9,4)[j]*wilt-c)*rooted
        c*=1.+grain
        rgba[:,:,j]=np.clip(c,19.,187.)/255.
    asphalt_wear(run,cross,flow,tufts,fine,litter,fleck,rgba)
    spur_wear(run,cross,flow,tufts,fine,litter,fleck,rgba)
    # Store as an ordinary sRGB byte image, once per scene.
    im.pixels.foreach_set(rgba.ravel())
    im.update()
    im.pack()
    return im

class Cape:
    def __init__(self):
        self.root=base.root(base.COAST)
        self.collection=base.collection('CAPE')
        self.k=s._Kit('CAPE_Land')
        self.k.collection=self.collection
        self.f=s._Steel(self.k,self.root)
        self.rng=random.Random(SEED)
        self.edits=[]
    def flush(self,name):
        self.f.flush(name)
    def face(self,m,*points):
        s._ground_face(self.f,m,*points)
    def bar(self,m,a,b,w,h=None,n=4):
        self.f.member(a,b,w,m,h,n)
    def box(self,m,centre,size):
        x,y,z=centre
        dx,dy,dz=size
        self.bar(m,(x-dx/2,y,z),(x+dx/2,y,z),dy,dz)
    def pigment(self,name,hi,lo=None,scale=.1,fine=1.,height=.015,rough=.86,spec=.22,metal=0.):
        if lo:
            m=s._ground_finish(self.k,name,hi,lo,scale,fine,height,rough)
        else:m=self.k.mat(name,hi,metal,rough)
        p=m.node_tree.nodes.get("Principled BSDF")
        p.inputs['Specular IOR Level'].default_value=spec
        p.inputs['Metallic'].default_value=metal
        return m
    def assign(self,which,material):
        self.edits.append((base.root('BASE_C.'+which),material))
    def finish(self):
        # Commit only after the new layer is complete. Never modify a BASE
        # material or a mesh in another package.
        for ob,m in self.edits:
            if ob.data.users>1:
                ob.data=ob.data.copy()
                ob.data.name='CAPE_'+ob.name[7:]
            ob.data.materials[0]=m

def materials(c):
    p=c.pigment
    c.shell=p('Shell sand','B5A783','69624B',.31,1.7,.034)
    c.crust=p('Coquina','918267','635844',.26,2.6,.023)
    c.road=p('Oxidised asphalt','6F6D64','4D4A44',.25,1.4,.021,.86,.15)
    c.patch=p('Resurfaced','807961','5C5F5B',.37,1.8,.015,.82,.14)
    c.scuff=p('Rubber','6B695C','474640',.25,1.,.004,.65,.24)
    c.wash=p('Alluvium','5D563F','40392E',.67,1.2,.048,.9,.059)
    c.track=p('Wheel marks','8F805D','625F43',1.43,2.53,.042,.89,.115)
    c.earth=p('Swale','504B35','222920',.24,1.34,.084,.92,.065)
    c.bent=p('Bunchgrass','86804A','48512D',.34,1.37,.105,.94,.1)
    c.sedge=p('Reeds','6A723B','303E2B',.59,2.7,.15,.9,.09)
    c.woody=p('Wax myrtle','455636','212D27',.65,1.86,.24,.97,.11)
    c.cast=p('Weathered cement','B6AD97','736F62',.95,3,.005,.81)
    c.lime=p('Painted block','D6D0BB','958F7E',.46,1.,.004,.8,.28)
    c.tint=p('Window glass','29363B',rough=.27,spec=.65,metal=.34)
    c.tar=p('Shadow stripe','3B3C3A',rough=.81)
    c.iron=p('Dull steel','898C89','474F51',.9,3.,.003,.62,.48,.46)
    c.alloy=p('Spun aluminium','C0BCAB','777776',1.2,3.,.003,.48,.5,.52)
    c.flashed=p('Weathered tin','B9AC8D','785538',.94,3.,.006,.72,.4,.27)
    c.assign('Site.Service road',c.road)
    c.assign('Site.Drain',c.earth)
    c.assign('Site.Sand',c.shell)

def eastern_lawns(c):
    mat=c.pigment('Managed turf','887A45','3D492F',.09,1.35,.086,.96,.085)
    tree=mat.node_tree
    n,l=tree.nodes.new,tree.links.new
    p=tree.nodes.get('Principled BSDF')
    world=n('ShaderNodeNewGeometry')
    world.location=(-1260,820)
    xy=n('ShaderNodeVectorMath')
    xy.operation='MULTIPLY_ADD'
    xy.location=(-1050,820)
    x0,y0,x1,y1=FIELD_BOX
    xy.inputs[1].default_value=(1/(x1-x0),1/(y1-y0),0.)
    xy.inputs[2].default_value=(-x0/(x1-x0),-y0/(y1-y0),0.)
    l(world.outputs['Position'],xy.inputs[0])
    im=n('ShaderNodeTexImage')
    im.location=(-825,830)
    # Bind one image to every derived finish now. Bake it after the
    # clearance test so the taller grass follows the actual root plates.
    nx,ny=round((x1-x0)/METRES_PER_TEXEL),round((y1-y0)/METRES_PER_TEXEL)
    c.meadow=bpy.data.images.new('CAPE_East meadows',width=nx,height=ny,alpha=False)
    im.image=c.meadow
    im.extension='CLIP'
    l(xy.outputs[0],im.inputs[0])
    # Feather the outer 12–14 m back into the island material. In S2 the
    # southern limit just clips the distant corner beside the camera apron.
    centre=n('ShaderNodeVectorMath')
    centre.operation='SUBTRACT'
    centre.location=(-862,1240)
    centre.inputs[1].default_value=(.5,.5,0.)
    l(xy.outputs[0],centre.inputs[0])
    distance=n('ShaderNodeVectorMath')
    distance.operation='ABSOLUTE'
    distance.location=(-642,1240)
    l(centre.outputs[0],distance.inputs[0])
    uv=n('ShaderNodeSeparateXYZ')
    uv.location=(-426,1240)
    l(distance.outputs[0],uv.inputs[0])
    outer=n('ShaderNodeMath')
    outer.operation='MAXIMUM'
    outer.location=(-245,1240)
    l(uv.outputs['X'],outer.inputs[0])
    l(uv.outputs['Y'],outer.inputs[1])
    feather=n('ShaderNodeMapRange')
    feather.interpolation_type='SMOOTHSTEP'
    feather.location=(-56,1240)
    feather.inputs[1].default_value=.465
    feather.inputs[2].default_value=.499
    feather.inputs[3].default_value=1.
    feather.inputs[4].default_value=0.
    l(outer.outputs[0],feather.inputs[0])
    mix=n('ShaderNodeMixRGB')
    mix.location=(168,750)
    l(feather.outputs[0],mix.inputs[0])
    l(p.inputs['Base Color'].links[0].from_socket,mix.inputs[1])
    l(im.outputs['Color'],mix.inputs[2])
    l(mix.outputs[0],p.inputs['Base Color'])
    p.location=(678,351)
    tree.nodes['Material Output'].location=(998,353)
    c.turf=mat
    c.assign('Site.Cut grass',mat)

def strip(c,mat,at,start,end,d,w,z,seed=0,step=2.5,rag=.08,fade=0.):
    """A narrow deposit with two irregular margins. Faces point up.
    By the walk reserve 13.5 mm for mud, 15–25 mm for scattered silt,
    26–29 mm for a damp line and 33 mm for the heaviest overflow."""
    rng=random.Random(seed)
    n=max(2,math.ceil((end-start)/step))
    last=None
    for j in range(n+1):
        t=start+(end-start)*j/n
        r=min(1.,min(t-start,end-t)/fade+.012) if fade>0 else 1.
        lft=at(t,d-r*(w*.5+rng.uniform(-rag,rag)),z)
        rgt=at(t,d+r*(w*.5+rng.uniform(-rag,rag)),z)
        if last is not None:c.face(mat,last[0],lft,rgt,last[1])
        last=lft,rgt

def shoulders(c):
    """Two layers of aggregate feather into the grass next to each pavement."""
    rng=random.Random(SEED-6)
    for ix,(a,b,w,h) in enumerate(DRIVES):
        at,L=along(a,b)
        for sign in (-1,1):
            prior=None
            spread=rng.uniform(.75,1.6)
            n=math.ceil(L/2.35)
            for j in range(n+1):
                t=L*j/n
                spread=.73*spread+.27*rng.uniform(.55,1.9)
                width=spread+(.49 if sign>0 else .19)
                z=h if ix==0 else .118
                row=tuple(at(t,sign*(w*.5+u),v) for u,v in (
                    (-.06,z-.005), (.22+rng.uniform(-.09,.11),z-.027),
                    (width+rng.uniform(-.16,.16),z*.42),
                    (width+1.7+rng.uniform(-.37,.7),-.011)))
                if prior:
                    for i,m in enumerate((c.scuff,c.turf if ix==0 else c.crust,c.turf if ix==0 else c.crust)):
                        pts=[prior[i],row[i],row[i+1],prior[i+1]]
                        if sign<0:pts.reverse()
                        c.face(m,*pts)
                prior=row
    c.flush('Service shoulders')

def asphalt_wear(run,cross,flow,tufts,fine,litter,fleck,colour):
    """7.2 m engineering road. Dust gathers at the seam between paving
    passes. Hot tyres polish two different paths in each direction. This is
    stored in the *same* field map, to carry fines over the asphalt edge."""
    here=(abs(cross)<4.) & (run>0.) & (run<vec(A,B)[2])
    u,v=run[here],cross[here]
    slow,clot,mid,fuzz,bits=(z[here] for z in (flow,tufts,fine,litter,fleck))
    edge=np.abs(v)
    wander=.073*clot+.031*slow+.017*mid
    tyre=crop_colour(1.-abs(abs(edge-1.79+wander)-.87)*2.17)
    gloss=(.29+.53*crop_colour(.42+.26*clot+.26*mid+.09*fuzz))
    sand=crop_colour((edge-2.99+.15*clot+.094*mid+.10*fuzz)*1.42)
    seam=crop_colour(1.-abs(v+.045*mid+.021*fuzz)*5.9)
    value=91.+3.4*slow+4.1*clot+3.68*mid+3.83*fuzz+6.*bits
    value+=8.*np.sign(v)*(.21+.17*clot)
    value-=tyre*gloss*18.
    # Paving joint, darker than the tarmac where it was resealed. No
    # painted lines are visible on the interior service road in L11.
    value-=seam*(31.+8.*fuzz)
    value-=crop_colour(1.-abs(v+.08*mid)*2.1)*crop_colour(.42+.51*slow)*16.
    edge_crack=abs(edge-3.11+.11*mid+.14*clot+.062*fuzz)
    value-=crop_colour(1.-4.7*edge_crack)*crop_colour(.56-.65*clot+.2*fuzz)*28.
    # A few transverse scars and several failed attempts at sealing them.
    for t,direction,half in ((58.,.17,1),(96.2,-.04,0),(128.,-.21,-1),
                        (151.,.11,-1),(227.,-.33,0),(265.,.02,1)):
        gap=abs(u-t-direction*v+.12*mid+.06*fuzz)
        if half:gap+=np.maximum(0.,-half*v)
        value-=crop_colour((.25-gap)*3.9)*(36.+13.*clot)
    for t,sign,length,width in PATCHES:
        mv=v-sign*1.67
        border=np.maximum(abs(u-t-length*.5)-length*.5,abs(mv)-width*.5)
        value+=crop_colour(.55-3.*(border+.092*fuzz))*(19.+3.*mid)
        value-=crop_colour((.147-abs(border+.066*fuzz))*4.3)*18.
    # The three light rectangular patches overlie fragments of darker
    # old bitumen. Dust adheres to the parts of the join facing traffic.
    for t,sign,length,width in PATCHES:
        seam=abs(u-t+.37*v+.17*fuzz)
        depth=abs(v-1.67*sign)-width*.51
        value-=crop_colour(.73-seam*.53)*crop_colour(.19-depth*1.54)*(18.+9.*clot+7.*mid)
    # Fine tracked sand crosses the road at the service turns.
    for t,slope in ((111.,-.19),(254.,.21)):
        dist=u-t-slope*v-.20*mid-.08*fuzz
        value+=crop_colour((3.5-abs(dist))*.37)*crop_colour(.56+.33*clot+fuzz*.13)*19.
    for j,shift in enumerate((2.,-.8,-5.1)):
        lane=value+shift
        lane+=sand*((133.,123.,105.)[j]-lane)*.76
        blend=crop_colour((3.7-edge+.083*fuzz)*6.)
        plane=colour[:,:,j]
        plane[here]=(plane[here]+blend*(np.clip(lane,27.,172.)/255.-plane[here]))
    return colour

def spur_wear(run,cross,flow,tufts,fine,litter,fleck,colour):
    """The camera turnout is worked from the same asphalt as the long
    drive. Derive station in the local tangent plane of the curve and let
    both tyre pairs widen near the two sweep-ins. Work only on the bend."""
    here=(run>272.)&(run<394.)&(cross>-4.)&(cross<26.5)
    u,v=run[here],cross[here]
    slow,clot,mid,fuzz,bits=(z[here] for z in (flow,tufts,fine,litter,fleck))
    h=17.4
    theta=np.pi/118.
    t=u.copy()
    for _ in range(3):
        f=(t-274.)*theta
        centre=h*np.sin(f)**2
        grad=h*theta*np.sin(2.*f)
        t=(t+(u-t+grad*(v-centre))/(1.+grad*grad)).clip(274.,392.)
    away=(v-centre-grad*(u-t))/np.sqrt(1.+grad*grad)
    edge=abs(away)
    outer=crop_colour((centre-2.2)*.16)
    # Exposed crushed shell narrows on the uphill side. A few dark bare
    # turns retain the paired tyre marks long after the sun dries the grit.
    width=4.95+.46*clot+.17*mid+.17*fuzz+.45*np.sign(away)
    quarry=crop_colour((width-edge)*1.03)*crop_colour((abs(v)-3.33)*1.5)
    boundary=3.09-edge+.098*clot+.058*mid+.07*fuzz
    lane=crop_colour((boundary+.16)*5.)
    seam=crop_colour(1.-abs(away+.065*mid)*3.04)
    tyre=crop_colour(1.-abs(abs(edge-1.5+.15*clot)-.81)*1.85)
    value=85.+5.*slow+4.1*clot+4.51*mid+4.8*fuzz+5.*bits
    value-=tyre*(11.+4.*clot)+16.*seam
    value-=crop_colour(1.-abs(boundary-.27)*3.4)*crop_colour(.56+mid*.53)*23.
    for r,a in ((305.,.31),(332.,.09),(336.,.08),(368.,-.27)):
        value-=crop_colour(1.-abs(t-r-a*away+.13*fuzz)*3.1)*(37.+6.*mid)
    # One panel resurfaced across the apex, clipped back by the wheels.
    value+=crop_colour((5.94-abs(t-354.+.18*mid))*1.87)*crop_colour(away+.69)*14.
    value+=crop_colour(.55+clot*.45+mid*.33)*crop_colour(.53-boundary)*26.
    for j,(k,sand) in enumerate(((2.1,122.),(-1.,107.),(-5.1,78.))):
        plane=colour[:,:,j]
        c=plane[here]*255.
        c+=quarry*(sand+clot*6.+mid*7.+fuzz*13.+bits*9.-c)*.88
        c+=lane*crop_colour(outer+.33)*(value+k-c)
        plane[here]=np.clip(c,20.,179.)/255.


def crown_pavement(c):
    """Shallow drainage crown over the straight service strip."""
    m=c.turf.copy()
    m.name='CAPE_Wheel polish and crack fill'
    c.asphalt=m
    t=m.node_tree
    bs=t.nodes['Principled BSDF']
    bs.inputs['Specular IOR Level'].default_value=.142
    bump=next(o for o in t.nodes if o.type=='BUMP')
    bump.inputs['Distance'].default_value=.009
    rough=next(o for o in t.nodes if o.type=='MAP_RANGE')
    rough.inputs[3].default_value=.66
    rough.inputs[4].default_value=.88
    at,length=along(A,B)
    last=None
    rng=random.Random(SEED+309)
    for i in range(PAVEMENT_BAYS+1):
        u=length*i/PAVEMENT_BAYS
        # taper to the base T-junction, keeping the camera stand clear
        h=min(1.,i/3,(PAVEMENT_BAYS-i)/4.)
        row=[]
        for v in (-3.57,-2.9,-1.45,0,1.45,2.9,3.57):
            lift=.002+(.039-.010*abs(v)+rng.uniform(-.003,.002))*h
            row.append(at(u,v,.145+lift))
        if last:
            for j in range(len(row)-1):c.face(m,last[j],row[j],row[j+1],last[j+1])
        last=row
    c.flush('Crowned asphalt')

def underpass(c,k,f,p):
    """Grated pipe beneath the footway. Cover and outfall both in the same
    chainage as the inlet. The off-axis crossing has a flared gravel throat."""
    y=DRAINS[k][0][1]
    offset=.83 if k==2 else 0.
    # A buried tail broadening from the rear of the wing wall to the walk.
    for j in (-1,1):
        v=f(p-.15,j*1.55,.27)
        u=(115.22,y+offset+j*1.95,G+.087)
        c.bar(c.cast,u,v,.148,.22)
    last=None
    for j in range(5):
        t=j/4.
        row=[]
        for d,h in ((-1.97,-.045),(-1.42,.01),(-.8,.035),(.61,.04),(1.42,0.),(1.97,-.06)):
            a,b,z=f(p,d,.363)
            x=a+t*(115.19-a)
            v=b+t*(y+offset+d-b)
            z=z+t*(G+.066-z)+h-.077*abs(d)**2*(1.-t)
            row.append((x,v,z))
        if last:
            for i in range(5):
                m=c.crust if i in (1,2,3) else c.turf
                c.face(m,last[i],last[i+1],row[i+1],row[i])
        last=row
    # A removable pair of covers tucked into the pavers, on cast frames.
    x=114.
    y+=offset
    c.box(c.zinc,(x,y,G+.12),(1.48,1.86,.045))
    for j in (-1,1):
        c.box(c.iron,(x,y+.447*j,G+.147),(1.37,.836,.025))
        c.box(c.tar,(x-.46,y+.447*j,G+.161),(.097,.17,.009))
    x=112.58
    c.box(c.cast,(x,y,G+.112),(.39,2.56,.257))
    c.box(c.inside,(x-.19,y,G+.074),(.064,1.43,.155))
    for j in (-1,1):
        c.bar(c.cast,(x-.11,y+j*.87,G+.12),(x-1.44,y+j*1.16,G+.031),.163,.24)
    at,length=along((111.,y-4.6),(111.,y+3.1))
    strip(c,c.wash,at,0.,length,.19,1.13,.033,SEED+k,step=.31,rag=.234,fade=2.55)

def near_drain(c):
    """At the near edge of S2 the light service slabs sit against silt.
    Reuse the field map for the alluvial bed. The unbroken parts of the
    drain have iron-coloured, moist seams beside the dry, ragged edges."""
    m=c.turf.copy()
    m.name='CAPE_Oxidised mud'
    t=m.node_tree
    n,l=t.nodes.new,t.links.new
    bs=t.nodes['Principled BSDF']
    erode=n('ShaderNodeMixRGB')
    erode.location=(420,680)
    erode.blend_type='MULTIPLY'
    erode.inputs[0].default_value=.88
    erode.inputs[2].default_value=(.66,.49,.39,1.)
    l(bs.inputs['Base Color'].links[0].from_socket,erode.inputs[1])
    l(erode.outputs[0],bs.inputs['Base Color'])
    bs.inputs['Specular IOR Level'].default_value=.081
    bump=next(o for o in t.nodes if o.type=='BUMP')
    bump.inputs['Distance'].default_value=.026
    bed,L=along((111.,-155.),(111.,-10.))
    rng=random.Random(SEED+1095)
    last=None
    for i in range(156):
        t=L*i/155
        left=1.67+rng.uniform(-.08,.079)
        right=1.68+rng.uniform(-.09,.069)
        z=.0135 if i not in (0,155) else -.001
        row=(bed(t,-left,z),bed(t,right,z))
        if last:c.face(m,last[0],row[0],row[1],last[1])
        last=row
    # Finely broken line of damp soil. The actual open water belongs to LAGOON.
    damp=c.pigment('Rain runnel','5C564C','352F27',1.3,2.66,.017,.68,.104)
    turn=0.
    for i in range(19):
        t=59.+i*4.35
        turn=.55*turn+rng.uniform(-.48,.55)
        if rng.random()<.21:continue
        strip(c,damp,bed,t,t+rng.uniform(1.81,6.),turn,rng.uniform(.29,.67),.026+i*.000149,
              SEED+300+i,.25,.137,1.07)
    c.flush('Long drainage channel')

def walk_edges(c,at,length):
    """Silt lapping at subsiding slabs. Soft salt stains below a few joints
    and creeping grass where spoil dries on the lip of the long drain."""
    rng=random.Random(SEED+161)
    U=rng.uniform
    d=length/WALK_SLABS
    for i in range(WALK_SLABS):
        t=(i+.31)*d
        if rng.random()<.64:
            strip(c,c.wash,at,t-1.22,t+U(.51,2.72),U(1.44,1.55),
                  U(.16,.51),.0251,SEED+i,step=.24,rag=.07,fade=.56)
        if rng.random()<.39:
            strip(c,c.track,at,t-.74,t+U(.33,2.06),U(-1.23,-1.18),
                  U(.09,.16),.107,SEED+i,step=.19,rag=.02,fade=.47)
        if i not in (18,20,22,24,31,34,36):continue
        side=rng.choice((-1,1))
        c.bar(c.iron,at(t,1.39*side,.097),at(t+.43,1.39*side,.097),.134,.06)
        c.bar(c.iron,at(t+.08,1.39*side,.007),at(t+.08,1.39*side,.113),.105)
    for j in range(64):
        t=U(63.,length-1.)
        v=U(1.6,4.59)
        width=U(.088,.24)
        m=rng.choice((c.wash,c.earth,c.wrack))
        strip(c,m,at,t,t+U(.46,3.21),v,width,.0152+.00014*j,SEED+j,.23,width*.28,.47)


def cable_walk(c):
    # The narrow light strip at the foot of S2 is a separate maintenance
    # route beside the longitudinal drain, with sand in the joints.
    at,length=along((114.,-159.),(114.,-3.))
    rng=random.Random(SEED+531)
    n=WALK_SLABS
    for j in range(n):
        p=j*length/n
        q=p+length/n
        m=rng.choice((c.crust,c.crust,c.track,c.crust,c.crust))
        if j in (5,25,26,36):m=c.cast
        gap=.026
        c.bar(m,at(p+gap,0,.083),at(q-gap,0,.083),2.67,.042)
        c.bar(c.scuff,at(p,0,.075),at(p+.054,0,.075),2.69,.022)
    walk_edges(c,at,length)
    # Short winged inlet under the walk where the side ditch joins it.
    for i,(k,side) in enumerate(((1,-1),(1,1),(2,-1),(2,1))):
        a,b,w=DRAINS[k]
        f,l=along(a,b)
        p=1.45 if side<0 else l-1.1
        c.bar(c.cast,f(p,-1.82,.28),f(p,1.82,.28),.42,.62)
        if side==-1:underpass(c,k,f,p)
        c.bar(c.inside,f(p-side*.22,-.66,.16),f(p-side*.22,.66,.16),.045,.33)
        for d in (-1,1):
            c.bar(c.cast,f(p,d*.85,.22),f(p-side*2.16,d*1.67,.084),.22,.46)
        for j in range(7):
            c.bar(c.iron,f(p-side*.25,-.6+j*.2,.0),f(p-side*.25,-.6+j*.2,.39),.03)
    c.flush('Easement and gratings')

def relay(c,at,t,d,hand,small):
    # Matching paint on equipment is intentional, but replacement fronts
    # weather at different rates. No paths obstructed and no powered lamps.
    length=1.07 if small else 1.86
    x=length*.5
    c.bar(c.cast,at(t-x-.32,d,.117),at(t+x+.32,d,.117),1.41,.284)
    c.bar(c.zinc,at(t-x+.04,d,.48),at(t+x-.04,d,.48),.68,.46)
    h=1.36 if small else 1.79
    c.bar(c.iron,at(t-x,d,h/2+.29),at(t+x,d,h/2+.29),.79,h-.58)
    c.bar(c.galv,at(t-x-.04,d,h+.043),at(t+x+.04,d,h+.043),.94,.107)
    for i in (-1,1):
        u=t+i*x*.5
        m=c.door if i==-1 else c.zinc
        c.bar(m,at(u-x*.466,d+hand*.414,h*.5+.32),at(u+x*.466,d+hand*.414,h*.5+.32),.063,h-.76)
    for sgn in (-1,1):
        u=t+sgn*(x+.63)
        c.bar(c.iron,at(u,d-.43,-.04),at(u,d-.43,1.05),.16,n=7)
        c.bar(c.safety,at(u,d-.43,.85),at(u,d-.43,1.11),.172,n=7)

def service_turns(c):
    at,L=along(A,B)
    # L11 has a pale little equipment plinth at a turning. Reproduce the
    # cropped shoulder and backing posts at the branch, no broad hardstand.
    for j,(t,d) in enumerate(((105.,1.),(262.,-1.))):
        relay(c,at,t,7.25*d,-d,j==1)
        c.bar(c.shell,at(t-2.,5.21*d,.06),at(t+6.2,5.21*d,.06),2.97,.074)
        if not j:
            c.bar(c.iron,at(t+2.12,6.4*d,-.01),at(t+2.12,6.4*d,1.36),.094)
            c.bar(c.zinc,at(t+2.12,6.4*d,1.27),at(t+2.12,6.4*d,1.65),.42,.09)
    for k,t,offset in ((1,65,1.1),(2,163,-.95)):
        a,b,w=DRAINS[k]
        f,L=along(a,b)
        # Headwall only on the upstream side of the replacement.
        for j in (-1,1):
            c.bar(c.zinc,f(t+offset*1.44,1.86*j,.07),f(t+offset*1.44,1.86*j,.94),.112,n=6)
            c.bar(c.lime,f(t+offset*1.44,1.86*j,.81),f(t+offset*1.44,1.86*j,1.01),.137,n=6)
        c.bar(c.zinc,f(t+offset*1.44,-1.86,.89),f(t+offset*1.44,1.86,.89),.08,n=6)
    c.flush('Roadside junctions')


def fill_material(c):
    """Soil pushed up above a pipe. Use the same tyre paths and field
    heights as the banks, with shell fines showing through from below."""
    m=c.turf.copy()
    m.name='CAPE_Pipe trench backfill'
    t=m.node_tree
    p=t.nodes['Principled BSDF']
    mask=t.nodes.new('ShaderNodeMixRGB')
    mask.location=(396,788)
    mask.inputs[0].default_value=.4
    mask.inputs[2].default_value=s._rgba('786849')
    t.links.new(p.inputs['Base Color'].links[0].from_socket,mask.inputs[1])
    t.links.new(mask.outputs[0],p.inputs['Base Color'])
    next(o for o in t.nodes if o.type=='BUMP').inputs['Distance'].default_value=.027
    return m

def outfalls(c):
    """The approach ramps meet the shoulders. A pair of concrete wings
    guides the drain through an open culvert underneath the compacted bed."""
    rng=random.Random(SEED-11)
    fill=fill_material(c)
    damp=c.pigment('Wet wing walls','8D846F','62594C',1.6,4.,.009,.77,.16)
    cap=c.pigment('Rain pitted headwalls','8E8774','5F5C51',.68,2.4,.012,.89,.11)
    for i,(k,t,d) in enumerate(CULVERTS):
        a,b,width=DRAINS[k]
        at,L=along(a,b)
        half=(1.94,1.75,1.69,2.17)[i]
        top=(.46,.39,.37,.43)[i]
        # Clear bore below a slab top, with two poured side walls. Sharp
        # cut-off at one end, soil piled against the other.
        wall=(.62,.49,.61,.69)[i]
        for sign in (-1,1):
            v=t+sign*half
            c.bar(cap,at(v,-1.66,top+.033),at(v,1.66,top+.033),.36,.224)
            for j in (-1,1):
                c.bar(cap,at(v,wall*j,.15),at(v,1.65*j,.15),.352,.394)
                end=1.53 if k==1 else 1.31
                c.bar(cap,at(v,j*(wall+.09),.18),at(v+sign*end,j*1.48,.073),.208,.416)
                c.bar(damp,at(v,j*(wall+.09),.06),at(v+sign*end,j*1.48,.044),.226,.193)
            if i in (1,2) and sign==d:
                for n in range(-2,3):
                    c.bar(c.iron,at(v+sign*.13,.21*n,-.01),at(v+sign*.13,.21*n,top-.035),.047)
        for j in (-1,1):
            c.bar(c.iron,at(t-half,j*(wall+.14),.125),at(t+half,j*(wall+.14),.125),.30,.418)
        c.bar(cap,at(t,-1.64,top-.047),at(t,1.64,top-.047),2*half-.27,.107)
        # Broken chip-seal fill tapers into the old twin track, unevenly
        # along the two margins. The shadow underneath belongs to the bore.
        last=None
        lip=random.Random(SEED+41*i)
        for n in range(31):
            v=(n-15)*.48
            outer=max(0.,abs(v)-1.60)
            slope=max(-.03,(1.-outer*.222))
            h=top*slope if slope>0. else -.022
            edge=half-.18+.13*slope
            across=(-edge-.5-rng.uniform(0,.7),-edge,-1.17,-.71,.71,1.17,edge,edge+.52+rng.random()*.65)
            row=[]
            for j,u in enumerate(across):
                if j in (2,3,4,5):u+=lip.uniform(-.098,.093)
                z=h+.028
                if j in (0,7):z=-.018 if outer>.12 else -.035
                if j in (2,5):z+=.008*rng.random()
                if n in (0,30):z=-.02
                row.append(at(t+u,v,z))
            if last:
                for j,m in enumerate((c.turf,fill,c.track,fill,c.track,fill,c.turf)):
                    if abs(v)<1.63 and j in (0,6):continue
                    if outer>2.68 and j in (1,3,5):m=c.turf
                    # Aggregate bounds the raised road, scoured edges dissolve
                    # into the original survey. Full-width fill under wheels.
                    if j in (2,4):
                        if outer>3.66:m=fill
                        elif outer<.41:m=c.crust
                    c.face(m,last[j],last[j+1],row[j+1],row[j])
            last=row
        # Mineral tongue grows darker towards the end where the soil stays wet.
        u=t+(half+.11)*d
        length=(6.5,7.8,5.6,9.2)[i]
        strip(c,c.wash,at,min(u,u+d*length),max(u,u+d*length),
              .08,1.02,.017,SEED+i,step=.34,rag=.28,fade=2.1)
        for _ in range(33):
            station=u+rng.uniform(.68,length)*d
            off=rng.gauss(.12,.48)
            v=rng.uniform(.054,.29)
            strip(c,rng.choice((c.wrack,c.earth,c.wash)),at,station-v,station+v,off,
                  v,.021+rng.random()*.006,rng.randrange(2000),step=.3,rag=v*.23,fade=.15)
    c.flush('Box culverts')

def drainage(c):
    rng=random.Random(SEED+2)
    for i,(a,b,width) in enumerate(DRAINS):
        at,L=along(a,b)
        if i:
            strip(c,c.turf,at,0,L,0,width*1.7,-.001,SEED+i,step=1.3,rag=.24,fade=4.)
        for sign in (-1,1):
            prev=None
            for t in np.linspace(0,L,math.ceil(L/1.12)):
                off=sign*(width*.5+rng.uniform(-.14,.16))
                dz=rng.uniform(.064,.182)*min(1.,min(t,L-t)/4.)
                row=(at(t,off-.44*sign,-.012),
                     at(t,off+.27*sign,dz),
                     at(t,off+sign*rng.uniform(1.21,2.05),-.014))
                if i==0 and sign<0:
                    # The pre-cast walk occupies the east bank of this reach.
                    # Keep the shoulder below the paving, no turf over the covers.
                    toe=min(1.58,abs(off)-.036)
                    row=(at(t,-toe+.26,-.012), at(t,-toe,dz*.339), at(t,-1.82,-.012))
                if prev:
                    for j,m in enumerate((c.turf,c.turf)):
                        pts=[prev[j],row[j],row[j+1],prev[j+1]]
                        c.face(m,*(pts if sign>0 else pts[::-1]))
                prev=row
    c.flush('Turfed swales')

class Terrain:
    """Contact *on* the built grid. Its pitch changes offshore. Read actual
    triangulation so there's no discrepancy on the steep sides of a mudflat."""
    def __init__(self):
        from mathutils.bvhtree import BVHTree
        self.ob=base.root('BASE_C.Merritt')
        mesh=self.ob.data
        xyz=np.empty(len(mesh.vertices)*3,dtype='f')
        mesh.vertices.foreach_get('co',xyz)
        xyz=xyz.reshape(-1,3)
        ids=np.empty(len(mesh.loop_triangles)*3,dtype='i')
        mesh.loop_triangles.foreach_get('vertices',ids)
        ids=ids.reshape(-1,3)
        xy=xyz[ids[:,0],:2]
        mask=(xy[:,0]>-750.)&(xy[:,0]<2080.)&(xy[:,1]>-2210.)&(xy[:,1]<1100.)
        faces=ids[mask]
        keys,local=np.unique(faces.ravel(),return_inverse=True)
        self.tree=BVHTree.FromPolygons(xyz[keys].tolist(),local.reshape(-1,3).tolist(),all_triangles=True)
    def sample(self,x,y):
        hit=self.tree.ray_cast((x,y,0.),(0,0,-1.))[0]
        return hit.z if hit is not None else S-3.
    def dress_marsh(self,c):
        """Stay clear of the SHORE handoff. Re-assign faces on the eastern
        barrier and its inner mud banks, leave the rest of the grid alone."""
        me=self.ob.data
        if me.users>1:
            me=self.ob.data=me.copy()
            me.name='CAPE_Merritt field'
        xyz=np.empty(3*len(me.polygons),dtype='f')
        ids=np.empty(len(me.polygons),dtype='i')
        me.polygons.foreach_get('center',xyz)
        me.polygons.foreach_get('material_index',ids)
        x,y,z=xyz.reshape(-1,3).T
        active=(x>690.)&(y>-1960.)&(y<490.)&(x<2050.)
        d=1080.-.276*y-x
        for m,zone in ((c.tidal,d>=149.),(c.grey_dune,(d<149.)&(d>=40.)),(c.foreshore,d<40.)):
            ids[active&zone]=len(me.materials)
            me.materials.append(m)
        me.polygons.foreach_set('material_index',ids)
        me.update()

def strand_materials(c):
    p=c.pigment
    c.foreshore=p('Pale shell beach','C2B298','867761',.039,.39,.13,.95,.081)
    c.grey_dune=p('Dune backs','918557','38442A',.048,.23,.29,.96,.069)
    c.tidal=p('Mud and saltmarsh','715844','23392F',.036,.24,.27,.96,.048)
    c.salt=p('Glasswort','64713E','293F31',.081,.44,.26,.94,.058)
    c.mangrove=p('Lagoon islands','354C38','1B2B21',.071,.54,.49,.96,.047)
    c.wrack=p('Last tide','625436','33392D',.117,.68,.15,.89,.14)
    t=c.tidal.node_tree
    n,l=t.nodes.new,t.links.new
    p=t.nodes['Principled BSDF']
    pos=n('ShaderNodeNewGeometry')
    pos.location=(-1130,870)
    separate=n('ShaderNodeSeparateXYZ')
    separate.location=(-900,870)
    l(pos.outputs['Position'],separate.inputs[0])
    window=n('ShaderNodeMapRange')
    window.location=(-690,870)
    window.inputs[1].default_value=S+.03
    window.inputs[2].default_value=S+.49
    l(separate.outputs['Z'],window.inputs[0])
    mix=n('ShaderNodeMixRGB')
    mix.location=(-353,770)
    l(window.outputs[0],mix.inputs[0])
    mix.inputs[1].default_value=s._rgba('5D5A44')
    l(p.inputs['Base Color'].links[0].from_socket,mix.inputs[2])
    l(mix.outputs[0],p.inputs['Base Color'])

def crown(c,rng,m,x,y,z,rx,ry,h,n=7):
    ring=[]
    turn=rng.uniform(0.,tau)
    for i in range(n):
        t=tau*i/n+turn
        a,b=rx*cos(t)*rng.uniform(.8,1.21),ry*sin(t)*rng.uniform(.78,1.24)
        ring.append(((x+a,y+b,z-.28-h*.31),(x+.68*a,y+.68*b,z+h*rng.uniform(.24,.96))))
    cap=(x+rx*rng.uniform(-.3,.3),y+ry*rng.uniform(-.2,.31),z+h)
    for i,(u,v) in enumerate(ring):
        a,b=ring[i-1]
        c.face(m,a,u,v,b)
        c.face(m,cap,b,v)

def inlet(y):
    return max(0.,max(1.-abs(y-pos)/w for pos,w in WASHOUTS))

def high_ground(y):
    return max(m*max(0.,(1.-((y-pos)/half)**2))**1.35 for pos,half,m,density in COPSES)

def maritime_copse(c,land):
    """Taller sea grapes survive on the landward side of the dune crest,
    interrupted by bare blowouts. Soft, darker outlines above the pale sand."""
    rng=random.Random(DUNE_SEED+64)
    U=rng.uniform
    for y0,w,dh,density in COPSES:
        for j in range(round(w*density*1.68)):
            y=y0+U(-w,w)
            away=U(52.,83.)+U(-7.,7.)
            x=1080.-.276*y-away
            h=land.sample(x,y)
            if h<S+.93:continue
            height=(high_ground(y)+1.3)*max(.29,1.-abs(away-57.)/33.)
            crown(c,rng,rng.choice((c.salt,c.mangrove,c.woody,c.woody,c.sedge)),x,y,h,
                  U(4.,11.),U(4.,9.),U(.8,2.56)+height,6)
    c.flush('High sea grape stands')

def dune_crest(c,land,rng):
    # Long wind-cut swell. A pair of exposed sections makes a narrow
    # mineral seam where the old beach road passes behind the berm.
    for j in (0,1):
        prev=None
        phase=0.
        for y in np.arange(-1660.,327.,5.):
            phase=phase*.82+rng.uniform(-2.5,2.5)
            dx=1080.-.276*y
            x=dx-57.-j*67.+phase
            z=land.sample(x,y)
            if z<S+.88:
                prev=None
                continue
            bite=inlet(y-11.*j)
            r=rng.uniform(.91,1.13)
            h=(1.-bite*1.32)*(1.38-j*.36+high_ground(y)*(1.-.72*j))*r
            pts=[]
            for off,v in ((-22.,-.5),(-14.,.26),(-4.,.89),(4.,1.),(10.,.48),(20.,-.5)):
                u=x+off*r
                f=land.sample(u,y)
                pts.append((u,y,f+min(-.25,h*v) if v<0 else f+h*v+rng.uniform(-.25,.19)))
            if prev:
                for k,m in enumerate((c.grey_dune,c.grey_dune,c.grey_dune,c.foreshore,c.foreshore)):
                    if j:m=c.tidal if k<2 else c.grey_dune
                    c.face(m,prev[k],prev[k+1],pts[k+1],pts[k])
            prev=pts
    c.flush('Blown shell crests')

def barrier(c,land):
    strand_materials(c)
    rng=random.Random(DUNE_SEED)
    U=rng.uniform
    dune_crest(c,land,rng)
    maritime_copse(c,land)
    for j in range(RIDGES):
        shift=0.
        for y in np.arange(-1650,320,5.1):
            notch=inlet(y-11.*j)
            shift=.9*shift+U(-2.8,2.8)
            x=1080.-.276*y-(56.+j*31.)+shift+U(-7.,7.)+notch*j*3.5
            z=land.sample(x,y)
            if z<S+.23 or rng.random()<.22+.85*notch:continue
            m=rng.choice((c.mangrove,c.salt,c.salt,c.bent,c.grey_dune))
            crown(c,rng,m,x,y,z,U(6.,14.),U(5.,12.),U(.58,2.13)*(1.-.57*notch))
    c.flush('Sea grapes above high water')
    # The low silty triangles visible after the arm clears. Cluster salt
    # grasses by actual contour and leave gaps of open, damp sand.
    for i in range(SILT_PATCHES):
        y=U(-1100.,-405.)
        x=1080.-.276*y-U(170.,493.)
        z=land.sample(x,y)
        if z<S+.08:continue
        for j in range(rng.randint(2,6)):
            a,b=x+U(-15.,15.),y+U(-18.,18.)
            h=land.sample(a,b)
            if h<S+.06:continue
            r=U(3.,10.)
            m=c.wrack if h<S+.23 else (c.salt if h<S+.56 else rng.choice((c.salt,c.mangrove)))
            crown(c,rng,m,a,b,h,r,r*U(.92,1.98),min((h-S)*1.45,U(.66,1.47)),6)
    c.flush('Tidal islets')
    # Include a narrow belt of salt grass along the lip of the actual flats.
    for i in range(FRINGE_PATCHES):
        y=U(-794.,-406.)
        x=1080.-.276*y-U(239.,269.) if i%2 else U(844.,1107.)
        if i%2==0:y=U(-816.,-800.)
        h=land.sample(x,y)
        if h<S+.06:continue
        r=U(1.6,6.)
        crown(c,rng,rng.choice((c.mangrove,c.salt,c.wrack)),x,y,h,r,1.21*r,U(.32,1.25),5)
    c.flush('High marsh fringe')

# Chainage in the two visible open field drains. Expose only the reaches
# below the arm, from the new crossing to the outer camera spur.
REACHES=((1,54.,252.),(2,28.,319.))
# Remnants of thick growth in bends of the scoured bank. Centre, half
# length, side, width, old stems still standing at the foot of the bank.
REEDS=(((71,2.9,1,.78,.51),(87,8,-1,.8,.74),(93,4.5,1,1.3,.34),
        (123,16,1,.94,.48),(161,21,-1,1.33,.67),(183,7,-1,.68,.39),
        (192,6,1,1.,.66),(221,8,-1,1.1,.55)),
       ((37,5.2,-1,1.16,.56),(53,4.2,1,.72,.56),(59,10,-1,1.,.76),
        (82,13,1,.78,.41),(96,21,-1,1.6,.46),(138,15,1,.94,.56),
        (179,9,-1,.86,.56),(194,21,-1,1.38,.61),(221,8,1,.7,.41),
        (248,11,1,1.6,.74),(288,16,-1,1.26,.64)))

def low_banks(c):
    """Wet organic soil inside the surveyed swales. Grass tuft roots
    sit just above the moist shelf. Build up the two shoulders, preserving
    channel grade between the culvert floors and their shell aprons."""
    soil=c.pigment('Caked peat','413F2D','242622',.49,1.52,.042,.951,.044)
    damp=c.pigment('Damp peat','423B2D','202423',.59,2.1,.069,.798,.088)
    silt=c.pigment('Bare spillways','69624B','373E2E',.49,2.,.028,.9,.076)
    rng=random.Random(SEED+355)
    U=rng.uniform
    for ix,t0,t1 in REACHES:
        a,b,w=DRAINS[ix]
        at,L=along(a,b)
        prev=None
        offset=0.
        previous_exposure=0.
        n=math.ceil((t1-t0)/.63)
        for j in range(n+1):
            t=t0+(t1-t0)*j/n
            dist=min(abs(t-s) for k,s,d in CULVERTS if k==ix)
            away=min(1.,max(0.,(dist-3.4)/7.))
            offset=.85*offset+U(-.114,.132)
            u=offset*away
            # Notice the strip of pale washed gravel where a culvert
            # accelerates the flow, and worn hollows a few metres on.
            width=.079+.265*noise_level(t*.17,ix+139)+U(-.055,.096)
            h=.017+.097*noise_level(t*.209,ix+212)+U(-.015,.013)
            row=(at(t,u-width-U(.54,.81),-.013),at(t,u-width-U(.16,.34),h*away),
                 at(t,u-width,.002),at(t,u+width,.002),
                 at(t,u+width+U(.21,.32),(.076+U(-.03,.041))*away),
                 at(t,u+width+U(.54,.92),-.013))
            # Scouring is local, most of the reach is still turf. Fade
            # out under the root layer between the deposits.
            wash=max((5.6-dist)*.43,(noise_level(t*.106,ix+1641)-.56)*5.)
            exposure=min(1.,max(0.,wash))
            row=tuple((x,y,(z-G+.018)*exposure+G-.018) for x,y,z in row)
            if prev and dist>2.4 and (exposure>0 or previous_exposure>0):
                bank=c.turf if dist>4.1 else silt
                bed=damp if noise_level(t*.34,ix+411)>.73 and dist>4.8 else soil
                for i,m in enumerate((bank,silt,bed,silt,bank)):
                    c.face(m,prev[i],row[i],row[i+1],prev[i+1])
            prev=row
            previous_exposure=exposure
    c.flush('Scoured ditch bottoms')

    for i,(ix,t,down) in enumerate(CULVERTS):
        at,L=along(*DRAINS[ix][:2])
        h=(.46,.39,.37,.43)[i]
        half=(1.94,1.75,1.69,2.17)[i]
        # Crumbled stone toes, heaviest below the two replacement slabs.
        for sign in (-1,1):
            for hand in (-1,1):
                for j in range(11 if sign==down else 5):
                    v=U(.34,2.66)
                    d=hand*(.9+.33*v+U(-.35,.41))
                    x,y,z=at(t+sign*(half+v),d,.024)
                    r=U(.106,.365)
                    crown(c,rng,rng.choice((silt,c.crust,c.wash,c.scuff)),
                          x,y,z,r,r*U(.63,1.22),r*U(.22,.73),5)
        # The newer crossing got a galvanised wheel stop opposite the
        # upstream rail. Low concrete guide blocks on the older ones.
        if i==0:
            u=t-half+.04
            for d in (-1.45,.98):
                c.bar(c.zinc,at(u,d,h+.113),at(u,d,h+.72),.137,.157)
                c.bar(c.iron,at(u,d-.23,h+.155),at(u,d+.23,h+.155),.23,.05)
            c.bar(c.galv,at(u,-1.63,h+.63),at(u,1.18,h+.63),.071,.174)
            c.bar(c.zinc,at(u-.044,-1.63,h+.61),at(u-.044,1.18,h+.61),.041,.053)
        else:
            u=t-down*half
            for d in (-1.28,1.28):
                c.bar(c.crust,at(u,d-.24,h+.198),at(u,d+.24,h+.198),.29,.15)
    c.flush('Culvert footings')

def service_pit(c):
    """Small cable pull station beside the rough track. Keep the rutted
    strip through the culvert open. The plinth, conduit and handholes
    are inferred from the roadside maintenance bays in L01 and L11."""
    at,L=along(*DRAINS[1][:2])
    t,d=70.43,-6.14
    bed=c.pigment('Trampled shell grit','897756','635A46',.7,2.6,.018,.93,.09)
    # A short apron has worn into the bank from the wheel ruts on its
    # west side. Uneven outer edge. Flush with the service field grade.
    for i in range(2):
        strip(c,bed,at,66.17,75.83,d+.74*i,3.46-.35*i,.014+.003*i,
              SEED+23+i,step=.45,rag=.31,fade=1.84)
    c.bar(c.cast,at(t,d-1.47,.079),at(t,d+1.33,.079),1.54,.195)
    c.bar(c.tar,at(t,d-1.13,.19),at(t,d+1.06,.19),.93,.057)
    for k,(offset,length,height) in enumerate(((-.57,.83,1.16),(.41,.99,1.64))):
        y=d+offset
        # Cabinets facing the track, top rolled back to shed rain.
        c.bar(c.zinc,at(t,y-length*.5,.29),at(t,y+length*.5,.29),.69,.17)
        c.bar(c.iron,at(t,y-length*.5,.37+height*.5),at(t,y+length*.5,.37+height*.5),.73,height)
        top=.37+height
        c.bar(c.door if k else c.zinc,at(t-.374,y-length*.45,.38+height*.5),
              at(t-.374,y+length*.45,.38+height*.5),.053,height-.12)
        c.bar(c.iron,at(t-.417,y+.25,.25+height*.5),at(t-.417,y+.25,.49+height*.5),.054)
        c.bar(c.zinc if k else c.iron,at(t-.48,y,top+.04),at(t+.46,y,top+.006),length+.085,.105)
        for j in range(3):
            c.bar(c.zinc,at(t-.43,y-.28,top-.208-j*.119),
                  at(t-.43,y+.24,top-.208-j*.119),.072,.066)
    # Dull protective hoops and cap sleeves, no lamps or signage.
    for y in (d-1.55,d+1.42):
        for u in (t-1.34,t-.49):
            c.bar(c.zinc,at(u,y,-.03),at(u,y,.826),.119,n=8)
            c.bar(c.safety,at(u,y,.591),at(u,y,.763),.124,n=8)
        c.bar(c.zinc,at(t-1.4,y,.815),at(t-.43,y,.815),.12,n=8)
    # Two buried lines rise onto saddles where the verge drops. Their
    # joint darkens against concrete, with a lid at the far end.
    for v,metal in ((d-.23,c.iron),(d+.21,c.zinc)):
        c.bar(metal,at(t+.31,v,.434),at(t+4.68,v,.434),.164,n=8)
        c.bar(metal,at(t+4.63,v,.434),at(t+4.67,v,-.032),.164,n=8)
        for u in (t+.56,t+2.55,t+4.26):
            c.bar(c.zinc,at(u-.09,v,.434),at(u+.09,v,.434),.211,n=8)
    for u in (t+1.04,t+3.98):
        c.bar(c.crust,at(u,d-.47,.131),at(u,d+.49,.131),.43,.285)
        c.bar(c.iron,at(u,d-.51,.301),at(u,d+.54,.301),.27,.104)
    for u,v,m in ((t+5.29,d,c.zinc),(t+1.28,d+1.56,c.scuff)):
        c.bar(c.cast,at(u-.52,v,.037),at(u+.5,v,.037),1.17,.098)
        c.bar(m,at(u-.39,v,.094),at(u+.39,v,.094),.91,.05)
    # Pea gravel thins around the outside of the two inspection covers.
    rng=random.Random(SEED+224)
    for j in range(35):
        u=t+rng.uniform(-3.1,5.04)
        v=d+(1.7 if rng.random()<.47 else -1.26)+rng.gauss(0.,.46)
        r=rng.uniform(.12,.44)
        strip(c,rng.choice((c.track,bed,c.earth)),at,u-r,u+r,v,r,.023+j*.00021,
              SEED+226+j,step=.27,rag=.041,fade=.28)
    c.flush('Cable pull station')

def colonise(wet):
    """Loose tongues in the shelter of a bank, ranging from a low
    rough mat near the mower line to a few tussocks in the ditch."""
    rng=random.Random(SEED+3355)
    U=rng.uniform
    for i,rows in enumerate(REEDS,1):
        at,L=along(*DRAINS[i][:2])
        for t0,h,side,breadth,head in rows:
            # Uneven gaps between the spreading roots of one colony.
            for j in range(int(h*2.2)):
                dv=U(-1.,1.)
                t=t0+h*dv
                edge=(1.-dv*dv)**.5
                d=side*(.72+U(-.05,1.)*breadth*edge)
                if any(k==i and abs(t-s)<3.91 for k,s,_ in CULVERTS):continue
                for b in range(rng.randint(3,8)):
                    x,y,z=at(t+rng.gauss(0.,.67),d+rng.gauss(0.,.29))
                    w=U(.23,.72)*(.93+.21*edge)
                    ht=head*U(.29,1.28)*(.61+.45*edge)
                    wet.append((x,y,G-.019,w,ht,U(0.,tau)))


def scrub_dunes(c,land):
    """Barrier dunes beyond the tidal pool. The crowns nearest the
    lagoon merge into a dark bank. Leave the seaward ridge exposed in
    the gaps. Nothing crosses the shared SHORE or LAGOON boundaries."""
    rng=random.Random(DUNE_SEED+338)
    U=rng.uniform
    shaded=c.pigment('Sheltered bayberry','354832','192723',.13,.53,.32,.97,.045)
    sunny=c.pigment('Sea grape tips','686434','3A4B2A',.18,.6,.17,.94,.062)
    fringe=c.pigment('High tide wrack','493F31','252924',.10,.25,.12,.93,.057)
    # Cumulative length along the old beach. Dense thickets stand west
    # of the low ridge, their windward tips clipped back by salt spray.
    groves=((-1072.,41.,55.,6.4,22),(-911.,23.,93.,4.7,15),
            (-857.,61.,81.,6.75,43),(-682.,27.,56.,5.1,19),
            (-647.,20.,76.,3.35,13),(-528.,46.,61.,5.72,35),
            (-420.,23.,111.,3.6,12))
    for y0,dy,off,rise,n in groves:
        for j in range(n):
            a=U(-1.,1.)
            y=y0+a*dy
            shift=off+13.*a+rng.gauss(0.,8.3)
            x=1080.-.276*y-shift
            z=land.sample(x,y)
            if z<S+1.1:continue
            # Multi-height, flattened outer crowns with the occasional
            # broken taller spine. The stems below disappear into the dune.
            r=U(4.,10.3)
            ht=rise*(1.-a*a*.6)*U(.63,1.19)
            m=rng.choice((shaded,shaded,c.mangrove,sunny))
            crown(c,rng,m,x,y,z,r,U(4.4,11.5),ht,6)
    # Lower dark tongues as the dry scrub gives way to mangrove flats.
    # Re-sample the actual triangulated height for every root plate.
    for y0,dy,off,n in ((-937.,51.,346.,24),(-867.,27.,380.,14),(-834.,16.,426.,11),
                       (-683.,41.,239.,22),(-571.,34.,247.,18),(-515.,28.,201.,14),
                       (-446.,44.,248.,22)):
        for i in range(n):
            v=U(-1.,1.)
            y=y0+v*dy
            x=1080.-.276*y-off+rng.gauss(0.,7.7)-v*9.
            height=land.sample(x,y)
            if height<S+.11:continue
            r=U(4.3,10.8)
            h=min(U(.82,3.4),.47+(height-S)*2.14)
            mat=fringe if height<S+.29 else rng.choice((shaded,c.mangrove,c.salt))
            crown(c,rng,mat,x,y,height,r,r*U(1.,2.14),h,5)
    c.flush('Sheltered duneland')

def outer_fence(c,land):
    """Extend the original 65-bay survey on the one stretch behind the
    metric site visible at the end of S2. No changes to pole positions."""
    rng=random.Random(SEED+844)
    U=rng.uniform
    start,end=DRIVES[2][:2]
    a,b=[(1.022*x,1.022*y) for x,y in (start,end)]
    at,length=along(a,b)
    bay=length/65.
    for j in range(28):
        u=bay*j
        t=u+bay*.5+U(-.084,.082)
        # Coated tension wires and half-bay droppers. The upper rail is
        # already in the survey. Keep its silhouette.
        c.bar(c.iron,at(t,0.,-.16),at(t,U(-.07,.062),1.92),.081,n=6)
        c.bar(c.zinc,at(u,0.,.28),at(u+bay,0.,.28),.038)
        if j in (0,9,18,26):
            c.bar(c.zinc,at(u,0.,1.77),at(t,0.,.264),.085)
            c.bar(c.cast,at(u,0.,-.14),at(u,0.,.23),.37,n=6)
    # Low grassy fingers on the shelf outside the wires. The roots sit
    # on Merritt. Leave several metres before the start of SHORE's strip.
    for pos,scale,n in ((12.,4.,9),(29.,9.,17),(69.,7.,14),
                        (95.,14.,21),(122.,4.,9),(158.,11.,17)):
        for j in range(n):
            t=pos+rng.gauss(0.,scale*.77)
            if t<1. or t>166.:continue
            d=U(5.,32.)
            x,y,_=at(t,d)
            r=U(.88,3.8)
            if x*.815-y*.58+2.*r>base.BANK_R[0]-1.:continue
            z=land.sample(x,y)
            if z<S+.51:continue
            m=rng.choice((c.sedge,c.bent,c.salt,c.woody))
            crown(c,rng,m,x,y,z,r,r*U(.81,1.36),U(.21,.96),5)
    c.flush('Eastern perimeter')


def plant_palette(c):
    # Muted sage and cinnamon, with a few old seed heads. The fields are cut
    # very low. They are greenest on the sheltered bank below a concrete lip.
    c.leaves=[c.pigment('Myrtle %02d'%i,col,rough=.92,spec=.12)
              for i,col in enumerate(('37432C','4A563B','5C6E39','5C674B','727945',
                   '847747','475F3D','787942','857945','947B4E','404E2A','667344'))]

def bunch(c,col,rng,name,location,high):
    """One clump, 40–95 bent and folded leaves sprouting from several nodes.
    The same small set is instanced into ragged belts. Actual stems in metre
    scale, with the origin at the root plate."""
    verts=[]
    faces=[]
    colours=[]
    U=rng.uniform
    def fan(sx,sy,sz,r,n):
        while n:
            n-=1
            t=U(0,tau)
            length=U(.28,.98)*r
            fall=U(-.19,.76) if high else U(-.35,.49)
            i=len(verts)
            x,y=cos(t),sin(t)
            u,v=-y,x
            a=U(.021,.094)*r if high else U(.016,.071)*r
            w=U(.6,1.12)*r
            # Kept fairly broad to merge into one broken penumbra at 140 m.
            verts.extend(((sx,sy,sz-.063),(sx+x*length*.51+u*a,sy+y*length*.51+v*a,sz+w*.63),
                         (sx+.57*x*length,sy+.57*y*length,sz+.71*w),
                         (sx+x*length,sy+y*length+.086*r,sz+w*(.87-fall)),
                         (sx+x*length*.51-u*a,sy+y*length*.51-v*a,sz+w*.63)))
            faces.extend(((i,i+4,i+3,i+2),(i,i+2,i+3,i+1)))
            j=rng.choice((1,2,3,4,5,6,7,10,11))
            colours.extend((j,rng.choice((2,4,5,6,7,8,9,11))))
    if high:
        for j in range(rng.randint(6,10)):
            t=j*2.4
            d=U(.16,.48) if j else .02
            x,y=d*cos(t),d*sin(t)
            height=U(.41,.72)*(1.-.60*d)
            r=U(.21,.39)
            a=len(verts)
            verts.append((x,y,height))
            for k in range(6):
                p=k*pi/3
                l=r*U(.79,1.19)
                verts.extend(((x+l*cos(p),y+l*sin(p),-.12),
                              (x+l*.82*cos(p),y+l*.82*sin(p),height*U(.47,.93))))
            col0=rng.choice((0,1,2,3,4,6))
            for k in range(6):
                u=a+1+2*k
                v=a+1+2*((k+1)%6)
                faces.extend(((u,v,v+1,u+1),(u+1,v+1,a)))
                colours.extend((col0,rng.choice((1,2,3,4,7,10,11))))
            fan(x,y,height*.59,r*1.4,12)
    else:
        for j in range(rng.randint(5,9)):
            x,y=U(-.21,.21),U(-.18,.18)
            fan(x,y,0.,U(.23,.53),10)
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    for m in c.leaves:mesh.materials.append(m)
    mesh.polygons.foreach_set('material_index',colours)
    mesh.update()
    ob=bpy.data.objects.new(name,mesh)
    col.objects.link(ob)
    ob.parent=c.root
    ob.location=location
    return ob

def sway_in_bank(ng,yaw,high):
    """Turn each tuft about its buried root, never an entire stand about
    its centre. Pressure is sampled on a moving plane in survey XY. The
    wind is from 175 degrees, easing off near the ground (FACTS L25)."""
    def node(kind,x,y):
        item=ng.nodes.new(kind)
        item.location=x,y
        return item
    link=ng.links.new
    def vecmath(op,x,y,source,other):
        vm=node('ShaderNodeVectorMath',x,y)
        vm.operation=op
        link(source,vm.inputs[0])
        idx=3 if op=='SCALE' else 1
        if isinstance(other,tuple):
            vm.inputs[idx].default_value=other
        else:
            link(other,vm.inputs[idx])
        return vm.outputs[0]
    clock=node('GeometryNodeInputSceneTime',-2000,-460)
    sec=node('ShaderNodeMath',-1810,-460)
    sec.operation='ADD'
    link(clock.outputs['Seconds'],sec.inputs[0])
    sec.inputs[1].default_value=base.time_at(0)
    speed=node('ShaderNodeCombineXYZ',-1810,-720)
    speed.inputs['X'].default_value=1.43*WIND.x
    speed.inputs['Y'].default_value=1.43*WIND.y
    offset=vecmath('SCALE',-1600,-460,speed.outputs[0],sec.outputs[0])
    p=node('GeometryNodeInputPosition',-1600,-310)
    advected=vecmath('SUBTRACT',-1400,-310,p.outputs[0],offset)
    pos=vecmath('MULTIPLY',-1200,-310,advected,(.132,.416,.12))
    gust=node('ShaderNodeTexNoise',-1000,-310)
    link(pos,gust.inputs['Vector'])
    gust.inputs['Scale'].default_value=1.
    gust.inputs['Detail'].default_value=2.25
    gust.inputs['Roughness'].default_value=.54
    pressure=node('ShaderNodeMapRange',-790,-310)
    link(gust.outputs[0],pressure.inputs[0])
    pressure.inputs[1].default_value=.30
    pressure.inputs[2].default_value=.70
    pressure.inputs[3].default_value=.012
    pressure.inputs[4].default_value=.092 if high else .274
    axis=node('ShaderNodeCombineXYZ',-790,-618)
    axis.inputs[0].default_value=-WIND.y
    axis.inputs[1].default_value=WIND.x
    rock=vecmath('SCALE',-575,-375,axis.outputs[0],pressure.outputs[0])
    # Each prepared tuft already has a random local azimuth. Rotate it
    # first, then tip the complete fan in the geographic wind direction.
    twist=node('FunctionNodeRotateRotation',-40,-228)
    twist.rotation_space='GLOBAL'
    link(yaw,twist.inputs['Rotation'])
    link(rock,twist.inputs['Rotate By'])
    return twist.outputs[0]


def plant_belt(c,name,points,high,seed):
    rng=random.Random(seed)
    col=bpy.data.collections.new('CAPE_'+name+' sources')
    c.collection.children.link(col)
    # Place prototypes in the stand itself, not below the set. All children
    # reset their transforms in the Collection Info node.
    for i in range(N_VARIANTS):
        x,y,z,_,_,_=points[i]
        bunch(c,col,rng,'CAPE_'+name+' %02d'%i,(x,y,z),high)
    pts=points[N_VARIANTS:]
    allxyz=np.asarray(pts,dtype='f')
    me=bpy.data.meshes.new('CAPE_'+name+' distribution')
    me.from_pydata(allxyz[:,:3].tolist(),[],[])
    ob=bpy.data.objects.new('CAPE_'+name,me)
    c.collection.objects.link(ob)
    ob.parent=c.root
    def attr(label,values):
        field=me.attributes.new(label,'FLOAT_VECTOR','POINT')
        field.data.foreach_set('vector',np.asarray(values,dtype='f').ravel())
    w,h,t=allxyz[:,3],allxyz[:,4],allxyz[:,5]
    attr('CAPE_size',np.stack([w,w*.92,h],axis=1))
    attr('CAPE_yaw',np.stack([t*0,t*0,t],axis=1))
    ng=bpy.data.node_groups.new('CAPE_'+name+' instancing','GeometryNodeTree')
    for role in ('INPUT','OUTPUT'):
        ng.interface.new_socket(name='Geometry',in_out=role,socket_type='NodeSocketGeometry')
    n,l=ng.nodes.new,ng.links.new
    g,o=n('NodeGroupInput'),n('NodeGroupOutput')
    g.location=(-560,460)
    o.location=(270,160)
    src=n('GeometryNodeCollectionInfo')
    src.location=(-550,250)
    src.inputs['Collection'].default_value=col
    src.inputs['Separate Children'].default_value=True
    src.inputs['Reset Children'].default_value=True
    inst=n('GeometryNodeInstanceOnPoints')
    inst.location=(0,170)
    inst.inputs['Pick Instance'].default_value=True
    l(g.outputs[0],inst.inputs['Points'])
    l(src.outputs[0],inst.inputs['Instance'])
    for j,(label,pin) in enumerate((('CAPE_size','Scale'),('CAPE_yaw','Rotation'))):
        node=n('GeometryNodeInputNamedAttribute')
        node.data_type='FLOAT_VECTOR'
        node.inputs['Name'].default_value=label
        node.location=(-290,40-j*180)
        value=node.outputs['Attribute']
        if pin=='Rotation' and name in ('Grassy hollows','Saw palmettos'):
            value=sway_in_bank(ng,value,high)
        l(value,inst.inputs[pin])
    l(inst.outputs['Instances'],o.inputs[0])
    ob.modifiers.new('CAPE_Targeted growth','NODES').node_group=ng
    return ob

class Paved:
    """Vertical clearance queries against the finished walks and roads.
    Work directly on mesh data. The shared survey and our batches use the
    same unscaled site coordinates. No depsgraph, camera or frame changes."""
    def __init__(self,c):
        from mathutils.bvhtree import BVHTree
        positions=[]
        faces=[]
        n=0
        regions=('CAPE_Land.Observation spur','CAPE_Land.Easement and gratings',
                 'CAPE_Land.Crowned asphalt','CAPE_Land.Metric station',
                 'CAPE_Land.Roadside junctions','CAPE_Land.Box culverts',
                 'CAPE_Land.Cable pull station','CAPE_Land.Culvert footings',
                 'CAPE_Land.Station access','CAPE_Land.Corner returns')
        survey=['Site.Sand','Site.Service road','Site.Galvanized','Site.Enamel','Site.Target']
        slabs=[base.root('BASE_C.'+name) for name in survey]
        slabs.extend(ob for ob in c.collection.objects if ob.name.startswith(regions)
                     and not ob.name.endswith(('Swale','Managed turf','Alluvium','Last tide')))
        for ob in slabs:
            me=ob.data
            xyz=np.empty(len(me.vertices)*3,dtype='f')
            me.vertices.foreach_get('co',xyz)
            xyz=xyz.reshape(-1,3)
            tri=np.empty(3*len(me.loop_triangles),dtype='i')
            me.loop_triangles.foreach_get('vertices',tri)
            tri=tri.reshape(-1,3)
            # Exclude the buried underlay beneath the entire octagon.
            tri=tri[np.max(xyz[tri,2],axis=1)>G+.007]
            if len(tri)==0:continue
            faces.append(tri+n)
            positions.append(xyz)
            n+=len(xyz)
        self.tree=BVHTree.FromPolygons(np.vstack(positions).tolist(),np.vstack(faces).tolist(),all_triangles=True)
        self.tracks=[(*a,*vec(a,b)) for route,_ in TRACKS for a,b in zip(route,route[1:])]
    def clear(self,x,y,r):
        if 132.4-r<x<151.6+r and -213.-r<y<-169.+r:return False
        a=r*.51
        # Leave the twin tyre paths legible. The cover map underneath this
        # clearance is generated from these same survey tracks.
        for x0,y0,h,k,length in self.tracks:
            u=x-x0
            v=y-y0
            if abs(h*v-k*u)<1.23+a and -a-1.<h*u+k*v<length+a+1.:return False
        for u,v in ((0.,0.),(-a,0.),(a,0.),(0.,a),(0.,-a)):
            if self.tree.ray_cast((x+u,y+v,G+3.),(0.,0.,-1.),3.)[0] is not None:
                return False
        return True


def regrowth(c,clearance):
    """Shaggy margins, bare interiors. No trees on the firing site."""
    rng=random.Random(SEED+8)
    U=rng.uniform
    plant_palette(c)
    wet,bush=[],[]
    def add(x,y,r,tall,z=G):
        (bush if tall else wet).append((x,y,z-.035,r,r*U(.6,1.12),U(0,tau)))
    for cx,cy,rx,ry in INCIDENTS:
        for j in range(rng.randint(8,23)):
            a=cx+rng.gauss(0.,rx*.58)
            b=cy+rng.gauss(0.,ry*.58)
            w=U(.55,1.56)
            for i in range(rng.randint(7,22)):
                x,y=a+rng.gauss(0.,1.26*w),b+rng.gauss(0.,w)
                d=abs((y-17)*.784+(x-88)*.621)
                if d<7.35+w or abs(y-12)<2.35 or y>68:continue
                if abs((y+51)*.784+(x-116)*.621)<2.43:continue
                if abs(x-343)<21 and abs(y+198)<18:continue
                add(x,y,w*U(.31,.85),rng.random()<.32)
    for i,(a,b,w) in enumerate(DRAINS):
        at,L=along(a,b)
        for _ in range(int(L*.31)):
            t=U(0.,L)
            if any(k==i and abs(t-u)<4.8 for k,u,_ in CULVERTS):continue
            sign=rng.choice((-1.,1.))
            if not i:
                sign=-1.
                if -9<at(t)[1]<3:continue
            # Damp rushes in the ditch, isolated knots of low palmettos
            # high on the bank.
            d=sign*U(.46,w*.7)
            for j in range(rng.randint(4,17)):
                x,y,z=at(t+rng.gauss(0.,.85),d+rng.gauss(0.,.45))
                if abs((y-17)*.784+(x-88)*.621)<7:continue
                add(x,y,U(.34,1.14),abs(d)>1.28 and rng.random()<.15,z+.034)
    # Low mat of cordgrass rooted in the silt on the margins of the stands.
    # Thin the middle, cluster the small plants against the higher ones.
    second=random.Random(SEED+18)
    for x,y,z,r,h,t in tuple(wet)[::9]:
        if r<.48:continue
        for i in range(second.randint(2,8)):
            a=x+second.gauss(0.,.61)
            b=y+second.gauss(0.,.38)
            if abs((b-17)*.784+(a-88)*.621)<6.:continue
            v=second.uniform(.32,.72)
            wet.append((a,b,G-.012,v,v*second.uniform(.55,.92),second.uniform(0,tau)))
    # Sparse colonisation of the bypass verge.
    at,L=along(A,B)
    for j in range(VERGE_PATCHES):
        t=U(35.,L-27.)
        d=rng.choice((-1,1))*U(5.3,8.8)
        for i in range(rng.randint(3,13)):
            x,y,z=at(t+U(-2.,2.),d+U(-.63,.63))
            if 173<x<184 or 310<x<377:continue
            add(x,y,U(.23,.72),False)
    # Saw palmettos spread via creeping stems. Fresh runners carry
    # short fans in the lee of an old clump and lose height into the
    # closely cropped field. Restrict to the open ground seen in S2.
    fringe=random.Random(SEED+342)
    spread=random.Random(SEED+345)
    for cx,cy,rx,ry in (INCIDENTS[i] for i in (0,1,3,8)):
        for k in range(9):
            p=fringe.uniform(0.,tau)
            w=fringe.uniform(.21,.82)
            x,y=cx+rx*w*cos(p),cy+ry*w*sin(p)
            for j in range(fringe.randint(4,13)):
                q=p+fringe.gauss(0.,.28)
                step=spread.uniform(.21,.69)
                x+=step*cos(q)
                y+=step*.86*sin(q)
                r=fringe.uniform(.34,.75)*(1.-j*.04)
                wet.append((x+fringe.gauss(0.,.48),y+fringe.gauss(0.,.49),
                            G-.018,r,r*fringe.uniform(.32,.78),q))
    colonise(wet)
    wet=[p for p in wet if clearance.clear(p[0],p[1],p[3])]
    bush=[p for p in bush if clearance.clear(p[0],p[1],p[3]*1.38)]
    lawn_image(c.meadow,bush+wet)
    plant_belt(c,'Saw palmettos',bush,True,SEED+11)
    plant_belt(c,'Grassy hollows',wet,False,SEED+12)

def noise_level(seconds,seed):
    """A smoothly interpolated sequence of independent pressure samples."""
    i=math.floor(seconds)
    u=seconds-i
    a=random.Random(seed+17*i).uniform(.04,.98)
    b=random.Random(seed+17*(i+1)).uniform(.04,.98)
    return a+(b-a)*u*u*(3.-2.*u)

def animate_rushes(c,ob,vertices,motion):
    """South wind, leisurely at ground level. Pressure arrives later at the
    north side of each stand. Shape key weights are baked, with shutter handles."""
    basis=ob.shape_key_add(name='CAPE_Rest',from_mix=False)
    keys=ob.data.shape_keys
    keys.name='CAPE_Sedge wind'
    coords=np.array(vertices,dtype='f')
    data=np.asarray(motion,dtype='f')
    amp=data[:,0]
    phase=data[:,1]
    wind=Vector(WIND)
    wind.z=-.25
    final=base.FRAMES[base.shot_id()]
    for j in range(BREEZE_BANDS):
        shape=ob.shape_key_add(name='CAPE_Ground breeze %d'%j,from_mix=False)
        d=np.abs((phase-j+BREEZE_BANDS*.5)%BREEZE_BANDS-BREEZE_BANDS*.5)
        weight=np.maximum(1.-d,0.)*amp
        coords1=coords+np.outer(weight,np.asarray(tuple(wind),dtype='f'))
        shape.data.foreach_set('co',coords1.ravel())
        for f in range(-5,final+7,2):
            t=base.time_at(f)-.27*j
            shape.value=(.63*noise_level(1.12*t,RUSH_SEED)
                        +.29*noise_level(2.95*t,RUSH_SEED+1)
                        +.08*noise_level(5.19*t,RUSH_SEED+13*j))
            shape.keyframe_insert('value',frame=f)
    keys.animation_data.action.name='CAPE_South wind'

def moving_rushes(c,clearance):
    """Folded panicles in small stands, concentrated below the wing walls."""
    rng=random.Random(RUSH_SEED)
    U=rng.uniform
    vertices,faces,indices,motion=[],[],[],[]
    for ix,rows in enumerate(RUSH_BEDS):
        a,b,w=DRAINS[ix]
        at,L=along(a,b)
        for t,side,count in rows:
            for j in range(count):
                x,y,z=at(U(t-2.8,t+2.8),side*U(.68,w*.66))
                if not clearance.clear(x,y,1.45):continue
                if abs(.784*(y-17.)+.621*(x-88.))<7:continue
                stand=U(.51,1.)*U(.71,1.18)
                for k in range(BUNCHES_PER_STAND):
                    cx=x+rng.gauss(0.,.31)
                    cy=y+rng.gauss(0.,.29)
                    h=stand*U(.73,1.24)
                    ph=(cy*WIND.y+cx*WIND.x)*2.16+U(-.15,.15)
                    for blade in range(RUSH_LEAVES):
                        t0=U(0,tau)
                        u,v=cos(t0),sin(t0)
                        seedhead=blade==0 and j%3==0
                        reach=h*U(.17,.41) if seedhead else h*U(.34,.82)
                        width=U(.018,.059)*h
                        ht=h*U(.91,1.31) if seedhead else h*U(.56,.98)
                        dist=ht*U(.125,.228)
                        tip_height=ht if seedhead else ht*U(.44,.95)
                        root_z=z-.055
                        i=len(vertices)
                        for l,d,dz in ((0.,0.,0.),(.34,.80,.25),(.77,.94,.71),(1.,1.,1.)):
                            p=cx+u*l*reach-.008*l
                            q=cy+v*l*reach+.066*l
                            zz=root_z+(ht*d if l<.77 else (ht+tip_height)*.5 if l<1. else tip_height)
                            if l==1.:
                                vertices.append((p,q,zz))
                                motion.append((dist,ph-.25))
                            else:
                                r=width*(1. if l<.77 else .68)
                                vertices.extend(((p+v*r,q-u*r,zz),(p-v*r,q+u*r,zz+.012)))
                                motion.extend(((dist*dz,ph-.25*l),)*2)
                        faces.extend(((i,i+1,i+3,i+2),(i+2,i+3,i+5,i+4),(i+4,i+5,i+6)))
                        idx=rng.choice((2,3,4,5,7,8,10,11))
                        indices.extend((idx,idx,9 if seedhead else idx))
    ob=c.k.mesh('Wind in rushes',vertices,faces,None,c.root)
    for m in c.leaves:ob.data.materials.append(m)
    ob.data.polygons.foreach_set('material_index',indices)
    animate_rushes(c,ob,vertices,motion)


def pipe_spurs(c):
    for sign in (-1,1):
        # Tee off before each sphere. Clear the adjacent perimeter drive.
        x,y,r=base.TANKS[int(sign>0)]
        i=(y-18.-50.8)/(305.-50.8)
        start=sign*(80.+226.*i)
        y0=y-18.
        for j in (0,1):
            h=1.1+j*.46
            end=x-sign*(19.+j*1.34)
            jx=start-.61+j*1.22
            if j:c.bar(c.alloy,(jx,y0,G+1.1),(jx,y0,G+h),.24,n=8)
            c.bar(c.lime if not j else c.iron,(jx,y0,G+h),(end,y0,G+h),.21,n=8)
            c.bar(c.iron,(end,y0,G+h),(end,y0,G+2.29),.19,n=8)
            c.box(c.tar,(end,y0,G+2.),(.58,.62,.41))
            c.box(c.iron,(end,y0,G+.49),(.62,.79,.96))
    c.flush('Manifold takeoffs')

def wall_paint(c):
    """Salt, streaks and brown splash, heaviest below the glazed strip."""
    m=c.pigment('Washed chalk','D5D0BD','B4AD99',.68,3.,.004,.83,.21)
    t=m.node_tree
    n,l=t.nodes.new,t.links.new
    p=t.nodes['Principled BSDF']
    coord=next(o for o in t.nodes if o.type=='TEX_COORD')
    mul=n('ShaderNodeVectorMath')
    mul.location=(-760,-450)
    mul.operation='MULTIPLY'
    mul.inputs[1].default_value=(3.9,3.9,.37)
    l(coord.outputs['Object'],mul.inputs[0])
    stain=n('ShaderNodeTexNoise')
    stain.location=(-550,-480)
    stain.inputs['Scale'].default_value=1.
    stain.inputs['Detail'].default_value=3.5
    l(mul.outputs[0],stain.inputs[0])
    height=n('ShaderNodeSeparateXYZ')
    height.location=(-750,-800)
    l(coord.outputs['Generated'],height.inputs[0])
    rise=n('ShaderNodeMath')
    rise.operation='MULTIPLY_ADD'
    rise.location=(-520,-810)
    l(height.outputs[2],rise.inputs[0])
    rise.inputs[1].default_value=-.71
    rise.inputs[2].default_value=.33
    error=n('ShaderNodeMath')
    error.location=(-300,-490)
    error.operation='ADD'
    l(stain.outputs[0],error.inputs[0])
    l(rise.outputs[0],error.inputs[1])
    strength=n('ShaderNodeMapRange')
    strength.location=(-110,-486)
    strength.inputs[1].default_value=.41
    strength.inputs[2].default_value=1.05
    strength.inputs[4].default_value=.80
    l(error.outputs[0],strength.inputs[0])
    mix=n('ShaderNodeMixRGB')
    mix.location=(70,-361)
    l(strength.outputs[0],mix.inputs[0])
    l(p.inputs['Base Color'].links[0].from_socket,mix.inputs[1])
    mix.inputs[2].default_value=s._rgba('635843')
    l(mix.outputs[0],p.inputs['Base Color'])
    p.location=(300,80)
    t.nodes['Material Output'].location=(618,80)
    return m

def cabin_stock(c):
    c.walls=wall_paint(c)
    c.galv=c.pigment('Flashing','958F7C','BFB695',1.31,4.,.004,.69,.36,.22)
    c.zinc=c.pigment('Galvanised ducts','79756D','4A4E53',.74,4.,.003,.53,.44,.48)
    c.door=c.pigment('Pale green enamel','ACB8A8','839186',1.84,4.,.003,.52,.34,.23)
    c.inside=c.pigment('Reveals','222627',rough=.72,spec=.14)
    c.panes=[c.pigment('Smoked glass %d'%j,col,rough=.24+.036*j,spec=.64,metal=.29)
             for j,col in enumerate(('3F5153','242E2C','1D2429','384447'))]
    c.safety=c.pigment('Ochre bollards','B98A32','866234',1.45,4.,.002,.68,.37,.23)

def feed(c,name,a,b,r,sag,coat,seed=SEED):
    import sim
    line=sim.hang('CAPE_'+name,a,b,sag=sag,radius=r,material=coat,
                   collection=c.collection,seed=seed)
    line.data.bevel_resolution=1
    line.parent=c.root
    return line

def aerial(c,x,y,z,height,offset,yagi):
    c.box(c.zinc,(x,y,z+.06),(.5,.5,.19))
    c.bar(c.iron,(x,y,z+.12),(x,y,z+height),.097,n=8)
    c.bar(c.iron,(x,y,z+height-.12),(x,y,z+height+.53),.041,n=8)
    if yagi:
        c.bar(c.tar,(x-1.13,y+.34,z+height-.37),(x+.87,y-.26,z+height-.37),.066)
        for j in range(4):
            a=-.98+.59*j
            r=.66-.074*j
            c.bar(c.zinc,(x+a-r*.3,y-a*.3-r,z+height-.37),
                  (x+a+r*.3,y-a*.3+r,z+height-.37),.046)
    c.box(c.tar,(x+.068,y,z+height*.47),(.18,.23,.22))
    u,v=offset
    c.box(c.zinc,(x+u,y+v,z+.13),(.33,.44,.29))
    feed(c,'Aerial downlead',(x+.15,y,z+height*.47),(x+u,y+v,z+.23),.024,.066,c.tar)

def cabin_windows(c,x,y,i):
    """Six small metal sashes. The shared dark inserts remain in the reveals."""
    for j in range(6):
        u=x+4.
        v=y-8.+3.*j
        z=G+2.5
        c.box(c.inside,(u+.036,v,z),(.104,1.38,1.42))
        c.box(c.panes[(1,3,2,2,0,1)[j]],(u+.092,v,z),(.039,1.22,1.29))
        for d in (-1,1):
            c.box(c.galv,(u+.13,v+.656*d,z),(.135,.092,1.43))
            c.box(c.iron,(u+.126,v,z+.686*d),(.132,1.39,.078))
        c.box(c.zinc,(u+.171,v,z-.28),(.093,1.32,.062))
        c.box(c.galv,(u+.20,v,z-.74),(.47,1.55,.085))
        # A half-shut heat shade. Others left partly rolled.
        drop=(.0,.41,.0,.065,.29,.65)[(j+i+2)%6]
        if drop:
            c.box(c.iron,(u+.167,v,z+.64-drop*.5),(.048,1.20,drop))
        cap=.38 if not j%3 else .26
        c.box(c.flashed if i==4 and j==5 else c.galv,(u+cap*.45,v,z+.77),(cap+.1,1.63,.102))
        # Salt-darkened runners below the weep holes.
        for d in (-1,1):
            c.box(c.galv,(u+.013,v+.48*d,z-.89),(.036,.066,.29+c.rng.random()*.23))

def air_handler(c,x,y):
    """A weather hood with stacked slats facing the row of empty pads."""
    c.box(c.cast,(x,y,G+.24),(1.97,2.52,.27))
    c.box(c.zinc,(x,y,G+.52),(1.29,1.84,.29))
    c.box(c.door,(x,y,G+1.43),(1.62,2.15,1.65))
    c.box(c.galv,(x,y,G+2.28),(1.72,2.23,.11))
    c.box(c.inside,(x+.817,y-.21,G+1.52),(.044,1.46,1.11))
    for j in range(7):
        c.box(c.iron,(x+.88,y-.21,G+1.06+.149*j),(.154,1.55,.071))
    for j in (-1,1):
        z=G+1.63+.35*j
        c.bar(c.zinc,(x-.75,y+.35,z),(x-1.57,y+.35,z),.24,n=8)
        c.bar(c.iron,(x-1.03,y-.22,z),(x-1.03,y+.83,z),.093)

def cabin_door(c,x,y):
    y-=11.5
    c.box(c.inside,(x,y-.343,G+1.51),(2.16,.066,2.62))
    for d in (-1,1):
        u=x+.49*d
        c.box(c.door,(u,y-.394,G+1.49),(.925,.087,2.43))
        c.box(c.tar,(u,y-.445,G+1.96),(.64,.05,.69))
        c.box(c.panes[int(d)+2],(u,y-.471,G+1.96),(.53,.016,.55))
        c.box(c.iron,(x+.154*d,y-.473,G+1.21),(.072,.085,.35))
        c.box(c.zinc,(x+d*1.04,y-.40,G+1.55),(.086,.17,2.6))
        c.bar(c.iron,(x+1.26*d,y-.08,G+2.08),(x+1.26*d,y-1.03,G+2.76),.073)
        c.box(c.iron,(x+d*3.14,y-1.53,G+.69),(.107,.107,1.01))
        c.bar(c.iron,(x+d*3.14,y-1.54,G+1.17),(x+d*3.14,y-.12,G+1.17),.067,n=6)
    c.box(c.galv,(x,y-.54,G+2.92),(3.14,1.22,.116))
    c.box(c.zinc,(x-2.3,y-.1,G+1.73),(.68,.25,.83))

def cabins(c):
    shells=[ob for ob in c.root.children if ob.name.startswith('BASE_C.Cabin')]
    for i,(x,y) in enumerate(base.CABINS):
        ob=min(shells,key=lambda o:abs(o.location.x-x))
        c.assign(ob.name[7:],c.walls)
        # Watertable, eaves, downpipes and standing seams.
        c.box(c.cast,(x,y,G+.36),(8.18,23.18,.49))
        c.box(c.tar,(x,y,G+.59),(8.16,23.15,.102))
        for sign in (-1,1):
            c.box(c.zinc,(x+sign*4.14,y,G+3.86),(.57,23.74,.16))
            c.box(c.galv,(x+sign*4.36,y,G+4.),(.14,23.88,.21))
            c.box(c.zinc,(x,y+sign*11.67,G+3.91),(8.81,.48,.18))
            c.box(c.iron,(x+sign*3.78,y-11.59,G+1.99),(.18,.21,3.91))
            v=y+sign*10.85
            c.bar(c.iron,(x+4.22,v,G+.33),(x+4.22,v,G+3.9),.153,n=8)
            c.bar(c.iron,(x+4.22,v,G+.39),(x+4.66,v,G+.21),.153,n=8)
            for j in (.87,2.96):c.box(c.zinc,(x+4.13,v,G+j),(.32,.206,.09))
        for j in range(9):
            c.box(c.galv,(x+4.019,y-9.52+2.50*j,G+2.18),(.044,.039,3.31))
        # Extra flashings around repaired exhaust curbs.
        x0=x+c.rng.uniform(-2.8,2.8)
        c.box(c.flashed if i%2==0 else c.iron,(x0,y-.85,G+4.17),(1.26,1.36,.15))
        c.bar(c.iron,(x0,y-.85,G+4.13),(x0,y-.85,G+4.93),.64,n=12)
        c.bar(c.tar,(x0,y-.85,G+4.85),(x0,y-.85,G+5.11),.58,n=12)
        c.box(c.galv,(x0,y-.85,G+5.14),(.93,.91,.14))
        if i==4:
            aerial(c,x-3.41,y+8.04,G+4.09,2.76,(3.2,.6),True)
            cabin_windows(c,x,y,i)
            cabin_door(c,x,y)
            air_handler(c,x+5.57,y+8.44)
            c.box(c.zinc,(x+4.19,y-9.58,G+1.55),(.43,.81,1.37))
            c.box(c.door,(x+4.42,y-9.56,G+1.56),(.07,.75,1.22))
            for d in (.8,1.01):
                c.bar(c.zinc,(x+4.16,y-9.58,G+d),(x+4.16,y+8.58,G+d),.096,n=8)
            c.bar(c.iron,(x+4.08,y-9.51,G+1.17),(x+4.08,y-9.51,G+3.81),.11,n=6)
            c.box(c.iron,(x+4.1,y+9.48,G+2.41),(.24,1.13,2.16))
            for j in range(10):
                c.box(c.tar,(x+4.24,y+9.48,G+1.64+j*.172),(.12,1.02,.08))
        elif i!=2:
            c.bar(c.tar,(x-3.65,y+8.04,G+3.91),(x-3.65,y+8.04,G+c.rng.uniform(6.5,7.94)),.083,n=6)
    c.flush('Portable service offices')

def alignment(c):
    """The east bank of sighting windows and the south aperture. On the
    median the original box is level while the road is climbing at 5%."""
    x,y,z=base.ALIGN_CENTRE
    w,l,h=base.ALIGN_DIMS
    c.assign('Azimuth building',c.walls)
    c.box(c.cast,(x,y,z-h/2-.155),(w+.36,l+.27,.80))
    c.box(c.zinc,(x,y,z-h/2+.19),(w+.21,l+.16,.14))
    # Door landing and guardrail in the central strip, inside both stone runs.
    fx=x+2.82
    fy=y-l/2
    for j in range(4):
        c.box(c.cast,(fx,fy-1.36+.32*j,z-2.59+.151*j),(1.69,.46,.43))
    c.box(c.iron,(fx,fy-.037,z-.62),(1.41,.126,2.55))
    c.box(c.door,(fx,fy-.123,z-.64),(1.24,.084,2.39))
    c.box(c.inside,(fx,fy-.164,z-.15),(.72,.037,.55))
    for sign in (-1,1):
        u=fx+.86*sign
        for j in (0,3):
            v=fy-1.36+.32*j
            c.bar(c.iron,(u,v,z-2.4+.151*j),(u,v,z-1.34+.151*j),.062,n=6)
        c.bar(c.zinc,(u,fy-1.36,z-1.34),(u,fy-.4,z-.887),.063,n=6)
    c.box(c.zinc,(x,y,z+h/2+.09),(w+.9,l+1.0,.19))
    c.box(c.galv,(x,y,z+h/2+.20),(w+.98,l+1.17,.091))
    c.box(c.inside,(x-.49,fy-.04,z+.56),(3.91,.18,1.49))
    for j in range(3):
        c.box(c.panes[j],(x-.49+1.27*(j-1),fy-.14,z+.56),(1.19,.038,1.34))
    c.box(c.alloy,(x-.49,fy-.29,z+1.36),(4.4,.84,.094))
    c.box(c.iron,(x-.49,fy-.22,z-.236),(4.11,.64,.099))
    # Bank of six overlapping glazing shutters in a single deep metal frame.
    ex=x+.5*w
    cz=G+7.72
    for j in range(6):
        v=y-4.+j*1.57
        c.box(c.inside,(ex+.199,v,cz),(.11,1.43,1.52))
        c.box(c.panes[(j+1)%4],(ex+.265,v,cz),(.048,1.31,1.35))
        c.box(c.iron,(ex+.31,v,cz-.31),(.072,1.37,.057))
        c.box(c.galv,(ex+.35,v-.717,cz),(.19,.1,1.65))
        if j in (0,5):c.box(c.zinc,(ex+.33,v,cz+.51),(.065,1.35,.31))
    for sign in (-1,1):
        c.box(c.galv,(ex+.35,y,cz+sign*.838),(.55,10.39,.129))
        c.bar(c.iron,(ex+.15,y+sign*5.6,G+5.11),(ex+.15,y+sign*5.6,G+9.37),.139,n=8)
    c.box(c.iron,(ex+.135,y+4.38,G+6.32),(.31,.83,1.08))
    c.bar(c.zinc,(ex+.137,y-5.61,G+5.88),(ex+.137,y+4.56,G+5.88),.087,n=6)
    # Roof pick-up and weather hoods.
    aerial(c,x-2.5,y-3.,z+h/2+.227,2.49,(2.14,3.45),False)
    c.box(c.zinc,(x+1.87,y+2.93,z+h/2+.65),(1.45,2.1,.86))
    c.box(c.galv,(x+1.87,y+2.93,z+h/2+1.11),(1.61,2.21,.147))
    for j in range(4):
        c.box(c.inside,(x+2.59,y+2.93,z+h/2+.39+.17*j),(.07,1.77,.093))
    c.flush('Azimuth hut')

def western_bank(c,land):
    """Fray only the branch of the NW thicket seen through the S1 cameras.
    Each small clump is planted on the original surface, well outside the fence."""
    rng=random.Random(WEST_SEED)
    U=rng.uniform
    points=[]
    for x,y,reach,height in NW_PATCHES:
        for i in range(round(reach*6.5)):
            dx=rng.gauss(0.,reach*.54)
            dy=rng.gauss(0.,reach*.38)
            a,b=x+dx,y+dy
            if max(abs(a),abs(b),(abs(a)+abs(b))*.70710678)<499.:continue
            h=land.sample(a,b)
            if h<S+.29:continue
            size=height*U(.58,1.18)*max(.38,1.-.25*(abs(dx)+abs(dy))/reach)
            points.append((a,b,h-.20,size*U(.64,1.),size*1.30,U(0,tau)))
    near=c.leaves
    # Less yellow than the mown margins. L01 shows shadowed hardwood
    # hammocks behind the maintained perimeter.
    c.leaves=[c.pigment('Hammock %02d'%i,col,rough=.96,spec=.095)
          for i,col in enumerate(('2A3A38','38453B','435539','415344','545E45',
               '545B49','344841','535D4C','5C634C','736A57','404F3D','45553C'))]
    plant_belt(c,'Northwest thicket',points,True,WEST_SEED+1)
    c.leaves=near

def valve_rack(c):
    """Circumferential clamp pairs over insulated joints on the NE trunk."""
    start,end=(80.,50.8),(306.,305.)
    f,L=along(start,end)
    for i in range(4,10):
        u=i*L/45.
        # Supply pipe in the shared geometry is at x - 0.61 m.
        def seat(t,z=1.1):
            x,y,h=f(t,0.,z)
            return x-.61,y,h
        for t in (-.24,.21):
            c.bar(c.zinc,seat(u+t),seat(u+t+.134),.685,n=10)
        if i in (4,8):
            c.bar(c.iron,seat(u-.29,1.1),seat(u-.29,1.77),.221,n=10)
            c.bar(c.flashed,seat(u-.29,1.65),seat(u-.29,1.83),.39,n=9)
            c.bar(c.iron,seat(u-.29,1.75),seat(u-.29,2.),.087,n=7)
            c.bar(c.zinc,seat(u-.29,1.97),seat(u-.29,2.08),.43,n=9)
        if i==7:
            c.bar(c.iron,seat(u-.77),seat(u+1.61),.65,n=10)
    c.flush('Jacket bands')


def sphere_access(c):
    """The one bit of the NW cryogen tank visible under the launcher is a
    sliver of dome. L03 shows a curved flight up the insulated shell."""
    for x,y,r in base.TANKS:
        a=radians(-53 if x<0 else -127)
        dx,dy=cos(a),sin(a)
        def at(t,w,h):
            return (x+dx*(r+h)*sin(t)-dy*w,y+dy*(r+h)*sin(t)+dx*w,G+14.+(r+h)*cos(t))
        # Small access gangway and an unpainted pipe, bolted directly
        # against the spherical shell, to a capped service hatch.
        for j in range(HATCH_STEPS):
            t=.165+1.35*j/HATCH_STEPS
            v=t+1.35/HATCH_STEPS
            for hand in (-1.,1.):
                c.bar(c.iron,at(t,.33*hand,.19),at(v,.33*hand,.19),.088,.10)
            c.bar(c.zinc,at(t,-.36,.2),at(t,.36,.2),.06,.09)
            if j%4==0:c.bar(c.zinc,at(t,0,-.06),at(t,0,.196),.133,.23)
            c.bar(c.galv,at(t,-.72,.161),at(v,-.72,.161),.19,n=7)
        c.bar(c.iron,(x-.51,y,G+25.1),(x-.51,y,G+25.5),.53,n=12)
        c.bar(c.zinc,(x-.51,y,G+25.49),(x-.51,y,G+25.61),.66,n=12)
        for j in range(16):
            def corner(u,h):return x+1.69*cos(u),y+1.69*sin(u),G+h
            if j%2==0:c.bar(c.iron,corner(j*pi/8,25.05),corner(j*pi/8,26.06),.051)
            c.bar(c.iron,corner(j*pi/8,26.06),corner((j+1)*pi/8,26.06),.046)
    c.flush('Cryogen access')

def pond_edges(c):
    """Low coping on the shared basins. Leave the burn pool, the six
    perforated pipes across it and the two retention surfaces untouched."""
    for i,(x,y,w,h) in enumerate((*base.PONDS,base.BURN_POND)):
        # Sink the sill into the existing sand bund. At the burn pond the
        # edge drops deeper, into the octagon. Avoid the utility road on
        # the outside of the holding ponds at their southern corner.
        hot=i==len(base.PONDS)
        low=-.02 if hot else .184
        high=.32 if hot else .38
        z=G+(low+high)*.5
        m=c.cast if hot else c.crust
        for j in (-1,1):
            setback=7.4 if not hot and j*x>0 else 0.
            c.box(m,(x+j*(w*.5+.246),y+setback*.5,z),(.493,h-setback,high-low))
            gap=2.4 if not hot and j<0 else 0.
            mid=x-math.copysign(gap*.5,x)
            c.box(m,(mid,y+j*(h*.5+.246),z),(w+.986-gap,.493,high-low))
            if hot:continue
            # Armoured scupper at the inside edge, set back from the trench.
            xx=x-math.copysign(w*.5+.73,x)
            yy=y+j*(h*.5-5.)
            c.box(c.cast,(xx,yy,G+.355),(1.35,2.38,.33))
            c.box(c.iron,(xx,yy,G+.527),(.82,1.61,.036))
            for n in range(6):
                c.box(c.zinc,(xx,yy-.71+n*.28,G+.555),(.89,.062,.044))
    x,y,w,h=base.BURN_POND
    # Static manifold. No emission or burning off at this point in A.
    top=y+h*.5
    line=top+1.01
    c.bar(c.iron,(x-13.26,line,G+.43),(x+13.26,line,G+.43),.362,n=10)
    for n in range(6):
        a=x-12.+4.85*n
        c.bar(c.zinc,(a,top-.55,G+.43),(a,line,G+.43),.227,n=8)
        c.box(c.cast,(a,line,G+.136),(.51,.86,.29))
        c.bar(c.alloy,(a,line-.46,G+.43),(a,line-.31,G+.43),.32,n=8)
    c.flush('Pond rims and headers')


def rp_manifold(c):
    """Return piping between the RP-1 battery and its protected header."""
    x,y,r=base.RP_TANKS[0]
    end=base.RP_TANKS[-1][0]
    c.bar(c.iron,(x-2.,y-r-1.6,G+.7),(end+2.,y-r-1.6,G+.7),.31,n=8)
    for x,y,r in base.RP_TANKS:
        c.bar(c.zinc,(x,y-r+.07,G+.7),(x,y-r-1.6,G+.7),.24,n=8)
        c.box(c.cast,(x,y-r-1.6,G+.28),(.66,.73,.61))
        c.bar(c.iron,(x,y-r-.82,G+.64),(x,y-r-.82,G+1.28),.09,n=8)
        c.bar(c.flashed,(x,y-r-.82,G+1.25),(x,y-r-.82,G+1.35),.42,n=8)
    c.flush('RP1 manifold')

def turnout(c):
    """The outer camera is very close to the axis of the shared ESE drive.
    The pavement becomes a blind apron there, like the bays in L01 / L03,
    with a curved through lane passing outside the whole row of enclosures."""
    at,L=along(A,B)
    rng=random.Random(SEED+326)
    start,end=274.,392.
    prev=None
    for j in range(TURNOUT_BAYS+1):
        f=j/TURNOUT_BAYS
        t=start+(end-start)*f
        d=17.4*sin(f*pi)**2
        slope=17.4*pi/(end-start)*sin(tau*f)
        e=1./sqrt(1.+slope*slope)
        h=.192+.021*max(0.,(f-.68)/.32)
        row=[]
        for v,y in ((-5.8,-.013),(-3.84,.058),(-3.26,h-.026),(-3.12,h),(3.12,h),
                    (3.26,h-.026),(3.84,.058),(5.8,-.013)):
            if abs(v)>3.7:v+=rng.uniform(-.29,.29)
            row.append(at(t-v*slope*e,d+v*e,y))
        if prev:
            for i,m in enumerate((c.turf,c.turf,c.scuff,c.asphalt,c.scuff,c.turf,c.turf)):
                c.face(m,prev[i],row[i],row[i+1],prev[i+1])
        prev=row
    # Flared ends of the apron for access to the control boxes.
    for sign in (-1,1):
        t=333.+sign*9.
        c.face(c.patch,at(t-4.,-3.66,.18),at(t+4.,-3.66,.18),
               at(t+3.,2.,.18),at(t-3.,2.,.18))
    c.flush('Observation spur')

def metric_head(c,pt,j,m):
    """Box, sun hood, film door, cable loop and trunnions on a shared
    measuring camera. The central lens retains the PAD_CAMERA clearance."""
    side=1 if j%2 else -1
    d=5.*j
    hood=(.46,.21,.35,.13,.53)[j+2]
    shell=c.galv if j in (-1,2) else (c.door if j==-2 else c.lime)
    case=c.zinc if j in (-2,0,2) else c.iron
    c.bar(c.iron,pt(m-1.10,d,.54),pt(m+1.10,d,.54),1.78,.116)
    # Back of light trap, an overhanging painted sheet and side returns
    c.bar(case,pt(m+.43,d,2.074),pt(m+.899,d,2.074),.81,.47)
    c.bar(c.inside,pt(m+.897,d,2.1),pt(m+.932,d,2.1),.69,.36)
    c.bar(case,pt(m+.932,d,2.1),pt(m+.97,d,2.1),.48,.29)
    c.bar(c.iron,pt(m+.97,d+.165*side,2.045),pt(m+1.018,d+.165*side,2.045),.156,n=8)
    c.bar(shell,pt(m-.52-hood,d,2.399),pt(m+.72,d,2.399),1.39,.085)
    for sign in (-1.,1.):
        u=d+.63*sign
        c.bar(shell,pt(m-.52-hood,d+.652*sign,2.251),pt(m+.37,d+.652*sign,2.251),.082,.29)
        c.bar(c.zinc,pt(m-.24,u,.66),pt(m-.24,u,2.026),.12,.12)
        c.bar(c.iron,pt(m-.24,u,2.035),pt(m-.24,u+sign*.155,2.035),.304,n=10)
        c.bar(c.iron,pt(m-.83,u,.61),pt(m-.24,u,1.49),.09)
        c.bar(c.tar,pt(m+.46,u,.54),pt(m+.46,u,.684),.154,n=8)
    c.bar(c.inside,pt(m-.88-hood,d,2.27),pt(m-.74,d,2.19),.412,n=12)
    c.bar(c.tint,pt(m-.91-hood,d,2.273),pt(m-.88-hood,d,2.27),.308,n=12)
    c.bar(case,pt(m+.41,d-.44,1.),pt(m+.41,d+.44,1.),.32,.63)
    # Physical catenaries. The weatherproof connectors stay on the body.
    feed(c,'Umbilical to drive motor',pt(m+.97,d+.21*side,2.013),
        pt(m+1.39,d+side*.63,.834),.041,.118,c.tar,SEED+j)
    feed(c,'Pan motor',pt(m-.23,d+side*.73,1.94),
        pt(m+.44,d+.44*side,1.143),.029,.105,c.tar,SEED+j+1)
    c.bar(case,pt(m+1.39,d+.63*side,.50),pt(m+1.39,d+.63*side,.91),.29,.36)

def metric_sites(c):
    r=base.METRIC_RANGE
    for angle in base.METRIC_DEG:
        a=radians(angle)
        u,v=sin(a),cos(a)
        def pt(m,d,z):return m*u-d*v,m*v+d*u,G+z
        # Shared pole and targets. Slightly thicker bolted sleeves at the joins.
        c.bar(c.cast,pt(327.5,-7.8,-.04),pt(327.5,-7.8,.36),1.54)
        c.bar(c.zinc,pt(327.5,-7.8,.35),pt(327.5,-7.8,.76),.58,n=8)
        for z in (1.65,7.88,13.87,19.89,25.76):
            c.bar(c.iron,pt(327.5,-7.8,z),pt(327.5,-7.8,z+.14),.337,n=8)
        if angle!=120.:continue
        # Visible from both sides. Short cable tray behind the row, with
        # pull boxes and a small bank of service disconnects at one end.
        c.bar(c.iron,pt(r+1.5,-12.75,.6),pt(r+1.5,12.85,.6),.37,.21)
        c.bar(c.galv,pt(r+1.5,-12.75,.735),pt(r+1.5,12.85,.735),.41,.075)
        for j in range(-2,3):
            metric_head(c,pt,j,r)
        for j,d in enumerate((-12.37,-6.97,7.36,12.51)):
            h=(1.69,1.32,1.84,1.45)[j]
            c.bar(c.zinc,pt(r+1.13,d,.316),pt(r+1.13,d,.67),.68,.87)
            c.bar(c.door if j%2 else c.zinc,pt(r+1.13,d,.65),pt(r+1.13,d,h),.78,.98)
            c.bar(c.galv,pt(r+1.13,d,h),pt(r+1.13,d,h+.072),.9,1.11)
            c.bar(c.tar,pt(r+1.65,d-.22,h-.32),pt(r+1.65,d+.22,h-.32),.068,.18)
        for sign in (-1,1):
            for d in (-13.47,13.47):
                c.bar(c.iron,pt(r+3.63*sign,d,.29),pt(r+3.63*sign,d,1.27),.145,n=8)
                c.bar(c.safety,pt(r+3.63*sign,d,1.09),pt(r+3.63*sign,d,1.292),.151,n=8)
    c.flush('Metric station')

def roof_edges(c):
    """Only the two sunlit returns seen from across the tidal pool.
    Patch the exposed folds of flashing. A dark strip under the gutter
    carries all the way to the stained downpipe socket."""
    x,y=base.CABINS[4]
    rim=c.pigment('Old folded zinc','887860','544A41',1.3,3.,.012,.83,.14,.17)
    dull=c.pigment('Salt streaked grey','878677','655E55',1.12,2.3,.009,.75,.18,.21)
    # The portable building has an exterior service riser on its south
    # face. The knee at the bottom is hidden by plants across the pool.
    y0=y-11.5
    c.box(c.zinc,(x+3.06,y0-.18,G+2.51),(1.05,.34,1.11))
    c.box(c.door,(x+3.06,y0-.36,G+2.51),(.956,.1,.96))
    for u in (2.79,3.31):
        c.bar(c.zinc,(x+u,y0-.16,G+.29),(x+u,y0-.16,G+3.73),.117,n=8)
    c.box(c.iron,(x+2.28,y0-.12,G+3.43),(3.51,.14,.173))
    # A short louvred shade covers the hottest of the east windows.
    for j in (1,4):
        v=y-8.+j*3.
        for z in (.34,.52):
            c.box(dull,(x+4.257,v,G+2.5+z),(.147,1.24,.09))
    c.box(c.zinc,(x+4.37,y,G+3.83),(.16,23.43,.09))
    for u,l,k in ((-9.,4.23,rim),(-3.,2.28,c.iron),(6.9,4.16,dull)):
        c.box(k,(x+4.45,y+u,G+3.991),(.04,l,.174))
    # Along the visible azimuth hut, two replaced zinc sections, older
    # copper at the outlet, brackets at uneven spacing around a repair.
    x,y,z=base.ALIGN_CENTRE
    w,l,h=base.ALIGN_DIMS
    a=x+w/2
    e=z+h*.5
    c.box(c.zinc,(a+.433,y,e+.059),(.214,l+1.21,.12))
    for pos,len_,m in ((-5.41,1.94,rim),(-1.42,2.63,dull),(4.54,2.5,c.iron)):
        c.box(m,(a+.54,y+pos,e+.178),(.111,len_,.223))
    for j in (-5.58,-3.05,-.41,1.25,3.98,5.61):
        c.box(c.zinc,(a+.47,y+j,e+.103),(.259,.079,.266))
    # Plumb copper run on the wall away from the clear alignment slit.
    v=y-5.61
    c.bar(rim,(a+.25,v,G+5.76),(a+.263,v,e-.4),.154,n=8)
    c.bar(rim,(a+.263,v,e-.4),(a+.442,v,e-.04),.15,n=8)
    c.bar(rim,(a+.442,v,e-.04),(a+.442,v,e+.132),.266,n=8)
    for alt in (6.21,8.65):
        c.box(c.iron,(a+.171,v,G+alt),(.36,.26,.086))
    c.box(c.iron,(a+.096,y-3.07,G+5.91),(.198,1.34,.88))
    for j in range(4):
        c.box(c.zinc,(a+.243,y-3.07,G+5.68+.166*j),(.121,1.16,.079))
    # One upper shutter has been pulled further forward for the low sun.
    c.box(dull,(a+.365,y+.71,G+8.245),(.148,1.325,.37))
    # Weather hood and older ventilator seams against sky.
    c.box(rim,(x+2.61,y+2.93,e+1.10),(.206,2.32,.17))
    c.box(c.iron,(x+1.87,y+1.88,e+.815),(1.33,.134,.09))
    c.box(c.iron,(x-2.17,y-4.93,e+.46),(.37,.39,.49))
    c.box(dull,(x-2.17,y-4.93,e+.719),(.59,.56,.09))
    c.flush('Salt air repairs')

def corner_returns(c):
    """Splay the seam where the spoke meets the angled perimeter. The
    high points are just proud of the existing split run of pavement.
    Rounded sand shoulders reveal one repaired radius on the exit side."""
    at,length=along(A,B)
    for side,radius in ((1,10.5),(-1,8.4)):
        last=None
        # In the spoke axes the edge of the ring has a slight skew.
        # Road edge X-Y = sqrt(2)*SITE_R minus the ring half width.
        a,b,L=vec(A,B)
        def pt(back,d,z):
            t=((R-4.5)*sqrt(2.)-A[0]+A[1]+(a+b)*d)/(a-b)
            return at(t-back,d,z)
        for j in range(19):
            angle=j*pi/36.
            row=[]
            for dr,h in ((0.,.16),(radius-.36,.162),(radius,.152),
                         (radius+.64,.104),(radius+1.87,-.019)):
                # Interpolate from the inside corner to a tangent arc,
                # then continue the gravel fan into the grass.
                back=radius*(1.-cos(angle))*dr/radius
                cross=3.41+(1.-sin(angle))*dr
                row.append(pt(back-.14,side*cross,h))
            if last:
                for i,m in enumerate((c.road,c.scuff,c.crust,c.shell)):
                    quad=[last[i],row[i],row[i+1],last[i+1]]
                    if i==0:quad=quad[1:]
                    c.face(m,*(quad if side<0 else quad[::-1]))
            last=row
    c.flush('Corner returns')

def apron_edges(c):
    """The measured cameras have a common foundation. Darken the free
    edge and catch a little light along their access risers. Keep the
    space in front of every lens clear."""
    angle=radians(120.)
    u,v=sin(angle),cos(angle)
    def pt(m,d,z):
        return m*u-d*v,m*v+d*u,G+z
    r=base.METRIC_RANGE
    for d in (-1.,1.):
        c.bar(c.crust,pt(r-5.01,14.*d,.145),pt(r+5.05,14.*d,.145),.18,.33)
        c.bar(c.iron,pt(r-5.06,14.*d,.316),pt(r+5.06,14.*d,.316),.17,.066)
    for j in range(7):
        left=j*4.-14.
        m=c.crust if j not in (0,3,4) else c.scuff
        c.bar(m,pt(r-5.08,left,.091),pt(r-5.08,left+3.975,.091),.26,.214)
        c.bar(c.zinc,pt(r-5.,left+.012,.206),pt(r-5.,left+3.973,.206),.167,.074)
    # Two service runs behind the tripods, an access point clear of the
    # apron, and short battered corner guards at the edge of the grass.
    for d in (-13.22,-5.,7.5):
        c.bar(c.iron,pt(r+2.92,d,.331),pt(r+2.92,d,1.3),.147,n=8)
        c.bar(c.iron,pt(r+2.,d,1.275),pt(r+2.92,d,1.275),.151,n=8)
        c.bar(c.iron,pt(r+2.,d,1.275),pt(r+2.,d,.33),.149,n=8)
    for d,m in ((-11.,c.zinc),(5.38,c.iron)):
        c.bar(m,pt(r+3.67,d,.416),pt(r+3.67,d+3.,.416),1.19,.182)
        c.bar(c.galv,pt(r+3.67,d-.02,.514),pt(r+3.67,d+3.01,.514),1.238,.09)
    for i,(m,d) in enumerate(((r+3.1,-18.1),(r-3.,-16.5))):
        c.bar(c.crust,pt(m-1.26,d,.066),pt(m+1.21,d,.066),1.97,.18)
        c.bar(c.zinc,pt(m-.85,d,.219),pt(m+.78,d,.219),1.26,.13)
        c.bar(c.scuff if i else c.iron,pt(m-.66,d,.328),pt(m+.64,d,.328),1.13,.092)
    c.flush('Station access')


def build():
    c=Cape()
    materials(c)
    eastern_lawns(c)
    shoulders(c)
    drainage(c)
    land=Terrain()
    barrier(c,land)
    scrub_dunes(c,land)
    outfalls(c)
    pipe_spurs(c)
    cabin_stock(c)
    cabins(c)
    alignment(c)
    outer_fence(c,land)
    crown_pavement(c)
    near_drain(c)
    low_banks(c)
    service_pit(c)
    cable_walk(c)
    service_turns(c)
    valve_rack(c)
    turnout(c)
    metric_sites(c)
    apron_edges(c)
    corner_returns(c)
    roof_edges(c)
    sphere_access(c)
    rp_manifold(c)
    pond_edges(c)
    clearance=Paved(c)
    regrowth(c,clearance)
    moving_rushes(c,clearance)
    western_bank(c,land)
    land.dress_marsh(c)
    c.finish()
