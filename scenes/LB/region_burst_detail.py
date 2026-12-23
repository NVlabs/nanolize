"""Subgrid combustion detail in advected coordinates.
Two overlapping parcels of texture coordinates re-seeded out of view,
as in wavelet turbulence. The only source for density, extinction and
emission is the baked simulation. No VDB = no volume.
"""
import numpy as np
import openvdb
from math import sin, pi

# Sub-cell contrast controls. These leave the simulation key intact.
FREQUENCY=4.28
OCTAVES=2.0
DISTORTION=0.0
SOOT_GAIN=15.6
HEAT_GAIN=-7.7

PERIOD=12
GRID_SPACING=.54
ATTRS=('BURST_parcel_A','BURST_parcel_B')


def smooth(a):
    for k in range(3):
        a=.25*(np.roll(a,1,k)+np.roll(a,-1,k))+a*.5
    return a


def displacement(prev,now):
    # Reconstruct local 3D transport from successive fuel and soot fields
    # using the advection equation. Solve normal equations over neighbouring
    # cells. The kit's final VDBs retain no velocity grid.
    mean=(now+prev)*.5
    x,y,z=np.gradient(mean)
    diff=prev-now
    def cov(a,b):
        return smooth(smooth(a*b))
    eps=.00043
    xx,yy,zz=(cov(a,a)+eps for a in (x,y,z))
    xy,xz,yz=cov(x,y),cov(x,z),cov(y,z)
    xd,yd,zd=(cov(a,diff) for a in (x,y,z))
    a=yy*zz-yz*yz
    b=yz*xz-xy*zz
    c=xy*yz-xz*yy
    d=xx*zz-xz*xz
    e=xz*xy-xx*yz
    f=xx*yy-xy*xy
    inv=1./(xx*a+xy*b+xz*c)
    vel=[smooth(q*inv) for q in (a*xd+b*yd+c*zd,b*xd+d*yd+e*zd,c*xd+e*yd+f*zd)]
    scale=np.maximum(1.,np.sqrt(sum(q*q for q in vel))/1.8)
    return [q/scale for q in vel]


def advect(prev,v,active):
    # One semi-Lagrangian step. Store displacements relative to local
    # position rather than absolute coordinates to minimise quantisation.
    points=np.nonzero(active)
    x,y,z=[(p.astype('f')-a[points]).clip(0,a.shape[k]-1.01) for k,(a,p) in enumerate(zip(v,points))]
    i,j,k=x.astype('i'),y.astype('i'),z.astype('i')
    f,g,h=x-i.astype('f'),y-j.astype('f'),z-k.astype('f')
    def sample(src):
        def layer(it):
            l=(1.-h)*src[it,j,k]+h*src[it,j,k+1]
            r=(1.-h)*src[it,j+1,k]+h*src[it,j+1,k+1]
            return (1.-g)*l+g*r
        return (1.-f)*layer(i)+f*layer(i+1)
    out=np.zeros_like(prev)
    for m in range(3):
        out[...,m][points]=sample(prev[...,m])-v[m][points]
    return out


