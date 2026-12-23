"""Arm two. Plug faces view down +Y from the skin, pneumatic to the left.

All objects are direct children of the shared keyed Carrier2. Mesh and object
coordinates in metres. Profile drawings and small hardware dimensions below
are in mm, converted once by Batch. Plug origins are on the three seat axes
so the circular lay of the machined finish remains local to each connector.
"""
import math
import random
import bisect

import bpy
from math import pi, tau, sin, cos, sqrt, radians
from mathutils import Vector, Matrix
import base
import craft
import shared as s

SEED = 196907162
SERVICES = ('Pneumatic', 'Air', 'Electrical')
FLANGE_BOLTS = 8
MOUNT_X = (-404,-202,0,202,404)
MOUNT_Z = (-277,286)
SIDE_Z = (-119,-13,94,215)
GUIDE_X = 508
RAIL_X, RAIL_Z = 439,-150
TERMINALS = ((4,21,45),(8,47,22.5))  # count, orbit, clock angle
SIDES = (-1,1)
N = 128                       # lathe sides, divisible by 2 * FLANGE_BOLTS
BRAID_STRANDS = 4              # bundles in each direction
BRAID_TURNS = 3.5
BRAID_STEPS = 120
DARK_HEADS = ((4,7),(2,5),(6,))
WEAR_SEED = SEED+107
ARC_SEED = SEED+85
BRUSH_SEED = SEED+66
COLLAR_KEYS = 6
POPPET_VANES = 6
STRAINER_HALF_COUNT = 6
SEAL_BLOOM = (7,12,5)         # arcs per gasket
BRINE = (13,23,9)             # beads per wet arc before counterbore exclusion
BRINE_ARCS = ((4,5,6),(4,5,6,7),(5,6))
COLD_WASHERS = ((1,0),(3,1))
BURNISHED = ((2,0),(0,1),(3,1),(4,0))
CHIPS=((-490,389,33,6),(-209,390,24,5),(509,388,26,9),
       (-555,162,6,39),(393,-366,37,6))
RUNS={(0,1):(78,-9),(1,1):(29,7),(3,1):(55,-11),(2,0):(34,6)}

TIP = base.FACE_Y * 1000
OUTER = base.FLANGE_R * 1000
BCD_R = base.BOLT_CIRCLE_R * 1000
BARREL = base.PLUG_R * 1000
CEN = tuple(v*1000 for v in base.SHOE_CENTRE)
DIMS = tuple(v*1000 for v in base.SHOE_DIMS)
BED = CEN[1] - DIMS[1]/2
BACK = CEN[1] + DIMS[1]/2
IDENT = Matrix.Identity(3)
Y = Vector((0,1,0))

class Finish:
    """Small shader helpers. Coordinates travel with rigid shoe meshes."""
    def __init__(self,m):
        self.m=m
        self.tree=m.node_tree
        self.link=self.tree.links.new
        self.p=self.tree.nodes.get('Principled BSDF')
        self.p.location=(460,60)
        self.tree.nodes.get('Material Output').location=(800,60)
        self.tc=self.node('TexCoord',-2100,500).outputs['Object']
        self.variation=self.node('ObjectInfo',-2100,-40).outputs['Random']
        self.coord=self.vec('ADD',self.tc,self.variation,-1850,500)
    def node(self,kind,x,y):
        n=self.tree.nodes.new('ShaderNode'+kind)
        n.location=x,y
        return n
    def plug(self,val,socket):
        if isinstance(val,bpy.types.NodeSocket): self.link(val,socket)
        else: socket.default_value=val
    def vec(self,op,a,b,x,y):
        n=self.node('VectorMath',x,y)
        n.operation=op
        self.plug(a,n.inputs[0])
        if b is not None: self.plug(b,n.inputs[1])
        return n.outputs['Value' if op=='LENGTH' else 'Vector']
    def math(self,op,a,b,x,y):
        n=self.node('Math',x,y)
        n.operation=op
        self.plug(a,n.inputs[0])
        self.plug(b,n.inputs[1])
        return n.outputs[0]
    def noise(self,scale,detail,x,y,v=None,one=False):
        n=self.node('TexNoise',x,y)
        if one: n.noise_dimensions='1D'
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.61
        self.plug(self.coord if v is None else v,n.inputs['W' if one else 'Vector'])
        return n.outputs[0]
    def remap(self,a,lo,hi,start,end,x,y):
        n=self.node('MapRange',x,y)
        for i,v in enumerate((a,lo,hi,start,end)): self.plug(v,n.inputs[i])
        return n.outputs[0]
    def blend(self,a,b,frac,x,y,op='MIX'):
        n=self.node('MixRGB',x,y)
        n.blend_type=op
        for i,v in enumerate((frac,a,b)): self.plug(v,n.inputs[i])
        return n.outputs[0]
    def tint(self,scale):
        return tuple(t*scale for t in self.m.diffuse_color[:3])+(1,)
    def bump(self,h,d):
        n=self.node('Bump',200,-500)
        n.inputs['Distance'].default_value=d
        n.inputs['Strength'].default_value=.72
        self.link(h,n.inputs['Height'])
        self.link(n.outputs['Normal'],self.p.inputs['Normal'])
    def finish(self,color,roughness,h,d):
        self.plug(color,self.p.inputs['Base Color'])
        self.plug(roughness,self.p.inputs['Roughness'])
        if d: self.bump(h,d)
    def plate(self,img,scale,x,y):
        s=self.vec('MULTIPLY',self.coord,(scale,)*3,x-186,y)
        n=self.node('TexImage',x,y)
        n.image=img
        n.projection='BOX'
        n.projection_blend=.18
        self.link(s,n.inputs[0])
        return n.outputs[0]

def grain(rnd,w,h,nx,nz):
    """Bilinear filtered fields in the drawing plane. nx,nz are the
    numbers of independent samples over the actual part."""
    import numpy as np
    v=rnd.standard_normal((nz+2,nx+2),dtype='f')
    ix,dx=np.divmod(np.linspace(0,nx,w,dtype='f'),1)
    iy,dy=np.divmod(np.linspace(0,nz,h,dtype='f')[:,None],1)
    ix,iy=ix.astype(int),iy.astype(int)
    r=v[iy,:]*(1-dy[:,:,None])+v[iy+1,:]*dy[:,:,None]
    r=r[:,0,:]
    return r[:,ix]*(1-dx)+r[:,ix+1]*dx

