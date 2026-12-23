"""Merritt Island, looking over the ESE tidal pool.

Coordinates use base.shore(r, d), metres. r grows towards the water camera.
Increasing d goes from left to right in the wide. The frame sees d about
-173 to +29 with the selected S1 lens. A metre is about 19 picture pixels.
Heights in the planting plans are relative to the lagoon datum.

To move a patch, change its d or height/reach below. The planting functions
find the new ground from the Merritt triangles and the deposited surfaces.
Order within each table determines the local random seed. Append to extend.
SAND_WINDOWS controls thinning through the shared stand. THICKETS and
MARSHES place the two families of instanced shrubs and grass. A few larger
crowns and sprays are built and animated individually for the silhouette.

Only the assigned strip of the existing Cape is touched. Its terrain keeps
the original topology, and its animated grass keeps its original keys.
"""
from math import cos, sin, tau, exp
from random import Random

import bpy
import numpy as np
from mathutils import Vector
from mathutils.noise import noise
from mathutils.bvhtree import BVHTree

import shared as s
import base


# Survey, group counts, and plant stock. One random stream per feature.
SAND_SEED, WRACK_SEED, ROOT_SEED = 3901, 3904, 3991
PALM_SEED, OAT_SEED, SALT_SEED, WIND_SEED = 169, 719, 1837, 308
RIDGE_SEED, RIDGE_BANDS, RIDGE_ROWS = 619, 22, 201
SHELL_SEED, CREEP_SEED = 2107, 351
# d, centre height, size, favoured direction along shore, runners
CREEP=((-118.2,.78,1.43,1.,4),(-91.,.9,1.,.1,3),(-45.7,.77,1.18,-.5,6),
       (-21.1,1.49,1.36,-.31,7),(-14.4,.79,.78,1.,3),(6.1,1.16,1.,.5,4))
FLAKES=((-133.,6.4),(-118.,7.1),(-112.,4.6),(-87.,4.7),(-74.,3.6),(-67.,4.1),
        (-57.,3.8),(-46.7,5.2),(-25.,3.9),(-14.,7.2),(-5.,3.4),(6.,5.5),(18.,9.))
MYRTLE_SEED, MYRTLE_STOCK = 905, 12
# d, r, half breadth, height, number of rooted young shrubs
THICKETS = ((-142.,549.,3.,.92,11),(-135.3,549.6,4.,1.56,19),
    (-127.2,547.7,6.9,1.64,24),(-121.1,550.,4.1,.43,8),
    (-107.,544.,4.6,.84,11),(-104.,551.,5.1,.71,18),(-96.4,549.,2.1,.51,6),
    (-87.9,542.,4.3,.97,11),(-85.,551.,5.,1.18,22),(-79.6,546.,2.6,1.17,14),
    (-71.6,549.,4.9,1.28,22),(-62.2,550.,3.2,.67,9),(-57.,546.,2.5,.48,9),
    (-58.9,551.,3.8,1.04,17),(-41.,546.8,3.7,1.06,14),(-36.,552.,3.6,.81,14),
    (-23.6,545.,4.2,1.33,23),(-19.2,548.,3.9,1.01,18),(-9.3,548.,3.6,.64,10),(-4.,550.,6.3,.79,21),
    (7.7,549.,3.8,.79,21),(15.3,548.,4.3,1.31,15),(23.7,553.,6.2,1.16,24),(30.4,551.,4.1,1.36,19),
    (37.,548.,3.7,.74,11),(66.,544.,7.,1.03,17),(82.,541.,3.3,.8,6),
    (115.,550.,6.,.85,10),(141.,548.,5.4,.71,9),(-21.8,550.,2.4,1.37,11),(5.,550.,2.1,.55,5))
MARSH_SEED, MARSH_STOCK = 923, 10
# Interlocking strips of low grass, in d, width and tide height
MARSHES=((-140.,7.,.37),(-134.1,8.2,.58),(-130.,3.4,1.07),(-124.,3.2,.72),
    (-109.,2.4,.86),(-105.7,6.6,.45),(-102.3,6.7,1.17),(-82.,7.9,.78),
    (-80.,9.,.3),(-76.,7.2,.93),(-75.,3.6,.25),(-65.,3.3,1.38),
    (-62.6,10.4,.34),(-53.1,2.3,.54),(-36.5,3.1,.69),(-36.,8.,1.),
    (-34.7,5.2,.3),(-27.2,8.1,.69),(-15.,2.,.43),(-4.2,6.3,1.17),
    (-3.,9.,.47),(6.9,3.1,.41),(12.,7.,1.01),(17.,8.3,.41),
    (23.,7.,.69),(32.7,7.6,.82),(-43.9,3.1,.39),(-12.0,3.1,.41),
    (-158.7,4.2,.32),(-156.5,2.8,.73),(-148.5,2.3,.41),
    (-52.7,1.76,.24),(-156.,2.3,.22),(-19.,1.22,.42))
# A few areas have lost the dark upper layer to rain and overwash.
SAND_BARS = ((-150.,4.1),(-114.1,5.8),(-94.,4.2),(-64.,2.),(-50.1,4.8),
             (-26.7,3.1),(-18.8,4.2),(2.2,6.6),(18.2,2.2))
# Broken banks of dead reeds collect on the sheltered side of low spits.
# d, reach along shore, resting height, number of deposits.
RAKES = ((-159.4,4.9,.24,9),(-155.2,1.32,.14,4),(-151.2,3.1,.5,7),
         (-130.1,1.8,.24,5),(-117.5,3.2,.24,8),(-97.1,2.1,.36,6),
         (-60.3,4.1,.28,10),(-53.9,3.55,.29,8),(-50.1,2.6,.17,4),
         (-27.6,4.3,.36,7),(-19.2,3.9,.23,8),(-1.6,2.6,.46,4))
N_BROKEN, N_BURNT = 8, 12
FRONDS_PER_CROWN = 15
WRACK_KNOTS, STRAWS_PER_EDDY = 34, 71
GUST_CENTRES = (-1.1, .39, 1.65, 3.07, 4.66, 5.61)
GUST_SPACING = .67   # northward front, metres between samples
# d, reach inland from water, number of stools, mature height
PALMS = ((-138.,10.,3,1.54),(-127.2,12.2,6,2.31),(-104.5,8.5,4,1.29),
         (-84.2,10.4,3,1.61),(-69.,9.6,5,1.96),(-61.9,8.1,2,1.22),
         (-33.4,9.8,4,1.46),(-5.2,10.7,4,1.51),(16.4,9.,5,2.32))
TALL_SIDE = (1,4,6,8)
# d, half-width, height remaining at the centre
SAND_WINDOWS = ((-115.,8.2,.09),(-93.,3.8,.23),(-77.3,5.2,.12),(-50.4,10.5,.12),
                (-18.9,13.9,.025),(5.7,6.6,.1),(28.9,4.6,.27))
SCOUR = ((-109.,3.2),(-67.8,4.8),(-43.3,2.2),(2.1,3.4))
TONGUES = ((-118.3,5.4),(-63.,3.2),(-7.,6.8),(10.4,2.1))
LOW_SPOTS = ((-138,3.2),(-112,6.8),(-85.6,4.9),(-68.,5.1),(-43.,7.),(-4.3,5.),(14.1,3.6))
ROOT_CUTS = ((-106.4,2),(-59.5,2),(11.3,1))
WRACK = ((-134.,9.2),(-111.,13.2),(-89.,7.6),(-66.3,16.8),(.7,19.4))
EDDIES = (-137.,-115.1,-105.2,-86.3,-62.7,-2.1,9.5)
# d, height of base, peak height of fan
OATS = ((-140.,.75,1.17),(-132.2,1.3,1.79),(-130.,1.,1.27),(-122.,.86,.98),
        (-107.,.8,1.29),(-97.,1.1,1.51),(-89.,1.48,1.17),(-82.,.78,1.13),
        (-71.,.86,1.42),(-67.,1.4,1.79),(-56.7,1.,.97),(-37.6,1.22,1.42),
        (-31.1,1.26,.93),(-6.,.97,1.07),(13.,1.23,1.88),(20.,1.,1.47))
FLATTENED = (3,7,12)
# d, breadth, relative vigour
SHELVES = ((-135.6,10.,.72),(-106.,13.,1.),(-86.1,6.8,.67),
           (-63.4,15.,.91),(-6.,10.,.62),(14.2,14.,1.12))
YELLOW = (-134.2,-102.1,-63.7,-4.4,16.1)
N_CROWNS = sum(group[2] for group in PALMS)
WIND_SPEED = Vector(base.WIND).length
WIND = Vector(base.WIND).normalized()
UP = Vector((0.,0.,1.))
TANGENT = Vector((*base.shore(0.,1.),0.)).normalized()
RADIAL = Vector((*base.shore(1.,0.),0.)).normalized()
SEA = base.SEA
R0,R1 = base.BANK_R
D0,D1 = base.BANK_D
P = 'SHORE_'
# Row vector xy @ TO_BANK gives the local r, d pair.
TO_BANK = np.linalg.inv(np.array([base.shore(1.,0.),base.shore(0.,1.)]))



def cap(x):
    return min(1.,max(0.,x))


def ease(x):
    x=cap(x)
    return x*x*(3.-2.*x)


def bulge(d,taps):
    return max((exp(-((d-c)/w)**2) for c,w in taps if abs(d-c)<3*w),default=0.)


