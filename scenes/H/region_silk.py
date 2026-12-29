"""H – riven cirrostratus below 001, heights in m, plan in km.

One curved archipelago. The SW plan looks down bearing 218, across to 308.
It is laid out at H145 (the opening in S2). The west plan looks down 274 at
H575. Increasing v is range and u runs to screen right.

The plan controls where light gets through. At assembly the ice_integral
routine samples the column, including absorption through nearby folds. It
bakes four coefficients to one packed non-colour map. Both direct light
and sky response are shaded at render time on thin curved meshes. The
five main falls drift a little more slowly in the wind. Loose wisps shed
by the split crests follow nineteen local currents on the way down.
No render-time Python, volume, camera changes, global light or shadow added.
"""
import math
import numpy as np
import bpy
from mathutils import Vector
import base
import shared


# (plan name, bearing, survey frame, u bounds, v bounds, cell counts,
#  mean lift in m, wind perturbation in m/s, seed)
PLANS = (
    ('Reach',218,145,(-44,40),(80,120),(305,79), 78,(2.8,-1.7),736),
    ('Fold',218,145,(-36,31),(54,85),(183,81),-76,(-2.4,1.8),221),
    ('Tear',218,145,(-5,22),(35,58),(214,124),39,(1.4,.6),444),
    ('Wake',274,575,(-13,17),(38,79),(146,87),-35,(-1.2,-.9),578),
)

# Seven tongues with three open paths between them. Looking SW, Fold parts
# around the nose and Reach catches more air above the fin. The near side
# of Fold stays separate from Tear to leave dust visible below the aircraft.
# To move an opening change these shapes in km or the erosion in outline().
# Centre u,v, half-length, half-width, slope, bow in km, optical weight.
TONGUES = {
    'Reach': [(-29,96,25,7.7,-.28,-2,.68),
              (22,109.6,24,10.4,.57,-2.4,1.04)],
    'Fold': [(-28,70,20,6.6,.48,-2,.69),
             (28,72,12,4.6,-.49,.7,.65)],
    'Tear': [(13,48.45,13.2,5.6,.73,-1.64,.96),
             (14,42,9,2.5,.52,-.4,.62)],
    'Wake': [(2,51,16,7.3,-.81,-3,.91)],
}

# Smaller, free streamers on either side of the clear channel, a western
# fragment scoured away from the main sheet. Four elongated rifts.
WISPS = {
    'Reach':[(1,111.25,10.8,4.2,-.42,1.16,.43)],
    'Fold':[(-17,78,11,1.9,.37,-.5,.5)],
    'Wake':[(-2,65,13,4.6,-.6,.9,.59)],
}
SLITS = {
    'Reach':[(-22,96,10,1.7,-.25,.8,1.),(15.3,105.9,11.7,2.44,-.37,.82,1.)],
    'Tear':[(11.5,47,5.7,1.36,.59,.44,.89)],
    'Wake':[(3,49,8.4,2.15,-.73,-.1,.94)],
}
# Three folded edges with eroding hems. Two have converging wave trains.
FOLDED = {('Reach',1),('Fold',0),('Tear',0)}
RIPPLES = {'Reach':(21,104,12,7,.24,3.1),'Tear':(7,45,6,5,.57,1.65)}

# Main controls common to all four fields.
GAIN_KEYS = ((0,.79),(56,.85),(113,.98),(168,1.12),(225,1.17),
             (281,1.21),(420,1.30),(530,1.38),(615,1.54),(840,1.71))
WEST_KEYS = ((0,.48),(48,.71),(98,.98),(168,1.26),(225,1.38),(420,1.45),(615,1.57),(840,1.65))
COVER = {'Reach':.83,'Fold':.65,'Tear':.91,'Wake':.38}
FLOW = {'Reach':.28,'Fold':-.26,'Tear':.44,'Wake':-.74}
# Slope at the ripple centre, quadratic bend, transverse texture scale.
# The upper sheet stretches obliquely. The crystals just below turn toward
# the slower crosswind, most visible at the near end of Tear.
COMB = {'Tear':(.87,-.022,.37), 'Reach':(.41,.006,.21),
        'Fold':(.28,.008,.27), 'Wake':(-.74,.009,.30)}


# Thin-ice transport. At build time integrate the optical thickness along a
# grazing path through an irregular layer of ice crystals. Retain 4 scalars:
# access to overhead light, access to the low western sky, back height, opacity.
# The render sees only the sparse curved mesh and these four coefficients.
BAKE = {'Reach':(1664,251), 'Fold':(1024,188), 'Tear':(1344,352), 'Wake':(704,192)}
# Double the transverse resolution for the two exposed sheets. The
# underlighting varies much more slowly than the texture of the tops.
SKIN = dict(BAKE, Reach=(3327,376), Fold=(2047,286))
STEPS = 32
ICE_BANDS = ( # wavelength across / along / vertically in km, amplitude
    (2.40,1.02,.69,.63), (1.08,.66,.43,.46), (.45,.38,.26,.37),
    (.21,.20,.15,.30), (.091,.12,.085,.23), (.047,.083,.062,.16),
)
SHEARED_BANDS = (
    (2.82,.84,.69,.64), (1.61,.50,.36,.51), (.92,.29,.20,.38),
    (.37,.20,.14,.33), (.14,.12,.094,.21), (.073,.083,.061,.17),
)


# Five fall streaks below the folded edges in the same plan coordinates.
# Each row gives head u,v to the west of the fold, run to the east,
# width, mean lean, amount of curl, relative optical depth.
STREAKS = {
    'Reach':((25.4,110.,14.7,3.31,.48,2.8,.69),
             (37.,107.4,19.,3.4,.26,-1.7,1.)),
    'Fold':((-13.,76.,14.7,3.1,.43,1.3,.56),),
    'Tear':((8.5,48.1,10.3,1.86,.52,1.33,1.),
            (17.,50.,13.,2.91,.46,-3.8,1.0)),
}
STREAK_MESH = {
    'Reach':((1.,40.),(88.,117.),(204,69)),
    'Fold':((-33.,-9.),(60.,82.),(75,43)),
    'Tear':((-4.,21.),(37.,55.),(172,92)),
}


def sat(x):
    return np.clip(x,0.,1.)


def smooth(x):
    t = sat(x)
    return t*t*(3.-2.*t)


def noise(u,v,s,support=None):
    """Smooth value field with a new lattice per octave, normalised to RMS ~1."""
    rng = np.random.default_rng(s)
    x,y = np.floor(u),np.floor(v)
    fx,fy = smooth(u-x),smooth(v-y)
    # Different mesh patches can share one lattice by supplying the
    # coordinates of the four corners of the enclosing system.
    su,sv=(x,y) if support is None else np.floor(support)
    i,j=(x-su.min()).astype(int),(y-sv.min()).astype(int)
    grid=rng.standard_normal((int(su.max()-su.min())+2,int(sv.max()-sv.min())+2))
    return 1.33*((grid[i,j]*(1.-fx)+grid[i+1,j]*fx)*(1.-fy)
                +(grid[i,j+1]*(1.-fx)+grid[i+1,j+1]*fx)*fy)


def shear(u,v,s):
    """Advect the rifts, wave crests and loose ends together."""
    a,b = .81*u+.59*v,.81*v-.59*u
    x = u + 1.31*noise(a/8.3,b/6.7,s)+.39*noise(u/3.3,v/3.8,s+1)
    y = v + 1.14*noise(u/10.3,v/7.4,s+2)+.46*noise(a/3.4,b/4.1,s+3)
    y += .15*noise((u+.33*v)/1.94,(v-.33*u)/1.5,s+4)
    x += .24*noise((v+.19*u)/2.4,(u-.19*v)/1.65,s+5)
    y += .45*noise((u-.45*v)/2.1,(v+.45*u)/2.7,s+6)
    return x,y


