"""Eagle receiving tunnel. Rigid in Ascent axes except for the compliant outer lip. No drivers or lamps.

Sections, tool paths and fastener dimensions below in MILLIMETRES from
base.DOCK. Profiles run CCW in (radius,height), material on outgoing edge.
The broad polished face is the axial stop at z=0. Screw heads sit below it.
"""
from math import cos, sin, pi, tau, radians as rad, atan2, hypot
import random

import bpy
from mathutils import Vector
import base
import shared

SEED = 69115313
STATIONS = 12
SCREWS_PER = 2
TABS = 4
RIBS = 3
RETAINERS_PER = 2
WIRES = 6
BEADS = 3
TRACKS = (-33.86,-25.74)
FLATS = (0, 4, 5, 8, 9, 10)
TURN_BREAKS = ((-75, 2.5), (-56, 1.2), (-43, 2.05), (-21, 3.4))
TRANSFER = ((-55.5, 3.75), (-26, 2.4), (-79.4, 2.25))
BURNISH = ((-69, 1.61), (-36, 1.6), (-22, 1.18), (-48, 2.2))
CRIMPS = ((-81,1.65),(-63,2.),(-49.2,.93),(-34,1.95),(-12,1.6))
REINDEX = {0:24, 17:19, 18:33, 20:27, 23:36}
DARK_SHIMS = (0, 7)
SPLICE = -48.
SECT = 60
SEG = STATIONS * SECT
BORE = 1000 * base.R_BORE
FLOOR = round((base.WELL - base.DOCK)*1000, 5)
PREFIX = 'DROGUE_LM.'
Z = (0., 0., base.DOCK)
TAU_STN = tau / STATIONS


def polar(r, a, z):
    return (r*cos(a), r*sin(a), z)


def axis(a, r, y, z):
    """Radial, tangential, axial -> Cartesian in mm."""
    return (r*cos(a)-y*sin(a), r*sin(a)+y*cos(a), z)


def metres(p):
    return tuple(k*.001 for k in p)


def data_map(asset,key):
    # Use just the surface variation from the approved maps. Don't alias
    # another region's image or change the colour management of its copy.
    import assets
    im=bpy.data.images.load(assets.path(asset,key),check_existing=False)
    im.name='DROGUE_'+asset+' '+key
    im.colorspace_settings.name='Non-Color'
    im.pack()
    return im


