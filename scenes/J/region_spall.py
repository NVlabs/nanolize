"""SPALL | Fort-Lamy, 17:16. Two pours, a failed expansion seal and an older mend.

Local coordinates throughout are (u, v - base.SLOT_V, z), in metres.
Only the frayed end of the packing moves, on two keyed shapes.
PAINT and WEEDS have independent attachments.
All loose mineral matter belongs below or clear of the paint support plane.

Edit DRIFTS for silt, CRACKS and the nearby sites for the larger wear.
wear() makes one local packed data texture to vary colour, roughness and
bump along with the corresponding physical impact on the dense part of
each slab. apron_height() hard-limits that relief outside the stripe guard.
The same aggregate map drives both true geometry and the material.
shoulder_map() records old oil, tyre scuffs and silty patches on both pours.
"""
from math import cos, sin, pi, exp, hypot
import random

import bpy
import numpy as np
import assets
import base
from shared import _linear

PREFIX = 'SPALL_'
SEED = 376173
X, V, W = base.SLOT_U, base.SLOT_V, base.SLOT_W
BOUNDS = base.INSET[0], base.INSET[1], base.INSET[2]-V, base.INSET[3]-V
HALF = base.STRIPE_WIDTH/2
SAFE = HALF + .012
N_LIP, N_GRIT, N_CHIPS, N_OXIDE, N_CRUMBS = 27, 45, 13, 7, 7
SIDE = (-1, 1)
# Wear is laid out in the survey, not relative to the camera.
UNDERCUTS = ((-1,-.171,.042), (-1,.020,.028), (1,-.083,.022), (1,.109,.054))
HOLES = ((.268,.086,.0022),(.276,.082,.00104),(.311,.065,.00165))
BLISTERS = ((-.092,-.077,.0024),(-.123,.048,.0012),(-.007,-.075,.0024),
            (.049,-.059,.00132),(-.069,-.083,.0024),(.009,-.061,.00105),
            (.021,-.102,.0023),(.117,.019,.0021))
POCKETS = ((-.134,.021,.009),(-.002,-.068,.0037),(.047,-.068,.0044),(.024,-.082,.006))
FILLS = ((-.100,-.094,.027), (.139,.032,.024))
HOLLOWS = ((.021,-.092,.014),(-.068,-.089,.014))
SCUFFS = ((-.147,.037,.21),(-.070,-.098,.49),(.165,-.116,-.34))
# A broad, incomplete sweep from the nearest shoe. Distances in mm across
# the pressure mark and widths of the surviving pieces of the outside edge.
TREAD = ((6.5,2.7),(8.42,.55),(9.36,.43),(10.96,.67),(-2.4,1.27))
BROOM = (-.092,-.0942,-.099,-.117,-.1187,-.126)
TAILS = ((.026,-.077),(.151,-.095),(-.155,.047))
CRACKS = ((-1,-.084,.147,-.053), (1,-.073,.148,-.063), (-1,.108,.32,-.088),
          (1,.153,.179,-.060), (-1,-.193,.173,.031))
N_FORKS = 4
DEPOSITS = ((-.118,.024,.018,25),(-.167,.033,.0075,15),(-.048,-.064,.011,19),
            (-.003,-.059,.007,14),(.007,-.055,.012,9),(.132,-.086,.019,31),
            (.182,-.104,.027,20),(.049,-.058,.011,18),(.106,-.067,.008,11),
            (-.046,-.073,.006,12),(-.023,-.086,.003,9),(-.030,-.092,.012,9),
            (-.103,-.096,.008,18),(-.129,-.117,.005,7))
# Short remnants of dust pressed against the line. t, d and half lengths.
SILT_MARKS = ((-.105,-.053,.022,.003),(-.061,-.054,.013,.0036),
              (-.029,-.051,.011,.0025),(.004,-.056,.021,.0055),
              (.026,-.052,.004,.0015),(.034,-.050,.008,.0025))
N_BANK = 305
# Offset along the damaged bank, half-width, surviving projection in metres.
# These short shelves are below the surveyed edge, in the revealed stone.
SHELVES = ((-.014,.012,.0036),(-.038,.006,.0069),(-.054,.0035,-.0036),
           (-.061,.007,.0028),(-.081,.004,-.0013))
# Larger sheared aggregate left in the bank under the break. Surveyed
# outlines in mm, counterclockwise, with each corner's depth below grade.
CLEAVAGE = (
    ((108,-17,1.95),(107.8,-21,1.5),(107.4,-26,.82),(104.4,-32,2.76),
     (108,-36,3.89),(123,-33,.57),(123,-16,.67),(114,-12,1.02),(112,-15,1.7)),
    ((99,-30,8.2),(98,-35,7.3),(102,-38,6.6),(108,-35,5.5),
     (113,-26,4.3),(105,-28,6.2)),
    ((104,-52,3.3),(106,-54,3.1),(115,-51,1.4),(116,-46,1.3),
     (109,-46,2.7),(106,-48,2.8)),
)
# Compacted stone crumbs under the break, in the lee of the shelves.
BANK_POCKETS = ((.107,-.023,.0042,36),(.105,-.032,.0071,46),(.092,-.050,.0048,27),
                (.087,-.012,.0046,19),(.096,-.061,.0047,20),(.088,-.086,.0032,21),
                (.091,-.093,.0043,37),(.099,-.068,.0033,19),(.093,-.103,.0032,12))
# Fragments of the crust where the outside wall has slumped onto the tar.
# Centre, radius and height in mm. The first three span the old bead.
SLUMP = ((92.6,-90.4,2.8,1.25),(91.4,-91.6,1.9,.68),(92.5,-84.2,1.5,.61),
         (93.5,-96.9,3.4,1.05),(94.1,-98.8,1.7,.82),(94.8,-76.,1.8,.79),
         (99.3,-64.7,2.6,1.34),(98.6,-67.2,2.,.85),
         (87.6,-122.5,2.1,.84),(90.2,-123.6,1.3,.62),
         (84.7,-118.1,1.9,.91),(80.2,-149.4,2.2,.94),
         (78.1,-152.1,1.6,.89))
# x, y, number of fines available to settle, spread in metres
DRIFTS = ((.089,-.096,53,.005),(.104,-.083,110,.009),(.116,-.085,48,.0038),
          (.169,-.113,46,.012),(.151,-.098,70,.010),(.157,-.098,23,.0019),
          (.054,-.070,104,.0052),(.065,-.067,71,.0024),(.019,-.078,79,.0088),
          (.028,-.076,47,.002),( -.144,.034,36,.013),(-.148,.038,64,.004),
          (-.157,.031,24,.004),(.017,-.154,36,.018),(.182,-.034,18,.0087))
TOP_STEPS = (246, 178)
TOP_WIDTH = (.286, .214)
SPLIT_STEPS = 4
# Sites where slivers of cement are detaching from the nearest crack.
# Distance in mm along u, radius of the chip, and how far it has come free.
SPURS = ((3.4,1.62,.45),(8.2,2.38,.78),(15.9,1.61,.26),
         (32.8,2.97,.31),(39.6,1.21,.46),(53.1,1.38,.63))
STONE_SCALE,STONE_U,STONE_V = .498,.31,.60
DISTANT_ROUGH = .72  # APRON contract, measured at the outside of each slab
BLOCKOUT_ROUGH = .7885  # base.py uses .772 to .805 on its temporary pour

def td(x,y):
    return base.stripe_td(x,V+y)

def xy(t,d):
    u,v,_ = base.stripe_uv(t,d)
    return u,v-V

def lip(side,y):
    return base.joint_edges(V+y)[side==1]

def ease(a,b,t):
    s=min(max((t-a)/(b-a), 0.),1.)
    return s*s*(3-2*s)

def bell(t):
    return exp(-t*t)

def steps(parts):
    for (a,_),(b,step) in zip(parts,parts[1:]):
        count=round((b-a)/step)
        for i in range(count):
            yield a+(b-a)*(i/count)
    yield parts[-1][0]

# Keep jaw detail through the whole damaged length, including both stripe edges.
ROWS = tuple(steps(((BOUNDS[2],None),(-.38,.077),(-.218,.012),(-.118,.0014),
                   (.132,.001),(.26,.0025),(.42,.012),(BOUNDS[3],.077))))

class Batch:
    def __init__(self):
        self.v=[]; self.f=[]; self.material=[]; self.smooth=[]
    def vertex(self,p):
        i=len(self.v)
        self.v.append(p)
        return i
    def face(self,ids,slot=0,soft=False,reverse=False):
        self.f.append(tuple(reversed(ids)) if reverse else tuple(ids))
        self.material.append(slot)
        self.smooth.append(soft)
    def join(self,col,name,*mats):
        if not self.f: return
        name=PREFIX+name
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(self.v, [], self.f)
        for m in mats:
            mesh.materials.append(m)
        mesh.polygons.foreach_set('material_index',np.asarray(self.material,dtype=np.int32))
        mesh.polygons.foreach_set('use_smooth',np.asarray(self.smooth,dtype=np.bool_))
        mesh.update()
        obj=bpy.data.objects.new(name,mesh)
        obj.location=base.at(0,V,0)
        obj.rotation_euler=base.ROT
        col.objects.link(obj)
        return obj

class Shader:
    """Small helpers for Principled layers. No group, driver or render script."""
    def __init__(self,title,tint,rough):
        m = self.mat = bpy.data.materials.new(PREFIX+title)
        m.diffuse_color=_linear(tint)
        m.use_nodes=True
        self.nt=m.node_tree
        self.bs=self.nt.nodes['Principled BSDF']
        self.bs.inputs['Base Color'].default_value=m.diffuse_color
        self.bs.inputs['Roughness'].default_value=rough
        self.p=self.node('TexCoord').outputs['Object']
    def node(self,kind,label=''):
        n=self.nt.nodes.new('ShaderNode'+kind)
        if label: n.label=label
        return n
    def put(self,to,x):
        if isinstance(x,bpy.types.NodeSocket): self.nt.links.new(x,to)
        elif isinstance(x,str): to.default_value=_linear(x)
        elif isinstance(to,bpy.types.NodeSocketColor) and isinstance(x,(int,float)):
            to.default_value=(x,x,x,1.)
        else: to.default_value=x
    def enter(self,key,x):
        self.put(self.bs.inputs[key],x)
    def math(self,op,a,b):
        n=self.node('Math'); n.operation=op
        self.put(n.inputs[0],a); self.put(n.inputs[1],b)
        return n.outputs[0]
    def plus(self,a,b): return self.math('ADD',a,b)
    def mul(self,a,b): return self.math('MULTIPLY',a,b)
    def remap(self,v,a,b,c=0,d=1):
        n=self.node('MapRange')
        for i,x in enumerate((v,a,b,c,d)): self.put(n.inputs[i],x)
        return n.outputs[0]
    def mix(self,fac,a,b,op='MIX'):
        n=self.node('MixRGB'); n.blend_type=op
        for i,x in enumerate((fac,a,b)): self.put(n.inputs[i],x)
        return n.outputs[0]
    def noise(self,k,octaves=2,p=None):
        n=self.node('TexNoise')
        self.put(n.inputs['Vector'],self.p if p is None else p)
        self.put(n.inputs['Scale'],k)
        self.put(n.inputs['Detail'],octaves)
        self.put(n.inputs['Roughness'],.61)
        return n.outputs[0]
    def relief(self,height,depth,strength=1):
        n=self.node('Bump')
        self.put(n.inputs['Distance'],depth)
        self.put(n.inputs['Strength'],strength)
        self.put(n.inputs['Height'],height)
        self.enter('Normal',n.outputs[0])
    def build(self):
        # Arrange nodes in columns by distance from output for the next pass.
        levels={}
        def walk(n,level):
            if levels.get(n,-1)>=level: return
            levels[n]=level
            for inp in n.inputs:
                for link in inp.links: walk(link.from_node,level+1)
        walk(self.nt.nodes['Material Output'],0)
        rows={}
        for n,i in levels.items():
            n.location=(720-312*i,300-rows.get(i,0))
            rows[i]=rows.get(i,0)+ (560 if n.type in ('TEX_IMAGE','TEX_NOISE','TEX_COORD') else 365)
        return self.mat

def mineral(name,a,b,rough,scale=410,depth=.00029):
    s=Shader(name,a,rough)
    patches=s.noise(scale,3.)
    grit=s.noise(2850,1.)
    if name not in ('Bitumen','Broken_paste'):
        island=s.node('NewGeometry').outputs['Random Per Island']
        value=s.plus(s.mul(.65,patches),s.mul(.35,island))
        s.enter('Base Color',s.mix(s.remap(value,.26,.71),a,b))
    if name!='Bitumen':
        s.enter('Roughness',s.remap(patches,.23,.72,rough+.092,rough-.068))
    if name in ('Bitumen','Broken_paste','Fines','Trapped_sand'):
        s.enter('Specular IOR Level',.26)
    if name in ('Bitumen','Broken_paste'):
        # Aged material exposed in different years as the opening widened.
        sand=s.remap(s.plus(s.noise(132,3.),s.mul(.4,patches)),.60,.88)
        color=s.mix(s.remap(patches,.29,.71),a,b)
        if name=='Bitumen':
            color=s.mix(s.mul(sand,.32),color,'#b29473')
            s.enter('Roughness',s.remap(sand,0,1,.735,.89))
        else:
            color=s.mix(sand,color,s.mix(s.remap(grit,.36,.66),'#988576','#c9b9a0'))
        s.enter('Base Color',color)
    if name=='Trapped_sand':
        bank=s.remap(s.plus(s.noise(198.,3.),s.mul(.69,patches)),.525,1.09)
        # Dark sediment between pale tips of dry windrow. At the scale
        # of the joint, crushed paste and clay mark different flood levels.
        crust=s.plus(s.noise(102.,3),s.mul(.47,patches))
        grade=s.remap(crust,.61,.85)
        dusty=s.mix(grade,s.mix(bank,'#694f40',a),s.mix(bank,b,'#debc91'))
        s.enter('Base Color',s.mix(1.,dusty,s.remap(grit,.3,.66,.68,1.22),'MULTIPLY'))
        s.enter('Roughness',s.remap(bank,0.,1.,.74,.94))
    s.relief(s.plus(patches,s.mul(.18,grit)),depth)
    return s.build()

def read(s,img,scale,offset,extend='REPEAT'):
    n=s.node('VectorMath')
    n.operation='MULTIPLY_ADD'
    for i,v in enumerate((s.p,scale,offset)): s.put(n.inputs[i],v)
    picture=s.node('TexImage',img.name)
    picture.extension=extend
    picture.image=img
    s.put(picture.inputs[0],n.outputs[0])
    return picture.outputs['Color']

def asset(s,folder,kind,length,dx,dy):
    # A private datablock protects colour management and naming across packages.
    p=assets.path(folder,kind)
    img=bpy.data.images.load(p,check_existing=False)
    img.name=PREFIX+folder+'_'+kind
    img.colorspace_settings.name='sRGB' if kind=='color' else 'Non-Color'
    return read(s,img,(1/length,1/length,1.),(dx,dy,0.))

