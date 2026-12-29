"""Flight 376, E / NEEDLE.  Work in the fixed airframe of the cruise prototype.
The light cue is a set of narrow lobes on actual fittings and curved skin.
E_001 lights, control surfaces and flex rig belong to base and TIP.

CATCHES controls glint timing, colour and strength. Each fitting projects
its own footprint in metres, then Finish.pickup narrows and keys it. The
separate low-intensity Finish.scatter response is only the sky in glossy
paint. It stays visible past contact. All times refer to the base clock.
"""
from math import pi, tau, sin, cos, sqrt
from random import Random
import bpy
import base
import shared

PREFIX = 'NEEDLE_'
SEED = 376
N_TURN = 56
VENT = (39.035,-1.752)
N_PETALS = 20
LATCHES = ((7.63,-.82),(9.57,-.94),(10.70,-.863),(11.47,-.972),(46.7,.46))
HORIZON_DIP = sqrt(1.-(base.R/(base.R+base.ALT))**2)-.018
PANES = (('HighLight','Shield'),('SlidingLight','Pilot'),('AftLight','Rear'))
LIDS = ((12,3.47,.227),(15,5.07,.318),(18,6.76,.196),(22,8.43,.388))
REPAIRS = ((31.73,35.9,2.48,3.95),(40.05,43.28,6.23,7.95))
COWL_EDGES = (
    ((36.552,-2.230),(37.45,-2.302),(38.936,-2.279)),
    ((39.522,-2.266),(39.525,-1.173)),
    ((35.032,-1.08),(36.527,-2.245)),
    ((35.144,-1.073),(36.625,-2.245)),
)
PROBE_Z = -.911
# Local station, scene-linear peak, warm tint, proportion left on the
# frame immediately before each cutoff. The visor is the lower lip of
# the high pane. Crown is the first polished hatch behind the IAP glass.
CATCHES = {
    'Tail':     (56.070,  5.31, (1., .746, .433), .49),
    'Crown':    (39.130,  6.46, (1., .801, .514), .48),
    'Shoulder': (21.625,  3.65, (1., .774, .475), .41),
    'Visor':    ( 5.768,  6.85, (1., .697, .349), .45),
    'Probe':    ( 0.000, 9.20, (1., .728, .352), .58),
}
CONTRACTION = dict(Tail=.77,Crown=.77,Shoulder=1.27,Visor=.75,Probe=1.83)


def anchor(name):
    return bpy.data.objects[base.JET+'.'+name]


