"""LC-39A hardstand & Cape, scene B.

The set extends base.GROUND and base.CAPE at their shared origins. X east,
Y north. Dimensions in metres. The black wedge facing is local to the invert.
No spray, luminous surfaces, or changes to the pad collision meshes here.

S2 looks along the crest to the west. S3 favours the eastern gantries and
manifolds. S4 sees the target mast and the apron against grass at grade.
To revise a detail, edit its survey entries below and the corresponding
function. Keep the original weld and smoothing order in build().
"""
import math
from math import sin, cos, pi, tau
import random
import bpy
from mathutils import Vector
import numpy as np
import base
import shared as s

Z, G = base.APRON_Z, base.GRADE
WALL, HALF = base.TRENCH[0]/2, base.WEDGE[0]/2
SOUTH = base.MOUTHS[0]
EDGE = base.APRON_SIZE[0]/2
SILL = base.APRON_Y-base.APRON_SIZE[1]/2
SEEDS = dict(ridge=71039, brick=35027, lane=197, paving=211, steel=645,
             slope=65184, coast=389, bank=360, seepage=63183, valve=3522,
             verge_scale=392, scrub=14406, scrub_scale=702, cable=882, mortar=618)
# Counts include the stations on both sides. Hand edits are in metres.
RIDGE_COLUMNS = 203
RIDGE_STEPS = (7,4,3,2,2,2,2,1,1)
ANCHORS_PER_SIDE = 9
# (cross-trench X, signed distance down the facing, width and length radii)
REFRACTORY_PATCHES = [(-6.24,.13,.54,.23),(-4.32,-.26,.33,.22),
                      (-2.9,1.44,.52,.8),(.76,-.48,.69,.58),
                      (4.21,3.32,1.34,.8),(6.38,-6.23,.73,1.2)]
DRAINS_PER_SIDE = 7
CARBON_PER_SIDE = 4
RUST_TIES = ((-1,-9.65),(-1,-7.1),(-1,-1.03),(-1,4.49),
             (-1,10.55),(1,-5.13),(1,12.76))
SPALLS = ((-1,-13.9),(-1,-11.78),(-1,-8.62),(-1,-5.37),(-1,-4.61),
          (-1,.35),(-1,3.75),(-1,6.43),(-1,11.30),(1,-12.49),
          (1,-9.23),(1,6.89),(1,10.11))
JOINT_BAYS = (-3,-1,0,2)
POURS = [(-1,0,-2),(-1,1,0),(-1,0,2),(1,0,0),(1,2,1)]
PATCHES = [(-1,1,-1),(1,0,-2),(1,2,2)]
# River rock pushed off a track edge and onto the two grass strips
SHOULDER_LOSS = [(1,-63.2),(1,-70.),(1,-112.7),(-1,-92.4),
                 (-1,-95.),(-1,-180.)]
BARE_GRASS = [(1,-60.),(1,-168.6),(-1,-142.2)]
GUARDS = [(1,-31.4),(-1,-11.2)]
ZINC_SPLICES = [(1,-36.5,2),(1,-31.,1),(1,-14.6,2),(-1,-6.7,0)]


# Reconstructed service equipment. Local X is the face normal of a cabinet.
WEST_DOORS = (8,3,4)
WEST_SHEDS = ((-32.,8.,10.,2.167),(-39.,-14.5,3.,1.723),(-35.,-32.,4.,1.196))
EAST_SHEDS = ((42.05,-39.,4.,2.56),(43.05,-19.,8.,2.0))
# The feed lines from the original fixed frame. Nameplate end is always east.
RECEIVERS = ((-1,42,1,.4),(-1,38,-14,.35),(-1,36,21,.30),(-1,31,-29,.41),
             (1,38,-14,.35),(1,31,-29,.41),(1,42,1,.4))
RACK_STATIONS = 22
RACK_SPAN = 4.66
RACK_X = 46.52

# East thermal expansion loops and sighting heads. The existing header solid
# parts are shortened only at their tangencies with the sweeps.
RETURNS = ((42.,-34.),(44.,-22.),(36.,-24.),(44.,32.))
EAST_RISER = (23.07,10.2,1.41,1.36)
TACKS = 4
OBSERVER = ((32.,-28.6,1.),(-32.,-25.2,-1.),(-34.,-34.2,-1.))

RISER_STOREYS = 5
RUNG_COUNT = 45

# SE weather head, inactive banks and camera survey mast
BANK_HEIGHT = 18.3
FLOODS = (-1.,-.34,.34,1.)
SE_MET = 1
MAST_CLIPS = 10
WIND_ARM = .24
TARGET_STEPS = (2.,8.,14.,20.,25.9)

# Ground elevation at the metric ring. The protected camera sees this section
# of the graded octagon at grazing incidence, down to individual windrows.
LANE_A = (88.,17.)
LANE_B = (409.,-237.)
MARGIN_STEPS = 216
GRASS_CANDIDATES = 104000
GRASS_FORMS = 12
BENTS = ('363A2A','505337','616337','72653E','806D49','8B7A50','A38C5E')
CUT_LOT = ((70.,-219.),(327.,-10.))

# Base of the east gas room. Keep its deep shadow under the projecting lintel.
RECESS_BAYS = 6
SLOPE_DRAINS = (-19.5,-9.58,8.76,43.22,52.44)

# Elbows at the apron edge, where straight fabrication was mitred on the blockout.
# The axes, pitch, diameter, materials and bands of each existing line are retained.
APRON_TUBES = ((-.63,.47,'Oxidized'),(0.,.24,'Lagging'),(.63,.34,'Galvanized'))
CROSS_LINES = ((-27.,2.30),(17.,1.98))
BEND_STEPS = 6

# The trees themselves are the common hammocks. Use their measured crowns as
# roots for the fine outline visible between the mound and the metric posts.
CROWN_FORMS = 7
CROWN_SPRAYS = 6
CROWN_REGION = (-550.,-106.,375.,709.)
CROWN_PALETTE = ('283421','334022','4C502E','535732','595832','645D38')

CRYO_STANDS = 13

WELD_SPANS = (('APRON_Services.Oxidized',7.,.096),
            ('APRON_Services.Galvanized',7.,.057),
            ('APRON_local.pipe collars.old zinc',RACK_SPAN,.026))

# West frame at the north end of the apron, just inside the S2 right edge.
WEST_FRAME = (-26.,38.,2.7,2.2)
FRAME_RISES = 4

# Thermal sleeve and scale on the dark header just under the west coping.
HEADER_BANDS = (-13.77,-8.22,-2.91,2.88,8.53,12.24)


class Pad(s._Kit):
    """Batch fixed steel by material using the same members as the common pad."""
    def __init__(self,collection):
        super().__init__('APRON_local')
        self.collection=collection
        self.p=base.GROUND
        self.batch=s._Steel(self,self.p)
        self.m=self.batch.member
        self.f=lambda mat,*pts:s._ground_face(self.batch,mat,*pts)
        self.dark=self.mat('graphite','3D4245',.54,.56,noise=4,bump=.001)
        self.iron=self.mat('iron','2A2827',.61,.62,noise=28,bump=.001)
        self.tin=self.mat('tin','929794',.60,.46,noise=5,bump=.001)
        self.warm=self.mat('old zinc','77746B',.52,.54,noise=3,bump=.001)
        self.zinc=self.mat('patched zinc','B7BCB8',.47,.52,noise=4,bump=.0006)
        self.white=self.mat('old jacket','CFC9B8',.19,.55,noise=2,bump=.001)
        self.blue=self.mat('valve','576E6B',.49,.53,noise=18,bump=.001)
        self.rust=self.mat('ferric','6E3E29',.32,.62,noise=22,bump=.001)
        self.felt=self.mat('tarred joint','46403B',.02,.79,noise=28,bump=.003)
        self.grey=self.mat('old grout','7A746A',0,.79,noise=7,bump=.003)
        self.black=self.mat('recess','18191A',.12,.78,noise=8)
        self.buff=self.mat('flush patch','A19780',0,.84,noise=11,bump=.004)
        self.ochre=self.mat('field oxide','99653E',.37,.63,noise=8)
        self.straw=self.mat('burnt grass','7D7044',0,.91,noise=4)
        self.dirt=self.mat('exposed sand','927854',0,.91,noise=4,bump=.012)
    def flush(self,name):
        self.batch.flush(name)
    def boxm(self,at,size,mat):
        x,y,z=at
        a,b,h=size
        self.m((x,y-b/2,z),(x,y+b/2,z),a,mat,h)
    def pipe(self,a,b,d,mat,n=8):
        self.m(a,b,d,mat,sides=n)


def shared_item(k,name):
    return next(o for o in k.collection.objects if
                o.get('shared_name')=='TOWER_P.G.'+name)


class Finish:
    """Shortcuts for native shader nodes. Numeric colours are scene linear."""
    def __init__(self,mat):
        self.t=mat.node_tree
        self.p=self.t.nodes.get('Principled BSDF')
        self.p.location=(460,120)
        self.t.nodes.get('Material Output').location=(840,120)
        self.obj=self.node('TexCoord',-1740,0).outputs['Object']
    def node(self,what,x,y,label=None):
        n=self.t.nodes.new('ShaderNode'+what)
        n.location=(x,y)
        if label:n.label=label
        return n
    def set(self,n,i,v):
        if isinstance(v,bpy.types.NodeSocket):self.t.links.new(v,n.inputs[i])
        else:n.inputs[i].default_value=v
    def noise(self,v,scale,detail,x,y):
        n=self.node('TexNoise',x,y)
        for a,b in [('Vector',v),('Scale',scale),('Detail',detail),('Roughness',.64)]:
            self.set(n,a,b)
        return n.outputs[0]
    def ramp(self,value,stops,x,y):
        n=self.node('ValToRGB',x,y)
        self.set(n,0,value)
        for i,(t,c) in enumerate(stops):
            e=n.color_ramp.elements[i] if i<2 else n.color_ramp.elements.new(t)
            e.position=t
            e.color=s._rgba(c) if isinstance(c,str) else (c,c,c,1)
        return n.outputs[0]
    def mix(self,a,b,w,x,y,op='MIX'):
        n=self.node('MixRGB',x,y)
        n.blend_type=op
        for i,v in enumerate([w,a,b]):self.set(n,i,s._rgba(v) if isinstance(v,str) else v)
        return n.outputs[0]
    def math(self,op,a,b,x,y):
        n=self.node('Math',x,y);n.operation=op
        self.set(n,0,a); self.set(n,1,b)
        return n.outputs[0]
    def scale(self,v,f,x,y):
        n=self.node('VectorMath',x,y)
        n.operation='MULTIPLY'
        self.set(n,0,v); self.set(n,1,f)
        return n.outputs[0]
    def field(self,name,x,y):
        n=self.node('Attribute',x,y)
        n.attribute_name='APRON_'+name
        return n.outputs['Fac']
    def bump(self,h,amp,strength=.48,x=182,y=-171):
        b=self.node('Bump',x,y)
        for i,v in [('Height',h),('Distance',amp),('Strength',strength)]:self.set(b,i,v)
        self.set(self.p,'Normal',b.outputs[0])


def water_skin(a,at,scale,label,split=False):
    """Sample travelling ripples in metres and real launch seconds. A small
    change in slope moves the reflected sky without shifting the masonry."""
    if split:
        fold=a.node('VectorMath',-2150,-1810)
        fold.operation='ABSOLUTE'
        a.set(fold,0,at)
        at=fold.outputs[0]
    move=a.node('VectorMath',-1910,-1810,'film on '+label)
    move.operation='ADD'
    a.set(move,0,at)
    drift=move.inputs[1]
    for f,t in base.samples(0,base.N+2):
        drift.default_value=(.013*t,-.83*t if split else .0,1.16*t)
        drift.keyframe_insert('default_value',frame=f)
    a.t.animation_data.action.name='APRON_runoff '+label
    return a.noise(a.scale(move.outputs[0],scale,-1600,-1810),3.32,2.6,-1310,-1810)


def facing_shader(mat):
    """Eroded carbon, patched areas and trapped side water on one continuous skin."""
    a=Finish(mat)
    patch=a.field('castable',-770,850)
    track=a.field('scorch',-540,680)
    wet=a.field('channels',-1000,200)
    flow=a.scale(a.obj,(3.4,2.27,1.66),-1500,-150)
    n=a.noise(flow,2.4,4,-1230,10)
    grit=a.noise(a.obj,34.,3,-1180,-410)
    col=a.ramp(n,[(.27,'111416'),(.54,'272527'),(.76,'493E35')],-1050,777)
    col=a.mix(col,'514C47',patch,-506,915)
    col=a.mix(col,'101113',track,-288,832)
    # A rough island can stand proud of a polished rivulet even on a wet surface.
    # Vary their cross sections along the same vectors as the surface runoff.
    slit=a.scale(a.obj,(21.,11.,8.2),-1743,-1131)
    wash=a.noise(slit,1.46,4.2,-1444,-1310)
    path=a.mix(n,wash,.49,-934,-1164)
    # A narrow branch of water can break in a dry pit in the facing.
    gain=a.ramp(wash,[(.29,.014),(.41,.12),(.53,.33),(.64,.57)],-1262,459)
    flow=a.math('MULTIPLY',gain,wet,-968,431)
    pool=a.math('ADD',path,flow,-752,221)
    wetness=a.ramp(pool,[(.31,.008),(.55,.072),(.60,.85),(.744,1.)],-463,307)
    a.set(a.p,'Base Color',a.mix(col,'AEAEBB',wetness,-30,732,'MULTIPLY'))
    rough=a.ramp(pool,[(.30,.83),(.486,.68),(.592,.46),(.76,.204)],-456,-60)
    a.set(a.p,'Roughness',rough);a.set(a.p,'IOR',1.41)
    a.set(a.p,'Specular IOR Level',.245)
    skin=a.ramp(grit,[(.37,.073),(.509,.37),(.612,.88)],-915,-201)
    a.set(a.p,'Coat Weight',a.math('MULTIPLY',skin,wetness,-118,295))
    a.set(a.p,'Coat Roughness',.135)
    a.set(a.p,'Coat IOR',1.333)
    cut=a.ramp(grit,[(.33,.15),(.47,.56),(.59,.68),(.74,.77)],-744,-560)
    tooth=a.mix(cut,n,.38,-320,-500)
    # Use the photographed height of a damaged floor at its recorded 5 m span.
    # Only the height contributes. Its brown dry colour does not belong here.
    import assets
    img=assets.image(assets.path('concrete_floor_damaged_01','disp'),'Non-Color')
    if img.users==0:img.name='APRON_Eroded castable'
    tex=a.node('TexImage',-932,-898,'pits and exposed aggregate')
    tex.image=img
    tex.projection='BOX'
    tex.projection_blend=.26
    a.set(tex,0,a.scale(a.obj,(.2,.2,.2),-1210,-931))
    micro=a.mix(tooth,tex.outputs[0],.52,-384,-694)
    chipped=a.ramp(wash,[(.215,.087),(.451,.30),(.525,.579),(.622,.63)],-870,-1520)
    micro=a.mix(micro,chipped,.19,-128,-736)
    # A thin clear skin shears in opposite directions on the two flanks.
    # Keep castable and pits stationary, even where water catches the sky.
    sheet=water_skin(a,a.obj,(5.5,2.7,2.),'crest',split=True)
    micro=a.mix(micro,sheet,a.math('MULTIPLY',wetness,.47,-18,-947),170,-691)
    a.bump(micro,.016,.63,x=303,y=-249)
    a.set(a.p,'Coat Normal',a.p.inputs['Normal'].links[0].from_socket)


def ridge(k):
    """Refine the original 155 mm facing in place. The surface grid samples every
    shared station. The return face, ties and collision object keep their datums.
    """
    ob=shared_item(k,'Deflector.Facing')
    me=ob.data
    mat=me.materials[0]
    u=random.Random(SEEDS['ridge'])
    prof=np.array(base.WEDGE_PROFILE,dtype=float)
    t=np.r_[0,np.cumsum(np.linalg.norm(np.diff(prof,axis=0),axis=1))]
    steps=np.concatenate([np.linspace(a,b,n,endpoint=False)
                          for a,b,n in zip(t,t[1:],RIDGE_STEPS)]+[t[-1:]])
    row=np.r_[-steps[:0:-1],steps]
    x=np.linspace(-HALF,HALF,RIDGE_COLUMNS)
    # Additional resolution on the long grazing view from the east wall.
    x=np.interp(x,[-HALF,3.14,HALF],[-HALF,.76,HALF])
    X,T=np.meshgrid(x,row)
    Y=np.sign(T)*np.interp(abs(T),t,prof[:,0])
    H=np.interp(abs(T),t,prof[:,1])
    rng=np.random.default_rng(SEEDS['ridge'])
    runoff=np.random.default_rng(SEEDS['seepage'])
    newer=np.zeros_like(X)
    carbon=np.zeros_like(X)
    wet=np.zeros_like(X)
    for xc,tc,w,r in REFRACTORY_PATCHES:
        rim=(abs(X-xc)/w)**3+(abs(T-tc)/r)**3+rng.normal(0,.25,X.shape)
        newer=np.maximum(newer,np.clip(1.74-1.17*rim,0,1))
    for d in (-1,1):
        for i in range(CARBON_PER_SIDE):
            xc=-5.28+i*3.52+u.uniform(-.71,.7)
            r=u.uniform(.65,1.46)
            drift=xc+np.interp(abs(T),t,rng.normal(0,.19,len(t)))
            band=np.exp(-((X-drift)/r)**2)*np.clip(.40+d*T*.69,0,1)
            carbon=np.maximum(carbon,band*u.uniform(.55,.94))
        for i in range(DRAINS_PER_SIDE):
            xc=u.uniform(-7.59,7.59)
            r=u.uniform(.063,.165)
            drift=xc+np.interp(abs(T),t,rng.normal(0,.075,len(t)))
            drift+=runoff.normal(0,.012,(len(row),1))
            width=r*runoff.uniform(.68,1.38,(len(row),1))
            groove=np.exp(-((X-drift)/width)**2)*np.clip(.75+d*T*3,0,1)
            groove*=runoff.uniform(.35,1.18,(len(row),1))
            wet=np.maximum(wet,groove)
    pits=rng.random(X.shape)
    depth=.001+(.006*pits+.018*pits**9)+wet*.009
    X[:,1:-1]+=rng.uniform(-.011,.011,X[:,1:-1].shape)
    depth*=1-.90*newer
    depth*=.64+.36*np.minimum(1.,abs(T)*12)
    ridge_index=len(steps)-1
    depth[ridge_index,::9]=0.0
    Y+=rng.uniform(-.009,.009,X.shape)*np.minimum(1.,abs(T)*5.)*np.clip(15.-abs(Y),0,1)
    H-=depth
    # Preserve every survey station and the densely sampled lip. The steep
    # returns under the launcher can share longer quads between stations.
    stations=np.r_[0,np.cumsum(RIDGE_STEPS)]
    keep=np.r_[np.arange(stations[1]),stations[1]+2,stations[2]+1,stations[2:]]
    keep=np.unique(keep)
    use=ridge_index+np.r_[-keep[:0:-1],keep]
    X,Y,H,newer,carbon,wet=[arr[use] for arr in (X,Y,H,newer,carbon,wet)]
    # Both long edges of the mould, the trailing edges, and the underside are closed.
    points=np.stack((X,Y,H),axis=2).reshape(-1,3)
    nr,nc=X.shape
    idx=np.arange(nr*nc).reshape(nr,nc)
    corners=idx[:-1,:-1].ravel()
    faces=np.stack((corners,corners+1,corners+nc+1,corners+nc),axis=1).tolist()
    surface=len(faces)
    v=points.tolist()
    sides=[]
    for ends in [idx[:,0],idx[:,-1]]:
        sides.append(np.arange(len(v),len(v)+nr))
        v.extend([(points[i,0],points[i,1],points[i,2]-.155) for i in ends])
    a,b=sides
    for i in range(nr-1):
        faces.extend([(a[i],a[i+1],b[i+1],b[i]),
                      (a[i],idx[i,0],idx[i+1,0],a[i+1]),
                      (b[i],b[i+1],idx[i+1,-1],idx[i,-1])])
    faces.append([*idx[0,::-1],a[0],b[0]])
    faces.append([*idx[-1],b[-1],a[-1]])
    me.clear_geometry()
    me.from_pydata(v,[],faces)
    me.update()
    me.polygons.foreach_set('use_smooth',[True]*surface+[False]*(len(faces)-surface))
    for key,mask in [('castable',newer),('scorch',carbon),('channels',wet)]:
        att=me.attributes.new('APRON_'+key,'FLOAT','POINT')
        att.data.foreach_set('value',np.pad(mask.ravel(),(0,2*nr)).astype(np.float32))
    for m in ob.modifiers:
        if m.type=='BEVEL':
            m.width=.009
            m.angle_limit=1.12
    facing_shader(mat)
    # Shallow plug scars in two rows where the facing was tied to the steel.
    for d in (-1,1):
        for i in range(ANCHORS_PER_SIDE):
            x1=-6.75+i*13.5/(ANCHORS_PER_SIDE-1)+u.uniform(-.019,.019)
            y=.178+u.uniform(-.045,.021)
            z=Z-y*(prof[0,1]-prof[1,1])/prof[1,0]
            c=Vector((x1,d*y,z))
            normal=Vector((0,d*.275,.962))
            r=u.uniform(.057,.086)
            k.pipe(c-.036*normal,c-.003*normal,r,u.choice((k.dark,k.felt,k.grey)),10)
            k.pipe(c-.005*normal,c+.001*normal,r*.52,u.choice((k.rust,k.warm,k.dark)),6)
    k.flush('pin impressions')