def outer_finish(s):
    """Carry the broad apron sheen across the edges of both pours.
    The base's temporary ground has a different material specification.
    APRON loads first, so the neighbour is known at construction time.
    No links, materials or other data are borrowed from that collection.
    """
    if bpy.data.collections.get('PROXY_APRON') is not None:
        rough,span=BLOCKOUT_ROUGH,.0165
    else:
        rough,span=DISTANT_ROUGH,.008
    world=s.node('NewGeometry','Apron survey').outputs['Position']
    return s.remap(s.noise(.17,5,world),.32,.66,rough-span,rough+span)

def weather_checks(x,y,rubber,film,pressure):
    """Settled seams across the older pour. Only the wider eroded edges
    survive the grazing angle. Resolve these at the weather map's 5 mm pitch,
    leaving fine chips at the white line to the much smaller skin map."""
    rng=np.random.default_rng(SEED+884)
    xs=x[0]
    ys=y[:,0]
    # u and v in metres. The short returns share kinks with their parent.
    paths=(
        ((.071,.788),(-.018,.735),(-.126,.681),(-.228,.711),(-.258,.702),
         (-.374,.577),(-.523,.503),(-.554,.460),(-.563,.389),(-.664,.310)),
        ((-.126,.681),(-.169,.557),(-.238,.438),(-.224,.325),(-.189,.280),
         (-.167,.163),(-.140,.079)),
        ((-.238,.438),(-.337,.387),(-.478,.439),(-.554,.460)),
        ((-.228,.711),(-.266,.842),(-.347,.905),(-.390,1.021),(-.659,1.097)),
        ((.094,.464),(.171,.508),(.281,.523),(.355,.589),(.451,.555),
         (.478,.512),(.533,.497),(.619,.531)),
        ((.355,.589),(.411,.715),(.394,.806),(.418,.88),(.596,1.041)),
    )
    for j,path in enumerate(paths):
        points=[path[0]]
        for (a,b),(c,d) in zip(path,path[1:]):
            # Angular changes at centimetre scale, diminishing at the ends.
            n=max(2,round(hypot(c-a,d-b)/.021))
            for k in range(1,n):
                t=(k+rng.uniform(-.3,.3))/n
                p=rng.normal()*.072*sin(pi*t)**.5
                points.append((a+t*(c-a)-p*(d-b),b+t*(d-b)+p*(c-a)))
            points.append((c,d))
        u,v=zip(*points)
        i0,i1=np.searchsorted(xs,(min(u)-.06,max(u)+.06))
        k0,k1=np.searchsorted(ys,(min(v)-.06,max(v)+.06))
        d2=np.full((k1-k0,i1-i0),1.,'f')
        for (a,b),(c,d) in zip(points,points[1:]):
            lo,hi=np.searchsorted(xs[i0:i1],(min(a,c)-.04,max(a,c)+.04))
            l,h=np.searchsorted(ys[k0:k1],(min(b,d)-.04,max(b,d)+.04))
            du=xs[None,i0+lo:i0+hi]-a
            dv=ys[k0+l:k0+h,None]-b
            dx,dy=c-a,d-b
            t=clip01((du*dx+dv*dy)/(dx*dx+dy*dy))
            sub=d2[l:h,lo:hi]
            np.minimum(sub,(du-dx*t)**2+(dv-dy*t)**2,out=sub)
        grit=field(rng,d2.shape,2)
        paste=field(rng,d2.shape,11)+field(rng,d2.shape,4)*.64
        wear=clip01(.67+1.3*paste+.67*grit)
        r=np.sqrt(d2)
        seam=clip01(1-r/(.0056+.0031*grit))
        dust=clip01(1.-r/.028+.56*grit)*clip01(.31+paste)*clip01(1-r/.039)
        chip=clip01(1.-r/.014+.42*grit)*wear
        stamp=(.86,.93,.51,.72,.91,.61)[j]
        wash=clip01((ys[k0:k1,None]-.141)/.072) if j==1 else 1.
        dim=stamp*wash*(seam*(.46+.64*wear)+chip*.48)
        rubber[k0:k1,i0:i1]+=dim
        film[k0:k1,i0:i1]+=dust*.48-dim*.38
        pressure[k0:k1,i0:i1]+=wash*chip*.14


def shoulder_map():
    """5.6 m pours. Ground-in rubber, drying marks and the partial residues
    of two wheel ribs. Work at the scale of the slab here. Individual cuts,
    grains and the brush hairs are in the much finer map at the joint."""
    rng=np.random.default_rng(SEED+505)
    nx,ny=2048,1024
    step=(BOUNDS[1]-BOUNDS[0])/nx
    x=BOUNDS[0]+(np.arange(nx,dtype='f')[None,:]+.5)*step
    y=BOUNDS[2]+(np.arange(ny,dtype='f')[:,None]+.5)*step
    sz=(ny,nx)
    # Intermittent silty bloom at the edge of old staining.
    bloom=field(rng,sz,165)+.76*field(rng,sz,53)+.25*field(rng,sz,8)
    tooth=field(rng,sz,6)+field(rng,sz,2)*.69
    ravel=field(rng,sz,29)+tooth*.41
    film=bloom*.27+ravel*.133+tooth*.08
    film+=np.where(x<X,-.016,.012)
    compaction=np.zeros(sz,'f')
    rubber=np.zeros(sz,'f')
    # Centred on a turning tyre's outer shoulder, swept along the stand.
    # What remains is discontinuous. Let both tracks go before the boundary.
    for a,r,offset in ((.453,.025,.037),(.528,.021,.008)):
        d=y-(a+x*.41+.097*x*x)
        frac=clip01(1.-abs(d+.005*tooth)/r+.12*ravel)
        cut=clip01(.53+.32*np.sin(420*d+offset)+.76*tooth)
        pressure=clip01(.88-(x+.29)**2+.75*ravel+offset)
        trace=pressure*frac*(.69+.49*cut)
        rubber+=.49*trace
        compaction+=.25*trace
    # Dark, almost dry hydraulic oil with an older ring of dust. Secondary
    # drops were flattened by a wheel and are no longer circular.
    for a,b,r,weight in ((.246,.256,.077,.79),(.187,.231,.030,.57),
                         (.174,.267,.011,.46),(.196,.346,.008,.68),(.321,.213,.016,.47)):
        radius=np.hypot((x-a+.13*(y-b))*.96,(y-b)*1.07)/r+.27*ravel+.088*tooth
        stain=clip01((1.-radius)*4.)
        outline=clip01(1.-abs(radius-1.13)*6.)
        rubber+=weight*stain*(.71+.59*ravel)
        film+=.23*outline
        compaction+=weight*stain*.48
    # Old diagonal scuff crossing one slab. Keep mostly the change of finish.
    d=(y+.64-.082*(x+2.)**2+.056*ravel)
    swathe=clip01(1.-np.square(d/.25))*clip01(1.-np.square((x+2.83)/2.4)+.56*ravel)
    compaction+=swathe*(.37+.27*tooth)
    rubber+=swathe*(.17+.16*ravel)
    weather_checks(x,y,rubber,film,compaction)
    # Dry abrasion between the two wheel marks, in patches where less of
    # the original trowelled film remains in the aggregate.
    along=clip01((y-.15)/.32)*clip01((1.82-y)/.68)*clip01((1.45-abs(x))/.74)
    scrub=along*clip01(.28+1.54*bloom+.93*ravel+.61*tooth)
    compaction+=scrub*.61
    rubber+=scrub*clip01(.13+.66*tooth+.29*ravel)
    film+=along*(.41*ravel+.24*tooth)
    # Match the drier, dust-damped return at the neighbouring seam.
    boundary=np.minimum((5.6-abs(x-X)),(2.8-abs(y)))
    end=clip01(boundary/.39)
    data=np.empty((ny,nx,4),'f')
    data[:,:,0]=.5+film*(.45+.55*end)
    data[:,:,1]=rubber*end
    data[:,:,2]=compaction*end
    data[:,:,3]=1.
    image=bpy.data.images.new(PREFIX+'Weather',width=nx,height=ny,alpha=False,is_data=True)
    image.colorspace_settings.name='Non-Color'
    image.pixels.foreach_set(clip01(data).ravel())
    image.update()
    image.pack()
    return image

def cement(atlas):
    s=Shader('Cement',base.PAD_TINT,.725)
    mult,add,mix,scale=s.mul,s.plus,s.mix,s.remap
    stamp=read(s,atlas,(1/(PITCH*NW),1/(PITCH*NH),1.),
               (-WEST/(NW*PITCH),-SOUTH/(NH*PITCH),0.),extend='EXTEND')
    wear=stamp.node.outputs['Alpha']
    split=s.node('SeparateXYZ','Loss, value and tar')
    s.put(split.inputs[0],stamp)
    cut,tone,tar=split.outputs
    powder=scale(wear,.51,.89)
    scuff=scale(wear,.49,.20)
    # Siliceous aggregate visible where the paste has worn thin. The second
    # photograph carries overlapping swirls, staining and finer abrasion.
    stone=asset(s,'acg_asphalt031','color',STONE_SCALE,STONE_U,STONE_V)
    grain=asset(s,'acg_asphalt031','disp',STONE_SCALE,STONE_U,STONE_V)
    comb=asset(s,'brushed_concrete','color',.883,.47,.22)
    coarse=s.noise(13.,4.)
    flecks=read(s,stone.node.image,(.824,.824,1.),(.74,.47,0.))
    pore=scale(flecks,.129,.058)
    spark=scale(flecks,.25,.355)
    # Intact paste hides most of the aggregate. More shows where
    # passing wheels have peeled it back from the edge of the slot.
    axis=s.node('SeparateXYZ','Distance across the opening')
    s.put(axis.inputs[0],s.p)
    across=s.math('ABSOLUTE',add(axis.outputs[0],-X),0.)
    stress=add(across,mult(coarse,.105))
    exposed=scale(stress,.081,.181,.96,.26)
    patina=mult(exposed,scale(s.noise(51.,3.),.35,.61))
    fine=s.noise(1850,2.)
    # A scoured, relatively flat skin survives in patches. Include the
    # dragged arcs of the original finish in the distribution of those
    # patches. The aggregate shows only where the thin paste is lost.
    arcs=read(s,comb.node.image,(2.1,2.1,1.),(.33,.29,0.))
    scour=add(mult(1.12,arcs),mult(.22,s.noise(34.,2.)))
    broken=scale(add(coarse,scour),.601,.815)
    exposure=scale(add(broken,mult(.33,patina)),.07,1.05,.18,.97)
    rubbed=mix(exposure,.96,scale(stone,.060,.36,.29,1.60))
    paste=mix(scale(comb,.034,.265),'#79756e','#b5a791')
    color=mix(1.,paste,rubbed,'MULTIPLY')
    # Some of the angular gravel is still flush with the broad wearing face.
    worn=mix(pore,color,'#332e2d')
    worn=mix(spark,worn,'#e4d7bd')
    color=mix(mult(.85,patina),color,worn)
    drag=mix(scale(arcs,.047,.245),'#6e655a','#bdab91')
    color=mix(mult(scale(exposure,.15,.91,.64,.11),scale(coarse,.26,.5)),
              color,drag)
    # Distinct silica inclusions. Polished flats and empty sockets
    # alternate within the binder, without a blanket of dark grit.
    mineral_face=mix(scale(flecks,.103,.327),'#353840','#dfd5bb')
    local=scale(add(coarse,mult(.56,s.noise(83,2.))),.746,.90)
    mask=mult(local,scale(stone,.074,.19,.56,.93))
    color=mix(mask,color,mineral_face)
    color=mix(mult(.53,powder),color,'#b99168')
    cinder=mix(scale(stone,.056,.375),'#363132','#615953')
    warm=mix(scale(flecks,.10,.35),'#584a43','#a5876f')
    tar_tone=mix(scale(add(coarse,mult(.23,comb)),.455,.736),cinder,warm)
    color=mix(tar,color,mix(mult(.4,powder),tar_tone,'#af8c65'))
    color=mix(1.,color,mult(tone,2.),'MULTIPLY')
    color=mix(1.,color,scale(fine,.29,.69,.80,1.23),'MULTIPLY')
    # The inset is part of the same expanse of concrete at long range.
    radius=s.node('VectorMath','Outer seams')
    radius.operation='LENGTH'
    s.put(radius.inputs[0],s.p)
    weather=s.noise(3.1,3)
    near=scale(add(radius.outputs['Value'],mult(.59,weather)),.67,1.32,1.,0.)
    # Preserve texture out to the neighbouring bays. A tyre scrubs off
    # the top film and compacts the exposed grains in the same track.
    stand=read(s,shoulder_map(),(1/11.2,1/5.6,1.),(.5-X/11.2,.5,0.),extend='EXTEND')
    parts=s.node('SeparateXYZ','Binder, transfer, pressure')
    s.put(parts.inputs[0],stand)
    bloom,transfer,pressure=parts.outputs
    actual=bpy.data.collections.get('PROXY_APRON') is None
    base_value=scale(bloom,.18,.81,.74 if actual else .86,1.056 if actual else 1.14)
    broad=mix(1.,base.PAD_TINT,base_value,'MULTIPLY')
    color=mix(near,broad,color)
    color=mix(mult(.87,transfer),color,'#3a3330')
    s.enter('Base Color',color)
    rough=add(scale(comb,.026,.25,.902,.70),scale(stone,.046,.356,.081,-.108))
    rough=add(rough,add(mult(powder,.069),mult(scuff,-.036)))
    rough=add(rough,scale(exposure,.14,.8,-.015,.015))
    rough=add(rough,mult(mult(spark,patina),-.122))
    rough=add(rough,mult(mask,-.073))
    # An old aggregate repair. Dull islands of compacted dust in the
    # low spots break up the patches rubbed smooth by wheels.
    tar_dust=mult(tar,scale(add(coarse,mult(.23,comb)),.477,.672))
    rough=mix(tar,rough,scale(coarse,.24,.75,.54,.75))
    rough=add(rough,mult(.061,tar_dust))
    rough=add(rough,mult(.093,mult(tar,powder)))
    dry=outer_finish(s)
    if actual:
        dry=add(dry,scale(bloom,.32,.72,-.014,.033))
    worn_rough=mix(near,dry,rough)
    s.enter('Roughness',add(worn_rough,mult(.068,add(transfer,mult(-1.3,pressure)))))
    # The sandy binder is matte. Exposed stone, the old mend and the
    # patches rubbed by passing soles keep their grazing reflection.
    polished=s.math('MAXIMUM',tar,s.math('MAXIMUM',scuff,mult(patina,spark)))
    sheen=scale(polished,0.,.79,.34,.42)
    outside=scale(bloom,.32,.69,.455,.367) if actual else .50
    response=mix(near,outside,mix(powder,sheen,.24))
    s.enter('Specular IOR Level',mult(response,add(1.,mult(-.62,transfer))))
    # Coarser loss is cut into the mesh outside the stripe. Keep height here
    # sub-mm. No actual displacement can lift the white edge off its support.
    grit=add(mult(.068,fine),mult(.071,comb))
    # Burnish on flush stone takes the high points off the pebbled
    # surface. More angular mineral is exposed in a few discrete patches.
    degree=scale(add(broken,mult(.35,patina)),.47,.86)
    grind=mult(degree,scale(scuff,.03,.75,1.,.12))
    grain=mix(grind,mult(.071,grain),mult(.59,grain))
    grit=add(grit,mult(scale(exposure,.08,.77,.37,.075),arcs))
    grit=add(grit,mult(mult(-.32,pore),patina))
    h=add(grit,add(mult(scale(exposed,.26,.96,.78,1.08),grain),mult(.73,cut)))
    tooth=add(mult(.63,bloom),mult(.66,weather))
    s.relief(mix(near,tooth,h),.00069,1. if actual else near)
    if actual:
        # In the broad bays a discontinuous dry film veils the strong
        # grazing reflection. Follow APRON's chalky diffuse component.
        veil=s.node('BsdfDiffuse','Dry deposit over the binder')
        s.put(veil.inputs['Color'],color)
        s.put(veil.inputs['Roughness'],.26)
        s.put(veil.inputs['Normal'],s.bs.inputs['Normal'].links[0].from_socket)
        coverage=mix(near,scale(bloom,.35,.71,.126,.26),mult(.29,powder))
        dusty=s.node('MixShader','Dust on the traffic side')
        s.put(dusty.inputs[0],coverage)
        s.put(dusty.inputs[1],s.bs.outputs[0])
        s.put(dusty.inputs[2],veil.outputs[0])
        s.put(s.nt.nodes['Material Output'].inputs['Surface'],dusty.outputs[0])
    return s.build()