def surface(name, verts, faces, material, samples=None, smooth=True):
    """samples are signed lobe coordinates carried on a machined surface."""
    mesh = bpy.data.meshes.new(PREFIX+name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    mesh.materials.append(material)
    if smooth:
        mesh.polygons.foreach_set('use_smooth', [True]*len(faces))
    if samples is not None:
        a = mesh.attributes.new(PREFIX+'Roll', 'FLOAT_VECTOR', 'POINT')
        a.data.foreach_set('vector', [k for xyz in samples for k in xyz])
    obj = bpy.data.objects.new(PREFIX+name, mesh)
    bpy.data.collections['NEEDLE'].objects.link(obj)
    obj.parent = base.jet()
    return obj


class Finish(shared._Graph):
    """Node helpers for isolated copies. Object coordinates follow the jet."""
    def __init__(self, source, name, *, emit=False):
        self.mat = bpy.data.materials[base.JET+'.'+source].copy()
        self.mat.name = PREFIX+('EMIT_' if emit else '')+name
        self.tree = self.mat.node_tree
        self.heights = {}
        self.p = self.tree.nodes['Principled BSDF']
        co = self.node('TexCoord',0,'Aircraft metres')
        co.object = base.jet()
        self.pos = co.outputs['Object']
        self.x, self.y, self.z = self.split(self.pos, 1)

    def split(self, vector, col=1):
        n = self.node('SeparateXYZ',col)
        self.bind(n, [(0,vector)])
        return tuple(n.outputs[:3])

    def set(self, **kwargs):
        for name,value in kwargs.items():
            s = self.p.inputs[name.replace('_',' ')]
            if isinstance(value,bpy.types.NodeSocket):
                self.tree.links.new(value,s)
            else:
                # Copied enamels and alloys can have a linked roughness map.
                # Unplug it before assigning a single value.
                for link in list(s.links):
                    self.tree.links.remove(link)
                s.default_value = value
        return self.mat

    def use(self, obj, slot=0):
        anchor(obj).data.materials[slot] = self.mat
        return self.mat

    def noise(self, scale, detail=2., col=2, rough=.51):
        v = self.vec('MULTIPLY',self.pos,scale,col)
        return self.bind(self.node('TexNoise',col+1),[(0,v),('Scale',1.),
                  ('Detail',detail),('Roughness',rough)])

    def remap(self, x, a,b, lo=0.,hi=1.,col=4, smooth=True):
        n = self.node('MapRange',col)
        n.interpolation_type = 'SMOOTHSTEP' if smooth else 'LINEAR'
        return self.bind(n, [(0,x),(1,a),(2,b),(3,lo),(4,hi)])

    def mix(self, a,b,f,col=5):
        return self.bind(self.node('MixRGB',col),[(0,f),(1,a),(2,b)])

    def add(self,a,b,col=6): return self.math('ADD',a,b,col)
    def sub(self,a,b,col=3): return self.math('SUBTRACT',a,b,col)
    def mul(self,a,b,col=6): return self.math('MULTIPLY',a,b,col)
    def sq(self,a,col=7): return self.mul(a,a,col)
    def abs(self,a,col=3): return self.math('ABSOLUTE',a,0.,col)

    def bell(self, radius_sq, col=8):
        return self.math('EXPONENT',self.mul(radius_sq,-1.,col),0.,col+1)

    def roll(self):
        attr = self.node('Attribute',0)
        attr.attribute_name = PREFIX+'Roll'
        return self.split(attr.outputs['Vector'])

    def pickup(self, name, u, v, gain=1., shift=.13):
        """Thin central glint plus a soft surrounding lobe. u runs aft and
        v across a curved section in local spot radii. All motion is keyed.
        """
        station, peak, tint, last = CATCHES[name]
        lead = round(station * base.FPS / base.OVERTAKE)
        def left(t):
            return -(t*base.FPS+lead)
        def power(t):
            d = left(t)
            if d <= 0: return 0.
            return peak * base.lerp(((0.,0.),(1.,last),(3.,.629),(10.,.678),
                   (35.,.78),(96.,.94),(180.,1.)),d)
        def centre(t):
            if name=='Shoulder':
                # A span of good polish on the RR58. The high point drifts
                # toward the bow, then contracts into one last short thread.
                return base.lerp(((0.,-.32),(4.,-.19),(16.,.43),
                                  (42.,.89),(103.,1.27),(176.,1.61)),left(t))
            return shift * base.lerp(((0.,-.61),(12.,-.52),(94.,-.13),(180.,.76)),left(t))
        def taper(t):
            # The shrinking arc is long and narrow. Its area falls faster
            # than the colour at the centre, especially on the turned probe.
            rate = CONTRACTION[name]
            d = left(t)
            return 1.+rate*base.lerp(((1.,.981),(2.,.735),(5.,.402),
                        (12.,.236),(28.,.108),(80.,.024),(164.,0.)),d)
        intensity = self.value('Last light on '+name,0.,9)
        centre_x = self.value('Travel on '+name,0.,4)
        axial = self.value('Contraction of '+name,1.,4)
        base.animate(axial,'default_value',taper,step=1)
        base.animate(intensity,'default_value',power,step=1)
        base.animate(centre_x,'default_value',centre,step=1)
        u = self.mul(self.sub(u,centre_x,5),axial,6)
        v = self.mul(v,self.add(.845,self.mul(axial,.155,5),6),7)
        d = self.add(self.sq(u,6),self.sq(v,6),7)
        core = self.bell(d,8)
        edge = self.bell(self.mul(d,.20,8),9)
        profile = self.add(self.mul(core,.932,10),self.mul(edge,.068,11),12)
        if name=='Shoulder':
            # An elongated, much fainter tail in the direction of polish
            # follows the moving core. Both vanish with the direct source.
            along = self.sq(self.mul(self.add(u,.47,8),.252,9),10)
            across = self.sq(self.mul(v,.314,9),10)
            base_lobe = self.bell(self.add(along,across,11),12)
            profile = self.add(profile,self.mul(base_lobe,.057,13),14)
        rays = self.node('LightPath',11)
        display = self.add(rays.outputs['Is Camera Ray'],rays.outputs['Is Glossy Ray'],12)
        self.mat.cycles.emission_sampling = 'NONE'
        colour = (*tint,1.)
        if name=='Probe':
            bronze = self.remap(axial,1.35,2.42,0.,1.,7)
            colour = self.mix(colour,(1.,.40,.125,1.),bronze,8)
        self.set(Emission_Color=colour,
                 Emission_Strength=self.mul(self.mul(display,intensity,13),
                                          self.mul(profile,gain,13),14))


    def distance(self, coord, centre, inv_radius, col=3):
        diff = self.vec('SUBTRACT',coord,centre,col)
        d = self.vec('MULTIPLY',diff,inv_radius,col+1)
        return self.vec('LENGTH',d,None,col+2)

    def band(self,s,lo,hi,feather,col=4):
        centre = .5*(lo+hi)
        radius = .5*(hi-lo)
        return self.remap(self.abs(self.sub(s,centre,col),col+1),
                          radius-feather,radius+feather,1.,0.,col+2)

    def wave(self, pitch, origin, col=2):
        v = self.mul(self.sub(self.x,origin,col),tau/pitch,col+1)
        return self.math('COSINE',v,0.,col+2)

    def scatter(self, strength, color):
        """Faint aperture-averaged rim response. Keep separate from the
        hot specular pickup so it survives contact with no direct light.
        """
        self.mat.cycles.emission_sampling = 'NONE'
        path = self.node('LightPath',13)
        rays = self.add(path.outputs['Is Camera Ray'],path.outputs['Is Glossy Ray'],14)
        out = self.node('Emission',16,'Horizon in the lacquer')
        self.bind(out,[(0,color),(1,self.mul(rays,strength,15))])
        add = self.node('AddShader',21)
        self.bind(add, [(0,self.p.outputs[0]),(1,out.outputs[0])])
        dest = self.tree.nodes['Material Output']
        self.tree.links.new(add.outputs[0],dest.inputs[0])

    def up(self):
        surf = self.node('NewGeometry',0)
        n, i = surf.outputs['Normal'], surf.outputs['Incoming']
        normal_z = self.split(n)[2]
        eye_z = self.split(i)[2]
        cosine = self.vec('DOT_PRODUCT',n,i,2)
        z = self.sub(self.mul(self.mul(normal_z,2.,2),cosine,3),eye_z,4)
        return normal_z,cosine,z

    def twilight(self, low, high, col=5):
        val = self.value('Sky wash',low,col)
        base.animate(val,'default_value',lambda t:base.lerp(
            ((-7.,high),(-3.4,.57*high+.43*low),(-.45,low*1.06),(.35,low)),t))
        return val


def pressed_sheet(g):
    """Small slope errors where the sheet is picked up by the ring frames.
    Share the normal field across the different colours of the same lacquer.
    The scuffing is mostly axial. The reflection varies more than the paint.
    """
    # Only the metre-scale field feeds bump derivatives. Resolve the
    # finer haze in gloss, once per shading point, on this distant view.
    roll = g.noise((.58,1.7,1.14),detail=1.)
    pull = g.wave(.533,15.58)
    work = g.noise((.191,1.62,.58),detail=1.)
    scallop = g.mul(g.mul(pull,roll,6),.054,7)
    h = g.add(roll,scallop,8)
    dent = g.node('Bump',10,'Shallow frame impressions')
    n = g.bind(dent,[('Height',h),('Strength',.41),('Distance',.013)])
    return n, g.remap(work,.27,.70,0.,1.)


def enamel(g, nz, rolled, buff, brake, coat):
    """Dry satin enamel, with the strongest differences where a cover has
    been lifted or flow washes back from an opening. No universal dirt map.
    """
    # A faint rolled panel grain on the smooth, closed part of the tube.
    fine = g.noise((3.4,13.,21.),detail=2.)
    n, pressure = pressed_sheet(g)
    sheen = g.remap(buff,.271,.733,.954,1.011)
    base_sheet = g.remap(rolled,.21,.79,.949,1.024)
    # Pressure tap and visor seam, four forward access points, the
    # shoulder adjacent to the crew entry and the closed brake surround.
    taps = g.mul(g.band(g.x,3.416,4.4,.21),g.band(g.z,-.49,-.35,.08),8)
    track = g.mul(g.band(g.x,5.55,5.76,.124),g.band(g.z,-1.2,.45,.15),8)
    wells = g.mul(g.band(g.x,7.47,12.07,.51),g.band(g.z,-1.12,-.78,.15),8)
    rub = g.mul(g.band(g.x,10.85,12.08,.23),g.band(g.z,-.37,.67,.19),8)
    aft = g.mul(g.band(g.x,47.799,49.70,.39),g.band(g.z,-.231,.374,.28),8)
    spots = g.add(g.add(g.mul(taps,.64,9),track,10),g.add(
        g.add(wells,g.mul(rub,.54,9),10),g.mul(aft,.839,9),11),12)
    dust = g.remap(fine,.217,.723,.037,.237)
    ground = g.mul(spots,dust,13)
    # The lower enamel is turned away from the sky and returns dusty ground.
    underside = g.remap(nz,.112,-.908,0.,1.,6)
    ivory = g.mix(g.mat.diffuse_color[:],(.508,.471,.394,1.),underside,7)
    albedo = g.vec('SCALE',ivory,g.mul(sheen,base_sheet,7),8)
    paint = g.mix(albedo,(.165,.144,.132,1.),ground,14)
    satin = g.add(g.add(coat,g.mul(brake,.048,9),11),g.mul(ground,.28,14),15)
    # A softer reflection on the fibre nose cap leaves darkness between
    # the sky in the paint and the final direct glint on the pitot itself.
    cap = g.remap(g.x,.24,2.34,1.,0.)
    satin = g.add(satin,g.mul(cap,.185,12),16)
    # Two changes of finish the eye passes on its way to the collar.
    # The nose joint and the wiped area aft of the crew door have been
    # worked at different times. Keep the highlight off the lower shaft.
    shoulder = g.band(g.x,5.50,7.97,.092)
    door = g.band(g.x,10.97,12.375,.034)
    wear = g.add(g.mul(shoulder,.070,8),g.mul(door,.059,8),9)
    grit = g.add(wear,g.mul(pressure,.057,11),12)
    weight = g.sub(g.remap(pressure,.16,.87,.675,.386),g.mul(cap,.335,12),13)
    # The closing pressure frames are more closely worked just aft of
    # the raked end of the stripe. Widen the low reflected slit there so
    # the last surviving white reads on the probe and the aft position lamp.
    aft = g.mul(g.band(g.x,43.56,46.69,1.61),g.band(g.z,.012,.48,.174),9)
    roughness = g.add(g.add(g.remap(fine,.19,.76,.172,.238),
                            g.mul(cap,.17,7),8),g.mul(grit,.81,9),10)
    coat = g.add(g.add(satin,grit,17),g.mul(aft,.138,12),18)
    g.set(Base_Color=paint, Coat_Weight=g.mul(weight,g.sub(1.,g.mul(aft,.745),8),16),
          Coat_Normal=n,Normal=n,Coat_Roughness=coat,
          Specular_IOR_Level=g.sub(.5,g.mul(aft,.323),9),
          Roughness=g.add(roughness,g.mul(aft,.089,11),12))
    return paint,pressure


def aft_sky(g, paint, nz, cos_i):
    """Average some of the skylight under the fin. Sampling the narrow
    open wedge there produces moving blotches on otherwise smooth paint.
    Keep the full specular response and let the original paint bounce.
    """
    path = g.node('LightPath',7)
    view = g.add(path.outputs['Is Camera Ray'],path.outputs['Is Glossy Ray'],8)
    extent = g.mul(g.band(g.x,33.5,51.5,6.7),g.remap(nz,.36,.75),9)
    average = g.mul(g.mul(extent,view,10),.85,11)
    g.set(Base_Color=g.vec('SCALE',paint,g.sub(1.,average,12),15))
    # The forward edge of the fillet starts to shade the upper tangent
    # at x=43. A view near the tangent also loses diffuse light to the coat.
    root = g.mul(g.remap(g.x,42.,49.),g.remap(nz,.61,.99),7)
    turn = g.remap(cos_i,.03,.64,.714,1.068)
    occlusion = g.mul(g.sub(1.,g.mul(root,.202,8),9),turn,10)
    air = g.vec('MULTIPLY',paint,(.515,.696,1.),13)
    value = g.mul(g.twilight(.046,.137),g.mul(occlusion,average,13),14)
    return g.vec('SCALE',air,value,15)


def pressure_skin(g):
    """Two ribbons from a single far horizon. At the upper tangent it
    would be much narrower than a pixel, so integrate over buffed paint.
    Around the cheek derive its position from the actual reflection ray.
    """
    nz, cos_i, refl_z = g.up()
    rolled = g.noise((.56,2.5,1.93),detail=2.)
    buff = g.noise((1.7,6.3,4.6),detail=2.)
    # Small scallop between transverse frames, deeper at panel ends.
    frame = g.wave(.533,15.58)
    waviness = g.add(g.mul(frame,.0102,5),g.remap(buff,.2,.8,-.020,.021),6)
    warm = g.band(g.x,2.16,5.50,.042)
    dull = g.band(g.x,7.98,10.97,.065)
    wear = g.remap(rolled,.26,.75,-.022,.036)
    rough = g.add(g.add(g.mul(warm,.034,7),g.mul(dull,-.025,7),8),wear,9)
    # Use tighter roughness limits around the aluminium than in the topcoat.
    # Otherwise Cycles produces islands of rough diffuse on the crown.
    # A little local dullness around the closed airbrake and on the
    # removable radio-cover panel at the root of the nose.
    brake = g.mul(g.band(g.x,47.89,49.11,.013),g.band(g.z,-.21,.31,.012),7)
    paint,pressure = enamel(g,nz,rolled,buff,brake,g.add(.086,rough,10))
    averaged = aft_sky(g,paint,nz,cos_i)
    silver = g.remap(rolled,.25,.75,.745,1.089)
    glaze = g.remap(pressure,.06,.932,.21,1.14)
    wave = g.add(waviness,g.mul(brake,.018,8),9)
    rim = g.add(g.add(refl_z,HORIZON_DIP,5),wave,10)
    centre = g.bell(g.sq(g.mul(rim,23.,8),9),10)
    top = g.sub(g.add(cos_i,waviness,7),.131,8)
    crown = g.bell(g.sq(g.mul(top,5.1,9),10),11)
    grazing = g.mul(g.remap(nz,.52,.975),crown,12)
    sky = g.twilight(.054,.288)
    extent = g.mul(glaze,g.sub(1.,g.mul(brake,.52,8),9),10)
    narrow = g.mul(g.mul(centre,.405,12),extent,13)
    # The lower edge of the reflection carries a hint of sand. A faint
    # broader, bluer return lifts the enamel at the top of the cylinder.
    broad = g.mul(g.sq(g.remap(nz,.57,1.,col=5),6),.477,7)
    # The top of a cylinder sees sky normal to a changing incidence.
    # The blue shoulder broadens on the swept cockpit roof.
    crest = g.remap(nz,.67,.95,0.,1.,6)
    roof = g.band(g.x,5.6,17.33,4.9)
    term = g.mul(g.mul(crest,roof,8),.177,9)
    broad = g.add(broad,term,10)
    turn = g.remap(g.x,12.,54.,1.10,.57)
    # Downward-facing metal at the lower tangent sees the top of the
    # sunlit dust layer. Let the wing mask this along most of the cabin.
    edge = g.mul(g.remap(nz,-.173,-.871),g.remap(cos_i,.66,.09,.11,1.),6)
    shadow = g.sub(1.,g.band(g.x,18.87,46.74,2.1),7)
    sand = g.mul(g.mul(edge,shadow,8),.12,9)
    shape = g.add(g.add(narrow,grazing,14),g.add(broad,sand,12),15)
    energy = g.mul(g.mul(sky,turn,9),g.mul(shape,silver,15),16)
    energy = g.mul(energy,g.remap(g.x,.07,1.9,.17,1.),17)
    response = g.mix((.727,.844,1.,1.),(1.,.626,.309,1.),
                     g.remap(refl_z,-.022,-.092,0.,.914,8),9)
    g.scatter(1.,g.vec('ADD',g.vec('SCALE',response,energy,17),averaged,18))


def cabin():
    """A few panes catch the low strip of sky. Use a shallow triplex bow,
    small changes of rake, and a dark edge where the glass meets the seal.
    Plugs remain hard painted inserts in exactly the shared slots.
    """
    g = Finish('red','Stripe',emit=True)
    grain = g.noise((1.13,3.22,4.37),detail=2.)
    n,pressure = pressed_sheet(g)
    surface_grade = g.add(g.remap(grain,.22,.75,.074,.142),g.mul(pressure,.058),7)
    _,_,rz = g.up()
    scallop = g.mul(g.wave(.533,15.58),.0068,6)
    rim = g.add(g.add(rz,HORIZON_DIP,5),scallop,7)
    shoulder = g.bell(g.sq(g.mul(rim,10.,8),9),10)
    lift = g.remap(grain,.31,.68,.247,1.164)
    # The red paint shares the rolled reflection of the surrounding white.
    # A broad, weak return from the clear layer keeps the upper arc from
    # going black when the blue sky fill falls away.
    thread = g.mul(g.mul(g.twilight(.011,.039),lift,10),shoulder,12)
    roll = g.remap(g.z,.04,.64,.56,1.18)
    turn = g.remap(g.x,14.,44.,1.16,.74)
    haze = g.mul(g.mul(roll,turn,8),g.twilight(.0062,.019),9)
    under = g.vec('SCALE',(.964,.419,.592),haze,10)
    rim = g.vec('SCALE',(.9,.774,.72),thread,13)
    # The roll of the outer lacquer continues over the red. On the last
    # few metres of stripe a sliver of the bright side of the sky returns.
    rear = g.remap(g.x,41.74,45.47)
    tilt = g.remap(pressure,.17,.75,-.026,.027)
    low = g.add(g.add(rz,HORIZON_DIP,6),tilt,8)
    glow = g.bell(g.sq(g.mul(low,7.85,9),10),11)
    tone = g.add(g.mul(shoulder,.673,12),g.mul(glow,.327,13),14)
    tail = g.mul(tone,g.mul(rear,g.twilight(.199,.493),12),15)
    # The forward section sees the eastern end of the same slit,
    # a little higher in the sky. Feather it out before the first glass.
    front = g.remap(g.x,12.33,15.28,1.,0.)
    high = g.sub(low,.034,9)
    return_arc = g.bell(g.sq(g.mul(high,9.7,10),11),12)
    nose = g.mul(return_arc,g.mul(front,g.twilight(.145,.257),12),13)
    cool = g.vec('SCALE',(.534,.781,.992),g.add(tail,nose,16),17)
    g.scatter(1.,g.vec('ADD',g.vec('ADD',under,rim,14),cool,15))
    # The lacquer has more depth close to the lower tape line. Let the
    # main red read away from the high, patchier specular return.
    low = g.remap(g.z,.018,.057,1.,0.)
    tint = g.mix(g.mat.diffuse_color[:],(.235,.0135,.023,1.),g.mul(low,.53),7)
    g.set(Base_Color=tint, Roughness=g.remap(pressure,.14,.87,.236,.314),
          Coat_Weight=g.remap(pressure,.12,.90,.342,.172),
          Normal=n,Coat_Normal=n,Coat_Roughness=surface_grade)
    g.use('Cheatline.001')
    g.use('Windows.001',1)
    mesh = anchor('Windows.001').data
    coords = []
    rng = Random(SEED)
    nv = len(mesh.vertices)//len(shared.WINDOW_X)
    for i,x in enumerate(shared.WINDOW_X):
        # Bias groups of panes towards different parts of the slit.
        tilt = rng.uniform(.078,.213) + .036*sin(i*.51)
        if i in (5,19,32,40):
            tilt += .063
        for j in range(nv):
            p = mesh.vertices[i*nv+j].co
            coords.extend(((p.x-x)*2/shared.WINDOW_W,
                          (p.z-shared.WINDOW_Z)*2/shared.WINDOW_H,tilt))
    attr = mesh.attributes.new(PREFIX+'Roll','FLOAT_VECTOR','POINT')
    attr.data.foreach_set('vector',coords)
    g = Finish('glass','OuterPanes',emit=True)
    u,v,rake = g.roll()
    edge = g.math('MAXIMUM',g.abs(u),g.abs(v),4)
    mask = g.remap(edge,.56,1.,0.,1.,5)
    slope = g.mul(v,.093,3)
    # Normals are local to the object. The surrounding panel curves more
    # than the laminate, rolling away into a slightly duller flange.
    z = g.add(rake,slope,4)
    x = g.mul(u,.064,4)
    n = g.bind(g.node('CombineXYZ',5),[(0,x),(1,1.),(2,z)])
    world = g.node('VectorTransform',6)
    world.vector_type = 'NORMAL'
    world.convert_from,world.convert_to='OBJECT','WORLD'
    normal = g.bind(world,[(0,n)])
    depth = g.remap(rake,.075,.238)
    glass = g.mix((.078,.10,.129,1.),(.025,.027,.031,1.),depth,5)
    color = g.mix(glass,(.009,.015,.032,1.),mask,7)
    g.set(Base_Color=color,Metallic=.16,Roughness=.225,
          Coat_Roughness=g.add(.128,g.mul(mask,.162),7),Coat_Weight=.21,
          Normal=normal,Coat_Normal=normal)
    # Only the low, more inclined corners of a few windows can see the
    # horizon. Project the same horizon dip onto the bowed outer laminate.
    ray = g.node('NewGeometry',1).outputs['Incoming']
    nz, iz = g.split(normal,7)[2],g.split(ray,3)[2]
    rz = g.sub(g.mul(g.mul(nz,2.,8),g.vec('DOT_PRODUCT',ray,normal,8),9),iz,10)
    rim = g.add(rz,HORIZON_DIP,11)
    mirror = g.bell(g.sq(g.mul(rim,32.,12),13),14)
    taper = g.remap(edge,.65,.993,1.,.074)
    gleam = g.mul(g.mul(mirror,taper,15),g.twilight(.032,.079),16)
    # Blue above the strip, strongest towards one lower corner. Keep
    # the deep rubber edge and let the steeper panes go nearly opaque.
    angle = g.remap(rim,.06,.322,1.,.062)
    tint = g.remap(rake,.092,.224,1.,.15)
    blue = g.mul(g.mul(angle,tint,13),g.mul(g.twilight(.004,.013),taper,13),14)
    sky = g.vec('SCALE',(.46,.692,.93),blue,15)
    # Vary transmission as well as the angle of the return. Deepest
    # glazing sees a little amber desert through the cold reflection.
    return_tint = g.mix((.987,.651,.407,1.),(.528,.786,1.,1.),depth,8)
    line = g.vec('SCALE',return_tint,gleam,17)
    g.scatter(1.,g.vec('ADD',sky,line,18))
    g.use('Windows.001')

    # The seam of each starboard exit is a dark line with an enamel roll
    # just inside. The red paint continues across that roll on the top half.
    g = Finish('white','ExitReturn')
    join = g.remap(g.z,shared.WINDOW_Z-.5*shared.STRIPE_H-.002,
                    shared.WINDOW_Z-.5*shared.STRIPE_H+.002)
    g.set(Base_Color=g.mix((.58,.564,.516,1.),(.415,.085,.103,1.),join),
          Roughness=.31,Coat_Weight=.28,Coat_Roughness=.162)
    for name in ('Exit.lip.001','Exit.lip.002'):
        g.use(name)
        anchor(name).data.bevel_depth = .0125


def glazing():
    # The shared surface grids follow a curved forebody. Use their native
    # 18x24 indexing so the film of condensation stops at the actual seals.
    for index,(tag,name) in enumerate(PANES):
        obj = anchor(tag+'.001')
        mesh = obj.data
        assert len(mesh.vertices)==19*25
        uv = mesh.attributes.new(PREFIX+'Roll','FLOAT_VECTOR','POINT')
        uv.data.foreach_set('vector', [z for j in range(25) for i in range(19)
                                      for z in (i/18,j/24,0.)])
        g = Finish('glass',name,emit=True)
        a = g.node('Attribute',0)
        a.attribute_name = PREFIX+'Roll'
        coord = a.outputs['Vector']
        u,v,_ = g.split(coord)
        raw = g.noise((11.,12.,15.),detail=2.)
        clear = g.distance(coord,(.6-.116*index,.26,0.),(2.45,3.9,1.))
        wipe = g.remap(g.add(clear,g.mul(raw,.3,5),6),.63,1.36,1.,0.,7)
        dense = g.distance(coord,(.09,.94,0.),(2.9,2.4,1.))
        condensation = g.remap(g.add(dense,g.mul(raw,.45,5),6),.23,1.08,
                               1. if not index else .13,0.,7)
        edge = g.remap(v,.14,.93,1.,0.)
        sky = g.mix((.016,.025,.038,1.),(.111,.176,.230,1.),edge,6)
        soft = g.mix(sky,(.29,.319,.325,1.),condensation,8)
        shine = g.add(g.mul(condensation,.27,8),g.mul(wipe,-.083,8),9)
        g.set(Base_Color=soft, Roughness=g.add(.194,shine,10),
              Metallic=.163+.067*index,Coat_Weight=.64,
              Coat_Roughness=g.add(.13,g.mul(shine,.52,10),11))
        # Dim reflection on the second laminate, clipped by inner framing.
        # Roll it towards a different edge on each pane.
        a = g.mul(g.sub(u,.46),.38 if index==1 else -.22,5)
        haze = g.add(v,g.add(a,g.mul(raw,.039,5),6),7)
        ghost = g.bell(g.sq(g.mul(g.sub(haze,.19+.17*index,8),6.1,9),10),11)
        light = g.mul(g.twilight(.013,.043),g.add(.25,g.mul(ghost,.87,12),13),14)
        # The bent laminate over the two high panes picks up amber in
        # the deeper ply. Shade the inner lip, with a pearly reflection at
        # each wiped spot, and lose the strip at a softened misted corner.
        film = g.mul(condensation,g.twilight(.026,.079),11)
        pearl = g.add(film,g.mul(wipe,g.twilight(.017,.042),11),12)
        colour = (.90,.731,.476) if not index else (.536,.781,.95)
        cloud = g.vec('SCALE',colour,pearl,13)
        haze_colour = g.vec('SCALE',(.423,.714,1.),light,15)
        # A thin reflection in the deeper ply. It runs down the forward
        # high pane and rakes across a corner of the side panes. The edge
        # shadow and the wipe are on different sides of the laminate.
        trim_u = g.remap(g.abs(g.sub(u,.5)),.32,.5,1.,.07)
        trim_v = g.remap(g.abs(g.sub(v,.5)),.39,.5,1.,.08)
        trim = g.mul(trim_u,trim_v,6)
        slope = g.sub(u,.5) if index else g.sub(v,.5)
        n = v if index else u
        centre = (.636,.33,.24)[index]
        axis = g.add(g.sub(n,centre,5),g.mul(slope,(.083,-.33,.46)[index],5),6)
        rim = g.bell(g.sq(g.mul(axis,(12.,15.,19.)[index],7),8),9)
        taper = g.remap(slope,-.4,.38,1.,.019)
        pearl = g.mul(g.mul(rim,taper,10),g.twilight(.034,.096),11)
        ink = (.887,.718,.451) if not index else (.511,.813,.929)
        extra = g.vec('SCALE',ink,pearl,12)
        core = g.vec('ADD',g.vec('ADD',haze_colour,cloud,16),extra,17)
        g.scatter(trim,core)
        g.use(tag+'.001')


def fin():
    # The split hinge stays fixed in cruise. A recently re-polished part
    # inside the lower rudder retains a deeper blue. Fade the weather edge
    # of the top stripe by a few centimetres, varying with the old finish.
    for i,source in enumerate(('white','navy')):
        g = Finish(source,'Fin'+source,emit=True)
        hinge = g.add(g.mul(g.sub(5.,g.z),.019,4),52.054,5)
        aft = g.remap(g.sub(g.x,hinge,6),-.012,.012,col=7)
        rudder = g.mul(aft,g.band(g.z,1.23,3.973,.012),8)
        coat = g.noise((.97,.9,2.717))
        polished = g.sub(g.remap(coat,.26,.72,.246,.196),g.mul(rudder,.069,9),10)
        varnish = g.add(g.remap(coat,.19,.72,.086,.128),g.mul(aft,.073,9),10)
        g.set(Roughness=polished,Coat_Roughness=varnish,Coat_Weight=.52)
        # Where the white return meets the rolled leading edge, scuffing
        # strays a little further downwind. Keep the broad fin fields clean.
        nz,cosine,rz = g.up()
        foot = g.remap(g.z,1.19,2.24,.71,1.,6)
        fades = g.noise((1.92,1.9,8.53))
        under = g.remap(fades,.24,.73,.964,1.026)
        chalk = g.remap(coat,.243,.705,.957,1.028)
        h = g.remap(g.z,.83,6.95,.867,1.05)
        # Slightly different oxide under the paint on the two leaves.
        # Pick up a single pressure line on the lower return at the hinge.
        shadow = g.remap(g.sub(g.x,hinge,6),.006,.114,.05,0.,7)
        back = g.mul(aft,g.add(shadow,g.mul(rudder,.071,10),11),12)
        scale = g.mul(g.mul(foot,h,7),g.mul(under,chalk,7),8)
        scale = g.mul(scale,g.sub(1.,back,13),14)
        pigment = g.vec('SCALE',g.mat.diffuse_color[:3],scale,9)
        g.set(Base_Color=pigment)
        if i:
            edge = 2.598+44*.057
            fade = g.remap(g.add(g.z,g.mul(fades,.084,5),6),
                           edge-.055,edge+.043,0.,.285,7)
            chalking = g.mul(fade,g.remap(coat,.23,.73,.29,1.),8)
            g.set(Base_Color=g.mix(pigment,(.217,.31,.432,1.),chalking,10))
        # Very low sheen on the blue too. A rolled edge and the sloping
        # horizontal root return the warm lower part of the real horizon.
        d = g.add(rz,HORIZON_DIP,5)
        roll = g.remap(cosine,.81,.06,0.,.65,6)
        spread = g.bell(g.sq(g.mul(d,14.,6),7),8)
        # The leading spar turns almost edge on to the sky. Its final
        # few centimetres take a cooler, uneven glancing reflection.
        edge = g.remap(cosine,.464,.012,0.,1.19,7)
        lip = g.mul(edge,g.remap(nz,-.28,.23,.31,1.,6),8)
        close = g.mul(lip,g.remap(g.z,1.62,2.85,.0,1.,6),9)
        gentle = g.add(g.add(roll,g.mul(spread,.76,9),10),close,11)
        sky = g.twilight(.019,.073) if not i else g.twilight(.010,.043)
        weight = g.mul(g.mul(gentle,sky,11),g.remap(fades,.25,.76,.857,1.025),12)
        color = g.mix((.663,.78,.93,1.),(.88,.642,.393,1.),
                      g.remap(d,-.005,-.086,.0,.63),8)
        # Buffing at the return fades across the split rudder.
        wear = g.remap(coat,.23,.76,.84,1.148)
        gloss = g.sub(1.,g.mul(rudder,.44,9),10)
        g.scatter(g.mul(weight,g.mul(gloss,wear,11),13),color)
        g.use('Vertical.stabilizer',i)


def pods():
    """Streaked aluminium on the intakes. The four hot sections go from
    ochre titanium at the access doors to charcoal behind the reversers.
    The exterior petals still return a little of the luminous near horizon.
    """
    for side in ('Port','Starboard'):
        obj = anchor(side+'.OlympusPair')
        for slot in ((0,1,6) if side=='Starboard' else (1,6)):
            src = obj.data.materials[slot].name.split('.')[-1]
            hot = slot != 0
            g = Finish(src,side+'Exhaust'+src,emit=hot and side=='Starboard')
            soot = g.noise((.87,6.1,11.),detail=3.)
            outer = g.remap(g.abs(g.y),5.48,5.72)
            onset = g.add(38.83 if side=='Starboard' else 39.33,
                          g.mul(outer,.88 if side=='Starboard' else -.68),7)
            stain = g.sub(g.add(g.x,g.mul(soot,2.66),7),onset,8)
            if not hot:
                veil = g.remap(stain,-3.,2.,0.,.27,col=9)
                # Windward grime feathered behind the folded metal strap.
                edge = g.add(g.mul(g.sub(g.x,35.144),.791),g.add(g.z,1.073),7)
                stain = g.mul(g.remap(edge,-.046,.404,.285,0.),g.remap(soot,.21,.73),10)
                front = g.mul(g.band(g.x,35.,36.88,.12),g.remap(g.y,6.94,6.99),8)
                veil = g.add(veil,g.mul(stain,front,11),12)
                paint = g.mix(g.mat.diffuse_color[:],(.156,.151,.148,1.),veil,13)
                g.set(Base_Color=paint,Roughness=g.add(.194,g.mul(veil,.184,9),10))
            else:
                tint = g.noise((6.,2.,7.),detail=1.4)
                heat = g.mix((.18,.134,.107,1.),(.143,.153,.185,1.),tint,5)
                veil = g.remap(stain,-.2,9.75,.05,.78,col=9)
                oxide = g.mix(heat,(.056,.051,.047,1.),veil,10)
                # On each petal the axial link is a little more polished.
                if slot==1:
                    paint = g.mix(oxide,(.309,.294,.26,1.),.48,11)
                else:
                    previous = g.p.inputs['Base Color'].links[0].from_socket
                    paint = g.mix(previous,oxide,.81,11)
                rough = g.add(g.remap(soot,.28,.74,.22,.402),g.mul(veil,.166,10),11)
                g.set(Base_Color=paint,Roughness=rough,Metallic=.63 if slot==1 else .47)
                if side=='Port':
                    # Only the soot gradients on the far pair. There is
                    # no extra reflection on the side of the wing mounts.
                    g.use(side+'.OlympusPair',slot)
                    continue
                nz,_,reflect = g.up()
                front = g.remap(g.x,39.25,40.3)
                ridge = g.bell(g.sq(g.mul(g.add(reflect,HORIZON_DIP,6),2.69,7),8),9)
                upper = g.remap(nz,-.46,.94,.094,.66)
                bloom = g.add(upper,ridge,10)
                grain = g.remap(soot,.27,.76,.67,1.062)
                # The two streaks of light along each petal are reflections
                # of sky and dust. Cool nickel above, oxidised bronze below.
                scale = g.twilight(.017,.052) if slot==1 else g.twilight(.009,.024)
                crown = g.remap(g.z,-1.89,-.86,.22,1.)
                sidewash = g.mul(crown,g.remap(outer,.31,.77,.87,1.),11)
                shade = g.mul(g.mul(g.mul(bloom,grain,11),front,12),scale,13)
                metal = g.mix((.914,.617,.37,1.),(.647,.817,1.,1.),
                              g.remap(nz,-.14,.62),8)
                g.scatter(g.mul(sidewash,shade,14),metal)
            g.use(side+'.OlympusPair',slot)


def grille():
    """Starboard fence, little dark rectangular vent near the change to
    titanium in look_intakes_and_gear. Widths in metres, y=7 is the skin.
    """
    x,z = VENT
    g = Finish('gasket','IntakeVent')
    g.set(Base_Color=(.033,.032,.036,1.),Metallic=.36)
    # Exterior lip cross-section of a stamped opening. A taper and a dark
    # floor seat the grille over the unbroken shared sidewall.
    rows,faces=[],[]
    n = 24
    for w,h,rise in ((.613,.354,-.002),(.608,.349,.003),(.587,.329,.005),
                     (.534,.285,.007),(.52,.272,.004),(.515,.268,.002)):
        corners = shared._perimeter(x,z,w,h,.028,5)
        k = len(rows)
        rows.extend((u,7.+rise,v) for u,v in corners)
        if k:
            for i in range(n):
                a,b = k+i,k+(i+1)%n
                faces.append((a-n,a,b,b-n))
    faces.append(tuple(range(len(rows)-1,len(rows)-n-1,-1)))
    obj = surface('Discharge',rows,faces,g.mat,smooth=False)
    h = Finish('alloy','VentTurn')
    h.set(Base_Color=(.413,.412,.399,1.),Roughness=.352,Metallic=.36)
    obj.data.materials.append(h.mat)
    for f in obj.data.polygons[:n*3]: f.material_index=1
    rows,faces=[],[]
    def rail(x0,x1,z0,z1,drop):
        i = len(rows)
        rows.extend(((x0,7.003,z0),(x0,7.012,z0+drop),
                     (x0,7.012,z1),(x0,7.003,z1),
                     (x1,7.003,z0),(x1,7.012,z0+drop),
                     (x1,7.012,z1),(x1,7.003,z1)))
        for j in range(3): faces.append((i+j,i+j+1,i+j+5,i+j+4))
    for j in (-.072,-.009,.054):
        rail(x-.257,x+.257,z+j,z+j+.013,.008)
    for j in range(1,6):
        centre = x-.257+j*.514/6
        rail(centre-.004,centre+.004,z-.126,z+.126,.001)
    bar = Finish('steel','GrilleBars')
    bar.set(Base_Color=(.21,.219,.223,1.),Metallic=.45)
    surface('GrilleBars',rows,faces,bar.mat,smooth=False)


def exhaust():
    # Short lips reinforce the aft ends of the existing individual petals.
    # Our view is edge-on. Expose a fine silver seam at the return, keep
    # the outside annulus dark, and pick up a broken highlight at each pivot.
    g = Finish('steel','NickelReturns',emit=True)
    surface_wear = g.remap(g.noise((21.,14.,8.)),.31,.74)
    g.set(Base_Color=g.mix((.213,.182,.141,1.),(.51,.48,.44,1.),surface_wear),
          Metallic=.617,Roughness=g.remap(surface_wear,.12,.84,.178,.47,col=5))
    # A thin broken line on the turned inner edge, offset on each
    # cylinder by the crown of the petal and the angle of the camera.
    nz,_,rz = g.up()
    reflected = g.bell(g.sq(g.mul(g.add(rz,HORIZON_DIP,5),2.7,6),7),8)
    sheen = g.add(g.remap(nz,-.68,.83,.041,.60),reflected,10)
    hue = g.mix((.9,.696,.48,1.),(.712,.823,.963,1.),g.remap(nz,-.42,.69),9)
    clean = g.remap(surface_wear,.07,.921,.219,.95)
    g.scatter(g.mul(g.mul(sheen,clean,11),g.twilight(.046,.125),12),hue)
    rows,faces=[],[]
    for y in shared._WING_PIPES:
        z = -1.494-.032*(y-4.90)
        for p in range(N_PETALS):
            angle = tau*p/N_PETALS
            for profile,span in (
                    (((47.576,.601),(47.578,.6038),(47.583,.6052),
                      (47.595,.6027),(47.60,.5994),(47.60,.597)),.90),
                    (((46.870,.702),(46.877,.7072),(46.885,.709),
                      (46.894,.7078),(46.900,.704),(46.90,.699)),.946)):
                for i,(x,r) in enumerate(profile):
                    for j in range(13):
                        a = angle+(j/6-1)*span*pi/N_PETALS
                        k = len(rows)
                        rows.append((x,y+r*cos(a),z+r*sin(a)))
                        if i*j: faces.append((k-14,k-13,k,k-1))
    surface('JetpipeReturns',rows,faces,g.mat)


def hot_sections():
    """Two closed reverser outlets. The transverse backing strips sit
    just below the nine inclined blades on each cascade, proud of the
    shared grid. Duller forward flanges, brighter polished crowns.
    """
    rng = Random(3376)
    metal = Finish('steel','Cascade',emit=True)
    u,v,burnish = metal.roll()
    p = metal.noise((6.,8.,12.),detail=1.7)
    steel = metal.mix((.066,.049,.041,1.),(.31,.289,.272,1.),burnish,6)
    metal.set(Base_Color=steel, Metallic=.71,
              Roughness=metal.remap(p,.21,.81,.197,.451))
    nz,_,rz = metal.up()
    roll = metal.bell(metal.sq(metal.mul(metal.add(rz,HORIZON_DIP,4),2.235,5),6),7)
    scale = metal.remap(nz,-.05,.92,.08,.795)
    sheen = metal.mul(metal.add(roll,scale,9),metal.remap(p,.23,.79,.58,1.08),10)
    lit = metal.mul(metal.mul(sheen,burnish,11),metal.twilight(.021,.071),12)
    metal.scatter(lit,(.731,.822,.944,1.))

    # A shallow drawn return, blended to the shadowed underside.
    for j,y in enumerate(shared._WING_PIPES):
        z = -1.494-.032*(y-4.90)
        rows,faces,uv=[],[],[]
        def rim(x0,w,h,z0,highlight):
            profile=((-0.014,-.009,.31),(-.014,.001,.51),(-.007,.009,.94),
                     (.012,.011,.81),(.020,.007,.58),(.021,-.009,.3))
            n = 32
            for l,(inset,d,factor) in enumerate(profile):
                for a,(x,Y) in enumerate(shared._perimeter(
                        x0,y,w-2*inset,h-2*inset,.048-inset,7)):
                    k = len(rows)
                    rows.append((x,Y,z0+d))
                    uv.append((0.,0.,factor*highlight))
                    if l:
                        q=k+1 if a<n-1 else k+1-n
                        faces.append((k-n,q-n,q,k))
        rim(45.822,.975,1.152,z+.803,.92-.12*j)
        rim(44.975,.541,1.142,z+.794,.56+.086*j)
        for i in range(-3,4):
            # Break the backing strips into the actual spaces left by
            # the tilted vanes. Abut the vanes just below their crest.
            Y = y+i*.151
            for a in range(-4,4):
                x0 = 45.822+a*.10
                level = z+.839+rng.uniform(-.002,.002)
                light = rng.uniform(.43,.97)
                for n,(d,c,f) in enumerate(((-.013,-.027,.42),(-.011,0.,.52),
                               (-.006,.003,.82),(.006,.003,.94),
                               (.011,0.,.66),(.013,-.027,.42))):
                    k = len(rows)
                    rows.extend(((x0+.004,Y+d,level+c),(x0+.091,Y+d,level+c)))
                    uv.extend(((0.,0.,light*f),)*2)
                    if n: faces.append((k-2,k-1,k+1,k))
        surface('Cascade%d'%j,rows,faces,metal.mat,uv)

    # Two small rolls of oxidised metal at the pivot of each variable
    # nozzle link, in the existing petal pitch. Only a few see the sky.
    rows,faces,uv=[],[],[]
    for j,y in enumerate(shared._WING_PIPES):
        z = -1.494-.032*(y-4.90)
        for i in range(N_PETALS):
            a = i*tau/N_PETALS
            light = rng.uniform(.49,.97)
            for n,(r,d,c) in enumerate(((.03,.689,.4),(.03,.712,.5),
                   (.024,.723,.95),(.016,.723,.89),(.014,.718,.71),(.004,.718,.34))):
                for q in range(16):
                    t = q*tau/16
                    k = len(rows)
                    w = r*sin(t)
                    rows.append((47.027+r*cos(t),y+d*cos(a)-w*sin(a),
                                 z+d*sin(a)+w*cos(a)))
                    uv.append((0.,0.,c*light))
                    if n:
                        h=k+1 if q<15 else k-15
                        faces.append((k-16,k,h,h-16))
    surface('PetalPivots',rows,faces,metal.mat,uv)


def ogive():
    # Keep the original shell and common lattice. At its tight radius the
    # apparent line width is set mostly by the projected fillet, not dirt.
    obj = anchor('Starboard.Ogive')
    mesh = obj.data
    a = mesh.attributes.new(PREFIX+'Roll','FLOAT_VECTOR','POINT')
    coords = []
    for vert in mesh.vertices:
        x,y,z = vert.co
        u = max(0.,x-base.LE(y))
        m = (base.Z(x,y)+base.Z(x,y,False))*.5
        coords.extend((u,y,1. if z>=m-.0001 else 0.))
    a.data.foreach_set('vector',coords)
    g = Finish('white','Ogive',emit=True)
    u,s,top = g.roll()
    polished = g.remap(u,.21,.61,1.,0.)
    coat = g.noise((.44,2.31,.84),detail=1.)
    wash = g.remap(coat,.26,.74,-.029,.034)
    # Fine tracks left by joint dressing. Keep them very weak across the
    # span, letting the red stripe remain the largest reflected shape.
    streak = g.noise((.84,14.92,1.9),detail=2.)
    rub = g.remap(streak,.34,.75,.012,.082)
    rough = g.add(.216,g.sub(wash,g.mul(polished,.019,5),6),7)
    lam = g.remap(s,11.25,base.TIP_START,1.,0.)
    # Retouch follows the riveted sheet. Keep both repairs under the lacquer.
    patch = None
    x = g.add(g.x,g.remap(streak,.19,.79,-.039,.063),5)
    y = g.add(s,g.remap(coat,.26,.68,-.011,.023),5)
    for x0,x1,y0,y1 in REPAIRS:
        p = g.mul(g.band(x,x0,x1,.089),g.band(y,y0,y1,.057),7)
        patch = p if patch is None else g.add(patch,p,8)
    # Slightly feathered overspray on the two cooler repairs. The
    # flanks were washed streamwise but shoes cross the short walk.
    strength = g.remap(coat,.22,.76,.54,.968)
    islands = g.mul(g.mul(patch,top,9),strength,10)
    paint = g.mix(g.mat.diffuse_color[:],(.684,.758,.819,1.),islands,11)
    scuff = g.remap(streak,.32,.733,.924,1.04)
    return_flow = g.remap(coat,.31,.72,.956,1.031)
    xwalk = g.sub(g.x,g.mul(s,.216,4),5)
    walk = g.mul(g.band(xwalk,37.26,38.72,.363),g.band(s,1.38,3.86,.32),9)
    marks = g.noise((5.46,3.36,1.),detail=1.)
    heel = g.mul(walk,g.remap(marks,.26,.71,.0,.169),10)
    dull = g.mix(paint,(.25,.227,.193,1.),heel,12)
    body = g.vec('SCALE',dull,g.mul(return_flow,scuff,11),13)
    coat_grain = g.mix(coat,streak,.33,6)
    bump = g.node('Bump',7,'Spliced RR58')
    out = g.bind(bump,[('Height',coat_grain),('Strength',.38),('Distance',.0018)])
    clear = g.add(g.sub(.078,g.mul(polished,.047,6),7),g.mul(rub,patch,9),10)
    satin = g.add(rough,g.add(g.mul(patch,.069,9),g.mul(heel,.247,10),11),12)
    g.set(Base_Color=body,Roughness=satin,
          Coat_Weight=g.add(.439,g.mul(polished,.231),8),
          Coat_Roughness=g.add(clear,g.mul(heel,.263,11),12),Coat_Normal=out)
    # Here the quadrature phase is measured per detachable panel. Suppress
    # the highlight at the joints. Vary the burnish with station and flow.
    section = mesh.attributes.new(PREFIX+'Section','FLOAT','POINT')
    stations = (0.,)+base.SECTION
    def along(s):
        for i,b in enumerate(stations[1:]):
            a = stations[i]
            if a<=s<=b:
                return i+(s-a)/(b-a)
        return 0.
    section.data.foreach_set('value',[along(v.co.y) for v in mesh.vertices])
    n = g.node('Attribute',0)
    n.attribute_name = PREFIX+'Section'
    phase = g.math('COSINE',g.mul(n.outputs['Fac'],tau,2),0.,3)
    seam = g.remap(phase,.889,1.,1.,.17)
    wear = g.noise((1.93,3.,2.73))
    feather = g.remap(wear,.29,.67,-.014,.009)
    lip = g.add(g.add(.056,g.mul(phase,.012,6),7),feather,8)
    stripe = g.bell(g.sq(g.mul(g.sub(u,lip,9),28.,10),11),12)
    # The buffed aluminium has a few metres of good grazing alignment at
    # a time. Let the strongest part creep inboard with the viewing angle.
    drift = g.value('Rim bearing',5.77,3)
    base.animate(drift,'default_value',lambda t:base.lerp(
                  ((-8.,6.74),(-3.6,5.76),(-.1,4.85),(2.,4.76)),t),step=1)
    span = g.bell(g.sq(g.mul(g.sub(s,drift,4),.575,5),6),7)
    wash = g.add(.391,g.mul(span,1.49,9),10)
    scatter = g.remap(coat,.22,.79,.289,1.356)
    # Two short dull interruptions, not uniform grunge along the edge.
    rub1 = g.band(s,5.107,5.19,.018)
    rub2 = g.band(s,7.42,7.518,.038)
    remnant = g.sub(1.,g.mul(g.add(rub1,rub2,7),.711,8),9)
    scatter = g.mul(remnant,scatter,10)
    pickup = g.mul(g.mul(lam,top,6),g.twilight(.093,.391),7)
    shape = g.mul(g.mul(stripe,seam,13),g.mul(scatter,wash,12),14)
    glimmer = g.mul(shape,pickup,15)
    # Soft broad lobe on the rolled edge under the very thin reflection.
    skirt = g.mul(g.remap(u,.08,.519,1.,0.),g.mul(remnant,.093,10),11)
    # Warm underside of the slit on the leading return. A broader band
    # of blue above it only resolves where the aluminium has been buffed.
    sheen = g.add(glimmer,g.mul(skirt,pickup,12),16)
    turn = g.remap(g.sub(u,lip,9),-.041,.043,0.,1.,10)
    color = g.mix((1.,.653,.361,1.),(.52,.762,1.,1.),turn,11)
    g.scatter(sheen,color)
    g.use('Starboard.Ogive')


def lids():
    # Four inspection covers within the existing screw circles and seams.
    for i,(j,y,rough) in enumerate(LIDS):
        x = 20.3+j*.975
        radius = .141 if j%3==0 else .104
        g = Finish('white','Inspection%02d'%i,emit=True)
        burnish = g.noise((10.,8.,5.),detail=2.)
        radial = g.distance(g.pos,(x,y,0.),(1/radius,1/radius,0.))
        seat = g.remap(radial,.801,1.,0.,1.,6)
        edge = g.mul(seat,g.remap(burnish,.28,.65,.184,.657),8)
        cover = (.693,.74,.768,1.) if i==1 else (.784,.784,.731,1.)
        paint = g.mix(cover,(.122,.119,.112,1.),edge,9)
        g.set(Base_Color=paint,Roughness=g.remap(burnish,.2,.77,rough-.064,rough+.051),
              Coat_Weight=.73,Coat_Roughness=.59*rough,Metallic=(.09,.223,.06,.187)[i])
        # The covers are flush. A short sliver on the exposed chamfer
        # records where each one was approached with the release key.
        angle = (1.96,2.70,.83,2.24)[i]
        dx = g.mul(g.sub(g.x,x),cos(angle)/radius,4)
        dy = g.mul(g.sub(g.y,y),sin(angle)/radius,4)
        side = g.remap(g.add(dx,dy,5),.073,.905,.04,1.13)
        lip = g.remap(radial,.633,.952,.0,1.)
        clean = g.mul(g.mul(lip,side,7),(.956,.765,1.11,.574)[i],8)
        pickup = g.add(clean,(.166,.098,.209,.057)[i],9)
        spec = g.mul(pickup,g.remap(burnish,.23,.77,.413,1.19),10)
        g.scatter(g.mul(spec,g.twilight(.051,.166),11),(.655,.827,.943,1.))
        rows,faces = [(x,y,base.Z(x,y)+.00063)],[]
        # The bevel ends below the original surface, under the gasket.
        for k,(r,rise) in enumerate(((radius*.25,.00063),(radius*.50,.00063),
                        (radius*.75,.00063),(radius-.003,.00063),
                        (radius,.00053),(radius+.001,-.00019))):
            for l in range(48):
                a = tau*l/48
                X,Y = x+r*cos(a),y+r*sin(a)
                rows.append((X,Y,base.Z(X,Y)+rise))
                v = 1+k*48+l
                w = 1+k*48+(l+1)%48
                faces.append((v-48,v,w,w-48) if k else (0,v,w))
        base.flex(surface('Lid%02d'%i,rows,faces,g.mat))


def cowl_edges():
    """Folded margins around the outer intake sidewall, as on the
    starboard pod in look_intakes_and_gear. Its two other inlet fences
    are hidden in the tracking view. Dress the two bevels of the visible
    diagonal fold and the lower heel. The rear seam hides under the wing.
    """
    for i,section in enumerate(COWL_EDGES):
        g = Finish('steel','CowlRub%02d'%i,emit=True)
        rub = g.remap(g.noise((2.87,3.,9.93)),.25,.72)
        g.set(Roughness=g.remap(rub,0.,1.,.194,.376,col=5),Metallic=.64,
              Base_Color=g.mix((.174,.155,.135,1.),(.558,.573,.591,1.),rub,5))
        # A worn turn towards the bright horizon. No added light.
        _,_,rz = g.up()
        line = g.bell(g.sq(g.mul(g.add(rz,HORIZON_DIP,5),1.65,6),7),8)
        spread = g.mul(g.add(line,.216),g.remap(rub,.2,.8,.203,1.27,col=7),9)
        g.scatter(g.mul(spread,g.twilight(.046,.131),11),(.814,.833,.846,1.))
        rows,faces=[],[]
        if i==2:
            profile = ((.006,-.044),(-.002,-.041),(-.004,-.034),
                       (-.004,.036),(-.002,.042),(.003,.045),(.023,.0455))
            origin = 6.957
        elif i==3:
            # The narrow burnished fold turns off the steel onto paint.
            origin = 7.
            profile = ((-.011,.0002),(-.009,.0023),(-.006,.003),
                       (.001,.0034),(.004,.0024),(.009,-.0002))
        else:
            profile = ((-.002,-.0006),(.001,.001),(.004,.0019),
                       (.012,.0024),(.017,.0018),(.019,-.0002))
            origin = 7.
        n = len(profile)
        for j,(start,end) in enumerate(zip(section,section[1:])):
            dx,dz = end[0]-start[0],end[1]-start[1]
            dl = sqrt(dx*dx+dz*dz)
            for k in range(1 if j else 0,25):
                t = k/24
                x = start[0]+dx*t
                z = start[1]+dz*t
                for m,(u,q) in enumerate(profile):
                    rows.append((x-u*dz/dl,origin+q,z+u*dx/dl))
                    v = len(rows)-1
                    if m and v>=n: faces.append((v-n-1,v-n,v,v-1))
        surface('CowlLip%02d'%i,rows,faces,g.mat)


    # Recessed retainers in the side fence. Age the washers in the same
    # direction as the intake rub. The nearest few run into the wing mask.
    rows,faces,uv=[],[],[]
    rng=Random(974)
    for j in range(9):
        t = (.56+j)/9
        x = 35.144+1.481*t+.088
        z = -1.073-1.172*t+.056
        finish = rng.uniform(.414,1.083)
        for k,(r,rise,tint) in enumerate(((.023,-.0006,.32),(.020,.0014,.271),
                        (.015,.0021,.96),(.012,.0016,.78),(.009,.0013,.17),
                        (.002,.0014,.137))):
            for i in range(16):
                a=i*tau/16
                n=len(rows)
                rows.append((x+r*cos(a),7.+rise,z+r*sin(a)))
                uv.append((0.,0.,tint*finish))
                if k:
                    h=n+1 if i<15 else n-15
                    faces.append((n-16,n,h,h-16))
    g=Finish('steel','FenceRetainers')
    _,_,tint=g.roll()
    col=g.mix((.103,.092,.081,1.),(.558,.547,.54,1.),tint)
    g.set(Base_Color=col,Roughness=.283,Metallic=.429)
    surface('FenceRetainers',rows,faces,g.mat,uv)


def polar(x,a,d=0.):
    w,lo,hi = shared._hermite(shared._BODY,x)
    return (x,(w+d)*sin(a),(lo+hi)*.5+((hi-lo)*.5+d)*cos(a))


def ferrule(name, profile, x0, length, angle, width):
    """Lathed housings. Radius on tail is excess above its taper."""
    g = Finish('alloy',name+'Sleeve',emit=True)
    rows, uv, faces = [], [], []
    for i,(x,r,sheen) in enumerate(profile):
        for j in range(N_TURN):
            a = tau*j/N_TURN
            k = i*N_TURN+j
            h = i*N_TURN+(j+1)%N_TURN
            if i: faces.append((k-N_TURN,k,h,h-N_TURN))
            if name=='Probe':
                rows.append((x,r*sin(a),PROBE_Z+r*cos(a)))
            else:
                rows.append(polar(x,a,r))
            v = ((a-angle+pi)%tau-pi)/width
            uv.append(((x-x0)/length,v,sheen if cos(a-angle)>-.31 else 0.))
    u,v,sheen = g.roll()
    g.pickup(name,u,v,sheen,shift=.21 if name=='Probe' else .37)
    satin = g.noise((69.,14.,14.))
    polish = g.remap(satin,.21,.77,.14,.37)
    if name=='Tail':
        # The short cone is painted up to the turned bezel. Retain a
        # trace of grey where the end coating has worn back to metal.
        reveal = g.remap(g.x,55.79,56.057,.06,1.)
        paint = g.mix((.647,.676,.714,1.),(.286,.272,.244,1.),reveal,6)
        rough = g.remap(satin,.26,.74,.255,.385)
        g.set(Base_Color=paint,Roughness=rough,Metallic=g.mul(reveal,.744),
              Coat_Weight=.112,Coat_Roughness=.223)
    else:
        oxide = g.remap(satin,.20,.74,.11,.71)
        metal = g.mix((.192,.128,.093,1.),(.5,.51,.538,1.),oxide,6)
        g.set(Base_Color=metal,Roughness=polish,Metallic=.87,Coat_Weight=.17)
    return surface(name+'Sleeve',rows,faces,g.mat,uv)


def probe():
    # Rolled collar onto the existing straight probe. Vanes stay 0.15 m apart.
    ferrule('Probe',[
        (-.530,.0123,.0),(-.520,.01285,.066),(-.482,.0133,.42),
        (-.426,.0141,.74),(-.369,.01451,.75),(-.343,.01484,.98),
        (-.334,.01484,.74),(-.318,.0154,.83),(-.268,.0167,.88),
        (-.171,.0181,.99),(-.088,.0195,.98),
        (-.072,.01985,.97),(-.068,.0192,.57),(-.064,.0197,.77),
        (-.059,.0208,.91),(-.016,.0248,.97),(-.006,.0252,.94),
        (-.002,.0283,.67),(.006,.0298,.78),(.033,.031,.21),
        (.041,.030,.11),(.051,.026,.0)],
        -.178,.324,.89,.73)


def tail():
    # Stop 8 mm short of the pre-keyed white lamp.
    ferrule('Tail',[
        (55.66,-.0005,.0),(55.70,.0019,.28),(55.812,.0023,.55),
        (55.883,.0021,.79),(55.891,.0018,.58),(55.90,.0021,.76),
        (56.003,.002,.82),(56.011,.0012,.57),(56.019,.0026,.89),
        (56.098,.0033,1.),(56.161,.0042,.92),(56.18,.0053,.66),
        (56.191,.0033,.23),(56.196,-.0005,.0)],
        55.993,.196,.71,.145)


def crown():
    g = Finish('alloy','CrownEdge',emit=True)
    # A short reflection in the turned outer margin of the cover.
    x = g.sub(g.x,39.13)
    u = g.mul(x,8.61,4)
    bow = g.add(.084,g.mul(g.sq(x,4),1.144,5),6)
    v = g.mul(g.sub(g.y,bow,7),45.,8)
    g.pickup('Crown',u,v,shift=.42)
    g.set(Roughness=.211,Coat_Weight=.22)
    g.use('Crown.lid')


def visor():
    # Rolled flange below the front high pane. Follow the inclined split.
    g = Finish('chrome','VisorEdge',emit=True)
    rows, uv, faces = [], [], []
    profile = ((.001,.009),(.003,.014),(.007,.018),(.013,.0188),
               (.019,.016),(.024,.010),(.025,.002))
    n = len(profile)
    for i in range(49):
        s = .035+.93*i/48
        x = 5.175+1.101*s
        a = .674-.058*s
        for j,(delta,rise) in enumerate(profile):
            k = i*n+j
            if i*j: faces.append((k-n-1,k-1,k,k-n))
            rows.append(polar(x,a+.009+delta,rise))
            uv.append(((x-5.768)/.318,(delta-.012)/.014, .902+.09*sin(23*s)))
    g.pickup('Visor',*g.roll(),shift=.61)
    g.set(Roughness=.221,Metallic=.78)
    surface('VisorFlange',rows,faces,g.mat,uv)


def fuselage():
    g = Finish('white','Lacquer',emit=True)
    # Resolve the transverse direction of the half-vector on the actual
    # cylinder. Axial spread comes from directional polish. The chase
    # position is well aft of a perfect mirror's very narrow acceptance.
    geom = g.node('NewGeometry',0)
    h = g.vec('NORMALIZE',g.vec('ADD',geom.outputs['Incoming'],base.SUN_RAY,1),None,2)
    across = g.vec('DOT_PRODUCT',h,base.world((0.,1.,0.)),3)
    axial = g.vec('DOT_PRODUCT',h,base.world((1.,0.,0.)),3)
    acceptance = g.remap(g.abs(axial),.08,.405,1.,.035)
    station = g.sub(g.x,CATCHES['Shoulder'][0])
    u = g.add(g.mul(station,1.59,4),g.mul(axial,1.04,4),5)
    # Normalise the Y,Z projection to find the true tangent distance.
    scale = g.math('INVERSE_SQRT',g.sub(1.,g.sq(axial,4),5),0.,6)
    across = g.mul(across,scale,7)
    ripple = g.add(g.mul(g.wave(.533,15.58),.0043,5),
                   g.remap(g.noise((1.57,2.5,3.)),.26,.75,-.008,.008),6)
    centreline = g.add(g.mul(across,1.44,4),ripple,7)
    v = g.mul(g.sub(g.y,centreline,8),46.,9)
    gain = g.remap(g.z,.8,1.1)
    # Keep it on the parallel part of the tube even in the bore of a wing
    # camera, and lose a little in the dull, wiped metal at each frame.
    cover = g.mul(gain,g.band(g.x,16.25,28.36,.85),8)
    offset = g.remap(g.noise((.74,1.6,2.)),.3,.75,-.29,.23)
    buff = g.remap(g.add(g.wave(.533,15.58),offset,6),.48,1.17,1.,.407,7)
    g.pickup('Shoulder',u,v,g.mul(g.mul(cover,buff,9),acceptance,10))
    pressure_skin(g)
    g.use('Monocoque')


def flank(x,z,rise):
    """Positive-y side of the cruise loft."""
    w,lo,hi = shared._hermite(shared._BODY,x)
    c = (2*z-lo-hi)/(hi-lo)
    return (x,rise+w*sqrt(max(0.,1.-c*c)),z)


def blade(x,z,rise):
    front,rear,t = shared._hermite(shared._FIN,z)
    u = (x-front)/(rear-front)
    return (x,rise+t*(.051+1.16*sqrt(max(0.,4*u*(1-u)))*(1.24-.70*u)),z)


def insert(name, project, pieces, mat):
    """Rounded flush inserts on the starboard pressure hull or fixed fin.
    The perimeter laps into the skin. Upper rounding catches one fine edge.
    """
    rows,faces = [],[]
    n = 28
    for x,z,w,h,d in pieces:
        r = min(.034,h*.421,w*.421)
        k = len(rows)
        for inset,rise in ((0.,-.0006),(.017,d*.76),(.034,d),(.29,d+.0002)):
            a = min(w,h)*inset
            for X,Z in shared._perimeter(x,z,w-2*a,h-2*a,r*(1.-2*inset),6):
                rows.append(project(X,Z,rise))
        c = len(rows)
        rows.append(project(x,z,d+.00024))
        for j in range(n):
            a,b = k+j,k+(j+1)%n
            for m in range(3):
                faces.append((a,a+n,b+n,b))
                a,b = a+n,b+n
            faces.append((c,b,a))
    return surface(name,rows,faces,mat)


def doors():
    # Stowed latch recesses behind the existing small projecting handles.
    m = Finish('gasket','PullWell')
    m.set(Base_Color=(.113,.101,.081,1.),Metallic=.37,Roughness=.402)
    insert('Recesses',flank,[(x,z,.264,.092,.0048) for x,z in LATCHES],m.mat)
    # A faint forward service panel on this side. Two flush releases on
    # the crew exits, below the red line, far less contrast than the paint.
    wells = [(11.51,.224,.241,.077,.0042)]
    for i in (29,36):
        wells.append((13.885+i*.533,-.108,.178,.067,.0044))
    insert('ReleaseBeads',flank,wells,m.mat)
    m = Finish('alloy','Latches')
    m.set(Roughness=.253,Metallic=.295,Base_Color=(.619,.61,.563,1.))
    insert('Releases',flank,[(x-.013,z+.004,w-.052,h-.021,.006)
                            for x,z,w,h,d in wells],m.mat)
    # Old red stencil on upper side, short underlying enamel shadows.
    m = Finish('red','Transfer')
    m.set(Roughness=.32,Base_Color=(.44,.098,.092,1.))
    insert('Handles',flank,[(11.48,.478,.126,.033,.0019),
                            (11.46,.424,.096,.013,.0016)],m.mat)
    # Fasteners on the fixed cheek next to the stowed brake.
    m = Finish('seam','BrakeSeats')
    m.set(Roughness=.277,Base_Color=(.327,.372,.398,1.))
    insert('BrakeSeats',flank,[(47.821,z,.057,.041,.0026) for z in (-.117,.213)],m.mat)


def forebody_fittings():
    """Two flush pressure seats, machined into the raised nose. Their
    annuli sit below the heads on the shared skin. A small inspection
    plate between the visor and its track has two inset locks.
    """
    rows,faces,uv=[],[],[]
    for x,a,r in ((4.809,.635,.034),(3.41,1.402,.031)):
        w,lo,hi = shared._hermite(shared._BODY,x)
        scale = sqrt((w*cos(a))**2+(.5*(hi-lo)*sin(a))**2)
        for k,(radius,rise,polish) in enumerate(((1.,-.0004,.22),(.953,.001,.23),
                (.872,.0023,.87),(.754,.0024,.78),(.68,.0014,.41),(.47,.0024,.17))):
            for i in range(28):
                b = i*tau/28
                n = len(rows)
                rows.append(polar(x+r*radius*cos(b),a+r*radius*sin(b)/scale,rise))
                uv.append((0.,0.,polish))
                if k:
                    j = n+1 if i<27 else n-27
                    faces.append((n-28,n,j,j-28))
    g = Finish('steel','TapFlange')
    _,_,f = g.roll()
    g.set(Base_Color=g.mix((.035,.028,.027,1.),(.499,.47,.421,1.),f,3),
          Roughness=.317,Metallic=.61)
    surface('TapFlanges',rows,faces,g.mat,uv)
    def projection(x,a,d):
        return polar(x,a,d)
    g = Finish('seam','InspectionRim')
    g.set(Base_Color=(.347,.36,.363,1.),Roughness=.386)
    insert('ShieldPlateRim',projection,[(5.806,.813,.289,.118,.0031)],g.mat)
    g = Finish('white','InspectionPlate')
    g.set(Base_Color=(.692,.701,.687,1.),Roughness=.331,Coat_Weight=.29)
    insert('ShieldPlate',projection,[(5.806,.813,.273,.101,.0047)],g.mat)
    g = Finish('steel','LockSeat')
    g.set(Roughness=.273,Metallic=.37)
    insert('LockSeats',projection,[(x,.814,.026,.029,.0059)
                                   for x in (5.708,5.904)],g.mat)


def mast_shoes():
    # Small insulating feet under the two existing swept blade antennas.
    # Most of the footprint disappears at the grazing angle from starboard.
    seam = Finish('gasket','MountSeal')
    top = Finish('white','RadioBase')
    for i,x in enumerate((16.,23.)):
        rows,faces=[],[]
        n = 40
        for w,h,dz in ((.701,.17,-.008),(.69,.156,.005),
                       (.67,.154,.015),(.604,.102,.028),(.58,.056,.03)):
            start = len(rows)
            for a,b in shared._perimeter(x+.116,0.,w,h,h*.475,9):
                rows.append((a,b,sqrt(1.44**2-b*b)+dz))
            if start:
                for j in range(n):
                    p,q = start+j,start+(j+1)%n
                    faces.append((p-n,q-n,q,p))
        faces.append(tuple(range(start,start+n)))
        obj = surface('RadioFoot%02d'%i,rows,faces,top.mat)
        obj.data.materials.append(seam.mat)
        for f in obj.data.polygons[:n]:
            f.material_index = 1


def strake():
    # The small shelf below the flight deck projects just 4 pixels high.
    # Its rounded hem catches a broken sliver of sky. Keep the white upper
    # face and the darkening at the root.
    obj = anchor('Strake.001')
    rows,faces=[],[]
    g = Finish('white','StrakeHem',emit=True)
    hue = g.remap(g.noise((5.,1.,7.)),.20,.77,.61,1.)
    nz,cosine,rz = g.up()
    spec = g.bell(g.sq(g.mul(g.add(rz,HORIZON_DIP,6),3.,7),8),9)
    weight = g.mul(g.add(.49,spec,10),hue,11)
    g.scatter(g.mul(g.twilight(.069,.225),weight,12),(.691,.828,.937,1.))
    g.set(Roughness=.189,Metallic=.38)
    n = 16
    for i in range(4):
        at = obj.data.vertices[3*i+1].co
        r = (.004,.0104,.0118,.0123)[i]
        for j in range(n):
            t = tau*j/n
            rows.append((at.x,at.y-.001+r*sin(t),at.z+r*cos(t)))
            if i:
                k = n*i+j
                a = n*i+(j+1)%n
                faces.append((k-n,k,a,a-n))
    faces.append(tuple(range(4*n-1,3*n-1,-1)))
    surface('StrakeHem',rows,faces,g.mat)
    # Slight tint to the painted topside of the actual shelf.
    g = Finish('white','Strake')
    nz,_,_ = g.up()
    albedo = g.mix((.531,.542,.545,1.),g.mat.diffuse_color[:],
                   g.remap(nz,-.53,.81),6)
    g.set(Base_Color=albedo,Roughness=.217,Coat_Weight=.38)
    g.use('Strake.001')
    # The two traces of red transfer seen on the upper strake in the
    # flight-line photograph. Individual letters fall below the pixel.
    rng=Random(737)
    rows,faces=[],[]
    for y,h in ((.45,.123),(.632,.081)):
        for left,right in ((6.517,6.661),(6.721,6.869),(6.935,7.163),
                           (7.22,7.364),(7.418,7.599)):
            x=left+rng.uniform(-.013,.018)
            while x<right-.009:
                end=min(x+rng.uniform(.016,.043),right)
                i=next(k for k in range(3) if x<=obj.data.vertices[3*k+3].co.x)
                points=[obj.data.vertices[3*i+d].co for d in (0,1,3,4)]
                a,b,d,e=points
                k=len(rows)
                for X,Y in ((x,y),(end,y),(end,y+h),(x,y+h)):
                    t=(X-a.x)/(d.x-a.x)
                    pt=a.lerp(d,t).lerp(b.lerp(e,t),Y)
                    rows.append((pt.x,pt.y,pt.z+.0015))
                faces.append((k,k+1,k+2,k+3))
                x=end+rng.uniform(.007,.018)
    g = Finish('red','StrakeTransfer')
    g.set(Roughness=.293,Coat_Weight=.15,Base_Color=(.427,.109,.112,1.))
    surface('StrakeTransfer',rows,faces,g.mat,smooth=False)


def root_fairing():
    """Fill the re-entrant corner of the shared fin and the upper tube.
    In each vertical slice solve the two simultaneous offsets from the
    curved side of the blade and the tapered pressure hull. The quadratic
    runouts arrive tangent to both skins and tuck under their surfaces.
    """
    verts, faces, uv = [], [], []
    n, m = 255, 18
    for j in range(n+1):
        x = 42.96+(54.757-42.96)*j/n
        w,lo,hi = shared._hermite(shared._BODY,x)
        # Limit the height near the shoulder of the swept leading edge.
        roll = min(1., (x-42.91)/2.45, (54.806-x)/1.70)
        roll = roll*roll*(3.-2.*roll)
        width = (.176-.010*max(0.,x-48.))*roll
        height = (.131-.017*max(0.,x-50.))*roll
        for i in range(m+1):
            a = i/m
            dy = width*a*a - .0014
            dz = height*(1.-a)**2 - .0014
            z = hi + dz
            for _ in range(5):
                y = blade(x,z,dy)[1]
                z = .5*(lo+hi+(hi-lo)*sqrt(max(0.,1.-(y/w)**2)))+dz
            v = len(verts)
            verts.append((x,y,z))
            uv.append((a,roll,0.))
            if i*j:
                faces.append((v-m-2,v-1,v,v-m-1))
    g = Finish('white','Fillet',emit=True)
    a,_,_ = g.roll()
    nz,_,_ = g.up()
    stain = g.noise((1.25,8.41,6.34),detail=1.)
    bottom = g.remap(a,.47,.90)
    flat = g.remap(a,.06,.87,.205,.248)
    # A duller return on the underside of this blend, especially aft
    # of the old cover. Pick up the ends of the hull frame lines.
    seal = g.remap(a,.816,.935,0.,1.)
    joint = g.band(g.x,46.503,46.517,.007)
    for x in (44.38,48.62,51.,53.27):
        joint = g.add(joint,g.band(g.x,x-.005,x+.005,.006),9)
    worn = g.mul(g.remap(stain,.28,.73,.412,.786),seal,11)
    patina = g.add(g.mul(worn,.21,12),g.mul(joint,.29,12),13)
    body = g.mix((.57,.554,.529,1.),(.396,.421,.484,1.),bottom)
    paint = g.mix(body,(.15,.16,.17,1.),patina,14)
    g.set(Base_Color=paint, Roughness=flat,Coat_Weight=.364,
          Coat_Roughness=g.remap(stain,.24,.78,.11,.174))
    sky = g.mul(g.remap(stain,.25,.75,.86,1.06),g.twilight(.016,.067),9)
    settle = g.remap(nz,.21,.78,.012,.78)
    dust = g.sub(1.,patina,14)
    g.scatter(g.mul(g.mul(sky,settle,10),dust,15),(.514,.69,.966,1.))
    surface('DorsalFairing',verts,faces,g.mat,uv)


def brake_skin():
    """A gently dressed outer face over the stowed starboard side brake.
    The frame line remains on the tube behind it. An inner rolled edge
    breaks the reflected thread as it crosses the back of the plane.
    """
    g = Finish('white','BrakeFace',emit=True)
    u,v,_ = g.roll()
    zrim = g.remap(g.abs(v),.87,1.)
    edge = g.math('MAXIMUM',zrim,g.remap(g.abs(u),.95,1.),6)
    rub = g.noise((2.1,4.,7.6))
    patina = g.add(g.mul(edge,.19),g.remap(rub,.21,.72,.034,.147),7)
    albedo = g.mix(g.mat.diffuse_color[:],(.216,.206,.181,1.),patina,8)
    g.set(Base_Color=albedo,Roughness=g.remap(rub,.25,.75,.19,.32),
          Coat_Weight=.56,Coat_Roughness=.19)
    _,_,rz = g.up()
    d = g.add(rz,HORIZON_DIP,5)
    centre = g.bell(g.sq(g.mul(d,15.4,7),8),9)
    tone = g.remap(rub,.28,.69,.67,1.04)
    falloff = g.remap(u,-1.,1.,1.,.296)
    edge = g.remap(g.abs(v),.81,.978,1.,.28)
    curve = g.mul(g.mul(edge,falloff,10),g.mul(tone,centre,11),12)
    g.scatter(g.mul(g.twilight(.381,.831),curve,13),(.437,.754,1.,1.))
    rows,faces,uv = [],[],[]
    n,m = 48,26
    for j in range(m+1):
        v = -1.+2.*j/m
        dz = v*.254
        fillet = max(0.,abs(dz)-.211)
        run = .556 + sqrt(max(0.,.043**2-fillet**2))
        for i in range(n+1):
            u = -1.+2.*i/n
            rise = .00545-.0059*(max(abs(u),abs(v))**34)
            k = len(rows)
            rows.append(flank(48.5+run*u,.052+dz,rise))
            uv.append((u,v,0.))
            if i*j:
                faces.append((k-n-2,k-n-1,k,k-1))
    surface('BrakeFace',rows,faces,g.mat,uv)
    m = Finish('steel','BrakeHinge')
    m.set(Base_Color=(.28,.302,.31,1.),Roughness=.31,Metallic=.28)
    insert('BrakeHinges',flank,[(47.918,z,.117,.039,.009)
                                for z in (-.114,.211)],m.mat)


def stabilizer():
    # The flat fin cap ends just above the target. Two fine lap joints on
    # the fixed fin, a couple of clamp seats and an edge along its return.
    m = Finish('seam','FinBreak')
    m.set(Base_Color=(.406,.418,.434,1.),Roughness=.318)
    rows,faces=[],[]
    for z,limit in ((6.194,52.009),(1.684,52.08)):
        first,last,_ = shared._hermite(shared._FIN,z)
        for j in range(141):
            x = first+.044+(limit-first-.044)*j/140
            k = len(rows)
            rows.extend(blade(x,z+a,.0015) for a in (-.0032,.0032))
            if j:
                faces.append((k-2,k-1,k+1,k))
    # Follow the swept nose of the fixed fin. No stripe laid across paint.
    for a,b in ((1.812,2.593),(2.776,3.16),(4.547,4.928),(5.113,6.935)):
        n = round((b-a)*48)
        for j in range(n+1):
            z = a+(b-a)*j/n
            x = shared._hermite(shared._FIN,z)[0]+.308
            k = len(rows)
            rows.extend(blade(x+d,z,.0012) for d in (-.0042,.0042))
            if j: faces.append((k-2,k,k+1,k-1))
    surface('FinBreak',rows,faces,m.mat)
    insert('CapLocks',blade,[(50.517,6.105,.067,.045,.0023),
                             (51.837,6.111,.067,.045,.0023)],m.mat)
    # Pale glancing lip on the fixed forward section of the small
    # fairing that crosses the stripe. Leave the moving section alone.
    g = Finish('navy','HingeNose',emit=True)
    nz,_,rz = g.up()
    buff = g.remap(nz,.06,.84,0.,.787)
    g.set(Base_Color=g.mix(g.mat.diffuse_color[:],(.48,.472,.451,1.),buff,6),
          Roughness=.207,Coat_Roughness=.097)
    line = g.bell(g.sq(g.mul(g.add(rz,HORIZON_DIP,5),5.,6),7),8)
    crest = g.add(g.mul(line,1.528),g.mul(buff,.422),10)
    g.scatter(g.mul(crest,g.twilight(.037,.151),11),(.804,.876,.951,1.))
    g.use('Fairing.002')


def ink():
    # The same painted lettering. Slightly less perfect clearcoat in the
    # slipstream, especially on the upper wing.
    g = Finish('ink','TransferInk')
    fine = g.noise((7.2,7.6,9.9))
    g.set(Coat_Weight=.39,Coat_Roughness=g.remap(fine,.23,.71,.088,.196),
          Roughness=.24,Metallic=.057)
    for name in ('Concorde.001','Fin.reg.001'):
        g.use(name)
    # The enamel letters on the wing follow the same sheet, including
    # the retouched panel beneath the F and the nick beside the W.
    g = Finish('ink','StarboardInk',emit=True)
    chalk = g.noise((1.7,6.81,1.3),detail=2.)
    track = g.remap(chalk,.183,.747,.04,.38)
    chalked = g.mix(g.mat.diffuse_color[:],(.097,.104,.144,1.),track,6)
    g.set(Base_Color=chalked, Roughness=g.remap(chalk,.31,.74,.224,.403),
          Coat_Weight=.32,Coat_Roughness=.163)
    g.scatter(g.mul(g.twilight(.004,.011),g.remap(chalk,.26,.74,.51,1.17),8),
              (.561,.743,.94,1.))
    g.use('Starboard.WingReg')


def arrange_finishes():
    """Drop unused branches of the copied finishes. Lay out linked nodes
    back from the output. Expose animated controls above the math in each
    column to make tuning the glints in the saved scene straightforward.
    """
    for mat in bpy.data.materials:
        if not mat.name.startswith(PREFIX) or not mat.use_nodes:
            continue
        tree = mat.node_tree
        inputs = {n:[] for n in tree.nodes}
        for link in tree.links:
            inputs[link.to_node].append(link.from_node)
        distance = {}
        def walk(node,depth):
            if distance.get(node,-1)>=depth:
                return
            distance[node]=depth
            for parent in inputs[node]:
                walk(parent,depth+1)
        walk(tree.nodes['Material Output'],0)
        for node in list(tree.nodes):
            if node not in distance:
                tree.nodes.remove(node)
        y = {}
        for node in sorted(distance,key=lambda n:n.type!='VALUE'):
            d = distance[node]
            node.select = False
            node.location = (-d*312,y.get(d,0))
            if node.type=='VALUE':
                node.width=226
                height=132
            elif node.type in ('MATH','VECT_MATH','SEPXYZ','COMBXYZ','MIX_RGB'):
                node.hide=True
                height=86
            elif node.type=='BSDF_PRINCIPLED':
                height=1130
            else:
                height=480
            y[d]=node.location.y-height


def build():
    c = bpy.data.collections.new('NEEDLE')
    bpy.context.scene.collection.children.link(c)
    probe()
    tail()
    crown()
    visor()
    fuselage()
    glazing()
    cabin()
    fin()
    pods()
    ogive()
    lids()
    cowl_edges()
    grille()
    exhaust()
    hot_sections()
    doors()
    mast_shoes()
    forebody_fittings()
    strake()
    stabilizer()
    root_fairing()
    brake_skin()
    ink()
    arrange_finishes()
