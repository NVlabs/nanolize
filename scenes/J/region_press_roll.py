"""Small fragments dislodged by contact. Every pose rests on the actual bed.

Sample only the needed cells and bake to ordinary, relative shape keys. A
grain below the moving bank is occluded until the bank has moved past it.
"""
import numpy as np
import base as B
from mathutils.bvhtree import BVHTree
from region_press_bed import read, key, mesh_object
from region_press_grit import Pieces
import region_press_surface as surface

def floor_at(points,frames):
    """Compact vertical section of PRESS_Right bed swept by a set of chips."""
    bed=B.ob('PRESS_Right bed').data
    xyz=read(bed.vertices,'co',3)
    tri=read(bed.loop_triangles,'vertices',3,'i')
    region=np.zeros(len(xyz),dtype=bool)
    x,y,_=xyz.T
    for x0,y0 in points:
        region|=(np.abs(x-x0)<.106)&(np.abs(y-y0)<.106)
    used=np.flatnonzero(region)
    patch=xyz[used].copy()
    idx=np.empty(len(xyz),dtype='i')
    idx[used]=np.arange(len(used))
    faces=idx[tri[region[tri].all(axis=1)]].tolist()
    # This is built before shot offsets, so all times here are still J.
    sk=bed.shape_keys
    height=np.broadcast_to(patch[:,2],(len(frames),len(patch))).copy()
    for pose,curve in zip(sk.key_blocks[1:],sk.animation_data.action.fcurves):
        if curve.keyframe_points[0].co.x>=frames[-1]:continue
        delta=read(pose.data,'co',3)[used,2]-patch[:,2]
        if np.max(np.abs(delta))<1.e-7:continue
        values=np.array([curve.evaluate(j) for j in frames],dtype='f')
        height+=values[:,None]*delta[None,:]
    for z in height:
        patch[:,2]=z
        yield BVHTree.FromPolygons(patch.tolist(),faces,all_triangles=True)

def draw_out(site,material,label,models,paths,frames):
    # Rotation around a horizontal axis perpendicular to the drag. The last
    # turn is arrested by the powder, with a little more of the chip buried.
    data=np.array(paths)
    x0,y0,az,length,start,span,angle,rake,depth=data.T
    c,s=np.cos(az),np.sin(az)
    sizes=np.array([len(v) for v in models.verts])
    ids=np.repeat(np.arange(len(paths)),sizes)
    offsets=np.r_[0,np.cumsum(sizes)[:-1]]
    a,b,h=np.concatenate(models.verts).T
    u=a*c[ids]+b*s[ids]
    v=b*c[ids]-a*s[ids]
    for j,floor in zip(frames,floor_at(data[:,:2],frames)):
        t=np.clip((j-start)/span,0.,1.)
        part=t*t*(3.-2.*t)
        roll=angle[ids]*part[ids]
        travel=length*part
        turn=u*np.cos(roll)+h*np.sin(roll)
        rise=h*np.cos(roll)-u*np.sin(roll)
        veer=v+(rake*np.sin(np.pi*part))[ids]
        along=turn+travel[ids]
        x=x0[ids]+along*c[ids]-veer*s[ids]
        y=y0[ids]+along*s[ids]+veer*c[ids]
        z=np.array([floor.ray_cast((a,b,1.),(0.,0.,-1.),2.)[0].z for a,b in zip(x,y)])
        clearance=rise-z
        base=np.minimum.reduceat(clearance,offsets)
        extent=np.maximum.reduceat(clearance,offsets)-base
        # Keep the deepest corner well under the surface even between keys.
        penetration=extent*(depth-.129*np.sin(np.pi*part)+.033*part)
        pose=np.column_stack((x,y,rise-(base+penetration)[ids]))
        if j==frames[0]:
            origin=pose
            obj=mesh_object(site.coll,label,pose.tolist(),models.faces,material,True)
            surface.record(obj.data,pose)
        elif np.max(abs(pose-prev))>1.e-7:
            key(obj,'Turn %d'%j,origin+(pose-prev),[(last,0.),(j,1.)])
        last=j
        prev=pose

def loosened(site,material,sole,seed):
    for tool in ('Probe','Pad'):
        pieces=Pieces(seed+int(tool=='Probe'))
        rng=pieces.rng
        paths=[]
        def add(point,az,l,j,w,duration):
            pieces.chip((0.,0.,0.),w,w*rng.uniform(.55,.94),w*rng.uniform(.29,.51),
                        az+rng.uniform(.31,2.1),1,lean=rng.uniform(-.23,.18),cleft=rng.random()<.31)
            paths.append((*point,az,l,j,duration,rng.uniform(.43,2.03),
                          rng.uniform(-.004,.004),rng.uniform(.43,.69)))
        if tool=='Pad':
            # Ejected sideways from a low shoulder, never into the air.
            for frame,phase,count in ((320,1.18,4),(322,.87,6),(325,.61,3),(327,.32,7),(329,.12,4)):
                state=np.array(sole('Right',frame)[0][:2])
                for i in range(count):
                    a=phase+rng.uniform(-.105,.089)
                    center=state+rng.uniform(.461,.498)*np.array((np.cos(a),np.sin(a)))
                    az=a*rng.uniform(.28,.8)+rng.uniform(-.52,.17)
                    w=rng.uniform(.013,.026) if i<2 else rng.uniform(.005,.014)
                    add(center,az,rng.uniform(.027,.067),frame+rng.uniform(-.63,1.2),w,rng.uniform(4.9,8.8))
            frames=list(range(B.PADS,342))+[346,353]
        else:
            # The first half of the return pass is in full view. Disturb
            # only one wall of each break as the sleeve runs along the cut.
            for j,n,side in ((283,2,1),(295,3,-1),(305,4,-1),(312,2,1),(318,3,-1),(325,3,1)):
                tip=np.array(B.probe_tip('Right',j)[:2])
                d=tip-np.array(B.probe_tip('Right',j-1)[:2])
                d/=np.linalg.norm(d)
                normal=side*np.array((-d[1],d[0]))
                for k in range(n):
                    center=tip+d*rng.uniform(-.017,.013)+normal*rng.uniform(.025,.038)
                    az=np.arctan2(d[1],d[0])+side*rng.uniform(.29,1.14)
                    add(center,az,rng.uniform(.011,.029),j+rng.uniform(-1.29,.37),
                        rng.uniform(.005,.016),rng.uniform(3.5,5.5))
            frames=[246]+list(range(250,279,4))+list(range(279,342))
        draw_out(site,material,tool+' displaced chips',pieces,paths,frames)