def shop_marks():
    """Three nonrepeating maps of marks made by the tools, in a single
    packed texture. Red for fine scores, green for polished flats and
    blue for the duller traces of solvent. All strokes are specified in
    millimetres as they would fall on an unrolled cylinder.
    """
    import numpy as np
    nx,ny=6144,1024
    rgba=np.zeros((ny,nx,4),dtype=np.float32)
    rgba[:,:,3]=1.
    rand=random.Random(SEED+44)
    dist=rand.uniform
    pitch=rad(1)*520.
    sx=nx/(pitch*164)
    sy=ny/240
    def stroke(c,angle,z,run,rise,w,intensity,bow=0.,soft=False):
        # Gaussian cross section with two feathered ends, a lightly
        # dragged edge and minor skips in the harder cuts.
        x0=pitch*(angle+124)
        z0=z+234
        margin=w*2.35+abs(bow)+1
        a=max(0,int(sx*(x0-abs(run)*.5-margin)))
        b=min(nx,int(sx*(x0+abs(run)*.5+margin))+1)
        u=max(0,int(sy*(z0-abs(rise)*.5-margin)))
        v=min(ny,int(sy*(z0+abs(rise)*.5+margin))+1)
        if b<=a or v<=u: return
        x=(np.arange(a,b,dtype=np.float32)+.5)/sx-x0
        y=((np.arange(u,v,dtype=np.float32)+.5)/sy-z0)[:,None]
        length=hypot(run,rise)
        t=(x*run+y*rise)/length**2
        env=np.maximum(0.,1.-4.*t*t)
        q=(y*run-x*rise)/length+bow*env
        k=dist(1.,10.)
        chatter=.87+.12*np.sin(32*t+k)*np.sin(13*t-k)
        q+=np.sin(t*13+k)*(.026+.09*w)+np.sin(t*33+k)*(.011+.042*w)
        sigma=np.maximum(.112,w*(.37+.63*env)*chatter)
        strength=np.exp(-.74*(q/sigma)**2)*intensity
        if soft:
            strength*=env**1.61
        else:
            strength*=env**.43*np.minimum(1.,w/.112)
            strength*=.88+.10*np.cos(73*t+k)+.11*np.sin(13*t-k)
        plane=rgba[u:v,a:b,c]
        np.maximum(plane,strength,out=plane)

    # The main scores come in families from handling the bare ring.
    # Angles, stroke directions and lengths are independent. Not erosion.
    groups=[(-87.4,-24,18.,-12,4),(-73,-33,11,6,3),
            (-66.6,-26,17,14,6),(-59.5,-22.5,-11,6,3),
            (-54.1,-30.5,32,14,4),(-47.6,-24,-9.,15.,3),
            (-42.4,-30,9.,11.,4),(-32.5,-30,-24.,8.,5),
            (-22.,-13,10.,11.,2),(-14.4,-25,12.,8.,3),(13,-29,-9.,13.,2)]
    for i,(a,z,run,rise,count) in enumerate(groups):
        stroke(1,a,z,run*1.59,rise*1.13,dist(1.6,3.9),.36,dist(-1.9,1.6),True)
        for j in range(count):
            q=dist(.46,1.13)
            stroke(0,a+dist(-.44,.44),z+dist(-2.6,2.6),run*q,
                   rise*q+dist(-2.9,2.6),dist(.078,.173) if j else .236,
                   dist(.43,.95),dist(-.8,.65))
    # Four small bruises along the rolled shoulder, one with a double
    # witness where the tool skipped. No displacement on the sealing land.
    for a,z in [(-71.4,-17.8),(-51.1,-8.3),(-36.5,-4.4),(-22.,-18.)]:
        stroke(0,a,z,3.,1.1,.66,.91,.33)
        stroke(0,a-.13,z-.54,1.76,-.5,.31,.96)
        stroke(1,a,z+.25,10.,1.5,.97,.65,.75)
    # Localized patches of different scatter. Long and narrow on the
    # stock, wider at the areas handled by the fitters.
    for a,z in [(-90,-26),(-65,-32),(-55.6,-28),(-40,-26),(-22.1,-22),(-8,-34),
                (-69,-120),(-50,-142),(-73,-166),(-56,-189),(-39,-126),(-27,-156),
                (-9,-203),(13,-185),(-59,-62),(-45,-66),(-17,-58),(-80,-59)]:
        angle=dist(-.52,.52)
        for j in range(6):
            w=dist(2.5,8.1)
            run=dist(28.,102.)
            stroke(2,a+dist(-1.52,1.52),z+dist(-5.,6.4),run,angle*run,
                   w,dist(.21,.60),dist(-3.,3.),True)
        for j in range(13):
            run=dist(10.,66.)
            stroke(1,a+dist(-1.85,1.85),z+dist(-6.,6.),run,run*angle,
                   dist(.11,.96),dist(.13,.65),dist(-.95,1.5))
    for a in (-80.3,-69.3,-51.6,-41.7,-29.,-16.2,3.):
        for j in range(rand.randint(2,5)):
            stroke(0,a+dist(-.4,.25),dist(-177,-128),dist(5.,20.),dist(-21.,-2.),
                   dist(.081,.195),dist(.25,.67),dist(-1.13,1.05))
    # Interrupted very shallow tool withdrawal on two different shoulders.
    for a,h in [(-69.,-5.4),(-43.,-16.2),(-62,-59.),(-28,-58.3)]:
        for j in range(6):
            stroke(j%2,a+dist(-2.,2.),h+dist(-1.,1.),dist(17.,70.),
                   dist(-1.2,.85),dist(.075,.35),dist(.3,.82),dist(-.2,.25))
    im=bpy.data.images.new('DROGUE_Handling and lapping',width=nx,height=ny,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(rgba.ravel())
    im.update()
    im.pack()
    return im


def ground_finish(m, maps, *, feed=1., brushed=.32, variation=1., depth=1.,
                  key=False, wiped=0., turned=False):
    """Mildly anisotropic substrate. Grain follows the lathe in U all
    the way around a fillet. Broader rubbed patches follow a second pass.
    Fasteners and forgings get a straighter grain than the turned stock.
    """
    n=m.node_tree.nodes
    link=m.node_tree.links.new
    p=n['Principled BSDF']
    def add(node,x,y,label=''):
        o=n.new('ShaderNode'+node)
        o.location=(x,y)
        o.label=label
        return o
    def put(s,k):
        if isinstance(s,(float,int,tuple)):
            k.default_value=s
        else:
            link(s,k)
    def op(x,y,name,*args):
        o=add('Math',x,y)
        o.operation=name
        for j,a in enumerate(args):
            put(a,o.inputs[j])
        return o.outputs[0]
    uv=add('TexCoord',-1710,30)
    def coat(index,scale,y):
        section=add('VectorMath',-1475,y)
        section.operation='MULTIPLY'
        link(uv.outputs['UV'],section.inputs[0])
        section.inputs[1].default_value=(*scale,1)
        coords=section.outputs[0]
        if index==2 and turned:
            # The polisher follows the circumference on the turning.
            # Swap the axes, keeping the seam at a whole repeat.
            split=add('SeparateXYZ',-1630,y+285)
            swap=add('CombineXYZ',-1420,y+285)
            link(coords,split.inputs[0])
            link(split.outputs[0],swap.inputs[1])
            link(split.outputs[1],swap.inputs[0])
            coords=swap.outputs[0]
        pic=add('TexImage',-1260,y)
        pic.image=maps[index]
        link(coords,pic.inputs[0])
        return pic.outputs[0]
    f=coat(0,(6 if turned else 8,4.0*feed),475)
    w=coat(1,(3 if turned else 5,1.86*feed),85)
    noise=add('TexNoise',-1260,-290,'Metal grain')
    link(uv.outputs['Object'],noise.inputs['Vector'])
    noise.inputs['Scale'].default_value=1450 if not key else 1720
    noise.inputs['Detail'].default_value=2
    grain=noise.outputs[0]
    # Retain the alloy colour. Vary the scattering more than reflectivity.
    a=op(-935,475,'MULTIPLY_ADD',f,.81,-.32)
    b=op(-935,145,'MULTIPLY_ADD',w,.7,-.30)
    c=op(-935,-190,'MULTIPLY_ADD',grain,.24,-.12)
    texture=op(-738,336,'ADD',a,b)
    signal=op(-534,86,'ADD',texture,c)
    if wiped:
        # A single solvent pass left across some of the grain before
        # assembly. Gate the scan by a slow field to keep clean expanses.
        wipe=coat(2,(7 if turned else 11,3.9*feed),888)
        mask=add('TexNoise',-1280,1250,'Unrubbed metal')
        link(uv.outputs['Object'],mask.inputs['Vector'])
        mask.inputs['Scale'].default_value=13.
        mask.inputs['Detail'].default_value=1.5
        stain=op(-934,1050,'MULTIPLY_ADD',mask.outputs[0],5.6,-2.49)
        stain.node.use_clamp=True
        scale=op(-932,835,'MULTIPLY',wipe,wiped)
        signal=op(-714,720,'MULTIPLY_ADD',stain,scale,signal)
    if turned:
        # Independent feeds along and across a fine finishing pass. About
        # 0.55 mm across a groove, several centimetres along the cut. Small
        # changes of slope scatter a reflection without painting on a line.
        tool=add('VectorMath',-1490,-750)
        tool.operation='MULTIPLY'
        link(uv.outputs['UV'],tool.inputs[0])
        tool.inputs[1].default_value=(127.,1830.,1.)
        tracks=add('TexNoise',-1230,-730,'Wheel marks')
        link(tool.outputs[0],tracks.inputs['Vector'])
        tracks.inputs['Scale'].default_value=1.
        tracks.inputs['Detail'].default_value=1.4
        texture=op(-950,-556,'MULTIPLY_ADD',tracks.outputs[0],.14,-.07)
        signal=op(-691,-520,'ADD',signal,texture)
    if turned:
        # 35–65 mm dull regions left where the final pass didn't quite
        # buff the previous lap out. Fade restrains the large variations
        # in the scattering on the mirror edge.
        pull=add('TexNoise',-1260,-1090,'Overlapping hand lap')
        link(uv.outputs['Object'],pull.inputs['Vector'])
        pull.inputs['Scale'].default_value=15.3
        pull.inputs['Detail'].default_value=2.35
        pull.inputs['Roughness'].default_value=.58
        patches=op(-1000,-990,'MULTIPLY_ADD',pull.outputs[0],.44,-.228)
        signal=op(-616,-910,'ADD',signal,patches)
        xyz=add('SeparateXYZ',-1520,-1570)
        link(uv.outputs['Object'],xyz.inputs[0])
        theta=op(-1320,-1450,'ARCTAN2',xyz.outputs[1],xyz.outputs[0])
        u=op(-1120,-1480,'MULTIPLY_ADD',theta,1/rad(164),124/164)
        v=op(-1120,-1710,'MULTIPLY_ADD',xyz.outputs[2],1000/240,234/240)
        chart=add('CombineXYZ',-920,-1490)
        link(u,chart.inputs[0])
        link(v,chart.inputs[1])
        marks=add('TexImage',-720,-1500,'Lathe coordinates')
        marks.image=maps[3]
        marks.extension='CLIP'
        link(chart.outputs[0],marks.inputs[0])
        split=add('SeparateXYZ',-400,-1500,'Score, polish, solvent')
        link(marks.outputs[0],split.inputs[0])
        score,polish,dab=split.outputs
        rub=op(-180,-1490,'MULTIPLY_ADD',polish,-.19,signal)
        dull=op(0,-1370,'MULTIPLY_ADD',dab,.285,rub)
        signal=op(186,-1200,'MULTIPLY_ADD',score,.57,dull)
    rough=op(-325,73,'MULTIPLY_ADD',signal,variation,m.roughness)
    p.inputs['Anisotropic'].default_value=brushed
    if brushed>0:
        tang=add('Tangent',-295,-446,'Direction of turning')
        tang.direction_type='RADIAL'
        tang.axis='Z'
        link(tang.outputs[0],p.inputs['Tangent'])
    # Prevent isolated deep scratches becoming mirror fireflies.
    rough=op(-131,6,'MAXIMUM',rough,.115)
    link(rough,p.inputs['Roughness'])
    pigment=-.82 if turned else (-1.35 if key else -1.1)
    value=op(-518,360,'MULTIPLY_ADD',signal,pigment,1.)
    col=add('VectorMath',-313,360,'Alloy reflectance')
    col.operation='SCALE'
    col.inputs[0].default_value=m.diffuse_color[:3]
    value=op(-312,565,'MAXIMUM',value,.32)
    link(value,col.inputs['Scale'])
    link(col.outputs[0],p.inputs['Base Color'])
    h=op(-731,-218,'MULTIPLY_ADD',grain,.42 if key else .19,a)
    if turned:
        h=op(-573,-345,'MULTIPLY_ADD',texture,1.1,h)
        h=op(-389,-649,'MULTIPLY_ADD',score,-1.45,h)
    bump=add('Bump',-487,-208,'Residual ridges')
    bump.inputs['Strength'].default_value=.67
    bump.inputs['Distance'].default_value=.000042*depth
    link(h,bump.inputs['Height'])
    link(bump.outputs[0],p.inputs['Normal'])


def elastomer(m):
    """A fine stipple with isolated smoother patches from fitting the seal.
    Noise is in local metres. Keep the underlying carbon slightly warm.
    """
    n=m.node_tree.nodes
    link=m.node_tree.links.new
    p=n['Principled BSDF']
    def node(kind,x,y):
        v=n.new('ShaderNode'+kind)
        v.location=(x,y)
        return v
    uv=node('TexCoord',-1330,355)
    def texture(x,y,scale):
        tex=node('TexNoise',x,y)
        tex.inputs['Scale'].default_value=scale
        tex.inputs['Detail'].default_value=2.1
        link(uv.outputs['Object'],tex.inputs['Vector'])
        return tex.outputs[0]
    fine=texture(-1040,-170,1060)
    large=texture(-1040,320,59)
    pressed=node('Math',-805,305)
    pressed.operation='MULTIPLY_ADD'
    link(large,pressed.inputs[0])
    pressed.inputs[1].default_value=2.94
    pressed.inputs[2].default_value=-.935
    pressed.use_clamp=True
    relief=node('Bump',-456,-235)
    relief.inputs['Distance'].default_value=.000113
    relief.inputs['Strength'].default_value=.60
    link(fine,relief.inputs['Height'])
    link(relief.outputs['Normal'],p.inputs['Normal'])
    blend=node('Math',-604,105)
    blend.operation='MULTIPLY_ADD'
    link(pressed.outputs[0],blend.inputs[0])
    blend.inputs[1].default_value=.34
    link(fine,blend.inputs[2])
    def tone(output,slope,constant,x,y):
        col=node('Math',x,y)
        col.operation='MULTIPLY_ADD'
        link(output,col.inputs[0])
        col.inputs[1].default_value=slope
        col.inputs[2].default_value=constant
        return col.outputs[0]
    link(tone(blend.outputs[0],.43,.209,-350,93),p.inputs['Roughness'])
    shade=node('VectorMath',-218,420)
    shade.operation='SCALE'
    shade.inputs[0].default_value=m.diffuse_color[:3]
    link(tone(blend.outputs[0],.72,.404,-431,383),shade.inputs['Scale'])
    link(shade.outputs[0],p.inputs['Base Color'])


def build_materials(kit):
    # Dural metal, stainless laps, dark anodise, narrow brass transfer.
    specs = {
        'skin': ('81867F',.88,.352),
        'plate': ('95968A',.86,.367),
        'satin': (shared.DURAL,.84,.31),
        'band': ('ACB6B8',.922,.239),
        'roll': ('C2C9C9',.946,.146),
        'arris': ('D5D7D5',.93,.191),
        'flats': ('A6A497',.83,.302),
        'nickel': ('D5D6D3',.91,.208),
        'cut': ('C8CCCB',.86,.26),
        'inner': ('838787',.73,.393),
        'funnel': ('999996',.75,.34),
        'gasket': (shared.CARBON,.02,.55),
        'rubber': ('232221',.04,.53),
        'key': ('625F56',.915,.362),
        'head': ('938F82',.853,.187),
        'dish': ('90877A',.84,.271),
        'spring': ('84857F',.887,.199),
        'peen': ('58534B',.8,.36),
        'tool': ('524B44',.83,.349),
        'dark': ('454341',.73,.42),
        'bore': ('262321',.36,.48),
        'grey': ('777879',.75,.35),
        'glaze': ('9D988F',.85,.296),
        'shim': ('B6A176',.76,.32),
        'brass': ('C39D6B',.82,.28),
        'wire': ('A8ABA6',.86,.317),
        'bright': ('D5D5D3',.92,.18),
        'yellow': ('7D694D',.89,.368),
        'sunken': ('39403F',.77,.47),
        'skin2': ('878979',.859,.38),
        'rim': ('958F7F',.88,.299),
        'weather': ('524F49',.84,.363),
        'button': ('6A6E67',.85,.391),
        'straw': ('776544',.886,.433),
        'anodise': ('737B79',.88,.389),
        'tin': ('8E9796',.876,.278),
        'scoured': ('656463',.911,.327),
        'stripe': ('863B1D',.16,.417),
        'lacquer': ('934829',.24,.326),
        'compound': ('463E35',.37,.337),
        'stainless': ('666E71',.917,.255),
        'reed': ('505552',.907,.334),
        'strike': ('D38D53',.31,.317),
    }
    maps=(data_map('acg_metal009','rough'), data_map('acg_metal011','rough'),
          data_map('acg_surfaceimperfections003','opacity'),shop_marks())
    machined={
        'satin': (1.,.41,.87,1.), 'skin': (.88,.24,.86,.86),
        'band': (1.1,.38,.78,.79), 'roll': (1.17,.22,.43,.56),
        'arris': (1.24,.38,.42,.58),
        'flats': (1.18,.20,1.02,1.5),
        'plate': (1.22,.26,.57,.66), 'cut': (1.,.43,.79,.74),
        'nickel': (1.42,.26,.63,.55), 'funnel': (.86,.32,.88,1.1),
        'inner': (1.,.24,.76,1.06),
        'key': (1.12,.1,.75,.85),
        'head': (1.45,.11,.61,1.06),
        'spring': (1.68,.13,.5,.97),
        'tool': (1.,.14,.77,1.2),
        'reed': (.92,.16,.78,.96),
        'stainless': (1.52,.18,.82,1.02),
        'yellow': (1.12,.28,.94,1.2),
        'anodise': (1.,.26,.9,.88),
        'skin2': (.87,.24,.84,.81),
        'rim': (1.12,.19,.92,.75),
        'straw': (1.2,.31,.83,.67),
        'tin': (1.28,.22,.75,.68),
    }
    materials={}
    for k,spec in specs.items():
        if k in machined:
            m=kit.mat('Finish '+k,*spec)
            f,a,v,b=machined[k]
            amount={'skin':.54,'key':.7,'satin':.36,'band':.49,'roll':.32,
                    'cut':.42,'flats':.68,'head':.84,'plate':.54,
                    'arris':.35,'yellow':.77,'anodise':.71,'skin2':.76,'rim':.57,'straw':.72,'reed':.59,'stainless':.78}.get(k,0)
            ground_finish(m,maps,feed=f,brushed=a,variation=v,depth=b,
                          key=k in ('key','tool','head','flats','reed','stainless'),wiped=amount,
                          turned=k in ('skin','plate','band','roll','arris','yellow','anodise','skin2','rim','straw'))
        elif k=='rubber':
            m=kit.mat('Finish '+k,*spec)
            elastomer(m)
        else:
            m=kit.mat('Finish '+k,*spec,noise=1050,bump=.000028)
        if k in ('rubber','gasket'):
            p=m.node_tree.nodes['Principled BSDF']
            p.inputs['Specular IOR Level'].default_value=.27
        materials[k]=m
    return materials


class Stock:
    """One mesh per part family, loop normals for turned sections."""
    def __init__(self, name):
        self.name = PREFIX+name
        self.v = []
        self.f = []
        self.materials = []
        self.m = []
        self.normals = []
        self.smooth = []
        self.uvs = []

    def add(self, points):
        i = len(self.v)
        self.v.extend(metres(p) for p in points)
        return list(range(i,len(self.v)))

    def face(self, f, mat, normals=None, smooth=False):
        if mat not in self.materials:
            self.materials.append(mat)
        self.m.append(self.materials.index(mat))
        self.f.append(tuple(f))
        self.smooth.append(smooth or normals is not None)
        self.normals.extend(normals if normals is not None else [(0,0,0)]*len(f))

    def finish(self, d, custom=False):
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.v,[],self.f)
        for m in self.materials:
            me.materials.append(d.mat[m])
        me.polygons.foreach_set("material_index",self.m)
        me.polygons.foreach_set("use_smooth",self.smooth)
        if not self.uvs:
            # Forging or a flat annulus. Use cylindrical coordinates
            # with a relieved mapping on the sides of small hardware.
            flat=any(w in self.name for w in ('ground face','flush hexes','socket screws'))
            table=[]
            for x,y,z in self.v:
                r=hypot(x,y)
                u=atan2(y,x)/tau
                v=r+z*.37 if flat else z+.414*r
                if any(w in self.name for w in ('saddle','laminated','drilled')):
                    # Straight tool pass on the face of each forging. A
                    # linear chart also preserves flatness across an n-gon.
                    t=TAU_STN+round((u*tau-TAU_STN)*TABS/tau)*tau/TABS
                    across=y*cos(t)-x*sin(t)
                    u=(across+.265*z+.75*t)/2.92
                    v=z-.265*across+.31*(x*cos(t)+y*sin(t))
                table.append((u,v))
            for face in self.f:
                centre=table[face[0]][0]
                for j in face:
                    u,v=table[j]
                    self.uvs.extend((u+round(centre-u),v))
        uv=me.uv_layers.new(name='Turning')
        uv.uv.foreach_set('vector',self.uvs)
        me.update()
        if custom:
            me.normals_split_custom_set(self.normals)
        ob=bpy.data.objects.new(self.name,me)
        d.col.objects.link(ob)
        ob.parent=d.lm
        ob.location=Z
        return ob


