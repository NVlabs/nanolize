"""North Spur 17 | ice on the weather side of the inspection pane.
Coordinates within the drawing routines are millimetres right/up/out from
the exposed lower left. Object meshes and shader coordinates use metres.

Primary controls for the next pass
* SPRAYS + CURLS define the raised frost. powder_map() fills the spaces
  between barbs with a packed mask and shares an atlas with the far edges.
* The optical opening follows base.OPTICAL_*. Do not put a glass sheet there.
* HERO_RUNS, CREEPS and FAR_RUNS give the bead paths and the Z at chosen frames. The threads,
  their follower droplets and shape keys all derive from those heights.
* THAW cuts local channels in both granular ice and packed frost. WIPES
  and FINGER_TRACES keep the old handling marks outside the instrument scale.
"""
import bpy
import base
from random import Random
from math import pi, sin, cos, radians, atan2, hypot, exp

SEED_ICE=77142
ATLAS_W,ATLAS_H,ATLAS_SCALE=576,196,8
NUCLEI=389
FAR_NUCLEI=964
FAR_STRIP_W,FAR_STRIP_D,FAR_SCALE=304,180,.163
CHIP_SITES=1520
PRISM_CLUSTERS=615
CURLS=[
    (16,24,67,-82,102,16),(51,56,12,61,69,19),(97,45,63,-115,49,16),
    (28,84,46,-102,82,19),(25,109,37,73,37,15),(8,167,-21,52,57,11),
    (15,204,47,-84,91,18),(30,198,-31,-45,53,12),(48,267,71,-73,78,16),
    (49,277,27,-86,91,12),(119,19,46,66,82,18),(132,41,59,-91,69,12),
    (170,28,33,-29,27,11),(229,11,115,-91,56,12),(328,6,168,-71,48,11),
    (345,9,31,47,60,13),(362,18,9,34,76,15),(465,7,85,101,59,9),
    (514,14,146,-78,63,16),(535,9,31,97,77,19),(500,38,77,121,59,12)
]
SEED_WET=2701
SEED_USE=614
COLONIES=49
SATELLITES=4600
ISLANDS=35
PINNED=78
MICRO=206
RINGS=31
SCRATCHES=37
DIRT=104
FIBRES=11
MENISCI=15
OILY_ARCS=3
DUST_RINGS=16
RAIN_TRACKS=26
FINGER_TRACES=[(121,167,-.82),(457,114,-.29),(475,107,-.46)]
REFROZEN_TRAILS=[(26,210),(46,338),(78,273),(118,139),(178,75),(226,54),
                 (378,69),(511,86)]
X,R=base.CLEAR_X
Z,T=base.CLEAR_Z
Y=base.GLASS_Y
W,H=(R-X)*1000,(T-Z)*1000
SX,SZ=(base.METER_SIGHT[0]-X)*1000,(base.METER_SIGHT[2]-Z)*1000
RX,RX2=[(x-X)*1000 for x in base.RUNOFF_X]

# roots, growth direction and sweep in degrees, length, width of main stem
SPRAYS=[
 (1,20,47,-24,161,1.8),(3,16,78,-13,109,1.2),(8,23,22,-27,94,1.1),
 (5,90,12,23,97,1.48),(0,85,41,18,84,1.12),(2,96,-29,8,55,.9),
 (3,168,-14,-16,73,1.38),(0,165,28,5,49,.95),
 (8,207,17,16,111,1.4),(3,206,-19,-10,71,1.),(2,210,69,-52,148,1.6),
 (1,304,-4,-32,148,2.1),(1,310,28,12,90,1.35),
 (91,1,63,37,69,1.28),(92,6,23,20,67,1.),(122,1,66,-13,130,1.59),
 (122,1,29,-20,151,1.35),(132,2,113,32,70,.92),
 (245,1,119,-31,57,1.),(248,2,55,-28,52,.7),
 (328,2,69,-29,45,.94),(352,1,48,-40,99,1.2),(353,1,113,13,70,1.15),
 (437,0,47,14,42,1.),(508,2,124,17,93,1.25),(512,1,76,-22,102,1.32),
 (509,1,34,-8,153,1.92),(563,2,112,14,62,.9)
]

# X, Z, radius in mm, and slip/lock timing. Coordinates relative to CLEAR.
# z(frame) is monotone. The horizontal path x(z) follows the same crooked capillary channel
# as the trail. The wide drop is beside the dial as the supply dips.
HERO_RUNS=[
 (RX,330,4.03,[(1,326),(14,312),(22,287),(33,282),(43,273),(57,234),(61,231),
               (base.SAG[0],199),(base.SAG[1],183),(base.SAG[2],151),(base.SAG[3],119),
               (86,96),(96,88),(106,55),(120,38)]),
 (RX2,342,3.59,[(1,293),(9,291),(16,285),(22,254),(28,209),(37,163),(52,148),(66,138),
                 (78,87),(96,62),(115,61),(120,54)]),
 (93,304,2.24,[(1,283),(22,236),(42,224),(50,191),(65,151),(91,145),(113,90),(120,85)]),
 (394,322,2.81,[(1,319),(15,303),(38,302),(47,286),(58,221),(66,193),(87,191),(102,162),(120,91)]),
 (228,122,2.01,[(1,121),(9,116),(24,66),(44,56),(63,55),(78,46),(87,25),(120,18)]),
 (346,125,1.62,[(1,124),(51,119),(74,107),(81,101),(104,34),(120,26)]),
 (130,332,1.54,[(1,326),(24,322),(43,318),(48,310),(66,269),(73,263),(102,261),(120,225)]),
 (459,182,2.11,[(1,177),(10,157),(30,140),(59,139),(65,125),(78,65),(88,52),(104,48),(120,36)]),
 (258,355,2.14,[(1,352),(13,313),(31,301),(54,298),(71,292),(105,279),(120,270)]),
 (541,321,1.86,[(1,318),(29,282),(48,276),(63,230),(96,197),(105,162),(120,107)])
]

# Cloth tracks are separated into clusters along the very outside of hand-size
# clearings, where the rag deposited grease and salt as it came to a stop.
WIPES=[(214,123,111,2.9,1.12),(277,180,132,1.42,.91),
       (314,201,143,-1.31,1.43),(438,169,91,.24,1.51)]

# Length, depth and inward slope for clean fingers cutting into a freeze line.
# 'foot' is a point on either the bottom or the left gasket.
THAW=[(0,68,45,.16,6.9),(0,116,42,.39,3.75),(0,181,72,-.08,9.3),
      (0,247,65,.28,10.3),(0,288,31,.03,5.4),(70,0,27,1.39,5.),
      (98,0,39,1.21,6.7),(182,0,66,1.56,6.2),(219,0,29,1.14,4.3),
      (398,0,52,2.11,8.5),(459,0,35,1.41,3.7),(519,0,52,.96,6.8)]

# Smaller, independent crystals: broken hexagonal plates, sector dendrites and
# hoar needles advancing into clear space after the first freeze.
ROSETTES=[
 (22,138,13.5),(64,249,16),(62,159,10),(135,85,13.4),(95,208,8),
 (41,97,15),(198,43,11.5),(356,28,17),(483,64,12),(501,43,9),
 (93,306,17.1),(84,282,8.3),(81,62,6.7),(62,68,21),(143,48,7.5),
 (419,40,8.1),(390,30,9.4),(122,298,7),(13,263,11)]


# ----------------------------- Mesh helpers and weather-side coordinates

def xyz(x,z,h=0): return (X+x*.001,Y-h*.001,Z+z*.001)

def inside(x,z,m=.0): return m<x<W-m and m<z<H-m

def shift(p,a,l): return p[0]+cos(a)*l,p[1]+sin(a)*l

def sat(a): return min(1,max(0,a))

def blocked(x,z):
    return hypot(x-SX,z-SZ)<base.METER_CLEAR*1000+2 or (385<x<499 and 120<z<230)

def lerp(a,b,t): return a+(b-a)*t

class Batch:
    def __init__(self,name,materials):
        self.name='GLASS_'+name
        self.materials=materials
        self.v=[]; self.f=[]; self.mi=[]
    def face(self,indices,m=0):
        self.f.append(indices); self.mi.append(m)
    def output(self,smooth=False):
        if not self.f: return
        mesh=bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.v,[],self.f)
        for m in self.materials: mesh.materials.append(m)
        mesh.polygons.foreach_set('material_index',self.mi)
        if smooth: mesh.polygons.foreach_set('use_smooth',[True]*len(self.f))
        mesh.update()
        ob=bpy.data.objects.new(self.name,mesh)
        col.objects.link(ob)
        return ob


# ----------------------------- Materials and pane

def shader(name):
    mat=bpy.data.materials.new('GLASS_'+name)
    mat.use_nodes=True
    tree=mat.node_tree
    tree.nodes.clear()
    return mat,tree.nodes.new,tree.links.new

def link(L,v,sock):
    if isinstance(v,(float,int,tuple)): sock.default_value=v
    else: L(v,sock)

def mathnode(N,L,op,a,b,clip=False):
    m=N('ShaderNodeMath'); m.operation=op; m.use_clamp=clip
    link(L,a,m.inputs[0]); link(L,b,m.inputs[1])
    return m.outputs[0]

def noise(N,L,vec,scale,detail=3):
    n=N('ShaderNodeTexNoise')
    L(vec,n.inputs['Vector'])
    n.inputs['Scale'].default_value=scale
    n.inputs['Detail'].default_value=detail
    n.inputs['Roughness'].default_value=.63
    return n.outputs[0]

def mix(N,L,f,a,b):
    n=N('ShaderNodeMixShader')
    link(L,f,n.inputs[0]); L(a,n.inputs[1]); L(b,n.inputs[2])
    return n.outputs[0]

def surface(N,L,s): L(s,N('ShaderNodeOutputMaterial').inputs[0])

def solid(name,rgb,rough,alpha=1.,back=0.,grain=0.,metal=0.):
    m,N,L=shader(name)
    p=N('ShaderNodeBsdfPrincipled')
    p.inputs['Base Color'].default_value=(*rgb,1)
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    p.inputs['IOR'].default_value=base.ICE_IOR if back else 1.48
    if grain:
        pos=N('ShaderNodeNewGeometry').outputs['Position']
        n=noise(N,L,pos,1720,2.4)
        bump=N('ShaderNodeBump')
        bump.inputs['Strength'].default_value=grain
        bump.inputs['Distance'].default_value=.00027
        L(n,bump.inputs['Height']); L(bump.outputs[0],p.inputs['Normal'])
        L(mathnode(N,L,'ADD',rough*.28,mathnode(N,L,'MULTIPLY',n,rough*1.5)),p.inputs['Roughness'])
        var=mathnode(N,L,'MULTIPLY',noise(N,L,pos,382),1.45)
        c=N('ShaderNodeMixRGB')
        L(var,c.inputs[0])
        c.inputs[1].default_value=(*(v*.27 for v in rgb),1.)
        c.inputs[2].default_value=(*rgb,1)
        L(c.outputs[0],p.inputs[0])
    s=p.outputs[0]
    if back:
        t=N('ShaderNodeBsdfTranslucent'); t.inputs[0].default_value=(*rgb,1)
        s=mix(N,L,back,s,t.outputs[0])
    if alpha<1: s=mix(N,L,alpha,N('ShaderNodeBsdfTransparent').outputs[0],s)
    surface(N,L,s)
    return m

def water(name,rough=.018,frozen=0.):
    m,N,L=shader(name)
    glass=N('ShaderNodeBsdfGlass')
    glass.inputs['IOR'].default_value=1.333
    glass.inputs['Roughness'].default_value=rough
    glass.inputs['Color'].default_value=(.992,.999,1,1)
    lp=N('ShaderNodeLightPath')
    trans=N('ShaderNodeBsdfTransparent')
    s=glass.outputs[0]
    if not frozen:
        # The outer sheen includes reflection at the wetted contact patch.
        # Only the first interface gets this return.
        glint=N('ShaderNodeBsdfAnisotropic')
        glint.inputs['Roughness'].default_value=.048
        s=mix(N,L,mathnode(N,L,'MULTIPLY',lp.outputs['Is Camera Ray'],.049),s,glint.outputs[0])
    if frozen:
        # Compressed bubbles under a skin of clear ice. The wet crown and
        # its scattering base remain distinguishable in front of the rime.
        p=N('ShaderNodeBsdfPrincipled')
        p.inputs[0].default_value=(.51,.69,.79,1)
        p.inputs['IOR'].default_value=base.ICE_IOR
        p.inputs['Roughness'].default_value=.247
        p.inputs['Coat Weight'].default_value=.87
        p.inputs['Coat Roughness'].default_value=.049
        p.inputs['Metallic'].default_value=.34
        nl=noise(N,L,N('ShaderNodeNewGeometry').outputs['Position'],1493,2.)
        fac=mathnode(N,L,'MULTIPLY',nl,1.52*frozen,True)
        fac=mathnode(N,L,'ADD',.15*frozen,fac,True)
        s=mix(N,L,fac,s,p.outputs[0])
        # A clear, wet rim at grazing angles around the porous frozen heart.
        fres=N('ShaderNodeFresnel'); fres.inputs['IOR'].default_value=1.333
        glaze=N('ShaderNodeBsdfAnisotropic')
        glaze.inputs['Roughness'].default_value=.052
        skin=mix(N,L,fres.outputs[0],trans.outputs[0],glaze.outputs[0])
        s=mix(N,L,.56,s,skin)
    surface(N,L,mix(N,L,lp.outputs['Is Shadow Ray'],s,trans.outputs[0]))
    return m

def materials():
    global ICE,WATER,TRACES
    ICE=[
        solid('Snow_lace',(.72,.815,.845),.33,.92,.19,.64),
        solid('Cored_hoar',(.58,.739,.84),.26,.72,.22,.59),
        solid('Vitreal_tips',(.55,.735,.84),.12,.48,.21,.27,.25),
        solid('Rough_rime',(.81,.821,.84),.42,.98,.18,.74),
        solid('Glitter',(.77,.82,.85),.089,.92,.12,.1,.51),
        solid('Old_crust',(.54,.594,.605),.39,.71,.32,.46)]
    WATER=water('Surface_tension')
    TRACES=[
        solid('Chalk',(.55,.489,.354),.39,.484),
        solid('Cloth',(.51,.612,.71),.29,.111),
        solid('Oleic',(.49,.57,.42),.13,.231,metal=.5),
        solid('Scored',(.68,.75,.82),.2,.49,metal=.36),
        solid('Grit',(.091,.068,.048),.58,.79),
        solid('Silt',(.29,.169,.074),.45,.15),
        solid('Fibre',(.044,.049,.055),.82,.94)]

# ----------------------------- Moisture away from the close corner

# Each new trail follows an old streak in the frost. X, starting Z and travel
# are shared by the packed texture, the drops and their animated raised wakes.
FAR_RUNS=[(63,1021,481),(109,1305,316),(205,1276,309),(373,1241,522),
          (409,1187,289),(602,1312,490),(741,1270,373),(971,1279,427),
          (1062,1251,264),(1276,1311,393),(1367,1176,559),(1429,949,415),
          (1485,704,492),(1524,1279,382),(839,461,382),(1268,473,387)]

def old_path(i,d,s=sin):
    p=.87*i+1.74
    return FAR_RUNS[i][0]+d*.042*cos(p)+3.52*s(.041*d+p)+1.33*s(.097*d+3.1*p)+.58*s(.249*d+.3*p)+.15*s(.59*d-p)

