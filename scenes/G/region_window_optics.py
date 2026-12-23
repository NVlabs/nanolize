"""Thin, parallel coated sheets. No screen cards, scene image or glass warp.
Object-space masks affect the local surface roughness and reflectance only.
"""
from mathutils import Vector as V,Matrix
import shared
import region_window_traces as traces

class Graph:
    def __init__(self,mat,clear=True):
        self.nt=mat.node_tree
        if clear:self.nt.nodes.clear()
        self.count={}
    def set(self,node,socket,x):
        if isinstance(x,(tuple,int,list,float,V)):
            node.inputs[socket].default_value=x
        else:self.nt.links.new(x,node.inputs[socket])
    def node(self,name,col,*args):
        o=self.nt.nodes.new('ShaderNode'+name)
        o.location=(col*210-2730,-self.count.get(col,0)*280)
        self.count[col]=self.count.get(col,0)+1
        for i,a in enumerate(args):self.set(o,i,a)
        return o
    def vector(self,col,op,a,b):
        n=self.node('VectorMath',col)
        n.operation=op
        self.set(n,0,a)
        self.set(n,3 if op=='SCALE' else 1,b)
        return n.outputs['Value' if op in ('DOT_PRODUCT','DISTANCE') else 'Vector']
    def math(self,col,op,*args):
        n=self.node('Math',col,*args)
        n.operation=op
        return n.outputs[0]
    def falloff(self,col,x,a,b,y=0,z=1):
        n=self.node('MapRange',col,x,a,b,y,z)
        n.interpolation_type='SMOOTHSTEP'
        n.clamp=True
        return n.outputs[0]

def optical_return(m,rim,layer):
    g=Graph(m)
    uv=g.node('TexCoord',0).outputs['Object']
    # ± a few centimetres at the edges of the *actual* glass.
    distances=[]
    for j in range(3):
        v=g.vector(1,'SUBTRACT',uv,rim.point(j,0,layer=layer))
        distances.append(g.vector(2,'DOT_PRODUCT',v,-rim.out[j]))
    d=g.math(4,'MINIMUM',g.math(3,'MINIMUM',*distances[:2]),distances[2])
    edge=g.falloff(5,d,.063,.004)
    # Low return from the anti-reflection film over the viewing angles.
    # The narrow exposed rim catches a little more of the working light.
    bias=.00155 if layer==0 else .00220
    reflection=g.math(6,'MULTIPLY_ADD',edge,.012,bias)
    haze=edge
    loss=g.math(6,'MULTIPLY',edge,.026)
    if layer:
        stain,scratch=traces.sample(g,rim,uv)
        noise=g.node('TexNoise',2)
        g.set(noise,'Vector',uv)
        g.set(noise,'Scale',148.)
        g.set(noise,'Detail',3.4)
        broken=g.falloff(4,noise.outputs['Fac'],.23,.74,.18,1.24)
        rub=g.math(7,'MULTIPLY_ADD',stain,broken,scratch)
        reflection=g.math(8,'MULTIPLY_ADD',rub,.058,reflection)
        scatter=g.math(8,'MULTIPLY_ADD',rub,.049,g.math(7,'MULTIPLY',edge,.0018))
        haze=g.math(8,'MULTIPLY_ADD',edge,.32,rub)
        loss=g.math(8,'MULTIPLY_ADD',rub,.113,loss)
    refl=g.vector(9,'SCALE',(.77,.91,1.) if not layer else (1.,.92,.85),reflection)
    rough=g.math(9,'MULTIPLY_ADD',haze,.274,.108 if not layer else .137)
    # The same wipe thins transmitted light and broadens the cabin return.
    transmission=g.vector(10,'ADD',(.987,.994,.998),g.vector(9,'SCALE',(-1.04,-1.,-.94),loss))
    tr=g.node('BsdfTransparent',11,transmission)
    gl=g.node('BsdfAnisotropic',11)
    g.set(gl,'Color',refl)
    g.set(gl,'Roughness',rough)
    both=g.node('AddShader',12,tr.outputs[0],gl.outputs[0])
    if layer:
        # Broad scatter from residual dust, illuminated by the real cabin.
        dry=g.node('BsdfDiffuse',12,g.vector(10,'SCALE',(.89,.956,1.),scatter),.65)
        both=g.node('AddShader',13,both.outputs[0],dry.outputs[0])
    # Explicit straight shadow path. Retain actual black space between bodies.
    shadow=g.node('LightPath',13).outputs['Is Shadow Ray']
    plain=g.node('BsdfTransparent',13,(1,1,1,1))
    mix=g.node('MixShader',14,shadow,both.outputs[0],plain.outputs[0])
    out=g.node('OutputMaterial',15)
    g.set(out,'Surface',mix.outputs[0])