def nozzles(k):
    """Join the shared branch stubs to the 34 source centres. Bore faces inward."""
    for x,y,z in base.SPRAY_HEADS:
        d=1 if x>0 else -1
        end=Vector((x,y,z))
        a=Vector((d*8.41,y,Z-.606))
        k.pipe(a,end,.136,k.tin,10)
        v=(end-a).normalized()
        k.pipe(end-v*.082,end-v*.010,.171,k.iron,10)
        k.pipe(end-v*.016,end,.177,k.warm,10)
        k.pipe(end-v*.001,end+.001*v,.108,k.black,10)
        if abs(y)>14. or abs(y)<.1 or abs(y-7.4)<.1:
            k.boxm((d*8.74,y+.29,Z-.49),(.25,.095,.23),k.iron)
    # Return feeds lie under the common manifold and enter the lining.
    for d in (-1,1):
        x=d*8.71
        for i in range(-7,8,2):
            y=1.85*i+.49
            z=Z-.38
            k.pipe((x,y,z),(x,y+.067,z),.317,k.warm,12)
            k.boxm((d*8.805,y+.034,z-.12),(.117,.147,.343),k.iron)
            k.pipe((x,y+.037,z-.21),(d*8.829,y+.037,z-.21),.061,k.rust,6)
        for y in (-15.8,15.8):
            k.pipe((x,y,Z-.38),(x,y,Z-2.13),.263,k.dark,12)
            k.pipe((x,y,Z-2.13),(d*8.89,y,Z-2.13),.263,k.dark,12)
            k.pipe((x,y,Z-.47),(x,y,Z-.36),.321,k.tin,12)
    k.flush('quench tips')


def brickwork(k):
    """Glazed firebrick, spalled pockets and iron stains below the ties."""
    r=random.Random(SEEDS['brick'])
    a=Finish(bpy.data.materials['APRON_Burnt firebrick'])
    # Fix the course datum to the invert, with 13 headers in each 2.99 m bay.
    # The mortar is recessed, darker where it holds water under the coping.
    pos=a.node('NewGeometry',-2380,720).outputs['Position']
    xyz=a.node('SeparateXYZ',-2120,540)
    a.set(xyz,0,pos)
    grain=a.noise(pos,32.,2.6,-2132,-494)
    tooth=a.math('MULTIPLY',grain,.013,-1750,-265)
    u=a.math('SUBTRACT',xyz.outputs[1],SOUTH,-1839,868)
    v=a.math('SUBTRACT',xyz.outputs[2],G,-1839,661)
    uv=a.node('CombineXYZ',-1320,620)
    a.set(uv,0,a.math('ADD',u,tooth,-1580,883))
    a.set(uv,1,a.math('ADD',v,tooth,-1580,674))
    br=a.node('TexBrick',-1100,588,'230 mm brick courses')
    br.offset=.5
    br.offset_frequency=2
    for i,val in [('Vector',uv.outputs[0]),('Color1',(0.,0.,0.,1.)),
                  ('Color2',(1.,1.,1.,1.)),('Mortar',(0.,0.,0.,1.)),
                  ('Scale',1.),('Mortar Size',.0065),('Mortar Smooth',.57),
                  ('Brick Width',.23),('Row Height',.325/3)]:
        a.set(br,i,val)
    # Dissimilar batches of fired clay and a few old replacements.
    fire=a.ramp(br.outputs[0],[(.07,'413432'),(.13,'62473B'),(.53,'815640'),
                              (.83,'785344'),(.954,'906855')],-806,523)
    repoint=a.ramp(br.outputs[1],[(.08,.01),(.705,.96)],-826,177)
    fire=a.mix(fire,'322D2A',repoint,-569,592)
    grime=a.p.inputs['Base Color'].links[0].from_socket
    fire=a.mix(fire,grime,.14,-375,532)
    # Radiant heat and sooty wash strongest opposite the five mouths.
    y=a.math('ABSOLUTE',xyz.outputs[1],0,-1921,1530)
    band=a.math('MULTIPLY',y,.088,-1697,1530)
    drift=a.noise(pos,.68,4.8,-1687,1325)
    damper=a.math('MULTIPLY',drift,.34,-1431,1477)
    load=a.math('ADD',band,damper,-1178,1489)
    plume=a.ramp(load,[(.22,.91),(.526,.77),(.782,.24),(.99,.015)],-928,1544)
    run=a.scale(pos,(1.,10.,.71),-978,-832)
    damp=a.noise(run,1.3,3,-748,-835)
    patina=a.ramp(damp,[(.32,.027),(.52,.085),(.69,.565)],-491,-732)
    c=a.mix(fire,'1D1B1C',plume,-134,907)
    c=a.mix(c,'353236',patina,49,673,'MULTIPLY')
    a.set(a.p,'Base Color',c)
    glaze=a.ramp(damp,[(.36,.795),(.46,.63),(.61,.204),(.74,.107)],-298,-1030)
    a.set(a.p,'Roughness',glaze)
    sheet=water_skin(a,pos,(2.,5.8,1.44),'lining')
    film=a.mix(grain,sheet,.47,-357,-418)
    h=a.math('SUBTRACT',film,repoint,-92,-337)
    a.bump(h,.009,.69)
    a.set(a.p,'Coat Weight',a.math('ADD',patina,.146,45,-902))
    a.set(a.p,'Coat Roughness',.126)
    a.set(a.p,'Coat IOR',1.333)
    a.set(a.p,'Coat Normal',a.p.inputs['Normal'].links[0].from_socket)
    # The broken edge is smoke-stained mortar. Expose it in interrupted
    # slivers so that the light does not outline every pocket like a hot rivet.
    edges=random.Random(SEEDS['mortar'])
    for d,y in SPALLS:
        z=Z-r.uniform(.062,.314)
        for j in range(r.randint(2,5)):
            w=r.uniform(.052,.134);h=r.uniform(.021,.052)
            x=d*(WALL-.009)
            v0=[(x,y+w*dy*edges.uniform(.68,1.1),z+h*dz*edges.uniform(.61,1.06)) for dy,dz in
                [(-1,-.8),(.6,-1),(1,-.33),(.98,1),(-.32,.98),(-.95,.33)]]
            v1=[(d*(WALL+.002),y+(p[1]-y)*edges.uniform(1.028,1.136),
                 z+(p[2]-z)*edges.uniform(1.014,1.137)) for p in v0]
            k.f(r.choice((k.rust,k.iron,k.felt)),*v0)
            for i in range(6):
                rim=edges.choice((k.iron,k.felt,k.felt,k.grey,k.rust))
                k.f(rim,v0[i-1],v1[i-1],v1[i],v0[i])
            y+=w+.11;z+=r.choice((-.11,0,.11))
    for d,y in RUST_TIES:
        x=d*(WALL-.005)
        z=Z-.097
        k.boxm((x,y,z),(.023,.18,.121),k.rust)
        k.pipe((x,y,z),(x-d*.033,y,z),.058,k.iron,6)
        for j in range(3):
            w=r.uniform(.011,.033)
            ym=y+r.uniform(-.067,.067)
            length=r.uniform(.36,1.79)
            k.f(r.choice((k.rust,k.ochre,k.felt)),(x,ym-w,z),(x,ym+w,z),
                (x,ym+w*.6,z-length*.73),(x,ym+.005,z-length))
    # Dressed coping blocks. A dark bed behind the nose shows through short
    # open seams and clipped arrises. Plug a few broken corners in old cement.
    for i in range(32):
        y=-15.63+.991*i
        gap=edges.uniform(.008,.026)
        h=edges.uniform(.073,.10)
        x=-WALL+edges.uniform(.017,.027)
        cham=edges.uniform(.008,.018)
        p=edges.uniform(.047,.18) if i in (2,4,9,16,21,22,26,29) else .012
        front=[(x,y,Z-h),(x,y+.991-gap,Z-h),(x,y+.991-gap,Z-.011),
               (x,y+p,Z-.011),(x,y,Z-.011-min(.043,.39*p))]
        back=[(x-.068,v,w+cham*.64) for _,v,w in front]
        ma=edges.choice([k.grey,k.grey,k.felt,k.warm]) if i in (2,11,26) else k.felt
        k.f(ma,*front)
        for j in range(1,5):k.f(ma,front[j-1],back[j-1],back[j],front[j])
        if p>.03:k.f(k.grey,front[3],front[4],(x-.012,y,Z-.008))
    k.flush('repointed wall')


def paving(k):
    """Sawn seals and a few re-pours on the shared 4.9 by 5 m slab grid.
    The fine lift is below the top of the existing seals. Leave footing tops clear.
    """
    ash=s._ground_finish(k,'sand cement','C0B9AE','867F72',.33,12,.004)
    patch=s._ground_finish(k,'new cement','B7B0A3','837B6F',.6,18,.005)
    pale=s._ground_finish(k,'repair fines','C4BCAE','99978B',.7,26,.003)
    y0=SILL+45
    for d in (-1,1):
        for bay in JOINT_BAYS:
            y=y0+bay*5.
            k.boxm((d*(WALL+4.9),y,Z+.0065),(9.78,.036,.009),k.felt)
            k.boxm((d*(WALL+.32),y,Z+.009),(.64,.062,.012),k.iron)
            k.boxm((d*(WALL+.116),y,Z-.029),(.22,.08,.075),k.warm)
        # Narrow wet seam next to the cut. Hardstand stays dry beyond it.
        k.boxm((d*(WALL+.138),0,Z+.003),(.079,30.96,.009),k.felt)
    for i,(d,bay,j) in enumerate(POURS):
        xc=WALL+4.9*(bay+.5)
        k.boxm((d*xc,y0+5*(j+.5),Z+.0007),(4.847,4.96,.0047),
               (ash,patch,ash,pale,patch)[i])
    r=random.Random(SEEDS['paving'])
    for d,bay,j in PATCHES:
        x0=WALL+4.9*bay+.028;y1=y0+5*j+.029
        u=r.uniform(.64,1.47);v=r.uniform(.76,1.33)
        path=[(0,0),(u,0),(u,v*.29),(u*.75,v*.3),(u*.74,v),(.42*u,v),
              (.35*u,v*.86),(.14*u,v*.88),(.13*u,v*.92),(0,v*.92)]
        pts=[(d*(x0+x),y1+y,Z+.004) for x,y in path]
        k.f(pale,*(pts if d>0 else pts[::-1]))
        for a,b in zip(pts,pts[1:]+pts[:1]):k.m(a,b,.017,k.grey,.004)
    k.flush('cast-in seals')


def crawler(k):
    """Riverbed fines track out onto the shoulder. Mown strips have dry bare gaps."""
    rng=random.Random(SEEDS['lane'])
    for d,y in SHOULDER_LOSS+BARE_GRASS:
        scar=(d,y) in BARE_GRASS
        x=21.15 if scar else 19.98
        w=rng.uniform(.42,.75) if scar else rng.uniform(.12,.32)
        h=rng.uniform(1.4,4.1) if scar else rng.uniform(.88,2.3)
        band=[]
        for j in range(19):
            a=tau*j/19.
            y1=y+h*sin(a)*rng.uniform(.79,1.)
            x1=x+cos(a)*w*rng.uniform(.62,1.27)+.02*(y-y1)
            band.append((d*x1,y1,Z+.034+.05*(y1-SOUTH)))
        k.f(k.dirt if scar else k.buff,*(band if d>0 else band[::-1]))
        for j in range(19):
            x1,y1,_=rng.choice(band)
            dx=rng.uniform(-.25,.25);dy=rng.uniform(-.21,.21)
            p=x1+dx,y1+dy,Z+.033+.05*(y1+dy-SOUTH)
            r=rng.uniform(.025,.105)
            if scar:
                k.f(rng.choice((k.straw,k.dirt)),p,(p[0]+r,p[1],p[2]),(p[0]+r,p[1]+r,p[2]+r*.72))
            else:
                k.boxm(p,(r,1.2*r,r*.53),rng.choice((k.warm,k.grey,k.dirt,k.buff)))
    k.flush('track shoulders')


def pipe_maintenance(k):
    """Bent low rub rails by the manifold, and the four re-jacketed cuts."""
    for d,y in GUARDS:
        x=d*45.19
        path=[(x,y,Z),(x,y,Z+.73),(x+d*.028,y+.12,Z+.85),
              (x+d*.128,y+.64,Z+.802),(x,y+1.6,Z+.872),
              (x,y+1.71,Z+.754),(x,y+1.71,Z)]
        for a,b in zip(path,path[1:]):k.pipe(a,b,.064,k.warm,6)
        for pt in (path[0],path[-1]):
            k.boxm(pt,(.23,.23,.09),k.rust)
    for d,y,i in ZINC_SPLICES:
        x=d*46.52+(i-1)*.63
        diameter=(.47,.24,.34)[i]
        z=Z+1.48
        k.pipe((x,y,z),(x,y+1.24,z),diameter+.024,k.zinc,14)
        for dy in (.048,.37,1.16):
            k.pipe((x,y+dy,z),(x,y+dy+.039,z),diameter+.046,k.warm,14)
    k.flush('pipe repairs')


def west_bays(k):
    # Individual service doors, a few shuttered vents. West elevation seen via S2.
    for n,(x,y0,length,h) in enumerate(WEST_SHEDS):
        count=WEST_DOORS[n]
        wide=(length-.12)/count
        k.boxm((x+.021,y0+length/2,Z+.10),(.12,length,.19),k.dark)
        for j in range(count):
            y=y0+.06+wide*(j+.5)
            k.boxm((x+.013,y-wide*.5,Z+.5*h),(.056,.049,h-.046),k.tin)
            k.boxm((x+.041,y,Z+h-.18),(.094,wide-.012,.041),k.warm)
            if j in (0,3,7):
                k.boxm((x+.026,y,Z+h*.642),(.073,wide*.76,h*.34),k.iron)
                for i in range(6):
                    k.boxm((x+.064,y,Z+h*(.495+i*.059)),(.086,wide*.804,h*.029),k.warm)
            else:
                door=k.white if j!=2 else k.warm
                k.boxm((x+.01,y,Z+.45*h),(.028,wide*.81,.69*h),k.dark)
                k.boxm((x+.028,y,Z+.45*h),(.032,wide*.786,.66*h),door)
                k.boxm((x+.063,y+wide*.254,Z+.48*h),(.065,.043,.176),k.iron)
        if n==0:
            for j in (0,2,3):
                y=y0+1.60+1.79*j
                k.boxm((x-.61,y,Z+h+.17),(.72,1.05,.22),k.tin)
                k.boxm((x-.61,y,Z+h+.30),(.82,1.13,.061),k.warm)
    k.flush('western service doors')