def plume(x,y,uc,vc,lu,lv,slope,bow,weight):
    q=(x-uc)/lu
    d=(y-vc-(x-uc)*slope-bow*q*q)/lv
    w=1.-.29*q
    return weight*np.exp(-1.3*(q*q*q*q+(d*w)**2))


def outline(name,x,y,s):
    """Broad ice water path, openings, three torn hems and darker underfolds."""
    mass,fold = 0.,np.zeros_like(x)
    for index,args in enumerate(TONGUES[name]):
        a=plume(x,y,*args)
        mass=mass+a
        if (name,index) in FOLDED:
            # A narrow folded edge with a hollow on its sunward side.
            uc,vc,lu,lv,slope,bow,w=args
            k=(y-vc-(x-uc)*slope-bow*((x-uc)/lu)**2)/lv
            fold=fold+a*(.84*np.exp(-((k-.47)/.26)**2)-.80*np.exp(-((k+.32)/.29)**2))
    for args in WISPS.get(name,()):
        mass=mass+plume(x,y,*args)
    for args in SLITS.get(name,()):
        mass=mass*(1.-plume(x,y,*args))
    if name in RIPPLES:
        xc,yc,w,h,slope,step=RIPPLES[name]
        phase=(y-yc-slope*(x-xc))*math.tau/step*(1.+.026*(x-xc))
        ripple=np.sin(phase)*np.exp(-((x-xc)/w)**2-((y-yc)/h)**2)
        mass*=1.+.49*ripple
        fold+=.35*mass*ripple
    cross = y-FLOW[name]*x
    # Countercurrents pull streaks out of the back and unpick the edge.
    big = noise((x+.49*y)/7.2,(y-.49*x)/4.1,s+10)
    wind = noise((x+.21*y)/5.2,cross/1.98,s+11)
    fine = noise((x-.54*y)/1.86,(y+.54*x)/2.03,s+12)
    density = mass*(.96+.14*big+.24*wind+.17*fine)+.21*fold
    if name=='Reach':
        # A ragged hem in front of the higher sunlit bank.
        density*=.11+.89*smooth((119.-y+1.9*big+.9*wind)/6.4)
        # Bay between the main sweep and the middle strands.
        density*=.22+.78*smooth((y-91.-4.*np.exp(-((x-14.)/11.)**2))/7.)
        # Open the strip unevenly below the western bank.
        density*=1.-.92*plume(x,y,13.5,108.,4.28,9.2,-.21,.83,1.)
        # Scour the western rim. Far side breaks first, leaving the
        # darker hollow hanging free under the bright lip in S1.
        lip=np.exp(-((x-28.+.36*(y-107.)+.52*wind)/2.07)**2)
        density*=1.-.96*lip*smooth((y-100.-.84*big)/6.)
        # A cross-gust strips the lit back before it reaches that hollow.
        notch=np.exp(-((x-24.4+.36*(y-108.)+.26*fine)/1.61)**2)
        density*=1.-.95*notch*smooth((y-100.-.65*wind)/5.)
        # A roll lifts out of the western lip. The gap closes on the
        # near side, leaving a little blue ice visible through the rift.
        cut=plume(x-.43*wind,y+.79*fine,19.16,110.5,1.6,6.85,-1.1,-.28,.98)
        density*=1.-.91*cut
        density*=1.-plume(x+.31*big,y+.43*fine,20.5,104.,4.4,2.92,.58,.46,.63)
        density*=1.-plume(x+.46*wind,y,2.2,99.,2.7,7.6,.46,.3,.81)
        # The inner fold tears away here. Keep an opening above the fin as
        # the lens gains its last few metres on the aircraft.
        breach=np.exp(-((x-11.4+.93*wind+.31*big)/5.6)**2)
        density*=1.-.96*breach*smooth((111.7-y+.73*wind)/9.4)
    if name=='Tear':
        density*=1.-.64*plume(x,y,9.2,48.,2.33,4.7,.51,.26,1.)
        # Stretched edge of the lower slit folds back on itself.
        hook=plume(x-.45*wind,y,6.75,46.77,2.23,1.28,.69,-.53,1.)
        density*=1.-.62*hook
        # Parts of the rolled back are split lengthways, with an offset
        # nick where the fold turns upwind.
        nick=np.exp(-((x-13.34+.4*(y-50.)-.39*fine+.18*big)/.8)**2)
        density*=1.-.86*nick*smooth((y-46.9-.36*wind)/2.85)
        split=plume(x,y+.34*fine-.3*wind,5.36,46.75,2.47,.63,.52,-.33,.80)
        density*=1.-split
    return np.maximum(density,0.),fold,big,wind


def structure(name,u,v,seed):
    """Match the wind lattice at the vertices and at the optical samples.

    Use the same precision at each resolution. A small rounding error at
    the boundary of an octave can put that whole lattice one cell out.
    """
    xu,yv=shear(u.astype('f',copy=False),v.astype('f',copy=False),seed)
    xu,yv=xu.astype('f'),yv.astype('f')
    return (xu,yv)+tuple(q.astype('f') for q in outline(name,xu,yv,seed))


def light_field(name,x,y,fold,big,wind,back):
    """Ice seen from above receives a diffuse blue dome, an uneven warm
    shoulder at grazing incidence from the W and filtered direct light.
    Feather the shoulder towards the near edge where the path to the rim
    runs under other strands. Keep the lower face in weak blue sky."""
    az = np.degrees(np.arctan2(x,y))%360.
    west=smooth((az-205.)/30.)
    depth=smooth((np.hypot(x,y)-50000.)/67000.)
    lifted = sat(.395+.46*fold+.115*big+.145*wind+.55*back)
    sun=(.063+.131*lifted)*(.74+.26*west)*(.99-.12*depth)
    horizon=(.006+.033*lifted)*west*(.47+depth)*(.72+.42*back)
    skylight=(.010+.023*lifted)*(.73+.46*west)*(1.17-.24*depth)
    cool=skylight[...,None]*np.array([.76,.93,1.32])
    warm=horizon[...,None]*np.array([1.32,.77,.48])
    if name in ('Reach','Fold','Wake'):
        # Copper from the low sky only reaches the raised and open parts.
        # Even the easternmost ice sees some of it through the holes.
        sky_gap=smooth(.41+.31*big-.18*wind+.26*back+.41*fold)
        spill=(.0022+.014*sky_gap)*(.41+.59*depth)*(.52+.48*lifted)
        cool*=np.array([.99,.99,1.02])
        warm*=.74
        warm+=spill[...,None]*np.array([1.24,.63,.36])
        if name=='Reach':
            # Away from the bank the eclipse has a long reach. The
            # western shoulder sees much more sky through the broken ice.
            warm*=(.65+.39*west)[...,None]
            cool*=(1.08-.13*west)[...,None]
        if name=='Fold':
            warm+=np.array([.013,.006,.002])*(sky_gap*sky_gap)[...,None]
        if name=='Wake':
            warm*=.61
    # On a near sheet much of the lower hemisphere is the dusty plain.
    # The upper folds see the rising western light through narrow breaks.
    # Use the slant transport in the shader to separate these two returns.
    ground=(1.-depth)*(.36+.64*west) if name=='Tear' else np.zeros_like(depth)
    if name=='Tear':
        opening=smooth(.27+back*.59+.64*fold+.48*wind-.37*big)
        warm*=1.+(1.64*opening*west)[...,None]
        cool*=np.array([.97,.96,.91])
    return np.concatenate((cool,sun[...,None]),-1),warm,ground


def crosswind(name,u,v,wind,detail,lower=False):
    """Distance across curved fall streaks in the moving sheet, in km.
    The curvature changes along the sheet and opens up towards the ends."""
    slope,bow,_=COMB[name]
    p=u-RIPPLES.get(name,(0.,))[0]
    if lower:
        slope-=.39
        bow*=-.51
    return v-p*(slope+bow*p)+.49*wind+.17*detail