def climate():
    """Two resolutions are sufficient here. This map appears at under a
    pixel per mm in S2. The heated corner has its own close detail."""
    import numpy as np
    nx,nz=int(W),int(H)
    x=(np.arange(nx,dtype='f')+.5)[None,:];z=(np.arange(nz,dtype='f')+.5)[:,None]
    rgba=np.zeros((nz,nx,4),dtype='f')
    rng=np.random.default_rng(22319)
    # A broad hand-cleared pass into the fog. Successive rings of salt and
    # droplets gather along the high arc and in the glove's return pass.
    noise=rng.random((nz,nx),dtype='f')-.5
    edge=np.minimum(np.minimum(x,W-x),np.minimum(z,H-z))
    wave=(.43*np.sin(.036*x+.023*z)+.47*np.sin(.021*z-.017*x)+.26*np.sin(.131*z+.115*x))
    depth=220+50*wave-19*noise
    cloud=np.clip((depth-edge)/148,0,1)
    top=np.clip((z-786+noise*42+wave*90)/373,0,1)
    frost=(.036+.78*cloud+.72*top)*(.87+.29*wave+.42*noise)
    # Unevenly compressed pile along the path of a wiping mitt.
    for cx,cz,a,b,q in [(662,614,602,463,.41),(929,612,506,378,-.19)]:
        dx=x-cx; dz=z-cz
        r=np.hypot((dx*cos(q)+dz*sin(q))/a,(dz*cos(q)-dx*sin(q))/b)
        stripe=.03*np.sin(145*r)+.08*np.sin(r*324)+.09*np.sin(764*r)
        frost*=np.clip(.44+4.3*(r-.97)+stripe,.09,1.)
        frost+=np.clip(1-abs(r-1)*8,0,1)*(.15+stripe+noise*.16)
    # Avoid any seam at the open heated patch.
    rgba[:,:,0]=np.clip(frost,0,1)*np.clip(np.maximum(z-385,x-527)*.009,0,1)
    for i,(x0,z0,d) in enumerate(FAR_RUNS):
        lo=max(0,x0-66);hi=min(nx,x0+66)
        h=z0-z
        dx=x[:,lo:hi]-old_path(i,h,np.sin)
        w=4.48+1.07*cos(i*4)+.55*np.sin(.13*h+i)+.24*np.sin(.32*h)
        off=np.abs(dx)/w
        envelope=np.clip((h+11)*.09,0,1)*np.clip((d+9-h)*.057,0,1)
        clean=np.clip(2.34-off*1.68,0,1)*envelope
        dirty=np.exp(-((off-1.21)*2.67)**2)*envelope
        rgba[:,lo:hi,1]=np.maximum(rgba[:,lo:hi,1],clean)
        rgba[:,lo:hi,2]=np.maximum(rgba[:,lo:hi,2],dirty)
    rgba[:,:,3]=1.
    img=bpy.data.images.new('GLASS_Misted_margins',width=nx,height=nz,alpha=False)
    img.colorspace_settings.name='Non-Color'
    img.pixels.foreach_set(rgba.ravel())
    img.update(); img.pack()
    return img

def moisture(N,L,pos):
    axis=N('ShaderNodeSeparateXYZ'); L(pos,axis.inputs[0])
    uv=N('ShaderNodeCombineXYZ')
    for ax,slot,org,span in [(0,0,X,W),(2,1,Z,H)]:
        d=mathnode(N,L,'SUBTRACT',axis.outputs[ax],org)
        L(mathnode(N,L,'MULTIPLY',d,1000/span),uv.inputs[slot])
    tex=N('ShaderNodeTexImage'); tex.image=humidity; tex.extension='EXTEND'
    L(uv.outputs[0],tex.inputs[0])
    split=N('ShaderNodeSeparateColor');L(tex.outputs[0],split.inputs[0])
    return split.outputs[:3]


def glazing():
    """Real thickness. At normal incidence use unbent transmission and
    Fresnel reflection. Fade both out to pure transmission before the cutout."""
    m,N,L=shader('Float_glass_5mm')
    pos=N('ShaderNodeNewGeometry').outputs['Position']
    axes=N('ShaderNodeSeparateXYZ'); L(pos,axes.inputs[0])
    x,z=axes.outputs[0],axes.outputs[2]
    def calc(op,a,b,clip=False): return mathnode(N,L,op,a,b,clip)
    def outspan(s,p): return calc('MAXIMUM',calc('SUBTRACT',p[0],s),calc('SUBTRACT',s,p[1]))
    dist=calc('MAXIMUM',outspan(x,base.OPTICAL_X),outspan(z,base.OPTICAL_Z))
    fade=calc('MULTIPLY',calc('SUBTRACT',dist,.003),17,True)
    f=N('ShaderNodeFresnel'); f.inputs['IOR'].default_value=1.48
    refl=N('ShaderNodeBsdfAnisotropic')
    mist,clean,salt=moisture(N,L,pos)
    vapour=calc('ADD',calc('MULTIPLY',mist,calc('SUBTRACT',1,clean)),calc('MULTIPLY',salt,.76),True)
    # Wetter toward the heater, rougher close to the cabinet strip.
    fog=calc('MULTIPLY',calc('SUBTRACT',z,T-.43),4.7,True)
    rough=calc('ADD',calc('MULTIPLY',noise(N,L,pos,21),.169),calc('MULTIPLY',fog,.257))
    rough=calc('ADD',calc('MULTIPLY',rough,.38),calc('MULTIPLY',vapour,.22))
    # Rime on the lower return scatters the edge of the reflected strip.
    base_wet=calc('MULTIPLY',calc('SUBTRACT',Z+.356,z),5.,True)
    rough=calc('ADD',rough,calc('MULTIPLY',base_wet,.184))
    L(rough,refl.inputs['Roughness'])
    # Small ripples in old water shift the reflected cloud and snow.
    ripple=N('ShaderNodeBump')
    ripple.inputs['Strength'].default_value=.42
    ripple.inputs['Distance'].default_value=.00019
    L(calc('ADD',mist,salt),ripple.inputs['Height'])
    L(ripple.outputs[0],refl.inputs['Normal'])
    gloss=calc('ADD',calc('SUBTRACT',1.06,calc('MULTIPLY',fog,.22)),calc('MULTIPLY',clean,.57))
    gloss=calc('MULTIPLY',gloss,calc('SUBTRACT',1.,calc('MULTIPLY',base_wet,.43)))
    clear=N('ShaderNodeBsdfTransparent').outputs[0]
    front=mix(N,L,calc('MULTIPLY',calc('MULTIPLY',gloss,fade),f.outputs[0],True),clear,refl.outputs[0])
    dewfilm=N('ShaderNodeBsdfTranslucent')
    dewfilm.inputs[0].default_value=(.625,.726,.759,1)
    front=mix(N,L,calc('MULTIPLY',calc('MULTIPLY',fade,vapour),.114),front,dewfilm.outputs[0])
    surface(N,L,front)
    edge=solid('Ferric_cut',(.072,.18,.152),.13,.63)
    b=Batch('Inspection_panel',[m,edge])
    bite=base.GLASS_BITE
    inner=[(x,z) for z,x in ((base.OPTICAL_Z[0],base.OPTICAL_X[0]),(base.OPTICAL_Z[0],base.OPTICAL_X[1]),
                             (base.OPTICAL_Z[1],base.OPTICAL_X[1]),(base.OPTICAL_Z[1],base.OPTICAL_X[0]))]
    outer=[(X-bite,Z-bite),(R+bite,Z-bite),(R+bite,T+bite),(X-bite,T+bite)]
    b.v=[(x,y,z) for y in [Y,Y+base.GLASS_T] for x,z in outer+inner]
    for i in range(4):
        j=(i+1)%4
        b.face((i,j,j+4,i+4)); b.face((8+j,8+i,12+i,12+j))
        b.face((i,i+8,j+8,j),1)
    pane=b.output()
    pane.visible_shadow=False
    pane.visible_diffuse=False


# ----------------------------- Cross sections, fern stems and side branching

def line(b,pts,width,h,mat=0,profile=None,relief=0.,other=None):
    """Narrow ribbons with optionally split prismatic ridge. Width in mm."""
    k=len(b.v)
    for i,(x,z) in enumerate(pts):
        x0,z0=pts[max(0,i-1)]
        x1,z1=pts[min(i+1,len(pts)-1)]
        dx,dz=x1-x0,z1-z0
        w=width*(profile[i] if profile else 1)*.5/max(.00001,hypot(dx,dz))
        b.v.append(xyz(x+dz*w,z-dx*w,h))
        if relief: b.v.append(xyz(x,z,h+relief*(profile[i] if profile else 1)))
        b.v.append(xyz(x-dz*w,z+dx*w,h))
        if i:
            j=k+(i-1)*(3 if relief else 2)
            if relief:
                b.face((j,j+3,j+4,j+1),mat); b.face((j+1,j+4,j+5,j+2),other if other is not None else mat)
            else: b.face((j,j+2,j+3,j+1),mat)

def blade(b,p,a,l,w,h,m,rm):
    q=shift(p,a,l)
    if not inside(*q,.8) or blocked(*q): return
    i=len(b.v)
    # In the near field the widest blades grow a stepped outer shoulder.
    # Their root and the tip stay attached to the branching colony.
    if l>6 and p[0]<580 and p[1]<380:
        v=sin(p[0]*1.121+p[1]*3.17+a)
        c=shift(p,a,l*(.426+.16*v))
        c=shift(c,a+pi/2,w*.19*v)
        w*=1.11+.43*v
        if v<-.32:
            c=shift(p,a,l*.47)
            f=shift(p,a,l*.79)
            w*=2.38
            b.v.extend([xyz(*p,h),xyz(*shift(c,a-pi/2,w*.57),h),xyz(*shift(f,a-pi/2,w*.31),h+.04),
                        xyz(*q,h),xyz(*shift(c,a+pi/2,w*.31),h),xyz(*c,h+w*.24)])
            b.face((i,i+1,i+2,i+3,i+5),m);b.face((i,i+5,i+3,i+4),rm)
            return
    else:
        c=shift(p,a,l*.38)
    b.v.extend([xyz(*p,h),xyz(*shift(c,a-pi/2,w*.46),h),xyz(*q,h),xyz(*shift(c,a+pi/2,w*.54),h),xyz(*c,h+w*.33)])
    b.face((i,i+1,i+2,i+4),m); b.face((i,i+4,i+2,i+3),rm)

def fern(b,r,root,a,arc,L,w,near,broken,sites,dendrites=None):
    """Anisotropic branching with a single local crystal lattice per branch."""
    u=r.uniform; rnd=r.random; pick=r.choice
    n=int(L/u(1.7,2.9) if near else L/u(4.4,7.9))
    n=max(9,n)
    points=[root]; angles=[]; size=[.91]
    h=u(.14,.39); bend=u(-.14,.14)
    for i in range(n):
        t=i/n
        ang=a+arc*t+bend*sin(t*6)+u(-.045,.045)
        q=shift(points[-1],ang,L/n*u(.72,1.29))
        if not inside(*q,.9) or blocked(*q): break
        points.append(q); angles.append(ang); size.append(u(.8,1.28)*(1-t)**.63)
    if len(points)<3:return
    size[-1]=.035
    line(b,points,w*(.49 if near else .77),h,pick([0,1,3]),size,w*.206,pick([0,1,2,4]))
    sweep=u(.54,1.03); fan=u(.12,.33); rowbias=u(-.57,.57); phase=u(0,6)
    if dendrites is not None:dendrites.append((points,angles,sweep,fan,L,rowbias,broken))
    for side in (-1,1):
        for i,(p,ang) in enumerate(zip(points,angles)):
            t=i/n
            if broken and side==-1 and .29<t<.52: continue
            if rnd()<.13: continue
            if near: sites.append((p,ang))
            aa=ang+side*(sweep+u(-.079,.079)+.11*sin(phase+t*8))
            span=L*fan*(1+rowbias*side)*(.53+.54*sin(t*3.06+.18))*(1-t)**.54
            length=span*u(.54,1.25)
            width=w*(1-t)**.38*u(.28,.76)
            if length<.8: continue
            offset=shift(p,ang,u(.04,.72)*L/n)
            tip=shift(offset,aa,length)
            if not inside(*tip,2) or blocked(*tip): continue
            k=pick([0,1,2,3]); hk=h*u(.88,1.29)
            blade(b,offset,aa,length,width*(.76 if near else 1),hk,k,pick([0,1,2,4]))
            m=min(23,int(length/u(.86,1.4))) if near else min(6,int(length/3.4))
            toothdir=aa+side*u(.59,1.05)
            for j in range(m):
                v=(j+rnd()*.7)/m
                pq=shift(offset,aa,length*v)
                al=(toothdir if rnd()<.68 else ang)+u(-.11,.11)
                l=length*u(.12,.43)*(1-v)**.47
                ww=u(.22,.72)*width
                blade(b,pq,al,l,ww,hk+u(-.04,.1),pick([k,0,1,2,3]),pick([0,1,2,2,4]))
                if near and j%3==0: sites.append((shift(pq,al,l),al))

def border(r,i):
    side=i%4
    if side==0:return (r.uniform(16,W-16),H-3),-pi/2
    if side==1:return (W-3,r.uniform(16,H-16)),pi
    if side==2:return (r.uniform(563,W-16),3),pi/2
    return (3,r.uniform(322,H-24)),0

# ----------------------------- New ice on the older feathered film

# Localised thaw around water carrying dust, measured in the plane of the glass.
EYES=[(28,218,10,15),(78,282,13,9),(70,117,14,9),(40,55,12,16),
      (139,34,8,12),(348,23,17,8),(492,43,10,13)]
def scallop(a,i):
    return 1+.144*sin(3*a+i*2)+.112*cos(6*a-i)+.067*sin(13*a+2*i)+.055*cos(19*a-i)

def lake(x,z):
    if x>100 and z>66:return 9
    for i,(cx,cz,rx,rz) in enumerate(EYES):
        dx=(x-cx)/rx
        if abs(dx)>1.55:continue
        dz=(z-cz)/rz
        if abs(dz)>1.55:continue
        return min(rx,rz)*(hypot(dx,dz)-scallop(atan2(dz,dx),i))
    return 9.

def erode(b):
    """Break back the largest overhanging blades at defrosted spots. Leave
    a few needles projecting past the retreating, scalloped shore."""
    keep=[]; mi=[]
    for face,mat in zip(b.f,b.mi):
        x,_,z=b.v[face[0]]
        if lake((x-X)*1000,(z-Z)*1000)>-.51 and all(lake((b.v[k][0]-X)*1000,(b.v[k][2]-Z)*1000)>-1.1 for k in face[1:3]):
            keep.append(face); mi.append(mat)
    b.f=keep;b.mi=mi

def new_ice_materials():
    # Two differently lit planes per blade, with grey, salt-stained pockets
    # in older, lower growth. The clear facets have a polished reflecting edge.
    return [solid('Silver_spar',(.69,.803,.85),.195,1.,.17,.29,.19),
            solid('Capillary_blue',(.24,.416,.522),.118,.71,.24,.32,.26),
            solid('Rimed_tip',(.842,.85,.842),.33,1.,.29,.51),
            solid('Mirrored_cleavage',(.64,.738,.786),.082,1.,.07,.14,.73),
            solid('Brackish',(.59,.496,.329),.313,.76,.28,.61),
            solid('Pearl',(.739,.79,.81),.218,.79,.21,.35)]

