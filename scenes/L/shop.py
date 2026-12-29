"""Small workshop parts. Geometry is described in millimetres, stored in metres."""
import bpy,math,os,tempfile
import numpy as np
import shared,assets
from mathutils import Vector
from pathlib import Path

def mesh(name,v,faces,material=None,smooth=False,uv=None):
    m=bpy.data.meshes.new(name)
    o=bpy.data.objects.new(name,m)
    bpy.context.scene.collection.objects.link(o)
    v=np.array(v,np.float32).reshape(-1,3)*.001
    if isinstance(faces,np.ndarray):
        n=len(faces)
        m.vertices.add(len(v))
        m.vertices.foreach_set('co',v.ravel())
        m.loops.add(faces.size)
        m.loops.foreach_set('vertex_index',faces.astype(np.int32).ravel())
        m.polygons.add(n)
        m.polygons.foreach_set('loop_start',np.arange(n,dtype=np.int32)*faces.shape[1])
        m.update()
    else:m.from_pydata(v.tolist(),[],faces)
    if smooth:m.polygons.foreach_set('use_smooth',np.ones(len(faces),dtype=bool))
    if material:m.materials.append(material)
    if uv is not None:
        layer=m.uv_layers.new()
        a=np.empty(len(m.loops),np.int32)
        m.loops.foreach_get('vertex_index',a)
        layer.data.foreach_set('uv',np.asarray(uv,np.float32).reshape(-1,2)[a].ravel())
    m.update()
    return o

def bevel(o,r,seg=3):
    b=o.modifiers.new('Light on the edge','BEVEL')
    b.width=r/1000
    b.segments=seg
    b.harden_normals=True
    n=o.modifiers.new('Normals of the flats','WEIGHTED_NORMAL')
    n.keep_sharp=True
    return o
def brick(name,point,size,m,r=0):
    x,y,z=[q/2 for q in size]
    vs=[(a,b,c) for c in (-z,z) for a,b in ((-x,-y),(x,-y),(x,y),(-x,y))]
    fs=[(3,2,1,0),(4,5,6,7)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)]
    o=mesh(name,vs,fs,m,uv=[(a/(2*x)+.5,b/(2*y)+.5) for a,b,c in vs])
    o.location=Vector(point)*.001
    return bevel(o,r) if r else o
def material(name,color,rough=.5,metal=0):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=shared._linear(color) if isinstance(color,str) else color
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    return m
def generated(draw,name):
    # Pack at creation so a standalone farm frame never needs the rasteriser.
    with tempfile.TemporaryDirectory(prefix='L-') as td:
        f=os.path.join(td,name+'.png')
        draw(f)
        im=bpy.data.images.load(f)
        im.pack()
        im.filepath_raw='//plates/'+name+'.png'
        return im
class Surface:
    def __init__(self,m):
        self.m=m
        self.t=m.node_tree
        self.p=next(n for n in self.t.nodes if n.type=='BSDF_PRINCIPLED')
        self.pos=0
        self.co=self.node('TexCoord','Coordinates')
        self.uv=self.co.outputs['UV']
        self.xyz=self.co.outputs['Object']
    def node(self,t,label,*args,**kw):
        n=self.t.nodes.new('ShaderNode'+t)
        n.label=label
        n.location=(-1950+(self.pos%7)*244,540-(self.pos//7)*525)
        self.pos+=1
        for key,v in kw.items():setattr(n,key,v)
        for i,v in enumerate(args):self.set(n.inputs[i],v)
        return n
    def set(self,s,v):
        if v is None:return
        if isinstance(v,bpy.types.NodeSocket):self.t.links.new(v,s)
        else:s.default_value=v
    def finish(self,**kw):
        for k,v in kw.items():self.set(self.p.inputs[k.replace('_',' ')],v)
        return self.m
    def vec(self,op,a,b):
        return self.node('VectorMath',op,a,b,operation=op).outputs[0]
    def tex(self,im,u=None,ext='REPEAT'):
        return self.node('TexImage',im.name,u if u!=None else self.uv,image=im,extension=ext).outputs[0]
    def mix(self,t,a,b,how='MIX'):
        return self.node('MixRGB',how,t,a,b,blend_type=how).outputs[0]
    def math(self,op,a,b,clamp=False):
        return self.node('Math',op,a,b,operation=op,use_clamp=clamp).outputs[0]
    def noise(self,u,k,d=2,r=.59,color=False):
        n=self.node('TexNoise','Tooth',u)
        for key,v in zip(('Scale','Detail','Roughness'),(k,d,r)):n.inputs[key].default_value=v
        return n.outputs[1 if color else 0]
    def remap(self,u,a,b,x=0,y=1):
        n=self.node('MapRange','Levels',u,a,b,x,y)
        return n.outputs[0]
    def bump(self,height,mm,strength=.4,normal=None):
        n=self.node('Bump','Relief')
        for k,v in [('Strength',strength),('Distance',mm*.001),('Height',height),('Normal',normal)]:self.set(n.inputs[k],v)
        return n.outputs[0]
def table():
    m=assets.pbr('L_Bench • worn stain','wood_table_worn',mapping='object',scale_m=.74,rotation_deg=-9,variation=.11,relief_mm=.42,saturation=.74,value=.93)
    return brick('L_Bench • end of the worktable',(0,0,-21.5),(1750,960,43),m,3.1)
