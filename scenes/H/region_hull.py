"""001 · light returning on the lacquer and alloy, aft of the flight deck.

All distances in the translating airframe. No scene, light or camera changes.
The two glints on the keel are evaluated *on* Monocoque by the shader, using
the actual local normal. No sliding geometry. The settings below are in scene
H time, before base.setup_shot moves the actions into the cut.
"""
import math
from math import sin, cos, pi, tau
import random
import bpy
import base
import shared

SEED = 37673
PORT, STARBOARD = -1, 1
SIDES = ((PORT, 'Port'), (STARBOARD, 'Starboard'))
DOOR_X, DOOR_Z = 11.5, .234
DOOR_W, DOOR_H = .95, 1.80
FRONT = base.GLASS_X[1]
PANE_N = len(base.WINDOW_X)
PANE_RIMS = 16
# H time, position of the returning broad wash on the red lacquer.
RED_X = ((510,base.BAND_X[0]),(542,12.8),(571,14.22),(616,19.35),(647,22.))
# Flush belly covers and the four ducts in shared._belly / _wing_pod.
ACCESS = ((12.04,.27,1.29,1.34,.102),(26.56,.16,1.12,1.39,.091),
          (46.33,.0,1.03,.92,.053))
ACCESS_R = .193
LOWER_POD = ((39.452,-2.307),(39.655,-2.305),(40.310,-2.288),(40.343,-2.287),
             (41.926,-2.274),(41.960,-2.273),(43.958,-2.256),(43.985,-2.255),(44.636,-2.24))
COWL_WALL = 7.0  # outer face of shared._wing_pod's outboard fence
VENT_X,VENT_Z = 39.074,-1.649
WALL_SEAMS = ((36.942,-2.202),(38.246,-2.231),(39.372,-2.213))
TITANIUM_RUNS = ((40.343,41.926),(41.96,43.958),(43.985,44.620))
DUCT_POWER = ((1,.004),(403,.010),(434,.018),(451,.075),(469,.045),(491,.027),
              (532,.041),(610,.052))
DUCT_SWEEP = ((403,0.),(423,.009),(440,.068),(451,.097),(465,.063),
              (483,.019),(504,.0))
INLET_LEVEL = ((1,.005),(134,.017),(372,.009),(426,.015),(454,.031),
               (467,.051),(498,.025),(549,.034))
RED_REPAIRS = ((13.86,.121,.45,.154),(15.53,.53,.316,.159))
DARK_CATCHES = ((11.025,.114),(11.975,.694),(11.975,-.315))
POLISH = ((12.36,.69),(26.43,.71),(46.54,.76))
TRAILS = ((21.85,-.332,1.8,.054),(29.45,.707,2.6,.041),(38.52,-.706,3.4,.092))
FIRST = base.FIRST_METAL
KEEL_X = ((1,56.),(409,56.),) + tuple((h,x) for x,h in base.KEEL_PASS) + ((536,5.),)
# Broad return of sky, distinct from the six-frame contact. Fine edges are
# graded separately within this envelope. H421, 449, 477 and 505 are beats.
KEEL_ENERGY = ((401,0.),(421,.083),(433,.381),(449,.317),(465,.381),
               (481,.311),(496,.319),(508,.353),(520,.163),(533,0.))
PATROL_X = ((75,5.),(98,11.1),(125,16.6),(157,25.9),(184,33.3),(230,40.7))
PATROL_POWER = ((83,0.),(99,.132),(117,.221),(147,.295),(181,.237),(220,.113),(250,0.))
GLAZE = ((505,0.),(533,.038),(557,.048),(583,.078),(615,.097),(644,.11))
# The blue light above the rim, reflected by both the ink and the enamel.
HIGH_AIR = ((503,0.),(531,.017),(554,.020),(586,.034),(623,.046))
DIP = math.sqrt(1.-(base.EARTH_R/(base.EARTH_R+base.ALTITUDE))**2)
TRAIL_STEPS,TRAIL_WIDTH = 38,9
BAND_LIGHT = ((1,0.),(281,0.),(421,.006),(505,.018),(533,.037),(558,.067),
              (588,.158),(615,.236),(651,.282))
TIP_PULSES = ((408,0.),(432,.028),(443,.185),(449,.521),(454,.298),
              (466,.139),(478,.057),(495,.015),(531,.006))
LE_SAMPLES = 340
LE_CROSS = 17
ROOT_SAMPLES = 212
ROOT_STEPS = 16
ROOT_BREAKS = (18.96,21.99,25.19,27.5,31.73,35.90,40.05,43.28,base.WING_HINGE-.04)
LIP_BREAKS = (1.75,2.065,2.38,2.69,3.,3.32,3.64,3.98,4.35,4.77,5.23,5.71,6.21,
              6.74,7.30,7.88,8.49,9.08,9.68,10.28,10.88,11.41,11.87,12.27,12.60)
BANK_CROSS,BANK_STEPS = 30,213
BANK_LEVEL = ((370,0.),(421,.014),(449,.021),(481,.026),(516,.034),
              (532,.037),(590,.044),(645,.05))
BANK_GLANCING = ((408,0.),(423,.014),(446,.065),(458,.057),
                 (474,.043),(495,.009),(526,0.))
BANK_TRACK = ((411,13.6),(441,11.3),(450,9.51),(462,7.1),
              (479,4.43),(498,2.06),(533,1.16))
HEADS_PER_RUN = 13
HEAD_STEPS = 14
LOWER_LATCHES = ((9.57,-.94),(10.70,-.863),(11.47,-.972))
FRAME_RUNS = ((FRONT+.039,-.285,10,.058),(FRONT+.042,.405,7,.052),
              (10.915,-.497,9,.061),(12.053,-.374,8,.057))
DOOR_CORNERS = 10
RECESS_CORNERS = 9
DOOR_R = .152
BOSS_X, BOSS_Z = DOOR_X-.05, DOOR_Z
TAB_X = (DOOR_X-.21,DOOR_X+.21)
FRAME_PITCH = base.WINDOW_X[2]-base.WINDOW_X[1]
SLEEVE_END = 10.97
LAP_X,LAP_HI,LAP_LO = 9.032,.624,.374
LAP_TURN = .029
LAP_FASTENERS = ((LAP_X+.084,LAP_LO+.029,14,.051),
                 (10.516,LAP_LO+.029,8,.052))
LAP_HEAD_R = .00415
# Peripheral distortion on the most exposed panes (metres of bow).
PANE_BOW = {1:.00038,2:.00123,3:.00051,4:.00083,5:.00105,6:.00073,8:.00026}
# Polish on the first bank, with a dull patch of crazing on the third
# clear window and a recently changed light two frames behind it.
PANE_FINISH = {1:.81,2:.54,3:.307,4:.59,5:.87,6:.63,8:.39,9:.48,10:.66,
               11:.715,12:.53,13:.38,14:.71}
# Only the near face of the existing hand-drawn lettering is dressed.
TITLE_PLANE = .00078


def air(part):
    return bpy.data.objects[base.JET+'.'+part]


def material(name, src, tint=None, rough=None, metal=None):
    """A private finish. Never change H01.white or the shared metal slots."""
    m = bpy.data.materials[base.JET+'.'+src].copy()
    m.name = 'HULL_'+name
    p = next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    for label,value in [('Base Color',shared._linear(tint) if tint else None),
                        ('Roughness',rough),('Metallic',metal)]:
        if value is not None:
            sock = p.inputs[label]
            if sock.is_linked: m.node_tree.links.remove(sock.links[0])
            sock.default_value = value
    if tint: m.diffuse_color=shared._linear(tint)
    return m


class Paint:
    """Small helpers for readable material graphs. Scalars are scene-linear."""
    def __init__(self,mat):
        self.m = mat
        self.t = mat.node_tree
        self.p = next(n for n in self.t.nodes if n.type=='BSDF_PRINCIPLED')
        self.co = self.node('TexCoord').outputs['Object']
        self.xyz = self.node('SeparateXYZ',self.co).outputs
        self.x,self.y,self.z = self.xyz[:3]

    def put(self,s,v):
        if isinstance(v,bpy.types.NodeSocket):
            self.t.links.new(v,s)
        else:
            if s.is_linked: self.t.links.remove(s.links[0])
            s.default_value = v
        return s

    def node(self,kind,*args,**kw):
        n=self.t.nodes.new('ShaderNode'+kind)
        for k,v in kw.items(): setattr(n,k,v)
        for i,a in enumerate(args):
            if a is not None: self.put(n.inputs[i],a)
        return n

    def focus(self,x,z,rx,rz):
        return self.mul(self.fall(self.diff(self.x,x),rx),
                        self.fall(self.diff(self.z,z),rz))

    def rect(self,x,z,w,h,b):
        dx=self.absolute(self.diff(self.x,x))
        dz=self.absolute(self.diff(self.z,z))
        return self.mul(self.ramp(dx,w/2-b,w/2+b,1.,0.),
                        self.ramp(dz,h/2-b,h/2+b,1.,0.))

    def layout(self):
        # Sort by graph depth for the person who takes over the shot.
        parents={n:[] for n in self.t.nodes}
        for e in self.t.links: parents[e.to_node].append(e.from_node)
        col={}
        def place(n,i):
            if n in col and col[n]>=i: return
            col[n]=i
            for par in parents[n]: place(par,i+1)
        for n in self.t.nodes:
            if n.type=='OUTPUT_MATERIAL': place(n,0)
        row={}
        for n,i in col.items():
            n.location=(530-i*230,row.get(i,0))
            row[i]=n.location.y - (470 if n.type.startswith('TEX') else 320)
        ad=self.t.animation_data
        if ad and ad.action: ad.action.name=self.m.name+'_H'

    def key(self,name,keys,interp='BEZIER'):
        s=self.node('Value',name=name,label=name).outputs[0]
        base.hkey(s,'default_value',keys,interp)
        return s

    def op(self,op,*xs):
        return self.node('Math',*xs,operation=op).outputs[0]

    def mul(self,*xs):
        r=xs[0]
        for x in xs[1:]: r=self.op('MULTIPLY',r,x)
        return r

    def add(self,*xs):
        r=xs[0]
        for x in xs[1:]: r=self.op('ADD',r,x)
        return r

    def diff(self,x,y): return self.op('SUBTRACT',x,y)
    def absolute(self,x): return self.op('ABSOLUTE',x)
    def vec(self,op,a,b): return self.node('VectorMath',a,b,operation=op).outputs[0]
    def scale(self,c,s): return self.node('VectorMath',c,None,None,s,operation='SCALE').outputs[0]
    def mix(self,f,a,b): return self.node('MixRGB',f,a,b).outputs[0]

    def ramp(self,v,a,b,c=0.,d=1.,smooth=True):
        n=self.node('MapRange',interpolation_type='SMOOTHSTEP' if smooth else 'LINEAR')
        for s,x in zip(n.inputs,(v,a,b,c,d)): self.put(s,x)
        return n.outputs[0]

    def fall(self,v,width):
        a=self.mul(v,1/width)
        return self.op('EXPONENT',self.mul(a,a,-1.))

    def noise(self,scale,detail=3.,co=None):
        n=self.node('TexNoise',self.vec('MULTIPLY',self.co if co is None else co,scale))
        for k,x in [('Detail',detail),('Scale',1.),('Roughness',.55)]:
            self.put(n.inputs[k],x)
        return n.outputs['Fac']

    def reflection(self,rgb,power):
        self.m.cycles.emission_sampling='NONE'
        self.put(self.p.inputs['Emission Color'],rgb)
        self.put(self.p.inputs['Emission Strength'],
                 self.mul(self.node('LightPath').outputs['Is Camera Ray'],power))


def pulse(g,name,h,peak):
    # No pre-light, even on keys immediately before first contact.
    return g.key(name,[(h-1,0.),(h,peak*.86),(h+1,peak),(h+5,peak*.29),
                       (h+16,0.)],'LINEAR')