def east_bays(k):
    # Dress the three shallow access panels on each shared enclosure.
    for x,y0,length,h in EAST_SHEDS:
        w=length*.18
        for j in range(3):
            y=y0+length*.25*(j+1)
            z=Z+h*.52
            x1=x+.060
            k.boxm((x1+.034,y,z+.35*h),(.138,w+.109,.049),k.warm)
            for d in (-1,1):
                k.boxm((x1+.007,y+d*.455*w,z),(.033,.041,.684*h),k.dark)
                k.boxm((x1+.009,y,z+d*.33*h),(.026,.918*w,.045),k.warm)
                for v in (-1,1):
                    k.boxm((x1+.023,y+d*.454*w,z+v*.241*h),(.045,.037,.115),k.zinc)
            if j!=1 or h>2.3:
                # Louvres with daylight lip and a dark angled slot behind each fin.
                n=8 if j==1 else 6
                z1=z+.112*h
                k.boxm((x1+.005,y,z1),(.02,w*.69,.26*h),k.black)
                for i in range(n):
                    ht=z1+h*.244*(i/(n-1)-.5)
                    # The outermost fin has taken a knock on two doors.
                    tip=0.
                    if (j==2 and i==n-1) or (j==0 and i==0 and length>5):tip=.022*(-1 if j else 1)
                    k.m((x1+.027,y-w*.365,ht-tip),(x1+.027,y+w*.365,ht+tip),
                        .072,k.warm if j==0 else k.tin,.033)
                k.boxm((x1+.046,y,z1+.153*h),(.119,w*.798,.061),k.zinc)
            else:
                k.boxm((x1+.02,y,z+.215*h),(.06,w*.67,.112),k.blue)
            k.boxm((x1+.021,y-.26*w,z-.19*h),(.039,.072,.169),k.dark)
            k.boxm((x1+.057,y-.26*w,z-.19*h),(.063,.032,.077),k.tin)
        # End wall folded flashings with some projecting conduit and clip boxes.
        y=y0-.041
        width=2.1 if length>5 else 3.7
        for i in range(1,5):
            xc=x-width*i/5.
            k.boxm((xc,y+.021,Z+.45*h),(.037,.063,h*.884),k.tin)
        k.boxm((x-.28*width,y-.014,Z+h*.5),(.28,.146,.42),k.tin)
        k.pipe((x-width*.28,y-.046,Z+.03),(x-width*.28,y-.046,Z+h*.47),.06,k.warm)
        k.pipe((x-width*.28,y-.046,Z+h*.57),(x-width*.28,y-.046,Z+h-.047),.052,k.warm)
        for j in (0,1,2):
            y=y0+length*.25*(j+1)
            k.boxm((x-.14,y,Z+h+.154),(.038,.47,.211),k.black)
            for i in range(2):
                k.boxm((x-.12,y,Z+h+.128+i*.074),(.06,.49,.035),k.tin)
    k.flush('switchgear')


def endcaps(k):
    rng=random.Random(SEEDS['steel'])
    for side,x,y0,r in RECEIVERS:
        xf=-x if side==-1 else x+5.
        z=Z+r+.6
        for j in range(3):
            y=y0+1.05*j
            # Gasket line, spun end and studs
            plate=k.warm if j!=1 else k.white
            if side<0:
                plate={42:(k.tin,k.white,k.warm),38:(k.blue,k.zinc,k.warm),
                       36:(k.warm,k.tin,k.iron),31:(k.warm,k.white,k.dark)}[x][j]
            k.pipe((xf-.14,y,z),(xf+.032,y,z),r*2+.057,k.dark,14)
            k.pipe((xf+.03,y,z),(xf+.081,y,z),r*2+.039,plate,14)
            k.pipe((xf+.078,y,z),(xf+.094,y,z),r*1.38,k.tin if j==0 else plate,14)
            k.pipe((xf+.083,y,z),(xf+.151,y,z),r*.46,k.dark,10)
            k.pipe((xf+.143,y,z),(xf+.175,y,z),r*.298,k.warm if j!=2 else k.rust,6)
            for i in range(6):
                t=tau*(i+.5)/6
                v=y+.87*r*cos(t);h=z+.87*r*sin(t)
                k.pipe((xf+.079,v,h),(xf+rng.uniform(.103,.124),v,h),.044,rng.choice((k.warm,k.iron)),6)
            # Existing safety/isolator raising stem. Ring and bonnet over the rod.
            x1=side*(x+3)
            k.pipe((x1,y,z+r*.975),(x1,y,z+r+.061),.281,k.dark,8)
            k.pipe((x1,y,z+r+.092),(x1,y,z+r+.27),.213,k.blue if j==1 else k.warm,8)
            # Six-sided cap at the stem, and a keeper against the end of the line.
            k.pipe((x1,y,z+r+.475),(x1,y,z+r+.536),.121,k.iron,6)
            if side<0:
                k.pipe((xf,y,Z+.014),(xf,y,Z+.21),.327,k.iron,10)
                k.pipe((xf,y,z-.412),(xf,y,z-.332),.346,k.warm,10)
                k.boxm((xf,y,Z+.029),(.52,.441,.063),k.warm)
    k.flush('line blanks')


def pipe_supports(k):
    """Pad stands have web gussets, top saddles, insulation laps and screwed bands."""
    for side,y0 in ((1,-44.),(-1,-38.)):
        x=side*RACK_X
        for i in range(RACK_STATIONS):
            y=y0+RACK_SPAN*i
            if not -43.99<y<43.3 and i>0:continue
            for j,(dx,w) in enumerate(((-.63,.47),(0.,.24),(.63,.34))):
                # Flat shims underneath the three different diameters.
                h=1.484-.5*w
                width=w*1.19
                k.boxm((x+dx,y,Z+(1.235+h)*.5),(width,.201,h-1.218),k.iron)
            if -43.99<y<8. and side>0:
                for dx in (.87,-.87):
                    k.boxm((x+dx,y,Z+1.16),(.155,.19,.184),k.tin)
                    k.boxm((x+dx,y,Z+.086),(.234,.271,.149),k.warm)
            if side<0 and i%2:continue
            # Give the visible seam of the uppermost line occasional dark bands.
            dx=.63
            for y1 in [y+1.13,y+2.756]:
                k.pipe((x+dx,y1,Z+1.48),(x+dx,y1+.04,Z+1.48),.359,k.warm,10)
        if side<0:continue
        # Fold of the lagging just above the uprights and a small companion
        # instrument line with a slight set between the saddles.
        h=Z+1.41
        k.boxm((x+.784,y0+26.5,h),(.034,53.,.025),k.warm)
        for i in range(12):
            y=y0+RACK_SPAN*i
            y2=y+RACK_SPAN
            k.boxm((x+.94,y,Z+.838),(.22,.086,.083),k.warm)
            if i<11:
                k.m((x+1.037,y,Z+.839),(x+1.037,y2,Z+.839),.043,k.warm)
            if i<10:
                yh=y0+8.83*i
                k.boxm((x+.834,yh+.072,Z+1.456),(.102,.082,.13),k.iron)
                k.pipe((x+.878,yh+.072,Z+1.456),(x+.909,yh+.072,Z+1.456),.062,k.warm,6)
    k.flush('pipe collars')


def align_members(k):
    """Joined framing often has one ledger drawn from each end. Leave one ledger
    there. Avoid coplanar cut faces in the riser. Preserve parent and object names.
    """
    import bmesh
    for mat in ('Oxidized','Galvanized'):
        ob=shared_item(k,'Services.'+mat)
        me=ob.data
        bm=bmesh.new()
        bm.from_mesh(me)
        used=set()
        members=set()
        remove=[]
        for v in bm.verts:
            if v.index in used:continue
            group=set([v]);pending=[v]
            while pending:
                a=pending.pop()
                for e in a.link_edges:
                    b=e.other_vert(a)
                    if b not in group:
                        group.add(b)
                        pending.append(b)
            used.update(p.index for p in group)
            if len(group)!=8:continue
            key=frozenset(tuple(round(c,4) for c in p.co) for p in group)
            if key in members:remove.extend(group)
            members.add(key)
        if remove:
            bmesh.ops.delete(bm,geom=remove,context='VERTS')
            bm.to_mesh(me); me.update()
        bm.free()


def round_pipes(k):
    """Shared steel batches are cylinders with flat end faces and square beams.
    Do not smooth across the cap ring or the four corners of a box."""
    for ob in k.collection.objects:
        if ob.type!='MESH' or not ob.name.startswith((
            'APRON_Services.','APRON_Earthworks.','APRON_local.', 'APRON_C.Site.')):continue
        me=ob.data
        for f in me.polygons:
            if len(f.vertices)>4:
                # Cylinder caps use a full near and far ring. Interior shaft quads
                # can be found by consecutive indices, even after removing duplicates.
                n=len(f.vertices)
                if n>24:continue
                q=f.index+1
                if q+n>=len(me.polygons):continue
                r=me.polygons[q]
                if len(r.vertices)!=n or abs(f.normal.dot(r.normal)+1.)>.0001:continue
                if min(r.vertices)!=min(f.vertices)+n:continue
                for j in range(q+1,q+n+1):me.polygons[j].use_smooth=True


def steel_finish(k):
    """Insulation repairs end at bands. Cladding follows the fixed pipe,
    with short rolls of different age and a thin shadow at the lower lap."""
    def sheath(name,light,dark,circumference):
        mat=k.mat(name,light,.49,.497,noise=15,bump=.0013)
        a=Finish(mat)
        pos=a.node('NewGeometry',-2188,893).outputs['Position']
        xyz=a.node('SeparateXYZ',-1882,741);a.set(xyz,0,pos)
        age=a.noise(a.scale(pos,(1.6,3.65,.55),-1621,1277),1.,4,-1361,1283)
        n=a.noise(pos,.48,3,-1662,525)
        par=a.math('MULTIPLY',n,.181,-1368,512)
        dist=a.math('ADD',xyz.outputs[1],par,-1138,599)
        freq=a.math('MULTIPLY',dist,1./circumference,-910,608)
        step=a.math('FRACT',freq,0,-707,830)
        region=a.math('FLOOR',freq,0,-702,423)
        seed=a.node('TexWhiteNoise',-487,397)
        seed.noise_dimensions='1D'
        a.set(seed,'W',region)
        rolls=a.ramp(seed.outputs[0],[(.03,.268),(.82,.89),(.98,.96)],-257,395)
        lap=a.ramp(step,[(0.,.52),(.018,.15),(.07,0.),(.956,.023),(.999,.42)],-402,961)
        marks=a.ramp(age,[(.31,.455),(.442,.044),(.561,.024),(.70,.389)],-899,1421)
        stain=a.math('ADD',lap,marks,-93,1153)
        col=a.mix(dark,light,rolls,20,439)
        a.set(a.p,'Base Color',a.mix(col,'514632',stain,227,931))
        rough=a.ramp(age,[(.26,.68),(.52,.418),(.72,.715)],-429,-120)
        a.set(a.p,'Roughness',rough)
        return mat
    tin=sheath('salt dull aluminium','9C9D98','6F7775',2.27)
    cream=sheath('chalked lagging','C3BCAC','8D9188',1.73)
    graphite=sheath('painted conduit','565E64','373E46',3.61)
    for tag,skin in (('Galvanized',tin),('Lagging',cream),('Oxidized',graphite)):
        me=shared_item(k,'Services.'+tag).data
        me.materials.append(skin)
        for f in me.polygons:
            # Long quads only. Never override the existing flanged couplings.
            if len(f.vertices)!=4 or f.area<.796:continue
            x,y,z=f.center
            if ((abs(abs(x)-30.71)<.93 and y<-34. and z<Z+1.) or
                (abs(abs(x)-RACK_X)<.95 and abs(z-Z-1.48)<.24 and abs(y)<14.)):
                f.material_index=len(me.materials)-1
    for index,y in enumerate([-41.67,-39.52,-34.07,-29.18,-25.26,-18.78,-16.86,-8.5,2.16,11.4]):
        x=RACK_X+.63
        z=Z+1.48
        # Field latches kept below the longitudinal seam on the near side.
        k.boxm((x+.165,y,z-.061),(.057,.123,.119),k.tin if index%3 else k.warm)
        k.boxm((x+.195,y-.017,z-.061),(.021,.038,.085),k.iron)
        if index not in (0,2,5,8):continue
        for dy in (-.046,.109):
            k.pipe((x,y+dy,z),(x,y+dy+.038,z),.37,k.dark if index!=5 else k.rust,10)
    k.flush('service clasps')


def service_panels(k):
    """Fade each enamel at its own rate. Oxide bleeds below the louvres and
    water carries scale down from the hinges. Closed cabinets on a live pad."""
    def enamel(name,base_col,metal):
        mat=k.mat(name,base_col,.208,.526,noise=13,bump=.001)
        a=Finish(mat)
        geo=a.node('NewGeometry',-1789,1032)
        world=geo.outputs['Position']
        xyz=a.node('SeparateXYZ',-1521,686);a.set(xyz,0,world)
        leading=a.scale(world,(12.,8.5,.49),-1521,1273)
        rain=a.noise(leading,1.34,3.3,-1222,1272)
        broad=a.noise(world,1.6,4,-1241,306)
        z=a.math('SUBTRACT',xyz.outputs[2],Z,-1165,680)
        age=a.ramp(geo.outputs['Random Per Island'],[(.13,.659),(.92,1.11)],-1016,1703)
        lines=a.ramp(rain,[(.492,.009),(.59,.108),(.674,.313),(.718,.628)],-943,1216)
        silt=a.math('ADD',z,a.math('MULTIPLY',broad,.367,-960,333),-708,597)
        falloff=a.ramp(silt,[(.283,.802),(.5,.463),(.796,.103),(.97,.0)],-508,554)
        salt=a.ramp(broad,[(.24,.44),(.463,.102),(.703,.014)],-501,1723)
        colour=a.mix(base_col,age,1.,-620,1365,'MULTIPLY')
        colour=a.mix(colour,metal,salt,-251,1267)
        colour=a.mix(colour,'744936',lines,-83,955)
        colour=a.mix(colour,'473B32',falloff,140,683,'MULTIPLY')
        a.set(a.p,'Base Color',colour)
        return mat
    green=enamel('washed enamel','76807B','ACA797')
    ash=enamel('chalking paint','B4B1A1','867A71')
    grey=enamel('primer grey','878A86','716359')
    dark=enamel('old dark paint','454B50','6D6357')
    # Pick out the enclosure body, front panels and narrow drip caps.
    for tag in ('Oxidized','Galvanized'):
        me=shared_item(k,'Services.'+tag).data
        me.materials.append(dark)
        me.materials.append(green)
        me.materials.append(ash)
        me.materials.append(grey)
        for face in me.polygons:
            a,b,c=face.center
            for x,y,l,h in EAST_SHEDS:
                if y-.01<=b<=y+l+.01 and Z-.01<=c<=Z+h+.01 and x-3.8<a<=x+.061:
                    if tag=='Oxidized' and face.area>2.1:
                        face.material_index=len(me.materials)-4
                    if tag=='Galvanized' and x-.001<a and .1<c-Z<h*.89:
                        j=round(4*(b-y)/l)-1
                        if 0<=j<3:
                            choice=((-2,-1,-3) if l<5 else (-3,-2,-1))[j]
                            face.material_index=len(me.materials)+choice
    # Intake surrounds and upper machinery on the west buildings.
    for name in ('APRON_local.western service doors.old jacket',
                 'APRON_local.western service doors.old zinc'):
        ob=k.collection.objects.get(name)
        if ob:
            ob.data.materials.append(green)
            ob.data.materials.append(ash)
            for f in ob.data.polygons:
                if f.center.x>-32.1 and 8.<f.center.y<18.:
                    if 10.52<f.center.y<11.77:f.material_index=1
                    elif f.center.z>Z+2.2:f.material_index=2
    # Drip mouldings differ on the replaced intakes. Downpipe, drain shoe and
    # junctions on the two exposed end walls.
    for i,(x,y,length,h) in enumerate(EAST_SHEDS):
        for j in range(3):
            u=x+.073
            v=y+length*(j+1)/4.
            z=Z+h*.52
            w=length*.18
            if (i,j)!=(1,1):
                z1=z+h*.30
                k.boxm((u+.011,v-.173*w,z-.077*h),(.035,.279*w,.114),k.dark)
                k.boxm((u+.03,v-.173*w,z-.066*h),(.011,.184*w,.043),k.warm)
            if j in (2,i):
                k.boxm((u+.043,v+w*.269,z-.19*h),(.11,.097,.152),k.warm if i else k.dark)
        v=y-.123
        u=x-(1.7 if i else 2.99)
        k.pipe((u,v,Z+.094),(u,v,Z+h-.026),.142,k.warm if i else k.tin)
        for dh in (.218,.58*h,h-.189):
            k.boxm((u,v+.052,Z+dh),(.223,.208,.083),k.dark)
        k.boxm((u,v,Z+.137),(.279,.339,.269),k.iron)
        # The cable returns to the box under the fascia. No loose ends.
        u0=x-.28*(2.1 if i else 3.7)
        k.tube('dogleg',[(u,v,Z+h*.764),(u+.17,v-.071,Z+h*.801),
                        (u+.23,v-.079,Z+h*.796),(u0-.19,v-.075,Z+h*.57),
                        (u0-.071,v-.026,Z+h*.532),(u0,v+.062,Z+h*.523)],.031,k.iron,k.p)
    for i,(x,y,l,h) in enumerate(WEST_SHEDS):
        for j in ((1,4,5) if not i else (1,)):
            w=(l-.12)/WEST_DOORS[i]
            c=y+.06+w*(j+.5)
            for z in (.189,.695):
                k.boxm((x+.053,c-w*.386,Z+z*h),(.064,.066,.161),k.warm)
            k.boxm((x+.059,c-.113,Z+.654*h),(.046,.28,.103),k.dark)
    k.flush('service changes')


def mill_edges(k):
    """Small fillets on square framing and folded sheet. Skip the 8-sided
    tubes, all weld sweeps and the broad panels of the mound."""
    for ob in k.collection.objects:
        if not ob.name.startswith(('APRON_Services.','APRON_local.instrument mounts.',
                   'APRON_local.pier fittings.','APRON_local.service changes.',
                   'APRON_local.western service doors.','APRON_local.switchgear.',
                   'APRON_local.stair landings.','APRON_local.deep service recess.',
                   'APRON_local.riser connections.','APRON_local.pipe collars.')):continue
        if ob.type!='MESH':continue
        wide=ob.name.startswith('APRON_Services.')
        k._bevel(ob,.008 if wide else .004)
        m=ob.modifiers[-1]
        m.segments=1
        m.angle_limit=1.16


def salt_air(k):
    """Subdued vertical weathering streaks over zinc, paint and lagging. Each
    length of pipe or steel panel has a different age, even in a joined mesh."""
    for name in ['APRON_Galvanized','APRON_Oxidized','APRON_Lagging','APRON_Fittings',
                 'APRON_local.tin','APRON_local.old zinc','APRON_local.old jacket',
                 'APRON_local.graphite','APRON_local.patched zinc']:
        mat=bpy.data.materials[name]
        a=Finish(mat)
        geo=a.node('NewGeometry',-1190,860)
        hung=a.scale(geo.outputs['Position'],(3.8,4.1,.29),-933,950)
        rain=a.noise(hung,1.65,4,-697,990)
        shade=a.ramp(geo.outputs['Random Per Island'],[(.05,.69),(.82,1.),(.99,1.1)],-712,624)
        aged=a.ramp(rain,[(.34,.025),(.522,.088),(.66,.394),(.75,.67)],-329,982)
        col=a.mix(mat.diffuse_color,shade,1.,-116,531,'MULTIPLY')
        col=a.mix(col,'6C4E39' if 'Galvanized' in name or 'zinc' in name else '473E33',
                  aged,105,891)
        height=a.node('SeparateXYZ',-955,1560)
        a.set(height,0,geo.outputs['Position'])
        z=a.math('SUBTRACT',height.outputs[2],Z,-704,1569)
        z=a.math('MINIMUM',a.math('ABSOLUTE',z,0,-502,1770),
                 a.math('ABSOLUTE',a.math('SUBTRACT',height.outputs[2],G,-905,1997),0,-503,1960),-290,1873)
        stain=a.math('MULTIPLY',rain,.226,-501,1395)
        off=a.math('ADD',z,stain,-293,1526)
        skirt=a.ramp(off,[(.06,.77),(.215,.424),(.51,.032),(.72,0.)],-65,1571)
        a.set(a.p,'Base Color',a.mix(col,'524232',skirt,188,1361,'MULTIPLY'))