def normal(a,b):
    dr=b[0]-a[0]
    dz=b[1]-a[1]
    ll=hypot(dr,dz)
    return (dz/ll,-dr/ll)


def fillets(profile):
    """Cut back by row[3] each side of a corner and roll through it.
    Each end of every edge keeps its true meridional normal. A large face
    therefore stays plane even at the last fraction of a mm next to a round.
    """
    rows=[]
    for i,p in enumerate(profile):
        x,y,m=p[:3]
        if len(p)>3 and p[3] and 0<i<len(profile)-1:
            n1=normal(profile[i-1],p)
            n2=normal(p,profile[i+1])
            d=p[3]
            n=p[4] if len(p)>4 else 3
            for j in range(n+1):
                t=j/n
                a=1-t
                nx=a*n1[0]+t*n2[0]
                ny=a*n1[1]+t*n2[1]
                s=hypot(nx,ny)
                rows.append((x+d*(a*a*n1[1]-t*t*n2[1]),
                             y-d*(a*a*n1[0]-t*t*n2[0]),m,(nx/s,ny/s)))
        else:
            rows.append((x,y,m,None))
    return rows


def interrupted_grooves(section,angles):
    """The final two cuts, up to 0.12 mm deep. At four brush-outs the
    arrises lose their polish and the cuts feather into the cylinder."""
    cuts=TRACKS
    coords=[[(r,z) for a in angles] for r,z,m,norm in section]
    active={}
    for k,z0 in enumerate(cuts):
        weights=[]
        for a in angles:
            factor=1.
            for j,(centre,width) in enumerate(TURN_BREAKS):
                e=centre+.31*sin(j+k*5.3)
                w=width*(1+.27*cos(4.7*j+1.9*k))
                span=abs((a*360/tau-e+180)%360-180)
                factor*=base.ease((span-.48*w)/(w+.48))
            # After the last hand lap the two cuts have different runouts.
            worn=.09+.91*base.ease(.66+.39*cos(15*a+k)+.24*sin(29*a-2*k)+.12*sin(a*87+k*13))
            weights.append(factor*worn)
        for row,(r,z,m,_) in enumerate(section):
            if abs(z-z0)<.8:
                active[row]=weights
                depth=.48 if k==0 else .76
                coords[row]=[(527+(r-527)*depth*f,z+.016*sin(32*a+.6*k)+.027*sin(5*a-k))
                              for a,f in zip(angles,weights)]
    return coords,active


def split_packing(d):
    # A length of packing skived at the butt. Rolling the edge
    # over the groove leaves five slightly compressed lips, not metal tabs.
    s=Stock('Tunnel seal • scarf')
    edge=[(484,-94),(489,-94),(491,-93.8),(492.5,-93.2),(493.1,-92.1),
          (493.2,-91.),(493.04,-89.4),(493.05,-88.2),(493.05,-87.55),
          (493.08,-87.35),(493.065,-87.15),(493.04,-86.95),(493.03,-86.),
          (493.04,-82.),
          (493.12,-79.),(493.33,-77.8),(493.18,-76.7),(492.94,-75.2),
          (492.4,-74.5),(490,-74.),(487,-74.)]
    start=rad(SPLICE)
    n=378
    arcs=[.00065,.00135,.0026,.0054]+[tau*j/n for j in range(1,n)]
    arcs+=[tau-v for v in reversed(arcs[:4])]
    rows=[]
    for r,z in edge:
        pts=[]
        for da in arcs:
            e=z+84
            # Skive crosses the parting flash at a bias. One lip is pinched
            # more tightly into the slot and the outer edge ripples.
            end=min(da,tau-da)
            near=1-base.ease(end/.022)
            tang=start+da+.00117*e+.00041*sin(.593*e+.74)*near
            tang+=.00026*near*(1 if da<pi else -1)*sin(.39*e)
            tang+=.00052*near*(1 if da<pi else -1)
            x=0.
            if r>492:
                for phi,w in CRIMPS:
                    a=(tang*360/tau-phi+180)%360-180
                    if abs(a)<1.6*w:
                        x+=.5*(1+cos(pi*a/(1.6*w)))
            off=1.07*x*sin((z+85)*.31)+.095*sin(tang*32+.11*e)+.13*cos(tang*19-.022*e)
            off+=near*(.36 if da>pi else -.12)*cos(.27*e)
            off+=.072*sin(109*tang+.24*e)+.044*cos(69*tang-.43*e)
            off-=.6*(1-base.ease(end/.004))
            # A remnant of flash along the edge of the extrusion,
            # irregularly trimmed and flattened where it was handled.
            shift=.0
            if -89.4<z<-86.:
                shift=.33*sin(tang*23)+.094*sin(tang*145)+near*(.34 if da>pi else -.31)
                if abs(z+87.26)<.19:
                    off+=max(0.,.13+.112*sin(tang*62)+.082*cos(tang*117)-.178*x)
            pts.append(polar(r+off,tang,z+.19*sin(tang*16)+x*(.58-.12*e)+shift))
        rows.append(s.add(pts))
    for j,(a,b) in enumerate(zip(rows,rows[1:])):
        for k in range(len(a)-1):
            m='gasket' if j<3 or edge[j][1]>=-76.7 else 'rubber'
            s.face((a[k],a[k+1],b[k+1],b[k]),m,smooth=True)
    for k in (0,-1):
        order=rows if k==0 else rows[::-1]
        s.face([r[k] for r in order],'gasket')
    s.finish(d)


def cut_plug(s,idx,coords,k,angles,i,v0,z0):
    """Radial locator. Cut out the wall under the annular bevel and
    return it around the inset fastener. No disc pasted over the lip."""
    rng=random.Random(7003+idx)
    theta=angles[i+1]
    zc=-29.86+rng.uniform(-.17,.17)
    n=24
    d=n//4
    cells=(i,i+1,i+2)
    def point(j,t):
        p,q=coords[k][j],coords[k+1][j]
        return polar(p[0],angles[j],p[1]+t*(q[1]-p[1]))
    from mathutils import Vector as Vec
    def across(x,v):
        h=x*(len(cells)-1)
        l=int(h)
        return Vec(point(i+l,v)).lerp(Vec(point(i+l+1,v)),h-l)
    outer=([across(j/d,0) for j in range(d)]+
           [point(i+2,j/d) for j in range(d)]+
           [across(1-j/d,1) if j else point(i+2,1) for j in range(d)]+
           [point(i,1-j/d) for j in range(d)])
    prev=s.add(outer)
    clock=rad(-71+idx*19+rng.uniform(-9,10))
    # Each mouth is narrower than the space between the two cuts.
    facet=idx in (0,1,2,3,4)
    mat='rim' if idx in (2,6,9) else 'tin'
    path=[(3.37,527,'band'),(3.03,526.87,'cut'),(2.86,526.58,'nickel'),(2.76,526.28,'sunken'),
          (2.56,526.28,'bore'),(2.49,526.57,'weather'),
          (2.20,526.8,'nickel')]
    if facet:
        path.extend([(1.24,526.80,mat),(1.02,526.47,'weather'),(1.01,524.75,'dark')])
    else:
        path.extend([(.55,526.80,mat),(.34,526.49,'tool')])
    def face(ids,m,norms=None):
        s.face(ids,m,norms)
        for vi in ids:
            x,y,z=s.v[vi]
            u=atan2(y,x)/tau
            s.uvs.extend((u+round(theta/tau-u),v0+z-z0*.001))
    for l,(r,rr,m) in enumerate(path):
        pts=[]
        for j in range(n):
            a=-.75*pi+j*tau/n
            h=r
            if facet and l>=7:
                # Four points per flat on each broach. Blend to the
                # indexed angle over the mouth of the spot face.
                a+=((clock+pi/6)%(pi/3)-pi/6)
                h*=cos(pi/6)/cos((j%4)*tau/n-pi/6)
            tang=theta+h*cos(a)/527
            pts.append(polar(rr,tang,zc+h*sin(a)))
        row=s.add(pts)
        for j in range(n):
            t=(j+1)%n
            ids=(prev[j],prev[t],row[t],row[j])
            ns=None
            if l==0:
                ns=[(x/hypot(x,y),y/hypot(x,y),0) for x,y,z in (s.v[p] for p in ids)]
            face(ids,m,ns)
        prev=row
    face(prev,'bore' if facet else 'peen')


def turn(d, name, profile, n=384, start=0., span=tau, grooves=False):
    # The forward arc fills the negative. Keep the angular pitch
    # through the profile silhouettes. Use fewer stations on the back half
    # of the solid flanges and on the enclosed returns.
    pitch = {
        'Ring lip • outer step':(300,104),
        'Dock rim • neck':(158,72),
        'Dock rim • root of flange':(164,76),
        'Tunnel seam • lap':(125,68),
    }.get(name)
    if pitch:
        start=rad(-127)
        n=sum(pitch)

    shell=Stock(name)
    section=fillets(profile)
    # Circumscribe the nominal bore. Even the midpoints of the
    # straight mesh chords should clear the diameter.
    if any(r==BORE for r,z,m,norm in section):
        half_pitch=pi/(2*min(pitch)) if pitch else span/(2*n)
        # Include the first fillet sample as well as the straight wall.
        # Three microns of margin covers rounding in the stock mesh.
        min_r=(BORE+.003)/cos(half_pitch)
        section=[(max(r,min_r),z,m,norm)
                 for r,z,m,norm in section]
    loop=span==tau
    angles=[start+span*i/n for i in range(n+int(not loop))]
    if pitch:
        front,back=pitch
        angles=[start+pi*j/front for j in range(front)]
        angles.extend(start+pi+pi*j/back for j in range(back))
    units=[(cos(a),sin(a)) for a in angles]
    active={}
    if grooves:
        coords,active=interrupted_grooves(section,angles)
        rings=[shell.add((r*x,r*y,z) for (x,y),(r,z) in zip(units,row)) for row in coords]
    else:
        rings=[shell.add((r*x,r*y,z) for x,y in units) for r,z,_,_ in section]
    # Cylindrical arc length across the tool profile, unwrapped at +X.
    y0=(section[0][0]+section[0][1])*.001
    # Twelve counterbores in the cylindrical wall between the two
    # grooves. Each consumes two cells of the radial grid.
    holes={}
    if grooves:
        for j in range(STATIONS):
            a=rad(-99.+30*j)
            ix=min(range(1,n-1),key=lambda i:abs(angles[i]-a))
            holes[ix-1]=j
            holes[ix]=-1
    for k,(p,q) in enumerate(zip(section,section[1:])):
        y1=y0+hypot(p[0]-q[0],p[1]-q[1])*.001
        r0,r1=rings[k:k+2]
        default=normal(p,q)
        (ar,az),(br,bz)=p[3] or default,q[3] or default
        A=[(ar*x,ar*y,az) for x,y in units]
        B=[(br*x,br*y,bz) for x,y in units]
        for i in range(n):
            j=(i+1)%len(units)
            mat=p[2]
            if grooves and p[1]<-33. and q[1]>-27. and i in holes:
                if holes[i]>=0:
                    cut_plug(shell,holes[i],coords,k,angles,i,y0,p[1])
                continue
            if k in active and k+1 in active:
                def cut_normal(ix):
                    dr,dz=normal(coords[k][ix],coords[k+1][ix])
                    x,y=units[ix]
                    return (dr*x,dr*y,dz)
                A[i]=B[i]=cut_normal(i)
                A[j]=B[j]=cut_normal(j)
                if active[k][i]+active[k][j]<.95:
                    mat='band'
            shell.face((r0[i],r0[j],r1[j],r1[i]),mat,(A[i],A[j],B[j],B[i]))
            u=angles[i]/tau
            v=(angles[j] if j else start+span)/tau
            shell.uvs.extend((u,y0,v,y0,v,y1,u,y1))
        y0=y1
    if not loop:
        shell.face([ring[0] for ring in rings],profile[0][2])
        shell.face([ring[-1] for ring in rings[::-1]],profile[-1][2])
        for side in (section,section[::-1]):
            for r,z,_,_ in side:
                shell.uvs.extend((r*.001,z*.001))
    return shell.finish(d,True)