def coat(win,rim):
    for i in range(2):
        pane=next(o for o in win.children if o.name.endswith('.Pane'+str(i+1)))
        m=pane.active_material
        if i:
            m=m.copy()
            pane.data.materials[0]=m
        m.name='WINDOW_'+('CDR' if rim.sign>0 else 'LMP')+('.Silica' if i==0 else '.Pressure glass')
        optical_return(m,rim,i)
        # Give the inward sides the same winding on both inserts.
        if pane.data.polygons[0].normal.dot(rim.n)<0:pane.data.flip_normals()

def scale(k,win,rim):
    """The shared marks are on the correct sight rays, on both pieces of
    glass. Keep endpoints and numbers. Flatten the strokes into the frit."""
    if rim.sign<0:return
    n=rim.n
    for o in win.children:
        if '.Etch' in o.name:
            d=o.rotation_quaternion @ V((0,0,1))
            width=n.cross(d).normalized()
            o.rotation_quaternion=Matrix((width,n,d)).transposed().to_quaternion()
            o.location-=n*.00024
            length=max(v.co.z for v in o.data.vertices)*2.
            # Width changes with ruling length. Keep both sets on their
            # paired rays, with narrow divisional strokes and a full axis.
            o.scale=(.91 if length>.05 else (.85 if length>.021 else .73),.045,1.)
        elif '.Azimuth' in o.name or '.LPD' in o.name:
            o.location-=n*.000241
            # Condensed numerals separate when looked at from the aisle.
            o.scale.x*=.76
            o.scale.y*=.946
            o.data.extrude=.000023
            o.data.bevel_depth=.000025
            o.data.bevel_resolution=0
        else:continue
        mat=o.active_material
        if mat.get('frit'):continue
        mat['frit']=True
        tree=mat.node_tree
        bs=tree.nodes.get('Principled BSDF')
        tint=shared._rgba('E29D8C' if 'Inner' in mat.name else 'A0C3A5')
        bs.inputs['Base Color'].default_value=tint
        bs.inputs['Roughness'].default_value=.58
        # A little transmitted lunar light in the engraving, with no emission.
        back=tree.nodes.new('ShaderNodeBsdfTranslucent')
        back.inputs[0].default_value=tint
        out=tree.nodes.get('Material Output')
        mix=tree.nodes.new('ShaderNodeMixShader')
        mix.inputs[0].default_value=.32
        # A pale fired fill, thinner on the pressure glass. The tick
        # records the same angle even where the paint is interrupted.
        g=Graph(mat,clear=False)
        loc=g.node('TexCoord',7).outputs['Object']
        tex=g.node('TexNoise',8)
        g.set(tex,'Vector',loc)
        g.set(tex,'Scale',463.)
        g.set(tex,'Detail',2.6)
        transparency=.245 if 'Inner' in mat.name else .056
        worn=g.falloff(9,tex.outputs[0],.51,.74,transparency,transparency+.215)
        # The returning face of the same shallow impression is clear.
        backface=g.node('NewGeometry',9).outputs['Backfacing']
        worn=g.math(10,'MAXIMUM',worn,backface)
        clear=g.node('BsdfTransparent',10,(1.,1.,1.,1.))
        frit=g.node('MixShader',15,worn,mix.outputs[0],clear.outputs[0])
        back.location=(-180,-420)
        mix.location=(220,0)
        out.location=(480,0)
        tree.links.new(bs.outputs[0],mix.inputs[1])
        tree.links.new(back.outputs[0],mix.inputs[2])
        tree.links.new(frit.outputs[0],out.inputs[0])