def move_end(me,face,offset):
    for i in face.vertices:me.vertices[i].co+=Vector(offset)


def loop_ends(k):
    """Provide real bends at the elbows, with the ends welded on the tangent."""
    dark=shared_item(k,'Services.Oxidized').data
    tin=shared_item(k,'Services.Galvanized').data
    def idx(me):
        return {tuple(round(v,3) for v in f.center):f for f in me.polygons if len(f.vertices)==8}
    a,b=idx(dark),idx(tin)
    verts=[];faces=[]
    rn=random.Random(SEEDS['steel'])
    for x0,y in RETURNS:
        for i in range(3):
            x=x0-.78*i
            h=Z+3.28-.46*i
            r=.306+.031*i
            for y0,d in [(y,-1),(y-3.,1)]:
                key=tuple(round(t,3) for t in (x,y0,h))
                if key not in a or key not in b:continue
                move_end(dark,a[key],(0,0,-r))
                move_end(tin,b[key],(0,d*r,0))
                for j in range(6):
                    t=j*pi/10
                    j0=len(verts)
                    for l in range(8):
                        phase=tau*l/8
                        dy=.115*sin(phase)
                        verts.append((x+.115*cos(phase),y0+d*r+(dy-d*r)*cos(t),
                                      h-r+(r-d*dy)*sin(t)))
                    if j:
                        for l in range(8):
                            m=(l+1)%8
                            faces.append((j0-8+l,j0-8+m,j0+m,j0+l))
                kc=rn.choice([k.warm,k.tin,k.iron])
                k.pipe((x,y0,h-r-.034),(x,y0,h-r+.024),.255,kc)
                k.pipe((x,y0+d*r-.02,h),(x,y0+d*r+.02,h),.245,k.warm)
                k.pipe((x,y0,h-r-.131),(x,y0,h-r-.081),.279,k.dark)
            yv=y-1.
            k.pipe((x,yv,h+.096),(x,yv,h+.221),.217,k.dark)
            k.pipe((x,yv,h+.168),(x,yv,h+.279),.164,k.blue if i<2 else k.rust)
            k.pipe((x,yv,h+.476),(x,yv,h+.519),.109,k.iron)
    dark.update();tin.update()
    if faces:k.mesh('Welded returns',verts,faces,k.tin,k.p,smooth=True)
    k.flush('swept connections')


def sight_heads(k):
    """Turn the two observation heads to separate elevations on their trunnions.
    One covers the low hardware, the other looks above the launcher. The east
    window looks back along the optical range to the metric site."""
    from mathutils import Matrix
    glass=k.mat('polished lens','203037',.44,.107)
    lens=glass.node_tree.nodes['Principled BSDF']
    lens.inputs['Coat Weight'].default_value=.82
    lens.inputs['Coat Roughness'].default_value=.082
    for j,(x,y,d) in enumerate(OBSERVER):
        h=Z+6.77
        post=Vector((x,y,h-.04))
        heading=[-.656,.614,.734][j]
        pitch=[-.05,.235,.57][j]
        attitude=Matrix.Rotation(heading,3,'Z')
        nod=Matrix.Rotation(-pitch,3,'Y')
        def head(u,v,w):
            return post+attitude@(nod@Vector((u,v,w+.04)))
        def baseplate(u,v,w):
            return post+attitude@Vector((u,v,w+.04))
        # Yokes turn with the camera. Only the case itself tilts.
        for key in ('Services.Oxidized','Services.Lamp lens'):
            me=shared_item(k,key).data
            for v in me.vertices:
                a,b,c=v.co-Vector((x,y,h))
                if abs(a)>.68 or abs(b)>.34 or c<-.225 or c>.25:continue
                if abs(a)<.161 and abs(b)<.161 and abs(c+.01)<.001:
                    v.co.z=h-.611
                else:
                    v.co=head(a*d,b*d,c)
            me.update()
        def panel(u,v,w,l,width,thick,mat):
            k.m(head(u-.5*l,v,w),head(u+.5*l,v,w),width,mat,thick)
        for u,v,w,ma in ((.444,.532,.382,k.iron),(.531,.572,.349,k.warm),
                         (.568,.58,.304,k.black),(.575,.585,.226,glass)):
            k.pipe(head(u,0,0),head(v,0,0),w,ma,14)
        # Crown of the coated window, recessed behind the retaining ring.
        ring=[head(.583,.117*cos(tau*n/14),.117*sin(tau*n/14)) for n in range(14)]
        k.mesh('sight glass',ring+[head(.618,0,0)],
               [(14,n,(n+1)%14) for n in range(14)],glass,k.p,smooth=True)
        replacement=j==2
        length=(1.017,.958,1.205)[j]
        metal=k.white if replacement else k.tin
        panel(length*.5-.267,0,.235,length,.655,.047,metal)
        panel(-.31,0,-.21,.36,.522,.089,k.iron)
        # Backplate, seals and ventilation ribs.
        panel(-.615,0,.006,.049,.584,.401,metal)
        panel(-.657,0,-.025,.045,.491,.26,k.dark)
        for dh in (-.077,.002,.081):
            panel(-.689,0,-.025+dh,.042,.36,.047,metal)
        for dv in (-1,1):
            panel(-.084,dv*.294,0,.82,.027,.037,k.tin)
            panel(.424,dv*.286,.158,.478,.048,.147,k.warm)
            k.pipe(head(0,dv*.249,-.04),head(0,dv*.393,-.04),.148,k.iron)
            k.m(baseplate(0,dv*.346,-.567),baseplate(0,dv*.346,-.013),.122,k.tin,.062)
            k.pipe(head(0,dv*.374,-.04),head(0,dv*.411,-.04),.084,k.warm,6)
        k.m(baseplate(-.315,0,-.562),baseplate(.315,0,-.562),.776,k.tin,.109)
        k.pipe((x,y,h-.665),(x,y,h-.53),.531,k.dark,12)
        k.pipe((x,y,h-.758),(x,y,h-.676),.371,k.warm,10)
        # Short flexible feed with real relief at the gland, both ends tied.
        z=h-1.21
        terminal=baseplate(-.226,0,-1.21)
        k.m(baseplate(-.38,0,-1.21),baseplate(-.082,0,-1.21),.257,k.tin,.38)
        start=head(-.631,-.215,-.133)
        end=baseplate(-.362,-.041,-1.19)
        back=attitude@Vector((-1,-.23,0))
        pts=[start]
        for n in range(1,12):
            t=n/12.
            q=start.lerp(end,t)
            q+=back*((.358,.395,.521)[j]*(4*t*(1-t))**.72)
            q.z-=(.14+.15*j)*4*t*(1-t)
            pts.append(q)
        pts.append(end)
        k.tube('armoured loop',pts,.025,k.iron,k.p,res=1)
        k.m(terminal,baseplate(-.226,0,-2.54),.057,k.warm)
        for dv in (-1,1):
            k.m((x-1.2,y+dv*.90,Z+4.729),(x+1.2,y+dv*.90,Z+4.729),.055,k.tin)
            k.m((x+dv*1.2,y-.90,Z+4.729),(x+dv*1.2,y+.90,Z+4.729),.055,k.tin)
            k.m((x+dv*1.2,y,Z+4.24),(x+dv*1.2,y,Z+5.23),.058,k.warm)
    k.flush('instrument mounts')


def cable_loop(k,x,y,side,depth,offset,seed):
    """Short festoon with fixed connectors on the camera pier. Key a
    gust and the pressure response in real seconds, with pinned ends."""
    at=Vector((x+side*1.371,y,Z+4.123))
    pts=[];weights=[]
    for i in range(19):
        t=i/18.
        w=4*t*(1-t)
        pts.append(at+Vector((side*(.035+.098*w),offset+1.35*(t-.5),-depth*w**.79)))
        weights.append(w)
    for p in (pts[0],pts[-1]):
        k.boxm(p-Vector((side*.031,0,0)),(.18,.185,.194),k.dark)
    ob=k.tube('festoon',pts,.026,k.iron,k.p,res=1)
    ob.shape_key_add(name='APRON_fixed',from_mix=False)
    sk=ob.shape_key_add(name='APRON_deflected',from_mix=False)
    sk.slider_min=-1.
    ob.data.shape_keys.name=ob.name+' sway'
    for i,w in enumerate(weights):
        sk.data[i].co=pts[i]+Vector((side*.137,.072,.082))*w
    def jitter(v):
        m=math.floor(v)
        t=v-m
        a,b=(random.Random(seed+i).uniform(-1,1) for i in (m,m+1))
        return a+(b-a)*t*t*(3.-2*t)
    lag=math.hypot(x,y)/343.
    for f,t in base.samples(0,base.N+2):
        blast=max(0.,min(1.,(t+4.89-lag)/1.49))
        u=t-lag
        sk.value=.164*jitter(u*2.9)+blast*(.29+.34*jitter(8.1*u)+.121*jitter(17.*u))
        sk.keyframe_insert('value',frame=f)
    ob.data.shape_keys.animation_data.action.name=ob.name+' swing'


def pier_fittings(k):
    # Differently equipped service platforms. Junction box and dogged lid
    # protect the film drive. The incoming power clips to one inclined leg.
    for i,(x,y,d) in enumerate(OBSERVER):
        if i!=2:
            cable_loop(k,x,y,1,.53 if i==0 else .82,.09,787+i*411)
        if i==1:continue
        z=Z+4.64
        k.box('interlock',(x+1.204,y-.432,z),(.291,.574,.626),k.dark,k.p,bevel=.016)
        k.box('weatherproof lid',(x+1.363,y-.432,z),(.077,.602,.646),k.warm if i==0 else k.tin,k.p,bevel=.014)
        for y1 in (y-.671,y-.19):
            for z1 in (z-.24,z+.24):
                k.pipe((x+1.393,y1,z1),(x+1.431,y1,z1),.064,k.iron,6)
        k.tube('control conduit',[(x+1.238,y-.398,z-.271),(x+1.312,y-.406,z-.493),
                                  (x+1.39,y-.412,z-.58),(x+1.449,y-.482,z-.64),
                                  (x+1.45,y-.809,z-.736),(x+1.37,y-.91,z-.813)],.037,k.iron,k.p)
        k.boxm((x+1.41,y-.69,z+.042),(.047,.045,.21),k.dark)
    k.flush('pier fittings')


def east_riser(k):
    """East pipe support seen edge on against the ribbed wall of the launcher.
    H sections, gusset plates, low kick plates and a caged inspection ladder.
    """
    x,y,dx,dy=EAST_RISER
    for side in (-1,1):
        for a in (-1,1):
            u=x+side*dx
            v=y+a*dy
            for d in (-1,1):
                k.boxm((u+.123*d,v,Z+7.625),(.035,.338,15.25),k.warm if d==-1 else k.tin)
            k.boxm((u,v,Z+15.246),(.327,.383,.034),k.iron)
            for j in (1,2,3,4):
                k.boxm((u,v,Z+3*j),(.33,.369,.346),k.dark)
                k.boxm((u,v,Z+3*j+.161),(.36,.39,.062),k.tin)
    def plate(centre,norm,inner=False):
        cen=Vector(centre)
        n=Vector(norm)
        side=Vector((n.y,-n.x,0.))
        up=Vector((0,0,1.))
        p=cen+n*.067
        poly=[(0,-.139),(.15,-.236),(.231,-.145),(.132,0),
              (.231,.15),(.15,.233),(0,.129),(-.14,.233),
              (-.222,.152),(-.128,0),(-.24,-.148),(-.149,-.236)]
        loop=[p+side*a+up*b for a,b in poly]
        back=[pt-.017*n for pt in loop]
        k.f(k.warm,*reversed(loop))
        k.f(k.iron,*back)
        for i in range(len(poly)):
            k.f(k.iron,loop[i],loop[i-1],back[i-1],back[i])
        if inner:return
        for j in range(TACKS):
            bolt=p+side*(.151 if j%2 else -.151)+up*(.156 if j>=2 else -.156)
            k.m(bolt-n*.005,bolt+n*.036,.041,k.iron)
    for j in range(RISER_STOREYS):
        h=Z+3.*j+1.5
        # The crosses are exactly coplanar on both axes of the shared lattice.
        for nx in (-1,1):
            plate((x+nx*dx,y,h),(nx,0,0))
            plate((x,y+nx*dy,h),(0,nx,0))
            plate((x+nx*dx,y,h),(-nx,0,0),True)
            plate((x,y+nx*dy,h),(0,-nx,0),True)
        for side in (-1,1):
            # Bright flange on the ledger. Rails do not extend into the launcher.
            k.boxm((x+side*dx,y,h-1.385),(.294,dy*2,.035),k.tin)
            k.boxm((x,y+side*dy,h-1.38),(dx*2,.294,.04),k.warm)
    # Ladder against the outer post. Z limit is the original corner post cap.
    u=x+dx+.323
    v=y+.657
    for dv in (-.269,.269):
        k.boxm((u,v+dv,Z+7.55),(.069,.055,15.1),k.warm)
        for j in range(6):
            k.boxm((u-.191,v+dv,Z+.092+3*j),(.418,.07,.075),k.tin)
    k.boxm((x+dx,y,Z+15.084),(.253,2*dy,.179),k.dark)
    for j in range(RUNG_COUNT):
        h=Z+.294+j*.314
        k.m((u,v-.269,h),(u,v+.269,h),.043,k.tin,.033)
    # Half hoops are bent strip of flat bar, held by three vertical flats.
    def hoop(j,h):
        t=pi*j/8
        return (u+.06+.56*sin(t),v+.354*cos(t),h)
    for m in range(8):
        h=Z+3.+1.689*m
        for j in range(8):
            k.m(hoop(j,h),hoop(j+1,h),.026,k.dark,.064)
        for dv in (-1,1):
            k.m((u+.065,v+dv*.354,h),(u,v+dv*.269,h),.028,k.dark,.064)
    for j in (2,4,6):
        k.m(hoop(j,Z+3),hoop(j,Z+14.825),.029,k.warm,.058)
    # Anchor collars and a pair of narrow instrument conduits clipped to the riser.
    for j in range(2):
        x1=x+dx+.11+j*.091
        v1=y-dy+.26
        k.pipe((x1,v1,Z),(x1,v1,Z+13.311),.068,k.dark if j else k.warm)
        for m in range(5):
            k.boxm((x1-.059,v1-.057,Z+.202+3*m),(.207,.361,.088),k.tin)
        k.pipe((x1,v1,Z+13.30),(x1,v1,Z+13.489),.082,k.iron)
    k.boxm((x+dx+.149,y-dy+.26,Z+13.559),(.338,.317,.331),k.warm)
    k.boxm((x+dx+.149,y-dy+.26,Z+13.712),(.375,.381,.046),k.iron)
    k.flush('riser connections')


def weather_head(k,p):
    """Detach the shared three-spoke hub as one native-keyed rotor. No drivers."""
    import bmesh
    centre=Vector(p(.69,0,1.27))
    me=shared_item(k,'Services.Galvanized').data
    bm=bmesh.new()
    bm.from_mesh(me)
    # In this batch the only metal at the end of the wind arm is the spider.
    old=[v for v in bm.verts if (v.co-centre).length<.286]
    if len(old)!=36:
        bm.free()
        return
    faces={f for v in old for f in v.link_faces}
    indices={v:i for i,v in enumerate(old)}
    spoke=k.mesh('Wind rotor',[v.co-centre for v in old],[
        tuple(indices[v] for v in f.verts) for f in sorted(faces,key=lambda f:f.index)],k.tin,k.p)
    bmesh.ops.delete(bm,geom=old,context='VERTS')
    bm.to_mesh(me);me.update();bm.free()
    # Take the cups clear of the stationary boom, even mid-shutter.
    spoke.location=centre+Vector((0,0,.165))
    k.pipe(p(.69,0,1.12),p(.69,0,1.352),.104,k.iron)
    k.pipe(p(.69,0,1.32),p(.69,0,1.474),.069,k.tin)
    k.pipe(p(.69,0,1.37),p(.69,0,1.406),.097,k.dark)
    k.pipe(p(.49,0,1.27),p(.726,0,1.27),.066,k.warm)
    k.m(p(.68,0,1.16),p(0,0,.74),.038,k.tin)
    # Wind-wheel ratio is approximate.
    for j in range(3):
        angle=j*tau/3
        v=(Vector(p(.69+sin(angle),cos(angle),1.27))-centre).normalized()
        # A clockwise rotor. The hollow face receives the wind from behind.
        r=v.cross(Vector((0,0,1)))
        pt=WIND_ARM*v
        k.cyl('Cup',pt,.085,.098,k.warm,spoke,r.to_track_quat('Z','Y'),n=10,r2=.048)
        k.cyl('Cup inside',pt-r*.049,.073,.004,k.iron,spoke,r.to_track_quat('Z','Y'),n=10)
    k.wind_rotor=spoke
    wind=Vector(base.WIND).length
    for f,t in base.samples(0,base.N+2):
        spoke.rotation_euler.z=-t*wind/(3.14*WIND_ARM)
        spoke.keyframe_insert('rotation_euler',index=2,frame=f)
    if spoke.animation_data:spoke.animation_data.action.name='APRON_Wind cups'