def patrol(g,ny):
    """S2. Forward extension of the thin horizon already reflected on the nose."""
    x=g.x
    station=g.key('Reflected break',PATROL_X)
    power=g.key('Low sky',PATROL_POWER)
    u=g.diff(x,station)
    low=g.add(-.034,g.ramp(x,8.,17.,-.056,.0),g.mul(g.noise((1.4,.3,.8)),.024))
    dz=g.diff(g.z,low)
    strip=g.add(g.mul(1.37,g.fall(u,6.6),g.fall(dz,.033)),
                g.mul(.24,g.fall(u,14.),g.fall(dz,.094)))
    haze=g.ramp(g.noise((1.21,.22,3.),2.),.26,.74,.64,1.24)
    return g.mul(strip,haze,power,g.ramp(ny,-.92,-.55,1.,0.))


def cover_chart():
    """Unroll the existing skin in metres from the keel, matching shared._belly."""
    me=air('Monocoque').data
    girth=[]
    last=None
    for v in me.vertices:
        x,y,z=v.co
        if x!=last:
            w,k,h=shared._hermite(shared._BODY,x)
            last=x
        a=math.atan2(y/w,(h+k-2*z)/(h-k))
        girth.append(a*base.TUBE_D*.5)
    me.attributes.new('HULL_girth','FLOAT','POINT').data.foreach_set('value',girth)
    # The existing packing is a ribbon of paired outer and inner vertices.
    packing=air('Keel.gasket').data
    index=packing.attributes.new('HULL_compression','FLOAT','POINT')
    index.data.foreach_set('value',[i%2 for i in range(len(packing.vertices))])


def cover_seats(g):
    """Signed distance in the tangent chart, negative inside the three covers."""
    q=g.node('Attribute',attribute_name='HULL_girth').outputs['Fac']
    # The loft closes at the top. Exclude the wrap at that seam.
    below=g.ramp(g.z,-.67,-.91)
    fields=[]
    for x,y,w,h,t in ACCESS:
        a=g.add(g.absolute(g.diff(g.x,x)),ACCESS_R-w*.5)
        b=g.add(g.absolute(g.diff(q,y)),ACCESS_R-h*.5)
        d=g.node('CombineXYZ',g.op('MAXIMUM',a,0.),g.op('MAXIMUM',b,0.),0.)
        r=g.node('VectorMath',d.outputs[0],operation='LENGTH').outputs['Value']
        fields.append(g.add(r,g.op('MINIMUM',g.op('MAXIMUM',a,b),0.),-ACCESS_R))
    gap=g.op('MINIMUM',fields[0],g.op('MINIMUM',fields[1],fields[2]))
    lid=g.mul(below,g.ramp(gap,-.054,-.13))
    land=g.mul(below,g.fall(g.diff(gap,.035),.062))
    return lid,land


def keel(g,theta,sign,finish,seats):
    """Raking light along the keel, following the roll at the tail."""
    port=sign==PORT
    tag='Port ' if port else 'Starboard '
    offset=0 if port else FIRST['starboard']-FIRST['port']
    def delayed(keys): return [(t+offset,v) for t,v in keys]
    station=g.key(tag+'keel',delayed(KEEL_X))
    power=g.key(tag+'afterglint',delayed(KEEL_ENERGY))
    dx=g.diff(g.x,station)
    # The mid-chord fillet occludes the strip at the old 45-degree angle.
    # Draw it inward over the belly's exposed arc, away from the intersection.
    center=g.add(.762 if port else -.864,
                 g.mul(-.247 if port else .268,g.fall(g.diff(g.x,27.),11.8)),
                 g.ramp(g.x,41.,54.,0.,-.157 if port else .245))
    lid,land=seats
    # Reflected bank turns inwards at the pressed shoulder. Its fine
    # edge splits on the packing and widens in the rubbed enamel inside.
    draw=g.add(g.mul(.038,g.diff(finish,.82)),g.mul(-.034,land),g.mul(-.073,lid))
    center=g.add(center,g.mul(1. if port else -1.,draw))
    dt=g.diff(theta,center)
    broad=g.mul(.48,g.fall(dx,6.29),g.fall(dt,.201))
    edge=g.mul(1.37,finish,g.fall(dx,3.21),g.fall(dt,.048))
    # The wider part rolls over the keel as it advances rather than
    # tracing the whole outline of a cover at once.
    angle=g.add(.175 if port else -.262,g.mul(-.172,dx))
    cross=g.fall(g.diff(theta,angle),.353)
    soft=g.mul(g.fall(dx,4.58),cross,
               g.add(.158,g.mul(.063,lid),g.mul(.072,land)),finish)
    # Separate, tiny specular at the off-camera contact event.
    xi,h=(9.23,FIRST['nose']) if port else (54.21,FIRST['tail'])
    contact=g.mul(pulse(g,tag+'first contact',h,.61),g.fall(g.diff(g.x,xi),.41),g.fall(dt,.063))
    return g.add(g.mul(g.add(broad,edge,soft),power,1. if port else .32),contact)


def stepped_lap(g):
    """The overlap just behind the pilot, visible in look_nose_strake.

    Roll in a small radius where the joint drops from the C to below the
    rest of the lettering. The ink sits on top. All dimensions in metres.
    """
    dx=g.diff(g.x,LAP_X)
    top=g.diff(g.z,LAP_HI)
    low=g.diff(g.z,LAP_LO)
    def bent(x,z):
        # Signed distance to a rounded inside corner and two half lines.
        a,b=g.add(x,LAP_TURN),g.add(z,LAP_TURN)
        d=g.node('CombineXYZ',g.op('MAXIMUM',a,0.),g.op('MAXIMUM',b,0.),0.)
        r=g.node('VectorMath',d.outputs[0],operation='LENGTH').outputs['Value']
        return g.add(r,g.op('MINIMUM',g.op('MAXIMUM',a,b),0.),-LAP_TURN)
    high=bent(dx,top)
    foot=g.mul(-1.,bent(g.mul(dx,-1.),g.mul(low,-1.)))
    delta=g.add(high,g.mul(g.ramp(g.z,.507,.489),g.diff(foot,high)))
    return delta


def shoulder_sky(g,el,delta):
    """Scattered light above the rim on the first two skins and their lettering."""
    air=g.key('Sky in shoulder',HIGH_AIR)
    # The two sheets were dressed separately before the name went on.
    # The upper edge of the overlap is rounded and the bead below is dull.
    land=g.ramp(delta,-.003,.006,1.,.57)
    seal=g.fall(delta,.0021)
    rim=g.fall(g.diff(delta,.0048),.004)
    level=g.add(land,g.mul(-.49,seal),g.mul(.51,rim))
    nap=g.ramp(g.noise((2.78,4.2,17.),2.),.29,.74,.61,1.13)
    sweep=g.ramp(el,.019,.46,1.31,.23)
    return g.mul(air,sweep,level,nap)


def door_finish(g,gate,brush,coat,weight):
    # Separate coats on the entry plug, buffed after polishing at Gando.
    # The rub from the stairs and hand wipe are on the white paint itself.
    port=g.mul(gate,g.ramp(g.y,-.83,-.50,1.,0.))
    apron=g.mul(port,g.rect(DOOR_X,DOOR_Z,.923,1.772,.018))
    cross=g.noise((4.,7.,49.),2.)
    threshold=g.mul(port,g.focus(DOOR_X+.007,-.686,.437,.086),
                    g.ramp(cross,.24,.78,.21,1.12))
    hand=g.mul(port,g.focus(BOSS_X+.04,BOSS_Z-.02,.218,.115),
               g.ramp(brush,.25,.78,.43,1.09))
    # Hand cleaning leaves an arc in the varnish. The low edge is where
    # the portable boarding stairs can mark the paint.
    rad=g.op('SQRT',g.add(g.op('MULTIPLY',g.diff(g.x,BOSS_X),g.diff(g.x,BOSS_X)),
                          g.op('MULTIPLY',g.diff(g.z,BOSS_Z),g.diff(g.z,BOSS_Z))))
    wipe=g.mul(port,g.fall(g.diff(rad,.165),.046),
               g.ramp(g.z,.04,.18,1.,0.),g.ramp(cross,.2,.77,.29,.97))
    # Scouring follows the throw of the latch. The edge of this arc is
    # only visible when the streak in the worn clear coat passes over it.
    edge=g.mul(wipe,g.ramp(g.x,BOSS_X-.11,BOSS_X+.082),
               g.ramp(g.noise((3.,2.,132.),1.35,
                       g.node('CombineXYZ',g.x,g.y,rad).outputs[0]),.41,.63))
    pickup=g.add(g.mul(apron,.166),g.mul(threshold,.284),g.mul(hand,.154),g.mul(wipe,.129))
    # A slight step on the last sleeve and a narrow polished return where
    # it was dressed flush. Let the underlying indication run right under
    # the black strokes, including the turn between the o and n.
    collar=g.mul(port,g.ramp(g.x,13.,19.,1.,0.))
    delta=stepped_lap(g)
    sleeve=g.mul(port,g.ramp(g.x,SLEEVE_END-.015,SLEEVE_END,1.,0.))
    lap=g.mul(sleeve,g.fall(delta,.00242))
    crown_edge=g.mul(sleeve,g.fall(g.diff(delta,.008),.010))
    shoulder=g.mul(sleeve,g.ramp(delta,-.007,.003))
    buff=g.mul(collar,g.ramp(g.z,-.42,.016),g.ramp(g.z,.24,.55,1.,0.),
               g.ramp(brush,.28,.69,.0,.86),g.diff(1.,apron))
    # The lower flange is worn. Finishing wipes interrupt its reflection.
    g.put(g.p.inputs['Coat Roughness'],
          g.add(coat,g.mul(.054,threshold),g.mul(.052,apron),g.mul(-.024,hand),
                g.mul(.033,shoulder),g.mul(-.022,buff),g.mul(.15,edge)))
    g.put(g.p.inputs['Coat Weight'],g.op('MAXIMUM',.036,
          g.add(g.diff(weight,pickup),g.mul(.17,buff),g.mul(-.09,shoulder))))
    old=tuple(g.p.inputs['Base Color'].default_value)
    hum=g.mul(gate,g.ramp(brush,.18,.78,.0,.142))
    sealant=g.mul(lap,g.ramp(cross,.28,.73,.162,.373))
    # Light abrasion below the join where the ground crew wiped down
    # the access area. Keep the whitest broad fields of lacquer intact.
    rub=g.mul(sleeve,g.focus(10.627,.165,.429,.404),
              g.ramp(g.noise((3.8,2.,40.),2.),.34,.74,-.038,.128))
    coat_tint=g.add(hum,pickup,sealant,rub,g.mul(shoulder,.061),g.mul(crown_edge,-.079),
                    g.mul(.49,edge))
    color=g.mix(coat_tint,old,shared._linear('#908785'))
    # Short, feathered scuffs from aligning the steps. Keep to the lower
    # contact face, breaking the little wipe with bright slivers of alloy.
    scrub=g.mul(port,g.focus(DOOR_X-.046,-.696,.29,.023))
    marks=g.ramp(g.noise((8.9,4.,148.),2.),.408,.672,.0,1.)
    loss=g.mul(scrub,marks,.68)
    g.put(g.p.inputs['Base Color'],g.mix(loss,color,shared._linear('#625F5C')))
    g.put(g.p.inputs['Metallic'],g.add(.055,g.mul(loss,.47)))
    # At the close, glancing angle even a few tenths of a millimetre
    # between frames disturbs the thin horizon in the lacquer.
    shape=g.op('COSINE',g.mul(g.diff(g.x,SLEEVE_END),tau/FRAME_PITCH))
    surface=g.noise((1.28,1.51,2.43),1.27)
    # Very low crown on the broad panels between the rolled frames.
    # Sub-millimetre deflection is enough to bend the reflected cloud edge.
    crown=g.mul(.256,shape,g.ramp(brush,.19,.81,.54,1.18))
    stringer=g.noise((.784,1.7,6.62),.79)
    flatten=g.add(g.fall(g.diff(g.x,FRONT+.049),.061),
                  g.fall(g.diff(g.x,SLEEVE_END-.048),.076))
    # A slightly pulled finish near the two short runs of filled fasteners.
    wave=g.op('COSINE',g.mul(g.diff(g.z,.405),tau/.052))
    seat=g.mul(flatten,g.add(.082,g.mul(wave,.019)))
    # The door is held at its edges. Let the reflection kink a little
    # at the seals, with a shallower curve in the centre of the plug.
    lip=g.mul(g.focus(DOOR_X,DOOR_Z,.654,.704),
              g.fall(g.diff(g.absolute(g.diff(g.x,DOOR_X)),.414),.069))
    dish=g.mul(apron,g.focus(DOOR_X+.03,.378,.398,.544))
    spring=g.add(crown,g.mul(stringer,.354),seat,g.mul(lip,-.252),
                 g.mul(dish,.348),g.mul(crown_edge,.047))
    bump=g.node('Bump')
    g.put(bump.inputs['Distance'],.00384)
    g.put(bump.inputs['Strength'],collar)
    g.put(bump.inputs['Height'],g.add(surface,spring))
    g.put(g.p.inputs['Coat Normal'],bump.outputs[0])
    g.put(g.p.inputs['Normal'],bump.outputs[0])
    return bump.outputs[0],apron,buff,delta,edge


