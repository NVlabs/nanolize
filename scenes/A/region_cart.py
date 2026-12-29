"""Small self-propelled ground power unit, west apron.

All construction is in metres. Static assemblies have their own mesh each.
Truck coordinates: -x windscreen, -y driver's side. The umbilical and its
receiver use apron coordinates instead. No frame-dependent build state.
"""
from math import pi, tau, sin, cos, exp, sqrt, radians, atan2, tan
from random import Random
import bpy
from mathutils import Vector as V, Matrix, Euler
import base
import shared
import craft

SEED = 730630
L, W, H = base.CART_SIZE
FRONT, SIDE = -L/2, W/2
AXLES = (-1.095, 1.135)
SIDES = (-1,1)
SCREEN_RAKE = .142
SEAT_Y = -.102
TIRE_RES = 84
LUGS = 6
TURN_ANGLE = radians(6.)
TIRE_SAG = (.026,.021,.019,.031)
GRILLE_BARS = 7
LENS_FLUTES = 9
LOUVRES = (7, 8)
ACCESS = ((.164,1.079), (1.218,.991))   # centre x, width
CUTOUT = ((.098,.467), (1.203,.733))    # centre x, louvred opening
BOTTLE_X, BOTTLE_Y = -.391,-.958
BOTTLE_CLIPS = (.973,1.283)
DIALS = ((.453,1.327,.055),(.589,1.326,.042))
STRIPES = 3                    # per half beam
HOSE_R = base.HOSE_D/2
RIB_STEP = .045
HOSE_SIDES = 22
TIE_POS = (.878, -1.159)        # positive from cart, negative from post
CHAFED = ((.429,.652),(4.188,4.552),(-2.137,-1.795))
FLOOR_CRIMP = 4.711
STEPS_PER_RIB = 6
KNOCK = 43
FLAP_DROP = (.398,.286)
FLAP_BEND = (.359,.286)
FLAP_ROWS = 28
REST_COORD = 'CART_Rubber_rest'
PILOT = 1.6

X,Y,Z = V((1,0,0)),V((0,1,0)),V((0,0,1))
FRAMES = {'z':(X,Y,Z),'x':(Y,Z,X),'y':(X,Z,-Y)}

def material(tag, color, rough=.44, metal=0., coat=0., emit=0.):
    m=bpy.data.materials.new('CART_'+tag)
    m.use_nodes=True
    m.diffuse_color=shared._linear('#'+color)
    bs=craft.principled(m)
    for param,value in [('Base Color',m.diffuse_color),('Roughness',rough),
                        ('Metallic',metal),('Coat Weight',coat),('Coat Roughness',.215)]:
        bs.inputs[param].default_value=value
    if emit:
        bs.inputs['Emission Color'].default_value=m.diffuse_color
        bs.inputs['Emission Strength'].default_value=emit
        m.cycles.emission_sampling='NONE'
    return m

class Wear:
    """Object metre masks to localise wear to a particular part of a pressing."""
    def __init__(self,mat,rest=None):
        self.t=mat.node_tree
        self.bs=craft.principled(mat)
        self.co=(self.node('Attribute',attribute_name=rest).outputs['Vector']
                 if rest else self.node('TexCoord').outputs['Object'])
        self.x,self.y,self.z=self.node('SeparateXYZ',self.co).outputs

    def node(self,kind,*inputs,**kw):
        n=self.t.nodes.new('ShaderNode'+kind)
        for k,v in kw.items(): setattr(n,k,v)
        for i,val in enumerate(inputs):
            if isinstance(val,bpy.types.NodeSocket): self.t.links.new(val,n.inputs[i])
            elif isinstance(val,str): n.inputs[i].default_value=shared._linear('#'+val)
            else: n.inputs[i].default_value=val
        return n

    def op(self,kind,*args,clip=False):
        return self.node('Math',*args,operation=kind,use_clamp=clip).outputs[0]

    def scale(self,v,k,add=0.,clip=False):
        return self.op('MULTIPLY_ADD',v,k,add,clip=clip)

    def noise(self,scale,aspect=(1.,1.,1.)):
        co=self.node('VectorMath',self.co,aspect,operation='MULTIPLY').outputs[0]
        n=self.node('TexNoise',co)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=3.8
        n.inputs['Roughness'].default_value=.66
        return n.outputs[0]

    def distance(self,p,radii):
        d=self.node('VectorMath',self.co,p,operation='SUBTRACT').outputs[0]
        v=self.node('VectorMath',d,tuple(1/r for r in radii),operation='MULTIPLY').outputs[0]
        return self.node('VectorMath',v,operation='LENGTH').outputs[1]

    def layer(self,mask,col,rough=None,metal=None):
        for socket,kind,value in [('Base Color','RGBA',col),('Roughness','VALUE',rough),('Metallic','VALUE',metal)]:
            if value is None: continue
            inp=self.bs.inputs[socket]
            if inp.is_linked: src=inp.links[0].from_socket
            else: src=inp.default_value
            if kind=='RGBA':
                new=self.node('MixRGB',mask,src,value).outputs[0]
            else:
                new=self.op('MULTIPLY_ADD',mask,self.op('SUBTRACT',value,src),src)
            self.t.links.new(new,inp)

    def etch(self,height,amount):
        bump=self.node('Bump')
        bump.inputs['Strength'].default_value=.4
        bump.inputs['Distance'].default_value=amount
        self.t.links.new(height,bump.inputs['Height'])
        self.t.links.new(bump.outputs[0],self.bs.inputs['Normal'])

def beam_finish(mat):
    w=Wear(mat)
    # Two halves taped out independently. Paint wraps round the rolled edge.
    coarse=w.noise(14,(1.,.77,1.89))
    fine=w.noise(72)
    lean=w.scale(w.y,.073,.691)
    y=w.op('ABSOLUTE',w.op('ADD',w.y,.011))
    skew=w.op('MULTIPLY_ADD',lean,w.op('SUBTRACT',w.z,.422),y)
    phase=w.scale(fine,.012,w.op('SUBTRACT',skew,.14))
    phase=w.op('FLOORED_MODULO',phase,(SIDE-.016)/STRIPES)
    w.layer(w.op('LESS_THAN',phase,.134),'25221F',.39)
    # The towing eye gets hit every time. Old bare steel under the tow bar,
    # flecks through to red oxide farther out and along the lower flange.
    d=w.distance((FRONT,-.018,.409),(.193,.375,.154))
    patch=w.op('SUBTRACT',w.scale(coarse,2.82,-.57),d)
    lower=w.op('SUBTRACT',w.scale(fine,1.96,-1.14),w.scale(w.z,13.,-3.85))
    wear=w.op('MAXIMUM',patch,lower)
    # One well-used corner struck against the apron steps.
    corner=w.distance((FRONT,-.805,.353),(.102,.194,.108))
    nick=w.op('SUBTRACT',w.scale(fine,4.5,-1.52),corner)
    wear=w.op('MAXIMUM',wear,nick)
    w.layer(w.scale(wear,11.,.53,clip=True),'674336',.62,.27)
    bare=w.scale(wear,12.,-1.27,clip=True)
    w.layer(bare,'91836F',.43,.59)
    w.etch(wear,.00067)

def apron_film(mat, height, amount):
    """Dry brake dust on the skirt. Finer salt sprayed up behind both tyres."""
    w=Wear(mat)
    grit=w.noise(21.,(1.3,.89,.86))
    road=w.noise(4.8,(1.2,.97,.76))
    blot=w.op('ADD',w.scale(road,1.7,-.85),w.scale(grit,.73,-.355))
    fall=w.scale(w.z,-3.48,height*3.48)
    coverage=w.scale(w.op('ADD',fall,blot),amount,clip=True)
    w.layer(coverage,'524B42',.663,.078)

def engine_finish(mat):
    w=Wear(mat)
    # The two pressings have aged differently. A pale, chalked replacement
    # door aft of the gauges still shows the original shade under the lip.
    faded=w.op('GREATER_THAN',w.x,.717)
    faded=w.op('MULTIPLY',faded,w.op('LESS_THAN',w.z,1.466))
    faded=w.op('MULTIPLY',faded,w.op('GREATER_THAN',w.z,.873))
    w.layer(w.scale(faded,.45),'E2D9C2',.59,.026)
    # Hot air darkened the old paint just above the forward bank.
    grime=w.noise(14.,(.74,1.,.37))
    dist=w.distance((.097,-.802,1.415),(.319,.17,.183))
    fan=w.distance((.23,-.812,1.56),(.452,.306,.128))
    patch=w.op('MINIMUM',dist,fan)
    stain=w.op('SUBTRACT',w.scale(grime,1.99,.295),patch)
    # Wipe marks follow the raised lips. Powder in the roots stays dark.
    edge=w.scale(w.y,31.,26.63,clip=True)
    powder=w.op('MULTIPLY',w.scale(stain,.748,clip=True),w.scale(edge,.53,.47))
    w.layer(powder,'524B40',.67,.021)
    # Oil points directly under the hinge pins and a dried run below the
    # filler. Long in the vertical, broken up across the lips of the vents.
    drip=w.noise(18.,(1.63,.97,.16))
    pin=w.distance((.934,-.819,1.349),(.077,.11,.219))
    pin=w.op('MAXIMUM',pin,w.scale(w.z,59.,-84.4))
    filler=w.distance((1.485,-.812,1.392),(.149,.087,.468))
    marks=w.op('SUBTRACT',w.scale(drip,4.05,-1.30),w.op('MINIMUM',pin,filler))
    oil=w.scale(marks,.678,clip=True)
    w.layer(oil,'604E36',.264,.102)
    # Two colours of primer show where the bottom of the door was pushed in.
    ding=w.distance((1.134,-.783,.935),(.31,.076,.069))
    scratch=w.noise(53,(.31,1.,.83))
    chip=w.op('SUBTRACT',w.scale(scratch,3.7,-1.195),ding)
    w.layer(w.scale(chip,9.,.32,clip=True),'6B5242',.52)
    w.layer(w.scale(chip,12.,-2.18,clip=True),'928C7C',.549,.61)

def lower_finish(mat):
    w=Wear(mat)
    # The battery lid catches a boot at the step. A narrow fan of road dirt
    # starts behind the front arch. A wider, duller one follows the rear.
    shoe=w.distance((-.033,-.858,.495),(.194,.053,.120))
    shoe=w.op('MINIMUM',shoe,w.distance((.015,-.854,.672),(.247,.046,.035)))
    fore=w.distance((-.674,-.823,.414),(.158,.119,.236))
    aft=w.distance((1.586,-.822,.451),(.201,.107,.224))
    splashes=w.op('MINIMUM',w.op('MINIMUM',fore,aft),shoe)
    road=w.noise(14.7,(1.2,.77,.655))
    mud=w.scale(w.op('SUBTRACT',w.scale(road,3.353,-.264),splashes),.591,clip=True)
    w.layer(mud,'655445',.713,.033)
    fine=w.noise(61.,(.387,1.,1.38))
    nick=w.op('SUBTRACT',w.scale(fine,4.84,-2.09),shoe)
    w.layer(w.scale(nick,8.,clip=True),'74503D',.63,.14)
    w.layer(w.scale(nick,12.,-3.76,clip=True),'958D77',.323,.64)
    w.etch(w.scale(nick,5.,clip=True),.00053)

def skirt_finish(mat):
    # Local z is measured downwards from the pivot. Dust caught in the exposed
    # canvas reinforces the moving edge against the dark underbody.
    w=Wear(mat,REST_COORD)
    weave=w.noise(49.,(.616,1.,1.27))
    heel=w.scale(w.z,-9.83,-2.022,clip=True)
    dust=w.op('MULTIPLY',heel,w.scale(weave,2.42,-.62,clip=True))
    w.layer(dust,'64594D',.681)
    # Faded daffodil wrapped round the buffer. Broken diagonally where the
    # canvas folds, this last stroke of paint follows the rubber on impact.
    band=w.op('ABSOLUTE',w.scale(w.x,-.333,w.scale(w.z,1.,.286)))
    broken=w.op('SUBTRACT',w.scale(weave,.035,.014),band)
    off=w.distance((-.004,-.033,-.273),(.048,.04,.037))
    scrape=w.op('SUBTRACT',w.scale(weave,3.,-.965),off)
    paint=w.op('MULTIPLY',w.scale(broken,327.,.35,clip=True),w.scale(scrape,-8.,1.,clip=True))
    w.layer(paint,'DBA54B',.467,.112)
    # Canvas showing through at the scoured lower edge.
    cut=w.distance((.018,-.043,-.365),(.096,.035,.045))
    cord=w.op('SUBTRACT',w.scale(weave,4.35,-1.22),cut)
    w.layer(w.scale(cord,4.47,clip=True),'9D8970',.742)
    w.etch(weave,.0013)