def banks(k):
    """Field shades on the back of the unlit flood banks. S3 looks straight
    at the backs of four, at a glancing angle into four others."""
    rng=random.Random(SEEDS['bank'])
    for j,(x,y) in enumerate(s.PAD_POLES):
        at=math.atan2(-x,y)
        def p(u,v,w):
            return (x+u*cos(at)-v*sin(at),y+u*sin(at)+v*cos(at),Z+BANK_HEIGHT+w)
        close=j in (SE_MET,2,3)
        for i,u in enumerate(FLOODS):
            # Vented ballast cover, clips, visor and ear of the trunnion.
            m=k.tin if (j+i)%4==0 else k.warm
            k.pipe(p(u,.215,.405),p(u,.341,.498),.413,k.dark,12)
            if close:
                # The pressed back has three rain-proof ventilation slots.
                ma=rng.choice((k.dark,k.warm,k.dark,k.warm,k.dark))
                k.pipe(p(u,.336,.498),p(u,.37,.519),.364,ma,12)
                for h in (-1,0,1):
                    v=.376-h*.038
                    z=.521+h*.057
                    w=.129 if h==0 else .096
                    k.m(p(u-w,v,z),p(u+w,v,z),.052,k.iron,.027)
                    k.m(p(u-w,v+.009,z+.021),p(u+w,v+.009,z+.021),.04,ma,.022)
                for side in (-1,1):
                    k.m(p(u+side*.252,.16,-.006),p(u+side*.304,.053,.362),.05,k.warm,.045)
                    k.m(p(u+side*.249,0,0),p(u+side*.249,.171,0),.062,k.iron)
                k.m(p(u-.272,-.316,.386),p(u+.272,-.316,.386),.117,m,.036)
                k.m(p(u-.272,-.222,.419),p(u+.272,-.222,.419),.107,m,.038)
                # Rubber pigtail exits below the bonnet and returns under the yoke.
                run=[p(u,.26,.23),p(u+.046,.315,.04),p(u+.114,.23,rng.uniform(-.202,-.098)),
                     p(u+.183,.131,-.092),p(u+.188,.025,.01)]
                for a,b in zip(run,run[1:]):k.m(a,b,.029,k.iron)
        k.pipe(p(0,0,-.64),p(0,0,-.155),.235,k.warm,10)
        for d in (-1,1):
            k.m(p(d*.74,0,-.047),p(0,0,-.806),.047,k.warm)
        if close:
            k.m(p(-.162,.038,-.397),p(.18,.038,-.397),.28,k.dark,.325)
            k.m(p(.077,.08,-.55),p(.077,.08,-16.81),.035,k.iron)
            for dz in (-.62,-2.46,-5.06,-8.8,-12.3,-15.97):
                k.pipe(p(0,0,dz),p(0,0,dz+.108),.238,k.warm if dz!=-8.8 else k.zinc)
        if j==SE_MET:weather_head(k,p)
    k.flush('extinguished floodlights')


def target(k):
    """SE survey mast. Preserve the reference points of the existing pole and
    five white targets. Add the fastening bands, short returns and lens shades."""
    axis=Vector((base.METRIC[0],base.METRIC[1],0)).normalized()
    east=Vector((-axis.y,axis.x,0))
    up=Vector((0,0,1))
    pt0=327.5*axis-7.8*east+G*up
    def P(x,y,h):
        return pt0+x*east+y*axis+h*up
    # The upper pipe sockets into two stepped collars on the heavier base.
    graphite=s._ground_finish(k,'black oxide','575555','333333',2.6,34,.0008,.61)
    graphite.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value=.41
    for lo,hi,w in [(0.,7.78,.335),(7.75,13.75,.296)]:
        k.pipe(P(0,0,lo),P(0,0,hi),w,graphite,14)
        k.pipe(P(0,0,hi-.081),P(0,0,hi+.019),w+.02,k.iron,14)
    for j,h in enumerate(TARGET_STEPS):
        w=.356 if h<7.76 else (.318 if h<13.7 else .276)
        k.pipe(P(0,0,h-.087),P(0,0,h+.066),w,k.iron,12)
        # Drip loop picked up from the back, so the sight face stays clear.
        path=[P(-.027,.14,h-.39),P(-.08,.151,h-.311),P(-.201,.118,h-.24),
              P(-.311,.086,h-.161),P(-.36,.05,h-.077)]
        for a,b in zip(path,path[1:]):k.m(a,b,.027,k.dark)
        k.m(P(-.095,.024,h-.164),P(-.36,.02,h),.038,k.warm)
        k.m(P(-.581,.046,h+.104),P(-.288,.046,h+.104),.282,k.warm,.038)
        k.m(P(-.583,.189,h+.109),P(-.288,.189,h+.109),.037,k.iron,.039)
        k.m(P(-.553,.136,h),P(-.306,.136,h),.037,k.iron,.224)
        k.m(P(-.535,.158,h),P(-.327,.158,h),.024,k.white,.187)
        # The F70 markers resolve as single dark diagonals descending right.
        band=((-1.,1.),(-.375,1.),(1.,-.375),(1.,-1.),(.375,-1.),(-1.,.375))
        k.f(k.black,*(P(-.431+.101*u,.172,h+.093*v) for u,v in band))
    for j in range(MAST_CLIPS):
        h=.1+2.48*j
        w=.354 if h<7.76 else (.316 if h<13.72 else .269)
        k.pipe(P(0,0,h),P(0,0,h+.038),w,k.warm if j==6 else k.iron,10)
        k.pipe(P(-.077,.124,h),P(-.077,.124,h+2.49),.027,k.iron,6)
        k.m(P(.01,.096,h),P(-.126,.119,h),.055,k.warm)
    k.pipe(P(-.077,.124,24.87),P(-.077,.124,25.93),.027,k.iron,6)
    k.pipe(P(0,0,25.971),P(0,0,26.004),.29,k.dark,14)
    k.flush('optical targets')


def approach(k):
    """Graded shell shoulders bridge the height change to the old asphalt.
    The dust and tyre bands are in the pavement, not a second road surface.
    """
    a=np.array(LANE_A)
    b=np.array(LANE_B)
    fwd=(b-a)/np.linalg.norm(b-a)
    n=np.array((-fwd[1],fwd[0]))
    surf=s._ground_finish(k,'aged macadam','706B63','4A4841',.081,4,.008,.878)
    hard=s._ground_finish(k,'capstone','908366','686454',.28,4,.026,.91)
    chip=s._ground_finish(k,'packed shell','908368','6F6353',.43,10,.022,.92)
    road=k.collection.objects.get('APRON_C.Site.Service road')
    if road is not None:
        me=road.data
        me.materials.append(surf)
        for idx,f in enumerate(me.polygons):
            if f.area>2600 and abs(f.center.x-248.5)<.01 and f.normal.z>.98:
                f.material_index=len(me.materials)-1
                break
    m=Finish(surf)
    mpos=m.node('NewGeometry',-1835,960).outputs['Position']
    dp=m.node('VectorMath',-1600,921)
    dp.operation='DOT_PRODUCT'
    m.set(dp,0,mpos);m.set(dp,1,(*n,0))
    offset=m.math('SUBTRACT',dp.outputs[1],float(a.dot(n)),-1382,874)
    wobble=m.noise(mpos,.112,3,-1511,650)
    wobble=m.math('SUBTRACT',wobble,.5,-1212,550)
    width=m.math('ADD',offset,wobble,-1003,843)
    width=m.math('ABSOLUTE',width,0.,-802,827)
    lane=m.math('MULTIPLY',width,1/3.6,-580,889)
    wear=m.ramp(lane,[(.003,.051),(.219,.523),(.36,.125),(.51,.089),(.719,.494),(.823,.201),(.936,.056)],-391,926)
    dry=m.p.inputs['Base Color'].links[0].from_socket
    fleck=m.noise(m.obj,2.34,4,-981,1371)
    salt=m.ramp(fleck,[(.25,.58),(.436,.82),(.57,.96),(.74,1.12)],-715,1431)
    dry=m.mix(dry,salt,.92,-290,1271,'MULTIPLY')
    fade=m.noise(mpos,.029,3,-911,2071)
    age=m.ramp(fade,[(.24,.93),(.394,.82),(.541,.341),(.69,.9)],-631,2156)
    tracks=m.mix(dry,'312D2A',m.math('MULTIPLY',wear,age,-338,2031),61,614)
    # Shell fines are worn into the strip at both edges of the asphalt.
    grain=m.ramp(fleck,[(.24,.505),(.51,.197),(.726,.047)],-571,1802)
    berm=m.math('ADD',width,grain,-296,1722)
    berm=m.ramp(m.math('MULTIPLY',berm,.25,-113,1593),
                [(.69,.0),(.876,.083),(.943,.43),(.996,.861)],95,1495)
    m.set(m.p,'Base Color',m.mix(tracks,'93836B',berm,234,1141))
    m.set(m.p,'Specular IOR Level',.19)
    rng=random.Random(SEEDS['paving'])
    def P(t,d,h):
        return (*(a+(b-a)*t+n*d),G+h)
    for side in (-1,1):
        last=None
        for i in range(MARGIN_STEPS+1):
            u=i/MARGIN_STEPS
            w=side*(4.77+rng.uniform(-.47,.51))
            path=[P(u,rng.uniform(3.308,3.596)*side,.145),P(u,side*rng.uniform(3.639,3.84),.146),
                  P(u,side*rng.uniform(3.986,4.28),.062),P(u,w,-.016)]
            if last is not None:
                for j,mat in enumerate((chip,hard,chip)):
                    ring=[last[j],path[j],path[j+1],last[j+1]]
                    k.f(mat,*(ring if side>0 else ring[::-1]))
            last=path
        for i in range(14):
            u=rng.uniform(.085,.67)
            v=rng.uniform(-2.9,2.93)
            for j in range(rng.randint(3,8)):
                dv=rng.uniform(-.16,.15)
                dt=rng.uniform(.00012,.001)
                k.m(P(u,v,.141),P(u+dt,v+dv,.141),.082,k.felt,.009)
                u+=dt;v+=dv
    k.flush('rolled gravel')
    mat=bpy.data.materials.get('APRON_C.Cut grass')
    if mat:
        m=Finish(mat)
        dry=m.p.inputs['Base Color'].links[0].from_socket
        patch=m.noise(m.obj,.175,5,-1268,832)
        t=m.ramp(patch,[(.25,'413822'),(.46,'50482F'),(.624,'8F7F50'),(.747,'807539')],-812,921)
        worn=m.mix(dry,t,.51,101,845)
        axes=m.scale(m.obj,(.038,.076,.017),-1291,1377)
        grass=m.noise(axes,.63,4,-907,1329)
        hay=m.ramp(grass,[(.25,'876239'),(.44,'59502A'),(.517,'3B4328'),(.73,'797247')],-584,1457)
        m.set(m.p,'Base Color',m.mix(worn,hay,.58,145,1272))
        m.set(m.p,'Specular IOR Level',.102)
        m.set(m.p,'Roughness',.944)


def verge_positions():
    """Mown grass at grade. Exclude the slab, drives, ditch, cabinets, ramps,
    camera pads and the crop of the lined storage road to the north."""
    r=np.random.default_rng(SEEDS['coast'])
    pos=r.uniform(*CUT_LOT,(GRASS_CANDIDATES,2))
    x,y=pos.T
    def distance(a,b):
        ab=np.array(b)-a
        t=np.clip(((pos-a)*ab).sum(axis=1)/(ab*ab).sum(),0.,1.)
        return np.hypot(*(pos-a-t[:,None]*ab).T)
    road=distance(LANE_A,LANE_B)
    mask=(road>4.94)&(x>82)&(abs(x-112.35)>3.31)
    for a,b,w in [((111.,-166.),(166.,-166.),4.12),((86.,-78.),(112.,-166.),4.2),
                  ((166.,-166.),(166.,-219.),4.12),((166.,-219.),(100.,-219.),4.12),
                  ((100.,-219.),(74.,-119.),4.5),((86.,-78.),(80.,-56.),3.71),
                  ((80.,-56.),(84.,22.),5.36)]:
        mask&=distance(a,b)>w
    mask&=~((abs(x-142.)<10.)&(abs(y+191.)<22.4))
    # Broad clusters and occasional loose strands. Less seed at distance.
    t=((x-base.METRIC[0])**2+(y-base.METRIC[1])**2)**.5
    cover=np.interp(t,(0,94,220,360),(.85,1.04,.636,.26))
    prof=r.uniform(.015,1.,(27,29))
    # Smooth field of mown and weather-thinned patches, no hard square boundaries.
    fx=(x-70)/10;fy=(y+219)/8
    a,b=fx.astype(int),fy.astype(int)
    fx-=a;fy-=b
    group=((1-fx)*(1-fy)*prof[a,b]+(1-fx)*fy*prof[a,b+1]+
           fx*(1-fy)*prof[a+1,b]+fx*fy*prof[a+1,b+1])
    mask&=(r.random(len(x))<cover*(.12+2.86*group**2.3))|(road<6.1)
    return np.column_stack((pos[mask],np.full(mask.sum(),G-.008)))


def seed_heads(k,straw):
    """A few patches of uncut sedge follow the shell shoulders and ditch.
    Small groups of stalks rise just above the mown strip, rooted at grade."""
    rng=random.Random(22897)
    a,b=map(Vector,(LANE_A,LANE_B))
    along=(b-a).normalized()
    side=Vector((-along.y,along.x))
    patches=[]
    for i in range(91):
        sign=rng.choice((-1,1))
        t=rng.uniform(.048,.579)
        extent=rng.uniform(.51,3.1)
        d=sign*rng.uniform(4.31,6.93)
        for j in range(rng.randint(2,9)):
            v=d+rng.gauss(0,.34)
            if abs(v)<4.16:continue
            x,y=a.lerp(b,t)+along*rng.gauss(0,extent)+side*v
            if 108.<x<117.:continue
            patches.append([x,y,G+.032*max(0.,(4.95-abs(v))/.79)-.002])
    for i in range(28):
        x0=rng.choice((108.,116.))
        y0=rng.uniform(-156.,-16.)
        for j in range(rng.randint(2,7)):
            patches.append([x0+rng.uniform(-.56,.5),y0+rng.gauss(0,1.75),G-.006])
    forms=bpy.data.collections.new('APRON_rough verge forms')
    for j,h in enumerate((.182,.269,.146,.326,.235,.18)):
        v=[];f=[];pal=[]
        for i in range(14):
            angle=rng.uniform(0,tau)
            dx,dy=math.cos(angle),math.sin(angle)
            w=rng.uniform(.007,.017)
            x,y=rng.gauss(0,.036),rng.gauss(0,.044)
            height=h*rng.uniform(.56,1.08)
            lean=rng.uniform(.2,.72)
            idx=len(v)
            tint=rng.choice([1,2,2,3,4]) if j!=3 else rng.choice((4,5))
            v.extend([(x-dx*w,y-dy*w,-.065),(x+dx*w,y+dy*w,-.065),
                      (x+dx*w*.64+dy*h*lean*.29,y+dy*w*.64-dx*h*lean*.29,height*.68),
                      (x-dx*w*.64+dy*h*lean*.29,y-dy*w*.64-dx*h*lean*.29,height*.68),
                      (x+dy*h*lean,y-dx*h*lean,height)])
            f.extend([(idx,idx+1,idx+2,idx+3),(idx+3,idx+2,idx+4)])
            pal.extend((tint,tint+1))
        ob=k.mesh('uncut sedge',v,f,straw[0],base.CAPE)
        for mat in straw[1:]:ob.data.materials.append(mat)
        ob.data.polygons.foreach_set('material_index',pal)
        ob.location=patches.pop()
        forms.objects.link(ob)
    instantiate(k,patches,forms,'Shell berm',205)
    print('APRON sedge clumps',len(patches)+6)


def wind_at_grade(ng,angle,ins,rough):
    """Apply a wind in pad space after the random turn, before instancing.
    Translate the gust field north at the measured speed on the shot clock."""
    N=ng.nodes.new
    L=ng.links.new
    pos=N('GeometryNodeInputPosition')
    drift=N('ShaderNodeVectorMath')
    drift.operation='ADD'
    L(pos.outputs[0],drift.inputs[0])
    for f,t in base.samples(0,base.N+2):
        drift.inputs[1].default_value=-t*Vector(base.WIND)
        drift.inputs[1].keyframe_insert('default_value',frame=f)
    ng.animation_data.action.name=ng.name+' wind'
    breeze=N('ShaderNodeTexNoise')
    breeze.inputs['Scale'].default_value=.56
    breeze.inputs['Detail'].default_value=1.34
    L(drift.outputs[0],breeze.inputs['Vector'])
    lean=N('ShaderNodeMapRange')
    for i,val in enumerate((.24,.741,-.51 if rough else -.085,.025)):
        lean.inputs[i+1].default_value=val
    L(breeze.outputs[0],lean.inputs[0])
    xyz=N('ShaderNodeCombineXYZ')
    L(lean.outputs[0],xyz.inputs[0])
    xyz.inputs[1].default_value=-.031 if rough else -.004
    rot=N('FunctionNodeRotateRotation')
    rot.rotation_space='GLOBAL'
    L(angle.outputs[0],rot.inputs[0]);L(xyz.outputs[0],rot.inputs[1])
    L(rot.outputs[0],ins.inputs['Rotation'])
    for j,n in enumerate((pos,drift,breeze,lean,xyz,rot)):n.location=(-1408+j*212,-639)


def doorsill(k):
    """Step off the sloping pipe rack into the buried valve pit. A small
    landing for the adjacent stair. No part crosses the eastern driveway."""
    k.box('pit',(80.,-8.09,G+.302),(1.55,2.864,.646),k.grey,k.p,bevel=.034)
    k.boxm((80.,-8.09,G+.628),(1.61,2.894,.092),k.dark)
    k.boxm((80.44,-8.09,G+.741),(.662,2.842,.201),k.tin)
    for j in range(4):
        y=-9.+.62*j
        dia=.18+.07*j
        z=G+.59
        a=Vector((80.,y,z))
        axis=Vector((34.,0.,-12.73)).normalized()
        k.pipe(a-axis*.461,a-axis*.336,dia+.138,k.warm,10)
        k.boxm((80.101,y,G+.706),(.522,.517,.328),k.dark if j==2 else k.tin)
    k.boxm((79.36,-11.87,G+.092),(1.66,2.54,.224),k.grey)
    for y in (-13.,-10.8):
        k.m((79.,y,G+.157),(79.,y,G+1.146),.073,k.tin)
        k.boxm((79.,y,G+.177),(.196,.184,.118),k.warm)
    # Dark air in the terminal opening. Two door faces have been re-skinned.
    for i in (1,3,4):
        y=9.+34./6*(i+.5)
        ma=k.warm if i!=3 else k.dark
        k.boxm((51.007,y,G+4.785),(.123,4.15,1.49),ma)
        for j in range(5):
            k.boxm((51.078,y,G+4.285+.254*j),(.163,4.2,.138),k.iron if i!=3 else k.tin)
        k.boxm((56.21,y,G+6.062),(.243,5.43,.23),k.warm)
        k.m((56.21,y,G+6.047),(56.21,y,Z-3.6),.182,k.dark)
        k.boxm((56.21,y,G+6.013),(.467,.46,.134),k.tin)
    for i in (0,2,3,5):
        y=9.+34./6*i
        k.boxm((62.12,y+.729,G+1.39),(.827,.852,1.591),k.dark)
        k.boxm((62.549,y+.729,G+1.446),(.063,.761,1.17),k.warm if i!=5 else k.tin)
        k.boxm((62.56,y+.929,G+1.318),(.091,.104,.227),k.iron)
        k.boxm((62.12,y+.729,G+2.21),(.994,.968,.112),k.warm)
        k.pipe((61.855,y+.797,G+2.21),(61.855,y+.797,G+6.64),.143,k.tin)
        k.pipe((61.855,y+.797,G+6.64),(60.807,y+.797,G+6.64),.201,k.warm)
        k.boxm((62.02,y+.742,G+.296),(.783,.703,.659),k.grey)
    k.flush('low terminal')