def reflected_layer(g,normal,brush,apron,buff,delta,edge):
    # A high bank just above the geometric horizon, seen compressed and
    # broken in the clear coat. Reflect the actual eye ray. No sliding card
    # and no second point to compete with the flight-deck trim.
    eye=g.node('NewGeometry').outputs['Incoming']
    ray=g.vec('REFLECT',g.scale(eye,-1.),normal)
    el=g.node('SeparateXYZ',ray).outputs[2]
    wrinkle=g.mul(.002,g.diff(brush,.5))
    h=g.add(el,DIP-.017,wrinkle)
    gleam=g.mul(g.add(1.,buff,g.mul(-.79,apron)),g.fall(h,.0056))
    diffused=g.mul(.46,g.fall(g.diff(h,.008),.027))
    # The high bank breaks into the reflection on the polished panel.
    # The narrower blue core fades out well below the title.
    sky=g.mix(g.ramp(h,-.011,.023),(1.,.662,.378,1.),(.265,.571,.985,1.))
    blue=g.mul(.296,g.fall(g.diff(h,.042),.054))
    atten=g.mul(g.ramp(g.x,11.75,12.61,1.,0.),g.ramp(g.y,-.9,-.66,1.,0.))
    rough=g.ramp(brush,.28,.704,.33,1.01)
    level=g.key('Upper air',GLAZE)
    rim=g.scale(sky,g.mul(atten,rough,level,g.add(gleam,diffused,blue)))
    soft=g.mul(atten,g.ramp(g.z,.04,.225),g.ramp(g.x,SLEEVE_END,11.07,1.,.51),
               shoulder_sky(g,el,delta))
    glancing=g.mul(edge,g.fall(h,.068),level,3.54)
    return g.vec('ADD',rim,g.scale((.303,.597,1.),g.add(soft,glancing)))


def body():
    g=Paint(material('EMIT_Keel','white'))
    x,z=g.x,g.z
    gate=g.ramp(x,FRONT,FRONT+.58)
    n=g.node('VectorTransform',g.node('NewGeometry').outputs['Normal'],
             vector_type='NORMAL',convert_from='WORLD',convert_to='OBJECT')
    _,ny,nz=g.node('SeparateXYZ',n.outputs[0]).outputs[:3]
    theta=g.op('ARCTAN2',g.mul(ny,-1.),g.mul(nz,-1.))
    brush=g.noise((.96,5.,6.),3.)
    mottled=g.noise((2.4,4.,19.3),3.)
    finish=g.ramp(brush,.21,.77,.51,1.24)
    for xc,w in POLISH:
        finish=g.add(finish,g.mul(.32,g.fall(g.diff(x,xc),w)))
    coat=g.add(.05,g.mul(gate,g.diff(g.ramp(mottled,.26,.78,.048,.103),.05)))
    weight=g.add(.56,g.mul(gate,g.diff(.225,g.mul(brush,.442))))
    normal,apron,buff,delta,edge=door_finish(g,gate,brush,coat,weight)
    # Thin catch in S2. In S4 a slower, broader return picks out the two
    # shoulders. Cool from the distant bank aft, warming toward the nose.
    side=patrol(g,ny)
    seats=cover_seats(g)
    port=keel(g,theta,PORT,finish,seats)
    stbd=keel(g,theta,STARBOARD,finish,seats)
    cool=(.39,.75,1.,1.)
    honey=(1.,.69,.45,1.)
    color=g.mix(g.ramp(x,14.,49.),honey,cool)
    rgb=g.vec('ADD',g.scale(color,g.add(port,side)),g.scale(cool[:3],stbd))
    g.reflection(g.vec('ADD',rgb,reflected_layer(g,normal,brush,apron,buff,delta,edge)),gate)
    g.layout()
    return g.m


def touchups(g):
    # Two repairs within the original red paint. Tint and roughness vary,
    # but both patches still pick up the same returning sky as the stripe.
    a,b=(g.rect(x,z,w,h,.021) for x,z,w,h in RED_REPAIRS)
    port=g.ramp(g.y,-.72,-.32,1.,0.)
    return g.mul(port,g.diff(a,g.mul(.74,b)))


def patrol_sky(g,el,stain,patch):
    """S2. The sky in the lacquer continues a little way up the red paint."""
    dx=g.diff(g.x,g.key('Under the windows',PATROL_X))
    power=g.key('Sky in stripe',PATROL_POWER)
    # Pearl and then blue above the thin warm line. The upright slope
    # of the skin brings this reflection very near the bottom of the red.
    height=g.add(el,DIP,g.mul(.026,g.diff(stain,.5)))
    near=g.fall(g.add(height,.023),.068)
    far=g.fall(g.diff(height,.058),.122)
    spill=g.add(g.mul(near,.64),g.mul(far,.113))
    neutral=g.mix(g.ramp(height,-.046,.074),(.97,.812,.701,1.),(.33,.623,.924,1.))
    outer=g.add(g.mul(.77,g.fall(dx,5.76)),g.mul(.23,g.fall(dx,11.7)))
    finish=g.mul(g.ramp(stain,.247,.76,.69,1.178),g.diff(1.,g.mul(.54,patch)))
    return g.scale(neutral,g.mul(power,spill,outer,finish))


def stripe():
    g=Paint(material('EMIT_Daylight on red','red'))
    # At grazing incidence the sky is blue. Allow the pigment underneath
    # that reflection to show through as light returns to the cloud deck.
    light=g.key('Return of colour',BAND_LIGHT)
    stain=g.noise((1.45,4.3,14.),2.)
    # The darker lacquer has a separate wipe history from the white.
    # A thin band of polish follows the lower edge, interrupted by the
    # two patches. Catch the same horizon as the adjacent enamel.
    low=g.fall(g.diff(g.z,base.BAND_Z-.153),.102)
    g.put(g.p.inputs['Coat Weight'],g.add(.115,g.mul(low,.086)))
    g.put(g.p.inputs['Specular IOR Level'],.245)
    patch=touchups(g)
    g.put(g.p.inputs['Coat Roughness'],g.add(g.ramp(stain,.24,.73,.19,.245),
          g.mul(low,-.095),g.mul(.074,patch)))
    g.put(g.p.inputs['Roughness'],g.add(g.ramp(stain,.25,.73,.30,.38),g.mul(.037,patch)))
    g.put(g.p.inputs['Base Color'],g.scale(shared._linear(shared.TEST_RED)[:3],
                                           g.add(1.,g.mul(patch,-.145))))
    falloff=g.ramp(g.x,20.7,base.BAND_X[1],1.,.19)
    pools=g.ramp(g.z,base.BAND_Z-.30,base.BAND_Z+.31,.86,1.10)
    broad=g.fall(g.diff(g.x,g.key('Warm bank',RED_X)),4.62)
    gain=g.mul(light,falloff,pools,g.ramp(stain,.21,.78,.91,1.09),g.add(.722,g.mul(.389,broad)))
    base_red=g.scale(shared._linear(shared.TEST_RED)[:3],g.mul(gain,g.add(1.,g.mul(-.147,patch))))
    geo=g.node('NewGeometry')
    ray=g.vec('REFLECT',g.scale(geo.outputs['Incoming'],-1.),geo.outputs['Normal'])
    el=g.node('SeparateXYZ',ray).outputs[2]
    h=g.add(el,DIP-.017,g.mul(.014,g.diff(stain,.5)))
    rim=g.mul(g.fall(h,.012),low,g.ramp(stain,.32,.68,.038,.213),gain)
    paint=g.vec('ADD',base_red,g.scale((.99,.764,.517),rim))
    g.reflection(g.vec('ADD',paint,patrol_sky(g,el,stain,patch)),1.)
    g.layout()
    return g.m


def panes():
    g=Paint(material('EMIT_Double pane','glass'))
    # In the glancing view a crescent of the inner pane disappears into
    # its liner. Follow the bow of each pane with its own tangent chart.
    uv=g.node('Attribute',attribute_name='HULL_pane').outputs['Vector']
    u,v,polish=g.node('SeparateXYZ',uv).outputs[:3]
    geo=g.node('NewGeometry')
    r=geo.outputs['Random Per Island']
    g.put(g.p.inputs['IOR'],1.49)
    g.put(g.p.inputs['Roughness'],g.ramp(polish,0.,1.,.342,.123))
    g.put(g.p.inputs['Specular IOR Level'],g.ramp(polish,.12,.94,.212,.515))
    g.put(g.p.inputs['Metallic'],.0)
    g.put(g.p.inputs['Coat Weight'],g.ramp(polish,0.,1.,.104,.412))
    g.put(g.p.inputs['Coat Roughness'],g.ramp(polish,.04,.92,.328,.069))
    # A dark rebate on the aft edge, with the inner pane catching a
    # dimmer, displaced image through the outer sheet. Foreshortening
    # brings this into view when looking aft from beside the flight deck.
    view=g.node('VectorTransform',geo.outputs['Incoming'],vector_type='VECTOR',
                convert_from='WORLD',convert_to='OBJECT')
    grazing=g.ramp(g.node('SeparateXYZ',view.outputs[0]).outputs[0],-.66,-.948)
    rim=g.add(u,g.mul(.42,v,v))
    bedding=g.ramp(rim,.31,1.10)
    reveal=g.ramp(v,-.98,-.6,.36,1.)
    clear=g.mul(g.ramp(polish,.12,.94,.48,.766),reveal,g.diff(1.,g.mul(.84,bedding)))
    mask=g.mul(grazing,g.diff(1.,clear))
    inner=g.node('BsdfDiffuse',(.013,.023,.032,1.),.45)
    out=next(n for n in g.t.nodes if n.type=='OUTPUT_MATERIAL')
    g.put(out.inputs[0],g.node('MixShader',mask,g.p.outputs[0],inner.outputs[0]).outputs[0])
    # Warm reflected horizon beneath the blue. Use the eye ray so that
    # its position travels up the panes with the continuing camera move.
    ray=g.vec('REFLECT',g.scale(geo.outputs['Incoming'],-1.),geo.outputs['Normal'])
    el=g.node('SeparateXYZ',ray).outputs[2]
    line=g.fall(g.add(el,DIP,.006),.016)
    second=g.mul(g.fall(g.add(el,DIP,-.028),.009),.21)
    through=g.key('Towards the bank',[(488,.0),(533,.042),(570,.096),(615,.153)])
    bank=g.mul(grazing,through,g.add(line,second),g.ramp(r,.12,.95,.36,1.14))
    # At the height of the tracking camera, these panes look up into
    # the blue beyond the rim. Catch it in the curved lower quadrant.
    x=g.diff(g.x,g.key('Across the panes',PATROL_X))
    sky=g.key('Ahead of the shadow',PATROL_POWER)
    offset=g.add(.168,g.mul(.064,g.diff(r,.55)),g.mul(.022,u))
    lip=g.fall(g.diff(el,offset),.077)
    cover=g.mul(g.ramp(polish,.25,.846,.222,1.04),g.ramp(r,.06,.958,.54,1.12))
    patch=g.add(.067,g.mul(.33,g.fall(g.diff(x,1.83),7.53)))
    ribbon=g.mul(sky,cover,patch,g.add(lip,.17),reveal)
    power=g.vec('ADD',g.scale((.347,.597,.899),ribbon),
                g.scale((1.,.68,.38),bank))
    g.reflection(power,1.)
    g.layout()
    return g.m