def opening(d):
    for c,w,l in SAND_WINDOWS:
        if abs(d-c)<w:
            return l+(1.-l)*ease((abs(d-c)/w-.37)/.63)
    return 1.


def vec(a):
    return Vector((cos(a),sin(a),0.))


def at(r,d,z):
    return Vector((*base.shore(r,d),z))


def rgb(name):
    return np.array(s._rgba(name)[:3])


def mix(a,b,t):
    return (1.-t)*a+t*b


# Colours are sRGB swatches. Calculations and mesh attributes use linear light.
MYRTLE = tuple(map(rgb, ("485633","2D412B","4D532D","474D2B","3F5135","34431E","5E5D31")))
PEAT=rgb("39372C")
SALT_BLADES=tuple(map(rgb,("6D6B36","50562C","444928","515435","3D4227","71633A")))
FANS = tuple(map(rgb, ('39472B','515D33','606939','384D32','657044','4A5934','424E26')))
LITTER = tuple(map(rgb, ('675238','57442C','3B3425','8A7748','82704D','A58F5F')))
STRAW = tuple(map(rgb, ('998455','A8925C','BDA676','88713F')))
GRASS = tuple(map(rgb, ('666934','77713D','686332','414D26','535C28','8E8343')))
MUD, WET, SALT, SAND, BLEACH = map(rgb, ('2B281F','433F34','645B47','766D59','A09887'))
DRIFT, SHELL, TANNIN = map(rgb, ('887357', 'AB9B80', '433321'))


def finish(label,rough,scale,relief=0.,thin=0.):
    """The dune and its plants retain colour down to each blade and torn end."""
    m=bpy.data.materials.new(P+label)
    m.use_nodes=True
    m.roughness=rough
    n=m.node_tree.nodes
    link=m.node_tree.links.new
    p=n.get('Principled BSDF')
    out=n.get('Material Output')
    p.location=(265,110)
    p.inputs['Specular IOR Level'].default_value=.13 if relief else .23 if thin else .32
    out.location=(800,110)
    def node(kind,x,y):
        a=n.new('ShaderNode'+kind)
        a.location=(x,y)
        return a
    c=node('VertexColor',-715,377)
    c.layer_name=P+'pigment'
    f=node('TexNoise',-690,-5)
    f.inputs['Detail'].default_value=3.5
    f.inputs['Roughness'].default_value=.63
    f.inputs['Scale'].default_value=scale
    tc=node('TexCoord',-947,-5)
    link(tc.outputs['Object'],f.inputs[0])
    def ramp(y,lo,hi):
        a=node('MapRange',-420,y)
        a.inputs[1].default_value=.26
        a.inputs[2].default_value=.71
        a.inputs[3].default_value=lo
        a.inputs[4].default_value=hi
        link(f.outputs[0],a.inputs[0])
        return a.outputs[0]
    dye=node('VectorMath',-205,348)
    dye.operation='SCALE'
    link(c.outputs[0],dye.inputs[0])
    link(ramp(212,.45,1.48) if relief else ramp(212,.67,1.33),dye.inputs['Scale'])
    link(dye.outputs[0],p.inputs['Base Color'])
    rc=ramp(-45,rough-.14,min(.99,rough+.14))
    if relief:
        bump=node('Bump',20,-183)
        bump.inputs['Strength'].default_value=.43
        bump.inputs['Distance'].default_value=relief
        link(f.outputs[0],bump.inputs['Height'])
        link(bump.outputs[0],p.inputs['Normal'])
        # Wet lower slopes. Alpha stores a roughness reduction.
        a=node('Math',-122,35)
        a.operation='SUBTRACT'
        link(rc,a.inputs[0])
        link(c.outputs[1],a.inputs[1])
        rc=a.outputs[0]
    link(rc,p.inputs['Roughness'])
    if thin:
        # Light through the thinner ends. Keep a deep, dense shadow under them.
        trans=node('BsdfTranslucent',302,310)
        link(dye.outputs[0],trans.inputs[0])
        add=node('MixShader',591,243)
        add.inputs[0].default_value=thin
        link(p.outputs[0],add.inputs[1])
        link(trans.outputs[0],add.inputs[2])
        link(add.outputs[0],out.inputs[0])
    return m


class Mesh:
    """Batched by growing patch so deforming meshes have small key blocks."""
    def __init__(self):
        self.v=[]
        self.f=[]
        self.c=[]
        self.flex=[]
        self.anchor=None
        self.turn=0.

    def shoot(self,base_point,turn):
        # Keep nearly all of a stem in phase. The lower joints feel the
        # same gust as the seed head, even on the laid-over fans.
        self.anchor=base_point.dot(WIND)
        self.turn=turn

    def pt(self,p,col,bend=0.,wet=0.,slope=-.22):
        self.v.append((p[0],p[1],max(p[2],SEA-.057)))
        self.c.append((*col,wet))
        along=p.dot(WIND) if bend else 0.
        if bend and self.anchor is not None:
            along=.77*self.anchor+.23*along
        self.flex.append((bend,slope,along,self.turn))
        return len(self.v)-1

    def strip(self,path,side,width,colors,flex=None,slope=-.22,twist=0.):
        # Flexible strip specified at the joints. Last joint may be a single tip.
        j=len(self.v)
        for i,(p,w,col) in enumerate(zip(path,width,colors)):
            k=len(self.v)
            b=flex[i] if flex else 0.
            if w==0.:
                self.pt(p,col,b,slope=slope)
                self.f.append((k-2,k-1,k))
            else:
                v=side*(w*.5)
                # The windward edge of a blade lifts a little. Twist
                # grows towards the tip and is zero at a planted root.
                curl=twist*i/(len(path)-1)
                self.pt(p-v,col,b,slope=slope-curl)
                self.pt(p+v,col,b,slope=slope+curl)
                if k>j:
                    self.f.append((k-2,k-1,k+1,k))

    def flush(self,sc,label,mat,smooth=False,wind=None):
        name=P+label
        me=bpy.data.meshes.new(name)
        me.from_pydata(self.v,[],self.f)
        me.materials.append(mat)
        colors=me.color_attributes.new(name=P+'pigment',type='FLOAT_COLOR',domain='POINT')
        colors.data.foreach_set('color',np.asarray(self.c,dtype='f').ravel())
        if smooth:
            me.polygons.foreach_set('use_smooth',np.ones(len(self.f),dtype=bool))
        me.update()
        ob=bpy.data.objects.new(name,me)
        sc.coll.objects.link(ob)
        ob.parent=sc.coast
        if wind is not None:
            breeze(ob,self.v,self.flex,*wind)
        return ob


# Elevations, intertidal deposits and inland slope

class Survey:
    def __init__(self):
        self.coll=base.collection('SHORE')
        self.coast=base.root(base.COAST)
        self.island=BVHTree.FromObject(base.root('BASE_C.Merritt'),
                                       bpy.context.evaluated_depsgraph_get())
        self.sward=None
        self.dune=None
        self.sand=finish('Tannin, shell sand',.908,3.7,.066)
        self.leaf=finish('Saw palmetto',.57,6.8,thin=.16)
        self.oat=finish('Grass and oat heads',.69,8.,thin=.23)
        self.dry=finish('Salt dried stems',.83,3.7)

    def ground(self,r,d):
        pt=at(r,d,0.)
        return self.island.ray_cast(pt,-UP)[0].z

    def z(self,r,d):
        z=self.ground(r,d)
        if self.dune:
            hit=self.dune.ray_cast(at(r,d,0.),-UP)[0]
            if hit: z=max(z,hit.z)
        if self.sward and r<=546.3:
            hit=self.sward.ray_cast(at(r,d,0.),-UP)[0]
            if hit: z=max(z,hit.z)
        return z

    def surface(self,r,d):
        """Height of the triangulated surface at the water's edge."""
        hit=self.skin.ray_cast(at(r,d,0.),-UP)[0]
        return max(self.ground(r,d),hit.z) if hit else self.ground(r,d)

    def foot(self,r,d,sink=.033):
        return at(r,d,self.z(r,d)-sink)

    def contour(self,d,height=0.,raw=False):
        lo,hi=R0+14,R1+9
        for i in range(13):
            mid=(hi+lo)/2
            z=self.ground(mid,d) if raw or self.dune is None else self.z(mid,d)
            if z>SEA+height: lo=mid
            else: hi=mid
        return (hi+lo)*.5


def lower_spurs():
    """Six high corners of the original 13 m grid project through the tide
    mark. Ease the crest of those spurs back onto a short intertidal slope.
    Do not alter topology, face materials, submerged points or inland grade.
    """
    ob=base.root('BASE_C.Merritt')
    if ob.data.users!=1:return
    v=array_of_points(ob.data.vertices)
    r,d,mask=band(v)
    j=mask&(r>556.7)&(v[:,2]>SEA)&(d>-151.)&(d<143.)
    v[j,2]=np.minimum(v[j,2],SEA+np.maximum(.19,.41+.19*(558.3-r[j])))
    ob.data.vertices.foreach_set('co',v.ravel())
    ob.data.update()