def metric_road(k):
    """Sun and salt on the foreground instrument hoods and the road verge."""
    me=k.collection.objects['APRON_C.Site.Enamel'].data
    hood=s._ground_finish(k,'dull instrument cases','908D82','544F49',2.3,8,.002,.829)
    hood.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.203
    me.materials.append(hood)
    for f in me.polygons:
        x,y,z=f.center
        if 333.<x<352. and -210.<y<-187. and 1.7<z-G<2.43:
            f.material_index=len(me.materials)-1
    # Revetment markers flank the shallow culvert. Mark the hazard only.
    a,b=map(Vector,(LANE_A,LANE_B))
    along=(b-a).normalized()
    side=Vector((-along.y,along.x))
    for j,(t,v,h,drift) in enumerate(((.068,-5.51,.91,.034),(.085,-5.72,.84,-.06),
                                    (.062,5.45,.93,.049),(.079,5.39,.79,-.067))):
        x,y=a.lerp(b,t)+side*v
        root=Vector((x,y,G))
        vec=Vector((drift,.018,h))
        k.m(root-vec*.05,root+vec*.98,.141,k.warm,.098)
        k.m(root+vec*.59,root+vec*.793,.155,k.iron,.107)
        k.m(root+vec*.794,root+vec,.154,k.white if j==1 else k.tin,.11)
    # Narrow returns over the shallow ditch at the buried pipe crossings.
    for j,(t,v) in enumerate(((.076,-5.016),(.074,5.016))):
        x,y=a.lerp(b,t)+side*v
        k.boxm((x,y,G+.064),(4.91,.512,.191),k.grey)
        k.boxm((x,y,G+.151),(4.76,.478,.089),k.dark)
    k.flush('drain markers')



def grade_grass(k):
    """Linked patch instancing, never realised. The 12 seed tufts themselves
    stand on grade and are in APRON. The second collection is an unlinked index."""
    positions=verge_positions().tolist()
    forms=bpy.data.collections.new('APRON_Mown grass forms')
    straw=[k.mat('sedge '+str(i),v,0,.94) for i,v in enumerate(BENTS)]
    for m in straw:
        m.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.16
    r=random.Random(SEEDS['coast'])
    for j in range(GRASS_FORMS):
        verts=[];faces=[];colour=[]
        h=r.uniform(.046,.107)
        offset=r.choice((-.04,.0,.08))
        tint=r.uniform(1.1,len(straw)-1.6)
        for i in range(r.randint(17,35)):
            x,y=r.gauss(0,.157),r.gauss(0,.157)
            a=r.uniform(0,tau)
            length=r.uniform(.34,1.47)*h
            s0=r.uniform(.005,.016)
            dx,dy=s0*cos(a),s0*sin(a)
            tx,ty=length*sin(a)*.61,offset-length*cos(a)*.65
            b=len(verts)
            verts.extend([(x-dx,y-dy,-.019),(x+dx,y+dy,-.022),
                          (x+dx*.51+tx*.32,y+dy*.51+ty*.32,length*.59),
                          (x-dx*.4+tx*.32,y-dy*.4+ty*.32,length*.57),
                          (x+tx,y+ty,length*.83)])
            faces.extend([(b,b+1,b+2,b+3),(b+3,b+2,b+4)])
            c=max(0,min(len(straw)-2,round(r.gauss(tint,1.1))))
            colour.extend([c,c+r.randrange(2)])
        ob=k.mesh('summer cut',verts,faces,straw[0],base.CAPE)
        for m in straw[1:]:ob.data.materials.append(m)
        ob.data.polygons.foreach_set('material_index',colour)
        ob.location=positions.pop()
        forms.objects.link(ob)
    instantiate(k,positions,forms,'Mown verges',SEEDS['verge_scale'])
    seed_heads(k,straw)


def instantiate(k,positions,forms,label,seed):
    points=k.mesh(label,positions,[],None,base.CAPE)
    ng=bpy.data.node_groups.new('APRON_'+label,'GeometryNodeTree')
    for kind in ('INPUT','OUTPUT'):
        ng.interface.new_socket(name='Geometry',in_out=kind,socket_type='NodeSocketGeometry')
    N,L=ng.nodes.new,ng.links.new
    src=N('NodeGroupInput');dst=N('NodeGroupOutput')
    inf=N('GeometryNodeCollectionInfo');ins=N('GeometryNodeInstanceOnPoints')
    inf.inputs['Collection'].default_value=forms
    inf.inputs['Separate Children'].default_value=True
    inf.inputs['Reset Children'].default_value=True
    ins.inputs['Pick Instance'].default_value=True
    spin=N('FunctionNodeRandomValue');angle=N('ShaderNodeCombineXYZ')
    scale=N('FunctionNodeRandomValue')
    spin.inputs[3].default_value=tau
    scale.inputs[2].default_value=.62;scale.inputs[3].default_value=1.38
    scale.inputs['Seed'].default_value=seed
    L(src.outputs[0],ins.inputs['Points']);L(inf.outputs[0],ins.inputs['Instance'])
    L(spin.outputs[1],angle.inputs['Z']);L(angle.outputs[0],ins.inputs['Rotation'])
    L(scale.outputs[1],ins.inputs['Scale']);L(ins.outputs[0],dst.inputs[0])
    for n,p in zip([src,inf,ins,dst,spin,angle,scale],
                 [(-750,300),(-750,80),(60,120),(410,120),(-741,-187),(-506,-135),(-265,-185)]):
        n.location=p
    if label in ('Mown verges','Shell berm'):
        wind_at_grade(ng,angle,ins,label=='Shell berm')
    points.modifiers.new('APRON_'+label,'NODES').node_group=ng
    points['patch_count']=len(positions)


def slab_uvs(k):
    """Parametrise each sloping cast from head to toe. Rain follows that line,
    including where the panels fan out around the shoulder."""
    u=random.Random(SEEDS['slope'])
    for ob in k.collection.objects:
        if not ob.name.startswith(('APRON_Earthworks.Beton','APRON_Shoulder')):continue
        me=ob.data
        uv=np.zeros((len(me.loops),3),np.float32)
        if ob.name.startswith('APRON_Shoulder'):
            # shared Shoulder is a fan of 15 x 17 survey points
            for j,l in enumerate(me.loops):
                i,t=divmod(l.vertex_index,17)
                uv[j,:]=(2.6*i+49.,t/16.,1.)
        else:
            for f in me.polygons:
                if len(f.vertices)!=4:continue
                p=[me.vertices[i].co for i in f.vertices]
                if max(v.z for v in p)-min(v.z for v in p)<1:continue
                # The two short edges are the pour width at the top and foot.
                a,b,c,d=p
                if abs(a.z-b.z)+abs(c.z-d.z)>abs(a.z-d.z)+abs(b.z-c.z):
                    # Side infill, not a paving panel.
                    continue
                high=int(a.z+b.z<c.z+d.z)
                width=((a-b).length+(c-d).length)/2
                xc=u.uniform(0,70.)
                for j,(s1,t) in enumerate(((0,0),(1,0),(1,1),(0,1))):
                    uv[f.loop_start+j,:]=(xc+s1*width,abs(t-high),1.)
        me.attributes.new('APRON_downhill','FLOAT_VECTOR','CORNER').data.foreach_set('vector',uv.ravel())


def pour_marks(k):
    """Register the two long edges of each cast panel in metres. Keep the
    pooled cement, worn edges, grout and water marks tied to those edges."""
    gen=random.Random(38311)
    for ob in k.collection.objects:
        if not ob.name.startswith(('APRON_Earthworks.Beton','APRON_Shoulder')):continue
        me=ob.data
        co=np.zeros((len(me.loops),3),np.float32)
        for f in me.polygons:
            a=f.loop_start
            if len(f.vertices)!=4:continue
            if ob.name.startswith('APRON_Shoulder'):
                pair=min(f.vertices)//34
                for j,vi in enumerate(f.vertices):
                    i,t=divmod(vi,17)
                    span=(i-2*pair)*.5
                    width=3.1+4.03*t/16
                    tone=(.928,1.087,.810,.963,1.032,.987,.78)[pair]
                    co[a+j,:]=span*width,(1-span)*width,tone
                continue
            p,q,r,t=(me.vertices[i].co for i in f.vertices)
            if abs(p.z-t.z)<.22 or abs(p.z-q.z)+abs(r.z-t.z)>abs(p.z-t.z)+abs(q.z-r.z):
                continue
            tone=gen.uniform(.821,1.084)
            if gen.random()<.09:tone=gen.choice([.771,1.19])
            u,v=(p-q).length,(r-t).length
            co[a:a+4,:]=((0,u,tone),(u,0,tone),(v,0,tone),(0,v,tone))
        me.attributes.new('APRON_pour','FLOAT_VECTOR','CORNER').data.foreach_set('vector',co.ravel())


def old_seams(a,col,down,sloped,q):
    field=a.node('Attribute',-2482,2596,'edge distances and cement shade')
    field.attribute_name='APRON_pour'
    sep=a.node('SeparateXYZ',-2218,2614)
    a.set(sep,0,field.outputs['Vector'])
    side=a.math('MINIMUM',sep.outputs[0],sep.outputs[1],-1934,2687)
    # Frayed edges of the cast and short, dense vertical streaks inside them.
    broad=a.noise(a.obj,.518,4.2,-1943,3376)
    chips=a.noise(a.obj,4.55,3.7,-1940,2359)
    dist=a.math('SUBTRACT',side,a.math('MULTIPLY',chips,.095,-1640,2362),-1403,2605)
    seal=a.ramp(dist,[(0.,.475),(.023,.351),(.061,.211),(.27,.043),(.44,0.)],-1156,2608)
    toe=a.math('ADD',down,a.math('MULTIPLY',broad,.118,-1621,3253),-1367,3405)
    cap=a.ramp(toe,[(.05,.518),(.092,.261),(.146,.138),(.437,.01),(.981,.024),
                    (.999,.167)],-1079,3331)
    # Isolated rivulets under the crown, not an even coat of grime.
    streak=a.ramp(q,[(.236,.75),(.424,.073),(.569,.016),(.644,.038),(.74,.84)],-1189,2049)
    amplitude=a.ramp(down,[(0,.89),(.079,.643),(.19,.396),(.42,.094),(.73,.041),
                           (.937,.117),(.999,.371)],-844,2304)
    drain=a.math('MULTIPLY',streak,amplitude,-546,2253)
    stain=a.math('ADD',seal,a.math('ADD',cap,drain,-427,2949),-173,2674)
    stain=a.math('MULTIPLY',stain,sloped,61,2474)
    toned=a.mix(col,sep.outputs[2],sloped,-653,1833,'MULTIPLY')
    worn=a.mix(toned,'6F6253',stain,81,1985,'MULTIPLY')
    return worn


def patched_slope(k):
    """Chip out and regrout lengths of the east joints, where ageing shows
    in the long lens. This is on the pitched face, clear of the stair treads."""
    rng=random.Random(1796)
    dark=s._ground_finish(k,'washed sand','A59886','796F62',.81,4.,.008,.844)
    pale=s._ground_finish(k,'cast again','A89F8E','928675',1.7,7.,.004,.92)
    rust=s._ground_finish(k,'stained repair','A89379','777261',2.41,5.,.006)
    def P(y,t,d=.012):
        return (EDGE+t*(79.-EDGE),y,Z+t*(G-Z)+d)
    def joint(index,t):
        return 9.-(1.-index/12.)*(9.-SILL+t*(SILL-SOUTH))
    for n,(j,t,height,width,side) in enumerate(((1,.022,.057,.43,-1),(3,.64,.069,1.12,1),
                    (4,.0,.126,.82,1),(5,.386,.049,.75,-1),(9,.746,.089,.952,1),
                    (11,.192,.033,1.187,-1))):
        points=[]
        for u,v in ((.076,0),(.88,0),(.88,.16),(1.,.16),(1.,.57),(.866,.58),
                    (.866,.692),(.794,.692),(.794,1),(.076,1)):
            frac=t+v*height
            y=joint(j,frac)+side*(width*u+rng.uniform(-.028,.028))
            points.append(P(y,frac))
        k.f((dark,pale,pale,rust,pale,rust)[n],*(points if side<0 else points[::-1]))
    # Tar plugs spread away from the corners. Ends feather below visibility.
    for i in range(19):
        j=rng.choice((0,1,2,3,4,5,6,8,9,10,11))
        t=rng.uniform(.004,.07) if i<12 else rng.uniform(.22,.84)
        v=rng.choice((-1,1)) if j!=0 else 1.
        y=joint(j,t)
        step=rng.uniform(.045,.273)
        length=rng.randint(5,13)
        w=rng.uniform(.009,.029)
        slope=rng.uniform(.0006,.005)
        for m in range(length):
            dy=v*rng.uniform(.023,step)
            dt=rng.uniform(-.0032,slope*2.1)
            w1=max(.0012,w*rng.uniform(.59,1.12))
            pts=[P(y,t-w/29.45),P(y,t+w/29.45),P(y+dy,t+dt+w1/29.45),P(y+dy,t+dt-w1/29.45)]
            k.f(k.felt if i%4 else dark,*(pts if v>0 else pts[::-1]))
            y+=dy;t+=dt;w=w1
    k.flush('slope repairs')


def cross_feed(k):
    """L03. A low run picked up on piers, turning across the south shoulder
    below the stair. Slope and drop follow the concrete all the way to grade."""
    def face(x,y,rise=0):
        return Vector((x,y,Z+(x-EDGE)*(G-Z)/(79.-EDGE)+rise))
    a=face(56.1,-13.77)
    b=face(56.1,-24.57)
    c=face(78.11,-50.21)
    up=Vector((0,0,1))
    k.box('branch housing',a+up*.558,(1.12,1.42,1.679),k.warm,k.p,bevel=.043)
    k.boxm(a+up*1.405,(1.162,1.481,.104),k.tin)
    k.boxm(a+up*.211,(1.32,1.516,.892),k.grey)
    k.boxm(a+Vector((.553,-.075,1.028)),(.12,.814,.547),k.dark)
    k.boxm(a+Vector((.608,-.075,1.039)),(.069,.773,.453),k.tin)
    # Shallow radius changes at the turn and return. A pair of conduits
    # follow the line back into the valve pit.
    tangent=(c-b).normalized()
    for j,(dx,rise,d,mat) in enumerate(((.036,.809,.314,k.warm),(-.311,.789,.175,k.dark),
                                          (.354,.79,.109,k.tin))):
        step=Vector((dx,dx*.35,rise))
        start=a+step
        turn=b+step
        end=c+step
        arc0=turn+Vector((0,1.31,0))
        arc1=turn+tangent*1.31
        pts=[start]+[arc0.lerp(turn,t).lerp(turn.lerp(arc1,t),t) for t in np.linspace(0,1,8)]
        pts+=[end-tangent*.6,end-tangent*.216,end-up*.296,end-up*1.32]
        ob=k.tube('south bank pipe',pts,d*.5,mat,k.p,res=2)
        if j:continue
        for t in (.158,.331,.458,.731,.782,.949):
            pt=turn.lerp(end,t)
            k.pipe(pt,pt+tangent*.15,.407,k.dark if t<.75 else k.tin,8)
    for p,q,n in ((a,b,3),(b,c,9)):
        for j in range(n):
            pt=p.lerp(q,(j+.5)/n)
            k.boxm(pt+up*.091,(.684,.55,.476),k.grey)
            k.boxm(pt+up*.491,(.233,.278,.436),k.dark)
            k.boxm(pt+up*.648,(1.14,.326,.218),k.tin)
    k.boxm(c+up*.054,(1.752,1.386,1.16),k.grey)
    k.boxm(c+up*.663,(1.792,1.426,.106),k.dark)
    k.boxm(c+up*.691,(1.644,1.391,.097),k.warm)
    k.flush('south bank supports')



def mineral_wash(k):
    slab_uvs(k)
    pour_marks(k)
    for i in range(3):
        a=Finish(bpy.data.materials['APRON_Beton'+str(i)])
        col=a.p.inputs['Base Color'].links[0].from_socket
        field=a.node('Attribute',-2230,1470,'across • down • sloped')
        field.attribute_name='APRON_downhill'
        xyz=field.outputs['Vector']
        split=a.node('SeparateXYZ',-1755,1927);a.set(split,0,xyz)
        down=split.outputs[1]
        # Warm sediment in the joints, darker at the foot where wash collects.
        v=a.scale(xyz,(1.9,1.56,1.),-1931,1503)
        f=a.noise(v,1.6,4.,-1714,1501)
        stain=a.ramp(f,[(.25,.05),(.51,.121),(.617,.245),(.736,.59)],-1441,1435)
        v=a.scale(xyz,(.53,3.9,1.),-1948,1013)
        q=a.noise(v,1.0,5.,-1691,1027)
        toe=a.math('SUBTRACT',q,.5,-1467,931)
        toe=a.math('MULTIPLY',toe,.32,-1235,939)
        toe=a.math('ADD',toe,down,-992,985)
        wash=a.ramp(toe,[(0,.695),(.078,.233),(.36,.102),(.76,.171),(.93,.43),(.992,.87)],-737,1205)
        mask=a.math('ADD',wash,stain,-441,1254)
        mask=a.math('MULTIPLY',mask,split.outputs[2],-226,1121)
        m=a.mix(col,'A89484',mask,-22,1042,'MULTIPLY')
        m=old_seams(a,m,down,split.outputs[2],q)
        # Scattered exposed aggregate, rough matte surfaces.
        speck=a.noise(a.obj,5.4,4,-1525,-540)
        pore=a.ramp(speck,[(.24,.57),(.49,.904),(.71,1.)],-1129,-518)
        a.set(a.p,'Base Color',a.mix(m,pore,.61,203,661,'MULTIPLY'))
        a.bump(speck,.009,.53)
    # Small damp line at the crest, on the apron only, where spray strikes it.
    a=Finish(bpy.data.materials['APRON_Apron'])
    c=a.p.inputs['Base Color'].links[0].from_socket
    world=a.node('NewGeometry',-1725,1106)
    loc=a.node('SeparateXYZ',-1457,1131);a.set(loc,0,world.outputs['Position'])
    x=a.math('ABSOLUTE',loc.outputs[0],0,-1244,901)
    x=a.math('SUBTRACT',x,WALL,-1034,927)
    y=a.math('ABSOLUTE',loc.outputs[1],0,-1248,1230)
    y=a.math('MULTIPLY',y,1./17,-1020,1253)
    f=a.noise(world.outputs['Position'],1.6,3,-983,689)
    width=a.math('ADD',x,f,-710,832)
    wet=a.ramp(width,[(.45,.78),(.805,.613),(.99,0.)],-435,815)
    run=a.ramp(y,[(.66,1.),(.916,.013)],-438,1290)
    limit=a.math('MULTIPLY',wet,run,-176,1124)
    a.set(a.p,'Base Color',a.mix(c,'4D4943',limit,144,707))
    a.set(a.p,'Roughness',a.math('SUBTRACT',.82,limit,110,398))