def materials(atlas):
    return {
      'slab':cement(atlas),
      'tow':mineral('Tow','#785131','#b79567',.86,3250.,.00004),
      'ochre':mineral('Tow_ends','#957448','#dbbf90',.81,2460.,.000043),
      'sand':mineral('Trapped_sand','#a27042','#e7b27c',.897,1170,.00026),
      'chalk':mineral('Limestone','#a6a196','#d9cfb6',.749,630,.00022),
      'core':mineral('Bitumen_core','#282526','#453d3a',.658,631,.00014),
      'paste':mineral('Broken_paste','#706352','#b2a290',.78,580,.00046),
      'bed':mineral('Fines','#896844','#be976b',.864,1120,.00029),
      'seal':mineral('Bitumen','#292929','#514940',.79,814,.00042),
      'gneiss':mineral('Gneiss','#3f4145','#897b72',.64,620,.00026),
      'quartz':mineral('Quartz','#817560','#c9be9d',.61,1150,.00014),
      'oxide':mineral('Laterite','#753921','#a86945',.743,1320,.00016),
      'clast':mineral('Concrete_chips','#6a5d53','#b2a999',.78,960,.00032),
    }

def apron_height(skin,side,rng):
    """The worn stones have actual parallax and cast onto one another. Form
    a dense, slightly irregular grid over the small portion that can resolve
    this. The surveyed lip is the last column. Return heights in metres."""
    n=TOP_STEPS[side>0]
    y=np.array(ROWS)[:,None]
    rim=np.array([lip(side,y) for y in ROWS])[:,None]
    core=X+side*W*.5
    q=np.linspace(1.,0.,n+1)[None,:]
    # Lose the orientation of the cut within ~50 mm.
    x=core+side*q*TOP_WIDTH[side>0]+(rim-core)*(1.-q)**4
    jitter=clip01(q*n)*clip01((1.-q)*n)
    jitter=jitter*clip01((abs(y-.007)-.041)/.024)
    x+=rng.uniform(-.00019,.00019,x.shape)*jitter
    y=y+rng.uniform(-.000158,.000158,x.shape)*jitter*clip01((.195-abs(y))/.022)
    tangent=-x*sin(base.STRIPE_ANGLE)+y*cos(base.STRIPE_ANGLE)
    # Guard band also covers interpolation between rows at the perimeter.
    protect=clip01((abs(tangent)-SAFE-.0023)/.009)
    protect*=clip01((.142-abs(y+.019))/.027)
    protect*=clip01((1.-q)*8)
    uidx=np.clip(((x-WEST)/PITCH).astype(int),0,NW-1)
    vidx=np.clip(((y-SOUTH)/PITCH).astype(int),0,NH-1)
    loss,_,tar,w=np.moveaxis(skin.map[vidx,uidx],2,0)
    # Decimated relief from the very same aggregate photograph as the shader.
    hphoto=skin.disp
    hi,wi=hphoto.shape
    a=((x/STONE_SCALE+STONE_U)*wi).astype(int)%wi
    b=((y/STONE_SCALE+STONE_V)*hi).astype(int)%hi
    chip=hphoto[b,a]
    broken=field(rng,x.shape,14)
    fleck=field(rng,x.shape,4)
    z=(chip-.557)*.61 + fleck*.040+field(rng,x.shape,1)*.022
    polish=clip01(.32+broken*1.48+.66*fleck+1.5*(w-.5))
    z*=.14+.86*polish
    z+=field(rng,x.shape,30)*.048+(w-.5)*.05
    z*=1.-.37*tar
    z+=np.clip(loss-.73,-.71,.205)*1.09
    # Mostly worn smooth in the traffic lane under the curl.
    z*=.29+.71*clip01((abs(x+.037)-.024)/.043)
    # Some of the paste has also let go on the outside of the saw cut.
    fringe=clip01(1.-abs(x-rim)/(.0058+.005*broken))
    notch=clip01(broken*1.4+.28+fleck*.66+field(rng,x.shape,1)*.24)
    z-=fringe**1.7*(.24+notch*.89)
    z=np.clip(z,-1.26,.15)*protect*.001
    # Taper to zero where the coarse portion of the slab begins.
    return np.stack((x,y,z),axis=-1)

def irregular(seed,pitch):
    """One-dimensional correlated wear along a bead, with unequal stations."""
    rng=random.Random(SEED+seed)
    t,marks=[BOUNDS[2]],[rng.uniform(-1.,1.)]
    while t[-1]<BOUNDS[3]:
        t.append(t[-1]+pitch*rng.uniform(.46,1.5))
        marks.append(rng.uniform(-1.,1.))
    return np.interp(ROWS,t,marks)

def rim_profile(side,y,rng,z0,attrition):
    """A thin rolled corner, then a fracture and finally a saw-cut wall."""
    rim=lip(side,y)
    core=X+side*W*.5
    loss=abs(rim-core)
    roll=max(.00026,.00094+.00087*attrition+.00032*sin(97*y+side)+.00014*sin(y*846))
    if side>0:
        # An oblique rupture across one scallop. Part of the arris has
        # flaked off while an adjacent section snapped almost square.
        roll*=1.-.85*bell((y+.028)/.0066)
        roll+=.0014*bell((y+.044)/.0056)*(.83+.27*sin(y*1947))
    for s,centre,extent,_,height in CHIPS:
        if side!=s: continue
        bruise=bell((1000*y-centre)/extent)
        roll+=.001*height*bruise*(.65+.48*sin(y*1487+height))
    # Preserve the survey at the paint. The chipped face underneath it
    # breaks across several scallops, then turns in under surviving stone.
    mean=sum(abs(lip(side,y+offset)-core) for offset in (-.012,-.006,.003,.008,.013))/5
    step=.52*attrition+.16*sin(y*527)
    for f,d in ((.12,.02),(.31,.10),(.53,.27),(.70,.55),(.82,.87)):
        yield rim-side*roll*f,z0-d*roll*rng.uniform(.96,1.05)
    for i in range(1,11):
        q=i/10
        lower=loss+(mean-loss)*ease(0.,.26,q)
        chip=lower*max(0.,1.-q**(1.11+step))
        spread=(.00034+.025*loss)*rng.uniform(-1.,1.)
        if side>0:
            shelf=sum(height*bell((y+q*.008-start)/width)
                      for start,width,height in SHELVES)
            chip+=shelf*ease(0.,.21,q)*(1.-ease(.26,.47+.11*attrition,q))
            chip-=.0052*bell((y+.042+.015*q)/.008)*bell((q-.17)/.20)
        u=core+side*(chip-roll*(1.-q)+spread)
        h=(z0-roll)*(1-q)-q*(.008+lower*.20)+spread*.32
        yield u,h
    yield core,-.021
    yield core,base.BED_Z

def split_detail(b,skin):
    """Resolve the failed shoulder of the shallow split at ~.27 mm.
    Split the few rows that cross its core. Keep the original perimeter,
    stitching edge vertices into the surrounding polygons. Work on these
    bare faces only, well outside the protected paint support."""
    verts=np.asarray(b.v)
    ids=np.array([i for i,f in enumerate(b.f) if len(f)==4 and not b.material[i] and b.smooth[i]])
    cells=np.array([b.f[i] for i in ids])
    u,v,_=verts[cells].mean(axis=1).T
    path=np.array(sorted(skin.split))
    mid=np.interp(u,path[:,0],path[:,1])
    near=(abs(u-.028)<.036)&(abs(v-mid)<.0057)
    div=SPLIT_STEPS
    edge={}
    # Interpolate the surroundings, replacing only the low resolution
    # component of the scar, to avoid a second dip at the same place.
    def loss(x,y):
        return max(-.71,min(.205,float(skin.map[int((y-SOUTH)/PITCH),
                                                 int((x-WEST)/PITCH),0])-.73))
    def line(a,c):
        if (a,c) not in edge:
            x,y,z=b.v[a]
            dx,dy,dz=b.v[c]
            h0,h1=loss(x,y),loss(dx,dy)
            pts=[]
            for k in range(1,div):
                f=k/div
                rx=x+(dx-x)*f
                ry=y+(dy-y)*f
                delta=loss(rx,ry)-(h0+(h1-h0)*f)
                worn=.29+.71*min(1.,max(0.,(abs(rx+.037)-.024)/.043))
                rz=z+(dz-z)*f+.00109*worn*delta
                pts.append(b.vertex((rx,ry,min(.00015,max(-.00126,rz)))))
            edge[a,c]=pts
            edge[c,a]=pts[::-1]
        return [a,*edge[a,c],c]
    for i in ids[near]:
        a,c,d,e=b.f[i]
        west,east=line(a,e),line(c,d)
        grid=[line(p,q) for p,q in zip(west,east)]
        for j in range(div):
            for k in range(div):
                quad=(grid[j][k],grid[j][k+1],grid[j+1][k+1],grid[j+1][k])
                if j==0 and k==0: b.f[i]=quad
                else: b.face(quad,soft=True)
    for i in ids[(~near)&(abs(u-.028)<.040)&(abs(v-mid)<.012)]:
        f=b.f[i]
        ring=[]
        for j,p in enumerate(f):
            ring.append(p)
            ring.extend(edge.get((p,f[(j+1)%4]),()))
        b.f[i]=tuple(ring)

def slab(col,mats,side,skin):
    """One continuous pour. Spend the grid on the bare concrete, running
    back to a coarse profile after the surface relief tails off."""
    b=Batch()
    rng=random.Random(SEED+side)
    end=BOUNDS[side>0]
    table=apron_height(skin,side,np.random.default_rng(SEED+side))
    prev=None
    for y,top,wear in zip(ROWS,table.tolist(),irregular(415*side,.0074)):
        if not (-.166<y<.128):
            top=[top[0],top[-1]]
        jaw=rim_profile(side,y,rng,top[-1][2],wear)
        row=[b.vertex((end,y,base.BED_Z)),b.vertex((end,y,0.))]
        row.extend(b.vertex(p) for p in top)
        rim=len(row)-1
        row.extend(b.vertex((x,y,z)) for x,z in jaw)
        if prev:
            # The ribs and the narrow outer strip share the same perimeter.
            # Exclude vertical side normals from the broad, flat top faces.
            for i in (0,1):
                b.face((prev[i],prev[i+1],row[i+1],row[i]),reverse=side>0)
            if len(row)==len(prev):
                for i in range(2,rim):
                    b.face((prev[i],prev[i+1],row[i+1],row[i]),0,rim>3,side>0)
            else:
                # Both contours at this transition are in the load plane.
                b.face(prev[2:-17]+row[2:-17][::-1],reverse=side>0)
            for i in range(-18,0):
                b.face((prev[i],prev[i+1],row[i+1],row[i]),int(i>-18),i<-13,side>0)
        else: b.face(row,1,reverse=side<0)
        prev=row
    b.face(prev,1,reverse=side>0)
    if side<0: split_detail(b,skin)
    return b.join(col,'Pour_'+('east' if side>0 else 'west'),mats['slab'],mats['paste'])

def root_distance(y):
    return min(abs(y-(v-V)) for _,v,_ in base.ROOTS)

