"""A   /   S-IC oxygen tank through the S-II interstage.
All lengths in metres, parented to the two shared vehicle datums. The carrier
moves with the LUT. This module has only the fixed, female side of the joint.

Station 41.10 is treated as the origin for the seat machining. Smaller parts
are batched by assembly, with front faces in the +Y direction. The other
hardware uses the same convention in a local meridian frame.
"""
import math
from math import sin, cos, pi, tau, radians, atan2, hypot
import random
import numpy as np
import bpy
import base
import shared as s

SEED = 390506
N_BOLTS = 8                       # per port
TERMINALS = ((4,.015,21.),(8,.034,0.))   # radius and clock match the pin carrier
N_MOUNT = 4
N_CLIPS = 8
N_TELEM = 4
N_RIDGES = 32
N_SCALLOPS = 11
N_TONGUES = 5
N_WET = 6
N_THERMAL = 4
N_RIB_FEET = 7
N_CRUST_PATCHES = 6
N_PATCH_GRAINS = 29
N_GLINTS = 9
N_DRAINS = 12
N_RIB = base.SKIRT_FLUTES
EDGE_STEPS = 2944
FOOT_STEPS = 776
N_CLUMPS = 235
N_BLOOMS = 28
N_TOOTH = 5
N_FINES = 630

R = base.RADIUS
TOP = base.FROST[1]
SEAT = base.SEAT_CENTRE[2]
FIRST_COLD = base.FROST[0]
FACE = base.SEAT_Y
CONTACT = FACE - base.SEAT_DEPTH
PANEL = base.SEAT_CENTRE[1] + base.SEAT_DIMS[1]/2
PITCH = tau/N_RIB

# Valley index, top station and length. Three paths carry a mobile bead.
DRAINS = ((52,SEAT-.435,.43),(53,SEAT-.433,.94),(54,SEAT-.437,.21),(56,SEAT-.423,.29),
        (57,SEAT-.435,1.16),(58,SEAT-.439,.68),(59,SEAT-.437,.23),(73,SEAT+.267,.61),
        (74,SEAT+.260,.33),(75,SEAT+.284,.88),(65,base.FACTORY_JOINT-.016,.32),(48,base.FACTORY_JOINT-.021,.45))
MOBILE = (1,4,9)
# Six gathers below flanges. The brightest part is the meniscus.
WET_LINES = ((46,base.FACTORY_JOINT-.027,.47),(52,SEAT-.427,.50),(55,SEAT-.427,1.23),
           (61,base.FACTORY_JOINT-.014,.58),(72,SEAT+.265,.42),(74,SEAT+.280,.66))


# Mesh helpers and finishes


def point(r, a, z):
    return (r*cos(a), r*sin(a), z)

class Batch:
    """Simple static meshes, one per serviceable assembly. Independent face
    loops give square shoulders on machined surfaces without bevel modifiers."""
    def __init__(self):
        self.v, self.f, self.slots = [], [], []
        self.ids, self.smooth = [], []

    def loop(self, verts):
        i = len(self.v)
        self.v.extend(verts)
        return list(range(i, len(self.v)))

    def face(self, indices, mat, smooth=False):
        if mat not in self.slots:
            self.slots.append(mat)
        self.f.append(indices)
        self.ids.append(self.slots.index(mat))
        self.smooth.append(smooth)

    def bridge(self, lo, hi, mat, smooth=False, closed=True):
        for j in range(0 if closed else 1, len(lo)):
            self.face((lo[j-1],hi[j-1],hi[j],lo[j]),mat,smooth)

    def turned(self,x,z,rings,mat,n=36,phase=0,span=None,cap=False):
        """Lathe along Y, pairs of radius and depth from back to front.
        Last surface may be capped or the path may return to its start."""
        stop = n if span is None else n+1
        ang = [phase+(span or tau)*i/n for i in range(stop)]
        prev = None
        for i,(r,y) in enumerate(rings):
            row = self.loop((x+r*cos(a),y,z+r*sin(a)) for a in ang)
            if i:
                surf=mat[i-1] if isinstance(mat,(tuple,list)) else mat
                self.bridge(prev,row,surf,False,span is None)
            prev=row
        if cap:
            self.face(tuple(reversed(prev)),mat[-1] if isinstance(mat,(tuple,list)) else mat)

    def panel(self, x, z, w, h, corner, steps, mat, n=5):
        """Round corners extruded with a milled edge. steps = (y, inset)."""
        prev = None
        for i,(y,d) in enumerate(steps):
            pts=[]
            for j,(u,v) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
                for k in range(n+1):
                    a=pi*.5*(j+k/n)
                    pts.append((x+u*(w*.5-corner)+(corner-d)*cos(a), y,
                                z+v*(h*.5-corner)+(corner-d)*sin(a)))
            row=self.loop(pts)
            if i:
                self.bridge(prev,row,mat[i-1] if isinstance(mat,(tuple,list)) else mat)
            else:
                self.face(tuple(row),mat[0] if isinstance(mat,(tuple,list)) else mat)
            prev=row
        self.face(tuple(reversed(prev)),mat[-1] if isinstance(mat,(tuple,list)) else mat)

    def emit(self,name,parent,azimuth=pi/2,origin=None):
        label = 'FROST_'+name
        me = bpy.data.meshes.new(label)
        vertices=self.v
        if origin is not None:
            vertices=[(x-origin[0],y-origin[1],z-origin[2]) for x,y,z in self.v]
        me.from_pydata(vertices,[],self.f)
        for m in self.slots:
            me.materials.append(m)
        me.polygons.foreach_set('material_index',np.array(self.ids, dtype=np.int32))
        me.polygons.foreach_set('use_smooth',np.array(self.smooth, dtype=bool))
        me.update()
        ob=bpy.data.objects.new(label,me)
        base.collection('FROST').objects.link(ob)
        ob.parent=parent
        if origin is not None:
            ob.location=origin
        ob.rotation_euler.z=azimuth-pi/2
        return ob

def rolled(b, profile, mat, n, arc=(0, tau), smooth=False):
    """Arc section in (z, radius)."""
    prev=None
    for k,(z,r) in enumerate(profile):
        loop=b.loop(point(r,arc[0]+(arc[1]-arc[0])*j/n,z) for j in range(n+1))
        if k:
            b.bridge(loop,prev,mat[k-1] if isinstance(mat,(list,tuple)) else mat,
                     smooth,closed=False)
        prev=loop

class FinishGraph:
    """Scalar and color operations for local surface finishes."""
    def __init__(self,tree):
        self.tree=tree
        self.xy={}

    def node(self,kind,ix=0):
        o=self.tree.nodes.new(kind)
        o.location=(220*ix,self.xy.get(ix,0))
        self.xy[ix]=o.location.y-315
        return o

    def put(self,pin,value):
        if isinstance(value,bpy.types.NodeSocket):
            self.tree.links.new(value,pin)
        else:
            pin.default_value=value

    def op(self,op,u,v,ix):
        n=self.node('ShaderNodeMath',ix)
        n.operation=op
        self.put(n.inputs[0],u)
        self.put(n.inputs[1],v)
        return n.outputs[0]

    def clip(self,u,a,b,lo,hi,ix):
        n=self.node('ShaderNodeMapRange',ix)
        for i,val in enumerate((u,a,b,lo,hi)):
            self.put(n.inputs[i],val)
        return n.outputs[0]

    def mix(self,mode,f,u,v,ix):
        n=self.node('ShaderNodeMixRGB',ix)
        n.blend_type=mode
        for i,val in enumerate((f,u,v)):
            self.put(n.inputs[i],val)
        return n.outputs[0]

    def noise(self,co,scale,ix,detail=3,stretch=None):
        if stretch:
            vect=self.node('ShaderNodeVectorMath',ix-1)
            vect.operation='MULTIPLY'
            self.put(vect.inputs[0],co)
            self.put(vect.inputs[1],stretch)
            co=vect.outputs[0]
        n=self.node('ShaderNodeTexNoise',ix)
        self.put(n.inputs['Vector'],co)
        self.put(n.inputs['Scale'],scale)
        self.put(n.inputs['Detail'],detail)
        return n.outputs[0]

def assign_local(obj, mat):
    if obj.data.users>1:
        obj.data=obj.data.copy()
        obj.data.name='FROST_'+obj.name.removeprefix('BASE_V.')
    obj.data.materials[0]=mat

def finishes():
    k=s._Kit('FROST_Hardware')
    m={}
    for key,col,metal,rough,scale,d in (
        ('skin',s.PORCELAIN,.11,.37,6,.0006),
        ('patch','D3D2C6',.18,.44,9,.0006),
        ('wash','B6B3A4',.30,.53,7,.0011),
        ('lip','DFDECF',.28,.35,12,.0004),
        ('edge','E9E8E1',.76,.23,17,.00022),
        ('dural',s.DURAL,.78,.35,13,.00025),
        ('satin','A9A99E',.78,.37,11,.0004),
        ('alloy','777C7C',.74,.39,11,.0004),
        ('tool','8B887D',.62,.43,27,.00065),
        ('burnish','D9C8AB',.85,.21,26,.00015),
        ('brass','C39553',.8,.33,16,.0004),
        ('bond','59594D',.38,.54,18,.00065),
        ('gasket','212426',.03,.62,22,.0006),
        ('rubber','2D2A29',.02,.48,28,.0003),
        ('black',s.CARBON,.06,.44,13,.0004),
        ('socket','121419',.26,.53,18,.0003),
        ('blue','A7B6B9',.68,.31,16,.0004),
    ):
        m[key]=k.mat(key,col,metal,rough,noise=scale,bump=d)
    return m

def darken_rain(mat, amount, scale):
    """One small paint family for the stiffeners and seat of the motor."""
    tree=mat.node_tree
    g=FinishGraph(tree)
    p=tree.nodes['Principled BSDF']
    uv=g.node('ShaderNodeTexCoord',-9).outputs['Object']
    flow=g.noise(uv,scale,-7,4,(1,1,.13))
    stamp=g.noise(uv,3.9,-7,3)
    water=g.op('MULTIPLY',g.clip(flow,.44,.76,0,amount,-6),
                           g.clip(stamp,.33,.69,.33,1,-6),-5)
    g.put(p.inputs['Base Color'],g.mix('MULTIPLY',water,
                p.inputs['Base Color'].default_value[:],s._rgba('756753'),-3))
    g.put(p.inputs['Roughness'],g.clip(stamp,.18,.78,.31,.60,-3))


# The three service connections  /  Front towards the tower


class SurfaceMap:
    """Bake metre-scale traces in the part's rest coordinates, once.
    R, G and B are independent masks. They go to paint, gloss and relief
    controls, never directly to the surface colour."""
    def __init__(self, left, bottom, width, height, spacing):
        self.left,self.bottom=left,bottom
        self.step=spacing
        self.w,self.h=round(width/spacing),round(height/spacing)
        self.channels=np.zeros((3,self.h,self.w),dtype=np.float32)
        self.x=(np.arange(self.w,dtype=np.float32)+.5)*spacing+left
        self.z=(np.arange(self.h,dtype=np.float32)+.5)*spacing+bottom

    def rect(self,x,z,rx,rz):
        def cut(c,size,dim,origin):
            return slice(max(0,int((c-size-origin)/self.step)),
                         max(0,min(dim,1+int((c+size-origin)/self.step))))
        return cut(z,rz,self.h,self.bottom),cut(x,rx,self.w,self.left)

    def mark(self,k,x,z,rx,rz,dose,soft=.65):
        r,c=self.rect(x,z,rx,rz)
        u=(self.x[c]-x)/rx
        v=(self.z[r,None]-z)/rz
        amt=np.clip((1.-u*u-v*v)/soft,0,1)*dose
        view=self.channels[k,r,c]
        np.maximum(amt,view,out=view)

    def ragged(self,rng,pitch):
        # Bilinear field with independent knots along the two axes.
        n,m=max(2,round(self.w*self.step/pitch)),max(2,round(self.h*self.step/pitch))
        data=rng.standard_normal((m+1,n+1),dtype=np.float32)
        u=np.linspace(0,n-.0005,self.w,dtype=np.float32)
        v=np.linspace(0,m-.0005,self.h,dtype=np.float32)
        i,j=u.astype(int),v.astype(int)
        a=(u-i).astype(np.float32)
        b=(v-j).astype(np.float32)[:,None]
        row=data[:,i]*(1-a)+data[:,i+1]*a
        return row[j]*(1-b)+row[j+1]*b

    def bake(self,name):
        tex=bpy.data.images.new('FROST_'+name,self.w,self.h,alpha=False)
        tex.colorspace_settings.name='Non-Color'
        dst=np.ones((self.h,self.w,4),np.float32)
        dst[:,:,:3]=self.channels.transpose(1,2,0).clip(0,1)
        tex.pixels.foreach_set(dst.ravel())
        tex.update()
        tex.pack()
        self.image=tex

    def sample(self,g,x,z,col):
        uv=g.node('ShaderNodeCombineXYZ',col+1)
        for j,(a,lo,n) in enumerate(((x,self.left,self.w),(z,self.bottom,self.h))):
            # Unclamped UVs let CLIP leave the unworked arc alone.
            g.put(uv.inputs[j],g.op('DIVIDE',g.op('SUBTRACT',a,lo,col-1),n*self.step,col))
        tex=g.node('ShaderNodeTexImage',col+2)
        tex.image=self.image
        tex.extension='CLIP'
        g.put(tex.inputs[0],uv.outputs[0])
        rgb=g.node('ShaderNodeSeparateColor',col+4)
        g.put(rgb.inputs[0],tex.outputs[0])
        return tuple(rgb.outputs)