def eddies(x,y,seed,swept=None):
    """Trilinear flow, blended between two adjacent surfaces for each scale."""
    rng=np.random.default_rng(seed)
    for i,(sx,sy,dz,amp) in enumerate(ICE_BANDS if swept is None else SHEARED_BANDS):
        if swept is not None and i<4:
            # Stretched crystals in the gust, then short broken eddies
            # at angles to those strings. Cross two directions of shear.
            a,b=x+.29*y,swept+(x*.22 if i%2 else -.04*y)
        else:
            a,b=(.8*x+.6*y,-.6*x+.8*y) if i%2 else (.908*x+.42*y,-.42*x+.908*y)
        xx,yy=a/sx,b/sy
        xx-=xx.min()
        yy-=yy.min()
        ii,jj=xx.astype('i'),yy.astype('i')
        stride=ii.max()+2
        j=ii+jj*stride
        fu,fv=smooth(xx-ii.astype('f')),smooth(yy-jj.astype('f'))
        def layer(stride=stride,j=j,fu=fu,fv=fv,ny=jj.max()+2,amp=amp):
            grid=rng.standard_normal(ny*stride,dtype='f')
            l=grid[j]*(1.-fu)+grid[j+1]*fu
            h=grid[j+stride]*(1.-fu)+grid[j+stride+1]*fu
            return amp*1.47*(l+(h-l)*fv)
        # Each yielded octave retains only the two slices bracketing it.
        slices=[0,None,None]
        def octave(distance,layer=layer,dz=dz,k0=rng.uniform(),cache=slices):
            k=distance/dz+k0
            if cache[1] is None:
                cache[1]=layer()
                cache[2]=layer()
            while k>=cache[0]+1.:
                cache[0]+=1
                cache[1],cache[2]=cache[2],layer()
            return cache[1]+smooth(k-cache[0])*(cache[2]-cache[1])
        yield octave


def projection(coords,relative_height):
    """Indices into a plane at that height, for the slant integration."""
    width=len(coords)
    t=(coords*(1.-relative_height)-coords[0])*((width-1)/(coords[-1]-coords[0]))
    t=np.clip(t,0.,width-1.0001)
    i=t.astype('i')
    return i,t-i.astype('f')


def project(x,y,s):
    """Separable bilinear samples, one per column of the thin layer."""
    i,f=x
    j,g=y
    v=s[j,:]*(1.-g[:,None])+s[j+1,:]*g[:,None]
    return v[:,i]*(1.-f)+v[:,i+1]*f


# Columns with almost no ice along the slant path. A few split the lip
# all the way through. The short, fine ones only open on one side.
# Centre in the original survey, half run along v, width, du/dv, curl.
GUSTS = {
    'Reach': (
        (-30.8,98.,8.2,2.1,-.69, 1.2),
        (-22.9,101.,6.1,1.1,-.43,-.5),
        (-16.6,97.,6.8,2.4,.29,1.3),
        (-9.1,96.,5.7,1.50,.33,-1.7),
        (-4.4,111.3,4.,1.2,-.28,.43),
        (1.7,108.4,5.7,1.05,.53,1.35),
        (7.6,103.7,6.7,1.56,-.26,-.99),
        (18.5,112.2,6.,1.47,.64,.58),
        (30.9,111.4,5.6,2.7,.63,-.84)),
    'Fold': (
        (-22.3,74.3,5.7,2.17,.05,-1.7),
        (-15.1,78.,5.4,1.29,-.82,-1.06),
        (-8.3,80.5,4.1,1.38,.35,-.73),
        (19.5,77.,5.1,2.50,-.41,1.52)),
    'Wake': (
        (-2.9,70.,4.9,1.5,.41,1.01),
        (-.4,64.,5.7,.93,-.19,1.05),
        (1.85,67.,4.9,1.8,-.78,-.5),
        (3.8,63.,3.1,1.11,.91,-.57),
        (5.15,64.,6.3,2.6,.41,-1.12),
        (7.68,59.,4.2,1.7,.22,-1.4))
}

# The narrower fissures tend to spread in the lee of a larger one.
SHIVERS = {
    'Reach': ((-29.9,99.),(-23.6,102.),(-16.1,96.),(-14.,100.),
              (-10.8,98.),(-8.3,96.),(-6.,95.2),(-4.,112.),(-3.,113.3),
              (-.3,111.),(.62,109.8),(3.8,108.),(5.8,104.),(6.5,103.),
              (8.,108.),(9.34,109.1),(17.,111.),(20.,108.),(32.,111.)),
    'Fold': ((-24.,76.),(-18.,79.),(-13.,76.),(-10.,80.),(-8.9,82.),
             (-7.2,81.),(-5.,80.)),
}


# Narrow rolls on the windward lip. Parameters are measured in plan km,
# except for the lift at the crown, in metres. The retreating side is in
# skylight. A shallow, interrupted crease catches light on the opposite
# side. The ridges sit within the footprint of the original cloud.
CRESTS = {
    'Reach': ((-25.4,101.,5.5,1.9,-1.31,.45,116.),
              (-9.,96.4,3.2,2.1,.60,-1.7,90.),
              (-1.8,111.2,3.82,2.3,-.76,1.3,88.),
              (7.95,105.9,3.6,2.73,1.66,-2.38,122.),
              (20.9,109.6,2.8,2.2,-1.4,1.8,120.),
              (30.5,113.4,5.12,2.1,.87,-1.,82.)),
    'Fold': ((-19.,75.,5.1,2.6,-.48,1.06,147.),
             (-10.5,79.1,4.76,2.5,.84,-1.7,125.),
             (19.,76.,2.48,2.39,-1.19,-2.1,94.)),
}


def ridges(name,u,v,drift=0.):
    z=np.zeros_like(u)
    rim=np.zeros_like(u)
    for x0,y0,l,w,m,bow,peak in CRESTS.get(name,()):
        # Work in a short part of the formation. The roll follows the
        # existing erosion, with no new noise lattice.
        keep=np.s_[:,np.searchsorted(u[0],x0-2.5*l):np.searchsorted(u[0],x0+2.5*l)]
        du=u[keep]-x0
        p=du/l
        t=(v[keep]-y0-m*du-bow*p*p)/w
        width=(1.+.22*np.tanh(p))
        env=np.exp(-p**4)
        z[keep]+=peak*env*np.exp(-(t/width)**2)
        if np.ndim(drift):
            # The raised back gives way to clear air at one end.
            # The lower, cooler portion falls in shade.
            d=(t+.42*drift[keep])/width
            rim[keep]+=env*(np.exp(-((d-.36)/.52)**2)-.76*np.exp(-((d+.45)/.62)**2))
    return z,rim