def tunnel(d):
    # Shoulder follows shared.eagle ('Dock rim'). Return into the skin on
    # the roof. The upper shoulder takes a separate packing and circlip.
    turn(d,'Dock rim • neck',[
        (406,-410,'plate'),(530,-410,'plate'),(532,-387,'tool',.8),
        (532,-382,'skin',.6),(533,-280,'plate',3.5),(489,-235,'skin',4.5),
        (486,-226,'sunken',3),(486,-109,'plate',2),(484,-107,'grey',.4),
        (484,-91,'plate'),(489,-88,'plate',1),(489,-77,'cut',.8),
        (511,-62,'plate',1),(511,-55,'plate'),(410,-55,'inner'),
        (410,-404,'inner'),(406,-410,'inner')],288)
    turn(d,'Tunnel seam • lap',[
        (532,-329,'tool'),(535,-325,'plate',.65),(541,-318,'cut',1.3),
        (541,-311,'nickel',.9),(539,-310,'grey',.45),(539,-309,'plate'),
        (541,-308,'satin',.4),(540,-300,'skin',.9),(532,-298,'skin')],240)
    split_packing(d)
    turn(d,'Dock rim • root of flange',[
        (488,-78,'skin'),(498,-74,'anodise',1),(516,-63,'tin',2),
        (518,-60,'weather',.82),(518,-56,'bore',.49),(513,-54,'plate')],288)


def outer_return(d):
    """The wiping lip is soft. Its upper inside radius seats against
    the 515–516.8 mm break on Columbia. The small outward roll takes
    up the elastomer as the axial travel runs out. Dimensions in mm.
    Use the same 320 chord phases as the opposite ring at hard dock.
    """
    spring=.825
    free=[(515.08,-2.34),(517.12,-2.34),(517.44,-2.04),
          (517.68,-1.51),(517.79,-.93),(517.79,-.31),(517.69,.29),
          (517.37,.91),(516.93,1.39),(516.31,1.67),(515.79,1.76),
          (515.47,1.70),(515.31,1.58),(515.18,1.46),
          (515.12,1.17),(515.10,.66),(515.08,-.82)]
    seat=[(515.08,-2.34),(517.12,-2.34),(517.56,-2.02),
          (517.93,-1.54),(518.13,-.96),(518.16,-.42),(518.04,.19),
          (517.84,.59),(517.5,.94),(517.05,1.10),(516.60,1.14),
          (516.13,1.10),(515.67,.99),(515.38,.840),
          (515.16,.59),(515.10,.24),(515.08,-.82)]
    # One tangent on the toe is common to both sections, so that the
    # squeeze can be keyed directly from gap, even through a shutter.
    for profile,h in ((free,spring),(seat,0)):
        r=515.18 if h else 515.38
        profile[13]=(r,.46+(r-515)*31/30+h-.009)
    n=320
    s=Stock('Ring lip • outboard return')
    angles=[rad(60)+i*tau/n for i in range(n)]
    rings=[s.add(polar(r,t,z) for t in angles) for r,z in free]
    for j,row in enumerate(rings):
        join_loops(s,row,rings[(j+1)%len(rings)],'gasket' if j<3 or j>12 else 'rubber',True)
    o=s.finish(d)
    o.shape_key_add(name='DROGUE_Free')
    key=o.shape_key_add(name='DROGUE_Seated')
    keys=o.data.shape_keys
    keys.name='DROGUE_Collar compliance'
    for j,(r,z) in enumerate(seat):
        for i,t in enumerate(angles):
            key.data[j*n+i].co=metres(polar(r,t,z))

    @base.on_shot
    def compression(sid):
        keys.animation_data_clear()
        key.value=float(sid=='S6')
        if sid=='S5':
            for f in (0,*range(base.LOCK-10,base.LOCK+2),217):
                # The rigid motion has linear segments. Add a subframe
                # key where one crosses the free height of the lip.
                before=1000*base.gap(f-1)
                now=1000*base.gap(f)
                if now < spring < before:
                    key.value=0.
                    contact_at=f-1+(before-spring)/(before-now)
                    key.keyframe_insert('value',frame=contact_at)
                key.value=max(0.,1.-now/spring)
                key.keyframe_insert('value',frame=f)
            keys.animation_data.action.name='DROGUE_Outboard lip'
            base.linear(keys)


def ring_lip(d):
    # Stock is turned in two settings. Leave the relieved back edge and
    # compression witness narrow enough for the seat to be one clear line.
    grooves=[]
    for k,z in enumerate(TRACKS):
        # The two bright traces have different feeds.
        w=.79+.22*k
        grooves.extend([(527,z-.31*w,'band'), (526.91,z-.138*w,'arris'),
                        (526.88,z+.026*w,'roll'),(526.96,z+.18*w,'cut'),
                        (527,z+.32*w,'band')])
    # The crown on this bevel sees the advancing nose as the faces meet.
    # A separate small radius above it carries the direct highlight.
    turn(d,'Ring lip • outer step',[
        (495,-55,'plate'),(517,-55,'plate',.67),(526.7,-46,'tin',1.7),
        (526.7,-43.4,'cut',.26),(525.4,-42.4,'bore',.38),(525.4,-40.8,'cut',.3),
        (527,-39.6,'band',.35),*grooves,(527,-17.7,'roll',1.48,5),
        (523.41,-14.31,'roll',2.31,3),(519.72,-12.5,'band',.85),
        (518,-10.2,'anodise',.57),
        (518,-8.9,'skin'),(517.8,-8.22,'satin',.14,2),
        (518,-7.83,'arris',.22,2),(518,-3.2,'arris',.68),
        (517.1,-2.25,'tool',.21),(515,-2.25,'dark'),
        (515,-1.15,'cut'),
        (514.5,0,'satin',.18),(503,0,'grey'),(502,-1.35,'gasket'),
        (502,-3.6,'tool'),(495,-3.6,'cut')],480,grooves=True)
    # Keep the pressure seal inboard. A narrow elastomer return in the
    # relieved corner of the flange shows at the very edge of hard dock.
    outer_return(d)
    turn(d,'Ring lip • pressure land',[
        (495,-4,'cut'),(495,-1,'cut'),(494.7,0,'satin',.17),
        (492,0,'satin')],360)
    turn(d,'Ring lip • edge seal',[
        (494.96,-3,'rubber'),(501.9,-3,'gasket'),(501.9,-.38,'rubber',.28),
        (499.6,-.12,'gasket',.45),(498.8,-.66,'rubber'),
        (498,-.15,'rubber',.32),(494.98,-.28,'gasket',.23),
        (494.98,-3,'gasket')],192)
    turn(d,'Dock rim • bore lead',[
        (439.7,-.12,'cut'),(439.46,0,'satin'),(427,0,'cut'),(426,-1.1,'grey',.25),
        (426,-3,'bore'),(417,-3,'inner'),(417,-.4,'nickel',.25),
        (415.8,-.4,'satin',.48),(408.2,-13.8,'cut',1),(BORE,-19,'tin',1.6),
        (BORE,-24,'cut',.7),(409,-26,'dark',.48),
        (422,-26,'bore'),(422,-50,'dark'),(407,-50,'cut'),
        (BORE,-51,'inner',.38),(BORE,-56,'inner')],360)
    turn(d,'Inboard seal • knife returns',[
        (417.1,-4,'rubber'),(425.9,-4,'gasket'),(425.9,-.3,'gasket',.35),
        (422.7,-.15,'rubber',.72),(421.1,-1,'rubber',.5),
        (420,-.19,'rubber',.32),(417.1,-.24,'gasket',.43),
        (417.1,-4,'rubber')],192)


def funnel(d):
    # Original funnel depth and bore. Start the cone just outside the
    # recess, keep the passage circular to clear catches at any azimuth.
    turn(d,'Capture seal • liner',[
        (410,-56,'rubber'),(BORE,-56,'rubber'),(BORE,-80,'gasket',1.2),
        (409,-90,'gasket'),(413,-90,'gasket')],224)
    turn(d,'Drogue edge • rolled outer hem',[
        (407,-83,'tool'),(402,-83,'cut',1.1),(396,-85,'cut',.8),
        (391,-99,'tool',1.5),(394,-105,'plate')],208)
    turn(d,'Drogue • guide surface',[
        (399,-93,'funnel'),(394,-94,'funnel',2.5),
        (101,FLOOR+4,'inner',2),(95,FLOOR+3,'dark'),(94,FLOOR-1,'dark'),
        (106,FLOOR-1,'dark'),(401,-99,'funnel')],208)
    turn(d,'Well rim • throat',[
        (100,FLOOR+.9,'cut'),(99,FLOOR+5.3,'cut',.65),
        (95,FLOOR+7,'tool',.45),(90,FLOOR+7,'tool',.5),
        (86,FLOOR+4,'inner',.78),(86,FLOOR-2,'bore')],108)
    turn(d,'Capture well • bottom anvil',[
        (88,FLOOR-7,'dark'),(88,FLOOR,'bore'),(55,FLOOR,'dark'),
        (54.5,FLOOR-.5,'bore'),(52,FLOOR-.5,'dark'),
        (51.5,FLOOR,'grey'),(31,FLOOR,'tool'),(29,FLOOR,'dark')],108)
    # Flat central contact pad with no raised ridge at the pilot datum.
    d.kit.cyl('Anvil centre',(0,0,base.WELL-.001),.029,.002,
              d.mat['tool'],d.lm,n=108)
    ribs(d)