class Parcels:
    def __init__(self,meta):
        dx=meta['dx']
        self.step=max(1,int(round(GRID_SPACING/dx)))
        self.spacing=self.step*dx
        self.full=tuple(meta['grid'])
        self.shape=tuple((n+self.step-1)//self.step for n in self.full)
        self.mean=np.zeros(self.shape,'f')
        self.history=[np.zeros(self.shape+(3,),'f') for _ in ATTRS]

    def track(self,grids,frame):
        # Downsample to local velocity scale. Keep staggered time origins
        # so highly strained material can turn over without any visible reset.
        tracer=np.zeros(self.shape,'f')
        data=np.zeros(self.full,'f')
        step=self.step
        for g in grids:
            if g.name not in ('density','flame'):continue
            g.copyToArray(data)
            tracer+=np.sqrt(data[::step,::step,::step])
            data.fill(0.)
        tracer=smooth(tracer)
        v=displacement(self.mean,tracer)
        self.mean=tracer
        active=smooth(tracer)>.000025
        for k,name in enumerate(ATTRS):
            if (frame+k*PERIOD//2)%PERIOD==0:
                self.history[k].fill(0.)
            else:
                self.history[k]=advect(self.history[k],v,active)
            g=openvdb.Vec3SGrid()
            g.copyFromArray(self.history[k]*self.spacing)
            g.transform=openvdb.createLinearTransform(voxelSize=self.spacing)
            g.name=name
            g.saveFloatAsHalf=True
            g.prune((0.,0.,0.))
            grids.append(g)


def temper(mat,frames):
    nt=mat.node_tree
    N,L=nt.nodes.new,nt.links.new
    vol=next(n for n in nt.nodes if n.type=='PRINCIPLED_VOLUME')
    def op(kind,x,y):
        n=N('ShaderNodeMath')
        n.operation=kind
        for j,val in enumerate((x,y)):
            if isinstance(val,(float,int)):n.inputs[j].default_value=val
            else:L(val,n.inputs[j])
        return n.outputs[0]
    def gain(socket,mult):
        L(op('MULTIPLY',socket.links[0].from_socket,mult),socket)
    pos=N('ShaderNodeNewGeometry').outputs['Position']
    mixed=[]
    for k,name in enumerate(ATTRS):
        disp=N('ShaderNodeAttribute')
        disp.attribute_name=name
        p=N('ShaderNodeVectorMath');p.operation='ADD'
        L(pos,p.inputs[0]);L(disp.outputs['Vector'],p.inputs[1])
        if k:
            q=N('ShaderNodeVectorMath');q.operation='ADD'
            L(p.outputs[0],q.inputs[0]);q.inputs[1].default_value=(35.2,-7.2,17.2)
            p=q
        noise=N('ShaderNodeTexNoise')
        noise.noise_dimensions='3D'
        L(p.outputs[0],noise.inputs['Vector'])
        noise.inputs['Scale'].default_value=FREQUENCY
        noise.inputs['Detail'].default_value=OCTAVES
        noise.inputs['Roughness'].default_value=.687
        noise.inputs['Distortion'].default_value=DISTORTION
        mix=N('ShaderNodeValue')
        mix.name='Parcel weight '+str(k)
        strength=mix.outputs[0]
        for f in range(frames[0]-1,frames[1]+2):
            strength.default_value=abs(sin((f+PERIOD*.5*k)*pi/PERIOD))
            strength.keyframe_insert('default_value',frame=f)
        mixed.append(op('MULTIPLY',op('SUBTRACT',noise.outputs['Fac'],.5),strength))
    eddy=op('ADD',*mixed)
    fuel=next(n for n in nt.nodes if n.type=='ATTRIBUTE' and n.attribute_name=='flame').outputs['Fac']
    def curve(x,a,b,c,d):
        n=N('ShaderNodeMapRange')
        n.interpolation_type='SMOOTHSTEP'
        L(x,n.inputs[0])
        for i,val in enumerate((a,b,c,d),1):
            n.inputs[i].default_value=val
        return n.outputs[0]
    # Unmixed fuel gives much less light at the inlet. Raise the radiant
    # fraction where oxidation has begun beneath the black cap.
    rich=curve(fuel,.764,.987,1.31,.063)
    rho=next(n for n in nt.nodes if n.type=='ATTRIBUTE' and n.attribute_name=='density').outputs['Fac']
    # Thin layers fragment at the turbulent boundary with cold air.
    bath=N('ShaderNodeAttribute')
    bath.attribute_name='BURST_bath'
    heat=bath.outputs['Fac']
    scale=curve(rho,.045,.51,25.2,SOOT_GAIN)
    detail=curve(heat,.025,.307,1.045,.51)
    eddy=op('MULTIPLY',eddy,detail)
    soot=op('POWER',2.,op('MULTIPLY',eddy,scale))
    glow=op('POWER',2.,op('MULTIPLY',eddy,HEAT_GAIN))
    level=N('ShaderNodeSeparateXYZ')
    L(pos,level.inputs[0])
    # Skin of cold fuel at the mouth. Exposure to air increases
    # as the cloud separates from the rim.
    mix=curve(level.outputs['Z'],4.4,9.1,.083,1.04)
    glow=op('MULTIPLY',glow,mix)
    # A thicker, cooler head relative to the fresh core.
    cap=curve(level.outputs['Z'],9.35,15.1,1.,2.29)
    soot=op('MULTIPLY',soot,cap)
    soot=op('MULTIPLY',soot,curve(heat,.04,.31,1.05,.65))
    gain(vol.inputs['Density'],soot)
    glow=op('MULTIPLY',glow,curve(heat,.033,.258,.58,2.08))
    gain(vol.inputs['Emission Strength'],op('MULTIPLY',rich,glow))
    # Radiation from adjacent burning fuel absorbed and re-radiated by soot.
    warm=op('MULTIPLY',heat,vol.inputs['Density'].links[0].from_socket)
    radiance=vol.inputs['Emission Strength']
    L(op('ADD',radiance.links[0].from_socket,op('MULTIPLY',warm,.257)),radiance)
    # Cooler soot is aggregated. Clouds of fine particles scatter more
    # than agglomerates with the same mass. Keep that veil dull over fire.
    grains=curve(eddy,-.19,.165,1.95,.39)
    tint=N('ShaderNodeVectorMath')
    tint.operation='SCALE'
    tint.inputs[0].default_value=vol.inputs['Color'].default_value[:3]
    L(grains,tint.inputs['Scale'])
    L(tint.outputs[0],vol.inputs['Color'])