def shop_map(name,r,g,b):
    import numpy as np
    h,w=r.shape
    data=np.ones((h,w,4),dtype='f')
    data[:,:,0],data[:,:,1],data[:,:,2]=r,g,b
    im=bpy.data.images.new('COUPLE_'+name,width=w,height=h,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(np.clip(data,0,1).ravel())
    im.update()
    im.pack()
    return im

def landing(index):
    """Baked at 1/3 mm. Field between the sealing shoulders. Highs are
    polished by wiping. Wells retain discoloured lubricant and droplets.
    R silver reflectance, G microsurface roughness, B relief."""
    import numpy as np
    n=768
    rnd=np.random.default_rng(SEED+index+230)
    x=(np.arange(n,dtype='f')+.5-n/2)/3
    z=x[:,None]
    r=np.hypot(x,z)
    a=np.arctan2(z,x)
    def clamp(v): return np.clip(v,0,1)
    def band(r0,width): return clamp(1.35-abs(r-r0)/width)
    # The cutting tool leaves two depths of feed. Give the pressure
    # ring a little runout, with a different load on each side.
    phi=(.64,3.2,5.13)[index]
    pressure=.52+.47*np.cos(a-phi)
    fine=grain(rnd,n,n,535,535)
    mist=grain(rnd,n,n,107,107)
    soft=grain(rnd,n,n,23,23)
    oxide=grain(rnd,n,n,9,9)
    trails=grain(rnd,n,n,98,12)
    def grooves(values,scale):
        lay=rnd.standard_normal(values+2,dtype='f')
        ix,dx=np.divmod(np.minimum(r*scale,values),1)
        ix=ix.astype(int)
        return lay[ix]*(1-dx)+lay[ix+1]*dx
    feed=grooves(330,2.52)
    turn=grooves(61,.463)
    rub=r-.89*np.cos(a-phi+.3)+.053*mist+.04*fine
    sweep=clamp(pressure+.24*soft+.2*mist+.1*feed)
    track=clamp(band(113.2,2.4)+band(94.6,1.7))
    wipe=clamp(sweep*track+.52*band(115.1,.6)+.49*band(92,.7)+
               clamp(1-abs(rub-109.7)*.52)*clamp(.43-.62*soft))
    # Darken fillets where the cutter turns back. A few exceptions
    # where a socket has skated off centre during servicing.
    wells=np.zeros((n,n),dtype='f')
    tool=wells.copy()
    for i in range(8):
        t=i*tau/8
        u,v=x-BCD_R*cos(t),z-BCD_R*sin(t)
        q=np.hypot(u,v)-13.78
        edge=clamp(1-(q+.43*mist+.72*fine)/rnd.uniform(2,6))
        lower=clamp(.28+.56*(-v/16)+.28*soft+.21*fine)
        np.maximum(wells,edge*(.45+lower*.64),out=wells)
        if i in ((1,3,5),(3,4,6,7),(2,4,6))[index]:
            cut=np.hypot(u+rnd.uniform(-2.2,1.8),v+rnd.uniform(-1,2))-16.65
            np.maximum(tool,clamp(1.2-abs(cut+.1*fine))*
                       clamp(.64+.54*mist+.38*soft),out=tool)
    # Seal grease and a broken tide line remain below the land.
    tide=(91.5+.93*trails+1.77*soft+.4*mist+.3*fine+4*clamp(-z/88))
    damp=clamp(.76+(tide-r)*.62)*clamp(.24+.18*trails-.79*z/98)
    grey=clamp(.25+.14*oxide+.18*mist+.22*soft+.08*fine+
               .38*track*(1-sweep))
    groove=clamp(band(117.7,.83)+band(90.45,.94))
    stain=np.maximum(wells,.76*damp)
    silver=(.562+.04*turn+.045*feed+.055*fine+.015*mist
             -.235*grey-.325*stain-.28*groove+.31*wipe+.39*tool)
    rough=.291+.29*grey+.023*feed+.032*turn+.04*mist+.021*fine-.18*damp-.13*wipe-.17*tool
    # The broad relief is tangent to the tool path. Coarser scratches
    # and the isolated high ridge of each wet spot break its reflection.
    # The final skim removes a little less metal inboard. A small step
    # and shallow cone, with the lathe feed riding on them, roll the sky
    # reflection across the rim as the piece turns.
    lip=clamp(1.08-abs(r-114)*.20)
    skim=clamp(1-abs(r-101.6)*.128)
    relief=(.42+.046*feed+.061*turn+.011*fine+.009*mist+.046*wipe
            -.24*groove-.12*tool+.15*damp-.068*stain+.35*lip-.33*skim)
    return shop_map('Wiped '+SERVICES[index],silver,rough,relief)

def plane_fields(f,im,centre,span,axes=(0,2)):
    v=f.node('SeparateXYZ',-1942,1432)
    f.link(f.tc,v.inputs[0])
    vec=f.node('CombineXYZ',-1400,1440)
    for i,dim in enumerate(axes):
        a=centre[i]*.001
        b=span[i]*.0005
        q=f.remap(v.outputs[dim],a-b,a+b,0,1,-1640,1534-268*i)
        f.link(q,vec.inputs[i])
    image=f.node('TexImage',-1177,1430)
    image.image=im
    image.extension='EXTEND'
    f.link(vec.outputs[0],image.inputs[0])
    field=f.node('SeparateXYZ',-857,1430)
    f.link(image.outputs[0],field.inputs[0])
    return field.outputs

def turning(m,index):
    """Radial brushing, three actual maps in the local contact plane."""
    f=Finish(m)
    t=f.node('Tangent',130,-720)
    t.direction_type='RADIAL'
    t.axis='Y'
    f.link(t.outputs[0],f.p.inputs['Tangent'])
    f.p.inputs['Anisotropic'].default_value=.991
    f.p.inputs['Anisotropic Rotation'].default_value=.25
    field,rough,h=plane_fields(f,landing(index),(0,0),(256,256))
    silver=f.remap(field,.131,.82,0,1,-640,580)
    c=f.blend(s._rgba('413E39'),s._rgba(('D0D3CD','E6EBEA','C4CFCF')[index]),
              silver,-330,420)
    rough=f.remap(rough,.07,.64,.117,.60,-260,-155)
    f.finish(c,rough,h,.00173)

# Palm marks, sheared enamel and the edges of oil under fasteners. This
# data map is local to the front plate and baked once at assembly. All
# fields here are in mm and referenced to the same fastener centres.
def wear_plate(key,w,h,offset):
    """Use a crop of a photographed CC0 wear mask. Never tile the stain
    or lay its long scores indiscriminately across the whole shoe."""
    import numpy as np
    path=__import__('os').environ['C2V_ASSETS']+'/pbr/'+key+'/opacity.jpg'
    image=bpy.data.images.load(path,check_existing=False)
    image.name='COUPLE_'+key+'_mask'
    image.colorspace_settings.name='Non-Color'
    try:
        iw,ih=image.size
        data=np.empty(iw*ih*4,dtype='f')
        image.pixels.foreach_get(data)
        ox,oy=offset
        return data.reshape((ih,iw,4))[oy:oy+h,ox:ox+w,0].copy()
    finally:
        bpy.data.images.remove(image)


def pressure_map():
    import numpy as np
    rnd=np.random.default_rng(WEAR_SEED)
    w,h=1686,1152
    x=((np.arange(w,dtype='f')+.5)/w-.5)*DIMS[0]
    z=((np.arange(h,dtype='f')+.5)/h-.5)[:,None]*DIMS[2]+CEN[2]
    # Interpolated local variation. Use separate scales on downward
    # runoff; nothing here is tied to camera position or scene time.
    fine=grain(rnd,w,h,814,619)
    cloud=grain(rnd,w,h,116,75)
    streak=grain(rnd,w,h,275,17)
    salt=wear_plate('acg_surfaceimperfections003',w,h,(49,530))
    loss=wear_plate('acg_paintedmetal004',w,h,(227,362))
    wipe=grain(rnd,w,h,16,9)
    broad=grain(rnd,w,h,43,28)
    dust=np.zeros((h,w),dtype='f')
    steel=dust.copy()
    wet=dust.copy()
    def clamp(a): return np.clip(a,0,1)
    def stamp(field,v):
        np.maximum(field,v,out=field)
    # The wash was vertical. Sunlight has chalked the exposed upper
    # edge while run-off in the shadow of the nozzles is still wet.
    dry=clamp(5.8*(salt-.06))
    stamp(dust,clamp(.085+.20*dry+.09*wipe+.058*broad+.019*fine))
    edge=np.minimum(.5*DIMS[0]-abs(x),.5*DIMS[2]-abs(z-CEN[2]))
    stamp(steel,loss*clamp(.06+.085*broad+.49*clamp(1-edge/46)))
    # Bare edges where a spanner slid off. The compressed region under
    # each washer is darker than the detached tide mark left outside.
    for i,X in enumerate(MOUNT_X):
        for j,Z in enumerate(MOUNT_Z):
            distance=np.hypot(x-X,z-Z)-44
            d=distance+1.68*fine+2.14*cloud+2.52*broad
            stamp(dust,.91*clamp(1.11-d/rnd.uniform(11,23))+
                  clamp(1.03-d/39)*dry*.19)
            stamp(wet,.68*clamp(.97-d/8))
            if (i,j) in RUNS:
                length,offset=RUNS[(i,j)]
                t=Z-42-z
                shape=clamp(1-(t+6*cloud+4*fine)/(length*1.72))*clamp(1+t/49)
                run=abs((x-X-offset)+cloud*.87+fine*.4+broad*2)
                wetness=clamp(1.16-run/(4.2+31*shape**4)+streak*.41)
                stamp(wet,wetness*shape)
                stamp(dust,clamp(.93+.29*streak+.4*dry)*wetness*shape)
                stamp(steel,clamp(.93-run/(14+30*shape))*shape*dry*.34)
            sector=clamp((cloud*.76+.68*fine-.32)*1.45)
            stamp(steel,clamp(1-abs(distance-3+cloud*.7)*.47)*sector*.72)
            stamp(steel,clamp(1.-abs(d-4)/26)*loss*.82)
    for j,cx in enumerate(base.PLUG_X):
        dx=x-1000*cx
        d=np.hypot(dx,z)-OUTER
        q=d+(2.31*fine+3.8*cloud+3.74*broad)
        stamp(dust,.97*clamp(1.14-q/24)+clamp(1-q/51)*dry*.15)
        stamp(steel,(loss*.82+clamp(.9-abs(d-6)*.23)*.48)*
                    clamp(1-q/45)*clamp(.63+.33*cloud))
        stamp(wet,clamp(1-q/52)*clamp(.47-z/138)*clamp(.56+.53*streak+.32*dry+.12*fine))
        # Moisture escaping from the split clamp runs down the old
        # drain tracks. The conditioning throat has the coldest saddle.
        for centre,length,width in (((15,83,11),(-69,36,7)),((-51,127,9),
                (-28,58,13),(57,87,15)),((24,45,10),))[j]:
            f=clamp(1+(z+113+7*cloud+2*fine)/length)*clamp(-z/87)
            side=dx-centre+1.6*cloud+.85*fine+1.2*broad
            y=abs(side)/(width*(.39+f**3)+.1)
            wash=clamp((1.47-y+.39*streak+.27*cloud))*f
            stamp(wet,wash*1.39)
            stamp(dust,wash*.93+clamp(.9-.49*y)*dry*f*.61)
            stamp(steel,clamp(1.-abs(y-1.2))*.23*dry*f)
    for sign in SIDES:
        xf=x-sign*GUIDE_X
        d=abs(xf)+2.7*cloud+1.9*fine-30
        ends=clamp((343-abs(z)+6*cloud)/28)
        stamp(dust,.96*clamp(1-d/19)*ends)
        stamp(steel,loss*clamp(.87-d/38)*ends)
    # Thin chips at exposed edges where most of the primer survives.
    stamp(steel,clamp(1-edge/11)*clamp(.31*cloud+.43*fine+.32*broad+.32))
    # Paint loss is largely confined to the five knock points. Steel
    # catches in the deepest part, old primer remains around it.
    for X,Z,a,b in CHIPS:
        v=np.hypot((x-X)/a,(z-Z)/b)
        stamp(steel,clamp(2.26-2.84*v+.55*cloud+.76*fine)*clamp(3-v*1.7))
    # Short oblique scrapes below the working bolts. These are very
    # thin even at 4K. A raised burr on one side catches the sky.
    for X,Z,L,slope in ((-384,230,23,-.48),(-371,214,10,-.47),(-391,239,28,-.46),
                        (297,-167,41,.77),(307,-166,25,.81),
                        (235,247,35,.38),(-519,337,37,-.41),
                        (-309,-218,29,.11),(-287,-211,26,.17),
                        (414,-101,17,-.42),(-94,136,23,.45),
                        (253,156,34,.73),(259,156,23,.79),(-191,86,18,-.84)):
        delta=x-X
        line=abs((z-Z)-slope*delta+.36*fine+.19*cloud+delta**2*.0017)
        stamp(steel,clamp(1.1-line)*clamp(1.4-abs(delta)/L+.38*cloud+.42*fine)*.79)
    return shop_map('Pressure and wear',dust,steel,wet)

def cheek_map():
    import numpy as np
    w,h=393,1152
    y=((np.arange(w,dtype='f')+.5)/w-.5)*DIMS[1]+CEN[1]
    z=((np.arange(h,dtype='f')+.5)/h-.5)[:,None]*DIMS[2]+CEN[2]
    rnd=np.random.default_rng(WEAR_SEED+106)
    fine=grain(rnd,w,h,232,666)
    blot=grain(rnd,w,h,26,77)
    drip=grain(rnd,w,h,53,14)
    def cut(v):return np.clip(v,0,1)
    dirt=cut(.21+.086*drip+.11*blot)
    bare=cut((1-(abs(y-298)+.57*fine)/12)*cut(.21+.26*blot+.16*fine))
    wet=cut(.37+.52*drip+.25*fine)*cut(1-(abs(y-292)+blot)/22)
    for zz in SIDE_Z:
        d=np.hypot(y-250,z-zz)-26
        seat=cut(1-(d+1.23*blot+1.68*fine)/11)
        dirt=np.maximum(dirt,seat*.89)
        wet=np.maximum(wet,seat*cut(.71+.20*drip))
        bare=np.maximum(bare,cut(1-abs(d-1.9+blot*.6)*.36)*cut(.42*blot+.48*fine))
    gate=cut((380-abs(z-12))/16)
    return shop_map('Sidewall tooling',dirt*gate,bare*gate,wet*gate)

def pressure_finish(f,c,rough,h):
    """Map XZ on the plate, preserving the low contrast of the backing."""
    dirt,scrape,wet=plane_fields(f,pressure_map(),(CEN[0],CEN[2]),(DIMS[0],DIMS[2]))
    loc=f.node('SeparateXYZ',-2057,1930)
    f.link(f.tc,loc.inputs[0])
    # Stop the front imprint at the rolled edge. The socket screws on
    # either flank have their own annular marks in the side plane.
    face=f.remap(loc.outputs[1],BED*.001+.001,BED*.001+.006,1,0,-1810,1970)
    back=f.math('ABSOLUTE',loc.outputs[0],0,-1810,2180)
    flank=f.remap(back,.535,.553,0,1,-1550,2030)
    side=plane_fields(f,cheek_map(),(CEN[1],CEN[2]),(DIMS[1],DIMS[2]),(1,2))
    dirt,scrape,wet=[f.blend(f.math('MULTIPLY',b,flank,-1120,2530-i*290),a,face,
                            -755,2570-i*274)
                     for i,(a,b) in enumerate(zip((dirt,scrape,wet),side))]
    base=f.blend(c,s._rgba('241F1C'),dirt,-590,1390)
    primer=f.remap(scrape,.115,.48,0,.71,-590,1108)
    c=f.blend(base,s._rgba('7D6047'),primer,-310,1330)
    chip=f.remap(scrape,.36,.91,0,1,-350,1032)
    c=f.blend(c,s._rgba('A9A28D'),chip,-90,1240)
    # Deepest chips are bare steel. Oil under load and water over it
    # have a lower roughness but different optical depths.
    c=f.blend(c,s._rgba('121611'),f.remap(wet,.03,.99,0,.51,-350,810),70,1340)
    rough=f.blend(rough,(.153,.153,.153,1),wet,112,970)
    f.plug(f.remap(chip,0,1,.21,.85,210,799),f.p.inputs['Metallic'])
    f.plug(f.remap(wet,.24,.94,0,.68,210,595),f.p.inputs['Coat Weight'])
    f.p.inputs['Coat Roughness'].default_value=.149
    h=f.blend(h,scrape,.76,0,-295,'SUBTRACT')
    return c,rough,h

def weathered(m,key,photo):
    """Mill paint on the ground hardware. Raised rims take the rub,
    sheltered recesses keep their primer. No dirt over the whole face."""
    f=Finish(m)
    salt=f.plate(photo,1.1,-1550,870)
    coarse=f.noise(10,3,-1510,395)
    scratches=f.noise(114,3.3,-1500,0)
    grit=f.noise(570,2,-1475,-390)
    tooth=f.blend(scratches,grit,.42,-1180,-168)
    patina=f.blend(salt,coarse,.295,-1030,755)
    amount=f.remap(patina,.119,.369,0,1,-782,692)
    old=f.blend(f.tint(.47),f.tint(1.49),amount,-531,760)
    rough=f.remap(patina,.075,.33,m.roughness-.17,m.roughness+.18,-500,514)
    # Attribute exists only on the rounded plates.
    dist=f.node('Attribute',-1160,-568)
    dist.attribute_name='COUPLE_Exposure'
    chips=f.math('MULTIPLY',tooth,dist.outputs['Fac'],-870,-241)
    threshold=.472 if key in ('red','oxide') else .547
    steel=f.remap(chips,threshold,threshold+.059,0,1,-620,-230)
    primer=f.remap(chips,threshold-.055,threshold,.0,1,-645,74)
    c=f.blend(old,s._rgba('745338'),primer,-315,627)
    c=f.blend(c,s._rgba('AAA698'),steel,4,574)
    f.plug(f.remap(steel,0,1,m.metallic,.86,75,330),f.p.inputs['Metallic'])
    rough=f.blend(rough,(.3,.3,.3,1),steel,76,97)
    h=f.blend(tooth,primer,.39,-378,-380,'SUBTRACT')
    if key=='body': c,rough,h=pressure_finish(f,c,rough,h)
    f.finish(c,rough,h,.000581)

def hardware(m,photo):
    f=Finish(m)
    tooth=f.plate(photo,2.6,-1500,485)
    patches=f.noise(57,4,-1510,70)
    fine=f.noise(415,2,-1510,-361)
    val=f.blend(tooth,patches,.45,-1100,420)
    rough=f.remap(val,.43,.617,max(.108,m.roughness-.129),m.roughness+.114,-745,94)
    amount=f.remap(val,.446,.61,0,1,-764,380)
    c=f.blend(f.tint(.664),f.tint(1.27),amount,-327,453)
    h=f.blend(fine,tooth,.37,-524,-355)
    f.finish(c,rough,h,.000105)

def bloom(m):
    f=Finish(m)
    damp=f.noise(105,5,-1500,340)
    flecks=f.noise(479,2,-1500,-95)
    val=f.blend(damp,flecks,.31,-1150,260)
    gloss=f.remap(val,.393,.59,.077,.50,-670,-130)
    amt=f.remap(val,.44,.625,0,1,-710,420)
    c=f.blend(f.tint(.42),f.tint(2.38),amt,-320,420)
    f.p.inputs['Coat Roughness'].default_value=.142
    f.plug(f.remap(val,.34,.54,.75,.015,-460,-212),f.p.inputs['Coat Weight'])
    f.finish(c,gloss,flecks,.000116)

def plate_maps():
    pics=[]
    for key in ('acg_metal063','acg_metal011'):
        image=bpy.data.images.load(__import__('os').environ['C2V_ASSETS']+'/pbr/'+key+'/rough.jpg',check_existing=False)
        image.name='COUPLE_'+key+'_rough'
        image.colorspace_settings.name='Non-Color'
        image.pack()
        pics.append(image)
    return pics

def finishes():
    k = s._Kit('COUPLE_Alloy')
    # Material keys are used in drawing profiles. Each defaults to the last
    # named finish on the outward path around a section.
    palette = {
        'brush':('C99D58',.055,.495),
        'body':('5D6667',.22,.515), 'border':('51585A',.56,.41),
        'black':('232326',.25,.46), 'iron':('303337',.69,.42),
        'red':('A3432B',.22,.446), 'oxide':('863B27',.27,.465),
        'seal':('191A1A',.04,.34), 'lip':('292420',.045,.26),
        'turned':('B3BABB',.972,.346),'steel':(s.DURAL,.91,.31), 'rim':('E2E2DA',.94,.20),
        'zinc':('A2A6A2',.81,.39), 'chrome':('D4D7D6',.96,.18),
        'cold':('ACB6BE',.84,.35), 'gun':('666967',.85,.30),
        'keeper':('978C71',.8,.34), 'brass':('BE915A',.86,.32),
        'bakelite':('352521',.11,.4), 'gold':('E2B067',.94,.185),
        'oil':('744826',.18,.125), 'score':('BCB19A',.82,.27),
        'line':('8D9395',.87,.34), 'scratch':('7F7766',.75,.41),
        'glint':('EEEDE6',.96,.195), 'wetmetal':('8B9399',.9,.15),
        'sweat':('515557',.33,.19),'salt':('818485',.35,.47),
        'film':('DFEDEA',0,.105), 'forged':('888783',.89,.311),
        'tin':('CCCCBD',.92,.236), 'sleeve':('54595D',.86,.265),
        'nickel':('777D7D',.93,.24), 'bronze':('99683E',.85,.33),
        'temper':('414746',.8,.315), 'cadmium':('A7A496',.83,.313),'tide':('343A39',.37,.50),
        'bare':('6D6D64',.72,.42), 'brine':('BCC4C8',.65,.185), 'wet':('373F3E',.35,.255)
    }
    paint,satin=plate_maps()
    mats={}
    for key,params in palette.items():
        if key=='turned':
            for j,name in enumerate(SERVICES):
                m=mats['Face.'+name]=k.mat(key+'.'+name,*params)
                turning(m,j)
            continue
        m=mats[key]=k.mat(key,*params)
        if key in ('body','border','red','oxide'):
            weathered(m,key,paint)
        elif key in ('seal','lip','bakelite'):
            bloom(m)
        elif key in ('zinc','cold','gun','steel','iron','rim','forged','cadmium',
                     'tin','sleeve','nickel','bronze','temper','brass','keeper','gold'):
            hardware(m,satin)
    # Thin water traces can share the main metal meshes. The larger
    # drops get a separate continuous volume and spectral attenuation.
    water=mats['water']=craft.broth('COUPLE_Condensate',color=(.81,.917,.93),
                                      depth_tint=16,oil=0,ripple=0,ior=1.333)
    craft.principled(water).inputs['Roughness'].default_value=.073
    p=mats['film'].node_tree.nodes['Principled BSDF']
    p.inputs['Transmission Weight'].default_value=.96
    p.inputs['IOR'].default_value=1.334
    return mats

def around(v):
    """Rotate the shop +Y depth axis onto a line."""
    return Y.rotation_difference(Vector(v).normalized()).to_matrix()

def spin(t):
    return Matrix.Rotation(-t,3,'Y')

def shifted(x,z,a,r,y):
    return (x+r*cos(a),y,z+r*sin(a))

class Batch:
    """One mesh per practical subassembly, with multiple finishes."""
    def __init__(self,shop,name,x=0):
        self.shop,self.name,self.x=shop,'COUPLE_'+name,x
        self.v,self.f,self.mi,self.smooth=[],[],[],[]
        self.slots={}
        self.worn={}
    def point(self,p):
        self.v.append((p[0]*.001,p[1]*.001,p[2]*.001))
        return len(self.v)-1
    def face(self,inds,m,soft=True):
        self.f.append(inds)
        self.mi.append(self.slots.setdefault(m,len(self.slots)))
        self.smooth.append(soft)
    def join(self,p,q,m,closed=True,smooth=True):
        # traverse section, then angle. Increasing radius faces -Y.
        n=max(len(p),len(q))
        for i in range(n if closed else n-1):
            j=(i+1)%n
            if len(p)==1:
                f=(p[0],q[i],q[j])
            elif len(q)==1:
                f=(p[i],q[0],p[j])
            else:
                f=(p[i],q[i],q[j],p[j])
            self.face(f,m,smooth)
    def turn(self,profile,m,n=N,p=(0,0,0),mat=IDENT,arc=None,close=True):
        """Lathe. A third item changes material for the NEXT segment.
        Start on the inner front and trace outward, aft, then inward.
        For sector pieces the cut faces at both ends are capped."""
        # Rear hydraulic hardware and drive caps are seen only in profile.
        if self.name=='COUPLE_Crosshead' and n>13:
            n=max(12,round(.72*n))
        c=Vector(p)
        a0,a1=arc if arc else (0,tau)
        ring=[mat @ Vector((cos(t),0,sin(t))) for t in
              (a0+(a1-a0)*i/n for i in range(n+int(bool(arc))))]
        dy=mat @ Y
        rows=[]
        prev=m
        for pt in profile:
            r,d=pt[:2]
            o=c+dy*d
            row=([self.point(o+u*r) for u in ring] if r else [self.point(o)])
            if rows:
                self.join(rows[-1],row,prev,not arc)
            if len(pt)>2: prev=pt[2]
            rows.append(row)
        if close and (profile[0][0] or profile[-1][0]):
            self.join(rows[-1],rows[0],prev,not arc)
        if arc and close:
            self.face(tuple(row[0] for row in reversed(rows)),m,False)
            self.face(tuple(row[-1] for row in rows),m,False)
        return rows
    def rod(self,a,b,r,m,n=32,bevel=.9):
        delta=Vector(b)-Vector(a)
        d=delta.length
        t=min(bevel,d*.44,r*.65)
        path=[(0,0),(r-t,0),(r,t),(r,d-t),(r-t,d),(0,d)] if t else [(0,0),(r,0),(r,d),(0,d)]
        self.turn(path,m,n,a,around(delta))
    def box(self,c,size,m,r=2.5,b=1.3,mat=IDENT,k=5):
        """Radiused rectangular plate in the XZ plane with edge breaks."""
        if self.name=='COUPLE_Crosshead': k=min(k,3)
        if max(size)<=54: k=min(k,2)
        x,h,z=[a/2 for a in size]
        r=min(r,x-.01,z-.01)
        b=min(b,r*.87,h*.85)
        rows=[]
        lip=min(.98*r,b*2)
        rowspec=[(lip,-h,0),(b,-h,.7),(b*.23,-h+b*.38,1),
                 (0,-h+b,.89),(0,-h+min(.95*h,1.7*b),0)]
        for w,d,wear in rowspec+[(w,-d,t) for w,d,t in reversed(rowspec)]:
            row=[]
            for j,(i,l) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
                for a in range(k+1):
                    t=(j+a/k)*pi/2
                    v=Vector(((x-r)*i+(r-w)*cos(t),d,(z-r)*l+(r-w)*sin(t)))
                    row.append(self.point(Vector(c)+mat @ v))
                    if wear: self.worn[row[-1]]=wear
            if rows: self.join(rows[-1],row,m)
            rows.append(row)
        self.face(tuple(rows[0]),m,False)
        self.face(tuple(reversed(rows[-1])),m,False)
    def finish(self):
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.v,[],self.f)
        for key in self.slots:
            finish=self.name.removeprefix('COUPLE_') if key=='turned' else key
            me.materials.append(self.shop.mats[finish])
        me.polygons.foreach_set('material_index',self.mi)
        me.polygons.foreach_set('use_smooth',self.smooth)
        if self.worn:
            weight=me.attributes.new('COUPLE_Exposure','FLOAT','POINT')
            for i,v in self.worn.items(): weight.data[i].value=v
        me.update()
        me.set_sharp_from_angle(angle=.40)
        o=bpy.data.objects.new(self.name,me)
        self.shop.collection.objects.link(o)
        o.parent=self.shop.parent
        o.location.x=self.x
        return o