def ribs(d):
    # Soft run-out at both ends. Carry only a fine reflection up each crown.
    guides=Stock('Capture rib • runouts')
    for i in range(RIBS):
        a=(i+.5)*tau/RIBS
        prev=None
        for r,w,high in [(109,1,-.25),(112,3.1,1.),(117,5.,2.9),
                         (124,5.8,4.1),(136,5.9,4.5),(204,5.7,4.6),
                         (300,5.35,4.45),(368,5.04,4.1),(377,4.6,3.45),
                         (383,3.8,2.45),(387,2.5,.7),(389,.7,-.48)]:
            z=FLOOR+4+(r-101)*292/293
            section=[]
            for j in range(13):
                b=pi*(j/12-.5)
                section.append(axis(a,r,w*sin(b),z-.86+(high+.86)*cos(b)))
            row=guides.add(section)
            if prev:
                for j in range(12):
                    guides.face((prev[j],row[j],row[j+1],prev[j+1]),
                                'inner' if j in (5,6) else 'funnel',smooth=True)
            prev=row
    guides.finish(d)


def join_loops(s,a,b,mat,smooth=False):
    """Traverse a counterclockwise, then go to b. Use for turned and
    broached fittings, where a and b need not have identical outline."""
    for i in range(len(a)):
        j=(i+1)%len(a)
        s.face((a[i],a[j],b[j],b[i]),mat,smooth=smooth)


def rim_loop(s,a,r,z,rr,start=-pi*.75,n=32,sides=0,clocking=0):
    # Subdivide each hex flat so a round lead or recess can meet the hex.
    def point(t):
        if sides:
            t0=tau/sides
            rd=rr*cos(pi/sides)/cos((t-clocking)%t0 - t0*.5)
        else:
            rd=rr
        return axis(a,r+rd*cos(t),rd*sin(t),z)
    return s.add(point(start+tau*j/n) for j in range(n))


def drill(s,a,large):
    # One face quadrant around a hole. All lands have the same angular
    # division. Screw spot faces and the larger sockets are real bores.
    N=8
    da=tau/SEG
    rlo=439.6
    rhi=492
    r=465 if large else 482
    p=a-.5*N*da
    q=a+.5*N*da
    verts=([polar(rlo+i*(rhi-rlo)/N,p,0) for i in range(N)]+
           [polar(rhi,p+i*da,0) for i in range(N)]+
           [polar(rhi-i*(rhi-rlo)/N,q,0) for i in range(N)]+
           [polar(rlo,q-i*da,0) for i in range(N)])
    loop=s.add(verts)
    h=15.94 if large else 7.4
    dep=-8.8 if large else -4.2
    path=[(h,0,'satin'),(h-.52,-.48,'cut'),(h-.52,-.95,'grey'),
          (h-1.14,-.95,'nickel'),(h-1.42,-1.21,'tool'),
          (h-1.42,dep,'bore')]
    for rr,z,m in path:
        b=rim_loop(s,a,r,z,rr)
        join_loops(s,loop,b,m,m in ('grey','bore'))
        loop=b
    s.face(loop,'bore')


def stud(s, a, i, rng):
    # Captive hex on a dark washer. Wrench flats get a few bright edges.
    t=rad(rng.uniform(-24,24))
    A=lambda z,r:rim_loop(s,a,465,z,r,start=t,n=24)
    a0=A(-8.85,13.98)
    for z,r,m in ((-6.25,13.98,'tool'),(-5.84,13.54,'shim'),(-5.84,8.45,'grey')):
        b=A(z,r)
        join_loops(s,a0,b,m)
        a0=b
    P=lambda z,r:s.add(axis(a,465+r*cos(t+j*tau/6),r*sin(t+j*tau/6),z) for j in range(6))
    a0=P(-6,12.84)
    for z,r,m in ((-1.55,12.84,'tool'),(-.41,11.64,'cut')):
        b=P(z,r)
        join_loops(s,a0,b,m)
        a0=b
        if i in FLATS and m=='cut':
            if 'nickel' not in s.materials:
                s.materials.append('nickel')
            s.m[-(i%6+1)]=s.materials.index('nickel')
    s.face(a0,'tin' if i in FLATS else 'dark')


def socket_screw(s,a,index,rng):
    # Broached hexagonal drive and a circular spot face, 0.26 mm under.
    theta=rad(rng.uniform(-7,7)+REINDEX.get(index,0))
    def section(r,z,hexagon):
        return rim_loop(s,a,482,z,r,start=theta,n=24,sides=6 if hexagon else 0,clocking=theta)
    loop=section(4.95,-4.36,False)
    for r,z,h,m in [(5.40,-2.6,0,'grey'),(5.40,-.85,0,'cut'),(4.97,-.27,0,'nickel'),
                    (2.40,-.27,1,'satin'),(2.04,-.57,1,'grey'),(2.04,-2.8,1,'dark')]:
        b=section(r,z,h)
        join_loops(s,loop,b,m)
        loop=b
    s.face(loop,'bore')


def faceplate(d):
    face=Stock('Dock rim • ground face')
    large=Stock('Latch stud • flush hexes')
    small=Stock('Ring fastener • socket screws')
    rng=random.Random(SEED)
    da=tau/SEG
    for i in range(STATIONS):
        a=i*TAU_STN
        drill(face,a,True)
        stud(large,a,i,rng)
        for j in range(SCREWS_PER):
            b=a+(j*2-1)*da*8
            drill(face,b,False)
            socket_screw(small,b,i*SCREWS_PER+j,rng)
        rail=[face.add((polar(492,a+j*da,0),polar(439.6,a+j*da,0))) for j in range(12,SECT-12+1)]
        for l,r in zip(rail,rail[1:]):
            face.face((l[0],r[0],r[1],l[1]),'satin')
    # Turn down the inner edge. The bevel laps over the shoulder.
    a=face.add(polar(439.6,i*da,-.29) for i in range(SEG))
    b=face.add(polar(439.6,i*da,0) for i in range(SEG))
    join_loops(face,b,a,'cut',True)
    for s in (face,large,small):
        s.finish(d)


def seats(d):
    """Twelve openings face the active latches at half stations. Inset
    pins stay inside their rebates. The faces above take the closing load.
    """
    pins=Stock('Receiver • trunnions')
    for i in range(STATIONS):
        a=i*TAU_STN
        t=a+TAU_STN/2
        bridge(d,a,i)
        # The arc is eccentric to the straight pin. Seat the journals
        # 4 mm into either side cheek at the two ends.
        prev=None
        path=[(-30,5.0,'dark'),(-25.4,5.0,'dark'),(-25.4,7.4,'grey'),
              (-24.7,7.72,'tool'),(-21.5,7.72,'dark'),(-21.2,7.35,'grey'),
              (-21.2,5.55,'bore'),(-18.45,5.55,'dark'),(-18.45,6.78,'cut'),
              (-17.8,7.1,'tool'),(17.8,7.1,'tool'),(18.45,6.78,'cut'),
              (18.45,5.55,'grey'),(21.2,5.55,'bore'),(21.2,7.35,'grey'),
              (21.5,7.72,'dark'),(24.7,7.72,'tool'),(25.4,7.4,'grey'),
              (25.4,5,'dark'),(30,5,'dark')]
        for y,r,m in path:
            if y==17.8:
                # Contact flats on the twelve cross-pins. The working
                # diameter and pocket positions are unchanged.
                m=('tin','rim','head','straw','rim','tin')[i%6]
            elif abs(y)==21.5:
                m='spring'
            b=pins.add(axis(t,414.35+r*cos(tau*j/24),y,-37.1-r*sin(tau*j/24))
                       for j in range(24))
            if prev:
                join_loops(pins,prev,b,m,True)
                if y==17.8:
                    # Two or three polished flats, clocked by the drill.
                    phase=(i*5+9)%6
                    if 'cut' not in pins.materials: pins.materials.append('cut')
                    if 'weather' not in pins.materials: pins.materials.append('weather')
                    for q in range(2+i%2):
                        pins.m[-24+7+phase+q]=pins.materials.index('cut')
                    pins.m[-24+15+phase]=pins.materials.index('weather')
            else:
                pins.face(b[::-1],'dark')
            prev=b
        pins.face(prev,'dark')
    me=pins.finish(d).data
    me.set_sharp_from_angle(angle=rad(18))


def retaining_screw(block,lo,hi,j,theta,i):
    # One small counterbore in a receiver cheek. Chords over the bore
    # are deliberately short so even the heel of the screw clears it.
    n=20
    def pt(p,q,t):
        x=Vector(block.v[p])
        return x.lerp(Vector(block.v[q]),t)*1000
    def row_edge(l,k):
        h=k*.4
        m=j-1+int(h)
        return pt(l[m],l[m+1],h-int(h))
    front=([row_edge(lo,k) for k in range(5)]+
           [pt(lo[j+1],hi[j+1],k/5) for k in range(5)]+
           [row_edge(hi,5-k) for k in range(5)]+
           [pt(hi[j-1],lo[j-1],k/5) for k in range(5)])
    a=block.add(front)
    m='rim' if (i+j)%3 else 'tin'
    idx=(i*2+(j>10))%5
    path=[(5.44,406.02,'inner'),(4.82,406.47,'cut'),(4.76,407.22,'dark'),
          (4.18,407.22,'tool'),(4.11,406.79,'grey'),(3.66,406.43,'nickel'),
          (1.9,406.43,m),(1.45,406.98,'grey')]
    z=-38.15+.31*cos(i+j)
    angle=(i*1.34+j*.89)%pi
    for c,(r,R,mat) in enumerate(path):
        points=[]
        for k in range(n):
            t=-pi*.75+tau*k/n
            y=r*cos(t)
            up=r*sin(t)
            if c>=6 and idx<3:
                # Obround drive slots, with a different clocking on
                # each screw. Ease into their edges from the whole face.
                scale=hypot(cos(t-angle)/1.12,sin(t-angle)/.44)
                y/=scale
                up/=scale
            points.append(polar(R,theta+y/406.,z-up))
        b=block.add(points)
        join_loops(block,a,b,mat,c in (2,3,4))
        a=b
    block.face(a,'bore')


def bridge(d,a,i):
    # Close the side cheeks against the rabbet floor. Rounded milling
    # runouts cut the slot corners in both the axial and radial directions.
    block=Stock('Receiver • bridge %02d'%(i+1))
    profile=fillets([(422.25,-26.18,'grey'),(410,-26.18,'cut'),
                     (BORE+.02,-28,'inner',.9),
                     (BORE+.02,-48,'dark',.7),
                     (410,-49.82,'tool'),(422.25,-49.82,'grey')])
    half=.20
    steps=[-.20,-.1996,-.1987,-.1977]+[-.195+j*.39/24 for j in range(25)]
    steps+=[.1977,.1987,.1996,.20]
    rows=[]
    for r,z,m,norm in profile:
        pts=[]
        for dt in steps:
            off=abs(dt)/half
            bias=base.ease((off-.95)/.05)
            rad_in=r+(.84*base.ease((off-.99)*100.) if r<407 else 0.)
            # A cutter of finite radius leaves a small fillet in the
            # corner of each opening. At the pin the front returns cleanly.
            ext=base.ease((abs(z+38)-7.)/5.)
            pts.append(polar(rad_in,a+dt+(.0061 if dt>0 else -.0061)*bias*ext,z))
        rows.append(block.add(pts))
    for k,lo in enumerate(rows):
        hi=rows[(k+1)%len(rows)]
        for j in range(1,len(steps)):
            if profile[k][1]>-31 and profile[(k+1)%len(rows)][1]<-45 and profile[k][0]<407:
                if j in (6,26):
                    retaining_screw(block,lo,hi,j,a+steps[j],i)
                    continue
                if j in (7,27): continue
            block.face((lo[j-1],lo[j],hi[j],hi[j-1]),profile[k][2],smooth=True)
    block.face([r[0] for r in rows],'grey')
    block.face([r[-1] for r in rows[::-1]],'grey')
    me=block.finish(d).data
    me.set_sharp_from_angle(angle=rad(28))