def seal(col,mats,side):
    """A torn bead left against either wall. The foot draws back below the
    crust, and widens sporadically where dust has settled over the heel."""
    rng=random.Random(SEED+53*side)
    b=Batch()
    prev=None
    buckle=irregular(420*side,.024)
    cracks=irregular(425*side,.0063)
    sidewall=irregular(427*side,.0047)
    # Surface wrinkles do not continue through the whole bead. A few
    # flattened lengths alternate with short ragged breaks in the crust.
    wrinkles=[irregular(side*(700+j),pitch)
              for j,pitch in enumerate((.0037,.0042,.0026,.0057,.0022,.0035))]
    for index,(y,bulge,split,edge) in enumerate(zip(ROWS,buckle,cracks,sidewall)):
        cut=sum(bell((y-where)/w) for s,where,w in UNDERCUTS if s==side)
        root=1-ease(.011,.042,root_distance(y))
        # Where the bead swelled and stuck to one side, separate it on the other.
        tear=(.86*bell((y+.069)/.0051)+.76*bell((y+.118)/.016)+.6*bell((y-.009)/.009)
              if side<0 else .76*bell((y+.098)/.006)+bell((y+.038)/.012))
        inner=.00271+.00045*bulge+.0022*root+cut*.0012+tear*.00252
        inner+=.00064*edge+rng.uniform(-.00023,.00023)
        top=-.00363-.00182*cut+.00093*bulge+.00032*split
        top-=.0014*tear+.00015*edge+rng.uniform(-.00009,.00011)
        # Away from the damaged section the intact, dressed seam
        # retains two shallower beads with little room for dirt.
        intact=ease(.114,.279,abs(y))
        top+=(-.00158+.00040*sin(y*18.73+.74*side)-top)*intact
        inner+=(-inner+.00073+.00047*cos(15.6*y+side))*intact
        # Pulled away from the shoulder in two places, with a thin,
        # buckled apron left behind where the tar adhered to the cut.
        drop=(.0022*bell((y+.024)/.011)+.0016*bell((y+.053)/.006)
              if side>0 else .0019*bell((y+.098)/.014))
        # Broken lengths of the outer arris have come free completely.
        # The exposed cheek of the remaining dressing has no straight arris.
        fail=(.94*bell((y+.029)/.006)+.87*bell((y-.009)/.008)+.55*bell((y+.056)/.0032)
              if side<0 else .85*bell((y+.017)/.009)+.59*bell((y+.061)/.012))
        top-=drop+.0041*fail
        inner+=.56*drop
        top+=(-.0125-top)*root
        # Interrupted tear, crumbly at the crown, with old material turning
        # under. Preserve the recess at the three tufts.
        crown=.00948+.00044*edge
        f=rng.uniform(-.00018,.00018)
        rise=.00009+.00041*split
        section=[(W*.5+.00062,top-.00052),(.0105,top+f),(crown,top+rise),
                 (.81*crown+.19*inner,top+rise+f*.37),
                 (.50*crown+.50*inner,top-.00014-f*.44-tear*.00034),
                 (.18*crown+.82*inner,top-.00038+f-tear*.00052),
                 (inner+.00036,top-.0008-tear*.00059),(inner,top-.00131-tear*.00106),
                 (inner+cut*.00193,top-.0028-tear*.00092),
                 (inner+cut*.00154+.00025,-.0171),(W*.5+.0006,-.018)]
        row=[]
        for j,(dx,z) in enumerate(section):
            if 0<j<7:
                buckle_z=.00062*wrinkles[j-1][index]+.00023*edge
                z+=(1.-root)*(1.-intact)*(.78+.19*bulge)*buckle_z
            if j in (0,1,2,3,10):
                depth=(1.-root)*(1.-intact)
                dx+=depth*(.00109*edge+.00069*split-.00094*fail)*(1.,.88,.65,.25,0,0,0,0,0,0,.7)[j]
                if j==0: z-=depth*(.00029+.00052*split)
            row.append(b.vertex((X+side*dx,y,z)))
        if prev:
            for i in range(len(row)):
                j=(i+1)%len(row)
                b.face((prev[i],prev[j],row[j],row[i]),soft=i<8,reverse=side>0)
        else: b.face(row,reverse=side<0)
        prev=row
    b.face(prev,reverse=side>0)
    return b.join(col,'Torn_bead_'+str(side),mats['seal'])

def fines(col,mats):
    rng=random.Random(SEED+98)
    b=Batch()
    prev=None
    for y in ROWS:
        row=[]
        for k in range(-10,11):
            dx=.0012*k
            # A tongue of silt has settled between the two old beads, leaving
            # small pools of tar visible above it. Exact seating at the roots.
            drift=(.0076*bell((y+.087+.002*k)/.029)+.0056*bell((y+.151)/.041)
                  +.0075*bell((y+.017-.00063*k)/.015)+.0037*bell((y-.122)/.015)
                  +.0049*bell((y+.049+.00058*k)/.007))
            height=.00052*sin(y*354+2*k)+.00032*cos(y*83)+rng.uniform(-.00041,.00041)
            height+=drift*(1.-.048*abs(k))
            # Compacted tongues against the two surviving lengths, with
            # intermittent binder showing through. Leave the root seats clear.
            if -.21<y<-.095:
                bank=(.00825*ease(-.196,-.147,y)*(1.-ease(-.114,-.096,y))
                      *(.82+.18*bell((dx-.003)/.008)))
                crest=(.00145*bell((y+.122-.42*dx)/.012)*bell((dx-.0034)/.016) +
                       .00104*bell((y+.148+.26*dx)/.014)*bell((dx+.004)/.013) +
                       .0022*bell((y+.111+.46*dx)/.0054)*bell((dx+.006)/.014))
                height=max(height,bank+crest+.44*(height-drift*(1.-.048*abs(k))))
            height*=ease(.009,.021,root_distance(y))
            row.append(b.vertex((X+dx,y,-.012+min(.0107,height))))
        row.extend((b.vertex((X+.012,y,base.BED_Z+.0007)),
                    b.vertex((X-.012,y,base.BED_Z+.0007))))
        if prev:
            for j in range(len(row)):
                k=(j+1)%len(row)
                b.face((prev[j],prev[k],row[k],row[j]),soft=j<20)
        else:
            b.face(row,reverse=True)
        prev=row
    b.face(prev)
    return b.join(col,'Compacted_fines',mats['bed'])

def mend_edge(d):
    a,b=base.tar_edges(d)
    q=max(abs(d)-HALF,0)
    wear=ease(0.,.070,q)
    shift=wear*(.032*sin(d*27)+.007*sin(d*174)+.0027*sin(612*d))
    taper=1.-.89*ease(.081, .215 if d<0 else .164, abs(d))
    mid=.5*(a+b)+shift
    return mid-.5*(b-a)*taper,mid+.5*(b-a)*taper

# Compression marks and scars belong in the surface. Paint these fields
# once in apron space, then pack them in the file as linear data.
# 200 micron texels. R material loss, G relative value, B tar, A polish..dust.
PITCH = .0002
NW,NH = 4096, 2432
WEST,SOUTH = -.328,-.266
ZERO = np.array((.73,.5,0.,.5),np.float32)

def clip01(w):
    return np.clip(w,0.,1.)

