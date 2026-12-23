"""Refine selected quads of the shared site. Only the local pieces store keys.

The geometry node on Tranquility replaces a tagged set of faces, welding
the exact boundary vertices. No second surface. Site-space ray tests still
see a continuous bed, including the dents, with no dependency on a camera.
"""
import bpy
import numpy as np
import base as B

STAMP = 'PRESS_replace'
JOIN = 'PRESS_seam'
# Lattice spacing in shared.tranquility() within seven metres.
DX = .078
SIZE = 92


def read(data, prop, width=1, kind='f'):
    a=np.empty(len(data)*width,dtype=kind)
    data.foreach_get(prop,a)
    return a.reshape(-1,width) if width>1 else a


def attribute(mesh, name, values, domain='POINT', dtype='BOOLEAN'):
    a=mesh.attributes.new(name,dtype,domain)
    a.data.foreach_set('value',np.ascontiguousarray(values,np.bool_ if dtype=='BOOLEAN' else np.float32))


def mesh_object(coll, name, xyz, faces, mat, smooth=True):
    m=bpy.data.meshes.new('PRESS_'+name)
    m.from_pydata(xyz,[],faces)
    m.materials.append(mat)
    if smooth:
        m.polygons.foreach_set('use_smooth',np.ones(len(m.polygons),np.bool_))
    m.update()
    ob=bpy.data.objects.new('PRESS_'+name,m)
    coll.objects.link(ob)
    ob.parent=B.ob(B.GROUND)
    return ob


def key(ob, name, xyz, times):
    """Add a basis-relative delta and store its J clock."""
    if not ob.data.shape_keys:
        ob.shape_key_add(name='PRESS_Virgin',from_mix=False)
        ob.data.shape_keys.name=ob.name+' relief'
    sk=ob.shape_key_add(name='PRESS_'+name,from_mix=False)
    arr=np.ascontiguousarray(xyz,dtype='f')
    sk.data.foreach_set('co',arr.ravel())
    for frame,value in times:
        sk.value=value
        sk.keyframe_insert(data_path='value',frame=frame)
    keys=ob.data.shape_keys
    keys.animation_data.action.name=ob.name+' pressure'
    curve=keys.animation_data.action.fcurves[-1]
    for point in curve.keyframe_points:
        point.interpolation='LINEAR'
    B.on_J(keys)
    return sk


def weld_ground(ground, pieces):
    """Cut the tagged cells, insert adaptively split cells and weld the rim."""
    name='PRESS_Refine local soil'
    ng=bpy.data.node_groups.new(name,'GeometryNodeTree')
    for d in ('INPUT','OUTPUT'):
        ng.interface.new_socket(name='Geometry',in_out=d,socket_type='NodeSocketGeometry')
    def node(kind,x,y):
        n=ng.nodes.new(kind)
        n.location=(x,y)
        return n
    link=ng.links.new
    def mask(name,x,y):
        n=node('GeometryNodeInputNamedAttribute',x,y)
        n.data_type='BOOLEAN'
        n.inputs['Name'].default_value=name
        return n.outputs['Attribute']
    gi=node('NodeGroupInput',-600,190)
    cut=node('GeometryNodeDeleteGeometry',-375,190)
    cut.domain='FACE'
    cut.mode='ALL'
    link(gi.outputs[0],cut.inputs[0])
    link(mask(STAMP,-600,-10),cut.inputs[1])
    join=node('GeometryNodeJoinGeometry',-50,190)
    link(cut.outputs[0],join.inputs[0])
    for i,ob in enumerate(pieces):
        src=node('GeometryNodeObjectInfo',-355,-70-i*250)
        src.transform_space='ORIGINAL'
        src.inputs['Object'].default_value=ob
        link(src.outputs['Geometry'],join.inputs[0])
        ob.hide_render=True
        ob.hide_viewport=True
    seam=node('GeometryNodeMergeByDistance',200,190)
    link(join.outputs[0],seam.inputs['Geometry'])
    link(mask(JOIN,-45,-40),seam.inputs['Selection'])
    seam.inputs['Distance'].default_value=.00001
    go=node('NodeGroupOutput',460,190)
    link(seam.outputs[0],go.inputs[0])
    ground.modifiers.new(name,'NODES').node_group=ng