# Local +X outward, +Y along the collar, Z along the docking axis.
# The shoulder of the key continues up behind the packing under the lip.
TAB_Z = -146.
PITCH = 61.2
BOLT_R = 10.94
FLAT = BOLT_R*cos(pi/6)
DRILL_R = 528.45
WIRE_R = .405
WIRE_TURNS = (11,10,11,10)
TOOL_PASSES = (1,0,0,0,0,0,2,2)


def forged(s,t,edge,x0,x1,bevel,side,face,edge_m,z0=TAB_Z):
    """Chamfered pressing from a CCW outline of (u,z[,corner trim]).
    The face of a key is milled flat. No normal averaging into that face.
    """
    outline=[]
    poly=[Vector(p[:2]) for p in edge]
    for i,p in enumerate(poly):
        trim=edge[i][2] if len(edge[i])>2 else 0
        if trim:
            a=p+trim*(poly[i-1]-p).normalized()
            b=p+trim*(poly[(i+1)%len(poly)]-p).normalized()
            for k in range(7):
                f=k/6
                outline.append((1-f)**2*a+2*(1-f)*f*p+f*f*b)
        else:
            outline.append(p)
    offs=[]
    for i,p in enumerate(outline):
        n=(p-outline[i-1]).normalized()
        m=(outline[(i+1)%len(outline)]-p).normalized()
        offs.append(Vector((-m.y-n.y,m.x+n.x))/(1+m.dot(n)))
    loop=None
    for x,z,m in [(x0,bevel*.35,side),(x0+bevel*.35,0,side),
                  (x1-bevel,0,side),(x1-.26*bevel,.31*bevel,edge_m),
                  (x1,bevel,edge_m)]:
        b=s.add(axis(t,x,p.x,z0+p.y) for p in (u+z*v for u,v in zip(outline,offs)))
        if loop is None:
            s.face(b[::-1],side)
        else:
            join_loops(s,loop,b,m)
        loop=b
    s.face(b,face)


def skin_button(s,theta,z,idx,rng):
    # A small dressed rivet with a rolled seat and a shallow crown.
    n=18
    across=rng.uniform(2.61,3.06)
    bias=rng.uniform(-.13,.13)
    mat=('tin','skin','skin2','button','rim')[rng.randrange(5)]
    pitch=rng.uniform(-.048,.048)
    stamp=idx in (3,7,11,12,18,22,23,34,37,44,48)
    path=[(1.17,-.35,'dark'),(1.17,.025,'tool'),(1.04,.097,'sunken'),
          (.93,.26,'cut'),(.83,.32,mat)]
    if stamp:
        path.extend([(.215,.34,mat),(.127,.224,'weather')])
    prev=None
    for j,(rr,h,m) in enumerate(path):
        pts=[]
        for k in range(n):
            a=tau*k/n
            y=rr*across*cos(a)
            rr1=rr*across*sin(a)
            x=486.665+h+pitch*cos(a)+.52*bias
            pts.append(polar(x,theta+y/486.7,z+rr1))
        b=s.add(pts)
        if prev:
            join_loops(s,prev,b,m)
        prev=b
    s.face(prev,'tool' if stamp else mat)


def skirt_jacket(d):
    """Thin external cover. Dress the actual local seams, never drill
    the underlying pressure wall. Each return tucks under the shoulder."""
    # Two near splits break up the exposed skins beside the keeper.
    spans=[-119.7,-76.6,-42.6,-3.5,35.7,76.4,116.5,161.1,202.,240.3]
    for index,(a,b) in enumerate(zip(spans,spans[1:])):
        # An oblique join and slightly uneven relief at the folded edges.
        stock=Stock('Tunnel jacket • skin %02d'%(index+1))
        mat=['skin','skin2','skin','skin','skin2'][index%5]
        n=52 if index<4 else 21
        aa=rad(a)+.00137
        bb=rad(b)-.00137
        ts=[0.,.00073,.0026,.007]+[i/n for i in range(1,n)]+[.993,.9974,.99927,1.]
        path=[(485.81,-224.85),(486.38,-224.74),(486.62,-224.44),
              (486.69,-223.4),(486.68,-111.52),(486.52,-110.91),
              (486.27,-110.54),(485.86,-110.46)]
        rows=[]
        for j,(r,z) in enumerate(path):
            pts=[]
            for f in ts:
                t=aa+f*(bb-aa)
                u=t+.000044*(z+152)+.00018*sin(z*.16+t*17)
                # End flanges roll down partway to the backing.
                relief=(.27 if f<.5 else .34)*(1-base.ease(min(f,1-f)/.0034))
                relief+=.038*sin(t*105+.08*z)+.021*cos(t*181+index)
                pts.append(polar(r-relief,u,z+.19*sin(28*t)+.065*sin(index+107*t)))
            rows.append(stock.add(pts))
        for j,(lo,hi) in enumerate(zip(rows,rows[1:])):
            for k in range(len(ts)-1):
                m=mat if 1<=j<=5 else 'weather'
                if k in (0,len(ts)-2): m='rim'
                if j in (1,5): m='tin'
                stock.face((lo[k],lo[k+1],hi[k+1],hi[k]),m,smooth=True)
        stock.face([r[0] for r in rows],'dark')
        stock.face([r[-1] for r in rows[::-1]],'dark')
        me=stock.finish(d).data
        me.set_sharp_from_angle(angle=rad(22))
    # A pair of closer fixings at each split. Stagger the line slightly
    # as it passes under the keeper. 22–26 mm spacing at the edges.
    rng=random.Random(SEED+725)
    buttons=Stock('Tunnel jacket • flush rivets')
    idx=0
    for j,(a,b) in enumerate(zip(spans,spans[1:])):
        if j>3:
            break
        for k in range(13):
            t=a+1.18+(b-a-2.36)*k/12+rng.uniform(-.081,.081)
            if abs((t+105)%90-45)<8.1: continue
            z=-122.1+rng.uniform(-.42,.42)
            skin_button(buttons,rad(t),z,idx,rng)
            idx+=1
    for t in (-76.6,-42.6,-3.5):
        for k in range(4):
            z=-145.-k*22.72+rng.uniform(-.57,.57)
            skin_button(buttons,rad(t+1.01+.0025*(z+152)),z,idx,rng)
            idx+=1
    buttons.finish(d)


def tabs(d):
    # Paired packing shims are just visible beyond the feet of the key.
    seat=Stock('Tunnel tab • saddle and spline')
    packs=Stock('Shim • laminated packs')
    for i in range(TABS):
        t=TAU_STN+i*tau/TABS
        forged(seat,t,[(-55,-21,3),(-39,-38,2),(38,-38,3),(55,-21,3),
                 (55,31,5),(46,39,3),(-45,39,4),(-55,29,5)],
               480,492.1,1.05,'grey','flats','cut')
        for j in range(RETAINERS_PER):
            y=(-1+2*j)*PITCH*.5
            slot=i*RETAINERS_PER+j
            m='dark' if slot in DARK_SHIMS else 'shim'
            wrench_marks(seat,t,y,slot)
            edge=[(y+k,h,r) for k,h,r in [(-22,-22,2),(-12,-32,1.3),(12,-32,1),
                      (22,-22,2),(22,19,2.5),(16,27,1.8),(-18,27,1.5),(-22,23,2)]]
            forged(packs,t,edge,492.05,494.2,.38,'dark',m,'grey')
            forged(packs,t,[(u+.25,v-.45,f) for u,v,f in edge],494.2,495.08,.16,m,m,m)
        # A dog-legged side outline and run-outs where the end mills leave.
        forged(seat,t,[(-49,-15,4),(-41,-24,4),(-24,-24,3),(-15,-19,4),
                   (15,-19,3),(24,-24,4),(40,-24,4),(49,-15,3),
                   (49,14,5),(43,22,4),(23,22,4),(16,30,3),(16,41,3),
                   (-16,41,3),(-16,30,4),(-23,22,4),(-43,22,4),(-49,14,5)],
               495.06,519.78,1.12,'tool','reed' if i==3 else 'key','flats')
        forged(seat,t,[(-12,32,2),(12,32,2),(12,57,3),(-12,57,3)],
               490.4,512.5,.88,'grey','plate','cut')
        # Thin keeper bears on the end of the key.
        forged(seat,t,[(-14.2,37,2),(14.2,37,2),(14.2,42,1.2),
                       (9,46,1),(9,50,1),(-9,50,1),(-9,46,1),(-14.2,42,1)],
               511.8,515,.40,'dark','grey','cut')
    # Smooth the inside radii only. Keep the lathe flats crisp.
    ob=seat.finish(d)
    me=ob.data
    me.set_sharp_from_angle(angle=rad(24))
    me.polygons.foreach_set('use_smooth',[p.loop_total==4 for p in me.polygons])
    me.update()
    packs.finish(d)


def wrench_marks(s,t,y,idx):
    """Arcs of bare metal from the socket's lip skimming the key.
    Taper the scuffs into the original finish. A second pass made as
    the tool was removed has its own centre and runs out sooner.
    """
    rng=random.Random(SEED+379+idx)
    for j in range(TOOL_PASSES[idx]):
        start=rng.uniform(0,tau)
        span=rng.uniform(1.17,2.36)/(1+j)
        r0=15.68+j*.84
        for r,w,mat in ((r0,.19,'glaze'),(r0+.31,.071,'tool'),(r0+.46,.054,'flats')):
            prev=None
            offset=rng.uniform(.01,.21)
            for k in range(15):
                u=k/14
                theta=start+offset+span*u
                shift=-.14+.46*u+.023*sin(17*u)
                hw=w*sin(pi*u)**.54*rng.uniform(.57,1.25)
                row=s.add(axis(t,x,y+rd*cos(theta),TAB_Z+rd*sin(theta))
                          for x,rd in [(519.757,r+shift-hw*1.5),
                                     (519.804,r+shift-hw),
                                     (519.81,r+shift+hw),
                                     (519.76,r+shift+hw*1.2)])
                if prev:
                    for h,m in enumerate(('flats',mat,'cut')):
                        s.face((prev[h],prev[h+1],row[h+1],row[h]),m)
                prev=row