def back_slope(sc):
    """S2 reads the shallow inland side of the ridge at an oblique angle.
    Below the shrubs, interlock low mats of pickleweed and exposed shell sand
    in low relief. Fade into the existing island before the survey perimeter.
    """
    rng=Random(RIDGE_SEED)
    u=rng.uniform
    wrack=rgb('3E4331')
    weed=rgb('55532E')
    ochre=rgb('706A46')
    sand=rgb('958870')
    mesh=Mesh()
    n=RIDGE_BANDS
    for j in range(RIDGE_ROWS):
        d=-149.+j*1.48+u(-.27,.27)
        inland=R0+1.9+1.26*noise((.134*d,24.,7.7))
        outer=544.3+1.82*noise((.088*d,.43,2.085))
        for i in range(n):
            t=i/(n-1.)
            r=inland*(1.-t)+outer*t+u(-.42,.42)
            y=d+u(-.34,.34)
            bed=sc.ground(r,y)
            slope=noise((.12*r,.062*y,33.8))
            bars=noise((.19*r,.29*y,1.34))
            eroded=noise((.54*r,.19*y,4.06))
            low=ease(.39+.84*slope-.33*eroded-.63*bars)
            grass=mix(wrack,weed,ease(bars+.57))
            grass=mix(grass,ochre,.46+.41*bars)
            color=mix(grass,sand,low)
            color*=u(.73,1.06)
            # Slight accumulation in channels, worn to the original ground
            # where the offshore breeze reaches through the openings.
            cover=ease(min(j,RIDGE_ROWS-1-j)/11.)*ease(min(i,n-1-i)*.4)
            dz=-.048+.143*cover*(1.-.21*low+.37*bars-.22*eroded)
            k=mesh.pt(at(r,y,bed+dz),color,wet=.041*(1.-low))
            if j and i:
                mesh.f.append((k-n-1,k-n,k,k-1))
    mesh.flush(sc,'Inland salt flats',sc.sand,True)
    sc.sward=BVHTree.FromPolygons(mesh.v,mesh.f)


def tidal_bank(sc):
    """Drape a narrow raised berm on the sloping island. Its stained edge
    comes from the surveyed height of each grain bed. Keep the saline crust
    sparser in the little runoff gullies. Vary width and position of each.
    """
    rng=Random(SAND_SEED)
    u=rng.uniform
    mesh=Mesh()
    lines=np.r_[np.linspace(D0+4,-145.,15,endpoint=False),
                np.linspace(-145.,42.,827,endpoint=False),
                np.linspace(42.,D1-5,96)]
    fractions=(0.,.16,.28,.36,.44,.49,.54,.59,.64,.68,.72,.76,.8,.83,.86,
               .885,.91,.93,.95,.963,.974,.985,.994,1.)
    n=len(fractions)
    for j,d in enumerate(lines):
        d+=u(-.051,.051)
        edge=sc.contour(d,raw=True)
        rmax=min(edge+1.96,R1-.04)
        width=min(rmax-538.,18.6+1.7*noise((.088*d,.7,1.3)))
        fade=ease((d-D0-4.2)/5.)*ease((D1-d-5.1)/6.5)
        spit=bulge(d,TONGUES)
        dark=bulge(d,LOW_SPOTS)
        cuts=bulge(d,[(c,1.93) for c,_ in ROOT_CUTS])
        wash=noise((.26*d,33.7,4.3))+.4*noise((.83*d,1.3,6.1))
        crest=.61+.39*wash
        bar=bulge(d,SAND_BARS)
        reach=.255+.119*spit+.25*dark+.2*wash-.125*bar
        for i,f in enumerate(fractions):
            r=rmax-width*(1.-f)+(u(-.04,.04) if 0<i<n-1 else 0.)
            original=sc.ground(r,d)
            h=original-SEA
            lip=exp(-((h-crest)/.31)**2)
            toe=exp(-((h-.06)/.41)**2)
            fan=noise((.27*r,.13*d,9.06))
            pits=noise((r*1.01,d*.88,7.13))
            veins=noise((.54*r,d*1.36,19.9))
            funnel=bulge(d+1.42*h+.77*fan,SCOUR)
            slope=cap(1.27-h*.39)
            thickness=.129+.152*fan+.053*pits-.034*veins
            thickness+=lip*(.108+.29*cuts)+toe*spit*.259
            thickness*=1.-funnel*.87
            thickness+=u(-.035,.046)*slope
            fall=ease(f*3.8)*ease((1.-f)*19.)*fade
            z=max(SEA-.055,original+fall*max(.029,thickness)-.093*(1.-fall))
            H=z-SEA
            # A second paler beach lies in front of runoff channels.
            # Water darkens the compact silt. Bleached grit breaks off
            # the receding edge in low lobes, deepest in the hollows.
            drift=.116*fan+.078*veins+.082*pits
            stain=ease((reach-H+drift+.12)/.237)
            salt=ease((.62+.18*fan+.31*dark-.28*bar-H+.23*pits+.09*veins)/.33)
            bleach=cap(.35*(1.-opening(d))+.46*fan+.2*veins+u(.03,.28)+.24*bar)
            col=mix(SAND,BLEACH,bleach)
            col=mix(col,SALT,salt)
            col=mix(col,mix(WET,MUD,.17+.76*dark),stain)
            mat=cap(.21+.91*fan+.28*veins+u(-.12,.09))
            col=mix(col,PEAT,cap((.65*funnel+.53*cuts)*lip+.72*mat))
            col*=1.-.32*dark*exp(-((H-.61)/.41)**2)-.24*cuts*lip
            # Leached mineral streaks run down the dune and blend into
            # the high-water stain. A short tide mark remains at the toe.
            leach=noise((.34*r,1.05*d+.48*fan,15.8))
            col*=1.-.56*ease((leach+.22*pits-.08)*2.3)
            # Darker hummocks of exposed peat around shallow runoff.
            # Contours break where plant debris clogs and redirects water.
            flood=noise((.43*r,.35*d+.41*fan,6.87))
            bed=cap(.58-H*.27+.54*fan+.14*leach)
            col=mix(col,PEAT,.81*ease((flood+.23*pits-.03)*2.66)*(.52+bed*.48))
            # A wet margin with interruptions where shell hash is
            # heaped or a channel has exposed the fibrous sediment.
            runup=reach+.06*veins+.098*fan+.065*pits
            rind=exp(-((H-runup-.109)/.116)**2)
            gravel=ease(.21+.38*bar+.37*spit+.74*flood+.41*wash-.35*dark)
            col=mix(col,SHELL,rind*gravel*.41)
            col*=1.-.36*ease((.096+.057*pits+.045*flood-H)/.086)
            wet_soil=ease((runup+.087-H)/.142)
            col=mix(col,TANNIN*.53,wet_soil*ease(.52+dark+.73*veins)*.78)
            col*=1.-.55*ease((.179+.074*wash+.074*veins-H)/.146)
            col*=1.-.50*exp(-((H-runup+.031)/.081)**2)*(.36+dark*.56)
            col*=u(.82,1.15)
            # This end of the bank continues as the shared warm strand.
            # Feather the deposit laterally, well before the geometry
            # returns below ground, including the low, reflective part.
            cover=ease((d-D0-6.4+1.84*fan+1.14*wash+1.62*H)/10.)
            if cover<1.:
                col=mix(DRIFT*(.96+.46*fan+.16*pits),col,cover)
            sheen=.31*stain+.057*salt-.167*wet_soil*ease(.43+dark-.64*fan)
            k=mesh.pt(at(r,d,z),col,wet=cover*max(.0,sheen))
            if i and j:
                mesh.f.append((k-n-1,k-n,k,k-1))
    ob=mesh.flush(sc,'Scalloped tide mark',sc.sand,True)
    sc.dune=BVHTree.FromPolygons(mesh.v,mesh.f)
    # Follow the renderer's diagonal on twisted quads when seating the
    # shallowest plant roots. Preserve the broad growth map above.
    triangles=[t.vertices[:] for t in ob.data.loop_triangles]
    sc.skin=BVHTree.FromPolygons(mesh.v,triangles,all_triangles=True)


# Damped response to a moving wind front

def gusts(seed,stiffness,delay):
    """Wind arriving across a patch. Filter through a damped, elastic stem."""
    rng=Random(WIND_SEED+seed+round(base.FPS*(base.time_at(1)-base.T0["S1"])))
    fps=base.FPS
    n=max(base.FRAMES.values())
    dt=1./(5.*fps*base.SLOW[base.shot_id()])
    ticks=np.arange(-fps*12,5*(n+5)+1)
    t=ticks*dt-delay
    w=np.zeros(len(t))
    # Each breeze has a short attack, a knock and a longer trailing edge.
    for center in GUST_CENTRES:
        phase=center+rng.uniform(-.43,.48)
        speed=rng.uniform(.46,.94)
        if center==3.07:
            # The front builds just before the second downbeat. A gust
            # passes through each stand in turn, then the blades spring up.
            phase=center+.59*(phase-center)
            speed=1.
        a,b=rng.uniform(.13,.28),rng.uniform(.14,.41)
        w+=speed*np.exp(-np.square((t-phase)/np.where(t<phase,a,b)))
        w-=.14*speed*np.exp(-np.square((t-phase-1.55*b)/(.075+.21*b)))
    knocks=np.arange(t[0]-.2,t[-1]+.25,.115)
    w=.013+.936*w+np.interp(t,knocks,[rng.uniform(-.109,.119) for _ in knocks])
    omega=tau*stiffness
    damp=rng.uniform(.33,.56)
    vals=[]
    x,v=0.,0.
    for force,i in zip(w,ticks):
        v+=(omega*omega*(force-x)-2.*damp*omega*v)*dt
        x+=v*dt
        if i%5==0 and i>=-15:
            vals.append((i/5.,min(1.041,max(-.174,x))))
    return vals