def receiver_map():
    """Condensation from the lower sides of the two chilled connections
    reaches the rolled lip, then splits into narrow tracks over the enamel.
    The electrical plug has only a polishing mark."""
    sheet=SurfaceMap(-.6,SEAT-.47,1.2,.94,.00125)
    rng=random.Random(SEED+65)
    for i,x in enumerate(base.PLUG_X):
        for j in range(15):
            a=rng.uniform(-pi,pi)
            # Sweeps of a tool outside the circular land, interrupted by
            # bolt heads and the flats at the ends of the common casting.
            r=rng.uniform(.123,.165)
            k=1 if j%4 else 0
            span=rng.uniform(.20,.50)
            for t in np.linspace(0,1,32):
                rr=r+.007*t+rng.uniform(-.001,.001)
                sheet.mark(k,x+rr*cos(a+span*t),SEAT+rr*sin(a+span*t),
                           .0038,.0027,rng.uniform(.4,.9)*sin(pi*t)**.45)
        if i==2:
            continue
        for j in range(43 if i==0 else 29):
            a=rng.gauss(-1.26,1.10) if j%3 else rng.uniform(0,tau)
            w=rng.uniform(.009,.036)
            r=rng.uniform(.107,.142)
            sheet.mark(2,x+r*cos(a),SEAT+r*sin(a),w,w*rng.uniform(.65,1.43),
                       rng.uniform(.42,1))
        for j in range(5):
            dx=rng.uniform(-.091,.091)
            length=rng.uniform(.078,.285)
            width=rng.uniform(.008,.026)
            for t in np.linspace(0,1,37):
                dx+=rng.uniform(-.0026,.0026)
                z=SEAT-.104-t*length
                w=width*(1.-.74*t)
                sheet.mark(0,x+dx,z,w*1.1,.029,(1.-.82*t)*rng.uniform(.45,.84))
                sheet.mark(1,x+dx+w*.37,z,w*.47,.014,rng.uniform(.58,1))
    for x in (-.452,.452):
        for z in (SEAT-.342,SEAT+.342):
            sheet.mark(0,x,z,.065,.063,.96)
            sheet.mark(0,x-.003,z-.048,.022,.069,.52)
    for x in (-.322,.31):
        sheet.mark(0,x,SEAT+.275,.071,.038,.61)
    nr=np.random.default_rng(SEED+80)
    grit=sheet.ragged(nr,.009)*.22+sheet.ragged(nr,.003)*.27
    sheet.channels[2]*=np.clip(.90+grit*1.45,.05,1.45)
    sheet.channels[0]*=np.clip(1+grit*.68,.05,1.45)
    sheet.bake('Pressure and runoff')
    return sheet

def contact_finish(g,p,uv,marks,name,color,rough):
    sep=g.node('ShaderNodeSeparateXYZ',-11)
    g.put(sep.inputs[0],uv)
    soil,wet,salt=marks.sample(g,sep.outputs[0],sep.outputs[2],-9)
    tarnish=g.mix('MULTIPLY',soil,color,s._rgba('71685B'),0)
    fresh=g.mix('MIX',g.op('MULTIPLY',wet,.60,0),tarnish,
                s._rgba('B3BCC0' if name=='bed' else '86857B'),1)
    g.put(p.inputs['Base Color'],g.mix('MIX',salt,fresh,s._rgba('EEF4F3'),2))
    gloss=g.op('SUBTRACT',rough,g.op('MULTIPLY',wet,.18,0),1)
    g.put(p.inputs['Roughness'],g.op('ADD',gloss,g.op('MULTIPLY',salt,.34,1),2))
    if name=='bed':
        g.put(p.inputs['Metallic'],g.clip(salt,0,1,.78,.03,2))
    g.put(p.inputs['Coat Weight'],wet)
    p.inputs['Coat IOR'].default_value=1.34
    p.inputs['Coat Roughness'].default_value=.115
    b=g.node('ShaderNodeBump',2)
    b.inputs['Strength'].default_value=.62
    b.inputs['Distance'].default_value=.0028
    g.put(b.inputs['Height'],salt)
    g.put(b.inputs['Normal'],p.inputs['Normal'].links[0].from_socket)
    g.put(p.inputs['Normal'],b.outputs[0])
    p.location=(820,300)
    g.tree.nodes['Material Output'].location=(1180,300)


def tide_marks(m):
    """A photographed, fine wipe pattern. Streaks follow the local Z axis.
    Keep the coat faint on new paint, stronger where the tools reached."""
    import assets
    source=bpy.data.images.load(assets.path('acg_surfaceimperfections003','color'),check_existing=False)
    source.name='FROST_Wipe pattern'
    source.colorspace_settings.name='Non-Color'
    source.pack()
    m['receiver']=m['skin'].copy()
    m['receiver'].name='FROST_White receiver'
    m['bed']=m['satin'].copy()
    m['bed'].name='FROST_Machined bed'
    marks=receiver_map()
    m['bed'].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=s._rgba('686F71')
    m['polished']=s._Kit('FROST_Hardware').mat('Pressure land','EAEBE6',.83,.20,noise=61,bump=.00019)
    m['phosphate']=s._Kit('FROST_Hardware').mat('Hard anodise','535B5E',.75,.35,noise=21,bump=.00037)
    for name,size,amount in (('receiver',1.34,.68),('bed',.99,.51),('wash',.85,.34)):
        mat=m[name]
        tree=mat.node_tree
        p=tree.nodes['Principled BSDF']
        g=FinishGraph(tree)
        tc=g.node('ShaderNodeTexCoord',-11)
        tc.object=base.root('BASE_V.SIC.Datum')
        uv=tc.outputs['Object']
        sc=g.node('ShaderNodeVectorMath',-10)
        sc.operation='MULTIPLY'
        g.put(sc.inputs[0],uv)
        g.put(sc.inputs[1],(1/size,1/size,1/size))
        tex=g.node('ShaderNodeTexImage',-9)
        tex.image=source
        tex.projection='BOX'
        tex.projection_blend=.03
        g.put(tex.inputs['Vector'],sc.outputs[0])
        smear=tex.outputs[0]
        f=g.clip(smear,.04,.59,0,amount,-7)
        wide=g.noise(uv,7,-9,3,(1.,1.,.44))
        weight=g.clip(wide,.27,.7,.04,.26,-7)
        factor=g.op('ADD',f,weight,-6)
        # The landing plate keeps a small tide mark under the nickel and
        # localized dark pressure rings underneath the four dished washers.
        if name=='receiver':
            sep=g.node('ShaderNodeSeparateXYZ',-10)
            g.put(sep.inputs['Vector'],uv)
            x=g.op('ABSOLUTE',sep.outputs['X'],0,-9)
            z=g.op('SUBTRACT',sep.outputs['Z'],SEAT,-9)
            h=g.op('ABSOLUTE',z,0,-8)
            dx=g.op('SUBTRACT',x,.452,-7)
            dz=g.op('SUBTRACT',h,.342,-7)
            dd=g.op('ADD',g.op('MULTIPLY',dx,dx,-6),g.op('MULTIPLY',dz,dz,-6),-5)
            d=g.clip(dd,.0016,.008,.53,0,-4)
            drip=g.clip(z,-.166,-.365,.32,0,-6)
            drip=g.op('MULTIPLY',drip,g.clip(z,-.153,-.178,0,1,-6),-5)
            drip=g.op('MULTIPLY',drip,g.clip(x,.387,.492,1,0,-6),-4)
            factor=g.op('ADD',factor,g.op('ADD',d,drip,-3),-2)
        orig=p.inputs['Base Color'].default_value[:]
        color=g.mix('MULTIPLY',factor,orig,s._rgba('958573'),-1)
        g.put(p.inputs['Base Color'],color)
        g.put(p.inputs['Roughness'],g.clip(smear,.01,.59,.32,.61,-1))
        if name in ('bed','receiver'):
            contact_finish(g,p,uv,marks,name,color,p.inputs['Roughness'].links[0].from_socket)
        else:
            p.location=(318,311)
            tree.nodes['Material Output'].location=(678,299)

def pad_mounts(b, m, rng):
    """Cupped washers and four nuts with small crescents of tool wear."""
    for j,(u,v) in enumerate(((-1,1),(1,1),(-1,-1),(1,-1))[:N_MOUNT]):
        x,z = u*.452,SEAT+v*.342
        ph=rng.random()*tau
        y=PANEL
        for i in range(2):
            a=ph+pi*i
            b.turned(x,z,[(.053+.004*i,y+.0006),(.041,y+.001)],m['phosphate' if i else 'tool'],
                     n=11,phase=a,span=rng.uniform(1.55,2.84))
        b.turned(x,z,[(.042,y-.002),(.042,y+.005),(.038,y+.009),(.012,y+.009)],
                 (m['bond'],m['edge'],m['alloy']),n=28)
        b.turned(x,z,[(.032,y+.007),(.032,y+.025),(.026,y+.030),(.013,y+.030)],
                 (m['satin' if j!=3 else 'blue'],m['edge'],m['dural']),6,ph)
        b.turned(x,z,[(.0135,y+.027),(.0135,y+.034),(.010,y+.036)],
                 (m['alloy'],m['satin']),16,ph,cap=True)

def pad_wear(b, m, rng):
    """Enamel nicked on a few corners while fitting the clamps."""
    for x,d,w,h in ((-.518,-.243,.010,.042),(.361,.406,.049,.009),
                    (.500,-.372,.015,.024),(-.400,.323,.025,.012)):
        points=[]
        for i in range(17):
            a=i*tau/17
            scale=rng.uniform(.57,1.23)
            points.append((x+w*cos(a)*scale,PANEL+.00045,SEAT+d+h*sin(a)*scale))
        b.face(b.loop(points[::-1]),m['phosphate'])

def keyway(b, x, z, w, h, y, m):
    """Small transverse access slot. A shouldered keeper bears on each side."""
    b.panel(x,z,w,h,h*.45,[(y-.002,.002),(y+.007,0),(y+.013,.005)],
            (m['bond'],m['dural']))
    b.panel(x,z,w-.012,h-.012,h*.35,[(y+.012,.001),(y+.014,.003)],m['rubber'])
    b.panel(x,z-.003,w-.047,h-.022,h*.21,[(y+.013,0),(y+.016,.003)],m['tool'])

def receiver_trim(b, m, rng):
    y=PANEL
    # Shoulder and bedding compound visible between the plate edges.
    for v in (-1,1):
        b.panel(0,SEAT+.412*v,.731,.018,.007,
                [(y-.003,0),(y+.006,.002),(y+.009,.003)],(m['wash'],m['lip']),2)
    for x in (-.319,.319):
        keyway(b,x,SEAT+.289,.123,.046,y,m)
    # Where the rolled edge turns under, a recessed gasket at the tray.
    b.panel(0,SEAT-.188,.795,.036,.012,[(y-.001,.002),(y+.003,.002)],
            m['bond'],2)
    # Two short ribs pressed out of the pan below the common land.
    for x in (-.158,.158):
        b.panel(x,SEAT-.266,.048,.177,.021,
                [(y-.004,0),(y+.005,.006),(y+.011,.014)],
                (m['patch'],m['lip']))
    # Captive bolts locating the nickel casting. No raised shoulder gets
    # near the three circular seating faces.
    for x in (-.428,-.155,.155,.428):
        for sgn in (-1,1):
            z=SEAT+sgn*(.118 if abs(x)>.2 else .136)
            b.turned(x,z,[(.021,y+.008),(.021,y+.012),(.017,y+.014)],
                     (m['alloy'],m['bond']),16,cap=True)
            b.turned(x,z,[(.014,y+.013),(.014,y+.018),(.011,y+.020)],
                     (m['tool'],m['dural']),6,rng.random()*pi,cap=True)
    # Milled edge of the short rolled drip lip.
    b.panel(0,SEAT-.189,.773,.016,.006,[(y-.001,.002),(y+.015,0),(y+.019,.003)],
            (m['tool'],m['lip']),2)
    for u in (-1,1):
        b.panel(.512*u,SEAT,.027,.256,.013,
                [(y-.002,.005),(y+.011,.006)],m['patch'],n=2)

def service_pad(parent, m):
    rng=random.Random(SEED+1)
    x,mid,z=base.SEAT_CENTRE
    w,t,h=base.SEAT_DIMS
    y=PANEL
    b=Batch()
    b.panel(x,z,w,h,.070,[(mid-t/2,.016),(y-.057,.015),(y-.054,.006)],m['alloy'])
    b.panel(x,z,w,h,.070,[(y-.057,.012),(y-.046,.007)],m['bond'])
    b.panel(x,z,w,h,.070,[(y-.047,.008),(y-.042,0),(y-.012,0),(y-.004,.004),(y,.016)],
            (m['satin'],m['patch'],m['lip'],m['receiver']))
    seat=b.emit('Seat',parent,origin=base.SEAT_CENTRE)
    b=Batch()
    # A land of dull nickel, keyed into the pad, common to the three bores.
    b.panel(x,z,.981,.357,.073,[(y-.002,0),(y+.005,0),(y+.009,.006)],
            (m['gasket'],m['edge'],m['bed']))
    receiver_trim(b,m,rng)
    pad_mounts(b,m,rng)
    pad_wear(b,m,rng)
    b.emit('Seat.Keepers',parent)
    return seat

