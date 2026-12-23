"""Fine fabric of the mare basalt. Dimensions in mm.

A single packed data image for groundmass, short mineral laths and clusters
of small broken vesicles. Larger exclusions are explicitly cut in the mesh.
There is no illumination or view baked into this map.
"""
import math
import numpy as np
import bpy

SIDE=2048
PITCH=.163
SPAN=SIDE*PITCH/1000.


def patch(rng,count):
    """Continuous tiling field with an integral number of knots."""
    t=np.arange(SIDE,dtype='f')*(count/float(SIDE))
    i=t.astype('i')
    j=(i+1)%count
    f=t-i.astype('f')
    f*=f*(3.-2.*f)
    a=rng.standard_normal(size=(count,count),dtype='f')
    a=a[:,i]*(1-f)+a[:,j]*f
    return a[i,:]*(1-f[:,None])+a[j,:]*f[:,None]


def population(rng,pixels,density,n,lo,hi,kind):
    # Island distribution, preserving large areas of largely unbroken rind.
    trial=rng.integers(0,SIDE,size=(5*n,2))
    take=rng.random(len(trial)) < density[trial[:,1],trial[:,0]]
    pts=trial[take][:n]
    radius=math.ceil(hi/PITCH+.75)
    Y,X=np.mgrid[-radius:radius+1,-radius:radius+1].reshape(2,-1)
    x=X.astype('f')*PITCH
    y=Y.astype('f')*PITCH
    per=max(64,180000//x.size)
    for start in range(0,len(pts),per):
        centres=pts[start:start+per]
        def roll(l=0.,r=1.):
            return rng.uniform(l,r,(len(centres),1)).astype('f')
        size=lo*(hi/lo)**roll()
        phi=roll(-math.pi,math.pi)
        sn,cs=np.sin(phi),np.cos(phi)
        dx=x+roll(-.5,.5)*PITCH
        dy=y+roll(-.5,.5)*PITCH
        u=(cs*dx+sn*dy)/size
        v=(cs*dy-sn*dx)/size
        if kind=='vug':
            v/=roll(.52,1.)
            # The walls of small voids scallop around crystals. A short shelf
            # at one side, then a steeper drop into the cavity.
            r2=u*u+v*v
            a=u*roll(3.,7.)+v*roll(3.,7.)+phi
            s=r2+.155*np.sin(a)+.115*np.sin(6.*u-5.*v+phi)
            s+=.18*np.maximum(0.,np.abs(1.3*u+.76*v)-.75)
            core=np.clip((1.-s)*roll(1.35,4.),0.,1.)
            outer=np.clip(1.-2.3*np.abs(s-1.05),0.,1.)
            relief=-core*(1.-.44*r2+.19*v)+outer*.083
            height=size*roll(.23,.73)*relief
            tint=-core*roll(.19,.45)+outer*roll(-.08,.14)
            gloss=core*.18
            active=(outer>0)|(core>0)
        else:
            # Short pale plagioclase cross sections and squat pyroxene or
            # oxide grains. Fracture breaks some just above the groundmass.
            pale=roll()<(.46 if kind=='sand' else .61)
            v/=np.where(pale,roll(.19,.61),roll(.51,1.))
            s=np.maximum.reduce((np.abs(u+v*roll(-.28,.38)),
                                 np.abs(v+u*roll(-.23,.24)),
                                 np.abs(u*.74+v*roll(.49,1.05)),
                                 np.abs(.63*u-.71*v)))
            s=.75*s+.25*(u*u+v*v)
            core=np.clip((1.-s)*roll(2.,5.3),0.,1.)
            height=core*size*roll(-.13,.17)*(.65+.29*u-.36*v)
            tint=core*np.where(pale,roll(.06,.79),roll(-.41,-.09))
            gloss=-core*roll(.19,.56)
            active=core>0
        i,j=np.nonzero(active)
        ye=(centres[i,1]+Y[j])%SIDE
        xe=(centres[i,0]+X[j])%SIDE
        for a,layer in zip((height,tint,gloss),pixels.transpose(2,0,1)):
            np.add.at(layer,(ye,xe),a[i,j])


def matrix():
    rng=np.random.default_rng(531971)
    raw=np.zeros((SIDE,SIDE,3),dtype='f')
    patches=.39*patch(rng,14)+.26*patch(rng,36)+.22*patch(rng,77)
    sand=.13*patch(rng,262)+.13*patch(rng,638)
    grain=np.clip(.47+patches+sand,.07,1.)
    pores=np.clip(.13+patch(rng,19)*.46+patch(rng,66)*.39-.19*patches,.018,.99)
    raw[:,:,0]=(patch(rng,143)*.041+patch(rng,439)*.026+
                patch(rng,891)*.010)*(.28+.74*grain)
    raw[:,:,1]=.047*patches+.093*sand
    population(rng,raw,grain,114000,.129,.389,'sand')
    population(rng,raw,grain,19200,.32,.85,'lath')
    population(rng,raw,grain,2690,.68,1.68,'lath')
    population(rng,raw,pores,13500,.15,.38,'vug')
    population(rng,raw,pores,1970,.365,.815,'vug')
    population(rng,raw,pores,190,.71,1.49,'vug')
    px=np.ones((SIDE,SIDE,4),dtype='f')
    px[:,:,:3]=np.clip(.5+raw*(1.25,.69,.72),0.,1.)
    im=bpy.data.images.new('STONE_Crystal fabric • relief value roughness',SIDE,SIDE,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(px.ravel())
    im.update()
    im.pack()
    return im