def breeze(ob,coords,flex,seed,stiffness):
    """Overlapping wind samples. The growing point never translates."""
    name=ob.name
    a=np.asarray(coords,dtype='f')
    q,slope,run,turn=np.asarray(flex,dtype='f').T
    ob.shape_key_add(name=P+'Rooted',from_mix=False)
    keys=ob.data.shape_keys
    keys.name=name+' wind'
    lo,hi=run[q>0.].min(),run[q>0.].max()
    span=max(.05,float(hi-lo))
    last=min(10,max(3,round(span/GUST_SPACING)))
    phases=(run-lo)*(last/span)
    # Wide leaves twist away from the flow. Each individual shoot shears
    # differently, with a mean direction given by the shared pad wind.
    deflect=np.stack((WIND.x*np.cos(turn)+WIND.y*np.sin(turn),
                      WIND.y*np.cos(turn)-WIND.x*np.sin(turn),slope),axis=1)
    for i in range(last+1):
        key=ob.shape_key_add(name=P+'North %d'%i,from_mix=False)
        key.slider_min=-.2
        key.slider_max=1.1
        weight=q*np.maximum(0.,1.-abs(phases-i))
        delta=weight[:,None]*deflect
        key.data.foreach_set('co',(a+delta).ravel())
        lag=(i-.5*last)*span/(last*WIND_SPEED)
        for frame,value in gusts(seed,stiffness*(.92+.19*i/last),lag):
            key.value=value
            key.keyframe_insert('value',frame=frame)
    keys.animation_data.action.name=name+' flex'


# Individual plants on the near edge

def palm_leaf(m,p,theta,lift,size,age,rng,snapped=False,burnt=False):
    """Folded palm leaves. The web at the base is pleated, blades part
    around halfway out and individual fingers hang from the fold."""
    u=rng.uniform
    wear=Random(PALM_SEED+round(theta*387.+size*155.))
    if snapped:
        # Torn old fans hang outboard over the dry skirt, the heavier
        # side pulled lower where webbing has been lost.
        # Short petioles stay more upright when the outer fan breaks.
        turn=-.59+wear.uniform(-1.06,.92)
        droop=wear.uniform(.48,1.12)
        if size<1.02:
            theta,lift=turn*.42-.41,1.31
        elif size<1.31:
            lift=max(lift,.92)
        else:
            theta,lift=turn,droop
    if burnt:
        # Shorter outer blades reach out of the dark inner crown.
        lift+=.166*ease((1.4-size)/.39)
        if size<1.2 and cos(theta)<0.:
            theta+=.99 if sin(theta)<0. else -.99
    arm=vec(theta)
    side=UP.cross(arm)
    m.shoot(p,.159*cos(theta))
    stalk=arm*cos(lift)+UP*sin(lift)
    leaf=stalk*size*u(.35,.57)
    if snapped:
        leaf*=wear.uniform(.88,1.08)+.30*ease((1.16-size)/.25)
    mid=p+.48*leaf+UP*(.094*size)
    hub=p+leaf
    tint=rng.choice(LITTER if snapped or age>.94 else FANS)*u(.83,1.11)
    length=size*u(.39,.57)
    pressure=cap(size/1.52)*(.202-.071*age)
    # Preserve a few mm of visible edge even when the broad side of the
    # green petiole turns away. Adjacent fronds pivot through different arcs.
    slope=-.19-.43*WIND.dot(stalk)
    for v,w in ((side,1.),(side.cross(stalk),.55)):
        m.strip([p,mid,hub],v,[.054*size*w,.027*size*w,.021*size*w],
                [tint*.36,tint*.65,tint*.87],[0.,.075*pressure,.33*pressure],slope)
    fork=lift+u(-.29,.26)-age*.21
    if snapped:
        fork=-u(.78,1.48)+.43*ease((1.16-size)/.25)
        tint=mix(rng.choice(STRAW),wear.choice(LITTER),.34)
    forward=arm*cos(fork)+UP*sin(fork)
    ridge=side.cross(forward)
    lobes=rng.randint(10,15)
    spread=u(.86,1.45)
    if snapped:
        spread*=.79
        twist=wear.choice((-1.,1.))*wear.uniform(.43,.85)
    bases=[]
    for j in range(lobes+1):
        angle=(2.*j/lobes-1.)*spread
        ray=forward*cos(angle)+side*sin(angle)+ridge*(.15*sin(angle)**2)
        bases.append(hub+ray*length*u(.34,.57))
    j0=m.pt(hub,tint*.63,.33*pressure,slope=slope)
    for j in range(lobes):
        aa=(2.*(j+.5)/lobes-1.)*spread
        ray=forward*cos(aa)+side*sin(aa)
        tip=hub+length*u(.81,1.04)*(ray+ridge*(.15*sin(aa)**2))
        tip.z-=length*(.34*age+u(.02,.25))
        col=tint*u(.75,1.22)
        if snapped:
            if rng.random()<.37:
                tip=mix(hub,tip,u(.52,.73))
            # Let half of the fan collapse and fold across its own ribs.
            loss=ease(.35+twist*aa)
            tip+=length*(side*(.16*twist-.29*loss*sin(aa)) -
                         UP*(.17*loss+wear.uniform(-.06,.19)))
            col*=wear.uniform(.61,1.12)
        c=mix(col,rng.choice(STRAW),u(.38,1.)) if burnt else col
        a,b=bases[j],bases[j+1]
        # The raised folded spine also makes tips catch and release sunlight.
        knee=hub+(tip-hub)*.676-ridge*(.036*length)+UP*length*(.07+.13*age)
        tilt=slope-.59*WIND.dot(ray)
        k=m.pt(a,col*.77,.54*pressure,slope=slope)
        m.pt(b,col*.87,.54*pressure,slope=slope)
        knee_col=mix(col,c,wear.uniform(.08,.60)) if burnt else col
        m.pt(knee,knee_col*1.08,.77*pressure,slope=.5*(slope+tilt))
        m.pt(tip,c,pressure*u(.88,1.045),slope=tilt)
        m.f.extend(((j0,k,k+2),(j0,k+2,k+1),(k,k+3,k+2),(k+2,k+3,k+1)))


def thatch(m,p,h,idx):
    """Short brown boots and the mass of folded, dead blades below the heart."""
    rng=Random(PALM_SEED+726+idx)
    u=rng.uniform
    m.shoot(p,0.)
    for j in range(16):
        axis=vec(j*2.4+u(-.23,.32))
        a=p+axis*(h*.066)-UP*(h*u(.04,.17))
        b=p+axis*(h*u(.13,.32))+UP*(h*u(.011,.12))
        c=b+axis*u(.02,.22)*h-UP*u(.15,.36)*h
        old=rng.choice(LITTER[:5])
        m.strip([a,b,c],UP.cross(axis),[.061*h,.118*h,0.],
                [old*.31,old*.48,old*.64],[0.,.007,.021])


def palmettos(sc):
    damaged=Random(PALM_SEED).sample(range(N_CROWNS),N_BROKEN+N_BURNT)
    idx=0
    for i,(d,dist,n,height) in enumerate(PALMS):
        m=Mesh()
        rng=Random(PALM_SEED+i)
        u=rng.uniform
        r=sc.contour(d)-dist
        for j in range(n):
            offset=(j-(n-1)*.5)/max(1,n-1)
            dr,dd=u(-1.05,1.05),1.04*n*offset+u(-.23,.23)
            seat=sc.foot(r+dr,d+dd)
            h=height*u(.75,1.04)
            if i in TALL_SIDE:h*=.95+.48*offset
            p=seat+UP*(h*.233)
            thatch(m,p,h,idx)
            m.strip([seat,p],TANGENT,[.32*h,.22*h],[LITTER[2],LITTER[0]])
            for k in range(FRONDS_PER_CROWN):
                age=(k+rng.random())/FRONDS_PER_CROWN
                theta=k*2.4+u(-.49,.49)+j*1.13
                lift=1.46-1.44*age+u(-.14,.15)
                palm_leaf(m,p,theta,lift,h*u(.79,1.),age,rng,
                          k==8 and idx in damaged[:N_BROKEN],
                          k==4 and idx in damaged[N_BROKEN:])
            idx+=1
        m.flush(sc,'Palmetto %02d'%i,sc.leaf,wind=(20+i,1.59))


def panicle(m,tip,top,bend,side,color,index,slope):
    """One side bears most of the seeds. Vary the tip weight and pitch."""
    # The load of ripe grains curves the head out of plumb. Some stems
    # have lost most of their grains from the windward side.
    phase=noise((tip.x*2.36,tip.y*3.97,index*.34))
    fullness=.93+.38*phase
    axis=top-tip
    knee=tip+axis*.58+UP*.018
    end=top+WIND*(.093+.082*phase)-UP*(.051+.067*phase)
    m.strip([tip,knee,end],TANGENT,[.019,.023,0.],
            [color*.51,color*.82,color],[bend*.84,bend*.94,bend],slope)
    for k in range(4):
        t=.15+.215*k
        root=mix(tip,knee,t/.58) if t<=.58 else mix(knee,end,(t-.58)/.42)
        off=vec(index*1.17+2.2*k+phase*2.)
        pad=.034*fullness*(1.-.17*t)
        peak=root+off*pad+UP*(.061*fullness)+WIND*(.041*t)
        q0=bend*(.84+.16*t)
        q1=bend*(.89+.11*t)
        a=m.pt(root,color*.61,q0,slope=slope)
        v=(peak+root)*.5
        m.pt(v+side*(.018*fullness),color,q1,slope=slope)
        m.pt(peak,color*1.09,q1,slope=slope)
        m.pt(v-side*(.017*fullness),color*.94,q1,slope=slope)
        m.f.append((a,a+1,a+2,a+3))