def arcade(k):
    skin=s._ground_finish(k,'canopy lintel','B6AD9A','746E63',.34,7,.003)
    for side in (-1.,1.):
        x=side*62.35
        end=side*63.0
        k.boxm((end,26.,Z-3.31),(.207,34.06,1.054),skin)
        k.boxm((end+.102*side,26.,Z-2.88),(.167,34.21,.134),k.grey)
        k.boxm((end+.023*side,26.,Z-3.81),(.254,34.13,.11),k.dark)
        for i in range(RECESS_BAYS+1):
            y=9.+i*34./RECESS_BAYS
            k.boxm((x,y,G+.23),(.873,.871,.461),k.grey)
            k.boxm((x,y,G+1.11),(.672,.683,1.391),k.dark)
            k.boxm((x,y,Z-4.017),(.766,.857,.494),k.warm)
            k.m((side*50,y,Z-4.),(x,y,Z-4.),.46,k.dark,.554)
            k.m((x,y,Z-5.41),(x-side*1.76,y,Z-4.02),.292,k.grey)
            k.boxm((end+.107*side,y,Z-3.296),(.06,.058,.81),k.grey)
            if side<0 or i==RECESS_BAYS:continue
            if i in (1,2,4):
                k.pipe((x-.38,y-.352,G),(x-.38,y-.352,Z-3.76),.174,k.tin)
                k.pipe((x-.38,y-.352,G+.4),(x-.38,y-.352,G+1.54),.21,k.dark)
                for h in (1.8,4.32,7.31):
                    k.boxm((x-.25,y-.316,G+h),(.58,.31,.093),k.warm)
            if i in (2,5):
                k.boxm((x+.282,y,G+3.39),(.194,.439,.647),k.tin)
            # Roller door housings and inset access leaves.
            k.boxm((51.04,y+2.87,G+6.24),(.594,5.39,.472),k.iron)
            for d in (.331,5.23):
                k.boxm((51.,y+d,G+3.13),(.268,.146,6.25),k.warm)
            if i in (1,4):
                k.boxm((51.11,y+.99,G+1.19),(.16,1.12,2.38),k.dark)
                k.boxm((51.22,y+.99,G+1.18),(.098,.966,2.255),k.warm)
        if side>0:
            for h,d,ma in [(6.64,.254,k.warm),(7.02,.326,k.tin),(7.53,.168,k.dark)]:
                k.pipe((60.81,9.,G+h),(60.81,43.,G+h),d,ma)
            for y in (10.1,22.37,24.82,39.88):
                k.pipe((63.82,y,G+.108),(63.82,y,G+1.26),.168,k.warm)
                k.pipe((63.82,y,G+.95),(63.82,y,G+1.096),.179,k.ochre)
    k.flush('deep service recess')


def drainage(k):
    """Downpipes and weep stains on the upper bank with a shallow catch at grade."""
    rng=random.Random(SEEDS['slope'])
    for y in SLOPE_DRAINS:
        x=EDGE-.36
        k.boxm((x,y,Z+.075),(.82,.54,.157),k.grey)
        k.boxm((x+.071,y,Z+.116),(.776,.455,.125),k.dark)
        k.boxm((x+.107,y,Z+.18),(.84,.53,.066),k.warm)
        # Wrap a short concrete transition over the edge and down the wall.
        def P(t,d,h):
            return EDGE+t*(79.-EDGE),y+d,Z+(G-Z)*t+h
        for d in (-.203,.203):
            k.m(P(0,d,.05),P(.22,d,.05),.087,k.grey,.076)
        k.m(P(0,0,.016),P(.19,0,.016),.386,k.felt,.02)
        for i in range(7):
            t=rng.uniform(.001,.085)
            w=rng.uniform(.016,.067)
            y1=rng.uniform(-.21,.21)
            r=rng.uniform(.204,.29)
            k.f(rng.choice([k.warm,k.grey,k.buff]),P(t,y1,.026),P(r,y1+.014,.026),P(t,y1+w,.026))
        k.boxm((79.5,y,G+.16),(.88,1.48,.213),k.grey)
        k.boxm((79.56,y,G+.261),(.611,1.262,.068),k.dark)
    k.flush('storm channels')


def ramp_header(k):
    """Pick up the three free ends beside the west observation pier.
    The staggered shoes carry the steam, return and jacketed feed. The drop
    into the apron is a protected bulkhead with dismantling unions."""
    r=random.Random(445)
    x0=-30.71
    k.box('bulkhead',(x0,-22.74,Z+.422),(2.12,.596,.86),k.dark,k.p,bevel=.032)
    k.box('cap flashing',(x0,-22.748,Z+.861),(2.216,.662,.089),k.warm,k.p,bevel=.014)
    for i in range(3):
        x=-30.-i*.71
        h=Z+.34+.12*i
        k.pipe((x,-23.17,h),(x,-23.021,h),.374,k.dark,10)
        k.pipe((x,-23.24,h),(x,-23.16,h),.312,k.warm,10)
        k.pipe((x,-23.316,h),(x,-23.23,h),.234,k.iron)
        for n,y in enumerate((-24.01,-28.69,-32.66,-37.21,-43.31,-49.21,-54.41)):
            yt=y+r.uniform(.45,.96)
            if n in (0,3,5):
                k.pipe((x,yt-.036,h),(x,yt+.038,h),.265,k.dark if i!=1 else k.warm)
            if i==1 and n in (1,4):
                k.pipe((x,yt,h),(x,yt+r.uniform(.69,1.32),h),.223,k.tin)
            # Bearing surface and a strap tied into the trunk.
            k.boxm((x,y,Z+.214+i*.06),(.275,.196,.071+.12*i),k.warm if i==0 else k.dark)
            if i==2 or n<3:
                k.pipe((x,y-.045,h),(x,y+.045,h),.238,k.warm if n!=1 else k.iron)
            if not i:
                k.boxm((x0,y,Z+.083),(1.975,.281,.182),k.grey)
                k.boxm((x0,y,Z+.171),(1.97,.273,.049),k.iron)
    # Thin conduit returns to the switch box on a separate set of clips.
    for i,(x,y,d) in enumerate(OBSERVER[1:]):
        k.boxm((x+2.29,y-.913,Z+.231),(.318,.353,.486),k.dark)
        k.boxm((x+2.453,y-.913,Z+.247),(.045,.317,.379),k.warm)
    k.flush('west service header')


def platforms(k):
    """Dress the west platform pair seen against the sky from S2. The steps
    have the same pitch and width as the shared 11-tread stair."""
    for x,y,d in OBSERVER:
        if d>0:continue
        # The return at the bottom clears adjacent lines. Include intermediate
        # posts, an edge strip on the stringer and the mounting flanges.
        for side in (-1,1):
            sx=x+side*.385
            def tread(t,h):
                return (sx,y-3.+2.1*t,Z+4.18*t+h)
            k.m(tread(.014,.92),tread(1.,1.068),.052,k.tin)
            k.m(tread(.014,.055),tread(1.,.055),.05,k.warm,.11)
            for t in (.014,.396,.721,1.):
                k.m(tread(t,0),tread(t,.92+.148*t),.052,k.tin)
            k.m(tread(1,1.068),(x+1.2*side,y-.9,Z+5.25),.047,k.dark)
            k.boxm((x+side*1.298,y,Z+4.318),(.042,2.12,.172),k.warm)
            k.boxm((x,y+.993*side,Z+4.01),(2.605,.09,.089),k.iron)
            k.boxm((x,y+.993*side,Z+4.301),(2.63,.043,.136),k.tin)
            for y1 in (y-.899,y+.899):
                k.boxm((x+side*1.211,y1,Z+4.084),(.281,.233,.36),k.warm)
                k.boxm((x+side*1.213,y1,Z+4.445),(.134,.149,.157),k.iron)
            # Upper rail couplers and the two instrument bearing knobs.
            k.pipe((x,y+.899*side,Z+5.25),(x+.164,y+.899*side,Z+5.25),.084,k.dark,6)
        # Power runs down the inclined beam, with a shallow turn into the box.
        yp=y-.899
        route=[(x+2.314,yp,Z+.3),(x+2.114,yp,Z+1.021),
               (x+1.881,yp,Z+1.965),(x+1.573,yp,Z+3.198),
               (x+1.461,yp,Z+3.75),(x+1.412,yp+.087,Z+3.874),
               (x+1.399,y-.51,Z+3.944),(x+1.385,y-.137,Z+4.066)]
        for a,b in zip(route,route[1:]):k.m(a,b,.056,k.iron)
        k.boxm((x+1.421,y-.035,Z+4.13),(.142,.372,.304),k.tin)
        k.boxm((x+1.502,y-.035,Z+4.13),(.045,.331,.273),k.warm)
    k.flush('stair landings')


def pipe_turns(k):
    """Relieve the flat blind ends seen at the left of S3. Shorten the original
    solids up to their tangent points and join them with smooth quarter circles."""
    pipes={name:shared_item(k,'Services.'+name).data for name in
           ('Oxidized','Lagging','Galvanized')}
    cap_index={}
    for name,me in pipes.items():
        for f in me.polygons:
            if len(f.vertices)!=10:continue
            v=me.vertices[f.vertices[0]].co
            key=tuple(round(t,3) for t in (*f.center,(v-f.center).length*2))
            cap_index.setdefault((name,key),[]).append(f)
    def cap(name,q,w):
        return cap_index.get((name,tuple(round(t,3) for t in (*q,w))),[])
    up=Vector((0,0,1))
    for offset,w,name in APRON_TUBES:
        # Move both annular end plates of the old flange behind the elbow.
        pt=Vector((RACK_X+offset,-44.,Z+1.48))
        dat=pipes['Oxidized']
        for dy in (0,.147):
            for f in cap('Oxidized',pt+Vector((0,dy,0)),w+.13):
                move_end(dat,f,(0,.514,0))
    work=[(name,(RACK_X+dx,-44.,Z+1.48),(0,1,0),w,.44)
          for dx,w,name in APRON_TUBES]
    for y,dz in CROSS_LINES:
        for x,d in ((44.8,-1),(35.,1)):
            work.append(('Galvanized',(x,y,Z+dz),(d,0,0),.29,.387))
    for name,q,d,w,rad in work:
        dat=pipes[name]
        ends=cap(name,q,w)
        if len(ends)!=2:continue
        q=Vector(q);d=Vector(d)
        for f in ends:
            move_end(dat,f,-up*rad if abs(f.normal.z)>.9 else d*rad)
        verts=[];faces=[]
        u=d.cross(up)
        for i in range(BEND_STEPS+1):
            t=.5*pi*i/BEND_STEPS
            centre=q+d*rad*(1.-cos(t))-up*rad*(1.-sin(t))
            v=d*cos(t)-up*sin(t)
            j=len(verts)
            for b in range(10):
                a=tau*b/10
                verts.append(centre+.5*w*(u*cos(a)+v*sin(a)))
                if i:faces.append((j-10+b,j-10+(b+1)%10,j+(b+1)%10,j+b))
        k.mesh('Lateral elbow',verts,faces,dat.materials[0],k.p,smooth=True)
        k.pipe(q-up*rad,q-up*(rad+.076),w+.042,k.warm,10)
        k.pipe(q+d*(rad-.01),q+d*(rad+.04),w+.017,k.warm,10)
        if w==.29:
            k.pipe(q+d*(rad+1.28),q+d*(rad+1.358),.334,k.dark,10)
            k.pipe(q+d*(rad+1.32),q+d*(rad+1.36),.357,k.tin,10)
    for me in pipes.values():me.update()
    k.flush('lateral flanges')


def valve_rims(k):
    """Open up the 12 painted cast wheels, retaining their safety-yellow rim.
    Vary the position of the cross spokes and let the valve stem show through."""
    import bmesh
    rng=random.Random(SEEDS['valve'])
    ob=shared_item(k,'Services.Safety')
    me=ob.data
    bm=bmesh.new()
    bm.from_mesh(me)
    caps={}
    for f in bm.faces:
        if len(f.verts)!=8:continue
        key=tuple(round(n,3) for n in f.calc_center_median())
        caps[key]=f
    for x,y in RETURNS:
        for i in range(3):
            u,v,h=x-.78*i,y-1.,Z+3.28-.46*i+.43
            a=caps.get((round(u,3),v,round(h-.05,3)))
            b=caps.get((round(u,3),v,round(h+.05,3)))
            if not a or not b:continue
            # Keep the outside of the shared shell, with an open throat.
            bot=list(reversed(a.verts[:]))
            top=list(b.verts[:])
            bm.faces.remove(a);bm.faces.remove(b)
            src=[]
            for side,ring in ((-1,bot),(1,top)):
                band=[]
                for pt in ring:
                    pt.co.z=h+side*.022
                    p=pt.co
                    band.append(bm.verts.new((u+(p.x-u)*.782,v+(p.y-v)*.782,p.z)))
                for j in range(8):
                    q=(ring[j-1],ring[j],band[j],band[j-1])
                    bm.faces.new(q if side>0 else q[::-1])
                src.append(band)
            low,high=src
            for j in range(8):
                bm.faces.new((low[j-1],high[j-1],high[j],low[j]))
            k.pipe((u,v,h-.092),(u,v,h+.086),.088,k.warm,8)
            rot=rng.uniform(0,pi/2.)
            for t in (rot,rot+pi/2):
                dx=.137*cos(t);dy=.137*sin(t)
                k.m((u-dx,v-dy,h),(u+dx,v+dy,h),.027,me.materials[0],.025)
    bm.to_mesh(me);bm.free();me.update()
    k.flush('handwheel centres')


def crown_edges(k):
    """Break up straight edges along the scrub line beyond the north perimeter.
    The shared sea oats, lagoon and their motion are deliberately untouched."""
    rng=random.Random(SEEDS['scrub'])
    pos=[]
    x0,x1,y0,y1=CROWN_REGION
    for ob in k.collection.objects:
        if not ob.name.startswith('APRON_C.Hammocks'): continue
        me=ob.data
        if not me.materials[0].name.startswith('APRON_C.Coastal'): continue
        coords=np.empty(len(me.vertices)*3,np.float32)
        me.vertices.foreach_get('co',coords)
        # Each bush has a crown point and two seven-point skirts.
        arr=coords.reshape(-1,15,3)
        x,y,z=arr[:,0,:].T
        for pts in arr[(x>x0)&(x<x1)&(y>y0)&(y<y1)]:
            top=pts[0]
            pos.append((top-[0.,0.,.06]).tolist())
            for q in pts[1:8]:
                pos.append((q-[0.,0.,.07]).tolist())
                if rng.random()<.52:
                    pos.append((q+(top-q)*rng.uniform(.26,.71)).tolist())
    if len(pos)<CROWN_FORMS:return
    forms=bpy.data.collections.new('APRON_Palmetto forms')
    leaves=[k.mat('saw palmetto '+str(i),v,0,.97) for i,v in enumerate(CROWN_PALETTE)]
    for m in leaves:
        shader=m.node_tree.nodes['Principled BSDF']
        shader.inputs['Specular IOR Level'].default_value=.087
        # Thin leaves transmit a little sky and sunlight onto their underside.
        tr=m.node_tree.nodes.new('ShaderNodeBsdfTranslucent')
        tr.inputs[0].default_value=m.diffuse_color
        blend=m.node_tree.nodes.new('ShaderNodeMixShader')
        tr.location=(130,-170);blend.location=(425,240)
        shader.location=(32,450)
        out=m.node_tree.nodes['Material Output'];out.location=(690,265)
        blend.inputs[0].default_value=.203
        m.node_tree.links.new(shader.outputs[0],blend.inputs[1])
        m.node_tree.links.new(tr.outputs[0],blend.inputs[2])
        m.node_tree.links.new(blend.outputs[0],out.inputs[0])
    for i in range(CROWN_FORMS):
        verts=[];faces=[];colour=[]
        r=rng.uniform(.41,1.09)
        tone=rng.randrange(3)
        for j in range(CROWN_SPRAYS):
            a=tau*j/CROWN_SPRAYS
            u,v=r*.56*cos(a),r*.56*sin(a)
            h=rng.uniform(.12,.54)*r
            p=len(verts)
            verts.append((u,v,h))
            for n in range(6):
                t=tau*n/6
                w=r*rng.uniform(.42,.81)
                verts.append((u+w*cos(t),v+w*sin(t),h-w*rng.uniform(.05,.7)))
            for n in range(6):
                m=(n+1)%6
                faces.append((p,p+1+n,p+1+m))
                colour.append(rng.randrange(tone,3+tone))
                x,y,z=verts[p+1+n]
                blade=len(verts)
                w=rng.uniform(.06,.15)
                verts.extend([(u,v,h-r*.87),(x+w,y+w*.37,z),
                              (x+(x-u)*.38,y+(y-v)*.38,z+r*rng.uniform(-.1,.39)),
                              (x-w,y-w*.37,z)])
                faces.append((blade,blade+1,blade+2,blade+3))
                colour.append(rng.randrange(1,6))
        ob=k.mesh('palmetto',verts,faces,leaves[0],base.CAPE,smooth=True)
        for m in leaves[1:]:ob.data.materials.append(m)
        ob.data.polygons.foreach_set('material_index',colour)
        ob.location=pos.pop()
        forms.objects.link(ob)
    instantiate(k,pos,forms,'Crown leaves',SEEDS['scrub_scale'])


def pipe_receiver(k):
    """Valved change from mound pipes to the pair of insulated grade lines."""
    x,y=80.,50.8
    run=Vector((226.,254.2,0.))
    along=run.normalized()
    # Jacketed box with bolted lid, bolted panel and two bonnet necks.
    k.boxm((x,y,G+.131),(2.31,3.64,.243),k.grey)
    k.boxm((x,y,G+.894),(1.931,2.672,1.338),k.warm)
    k.boxm((x,y,G+1.53),(2.08,2.774,.172),k.iron)
    k.boxm((x,y,G+1.621),(2.12,2.819,.093),k.tin)
    for dy in (-.961,0,.961):
        k.boxm((x+.977,y+dy,G+.881),(.088,.068,1.17),k.iron)
        k.boxm((x+.98,y+dy-.044,G+.414),(.091,.091,.125),k.tin)
    k.boxm((x+.979,y-.55,G+1.13),(.082,.42,.271),k.white)
    for j in (-1,1):
        dx=j*.61
        k.pipe((x+dx,y,G+1.66),(x+dx,y,G+1.973),.16,k.dark)
        k.pipe((x+dx,y,G+1.712),(x+dx,y,G+1.8),.249,k.blue)
        k.pipe((x+dx,y,G+1.94),(x+dx,y,G+1.977),.403,k.rust,10)
    for i in range(1,CRYO_STANDS+1):
        cen=Vector((x,y,G+1.1))+run*(i/45)
        k.boxm(cen-Vector((0,0,1.02)),(.832,.57,.21),k.grey)
        for j in (-1,1):
            pt=cen+Vector((j*.61,0,0))
            d=.62 if j<0 else .32
            k.boxm(pt-Vector((0,0,.312)),(.42,.28,.327 if j>0 else .18),k.warm)
            if i%3!=1 and j>0:continue
            p=pt-along*(.36 if j>0 else .77)
            k.pipe(p,p+along*.116,d+.071,k.warm if i%3 else k.dark,10)
        if i in (2,6,7,10):
            k.m(cen-Vector((0,0,.831)),cen+Vector((.918,0,-.5)),.082,k.tin)
    k.flush('cryogenic receiver')