def porous_ice():
    m,N,L=shader('Granular_fins')
    pos=N('ShaderNodeNewGeometry').outputs['Position']
    n=noise(N,L,pos,625,1.75); high=noise(N,L,pos,2318,0.)
    mask=mathnode(N,L,'ADD',n,high)
    alpha=mathnode(N,L,'MULTIPLY',mathnode(N,L,'SUBTRACT',mask,.854),3.2,True)
    p=N('ShaderNodeBsdfPrincipled')
    p.inputs['Base Color'].default_value=(.72,.809,.85,1)
    p.inputs['IOR'].default_value=base.ICE_IOR
    p.inputs['Roughness'].default_value=.213
    bump=N('ShaderNodeBump');bump.inputs['Strength'].default_value=.58
    bump.inputs['Distance'].default_value=.00034
    L(mask,bump.inputs['Height']);L(bump.outputs[0],p.inputs['Normal'])
    surface(N,L,mix(N,L,alpha,N('ShaderNodeBsdfTransparent').outputs[0],p.outputs[0]))
    return m

def plume_profile(t,r,materials):
    """A fluted spine with a series of stepped clear plates, each bearing a
    fringe of granular rosettes. A local x run is 20mm, +z is across."""
    u=r.uniform; pick=r.choice; rn=r.random
    b=Batch('Plume_%02d'%t,materials)
    turn=radians(u(7,38))*pick([-1,1])
    amp=u(.32,.66) if t<8 else u(.81,1.53)
    bias=pick([-1,1])*u(.16,.61)
    spacing=r.randint(20,35)
    phase=u(0,5)
    def p(s,d=0):
        theta=turn*s
        return (20*sin(theta)/turn-sin(theta)*d,20*(1-cos(theta))/turn+cos(theta)*d)
    def v(x,z,h):
        b.v.append((x*.001,-.001*h,z*.001))
    def facet(o,a,length,w,h,m1,m2,dh,chip=.11):
        # Broad at the shoulder. Break the leading face into two terraces.
        i=len(b.v); fr=u(.39,.71)
        def pt(f,g,d):
            q=shift(shift(o,a,f*length),a+pi/2,g*w)
            v(*q,max(.018,h+d))
        pt(0,0,-.05)
        pt(fr,-.48,.01); pt(.91,-chip,.024); pt(1.,.03,.056)
        pt(fr+.13,.519,.016); pt(fr-.07,-.03,dh)
        b.face((i,i+1,i+2,i+3,i+5),m1)
        b.face((i,i+5,i+3,i+4),m2)
    for j in range(spacing+1):
        s=j/spacing
        a=turn*s
        # Alternating bands caused by variable deposition along one face.
        wd=(1-s)**.57*(.68+.31*sin(14*s+phase))*u(.78,1.28)*amp
        h=.081+.22*wd+.038*sin(s*11)
        k=len(b.v)
        for lateral,elev in [(-wd,.013),(-wd*.19,h),(wd*.81,.035)]:
            v(*p(s,lateral),elev)
        if j:
            b.face((prev,k,k+1,prev+1),pick([0,1,1,3]))
            b.face((prev+1,k+1,k+2,prev+2),pick([2,5,0]))
        prev=k
    for side in [-1,1]:
        gap=u(.2,.69)
        slope=u(.57,1.11)
        sweep=u(-.23,.29)
        for j in range(spacing):
            s=(j+rn()*.65)/spacing
            if rn()<.13 or (t%3==0 and side==-1 and gap<s<gap+.2):continue
            a=turn*s+side*(slope+s*sweep+u(-.036,.056))
            origin=p(s)
            l=(1-s)**.48*(.6+.56*sin(s*3.09))*(1+bias*side)*u(2.39,5.48)
            wd=u(.29,.93)*(1-s)**.27*(1.42 if t>=8 else .73)
            h=.079+u(.036,.16)
            m=pick([2,5,0,0,3]) if t!=10 else pick([0,5,4,4])
            facet(origin,a,l,wd*.76,h,pick([1,1,5,0]),m,wd*u(.162,.38))
            # Thin, ridged, porous ice fans between the raised crests.
            # Sides grow at different rates along a common lattice.
            k=len(b.v)
            for t0,lo,hi in ((0,0,0),(.36,-.64,.47),(.58,-.31,.81),(.81,-.41,.38),(.93,-.08,.29)):
                for sign in (lo,hi):
                    size=wd*1.07+l*.16
                    root=shift(origin,a,l*t0)
                    tip=shift(root,a+pi/2,sign*size)
                    v(*tip,.034+.064*(1-t0)+.043*sign)
                if t0 and (t>=8 or j%3==1):
                    n=len(b.v)
                    b.face((n-4,n-2,n-1) if n==k+4 else (n-4,n-2,n-1,n-3),6)
            kmax=int(l/u(.64,1.07))
            for k in range(kmax):
                d=(k+rn())/kmax
                root=shift(origin,a,l*d)
                ang=(a+side*.978 if rn()<.7 else turn*s)+u(-.086,.098)
                ll=l*u(.14,.51)*(1-d)**.53
                facet(root,ang,ll,wd*u(.28,.78),h+.052,m,pick([2,0,3]),u(.043,.17))
            if rn()<.49:
                phi=a+side*pi/3
                foot=shift(origin,a,l*u(.74,1.09))
                for _ in range(r.randint(1,4)):
                    facet(shift(foot,phi,u(-.86,.87)),phi+u(-.15,.15),u(.29,1.23),u(.086,.39),.196,3,2,.13)
    return b.output()

def plumage(dendrites,distant):
    r=Random(7038);u=r.uniform
    plum=Scatter('Cleft_plumes')
    mats=new_ice_materials()
    mats.append(porous_ice())
    bounds=[]
    for j in range(12):
        prof=plume_profile(j,r,mats)
        plum.add_profile(prof)
        px=[v.co.x*1000 for v in prof.data.vertices]
        pz=[v.co.z*1000 for v in prof.data.vertices]
        bounds.append([(x,z) for x in [min(px),max(px)] for z in [min(pz),max(pz)]])
    def sprig(p,a,s,w,h,far=False,retreat=False):
        if not far and s>24:s=24+.51*(s-24)
        q=shift(p,a,s*.65); end=shift(p,a,s)
        if not inside(*end,2.6) or not inside(*p,1.4):return
        if not far:
            if end[0]>108 and 144<end[1]<238: return
            if min(lake(*p),lake(*q),lake(*end))<-.4:return
            if min(hypot(x-SX,z-SZ) for x,z in [p,q,end])<98:return
            if (blocked(*end) or blocked(*q)):return
        kind=r.randrange(12)
        if kind==10 and p[0]>62 and p[1]>44:kind=5
        if retreat:
            scale=(s-2.72)/20
            loss=1-s/(s-2.72)
        else:
            scale=s/20;loss=0
        # Rotated, swept barbs may project past their nominal tip. Seat
        # the complete silhouette inside the gasket at maximum extension.
        corners=bounds[kind]
        dx=[x*(s/20)*cos(a)-z*w*sin(a) for x,z in corners]
        dz=[x*(s/20)*sin(a)+z*w*cos(a) for x,z in corners]
        p=(max(-min(dx),min(W-max(dx),p[0])),max(-min(dz),min(H-max(dz),p[1])))
        plum.point(*p,h,(scale,u(.75,1.16)*(1 if not far else 1.8),w),a,kind,
                   u(6,47),u(47,94),loss)
    for index,(pts,angs,sweep,fan,l,asym,broken) in enumerate(dendrites):
        # Deposition is concentrated in a few families of barbs within each
        # stem, with an air gap in the lee of the tallest protrusions.
        for j in range(r.randint(4,8)):
            side=r.choice([-1,1]);pivot=r.randint(1,len(angs)-1)
            if broken and side<0 and .24<pivot/len(angs)<.59: continue
            bias=u(-.113,.13)
            length=u(9,28)*(1-.53*pivot/len(angs))
            for k in range(r.randint(2,5)):
                v=min(len(angs)-1,pivot+k)
                p=pts[v];a=angs[v]+side*(sweep+bias+u(-.078,.084))
                sprig(p,a,length*u(.49,1.16),u(.41,1.14),u(.19,.61))
    # Fans extend beside, never through, the heated meter and its pilot bank.
    for i,(x,z,a,l) in enumerate([(59,260,-.2,55),(82,222,.7,63),(92,188,-.33,47),
                 (78,118,.39,58),(38,92,.65,42),(127,46,.7,68),(202,27,1.18,54),
                 (282,14,1.79,32),(366,32,.66,48),(414,25,1.21,55),
                 (489,26,2.03,62),(541,39,.97,68)]):
        for k in range(r.randint(6,12)):
            p=shift((x,z),r.uniform(-pi,pi),u(.7,6.4))
            sprig(p,a+u(-.48,.61),l*u(.31,1.),u(.78,1.61),u(.19,.45),
                  retreat=(k in [0,4,6] and i in [1,2,5,8,9]))
    # Loose windward clusters anchor to the sill, with larger breaks between.
    for i in range(137):
        x,z=(u(8,101),u(10,312)) if i<70 else (u(20,554),u(8,45))
        if thaw_distance(x,z)<.1:continue
        for k in range(r.randint(2,5)):
            sprig((x,z),u(-pi,pi),u(3.8,15.5),u(.33,.89),u(.13,.37))
    for side,groups in enumerate(distant):
        for pts,angs,sweep,fan,l,asym,broken in groups:
            for j in range(r.randint(3,9)):
                k=r.randrange(len(angs))
                sign=r.choice([-1,1])
                sprig(pts[k],angs[k]+sign*sweep,u(14,68),u(1.25,3.59),.46,True)
    # Local condensation islands starting on the cold struts behind the pane.
    for x,z,rake,span in [(461,1010,.5,64),(1180,1201,1.4,123),(1482,918,2.7,114),
                    (1362,218,-1.2,77),(813,173,-1.8,54),(128,793,3.4,83),
                    (1102,451,1.2,43),(731,1298,-1.7,102)]:
        for k in range(32):
            # A prevailing rake and a broken halo make separate islands of
            # hoar, with a short tail down the old drip scar.
            a=rake+r.choice([0,0,0,-1,1,2,3])*pi/3+u(-.38,.34)
            p=(x+r.gauss(0,9),z+r.gauss(0,16.2))
            sprig(p,a,span*u(.12,.69),u(.53,2.27),u(.13,.49),True)
    plum.emit(True)


