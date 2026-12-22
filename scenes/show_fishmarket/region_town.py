"""North basin, November 1976. The office, the ice plant and the net loft.

Start in build(). The works, terrace and wharf builders batch geometry per
property in local metres with -Y facing the observer. The east quay rotates
this basis by -pi/2. Survey dimensions come from base. Placements and counts
are controlled by the tuples below. note() records actual output, so rerun
the inventory after changing layouts. Random streams are local.

All actions are authored at construction. Camera and world stay untouched.
TOWN_EMIT_* are visible surfaces with Cycles sampling disabled. The lighting
pass can adjust the Principled emission inputs. Preserve the TV pulse keys.

"""
import bpy, base
from math import pi, tau, sin, cos, exp, sqrt
from mathutils import Vector
from random import Random
from collections import Counter

SEED = 761109
NORTH, EAST, ROAD = base.TOWN_Y, base.TOWN_X, base.TOWN_ROAD_Y
GROUND = base.TOWN_BLOCKS[0][5]
LOFTS = [b for b in base.TOWN_BLOCKS if b[0]=='loft']
HOUSES = [b for b in base.TOWN_BLOCKS if b[0]=='house']
STORES = [b for b in base.TOWN_BLOCKS if b[0]=='store']
# roof orientation, rise, setback, paint
WHARF = [
 ('front',2.0, .25,'ochre'),('front',1.5,.8,'lime'),('long',1.9,0,'brick'),
 ('split',1.5,1.3,'lock'), ('front',1.9,.18,'ash'),('long',1.2,.94,'oxide'),
 ('front',2.08,.72,'lime'),('split',1.44,1.27,'brick'),('front',2.20,.53,'ochre'),
 ('long',1.58,.24,'lock'),('front',1.68,.9,'ash'), ('split',1.28,.64,'oxide')]
WALLS = ['ochre','ash','lime','brick','lock','oxide']
ROOFS = ['tar','slate','pantile','slate','lead','tar','slate','pantile','slate','oxide','slate','tar']
SASH = ['white','flax','rust','ink','moss','iron']
GLAZING = ['cold','coal','deep','deep','cold']
ROOMS = ['galley','milk','bar','tea','ochrelight']

# Workshops by loft index, dormers by terrace index.
DORMERS = (0,1,2,0,0,1,0,2,2,0,1,2,0,0,2,1,0,1, 2,1,2,0,0,1,0,2,0,1,2,0,1,0)
NO_TV_AERIAL = (2,6,16,21)
BOARD_UP = (2,4,7,9,11)
SLIPPED = (0,3,5,8,11)
PATCHED = (2,3,7,9,10,11,12,13,14,19,22,25,26,28)
LANTERNS = (0,2,3,5,7,8,9,11)
REPLACEMENTS = (2,4,5,7,8,10)
LEAN_TOS = (2,5,7,9)
FRONT_SIGNS = ('MALT','CORDAGE','COLD STORE','BAIT','No 4','CURE HOUSE','HARBOUR OFFICE','NORTH ICE','NET WORKS','BONDED','SALT','STORES')
GHOSTS = (2,6,8,10)

# Perch records hold the house index, offset on the ridge and heading.
ROOF_LIGHTS = (4,6,9,12,19,21,23,24,26,29,31)
PERCH = ((9,.821,2.84),(11,-.487,-.247),(14,-.148,2.682))

# Along-edge stations. The east quay runs in the -Y direction.
N_LADDERS = (-37.,-23.,-7.2,3.42,12.6,19.8,30.3,43.5,51.73)
E_LADDERS = (-41,-25,-5,16)
FENDER_SPACING = 3.24
POST_SPACING = 5.47

# Utility lines and swan neck lamps.
TELEGRAPH = (
    ((-38.71,-29.68,-13.104,-3.31,5.66,13.145,23.04,32.19,41.334,51.4),52.126,.7),
    ((-42,-31,-16.6,-3.8,6.89,20.5,29.42,33.387,46.61,56.3),61.026,1.6))
LAMPS = (-36,-21.5,-5.12,4.26,15.57,25.04,39.07,49.938)

# Ridge extents, farm houses and windbreaks.
LANDSCAPE = [
    ((80.7,104.2),94.5,'rise',12.31,4.14),
    ((104.1,131.4),121.3,'moor',21.083,2.69)]
CROFTS = [(38.79,92.18,12.98,5.648,.278),(47.117,93.926,12.581,4.063,-.441),
          (53.088,94.17,11.973,5.16,-.079)]
TREES = [(13.95,88.04,16.611,3.168),(16.91,87.844,16.195,2.176),
         (36.695,88.103,14.471,2.897),(50.693,89.08,14.186,2.176)]

# Vehicle placements, horizontal bounds of the early run and flag resolution.
PARKED = [
    (-40.2,50.48,3.218,'moss'), (-29,50.74,-.081,'flax'),(-18.5,50.759,3.104,'oxide'),
    (.998,50.938,.064,'lead'),(36.34,50.724,3.046,'oldred'),(47.31,50.832,.103,'ash'),
    (56.31,8.,pi*.525,'coldgrey'),(56.29,23.,-pi*.492,'lime')]
ROUTE = (30.,6.018)
FLAG_GRID = 43,21

# Landing places (x, y, stack type). Keep y=49.74 to 51.90 clear along ROUTE.
CARGO = [
    (-45,49.42,3),(-37.71,49.26,1),(-34.22,49.13,5),(-32.96,49.01,0),
    (-25.76,49.17,3),(-24.78,49.16,2),(-13.14,49.16,1),(-11.87,49.15,0),
    (-8.73,49.21,2),(-3.93,49.12,4),(5.28,49.12,0),(6.22,49.18,2),
    (10.93,49.32,3),(11.78,49.10,4),(13.52,49.13,5),(16.38,49.35,1),
    (17.24,49.19,0),(21.308,49.193,3),(22.19,49.23,4),(23.87,49.25,0),
    (27.81,49.22,5),(28.92,49.21,0),(31.05,49.16,2),(37.78,49.07,0),
    (40.47,49.24,3),(43.96,49.18,2),(51.05,49.21,1),(52.89,49.14,0)]
CRATE_PAINT = ['wood','ash','ochre','stone','flax','moss','flax','wood','oldred','coldgrey']
FENCES = ((-16.713,13),(-5.005,7),(7.214,10),(18.543,16),(41.872,12))


def note(thing,n=1):
    counts[thing]+=n


# Local mesh construction ----------------------------------------------

class Batch:
    def __init__(self, name, pos=(0,0,0), yaw=0):
        self.name='TOWN_'+name
        self.pos=pos
        self.yaw=yaw
        self.v,self.f,self.indices,self.slot=[],[],[],{}

    def add(self,vs,fs,m):
        start=len(self.v)
        self.v.extend(vs)
        self.f.extend(tuple(start+j for j in face) for face in fs)
        self.indices.extend([self.slot.setdefault(m,len(self.slot))]*len(fs))

    def face(self,vs,m):
        self.add(vs,[range(len(vs))],m)

    def rings(self,a,b,m,cap=True):
        n=len(a)
        fs=[(j,(j+1)%n,(j+1)%n+n,j+n) for j in range(n)]
        if cap: fs.extend([tuple(reversed(range(n))),tuple(range(n,n*2))])
        self.add([*a,*b],fs,m)

    def box(self,x,y,z,w,d,h,m,angle=0):
        u,v,t=w*.5,d*.5,h*.5
        a,c=sin(angle),cos(angle)
        vs=[(x+i*c-j*a,y+i*a+j*c,z+k) for k in (-t,t) for i,j in ((-u,-v),(u,-v),(u,v),(-u,v))]
        self.add(vs,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m)

    def beam(self,a,b,r,m,n=4,r2=None,cap=False):
        p,q=Vector(a),Vector(b)
        w=(q-p).normalized()
        u=w.cross(Vector((0,0,1) if abs(w.z)<.95 else (0,1,0))).normalized()
        v=w.cross(u)
        basis=[u*cos((j+.5)*tau/n)+v*sin((j+.5)*tau/n) for j in range(n)]
        self.rings([tuple(p+d*r) for d in basis],[tuple(q+d*(r2 or r)) for d in basis],m,cap)

    def pole(self,x,y,z0,z1,r,m,n=8,r2=None):
        self.beam((x,y,z0),(x,y,z1),r,m,n,r2,True)

    def panel(self,x,y,z,w,h,m):
        self.face([(x+i*w,y,z+k*h) for i,k in ((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5))],m)

    def finish(self):
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.v,[],self.f)
        for m in self.slot: me.materials.append(M[m])
        me.polygons.foreach_set('material_index',self.indices)
        me.update()
        ob=bpy.data.objects.new(self.name,me)
        col.objects.link(ob)
        ob.location=self.pos
        ob.rotation_euler[2]=self.yaw
        return ob


# Practical emitters and weathered surfaces ----------------------------

def paint(name,rgb,rough=.72,lit=0):
    m=bpy.data.materials.new('TOWN_'+('EMIT_' if lit else '')+name)
    M[name]=m
    m.use_nodes=True
    bs=m.node_tree.nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value=(*rgb,1)
    bs.inputs['Roughness'].default_value=rough
    if lit:
        bs.inputs['Emission Color'].default_value=(*rgb,1)
        bs.inputs['Emission Strength'].default_value=lit
        m.cycles.emission_sampling='NONE'
    return bs

