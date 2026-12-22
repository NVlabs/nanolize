"""Last Reel / HALL.  Metres.  +Y from the operating box to the screen.
S4 looks down into the front seats. S6 looks back at the plaster above them.
PORT supplies the middle of the rear wall. PRINT supplies the screen and its
return light. The two open travellers stir very slightly in the draught.
"""
from math import sin, cos, pi, sqrt, exp
from random import Random
import bpy
import base as b
import craft

SEED = 19781047

# Screen end. Side numbers follow the sign of x. The two bundles are unequal.
PLEATS = {-1:8, 1:7}
RETURNS = {-1:(1,5), 1:(2,)}
SIDE_SEGMENTS = 15
VALANCE_FOLDS, VALANCE_SEGMENTS = 37, 11


# Row 0 is nearest the booth. Seat indices run from -x to +x in each bank.
# Rows from FINE_ROW onward can appear through the centre port in S4.
ROW_COUNT = 17
FINE_ROW = 8
SEAT_VARIANTS = 23
ROW_START, ROW_END = 1.45, 17.94
CHAIR_PITCH = .553
CENTRE_COUNT, WING_COUNT = 12, 3
AISLE_W = 1.06
AISLE = CHAIR_PITCH * CENTRE_COUNT / 2 + AISLE_W / 2


# Acoustic bays are separated by the three transverse beams.
BEAMS = (5.7, 12.35, 18.68)
BAYS = 6
FRIEZE_PANELS = 13
BOARD_ROWS = (9,11,10,9)
RETURNS_AIR = {(1,5,4),(2,5,7)}
LOUVRES = 14


# (wing, row, glow). Seat adjustments below refer to the middle bank.
GUIDES = ((-1, 9, .078), (1, 9, .061), (-1, 15, .109), (1, 15, .091))
RUBBED = {(15,4),(16,8),(12,6),(1,11),(0,8),(2,9),(8,7),(6,3)}
REPAIRED = {(0,10),(1,5),(2,8),(6,4),(8,8),(10,2),(12,9),(15,7)}
DOWN = {(0,4),(1,7),(1,10),(2,6),(5,6),(6,2),(7,11),(8,0),(8,3),
        (9,7),(11,2),(12,10),(13,3),(14,8),(15,0),(16,9)}
LOOSE = {(13,3),(15,9),(0,9),(2,5),(6,7),(10,4)}
UP = (16,11)
SIDE = (-1, 1)


# Set interfaces are in world metres.
W, TOP, FOOT = b.HALL_HALF, b.HALL_CEIL, b.HALL_FLOOR
SX, SY, SZ = b.SCREEN
HW, HH = b.SCREEN_W / 2, b.SCREEN_H / 2
APRON = FOOT + .81
LANDING = 18.6
SLOPE = 1.51 / (LANDING - ROW_START)
PREFIX = 'HALL_'

def level(y):
    return FOOT + max(0., LANDING-y) * SLOPE

# Surfaces shared across assemblies

def material(label, color, rough=.76, metal=0., spec=.29, glow=0., nap=0.):
    m = bpy.data.materials.new(PREFIX + label)
    m.diffuse_color = (*color, 1)
    p = craft.principled(m)
    p.inputs['Base Color'].default_value = m.diffuse_color
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    p.inputs['Specular IOR Level'].default_value = spec
    if nap:
        p.inputs['Sheen Weight'].default_value = nap
        p.inputs['Sheen Tint'].default_value = (.52, .22, .17, 1)
        p.inputs['Sheen Roughness'].default_value = .57
    if glow:
        p.inputs['Emission Color'].default_value = (1., .44, .16, 1.)
        p.inputs['Emission Strength'].default_value = glow
    return m

def smoky_plaster():
    """Photo relief only at the back of the house, in the S6 focal plane."""
    import assets
    before=set(bpy.data.images)
    mat=assets.pbr(PREFIX+'Lampblack distemper', 'acg_paintedplaster017',
                   mapping='object',axis='y',seed=24,per_object=False,
                   scale_m=4.23,relief_mm=4.6,bump_strength=.81,variation=.25,
                   rotation_deg=-11.2,break_tiling=.81,
                   tint=(.95,1.,.89),value=.145,rough_scale=.53,rough_add=.42)
    craft.principled(mat).inputs['Specular IOR Level'].default_value=.26
    for im in set(bpy.data.images)-before:
        im.name=PREFIX+'paintedplaster017 '+im.name
    return mat

def patina(mat,scale,depth,seed):
    craft.vary(mat,hue=.004,value=.20,rough=.085,scale=scale,seed=seed)
    tree=mat.node_tree
    p=craft.principled(mat)
    bump=tree.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=depth
    bump.inputs['Strength'].default_value=.55
    grain=tree.nodes.new('ShaderNodeTexNoise')
    grain.inputs['Scale'].default_value=65
    grain.inputs['Detail'].default_value=3
    coord=tree.nodes.new('ShaderNodeTexCoord')
    tree.links.new(coord.outputs['Object'],grain.inputs['Vector'])
    tree.links.new(grain.outputs['Fac'],bump.inputs['Height'])
    tree.links.new(bump.outputs[0],p.inputs['Normal'])

def worn_moquette(changed=False):
    """Sheen of a brushed pile, worn flat locally along the top roll."""
    mat=material('Rose stock' if changed else 'Moquette',
                 (.244,.042,.043) if changed else (.191,.027,.041),.71,nap=.32,spec=.28)
    craft.vary(mat,hue=.015,value=.55,rough=.132,scale=8.25,seed=11)
    nt=mat.node_tree
    p=craft.principled(mat)
    p.inputs['Sheen Tint'].default_value=(.76,.35,.294,1.)
    p.inputs['Sheen Roughness'].default_value=.63
    noise=nt.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=109.
    noise.inputs['Detail'].default_value=2.5
    nt.links.new(nt.nodes.new('ShaderNodeNewGeometry').outputs['Position'],noise.inputs['Vector'])
    # The sheen breaks up where the pile has been brushed against its lay.
    pile=nt.nodes.new('ShaderNodeMapRange')
    for i,k in enumerate((.244,.76,.125,.48),1):
        pile.inputs[i].default_value=k
    nt.links.new(noise.outputs['Fac'],pile.inputs[0])
    nt.links.new(pile.outputs[0],p.inputs['Sheen Weight'])
    strength=nt.nodes.new('ShaderNodeAttribute')
    strength.attribute_name='HALL_rub'
    worn=nt.nodes.new('ShaderNodeMath')
    worn.operation='MULTIPLY'
    nt.links.new(strength.outputs['Fac'],worn.inputs[0])
    nt.links.new(noise.outputs['Fac'],worn.inputs[1])
    mix=nt.nodes.new('ShaderNodeMixRGB')
    mix.inputs[2].default_value=(.338,.112,.072,1.)
    nt.links.new(worn.outputs[0],mix.inputs[0])
    nt.links.new(p.inputs['Base Color'].links[0].from_socket,mix.inputs[1])
    nt.links.new(mix.outputs[0],p.inputs['Base Color'])
    # The shine left by hands and hair on the worn tops.
    polish=nt.nodes.new('ShaderNodeMath')
    polish.operation='MULTIPLY_ADD'
    nt.links.new(worn.outputs[0],polish.inputs[0])
    polish.inputs[1].default_value=-.32
    nt.links.new(p.inputs['Roughness'].links[0].from_socket,polish.inputs[2])
    nt.links.new(polish.outputs[0],p.inputs['Roughness'])
    bump=nt.nodes.new('ShaderNodeBump')
    nt.links.new(noise.outputs['Fac'],bump.inputs['Height'])
    bump.inputs['Distance'].default_value=.0026
    bump.inputs['Strength'].default_value=.56
    nt.links.new(bump.outputs['Normal'],p.inputs['Normal'])
    return mat