def pane_set(side,suffix):
    # A pressure-loaded pane is very slightly convex. Keep the entire
    # periphery bedded under its seal and leave the plugged positions flat.
    ob=air('Windows'+suffix)
    count=len(ob.data.vertices)//PANE_N
    rng=random.Random(SEED+side)
    service_rng=random.Random(SEED+side*53)
    uv=[(0.,0.,0.)]*len(ob.data.vertices)
    for i,xc in enumerate(base.WINDOW_X):
        if i in base.PLUGS: continue
        bow=PANE_BOW.get(i,rng.uniform(.00036,.00112))
        twist=rng.uniform(-.27,.27)
        polish=service_rng.uniform(.234,.916)
        if side==PORT: polish=PANE_FINISH.get(i,polish)
        for k in range(count):
            v=ob.data.vertices[i*count+k]
            a=2*(v.co.x-xc)/shared.WINDOW_W
            b=2*(v.co.z-base.BAND_Z)/shared.WINDOW_H
            sag=bow*max(0.,1.-a*a)*max(0.,1.-b*b)*(1.+twist*b)
            v.co.y+=side*sag
            uv[i*count+k]=(a,b,polish)
    uv_data=ob.data.attributes.new('HULL_pane','FLOAT_VECTOR','POINT').data
    uv_data.foreach_set('vector',[f for xyz in uv for f in xyz])
    ob.data.update()


def throat(g,y,r):
    """Ground light on the two pale ramps behind the inlet diverter.

    They are recessed into deep shadow. Let the light fall off at the fences
    and die before the rear of the duct, as in look_intakes_and_gear.
    """
    side=g.ramp(g.y,-1.,1.)
    lag=FIRST['starboard']-FIRST['port']
    early=g.key('Port intake',INLET_LEVEL)
    late=g.key('Starboard intake',[(t+lag,p) for t,p in INLET_LEVEL])
    level=g.add(early,g.mul(side,g.diff(late,early)))
    face=g.mul(g.ramp(g.x,35.18,35.51,.31,1.),g.ramp(g.x,35.91,36.54,1.,.018),
               g.ramp(r,.393,.675,1.03,.23))
    tint=g.mix(side,(.908,.817,.727,1.),(.598,.746,.936,1.))
    brush=g.ramp(g.noise((2.89,5.31,1.5),2.),.18,.74,.73,1.17)
    return tint,g.mul(face,brush,level,g.ramp(y,4.92,6.34,.86,1.))


def cowl_roll(g,y,r,key):
    """The moving bank slides across the radiused sides of the cowls.

    Share keel stations, but let the outer duct pick up first. Keep the
    inner wall and the breaks between the reverser slats dark.
    """
    lag=FIRST['starboard']-FIRST['port']
    side=g.ramp(g.y,-1.,1.)
    def at_side(tag,keys):
        a=g.key('Port '+tag,keys)
        b=g.key('Starboard '+tag,[(h+lag,p) for h,p in keys])
        return g.add(a,g.mul(side,g.diff(b,a)))
    x=at_side('bank position',KEEL_X)
    power=at_side('bank on cowl',DUCT_SWEEP)
    outer=g.ramp(y,5.55,5.65)
    center=g.add(base.PODS[0],g.mul(base.PODS[1]-base.PODS[0],outer))
    # Near the exhaust a circular collar replaces the rectangular fairing.
    hot=g.ramp(g.x,46.24,46.93)
    outboard=g.ramp(g.diff(y,center),-.35,.34)
    strip=g.add(.537,g.mul(hot,-.114),g.mul(-.021,g.diff(g.x,43.)))
    opening=g.fall(g.diff(r,strip),.103)
    reflected=g.add(g.mul(.23,g.fall(g.diff(r,.38),.245)),opening)
    finish=g.ramp(g.noise((1.8,6.2,1.5),2.),.245,.776,.58,1.26)
    shadow=g.mul(g.add(.18,g.mul(.89,outboard)),g.add(.56,g.mul(.46,outer)))
    run=g.fall(g.diff(g.x,g.add(x,g.mul(outer,-1.33))),4.578)
    strength={'steel':1.,'scorch':.53,'alloy':1.2}[key]
    tint=g.mix(side,(.942,.789,.619,1.),(.539,.718,.891,1.))
    return g.scale(tint,g.mul(power,reflected,finish,shadow,run,strength))


def pod_metal():
    out=[]
    for key in ('steel','scorch','alloy','seam'):
        g=Paint(material('EMIT_Heat_'+key,key))
        y=g.absolute(g.y)
        r=g.op('MINIMUM',*(g.absolute(g.diff(y,t)) for t in base.PODS))
        if key=='seam':
            g.reflection(*throat(g,y,r))
            g.layout()
            out.append((key,g.m))
            continue
        depth=g.ramp(g.z,-2.145,-1.12,1.,0.)
        trail=g.noise((.86,5.9,3.7),3.)
        heat=g.ramp(g.x,39.52,46.41)
        uneven=g.ramp(trail,.24,.77,.52,1.26)
        g.put(g.p.inputs['Roughness'],g.ramp(trail,.25,.75,.27,.52))
        # A very low return in the heat-stained rings, no afterburner.
        rise=g.key('Ground behind',[(1,.27),(281,.40),(414,.53),(532,1.),(615,1.06)])
        # Cool sky caught by the cheeks of each trunk. Keep a varying dark
        # trail from each reverser. The four undersides have different sooting.
        local=g.ramp(r,.38,.69,.68,1.41)
        tail=g.mul(g.ramp(g.x,43.71,45.38),g.fall(g.diff(r,.193),.238))
        plume=g.mul(tail,g.ramp(g.noise((.91,6.2,1.3)),.18,.75,.34,.89))
        service=g.add(.017,g.mul(heat,dict(steel=.052,scorch=.019,alloy=.042)[key]))
        grilles=g.ramp(g.x,44.73,45.32)
        polish=g.mix(grilles,(.69,.79,1.,1.),(.87,.846,.83,1.))
        ambient=g.scale(polish,g.mul(rise,uneven,service,local,g.diff(1.,plume)))
        g.reflection(g.vec('ADD',ambient,cowl_roll(g,y,r,key)),depth)
        g.layout()
        out.append((key,g.m))
    # Along the intake wall the upper edge is shaded by the ogive.
    # A faint patch of air slides down the lacquer as the sky opens.
    g=Paint(material('EMIT_Intake cheek','white'))
    y=g.absolute(g.y)
    outer=g.ramp(y,6.982,6.999)
    through=g.ramp(g.z,-1.12,-2.27)
    wear=g.ramp(g.noise((1.35,4.6,3.28)),.23,.77,.56,1.)
    coat=g.add(.56,g.mul(outer,g.diff(g.mul(.48,wear),.53)))
    g.put(g.p.inputs['Coat Weight'],coat)
    low=g.key('Turning sky',[(1,.008),(100,.024),(154,.029),(225,.017),(393,.011),(535,.016)])
    # Pale intake doors catch a softer, longer version of the same bank.
    p=g.key('Port scatter',DUCT_POWER)
    s=g.key('Starboard scatter',[(h+FIRST['starboard']-FIRST['port'],v) for h,v in DUCT_POWER])
    diffuse=g.add(p,g.mul(g.ramp(g.y,-1.,1.),g.diff(s,p)))
    door=g.mul(g.ramp(g.z,-2.17,-2.283),g.ramp(g.x,36.49,39.51,.24,.63),diffuse)
    g.reflection((.745,.811,.94,1.),g.mul(g.add(g.mul(low,outer,through),door),wear))
    g.layout()
    out.append(('white',g.m))
    return out


def foil_return(s,side):
    """Lower edge of the skin only. Never bind to the shared Ogive or Tip."""
    g=Paint(material('EMIT_'+side+' fillet','white','#C4C6C8',.266,.33))
    v=g.absolute(g.y)
    dist=g.node('Attribute',attribute_name='HULL_inset').outputs['Fac']
    polish=g.node('Attribute',attribute_name='HULL_polish').outputs['Fac']
    rough=g.noise((1.29,2.31,.3),2.)
    g.put(g.p.inputs['Roughness'],g.ramp(polish,.5,1.1,.42,.238))
    g.put(g.p.inputs['Base Color'],g.scale(shared._linear('#C8C9C8')[:3],
                               g.ramp(polish,.5,1.12,.82,1.16)))
    g.put(g.p.inputs['Coat Roughness'],g.ramp(rough,.22,.76,.048,.138))
    delayed=FIRST['starboard']-FIRST['port'] if s>0 else 0
    shift=g.key(side+' bank',[(h+delayed,y) for h,y in
               ((410,12.78),(440,12.24),(449,10.65),(461,8.33),(479,4.27),(502,2.26))])
    sky=g.key(side+' return',[(h+delayed,p) for h,p in TIP_PULSES])
    tiny=pulse(g,'First spark',FIRST[side.lower()],.72)
    # The event is broader in time than each tiny facet crossing the
    # bank. Keep a fine central reflection for the port/starboard timing.
    dy=g.diff(v,shift)
    flare=g.mul(g.add(g.mul(.73,g.fall(dy,1.59)),
                      g.mul(.48,g.fall(dy,.47))),sky)
    first=g.mul(g.fall(g.diff(v,12.09),.18),tiny)
    sweep=g.mul(g.add(flare,first,.007),polish,g.ramp(rough,.27,.73,.58,1.1))
    edge=g.add(g.fall(g.diff(dist,.211),.134),g.mul(.21,g.fall(dist,.54)))
    g.reflection((.95,.79,.56,1.) if s<0 else (.48,.77,1.,1.),g.mul(sweep,edge))
    g.layout()
    return g.m


class Batch:
    """A group of adjacent parts on the aircraft, in local coordinates."""
    def __init__(self):
        self.v=[]
        self.f=[]
        self.mats=[]
        self.index=[]

    def face(self,p,mat):
        if mat not in self.mats: self.mats.append(mat)
        self.f.append(p)
        self.index.append(self.mats.index(mat))

    def grid(self,mat,fn,n,m,flip=False):
        a=len(self.v)
        self.v.extend(fn(i/n,j/m) for j in range(m+1) for i in range(n+1))
        for j in range(m):
            for i in range(n):
                k=a+j*(n+1)+i
                q=(k,k+1,k+n+2,k+n+1)
                self.face(q[::-1] if flip else q,mat)

    def connect(self,i,j,n,mat):
        for k in range(n):
            kn=(k+1)%n
            self.face((i+k,i+kn,j+kn,j+k),mat)

    def disk(self,xc,zc,profile,center=None,n=HEAD_STEPS):
        # Lathe in (x,z) on the curved tube. Profile runs outside in.
        start=len(self.v)
        for j,(r,d,mat) in enumerate(profile):
            for i in range(n):
                t=tau*i/n
                self.v.append(base.side(xc+r*cos(t),zc+r*sin(t),d=d))
            if j>0: self.connect(start-n,start,n,mat)
            start+=n
        if center is not None:
            self.face(tuple(range(start-n,start)),center)

    def strip(self,xc,zc,w,h,r,levels,n=DOOR_CORNERS,step=.032):
        # Follow the cross-section of the skin, including along straight
        # vertical edges. Adjacent levels share precisely corresponding knots.
        first=shared._perimeter(xc,zc,w,h,r,n)
        counts=[math.ceil(math.dist(p,first[(k+1)%len(first)])/step)
                for k,p in enumerate(first)]
        for j,(t,d,mat) in enumerate(levels):
            pts=shared._perimeter(xc,zc,w-2*t,h-2*t,r-t,n)
            start=len(self.v)
            for k,((x,z),m) in enumerate(zip(pts,counts)):
                u,v=pts[(k+1)%len(pts)]
                for l in range(m):
                    self.v.append(base.side(x+(u-x)*l/m,z+(v-z)*l/m,d=d))
            if j:
                self.connect(start-sum(counts),start,sum(counts),mat)

    def mark(self,mat,a,b,width,d=.0013):
        x,z=a
        dx,dz=b[0]-x,b[1]-z
        length=math.hypot(dx,dz)
        def xy(u,v):
            f=(v-.5)*width/length
            return base.side(x+u*dx-f*dz,z+u*dz+f*dx,d=d)
        self.grid(mat,xy,max(1,math.ceil(length/.033)),1)

    def make(self,c,tag,smooth=True):
        name='HULL_'+tag
        me=bpy.data.meshes.new(name)
        me.from_pydata(self.v,[],self.f)
        for m in self.mats: me.materials.append(m)
        me.polygons.foreach_set('material_index',self.index)
        me.polygons.foreach_set('use_smooth',[smooth]*len(self.f))
        me.update()
        ob=bpy.data.objects.new(name,me)
        c.objects.link(ob)
        ob.parent=base.jet()
        return ob


