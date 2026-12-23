"""Small loft tools for the IVA close shot. Coordinates in millimetres here.
Rows run along a tube, columns around it. All meshes are handed back in metres.
"""
from math import pi
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

def ease(t):
    q=np.clip(t,0,1)
    return q*q*(3-2*q)

def bell(x,center,width):
    return np.exp(-((x-center)/width)**2)

def unit(v):
    return v / np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-9)

def m(p):
    return tuple(x*.001 for x in p)

def sample(vals,idx):
    """Cardinal spline through sections at arbitrary dimensionless row indices."""
    vals=np.array(vals,dtype=float)
    i=np.asarray(idx).astype(int)
    a,b,c,d=(vals[np.clip(i+j,0,len(vals)-1)] for j in (-1,0,1,2))
    t=np.asarray(idx)-i
    if vals.ndim>1:
        t=t[...,None]
    return b+.5*t*((c-a)+t*((2*a-5*b+4*c-d)+t*(3*(b-c)+d-a)))

def loft(path,count,normal,cols):
    """Swept centreline with radii normal to its axis and true arc length."""
    rows=sample(path,np.linspace(0,len(path)-1,count))
    center=rows[:,:3]
    arc=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(center,axis=0),axis=1))]
    axis=unit(np.gradient(center,axis=0))
    B=unit(np.cross(axis,normal))
    A=np.cross(B,axis)
    t=np.arange(cols)*2*pi/cols
    r=A[:,None,:]*np.cos(t)[None,:,None]
    s=B[:,None,:]*np.sin(t)[None,:,None]
    return center[:,None,:],r,s,rows[:,3:4],rows[:,4:5],arc[:,None],t[None,:]

def quads(rows,cols,closed=True,caps=False,flip=False):
    idx=np.arange(rows*cols).reshape(rows,cols)
    if closed:
        idx=np.c_[idx,idx[:,0]]
    fs=np.stack((idx[:-1,:-1],idx[:-1,1:],idx[1:,1:],idx[1:,:-1]),axis=2)
    fs=fs.reshape(-1,4).tolist()
    if caps:
        fs.extend([list(range(cols))[::-1],list(range(cols*(rows-1),cols*rows))])
    if flip:
        fs=[f[::-1] for f in fs]
    return fs

def refit(obj,coords,faces,mat=None):
    """Retessellate a part of the shared assembly, keeping its pivot and identity."""
    if mat is None:
        mat=obj.active_material
    geo=obj.data
    obj.modifiers.clear()
    if geo.users>1:
        geo=bpy.data.meshes.new(obj.name)
        obj.data=geo
    else:
        geo.clear_geometry()
        geo.materials.clear()
    geo.from_pydata((np.asarray(coords).reshape(-1,3)*.001).tolist(),[],faces)
    geo.polygons.foreach_set('use_smooth',np.ones(len(faces),dtype='?'))
    geo.materials.append(mat)
    geo.update()
    return obj

def surface(k,name,pts,mat,parent,**kwargs):
    return k.mesh(name,(pts.reshape(-1,3)*.001).tolist(),quads(*pts.shape[:2],**kwargs),
                  mat,parent,smooth=True)

def scalar(obj,name,data):
    src=np.ascontiguousarray(data,dtype='f').ravel()
    attr=obj.data.attributes.new(name,'FLOAT','POINT')
    assert len(attr.data)==len(src)
    attr.data.foreach_set('value',src)

def shape(obj,name,pts,keys):
    import base
    if not obj.data.shape_keys:
        obj.shape_key_add(name="Basis",from_mix=False)
        obj.data.shape_keys.name=obj.name+'.flex'
    key=obj.shape_key_add(name=name,from_mix=False)
    key.data.foreach_set('co',np.ascontiguousarray(.001*pts,dtype='f').ravel())
    key.slider_min=min(0.,min(v for f,v in keys))
    for f,v in keys:
        key.value=v
        key.keyframe_insert('value',frame=f)
    base.clock(obj.data.shape_keys)
    return key

def fit_to_grip(surface,pts,label,clearance=-.14):
    """Press the yielding envelope against the *actual* moulding.
    Use a small rounded transition from free rubber to loaded rubber. Bias
    slightly inwards to prevent light cracks between the two triangulations.
    """
    out=pts.copy()
    flat=out.reshape(-1,3)
    where=np.where((np.linalg.norm(flat[:,:2],axis=1)<49)&(flat[:,2]<206))[0]
    patch=0
    for i in where:
        p=Vector(flat[i])
        q,n,face,dist=surface.find_nearest(p,14.)
        if q is None:
            continue
        d=(p-q).dot(n)
        if d<clearance+.45:
            patch+=1
        if d<clearance+.85:
            dx=d-clearance
            step=-dx if dx<-.85 else (.85-dx)**2/3.4
            flat[i]=p+step*n
    assert patch>30, 'PILOT %s lost contact with the grip'%label
    return out

def discard(*items):
    bpy.data.batch_remove(ids=list(items))