def roof_edge(k):
    """Sealed weather curb where terminal roof joins the steeper return wall."""
    for y,d in ((9.,-1),(43.,1)):
        a=Vector((EDGE,y+.017*d,Z))
        b=Vector((63.,y+.017*d,Z-3.))
        k.m(a,b,.17,k.grey,.116)
        k.m(a-Vector((0,0,.33)),b-Vector((0,0,.33)),.13,k.warm,.077)
        k.m((63.,y,G),(63.,y,Z-3.),.172,k.grey)
        for i in range(1,7):
            pt=a.lerp(b,i/7)
            k.m(pt,pt-Vector((0,0,.41)),.162,k.grey,.091)
    k.flush('terminal returns')


def join_runs(k):
    """Weld only the touching faces inside two pad cables and the thinner
    service line. Put a small set between supports and keep the clamps fixed."""
    import bmesh
    import json
    from pathlib import Path
    # Set iteration during welding originally changed which span drew
    # each random deflection. Restore the observed draw order per shot.
    folder = Path(__file__).resolve().parent
    spans = json.loads((folder / 'cable-order.json').read_text())[base.SID]
    with np.load(folder / 'cable-indices.npz', allow_pickle=False) as archive:
        ordering = [archive[f'{base.SID}_{j}'] for j in range(len(WELD_SPANS))]
    r=random.Random(SEEDS['cable'])
    for j, (name,length,drop) in enumerate(WELD_SPANS):
        me=k.collection.objects[name].data
        bm=bmesh.new();bm.from_mesh(me)
        ends={}
        remove=[]
        joints=set()
        for f in bm.faces:
            if len(f.verts)!=4 or abs(f.normal.y)<.98:continue
            point=f.calc_center_median()
            if length==7.:
                if abs(abs(point.x)-28.96)>.04 or point.y>SOUTH+.02:continue
            elif abs(point.x-RACK_X-1.037)>.04:continue
            key=frozenset(tuple(round(c,5) for c in v.co) for v in f.verts)
            if key in ends:
                remove.extend([f,ends[key]])
                joints.update(f.verts);joints.update(ends[key].verts)
            ends[key]=f
        if remove:
            bmesh.ops.delete(bm,geom=remove,context='FACES_ONLY')
            bmesh.ops.remove_doubles(bm,verts=list(joints),dist=.00004)
            edges=[]
            for e in bm.edges:
                a,b=e.verts
                if abs(abs(a.co.y-b.co.y)-length)>.001:continue
                if length==7.:
                    if abs(abs(a.co.x)-28.96)>.05 or a.co.y>SOUTH+.061:continue
                elif abs(a.co.x-RACK_X-1.037)>.024:continue
                edges.append(e)
            if edges:
                new=bmesh.ops.subdivide_edges(bm,edges=edges,cuts=1,use_grid_fill=True)
                offsets = {y: r.uniform(.68, 1.21) * drop for y in spans[j]}
                for v in new['geom_inner']:
                    if isinstance(v,bmesh.types.BMVert):
                        pos=round(v.co.y)
                        if pos not in offsets:offsets[pos]=r.uniform(.68,1.21)*drop
                        v.co.z-=offsets[pos]
                # Relabel generated vertices in the production order. The
                # permutation contains no geometry. BMesh keeps face winding,
                # edges and material assignments attached to the vertices.
                ids = ordering[j].tolist()
                bm.verts.index_update()
                bm.verts.ensure_lookup_table()
                current = sorted(ids, key=lambda i: tuple(bm.verts[i].co))
                remap = dict(zip(current, ids))
                bm.verts.sort(key=lambda v: remap.get(v.index, v.index))
                bm.verts.index_update()
            bm.normal_update()
            bm.to_mesh(me);me.update()
        bm.free()


def west_riser(k):
    """Connection plates against the sky and restrained conduit on the near leg."""
    x,y,dx,dy=WEST_FRAME
    for j in range(FRAME_RISES):
        z=Z+2.5*j+1.25
        for d in (-1,1):
            k.boxm((x+d*(dx+.073),y,z),(.028,.409,.304),k.warm)
            k.boxm((x,y+d*(dy+.073),z),(.391,.028,.311),k.tin)
            for a in (-1,1):
                k.boxm((x+d*dx,y+a*dy,z+1.244),(.418,.412,.284),k.dark)
                k.boxm((x+d*dx,y+a*dy,z+1.389),(.427,.428,.047),k.warm)
        for a in (-1,1):
            for b in (-1,1):
                k.boxm((x+dx+.091,y+a*.129,z+b*.086),(.031,.048,.05),k.iron)
                k.boxm((x+a*.132,y-dy-.087,z+b*.08),(.049,.043,.051),k.dark)
    u=x+dx+.219
    v=y-dy+.049
    for i in range(2):
        k.pipe((u,v+i*.123,Z+.235),(u,v+i*.123,Z+7.942),.084,k.tin if i else k.warm)
        for j in range(5):
            k.boxm((u-.072,v+i*.123,Z+.527+j*1.76),(.282,.109,.067),k.iron)
    for z in (.33,3.31,8.06):
        k.boxm((u,v+.061,Z+z),(.249,.409,.527),k.tin)
        k.boxm((u+.126,v+.061,Z+z),(.069,.367,.491),k.warm)
    k.flush('north connections')


def header(k):
    """Fine pitting raised under the coating, water caught at its rough edges."""
    ob=shared_item(k,'Earthworks.Oxidized')
    me=ob.data
    steel=k.mat('scaled header','373635',.57,.386)
    a=Finish(steel)
    grains=a.noise(a.obj,21.,4,-1059,-372)
    scales=a.noise(a.obj,8.6,3,-1354,462)
    run=a.scale(a.obj,(1.6,1.,.25),-1586,822)
    patches=a.noise(run,2.3,4,-1218,815)
    weather=a.mix(scales,patches,.536,-770,708)
    tint=a.ramp(weather,[(.19,'212328'),(.429,'34383B'),(.561,'363639'),
                         (.622,'44342D'),(.692,'704432'),(.855,'2A221E')],-542,645)
    a.set(a.p,'Base Color',tint)
    pool=a.ramp(weather,[(.34,.032),(.502,.24),(.57,.359),(.714,.03)],-443,238)
    a.set(a.p,'Coat Weight',pool)
    a.set(a.p,'Coat Roughness',.173);a.set(a.p,'Coat IOR',1.333)
    a.bump(a.mix(grains,scales,.261,-540,-364),.0036,.514)
    me.materials.append(steel)
    for face in me.polygons:
        v=me.vertices[face.vertices[0]].co
        if abs(abs(v.x)-8.71)>.142 or abs(abs(v.y)-15.8)>.002:continue
        if abs(v.z-Z+.38)<.14:face.material_index=len(me.materials)-1
    for i,y in enumerate(HEADER_BANDS):
        x=-8.71
        z=Z-.38
        k.pipe((x,y-.071,z),(x,y+.071,z),.336,k.dark if i!=2 else k.warm,16)
        for offset in (-.063,.056):
            k.pipe((x,y+offset,z),(x,y+offset+.016,z),.349,k.iron,16)
        k.boxm((x+.06,y,z+.149),(.125,.143,.098),k.warm)
        k.pipe((x+.116,y,z+.148),(x+.157,y,z+.148),.064,k.iron,6)
    k.flush('spray header bands')


def flood_response(k):
    """The three banks in the metric lenses move very little. Drive one
    lateral bending mode per pole by an irregular load, with a sound travel
    delay. The load curve is a reconstruction, separate from camera shiver."""
    import bmesh
    banks=(0,SE_MET,3)
    objects=[o for o in k.collection.objects if o.type=='MESH' and
             o.name.startswith(('APRON_Services.','APRON_local.extinguished floodlights.'))]
    # Add intermediate stations to the long tubular shafts and conduits so
    # the small change in slope does not slip out from under the clips.
    for o in objects:
        if o.name not in ('APRON_Services.Galvanized','APRON_local.extinguished floodlights.iron'):continue
        me=o.data
        bm=bmesh.new()
        bm.from_mesh(me)
        edges=[]
        for e in bm.edges:
            v,w=e.verts
            if abs(v.co.z-w.co.z)<15.:continue
            if any(math.hypot(v.co.x-s.PAD_POLES[j][0],v.co.y-s.PAD_POLES[j][1])<.264 for j in banks):
                edges.append(e)
        if edges:
            bmesh.ops.subdivide_edges(bm,edges=edges,cuts=4,use_grid_fill=True)
            bm.normal_update()
            bm.to_mesh(me)
            me.update()
        bm.free()
    times=np.arange(-12.,3.,.005)
    for i in banks:
        x,y=s.PAD_POLES[i]
        axis=Vector((x,y,0)).normalized()
        load_time=times-math.hypot(x,y)/343.
        rng=np.random.default_rng(3904+i)
        def field(n):
            keys=np.arange(-13.,4.,n)
            return np.interp(load_time,keys,rng.uniform(-1.,1.,len(keys)))
        # Solve with the same pre-roll for all shot rates.
        thrust=np.interp(load_time,[-5.,-4.88,-4.,-3.49,-2.72,-1.6],[0.,0.,.04,.138,.766,1.])
        forcing=.051*field(.352)+thrust*(.302+.511*field(.158)+.31*field(.038))
        omega=tau*(1.52+.087*i)
        deflection=[]
        p=v=0.
        for q in forcing:
            v+=((q-p)*omega**2-.29*omega*v)*.005
            p+=v*.005
            deflection.append(p)
        samples=[(f,float(np.interp(t,times,deflection))) for f,t in base.samples(0,base.N+2)]
        print('APRON flood',i,'peak mm',round(max(abs(a) for _,a in samples)*67.,1))
        # d(z) is cantilever deflection normalised at the end load.
        def shape(z):
            u=min(1.,max((z-Z)/BANK_HEIGHT,0.))
            return u*u*(1.5-.5*u)
        for ob in objects:
            pts=[]
            for vertex in ob.data.vertices:
                u,w,z=vertex.co
                if z<Z+.15:continue
                rad2=(u-x)**2+(w-y)**2
                if rad2>(2.04**2 if z>Z+16.49 else .27**2):continue
                pts.append((vertex.index,vertex.co.copy(),shape(z)))
            if not pts:continue
            if ob.data.shape_keys is None:
                ob.shape_key_add(name='APRON_rest',from_mix=False)
                ob.data.shape_keys.name=ob.name+' load'
            sk=ob.shape_key_add(name='APRON_bank '+str(i),from_mix=False)
            sk.slider_min=-3.
            sk.slider_max=3.
            for n,co,weight in pts:sk.data[n].co=co+axis*(.067*weight)
            for f,p in samples:
                sk.value=p
                sk.keyframe_insert('value',frame=f)
            ob.data.shape_keys.animation_data.action.name=ob.name+' flex'
        if i==SE_MET and getattr(k,'wind_rotor',None) is not None:
            hub=k.wind_rotor
            rest=hub.location.copy()
            for f,p in samples:
                hub.location=rest+axis*(.067*p)
                hub.keyframe_insert('location',frame=f)



def plinth_seals(k):
    """Put the grout back around the feet on the west apron. There are no
    extra parts on the launcher or on its bearings. The mortar root extends
    under the seat and the discoloured edge feathers into the apron."""
    rng=random.Random(19261)
    old=s._ground_finish(k,'bedding','7A6B5A','3D3832',3.4,21,.006,.729)
    slurry=s._ground_finish(k,'wash out','938677','54473A',1.45,12,.005,.486)
    for x,y in [p for p in base.FEET+base.STAYS if p[0]<0]:
        ring=abs(x)<14.
        r=1.18 if ring else 2.275
        N=32 if ring else 20
        rows=[]
        for i in range(N):
            t=i*tau/N
            a,b=cos(t),sin(t)
            d=1. if ring else max(abs(a),abs(b))
            def point(ext,h):
                return (x+a*(r+ext)/d,y+b*(r+ext)/d,Z+h)
            # Larger pooled repairs beside the bolt positions.
            width=rng.uniform(.062,.138) if i%6 else rng.uniform(.13,.197)
            rows.append((point(-.058,.041),point(.045,rng.uniform(.024,.049)),
                         point(width,.017),point(width+rng.uniform(.016,.236),.008)))
        for i in range(N):
            for j,ma in enumerate((k.felt,old,slurry)):
                if j==2 and i%9 in (0,1):continue
                p=rows[i-1];q=rows[i]
                k.f(ma,p[j],p[j+1],q[j+1],q[j])
    k.flush('foundation grout')


def service_taps(k):
    """Valve taps, lagging repairs and protected conduit ends. Each run is
    tied down. Nothing loose can be carried into the opening."""
    for i,(side,x,y0,r) in enumerate(RECEIVERS):
        xf=-x if side<0 else x+5.
        if i in (1,3,5):
            for j in ((0,2) if i==1 else (1,)):
                y=y0+j*1.05
                z=Z+r+.6
                k.pipe((xf+.152,y,z),(xf+.293,y,z),.094,k.iron,6)
                k.pipe((xf+.219,y,z),(xf+.302,y,z),.131,k.warm,6)
                sign=(-1 if j<2 else 1)
                pts=[(xf+.292,y,z),(xf+.374,y,z),(xf+.435,y+sign*.052,z+.014),
                     (xf+.471,y+sign*.214,z+.016),(xf+.46,y+sign*.361,z-.019),
                     (xf+.382,y+sign*.456,z-.119),(xf+.372,y+sign*.466,Z+.212),
                     (xf+.324,y+sign*.465,Z+.137),(xf+.251,y+sign*.46,Z+.092)]
                # The near bank meets the horizontal feed above the ramp.
                if i==3:
                    pts=pts[:6]+[(xf+.291,y+sign*.471,Z+.46)]
                else:k.boxm((xf+.225,y+sign*.46,Z+.081),(.211,.186,.176),k.dark)
                k.tube('pickup',pts,.033 if i==1 else .041,k.iron if j<2 else k.warm,k.p)
        for j in ((0,2) if i==2 else (1,)):
            y=y0+j*1.05
            z=Z+r+.6
            if side<0:
                for u in (.664,2.114):
                    w=xf-u
                    k.pipe((w-.081,y,z),(w,y,z),2.*r+.051,k.warm if i%2 else k.iron,12)
    # Each duct ends in a protected pull box. The visible straps bridge the
    # three pipes, and follow their height over the existing concrete bed.
    for i,y in enumerate((-6.,27.)):
        edge=-20.91
        k.box('pit frame',(edge,y,Z+.265),(.462,1.088,.519),k.dark,k.p,bevel=.026)
        k.box('pull box lid',(edge,y,Z+.536),(.507,1.164,.066),k.warm,k.p,bevel=.011)
        k.boxm((edge+.229,y,Z+.272),(.048,.861,.292),k.warm)
        for dy in (-.379,.379):
            k.boxm((edge+.271,y+dy,Z+.272),(.061,.088,.346),k.iron)
        for j,t in enumerate((1.016,3.55,6.73,11.38,16.32,20.93)):
            x=edge-t
            if i==0 and t>11:continue
            k.boxm((x,y,Z+.483),(.103,1.112,.065),k.warm if j!=3 else k.tin)
            for sign in (-1.,1.):
                k.boxm((x,y+sign*.51,Z+.357),(.113,.063,.314),k.iron)
    k.flush('sample valves')


def north_apron(k):
    """The opposite face of the last electrical shed catches a narrow
    sliver of daylight between the return lines at the right of S2."""
    x,y=-43.,37.5
    me=shared_item(k,'Services.Oxidized').data
    # Follow the built cabinet, whose height is varied in the shared set.
    heights=[v.co.z for v in me.vertices if abs(v.co.x-x)<.004 and abs(v.co.y-y)<.004]
    if not heights:return
    h=max(heights)-Z
    k.boxm((x+.042,y+2.5,Z+.159),(.119,5.02,.318),k.dark)
    k.boxm((x+.033,y+2.5,Z+h-.143),(.123,5.,.08),k.warm)
    # Shallow double doors, with a repaired intake in the next bay.
    for i in range(2):
        u=y+2.06+i*.93
        k.boxm((x+.019,u,Z+h*.492),(.056,.9,h*.687),k.iron)
        k.boxm((x+.047,u,Z+h*.492),(.052,.868,h*.662),k.warm if i==1 else k.tin)
        k.boxm((x+.107,u+(.323 if i==0 else -.323),Z+.526*h),(.096,.097,.199),k.iron)
    k.boxm((x+.027,y+4.19,Z+.591*h),(.081,1.16,.476*h),k.black)
    for j in range(5):
        k.boxm((x+.079,y+4.19,Z+h*(.407+.088*j)),(.099,1.198,.076),k.warm)
    for u in (y+.51,y+1.322,y+3.524):
        k.boxm((x+.092,u,Z+h*.472),(.188,.078,h*.921),k.dark)
    k.boxm((x+.067,y+.781,Z+h*.665),(.327,.468,.519),k.warm)
    k.pipe((x+.145,y+.813,Z+.117),(x+.145,y+.813,Z+h*.622),.099,k.tin)
    k.flush('end intake')



def build():
    collection=base.package('APRON')
    k=Pad(collection)

    def count():
        return sum(len(o.data.polygons) for o in collection.objects if o.type=='MESH')

    start=count()
    # Valve wheels, the wind rotor and some elbow cuts work on the original
    # material batches. Finish those operations before smoothing the pipe walls.
    groups=(
        (ridge,nozzles,brickwork,paving,crawler,pipe_maintenance),
        (west_bays,east_bays,endcaps,pipe_supports,align_members),
        (loop_ends,sight_heads,east_riser,banks,target),
        (approach,grade_grass,mineral_wash,arcade,drainage,patched_slope,cross_feed,doorsill,metric_road),
        (ramp_header,platforms,pier_fittings,pipe_turns,valve_rims,crown_edges,pipe_receiver,roof_edge),
        (plinth_seals,service_taps,north_apron),
        (west_riser,header,salt_air,steel_finish,service_panels,round_pipes,join_runs,flood_response,mill_edges),
    )
    for group in groups:
        for fn in group:
            fn(k)
    print('APRON inherited',start,'mesh faces, net',count()-start)