def flange(b, x, m, rng):
    """Eight bored holes in each ring. Counterbore floors and screw heads
    are below the bearing face. No raised heads in the withdrawal path."""
    z=SEAT
    r=base.SEAT_R
    bolt=base.BOLT_CIRCLE_R
    y=FACE
    outer=r-.00035
    bore=base.PLUG_R+.0015
    inner=bore+.002
    n=10*N_BOLTS
    # The male shoulder starts at radius 118.98 mm. Keep a true bearing
    # strip outside it, with a narrow bevel leading onto the cylindrical wall.
    idx=base.PLUG_X.index(x)
    b.turned(x,z,[(r-.006,PANEL+.006),(r,PANEL+.014),(r,y-.013),
                  (r-.002,y-.011),(r-.002,y-.008),(r,y-.006),(r,y-.0007),(outer,y)],
             [m[k] for k in ('phosphate','satin','alloy','gasket','alloy','dural','edge')],n)
    b.turned(x,z,[(inner,y),(bore,y-.002),(bore,CONTACT)],(m['edge'],m['alloy']),n)
    for j in range(N_BOLTS):
        a=tau*j/N_BOLTS
        da=pi/N_BOLTS
        cx=x+bolt*cos(a)
        cz=z+bolt*sin(a)
        # Subdivide the annulus into sectors. Wrap the top face around
        # the fastener so the shoulder really is recessed.
        perimeter=[]
        for rad,sgn in ((outer,1),(inner,-1)):
            for k in range(11):
                u=a+sgn*(k/5-1)*da
                perimeter.append((x+rad*cos(u),y,z+rad*sin(u)))
            perimeter.append((x+bolt*cos(u),y,z+bolt*sin(u)))
        phi=[atan2(zz-cz,xx-cx) for xx,_,zz in perimeter]
        last=b.loop(perimeter)
        for rr,dy,mat in ((.00745,0,None),(.0068,.001,'edge'),(.0068,.0065,'socket')):
            row=b.loop((cx+rr*cos(u),y-dy,cz+rr*sin(u)) for u in phi)
            if mat is None:
                # Distinct sectors where the carrier has wiped clean the old land.
                bright=((0,1,5),(3,4,7),(1,3,5))[idx]
                mat='polished' if j in bright else ('satin','dural','blue')[idx]
            b.bridge(last,row,m[mat])
            last=row
        b.face(last[::-1],m['socket'])
        b.turned(cx,cz,[(.0059,y-.006),(.0059,y-.002),(.0049,y-.0013),(.0027,y-.0013),
                         (.0027,y-.0045)],
                 [m[k] for k in ('socket','tool','bond','socket')],6,rng.random()*pi,cap=True)

def sockets(parent, m):
    rng=random.Random(SEED+2)
    for i,x in enumerate(base.PLUG_X):
        b=Batch()
        flange(b,x,m,rng)
        r=base.PLUG_R+.0015
        y=CONTACT
        z=SEAT
        # Pressed O-rings, three widths of wiped track.
        r1=(.074,.079,.071)[i]
        b.turned(x,z,[(r,y-.00025),(r-.005,y-.00025),(r-.007,y-.0016),(r1+.003,y-.0016),
                       (r1,y),(r1-.002,y-.002),(r1-.003,PANEL+.009)],
                 [m[k] for k in ('burnish','rubber','gasket','rubber','edge','socket')],56)
        b.turned(x,z,[(r-.001,y),(r-.004,y)],m['edge'],
                 n=27,phase=rng.random()*tau,span=(2.7,3.2,1.7)[i])
        back=PANEL+.011
        b.turned(x,z,[(r1,back-.001),(r1,back)],m['socket'],48,cap=True)
        if i==0: # non-return poppet in a concentric seat
            b.turned(x,z,[(.054,back),(.050,y-.013),(.042,y-.010),(.038,y-.012),(.038,back)],
                    [m[k] for k in ('alloy','dural','brass','socket')],36)
            b.turned(x,z,[(.027,back),(.026,y-.009),(.018,y-.006)],
                    (m['tool'],m['edge']),24,cap=True)
            b.turned(x,z,[(.014,y-.007),(.0125,y),(.009,y),(.007,y-.003)],
                     (m['phosphate'],m['polished'],m['tool']),24,cap=True)
        elif i==1:
            # Guard sits behind two stays. The turn of their exposed bevel
            # distinguishes the open air duct from the poppet beside it.
            b.turned(x,z,[(.076,back),(.076,y-.009),(.072,y-.007),(.068,y-.010),(.068,back)],
                     (m['phosphate'],m['tool'],m['dural'],m['alloy']),48)
            for j in range(-4,5):
                h=2*math.sqrt(.071**2-(j*.014)**2)
                b.panel(j*.014,z,.0045,h,.0019,[(back,0),(back+.005,0)],m['tool'],n=1)
            for sign in (-1,1):
                b.panel(0,z+sign*.027,.139,.010,.004,
                        [(back+.004,0),(y-.013,0),(y-.010,.003)],(m['phosphate'],m['satin']),n=1)
        else:
            # Twelve ferrules in a keyed phenolic insert. Each opening is
            # on the corresponding male pin, with the bellmouth at CONTACT.
            b.turned(x,z,[(.061,back),(.061,y-.011),(.057,y-.007),(.053,y-.007),
                          (.051,y-.012)],(m['phosphate'],m['dural'],m['brass'],m['alloy']),48)
            b.turned(x,z,[(.053,back),(.053,y-.009),(.049,y-.006)],
                     (m['alloy'],m['rubber']),40,cap=True)
            for count,rad,clock in TERMINALS:
                for j in range(count):
                    a=radians(clock)+j*tau/count
                    b.turned(x+rad*cos(a),z+rad*sin(a),
                             [(.0088,y-.007),(.0088,y-.0015),(.0078,y),(.0046,y),
                              (.0036,y-.0013),(.0036,y-.0059)],
                             (m['bond'],m['burnish'],m['brass'],m['tool'],m['socket']),10,cap=True)
        # Short rubbed arcs on the turned wall, below the parting plane.
        for j in range(5):
            u=(.63,3.20,5.13)[i]+j*1.8+rng.uniform(-.4,.4)
            yy=y-.013+rng.uniform(-.003,.002)
            b.turned(x,z,[(base.SEAT_R-.0006,yy-.003),
                          (base.SEAT_R+.00055,yy-.0016),
                          (base.SEAT_R+.00055,yy+.0018),
                          (base.SEAT_R-.0006,yy+.0025)],
                     m['polished' if j%2 else 'phosphate'],n=9,phase=u,span=rng.uniform(.25,.64))
        b.emit('Seat.'+('Pneumatic','Conditioning','Electrical')[i], parent,origin=(x,FACE,z))


# Vents and telemetry


def vents(parent, m):
    for xyz in base.VENTS:
        x,y,z=xyz
        a,r=atan2(y,x),hypot(x,y)
        b=Batch()
        b.turned(0,z,[(.246,R-.011),(.246,R+.033),(.236,R+.046),(.206,R+.046),
                      (.196,R+.060),(.175,R+.068),(.175,r-.051),(.184,r-.048),
                      (.184,r-.012),(.176,r),(.151,r),(.145,r-.007),(.145,r-.089)],
                 [m[k] for k in ('patch','skin','patch','wash','lip','skin','alloy','patch',
                                  'skin','edge','alloy','socket')],n=48)
        b.turned(0,z,[(.149,r-.096),(.149,r-.088)],m['socket'],n=48,cap=True)
        for j in range(-4,5):
            w=2*math.sqrt(.144**2-(j*.030)**2)
            b.panel(0,z+j*.030,w,.006,.002,[(r-.069,0),(r-.041,.0004)],m['bond'],n=1)
        b.panel(0,z,.010,.290,.003,[(r-.040,0),(r-.032,.002)],m['alloy'],n=2)
        for j in range(8):
            q=(j+.5)*tau/8
            b.turned(.220*cos(q),z+.220*sin(q),
                     [(.012,R+.044),(.012,R+.054),(.010,R+.056)],
                     (m['alloy'],m['dural']),6,q,cap=True)
        b.emit('Vent',parent,a)

def telemetry_paint(parent, m):
    """Bath-darkened aerial base. Retain the original dielectric panel
    under the sealing bead. Keep the four close faces below the service
    plate in contrast."""
    k=s._Kit('FROST_Bay')
    edge=m['bay edge']=k.mat('Ceramic bed','898981',.64,.41,noise=16,bump=.00068)
    face=m['bay face']=k.mat('Aerial','32302E',.16,.38,noise=24,bump=.00044)
    darken_rain(edge,.66,13)
    darken_rain(face,.74,23)
    # A damp crescent where water pins at the lower edge of the cap.
    # This is local to the dark dielectric, away from the brighter socket.
    g=FinishGraph(face.node_tree)
    p=g.tree.nodes.get('Principled BSDF')
    uv=g.node('ShaderNodeTexCoord',-9).outputs['Object']
    sep=g.node('ShaderNodeSeparateXYZ',-8)
    g.put(sep.inputs[0],uv)
    speck=g.noise(uv,52.,-6,3,(1.,1.,.38))
    drip=g.noise(uv,12.,-6,3,(1.,1.,.7))
    low=g.op('ADD',sep.outputs['Z'],g.clip(drip,.31,.72,-.052,.029,-5),-4)
    smear=g.clip(low,-.023,-.114,0.,.99,-3)
    film=g.op('MULTIPLY',smear,g.clip(speck,.34,.62,.04,1.,-3),-2)
    g.put(p.inputs['Coat Weight'],film)
    p.inputs['Coat Roughness'].default_value=.093
    p.inputs['Coat IOR'].default_value=1.345
    c=p.inputs['Base Color']
    g.put(c,g.mix('MIX',film,c.links[0].from_socket,s._rgba('4A5053'),-1))
    # Small water beads are partly flattened against the metal.
    bead=m['pinned']=k.mat('Dew on ceramic','737D81',.25,.13,noise=42,bump=.00019)
    coat=bead.node_tree.nodes['Principled BSDF']
    coat.inputs['Coat Weight'].default_value=1.
    coat.inputs['Coat Roughness'].default_value=.074
    coat.inputs['Coat IOR'].default_value=1.333
    for ob in parent.children:
        if ob.name.startswith('BASE_V.Telemetry'):
            assign_local(ob,edge)
        if ob.name.startswith('BASE_V.Aerial'):
            assign_local(ob,face)
            if ob.location.y>4.:
                mod=ob.modifiers.new('FROST_Ceramic roundover','BEVEL')
                mod.width=.005
                mod.segments=2
                mod.harden_normals=True

def telemetry(parent, m):
    """Dress the shared telemetry housings facing the two cameras."""
    rng=random.Random(SEED+3)
    housings=[o for o in parent.children if o.name.startswith('BASE_V.Telemetry')]
    # Use actual centres. The cardinal meridians each have a pair of bays.
    def at_angle(a):
        return min(housings,key=lambda o:abs(atan2(o.location.y,o.location.x)-a))
    for i,a in enumerate((pi/2+.51,pi/2-.51,-.51,pi-.51)[:N_TELEM]):
        ob=at_angle(a)
        x,y,z=ob.location
        r=hypot(x,y)+.047
        a=atan2(y,x)
        b=Batch()
        # Flanged bed on corrugations, sealing compound, four corner screws.
        b.panel(0,z,.435,.453,.047,[(R-.004,.012),(R+.030,0),(R+.041,.006)],
                (m['alloy'],m['tool' if i!=1 else 'satin']))
        b.panel(0,z,.404,.424,.028,[(R+.040,0),(R+.048,.004)],m['bond'])
        b.panel(0,z,.305,.345,.018,[(r-.002,0),(r+.012,.006)],m['rubber'])
        b.panel(0,z,.274,.321,.011,[(r+.009,0),(r+.016,.004)],m['tool'])
        for u in (-1,1):
            for v in (-1,1):
                b.turned(.163*u,.171*v+z,[(.017,r-.001),(.017,r+.003),(.010,r+.006)],
                         (m['alloy'],m['bond']),12,cap=True)
                b.turned(.163*u,.171*v+z,[(.009,r+.005),(.009,r+.011)],m['dural'],
                         6,rng.random()*pi,cap=True)
        # Rain lip and thin joint below the aerial's ceramic cap.
        b.panel(0,z+.182,.255,.021,.008,[(r-.001,0),(r+.033,.004)],m['satin'])
        b.panel(0,z-.163,.226,.012,.005,[(r+.009,0),(r+.018,.002)],m['bond'])
        if i<2:
            # Fine meniscus under the projecting ceramic. Stronger on
            # the sheltered side, with two beads pinning at the corners.
            for cx,span,thick in ((-.048,.068,.006),(.034,.023,.003),
                                   (.072,.024,.008),(.108,.009,.004)):
                prev=None
                for j in range(9):
                    u=(j-4)/4
                    w=thick*(1. if i==0 else .58)*(.05+math.sqrt(1.-u*u))
                    xx=cx+u*span
                    row=b.loop((xx,r+.015+d*w,z-.149+h*w)
                               for d,h in ((-.20,-1.22),(.85,-1.09),(1.17,-.48),
                                           (.98,.24),(.44,.58)))
                    if prev: b.bridge(row,prev,m['pinned'],True,closed=False)
                    prev=row
            # One small pendant still held against the underside of the
            # sealed frame, directly over the channel followed by the drop.
            if i==0:
                prev=None
                for h,radius in ((-.218,.001),(-.215,.006),(-.208,.0095),
                                 (-.199,.009),(-.187,.003),(-.182,.001)):
                    row=b.loop((-.163+radius*cos(tau*j/8),
                                r-.001+.77*radius*sin(tau*j/8),z+h) for j in range(8))
                    if prev: b.bridge(row,prev,m['pinned'],True)
                    else: b.face(row[::-1],m['pinned'])
                    prev=row
        b.emit('Telemetry',parent,a)


# The fluted skins, circumferential joints and motor beds


def unroll(g,sep,ix):
    theta=g.op('ARCTAN2',sep.outputs['Y'],sep.outputs['X'],ix)
    return g.op('MULTIPLY',R,g.op('SUBTRACT',theta,pi/2,ix+1),ix+2)