def grass_fan(m,p,h,rng,flat=False,seedheads=False,yellow=False):
    u=rng.uniform
    tint=rng.choice(GRASS)
    if yellow:
        tint=mix(tint,STRAW[len(m.f)%len(STRAW)],.76)
    count=rng.randint(19,29) if seedheads else rng.randint(8,15)
    for j in range(count):
        head=seedheads and j%5==0
        a=u(0.,tau)
        b=p+vec(a)*u(.015,.122)
        m.shoot(b,.172*cos(a))
        rise=h*u(.65,1.16) if head else h*u(.39,.91)
        extension=(vec(a)*u(.06,.21) if head else vec(a)*u(.25,.77))*h
        extension+=WIND*h*(.79 if flat else .14)
        sag=rise*(.46 if flat else .046 if head else u(.035,.51))
        mid=b+.28*extension+UP*(.64*rise)
        tip=b+extension+UP*(rise-sag)
        side=vec(a+u(.76,2.07))
        w=u(.021,.049) if not head else u(.015,.025)
        col=tint*u(.74,1.23)
        if j%6==1: col=rng.choice(GRASS)
        motion=.211*cap(rise/1.32)*(.59 if flat else 1.)
        slope=-.17-.62*WIND.dot(extension)/max(h,.05)
        if seedheads:
            joint=b+.69*extension+UP*(rise*.88-sag*.39)
            m.strip([b,mid,joint,tip],side,
                    [w,w*.88,w*.67,w*.63 if head else 0.],
                    [col*.23,col*.64,col*.93,col*1.08],
                    [0.,motion*.227,motion*.61,motion*.84],slope,twist=.036*sin(a))
        else:
            m.strip([b,mid,tip],side,[w,w*.81,0.],
                    [col*.31,col*.74,col],[0.,motion*.32,motion*.89],slope,twist=.087*sin(a))
        if head:
            plume=mix(rng.choice(STRAW),col,.19)
            top=tip+UP*(rise*.19)+extension*.42
            panicle(m,tip,top,motion,side,plume,j,slope)


def sea_oats(sc):
    for i,(d,elev,h) in enumerate(OATS):
        m=Mesh()
        rng=Random(OAT_SEED+i)
        u=rng.uniform
        r=min(R1-1.65,sc.contour(d,elev))
        for j in range(rng.randint(7,12)):
            p=sc.foot(r+u(-.64,.54),d+u(-1.37,1.37),.112)
            # Salt and backwash stunt the stems on the low side of a fan.
            vigour=.96+.21*noise((p.x*.91,p.y*.97,7.33))
            grass_fan(m,p,h*u(.61,1.03)*vigour,rng,i in FLATTENED,True,j%6==2)
        m.flush(sc,'Oat panicles %02d'%i,sc.oat,wind=(40+i,2.12+.21*(i%3)))


def salt_shelves(sc):
    for i,(d,w,h) in enumerate(SHELVES):
        rng=Random(SALT_SEED+i)
        u=rng.uniform
        m=Mesh()
        for j in range(8):
            c=d+u(-.46,.46)*w
            r=min(R1-1.8,sc.contour(c,u(.17,.95)))
            for k in range(rng.randint(6,14)):
                x,y=r+u(-.67,.63),c+u(-1.3,1.3)
                a=sc.z(x,y)
                if a<SEA+.04:continue
                sparse=min(abs(y-yy) for yy in YELLOW)<1.47
                # A sparse patch has long dry blades among receding stubs.
                size=h*u(.38,.8)
                if sparse:
                    size=size*.64 if k%3==2 else size*.84+.245
                grass_fan(m,at(x,y,a-.134),size,rng,yellow=sparse)
        m.flush(sc,'Cordgrass %02d'%i,sc.oat,wind=(60+i,2.81))


# Material deposited and exposed by the tide

def stranded(sc):
    """The receding tide leaves eelgrass in irregular ribbons and small eddies."""
    rng=Random(WRACK_SEED)
    m=Mesh()
    u=rng.uniform
    for d,w in WRACK:
        for j in range(WRACK_KNOTS):
            y=d+u(-.5,.5)*w
            r=min(R1-.74,sc.contour(y,.37+.063*cos(y*2.16)))
            if sc.z(r,y)>SEA+1.:continue
            for k in range(rng.randint(3,11)):
                x2,y2=r+u(-.29,.21),y+u(-.41,.42)
                p=sc.foot(x2,y2,.021)
                b=sc.foot(x2+u(-.29,.31),y2+u(.12,.59),.021)
                q=(p+b)*.5+UP*u(.03,.135)
                c=rng.choice(LITTER)*u(.66,1.1)
                m.strip([p,q,b],RADIAL+UP*.62,[.044,u(.04,.16),0.],
                        [c*.68,c,c*.82])
    for d in EDDIES:
        r=min(R1-1.65,sc.contour(d,.66))
        for j in range(STRAWS_PER_EDDY):
            theta=u(-.39,4.86)
            a=u(.31,1.17)
            b=a+u(-.11,.11)
            p=sc.foot(r+.5*a*cos(theta),d+a*sin(theta),.02)
            phi=theta+u(.25,.93)
            q=sc.foot(r+.5*b*cos(phi),d+b*sin(phi),.01)
            c=rng.choice(LITTER+STRAW)
            m.strip([p,(p+q)*.5+UP*u(.045,.21),q],vec(theta)+UP*.64,
                     [.028,u(.034,.096),0.],[c*.45,c,c*.75])
    m.flush(sc,'Cast eelgrass and straw',sc.dry)


def scarp(sc,m,rng,d,w,h,relief,peat):
    """An undercut ledge. The upper face returns to the dune, the toe
    disappears into damp sand. Flakes of peat break off the dark underside.
    """
    u=rng.uniform
    count=round(w*12.)
    n=7
    offset=u(-.2,.28)
    for j in range(count+1):
        t=(j/count-.5)*2.
        y=d+t*w*.5+u(-.023,.023)
        twist=noise((y*.78,7.61,h))
        z=h+offset*t+.094*twist+.033*noise((y*1.7,8.3,3.4))
        x=min(R1-.73,sc.contour(y,max(.16,z)))
        x+=.081*noise((y*2.48,4.11,1.3))
        p=sc.foot(x,y,0.)
        scale=ease((1.-abs(t))/.39)
        a=relief*scale*(1.+.51*twist+u(-.12,.18))
        walk=cap(.48+u(-.29,.35)+.24*twist)
        high=mix(SAND,BLEACH,walk*.59)
        if h<.56:
            high=mix(MUD,SALT,.33+.46*walk)
            a*=cap(.33+.65*noise((y*2.,x*.84,41.3))+.27*twist)
        low=mix(MUD,PEAT,.53)*u(.64,.88)
        # A salt-crusted top breaks away to a darker compact layer.
        profile=((-1.09,-.072,high),(-.47,.46*a,mix(SAND,SALT,.57)),
                 (-.093,.82*a,high),(.022,.69*a,mix(SALT,PEAT,.54)),
                 (-.061,.26*a,low),(-.048,.013,low),(.32,-.106,WET))
        for i,(dr,dz,col) in enumerate(profile):
            if i in (0,1,6):
                b=sc.foot(x+dr,y,-dz)
            else:
                b=p+RADIAL*dr+UP*dz
            b.z-=(1.-scale)*.19
            k=m.pt(b,col*u(.76,1.09))
            if i and j:
                m.f.append((k-n-1,k-n,k,k-1))
        if scale<.1: continue
        for _ in range(rng.randint(0,2)):
            q=sc.foot(x+u(.059,.41),y,u(.008,.036))
            if q.z<SEA+.01:continue
            wide=TANGENT*u(.05,.19)
            peak=q+UP*u(.04,.159)*scale
            hue=mix(WET,SALT,u(0.,.74))
            peat.strip([q-wide,peak,q+wide],RADIAL,
                       [.13,.095,0.],[MUD,hue,WET])


def cuts(sc):
    face,peat=Mesh(),Mesh()
    for i,(d,n) in enumerate(ROOT_CUTS):
        rng=Random(ROOT_SEED+i+13)
        scarp(sc,face,rng,d,4.72+i*.69,.86,.292,peat)
    for i,(d,w) in enumerate(SCOUR):
        rng=Random(ROOT_SEED+i+34)
        scarp(sc,face,rng,d-w*.55,w*1.13,(.364,.336,.425,.508)[i],
              (.162,.147,.176,.206)[i],peat)
    face.flush(sc,'Root ledges and broken crust',sc.sand)
    peat.flush(sc,'Peat fallen into the scours',sc.dry)