# Metric shaders. Patterns cross the body/gable join and continue up the stair
# returns. Dirt runs broadly down under the eaves and splashes back off the sills.
class Surface:
    def __init__(self,key):
        self.tree=M[key].node_tree
        self.bs=self.tree.nodes['Principled BSDF']
        self.rgb=tuple(self.bs.inputs['Base Color'].default_value)[:3]
        self.bs.location=850,120
        self.tree.nodes['Material Output'].location=1170,120
        self.geo=self.node('NewGeometry')
        self.P=self.geo.outputs['Position']
        self.random=self.geo.outputs['Random Per Island']

    def set(self,s,v):
        if isinstance(v,(int,float)): s.default_value=v
        elif isinstance(v,tuple): s.default_value=v+(1,) if len(v)==3 and s.type=='RGBA' else v
        else: self.tree.links.new(v,s)

    def plug(self,name,v):
        self.set(self.bs.inputs[name],v)

    def node(self,kind,**kw):
        node=self.tree.nodes.new('ShaderNode'+kind)
        k=len(self.tree.nodes)-3
        node.location=(-1570+226*(k%10),510-387*(k//10))
        for name,v in kw.items(): self.set(node.inputs[name],v)
        return node

    def math(self,op,a,b,clamp=False):
        n=self.node('Math')
        n.operation=op
        n.use_clamp=clamp
        self.set(n.inputs[0],a)
        self.set(n.inputs[1],b)
        return n.outputs[0]

    def remap(self,a,lo,hi,x=0.,y=1.):
        n=self.node('MapRange')
        for i,v in enumerate((a,lo,hi,x,y)): self.set(n.inputs[i],v)
        return n.outputs[0]

    def multiply(self,p,s):
        n=self.node('VectorMath')
        n.operation='MULTIPLY'
        self.set(n.inputs[0],p)
        self.set(n.inputs[1],s)
        return n.outputs[0]

    def noise(self,p,scale=1,detail=3,rough=.617):
        return self.node('TexNoise',Vector=p,Scale=scale,Detail=detail,Roughness=rough).outputs['Fac']

    def mix(self,a,b,f,mode='MIX'):
        n=self.node('MixRGB')
        n.blend_type=mode
        for i,v in enumerate((f,a,b)): self.set(n.inputs[i],v)
        return n.outputs[0]

    def tint(self,k):
        return tuple(min(.81,c*k) for c in self.rgb)

    def bump(self,f,dist,strength):
        n=self.node('Bump',Height=f,Distance=dist,Strength=strength)
        self.plug('Normal',n.outputs[0])

    def pattern(self,kind):
        xyz=self.node('SeparateXYZ',Vector=self.P).outputs
        x,y,z=xyz[0],xyz[1],xyz[2]
        if kind=='stack':
            # Local radius varies little in silhouette over the visible top of the stack
            angle=self.math('ARCTAN2',self.math('SUBTRACT',x,base.TOWN_STACK[0]),
                            self.math('SUBTRACT',base.TOWN_STACK[1],y))
            u=self.math('MULTIPLY',angle,.818)
        else:
            u=self.math('ADD',x,y)
        p=self.node('CombineXYZ',X=u,Y=z,Z=0).outputs[0]
        b=self.node('TexBrick',Vector=p,Scale=1.,**{'Color1':self.tint(.598),'Color2':self.tint(1.346),
                    'Mortar':(.268,.217,.188),'Mortar Size':.0087,'Mortar Smooth':.39,
                    'Brick Width':.273,'Row Height':.101})
        b.offset=.501
        return b.outputs['Color'],b.outputs['Fac']

    def aerial(self,c,slight=False):
        # Lower contrast at both rows behind the fish sheds using their surveyed Y.
        y=self.node('SeparateXYZ',Vector=self.P).outputs[1]
        a=self.remap(y,60.,82.,0.,.34 if not slight else .19)
        return self.mix(c,(.371,.423,.463),a)

def masonry(key):
    s=Surface(key)
    big=s.noise(s.P,.663,5)
    runs=s.noise(s.multiply(s.P,(4.5,4.5,.574)),1.,4)
    fine=s.noise(s.P,17.9,3)
    if key in ('brick','stack'):
        c,grain=s.pattern(key)
        c=s.mix(c,s.tint(.28),s.remap(big,.466,.722,0,.869))
        cut=s.math('SUBTRACT',fine,s.math('MULTIPLY',grain,.667))
        s.bump(cut,.024,.37)
        if key=='stack':
            z=s.node('SeparateXYZ',Vector=s.P).outputs[2]
            soot=s.math('ADD',z,s.math('MULTIPLY',big,1.345))
            c=s.mix(c,(.026,.024,.026),s.remap(soot,13.02,14.71))
    else:
        c=s.mix(s.tint(.343),s.tint(1.669),s.remap(big,.326,.552))
        s.bump(fine,.017,.368)
    streak=s.remap(runs,.5,.695,0.,.59)
    c=s.mix(c,(.061,.044,.034),streak)
    c=s.mix(c,s.tint(1.39),s.remap(fine,.497,.738,0,.26))
    z=s.node('SeparateXYZ',Vector=s.P).outputs[2]
    foot=s.math('ADD',z,s.math('MULTIPLY',big,1.33))
    c=s.mix(c,(.045,.042,.033),s.remap(foot,1.243,2.737,.815,0.))
    s.plug('Base Color',s.aerial(c) if key!='stack' else c)
    s.plug('Roughness',s.remap(runs,.293,.719,.32,.797))

def salt(key,depth=True):
    s=Surface(key)
    n=s.noise(s.P,1.78,4)
    value=s.math('ADD',s.random,n)
    c=s.mix(s.tint(.537),s.tint(1.37),s.remap(value,.39,1.663))
    f=s.noise(s.P,12.,2)
    c=s.mix(c,(.093,.047,.018),s.remap(f,.579,.741,0.,.441))
    s.plug('Base Color',s.aerial(c,True) if depth else c)
    r=s.bs.inputs['Roughness'].default_value
    s.plug('Roughness',s.remap(f,.258,.771,max(.126,r-.236),min(.88,r+.127)))
    if key in ('slate','tar','lead','pantile'):
        patch=s.noise(s.multiply(s.P,(.738,.905,1.41)),1.,3)
        wet=s.remap(s.math('ADD',s.random,patch),.776,1.322)
        s.plug('Roughness',s.remap(wet,0,1,.561,.12))
        s.plug('Metallic',s.remap(wet,0,1,.048,.447 if key=='lead' else .246))
        s.bump(f,.006,.116)
    else:
        s.bump(f,.018,.285)

def sign_paint(key):
    s=Surface(key)
    big=s.noise(s.P,3.72,2)
    fine=s.noise(s.multiply(s.P,(17.,13.,7.)))
    abrasion=s.math('ADD',fine,big)
    s.plug('Base Color',s.mix(s.rgb,(.085,.079,.063),s.remap(abrasion,.923,1.249,0,.87)))
    s.plug('Roughness',s.remap(big,.34,.64,.492,.833))

def glass(key,lit=False):
    s=Surface(key)
    # Dirty panes have wipe marks. Little lights behind wire glass fall off unevenly.
    streak=s.noise(s.multiply(s.P,(4.,4.,1.34)),1.,4)
    f=s.math('ADD',s.random,streak)
    c=s.mix(s.tint(.397),s.tint(1.453),s.remap(f,.379,1.652))
    c=s.mix(c,(.243,.214,.177),s.remap(streak,.637,.764,0,.59))
    s.plug('Base Color',s.aerial(c,True))
    s.plug('Roughness',s.remap(streak,.277,.661,.133,.496))
    if not lit:
        shine=s.remap(s.random,.23,.92)
        s.plug('Roughness',s.remap(streak,.267,.699,.082,.296))
        s.plug('Metallic',s.remap(shine,0,1,.073,.536))
        s.plug('Base Color',s.mix(c,(.371,.454,.519),s.math('MULTIPLY',shine,.777 if key=='cold' else .251)))
        s.bump(streak,.012,.379)
    else:
        s.bump(streak,.023,.488)
    if lit:
        # Strength stays a plain accessible input for look.py and television keys.
        shade=s.noise(s.P,1.356,3)
        k=s.math('ADD',streak,shade)
        coverage=s.remap(k,.721,1.209)
        colour=s.mix(s.tint(.137),s.rgb,coverage)
        if key in ('tea','bar','galley','milk'):
            # Smoked and replacement panes in the steel casements
            colour=s.mix(colour,(.323,.315,.276),s.remap(s.random,.74,.985,0,.87),'MULTIPLY')
        s.plug('Emission Color',colour)

def surfaces():
    for key in ['chalkhill','moorwood','moorroof']:
        s=Surface(key)
        s.plug('Base Color',s.mix(s.rgb,(.373,.421,.456),.238))
        s.plug('Normal',s.mix(s.geo.outputs['Normal'],(.0,-.238,1.),.347))
    for key in ['rise','moor']:
        s=Surface(key)
        lichen=s.noise(s.multiply(s.P,(.42,.28,.77)),1.0,4)
        ground=s.mix(s.tint(.771),s.tint(1.113),lichen)
        s.plug('Base Color',ground)
        s.plug('Normal',s.mix(s.geo.outputs['Normal'],(.0,-.224,1.),.458 if key=='rise' else .826))
    for k in WALLS+['stack']: masonry(k)
    for k in ['kiosk','slate','tar','pantile','lead','wood','stone','flax','white','iron','ink','moss','oldred',
              'rust','coldgrey','damp','granite','wetfoot','mosswet','asphalt']: salt(k)
    v=Surface('enamel')
    obj=v.node('TexCoord').outputs['Object']
    z=v.node('SeparateXYZ',Vector=obj).outputs['Z']
    dirt=v.noise(v.multiply(obj,(6.,6.,2.)))
    mask=v.remap(v.math('ADD',z,v.math('MULTIPLY',dirt,.81)),.746,1.463,.92,.032)
    v.plug('Base Color',v.mix(v.rgb,(.093,.064,.048),mask))
    v.plug('Roughness',v.remap(dirt,.36,.69,.123,.378))
    v.plug('Coat Weight',.424)
    v.plug('Coat Roughness',.143)
    for k in ['sign','ghost']: sign_paint(k)
    for k in ['coal','deep','cold']: glass(k)
    for k in ROOMS+['tv','darkwork']: glass(k,True)

def palette():
    for key,c in {
        'oldred':(.321,.108,.064),'coldgrey':(.132,.179,.207),'ghost':(.462,.396,.303),'sign':(.793,.731,.56),
        'lime':(.715,.639,.481),'ochre':(.441,.281,.146),'ash':(.366,.314,.281),
        'stack':(.22,.072,.043),'brick':(.235,.085,.048),'lock':(.14,.17,.155),'oxide':(.195,.066,.038),
        'tar':(.041,.038,.04),'slate':(.074,.087,.10),'pantile':(.29,.099,.055),
        'lead':(.16,.177,.185),'iron':(.062,.072,.079),'ink':(.026,.03,.033),
        'moss':(.045,.117,.091),'rust':(.31,.061,.026),'flax':(.587,.524,.405),
        'white':(.81,.786,.659),'stone':(.134,.139,.133),'wood':(.12,.077,.046),
        'rise':(.247,.283,.31),'moor':(.433,.482,.511)
    }.items(): paint(key,c)
    for key,c in {'coal':(.023,.027,.023),'cold':(.056,.093,.115),'deep':(.021,.043,.062)}.items():
        paint(key,c,.225)
    for key,c,v in [('tea',(1,.52,.205),2.1),('bar',(1,.32,.092),.64),('galley',(1,.71,.39),3.45),
                    ('milk',(.64,1,.87),.855),('ochrelight',(.98,.54,.21),.35),
                    ('street',(1,.43,.105),18),('headlamp',(1,.74,.38),27),('tail',(1,.032,.013),7)]:
        paint(key,c,.39,v)
    paint('rope',(.392,.306,.209),.697)
    paint('darkwork',(.287,.423,.396),.521,.468)
    paint('rubber',(.021,.022,.024),.608)
    paint('chrome',(.22,.265,.287),.209).inputs['Metallic'].default_value=.68
    paint('enamel',(.784,.728,.575),.328)
    paint('silhouette',(.021,.026,.028),.372)
    paint('glassglint',(.057,.076,.091),.198)
    paint('moorwood',(.125,.145,.149),.891)
    paint('chalkhill',(.609,.592,.538),.781)
    paint('moorroof',(.167,.183,.201),.736)
    paint('plume',(.631,.664,.637),.83)
    paint('birdgrey',(.288,.321,.362),.785)
    paint('bill',(.53,.279,.033),.528)
    paint('wash',(.139,.073,.042),.712)
    paint('weather',(.168,.189,.113),.798)
    paint('kiosk',(.394,.041,.029),.38)
    paint('tangle',(.093,.063,.019),.19)
    paint('limpet',(.258,.227,.177),.38)
    paint('damp',(.085,.081,.066),.52)
    paint('asphalt',(.096,.111,.124),.23)
    paint('granite',(.089,.092,.104),.48)
    paint('wetfoot',(.032,.036,.033),.22)
    paint('mosswet',(.055,.064,.032),.29)
    tv=paint('tv',(.32,.56,1),.45,1.2).inputs['Emission Strength']
    rng=Random(SEED+98)
    for f in range(-1,126,4):
        tv.default_value=rng.uniform(.142,1.065)
        tv.keyframe_insert('default_value',frame=f)
    M['tv'].node_tree.animation_data.action.name='TOWN_tvPulse'


# Terraces and roof details --------------------------------------------

def gable(b,x,y,w,d,e,r,m,roof,across=False):
    # triangles and a deep overhanging verge
    def p(u,v,h): return (x+v,y-u,e+h) if across else (x+u,y+v,e+h)
    a,l=(d/2,w/2) if across else (w/2,d/2)
    b.rings(*[[p(u,v,h) for u,h in ((-a,0),(0,r),(a,0))] for v in (-l,l)],m)
    for s in (-1,1):
        ends=[s*(a+.17),0] if s<0 else [0,s*(a+.17)]
        outline=[(u,v) for v in (-l-.16,l+.16) for u in (ends if v<0 else ends[::-1])]
        b.rings(*[[p(u,v,r*(1-abs(u)/a)+k) for u,v in outline] for k in (-.035,.11)],roof)
    b.beam(p(0,-l-.22,r+.12),p(0,l+.22,r+.12),.114,roof,8,cap=True)

# Rooms that face the sea or look down the two visible alleys. Most of
# their light is borrowed from the landing through an open door.
BORROWED={'linen':((.91,.605,.299),.228), 'tallow':((.921,.391,.112),.455),
          'sage':((.531,.962,.613),.524), 'night':((.621,.659,.832),.142),
          'rose':((.919,.349,.207),.223), 'paraffin':((.931,.733,.324),.626)}

def rooms(b,x,y,z):
    name=b.name[5:]
    if name=='Works05' and y>1: return 'sage'
    if name=='Works06' and abs(x)<.1 and z>3: return 'linen'
    if name=='Works08' and y>1: return 'tallow'
    if name=='Works08' and x>2 and z>3: return 'night'
    if name=='Works09' and y>1: return 'paraffin'
    if name=='ReturnWorks07' and x<.4: return 'sage' if x<-.6 else 'night'
    if name=='ReturnWorks06' and x<-.6: return 'tallow'
    if name=='Terrace08' and y>0 and x>0: return 'linen'
    if name=='Terrace10' and y>0: return 'night'
    if name=='Terrace09' and x<0 and z>4: return 'linen'
    if name=='Terrace14' and y>0 and x<0: return 'night'
    if name=='Terrace11' and y>0 and x>0: return 'linen'
    if name=='Terrace11' and x>1 and z>6: return 'rose'
    if name=='Stair11' and x>0: return 'night'
    if name=='Terrace14' and x>1.6 and z>5: return 'linen'
    if name=='Stair14' and x>0: return 'tallow'
    if name=='Terrace28' and y>0 and x>0: return 'paraffin'
    if name=='Attic29' and x<.8: return 'rose'
    if name=='Attic24': return 'night'
    if name=='Attic26' and x>.9: return 'night'

def blinds(b,x,y,z,w,h,m,mill):
    R=Random(325+counts['individual window openings'])
    if m=='tv':
        # Soft scalloped bottom to the pelmet, small pot on the inner sill.
        for j in range(6):
            a=x+w*((j+.5)/6-.5)
            b.panel(a,y-.073,z+h*.441,w/5.93,h*R.uniform(.081,.154),'moss')
        b.panel(x+.092,y-.074,z-h*.446,.122,.121,'wood')
        for j in range(7):
            a=R.uniform(-.13,.147)
            q=z-h*.406
            b.face([(x+.082,y-.075,q),(x+.119,y-.075,q),
                    (x+.093+a,y-.075,q+R.uniform(.068,.159))],'ink')
        return
    if mill:
        # Slipped blackouts and spare panes leaning against the frames
        top=R.uniform(.12,.45)*h
        b.panel(x,y-.069,z+(h-top)/2,w,top,R.choice(['wood','moss','iron']))
        b.panel(x,y-.071,z+h*.5-top,w,.043,'ink')
        k=R.choice([-1,1])
        b.face([(x+k*w*.48,y-.073,z-h*.5),(x+k*w*.13,y-.073,z-h*.5),
                (x+k*w*.216,y-.073,z+h*.072),(x+k*w*.48,y-.073,z+h*.017)],'lead')
        note('roller blinds')
        return
    # The irregular edge of venetian blinds, or a side curtain and sash cord.
    if R.random()<.5:
        for i in range(R.randint(3,8)):
            b.panel(x,y-.071,z+h*(.473-.077*i),w,h*R.uniform(.027,.054),'wood' if i%4 else 'flax')
        b.panel(x+w*.303,y-.074,z+h*.242,.019,h*.47,'ink')
        note('slatted blinds')
    else:
        draw=w*R.uniform(.206,.584)
        s=R.choice([-1,1])
        for k in range(5):
            a=x+s*(w*.5-draw*k*.2)
            q=R.uniform(.412,.5)
            b.face([(a,y-.065,z+h*.5),(a-s*draw*.206,y-.065,z+h*.5),
                    (a-s*draw*.165,y-.065,z-h*q),(a+s*draw*.065,y-.065,z-h*.484)],
                   R.choice(['ash','coldgrey','moss','ochre']))
        note('drawn curtains')


def window(b,x,y,z,w,h,m,trim='flax',mill=False,*,curtain=False,boarded=False):
    # Each glass sits behind a projecting light and sill. Smaller panes catch the sky independently.
    note('individual window openings')
    R=Random(SEED+counts['individual window openings']*59)
    b.box(x,y-.017,z,w+.18,.061,h+.156,'ink')
    if b.name=='TOWN_Terrace31' and x==0 and z>5. and m=='milk':
        # The dormer opposite hides most of this one.
        b.panel(x,y-.074,z+h*.239,w,.537*h,'wood')
        note('roller blinds')
    if not boarded and m in GLAZING:
        m=rooms(b,x,y,z) or m
    lit=m in ROOMS or m=='tv' or m in BORROWED or m=='darkwork'
    if m in BORROWED or m=='tv':
        blinds(b,x,y,z,w,h,m,mill)
        if m in BORROWED: curtain=False
    if lit and not boarded: note('illuminated panes')
    cols=R.choice([3,4,4,5]) if mill else (2 if R.random()>.48 else 1)
    rows=2 if not mill or h<1.2 else 3
    if lit and mill:
        for j in range(cols):
            for k in range(rows):
                b.panel(x+w*((j+.5)/cols-.5),y-.053,z+h*((k+.5)/rows-.5),w/cols,h/rows,m)
    elif lit or (not mill and (boarded or curtain)):
        b.panel(x,y-.052,z,w,h,m)
    elif not mill:
        rng=Random(352+counts['individual window openings'])
        for j in range(cols):
            for k in range(rows):
                b.panel(x+w*((j+.5)/cols-.5),y-.053,z+h*((k+.5)/rows-.5),
                        w/cols,h/rows,m if k==0 or rng.random()<.48 else 'cold')
    else:
        for k in range(cols):
            for l in range(rows):
                b.panel(x+w*((k+.5)/cols-.5),y-.053,z+h*((l+.5)/rows-.5),
                        w/cols,h/rows,m if R.random()<.49 else R.choice(GLAZING))
    if lit and mill and m not in BORROWED:
        if h>.775: bench_lights(b,x,z,w,h,y-.063,Random(SEED+counts['individual window openings']),m)
        # shelf, slant of the transom, and stored tins against a workroom
        q=R.uniform(.16,.35)*h
        b.panel(x,y-.071,z-q,w,.051,'iron')
        for j in range(R.randint(2,6)):
            size=R.uniform(.081,.21)*h
            b.panel(x+R.uniform(-.39,.39)*w,y-.072-j*.0004,z-q+size/2,.126,size,R.choice(SASH))
        if R.random()>.48:
            b.panel(x,y-.065,z+h*.417,w,h*.166,'cold')
    if curtain:
        note('drawn curtains')
        cloth=R.choice(['ochre','ash','oldred','flax','moss','coldgrey'])
        for side in (-1,1):
            size=R.uniform(.14,.37)*w
            u=x+side*w*.49
            b.face([(u,y-.066,z-h*.49),(u-side*size,y-.066,z-h*.49),
                    (u-side*size*.69,y-.066,z+h*.04),(u-side*size*1.15,y-.066,z+h*.49),
                    (u,y-.066,z+h*.49)],cloth)
            b.panel(u-side*size*.36,y-.069,z,.044,h,'stone')
    for k in range(1,cols):
        b.panel(x+w*(k/cols-.5),y-.078,z,.034 if mill else .047,h,trim)
    for k in range(1,rows):
        b.box(x,y-.087,z+h*(k/rows-.5),w+.026,.047,.039 if mill else .059,trim)
    for side in (-1,1):
        b.box(x+side*(w+.064)/2,y-.072,z,.064,.06,h+.08,trim)
        b.box(x,y-.073,z+side*(h+.053)/2,w+.133,.075,.053,trim)
    b.box(x,y-.113,z-h*.5-.105,w+.3,.239,.108,R.choice(['flax','ash','stone']))
    if not mill: b.box(x,y-.067,z+h*.5+.128,w+.30,.158,.144,R.choice(['ash','stone','flax']))
    if boarded:
        note('boarded windows')
        for i in range(4):
            c=z+h*(-.38+.25*i)
            b.beam((x-w*.55,y-.20,c),(x+w*.55,y-.20,c+R.uniform(-.09,.09)),h*.15,
                    R.choice(['wood','ochre','wood','stone']),cap=True)
        b.beam((x-w*.43,y-.295,z-h*.49),(x+w*.42,y-.295,z+h*.46),.106,'flax',cap=True)
        for v in (-.34,.34):
            b.box(x+v*w,y-.321,z+v*h,.084,.123,.067,'iron')

def flue_shader(key,length,opacity,phase,speed):
    # Two thin, coloured transmission surfaces bound a thinning ribbon of
    # coal smoke. Both faces use the same flow field. No volume integration.
    paint(key,(.25,.265,.288))
    s=Surface(key)
    uv=s.node('UVMap')
    uv.uv_map='TOWN_Draught'
    coords=uv.outputs['UV']
    split=s.node('SeparateXYZ',Vector=coords)
    distance=split.outputs[0]
    lateral=split.outputs[1]
    p=s.multiply(coords,(length,1.41 if length>7 else .879,1.))
    offset=s.node('VectorMath')
    offset.operation='ADD'
    s.set(offset.inputs[0],p)
    for f in (-2,124):
        t=f/24
        offset.inputs[1].default_value=(-t*speed,phase,.193*t)
        offset.inputs[1].keyframe_insert('default_value',frame=f)
    linear_keys(s.tree,'CoalFlow'+key)
    swirl=offset.outputs[0]
    curl=s.node('TexNoise',Vector=swirl,Scale=1.641,Detail=5.,Roughness=.589,Distortion=.519)
    noise=curl.outputs['Fac']
    wisp=s.noise(swirl,4.31,3,.643)
    cover=s.remap(s.math('ADD',noise,s.math('MULTIPLY',wisp,.401)),.493,.866,.127,1.0)
    # Zero opacity on the curved outer boundary, even seen from a rake.
    radius=s.math('ABSOLUTE',lateral,0)
    rate=s.remap(distance,.126,.986,opacity,.0)
    warping=s.math('MULTIPLY',s.math('SUBTRACT',noise,.48),.572)
    center=s.remap(s.math('ADD',radius,warping),.108,.976,1.,0.)
    center=s.math('MULTIPLY',center,s.remap(radius,.71,1.,1.,0.))
    center=s.math('MULTIPLY',center,s.remap(distance,.0,.055,.354,1.))
    falloff=s.math('MULTIPLY',center,rate)
    tint=s.mix((1.,1.,1.),(.093,.109,.162),s.math('MULTIPLY',falloff,cover))
    bs=s.node('BsdfTransparent',Color=tint)
    s.tree.links.new(bs.outputs[0],s.tree.nodes['Material Output'].inputs['Surface'])
    s.tree.nodes.remove(s.bs)

def wind_smoke(i,base_point,length,rise,throat,opacity):
    # Draw along -X in the same air as the pilot flag. The cross-section
    # starts inside the pot. Eddies slow and expand as they cool.
    key='Draught%02d'%i
    phase=1.631*i
    speed=1.372+.269*cos(phase)
    flue_shader(key,length,opacity,phase,speed)
    n,m=25,10
    b=Batch('ChimneySmoke%02d'%i,base_point)
    def field(f):
        for j in range(n+1):
            q=j/n
            t=.317*q+.683*q*q
            x=-length*t
            gust=gust_wave(f,13*t)
            a=phase+length*t*2.811-speed*f*.119
            z=rise*(.523*(1-exp(-t*8.7))+.477*t)
            z+=t**.71*(.22*sin(a)+.131*sin(a*1.417+phase)-.413*gust)
            y=.181*length*t+.191*t*sin(a*.73)
            r=throat+(.264*length)*t**.843*(1+.112*cos(a*1.219)+.083*sin(a*.52))
            slope=rise/length*(4.55*exp(-t*8.7)+.477)
            for k in range(m):
                theta=tau*k/m
                dz=r*sin(theta)/sqrt(1+slope*slope)
                yield (x+dz*slope,y+.581*r*cos(theta),z+dz)
    b.v=list(field(1))
    for j in range(n):
        for k in range(m):
            a=j*m+k
            c=j*m+(k+1)%m
            b.f.append((a,a+m,c+m,c))
            b.indices.append(b.slot.setdefault(key,len(b.slot)))
    ob=b.finish()
    uv=ob.data.uv_layers.new(name='TOWN_Draught')
    for loop in ob.data.loops:
        j,k=divmod(loop.vertex_index,m)
        q=j/n
        uv.data[loop.index].uv=(.317*q+.683*q*q,sin(tau*k/m))
    ob.visible_shadow=False
    ob.shape_key_add(name='TOWN_Still')
    keys=ob.data.shape_keys
    keys.name='TOWN_Billow%02d'%i
    keys.use_relative=False
    for f in range(5,126,4):
        pose=ob.shape_key_add(name='TOWN_Gust%d'%f,from_mix=False)
        pose.interpolation='KEY_LINEAR'
        pose.data.foreach_set('co',[k for v in field(f) for k in v])
    for f,t in ((1,0),(125,310)):
        keys.eval_time=t
        keys.keyframe_insert('eval_time',frame=f)
    linear_keys(keys,'BlownSmoke%d'%i)
    note('drifting flue plumes')


def chimney(b,i,u,v,z,wall,R):
    # Pots in pairs or threes, broad stone seats, terracotta crowns and soot-black flues
    n=(2,2,3,1,3,2,3,2)[i%8]
    w,d=.351*n+.21,.67
    height=R.uniform(.64,1.38)
    m=R.choice(['brick','oxide','ash',wall])
    b.box(u,v,z+height/2-.32,w,d,height+.84,m)
    b.box(u,v,z+.085,w+.105,d+.12,.128,'lead')
    for dz,extra in ((-.24,.067),(-.10,.186),(.026,.129)):
        b.box(u,v,z+height+dz,w+extra,d+extra,.127,R.choice([m,'ash','stone']))
    for j in range(n):
        a=u+(j-(n-1)/2)*.346
        p=z+height+.055
        t=p+R.uniform(.318,.63)
        color='tar' if i%2 and j==0 else R.choice(['oxide','pantile','brick','stone'])
        b.pole(a,v,p,t,.137,color,9,.118)
        b.pole(a,v,t-.079,t+.015,.145,color,9)
        b.pole(a,v,t+.014,t+.019,.111,'ink',9)
        note('chimney pots')
        if j==0: chimney_furniture(b,i,a,v,t)
        if i in (24,26,11,31) and j==n-1:
            h=.213 if i%2 and not j else 0.
            wind_smoke(i,(b.pos[0]+a,b.pos[1]+v,b.pos[2]+t+h),
                       {24:3.366,26:4.023,11:5.192,31:4.814}[i],1.703+.317*sin(i),.154,.748)
        if i%2 and not j and i not in (9,31):
            b.pole(a,v,t,t+.126,.087,'ink',6)
            b.pole(a,v,t+.124,t+.253,.185,'lead',8,.042)
            note('mixed chimney caps')

def aerial(b,x,y,z,i,R):
    tilted=i%3==1
    lean=R.choice([-.28,.24,-.19]) if tilted else R.uniform(-.034,.034)
    if tilted: note('crooked utility poles or aerials')
    p=Vector((x+lean,y,z+R.uniform(1.1,2.16)))
    b.beam((x,y,z-.4),p,.032,'iron')
    ang=R.uniform(-.66,.69)
    axis=Vector((cos(ang),sin(ang),R.uniform(-.19,.12)))
    cross=Vector((-sin(ang)*.69,cos(ang)*.69,.74)) if i%3 else Vector((0,0,1))
    b.beam(p-axis*.81,p+axis*.46,.024,'ink')
    n=R.randint(4,7)
    for k in range(n):
        t=p+axis*(.4-1.15*k/n)
        d=cross*(.414-.21*k/n)
        b.beam(t-d,t+d,.017,'iron')
    if i%2:
        b.beam(p-axis*.7,p-Vector((lean*.45,0,.72)),.014,'ink')
    note('television aerials')

def dormer(b,i,x,e,r,d,R,roof):
    y=R.uniform(.35,.85)
    w=R.uniform(1.14,1.49)
    h=e+y*2*r/d-.05
    top=h+1.29
    depth=(top-e)*d/(2*r)-y+.33
    b.box(x,y+depth/2,(top+h)/2,w,depth,top-h,R.choice(['ash','lead','flax','tar']))
    if (i%3):
        gable(b,x,y+depth/2,w,depth,top,.48,'ash',roof)
    else:
        b.box(x,y+depth/2-.05,top,w+.19,depth+.35,.17,'lead')
    seam_flashing(b,x,y,h+.19,top)
    window(b,x,y,h+.673,w-.28,.948,R.choice(ROOMS if R.random()<.19 else GLAZING),R.choice(['flax','iron','white']))
    note('dormers')

def gutter(b,w,e,R,slip=False,stone=False):
    y=-.215
    z=e-.146
    drop=R.uniform(.21,.36) if slip else R.uniform(.006,.039)
    v=R.choice([-.24,.11,.34])*w
    b.beam((-w/2-.1,y,z),(v,y,z-drop),.091,'iron',7,cap=True)
    b.beam((v,y,z-.03),(w/2+.09,y,z),.094,'iron',7,cap=True)
    if slip: note('slipped gutters')
    for j in range(1,int(w*1.2)):
        u=w*(j/int(w*1.2)-.5)
        b.beam((u,y-.062,z+.02),(u,-.01,z-.055),.036,'iron')
    for s in (-1,1) if stone else (R.choice([-1,1]),):
        x=s*(w*.5-.245)
        b.pole(x,-.119,.18,z-.29,.074,'iron',7)
        b.beam((x,-.119,z-.29),(x,y,z),.075,'iron',7)
        for j in range(3):
            b.box(x,-.105,.46+j*(e-.98)/3,.243,.21,.068,'lead')
        b.beam((x,-.119,.19),(x,-.31,.094),.083,'iron',7)
        note('cast downpipes')

def coursing(b,w,d,e,r,mat,R,front=True,origin=0):
    # Only the visible slopes. Vary the actual exposure by roof. Projecting lower
    # edges and half-bonded side laps break highlights into tile-width pieces.
    pantile=mat in ('pantile','oxide')
    def P(x,y,h):
        z=e+2*y*r/d+h
        return (x,y,z) if front else (origin-w/2+y,dock/2-x,z)
    dock=w
    slope=sqrt(1+(2*r/d)**2)
    pitch=R.uniform(.245,.299) if pantile else R.uniform(.18,.222)
    width=R.uniform(.259,.344)
    n=max(2,round((d*.5+.154)*slope/pitch))
    k=max(2,round((w+.27)/width))
    width=(w+.269)/k
    depth=(d*.5+.154)/n
    lead=mat=='lead'
    if lead:
        for j in range(1,int(w/.627)):
            u=-w/2+.627*j
            b.beam(P(u,-.129,.128),P(u,d/2,.128),.029,'stone')
        note('standing seam pitches')
        return
    for j in range(n):
        y=-.154+depth*j
        x=-w/2-.136
        while x<w/2+.129:
            v=width if not (j%2 and x<-w*.5 and not pantile) else width/2
            stop=min(w/2+.133,x+v)
            u,t=x+.003,stop-.003
            bend=R.uniform(-.009,.006)
            lift=R.uniform(.136,.148)
            if R.random()<.021:
                bend-=.062
                lift+=.017
            col=mat
            if R.random()<.039: col=R.choice(['tar','lead'] if not pantile else ['brick','oldred'])
            a=P(u,y+bend,lift)
            c=P(t,y+bend+R.uniform(-.009,.009),lift+.003)
            p=P(u,y+depth+.009,.112)
            q=P(t,y+depth+.008,.112)
            b.face([a,c,q,p],col)
            b.face([P(u,y+bend,.109),P(t,y+bend,.11),c,a],col)
            if pantile:
                b.face([a,P(u+.049,y+bend,lift+.041),P(u+.046,y+depth,.156),p],col)
                b.face([P(u+.049,y+bend,lift+.041),P(u+.097,y+bend,lift),
                        P(u+.094,y+depth,.113),P(u+.046,y+depth,.156)],col)
            x=stop
            note('overlapping pantiles' if pantile else 'laid roof slates')
    for j in range(int(w/.447)):
        x=-w*.5+.162+j*.447
        b.beam(P(x,d*.5,.12),P(x+.032,d*.5,.12),.127,'stone',7)
    for k in (-1,1):
        b.beam(P(k*w*.5,-.16,.091),P(k*w*.5,d*.5,.118),.081,'lead',5,cap=True)

def chimney_apron(b,x,y,e,r,d,R):
    for j in range(4):
        h=e+r+.147-2*r/d*(.625-.158*j)
        t=y-.517+.159*j
        for s in (-1,1):
            b.box(x+s*.489,t,h+.111,.126,.231,.209,'lead')
    b.box(x,y-.388,e+r+.06,1.152,.116,.259,'lead')

def seam_flashing(b,x,d,z,h):
    for s in (-1,1):
        b.box(x+s*.638,d+.024,z+.013,.15,.237,.18,'lead')
    b.box(x,d-.021,z,1.482,.093,.117,'lead')

def patch(b,w,d,e,r,R):
    u=R.uniform(-.28,.18)*w
    for j in range(R.randint(2,5)):
        px=u+R.uniform(-.27,.27)
        y=.19+j*.36
        a=R.uniform(.64,1.26)
        b.face([(x,t,e+2*r*t/d+.169) for x,t in ((px-a/2,y),(px+a/2,y),(px+a/2,y+.355),(px-a/2,y+.355))],
               R.choice(['lead','tar','stone']))
    note('patched slate sections')

def entrance(b,x,y,h,w,m):
    b.box(x,y-.057,h/2,w+.2,.15,h,'ink')
    b.box(x,y-.141,h*.446,w,.055,h*.892,m)
    for side in (-1,1):
        b.box(x+side*(w+.091)*.5,y-.122,h*.5,.094,.154,h,'ash')
        for j in range(2):
            b.panel(x+side*w*.227,y-.175,h*(.23+j*.429),w*.358,.34*h,'iron' if j else 'wood')
    b.box(x,y-.127,h,w+.32,.26,.132,'flax')
    b.box(x,y-.23,.076,w+.29,.465,.16,'stone')
    b.panel(x,y-.16,.943*h,w*.86,.069*h,'cold')

def roof_details(b,i,e,r,w,d):
    # House roof repairs, lead flashings, chimney braces and old cast skylights
    R=Random(SEED+225+i)
    def P(x,y,k): return (x,y,e+2*y*r/d+k)
    if i in ROOF_LIGHTS:
        x=R.choice([-1,1])*w*.209
        y=R.uniform(1.66,2.097)
        def sheet(u,v,t,k,mat):
            b.face([P(u+a,v+h,k) for a,h in ((-t,-t*1.19),(t,-t*1.19),(t,t*1.19),(-t,t*1.19))],mat)
        sheet(x,y,.494,.178,'lead')
        sheet(x,y,.411,.203,'ink')
        sheet(x,y,.354,.211,R.choice(['deep','cold']))
        for sign in (-1,1):
            b.beam(P(x+sign*.417,y-.509,.19),P(x+sign*.417,y+.509,.19),.039,'iron',5)
            b.beam(P(x-.442,y+sign*.487,.19),P(x+.442,y+sign*.487,.19),.044,'lead',5)
        b.beam(P(x,y-.402,.228),P(x,y+.432,.228),.027,'iron')
        b.beam(P(x-.397,y,.229),P(x+.397,y,.229),.024,'iron')
        note('cast skylights')
    # Flaking limewash just under the ridge, crown clips at the eaves
    for j in range(9):
        u=R.uniform(-w*.421,w*.41)
        v=R.uniform(.07,d*.463)
        for k in range(R.randint(2,7)):
            a=u+R.uniform(-.129,.139)
            c=v+R.uniform(-.067,.089)
            r0=R.uniform(.011,.064)
            b.face([P(a-r0,c,.161),P(a,c-.036,.16),P(a+r0,c-.014,.16),P(a+r0*.69,c+.024,.161)],
                   R.choice(['weather','weather','stone','lead']))
    if i%3==2:
        x=w*.318
        y=2.26
        z=P(x,y,.12)[2]
        b.pole(x,y,z-.181,z+.632,.083,'iron')
        b.pole(x,y,z+.591,z+.703,.146,'lead')
        b.pole(x,y,z+.709,z+.823,.133,'iron',8,.038)
        sheet_pts=[P(x+u,y+v,.167) for u,v in ((-.211,-.243),(.211,-.243),(.211,.244),(-.211,.244))]
        b.face(sheet_pts,'lead')
        note('roof vents')
    for j in range(13):
        u=w*(j/13-.467)
        b.box(u,-.063,e-.036,.103,.228,.165,'wood')
        b.box(u,-.18,e-.024,.061,.039,.094,'lead')

def gull_body(b,center,radii,m,slope=0,n=12,k=7):
    x,y,z=center
    a,c,d=radii
    rings=[]
    for j in range(k+1):
        p=pi*((j+.029)/(k+.058)-.5)
        t=a*sin(p)
        ring=[(x+t,y+c*cos(p)*cos(i*tau/n),z+t*slope+d*cos(p)*sin(i*tau/n)) for i in range(n)]
        if j: b.rings(rings[-1],ring,m,False)
        rings.append(ring)
    b.face(rings[0][::-1],m)
    b.face(rings[-1],m)

def resting_bird(i,origin,angle):
    # A sentry on a wet ridge cap. Legs and the folded wing stay put while
    # the head tracks down the street. Placements are well clear of LIFE gulls.
    b=Batch('RidgeRoost%d'%i,origin,angle)
    for s in (-1,1):
        b.beam((s*.031,s*.031,-.009),(-.026,s*.033,.124),.014,'ochre',6)
        b.beam((-.015,s*.031,.0),(.077,s*.047,.005),.012,'ochre',5)
    gull_body(b,(0,0,.191),(.232,.103,.123),'plume',.039)
    gull_body(b,(.143,0,.251),(.114,.089,.123),'plume',.228)
    for s in (-1,1):
        gull_body(b,(-.066,s*.061,.235),(.241,.061,.076),'birdgrey',-.068)
        gull_body(b,(-.257,s*.035,.247),(.138,.041,.035),'iron',-.205,10,5)
        b.face([(-.232,0,.233),(-.377,s*.074,.237),(-.376,0,.226)],'plume')
    body=b.finish()
    head=Batch('RoostLook%d'%i,(.153,0,.283))
    gull_body(head,(.024,0,.064),(.094,.079,.092),'plume')
    head.beam((.092,0,.054),(.224,0,.037),.036,'bill',7,.009,True)
    for s in (-1,1):
        gull_body(head,(.059,s*.072,.078),(.013,.011,.014),'ink',0,7,4)
    q=head.finish()
    q.parent=body
    R=Random(SEED+i)
    for f in range(-2,141,22):
        q.rotation_euler[2]=R.uniform(-1.041,.959)
        q.rotation_euler[1]=R.uniform(-.054,.597)
        for time in (f,f+15): q.keyframe_insert('rotation_euler',frame=time)
    q.animation_data.action.name='TOWN_Watch%d'%i
    note('roosting gulls')

def terrace(i,block):
    _,x,y,w,d,g,h=block
    R=Random(SEED+i)
    r=R.uniform(2.12,3.11)
    w-=.145
    e=h-g+R.uniform(-.28,.36)
    wall=R.choice(['lime','ash','ochre','brick','lime','ash'])
    roof=R.choice(['slate','slate','tar','lead','slate','pantile'])
    trim=R.choice(['white','flax','iron','white','lead'])
    b=Batch('Terrace%02d'%i,(x,y-d/2+R.uniform(-.29,.46),g))
    b.box(0,d/2,e/2-.01,w,d,e+.02,wall)
    gable(b,0,d/2,w,d,e,r,wall,roof,True)
    for side in (-1,1):
        b.beam((w*.5*side,-.12,e-.08),(w*.5*side,d*.5,e+r+.13),.143,'stone',4,cap=True)
    b.box(0,-.034,.297,w,.09,.61,'stone')
    tiled=-12<x<49
    if tiled: coursing(b,w,d,e,r,roof,Random(SEED+i*13))
    if i in PATCHED: patch(b,w,d,e,r,R)
    if tiled:
        roof_details(b,i,e,r,w,d)
        roof_mending(b,i,e,r,w,d)
    for index,u,angle in PERCH:
        if i==index:
            resting_bird(i,(x+u,b.pos[1]+d/2,g+e+r+.222),angle)
    n=3 if e>6.75 else 2
    opening=R.choice([-1,0,1])
    ww=R.uniform(.888,1.119)
    for k in range(n):
        for j in range(3):
            if k==0 and j==opening+1:
                entrance(b,(j-1)*1.738,0,min(2.24,e/n-.11),1.02,R.choice(SASH))
                continue
            m='tv' if (i,k,j)==(11,n-1,0) else R.choice(ROOMS if R.random()<.146 else GLAZING)
            window(b,(j-1)*1.738,0,(k+.527)*e/n,ww,min(1.38,e/n*.55),m,trim,
                   curtain=(m=='tv' or R.random()<.275))
    # The stair window in the gable catches sky from the cross alley.
    side=1 if x<0 else -1
    wing=Batch('Stair%02d'%i,(x+side*w*.5,b.pos[1]+d*.5,g),side*pi/2)
    for j in range(2):
        window(wing,.7*j,0,e-1.3+2.1*j,.748,.987,R.choice(GLAZING),trim)
    wing.finish()
    for k in range(DORMERS[i]):
        dormer(b,i,(k-(DORMERS[i]-1)/2)*2.51+R.uniform(-.25,.25),e,r,d,R,roof)
    u=(w*.5-.618)*(-1 if i%3 else 1)
    chimney(b,i,u,d/2,e+r,wall,R)
    chimney_apron(b,u,d/2,e,r,d,R)
    if i not in NO_TV_AERIAL: aerial(b,u*.777,d/2-.319,e+r,i,R)
    gutter(b,w,e,R,i in (9,11,14,26))
    b.finish()
    note('terraced houses')


# Merchant facades -----------------------------------------------------

# Painted letter outlines in a 4 x 7 sign-writer's grid. Each line is a brush stroke.
GLYPHS={
 'A':'002740 1131','B':'00073746453303 3342413000','C':'4637170601103041',
 'D':'00072745422500','E':'47070040 0333','F':'470700 0333','G':'46371706011030414323',
 'H':'0007 4047 0343','I':'1030 2027 1737','J':'4741301002',
 'K':'0007 0247 1340','L':'070040','M':'0007234740','N':'00074047',
 'O':'103041463717060110','P':'00073746453303','Q':'103041463717060110 2240',
 'R':'00073746453303 2340','S':'4637170605143241301001','T':'0747 2720',
 'U':'070110304147','V':'072047','W':'0710233047','X':'0740 0047',
 'Y':'072347 2320','Z':'07470040','4':'3037 370242','0':'103041463717060110',
 '1':'062720 1030','2':'0617374645030040','3':'073746453313 3342413000',
 '5':'4707033342413000','6':'4637170601103041423303','7':'074710','8':'1030414233130406173746453313020110',
 '9':'4037170605143444',' ':'', '-':'0333'}
def lettering(b,x,y,z,w,h,text,m,seed,weight=.13):
    R=Random(SEED+seed)
    dx=min(w/len(text),h*.99)
    thick=min(dx*.208,h*weight)
    for i,c in enumerate(text.upper()):
        ox=x+dx*(i-.5*(len(text)-1))
        oz=z+R.uniform(-.012,.012)*h
        for path in GLYPHS[c].split():
            pts=[(ox+dx*(int(a)-2)*.144,oz+(int(t)/7-.5)*h*.89) for a,t in zip(path[::2],path[1::2])]
            for (u,v),(s,t) in zip(pts,pts[1:]):
                r=thick*.5
                f=r/max(.001,sqrt((s-u)**2+(t-v)**2))
                ax,az=(s-u)*f,(t-v)*f
                y-=.00008
                b.face([(u-ax*.69+az,y,v-az*.69-ax),(s+ax*.69+az,y,t+az*.69-ax),
                        (s+ax*.69-az,y,t+az*.69+ax),(u-ax*.69-az,y,v-az*.69+ax)],m)

def fascia(b,x,y,z,w,h,text,i,m='moss'):
    b.box(x,y,z,w,.112,h,m)
    for side in (-1,1):
        b.box(x,y-.073,z+side*(h-.031)/2,w+.065,.046,.045,'lead')
        for j in (-1,1): b.panel(x+j*(w/2-.102),y-.064,z+side*(h*.33),.045,.043,'iron')
    lettering(b,x,y-.067,z,w-.28,h*.715,text,'sign',i,.162)
    note('faded wall signs')

def opening_shutter(wall,x,w,h,m):
    # Only the last bay of the ice works is opening. Slats disappear under the
    # roller, including at intermediate subframes. Fixed head box and stop rails.
    wall.box(x,-.243,h+.14,w+.217,.491,.405,'lead')
    wall.box(x,-.491,h+.015,w+.201,.069,.062,'iron')
    for u in (-1,1):
        wall.box(x+u*(w-.051)/2,-.169,h*.5,.096,.202,h+.025,'granite')
        wall.box(x+u*(w-.113)/2,-.281,h*.5,.062,.071,h+.017,'iron')
    # Shallow recess with a borrowed strip of light and silhouettes of stacked trays.
    wall.panel(x,-.070,h*.475,w-.12,h*.94,'ink')
    wall.panel(x-w*.048,-.077,1.083,w*.812,.809,'darkwork')
    wall.panel(x-.231,-.081,1.321,w*.527,.044,'milk')
    for u in (-1,1):
        wall.panel(x+u*.277,-.085,1.091,.057,.82,'iron')
    R=Random(SEED+127)
    for j in range(3):
        v=x+(j-1)*w*.28
        for k in range((4,2,3)[j]):
            u=v+R.uniform(-.046,.042)
            a=.132+.259*k
            mat=R.choice(['wood','ochre','moss','coldgrey'])
            wall.box(u,-.104,a,.623,.031,.246,mat)
            wall.panel(u,-.124,a+.056,.169,.053,'ink')
            wall.panel(u,-.126,a+.112,.652,.036,'flax')
            for s in (-1,1): wall.panel(u+s*.233,-.128,a,.079,.234,'wood')
            note('transit boxes')
    for j in range(5):
        wall.panel(x+.667+.06*j,-.083,1.257,.047,R.uniform(.306,.637),'iron')
    wall.box(x,-.164,.046,w-.069,.489,.092,'stone')
    local=(wall.pos[0]+x,wall.pos[1]-.183,wall.pos[2])
    b=Batch('IceShutter',local)
    n=30
    pitch=(h-.107)/n
    for j in range(n):
        p=.143+pitch*(j+.5)
        b.box(0,0,p,w-.119,.067,pitch*.998,m if j not in (4,25) else 'coldgrey')
        b.box(0,-.04,p+.018,w-.115,.033,.023,'iron')
    b.box(0,-.009,.126,w-.102,.119,.107,'iron')
    b.box(.03,-.086,.143,.34,.055,.045,'lead')
    b.box(.03,-.097,.226,.15,.052,.153,'iron')
    b.box(.03,-.132,.227,.047,.032,.063,'flax')
    door=b.finish()
    door.shape_key_add(name='TOWN_RolledDown')
    keys=door.data.shape_keys
    keys.name='TOWN_Haul'
    keys.use_relative=False
    for j in range(1,25):
        t=1.578*j/24
        pose=door.shape_key_add(name='TOWN_Up%02d'%j,from_mix=False)
        pose.interpolation='KEY_LINEAR'
        pose.data.foreach_set('co',[k for x,y,z in b.v for k in
                                   (x,y,min(z+t,h+.049+.073*z))])
    for frame,t in ((1,0),(23,0),(30,25),(36,26),(53,86),(61,98),(67,99),(89,180),(109,236),(114,240),(121,239)):
        keys.eval_time=t
        keys.keyframe_insert('eval_time',frame=frame)
    keys.animation_data.action.name='TOWN_WindingOpen'
    note('rising roller shutter')
    note('illuminated panes')

def freight(b,x,w,h,m,R,repair=False,roller=False,lifting=False):
    b.box(x,-.025,h/2,w+.11,.075,h+.05,'ink')
    b.box(x,-.06,h+.092,w+.426,.311,.195,'stone')
    for s in (-1,1):
        b.box(x+s*(w+.134)/2,-.067,h/2,.136,.226,h+.062,'stone')
        b.box(x+s*(w+.134)/2,-.112,.307,.209,.225,.618,'iron')
    if lifting:
        opening_shutter(b,x,w,h,m)
    elif roller:
        b.panel(x,-.081,h/2,w,h,m)
        for j in range(1,25):
            b.box(x,-.099,h*j/25,w-.06,.054,.036,'iron')
        b.box(x,-.146,h+.125,w+.29,.279,.302,'lead')
        b.box(x,-.163,.128,w,.135,.182,'ink')
    else:
        for s in (-1,1):
            colour='coldgrey' if repair and s==1 else m
            u=x+s*w*.25
            b.box(u,-.094,h*.5,w*.493,.064,h-.073,colour)
            for j in range(7):
                px=u+(j-3)*w*.067
                b.panel(px,-.129,h*.5,.013,h-.112,'tar')
            for z in (.155,h*.56,h-.123):
                b.box(u,-.146,z,w*.485,.063,.162,colour)
                b.box(u+s*w*.124,-.189,z,w*.245,.049,.063,'iron')
            b.beam((u-s*w*.199,-.143,.21),(u+s*.19*w,-.143,h*.545),.087,colour,4,cap=True)
            b.beam((u+s*.19*w,-.145,h*.605),(u-s*.19*w,-.145,h-.16),.091,colour,4,cap=True)
            b.box(x+s*.115,-.199,1.087,.123,.071,.224,'iron')
        b.box(x,-.229,1.125,.478,.045,.066,'lead')
        if repair: note('mismatched replacement doors')
    note('freight doors')

def hoist(b,x,z,length,R):
    # Cast iron knee, projecting I-section and pulley cheeks
    b.box(x,-.103,z-.364,.234,.16,.929,'iron')
    b.box(x,-length*.5,z,.078,length,.22,'oxide')
    for k in (-1,1):
        b.box(x,-length*.5,z+k*.098,.181,length+.015,.042,'iron')
    b.beam((x,-.073,z-.755),(x,-length*.742,z-.057),.066,'iron')
    b.box(x,-length+.134,z-.15,.144,.254,.149,'lead')
    b.beam((x-.125,-length+.128,z-.229),(x+.125,-length+.128,z-.229),.118,'iron',9,cap=True)
    drop=R.uniform(.48,1.299)
    for s in (-1,1):
        b.beam((x,-length+.127+s*.095,z-.254),(x+.026,-length+.128+s*.045,z-.24-drop),.017,'ink')
    b.box(x+.026,-length+.128,z-.29-drop,.111,.166,.141,'rust')
    b.beam((x+.026,-length+.127,z-.333-drop),(x+.033,-length+.128,z-.523-drop),.031,'iron')
    b.beam((x+.033,-length+.128,z-.523-drop),(x+.13,-length+.128,z-.48-drop),.035,'iron')
    note('gable hoists')

def lantern(b,x,y,z,w,d,R):
    # longitudinal clerestory at the ridge
    b.box(x,y,z,w,d,1.146,'iron')
    gable(b,x,y,w,d,z+.573,.355,'lead','lead')
    for s in (-1,1):
        b.box(x+s*w*.503,y,z+.247,.039,d-.126,.459,'cold')
        for j in range(8):
            b.box(x+s*w*.506,y+d*(j/8-.5),z+.253,.084,.052,.531,'iron')
    window(b,x,y-d*.5,z+.248,w-.24,.439,R.choice(['cold','coal','deep','milk']),'iron',True)
    note('roof lanterns')

def vent(b,x,z,r):
    b.beam((x,-.014,z),(x,-.141,z),r,'ash',16,cap=True)
    b.beam((x,-.141,z),(x,-.149,z),r*.779,'ink',16,cap=True)
    for j in range(-3,4):
        t=j*.195
        b.box(x,-.17,z+t*r,r*2*sqrt(.775**2-t*t),.085,.061,'lead')
    note('louvred oculi')

def barge(b,x,w,e,r,m):
    # salt-streaked rake fascia, stepped corbels and a drip cap along the gable
    for side in (-1,1):
        b.beam((x,-.18,e+r+.041),(x+side*(w*.5+.19),-.18,e-.35*r/w),.133,m,4,cap=True)
        b.beam((x,-.175,e+r+.14),(x+side*(w*.5+.16),-.175,e+.089-.35*r/w),.049,'lead')
        for k in range(2):
            b.box(x+side*(w*.5-.131),-.109,e-.12-.132*k,.56-.137*k,.299-.072*k,.141,m)

def canopy(b,x,w,z,m):
    b.rings(*[[(x+i,y,z+.18*y+k) for i,y in ((-w/2,-.901),(w/2,-.901),(w/2,.009),(-w/2,.009))]
              for k in (-.066,.011)],m)
    for s in (-1,1):
        u=x+s*(w*.5-.143)
        b.beam((u,-.041,z+.48),(u,-.863,z-.176),.036,'iron')
        b.beam((u,-.026,z-.065),(u,-.915,z-.23),.048,'iron')
    b.box(x,-.918,z-.231,w+.075,.098,.109,'iron')
    note('loading canopies')

def leanto(b,x,y,w,R):
    top=R.uniform(1.86,2.2)
    for j in (-1,1):
        u=x+j*w*.44
        b.beam((u,y-.945,.001),(u+.117,y-.975,top-.316-.25*j),.095,'wood')
    for i in range(7):
        u=x+w*(i-3)/7
        k=top-(.101 if i==1 else 0)
        b.rings(*[[(u+t,y+a,k+v+.341*a-.438*t-(.49 if i>3 and a<0 else 0))
                   for t,a in ((-w/14,-1.18),(w/14,-1.18),(w/14,.017),(-w/14,.017))]
                  for v in (0,.071)],R.choice(['lead','oxide','iron']))
    b.beam((x-w*.47,y-1.03,top-.385),(x+w*.501,y-.91,top-.854),.086,'wood')
    for i in range(12):
        if i in (4,5,10): continue
        u=x+w*(i-5.5)/12
        b.beam((u-.086,y-.14,0),(u,y-.36,top-R.uniform(.39,.83)),.116,'wood')
    note('collapsed sheds or lean-tos')

def office_clock(b,x,z):
    # Five minutes before the seven o'clock bell. An enamel dial in cast iron.
    for y,q,r,mat in ((-.025,-.173,.655,'iron'),(-.166,-.213,.613,'lead'),
                      (-.214,-.223,.566,'white')):
        b.beam((x,y,z),(x,q,z),r,mat,36,cap=True)
    shell_ring(b,x,-.206,z,.587,.044,'iron',32,6)
    for i in range(12):
        a=tau*i/12
        b.beam((x+.409*sin(a),-.234,z+.409*cos(a)),(x+.507*sin(a),-.235,z+.507*cos(a)),
               .032 if i%3 else .043,'ink')
    for hours,length,r in ((6+55/60,.301,.051),(11,.436,.031)):
        a=hours*tau/12
        b.beam((x-.092*sin(a),-.259,z-.092*cos(a)),(x+length*sin(a),-.261,z+length*cos(a)),
               r,'ink',6,.025,True)
    b.beam((x,-.264,z),(x,-.31,z),.058,'oxide',10,cap=True)
    note('harbour office clock')

def keystones(b,u,z,w,mat):
    # Flat jack arch over the casement, with a taller centre key
    pitch=w/11
    for j in range(11):
        c=(j-5)*pitch
        h=.226 if j!=5 else .289
        pts=[(u+c+.46*pitch,z),(u+c-.46*pitch,z),
             (u+(c-.45*pitch)*1.146,z+h),(u+(c+.45*pitch)*1.146,z+h)]
        b.rings(*[[(x,y,t) for x,t in pts] for y in (-.114,-.003)],
                'stone' if j==5 else mat)
    note('jack arches')

def slats(b,u,w,e,r,mat,R):
    # Vertical weatherboards tucked up into the gable triangle
    n=round((w-.052)/.189)
    d=(w-.052)/n
    for j in range(n):
        a=u+(j-.5*n)*d+.004
        c=a+d-.009
        t=e+r*(1-abs(a-u)*2/w)
        h=e+r*(1-abs(c-u)*2/w)
        y=-.029-R.uniform(0,.018)
        b.face([(a,y,e-.026),(c,y,e-.026),(c,y,h),(a,y,t)],R.choice([mat,mat,mat,mat,'wood']))
        b.beam((c,y,e-.034),(c,y,h),.014,'iron')
        if j%6==1:
            b.box(c,y-.005,e+.081,.057,.016,.061,'iron')
    b.box(u,-.054,e-.031,w,.106,.134,'iron')
    note('boarded pediments')

def store_vent(b,x,z):
    # A square fan in a deep sheet-metal weather hood.
    b.box(x,-.082,z,.693,.181,.72,'lead')
    b.beam((x,-.181,z),(x,-.202,z),.303,'ink',18,cap=True)
    shell_ring(b,x,-.193,z,.288,.027,'iron',17,5)
    for j in range(6):
        a=tau*j/6
        b.face([(x+p*cos(k),-.214,z+p*sin(k)) for p,k in
                ((.043,a),(.243,a+.16),(.247,a+.628),(.049,a+.408))],'lead')
    b.box(x,-.196,z+.371,.841,.428,.077,'iron')
    for j in (-1,0,1):
        b.box(x+.128*j,-.24,z,.021,.031,.55,'iron')
    note('ventilation fans')

def service_box(b,x,z,R,shade):
    # Porcelain fuses in a folded steel cabinet. Conduit to roof height.
    b.box(x,-.123,z,.419,.231,.518,shade)
    b.box(x,-.249,z,.346,.036,.433,'lead')
    b.box(x+.128,-.278,z,.047,.034,.142,'tar')
    b.box(x,-.139,z+.277,.474,.305,.046,'iron')
    b.panel(x,-.271,z+.109,.212,.111,'flax')
    for i in (-1,1):
        a=x+.094*i
        b.pole(a,-.11,.361,z-.215,.025,'iron',6)
        b.pole(a,-.11,z+.245,z+1.146,.029,'lead',6)
        b.beam((a,-.11,z+1.146),(a,-.126,z+1.389),.034,'iron',5)
        b.pole(a,-.121,z+1.383,z+1.536,.054,'flax',6)
    note('service cupboards')

def wall_bills(b,x,z,R):
    b.box(x,-.07,z,.858,.145,.973,'wood')
    b.panel(x,-.148,z,.766,.888,'ink')
    for s in (-1,1):
        b.box(x+s*.411,-.152,z,.066,.072,1.032,'ash')
        b.box(x,-.15,z+s*.467,.897,.08,.071,'ash')
    for j in range(8):
        u=x+.351*((j%2)-.5)+R.uniform(-.055,.039)
        v=z+.193*(j//2-1.5)+R.uniform(-.064,.045)
        w=R.uniform(.15,.292)
        t=-.157-.003*j
        b.panel(u,t,v,w,.203,R.choice(['flax','white','ash','oldred']))
        for k in range(3):
            b.panel(u,t-.001,v+.023+.04*k,w*R.uniform(.39,.88),.019,'iron')
    note('tide and auction notices')

def hinged_shutter(b,x,z,w,h,s,shade,angle):
    # Width along the open leaf. Original falling hinges at the window jamb
    ax,ay=cos(angle)*s,-sin(angle)
    def p(t,k): return (x+t*ax,-.139+t*ay,z+k)
    b.box(*p(.5*w,0),w,.081,h,shade,-s*angle)
    for j in range(6):
        px,py,pz=p(w*(j+.5)/6,0)
        b.box(px,py-.044,pz,.012,.022,h*.987,'ink',-s*angle)
    for t in (-1,1):
        px,py,pz=p(.498*w,h*.382*t)
        b.box(px,py-.061,pz,w*.968,.087,.092,shade,-s*angle)
        b.box(*p(.017,h*.393*t),.112,.121,.158,'iron')
    a=Vector(p(.019,-.388*h))
    q=Vector(p(w*.988,.399*h))
    b.beam(a-Vector((0,.071,0)),q-Vector((0,.071,0)),.065,shade)
    note('shutters on strap hinges')

def shopfit(b,i,w,d,e,r,R):
    if i==6:
        office_clock(b,0,e+.959)
        for s in (-1,1):
            x=s*1.566
            lettering(b,x,-.015,e+.418,.983,.374,'18' if s<0 else '96','ghost',i)
            b.box(x,-.038,e+.149,.787,.084,.041,'stone')
            for j in range(7):
                u=(w*.5-.125)*s
                b.box(u,-.122,.919+.656*j,.321+.123*(j%2),.112,.28,'ash')
            keystones(b,s*2.112,e-.129,1.487,'ash')
        keystones(b,0,e-.129,1.487,'ash')
        wall_bills(b,-1.128,1.623,R)
        service_box(b,1.152,1.315,R,'moss')
        note('large old paint ghosts')
    elif i==7:
        for s in (-1,1):
            keystones(b,s*w*.242,e-.205,w*.344,'oldred')
        b.box(0,-.103,e*.5,.309,.19,e,'oxide')
        b.box(0,-.132,.409,.395,.293,.845,'granite')
        b.box(0,-.174,e-.223,.487,.384,.373,'brick')
        b.beam((-.109,-.233,e-.633),(.109,-.233,e-.987),.047,'iron')
        b.beam((.109,-.233,e-.633),(-.109,-.233,e-.987),.047,'iron')
        for s in (-1,1):
            b.box(s*(w*.5-.041),-.11,e/2,.169,.231,e+.15,'brick')
    elif i in (0,4,8,10):
        if i==8:
            slats(b,0,w,e,r,'wood',R)
            for s in (-1,1):
                b.beam((s*.144,-.1,e+r-.127),(s*(w*.5-.2),-.1,e-.009),.089,'iron',4,cap=True)
            b.box(0,-.095,e+r-.717,.196,.134,1.26,'iron')
            b.box(0,-.121,e+r-.446,.619,.123,.561,'lead')
            lettering(b,0,-.191,e+r-.419,.567,.298,'4','ink',17)
            for s in (-1,1):
                hinged_shutter(b,s*w*.327-s*(w*.0945+.114),e-.872,.687,1.371,-s,'moss',1.184)
            service_box(b,-2.018,1.72,R,'iron')
        else:
            store_vent(b,-w*.281,2.905)
        for s in (-1,1):
            for j in range(4):
                z=1.186+1.167*j
                b.box(s*(w*.5-.396),-.093,z,.118,.141,.117,'lead')
                b.pole(s*(w*.5-.396),-.121,z-.578,z+.598,.029,'iron',6)
    elif i in (2,5,9):
        b.box(0,-.149,e-.092,w+.058,.237,.106,'tar')
        b.box(0,-.109,e-.022,w+.024,.192,.071,'lead')
        for s in (-1,1):
            hinged_shutter(b,s*w*.327+s*(w*.0945+.087),e-.872,.713,1.011,s,'wood',1.459)
            b.box(s*w*.327,-.152,e-1.456,w*.224,.32,.133,'iron')
        wall_bills(b,w*.321,1.175,R)

def bench_lights(b,x,z,w,h,y,R,season):
    # Detail behind the lit high panes: enamel task lamp, weights, bottles, tool rack.
    a=x+R.uniform(-.228,.164)*w
    if season=='milk':
        b.panel(x,y,z+h*.365,w*.644,.036,'milk')
        b.panel(x,y,z+h*.404,w*.71,.051,'stone')
        b.panel(x+w*.326,y,z-h*.111,w*.218,h*.267,'lead')
        b.panel(x+w*.336,y-.004,z-h*.123,w*.141,h*.198,'flax')
        return
    if season=='bar': return
    length=R.uniform(.097,.23)*h
    b.panel(a,y,z+h*.41,.016,length,'ink')
    v=z+h*.41-length*.5
    b.face([(a-.172,y,v-.071),(a+.172,y,v-.071),(a+.058,y,v+.049),(a-.053,y,v+.049)],'iron')
    b.panel(a,y-.001,v-.098,.188,.049,'galley')
    k=x+w*R.choice([-.318,.308])
    b.panel(k,y,z-h*.231,.356,.038,'wood')
    for j in range(3):
        px=k+.107*(j-1)
        pz=z-h*.214
        height=R.uniform(.096,.163)
        m=R.choice(['moss','wood','ink','oldred'])
        b.panel(px,y-.001,pz+height*.45,.064,height,m)
        b.panel(px,y-.001,pz+height,.033,.053,m)
    note('pendants behind glazing')

def wall_age(b,i,w,e,m,R):
    # Wall ties, lime scars in the old holes and the little ferric runs at fixings.
    # Leave the clock end alone where the dressed stone quoins stand proud.
    for side in (-1,1):
        u=side*(w/2-.428)
        if i in (0,1,3,6,8,9,10): u=side*(w/2-.491)
        z=e-R.uniform(.498,.927)
        for s in (-1,1):
            b.beam((u-.11,-.058,z-.151*s),(u+.11,-.058,z+.151*s),.034,'iron',4,cap=True)
        b.beam((u,-.012,z),(u,-.13,z),.057,'lead',7,cap=True)
        for k in range(6):
            x=u+R.uniform(-.072,.073)
            length=R.uniform(.109,.593)
            b.face([(x,-.012,z),(x+.029,-.012,z-.041),(x+.015,-.012,z-length)],'wash')
        note('masonry anchors')
    if m=='brick': return
    # Moisture blisters are densest round the jambs.
    for j in range(16):
        x=R.uniform(-.46,.46)*w
        z=R.uniform(.707,e-.24)
        for k in range(R.randint(4,9)):
            t=x+R.uniform(-.121,.121)
            h=z+R.uniform(-.174,.197)
            y=-.006-.00036*k
            r=R.uniform(.017,.076)
            b.face([(t-r*.526,y,h-r*.53),(t+r*.696,y,h-r*.237),
                    (t+r,y,h+.602*r),(t+r*.257,y,h+1.091*r),(t-r,y,h+.61*r)],
                    R.choice(['wash','granite','stone','ash']))

def marking(b,i,d,e):
    # Previous use of each shed can still be made out on the return elevation.
    t={2:'SALT  STORE',8:'NORTH  CURE',10:'ICE  DEPOT'}[i]
    lettering(b,0,-.023,min(1.663,e-.798),d*.916,.681,t,'ghost',i)
    b.panel(0,-.017,.947,d*.826,.048,'ghost')
    note('large old paint ghosts')

def shaft_vent(b,u,v,z,height,width):
    # Galvanised Venturi cowl with a rain skirt and visible daylight under the lid
    t=z+height
    b.pole(u,v,z-.41,t,width*.617,'lead',12)
    b.pole(u,v,z-.117,z+.105,width,'iron',12,width*.738)
    b.pole(u,v,t-.296,t-.175,width*.629,'iron',12,width*.875)
    for j in range(4):
        a=j*pi/2
        b.pole(u+cos(a)*width*.754,v+sin(a)*width*.754,t-.18,t+.146,.027,'iron',5)
    b.pole(u,v,t+.019,t+.211,width*1.25,'lead',14,width*.511)
    b.pole(u,v,t+.013,t+.064,width*1.26,'iron',14)
    b.pole(u,v,t-.169,t-.112,width*.91,'stone',12)
    note('extractor cowls')

def yard_fittings(b,i,w,d,e,r,style):
    # Changes in the cladding mark the modernisation of the curing houses.
    if i in (2,5,9):
        for k in range(2 if i==5 else 1):
            shaft_vent(b,-w*.318+.772*k,d*.484,e+r,.86+.469*k,.298)
    if i in (7,11):
        shaft_vent(b,w*.25,d*.721,e+r,1.138,.316)
    if i in (0,2,3,7,8,11):
        # Secondary feed clipped along each eave, with a bell-shaped junction box
        u=w*.5-.326
        for k in range(3):
            z=e-.198-.093*k
            x1=-u if k==0 else .197
            x2=u-.108
            mid=(x1+x2)*.5
            b.beam((x1,-.242,z),(mid,-.25,z-.089),.013,'iron')
            b.beam((mid,-.25,z-.089),(x2,-.231,z-.017),.014,'tar')
        b.box(u-.121,-.179,e-.296,.197,.195,.244,'iron')
        b.box(u-.121,-.263,e-.228,.176,.061,.073,'lead')
        for k in range(6):
            x=-u+k*(u*2)/6
            b.box(x,-.218,e-.206,.033,.119,.166,'lead')
        note('eaves cable runs')
    if i in (5,7,8,9):
        # Repaired end of the jack rafters. The sawtooth sheds have alternating
        # red and black oxide on the worn tiles at the verge.
        roofs=2 if style=='split' else 1
        for k in range(roofs):
            if style=='long':
                for j in range(21):
                    u=w*((j+.5)/21-.5)
                    b.box(u,-.097,e-.154,.088,.318,.194,'wood')
                    b.box(u,-.247,e-.124,.084,.059,.082,'iron')
            else:
                for s in (-1,1):
                    for j in range(10):
                        t=(j+.452)/10
                        x=w/roofs*((k-.5*(roofs-1))+.497*t*s)
                        z=e+r*(1-t)
                        b.box(x,-.166,z-.094,.091,.117,.153,'wood')
                        b.box(x,-.283,z+.043,.052,.042,.044,'lead')
            note('patched rafter sets')
    if i==8:
        # Pair of old soot-black jack stays on the hot side of the freight door.
        for j in range(2):
            v=1.914+2.516*j
            b.pole(-w*.5-.194,v,.091,e+1.147,.112,'iron',9)
            for k in range(4):
                b.box(-w*.5-.113,v,.624+1.416*k,.354,.175,.086,'lead')
            b.pole(-w*.5-.194,v,e+1.133,e+1.254,.214,'lead',10,.071)
            note('net loft flues')

def works(i,block):
    kind,x,y,w,d,g,h=block
    store=kind=='store'
    if store:
        w,d=d,w
        b=Batch('IcePlant%02d'%i,(x-d/2,y,g),-pi/2)
        style,r,m='split',1.4,'ash'
    else:
        style,r,st,m=WHARF[i]
        b=Batch('Works%02d'%i,(x,max(y-d/2+st,52.83),g))
        d=min(d,(59.33 if i in (8,9) else 60.348)-b.pos[1])
    e=h-g
    b.box(0,d/2,e/2-.005,w,d,e+.01,m)
    n=2 if style=='split' else 1
    R=Random(SEED+143+i+100*store)
    b.box(0,-.027,.314,w,.101,.648,'granite')
    for side in (-1,1):
        b.box(side*(w/2-.109),-.041,e*.5,.23,.158,e-.012,'stone' if i%3 else 'ash')
    for j in range(n):
        u=(j-(n-1)/2)*w/n
        gable(b,u,d/2,w/n,d,e,r,m,ROOFS[i],style=='long')
        if not store and 4<=i<=10:
            tile_rng=Random(SEED+732+i*41+j)
            if style=='long':
                coursing(b,w,d,e,r,ROOFS[i],tile_rng)
            else:
                coursing(b,d,w/n,e,r,ROOFS[i],tile_rng,False,u)
        if style!='long':
            barge(b,u,w/n,e,r,'ash' if i%2 else 'iron')
            if style=='split' or i in (0,10): vent(b,u,e+r*.479,min(r*.217,.413))
        if (store or i in LANTERNS) and not j:
            lantern(b,u if style!='long' else w*.17,d*.565,e+r,1.415,2.753,R)
    # South works have separate shop windows and merchant doors.
    if store:
        for k in range(6):
            window(b,(k-2.5)*w*.16,0,e-1.16,1.794,1.359,R.choice(GLAZING+['milk']),'iron',True)
        for j in (-1,1):
            freight(b,j*w*.227,4.22,2.779,'coldgrey',R,roller=True)
            canopy(b,j*w*.227,4.424,3.08,'lead')
        fascia(b,0,-.193,e-.223,5.8,.629,'ICE  0'+str(i+1),i)
    else:
        if i==6: # the office
            for j in (-1,0,1):
                window(b,j*2.112,0,e-.914,1.331,1.322,('deep','cold','milk')[j+1],'flax',True)
            for s in (-1,1):
                window(b,s*2.117,0,1.466,1.492,1.337,'tea' if s==1 else 'cold','moss',True)
            entrance(b,0,0,2.307,1.178,'moss')
            fascia(b,0,-.16,2.709,5.71,.594,FRONT_SIGNS[i],i)
            canopy(b,0,1.998,2.38,'moss')
        elif style=='split':
            for k in (-1,1):
                u=k*w*.242
                window(b,u,0,e-.739,w*.328,.915,
                       ('cold' if k==1 else 'tea') if i==7 else R.choice(GLAZING),'iron',True,
                        boarded=k==1 and i in BOARD_UP)
                freight(b,u,w*.369,e-1.621,'moss' if i==7 else 'lead',R,
                        i in REPLACEMENTS and k==-1,roller=k==1,lifting=i==7 and k==1)
                hoist(b,u-.462,e+.207,1.127,R)
            for u in (-1,1):
                b.box(u*w*.219,-.265,e-1.516,.081,.552,.117,'iron')
            fascia(b,0,-.548,e-1.514,w*.613,.461,FRONT_SIGNS[i],i,'oxide')
        else:
            high=e>4.45
            width=w*.377
            for k in (-1,1):
                window(b,k*w*.327,0,e-.872,w*.189,1.189 if high else .853,
                       'bar' if (i==8 and k==-1) or (i==5 and k==1) else R.choice(GLAZING),
                       'iron' if i%3 else 'flax',True,boarded=i in BOARD_UP and k==-1)
                if high:
                    window(b,k*w*.327,0,1.632,w*.173,1.208,R.choice(GLAZING),'iron',True)
            freight(b,0,width,min(2.74,e-1.095),'moss' if i%2 else 'oxide',R,i in REPLACEMENTS)
            if high:
                window(b,0,0,e-.876,width*.878,1.315,'milk' if i==8 else 'cold','iron',True)
                canopy(b,0,width+.56,3.038,'iron')
                fascia(b,0,-.128,e+.319,w*.61,.679,FRONT_SIGNS[i],i,'coldgrey')
            elif style=='long':
                fascia(b,0,-.132,e-.517,width+.177,.751,FRONT_SIGNS[i],i,'wood')
            else:
                fascia(b,0,-.264,e-.849,width+.125,.612,FRONT_SIGNS[i],i,'moss')
            hoist(b,-width*.332,e+.037 if style=='long' else e+.912,1.435,R)
        shopfit(b,i,w,d,e,r,Random(SEED+i*29))
        yard_fittings(b,i,w,d,e,r,style)
        wall_age(b,i,w,e,m,Random(SEED+71*i))
        if i in LEAN_TOS:
            leanto(b,w*.5+.409,.029,1.212,R)
    damp(b,w,e,R)
    gutter(b,w,e,R,i in SLIPPED and not store,True)
    # Return windows and a separately supported side crane, seen down alleys
    wa=Batch('Return'+b.name[5:],(b.pos[0]-w/2,b.pos[1]+d/2,g),-pi/2) if not store else None
    if wa:
        for k in range(3):
            window(wa,(k-1)*d*.289,0,e-1.05,1.42,1.258,R.choice(GLAZING+['ochrelight']),'iron',True)
        if i in (0,5,8,10): hoist(wa,.92,e-.247,1.002,R)
        if i in GHOSTS and i!=6: marking(wa,i,d,e)
        wa.finish()
    b.finish()
    note('cold stores' if store else 'warehouses and net lofts')


# Quays, coping and tides ----------------------------------------------

# Ladders lie back from the line of the fender piles, within the basin survey.
def ladder(b,x,R):
    for side in (-1,1):
        u=x+side*.262
        b.pole(u,.166,base.SEA_Z-.69,GROUND+.51,.041,'rust',7)
        b.beam((u,.166,GROUND+.51),(u,.423,GROUND+.624),.041,'rust',7)
        b.beam((u,.423,GROUND+.624),(u,.589,GROUND+.492),.041,'rust',7)
        b.pole(u,.589,GROUND-.04,GROUND+.492,.044,'lead',7)
        for z in (.52,-.23,-.92):
            b.beam((u,.167,z),(u,.51,z),.056,'iron')
    for j in range(8):
        z=GROUND+.107-j*.308
        b.beam((x-.277,.167,z),(x+.277,.167,z+R.uniform(-.024,.024)),.036,'lead',6)
    note('drain ladders')

def dressed_granite(b,x,y,z,w,h,m,R):
    # Two chiselled arrises on each dressed block. The corner loss is independent
    # of the joint spacing, so there is a little lichen in the lee of each return.
    u=x+.007
    w-=.015
    z+=.006
    h-=.014
    def ring(y,loss,corner):
        a,c=u+loss,u+w-loss
        p,q=z+loss,z+h-loss
        l,t,r,k=corner
        return [(a+l,y,p),(c-r,y,p),(c,y,p+r),(c,y,q-k),
                (c-k,y,q),(a+t,y,q),(a,y,q-t),(a,y,p+l)]
    corners=[R.uniform(.011,.057) if R.random()<.923 else R.uniform(.059,.116) for _ in range(4)]
    front=ring(y,.015,corners)
    mid=ring(y+.023,.0,corners)
    back=ring(.617,.0,corners)
    b.face(front,m)
    b.rings(mid,front,m,False)
    b.rings(back,mid,m,False)
    for j in range(R.randint(0,4)):
        v=u+R.uniform(.097,.897)*w
        t=z+R.uniform(.112,.884)*h
        d=R.uniform(.011,.089)
        b.face([(v,y-.002,t),(v+d,y-.002,t+.017),(v+d*.69,y-.002,t+.042),
                (v-d*.29,y-.002,t+.026)],'stone' if m=='ash' else 'granite')

def tideline(b,x,y,z,w,h,m,R):
    contour=[]
    n=max(3,int(w/.041))
    for j in range(n+1):
        t=(x+.021)+(w-.043)*j/n
        height=.124+.047*sin(t*2.316)+.022*sin(t*8.7)+R.uniform(-.048,.044)+h*.17
        contour.append((t,y-.007,z+height))
    b.face([(x+.024,y-.007,z+.028),(x+w-.024,y-.007,z+.028)]+list(reversed(contour)),m)
    for j in range(R.randint(6,17)):
        t,a,v=R.choice(contour)
        v+=R.uniform(-.179,.051)
        d=R.uniform(.013,.044)
        b.face([(t,a-.003,v),(t+d,a-.009,v+d*.65),(t+d*.5,a-.012,v+d*1.185),(t-d*.84,a-.011,v+d*.627)],
               R.choice(['mosswet','granite','limpet','stone']))
    if R.random()>.45: return
    # Irregular tufts hanging in the bed joints.
    q=R.uniform(.048,.921)
    for j in range(R.randint(5,14)):
        t=x+w*q+R.uniform(-.057,.07)
        a=y-.013-.002*j
        top=z+.045+R.uniform(.0,.065)
        length=R.uniform(.103,.39)
        d=R.uniform(-.082,.078)
        k=R.uniform(.017,.043)
        b.face([(t,a,top),(t+k,a,top),(t+d+k,a-.085,top-length*.57),
                (t+d+.03,a-.094,top-length),(t+d-.009,a-.078,top-length*.48)],
               R.choice(['tangle','mosswet','wetfoot']))
    note('clumps of rockweed')

def tyre(b,x,z,R):
    r=R.uniform(.34,.438)
    shell_ring(b,x,.217,z,r,.117,'rubber',22,8)
    shell_ring(b,x,.131,z,r-.031,.036,'tar',22,5)
    shell_ring(b,x,.154,z,r+.059,.017,'ink',22,4)
    for sign in (-1,1):
        u=x+sign*.567*r
        b.box(u,.339,.534,.166,.095,.186,'iron')
        b.beam((u,.283,.541),(u,.101,z+r*.688),.029,'iron')
        for k in range(5):
            t=k/4
            shell_ring(b,u,.262-.151*t,.524*(1-t)+t*(z+r*.649),
                       .046,.016,'iron' if k%3 else 'oxide',7,4,'x' if k%2 else 'y')
        b.beam((u,.102,z+r*.688),(u,.274,z+r*.476),.034,'iron')
    note('tyres slung from chains')

def staff(b,x):
    b.box(x,.305,-.379,.221,.177,2.156,'wood')
    b.panel(x,.214,-.353,.159,2.073,'white')
    for j in range(19):
        v=.563-j*.097
        b.panel(x+.026*(1 if j%2 else -1),.207,v,.135 if j%4 else .174,.045,'rust' if j%4 else 'ink')
    for z in (.644,-.965):
        b.box(x,.318,z,.303,.28,.063,'iron')
    note('tide gauges')

def berth(b,x,i,R):
    b.box(x,.313,.452,.568,.091,.285,'coldgrey')
    b.panel(x,.26,.452,.495,.236,'flax')
    lettering(b,x,.254,.452,.462,.18,str(i+2),'ink',i)
    for t in (-1,1):
        b.box(x+t*.227,.251,.451,.037,.018,.045,'iron')
    note('berth plates')

def wall_fitments(b,posts,ladders):
    rng=Random(SEED+118)
    for j,(u,v) in enumerate(zip(posts[:-1],posts[1:])):
        if u<-16 or u>51: continue
        center=(u+v)*.5
        clear=min(abs(x-center) for x in ladders)
        if clear>.913 and v-u>1.488 and j%3!=0:
            tyre(b,center,rng.uniform(-.461,-.117),rng)
        if abs(center-3.4)<1.53 or abs(center-19.24)<1.58 or j%9==2:
            a=v-.448
            if min(abs(x-a) for x in ladders)>.573: staff(b,a)
        if j%3==2:
            berth(b,u+.646,j-11,rng)
        if rng.random()<.719:
            # Rust leaching from the straps to the nearest mortar bed
            for k in range(rng.randint(2,6)):
                x=u+rng.uniform(.131,.208)
                h=rng.uniform(.082,.57)
                b.face([(x,.328,.479),(x+.052,.33,.448),(x+.021,.358,.479-h)],'oxide')

def wharf(b,lo,hi,ladders,seed):
    R=Random(SEED+seed)
    b.box((hi+lo)*.5,.698,(GROUND-3)*.5-.007,hi-lo,.248,GROUND+2.986,'wetfoot')
    weather=Random(SEED+139+seed)
    bottom=-1.49
    # Vary the tide mark and the recessed mortar returns under a projecting coping.
    for j,top in enumerate((-1.02,-.62,-.17,.303,GROUND)):
        x=lo
        while x<hi:
            length=min(hi-x,R.uniform(.79,1.61) if j<4 else R.uniform(1.18,2.07))
            a=R.uniform(.396,.478) if j<4 else R.uniform(.338,.378)
            m=R.choice(['lead','stone','ash','stone','granite'] if j==4 else
                       (['wetfoot','mosswet','wetfoot'] if j<2 else ['granite','stone','lead','stone','granite']))
            dressed=seed==14 and -20<x<53 and j>0 and length>.39
            if dressed:
                dressed_granite(b,x,a,bottom,length,top-bottom,m,weather)
            else:
                b.box(x+length*.5,(a+.67)*.5,(top+bottom)*.5,length-.012 if length>.02 else length,.67-a,top-bottom-.016,m)
            if j==2:
                h=R.uniform(.05,.31)
                growth=R.choice(['wetfoot','mosswet'])
                if length>.19 and x+length<hi-.035: tideline(b,x,a,bottom,length,h,growth,weather)
            x+=length
            note('granite and coping blocks')
        bottom=top
    # Dark toe to the seabed closes the boundary, even with the waves in a trough.
    b.box((hi+lo)*.5,.41,-2.22,hi-lo,.82,1.5,'wetfoot')
    # Battered tidal granite meets SEA at the survey plane. The dry face is set
    # back just enough for the ladders, tyres and timbers to sit in their recess.
    toe=Random(SEED+412+seed)
    x=lo
    while x<hi:
        q=min(hi,x+toe.uniform(.797,1.628))
        t=base.SEA_Z+toe.uniform(.101,.159)
        b.rings(*[[(v,a,z) for a,z in ((0.,base.SEA_Z-.453),(.603,base.SEA_Z-.453),
                                        (.603,t+.181),(.08,t+.061),(0.,t))]
                  for v in (x,q)],toe.choice(['wetfoot','mosswet','wetfoot']))
        x=q
    for x in ladders: ladder(b,x,R)
    x=lo+.91
    posts=[]
    while x<hi-.42:
        if min(abs(x-u) for u in ladders)>.66:
            h=R.uniform(.24,.793)
            w=R.uniform(.196,.333)
            b.box(x,.244,(h-1.55)/2,w,.421,h+1.55,'wood')
            b.box(x,.242,-1.046,w+.015,.438,.81,'wetfoot')
            for z in (h-.123,-.463):
                b.box(x,.254,z,w+.028,.489,.085,'iron')
                b.box(x,.018,z,.08,.035,.066,'lead')
            posts.append(x)
            note('timber fenders')
        x+=R.uniform(.64,1.33)*FENDER_SPACING
    if seed==14: wall_fitments(b,posts,ladders)
    x=lo+1.82
    while x<hi-.51:
        reserve=() if seed!=14 else LAMPS+tuple(u for u,y,k in CARGO)
        if min(abs(x-u) for u in ladders+reserve)>.82:
            b.box(x,.729,.742,.623,.549,.096,'iron')
            b.pole(x,.729,.74,1.125,.174,'iron',9,.134)
            b.beam((x-.275,.729,1.097),(x+.275,.729,1.097),.126,R.choice(['iron','flax','tar']),8,cap=True)
            note('wharf posts')
        x+=POST_SPACING*R.uniform(.72,1.17)
    b.finish()

def quays():
    b=Batch('Docks')
    b.box(14,(NORTH+.822+118)/2,(GROUND-3)/2,180,118-NORTH-.822,GROUND+3,'asphalt')
    b.box((EAST+.822+104)/2,(NORTH+.822-25)/2,(GROUND-3)/2,104-EAST-.822,NORTH+.822+25,GROUND+3,'asphalt')
    for y,z in ((61,1.6),(71,4.1)):
        b.box(0,y+10,(z+.6)/2,123,20,z-.6,'stone')
    b.finish()
    wharf(Batch('NorthWall',(0,NORTH,0)),-76,EAST,N_LADDERS,14)
    wharf(Batch('EastWall',(EAST,0,0),-pi/2),-NORTH-.822,25,E_LADDERS,19)
    note('long masonry quays',2)


# Poles, utilities and swan necks --------------------------------------

def catenary(b,start,end,sag,r=.014,m='ink',n=11):
    a=Vector(start)
    c=Vector(end)
    p=a
    # Continuous section rings, no daylight between short segments at a raking angle
    right=(c-a).cross(Vector((0,0,1))).normalized()*r
    up=Vector((0,0,r))
    vs=[]
    fs=[]
    for k in range(n+1):
        t=k/n
        q=a.lerp(c,t)-Vector((0,0,4*sag*t*(1-t)))
        vs.extend([tuple(q+d) for d in (right,up,-right,-up)])
        if k:
            j=4*(k-1)
            for h in range(4):
                w=(h+1)%4
                fs.append((j+h,j+w,j+4+w,j+4+h))
    b.add(vs,fs,m)
    note('drooping wire spans')

def telephone():
    R=Random(SEED+25)
    for line,(xs,y,z) in enumerate(TELEGRAPH):
        b=Batch('Exchange%d'%line)
        prev=None
        for i,x in enumerate(xs):
            if line and x==33.387: prev=None
            foot=y+R.uniform(-.018,.016)
            tilt=R.choice([.203,-.183]) if i%3==1 else R.uniform(-.032,.05)
            if abs(tilt)>.1: note('crooked utility poles or aerials')
            height=R.uniform(6.56,7.81)+(.935 if not line else 2.035)
            u=x+tilt
            t=z+height
            b.beam((x,foot,z-.02),(u,foot,t),.131,'wood',8,.088,True)
            b.beam((x,foot,z),(x+tilt*.166,foot,z+height*.166),.142,'tar',8,.13)
            b.box(u,foot,t-.485,.115,.898,.129,'iron')
            b.box(u,foot-.121,t-.945,.733,.115,.097,'wood')
            for s in (-1,1):
                b.beam((u,foot+s*.376,t-.487),(u,foot,t-1.013),.039,'iron')
                b.pole(u,foot+.376*s,t-.482,t-.229,.048,'iron',6)
                b.pole(u,foot+.376*s,t-.358,t-.224,.071,'flax',6)
                b.pole(u+.268*s,foot-.121,t-.981,t-.7,.054,'lead',6)
            ends=((u,foot-.376,t-.286),(u,foot+.376,t-.286),(u+.268,foot-.121,t-.789))
            if prev:
                sag=R.uniform(.029,.055)*(x-xs[i-1])
                for k in range(3):
                    catenary(b,prev[k],ends[k],sag*R.uniform(.84,1.22),.016 if k!=2 else .028)
            prev=ends
            note('utility poles')
        b.finish()

def lamp_posts():
    R=Random(SEED+887)
    for i,x in enumerate(LAMPS):
        b=Batch('SwanNeck%02d'%i,(x,NORTH+.953,GROUND))
        h=R.uniform(3.79,5.06)
        b.pole(0,0,-.03,.699,.145,'iron',9,.111)
        b.pole(0,0,.681,h,.086,'iron',9,.047)
        b.pole(0,0,.64,.794,.137,'lead')
        s=-1 if i%3 else 1
        prev=(0,0,h)
        for j in range(1,12):
            a=j*pi/11
            p=(s*.412*(1-cos(a)),.182*(1-cos(a)),h+.441*sin(a))
            b.beam(prev,p,.045,'iron',6)
            prev=p
        x,y,_=prev
        b.pole(x,y,h-.14,h+.032,.253,'iron',12,.09)
        b.pole(x,y,h-.31,h-.144,.146,'street' if i!=5 else 'milk',12,.175)
        b.pole(x,y,h-.341,h-.312,.104,'iron',9)
        b.beam((0,0,h-.5),(x,y,h+.016),.024,'iron')
        b.finish()
        note('street lamps')


# Islands and hill farms -----------------------------------------------

def ridge_height(x,i):
    extent,y,m,avg,amp=LANDSCAPE[i]
    return avg+amp*(.82*sin((x-11*i)*.075+i*4.79)+.38*cos(x*.126-2.4*i)) + \
           1.018*sin(x*.234+i)+.417*sin(.385*x-.935*i)+.116*cos(.781*x+.39*i)+.053*sin(1.42*x)

def croft(i,x,y,z,w,yaw):
    b=Batch('Croft%d'%i,(x,y,z),yaw)
    e=2.609 if i!=1 else 2.275
    d=4.018
    r=1.718 if i!=1 else 1.474
    b.box(0,0,(e-6)/2,w,d,e+6,'chalkhill')
    gable(b,0,0,w,d,e,r,'chalkhill','moorroof',True)
    for k in (-1,1):
        b.box(k*(w/2-.257),0,e+r-.054,.526,.626,1.428,'chalkhill')
        b.box(k*(w/2-.257),0,e+r+.604,.584,.659,.109,'moorroof')
        b.pole(k*(w/2-.257),0,e+r+.653,e+r+.935,.157,'moorwood')
        b.box(w*.317*k,-d/2-.036,e*.552,.782,.128,.984,'moorwood')
        b.box(w*.317*k,-d/2-.101,e*.552,.043,.031,.984,'chalkhill')
        b.box(w*.317*k,-d/2-.107,e*.552,.795,.031,.049,'chalkhill')
    b.box(0,-d/2-.028,.782,.825,.088,2.186,'moorwood')
    b.box(-w/2-.021,.017,1.17,.091,.812,1.024,'moorwood')
    b.box(0,-d/2-.027,e-.094,w+.117,.121,.119,'moorwood')
    for side in (-1,1):
        b.box((w/2-.084)*side,-d/2-.067,.914,.078,.113,3.346,'moorwood')
        b.box(w*.317*side,-d/2-.094,e*.552-.549,1.014,.222,.092,'moorroof')
        b.beam((side*w/2,-d/2-.136,e-.11),(side*w/2,.019,e+r+.109),.116,'chalkhill')
    b.beam((w/2-.399,0,e+r+.33),(w/2-.451,0,e+r+1.593),.031,'moorwood')
    b.beam((w/2-.992,.074,e+r+1.498),(w/2+.142,-.019,e+r+1.613),.023,'moorwood')
    if i==0:
        b.box(0,-d/2-.347,.804,1.371,.697,2.367,'chalkhill')
        gable(b,0,-d/2-.311,1.378,.736,1.986,.407,'chalkhill','moorroof')
        b.box(.06,-d/2-.708,.751,.839,.048,1.972,'moorwood')
        b.box(-.629,-.891,e+.721,1.034,1.407,1.186,'moorroof')
        b.box(-.629,-1.612,e+.864,.814,.054,.695,'moorwood')
        b.box(-.629,-1.649,e+.864,.044,.035,.702,'chalkhill')
        b.box(-.629,-1.649,e+.864,.822,.035,.054,'chalkhill')
        gable(b,-.629,-.891,1.133,1.432,e+1.31,.361,'chalkhill','moorroof')
        for k in range(9):
            yy=-1.978+k*.214
            zz=e+(yy+2.009)*r/2.009+.141
            b.box(.0,yy,zz,w,.046,.037,'moorwood')
    b.finish()
    note('outlying crofts')

def blackthorn(i,x,y,z,r):
    b=Batch('Blackthorn%d'%i,(x,y,0))
    R=Random(SEED+441+i)
    fork=Vector((0,0,z-r))
    b.beam((.479,0,.541),fork,.371,'moorwood',7,.193)
    def branch(p,v,w,d):
        q=p+v
        k=p.lerp(q,.593)+Vector((R.uniform(-.142,.109),R.uniform(-.116,.093),R.uniform(-.13,.126)))*v.length
        b.beam(p,k,w,'moorwood',4,w*.781)
        b.beam(k,q,w*.783,'moorwood',4,w*.517)
        if d<1: return
        for s in (-1,1):
            up=R.uniform(.078,.474)
            j=Vector((s*R.uniform(.314,.743)-.087,R.uniform(-.381,.371),up))
            direct=(v.normalized()*.63+j).normalized()
            a=q if s<0 else k.lerp(q,R.uniform(.11,.813))
            branch(a,direct*v.length*R.uniform(.495,.832),w*R.uniform(.554,.704),d-1)
    for j in range(6):
        v=Vector((R.uniform(-1.,.68),R.uniform(-.617,.567),R.uniform(.19,.955))).normalized()*(r*R.uniform(.32,.578))
        branch(fork-Vector((0,0,.105*j)),v,.142-j*.007,4)
    b.finish()
    note('wind-bent winter trees')

def hills():
    # Low corrie on this shore and the next island across the sound.
    for i,((front,rear),y,m,avg,amp) in enumerate(LANDSCAPE):
        b=Batch('Headland%d'%i)
        R=Random(SEED+i*32+88)
        cols,rows=481,15
        for j in range(cols):
            u=-75+189*j/(cols-1)
            x=u+R.uniform(-.105,.105)
            crown=y+1.104*sin(.178*x+i)+.919*sin(.272*x-i)+R.uniform(-.045,.045)
            for k in range(rows):
                f=(k-11)/11
                v=crown+f*(crown-front) if f<=0 else crown+(11/3)*f*(rear-crown)
                l=x+.203*f*sin(x*.16)
                z=ridge_height(l+f*3.72,i)-f*f*(avg+3)+R.uniform(-.059,.061)
                z+=.29*abs(f)*sin(l*.87+4*f)+.117*cos(l*.751-4.6*f)
                z+=.072*sin(x*2.18+v*1.18)+.057*cos(x*4.09-v*.61)+.054*sin(13.2*x+v*.78)
                if i==0 and 29<l<62:
                    for cx,cy,cz,_,_ in CROFTS:
                        shoulder=exp(-((l-cx)/5.721)**4-((v-cy)/5.12)**4)
                        z+=max(0,cz-.132-z)*shoulder
                b.v.append((l,v,max(.21,z)))
                if k and j:
                    idx=len(b.v)-1
                    b.f.append((idx-1-rows,idx-1,idx,idx-rows))
                    b.indices.append(b.slot.setdefault(m,len(b.slot)))
        ob=b.finish()
        ob.data.polygons.foreach_set('use_smooth',[True]*len(b.f))
        note('low headland layers')


# Chimney, cranes and weather instruments ------------------------------

def shell_ring(b,x,y,z,r,minor,mat,n=16,k=6,normal='y'):
    # Section wheels, tyre fenders and foundry rims
    v=[]; faces=[]
    def remap(i,j,h):
        if normal=='x': return (x+h,y+i,z+j)
        if normal=='z': return (x+i,y+j,z+h)
        return (x+i,y-h,z+j)
    for u in range(n):
        a=tau*u/n
        for t in range(k):
            p=tau*t/k
            length=r+minor*cos(p)
            v.append(remap(length*cos(a),length*sin(a),minor*sin(p)))
            f=u*k+t
            g=((u+1)%n)*k+t
            faces.append((f,g,((u+1)%n)*k+(t+1)%k,u*k+(t+1)%k))
    b.add(v,faces,mat)

def signal_bunting():
    # Faded cotton, seen against the pale strip of sky. Let the folds filter
    # some light from the other side as they turn towards the harbour.
    for name,tint in (('brine',(.823,.791,.614)),('madder',(.734,.078,.042))):
        paint(name,tint,.832)
        s=Surface(name)
        feed=s.node('BsdfTranslucent',Color=tint)
        cross=s.node('MixShader')
        cross.inputs[0].default_value=.71
        s.tree.links.new(s.bs.outputs[0],cross.inputs[1])
        s.tree.links.new(feed.outputs[0],cross.inputs[2])
        s.tree.links.new(cross.outputs[0],s.tree.nodes['Material Output'].inputs['Surface'])

def old_stack(b):
    # The defunct ice company's narrow white lettering follows the taper of
    # the chimney. Lay it around the curved face rather than across a chord.
    sign=Batch('GhostLetters')
    for k,c in enumerate('ICE'):
        lettering(sign,0.,0.,12.1-.877*k,.629,.753,c,'saltwash',12+k,.168)
    def wrap(u,y,z):
        r=1.095-(z-3.29)*.04+.011-y
        a=-.46+u/r
        return (r*sin(a),-r*cos(a),z)
    for face in sign.f:
        b.face([wrap(*sign.v[i]) for i in face],'saltwash')
    for h in (9.872,12.626):
        r=1.095-(h-3.29)*.04
        b.beam((0,0,h),(0,0,h+.109),r+.005,'saltwash',28,r+.001)
    for j in (0,1,2,3,5,6,7,10,11,12,14,15,16,17,19,20,21,23,24,25):
        p=tau*j/26
        b.box(.793*cos(p),.793*sin(p),13.307,.151,.156,.173,
              'oxide' if j%4 else 'stone',p)
    note('large old paint ghosts')

def chimney_furniture(b,i,u,v,t):
    # Jackdaw guards, a rotating cowl, and soot-stained fireclay extensions.
    if i in (26,14,9):
        for j in range(4):
            a=tau*j/4
            b.pole(u+.104*cos(a),v+.104*sin(a),t,t+.331,.02,'iron',4)
        for h in (.091,.199,.31):
            b.pole(u,v,t+h,t+h+.035,.127,'iron',8)
        b.pole(u,v,t+.328,t+.463,.133,'iron',6,.035)
    elif i in (24,31):
        b.pole(u,v,t,t+.417,.114,'tar',8,.092)
        b.beam((u-.242,v,t+.362),(u+.247,v,t+.42),.104,'tar',8,cap=True)
    else: return
    note('replacement cowls')

def roof_mending(b,i,e,r,w,d):
    # Runs of silvery zinc repairs, individual missing courses, and loose
    # gutters which catch the cold horizon. Each repair set follows its pitch.
    R=Random(SEED*2+i)
    for u in {8:(-.093,),9:(.242,),10:(-.311,),11:(-.426,.011),14:(-.384,.011),24:(.303,),
              26:(-.28,),29:(-.291,),31:(.276,)}.get(i,()):
        x=u*w
        y=R.uniform(.27,1.69)
        c=R.choice(('chrome','lead','lead','iron'))
        for j in range(R.randint(2,5)):
            a=x+R.uniform(-.098,.12)
            v=y+.209*j
            width=R.uniform(.374,.819)
            b.face([(a+q,v+t,e+(v+t)*2*r/d+k) for q,t,k in
                    ((-width/2,0,.194),(width/2,0,.199),(width/2,.238,.17),(-width/2,.238,.17))],
                   c if j!=2 else R.choice(('tar','chrome')))
        note('patched slate sections')
    if i in (8,10,11,14):
        s=-1 if i in (10,14) else 1
        x=s*(w/2-.396)
        if i in (8,11,14):
            # Short return from the dormer gutter dropped on the right
            a=x-s*.183
            # Fixed to the cheek of the nearest dormer at its front corner.
            u,v,h={8:(1.739,.685,1.667),11:(1.762,.395,1.451),14:(-1.94,.598,1.594)}[i]
            b.beam((u,v+.05,e+h),(a,.327,e+.553),.081,'lead',7)
            b.beam((a,.327,e+.553),(a,-.26,e-.216),.081,'lead',7)
            b.beam((a,-.26,e-.216),(x,-.261,e-.317),.074,'iron',7)
        b.pole(x,-.226,.665,e-.233,.086,'lead',7)
        for j in range(5):
            b.pole(x,-.226,e-.904-j*1.203,e-.805-j*1.203,.11,'iron',7)
        note('cast downpipes')

def stack():
    # Bolted hoops, repair masonry, lightning tape, step irons
    b=Batch('Chimney',base.TOWN_STACK)
    old_stack(b)
    b.box(0,0,1.59,2.34,2.23,3.21,'brick')
    b.box(0,0,3.14,2.57,2.48,.312,'stone')
    b.pole(0,0,3.29,13.338,1.095,'stack',28,.692)
    for z in (3.72,5.62,6.51,7.85,9.35,10.94,11.477,12.845):
        r=1.095-(z-3.29)*.04
        b.pole(0,0,z,z+.065,r+.029,'iron',28)
        b.box(-r*.524,-r*.88,z+.043,.112,.142,.139,'iron')
        b.box(r*.344,-r*.943,z+.019,.119,.143,.09,'lead')
    for z,r,h,m in ((12.89,.785,.115,'oxide'),(12.98,.841,.104,'brick'),
                    (13.059,.883,.083,'stone'),(13.131,.799,.331,'stack'),(13.442,.864,.119,'tar')):
        b.pole(0,0,z,z+h,r,m,28)
    b.beam((-.75,-.819,3.32),(-.503,-.489,14.662),.023,'iron',6)
    for j in range(27):
        z=3.61+.354*j
        r=1.121-(z-3.29)*.04
        p,q=(r+.094,-.341,z),(r-.075,-.607,z)
        b.beam(p,q,.029,'iron')
        for x,y,h in [p,q]:
            b.beam((x,y,h),(x-.338,y+.096,h-.052),.024,'iron')
    b.finish()
    note('tall brick chimney')
    x,y,z=base.TOWN_STACK
    wind_smoke(50,(x,y,z+13.532),7.88,2.396,.641,.652)

def laced(b,a,c,r0,r1,steps,heavy,shade):
    start,end=Vector(a),Vector(c)
    along=(end-start).normalized()
    right=along.cross(Vector((0,1,0))).normalized()
    up=along.cross(right)
    prev=None
    for k in range(steps+1):
        f=k/steps
        w=r0+(r1-r0)*f
        center=start.lerp(end,f)
        ring=[center+(right*i+up*j)*w for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        for i in range(4):
            j=(i+1)%4
            b.beam(ring[i],ring[j],heavy*.62,shade)
            if prev:
                b.beam(prev[i],ring[i],heavy,shade)
                p,q=(prev[i],ring[j]) if k%2 else (prev[j],ring[i])
                b.beam(p,q,heavy*.524,'oxide' if k%4==0 else shade)
                if k%3==0: b.box(*ring[i],heavy*2.9,heavy*2.9,heavy*2.9,'iron')
        prev=ring

def gust_wave(frame,delay=0):
    return sum(exp(-((frame-c-delay)/9.2)**2) for c in base.GUSTS)

def tackle(crane,index,x,z,d):
    b=Batch('Falls%d'%index,(x,0,z))
    for s in (-1,1):
        b.beam((0,s*.17,0),(0,s*.084,-d),.021,'ink')
    b.box(0,0,-d+.034,.215,.313,.361,'ochre')
    b.box(0,-.168,-d+.047,.17,.043,.086,'iron')
    b.pole(0,0,-d-.222,-d-.095,.093,'iron')
    # Open drop-forged hook, with a thick heel and a narrow returned tip.
    prev=Vector((0,0,-d-.194))
    for j in range(1,16):
        a=j*tau/18
        p=Vector((-.151*sin(a),0,-d-.347+.153*cos(a)))
        b.beam(prev,p,.049 if j<11 else .049-(j-11)*.007,'iron',7,cap=j==15)
        prev=p
    ob=b.finish()
    ob.parent=crane
    for frame in range(-5,134,5):
        w=gust_wave(frame,7)
        phase=frame*tau/(24*tau*sqrt((d+.162)/9.81))+.88*index
        ob.rotation_euler=(.016*cos(phase+.32),.014+.025*sin(phase)+.027*w,.083*sin(phase*.6))
        ob.keyframe_insert('rotation_euler',frame=frame)
    ob.animation_data.action.name='TOWN_HookSwing%d'%index
    note('swinging crane hooks')

def anemometer(origin):
    x,y,z=origin
    b=Batch('WeatherBracket',origin)
    b.pole(0,0,4.45,5.053,.03,'iron',8)
    b.pole(0,0,4.534,4.756,.065,'lead',10)
    b.beam((0,0,4.472),(.368,.048,4.472),.028,'iron')
    b.beam((.295,.041,4.473),(.012,0,4.328),.023,'iron')
    b.finish()
    b=Batch('WindCups',(x,y,z+4.995))
    b.pole(0,0,-.082,.123,.076,'iron',10)
    for j in range(3):
        a=j*tau/3
        u=Vector((cos(a),sin(a),0))
        v=Vector((-sin(a),cos(a),0))
        c=.369*u
        b.beam((0,0,0),c,.027,'iron',6)
        def section(q,r):
            return [tuple(c+u*(r*cos(tau*t/12))+v*q+Vector((0,0,r*sin(tau*t/12)))) for t in range(12)]
        rim=section(-.059,.117)
        for q,r in ((-.025,.122),(.039,.097),(.073,.066),(.088,.009)):
            p=section(q,r)
            b.rings(rim,p,'lead',False)
            rim=p
        b.face(section(-.052,.109),'ink')
    rotor=b.finish()
    phase=0.
    for f in range(-1,125):
        phase+=.222+.118*gust_wave(f,3)+.017*sin(.171*f)
        rotor.rotation_euler[2]=phase
        rotor.keyframe_insert('rotation_euler',index=2,frame=f)
    linear_keys(rotor,'WeatherVane')
    note('rotating cup anemometer')

def derrick(i,pos):
    side=(1,-1)[i]
    b=Batch('Derrick%d'%i,pos,.315 if not i else -.236)
    for s in (-1,1):
        b.box(s*.66,0,.14,.326,1.321,.287,'stone')
        for t in (-1,1):
            b.beam((s*.666,t*.53,.252),(s*.318,t*.324,2.169),.192,'iron',6)
        b.beam((s*.666,-.533,.26),(s*.318,.324,1.51),.077,'iron')
    laced(b,(0,0,1.587),(0,0,4.012),.514,.386,4,.107,'iron')
    for z,w,h in ((3.703,.773,.18),(3.877,.62,.108),(3.982,.744,.139)):
        b.pole(0,0,z,z+h,w,'oxide' if z<3.9 else 'iron',16)
    b.box(-side*.49,0,4.123,3.467,1.747,.262,'iron')
    b.box(-side*1.73,0,4.594,1.094,1.606,.749,'stone')
    b.box(-side*1.73,0,4.947,1.136,1.637,.057,'tar')
    b.box(-side*.382,0,5.095,1.566,1.374,1.77,'rust')
    b.box(-side*.382,0,5.986,1.792,1.558,.131,'iron')
    window(b,-side*.356,-.69,5.446,1.188,.706,'cold','iron',True)
    b.box(side*.405,0,5.453,.052,1.258,.809,'deep')
    for t in (-1,0,1):
        b.box(side*.437,.587*t,5.449,.046,.052,.834,'iron')
    # Raising sheaves and pendants
    for t in (-1,1):
        b.beam((-1.827*side,t*.64,4.954),(-.93*side,t*.253,8.532),.114,'iron')
        b.beam((-.881*side,t*.658,5.907),(-.93*side,t*.253,8.532),.121,'iron')
    b.beam((-.931*side,-.57,8.55),(-.931*side,.57,8.55),.281,'iron',11,cap=True)
    z=10.392 if not i else 11.718
    x=side*(5.361 if not i else 8.431)
    laced(b,(side*.812,.054,4.653),(x,0,z),.468,.233,14,.069,'iron')
    lowering=3.46 if i==0 else .922
    for s in (-1,1):
        b.beam((-.9*side,s*.322,8.71),(x,s*.167,z+.12),.027,'ink')
        b.beam((side*.291,s*.443,4.219),(side*.764,s*.424,4.72),.141,'iron')
    b.beam((x,-.389,z),(x,.389,z),.25,'rust',12,cap=True)
    b.beam((x-side*.249,0,z-.316),(x-side*.249,0,z+.492),.034,'iron')
    b.pole(x-side*.249,0,z+.492,z+.599,.068,'tail')
    for s in (-1,1):
        b.beam((-side*2.167,s*.828,5.214),(-side*1.179,s*.828,5.214),.034,'iron')
        for j in range(3): b.pole(side*(-2.167+.484*j),s*.828,4.244,5.226,.034,'iron',5)
    crane=b.finish()
    tackle(crane,i,x,z,lowering)
    note('lattice derricks')


# Traffic and signal flag ----------------------------------------------

def linear_keys(block,name):
    action=block.animation_data.action
    action.name='TOWN_'+name
    for fc in action.fcurves:
        for key in fc.keyframe_points:
            key.interpolation='LINEAR'

def road_wheels(chassis,front,back,r):
    # Rolling contact at the surveyed pavement. Wheel spin is linear across both cuts.
    for j,u in enumerate((front+.72,back-.842)):
        b=Batch('Axle%d'%j,(u,0,r-.002))
        for sign in (-1,1):
            def tyre_section(y,radius):
                return [(radius*cos(i*tau/24),sign*y,radius*sin(i*tau/24)) for i in range(24)]
            profile=[(.672,.19),(.674,.283),(.693,r),(.868,r),(.896,r-.026),(.916,.243),(.903,.186)]
            for (y,a),(t,c) in zip(profile,profile[1:]):
                b.rings(tyre_section(y,a),tyre_section(t,c),'rubber',False)
            b.beam((0,sign*.673,0),(0,sign*.898,0),.196,'iron',20,cap=True)
            b.beam((0,sign*.899,0),(0,sign*.913,0),.175,'lead',16,.153,True)
            b.beam((0,sign*.914,0),(0,sign*.931,0),.084,'chrome',16,.067,True)
            for k in range(5):
                a=(k+.132)*tau/5.
                x,z=.117*cos(a),.117*sin(a)
                b.beam((x,sign*.914,z),(x,sign*.926,z),.025,'iron',6,cap=True)
        axle=b.finish()
        axle.parent=chassis
        for frame in (-1,123):
            axle.rotation_euler[1]=(frame-1)*(ROUTE[1]-ROUTE[0])/(119*r)
            axle.keyframe_insert('rotation_euler',index=1,frame=frame)
        linear_keys(axle,'Rolling%d'%j)
    note('rolling road wheels',4)

def cab_detail(b,front,back,y,belt,top,m,moving):
    # Mud on the rocker panels, pressed body lines and the curved front wheel arch
    u=front+.72
    for u in (front+.72,back-.842):
        for i in range(11):
            a=.241+(pi-.482)*i/11
            t=.241+(pi-.482)*(i+1)/11
            b.face([(u+q*cos(k),y-.071,.318+q*sin(k)) for q,k in
                    ((.316,a),(.382,a),(.382,t),(.316,t))],'iron')
        b.box(u+.354,-.801,.324,.062,.218,.356,'rubber')
        b.box(u+.343,-.816,.236,.053,.169,.041,'stone')
    b.box(front+.912,y-.012,.842,.573,.026,.028,'ash')
    b.box(front+.764,y-.006,belt-.013,.874,.022,.042,'chrome')
    for k in range(2):
        b.box(front+.145,y-.022,.568+.25*k,.052,.033,.101,'iron')
    b.box(front+1.043,y-.041,1.096,.163,.052,.035,'chrome')
    b.panel(front+1.052,y-.044,1.043,.036,.042,'ink')
    # Painted carrier panel on the moving lorry
    if moving:
        center=(front+1.31+back)*.5
        width=back-front-1.567
        for side in (-1,1):
            b.box(center+width*.5*side,y-.018,1.376,.022,.031,.99,'iron')
            b.box(center+width*.446*side,y-.042,.912,.102,.038,.202,'chrome')
        b.box(center,y-.025,1.466,width-.047,.044,.644,'enamel')
        b.panel(center,y-.049,1.465,width-.156,.536,'moss')
        lettering(b,center,y-.052,1.465,width-.289,.281,'FRESH FISH','sign',32,.146)
        b.box(center,y-.068,1.794,width-.156,.049,.037,'chrome')
        b.box(center,y-.068,1.153,width-.156,.049,.031,'chrome')
        b.box(center,y-.027,1.071,width-.075,.03,.056,'rust')
        b.box(center,y-.027,.959,width-.075,.027,.036,'moss')
        # Dark shape of a driver through the rain streaks, cap and bent sleeve
        p=[(.611,1.237),(.736,1.386),(.825,1.454),(.742,1.495),(.73,1.587),
           (.663,1.604),(.733,1.711),(.762,1.759),(.861,1.801),(.956,1.75),
           (.98,1.642),(.951,1.522),(1.083,1.397),(1.131,1.245)]
        b.face([(front+x,y-.006,z) for x,z in p],'silhouette')
        b.panel(front+.803,y-.008,1.712,.326,.034,'silhouette')
        b.face([(front+x,y-.009,z) for x,z in ((.563,1.281),(.591,1.33),(.892,1.26),(.933,1.235),(.871,1.235))],'silhouette')
        b.beam((front+.589,y-.006,1.255),(front+.711,y-.006,1.438),.017,'ink')
        b.face([(front+x,y-.011,z) for x,z in ((.574,1.261),(.684,1.261),(.949,1.743),(.868,1.743))],'glassglint')
        b.box(front+.71,y-.035,top-.114,.181,.045,.068,'linen')
        b.beam((front+1.395,.59,top+.055),(front+1.723,.63,top+.677),.012,'iron')
        note('cab silhouette')
    for j in range(4):
        b.box(back-.181,y-.029,1.292+j*.064,.201,.014,.027,'iron')

def van(i,pos,yaw,m,moving=False):
    # Cab-forward panel vans. Local front is -X. Wheel track and headlight alignment
    # live in the same reference frame as the sheet metal.
    b=Batch('DawnShift' if moving else 'Lorry%02d'%i,pos,yaw)
    R=Random(SEED+488+i)
    size=R.uniform(1.67,1.97) if not moving else 1.93
    highroof=i%3==0
    r=.316
    side=.799
    tray=.55 if highroof else .29
    back=size+tray+.04
    front=-size
    belt=1.175
    top=1.953+(.106 if highroof else 0)
    # silhouette has folded edges, a sloped split windscreen and a short nose
    b.box(.055,0,.472,2*size,.99,.231,'ink')
    def shell(points,width,mat):
        def profile(y,inset):
            return [(x+(inset if x<0 else -inset),y,z+(inset if z<.73 else -inset)) for x,z in reversed(points)]
        b.rings(profile(-width+.076,0),profile(width-.076,0),mat,False)
        for side in (-1,1):
            profiles=[profile(side*(width-offset),inset) for offset,inset in ((.076,0),(.028,.012),(.006,.038),(0,.082))]
            if side==-1: profiles=[q[::-1] for q in profiles]
            for a,c in zip(profiles,profiles[1:]): b.rings(a,c,mat,False)
            b.face(profiles[-1],mat)
    shell([(front+.055,.431),(back-.046,.431),(back,.5),(back,top-.079),
           (back-.112,top-.012),(front+.487,top-.012),(front+.322,top-.13),
           (front+.067,belt+.047),(front,belt-.059),(front,.585)],side,m)
    b.box((front+back+.32)/2,0,top-.035,back-front-.34,1.665,.075,'lead' if highroof else m)
    b.box((front+back+.37)/2,0,top+.017,back-front-.446,1.58,.068,m)
    b.box(front+.027,0,.561,.174,1.698,.123,'lead')
    b.box(back+.03,0,.555,.164,1.706,.13,'iron')
    b.box(front-.009,0,.918,.045,.904,.324,'ink')
    for j in range(3):
        b.box(front-.035,0,.79+j*.112,.032,.89,.021,'lead')
    b.box(front-.095,0,.612,.029,.454,.095,'flax')
    b.box(back+.035,0,.669,.038,.481,.124,'ochre')
    for s in (-1,1):
        y=s*(side+.009)
        for u in (() if moving else (front+.72,back-.842)):
            b.beam((u,s*.707,r-.002),(u,s*.901,r-.002),r,'ink',16,cap=True)
            b.beam((u,s*.902,r),(u,s*.91,r),.193,'lead',12,cap=True)
            b.beam((u,s*.912,r),(u,s*.933,r),.099,'iron',9,cap=True)
            b.beam((u,s*.934,r),(u,s*.943,r),.074,'ash',9,cap=True)
        glass=[(front+.2,y,belt+.061),(front+1.174,y,belt+.061),
               (front+1.174,y,top-.169),(front+.408,y,top-.169)]
        b.face(glass,'night' if moving and s<0 else 'deep')
        for p,q in zip(glass,glass[1:]+glass[:1]): b.beam(p,q,.025,'iron')
        b.beam((front+.536,y,belt+.05),(front+.536,y,top-.15),.019,'lead')
        b.beam((front+.18,y,.541),(front+.18,y,belt+.061),.014,'iron')
        b.beam((front+1.233,y,.541),(front+1.233,y,top-.072),.019,'iron')
        b.box(front+1.046,y,1.092,.178,.044,.041,'iron')
        b.box(.1,y,.706,2*size-.15,.051,.052,'lead')
        b.box(back-.376,y,.813,.086,.037,.069,'tail' if moving else 'rust')
        b.box(.782,y,1.37,back-1.06,.036,.025,'stone')
        b.box(front+.182,s*.898,1.346,.058,.254,.041,'iron')
        b.box(front+.18,s*1.016,1.428,.084,.131,.191,'lead')
        if i%3==1:
            for x in (.21,1.139):
                b.box(x,y,1.51,.815,.024,.507,'cold')
        elif i%2:
            b.box(.788,y,1.51,1.755,.024,.326,'flax')
            b.box(.788,y+s*.025,1.51,1.755,.012,.107,'moss')
        b.face([(front+.055,a,belt+.058) for a in (s*.709,s*.024)]
              +[(front+.32,a,top-.137) for a in (s*.024,s*.709)],'cold')
        b.beam((front+.064,s*.14,belt+.081),(front+.112,s*.651,belt+.26),.017,'ink')
        b.box(back+.012,s*.382,1.489,.027,.605,.435,'deep')
        b.box(back+.026,s*.676,.816,.059,.122,.259,'tail' if moving else 'oldred')
        b.box(front+.015,s*.788,1.07,.136,.068,.094,'street' if moving else 'rust')
        b.beam((front,s*.609,.938),(front-.079,s*.609,.938),.142,'iron',12,cap=True)
        b.beam((front-.08,s*.609,.938),(front-.146,s*.609,.938),.112,'headlamp' if moving else 'ash',12,.081,True)
    if moving or i in (3,4): cab_detail(b,front,back,-side-.009,belt,top,m,moving)
    b.box(back+.015,0,1.253,.023,.025,1.41,'ink')
    if highroof or moving:
        for u in (front+1.51,back-.37):
            for s in (-1,1):
                b.box(u,s*.775,top+.063,.075,.05,.215,'iron')
            b.box(u,0,top+.167,.08,1.735,.048,'iron')
        for s in (-1,1): b.box(.502,s*.71,top+.22,2.898,.049,.076,'iron')
    ob=b.finish()
    if moving:
        road_wheels(ob,front,back,r)
        # Steady travel on the wharf road. No easing at the cut.
        for f in range(-2,126,4):
            t=(f-1)/119.
            ob.location=(ROUTE[0]+(ROUTE[1]-ROUTE[0])*t,ROAD+.047*sin(t*6),GROUND+.0018*sin(f*.51))
            ob.rotation_euler[1]=.0013*sin(f*.37)
            ob.rotation_euler[2]=-.011*cos(t*6)
            ob.keyframe_insert('location',frame=f)
            ob.keyframe_insert('rotation_euler',frame=f)
        linear_keys(ob,'MorningRound')
    note('moving van' if moving else 'parked vans')

def ensign():
    # Baked sheet poses. Waves travel away from the pin line towards -X.
    _,x,y,w,d,g,e=LOFTS[6]
    start=(x-1.89,max(y-d*.5+WHARF[6][2],52.83)+.15,e+2.06)
    anemometer(start)
    b=Batch('OfficeFlagstaff',start)
    b.pole(0,0,-2.31,4.43,.068,'white',10,.035)
    for k in range(3):
        b.pole(0,0,-1.733+1.538*k,-1.623+1.538*k,.081,'iron')
    b.pole(0,0,4.41,4.54,.068,'ochre')
    b.beam((0,0,4.35),(.092,-.119,-2.14),.016,'iron')
    b.beam((0,0,2.24),(-1,0,-2.19),.013,'iron')
    b.finish()
    nx,ny=FLAG_GRID
    def pose(f):
        gust=gust_wave(f)
        for j in range(ny):
            v=j/(ny-1)
            for i in range(nx):
                u=i/(nx-1)
                ph=7.2*u-f*.391-.66*cos(f*.147)+v*1.38
                fold=u*(.249*sin(ph)+.112*sin(ph*1.87+.98*v)+.032*cos(ph*2.13-9*v))
                length=2.214+gust*.114+.061*sin(f*.13)
                drop=(.416-.384*gust+.151*cos(f*.215))*u
                fray=u**12*(.068*sin(v*26.7)+.041*cos(v*31.289)-.046)
                yield (-u*length+fold*.3+.087*u*sin(ph+3*v)-fray,
                       .511*u+fold+.19*u*sin(2.2*u-.15*f),
                       4.292-1.104*v-drop+u*(.133*sin(ph+1.21)+.067*sin(2.17*ph))+.059*u*v*sin(.58*f))
    b=Batch('PilotFlag',start)
    b.v=list(pose(1))
    for j in range(ny-1):
        for i in range(nx-1):
            k=j*nx+i
            m='brine' if (i<21)==(j<10) else ('madder' if i>1 else 'ash')
            if j in (0,8,9,16,17) and i==nx-2: continue
            if i==0: m='flax'
            b.f.append((k,k+1,k+1+nx,k+nx))
            b.indices.append(b.slot.setdefault(m,len(b.slot)))
    ob=b.finish()
    for p in ob.data.polygons: p.use_smooth=True
    ob.shape_key_add(name='TOWN_Sewn')
    keys=ob.data.shape_keys
    keys.name='TOWN_Wind'
    keys.use_relative=False
    for f in range(3,125,2):
        key=ob.shape_key_add(name='TOWN_wave_%03d'%f,from_mix=False)
        key.interpolation='KEY_LINEAR'
        key.data.foreach_set('co',[a for p in pose(f) for a in p])
    for f,t in ((1,0),(123,610)):
        keys.eval_time=t
        keys.keyframe_insert('eval_time',frame=f)
    linear_keys(keys,'EnsignBeat')
    mod=ob.modifiers.new('TOWN_Fabric','SOLIDIFY')
    mod.thickness=.0015
    note('beating signal flag')


# Stores and street furniture ------------------------------------------

def wooden_box(b,x,y,z,w,d,h,m,yaw,R):
    b.box(x,y,z+h*.5,w-.041,d-.021,h-.013,m,yaw)
    def strip(u,v,k,l,t,a,mat):
        b.box(x+u*cos(yaw)-v*sin(yaw),y+u*sin(yaw)+v*cos(yaw),z+k,l,t,a,mat,yaw)
    for s in (-1,1):
        strip(s*(w/2-.076),0,h*.5,.092,d+.021,h,'flax' if m=='wood' else 'wood')
        strip(0,-d*.5-.006,h*.5+s*(h*.5-.037),w,.046,.074,m)
    strip(0,-d*.5,h-.082,w*.287,.016,.049,'ink')
    strip(.21*w,-d*.5-.019,h*.472,.136,.011,.076,R.choice(['white','oldred','moss']))
    if R.random()<.5:
        strip(-.291*w,-d*.5-.018,h*.536,.065,.016,h*.874,'lead')
    note('transit boxes')

def barrel(b,x,y,z,r,h,m,R):
    b.pole(x,y,z,z+h,r,m,14)
    for k in (.027,.31,.689,.969):
        b.pole(x,y,z+h*k-.023,z+h*k+.023,r+.016,'iron' if k<.3 else 'lead',14)
    b.pole(x+.084,y-.081,z+h-.008,z+h+.035,.044,'iron',8)
    b.panel(x,y-r-.002,z+h*.541,r*.677,h*.182,'flax')
    note('oil drums')

def tarpaulin(b,x,y,z,w,d,h,m,R):
    n,k=24,10
    v=[]
    for j in range(k):
        t=j/(k-1)
        for i in range(n):
            a=tau*i/n
            q=1-.467*t**4+.078*sin(7*a+2*t)+.054*cos(4*a-1.6*t)
            def puff(c): return (-1 if c<0 else 1)*abs(c)**.584
            v.append((x+w*.5*puff(cos(a))*q,y+d*.5*puff(sin(a))*q,
                      z+h*(t+.078*sin(3*a+5*t)+.044*cos(8*a+4*t))-.016))
    f=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(k-1) for i in range(n)]
    f.append(tuple(range(n*(k-1),n*k)))
    b.add(v,f,m)
    for i in range(5):
        u=x+w*(i-2)/6
        b.beam((u,y-.478*d,z),(u+.032,y-d*.404,z+h*.765),.018,'wood')
        b.beam((u+.032,y-d*.404,z+h*.765),(u-.036,y,z+h+.049),.018,'wood')
    note('lashed oilskins')

def cargo():
    for i,(x,y,kind) in enumerate(CARGO):
        R=Random(SEED+421+i)
        b=Batch('Landing%02d'%i,(x,y,GROUND),R.uniform(-.16,.16))
        if kind in (0,1,5):
            w,d=R.uniform(.64,.79),R.uniform(.418,.528)
            h=R.uniform(.283,.359)
            n=R.randint(2,4) if kind!=5 else 2
            for k in range(n):
                wooden_box(b,R.uniform(-.028,.036),R.uniform(-.041,.03),k*h,w,d,h,
                           R.choice(CRATE_PAINT),R.uniform(-.169,.169),R)
            if kind==5:
                tarpaulin(b,0,0,n*h-.374,w+.036,d+.084,.594,R.choice(['moss','coldgrey','tar']),R)
        elif kind in (2,4):
            barrel(b,0,0,0,.292,.871,R.choice(['moss','rust','lead','coldgrey']),R)
            if kind==2:
                for j in range(2):
                    shell_ring(b,0,0,.939+.103*j,.241,.062,'wood',14,5,'z')
        else:
            b.box(0,0,.255,.691,.628,.506,'wood')
            tarpaulin(b,0,0,.115,.803,.755,.598,R.choice(['moss','oldred','tar']),R)
        b.finish()
        note('dock cargo stacks')

def fences():
    # Old iron railings up on the retaining wall. Several shoe sockets are empty.
    for i,(x,n) in enumerate(FENCES):
        R=Random(SEED+i+32)
        b=Batch('Rail%02d'%i,(x,61.409,1.586))
        gap=R.randint(2,n-2)
        note('missing fence sections')
        for j in range(n+1):
            t=R.uniform(.956,1.042)
            u=j*.573
            b.pole(u,0,.0,t,.048,'iron')
            if j and j!=gap:
                for z in (t*.5,t*.877):
                    b.beam((u-.578,0,z),(u,0,z),.034,'iron')
                b.pole(u-.29,0,0,t*.914,.021,'wood',5)
        b.finish()

def damp(b,w,e,R):
    # A tide of moisture in the render at the raised sill, with vertical returns.
    for s in (-1,1):
        l=R.uniform(.587,1.87)
        a=w*.5-l if s==1 else -w*.5
        profile=[]
        for j in range(24):
            x=a+j*l/23.
            h=R.uniform(.569,.81)+.42*(j/23 if s==1 else 1-j/23)+.109*sin(j*.917)
            profile.append((x,-.081,h))
        b.face([(a,-.081,.005),(a+l,-.081,.005)]+list(reversed(profile)),'damp')
        note('damp wall patches')

def telephone_box():
    # A cast street box tucked into the lane between the office and the ice works.
    # Hipped shallow crown, opaque glass header, Bakelite equipment visible within.
    x=(LOFTS[6][1]+LOFTS[6][3]/2+LOFTS[7][1]-LOFTS[7][3]/2)*.5
    b=Batch('CallOffice',(x,53.083,GROUND),-.154)
    m='kiosk'
    b.box(0,0,.067,.976,.94,.139,'granite')
    b.box(0,0,.167,.907,.89,.136,'iron')
    b.box(0,0,.313,.874,.874,.223,m)
    b.box(0,.368,1.205,.781,.098,1.68,'cold')
    b.panel(0,.314,1.45,.735,1.062,'linen')
    b.box(0,-.004,2.036,.912,.903,.139,m)
    b.box(0,0,2.253,.928,.928,.081,m)
    b.box(0,0,2.301,.967,.961,.051,'oxide')
    for sign in (-1,1):
        for u in (-1,1):
            b.box(u*.393,sign*.392,1.212,.107,.107,1.921,m)
            b.box(u*.421,sign*.423,1.21,.046,.051,1.62,'oldred')
            b.box(u*.39,sign*.39,2.136,.12,.12,.282,m)
        b.box(sign*.402,0,2.166,.058,.66,.143,'flax')
        b.box(sign*.41,0,1.142,.024,.702,1.51,'deep')
        b.box(sign*.165,-.418,1.163,.034,.05,1.532,m)
        for j in range(9):
            t=.408+j*.195
            b.box(sign*.425,0,t,.051,.72,.034,m)
            if sign==-1: b.box(0,-.428,t,.701,.046,.035,m)
        b.box(sign*.427,0,1.17,.032,.034,1.537,m)
    for a in range(3):
        width=.893-.182*a
        b.box(0,0,2.336+a*.04,width,width,.046,m)
    b.box(0,-.431,2.164,.701,.024,.142,'paraffin')
    lettering(b,0,-.448,2.164,.68,.089,'TELEPHONE','iron',5)
    b.box(0,-.076,1.963,.457,.32,.062,'flax')
    b.box(.109,-.061,1.917,.188,.132,.042,'tea')
    b.box(.309,-.475,1.152,.05,.097,.298,'lead')
    b.box(.313,-.47,1.291,.079,.127,.06,'chrome')
    b.box(0,.165,1.271,.412,.224,.524,'iron')
    b.box(0,.054,1.073,.412,.189,.184,'lead')
    b.beam((0,.054,1.306),(0,.021,1.306),.104,'flax',12,cap=True)
    b.beam((0,.019,1.306),(0,.003,1.306),.061,'iron',10,cap=True)
    b.box(-.211,-.068,1.299,.091,.118,.309,'ink')
    for j in (-1,1):
        b.box(-.181,-.075,1.298+j*.155,.135,.097,.084,'ink')
    b.box(0,.282,1.734,.394,.044,.281,'flax')
    for j in range(4): b.panel(0,.253,1.65+.047*j,.294,.016,'ink')
    b.finish()
    note('cast iron telephone box')

def cycle(i,x,y,yaw,m):
    b=Batch('Roadster%d'%i,(x,y,GROUND),yaw)
    centers=[(-.51,0,.343),(.539,0,.343)]
    for j,(u,v,z) in enumerate(centers):
        shell_ring(b,u,v,z,.318,.028,'rubber',28,5)
        shell_ring(b,u,v,z,.295,.014,'lead',22,4)
        b.beam((u,-.078,z),(u,.077,z),.037,'chrome',9,cap=True)
        for k in range(14):
            a=k*tau/14
            b.beam((u,.046*(-1)**k,z),(u+cos(a)*.288,0,z+.288*sin(a)),.008,'lead')
        for k in range(10):
            a=k*.202+.713
            b.beam((u+.362*cos(a),0,z+.362*sin(a)),(u+.362*cos(a+.202),0,z+.362*sin(a+.202)),.036,'iron')
    for p,q in [((-.51,.343),(-.197,.846)),((-.51,.343),(-.097,.288)),
                ((-.099,.281),(-.234,.941)),((-.199,.817),(.329,.823)),
                ((-.087,.282),(.416,.697)),((.54,.34),(.296,.895)),
                ((.296,.89),(.402,.974))]:
        b.beam((p[0],0,p[1]),(q[0],0,q[1]),.027,m,6,cap=True)
    b.beam((.39,-.228,.965),(.39,.228,.965),.024,'chrome',6)
    for s in (-1,1):
        b.beam((.39,s*.228,.965),(.263,s*.262,.944),.033,'ink',6)
    b.box(-.234,0,.946,.227,.159,.061,'ink')
    shell_ring(b,-.102,-.048,.279,.11,.019,'chrome',14,5)
    b.beam((-.092,-.056,.282),(.018,-.084,.188),.024,'lead')
    b.box(.018,-.092,.172,.093,.123,.032,'rubber')
    b.beam((-.511,-.049,.396),(-.089,-.049,.386),.024,'iron')
    b.beam((-.511,-.049,.305),(-.107,-.049,.169),.015,'ink')
    b.box(-.612,0,.724,.423,.18,.032,'iron')
    b.beam((-.699,-.077,.724),(-.511,-.073,.326),.021,'iron')
    b.box(-.647,-.143,.588,.336,.169,.298,'wood')
    b.box(-.628,-.158,.669,.336,.178,.093,'oldred')
    b.beam((.392,0,.837),(.489,0,.833),.07,'lead',8,cap=True)
    b.beam((-.344,0,.293),(-.387,-.169,.005),.019,'iron')
    b.finish()
    note('roadsters with panniers')

def rescue(x,y,i):
    b=Batch('Rescue%d'%i,(x,y,GROUND),.203)
    b.pole(0,0,0,1.796,.082,'white')
    b.box(0,0,.091,.341,.341,.179,'granite')
    b.box(0,-.084,1.614,.882,.147,.245,'oldred')
    lettering(b,0,-.164,1.614,.792,.146,'DANGER','sign',i)
    b.box(0,-.093,1.127,.63,.124,.098,'iron')
    shell_ring(b,0,-.18,1.013,.346,.091,'rust',24,7)
    for j in range(4):
        a=j*pi/2+.76
        c,s=cos(a),sin(a)
        b.beam((.346*c-.069*s,-.181,1.013+.346*s+.069*c),
               (.346*c+.069*s,-.181,1.013+.346*s-.069*c),.103,'white',8)
    shell_ring(b,0,-.133,1.013,.467,.024,'flax',21,4)
    b.box(0,-.136,.449,.387,.219,.179,'flax')
    b.finish()
    note('lifebelt stations')

def hung_net():
    # A brailed-up drift net in the lane beside the net works. Its cork line
    # is fixed at the jib, the two loose corners trail the gust differently.
    x=(LOFTS[7][1]+LOFTS[7][3]/2+LOFTS[8][1]-LOFTS[8][3]/2)*.5
    top=LOFTS[7][6]-.105
    pos=(x-.072,52.624,top)
    b=Batch('DryingArm',pos)
    b.box(-.309,.589,.083,.153,1.379,.162,'wood')
    b.beam((-.309,1.283,.092),(-.677,1.419,.092),.114,'wood',4,cap=True)
    b.beam((-.308,.028,.11),(-.715,1.297,-.651),.067,'iron')
    b.beam((-.67,0,0),(.683,0,0),.043,'iron',7,cap=True)
    for s in (-1,1): b.beam((s*.513,0,.0),(-.297,.663,.083),.025,'iron')
    b.finish()
    b=Batch('Netting',pos)
    R=Random(SEED+319)
    def pos_at(i,j):
        u=(i+.5*(j%2))/10
        v=j/23
        return ((u-.5)*(.969-.304*v)+.037*sin(12*v+3*u)-.067*v,
                .062*cos(16*u+v*1.8)+.056*sin(v*7-6*u),
                -1.653*v-.217*v*(1-u)-.077*sin(pi*u)-.024)
    for j in range(24):
        for i in range(11-j%2):
            p=pos_at(i,j)
            if j==0:
                b.beam((p[0],0,0),p,.016,'wood')
                if i%2==0:
                    b.pole(p[0],p[1],p[2]-.17,p[2]-.011,.061,'oldred' if i%4 else 'flax',7)
                b.box(*p,.041,.049,.076,'wood')
            if j==23:
                if i%2==1: b.pole(p[0],p[1],p[2]-.09,p[2]+.037,.046,'iron',6)
                continue
            for k in (i+j%2-1,i+j%2):
                if k<0 or k>10-(j+1)%2: continue
                if j>18 and R.random()<.108: continue
                m=R.choice(['rope','rope','flax','moss','wood'])
                b.beam(p,pos_at(k,j+1),.0127,m,3)
        if j>0 and j%2==0:
            for i in (0,10): b.beam(pos_at(i,j-2),pos_at(i,j),.026,'rope',5)
    for i in (0,3,7,10):
        for j in range(0,22,2):
            b.beam(pos_at(i,j),pos_at(i,j+2),.017,'wood')
    ob=b.finish()
    ob.shape_key_add(name='TOWN_NetRest')
    keys=ob.data.shape_keys
    keys.name='TOWN_NetSway'
    for sign,axis in ((-1,0),(1,0),(-1,1),(1,1)):
        key=ob.shape_key_add(name='TOWN_Belly%d_%d'%(axis,sign),from_mix=False)
        for point,vs in zip(key.data,b.v):
            u,v,z=vs
            t=max(0,min(1.,(-z-.092)/1.844))
            if axis==0:
                point.co.x+=t**1.34*sign*.178
                point.co.y-=t*sign*.069
            else:
                point.co.y+=t*sin(u*6+t*5)*sign*.103
                point.co.x+=t*.046*cos(v+t*5)*sign
                point.co.z+=t**2*.073*sign*cos(3*u+t)
        for f in range(-6,127,3):
            a=.338*sin(f*.133)-.637*gust_wave(f,6) if axis==0 else .677*sin(.274*f+.143*sin(f*.156))
            key.value=max(0.,a*sign)
            key.keyframe_insert('value',frame=f)
    keys.animation_data.action.name='TOWN_WindOnNets'
    note('swaying drift net')


# Additions above the alleys. Placed after the old windows so the layout and
# random stream of the original panes on both sides of the water are stable.
def attic_rooms():
    for i,u,width,top,pitch,wall,glass_list in (
        (24,-.27,1.705,1.98,.827,'brick',('cold',)),
        (26,.604,2.794,2.335,1.372,'lime',('ochrelight','cold')),
        (29,.894,2.061,2.193,.537,'lead',('cold','deep')),
        (31,.015,1.709,2.234,1.044,'ash',('darkwork',))):
        _,x,y,w,d,g,h=HOUSES[i]
        rng=Random(SEED+i)
        r=rng.uniform(2.12,3.11)
        e=h-g+rng.uniform(-.28,.36)
        v=1.32 if i==31 else 1.147
        b=Batch('Attic%02d'%i,bpy.data.objects['TOWN_Terrace%02d'%i].location[:])
        low=e+v*r*2/d-.062
        high=low+top
        depth=d*.5-v+.185
        b.box(u,v+depth/2,low+top/2,width,depth,top,wall)
        gable(b,u,v+depth/2,width,depth,high,pitch,wall,'slate')
        for j,m in enumerate(glass_list):
            span=width/len(glass_list)
            a=u+(j-.5*(len(glass_list)-1))*span
            window(b,a,v,high-.943,span*.675,1.344,m,'white' if i!=29 else 'flax',
                   curtain=i!=24 and (j==0 or i==29))
        for s in (-1,1):
            a=u+s*width/2
            b.box(a,v-.023,low+top*.5,.099,.139,top,'stone')
            b.beam((a+.144*s,v-.157,high-.138),(u,v-.157,high+pitch+.072),.096,'lead',4,cap=True)
            b.beam((a,v-.142,high-.081),(u,v-.142,high+pitch-.067),.075,'white',4,cap=True)
            # A crow-stepped stone skew beside one of the slate roofs
            if i==26:
                for k in range(5):
                    q=u+(width*.5+.068)*s*(1-(k+.5)/5)
                    z=high+pitch*(k+1)/5+.17
                    b.box(q,v-.188,z-.237,.305,.344,.521,'ash')
                    b.box(q,v-.19,z+.047,.329,.406,.085,'flax')
                b.box(a+s*.069,v-.185,high+.137,.216,.409,.253,'stone')
                for k in range(3):
                    b.box(a-.06*s,v-.106,high-.478-.581*k,.192,.122,.178,'ash')
            # Slate-hung cheeks with staggered runs of flashing.
            for k in range(5):
                yy=v+.422*k
                hh=e+yy*r*2/d+.199
                b.box(a+.048*s,yy+.224,hh,.115,.447,.23,'lead')
            b.beam((a+.097*s,v-.198,high-.078),(a+.097*s,v+depth,high-.078),.082,'iron',6)
        if i==26:
            b.box(u,v-.191,high+pitch+.362,.352,.409,.48,'lime')
            b.box(u,v-.191,high+pitch+.607,.423,.481,.085,'stone')
        if i!=29:
            b.pole(u,v-.185,high+pitch+.065,high+pitch+.517,.061,'iron',6,.031)
            if i==26:
                b.beam((u,v-.369,high+.411),(u,v-.396,high+.411),.219,'iron',12,cap=True)
                for k in range(3): b.panel(u,v-.401,high+.404+(k-1)*.101,.316,.033,'ash')
        else:
            for k in range(7):
                b.box(u,v-.055,high+.05*k,width*(1-.112*k),.141,.041,'wood')
        b.finish()
        note('high attic bays')

BRAE_TREES=((8.662,120.38,3.15),(40.418,119.18,4.606),(47.162,120.102,3.884),
            (53.935,117.204,3.376),(62.413,120.131,3.427),(63.87,119.706,2.689))

def winter_hedges(soil):
    # Stunted sycamores on the exposed brow. Their fine twigs break the
    # skyline, with the more fragile side branches pointing downwind.
    for i,(x,y,h) in enumerate(BRAE_TREES):
        b=Batch('Bruach%02d'%i,(x,y,soil(x,y)))
        R=Random(1967+i*923)
        tips=Random(3281+i*104)
        def stick(p,vec,r,order):
            q=p+vec
            k=p.lerp(q,.528)+Vector((R.uniform(-.17,.14),R.uniform(-.11,.17),R.uniform(-.12,.18)))*vec.length
            b.beam(p,k,r,'moorwood',3,r*.843)
            b.beam(k,q,r*.829,'moorwood',3,.613*r)
            if order==0:
                # These whippy ends project to a pixel or less on the skyline.
                # Taper each to a point, clustered in fans at the last fork.
                for j in range(8):
                    a=k.lerp(q,tips.uniform(.129,1.0)) if j<4 else q
                    shoot=(vec.normalized()*.74+Vector((tips.uniform(-.913,.762),
                          tips.uniform(-.576,.529),tips.uniform(.062,.984))))
                    shoot.normalize()
                    tangent=Vector((shoot.z,0,-shoot.x)).normalized()*tips.uniform(.013,.026)
                    tip=a+shoot*tips.uniform(.158,.723)
                    b.face([tuple(a-tangent),tuple(a+tangent),tuple(tip)],'moorwood')
                return
            for j in (-1,1):
                v=vec.normalized()*.61+Vector((R.uniform(.24,.935)*j-.211,R.uniform(-.49,.48),R.uniform(.011,.55)))
                v.normalize()
                stick(k.lerp(q,R.uniform(.04,.514)) if j==1 else q,v*R.uniform(.467,.875)*vec.length,
                      r*R.uniform(.497,.762),order-1)
        p=Vector((0,0,-.217))
        k=Vector((-.056,.0,h*.373))
        b.beam(p,k,.149,'moorwood',6,.094)
        for j in range(5):
            v=Vector((R.uniform(-.98,.623),R.uniform(-.624,.724),R.uniform(.329,1.21)))
            v.normalize()
            stick(k.lerp(p,.083*j),v*h*R.uniform(.249,.394),.084-j*.005,2)
        b.finish()
        note('sycamores')

def back_brae():
    # Stone bothies tucked into the slope below the watershed. Sample the
    # actual hill rather than assuming any croft stands on a horizontal plane.
    from mathutils.bvhtree import BVHTree
    me=bpy.data.objects['TOWN_Headland1'].data
    bv=BVHTree.FromPolygons([v.co for v in me.vertices],[f.vertices[:] for f in me.polygons])
    def soil(x,y):
        return bv.ray_cast(Vector((x,y,38)),Vector((0,0,-1)))[0].z
    winter_hedges(soil)
    R=Random(197406)
    for i,(x,y,w,turn) in enumerate(((7.072,115.009,5.61,-.34),(25.97,112.744,5.24,.07),
             (42.205,115.829,6.15,-.16),(48.99,113.818,5.61,-.58),
             (57.58,110.711,4.78,.16),(63.64,113.129,5.48,.38),(70.78,112.404,6.01,.14))):
        z=soil(x,y)
        b=Batch('Hillside%02d'%i,(x,y,z),turn)
        e=R.uniform(2.29,3.29)
        pitch=R.uniform(1.414,2.273)
        wall='chalkhill' if i not in (1,5) else 'ash'
        d=R.uniform(3.318,4.048)
        b.box(0,0,(e-6)/2,w,d,e+6,wall)
        gable(b,0,0,w,d,e,pitch,wall,'moorroof',i!=2)
        for s in (-1,1):
            u=s*(w/2-.233)
            if i==2: continue
            b.box(u,0,e+pitch-.104,.493,.814,1.48,wall)
            b.box(u,0,e+pitch+.651,.617,.886,.129,'moorroof')
            for j in range(2 if s<0 else 1):
                b.pole(u,.28-.413*j,e+pitch+.708,e+pitch+.957+.17*R.random(),.126,'moorwood',6)
        for j in (-1,0,1):
            u=j*w*.309
            y0=-d*.5-.034
            b.box(u,y0,e*.539,.994,.089,1.371,'chalkhill')
            m='ochrelight' if (i,j) in ((0,1),(3,-1),(5,1)) else { (1,0):'rose',(2,-1):'linen',(4,1):'night',(6,0):'linen' }.get((i,j),'moorwood')
            b.panel(u,y0-.049,e*.541,.768,1.132,m)
            b.panel(u,y0-.057,e*.542,.78,.091,'moorwood')
            b.panel(u,y0-.058,e*.542,.069,1.136,'ash')
            b.box(u,y0-.037,e*.541-.655,1.107,.186,.134,'chalkhill')
            note('hill sashes')
        if i!=2:
            b.box(0,-d*.5-.14,e-.045,w+.216,.159,.174,'moorwood')
        else:
            # Pointed heads and drip mouldings. Central light faces the basin.
            for k in (-1,0,1):
                a=k*w*.309
                v=-d*.5-.107
                h=e*.54+.612
                b.face([(a-.462,v,h),(a+.459,v,h),(a,v,h+.558)],'moorwood')
                if not k:
                    b.panel(a,v-.012,h-.535,.417,.852,'tallow')
                    b.panel(a,v-.018,h-.538,.058,.857,'moorwood')
                for sign in (-1,1):
                    b.beam((a-.504*sign,v-.057,h),(a,v-.057,h+.635),.057,'moorroof',4)
                    b.box(a+.481*sign,v-.052,h-.706,.11,.184,1.44,'ash')
            for sign in (-1,1):
                b.beam((sign*w*.5,v,e-.033),(0,v,e+pitch),.144,'moorroof',4)
                b.box(sign*(w*.5-.162),v,e*.535,.286,.327,1.121*e,'chalkhill')
                b.box(sign*(w*.5-.162),v,e*1.11,.334,.38,.205,'ash')
        for side in (-1,1):
            u=side*(w*.5-.214)
            b.pole(u,-d*.5-.143,-1.26,e-.05,.076,'moorwood',5)
            for k in range(5):
                b.box(u,-d*.5-.047,.287+.458*k,.375,.117,.233,'moorroof')
        if i in (1,5):
            # Narrow pitch-black tar return to the roof edge with cast brackets.
            for j in range(5):
                v=-d*.5-.108
                b.box((j-2)*.201*w,v,e-.194,.117,.221,.219,'moorwood')
        if i in (0,3,5):
            a=(-1 if i==3 else 1)*(w*.5-.665)
            b.beam((a,0,e+pitch-.483),(a+.179,0,e+pitch+1.672),.04,'moorwood')
            b.beam((a-.607,-.291,e+pitch+1.521),(a+.782,.291,e+pitch+1.712),.029,'moorwood')
            for k in range(5):
                q=k/4
                x0=a-.607+1.389*q
                h0=e+pitch+1.521+.191*q
                b.beam((x0,-.56+.582*q,h0-.343),(x0,-.022+.582*q,h0+.343),.023,'moorwood')
        if i==2:
            # The tiny kirk's open stone bellcote and its hanging bell
            t=e+pitch
            y0=-d/2-.017
            b.box(0,y0,t-.32,1.492,.879,1.27,wall)
            b.box(0,y0,t+.31,1.623,.952,.183,'moorroof')
            for s in (-1,1):
                b.box(s*.532,y0,t+.981,.282,.685,1.264,wall)
            gable(b,0,y0,1.407,.711,t+1.58,.732,'chalkhill','moorroof')
            b.beam((0,y0,t+.773),(0,y0,t+1.43),.337,'moorwood',8,.128,True)
            b.pole(0,y0,t+.662,t+.809,.091,'moorwood',6)
            b.pole(0,y0,t+2.341,t+3.105,.048,'moorwood',6)
            b.beam((-.235,y0,t+2.826),(.235,y0,t+2.826),.051,'moorwood')
            b.beam((0,y0-.523,e+.534),(0,y0-.591,e+.534),.362,'moorwood',14,cap=True)
            note('open bellcote')
        b.finish()
        note('hillside buildings')
        if i==3:
            u=w*.5-.233
            wind_smoke(53,(x+u*cos(turn)-.28*sin(turn),y+u*sin(turn)+.28*cos(turn),z+e+pitch+1.018),
                       5.893,1.834,.159,.632)
    # Telegraph leads take the line of the road and drop behind the gables.
    for i,(x,y) in enumerate(((22.5,115.091),(65.07,116.887))):
        b=Batch('RidgeLine%d'%i)
        p=None
        for k in range(4):
            u=x+(k-1)*6.11
            v=y+R.uniform(-.574,.477)
            z=soil(u,v)
            t=z+R.uniform(3.196,4.941)-(.921 if i else 0.)
            a=u+R.uniform(-.35,.13)
            b.beam((u,v,z-.467),(a,v,t),.112,'moorwood',5,.067)
            b.box(a,v,t-.276,.837,.1,.097,'moorwood')
            q=(a,v,t-.18)
            if p: catenary(b,p,q,.331,.022,'moorwood',7)
            p=q
        b.finish()

def dock_parcels():
    # Transit boxes in the gap between the bottles. One stack lashed for lifting.
    b=Batch('WestLanding',(0,NORTH,0))
    tyre(b,.487,-.078,Random(SEED+111))
    berth(b,1.564,11,Random(SEED+111))
    b.box(2.182,.32,.193,.196,.263,.968,'wood')
    b.panel(2.182,.179,.206,.114,.821,'white')
    for j in range(5):
        b.panel(2.182,.174,.548-.177*j,.122,.082,'rust')
    b.pole(2.18,.327,.628,.725,.127,'iron',7)
    b.finish()
    R=Random(SEED+34)
    for i,(x,y,n,yaw) in enumerate(((.872,49.139,3,.14),(1.904,49.269,4,-.083),(2.938,49.161,2,.247))):
        b=Batch('HerringBoxes%d'%i,(x,y,GROUND),yaw)
        for j in range(n):
            wooden_box(b,R.uniform(-.04,.04),0,.324*j,.738,.531,.324,
                       R.choice(['flax','white','ochre','wood','rust']),R.uniform(-.081,.109),R)
        if i==1:
            for s in (-1,1):
                b.box(s*.198,-.308,.653,.042,.025,1.306,'tar')
                b.box(s*.198,0,1.311,.043,.638,.043,'iron')
            b.box(-.032,-.321,.846,.249,.018,.179,'white')
            lettering(b,-.032,-.337,.846,.215,.136,'17','rust',44)
        elif i==0:
            shell_ring(b,0,0,1.073,.243,.085,'rope',12,5,'z')
        else:
            tarpaulin(b,0,.024,.29,.834,.613,.476,'rust',R)
        b.finish()
        note('export stacks')


# Assembly -------------------------------------------------------------

def build():
    global col, M, counts
    col=bpy.data.collections.new('TOWN')
    bpy.context.scene.collection.children.link(col)
    M,counts={},Counter()
    palette()
    signal_bunting()
    paint('saltwash',(.752,.647,.461),.617)
    sign_paint('saltwash')
    for name,(rgb,v) in BORROWED.items():
        paint(name,rgb,.37,v)
        glass(name,True)
    surfaces()
    quays()
    telephone()
    cargo()
    telephone_box()
    cycle(0,23.882,52.432,-.190,'moss')
    cycle(1,7.462,52.305,-.195,'oxide')
    rescue(14.605,49.391,0)
    rescue(-6.214,49.512,1)
    fences()
    lamp_posts()
    hills()
    for i,c in enumerate(CROFTS): croft(i,*c)
    for i,t in enumerate(TREES): blackthorn(i,*t)
    for i,block in enumerate(LOFTS): works(i,block)
    for i,block in enumerate(STORES): works(i,block)
    for i,block in enumerate(HOUSES): terrace(i,block)
    stack()
    for i,pos in enumerate(base.TOWN_CRANES): derrick(i,pos)
    for i,(x,y,yaw,m) in enumerate(PARKED): van(i,(x,y,GROUND),yaw,m)
    van(8,(ROUTE[0],ROAD,GROUND),0,'enamel',True)
    ensign()
    hung_net()
    attic_rooms()
    back_brae()
    dock_parcels()
    print('TOWN built',dict(counts))