def run_mask():
    """Unroll only the skins that face the tower. Sources are the lock band,
    the saddle, rain edges at the ceramic panels and the umbilical seal."""
    sheet=SurfaceMap(-4.50,39.04,9.,6.60,.004)
    rng=np.random.default_rng(SEED+92)
    spacing=PITCH*R
    seam=base.FACTORY_JOINT
    def run(channel,z0,length,w,gain):
        # mm-scale turns along a pressed valley, with a short cleaner
        # centreline and a ragged trail of dried residue to one side.
        x=spacing*(channel-56+rng.uniform(.595,.861))
        r,c=sheet.rect(x,z0-.5*length,.087,length*.52)
        t=np.clip((z0-sheet.z[r,None])/length,0,1)
        def field(n):
            return np.interp(t,np.linspace(0,1,n),rng.normal(0,1,n))
        dx=sheet.x[c]-x-np.clip(.004*field(9)+.0018*field(36),-.013,.013)
        width=np.maximum(.002,w*(1.-.86*t**.67)*(1.+.19*field(29)+.11*field(75)))
        fade=np.minimum(1,(1-t)*14)*np.minimum(1,t*42)
        film=np.exp(-(dx/width)**2)*np.clip(1.19-.77*t+.14*field(30),0,1)
        drain=np.exp(-(dx/(width*.57+.002))**2)*np.clip(.88+.28*field(26),.24,1)
        bank=np.exp(-((dx+width*.65)/(.0036+width*.19))**2)
        deposit=(bank+.32*drain)*np.clip(.48+.36*field(29),0,1)*np.minimum(1,.6+t)
        for k,trace in enumerate((film,drain,deposit)):
            old=sheet.channels[k,r,c]
            np.maximum(old,trace*gain*fade,out=old)

    # The established wet paths pick up a softer, older run beneath them.
    for i,z,length in DRAINS+WET_LINES:
        run(i,z,min(1.49,max(length*1.21,.33)),rng.uniform(.021,.043),rng.uniform(.81,1.))
    for indices,z,cap in (
            ((37,43,47,49,50,60,64,68,69,76,78,82),base.RING[0]-.028,.51),
            ((38,40,45,48,54,55,57,58,78,81),44.396,1.46),
            ((42,43,46,49,57,58,61,66,72,79,80,81),seam,1.96),
            ((52,55,58,59),SEAT-.41,1.41),
            ((36,37,72,73,75),SEAT+.27,1.32)):
        for i in indices:
            run(i,z,rng.uniform(.30,cap),rng.uniform(.018,.045),rng.uniform(.48,1.))

    # Below two overlaps, water sits behind the caulked return. Vary
    # just how much has dried at each joint between adjoining panels.
    for z0 in (40.426,44.395):
        for i in range(31,86):
            x=(i+.71-56)*spacing
            z=z0+rng.uniform(-.0013,.0013)
            sheet.mark(0,x,z,.112,.008,rng.uniform(.63,1.),.36)
            sheet.mark(1,x,z-.006,.104,.008,rng.uniform(.13,.86),.40)
            sheet.mark(2,x,z+.007,.080,.004,rng.uniform(.09,.53))
            if rng.random()<.30:
                sheet.mark(0,x,z-.049,.027,rng.uniform(.035,.106),rng.uniform(.13,.40))
    # Shade under clamp pads, the fastened receiver and its neighbours.
    for x,z,hw,hh in ((0.,SEAT,.57,.447),(-2.565,41.58,.215,.222),
                      (2.565,41.58,.215,.222),(0,43.97,.275,.99),
                      (-.80,seam,.05,.09),(.80,seam,.05,.09)):
        r,c=sheet.rect(x,z,hw+.15,hh+.33)
        u=np.maximum(0,np.abs(sheet.x[c]-x)-hw+.035)
        h=sheet.z[r,None]-z
        v=np.maximum(0,np.abs(h)-hh+.035)
        bed=np.hypot(u,v)
        stained=np.exp(-bed*25.)*(.56+.32*(h<0))
        previous=sheet.channels[0,r,c]
        np.maximum(previous,stained,out=previous)
        for j in range(11):
            # Tool rub around the wrench flats. Keep it intermittent.
            side=rng.choice((-1,1))
            zz=z+rng.uniform(-hh,hh)
            sheet.mark(2,x+side*hw,zz,rng.uniform(.017,.088),
                       rng.uniform(.006,.021),rng.uniform(.17,.61))

    # Cold sweating at the heels. Fine, granular edge at the air boundary.
    limit=round(.66/sheet.step)
    dist=sheet.z[:limit,None]-TOP
    line=edge_height(pi/2+sheet.x/R)-TOP
    air=np.exp(-np.maximum(0,dist-line)*8.9)
    grain=sheet.ragged(rng,.010)[:limit]
    salts=air*np.clip(.88+.37*grain+.41*sheet.ragged(rng,.062)[:limit],0,1)
    sheet.channels[2,:limit]=np.maximum(sheet.channels[2,:limit],salts)
    sheet.channels[1,:limit]=np.maximum(sheet.channels[1,:limit],air*.62)
    sheet.channels[0]*=np.clip(.94+.20*sheet.ragged(rng,.023),.20,1.3)
    sheet.channels[2]*=np.clip(.90+.54*sheet.ragged(rng,.007),.04,1.5)
    sheet.bake('Condensation at the shoulders')
    return sheet


def fluted_finish():
    """Condensation, axial runoff and powder on the ribbed paint. Applied
    only to the private copies of the shared white and roll finishes."""
    tree=bpy.data.node_groups.new('FROST_Warm and cold ends','ShaderNodeTree')
    for direct in ('INPUT','OUTPUT'):
        for name,kind in (('Paint','Color'),('Gloss width','Float')):
            tree.interface.new_socket(name=name,in_out=direct,socket_type='NodeSocket'+kind)
    tree.interface.new_socket(name='Moisture',in_out='OUTPUT',socket_type='NodeSocketFloat')
    g=FinishGraph(tree)
    gi=g.node('NodeGroupInput',0)
    go=g.node('NodeGroupOutput',16)
    co=g.node('ShaderNodeTexCoord',0).outputs['Object']
    sep=g.node('ShaderNodeSeparateXYZ',1)
    g.put(sep.inputs[0],co)
    z=sep.outputs['Z']
    coarse=g.noise(co,2.8,2,4,(1,1,.54))
    drag=g.noise(co,14.,2,4,(1.,1.,.108))
    grain=g.noise(co,47.,2,2.5)
    # Wide variations in sheen on the pressed panels. Flow gathers below
    # the upper double band and drains down a smaller set of channels.
    met=g.clip(coarse,.21,.78,.86,1.05,3)
    streak=g.clip(drag,.38,.76,0,1,3)
    width=g.op('ADD',gi.outputs[1],g.clip(coarse,.25,.72,-.10,.13,3),4)
    joint=g.op('SUBTRACT',base.RING[0],z,2)
    drip=g.op('MULTIPLY',g.clip(joint,0,.73,1.,0,3),
              g.clip(joint,-.06,.15,0,1,3),4)
    grey=g.op('MULTIPLY',streak,g.clip(drip,0,1,.17,.64,5),6)
    basecol=g.mix('MULTIPLY',1,gi.outputs[0],met,4)
    axial=g.mix('MULTIPLY',grey,basecol,s._rgba('908D84'),7)
    # Read the last inches of chilled metal as a broken halo of moisture.
    # Scatter broad cool tarnish and finer, much whiter frost grains.
    margin=g.op('SUBTRACT',z,TOP,3)
    band=g.op('ADD',margin,g.clip(coarse,.23,.79,-.092,.092,3),4)
    rough=g.op('ADD',band,g.clip(grain,.25,.75,-.093,.093,4),5)
    films=g.clip(band,.085,.53,1,0,5)
    wet=g.op('MULTIPLY',films,g.clip(streak,0,1,.14,.77,5),6)
    frost=g.clip(rough,.018,.157,1,0,6)
    powder=g.op('MULTIPLY',frost,g.clip(grain,.25,.77,.021,.36,6),7)
    whitened=g.mix('MIX',powder,axial,s._rgba('D9E2E6'),8)
    marks=run_mask()
    u=unroll(g,sep,2)
    soil,water,salt=marks.sample(g,u,z,6)
    under=g.mix('MULTIPLY',soil,whitened,s._rgba('978D80'),11)
    # Water darkens enamel. On carbon the faint mineral edge catches
    # more sky than the surrounding paint, particularly at the rib feet.
    heel=g.clip(margin,.025,.31,.35,.105,9)
    residue=g.op('MULTIPLY',salt,heel,11)
    g.put(go.inputs[0],g.mix('MIX',residue,under,s._rgba('B9BCB8'),12))
    runoff=g.op('MAXIMUM',wet,water,11)
    gloss=g.op('SUBTRACT',width,g.op('MULTIPLY',runoff,.295,12),13)
    g.put(go.inputs[1],g.op('MAXIMUM',gloss,.115,14))
    g.put(go.inputs[2],g.op('ADD',runoff,g.op('MULTIPLY',grey,.49,12),13))
    return tree

def tint_skirt(mat, group):
    tree=mat.node_tree
    p=tree.nodes['Principled BSDF']
    coat=tree.nodes.new('ShaderNodeGroup')
    coat.node_tree=group
    p.location=(390,270)
    tree.nodes['Material Output'].location=(811,270)
    coat.location=(45,195)
    coat.width=236
    coat.inputs[0].default_value=p.inputs['Base Color'].default_value
    tree.links.new(p.inputs['Roughness'].links[0].from_socket,coat.inputs[1])
    for i,name in enumerate(('Base Color','Roughness','Coat Weight')):
        tree.links.new(coat.outputs[i],p.inputs[name])
    p.inputs['Coat Roughness'].default_value=.17
    p.inputs['Coat IOR'].default_value=1.35

def skirt_metal(parent, group):
    """Keep the actual 224-flute roll masks. Each locally copied material has a
    small range of gloss. Use a fresh copy for the interstage."""
    rng=random.Random(SEED+9)
    skin=base.root('BASE_V.'+('Forward skirt' if parent.name.endswith('SIC.Datum') else 'Split skirt'))
    data=skin.data
    if len(data.polygons)!=4*N_RIB:
        raise ValueError('Expected four faces per shared skirt flute on '+skin.name)
    if data.users>1:
        data=data.copy()
        data.name='FROST_'+skin.name[7:]
        skin.data=data
    idx=np.zeros(len(data.polygons),dtype=np.int32)
    data.polygons.foreach_get('material_index',idx)
    for i,shared in enumerate(list(data.materials)):
        for j in range(3):
            m=shared.copy()
            m.name='FROST_'+skin.name[7:]+'.'+shared.name[7:]+str(j)
            p=m.node_tree.nodes.get('Principled BSDF')
            c=p.inputs['Base Color']
            c.default_value=tuple(v*((.84,1.,1.17) if i==0 else (.88,.99,1.066))[j] for v in c.default_value[:3])+(1,)
            rr=next(node for node in m.node_tree.nodes if node.type=='MAP_RANGE')
            shift=(-.055,.01,.053)[j]
            rr.inputs[3].default_value+=shift
            rr.inputs[4].default_value+=shift
            tint_skirt(m,group)
            if j==0:
                data.materials[i]=m
            else:
                data.materials.append(m)
    which=1
    next_sheet=0
    for j in range(N_RIB):
        if j>=next_sheet:
            which=rng.choices((0,1,2),(.25,.50,.25))[0]
            next_sheet=j+rng.randint(2,6)
        for k in range(4):
            l=j*4+k
            idx[l]=((0,2,3),(1,4,5))[idx[l]][which]
    data.polygons.foreach_set('material_index',idx)
    mod=skin.modifiers.new('FROST_Pressed radii','BEVEL')
    mod.limit_method='ANGLE'
    mod.angle_limit=.56
    mod.width=.0031
    mod.segments=2
    mod.harden_normals=True