def pile_direction(mat):
    """Vary the brushed nap vertically along the folds, especially in skimming light."""
    nt=mat.node_tree
    p=craft.principled(mat)
    coord=nt.nodes.new('ShaderNodeTexCoord')
    v=nt.nodes.new('ShaderNodeVectorMath')
    v.operation='MULTIPLY'
    nt.links.new(coord.outputs['Object'],v.inputs[0])
    v.inputs[1].default_value=(24.,19.,3.6)
    brush=nt.nodes.new('ShaderNodeTexNoise')
    brush.inputs['Scale'].default_value=1.0
    brush.inputs['Detail'].default_value=3.
    nt.links.new(v.outputs[0],brush.inputs['Vector'])
    nap=nt.nodes.new('ShaderNodeMapRange')
    nap.inputs['From Min'].default_value=.27
    nap.inputs['From Max'].default_value=.73
    nap.inputs['To Min'].default_value=.092
    nap.inputs['To Max'].default_value=.258
    nt.links.new(brush.outputs['Fac'],nap.inputs['Value'])
    nt.links.new(nap.outputs[0],p.inputs['Sheen Weight'])
    value=nt.nodes.new('ShaderNodeMapRange')
    value.inputs['From Min'].default_value=.27
    value.inputs['From Max'].default_value=.73
    value.inputs['To Min'].default_value=.56
    value.inputs['To Max'].default_value=1.28
    nt.links.new(brush.outputs['Fac'],value.inputs['Value'])
    pigment=nt.nodes.new('ShaderNodeHueSaturation')
    nt.links.new(value.outputs[0],pigment.inputs['Value'])
    nt.links.new(p.inputs['Base Color'].links[0].from_socket,pigment.inputs['Color'])
    nt.links.new(pigment.outputs[0],p.inputs['Base Color'])
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.48
    bump.inputs['Distance'].default_value=.0045
    nt.links.new(brush.outputs['Fac'],bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'],p.inputs['Normal'])

def palette():
    m = dict(
        back=smoky_plaster(),
        trim=material('Smoke return',(.067,.069,.062),.82,spec=.23),
        tide=material('Bleached',(.034,.025,.016),.92,spec=.18),
        patch=material('Spackled',(.082,.083,.072),.88,spec=.22),
        side=material('Claret plaster',(.094,.036,.027),.92),
        ceiling=material('Acoustic fibre',(.046,.044,.039),.9,spec=.16),
        tile=material('New board',(.061,.059,.057),.9,spec=.15),
        soffit=material('Soot on the soffit',(.035,.034,.032),.91,spec=.055),
        damp=material('Tide',(.022,.017,.011)),
        relief=material('Lacquered plaster',(.116,.069,.041),.73,spec=.24),
        panel=material('Old claret',(.085,.034,.025),.87,spec=.21),
        pile=material('Dark green runner',(.018,.043,.033),.93),
        floor=material('Composition',(.04,.037,.033)),
        thread=material('Flax repair',(.244,.125,.078),.84),
        tuft=material('Thread buttons',(.128,.017,.019),.81,spec=.21),
        arm=material('Rubbed arm pads',(.068,.026,.014),.675,spec=.146),
        shell=material('Bent ply',(.087,.024,.015),.67,spec=.25),
        welt=material('Cord',(.084,.012,.014),.62,spec=.27,nap=.16),
        wood=material('Walnut',(.058,.024,.014),.5),
        scarf=material('Lip repair',(.143,.068,.029),.45),
        bronze=material('Tarnished brass',(.109,.061,.022),.658,.79),
        iron=material('Old enamel',(.021,.019,.016),.51,.27),
        red=worn_moquette(),rose=worn_moquette(True),
        path=material('Tracked pile',(.038,.064,.043),.89),
        braid=material('Bound line',(.092,.031,.018),.9),
        curtain=material('Aubergine velour',(.089,.011,.018),.82,spec=.14,nap=.18),
        hem=material('Velour turned hem',(.074,.01,.016),.73,spec=.16,nap=.13),
        cord=material('Velour piping',(.123,.025,.022),.71,spec=.18,nap=.17),
        mask=material('Light trap velvet',(.006,.005,.005),.96,spec=.04),
    )

    for name in ('path','pile','arm','shell','welt','wood','bronze','iron'):
        craft.vary(m[name],hue=.011,value=.26,rough=.175 if name=='arm' else .115,scale=11.2,seed=3.1)
    craft.vary(m['curtain'],hue=.005,value=.245,rough=.13,scale=3.4,seed=5)
    pile_direction(m['curtain'])
    for i,name in enumerate(('trim','ceiling','patch','side','relief','floor','panel','soffit','tile')):
        patina(m[name],.84+i*.17,.0018,7+i*2)
    return m

# Mesh assembly and instancing

class Parts:
    """Accumulate static pieces by assembly. Also used for linked castings."""
    def __init__(self):
        self.v, self.f, self.ids, self.smooth, self.mats = [], [], [], [], []

    def face(self, ids, mat, smooth=False):
        if mat not in self.mats:
            self.mats.append(mat)
        self.f.append(ids)
        self.ids.append(self.mats.index(mat))
        self.smooth.append(smooth)

    def box(self, mat, centre, dims, pitch=0.):
        x,y,z=centre
        a,d,h=(i*.5 for i in dims)
        n=len(self.v)
        c,s=cos(pitch),sin(pitch)
        for w in (-h,h):
            for v in (-d,d):
                for u in (-a,a):
                    self.v.append((x+u,y+c*v-s*w,z+s*v+c*w))
        for f in ((0,2,3,1),(4,5,7,6),(0,1,5,4),(1,3,7,5),(3,2,6,7),(2,0,4,6)):
            self.face(tuple(n+i for i in f),mat)

    def bead(self,mat,side,x,y,z,w,d,h):
        # Hand-chamfer just the two exposed edges on the stepped lengths.
        k=min(.004,.27*min(d,h))
        p=min(d,h)/2
        contour=[(-w/2,-p),(w/2-k,-p),(w/2,-p+k),(w/2,p-k),(w/2-k,p),(-w/2,p)]
        if d<h:
            rings=[[(x-side*a,y-side*t,z+u*h*.5) for a,t in contour] for u in SIDE]
        else:
            rings=[[(x-side*a,y+u*d*.5,z+side*t) for a,t in contour] for u in SIDE]
        cross_sections(self,rings,mat,mat,False)

    def slab(self,mat,x0,x1,y0,y1,z0,z1):
        self.box(mat,((x0+x1)/2,(y0+y1)/2,(z0+z1)/2),(x1-x0,y1-y0,z1-z0))

    def data(self,label):
        me=bpy.data.meshes.new(PREFIX+label)
        me.from_pydata(self.v,[],self.f)
        for m in self.mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index",self.ids)
        me.polygons.foreach_set("use_smooth",self.smooth)
        me.update()
        return me

    def put(self,label,bevel=0):
        ob=linked(label,self.data(label))
        if bevel:
            mod=ob.modifiers.new('Eased arris','BEVEL')
            mod.width=bevel
            mod.segments=1
            mod.harden_normals=True
        return ob

def linked(name,data,location=(0,0,0),yaw=0.):
    ob=bpy.data.objects.new(PREFIX+name,data)
    bpy.data.collections['HALL'].objects.link(ob)
    ob.location=location
    ob.rotation_euler.z=yaw
    return ob

def cross_sections(q,rings,mat,ends=None,soft=True):
    """Closed section swept along a path. Ring wound CCW looking back along it."""
    n=len(rings[0])
    start=len(q.v)
    for i,ring in enumerate(rings):
        a=len(q.v)
        q.v.extend(ring)
        if i:
            for k in range(n):
                u,v=a+k,a+(k+1)%n
                q.face((u-n,v-n,v,u),mat(i,k) if callable(mat) else mat,soft)
    if ends:
        q.face(tuple(range(start,start+n))[::-1],ends)
        q.face(tuple(range(a,a+n)),ends)

# Rear plaster, overhead boards and beams

def repair_patch(q,m,x,z,width,height,rng):
    """The thin skim and brush edge over a removed metal plate."""
    # Rounded corners abraded to irregular edges.
    profile=[]
    for i in range(76):
        a=2*pi*i/76
        u,v=cos(a),sin(a)
        k=(abs(u)**6+abs(v)**6)**(-1/6)
        r=k*(1+.035*sin(7*a)+.013*cos(13*a)+rng.uniform(-.024,.024))
        profile.append((x+.5*width*r*u,z+.5*height*r*v))
    a=len(q.v)
    for f,dx in ((1.05,-.0008),(.99,.0013),(.80,.00196)):
        for u,v in profile:
            q.v.append((x+f*(u-x),b.WALL+dx+rng.uniform(-.00029,.00029),z+f*(v-z)))
    for j in range(2):
        for i in range(76):
            k=a+j*76+i
            t=a+j*76+(i+1)%76
            q.face((k,k+76,t+76,t),m['patch'],True)
    q.face(tuple(range(a+152,a+228))[::-1],m['patch'])
    for u in SIDE:
        for v in SIDE:
            q.box(m['damp'],(x+u*width*.276,b.WALL+.0023,z+v*height*.266),(.009,.0012,.006))

def partition(m):
    q=Parts()
    for a,c in ((-W,b.LEFT),(b.RIGHT,W)):
        q.slab(m['back'],a,c,0,b.WALL,FOOT,TOP)
    for a,c in ((FOOT,b.FLOOR),(b.H,TOP)):
        q.slab(m['back'],b.LEFT,b.RIGHT,0,b.WALL,a,c)
    q.put('House envelope')
    q=Parts()
    q.slab(m['mask'],-W,W,SY+.32,SY+.51,FOOT,TOP)
    q.put('Stage backing')
    q=Parts()
    for z,d,h in ((-.25,.084,.31),(-.082,.108,.033),(-.434,.124,.064)):
        q.box(m['trim'],(0,b.WALL+d/2-.002,z),(2*W,d,h))
    # Cornice at the ceiling and a stepped, painted joint to the older booth.
    for dz,d,h in ((.04,.20,.084),(.14,.136,.123),(.225,.089,.055),(.261,.101,.019)):
        q.box(m['trim'],(0,b.WALL+d/2-.002,TOP-dz),(2*W,d,h))
    for s,x in ((-1,b.LEFT),(1,b.RIGHT)):
        for width,d,delta in ((.161,.018,.084),(.119,.029,.084),(.023,.034,.142)):
            q.box(m['trim'],(x+s*delta,b.WALL+d/2-.002,1.52),(width,d,3.164))
        q.box(m['trim'],(x+s*.108,b.WALL+.035,3.086),(.212,.075,.192))
        q.box(m['trim'],(x+s*.108,b.WALL+.042,3.008),(.214,.09,.023))
    q.put('Rear fascia and reveals',.0055)
    q=Parts()
    rng=Random(SEED-58)
    repair_patch(q,m,-W+.951,1.295,.341,.237,rng)
    repair_patch(q,m,W-2.438,1.35,.315,.254,rng)
    q.put('Scars of the old brackets')


def weather_paint(mat,side=False):
    """Gravity marks under the sill and cornice, broken up by the plaster grain."""
    nt=mat.node_tree
    p=craft.principled(mat)
    pos=nt.nodes.new('ShaderNodeNewGeometry').outputs['Position']
    sep=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(pos,sep.inputs[0])
    z=sep.outputs[2]
    def calc(op,a,b):
        n=nt.nodes.new('ShaderNodeMath')
        n.operation=op
        for i,v in enumerate((a,b)):
            if isinstance(v,(float,int)):
                n.inputs[i].default_value=v
            else:
                nt.links.new(v,n.inputs[i])
        return n.outputs[0]
    def wash(xs,ys,zs):
        sc=nt.nodes.new('ShaderNodeVectorMath')
        sc.operation='MULTIPLY'
        nt.links.new(pos,sc.inputs[0])
        sc.inputs[1].default_value=(xs,ys,zs)
        n=nt.nodes.new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value=1.
        n.inputs['Detail'].default_value=4.
        n.inputs['Roughness'].default_value=.64
        nt.links.new(sc.outputs[0],n.inputs[0])
        return n.outputs[0]
    def across(s,a,b):
        n=nt.nodes.new('ShaderNodeMapRange')
        nt.links.new(s,n.inputs[0])
        n.inputs[1].default_value=a
        n.inputs[2].default_value=b
        return n.outputs[0]
    streaks=wash(12.1,9.5,.93)
    stains=wash(1.74,1.09,.52)
    dry=across(stains,.28,.71)
    grunge=calc('ADD',calc('MULTIPLY',dry,.67),calc('MULTIPLY',streaks,.64))
    tide=across(grunge,.5,.996)
    # Dirt hangs over the finish at the lower edge of a repair. On the
    # side walls, most of the discoloration starts at shoulder height.
    if side:
        shoulder=across(z,-1.1,-1.56)
        cornice=across(z,1.61,3.15)
    else:
        shoulder=calc('MULTIPLY',across(z,-.414,-.48),across(z,-1.62,-.48))
        cornice=across(z,1.78,3.15)
    running=calc('MULTIPLY',tide,calc('MAXIMUM',shoulder,cornice))
    patina=calc('ADD',calc('MULTIPLY',.25,dry),calc('MULTIPLY',.60,running))
    c=nt.nodes.new('ShaderNodeMixRGB')
    c.blend_type='MULTIPLY'
    nt.links.new(patina,c.inputs[0])
    nt.links.new(p.inputs['Base Color'].links[0].from_socket,c.inputs[1])
    c.inputs[2].default_value=(.24,.16,.105,1.)
    nt.links.new(c.outputs[0],p.inputs['Base Color'])

def bay_finish(m):
    # Re-use the already loaded relief on the old plaster insets.
    import assets
    face=assets.pbr(PREFIX+'Oxide limewash', 'acg_paintedplaster017',
                    mapping='object',axis='x',seed=7,per_object=True,
                    scale_m=3.57,relief_mm=4.1,bump_strength=.64,variation=.34,
                    tint=(.94,.379,.26),value=.092,rough_scale=.6,rough_add=.34)
    craft.principled(face).inputs['Specular IOR Level'].default_value=.073
    m['inset']=face
    weather_paint(face,True)
    weather_paint(m['back'])
    weather_paint(m['side'],True)
    m['milk']=material('Dimmed opal',(.285,.241,.165),.47,spec=.3)
    m['grille']=material('Paint over iron',(.043,.046,.043),.61,.26,spec=.23)
    m['fixing']=material('Smoked gilt',(.19,.103,.042),.61,.58)
    m['hairline']=material('Open joint',(.016,.014,.012),.92,spec=.11)
    craft.vary(m['grille'],hue=.009,value=.38,rough=.16,scale=13.,seed=6)
    craft.vary(m['milk'],hue=.012,value=.28,rough=.09,scale=4.2,seed=8)

def opal_shade(m):
    """An old unlit half bowl in the wall moulding, retained with two brass bands."""
    q=Parts()
    q.box(m['iron'],(.019,0,.021),(.028,.198,.424))
    q.box(m['fixing'],(.034,0,-.021),(.015,.148,.524))
    q.box(m['iron'],(.043,0,.021),(.019,.136,.432))
    # Flattened back. The foot is capped, with a dark lip at the open top.
    rings=[]
    for z,r in ((-.239,.024),(-.188,.048),(-.148,.060),(-.139,.062),
                (.097,.136),(.116,.141),(.138,.146),(.161,.152),
                (.17,.146),(.17,.137),(.147,.134)):
        ring=[]
        for i in range(17):
            a=pi*i/16
            d=r*(.987 if i%2 else 1.012)
            ring.append((.045+d*sin(a),-d*cos(a),z))
        rings.append(ring)
    cross_sections(q,rings,lambda i,k:m['fixing' if i in (1,2,3,5,7,8,9) else 'milk'],m['iron'])
    q.box(m['bronze'],(.069,0,-.226),(.048,.056,.055))
    q.box(m['fixing'],(.082,0,-.254),(.027,.033,.064))
    return q.data('Retained opal half cone')

def low_returns(m):
    """Two slotted air intakes beneath the deep moulding. Paint has bridged
    some of the joints. Keep the centres dark even in full screen return."""
    q=Parts()
    q.box(m['hairline'],(0,.007,0),(.73,.019,.256))
    for s in SIDE:
        q.box(m['grille'],(0,.017,s*.13),(.768,.034,.029))
        q.box(m['grille'],(s*.373,.017,0),(.025,.033,.235))
        q.box(m['trim'],(0,.012,s*.148),(.797,.026,.009))
        q.box(m['trim'],(s*.392,.013,0),(.011,.027,.29))
        for t in SIDE:
            q.box(m['iron'],(s*.359,.035,t*.129),(.013,.004,.013))
    for j in range(9):
        q.box(m['grille'],(0,.018,(j-4)*.024),(.727,.028,.006),-.49+.018*sin(j))
    for a in (-.235,0,.235):
        q.box(m['grille'],(a,.031,0),(.013,.011,.235))
    data=q.data('Lapped grille')
    for x in (-3.29,3.223):
        ob=linked('Low air return',data,(x,b.WALL,-.836))
        ob.rotation_euler.y=.005 if x>0 else -.011
        mod=ob.modifiers.new('Rolled lip','BEVEL')
        mod.segments=1
        mod.width=.00155
        mod.harden_normals=True

def old_wiring(m):
    """Surface tube follows the booth addition. Upper length disappears
    into the cornice, dogleg down to the original switch box."""
    q=Parts()
    x=3.467
    y=b.WALL+.019
    path=[(x-.188,y,.363),(x-.188,y,.474),(x-.177,y,.497),
          (x-.151,y,.508),(x-.045,y,.508),(x-.016,y,.519),
          (x-.004,y,.542),(x,y,.561),(x,y,3.2)]
    rings=[]
    for i,(a,b0,c) in enumerate(path):
        prev=path[max(0,i-1)]
        nxt=path[min(i+1,len(path)-1)]
        dx,dz=nxt[0]-prev[0],nxt[2]-prev[2]
        k=.012/sqrt(dx*dx+dz*dz)
        rings.append([(a+k*dz*cos(j*pi/4),b0+.012*sin(j*pi/4),c-k*dx*cos(j*pi/4)) for j in range(8)])
    cross_sections(q,rings,m['grille'])
    for h in (.616,1.081,1.64,2.093,2.524,2.979):
        q.box(m['grille'],(x,b.WALL+.019,h),(.033,.033,.021))
        q.box(m['grille'],(x,b.WALL+.004,h),(.084,.011,.019))
    q.box(m['grille'],(x-.188,b.WALL+.032,.271),(.172,.066,.194))
    q.box(m['hairline'],(x-.188,b.WALL+.066,.271),(.161,.007,.18))
    q.box(m['trim'],(x-.188,b.WALL+.072,.271),(.159,.008,.178))
    for s in SIDE:
        for t in SIDE:
            q.box(m['iron'],(x-.188+s*.062,b.WALL+.076,.271+t*.068),(.009,.005,.01))
    q.put('Painted conduit and blanking plate',.002)
    q=Parts()
    # The original fascia was assembled in lengths with painted countersinks.
    for j,x in enumerate((-5.237,-3.75,-2.38,-.935,.485,2.01,3.397,4.89)):
        q.box(m['grille'],(x,b.WALL+.082,-.249),(.005,.003,.296))
        for a in SIDE:
            for z in (-.144,-.357):
                q.box(m['grille'],(x+.037*a,b.WALL+.082,z),(.01,.003,.01))
    q.put('Fascia splices')
    low_returns(m)
    shade=opal_shade(m)
    for side in SIDE:
        for i,py in enumerate((2.28,11.715,18.005)):
            ob=linked('Unlit wall bowl',shade,(side*(W-.002),py,.365+.02*sin(py)),0 if side==-1 else pi)
            ob.rotation_euler.x=.073 if (side,i)==(-1,1) else .014*sin(py+side)

def water_mark(m):
    q=Parts()
    rng=Random(SEED+5)
    n=94
    for j in range(n):
        a=j*2*pi/n
        r=.9+.16*cos(a*3)+.12*sin(a*7)+.053*cos(a*14)+rng.uniform(-.033,.038)
        t=r+.053+rng.uniform(0,.016)
        for rr in (r,t):
            q.v.append((-1.391+.268*rr*cos(a),10.424+.181*rr*sin(a),TOP-.0028))
    for i in range(n):
        a=i*2
        k=(a+2)%(2*n)
        q.face((a,k,k+1,a+1),m['damp'])
    q.face(tuple(range(0,n*2,2))[::-1],m['tide'])
    q.put('Old bleed through the acoustic tile')

def ceiling_louvres(q,m,x,y,dx,dy):
    """A flush air return let into a board bay."""
    q.box(m['mask'],(x,y,TOP+.018),(dx,dy,.024))
    for s in SIDE:
        q.box(m['soffit'],(x+s*(dx/2-.013),y,TOP),(.026,dy,.029))
        q.box(m['soffit'],(x,y+s*(dy/2-.016),TOP),(dx-.052,.032,.029))
    for k in range(LOUVRES):
        q.box(m['trim'],(x,y+(k-(LOUVRES-1)/2)*(dy-.073)/LOUVRES,TOP),
              (dx-.047,.043,.006),-.58)
    for a in (-.255,.255):
        q.box(m['soffit'],(x+dx*a,y,TOP-.01),(.011,dy-.057,.016))

def acoustic_boards(m):
    # 4' across, short cut boards at the sides. Shallow differentially
    # sagging seams pick up a line of scattered light when the film runs out.
    q=Parts()
    q.slab(m['soffit'],-W,W,0,SY+.5,TOP+.023,TOP+.135)
    rng=Random(SEED+66)
    xx=[-W]+[(k-4.5)*1.2192 for k in range(10)]+[W]
    ys=(b.WALL-.026,)+BEAMS+(SY+.34,)
    for bay,(a,c) in enumerate(zip(ys,ys[1:])):
        rows=BOARD_ROWS[bay]
        span=(c-a)/rows
        for j in range(rows):
            y=a+(j+.5)*span
            for k,(x0,x1) in enumerate(zip(xx,xx[1:])):
                x=(x0+x1)/2
                w=x1-x0
                if (bay,j,k) in RETURNS_AIR:
                    ceiling_louvres(q,m,x,y,w-.004,span-.004)
                    continue
                shade=m['ceiling'] if rng.random()>.044 else m['tile']
                g=rng.uniform(.0014,.0029)
                z=TOP+rng.uniform(-.001,.0008)
                if (bay,j,k) in ((1,7,3),(2,6,7)):
                    z-=.0125
                corners=[(-1,-1),(1,-1),(1,1),(-1,1)]
                rings=[]
                for p,h in ((g+.0027,z),(g,z+.0025),(g,TOP+.024)):
                    rings.append([(x+u*(w/2-p),y+v*(span/2-p),h) for u,v in corners])
                cross_sections(q,rings,shade,shade,False)
    q.put('Acoustic boarding and returns')

def canopy(m):
    acoustic_boards(m)
    q=Parts()
    joints=(-W,-4.36,-1.99,.32,2.79,5.152,W)
    rng=Random(SEED+172)
    for y in BEAMS:
        q.box(m['ceiling'],(0,y,TOP-.151),(2*W,.33,.306))
        q.box(m['soffit'],(0,y,TOP-.025),(2*W,.459,.058))
        for a,c in zip(joints,joints[1:]):
            d=rng.uniform(-.002,.002)
            q.box(m['soffit'],((c+a)*.5,y+d,TOP-.31+d),(c-a-.003,.372,.042))
        for s in SIDE:
            q.box(m['trim'],(s*(W-.217),y,TOP-.348),(.438,.422,.079))
            q.box(m['side'],(s*(W-.131),y,TOP-.596),(.267,.361,.443))
    q.put('Transverse beams',.006)
    water_mark(m)

# Stalls, runners and side walls

def ramp(q,mat,x,w,h,lift=0.):
    for a,c in ((b.WALL,LANDING),(LANDING,SY+.4)):
        n=len(q.v)
        q.box(mat,(x,(a+c)/2,0),(w,c-a,h))
        for k in range(n,n+8):
            u,v,z=q.v[k]
            q.v[k]=(u,v,z+level(v)-h/2+lift)

def runner(m,s):
    """Bound edges, foot wear down the middle, wider at the apron."""
    q=Parts()
    rng=Random(SEED+5*s)
    run=[b.WALL,.741]+[1.09+.55*j for j in range(32)]+[LANDING,18.94,19.33,19.94,20.84,21.807]
    # Carpet tucks beneath the threshold and ends under the apron.
    bands=(-.386,-.379,-.348,-.327,-.306,-.299,-.247,-.163,.114,.196,.299,.306,.327,.348,.379,.386)
    for j,y in enumerate(run):
        flare=min(1.,max(0.,(y-LANDING)*.78))
        dx=.007*sin(.6*y)+rng.uniform(-.002,.002)
        for i,t in enumerate(bands):
            x=s*AISLE+dx+t*(1+flare*.135)
            z=.008+.0027*abs(t)/.38+rng.uniform(-.0007,.0007)
            if i in (0,len(bands)-1):
                z=-.002
            a=len(q.v)
            q.v.append((x,y,level(y)+z))
            if i and j:
                k=len(bands)
                fabric='braid' if i in (3,5,11,13) else 'pile' if i not in (7,8,9) else 'path'
                q.face((a-k-1,a-k,a,a-1),m[fabric],True)
    q.put('Bound runner')

def stalls_floor(m):
    q=Parts()
    ramp(q,m['floor'],0,W*2,.14)
    q.put('Raked stalls')
    for s in SIDE:
        runner(m,s)

def architraves(m,s):
    q=Parts()
    rng=Random(SEED+18*s)
    for i in range(BAYS):
        y=2.28+i*3.145+rng.uniform(-.009,.009)
        z=.21+rng.uniform(-.01,.01)
        w=1.219+rng.uniform(-.004,.005)
        h=1.628+rng.uniform(-.009,.009)
        # The widening of the side door stopped just shy of the last bay.
        q.box(m['inset'],(s*(W-.003),y,z),(.009,2*w,2*h))
        for t in SIDE:
            # Two joints have lost a return, to differing lengths.
            loss=.0
            if (s,i,t)==(-1,0,1):
                loss=.102
            if (s,i,t)==(1,4,-1):
                loss=.17
            for offset,depth,d,key in ((.0,.036,.068,'side'),(.008,.043,.021,'relief'),(-.019,.039,.009,'relief')):
                vertical=2*(h+.034)
                if loss and key=='relief':
                    vertical-=loss*.37
                q.bead(m[key],s,s*(W-depth*.5+.001),y+t*(w+offset),
                       z-t*(2*h+.068-vertical)*.5,depth,d,vertical)
                width=2*w-.068-loss
                q.bead(m[key],s,s*(W-depth*.5+.001),y-t*loss/2,z+t*(h+offset),
                       depth,width,d)
    q.put('Plaster panels with beaded returns')

def side_exit(m,s):
    # A deepened reveal, self closer, tarnished push rail and shadow at the sill.
    y=20.42
    q=Parts()
    q.box(m['mask'],(s*(W-.003),y,FOOT+1.10),(.01,1.352,2.2))
    q.box(m['wood'],(s*(W-.035),y,FOOT+1.073),(.063,1.178,2.114))
    for t in SIDE:
        q.box(m['side'],(s*(W-.114),y+t*.794,FOOT+1.119),(.234,.298,2.244))
        q.box(m['panel'],(s*(W-.161),y+t*.646,FOOT+1.101),(.181,.064,2.208))
        q.box(m['wood'],(s*(W-.093),y+t*.611,FOOT+1.082),(.084,.046,2.166))
        q.box(m['iron'],(s*(W-.082),y+t*.54,FOOT+1.04),(.04,.079,.172))
        q.box(m['bronze'],(s*(W-.119),y+t*.52,FOOT+1.054),(.059,.07,.058))
    q.box(m['side'],(s*(W-.116),y,FOOT+2.342),(.238,1.896,.206))
    q.box(m['panel'],(s*(W-.157),y,FOOT+2.22),(.21,1.36,.069))
    q.box(m['wood'],(s*(W-.095),y,FOOT+2.158),(.078,1.232,.049))
    q.box(m['panel'],(s*(W-.129),y,FOOT+2.433),(.267,1.966,.052))
    q.box(m['bronze'],(s*(W-.148),y,FOOT+1.042),(.043,1.081,.033))
    q.box(m['iron'],(s*(W-.072),y,FOOT+.148),(.012,1.12,.232))
    q.box(m['iron'],(s*(W-.159),y,FOOT+.006),(.191,1.344,.016))
    q.box(m['iron'],(s*(W-.113),y+.397,FOOT+2.051),(.092,.249,.088))
    q.box(m['iron'],(s*(W-.151),y+.294,FOOT+2.126),(.03,.41,.032),-.083)
    q.put('Exit recess with panic hardware',.004)

def sidewalls(m):
    for s in SIDE:
        q=Parts()
        q.box(m['side'],(s*(W+.055),(SY+.5)/2,(FOOT+TOP)/2),(.11,SY+.5,TOP-FOOT))
        q.put('Side wall')
        q=Parts()
        for dz,d,h in ((.041,.203,.088),(.14,.136,.123),(.226,.089,.055),(.26,.095,.018)):
            q.box(m['trim'],(s*(W-d/2+.002),11.245,TOP-dz),(d,22.11,h))
        # Two-piece wooden base follows the changing pitch of the rake.
        for start,end in ((b.WALL,LANDING),(LANDING,19.484),(21.36,21.85)):
            for lift,d,h in ((.093,.052,.189),(.194,.071,.036)):
                n=len(q.v)
                q.box(m['wood'],(s*(W-d/2+.002),(start+end)/2,lift),(d,end-start,h))
                for k in range(n,len(q.v)):
                    x,y,z=q.v[k]
                    q.v[k]=(x,y,z+level(y))
        q.put('Coving and scribed skirting',.004)
        architraves(m,s)
        side_exit(m,s)

# Stage deck, aperture surround and soft goods

def stage_floor():
    """Old strip floor. Only its top is exposed."""
    import assets
    before=set(bpy.data.images)
    mat=assets.pbr(PREFIX+'Stage boards','old_wood_floor',
                   mapping='object',axis='z',seed=7,per_object=False,
                   scale_m=3.12,relief_mm=1.35,bump_strength=.79,variation=.18,
                   tint=(1.,.95,.84),value=.72,rough_scale=.65,rough_add=.21,ao=.42)
    craft.principled(mat).inputs['Specular IOR Level'].default_value=.17
    for im in set(bpy.data.images)-before:
        im.name=PREFIX+'old_wood_floor '+im.name
    return mat

def stage(m):
    # The projected light brushes the boards before the tops of the chairs.
    q=Parts()
    q.slab(m['wood'],-W,W,SY-1.794,SY+.321,FOOT,APRON-.04)
    q.slab(stage_floor(),-W,W,SY-1.78,SY+.316,APRON-.044,APRON)
    q.put('Apron',.002)
    q=Parts()
    # Fitted bullnose. The small replacement splice is slightly proud on one end.
    joints=(-W,-4.68,-2.60,-.334,.514,2.91,5.163,W)
    # Old nicks concentrated near the step and the repaired length.
    scuffs=((-3.11,.055,.004),(-.451,.071,.007),(-.515,.021,.006),(.631,.115,.004),
            (1.462,.129,.002),(3.76,.086,.005),(4.38,.21,.005),(4.49,.034,.004))
    for i,(a,c) in enumerate(zip(joints,joints[1:])):
        key='scarf' if i==3 else 'wood'
        h=.0026 if key=='scarf' else -.0005
        profile=[(-1.786,-.078),(-1.778,-.078),(-1.778,-.009),
                 (-1.786,h),(-1.835,h),(-1.849,-.004+h),
                 (-1.856,-.015),(-1.856,-.036),(-1.851,-.044),
                 (-1.817,-.05),(-1.817,-.075)]
        rings=[]
        samples=max(8,round((c-a)/.081))
        for j in range(samples+1):
            x=a+.001+j*(c-a-.002)/samples
            rub=sum(depth*max(0.,1-((x-centre)/span)**2) for centre,span,depth in scuffs)
            wear=.0009*sin(23*x)+.001*sin(8.1*x)+rub
            ring=[]
            for n,(y,z) in enumerate(profile):
                dent=wear if n in (4,5,6) else 0.
                ring.append((x,SY+y+dent,APRON+z-dent))
            rings.append(ring)
        cross_sections(q,rings,m[key],m[key])
    q.slab(m['wood'],-W,W,SY-1.838,SY-1.79,APRON-.138,APRON-.076)
    q.slab(m['wood'],-W,W,SY-1.841,SY-1.79,FOOT,FOOT+.086)
    q.put('Segmented nosing and scarf')
    q=Parts()
    for j in range(FRIEZE_PANELS):
        x=((j+.5)*2/FRIEZE_PANELS-1)*W
        span=W*2/FRIEZE_PANELS
        q.box(m['wood'],(x,SY-1.799,FOOT+.376),(span-.008,.022,.592))
        for s in SIDE:
            q.box(m['wood'],(x+s*(.5*span-.014),SY-1.822,FOOT+.376),(.027,.038,.592))
    q.put('Recessed apron panels',.004)
    # One short flight on house right for access to the rope side.
    q=Parts()
    for j in range(1,5):
        a=SY-1.794-.266*(5-j)
        q.slab(m['wood'],4.15,5.14,a,a+.268,FOOT,FOOT+.162*j)
        q.slab(m['arm'],4.14,5.15,a-.025,a+.026,FOOT+.162*j-.038,FOOT+.162*j+.001)
    q.put('Apron steps',.004)

def proscenium(m):
    q=Parts()
    for i,k in enumerate(('side','relief','side')):
        x=5.02+i*.28
        y=SY-.93-.142*i
        z=2.31+.18*i
        for s in SIDE:
            q.box(m[k],(x*s,y,(APRON+z)/2),(.284,.83,z-APRON))
            q.box(m[k],(x*s,y,APRON+.209),(.323,.862,.42))
        q.box(m[k],(0,y,z+.104),(2*x+.284,.83,.211))
    q.slab(m['side'],-W,W,SY-.78,SY-.55,2.872,TOP)
    for s in SIDE:
        q.box(m['side'],(s*(W-.271),SY-.71,(TOP+APRON)/2),(.565,.38,TOP-APRON))
    q.put('Plaster proscenium',.007)
    q=Parts()
    for s in SIDE:
        q.box(m['mask'],(SX+s*(HW+.413),SY-.035,SZ),(.818,.088,2*HH+.01))
        q.box(m['mask'],(SX,SY-.035,SZ+s*(HH+.312)),(b.SCREEN_W+1.7,.088,.614))
    q.put('Black tabs',.003)
    # Both travellers and the border hang under the deep black pelmet.
    q=Parts()
    q.slab(m['mask'],-4.88,4.88,SY-1.744,SY-.093,2.231,2.319)
    q.slab(m['mask'],-4.89,4.89,SY-1.756,SY-1.739,2.183,2.335)
    q.put('Pelmet',.004)

def cloth_grid(q,rows,face_material,reverse=False):
    """Bands of one continuous fabric with turned hems at the free edges."""
    for j,row in enumerate(rows):
        n=len(row)
        for i,p in enumerate(row):
            a=len(q.v)
            q.v.append(p)
            if i and j:
                f=(a-n-1,a-n,a,a-1)
                q.face(f[::-1] if reverse else f,face_material(i,j),True)

def side_curtain(m,side):
    q=Parts()
    rng=Random(SEED+side)
    folds=PLEATS[side]
    # Unequal carrier spacing and depth. Outer pleats stack toward the house.
    widths=[rng.uniform(.68,1.33) for i in range(folds)]
    depth=[rng.uniform(.085,.126) for i in range(folds)]
    waviness=[rng.uniform(-.009,.011) for i in range(folds)]
    rows=[]
    # First three rings roll round underneath the hem. Extra fabric at floor.
    vs=[0,.0002,.001,.0025,.011,.014,.018,.03,.05]+[.075+i*.925/24 for i in range(25)]
    for j,v in enumerate(vs):
        row=[]
        for i in range(folds*SIDE_SEGMENTS+1):
            k=min(i//SIDE_SEGMENTS,folds-1)
            a=i/SIDE_SEGMENTS-k
            u=(sum(widths[:k])+widths[k]*a)/sum(widths)
            weight=sin(pi*a)**2
            t=(k+a)*2*pi
            loose=(1-v)**3
            waist=sin(pi*v)**2
            # Fold drifts emanate from a few tightly packed suspension points.
            bias=sin(17*u+side+.71)
            sweep=(.095+.024*side+.037*bias)*(1-u)*waist
            ripple=.014*sin(6*pi*v+t*.42)*sin(pi*v)*bias
            throw=.5+.5*sin(13*u+4*v+side)
            amp=.093+(depth[k]-.093)*weight
            amp*=1+.24*loose-.16*throw+.07*cos(7*v+31*u)
            # Narrow compressed troughs. A return near the floor slumps away.
            arg=t+.16*sin(t)+.39*sin(4*v+14*u)*loose+.32*waist*bias
            x=HW+.225+1.28*u-.010*sin(arg)+.021*sin(12*u+5*v+side)
            x+=.067*(.56*u-1)*loose+.008*sin(t*.37+8*v)
            x+=sweep+ripple+.017*sin(17*u+6*v)*waist
            y=SY-.292-.863*u+.022*sin(17*u+v*3.2+side)
            y+=amp*(cos(arg)+.15*cos(2*arg+.08))
            y+=.019*sin(t*.5+14*v+side)*(loose+.1)
            y-=.021*sin(pi*v)*throw
            y+=.045*waist*sin(7*v+19*u)+.68*ripple+.033*loose*sin(16*u+side)
            # Two folds on house left and one on right kick out at the sill.
            kick=(1-v)**17*weight if k in RETURNS[side] else 0.
            y-=.109*kick
            x+=.025*kick
            z=APRON+.028+(2.236-APRON)*v
            z+=(.011*cos(arg-.3)+.011*sin(12*u+side)+waviness[k]*weight)*(1-v)
            z+=.026*kick+.007*loose*sin(2*arg+.43)
            z=max(z,APRON+.002+v*.85)
            if j<3:
                y+=(.011,.005,.001)[j]*min(1.,i*.4)
                z+=(.009,.002,0.)[j]*min(1.,i*.4)
            # Rolled selvage facing the mask, bevel the folded edge.
            if i==0:
                for dx,dy in ((-.003,.014),(-.012,.011),(-.009,.004)):
                    row.append((SX+side*(x+dx),y+dy,z))
            if i:
                x=max(x,(row[-1][0]-SX)*side+.0013)
            row.append((SX+side*x,y,z))
        rows.append(row)
    def surface(i,j):
        if i<=2 or j<3:
            return m['hem']
        if j==6 or i==5:
            return m['cord']
        return m['curtain']
    cloth_grid(q,rows,surface,side<0)
    ob=q.put('House left traveller' if side<0 else 'House right traveller')
    traveller_draught(ob,side)

def valance(m):
    q=Parts()
    # Hanging arcs of unequal lengths, bunched into the plaster reveal at each end.
    spans=(.191,.215,.201,.208,.185)
    drops=(.166,.203,.192,.176,.169)
    rows=[]
    for j,v in enumerate((0.,.002,.008,.023,.04,.058,.069,.153,.32,.56,.81,1.)):
        row=[]
        for i in range(VALANCE_FOLDS*VALANCE_SEGMENTS+1):
            u=i/(VALANCE_FOLDS*VALANCE_SEGMENTS)
            k=0
            while k<len(spans)-1 and u>sum(spans[:k+1]):
                k+=1
            h=(u-sum(spans[:k]))/spans[k]
            sag=drops[k]*4*h*(1-h)
            phase=VALANCE_FOLDS*2*pi*u+.68*sin(36*u)+.44*sin(103*u+.23)+.3*v*sin(76*u)
            z=SZ+HH+.39+.55*v-sag*(1-v)**1.65
            z+=.014*cos(phase+.58)*(1-v)+.012*sin(15*u)
            z+=.007*sin(phase*.64+7.1)*(1-v)**2
            x=SX+9.68*(u-.5)-.015*sin(phase)
            x+=.014*sin(phase*.31+2.8*v)+.022*sin(pi*h*2)*sin(pi*v)
            amp=.052+.014*sin(u*49+v*3)+.009*cos(phase*.37)
            y=SY-.57-.182*v-.84*(2*u-1)**4-.043*cos(h*2*pi)
            y+=amp*(cos(phase)+.19*cos(2*phase))
            y+=.009*sin(phase*.55+v*10)*(1-v)*sin(pi*h)
            if j<3:
                y+=(.016,.007,.002)[j]
                z+=(.012,.004,.001)[j]
            row.append((x,y,z))
        rows.append(row)
    def surface(i,j):
        if j<=5:
            return m['hem']
        if j==6:
            return m['cord']
        return m['curtain']
    cloth_grid(q,rows,surface)
    q.put('House border with turned hem')

def drapes(m):
    for s in SIDE:
        side_curtain(m,s)
    valance(m)

# A small family of linked seat meshes. The left standard comes with each
# chair. A separate end cap closes each bank on the right.

def backrest(q,m,variant,wear,loose,detail,changed):
    """Bent ply, rolled over a quarter-round shoulder, two hand-pulled tufts.
    Across the rake the back stands in relief. In reverse we see the corded front.
    Spend the extra cross sections on the actual close surfaces of the first rows.
    """
    rng=Random(SEED+137*variant)
    rise=rng.uniform(.003,.021)
    bow=rng.uniform(.033,.061)
    dip=rng.uniform(-.54,.48)
    lean=rng.uniform(-.045,.035)+(.084 if loose else 0.)
    cant=rng.uniform(-.009,.009)+(-.025 if loose else 0.)
    crease=rng.uniform(.26,.54)
    radius=rng.uniform(.035,.054)
    w=rng.uniform(.246,.253)
    red=m['rose' if changed else 'red']
    # From the sitter, over the crest and down to the bent panel.
    if detail==2:
        arc=[(.040,.358),(.12,.395),(.126,.626),(.096,.775),
             (.088,.811),(.082,.835),(.078,.848),(.076,.863),
             (.073,.881),(.068,.9),(.058,.917),(.065,.920),
             (.066,.926),(.061,.930),(.056,.931),(.05,.949),
             (.041,.971),(.027,.989),(.011,.998),(-.007,1.),
             (-.025,.996),(-.042,.982),(-.051,.955),(-.045,.899),(.018,.403)]
        ts=[0,.089,.177,.252,.316,.4,.445,.475,.51,.56,.676,.77,.818,.867,.912,.95,.977,.994,1.]
        ts=[-t for t in ts[:0:-1]]+ts
        cord=(10,11,12)
    elif detail in (1,3):
        arc=[(.044,.358),(.12,.416),(.101,.745),(.058,.91),(.064,.92),
             (.056,.931),(.036,.981),(.008,1.),(-.023,.995),(-.044,.979),
             (-.053,.954),(-.046,.942),(.018,.403)]
        ts=[-1,-.979,-.929,-.852,-.71,-.48,-.25,0,.25,.48,.71,.852,.929,.979,1]
        cord=(3,4,10)
        if detail==3:
            arc[3:6]=[(.058,.918),(.064,.923),(.056,.929)]
    else:
        arc=[(.044,.358),(.12,.548),(.064,.91),(.036,.98),
             (.006,1.),(-.025,.994),(-.046,.972),(-.055,.951),(-.05,.941),(.018,.403)]
        ts=[-1,-.967,-.897,-.77,-.51,-.26,0,.26,.51,.77,.897,.967,1]
        cord=(7,)
    def point(t,y,z):
        f=min(1.,max(0.,(z-.45)/.406))
        over=max(0.,1.-(1.-abs(t))*w/radius)
        fall=radius*(1.-sqrt(max(0.,1.-over**2)))
        roll=1.-sqrt(max(0.,1.-max(0.,1.-(1.-abs(t))/.125)**2))
        dent=(.018 if wear else .007)*exp(-((t-dip)/(.87*crease))**2)
        ruffle=.0014*sin(13*t+variant)+.0009*sin(18*t-variant)
        top=z+f*(t*cant-rise*t*t-dent-fall+ruffle)
        # The cloth at each button draws the loose fill in toward the shell.
        if detail==2 and y>.055:
            d=((abs(t)-.475)/.112)**2+((z-.848)/.035)**2
            y-=.024*exp(-d)+.005*exp(-4*d)
            y+=.0018*sin(50*t+variant+48*z)*exp(-.23*d)
        if z>.9:
            y+=.0027*sin(variant+9*t)
        y=.014+(y-.014)*(1-.49*roll)
        return (t*(w-.013*(1-f)),y+(z-.47)*lean+bow*t*t,top)
    def trim(i,k):
        if k==len(arc)-2:
            return m['shell']
        if k in cord:
            return m['welt']
        return red
    cross_sections(q,[[point(t,y,z) for y,z in arc] for t in ts],trim,m['welt'])
    # Faded, flattened pile just over the roll. Broad palm polish at one end.
    rub=[]
    for t in ts:
        spot=max(0.,1.-((t-dip)/(.51 if wear else .82))**2)
        for y,z in arc:
            rub.append((.07+spot*(1.61 if wear else .26))*max(0.,1.-((z-.978)/.083)**2))
    if detail==2:
        for s in SIDE:
            x,y,z=point(s*.475,.078,.848)
            rings=[[(x+r*cos(k*pi/4),y+dy,z-r*sin(k*pi/4)) for k in range(8)]
                   for dy,r in ((-.006,.009),(.010,.010),(.014,.007))]
            cross_sections(q,rings,m['tuft'],m['tuft'])
        if wear:
            mend(q,m,point,variant)
    if detail==3:
        for side in SIDE:
            x,y,z=point(.475*side,.072,.848)
            rings=[[(x+r*cos(k*pi/3),y+dy,z-r*sin(k*pi/3)) for k in range(6)]
                   for dy,r in ((-.008,.011),(.007,.009))]
            cross_sections(q,rings,m['tuft'],m['tuft'])
    return rub

def tipup(q,m,angle,full):
    # Cushion and bent ply underside together about the trunnion at the back.
    co,si=cos(angle),sin(angle)
    if full:
        prof=((-.04,-.046),(.337,-.046),(.373,-.028),(.379,.021),
              (.354,.057),(.187,.069),(-.02,.052),(-.04,.025))
        rings=[]
        for t in (-1,.0,1):
            ring=[]
            for h,d in prof:
                if abs(t)==1:
                    h=.16+(h-.16)*.914
                    d*=.89
                ring.append((.235*t,.225+h*co-d*si,.411+h*si+d*co))
            rings.append(ring)
        cross_sections(q,rings,lambda i,k:m['shell'] if k<=1 else m['red'],m['welt'])
    else:
        q.box(m['red'],(0,.225+.16*co,.411+.16*si),(.46,.41,.096),angle)
        q.box(m['iron'],(0,.226,.411),(.545,.042,.042))

def standard(q,m,x,full):
    # Broad foot, pin housing, varnished rolled arm. One casting shared by neighbours.
    q.box(m['iron'],(x,.19,.295),(.039,.096,.65))
    q.box(m['iron'],(x,.168,.51),(.036,.239,.099),-.46)
    q.box(m['iron'],(x,.101,.537),(.089,.09,.075))
    q.box(m['iron'],(x,.186,-.009),(.073,.271,.019),-.087)
    if full and x==0:
        ring=[(.207+.05*cos(j*pi/4),.419+.05*sin(j*pi/4)) for j in range(8)]
        cross_sections(q,[[(x+dx,y,z) for y,z in ring] for dx in (-.054,.054)],m['iron'],m['iron'])
    rings=[]
    # Clockwise in XZ looking toward +Y. Round the end and roll the shoulders.
    for y,f in ((.02,.65),(.042,1.),(.399,1.),(.45,.68)):
        rings.append([(x+a*f,y,.623+h*f+.015*y-.132*(y-.228)**2)
                      for a,h in ((-.026,-.021),(-.031,.006),(-.021,.017),(.002,.021),
                                  (.022,.017),(.031,.006),(.026,-.021))])
    cross_sections(q,rings,m['arm'],m['wood'])

def seat_data(m,full,variant,worn,loose,raised,down,detail,changed):
    q=Parts()
    wear=backrest(q,m,variant,worn,loose,detail,changed)
    tipup(q,m,.026 if down else 1.49 if raised else 1.17+.23*sin(variant*4.37),full)
    standard(q,m,-CHAIR_PITCH*.5,full)
    data=q.data('Seat with standard')
    if wear:
        rub=data.attributes.new('HALL_rub','FLOAT','POINT')
        rub.data.foreach_set('value',wear+[0.]*(len(q.v)-len(wear)))
    return data

def seat_pos(r,x):
    return ROW_START + r*(ROW_END-ROW_START)/(ROW_COUNT-1)+.011*x*x

def bank_offset(r,bank):
    if bank:
        return bank*(AISLE+AISLE_W/2+WING_COUNT*CHAIR_PITCH/2) + .038*sin(.81*r)
    # Slight row stagger to see the screen between other people's heads.
    return (.215 if r%2==0 else -.215)*CHAIR_PITCH + .021*sin(.81*r)

def seats(m):
    rng=Random(SEED)
    shift=Random(SEED+24)
    variants={}
    for r in range(ROW_COUNT):
        full=r>=FINE_ROW
        for bank,cnt in ((0,CENTRE_COUNT),(-1,WING_COUNT),(1,WING_COUNT)):
            mid=bank_offset(r,bank)
            for j in range(cnt):
                x=mid+(j-(cnt-1)*.5)*CHAIR_PITCH
                x+=shift.uniform(-.009,.009)
                y=seat_pos(r,x)+rng.uniform(-.014,.014)
                idx=(r,j) if not bank else None
                # The house camera looks directly at the near end of the rear bank.
                detail=3 if bank==-1 and r<3 else 0
                if not bank:
                    if r<3 or (r==3 and j>=3) or r in (4,5,6,7):
                        detail=1
                    if r<3 and j>=8:
                        detail=2
                    if r<4 and detail==1:
                        detail=3
                version=(full,rng.randrange(SEAT_VARIANTS),idx in RUBBED,idx in LOOSE,
                         idx==UP,idx in DOWN,detail,idx in REPAIRED)
                if version not in variants:
                    variants[version]=seat_data(m,*version)
                ob=linked('Seat %02d.%+d.%02d'%(r,bank,j),variants[version],
                          (x,y,level(y)),x*.022+rng.uniform(-.027,.027)+(.046 if idx in LOOSE else 0.))
                ob.scale.z=rng.uniform(.979,1.018)-(.032 if idx in LOOSE else 0.)
                ob.scale.x=shift.uniform(.988,1.006)
            x=mid+cnt*CHAIR_PITCH*.5
            y=seat_pos(r,x)
            k=('cap',full)
            if k not in variants:
                end=Parts()
                standard(end,m,0,full)
                variants[k]=end.data('Aisle standard')
            linked('End cap',variants[k],(x,y,level(y)),x*.022)

def aisle_end(m,side):
    """Pressed enamel end standard with an inset face and a worn reveal."""
    q=Parts()
    profile=[(.111,.043),(.279,.043),(.321,.235),(.365,.457),
             (.343,.535),(.292,.581),(.137,.585),(.079,.533),(.063,.408)]
    rings=[]
    for dx,fac in ((.017,1.),(.046,1.),(.053,.969),(.053,.89),(.049,.844)):
        rings.append([(side*dx,.207+(y-.207)*fac,.348+(z-.348)*fac)
                      for y,z in (profile if side>0 else profile[::-1])])
    cross_sections(q,rings,m['iron'],m['shell'],False)
    # Two flush pins and a short reinforcing rib running down the standard.
    for y,z in ((.219,.114),(.221,.527)):
        ring=[(y+.011*cos(k*pi/4),z+.011*sin(k*pi/4)) for k in range(8)]
        cross_sections(q,[[(dx*side,a,c) for a,c in (ring if side>0 else ring[::-1])]
                          for dx in (.047,.052)],m['iron'],m['bronze'])
    return q.data('Enamel end cheek')

def end_plates(m):
    plates={s:aisle_end(m,s) for s in SIDE}
    for r in range(ROW_COUNT):
        for s in SIDE:
            for bank,n,t in ((0,CENTRE_COUNT,s),(s,WING_COUNT,-s)):
                x=bank_offset(r,bank)+t*n*CHAIR_PITCH*.5
                y=seat_pos(r,x)
                linked('Cast aisle plate',plates[t],(x,y,level(y)),x*.022)

def aisle_markers(m):
    for i,(s,r,w) in enumerate(GUIDES):
        q=Parts()
        x=bank_offset(r,s)-s*WING_COUNT*CHAIR_PITCH*.5
        y=seat_pos(r,x)
        # Amber glass set inside the cast end cheek, hooded from the screen.
        mat=material('EMIT_foot %d'%(i+1),(.12,.072,.032),glow=w*1.18)
        q.box(m['iron'],(-s*.034,.207,.336),(.044,.226,.238))
        q.box(m['wood'],(-s*.057,.207,.336),(.015,.194,.161))
        q.box(m['iron'],(-s*.065,.207,.323),(.008,.167,.095))
        q.box(mat,(-s*.070,.207,.331),(.006,.145,.045))
        q.box(m['iron'],(-s*.079,.207,.365),(.032,.181,.023))
        for t in SIDE:
            q.box(m['iron'],(-s*.079,.207+t*.079,.322),(.029,.01,.084))
        q.box(m['iron'],(-s*.076,.207,.331),(.019,.17,.006))
        # A short return of the amber inset is visible down the aisle.
        q.box(mat,(-s*.077,.122,.322),(.024,.008,.048))
        q.box(m['iron'],(-s*.077,.12,.327),(.026,.009,.008))
        ob=q.put('Shielded aisle guide',.002)
        ob.location=(x,y,level(y))
        ob.rotation_euler.z=x*.022

def aisle_rails(m):
    q=Parts()
    n=12
    for s in SIDE:
        x=s*(AISLE-.378)
        rings=[]
        # Continuous bent brass tube from both sockets. Centreline follows quarter bends.
        path=[(19.06,.018,pi/2)]
        for j in range(8):
            a=j*pi/14
            path.append((19.163-.103*cos(a),.604+.103*sin(a),pi/2-a))
        for j in range(8):
            a=j*pi/14
            path.append((19.997+.103*sin(a),.604+.103*cos(a),-a))
        path.append((20.1,.018,-pi/2))
        for y,h,a in path:
            rings.append([(x+.021*cos(2*pi*i/n),y+.021*sin(2*pi*i/n)*sin(a),
                           FOOT+h-.021*sin(2*pi*i/n)*cos(a)) for i in range(n)])
        cross_sections(q,rings,m['bronze'])
        for y in (19.06,20.1):
            rings=[]
            for h,r in ((-.002,.071),(.011,.071),(.023,.038),(.062,.031),(.067,.022)):
                rings.append([(x+r*cos(2*pi*i/n),y+r*sin(2*pi*i/n),FOOT+h) for i in range(n)])
            cross_sections(q,rings,m['bronze'],m['bronze'])
    q.put('Bent brass end rails')


def traveller_draught(ob,side):
    """Two slowly evolving bends on the free edge. Keep the carrier fixed
    and feed a much smaller movement into the heavy lower return."""
    ob.shape_key_add(name=PREFIX+'Hung')
    key=ob.data.shape_keys
    key.name=PREFIX+'Velour drift'
    for k in (0,1):
        bend=ob.shape_key_add(name=PREFIX+('Fill' if k==0 else 'Twist'))
        bend.slider_min=-1.
        for pt in bend.data:
            x,y,z=pt.co
            u=max(0.,min(1.,(side*x-HW-.12)/1.33))
            v=max(0.,min(1.,(z-APRON)/5.21))
            pull=(1-u)**2*(1-v)**1.68
            if k==0:
                pt.co.x+=side*pull*(.051+.021*sin(7*u+6*v))
                pt.co.y+=pull*(.095+.037*cos(12*u+4*v))
            else:
                pt.co.x+=side*pull*.025*cos(9*v+6*u+side)
                pt.co.y+=pull*.04*sin(18*u-6*v+.4)
        # The keys are house time. Do not restart the draught at a cut.
        for f in range(-10,741,10):
            phase=f*(.045+side*.004)+side*1.4-k*1.02
            bend.value=(.62*sin(phase)+.23*sin(.417*phase+1.8)+.12*cos(1.85*phase-.2))
            bend.keyframe_insert('value',frame=f)
    key.animation_data.action.name=PREFIX+'Current from side passage'
    b.story(key)

def aisle_plaque(m,side):
    """Recessed green enamel EXIT plates with inlaid ivory letters.
    They catch screen return. No new light sources."""
    plate=material('Green enamel',(.019,.054,.034),.48,spec=.24)
    ivory=material('Inlay',(.48,.401,.252),.62,spec=.3)
    q=Parts()
    q.box(m['iron'],(.034,0,0),(.072,.792,.303))
    q.box(plate,(.073,0,0),(.016,.753,.27))
    q.box(m['grille'],(.068,0,.146),(.141,.81,.021))
    ob=q.put('Recessed plate',.005)
    ob.location=(side*W,20.42,FOOT+2.685)
    ob.rotation_euler.z=0. if side<0 else pi
    q=Parts()
    # On the left wall, the auditorium sees larger Y to the right.
    for i,(a,stroke) in enumerate(((-.222,'E'),(-.066,'X'),(.063,'I'),(.189,'T'))):
        if stroke=='E':
            q.box(ivory,(.082,a-.045,0),(.004,.027,.16))
            for j in (-1,0,1):
                width=.091 if j else .071
                q.box(ivory,(.082,a-.032+.5*width,j*.066),(.004,width,.028))
        elif stroke=='X':
            for j in SIDE:
                q.box(ivory,(.082+j*.00035,a,0),(.004,.029,.184),j*.563)
        else:
            q.box(ivory,(.082,a,0),(.004,.032,.16))
            if stroke=='T':
                q.box(ivory,(.083,a,.066),(.003,.125,.027))
    ob2=q.put('Exit inlay')
    ob2.location=ob.location
    ob2.rotation_euler=ob.rotation_euler

def leaving(m):
    """One pushed-aside paper cup and small groups of discarded slips.
    Keep the centreline of the gangway open."""
    rng=Random(SEED-339)
    paper=material('Old stock',(.385,.309,.189),.91,spec=.15)
    ticket=material('Torn stub',(.349,.133,.05),.92,spec=.16)
    wax=material('Striped waxed card',(.393,.328,.261),.69,spec=.31)
    ink=material('Faded print',(.169,.033,.017),.72,spec=.24)
    # Base at the dark end of the support. Mouth is open with a rolled lip.
    data=Parts()
    rings=[]
    for h,r in ((0,.031),(.016,.033),(.024,.034),(.059,.038),
                (.064,.039),(.07,.0395),(.103,.044),(.106,.046),(.11,.045),(.108,.042),(.007,.029)):
        rings.append([(r*cos(a*pi/7),r*sin(a*pi/7),h) for a in range(14)])
    cross_sections(data,rings,lambda i,k:ink if i in (2,4,5) else wax,wax)
    cup=data.data('Soda cup')
    for s,y,off,yaw in ((1,16.45,.26,.32),(-1,18.85,-.283,-1.39),(1,12.84,.193,-.98)):
        ob=linked('Discarded soda cup',cup,(s*AISLE+off,y,level(y)+.042),yaw)
        ob.rotation_euler.y=1.455+.088*sin(yaw)
    q=Parts()
    for s,cy,off,n in ((1,16.43,.226,4),(-1,18.97,-.12,3),(1,14.14,-.24,4),
                       (1,11.61,.34,2),(-1,12.4,-.15,3),(-1,16.65,-.265,6),
                       (1,20.35,.19,2)):
        for j in range(n):
            x=s*AISLE+off+rng.uniform(-.182,.155)
            y=cy+rng.uniform(-.37,.405)
            phi=rng.uniform(-pi,pi)
            length=rng.uniform(.022,.074)
            w=rng.uniform(.01,.028)
            mat=ticket if rng.random()<.38 else paper
            a=len(q.v)
            for i,t in enumerate((-1,-.62,.097,.81,1)):
                for r in SIDE:
                    g=length*(t+.085*rng.random())
                    u=x+g*cos(phi)-w*r*sin(phi)
                    v=y+g*sin(phi)+w*r*cos(phi)
                    z=level(v)+(.011 if abs(u-s*AISLE)<.386 else .0011)
                    lift=rng.uniform(0,.009) if i!=2 else rng.uniform(.008,.027)
                    if i in (1,3):
                        lift=.0007
                    q.v.append((u,v,z+lift))
                if i:
                    k=a+i*2
                    q.face((k-2,k,k+1,k-1),mat,True)
    q.put('Twisted slips and wrappers')

def repair_apron(m):
    q=Parts()
    rng=Random(SEED-7)
    # Rubs on the rounded leading edge of the steps expose the paler timber.
    bare=material('Exposed tread grain',(.238,.128,.052),.62,spec=.26)
    for j in range(1,5):
        y=SY-1.794-.266*(5-j)-.025
        z=FOOT+.162*j+.001
        for k in range(4):
            x=4.266+.194*k+rng.uniform(-.069,.083)
            w=rng.uniform(.035,.136)
            a=len(q.v)
            for i in range(7):
                t=i/3.-1.
                u=x+w*t*.5
                r=(1-t*t)*rng.uniform(.33,1.16)
                q.v.extend(((u,y+.003+.022*r,z+.00065),(u,y+.004,z+.0007),
                            (u,y-.0007,z-.004),(u,y-.0005,z-.004-.009*r)))
                if i:
                    for l in range(3):
                        p=a+4*i+l
                        q.face((p-4,p-3,p+1,p),bare if l!=2 else m['scarf'],True)
    q.put('Worn stair edges')
    q=Parts()
    q.box(m['grille'],(.093,SY-1.848,APRON-.089),(.852,.023,.052))
    for x in (-.301,-.132,.292,.48):
        q.box(m['fixing'],(x,SY-1.86,APRON-.09),(.016,.007,.016))
    q.put('Fishplate on replaced nosing',.003)

def forgotten_wool(m):
    """Cloth settled on the actual skewed seat, baked once in seat space.
    The short end catches over the padding. Only the fringe is loose."""
    from region_hall_scarf import DRAPE
    seat=bpy.data.objects[PREFIX+'Seat 01.+0.10']
    moss=material('Heather',(.106,.083,.052),.92,spec=.13,nap=.17)
    pine=material('Moss',(.049,.046,.039),.95,spec=.13,nap=.16)
    straw=material('Corn',(.188,.151,.088),.89,spec=.15,nap=.17)
    for mat in (moss,pine,straw):
        patina(mat,12.,.0016,71)
    rng=Random(SEED-11)
    q=Parts()
    rows=[]
    for j,section in enumerate(DRAPE[:47]):
        row=[]
        for i,(x,y,z) in enumerate(section):
            # Small folds between the simulation samples and the pressed wool.
            u=i/14.
            v=j/56.
            wave=.5+.36*sin(19*u+5*v)+.14*sin(31*u-9*v)
            loose=max(0.,(j-36)/10.)
            depth=.004+.029*wave**2+.02*sin(8*u-7*v)**2
            depth+=loose*.033*(.52+.48*sin(18*u+4*v))
            x=x*.0001+.003*sin(v*8.+2*u)+.002*sin(29*v+2*u)
            x+=.017*loose*sin(6*u+1)+.012*loose
            y=y*.0001+depth*max(-1.,min(1.,(j-36)/6))
            z=z*.0001+depth*max(0.,1.-abs(j-36)/7.)
            z+=loose**1.3*(.038*(u-.5)+.011*sin(9*u))
            row.append((x,y,z))
        rows.append(row)
    def yarn(i,j):
        if i==4 or i==12:
            return straw if j not in (44,43,34,33) else moss
        if j in (46,44,43,40,34,33,22,10,7,4):
            return straw if j==40 else pine
        return pine if i in (1,2,9,11,14) else moss
    cloth_grid(q,rows,yarn)
    # Turn a narrow edge at both selvages.
    for edge in (0,14):
        for j,row in enumerate(rows):
            x,y,z=row[edge]
            k=len(q.v)
            q.v.append((x,y-.0036*max(-1.,min(1.,(j-36)/5)),
                        z-.004*max(0.,1.-abs(j-36)/6)))
            if j:
                a=15*j+edge
                q.face((k-1,k,a,a-15),pine,True)
    # Groups of twisted strands, irregularly worn short.
    for i in range(22):
        w=(i+.5)*14/22
        l=int(w)
        t=w-l
        x,y,z=[(1-t)*a+t*b for a,b in zip(rows[-1][l],rows[-1][l+1])]
        length=rng.uniform(.036,.081)
        dx=rng.uniform(-.012,.018)
        a=len(q.v)
        for j in range(5):
            v=j/4
            r=.0049-v*.0023
            xc=x+dx*v+.0018*sin(i+7*v)
            yc=y+.009*sin(i+2*v)*v+.015*v
            q.v.extend(((xc-r,yc,z-length*v+.002),(xc+r,yc+.002,z-length*v+.002)))
            if j:
                k=a+2*j
                q.face((k-2,k-1,k+1,k),moss if i%3 else straw,True)
    ob=q.put('Forgotten scarf')
    ob.parent=seat
    ob.modifiers.new('HALL_Knitted edges','SUBSURF').levels=1
    ob.modifiers[-1].render_levels=1
    ob.shape_key_add(name=PREFIX+'Resting')
    breeze=ob.shape_key_add(name=PREFIX+'Tassels')
    for v in breeze.data:
        x,y,z=v.co
        if y>0:
            f=max(0.,min(1.,(.977-z)*4.7))
            v.co.y+=.021*f*f*(1.+.37*sin(37*x))
            v.co.x+=.024*f*f*cos(8*x+.5)
    for frame,value in ((-25,.18),(2,.26),(17,.50),(28,.89),(51,.11),(63,.19),
                        (76,.44),(92,.21),(111,.04),(128,.15),(146,.27),(167,.07)):
        breeze.value=value
        breeze.keyframe_insert('value',frame=frame)
    keys=ob.data.shape_keys
    keys.name=PREFIX+'Knit'
    keys.animation_data.action.name=PREFIX+'Loose end'

def mend(q,m,point,variant):
    """Small overcast stitches across a split high on the rolled edge."""
    rng=Random(SEED+31*variant)
    start=rng.uniform(-.672,.38)
    span=rng.uniform(.12,.27)
    count=rng.choice((5,7,9))
    bias=rng.uniform(-.16,.16)
    def pos(t,d,h):
        # Follow the grain along the section just above the welt.
        return point(t,.056-.011*d+h,.931+.026*d)
    rings=[]
    for k in range(13):
        t=start+span*k/12
        d=.41+bias*(k-6)/6+.094*sin(k*.66+variant)
        r=.025+sin(pi*k/12)*.12
        rings.append([pos(t,d-r,.002),pos(t,d+.02,.0028),pos(t,d+r,.0019)])
    cloth_grid(q,rings,lambda i,j:m['welt'] if i==1 else m['thread'])
    for k in range(count):
        u=(k+rng.uniform(.22,.77))/count
        t=start+span*u
        d=.41+bias*(2*u-1)+.074*sin(7.92*u+variant)
        jitter=rng.uniform(-.08,.06)
        rings=[]
        for a,b,c in ((-.005,-.25,.0004),(.002,-.12,.0034),
                      (.006,.07,.004),(.015,.27,.00065)):
            rings.append([pos(t+a+w,d+b+jitter,c) for w in (-.004,.004)])
        cloth_grid(q,rings,lambda i,j:m['thread'])

def build():
    """Build the auditorium in place without touching the shot or the lights."""
    coll=bpy.data.collections.new('HALL')
    bpy.context.scene.collection.children.link(coll)
    m=palette()
    bay_finish(m)
    partition(m)
    old_wiring(m)
    canopy(m)
    stalls_floor(m)
    sidewalls(m)
    stage(m)
    proscenium(m)
    drapes(m)
    seats(m)
    end_plates(m)
    aisle_markers(m)
    aisle_rails(m)
    repair_apron(m)
    for side in SIDE:
        aisle_plaque(m,side)
    leaving(m)
    forgotten_wool(m)