def arch_finish(mat):
    w=Wear(mat)
    # The lip is rubbed back by tools and feet in two arcs of differing length.
    f=w.distance((-1.352,-.843,.59),(.238,.064,.202))
    g=w.distance((1.218,-.842,.694),(.287,.064,.133))
    fine=w.noise(20.,(1.,1.,1.18))
    d=w.op('MINIMUM',f,g)
    mask=w.op('SUBTRACT',w.scale(fine,5.5,-1.7),d)
    w.layer(w.scale(mask,9.,.4,clip=True),'765042',.59,.27)
    w.layer(w.scale(mask,11.,-2.85,clip=True),'BCB9AA',.293,.63)

def bottle_finish(mat):
    w=Wear(mat)
    # Vermilion is missing around the foot that bangs into the cradle and
    # beside the quick-release. The underlying primer is ochre.
    d=w.distance((BOTTLE_X-.015,BOTTLE_Y-.094,1.217),(.068,.054,.085))
    heel=w.distance((BOTTLE_X-.009,BOTTLE_Y-.082,.946),(.148,.095,.049))
    rough=w.noise(35.)
    mask=w.op('SUBTRACT',w.scale(rough,4.28,-1.278),w.op('MINIMUM',d,heel))
    w.layer(w.scale(mask,12.,.68,clip=True),'DBBF8B',.674,.11)
    w.layer(w.scale(mask,15.,-3.2,clip=True),'705348',.412,.465)
    w.etch(w.scale(mask,1.39,clip=True),.00036)

def cab_finish(mat):
    w=Wear(mat)
    # Most of the old enamel is still quite sound. Work chafes the corners
    # and the area around the door latch. Dirty water runs from the hinges.
    handle=w.distance((-.821,-.779,1.062),(.168,.059,.096))
    hinges=w.distance((-1.59,-.748,.964),(.074,.121,.237))
    sill=w.distance((-1.179,-.778,.797),(.357,.039,.042))
    touch=w.op('MINIMUM',handle,w.op('MINIMUM',hinges,sill))
    oily=w.scale(w.op('SUBTRACT',w.scale(w.noise(29.,(1.,1.,.3)),1.6,.42),touch),.615,clip=True)
    w.layer(oily,'665345',.335,.201)
    chipped=w.op('SUBTRACT',w.scale(w.noise(68.,(.409,1.,1.31)),4.8,-2.325),touch)
    w.layer(w.scale(chipped,14.,clip=True),'937C63',.483,.31)
    w.layer(w.scale(chipped,12.,-.872,clip=True),'615853',.358,.66)
    # Hinges wick black grease down along the leading edge. The old driver's
    # door has a patch of chalked paint buffed back by a trouser leg.
    rub=w.distance((-1.046,-.776,.938),(.307,.044,.108))
    shine=w.op('SUBTRACT',w.scale(w.noise(12.4,(.54,1.,1.41)),1.08,.518),rub)
    w.layer(w.scale(shine,.49,clip=True),'A5967B',.24,.135)
    pin=w.distance((-1.574,-.772,.978),(.049,.112,.218))
    dirt=w.op('SUBTRACT',w.scale(w.noise(34.,(1.24,.7,.18)),2.23,-.08),pin)
    w.layer(w.scale(dirt,.684,clip=True),'554236',.47,.124)
    w.etch(w.scale(chipped,6.,clip=True),.00041)

def bonnet_finish(mat):
    # The driver's side catch has lost more paint. A worn half moon under
    # the key and two old runs along the bottom fold break up the reflection.
    w=Wear(mat)
    latch=w.distance((-1.753,-.371,.933),(.056,.14,.11))
    far=w.distance((-1.746,.366,.90),(.047,.092,.085))
    lock=w.distance((-1.759,.023,.947),(.042,.079,.048))
    use=w.op('MINIMUM',w.op('MINIMUM',latch,far),lock)
    drip=w.noise(23.,(.88,1.58,.22))
    lip=w.distance((-1.745,0.,.854),(.072,.64,.031))
    stain=w.op('SUBTRACT',w.scale(drip,2.85,-.35),w.op('MINIMUM',use,lip))
    w.layer(w.scale(stain,.47,clip=True),'795F47',.58,.12)
    grain=w.noise(56.,(1.,.61,1.2))
    chip=w.op('SUBTRACT',w.scale(grain,4.75,-2.162),use)
    w.layer(w.scale(chip,7.4,clip=True),'83513F',.616,.165)
    w.layer(w.scale(chip,9.,-2.9,clip=True),'8F8A80',.36,.59)
    w.etch(w.scale(chip,5.,clip=True),.00059)

def glass_finish():
    # Flat safety glass. Two air-glass interfaces, slight blue-green absorption
    # and a milky lower corner from a failing laminate.
    glass=material('SafetyGlass','D3DFE2',.053,1.)
    w=Wear(glass)
    # One replacement pane is greener. The slight V at the meeting rail
    # changes the angle of the reflection across the split.
    replacement=w.op('MULTIPLY',w.op('LESS_THAN',w.x,-1.532),w.op('LESS_THAN',w.y,-.01))
    tint=w.node('MixRGB',replacement,(.91,.938,.938,1),(.746,.874,.826,1))
    through=w.node('BsdfTransparent',tint.outputs[0])
    # A parallel pane transfers a ray to the other side without changing its
    # direction. Transparent rays don't turn inside the slab, so compensate
    # for the Fresnel node inverting the IOR on the exit face.
    inside=w.node('NewGeometry').outputs['Backfacing']
    ior=w.scale(inside,1./1.512-1.512,1.512)
    fres=w.node('Fresnel',ior).outputs[0]
    mix=w.node('MixShader',fres,through.outputs[0],w.bs.outputs[0])
    # The last pass of the wipers took salt off two narrow fans. Leave the
    # glazing quiet enough to see the silhouette of the steering wheel.
    corner=w.distance((-1.598,.632,1.317),(.117,.15,.191))
    fine=w.noise(36)
    cloud=w.scale(w.op('SUBTRACT',w.scale(fine,.847,.899),corner),1.28,clip=True)
    front=w.op('MULTIPLY',w.op('LESS_THAN',w.op('ABSOLUTE',w.y),.69),
               w.op('LESS_THAN',w.x,-1.528))
    d0=w.distance((-1.62,.523,1.202),(4.,.465,.462))
    d1=w.distance((-1.62,-.523,1.202),(4.,.472,.469))
    radius=w.op('MINIMUM',d0,d1)
    edge=w.scale(radius,41.,-40.,clip=True)
    residue=w.scale(w.noise(8.,(.7,1.49,.67)),.176,-.02)
    trail=w.scale(w.noise(2.93,(.88,3.13,.34)),.123,-.032)
    film=w.op('MULTIPLY',w.op('MULTIPLY',edge,front),w.scale(w.op('ADD',residue,trail),1.63))
    # Tide marks of evaporated salt remain just below the window run.
    # Slightly streakier in front of the latch on the sliding pane.
    side=w.op('LESS_THAN',w.y,-.716)
    swipe=w.distance((-.993,-.74,1.497),(.435,.12,.32))
    track=w.noise(13.8,(1.63,1.,.18))
    salt=w.scale(track,.515,-.035,clip=True)
    streak=w.op('MULTIPLY',salt,w.scale(swipe,1.32,-.456,clip=True))
    fog=w.op('MAXIMUM',w.op('MULTIPLY',side,streak),w.op('MAXIMUM',film,cloud))
    dust=w.node('BsdfDiffuse',(.387,.369,.326,1),.68)
    out=w.node('MixShader',fog,mix.outputs[0],dust.outputs[0])
    w.t.links.new(out.outputs[0],next(n for n in w.t.nodes if n.type=='OUTPUT_MATERIAL').inputs[0])
    return glass

def arrange_nodes(mat):
    """Arrange each shader tree in columns so the next pass can tune it."""
    tree=mat.node_tree
    out=next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL')
    depth={}
    def visit(n,d):
        if depth.get(n,-1)>=d: return
        depth[n]=d
        for socket in n.inputs:
            for link in socket.links:
                visit(link.from_node,d+1)
    visit(out,0)
    y={}
    for n,d in depth.items():
        pos=y.get(d,0)
        n.location=(460.-d*326,pos)
        y[d]=pos-{'BSDF_PRINCIPLED':790,'TEX_NOISE':488,'MAPPING':438,'TEX_COORD':336}.get(n.type,274)


def finishes():
    m = dict(ivory=material('Ivory','C6BDA7',.406,.045,.111),
        genny=material('Cooling_doors','B5AD97',.443,.044,.104),
        panel=material('Repaint','B9B19F',.454,.057,.091),
        light=material('Sunbleached','D4CCB5',.382,.05,.137),
        primer=material('Oxide','7D5142',.61,.11),
        charcoal=material('Mounts','413E38',.48,.39),
        recess=material('Unlit','1C1B1B',.72),
        lath=material('Vent','716D62',.43,.28),
        zinc=material('Zinc','A49F92',.355,.76),
        iron=material('Cast','686058',.51,.57),
        brass=material('Brass','997244',.37,.69),
        vinyl=material('Vinyl','352F2A',.59),
        welt=material('Seat_welting','A48A65',.56),
        sunburn=material('Seat_crown','75533A',.52,.013,.092),
        bakelite=material('Wheel_grip','262622',.325,.087,.117),
        oldpaint=material('Undercoat','B09876',.636,.09),
        rust=material('Rust','583525',.727,.121),
        shoe=material('Stop','46413C',.733),
        cord=material('Spliced_hemp','A39578',.823),
        card=material('Old_ticket','C6B999',.741),
        black=material('Stripe','272421',.38,.07,.14),
        yellow=material('Daffodil','F2B832',.395,.075,.16),
        red=material('Bottle','E84224',.358,.045,.258),
        amber=material('Bakelite','BD611B',.20,.13,.39),
        pilot=material('EMIT_Indicator','FFAC46',.235,.11,.43,emit=PILOT),
        lens=material('Mirror','A39F92',.185,.51,.41),
        reflector=material('Silvering','A4AFB3',.173,.943),
        headglass=material('ReededGlass','D5DFE0',.083),
        wing=material('Wheelarches','BFB6A4',.421,.069,.131),
        rim=material('Old_hub','A6A08B',.453,.28,.063),
        spare=material('Replacement','766F61',.432,.36,.136),
        inboard=material('Inner_wall','1E1D1B',.877),
        tire=material('Tire','282626',.72),
        tread=material('Tread','383631',.68),
        scuff=material('Scuff','5E5550',.72),
        rubber=material('Hose','232224',.5),
        skirt=material('Skirt','242427',.461),
        tape=material('Tape','35383A',.278),
        dusty=material('Abrasion','968F85',.654),
        rubbed=material('Polished_rib','615D59',.305),
        canvas=material('Binding','C9BD9F',.528),
        ferrule=material('Cadmium_clamp','B8AD92',.351,.695),
        braid=material('Braid','8D7A61',.523,.159),
        glass=glass_finish())
    for i,key in enumerate(['ivory','panel','light','tire','rubber','charcoal','yellow','red','lath','genny','wing','rim','spare','tread']):
        craft.vary(m[key],hue=.008,value=.14,rough=.12,scale=4.3,seed=SEED%41+i)
    for i,key in enumerate(['ivory','panel','yellow','genny','wing','rim']):
        craft.grime(m[key],amount=.54,height=.95,seed=7+i)

    for key,h,k in [('panel',.73,.596),('wing',.818,.698),('rim',.559,.552),
                    ('ivory',.84,.44),('lath',.684,.73)]:
        apron_film(m[key],h,k)

    # Inside the arches the dusty face has lost the sheen of the casing.
    craft.principled(m['inboard']).inputs['Specular IOR Level'].default_value=.215
    craft.principled(m['headglass']).inputs['Transmission Weight'].default_value=.94
    beam_finish(m['yellow'])
    engine_finish(m['genny'])
    lower_finish(m['panel'])
    skirt_finish(m['skirt'])
    arch_finish(m['wing'])
    bottle_finish(m['red'])
    cab_finish(m['ivory'])
    bonnet_finish(m['light'])
    for mat in m.values(): arrange_nodes(mat)
    return m

