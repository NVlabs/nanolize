"""WINDOW dynamics, baked on the G clock. Shared quarter-frame samples
keep the hanging lead and safety wire on their sockets during the shutter.
The cabin is fixed. Only the two mounts and their restraints move.
"""
from math import exp, sin, cos, pi
from mathutils import Vector as V
import numpy as np
import base

X,Y,Z=map(V,((1,0,0),(0,1,0),(0,0,1)))
STEPS=4
FIRST=min(base.CORRECTIONS)-4
LAST=max(base.CORRECTIONS)+46
SAMPLES=tuple(i/STEPS for i in range(STEPS*FIRST,STEPS*LAST+1))

def response(g,omega,decay,weight,delay=0):
    def train(t):
        if t<=0:return 0.
        return exp(-t*decay)*sin(omega*t)
    return train(g-base.FULL+1-delay)+sum(weight*(-1)**j*train(g-t+1-delay)
                                           for j,t in enumerate(base.CORRECTIONS))

def kick(g):
    a=response(g,2.13,.285,.29)
    b=response(g,1.57,.37,.3)
    return V((.0025*a,.0017*b,-.0046*a))

def power_line(o,centres,per,inner):
    """Carry both ends in their boots. Tilt the planes of the coils with
    the flexed axis. Keep the second order rotation term on the big heave.
    A smaller wave passes between the tight and stretched turn groups.
    """
    basis=o.shape_key_add(name='Basis')
    xyz=np.empty((len(basis.data),3),np.float32)
    basis.data.foreach_get('co',xyz.ravel())
    p=np.asarray(centres,dtype=np.float64)
    span=np.gradient(p,axis=0)
    ds=np.linalg.norm(span,axis=1,keepdims=True)
    axis=span/ds
    radial=xyz.reshape(len(p),per,3)-p[:,None,:]
    v=np.clip((np.linspace(0,1,len(p))-.061)/.878,0,1)[:,None]
    arc=np.sin(np.pi*v)**1.55
    root=1-v*v*(3-2*v)
    # Slower than the camera bracket, faster than gravity sag.
    modes={'Load':arc*[.003,.008,-.032],
           'Twist':arc*np.cos(np.pi*v)*1.65*[-.003,.010,.004],
           'Spring':arc*axis*.0072,
           'Roll':arc*[.0039,.0057,-.0006],
           'Jack X':root*[.006,0,0],'Jack Y':root*[0,.006,0],
           'Jack Z':root*[0,0,.006]}
    def store(name,delta):
        key=o.shape_key_add(name=name)
        key.slider_min=-2
        key.slider_max=2
        coords=xyz+delta.reshape(-1,3)
        key.data.foreach_set('co',coords.astype(np.float32).ravel())
        for g in SAMPLES:
            if name in ('Load','Flex'):
                freq=.544 if inner else .50
                z=response(g,freq,.099,.1,delay=1.05)
                val=(.29*base.smooth((g-base.FULL)/7)+z)*(1 if inner else .58)
                if name=='Flex':val=val*val
            elif name=='Twist':
                val=response(g,.96,.14,.19,delay=.67)
            elif name=='Spring':
                # Transverse loading reaches the coil before the return wave.
                val=response(g,.745,.112,.21,delay=1.95)*(1. if inner else -.58)
            elif name=='Roll':
                # Crosswise deflection under roll acceleration changes sign
                # during the braking half. No moving ends or broad whip.
                t=base.smooth((g-base.ROLL_START)/(base.EARTH_BEAT-base.ROLL_START))
                val=sin(2*pi*t)*(1. if inner else .66)
            else:val=kick(g)['XYZ'.index(name[-1])]/.006
            key.value=val
            key.keyframe_insert('value',frame=g)
    for name,delta in modes.items():
        w=np.cross(axis,np.gradient(delta,axis=0)/ds)[:,None,:]
        tilt=np.cross(w,radial)
        store(name,delta[:,None,:]+tilt)
        if name=='Load':store('Flex',.5*np.cross(w,tilt))
    base._linear(o.data.shape_keys)

def safety_line(o,path):
    """The separate safety wire swings forward under load. Solve the lower
    arc for its resting length after *each* displacement of the eye, keeping
    the ends rigid within both crimps. Only six ordinary shape keys survive."""
    xyz=np.array(path,dtype=np.float64)
    edges=np.diff(xyz,axis=0)
    length=np.linalg.norm(edges,axis=1).sum()
    v=np.clip((np.linspace(0.,1.,len(path))-.067)/.86,0,1)
    boot=(1-v*v*(3-2*v))[:,None]
    arc=(np.sin(pi*v)**1.72)[:,None]
    o.shape_key_add(name='Basis')
    shapes=[boot*.006*axis for axis in np.eye(3)]
    shapes.extend((arc*[.002,.017,0.],arc*np.cos(pi*v[:,None])*[.004,.009,-.003],
                   arc*[0.,0.,-.023]))
    bend=np.diff(shapes[-1],axis=0)
    controls=[]
    for name,delta in zip(('Eye X','Eye Y','Eye Z','Swing','Torsion','Take up'),shapes):
        key=o.shape_key_add(name=name)
        key.slider_min,key.slider_max=-2.,2.
        key.data.foreach_set('co',(xyz+delta).astype(np.float32).ravel())
        controls.append(key)
    for g in SAMPLES:
        weights=[p/.006 for p in kick(g)]
        weights.extend((response(g,.668,.121,.142,delay=1.47)+.21*base.smooth((g-base.FULL)/7),
                        response(g,.918,.18,.186,delay=.44)))
        trial=edges+np.diff(sum(a*b for a,b in zip(weights,shapes)),axis=0)
        h=0.
        for i in range(5):
            e=trial+h*bend
            norms=np.linalg.norm(e,axis=1)
            dh=(e*bend/norms[:,None]).sum()
            h-=(norms.sum()-length)/dh
        weights.append(h)
        for key,weight in zip(controls,weights):
            key.value=weight
            key.keyframe_insert('value',frame=g)
    base._linear(o.data.shape_keys)