def unravel(plan,u,v,light):
    """Last shear across the tops. Preserve the slant integration in
    unbroken areas. In an opening, attenuate the column and each of its
    premultiplied returns together. Low light reaches the opposite wall.
    Coordinates fixed to each travelling sheet throughout both shots.
    """
    name,_,_,xr,yr,_,_,_,seed=plan
    if name not in GUSTS:
        return light
    def turbulence(a,b,i):
        return noise(a,b,seed+500+i).astype('f')
    shear=turbulence((u-.32*v)/2.9,(v+.32*u)/5.2,0)
    curls=turbulence((u+.67*v)/1.38,(v-.67*u)/1.57,1)
    small=turbulence((u-.03*v)/.31,(v+.03*u)/.81,2)
    lint=turbulence((u-.33*v)/.21,(v+.33*u)/.37,3)
    cross=.23*shear+.108*curls+.061*small+.031*lint
    drift=.62*shear+.46*curls+.16*small+.094*lint
    x=u+cross
    y=v+drift
    mask=np.ones_like(u)
    rand=np.random.default_rng(438+seed)
    gashes=list(GUSTS[name])
    for uc,vc in SHIVERS.get(name,()):
        gashes.append((uc,vc,rand.uniform(1.,3.9),rand.uniform(.10,.39),
                       rand.uniform(-.89,.64),rand.uniform(-.57,.48)))
    # Limit work to the neighbourhood of each hollow.
    for uc,vc,run,width,rake,hook in gashes:
        dx=width*1.55+run*abs(rake)+abs(hook)+1.7
        a,b=np.searchsorted(u[0],(uc-dx,uc+dx))
        region=np.s_[:,a:b]
        span=width*(.94+.25*np.tanh(shear[region]+.8*curls[region]))
        # At the narrow end of a rift the slant ray sees a changing
        # mixture of open air and frost over the next few hundred metres.
        # Reduce the depth shear locally and let clumps bridge that gap.
        if width<.45:
            t=(v[region]-vc+.38*drift[region])/run
            across=x[region]-uc-t*(rake*run+hook*t)
            edge=(1.39*across/span)**2+t**4
            thinning=.46+.41*np.tanh(.71+.68*small[region]-.61*lint[region])
            mask[region]*=1.-thinning*np.exp(-edge*1.49)
        else:
            t=(y[region]-vc)/run
            across=x[region]-uc-t*(rake*run+hook*t)
            edge=(2.*across/span)**2+t**4
            mask[region]*=1.-.94*smooth((1.83-edge)/1.60)
    # Interference between competing streams, at an angle to the main
    # body. Strong shear stretches the little curls on a sloping front.
    a=x-.24*y+.21*shear
    b=y+.86*x-.35*curls
    rolls=turbulence(a/.74,b/1.91,4)
    strands=turbulence((a+.53*b)/.59,(b-.37*a)/1.2,5)
    undercut=turbulence(a/2.3,b/5.7,6)
    tide=.60*rolls+.40*strands+.38*small+.28*lint
    # At this range a 50 m clump spans about six pixels across and
    # less than one along the line of sight. Each rise in the ice
    # has a lit crown and a shaded lee.
    c=u+.058*curls+.036*small+.013*lint
    e=v+.18*shear+.14*curls+.19*small+.085*lint
    pile=turbulence((c+.18*e)/.213,(e-.18*c)/.56,7)
    whisker=turbulence((c-.081*e+.042*pile)/.099,(e+.081*c)/.47,8)
    tooth=turbulence((c+.36*e-.027*pile)/.114,(e-.36*c)/.35,9)
    frost=.47*pile+.31*whisker+.26*tooth
    thickness=light[...,3]
    # A homogeneous sheet has no sharp boundary. Narrow windows between
    # bunched crystals expose the plain even inside an otherwise dense fold.
    _,lip=ridges(name,u,v,drift)
    stress=.60*shear+.47*undercut+.64*tide+.29*lip
    mod=1.+.39*np.tanh(stress)+.24*np.tanh(1.6*tide)
    mod*=.18+.82*smooth((stress+1.92+.42*thickness)/1.42)
    # In the open weave, group the frost in patches with a few
    # pinholes going all the way through the thinnest sections.
    mod*=1.+.24*np.tanh(1.2*frost)
    mod*=.32+.68*smooth(1.16+.63*frost+.19*strands+.25*thickness)
    mod=np.minimum(mod,.996/np.maximum(thickness,.001))
    light*=(mod*mask)[...,None]
    # Back and sheltered underside of the fold. Difference the projected
    # optical path in the direction of the warm window in the western sky.
    # The smaller baseline follows the narrow, ragged openings.
    def slope(du,dv):
        i=max(1,round(du*(u.shape[1]-1)/(xr[1]-xr[0])))
        k=max(1,round(dv*(u.shape[0]-1)/(yr[1]-yr[0])))
        p=np.pad(thickness,((k,k),(i,i)),mode='edge')
        return p[:-2*k,:-2*i]-p[2*k:,2*i:]
    exposure=np.tanh(slope(.16,.67)*1.14+slope(.06,.29)*1.40+.54*frost)
    shadow=smooth((undercut+.42*rolls+.44)/1.62)
    light[...,2]*=(.90+.26*shadow+.29*exposure+.11*frost)
    light[...,1]*=np.maximum(.16,.67+.44*shadow+.51*exposure+.19*frost)
    light[...,1]+=thickness*.24*np.maximum(0.,exposure)
    light[...,1]*=1.+.48*lip
    light[...,2]*=1.+.23*lip
    light[...,2]=np.minimum(thickness*.91,light[...,2])
    light[...,1]=np.minimum(thickness,light[...,1])
    return light


def ice_integral(plan):
    name,_,_,xlim,ylim,_,lift,_,seed=plan
    w,h=BAKE[name]
    us=np.linspace(*xlim,w,dtype='f')
    vs=np.linspace(*ylim,h,dtype='f')
    u,v=np.meshgrid(us,vs)
    # Change the smaller eddies down through the depth. Let even the thin
    # outer fringe survive.
    xu,yv,deep,fold,big,gust=structure(name,u,v,seed)
    stretch=noise((u+.58*v)/.84,(v-.58*u)/.63,seed+69).astype('f')
    xu=.73*u+.27*xu+.108*stretch
    yv=.75*v+.25*yv+.13*noise((u+.69*v)/.71,(v-.69*u)/.84,seed+70).astype('f')
    swept=None
    if name=='Tear':
        swept=crosswind(name,u,v,gust,stretch)
    octaves=list(eddies(xu,yv,seed+130,swept))
    # Depth of a coherent sheet, denser on the backs.
    centre=.055*np.tanh(.87*gust+.37*stretch+.24*big)+.068*fold
    height=.086+.072*deep**.56
    if swept is not None:
        # Thin flanks transmit the dark ground between filaments.
        height*=.49+.37*smooth(deep)
    content=1.99*deep-1.21+.35*fold
    # Height of the observer above the tangent at the middle of the
    # chart. Earth's curvature shortens this by nearly 800 m at Reach.
    centre_r=1000.*math.hypot(sum(xlim)*.5,sum(ylim)*.5)
    clearance=(abs(base.SILK_Z)-base.sag(centre_r)-lift)*.001
    slope=np.sqrt(1.+(u*u+v*v)/clearance**2)
    sun=np.zeros_like(u)
    path=np.ones_like(u)
    light=np.zeros((h,w,4),'f')
    dz=.60/STEPS
    # Sweep in light from the low bright sky over the western rim,
    # entering the top of the cloud about four degrees above horizontal.
    # Backtrace one short step through the preceding stratum. On the far
    # side of a fold the blocked solid angle dwindles with distance.
    step_u,step_v=7.7*dz,10.2*dz
    i=max(1,round(step_u*(w-1)/(xlim[1]-xlim[0])))
    k=max(1,round(step_v*(h-1)/(ylim[1]-ylim[0])))
    ds=math.hypot(dz,step_u,step_v)
    tau=np.zeros_like(u)
    shadow=np.zeros_like(u)
    for j in range(STEPS):
        height_z=.30-(j+.5)*dz
        n=sum(f(j*dz) for f in octaves)
        rho=smooth((n+content-((height_z-centre)/height)**2+1.)*.62)
        rho*=2.38*sat(deep*1.85)
        sun+=rho*(dz*.5)
        shadow[:-k,:-i]=tau[k:,i:]
        q=.925*shadow+rho*(.5*ds)
        tau=q+rho*(.5*ds)
        a,b=projection(us,height_z/clearance),projection(vs,height_z/clearance)
        ice=project(a,b,rho)
        fraction=path*(-np.expm1(-dz*ice*slope))
        path-=fraction
        light[...,0]+=fraction*project(a,b,np.exp(-sun*1.51))
        light[...,1]+=fraction*project(a,b,.075+.925*np.exp(-q*2.20))
        light[...,2]+=fraction*(.5+height_z/.72)
        sun+=rho*(dz*.5)
    light[...,3]=1.-path
    if swept is not None:
        # A little more separation at the scale of an exposed curl. The
        # local slope toward the bright horizon is sampled across 170 m.
        # Compare columns on both sides to avoid lighting empty air.
        du=max(1,round(.054*(w-1)/(xlim[1]-xlim[0])))
        dv=max(1,round(.073*(h-1)/(ylim[1]-ylim[0])))
        cover=np.pad(light[...,3],((dv,dv),(du,du)),mode='edge')
        relief=cover[:-2*dv,:-2*du]-cover[2*dv:,2*du:]
        light[...,1]*=1.+.48*np.tanh(relief*4.1)
    if SKIN[name]!=BAKE[name]:
        # Interpolate radiance together with the extinction it came from.
        w1,h1=SKIN[name]
        index=np.linspace(0,h-1,h1,dtype='f')
        j=np.minimum(index.astype(int),h-2)
        g=(index-j).astype('f')[:,None,None]
        p=light[j]*(1.-g)+light[j+1]*g
        light=np.empty((h1,w1,4),'f')
        light[:,::2]=p
        light[:,1::2]=.5*(p[:,:-1]+p[:,1:])
        u,v=np.meshgrid(np.linspace(*xlim,w1,dtype='f'),
                        np.linspace(*ylim,h1,dtype='f'))
    return sat(unravel(plan,u,v,light))