def fillet_section(x):
    """Actual intersection of lower ogive and elliptic section, station by station."""
    w,k,h=shared._hermite(shared._BODY,x)
    def shell(y):
        return (k+h)/2-(h-k)*.5*math.sqrt(max(0.,1.-(y/w)**2))
    lo,hi=.63,w
    for _ in range(16):
        y=(lo+hi)*.5
        if shell(y)<base.wing(x,y,False).z: lo=y
        else: hi=y
    return (lo+hi)*.5,shell


def wing_root(c,s,name):
    # Thin, machined fillet tangent to both lofts. Turn the inner edge back
    # into the body and pick up a different amount of light in each run.
    g=Paint(material('EMIT_'+name+' root','white','#D5D6D3',.358,.075))
    t=g.node('Attribute',attribute_name='HULL_radius').outputs['Fac']
    brushed=g.noise((1.17,11.34,2.7),2.)
    g.put(g.p.inputs['Roughness'],g.ramp(brushed,.23,.73,.314,.435))
    g.put(g.p.inputs['Coat Weight'],g.ramp(brushed,.23,.77,.18,.38))
    g.put(g.p.inputs['Coat Roughness'],.124)
    spec=g.fall(g.diff(t,.39),.107)
    key=g.key('Day in fillet',[(1,0.),(410,.014),(450,.024),(510,.039),(545,.035)])
    shade=g.ramp(g.x,26.,40.,1.,.32)
    g.reflection((.97,.75,.61,1.) if s<0 else (.55,.75,.96,1.),
                 g.mul(key,spec,shade,g.ramp(brushed,.26,.76,.6,1.21)))
    g.layout()
    b=Batch()
    uv=[]
    # Set these splits from the lower skin's inspection runs in shared.
    for xa,xb in zip(ROOT_BREAKS,ROOT_BREAKS[1:]):
        steps=math.ceil((xb-xa)*ROOT_SAMPLES/(ROOT_BREAKS[-1]-ROOT_BREAKS[0]))
        stations=[xa+.009+(xb-xa-.018)*i/steps for i in range(steps+1)]
        sections=[fillet_section(x) for x in stations]
        def join(u,v):
            idx=round(u*steps)
            x=stations[idx]
            y0,zbody=sections[idx]
            fade=min(1.,.16+min((x-ROOT_BREAKS[0])*.615,(ROOT_BREAKS[-1]-x)*1.55))
            y=y0+(v*.33-.111)*fade
            z=base.wing(x,y,False).z
            k=zbody(y)
            blend=.074*fade
            z=min(z,k)-max(0.,blend-abs(z-k))**2/(4*blend)
            z+=max(.0,1.-v*7.)*.004-.00154
            uv.append(v)
            return (x,s*y,z)
        b.grid(g.m,join,steps,ROOT_STEPS,flip=s>0)
    ob=b.make(c,name+'_root')
    ob.data.attributes.new('HULL_radius','FLOAT','POINT').data.foreach_set('value',uv)


def lower_lip(c,s,name):
    """Individually finished lengths, meeting at the original 001 LE seams."""
    mat=foil_return(s,name)
    b=Batch()
    inset,variation=[],[]
    rng=random.Random(SEED+43*s)
    for ya,yb in zip(LIP_BREAKS,LIP_BREAKS[1:]):
        steps=math.ceil((yb-ya)*LE_SAMPLES/(LIP_BREAKS[-1]-LIP_BREAKS[0]))
        value=rng.uniform(.78,1.12)
        if ya in (4.35,8.49,11.41): value*=.69
        def at(u,v):
            y=s*(ya+.0034+(yb-ya-.0068)*v)
            width=min(.54,.51*(base.TE(y)-base.LE(y)))
            inset.append(u)
            variation.append(value)
            x=base.LE(y)+.031+u*width
            return base.wing(x,y,False,-.00171)
        b.grid(mat,at,LE_CROSS,steps,flip=s>0)
    ob=b.make(c,name+'_lower_shoulder')
    for tag,data in [('inset',inset),('polish',variation)]:
        ob.data.attributes.new('HULL_'+tag,'FLOAT','POINT').data.foreach_set('value',data)


def bank_return(c,s,name):
    """A soft image of the lit bank on the lower forward camber.

    This is an additive reflection, feathered along the curvature, through
    which the shared paint, fasteners and apertures remain visible. It never
    shades other surfaces or enters FOIL's upper view.
    """
    b=Batch()
    m=bpy.data.materials.new('HULL_EMIT_'+name+' reflected cloud')
    m.use_nodes=True
    m.cycles.emission_sampling='NONE'
    g=Paint(m)
    g.t.nodes.remove(g.p)
    out=next(n for n in g.t.nodes if n.type=='OUTPUT_MATERIAL')
    tr=g.node('BsdfTransparent',(1.,1.,1.,1.))
    attr=g.node('Attribute',attribute_name='HULL_roll').outputs['Fac']
    tint=(.91,.772,.623,1.) if s<0 else (.528,.738,.94,1.)
    offset=0 if s<0 else FIRST['starboard']-FIRST['port']
    sky=g.key('Broad sky',[(t+offset,p) for t,p in BANK_LEVEL])
    wash=g.key('Latitude of bank',[(t+offset,p) for t,p in BANK_TRACK])
    crest=g.key('Glancing incidence',[(t+offset,p) for t,p in BANK_GLANCING])
    y=g.absolute(g.y)
    dy=g.diff(y,wash)
    breakup=g.ramp(g.noise((.43,1.18,.3),2.),.22,.75,.61,1.24)
    # Smooth return over several chord lengths, with more light outboard
    # of the port engines. Subtle changes in polish along panel joins.
    satin=g.ramp(g.noise((.87,5.3,.3),2.),.21,.73,.75,1.23)
    cloud=g.mul(crest,g.fall(dy,1.92),satin,1. if s<0 else .58)
    floor=g.mul(sky,g.add(.55,g.mul(.72,g.fall(dy,4.4))))
    light=g.mul(attr,g.add(cloud,floor),breakup)
    em=g.node('Emission',tint,light)
    g.put(out.inputs[0],g.node('AddShader',tr.outputs[0],em.outputs[0]).outputs[0])
    g.layout()
    coeff=[]
    def wash_at(u,v):
        y=1.75+10.81*v
        x0=base.LE(y)
        # Stay clear of the nacelle cutouts and the trailing edge.
        width=min(8.82,(base.TE(y)-x0)*.80)
        # The forward shoulder sweeps round the mouth of each intake.
        # Ease out of the cutout to avoid a discontinuity on the outer skin.
        ramp=min(1.,max(0.,(y-6.97)/1.66))
        ramp=ramp*ramp*(3.-2.*ramp)
        if y>4.08: width+= (min(width,max(1.22,36.16-x0))-width)*(1.-ramp)
        x=x0+.11+u*width
        fade=min(1.,v*7.,(1.-v)*14.)
        sheen=(.73*math.exp(-((u-.24)/.38)**2)+.35*math.exp(-((u-.122)/.12)**2))
        coeff.append(sheen*fade*min(1.,u*9.,(1.-u)*8.))
        return base.wing(x,s*y,False,-.0027)
    b.grid(m,wash_at,BANK_CROSS,BANK_STEPS,flip=s>0)
    ob=b.make(c,name+'_cloud_on_camber')
    ob.data.attributes.new('HULL_roll','FLOAT','POINT').data.foreach_set('value',coeff)
    ob.visible_diffuse=ob.visible_glossy=ob.visible_transmission=False
    ob.visible_shadow=ob.visible_volume_scatter=False


def lower_wings(c):
    for s,name in SIDES:
        lower_lip(c,s,name)
        wing_root(c,s,name)
        bank_return(c,s,name)


def handle(c,alloy,dull,slot,worn,red):
    """An annular bearing, recessed grip, travel mark, rubbed overhanging tip."""
    x,z=BOSS_X,BOSS_Z
    b=Batch()
    b.disk(x,z,[(.078,.0005,None),(.074,.00135,dull),(.071,.0028,alloy),
                (.063,.003,alloy),(.057,.003,dull),(.054,.001,slot)],slot,44)
    b.disk(x,z,[(.047,.010,None),(.045,.011,worn),(.036,.0115,alloy),
                (.032,.011,dull)],dull,36)
    # A satin recess with a bright polished forward lip.
    u,v=x+.106,z-.037
    b.strip(u,v,.151,.100,.037,[(0.,.0005,None),(.004,.0021,alloy),
            (.008,.002,dull),(.013,.0016,slot)],n=RECESS_CORNERS)
    b.grid(dull,lambda a,f:base.side(u+.13*(a-.5),v+.076*(f-.5),d=.00125),8,7)
    for angle in (.53,2.69,4.31):
        px=x+.064*cos(angle)
        pz=z+.064*sin(angle)
        b.disk(px,pz,[(.0055,.003,None),(.004,.0039,slot)],worn)
    # This run is scored into the enamel by the extension of the folding lever.
    for i,(radius,thickness,t0,t1,mat) in enumerate((
        (.183,.0075,-1.93,-.65,red),(.15,.003,-1.74,-.583,dull),
        (.144,.002,-1.27,-.92,alloy))):
        def scored(a,f):
            t=t0+a*(t1-t0)
            r=radius+thickness*(f-.5)
            return base.side(x+r*cos(t),z+r*sin(t),d=.00114)
        b.grid(mat,scored,34,1,True)
    b.mark(red,(x-.071,z-.17),(x-.041,z-.163),.008)
    b.mark(red,(x-.071,z-.17),(x-.053,z-.192),.008)
    # Raised lip on the upper edge of the lever and the stop at its tip.
    b.mark(worn,(x+.050,z-.007),(x+.129,z-.033),.007,.0256)
    b.mark(dull,(x+.128,z-.033),(x+.121,z-.055),.008,.0259)
    b.make(c,'Entry_spindle')


def seal(c,alloy,dull,slot,gasket):
    b=Batch()
    b.strip(DOOR_X,DOOR_Z,DOOR_W,DOOR_H,DOOR_R,[
        (-.019,.0003,None),(-.013,.0017,dull),(-.011,.0023,alloy),
        (-.009,.0024,dull),(-.005,.0014,gasket),(.006,.0014,slot),
        (.013,.0029,gasket),(.018,.0026,alloy),(.022,.0006,dull)])
    for x,z in DARK_CATCHES:
        # Discontinuities in the packing at three compression points.
        x+=math.copysign(.013,DOOR_X-x)
        b.strip(x,z,.031,.096,.010,[(0,.0029,None),(.002,.005,gasket),
                                     (.006,.0051,slot)])
        b.grid(dull,lambda u,v:base.side(x+(u-.5)*.021,z+(v-.5)*.086,d=.0047),3,6)
    b.make(c,'Rebate')