def field(rng,shape,px):
    """Small aperiodic value field, only evaluated over the scar being worked."""
    h,w=shape
    k=max(1,int(px))
    g=rng.random((h//k+2,w//k+2),dtype=np.float32)-.5
    if k==1: return g[:h,:w]
    ix=np.arange(w)//k
    fx=(np.arange(w,dtype=np.float32)%k)/k
    j=g[:,ix]*(1.-fx)+g[:,ix+1]*fx
    iy=np.arange(h)//k
    fy=(np.arange(h,dtype=np.float32)[:,None]%k)/k
    return j[iy,:]*(1.-fy)+j[iy+1,:]*fy

class Skin:
    def __init__(self):
        self.map=np.empty((NH,NW,4),'f')
        self.map[:]=ZERO
        self.x=WEST+(np.arange(NW,dtype=np.float32)+.5)*PITCH
        self.y=SOUTH+(np.arange(NH,dtype=np.float32)+.5)*PITCH
        self.rng=np.random.default_rng(SEED+310)
    def local(self,x,y,rx,ry):
        l,r=np.searchsorted(self.x,[x-rx,x+rx])
        b,t=np.searchsorted(self.y,[y-ry,y+ry])
        return self.map[b:t,l:r],self.x[None,l:r]-x,self.y[b:t,None]-y
    def carve(self,points,widths,polish=0.,weight=1.):
        # Nearest point on each segment. Max-combine at the kinks so each
        # fracture has a continuous fine core and a wider crumbled shoulder.
        x,y=zip(*points)
        xc,yc=.5*(min(x)+max(x)),.5*(min(y)+max(y))
        m,u,v=self.local(xc,yc,.5*(max(x)-min(x))+.006,.5*(max(y)-min(y))+.006)
        dist=np.full(m.shape[:2],8.,'f')
        for i,((a,b),(c,d)) in enumerate(zip(points,points[1:])):
            x0,x1=np.searchsorted(u[0],[min(a,c)-xc-.005,max(a,c)-xc+.005])
            y0,y1=np.searchsorted(v[:,0],[min(b,d)-yc-.005,max(b,d)-yc+.005])
            dx,dy=c-a,d-b
            ux,vy=u[0,x0:x1]-a+xc, v[y0:y1]-b+yc
            k=clip01((dx*ux+dy*vy)/max(dx*dx+dy*dy,1e-12))
            radius=widths[i]+(widths[i+1]-widths[i])*k
            r=np.hypot(ux-k*dx,vy-k*dy)/np.maximum(.000055,radius)
            old=dist[y0:y1,x0:x1]
            np.minimum(r,old,out=old)
        dist+=field(self.rng,dist.shape,3)*.6+field(self.rng,dist.shape,1)*.3
        core=clip01(1.21-dist)*weight
        wall=clip01(1.25-dist*.58)*weight
        powder=clip01(1.2-dist*.29)*weight
        m[:,:,0]-=.36*core+.25*wall
        m[:,:,1]-=.24*core+.15*wall
        m[:,:,3]+=.16*powder-.29*core
        if polish:
            half=clip01(.4+np.gradient(wall,axis=0)*polish*6)
            m[:,:,3]-=half*.54*powder
            m[:,:,1]+=half*.084*wall
    def pack(self):
        img=bpy.data.images.new(PREFIX+'Scar_fields',width=NW,height=NH,alpha=True,is_data=True)
        img.colorspace_settings.name='Non-Color'
        img.alpha_mode='CHANNEL_PACKED'
        np.clip(self.map,0.,1.,out=self.map)
        img.pixels.foreach_set(self.map.ravel())
        img.update()
        img.pack()
        return img

def mend(skin):
    # Not a second, almost coplanar polygon. The tar replaces the paste.
    # Both edges are inverse-mapped at <1/10 mm from the PAINT survey.
    grid=np.arange(-.218,.166,.00008)
    edge=np.array([mend_edge(d) for d in grid])
    c,s=cos(base.STRIPE_ANGLE),sin(base.STRIPE_ANGLE)
    for i in range(0,NH,128):
        m=skin.map[i:i+128,2010:]
        x=skin.x[None,2010:]
        y=skin.y[i:i+128,None]
        t,d=x*c+y*s,-x*s+y*c
        a,b=(np.interp(d,grid,v).astype('f') for v in edge.T)
        fend=np.minimum(d+.215,.164-d)
        r=np.minimum(np.minimum(t-a,b-t),fend)
        chips=field(skin.rng,r.shape,6)+field(skin.rng,r.shape,2)*.34
        r+=.0029*chips*clip01((abs(d)-HALF)/.015)
        m[:,:,2]=clip01(.50+r/.00028)
        joint=clip01(1.-abs(r)/.00125)
        m[:,:,1]-=.22*joint
        m[:,:,0]-=.25*joint
        m[:,:,3]+=.18*clip01(1.-abs(r)/.006)*(1.+chips)
    # Brittle hot-pour edges and a partial print in the tar. Rubbing
    # breaks the crust, making flecks of the mend itself visible again.
    m,u,v=skin.local(.27,.111,.106,.096)
    mask=m[:,:,2]
    pits=field(skin.rng,mask.shape,18)+field(skin.rng,mask.shape,4)*.71
    pressure=clip01(1.-np.abs(v+.39*u-.006+.007*pits)/.021)*mask
    dust=clip01(.34+pits*1.24)*pressure
    m[:,:,3]+=.4*dust-.19*pressure
    m[:,:,1]+=.31*dust-.098*pressure
    m[:,:,0]+=.14*dust
    for t,d,r in HOLES:
        a,b=xy(t,d)
        m,u,v=skin.local(a,b,2*r,2*r)
        k=np.hypot(u,v*1.1)/r+field(skin.rng,m.shape[:2],1)*.15
        lip=clip01(1.-abs(k-1.18)*3.5)
        hole=clip01((1.-k)*4.)
        m[:,:,0]+=.1*lip-.66*hole
        m[:,:,1]-=.3*hole
        m[:,:,3]-=.14*lip

def cracks(skin):
    rng=random.Random(SEED+311)
    def fault(p,q,h=.13):
        # Midpoint subdivision retains the long direction through fine kinks.
        x,y=p; dx,dy=q[0]-x,q[1]-y
        if hypot(dx,dy)<.0016: return [p,q]
        t=rng.uniform(.35,.65)
        shift=rng.uniform(-h,h)
        mid=(x+t*dx-shift*dy,y+t*dy+shift*dx)
        return fault(p,mid,h*.95)[:-1]+fault(mid,q,h*.95)
    paths=[]
    for i,(side,y,run,rise) in enumerate(CRACKS):
        x=lip(side,y)
        path=fault((x,y),(x+side*run,y+rise),.142)
        paths.append(path)
        if i==0: skin.split=path
        wid=(.00074,.00104,.0011,.00155,.00063)[i]
        widths=[wid*(1-j/len(path))**.72*rng.uniform(.5,1.2) for j in range(len(path))]
        skin.carve(path,widths,weight=(.76,1.,1.,1.,.59)[i])
        if i<N_FORKS:
            a,b=path[int(rng.uniform(.18,.37)*len(path))]
            branch=fault((a,b),(a+side*run*rng.uniform(.18,.36),b+(.053,-.063,.049,.017)[i]),.182)
            if i==0: fork=branch
            skin.carve(branch,[wid*.6*(1-j/len(branch))**.85 for j in range(len(branch))],
                       polish=side,weight=.86)

    skin.paths=paths+[fork]

def fretting(skin):
    """The thin rind of paste has come free at a few tight corners.
    Longer slivers split off near the middle. Fine silt fills one end."""
    rng=np.random.default_rng(SEED+355)
    path=np.array(sorted(skin.split))
    for a,size,depth in SPURS:
        x,r=a*.001,size*.001
        y=np.interp(x,path[:,0],path[:,1])
        m,u,v=skin.local(x,y,2.5*r,2.1*r)
        shape=m.shape[:2]
        grit=field(rng,shape,1)+1.07*field(rng,shape,4)
        p=u/r
        q=(v-rng.uniform(-.17,.5)*u)/r
        # Angular spall with an oblique spine still adhering to one side.
        outside=np.maximum(abs(q+.24),np.maximum(p-.77*q,-.57*p+.3*q))
        patch=clip01(4.*(1.-outside+.27*grit))
        split=clip01((.83-abs(q-.4*p+.4)+.43*grit)*2.)
        loss=depth*patch*(.21+.34*split+.29*grit)
        m[:,:,0]-=loss
        m[:,:,1]-=.49*loss
        m[:,:,3]+=patch*(.22*split-.13*grit)
    # The two hairline splits rejoin the failure, leaving a ragged shell.
    for points in (((.010,-.092),(.0113,-.0942),(.013,-.095),(.015,-.094),
                    (.017,-.0943),(.0198,-.0926),(.0208,-.0907),(.0235,-.0865)),
                   ((.034,-.087),(.0363,-.0911),(.0388,-.0917),(.0407,-.0929),
                    (.041,-.0924),(.0446,-.0915),(.046,-.089),(.049,-.0864))):
        skin.carve(points,[.00033,.00027,.00014,.0003,.00019,.00016,.00024,.00037],weight=.42)

def depressions(skin):
    # Paste blisters leave a raised, sometimes missing brim. Pockets are
    # angular and interrupted, with material bridging the split.
    for typ,sites in enumerate((BLISTERS,POCKETS,FILLS,HOLLOWS)):
        for x,y,r in sites:
            m,u,v=skin.local(x,y,r*1.56,r*1.52)
            n=field(skin.rng,m.shape[:2],max(2,r*1060))
            serration=n+.44*field(skin.rng,n.shape,3)+.23*field(skin.rng,n.shape,1)
            k=np.hypot(u+.15*v,v*skin.rng.uniform(1.02,1.64))/r+serration*(.18 if not typ else .41)
            rim=clip01(1.-4.6*abs(k-1.04))
            hollow=clip01((1.-k)*3.)
            if typ==0:
                m[:,:,0]+=.12*rim-.46*hollow
                m[:,:,1]-=.25*hollow
                m[:,:,3]+=.17*rim+.07*hollow
            elif typ==1:
                median=clip01(abs(.28*u-v+serration*r*.25)/r*8.)
                m[:,:,0]-=.46*hollow*median
                m[:,:,1]-=.25*hollow*median
                m[:,:,3]+=.12*rim
            elif typ==2:
                m[:,:,3]+=.29*hollow
                m[:,:,1]+=.04*hollow-.128*rim
                m[:,:,0]-=.087*rim
            else:
                pressure=clip01(.72+serration*1.6)
                m[:,:,0]+=.026*rim*pressure-.068*hollow*(.77+serration)
                m[:,:,3]+=.31*rim+.14*hollow
                m[:,:,1]-=.082*hollow

def traces(skin):
    # Heel of a worn rubber sole, turning on dust. The ribs don't all print.
    for x,y,a in SCUFFS:
        m,u,v=skin.local(x,y,.071,.050)
        p=u*cos(a)+v*sin(a)
        q=-u*sin(a)+v*cos(a)+8*p*p
        n=field(skin.rng,p.shape,10)+.72*field(skin.rng,p.shape,2)
        r=np.hypot(p/.057,q/.015)
        tip=clip01((1.-r)*2.+.24*n)
        mark=tip*clip01(.54+.29*np.cos(q*1372)+n)
        m[:,:,3]-=.435*mark
        m[:,:,1]-=.219*mark
    toe_print(skin)
    for i,y in enumerate(BROOM):
        m,u,v=skin.local(-.074,y,.19,.032)
        n=field(skin.rng,m.shape[:2],17)
        track=v-.119*u+.34*u**2+.00014*np.sin(177*u+y*246)
        k=clip01(1.-abs(track)/(.00043+i*.00006))*clip01(.91-(u/.18)**2+.78*n)
        m[:,:,0]-=.102*k
        m[:,:,1]-=.06*k
        m[:,:,3]+=.18*k
    wind=base.WIND_UV[1]/base.WIND_UV[0]
    for i,(x,y) in enumerate(TAILS):
        size=(.023,.032,.024)[i]
        m,u,v=skin.local(x,y,size,.007)
        f=clip01(u/size)
        n=field(skin.rng,m.shape[:2],4)
        tail=(clip01(1.-abs(v-u*wind)/(.0025-.0018*f)+n*.36)*
                clip01((1.-f)*2.)*clip01(1.+u/.001))
        m[:,:,3]+=.45*tail
        m[:,:,1]+=.095*tail
        m[:,:,0]+=.13*tail

def toe_print(skin):
    """An almost effaced sole in the dry silt. Local patches of fine
    powder survive against the paint and in the marks in the cement."""
    x,y,a=SCUFFS[1]
    rng=np.random.default_rng(SEED+575)
    m,u,v=skin.local(x,y,.094,.058)
    p=u*cos(a)+v*sin(a)
    q=-u*sin(a)+v*cos(a)+3.7*p*p
    rough=field(rng,p.shape,28)+.62*field(rng,p.shape,8)
    fleck=field(rng,p.shape,3)+.76*field(rng,p.shape,1)
    lift=clip01(.72-(p/.063)**2+.76*rough+.24*fleck)
    scuff=np.zeros_like(p)
    for s,r in TREAD:
        dist=abs(q-s*.001+.00071*rough+.00044*fleck)/(r*.001)
        np.maximum(scuff,clip01(1.4-dist)*lift,out=scuff)
    m[:,:,1]-=.30*scuff
    m[:,:,0]-=.079*scuff
    m[:,:,3]+=.40*scuff
    edge=clip01(1.-abs(q-.013)/.005+.43*rough)
    dust=edge*clip01(.8-((p-.007)/.048)**2+rough+fleck)
    m[:,:,3]+=.43*dust
    m[:,:,1]+=.128*dust
    m[:,:,0]+=.063*dust

def patina(skin):
    """Fine silty deposits stopping against the stripe's windward edge,
    plus isolated exposed darker sections of stone in the paste. Flush."""
    rng=np.random.default_rng(SEED+329)
    m,u,v=skin.local(0.,0.,.315,.214)
    d=abs(-u*sin(base.STRIPE_ANGLE)+v*cos(base.STRIPE_ANGLE))-HALF
    disturbance=field(rng,d.shape,87)+.57*field(rng,d.shape,23)+.29*field(rng,d.shape,6)
    film=clip01(1.05-abs(d-.001)/.022)
    # The inner deposit has compacted into the old finish. A looser deposit
    # in the lee trails into the concrete. Both are intermittent.
    band=clip01(.94-abs(d+.0001+.0018*disturbance)/.0045)
    mask=clip01(.58+1.76*disturbance+.41*field(rng,d.shape,3))
    dust=mask*film*clip01((.31-abs(u))/.052)
    m[:,:,1]+=dust*(.071-.276*band)
    m[:,:,3]+=.314*dust
    m[:,:,0]+=.103*dust*(.7+.28*field(rng,d.shape,2))
    for x,y,scale,num in DEPOSITS:
        for j in range(num):
            a,b=rng.normal((x,y),(scale,scale*.52))
            size=rng.uniform(.00048,.0035)*(rng.random()**2+.23)
            m,u,v=skin.local(a,b,1.65*size,1.65*size)
            v=v+rng.uniform(-.75,.73)*u
            k=np.hypot(u,v*rng.uniform(1.,2.15))/size
            contour=field(rng,k.shape,3)+.56*field(rng,k.shape,1)
            k+=.42*contour
            roll=clip01((1.16-k)*3.)
            border=clip01(1.-5*abs(k-1.11))
            # The shoe has compacted powder into the outermost chips.
            if x<-.08 and y<0:
                roll*=.36
                border*=.56
            if rng.random()<.22:
                # Splinters pulled away whole
                m[:,:,1]-=roll*.297
                m[:,:,0]-=.33*roll
                m[:,:,3]+=.14*border
            else:
                # Weathered feldspar and darker inclusions ground flush
                m[:,:,1]+=rng.choice((-.22,-.20,.22,.27))*roll-.134*border
                m[:,:,0]+=roll*.061-.08*border
                m[:,:,3]-=.177*roll

def compressed_silt(skin):
    """At the toe of the stripe, only the protected bits of compacted
    powder have survived. All relief is in the bump within the guard."""
    rng=np.random.default_rng(SEED+511)
    c,s=cos(base.STRIPE_ANGLE),sin(base.STRIPE_ANGLE)
    for t,d,a,b in SILT_MARKS:
        x,y=xy(t,d)
        m,u,v=skin.local(x,y,1.4*a,1.55*b+a*.32)
        p=u*c+v*s
        q=-u*s+v*c+.074*p
        coarse=field(rng,p.shape,15)
        grains=field(rng,p.shape,4)+.6*field(rng,p.shape,1)
        r=np.hypot(p/a,q/b+.61*coarse)
        edge=clip01((1.-r+.22*grains+.26*coarse)*3.3)
        film=edge*clip01(.86+1.1*coarse+.78*grains)
        rim=clip01(1.-abs(r-1.+.32*grains)*4.)
        seed=clip01((grains-.16)*5.)*edge
        m[:,:,0]+=.133*film-.32*seed-.072*rim
        m[:,:,1]+=.18*film-.49*seed-.145*rim
        m[:,:,3]+=.34*film-.18*seed


def plugged_end(skin):
    # The nearest split has been scuffed full of fines. Keep a few edges
    # legible between blocks of smoothed dust instead of a continuous groove.
    m,x,y=skin.local(-.047,-.194,.134,.069)
    texture=field(skin.rng,m.shape[:2],68)
    press=clip01(.78+texture+.22*field(skin.rng,texture.shape,8))
    press*=clip01((.12-abs(x))/.025)*clip01((.066-abs(y))/.023)
    mark=press*clip01((.724-m[:,:,0])*26.)
    m[:,:,0]+=(.724-m[:,:,0])*mark*.88
    m[:,:,3]+=.21*mark
    m[:,:,1]+=.084*mark

# Shallow failures measured at the joint lip. Width along and across the
# seam in mm, then projection of the broken corner. Only the rolled face
# loses material in the stripe guard.
CHIPS=((-1,-79,7.1,9.8,1.9),(-1,-65.1,5.6,12.,2.35),
       (-1,-51.5,9.2,5.7,1.5),(-1,-12.,6.4,6.4,.58),
       (1,-32.5,12.1,5.8,1.82),(1,8.,10.,9.4,1.5))

def margin_loss(skin):
    rng=np.random.default_rng(SEED+758)
    for side,py,half,run,_ in CHIPS:
        b=py*.001
        a=lip(side,b)
        m,u,v=skin.local(a,b,(run+11)*.001,(half+6)*.001)
        # Use the actual cambered arris, so the paste loss turns where it turns.
        step=np.array([lip(side,y+b) for y in v[:,0]])[:,None]-a
        t=side*(u-step)*1000/run
        d=v*1000/half
        grit=field(rng,m.shape[:2],5)+field(rng,m.shape[:2],2)*.52
        cutoff=np.maximum(abs(d+.14*t),.87*t+.28*np.abs(d-.16))
        nick=clip01((.9-cutoff+.32*grit)*5)*clip01((t+.58)*3)
        broken=clip01((1.-t)*.91+.87*grit)
        crack=clip01(1.-abs(cutoff-.88+.096*grit)*7.)*clip01((t+.15)*8.)
        m[:,:,0]-=nick*(.11+.37*broken)+.16*crack
        m[:,:,1]+=nick*(.23*grit-.083)-.183*crack
        m[:,:,3]+=nick*(.4-.29*broken)
    # A thin, battered ledge of paste remains on the unpainted shoulder.
    # Silt clings to it in islands and is scoured off the exposed ridge.
    for side in SIDE:
        m,u,v=skin.local(X,0.,.085,.14)
        lip_x=np.array([lip(side,y) for y in v[:,0]])[:,None]-X
        t=side*(u-lip_x)
        chunks=field(rng,m.shape[:2],26)+field(rng,m.shape[:2],4)*.68
        cover=clip01(1.1-abs(t-.001+.0029*chunks)/.013)*clip01(.6+chunks)
        cover*=clip01((.14-abs(v))/.035)
        m[:,:,3]+=.51*cover
        m[:,:,1]+=cover*(.17*chunks-.079)
        m[:,:,0]-=.14*cover

def splinters(skin,paths):
    """Rupture branches, starting on real kinks in the main fractures.
    Open only short lengths to the full width where paste has detached."""
    rng=random.Random(SEED+332)
    # A crushed shoulder on two fronts. Widen by less than a coarse stone.
    for i,j,count,r in ((0,13,12,.0021),(0,58,7,.0018),(2,40,23,.00236)):
        short=paths[i][j:j+count]
        skin.carve(short,[r*(.1+.9*sin(pi*k/(count-1)))*rng.uniform(.66,1.17)
                          for k in range(count)],weight=.35)
    for index,(path,n) in enumerate(zip(paths,(10,5,7,4,1,8))):
        # First five are long cracks. The sixth curve is the fork in the
        # foreground nearest the lifted paint, more exposed than the rest.
        picks=sorted(rng.sample(range(2,int(len(path)*(.46 if index==0 else .96))),n))
        for k,i in enumerate(picks):
            x,y=path[i]
            u,v=path[i-2]
            theta=np.arctan2(y-v,x-u)+rng.choice((-1.,1.))*rng.uniform(.4,1.62)
            length=rng.uniform(.005,.024) if index!=5 else rng.uniform(.003,.014)
            r=rng.uniform(.00014,.00049)
            pts=[(x,y)]
            widths=[r]
            steps=round(length/.0011)
            drift=rng.uniform(-.09,.092)
            for j in range(steps):
                q=(j+1)/steps
                theta+=rng.uniform(-.52,.52)+drift
                a=theta+rng.uniform(-.46,.46)
                step=rng.uniform(.00061,.0016)
                x+=cos(a)*step
                y+=sin(a)*step
                pts.append((x,y))
                widths.append(r*(1.17-q)**.63*rng.uniform(.43,1.21))
            skin.carve(pts,widths,weight=rng.uniform(.38,.81))
    # The larger pieces have been pressed back into the soft end of the
    # crack by a tyre. A few islands bridge the shadow at the very bottom.
    rng=np.random.default_rng(SEED+377)
    for x,y,a,b in ((.059,-.083,.005,.004),(.028,-.085,.008,.004),
                    (.006,-.096,.003,.007),(.035,-.065,.005,.008),(-.097,.099,.018,.012)):
        m,u,v=skin.local(x,y,a*1.4,b*1.34)
        clods=field(rng,m.shape[:2],6)+.47*field(rng,m.shape[:2],1)
        overlap=clip01(1.3-np.hypot(u/a,v/b))*clip01(.83+1.46*clods)
        fill=overlap*clip01((.74-m[:,:,0])*6)
        m[:,:,0]+=(.78-m[:,:,0])*.82*fill
        m[:,:,1]+=(.57-m[:,:,1])*.94*fill
        m[:,:,3]+=.52*fill

def crushed_aggregate(skin):
    """Shorn flush by traffic. Large angular fragments under the remaining
    film, ragged lines of missing paste and a few blisters robbed of a side.
    Fracture rims are darker on one face. Half widths in mm."""
    rng=np.random.default_rng(SEED+661)
    # Only where an edge has been rubbed away, with gaps of untouched slurry.
    for x,y,w,h,num in ((-11,-72,12,6,43),(28,-62,14,6,52),
                        (52,-74,7,13,41),(19,-94,25,6,15),
                        (-76,-88,9,7,34),(-63,-95,13,4,17),
                        (-96,53,19,7,22),(130,28,24,33,52)):
        for i in range(num):
            a,b=rng.normal((x,y),(w,h))
            r=(.48+2.38*rng.random()**2)*.001
            m,u,v=skin.local(a*.001,b*.001,r*1.82,r*1.82)
            theta=rng.uniform(-pi,pi)
            p=(u*cos(theta)+v*sin(theta))/r
            q=(v*cos(theta)-u*sin(theta))/r*rng.uniform(1.,2.6)
            tooth=field(rng,m.shape[:2],2)
            cut=np.maximum(abs(p+.17*q),np.maximum(q-.23*p,-.81*q-.48*p))
            k=np.maximum(cut,np.maximum(.63*q-.8*p,.72*p-.69*q))
            k+=.16*tooth
            island=clip01((1.-k)*5.)
            shoulder=clip01(1.-abs(k-1.08)*3.8)*clip01(.63-.52*p+.86*tooth)
            # Pale freshly-split stone, smoky basalt or darker empty socket.
            value=rng.choice((.31,.23,.12,-.18,-.24))
            flat=rng.random()>.19
            z=(.046+.035*value if flat else -.25)
            m[:,:,0]+=island*(z+.047*q)-.183*shoulder
            m[:,:,1]+=island*(value if flat else -.277)-.21*shoulder
            m[:,:,3]+=(.25 if not flat else -.29)*island+.29*shoulder
    # Paste fines left in strings by the original brush. The cuts turn
    # together, split around a stone, then disappear in the wheel polish.
    m,u,v=skin.local(-.012,-.080,.13,.050)
    tooth=field(rng,m.shape[:2],14)+field(rng,m.shape[:2],3)*.51
    warp=.19*u+.86*u*u+.00077*tooth
    for a,q,r in ((-.061,.008,.00039),(-.044,.0095,.00023),(-.072,.0052,.00057),
                  (.043,.005,.00029),(.029,.006,.00047),(.044,.012,.00035),
                  (.027,.0126,.00032),(.018,-.026,.0006),(.033,-.021,.00023)):
        span=rng.uniform(.017,.054)
        stroke=clip01(1.-abs(v-warp-q)/r)*clip01(1.-((u-a)/span)**2+.64*tooth)
        stroke*=clip01(.83+1.63*tooth)
        m[:,:,0]-=.118*stroke
        m[:,:,1]-=.19*stroke
        m[:,:,3]+=.19*stroke


def pressure_crust(skin):
    """Silt sheltered at the foot of the white line, then pushed diagonally
    across the grain by a turning shoe. Break the thin skin where it dries."""
    rng=np.random.default_rng(SEED+660)
    m,u,v=skin.local(-.046,-.077,.093,.046)
    coarse=field(rng,m.shape[:2],37)
    chip=field(rng,m.shape[:2],8)
    grit=field(rng,m.shape[:2],2)
    n=coarse+.44*chip+.38*grit
    edge=-u*sin(base.STRIPE_ANGLE)+v*cos(base.STRIPE_ANGLE)-.0168
    foot=clip01((-.0005-edge)/.006)*clip01((.033+edge)/.015)
    reach=clip01(1.-(u/.061)**2)
    mask=foot*reach*clip01(.63+n*1.83)
    q=v-.254*u-.74*u**2+.0038*coarse+.0014*chip
    fold=clip01(1.-abs(q+.004)/.009+.38*n)
    cover=mask*(.68+fold)
    m[:,:,3]+=.57*cover
    m[:,:,1]+=(.147+.13*chip+.36*grit)*cover
    m[:,:,0]+=(.13+.035*chip+.18*grit)*cover
    # A few polished lines survive in the dust without becoming a tread pattern.
    for offset,width in ((.0009,.00072),(-.00067,.00053),(-.0029,.00086),(-.0063,.00193)):
        line=clip01(1.-abs(q-offset+.00034*grit)/width)
        press=line*clip01(.78+.87*n)*reach*foot
        m[:,:,3]-=.61*press
        m[:,:,1]-=.179*press
        m[:,:,0]-=.169*press
    # A broken rim around one pinprick and compacted sand in the deeper cup.
    for x,y,a,b in ((-.0071,-.075,.0031,.0022),(.0209,-.102,.003,.0023)):
        m,u,v=skin.local(x,y,a*2.2,b*2.5)
        q=u/a
        t=v/b
        grit=field(rng,m.shape[:2],2)+.48*field(rng,m.shape[:2],1)
        pocket=clip01(4.2*(1.-np.hypot(q,t)+.36*grit))
        broken=clip01(.94+.8*q-.58*t+grit)*pocket
        if x<0:
            # Leave a little gap right through the brim of the blister.
            valley=clip01(1.-np.hypot((q+.5)*.8,(t+.34*q-.2)*2.1)+grit*.33)
            m[:,:,0]+=.245*broken-.22*valley
            m[:,:,1]+=.26*broken-.17*valley
        else:
            m[:,:,0]+=.41*broken+.03*pocket
            m[:,:,1]+=(.29+.22*grit)*broken+.039*pocket
        m[:,:,3]+=.41*broken


def old_shoulder(skin):
    """Weathered paste at one transverse break. The tread has carried
    debris into its centre. A narrowed return meets the next settlement."""
    rng=np.random.default_rng(SEED+333)
    pts=((-142,73),(-140,81),(-148,95),(-144,116),(-153,129),(-163,134),
         (-168,154),(-164,164),(-167,173),(-175,183),(-179,194),(-189,209))
    for stations,width in ((pts,.00132),(((-144,116),(-120,131),(-103,132),
            (-91,140),(-85,151),(-72,157),(-66,177)),.00093)):
        vertices=[(stations[0][0]*.001,stations[0][1]*.001)]
        widths=[width]
        for (a,b),(c,d) in zip(stations,stations[1:]):
            n=round(hypot(c-a,d-b)/2.1)
            for j in range(n):
                f=(j+1)/n
                skew=sin(f*pi)*rng.uniform(-.12,.12)
                vertices.append(((a+(c-a)*f+(d-b)*skew)*.001,(b+(d-b)*f-(c-a)*skew)*.001))
                widths.append(width*rng.uniform(.55,1.34))
        skin.carve(vertices,widths,weight=.31)
    path=np.array(sorted(skin.paths[2]))
    m,u,v=skin.local(-.067,.099,.14,.038)
    y=np.interp(u-.067,path[:,0],path[:,1])
    grit=field(rng,m.shape[:2],6)+.45*field(rng,m.shape[:2],2)
    paste=field(rng,m.shape[:2],94)+.49*field(rng,m.shape[:2],28)
    d=v+.099-y
    reach=clip01((.136-abs(u))/.023)
    core=clip01((.006-abs(d))/.004)*reach
    plug=core*clip01(1.47*paste+.54+grit*.42)
    m[:,:,0]+=(.742-m[:,:,0])*plug
    m[:,:,1]+=(.57-m[:,:,1])*plug
    scar=clip01((.008-abs(d+.0017+.009*paste))/.007+.82*grit)
    torn=reach*scar*clip01(.18-1.53*paste+grit)*clip01((.028-abs(d))/.011)
    m[:,:,0]-=torn*(.15+.24*grit)
    m[:,:,1]-=torn*.25
    m[:,:,3]+=torn*.39+plug*.22


def heel_drag(skin):
    """A sideways smear through the end of the split. Dust stays tamped
    down inside the fracture. Across the sound paste it is much thinner."""
    rng=np.random.default_rng(SEED+557)
    m,u,v=skin.local(-.002,-.098,.032,.017)
    silt=field(rng,m.shape[:2],16)+.56*field(rng,m.shape[:2],5)
    grit=field(rng,m.shape[:2],2)
    p=u*1000
    q=(v-.39*u+2.34*u*u)*1000+.87*silt+.31*grit
    band=clip01(1.35-np.hypot(p/20.,q/6.))
    ridge=clip01(1.-abs(q+2.)/1.65+.5*silt)
    frac=clip01(.78+1.21*silt+.64*grit)
    smear=band*frac
    trough=clip01((.73-m[:,:,0])*6.)
    dust=smear*trough
    m[:,:,0]+=(.76-m[:,:,0])*dust*.94
    m[:,:,1]+=(.61-m[:,:,1])*dust*.95
    m[:,:,3]+=smear*.38
    m[:,:,0]+=smear*(.076*ridge+.055*grit)
    m[:,:,1]+=smear*(.077*ridge+.087*grit)
    # Slight slip in the compressed film, leaving a combed lip on one side.
    for shift,w in ((-2.6,.54),(-1.2,.24),(1.4,.81),(2.3,.29),(5.7,.38)):
        track=clip01(1.-abs(q-shift)/w)*band*clip01(.64-1.3*silt+grit)
        m[:,:,1]-=.24*track
        m[:,:,0]-=.136*track
        m[:,:,3]-=.49*track



def wear():
    skin=Skin()
    depressions(skin)
    traces(skin)
    cracks(skin)
    patina(skin)
    compressed_silt(skin)
    plugged_end(skin)
    mend(skin)
    fretting(skin)
    splinters(skin,skin.paths)
    margin_loss(skin)
    crushed_aggregate(skin)
    pressure_crust(skin)
    old_shoulder(skin)
    heel_drag(skin)
    # Close any edge of a stroke before the texture's constant extension.
    for rim in (skin.map,skin.map[::-1],skin.map.transpose(1,0,2),skin.map.transpose(1,0,2)[::-1]):
        rim[:24]=ZERO+(rim[:24]-ZERO)*np.linspace(0,1,24)[:,None,None]
    return skin


def receiver(objs):
    """Build-only local intersections. Seat each fragment on its actual face.
    Only the slab and bedding owned by this package ever enter the query."""
    from mathutils.bvhtree import BVHTree
    pieces=[]
    for ob in objs:
        me=ob.data
        me.calc_loop_triangles()
        verts=np.empty(3*len(me.vertices),'f')
        faces=np.empty(3*len(me.loop_triangles),np.int32)
        me.vertices.foreach_get('co',verts)
        me.loop_triangles.foreach_get('vertices',faces)
        pieces.append(BVHTree.FromPolygons(verts.reshape(-1,3).tolist(),
                                        faces.reshape(-1,3).tolist(),all_triangles=True))
    def top(x,y):
        h=base.BED_Z
        for item in pieces:
            p=item.ray_cast((x,y,.003),(0.,0.,-1.))[0]
            if p: h=max(h,p.z)
        return h
    return top

def mica(b,rng,x,y,base_z,r,h,m):
    """Only the chipped corner shows above the binder."""
    n=rng.randint(5,8)
    tip=(rng.uniform(-.2,.26),rng.uniform(-.18,.25))
    a=rng.random()*2*pi
    ca,sa=cos(a),sin(a)
    width=rng.uniform(.36,.96)
    coords=[]
    for i in range(n):
        t=(i+rng.uniform(-.31,.31))*2*pi/n
        rho=r*rng.uniform(.62,1.16)
        u=rho*cos(t)
        v=width*rho*sin(t)
        coords.append((ca*u-sa*v,sa*u+ca*v))
    bottom=[]
    top=[]
    for u,v in coords:
        k=rng.uniform(.32,.83)
        bottom.append(b.vertex((x+u,y+v,base_z-h*.53-.000033)))
        top.append(b.vertex((x+k*u+tip[0]*r,y+k*v+tip[1]*r,base_z+h*rng.uniform(.28,.92))))
    peak=b.vertex((x+tip[0]*r,y+tip[1]*r,base_z+h))
    for i in range(n):
        b.face((bottom[i-1],bottom[i],top[i],top[i-1]),m)
        b.face((top[i-1],top[i],peak),m)
    b.face(bottom,m,reverse=True)

def fines_scatter(col,mats,surface):
    # An exposed seam of crushed aggregate, then a few much shallower
    # high points rubbed through the paste. Leave the flake and its lee empty.
    rng=random.Random(SEED+78)
    bank=Batch()
    for i in range(N_BANK):
        y=rng.gauss(rng.choice((-.108,-.099,-.081,-.077,-.067,-.034,-.029,.013)),.0061)
        l,u=base.joint_edges(y+V)
        f=rng.betavariate(.74,.57)
        x=(l+.00054)*(1-f)+(u-.00054)*f
        r=rng.uniform(.00019,.00086)
        h=r*rng.uniform(.32,.86)
        z=surface(x,y)
        if z+h>-.00006: z=-.00006-h
        first=len(bank.v)
        mica(bank,rng,x,y,z,r,h,rng.choice((0,0,1,2,2,3)))
        # On a sharp ridge the centre ray can sit above the whole footprint.
        # Settle the grain until at least one corner also catches the shelf.
        points=bank.v[first:]
        drop=min(w-surface(u,v) for u,v,w in points)
        if drop>0:
            for j,(u,v,w) in enumerate(points):
                bank.v[first+j]=u,v,w-drop-.000012
    bank.join(col,'Packed_grit',mats['bed'],mats['clast'],mats['gneiss'],mats['quartz'])
    grit=Batch()
    for x,y,count,spread in DRIFTS:
        # A taper left by the breeze at one of the small lips.
        for i in range(count):
            u=x+rng.gauss(0.,spread)
            v=y+.061*(u-x)+rng.gauss(0.,.37*spread)
            r=rng.uniform(.00015,.00051)
            if abs(td(u,v)[1])<SAFE+.001: continue
            if -.094<u<.004 and v<0: continue
            l,h=base.joint_edges(V+v)
            if l-.00062<u<h+.00062: continue
            z=surface(u,v)
            if z<-.001: continue
            height=rng.uniform(.17,.71)*r
            if u<-.118 and v>0: height*=.36
            if u<.036 and v<0.:
                height*=.11+.77*bell((u-.026)/.0037)+.35*bell((v+.081)/.0012)
            mica(grit,rng,u,v,z,r,height,rng.choice((0,0,0,1,2,2,3)))
    # Thin remnants in the troughs under the scuffed outside of the heel.
    rng=random.Random(SEED+739)
    for ax,ay,n,spread in ((-20.,-77.4,14,1.66),
                           (-19.4,-82.5,9,.91),(-18.3,-86.2,4,1.16)):
        for j in range(n):
            x,y=ax+rng.gauss(0.,spread),ay+rng.gauss(0.,spread*.61)
            r=rng.uniform(.17,.54) if j else .91
            if abs(td(x*.001,y*.001)[1])<SAFE+.002: continue
            h=r*rng.uniform(.08,.19)
            z=surface(.001*x,.001*y)
            start=len(grit.v)
            mica(grit,rng,.001*x,.001*y,z-.00012*h,r*.001,h*.001,rng.choice((0,0,1,2,2,3)))
            bottom=min(w-surface(u,v) for u,v,w in grit.v[start:])
            if bottom>-.000018:
                for k in range(start,len(grit.v)):
                    u,v,w=grit.v[k]
                    grit.v[k]=u,v,w-bottom-.000018
    grit.join(col,'Silt',mats['bed'],mats['quartz'],mats['clast'],mats['gneiss'])


def clast(batch,rng,p,r,h,slot,flat=False,edge=0):
    """Cleaved and embedded stone. Shear the top away from the buried foot,
    break the perimeter once and slightly round the exposed arrises."""
    x,y,z=p
    ang=rng.uniform(-pi,pi)
    ca,sa=cos(ang),sin(ang)
    n=rng.randint(6,10)
    width=rng.uniform(.44,.88)
    shear=rng.uniform(-.26,.26)
    corners=[]
    for i in range(n):
        t=(i+rng.uniform(-.29,.29))*2*pi/n
        rho=rng.uniform(.61,1.17)
        corners.append((rho*cos(t),rho*sin(t)*width))
    # Clip each corner independently, preserving the occasional fresh break.
    rr=random.Random(rng.randrange(1<<25))
    bevel=[]
    for i,(u,v) in enumerate(corners):
        for j in (-1,1):
            a,b=corners[(i+j)%len(corners)]
            t=rr.uniform(.045,.23)
            bevel.append((u+(a-u)*t,v+(b-v)*t))
    corners=bevel
    n=len(bevel)
    rings=([(.72,-1.24),(1.,.07),(.86,.60),(.76,.80),(.46,.925)] if flat else
           [(.75,-1.2),(1.,0.),(.76,.49),(.54,.78),(.31,.926)])
    if edge: h=min(h,max(.00004,(-z-.000081)*.92))
    prior=None
    for i,(size,level) in enumerate(rings):
        row=[]
        for u,v in corners:
            scale=size*rng.uniform(.942,1.058)
            a=r*(u*scale+level*shear)
            b=r*(v*scale+level*.09)
            k=rng.uniform(-.06,.03) if flat else rng.uniform(-.096,.05)
            top=min(z+h*(level+k+.135*u),.00233)
            if edge: top=min(-.000095,top)
            row.append(batch.vertex((x+a*ca-b*sa,y+a*sa+b*ca,top)))
        if prior:
            if edge and i==1 and h>.00142:
                # The end of a split stone can be seen below the wider cap.
                # Fracture across the thickness, revealing a smaller facet
                # where the side has lost a wedge, then roll the shoulder.
                theta=rr.random()*2*pi
                bottom=prior
                for amount,bulge in ((.42,.084),(.83,.043)):
                    ridge=[]
                    for j,(a,b) in enumerate(zip(bottom,row)):
                        u,v,w=batch.v[a]
                        c,d,e=batch.v[b]
                        step=amount+rr.uniform(-.086,.086)
                        flare=bulge+rr.uniform(-.043,.04)
                        flare-=.22*max(0.,cos(theta+j*2*pi/n))**3*(1.-step*.7)
                        dx=u+(c-u)*step-x
                        dy=v+(d-v)*step-y
                        ridge.append(batch.vertex((x+dx*(1.+flare),y+dy*(1.+flare),w+(e-w)*step)))
                    for j in range(n):
                        batch.face((prior[j-1],prior[j],ridge[j],ridge[j-1]),slot,soft=j%3==0)
                    prior=ridge
            for j in range(n):
                a,b=prior[j-1],prior[j]
                c,d=row[j],row[j-1]
                if rng.random()<.53:
                    batch.face((a,b,c),slot,soft=(j%2 and i==3))
                    batch.face((a,c,d),slot,soft=(j%2 and i==3))
                else:
                    batch.face((a,b,c,d),slot,soft=(j%2 and i==3))
        else: batch.face(row,slot,reverse=True)
        prior=row
    centre=batch.vertex((x+r*shear*ca,y+r*shear*sa,min(z+h,.00234) if not edge else min(z+h,-.000095)))
    for j in range(n): batch.face((row[j-1],row[j],centre),slot)

def sheared_faces(batch):
    """A shallow, slanted split through the bank. Preserve the hand-set
    corners through the bevel so the fragments have distinct silhouettes."""
    rng=random.Random(SEED+317)
    for k,outline in enumerate(CLEAVAGE):
        m=(2,0,1)[k]
        centre=np.mean(outline,axis=0)
        perimeter=[]
        for j,p in enumerate(outline):
            q=outline[(j+1)%len(outline)]
            for f in (0,.16,.56,.91):
                perimeter.append([a+(b-a)*f+rng.uniform(-.23,.23) for a,b in zip(p,q)])
        prev=[]
        for scale,depth,cut in ((.77,5.8,.52),(1.,1.28,.25),(.98,.38,.15),
                                (.92,.10,.09),(.68,0.,.12),(.33,-.06,.09)):
            row=[]
            for p in perimeter:
                x,y,d=[a+(b-a)*scale+rng.uniform(-cut,cut) for a,b in zip(centre,p)]
                # A fresh splinter missing on one corner of the quartz.
                if k==2:
                    chip=bell((x-106.+.56*(y+51.))/.98)
                    d+=chip*bell((y+51.)/2.4)*.53+.17*sin(x*3.5+y*1.6)
                row.append(batch.vertex(((x+depth*.41)*.001,y*.001,-(d+depth)*.001)))
            if prev:
                for j in range(len(row)):
                    batch.face((prev[j-1],prev[j],row[j],row[j-1]),m,soft=depth<.38)
            else:
                batch.face(row,m,reverse=True)
            prev=row
        batch.face(row,m,soft=True)

def talus(col,mats,surface):
    rng=random.Random(SEED+320)
    b=Batch()
    for x,y,spread,n in BANK_POCKETS:
        for i in range(n):
            r=.00039+.00132*rng.random()**2
            u=x+rng.gauss(0.,spread*.73)
            v=y+rng.gauss(0.,spread)
            u=min(u,lip(1,v)-r-.0004)
            z=surface(u,v)
            h=r*rng.uniform(.35,.89)
            z=min(z,-h-.00016)
            mica(b,rng,u,v,z,r,h,rng.choice((0,0,1,1,2,2,3)))
    b.join(col,'Fracture_grains',mats['bed'],mats['clast'],mats['gneiss'],mats['quartz'])

def slump(batch,surface):
    """Dull chipped masonry fills parts of the bridge from wall to seal."""
    rng=random.Random(SEED+324)
    for u,v,r,h in SLUMP:
        x,y=u*.001,v*.001
        z=min(surface(x,y),-.0019)
        clast(batch,rng,(x,y,z-h*.00023),r*.001,h*.001,2,flat=True,edge=1)

def stone_lips(col,mats,surface):
    # Broken stones intersect the shelf at irregular fractions of its depth.
    rng=random.Random(SEED+17)
    batch=Batch()
    for i in range(N_LIP):
        side=rng.choice(SIDE) if i>10 else 1
        y=rng.gauss(rng.choice((-.088,-.066,-.052,-.021,.045)),.009)
        rim=lip(side,y)
        width=abs(rim-X)-W*.5
        t=rng.uniform(.13,.81)
        r=rng.uniform(.0019,.0049)
        z=-.001-t*(.007+.17*width)
        x=rim-side*(width*t**1.28+.0009)
        first=len(batch.v)
        clast(batch,rng,(x,y,z),r,rng.uniform(.58,.85)*r,rng.choice((0,0,1,2)),edge=side)
        # The seal is proud locally. Let enough split mineral show through,
        # without ever penetrating the white guide line or its margin.
        points=batch.v[first:]
        clearance=max(w-surface(u,v) for u,v,w in points)
        if clearance<.00017:
            for j,(u,v,w) in enumerate(points):
                batch.v[first+j]=u,v,min(-.000086,w+.00038-clearance)
        # A void or ledge in a crumbling side can otherwise leave a chip
        # balanced in air. Press the buried heel into the underlying shelf.
        drop=min(w-surface(u,v) for u,v,w in batch.v[first:])
        if drop>-.00017:
            for j in range(first,len(batch.v)):
                u,v,w=batch.v[j]
                batch.v[j]=u,v,w-drop-.00017
        # Wheels have shorn off the upright ends close to the remaining
        # saw cut. Leave a shallow face with one intact, sloping facet.
        if side>0 and -.095<y<-.080:
            for j in range(first,len(batch.v)):
                u,v,w=batch.v[j]
                plane=-.00363+.24*(u-x)-.15*(v-y)
                batch.v[j]=u+.00032,y+(v-y)*1.22,min(w,plane+.12*(w-plane))
    sheared_faces(batch)
    slump(batch,surface)
    return batch.join(col,'Split_stone',mats['gneiss'],mats['quartz'],mats['clast'])

def inclusions(col,mats,contact):
    """Groups vs singletons. Keep the reflection and little shadow under
    the curl clear. No loose objects within the protected support margin."""
    rng=random.Random(SEED+19)
    sites=[]
    # High points that hold a little drift of silt.
    for i,(x,y) in enumerate(TAILS):
        sites.append((x,y, (.00173,.00265,.00137)[i],1 if i<2 else 0))
    for slot,count in enumerate((N_GRIT-1,N_CHIPS-2,N_OXIDE)):
        while count:
            x,y=rng.choice(((.112,-.076),(.054,-.072),(.157,-.094),
                            (.104,-.081),(.026,-.077),(-.149,.043),(-.175,-.152),(.117,.093)))
            x+=rng.gauss(0.,.0087)
            y+=rng.gauss(0.,.0062)
            r=rng.uniform(*((.00047,.00157),(.00151,.00487),(.00067,.00174))[slot])
            if abs(td(x,y)[1])<SAFE+1.8*r or (-.104<x<.006 and y<0.): continue
            l,h=base.joint_edges(V+y)
            if l-r*1.2-.0008<x<h+r*1.2+.0008: continue
            if any(hypot(x-a,y-b)<(s+r)*.93 for a,b,s,_ in sites): continue
            sites.append((x,y,r,slot))
            count-=1
    batch=Batch()
    for x,y,r,slot in sites:
        z=rng.uniform(.47,.85)*r if slot!=1 else rng.uniform(.22,.44)*r
        m=rng.choice((0,0,1)) if not slot else slot+1
        if x<-.087:
            # Scuff through the loose grains, leaving one proud shoulder
            # at the trailing side of the heel and the rest rolled in.
            z*=.46 if y<0 else .114+.37*bell((x+.163)/.0034)
        if .0<x<.067:
            # Few grains stand high on the lip. One rust-coloured
            # fragment still catches light over the compressed fines.
            z*=.32+.48*bell((x-.037)/.004)+.28*bell((x-.055)/.0034)
        z*=.79
        clast(batch,rng,(x,y,contact(x,y)),r,z,m,flat=slot==1)
    # Expose all the ground fragments to finish.py's husk contact pass.
    lodged(batch,contact)
    batch.join(col,'Scatter',mats['quartz'],mats['gneiss'],mats['clast'],
               mats['oxide'],mats['sand'],mats['chalk'])

def crumbs(col,mats,surface):
    rng=random.Random(SEED+20)
    batch=Batch()
    for i in range(N_CRUMBS):
        d=rng.choice((-.109,-.134,-.082,.107))+rng.uniform(-.007,.01)
        t=mend_edge(d)[0]+rng.uniform(-.006,.004)
        r=rng.uniform(.0012,.0037)
        x,y=xy(t,d)
        clast(batch,rng,(x,y,surface(x,y)),r,r*.31,0,flat=True)
    batch.join(col,'Tar_grits',mats['seal'])



# Surviving strips of binder. Cross-section stations give x, y and depth of
# the torn upper arris below the paint, followed by its half-width (mm).
# Three pieces still keyed into the cut, two turned ends and three slumped.
RINDS=(
    ((54.,28.,4.8,1.6),(58.,19.,3.4,3.1),(59.,13.,3.7,3.4),(63.,4.,6.3,1.7)),
    ((101.,22.,5.1,1.8),(103.,13.,2.8,3.6),(102.,4.,3.3,2.4),(104.,-1.,4.3,1.8)),
    ((99.,-28.,6.2,1.3),(99.,-36.,4.9,2.5),(98.,-39.,4.3,2.7),(96.,-56.,7.1,2.3)),
    ((70.,-33.,9.4,1.5),(69.,-23.,5.7,3.2),(67.,-20.,5.2,3.4),(65.,-12.,1.2,1.7)),
    ((92.,12.,7.7,2.5),(90.,3.,4.9,3.1),(90.,-2.,4.6,3.),(88.,-9.,1.35,1.65)),
    ((70.,3.,8.0,2.3),(76.,12.,6.8,2.9),(78.,18.,6.9,2.5),(75.,27.,8.6,1.9)),
    ((83.,-31.,7.4,2.3),(82.,-39.,7.1,2.1),(85.,-54.,6.7,1.6)),
    ((77.,-62.,6.1,1.4),(79.,-70.,4.8,2.7),(81.,-83.,5.9,2.5)),
)

def shreds(col,mats):
    """Sections of old dressing broken through the thickness. A torn flat
    crown and a narrower black fracture down the side meet on a rubbed edge."""
    b=Batch()
    rng=random.Random(SEED+431)
    # Cross-section read looking along the strip. Uneven ends and corner loss.
    cut=((-1.,-.17),(-.86,-.48),(-.33,-.79),(.52,-1.),(.95,-.63),
         (1.,-.13),(.91,-.024),(.68,.007),(.11,.026),(-.6,.018),(-.91,-.007))
    for index,knots in enumerate(RINDS):
        nodes=np.array(knots)
        length=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(nodes[:,:2],axis=0),axis=1))]
        steps=round(length[-1]/.88)
        path=np.array([np.interp(np.linspace(0,length[-1],steps+1),length,k) for k in nodes.T]).T
        thickness=rng.uniform(4.2,6.9)
        prior=None
        warp=rng.uniform(.5,1.4)
        for j,((x,y,h,r),(dx,dy)) in enumerate(zip(path,np.gradient(path[:,:2],axis=0))):
            q=j/steps
            lean=warp*sin(13*q+index*5.1)+.42*cos(32*q)
            roll=.34*cos(index*7.5+8*q)
            inv=1./hypot(dx,dy)
            dx,dy=dx*inv,dy*inv
            row=[]
            end=max(0.,1.-min(q,1-q)*9.)
            thorn=rng.uniform(-.2,.21)
            # Gouges are local. Do not repeat the edge of one strip on another.
            nick=.87*bell((q-.41-.26*sin(5*index))/.057)
            for i,(across,depth) in enumerate(cut):
                u=(r*(1.-.24*end)*across+lean*.69+thorn+rng.uniform(-.21,.21))
                v=(.58*end+.04)*rng.uniform(-1.,1.)+(.4 if j==0 else -.4 if j==steps else 0.)
                z=-h+thickness*depth+across*roll+thorn*.8-.34*end
                z+=rng.uniform(-.18,.2)-nick*max(0,.26-across)
                # The pressed skin has broken away in scales at either end.
                # Do not disturb the face gripping the packing strands.
                if index!=3:
                    z-=end*(.8+.54*across+.63*cos(i*.98+index))
                    u*=1.-.26*end
                    v-=end*.64*across
                row.append(b.vertex(((x-u*dy+dx*v)*.001,(y+u*dx+dy*v)*.001,min(-.15,z)*.001)))
            if prior:
                for k in range(len(cut)):
                    b.face((prior[k-1],prior[k],row[k],row[k-1]),int(k in (1,2,3,4,5)),k in (6,7,8,9,10))
            else:
                b.face(row,1,reverse=True)
            prior=row
        b.face(row,1)
    return b.join(col,'Torn_dressing',mats['seal'],mats['core'])