def sprays():
    r=Random(SEED_ICE); u=r.uniform
    sites=[]; dendrites=[]
    b=Batch('Hoar_fern_corner',ICE)
    for j,(x,z,ang,bend,l,w) in enumerate(SPRAYS):
        fern(b,r,(x,z),radians(ang),radians(bend)*1.37,l,w,True,j%3==0,sites,dendrites)
    erode(b)
    b.output()
    c=Batch('Colony_rays',ICE)
    distant=[[] for _ in range(4)]
    for i in range(COLONIES):
        pt,a=border(r,i)
        tilt=u(-.61,.61)
        for k in range(r.randint(2,4)):
            fern(c,r,pt,a+tilt+k*.48-.48,u(-.65,.65),u(49,177),u(1.6,4),False,i%7==0,sites,distant[i%4])
    c.output()
    d=Scatter('Ice_dust')
    for j in range(15):
        b=Batch('Dust_%02d'%j,ICE)
        blade(b,(20,20),0.,1.,1.,.05,j%5,(j*3+j//5)%5)
        b.v=[(x-X-.02,y-Y,z-Z-.02) for x,y,z in b.v]
        d.add_profile(b.output())
    for i in range(SATELLITES):
        p,a=r.choice(sites)
        pt=shift(p,u(-pi,pi),r.expovariate(.31))
        if not inside(*pt,2) or blocked(*pt):continue
        length=u(.19,1.64)
        ang=a+u(-.36,.36);width=u(.19,.74)*length;h=u(.07,.66)
        m=r.randrange(5);k=r.randrange(5)
        if lake(*pt)>-.61:
            d.point(*pt,h,(length,width,width),ang,m+(k%3)*5)
    d.emit()
    plumage(dendrites,distant)
    lamellae(dendrites,distant)
    shards(sites)
    prism_clusters(sites)


# ----------------------------- The granular underlayer and its thaw front

def brine(N,L,clr,p):
    # Older occluded patches have trapped grit and traces of yellow iron.
    pos=N('ShaderNodeNewGeometry').outputs['Position']
    n=noise(N,L,pos,26,3.)
    weather=mathnode(N,L,'MULTIPLY',mathnode(N,L,'SUBTRACT',n,.606),9.3,True)
    patch=N('ShaderNodeMixRGB')
    L(weather,patch.inputs[0])
    link(L,clr,patch.inputs[1])
    patch.inputs[2].default_value=(.65,.452,.235,1)
    L(patch.outputs[0],p.inputs['Base Color'])

def granular():
    """Salt-and-pepper fringe of a slushy snow deposit. Edge alpha comes from
    hand-shaped tongues below, branching detail is under a millimetre."""
    m,N,L=shader('Vapour_crust')
    geo=N('ShaderNodeNewGeometry')
    pos=geo.outputs['Position']
    n1=noise(N,L,pos,34,4.5); n2=noise(N,L,pos,314,3.1); n3=noise(N,L,pos,2110,1.9)
    def c(op,a,b,cl=False):return mathnode(N,L,op,a,b,cl)
    def scale(a,b):return c('MULTIPLY',a,b)
    attr=N('ShaderNodeAttribute'); attr.attribute_name='GLASS_fill'
    alpha=c('ADD',attr.outputs['Fac'],c('SUBTRACT',n1,.52))
    alpha=c('ADD',alpha,scale(c('SUBTRACT',n2,.52),1.25))
    alpha=c('ADD',alpha,scale(c('SUBTRACT',n3,.52),1.3))
    # Gently retreat along the warm, wet margins of an otherwise fixed
    # ice sheet. The texture itself never swims as the ice melts.
    rim=N('ShaderNodeAttribute'); rim.attribute_name='GLASS_liquid'
    heat=N('ShaderNodeValue')
    heat.label='Last thaw'
    for f,v in [(1,-.071),(19,-.057),(41,.018),(61,.064),(87,.11),(120,.149)]:
        key(heat.outputs[0],f,default_value=v)
    wet=c('MULTIPLY',heat.outputs[0],rim.outputs['Fac'])
    alpha=c('SUBTRACT',alpha,wet)
    alpha=scale(c('MULTIPLY',alpha,1.6,True),.91)
    _,channel,_=moisture(N,L,pos)
    alpha=scale(alpha,c('SUBTRACT',1.,scale(channel,.96)))
    p=N('ShaderNodeBsdfPrincipled')
    cm=N('ShaderNodeMixRGB')
    L(c('MULTIPLY',c('SUBTRACT',n3,.29),2.46,True),cm.inputs[0])
    cm.inputs[1].default_value=(.25,.38,.422,1)
    cm.inputs[2].default_value=(.8,.831,.852,1)
    brine(N,L,cm.outputs[0],p); L(c('SUBTRACT',n2,wet,True),p.inputs['Roughness'])
    p.inputs['IOR'].default_value=base.ICE_IOR
    bump=N('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.66
    bump.inputs['Distance'].default_value=.00057
    L(c('ADD',n3,n2),bump.inputs['Height']); L(bump.outputs[0],p.inputs['Normal'])
    t=N('ShaderNodeBsdfTranslucent'); t.inputs[0].default_value=(.71,.806,.86,1)
    s=mix(N,L,.31,p.outputs[0],t.outputs[0])
    surface(N,L,mix(N,L,alpha,N('ShaderNodeBsdfTransparent').outputs[0],s))
    return m

def rime():
    r=Random(SEED_ICE+1); u=r.uniform
    cr=granular()
    b=Batch('Freeze_line',[cr])
    mask=[]; melt=[]
    def point(x,z,h,f,margin=None):
        # Keep rime off the open optical rectangle, even with an opaque
        # material override. Clip only the two strips beside the close-up.
        if margin==0 and z<(base.OPTICAL_Z[1]-Z)*1000+23:
            limit=round((base.OPTICAL_X[0]-X)*1000)
            f-=.85*sat((x-limit+15)/15)
            x=min(limit,x)
        if margin==1 and x<(base.OPTICAL_X[1]-X)*1000+24:
            limit=round((base.OPTICAL_Z[0]-Z)*1000)
            f-=.85*sat((z-limit+15)/15)
            z=min(limit,z)
        b.v.append(xyz(max(-.5,min(W+.5,x)),max(-.5,min(H+.5,z)),h))
        boundary=min(lake(x,z),thaw_distance(x,z))
        melt.append(sat((16-abs(boundary))*.087) if z<340 else .0)
        serration=1.41*sin(x*.53+z*.24)+1.01*cos(z*.8-x*.32)
        mask.append(f-1.47*sat((4-boundary+serration)*.134)*(.31+.69*sat(min(x,z)*.19)))
    for side,length,mean in [(0,H,48),(1,W,39),(2,H,146),(3,W,124)]:
        n=int(length/3)
        phase=u(-4,4)
        for i in range(n+1):
            t=length*i/n
            d=mean*(1+.28*sin(t*.024+phase)+.15*sin(t*.076)+.08*sin(t*.173+phase)+u(-.082,.082))
            if side<2: d*=1+1.12*sat((t-354)/400)
            if side==1: d*=1-.64*exp(-((t-280)/127)**2)
            h=u(.055,.16)
            j=len(b.v)
            for k,(a,f) in enumerate(((0,.92),(.29,.69),(.6,.38),(.85,.08),(1.24,-.26),(1.55,-.83))):
                v=d*a
                x,z=[(v,t),(t,v),(W-v,t),(t,H-v)][side]
                point(x,z,h*(1.05-a*.55),f,side)
                if i and k:b.face((j+k-7,j+k-6,j+k,j+k-1))
    for i in range(ISLANDS):
        (x,z),a=border(r,i)
        if i<9:
            x,z,rad,major,theta=[(15,141,31,48,.1),(50,52,18,43,.65),(29,284,26,76,.27),
                                (138,24,25,51,1.13),(86,11,12,47,0),(374,13,27,58,.57),
                                (445,17,13,34,1.12),(517,23,27,43,1.83),(49,211,17,41,.21)][i]
        else:
            x,z=shift((x,z),a,u(31,102)); rad=u(22,61); major=rad*u(1.16,2.21); theta=a+u(-1.2,1.2)
        j=len(b.v)
        margin=(0 if x<110 and z>60 else 1) if i<9 else {2:1,3:0}.get(i%4)
        h=u(.166,.213)
        point(x,z,h+.015,u(.38,.85),margin)
        for k in range(28):
            ang=k*pi/14; s=u(.65,1.34)
            p=shift(shift((x,z),theta,major*cos(ang)*s),theta+pi/2,rad*sin(ang)*s)
            point(*p,h,-.53,margin)
            b.face((j,j+k+1,j+(k+1)%28+1))
    ob=b.output()
    a=ob.data.attributes.new('GLASS_fill','FLOAT','POINT')
    a.data.foreach_set('value',mask)
    a=ob.data.attributes.new('GLASS_liquid','FLOAT','POINT')
    a.data.foreach_set('value',melt)
# A half-cap with a flat sharp back, gravitational bias and a slight curl.
# Its root on the pane is the origin. One closed volume per refracting lens.

# ----------------------------- Melt and the keyed running film

def cap(b,x,z,h,rad,elong,depth,lean,taper,n,nrings,mat=0,local=False):
    k=len(b.v)
    for ring in range(nrings):
        theta=pi*.5*(ring/nrings)**1.16
        size=cos(theta); crown=sin(theta)
        for i in range(n):
            phi=i*2*pi/n
            vz=sin(phi)*size
            vx=cos(phi)*size*(1-taper*vz)*(1+.037*sin(3*phi+lean*11)*size)
            xv=x+rad*(vx+lean*(vz+.51*vz*vz))
            zv=z+rad*elong*(vz+.23*taper*vz*vz)
            hv=h+rad*depth*crown*(1-.56*vz*taper)
            b.v.append((xv*.001,-hv*.001,zv*.001) if local else xyz(xv,zv,hv))
        if ring:
            o=k+(ring-1)*n
            for i in range(n):
                j=(i+1)%n
                b.face((o+i,o+j,o+n+j,o+n+i),mat)
    b.v.append((x*.001,-(h+rad*depth)*.001,z*.001) if local else xyz(x,z,h+rad*depth))
    c=len(b.v)-1
    for i in range(n):
        b.face((c-n+i,c-n+(i+1)%n,c),mat)
    b.face(tuple(reversed(range(k,k+n))),mat)

def smooth_caps(b):
    ob=b.output(True)
    if ob:
        for p in ob.data.polygons:
            if len(p.vertices)>4:p.use_smooth=False
    return ob

def drop(name,r,large,tail=True):
    b=Batch(name,[WATER])
    cap(b,0,0,0,1,1,1,r.uniform(-.138,.135),r.uniform(.21,.43) if tail else .096,
        32 if large and tail else 24 if large else 12,10 if large and tail else 8 if large else 4,local=True)
    ob=smooth_caps(b)
    if large and tail:
        ob.shape_key_add(name='GLASS_basis')
        # Match the same contact ring as the lens accelerates, and let
        # surface tension pull the crown back into a round cap when pinned.
        for label,lean,taper in [('Relax',.027,.077),('Neck',-.039,.544)]:
            mesh=Batch('profile',[WATER])
            cap(mesh,0,0,0,1,1,1,lean,taper,32,10,local=True)
            sk=ob.shape_key_add(name='GLASS_'+label,from_mix=False)
            sk.data.foreach_set('co',[c for v in mesh.v for c in v])
        ob.data.shape_keys.name=b.name+'_profile'
    return ob

def key(o,f,**values):
    for field,v in values.items():
        setattr(o,field,v)
        o.keyframe_insert(data_path=field,frame=f)

def linear(o):
    for fc in o.animation_data.action.fcurves:
        for k in fc.keyframe_points:k.interpolation='LINEAR'

def height(keys,f):
    for (f1,z1),(f2,z2) in zip(keys,keys[1:]):
        if f<=f2:
            t=sat((f-f1)/(f2-f1))
            return lerp(z1,z2,t*.68+.32*t*t*(3-2*t))
    return keys[-1][1]

def thread(index,r,hero,top,bottom,rad,track,framepos,neck):
    """Progressively reveal a watery ridge. Shape samples are baked into the
    mesh. Width relaxes, separates and ripples as the front goes by."""
    count=max(12,min(300,int((top-bottom)/(1.08 if hero else 5.4))))
    seed=r.random()*35
    ts=[i/count for i in range(count+1)]
    prof=[(-1,0),(-.74,.62),(-.18,.98),(.48,.9),(.91,.43),(1.,0)] if hero else [(-1,0),(-.36,.86),(.51,.79),(1,0)]
    n=len(prof)
    def strip(f):
        v=[]
        for t in ts:
            zz=lerp(top,framepos[f],t)
            xx=track(zz)
            if hero:
                xx+=neck[f]*sat(1-(zz-framepos[f])/(1.81*rad))**2
            wet=sat(1-(zz-framepos[f])/37)
            flow=max(.056,.76+.19*sin(zz*.187+seed)+.25*sin(.65*zz+seed)+.18*sin(zz*.096+f*.16))
            # Older liquid separates from the small rivulets that stay wet.
            age=sat((zz-framepos[f])*.009)
            flow*=1-age*.92*sat(1.36*sin(zz*.12+seed)+.51*sin(zz*.055-seed))
            plump=.9+.21*sin(zz*.35+f*.35+seed)
            if hero:
                # A wetted wake draws in at its narrowest points and breaks
                # into bright stationary segments after the leading bead.
                age=sat((zz-framepos[f]-9)*.038)
                thinning=sat(.19+.91*cos(.25*zz-seed)+.47*cos(.58*zz+seed))
                flow*=1-age*thinning*.92
                shoulder=sin(zz*.36+f*.21+seed)
                plump*=1+.28*shoulder
                xx+=.32*(1-age)*shoulder
            w=rad*((.389+.246*wet) if hero else (.41+.33*wet))*flow*(.67+.33*sat(t*13))*(.42+.58*sat((1-t)*10))
            for sx,sy in prof:
                v.append(xyz(xx+w*sx,zz,.029+w*plump*sy*.414))
        return v
    b=Batch('Film_%02d'%index,[WATER])
    b.v=strip(1)
    for j in range(count):
        k=j*n
        for i in range(n):
            a=k+i; d=k+(i+1)%n
            b.face((a,a+n,d+n,d))
    b.face(tuple(range(n))); b.face(tuple(reversed(range(count*n,(count+1)*n))))
    ob=b.output(True)
    for face in ob.data.polygons:
        if face.index%n==n-1 or face.index>=n*count:face.use_smooth=False
    ob.shape_key_add(name='GLASS_baseline')
    frames=list(range(1,120,3 if hero else 7))+[120]
    if hero:
        fast=[f for f in range(2,120) if abs(framepos[f+1]-framepos[f-1])>2.21 or
              abs(framepos[f]-.5*(framepos[f-1]+framepos[f+1]))>.086]
        frames=sorted(set(frames+fast))
    for i,f in enumerate(frames[1:]):
        sk=ob.shape_key_add(name='GLASS_Wave_%03d'%f,from_mix=False)
        sk.data.foreach_set('co',[c for v in strip(f) for c in v])
        key(sk,frames[i],value=0.)
        key(sk,f,value=1.)
        if f<120:key(sk,frames[i+2],value=0.)
    ob.data.shape_keys.name=b.name+'_flow'
    linear(ob.data.shape_keys)

# Short, mass-gathering creeps in the surface boundary layer. Their starts
# and holds overlap only part of the long runs. The dial stays clear.
CREEPS=[
 (202,248,2.84,[(1,247),(29,244),(39,235),(64,234),(77,212),(93,208),(120,202)]),
 (292,303,2.25,[(1,301),(23,296),(38,281),(51,280),(96,278),(120,269)]),
 (382,196,2.83,[(1,194),(18,179),(36,176),(68,171),(84,170),(92,159),(120,151)]),
 (316,88,2.41,[(1,86),(34,86),(46,77),(52,70),(74,69),(120,63)]),
 (472,283,2.13,[(1,282),(67,278),(86,275),(93,261),(112,250),(120,246)]),
 (114,175,2.57,[(1,174),(26,162),(32,147),(50,146),(84,144),(110,132),(120,131)])]

def spent_track(index,top,bottom,track,rad):
    # Salt at the sides of the older track catches the light in glancing,
    # intermittent arcs. Water still beads along the drier side of a ridge.
    r=Random(8121+index);u=r.uniform
    b=Batch('Stranded_salt_%02d'%index,TRACES)
    for side in [-1,1]:
        for j in range(6):
            h=u(bottom,top)
            d=u(.75,1.16)*rad*side
            length=min(top-h,u(3.2,24.1))
            if length<1.2: continue
            points=[];w=[]
            for k in range(16):
                t=k/15;z=h+length*t
                x=track(z)+d+.35*cos(z*.329)+.17*sin(z*.67)
                points.append((x,z))
                w.append(.025+u(.38,1.24)*sin(pi*t)**.59)
            line(b,points,u(.18,.82),u(.016,.069),r.choice([1,2,1,0,5]),w)
    b.output()

def flow():
    r=Random(SEED_WET); u=r.uniform
    streams=HERO_RUNS[:]
    for x,z,d in FAR_RUNS:
        f=r.randint(10,57)
        streams.append((x,z,u(3.54,5.16),[(1,z-u(2,15)),(f,z-d*.12),(f+13,z-d*.41),
                       (f+22,z-d*.43),(f+35,z-d*.72),(120,z-d)]))
    outer_end=len(streams)
    streams+=CREEPS
    for i,(x,z,rad,seq) in enumerate(streams):
        hero=i<len(HERO_RUNS) or i>=outer_end
        k=u(0,6); ph=u(.053,.125); sl=u(-.019,.024)
        def track(h):
            if not hero:return old_path(i-len(HERO_RUNS),z-h)
            return x+sl*(z-h)+1.59*sin(ph*h*.304+k)+.81*sin(h*ph+2.77*k)+.28*cos(h*.309-k)+.125*cos(h*.589+k)
        ob=drop('Runoff_%02d'%i,r,hero)
        heights={f:height(seq,f) for f in range(0,122)}
        # Stalled drops contact and are swallowed by the falling head.
        merges=[]
        if hero:
            for j in range(2 if i<4 else 1):
                target=(seq[-1][1]+(z-seq[-1][1])*u(.53,.77)) if j==0 else lerp(seq[-1][1],z,u(.14,.37))
                f=min(range(1,121),key=lambda fr:abs(heights[fr]-target))
                if i==0 and j==0:f=60
                target=heights[f]
                px=track(target)+u(-.68,.68)*rad
                bud=drop('Merger_%02d_%d'%(i,j),r,True,False)
                rr=u(.52,.81)*rad
                bud.location=xyz(px,target,.048)
                for frame,grow in [(1,.24),(max(2,f-11),.83),(f-1,1.),(f+1,.035),(f+2,.0005)]:
                    key(bud,frame,scale=(rr*grow,rr*.68*grow,rr*1.28*grow))
                merges.append(f)
        contact={}; neck={}
        for f in range(1,121):
            h=heights[f]
            speed=.5*(heights[f-1]-heights[f+1])
            fast=sat(speed/5.8)
            size=(.68+.26*sat(f/16)+.041*cos(k+f*.21))
            for c in merges: size+=.21*sat((f-c+2)/4)*exp(-max(f-c,0)/18)
            if f<seq[1][0] and i in [3,5,6,9]:size*=.32+.68*sat(f/seq[1][0])
            rr=rad*size
            tilt=atan2(track(h+2)-track(h-2),4)
            key(ob,f,location=xyz(track(h),h,.051),rotation_euler=(0,tilt*.61,0),
                scale=(rr*(1-.17*fast),rr*(.638+.07*cos(.27*f+k)-.071*fast),rr*(1.19+.99*fast+.12*sin(.39*f+k))))
            if hero:
                sk=ob.data.shape_keys.key_blocks
                key(sk['GLASS_Relax'],f,value=.89*sat(1-1.73*fast))
                key(sk['GLASS_Neck'],f,value=.83*sat(1.36*fast-.44))
                # End on the shoulder of the drop rather than running a
                # second refracting ridge through its optical centre.
                offset=.8*ob.scale.z
                contact[f]=min(z-.41,h+offset)
                neck[f]=track(h)+sin(tilt*.61)*offset-track(contact[f])
            else:
                contact[f]=h
        if hero:linear(ob.data.shape_keys)
        linear(ob)
        thread(i,r,hero,z,seq[-1][1],rad,track,contact,neck)
        if hero:beading(i,z,seq[-1][1],rad,track,heights)
        if i in (0,1,2,3,7,9):
            spent_track(i,z,seq[-1][1],track,rad)

# ----------------------------- Point libraries for small, distinct deposits

class Scatter:
    """Copies in pane coordinates. Profiles are local to the outward normal.
    The instances stay linked. These nodes store both the dimensions of each
    copy and (for dew) the delay and lifetime of its growth."""
    def __init__(self,name):
        self.name='GLASS_'+name
        self.library=bpy.data.collections.new(self.name+'_profiles')
        self.pts=[]; self.scales=[]; self.angles=[]; self.types=[]; self.growth=[]

    def add_profile(self,ob):
        # Peaked microscopic deposits sit on the larger, shadow-casting
        # ice film. Avoid stacking tiny duplicate shadows in that same film.
        ob.visible_shadow=False
        ob.visible_diffuse=False
        self.library.objects.link(ob)
        col.objects.unlink(ob)

    def point(self,x,z,h,scale,theta,kind,onset=0,duration=1,gain=0):
        self.pts.append(xyz(x,z,h))
        self.angles.extend((0.,-theta,0.))
        self.scales.extend(scale)
        self.types.append(kind)
        self.growth.extend((onset,duration,gain))

    def emit(self,animate=False):
        if not self.pts:return
        mesh=bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.pts,[],[])
        ob=bpy.data.objects.new(self.name,mesh)
        col.objects.link(ob)
        tree=bpy.data.node_groups.new(self.name+'_scatter','GeometryNodeTree')
        for io in ['INPUT','OUTPUT']:
            tree.interface.new_socket(name='Geometry',in_out=io,socket_type='NodeSocketGeometry')
        N,L=tree.nodes.new,tree.links.new
        def field(label,data,typ='FLOAT_VECTOR'):
            name='GLASS_'+label
            a=mesh.attributes.new(name,typ,'POINT')
            a.data.foreach_set('value' if typ=='INT' else 'vector',data)
            node=N('GeometryNodeInputNamedAttribute')
            node.data_type=typ
            node.inputs['Name'].default_value=name
            return node.outputs['Attribute']
        info=N('GeometryNodeCollectionInfo')
        info.inputs['Collection'].default_value=self.library
        info.inputs['Separate Children'].default_value=True
        info.inputs['Reset Children'].default_value=True
        inst=N('GeometryNodeInstanceOnPoints')
        inst.inputs['Pick Instance'].default_value=True
        L(N('NodeGroupInput').outputs[0],inst.inputs['Points'])
        L(info.outputs[0],inst.inputs['Instance'])
        L(field('Profile',self.types,'INT'),inst.inputs['Instance Index'])
        L(field('Attitude',self.angles),inst.inputs['Rotation'])
        scl=field('Extent',self.scales)
        if animate:
            sep=N('ShaderNodeSeparateXYZ')
            L(field('Nucleation',self.growth),sep.inputs[0])
            start,interval,gain=sep.outputs[:3]
            frame=N('GeometryNodeInputSceneTime').outputs['Frame']
            age=mathnode(N,L,'SUBTRACT',frame,start)
            left=mathnode(N,L,'SUBTRACT',1.,mathnode(N,L,'DIVIDE',age,interval,True))
            fac=mathnode(N,L,'SUBTRACT',1.,mathnode(N,L,'MULTIPLY',left,gain))
            mult=N('ShaderNodeVectorMath');mult.operation='SCALE'
            L(scl,mult.inputs[0]);L(fac,mult.inputs['Scale'])
            scl=mult.outputs[0]
        L(scl,inst.inputs['Scale'])
        L(inst.outputs[0],N('NodeGroupOutput').inputs[0])
        ob.modifiers.new(self.name,'NODES').node_group=tree
        print(self.name,len(self.pts),'instances')
        return ob

class Dew(Scatter):
    """Sessile caps. Contact angles and pinning directions vary even across
    a small patch. The outermost drops freeze before the core has grown."""
    def __init__(self):
        super().__init__('Pearling')
        self.r=Random(SEED_WET+666)
        self.busy={}
        self.mats=[WATER,water('Rime_bubbles',.028,.6),water('Supercooled',.019,.39)]
        for i in range(12):
            b=Batch('Lentil_%02d'%i,self.mats)
            k=i%4
            cap(b,0,0,0,1,1,1,[-.062,.092,-.19,.144][k],[.04,.13,.231,.36][k],
                14 if k<2 else 18,5 if k<2 else 7,mat=i//4,local=True)
            self.add_profile(smooth_caps(b))

    def put(self,x,z,h,rad,elong,depth,lean,taper,n=None,nrings=None,mat=0,grow=False):
        r=self.r; u=r.uniform
        idx=mat*4+min(3,int(taper*10))
        onset=u(-29,98)
        self.point(x,z,h,(rad,rad*depth,rad*elong),lean*.63+u(-.08,.08),idx,
                   onset,u(28,89),u(.46,.92) if grow else 0)
        key=(int(x//7),int(z//7))
        self.busy.setdefault(key,[]).append((x,z,rad*max(1,elong*.84)))

    def seed(self,x,z,rad,slender=1.,mat=0):
        near_track=min((abs(x-t[0]) for t in HERO_RUNS if t[1]>z-3),default=10.) < 3.6
        if not inside(x,z,rad+1) or blocked(x,z) or near_track:
            return
        for i in range(int(x//7)-1,int(x//7)+2):
            for j in range(int(z//7)-1,int(z//7)+2):
                for q,t,d in self.busy.get((i,j),()):
                    if hypot(q-x,t-z)<d+rad*slender:return
        u=self.r.uniform
        self.put(x,z,.036 if not mat else .45,rad,u(.91,1.2)*slender,u(.4,.84),
                 u(-.27,.26),u(.01,.18) if slender<1.25 else u(.12,.39),
                 mat=mat,grow=not mat and self.r.random()<.72)

# ----------------------------- Advancing and stranded edges of meltwater

def seal_rill(b,pts,radii,h,depth,mat=0):
    """Water on the pane has a shallow D-section and a planar, sharp back.
    The outer crown protrudes just above the ice platelets along the rim."""
    section=[(-1,0),(-.89,.48),(-.57,.83),(.05,1),(.59,.81),(.94,.39),(1,0)]
    n=len(section); first=len(b.v)
    for j,(x,z) in enumerate(pts):
        x0,z0=pts[max(0,j-1)]
        x1,z1=pts[min(j+1,len(pts)-1)]
        dx,dz=x1-x0,z1-z0
        mag=radii[j]/max(.0001,hypot(dx,dz))
        k=len(b.v)
        for a,f in section:
            b.v.append(xyz(x-dz*mag*a,z+dx*mag*a,h+depth*radii[j]*f))
        if j:
            for i in range(n):
                a=k+i;d=k+(i+1)%n
                b.face((a-n,a,d,d-n),mat)
    b.face(tuple(range(first,first+n)),mat)
    b.face(tuple(reversed(range(k,k+n))),mat)

def wet_finish(b):
    ob=b.output(True)
    # Split the flat contact surface at the edge of each rounded meniscus.
    for p in ob.data.polygons:
        v=p.vertices
        if len(v)>4 or (len(v)==4 and abs(v[2]-v[1])==6):
            p.use_smooth=False
    return ob

def shores():
    r=Random(7496);u=r.uniform
    rim=Batch('Pool_menisci',[WATER,water('Sleet_ice',.029,.215)])
    film=Batch('Dissolved_minerals',TRACES)
    for i,(x,z,rx,rz) in enumerate(EYES):
        start=u(-.93,.1)
        def p(a,d=0):
            shape=scallop(a,i)
            return x+(rx*shape+d)*cos(a),z+(rz*shape+d)*sin(a)
        # The upper lip has drained. Its ends thin to flat films. Water on
        # the lower lip has pulled into a much deeper crescent.
        for first,last in [(start,start+2.58),(start+2.81,start+6.33)]:
            n=48 if last-first<3 else 72
            pts=[];sizes=[]
            for j in range(n+1):
                t=j/n
                a=lerp(first,last,t)
                pts.append(p(a,-.47))
                sizes.append(.034+sin(pi*t)**.45*(.38+.71*sat(-sin(a)))*(.93+.21*sin(9*a+i)+.18*sin(19*a)))
            seal_rill(rim,pts,sizes,.258,u(.41,.72),i%2)
        for j in range(9):
            a=u(0,6.28)
            d=u(-1.54,1.23)
            step=u(.013,.052)
            pts=[p(a+step*k,d+u(-.11,.11)) for k in range(11)]
            prof=[.012+u(.47,1.07)*sin(k*pi/10)**.61 for k in range(11)]
            line(film,pts,u(.18,.68),u(.22,.39),r.choice([4,5,0,0,3]),prof)
        for j in range(21):
            a=u(3.76,5.47) if j<5 else u(0,6.28)
            q=p(a,u(-2.27,.89))
            rad=u(.72,1.83) if j<5 else u(.18,.74)
            dew.put(*q,.17,rad,u(.83,1.59),u(.44,.79),u(-.17,.16),u(.06,.31),mat=r.choice([0,0,0,2]),grow=True)
        if i in (0,2,3,5):
            for k in range(28):
                q=p(u(3.81,5.19),u(-2.31,1.14))
                rhomb(film,q,u(-.32,.91),u(.31,1.34),u(.19,.73),.4,u(-.21,.21),u(-.15,.22),r.choice([0,4,4,5]))
    wet_finish(rim); film.output()
    # Wind pushed the water into separated lenses, held against the bottom
    # seal by the outer frost. Some overlie a cloudy row of trapped bubbles.
    b=Batch('Collected_thaw',[WATER,water('Dirty_scum',.042,.55)])
    sugar=Batch('Berm_scum',TRACES+ICE)
    for i,(x0,L,w) in enumerate([(5,57,2.1),(56,42,2.4),(89,85,3.6),(183,53,2.5),
               (243,23,1.65),(259,78,3.1),(332,69,2.8),(400,31,1.6),(446,89,3.6),
               (547,109,4.9),(670,174,6.3),(857,100,4.2),(961,206,5.4),(1198,230,6.7),(1437,142,5.1)]):
        n=int(L/(1.08 if x0<560 else 4.6))
        pts=[];widths=[]
        for j in range(n+1):
            t=j/n
            x=x0+L*t
            pulse=.97+.19*sin(.27*x)+.13*sin(.94*x)+.31*sin(.098*x+i)+u(-.06,.09)
            wd=.11+w*pulse*sin(pi*t)**.48
            z=wd+.59+.25*sin(x*.116)+.18*cos(x*.427)
            pts.append((x,z));widths.append(wd)
            if j%3==0 and j>1:
                dew.put(x,z+wd+u(-.38,1.69),.69,u(.21,1.22),u(.84,1.23),u(.46,.81),u(-.13,.17),u(.05,.16),
                        mat=r.choice([0,0,2]),grow=True)
            if j%7==1:
                for k in range(5):
                    rhomb(sugar,(x+u(-1.4,1.4),z+wd+u(-.38,1.46)),u(0,3),u(.18,1.38),u(.24,.83),
                          u(.43,1.12),u(-.42,.4),u(-.36,.38),r.choice([0,4,5,6,7,8,11]))
        seal_rill(b,pts,widths,.49,u(.4,.67),int(i%4 in (0,2,3)))
        # Slivers of air caught at the upper cusp.
        line(sugar,[(x,z+.79*wd) for (x,z),wd in zip(pts,widths)],.47,.91,9,
             [u(.31,1.11)*abs(sin(pi*j/n))**.49 for j in range(n+1)])
    wet_finish(b)
    sugar.output()

def lip_ice():
    """Frazil and brine left behind as the water lenses shrink. Some thin,
    stepped ice plates bridge a margin with a dark gap under the free edge."""
    r=Random(8967);u=r.uniform
    ice=solid('Trapped_brine',(.56,.674,.704),.14,.63,.26,.46,.22)
    chalk=solid('Bloom',(.794,.819,.84),.34,.87,.31,.714)
    flash=solid('Cleft_silver',(.73,.753,.776),.134,.91,.08,.07,.58)
    b=Batch('Intricate_lips',[ice,chalk,flash,*TRACES])
    for i,(x,z,rx,rz) in enumerate(EYES):
        for site in range(12):
            a0=u(-pi,pi)
            axis=r.choice([.37,1.35,2.47])+.13*i
            for k in range(r.randint(7,20)):
                a=a0+r.gauss(0,.123)
                d=r.gauss(-.71,1.32)
                p=x+(rx*scallop(a,i)+d)*cos(a),z+(rz*scallop(a,i)+d)*sin(a)
                phi=axis+u(-.21,.19)
                size=u(.25,1.9)
                slope=-.46+.0012*p[0]+u(-.155,.17)
                pitch=-.35+.0008*p[1]+u(-.147,.16)
                rhomb(b,p,phi,size,size*u(.32,.98),u(.59,.97),slope,pitch,r.choice([0,0,1,2,3]))
                if k%5==0:
                    blade(b,p,phi+pi/3,size*1.52,u(.24,.66),u(.38,.72),0,1)
                if k%4==0:
                    dew.put(*p,.54,u(.17,.58),u(.81,1.41),u(.41,.64),u(-.11,.16),u(.07,.18),
                            mat=r.choice([0,1,2]),grow=True)
        for k in range(19):
            a=u(-pi,pi);d=u(.21,.91)
            p=x+rx*d*cos(a),z+rz*d*sin(a)
            dew.put(*p,.11,u(.21,.84),u(.92,1.66),u(.41,.76),u(-.17,.12),u(.03,.24),
                    mat=r.choice([0,0,2]),grow=True)
    # Lines of compressed gas in the older, refrozen channels. A few
    # oblique fissures scatter light and end at a suspended bubble.
    for i,(x,z) in enumerate(REFROZEN_TRAILS):
        for j in range(24):
            t=u(1,min(59,z-4))
            a=1.36*sin(.132*t+i)+.44*sin(t*.28+i*.47)+.018*t
            p=x+a+u(-.92,.91),z-t
            dew.put(*p,.44,u(.18,.76),u(1.,2.3),u(.39,.8),u(-.18,.11),.16,mat=2)
            if j%3==0:
                blade(b,p,u(.62,1.49),u(.99,3.31),u(.17,.43),u(.56,.89),0,2)
    b.output()


def rub_marks():
    """Dry edges of two glove sweeps. Each carries isolated cloudy marks,
    alternating clear ridges and beads. No carrier surface crosses the view."""
    r=Random(51201);u=r.uniform
    chalk=solid('Glove_salt',(.61,.609,.54),.36,.139,grain=.72)
    oil=solid('Skin_oil',(.487,.538,.566),.189,.136,grain=.51,metal=.43)
    b=Batch('Glove_print',[chalk,oil,*TRACES])
    for n,(cx,cz,radius,theta,span) in enumerate([(255,166,126,2.97,.67),
                            (340,155,131,-1.58,.88),(371,163,138,.21,.81),
                            (263,118,153,1.25,.68)]):
        for j in range(18):
            ang=theta+u(-.47,.47)*span
            rad=radius+u(-9.1,8.7)
            if n==1:rad-=48+5.2*sin(j*.86)
            if n==3:rad+=8+4.7*cos(j*1.31)
            sweep=u(.13,.74)*span
            width=u(.11,.77) if j>4 else u(1.04,2.67)
            arc(b,r,cx,cz,rad,rad*.944,ang,sweep,width,.06+j*.0009,
                r.choice([0,1,1,3,4]),.21,.0,24)
    for cx,cz,phi in [(192,203,.9),(257,273,-.7),(372,227,.2),(432,120,-.28),
                      (338,92,.9),(310,66,1.8),(472,165,-.5),(206,120,-.6)]:
        for j in range(r.randint(26,55)):
            a=r.gauss(0,10.3)
            d=r.gauss(0,3.6)
            x=cx+a*cos(phi)-d*sin(phi); z=cz+a*sin(phi)+d*cos(phi)
            if hypot(x-SX,z-SZ)<88 or not inside(x,z,1.2):continue
            rad=.19+u(0,.954)**4
            if j<2:rad=u(1.32,2.07)
            # The pilot centres remain visible, with only a few pinpoints
            # in the wiped areas between them.
            if 394<x<484 and 119<z<233:rad*=.62
            dew.put(x,z,.046,rad,u(.88,1.32),u(.34,.78),u(-.21,.21),u(.01,.16),grow=True)
    # Condensate dried at the fringes of each arc in short connected ridges.
    for i,(x,z) in enumerate([(105,130),(320,266),(365,81),(467,242),(173,141),
                              (154,271),(410,115),(521,175),(314,71)]):
        R0=u(1.2,5.9)
        for j in range(4):
            arc(b,r,x,z,R0+u(-.26,.26),R0*1.26,u(-pi,pi),u(1.3,3.71),
                u(.19,.46),u(.044,.072),r.choice([0,0,2,4,7]),.43,n=18)
    b.output()


def dew_fields():
    """Dew gathers on either side of a run, at the rag's outer sweep, and on
    the still-cold edge. Leave large, completely clean areas between fields."""
    r=Random(SEED_WET+455); u=r.uniform
    for i,(x,z,spread) in enumerate([
          (107,217,13),(116,259,9),(74,184,10),(93,124,14),(124,115,7),
          (166,198,8),(188,262,14),(199,139,10),(166,68,13),(195,72,7),
          (251,69,10),(301,49,11),(327,80,6),(362,91,11),(382,135,10),
          (386,247,11),(414,270,8),(465,242,6),(493,206,12),(482,97,11),
          (519,122,11),(513,277,14),(532,258,8),(540,63,12),(204,276,9)]):
        phi=u(-.38,.38)
        for j in range(r.randint(19,51)):
            q=r.gauss(0,spread)
            dx=r.gauss(0,spread*.56)+q*phi
            rad=(u(1.04,2.48) if j<3 else .167+u(0,.87)**3*1.15)
            dew.seed(x+dx,z+q,rad,u(1.12,1.77) if j<3 else 1.)
    for i,(x,z,l,a,rad) in enumerate(THAW):
        for j in range(25):
            t=u(.11,1.)
            p=shift((x,z),a,t*l)
            p=shift(p,a+pi/2,1.5*sin(t*l*.172)+r.choice([-1,1])*rad*u(.41,1.09))
            dew.seed(*p,.19+u(0,1)**3*1.24,1.,mat=r.choice([0,0,2]))
    for i,(cx,cz,rad,theta,span) in enumerate(WIPES):
        for patch in range(6):
            a=theta+u(-.58,.58)*span
            for j in range(23):
                q=a+r.gauss(0,.079)
                d=rad+r.expovariate(.35)+4*sin(q*4)
                dew.seed(cx+d*cos(q),cz+d*.92*sin(q),.18+u(0,.82)**4)
    # A few large stranded beads under the heavier refrozen streams.
    for x,z in REFROZEN_TRAILS:
        for k in range(12):
            dew.seed(x+r.gauss(0,1.9),z-u(2,min(102,z-3)),u(.37,1.75),u(.95,1.61),2)


def beads():
    r=Random(SEED_WET+93); u=r.uniform

    for i in range(PINNED):
        if i<36:
            x,z=(u(12,82),u(11,314)) if i%2 else (u(60,535),u(9,53))
        else:
            p,a=border(r,i); x,z=shift(p,a,u(6,89))
        rad=u(.981,2.68)
        dew.put(x,z,.298,rad,u(.94,1.69),u(.47,.9),u(-.27,.27),u(.02,.31),16,6,
            mat=2 if (i<36 and z>32 and x>90) or thaw_distance(x,z)<1 else 1)
    for i in range(MICRO):
        if i%5==0:
            x,z=r.choice([(RX,240),(RX2,197),(124,236),(408,185),(335,49),(201,77),(417,291),(62,164)])
            x+=u(-28,28); z+=u(-41,41)
        else:
            x,z=u(22,565),u(23,328)
        z=min(z,328.)
        if hypot(x-SX,z-SZ)<base.METER_CLEAR*1000:
            x+=-101 if x<SX else 108
        rad=u(.24,1.24)
        dew.put(x,z,.021,rad,u(.95,1.49),u(.37,.86),u(-.19,.19),u(.012,.23),9,3,mat=2 if (x<76 or z<28) else 0)


# ----------------------------- Old deposits and glass wear

def arc(b,r,cx,cz,rx,rz,angle,span,wt,h,m,wiggle=.03,tilt=0,n=20):
    pts=[]; sizes=[]; phi=r.uniform(0,6.28)
    for j in range(n+1):
        t=j/n
        a=angle+(t-.5)*span
        perturb=wiggle*(.48*sin(a*4+phi)+.21*sin(a*9.1)+r.uniform(-.28,.28))
        x=(rx+perturb)*cos(a); z=(rz+perturb)*sin(a)
        pts.append((cx+x*cos(tilt)-z*sin(tilt),cz+z*cos(tilt)+x*sin(tilt)))
        sizes.append(max(.003,sin(t*pi)**.63*(.69+.36*sin(phi+17*t)+r.uniform(-.19,.25))))
    if all(inside(*p,.17) for p in pts):line(b,pts,wt,h,m,sizes)

def wipe(b,r):
    u=r.uniform
    for i,(cx,cz,rad,angle,span) in enumerate(WIPES):
        for k in range(5):
            R0=rad+u(-8,10)
            a=angle+u(-.45,.45)*span; L=u(.19,.51)*span
            for j in range(4):
                radius=R0+j*u(.27,.91)
                arc(b,r,cx,cz,radius,radius*.92,a+u(-.019,.019),L*u(.61,1.3),u(.19,.78),u(.02,.06),1,.16)
        if i<OILY_ARCS:
            for dr in [0,1.24,1.63]:
                arc(b,r,cx,cz,rad+dr,rad*.92+dr,angle,span*.62,u(.29,1.22),u(.024,.074),2,.38,n=47)

def mineral(b,r):
    u=r.uniform
    for j in range(RINGS):
        while True:
            x=u(37,552); z=u(30,331)
            if not blocked(x,z): break
        rx=u(.98,3.23) if j<DUST_RINGS else u(3.2,9.7)
        rz=rx*u(1.,1.61); start=u(-pi,pi); tilt=u(-.43,.43)
        delta=u(.16,.38)
        arc(b,r,x,z,rx,rz,start,u(4.17,6.24),u(.13,.33),.039,0,delta,tilt,41)
        arc(b,r,x,z,rx*.94,rz*.91,-1.79,u(1.3,3.31),u(.12,.39),.043,r.choice([0,5]),delta,tilt,18)
        for k in range(r.randint(2,8)):
            a=start+u(-pi,pi)
            arc(b,r,x,z,rx,rz,a,u(.114,.46),u(.19,.54),.055,0,delta,tilt,5)

def abrasions(b,r):
    u=r.uniform
    for i in range(SCRATCHES):
        if i<6:
            x,z=67+i*.66,215+i*.43
            slope=radians(39+u(-1,1)); length=u(74,106)
        elif i<12:
            x,z=323+i*.59,45+i*.27
            slope=.39+u(-.052,.021); length=u(24,72)
        else:
            x=u(10,551); z=u(12,321); slope=u(-1.1,1.6); length=u(8,37)
            if blocked(x,z):z-=98
        pts=[shift((x,z),slope+.002*sin(k*.37),length*k/9) for k in range(10)]
        clear=base.METER_CLEAR*1000+1
        if any(hypot(px-SX,pz-SZ)<clear for px,pz in pts):
            low=min(pz for px,pz in pts)
            high=max(pz for px,pz in pts)
            dz=SZ+clear-low if z>SZ else SZ-clear-high
            pts=[(px,pz+dz) for px,pz in pts]
        prof=[.03]+[u(.22,1.06) for k in range(8)]+[.02]
        line(b,pts,u(.115,.294),.042,3,prof)
        if i<9:line(b,[(x+.21,z-.28) for x,z in pts],.126,.046,1,prof)

def fibres(b,r):
    for i in range(FIBRES):
        u=r.uniform
        x,z,a=(.6,u(21,318),0) if i%2 else (u(61,547),.8,pi/2)
        bend=u(-.2,.23)
        points=[(x,z)]
        for j in range(18):
            q=shift(points[-1],a+j*bend+.23*sin(j*.69),u(.48,1.56))
            if not inside(*q,.2): break
            points.append(q)
        line(b,points,u(.24,.63),1.07,r.choice([6,6,4]),[1-i/len(points) for i in range(len(points))],.098,5)

def finger_traces(b,r):
    """Very partial ridges left by a thumb near a wipe margin. The few
    arches still visible are broken where the rag went through them."""
    u=r.uniform
    for i,(x,z,theta) in enumerate(FINGER_TRACES):
        scale=u(.82,1.12)
        for k in range(21):
            rad=(.94+k*.411)*scale
            start=u(-.5,.41)+.5*sin(.26*k)
            spread=u(.72,1.57)
            step=26
            pts=[]; widths=[]
            for j in range(step+1):
                t=j/step
                a=((t-.5)*2)*spread+start
                dx=.74*rad*sin(a)
                dz=rad*(cos(a)-.121*sin(2*a+.031*k))+.097*dx+.07*sin(.83*dx+.41*k)
                # Slight sideways smear and discontinuities from cloth nap.
                dx+=.128*dz+.25*sin(.6*dz)
                pts.append((x+dx*cos(theta)-dz*sin(theta),z+dx*sin(theta)+dz*cos(theta)))
                width=.12+sin(t*pi)**.62
                width*=sat(.79+.53*sin(.24*k+.81*j)+u(-.36,.19))
                if (k+j)%13==0:width*=.11
                widths.append(max(.014,width))
            line(b,pts,u(.13,.29),.031+k*.0003,2 if k%5 else 1,widths)
        # Repeated rim outside one pad. The centre was rubbed clear.
        for j in range(4):
            radius=scale*(9.6+j*.35)
            arc(b,r,x,z,radius*.77,radius,1.43,u(.3,.9),u(.16,.51),u(.048,.057),
                r.choice([1,2]),.21,theta,n=19)

def wear():
    r=Random(SEED_USE)
    b=Batch('Witness_marks',TRACES)
    wipe(b,r)
    mineral(b,r)
    abrasions(b,r)
    fibres(b,r)
    finger_traces(b,Random(SEED_USE+411))
    for i in range(DIRT):
        x,z=r.uniform(11,563),r.uniform(5,320)
        if blocked(x,z) or i%2==0:z=r.uniform(2,31)
        blade(b,(x,z),r.uniform(0,pi),r.uniform(.16,1.32),r.uniform(.15,.58),
              r.uniform(.01,.37),4,r.choice([4,5,0,6]))
    b.output()


# ----------------------------- Pools and retreating edges

def thaw_distance(x,z):
    if x>601 or z>332:return 30
    d=40
    for px,pz,l,ang,rad in THAW:
        if abs(x-px)>l+rad or abs(z-pz)>l+rad:continue
        a=(x-px)*cos(ang)+(z-pz)*sin(ang)
        b=(z-pz)*cos(ang)-(x-px)*sin(ang)
        d=min(d,hypot(max(0,a-l),b-1.5*sin(a*.172))-rad*(.7+.53*sat(a/l)))
    return d

def menisci():
    r=Random(SEED_WET+914); u=r.uniform
    b=Batch('Tidemarks',TRACES); d=Batch('Edge_water',[WATER])
    for i,(x,z,l,a,rad) in enumerate(THAW):
        q=shift((x,z),a,l); q=shift(q,a+pi/2,1.5*sin(l*.172))
        if i in [1,2,5,9]:
            arc(b,r,*q,rad,rad,a,3.9,u(.37,.98),.141,5,.76,n=33)
            for k in range(4):
                arc(b,r,*q,rad-u(.18,1.22),rad,a+u(-1.51,1.51),u(.4,1.1),u(.146,.47),.14+u(.01,.08),4,.44,n=9)
            for j in range(16):
                pt=shift(q,a+u(-1.3,1.3),rad*u(.45,1.1))
                blade(b,pt,u(0,6),u(.24,1.48),u(.24,.53),u(.048,.19),4,5)
        pts=[]
        for j in range(41):
            theta=a-1.81+3.64*j/40
            pts.append(shift(q,theta,rad*(1+.07*sin(7*theta+i)+u(-.025,.022))))
        line(d,pts,u(.56,1.47),.13,0,[.06+sin(j/40*pi)**.9 for j in range(41)],.27)
        for side in [-1,1]:
            pts=[]
            for j in range(17):
                s=l*(.17+.83*j/16)
                p=shift((x,z),a,s)
                pts.append(shift(p,a+pi/2,side*rad*(.7+.53*s/l)+1.5*sin(s*.172)))
            line(b,pts,u(.2,.46),.063,0,[.12+u(.21,.99)*sin(j/16*pi) for j in range(17)])
    for i in range(MENISCI):
        x,z,a=(.86,u(36,282),1.57) if i%3==0 else (u(34,495),.81,0)
        pts=[shift((x,z),a,s*u(1.6,1.67)) for s in range(23)]
        line(d,pts,u(1.1,1.71),.28,0,[u(.31,1.08)*(.1+sin(pi*j/22)) for j in range(23)],u(.45,.82))
    b.output(); d.output(True)

def refrozen():
    r=Random(SEED_ICE+201); u=r.uniform
    b=Batch('Stranded_ice',ICE)
    paths=REFROZEN_TRAILS+[(W-64,901),(W-122,1241),(1025,H-4)]
    for i,(x,z) in enumerate(paths):
        l=u(47,min(179,z-2)); width=u(.79,1.86) if i<8 else u(3.24,6.78)
        def trail(t):return x+1.36*sin(.132*t+i)+.44*sin(t*.28+i*.47)+.018*t,z-t
        pts=[trail(l*j/61) for j in range(62)]
        prof=[.12+u(.16,1.14)*sin(j*pi/61)**.43 for j in range(62)]
        line(b,pts,width,.19,2,prof,.31,1)
        for j in range(24):
            p=trail(u(0,l)); ang=r.choice([-.45,1.23,1.82,2.22])+.16*i
            blade(b,p,ang,u(.43,6.4),u(.22,.83),u(.14,.36),r.randrange(5),r.randrange(5))
    b.output()


# ----------------------------- Procedural atlas. No external source files

def powder_map(dendrites,distant):
    """Under each little prism grows a branching film of much finer crystals.
    Draw it at 8 pixels/mm in two strips of an L-shaped atlas. The second strip
    is laid on its side, keeping the empty part of the window out of memory.
    Nothing here requires a file or Python at render time.
    """
    import numpy as np
    samples=ATLAS_SCALE
    ww,hh=ATLAS_W*samples,ATLAS_H*samples
    strokes=[]
    r=Random(SEED_ICE+979); u=r.uniform; rand=r.random
    def stroke(p,a,length,op):
        q=shift(p,a,length)
        strokes.append((*p,*q,op))
        return q
    def fin(p,a,length,side,op,step):
        # short rime needles on the upwind side of each barb
        if length<.31:return
        stroke(p,a,length,op)
        count=min(39,int(length/step))
        rake=u(.58,1.12)*side; factor=u(.19,.51)
        for j in range(count):
            s=(j+rand()*.77)/count
            ll=length*(.21+sin(s*2.8))*factor*(1-s)**.38*u(.5,1.2)
            aa=a+(rake if rand()<.77 else -rake)+u(-.1,.1)
            pq=shift(p,a,s*length)
            stroke(pq,aa,ll,op*u(.46,.93))
            if ll>1.35:
                for k in range(min(9,int(ll/.29))):
                    t=rand()
                    stroke(shift(pq,aa,ll*t),a+u(-.14,.14),ll*u(.08,.35)*(1-t)**.4,op*u(.26,.73))
    for points,angles,sweep,fan,length,asym,broken in dendrites:
        scl=u(.39,.83)
        for side in (-1,1):
            bias=u(.84,1.46)
            for i,(p,a) in enumerate(zip(points,angles)):
                t=i/len(angles)
                if broken and side==-1 and .27<t<.55:continue
                ll=length*fan*bias*(1+asym*side)*(.54+.54*sin(t*3.1+.29))*(1-t)**.59
                aa=a+side*(sweep+.15*sin(t*6))
                if rand()<.29 or (p[0]>128 and p[1]>74):continue
                for j in range(r.randint(2,5)):
                    s=(j+rand()*.76)*.26
                    pivot=(lerp(p[0],points[i+1][0],s),lerp(p[1],points[i+1][1],s))
                    fin(pivot,aa+u(-.11,.11),ll*u(.26,1.12),side,scl*u(.67,1.17),u(.27,.73))
    # Independently nucleated feathery fans and splayed flakes between branches.
    for i in range(NUCLEI):
        if i<NUCLEI*.6:
            x,z=u(2,98),u(0,359)
            ang=u(-1.66,1.66)
        else:
            x,z=u(41,576),u(0,51)
            ang=u(-.11,3.33)
        if x>174 and 212<x<367:z*=.61
        radius=r.uniform(2,19)
        a0=u(-.23,.32)+ang; delta=pi/3
        for k in range(6):
            if rand()<.26:continue
            a=a0+k*delta+u(-.07,.07)
            fin((x,z),a,radius*u(.3,1.21),r.choice([-1,1]),u(.38,.91),u(.17,.5))
    # Fill the unused upper-right quadrant of the atlas with four unique
    # margins at a little over one pixel per mm, attached to their true stems.
    # Work in atlas space to keep each sheet in its own narrow strip.
    far_begin=len(strokes)
    strip=FAR_STRIP_D*FAR_SCALE
    gap=.82
    halo=[]
    for side,groups in enumerate(distant):
        y=72+side*(strip+gap)
        def local(p):
            x0,z0=p
            u0,v0=((x0,H-z0),(z0,W-x0),(x0,z0),(z0,x0))[side]
            return FAR_STRIP_W+u0*FAR_SCALE,y+v0*FAR_SCALE
        def angle(a):return [-a,a-pi/2,a,pi/2-a][side]
        begin=len(strokes)
        for pts,angs,sweep,fan,l,asym,broken in groups:
            turn=u(-.08,.08); spec=u(.42,.95)
            for j,a in enumerate(angs):
                t=j/len(angs)
                p=local(pts[j])
                for sign in [-1,1]:
                    if broken and sign==1 and .34<t<.59:continue
                    if rand()<.16:continue
                    front=l*fan*(1+sign*asym)*(.51+.58*sin(t*3.52))*(1-t)**.44
                    a0=angle(a+sign*(sweep+turn+.12*sin(9*t)))
                    for k in range(2):
                        q=shift(p,angle(a),.41*k)
                        fin(q,a0+u(-.048,.048),front*FAR_SCALE*u(.74,1.28),sign,spec,u(.23,.5))
        for j in range(FAR_NUCLEI//4):
            s0=u(0,W if side in [0,2] else H)
            d0=14+53*(.5+.5*sin(.014*s0+side*6.1))+21*sin(.04*s0)
            place=(FAR_STRIP_W+FAR_SCALE*s0,y+FAR_SCALE*max(.2,d0+u(-35,74)))
            if side==2 and s0<564 or side==3 and s0<398: continue
            rake=u(-.9,.9)
            size=u(.6,6.7)
            for k in range(r.randint(2,7)):
                fin(place,rake+k*pi/3,size*u(.31,1.43),r.choice([-1,1]),u(.32,1.04),u(.2,.44))
        halo.append((begin,len(strokes),y,y+strip))
    field=np.zeros((hh,ww),dtype=np.float32)
    rng=np.random.default_rng(SEED_ICE+525)
    ox,oz=[round(1000*(v[0]-o)) for v,o in [(base.OPTICAL_X,X),(base.OPTICAL_Z,Z)]]
    # Sparse line splats, in batches to bound peak memory.
    chunks=[]
    for start,end,y0,y1 in [(0,far_begin,0,0)]+halo:
        for it in range(start,end,24000):
            chunks.append((it,min(it+24000,end),y0,y1))
    for it,end,y0,y1 in chunks:
        x0,z0,x1,z1,alpha=np.array(strokes[it:end],dtype='f').T
        sizes=np.maximum(1,(np.hypot(x1-x0,z1-z0)*(1.42*samples)).astype('i'))
        lens=sizes.cumsum()
        idx=np.repeat(np.arange(len(sizes)),sizes)
        t=1.-(lens[idx]-np.arange(int(lens[-1])))/sizes[idx]
        xx=x0[idx]*(1-t)+x1[idx]*t; zz=z0[idx]*(1-t)+z1[idx]*t
        if y0:
            tx,tz=xx,zz
            ok=(tx>=FAR_STRIP_W)&(tx<ATLAS_W)&(tz>=y0)&(tz<y1)
        else:
            trans=zz>=oz
            tx=np.where(trans,zz-oz,xx)
            tz=np.where(trans,xx+oz,zz)
            ok=(xx>=0)&(zz>=0)&(tz<ATLAS_H)&(tx<ATLAS_W)&((xx<ox)|(zz<oz))
        intensity=alpha[idx]*(1-.58*t*t)*rng.uniform(.75,1.24,len(t))
        np.maximum.at(field,((tz[ok]*samples).astype('i'),(tx[ok]*samples).astype('i')),intensity[ok])
    del strokes  # release the segment list before filtering and image packing
    def diffuse(arr,m):
        # Feathering is local, the crystalline ridges stay sharp.
        a=arr.copy()
        for j in range(m):
            s=1<<j
            for axis in [0,1]:a=.5*a+.25*(np.roll(a,s,axis=axis)+np.roll(a,-s,axis=axis))
        return a
    height=np.clip(field*1.17+.67*diffuse(field,1)+.79*diffuse(field,3),0,1)
    # Seed dust along the leading edge, reduce density where a melt channel runs.
    ambient=diffuse(height,5)
    pad=rng.random(height.shape,dtype='f')
    alpha=np.clip(height*1.12+np.maximum(0,pad+.7*ambient-.95)*.91+.28*ambient,0,1)
    for j in range(0,hh,128):
        v=np.arange(j,min(j+128,hh),dtype='f')[:,None]/samples
        q=np.arange(ww,dtype='f')[None,:]/samples
        x=np.where(v<oz,q,v-oz)
        z=np.where(v<oz,v,q+oz)
        fade=np.clip(np.maximum(ox-x,oz-z)*.059,0,1)
        fade*=np.clip((ATLAS_W-x)*.034,0,1)*np.clip((371-z)*.033,0,1)
        chips=np.sin(x*.53+z*.24)*1.41+np.cos(z*.8-x*.32)*1.01+1.72*pad[j:j+128]
        for px,pz,l,a,rad in THAW:
            along=(x-px)*cos(a)+(z-pz)*sin(a)
            right=(z-pz)*cos(a)-(x-px)*sin(a)
            d=np.hypot(np.maximum(0,along-l),right-1.5*np.sin(along*.172))-rad*(.7+.53*np.clip(along/l,0,1))
            fade*=np.clip((d+chips)*.33,0,1)
        for i,(cx,cz,rx,rz) in enumerate(EYES):
            ys,xs=np.nonzero((np.abs(x-cx)<rx*1.61)&(np.abs(z-cz)<rz*1.61))
            dx=(x[ys,xs]-cx)/rx; dz=(z[ys,xs]-cz)/rz
            a=np.arctan2(dz,dx)
            r0=1+.144*np.sin(a*3+i*2)+.112*np.cos(a*6-i)+.067*np.sin(13*a+2*i)+.055*np.cos(a*19-i)
            # A wetter, fading granular lip continues beneath the brine.
            fade[ys,xs]*=np.clip((np.hypot(dx,dz)-r0)*2.63+.72*pad[j:j+128][ys,xs]+.41,0,1)
        for _,_,lo,hi in halo:
            far=(v>=lo)&(v<=hi)&(q>=FAR_STRIP_W)
            fade=np.where(far,np.clip((hi-v)*.41,0,1),fade)
        alpha[j:j+128]*=fade
    img=bpy.data.images.new('GLASS_Branching_film',width=ww,height=hh,alpha=False)
    img.colorspace_settings.name='Non-Color'
    rgba=np.empty((hh,ww,4),dtype='f')
    rgba[:,:,0]=alpha
    rgba[:,:,1]=height
    rgba[:,:,2]=np.clip(.65*ambient+.13*pad+.46*field,0,1)
    rgba[:,:,3]=1.
    img.pixels.foreach_set(rgba.ravel())
    img.update(); img.pack()
    return img

def lamellae(dendrites,distant):
    """White ice bloom under the raised spines, interrupted at melt holes."""
    img=powder_map(dendrites,distant)
    m,N,L=shader('Lacunae')
    tex=N('ShaderNodeTexImage'); tex.image=img; tex.extension='CLIP'
    s=N('ShaderNodeSeparateColor'); L(tex.outputs[0],s.inputs[0])
    alpha,relief,shade=[s.outputs[i] for i in range(3)]
    bump=N('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.46; bump.inputs['Distance'].default_value=.00027
    L(relief,bump.inputs['Height'])
    p=N('ShaderNodeBsdfPrincipled'); p.inputs['IOR'].default_value=base.ICE_IOR
    brine(N,L,(.78,.831,.85,1),p)
    L(bump.outputs[0],p.inputs['Normal'])
    L(mathnode(N,L,'ADD',.098,mathnode(N,L,'MULTIPLY',shade,.62)),p.inputs['Roughness'])
    sub=N('ShaderNodeBsdfTranslucent'); sub.inputs[0].default_value=(.72,.828,.87,1)
    crystal=mix(N,L,.16,p.outputs[0],sub.outputs[0])
    outer=N('ShaderNodeAttribute'); outer.attribute_name='GLASS_bloom'
    fac=mathnode(N,L,'MULTIPLY',alpha,outer.outputs['Fac'])
    # More transparent at the delicate tips. Pierced openings through the
    # deepest fields give the mass a compressed, translucent quality.
    speckle=noise(N,L,N('ShaderNodeNewGeometry').outputs['Position'],383,3)
    var=mathnode(N,L,'SUBTRACT',mathnode(N,L,'MULTIPLY',speckle,2.78),.48,True)
    fac=mathnode(N,L,'MULTIPLY',fac,var)
    _,channel,_=moisture(N,L,N('ShaderNodeNewGeometry').outputs['Position'])
    fac=mathnode(N,L,'MULTIPLY',fac,mathnode(N,L,'SUBTRACT',1.,channel))
    surface(N,L,mix(N,L,fac,N('ShaderNodeBsdfTransparent').outputs[0],crystal))
    b=Batch('Window_ice_undercoat',[m]); uv=[]; depth=[]
    ox,oz=[round(1000*(v[0]-o)) for v,o in [(base.OPTICAL_X,X),(base.OPTICAL_Z,Z)]]
    def patch(pts,coords,h):
        k=len(b.v)
        b.v.extend([xyz(x,z,h) for x,z in pts])
        b.face(tuple(range(k,k+4)))
        uv.extend([(x/ATLAS_W,z/ATLAS_H) for x,z in coords])
    lower=[(0,0),(ATLAS_W,0),(ATLAS_W,oz),(0,oz)]
    left=[(0,oz),(ox,oz),(ox,371),(0,371)]
    patch(lower,lower,.012)
    patch(left,[(z-oz,x+oz) for x,z in left],.012)
    depth.extend([.94]*8)
    # Upper, right, remaining lower and remaining left edges. At the left
    # return, a small gap between the atlas scales is bridged by the rime.
    for side,start,end in [(0,0,W),(1,0,H),(2,551,W),(3,413,H)]:
        v=72+side*(FAR_STRIP_D*FAR_SCALE+.82)
        def pt(s,d):
            return [(s,H-d),(W-d,s),(s,d),(d,s)][side]
        for u0,u1 in [(start,start+55),(start+55,end)]:
            x0=FAR_STRIP_W+u0*FAR_SCALE
            x1=FAR_STRIP_W+u1*FAR_SCALE
            dz=FAR_STRIP_D
            last=v+dz*FAR_SCALE
            patch([pt(u0,0),pt(u1,0),pt(u1,dz),pt(u0,dz)],[(x0,v),(x1,v),(x1,last),(x0,last)],.017+.002*side)
            s=.0 if side>=2 and u0==start else .98
            depth.extend([s,.98,.98,s])
    ob=b.output()
    att=ob.data.attributes.new('GLASS_bloom','FLOAT','POINT')
    att.data.foreach_set('value',depth)
    uv_layer=ob.data.uv_layers.new(name='GLASS_UV')
    for loop,p in zip(uv_layer.data,uv): loop.uv=p


# ----------------------------- Independent frost colonies and sparkling facets


def prism_clusters(sites):
    """Thin lifted hexagonal plates. Most are edge-on or broken. The facets
    with an exposed brow catch the sodium lamp from across the doorway."""
    r=Random(SEED_ICE+2213); u=r.uniform
    polish=solid('Basal_plane',(.73,.79,.84),.103,.91,.13,metal=.26)
    b=Batch('Raised_platelets',[polish,*ICE])
    for i in range(PRISM_CLUSTERS):
        point,a=r.choice(sites)
        if not inside(*point,5) or blocked(*point):continue
        incline=u(.42,.88); phase=u(-.3,.3)
        for j in range(r.randint(2,5)):
            x,z=shift(point,a+u(-.99,.99),u(.31,3.2))
            radius=u(.167,.637)
            w=radius*u(.31,.97)
            # Local height gradient. Several grains of any one family
            # cleave along much the same axis, with slightly different tilt.
            gx=incline+phase+u(-.15,.16)
            gz=-incline+phase+u(-.17,.17)
            if i%3==0:gx,gz=-gz,-gx*.42
            if i%3==1:gx,gz=-.43*gx,-gz
            pts=[]
            for k in range(6):
                theta=pi*k/3+u(-.067,.067)
                p=shift((x,z),a,radius*cos(theta))
                pts.append(shift(p,a+pi/2,w*sin(theta)))
            baseindex=len(b.v)
            height=u(.39,.66)+radius*.63
            for px,pz in pts:
                b.v.append(xyz(px,pz,max(.16,height+(px-x)*gx+(pz-z)*gz)))
            b.face(tuple(range(baseindex,baseindex+6)),r.choice([0,0,0,3,5]))
            for k in [1,2,3]:
                px,pz=pts[k]; b.v.append(xyz(px,pz,.146))
            b.face((baseindex+1,baseindex+6,baseindex+7,baseindex+2),2)
            b.face((baseindex+2,baseindex+7,baseindex+8,baseindex+3),5)
    erode(b)
    b.output()

def rhomb(b,p,theta,a,w,h,sx,sz,m):
    # A real, tilted face. At grazing incidence its projected area narrows.
    t=len(b.v)
    for f,g in [(-.53,-.32),(.36,-.42),(.56,.27),(-.25,.51)]:
        dx=cos(theta)*f*a-sin(theta)*g*w
        dz=sin(theta)*f*a+cos(theta)*g*w
        b.v.append(xyz(p[0]+dx,p[1]+dz,max(.028,h+sx*dx+sz*dz)))
    b.face((t,t+1,t+2,t+3),m)

def cracks(b,r,x,z,a,radius):
    """Fissured nucleation lentil. One sector is sheared out of register."""
    u=r.uniform
    for side in range(6):
        if side==4: continue
        t=a+side*pi/3
        p=shift((x,z),t+pi/6,radius*u(.03,.14))
        s=radius*u(.7,1.08); h=u(.45,.71)
        j=len(b.v)
        b.v.extend([xyz(*p,h+.152),xyz(*shift(p,t,s),h),xyz(*shift(p,t+pi/3,s*.97),h-.11)])
        b.face((j,j+1,j+2),r.choice([0,1,2,3,4]))
        for k in range(2):
            q=shift(p,t,radius*k*.43)
            blade(b,q,t+u(-.18,.13),radius*.67,u(.15,.4),h+.13,2,4)

def sectors(b,r):
    u=r.uniform
    for i,(x,z,rad) in enumerate(ROSETTES):
        a=u(0,pi)
        cracks(b,r,x,z,a,rad*.186)
        bias=u(-.44,.58)
        for branch in range(6):
            if branch in [0,2] and i%4==1:continue
            ang=a+branch*pi/3+u(-.046,.046)
            length=rad*u(.46,1.13)*(1+bias*sin(ang))
            q=shift((x,z),ang,length)
            if not inside(*q,1.) or blocked(*q):continue
            h=u(.23,.58)
            w=u(.28,.86)
            tip=shift((x,z),ang,length*.08)
            blade(b,tip,ang,.92*length,w,h,0,2)
            layers=int(length/u(.47,.86))
            for side in (-1,1):
                comb=u(.19,.42)
                for j in range(layers):
                    t=(j+u(.01,.3))/layers
                    if r.random()<.16:continue
                    root=shift((x,z),ang,t*length)
                    aa=ang+side*pi/3+u(-.045,.073)
                    ll=length*comb*(1-t)**.54*u(.66,1.17)
                    blade(b,root,aa,ll,w*u(.26,.79),h+u(-.063,.032),r.randrange(5),r.randrange(5))
                    if ll>2 and j%2:
                        blade(b,shift(root,aa,ll*.57),ang,ll*.47,.128,h,2,0)

def flourishes(b,r):
    """Asymmetric combs on a curling axis. Fine outgrowths emerging over
    the edge of earlier ice, with one side inhibited by warmer glass."""
    u=r.uniform
    for i,(x,z,angle,turn,span,spread) in enumerate(CURLS):
        pts=[(x,z)]; prof=[1.]; axes=[]
        n=int(span/.93); curve=radians(turn); a0=radians(angle)
        for j in range(n):
            t=j/n
            a=a0+curve*(t*.86+.14*t*t)+.097*sin(t*8+i)
            p=shift(pts[-1],a,span/n)
            if not inside(*p,2) or blocked(*p):break
            pts.append(p); prof.append((1-t)**.52*u(.71,1.15)); axes.append(a)
        if len(pts)<3:continue
        h=u(.41,.59)
        line(b,pts,.64,h,1,prof,.09,4)
        for side in [-1,1]:
            depth=spread*(.27 if side==(-1 if curve<0 else 1) else 1.)
            offset=u(.62,.97); period=u(9.,16.)
            for j,a in enumerate(axes):
                if r.random()<.126:continue
                t=j/n
                # Comb fronts stall in waves as the grain orientation changes.
                q=depth*(.74+.26*sin(t*period))*(1-t)**.51*(.52+.54*sin(2.7*t))
                aa=a+side*(offset+.14*cos(t*4.4))
                p=pts[j]
                ll=q*u(.65,1.21)
                if ll<.34:continue
                width=u(.18,.59)*(1-t)**.23
                blade(b,p,aa,ll,width,h,r.choice([0,1,2]),r.choice([1,2,4]))
                steps=min(11,int(ll/u(.66,1.25)))
                for k in range(steps):
                    s=(k+r.random()*.8)/steps
                    pt=shift(p,aa,ll*s)
                    aa2=(a if k%3 else aa+.8*side)+u(-.13,.14)
                    blade(b,pt,aa2,ll*u(.11,.37)*(1-s)**.56,u(.123,.29),h+u(-.08,.02),r.randrange(5),r.randrange(5))

def shards(sites):
    r=Random(SEED_ICE+144); u=r.uniform
    b=Batch('Sector_crystals',ICE)
    sectors(b,r)
    erode(b)
    b.output()
    b=Batch('New_growth',ICE)
    flourishes(b,r)
    erode(b)
    b.output()
    gleam=solid('Mica',(.775,.822,.84),.116,.86,metal=.83)
    c=Batch('Fragmented_tips',[gleam,ICE[2],ICE[3],ICE[0],ICE[1]])
    # Irregular tiny chips clustered around twigs rather than scattered uniformly.
    for j in range(CHIP_SITES):
        p,t=r.choice(sites)
        p=shift(p,u(-pi,pi),u(.44,4.5))
        if not inside(*p,6) or blocked(*p):continue
        a=t+u(-.33,.33)
        sx,sz=r.choice([(u(-.45,.45),u(-.43,.43)),(u(.27,.62),u(-.74,-.26)),(u(.19,.81),u(.23,.63))])
        for k in range(r.randint(3,12)):
            q=shift(p,a,u(-1.8,2.7))
            q=shift(q,a+pi/2,u(-1.05,1.05))
            ll=u(.18,1.11)
            # Several adjacent splinters cleave along the same bright plane.
            # Random shallow forward slopes pick up the upper sky return.
            if j%9==2:
                sx,sz=-.472+.0012*q[0],-.35+.00079*q[1]
            rhomb(c,q,a+r.choice([0.,0.,pi/3]),ll,ll*u(.25,.93),u(.49,.84),
                  sx+u(-.13,.15),sz+u(-.19,.13),r.choice([0,0,0,1,1,2,3,4]))
    erode(c)
    c.output()


# ----------------------------- Trailing and refreezing water

def beading(index,top,bottom,rad,track,framepos):
    """As the neck breaks, the running film sheds small lenses. They remain
    held by surface tension, a few slip a second time in the older track."""
    r=Random(SEED_WET*113+index)
    u=r.uniform
    count=max(3,round((top-bottom)/37))
    for k in range(count):
        start=lerp(bottom,min(top,framepos[1]),(k+u(.5,.82))/count)
        passed=min(range(1,121),key=lambda f:abs(framepos[f]-start))
        f=min(116,passed+1)
        b=Batch('Wake_%02d_%02d'%(index,k),[WATER])
        rr=rad*u(.24,.47); side=r.choice([-1.,1.])
        cap(b,0,0,.0,1,1.19,u(.49,.77),u(-.19,.21),u(.09,.31),11,4,local=True)
        for j in range(r.randint(1,3)):
            cap(b,side*u(-.23,1.59),u(1.8,4.6),0,u(.21,.47),u(.98,1.8),.48,.0,.17,7,3,local=True)
        ob=smooth_caps(b)
        s=rr*side*u(.84,1.51); run=r.choice([.49,1.3,2.7,7.2,12.3])
        key(ob,max(1,f-1),scale=(.0006,.0006,.0006),location=xyz(track(start)+s*.53,start,.064))
        for t,g,q in [(0,.13,0),(2,.82,.023),(6,.99,.097),(11,.94,.29),(18,.85,.92),(31,.79,1.)]:
            z=start-q*run
            key(ob,f+t,location=xyz(track(z)+s,z,.057),
                scale=(rr*g,rr*g,rr*g*(1.56 if t in [2,11] and run>2. else 1.)))

def chipped_rim():
    # Chaotic, interrupted windward rime curls away at the melt front.
    # The splinters nearest the old rim have dark trapped inclusions.
    r=Random(SEED_ICE+221); u=r.uniform
    d=Batch('Thaw_front',ICE+TRACES)
    b=Batch('Wet_rim',[water('Ice_slurry',.052,.43)])
    for i,(x,z,l,a,rad) in enumerate(THAW):
        q=shift((x,z),a,l)
        q=shift(q,a+pi/2,1.5*sin(l*.172))
        for m in range(3):
            center=a+u(-2.1,2.1)
            for k in range(r.randint(11,32)):
                theta=center+r.gauss(0,.34)
                p=shift(q,theta,rad*u(.88,1.36))
                if not inside(*p,1.6):continue
                phi=a+u(-.31,.31)+r.choice([0,pi/3,pi*2/3])
                ll=u(.57,3.52)
                rhomb(d,p,phi,ll,ll*u(.21,.71),u(.23,.63),u(-.4,.4),u(-.38,.39),r.choice([0,2,4,5,6,1,0,1,11]))
                if k%3:
                    blade(d,p,phi+pi/3,ll*1.41,u(.22,.67),u(.42,.55),r.randrange(5),2)
                if k%8==0:
                    cap(b,*p,.044,u(.31,1.23),u(.76,1.41),.53,u(-.19,.19),u(.05,.39),8,3)
        # Broken chalk crust here and there inside the original scallop.
        for _ in range(3):
            theta=a+u(-1.75,1.75)
            arc(d,r,*q,rad*u(.85,1.31),rad*u(.71,1.31),theta,u(.48,1.71),u(.27,.92),
                u(.19,.41),r.choice([5,6,1,11]),u(.7,1.23),n=16)
        # A tenuous film with dissolved rust in four of the larger pockets.
        if i in (1,2,5,9):
            n=29; j=len(d.v)
            d.v.append(xyz(*q,.086))
            rim=[u(.72,1.14) for k in range(n)]
            for k in range(n):
                theta=k*2*pi/n
                radius=rad*(rim[k-1]+2*rim[k]+rim[(k+1)%n])*.25
                p=shift(q,theta,radius)
                d.v.append(xyz(*p,.072))
                d.face((j,j+1+k,j+1+(k+1)%n),11)
    d.output()
    smooth_caps(b)

def capillary_edge():
    """Low ledges of dirty refrozen brine and air cells at the bottom seal."""
    r=Random(SEED_USE+89); u=r.uniform
    edge=solid('Slush',(.46,.535,.559),.27,.84,.13,.87)
    crust=solid('Thawed_salt',(.59,.559,.463),.4,.76,.21,.75)
    b=Batch('Refreeze_line',[edge,crust,*ICE])
    c=Batch('Air_cells',ICE)
    for row in [0,1]:
        def pos(t,h):return (h,t) if row else (t,h)
        length=349 if row else 573
        # Short interpenetrating berms following both seals.
        for j in range(38 if row else 71):
            x=u(0,length-27)
            size=u(7,29)
            h0=u(-2,4)
            slope=u(-.12,.12)
            height=u(.21,1.45)
            m=r.choice([0,0,0,1,3,4,7])
            pts=[]; profile=[]
            for k in range(14):
                a=k/13
                s=size*a
                h=h0+s*slope+u(-.54,.59)+.97*sin(a*6+j)
                pts.append(pos(x+s,max(.77,h)))
                profile.append(.07+sin(a*pi)**.58*u(.49,1.16))
            line(b,pts,u(1.24,4.47),.152,m,profile,height,r.choice([0,0,1,3,4,5,7]))
            for k in range(r.randint(5,16)):
                p=r.choice(pts)
                pp=shift(p,u(0,6),r.expovariate(.37))
                if not inside(*pp,1.):continue
                radius=u(.24,.93)
                rhomb(c,pp,u(0,pi),radius*u(1,2),radius,u(.27,1.24),u(-.56,.61),u(-.3,.5),r.randrange(6))
        for k in range(15):
            spot=pos(u(8,length-8),u(2,8))
            for j in range(r.randint(6,23)):
                pp=shift(spot,u(0,2*pi),u(1.,5.7))
                if not inside(*pp,1.):continue
                blade(c,pp,r.choice([.6,1.73,2.79])+u(-.09,.13),u(.49,3.42),u(.27,1.51),u(.48,1.67),r.randrange(6),r.randrange(6))
    b.output(True)
    c.output()

def wider_thaw():
    """Patchy runs in the thaw below the cabinet heater, large enough for
    the porch shot. Watch the lens rows in the door composition."""
    r=Random(SEED_WET+127); u=r.uniform

    stains=Batch('Rain_tracks',TRACES)
    for i in range(RAIN_TRACKS):
        x=u(44,W-42)
        z=H-u(71,217)
        if i%4==1:x=u(687,W-83);z=u(371,H-251)
        length=u(94,min(549,z-112))
        angle=u(-.046,.023)
        phase=u(-3,3)
        def pt(t):
            s=t*length
            return x+angle*s+2.01*sin(.054*s+phase)+.88*sin(.19*s),z-s
        path=[pt(j/33) for j in range(34)]
        w=u(2.64,7.31)
        shape=[.016+sin(j*pi/33)**.61*u(.54,1.12) for j in range(34)]
        line(stains,path,w,.034,1,shape)
        if i%3:
            moved=[(xx+u(.97,1.28)*w,zz) for xx,zz in path]
            line(stains,moved,.84,.018,r.choice([2,3,0]),shape)
        for k in range(6):
            p=pt(u(.01,1.))
            x0=p[0]+u(-6,6)
            dew.put(x0,p[1],.037,u(.87,2.69),u(1.1,2.3),u(.47,.78),u(-.21,.24),u(.1,.39),9,3)
    stains.output()

# ----------------------------- Package entry point

def build():
    global col,dew,humidity
    col=bpy.data.collections.new('GLASS')
    bpy.context.scene.collection.children.link(col)
    materials()
    humidity=climate()
    glazing()
    rime()
    sprays()
    wear()
    menisci()
    refrozen()
    chipped_rim()
    capillary_edge()
    dew=Dew()
    wider_thaw()
    beads()
    dew_fields()
    rub_marks()
    shores()
    lip_ice()
    dew.emit(True)
    flow()
    for name in ('Intricate_lips','Cleft_plumes','Pearling','Ice_dust','Fragmented_tips','New_growth',
                 'Raised_platelets','Sector_crystals','Thaw_front','Air_cells',
                 'Witness_marks','Tidemarks','Dissolved_minerals','Berm_scum','Rain_tracks'):
        ob=col.objects.get('GLASS_'+name)
        if ob:
            ob.visible_shadow=False
            ob.visible_diffuse=False
