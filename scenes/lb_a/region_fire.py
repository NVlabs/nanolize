"""Still open • West hearth. Metres. Positive Y towards the back wall.
Use local coordinates for small moving assemblies. Shared survey pieces stay put.
"""
import bpy, random
from math import pi, tau, sin, cos, exp, sqrt
from mathutils import Vector
import base, shared as s, craft

# Each small stochastic pass uses a private offset from the master seed.
# The assembly tables give counts as well as placement. Preserve hook IDs
# when moving tools. Hook 3 carries the moving ladle, 8 and 12 the chains.
SEED = 19860918
GRATE_W = 1.95
TILES_ACROSS, TILE_ROWS = 6, 4
KINDLING_BUNDLES, KINDLING_STICKS = 2, 17
PIPE_BANDS = (.81,.94,1.25,1.48,1.57,1.85,2.19,2.46,2.74,3.012)
PIPE_JOINTS = 6
KETTLES = ((-1.464,1.283,'steel',-.963,1),(-1.036,2.207,'green',.84,.89))
JUGS = ((-1.655,1.537,.107,.263,'wine',-.38),(-1.453,1.75,.124,.324,'soy',1.19),
        (-1.013,3.034,.112,.224,'jade',-.7))
FLASKS = ((-1.281,1.614),(-1.182,1.691),(-1.425,1.519),(-1.056,1.745))
PLATE_PILES = ((-.963,1.908,5,.104),(-1.338,2.14,3,.127),(-1.565,2.33,5,.094))
SPOONS = ((-1.33,2.14,.042,-.87),(-.964,1.911,.068,1.88))
BASINS = ((-1.017,3.418,.194,'milk'),(-1.51,3.32,.238,'jade'))
BASKET_ROW = ((-1.49,2.25),(-1.087,2.43),(-1.34,2.873),(-1.182,3.365))
BASKET_TOP = ((-1.056,2.63,.193,.135),(-1.489,2.737,.211,.231))
FRONT_HOOKS = (-1.585,-1.405,-1.308,-1.055,-1.177,-.853,-.764)
SIDE_HOOKS = (1.238,1.573,1.926,2.203,2.503,2.803,3.095)
BACK_HOOKS = (-1.598,-1.402,-1.242,-1.066,-.899,-.727,-.504)
BROKEN_LOOPS = (0,17,15)
CLOTHS = ((2,.115,.476,('towel','red','paper'),81,.62),
          (19,.229,.729,('midnight','indigo','jade'),94,.83),
          (13,.172,.54,('indigo','towel','midnight'),107,.43))
# Stock and kitchen provisions.

GINGER = 7
WEEP = ((-2.338,.224,-21,.0045),(-.617,.182,17,.0042),(-1.249,.271,61,.0041),(-1.562,.253,6,.0043))
GARLIC, PEPPERS = 10, 13
CHIVES, SHALLOTS = 31, 24
# Azimuth, distance run, initial angular half-width.
TRAILS = (
    (-2.91, 0.098, 0.009), (-2.35, 0.149, 0.037), (-2.314, 0.218, 0.019),
    (-2.268, 0.037, 0.008), (-2.188, 0.046, 0.012), (-1.641, 0.057, 0.012),
    (-1.252, 0.111, 0.011), (-0.853, 0.131, 0.019), (-0.801, 0.053, 0.014),
    (-0.611, 0.184, 0.014), (-0.595, 0.16, 0.009),
)
RAIL = (.981,3.54,2.291)
# Hook, kind, length, yaw.
TOOL_LAYOUT = (
    (1, 'slice', 0.514, 0.7), (3, 'ladle', 0.558, -0.58),
    (5, 'scoop', 0.415, 0.92), (6, 'tongs', 0.389, 0.47),
    (9, 'paddle', 0.535, 0.66), (10, 'ladle', 0.67, 1.54),
    (16, 'tongs', 0.564, 0.3), (18, 'spider', 0.482, 0.71),
    (14, 'paddle', 0.653, -0.54),
)
# Hook if on a chain, center XYZ, radius, finish, pitch and yaw.
LID_LAYOUT = (
    (2, -1.217, 0.953, 1.323, 0.161, 'steel', 1.37, 0.22),
    (8, -0.935, 1.569, 1.837, 0.169, 'marine', 1.61, 1.109),
    (7, -1.171, 1.269, 1.844, 0.127, 'brass', 1.49, 1.04),
    (11, -1.225, 2.534, 1.342, 0.146, 'green', 1.49, 1.41),
    (12, -0.934, 2.835, 1.84, 0.212, 'iron', 1.6, 0.3),
    (17, -1.192, 3.348, 1.342, 0.141, 'steel', 1.473, 1.23),
)
BUBBLES, FOAM_GROUPS = 36, 17
COALS, CRUMBS, SPLATTERS = 19, 88, 22
HOB_PATCHES = 19
JAR_RADII=((.083,.092,.069,.11,.085,.074,.085,.101,.068,.081,.094,.074),(.105,.111,.072,.082,.093,.094,.082,.1,.096,.08,.068))
LEVELS = (1.515,1.977)
WEST, EAST, FRONT, BACK = base.FIRE_RECT
FLOOR, COUNTER = base.FLOOR_Z, base.RACK_Z
ZERO = (0.,0.,0.)
P = 'FIRE_'

def build():
    global col, root, rng
    global curves, M
    curves,M={},{}
    rng=random.Random(SEED)
    with base.package('FIRE') as col:
        root=s._obj(P+'west',None,ZERO,ZERO,None,col)
        finish_materials()
        hearth()
        shelves()
        simmer()
        simmer_ticks()
        chimney()
        tiling()
        fuel()
        dress_rack()
        hooks=overhead()
        rail_history()
        drying_peppers()
        steeping_bag()
        spoon_pair()
        steam_wear()
        linens(hooks)
        bamboo_whisk(hooks[4])
        dipper(hooks[7])
        pantry_braid(hooks[20])
        pantry_goods()
        broth_aromatics()
        tongs_detail()
        rack_straps()
        lower_shelf()
        stove_and_counter_marks()
        batch_fixed()

def hearth():
    stove=s.stove(base.RANGE_POS,prefix=P+'coal_',collection=col)
    pot=s.pot(base.POT_POS,prefix=P+'big_',collection=col)
    s.rack(base.RACK_POS,prefix=P+'rack_',collection=col)
    s.steamer(base.STEAMER_POS,prefix=P+'tiers_',collection=col)
    stock=s.stock(P+'gold_')
    soup=craft.liquid(P+'consomme',pot,base.STOCK_Z,stock,segments=100,rings=16,collection=col)
    swell(soup)
    coal=bpy.data.materials[P+'coal_ember']
    nt=coal.node_tree
    temp=nt.nodes.new('ShaderNodeBlackbody')
    temp.location=(-340,-540)
    temp.inputs[0].default_value=s.KELVIN['coal']
    bs=craft.principled(coal)
    nt.links.new(temp.outputs[0],bs.inputs['Emission Color'])
    ld=bpy.data.lights.new(P+'LAMP_grate','POINT')
    ld.energy=GRATE_W
    ld.shadow_soft_size=.026
    ld.color=(1,.148,.003)
    fire=s._obj(ld.name,ld,(.362,0,.31),ZERO,stove,col)
    for f in range(-6,132):
        ld.energy=GRATE_W*draught(f)
        ld.keyframe_insert('energy',frame=f)
        bs.inputs['Emission Strength'].default_value=1.15*draught(f)
        bs.inputs['Emission Strength'].keyframe_insert('default_value',frame=f)
    pot_surface(pot)
    reflected_coals(pot)
    loose_cinders(pot,coal)


# Views are predominantly along +Y. Fixed props can share curve data on the
# world root, articulated parts get their own local-space spline batches.
def group(name, pos, rot=ZERO, parent=None):
    return s._obj(P+name,None,pos,rot,parent or root,col)

def box(name,m,pos,size,b=.0015,rot=ZERO,parent=None):
    ob=s._box(P+name,parent or root,M[m],pos,size,b,rot)
    if b: ob.modifiers[-1].segments=2
    return ob

def line(name,m,pts,r,loop=False,parent=None,res=1):
    owner=parent or root
    if r<.0037 and res==1:res=0
    key=(name,m,round(r,6),owner,res)
    if key not in curves:
        data=bpy.data.curves.new(P+name,'CURVE')
        data.dimensions='3D'
        data.bevel_depth=r
        data.bevel_resolution=res
        data.use_fill_caps=True
        data.materials.append(M[m])
        curves[key]=s._obj(P+name,data,ZERO,ZERO,owner,col)
    data=curves[key].data
    spl=data.splines.new('POLY')
    spl.points.add(len(pts)-1)
    for a,b in zip(spl.points,pts): a.co=(*b,1)
    spl.use_cyclic_u=loop
    return curves[key]

def hoop(name,m,pos,r,w,parent=None,n=28,plane='xy',frac=1,start=0):
    x,y,z=pos
    pts=[]
    if r<.031:n=min(n,16)
    elif r<.065:n=min(n,22)
    if frac<1:n=max(8,int(n*frac))
    for i in range(n+int(frac<1)):
        a=start+frac*tau*i/n
        u,v=cos(a)*r,sin(a)*r
        pts.append((x+u,y+v,z) if plane=='xy' else (x+u,y,z+v) if plane=='xz' else (x,y+u,z+v))
    return line(name,m,pts,w,frac==1,parent)

def turn(name,mats,pos,profile,n=24,parent=None,rot=ZERO,dent=0):
    def warp(r,z,a,j):
        return r*(1+dent*(.58*sin(3*a+z*8)+.27*sin(5*a+2)+.15*cos(11*a+z*14))), z+dent*r*.32*cos(3*a+.3)
    return s._turn(P+name,profile,[M[k] for k in mats.split()],pos,rot,parent or root,col,n,warp if dent else None)

def disk(name,m,pos,r,h,parent=None,n=16,rot=ZERO):
    return s._disc(P+name,parent or root,M[m],pos,r,h,rot,n)

def finish_materials():
    def add(n,h,r,metal=0,g=21,d=.00026,stretch=(1,1,1),wear=None,coat=0,var=.47):
        M[n]=s._mat(P+n,h,r,metal,g,d,stretch,wear,coat,var)
    add('oak','#65402A',.49,0,12,.0007,(7,.27,6),'#302724')
    add('pear','#9D5D32',.39,0,13,.00029,(6,6,.47),'#47291C',.13)
    add('burn','#382E28',.62,.05,36,.00053,wear='#815235',var=.69)
    add('steel','#ABA69A',.31,.84,13,.0002,(1,1,7),'#584E42',var=.33)
    add('shine','#D4D3C8',.22,.94,45,.0001,(1,1,4))
    add('marine','#396564',.315,.25,22,.00036,wear='#473925',coat=.23,var=.53)
    add('iron','#484546',.5,.63,16,.00064,(1,1,2),'#8A5435',var=.81)
    add('oxide','#82492B',.69,.27,48,.0007,wear='#3C3431')
    add('brass','#AE804E',.34,.77,24,.00024,(1,1,4),'#504430')
    add('pitch','#332922',.66,.16,28,.00062,wear='#5D4636')
    add('carbon','#262425',.79,.15,52,.002,wear='#594939')
    add('ash','#968773',.76,.09,66,.0014,wear='#483D31')
    add('husk','#AE7039',.52,0,19,.00027,(1,1,11),'#64331C')
    add('reed','#D1A564',.53,0,24,.00019,(1,1,9),'#8A6436')
    add('twine','#C8AD86',.66,0,110,.00048)
    add('paper','#D2B783',.64,0,19,.00036,wear='#926A44')
    add('shallot','#9B5552',.4,0,38,.00028,(4,4,.45),'#D3986B')
    add('leafdark','#324B2E',.36,0,19,.00022,(5,5,.37),'#746524')
    add('leaf','#4E7037',.41,0,29,.00018,(4,4,.27),'#3C5938',.092)
    add('spring','#A9AA4D',.41,0,28,.00013,(5,5,.32),'#A98736')
    add('onion','#6D8938',.4,0,18,.00022,(5,5,.4),'#644F2C',.16)
    add('straw','#89723E',.64,0,26,.00026,(4,4,.62),'#5C4C2C')
    add('chilli','#AD3823',.43,0,72,.0016,(1.8,1.8,.28),'#652518',.08)
    add('parchment','#D8B994',.57,0,32,.00036,(4,4,.5),'#B28E73')
    add('garlic','#C19C92',.6,0,32,.00036,(4,4,.56),'#90574A')
    add('sack','#896247',.59,0,63,.00076,(3,3,1),wear='#5C412C')
    add('stewed','#573420',.33,0,39,.00066,wear='#34271C',coat=.12)
    add('rag','#B8A57D',.66,0,42,.00066,wear='#624738',var=.63)
    add('towel','#D3C3A6',.71,0,24,.00047,wear='#B09A78')
    add('midnight','#465460',.71,0,33,.00051,wear='#403D38')
    add('indigo','#506673',.66,0,42,.00048,wear='#313649')
    add('jade','#789180',.23,0,33,.00012,wear='#646753',coat=.27)
    add('milk',s.RICE,.25,0,26,.00009,wear='#BFAB82',coat=.24)
    add('blue',s.INK,.23,0,29,.00014,coat=.18)
    add('green',s.BOTTLE,.32,.18,23,.00022,wear='#412C1F',coat=.24)
    add('red','#AF412D',.38,.11,25,.00022,wear='#654734')
    add('wine','#6D3027',.32,0,21,.00018,wear='#352722',coat=.35)
    add('soy','#362522',.24,0,11,.00025,(2,2,.7),'#644029',.37)
    add('glass','#38382B',.16,.06,16,.00009,coat=.46)
    add('sand','#C78D48',.28,0,19,.00024,(1,1,5),'#8B5028',.35)
    add('clay','#AB674A',.72,0,36,.00048,wear='#593C2F')
    add("crust","#947550",.62,.09,63,.00083,wear="#774831")
    add("scald","#86776A",.426,.57,38,.00029,wear="#674733")
    add("soot_gloss","#5C493B",.31,.68,36,.00027,wear="#372F29",coat=.14)
    add("scuff","#BBB7AC",.36,.71,11,.00023,wear="#675B4C")
    add("damp","#3F2B1E",.18,.09,23,.00018,(5,.27,2),coat=.47)
    add('grease','#775038',.18,.21,26,.00019,(1,1,.34),'#AD723E',.43)
    add('fat','#DEA54F',.25,.21,67,.00044,coat=.42)
    add('froth','#BB7B2D',.36,.12,56,.00024,coat=.13)
    add('ginger','#DFBE6C',.34,0,58,.0003,(1.5,2,1),'#C89443',coat=.33)
    add('foam','#E7C58C',.38,0,62,.00052,coat=.21)
    add('oil','#D4953B',.12,.24,18,.00011,coat=.46)
    add('bead','#B9B3A4',.095,.72,36,.00005,coat=.45)

def shelves():
    for level,z in enumerate(LEVELS):
        for i in range(3):
            box('shelf','oak',(WEST+.085+i*.17,2.35,z-.021),(.1685,2.62,.042),.003)
        box('rubbing strip','pear',(WEST+.505,2.35,z-.029),(.018,2.625,.034),.002)
        for y in (1.162,2.45,3.513):
            box('cleat','iron',(WEST+.24,y,z-.064),(.48,.049,.045),.003)
            box('anchor','iron',(WEST+.019,y,z-.155),(.038,.046,.23),.002)
            line('knee','iron',[(WEST+.02,y,z-.24),(WEST+.388,y,z-.084)],.012)
            for x in (WEST+.06,WEST+.46):
                disk('coach bolt','brass',(x,y,z-.088),.012,.009,n=6)
            disk('wall bolt','steel',(WEST+.042,y,z-.222),.011,.008,n=6,rot=(0,pi/2,0))
            for dy in (0,.047):
                disk('nail','iron',(WEST+.516,y+dy,z-.023),.0048,.004,n=8,rot=(0,pi/2,0))
    pantry()

def jar(pos,r,h,k):
    # k controls the silhouette. A few mismatched lids were salvaged from tins.
    x,y,z=pos
    m=('soy','green','sand','iron','jade','wine','soy','steel','glass','milk','red')[k%11]
    lid=('husk','red','brass','green','towel','soy','paper','steel','pitch','jade')[k%10]
    if k%11 in (1,3,7,10):
        profile=[(0,0,2),(.94,0,2),(1,.024),(.98,.056),(.98,.882,2),(1,.9,1),(1,.973,1),(.95,1,1),(0,1)]
        for t in (.122,.804):
            hoop('tin seam','steel',(x,y,z+h*t),r*.982,.002)
        cr=.99
    else:
        cr=(.61,.47,.74,.54,.78,.48,.55)[k%7]
        profile=[(0,0,3),(.68,0,3),(.72,.052),(.78,.087),(.945,.281),(1,.606),(.966,.722),
                 (.87,.79),(cr,.857),(cr,.89,2),(cr+.06,.905,2),(cr+.06,.934,1),(cr,.948,1),
                 (cr+.02,.975,1),(cr,.995,1),(0,1)]
        if k%4==0:
            disk('stopper',lid,(x,y,z+h+.007),r*.19,.019,n=12)
        if k%5==0:
            hoop('glaze line','sand',(x,y,z+h*.605),r,.003)
    turn('pickle crock' if cr<.9 else 'tea caddy',m+' '+lid+' steel clay',pos,
         [(u*r,v*h,*ix) for u,v,*ix in profile],20,dent=.018)
    if k%3==1 or k%7==3:
        # partial paper wraps follow the vessel
        for dh in (-.13,.13):
            hoop('label trim','paper',(x,y,z+h*(.55+dh)),r*.996,.003,frac=.55,start=-1.84)
    if k in (2,5,6,12,14,17) and cr<.9:
        jar_hat(pos,r,h,k,cr)
    if k in (0,1,2,5,7,9,10,12,13,14,17):
        jar_label(pos,r,h,k,cr>.9)
    if k%5 in (1,4):
        tie((x,y,z+.955*h),cr*r)

def tie(pos,r):
    x,y,z=pos
    for d in (0,.004):
        hoop('parcel string','twine',(x,y,z+d),r+.001,.0018)
    line('tassel','twine',[(x+r,y,z),(x+r+.01,y-.018,z+.01),(x+r+.017,y-.018,z+.006),
         (x+r,y,z),(x+r+.011,y-.008,z-.029),(x+r+.002,y-.034,z-.043)],.0016)