def heads(c,alloy,dull,slot,rng):
    b=Batch()
    painted=material('Baked heads','white','#BABBB6',.313,.37)
    for side in (-1,1):
        x=DOOR_X+side*.425
        for j in range(HEADS_PER_RUN):
            z=DOOR_Z-.66+j*.111
            r=rng.uniform(.0065,.0073)
            finish=rng.choice((painted,painted,dull,alloy))
            b.disk(x,z,[(1.22*r,.00048,None),(r,.00115,dull),
                        (r*.77,.00157,finish)],finish)
            a=rng.uniform(0,pi)
            d,e=.56*r*cos(a),.56*r*sin(a)
            b.mark(slot,(x-d,z-e),(x+d,z+e),.0014,.00194)
    # Polish at the threshold is confined to the part crossed by the crew.
    for j in range(10):
        x=DOOR_X-.29+j*.063
        b.disk(x,-.614,[(.008,.00034,None),(.006,.00132,dull)],painted)
    b.make(c,'Entry_heads')


def lap_heads(c,rng):
    """Short stretches of filled, painted skin fasteners at service seams.

    Very low contrast. They are flush, so the metal only just shows through
    the enamel around the circumference, particularly on the near frame.
    """
    b=Batch()
    g=Paint(material('EMIT_Capped flush heads','white','#D3D4CD',.273,.15))
    g.put(g.p.inputs['Coat Weight'],.29)
    power=g.key('Cheek fill',[(1,.018),(281,.021),(524,.032),(581,.041),(625,.056)])
    # The caps sit in the same warm reflection as the shoulder. They are
    # independent from the linked Monocoque, so carry just this soft return.
    edge=g.node('Attribute',attribute_name='HULL_fill').outputs['Fac']
    g.reflection((1.,.774,.59,1.),g.mul(edge,power))
    g.layout()
    fill=[]
    for x,z,count,pitch in FRAME_RUNS:
        for i in range(count):
            xc=x+rng.uniform(-.00052,.00052)
            zc=z+i*pitch
            r=rng.uniform(.0043,.0056)
            b.disk(xc,zc,[(r*1.21,.00008,None),(r,.00034,g.m),
                          (r*.74,.00047,g.m)],g.m)
            strength=rng.uniform(.64,.98)
            fill.extend([a*strength for a in (.12,.47,1.08) for _ in range(HEAD_STEPS)])
    # A few of the longitudinal run are just visible under the fill,
    # fading into the undisturbed paint. Their thin annular highlights
    # break up the lap rather than outlining the entire cheek.
    for x,z,count,pitch in LAP_FASTENERS:
        for i in range(count):
            xc=x+i*pitch+rng.uniform(-.00082,.00082)
            zc=z+rng.uniform(-.00044,.00044)
            fade=min(1.,(count-i)*.16) if x<10 else min(1.,(i+1)*.23)
            r=LAP_HEAD_R*rng.uniform(.83,1.05)*(.53+.47*fade)
            b.disk(xc,zc,[(r,.00005,None),(.79*r,.00016,g.m),
                          (.55*r,.00022,g.m)],g.m)
            factor=rng.uniform(.88,1.31)
            fill.extend([a*factor for a in (.29,1.34,.96) for _ in range(HEAD_STEPS)])
    ob=b.make(c,'Shoulder_plugs')
    ob.data.attributes.new('HULL_fill','FLOAT','POINT').data.foreach_set('value',fill)


def window_rims(c):
    # A narrow retainer inside the shared rubber, just high enough to take
    # a fine grey rim at the oblique angle of the port shot.
    b=Batch()
    dull=material('Window packing','gasket','#383138',.544,.13)
    warm=material('Blank rims','steel','#867573',.37,.56)
    metal=material('Glazing rim','alloy','#A6A6A3',.237,.72)
    for i,xc in enumerate(base.WINDOW_X[:PANE_RIMS]):
        trim=warm if i in base.PLUGS else metal
        b.strip(xc,base.BAND_Z,shared.WINDOW_W+.017,shared.WINDOW_H+.017,shared.WINDOW_R+.0085,
                 [(0.,.0091,None),(.0012,.0098,dull),(.0029,.0104,trim),
                  (.0053,.0106,trim),(.0062,.0095,dull),(.0081,.0091,dull)],n=8)
    b.make(c,'Glazing_returns')


def latch_pockets(c,slot,dull,alloy):
    """Dark access recesses on the port cheek. Original bars seat inside."""
    b=Batch()
    g=Paint(material('EMIT_Latch socket','steel','#9C9D99',.345,.54))
    level=g.key('Light under the cheek',[(1,.028),(105,.062),(232,.068),(521,.037),(615,.063)])
    streak=g.ramp(g.noise((2.2,10.,44.),1.8),.23,.74,.61,1.16)
    g.reflection((.87,.792,.726,1.),g.mul(level,streak))
    g.layout()
    baseplate=g.m
    for x,z in LOWER_LATCHES:
        b.strip(x,z,.300,.128,.052,[(0.,.00016,None),(.004,.0013,dull),
                (.009,.0023,alloy),(.016,.0018,slot),(.021,.0014,dull),
                (.046,.0011,baseplate)],step=.012)
        b.grid(baseplate,lambda u,v:base.side(x+(u-.5)*.216,z+(v-.5)*.046,d=.00095),12,6)
        for sign in (-1,1):
            b.disk(x+sign*.107,z,[(.013,.0014,None),(.009,.0028,dull),(.006,.0032,alloy)],alloy)
        b.mark(alloy,(x-.088,z+.019),(x+.092,z+.019),.006,.0022)
        b.mark(slot,(x-.083,z-.023),(x+.083,z-.023),.008,.0023)
    b.make(c,'Access_pockets')
    return baseplate


def install_latches(dull,alloy):
    for i,(x,z) in enumerate(LOWER_LATCHES,1):
        label='.%03d'%i
        surround=air('Latch'+label)
        surround.data.bevel_depth=.004
        surround.data.materials[0]=dull
        for pt in surround.data.splines[0].points:
            pt.co.y=base.side(pt.co.x,pt.co.z,d=-.001).y
        tab=air('Latch.tab'+label)
        tab.location=base.side(x-.08,z,d=.0041)
        tab.scale=(.62,.53,1.)
        tab.data.materials[0]=alloy


def placards(c,red):
    """Small non-lettered safety paint on the two existing tabs."""
    # Keep the red shapes, including the different reflected colour on the
    # hand side. The marks are the rules and panel divisions, without text.
    b=Batch()
    printcoat=Paint(material('EMIT_Dulled print','white','#CDC6B9',.401,.036))
    rise=printcoat.key('Light on transfer',[(1,.022),(168,.032),(375,.019),
                                             (531,.067),(582,.103),(635,.137)])
    worn=printcoat.ramp(printcoat.noise((33.,2.,104.),1.),.28,.74,.45,1.21)
    printcoat.reflection((.96,.825,.776,1.),printcoat.mul(rise,worn,.66))
    printcoat.layout()
    ivory=printcoat.m
    for i,x in enumerate(TAB_X):
        b.mark(ivory,(x-.104,.573),(x+.104,.573),.008,.00215)
        b.mark(ivory,(x-.046,.486),(x-.046,.563),.005,.00212)
        b.mark(ivory,(x-.112,.499),(x-.072,.55),.011,.00212)
        b.mark(ivory,(x-.072,.55),(x-.067,.517),.008,.00212)
        b.mark(ivory,(x-.072,.55),(x-.098,.553),.008,.00212)
        # Thin print rules, broken at the folds of the two transfers.
        for j,length in enumerate(((.123,.106,.120,.056),(.113,.098,.133))[i]):
            z=.553-j*.015
            gap=length*(.55 if (j+i)%2 else .3)
            b.mark(ivory,(x-.022,z),(x-.022+gap,z),.004,.00213)
            b.mark(ivory,(x-.009+gap,z),(x-.022+length,z),.004,.00213)
        b.mark(red,(x-.105,.458),(x+.093,.458),.006)
        if not i:
            b.mark(red,(x-.096,.434),(x+.010,.434),.006)
    b.make(c,'Entry_placards')


def door(c):
    rng=random.Random(SEED)
    # The turned, unpainted lip shares the light on the spindle. These
    # fittings do not receive the long lights linked to the tube itself.
    rim=Paint(material('EMIT_Latch escutcheon','alloy','#ABAFAD',.323,.67))
    roll=rim.node('LayerWeight').outputs['Facing']
    raw=rim.ramp(rim.noise((8.,3.,56.)),.24,.74,.48,1.13)
    soft=rim.key('Worn nickel',[(1,.009),(119,.024),(280,.016),
                                (517,.037),(564,.071),(616,.114)])
    rim.reflection((.916,.877,.799,1.),rim.mul(
        soft,raw,rim.ramp(roll,.11,.89,.52,1.126)))
    rim.layout()
    alloy=rim.m
    dull=material('Dull in the rebate','steel','#777879',.388,.44)
    slot=material('Grip well','dark','#383B3D',.486,.38)
    gasket=material('Packed seal','gasket','#353136',.551,.035)
    turn=Paint(material('EMIT_Handle polish','alloy','#C5C0B5',.177,.79))
    rim=turn.node('LayerWeight').outputs['Facing']
    light=turn.key('Day on handle',[(1,.013),(403,.021),(533,.054),(579,.102),(615,.187)])
    rubbed=turn.ramp(turn.noise((4.,24.,135.),2.),.18,.79,.71,1.13)
    turn.put(turn.p.inputs['Roughness'],turn.ramp(rubbed,.73,1.12,.298,.149))
    # An elongated highlight across the flattened hand grip. Its crown
    # reflects the bank and its lower edge looks into brown shadow.
    geo=turn.node('NewGeometry')
    ray=turn.vec('REFLECT',turn.scale(geo.outputs['Incoming'],-1.),geo.outputs['Normal'])
    el=turn.node('SeparateXYZ',ray).outputs[2]
    ridge=turn.fall(turn.add(el,DIP),.265)
    warm=turn.mix(turn.ramp(el,-.43,.23),(.719,.486,.32,1.),(.615,.798,.98,1.))
    base_light=turn.mul(light,rubbed,turn.ramp(rim,0.,.88,.44,1.33))
    bright=turn.mul(light,rubbed,ridge,2.18)
    turn.reflection(turn.vec('ADD',turn.scale(warm,base_light),
                    turn.scale((.98,.875,.73),bright)),1.)
    turn.layout()
    worn=turn.m
    red=material('Rescue marks','red','#A43632',.404,.06)
    placard=Paint(material('EMIT_Entry red','red','#A12C2D',.351,.057))
    placard.put(placard.p.inputs['Coat Weight'],.16)
    placard.reflection(shared._linear('#AC3A2E'),placard.mul(
        .735,placard.key('Reflected sunset',BAND_LIGHT)))
    placard.layout()
    seal(c,alloy,dull,slot,gasket)
    handle(c,alloy,dull,slot,worn,red)
    heads(c,alloy,dull,slot,rng)
    lap_heads(c,rng)
    latch_metal=latch_pockets(c,slot,dull,alloy)
    placards(c,red)
    return alloy,dull,gasket,worn,placard.m,latch_metal


def install_door(alloy,dull,gasket,worn,red,latch_metal):
    # Retain the shared parts, bedding the rubber and the milled rim into
    # the shell. Set-back varies because the door wraps up onto the crown.
    for name,r,d,mat in [('Entry',.0085,-.0033,gasket),('Entry.lip',.0031,-.00045,alloy)]:
        ob=air(name)
        ob.data.materials[0]=mat
        ob.data.bevel_depth=r
        for p in ob.data.splines[0].points:
            x,y,z,w=p.co
            p.co.y=base.side(x,z,d=d).y
    for name in ('Entry.tab','Entry.tab.001'):
        ob=air(name)
        ob.data.materials[0]=red
        for p in ob.data.vertices:
            x,y,z=p.co
            p.co.y=base.side(x,z,d=.00137).y
        ob.data.update()
    install_latches(dull,latch_metal)
    lever=air('Entry.handle')
    lever.data.materials[0]=worn
    lever.location=base.side(DOOR_X-.047,DOOR_Z,d=.014)
    lever.scale=(.912,.63,1.)
    boss=air('Entry.boss')
    boss.data.materials[0]=dull
    boss.location=base.side(BOSS_X,BOSS_Z,d=-.007)
    tx=base.side(BOSS_X+.01,BOSS_Z)-base.side(BOSS_X-.01,BOSS_Z)
    tz=base.side(BOSS_X,BOSS_Z+.01)-base.side(BOSS_X,BOSS_Z-.01)
    boss.rotation_euler=tx.cross(tz).to_track_quat('Z','Y').to_euler()
    boss.scale=(.938,.938,.579)
    for ob in (lever,boss):
        mod=ob.modifiers.new('HULL_turn','BEVEL')
        mod.width=.0032
        mod.segments=3
        mod.limit_method='ANGLE'
        mod.harden_normals=True


