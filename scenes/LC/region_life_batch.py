"""Batch the short-lived spall and powder in one keyed point mesh.

Four blocks of N vertices carry positions, normal and tangent axes, and
dimensions of N instances. Sampling the two axes avoids Euler branch jumps.
Absolute linear keys at half-frame intervals include both shutter handles.
There are no animated topology changes, handlers or simulation zones.
"""
import numpy as np
import bpy
import base as b

SUBSTEPS=2


def _samples(src,frames):
    """Sample location and quaternion on the same clock as the big plates."""
    t=np.asarray([b.frame_at(k[0]) for k in src],dtype=float)
    pp=np.asarray([k[1] for k in src],dtype=float)
    qq=np.asarray([tuple(k[2]) for k in src],dtype=float)
    def interp(values):
        return np.array([np.interp(frames,t,c) for c in values.T]).T
    q=interp(qq)
    q/=np.linalg.norm(q,axis=1)[:,None]
    w,x,y,z=q.T
    axis_z=np.array([2*(x*z+w*y),2*(y*z-w*x),1-2*(x*x+y*y)]).T
    axis_x=np.array([1-2*(y*y+z*z),2*(x*y+w*z),2*(x*z-w*y)]).T
    return interp(pp),axis_z,axis_x


def _tree(name,prototypes,n):
    group=bpy.data.node_groups.new(name,'GeometryNodeTree')
    for io in ('INPUT','OUTPUT'):
        group.interface.new_socket(name='Geometry',in_out=io,socket_type='NodeSocketGeometry')
    link=group.links.new
    def node(kind,x,y,caption=''):
        nd=group.nodes.new(kind)
        nd.location=(x,y)
        nd.label=caption
        return nd
    gi=node('NodeGroupInput',-1060,390)
    go=node('NodeGroupOutput',640,220)
    inst=node('GeometryNodeInstanceOnPoints',380,220,'Ice spall')
    idx=node('GeometryNodeInputIndex',-1050,180).outputs[0]
    pos=node('GeometryNodeInputPosition',-1050,0).outputs[0]
    link(gi.outputs[0],inst.inputs['Points'])
    keep=node('FunctionNodeCompare',-640,650,'Position block')
    keep.data_type='INT'
    keep.operation='LESS_THAN'
    link(idx,keep.inputs[2])
    keep.inputs[3].default_value=n
    link(keep.outputs[0],inst.inputs['Selection'])
    rot=node('FunctionNodeAxesToRotation',-110,225)
    rot.primary_axis='Z'
    rot.secondary_axis='X'
    for j,kind in enumerate(('Normal','Tangent','Scale')):
        y=315-300*j
        add=node('FunctionNodeIntegerMath',-830,y)
        add.operation='ADD'
        link(idx,add.inputs[0])
        add.inputs[1].default_value=(j+1)*n
        sample=node('GeometryNodeSampleIndex',-550,y,kind)
        sample.data_type='FLOAT_VECTOR'
        sample.domain='POINT'
        link(gi.outputs[0],sample.inputs['Geometry'])
        link(pos,sample.inputs['Value'])
        link(add.outputs[0],sample.inputs['Index'])
        link(sample.outputs[0],rot.inputs[j] if j<2 else inst.inputs['Scale'])
    link(rot.outputs[0],inst.inputs['Rotation'])
    kind=node('GeometryNodeInputNamedAttribute',-140,-370)
    kind.data_type='INT'
    kind.inputs['Name'].default_value='LIFE_cast'
    link(kind.outputs[0],inst.inputs['Instance Index'])
    inst.inputs['Pick Instance'].default_value=True
    choices=node('GeometryNodeGeometryToInstance',80,660)
    # Multi-input links are prepended by Blender. Keep the cast numbers.
    for j,obj in enumerate(reversed(prototypes)):
        proxy=node('GeometryNodeObjectInfo',-280,960+j*245)
        proxy.inputs['Object'].default_value=obj
        proxy.transform_space='ORIGINAL'
        proxy.hide=True
        link(proxy.outputs['Geometry'],choices.inputs[0])
    link(choices.outputs[0],inst.inputs['Instance'])
    link(inst.outputs[0],go.inputs[0])
    return group


def bake(fx):
    n=len(fx.small)
    if not n: return
    which=sorted(set(part[0] for part in fx.small))
    shapes=[]
    for i in which:
        source=bpy.data.objects.new('LIFE_Grit.Source%02d'%i,fx.model(i))
        fx.col.objects.link(source)
        source.hide_render=True
        source.hide_set(True)
        shapes.append(source)
    frames=np.arange(0,b.N+1.001,1./SUBSTEPS)
    coords=np.zeros((len(frames),4*n,3),dtype='f')
    variants=np.zeros(4*n,dtype=np.int32)
    for j,(i,track,on,death,scale) in enumerate(fx.small):
        pp,z,x=_samples(track,frames)
        coords[:,j]=pp
        coords[:,n+j]=z
        coords[:,2*n+j]=x
        birth=b.frame_at(on)
        end=b.frame_at(death) if death is not None else b.N+2.
        vis=np.clip(np.minimum(frames-birth,end-frames)*1.7,0.,1.)
        vis[0]=vis[-1]=0.
        coords[:,3*n+j]=np.array(scale)[None,:]*vis[:,None]
        variants[j]=which.index(i)
    mesh=bpy.data.meshes.new('LIFE_Grit')
    mesh.vertices.add(4*n)
    mesh.vertices.foreach_set('co',coords[0].ravel())
    mesh.attributes.new(name='LIFE_cast',type='INT',domain='POINT').data.foreach_set('value',variants)
    mesh.update()
    obj=bpy.data.objects.new('LIFE_Grit',mesh)
    fx.col.objects.link(obj)
    obj.parent=fx.root
    obj['flights']=n
    obj.shape_key_add(name='LIFE_Origin',from_mix=False)
    keys=mesh.shape_keys
    keys.name='LIFE_Flights'
    keys.use_relative=False
    for i,table in enumerate(coords[1:],1):
        k=obj.shape_key_add(name='LIFE_T%03d'%i,from_mix=False)
        k.data.foreach_set('co',table.ravel())
        k.interpolation='KEY_LINEAR'
    keys.key_blocks[0].interpolation='KEY_LINEAR'
    for f,i in ((0,0),(b.N+1,-1)):
        keys.eval_time=keys.key_blocks[i].frame
        keys.keyframe_insert('eval_time',frame=f)
    action=keys.animation_data.action
    action.name='LIFE_Spall.Time'
    for fc in action.fcurves:
        for pt in fc.keyframe_points: pt.interpolation='LINEAR'
    mod=obj.modifiers.new('LIFE_Ice','NODES')
    mod.node_group=_tree('LIFE_Spall',shapes,n)
