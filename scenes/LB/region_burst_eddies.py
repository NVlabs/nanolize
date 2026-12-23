"""Finite core eddies shed into the returning shear layers.
The pressure correction in the well stretches the finest resolved rolls
along the suction streamlines. Allow circulation to continue in those
stretched parcels. A sequence of exact, differential rotations of fluid
about short vortex filaments, acting on the transported fields together.
"""
import os, json, math, time, tempfile, shutil, hashlib
import numpy as np
import openvdb

# Instantaneous axes of the two main shear layers measured in the grids.
# Angular position, radial distance, elevation. Follow the crest as it
# rolls back down on the two sides of the skirt.
TRACKS=(
 ((54,-137,9.5,14.2),(63,-138,9.6,16.7),(70,-139,9.6,17.55),
  (76,-138,9.3,17.15),(80,-137,9.,16.25),(85,-135,8.71,14.3),
  (89,-134,8.3,10.86),(92,-133,7.74,6.3),(97,-132,6.88,-3.)),
 ((54,43,11.9,12.),(63,42,13.5,14.45),(72,41,14.3,15.2),
  (80,40,15.3,15.22),(85,37,15.7,14.),(89,35,15.3,11.9),
  (92,34,14.23,9.12),(96,31,11.3,5.26),(100,30,7.6,-1.))
)
# Centres relative to the roll, local heading offsets, radial and axial
# core scales, angle coefficient, onset in frames after the beat.
FILAMENTS=(
 ((1.72, .2, 1.15, -6,3.04,5.7, -3.59,0),
  ( 1.4,-.5,-1.7,-9,1.82,2.7,1.21, 5),
  ( 2.9,-1.7,1.3, 6,1.15,1.8,1.17, 7),
  ( 3.35, .7,-4.3, 8,1.96, 3.2, 1.73, 8),
  ( 4.4,-1.0,-6.5,15,1.12,3.,-2.65, 9),
  ( .9, 1.5,-7.3,-9,1.9, 3.3,-2.14, 6),
  ( 1.1,-.9,-3.2,13,1.11,2., -2.3, 11),
  (-.37,-1.0,1.9, 5,1.37,2.8,1.39, 9),
  ( 3.65,1.,-1.5,-15,.82,2.2, 2.99, 7)),
 (( 1.4, .5,-.4, 7,2.55,4.12, 1.74, 3),
  (-3.4, .3,-.5,-16,2.41, 3.2,-1.93, 6),
  (-.8,-1.3,-2.4,17,1.58, 2.9, 2.68, 6),
  ( .3, 1.9, 1.2, 5,1.3, 2.5,-2.69, 7),
  (-3.7,-1.8,-5.7,-6,1.93,3.1, 1.94, 7),
  (-5.1,1.5,-5.,15,1.82,2.6,-2.33,11),
  (-6.,  .5,-8.2,-9,1.17,3.2,1.4,10),
  (-1.5,1.3,-6.6,-15,1.52,2.9,-3.1,6),
  (-2.7,-1.,-2.8,11,.99,2., 2.67,11)),
)
def companions(side):
    # Smaller, oblique eddies shed by the primary shear layers.
    import random
    rnd=random.Random(50602+side)
    for dr,dt,dz,b,scale,axial,spin,lag in FILAMENTS[side]:
        for _ in range(3):
            phi=rnd.uniform(0,2*math.pi)
            r=rnd.uniform(.54,1.22)*scale
            u=max(.48,min(.96,rnd.uniform(.31,.62)*scale))
            yield (dr+r*math.cos(phi),dt+rnd.uniform(-.79,.79)*axial,
                   dz+r*math.sin(phi),b+rnd.uniform(-52.,52.),u,
                   u*rnd.uniform(1.3,2.4),rnd.choice((-1,1))*rnd.uniform(1.8,3.47),lag+rnd.uniform(1,12))


