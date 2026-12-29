"""Compute columns through the last overturned roll of high ice.

A short irregular shear layer drawn through an eddy and its satellites.
R is integrated opacity. G carries incident light on the tufts. B is an
independent field of finer, less dense strands on the exposed margin.
The density is built once and travels with the ice. No external maps.
"""
import numpy as np


def _ramp(a,b,x):
    u=np.clip((x-a)/(b-a),0.,1.)
    return u*u*(3.-2.*u)


def _g(x,w):
    return np.exp(-(x/w)**2)


def _turn(x,y,cx,cy,radius,sweep):
    dx,dy=x-cx,y-cy
    a=sweep*np.exp((-1./radius**2)*(dx*dx+dy*dy))
    c,s=np.cos(a),np.sin(a)
    return cx+dx*c-dy*s,cy+dx*s+dy*c


def _field(seed,sweep,w=576,h=960):
    # Sample along and across the wind, increasing the scale towards
    # smaller eddies. Non-integral shears avoid aligned lattice edges.
    rng=np.random.default_rng(seed)
    lattice=rng.uniform(-1.,1.,(1024,1024)).astype(np.float32)
    def sample(x,y):
        a,b=rng.integers(0,1024,2)
        i,j=np.floor(x).astype(np.int32),np.floor(y).astype(np.int32)
        fx=x-i.astype(np.float32)
        fy=y-j.astype(np.float32)
        fx*=fx*(3.-2.*fx)
        fy*=fy*(3.-2.*fy)
        i=(i+int(a))&1023
        j=(j+int(b))&1023
        m,n=(i+1)&1023,(j+1)&1023
        p=lattice[j,i]*(1.-fx)+lattice[j,m]*fx
        q=lattice[n,i]*(1.-fx)+lattice[n,m]*fx
        return p+(q-p)*fy
    def fractal(x,y,count=4,rough=.57):
        q=sample(x,y)
        for k in range(1,count):
            x,y=1.775*x-.955*y,.955*x+1.775*y
            q+=rough**k*sample(x,y)
        return q
    x,y=np.meshgrid(((np.arange(w,dtype=np.float32)+.5)/w-.5)*2.,
                    ((np.arange(h,dtype=np.float32)+.5)/h-.5)*3.4)
    # Work upstream through a sheared flow. Two little hooks turn
    # under where the main eddy meets the clear air. Don't close a ring.
    a=fractal(4.8*x,3.14*y,5,.59)
    b=fractal(5.3*x,4.6*y,4)
    u,v=x+.057*a+.018*b,y+.063*b-.028*a
    u,v=_turn(u,v,.089,-.471,.135,1.93)
    u,v=_turn(u,v,-.12,.487,.148,-1.74)
    u,v=_turn(u,v,-.021,.038,.319,sweep)
    k=fractal(10.4*u,4.18*v,4,.61)
    s=u-.058-.046*np.sin(6.5*v)+.042*k+.02*a
    ribs=fractal(s*26.3,v*6.13,4,.55)
    teeth=fractal(s*44.8,v*16.31,3,.59)
    r=s+.016*ribs+.009*teeth
    # A deep fold with an interrupted core, then a split into
    # unequal tongues. The smaller strands lift away from the bank.
    core=.86*_g(r,.081)+.38*_g(r-.086,.027)
    veil=.34*_g(r+.047,.252)
    under=.39*_g(s+.164-.019*teeth,.051)
    fine=.28*_g(r-.177+.03*b,.019)+.17*_g(r+.246-.043*k,.021)
    rho=core+veil+(under+fine)*_ramp(-.8,.45,b+.71*ribs)
    rho*=.18+1.43*_ramp(-.86,.73,.61*ribs+.33*b+.28*teeth+.42*k)
    rho*=_ramp(-.87,-.20,y+.112*k+.081*b)*_ramp(1.43,.56,y+.216*a)
    rho*=_ramp(-.58,-.18,x+.091*k)*_ramp(.68,.23,x+.132*b)
    # A second scale of ice dragged across the fold, independent of
    # its rotation. Two branches remain aerated where they meet.
    rake=x+.42*y+.052*a+.024*b
    wool=fractal(rake*9.82,y*3.15,5,.62)
    comb=fractal(rake*37.,y*7.15,3,.57)
    fibre=_ramp(-.41,1.07,.79*wool+.32*comb+.29*b)
    rho*=.36+1.11*fibre
    rho+=.122*fibre*_g(x+.085,.264)*_g(y,.535)
    # Dry air enters the underside of the overturn obliquely. Small,
    # isolated crests there blow out into a ragged, tapering wisp.
    bite=_ramp(.103,.258,-.79*x-.61*y+.039*teeth)*_g(y+.038,.278)
    rho*=1.-.965*bite
    strand=_g(x+.217+.32*y+.018*a+.022*comb,.029)*_g(y-.066,.128)
    rho+=.163*strand*(.25+fibre)
    depth=1.-np.exp(-1.17*rho)
    # Directional self-shading. Trace the projected port sunlight into
    # three different depths of ice. Tint the less exposed side cool.
    occlusion=(.48*np.roll(depth,(-4,-11),(0,1))+.31*np.roll(depth,(-9,-24),(0,1))+
               .21*np.roll(depth,(-21,-58),(0,1)))
    edge=depth-occlusion
    light=.48+.28*edge+.195*depth+.16*_ramp(-.23,.22,x+.062*b)+.03*teeth
    rgba=np.ones((h,w,4),dtype=np.float32)
    rgba[:,:,0]=depth
    rgba[:,:,1]=np.clip(light,.28,.99)
    rgba[:,:,2]=fibre
    return rgba


def bake(seed,sweep):
    import bpy
    data=_field(seed,sweep)
    height,width=data.shape[:2]
    image=bpy.data.images.new('LIFE_Sheared ice',width=width,height=height,alpha=False,is_data=True)
    image.colorspace_settings.name='Non-Color'
    image.pixels.foreach_set(data.ravel())
    image.update()
    image.pack()
    return image