def sandbank(col,mats):
    """Soft silt fans under the broken arris. Broad leeward wedges stop
    short of the root recess. Harder edges around the bases of the stones."""
    b=Batch()
    rng=np.random.default_rng(SEED+433)
    xs=np.linspace(46.,118.,63)
    ys=np.linspace(-95.,43.,108)
    x,y=np.meshgrid(xs,ys)
    rough=field(rng,x.shape,4)*.87+field(rng,x.shape,1)*.42
    # Each lobe comprises a sheltered high spot and an eroding windward slope.
    z=np.full_like(x,-16.)
    for a,d,w,h,skew,depth in (
        (65, 13, 17, 21, .32, 5.4), (74, -6, 11, 8, -.26, 3.6),
        (75,-29, 14, 6, -.51, 3.45), (66,-38, 18,12,.51, 5.6),
        (68,-55, 10,12,-.37, 5.25),(96, -19,21,13,.27, 4.18),
        (91,-6, 13, 5,-.15, 3.5),(89,-68, 13,16,.12, 4.5),
        (105, 16,22, 15,.25, 4.7),(107,-48,12, 9,.53, 4.1),
        (90, 27, 18,11,.59,6.3)):
        p=x-a
        q=y-d-p*skew
        radius=np.square(p/w)+np.square(q/h)
        height=-depth-5.6*radius
        z=np.maximum(z,height)
    eroded=field(rng,x.shape,2)*.63+.49*field(rng,x.shape,1)
    # Slumped fines bank against the exposed facets on the east side.
    z=np.maximum(z,-3.05-.062*(x-102.)**2-.152*(y+58.-.51*(x-102.))**2)
    z+=1.34*rough+.22*np.cos(.83*x+.4*y)
    z+=eroded*clip01((x-74.)/12.)
    z-=.73*clip01(1.-np.abs(y+29.-.22*(x-83.)+.91*eroded)/1.8)*clip01((x-79.)/7.)
    # The compacted fines have sheared off in two scoops at the sides of
    # the old caulk. The thinner powder between them has blown to the east.
    for a,d,skew,width,drop in ((89.,-23.,.38,10.,1.32),(77.,-36.,-.24,7.,.87),
                                (66.,5.,.59,9.,.94),(105.,-48.,.16,8.,1.07)):
        p=(x-a)/width
        q=(y-d-skew*(x-a)+1.67*rough+.68*eroded)
        spine=clip01(1.28-abs(p))**2
        z+=drop*spine*(clip01(1.-abs(q-3.1)/2.9)*.55-clip01(1.-abs(q)/3.1))
    z-=clip01((y-35.)/5.)*12.
    z=np.clip(z,-16.,-1.7)
    rows=[]
    for a,d,h in zip(x,y,z):
        rows.append([b.vertex((px*.001,py*.001,pz*.001)) for px,py,pz in zip(a,d,h)])
    for p,q in zip(rows,rows[1:]):
        for j in range(1,len(p)):
            b.face((p[j-1],p[j],q[j],q[j-1]),soft=True)
    rim=rows[0][:-1]+[r[-1] for r in rows[:-1]]+rows[-1][:0:-1]+[r[0] for r in rows[:0:-1]]
    bottom=[b.vertex((*b.v[i][:2],-.024)) for i in rim]
    for i in range(len(rim)):
        b.face((bottom[i-1],bottom[i],rim[i],rim[i-1]))
    b.face(bottom,reverse=True)
    return b.join(col,'Silt_fans',mats['sand'])