def cores(side,f):
    t,*fields=zip(*TRACKS[side])
    az,r,z=[float(np.interp(f,t,u)) for u in fields]
    a=math.radians(az)
    for dr,dt,dz,b,s,h,angle,lag in tuple(companions(side))+FILAMENTS[side][::-1]:
        phase=max(0.,(f-53.-lag)/(11.7 if s<1. or h>5. else 20.5))
        # Smooth onset, followed by viscous spin-down.
        turn=(1.0-math.exp(-phase*phase*1.53))*(1.+.32*min(phase,1.65))
        if not turn:continue
        yield ((r+dr)*math.cos(a)-dt*math.sin(a),
               (r+dr)*math.sin(a)+dt*math.cos(a),
               z+dz,a+math.radians(b),s*.89,h,turn*angle*.27)

def field(frame,side,meta):
    # Evaluate at 44 cm spacing. Displacement, not density,
    # is interpolated to the high resolution grid below.
    stride=3
    N=np.array(meta['grid'])
    origin=np.array(meta['box'][0])+.5*meta['dx']
    start=(np.array((-20,-20,3)) if not side else np.array((-1,-1,3)))
    end=(np.array((1,1,24)) if not side else np.array((21,21,24)))
    low=np.maximum(np.floor((start-origin)/meta['dx']).astype('i'),0)
    high=np.minimum(np.ceil((end-origin)/meta['dx']).astype('i'),N-2)
    axis=[o+(l+np.arange(0,n-l+stride,stride,dtype='f'))*meta['dx'] for o,l,n in zip(origin,low,high)]
    p=np.meshgrid(*axis,indexing='ij',sparse=True)
    x,y,z=(q.copy() for q in np.broadcast_arrays(*p))
    for cx,cy,cz,phi,rs,ts,spin in cores(side,frame):
        # Split the incompressible flow into exact circular substeps.
        # Integrate backwards. Each rotation angle is constant on an orbit.
        sh=max(rs,ts)*2.7
        box=tuple(slice(np.searchsorted(arr,c-w),np.searchsorted(arr,c+w)) for arr,c,w in zip(axis,(cx,cy,cz),(sh+2,sh+2,rs*2.7+2)))
        u=x[box]-cx; v=y[box]-cy; h=z[box]-cz
        c=math.cos(phi); s=math.sin(phi)
        radial=u*c+v*s
        ax=v*c-u*s
        d=(radial*radial+h*h)/(rs*rs)+ax*ax/(ts*ts)
        a=spin*np.maximum(0.,1.-d/6.25)**3
        co=np.cos(a); sn=np.sin(a)
        delta=radial*(co-1.)-h*sn
        x[box]+=delta*c; y[box]+=delta*s
        z[box]+=radial*sn+h*(co-1.)
    # Match the stationary deck and stage, keeping transport outside.
    r=np.sqrt(p[0]**2+p[1]**2)
    wall=np.minimum((r-5.09)/1.1,(p[2]-2.93)/1.9).clip(0.,1.)
    wall=wall**2*(3.-2.*wall)
    wall=np.minimum(wall,((r-5.05)/np.maximum(.0001,r-np.hypot(x,y))).clip(0.,1.))
    wall=np.minimum(wall,((p[2]-2.83)/np.maximum(.0001,p[2]-z)).clip(0.,1.))
    dep=np.stack([(q-w)*wall/meta['dx'] for q,w in zip((x,y,z),p)],axis=3)
    # Only trilinear stencils with non-negligible displacement are needed.
    mag=np.sum(dep*dep,axis=3)
    for k in range(3):
        mag=np.maximum(mag.take(range(mag.shape[k]-1),axis=k),mag.take(range(1,mag.shape[k]),axis=k))
    active=np.transpose(np.nonzero(mag>1.e-4)).astype('i')
    if not len(active):return
    # Bound the interpolation for the compact support of these vortices.
    ib=active.min(0); ie=active.max(0)+1
    slices=tuple(slice(a,b+1) for a,b in zip(ib,ie))
    vec=dep[slices]
    for k in (2,1,0):
        idx=np.arange((vec.shape[k]-1)*stride)
        w=((idx%stride)/stride).astype('f')
        coeff=w.reshape((1,)*k+(-1,)+(1,)*(3-k))
        vec=np.take(vec,idx//stride,axis=k)*(1.-coeff)+np.take(vec,idx//stride+1,axis=k)*coeff
    use=np.nonzero((np.sum(vec*vec,3)>1e-4))
    ijk=np.stack(use,1).astype('i')+(low+ib*stride).astype('i')
    src=ijk.astype('f')+vec[use]
    mask=((ijk<N-1)&(src<N-1)&(src>=0.)).all(axis=1)
    if mask.any():yield ijk[mask],src[mask]

def process(frame,grids,meta):
    dx=meta['dx']
    for side in range(2):
        for ijk,src in field(frame,side,meta):
            base=np.minimum(ijk.min(0),src.min(0).astype('i'))
            shape=tuple((np.maximum(ijk.max(0),src.max(0).astype('i'))+2-base).tolist())
            origin=tuple(base.tolist())
            src-=base
            xyz=src.astype('i')
            i,j,k=(xyz.T).copy()
            u,v,w=(src-xyz.astype('f')).T.copy()
            nx,ny,nz=shape
            head=(i*ny+j)*nz+k
            io,jo,ko=(ijk-base).T
            out=(io*ny+jo)*nz+ko
            for g in grids:
                if g.name not in ('density','flame'):continue
                val=np.zeros(shape,'f')
                g.copyToArray(val,ijk=origin)
                a=val.ravel()
                def layer(q):
                    r1=a[q]*(1.-w)+a[q+1]*w
                    r2=a[q+nz]*(1.-w)+a[q+nz+1]*w
                    return r1*(1.-v)+r2*v
                a[out]=layer(head)*(1.-u)+layer(head+ny*nz)*u
                # copyFromArray alone skips empty source tiles. Clear the
                # region first to avoid leaving isolated patches behind.
                g.fill(origin,tuple(o+n-1 for o,n in zip(origin,shape)),0.,False)
                g.copyFromArray(val,ijk=origin,tolerance=.0001)
            # Backtrace the two moving coordinates by the very same map.
            index=np.nonzero((ijk%4==0).all(axis=1))[0]
            if not len(index):continue
            for g in grids:
                if not g.name.startswith("BURST_parcel_") or not g.activeVoxelCount():continue
                nd=np.array(meta['grid'])//4+2
                vshape=tuple(nd.tolist())+(3,)
                val=np.zeros(vshape,'f')
                g.copyToArray(val)
                dest=ijk[index]//4
                lookup=(src[index]+base.astype('f'))*.25
                block=lookup.astype('i')
                i,j,k=block.T.copy()
                u,v,w=(lookup-block.astype('f')).T.copy()
                u,v,w=(q[:,None] for q in (u,v,w))
                def slab(r):
                    r1=val[r,j,k]*(1.-w)+val[r,j,k+1]*w
                    r2=val[r,j+1,k]*(1.-w)+val[r,j+1,k+1]*w
                    return r1*(1.-v)+r2*v
                samp=slab(i)*(1.-u)+slab(i+1)*u
                known=np.any(samp!=0.,axis=1)
                samp[known]+=(lookup[known]-dest[known].astype('f'))*(4.*dx)
                val[tuple(dest.T)]=samp
                g.clear()
                g.copyFromArray(val)
                g.prune((0.,0.,0.))
    for g in grids:
        if g.name in ('density','flame'):g.prune()
    return grids

def radiation(grids):
    """Approximate radiation exchange between the reaction sheet and
    neighboring soot. A coarser field than the visible density is enough
    for this. Distances of the order of the mean free path.
    """
    byname={g.name:g for g in grids}
    if 'flame' not in byname:return grids
    fire=byname['flame']
    dens=byname['density']
    dx=fire.transform.voxelSize()[0]
    step=3
    low,high=np.array(fire.evalActiveVoxelBoundingBox())
    start=step*(low//step-1)
    end=step*(high//step+2)
    shape=tuple(int(x) for x in (end-start))
    corner=tuple(int(x) for x in start)
    def sample(grid,power):
        # Average down to the diffusion grid, with centres aligned.
        u=np.zeros(shape,'f')
        grid.copyToArray(u,ijk=tuple(i-1 for i in corner))
        if power:u**=power
        for i in (2,1,0):
            u=np.add.reduceat(u,np.arange(0,u.shape[i],step),axis=i)
        return np.pad(u/(step**3),6)
    q=sample(fire,2.6)
    a=sample(dens,0)
    # Exchange attenuates over ~1 m in dense soot, further in the
    # gaps. Screened diffusion, six face neighbours per voxel.
    diff=.36/(.26+a)
    normal=1./(1.+6.*diff)
    src=q*normal
    k=diff*normal
    temp=q.copy()
    c=np.s_[1:-1,1:-1,1:-1]
    for _ in range(8):
        near=(temp[:-2,1:-1,1:-1]+temp[2:,1:-1,1:-1]+
              temp[1:-1,:-2,1:-1]+temp[1:-1,2:,1:-1]+
              temp[1:-1,1:-1,:-2]+temp[1:-1,1:-1,2:])
        temp[c]=src[c]+k[c]*near
    g=openvdb.FloatGrid()
    g.copyFromArray(temp,ijk=tuple(int(i) for i in start//step-6),tolerance=.0002)
    g.name='BURST_bath'
    g.transform=openvdb.createLinearTransform(voxelSize=dx*step)
    g.saveFloatAsHalf=True
    g.gridClass=openvdb.GridClass.FOG_VOLUME
    g.prune()
    grids.append(g)
    return grids


def bake_eddies(folder,dest,meta,key):
    from concurrent.futures import ThreadPoolExecutor
    def bake_frame(entry):
        f=entry['frame']
        name=entry['file']
        grids=openvdb.readAll(os.path.join(folder,name))[0]
        if f>53:
            process(f,grids,meta)
        radiation(grids)
        path=os.path.join(dest,name)
        openvdb.write(path,grids=grids)
        size=sum(g.activeVoxelCount() for g in grids)
        return dict(entry,voxels=size,mb=os.path.getsize(path)*1.e-6)
    frames=[e for e in meta['frames'] if e['voxels'] and 29<=e['frame']<=99]
    # No bpy calls in the workers. They handle independent, immutable
    # input grids. Keep peak workspace bounded on the build node.
    with ThreadPoolExecutor(max_workers=3) as pool:
        entries=list(pool.map(bake_frame,frames))
    files=[dict(name=e['file'],size=os.path.getsize(os.path.join(dest,e['file'])))
           for e in entries]
    result=dict(key=key,source=meta['key'],box=meta['box'],grid=meta['grid'],
                dx=meta['dx'],version=VERSION,files=files,frames=entries,
                mb=sum(e['mb'] for e in entries))
    with open(os.path.join(dest,'done.json'),'w') as fh:
        json.dump(result,fh)


VERSION=2


def store(folder,cache,others):
    with open(os.path.join(folder,'done.json')) as fh:
        meta=json.load(fh)
    signature=(meta['key'],VERSION,TRACKS,FILAMENTS)
    key=hashlib.sha256(repr(signature).encode()).hexdigest()[:20]
    for parent in [cache]+others:
        result=os.path.join(parent,key)
        if os.path.isfile(os.path.join(result,'done.json')):
            return result,key
    os.makedirs(cache,exist_ok=True)
    result=os.path.join(cache,key)
    tmp=tempfile.mkdtemp(dir=cache,prefix=key+'.tmp')
    try:
        print('BURST integrating shear and thermal transport',key,flush=True)
        bake_eddies(folder,tmp,meta,key)
        try:
            os.chmod(tmp,0o755)
            os.rename(tmp,result)
        except OSError:
            if not os.path.isfile(os.path.join(result,'done.json')):
                raise
    finally:
        if os.path.isdir(tmp):shutil.rmtree(tmp)
    return result,key


def refine(root):
    """Replace only frames that have reacting fuel or shear to advect.
    Keep all transforms and exposure times on the original keyed volumes.
    """
    import gas
    t0=time.monotonic()
    cache=gas._cache_root()
    volumes=[ob.data for ob in root.children]
    if not volumes:return
    path=os.path.dirname(volumes[0].filepath)
    dest,key=store(path,cache,gas._store_roots(cache))
    with open(os.path.join(dest,'done.json')) as fh:
        manifest=json.load(fh)
    changed={e['file'] for e in manifest['frames']}
    for v in volumes:
        if v['gas_file'] in changed:
            v.filepath=os.path.join(dest,v['gas_file'])
            v['gas_key']=key
    root['shear_key']=key
    print('BURST shear layers %s, %.1f MB, %.2f s'%(key,manifest['mb'],time.monotonic()-t0),flush=True)