def pantry():
    for i,(z,radii) in enumerate(zip(LEVELS,JAR_RADII)):
        y=1.055
        for j,r in enumerate(radii):
            y+=r
            h=r*rng.uniform(1.78,3.0)
            jar((WEST+.505-r-rng.uniform(.008,.065),y,z-.001),r,h,j+8*i)
            y+=r+rng.uniform(.014,.06)

def simmer():
    x,y,_=base.POT_POS
    z=base.STOCK_Z
    rng2=random.Random(SEED+17)
    for j in range(BUBBLES):
        a=(j//6)*1.05+rng2.uniform(-.21,.22)
        d=rng2.uniform(.185,.207) if j%6 else rng2.uniform(.04,.17)
        pt=(x+d*cos(a),y+d*sin(a),z)
        r=rng2.uniform(.0028,.008)
        bubble=turn('boil','oil bead',pt,[(0,-.002),(.97*r,-.001),(r,0,1),(.82*r,r*.44),(.51*r,r*.64),(0,r*.72)],10)
        span=rng2.randint(20,49)
        offset=-rng2.randint(1,span)
        for f,k in ((0,.008),(.31,.17),(.59,.74),(.71,1),(.756,.01),(1,.008)):
            bubble.scale=(k,k,k**1.25)
            bubble.keyframe_insert('scale',frame=offset+span*f)
        for fc in bubble.animation_data.action.fcurves:
            fc.modifiers.new('CYCLES')
    fats=Flakes('stock islands','foam oil fat froth',root)
    for j in range(FOAM_GROUPS):
        t=rng2.uniform(0,tau)
        d=.21 if j<9 else rng2.uniform(.083,.196)
        for k in range(rng2.randint(9,27)):
            a=t+rng2.gauss(0,.069)
            r=rng2.uniform(.00085,.0047) * (1 if j<9 else 1.19)
            radius=min(.217-r,d+rng2.gauss(0,.0049 if j<9 else .010))
            pt=Vector((x+radius*cos(a),y+radius*sin(a),z+.00048+.0009*exp((radius-.218)/.004)))
            idx=rng2.choice((0,0,2,3)) if j<9 else rng2.choice((1,1,2))
            fats.spot(pt,Vector((r,0,0)),Vector((0,r*.92,0)),Vector((0,0,r*.23)),idx,rng2,.29,n=8)
    fats.finish()

def swell(ob):
    # Pin the meniscus to the vessel and the whole submerged boundary.
    # Two low-amplitude traveling swells ride under the common broth shader.
    basis=ob.shape_key_add(name=P+'resting stock')
    for j in range(2):
        k=ob.shape_key_add(name=P+'simmer pulse '+str(j))
        k.slider_min=-1
        for vertex,ref in zip(k.data,basis.data):
            x,y,z=ref.co
            if z<-.0005:continue
            weight=max(0,1-(sqrt(x*x+y*y)/.216)**3)
            wave=sin(94*sqrt((x+.135)**2+(y-.087)**2)+1.571*j)
            vertex.co.z=z+.00049*weight*wave
        for f in range(-9,138,4):
            k.value=.75*sin(f*.263+j*1.571)+.18*cos(f*.143+j)
            k.keyframe_insert('value',frame=f)

def chimney():
    # Westward draw from the west cheek, elbow and flue anchored to the wall.
    xr,yr,zr=base.RANGE_POS
    x=WEST+.147
    y=yr+.105
    z0=zr+.54
    line('breeching','iron',[(xr-.378,y,z0),(x+.14,y,z0)]+
         [(x+.14-.14*sin(a*pi/18),y,z0+.14*(1-cos(a*pi/18))) for a in range(1,10)]+[(x,y,base.CEILING_Z)],.084,res=5)
    disk('sleeve','pitch',(x,y,base.CEILING_Z-.061),.101,.121,n=28)
    for j,z in enumerate(PIPE_BANDS):
        mat='oxide' if j%3==0 else 'iron'
        disk('band',mat,(x,y,z),.089,.03,n=28)
        hoop('rolled lip','steel',(x,y,z-.014),.089,.0027)
        if j%2:
            box('standoff','iron',(WEST+.04,y,z),(.08,.039,.036))
            box('foot','iron',(WEST+.01,y,z),(.019,.175,.064))
            for dy in (-.065,.065):
                disk('lag bolt','brass',(WEST+.021,y+dy,z),.01,.011,n=6,rot=(0,pi/2,0))
            box('buckle','iron',(x+.091,y,z),(.03,.037,.045))
            disk('adjuster','brass',(x+.105,y,z),.008,.01,n=6,rot=(0,pi/2,0))
    for i in range(PIPE_JOINTS):
        disk('joint','iron' if i%2 else 'oxide',(x+.15+i*.055,y,z0),.09,.019,n=24,rot=(0,pi/2,0))
    for j,h in enumerate((.16,.27,.095)):
        z=(1.37,2.322,2.615)[j]
        disk('patch','steel' if j==2 else 'iron',(x,y,z),.085,h,n=32)
        for k in range(5):
            line('twisted baling wire','brass' if j==2 else 'oxide',[(x+.086*cos(a),y+.086*sin(a),
               z-h*.48+(k+a/tau)*h*.185+.002*cos(a*2+j)) for a in [tau*i/18 for i in range(19)]],.002)

def tiling():
    # Salvaged splash tiles, half a dozen replacements behind the flue.
    for i in range(TILE_ROWS):
        for j in range(TILES_ACROSS):
            y=FRONT+.077+j*.152
            z=.553+i*.152
            m='jade' if (j+2*i)%4 else 'milk'
            box('splashback',m,(WEST+.007,y,z),(.014,.149,.149),.002,(rng.uniform(-.006,.006),0,0))
            if (j+2*i)%5==0:
                line('crack','pitch',[(WEST+.0146,y+k*.0146,z+.026*sin(k*.46)+rng.uniform(-.009,.009)) for k in range(-5,6)],.001)
    for j in range(SPLATTERS):
        y,z=rng.uniform(.29,1.04),rng.uniform(.832,1.07)
        r=rng.uniform(.0025,.012)
        ob=disk('old grease','grease',(WEST+.0147,y,z),r,.0018,n=7,rot=(0,pi/2,0))
        ob.scale.x=rng.uniform(1.,2.6)
        if j%3==1:
            line('run','grease',[(WEST+.015,y,z),(WEST+.015,y+.001,z-.048)],.0015)

def fuel():
    x,y,z=WEST+.31,.364,FLOOR+.00132
    turn('scuttle','iron oxide steel',(x,y,z),[(0,0),(.101,0),(.105,.018),(.128,.236,1),(.139,.26,2),(.132,.269),(.124,.266),(.12,.219),(0,.19)],24,dent=.041)
    hoop('scuttle bail','iron',(x,y,.372),.135,.004,plane='xz',frac=.5)
    for j in range(COALS):
        a=j*2.4
        d=.021*sqrt(j)
        ob=turn('briquette','carbon ash',(x+d*cos(a),y+d*sin(a),z+.224+.016*sin(j*2)),
             [(0,-.03),(.034,-.017),(.035,.018),(.022,.031),(0,.034)],6,rot=(rng.random(),rng.random(),a),dent=.34)
        ob.scale.y=rng.uniform(.58,1.2)
    for j in range(KINDLING_BUNDLES):
        x,y,z=WEST+.39+j*.232,1.48,COUNTER-.572
        for k in range(KINDLING_STICKS):
            a=k*2.4
            d=.0157*sqrt(k)
            h=.31+rng.uniform(-.05,.051)
            stick=box('kindling','husk' if k%3 else 'oak',(x+d*cos(a),y+rng.uniform(-.02,.02),z+.079+d*sin(a)),(.025,h,.025),
                .001,(rng.uniform(-.04,.04),a,.024*cos(k)))
            if k%4==0:
                box('burned end','carbon',stick.location+stick.rotation_euler.to_matrix()@Vector((0,-h*.467,0)),(.026,.027,.027),.002,stick.rotation_euler)
        for dy in (-.093,.081):
            for offset in (.0,.006):
                hoop('binding','twine',(x,y+dy+offset,z+.079),.072,.003,plane='xz')
    for j in range(CRUMBS):
        if j<40:
            x,y,z=rng.uniform(-1.2,-.44),rng.uniform(.226,.33),base.RANGE_Z-.022
        else:
            x,y,z=rng.uniform(-1.61,-.82),rng.uniform(1.112,2.27),COUNTER
        r=rng.uniform(.0013,.006)
        turn('crumb','ash' if j<40 else rng.choice(('husk','reed','paper','soy')),(x,y,z-.0006),
             [(0,0),(r,.0008),(.6*r,.52*r),(0,r*.68)],5,dent=.36)

def kettle(pos,m,yaw,scale):
    k=group('kettle',pos,(0,0,yaw))
    k.scale=(scale,)*3
    turn('blackened belly','burn '+m+' shine',ZERO,
         [(0,0),(.104,0),(.119,.004),(.131,.019),(.141,.043,1),(.143,.071,1),(.139,.116,1),
          (.131,.14,1),(.121,.154,1),(.103,.169,1),(.081,.178,2),(.079,.18,2),(.078,.186,1),(.069,.188,1),(0,.179)],36,k,dent=.013)
    for z in (.052,.059):
        hoop('kettle bead','shine',(0,0,z),.143,.002,k,n=36)
    sp=group('gooseneck',(.147,0,.108),(0,.73,0),k)
    turn('spout',m+' shine pitch',(0,0,0),[(0,-.062),(.044,-.044),(.048,-.022),(.03,.031),(.022,.08),(.021,.116,1),
        (.023,.12,1),(.0235,.123,1),(.019,.123,2),(.018,.12,2),(.021,.034,2),(0,.022)],24,sp,dent=.022)
    hoop('collar','brass',(0,0,.109),.022,.002,sp)
    for i in (-1,1):
        box('ear','brass',(0,i*.108,.169),(.024,.009,.049),.003,(i*-.32,0,0),k)
        disk('pin','steel',(0,i*.114,.18),.008,.021,k,12,(pi/2,0,0))
    arch=group('swing handle',(0,0,.18),(0,.19 if m=='green' else -.34,0),k)
    line('hoop','iron',[(0,.115*cos(j*pi/28),.147*sin(j*pi/28)) for j in range(29)],.006,False,arch)
    line('scorched handle','burn',[(0,.115*cos(j*pi/28),.147*sin(j*pi/28)) for j in range(10,19)],.014,False,arch)
    for i in (10,18):
        hoop('ferrule','brass',(0,.115*cos(i*pi/28),.147*sin(i*pi/28)),.014,.002,arch,18,'xz')
    lid=group('kettle cap',(0,0,.187),(.026,.02,.14),k)
    turn('kettle lid',m+' shine burn',ZERO,[(0,0,1),(.081,0,1),(.081,.005),(.07,.009),(.064,.015),(.033,.022),(.015,.022,2),
        (.012,.034,2),(.021,.04,2),(.018,.051,2),(0,.052)],32,lid,dent=.014)

def jug(pos,r,h,m,yaw):
    o=group('earthenware',pos,(0,0,yaw))
    turn('oil measure',m+' clay sand soy',ZERO,[(0,0,1),(.66*r,0,1),(.72*r,.052*h),(.97*r,.31*h),
         (r,.55*h),(.94*r,.695*h),(.69*r,.795*h),(.46*r,.847*h),(.43*r,.932*h,2),
         (.55*r,.963*h,2),(.54*r,h),(.423*r,h,3),(.374*r,.912*h,3),(.417*r,.84*h,3),(0,.77*h)],26,o,dent=.034)
    line('jug ear',m,[(r*(.38+1.01*sin(j*pi/17)+.48*j/17),0,h*(.91-.401*j/17)) for j in range(18)],.011,parent=o)
    for t in (.53,.58):
        hoop('slip','milk' if m=='jade' else 'sand',(0,0,h*t),r,.0027,o)
    return o

def flask(pos,k):
    r,h,m,c=( (.044,.282,'glass','red'),(.047,.243,'soy','brass'),(.052,.294,'green','paper'),(.041,.224,'wine','pitch') )[k]
    x,y,z=pos
    ob=group('soy sauce',pos,(0,0,rng.uniform(-.51,.51)))
    turn('sauce bottle',m+' '+c, ZERO,[(0,0),(r*.82,0),(r,.03*h),(r,.61*h),(.9*r,.67*h),(.47*r,.75*h),(.36*r,.79*h),
              (.345*r,.923*h),(.41*r,.94*h,1),(.41*r,.975*h,1),(.39*r,h,1),(0,h)],20,ob,dent=.014)
    if k!=1:
        disk('washed off label','paper' if k!=2 else 'red',(0,0,.36*h),r+.0004,h*.27,ob,22)
        for t in (.24,.48):
            hoop('printer rule','red' if k!=2 else 'paper',(0,0,t*h),r+.0006,.0018,ob,n=22)
    tie((x,y,z+.84*h),r*.363)

def basin(pos,r,m):
    turn('wash basin',m+' blue steel',pos,[(0,0),(.61*r,0),(.67*r,.044*r),(.935*r,.52*r),(.956*r,.62*r,1),
        (r,.64*r,1),(r,.668*r,1),(.956*r,.672*r),(.925*r,.65*r),(.90*r,.53*r),(.645*r,.077*r),(.605*r,.042*r),(0,.044*r)],34,dent=.017)

def plates(x,y,z,count,r):
    for i in range(count):
        m=('milk','jade','milk','jade','milk')[i%5]
        t=rng.uniform(.94,1.043)*r
        turn('saucer',m+' blue clay',(x+i*.0038+rng.uniform(-.004,.004),y+.004*sin(i*3),z-.001+i*.0142),
             [(0,.003,2),(.429*t,0,2),(.476*t,0),(.484*t,.006),(.665*t,.011),(.891*t,.023,1),
             (.961*t,.026,1),(t,.029),(t,.032),(.916*t,.031),(.6*t,.014),(.47*t,.011),(0,.011)],
             24,rot=(.009*i,-.007*i,0),dent=.011)

def basket(pos,r,h,rot=ZERO,variant=0):
    # Interleaved split cane. Every odd pass travels under the ribs.
    g=group('wicker',pos,rot)
    rng3=random.Random(134+variant)
    ribs=24+4*(variant%3)
    rows=9+variant%3
    foot=.68-.048*(variant%4)
    def point(a,t,shift=0):
        d=r*(foot+(1-foot)*sin(t*1.28))*(1+.023*sin(a*3+.32*variant)+.017*cos(a*5))+shift
        return (d*cos(a),d*sin(a),t*(h+.006*sin(3*a+.21)))
    v,f,ix=[],[],[]
    for j in range(rows):
        for i in range(ribs*2):
            a=pi*i/ribs
            w=.0029*cos(.5*pi*i)*(-1)**j
            l=len(v)
            for t in (j+.028,j+.954):
                v.append(point(a,t/rows,w))
            nxt=l+2 if i+1<2*ribs else j*ribs*4
            f.append((l,nxt,nxt+1,l+1))
            ix.append(0 if j%3==0 else 1)
    for i in range(ribs):
        a=tau*i/ribs
        for j in range(rows+1):
            l=len(v)
            for da in (-.041,.041):
                v.append(point(a+da,j/rows,-.0027*(-1)**(j+i)))
            if j:
                f.append((l-2,l-1,l+1,l))
                ix.append(1 if i%4 else 0)
    ob=s._mesh(P+'split willow',v,f,M['reed'],parent=g,col=col,smooth=True)
    ob.data.materials.append(M['husk'])
    ob.data.polygons.foreach_set('material_index',ix)
    for t,w in ((0,.004),(.961,.004),(1,.005)):
        line('basket waling','husk' if t<1 else 'reed',[point(tau*i/32,t) for i in range(32)],w,True,g)
    disk('basket bottom','husk',(0,0,.004),r*foot+.002,.007,g,24)
    for i in range(0,ribs,3):
        a=tau*i/ribs
        line('basket stitch','twine',[point(a,1,.005),point(a+.02,.91,.007),point(a+.046,.91,-.006),point(a+.08,1.03,-.003),point(a+.1,1.04,.001),point(a+.12,1,.005)],.0019,parent=g)
    return g

def spoon(pos,yaw):
    ob=group('forgotten spoon',pos,(0,-.177,yaw))
    cup=turn('spoon cup','steel',ZERO,[(0,0),(.013,.002),(.021,.009),(.024,.013),(.023,.014),(.02,.011),(.012,.004),(0,.002)],18,ob)
    cup.scale.x=1.49
    line('spoon stem','shine',[(.032,0,.012),(.045,0,.014),(.093,0,.008),(.154,0,.005)],.004,parent=ob)
    box('spoon end','steel',(.135,0,.005),(.046,.014,.0035),.0016,parent=ob)

def dress_rack():
    z=COUNTER-.001
    for x,y,*spec in KETTLES:kettle((x,y,z),*spec)
    for x,y,*spec in JUGS:jug((x,y,z),*spec)
    for k,(x,y) in enumerate(FLASKS):flask((x,y,z),k)
    for x,y,n,r in PLATE_PILES[:2]:plates(x,y,z,n,r)
    for x,y,dz,yaw in SPOONS:spoon((x,y,z+dz),yaw)
    for x,y,r,mat in BASINS:basin((x,y,z),r,mat)
    for j,(x,y) in enumerate(BASKET_ROW):
        basket((x,y,COUNTER-.573),.188+.01*(j%2),.14+.036*(j%3),variant=j)
    for j,(x,y,r,h) in enumerate(BASKET_TOP):
        basket((x,y,z),r,h,variant=j+len(BASKET_ROW))

# Hot rail joins the old wall at both ends and has a third ceiling drop
# where the sieve has been hung. Inward hooks sit on the side rail.
def rod(pos,end,r,mat='iron'):
    a=Vector(pos)
    d=Vector(end)-a
    return disk('rail',mat,a+d*.5,r,d.length,n=20,rot=d.to_track_quat('Z','Y').to_euler())

def hook(x,y,z,angle=0):
    # axis of bar is X, hook down-bend facing the worktop
    obj=group('butcher hook',(x,y,z),(0,0,angle))
    pts=[(0,.0235*cos(a),.0235*sin(a)) for a in [2.93-i*3.5/12 for i in range(13)]]
    pts.extend((0,-.0005+.0205*cos(a),-.044+.0205*sin(a)) for a in [2.66+i*3.9/12 for i in range(13)])
    line('tempered hook','steel',pts,.00375,parent=obj)
    return (x,y,z-.06)

def overhead():
    y0,y1,z=RAIL
    x0=-.928
    for y,x in ((y0,-.672),(y1,-.48)):
        rod((WEST,y,z),(x,y,z),.017)
        disk('rosette','iron',(WEST+.009,y,z),.062,.018,n=24,rot=(0,pi/2,0))
        disk('ball stop','brass',(x,y,z),.024,.016,n=20,rot=(0,pi/2,0))
        bolt=x-(.043 if y==y0 else .117)
        rod((bolt,y,z),(bolt,y,base.CEILING_Z),.009)
        box('joist plate','iron',(bolt,y,base.CEILING_Z-.018),(.108,.106,.036))
        for zz in (z+.023,base.CEILING_Z-.049):
            disk('boss','brass',(bolt,y,zz),.015,.022)
        for xx in (x0,bolt):
            disk('strap','oxide',(xx,y,z),.022,.042,rot=(0,pi/2,0))
            disk('pin','steel',(xx,y-.023,z),.009,.008,n=6,rot=(pi/2,0,0))
    rod((x0,y0,z),(x0,y1,z),.016)
    for y in (y0+.04,1.91,2.86,y1-.04):
        disk('splice','brass',(x0,y,z),.02,.041,n=22,rot=(pi/2,0,0))
        if y==1.91:
            rod((x0,y,z),(x0,y,base.CEILING_Z),.006)
            disk('ceiling button','iron',(x0,y,base.CEILING_Z-.019),.041,.036)
    # index a hook only once. Unoccupied hooks show bends and broken eyes.
    stations=[(x,y0,0) for x in FRONT_HOOKS]
    stations += [(x0,y,pi/2) for y in SIDE_HOOKS]
    stations += [(x,y1,0) for x in BACK_HOOKS]
    hooks=[hook(x,y,z,a) for x,y,a in stations]
    for i in BROKEN_LOOPS:
        x,y,zh=hooks[i]
        hoop('broken loop','oxide',(x,y,zh-.021),.022,.0028,plane='xz',frac=.734,start=-.43)
    tools(hooks)
    lids(hooks)
    return hooks

def grip(owner,length,mat,short=False):
    h=min(.202 if not short else .151,length*.394)
    hoop('suspension eye','iron',(0,0,-.015),.015,.0028,owner,18,'xz')
    turn('turned grip',mat+' brass burn',(0,0,-h-.027),[
        (0,0,1),(.013,0,1),(.014,.016,2),(.016,.024),(.014,.03),
        (.013,h*.56),(.017,h*.84),(.018,h-.014,2),(.019,h-.008,2),(.013,h),(0,h)],20,owner,dent=.028)
    for t in (.24,.286,.82):
        hoop('turned incisions','burn',(0,0,-h*(1-t)-.027),.014 if t<.5 else .017,.0014,owner,n=20)
    return h+.026

def pendulum(g,i):
    # A touch from the cook followed by an underdamped swing in moving air.
    for f in range(-12,145,3):
        a=tau*f/(36.4 if i==3 else 29.7)+i
        k=.107*exp(-.008*f)+.011 if i==3 else .034+.017*sin(f*.09)
        g.rotation_euler.y=k*sin(a)+.014*cos(.041*f)
        g.rotation_euler.x=.052+.41*k*cos(a-.41)
        g.rotation_euler.z=(-.58 if i==3 else .72)+.29*sin(a*.29-1.2)
        g.keyframe_insert('rotation_euler',frame=f)

def ladle(g,length,r,m,style):
    # The bowl's inner face tips outwards from the plane of the wall.
    h=grip(g,length,'pear' if style==0 else 'burn')
    if not style:scorch_grips(g,h-.026,False)
    z=-length
    line('forged stem','steel',[(0,0,-h+.014),(0,.003,-h-.029),(0,.009,z+.139),
        (0,.013,z+.099),(0,.003,z+.066),(0,-.009,z+.045)],.007,parent=g,res=2)
    box('neck',m,(0,.001,z+r+.008),(.023,.009,.083),.004,(.26,0,0),g)
    p=group('scoop',(0,0,z),((1.28 if style==0 else 1.91),.09,0),g)
    ladle_weld(g,p,m,r,z,style)
    profile=[(0,-.803),(.26,-.773),(.518,-.688),(.735,-.534),(.864,-.402),(.97,-.193),(.997,-.061,1),
             (1.011,-.026,1),(1,.009,1),(.961,.012),(.951,-.104),(.88,-.302),(.756,-.466),(.503,-.644),(.251,-.729),(0,-.752)]
    ob=turn('beaten bowl',m+' shine',ZERO,[(q*r,t*r,*ix) for q,t,*ix in profile],40,p,dent=.015)
    if not style:ladle_wear(g,p,ob,r)
    hoop('rim','shine',(0,0,-.001),r,.0017,p,n=44)
    for side in (-1,1):
        disk('rivet','shine',(side*.006,.936*r,-.157*r),.0035,.011,p,10,(pi/2,0,0))

def spatula(g,length,m,variant):
    h=grip(g,length,'pear' if variant else 'burn',True)
    z=-length
    if variant==1:scorch_grips(g,h-.026,True)
    if variant==2:
        ob=turn('rice paddle','husk',(0,0,z),[(0,-.061),(.029,-.052),(.039,-.024),(.038,.013),(.027,.061),(.013,.093),(.01,.13),(.009,length-h+.01),(0,length-h+.01)],22,g,dent=.036)
        ob.scale.y=.27
        return
    line('blade shank','iron',[(0,0,-h+.02),(0,.004,z+.133),(0,.017,z+.06)],.006,parent=g)
    p=group('turner',(0,.017,z),(.29,.06,0),g)
    v,f=[],[]
    for k,(w,t) in enumerate(((.011,.095),(.013,.063),(.038,.041),(.052,.026),(.059,.002),(.061,-.052),(.058,-.062))):
        for j in range(11):
            u=(j-5)/5
            v.append((u*w,-.013*u*u*min(1,w/.05)+.027*(t/.098)**2,t+.008*u*u))
            a=len(v)-1
            if k and j:f.append((a-12,a-1,a,a-11))
    o=s._mesh(P+'wok shovel',v,f,M[m],parent=p,col=col,smooth=True)
    o.modifiers.new('pressed','SOLIDIFY').thickness=.002
    s._bevel(o,.0008)
    line('rolled lip','shine',v[-11:],.0016,parent=p)
    scraper_wear(o,p,v)
    for x in (-.017,.017):
        disk('stud','brass',(x,.004,.036),.005,.011,p,10,(pi/2,0,0))

def skimmer(g,length):
    h=grip(g,length,'burn')
    z=-length
    line('skimmer stem','brass',[(0,0,-h+.02),(0,0,z+.144),(0,.012,z+.07)],.007,parent=g)
    p=group('spider',(0,.012,z),(1.58,0,0),g)
    for k in range(1,12):
        hoop('spiral','brass' if k%2 else 'shine',(0,0,.038*((k/11)**2-1)),k*.008,.0017 if k<11 else .0039,p,n=30)
    for j in range(14):
        a=j*tau/14
        line('spider rib','steel',[(.088*t*cos(a),.088*t*sin(a),.038*(t*t-1)) for t in (0,.25,.5,.75,1)],.0016,parent=p)

def tongs(g,length):
    hoop('spring','iron',(0,0,-.019),.019,.0044,g,20,'xz',.57,-.22)
    for side in (-1,1):
        w=.038*side
        line('iron tongs','iron',[(.018*side,0,-.023),(.004*side,0,-.34*length),(w,0,-length+.052),
            (.84*w,.001,-length+.019),(.027*side,.002,-length)],.005,parent=g)
        box('jaw','steel',(.027*side,0,-length+.003),(.008,.032,.026),.002,(0,.21*side,0),g)
        for y in (-.012,0,.012):
            box('teeth','iron',(.024*side,y,-length-.008),(.014,.006,.007),.001,parent=g)
    disk('hinge','brass',(0,0,-.34*length),.009,.018,g,14,(pi/2,0,0))

def tools(hooks):
    for i,kind,h,angle in TOOL_LAYOUT:
        g=group(kind,hooks[i],(.018,0,angle))
        if kind=='ladle': ladle(g,h,.076 if i==3 else .058,'steel' if i==3 else 'brass',i!=3)
        elif kind=='tongs': tongs(g,h)
        elif kind=='spider': skimmer(g,h)
        else: spatula(g,h,'steel' if i==1 else 'iron',{'scoop':1,'slice':0,'paddle':2}[kind])
        if i in (3,18): pendulum(g,i)
        elif i in (5,6):drift_tools(g,i)
        elif i in (1,10):
            craft.sway(g,index=1,amplitude=.034,frames_per_swing=14,seed=25+i)
            craft.sway(g,index=2,amplitude=.235,frames_per_swing=22,seed=10+i)

def lids(hooks):
    for j,(i,x,y,z,r,m,tilt,yaw) in enumerate(LID_LAYOUT):
        sag=Vector(hooks[i])
        g=group('lid',(x,y,z),(tilt,0,yaw))
        high=(.204,.382,.258,.32,.317,.219)[j]
        knots=lid_profile(j,high)
        ob=turn('hammered lid',m+' shine',ZERO,[(a*r,b*r,*idx) for a,b,*idx in knots],52,g,dent=.017)
        for t in (.0,.017):
            hoop('lip','shine' if t==0 else m,(0,0,t*r),.992*r,.00186,g,n=52)
        if j==0:
            for u,hrel in ((.68,.693),(.714,.642),(.79,.419)):
                hoop('chased ridge',m,(0,0,hrel*high*r),u*r,.00158,g,n=52)
        if j==1:
            for rad,hrel in ((.706,.573),(.685,.618)):
                hoop('enamel stripe','jade',(0,0,hrel*high*r),rad*r,.00205,g,n=48)
        lid_grips(g,r*high,j,r,m)
        lid_wear(g,ob,j,r)
        eye=Vector((0,r+.011,0))
        hoop('lid eye','brass',eye,.018,.003,g,18)
        end=Vector((x,y,z))+g.rotation_euler.to_matrix()@eye
        if j in (0,2,3,5):
            # Shelf end brackets take the weight via a welded eye.
            x1,y1,z1=end
            if j==0:
                box('shelf extension','iron',(-1.322,1.026,1.491),(.283,.029,.034),.003)
                for xx in (-1.432,-1.371):
                    disk('pivot','brass',(xx,1.008,1.491),.008,.011,n=8,rot=(pi/2,0,0))
                line('lid catch','steel',[(x1,1.03,z1),(x1,.964,z1-.003),(x1,.955,z1+.023)],.005)
            else:
                z2=LEVELS[1 if j==2 else 0]-.021
                box('bent clip','iron',(-1.28,y1,z2),(.013,.09,.041))
                line('lid catch','steel',[(-1.284,y1,z2),(x1+.037,y1,z1-.006),(x1+.046,y1,z1+.022)],.005)
                for yy in (y1-.031,y1+.031):
                    disk('pivot','brass',(-1.269,yy,z2),.007,.011,n=8,rot=(0,pi/2,0))
            continue
        lid_chain(g,sag,end,j)

def drying_cloth(pos,w,h,colors,seed,swing):
    # Bunched on a stitched loop, asymmetric free hem with woven bands.
    g=group('drying cloth',pos)
    hoop('buttonhole','twine',(0,0,-.024),.024,.002,g,18,'xz')
    ss=random.Random(seed)
    phase=ss.uniform(-pi,pi)
    line('loop fastening',colors[2],[(-.018,0,-.059),(0,.003,-.04),(.015,-.002,-.057)],.005,parent=g)
    v,f,slots=[],[],[]
    nx,nz=36,42
    def vertex(i,j):
        u,t=i/nx-.5,j/nz
        a=(u+.1*t)*tau*3.43+phase+sin(2*pi*u+.41)*.57+.65*t
        hang=t*(1-.207*(u+.18)**2)+.042*t*t*cos(a*.53+1.51)
        px=w*((.141+.86*t**.61)*(u+.021*sin(2*a+.3))+.086*t*cos(t*pi+.46))
        py=w*(.16*sin(a)*(.24+.76*t**.67)+.028*cos(1.9*a+.8)+.08*t*t+.062*t*sin(u*4+t*7))
        pz=-.046-h*hang+.006*t*sin(2.17*a+7*t)
        return px,py,pz
    for j in range(nz+1):
        for i in range(nx+1):
            v.append(vertex(i,j))
            a=len(v)-1
            if i*j:
                f.append((a-nx-2,a-1,a,a-nx-1))
                slots.append(2 if i in (1,36) or j in (35,40) else 1 if j in (36,37,39) or i in (4,33) else 0)
    ob=s._mesh(P+'folds',v,f,M[colors[0]],parent=g,col=col,smooth=True)
    for m in colors[1:]: ob.data.materials.append(M[m])
    ob.data.polygons.foreach_set('material_index',slots)
    ob.modifiers.new('hem','SOLIDIFY').thickness=.0016
    for i in range(nx):
        line('fray',colors[0],[vertex(i,nz),Vector(vertex(i,nz))+Vector((ss.uniform(-.004,.004),.002,-ss.uniform(.002,.017)))],.00085,parent=g,res=0)
    for i in (0,nx):
        line('rolled hem',colors[2],[vertex(i,j) for j in range(nz+1)],.00167,parent=g)
    # Flutter as one pleated sheet. Twist about the slipping corner.
    for f in range(-11,146,5):
        a=f*.104+phase
        g.rotation_euler.x=.027+.039*swing*sin(a*.807)
        g.rotation_euler.y=-.063*swing*(.52+sin(a-.32)*.57+.31*sin(a*1.832))
        g.rotation_euler.z=(.11 if w>.2 else -.32)+swing*(.174*sin(a*.55)+.117*cos(a*1.04))
        g.keyframe_insert('rotation_euler',frame=f)
    cloth_stitching(g,vertex,seed,colors[1])
    flutter(g,w,h,seed,swing)
    return g

def linens(hooks):
    for index,*spec in CLOTHS:
        drying_cloth(hooks[index],*spec)

# Patina on the actual material instances created for the FIRE stockpot.
# Keep shared spinning and the slight dent. Layer roughness changes, streaks
# under the rolled edge, heat-darkened lower walls and scald marks above.
def patina(pot):
    m=pot.data.materials[0]
    p=craft.principled(m)
    nt=m.node_tree
    def mul(a,b): return craft._math(nt,'MULTIPLY',a,b)
    def add(a,b): return craft._math(nt,'ADD',a,b)
    def ramp(value,lo,hi):
        return craft._math(nt,'MULTIPLY',add(value,-lo),1/(hi-lo),True)
    def noise(space,scale,detail):
        v=nt.nodes.new('ShaderNodeVectorMath')
        v.operation='MULTIPLY'
        v.inputs[1].default_value=space
        nt.links.new(obj,v.inputs[0])
        n=craft._noise(nt,scale,detail,coords=v.outputs[0],rough=.66)
        return n.outputs['Fac']
    obj=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    split=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(obj,split.inputs[0])
    z=split.outputs[2]
    grime=noise((1,1,.37),66,5)
    clouds=noise((1,1,1.22),13,5)
    pocks=noise((1,1,1.35),171,3)
    pulled=noise((1,1,.115),109,3)
    # Scuffed islands rather than regular horizontal bars. Grime creeps up
    # from the fire in wide sooty tongues with a fine, flaking boundary.
    brushed=noise((1,1,2.51),31,4)
    stain=ramp(add(mul(clouds,.44),mul(brushed,.56)),.503,.646)
    temper=ramp(add(z,mul(-.226,add(mul(grime,.28),mul(clouds,.72)))),.078,-.039)
    heat=ramp(add(z,mul(-.178,add(mul(grime,.4),mul(clouds,.6)))),.125,.049)
    vertical=ramp(add(z,mul(.199,pulled)),.378,.502)
    scour=ramp(add(mul(clouds,.48),mul(grime,.52)),.39,.665)
    flecks=ramp(add(mul(pocks,.72),mul(grime,.28)),.626,.718)
    col0=craft._source(nt,p.inputs['Base Color'])
    rough0=craft._source(nt,p.inputs['Roughness'],'VALUE')
    col0=craft._mix_color(nt,.399,col0,s.linear('#B0AEAA'))
    col1=craft._mix_color(nt,mul(scour,.58),col0,s.linear('#7D7167'))
    col1=craft._mix_color(nt,mul(stain,.51),col1,s.linear('#75685B'))
    col1=craft._mix_color(nt,mul(temper,.76),col1,s.linear('#332E2B'))
    col2=craft._mix_color(nt,mul(heat,.77),col1,s.linear('#2F2725'))
    col3=craft._mix_color(nt,mul(vertical,.57),col2,s.linear('#5F4A36'))
    col4=craft._mix_color(nt,mul(flecks,.88),col3,s.linear('#402F20'))
    nt.links.new(col4,p.inputs['Base Color'])
    rough=add(add(rough0,mul(.21,heat)),add(mul(scour,.145),mul(vertical,-.219)))
    rough=add(rough,add(mul(stain,.134),mul(temper,.05)))
    nt.links.new(add(rough,-.108),p.inputs['Roughness'])
    nt.links.new(add(.913,mul(-.51,heat)),p.inputs['Metallic'])
    nt.links.new(mul(vertical,.28),p.inputs['Coat Weight'])
    dent=nt.nodes.new('ShaderNodeBump')
    dent.inputs['Distance'].default_value=.0049
    dent.inputs['Strength'].default_value=.31
    nt.links.new(add(mul(clouds,.79),mul(brushed,.21)),dent.inputs['Height'])
    nt.links.new(p.inputs['Normal'].links[0].from_socket,dent.inputs['Normal'])
    nt.links.new(dent.outputs[0],p.inputs['Normal'])
    relief=0
    for a,h,radius in ((-1.041,.289,.028),(-1.479,.155,.019),(-2.156,.26,.025)):
        dist=nt.nodes.new('ShaderNodeVectorMath')
        dist.operation='DISTANCE'
        nt.links.new(obj,dist.inputs[0])
        dist.inputs[1].default_value=(.221*cos(a),.221*sin(a),h)
        basin=ramp(dist.outputs['Value'],radius,0)
        relief=add(relief,mul(mul(basin,basin),add(3,mul(-2,basin))))
    taps=nt.nodes.new('ShaderNodeBump')
    taps.invert=True
    taps.inputs['Distance'].default_value=.0039
    taps.inputs['Strength'].default_value=.54
    nt.links.new(relief,taps.inputs['Height'])
    nt.links.new(dent.outputs[0],taps.inputs['Normal'])
    nt.links.new(taps.outputs[0],p.inputs['Normal'])
    # Lay out the extra nodes below the factory material.
    for i,n in enumerate([n for n in nt.nodes if n.location.x==n.location.y==0 and n!=p]):
        n.location=(-2100+207*(i%11),-790-401*(i//11))
    for k in (1,2):
        craft.vary(pot.data.materials[k],hue=.017,value=.28,rough=.2,scale=31,seed=13+k)

class Surface:
    """Ray against the actual lathe. Cache by (radian, height) in vessel space."""
    def __init__(self,pot):
        from mathutils.bvhtree import BVHTree
        me=pot.data
        self.pot=pot
        self.cache={}
        self.tree=BVHTree.FromPolygons([v.co.copy() for v in me.vertices],[f.vertices[:] for f in me.polygons])
    def pt(self,a,z,offset=.00035):
        key=a,z
        normal=Vector((cos(a),sin(a),0))
        if key not in self.cache:
            origin=normal*.31
            origin.z=z
            p=self.tree.ray_cast(origin,-normal,.13)[0]
            self.cache[key]=p if p is not None else Vector((cos(a)*.2217,sin(a)*.2217,z))
        return self.cache[key]+normal*offset

class Flakes:
    """Batch narrow strokes, oxidised scabs and globules into named meshes."""
    def __init__(self,name,mats,parent):
        self.v,self.f,self.ix=[],[],[]
        self.parent,self.mats,self.name=parent,mats.split(),name
    def face(self,idx,*verts):
        self.f.append(verts)
        self.ix.append(idx)
    def ribbon(self,pts,idx):
        for i,(a,b) in enumerate(pts):
            k=len(self.v)
            self.v.extend([a,b])
            if i:self.face(idx,k-2,k,k+1,k-1)
    def spot(self,center,e1,e2,e3,idx,rng4,amount=.32,n=9):
        k=len(self.v)
        self.v.append(center+e3)
        for i in range(n):
            t=tau*i/n
            self.v.append(center+(cos(t)*e1+sin(t)*e2)*rng4.uniform(1-amount,1+amount))
            self.face(idx,k,k+1+i,k+1+(i+1)%n)
    def finish(self,smooth=True):
        ob=s._mesh(P+self.name,self.v,self.f,M[self.mats[0]],parent=self.parent,col=col,smooth=smooth)
        for m in self.mats[1:]: ob.data.materials.append(M[m])
        ob.data.polygons.foreach_set('material_index',self.ix)
        return ob

def boiled_over(wall):
    rs=random.Random(SEED+51)
    stains=Flakes('boil over','grease scald crust pitch soot_gloss',wall.pot)
    # Most trails belong to one of two spills, with broken streaks between.
    for j,(a,length,width) in enumerate(TRAILS):
        z0=rs.uniform(.38,.389)
        shape=[]
        path=[]
        for k in range(23):
            t=k/22
            z=z0-length*t
            a1=a+.008*sin(t*7+j*2.3)+.004*cos(17*t+j)+rs.uniform(-.002,.002)
            w=width*(.285+2.3*exp(-t*11)+.39*exp(-((t-.966)/.06)**2))*rs.uniform(.76,1.37)
            shape.append((a1,z,w))
        for mult,delta,slot in ((1.43,.00033,2 if j%3==0 else 1),(.85,.00053,0 if j%4 else 4)):
            path=[(wall.pt(theta-r*mult,h,delta),wall.pt(theta+r*mult,h,delta)) for theta,h,r in shape]
            stains.ribbon(path,slot)
        for k in range(11):
            theta,h,w=rs.choice(shape)
            theta+=rs.uniform(-4,4)*width
            surface_spot(stains,wall,theta,h,rs.uniform(.00068,.0020),rs.uniform(.00091,.0035),rs.choice((1,1,0)),rs)
    # Thin scales of dried stock at the margins of old spills.
    for j,(a,length,width) in enumerate(TRAILS):
        if j in (4,5,8):continue
        for i in range(4):
            pts=[]
            t0=rs.uniform(.012,.39)
            for k in range(9):
                t=t0+k*.045
                th=a+.008*sin(t*7+j*2.3)+.004*cos(17*t+j)+.003*(i-2)
                z=.387-length*t
                pts.append(wall.pt(th,z,.00086))
            line('starch tracks',('crust','scald','scuff','soot_gloss')[i],pts,.00094 if i==0 else .00064,parent=wall.pot)
    # Randomly fractured carbon above the heat line and old mineral scale under lip.
    for k in range(55):
        a=rs.uniform(-pi,.1)
        high=k%4==1
        z=rs.uniform(.369,.389) if high else rs.uniform(.049,.136)
        for j in range(rs.randint(3,10)):
            r=rs.uniform(.0006,.0035)
            surface_spot(stains,wall,a+rs.gauss(0,.034),z+rs.gauss(0,.004),r*1.4,r*.77,rs.choice((0,1,2)) if high else rs.choice((1,3,1,4)),rs)
    stains.finish(False)

def surface_spot(batch,wall,a,z,w,h,slot,rs):
    e=Vector((cos(a),sin(a),0))
    batch.spot(wall.pt(a,z,.00027),Vector((-sin(a),cos(a),0))*w,Vector((0,0,h)),e*.00022,slot,rs,n=7)

def scratches(wall):
    # Tapered scrub traces: mostly short marks, three broader worn swathes.
    rs=random.Random(SEED+807)
    batch=Flakes('scouring','scuff scald shine soot_gloss',wall.pot)
    for i in range(37):
        a=rs.uniform(-3.05,-.11)
        h=rs.uniform(.093,.35)
        steep=rs.uniform(-.58,.43)
        d=rs.uniform(.012,.082)
        for j in range(rs.randint(2,6)):
            w=rs.uniform(.00031,.00147)
            center=a+rs.uniform(-.06,.06)
            z=h+rs.uniform(-.012,.012)
            l=d*rs.uniform(.5,1.1)
            pts=[]
            for k in range(8):
                t=k/7
                r=w*(.12+sin(pi*t))*rs.uniform(.55,1.)
                angle=center+4.52*l*(t-.5)
                top=min(.381,z+l*(steep*(t-.5)+.04*sin(4*t+center))+.00043*rs.random())
                pts.append((wall.pt(angle,top+r*.5),wall.pt(angle,top-r*.5)))
            batch.ribbon(pts,rs.choice((0,0,1,1,1,3,0)))
    batch.finish()

def wet_edge(wall):
    rs=random.Random(SEED+99)
    for j in range(25):
        a0=rs.uniform(-pi,.18)
        h=rs.uniform(.3903,.3961)
        length=rs.uniform(.037,.272)
        line('overflow lip','bead',[wall.pt(a0+k*length/14,h+.00063*sin(k*.4+j),.00018)
             for k in range(15)],(.00061,.0011,.0014)[j%3],parent=wall.pot)
    wet=Flakes('dew','bead oil soot_gloss',wall.pot)
    for j in range(96):
        a=rs.uniform(-3.12,.3)
        z=rs.uniform(.364,.39) if j<53 else max(.29,rs.gauss(.354,.024))
        r=rs.uniform(.00095,.0028)
        wet.spot(wall.pt(a,z,.00013),Vector((-sin(a),cos(a),0))*r,Vector((0,0,r*rs.uniform(.84,1.66))),
                 Vector((cos(a),sin(a),0))*.72*r,rs.choice((0,0,0,2,2,1)),rs,.091,n=8)
    wet.finish()

def pot_surface(pot):
    patina(pot)
    wall=Surface(pot)
    tinsmith(wall)
    hot_wall(wall)
    boiled_over(wall)
    scratches(wall)
    wet_edge(wall)
    drops(wall)
    humid_metal(wall)
    for sign in (-1,1):binding(pot,sign)

def binding(pot,sign):
    # The grip starts as 18 mm rod. Cotton is cinched down in two places,
    # folded back over a scorched layer and tied off with kitchen string.
    hand=group('insulation',(.278*sign,0,.325),(0,0,0),pot)
    xsize=.024 if sign==1 else .014
    zsize=.027 if sign==1 else .015
    swatch=('rag','indigo','paper','twine') if sign==1 else ('burn','wine','pitch','brass')
    def point(a,t,extra=0):
        s1=exp(-((t-.22)/.064)**2)
        s2=exp(-((t-.817)/.067)**2)
        base=1-.27*(s1+s2)+.063*cos(a*7+4*t)+.104*sin(a*3-7*t)+.061*cos(t*25+a*2)
        return ((xsize*base+extra)*cos(a),-.048+.096*t+.0021*sin(a*4+t*7),(zsize*base+extra)*sin(a))
    n=32
    steps=36
    v,f,ix=[],[],[]
    for j in range(steps+1):
        t=j/steps
        for i in range(n):
            a=tau*i/n
            v.append(point(a,t))
            if j>0:
                k=j*n+i
                l=j*n+(i+1)%n
                f.append((k-n,k,l,l-n))
                ix.append(1 if j in (2,3,5,26,34) else 2 if j in (1,27,35) or i==9 else 0)
    cloth=s._mesh(P+'cotton wrap',v,f,M[swatch[0]],parent=hand,col=col,smooth=True)
    for m in swatch[1:]:cloth.data.materials.append(M[m])
    cloth.data.polygons.foreach_set('material_index',ix)
    cloth.modifiers.new('pad','SOLIDIFY').thickness=.005
    for j in range(2):
        hoop('burnt core','burn',(0,(-1)**j*.043,0),max(.009,xsize-.008),.005,hand,n=18,plane='xz')
        t=.22 if j==0 else .817
        line('lashing',swatch[-1],[point(tau*k/23,t-.037+k/69*.074,.0016) for k in range(70)],.0017,parent=hand)
        if sign==1 and j==0:
            line('loose end','twine',[point(-1.12,t,.0006),(.017,-.049,-.032),(.016,-.064,-.064),(.012,-.062,-.077)],.0016,parent=hand)
        elif sign<0:
            line('pigtail','brass',[point(-2.3,t,.0008),(-.013,-.046,-.015),(-.011,-.053,-.012),(-.008,-.054,-.007)],.0012,parent=hand)
    if sign==1:
        for j in range(2):
            rag_tail(hand,j)

def rag_tail(hand,j):
    g=group('repair knot',(.006,-.022,-.009),(.08-.36*j,-.197+.385*j,.36-1.24*j),hand)
    h=.147 if not j else .092
    width=.057 if j==0 else .039
    phase=3.11*j
    def p(i,k):
        t=k/22
        u=i/16-.5
        a=u*12+4.6*t+phase+.32*sin(8*t+u*5)
        return (width*(u*(.7+.41*t)+.062*cos(a+t*2))+.016*sin(4.3*t+.8*j)*t,
                width*(.24*sin(a)+.032*sin(2*a))-.021*sin(4*t)-.012*j,
                -h*t+(.005*sin(a)-.016*u)*t*t)
    v,f,ix=[],[],[]
    for k in range(23):
        for i in range(17):
            a=len(v)
            v.append(p(i,k))
            if i*k:
                f.append((a-18,a-1,a,a-17))
                ix.append(1 if k in (14,16,17) else 2 if i in (1,16) or k==22 else 0)
    ob=s._mesh(P+'frayed tag',v,f,M['rag'],parent=g,col=col,smooth=True)
    for m in ('indigo','paper'): ob.data.materials.append(M[m])
    ob.data.polygons.foreach_set('material_index',ix)
    ob.modifiers.new('hem','SOLIDIFY').thickness=.0017
    fray_repair(g,p,j)
    for k in range(14):
        q=Vector(p(k,22))
        line('fringe','rag',[q,q+Vector((.0022*sin(3*k),.002,-.0037-.005*cos(k*2)**2))],.00066,parent=g,res=0)
    flutter(g,width,h,46+j,1.11)
    craft.sway(g,index=1,amplitude=.171,frames_per_swing=14,seed=44+j)
    craft.sway(g,index=0,amplitude=.108,frames_per_swing=12,seed=18+j)

def drops(wall):
    rs=random.Random(SEED+91)
    for a in (-2.843,-2.742,-2.268,-1.43,-1.411,-.94,-.73,-.51,-.48,-.241):
        r=rs.uniform(.0013,.0036)
        z=.3897
        ob=turn('hanging drop','bead',wall.pt(a,z,.0033),[(0,-1.48*r),(.71*r,-1.29*r),(r,-.64*r),(.94*r,-.28*r),
            (.62*r,.34*r),(.94*r,r),(0,1.18*r)],12,wall.pot)
        craft.sway(ob,'scale',2,.46,11,seed=int(100+1000*abs(a)))

def ladle_weld(g,p,m,r,z,style):
    # Lapped and peened through the rim. The bowl is tipped differently on
    # the two ladles so transform the rivet locations back to stem space.
    shoulder=p.rotation_euler.to_matrix()@Vector((0,.94*r,-.17*r))+Vector((0,0,z))
    off=Vector((0,.004,z+r+.024))
    axis=(off-shoulder).normalized()
    mid=shoulder.lerp(off,.50)
    box('lapped joint',m,mid,(.025,.008,(off-shoulder).length+.013),.003,axis.to_track_quat('Z','X').to_euler(),g)
    for i in (-1,1):
        disk('pin head','brass',(i*.006,.928*r,-.159*r),.0042,.018,p,12,(pi/2,0,0))
    hoop('peened shoulder','brass',(0,.006,z+.127),.0078,.0017,g,18)
    if not style:
        for i in range(3):
            hoop('split handle wire','brass',(0,0,-.14-i*.0041),.0145,.0018,g,20)
        for i in range(7):
            a=-pi/2+.072*(i-3)
            line('wet scoop','bead',[(r*q*cos(a),r*q*sin(a),r*t) for q,t in
                ((.799,-.393),(.868,-.311),(.912,-.219),(.944,-.117),(.966,-.012))],.00083,parent=p)
        ladle_drip(g,p,r)

def ladle_drip(g,p,r):
    # Bake the release in world space so the drop retains lateral velocity.
    # A second drop beads up as the first falls into the seam behind the range.
    start=Vector((0,-r,-.001))
    bead_profile=[(0,-.009),(.0026,-.0084),(.0039,-.0061),(.0037,-.0042),(.0023,-.0016),(.0021,.0002),(.004,.002),(0,.0021)]
    tip=turn('scoop droplet','bead',start,bead_profile,12,p)
    for f,h in ((-9,.01),(1,.26),(25,.68),(34,1),(36,1.45),(37,.08),(68,.49),(91,.91),(94,1.38),(95,.01),(131,.48)):
        tip.scale=(min(1,h**.52),)*2+(h,)
        tip.keyframe_insert('scale',frame=f)
    def location(frame):
        a=tau*frame/36.4+3
        k=.107*exp(-.008*frame)+.011
        from mathutils import Euler
        rot=Euler((.052+.41*k*cos(a-.41),k*sin(a)+.014*cos(.041*frame),-.58+.29*sin(a*.29-1.2)))
        return g.location+rot.to_matrix()@(p.location+p.rotation_euler.to_matrix()@start)
    for jf in (37,95):
        p0=location(jf)
        dv=p0-location(jf-1)
        drop=turn('detached','bead',p0,[(0,-.006),(.0028,-.004),(.0036,-.002),(.0034,.001),(.0012,.006),(0,.009)],10)
        for j in range(-1,11):
            drop.location=p0+dv*j+Vector((0,0,-.010-.008*j-4.905*(j/24)**2))
            drop.scale=((.001,)*3 if j<0 or j>=9 else (1,1,1+.167*j))
            for channel in ('location','scale'):drop.keyframe_insert(channel,frame=jf+j)

def lid_profile(j,height):
    # Thickness, shape of the draw and degree of dome vary with origin.
    if j==2: # straight wall of an older bell-shaped spun cover
        return [(0,.233),(.383,.227),(.784,.185),(.896,.161),(.905,.012,1),(.954,-.016,1),
           (.986,-.011,1),(1,.009,1),(.966,.028),(.941,.049),(.938,.099),(.956,.119),
           (.956,.135),(.936,.148),(.92,.174),(.801,.209),(.636,.225),(.614,.244),(.385,.258),(0,.258)]
    if j in (1,4): # dark wok lids
        return [(0,height-.024),(.317,height-.031),(.623,height*.6),(.948,.065),(.959,-.014,1),
            (.976,-.021,1),(1,.006,1),(.985,.023),(.975,.069),(.706,height*.575),
            (.667,height*.646),(.652,height*.644),(.53,.79*height),(.341,.985*height),(.165,height),(0,height)]
    if j==3:
        return [(0,.301),(.309,.276),(.64,.217),(.823,.154),(.919,.062),(.921,.014,1),(.986,-.013,1),
           (1,.006,1),(.972,.032),(.951,.048),(.883,.136),(.718,.214),
           (.521,.273),(.33,.313),(.23,.32),(0,.32)]
    return [(0,height-.021),(.39,height-.063),(.69,height*.551),(.91,.019),(.931,-.024,1),
        (.967,-.027,1),(1,.001,1),(.986,.031,1),(.949,.04),(.904,.062),(.862,.061),(.845,.081),
        (.805,.075),(.681,height*.694),(.397,height*.93),(.229,height),(0,height)]

def lid_grips(g,hh,j,r,m):
    if j==0:
        g=group('skew handle',ZERO,(0,0,-.171),g)
        lid_edits(g,hh)
        # salvage an old wooden file grip on folded tabs. A couple of
        # hammered wire turns at the split, one brass screw in place of steel.
        for side in (-1,1):
            x=.065*side
            box('folded shoe','steel',(x,0,hh-.001),(.039,.039,.005),.002,(0,side*.102,0),g)
            box('folded tab','iron',(x*.835,0,hh+.017),(.006,.029,.046),.002,(0,-side*.093,0),g)
            for dy in (-.01,.01):
                disk('rivet','brass' if dy>0 and side==1 else 'iron',(x*1.109,dy,hh+.002),.0054,.006,g,10)
            disk('axle','iron',(x*.82,0,hh+.03),.007,.019,g,12,(0,pi/2,0))
        turn('ebonised wood','burn pear brass',(0,0,hh+.029),[(0,-.052),(.011,-.052),(.015,-.044),(.014,-.037,1),
              (.0145,-.028,1),(.017,.012,1),(.015,.028),(.016,.04,2),(.015,.047,2),(.011,.052),(0,.052)],
              20,g,(0,pi/2,.013),.059)
        for dx in (-.039,-.035,-.031):
            hoop('reinforcing wire','brass',(dx,0,hh+.03),.015,.0015,g,n=21,plane='yz')
    elif j==2:
        disk('seat','brass',(0,0,hh+.003),.031,.009,g,n=28)
        for x in (-.033,.033):
            disk('riveted','iron',(x,0,hh+.011),.009,.022,g,n=10)
        line('arched bail','brass',[(.033*cos(a),0,hh+.017+.031*sin(a)) for a in [k*pi/19 for k in range(20)]],.006,parent=g)
        for t in (.14,.174):
            hoop('tooling','brass',(0,0,t*r),(.952 if t<.16 else .92)*r,.0017,g,n=44)
    elif j==4:
        for i in (-1,1):
            box('lid hasp','iron',(i*.062,0,hh+.019),(.024,.019,.049),.002,parent=g)
            disk('nail','brass',(i*.062,.005,hh+.049),.006,.008,g,8)
        box('wood bridge','burn',(0,0,hh+.043),(.158,.035,.026),.006,(0,.016,.005),g)
        for i in range(6):
            a=pi*i/3+.39
            disk('rivet','brass',(.327*r*cos(a),.327*r*sin(a),hh-.002),.006,.012,g,n=10)
    else:
        disk('handle plate','brass' if j==3 else 'iron',(0,0,hh),.032,.007,g,18)
        turn('lid knob',('wine' if j==3 else 'burn')+' brass',(0,0,hh),[(0,0),(.02,0),(.014,.019,1),(.033,.025),(.031,.039),(.023,.047),(0,.047)],20,g,dent=.042)
        if j==3:disk('riveted','steel',(0,0,hh+.047),.006,.004,g,n=12)
    if j in (0,2,4):
        for i in range(3):
            a=.54+.072*i
            rr=(.65,.54,.32)[(0,2,4).index(j)]*r
            z=hh*(.74 if j==0 else .89 if j==2 else .99)
            disk('vent collar','brass' if j!=2 else 'steel',(rr*cos(a),rr*sin(a),z),.0045,.004,g,12)
            disk('vent bore','carbon',(rr*cos(a),rr*sin(a),z+.0021),.003,.001,g,12)

def lid_wear(g,ob,j,r):
    # Local +Z raycast over the pressed cover, exactly follow changes in slope.
    from mathutils.bvhtree import BVHTree
    tree=BVHTree.FromPolygons([v.co.copy() for v in ob.data.vertices],[f.vertices[:] for f in ob.data.polygons])
    def on(x,y,dz=.00045):
        p=tree.ray_cast(Vector((x,y,.13)),Vector((0,0,-1)),.2)[0]
        if p is None:p=Vector((x,y,.002))
        return p+Vector((0,0,dz))
    rr=random.Random(SEED+1321+j)
    b=Flakes('dings','soot_gloss scald burn oxide scuff',g)
    for k in range((21 if j==0 else 12)):
        a=rr.uniform(-pi,pi)
        d=r*rr.choice((rr.uniform(.65,.90),rr.uniform(.29,.41)))
        for _ in range(rr.randint(3,7)):
            a+=rr.uniform(-.062,.062)
            x=d*cos(a)+rr.uniform(-.005,.005)
            y=d*sin(a)+rr.uniform(-.005,.005)
            w=rr.uniform(.00058,.0037)
            b.spot(on(x,y),Vector((w,0,0)),Vector((0,w*.76,0)),Vector((0,0,.0004)),
                rr.choice((0,0,1,1,2,3,4)),rr,.52,n=6)
    for k in range(7 if j==0 else 4):
        d=r*rr.uniform(.25,.85)
        a=rr.uniform(-pi,pi)
        for l in range(4):
            d+=rr.uniform(.00074,.0021)
            t=a+rr.uniform(-.084,.086)
            path=[]
            for i in range(8):
                h=(.00014+.00044*sin(i*pi/7))*rr.uniform(.41,1.2)
                t+=rr.uniform(.014,.053)
                d+=rr.uniform(-.00032,.00034)
                path.append((on((d-h)*cos(t),(d-h)*sin(t)),on((d+h)*cos(t),(d+h)*sin(t))))
            b.ribbon(path,rr.choice((0,1,4)))
    b.finish(False)

# A few things above the sight line. Mounts stay on the same working rail.
def bamboo_whisk(pos):
    rs=random.Random(SEED+81)
    g=group('wok brush',pos,(-.053,.062,-.11))
    hoop('brush loop','twine',(0,0,-.025),.025,.0024,g,n=20,plane='xz')
    line('brush knot','twine',[(0,0,-.047),(.01,-.016,-.064),(-.018,-.007,-.077)],.0022,parent=g)
    turn('reeds','husk pitch',(0,0,-.06),[(0,-.139,1),(.031,-.132,1),(.027,-.105),(.022,-.064),(.02,.008),(0,.009)],20,g,dent=.12)
    for j in range(47):
        a=tau*j/47
        h=rs.uniform(.16,.196)
        r=rs.uniform(.034,.052)
        line('split fibre',('reed','husk','reed','pear','husk')[j%5],[(d*cos(a+t),d*sin(a+t),z)
           for d,t,z in ((.02,.0,-.053),(.021,.012,-.089),(.024,.008,-.119),(.026,.034,-.155),
           ((r+.024)*.5,.06,-.194),(r,.087,-h-.054))],.0021,parent=g,res=0)
        if j%3:
            line('scorched end','burn',[(r*cos(a+.087),r*sin(a+.087),-h-.054),(r*1.05*cos(a+.087),r*1.05*sin(a+.087),-h-.069)],.0023,parent=g,res=0)
    for t,r in ((.061,.023),(.106,.025),(.142,.028)):
        for i in range(3):
            hoop('red lashing','red' if t!=.106 else 'twine',(0,0,-t-i*.0043),r,.0026,g,n=24)
    for f in range(-12,132,3):
        g.rotation_euler.y=.056+.076*sin(f*.31+.84)*exp(-.004*f)
        g.rotation_euler.z=.41*cos(.071*f)+.14*sin(.163*f)
        g.keyframe_insert('rotation_euler',frame=f)

def dipper(pos):
    g=group('little measure',pos,(.089,-.083,-.159))
    handle=[(.026,0,-.068),(.029,0,-.019),(.027,0,-.009),(.019,0,-.001),(-.015,0,-.001),
            (-.023,0,-.006),(-.025,0,-.023),(-.025,0,-.064)]
    line('tin ear','green',handle,.005,parent=g)
    body=group('cup',(.003,0,-.096),(1.365,0,1.45),g)
    turn('dipper','green milk steel',ZERO,[(0,-.051),(.036,-.051),(.041,-.048),(.042,-.021),(.043,.039,2),
        (.046,.04,2),(.047,.044,2),(.046,.046,1),(.041,.046,1),(.04,.039,1),(.038,-.042,1),(0,-.046)],28,body,dent=.032)
    for h in (-.022,-.015):
        hoop('dipper line','milk',(0,0,h),.042,.0017,body)
    craft.sway(g,index=2,amplitude=.79,frames_per_swing=21,seed=120)

def bulb(g,pos,scale,yaw,j,rs):
    # Thin, fluted papery skin; irregular clove count and dried rootlets.
    gg=group('garlic',pos,(rs.uniform(-.37,.37),rs.uniform(-.34,.34),yaw),g)
    gg.scale=(scale,)*3
    flutes=rs.choice((6,7,8))
    def warp(r,z,a,k):
        u=abs(sin(flutes*a*.5+.71+z*5))
        return r*(.86+.163*u**.42+.043*cos(3*a+.37)),z+.0013*sin(5*a)
    s._turn(P+'husk',[(0,-.021,2),(.009,-.023),(.022,-.019),(.029,-.013),(.032,-.005),
         (.031,.004),(.028,.011),(.018,.019,1),(.012,.023,1),(.007,.031,1),(.005,.047,1),(0,.049)],
         [M['parchment' if j%3 else 'garlic'],M['paper'],M['husk']],parent=gg,N=32,warp=warp)
    for i in range(8):
        a=tau*i/8
        d=rs.uniform(.004,.009)
        line('wiry roots','twine' if i%3 else 'husk',[(d*cos(a),d*sin(a),-.021),(.008*cos(a),.01*sin(a),-.025),
            (.011*cos(a+.5),.014*sin(a+.5),rs.uniform(-.027,-.035))],.00076,parent=gg,res=0)
    for i in range(3):
        a=yaw+tau*i/3
        line('loose skin','paper',[(.008*cos(a),.008*sin(a),.023),(.013*cos(a),.012*sin(a),.036),
            (.016*cos(a+.17),.02*sin(a-.11),.042)],.0016,parent=gg,res=0)

def chili(g,pos,yaw,j,rs):
    gg=group('chilli',pos,(rs.uniform(-.72,.53),rs.uniform(-.45,.38),yaw),g)
    scale=rs.uniform(.83,1.19)
    gg.scale=(scale,)*3
    v,f,slots=[],[],[]
    r=rs.uniform(.008,.014)
    for k,(d,t) in enumerate(((0,0),(.38,.03),(.78,.06),(.99,.12),(1,.244),(.83,.46),(.76,.53),(.6,.74),(.41,.86),(.166,.953),(.028,1))):
        for i in range(13):
            a=tau*i/13
            dr=d*r*(1+.164*sin(6*a+11*t+j)+.12*sin(3*a+4*t)+.121*cos(27*t+2*a+j))
            v.append((dr*cos(a)+(.032+.013*cos(j))*t**2.6,dr*sin(a)-.013*sin(pi*t)+.005*sin(7*t+j)*t,-.082*t))
            b=len(v)-1
            nxt=b+1 if i!=12 else b-12
            if k:
                f.append((b-13,b,nxt,nxt-13))
                slots.append(1 if k<=2 else 0)
    mesh=s._mesh(P+'pepper pod',v,f,M[('chilli','wine','chilli','red')[j%4]],parent=gg,col=col,smooth=True)
    mesh.data.materials.append(M['straw'])
    mesh.data.polygons.foreach_set('material_index',slots)
    line('pepper stem','straw',[(0,0,-.006),(0,.001,.008),(.005,.001,.014),(.009,0,.018)],.0016,parent=gg)

def pantry_braid(pos):
    g=group('spice braid',pos,(0,.015,0))
    rs=random.Random(SEED+21)
    hoop('noose','twine',(0,0,-.032),.032,.0025,g,n=22,plane='xz')
    for j in range(4):
        line('plait','reed' if j%2 else 'husk',[(.0068*cos(k*1.66+j*1.57),.0068*sin(k*1.66+j*1.57),-.055-k*.0125) for k in range(46)],.0049,parent=g)
    for j in range(GARLIC):
        a=j*2.42+.52
        z=-.162-.0283*j
        d=.031+rs.uniform(-.003,.006)
        u,v=d*cos(a),d*sin(a)
        line('garlic stem','straw',[(0,0,z+.103),(u*.5,v*.5,z+.058),(u,v,z+.013),(u,v,z)],.0047,parent=g)
        bulb(g,(u,v,z),rs.uniform(.82,1.123),a,j,rs)
    for j in range(PEPPERS):
        a=j*2.78+.3
        z=-.434-.0097*j
        u,v=.026*cos(a),.026*sin(a)
        line('tied pedicels','twine',[(0,0,z+.048),(u*.7,v*.7,z+.022),(u,v,z-.007)],.0017,parent=g)
        chili(g,(u,v,z),a,j,rs)
    for j in range(5):
        a=tau*j/5
        line('cut stalks','straw',[(0,0,-.139),(.011*cos(a),.018*sin(a),-.082),
            (.027*cos(a+.4),.029*sin(a+.4),rs.uniform(-.055,-.024))],.0027,parent=g)
    for j in range(4):
        hoop('twist','red',(0,0,-.071-j*.0043),.021,.0026,g,n=18)
    craft.sway(g,index=1,amplitude=.083,frames_per_swing=16,seed=331)
    craft.sway(g,index=2,amplitude=.39,frames_per_swing=29,seed=163)

def flutter(g,w,h,seed,strength):
    # Local lattice catches every thread and hem as well as the main weave.
    # The top two rows are fixed. The second mode trails the first.
    lat=bpy.data.lattices.new(P+'cloth flutter')
    lat.points_u,lat.points_v,lat.points_w=3,3,7
    lat.interpolation_type_u=lat.interpolation_type_v=lat.interpolation_type_w='KEY_BSPLINE'
    children=list(g.children)
    cage=s._obj(P+'damp hem',lat,(0,0,-.5*h-.026),ZERO,g,col)
    cage.scale=(.74*w,.659*w,h*.1925)
    basis=cage.shape_key_add(name=P+'rest')
    for j in (0,1):
        k=cage.shape_key_add(name=P+'fold '+str(j))
        k.slider_min=-1
        for point,orig in zip(k.data,basis.data):
            x,y,z=orig.co
            t=max(0,(1.93-z)*.203)
            a=4.15*t+1.53*j+seed
            point.co.x=x+strength*(.119*sin(a)-.105*y*cos(a*.7))*t**1.2
            point.co.y=y+strength*(.194*cos(a)+.21*x*sin(a*.9))*t**1.43
            point.co.z=z+.031*sin(a+x)*t*t
        for f in range(-16,145,4):
            a=f*.153+seed*1.76
            k.value=.78*sin(a+j*1.56)+.19*sin(.39*a+j*1.26)
            k.keyframe_insert('value',frame=f)
    for ob in children:
        if ob.type in {'MESH','CURVE'}:
            ob.modifiers.new(P+'trailing hem','LATTICE').object=cage

def cloth_stitching(owner,point,seed,color):
    rs=random.Random(seed+459)
    # bias cut stitching. Linen has a darn, darker towels only the selvedge.
    for i in (1,35):
        for j in range(3,40,2):
            line('back stitch',color,[point(i,j),point(i,j+1)],.0009,parent=owner,res=0)
    if seed==81:
        for j in range(6):
            for i in range(6):
                a=Vector(point(8+i,23+j))
                b=Vector(point(9+i,24+j))
                line('patch thread','paper' if i%2 else 'twine',[a.lerp(b,.07)+Vector((0,-.001,0)),b+Vector((0,-.001,0))],.00094,parent=owner,res=0)

def market_greens():
    # A sheaf just brought in from the market. Blades are hollow tapered
    # tubes, kinked and unevenly trimmed. All anchored in the cane basket.
    g=group('chive bundle',(-1.506,2.737,COUNTER+.004),(.073,-.126,-.234))
    rs=random.Random(SEED+73)
    v,f,ix=[],[],[]
    for j in range(CHIVES):
        a=j*2.4
        r=.009*sqrt(j)
        b=a+rs.uniform(-.34,.34)
        h=rs.uniform(.283,.386)
        w=rs.uniform(.0043,.0079)
        bend=rs.uniform(.034,.098)
        crease=rs.uniform(.56,.81)
        dir=Vector((cos(b),sin(b),0))
        up=Vector((0,0,1))
        side=dir.cross(up)
        start=Vector((r*cos(a),r*sin(a),.007+rs.uniform(-.003,.002)))
        hue=rs.choice((2,2,2,3,3,4))
        if j<5:
            h+=.035
            bend*=.47
        def center(t):
            late=max(0,(t-crease)/(1-crease))
            dz=h*t-(late**1.31)*bend*.34
            return start+dir*(t**2*bend+late*.019)+up*dz+side*sin(t*6.9+b)*.016*t
        for k in range(18):
            t=k/17
            c=center(t)
            radius=w*(1.15-.33*t-.46*t**5)
            forward=side.cross((center(t+.01)-center(t-.01)).normalized())
            for i in range(8):
                alpha=i*tau/8
                pt=c+radius*(cos(alpha)*side+sin(alpha)*forward*.83)
                if k==17:pt.z+=.003*sin(alpha-.3)
                q=len(v)
                v.append(pt)
                nq=q+1 if i<7 else q-7
                if k:
                    f.append((q-8,nq-8,nq,q))
                    ix.append((0 if k<=3 else 1 if k<=6 else 5 if k==17 and j%4==1 else hue))
        for i in range(2):
            if j%3==0:
                line('papery root','paper',[start, start+Vector((.007*i,.015,-.005)),start+Vector((.012,.028,-.007))],.00083,parent=g,res=0)
    greens=s._mesh(P+'young shoots',v,f,M['straw'],parent=g,col=col,smooth=True)
    for m in ('spring','onion','leaf','leafdark','husk'):greens.data.materials.append(M[m])
    greens.data.polygons.foreach_set('material_index',ix)
    for j in range(4):
        hoop('tie','husk' if j!=1 else 'twine',(0,0,.103+.004*j),.065,.0027,g)
    craft.sway(g,index=1,amplitude=.026,frames_per_swing=14,seed=87)

def pantry_goods():
    for x,y,n,r in PLATE_PILES[2:]:plates(x,y,COUNTER-.001,n,r)
    market_greens()
    # Shallots in the deep basket. Leave space where a handful has been taken.
    rs=random.Random(SEED+841)
    for j in range(SHALLOTS):
        a=2.4*j
        r=.027*sqrt(j)
        x,y=-1.056+r*cos(a),2.63+r*sin(a)
        z=COUNTER+.144+.015*sin(3*a)-.055*(r/.18)**2
        ob=turn('shallot','shallot paper',(x,y,z),[(0,-.032),(.024,-.026),(.033,-.012),(.036,.005),(.03,.022),
            (.017,.037,1),(.009,.051,1),(.004,.068,1),(0,.067)],12,rot=(rs.uniform(-.82,.83),.32,a),dent=.089)
    disk('woven liner','husk',(-1.056,2.63,COUNTER+.054),.136,.075,n=30)
    for j in range(11):
        x,y=-1.163+.019*j,2.63+.006*sin(j*3.4)
        line('torn paper','paper',[(x,y+.117,COUNTER+.071),(x+.011,y+.141,COUNTER+.143),(x-.004,y+.156,COUNTER+.122)],.002)

def jar_hat(pos,r,h,k,cr):
    # Crushed paper folded over a ceramic lid with a rubber band and an
    # offset scrap. No printed marks on the kitchen provisions.
    rs=random.Random(SEED+129+k)
    x,y,z=pos
    v,f=[],[]
    radius=r*cr
    for i in range(48):
        a=i*tau/48
        crease=cos(11*a+k)+.35*sin(17*a+2)
        for j,(d,q) in enumerate(((.04,.006),(.86,.004),(1.04,.0),(1.083,-.013),(1.04,-.026),(1.23,-.052))):
            u=radius*(d+.026*crease*(j-1 if j==5 else 1))
            zz=z+h+q+sin(3*a+.8)*(.008 if j==5 else .001)+.0017*crease
            v.append((x+u*cos(a),y+u*sin(a),zz))
            m=i*6+j
            nxt=(m+6)%(6*48)
            if j:
                f.append((m-1,m,nxt,nxt-1))
    cover=s._mesh(P+'wrinkled paper',v,f,M['paper' if k%2 else 'indigo'],parent=root,col=col,smooth=True)
    cover.modifiers.new('split paper','SOLIDIFY').thickness=.001
    for dh in (0,.006):
        hoop('band','red' if k%3 else 'twine',(x,y,z+h-.021+dh),radius*1.087,.0029,n=36)

def jar_label(pos,r,h,k,tin):
    # Broken clay labels follow the belly. Crooked faded seal and a dog-ear.
    x,y,z=pos
    rs=random.Random(SEED+611+k)
    angle=rs.uniform(-1.421,-.398)
    t=rs.uniform(-.22,.22)
    w=rs.uniform(.279,.517)
    def xy(u,v):
        a=angle+u*w+v*t*.47
        q=.53+v*.158-u*t*.171
        radius=r*(.996 if tin else 1+.159*(q-.606) if q<.606 else 1-.26*(q-.606))+.001
        return (x+radius*cos(a),y+radius*sin(a),z+h*q)
    v,f=[],[]
    for i in range(13):
        for j in range(4):
            u=i/6-1
            t1=j/1.5-1
            if j==0:
                t1+=rs.uniform(0,.13)+max(0,u-.52)*rs.uniform(.14,.86)
            b=len(v)
            v.append(xy(u,t1))
            if i*j:f.append((b-5,b-1,b,b-4))
    ob=s._mesh(P+'torn label',v,f,M['paper' if k%5 else 'red'],parent=root,col=col,smooth=True)
    ob.modifiers.new('adhesive','SOLIDIFY').thickness=.0008
    for t0 in (.732,-.691):
        line('faded border','red' if k%5 else 'paper',[xy(j/6,t0) for j in range(-5,6)],.00142)

def batch_fixed():
    """Combine tiny, wholly static fittings by type, preserving local coordinates
    on the assemblies. Never join through an object with keys or children.
    The shared factories remain untouched.
    """
    names=('crumb','old grease','nail','coach bolt','lag bolt','pivot','shallot',
           'briquette','splashback','kindling','burned end','rosette','foot',
           'washer','angle','joist plate','anchor','cleat','wall bolt','cross pin')
    groups={}
    for ob in col.objects:
        n=ob.name.split('.')[0].removeprefix(P)
        if n in names and ob.parent==root and ob.type=='MESH' and ob.animation_data is None:
            b=ob.modifiers[0].width if ob.modifiers else 0
            groups.setdefault((n,b),[]).append(ob)
    remove=[]
    for (n,b),obs in groups.items():
        if len(obs)<3:continue
        verts,faces,mats,slots=[],[],[],[]
        for ob in obs:
            me=ob.data
            size=len(verts)
            mat=me.materials[0]
            if mat not in mats:mats.append(mat)
            idx=mats.index(mat)
            transform=ob.matrix_basis
            verts.extend(transform@v.co for v in me.vertices)
            faces.extend(tuple(size+i for i in p.vertices) for p in me.polygons)
            slots.extend([idx]*len(me.polygons))
            remove.extend([ob,me])
        batch=s._mesh(P+n+' batch',verts,faces,mats[0],parent=root,col=col,smooth=not b)
        for mat in mats[1:]:batch.data.materials.append(mat)
        batch.data.polygons.foreach_set('material_index',slots)
        if b:
            s._bevel(batch,b)
            batch.modifiers[-1].segments=1
    if remove:bpy.data.batch_remove(ids=remove)

def lid_chain(g,sag,end,j):
    pivot=group('lid suspension',sag)
    g.parent=pivot
    g.location-=sag
    d=end-sag
    n=round(d.length/.024)
    step=d.length/n
    along=d.normalized()
    cross=Vector((.741,.692,0)).normalized()
    for k in range(n):
        side=cross if k%2 else along.cross(cross).normalized()
        center=d*((k+.5)/n)
        points=[]
        for u in range(18):
            t=tau*u/18
            points.append(center+side*.0085*cos(t)+along*(.5*step+.0021)*sin(t))
        line('chain','steel' if k%5 else 'brass',points,.00188,True,pivot)
    # Sway is small; twisting about the chain moves the strip of tube light.
    for f in range(-16,145,4):
        a=tau*f/(32 if j==1 else 38)+j*2.03
        pivot.rotation_euler.y=.027*cos(a)*exp(-.004*f)
        pivot.rotation_euler.x=.016*sin(a+.61)
        pivot.rotation_euler.z=(.22 if j==1 else .073)*sin(.041*f+.81*j)+.03*cos(a*.56)
        pivot.keyframe_insert('rotation_euler',frame=f)

def rail_history():
    # Blackened wire repair and the end of some cloth tape. Notches in
    # the coating are concentrated where the little hooks have worn it off.
    rs=random.Random(SEED+208)
    y,_,z=RAIL
    b=Flakes('flaked pipe','iron oxide steel pitch brass',root)
    for cx in (-1.401,-1.31,-1.178,-1.043,-.867,-.762):
        for j in range(15):
            a=rs.uniform(2.48,4.69)
            e=Vector((0,cos(a),sin(a)))
            center=Vector((cx+rs.gauss(0,.021),y,z))+.01731*e
            t=Vector((0,-sin(a),cos(a)))
            b.spot(center,Vector((rs.uniform(.0015,.0056),0,0)),t*rs.uniform(.0009,.0037),e*.00024,rs.choice((1,1,2,2,3,3,4)),rs,.48,n=7)
    b.finish(False)
    for i in range(2):
        x=-1.003+i*.014
        line('replacement wrap','oxide' if i else 'steel',[(x+.0034*k/16,y+.019*cos(tau*k/16),z+.019*sin(tau*k/16)) for k in range(68)],.00196)
    line('cut wire','brass',[(-.976,y-.015,z-.012),(-.988,y-.026,z-.028),(-.987,y-.033,z-.047),(-.979,y-.028,z-.043)],.0021)
    x=-.715
    for k in (0,1):
        z1=z+.113+k*.074
        line('twist','twine' if k==0 else 'iron',[(x+.011*cos(tau*i/16),y+.011*sin(tau*i/16),z1+.004*i/16) for i in range(56)],.00232)
    # A pale wash of old cloth around the upper part of the joint.
    for k in range(7):
        disk('tape','rag' if k%4 else 'paper',(x,y,z+.132+k*.007),.0129,.0095,n=13,rot=(.073*cos(k),-.18,0))
    line('tape ends','rag',[(x-.009,y-.005,z+.157),(x-.027,y-.004,z+.146),(x-.024,y+.005,z+.114),(x-.036,y+.012,z+.084)],.0047)

def broth_aromatics():
    # A few slices of ginger and a tied bundle of spring onion, just submerged.
    x,y,_=base.POT_POS
    z=base.STOCK_Z
    rs=random.Random(SEED+904)
    for j in range(GINGER):
        a=2.29*j
        d=.081+.024*(j%5)
        pos=x+d*cos(a),y+d*sin(a),z-rs.uniform(.011,.041)
        ob=turn('ginger coin','ginger husk',pos,[(0,-.002),(.012,-.002,1),(.014,-.0015,1),(.014,.001,1),
             (.012,.0015),(0,.002)],18,rot=(.19*cos(j),.17*sin(j),a+.71),dent=.277)
        ob.scale.y=1.56
        craft.sway(ob,'location',2,.003,9,seed=246+j)
    b=group('stock greens',(x-.071,y-.066,z-.032),(-.08,.124,.38))
    for j in range(9):
        a=j*tau/9
        line('aromatics',('spring','leaf','onion','straw')[j%4],
             [(-.076+rs.uniform(-.011,.011),.013*cos(a),.011*sin(a)),(-.043,.01*cos(a+.47),.012*sin(a+.47)),
             (.013,.009*cos(a),.009*sin(a)),(.06,.014*cos(a+.29),.011*sin(a+.29)),
             (.08+rs.uniform(-.01,.009),.018*cos(a),.016*sin(a))],.0044,parent=b)
    for k in range(4):
        hoop('stock twine','twine',(k*.003,0,0),.0135,.0016,b,18,'yz')
    craft.sway(b,index=2,amplitude=.084,frames_per_swing=28,seed=743)

def humid_metal(wall):
    # Small moving glints follow the hammered outer shell. A wet meniscus
    # creeps in fits and starts, then thins away in the warmer lower half.
    for j,(a,zend,frame,r) in enumerate(WEEP):
        p=turn('seeping stock','bead',ZERO,[(0,-r),(.74*r,-.82*r),(r,-.19*r),(.92*r,.36*r),(.54*r,1.23*r),
             (.22*r,1.83*r),(0,1.94*r)],15,wall.pot,rot=(0,0,a),dent=.103)
        h=.384-zend
        mist_beads(wall,j,a,1.23*j,h,frame)
        for t in range(-60,166,2):
            u=min(max((t-frame)/74,0),1)
            phase=1.23*j
            s0=.45*u+.55*u**2
            progress=s0-.024*sin(13*s0)
            z=.384-h*progress
            theta=a+.005*cos(31*progress+phase)+.007*sin(14*progress)
            p.location=wall.pt(theta,z,.00031)
            q=max(.011,min(1,(u+.003)*14,(1-u)*8))
            p.scale=(q*.68,q,.89*q+.89*q*u)
            p.keyframe_insert('location',frame=t)
            p.keyframe_insert('scale',frame=t)
    rs=random.Random(SEED+29)
    # A crust around rivet plates, broken by clean nicks from washing.
    b=Flakes('corroded lugs','oxide scald shine pitch steel',wall.pot)
    for a in (-pi+.32,-.309):
        for j in range(41):
            theta=a+rs.uniform(-.131,.131)
            z=.303+rs.choice((-.044,.044))+rs.gauss(0,.0042)
            surface_spot(b,wall,theta,z,rs.uniform(.00074,.0036),rs.uniform(.0006,.0038),rs.choice((0,1,3,3,4)),rs)
    b.finish(False)

def rack_straps():
    # Riveted angles and a dusty wire splice at the back. This last leg
    # is the only part of the rack the bowl camera sees over the sill.
    x0,y0,z0=base.RACK_POS
    for j in range(3):
        y=y0+(j-1)*1.23
        x=x0+.437
        for z in (z0+.159,z0+.55):
            box('rack collar','iron',(x,y,z),(.055,.055,.054),.003)
            for side in (-1,1):
                disk('rack stud','oxide' if j==2 else 'steel',(x,y+side*.029,z),.007,.009,n=6,rot=(pi/2,0,0))
                bottom=z0+.141 if z<z0+.3 else z0+.701
                line('bracket','iron',[(x-.018,y+side*.016,z-.011),(x-.093,y+side*.016,bottom)],.005)
        box('foot plate','iron',(x,y,z0+.008),(.078,.086,.016),.002)
        disk('stud','oxide',(x+.028,y+.031,z0+.019),.008,.009,n=6)
        if j==2:
            for i in range(4):
                hoop('bailing wire','iron',(x,y,z0+.26+i*.005),.0325,.0019,n=18)

def tongs_detail():
    # Worn riveting and a dull jaw with short gripping grooves.
    tools=[o for o in col.objects if o.name.split('.')[0]==P+'tongs']
    for g in tools:
        length=.389 if g.location.y<1.1 else .564
        iron_repair(g,length)
        for side in (-1,1):
            line('jaw strip','steel',[(side*.015,0,-.14*length),(side*.005,0,-.34*length),
                 (side*.035,0,-length+.073),(side*.036,0,-length+.049)],.0038,parent=g)
            for i in range(3):
                box('serration','iron',(side*.031,-.013+i*.012,-length+.003),(.003,.004,.019),.0009,(0,.218*side,0),g)
        disk('hinge washer','shine',(0,-.009,-.34*length),.0068,.0026,g,14,(pi/2,0,0))
        disk('hinge pin','iron',(0,-.011,-.34*length),.004,.003,g,6,(pi/2,0,0))

def scraper_wear(o,g,verts):
    # Burnishing follows the same radius as the bottom of the wok. Build
    # short narrow streaks along the steel directly on the pressed surface.
    from mathutils.bvhtree import BVHTree
    rs=random.Random(SEED+352)
    me=o.data
    tree=BVHTree.FromPolygons([v.co.copy() for v in me.vertices],[f.vertices[:] for f in me.polygons])
    def face(x,z):
        h=tree.ray_cast(Vector((x,-.06,z)),Vector((0,1,0)),.19)[0]
        if h is None:return None
        return h+Vector((0,-.00042,0))
    b=Flakes('wok polishing','steel scuff shine soot_gloss brass',g)
    for j in range(98):
        x0=rs.uniform(-.056,.056)
        w=rs.uniform(.00029,.0019)
        length=rs.uniform(.007,.048)
        path=[]
        for k in range(7):
            t=k/6
            x=x0*(1-.083*t)
            z=-.0614+.0074*(x0/.058)**2+length*t
            r=w*(1-.9*t)
            lft,rgt=face(x-r,z),face(x+r,z)
            if lft is not None and rgt is not None:path.append((lft,rgt))
        if len(path)>1:b.ribbon(path,rs.choice((0,0,0,1,3,3,2)))
    b.finish()
    for x in (-.016,.016):
        line('pressed flute','steel',[p for p in (face(x*(1+k*.043),.034-k*.006) for k in range(11)) if p is not None],.0015,parent=g)
    for side in (0,10):
        line('shovel edge','steel',[verts[k*11+side] for k in range(1,7)],.0012,parent=g)

def iron_repair(g,length):
    # A riveted phenolic grip with a nick in the lacquer. One half is still
    # held by the old brass pins. Two turns of wire keep the other one in place.
    for sign in (-1,1):
        x=.018*sign
        u=length*.34
        pts=[(x,.0,-.024),(x*.77,0,-.049),(x*.43,0,-u+.027)]
        line('tong sleeve','burn' if sign<0 else 'wine',pts,.0081,parent=g)
        for t in (.12,.822):
            v=Vector(pts[0]).lerp(Vector(pts[-1]),t)
            disk('peened pin','brass' if sign>0 else 'shine',v,.0037,.019,g,10,(pi/2,0,0))
        if sign<0:
            for k in range(3):
                hoop('sleeve splice','brass',(x*.803,0,-.043-k*.0045),.0081,.00156,g,n=15)

def stove_and_counter_marks():
    """Carbon from the hob, skimming splashes on the iron plate and wet contact
    marks left in the teak by the wash basins, both kettles and the steamer.
    """
    rs=random.Random(SEED+882)
    flecks=Flakes('hob flakes','pitch carbon ash soot_gloss grease',root)
    x,y,_=base.RANGE_POS
    for j in range(HOB_PATCHES):
        a=rs.uniform(-pi,pi)
        radius=rs.uniform(.249,.291)
        for i in range(15):
            t=rs.gauss(a,.043)
            d=radius+rs.uniform(-.011,.029)
            r=rs.uniform(.0011,.0062)
            pos=Vector((x+cos(t)*d,y+sin(t)*d,base.RANGE_Z-.02176))
            flecks.spot(pos,Vector((r,0,0)),Vector((0,r*.72,0)),Vector((0,0,.00076)),
                rs.choice((0,0,1,1,2,3,4)),rs,.39,n=7)
    for j in range(14):
        a=rs.uniform(-pi,pi)
        path=[]
        for k in range(14):
            t=a+.015*k
            rr=.224+.007*sin(3*t)
            w=.002+.007*rs.random()*sin(pi*k/14)
            path.append([(x+d*cos(t),y+d*sin(t),base.RANGE_Z+.00035) for d in (rr-w,rr+w)])
        flecks.ribbon(path,rs.choice((0,0,1,3,4)))
    flecks.finish(False)
    stains=Flakes('kettle marks','damp oak grease pitch',root)
    rings=[(a,b,.117*scale) for a,b,m,yaw,scale in KETTLES]
    rings.extend((a,b,r*.733) for a,b,r,m in BASINS)
    rings.append((*base.STEAMER_POS[:2],.197))
    for x,y,r in rings:
        for j in range(7):
            a=rs.uniform(-pi,pi)
            shift=rs.uniform(-.009,.015)
            path=[]
            for k in range(17):
                t=a+.039*k
                rr=r+shift+.002*sin(t*5)
                w=.0013+rs.uniform(.001,.008)*sin(pi*k/16)
                path.append([(x+d*cos(t),y+d*sin(t),COUNTER+.00026+.000018*j) for d in (rr-w,rr+w)])
            stains.ribbon(path,rs.choice((0,0,0,1,2)))
        for i in range(16):
            t=rs.random()*tau
            d=r+rs.uniform(.015,.04)
            u=rs.uniform(.0007,.004)
            pt=Vector((x+d*cos(t),y+d*sin(t),COUNTER+.00022))
            stains.spot(pt,Vector((u,0,0)),Vector((0,u*1.23,0)),Vector((0,0,.0005)),0,rs,n=8)
    stains.finish()

def drying_peppers():
    """A short end of kitchen braid on the forward nail of the upper shelf.
    Leave the free air over the pot to the plume."""
    rs=random.Random(SEED+843)
    box('nail strap','iron',(-1.37,1.034,1.95),(.116,.016,.041),.004,(0,.027,0))
    for x in (-1.414,-1.332):
        disk('strap screw','steel',(x,1.023,1.95),.006,.007,n=9,rot=(pi/2,0,0))
    line('bent peg','iron',[(-1.331,1.034,1.953),(-1.257,1.011,1.95),
        (-1.261,.827,1.936),(-1.24,.813,1.934),(-1.225,.796,1.941),
        (-1.222,.792,1.962)],.0054)
    g=group('drying spices',(-1.24,.813,1.935))
    for i in range(2):
        line('hemp loop','twine' if i==0 else 'straw',[(.007,.001,-.117),(.012,.003,-.043),
            (.009,.007,.002),(.002,.003,.008),(-.008,-.009,.004),(-.01,-.008,-.034),
            (-.002+i*.007,0,-.122)],.0022,parent=g)
    for j in range(3):
        line('plait','husk' if j==1 else 'reed',
             [(.005*sin(k*1.19+j*2),.005*cos(k*1.19+j*2),-.098-.008*k) for k in range(36)],.0041,parent=g)
    for j in range(3):
        a=-1.19+2.37*j
        pos=(.026*cos(a),.023*sin(a),-.181-.027*j)
        line('fresh knot','straw',[(0,0,-.108),(.021*cos(a),.013*sin(a),-.139-.022*j),pos],.0045,parent=g)
        bulb(g,pos,.92+.06*j,a,j+2,rs)
    for j in range(9):
        a=.43+2.396*j
        z=-.257-.013*j
        d=.026+.007*sin(j)
        p=(d*cos(a),d*sin(a),z)
        line('pepper tie','straw',[(0,0,z+.045),(.53*p[0],.41*p[1],z+.024),p],.002,parent=g)
        chili(g,p,a,j,rs)
    for k in range(11):
        a=k*2.4
        line('bent straw',('paper','reed','straw')[k%3],[(0,0,-.117),(.013*cos(a),.013*sin(a),-.093),
             (.028*cos(a+.35),.021*sin(a+.35),rs.uniform(-.081,-.047))],.0014,parent=g)
    for i in range(5):
        hoop('crimson knot','red' if i!=3 else 'wine',(0,0,-.099-i*.004),.013,.0024,g)
    for f in range(-8,135,3):
        a=tau*f/28.3
        g.rotation_euler=(.023*cos(a-.7),.059*sin(a+.44)+.014*sin(a*.51),
                          -.27+.59*sin(.052*f-1.2)+.1*cos(.131*f))
        g.keyframe_insert('rotation_euler',frame=f)

def spoon_pair():
    """Two serving spoons hooked through their handles on a bit of soft wire.
    Pressed concave bowl and curved stem. Blue chipped enamel over steel."""
    g=group('wash pair',(-.695,.981,2.29))
    line('makeshift hook','steel',[(0,.021,.001),(0,.014,.015),(0,.003,.021),
        (0,-.015,.014),(0,-.021,-.005),(.002,-.027,-.064),(.007,-.043,-.076),
        (.013,-.058,-.076),(.013,-.067,-.061)],.00335,parent=g)
    for j in (0,1):
        finish='milk' if j==1 else 'brass'
        edging='blue' if j else 'shine'
        lg=.104 if j==1 else .205
        r=.031 if j else .037
        spoon=group('hung spoon',(.012 if j else .003,-.055 if j else -.036,-.078),
                    (-.136 if j else .084,-.184 if j else .021,.23 if j else -.71),g)
        hoop('worn eye',edging,(0,0,-.009),.009,.0028,spoon,18,'xz',.927,1.66)
        # A flared, arched strip of handle ending on the back of the bowl.
        v,f=[],[]
        for k in range(13):
            t=k/12
            w=.007+.005*exp(-((t-.06)/.16)**2)+.004*t**5
            for i in range(5):
                u=i/2-1
                v.append((u*w,.013*t*t+.003*u*u,-.015-t*(lg-.015)))
                n=len(v)-1
                if k*i:f.append((n-6,n-1,n,n-5))
        ob=s._mesh(P+'enamel stem',v,f,M[finish],parent=spoon,col=col,smooth=True)
        ob.modifiers.new('draw','SOLIDIFY').thickness=.003
        s._bevel(ob,.001)
        for i in (0,4):
            line('chipped edge',edging,[v[k*5+i] for k in range(12)],.0014,parent=spoon)
        p=group('pressed spoon',(0,.003,-lg-r*.94),(1.42 if j else 1.63,0,0),spoon)
        p.scale=(1,1.356 if j else 1.12,1)
        turn('bowl of spoon',finish+' '+edging,ZERO,[(0,-r*.59),(.49*r,-r*.524),(.77*r,-.38*r),
             (.955*r,-.174*r,1),(1.031*r,0,1),(.998*r,.053*r,1),(.91*r,-.034*r),
             (.79*r,-.224*r),(.55*r,-.37*r),(.263*r,-.452*r),(0,-r*.476)],22,p,dent=.018)
        if j:
            for u in (-1,1):
                line('hand painted stem','blue',[(0,-.001,-.045),(.004*u,.0002,-.056),
                    (.002*u,.002,-.067),(0,.003,-.071)],.0015,parent=spoon)
            flowers(p)
            hoop('worn edging','iron',(0,0,.0001),r,.0019,p,plane='xy',frac=.18,start=3.2)
        else:
            for u in (-1,1):
                disk('stud','brass',(.005*u,.009,-.163),.003,.009,spoon,9,(pi/2,0,0))
        for f in range(-12,140,3):
            a=tau*f/(21.2 if j else 25.4)+1.71*j
            spoon.rotation_euler.y=(-.184 if j else .021)+.056*sin(a)
            spoon.rotation_euler.z=(.23 if j else -.71)+.36*cos(a*.31+j)
            spoon.keyframe_insert('rotation_euler',frame=f)
    craft.sway(g,index=1,amplitude=.115,frames_per_swing=13,seed=171)

def steam_wear():
    # The front right edges of the nested steamers show beneath the hanging lid.
    g=bpy.data.objects[P+'tiers_stack']
    for j,a in enumerate((-1.214,-1.471,-1.342)):
        z=.09*j
        def seam(d,t,h):
            return d*cos(a+t),d*sin(a+t),z+h
        for k in range(2):
            t=.046*k
            line('overlap seam','burn' if not k else 'reed',[seam(.195,t,h) for h in (.009,.037,.072,.081)],.0019,parent=g)
        for k in range(4):
            h=.024+.012*k
            line('split cane stitch','paper' if k!=1 else 'reed',
                 [seam(d,t,h+t*.032) for d,t in ((.191,-.068),(.196,-.047),(.197,.019),(.196,.086),(.192,.106))],
                 .0023,parent=g)
        for k in range(7):
            h=.016+.01*k
            width=.327+.109*cos(k*2+j)
            line('cane grain','burn' if k in (1,5) else 'husk',
                 [seam(.19412,-.32+t*width/11,h+.00084*sin(.68*t+k)) for t in range(12)],.00083,parent=g)
        if j==2:
            line('lifted splinter','reed',[seam(.194,.029,.018),seam(.202,.082,.027),
                seam(.211,.13,.043),seam(.214,.157,.048)],.00167,parent=g)

def tinsmith(wall):
    """A hammered piece of sheet metal over a split in the pot.
    Follow the actual vessel, with a bead of solder wider on the low side."""
    rs=random.Random(SEED+319)
    a0,z0=-1.821,.206
    def pt(x,y,h):
        return wall.pt(a0+(x-.147*y)/.221,z0+y+.147*x,h)
    g=wall.pot
    outline=[(-.037,-.019),(-.022,-.020),(-.005,-.021),(.018,-.019),
             (.035,-.016),(.041,-.010),(.042,.007),(.038,.014),(.025,.018),
             (.011,.017),(-.009,.02),(-.032,.023),(-.041,.017),(-.042,.003),(-.041,-.012)]
    edge=[]
    for i,(x,y) in enumerate(outline):
        u,v=outline[(i+1)%len(outline)]
        for j in range(3):
            t=j/3
            edge.append((x+(u-x)*t+rs.uniform(-.00057,.00057),y+(v-y)*t+rs.uniform(-.00052,.00052)))
    b=Flakes('tin mend','scald scuff shine soot_gloss iron',g)
    n=len(edge)
    # Raised edge with a narrow, uneven pressure ridge inside it.
    for j,(k,d,slot) in enumerate(((1.083,.00016,3),(1,.00095,4),(.98,.0021,1),
            (.913,.0022,0),(.86,.00193,0),(.77,.0024,0),(.52,.0026,0),(.23,.0028,0))):
        for i,(x,y) in enumerate(edge):
            b.v.append(pt(x*k,y*k,d+rs.uniform(-.00019,.00019)))
            if j:
                m=j*n+i
                nxt=j*n+(i+1)%n
                b.face(slot,m-n,nxt-n,nxt,m)
    c=len(b.v)
    b.v.append(pt(0,0,.0028))
    for k in range(n):
        b.face(0,c-n+k,c-n+(k+1)%n,c)
    b.finish()
    # Encircling uneven solder. Hot carbon bloom at the joins.
    for start,end,mat in ((1,11,'steel'),(10,19,'scuff'),(21,34,'steel'),(35,46,'soot_gloss')):
        line('solder bead',mat,[pt(x,y,.00094) for x,y in (edge[i%n] for i in range(start,end))],
             .00154,parent=g)
    peens=[(-.031,-.009),(-.030,.012),(.031,.006),(.022,-.009)]
    marks=Flakes('riveting wear','soot_gloss oxide scuff steel pitch scald',g)
    for i,(x,y) in enumerate(peens):
        a=a0+(x-.147*y)/.221
        axis=Vector((cos(a),sin(a),.012))
        rot=axis.to_track_quat('Z','Y').to_euler()
        disk('riveted washer','iron',pt(x,y,.00251),.0064,.0016,g,14,rot)
        r=rs.uniform(.0035,.0049)
        turn('buffed peen','brass' if i==1 else 'shine',pt(x,y,.0028),
             [(0,0),(r,0),(r,.0017),(.83*r,.003),(.38*r,.004),(0,.00412)],12,g,rot,dent=.09)
        for k in range(14):
            t=rs.random()*tau
            d=rs.uniform(.0047,.012)
            x1,y1=x+d*cos(t),y+d*sin(t)
            size=rs.uniform(.00075,.0024)
            marks.spot(pt(x1,y1,.00231),Vector((-sin(a),cos(a),0))*size,Vector((0,0,size*.78)),
                       axis*.0003,rs.choice((0,1,2,3,3,4)),rs,n=6)
    for i in range(28):
        x,y=rs.choice(edge)
        x*=rs.uniform(1.07,1.49)
        y*=rs.uniform(1.12,1.68)
        a=a0+(x-.147*y)/.221
        for j in range(3):
            size=rs.uniform(.00084,.0035)
            marks.spot(pt(x+rs.gauss(0,.0039),y+rs.gauss(0,.0039),.00037),
                Vector((-sin(a),cos(a),0))*size,Vector((0,0,size*.73)),Vector((cos(a),sin(a),0))*.00031,
                rs.choice((0,2,3,3,4,5)),rs,n=6)
    marks.finish(False)
    for k in range(4):
        line('file mark','scuff' if k!=1 else 'soot_gloss',
            [pt(.002*i-.014-.004*k,.001+k*.0019+.0012*i,.00286) for i in range(7+k)],.00052,parent=g)

def hot_wall(wall):
    # Water-scale at the boil line. Only a little of the turned metal between
    # the handles has stayed bright after wiping with a coarse pad.
    rs=random.Random(SEED+4291)
    b=Flakes('heat stain','scald scuff steel soot_gloss pitch oxide crust',wall.pot)
    for j in range(21):
        a=rs.uniform(-2.86,-.33)
        length=rs.uniform(.12,.42)
        z=rs.uniform(.124,.359)
        dh=rs.uniform(-.033,.028)
        for l in range(rs.randint(2,5)):
            z0=z+rs.uniform(-.007,.007)
            depth=rs.uniform(.00052,.00218)
            start=rs.uniform(-.056,.074)
            path=[]
            for k in range(14):
                t=k/13
                w=depth*(1.09-abs(2*t-1)**1.31)*rs.uniform(.51,1.12)
                zz=z0+dh*(t-.5)+.004*sin(t*4.8+j)+rs.uniform(-.00063,.00063)
                theta=a+length*(t-.5)+start
                path.append((wall.pt(theta,zz+w,.00023),wall.pt(theta,zz-w,.00023)))
            b.ribbon(path,rs.choice((0,1,0,2,3,2)))
    for j in range(14):
        a=rs.uniform(-2.77,-.45)
        z=rs.uniform(.109,.173) if j<7 else rs.uniform(.31,.368)
        for i in range(16):
            r=rs.uniform(.00056,.00298)
            t=a+rs.gauss(0,.042)
            surface_spot(b,wall,t,z+rs.gauss(0,.0067),r*1.33,r*.83,
                         rs.choice((0,3,4,5,3,4,6)) if j<7 else rs.choice((6,1,0,2,3)),rs)
    b.finish(False)

def scorch_grips(g,h,shovel):
    # A salvaged binding on the split turner and thumb wear on the ladle.
    # A few loops have slipped out of the original groove.
    rs=random.Random(SEED+227+shovel)
    for dx in range(11 if shovel else 3):
        z=-.055-dx*.0041 if shovel else -.16-dx*.0053
        def wrap(a):
            r=(.0179-.00018*dx if shovel else .0146)+.00073*cos(3*a+.31*dx)
            return r*cos(a),r*sin(a),z+.0027*sin(a+.42*dx)+.00089*cos(2*a)
        m=('twine' if dx not in (2,3,8) else 'wine') if shovel else 'burn'
        line('twisted grip',m,[wrap(tau*k/22) for k in range(22)],.00243 if shovel else .00182,True,g)
    if shovel:
        line('split binding','twine',[(-.013,-.008,-.05),(-.012,-.015,-.069),(.001,-.019,-.093),
              (.015,-.021,-.096),(.026,-.017,-.088),(.023,-.017,-.081),(.012,-.019,-.094),
              (.031,-.021,-.105),(.035,-.022,-.118)],.00237,parent=g)
        for i in range(5):
            line('unravelled','paper' if i%2 else 'twine',[(.034,-.022,-.116),(.035+.002*i,-.024,-.12),
                (.038+rs.uniform(-.009,.009),-.024,rs.uniform(-.142,-.123))],.00083,parent=g)
    # Isolated strips of bright heartwood and charred areas on the handle.
    b=Flakes('scorched pear','burn pitch husk oxide carbon pear',g)
    for j in range(5):
        a=-1.36+rs.uniform(-1.21,1.06)
        z=rs.choice((.086,.75,.19)) if not shovel else rs.choice((.15,.24,.41))
        for _ in range(6):
            t=z+rs.gauss(0,.036)
            theta=a+rs.gauss(0,.21)
            d=.015 if t<.12 else .0142 if t<.35 else .01386 if t<.59 else .0167
            n=Vector((cos(theta),sin(theta),0))
            v=n*d+Vector((0,0,-.027-h*(1-t)))
            b.spot(v,Vector((-n.y,n.x,0))*rs.uniform(.001,.004),Vector((0,0,rs.uniform(.001,.0061))),
                   n*.00057,rs.choice((0,0,1,2,3,4,5)),rs,.4,7)
    b.finish(False)

def ladle_wear(g,p,ob,r):
    from mathutils.bvhtree import BVHTree
    # Run a shallow score around the inside edge, then polish only short
    # arcs where the ladle has been rested on the stockpot's rolled lip.
    me=ob.data
    tree=BVHTree.FromPolygons([v.co.copy() for v in me.vertices],[f.vertices[:] for f in me.polygons])
    def face(a,q):
        x,y=cos(a)*q*r,sin(a)*q*r
        v=tree.ray_cast(Vector((x,y,.013)),Vector((0,0,-1)),.095)[0]
        return v+Vector((0,0,.00043)) if v is not None else Vector((x,y,0))
    rs=random.Random(SEED+1342)
    for rad,m,w in ((.865,'scald',.00124),(.844,'shine',.00117),(.743,'scuff',.00093)):
        line('swaged edge',m,[face(tau*i/52,rad) for i in range(52)],w,True,p)
    for k in range(16):
        t=rs.random()*tau
        q=rs.uniform(.53,.93)
        length=rs.uniform(.14,.84)
        line('thin spots',('grease','steel','shine','soot_gloss','scald')[k%5],
             [face(t+i*length/12,q+.012*sin(i*.44)) for i in range(13)],.00088,parent=p)
    for k in range(21):
        t=rs.gauss(-1.52,.33)
        q=rs.uniform(.46,.925)
        line('oily catch',('bead','oil','grease','bead','scuff')[k%5],
             [face(t+.018*sin(1.1*i+k),q-.017*i) for i in range(3)],.00171 if k%3 else .00111,parent=p)
    for k in range(5):
        z=-.23-.0046*k
        hoop('repair ferrule','oxide' if k in (1,2) else 'brass',(0,.001,z),.0083,.0024,g)
    # Two bright pins in the lapped neck and an irregular bead of bronze.
    for k in range(2):
        z=-.46+.018*k
        disk('joint pin','brass' if k else 'steel',(0,-.005,z),.0046,.013,g,12,(pi/2,0,0))
    line('weld','brass',[(-.011,-.008,-.478),(-.009,-.008,-.462),(-.01,-.008,-.451),
                         (-.009,-.006,-.443),(-.011,-.003,-.437)],.0015,parent=g)

def fray_repair(g,p,j):
    rs=random.Random(SEED+434+j)
    for i in (0,16):
        line('worn hem','paper' if i else 'towel',[p(i,k) for k in range(23)],.00128,parent=g)
    for i in range(17):
        q=Vector(p(i,22))
        t=rs.uniform(.005,.021)
        a=rs.uniform(-.005,.008)
        line('torn threads',('twine','towel','paper','indigo','rag')[i%5],[q,q+Vector((.002,.001,-t*.34)),
            q+Vector((a,.0012,-t*.71)),q+Vector((a-.002,.003,-t))],.00088,parent=g)
    for k in (6,7):
        line('unbleached thread','towel',[p(i,k) for i in range(17)],.00103,parent=g)
    for i in (2,14):
        for k in range(1,17,2):
            line('rag stitch','burn' if k%5==1 else 'twine',[p(i,k),p(i,k+1)],.00098,parent=g)

def reflected_coals(pot):
    """The rounded heel of the kettle catches slivers of light escaping
    between the iron plate and the pot. Limit this to the visible reflection.
    The same draught drives the coals, lamp and orange reflected light."""
    for slot in (0,1,2):
        m=pot.data.materials[slot]
        m.name=P+'EMIT_coal reflection '+m.name.removeprefix(P+'big_')
        m.cycles.emission_sampling='NONE'
        p=craft.principled(m)
        nt=m.node_tree
        old=set(nt.nodes)
        def op(t,a,b):return craft._math(nt,t,a,b)
        def mul(a,b):return op('MULTIPLY',a,b)
        def add(a,b):return op('ADD',a,b)
        coord=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
        split=nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(coord,split.inputs[0])
        vec=nt.nodes.new('ShaderNodeVectorMath')
        vec.operation='MULTIPLY'
        nt.links.new(coord,vec.inputs[0])
        vec.inputs[1].default_value=(1.,1.,.36)
        soft=craft._noise(nt,9.2,3,coords=vec.outputs[0],dims='4D',rough=.64)
        for f in (-4,128):
            soft.inputs['W'].default_value=.017*f
            soft.inputs['W'].keyframe_insert('default_value',frame=f)
        # Occlusion lines and reflected heat vary gradually along the arc.
        width=add(.124,mul(.139,soft.outputs['Fac']))
        z=split.outputs['Z']
        falloff=craft._math(nt,'SUBTRACT',1,op('DIVIDE',z,width),True)
        mottling=craft._math(nt,'MULTIPLY',add(soft.outputs['Fac'],-.304),3.64,True)
        strength=mul(mul(falloff,falloff),mottling)
        paths=nt.nodes.new('ShaderNodeLightPath')
        visible=op('MAXIMUM',paths.outputs['Is Camera Ray'],paths.outputs['Is Glossy Ray'])
        flick=nt.nodes.new('ShaderNodeValue')
        for f in range(-6,132):
            flick.outputs[0].default_value=.11*draught(f)
            flick.outputs[0].keyframe_insert('default_value',frame=f)
        nt.links.new(mul(mul(visible,strength),flick.outputs[0]),p.inputs['Emission Strength'])
        temp=nt.nodes.new('ShaderNodeBlackbody')
        temp.inputs[0].default_value=s.KELVIN['coal']
        nt.links.new(temp.outputs[0],p.inputs['Emission Color'])
        for k,n in enumerate(n for n in nt.nodes if n not in old):
            n.location=(-2120+230*(k%10),-3920-512*(k//10))

def draught(f):
    # A quick shiver riding on much slower pulses, never a metronomic strobe.
    return 1+.079*sin(.311*f+.34)+.056*cos(.077*f)+.117*sin(f*1.673+.94*sin(.85*f))+.049*sin(2.061*f+1.33)

def loose_cinders(pot,coal):
    # Gaps around the seating ring. Narrow flashes of hot ash escape during
    # the draught. The low ones vanish behind the serving ledge.
    rs=random.Random(SEED+930)
    M['ember']=coal
    for j,(theta,start) in enumerate(((-.49,6),(-1.29,22),(-1.37,24),(-2.57,54),(-.78,72),(-.8,76),(-2.12,103))):
        def at(t,r,z):
            return r*cos(t),r*sin(t),z
        a=theta
        for k,m in enumerate(('pitch','ember')):
            line('fire slit',m,[at(a+(i-5)*.013,.224,.0018+.00078*k) for i in range(11)],
                 .0025 if k==0 else .00127,parent=pot)
        ember=turn('red ash','ember carbon',ZERO,[(0,-.0036),(.00165,-.0008,1),
                    (.00148,.0017),(.00086,.0023),(0,.0034)],6,pot,dent=.23)
        duration=rs.randint(12,18)
        drift=rs.uniform(.03,.074)
        height=rs.uniform(.174,.275)
        for f in range(-1,duration+2):
            t=max(0,min(1,f/duration))
            size=.001 if t==0 or t==1 else min(.92,(1-t)*1.91)
            ember.scale=(size,size*.87,size*(1.25+.55*sin(8*t+j)))
            ember.location=at(a+drift*(2.4*t+.47*sin(12*t+j)),.223+t*(.016+drift+.019*cos(14*t+j)),height*(1.64*t-.64*t*t))
            ember.rotation_euler=(.43*sin(t*14+j),.57*cos(t*12-j),t*15)
            for path in ('location','scale','rotation_euler'):
                ember.keyframe_insert(path,frame=start+f)

def lower_shelf():
    """Only this little corner of the low shelf and the back post of the
    rack enter S3. The coal grate is three metres away and faces east."""
    rs=random.Random(SEED+216)
    z=base.RACK_POS[2]+.178
    # Broken wet rings beneath the spare tin and the wicker foot.
    spill=Flakes('shelf scorch','pitch damp soot_gloss burn oxide',root)
    for i,(x,y,r) in enumerate(((-.951,3.47,.047),(-.986,3.252,.086),(-.966,3.381,.054),
                               (-.962,3.563,.039),(-.947,3.159,.048))):
        for j in range(3):
            path=[]
            a=rs.uniform(-2.5,-.78)
            for k in range(26):
                t=a+k*.162
                d=r+.0019*sin(5*t)+rs.uniform(-.001,.001)
                w=rs.uniform(.001,.005)*(.41+.59*sin(k*pi/25))
                path.append([(x+q*cos(t),y+q*sin(t),z+.00032+.00001*(3*i+j)) for q in (d-w,d+w)])
            spill.ribbon(path,rs.choice((0,1,1,2,3)))
        for k in range(12):
            t=rs.uniform(-2.32,1.88)
            p=Vector((x+cos(t)*r,y+sin(t)*r,z+.00038))
            size=rs.uniform(.0013,.005)
            spill.spot(p,Vector((size,0,0)),Vector((0,size*rs.uniform(.68,1.74),0)),Vector((0,0,.00063)),rs.choice((0,1,3,4)),rs,n=6)
    spill.finish(False)
    # Bent end of a discarded storage tin. Rolling bead pinned by a wedge.
    g=group('fallen tin',(-.946,3.435,z+.035),(-pi*.5,0,.202))
    turn('nicked tin','wine iron oxide steel',ZERO,[(0,.001,1),(.024,.001,1),(.026,.002,1),
        (.03,.003,2),(.032,-.001,1),(.035,-.001,3),(.036,.002,2),(.034,.005),
        (.034,.079,1),(.036,.082,2),(.036,.088,1),(.03,.088,1),(0,.088)],28,g,dent=.041)
    for r in (.021,.024):
        hoop('pressed circle','iron' if r<.023 else 'steel',(0,0,.00091),r,.00115,g,n=26)
    for h in (.011,.014,.067):
        hoop('caddy stripes','brass' if h==.011 else 'scald',(0,0,h),.034,.00132,g,n=22)
    box('chock','burn',(-.909,3.462,z+.005),(.018,.076,.011),.002,(0,.056,.386))
    for i in range(2):
        x=-.932-.004*i
        line('reed shreds','husk' if i else 'burn',[(x-.021,3.41,z+.001),(x,3.35,z+.0018),
             (x+.007,3.333,z+.0019),(x+.009,3.318,z+.005)],.0014)
    # The wire splice bites into a strip of old packing cloth. A few strands
    # have worked loose, weighted by a wet knot at the bottom.
    x,y=base.RACK_POS[0]+.437,base.RACK_POS[1]+1.23
    box('iron splint','iron',(x+.026,y,.377),(.006,.042,.159),.002,(.061,0,.014))
    box('padding','burn',(x+.002,y-.026,.39),(.047,.005,.075),.002,(.014,.174,0))
    for k in range(2):
        z1=.375+k*.02
        line('wire tie','oxide' if not k else 'brass',
             [(x+u,y+v,z1+.0027*sin(j*1.57+k)) for j,(u,v) in enumerate(
             ((-.024,-.027),(.021,-.031),(.03,-.023),(.031,.023),(.018,.026),(-.024,.024),(-.027,-.021)))],
             .0018,True)
    line('twisted ends','scald',[(x+.027,y-.023,.387),(x+.035,y-.036,.382),
         (x+.029,y-.043,.372),(x+.024,y-.042,.375),(x+.024,y-.036,.386),
         (x+.038,y-.031,.392),(x+.046,y-.038,.392)],.00242)
    g=group('untwisted jute',(x+.03,y-.042,.382))
    for i in range(3):
        line('packing string','straw' if i==1 else 'husk',[(.005*cos(i*1.3+t*.47)+.009*sin(t*.24),
             .003*cos(t*.39+i)-.012*sin(t*.16),-.006*t) for t in range(20)],.00183,parent=g)
    hoop('round knot','burn',(-.008,-.002,-.11),.006,.003,g,n=14)
    for i in range(13):
        line('ragged string','reed' if i%3 else 'straw',[(-.009,-.003,-.11),(-.009+.004*cos(i),-.006,-.122),
             (-.011+.006*sin(i),-.008,-.129),(-.011+rs.uniform(-.012,.013),-.008+rs.uniform(-.008,.008),rs.uniform(-.154,-.131))],.00093,parent=g)
    for f in range(-12,139,4):
        g.rotation_euler=(.024*sin(.294*f),-.071+.097*sin(.193*f)+.035*sin(.084*f),.27*sin(.122*f))
        g.keyframe_insert('rotation_euler',frame=f)
    # Ground grime on the rack's own iron, oily patches on old wood.
    craft.grime(bpy.data.materials[P+'rack_brackets'],amount=.65,height=.32)
    craft.wet(bpy.data.materials[P+'rack_dark teak'],puddles=.30)

def drift_tools(g,i):
    # The upper pivot engages one side of the eye. Heavier grips settle
    # askew. A breeze turns the blade independently of the pendulum.
    for f in range(-9,133,3):
        a=tau*f/(31.4 if i==5 else 25.1)
        if i==5:
            g.rotation_euler=(-.079+.036*cos(a),.128+.048*sin(a-.5)*exp(-.006*f),
                              .65+.46*cos(.072*f+1.6)+.084*sin(a+.34))
        else:
            g.rotation_euler=(.141+.034*sin(a),.007+.059*cos(a-.39)*exp(-.009*f),
                              .28+.38*sin(.092*f)+.127*cos(a))
        g.keyframe_insert('rotation_euler',frame=f)

def mist_beads(wall,j,a,phase,h,frame):
    # Wet track remains a moment after the leading drop has passed. Use a
    # fixed number of vertices under motion blur, and key the bevel length.
    path=[]
    for i in range(55):
        t=i/54
        theta=a+.005*cos(31*t+phase)+.007*sin(14*t)
        path.append(wall.pt(theta,.384-h*t,.00072))
    ob=line('wet trail '+str(j),'bead',path,.00158,parent=wall.pot)
    data=ob.data
    data.bevel_factor_mapping_start='SPLINE'
    data.bevel_factor_mapping_end='SPLINE'
    for t in range(-15,216,3):
        u=min(max((t-frame)/74,0),1)
        q=max(0,min(1,(t-frame-28)/76))
        data.bevel_factor_end=min(1,max(0,.45*u+.55*u**2-.024*sin(13*(.45*u+.55*u**2))))
        data.bevel_factor_start=min(data.bevel_factor_end,q*q)
        data.keyframe_insert('bevel_factor_start',frame=t)
        data.keyframe_insert('bevel_factor_end',frame=t)

def simmer_ticks():
    # The stock is below the camera sightline. A few larger bubbles throw
    # tiny droplets up through the mouth, clearing the lip for 2-4 frames.
    x,y,z0=base.POT_POS
    rs=random.Random(SEED+61)
    for j,(f,a,r) in enumerate(((9,-2.83,.17),(36,-1.41,.152),(57,-.69,.184),(83,-1.92,.164),(109,-.79,.142))):
        x1,y1=x+r*cos(a),y+r*sin(a)
        b=turn('breaking bubble','oil bead',(x1,y1,base.STOCK_Z-.0005),[(0,-.002),(.009,0,1),
             (.008,.004,1),(.005,.006),(0,.007)],12)
        for frame,q in ((f-9,.001),(f-4,.5),(f-1,1),(f,.004),(f+1,.001)):
            b.scale=(q,)*3
            b.keyframe_insert('scale',frame=frame)
        for i in range(3):
            speed=rs.uniform(1.3,1.45)-.091*i
            angle=rs.uniform(-pi,pi)
            lateral=rs.uniform(.045,.096)
            radius=rs.uniform(.00156,.00296)
            ob=turn('jet drop','bead' if i!=2 else 'oil',ZERO,[(0,-radius),(.84*radius,-.5*radius),
                (radius,0),(.81*radius,.63*radius),(0,radius)],8)
            for k in range(-1,10):
                t=(k-.16*i)/24
                z=t*speed-4.905*t*t
                ob.location=(x1+lateral*t*cos(angle),y1+lateral*t*sin(angle),base.STOCK_Z+z)
                ob.scale=(.001,)*3 if z<=0 else (1,1,1+.41*abs(speed-9.81*t))
                ob.keyframe_insert('scale',frame=f+k)
                ob.keyframe_insert('location',frame=f+k)

def steeping_bag():
    # An old cloth bag hung up to drain, with the lower half darkened
    # by the liquor. Keep it well behind the moving ladle.
    x,y,z=-1.127,1.436,1.892
    box('peg base','iron',(-1.282,y,1.95),(.014,.068,.039),.003)
    for f in (-1,1):
        disk('peg nail','oxide',(-1.272,y+f*.021,1.95),.005,.006,n=8,rot=(0,pi/2,0))
    line('bent drying hook','iron',[(-1.277,y,1.949),(x-.026,y,1.94),(x-.009,y,1.933),
            (x-.014,y,1.906),(x-.007,y,z),(x+.008,y,z),(x+.017,y,z+.019)],.0042)
    g=group('stock spice bag',(x,y,z))
    for k in (-1,1):
        line('cotton tape','twine' if k==-1 else 'reed',[(0,k*.006,.006),(.002*k,.008*k,-.021),
            (.004*k,.005*k,-.151),(.006*k,.006*k,-.263),(.003*k,.004*k,-.321)],.00204,parent=g)
    line('sling','twine',[(0,-.006,.006),(0,.001,.009),(0,.006,.006)],.00215,parent=g)
    def warp(r,z,a,i):
        q=sin(6*a+19*z)+.31*cos(11*a+9*z)
        t=min(1,max(0,(z+.11)*9))
        w=(.11+.16*t)*q+.067*cos(3*a+z*9)+.024*sin(14*a+23*z)
        return r*(1+w),z+.0019*q+.005*sin(2*a+6*z)+.0037*cos(a+.41)
    s._turn(P+'steeped cotton',[(0,-.12,2),(.013,-.122,2),(.03,-.113,2),
         (.042,-.097,2),(.044,-.088,2),(.043,-.081,1),(.043,-.075,1),(.044,-.068,1),
         (.042,-.062,1),(.04,-.057),(.036,-.047),(.031,-.034),(.023,-.021),
         (.013,-.009),(.011,0),(.0125,.008),(.025,.026),(.028,.036,1),
         (.024,.034,1),(.009,.009,1),(0,.008)], [M['rag'],M['sack'],M['stewed']],
         (0,0,-.329),(.045,-.083,0),g,N=39,warp=warp)
    for i in range(6):
        hoop('drawstring','wine' if i in (0,4) else 'red',(0,0,-.321-.0033*i),.0138,.00194,g)
    line('tied bow','reed',[(-.011,-.003,-.326),(-.025,-.012,-.315),(-.03,-.008,-.309),
            (-.019,-.003,-.309),(-.012,-.005,-.323),(-.03,-.018,-.341),(-.037,-.019,-.372)],.00187,parent=g)
    for i in range(9):
        a=tau*i/9
        line('worn gather','straw' if i%2 else 'rag',[(.021*cos(a),.02*sin(a),-.306),
              (.024*cos(a),.026*sin(a),-.297),(.03*cos(a+.1),.029*sin(a+.1),-.287+.006*cos(i))],.00103,parent=g)
    for f in range(-9,132,3):
        a=tau*f/30.87
        g.rotation_euler=(.031*cos(a),.047*sin(a+.58)+.011*sin(a*.41),.27*cos(.07*f+.34))
        g.keyframe_insert('rotation_euler',frame=f)

def flowers(owner):
    # Broken, cobalt brush design inside the enamel spoon.
    def point(x,y):
        d=sqrt(x*x+y*y)/.031
        h=-.0142+.0121*d*d+.0043*d**4
        return (x,y,h)
    line('ink stem','blue',[point(.003*sin(i*.45)+.001*i-.009,.0023*i-.016) for i in range(13)],.00116,parent=owner)
    for j,(x,y) in enumerate(((-.004,-.011),(-.003,-.005),(-.002,.001),(-.003,.005))):
        d=.006 if j%2 else -.008
        line('leaves','blue',[point(x,y),point(x+.33*d,y+.004),point(x+d,y+.007),
                    point(x+.48*d,y+.002),point(x,y)],.00143,parent=owner)
    for i in range(5):
        a=tau*i/5
        x,y=.004*cos(a)+.002,.004*sin(a)+.013
        line('plum bloom','red',[point(x,y),point(x+.001,y+.002),point(x+.002,y+.001)],.0019,parent=owner)

def lid_edits(g,r):
    # Fastener, remainder of old split binding and frayed end on the lid.
    for k in range(4):
        dx=.016+.0042*k
        hoop('charred ring','pitch' if not k else 'burn',(dx,0,r+.029),.01634,.0021,g,n=19,plane='yz')
    line('end hitch','twine',[(.029,0,r+.045),(.031,.012,r+.042),(.015,.005,r+.047),
        (.02,-.011,r+.044),(.041,-.024,r+.041),(.039,-.042,r+.039),(.029,-.057,r+.034)],.0018,parent=g)
    line('second hitch','husk',[(.026,0,r+.042),(.033,-.009,r+.046),(.03,-.029,r+.048),
         (.028,-.045,r+.035)],.0018,parent=g)
    for k in range(5):
        line('fray','twine' if k%2 else 'straw',[(.029,-.057,r+.034),(.026+.002*k,-.063,r+.036),
             (.017+.004*k,-.07-.005*cos(k),r+.036)],.00091,parent=g)