def title_finish():
    ink=Paint(material('EMIT_Sloped lettering','ink'))
    ink.put(ink.p.inputs['Coat Weight'],.29)
    ink.put(ink.p.inputs['Coat Roughness'],.146)
    ink.put(ink.p.inputs['Roughness'],ink.ramp(
         ink.noise((10.,9.,31.),3.),.19,.73,.274,.391))
    # The lower strokes catch a little of the high blue shoulder. Keep
    # the top of the C in the dark, where the skin looks into high air.
    height=ink.ramp(ink.z,.45,.661,1.36,.58)
    angle=ink.ramp(ink.x,FRONT,11.,.82,1.42)
    haze=ink.key('Lacquer haze',[(1,.001),(220,.0018),(415,.0017),(534,.008),(615,.015)])
    geo=ink.node('NewGeometry')
    reflected=ink.vec('REFLECT',ink.scale(geo.outputs['Incoming'],-1.),geo.outputs['Normal'])
    el=ink.node('SeparateXYZ',reflected).outputs[2]
    sky=shoulder_sky(ink,el,stepped_lap(ink))
    rot=ink.ramp(ink.noise((3.8,5.,12.4),1.7),.26,.73,.885,1.074)
    ink.reflection((.684,.795,.93,1.),ink.mul(rot,
                   ink.add(ink.mul(height,angle,haze),ink.mul(.725,sky))))
    ink.layout()
    return ink.m


def settle_title(mat):
    """Conform the original outlined shapes to the film of paint.

    At 73 mm the little steps at the two ends of the C resolve. Dress just
    the terminals of the shared hand-drawn serif using its own design units.
    """
    ob=air('Concorde')
    me=ob.data
    ob.data.materials[0]=mat
    for vertex in me.vertices:
        x,y,z=vertex.co
        vertex.co.y=base.side(x,z,d=TITLE_PLANE).y

    def point(x,y):
        return base.side(8.102+(x+.238*y)*2.8/6.085,.455+.226*y,d=TITLE_PLANE)
    if len(me.polygons)==499 and len(me.vertices)==499*4:
        def tune(i,p,q,r,t):
            for j,xy in enumerate((p,q,r,t)):
                me.vertices[4*i+j].co=point(*xy)
        # Draw a continuous serif across the original 56 cells. Avoid the
        # long diagonal triangles that can sink into the curved cheek.
        def cubic(t,a,b,c,d):
            return tuple((1-t)**3*w+3*(1-t)**2*t*x+3*(1-t)*t*t*y+t**3*z
                         for w,x,y,z in zip(a,b,c,d))
        ends=[]
        for j in range(50):
            a=.968+(tau-.266-.968)*j/49
            fade=max(0.,(j-37)/12)**1.55
            outer=(.47+(.465-.056*fade)*cos(a),.49+.50*sin(a))
            inner=(.47+(.329+.059*fade)*cos(a)+.017*sin(a)*(1.-fade),
                   .49+(.461+.026*fade)*sin(a))
            ends.append((outer,inner))
        a,b=ends[0]
        nib=[(cubic(j/7,(.972,1.056),(.83,.899),(.79,.893),a),
              cubic(j/7,(.838,.664),(.802,.766),(.758,.811),b))
              for j in range(7)]
        path=nib+ends
        for i,((a,b),(c,d)) in enumerate(zip(path,path[1:])):
            tune(i,a,c,d,b)
        # Fair the arch into the main stroke of the lower-case n and r.
        for start,xc,yc,w,h,angle,wt in ((124,2.067,.426,.246,.238,-.056,.111),
                                       (313,4.282,.436,.20,.23,.454,.095)):
            prev=None
            for j in range(55):
                a=angle+(pi+.055-angle)*j/54
                k=1-.63*max(0.,(j-39)/15)
                # The arch joins the upper stem tangentially.
                join=.035*math.exp(-((a-2.51)/.39)**2)
                outer=(xc+w*cos(a)-join,yc+h*sin(a))
                inner=(xc+(w-wt*k)*cos(a)+.017*sin(a)-join*.37,yc+(h-.039)*sin(a))
                if prev: tune(start+j-1,prev[0],outer,inner,prev[1])
                prev=(outer,inner)
        # Square off the high stems with a fine overhanging serif.
        # The old triangular spur left a hairline gap against the arch.
        for ix,xc,y0,y1 in ((121,1.806,.570,.660),(310,4.066,.55,.654),
                            (441,5.134,.915,1.0)):
            w=.051 if ix==441 else .055
            pairs=[((xc-w,y0),(xc+w,y0)),
                   ((xc-.068,y1-.052),(xc+w,y1-.052)),
                   ((xc-.128,y1-.048),(xc+w,y1-.048)),
                   ((xc-.128,y1-.013),(xc+w,y1-.008))]
            for i,((a,b),(c,d)) in enumerate(zip(pairs,pairs[1:])):
                tune(ix+i,a,b,d,c)
        # Ease the lower terminal of the c into a tapered brush lift.
        for i in range(46,54):
            def cell(j):
                a=.534+(tau-.588-.534)*j/54
                fade=((j-46)/8)**1.4
                return ((2.824+.331*cos(a),.323+.336*sin(a)),
                        (2.824+(.219+.073*fade)*cos(a)+.017*sin(a)*(1.-fade),
                         .323+(.297+.015*fade)*sin(a)))
            a,b=cell(i)
            c,d=cell(i+1)
            tune(187+i,a,c,d,b)
        # The first cell on the point is unusually tall and needs an
        # extra three-tenths of a millimetre to clear the convex enamel.
        for v in list(me.vertices)[:12]: v.co.y-=.00034
        # Join the round ink terminals to the last few degrees of the
        # arch on the c and r. Their flat-topped join faces down the cheek.
        for first,end,cx,cy,rx,ry in ((187,241,3.065,.520,.065,.058),
                                      (313,367,4.429,.567,.061,.065)):
            def read(i):
                x,_,z=me.vertices[i].co
                v=(z-.455)/.226
                return ((x-8.102)*6.085/2.8-.238*v,v)
            n=8 if first==187 else 11
            ao,ai=(read(4*(first+n)+j) for j in (0,3))
            def curl(t):
                a=cubic(t,(cx+rx,cy),(cx+rx,cy+.066),
                         (ao[0]+.052,ao[1]-.016),ao)
                b=cubic(t,(cx-rx,cy),(cx-rx,cy+.033),
                         (ai[0]+.059,ai[1]-.029),ai)
                return a,b
            for i in range(n):
                a,b=curl(i/n)
                c,d=curl((i+1)/n)
                tune(first+i,a,c,d,b)
            for i in range(4):
                def rim(j,k):
                    t=j*1.549/4
                    return cx+k*rx*cos(t),cy-ry*sin(t)
                tune(end+i,rim(i,-1),rim(i+1,-1),rim(i+1,1),rim(i,1))
        # The lower slab serifs on the prototype have a short flat face.
        for start,xc,w,h in ((110,1.806,.054,.051),(178,2.258,.057,.059),
                             (299,4.066,.055,.046),(425,5.134,.051,.059)):
            foot=[(.142,0.),(.142,.038),(w,h)]
            for i,((a,b),(d,e)) in enumerate(zip(foot,foot[1:])):
                tune(start+i,(xc-a,b),(xc+a,b),(xc+d,e),(xc-d,e))
        # Close a pinhole between two strokes at the foot of the d.
        for i in range(425*4,444*4):
            vertex=me.vertices[i]
            x,z=vertex.co.x,vertex.co.z
            v=(z-.455)/.226
            u=(x-8.102)*6.085/2.8-.238*v
            if u<5.134 and .018<v<.112:
                vertex.co=point(u-.027,v)
    me.update()
    # The original quads are disjoint at the perimeter of each pen stroke.
    # Let the name pick up the same normal field as the underlying loft.
    normals=[]
    for v in me.vertices:
        x,_,z=v.co
        dx=base.side(x+.005,z)-base.side(x-.005,z)
        dz=base.side(x,z+.005)-base.side(x,z-.005)
        normals.append(dx.cross(dz).normalized())
    me.normals_split_custom_set_from_vertices(normals)


def plate(b,mat,at,x,y,w,h,r,t,d=.002,n=5):
    """Closed contour in a local tangent chart (x, span or girth)."""
    outer=shared._perimeter(x,y,w,h,r,n)
    inner=shared._perimeter(x,y,w-2*t,h-2*t,r-t,n)
    a=len(b.v)
    for ring in (outer,inner):
        b.v.extend(at(u,v,d) for u,v in ring)
    # The lower surfaces face outward along local -Z.
    m=len(outer)
    for i in range(m):
        j=(i+1)%m
        b.face((a+i,a+m+i,a+m+j,a+j),mat)


def button(b,mat,at,x,y,r,d):
    a=len(b.v)
    b.v.extend(at(x+r*cos(-j*tau/12),y+r*sin(-j*tau/12),d) for j in range(12))
    b.face(tuple(range(a,a+12)),mat)


def inlay(b,mat,at,x,y,w,h,d=.002):
    b.grid(mat,lambda u,v:at(x+w*(u-.5),y+h*(v-.5),d),
           math.ceil(w/.102),math.ceil(h/.067),True)


def passing_bank(g):
    """Short return on rubbed fasteners at the same stations as the main roll."""
    center=g.key('Light on cover',KEEL_X)
    strength=g.key('Cover return',KEEL_ENERGY)
    return g.mul(g.fall(g.diff(g.x,center),3.68),strength)


def belly_doors(c):
    """Narrow returns and dogged fasteners inside the three shared dark seals."""
    b=Batch()
    line=material('Door rebate','steel','#686D70',.49,.38)
    levers=Paint(material('EMIT_Release levers','alloy','#B5AEA4',.381,.64))
    airlight=levers.key('Under the nose',[(1,.011),(415,.028),(446,.041),
                                          (508,.059),(582,.084)])
    roll=levers.ramp(levers.y,-1.,.7,.72,1.22)
    catches=levers.mul(passing_bank(levers),levers.ramp(
            levers.noise((5.,13.,.8),1.7),.27,.74,.31,1.02))
    levers.reflection((.86,.818,.716,1.),levers.mul(levers.add(airlight,catches),roll))
    levers.layout()
    worn=levers.m
    seam=material('Cover bedding','seam','#9C9990',.514,.18)
    # The linked tube strips miss all the dark frames. Recover only a
    # little sky on the textured rubber and leave the thin steel line.
    rubber=Paint(material('EMIT_Flush packing','gasket','#595658',.56,.07))
    grain=rubber.ramp(rubber.noise((4.1,5.6,2.)),.24,.76,.38,1.18)
    return_light=rubber.key('Compressed lip',[(1,.002),(416,.017),(524,.025)])
    t=rubber.node('Attribute',attribute_name='HULL_compression').outputs['Fac']
    edge=rubber.fall(rubber.diff(t,.861),.205)
    facing=rubber.ramp(rubber.y,-.63,.58,.48,1.27)
    sheen=rubber.mul(rubber.add(.018,rubber.mul(.16,passing_bank(rubber))),
                     edge,facing)
    light=rubber.add(rubber.mul(return_light,grain),sheen)
    rubber.reflection((.943,.76,.678,1.),light)
    rubber.layout()
    rng=random.Random(SEED+5)
    def at(x,q,d):
        # Here positive q runs to starboard, reversing the shared chart.
        w,k,h=shared._hermite(shared._BODY,x)
        a=pi-q/(base.TUBE_D/2)
        return x,(w+d)*sin(a),(k+h)*.5+((h-k)*.5+d)*cos(a)
    for x,y,w,h,t in ACCESS:
        # The long edges sit just outside the dog levers.
        # No geometry through the centre of the access cover.
        for j in (-1,1):
            for i in (-1,1):
                button(b,rng.choice((worn,line)),at,x+i*(w*.5-.112),y+j*(h*.5-.115),.026,.0042)
            inlay(b,seam,at,x,y+j*.117,.201,.068,.0041)
            inlay(b,worn,at,x-.013,y+j*.117,.156,.045,.0047)
            button(b,line,at,x+.048,y+j*.117,.014,.0055)
            for u in (-.278,0.,.278):
                button(b,seam,at,x+u,y+j*(h*.5-.049),.020,.0038)
            inlay(b,line,at,x+j*(w*.5-.054),y,.028,h*.556,.0039)
            inlay(b,seam,at,x+j*(w*.5-.045),y-.012,.014,h*.28,.0042)
    b.make(c,'Keel_dogs',False)
    return rubber.m


