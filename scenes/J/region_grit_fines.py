"""Sub-millimetre relief for the centre of the bed.

A true-scale, single-use height field for particles below the mesh grid.
R holds elevation, G mineral value, B the degree of aggregation. No shadows
or camera data are baked. This is generated and packed at build, never loaded
from a reference. All dimensions of particles are in texels.
"""
import numpy as np
import bpy

MAP_SEED=1051969
N=3072
STEP=.000463
SPAN=N*STEP
# Count, radius range, height/radius range. Last stratum comprises tiny pits.
POPULATIONS=((177000,.86,1.67,.072,.235),
             (52500,1.44,2.93,.081,.245),
             (7750,2.57,5.1,.079,.194),
             (1405,4.1,9.35,.044,.124),
             (3485,1.85,6.75,-.118,-.064))

def transition(t):
    t=np.clip(t,0.,1.)
    return t*t*(3.-2.*t)

def lattice(rng,width):
    """Separable interpolation of a continuous random lattice."""
    t=np.arange(N,dtype=np.float32)/width
    i=t.astype(np.int32)
    f=transition(t-i.astype('f'))
    g=rng.normal(size=(i[-1]+2,i[-1]+2)).astype('f')
    x=g[:,i]*(1-f)+g[:,i+1]*f
    return x[i,:]*(1-f[:,None])+x[i+1,:]*f[:,None]

def dust_banks(rng):
    # Distribution varies over patches a few cm across, and is granular
    # within each. An exposed rough pocket may border almost undisturbed silt.
    banks=.43*lattice(rng,141.)+.285*lattice(rng,46.7)+.168*lattice(rng,12.8)
    return transition(.49+banks)

def seeds(rng,n,banks,rim):
    # Importance sample the sparse sites. Each stratum has independent centres.
    x=rng.integers(rim,N-rim,size=n*5)
    y=rng.integers(rim,N-rim,size=n*5)
    choose=rng.random(n*5)<.071+.86*banks[y,x]**1.47
    return x[choose][:n],y[choose][:n]

def particles(rng,height,reflectance,packing,n,lo,hi,hmin,hmax):
    r=int(hi)+2
    X,Y=seeds(rng,n,packing,r)
    offset=np.arange(-r,r+1,dtype='f')
    i,j=np.meshgrid(offset,offset)
    a,b=i.reshape(1,-1),j.reshape(1,-1)
    for start in range(0,len(X),2048):
        x=X[start:start+2048]
        y=Y[start:start+2048]
        def draw(l,h):
            return rng.uniform(l,h,size=(len(x),1)).astype('f')
        t=draw(0.,np.pi)
        c,s=np.cos(t),np.sin(t)
        w=draw(lo,hi)
        amp=draw(hmin,hmax)*w
        ax=a+draw(-.49,.49)
        by=b+draw(-.49,.49)
        u=(c*ax+s*by)/w
        v=(c*by-s*ax)/(w*draw(.458,1.0))
        # Aggregates of tilted grains with differently broken edges. Some
        # compress to low shelves, some remain as little pointed fragments.
        d2=.72*(u*u+v*v)+.28*(np.abs(u)+np.abs(v))
        h=np.clip(1.-d2,0.,1.)
        relief=amp*np.minimum(h,draw(.39,.97)+u*draw(-.24,.24))
        # Most material has the same grey as the bed. Occasionally a dark
        # glass fragment or bright crystal occurs within the clump.
        value=draw(-.18,.145)+draw(-.4,.7)*(draw(0.,1.)<.082)
        if hmax<0:value=-.09
        ii,jj=np.nonzero(h>0)
        pts=(y[ii]+b[0,jj].astype('i'),x[ii]+a[0,jj].astype('i'))
        np.add.at(height,pts,relief[ii,jj])
        np.add.at(reflectance,pts,(value*np.minimum(1.,h*1.7))[ii,jj])

def grit_data():
    rng=np.random.default_rng(MAP_SEED)
    banks=dust_banks(rng)
    height=(.062*lattice(rng,5.2)+.046*lattice(rng,2.42))*(.22+.85*banks)
    reflectance=.018*lattice(rng,8.4)
    for pop in POPULATIONS:particles(rng,height,reflectance,banks,*pop)
    edge=transition(np.minimum(np.arange(N,dtype='f'),np.arange(N-1,-1,-1,dtype='f'))/(N*.096))
    fade=edge[:,None]*edge[None,:]
    pixels=np.ones((N,N,4),dtype='f')
    pixels[:,:,0]=.5+np.clip(height*.34*fade,-.5,.5)
    pixels[:,:,1]=.5+np.clip(reflectance*fade,-.5,.5)
    pixels[:,:,2]=.5+(banks-.5)*fade
    im=bpy.data.images.new('GRIT_Aggregates • submillimetre relief',N,N,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(pixels.ravel())
    im.update()
    im.pack()
    return im