def retainers(s,t,y,beta,idx):
    """Belleville washer with a rolled lip, drilled hex cap. Two flats
    have coaxial holes. The head blends into a shallow circular recess."""
    def pt(x,u,v):
        return axis(t,x,y+u,TAB_Z+v)
    def arc(x,r,n=60 if idx>=6 else 36,hexagon=False):
        pts=[]
        for i in range(n):
            a=beta-pi/6+i*tau/n
            h=r*cos(pi/6)/cos((a-beta+pi/6)%(pi/3)-pi/6) if hexagon else r
            pts.append(pt(x,h*cos(a),h*sin(a)))
        return s.add(pts)

    def barrel(profile):
        a=arc(*profile[0])
        for x,r,m in profile[1:]:
            b=arc(x,r)
            join_loops(s,a,b,m,m in ('grey','dark'))
            a=b

    barrel([(519.6,15.10),(520.34,15.07,'dark'),(520.77,14.56,'grey'),
            (520.77,13.98,'tool'),(521.12,13.98,'grey'),(521.71,13.14,'spring'),
            (521.98,12.58,'spring'),(522.05,12.33,'flats'),
            (522.05,11.6,'spring'),(521.82,7.25,'dark')])
    barrel([(521.71,10.9),(522.45,11.18,'dark'),(522.78,10.3,'spring'),
            (522.78,8,'tool')])
    # Wrench flats. Machine a hole and an entrance chamfer into both
    # the front and back flats. The safety wire turns through this bore.
    holeloops=[]
    for k in range(6):
        a=beta+k*pi/3
        def flat(x,u):
            return pt(x,FLAT*cos(a)-u*sin(a),FLAT*sin(a)+u*cos(a))
        h=BOLT_R*.5
        x0,x1=522.68,531.63
        m='stainless' if idx==7 else ('spring' if (idx+k)%4 else 'flats')
        if (idx,k) in ((6,5),(6,4),(7,1),(7,2),(0,2),(1,4)):
            # Bare flats left where the socket engaged. Stop before the
            # outside corners. Leave the drilled flats unaltered.
            m='nickel'
        if k%3:
            s.face(s.add((flat(x0,-h),flat(x0,h),flat(x1,h),flat(x1,-h))),m)
            continue
        n=5
        verts=([flat(x0,-h+2*h*j/n) for j in range(n)]+
               [flat(x0+(x1-x0)*j/n,h) for j in range(n)]+
               [flat(x1,h-2*h*j/n) for j in range(n)]+
               [flat(x1-(x1-x0)*j/n,-h) for j in range(n)])
        loop=s.add(verts)
        for r,mat in ((1.82,m),(1.19,'grey')):
            b=s.add(flat(DRILL_R+r*sin(u),r*cos(u)) for u in
                     (-pi*.75+tau*j/(4*n) for j in range(4*n)))
            if mat=='grey':
                for j in b:
                    s.v[j]=tuple(p-q*.00044 for p,q in zip(s.v[j],
                                axis(t,0,cos(a),sin(a))))
            join_loops(s,loop,b,mat)
            loop=b
        holeloops.append(loop)
    # Behind the wire the inside of the drilled head is in shade.
    a,b=holeloops
    join_loops(s,a,[b[(5-i)%20] for i in range(20)],'bore',True)

    cap=arc(x1,BOLT_R,hexagon=True)
    for x,r,m in [(532.21,9.22,'satin'),(532.41,8.71,'spring'),
                  (532.41,6.99,'head'),(531.97,6.65,'tool'),
                  (532.09,6.35,'cut')]:
        b=arc(x,r)
        join_loops(s,cap,b,'stainless' if idx==7 and m=='head' else m)
        cap=b
    # Two lots of retainers. A shallow dished centre and a tiny
    # turned centre mark on just a few of the heads from one lot.
    if idx in (1,2,5,6):
        for x,r,m in [(532.09,5.41,'head'),(532.01,5.32,'flats'),
                      (531.98,4.96,'dish'),(531.98,1.31,'dish'),
                      (531.97,1.11,'head'),(531.93,.61,'tool'),
                      (531.68,.38,'peen')]:
            b=arc(x,r)
            join_loops(s,cap,b,m)
            cap=b
        s.face(cap,'peen')
    else:
        if idx==7:
            # The replacement lot had a narrower finish pass. Its face
            # is unpunched. Stop the tool inside the lacquered witness.
            for x,r,m in [(532.09,5.67,'stainless'),(532.032,5.51,'flats'),
                          (532.012,5.36,'tool'),(532.066,5.21,'spring'),
                          (532.066,3.92,'stainless'),(532.05,3.78,'spring')]:
                b=arc(x,r)
                join_loops(s,cap,b,m)
                cap=b
            s.face(cap,'stainless')
        else:
            s.face(cap,'head')
    s.face(arc(522.68,BOLT_R,hexagon=True)[::-1],'dark')
    # Three short cold-forged index ribs left on the outer rim.
    for j in range(3):
        a=beta+pi/6+j*tau/3
        loop=None
        for z,l,w in [(532.38,.85,.355),(532.62,.72,.184)]:
            b=s.add(pt(z,(7.85+u*l)*cos(a)-v*w*sin(a),(7.85+u*l)*sin(a)+v*w*cos(a))
                    for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)])
            if loop:
                join_loops(s,loop,b,'satin')
            loop=b
        s.face(loop,'cut')
    # Trace of two passes of the box wrench, scattered rather than
    # equally spaced ticks. A scuff changes the luster, not the outline.
    rng=random.Random(SEED+idx)
    for j in range(2+idx%3):
        t0=beta+rng.choice((2.,4.,5.))*pi/3+rng.uniform(-.3,.3)
        r0=rng.uniform(7.14,7.94)
        duration=rng.uniform(.19,.61)
        slant=rng.uniform(-.62,.62)
        m=rng.choice(('bright','glaze','tool'))
        prev=None
        for k in range(9):
            u=k/8
            theta=t0+duration*u
            w=.009+rng.uniform(.052,.13)*sin(pi*u)
            r=r0+slant*u+.024*sin(8*u)
            b=s.add(pt(532.427,rd*cos(theta),rd*sin(theta)) for rd in (r+w,r-w))
            if prev:
                s.face((prev[0],b[0],b[1],prev[1]),m)
            prev=b


def pipe(s,points,r,mat,n=7):
    """Form a round wire about the neutral line. No curves to load at render."""
    path=[Vector(p) for p in points]
    prev=None
    for j,v in enumerate(path):
        u=(path[min(len(path)-1,j+1)]-path[max(j-1,0)]).normalized()
        x = u.orthogonal().normalized() if not j else (x-u*u.dot(x)).normalized()
        y=u.cross(x)
        b=s.add(v+x*(r*cos(i*tau/n))+y*(r*sin(i*tau/n)) for i in range(n))
        if prev:
            join_loops(s,prev,b,mat,True)
        else:
            s.face(b[::-1],mat)
        prev=b
    s.face(b,mat)


def skims(d):
    """Skin-deep tracks of a socket arriving on the retainer from one
    side and being pulled away. Keep the centre under the wire quiet."""
    s=Stock('Latch • sleeve marks')
    rng=random.Random(SEED+15)
    for y,z,length,rise,n in ((9.6,13.3,11.3,8.1,4),(-13.,.2,7.5,-4.,2),
                              (14.,-10.7,9.,-5.,3),(-3.,32.4,11.,-.4,4)):
        for j in range(n):
            prev=None
            offset=rng.uniform(-1.25,1.25)
            size=rng.uniform(.49,1.)
            w=rng.uniform(.061,.147)
            m=rng.choice(('glaze','tin','scoured','head'))
            for k in range(17):
                f=k/16
                q=y+size*length*(f-.5)+.43*offset
                h=z+size*rise*(f-.5)+.15*sin(f*pi)+.018*sin(13*f)+offset
                width=w*max(.012,sin(f*pi))**.57*rng.uniform(.76,1.16)
                row=s.add(axis(rad(-60),x,q,TAB_Z+h+b*width) for x,b in
                          ((519.749,-1.),(519.802,-.57),(519.808,.6),(519.75,1.)))
                if prev:
                    for r,mat in enumerate(('weather',m,'flats')):
                        s.face((prev[r],row[r],row[r+1],prev[r+1]),mat)
                prev=row
    s.finish(d)


def torque_check(d):
    """Two different checks of the bolt seating, one per visible key.
    Match each dab to the rolled spring washer and land. A smear left
    on the head stops short of the drilled hole and the wire itself."""
    s=Stock('Latch • inspection lacquer')
    rng=random.Random(31511)
    for i,j,phase in [(3,1,-26.),(0,0,146.)]:
        t=TAU_STN+i*tau/TABS
        a=rad(phase)
        y=(2*j-1)*PITCH*.5
        def trail(course,mat,w,lean):
            prev=None
            for idx,(x,r,h,depth) in enumerate(course):
                f=idx/(len(course)-1)
                pts=[]
                for k in range(9):
                    v=k/4.-1.
                    u=(v*w*h+.11*sin(f*12.6)+lean*(f-.5))
                    u+=rng.uniform(-.10,.1)
                    bump=depth*(1.-v*v)**.61
                    width=r+.09*sin(v*5.)+.05*rng.uniform(-1,1)
                    px=x+bump-.055*v*v
                    pts.append(axis(t,px,y+width*cos(a)-u*sin(a),
                                    TAB_Z+width*sin(a)+u*cos(a)))
                row=s.add(pts)
                if prev:
                    for k in range(8):
                        s.face((prev[k],row[k],row[k+1],prev[k+1]),
                               mat if k not in (0,7) else 'lacquer',smooth=True)
                prev=row
        trail([(521.76,11.74,.12,.03),(522.04,12,.53,.15),
               (522.,12.49,.86,.32),(521.76,13.,.97,.51),
               (521.33,13.68,1.,.52),(520.94,14.03,.93,.56),
               (520.72,14.52,1.,.45),(520.29,15.,1.13,.48),
               (519.97,15.12,1.04,.51),(519.73,15.47,.97,.63),
               (519.76,15.91,.95,.51),(519.75,16.65,.87,.34),
               (519.74,17.13,.65,.33),(519.70,17.53,.46,.15),
               (519.62,17.68,.14,.03)],'stripe',1.54 if i else 1.21,.21)
        # Second stroke, fine break where the brush passed a step.
        trail([(531.89,4.22,.05,.07),(532.05,4.73,.62,.26),
               (532.04,5.38,.71,.24),(532.08,6.11,.64,.15),
               (532.01,6.55,.79,.21),(532.36,6.98,.93,.24),
               (532.39,7.33,1.,.27),(532.38,8.58,.98,.26),
               (532.11,9.23,.92,.36),(531.57,9.61,.52,.24),
               (531.45,9.70,.09,.07)],'lacquer',1.08 if i else .85,-.37)
    s.finish(d)


def wires(d):
    bolts=Stock('Latch • drilled retainers')
    ties=Stock('Lock wire • double twists')
    rng=random.Random(SEED+602)
    for i in range(TABS):
        t=TAU_STN+i*tau/TABS
        theta=[rad(rng.uniform(42,63)),rad(rng.uniform(43,62))+pi]
        if i==3:
            theta=[rad(46.5),rad(233.)]
        # A single length of .032-inch stainless wire. The closed end
        # bends through the first head, the cut tails turn under the second.
        # Keep the two legs distinct both at the start of the twist and
        # where the straight strand enters the chamfer of the drilling.
        ends=[]
        tails=[]
        pitch=WIRE_R+.014
        for j,a in enumerate(theta):
            y=(2*j-1)*PITCH*.5
            retainers(bolts,t,y,a,i*2+j)
            def pt(b,r,h=0):
                return Vector((DRILL_R+h,y+r*cos(b),TAB_Z+r*sin(b)))

            offset=pitch if j else 0.
            start=pt(a+pi,FLAT+.43,-offset)
            straight=[start,pt(a+pi,FLAT-1.1,-offset),
                      pt(a,FLAT-.48,-pitch),pt(a,FLAT+1.33,-pitch)]
            wrap=[pt(a+pi,FLAT+.43,offset),pt(a+pi-.104,FLAT+.51,offset+.1)]
            for k in (2,1,0):
                b=a+(k+.5)*pi/3
                # Slight lift over the box-wrench flats.
                for f in (.046,0,-.046):
                    h=.17+.42*sin(a+k+f)
                    wrap.append(pt(b+f,BOLT_R+.61-abs(f)*4.35,h))
            wrap.extend((pt(a+.162,FLAT+.65,pitch+.18),
                         pt(a+.061,FLAT+.81,pitch+.14),
                         pt(a,FLAT+1.33,pitch)))
            ends.append((straight,wrap))
            if j:
                # Fold a short twisted tail down clear of the wrench
                # corner. Leave a little space above the cupped washer.
                for w in (-1,1):
                    pts=[pt(a+pi,FLAT+.43,w*pitch),pt(a+pi,FLAT+1.32,w*pitch),
                         pt(a+pi+.024,FLAT+2.30,w*pitch)]
                    for k in range(38):
                        f=k/37
                        b=a+pi+.055+1.13*f
                        h=w*pitch*cos(6*pi*f)-4.09*f*f
                        pts.append(pt(b,12.71+.72*sin(pi*f)+pitch*w*sin(6*pi*f),h))
                    tails.append(pts)
        a,b=(v[0][-1]+Vector((pitch,0,0)) for v in ends)
        ex=Vector((1,0,0))
        ortho=(b-a).cross(ex).normalized()
        turns=WIRE_TURNS[i]
        paths=[]
        for k in (0,1):
            path=list(ends[0][k])
            samples=turns*(15 if i==3 else 9)
            for u in range(1,samples):
                f=u/samples
                # Slight variation of pitch under the pliers, slack
                # removed at the flats, one shallow bow in the span.
                q=tau*turns*f+.46*sin(tau*2*f)+.23*sin(tau*5*f)
                p=a.lerp(b,f)
                p+=.85*ex*sin(pi*f)+.65*ortho*sin(tau*f+.14)*sin(pi*f)
                path.append(p+pitch*(2*k-1)*(ex*cos(q)+ortho*sin(q)))
            path+=list(reversed(ends[1][k]))+tails[k][1:]
            paths.append(path)
        wire=paths[0][::-1]+paths[1][1:]
        pipe(ties,[axis(t,*p) for p in wire],WIRE_R,'wire',7 if i==3 else 5)
    ob=bolts.finish(d)
    me=ob.data
    me.set_sharp_from_angle(angle=rad(5.45))
    me.polygons.foreach_set('use_smooth',[p.loop_total==4 for p in me.polygons])
    me.update()
    ties.finish(d)
    clamp_eyes(d)