def coefficients():
    """Pack a single generated, linear four-channel data texture."""
    width=max(w for w,h in SKIN.values())+2
    height=sum(h+2 for w,h in SKIN.values())
    atlas=np.zeros((height,width,4),'f')
    offsets={}
    y=1
    for plan in PLANS:
        name=plan[0]
        w,h=SKIN[name]
        plane=ice_integral(plan)
        atlas[y:h+y,1:w+1]=plane
        # Remove empty parts of each sheet. Include the interpolation
        # margin on both sides of the texels that contain any crystals.
        nu,nv=plan[5]
        j,i=np.nonzero(plane[...,3]>.0005)
        mask=np.zeros((nv+1,nu+1),bool)
        mask[np.rint(j*nv/(h-1)).astype(int),np.rint(i*nu/(w-1)).astype(int)]=True
        m=np.pad(mask,1)
        keep=np.logical_or.reduce([m[j:j+nv+1,i:i+nu+1] for i in range(3) for j in range(3)])
        offsets[name]=(1.5/width,(y+.5)/height,(w-1)/width,(h-1)/height,keep)
        y+=h+2
    data=bpy.data.images.new('SILK_Transport',width,height,alpha=True,
                             float_buffer=False,is_data=True)
    data.alpha_mode='CHANNEL_PACKED'
    data.colorspace_settings.name='Non-Color'
    data.pixels.foreach_set(atlas.ravel())
    data.update()
    data.pack()
    return data,offsets


def shader(data):
    """Source functions under common filtered Sun and dim extended sky."""
    g=shared._Graph('SILK_EMIT_High ice')
    g.mat.cycles.emission_sampling='NONE'

    def field(name):
        n=g.node('Attribute',0,name)
        n.attribute_name='SILK_'+name
        return n
    def mul(a,b,c):
        return g.math('MULTIPLY',a,b,c)
    def plus(a,b,c):
        return g.math('ADD',a,b,c)
    def clock(name,keys):
        gain=g.value(name,1.,4)
        action=base.hkey(gain,'default_value',keys)
        action.name='SILK_Ice scatter'
        return gain

    def nse(coord,stretch,detail,label,dist,rough):
        n=g.node('TexNoise',2,label)
        f=g.vec('MULTIPLY',coord,stretch,1)
        src=g.bind(n,[('Vector',f),('Scale',1.),('Detail',detail),
                      ('Roughness',rough),('Distortion',dist)])
        return g.math('SUBTRACT',src,.5,3)
    bed=field('Depth').outputs['Vector']
    flow=field('Advection').outputs['Vector']
    # Fine ice picks up the light around the edges. These scales are smaller
    # than the large formations resolved in the optical depth calculation.
    cell=nse(bed,(1.59,3.91,2.20),5.1,'Shreds',.39,.56)
    tufts=nse(bed,(6.91,11.1,7.35),3.6,'Tufts',.21,.54)
    fibre=field('Fibres')
    twirl=plus(mul(cell,.098,4),mul(tufts,.032,4),5)
    thread=g.vec('ADD',fibre.outputs['Color'],twirl,6)
    cord=nse(thread,(1.22,7.1,1.9),3.6,'Combed ice',.17,.51)
    barb=nse(thread,(2.85,17.8,2.4),3.1,'Split ends',.14,.55)
    # At 100 km these two levels are about six and three pixels across
    # in S2. They are carried along the same curl as the larger fibre.
    stray=nse(thread,(5.77,25.8,3.7),2.,'Tuft ends',0.,.53)
    hair=nse(thread,(9.92,39.3,5.1),1.,'Spindrift',0.,.50)
    streak=nse(flow,(1.46,2.8,1.5),4.2,'Shear',.16,.57)
    grain=plus(mul(cell,1.24,4),mul(tufts,1.54,4),5)
    hollows=nse(bed,(16.77,19.65,14.1),2.25,'Filigree',.24,.56)
    fray=plus(mul(stray,1.04,4),mul(hair,.76,4),5)
    tow=mul(plus(plus(cord,mul(barb,.91,4),5),fray,6),fibre.outputs['Alpha'],7)
    icing=plus(plus(grain,mul(hollows,.97,4),6),mul(tow,2.34,8),8)
    breakup=plus(icing,mul(streak,1.17,4),9)

    uv=field('Deposit').outputs['Vector']
    sky=field('Dome')
    warm=field('Rim').outputs['Vector']
    cover=field('Extinction').outputs['Fac']
    tex=g.node('TexImage',1,'Optical properties')
    tex.image=data
    tex.interpolation='Linear'
    tr=g.bind(tex,[(0,uv)])
    sep=g.node('SeparateXYZ',2)
    g.bind(sep,[(0,tr)])
    direct,west,high=sep.outputs[:3]
    dense=tex.outputs['Alpha']
    gain=clock('SILK_Scatter',GAIN_KEYS)
    rim=clock('SILK_West',WEST_KEYS)
    # Give the thin parts much more porosity than the thick.
    f=plus(.97,mul(breakup,plus(1.57,mul(-1.25,dense,4),5),8),9)
    f=g.math('MAXIMUM',0.,f,10)
    f=mul(f,cover,11)
    f.node.use_clamp=True
    alpha=mul(f,dense,12)
    transmission=g.math('SUBTRACT',1.,alpha,13)
    albedo=mul(sky.outputs['Alpha'],plus(mul(direct,.88,3),mul(high,.44,3),4),5)
    bs=g.bind(g.node('BsdfDiffuse',14,'Filtered daylight'),[(0,mul(f,albedo,12))])
    cold=plus(mul(high,1.72,3),mul(dense,.15,3),4)
    side=plus(mul(west,2.79,3),mul(high,.22,3),4)
    ground=field('Ground').outputs['Fac']
    # The near ice picks up grazing light later. The west socket reaches
    # one around frame 100. Keep the highest backs just cool until then.
    grazing=plus(1.,mul(ground,plus(-1.21,mul(rim,.97,5),6),7),8)
    # Stagger the arrival of low western light. The exposed ends
    # emerge while the nearer folds remain in a colder shadow.
    reach=mul(plus(rim,field('Window').outputs['Fac'],5),2.05,6)
    reach.node.use_clamp=True
    glancing=mul(rim,plus(.66,mul(reach,.34,7),8),9)
    radiance=g.vec('ADD',g.vec('SCALE',sky.outputs['Color'],mul(cold,gain,5),6),
                   g.vec('SCALE',warm,mul(side,mul(glancing,grazing,10),11),12),13)
    # Earthward scatter has the colour of the suspended dust. Depth and
    # height are integrated along the same ray, both opacity-weighted.
    low=g.math('SUBTRACT',dense,high,4)
    under=mul(mul(low,ground,5),gain,6)
    radiance=g.vec('ADD',radiance,g.vec('SCALE',(.012,.008,.006),under,7),12)
    # Keep the shadowed side of a thin translucent patch above zero.
    scatter=g.math('MAXIMUM',.12,plus(1.,mul(icing,.79,7),8),10)
    emit=g.bind(g.node('Emission',14,'Cloud scatter'),[(0,radiance),(1,mul(f,scatter,13))])
    trans=g.bind(g.node('BsdfTransparent',14,'Gaps'),[(0,transmission)])
    total=g.bind(g.node('AddShader',15),[(0,emit),(1,bs)])
    g.to_surface(g.bind(g.node('AddShader',16),[(0,total),(1,trans)]),17)
    return g.mat