def unit_frame(axis):
    if isinstance(axis,str):
        return FRAMES[axis]
    n=V(axis).normalized()
    u=(Z if abs(n.z)<.9 else X).cross(n).normalized()
    return u,n.cross(u),n

def rounded(w,h,r,seg=3):
    """Counter-clockwise rounded rectangle in the plane, origin at centre."""
    if r<=0:
        return [(-w,-h),(w,-h),(w,h),(-w,h)]
    r=min(w,h,r)
    return [(a*(w-r)+r*cos((q+j/seg)*pi/2),b*(h-r)+r*sin((q+j/seg)*pi/2))
        for q,(a,b) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))) for j in range(seg+1)]

def fillet(poly,rad,seg=5):
    """Round a convex CCW path, keeping straight tangents between corners."""
    pts=[V(q) for q in poly]
    corners=[]
    for i,p in enumerate(pts):
        a,b=pts[i-1],pts[(i+1)%len(pts)]
        u,v=(a-p).normalized(),(b-p).normalized()
        r=rad[i] if isinstance(rad,(tuple,list)) else rad
        if r==0:
            corners.append(tuple(p))
            continue
        delta=(u.angle(v))*.5
        reach=min(r/tan(delta),.49*(p-a).length,.49*(p-b).length)
        centre=p+(u+v).normalized()*reach/cos(delta)
        first=p+u*reach-centre
        angle=atan2(first.y,first.x)
        for j in range(seg+1):
            t=angle+(pi-2*delta)*j/seg
            corners.append(tuple(centre+V((cos(t),sin(t)))*first.length))
    return corners

class Parts:
    def __init__(self,rig,tag,apron=False):
        self.rig=rig
        self.tag='CART_'+tag
        self.parent=rig.apron if apron else rig.truck
        self.v,self.f,self.slots,self.mat,self.smooth=[],[],{},[],[]

    def face(self,ids,m,smooth=False):
        self.f.append(ids)
        self.mat.append(self.slots.setdefault(m,len(self.slots)))
        self.smooth.append(smooth)

    def finish(self):
        name=self.tag
        data=bpy.data.meshes.new(name)
        data.from_pydata(self.v,[],self.f)
        for key in self.slots:
            data.materials.append(self.rig.mat[key])
        data.polygons.foreach_set('material_index',self.mat)
        data.polygons.foreach_set('use_smooth',self.smooth)
        data.update()
        obj=bpy.data.objects.new(name,data)
        self.rig.coll.objects.link(obj)
        obj.parent=self.parent
        return obj

    def loft(self,rows,m,smooth=True,cap=True,wrap=True):
        n=len(rows[0])
        k=len(self.v)
        for i,row in enumerate(rows):
            self.v.extend(row)
            if i==0:
                if cap: self.face(tuple(range(k+n-1,k-1,-1)),m)
                continue
            b=k+n*(i-1)
            for j in range(n if wrap else n-1):
                a=b+j
                c=b+(j+1)%n
                self.face((a,c,c+n,a+n),m,smooth)
        if cap:
            self.face(tuple(range(len(self.v)-n,len(self.v))),m)

    def box(self,p,size,m,rad=0.,axis='z',rot=None,edge=None,seg=3):
        """Pressed box with a corner radius in the given plane and rolled edges."""
        u,v,n=unit_frame(axis)
        d=V(size)/2
        w,h,t=(abs(d.dot(a)) for a in (u,v,n))
        if rot:
            mat=Euler(rot).to_matrix()
            u,v,n=(mat@a for a in (u,v,n))
        rad=min(w*.995,h*.995,rad)
        bevel=min(rad*.92,t*.93,edge if edge is not None else rad*.67)
        profile=[(-t,0),(t,0)]
        if bevel>0:
            f=bevel*.293
            profile=[(-t,bevel),(-t+f,f),(-t+bevel,0),(t-bevel,0),(t-f,f),(t,bevel)]
        p=V(p)
        rows=[[p+u*x+v*y+n*z for x,y in rounded(w-s,h-s,rad-s,seg)]
            for z,s in profile]
        self.loft(rows,m,rad>0)

    def panel(self,xy,a,b,m,axis='y'):
        u,v,n=unit_frame(axis)
        self.loft([[x*u+y*v+z*n for x,y in xy] for z in (a,b)],m,False)

    def seal(self,poly,r,xyz,width,depth,m):
        # Closed gasket cross-section running around a rounded aperture.
        shell=fillet(poly,r)
        edges=[]
        for i,(x,y) in enumerate(shell):
            tangent=(V(shell[(i+1)%len(shell)])-V(shell[i-1])).normalized()
            vec=V((tangent.y,-tangent.x))
            edges.append([xyz(x+vec.x*k*width,y+vec.y*k*width,z*depth) for k,z in
                          ((1.,-.45),(.99,.63),(.66,.98),(-.55,1.),(-.99,.69),(-1.,-.51),
                           (-.65,-1.),(.81,-1.),(1.,-.45))])
        self.loft(list(zip(*edges)),m,cap=False)

    def turn(self,p,axis,profile,m,count=24,smooth=True,cap=True):
        """Lathed profile in (distance along axis, radius) pairs."""
        u,v,n=unit_frame(axis)
        p=V(p)
        rays=[u*cos(i*tau/count)+v*sin(i*tau/count) for i in range(count)]
        self.loft([[p+d*n+r*ray for ray in rays] for d,r in profile],m,smooth,cap)

    def rod(self,p,q,r,m,count=12,r2=None,lip=0):
        p,q=V(p),V(q)
        d=q-p
        r2=r if r2 is None else r2
        profile=[(0,r),(d.length,r2)]
        if lip:
            profile=[(0,r-lip),(lip,r),(d.length-lip,r2),(d.length,r2-lip)]
        self.turn(p,d,profile,m,count,count>8)

    def pipe(self,points,r,m,count=10):
        pts=list(map(V,points))
        rows=[]
        for i,p in enumerate(pts):
            n=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
            if i==0: u=unit_frame(n)[0]
            else: u=(u-n*u.dot(n)).normalized()
            v=n.cross(u)
            rows.append([p+r*(u*cos(j*tau/count)+v*sin(j*tau/count)) for j in range(count)])
        self.loft(rows,m)

class Rig:
    def __init__(self):
        self.coll,self.apron=base.package('CART')
        self.truck=bpy.data.objects.new('CART_Truck',None)
        self.coll.objects.link(self.truck)
        self.truck.parent=self.apron
        self.truck.location=base.CART
        self.truck.rotation_euler.z=base.CART_YAW
        self.mat=finishes()
        self.rng=Random(SEED)

def chassis(rig):
    a=Parts(rig,'Channel_frame')
    a.box((.17,0,.52),(2.963,.989,.36),'charcoal',.051)
    for s in SIDES:
        a.box((.006,s*.449,.313),(3.53,.128,.181),'iron',.012)
        a.box((.023,s*.467,.224),(3.454,.126,.026),'charcoal',.007)
        a.box((.028,s*.639,.349),(1.394,.313,.193),'iron',.027)
        a.box((-.976,s*.458,.262),(.712,.107,.193),'charcoal',.019)
    for x in AXLES:
        a.rod((x,-.717,.32),(x,.717,.32),.095,'iron')
        a.rod((x,-.218,.319),(x,.218,.319),.15,'charcoal',16)
    # Dropped rear crossmember, with a folded flange below the journals.
    # The spring leaves sit just inside each rim under the live axle.
    a.box((1.51,0,.233),(.125,1.025,.188),'charcoal',.017)
    a.box((1.506,0,.142),(.167,1.071,.024),'iron',.009)
    for side in SIDES:
        a.rod((1.135,side*.501,.319),(1.135,side*.594,.319),.153,'charcoal',32,lip=.012)
        for leaf in range(3):
            half=.4-leaf*.082
            rows=[]
            for i in range(19):
                dx=half*(i/9-1)
                z=.164+.677*dx**2-.013*leaf
                rows.append([(1.135+dx,.343*side+y,z+dz) for y,dz in
                             ((-.051,-.006),(.051,-.006),(.051,.006),(-.051,.006))])
            a.loft(rows,'iron' if leaf==0 else 'charcoal',False)
        a.box((1.135,side*.343,.122),(.19,.13,.02),'charcoal',.006)
        for dx in (-.071,.071):
            a.rod((1.135+dx,side*.343,.096),(1.135+dx,side*.343,.285),.012,'iron')
            a.rod((1.135+dx,side*.343,.103),(1.135+dx,side*.343,.114),.021,'iron',6)
        for x in (.735,1.535):
            a.rod((x,side*.292,.27),(x,side*.426,.27),.037,'charcoal',16)
    a.box((.013,0,.754),(3.448,1.577,.114),'ivory',.027)
    for s in SIDES:
        profile=[(-1.701,.346)]
        for x in AXLES:
            for i in range(25):
                ang=pi-i*pi/24
                profile.append((x+.397*cos(ang),.345+.375*sin(ang)))
        profile.extend([(1.748,.343),(1.748,.789),(-1.701,.789)])
        d=-s*.727
        a.panel(profile,d-.09,d+.09,'panel')
        a.box((.019,.811*s,.783),(3.437,.024,.033),'ivory',.008,'y')
        a.box((.021,.812*s,.354),(1.437,.031,.029),'lath',.006,'y')
    a.box((1.728,0,.401),(.161,1.646,.235),'charcoal',.032,'x')
    a.box((1.699,0,.548),(.133,1.665,.033),'panel',.011)
    for s in SIDES:
        a.box((1.68,.82*s,.664),(.086,.022,.139),'iron',.019,'y')
        a.rod((1.684,.823*s,.674),(1.684,.839*s,.674),.034,'red',14,lip=.004)
        a.box((1.661,.827*s,.412),(.093,.045,.173),'rubber',.017,'y')
    a.finish()
    wheelarches(rig)
    step(rig)

def wheelarches(rig):
    for s in SIDES:
        a=Parts(rig,'Wings_'+('P' if s<0 else 'S'))
        for x in AXLES:
            # Folded steel arch over the wheel opening with a turned-over lip.
            profile=[(.626,.394),(.802,.394),(.827,.404),(.842,.401),
                     (.854,.392),(.854,.379),(.847,.37),(.828,.368),
                     (.655,.368),(.626,.377),(.626,.394)]
            rows=[]
            for i in range(43):
                t=pi*i/42
                if s==1: t=pi-t
                rows.append([(x+r*cos(t),s*y,.344+.963*r*sin(t)) for y,r in profile])
            # Build the outer and inner portions in one turn.
            a.loft(rows,'wing',cap=False,wrap=False)
            for j in (0,42):
                first=j*len(profile)+len(a.v)-43*len(profile)
                a.face(tuple(range(first,first+len(profile)-1)),'wing')
            # Little hinges on a mudflap that has been pushed back by the tread.
            a.box((x+.389,s*.71,.316),(.049,.236,.081),'iron',.011,'x')
            a.box((x+.402,s*.714,.236),(.021,.227,.185),'rubber',.023,'x',
                  (.023 if s<0 else -.015,-.151 if x<0 else -.107,0))
            a.rod((x+.378,s*.842,.323),(x+.418,s*.842,.323),.014,'zinc',8)
        a.finish()

def scrape(a,p,dx,dz,tilt,m):
    # A torn-edged scuff on a vertical surface facing port.
    xy=[]
    for j in range(24):
        t=tau*j/24
        r=a.rig.rng.uniform(.656,1.18)
        x=r*dx*.5*cos(t)
        xy.append((p[0]+x,p[2]+tilt*x+r*dz*.5*sin(t)))
    a.panel(xy,-p[1]-.0047,-p[1]+.00075,m)