def strakes(parent, m):
    z=base.FACTORY_JOINT
    r=R+.040
    b=Batch()
    rolled(b,[(z-.010,r-.001),(z-.008,r+.003),(z+.004,r+.003),
              (z+.009,r+.001),(z+.012,r-.001)],
           (m['bond'],m['alloy'],m['satin'],m['dural']),N_RIB*2,smooth=True)
    # Short flashes of worn plating on the upper shoulder, with gaps.
    rng=random.Random(SEED+4)
    for u in (63,74,79,82,95,104,106,119,128)[:N_GLINTS]:
        a=radians(u)
        span=rng.uniform(.012,.054)
        rolled(b,[(z-.003,r+.0026),(z-.001,r+.0048),(z+.005,r+.0048),(z+.009,r+.0005)],
               (m['alloy'],m['polished'],m['dural']),10,(a,a+span))
    b.emit('Factory joint',parent)
    # Pairs of bridging clips at quarter-panel boundaries.
    for i in range(N_CLIPS):
        a=(i//2)*pi/2+(-1 if i%2 else 1)*.159
        b=Batch()
        b.panel(0,z+.008,.108,.176,.018,[(r-.022,.003),(r+.005,0),(r+.011,.004)],m['alloy'])
        b.panel(0,z+.008,.084,.151,.017,[(r+.009,0),(r+.018,.004)],
                m['blue' if i in (2,3) else 'satin'])
        for k in (-1,1):
            b.turned(0,z+.008+k*.048,[(.017,r+.017),(.017,r+.026),(.013,r+.029)],
                     (m['bond'],m['dural']),6,rng.uniform(0,pi),cap=True)
        b.emit('Clip',parent,a)
    for j,ix in enumerate((42,49,61,62,67,75,81)[:N_RIB_FEET]):
        a=PITCH*(ix+.225)
        b=Batch()
        # Scuffed foot of a pressed rib near the wet step.
        z_foot=TOP+rng.uniform(.124,.163)
        b.panel(0,z_foot,.042,rng.uniform(.105,.175),.014,
                [(R+.020,0),(R+.027,.004),(R+.030,.009)],
                (m['tool'],m['bond' if ix>=56 else 'wash']),2)
        for sign in (-1,1):
            # Pair of flush heads, most at the limit of resolution.
            b.turned(0,z_foot+.031*sign,[(.010,R+.029),(.009,R+.033),(.007,R+.036)],
                     (m['bond'],m['satin' if j%3 else 'dural']),10,cap=True)
        b.emit('RibFoot',parent,a)

def overlap_heads(parent,ring,m):
    """Shallow painted heads on the seam returns. Sit the shanks on the
    lower flats between corrugations, never bridge an open flute."""
    rng=random.Random(SEED+105)
    k=s._Kit('FROST_Fittings')
    dark=k.mat('Reworked edge','414344',.24,.46,noise=31,bump=.00032)
    for p,r,z in ((parent,R-.004,40.426),(ring,R+.003,44.395)):
        b=Batch()
        for i in range(35,85):
            a=(i+.723)*PITCH+rng.uniform(-.00050,.00050)
            h=z+.038+rng.uniform(-.0015,.0015)
            black=56<=i<84
            bore=rng.uniform(.011,.014)
            color=(rng.choice((dark,m['black head'],m['rolled'])) if black
                   else rng.choice((m['lip'],m['patch'],m['wash'])))
            # Scuffed at two splice repairs, mostly painted over at assembly.
            scuffed=i in (50,51,61,77,78,79)
            prev=None
            for radius,d in ((bore*1.27,-.002),(bore*1.18,.0018),(bore,.003),(bore*.74,.006)):
                row=b.loop(point(r+d,a+radius*cos(tau*j/7)/r,h+radius*sin(tau*j/7)) for j in range(7))
                if prev:
                    lip=m['phosphate'] if scuffed else color
                    b.bridge(row,prev,m['gasket' if black else 'tool'] if d<.003 else lip)
                prev=row
            b.face(row,color)
        b.emit('Splice heads',p)


def band_finish(parent, ring, m):
    """Two rows of punched holes at the first cut. The common drawing has
    a solid turned band and flat hexagons. Keep their centres, add seating
    washers to the visible arc, darken the slot between the two shoulders."""
    z=base.RING[0]
    rng=random.Random(SEED+41)
    k=s._Kit('FROST_Ring')
    band=k.mat('Enameled seam','DCD9CD',.23,.39,noise=14,bump=.0005)
    darken_rain(band,.74,24)
    for par in (parent,ring):
        for o in par.children:
            if not o.name.startswith(('BASE_V.Strake','BASE_V.Studs')):
                continue
            if abs(o.data.vertices[0].co.z-z)>.16:
                continue
            if o.name.startswith('BASE_V.Strake'):
                assign_local(o,band)
            else:
                # Each head retains its common azimuth and bolt circle.
                assign_local(o,m['alloy'])
                for tag in ('satin','tool','bond','phosphate','dural'):
                    o.data.materials.append(m[tag])
                for j in range(6,len(o.data.polygons),7):
                    o.data.polygons[j].material_index=rng.choices((0,1,2,3,4,5),weights=(6,1,3,2,2,1))[0]
                # Lightly break the exposed edges of the existing hex heads.
                # Keep the same seating and washer centres. Each nut tightens
                # at an independent clock angle on the top and bottom circle.
                caps=Batch()
                for j in range(len(o.data.vertices)//12):
                    vs=[o.data.vertices[j*12+l] for l in range(12)]
                    c=sum((v.co for v in vs[6:]),vs[6].co*0.)/6
                    a=atan2(c.y,c.x)
                    if not .83<a<2.43: continue
                    rad=hypot(c.x,c.y)
                    turn=rng.uniform(-.52,.52)
                    radius=(vs[6].co-c).length
                    prev=None
                    for k in range(3):
                        row=[]
                        for l in range(6):
                            ang=l*pi/3+turn
                            dx,dz=radius*cos(ang),radius*sin(ang)
                            if k<2:
                                v=vs[6*k+l]
                                ri=rad if k else rad-radius*.90
                                v.co=(ri*cos(a)-dx*sin(a),ri*sin(a)+dx*cos(a),c.z+dz)
                                if k==1: row.append(v.co[:])
                            else:
                                ri=rad+.0048
                                row.append((ri*cos(a)-dx*.69*sin(a),ri*sin(a)+dx*.69*cos(a),c.z+dz*.69))
                        if k==1:
                            prev=caps.loop(row)
                        if k==2:
                            upper=caps.loop(row)
                            mat=rng.choice(('satin','satin','dural','tool','edge'))
                            caps.bridge(upper,prev,m[mat])
                            face=o.data.polygons[j*7+6]
                            caps.face(upper,o.data.materials[face.material_index])
                o.data.update()
                caps.emit('Dressed heads',par)
    b=Batch()
    rolled(b,[(z-.029,R+.038),(z-.022,R+.046),(z-.015,R+.047),
              (z-.012,R+.042),(z+.002,R+.040),(z+.005,R+.048),
              (z+.011,R+.052),(z+.019,R+.048)],
           [m[t] for t in ('plate','satin','alloy','gasket','bond','lip','patch')],
           365,smooth=False)
    b.emit('Separation flange',ring)
    for par,r,h,n,rad in ((parent,R+.044,z-.056,N_RIB,.013),
                           (ring,R+.051,z+.049,256,.017)):
        b=Batch()
        # Washers are 35–44 mm OD around the existing machined heads.
        for j in range(n):
            a=(j+.5)*tau/n
            if not .70<a<2.78:
                continue
            corner=rng.uniform(.4,.8)
            prev=None
            for rr,dr in ((rad*1.43,-.001),(rad*1.43,.0018),
                          (rad*1.19,.0035),(rad*.89,.0035)):
                row=b.loop(point(r+dr,a+rr*cos(q*tau/8+corner)/r,h+rr*sin(q*tau/8+corner))
                           for q in range(8))
                if prev:
                    if rr<rad:
                        surf=m['tool']
                    elif dr>.003:
                        surf=m[rng.choice(('satin','tool','dural','blue'))]
                    else:
                        surf=m['wash']
                    b.bridge(row,prev,surf)
                prev=row
        b.emit('Washers',par)

def canted_saddle(saddle, motor):
    """Seat the upper and lower straps on a tapered support. The stock
    rectangular block engulfs the head of the motor and misses its foot.
    Keep the outside limits and pivots of both shared parts unchanged."""
    pitch=-motor.rotation_euler.y
    axis=hypot(*motor.location[:2])-hypot(*saddle.location[:2])
    top=.818
    bottom=-.940
    dz=saddle.location.z-motor.location.z
    hi=axis-(dz+top)*math.tan(pitch)-.165/cos(pitch)
    slope=(hi-.1675)/(top-bottom)
    for vert in saddle.data.vertices:
        v=vert.co
        v.y*=.795
        if v.z>0:
            v.z=top
            if v.x>0:
                v.x=hi
    for mod in saddle.modifiers:
        if mod.type=='BEVEL':
            mod.width=.008
    saddle.data.update()
    # Press flat mounting heels into the rear quadrant of both existing
    # straps. Intersect the plane of the bed in canted motor coordinates.
    for strap in motor.children:
        if not strap.name.startswith('BASE_V.Clamp'):
            continue
        if strap.data.users>1:
            strap.data=strap.data.copy()
            strap.data.name='FROST_'+strap.name.removeprefix('BASE_V.')
        for vert in strap.data.vertices:
            if vert.co.x<-.115:
                h=strap.location.z+vert.co.z
                x=hi-axis-slope*(top+dz)+h*(sin(pitch)+slope*cos(pitch))
                vert.co.x=x/(cos(pitch)-slope*sin(pitch))-.002
        strap.data.update()


def band_locks(motor,m):
    """Dress only the pair of canted bands above the receiver. The pressed
    return lies over the existing strap. Its keeper clears the socket line."""
    rng=random.Random(SEED+93)
    b=Batch()
    # Case laps and the return at the edge of the small ablative nozzle.
    for z in (-.991,1.008):
        rolled(b,[(z-.016,.154),(z-.014,.161),(z-.009,.162),
                  (z,.161),(z+.004,.161),(z+.006,.150)],
               (m['tool'],m['wash'],m['patch'],m['satin'],m['lip']),36,smooth=True)
    rolled(b,[(-1.222,.158),(-1.222,.173),(-1.217,.174),
              (-1.206,.170),(-1.204,.163)],
           (m['phosphate'],m['dural'],m['tool'],m['alloy']),36,smooth=True)
    arc=(-1.85,2.18)
    for i,z in enumerate((-.82,.79)):
        # Backing strips peep out on the pressure side of each cinch.
        rolled(b,[(z-.049,.157),(z-.047,.163),(z-.035,.166),(z-.029,.166)],
               (m['wash'],m['bond'],m['alloy']),32,arc,True)
        for sgn in (-1,1):
            h=z+sgn*.026
            rolled(b,[(h-.005,.174),(h-.003,.178),(h+.001,.179),(h+.005,.175)],
                   (m['alloy'],m['satin'],m['dural']),34,arc,True)
        # Muted edges on the matched straps. A new piece of cooler stock
        # at the upper lock where a spanner has burnished the corner.
        c=Batch()
        c.panel(0,z,.132,.064,.012,[(.159,.003),(.183,0),(.188,.004)],
                (m['phosphate'],m['blue' if i else 'satin']),2)
        c.panel(.003,z,.014,.055,.005,[(.186,.001),(.192,.002)],m['bond'],1)
        for sign in (-1,1):
            x=sign*.039
            c.turned(x,z,[(.018,.187),(.018,.191),(.015,.194)],
                     (m['gasket'],m['alloy']),14,cap=True)
            c.turned(x,z,[(.012,.193),(.012,.202),(.009,.205)],
                     (m['tool'],m['dural']),6,rng.uniform(0,pi),cap=True)
        c.emit('Motor clamp',motor,azimuth=(1.29,1.21)[i])
    b.emit('Motor case laps',motor)


def ring_supports(ring, m):
    """Local paint on the existing ullage pods and mechanical beds on the
    skirt side of the joint. Keep the supplied external envelope unchanged."""
    rng=random.Random(SEED+38)
    k=s._Kit('FROST_Ring')
    m['case']=k.mat('Case','E5E1D4',.12,.43,noise=13,bump=.00054)
    m['plate']=k.mat('Plate','C4C3BA',.32,.42,noise=11,bump=.00069)
    m['strap']=k.mat('Stainless strap','A7A89F',.64,.35,noise=16,bump=.0008)
    for tag in ('case','plate','strap'):
        darken_rain(m[tag],.52 if tag=='plate' else .42,13)
    # Small ring-shaped shadows on the white enamel next to each clamp.
    t=m['case'].node_tree
    p=t.nodes['Principled BSDF']
    g=FinishGraph(t)
    co=g.node('ShaderNodeTexCoord',-10).outputs['Object']
    sep=g.node('ShaderNodeSeparateXYZ',-9)
    g.put(sep.inputs[0],co)
    z=sep.outputs['Z']
    d=g.op('ABSOLUTE',g.op('ADD',z,.015,-7),0,-6)
    dist=g.op('ABSOLUTE',g.op('SUBTRACT',d,.805,-5),0,-4)
    stain=g.clip(dist,.032,.069,.69,0,-3)
    stain=g.op('ADD',stain,g.clip(d,.985,1.017,0,.38,-3),-2)
    g.put(p.inputs['Base Color'],g.mix('MULTIPLY',stain,p.inputs['Base Color'].links[0].from_socket,
                                       s._rgba('605948'),-1))
    motors=[o for o in ring.children if o.name.startswith('BASE_V.Ullage')]
    for pivot in ring.children:
        if pivot.name.startswith('BASE_V.Ullage'):
            for ob in pivot.children:
                if not ob.name.startswith("BASE_V."): continue
                tag=ob.name.split('.')[1]
                key={'Motor':'case','Clamp':'strap','Cap':'patch','Exit':'alloy'}.get(tag)
                if key:
                    assign_local(ob,m[key])
        if not pivot.name.startswith('BASE_V.Saddle'):
            continue
        assign_local(pivot,m['plate'])
        motor=min(motors,key=lambda o:(o.location-pivot.location).length)
        canted_saddle(pivot,motor)
        if motor.location.y>5.:
            band_locks(motor,m)
        x,y,z=pivot.location
        a=atan2(y,x)
        b=Batch()
        # Stamped flange with a thin dark bedding compound underneath.
        b.panel(0,z,.553,1.986,.080,[(R-.009,.008),(R+.039,.001)],m['alloy'])
        b.panel(0,z,.541,1.972,.074,[(R+.037,.007),(R+.046,0),(R+.052,.007)],
                (m['wash'],m['patch']))
        for sign in (-1,1):
            b.panel(.193*sign,z,.044,1.848,.017,[(R+.048,.002),(R+.086,.010)],m['satin'])
            for dz in (-.834,-.669,.034,.684,.817):
                b.turned(.234*sign,z+dz,[(.020,R+.050),(.020,R+.057),(.017,R+.060)],
                         (m['bond'],m['satin']),12,cap=True)
                b.turned(.234*sign,z+dz,[(.012,R+.059),(.012,R+.071),(.009,R+.073)],
                         (m['alloy'],m['dural']),6,rng.random()*pi,cap=True)
        b.emit('Saddle bed',ring,a)

def lap_seams(parent, ring, m):
    """Sparse double rows of paint-filled rivets at the panel overlaps.
    Most carry the same topcoat as the sheet beneath them."""
    rng=random.Random(SEED+35)
    k=s._Kit('FROST_Hardware')
    m['rolled']=k.mat('Roll splice','202226',.09,.41,noise=6,bump=.0004)
    m['black head']=k.mat('Dark rivet','28282B',.21,.41,noise=11,bump=.0006)
    for par,r,intervals in ((parent,R-.004,((TOP+.13,base.FACTORY_JOINT-.035),)),
                             (ring,R+.003,((base.RING[0]+.094,base.RING[1]-.097),))):
        for j in (41,49,62,69,79,90):
            a=(j+.718)*PITCH
            black=(j//(N_RIB//8))%2==0
            b=Batch()
            for z0,z1 in intervals:
                b.panel(0,.5*(z0+z1),.061,z1-z0,.010,
                        [(r-.004,0),(r+.004,.002),(r+.006,.005)],
                        m['rolled' if black else 'patch'],1)
                n=round((z1-z0)/.143)
                for i in range(n):
                    z=z0+(z1-z0)*(i+.48)/n+rng.uniform(-.002,.002)
                    x=.010 if i%2 else -.010
                    choice=('black head' if black else 'wash') if rng.random()<.31 else ('black' if black else 'lip')
                    b.turned(x,z,[(.010,r+.005),(.009,r+.010),(.006,r+.012)],
                             m[choice],n=7,cap=True)
            b.emit('Riveted lap',par,a)


# The oxygen tank and both cold edges


def noise1(rng, u, n):
    """One turn, band-limited, independent of how many samples are requested."""
    v=rng.standard_normal(n)
    u=np.asarray(u)*n
    i=np.floor(u).astype(int)
    f=u-i
    f=f*f*(3-2*f)
    return (1-f)*v[i%n]+f*v[(i+1)%n]

def noise2(rng, u, h, nx, ny):
    v=rng.standard_normal((ny+1,nx))
    x,y=u*nx,np.clip(h.astype(float)*ny,0,ny-.00001)
    i,j=np.floor(x).astype(int),np.floor(y).astype(int)
    dx,dy=x-i,y-j
    return ((1-dx)*((1-dy)*v[j,i%nx]+dy*v[j+1,i%nx])+
            dx*((1-dy)*v[j,(i+1)%nx]+dy*v[j+1,(i+1)%nx]))

def patch(a, center, radius):
    """Arc-length distance to angular anchor, returned as a soft mask."""
    d=(a-radians(center)+pi)%tau-pi
    return np.exp(-.5*(R*d/radius)**2)

def pressure_field():
    """Compressed pockets beneath a porous upper crust. A few shallow
    hairlines and thin fingers descend off the retaining band. Keep the
    underlying blanket intact even at the deepest indentation."""
    sheet=SurfaceMap(-4.48,35.34,8.96,4.08,.004)
    rng=np.random.default_rng(SEED+87)
    # Distances measured down from the retaining band. Small families,
    # predominantly in the first half metre or at the next weld.
    pockets=(
        (60.,.19,.16,.11),(62.,.24,.082,.18),(66.2,.88,.24,.17),
        (71.3,.28,.21,.096),(73.6,.37,.19,.079),(74.7,.42,.092,.092),
        (80.7,.12,.21,.17),(81.7,.27,.092,.18),(84.9,1.37,.21,.27),
        (89.,.76,.16,.09),(90.5,.79,.105,.094),(93.5,.18,.19,.14),
        (97.5,.46,.12,.17),(96.2,.32,.075,.115),(101.8,.12,.115,.18),
        (105.9,1.92,.15,.18),(107.6,2.10,.094,.108),(108.1,.29,.21,.12),
        (113.6,.20,.127,.135),(115.5,.33,.178,.072),(119.8,.67,.112,.06),
        (124.1,.76,.26,.118),(124.6,.87,.12,.124),(127.3,.066,.18,.246),
        (132.2,.53,.08,.148),(133.5,1.26,.137,.168))
    # The pockets coalesce in the direction of working of the metal.
    w=sheet.ragged(rng,.094)
    mid=sheet.ragged(rng,.034)
    fine=sheet.ragged(rng,.012)
    micro=sheet.ragged(rng,.0058)
    tooth=.36*w+.25*mid+.150*fine+.084*micro
    compact,ridge,stress=sheet.channels
    for a,d,rx,rz in pockets:
        x,z=R*radians(a-90),TOP-d
        rows,cols=sheet.rect(x,z,rx*2.1,rz*2.1)
        dz=(sheet.z[rows,None]-z)/rz
        dx=(sheet.x[cols]-x)/rx+rng.uniform(-.42,.42)*dz
        q=.77-np.hypot(dx,dz)+tooth[rows,cols]
        # Break up the floor, losing the outline on the warmer side.
        q-=np.maximum(0,dx)*.194
        thin=np.clip(1.72*q,0,1.)*rng.uniform(.41,.84)
        thin*=np.clip(.44+.22*mid[rows,cols]-.16*fine[rows,cols],.12,.91)
        bank=np.exp(-((q+.028)*7.)**2)
        view=compact[rows,cols]
        np.maximum(view,thin,out=view)
        view=ridge[rows,cols]
        np.maximum(view,bank*.57,out=view)

    # Compression is easiest to see right under the skirt. The lower
    # pockets are insulated by a thicker, quieter blanket of later frost.
    envelope=np.clip((sheet.z[:,None]-37.08)/1.83,.15,1.)
    compact*=envelope
    ridge*=.24+.76*envelope
    # A fine pressure crease over the last welded course. The snow
    # underneath remains white. Its lower edge is softer and intermittent.
    distance=sheet.z[:,None]-38.37+.013*w+.008*mid+.003*fine
    join=np.exp(-(distance/.019)**2)*np.clip(.46+.39*w+.22*mid,0,1)
    ridge+=np.exp(-((distance+.017)/.051)**2)*.48
    stress+=join*.29

    for a in (63,68,82,82.5,83,95.8,96.1,98,103.6,106,118.9,119.5,127.5,133):
        x=R*radians(a-90)
        width=rng.uniform(.011,.034)
        length=rng.uniform(.18,.71)
        for t in np.arange(0,length,.008):
            x+=rng.normal(0,.0018)
            radius=width*rng.uniform(.75,1.25)*(1-.70*t/length)
            sheet.mark(0,x,TOP-t,radius,.021,(1-t/length)*rng.uniform(.61,.86))
            sheet.mark(1,x+radius,TOP-t,radius*.41,.011,rng.uniform(.31,.79))
    # Short incipient fissures. One end bedded at a scallop or weld,
    # each line closes back into white rime. Never cut through the skin.
    def craze(x,z,heading,length,size,fork):
        dx,dz=cos(heading),sin(heading)
        for t in np.arange(.0,length,.004):
            x+=dx*.004+rng.normal(0,.0016)
            z+=dz*.004+rng.normal(0,.0016)
            if rng.random()<.074:
                a=heading+rng.uniform(-.82,.82)
                dx,dz=cos(a),sin(a)
            amp=min(1,(1-t/length)*2.8)
            sheet.mark(2,x,z,size*.98,size,amp*rng.uniform(.62,1.))
            sheet.mark(1,x+.006,z+.007,size*1.22,size,amp*.55)
            if fork and rng.random()<.018:
                craze(x,z,heading+rng.choice((-1,1))*.86,length*.28,size*.68,False)
    for a,depth,heading,length in ((73,.32,-.5,.51),(94,.04,-1.25,.48),
                                    (103,.135,-2.32,.30),(109,.28,-.8,.24),
                                    (121,.74,-2.79,.69),(128,.10,-1.07,.39)):
        craze(R*radians(a-90),TOP-depth,heading,length,.0064,True)

    # Porosity under the overhang and remnants of refrozen spray. Outside
    # this footprint the common vehicle finish takes over without a seam.
    h=TOP-sheet.z[:,None]
    shoulder=np.exp(-np.maximum(0.,h)*3.5)
    halo=.285+shoulder*.30+np.maximum(0.,.28-h*.095)
    stress*=np.clip(.39+.20*fine+.18*w,.05,.70)
    # Shallow pips and veins visible in raking light under the shoulder,
    # the finest snow grading off gradually down the cylindrical wall.
    firn=np.clip(.39*w+.45*mid+.62*fine+.56*micro-.30,0,1)
    compact+=firn*.47*halo
    compact+=np.maximum(0,.39*mid+.31*fine+.29*micro-.23)*halo*.65
    ridge+=np.maximum(0.,.44*fine+.46*micro-.052)*halo
    edge=np.clip((sheet.x[None,:]+4.48)*3.,0,1)*np.clip((4.48-sheet.x[None,:])*3.,0,1)
    sheet.channels*=edge*np.clip((sheet.z[:,None]-35.34)*3.,0,1)
    sheet.bake('Porosity of the outer rime')
    return sheet

def frost_finish(tree,marks):
    g=FinishGraph(tree)
    p=tree.nodes.get('Principled BSDF')
    coord=g.node('ShaderNodeTexCoord',-14)
    coord.object=base.root('BASE_V.SIC.Datum')
    sep=g.node('ShaderNodeSeparateXYZ',-13)
    g.put(sep.inputs[0],coord.outputs['Object'])
    u=unroll(g,sep,-12)
    thin,bank,score=marks.sample(g,u,sep.outputs[2],-8)
    color=p.inputs['Base Color']
    old=color.links[0].from_socket if color.is_linked else color.default_value[:]
    dry=g.mix('MULTIPLY',thin,old,s._rgba('C0C9CD'),0)
    hard=g.mix('MIX',bank,dry,s._rgba('F5F6F5'),1)
    g.put(color,g.mix('MULTIPLY',score,hard,s._rgba('C1C9C9'),2))
    cavity=g.op('ADD',g.op('MULTIPLY',thin,.78,0),score,1)
    lift=g.op('SUBTRACT',bank,cavity,2)
    b=g.node('ShaderNodeBump',3)
    b.inputs['Strength'].default_value=.73
    b.inputs['Distance'].default_value=.009
    g.put(b.inputs['Height'],lift)
    g.put(b.inputs['Normal'],p.inputs['Normal'].links[0].from_socket)
    g.put(p.inputs['Normal'],b.outputs[0])
    rough=p.inputs['Roughness']
    g.put(rough,g.op('SUBTRACT',rough.links[0].from_socket,g.op('MULTIPLY',thin,.24,2),3))
    p.location=(980,170)
    tree.nodes['Material Output'].location=(1330,150)


def ice_materials(ice, m):
    """Use a private copy of shared.rime for the solid crust. The slight
    change of value over the welds is much more legible than fine pores."""
    marks=pressure_field()
    for name,scale,bump,rough,shade in (
            ('Body',17,.0085,.762,'E9F0F1'),
            ('Crest',23,.009,.73,'EBF1F1'),
            ('Lace',48,.005,.56,'E2EAEC'),
            ('BlueIce',29,.005,.38,'CBD6D8')):
        mat=ice.data.materials[0].copy()
        mat.name='FROST_'+name
        m[name]=mat
        tree=mat.node_tree
        nd=tree.nodes
        link=tree.links.new
        p=nd.get('Principled BSDF')
        p.inputs['Base Color'].default_value=s._rgba(shade)
        rr=next(node for node in nd if node.type=='MAP_RANGE')
        rr.inputs[3].default_value=rough-.21
        rr.inputs[4].default_value=min(1,rough+.21)
        n=next(node for node in nd if node.type=='TEX_NOISE' and node.inputs['Scale'].default_value<20)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=5.1
        big=next(node for node in nd if node.type=='BUMP' and node.inputs['Distance'].default_value>.01)
        big.inputs['Distance'].default_value=bump
        if name=='Body':
            small=next(node for node in nd if node.type=='TEX_NOISE' and node!=n)
            small.inputs['Scale'].default_value=66.
            small_bump=next(node for node in nd if node.type=='BUMP' and node!=big)
            small_bump.inputs['Distance'].default_value=.0034
            small_bump.inputs['Strength'].default_value=.63
            v=nd.new('ShaderNodeAttribute')
            v.attribute_name='FROST_Thermal'
            v.location=(-880,415)
            mix=nd.new('ShaderNodeMixRGB')
            mix.location=(-330,394)
            mix.inputs[1].default_value=s._rgba('DCE4E5')
            mix.inputs[2].default_value=s._rgba('F1F3F2')
            link(v.outputs['Fac'],mix.inputs[0])
            link(mix.outputs[0],p.inputs['Base Color'])
        if name in ('Body','Crest'):
            frost_finish(tree,marks)
    ice.data.materials[0]=m['Body']
    return marks

def tank(ice, m):
    # Retain all of the original topology, adhesion data, solid back and
    # animation. The local scene is entirely before the shedding threshold.
    if ice.data.users>1:
        ice.data=ice.data.copy()
        ice.data.name='FROST_Oxygen tank'
    marks=ice_materials(ice,m)
    data=ice.data
    v=np.empty(3*len(data.vertices),dtype=np.float32)
    data.vertices.foreach_get('co',v)
    v=v.reshape((-1,s.ICE_BELTS[0][1],3))
    x,y,z=v[:,:,0],v[:,:,1],v[:,:,2]
    a=np.arctan2(y,x).astype(float)
    u=a/tau
    rng=np.random.default_rng(SEED+21)
    h=(z-FIRST_COLD)/(TOP-FIRST_COLD)
    w=noise2(rng,u,h,36,17)
    mid=noise2(rng,u,h,125,61)
    fine=noise2(rng,u,h,316,140)
    cold=np.zeros_like(u)
    for angle,zc,span,depth in ((65,38.8,.71,.84),(84,37.8,.94,.88),
                               (99,38.24,.67,1.15),(132,38.91,.53,.56))[:N_THERMAL]:
        cold+=patch(a,angle,span)*np.exp(-.5*((z-zc+.115*mid)/depth)**2)
    # Wide matte field over the weldment, slightly denser rime on
    # select courses. Keep ice entirely opaque over all four flags.
    courses=(28.38,31.71,35.04,38.37)
    weld=0.
    for level in courses:
        weld+=np.exp(-((z-level+.016*mid+.024*w)/(.083+.009*fine))**2)
    cold=np.clip(.50*cold+.37+.105*w+.065*mid+.076*fine-.27*weld,0,1)
    attr=data.attributes.new('FROST_Thermal','FLOAT','POINT')
    attr.data.foreach_set('value',np.float32(cold).ravel())
    # Subtle circumferential thickening over the tank courses.
    r0=np.hypot(x,y)
    radius=R+np.clip(.035+.00155*w+.0011*mid+.00086*fine+.0042*weld+
                     .165*(r0-R-.036)+.0018*cold, .029,.044)
    # Restrict the datum vertices to a narrower range than the tightly
    # sampled, fragmentary outer lip which laps over them at each end.
    # The coarse welded courses continue under the final lip. Sink the
    # shallow pockets into the grid too, keeping the adhesive mask and
    # at least 25 mm of solid cover over the whole tank.
    col=np.rint((R*(a-pi/2)-marks.left)/marks.step).astype(int)
    row=np.rint((z-marks.bottom)/marks.step).astype(int)
    active=(col>=0)&(col<marks.w)&(row>=0)&(row<marks.h)
    thin,bank,score=marks.channels[:,row[active],col[active]]
    radius[active]=np.clip(radius[active]+.0049*bank-.0075*thin-.003*score,
                           R+.025,R+.045)
    z[0]=FIRST_COLD+.022+.007*np.clip(mid[0],-2.,2.)
    z[-1]=np.minimum(TOP-.011+.009*np.clip(mid[-1],-2.,2.),edge_height(a[-1])-.019)
    for j in (-2,-3,-4):
        z[j]=np.minimum(z[j],z[j+1]-.029)
    v[:,:,0]=radius*np.cos(a)
    v[:,:,1]=radius*np.sin(a)
    data.vertices.foreach_set('co',v.ravel())
    data.polygons.foreach_set('use_smooth',np.ones(len(data.polygons),bool))
    data.update()
    return cold

def edge_colour(surface, field):
    """Carry the thermal whitening across the overlap with the cold rims.
    The tank field is a regular grid with a little jitter in angle and Z."""
    n=len(surface.data.vertices)
    xyh=np.empty(3*n,dtype=np.float32)
    surface.data.vertices.foreach_get('co',xyh)
    x,y,z=xyh.reshape(-1,3).T
    u=np.arctan2(y,x)/tau
    h=(z-FIRST_COLD)/(TOP-FIRST_COLD)
    height,width=field.shape
    yk=np.clip(h*(height-1),0,height-1.01)
    j=yk.astype(int)
    d=yk-j
    xk=u*width
    i=np.floor(xk).astype(int)
    f=xk-i
    col0=field[j,i%width]*(1-f)+field[j,(i+1)%width]*f
    col1=field[j+1,i%width]*(1-f)+field[j+1,(i+1)%width]*f
    value=surface.data.attributes.new('FROST_Thermal','FLOAT','POINT')
    value.data.foreach_set('value',np.float32(col0*(1-d)+col1*d))

def retaining_band(parent, m):
    """Keep the retaining strake under the ice. Leave a little dry edge in the
    hollows. Only its upper outside corners are tucked beneath the buildup."""
    ob=next(o for o in parent.children if o.name.startswith('BASE_V.Strake') and
            abs(max(v.co.z for v in o.data.vertices)-(TOP+.070))<.002)
    if ob.data.users>1:
        ob.data=ob.data.copy()
        ob.data.name='FROST_Hoop'
    for v in ob.data.vertices:
        v.co.z=TOP+.012+(v.co.z-TOP-.020)*.52
        v.co.x*=.9982
        v.co.y*=.9982
    ob.data.update()
    ob.data.materials[0]=m['patch']

def edge_height(a):
    """Upper margin about the shared cold datum. The same field is used for
    the crown and fragments so the latter remain bedded in it."""
    rng=np.random.default_rng(SEED+22)
    u=np.asarray(a)/tau
    h=TOP+.043
    for n,amp in ((17,.015),(51,.013),(140,.012),(359,.016),(971,.012),(2184,.007)):
        h+=amp*noise1(rng,u,n)
    for c,w,d in ((56,.19,.043),(66,.33,.049),(75,.22,.064),(79,.10,.034),
                  (90,.17,.051),(98,.22,.059),(105,.14,.036),(116,.23,.048),
                  (123,.244,.055),(126,.095,.048),(134,.2,.050))[:N_SCALLOPS]:
        h-=patch(a,c,w)*d
    for c,w,d in ((69,.061,.099),(85,.105,.098),(103,.13,.125),
                  (111,.181,.109),(131,.081,.105))[:N_TONGUES]:
        # Each tongue tapers to a finer finger near the closest rib.
        near=round(radians(c)/PITCH-.225)
        toe=(near+.225)*PITCH
        h+=patch(a,c,w)*d*.72+patch(a,math.degrees(toe),w*.37)*d*.48
    h=np.maximum(h,TOP-.083)
    return h

def crest(parent, m, field):
    b=Batch()
    rng=np.random.default_rng(SEED+23)
    # More samples where S2 sees the crown, including a little room on
    # either side for camera changes. Steps average 5 mm here.
    n=EDGE_STEPS
    a=np.interp(np.arange(n)/n,[0,.09,.74,1],np.radians([0,45,151,360]))
    u=a/tau
    h=edge_height(a)
    w=np.clip(noise1(rng,u,103)*.7+noise1(rng,u,679)*.48,-2.,2.)
    g=np.clip(noise1(rng,u,249)*.8+noise1(rng,u,810)*.42,-2.,2.)
    heel=np.minimum(h-.122,TOP-.279+.048*w+.039*g)
    # From the bed up, over the fractured crown, back into the painted wall.
    # Rise thins toward the tips. There are no floating plates.
    prev=None
    for i,(f,rad,dr,jitter,mat) in enumerate((
            (0,.029,.001,.002,'Body'),(.23,.035,.002,.001,'Body'),
            (.49,.041,.003,.0013,'Body'),(.74,.051,.003,.002,'Body'),
            (.89,.058,.005,.003,'Crest'),(.978,.055,.004,.004,'Lace'),
            (1,.045,.003,.002,'Crest'),(.965,.030,.003,.002,'BlueIce'),
            (.94,-.006,0,.002,'Lace'))):
        zz=heel+(h-heel)*f
        rr=R+rad+dr*(.4*g+.72*w+.52*noise1(rng,u,205))+jitter*rng.uniform(-1,1,n)
        # A thinner layer at the edge of the retaining band.
        if i in (4,5,6):
            rr-=np.clip(zz-TOP-.058,0,.16)*.093
        if i in (5,6,7):
            rr+=.004*np.clip(w-.6*g,-1,1)
            zz+=.006*np.clip(g+.3*w,-1.,1.)
        if 1<i<7:
            zz+=rng.uniform(-.0038,.0038,n)
        row=b.loop(zip(rr*np.cos(a),rr*np.sin(a),zz))
        if i:
            b.bridge(row,prev,m[mat],smooth=i<5 or i==7)
        prev=row
    edge_colour(b.emit('Cold margin',parent),field)
    return b

def foot(parent, m, field):
    rng=np.random.default_rng(SEED+24)
    b=Batch()
    n=FOOT_STEPS
    a=np.arange(n)*tau/n
    h=FIRST_COLD+np.clip(.053+noise1(rng,a/tau,57)*.013+noise1(rng,a/tau,238)*.012,.012,.083)
    prev=None
    for i,(f,rad) in enumerate(((0,.024),(.07,.052),(.26,.055),(.63,.043),(1,.024))):
        rr=R+rad+rng.uniform(-.003,.003,n)
        zz=h+(FIRST_COLD+.178-h)*f
        row=b.loop(zip(rr*np.cos(a),rr*np.sin(a),zz))
        if i:
            b.bridge(row,prev,m['Crest' if i==2 else 'Body'],smooth=i!=1)
        prev=row
    edge_colour(b.emit('Intertank margin',parent),field)

def ridges(parent, m):
    """Little chords of crystalline rime advancing along the top of the band."""
    b=Batch()
    rng=np.random.default_rng(SEED+25)
    peaks=(51,56,58,61,62,64,68,76,78,82,84,85,86,89,93,94,96,101,102,103,
           105,108,111,112,114,119,123,125,129,131,135,141)
    for j,deg in enumerate(peaks[:N_RIDGES]):
        center=radians(deg+rng.uniform(-.45,.45))
        half=rng.uniform(.043,.227)
        height=rng.uniform(.025,.088)
        line=np.linspace(-1,1,21)
        a=center+line*half/R
        top=edge_height(a)
        envelope=np.sqrt(1-line**2)*rng.uniform(.65,1.16,len(a))
        dz=height*envelope
        rr=R+.048-.007*line**2
        prev=None
        for i,(f,r) in enumerate(((-.93,-.02),(-.74,.009),(-.34,.020),(.15,.018),(.41,.009),
                                  (.58,-.001),(.31,-.021),(-.93,-.02))):
            z=top-.021+f*dz+rng.uniform(-.006,.006,len(a))
            rad=rr+envelope*r+rng.uniform(-.003,.003,len(a))
            row=b.loop(zip(rad*np.cos(a),rad*np.sin(a),z))
            if i:
                b.bridge(row,prev,m['Crest' if i in (2,3,4) else 'Lace'],i<4,closed=False)
            prev=row
    b.emit('Scallops',parent)


# Ice attached to the upper margin


def lip_support(ice, bank):
    """Build a small ray index for crystal adhesion. Both source meshes
    live in the same rest frame. No scene or render dependency remains."""
    from mathutils.bvhtree import BVHTree
    # Only the upper part of the tank is needed.
    n=s.ICE_BELTS[0][1]
    h=15
    points=np.empty(len(ice.data.vertices)*3,dtype=np.float32)
    ice.data.vertices.foreach_get('co',points)
    points=points.reshape(-1,3)[-h*n:]
    faces=[]
    for j in range((h-1)*n):
        b=j+1 if (j+1)%n else j+1-n
        faces.append((j,b,b+n,j+n))
    tank=BVHTree.FromPolygons(points.tolist(),faces)
    crown=BVHTree.FromPolygons(bank.v,bank.f)
    def surface(a,z):
        orig=point(R+.12,a,z)
        aim=(-cos(a),-sin(a),0)
        hits=[tree.ray_cast(orig,aim,.14)[3] for tree in (crown,tank)]
        return R+.12-min((d for d in hits if d is not None),default=.12)
    return surface

def crystal(b, a, z, r, w, h, d, mat, rng):
    """Angular chunk built into the lip, narrow bedding course at back."""
    n=N_TOOTH
    shape=[]
    tangent=rng.uniform(-.35,.35)
    for j in range(n):
        q=tau*(j+rng.uniform(-.22,.22))/n
        u=cos(q)*rng.uniform(.66,1.24)
        v=sin(q)*rng.uniform(.73,1.10)
        shape.append((u+tangent*v,v))
    prev=None
    # Around the rim in tangent and vertical order. The nose is the last cap.
    for dr,scale in ((-1.03,.80),(-.25,1.),(0,.55)):
        row=b.loop(point(r+d*(dr+rng.uniform(-.12,.12)),a+scale*w*u/R,z+scale*h*v)
                   for u,v in shape)
        if prev:
            b.bridge(row,prev,mat)
        prev=row
    b.face(row,mat)

def crystals(parent, m, surface):
    """Crust embedded in the top 120 mm. Size falls rapidly into fines.
    Local grain undercuts the larger angular pieces and bridges to the tank."""
    rng=random.Random(SEED+31)
    b=Batch()
    centers=(51,54,58,61,63,73,76,83,84,85,87,91,94,96,100,101,102,103,
             108,109,111,115,119,127,130,131,135,142)
    angles=[]
    for i in range(N_CLUMPS):
        if i%4:
            a=radians(rng.choice(centers[:N_BLOOMS])+rng.gauss(0,1.2))
        else:
            a=radians(rng.uniform(42,159))
        angles.append(a)
    hh=edge_height(np.array(angles))
    for i,(a,h) in enumerate(zip(angles,hh)):
        scale=rng.triangular(.006,.042,.014)
        z=h-rng.uniform(.004,.084)
        # Irregular clusters. One end of each tab remains in the body.
        depth=rng.uniform(.014,.029)
        bed=surface(a,z)
        r=min(R+.077,max(R+.041,bed)+depth*.68)
        aspect=(.80,1.28,1.66,2.34)[i%4]
        crystal(b,a,z,r,scale*aspect,scale*(1.68-.49*aspect),
                max(depth+.014,r-bed+.010),m['Crest'],rng)
        for j in range(rng.randrange(2,7)):
            w=scale*rng.uniform(.24,.75)
            da=rng.gauss(0,scale)/R
            zz=z+rng.uniform(-scale,scale*1.28)
            rr=r+rng.uniform(-.008,.004)
            contact=surface(a+da,zz)
            rr=min(rr,contact+max(.010,1.25*w))
            crystal(b,a+da,zz,rr,w*1.4,w,max(depth,rr-contact+.011),
                    m[rng.choice(('Crest','Lace','Crest','Body'))],rng)
    # Loose-textured powder agglomerates cling to a few wet rib crowns.
    # The foot cuts into the metal even on the tapered sides of a flute.
    edge_rng=random.Random(SEED+102)
    for ix in (39,44,51,55,56,62,63,65,67,70,71,73,74,78,79,82):
        a=PITCH*(ix+.225)
        h0=max(edge_height(a),TOP+.029)
        n=edge_rng.randint(5,14)
        tall=edge_rng.uniform(.027,.109)
        for j in range(n):
            u=j/n
            w=edge_rng.uniform(.007,.021)*(1-.66*u)
            z=h0-.008+tall*u
            da=edge_rng.gauss(0.,.00165)
            crystal(b,a+da,z,R+.024+edge_rng.uniform(.002,.017),w,w*1.53,.056,
                    m[edge_rng.choice(('Lace','BlueIce','Crest'))],edge_rng)
    # A few crystalline fingers creeping up individual stringers.
    for ix in (34,38,41,47,51,52,57,58,62,64,65,69,74,75,82):
        a=PITCH*(ix+.225)
        h0=edge_height(a)
        high=max(TOP+.042,h0)
        n=rng.randint(4,8)
        for j in range(n):
            t=j/n
            w=rng.uniform(.008,.021)*(1-.58*t)
            z=high+j*rng.uniform(.003,.007)
            crystal(b,a+rng.uniform(-.0041,.0041),z,R+.039+w*.5,
                    w,w*1.3,.060,m['Crest' if j%3 else 'BlueIce'],rng)
    # Rime caught in short sections of the exposed metal strake. Keep
    # part of the top shoulder bright in the trough of each scallop.
    for angle in (76,96.5,99.1,119.8,123.8,128.1)[:N_CRUST_PATCHES]:
        center=radians(angle)
        extent=rng.uniform(.064,.157)
        low=edge_height(center)
        for i in range(N_PATCH_GRAINS):
            u=rng.uniform(-1,1)
            da=center+u*extent/R
            width=rng.uniform(.008,.025)*(1-.54*abs(u))
            z0=TOP+.032+(1-abs(u))*.023
            z=rng.uniform(min(low,TOP+.024)-.02,z0)
            depth=rng.uniform(.012,.029)
            r=R+.043+depth*.71
            crystal(b,da,z,r,width*1.31,width,depth+.055,
                    m[rng.choice(('Crest','Crest','Lace'))],rng)
    b.emit('Crystals',parent)

def fines(parent, m, surface):
    """Towards the tank, fingers of coarser frost give way to broken grains.
    The white mass below the crown remains unmarked."""
    rng=random.Random(SEED+33)
    b=Batch()
    count=0
    while count<N_FINES:
        a=radians(rng.uniform(46.,154.))
        d=min(.50,.066+rng.expovariate(8.5))
        group=rng.randint(4,16)
        for i in range(group):
            da=a+rng.gauss(0,.0088)
            z=TOP-max(.052,rng.gauss(d,.032))
            rad=surface(da,z)
            grain=rng.triangular(.0035,.019,.006)
            size=grain*(1-min(.52,d*.8))
            offset=rng.uniform(.29,.91)*size
            r=min(rad+offset,R+.077)
            crystal(b,da,z,r,size*1.52,size*.864,max(.009,2.4*offset),
                    m[rng.choice(('Crest','Body','Crest','Lace'))],rng)
            count+=1
            if count>=N_FINES:
                break
    b.emit('Fines',parent)


# Water held against the metal  /  LIFE owns airborne drops


def dew_finish(m):
    k=s._Kit('FROST_Wet')
    for name,col in (('ivory','C9C8C1'),('graphite','19191B')):
        mat=m[name]=k.mat(name,col,.04,.36,noise=14,bump=.0001)
        p=mat.node_tree.nodes.get('Principled BSDF')
        p.inputs['Coat Weight'].default_value=.96
        p.inputs['Coat Roughness'].default_value=.096
        p.inputs['Coat IOR'].default_value=1.333
    mat=m['water']=k.mat('Held drop','E4EAE9',0,.083)
    p=mat.node_tree.nodes.get('Principled BSDF')
    p.inputs['Transmission Weight'].default_value=.96
    p.inputs['IOR'].default_value=1.333

    # A little scattered skylight in the aerated heads, clear tails.
    moving=m['creep']=mat.copy()
    moving.name='FROST_Aerated meniscus'
    top=moving.node_tree.nodes['Principled BSDF']
    top.inputs['Transmission Weight'].default_value=.81
    top.inputs['Roughness'].default_value=.104

def teardrop(b, a, z, w, length, mat, base_r=R-.005):
    # Flattened capillary drop with a pointed tail, bedded into a rib valley.
    prev=None
    for dz,rad in ((-.53,.14),(-.43,.81),(-.28,1.),(.09,.76),(.39,.35),(.51,.04)):
        row=b.loop(point(base_r+w*.83*cos(j*tau/10)*rad,
                         a+(w/R)*sin(j*tau/10)*rad,z+length*dz) for j in range(10))
        if prev:
            b.bridge(row,prev,mat,True)
        else:
            b.face(row[::-1],mat)
        prev=row
    b.face(row,mat)

def running_film(material,bright):
    """A sliding meniscus leaves a freshly reflective trail. The leading
    edge and the attached drop use the same station keys and interpolation."""
    mat=material.copy()
    mat.name='FROST_New film'
    tree=mat.node_tree
    g=FinishGraph(tree)
    coord=g.node('ShaderNodeTexCoord',-9)
    coord.object=base.root('BASE_V.SIC.Datum')
    sep=g.node('ShaderNodeSeparateXYZ',-8)
    g.put(sep.inputs[0],coord.outputs['Object'])
    station=g.node('ShaderNodeValue',-8)
    station.label='Height of leading drop'
    d=g.op('SUBTRACT',sep.outputs['Z'],station.outputs[0],-7)
    wet=g.clip(d,-.008,.021,0.,1.,-6)
    thick=g.clip(d,.04,.28,1.,.25,-6)
    edge=g.op('MULTIPLY',wet,thick,-5)
    p=tree.nodes['Principled BSDF']
    paint=p.inputs['Base Color']
    shade='807E75' if bright else '555C5D'
    g.put(paint,g.mix('MIX',edge,paint.default_value[:],s._rgba(shade),-4))
    g.put(p.inputs['Roughness'],g.clip(d,-.006,.015,.42,.115,-3))
    g.put(p.inputs['Coat Weight'],wet)
    return mat,station.outputs[0]

def drop_at_seat(parent,m):
    """A gather under the drain lip, then one intermittent slip down the
    enamel. The sealant at the bottom arrests it just short of the corner."""
    b=Batch()
    teardrop(b,pi/2,0,.009,.029,m['creep'],base_r=PANEL-.0009)
    drop=b.emit('Seat.Dew',parent)
    b=Batch()
    mat,tip=running_film(m['ivory'],True)
    path=((-23,.195),(14,.208),(35,.210),(48,.219),(55,.300),
          (60,.322),(75,.324),(82,.341),(89,.399),(96,.402),(121,.404))
    def horizontal(d):
        return -.275+.004*math.tanh((d-.254)/.026)-.008*math.tanh((d-.349)/.013)
    prev=None
    rng=random.Random(SEED+63)
    for i in range(21):
        d=.192+.215*i/20
        w=rng.uniform(.004,.009)
        row=b.loop((horizontal(d)+w*q,PANEL+r,SEAT-d)
                   for q,r in ((1,-.0007),(.74,.001),(0,.0022),(-.81,.0011),(-1,-.0007)))
        if prev: b.bridge(prev,row,mat,True,closed=False)
        prev=row
    b.emit('Seat.Track',parent)
    for f,d in path:
        frame=base.frame_at(base.time_at(f,'S2'))
        drop.location=(horizontal(d),0,SEAT-d)
        drop.keyframe_insert('location',frame=frame)
        tip.default_value=SEAT-d
        tip.keyframe_insert('default_value',frame=frame)
    drop.animation_data.action.name=drop.name+'.Slip'
    mat.node_tree.animation_data.action.name=mat.name+'.Run'


def cling(parent, material, index, z0, pts, tip):
    """Surface-bound trickle. Moves downhill in two short slips, with
    surface tension arresting the meniscus each time. No airborne drops."""
    rng=random.Random(SEED+54+index)
    b=Batch()
    teardrop(b,0,0,rng.uniform(.0106,.0128),rng.uniform(.040,.051),material,base_r=R-.003)
    teardrop(b,.00048,.030,.005,.037,material,base_r=R-.004)
    o=b.emit('Condensation',parent)
    # Small menisci stick to paint for different times between releases.
    paths=(
        ((-24,.050),(5,.081),(18,.31),(26,.38),(48,.39),(54,.43),
         (65,.62),(72,.65),(91,.66),(112,.94),(122,.95)),
        ((-21,.1),(5,.13),(15,.19),(42,.204),(49,.225),(64,.76),
         (75,.79),(89,.81),(104,.83),(126,.831)),
        ((-12,.018),(14,.074),(23,.28),(40,.49),(69,.54),(74,.56),
         (82,.59),(95,.84),(107,.874),(122,.875)))
    path=paths[MOBILE.index(index)]
    for jj,(frame,t) in enumerate(path):
        f0,lo=path[max(0,jj-1)]
        f1,hi=path[min(len(path)-1,jj+1)]
        # The head elongates as it lets go. Keep its heel buried.
        o.scale.z=.93+min(.51,(hi-lo)/(f1-f0)*20.)
        # Trigger the slips with the departing carrier on the S2 clock.
        # In the earlier, wide view these same drops are still attached.
        frame=base.frame_at(base.time_at(frame,'S2'))
        u=t*(len(pts)-1)
        j=int(u)
        a=(1-u+j)*pts[j][0]+(u-j)*pts[j+1][0]
        o.rotation_euler.z=a
        o.location.z=z0-t*(z0-pts[-1][1])
        tip.default_value=o.location.z
        tip.keyframe_insert('default_value',frame=frame)
        o.keyframe_insert('scale',index=2,frame=frame)
        o.keyframe_insert('location',index=2,frame=frame)
        o.keyframe_insert('rotation_euler',index=2,frame=frame)
    o.animation_data.action.name=o.name+'.Slip'
    tip.id_data.animation_data.action.name=o.name+'.Fresh track'

def dribbles(parent, m):
    rng=random.Random(SEED+53)
    dew_finish(m)
    drop_at_seat(parent,m)
    b=Batch()
    beads=Batch()
    for i,(ix,z0,length) in enumerate(DRAINS[:N_DRAINS]):
        a0=PITCH*(ix+.72)
        mat=m['graphite' if (ix//(N_RIB//8))%2==0 else 'ivory']
        n=int(25+length*22)
        pts=[]
        width=rng.uniform(.0058,.0126)
        if i in MOBILE:
            mat,tip=running_film(mat,ix<56)
            width=.0148
        da=rng.uniform(-.006,.006)
        for j in range(n):
            t=j/(n-1)
            da=min(.015,max(-.015,da+rng.uniform(-.0029,.0029)))
            a=a0+da/R
            z=z0-length*t
            w=width*rng.uniform(.72,1.18)*(1-.56*t)
            pts.append((a,z,w))
        last=None
        # Build a meniscus with thickness falling to zero on both sides.
        for a,z,w in pts:
            row=b.loop(point(R-.004+d*w,a+f*w/R,z)
                       for f,d in ((-1,-.2),(-.75,.22),(0,.29),(.75,.22),(1,-.2)))
            if last:
                b.bridge(last,row,mat,True,closed=False)
            last=row
        for _ in range(rng.randrange(2,7)):
            a,z,w=rng.choice(pts)
            teardrop(beads,a+rng.uniform(-.002,.002),z,.0038,rng.uniform(.008,.020),m['water'])
        if i in MOBILE:
            cling(parent,m['creep'],i,z0,pts,tip)
    b.emit('Drain lines',parent)
    beads.emit('Condensate',parent)

def wet_creases(parent, m):
    rng=random.Random(SEED+59)
    k=s._Kit('FROST_Wet')
    b=Batch()
    clear=m['water']
    flow=[]
    for tag,col in (('cream','BBB9B2'),('ash','1A1C1E')):
        paint=k.mat(tag,col,.11,.28,noise=11,bump=.00027)
        p=paint.node_tree.nodes['Principled BSDF']
        p.inputs['Coat Weight'].default_value=1
        p.inputs['Coat Roughness'].default_value=.144
        p.inputs['Coat IOR'].default_value=1.34
        flow.append(paint)
    for i,(index,level,length) in enumerate(WET_LINES[:N_WET]):
        center=(index+.716)*PITCH
        wet=flow[int(56<=index<84)]
        offset=rng.uniform(-.004,.004)
        width=rng.uniform(.014,.025)
        # At the outer corners the seal feeds the wet line from one side.
        if index==52:
            offset=.016
        if index==74:
            offset=.012
        # Water darkens the bottom of the pressed channel. The brightest
        # part is a convex sliver at the edge where it turns into a bead.
        prev=None
        n=int(33+length*18)
        for j in range(n):
            t=j/(n-1)
            offset=max(-.017,min(.017,offset+rng.uniform(-.002,.002)))
            a=center+offset/R
            z=level-t*length
            w=width*(1-t**.67)*rng.uniform(.71,1.20)+.0019
            h=min(.0025,.30*w)
            rad=R-.004
            row=b.loop(point(rad+dy*h,a+dx*w/R,z)
                       for dx,dy in ((-1.,-.2),(-.81,.56),(-.32,.7),(.31,.57),
                                     (.69,.85),(.82,1.35),(.9,1.49),(1.,-.32)))
            if prev:
                b.bridge(prev,row,wet,True,closed=False)
            if j>0 and j<n-1 and rng.random()<.12:
                teardrop(b,a+.75*w/R,z,.005+rng.random()*.002,.017,clear)
            prev=row
        teardrop(b,a,z,.0075,rng.uniform(.020,.041),clear)
    b.emit('Seepage',parent)

def bead_line(parent, m):
    """Pinpoint reflections on the cold exposed shoulders."""
    b=Batch()
    rng=random.Random(SEED+60)
    for cluster in (37,40,42,50,51,52,58,64,65,74,75,76,82):
        # Kept to the crest of a rib to catch a short broken edge of sky.
        a=(cluster+.225)*PITCH
        start=TOP+rng.uniform(.14,.24)
        for j in range(rng.randint(2,8)):
            z=start+rng.uniform(-.043,.119)
            w=rng.uniform(.0026,.0065)
            teardrop(b,a+rng.uniform(-.0021,.0021),z,w,rng.uniform(.009,.022),
                     m['water'],base_r=R+.023)
    b.emit('Sweating ribs',parent)


# Assembly


def build():
    """Called once after base.build_base. No other package is required."""
    base.collection('FROST')
    parent=base.root('BASE_V.SIC.Datum')
    ring=base.root('BASE_V.Ring.Datum')
    m=finishes()
    tide_marks(m)
    service_pad(parent,m)
    sockets(parent,m)
    vents(parent,m)
    telemetry_paint(parent,m)
    telemetry(parent,m)
    strakes(parent,m)
    ice=base.root('BASE_V.SIC.Ice')
    field=tank(ice,m)
    retaining_band(parent,m)
    bank=crest(parent,m,field)
    surface=lip_support(ice,bank)
    crystals(parent,m,surface)
    fines(parent,m,surface)
    ridges(parent,m)
    foot(parent,m,field)
    dribbles(parent,m)
    wet_creases(parent,m)
    bead_line(parent,m)
    group=fluted_finish()
    skirt_metal(parent,group)
    skirt_metal(ring,group)
    ring_supports(ring,m)
    band_finish(parent,ring,m)
    lap_seams(parent,ring,m)
    overlap_heads(parent,ring,m)
    # Retire only the discs, pad and vent meshes replaced here. The
    # lower service port, vehicle datums and all shared keys stay in place.
    for ob in parent.children:
        if ob.name.startswith(('BASE_V.LOX vent','BASE_V.Grille')):
            ob.hide_render=True
            ob.hide_set(True)
        if ob.name.startswith(('BASE_V.Port','BASE_V.Service')) and abs(ob.location.z-SEAT)<.001:
            ob.hide_render=True
            ob.hide_set(True)