def drift(ob,h0,wind,sink=0.):
    """Keep height above the translating spherical datum to first order."""
    def shift(h):
        return (base.deck_offset(h,'SILK')-base.deck_offset(h0,'SILK')+
                Vector((*wind,0.))*((h-h0)/base.FPS))
    locs,tilts=[],[]
    for h in (0,140,base.C3,421,560,700,840):
        dx,dy,_=shift(h)
        locs.append((h,(dx,dy,-base.sag(math.hypot(dx,dy))-sink*(h-h0)/base.FPS)))
        tilts.append((h,(-dy/base.EARTH_R,dx/base.EARTH_R,0.)))
    base.hkey(ob,'location',locs)
    base.hkey(ob,'rotation_euler',tilts).name=ob.name+' drift'


def mesh(col,mat,name,x,y,z,attributes,keep):
    """Discard unoccupied quads. Each border vertex has zero optical depth."""
    mesh=bpy.data.meshes.new('SILK_'+name)
    indices=np.arange(x.size).reshape(x.shape)
    cells=np.stack((indices[:-1,:-1],indices[:-1,1:],
                    indices[1:,1:],indices[1:,:-1]),-1).reshape(-1,4)
    cells=cells[np.any(keep.ravel()[cells],axis=1)]
    used,remap=np.unique(cells,return_inverse=True)
    xyz=np.stack((x,y,z),-1).reshape(-1,3)[used]
    mesh.from_pydata(xyz.tolist(),[],remap.reshape(-1,4).tolist())
    mesh.update()
    mesh.polygons.foreach_set('use_smooth',np.ones(len(cells),dtype=bool))
    for attr,typ,data in attributes:
        prop={'FLOAT_COLOR':'color','FLOAT_VECTOR':'vector','FLOAT':'value'}[typ]
        a=mesh.attributes.new('SILK_'+attr,typ,'POINT')
        a.data.foreach_set(prop,data.reshape(x.size,-1)[used].astype('f').ravel())
    mesh.materials.append(mat)
    ob=bpy.data.objects.new(mesh.name,mesh)
    col.objects.link(ob)
    ob.visible_shadow=ob.visible_glossy=ob.visible_diffuse=False
    ob.visible_transmission=ob.visible_volume_scatter=False
    return ob


def relief_field(name,u,v,lift,seed,xlim,ylim):
    """Gentle undulations. Maintain shallow slopes along the lines of sight."""
    # Both the ice and its falling streaks draw on the same relief.
    s,t=np.meshgrid(xlim,ylim)
    def swell(x,y):
        return (x+.14*y)/7.4,(y-.14*x)/10.4
    def crest(x,y):
        return (x-.33*y)/4.2,(y+.33*x)/6.9
    high=103.*np.tanh(noise(*swell(u,v),seed+40,swell(s,t)))
    low=48.*np.tanh(noise(*crest(u,v),seed+41,crest(s,t)))
    # Smooth the 80–85 km gap where one sheet shears over the other.
    weight=1.
    if name=='Reach':
        weight=.38+.62*smooth((v-85.)/6.)
        # Upturned western lip in the slot below the bank, with part of
        # the crest falling back behind the separate wisp at the left.
        high+=smooth((v-95.)/14.)*(195.*np.exp(-((u-21.7)/4.7)**2)
                                    -116.*np.exp(-((u-1.)/6.)**2))
    if name=='Fold':
        weight=.38+.62*smooth((80.-v)/6.)
    extra,_=ridges(name,u,v)
    return lift+weight*(high+low+extra)


def sheet(col,mat,offsets,name,az,h0,xlim,ylim,res,lift,wind,seed):
    u,v=np.meshgrid(np.linspace(*xlim,res[0]+1),np.linspace(*ylim,res[1]+1))
    right,away=base.bearing(az+90.),base.bearing(az)
    x=1000.*(u*right.x+v*away.x)
    y=1000.*(u*right.y+v*away.y)
    r=np.hypot(x,y)
    xu,yv,density,fold,big,windiness=structure(name,u,v,seed)
    edge=smooth(np.minimum(u-xlim[0],xlim[1]-u)/4.)
    edge*=smooth(np.minimum(v-ylim[0],ylim[1]-v)/3.)
    # Allow for displacement through the full set of H keys.
    edge*=smooth((base.SILK_RANGE[1]-r-12300.)/4800.)
    edge*=smooth((r-base.SILK_RANGE[0]-12500.)/5000.)

    relief=relief_field(name,u,v,lift,seed,xlim,ylim)
    z=base.SILK_Z-base.sag(r)+relief
    # Looking down at the back of a loose rise of ice. In-scattered
    # light concentrates on the upper edge, hollows lose that light.
    pad=np.pad(density,((5,5),(0,0)),mode='edge')
    back=np.tanh(1.1*(pad[:-10]-pad[10:]))
    rgb,rim,ground=light_field(name,x,y,fold,big,windiness,back)
    # Integrating through depth at a grazing angle smooths the smaller cells
    # much more along the ray than across it.
    dz=abs(base.SILK_Z)*.001
    beta=dz*np.log(np.maximum(v/dz,1.))
    a=u*(np.mean(ylim)/v)**.89+.17*(xu-u)
    b=beta+.001*relief+.038*(yv-v)
    depth=np.stack((a,b,.001*relief+.13*windiness),-1)
    cross=yv-FLOW[name]*xu
    flow=np.stack((.78*a+.22*xu,.19*cross+.85*b,.17*windiness+.2*big),-1)
    # Falls of long crystals in patches of stronger shear. The filaments
    # travel with their own sheet. Warping is gentlest across a filament.
    sd=FLOW[name]
    comb=noise((u+.5*v)/4.1,(v-sd*u)/1.76,seed+78)
    bias=noise((u+.5*v)/2.2,(v-sd*u)/1.86,seed+80)
    across=COMB[name][2]*crosswind(name,u,v,comb,bias)
    fibre=np.stack((u+.1*(xu-u),across,.10*big+.06*windiness,
                    .29+.81*smooth((.99+comb-.4*big)/1.81)),-1)
    if name in ('Reach','Fold','Wake'):
        # A warped lamina in plan, including the foreshortening of ice along
        # the ray. Neighbouring patches peel at different angles.
        n=noise(a/3.9,(b-.11*a)/1.17,seed+81)
        line=b+.14*a+.16*n+.033*comb+.012*bias
        fibre=np.stack((a+.05*bias,line,big*.06+.04*windiness,
                        .24+.94*smooth((.86+.68*comb-.39*big)/1.69)),-1)
    # Phase of the opening through higher ice. The western shoulder
    # sees it first. Leave the foreground tongue on its own ground curve.
    window=np.ones_like(u)
    if name in ('Reach','Fold'):
        west=smooth((np.degrees(np.arctan2(x,y))%360.-206.)/24.)
        window=-1.01+.50*west+.15*back+.108*big+.098*windiness+.13*fold
        if name=='Fold':
            window-=.09
    cover=edge*COVER[name]
    x0,y0,w,h,keep=offsets[name]
    cover*=keep
    uv=np.stack((x0+w*(u-xlim[0])/(xlim[1]-xlim[0]),
                 y0+h*(v-ylim[0])/(ylim[1]-ylim[0]),u*0.),-1)
    attrs=[('Deposit','FLOAT_VECTOR',uv),('Extinction','FLOAT',cover),
           ('Advection','FLOAT_VECTOR',flow),('Fibres','FLOAT_COLOR',fibre),
           ('Depth','FLOAT_VECTOR',depth),('Dome','FLOAT_COLOR',rgb),('Rim','FLOAT_VECTOR',rim),
           ('Ground','FLOAT',ground),('Window','FLOAT',window)]
    ob=mesh(col,mat,name,x,y,z,attrs,(cover>0.))
    drift(ob,h0,wind)