def edge_chips(rig):
    """Corrosion under broken paint, grouped around the door and tray seams."""
    a=Parts(rig,'Flaked_edges')
    # The long ones follow a fold. A scratch below the hinge turns down.
    marks=(
        (-1.562,-.7793,.884,.042,.074,-.38),
        (-1.494,-.7796,.862,.092,.029,-.03),
        (-1.314,-.7793,.853,.057,.018,.12),
        (-.747,-.7793,1.021,.065,.055,.29),
        (-.724,-.7797,.938,.034,.046,-.17),
        (-.239,-.8233,.783,.166,.027,-.018),
        (.255,-.8234,.789,.089,.014,.09),
        (.364,-.8367,.857,.117,.026,-.018),
        (1.623,-.8042,1.393,.074,.046,.57),
        (1.666,-.8032,1.285,.043,.139,.11),
        (1.525,-.8368,.859,.141,.022,.022))
    for i,(x,y,z,w,h,slope) in enumerate(marks):
        scrape(a,(x,y,z),w,h,slope,'rust')
        scrape(a,(x-w*.11,y-.00087,z+.05*h),w*.68,h*.59,slope,
               'oldpaint' if i in (1,3,6,8) else 'iron')
        scrape(a,(x+.41*w,y-.00086,z+.4*w*slope+h*.32),.187*w,.41*h,slope,'primer')
    a.finish()

def step(rig):
    a=Parts(rig,'Step_and_battery')
    # A small open tread behind the driver's wheel. Four shoe scrapes
    # spill down the riser, with a worn leading edge on the lower step.
    a.box((-.425,-.831,.537),(.457,.051,.368),'lath',.03,'y')
    a.box((-.425,-.858,.531),(.425,.015,.312),'charcoal',.026,'y')
    for x in (-.644,-.209):
        a.box((x,-.875,.522),(.022,.147,.37),'wing',.013,'x')
        for z in (.365,.675):
            a.rod((x,-.929,z),(x,-.958,z),.012,'iron',8)
    a.box((-.425,-.835,.354),(.434,.064,.139),'panel',.018,'y')
    a.box((-.425,-.887,.417),(.462,.182,.04),'zinc',.022)
    a.box((-.425,-.894,.435),(.425,.137,.012),'iron',.009)
    a.box((-.425,-.912,.413),(.366,.137,.016),'iron',.006)
    for i in range(10):
        # The centre teeth have taken most of the shine.
        a.box((-.6115+i*.041,-.914,.445),(.017,.106,.013),
              'zinc' if i in (2,3,5,6,7) else 'iron',.004)
    a.box((-.422,-.932,.407),(.431,.095,.029),'lath',.007)
    a.box((-.383,-.978,.411),(.234,.012,.022),'zinc',.007,'y',(0,.025,0))
    # Folded kick plate below the tread. Four distinct heel sweeps,
    # polished at the top of the stroke where the boot clears the step.
    a.box((-.425,-.898,.332),(.419,.081,.128),'lath',.022,'y',edge=.009)
    a.box((-.425,-.936,.335),(.39,.014,.111),'lath',.012,'y')
    for x,z,w,h,slope in [(-.558,.348,.108,.044,-.434),(-.467,.311,.151,.029,-.084),
                           (-.411,.353,.085,.037,-.309),(-.319,.324,.122,.035,.391)]:
        scrape(a,(x,-.9432,z),w,h,slope,'vinyl')
        scrape(a,(x-.006,-.9441,z+.012),w*.77,h*.33,slope,'zinc')
    for x in (-.599,-.251):
        a.rod((x,-.937,.334),(x,-.952,.334),.011,'iron',6,lip=.002)
    # The hinged battery cover is drawn from sheet with a recessed centre.
    a.box((.257,-.809,.55),(.782,.054,.371),'charcoal',.029,'y')
    rows=[]
    for y,rx,rz,r in ((.828,.377,.168,.018),(.849,.383,.176,.027),
                      (.855,.381,.173,.026),(.858,.374,.167,.025),
                      (.858,.296,.121,.047),(.856,.289,.114,.044),
                      (.845,.274,.10,.038),(.842,.263,.089,.034)):
        rows.append([(.257+dx,-y,.55+dz) for dx,dz in rounded(rx,rz,r,6)])
    a.loft(rows,'panel')
    a.box((.257,-.862,.695),(.735,.034,.027),'ivory',.011)
    # Shallow finger pull, with a little of the original plating left.
    a.box((.241,-.842,.577),(.197,.018,.069),'lath',.029,'y')
    a.box((.239,-.847,.574),(.147,.017,.043),'recess',.021,'y')
    a.box((.242,-.865,.599),(.206,.058,.036),'panel',.013,'y',(.137,.035,0))
    a.rod((.173,-.891,.586),(.291,-.891,.582),.006,'zinc',10)
    for x in (.156,.324):
        a.rod((x,-.861,.594),(x,-.897,.594),.008,'iron',8)
    for x in (-.067,.588):
        a.box((x,-.863,.627),(.048,.018,.138),'lath',.011,'y')
        a.rod((x,-.871,.599),(x,-.889,.599),.016,'zinc',6)
        a.box((x,-.849,.389),(.092,.038,.052),'iron',.012,'y')
        a.rod((x-.057,-.869,.385),(x+.057,-.869,.385),.016,'zinc',12,lip=.004)
    a.finish()

def wheel(rig,x,side,i):
    a=Parts(rig,'Tire_'+('Front' if x<0 else 'Back')+('_P' if side<0 else '_S'))
    r=.335 if x<0 else .349
    h=r-TIRE_SAG[i]
    axle=V((x,side*.691,h))
    angle=(TURN_ANGLE*(1-.085*side)) if x<0 else 0.
    norm=V((-sin(angle),cos(angle),0.))*side
    across=V((cos(angle),sin(angle),0.))
    # Full section with rolled shoulders, circumferential grooves, a worn
    # mould line and a folded bead at the rim. The ground carries each tyre.
    section=[(0,r-.009),(.004,r-.009),(.007,r),(.049,r),(.051,r-.009),(.058,r-.009),
             (.061,r),(.083,r-.001),(.093,r-.003),(.107,r-.013),
             (.115,r-.023),(.122,r-.042),(.127,r-.049),(.1275,r-.055),
             (.126,r-.056),(.13,r-.069),(.131,r-.098),(.129,.219),
             (.13,.213),(.128,.207),(.124,.205),(.112,.183),(.093,.171)]
    section=[(-d,rad) for d,rad in section[:0:-1]]+section
    rows=[]
    for d,radius in section:
        row=[]
        for j in range(TIRE_RES):
            phi=tau*(j+i*.37)/TIRE_RES
            q=across*cos(phi)-side*Z*sin(phi)
            # Stagger the open shoulder blocks, carry a little apron dust.
            rad=radius
            if abs(d)>.067 and radius>r-.046:
                if (j+(1 if d<0 else 0))%3==0: rad-=.0061
            row.append(axle+d*norm+rad*q)
        rows.append(row)
    a.loft(rows,'tire',cap=False)
    for j in range(len(section)-1):
        d,radius=section[j]
        if d<-.116:
            inner=a.slots.setdefault('inboard',len(a.slots))
            a.mat[j*TIRE_RES:(j+1)*TIRE_RES]=[inner]*TIRE_RES
        elif abs(d)<.116 and radius>r-.018:
            for k in range(TIRE_RES):
                if k%3 or abs(d)<.074:
                    a.mat[j*TIRE_RES+k]=a.slots.setdefault('tread',len(a.slots))
    for j,p in enumerate(a.v):
        f=max(0.,1-p.z/.132)
        if f:
            a.v[j]=p+norm*((p-axle).dot(norm)*.116*f)
            a.v[j].z=max(-.0015,p.z)
    hub(a,axle,across,norm,i)
    a.finish()

def hub(a,axle,across,norm,i):
    m='spare' if i==2 else 'rim'
    a.turn(axle,norm,[(-.109,.181),(-.085,.185),(.091,.181),(.106,.192),(.122,.192),
                  (.127,.187),(.128,.179),(.122,.176),(.112,.172),(.098,.156),(.091,.142),
                  (.094,.115),(.108,.101),(.112,.089),(.112,.062)],m,48)
    if i==2:
        # The exposed lip of the replacement wheel catches a thin line of sky.
        for k in range(len(a.f)-1-9*48,len(a.f)-1-7*48):
            if (k%48) not in (13,17,21,22):
                a.mat[k]=a.slots.setdefault('zinc',len(a.slots))
    # The pressed wheel centre and its dark vents.
    for j in range(LUGS):
        t=tau*(j+.163*i)/LUGS
        q=across*cos(t)+Z*sin(t)
        p=axle+.101*norm+.088*q
        a.rod(p,p+norm*.016,.02,'iron',12)
        a.rod(p+.012*norm,p+.033*norm,.014,'zinc' if i!=2 or j in (1,4) else 'iron',6)
        t+=pi/LUGS
        p=axle+.094*norm+.132*(across*cos(t)+Z*sin(t))
        a.rod(p-.016*norm,p+.005*norm,.022,'charcoal',16,lip=.004)
        a.rod(p,p+.006*norm,.017,'recess',14)
    a.turn(axle,norm,[(.1,.062),(.133,.067),(.14,.058),(.151,.054),
                      (.157,.034),(.159,.022)],'spare' if i==2 else 'zinc',28)
    t=2.13+i*1.773
    p=axle+.091*norm+.137*(across*cos(t)+Z*sin(t))
    a.rod(p,p+.048*norm,.007,'rubber',8)

def cab(rig):
    """Low pressed-steel cab with a rounded bonnet jutting under the screens."""
    a=Parts(rig,'Cab_pressings')
    a.box((-1.116,0,.893),(1.12,1.473,.361),'ivory',.107,edge=.036,seg=6)
    # Back panel and folded apron behind the driver's seat.
    a.box((-.607,0,1.228),(.077,1.452,.35),'panel',.028,'x')
    for s in SIDES:
        a.box((-.607,s*.639,1.583),(.077,.18,.373),'panel',.017,'x')
        a.box((-1.132,s*.717,1.123),(.921,.05,.185),'ivory',.014)
        a.box((-1.132,s*.713,1.192),(.933,.061,.095),'panel',.011)
    a.box((-.607,0,1.737),(.077,1.341,.075),'panel',.017,'x')
    a.box((-.494,0,1.081),(.168,1.426,.523),'lath',.035)
    a.box((-1.581,0,1.107),(.19,1.473,.217),'ivory',.078,edge=.021,seg=5)
    a.box((-1.549,0,1.192),(.224,1.484,.095),'panel',.078,edge=.012)
    bonnet(a)
    a.box((-1.605,0,1.15),(.299,1.349,.068),'ivory',.083,edge=.013,seg=5)
    # Shallow die-pressed ridge at the leading edge of the cowl.
    a.box((-1.746,0,1.132),(.039,1.196,.035),'light',.014,'x',edge=.005)
    for s in SIDES:
        # Raked front pillars, slightly flared at the bottom.
        a.box((-1.574,.699*s,1.485),(.087,.094,.623),'light',.032,'z',(0,SCREEN_RAKE,0))
        profile=[(-.778,.783),(-.381,.783),(-.419,1.215),(-.564,1.761),(-.735,1.80)]
        a.panel(profile,-s*.684-.061,-s*.684+.061,'ivory')
        a.box((-.689,.706*s,1.496),(.087,.086,.614),'ivory',.019)
        a.box((-1.132,.714*s,1.767),(.887,.087,.072),'light',.012)
    a.box((-1.536,0,1.775),(.074,1.421,.073),'ivory',.027)
    a.finish()
    cab_roof(rig)
    glazing(rig)
    driver_details(rig)
    doors(rig)