def limb(m,spine,radii,colours,n):
    """Ragged tapered root with a continuous bark surface."""
    j=len(m.v)
    across=None
    for i,(p,rad,col) in enumerate(zip(spine,radii,colours)):
        forward=(spine[min(i+1,len(spine)-1)]-spine[max(0,i-1)]).normalized()
        if across is None:across=forward.orthogonal()
        down=forward.cross(across).normalized()
        across=down.cross(forward).normalized()
        for k in range(n):
            phi=(k+.213*i)*tau/n
            offset=across*(rad*cos(phi))+down*(rad*.87*sin(phi))
            # The underside is still wet inside an undercut. The exposed
            # crown has a narrow grey strip where the bark has worn away.
            face=cap(.46+.56*offset.z/rad)
            m.pt(p+offset,col*(.56+.46*face+.11*cos(phi)))
            if i:
                b=j+n*(i-1)
                v=b+k
                w=b+(k+1)%n
                m.f.append((v,w,w+n,v+n))


def roots(sc):
    m=Mesh()
    for i,(d,n) in enumerate(ROOT_CUTS):
        rng=Random(ROOT_SEED+i)
        u=rng.uniform
        for j in range(n):
            y=d-.63+j*1.02+u(-.16,.16)
            x=sc.contour(y,.86)
            size=u(.052,.085)
            arc,rs,colors=[],[],[]
            swing=u(.78,1.45)*(-1 if i==1 else 1)
            if j:
                swing*=.39 if i==0 else -.61
            roll=(-.24,.19,-.16)[i]+.13*j
            for k in range(12):
                t=k/11.
                a=x-.45+1.49*t+.16*sin(t*tau)+u(-.036,.036)
                b=y+swing*t+roll*sin(t*tau*1.12)+u(-.05,.05)
                p=sc.foot(a,b,.076)
                p.z+=sin(t*tau*.5)**.78*(u(.4,.54)-.19*t-.061*j)
                arc.append(p)
                rs.append(size*(1.14-.78*t)*u(.79,1.13))
                colors.append(mix(LITTER[2],LITTER[4],cap(.93-abs(t-.39)*2.5)))
            limb(m,arc,rs,colors,6)
            for k in (2,3,5,6,8,9):
                p=arc[k]
                q=sc.foot(x+u(.29,1.32),y+swing*u(.16,1.69)+roll*(k%3-1)*1.53,.084)
                bow=RADIAL*u(.03,.21)+TANGENT*u(-.17,.18)
                knots=(p,mix(p,q,.28)+bow,mix(p,q,.66)+bow*.32-UP*.046,q)
                limb(m,knots,[.043,.029,.021,.011],
                     (LITTER[1],LITTER[0],LITTER[1],LITTER[2]),4)
    m.flush(sc,'Undercut roots',sc.dry,True)


# The kit batches the near bush crowns, frond fans and sea oats by pigment,
# mixed with the rest of the Cape. The meshes are single user. Alter only the
# growing points in this bank. No objects or keys are unlinked.
def array_of_points(points):
    v=np.empty((len(points),3),dtype='f')
    points.foreach_get('co',v.ravel())
    return v


def band(p,spread=0.):
    r,d=(p[:,:2] @ TO_BANK).T
    return r,d,(r>=R0)&(r<=R1+spread)&(d>D0)&(d<D1)


def thinning(sc):
    """Match the existing crowns by their growing points, then move all the
    fingers belonging to a crown with it. Reduce the old hard star shapes to
    small background leafy sprays. Leave deep pockets as a windbreak.
    """
    from mathutils.kdtree import KDTree
    bodies=[]
    fingers=[]
    for ob in sc.coast.children:
        if not ob.name.startswith('BASE_C.Hammocks'):continue
        if ob.data.users>1:continue
        v=array_of_points(ob.data.vertices)
        if ob.data.materials[0].name.startswith('BASE_C.Coastal'):
            bodies.append((ob,v.reshape((-1,15,3))))
        else:
            fingers.append((ob,v.reshape((-1,4,3))))
    table=KDTree(sum(len(a) for ob,a in bodies))
    targets=[]
    for ob,v in bodies:
        r,d,mask=band(v[:,0],1.2)
        for j in np.flatnonzero(mask):
            bush=v[j]
            x,y,apex=bush[0]
            # _barrier makes the bottom 44 cm below the rooting plane.
            original=float(bush[-1,2])+.44
            origin=np.array((x,y,original))
            height=apex-original
            a,b=r[j],d[j]
            h=sc.z(a,b)
            # Vary along the depth of the strand to soften the inland rim.
            offset=b-(544.-a)*.113+1.43*sin(a*.62)+.81*cos(b*.9)
            dry=opening(offset)
            mass=.71+.19*sin(.209*b+.071*a)+.085*sin(.47*b-.68*a)
            if a>=546.:mass=.72+.26*cos(.75*b)
            # Upper seal of concrete remains legible over the lowest crowns.
            fade=min(ease((b-D0)/9),ease((D1-b)/17.))
            growth=(1.-fade)+fade*mass*dry
            if h<SEA+.18 or a>R1-.57:
                # The two outermost groups also scattered over the edge.
                a=min(R1-.85,sc.contour(b,.36)-.42-.31*max(0.,a-559.))
                x,y=base.shore(a,b)
                h=sc.z(a,b)
                growth*=.53
            local=np.array((x,y,h-.044))
            # Slight horizontal recession in scoured patches.
            scale=np.array((.43+.57*growth,.43+.57*growth,growth))
            table.insert((origin[0],origin[1],0.),len(targets))
            targets.append((origin,local,scale))
            new=local+(bush-origin)*scale
            # The coarse crown is the dark, low tangle *inside* the bush.
            new[:8,2]-=.24*height*growth
            new[0,2]-=.125*height*growth
            new[:,2]=np.maximum(SEA-.053,new[:,2])
            bush[:]=new
        ob.data.vertices.foreach_set('co',v.ravel())
        ob.data.update()
    table.balance()
    targets=np.asarray(targets)
    # Each seven-finger fan is scattered across several material batches.
    # Solve its azimuth from the seven tip rays, and so recover the root.
    allv=np.concatenate([a for ob,a in fingers])
    _,_,mask=band(allv[:,0],1.5)
    v=allv[mask]
    roots,idx=np.unique(v[:,0],axis=0,return_inverse=True)
    idx=idx.ravel()
    mid=(v[:,1]+v[:,3])*.5
    u=v[:,2,:2]-mid[:,:2]
    u/=np.linalg.norm(u,axis=1)[:,None]
    rays=mid[:,:2]-v[:,0,:2]
    def sum_per_fan(p):
        return np.bincount(idx,weights=p)
    axis=np.stack((sum_per_fan(u[:,0]),sum_per_fan(u[:,1])),axis=1)
    axis/=np.maximum(.001,np.linalg.norm(axis,axis=1))[:,None]
    radius=sum_per_fan(u[:,0]*rays[:,0])/np.maximum(.01,sum_per_fan(u[:,0]**2))
    anchors=roots[:,:2]-axis*(.25/.63)*radius[:,None]
    ids=[table.find((x,y,0.)) for x,y in anchors]
    ix=np.array([item[1] for item in ids])
    move=np.array([item[2]<.022 for item in ids])[idx]
    origin,local,scale=np.swapaxes(targets[ix[idx[move]]],0,1)
    sprigs=local[:,None]+(v[move]-origin[:,None])*scale[:,None]
    # Make curved spear tips out of the four-corner leaves.
    m=sprigs[:,0].copy()
    mid=(sprigs[:,1]+sprigs[:,3])*.5
    width=(sprigs[:,1]-sprigs[:,3])*.37
    outer=sprigs[:,2].copy()
    outer[:,2]-=.18*scale[:,2]
    # Turn long, straight spears down towards their tips.
    width[:,:2]*=.84
    outer[:,2]-=.175*np.linalg.norm(outer[:,:2]-m[:,:2],axis=1)
    outer[:,0]+=.03*scale[:,2]
    outer[:,1]+=.056*scale[:,2]
    mid=mid*.55+m*.45
    mid[:,2]+=.095*scale[:,2]
    sprigs[:,1]=mid+width
    sprigs[:,2]=outer
    sprigs[:,3]=mid-width
    sprigs[:,:,2]=np.maximum(SEA-.053,sprigs[:,:,2])
    allv[np.flatnonzero(mask)[move]]=sprigs
    k=0
    for ob,a in fingers:
        ob.data.vertices.foreach_set('co',allv[k:k+len(a)].ravel())
        ob.data.update()
        k+=len(a)