def hex_head(g,p,rad,h,clock,m='gun',orient=IDENT,used=False,stamp=0,dish=0):
    """Forged external hex, rolled corners, cone cut on the crown.
    A pass on a lathe takes more off each corner than the flats."""
    mat=orient @ spin(clock)
    pts=[]
    large=rad>22
    for j in range(6):
        a=j*pi/3
        # The die chamfer needs only three points per flat on the small heads.
        for f in ((.035,.235,.5,.765,.965) if large else (.044,.5,.956)):
            x=(1-f)*cos(a)+f*cos(a+pi/3)
            z=(1-f)*sin(a)+f*sin(a+pi/3)
            pts.append((x,z,math.hypot(x,z)))
    rows=[]
    def local(x,y,z):
        return Vector(p)+mat @ Vector((x,y,z))
    # Hex scale, axial level and slope of the cone
    for factor,level,slope in ((.885,0,0),(.944,.024,0),
             (.995,.054,.69),(1,.076,.69),
             (1,.926,0),(.956,.984,0),(.91,1,0)):
        row=[]
        for x,z,t in pts:
            scale=rad*factor
            depth=level*h+slope*rad*(t-.866)
            row.append(g.point(local(scale*x,depth,scale*z)))
        if rows:
            g.join(rows[-1],row,m)
            if used and level in (.024,.054,.076,.926):
                k=g.slots.setdefault('rim' if level!=.926 else 'steel',len(g.slots))
                side=round((pi-.5-clock)*3/pi)%6
                start=5*side
                peaks=(0,1,2,15,16,17) if level!=.926 else (0,15,16)
                for a in peaks:
                    g.mi[len(g.f)-len(row)+(start+a)%len(row)]=k
        rows.append(row)
    g.face(tuple(reversed(rows[-1])),m,False)
    if dish:
        # Shallow die impression on the small flange fasteners. Keep
        # the outward face flat between the chamfer and centre dish.
        outer=rows[0]
        for r,y,finish in ((.505,0,m),(.455,.124,'cold'),
                           (.406,.74,m),(.357,1,m)):
            inner=[g.point(local(rad*r*x/t,dish*y,rad*r*z/t)) for x,z,t in pts]
            g.join(inner,outer,finish)
            outer=inner
        g.face(tuple(outer),'iron' if dish>1.5 else 'gun',False)
        return
    if not large:
        g.face(tuple(rows[0]),m,False)
        return
    # Shallow swage around a depressed centre. No supplier lettering.
    outer=rows[0]
    crown='nickel' if used else m
    marked=.282 if stamp==6 else .418+.044*cos(3*clock)
    if not used and m=='gun':
        # Plain heads from the other batch. A light centre punch from
        # fitting, surrounded by an uninterrupted flat striking face.
        for r,y,metal in ((.62,0,m),(.104,0,m),(.056,.52,'forged'),(.032,1.27,m)):
            inner=[g.point(local(rad*r*x/t,y,rad*r*z/t)) for x,z,t in pts]
            g.join(inner,outer,metal,smooth=False)
            outer=inner
        g.face(tuple(outer),'iron',False)
        return
    for r,y,metal in ((marked,0,m),(marked-.034,.027,'gun'),
                      (marked-.071,.041,crown),(.094,.041,crown),(.064,.084,'temper')):
        inner=[g.point(local(rad*r*x/t,h*y,rad*r*z/t)) for x,z,t in pts]
        g.join(inner,outer,metal)
        outer=inner
    g.face(tuple(outer),'gun',False)
    if stamp:
        for i in range(stamp):
            t=clock+pi/6+i*tau/stamp
            a=Vector(p)+orient @ Vector((.55*rad*cos(t),.33,.55*rad*sin(t)))
            b=Vector(p)+orient @ Vector((.73*rad*cos(t),.33,.73*rad*sin(t)))
            g.rod(a,b,1.56,'zinc' if used else m,10,1.05)
    if used:
        # Nicks against opposing sides of the spanner flats.
        for i in SIDES:
            a=clock+.5236+side*pi/3+(pi if i>0 else 0)
            for j in range(3):
                x=(rad*.708+j*.42)*cos(a)-sin(a)*(2.6+1.73*j)
                z=(rad*.708+j*.42)*sin(a)+cos(a)*(2.6+1.73*j)
                g.rod(Vector(p)+Vector((x,-.01,z)),Vector(p)+
                      Vector((x+3.7*cos(a),-.01,z+3.7*sin(a))),.59,'glint',6,0)

def washer(g,p,m,wear,rng):
    g.turn([(0,-11),(29,-11),(31,-10),(38,-10),
            (39,-9.68),(39.6,-10),(42.7,-10),(44.4,-8.6),
            (44.4,-1),(43.5,.85),(0,.85)],m,72,p)
    g.turn([(17,-14),(29,-14),(30,-13),(30,-10.7),(17,-10.7)],'iron',48,p)
    x,y,z=p
    for j in range(4 if wear else 2):
        t=rng.uniform(0,tau)
        trace(g,rng.uniform(32,37),t,rng.uniform(.25,1.6),
              rng.uniform(.49,1.53),y-10,'line' if j%2 else 'glint',rng,(x,z),drift=rng.uniform(-1.7,1.7))
    # Flattened, discoloured film outside the compressed edge.
    trace(g,44.98,rng.uniform(2.83,3.75),rng.uniform(1.34,2.99),
          rng.uniform(1.75,3.73),y,'wet',rng,(x,z),.57,.22)
    if wear:
        trace(g,46.38,rng.uniform(.28,1.77),.97,
              rng.uniform(1.7,3.6),y,'bare',rng,(x,z),.52,.21)