def bonnet(a):
    # A shallow crowned steel lid. The folded lip above the radiator is
    # scuffed where the toggles swing up and the key has rubbed below it.
    a.box((-1.619,0,.97),(.165,1.34,.385),'ivory',.076,'x',edge=.029)
    a.box((-1.697,0,.97),(.047,1.307,.307),'charcoal',.064,'x',edge=.012)
    rows=[]
    for depth,w,h,rad in ((1.69,.658,.143,.064),(1.712,.661,.143,.065),
                          (1.73,.649,.137,.061),(1.741,.625,.126,.058),
                          (1.748,.581,.107,.055),(1.755,.512,.091,.051),
                          (1.759,.412,.064,.042),(1.761,.225,.032,.027)):
        rows.append([(-depth,-y,.967+z) for y,z in rounded(w,h,rad,7)])
    a.loft(rows,'light')
    a.box((-1.726,0,.828),(.045,1.231,.021),'lath',.008,'x')
    a.turn((-1.751,0,.994),-X,[(0,.054),(.012,.053),(.018,.047),
                                (.021,.034),(.015,.03)],'zinc',24)
    a.rod((-1.765,0,.994),(-1.782,0,.994),.027,'iron',16,lip=.004)
    a.box((-1.783,0,.994),(.005,.01,.034),'black',.003,'x',(.364,0,0))
    for s in SIDES:
        y=.365*s
        a.box((-1.755,y,.878),(.035,.055,.103),'iron',.01,'x')
        a.box((-1.761,y,.949),(.024,.065,.035),'lath',.009,'x')
        a.rod((-1.781,y-.041,.943),(-1.781,y+.041,.943),.012,'zinc',10)
        a.rod((-1.788,y,.868),(-1.782,y,.941),.015,'black',10)
        a.rod((-1.784,y-.038,.878),(-1.784,y+.038,.878),.016,'iron',12,lip=.004)
        a.box((-1.795,y,.896),(.035,.044,.063),'zinc',.01,'x',(0,.169*s,0))

def cab_roof(rig):
    a=Parts(rig,'Rain_gutter_and_crown')
    # The shell crowns upwards past the peripheral standing seam.
    p=V((-1.082,0,H))
    rows=[]
    for rise,w,d,rad in [(-.094,.538,.74,.078),(-.085,.58,.785,.085),
                        (-.062,.579,.779,.09),(-.046,.556,.752,.115),
                        (-.022,.479,.628,.18),(-.004,.34,.416,.21),(0.,.203,.251,.18)]:
        rows.append([p+V((x,y,rise)) for x,y in rounded(w,d,rad,7)])
    a.loft(rows,'light')
    a.box((p.x,0,H-.091),(1.174,1.599,.022),'zinc',.083,edge=.004,seg=6)
    a.box((p.x,0,H-.077),(1.179,1.604,.022),'panel',.083,edge=.005,seg=6)
    # Unlit rotating beacon with a seam and a steel plinth.
    b=V((-.883,.37,H-.027))
    a.turn(b,Z,[(0,.103),(.03,.105),(.038,.10),(.041,.089)],'rubber')
    a.turn(b,Z,[(.036,.094),(.042,.097),(.062,.094),(.067,.079)],'zinc')
    a.turn(b,Z,[(.059,.078),(.077,.079),(.087,.073),(.141,.071),
                  (.16,.067),(.177,.055),(.186,.035),(.189,.014)],'amber',32)
    a.turn(b,Z,[(.085,.076),(.093,.076)],'brass',28,cap=False)
    a.finish()

def glazing(rig):
    a=Parts(rig,'Flat_glass')
    # High rear light looking across the generator casing.
    back=[(-.556,1.397),(.556,1.397),(.556,1.71),(-.556,1.71)]
    def rear(y,z,d):
        return V((-.608+d,y,z))
    a.loft([[rear(y,z,d) for y,z in fillet(back,.032)] for d in (-.003,.003)],'glass',False)
    a.seal(back,.032,rear,.019,.043,'rubber')
    def screen(y,z,d):
        # Shallow V at the join. Both panes remain flat, but they pick up
        # slightly different parts of the predawn sky as the camera moves.
        lip=.058*max(0.,1.-abs(y)/.662)
        return V((-1.638+SCREEN_RAKE*(z-1.205)-d-lip,-y,z))
    for s in SIDES:
        # Narrow joining mullion. Broad corners only at the outer edges.
        left,right=sorted((.015*s,.662*s))
        points=[(left,1.226),(right,1.226),(right,1.745),(left,1.745)]
        rad=[.048,.011,.011,.054] if s<0 else [.011,.048,.054,.011]
        a.loft([[screen(u,z,d) for u,z in fillet(points,rad)] for d in (-.003,.003)],'glass',False)
        a.seal(points,rad,screen,.016,.017,'rubber')
        # Side panes with a fixed narrow front ventilator bar and a slide track.
        def side(x,z,d):
            return V((x,s*.734-d,z))
        sidepts=[(-1.571,1.222),(-.717,1.222),(-.717,1.742),(-1.496,1.742)]
        if s<0:
            # Driver left the slider open a hand's breadth. Both sheets
            # sit in the same channel with a felt brush on the leading edge.
            fixed=[sidepts[0],(-1.344,1.222),(-1.314,1.742),sidepts[3]]
            slide=[(-1.207,1.222),sidepts[1],sidepts[2],(-1.177,1.742)]
            for outline in (fixed,slide):
                a.loft([[side(x,z,d) for x,z in fillet(outline,.026)] for d in (-.003,.003)],'glass',False)
            a.box((-1.192,-.736,1.482),(.026,.022,.513),'lath',.006,'y',(0,.058,0))
            a.box((-1.188,-.749,1.479),(.011,.007,.504),'zinc',.003,'y',(0,.058,0))
            a.box((-1.151,-.746,1.273),(.062,.027,.073),'iron',.017,'y')
        else:
            a.loft([[side(x,z,d) for x,z in fillet(sidepts,.052)] for d in (-.003,.003)],'glass',False)
        a.seal(sidepts,.052,side,.021,.024,'rubber')
        a.box((-1.329 if s<0 else -1.369,s*.738,1.481),(.027,.039,.515),'zinc',.006,'y',(0,.06,0))
        a.box((-1.139,s*.754,1.21),(.889,.032,.031),'zinc',.012,'y')
        a.box((-.778,s*.749,1.294),(.082,.022,.023),'black',.007,'y')
    a.rod(screen(0,1.208,.013),screen(0,1.762,.013),.012,'zinc',10)
    # Twin vacuum wiper motors. Blades at different rest angles below the eye line.
    for j,s in enumerate(SIDES):
        y1,z1=.523*s,1.202
        y2,z2=.299*s,1.289+.021*j
        pt=screen(y1,z1,.039)
        a.rod(screen(y1,z1,0),pt,.024,'zinc',16)
        a.pipe([pt,screen(y1-.037*s,z1+.02,.054),screen(y2,z2,.028)],.009,'iron',8)
        blade=screen(y2-.208*s,z2+.061+.012*j,.011)
        heel=screen(y2+.199*s,z2-.041-.012*j,.011)
        a.rod(blade,heel,.009,'rubber')
        a.rod(blade.lerp(heel,.18)-.009*X,blade.lerp(heel,.86)-.009*X,.006,'lath')
    a.finish()

def driver_details(rig):
    a=Parts(rig,'Drivers_controls')
    a.box((-1.038,SEAT_Y,1.112),(.454,.475,.146),'vinyl',.062)
    # Taper and round the top corners of the seat. The welting picks up the
    # light through the far pane just behind the driver's shoulder.
    profile=[(-.235,1.133),(.235,1.133),(.219,1.493),(.166,1.538),
             (-.154,1.538),(-.209,1.493)]
    def seat(y,z,d):
        return V((-.795+.15*(z-1.32)+d,SEAT_Y+y,z))
    cushion=fillet(profile,.051)
    rows=[[seat(y*shrink,(z-1.334)*shrink+1.334,d) for y,z in cushion]
          for d,shrink in ((-.069,.855),(-.054,.954),(-.026,1.),(.038,1.),(.061,.925))]
    a.loft(rows,'sunburn')
    a.pipe(rows[2]+[rows[2][0]],.009,'welt',8)
    a.box((-1.50,0,1.183),(.206,1.369,.142),'charcoal',.024)
    # A blank departure chit caught under the spring clip by the screen.
    # The damp corner lifted, then set. Only its lower edge sees the sky.
    a.box((-1.539,.316,1.276),(.145,.275,.022),'vinyl',.011,'z',(.0,.216,.083))
    a.box((-1.545,.315,1.292),(.143,.253,.012),'card',.009,'z',(.019,.229,.061))
    a.box((-1.58,.343,1.313),(.098,.216,.006),'card',.006,'z',(.067,.367,-.067))
    a.box((-1.542,.351,1.304),(.061,.095,.02),'iron',.009,'z',(.068,.194,-.104))
    # One fibre sun visor, swung down from the header at the driver's
    # side. The forward fold has worn through to the tan backing.
    a.rod((-1.479,-.586,1.734),(-1.51,-.081,1.73),.01,'iron')
    a.rod((-1.481,-.529,1.731),(-1.493,-.53,1.784),.012,'zinc')
    a.box((-1.47,-.336,1.669),(.014,.484,.147),'vinyl',.023,'x',(.024,-.312,.066))
    a.rod((-1.435,-.553,1.597),(-1.461,-.12,1.606),.005,'welt',8)
    pivot=V((-1.391,SEAT_Y+.049,1.426))
    axis=V((.624,0,.781)).normalized()
    a.rod(pivot-axis*.346,pivot,.029,'black',12)
    a.turn(pivot,axis,[(-.144,.04),(-.11,.047),(-.086,.045),(-.076,.036)],'iron')
    pts=[pivot+.199*(axis.cross(Y)*cos(i*tau/36)+Y*sin(i*tau/36)) for i in range(37)]
    a.pipe(pts,.019,'bakelite',10)
    for j in (8,20,32):
        a.rod(pivot,pts[j],.009,'zinc',10)
    a.rod(pivot-axis*.022,pivot+axis*.031,.038,'black',12)
    a.finish()
    a=Parts(rig,'Mirror')
    a.box((-1.596,-.753,1.299),(.062,.041,.097),'zinc',.016,'y')
    a.pipe([(-1.596,-.753,1.303),(-1.613,-.951,1.323),(-1.627,-1.052,1.4),
            (-1.639,-1.061,1.599)],.011,'zinc')
    ang=(0,.034,.425)
    a.box((-1.644,-1.058,1.568),(.048,.137,.217),'charcoal',.035,'x',ang)
    a.box((-1.623,-1.048,1.568),(.015,.123,.2),'lens',.035,'x',ang)
    a.rod((-1.652,-1.079,1.563),(-1.677,-1.09,1.563),.022,'iron',10)
    a.finish()

def doors(rig):
    a=Parts(rig,'Cab_doors')
    for s in SIDES:
        # Lower door cut to clear the wheel arch.
        a.box((-1.135,s*.746,.986),(.938,.045,.457),'charcoal',.031,'y',edge=.008)
        if s<0:
            # Shallow swage in the door pressing. The skin bows in just
            # below the handle and picks up a broken reflection at the sill.
            press=[]
            for w,h,y,r in ((.452,.211,.737,.024),(.458,.219,.748,.028),
                            (.456,.218,.771,.027),(.451,.213,.779,.026),
                            (.409,.173,.779,.041),(.392,.153,.78,.047),
                            (.374,.135,.795,.059),(.361,.126,.8,.067),
                            (.291,.103,.801,.073),(.214,.073,.803,.061),
                            (.126,.042,.803,.031)):
                row=[]
                for dx,dz in rounded(w,h,r,9):
                    d=.016*exp(-((dx-.217)**2/.016+(dz+.083)**2/.0039))
                    row.append((-1.135+dx,-y+d,.989+dz))
                press.append(row)
            a.loft(press,'ivory')
        else:
            a.box((-1.135,s*.758,.989),(.916,.042,.438),'ivory',.028,'y',edge=.009)
        a.box((-1.135,s*.776,1.168),(.905,.028,.037),'light',.012,'y')
        a.box((-1.135,s*.781,.836),(.746,.016,.023),'ivory',.01,'y')
        a.box((-1.125,s*.748,.799),(.812,.079,.012),'lath',.005,'y')
        for x in (-1.456,-.769):
            a.rod((x,s*.774,.903),(x,s*.787,.903),.012,'rim',8)
        a.box((-.814,s*.789,1.084),(.161,.033,.066),'lath',.027,'y')
        a.rod((-.886,s*.775,1.092),(-.886,s*.838,1.092),.023,'zinc')
        a.box((-.814,s*.831,1.086),(.169,.031,.026),'zinc',.01,'y',(0,.058 if s<0 else 0,0))
        for z in (.836,1.116):
            a.box((-1.591,s*.775,z),(.088,.02,.056),'panel',.009,'y')
            a.rod((-1.591,s*.791,z-.039),(-1.591,s*.791,z+.039),.014,'zinc')
    a.finish()

