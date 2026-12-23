"""Surface response of the ACA, rubberised pressure garment and restraint."""
import bpy
import shared

STAMP_SEED = 19690720
STAMP_SIZE = (1024,256)

class Shader:
    def __init__(self,mat):
        self.t=mat.node_tree
        self.bs=self.t.nodes.get('Principled BSDF')
        self.coords=next((n for n in self.t.nodes if n.type=='TEX_COORD'),None)
        if self.coords is None:
            self.coords=self.new('TexCoord',-1500,0)
        self.link=self.t.links.new
        self.n=0

    def new(self,kind,x,y):
        node=self.t.nodes.new('ShaderNode'+kind)
        node.location=(x,y)
        return node

    def feed(self,value,socket):
        if isinstance(value,bpy.types.NodeSocket):
            self.link(value,socket)
        elif isinstance(value,str):
            socket.default_value=shared._rgba(value)
        else:
            socket.default_value=value

    def attr(self,name):
        self.n+=1
        node=self.new('Attribute',-1780,320*self.n)
        node.attribute_name=name
        return node.outputs['Fac']

    def noise(self,scale,detail=3):
        self.n+=1
        node=self.new('TexNoise',-1470,-440*self.n)
        self.link(self.coords.outputs['Object'],node.inputs['Vector'])
        node.inputs['Scale'].default_value=scale
        node.inputs['Detail'].default_value=detail
        return node.outputs['Fac']

    def math(self,op,*args):
        self.n+=1
        node=self.new('Math',-880+170*(self.n%4),-230*(self.n//2))
        node.operation=op
        for v,s in zip(args,node.inputs):
            self.feed(v,s)
        return node.outputs[0]

    def mix(self,t,a,b):
        self.n+=1
        node=self.new('MixRGB',-940+170*(self.n%4),500+210*(self.n//3))
        for val,s in zip((t,a,b),node.inputs):
            self.feed(val,s)
        return node.outputs[0]

    def put(self,name,val):
        self.feed(val,self.bs.inputs[name])

def ivory(mat):
    S=Shader(mat)
    # Original D7C8A8 exposed under faint darker transfer on pressure points.
    polish,chip=S.attr('Buff'),S.attr('Chip')
    base=S.mix(S.noise(96,3.8),'C5B58F','EEE4C8')
    # Slight transfer from the glove, oriented in the direction of wear
    # and limited to the ridge and the sprue side of the casting.
    axis=S.new('VectorMath',-1470,50)
    axis.operation='MULTIPLY'
    S.feed(S.coords.outputs['Object'],axis.inputs[0])
    axis.inputs[1].default_value=(1.,.146,.42)
    graze=S.new('TexNoise',-1220,70)
    S.feed(axis.outputs[0],graze.inputs['Vector'])
    graze.inputs['Scale'].default_value=1860
    graze.inputs['Detail'].default_value=1.9
    fine=S.math('MULTIPLY_ADD',graze.outputs['Fac'],2.72,-1.65)
    fine=S.math('MULTIPLY',S.math('MAXIMUM',fine,0.),polish)
    rub=S.math('MULTIPLY',S.attr('Transfer'),S.math('MULTIPLY_ADD',S.noise(288,2),.74,.16))
    base=S.mix(rub,base,'A48552')
    tint=S.mix(S.math('MULTIPLY',S.attr('Join'),.53),S.mix(polish,base,'C6AF83'),'947849')
    S.put('Base Color',S.mix(chip,S.mix(fine,tint,'948365'),'866844'))
    rough=S.math('MULTIPLY_ADD',S.noise(419,2),.19,.292)
    S.put('Roughness',S.math('MULTIPLY_ADD',fine,.27,S.math('MULTIPLY_ADD',polish,-.179,rough)))
    S.put('Coat Weight',.106)
    S.put('Coat Roughness',.305)

def gum(mat):
    """Soft directional mould lines die out at the crest of each knuckle.
    A dull patch interrupts the smoother rubber film on the upper thumb."""
    S=Shader(mat)
    arc,mask,worn=S.attr('Arc'),S.attr('Corrugation'),S.attr('Wear')
    body=S.mix(S.noise(139,3),'2B2D2F','424343')
    stretch,turn=S.attr('Stretch'),S.attr('Return')
    body=S.mix(stretch,body,S.mix(S.noise(94,3),'3A3B3D','555653'))
    chalk=S.math('MULTIPLY',turn,S.math('MULTIPLY_ADD',S.noise(510,2),.94,.06))
    grit=S.noise(1010,2)
    rough=S.math('MULTIPLY_ADD',S.noise(291,2),.233,.169)
    line=S.math('SINE',S.math('MULTIPLY',arc,9.73))
    ridge=S.math('MULTIPLY',line,mask)
    smooth=S.math('MULTIPLY_ADD',ridge,-.026,rough)
    S.put('Roughness',S.math('MULTIPLY_ADD',chalk,.135,S.math('MULTIPLY_ADD',worn,.135,smooth)))
    S.put('Base Color',S.mix(chalk,S.mix(worn,body,'545652'),'868278'))
    S.put('Coat Weight',S.math('MULTIPLY_ADD',worn,-.126,.211))
    S.put('Coat Roughness',.252)
    S.put('Sheen Weight',S.math('MULTIPLY_ADD',stretch,.35,.35))
    S.put('Sheen Roughness',.34)
    S.put('Sheen Tint','C4C8CA')
    node=S.new('Bump',-300,-600)
    node.inputs['Distance'].default_value=.000058
    node.inputs['Strength'].default_value=.72
    S.feed(S.math('MULTIPLY_ADD',grit,1.64,ridge),node.inputs['Height'])
    S.put('Normal',node.outputs[0])

def braid(mat):
    S=Shader(mat)
    a,b=S.attr('Warp'),S.attr('Weft')
    warp=S.math('SINE',S.math('MULTIPLY',a,11.06))
    weft=S.math('SINE',S.math('MULTIPLY',b,7.02))
    rib=S.math('MULTIPLY',S.math('ADD',warp,1.2),weft)
    edge=S.math('GREATER_THAN',S.math('ABSOLUTE',b),7.3)
    field=S.mix(S.noise(430,3),'17191A','4C4F49')
    field=S.mix(S.math('MULTIPLY',S.attr('Ravel'),S.noise(1000,2)),field,'686353')
    S.put('Base Color',S.mix(edge,field,'111315'))
    S.put('Sheen Weight',.135)
    S.put('Sheen Tint','646665')
    node=S.new('Bump',-280,-600)
    node.inputs['Distance'].default_value=.000102
    node.inputs['Strength'].default_value=.76
    S.feed(rib,node.inputs['Height'])
    S.put('Normal',node.outputs[0])

def knurl(mat):
    """Two opposed 0.72 mm pitch cuts about the local Z of the roller."""
    S=Shader(mat)
    sep=S.new('SeparateXYZ',-1480,-300)
    S.feed(S.coords.outputs['Object'],sep.inputs[0])
    x,y,z=sep.outputs
    angle=S.math('MULTIPLY',S.math('ARCTAN2',y,x),21.)
    h=S.math('MULTIPLY',z,8800.)
    a=S.math('SINE',S.math('ADD',angle,h))
    b=S.math('SINE',S.math('SUBTRACT',angle,h))
    cut=S.math('MULTIPLY_ADD',S.math('MINIMUM',a,b),.5,.5)
    S.put('Base Color',S.mix(cut,'847E73','DCDAD0'))
    node=S.new('Bump',-275,-450)
    node.inputs['Strength'].default_value=.67
    node.inputs['Distance'].default_value=.000143
    S.feed(cut,node.inputs['Height'])
    S.put('Normal',node.outputs[0])

def cloth(mat,stamp=False):
    """Add fine twill and the slightly dark where the braid was doubled.
    The repeat is in garment coordinates. It stays with the puckering cloth.
    """
    S=Shader(mat)
    u,v=S.attr('Along'),S.attr('Across')
    wax=S.attr('Binding')
    bias=S.math('ADD',u,S.math('MULTIPLY',v,.72))
    cross=S.math('SUBTRACT',v,S.math('MULTIPLY',u,.72))
    p=S.math('SINE',S.math('MULTIPLY',bias,11.6))
    q=S.math('SINE',S.math('MULTIPLY',cross,10.08))
    rib=S.math('MULTIPLY_ADD',p,.52,q)
    col=S.mix(S.noise(91,3.7),'C6BFAF','F9F7EE')
    col=S.mix(wax,col,'B3A890')
    # The thread pitch is about half a millimetre. Unequal yarns show
    # in the body colour as well as in light raking across the fabric.
    rib=S.math('MULTIPLY_ADD',S.math('MULTIPLY',p,q),.42,rib)
    col=S.mix(S.math('MULTIPLY_ADD',rib,.049,.088),col,'9E9582')
    wear=S.math('MULTIPLY',S.attr('Handling'),S.math('MULTIPLY_ADD',S.noise(153,2),1.18,.45))
    col=S.mix(wear,col,'786951')
    if stamp:
        pos=S.new('Attribute',-1510,1860)
        pos.attribute_name='Stamp'
        img=S.new('TexImage',-1150,1880)
        img.image=ink_mask()
        img.extension='CLIP'
        S.link(pos.outputs['Vector'],img.inputs['Vector'])
        col=S.mix(img.outputs[0],col,S.mix(S.noise(361,3),'292A26','67645B'))
    S.put('Base Color',col)
    old=S.bs.inputs['Normal'].links[0].from_socket
    b=S.new('Bump',-365,-1190)
    S.feed(rib,b.inputs['Height'])
    S.feed(old,b.inputs['Normal'])
    b.inputs['Strength'].default_value=.67
    b.inputs['Distance'].default_value=.000069
    S.put('Normal',b.outputs[0])
    S.put('Sheen Weight',.12)
    S.put('Sheen Roughness',.55)
    S.put('Roughness',S.math('MULTIPLY_ADD',S.noise(112),.19,.46))

def ink_mask():
    """Hand-lettered tool stamp, packed at build. The strokes run into the
    fibres unevenly. The mask changes albedo only, with no raised text."""
    import numpy as np
    rng=np.random.default_rng(STAMP_SEED)
    width,height=STAMP_SIZE
    y,x=np.mgrid[0:height,0:width]
    a=(x+.5)*69./width
    b=(y+.5)*18./height-4.6
    # The stamp is straight on the garment pattern, before folding it.
    a+=rng.normal(size=a.shape)*.032+.038*np.sin(.7*b)+.017*np.sin(8*b+2*a)
    b+=rng.normal(size=a.shape)*.035+.08*np.sin(.18*a+.26)+.03*np.cos(10*a)-.006*a
    paths={
      'A': [[(.12,0),(2.01,8.4),(2.67,8.4),(4.65,0)],[(.91,2.52),(3.71,2.52)]],
      'R': [[(.25,0),(.25,8.4),(2.65,8.4),(3.49,8.2),(4.06,7.65),(4.33,6.8),
             (4.33,5.72),(4.03,4.84),(3.49,4.42),(2.65,4.17),(.25,4.17)],[(2.52,4.17),(4.43,0)]],
      'M': [[(.14,0),(.14,8.4),(.46,8.4),(2.42,2.45),(4.31,8.4),(4.65,8.4),(4.65,0)]],
      'S': [[(4.19,6.92),(3.95,7.66),(3.5,8.2),(2.85,8.41),(1.71,8.41),(.94,8.14),
             (.43,7.52),(.22,6.81),(.22,6.15),(.64,5.25),(1.36,4.68),(3.24,3.74),
             (3.92,3.08),(4.22,2.21),(4.17,1.35),(3.82,.61),(3.16,.1),(2.4,-.06),
             (1.45,.05),(.78,.39),(.3,1.04),(.1,1.81)]],
      'T': [[(0,8.37),(4.51,8.37)],[(2.26,8.37),(2.26,0)]],
      'O': [[(2.29,-.06),(1.53,.04),(.81,.42),(.39,1.03),(.21,1.97),(.21,6.43),
             (.38,7.36),(.82,8.0),(1.53,8.34),(2.29,8.48),(3.08,8.34),(3.79,8.0),
             (4.24,7.36),(4.42,6.43),(4.42,1.97),(4.24,1.03),(3.78,.42),(3.08,.04),(2.29,-.06)]],
      'N': [[(.23,0),(.23,8.4),(4.29,0),(4.29,8.4)]],
    }
    paths['G']=[paths['O'][0][:13]+[(4.21,7.32),(4.39,6.57)],[(2.29,-.06),(3.13,.08),
                (3.85,.46),(4.33,1.15),(4.36,4.04),(2.62,4.04)],[(4.36,1.2),(4.36,.09)]]
    mask=np.zeros((height,width))
    for j,letter in enumerate('ARMSTRONG'):
        cx=4.4+j*6.91
        sl=slice(int((cx-1)*width/69),int((cx+6.4)*width/69))
        X=a[:,sl]-cx
        Y=b[:,sl]+rng.uniform(-.08,.08)
        for path in paths[letter]:
            for (x0,y0),(x1,y1) in zip(path,path[1:]):
                dx,dy=x1-x0,y1-y0
                t=np.clip(((X-x0)*dx+(Y-y0)*dy)/(dx*dx+dy*dy),0,1)
                d=np.hypot(X-x0-dx*t,Y-y0-dy*t)
                r=.638+.037*np.sin(3*X+2*Y)
                mask[:,sl]=np.maximum(mask[:,sl],np.clip((r-d)*9+.44,0,1))
    mask*=np.clip(1.-.043*np.sin(a*10+b*5)-.33*rng.random(mask.shape)**5,.54,1.)
    # Worn ends and the shallow portions of the impression at two folds.
    for mid,slope,k,w in [(6,.26,.26,2.3),(26,-.16,.42,1.13),(48,.23,.26,1.6),(64,-.12,.31,1.8)]:
        mask*=1.-k*np.exp(-((a-mid-slope*b)/w)**2)*(.53+.47*np.cos(.73*b+mid))
    pixels=np.stack([mask,mask,mask,np.ones_like(mask)],axis=-1).astype('f')
    im=bpy.data.images.new('PILOT_G.Stamp ink',width=width,height=height,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(pixels.ravel())
    im.update()
    im.pack()
    return im

def anodized(mat):
    S=Shader(mat)
    red=S.noise(187,2.6)
    S.put('Base Color',S.mix(red,'890F1B','CA302C'))
    S.put('Roughness',S.math('MULTIPLY_ADD',S.noise(355,2.2),.19,.16))
    S.put('Coat Weight',.23)
    S.put('Coat Roughness',.27)
    S.put('Anisotropic',.16)


def anchor_grain(collection):
    """Keep every scale of the noise on the original fabric and rubber.
    Use the same rest position data on rigid parts sharing those materials.
    The original per-point warp, seam, wear and ink coordinates are preserved.
    """
    import numpy as np
    meshes={o.data for o in collection.objects if o.type=='MESH'}
    materials={mat for mesh in meshes if mesh.shape_keys for mat in mesh.materials if mat and mat.use_nodes}
    attr_name='PILOT_Rest'
    driven=set()
    for mat in materials:
        tree=mat.node_tree
        sockets=[link.to_socket for n in tree.nodes if n.type=='TEX_COORD'
                 for link in n.outputs['Object'].links]
        if sockets:
            rest=tree.nodes.new('ShaderNodeAttribute')
            rest.attribute_name=attr_name
            rest.location=(-1930,-475)
            for s in sockets:
                tree.links.new(rest.outputs['Vector'],s)
            driven.add(mat)
    for mesh in meshes:
        if not any(mat in driven for mat in mesh.materials):
            continue
        xyz=np.empty(3*len(mesh.vertices),dtype='f')
        mesh.vertices.foreach_get('co',xyz)
        attr=mesh.attributes.new(attr_name,'FLOAT_VECTOR','POINT')
        attr.data.foreach_set('vector',xyz)


def lid_wear(mat):
    # Torn paint on exposed roundovers, much less abrasion towards the
    # boot. Generated coordinates remain attached to the stationary lid.
    S=Shader(mat)
    xyz=S.new('SeparateXYZ',-1450,295)
    S.feed(S.coords.outputs['Generated'],xyz.inputs[0])
    x,y,z=xyz.outputs
    def dist(q):
        return S.math('ABSOLUTE',S.math('SUBTRACT',q,.5))
    edge=S.math('MAXIMUM',dist(x),dist(y))
    edge=S.math('MULTIPLY_ADD',edge,31.,-14.45)
    scrape=S.math('MULTIPLY_ADD',S.noise(262,2.8),2.16,-1.16)
    patina=S.math('MULTIPLY',S.math('MAXIMUM',edge,0),S.math('MAXIMUM',scrape,0))
    body=S.mix(S.noise(72),'767F7C','9CA5A3')
    S.put('Base Color',S.mix(patina,body,'B6B5A5'))
    S.put('Metallic',S.math('MULTIPLY_ADD',patina,.57,.37))
    S.put('Roughness',S.math('MULTIPLY_ADD',patina,-.26,.46))