def reground_oats(sc):
    """Keep the four set_cape() channels and root the individual blades.

    The kit draws 28 blades up to 1.45 m from a clump centre. Includes
    the few offsets from the last clumps that landed over open water.
    Move these landward with the rest of each stool, then seat each root.
    """
    me=sc.coast['cape_grass'].data
    blocks=me.shape_keys.key_blocks
    old=array_of_points(blocks[0].data).reshape((-1,3,3))
    centres=(old[:,0]+old[:,1])*.5
    r,d,mask=band(centres,1.52)
    plants=np.flatnonzero(mask)
    r,d=r[mask],d[mask]
    v=old[mask].copy()
    rng=np.random.default_rng(OAT_SEED)
    # Trace the edge once at decimetre spacing. At a falling tide, retain
    # the short bleached groups just above the dark mineral stain.
    axis=np.arange(D0,D1+.2,.16)
    reach=np.array([min(R1-.31,sc.contour(y,.22)) for y in axis])
    edge=np.interp(d,axis,reach)
    excess=np.maximum(0.,r-edge)
    back=excess*1.31+np.minimum(1.,excess*2.)*rng.uniform(.08,.33,len(r))
    r-=back
    v[:,:,:2]-=back[:,None,None]*np.array(base.shore(1.,0.))[None,None,:]
    z=np.array([sc.z(a,b) for a,b in zip(r,d)])
    h=v[:,2,2]-v[:,0,2]-.41
    h0=np.array([opening(b-.06*(553.-a)) for a,b in zip(r,d)])
    # Grow from common rhizomes with bare drifts between. Keeps lone
    # triangular strokes off the open flats without losing the old breeze.
    patches=np.array([noise((a*.86,b*.61,4.3))+.6*noise((a*.34,b*.17,4.1))
                      for a,b in zip(r,d)])
    stems=np.clip(.51+patches*1.84,.0,1.)
    height=(.16+.84*h0)*rng.uniform(.64,1.26,len(h))*stems
    height*=np.clip(1.-.33*excess,.18,1.)
    v[:,0:2,2]=np.maximum(z[:,None]-.095,SEA-.054)
    v[:,2,2]=z+h*height
    v[:,2,0]+=rng.uniform(-.18,.16,len(h))*h
    v[:,2,1]+=rng.uniform(-.51,.24,len(h))*h
    pivot=(v[:,0,:2]+v[:,1,:2])*.5
    v[:,2,:2]=pivot+(v[:,2,:2]-pivot)*height[:,None]
    v[:,2,2]-=.02*(1.-stems)
    for i,b in enumerate(blocks):
        data=array_of_points(b.data).reshape((-1,3,3))
        data[plants]=v+(data[plants]-old[plants])*height[:,None,None]
        b.data.foreach_set('co',data.ravel())
        if i==0:me.vertices.foreach_set('co',data.ravel())
    me.update()


# Low colonies and their planting maps

def instances(sc,label,prototypes,plants):
    """One point per stool. Plant the prototypes at actual root positions
    too, so they and their copies are all inside the SHORE collection.
    """
    stocks=bpy.data.collections.new(P+label+' stock')
    sc.coll.children.link(stocks)
    for ob,(p,scale,yaw,_) in zip(prototypes,plants):
        stocks.objects.link(ob)
        sc.coll.objects.unlink(ob)
        ob.location=p
        ob.scale=scale
        ob.rotation_euler.z=yaw

    rest=plants[len(prototypes):]
    me=bpy.data.meshes.new(P+label)
    me.from_pydata([p[:] for p,scale,yaw,i in rest],[],[])
    ng=bpy.data.node_groups.new(P+label,'GeometryNodeTree')
    ng.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    ng.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    n=ng.nodes
    link=ng.links.new
    gi,go=n.new('NodeGroupInput'),n.new('NodeGroupOutput')
    gi.location=(-680,357)
    go.location=(265,351)
    inst=n.new('GeometryNodeInstanceOnPoints')
    inst.location=(0,351)
    inst.inputs['Pick Instance'].default_value=True
    seeds=n.new('GeometryNodeCollectionInfo')
    seeds.location=(-460,263)
    seeds.inputs['Collection'].default_value=stocks
    seeds.inputs['Separate Children'].default_value=True
    seeds.inputs['Reset Children'].default_value=True
    link(gi.outputs[0],inst.inputs['Points'])
    link(seeds.outputs[0],inst.inputs['Instance'])
    link(inst.outputs[0],go.inputs[0])
    def field(channel,key,height,values):
        vec=key=='FLOAT_VECTOR'
        attr=P+channel
        a=me.attributes.new(attr,key,'POINT')
        a.data.foreach_set('vector' if vec else 'value',
                           np.asarray(values,dtype='f' if vec else np.int32).ravel())
        get=n.new('GeometryNodeInputNamedAttribute')
        get.data_type=key
        get.inputs['Name'].default_value=attr
        get.location=(-250,height)
        link(get.outputs[0],inst.inputs[channel])
    field('Instance Index','INT',18,[s[3] for s in rest])
    field('Rotation','FLOAT_VECTOR',-142,[(0,0,s[2]) for s in rest])
    field('Scale','FLOAT_VECTOR',-301,[s[1] for s in rest])
    me.update()
    ob=bpy.data.objects.new(P+label,me)
    sc.coll.objects.link(ob)
    ob.parent=sc.coast
    ob.modifiers.new(P+'Clonal growth','NODES').node_group=ng
    ob["planted_count"]=len(plants)
    return ob


def myrtle(m,rng,i):
    """Multiple woody leaders, short side shoots, alternate late-season leaves.
    A little open below, fuller at the bright tips. This fills the snaggy
    spaces inside the palmetto fringe, out to the top of the dry sand.
    """
    u=rng.uniform
    shade=rng.choice(MYRTLE)
    p=Vector((0.,0.,-.04))
    drift=vec(u(0.,tau))*u(.05,.23)
    for j in range(rng.randint(14,19)):
        theta=j*2.397+u(-.48,.48)+.43*i
        radial=vec(theta)
        arm=UP.cross(radial)
        reach=u(.16,.77)
        high=u(.69,1.08)*(1.-.53*reach**2)
        end=p+radial*reach+UP*high+drift*high
        knee=p+radial*(reach*.47)+UP*(high*u(.29,.55))+arm*u(-.076,.12)
        foot=p+radial*u(.04,.18)
        color=rng.choice(LITTER[:3])
        m.shoot(foot,.14*cos(theta))
        flex=u(.047,.101)*high
        m.strip([foot,knee,end],arm,[.042,.029,.019],[color*.38,color*.64,color],
                [0.,flex*.14,flex])
        for t in (.12,.42,.74,1.):
            outward=vec(theta+u(-1.86,1.86))
            p0=mix(knee,end,t)
            p1=p0+outward*u(.086,.29)+UP*u(.085,.24)
            if t==1.: p1-=outward*.08
            bend=flex*(.14+.86*t)
            m.strip([p0,p1],arm,[.022,.012],[color*.6,color],[bend,bend*1.34])
            group=shade*u(.85,1.12)
            if rng.random()<.22: group=rng.choice(MYRTLE)
            length=u(.091,.154)
            for k in range(7):
                q=k/6.
                a=theta+k*2.4+t*3.2
                leaf=vec(a)
                b=mix(p0,p1,q)
                size=length*u(.67,1.35)
                blade=leaf*size+UP*(u(-.46,.91)*size)
                width=UP.cross(leaf)*(.49*size)
                col=group*((.76+.32*t)*u(.72,1.27))
                if k==6 and t>.4 and rng.random()<.29:
                    col=mix(col,GRASS[5],u(.19,.61))
                # Differentiate lit shoulders from the black pockets within.
                c=b+blade*.46+UP*(size*.13)
                z=bend*(1.+.34*q)
                v=m.pt(b,col*.48,z)
                m.pt(c-width*.5,col*.97,z+.003)
                m.pt(b+blade,col*1.12,z+.012)
                m.pt(c+width*.5,col*.95,z+.003)
                m.f.append((v,v+1,v+2,v+3))


def scrub(sc):
    mtl=finish('Myrtle and bay',.64,9.8,thin=.137)
    plants=[]
    prototypes=[]
    for i in range(MYRTLE_STOCK):
        m=Mesh()
        myrtle(m,Random(MYRTLE_SEED+i),i)
        prototypes.append(m.flush(sc,'Wax myrtle %02d'%i,mtl,wind=(102+i,1.89+.08*(i%6))))
    for i,(d,r,w,h,n) in enumerate(THICKETS):
        rng=Random(MYRTLE_SEED+403+i)
        u=rng.uniform
        for j in range(n):
            # A ragged line meanders close to the high-water scarp, partly
            # covering the old low-poly stand but stopping short of the beach.
            t=u(-1.,1.)
            x=r+u(-1.27,1.18)+.55*sin(t*3.4)
            y=d+t*w
            p=sc.foot(x,y)
            if p.z<SEA+.63:continue
            scale=h*max(.21,1.-abs(t)**2*.6)*u(.58,1.09)
            sizes=(scale*u(.77,1.34),scale*u(.87,1.39),scale)
            plants.append((p,sizes,u(-.44,.46),rng.randrange(MYRTLE_STOCK)))
    instances(sc,'Bay thickets',prototypes,plants)