def headlamp(a,s):
    # Unlit sealed beams. The lower half of the shallow silver bowl
    # returns a little sky through the vertical ribs on the inner face.
    p=V((-1.775,.557*s,.694))
    a.turn(p,-X,[(-.003,.112),(.008,.114),(.013,.109),(.015,.097),
                 (.004,.09)],'black',32,cap=False)
    a.turn(p,-X,[(.008,.099),(.035,.101),(.04,.097),(.042,.09),
                 (.041,.083),(.035,.081),(.012,.082)],'zinc',32,cap=False)
    a.turn(p,-X,[(.036,.085),(.029,.077),(.022,.068),(.016,.058),
                 (.011,.045),(.008,.034),(.006,.018),(.006,.008)],'reflector',32,cap=False)
    a.turn(p,-X,[(.003,.017),(.019,.012),(.024,.014),(.032,.009)],'iron',16)
    rows=[]
    for front in (False,True):
        for j in (range(1,9) if not front else range(8,0,-1)):
            circle=[]
            r=.0105*j
            for k in range(72):
                y,z=r*cos(tau*k/72),r*sin(tau*k/72)
                depth=.04+.015*(1-(j/8)**2)
                depth+=.003 if front else -.002-.0018*cos(pi*LENS_FLUTES*y/.084)
                circle.append(p+V((-depth,-y,z)))
            rows.append(circle)
    a.loft(rows,'headglass')