# Pockets at the feet of collapsed shelves and in the lee of tar shreds.
POOLS=((61.,14.,5.,13), (87.,33.,3.4,14), (77.,-5.8,3.8,20),
       (67.,-32.,3.4,32),(75.,-29.,4.6,20),(72.,-47.,3.2,14),
       (88.,-17.,4.2,13),(101.,-22.,5.9,26),(93.,-51.,4.,23),
       (65.,-54.,2.,6),(83.,-68.,4.,18),(104.,6.,3.8,11))

def trapped(col,mats,surface):
    """Mix coarse inclusions just broken out of the bank with older, softer
    limestone detritus. Push the foot into its receiver, even on tilted rock."""
    rng=random.Random(SEED+419)
    b=Batch()
    sites=[]
    for a,d,s,count in POOLS:
        for i in range(count):
            for attempt in range(80):
                x,y=rng.gauss(a,.97*s),rng.gauss(d,s)
                r=(.52+1.86*rng.random()**3) if i>1 else rng.uniform(1.35,3.8)
                if y>42 or x<1000*lip(-1,y*.001)+r*1.2 or x>1000*lip(1,y*.001)-r*1.2:continue
                z=surface(.001*x,.001*y)*1000.
                if z< -10.9 or z>-.45: continue
                if all((x-u)**2+(y-v)**2>(r+t)**2*.38 for u,v,t in sites):break
            else: continue
            sites.append((x,y,r))
            h=min(-z-.16,r*rng.uniform(.41,1.12))
            idx=rng.choice((0,0,0,1,2,2,2,3,4,4,5))
            first=len(b.v)
            if i<=1 or r>1.74:
                clast(b,rng,(x*.001,y*.001,(z-.12*h)*.001),r*.001,h*.001,idx,flat=i%2==0,edge=1)
            else:
                mica(b,rng,x*.001,y*.001,(z-.17*h)*.001,r*.001,h*.001,idx)
            # Press back proud cores where the cut is wider. A loose
            # stone can be rubbed flat on one side and dark on the other.
            if r>1.6 and 84.<x<102. and -57.<y<-32.:
                for k in range(first,len(b.v)):
                    u,v,w=b.v[k]
                    plane=.001*(z+.31*h+.31*(u*1000-x)-.14*(v*1000-y))
                    b.v[k]=u,v,min(w,plane+.06*(w-plane))
            foot=b.v[first:]
            air=min(w-surface(u,v) for u,v,w in foot)
            if air>-.00005:
                for j,(u,v,w) in enumerate(foot):
                    b.v[first+j]=(u,v,w-air-.00006)
    # Short fans of dusty grit where wash has cut through the silt.
    rng=random.Random(SEED+704)
    for ax,ay,w,k,n in ((89.,-21.,4.,.36,31),(81.,-35.,3.6,-.21,16),
                          (97.,-43.,5.5,.34,29),(66.,6.,5.1,.56,22),
                          (101.,-54.,3.9,.37,19),(90.,-7.,4.,-.4,16)):
        for j in range(n):
            x=ax+rng.gauss(0.,w)
            y=ay+k*(x-ax)+rng.gauss(0.,1.25)
            r=.19+.82*rng.random()**2
            h=r*rng.uniform(.28,.86)
            if not lip(-1,y*.001)*1000+r*1.3<x<lip(1,y*.001)*1000-r*1.3: continue
            z=surface(x*.001,y*.001)
            if z<-.009 or z>-.0011:continue
            first=len(b.v)
            mica(b,rng,x*.001,y*.001,z-.00013*h,r*.001,h*.001,rng.choice((0,0,1,2,4,4,5,5)))
            under=min(w0-surface(u,v) for u,v,w0 in b.v[first:])
            if under>-.000022:
                for k0 in range(first,len(b.v)):
                    u,v,w0=b.v[k0]
                    b.v[k0]=u,v,w0-under-.000022
    return b.join(col,'Washed_grains',mats['clast'],mats['gneiss'],mats['quartz'],
                  mats['oxide'],mats['sand'],mats['chalk'])