def salt_meadow(sc):
    """Small cordgrass tussocks running downslope and skirting the wrack.
    Sporadic, ankle deep at the outer limit. Older, darker material at the toe.
    """
    plants=[]
    prototypes=[]
    depth=0.
    for i in range(MARSH_STOCK):
        rng=Random(MARSH_SEED+i)
        u=rng.uniform
        m=Mesh()
        tint=rng.choice(SALT_BLADES)
        for j in range(rng.randint(64,116)):
            axis=vec(u(0.,tau))
            radial=u(.05,.37)
            p=axis*radial-UP*.104
            h=u(.31,.58)*(.96-radial*1.1)
            hand=UP.cross(axis)
            col=tint*u(.73,1.17)
            if j%5==1:
                col=rng.choice(LITTER)
            if j%4==0: col=rng.choice(SALT_BLADES)
            offset=axis*(radial*u(.48,1.06))+WIND*.086
            k=p+UP*(h*.78)+offset*.41
            head=p+UP*(h*u(.82,1.35))+offset
            width=u(.019,.057)
            # Outermost blades emerge from an inward, buried rhizome.
            # Keep the splayed tips and the accumulated dry skirt at grade.
            buried=p-axis*(radial*.55)-UP*(.029+.153*radial)
            m.shoot(p,.16*axis.x)
            m.strip([buried,k,head],hand,[width*1.12,width*.72,0.],
                    [col*.22,col*.74,col*1.11],[0.,.011,.049*h/.43],twist=.13*axis.y)
        depth=max(depth,-min(p[2] for p in m.v))
        prototypes.append(m.flush(sc,'Marsh tussock %02d'%i,sc.oat,wind=(127+i,2.54)))
    for i,(d,width,h) in enumerate(MARSHES):
        rng=Random(MARSH_SEED+179+i)
        u=rng.uniform
        for k in range(int(width*1.9)+2):
            y=d+u(-.5,.5)*width
            x=min(R1-1.4,sc.contour(y,h+u(-.28,.27)))
            spread=u(.49,1.24)
            rscale=u(.39,1.52)
            rscale*=.9+.51*noise((.13*y,.063*x,4.6))+.23*noise((.41*y,.1*x,6.12))
            tilt=u(-.24,.23)
            for j in range(rng.randint(3,10)):
                t=u(-1.,1.)
                a=x+u(-.53,.53)+t*tilt
                b=y+spread*t
                z=sc.z(a,b)
                if z<SEA+.106:continue
                # Only the low-water fringe runs out of soil. Limit each
                # new shoot to the depth available below its actual seat,
                # including the splayed rhizome on its downslope side.
                seat=sc.surface(a,b)-.013
                size=min(1.74,u(.57,1.21)*rscale*(1.-.49*t*t),(seat-SEA+.056)/depth)
                sizes=(size*u(.73,1.23),size*u(.88,1.29),size)
                yaw=u(-.53,.53)
                order=rng.randrange(MARSH_STOCK)
                # Salinity and erosion leave grass sparse in a root cut.
                if min(abs(b-yy) for yy,num in ROOT_CUTS)<1.24 and z<SEA+1.02:
                    continue
                plants.append((at(a,b,seat),sizes,yaw,order))
    # Low satellite shoots along the downhill sides of two isolated
    # oat stands. Let an occasional runner wander out of the shadow.
    for d,level,drift,n in ((-96.8,1.08,1.,16),(-71.2,.86,-1.,9)):
        rng=Random(MARSH_SEED+round(d*95))
        u=rng.uniform
        centre=sc.contour(d,level)
        for j in range(n):
            t=u(-1.,1.)
            x=centre+.79+u(-.24,.49)+t*.29
            y=d+drift*(1.61*t+.27+u(-.22,.24))
            z=sc.surface(x,y)
            if x>R1-1.0 or z<SEA+.28:continue
            size=u(.41,.88)*(1.-.51*t*t)
            sizes=size*u(.79,1.18),size*u(1.03,1.44),size
            plants.append((at(x,y,z-.018),sizes,u(-.51,.45),rng.randrange(MARSH_STOCK)))
    instances(sc,'Salt marsh',prototypes,plants)


def runners(sc):
    """Creeping salt herbs along the open sand. Wind and drifting sand
    bury the older leaves of the runner. Short pairs turn up on new growth.
    """
    m=Mesh()
    for slot,(d,h,w,pull,n) in enumerate(CREEP):
        rng=Random(CREEP_SEED+slot)
        u=rng.uniform
        r=min(R1-2.3,sc.contour(d,h))
        drift=u(-.61,.66)
        for j in range(n):
            a=drift+j*2.399
            x,y=r+u(-.16,.14),d+u(-.23,.14)
            p=sc.foot(x,y,.064)
            size=u(.36,1.17)*w
            shade=rng.choice(SALT_BLADES+MYRTLE)
            for k in range(10):
                a+=u(-.86,.89)
                step=u(.05,.23)*size
                x+=step*(.29+cos(a))
                y+=step*1.08*(.46*pull+sin(a))
                if x>R1-.47:break
                q=sc.foot(x,y,u(-.05,.036))
                if q.z<SEA+.31: break
                across=(p-q).cross(UP).normalized()
                m.strip([p,q],across+UP*.43,[.034,.024],[LITTER[0],shade])
                p=q
                hand=across if k%2==0 else -across
                sides=(hand,-hand*.69)
                if k%3==0:
                    sides=(*sides,hand.cross(UP))
                for side in sides:
                    joint=p+UP*u(.044,.127)+side*u(.024,.13)
                    q=joint+UP*u(-.082,.096)+side*u(.081,.152)
                    col=shade*u(.96,1.4)
                    if rng.random()<.23:
                        col=rng.choice(LITTER[:4])
                    m.strip([p,joint,q],side.cross(UP)+UP*u(-.37,.51),
                        [.02,u(.069,.132),0.],[col*.59,col*.89,col])
    m.flush(sc,'Creeping beach herbs',sc.oat)


def shell_rake(sc):
    """Fist-sized clods and dull coquina fragments. Keep in small seams
    where moving water has sorted them against a root or a wrack line.
    """
    rng=Random(SHELL_SEED)
    m=Mesh()
    u=rng.uniform
    number=0
    for y,span in FLAKES:
        for j in range(rng.randint(5,13)):
            offset=u(-.55,.55)
            d=y+span*offset
            height=u(.14,.61)+.1*offset
            for k in range(rng.randint(4,13)):
                a=u(-.63,.63)
                b=d+a+u(-.1,.1)
                r=sc.contour(b,height+u(-.07,.07),raw=True)
                r+=u(-.35,.37)
                if r>R1-.36 or sc.z(r,b)<SEA+.06:continue
                p=sc.foot(r,b,.031)
                axis=vec(u(0.,tau))
                side=axis.cross(UP)
                rad=u(.043,.164)
                coarse=u(.38,1.2)
                color=mix(SALT,MUD,cap(.41+.63*offset+u(-.23,.42)))
                if j%5==1:
                    color=mix(SALT,LITTER[1],u(.2,.94))*.69
                hi=p+UP*rad*coarse+axis*(rad*u(-.31,.31))
                color*=.62+.38*ease((p.z-SEA-.1)/.33)
                top=m.pt(hi,color*u(.96,1.11))
                sides=3+(rad>.079)+(rad>.126)
                for q in range(sides):
                    t=tau*q/sides+u(-.28,.28)
                    v=p+axis*rad*cos(t)+side*rad*sin(t)*u(.48,.96)
                    v.z+=u(-.033,.016)
                    m.pt(v,color*u(.25,.72))
                    m.f.append((top,top+1+((q+1)%sides),top+1+q))
                number+=1
    ob=m.flush(sc,'Fragments on the tide mark',sc.dry)
    ob['count']=number


def reed_litter(sc):
    """Matted brown cordgrass and cast stems trapped behind the shell rakes."""
    m=Mesh()
    rng=Random(3917)
    u=rng.uniform
    for centre,span,level,n in RAKES:
        slope=u(-.17,.14)
        for j in range(n):
            t=u(-.5,.5)
            d=centre+t*span
            h=max(.08,level+t*slope+u(-.12,.17))
            r=min(R1-.62,sc.contour(d,h))
            bed=sc.surface(r,d)
            if bed<SEA+.044 or bed>SEA+.78:continue
            # Windrows follow the high-water contour in broken, overlapping
            # wisps. Bury each of the two long sides in the actual bank.
            wide=u(.24,.72)*(1.-.59*abs(t))
            high=u(.064,.177)*(.68+wide*.54)
            skew=u(-.41,.31)
            hue=rng.choice(LITTER[:5])*u(.31,.67)
            line=[]
            for index,t2 in enumerate((-1.,-.58,-.07,.39,1.)):
                c=d+wide*t2
                x=r+wide*(skew*t2+u(-.14,.14))
                depth=wide*u(.16,.44)
                seat=at(x,c,sc.surface(x,c))
                arch=high*(.98-1.17*t2*t2)*u(.49,1.27)
                mid=seat+UP*arch
                line.append(mid)
                k=m.pt(at(x-depth,c,sc.surface(x-depth,c)-.057),MUD*.57)
                m.pt(mid,hue*u(.58,1.37))
                m.pt(at(x+depth,c,sc.surface(x+depth,c)-.046),MUD*.69)
                if index:
                    m.f.extend(((k-3,k-2,k+1,k),(k-2,k-1,k+2,k+1)))
            # A kinked stem over the top, one end buried, the other torn.
            side=RADIAL+UP*u(.36,1.09)
            col=rng.choice(LITTER)*u(.56,.91)
            joint=line[rng.choice((1,2,3))]+UP*u(.022,.075)
            m.strip([line[0],joint,line[-1]+UP*u(.04,.12)],side,
                    [.035,u(.046,.092),0.],[col*.39,col,col*.72])
    if m.f:
        ob=m.flush(sc,'Reed litter at the strand',sc.dry)
        ob['count']=len(m.f)//10


def build():
    """Build in contact order. No scene state or handlers to restore."""
    lower_spurs()
    sc=Survey()
    tidal_bank(sc)
    back_slope(sc)
    thinning(sc)
    reground_oats(sc)
    runners(sc)
    shell_rake(sc)
    reed_litter(sc)
    stranded(sc)
    cuts(sc)
    roots(sc)
    salt_shelves(sc)
    salt_meadow(sc)
    scrub(sc)
    palmettos(sc)
    sea_oats(sc)