def tail(g,x,z,length,rng):
    """Attached water and oxide trail under a few loaded joints.
    The meniscus narrows and pools in islands following the paint grain."""
    last=None
    w=rng.uniform(2.22,3.19)
    offset=0
    ang=rng.uniform(-.046,.035)
    n=max(8,round(length/2.4))
    for j in range(n+1):
        t=j/n
        offset+=rng.uniform(-.47,.47)
        mid=x+ang*length*t+offset
        spread=w*rng.uniform(.7,1.28)*(.45+1.93*(1-t)**6+.53*(1-t)+.81*t**12)
        row=[g.point((mid+spread*u,BED-y,z-t*length))
             for u,y in ((-1,.041),(-.43,.067),(-.11,.61),(.48,.133),(1,.041))]
        row.append(g.point((mid,BED+.18,z-t*length)))
        if last:
            for k,m in enumerate(('tide','wet','wet','tide','wet','wet')):
                n2=(k+1)%len(row)
                g.face((row[k],row[n2],last[n2],last[k]),m)
        else:
            g.face(tuple(row),'wet',False)
        last=row
        if rng.random()<.09:
            r=rng.uniform(.42,1.14)
            bead(g,(mid+spread,BED,z-t*length),(r,.67*r,r),'film',rng)
    g.face(tuple(reversed(last)),'wet',False)
    bead(g,(mid,BED-.03,z-length),(w*.78,w*.6,w*1.33),'film',rng)

def torque_paint(g,x,z,clock,row):
    """The two replacement sets have a little crack of ochre inspection
    lacquer from the head down onto the washer. Work down a single flat,
    following the bevel with a ragged edge and leaving the joint open."""
    rng=random.Random(BRUSH_SEED+row)
    o=Vector((x,BED,z))
    turn=spin(clock+pi/6+(3 if row else 2)*pi/3)
    # Radius, depth relative to platen and half width of brush stroke.
    patches=(
        ((18,-45,.31),(19,-45,.68),(20,-45,1.37),(22,-45,2.05),
         (23.76,-45,2.07),(25.35,-44.25,1.92),(26.72,-43.29,2.17),
         (26.85,-42.62,2.03),(26.85,-40,1.87),(26.85,-37,1.97),
         (26.85,-34,2.34),(26.85,-31,1.51),(26.85,-28,1.98),
         (26.85,-24,2.1),(26.85,-22,2.37),(26.85,-18,2.33),
         (26.85,-16.04,1.56),(26.5,-15.2,1.19)),
        ((26.9,-14,.5),(28,-14,1.63),(29,-14,2.06),(30,-13,1.88),
         (30,-11,2.34),(31,-10,2.21),(33,-10,2.62),(35,-10,2.11),
         (36.7,-10,2.45),(38,-10,2.04),(39,-9.66,1.7),
         (39.6,-10,1.44),(40.9,-10,.72),(41.9,-10,.13)))
    for part,path in enumerate(patches):
        last=None
        for i,(r,d,w) in enumerate(path):
            before,after=path[max(0,i-1)],path[min(len(path)-1,i+1)]
            n=Vector((after[1]-before[1],before[0]-after[0],0)).normalized()
            w*=rng.uniform(.78,1.26)*(.8 if row else 1)
            lateral=(-1 if row else 1)*(2.62-.055*(d+45)-.4*part)+rng.uniform(-.45,.42)
            h=rng.uniform(.27,.59)
            line=[g.point(o+turn @ (Vector((r,d,lateral+w*u))+n*depth))
                  for u,depth in ((-1,.07),(-.62,h*.7),(.18,h),(.5,h*.53),
                                  (1,.05),(.34,-.68),(-.75,-.68))]
            line.reverse()  # the brush runs from the high edge down the flat
            if last: g.join(line,last,'brush')
            else: g.face(tuple(reversed(line)),'brush',False)
            last=line
        g.face(tuple(line),'brush',False)

def lock_wire(g,clockings):
    """One pair lockwired on the pneumatic side. Two soft wire ends
    emerge from holes either side of the head corner, cross the gap
    under tension and turn around the diagonally opposite hole. Viewed
    looking into the plate the pull is clockwise at both fasteners."""
    legs=[]
    diameter=1.86
    ends=[]
    z=MOUNT_Z[1]
    for j,(x,a) in enumerate(zip(MOUNT_X,clockings)):
        q=1 if j==0 else -1
        t=a+pi*j
        p=Vector((x,BED-35,z))
        def radial(angle):
            return Vector((cos(angle),0,sin(angle)))
        holes=[]
        for side in SIDES:
            n=radial(t+side*pi/6)
            exit=p+31*(.684*radial(t)+.316*radial(t+side*pi/3))
            g.rod(exit-n*.71,exit+n*.25,2.35,'iron',12,.36)
            # Bend round the corner without drawing through a flat.
            corner=p+radial(t)*32.42+radial(t+side*pi*.5)*2.5
            holes.append([exit-n*.31,exit+2.55*n,exit+3.11*n+1.54*radial(t),corner])
        legs.append(holes)
        ends.append(p+Vector((38.1*q,-1,21.7*q)))
    u=(ends[1]-ends[0]).normalized()
    v=u.cross(Y).normalized()
    # A hand twist opens slightly at the ends, with a small bow.
    for i,k in enumerate(SIDES):
        path=list(legs[0][i])
        for j in range(169):
            t=j/168
            a=tau*(16.5*t+.06*sin(6.3*t))
            bend=4*t*(1-t)
            p=ends[0].lerp(ends[1],t)+Vector((0,-1.8,-2.8))*bend
            path.append(p+k*(cos(a)*v+sin(a)*Y)*(diameter*.505+.07*(1-bend)))
        path+=list(reversed(legs[1][i]))
        pipe(g,path,diameter/2,'cold' if i else 'zinc',7)
    # A clipped twist folded back against the second head.
    p=legs[1][1][1]
    for j in SIDES:
        pts=[]
        for k in range(38):
            t=k/37
            a=tau*t*3.7
            v=Vector((-sin(clockings[1]),0,cos(clockings[1])))
            pts.append(p+v*(21*t)+Y*(-4.5*t)+
                       Vector((-cos(clockings[1]),0,-sin(clockings[1])))*(2.1*sin(pi*t)+.9*j*cos(a))
                       +Y*(.9*j*sin(a)))
        pipe(g,pts,.88,'zinc',6)


def mounting(g,rng):
    wired=[]
    for j,z in enumerate(MOUNT_Z):
        for i,x in enumerate(MOUNT_X):
            pos=i,j
            used=pos in BURNISHED
            zinc='cold' if pos in COLD_WASHERS else 'gun'
            washer(g,(x,BED,z),zinc,used,rng)
            a=rng.uniform(0,pi/3)
            if j==1 and i<2:
                a=(.56,.898)[i]
                wired.append(a)
            metal='cadmium' if pos in COLD_WASHERS else 'forged' if (i+j)%3 else 'gun'
            hex_head(g,(x,BED-45,z),31,31.3,a,metal,used=used,stamp=6 if metal=='cadmium' else 3)
            if pos in COLD_WASHERS:
                torque_paint(g,x,z,a,j)
            if pos in RUNS:
                length,offset=RUNS[pos]
                tail(g,x+offset,z-42,length,rng)
    lock_wire(g,wired)

def weld(g,o,delta,up,across,w,m,seed):
    """Raised and partly dressed fillet. Follow the seam with a
    rippled crown. Both toes penetrate the adjoining members."""
    rng=random.Random(SEED+11+seed)
    d=Vector(delta)
    u,v=Vector(up),Vector(across)
    count=round(d.length/1.32)
    last=None
    for i in range(count+1):
        f=i/count
        k=max(.19,min(1.,min(i,count-i)*.19))
        s=.68+.28*k+.18*sin(1.36*i+rng.uniform(-.23,.23))
        p=Vector(o)+d*f+v*rng.uniform(-.47,.47)
        row=[g.point(p+(u*(a*s)+v*b)*(k*w*rng.uniform(.92,1.08)))
             for a,b in ((-.49,-.84),(.12,-.88),(.58,-.52),(.78,.05),
                         (.56,.42),(.06,.87),(-.38,.61))]
        if last:g.join(last,row,m)
        else:g.face(tuple(row),m,False)
        last=row
    g.face(tuple(reversed(last)),m,False)

def shoe(shop,rng):
    g=Batch(shop,'Platen')
    x,h,z=DIMS
    front=91
    g.box((0,BED+front/2,CEN[2]),(x,front,z),'body',42,6,IDENT,10)
    g.box((0,BED+front+5,CEN[2]),(x-17,11,z-16),'iron',37,2)
    # Open slot under the backbone. The two shared sleeves are oblique
    # to the axis of withdrawal. Clear their undertravel at z -221 mm.
    y=BED+front+10
    g.box((0,(BACK+y)/2,174),(x-6,BACK-y,442),'border',35,7)
    for i in SIDES:
        g.box((i*469,(BACK+y)/2,-191),(159,BACK-y,341),'body',24,5)
    mounting(g,rng)
    # Stopped welds where the backing halves join. Short enough for
    # intermittent stitches with room for the actuator and the rods.
    for j in range(3):
        weld(g,(-552.7,298,-144+168*j),(0,0,113+17*(j==1)),(-1,0,0),(0,1,0),
             7.4,'border',j)
    g.finish()

def pipe(g,pts,r,m,sides=9):
    """Small bent wire with a transported cross section."""
    old=None
    u=Vector((0,1,0))
    pts=list(map(Vector,pts))
    for j,p in enumerate(pts):
        axis=(pts[min(j+1,len(pts)-1)]-pts[max(0,j-1)]).normalized()
        if abs(axis.dot(u))>.98: u=Vector((1,0,0))
        v=axis.cross(u).normalized()
        u=v.cross(axis).normalized()
        ring=[g.point(p+r*(u*cos(k*tau/sides)+v*sin(k*tau/sides))) for k in range(sides)]
        if old: g.join(ring,old,m)
        else: g.face(tuple(reversed(ring)),m,False)
        old=ring
    g.face(tuple(ring),m,False)

def split_pin(g,x,z,clock):
    """Flanged clevis pin, hardened shoulder, spring cotter. A leg
    goes through the pin and the other clips over the shank."""
    replaced=x<0 and z>0
    p=(x,0,z)
    g.turn([(0,139),(18,139),(20,140),(20,146),(18,148),
            (15,148),(15,158),(0,158)],'cold' if replaced else 'gun',44,p)
    g.turn([(0,121.5),(2,121.5),(2.58,120),(9,120),
            (11,122),(11,134,'iron'),(10,134.75),(10,136.5,'zinc'),
            (12,137.2),(12.4,139),(11,141),(0,141)],'zinc',40,p)
    # Plated spring steel. Form a loop then the hump over the pin.
    clips=[(-24,0),(-18,0),(12,0),(16,-1.7),(19,-2.45),
           (22,-2.1),(24.6,-.6),(26.2,2.25),(26.6,4.9),(25.5,8),
           (23.6,10.15),(20,11),(17.4,10.3),(14.6,8.2),
           (12,7.35),(10,7.3),(8,8.2),(6.2,10.4),(2,12.45),
           (-1,12.7),(-5.5,11.8),(-9,9.8),(-11,8.6),(-15,8),(-19,8.7),(-24,10)]
    turn=spin(clock)
    if replaced:
        # An oval spring keeper. Its return leg has been turned back
        # twice. Burnished in the trough where the new keeper sits.
        clips=[(-27,0),(-12,0),(12,0),(18,-3),(21,-5),(26,-5.6),
               (30,-4.1),(33,-1.7),(34,1),(33.5,5),(32,8.4),(29,11),
               (23,11.1),(16.9,8.1),(13,5),(10,6.2),(8,9.6),(4,12.4),
               (-2,13),(-7,11.5),(-12,8.5),(-18,8.6),(-24,11),
               (-25,13),(-24,15.6),(-21,16.8),(-18,16)]
        g.turn([(11.1,137),(18,137),(19,138.7),(18,140.1),(11.1,140.1)],
               'keeper',36,p)
    pipe(g,[Vector((x,128.6,z))+turn @ Vector((a,0,b)) for a,b in clips],
          1.83 if replaced else 1.47,'tin' if replaced else 'zinc')
    for t in (clock,clock+pi):
        b=Vector((cos(t),0,sin(t)))
        o=Vector((x,128.6,z))
        g.rod(o+b*10.4,o+b*11.18,2.07,'iron',12,.13)

def tracks(g,x,i,rng):
    """Guide slot with two actual steel running faces. Polished along
    travel, darker where excess grease has built up at either stop."""
    g.box((x,BED-11,1),(63,25,641),'oxide',14,3)
    g.box((x,178,1),(49,14,577),'red',10,2.5)
    g.box((x,166,1),(30,14,539),'iron',7,1)
    g.box((x,158,1),(16,3.3,480),'wet',4,.8)
    for k in SIDES:
        g.box((x+k*17.5,161,1),(14,24,567),'red',6,2.8)
        g.box((x+k*10.2,154,1),(4.5,10.7,532),'gun',2.1,.95)
        g.box((x+k*9.4,148.6,-5),(2.3,1,470),'steel',1,.33,k=3)
        for j in range(5):
            hit=rng.uniform(-188,155)
            g.rod((x+10*k,148.09,hit),(x+10.2*k,148.12,hit+rng.uniform(18,61)),
                  rng.uniform(.21,.55),'gun' if j%2 else 'rim',6,0)
        # Paired wear pads on red-painted transverse stops.
        g.box((x,163,271*k),(47,30.6,30),'red',6,2.3,k=4)
        g.box((x,146.7,259*k),(36,4.1,6.7),'oxide',2,1.5,k=3)
        g.turn([(0,176),(9.5,176),(11.8,179),(11.8,184),(0,184)],
               'gun',24,(x,0,302*k))
        hex_head(g,(x,170.5,302*k),8.6,6.2,rng.uniform(0,1),'cadmium')
        # Two grease deposits under the loaded pin thrust faces.
        trace(g,16.48,rng.uniform(2.7,3.4),rng.uniform(1.4,2.22),1.86,139,
              'oil',rng,(x,211*k),.56,.42)
    for k in SIDES:
        weld(g,(x+18,148.5,256*k),(-36,0,0),(0,-1,0),(0,0,-1),3.61,'oxide',8+i+2*k)
    for j in SIDES:
        angle=((-1.23,-.48) if i<0 else (1.9,.77))[int(j>0)]
        split_pin(g,x,211*j,angle)