# Partly buried chips. What the wheel has worn smooth is nearly flush.
# u, v, scatter along/across, grain count, maximum protrusion in mm.
BEDLOAD=(
    (43.,-68.4,4.3,3.4,13,.31),(51.5,-63.,2.9,1.5,7,.24),
    (40.7,-85.6,7.2,1.3,8,.28),(32.8,-64.,3.8,1.2,6,.20),
    (10.3,-91.8,4.4,1.6,9,.31),(23.5,-86.,2.4,1.3,5,.35),
    (15.,-65.3,3.2,1.7,5,.17),(9.,-77.7,2.5,2.1,4,.14),
    (-89.,-87.,3.3,1.9,9,.19),(-65.,-95.,3.5,1.1,5,.085),
    (128.,-47.,9.6,3.2,5,.31),(136.,-64.,7.1,4.7,5,.43),
    (-72.,61.,7.2,4.,9,.13))

def lodged(b,surface):
    """A few flakes of cement, light crushed limestone and small, dark
    mineral inclusions over the crack, bedded into the actual split."""
    rng=random.Random(SEED+422)
    prior=[]
    for x0,y0,dx,dy,n,lift in BEDLOAD:
        for j in range(n):
            for test in range(120):
                x=rng.gauss(x0,dx)
                y=rng.gauss(y0,dy)+.121*(x-x0)
                r=(rng.uniform(1.54,3.86) if j==0 and dx>3.5 else
                   rng.uniform(.54,1.86) if j<4 else rng.uniform(.51,1.1))
                if abs(td(.001*x,.001*y)[1])<SAFE+.0016*r:continue
                l,h=base.joint_edges(V+y*.001)
                if 1000*l-r*1.38<x<1000*h+r*1.38:continue
                if -.097<x*.001<.006 and -.089<y*.001<0.:continue
                if any((x-a)**2+(y-b0)**2<(.67*(r+d))**2 for a,b0,d in prior):continue
                break
            else:continue
            prior.append((x,y,r))
            a,d=x*.001,y*.001
            z=surface(a,d)
            h=min(lift,r*rng.uniform(.16,.47))*rng.uniform(.63,1.16)*.001
            if y< -81. and x>0.: h*=.68
            # Projecting corners in the heel drag have been worn down,
            # especially on the windward side of the split.
            if y< -89. and abs(x)<11.: h*=.24+.76*ease(4.,10.,abs(x))
            idx=rng.choice((2,2,2,2,1,1,0,0,3,4,4,5))
            # The buried heel is deliberately higher on one side than the
            # other. Grains caught in a split need a longer foot.
            first=len(b.v)
            clast(b,rng,(a,d,z-.18*h),r*.001,h,idx,flat=j%3!=1)
            foot=b.v[first:]
            air=min(w-surface(u,v) for u,v,w in foot)
            for k,(u,v,w) in enumerate(foot):
                z1=w-max(0.,air+.000036)
                if w<z-h*.92: z1-=r*.0002
                b.v[first+k]=u,v,z1


# Old fibre packing exposed where the dressing has split. The outer end
# bends as one for the first few millimetres before the individual filaments
# draw apart. The frayed tips can just clear the rim of the joint.
def fray(col,mats,surface):
    x,y=.06593,-.0157
    base_z=surface(x,y)-.00043
    # Bitumen holds five unequal strands. Lengths and radii here are mm.
    strands=((18.1,.31,0.,.34,0.), (17.1,.208,.18,.36,.45),
             (12.9,.164,-.56,.32,1.2),(9.6,.17,.46,.52,1.84),
             (15.7,.137,.57,.62,1.08))
    def pose(push,twist):
        b=Batch()
        rng=random.Random(SEED+480)
        for index,(length,radius,apart,curl,phase) in enumerate(strands):
            steps=round(length/.43)
            step=length/steps
            # Integrate a tangent of constant length. The root is fixed to
            # the torn face. Only the portion clear of the tar catches air.
            point=np.array([x,y,base_z])*1000.
            row=None
            for j in range(steps+1):
                t=j/steps
                s=j*step
                loose=ease(3.,length,s)
                w=ease(1.6,10.,s)
                a=.076+.29*sin(.66*s)+.07*sin(2.55*s+phase)
                a+=apart*loose+.22*sin(1.36*s+phase)*loose
                # Bitumen binds only the lower few millimetres. The leading
                # fibre stays low. A thinner strand springs back above it
                # and the ones caught side-on twist open at different rates.
                start=ease(2.,7.,s)
                blow=(.66,.89,.38,.58,.78)[index]
                yaw=(.03,.36,-.47,-.23,.54)[index]
                a+=start*(yaw+.18*sin(.62*s+phase*3))
                a+=w*(push*blow+twist*(.11+sin(1.22*s+phase)*.2))
                e=1.06-1.13*ease(.0,9.91,s)+.095*sin(.97*s+phase)
                e+=loose*(-curl*.46+.18*cos(.85*s+phase))
                e+=start*((-.09,.053,.18,-.26,.038)[index]+.19*sin(.53*s+phase*3))
                e+=w*((.098,.061,.037,.06,.083)[index]*twist
                      +(-.024,-.17,-.21,.051,.041)[index]*push)
                if j:
                    point+=step*np.array([sin(a)*cos(e),-cos(a)*cos(e),sin(e)])
                r=radius*(1.-.72*t**2)*rng.uniform(.88,1.12)
                theta=s*.54+.13*sin(s*2.)+phase+twist*w*.74
                prior=row
                row=[]
                for k in range(7):
                    ox=r*cos(theta+k*2*pi/7.)
                    oz=r*sin(theta+k*2*pi/7.)*.68
                    offset=(ox*cos(a)-oz*sin(a)*sin(e),ox*sin(a)+oz*cos(a)*sin(e),oz*cos(e))
                    row.append(b.vertex(tuple((point+offset)*.001)))
                if prior:
                    for k in range(len(row)):
                        b.face((prior[k-1],prior[k],row[k],row[k-1]),
                               int(index in (1,2) or (index==0 and k==1)),True)
                else:b.face(row,reverse=True)
            b.face(row)
        return b
    obj=pose(0.,0.).join(col,'Caught_fibre',mats['tow'],mats['ochre'])
    obj.shape_key_add(name=PREFIX+'Gripped',from_mix=False)
    keys=obj.data.shape_keys
    keys.name=PREFIX+'Split_packing'
    for name,profile,times in (
        ('Lean',pose(1.,0.),((1,.13),(14,.22),(27,.04),(34,.16),(43,.28),(47,.19),
                              (52,.46),(56,.86),(59,.97),(64,.4),(68,.58),(73,.23),
                              (79,.39),(85,.15),(93,.2),(114,.15),(145,.14),(216,.14))),
        ('Twist',pose(0.,1.),((1,.52),(12,.16),(29,.56),(41,.31),(46,.57),(50,.21),
                              (55,.46),(58,.14),(62,.86),(68,.16),(71,.49),(76,.14),
                              (83,.44),(96,.3),(108,.38),(127,.28),(156,.29),(216,.29)))):
        key=obj.shape_key_add(name=PREFIX+name,from_mix=False)
        key.data.foreach_set('co',np.asarray(profile.v,dtype='f').ravel())
        for f,v in times:
            key.value=v
            key.keyframe_insert('value',frame=f)
    keys.animation_data.action.name=PREFIX+'Wind_in_the_joint'
    return obj



def build():
    col=bpy.data.collections.new('SPALL')
    bpy.context.scene.collection.children.link(col)
    skin=wear()
    mats=materials(skin.pack())
    relief=bpy.data.images[PREFIX+'acg_asphalt031_disp']
    pixels=np.empty(len(relief.pixels),'f')
    relief.pixels.foreach_get(pixels)
    skin.disp=pixels.reshape(*reversed(relief.size),4)[:,:,0].copy()
    del pixels
    support=[]
    for s in SIDE:
        support.extend((slab(col,mats,s,skin),seal(col,mats,s)))
    support.append(fines(col,mats))
    support.extend((sandbank(col,mats),shreds(col,mats)))
    surface=receiver(support)
    fines_scatter(col,mats,surface)
    stones=stone_lips(col,mats,surface)
    shelf=receiver([*support,stones])
    talus(col,mats,shelf)
    trapped(col,mats,shelf)
    inclusions(col,mats,surface)
    crumbs(col,mats,surface)
    fray(col,mats,shelf)