def inlet_hardware(b,yc,mats,rng):
    """Compressed-air doors closed and flush with the intake in cruise."""
    black,grey,edge,alloy,paint=mats
    # Three lower slopes on each duct. Reuse the stations of the shared
    # extruded section. The fore strip faces down, aft of the steel inlet.
    def floor(x,y,d):
        if x<=37.255: z=-2.239-(x-36.54)*.061/.715
        else: z=-2.300+(x-37.255)*.030/2.295
        return (x,yc+y,z-d)
    def flap(x,y,d):
        return (x,yc+y,-2.346+(x-38.399)*.013/1.077-d)
    inlay(b,edge,floor,36.616,0.,.097,1.307,.0045)
    inlay(b,grey,floor,36.738,0.,.032,1.24)
    for step in (-1,1):
        # Two low latches in the skin, contact darkening at each end.
        inlay(b,grey,floor,37.711,step*.593,1.051,.021)
        inlay(b,black,floor,38.217,step*.373,.049,.328)
        plate(b,edge,floor,37.794,step*.439,.247,.143,.052,.021)
        button(b,grey,floor,37.793,step*.439,.033,.0035)
        inlay(b,paint,flap,38.953,step*.464,.852,.087)
        inlay(b,edge,flap,39.321,step*.33,.060,.179,.003)
        for i in range(4):
            button(b,rng.choice((grey,grey,alloy)),flap,38.52+i*.221,step*.493,.015,.004)
        inlay(b,grey,flap,38.881,step*.427,.881,.018,.003)
    # Dark throat along the forward closure, graded by its narrow alloy edge.
    inlay(b,grey,flap,38.433,0.,.042,1.076)
    inlay(b,edge,flap,38.422,.044,.017,.914,.0034)
    plate(b,grey,flap,38.924,0.,.221,.143,.046,.016)


def intake_fence(b,sign,mats,rng):
    """Visible outboard face of the intake in the broadside view.

    Follow the folded bottom edge in look_intakes_and_gear. The small dark
    rectangle just ahead of the hot metal carries no legible lettering.
    """
    dark,grey,edge,alloy,paint=mats
    def side(x,z,d):
        return x,sign*(COWL_WALL+d),z
    x,z=VENT_X,VENT_Z
    first=len(b.f)
    plate(b,grey,side,x,z,.524,.376,.042,.028,.0017)
    inlay(b,dark,side,x,z,.475,.328,.0015)
    # Two narrow raised louvres catch a little of the sky.
    for k in (-1,1):
        inlay(b,grey,side,x,z+k*.091,.416,.033,.0039)
        inlay(b,alloy,side,x,z+k*.091+.011,.374,.013,.0053)
        for u in (-1,1):
            button(b,alloy,side,x+u*.239,z+k*.166,.015,.0031)
    # Side seams following the three portions of the lower slope.
    for xc,bottom in WALL_SEAMS:
        h=-1.093-bottom
        inlay(b,grey,side,xc,bottom+h*.5,.009,h,.0014)
        for j in range(7):
            button(b,rng.choice((grey,paint,paint)),side,xc-.039,bottom+.055+j*.142,.012,.0017)
    inlay(b,grey,side,37.739,-1.097,3.497,.014,.0013)
    for j in range(5):
        inlay(b,grey,side,39.229,-1.901-.048*j,.19,.016,.0017)
    # The plate helper faces the bottom of the keel by default. Its
    # x,z chart here puts the outer port wall on the reverse side.
    if sign<0:
        for i in range(first,len(b.f)): b.f[i]=b.f[i][::-1]
    # Subtle light on the rolled corner. The folded strip terminates at
    # the matching tip of the steel cheek. Keep clear of the wing cutout.
    for p,q in (((36.629,-2.239),(37.45,-2.302)),
                ((37.45,-2.302),(39.514,-2.271))):
        def corner(u,v):
            x,z=(a+u*(b-a) for a,b in zip(p,q))
            a=(1.-v)*1.47
            return x,sign*(COWL_WALL+.0008+.0048*cos(a)),z+.039-.040*sin(a)
        b.grid(alloy,corner,15,5,flip=sign>0)
    # The lip wraps around the outside of the black compression ramp.
    def inlet(u,v):
        x=35.148+u*1.381
        z=-1.079-(x-35.032)*1.165/1.495
        return x,sign*(COWL_WALL+.0024+.0013*sin(pi*v)),z+.051*v
    b.grid(grey,inlet,20,4,flip=sign>0)
    def bevel(u,v):
        x,y,z=inlet(u,v*.229)
        return x,y+sign*.0011,z
    b.grid(edge,bevel,22,1,flip=sign>0)


def exhaust_hardware(b,yc,mats,rng):
    """Detail on the flat portion of the paired hot-section access doors."""
    dark,grey,edge,alloy,paint=mats
    def skin(x,y,d):
        for (xa,a),(xb,h) in zip(LOWER_POD,LOWER_POD[1:]):
            if xa<=x<=xb:
                return (x,yc+y,a+(h-a)*(x-xa)/(xb-xa)-d)
        raise ValueError(x)
    for j,(xa,xb) in enumerate(TITANIUM_RUNS):
        # Slotted latches and discoloured overlap on each service joint.
        mid=(xa+xb)*.5
        for k in (-1,1):
            inlay(b,grey,skin,mid,k*.462,xb-xa-.054,.025,.0025)
            for x in (xa+.095,xb-.095):
                inlay(b,rng.choice((grey,grey,alloy)),skin,x,k*.32,.068,.102,.003)
                button(b,dark,skin,x,k*.32,.021,.0038)
        inlay(b,alloy if j==1 else grey,skin,xa+.021,0.,.032,.952,.0024)
        if j==2: continue
        # Vented panel, four close slits underneath the reinforced span.
        offset=.116 if j==1 else -.119
        plate(b,grey,skin,mid,offset,.474,.357,.066,.018)
        for i in range(4):
            inlay(b,dark,skin,mid+(i-1.5)*.086,offset,.053,.266,.003)
            inlay(b,alloy,skin,mid+(i-1.5)*.086+.026,offset,.012,.231,.0035)
    zc=-1.494-.032*(abs(yc)-base.PODS[0])
    def frame(x,y,d): return (x,yc+y,zc-.7725-d)
    for side in (-1,1):
        inlay(b,alloy,frame,45.532,side*.619,1.531,.043)
        for x in (44.834,45.177,46.205):
            button(b,grey,frame,x,side*.618,.024,.003)
        inlay(b,grey,frame,45.285,side*.305,.045,.492,.005)
    # Narrow band of the lower rim turned away from the hot metal.
    # Keep the nozzle leaves and the grille gaps visible.
    for i in range(-2,3):
        a=-pi/2+i*pi/10
        def petal(u,v):
            t=a+(v-.5)*.242
            x=47.51+u*.107
            r=.617-.024*(x-47.51)/.113+.0015
            return (x,yc+r*cos(t),zc+r*sin(t))
        b.grid(rng.choice((grey,alloy,grey)),petal,1,4,True)


def engines(c):
    # Restrict the extra lower catches to the polished edges of the steel lip.
    # Use the port/starboard order of the reflection.
    dark=material('Access slots','dark','#272831',.64,.18)
    grey=material('Burnished frame','steel','#919395',.351,.62)
    paint=material('Intake land','white','#CCCECA',.32,.04)
    for sign,name in SIDES:
        rng=random.Random(SEED+8*sign)
        edge=Paint(material('EMIT_'+name+' scoops','alloy','#AEAFAE',.237,.76))
        alloy=Paint(material('EMIT_'+name+' cowls','steel','#857D75',.369,.56))
        for g,weight in ((edge,1.),(alloy,.44)):
            v=g.key('Lower sky',[(h+(FIRST['starboard']-FIRST['port'] if sign>0 else 0),p)
                                   for h,p in DUCT_POWER])
            rich=g.ramp(g.noise((1.68,3.1,2.5),3.),.16,.74,.38,1.21)
            g.reflection((.99,.792,.575,1.) if sign<0 else (.527,.733,.987,1.),
                         g.mul(weight,rich,v))
            g.layout()
        b=Batch()
        mats=(dark,grey,edge.m,alloy.m,paint)
        for y in base.PODS:
            inlet_hardware(b,y*sign,mats,rng)
            exhaust_hardware(b,y*sign,mats,rng)
        intake_fence(b,sign,mats,rng)
        b.make(c,name+'_ducts',False)


def service(c):
    # Faint residues behind three inspection points. Use graded optical
    # density, so the original linked reflection transmits right through.
    b=Batch()
    m=bpy.data.materials.new('HULL_Keel traces')
    m.use_nodes=True
    m.cycles.emission_sampling='NONE'
    g=Paint(m)
    g.t.nodes.remove(g.p)
    out=next(n for n in g.t.nodes if n.type=='OUTPUT_MATERIAL')
    depth=g.node('Attribute',attribute_name='HULL_oxide').outputs['Fac']
    rgb=g.mix(depth,(1.,1.,1.,1.),(.61,.59,.54,1.))
    tr=g.node('BsdfTransparent',rgb)
    g.put(out.inputs[0],tr.outputs[0])
    g.layout()
    ox=[]
    for x,q,run,w in TRAILS:
        def trail(u,v):
            xi=x+run*u
            r,k,h=shared._hermite(shared._BODY,xi)
            t=2*v-1
            a=pi+(q+t*w*(.86-.27*u)+.003*sin(5.*u))/1.44
            ox.append(min(1.,u*15.)*(1.-u)**1.51*math.exp(-4.6*t*t))
            return (xi,(r+.0011)*sin(a),.5*(k+h)+(.5*(h-k)+.0011)*cos(a))
        b.grid(m,trail,TRAIL_STEPS,TRAIL_WIDTH)
    ob=b.make(c,'Aft_wash')
    ob.data.attributes.new('HULL_oxide','FLOAT','POINT').data.foreach_set('value',ox)
    ob.visible_shadow=ob.visible_glossy=ob.visible_diffuse=False


def build():
    c=bpy.data.collections.new('HULL')
    bpy.context.scene.collection.children.link(c)
    lower_wings(c)
    service(c)
    engines(c)
    rubber=belly_doors(c)
    hardware=door(c)
    window_rims(c)
    title=title_finish()
    enamel,red,pane=body(),stripe(),panes()
    pods=pod_metal()
    # Finish the existing assemblies only after new parts and nodes succeed.
    cover_chart()
    air('Monocoque').data.materials[0]=enamel
    air('Keel.gasket').data.materials[0]=rubber
    for suffix in ('','.001'):
        air('Cheatline'+suffix).data.materials[0]=red
        air('Windows'+suffix).data.materials[0]=pane
        air('Windows'+suffix).data.materials[1]=red
        pane_set(PORT if not suffix else STARBOARD,suffix)
    for _,name in SIDES:
        slot=air(name+'.OlympusPair').data.materials
        for key,m in pods: slot[slot.find(base.JET+'.'+key)]=m
    install_door(*hardware)
    settle_title(title)