class Site:
    def __init__(self,coll):
        self.coll=coll
        self.objects=[]
        base=B.ob(B.GROUND).data
        xyz=read(base.vertices,'co',3)
        # Recover indices spatially so edits outside the pads are independent.
        sz=SIZE*2+1
        inside=np.flatnonzero((abs(xyz[:,0])<7.21)&(abs(xyz[:,1])<7.21))
        indices=np.rint(xyz[inside,:2]/DX).astype('i')+SIZE
        grid=np.full((sz,sz),-1,dtype='i')
        grid[indices[:,1],indices[:,0]]=inside
        self.grid=grid
        self.bed=xyz[grid].copy()
        self.remove=np.zeros((sz-1,sz-1),dtype=bool)
        self.boundary=np.zeros(len(xyz),dtype=bool)
        self.x,self.y=np.meshgrid((np.arange(sz-1)-SIZE+.5)*DX,(np.arange(sz-1)-SIZE+.5)*DX)
        self.inside=np.hypot(abs(self.x)+DX*.5,abs(self.y)+DX*.5)<B.LAND_RAD-.004
        self.z=self.bed[:,:,2].astype('d')

    def height(self,x,y):
        # The quads break from lower left to upper right. Match the same
        # planes in the refined cells so a sloping sole touches the same edge.
        u,v=x/DX+SIZE,y/DX+SIZE
        i,j=np.floor(u).astype('i'),np.floor(v).astype('i')
        i=np.clip(i,0,SIZE*2-1)
        j=np.clip(j,0,SIZE*2-1)
        a,b=u-i,v-j
        z=self.z
        return (1.-np.maximum(a,b))*z[j,i]+np.maximum(a-b,0)*z[j,i+1]+np.maximum(b-a,0)*z[j+1,i]+np.minimum(a,b)*z[j+1,i+1]

    def patch(self,detail):
        """Integer factors 1/2/4/8/16. Ramp down to undivided outer quads."""
        q=np.where(self.inside,detail,0).astype('i')
        # Hold one unsplit transition course against the parent.
        for _ in range(5):
            near=np.maximum.reduce([np.roll(q,i,axis=d) for i in (1,-1) for d in (0,1)])
            q=np.maximum(q,near//2)
        q=np.where(self.inside & ~self.remove,q,0)
        for _ in range(5):
            near=np.minimum.reduce([np.roll(q,i,axis=d) for i in (1,-1) for d in (0,1)])
            q=np.minimum(q,np.maximum(1,near*2))
        self.remove|=q>0
        # At changes of resolution, stitch with a centre fan on the coarser side.
        unit=32
        points={}
        faces=[]
        edge=set()
        def at(a,b):
            return points.setdefault((a,b),len(points))
        for j,i in zip(*np.nonzero(q)):
            n=int(q[j,i])
            o,p=int(i)*unit,int(j)*unit
            step=unit//n
            a,b,c,d=q[j-1,i],q[j,i+1],q[j+1,i],q[j,i-1]
            if not a: edge.update([(o,p),(o+unit,p)])
            if not b: edge.update([(o+unit,p),(o+unit,p+unit)])
            if not c: edge.update([(o,p+unit),(o+unit,p+unit)])
            if not d: edge.update([(o,p),(o,p+unit)])
            for v in range(n):
                y=p+v*step
                for u in range(n):
                    x=o+u*step
                    faceset=[at(x,y)]
                    if v==0 and a>n:faceset.append(at(x+step//2,y))
                    faceset.append(at(x+step,y))
                    if u==n-1 and b>n:faceset.append(at(x+step,y+step//2))
                    faceset.append(at(x+step,y+step))
                    if v==n-1 and c>n:faceset.append(at(x+step//2,y+step))
                    faceset.append(at(x,y+step))
                    if u==0 and d>n:faceset.append(at(x,y+step//2))
                    if len(faceset)==4:faces.append(faceset)
                    else:
                        middle=at(x+step//2,y+step//2)
                        faces.extend((faceset[k-1],t,middle) for k,t in enumerate(faceset))
        ij=np.array(list(points),dtype='d')/unit
        x,y=((ij-SIZE)*DX).T
        vertices=np.column_stack((x,y,self.height(x,y)))
        bound=np.zeros(len(vertices),bool)
        for a,b in edge:
            index=points[a,b]
            bound[index]=True
            i=a//unit
            j=b//unit
            vertices[index]=self.bed[j,i]
            self.boundary[self.grid[j,i]]=True
        return vertices,faces,bound

    def piece(self,name,patch,mat):
        xyz,faces,bound=patch
        ob=mesh_object(self.coll,name,xyz.tolist(),faces,mat)
        attribute(ob.data,JOIN,bound)
        self.objects.append(ob)
        return ob

    def lowest_surface(self):
        """Envelope of the motion for seating detached stones. Construct a
        small ray index only for the refined faces. The lowest height of each
        vertex occurs at a knot, since all our deltas interpolate linearly."""
        from mathutils.bvhtree import BVHTree
        v,f=[],[]
        count=0
        for o in self.objects:
            keys=o.data.shape_keys
            xyz=read(o.data.vertices,'co',3)
            dz=np.zeros(len(xyz),dtype='f')
            low=np.zeros_like(dz)
            events={}
            for curve,shape in zip(keys.animation_data.action.fcurves,keys.key_blocks[1:]):
                diff=read(shape.data,'co',3)[:,2]-xyz[:,2]
                times=[p.co.x for p in curve.keyframe_points]
                for j in range(round(times[0]),round(times[-1])):
                    events.setdefault(j+1,[]).append((diff,curve.evaluate(j+1)-curve.evaluate(j)))
            for j in sorted(events):
                for z,amt in events[j]:
                    dz+=amt*z
                np.minimum(low,dz,out=low)
            xyz[:,2]+=low
            v.extend(xyz.tolist())
            tris=read(o.data.loop_triangles,'vertices',3,'i')
            f.extend((tris+count).tolist())
            count+=len(xyz)
        self.floor=BVHTree.FromPolygons(v,f,all_triangles=True)

    def seat(self,x,y):
        """Triangulated height including the lowest point of the local scrape."""
        z=self.height(x,y)
        for i,(u,v) in enumerate(zip(x,y)):
            hit=self.floor.ray_cast((u,v,1.),(0.,0.,-1.),2.)
            if hit[0] is not None:z[i]=hit[0].z
        return z

    def commit(self):
        ground=B.ob(B.GROUND)
        m=ground.data
        # The shared faces start at the southwest corner of each quad.
        first=read(m.loops,'vertex_index',kind='i')[read(m.polygons,'loop_start',kind='i')]
        covered=np.zeros(len(m.vertices),bool)
        covered[self.grid[:-1,:-1][self.remove]]=True
        assert (self.grid[:-1,:-1][self.remove]>=0).all()
        assert np.count_nonzero(covered[first])==np.count_nonzero(self.remove)
        attribute(m,STAMP,covered[first],'FACE')
        attribute(m,JOIN,self.boundary)
        weld_ground(ground,self.objects)