def spun_ice():
    """Weaker scattering from the stretched ends under the thick sheets."""
    g=shared._Graph('SILK_EMIT_Falling ice')
    g.mat.cycles.emission_sampling='NONE'
    def field(name):
        n=g.node('Attribute',0,name)
        n.attribute_name='SILK_'+name
        return n
    def nse(coord,stretch,detail,label,dist=.28):
        n=g.node('TexNoise',2,label)
        f=g.vec('MULTIPLY',coord,stretch,1)
        src=g.bind(n,[('Vector',f),('Scale',1.),('Detail',detail),
                      ('Roughness',.56),('Distortion',dist)])
        return g.math('SUBTRACT',src,.5,3)
    air=field('Gauze')
    flow=field('Grain').outputs['Vector']
    bed=field('Thread').outputs['Vector']
    ends=nse(bed,(1.96,3.13,1.35),4.1,'Erosion')
    bent=g.vec('ADD',flow,g.math('MULTIPLY',ends,.204,4),5)
    wind=nse(bent,(1.19,5.75,1.17),4.,'Streak')
    detail=nse(bent,(3.44,15.8,1.6),3.,'Wisp')
    # Short, roughly isotropic knots under the wave dissect the long
    # filaments. Their coordinates carry much less curl than the fall line.
    knots=nse(bed,(6.14,7.03,6.90),2.,'Suspended frost',0.)
    r=g.math('ADD',g.math('MULTIPLY',wind,4.15,4),
             g.math('MULTIPLY',ends,3.90,4),5)
    q=g.math('ADD',g.math('MULTIPLY',knots,4.31,4),
             g.math('MULTIPLY',detail,2.51,4),5)
    w=g.math('ADD',r,q,6)
    weight=g.math('MULTIPLY_ADD',w,.61,7)
    weight.node.inputs[2].default_value=.47
    weight.node.use_clamp=True
    alpha=g.math('MULTIPLY',weight,air.outputs['Alpha'],8)
    trans=g.math('SUBTRACT',1.,alpha,9)
    gain=g.value('SILK_FineScatter',1.,8)
    a=base.hkey(gain,'default_value',GAIN_KEYS)
    a.name='SILK_Faint ice'
    scatter=g.math('MULTIPLY',alpha,gain,9)
    mist=g.bind(g.node('Emission',10,'Sky in thin ice'),
                [(0,air.outputs['Color']),(1,scatter)])
    tr=g.bind(g.node('BsdfTransparent',10,'Open air'),[(0,trans)])
    g.to_surface(g.bind(g.node('AddShader',11),[(0,mist),(1,tr)]),12)
    return g.mat


def virga(col,mat,plan):
    """Crystals leaving a fold sink into slightly slower air.
    The curved threads narrow where they leave the tongue and fan out."""
    name,az,h0,_,_,_,lift,wind,s=plan
    xlim,ylim,res=STREAK_MESH[name]
    u,v=np.meshgrid(np.linspace(*xlim,res[0]+1),np.linspace(*ylim,res[1]+1))
    right,away=base.bearing(az+90.),base.bearing(az)
    x=1000.*(u*right.x+v*away.x)
    y=1000.*(u*right.y+v*away.y)
    r=np.hypot(x,y)
    # Break the shafts in places with a secondary shear.
    nc=noise(u/4.7,v/2.9,s+72)
    nf=noise((u+.3*v)/1.85,(v-.3*u)/1.76,s+73)
    xu=u+.21*nc+.16*nf
    across=v+.52*nc+.22*nf
    strength=0.
    for ux,vy,length,w,slope,curl,mag in STREAKS[name]:
        time=(ux-xu)/length
        dv=across-vy+slope*time*length+curl*(time**2-time)
        env=smooth((1.08-time)/.77)*smooth((.21+time)/.34)
        strength+=mag*env*np.exp(-(dv/(w*np.maximum(.12,.6+.64*time)))**2)
    skin=smooth(np.minimum(u-xlim[0],xlim[1]-u)/2.7)
    skin*=smooth(np.minimum(v-ylim[0],ylim[1]-v)/2.4)
    skin*=smooth((base.SILK_RANGE[1]-r-9000.)/5500.)
    skin*=smooth((r-base.SILK_RANGE[0]-12500.)/3500.)
    altitude=relief_field(name,u,v,lift,s,*plan[3:5])-174.+28.*np.tanh(nc)
    z=base.SILK_Z-base.sag(r)+altitude
    dz=abs(base.SILK_Z)*.001
    a=u*(np.mean(ylim)/v)**.82+.24*(xu-u)
    b=dz*np.log(v/dz)+altitude*.001+.06*(across-v)
    bend=noise((u+.25*v)/.85,(v-.25*u)/.93,s+74)
    thread=COMB[name][2]*crosswind(name,u,v,nc,.38*bend,lower=True)
    f=np.stack((u,thread,nf*.09),-1)
    t=np.stack((a,b,.001*altitude+.11*nf),-1)
    if name=='Reach':
        # Some of the fine strands survive in the opening in the sheet.
        strength*=1.-.74*np.exp(-((xu-18.3+.83*nc)/3.8)**2)
    mask=sat(strength*(1.+.22*nf+.16*nc))*skin
    mask[mask<.015]=0.
    west=smooth((np.degrees(np.arctan2(x,y))%360.-203.)/29.)
    vigour=(.026+.039*west)*(.91+.19*np.tanh(nc))
    color=vigour[...,None]*np.array([.81,.93,1.10])
    color+=(west*smooth((v-68.)/40.)*.022)[...,None]*np.array([1.,.46,.36])
    rgba=np.concatenate((color,(.49*mask)[...,None]),-1)
    attrs=[('Gauze','FLOAT_COLOR',rgba),('Grain','FLOAT_VECTOR',f),
           ('Thread','FLOAT_VECTOR',t)]
    ob=mesh(col,mat,name+' falls',x,y,z,attrs,mask>0.)
    drift(ob,h0,(wind[0]-3.2,wind[1]+1.4))