def radiator(rig):
    a=Parts(rig,'Radiator')
    a.box((-1.717,0,.687),(.048,1.487,.281),'charcoal',.043,'x')
    a.box((-1.743,0,.692),(.034,.791,.239),'recess',.018,'x')
    for i in range(GRILLE_BARS):
        y=.108*(i-GRILLE_BARS//2)
        a.box((-1.768,y,.69),(.072,.025,.229),'lath',.009,'x')
    for s in SIDES:
        a.box((-1.745,s*.566,.698),(.059,.331,.265),'lath',.043,'x')
        headlamp(a,s)
    # A folded channel around the grille keeps the lower face in shade.
    for z in (.577,.809):
        a.box((-1.778,0,z),(.058,.794,.027),'iron',.007,'x')
    for s in SIDES:
        for dz in (-.09,.09):
            for dy in (-.139,.139):
                p=V((-1.773,.566*s+dy,.699+dz))
                a.rod(p,p-X*.011,.011,'zinc',6)
        # Low unlit corner markers.
        a.rod((-1.68,.695*s,.981),(-1.707,.695*s,.981),.046,'zinc',18,lip=.004)
        a.rod((-1.702,.695*s,.981),(-1.724,.695*s,.981),.037,'amber',18,lip=.009)
    a.finish()

def rear_stops(rig):
    """A pair cut from the same strip of rubber, retrieved on a tarred line."""
    a=Parts(rig,'Rear_stops')
    loops=[]
    for i,sgn in enumerate(SIDES):
        y0=(-.768,-.739)[i]
        h=(.121,.132)[i]
        slope=(.905,.867)[i]
        theta=(-.063,.031)[i]
        bottom=.349*sqrt(1.+slope**2)-(.349-TIRE_SAG[2])*slope-.0022
        x0=bottom+slope*h+.115
        half=(.136,.144)[i]
        # Incline tangent to the loaded tyre. A turned nose, two moulded
        # grooves in the top and bruising where a foot drives it in.
        def at(x,y,z):
            return V((AXLES[1]+sgn*x+theta*y,y0+y,z))
        outline=[(bottom+.018,-.0013),(x0-.006,-.0013),(x0,.006),(x0-.018,h-.026),
                 (x0-.028,h-.009),(x0-.051,h-.005),(x0-.058,h-.014),
                 (x0-.063,h-.004),(x0-.088,h-.002),(x0-.095,h-.013),
                 (x0-.099,h),(bottom+slope*h,h-.001),(bottom+.005,.006)]
        rows=[]
        for j in range(27):
            yy=half*(j/13-1)
            row=[]
            for k,(x,z) in enumerate(outline):
                nick=.012*exp(-((yy+.067-.049*i)/.035)**2) if k in (3,4,5,6) else 0
                chip=.006 if j in (0,26) else 0
                row.append(at(x-nick*.78,yy,z-nick+chip*(1. if z<.015 else -1.)))
            rows.append(row)
        if sgn>0: rows.reverse()
        a.loft(rows,'shoe',False)
        # Pale rubber exposed at a kicked corner.
        for k in range(4,10):
            a.mat[len(a.f)-1-13*(k+i)-8]=a.slots.setdefault('scuff',len(a.slots))
        x=x0-.072
        end=at(x,-half,.06)
        a.rod(end+.018*Y,end-.028*Y,.028,'iron',16,lip=.003)
        a.rod(end-.026*Y,end-.036*Y,.022,'braid',16,lip=.003)
        loops.append(end-.035*Y)
    left,right=loops
    # Splice at the left sits high. The bight beside the tyre was kicked
    # back and carries the curve it took while stowed.
    pts=[left,left+V((-.001,-.034,-.002)),left+V((.007,-.057,-.013)),
         left+V((.027,-.101,-.039)),(.868,-1.078,.012),(.946,-1.108,.01),
         (1.036,-1.125,.01),(1.124,-1.119,.01),(1.215,-1.12,.01),
         (1.31,-1.139,.01),(1.393,-1.16,.01),(1.461,-1.151,.01),
         (1.514,-1.112,.01),(1.526,-1.055,.01),right+V((.027,-.087,-.044)),
         right+V((.012,-.062,-.018)),right+V((.003,-.039,-.004)),right]
    a.pipe(pts,.011,'cord',10)
    for k in (0,-2):a.rod(pts[k],pts[k+1],.017,'braid',12,lip=.002)
    a.finish()

def buffer(rig):
    a=Parts(rig,'Buffer')
    a.box((FRONT+.077,0,.422),(.154,W-.006,.278),'yellow',.028,'x',edge=.011)
    for s in SIDES:
        a.box((FRONT+.083,s*SIDE,.427),(.165,.052,.253),'black',.026,'y')
        a.rod((FRONT+.086,s*.831,.491),(FRONT+.086,s*.945,.491),.039,'iron',20,lip=.006)
        a.rod((FRONT+.086,s*.932,.491),(FRONT+.086,s*.946,.491),.048,'zinc',20,lip=.004)
        a.rod((FRONT+.086,s*.945,.491),(FRONT+.086,s*.962,.491),.022,'lath',6,lip=.002)
        for y in (.174,.728):
            for z in (.342,.505):
                a.rod((FRONT+.006,s*y,z),(FRONT-.014,s*y,z),.019,'iron',6)
        # Turned end of the support angle. The loose skirt touches it at
        # the knock, while the rivet through its upper portion stays fixed.
        px=FRONT+.134
        a.box((px,s*.847,.323),(.088,.061,.176),'charcoal',.01,'y')
        # The longer port rubber hits the outer shoulder of the stop.
        # On the short side the head of the rivet takes the knock.
        a.box((px,s*.88125,.245),(.079,.029,.051),'iron',.013,'y')
        a.rod((px,.891*s,.245),(px,s*(.897 if s<0 else .90315),.245),.017,'zinc',12)
        bumper_end(rig,s)
    # U clevis, pin and a short retaining lanyard.
    a.box((FRONT-.012,0,.425),(.043,.231,.162),'iron',.017,'x')
    for z in (.356,.479):
        a.box((FRONT-.075,0,z),(.142,.176,.027),'iron',.058,edge=.006)
    a.turn((FRONT-.094,.002,.319),Z,[(0,.019),(.006,.027),(.175,.027),
             (.181,.04),(.193,.041),(.199,.036)],'zinc',16)
    a.pipe([(FRONT-.091,0,.514),(FRONT-.089,.008,.551),(FRONT-.066,.059,.548),
            (FRONT-.09,.113,.413),(FRONT-.077,.135,.383),(FRONT-.014,.169,.505)],.006,'charcoal',8)
    a.finish()

def bumper_end(rig,s):
    """Loose canvas-reinforced rubber. Pinned top, heavier worn lower corner.
    At frame 43 the port flap hits the beam. The far one answers weakly."""
    b=Parts(rig,'Loose_end_'+('P' if s<0 else 'S'))
    height,bend=FLAP_DROP[s>0],FLAP_BEND[s>0]
    rows=[]
    for i in reversed(range(FLAP_ROWS+1)):
        t=i/FLAP_ROWS
        z=-height*t
        u=-z/bend
        row=[]
        for x,y in rounded(.077-.010*t**3,.021-.007*t**6,.009,3):
            # The free edge has taken a set. The outboard corner curls
            # away from the stop. Keep the contact section above it flat.
            curl=max(0.,(t-.77)/.23)**2
            crease=.031*curl
            split=.031*exp(-((x+.021)/.018)**2)*curl**3
            row.append(V((x+.05*u+.008*u*u-.020*curl,
                          y+s*(.018*u*u+.002*sin(u*11)+curl*(.026+.40*x))+.067*u*x,
                          z+.09*x*t+crease*max(0.,.39-x*7.)-.007*curl+split)))
        rows.append(row)
    b.loft(rows,'skirt')
    for j in (-1,1):
        b.pipe([(.05*t+.008*t*t+.015*j,s*(.019+.018*t*t+.002*sin(t*11)),-bend*t)
                for t in (i/13 for i in range(1,11))],.004,'tread',6)
    o=b.finish()
    # Wear travels with the canvas, even through the fast part of the slap.
    rest=o.data.attributes.new(REST_COORD,'FLOAT_VECTOR','POINT')
    rest.data.foreach_set('vector',[c for p in b.v for c in p])
    o.location=(FRONT+.086,s*(SIDE+.049),.491)
    o.shape_key_add(name='CART_Rest')
    keys=o.data.shape_keys
    keys.name=o.name+'_Flex'
    k=o.shape_key_add(name='CART_Flick')
    tail=o.shape_key_add(name='CART_Curl')
    tail.slider_min=-1
    for i,p in enumerate(b.v):
        t=min(1.,max(0.,-p.z/height))
        # Lift the toe as the strip bends. Twist the bottom independently
        # below the stop so it can keep travelling after the impact.
        x=p.x-.055*t
        k.data[i].co=p+(height/FLAP_DROP[0])*V(
            (.086*t*t,s*.126*t**1.67,.063*t**2.39+.241*x*t*t))
        curl=max(0.,(t-.69)/.31)**2
        tail.data[i].co=p+curl*V((.019,s*(.014+.418*x),.008-.173*x))
    for f in range(-1,219):
        t=f-KNOCK-(.84 if s>0 else 0)
        amp=.079+.052*sin(.31*f+s)*cos(f*.10)
        idle=.138+amp*sin(1.126*f+s+.19*sin(.53*f))+.052*sin(.766*f+2*s)
        snap=.822*exp(-((t+2.77)/1.96)**2)+.363*exp(-((t-2.52)/1.66)**2)
        # A shallower second pull after the long steady note. Leave the
        # early and late handles under the ordinary motor vibration.
        snap+=.295*exp(-((t-51.07)/1.92)**2)
        strength=1 if s<0 else .497
        k.value=min(.995,max(0.,(idle+strength*snap)*(1-exp(-(t/1.14)**2))))
        k.keyframe_insert(data_path='value',frame=f)
        tail.value=.124*sin(1.126*f+s-.8)+strength*(
            .424*exp(-((t+2.02)/1.31)**2)-.838*exp(-((t-.29)/.932)**2)
            +.519*exp(-((t-1.97)/1.056)**2)-.304*exp(-((t-4.)/1.24)**2))
        tail.keyframe_insert(data_path='value',frame=f)
    keys.animation_data.action.name=o.name+'_Knock'

def powerplant(rig):
    """Engine trunk, pressed lid, end returns and four over-centre catches."""
    a=Parts(rig,'Generator')
    a.box((.672,0,1.166),(2.175,1.465,.776),'lath',.032)
    a.box((.665,0,.81),(2.204,1.629,.109),'panel',.024)
    a.box((.661,0,.857),(2.21,1.673,.034),'genny',.015)
    a.box((.678,0,1.507),(2.153,1.579,.071),'charcoal',.018)
    # The cowling turns down over the vented lids with a dark return below.
    a.box((.667,0,1.536),(2.233,1.634,.091),'genny',.044,edge=.023)
    a.box((.661,0,1.497),(2.236,1.673,.037),'genny',.037,edge=.009)
    a.box((.663,-.746,1.169),(2.161,.046,.613),'charcoal',.024,'y')
    a.box((.663,.754,1.169),(2.093,.059,.616),'panel',.018,'y')
    for x in (-.406,.714,1.728):
        a.box((x,-.742,1.162),(.036,.112,.647),'lath',.008)
    # A shallow inspection cover and a tight filler on top break the straight edge.
    a.box((.333,.048,1.585),(.93,1.191,.023),'panel',.069,edge=.007)
    a.box((.333,.048,1.596),(.886,1.138,.011),'genny',.059,edge=.004)
    a.turn((1.43,-.448,1.578),Z,[(0,.081),(.018,.083),(.02,.068),(.039,.068)],'iron',24)
    a.rod((1.43,-.448,1.609),(1.43,-.448,1.641),.081,'panel',24,lip=.006)
    a.box((1.43,-.448,1.644),(.134,.028,.018),'iron',.008,'z',(0,0,.512))
    for x in (-.216,1.079):
        # Folding lifting eyes with one standing just proud.
        y=.391 if x>0 else -.37
        a.box((x,y,1.581),(.213,.137,.032),'iron',.022)
        a.rod((x-.094,y,1.608),(x+.094,y,1.608),.022,'zinc')
        tilt=1.25 if x>0 else .487
        a.pipe([(x+.07*cos(t*pi/12),y+.099*sin(t*pi/12)*sin(tilt),
                 1.611+.099*sin(t*pi/12)*cos(tilt)) for t in range(13)],.011,'iron')
    a.finish()
    for j,(x,w) in enumerate(ACCESS):
        cooler_door(rig,j,x,w)
    switchgear(rig)

def cooler_door(rig,j,x,w):
    a=Parts(rig,'Cooler_door_'+str(j+1))
    # Slight oil-canning of the pressed sheet. The second door is buckled up
    # just above the rail, with a crossed crease through the depression.
    rows=[]
    h=.608
    for ix in range(53):
        u=ix/52
        xx=x+w*(u-.5)
        row=[]
        for iz in range(29):
            v=iz/28
            z=.875+v*h
            y=-.801-.0063*sin(pi*u)*sin(tau*v*.92)
            dx=xx-1.129
            dz=z-.94-.094*dx
            if j:
                y+=.034*exp(-((dx/.217)**2+(dz/.061)**2))
                y-=.012*exp(-((dx/.212)**2+((dz+.047)/.024)**2))
            inset=min(u*w,(1-u)*w,v*h,(1-v)*h)
            y+=.013*exp(-inset/.009)
            row.append(V((xx,y,z)))
        rows.append(row)
    strips=list(zip(*rows))
    a.loft(strips,'genny',cap=False,wrap=False)
    for rim in (rows[0],rows[-1],strips[0],strips[-1]):
        a.loft([rim,[p+V((0,.031,0)) for p in rim]],'lath',False,False,False)
    # Short hinge barrels and dog catches. One handle has been replaced.
    for side in SIDES:
        px=x+.355*w*side
        py=-.806
        a.box((px,py,1.446),(.146,.025,.065),'panel',.011,'y')
        a.rod((px-.082,py,1.473),(px+.082,py,1.473),.017,'iron',12)
        for s in SIDES:
            a.rod((px+.043*s,py,1.473),(px+.079*s,py,1.473),.021,'zinc')
            a.rod((px+.041*s,py,1.431),(px+.041*s,-.829,1.431),.01,'iron',6)
        latch(a,px,.944 if j else .932,j==1 and side<0)
    pos,width=CUTOUT[j]
    for k in range(LOUVRES[j]):
        z=1.3625-.044*k if j else 1.374-.047*k
        hood(a,pos,width,z,j,k)
    a.finish()

def latch(a,x,z,new):
    m='zinc' if new else 'iron'
    a.box((x,-.805,z),(.087,.022,.139),'lath',.012,'y')
    a.box((x,-.821,z+.039),(.082,.036,.047),'iron',.008,'y')
    a.rod((x-.043,-.839,z+.027),(x+.043,-.839,z+.027),.013,'zinc')
    a.pipe([(x-.029,-.83,z+.026),(x-.027,-.856,z+.007),
            (x-.027,-.861,z-.057),(x-.019,-.862,z-.063),
            (x+.024,-.863,z-.063),(x+.028,-.854,z+.001),(x+.028,-.831,z+.026)],.008,m,8)
    a.box((x,-.845,z+.004),(.036,.017,.054),m,.009,'y',(-.25,0,0))

def hood(a,x,w,z,bank,index):
    # Stamped louvres have a rolled lip, curved cheeks and a shadow slot.
    a.box((x,-.805,z-.018),(w-.061,.006,.019),'recess',.009,'y',edge=.002,seg=2)
    depth=(.038 if bank else .045)+a.rig.rng.uniform(-.0018,.0018)
    twist=a.rig.rng.uniform(-.004,.004)
    rows=[]
    for i in range(49):
        dx=(i/48-.5)*w
        q=sin(min(1.,(.5*w-abs(dx))/.052)*pi/2)
        # Two adjacent fins above the dent have been pushed up. The lip of
        # the lowest has been pulled out again with a pair of pliers.
        bow=dx*twist+.0014*sin(10*dx+index*.728)
        if bank and index>=5:
            bow+=(.007,.023,-.008)[index-5]*exp(-((dx+.173)/.131)**2)
        elif not bank and index==3:
            bow-=.014*exp(-((dx-.079)/.083)**2)
        rows.append([(x+dx,-.794-(depth-bow*.68)*q*u,z+v+bow*u) for u,v in
                     ((.0,.021),(.38,.017),(.77,.007),(.956,-.002),
                      (1.,-.008),(.977,-.012),(.896,-.012),(.846,-.009),
                      (.76,-.001),(.35,.012),(.0,.016))])
    a.loft(rows,'genny')

def switchgear(rig):
    a=Parts(rig,'Switchboard')
    # Folded rain hood. Recess in black fibre with a dirty pair of meters.
    a.box((.522,-.805,1.235),(.335,.058,.397),'lath',.028,'y',edge=.007)
    a.box((.522,-.833,1.235),(.311,.029,.372),'charcoal',.026,'y',edge=.006)
    a.box((.522,-.852,1.231),(.287,.009,.343),'recess',.016,'y')
    a.box((.522,-.866,1.439),(.379,.161,.026),'panel',.01,'y',(.091,0,0))
    for s in SIDES:
        a.box((.522+.159*s,-.855,1.238),(.016,.106,.382),'genny',.007,'y')
    for i,(x,z,r) in enumerate(DIALS):
        a.rod((x,-.853,z),(x,-.88,z),r+.006,'iron',22,lip=.003)
        a.rod((x,-.875,z),(x,-.882,z),r-.005,'panel',22)
        dx=-.42 if i else .61
        a.rod((x,-.884,z-r*.4),(x+r*dx,-.884,z+r*.54),.0038,'recess',8)
        a.rod((x,-.88,z),(x,-.889,z),r-.003,'glass',22)
    # 25 mm amber pilot, shielded by a projecting collar. No light object.
    a.rod((.611,-.856,1.221),(.611,-.879,1.221),.023,'brass',16,lip=.002)
    a.rod((.611,-.878,1.221),(.611,-.883,1.221),.018,'rubber',16)
    a.rod((.611,-.882,1.221),(.611,-.891,1.221),.0125,'pilot',18,lip=.002)
    for j,x in enumerate((.424,.498,.567,.622)):
        a.rod((x,-.854,1.132),(x,-.871,1.132),.019,'iron',6)
        a.rod((x,-.87,1.132),(x,-.899,1.132+(.018 if j!=2 else -.018)),.007,'zinc',8)
    for x in (.456,.527):
        a.rod((x,-.852,1.217),(x,-.891,1.217),.024,'vinyl',16,lip=.004)
        a.box((x,-.892,1.217),(.012,.008,.039),'charcoal',.003,'y',(0,.9 if x>.46 else -.51,0))
    a.finish()

def extinguisher(rig):
    a=Parts(rig,'Extinguisher')
    x,y=BOTTLE_X,BOTTLE_Y
    a.box((x,-.809,1.157),(.181,.149,.538),'iron',.017)
    a.box((x,-.905,.899),(.195,.257,.032),'iron',.051)
    a.turn((x,y,.902),Z,[(0,.081),(.006,.089),(.012,.093),(.021,.092),(.027,.095),
                          (.044,.099),(.375,.099),(.41,.096),(.443,.085),(.47,.062),
                          (.483,.037),(.489,.031)],'red',36)
    a.turn((x,y,.907),Z,[(0,.093),(.004,.096),(.01,.096),(.012,.093)],'primer',32,cap=False)
    for j,z in enumerate(BOTTLE_CLIPS):
        wid=.016 if j else .013
        a.turn((x,y,z),Z,[(-wid-.002,.101),(-wid,.104),(wid,.104),(wid+.002,.101)],
               'zinc' if j else 'iron',36,cap=False)
        a.box((x-.022,y-.102,z),(.045,.014,.041),'zinc',.009,'y')
        a.rod((x-.026,y-.114,z-.018),(x-.026,y-.114,z+.019),.009,'brass',8)
        a.box((x+.006,y-.115,z),(.046,.016,.02),'iron',.006,'y',(0,.01,.154))
    a.turn((x,y,1.381),Z,[(0,.041),(.016,.045),(.023,.036),(.067,.031)],'brass',16)
    a.rod((x,y,1.433),(x,y,1.472),.035,'iron',8)
    # Release trigger, steel pin, gauge and the little folded carrying handle.
    a.box((x+.068,y,1.467),(.178,.045,.022),'red',.009,'z',(0,-.112,0))
    a.box((x+.097,y,1.432),(.124,.034,.013),'iron',.005,'z',(0,.113,0))
    a.rod((x+.023,y,1.455),(x+.054,y,1.403),.009,'brass',10)
    a.rod((x,y-.023,1.416),(x,y-.057,1.416),.027,'brass',14,lip=.004)
    a.rod((x,y-.056,1.416),(x,y-.062,1.416),.022,'rim',16)
    a.rod((x,y-.063,1.407),(x-.009,y-.063,1.428),.003,'black',8)
    a.rod((x-.003,y-.033,1.456),(x-.003,y-.054,1.456),.006,'zinc',8)
    a.pipe([(x-.020+.016*cos(t*pi/8),y-.046,1.458+.016*sin(t*pi/8)) for t in range(17)],.003,'zinc',6)
    # Short black hose hangs back against the cab and carries the flared nozzle.
    pts=[(x-.021,y,1.423),(x-.065,y,1.442),(x-.083,y,1.469),
         (x-.107,y-.004,1.487),(x-.132,y-.007,1.491),(x-.156,y-.013,1.484),
         (x-.178,y-.018,1.46),(x-.188,y-.029,1.422),(x-.187,y-.04,1.354),
         (x-.176,y-.058,1.251),(x-.173,y-.059,1.211)]
    a.pipe(pts,.014,'rubber',12)
    a.rod(pts[0],pts[1],.019,'brass',14,lip=.003)
    a.turn(pts[-1],(.1,-.067,-1),[(-.009,.019),(.018,.021),(.099,.036),
                 (.149,.047),(.152,.048),(.157,.047),(.156,.039),(.048,.019)],'black',22)
    a.rod((x-.172,y-.058,1.218),(x-.169,y-.06,1.189),.021,'zinc',14,lip=.004)
    a.pipe([(x-.057,y-.049,1.175),(x-.179,y-.041,1.175),(x-.192,y-.063,1.175)],.008,'iron',8)
    a.finish()

def receiver(rig):
    """Two split bands on the existing leg, no new strut."""
    a=Parts(rig,'Nose_socket',apron=True)
    x,y,h=base.PLUG
    for z in (h-.081,h+.085):
        a.turn((x,0,z),Z,[(-.018,.11),(-.015,.123),(.016,.123),(.019,.11)],'iron',32)
        a.box((x-.113,-.039,z),(.081,.088,.033),'zinc',.006)
        a.rod((x-.138,-.091,z),(x-.138,.019,z),.015,'brass',8)
    a.box((x,-.107,h),(.211,.092,.217),'zinc',.028,'y')
    a.box((x,-.154,h),(.198,.033,.204),'charcoal',.018,'y')
    for dx in (-.08,.08):
        for dz in (-.08,.08):
            a.rod((x+dx,-.165,h+dz),(x+dx,-.18,h+dz),.012,'zinc',6)
    a.turn(base.PLUG,-Y,[(-.01,.088),(.029,.095),(.038,.086),(.074,.086),
                         (.08,.08),(.12,.08),(.138,.075)],'rubber')
    a.rod((x,y-.02,h),(x,y-.052,h),.096,'brass',32,lip=.004)
    a.rod((x,y-.094,h),(x,y-.11,h),.089,'zinc',32,lip=.004)
    # Finger grip on the cable plug.
    a.pipe([(x-.061,y-.045,h+.006),(x-.118,y-.045,h+.006),
            (x-.124,y-.128,h+.007),(x-.05,y-.134,h+.007)],.011,'black')
    a.finish()

def gland(rig):
    a=Parts(rig,'Cable_gland')
    sock=V(base.HOSE_SOCKET)
    a.box(sock-X*.025,(.085,.297,.308),'iron',.025,'x')
    a.rod(sock,sock+.043*X,.125,'zinc',24,lip=.01)
    a.turn(sock,X,[(.041,.101),(.051,.103),(.073,.095),(.094,.094),
                   (.109,.087),(.129,.075),(.132,.072)],'rubber',32)
    for d,r in ((.062,.102),(.089,.099)):
        a.rod(sock+d*X,sock+(d+.009)*X,r,'tape',32,lip=.002)
    for dy in (-.12,.12):
        for dz in (-.118,.118):
            a.rod(sock+V((0,dy,dz)),sock+V((.028,dy,dz)),.014,'zinc',6)
    for angle in (2.1,2.26,3.38):
        # Jagged fissures on the heavily flexed port side of the rubber.
        pts=[sock+V((d,r*cos(angle+tw),r*sin(angle+tw))) for d,r,tw in
             ((.070,.097,-.028),(.076,.095,.044),(.087,.095,0),
              (.095,.094,.058),(.109,.087,.01),(.113,.085,.07))]
        a.pipe(pts,.0022,'recess',6)
    a.finish()

def centreline():
    """Clamped cable with one slack loop on the slab.
    Use a cubic per pair of knots. A knot is (p, tangent, handle in, out).
    """
    rot=Matrix.Rotation(base.CART_YAW,3,'Z')
    cart=V(base.CART)+rot@V(base.HOSE_SOCKET)
    post=V(base.PLUG)
    way=base.HOSE_WAY
    def mark(i,dx,dy,z):
        s,t,_=way[i]
        return V((s+dx,t+dy,z))
    # Keep the return far enough forward that it doesn't vanish in the
    # silhouette of the leg. Control the curvature in projection too.
    knots=[
        (cart,rot@X,0,.067),
        (cart+rot@X*.151,rot@X,.048,.209),
        (mark(1,.066,-.064,.814),V((-.265,-.216,-1)),.248,.172),
        (V((14.755,-3.522,.464)),V((-.471,-.737,-1.071)),.173,.178),
        # The hanging part rides over the return. The reinforcing helix
        # holds a little twist as it runs out beyond the cross, before the
        # weight of the slack takes over on the concrete.
        (V((14.683,-3.927,.192)),V((.29,-1.,-.08)),.204,.199),
        (V((14.632,-4.769,.101)),V((.074,-1.,-.201)),.233,.146),
        (V((14.60,-5.52,HOSE_R)),V((-.731,-.841,0)),.326,.365),
        (V((13.828,-6.284,HOSE_R)),V((-.945,-.108,0)),.531,.36),
        (V((13.414,-5.836,HOSE_R)),V((.02,.978,0)),.273,.438),
        (V((14.683,-3.927,HOSE_R)),V((.701,.827,0)),.883,.38),
        (mark(4,.172,-.175,HOSE_R),V((.318,.938,0)),.418,.33),
        (mark(5,-.312,.126,HOSE_R),V((.648,.805,0)),.249,.231),
        (mark(6,-.678,.125,HOSE_R),V((.712,.686,0)),.233,.199),
        (mark(7,-.57,.117,.21),V((.593,.467,.74)),.246,.28),
        # Leave the whole outside of each rib at t < -.60 through the
        # rise, then turn in above the steering gear.
        (mark(9,-.609,-.076,.86),V((.302,.154,.905)),.261,.302),
        (mark(10,-.421,-.202,1.593),V((.61,.112,.76)),.28,.379),
        (post-Y*.134,Y,.324,.061),
        (post,Y,.043,0)]
    line=[cart]
    dist=[0.]
    for (p,u,_,b),(q,v,c,_) in zip(knots,knots[1:]):
        m=u.normalized()*3*b
        n=v.normalized()*3*c
        for j in range(1,91):
            t=j/90
            point=p.lerp(q,t*t*(3-2*t))+t*(1-t)*((1-t)*m-t*n)
            point.z=max(HOSE_R,point.z)
            dist.append(dist[-1]+(point-line[-1]).length)
            line.append(point)
    return line,dist

def flex_wave(d,mode):
    # A short pulse on the free drop with a smaller lagging return.
    if d<=.214 or d>=1.527: return V()
    t=(d-.214)/1.313
    w=sin(pi*t)**2
    if mode==0: return V((.055*w,-.028*w,.003*w))
    return V((.021*w*cos(pi*t),.009*w,.006*w*sin(2*pi*t)))

def hose(rig):
    a=Parts(rig,'Umbilical',apron=True)
    line,dist=centreline()
    n=round(dist[-1]/RIB_STEP)*STEPS_PER_RIB
    px=HOSE_SIDES
    step=dist[-1]/n
    k=0
    centres=[]
    ties=[v if v>0 else dist[-1]+v for v in TIE_POS]
    for i in range(n+1):
        d=i*step
        while k+2<len(dist) and dist[k+1]<d: k+=1
        p=line[k].lerp(line[k+1],(d-dist[k])/(dist[k+1]-dist[k]))
        # Lift through the reinforcing sleeve, with both lips loaded.
        p.z+=.0095*exp(-(max(0.,abs(d-FLOOR_CRIMP)-.087)/.097)**2)
        centres.append(p)

    def frames(points):
        u=Z
        for i,p in enumerate(points):
            normal=(points[min(n,i+1)]-points[max(0,i-1)]).normalized()
            u=(u-u.dot(normal)*normal).normalized()
            yield p,u,normal.cross(u)

    # Each rib is geometry. Powder caught only on the ridges and along
    # rubbed patches. A taped-up strain relief overlaps the last few ribs.
    rays=[(cos(tau*j/px),sin(tau*j/px)) for j in range(px)]
    radii=[]
    basis=list(frames(centres))
    for i,(p,u,v) in enumerate(basis):
        d=i*step
        delta=dist[-1]-d
        phase=i%STEPS_PER_RIB
        rib=(0.,-.0007,-.0059,-.0103,-.0101,-.0027)[phase]
        wear=any(low<(d if low>0 else -delta)<high for low,high in CHAFED)
        for j,(ca,sa) in enumerate(rays):
            r=HOSE_R+rib
            m='rubber'
            # A cloth repair winds slightly off-square. The other tie is
            # rolled steel. Retain a short section of crimp at the plug.
            band=abs(d-ties[0]+.018*ca-.004*sa)
            sleeve=abs(d-ties[1])
            crimp=abs(d-FLOOR_CRIMP)
            if band<.058:
                r=HOSE_R+.007+.003*(.029<band<.039)
                m='canvas' if band<.029 else ('iron' if band<.041 else 'braid')
            elif crimp<.102:
                r=HOSE_R+.005+.0045*(.046<crimp<.092)
                m='zinc' if .046<crimp<.092 else ('iron' if crimp<.032 else 'tape')
            elif sleeve<.104:
                # Reinforced joint. Rolled lips sit just proud of the
                # steel straps at both ends of the dark connector.
                r=HOSE_R+.008+.009*(.039<sleeve<.086)+.003*(sleeve<.016)
                m='ferrule' if .039<sleeve<.086 else ('tape' if sleeve<.04 else 'iron')
            elif .318<delta<.389:
                r=HOSE_R+.013+.006*(.012<abs(delta-.354)<.03)
                m='zinc' if .328<delta<.378 else 'iron'
            elif delta<.534+.017*ca:
                edge=(delta/.049+j/px)%1.
                r=HOSE_R+.005+rib*.224+.003*edge
                m='tape' if edge>.31 else 'black'
            elif wear and phase in (0,1,2,5) and sin(66*d+sa*4+ca*1.7)+cos(d*18+ca)>-.29:
                m='dusty'
                r-=.00085
            elif p.z<.132 and phase in (5,0,1):
                m='braid' if ca*u.z+sa*v.z<.31 else 'rubbed'
            elif phase in (0,1):
                m='rubbed'
            radii.append(r)
            vtx=p+r*(u*ca+v*sa)
            # Flatten the underside of the corrugations at ground contact.
            if p.z<.089 and vtx.z<.012:
                vtx.z=max(-.0012,vtx.z-.0026)
            a.v.append(vtx)
            if i:
                b=(i-1)*px
                c=b+(j+1)%px
                a.face((b+j,c,c+px,b+j+px),m,True)
    o=a.finish()
    o.shape_key_add(name='CART_Rest')
    keys=o.data.shape_keys
    keys.name='CART_Hose_flex'
    for mode,name in enumerate(('Bow','Return')):
        flex=o.shape_key_add(name='CART_'+name)
        flex.slider_min=-1
        waved=[p+flex_wave(i*step,mode) for i,p in enumerate(centres)]
        # Use the resting frame at each ring to stop torsion propagating
        # into the resting portion of the hose.
        for i,p in enumerate(waved):
            if i*step<.18 or i*step>1.548: continue
            normal=(waved[i+1]-waved[i-1]).normalized()
            u=basis[i][1]
            u=(u-u.dot(normal)*normal).normalized()
            v=normal.cross(u)
            for j,(ca,sa) in enumerate(rays):
                index=px*i+j
                flex.data[index].co=p+radii[index]*(u*ca+v*sa)
        for frame in range(-2,219):
            t=frame-KNOCK-1.42*mode
            pulse=.78*exp(-((t+2.25)/1.91)**2)-.96*exp(-(t/1.31)**2)+.336*exp(-((t-2.45)/1.64)**2)
            pulse+=.307*exp(-((t-51.83)/1.86)**2)-.273*exp(-((t-54.57)/1.49)**2)
            amp=.104+.04*cos(t*.29)+.023*sin(t*.18)
            flex.value=pulse+amp*sin(1.29*t+.47*sin(.43*t))+.059*sin(.734*t+mode)
            flex.keyframe_insert(data_path='value',frame=frame)
    keys.animation_data.action.name='CART_Hose_resonance'

def build():
    rig=Rig()
    chassis(rig)
    for j,x in enumerate(AXLES):
        for k,side in enumerate(SIDES):
            wheel(rig,x,side,2*j+k)
    cab(rig)
    radiator(rig)
    rear_stops(rig)
    buffer(rig)
    powerplant(rig)
    edge_chips(rig)
    extinguisher(rig)
    receiver(rig)
    gland(rig)
    hose(rig)