def side_screw(g,side,z,angle,m):
    """Washer and socket head viewed edge-on while the arm turns.
    Five intervals along each flat broach the hex recess into a round seat."""
    mat=around((-side,0,0)) @ spin(angle)
    p=Vector((side*560,250,z))
    g.turn([(0,-4),(24,-4),(26,-2),(26,3),(0,3)],'gun',36,p,mat)
    # Machine out the bore. Transition to a round-head outside wall.
    rings=g.turn([(10.7,-19),(15.96,-19),(17.8,-17.8),
                  (18.5,-16.5),(18.5,-6),(17.1,-4),(15,-3.7),(0,-3.7)],
                 m,30,p,mat,close=False)
    outer=rings[0]
    for r,y,key in ((9.71,-18.75,'steel'),(8.82,-17.79,'zinc'),
                    (8.82,-9.5,'iron'),(7.75,-9,'black')):
        row=[]
        for j in range(30):
            a=(j//5)*pi/3
            b=a+pi/3
            t=(j%5)*.2
            u=(1-t)*cos(a)+t*cos(b)
            v=(1-t)*sin(a)+t*sin(b)
            row.append(g.point(p+mat @ Vector((u*r,y,v*r))))
        g.join(row,outer,key)
        outer=row
    g.face(tuple(outer),'black',False)

def guides(shop,rng):
    g=Batch(shop,'Cheeks')
    for i in SIDES:
        x=GUIDE_X*i
        tracks(g,x,i,rng)
        for j,z in enumerate(SIDE_Z):
            side_screw(g,i,z,rng.uniform(0,pi/3),'zinc' if j!=2 else 'forged')
    g.finish()

def ground_lug(g,o,theta,stud):
    """Tinned palm with compression barrel, brazed standing boss and stud."""
    def end(l,y=0): return Vector(o)+mat @ Vector((l,y,0))
    mat=spin(theta)
    # Upper anchor goes straight into the shoe. The second pad has a
    # small vertical foot fastened to the electrical outer barrel.
    if stud:
        g.box((o[0],176,128),(56,34,42),'border',7,3)
        g.box((o[0],161,137),(49,11,35),'gun',6,2)
    g.rod(end(0,-1),end(0,14),19,'gun',36)
    g.rod(end(0,-5.5),end(0,0),15.2,'keeper',32)
    g.box(end(12,-2.4),(26,5.5,19),'keeper',4,1,mat,4)
    g.rod(end(0,-8.5),end(0,-5),12,'cold',32)
    hex_head(g,end(0,-16),9.5,8,theta-.15,'zinc')
    g.rod(end(0,-19),end(0,-15),5.4,'cadmium',20,.9)
    for start,finish,r,m in ((20,41,9,'keeper'),(24,27,9.5,'zinc'),
                             (32,35,9.5,'zinc'),(41,46,7.5,'iron')):
        g.rod(end(start,-3),end(finish,-3),r,m,20)
    return end(44,-3)

def bonding(shop):
    """Short flexible tinned braid between studs. Its pressed ends
    disappear into both sleeves. The heavy bundle holds the shallow bow."""
    g=Batch(shop,'Bond')
    a=ground_lug(g,(106,BED-11,181),-.612,False)
    b=ground_lug(g,(314,145,136),pi+.28,True)
    u=Vector((.84,-.33,-.55)).normalized()*47
    v=Vector((-.92,.04,-.31)).normalized()*48
    def curve(t):
        q=1-t
        return a*q**3 + 3*(a+u)*t*q*q + 3*(b+v)*t*t*q + b*t**3 + Vector((0,-.022,-.012))*(16*t*t*q*q*1000)
    start=len(g.v)
    woven_strap(g,curve)
    ob=g.finish()
    if base.shot_id()!='S2': return
    # Only the compliant section between the crimps rolls under load.
    # Rotate its bow about the chord. Neither termination can drift.
    ob.shape_key_add(name='COUPLE_Laid')
    sk=ob.shape_key_add(name='COUPLE_Roll')
    sk.id_data.name='COUPLE_Bond slack'
    sk.slider_min=-1
    anchor=a*.001
    axis=(b-a).normalized()
    span=(b-a).length*.001
    for i in range(start,len(g.v)):
        p=Vector(g.v[i])
        t=max(0.,min(1.,((p-anchor).dot(axis)/span-.05)/.9))
        weight=16*t*t*(1-t)*(1-t)
        sk.data[i].co=anchor+Matrix.Rotation(.268*weight,3,axis) @ (p-anchor)
    for frame,k in [(-2,.51),(14,.62),(28,.55),(49,.18),(66,-.24),
                    (79,-.32),(93,-.69),(97,-.84),(100,.32),
                    (103,-.13),(106,.055),(110,0.)]:
        sk.value=k
        sk.keyframe_insert('value',frame=frame)
    sk.id_data.animation_data.action.name='COUPLE_Bond settling'

def woven_strap(g,curve):
    """Opposing sets of flat tinned wires alternate over and under
    one another on an elliptical former. Parameterise by perimeter so
    the spacing stays constant as they wrap the narrow edge."""
    ra,rb=6.1,2.69
    def ellipse(a):
        return Vector((ra*cos(a),rb*sin(a)))
    perim=[0]
    for i in range(256):
        perim.append(perim[-1]+(ellipse((i+1)*tau/256)-ellipse(i*tau/256)).length)
    def angular(distance):
        arc=perim[-1]*((distance/tau)%1.)
        k=min(255,bisect.bisect_right(perim,arc)-1)
        return (k+(arc-perim[k])/(perim[k+1]-perim[k]))*tau/256
    frames=[]
    for j in range(BRAID_STEPS+1):
        t=j/BRAID_STEPS
        tangent=(curve(t+.001)-curve(t-.001)).normalized()
        side=tangent.cross(Y).normalized()
        side=side*cos(.34*t)+tangent.cross(side)*sin(.34*t)
        depth=tangent.cross(side)
        frames.append((curve(t),side,depth,tau*t*BRAID_TURNS))
    # A dark compacted core visible only through the braid.
    old=None
    for p,side,depth,_ in frames[::4]:
        row=[g.point(p+side*(5.65*cos(i*tau/12))+depth*(2.13*sin(i*tau/12)))
             for i in range(12)]
        if old: g.join(row,old,'gun')
        else: g.face(tuple(reversed(row)),'gun',False)
        old=row
    g.face(tuple(row),'gun',False)
    # Each visible strip stands for one flat bunch of fine threads.
    for family in SIDES:
        for j in range(BRAID_STRANDS):
            key=('zinc','cold','zinc','forged')[j%4]
            bundle=[]
            for p,side,depth,q in frames:
                a=angular(j*tau/BRAID_STRANDS+family*q+.43)
                x,y=ellipse(a)
                n=(side*(x/(ra*ra))+depth*(y/(rb*rb))).normalized()
                height=family*.53*cos(BRAID_STRANDS*q)
                bundle.append((p+side*x+depth*y+n*height,n))
            old=None
            for i,(p,n) in enumerate(bundle):
                d=(bundle[min(i+1,BRAID_STEPS)][0]-bundle[max(i-1,0)][0]).normalized()
                u=d.cross(n).normalized()
                v=d.cross(u)
                row=[g.point(p+u*x+v*y) for x,y in ((2.51,0),(1.77,.56),(-1.77,.56),
                                                    (-2.51,0),(-1.77,-.56),(1.77,-.56))]
                if old: g.join(row,old,key)
                else: g.face(tuple(reversed(row)),key,False)
                old=row
            g.face(tuple(row),key,False)

def linear_rails(g):
    """Two moving rails; the slots below them receive the skew arm sleeves."""
    for i in SIDES:
        x=i*RAIL_X
        g.box((x,447,-115),(80,39,163),'oxide',10,3)
        g.box((x,471,-150),(82,17,86),'gun',13,3)
        # Compression stop bolted against the back of the shoe.
        g.turn([(0,474),(37,474),(39,477),(39,483),(37,486),
                (36,486,'seal'),(36,494),(0,494)],'iron',36,(x,0,RAIL_Z))
        for j in SIDES:
            for k in SIDES:
                a=(x+31*j,485,RAIL_Z+31*k)
                hex_head(g,a,8,6,.21*i+.32*j,'gun',around((0,-1,0)))
        g.rod((x,471,RAIL_Z),(x,1208,RAIL_Z),25,'chrome',36)
        g.rod((x,1188,RAIL_Z),(x,1206,RAIL_Z),28,'iron',36)
        g.rod((x,1194,RAIL_Z),(x,1200,RAIL_Z),28.75,'zinc',36)

def bearing(shop,side):
    """A slide block connects to the existing fixed Ø139 arm sleeve.
    At release this stays on the sleeve while its rail travels 490 mm.
    Counter-travel in the keyed carrier space is zero in the lagoon
    shot and complete before the first frame of the close shot."""
    g=Batch(shop,'Bearing.'+('L' if side<0 else 'R'))
    x=side*RAIL_X
    a=base.lut('Arm2')['connected']
    y=1161 if side<0 else 1045
    # X cos(a)+Y sin(a) = arm local X.
    sx=(470*side-y*sin(a))/cos(a)
    # Real clearance in the bearing bore. Two wiped ends and two oil seals.
    g.turn([(26,-24),(44,-24),(47,-20),(47,-14,'oxide'),
            (46,-13),(46,13),(47,14,'gun'),(47,20),(44,24),(26,24)],
           'gun',40,(x,y,RAIL_Z))
    for j in SIDES:
        g.turn([(26,-2),(47.8,-2),(47.8,2),(26,2)],'zinc',32,(x,y+21*j,RAIL_Z))
    # Upper bridge to the fixed sleeve. The sleeve is a decagon, so the
    # 67 mm inner radius beds into its corners and sits clear of the flats.
    g.turn([(67,-21),(80,-21),(84,-17),(84,30),(80,34),(67,34)],
           'border',40,(sx,y,-221),Matrix.Rotation(a,3,'Z'))
    sign=1 if sx>x else -1
    end=x+sign*33
    g.box(((sx+end)/2-21,y,RAIL_Z+8),(abs(sx-end)-42,55,44),'oxide',9,3)
    ob=g.finish()
    # Sample the same eased throw as shared.set_tower. Keep the two
    # extra keys either side of that very short action for the shutter.
    start=base.ARM_START[1]
    f0=math.floor(base.frame_at(start))
    f1=math.ceil(base.frame_at(start+.135))
    for f in range(f0-2,f1+3):
        q=max(0,min(1,(base.time_at(f)-start)/.135))
        ob.location.y=-base.PULL*q*q*(3-2*q)
        ob.keyframe_insert(data_path='location',index=1,frame=f)
    ob.animation_data.action.name='COUPLE_Stroke.'+str(side)

def hydraulic_feeds(g,i,a,b,lines,flex):
    """Feed and return, in the narrow strip outboard of the cylinder.
    Hard 90-degree adapters at the ports, slack between the swages."""
    g.box((i*551,587,7),(39,111,61),'oxide',8,3)
    axis=around((-i,0,0))
    for j,q in enumerate((.363,.823)):
        _,u,z=a.lerp(b,q)
        # Union on the barrel, elbow turned down past the outer tie.
        g.rod((576*i,u,z),(602*i,u,z),9,'gun',16)
        hex_head(g,(596*i,u,z),12,10,q,'cadmium',axis)
        g.box((602*i,u,z),(17,18,19),'gun',5,1.7,k=3)
        g.rod((602*i,u,z-6),(602*i,u,z-22),8,'keeper',14)
        g.rod((602*i,u,z-23),(602*i,u,z-33),8.8,'zinc',16)
        v=557+58*j
        h=13 if j else 1
        # Common distribution block set into the side of the clevis.
        hex_head(g,(581*i,v,h),13,12,.14+q,'gun',axis)
        g.rod((577*i,v,h),(595*i,v,h),8.3,'zinc',16)
        g.rod((594*i,v,h),(603*i,v,h),7,'iron',16)
        # A bent, reinforced line clears the nose of the next fitting.
        r=6.2 if j==0 else 5.4
        path=[]
        for k in range(19):
            t=k/18
            l=1-t
            y=u*(l**3+3*t*l*l)+v*(3*t*t*l+t**3)+(30 if j else -25)*4*l*t
            x=602+6.6*16*l*l*t*t
            depth=(z-30)*l**3+3*(z-63)*t*l*l+3*(h+48)*t*t*l+(h+22)*t**3
            path.append((x*i,y,depth))
        path += [(602*i,v+(-2 if j else 2),h+11),(600*i,v,h+5),(596*i,v,h)]
        start=len(flex.v)
        pipe(flex,path,r,'seal',12)
        lines.append((start,path,i,j))
        # Two crimps, right on the hard shoulder of the swage.
        for h0 in (22.5,28):
            g.rod((602*i,u,z-h0),(602*i,u,z-h0-1.3),9.36,'iron',14,.34)
        g.rod((602*i,v,h+5),(602*i,v,h+22),8.6,'gun',16)
        g.rod((602*i,v,h+19),(602*i,v,h+25),9.2,'zinc',16)
        g.box((600*i,v,h+2),(16,16,17),'gun',4,1.5,k=3)

def cylinder_caps(g,i,a,b):
    """Tie rods pass through the lobes of both end plates."""
    unit=(b-a).normalized()
    orientation=around(unit)
    for t in (.264,.95):
        g.box(a.lerp(b,t),(82,16,85),'oxide' if t<.5 else 'gun',
              10,2.3,orientation,k=4)
    for j in SIDES:
        # Exposed pair only, the inboard pair is behind the wall.
        d=orientation @ Vector((i*28,0,j*28))
        g.rod(a.lerp(b,.18)+d,a.lerp(b,1.05)+d,4,'zinc',12)
        g.rod(a.lerp(b,.189)+d,a.lerp(b,.23)+d,7,'gun',8)
        g.rod(a.lerp(b,.982)+d,a.lerp(b,1.002)+d,8,'zinc',18)
        hex_head(g,a.lerp(b,1.032)+d,7,7.7,j*.44,'gun',around(-unit))

def actuator(g,i,lines,flex):
    """Close-coupled cylinder with two eyes and a double-shear link."""
    x=552*i
    a=Vector((x,471,150))
    b=Vector((x,675,205))
    c=Vector((x,791,236))
    low=(534*i,704,-2)
    # The double shear foot is integral to the crossbar cheek.
    g.box((i*523,674,-4),(82,165,128),'oxide',22,5)
    g.rod(low,c,25,'oxide',24)
    g.rod(a,b,35,'red',32)
    g.rod(b,c,20,'chrome',32)
    for t,m in ((.19,'oxide'),(.28,'gun'),(.80,'gun'),(.96,'iron')):
        u=a.lerp(b,t)
        g.rod(u,u+(c-a).normalized()*10,38.3,m,28)
    # Packed lip, a fine line of oil at the exit and the burnished
    # end of stroke on the visible ram.
    direction=(c-b).normalized()
    g.turn([(19.8,0),(29,0),(29,4),(24,5,'seal'),(23,9),
            (21,9,'oil'),(20,10),(19.8,10)],'nickel',30,b,around(direction))
    g.rod(b+direction*54,b+direction*59,20.09,'steel',24,.08)
    cylinder_caps(g,i,a,b)
    hydraulic_feeds(g,i,a,b,lines,flex)
    axis=around((-i,0,0))
    for j,(_,y,z) in enumerate((a,c,low)):
        depth=(600,598,585)[j]
        r=(48,41,37)[j]
        p=(depth*i,y,z)
        g.turn([(0,0),(.84*r,0),(r,4),(r,89),(.91*r,93),(0,93)],
               'iron' if j!=2 else 'oxide',44,p,axis)
        g.turn([(0,-5),(.66*r,-5),(.72*r,-3),(.72*r,1),(0,1)],'zinc',32,p,axis)
        hex_head(g,((depth+13)*i,y,z),.49*r,8.45,j*.45,'gun',axis)
        if i<0:
            # Retaining rings against the heavy washer. Their ears
            # run outside the flats and are clocked for plier access.
            alpha=(.74,3.65,2.33)[j]
            dia=r*.577
            g.turn([(dia-1.12,-4),(dia-1.12,-5.86),(dia,-6.7),
                    (dia+2,-6.7),(dia+2.7,-5.82),(dia+2.7,-4)],
                   'gun' if j!=1 else 'forged',34,p,axis,(alpha+.28,alpha+tau-.28))
            for l in SIDES:
                t=alpha+.19*l
                c0=Vector(p)+axis @ Vector(shifted(0,0,t,dia+1.31,-7))
                g.turn([(1.37,0),(3.44,0),(3.86,.5),(3.86,2.54),(1.37,2.54)],
                       'nickel',10,c0,axis)
        # Warm pin shoulder.
        g.rod((i*(depth+14),y,z),(i*(depth+12.2),y,z),6,'keeper',20)

def feed_flex(ob,lines):
    """Let the two short hoses at each ram roll around their chords.
    Pinned swages at either end. The stiffer feed lags the small line."""
    if base.shot_id()!='S2': return
    ob.shape_key_add(name='COUPLE_Feeds clamped')
    for j in range(2):
        sk=ob.shape_key_add(name='COUPLE_' + ('Feed','Return')[j],from_mix=False)
        sk.id_data.name='COUPLE_Flexible lines'
        sk.slider_min=-1
        for start,path,side,loop in lines:
            if loop!=j: continue
            anchor=Vector(path[0])*.001
            axis=(Vector(path[18])*.001-anchor).normalized()
            # Both ends of the hose remain embedded in the swages.
            # Leave the first and last cross sections completely alone.
            for k in range(1,18):
                t=k/18
                angle=(.224 if j else -.19)*16*t*t*(1-t)*(1-t)*side
                turn=Matrix.Rotation(angle,3,axis)
                for v in sk.data[start+k*12:start+(k+1)*12]:
                    v.co=anchor+turn @ (v.co-anchor)
        for frame,val in ((-3,.62),(12,.83),(31,.73),(47,.21),(67,-.48),
                          (87,-.63),(96,-.84),(99,.27),(103,-.08),(107,0)):
            sk.value=val
            sk.keyframe_insert('value',frame=frame+1-j)
    ob.data.shape_keys.animation_data.action.name='COUPLE_Line inertia'

def drive(shop):
    # Keep the crosshead rigid so finish._slides can seat its rods and
    # bearing blocks on SPAN's bored guides when the whole set is built.
    flex=Batch(shop,'Hydraulics')
    lines=[]
    g=Batch(shop,'Crosshead')
    g.box((0,base.BRACKET_Y*1000,15),(1038,216,153),'iron',19,4)
    # Raised lands under the three high jumpers. Low sockets are on the
    # common crosshead. HOSES supplies all the necks and top ferrules.
    for j in (0,3,6):
        x,y,z=(v*1000 for v in base.loop_ends(j)[0])
        g.box((x,y,135),(92,125,96),'gun',10,4)
    for j in (1,2,4,5,7,8):
        x,y,z=(v*1000 for v in base.loop_ends(j)[0])
        w=min(100,base.LOOP_RADII[j]*1900)
        g.box((x,y,70),(w,129,50),'border',7,2)
    for i in SIDES:
        x=i*518
        g.box((x,565,7),(75,236,117),'oxide',9,4)
        actuator(g,i,lines,flex)
    for x in base.PLUG_X:
        g.rod((x*1000,BACK-1,0),(x*1000,598,0),56,'zinc',40)
    linear_rails(g)
    g.finish()
    feed_flex(flex.finish(),lines)
    for i in SIDES:
        bearing(shop,i)

def counterbores(g,outer,inner):
    """Eight blind Ø25 seats cut into one continuous flange. Outer and
    inner lists share their vertices with the turned surface. The hex
    crowns stay entirely below the plane of the quick-release shoulder."""
    step=len(outer)//FLANGE_BOLTS
    def edge(idx):
        p=Vector(g.v[outer[idx]])
        q=Vector(g.v[inner[idx]])
        return [g.point(p.lerp(q,w)*1000) for w in (.25,.5,.75)]
    bridges=[edge(i*step-step//2) for i in range(FLANGE_BOLTS)]
    for i in range(FLANGE_BOLTS):
        clock=i*tau/FLANGE_BOLTS
        x,z=BCD_R*cos(clock),BCD_R*sin(clock)
        ring=[j%len(outer) for j in range(i*step-step//2,i*step+step//2+1)]
        border=([outer[j] for j in ring]+bridges[(i+1)%FLANGE_BOLTS]
                +[inner[j] for j in reversed(ring)]+list(reversed(bridges[i])))
        theta=[math.atan2(1000*g.v[idx][2]-z,1000*g.v[idx][0]-x) for idx in border]
        for r,y,m in ((13.65,1.8,'turned'),(13.11,2.24,'rim'),(12.14,3.88,'nickel'),
                      (12.14,14,'gun'),(11.7,14.5,'black')):
            loop=[g.point(shifted(x,z,a,r,y)) for a in theta]
            g.join(loop,border,m)
            border=loop
        g.face(tuple(border),'iron',False)

def shell(g,index):
    """The leading land is only 2 mm wide. Relief behind the contact,
    a lapped outer bevel and a shallow V cut catch very different sky."""
    # Outboard edge, inner thrust face, retainer's groove, back to field.
    section=[(118,1.8,'rim'),(118.55,.37),(118.98,0),
             (121,0,'chrome'),(122.2,1.3),(OUTER,2.2,'steel'),
             (OUTER,8.1,'rim'),(120.7,9.8,'gun'),(120.7,12,'nickel'),
             (OUTER,13.65,'steel'),(OUTER,15.8),(122.08,16.7,'nickel'),
             (122.08,18.2,'steel'),(122.08,28.6,'rim'),(121.16,29.5,'gun'),
             (121.16,31.2,'steel'),(122.08,32.1),(122.08,33.4,'rim'),(OUTER,34.3),(OUTER,35.4,'rim'),(121.7,37.2),
             (119.5,39,'zinc'),(92,39),(87,42),(60,42),(60,6),
             (78,6,'iron'),(78,4.5),(84,4.5,'rim'),(84,1.3),
             (85.6,.1,'turned'),(87,.1,'gun'),(87.6,1.45),
             (88,1.8),(89,1.8,'chrome'),(89.45,1.49),(90,1.8)]
    rows=g.turn(section,'turned',close=False)
    counterbores(g,rows[0],rows[-1])
    # Blued locking collar. The two lips either side are shim stock.
    g.turn([(65,39),(116,39),(118.5,40.5),(118.5,44),(116,46),
            (65,46)],('bronze','steel','gun')[index],80)
    alloy=('sleeve','iron','nickel')[index]
    g.turn([(71,44),(112,44),(116,46),(117,48,'nickel'),(117,51),
            (115,53,alloy),(115,74,'gun'),(117,76),(117,79,'tin'),
            (114,81),(110,83),(70,83)],'iron',88)
    # A narrow alternating reflection gives the locking sleeve some depth.
    g.turn([(114,59),(115.6,60),(115.6,64),(114,65)],'seal',84)
    g.turn([(66,82),(111,82),(116,83.6),(116,89),(113,91),
            (100,91),(BARREL,96),(BARREL,131,'steel'),(95,133),
            (95,136,'rim'),(BARREL,137),(BARREL,151,'gun'),
            (97,153),(97,165),(66,165)],'zinc',84)
    g.turn([(66,159),(115,159),(119,160.5),(OUTER,164),
            (OUTER,172,'gun'),(120,174),(120,180,'zinc'),
            (OUTER,182),(OUTER,195),(120,198),(108,198),
            (108,BED+1),(66,BED+1)],'border',80)
    g.turn([(102,198),(120,198),(OUTER,201),(OUTER,BED+1),(102,BED+1)],'iron',80)
    # Close-fitting detent shoes beneath the outside diameter. On the
    # air line the keeper bridges the circumferential spring groove.
    for k in range(COLLAR_KEYS):
        a=(k+.04+.14*index)*tau/COLLAR_KEYS
        v=spin(a)
        w=(21,35,18)[index]
        g.box(shifted(0,0,a,117,63),(8,29,w),'gun' if index!=1 else 'zinc',3,1.65,v,3)
        if index==1 or cos(a)<-.32:
            # Recess and peened retaining pin on the visible side.
            n=Vector((cos(a),0,sin(a)))
            c=Vector(shifted(0,0,a,121,63))
            g.rod(c-n*1.3,c+n*.54,7 if index==1 else 6,'iron',16,.42)
            g.rod(c,c+n*1.29,4 if index==1 else 3.6,'cadmium',12,.6)
    # Dressed edges of the overlapping split ring on the pipe barrel.
    g.turn([(92,103),(94,103),(96,105),(96,119,'gun'),(95,121),(92,121)],
           ('gun','tin','keeper')[index],80)
    a=(2.87,2.85,2.41)[index]
    g.box(shifted(0,0,a,97,112),(7,18,14),'keeper',2,.8,spin(a),2)


def heel(g,index):
    """Flange where each barrel passes through the platen. Machined
    pads, dark packing line and four ears bolted to the backing."""
    # The pneumatic and power feeds are retained by smaller ears than
    # the heavier air line. Clocking differs to clear the ground return.
    clock=(-.135,.013,.19)[index]
    rin=119
    color=('gun','sleeve','temper')[index]
    g.turn([(rin,195),(125,195),(127,197),(127,204,'seal'),
            (128,204),(128,207),(117,207)],color,84)
    # Use the actual pressure plate order. The machined surfaces tuck
    # into the rounded studs, with their heads outside the register.
    for j in range(4):
        a=clock+pi/4+j*pi/2
        r=(138,140,137)[index]
        h=(14,18,13)[index]
        mat=spin(a)
        c=Vector(shifted(0,0,a,r,BED))
        anchor=Vector(shifted(0,0,a,129,BED+.36-h/2))
        g.box(anchor,(r-129+40,h,40),'border',12,2.4,mat,3)
        g.turn([(0,0),(12.51,0),(14.28,1.27),(14.28,3.62),(0,3.62)],color,22,
               c-Y*(h+2.86))
        hex_head(g,c-Y*(h+10.37),10.22,7.85,1.38*(j+1)+clock,
                 'nickel' if (index+j)%3 else 'forged')
    # Paired locking dogs capture the groove on the air neck. The
    # polished ram of the cross pin peeks out of the top jaw.
    if index==1:
        a=2.85
        d=Vector((cos(a),0,sin(a)))
        side=Vector((-sin(a),0,cos(a)))
        c=Vector((0,112,0))+107*d
        for t in SIDES:
            g.box(c+side*9.2*t,(29,22,12),'nickel',3.8,1.55,spin(a),3)
        g.rod(c-side*19,c+side*19,5.37,'keeper',16)
        hex_head(g,c-side*22,8.86,7.93,.4,'steel',around(side))
        g.rod(c+side*15,c+side*21.7,7.6,'sleeve',14)


def seals(g,index):
    # The grooved elastomer returns close to flush when released. The
    # sleeve is pressed inside the ring, never outside the receiver bore.
    q=(.93,.14,1.21)[index]
    start=[(51,7),(52,1.9),(54,1),(56,1,'lip'),(57,.5),(58,0),
           (59,.18),(60,1,'seal'),(62,1.5)]
    if index==2:
        start=[(58,7),(58,1.9),(59,.5,'lip'),(60,.12),(62,1.2,'seal')]
    seal=g.turn(start+[(65,1.3),(67,.58),
            (68,q*.42,'lip'),(70,.1),(71.4,q),(72,1.45,'seal'),
            (73,.87),(74,.14),(76,.05),(77,1),(77.7,2.7),
            (77.7,13),(start[0][0],13)],'seal',100)
    # A ridge is squeezed a little to one side. Seat and sleeve stay
    # concentric. The unsupported rubber alone swells between them.
    rand=random.Random(SEED+index+40)
    phase=rand.uniform(-pi,pi)
    for i in range(100):
        a=i*tau/100
        growth=.92*cos(2*a+phase)+.68*cos(5*a-.77*phase)+rand.uniform(-.15,.15)
        for row in seal:
            n=row[i]
            x,y,z=g.v[n]
            r=math.hypot(x,z)*1000
            f=max(0,1-abs(r-65)/10)
            if f and y<.003:
                g.v[n]=(x+.001*f*growth*cos(a),y+.00015*f*(growth+.3),z+.001*f*growth*sin(a))
    # Inner keeper is a split spring ring in a groove. Leave a drain at
    # the bottom, with a chamfered dark bed and two bored plier ears.
    g.turn([(77.5,4.6),(77.5,2.9),(83.9,2.9),(83.9,4.8)],'black')
    finish=('keeper','tin','sleeve')[index]
    ang=-pi/2 + (-.25,.13,.44)[index]
    g.turn([(77.95,2.98),(77.95,1),(78.8,.3),(82.6,.3),
            (83.45,1),(83.45,2.98)],finish,128,
           arc=(ang+.155,ang+tau-.155))
    for side in SIDES:
        t=ang+.113*side
        p=shifted(0,0,t,80.8,0)
        g.turn([(1.89,3),(1.89,.82,'rim'),(2.61,.15,finish),
                (3.82,.15),(4.05,.47),(4.05,2.6),(3.90,3)],finish,20,p)
    # The anti-rotation nib clocks the insert.
    a=(1.06,1.72,1.45)[index]
    g.box(shifted(0,0,a,(57,57,59)[index],2.6),(10,5,10),'cadmium',2,.85,spin(a),4)

def small_bolts(g,rng,index):
    for j in range(FLANGE_BOLTS):
        a=tau*j/FLANGE_BOLTS
        p=shifted(0,0,a,BCD_R,0)
        g.turn([(0,11.1),(10.7,11.1),(11.34,11.7),(11.34,14.7),
                (0,14.7)],'cold' if j in (1,5) else 'zinc',22,p)
        h=rng.uniform(7.05,8.58)
        clock=rng.uniform(0,pi/3)
        key=('nickel','tin','forged')[index]
        if j in DARK_HEADS[index]: key='sleeve'
        if (index,j) in ((0,1),(1,6),(2,3)): key='cadmium'
        # Centre air line sees frequent service. Flush socket screws
        # clear the narrower throat of the bore. Other two have die cups.
        if index==1:
            mat=spin(clock)
            pos=(p[0],11.27-h,p[2])
            rings=g.turn([(6,0),(8.6,0),(9.83,1.17),(9.83,h-1),(9,h),(0,h)],
                         key,24,pos,mat,close=False)
            last=rings[0]
            for r,y,metal in ((5.5,.24,'cold'),(4.63,1,'steel'),
                              (4.63,h-1.6,'temper'),(4.4,h-1.28,'iron')):
                row=[]
                for k in range(24):
                    t=(k%4)*.25
                    a=clock+(k//4)*pi/3
                    b=a+pi/3
                    row.append(g.point((p[0]+r*((1-t)*cos(a)+t*cos(b)),
                        pos[1]+y,p[2]+r*((1-t)*sin(a)+t*sin(b)))))
                g.join(row,last,metal)
                last=row
            g.face(tuple(last),'black',False)
        else:
            hex_head(g,(p[0],11.27-h,p[2]),9.90,h,clock,key,
                     dish=1.15 if key=='sleeve' else .56+.23*sin(clock*6))

def pneumatic(g):
    """Pneumatic check valve with a deep annular opening and spring poppet."""
    g.turn([(38,47),(38,6,'bronze'),(39,-1),(41,-2,'nickel'),(43,-2),
            (44,-1,'seal'),(45.6,.4),(48,.4,'nickel'),(48.5,-.9),
            (51,-.9),(53,1),(53,13),(51,17),(51,47)],'iron',88)
    g.turn([(18,45),(18,1,'steel'),(19,-4),(20,-6,'nickel'),(22,-6),
            (23.4,-4,'gun'),(23.4,30),(26,33),(30,48),(19,48)],'iron',68)
    # A small pilot valve and a compression land in the centre of the
    # poppet. The spring behind it is out of sight down the spindle bore.
    g.turn([(0,-5.8),(3.35,-5.8,'chrome'),(3.97,-6.34),(4.26,-7.17),
            (5.30,TIP,'keeper'),(9.10,TIP,'rim'),(10.3,-7.4),
            (10.74,-6.32,'gun'),(11.84,-5.86,'steel'),(13,-6),
            (15,-4.3),(16,-2.4,'rim'),(16.8,0),(16.8,3,'black'),
            (14,4),(14,15),(0,15)],'gun',72)
    g.turn([(0,-7.4),(1.39,-7.4),(2.35,-7.09),(2.76,-6.1),(2.76,-5.5),
            (0,-5.5)],'keeper',18)
    for j in range(POPPET_VANES):
        a=tau*(j+.11)/POPPET_VANES
        g.box(shifted(0,0,a,31,21),(18,22,4.75),'forged',1.85,.85,spin(a),3)
    g.rod((0,12,0),(0,44,0),10,'gun',40)
    g.turn([(0,42),(47,42),(47,48),(0,48)],'iron',64)

def air(g):
    """Open conditioning throat. The LIFE origin is just outside the lip."""
    g.turn([(44,164),(44,42,'gun'),(44,7,'zinc'),(45,-1,'chrome'),
            (46,TIP+2.3),(47,TIP+.74),(47.7,TIP,'steel'),(49.73,TIP,'nickel'),
            (51,TIP+.38,'rim'),(52.4,TIP+1.2),
            (53,-5.8,'steel'),(53,-1.5),(54,0),(54,16),
            (56,23),(56,166)],'iron',100)
    # Deep turn of the dark air passage, visible through the screen.
    g.turn([(0,167),(38,167),(42,122),(44,121),(44,174),(0,174)],'black',72)
    # Stainless debris guard, well behind the mouth, dark through centre.
    for j in range(-STRAINER_HALF_COUNT,STRAINER_HALF_COUNT+1):
        h=j*6.2
        d=sqrt(45**2-h*h)
        g.rod((-d,36,h),(d,36,h),.78,'nickel',7,0)
        g.rod((h,37,-d),(h,37,d),.75,'gun',7,0)
    g.turn([(41,40),(41,31),(42,29),(45,29),(45,40)],'gun',64)
    for i in SIDES:
        g.rod((-43,33,i*15),(43,33,i*15),1.52,'nickel',12)

def electrical(g):
    """Twelve silver-gilt contact tips in separate moulded insulators."""
    g.turn([(55.4,9),(55.4,-4,'rim'),(56.4,-6),(58,-6,'nickel'),(59.2,-5),
            (59.2,-2.6),(59,-1),(59,.2),(59,18),(55.4,18)],'gun',96)
    g.rod((0,16.4,0),(0,29,0),57,'bakelite',72)
    # Deep socket insert with moulded concentric rib between the banks.
    g.turn([(32,17),(32,13),(33,12),(34,13),(34,17)],'black',64)
    g.turn([(0,15),(7,15),(9,15.66),(9,17),(0,17)],'seal',32)
    for count,r,clock in TERMINALS:
        for j in range(count):
            a=radians(clock)+j*tau/count
            p=shifted(0,0,a,r,0)
            g.turn([(0,8.2),(6.8,8.2),(7.45,9.2),(7.45,14.1),
                    (8.2,14.7),(8.2,17.8),(0,17.8)],'iron',18,p)
            g.turn([(0,6.92),(5,6.92,'nickel'),(6.09,7.37,'sleeve'),(6.21,9),(0,9)],'black',16,p)
            # A rounded burnished lead-in, a fine dark retention groove,
            # and a freshly wiped band on the projecting contact.
            finish='gold' if (count+j)%5 else 'brass'
            g.turn([(0,TIP),(1.88,TIP),(3.11,-7.54),(4.09,-6.29),
                    (4.18,-5.5,'brass'),(4.18,-3.5,finish),(4.2,.3,'bronze'),
                    (3.87,.76),(3.87,2,'gold'),(4.22,2.57),(4.35,6.94),
                    (4.35,8),(0,8)],finish,16,p)
            if j%3==1:
                trace(g,3.03,.43-j,.94,.66,-7.45,'score',random.Random(SEED+j),
                      (p[0],p[2]),.46,.08)

def trace(g,r,angle,span,width,y,m,rng,center=(0,0),ragged=.18,relief=.065,drift=0):
    """Thin irregular arc with a wet or freshly scored highlight. Taper
    at each end, crown the surface slightly in the middle. y is the bed."""
    n=max(5,int(span*r/2.75))
    last=None
    dx,dz=center
    for j in range(n+1):
        u=j/n
        a=angle+span*u
        middle=r + (u-.5)*drift+rng.uniform(-.12,.12)*width*ragged
        w=width*.5*max(.10,sin(pi*u)**.39)*rng.uniform(1-ragged,1+ragged)
        row=[g.point(shifted(dx,dz,a,middle+w*f,y-relief*h)) for f,h in
             ((-1,.52),(0,1.15),(1,.42))]
        # Seat each trace into the substrate. The invisible return
        # lies below the weathered surface and closes the section.
        row.append(g.point(shifted(dx,dz,a,middle,y+.22)))
        if last:
            g.join(row,last,m)
        else:
            g.face(tuple(reversed(row)),m,False)
        last=row
    g.face(tuple(last),m,False)

def bead(g,c,size,m,rng,mat=IDENT,sides=8):
    """Sessile cap with a flat wetting foot and a pointed uphill tail."""
    w,d,h=size
    t=rng.uniform(-.33,.33)
    last=None
    if sides>8:
        shape=((.87,-.22),(1.13,.035),(1,.16),(.96,.53),(.82,.77),
               (.57,.92),(.33,.99),(.16,1))
    else:
        shape=((.82,-.24),(1.12,.06),(.93,.4),(.62,.78),(.26,.96))
    for r,b in shape:
        row=[]
        for j in range(sides):
            a=t+j*tau/sides
            v=sin(a)*r
            u=cos(a)*r*(1-.23*v)
            p=Vector((w*(u-.079*v),-d*b,h*(v+.265*v*v-.122*b)))
            row.append(g.point(Vector(c)+mat @ p))
        if last: g.join(row,last,m)
        else: g.face(tuple(reversed(row)),m,False)
        last=row
    g.face(tuple(last),m)

def seat_history(g,index):
    """Transfer arcs from the receiver. Sealing land, shoulder, traces of
    lubricant in the retainer groove, salt line and broken wet meniscus."""
    rng=random.Random(ARC_SEED+index)
    origin=(.64,3.2,5.13)[index]
    # A wiping stroke broken at the counterbores. Width and cut taper off
    # into single isolated polishing lines. No wear over open holes.
    for j in range(FLANGE_BOLTS):
        a=j*tau/FLANGE_BOLTS
        wear=.535+.427*cos(a-origin)
        if wear>.33:
            trace(g,114.72,a+.14,.48,1.94*wear,1.8,'glint',rng,drift=.4)
            trace(g,112.9,a+.15,.40,1.22*wear,1.8,'score',rng)
            trace(g,92.65,a+.13,.53,1.88*wear,1.8,'score',rng)
        if j in ((1,2,6),(3,4,7),(1,3,5))[index]:
            trace(g,96.5,a+.19,.36,1.12,1.8,'glint',rng,drift=-1.7)
            for l in range(3):
                trace(g,rng.uniform(97,110),a+.167+rng.uniform(0,.15),
                      rng.uniform(.18,.31),rng.uniform(.4,1.3),1.8,'line',rng,drift=1.6)
        # Nick at the edge of a fastener from a socket.
        if rng.random()<.43:
            p=(BCD_R*cos(a),BCD_R*sin(a))
            trace(g,14.68,a+pi*.4,.74,rng.uniform(.75,2.05),1.8,'scratch',rng,p,.31)
    for i in range(2):
        a=(origin+pi*i+.3)%tau
        trace(g,75.16,a,rng.uniform(.54,1.13),3.16,.113,'oil',rng,ragged=.43,relief=.34)
        trace(g,75.01,a+.16,.41,1.23,.052,'wet',rng,relief=.305)
    # Pressed seals acquire a broken pale line at their rolled edge.
    for j in range(SEAL_BLOOM[index]):
        a=rng.uniform(.06,5.91)
        trace(g,69.82,a,rng.uniform(.05,.39),rng.uniform(.74,2.24),
              .083,'sweat' if j%3 else 'salt',rng,ragged=.65,relief=.346)
    # A second water line gathers below the contact. Keep liquid on
    # the recessed field, with a dry crescent on the high side.
    for j in BRINE_ARCS[index]:
        a0=tau*j/FLANGE_BOLTS
        a=a0+rng.uniform(.178,.255)
        trace(g,91.7,a,.227,1.8,1.8,'wetmetal',rng,ragged=.64,relief=.194)
        for k in range(BRINE[index]):
            t=a+rng.uniform(-.035,.31)
            w=rng.uniform(.63,2.23)
            r=rng.uniform(93.1,99.4)
            if k%4==0:
                r+=rng.uniform(2,15)
            pt=shifted(0,0,t,r,1.72)
            if min(math.hypot(pt[0]-BCD_R*cos(b),pt[2]-BCD_R*sin(b))
                   for b in (a0,a0+tau/FLANGE_BOLTS))>14.7+w:
                bead(g,pt,(w,min(1.45,w*.72),w*rng.uniform(.75,1.7)),
                     'film' if k%6 else 'brine',rng)
    for a in (4.38,4.99):
        w=rng.uniform(1.3,2.0)
        bead(g,shifted(0,0,a,116.1,1.72),(w,min(1.16,w*.74),min(2.5,w*1.5)),'film',rng)
    # Small scuffs along the relieved circumference behind the lip.
    for j in range(5):
        t=rng.uniform(1.23,4.55)
        d=rng.uniform(17.4,32.3)
        w=rng.uniform(.38,1.02)
        g.turn([(122,d),(122.29,d+.04),(122.29,d+w),(122,d+w)],
               'glint' if j%2 else 'gun',8,arc=(t,t+rng.uniform(.10,.33)))

def condensate(shop,index,x):
    """Water in the bottom of the gasket seat, and tiny beads immediately
    behind the polished shoulder. No falling particles here. LIFE models
    the detached drops at the lowest point. Separate closed meshes keep
    absorption out of the multi-material metal assemblies."""
    rng=random.Random(SEED+120+index)
    g=Batch(shop,'Brine.'+SERVICES[index],x)
    # A rolled meniscus, broken where the two materials start to de-wet.
    # It sits between the inner keeper and the compliant black seal.
    start=(3.46,2.87,4.87)[index]
    for i in range((3,5,2)[index]):
        t=start+rng.uniform(.035,.119)
        span=rng.uniform(.15,.39)
        trace(g,77.58,t,span,rng.uniform(1.2,2.63),.562,
              'water',rng,ragged=.48,relief=.83,drift=.27)
        for j in range(rng.randrange(3,7)):
            w=rng.uniform(.71,1.83)
            where=shifted(0,0,t+rng.uniform(0,span),rng.uniform(76.3,79.3),.42)
            bead(g,where,(w,.95*w,w*1.11),'water',rng)
        start=t+span
    # Water on the visible edges of the compression ridges. It catches
    # the sky at different angles to the radial tooling marks below it.
    for k in range((2,4,1)[index]):
        a0=rng.uniform(3.63,5.8)
        for j in range(rng.randrange(5,9)):
            a=a0+rng.uniform(-.18,.21)
            w=rng.uniform(.63,1.95)
            r=rng.uniform(63,72)
            y=1.37 if r<66 else (.72 if r<68 else .42)
            bead(g,shifted(0,0,a,r,y),(w,w*.99,1.28*w),'water',rng)
    # Small clusters bedded in the cylindrical shell on the way around
    # to the drain. Keep the working curve clear for a moving bead.
    for k in range((2,3,1)[index]):
        a0=rng.uniform(2.14,4.49)
        for j in range(rng.randrange(5,10)):
            d=rng.uniform(18.8,27.8)
            a=a0+rng.uniform(-.21,.24)
            if index==0 and abs(d-23)<2.8: continue
            w=rng.uniform(.67,1.71)
            axis=Vector((cos(a),0,sin(a)))
            c=axis*121.98+Y*d
            mat=Matrix((-Y,-axis,Y.cross(axis))).transposed()
            bead(g,c,(w,.97*w,1.23*w),'water',rng,mat)
    # Water banks against the loose side of the clamp at the bottom
    # of the lip. Most beads remain small, a few pairs have just met.
    for a,w,d in (((4.49,2.42,9.85),(4.31,1.56,6.7)),
                  ((4.65,2.15,10.6),(4.57,1.7,11),(4.94,1.93,8.8)),
                  ((4.01,1.6,8.6),))[index]:
        axis=Vector((cos(a),0,sin(a)))
        c=axis*120.71+Y*d
        mat=Matrix((-Y,-axis,Y.cross(axis))).transposed()
        bead(g,c,(1.42*w,1.41*w,1.28*w),'water',rng,mat,12)
        for j in range(3):
            theta=a+(j+1)*rng.uniform(.033,.055)
            axis=Vector((cos(theta),0,sin(theta)))
            c=axis*120.64+Y*rng.uniform(9.64,11.63)
            r=rng.uniform(.64,1.39)
            bead(g,c,(r,r*1.19,r*.98),'water',rng,mat)
    g.finish()

def wet_track(shop,label,pos,rx,keys,cap):
    """A very thin column left by a travelling drop. Each station
    is fixed in the enamel. Only the thin meniscus rises out of the
    grain as the leading edge passes, just behind the centre of the cap."""
    rng=random.Random(SEED+429+label)
    g=Batch(shop,'Wick.%02d'%label)
    x,z,length=pos
    last=None
    # The lower surface of the film overlaps the platen. Its two edges
    # are irregularly pinned, broken on the more chalky sections.
    stations=[]
    n=round(length/2.12)
    for j in range(n+1):
        t=j/n
        r=rx*rng.uniform(.34,.73)*(.96+.56*(1-t)**5)
        shift=(rng.random()-.5)*1.1
        thick=rng.uniform(.047,.332)
        row=[]
        stations.append(row)
        for u,depth in ((-1,-.07),(-.86,.053),(-.52,thick),(.01,thick*1.09),
                        (.6,thick*.87),(1,.016),(.97,-.12)):
            row.append(g.point((x+7.8*t-3.8*t*t+shift+u*r,BED-depth+.44,z-t*length)))
        if last:
            for k,finish in enumerate(('wet','wet','film','wet','film','wet','wet')):
                i=(k+1)%len(row)
                g.face((row[k],row[i],last[i],last[k]),finish)
        else:
            g.face(tuple(row),'wet',False)
        last=row
    g.face(tuple(reversed(last)),'wet',False)
    obj=g.finish()
    basis=obj.shape_key_add(name='COUPLE_Pinned')
    basis.id_data.name='COUPLE_Film%02d'%label
    # Find when the animated centre actually reaches each cross section.
    # Sampling here avoids any driver dependency after the file is saved.
    zcurve=cap.animation_data.action.fcurves.find('location',index=2)
    def arrival(t):
        start,stop=keys[0][0],keys[-1][0]
        target=(z-length*t)*.001
        for _ in range(15):
            f=(start+stop)*.5
            if zcurve.evaluate(f)>target: start=f
            else: stop=f
        return stop
    for j in range(0,n+1,2):
        sk=obj.shape_key_add(name='COUPLE_Contact %02d'%j,from_mix=False)
        for row in stations[j:j+2]:
            for i in row:
                sk.data[i].co.y-=.00044
        f=arrival((j+.48)/(n+1))
        for frame,v in ((f-.63,0),(f+.31,1)):
            sk.value=v
            sk.keyframe_insert('value',frame=frame)
    basis.id_data.animation_data.action.name='COUPLE_Runnel.%02d'%label

def runner(shop,label,kind,pos,rx,keys):
    """A wetting front creeps, stalls on a scratch, then moves again.
    The capillary footprint stays pinned at the substrate. Stock water
    and absorption from craft on one closed manifold per drop."""
    rng=random.Random(SEED+label)
    g=Batch(shop,'Meniscus.%02d'%label)
    bead(g,(0,0,0),(rx,.89*rx,1.24*rx),'water',rng,sides=18)
    obj=g.finish()
    obj.rotation_mode='QUATERNION'
    last=None
    for frame,q,stretch in keys:
        if kind=='side':
            a=pos[1]+q*1.23
            axis=Vector((cos(a),0,sin(a)))
            pt=axis*122.01+Y*pos[2]+Vector((pos[0],0,0))
            mat=Matrix((-Y,-axis,Y.cross(axis))).transposed()
        elif kind=='seal':
            a=pos[1]-q*.736
            pt=Vector(shifted(pos[0],0,a,63.3,1.42))
            mat=spin(a)
        else:
            x,z,length=pos
            pt=Vector((x+4*q+3.8*q*(1-q),BED-.04,z-length*q))
            mat=IDENT
        obj.location=pt*.001
        rot=mat.to_quaternion()
        if last: rot.make_compatible(last)
        obj.rotation_quaternion=last=rot
        # Surface tension rounds a stalled drop. A moving one elongates
        # at essentially constant volume until it encounters the next lip.
        b=.73+.27*q
        obj.scale=(b*stretch**-.37,b*stretch**-.63,b*stretch)
        for field in ('location','scale','rotation_quaternion'):
            obj.keyframe_insert(field,frame=frame)
    obj.animation_data.action.name='COUPLE_Capillary.%02d'%label
    if kind=='plate':
        wet_track(shop,label,pos,rx,keys,obj)
    if kind=='side':
        # Reproject interpolated positions onto the cylindrical lip at
        # build time. Even the fastest section stays against the steel.
        action=obj.animation_data.action
        X=action.fcurves.find('location',index=0)
        Z=action.fcurves.find('location',index=2)
        centre=pos[0]*.001
        angles=[(f,math.atan2(Z.evaluate(f),X.evaluate(f)-centre))
                for f in range(keys[0][0],keys[-1][0]+1)]
        for f,t in angles:
            obj.location.x=centre+.12201*cos(t)
            obj.location.z=.12201*sin(t)
            obj.keyframe_insert('location',index=0,frame=f)
            obj.keyframe_insert('location',index=2,frame=f)

def water_motion(shop):
    if base.shot_id()!='S2':
        return
    runner(shop,1,'side',(-310,3.02,23),2.82,
           [(1,0,1),(30,.05,1.15),(41,.17,1.38),(51,.35,1.79),(58,.47,1.2),
            (65,.48,1),(80,.78,1.75),(90,.96,1.26),(96,.99,1.12),(105,1,1)])
    runner(shop,2,'seal',(0,5.50,0),2.66,
           [(1,0,1),(41,.1,1.06),(55,.34,1.45),(64,.41,1.1),
            (82,.5,1.03),(93,.81,1.68),(97,.94,1.41),(102,.99,1),(109,1,1.1)])
    runner(shop,3,'plate',(-54,-113,109),3.66,
           [(1,0,1),(39,.08,1.26),(55,.24,1.85),(63,.29,1.09),(73,.31,1.23),
            (88,.76,2.18),(96,.96,1.64),(99,.98,1.14),(106,1,1.1)])
    runner(shop,4,'plate',(-296,-124,45),2.94,
           [(1,0,1),(45,.02,.98),(59,.04,1.22),(71,.3,1.69),
            (77,.54,1.91),(82,.75,1.36),(90,.83,1.1),(99,.93,1.26),(108,1,1)])


def service(shop,index,x,rng):
    g=Batch(shop,'Face.'+SERVICES[index],x)
    shell(g,index)
    seals(g,index)
    small_bolts(g,rng,index)
    (pneumatic,air,electrical)[index](g)
    seat_history(g,index)
    g.finish()
    foot=Batch(shop,'Barrel bed.'+SERVICES[index],x)
    heel(foot,index)
    foot.finish()
    condensate(shop,index,x)

class Shop:
    def __init__(self):
        self.parent=base.lut('Carrier2')
        self.collection=base.collection('COUPLE')
        self.mats=finishes()

def build():
    shop=Shop()
    rng=random.Random(SEED)
    shoe(shop,rng)
    guides(shop,rng)
    drive(shop)
    bonding(shop)
    for j,x in enumerate(base.PLUG_X):
        service(shop,j,x,rng)
    water_motion(shop)
    # Hide only the original visual meshes. Keep shared motion on Arm2,
    # Carrier2 and Loops2, including any other packages parented to them.
    for child in shop.parent.children:
        if child.type=='MESH' and child.name.startswith(('BASE_P.L.Carrier shoe','BASE_P.L.Coupling 2.')):
            child.hide_render=True
            child.hide_set(True)