# Ice falling clear of the main hems. A streamer is a family of crystals
# carried by one shear current. Specify the head and excursion in plan km,
# how far its ends drop, half-span, crosswind deflection, number of separate
# strands and relative contribution. The long dimension of each mesh runs
# down the fall line. The slight curvature in z leaves a lifted hook.
STREAMERS = {
    # The near tongue extends below the chosen 110 mm frame. A few
    # crystals at the back clear that edge and cross the lower right.
    'Tear': (
        (14.0,68.99,-7.92,-9.16, 124,3.91,1.8,5,.64),),
    'Reach': (
        (-28.5,99.2,  4.86,-6.24, 264,3.4, 1.3,4,.71),
        (-16.9,96.8,  5.02,-9.30, 340,3.7,-.9,6,.80),
        ( -8.2,96.4, -3.65,-3.35, 217,2.3,-.6,3,.76),
        ( -4.1,112.4, 4.71,-7.46, 246,3.6, 1.5,5,.89),
        (  2.9,101.4,-2.23,-4.72, 185,4.7,-1.2,4,.60),
        (  6.5,101.6, 4.42,-9.26, 310,5.5, 2.4,6,.80),
        ( 17.6,110.1,-6.30,-4.10, 310,4.0,-.3,4,.65),
        ( 21.4,105.2, 4.13,-6.45, 225,3.0, 1.4,3,.52),
        ( 30.3,111.0, 4.86,-5.20, 257,3.3,-.8,3,.68),
        ( 10.8,96.9,  3.27,-2.35, 175,4.9,-3.13,4,.49)),
    'Fold': (
        (-21.7,74.4,  4.21,-4.30, 329,2.8, 1.0,4,.78),
        ( -9.7,81.3,  4.96,-4.87, 225,3.5, .82,6,.85),
        ( -6.2,81.8,  2.93, 4.56, 113,1.5,-.6,2,.71),
        ( 15.6,78.7, -5.25, 5.43, 166,3.4,-.8,4,.63),
        (-12.3,87.1, -6.04,-7.47, 292,3.7, .15,5,.82)),
    'Wake': (
        (  1.1,67.1,  5.42, 5.27, 209,3.8, 1.4,5,.65),
        (  6.6,71.7,  4.93,-5.95, 233,4.1, .6,3,.55),
        ( 10.8,90.3, -7.02,-9.38, 255,6.3, 1.75,6,1.21))
}


def streamer(col,mat,plan,index,spec):
    name,az,h0,_,_,_,lift,wind,seed=plan
    x0,y0,du,dv,drop,span,bow,count,gain=spec
    s=seed*23+index*51
    rng=np.random.default_rng(s)
    # Flat in the cross direction. Along the fall, the denser portions
    # start at different heights and sink into a slightly slower wind.
    t,r=np.meshgrid(np.linspace(-.18,1.17,107),np.linspace(-1.,1.,52))
    nc=noise(2.3*t,.63*r,s+1)
    nf=noise(6.8*t,3.46*r,s+2)
    th=noise(13.8*t,6.81*r,s+3)
    tip=noise(27.6*t+2.1*r,11.8*r-.95*t,s+5)
    hook=(1.-np.exp(-((t-.115)/.22)**2))
    u=x0+du*t
    # Use long waves for the supporting surface. Short waves go in the
    # suspended ice below. At a grazing angle even small corrugations
    # of the surface would show the same column of ice several times.
    wave=np.tanh(nc)
    spread=span*(.71+.61*t+.052*wave)
    v=y0+dv*t+4.*t*(1.-t)*bow+spread*r*np.sign(du)
    v+=.19*wave+.038*np.tanh(nf)
    r0=np.hypot(u,v)*1000.
    # A few streams hook back at the head before gliding free. Curves,
    # secondary filaments and little tears share the same flow.
    depth=drop*(.84*t+.16*hook)
    height=lift+rng.uniform(7.,125.)-depth
    height+=16.*wave+2.5*np.tanh(nf)
    z=base.SILK_Z-base.sag(r0)+height
    away,right=base.bearing(az),base.bearing(az+90.)
    x=(u*right.x+v*away.x)*1000.
    y=(u*right.y+v*away.y)*1000.
    n0=noise(4.43*t,2.1*r,s+4)
    bend=.088*n0+.051*nf+.034*th+.014*tip
    across=r+bend+.067*nc*t+.026*th*t+.028*nf
    body=np.zeros_like(t)
    for j in range(count):
        # The longest continuous core is accompanied by short scraps.
        end=1.13 if j==0 else rng.uniform(.36,1.12)
        start=-.12 if j==0 else rng.uniform(-.15,end*.54)
        centre=rng.uniform(-.54,.54) if j else rng.uniform(-.14,.14)
        width=rng.uniform(.084,.211) if j else .308
        age=(t-start)/(end-start)
        curl=rng.uniform(-.17,.17)*np.sin(t*4.61+rng.uniform(0,4.))
        d=(across-centre-curl-t*rng.uniform(-.31,.31))
        radius=width*(.85+.29*t+.17*np.tanh(nf))
        arc=np.exp(-(d/radius)**2)
        weight=rng.uniform(.53,1.09) if j else .68
        arc*=smooth(age/.28)*smooth((1.-age)/.60)*weight
        body+=arc
    fringe=smooth((1.-np.abs(r))/.22)*smooth((t+.18)/.14)*smooth((1.17-t)/.21)
    broken=.07+.93*smooth(.56+nf*.54+th*.45+nc*.31+tip*.38)
    # A diffuse trace of frost between the cores. It thins out in
    # cavities, leaving ragged patches of the warmer air visible.
    wash=.32*np.exp(-((across+.08*nc)/.66)**2)
    wash*=smooth((1.12-t)/.48)*smooth((t+.18)/.15)*smooth(.48+.28*th+.42*n0)
    alpha=fringe*sat(body*(.17+.93*broken)+wash)
    alpha[alpha<.009]=0.
    # The lower portions see relatively little of the copper source.
    # Bright individual threads are broken by the denser ice overhead.
    west=smooth((np.degrees(np.arctan2(x,y))%360.-204.)/29.)
    hot=(.16+.84*west)*smooth(1.02-t+.35*n0)
    tint=(.061+.022*west)[...,None]*np.array([.74,.94,1.36])
    tint+=hot[...,None]*np.array([.067,.026,.010])
    if name=='Fold':
        tint+=(.014*smooth(.56+.47*n0+.28*nf))[...,None]*np.array([1.,.56,.12])
    tint*=((1.08-.24*t+.16*wave+.19*np.tanh(nf+th*.76+tip))*gain)[...,None]
    if name=='Wake':
        tint*=.76
        if index==2:
            tint*=np.array([1.3,1.,.91])
    rgba=np.concatenate((tint,(.48*alpha)[...,None]),-1)
    along=t*math.hypot(du,dv*.125)
    twine=np.stack((1.2*along,.41*(r+.55*bend)*span,.11*nc+.14*th+.04*tip),-1)
    # The thin layer samples an oblique slice of the small eddies.
    # Even a shallow fall has a different aspect from its neighbours.
    theta=.53+.21*math.sin(s)
    a=along*(1.19+.22*math.cos(s))+.101*wave+.023*th
    b=.36*r*spread+.059*nf+.071*n0
    fleck=np.stack((math.cos(theta)*a-math.sin(theta)*b,
                    math.sin(theta)*a+math.cos(theta)*b,
                    .46*a+.39*b+.051*nc+.033*th+.013*tip),-1)
    attrs=[('Gauze','FLOAT_COLOR',rgba),('Grain','FLOAT_VECTOR',twine),
           ('Thread','FLOAT_VECTOR',fleck)]
    ob=mesh(col,mat,name+' sheaf %02d'%(1+index),x,y,z,attrs,alpha>0.)
    # Account for wind shear only. Most of the visible travel is the
    # relative translation of the aircraft, held in common with the ice.
    lag=rng.uniform(2.1,6.8)*np.sign(du)
    drift(ob,h0,(wind[0]+right.x*lag,wind[1]+right.y*lag),
          sink=rng.uniform(.29,.84))


def build():
    col=bpy.data.collections.new('SILK')
    bpy.context.scene.collection.children.link(col)
    data,offsets=coefficients()
    mat=shader(data)
    fibres=spun_ice()
    for plan in PLANS:
        sheet(col,mat,offsets,*plan)
        if plan[0] in STREAKS:
            virga(col,fibres,plan)
        for j,spec in enumerate(STREAMERS.get(plan[0],())):
            streamer(col,fibres,plan,j,spec)