def clamp_eyes(d):
    # Two short ties at the split of the root band, on low pressed ears.
    # Keep the lower hardware behind the plane of the key.
    eyes=Stock('Tunnel seam • clamp ears')
    ties=Stock('Lock wire • clamp')
    for i in range(WIRES-TABS):
        t=rad(9+180*i)
        z=-310.
        for sign in (-1,1):
            c=sign*16
            edge=[(c+v,w,q) for v,w,q in ((-6,-7,1.25),(6,-7,1.25),(6,4.2,1.4),
                                (3.9,7,1.1),(-3.9,7,1.1),(-6,4.2,1.4))]
            forged(eyes,t,edge,538.8,543,.60,'dark','plate','satin',z)
            prev=None
            for x,r,m in [(542.94,4.51,'dark'),(543.6,4.51,'tool'),
                          (543.9,3.74,'cut'),(545.8,3.74,'grey'),
                          (546.3,3.31,'satin'),(546.3,1.95,'tool'),(545.5,1.95,'dark')]:
                row=eyes.add(axis(t,x,c+r*cos(tau*j/18),z+r*sin(tau*j/18)) for j in range(18))
                if prev:
                    join_loops(eyes,prev,row,m,m=='grey')
                prev=row
            eyes.face(prev,'bore')
        for w in (-1,1):
            pts=[]
            for j in range(57):
                u=j/56
                q=14*pi*u
                pts.append(axis(t,544.8+.44*sin(pi*u)+w*.39*cos(q),
                                -13+26*u,z+1.7-3.4*u+w*.39*sin(q)))
            pipe(ties,pts,.36,'wire',6)
    eyes.finish(d)
    ties.finish(d)


def entry_wipes(d):
    # The sloping lead-in is the only part inside the receiver open
    # to this camera at capture. Short overlapping wipes reveal that
    # slant. The bore itself and the seal seat are left entirely clear.
    s=Stock('Dock rim • dressing of lead')
    rng=random.Random(SEED+902)
    arcs=[(88,-7.4,26,1.3),(107,-4.5,33,.8),(108.8,-6.5,14,.84),
          (128,-10.8,24,1.2),(155,-6.2,18,1.4),(158.3,-7.4,32,1.31),
          (166,-4.2,13,.86),(188,-9.,38,1.14)]
    for idx,(az,zmid,length,width) in enumerate(arcs):
        for k in range(4):
            t=rad(az)+rng.uniform(-.009,.009)
            lean=rng.uniform(-1.9,1.4)
            z=zmid+rng.uniform(-.68,.68)
            mat=('nickel','glaze','bright','scoured')[k]
            half=width*(.56,.16,.11,.09)[k]
            prev=None
            for j in range(19):
                u=j/18
                a=t+(u-.5)*(length-2*k)/411
                mid=z+lean*(u-.5)+.11*sin(u*4.25+idx)
                sw=max(.02,sin(pi*u))**.61*half*rng.uniform(.65,1.15)
                def point(f,r):
                    v=mid+f*sw
                    radius=415.8+(v+.4)*7.6/13.4
                    return polar(radius+r,a,v)
                row=s.add([point(1,.045),point(.61,-.04),point(-.6,-.042),point(-1,.067)])
                if prev:
                    for h,m in enumerate(('cut',mat,'grey')):
                        s.face((prev[h],row[h],row[h+1],prev[h+1]),m)
                prev=row
    s.finish(d)


def fillet_seal(d):
    # Three separate runouts of dark bedding at the lip of the return.
    # Keep them clear of the moving seal at the opposite side of the step.
    s=Stock('Tunnel retaining band • bedding ends')
    for idx,(a,b) in enumerate(((-93.5,-64.13),(-61.63,-42.95),(-42.15,-24.6))):
        prev=None
        n=int((b-a)*3.5)
        for j in range(n+1):
            t=rad(a+(b-a)*j/n)
            fall=base.ease(j/5.)*base.ease((n-j)/3.)
            bead=base.ease((j+1)/4)*base.ease((n-j)/2.3)
            lip=.15*sin(173*t+.14)+.057*sin(476*t)
            lift=.43*bead+.55*base.ease((6-j)/4)*fall
            zz=-55.39+.12*cos(93*t+idx)
            row=s.add(polar(r,t,zz+h) for r,h in [
                (517.78,-1.17), (518.11+lift*.32,-1.23*fall),
                (518.24+lift+lip,-.71*fall),(518.21+lift+lip,.13*fall),
                (518.07+lift+lip,.52*fall),(517.73+lift*.26,.97*fall),
                (517.10,1.06*fall)])
            if prev:
                for k in range(len(row)-1):
                    s.face((prev[k],row[k],row[k+1],prev[k+1]),'compound',smooth=True)
            prev=row
    s.finish(d)


def keeper_band(d):
    # Two rolled ends where the narrow yellow-anodised keeper strip
    # meets the locating shoe. The strip follows the underlying return,
    # its edges lifting a little between staked points.
    s=Stock('Tunnel retaining band • lap and split')
    for i,(lo,hi,n) in enumerate(((-136,-63.62,119),(-63.45,-42.72,59),
                                  (-42.53,44,138),(44.13,223.86,91))):
        prev=None
        for u in range(n+1):
            f=u/n
            t=rad(lo+(hi-lo)*f)
            end=1-base.ease(min(f,1-f)*n/2.04)
            lift=.13+.07*sin(42*t)+.05*sin(95*t)+.255*end
            top=-56.3+.064*sin(t*53)-.225*end
            low=-59.62+.093*cos(31*t)+.16*end
            row=s.add(polar(rr,t+.00049*(z+57.6)+.00005*sin(z*8+t*10),z)
                      for rr,z in [(517.73,low),(518.09+lift,low),
                                   (518.28+lift,low+.39),(518.24+lift,top-.23),
                                   (518.06+lift,top),(517.73,top)])
            if prev:
                for k,m in enumerate(('tool','rim','yellow' if i!=1 else 'straw','rim','dark')):
                    s.face((prev[k],row[k],row[k+1],prev[k+1]),m,smooth=k==2)
            else:
                s.face(row,'tool')
            prev=row
        s.face(prev[::-1],'cut')
    s.finish(d)


def witness(d):
    # Three rolled bead runs onto the lower lap. The cutback at each end
    # exposes the underlying skin. All other relief is transfer, not paint.
    for i in range(BEADS):
        a=i*tau/BEADS+.029
        turn(d,'Root bead %d'%i,[(532,-304,'plate'),(535,-301,'plate',1),
            (536,-298,'skin',1),(533,-296,'skin')],96,a,tau/BEADS-.009)
    marks=Stock('Ring lip • burnishing')
    rng=random.Random(SEED+42)

    def sweep(r,az,h,arc,width,m,lean=0.,rise=.035):
        # A pressure smear following the diameter, feathered to both ends.
        length=rad(arc)*r
        n=max(6,int(length/1.38))
        curve=.075*rng.uniform(-1,1)
        phase=rng.random()*tau
        prev=None
        for j in range(n+1):
            t=j/n
            taper=sin(t*pi)**.63
            a=rad(az+arc*(t-.5))
            z=h+lean*(t-.5)+curve*taper+.021*sin(19*t+phase)
            half=max(.003,width*.5*taper*rng.uniform(.61,1.28))
            rr=r+rise*(.73+.25*sin(13*t+phase))
            # Slightly rounded crown follows the turning. Its edges return
            # into the stock. The outer face never crosses the joint.
            b=marks.add(polar(q,a,v) for q,v in
                        [(r-.034,z-half),(rr,z-half*.7),(rr+.007,z+half*.73),(r-.036,z+half)])
            if prev:
                for k,c in enumerate(('glaze',m,'nickel')):
                    marks.face((prev[k],b[k],b[k+1],prev[k+1]),c)
            prev=b

    for i,(t,w) in enumerate(TRANSFER):
        z=(-35.7,-31.1,-23.35)[i]
        sweep(527,t,z,1.43*w,.69,'brass',.23)
        for j in range(8):
            a=t+w*rng.uniform(-.78,.78)
            sweep(527,a,z+rng.choice([-1,1])*rng.uniform(.36,1.14),
                  w*rng.uniform(.07,.83),rng.uniform(.084,.35),
                  rng.choice(('shim','bright','glaze','brass')),rng.uniform(-.27,.27),
                  rise=.017+rng.random()*.012)
    for t,w in BURNISH:
        sweep(518,t,-4.64,1.65*w,.46,'bright',.41)
        for j in range(5):
            sweep(518,t+w*rng.uniform(-.76,.67),rng.uniform(-5.63,-3.75),
                  w*rng.uniform(.26,.92),rng.uniform(.046,.23),
                  rng.choice(('glaze','cut','nickel')),rng.uniform(-.81,.82),.022)
    # The shoe which guided the tool left occasional scratches where it
    # crossed the grain. Confine them to the approach edge, never the seal.
    for a,z,lean in ((-48.87,-29.1,3.6),(-32.63,-24.05,-2.21),
                     (-71.13,-31.4,2.3),(104.3,-27.,-3.1)):
        for k in range(rng.randint(3,7)):
            sweep(527,a+rng.uniform(-.25,.48),z+rng.uniform(-.75,.73),
                rng.uniform(.24,1.1),rng.uniform(.047,.19),rng.choice(('nickel','glaze','cut')),
                lean*rng.uniform(.2,1.),.022)
    marks.finish(d)


class Receiver:
    def __init__(self):
        self.col=base.collection('DROGUE')
        self.lm=base.part('LM.Ascent')
        self.kit=shared._Kit('DROGUE_LM')
        self.kit.collection=self.col
        self.mat=build_materials(self.kit)


def build():
    d=Receiver()
    factory=list(d.col.objects)
    tunnel(d)
    ring_lip(d)
    funnel(d)
    faceplate(d)
    skirt_jacket(d)
    seats(d)
    tabs(d)
    wires(d)
    torque_check(d)
    skims(d)
    keeper_band(d)
    fillet_seal(d)
    entry_wipes(d)
    witness(d)
    # Preserve the registry and parent rig. Retire the low-resolution
    # shared surfaces only once all replacements have built successfully.
    for ob in factory:
        ob.hide_render=True
        ob.hide_set(True)
